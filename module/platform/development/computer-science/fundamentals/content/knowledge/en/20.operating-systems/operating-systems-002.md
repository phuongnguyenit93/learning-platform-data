# Không gian người dùng, không gian nhân và lời gọi hệ thống

Khi một chương trình Python đọc tệp, trình duyệt gửi gói tin hoặc một tiến trình tạo tiến trình con, đoạn mã ứng dụng **không trực tiếp toàn quyền điều khiển thiết bị và bộ nhớ của hệ thống**. Nó yêu cầu hệ điều hành thực hiện những thao tác được kiểm soát. Cách phân chia quyền này là một trong những nền tảng của hệ điều hành hiện đại.

Hãy hình dung một chương trình xử lý bài tập của học viên muốn đọc nội dung tệp:

~~~python
with open("submission.txt", "rb") as file:
    data = file.read()
~~~

Chỉ có vài dòng mã, nhưng phía dưới có thể diễn ra việc kiểm tra quyền, tra cứu đường dẫn, cấp một mô tả tệp, đọc dữ liệu trong page cache, đợi thiết bị lưu trữ và sao chép dữ liệu về bộ nhớ mà chương trình được phép sử dụng. Tất cả đều phải diễn ra mà chương trình **không được tự ý đọc bộ nhớ của tiến trình khác hoặc sửa cấu trúc nội bộ của nhân**.

Bài học **“Không gian người dùng, không gian nhân và lời gọi hệ thống”** thuộc chương **Hệ điều hành** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta sẽ đi từ mô hình đặc quyền phần cứng, không gian địa chỉ, địa chỉ ảo, quy trình system call cho tới file descriptor, mạng, tiến trình, xử lý lỗi, tối ưu hiệu năng và an toàn. Những kiến thức này kết nối tư duy tính toán, biểu diễn dữ liệu, thuật toán và cấu trúc dữ liệu với cách chương trình thật sự vận hành.

**Ý chính cần nhớ:** Mã chạy trong user mode không được tự làm mọi việc. **System call** là một con đường được thiết kế để mã ít đặc quyền yêu cầu nhân thực hiện những chức năng mà nhân quản lý; nhân kiểm tra yêu cầu trước khi thực hiện và trả kết quả hoặc lỗi.

## 1. Ba khái niệm phải phân biệt

### 1.1. Không gian người dùng (user space)

**User space** thường chỉ môi trường nơi những chương trình ứng dụng và thư viện chạy với **đặc quyền không phải nhân**. Các tiến trình như trình duyệt, editor, máy chủ web, trình thông dịch Python và nhiều service thường chạy phần lớn thời gian ở đây.

Một chương trình trong user space có thể:

- Thực hiện phép cộng, so sánh, sắp xếp, mã hóa dữ liệu và phần lớn thao tác CPU thông thường.
- Truy cập vùng địa chỉ ảo được ánh xạ và cấp quyền cho tiến trình.
- Gọi hàm thư viện, thao tác với đối tượng trong heap/stack của chính mình.
- Yêu cầu chức năng của hệ điều hành thông qua những giao diện được hỗ trợ.

Thông thường nó **không thể tự ý** đọc bộ nhớ nhân, đổi bảng trang của tiến trình bất kỳ, cấu hình thiết bị bằng những chỉ thị đặc quyền hoặc truy cập mọi file mà không qua cơ chế quyền.

### 1.2. Không gian nhân (kernel space)

**Kernel space** chỉ phần môi trường có quyền và cơ chế dành cho **nhân hệ điều hành (kernel)**. Nhân chịu trách nhiệm những chức năng như:

- Quản lý tiến trình, luồng và lịch chạy CPU.
- Quản lý không gian địa chỉ, bộ nhớ ảo và quyền truy cập trang.
- Quản lý tệp, thiết bị, hệ thống tệp, cache và I/O.
- Cung cấp các cơ chế socket, mạng và giao tiếp giữa tiến trình.
- Bảo vệ tài nguyên và thực thi chính sách truy cập.
- Phối hợp phần cứng, trình điều khiển và ngắt theo kiến trúc hệ thống.

Không phải hệ điều hành nào cũng đặt **mọi dịch vụ** ở kernel. Trong kiến trúc microkernel, nhiều dịch vụ như file server hoặc driver có thể chạy ở tiến trình user space, nhưng nhân tối thiểu vẫn điều phối những cơ chế đặc quyền cốt lõi.

### 1.3. Lời gọi hệ thống (system call)

**System call (syscall)** là một giao diện để chương trình yêu cầu một dịch vụ của nhân, thường qua một **chuyển tiếp đặc quyền có kiểm soát**. Ví dụ thường gặp trên hệ kiểu POSIX:

- **open/openat**: mở một tài nguyên tệp theo quyền và mode thích hợp.
- **read/write**: yêu cầu đọc/ghi dữ liệu qua file descriptor.
- **close**: giải phóng mô tả tài nguyên do tiến trình giữ.
- **mmap**: yêu cầu ánh xạ bộ nhớ theo các quyền và loại ánh xạ.
- **fork/clone/execve**: các cơ chế liên quan tạo/thay đổi ngữ cảnh thực thi.
- **wait**: đợi một tiến trình con.
- **socket/connect/accept**: các thao tác mạng được quản lý bởi nhân.

Tên API và cách chia syscall thay đổi theo hệ điều hành và kiến trúc. Trong Python, gọi open() hay file.read() là gọi **API ở mức ngôn ngữ/thư viện**, không phải trực tiếp phát một chỉ thị CPU tên open. Thư viện/runtime có thể xử lý buffer và gọi một hoặc nhiều syscall bên dưới.

### 1.4. Bảng so sánh

| Khái niệm | Vai trò | Ai thực thi chủ yếu? | Cần tránh nhầm |
| --- | --- | --- | --- |
| User space | Môi trường chạy ứng dụng ít đặc quyền | Tiến trình và thư viện | Không phải mọi vùng user space được chia sẻ giữa mọi tiến trình |
| Kernel space | Môi trường thực thi mã nhân có đặc quyền | Nhân và những thành phần trong mô hình kernel | Không phải toàn bộ hệ điều hành đều ở trong kernel |
| User mode | Mức đặc quyền CPU thấp hơn | Mã ứng dụng thông thường | Là **trạng thái thực thi**, không đơn giản là tên một vùng RAM |
| Kernel mode | Mức đặc quyền CPU cho mã nhân | Mã nhân tại những điểm thích hợp | Không đồng nghĩa “địa chỉ vật lý cao” |
| System call | Yêu cầu dịch vụ qua ranh giới được kiểm soát | Giao diện user→kernel | Không phải mọi lần gọi hàm đều là syscall |
| Interrupt/exception | Sự kiện chuyển điều khiển theo cơ chế phần cứng | CPU chuyển tới handler thích hợp | Không phải mọi interrupt do tiến trình chủ động yêu cầu |
| Context switch | Thay đổi luồng/tiến trình đang thực thi | Scheduler/kernel | Không đồng nghĩa mọi lần chuyển user→kernel |

## 2. Phần cứng bảo vệ ranh giới đặc quyền như thế nào?

Tách user và kernel không chỉ là một **quy ước tổ chức mã nguồn**. CPU, đơn vị quản lý bộ nhớ (MMU), bảng trang và cơ chế kiểm tra quyền hỗ trợ tạo ra ranh giới thực thi có hiệu lực.

### 2.1. Mức đặc quyền của CPU

Trên x86, mô hình cổ điển có những mức đặc quyền **ring 0 đến ring 3**; các hệ điều hành thông thường dùng ring 0 cho kernel và ring 3 cho ứng dụng. Các ring trung gian ít được dùng trong nhiều hệ điều hành phổ biến. Một số cơ chế ảo hóa dùng các mức hoạt động riêng không nên gộp trực tiếp vào bốn ring cũ.

Trên ARMv8-A/AArch64, có các **Exception Level (EL)**. Thông thường EL0 dùng cho ứng dụng, EL1 dùng cho kernel; các mức cao hơn như EL2 cho hypervisor và EL3 cho một số cơ chế an toàn/firmware tùy nền tảng.

Các ký hiệu này **không hoàn toàn tương đương từng số**, nhưng cùng phục vụ tư duy phân quyền: mã ứng dụng không được thực thi tùy ý các thao tác yêu cầu đặc quyền cao.

### 2.2. Chỉ thị đặc quyền và trap

Một số thao tác quản lý trạng thái CPU, bảng trang, thiết bị hoặc bộ điều khiển ngắt cần đặc quyền. Nếu user mode cố thực hiện thao tác không được phép, phần cứng có thể báo **exception/trap**, và nhân xử lý theo chính sách.

Đường gọi hệ thống hợp lệ cũng dùng cơ chế chuyển điều khiển do CPU cung cấp, nhưng khác ở chỗ **đi vào một điểm tiếp nhận đã được thiết lập** để nhân kiểm tra số syscall và tham số.

~~~text
Ứng dụng ở user mode
        |
        | yêu cầu chức năng đặc quyền
        v
Điểm vào syscall được CPU/OS quy định
        |
        v
Kernel mode: kiểm tra và xử lý
        |
        v
Trả kết quả hoặc lỗi về ứng dụng
~~~

CPU không “tin” một chương trình chỉ vì chương trình có tên file như administrator.exe. Quyền truy cập chịu các cơ chế **đặc quyền phần cứng, danh tính và chính sách bảo mật** của hệ điều hành.

### 2.3. User mode và kernel mode là trạng thái thực thi, không phải hai CPU riêng

Trong một máy tính thông thường, **cùng một CPU core** có thể đang chạy mã user mode rồi chuyển sang kernel mode khi có syscall, interrupt hoặc exception. Nó không cần có một core riêng chỉ để chạy kernel.

Cũng không phải mọi lời gọi hệ thống đều làm tiến trình bị ngắt và chuyển sang tiến trình khác. Kernel có thể xử lý nhanh rồi trả về **chính luồng đã gọi**, không phải thay đổi đối tượng đang được scheduler chạy.

### 2.4. Quyền truy cập trang bộ nhớ

MMU có thể kiểm tra ánh xạ địa chỉ ảo theo quyền như:

- Read/write/execute theo mô hình phần cứng.
- User-accessible hay supervisor-only.
- Các giới hạn bảo vệ khác theo kiến trúc và thiết lập hệ điều hành.

Một trang chứa dữ liệu của kernel có thể bị đánh dấu không truy cập được từ user mode. CPU sẽ không cho phép user code đọc nó chỉ vì chương trình đoán được địa chỉ ảo.

**Lưu ý:** Một địa chỉ nằm trong “khu vực dành cho kernel” không có nghĩa mọi hệ điều hành đều dùng cùng một bố trí địa chỉ; một số kỹ thuật cô lập còn loại bỏ phần lớn ánh xạ kernel khỏi bảng trang đang dùng ở user mode.

## 3. Không gian địa chỉ ảo khác với quyền đặc quyền

### 3.1. Mỗi tiến trình có góc nhìn địa chỉ riêng

Hai tiến trình có thể cùng thấy địa chỉ ảo như 0x1000, nhưng địa chỉ ấy có thể được ánh xạ tới hai trang vật lý khác nhau hoặc không được ánh xạ. Hệ điều hành và MMU phối hợp tạo **mỗi không gian địa chỉ ảo (virtual address space)**.

Ví dụ khái niệm:

~~~text
Process A                    Process B
Virtual 0x1000               Virtual 0x1000
      |                              |
      v                              v
Physical page P17             Physical page P92
~~~

Vì vậy “cùng số địa chỉ” không có nghĩa “cùng dữ liệu”. Những trang chia sẻ có chủ đích, shared memory và các ánh xạ đặc biệt vẫn có thể cho phép nhiều tiến trình cùng truy cập một vùng vật lý theo chính sách.

### 3.2. Mô hình bố trí thường gặp

~~~text
Địa chỉ ảo của một tiến trình (khái niệm)
+---------------------------------------+
| Các ánh xạ dành cho kernel            |
| (nếu hiện diện; không dùng được từ     |
|  user mode và có thể thay đổi tùy OS) |
+---------------------------------------+
| Các vùng được ánh xạ như thư viện,     |
| vùng chia sẻ, tệp ánh xạ               |
+---------------------------------------+
| Stack của các luồng                   |
+---------------------------------------+
| Heap và vùng cấp phát động            |
+---------------------------------------+
| Data/BSS của chương trình             |
+---------------------------------------+
| Code và dữ liệu chỉ đọc               |
+---------------------------------------+
~~~

Đây **không phải sơ đồ địa chỉ chính xác** của Linux/Windows/macOS. Kích thước vùng, hướng tăng của heap/stack, vùng trống, ASLR, giới hạn địa chỉ và việc ánh xạ kernel phụ thuộc kiến trúc, OS và cấu hình.

### 3.3. User space không đồng nghĩa “vùng nhớ của mọi người dùng”

Từ “người dùng” ở đây là **mức đặc quyền thực thi**, không có nghĩa mọi người dùng hệ thống nhìn thấy chung một không gian RAM. Hai process user mode thường **được cách ly** bởi bảng trang và quyền truy cập.

Muốn chia sẻ dữ liệu, chúng có thể dùng:

- Shared memory đã được cấp phép.
- Pipe, socket hoặc message queue.
- Tệp dùng chung với quyền truy cập phù hợp.
- Một dịch vụ trung gian qua RPC hoặc API.

Những cơ chế này cần giao diện và chính sách; một tiến trình không được trực tiếp đọc toàn bộ heap của tiến trình khác chỉ vì cả hai đều ở user space.

### 3.4. Chuyển user→kernel không tự tạo không gian địa chỉ mới

Khi một luồng thực hiện syscall, CPU chuyển sang mã kernel theo cách mà OS/kiến trúc định nghĩa. Nó **không nhất thiết** thay toàn bộ tiến trình đang chạy hoặc tạo một tiến trình mới.

Kernel có thể sử dụng **kernel stack riêng**, đổi các thanh ghi điều khiển và trong một số cơ chế bảo vệ đổi bảng trang phù hợp. Khi trả về, cùng luồng tiếp tục ở user mode nếu không có thay đổi lịch chạy.

Phải phân biệt:
- **Privilege-mode transition:** đổi mức đặc quyền.
- **Address-space switch:** đổi ánh xạ địa chỉ đang dùng.
- **Thread/process context switch:** đổi ngữ cảnh thực thi được scheduler chạy.

Ba sự kiện có thể xuất hiện gần nhau, nhưng **không đồng nhất** và không bắt buộc luôn xảy ra cùng lúc.

## 4. Vì sao cần ranh giới user/kernel?

### 4.1. Bảo vệ hệ thống khỏi lỗi của ứng dụng

Nếu một chương trình xử lý một dữ liệu lỗi và ghi nhầm qua con trỏ, phần cứng và kernel có thể từ chối truy cập vào trang không được phép. Trong những điều kiện bảo vệ hoạt động đúng, lỗi của một tiến trình ứng dụng thường không trực tiếp ghi hỏng bộ nhớ kernel hoặc tiến trình khác.

Điều đó không đồng nghĩa mọi lỗi user space đều vô hại: chương trình có quyền vẫn có thể xóa file mà nó được phép xóa, gửi yêu cầu mạng sai hoặc tiêu thụ tài nguyên. Ranh giới đặc quyền **giới hạn phạm vi**, chứ không chứng minh nghiệp vụ đúng.

### 4.2. Chia sẻ và điều phối tài nguyên

Nhiều tiến trình cần dùng chung CPU, đĩa, mạng và các thiết bị. Kernel cung cấp những cơ chế phân xử:

- Scheduler chia thời gian CPU giữa các luồng.
- Bộ quản lý bộ nhớ cấp và thu hồi trang.
- Hệ thống tệp điều phối quyền truy cập và cache.
- Networking stack xử lý kết nối/gói tin theo giao thức.
- Driver điều khiển thiết bị theo chính sách.

Nếu mỗi ứng dụng được tùy ý điều khiển mọi thiết bị, các ứng dụng khó thể phối hợp và một lỗi có thể ảnh hưởng cả máy.

### 4.3. Bảo mật theo cơ chế kiểm tra bắt buộc

Một tiến trình có thể yêu cầu mở tệp bí mật. Kernel phải quyết định yêu cầu có được phép không dựa vào **định danh, quyền, thuộc tính tài nguyên, cơ chế kiểm soát truy cập và ngữ cảnh**. Nếu không được phép, syscall có thể trả lỗi.

Tương tự, một chương trình không tự sửa bảng trang để truy cập vùng supervisor-only. Cơ chế bảo vệ giúp hệ điều hành giữ quyền quyết định ở một thành phần có đặc quyền.

**Kernel là thành phần đáng tin trong mô hình**, nhưng không có nghĩa mã kernel không thể có lỗi. Lỗi ở kernel hoặc driver có mức rủi ro cao vì chạy với quyền mạnh; đó là lý do cần kiểm tra và giới hạn bề mặt syscall.

### 4.4. Tính di động nhờ giao diện trừu tượng

Ứng dụng có thể gọi read trên file descriptor mà không cần tự thực hiện mọi thao tác với bộ điều khiển SSD, cache đĩa, bảng FAT/ext4/NTFS hoặc DMA. Kernel và các lớp thư viện trừu tượng hóa sự khác biệt phần cứng.

Tuy vậy **tính di động có giới hạn**: POSIX API không tương đương tuyệt đối với Win32 API, syscall ABI của Linux trên x86-64 không giống trên ARM64, và tên syscall/tham số có thể khác theo phiên bản. Thư viện đa nền tảng giúp che nhiều khác biệt, nhưng không bảo đảm mọi tính năng giống nhau.

## 5. Điều gì xảy ra khi chương trình gọi một system call?

Ta mô hình hóa đường đi của một yêu cầu read đối với tệp đã mở. Các bước sau là **mô hình khái niệm**, không phải từng chỉ thị cố định áp dụng cho mọi OS/CPU.

~~~text
Ứng dụng ở user space
  |
  | 1. Gọi API thư viện: read(fd, buffer, count)
  v
Thư viện/runtime ở user mode
  |
  | 2. Chuẩn bị tham số theo syscall ABI
  v
Chỉ thị / cơ chế chuyển đặc quyền
  |
  | 3. CPU chuyển sang điểm vào kernel hợp lệ
  v
Nhân hệ điều hành
  |
  | 4. Kiểm tra số syscall, fd, buffer, count, quyền
  | 5. Tra cứu đối tượng tệp + trạng thái mở
  | 6. Đọc từ cache hoặc phối hợp I/O thiết bị
  | 7. Chuyển dữ liệu ra vùng nhớ user hợp lệ
  v
Trả kết quả hoặc mã lỗi
  |
  | 8. CPU trở về user mode khi điều kiện cho phép
  v
Thư viện/runtime
  |
  | 9. Ánh xạ kết quả/lỗi theo quy ước API
  v
Ứng dụng tiếp tục xử lý dữ liệu
~~~

Không phải read nào cũng cần đọc thiết bị vật lý ngay. Dữ liệu có thể đã nằm trong page cache. Ngược lại, read có thể phải đợi thiết bị hoặc socket có dữ liệu, nên luồng bị chặn và scheduler có thể chọn luồng khác chạy.

### 5.1. Bước 1: gọi API ở user space

Một chương trình C có thể gọi:

~~~c
#include <unistd.h>

ssize_t n = read(fd, buffer, count);
~~~

read là giao diện API kiểu POSIX được khai báo qua header phù hợp. Trên nhiều hệ, thư viện C thực hiện wrapper chuyển tới syscall tương ứng. Cách hiện thực là chi tiết ABI/runtime, không có nghĩa mã C tự nhảy vào kernel tùy ý bằng một lệnh gọi hàm thông thường.

Trong Python, file.read() có thể dùng **buffer trong user space**, nên một lời gọi Python không nhất thiết ứng với đúng **một** syscall. Nếu dữ liệu đã có trong buffer, lời gọi đó thậm chí có thể không cần một read mới ở kernel.

### 5.2. Bước 2: tuân thủ ABI

**ABI (Application Binary Interface)** xác định các quy tắc ở mức máy, ví dụ cách truyền tham số, thanh ghi, stack, quy ước trả kết quả và những trạng thái được bảo toàn. **Syscall ABI** có thể khác **calling convention** cho hàm user-space bình thường.

Trên Linux x86-64 (một trường hợp minh họa phổ biến), giao thức syscall trực tiếp sử dụng số syscall trong rax và các đối số đầu theo rdi, rsi, rdx, r10, r8, r9; lệnh syscall có tác động đã quy định đối với một số thanh ghi như rcx và r11. Đây là quy ước **đặc thù Linux/x86-64**, không được áp nguyên xi cho Windows hoặc Linux/ARM64.

Người mới học thường nên gọi API thư viện có hợp đồng ổn định thay vì tự ghi assembly cho syscall; cách đó giúp giảm phụ thuộc ABI và lỗi bảo toàn thanh ghi.

### 5.3. Bước 3: chuyển đặc quyền

CPU thực thi cơ chế vào kernel đã thiết lập. Nó chọn điểm vào được OS cấu hình, thay đổi trạng thái đặc quyền và một số ngữ cảnh xử lý theo kiến trúc. Kernel sử dụng stack và trạng thái riêng cho đường xử lý cần đặc quyền.

Hãy phân biệt:

- Một lời gọi hàm user-space thông thường thường chỉ chuyển điều khiển tới mã user-space.
- Một syscall đi qua **ranh giới đặc quyền** tới entry của kernel.
- Một page fault hoặc interrupt cũng có thể đưa CPU vào kernel, nhưng nguyên nhân và ý nghĩa khác.

### 5.4. Bước 4: kiểm tra đầu vào không tin cậy

Kernel không được coi các con trỏ, kích thước và file descriptor do user truyền là đúng. Ví dụ yêu cầu read có thể đưa:

- fd không tồn tại hoặc đã đóng.
- count cực lớn hoặc không phù hợp với giới hạn.
- Con trỏ không được ánh xạ.
- Buffer không có quyền ghi trong user space.
- Một vùng memory bị unmap hoặc thay đổi bởi luồng khác trong quá trình xử lý.
- File descriptor không cho phép đọc.

Kernel phải có cơ chế kiểm tra/đọc-ghi vùng nhớ user theo cách an toàn, xử lý lỗi truy cập và tuân theo hợp đồng syscall.

Không nên hiểu rằng kernel có thể tin tưởng con trỏ user chỉ sau một lần kiểm tra rồi dùng không điều kiện: **đồng thời và thay đổi ánh xạ** có thể khiến tình huống phức tạp hơn.

### 5.5. Bước 5–6: thực hiện công việc

Trong thao tác đọc tệp, kernel quản lý cấu trúc mô tả tệp, vị trí đọc (nếu áp dụng), quyền truy cập và bộ nhớ đệm. Với socket, đường đọc có thể lấy dữ liệu từ buffer của networking stack. Với device file, một số xử lý được chuyển tới driver.

Nhiều đường I/O có thể chờ thiết bị, nên scheduler có thể:

~~~text
Luồng A gọi read
    |
    v
Chưa có dữ liệu -> A chuyển sang trạng thái đợi
    |
    v
Kernel chạy luồng B
    |
    v
Thiết bị hoàn thành / có dữ liệu
    |
    v
A được đánh thức
    |
    v
A tiếp tục và nhận kết quả read
~~~

Đó là một trường hợp có **context switch**. Nhưng nếu dữ liệu có sẵn và syscall xử lý nhanh, có thể trả thẳng về A mà không cần chạy B ở giữa.

### 5.6. Bước 7–9: trả kết quả và lỗi

Một syscall có thể trả số bytes đọc được, một descriptor, một giá trị trạng thái hoặc mã lỗi theo giao diện. Trên hệ POSIX, nhiều wrapper thư viện trả -1 và đặt **errno** khi thất bại; đó là hợp đồng ở mức thư viện, có thể khác cách kernel trả giá trị thô.

Cách tiếp nhận lỗi trong C:

~~~c
#include <errno.h>
#include <stdio.h>
#include <unistd.h>

ssize_t n = read(fd, buffer, count);

if (n < 0) {
    perror("read");
} else if (n == 0) {
    /* Với file thường: đã tới EOF nếu count > 0. */
} else {
    /* Có n byte dữ liệu, không nhất thiết bằng count. */
}
~~~

**read thành công có thể trả ít bytes hơn yêu cầu.** Với một lệnh read có count=0, kết quả 0 không nên được diễn giải thành EOF theo cùng cách như một lệnh đọc count dương. Với pipe/socket, kết quả còn phụ thuộc trạng thái đóng và giao thức.

## 6. Bảng ví dụ: những yêu cầu nào cần nhân?

Một số hoạt động hoàn toàn có thể làm bằng mã user-space; những hoạt động khác cần sự hỗ trợ có đặc quyền.

| Hoạt động | Có cần syscall ở mỗi lần không? | Giải thích |
| --- | --- | --- |
| Cộng hai số nguyên trong thanh ghi | Thường không | CPU user mode thực hiện trực tiếp |
| Duyệt mảng đã nằm trong RAM hợp lệ | Thường không | Đọc bộ nhớ user đã được ánh xạ |
| Gọi hàm tính factorial | Không nhất thiết | Hàm thư viện/mã ứng dụng |
| Cấp phát một object nhỏ từ heap đang có | Không nhất thiết | Allocator có thể dùng vùng đã cấp |
| Cấp thêm vùng bộ nhớ ảo | Có thể | Runtime có thể yêu cầu mmap/brk hoặc API tương ứng |
| Mở một file theo đường dẫn | Thường có | Hệ điều hành kiểm soát path, quyền, handle |
| Đọc tệp bằng Python file.read() | Không phải mỗi lần đều có một syscall | Buffering có thể phục vụ ngay trong user space |
| Gửi dữ liệu qua socket | Thường có thao tác kernel | Truy cập stack mạng, socket buffers |
| Đổi tên file | Thường cần cơ chế kernel | Thay đổi namespace của hệ thống tệp |
| Lấy thời gian | Có thể không cần syscall mỗi lần | Một số OS cung cấp vDSO hoặc cơ chế đọc user-mode |
| Truy cập trang ảo chưa sẵn sàng | Có thể gây page fault | CPU chuyển tới handler để ánh xạ/cấp trang |
| Truy cập bộ nhớ kernel từ user | Không được phép theo bảo vệ bình thường | Gây fault, không phải một syscall đọc tùy ý |
| Tạo tiến trình mới | Cần cơ chế hệ điều hành | Kernel quản lý process/thread và tài nguyên |
| In bằng printf | Không nhất thiết ở ngay lệnh printf | Thư viện có thể buffer, sau đó write lúc flush |
| Đọc giá trị từ cache của ứng dụng | Thường không | Phụ thuộc dữ liệu đã sẵn và đồng bộ của ứng dụng |

**Sai lầm thường gặp:** Đồng nhất “thao tác liên quan tới file” với “mỗi dòng mã gọi đúng một syscall”, hoặc “một lần CPU truy cập RAM” với “một syscall”. Page fault cũng có thể xảy ra khi thực thi một phép load/store bình thường, nhưng đó là **exception được CPU phát hiện**, không phải chương trình tự gọi read.

### 6.1. Một API thư viện có thể gọi nhiều syscall

Một API tạo kết nối mạng có thể thực hiện resolve DNS qua các thư viện, đọc cấu hình, gửi gói tin, tạo socket, thử nhiều địa chỉ và quản lý timeout. Một lời gọi cấp cao có thể dẫn tới **nhiều syscall** và cả mã user-space.

Ngược lại, API cấp cao có thể phục vụ từ cache mà không đi vào kernel ở lần gọi đó. Do vậy **không đếm syscall từ số hàm nguồn**; cần công cụ quan sát thích hợp nếu muốn đo.

### 6.2. Syscall không phải cùng khái niệm với system service

Một ứng dụng gọi HTTP API của một daemon cũng đang yêu cầu dịch vụ hệ thống ở **mức ứng dụng**, nhưng việc gửi request HTTP không có nghĩa đó là **một syscall HTTP**. Thường bên dưới là các syscall về socket, còn daemon chạy user space xử lý giao thức.

Trong kiến trúc microkernel, một số chức năng hệ thống được cài đặt bởi **server user-space** và ứng dụng nói chuyện với chúng qua IPC. Syscall/IPC của kernel vẫn có thể đóng vai trò chuyển quyền và chuyển thông điệp.

## 7. System call, interrupt và exception khác nhau

### 7.1. System call: yêu cầu chủ động

Một chương trình muốn đọc tệp, ngủ đợi, ánh xạ bộ nhớ hoặc làm thao tác mạng theo API có thể chủ động đi qua đường syscall. Đây là **yêu cầu đã định nghĩa** của user program.

Trên x86-64 Linux, lệnh syscall là một cơ chế chuyển đổi được dùng phổ biến. Trên các kiến trúc khác, CPU có thể cung cấp lệnh **SVC** hoặc cơ chế tương ứng. Không nên nói mọi hệ điều hành đều dùng đúng lệnh INT 0x80 hoặc syscall trên mọi CPU.

### 7.2. Interrupt: tín hiệu bất đồng bộ

Một thiết bị mạng hoàn thành nhận dữ liệu hoặc một bộ định thời cần thông báo CPU có thể tạo **interrupt**. Nó thường không do lời gọi hàm cụ thể tại vị trí đó chủ động yêu cầu.

CPU chuyển điều khiển đến handler theo quy tắc và mức ưu tiên của hệ điều hành, có thể trong ngữ cảnh đang chạy mã user hoặc kernel. Một interrupt có thể giúp kernel biết I/O đã hoàn thành và đánh thức luồng đang chờ.

### 7.3. Exception: sự kiện đồng bộ với chỉ thị

**Page fault** xảy ra khi một chỉ thị truy cập bộ nhớ gặp điều kiện cần xử lý: trang chưa hiện diện, quyền không phù hợp hoặc một điều kiện ánh xạ khác. Một phép chia cho 0 ở một số cấu hình CPU/ngôn ngữ cũng có thể dẫn tới exception phần cứng.

Một page fault **không tự đồng nghĩa lỗi lập trình**. Ví dụ lần đầu truy cập một trang đã được ánh xạ theo kiểu demand paging có thể gây fault hợp lệ, kernel cấp trang rồi cho chỉ thị chạy tiếp. Fault không thể xử lý có thể dẫn tới tín hiệu/lỗi ứng dụng (ví dụ SIGSEGV trong một số trường hợp POSIX).

### 7.4. Sơ đồ phân biệt đường vào nhân

~~~text
                         CPU đang chạy user code
                                 |
                +----------------+----------------+
                |                |                |
                v                v                v
          System call        Interrupt         Exception
          chủ động           bất đồng bộ       do chỉ thị gây ra
                |                |                |
                +----------------+----------------+
                                 |
                                 v
                    Kernel handler phù hợp
                                 |
                    +------------+------------+
                    |                         |
                    v                         v
              Xử lý xong                 Không xử lý được
                    |                         |
                    v                         v
              Tiếp tục/đổi lịch      Báo lỗi/tín hiệu/hành vi
                                     tùy kiến trúc và chính sách
~~~

Các thuật ngữ **trap, fault, exception, interrupt** có thể khác nghĩa kỹ thuật giữa kiến trúc và tài liệu. Trong bài này, ta dùng cách phân biệt mục đích chung: syscall là **giao diện yêu cầu dịch vụ**, interrupt là **thông báo bất đồng bộ**, exception là **sự kiện phát sinh khi thực thi chỉ thị**.

## 8. Mode switch không phải lúc nào cũng là context switch

Đây là một trong những điểm quan trọng nhất khi đọc tài liệu hệ điều hành.

### 8.1. Chuyển chế độ đặc quyền

Một luồng T đang chạy mã user:

~~~text
T ở user mode
   |
   | syscall
   v
T vào kernel mode
   |
   | xử lý ngắn
   v
T trở lại user mode
~~~

Luồng T có thể tiếp tục chạy từ đầu đến cuối, không phải mất CPU cho một luồng khác ở giữa. Đây là **mode transition**, không nhất thiết là **scheduler context switch**.

### 8.2. Chuyển ngữ cảnh luồng/tiến trình

Một tình huống khác:

~~~text
T1 gọi read rồi bị block
   |
   v
Kernel chọn T2 để chạy
   |
   v
T2 thực thi
   |
   v
I/O của T1 xong, T1 ready
   |
   v
Scheduler chọn T1
   |
   v
T1 trở lại user mode và tiếp tục
~~~

Ở đây có **context switch** do scheduler đổi luồng đang chạy. Một context switch có thể liên quan tới đổi register state, stack, địa chỉ ảo, cache/TLB theo kiến trúc và tối ưu; chi phí khác với một mode switch đơn giản.

### 8.3. Một page fault cũng có thể xử lý tại chỗ

Nếu kernel chỉ cần ánh xạ một trang mới vào page table và thao tác được hoàn tất nhanh, CPU có thể trả về chỉ thị đang lỗi để thử lại mà không đổi luồng. Nếu cần chờ đọc một trang từ đĩa, kernel có thể block luồng và chọn luồng khác.

**Không có công thức: “một syscall = một context switch”**. Số lượng mode transition, blocking và context switch phải được phân biệt khi đo hiệu năng.

### 8.4. Vì sao chi phí khác nhau?

Một chuyển chế độ có thể cần thực thi lệnh chuyển đặc quyền, lưu/khôi phục một phần trạng thái CPU, kiểm tra an toàn và xử lý entry/exit. Một chuyển luồng có thể phải lưu toàn bộ trạng thái cần thiết, chọn task và đổi một số cấu trúc liên quan.

Tuy nhiên chi phí thật phụ thuộc CPU, hệ điều hành, mitigations bảo mật, cache, TLB và đặc tính workload. **Không có một số nanosecond hoặc microsecond cố định** cho mọi syscall và context switch.

Không nên tối ưu chỉ để giảm số syscall mà bỏ qua số bytes truyền, số page fault, mức chờ I/O hoặc chi phí copy dữ liệu.

## 9. File descriptor: một số nguyên đại diện cho tài nguyên có quyền

Trong những hệ POSIX, **file descriptor (fd)** là một số nguyên không âm được tiến trình sử dụng để tham chiếu một đối tượng mở do kernel quản lý. fd có thể đại diện cho tệp thường, pipe, socket, thiết bị và một số loại tài nguyên khác.

### 9.1. Bảng descriptor theo tiến trình

Mô hình đơn giản:

~~~text
Process P
  File descriptor table
  +-----+-------------------------------+
  | 0   | standard input                 |
  | 1   | standard output                |
  | 2   | standard error                 |
  | 3   | opened file object -> report   |
  | 4   | socket object -> connection    |
  +-----+-------------------------------+
                 |
                 v
      Open-file description / kernel object
                 |
                 v
            File / socket / driver
~~~

Các descriptor 0,1,2 thường được ứng dụng sử dụng cho stdin, stdout, stderr, nhưng cũng có thể bị redirect, đóng hoặc tái sử dụng; không bảo đảm chúng luôn là terminal.

Một **fd là một chỉ số trong không gian descriptor của tiến trình**, không phải một con trỏ trực tiếp tới file trên đĩa. Kernel kiểm tra chỉ số này và quyền truy cập theo đối tượng liên quan.

### 9.2. open, read, write, close

~~~c
#include <fcntl.h>
#include <unistd.h>

int fd = open("lesson.txt", O_RDONLY);

if (fd == -1) {
    /* Xử lý lỗi mở file. */
} else {
    char buf[128];
    ssize_t n = read(fd, buf, sizeof buf);

    /* Kiểm tra n trước khi dùng buffer. */
    close(fd);
}
~~~

Ví dụ cho thấy chu trình. Trong chương trình thật, **phải xử lý lỗi**, read bị ngắt, read ngắn và close theo hợp đồng; không được mặc định buffer có string kết thúc bởi ký tự NUL sau read.

### 9.3. Con số fd có thể được cấp lại

Sau close(fd), kernel có thể sử dụng lại cùng số fd cho một tài nguyên khác. Vì vậy:

~~~text
fd = open("a.txt")   -> có thể trả 3
close(fd)
fd2 = open("b.txt")  -> cũng có thể trả 3
~~~

Nếu một phần code còn giữ số 3 cũ và dùng sau khi close, nó có thể vô tình thao tác lên **b.txt**. Điều đó làm **use-after-close/double-close** nguy hiểm hơn việc chỉ nhận lỗi đơn giản.

Một thiết kế tốt dùng ownership rõ ràng, đặt handle đã đóng vào trạng thái không hợp lệ, và tránh nhiều thành phần cùng nghĩ mình có trách nhiệm close.

### 9.4. dup, fork và open-file description

Một số API có thể tạo **descriptor mới cùng tham chiếu tới một open-file description**. Khi đó các descriptor có thể chia sẻ **file offset** hoặc trạng thái mở theo quy tắc POSIX.

~~~text
fd3 ----+
        |
fd7 ----+----> cùng open-file description
                  |
                  v
             file offset, flags liên quan
~~~

Ngược lại, mở lại cùng đường dẫn bằng một lần open độc lập thường tạo open-file description mới với offset riêng. Do đó **cùng file path** không nhất thiết nghĩa hai descriptor chia sẻ cùng vị trí đọc.

Điều này quan trọng khi nhiều luồng/tiến trình cùng đọc file hoặc khi kết hợp fork với fd thừa kế.

### 9.5. Close-on-exec và quyền thừa kế

Một tiến trình thực hiện exec có thể giữ lại một số descriptor nếu không có cơ chế close-on-exec phù hợp. Nếu ứng dụng vô tình để một fd nhạy cảm được thừa kế sang chương trình khác, chương trình mới có thể giữ quyền truy cập ngoài dự định.

Trên hệ POSIX, **FD_CLOEXEC** và những API tạo descriptor có hỗ trợ flag tương ứng giúp tránh một số tình huống rò rỉ quyền qua exec. Cần chọn API và cách đặt flag **nguyên tử khi có thể** trong môi trường nhiều luồng; tạo fd rồi đặt flag sau có thể có cửa sổ race trong những thiết kế cụ thể.

**Một handle không chỉ tiêu thụ tài nguyên mà còn đại diện cho quyền** đối với đối tượng đã mở.

## 10. Đọc và ghi: kết quả một phần và vòng lặp I/O

### 10.1. read không cam kết trả đúng count bytes

Một lời gọi read(fd, buffer, count) thành công có thể trả \(n\) với:

\[
0\le n\le count.
\]

Khi count dương, n=0 thường có nghĩa EOF đối với file thường; với pipe/socket, ngữ nghĩa EOF hoặc trạng thái kết thúc nguồn cũng quan trọng. Với count=0, kết quả trả 0 không phải bằng chứng EOF.

Lý do đọc ngắn có thể gồm:

- Dữ liệu còn ít hơn yêu cầu tại thời điểm đọc.
- Đầu vào là pipe, terminal hoặc socket.
- Hệ thống trả dữ liệu sau khi có tín hiệu hoặc theo hợp đồng I/O.
- Giao thức/thư viện đặt giới hạn riêng.

Không được giả định “đã xin 4096 thì chắc chắn có 4096 bytes”.

### 10.2. Ghi có thể ghi ít bytes hơn

Tương tự, write(fd, data, count) có thể trả một số bytes dương **nhỏ hơn count** nếu đã ghi được một phần. Khi đó phải xác định phần nào đã được chấp nhận và tiếp tục theo chính sách, không lặp lại nguyên buffer vì có thể **ghi trùng phần đầu**.

Một vòng ghi khái niệm trong C:

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const unsigned char *buf, size_t len) {
    size_t done = 0;

    while (done < len) {
        ssize_t n = write(fd, buf + done, len - done);

        if (n > 0) {
            done += (size_t)n;
            continue;
        }

        if (n == -1 && errno == EINTR) {
            continue;
        }

        /* n==0 không tiến triển hoặc lỗi khác.
           Với fd nonblocking, EAGAIN cần đợi readiness. */
        return -1;
    }

    return 0;
}
~~~

Ví dụ này minh họa mẫu **tiếp tục từ offset đã ghi**. Trong hệ thực tế còn phải đảm bảo mỗi lần gọi không vượt giới hạn transfer của OS và xử lý EAGAIN/EWOULDBLOCK cho fd nonblocking. Không dùng vòng lặp bận khi write trả EAGAIN.

### 10.3. EINTR: syscall bị tín hiệu ngắt

Trên một số API kiểu POSIX, một blocking syscall có thể bị tín hiệu ngắt và trả lỗi EINTR. Một số thao tác có thể được runtime hoặc OS tự khởi động lại tùy quy tắc, signal handler và flag như SA_RESTART.

**Không biến thành quy tắc “bất cứ EINTR thì retry toàn bộ thao tác bất kỳ”**. Phải đọc hợp đồng:

- Với read/write, có thể đã truyền một phần và trả số bytes dương thay vì EINTR theo quy tắc.
- Với thao tác có tác dụng bên ngoài khó lặp an toàn, cần idempotency và xác định trạng thái.
- Với deadline/cancellation, retry phải tôn trọng tổng thời gian còn lại.

Một vòng retry chỉ đúng khi chương trình biết cách không lặp lại phần đã hoàn thành.

### 10.4. EAGAIN và nonblocking I/O

Khi fd ở chế độ **nonblocking**, read/write có thể báo chưa thể hoàn tất ngay (thường qua EAGAIN/EWOULDBLOCK, tùy API). Điều đó không tự là lỗi dữ liệu hay kết nối bị hỏng. Ứng dụng có thể đăng ký chờ **readiness** qua poll/select/epoll/kqueue hoặc framework tương ứng rồi thử tiếp.

~~~text
nonblocking read
      |
      +-- có dữ liệu -> trả bytes
      |
      +-- chưa có -> EAGAIN
                       |
                       v
                 Đăng ký chờ readiness
                       |
                       v
                 Thử lại khi phù hợp
~~~

Readiness không cam kết lần đọc tiếp theo sẽ nhận **toàn bộ thông điệp**. Với nhiều luồng hoặc nhiều consumer, điều kiện có thể thay đổi trước khi thao tác thực sự diễn ra.

### 10.5. Với TCP, bytes khác message

**TCP là một dòng byte có thứ tự**, không duy trì ranh giới thông điệp do ứng dụng tạo ra. Hai lần send có thể được phía nhận quan sát trong một lần recv hoặc nhiều lần recv.

Nếu ứng dụng có message, phải xây dựng **framing**:

- Độ dài tiền tố (length prefix).
- Dấu kết thúc dòng, với escaping/quy tắc rõ.
- Header và kích thước phần thân theo một giao thức.
- Định dạng đã chuẩn hóa như HTTP theo quy tắc tương ứng.

Một syscall recv không phải “nhận đúng một tin nhắn”. Nếu yêu cầu chính xác 1000 bytes, cần vòng đọc có giới hạn và xử lý EOF/timeout.

### 10.6. Đóng tài nguyên không chứng minh giao dịch đã thành công

Close một file, socket hoặc connection không tự bảo đảm:

- Dữ liệu đã sync bền vững trên thiết bị.
- Server đã xử lý yêu cầu.
- Transaction DB đã commit.
- Bên nhận đã đọc toàn bộ nội dung.
- Không có tác dụng phụ trùng do retry.

Đó là **những mức cam kết khác nhau**. Xác định “thành công” phải dựa trên hợp đồng từng tầng: user code, wrapper, kernel I/O, giao thức và nghiệp vụ.

## 11. Bộ nhớ user và kernel: sao chép, kiểm tra và page fault

### 11.1. Con trỏ user là dữ liệu đầu vào không tin cậy

Một chương trình có thể truyền pointer và length vào syscall. Ví dụ read(fd, buf, len) yêu cầu kernel **ghi tối đa len bytes vào buf**. Nếu buf không được ánh xạ hợp lệ hoặc không writable, kernel phải từ chối/đi theo quy tắc lỗi thay vì tùy tiện ghi vào vùng supervisor hoặc tiến trình khác.

Về nguyên tắc kernel xử lý con trỏ user bằng các cơ chế kiểm tra và truy cập bộ nhớ user thích hợp, có thể gồm các helper tương tự **copy_from_user/copy_to_user** trong những hệ có API tương ứng. Các helper cụ thể và cơ chế fault-handling khác nhau giữa OS.

### 11.2. Vì sao không được giải tham chiếu tùy tiện?

Một con trỏ user có thể:

- Bằng NULL hoặc chưa được ánh xạ.
- Trỏ tới trang chỉ đọc dù syscall định ghi.
- Trỏ tới vùng bị unmap bởi luồng khác.
- Nằm gần cuối vùng hợp lệ, khiến buffer len dài vượt sang vùng cấm.
- Trỏ tới vùng mà việc truy cập gây page fault hợp lệ cần xử lý thêm.
- Thay đổi nội dung **giữa thời điểm kiểm tra và thời điểm dùng**.

Kernel phải xử lý từng tình huống theo thiết kế bảo vệ, tránh crash toàn hệ thống bởi dữ liệu đầu vào do ứng dụng cung cấp.

### 11.3. EFAULT và việc kiểm tra lỗi

Với một số syscall POSIX, lỗi địa chỉ bộ nhớ user không hợp lệ có thể được biểu diễn bằng **EFAULT**. Nhưng không nên tự giả định **mọi** pointer sai luôn tạo cùng lỗi; ngữ nghĩa và khả năng đã đọc/ghi một phần phụ thuộc syscall và OS.

Ở tầng ứng dụng, **không được tiếp tục dùng buffer như thể đã nhận đủ dữ liệu** sau một syscall trả lỗi hoặc chỉ trả một phần.

### 11.4. Time-of-check to time-of-use (TOCTOU)

Khi kernel hoặc một chương trình kiểm tra một trạng thái rồi sử dụng nó ở thời điểm sau, trạng thái có thể thay đổi giữa hai thời điểm.

Ví dụ ở cấp ứng dụng:

~~~text
1. Kiểm tra path /tmp/report.txt an toàn.
2. Tiến trình khác thay đổi path/symlink trong thư mục chia sẻ.
3. Mở path /tmp/report.txt.
4. Có thể mở một đối tượng khác với đối tượng đã kiểm tra.
~~~

Đây là **race điều kiện kiểm tra–sử dụng**. Một phương án tốt hơn thường là mở đối tượng theo một API an toàn và thao tác trên **handle đã mở**, kết hợp các flag/quy tắc liên quan như relative path, no-follow hoặc kiểm tra đối tượng sau khi mở tùy hệ điều hành.

Tương tự, kernel phải cẩn thận khi kiểm tra dữ liệu từ user: nếu dữ liệu đó có thể thay đổi sau kiểm tra, cần có chiến lược copy/pin/locking hoặc giao thức tương ứng để không dùng một trạng thái khác với trạng thái đã xác thực.

### 11.5. Sao chép dữ liệu qua ranh giới tốn chi phí

Một syscall chuyển dữ liệu từ kernel buffer sang user buffer hoặc ngược lại có thể cần **copy bytes**. Nếu một API truyền n bytes và thật sự thực hiện copy tuyến tính, chi phí copy thường có thành phần tỷ lệ với n trong mô hình phù hợp:

\[
T(n)\approx T_{\text{entry}}+T_{\text{validation}}+T_{\text{I/O}}+T_{\text{copy}}(n).
\]

Đây là mô hình phân tích, không phải công thức đo bắt buộc. Một số đường I/O dùng page cache, DMA, memory mapping, zero-copy hoặc chuyển quyền sử dụng buffer, làm số lần copy thay đổi.

Không nên đồng nhất **số syscall ít** với **zero-copy** hoặc với **độ trễ thấp** nếu chưa xem toàn bộ đường dữ liệu.

## 12. Bộ nhớ ảo, page fault và mmap

### 12.1. Truy cập một trang có thể khiến kernel làm việc mà không có syscall do ứng dụng gọi

Khi chương trình đọc một địa chỉ ảo hợp lệ nhưng trang vật lý chưa sẵn sàng, CPU có thể gây **page fault**. Kernel xem thông tin ánh xạ và quyết định:

- Cấp một trang mới rồi ánh xạ.
- Đọc dữ liệu từ file-backed mapping hoặc nguồn khác.
- Dùng cơ chế copy-on-write nếu thao tác ghi yêu cầu bản riêng.
- Từ chối nếu địa chỉ hoặc quyền không hợp lệ.

Nếu fault được xử lý, chỉ thị có thể được thử lại. Một lỗi quyền không thể phục hồi có thể gây tín hiệu/lỗi tiến trình.

### 12.2. Demand paging

**Demand paging** cho phép một trang chưa cần thiết có thể không chiếm trang RAM ngay tại thời điểm khai báo ánh xạ. Khi được truy cập lần đầu, kernel mới thực hiện những thao tác cần thiết.

Điều đó giúp giảm cấp phát thực tế cho những vùng không bao giờ dùng, nhưng có thể phát sinh **page-fault overhead** khi lần đầu truy cập. Việc cấp phát bộ nhớ ảo khác với số trang vật lý đang thực sự được dùng.

### 12.3. mmap: ánh xạ chứ không tự đọc toàn bộ file

Trên những hệ có API mmap, ứng dụng có thể yêu cầu ánh xạ file hoặc vùng bộ nhớ vào không gian địa chỉ ảo. Sau đó, code truy cập dữ liệu qua **load/store của CPU**, thay vì gọi read riêng cho mỗi lần xem một byte.

~~~text
User program
    |
    | mmap request
    v
Kernel tạo ánh xạ
    |
    v
User virtual address range
    |
    | CPU load/store thông thường
    v
MMU/page fault/page cache khi cần
~~~

**mmap không có nghĩa bỏ qua kernel**: tạo ánh xạ phải qua cơ chế OS, page fault có thể vào kernel và quyền truy cập vẫn được MMU kiểm tra.

### 12.4. Shared vs private mapping

Một ánh xạ có thể có ngữ nghĩa **shared** hoặc **private/copy-on-write** tùy API và hệ điều hành. Trong một số hệ, MAP_SHARED cho phép thay đổi được phản ánh tới tài nguyên chia sẻ theo điều kiện; MAP_PRIVATE cho phép thay đổi cục bộ theo cơ chế copy-on-write, không cập nhật file nguồn theo cùng cách.

Các chi tiết về đồng bộ ra đĩa, thứ tự hiển thị giữa tiến trình và lỗi I/O **không thể suy chỉ từ tên shared/private**. Cần xem hợp đồng mmap/msync và loại file.

### 12.5. Copy-on-write khi tạo tiến trình

Một số cơ chế fork trên hệ Unix-like có thể cho tiến trình cha và con **ban đầu chia sẻ các trang vật lý** ở chế độ bảo vệ phù hợp. Khi một bên ghi trang, page fault kích hoạt việc tạo bản riêng theo **copy-on-write (COW)**.

Điều này giúp tạo tiến trình hiệu quả hơn so với sao chép toàn bộ RAM ngay lập tức trong nhiều trường hợp. Nhưng fork vẫn có chi phí về page table, trạng thái process và các tài nguyên khác; không có bảo đảm O(1) cho mọi chi phí tạo tiến trình.

### 12.6. Buffer cache và page cache

Hệ điều hành có thể giữ nội dung file trong **page cache**, nên một read tiếp theo không nhất thiết đi tới thiết bị lưu trữ vật lý. Kernel quản lý cache theo chính sách, và bộ nhớ có thể được dùng lại khi cần.

Vì vậy một phép đọc tệp không tự hàm ý một lần truy cập SSD; cũng không thể bảo đảm mọi lần read đều nhanh như truy cập RAM. Cần quan sát workload, cache hit, số page fault, I/O queue và kích thước file.

## 13. Tiến trình, luồng và syscalls quản lý vòng đời

### 13.1. Program, process và thread khác nhau

- **Program** thường là mã và dữ liệu có thể được thực thi, ví dụ tệp chương trình trên đĩa.
- **Process** là thực thể thực thi có không gian địa chỉ và tài nguyên được OS quản lý.
- **Thread** là luồng điều khiển có trạng thái thanh ghi và stack riêng, thường chia sẻ không gian địa chỉ/tài nguyên của process.

Một process có thể có nhiều thread. Nhiều thread trong cùng process thực thi user code và có thể cùng gọi syscall. **Một syscall không tự tạo thread mới.**

### 13.2. fork: tạo process con trong hệ Unix-like

Ở những hệ cung cấp fork(), một tiến trình con được tạo theo quy tắc thừa kế trạng thái nhất định:

~~~text
Parent process
    |
    | fork()
    +------------------+
    |                  |
    v                  v
Parent tiếp tục       Child tiếp tục
(ret > 0)             (ret == 0)
    |                  |
    v                  v
Có thể wait()         Có thể exec() hoặc
con kết thúc          thực thi nhánh con
~~~

Trong API fork kiểu POSIX:
- Ở parent, thành công trả **PID của child**.
- Ở child, giá trị trả là **0**.
- Khi thất bại, parent có thể nhận -1 và errno theo hợp đồng.

Quy tắc thừa kế fd, signal, memory và locks có nhiều chi tiết. Trong chương trình đa luồng, thao tác trong child sau fork trước exec phải đặc biệt thận trọng theo POSIX và runtime.

### 13.3. execve: thay hình ảnh chương trình

Một cơ chế exec **thay thế hình ảnh chương trình đang chạy trong một process** bằng chương trình mới. Nếu thành công, nó không quay lại đoạn code cũ như lời gọi hàm thông thường. Một số tài nguyên/thuộc tính được giữ theo chính sách; descriptor có close-on-exec có thể bị đóng.

~~~text
Shell process
    |
    | fork / spawn theo hệ
    v
Child process
    |
    | exec chương trình mục tiêu
    v
Process chạy mã mới
    |
    | exit
    v
Parent lấy trạng thái bằng wait
~~~

Đây là mô hình minh họa; shell/OS có thể dùng API khác. Windows không tạo process theo chính xác quy trình fork+exec của Unix.

### 13.4. wait và zombie

Trên hệ Unix-like, khi child chấm dứt, kernel có thể giữ **thông tin kết thúc** để parent thu nhận bằng wait/waitpid. Trong giai đoạn ấy child có thể là **zombie**: phần lớn tài nguyên thực thi đã được thu hồi nhưng còn mục trạng thái để parent hoặc cơ chế reaper xử lý.

Zombie **không đồng nghĩa process vẫn chạy CPU và giữ mọi file descriptor**. Không gọi wait khi cần có thể làm tích lũy các mục trạng thái tiến trình đã kết thúc.

### 13.5. PID có thể được tái sử dụng

PID không phải định danh bất biến vĩnh viễn. Hệ điều hành có thể cấp lại số PID cho process khác sau khi process cũ chấm dứt và được dọn. Nếu giữ một PID cũ rồi tác động vào nó rất lâu sau, chương trình có thể nhắm nhầm process mới.

Một số hệ cung cấp **handle/pidfd** hoặc cơ chế tham chiếu ổn định hơn trong phạm vi thích hợp. Quản lý vòng đời process cần phân biệt danh tính đang còn sống, trạng thái đã kết thúc và khả năng PID reuse.

## 14. Tín hiệu, scheduler và khả năng tạm dừng

### 14.1. Signal khác syscall thông thường

Trong hệ POSIX, signal là một cơ chế thông báo/sự kiện có ngữ nghĩa riêng. Process có thể yêu cầu gửi signal qua cơ chế OS; kernel cũng có thể phân phối signal do một lỗi như truy cập bộ nhớ bất hợp lệ.

Signal handler có thể chạy bất đồng bộ với luồng chương trình và bị giới hạn những thao tác an toàn. Không nên coi signal chỉ là một lệnh gọi hàm đồng bộ.

### 14.2. Async-signal-safety

Trong signal handler bất đồng bộ trên hệ POSIX, không thể tùy tiện gọi mọi hàm thư viện như printf, malloc hoặc giữ mutex mà không kiểm tra **async-signal-safety**. Thư viện có thể đang ở trạng thái chưa nhất quán khi bị ngắt; gọi lại hàm không an toàn có thể gây deadlock hoặc hỏng trạng thái.

Các thiết kế thường đặt một cờ theo quy tắc, ghi vào pipe/eventfd trong môi trường phù hợp hoặc để event loop xử lý phần việc nặng ở một ngữ cảnh bình thường. Không nên thực hiện một giao dịch DB dài trong signal handler.

### 14.3. Blocking syscall không nghĩa CPU ngừng làm việc

Nếu luồng A block vì chờ I/O, kernel có thể chọn luồng khác chạy:

~~~text
Thread A: read socket -> chờ
Thread B: tính toán -> chạy
Thread C: sẵn sàng -> có thể được chọn
~~~

Trên một CPU core, các luồng vẫn có thể luân phiên tiến triển; trên nhiều core có thể song song theo điều kiện. Đồng bộ đúng vẫn cần thiết để tránh race condition.

### 14.4. Syscall và hủy tác vụ

Một syscall bị ngắt hoặc một process nhận tín hiệu dừng **không đồng nghĩa mọi tác dụng đã thực hiện bị đảo ngược**. Cần xét:

- Đã truyền một phần bytes chưa?
- Runtime có restart tự động?
- Deadline hoặc timeout còn không?
- Descriptor/socket/lock có được release đúng?
- Giao dịch bên kia đã commit hay chưa?

Thu dọn tài nguyên và tính đúng của tác dụng nghiệp vụ là hai câu hỏi khác nhau.

## 15. Quyền hệ điều hành: bảo vệ ở ranh giới syscall

### 15.1. User mode khác danh tính tài khoản

Có hai nghĩa khác nhau:

1. **User mode:** mức đặc quyền thực thi CPU của mã.
2. **User identity:** tài khoản và quyền dùng để quyết định truy cập.

Một ứng dụng của tài khoản quản trị viên vẫn thường chạy phần lớn mã ở **user mode**. Quyền tài khoản mạnh không đồng nghĩa bản thân code ứng dụng chuyển thành kernel mode.

Một chương trình không đặc quyền vẫn có quyền **gọi** syscall; nhân kiểm tra hành động cụ thể có được phép hay không.

### 15.2. Quyền tệp

Khi mở tệp, các thành phần của OS xử lý:

- Đường dẫn và đối tượng được tham chiếu.
- Danh tính và quyền của process.
- Quyền đối tượng và thư mục.
- Chế độ yêu cầu đọc, ghi, tạo, truncate hay thực thi.
- Chính sách bổ sung như ACL, MAC hoặc sandbox.

Một đường dẫn có thể chứa symlink, thành phần mount hoặc đối tượng thay đổi do cạnh tranh đồng thời; chỉ nhìn chuỗi path không đủ để chứng minh quyền thao tác trên đối tượng cuối.

### 15.3. Quyền gắn với file descriptor

Một descriptor đã mở có thể mang quyền truy cập đối tượng theo chế độ và chính sách của OS. Việc đổi tên file hoặc đổi một số thuộc tính đường dẫn **không nhất thiết** làm descriptor đã mở mất hiệu lực ngay.

Một fd bị thừa kế hoặc truyền tới process khác có thể đưa theo quyền đáng kể. Vì thế cần quản lý **close-on-exec, quyền chuyển giao handle và IPC** phù hợp.

### 15.4. Least privilege và capability

Nguyên tắc **least privilege** yêu cầu chỉ cấp những quyền cần thiết trong thời gian cần thiết. Các cơ chế hỗ trợ có thể gồm:

- Quyền user/group và ACL.
- Mandatory access control hoặc policy sandbox.
- Capabilities cho một số nhóm đặc quyền.
- Hạn chế các syscall được phép.
- Broker process giữ quyền mạnh và cung cấp API hẹp.
- User namespace, isolation và quota.

Những cơ chế này không đồng nhất. Linux capabilities cho phép chia một số đặc quyền trước đây tập trung ở superuser, nhưng **không tự biến process user-space thành mã kernel**.

### 15.5. seccomp

Trên Linux, **seccomp** cung cấp những cơ chế giới hạn các syscall của process theo chính sách. Một policy có thể cho phép, từ chối hoặc chọn một số hành động khác tùy giao diện được sử dụng.

Giới hạn syscall giúp giảm bề mặt tấn công nhưng không thay cho phân quyền file hay kiểm tra nghiệp vụ. Process vẫn có thể gây tác dụng thông qua những syscall được cho phép và fd đã được cấp sẵn.

Không nên viết allowlist syscall dựa vào việc nhìn những lời gọi API cấp cao rồi đoán, vì runtime có thể dùng syscall phụ cho bộ nhớ, tín hiệu, luồng hoặc I/O.

### 15.6. Container và kernel host

Container thông thường có thể dùng **namespaces** và **cgroups** cùng các chính sách khác để cách ly tiến trình. Process trong container vẫn chạy code user-space và syscall của nó được xử lý bởi **kernel host**:

~~~text
Process trong container ở user mode
             |
             | syscall
             v
Host kernel
  - kiểm tra namespace/quyền/policy
  - điều phối tài nguyên host
             |
             v
Đối tượng được phép truy cập
~~~

Container không mặc nhiên có một kernel độc lập cho từng ứng dụng. Một runtime cô lập đặc biệt có thể thêm tầng bảo vệ khác, nhưng cần xem kiến trúc thực tế.

### 15.7. Máy ảo và guest kernel

Trong một máy ảo, guest OS thường có **guest kernel riêng**. Process chạy user mode trong guest gọi syscall vào **guest kernel**, dưới cơ chế ảo hóa do hypervisor hỗ trợ.

~~~text
Ứng dụng guest (user mode)
             |
             | syscall theo ABI của guest
             v
Guest kernel
             |
             | Tương tác thiết bị ảo khi cần
             v
Hypervisor / host bên dưới
~~~

Khác biệt quan trọng:
- Container thường **chia sẻ kernel host**.
- VM thông thường **chạy guest kernel** riêng trong một môi trường ảo hóa.

Không thể nói mọi syscall của ứng dụng trong VM đi thẳng vào kernel host theo cùng đường với container.

## 16. API hệ điều hành và khả năng di động

### 16.1. Syscall, libc và POSIX

**POSIX** chuẩn hóa một tập hành vi và giao diện hệ Unix-like. Thư viện libc có thể cung cấp các hàm API ấy, nhiều hàm gọi syscall khi cần.

Tuy nhiên:
- Không phải hàm POSIX nào cũng là syscall.
- Không phải syscall Linux nào cũng là API POSIX.
- Một API có thể gọi **nhiều syscall** hoặc xử lý ở user space.
- Syscall ABI thay đổi giữa kiến trúc CPU/OS.
- Tên syscall number không phải API ổn định xuyên mọi hệ.

### 16.2. Windows API khác Linux syscall ABI

Trên Windows, các ứng dụng thường dùng những API được hỗ trợ như **Win32 API**, đi qua các lớp runtime và giao diện tới Windows kernel theo thiết kế NT.

Cách dùng các syscall number nội bộ không phải giao diện ổn định để hardcode trong ứng dụng đa phiên bản. Một chương trình đa nền tảng nên dùng API được tài liệu hóa, không dựa vào số syscall/offset nội bộ.

Một thao tác đọc tệp có thể dùng CreateFile/ReadFile trên Windows, khác với open/read POSIX, dù đều yêu cầu OS quản lý handle và quyền.

### 16.3. macOS và Unix-like

macOS/Darwin có các thành phần BSD/Mach, nhưng không dùng y nguyên Linux syscall ABI. Những tiện ích như epoll hoặc các giao diện /proc của Linux không mặc nhiên có mặt trên mọi Unix-like; một số hệ dùng cơ chế khác như kqueue.

### 16.4. Ngôn ngữ bậc cao chỉ che được một phần khác biệt

Python hoặc Java có thư viện đa nền tảng nhưng vẫn chịu khác biệt về:

- Quyền file, symlink và encoding đường dẫn.
- Quản lý process, signal và subprocess.
- Cấu hình networking.
- Socket timeout, buffering và async I/O.
- Hành vi rename/locking/durability.
- Cách quản lý handle và lỗi.

Một thiết kế portable cần **hợp đồng hành vi và test trên OS được hỗ trợ**, không chỉ dùng một tên hàm giống nhau.

## 17. Bảo vệ nhân và các giới hạn bảo mật

### 17.1. Lỗi kernel có mức tác động lớn

Ranh giới phần cứng có thể ngăn một ứng dụng ghi nhầm vào trang kernel, nhưng một lỗi memory-safety trong mã kernel hoặc driver có thể nghiêm trọng vì code đang chạy với đặc quyền mạnh.

Các biện pháp phòng ngừa thường gồm:
- Kiểm tra tham số, con trỏ và kích thước.
- Truy cập bộ nhớ user bằng helper an toàn.
- Giới hạn quyền và kiểm tra cấu trúc dữ liệu.
- Giảm bề mặt chức năng khi phù hợp.
- Phân tích tĩnh, fuzzing và hardening.
- Kiểm tra đồng thời/race và lifetime đối tượng.

**Kernel là thành phần được tin cậy theo mô hình**, nhưng không có nghĩa kernel không thể có lỗi.

### 17.2. KPTI và side-channel

Một số tấn công **side-channel** dựa trên thời gian/cache/vi kiến trúc có thể làm lộ thông tin dù quyền truy cập ở mức kiến trúc vẫn cấm. Trên những hệ/CPU phù hợp, **KPTI (Kernel Page Table Isolation)** giảm các ánh xạ kernel có mặt khi user code chạy, giúp giảm một số rủi ro tương ứng.

Những biện pháp này có thể ảnh hưởng chi phí chuyển user/kernel. Không được khẳng định mọi hệ đều ánh xạ kernel theo cùng cách hoặc KPTI loại bỏ toàn bộ side-channel.

### 17.3. Phân biệt các cơ chế bảo vệ

- **Page permissions:** quyền read/write/execute và user/supervisor.
- **ASLR:** ngẫu nhiên hóa những phần của bố trí địa chỉ.
- **NX/DEP:** chống thực thi code ở những vùng không được phép.
- **Sandbox và syscall filtering:** giới hạn hành động mà process có thể yêu cầu.
- **Quyền ứng dụng:** kiểm tra người gọi có được phép xem/sửa dữ liệu nghiệp vụ không.

Các lớp có mục tiêu khác nhau. Một API được OS cho phép đọc một file vẫn có thể sai về **phân quyền nghiệp vụ** nếu ứng dụng đọc file đó cho một người dùng không có quyền.

### 17.4. Kernel boundary là ranh giới dữ liệu không tin cậy

Kernel phải đối xử với các tham số user có thể điều khiển như đầu vào không tin cậy: syscall number, pointer, length, fd, flags, nội dung cấu trúc hoặc request gửi tới driver.

Đây cũng là bài học cho ứng dụng: dữ liệu từ HTTP request hoặc file đầu vào phải được kiểm tra **kiểu, miền, quyền và ý nghĩa**, không thể chỉ dựa vào type annotation hoặc vào một syscall đã trả thành công.

## 18. Hiệu năng syscall: entry overhead, batching và dữ liệu truyền

### 18.1. Vì sao syscall có chi phí?

Một phép cộng thông thường có thể thực hiện ở user mode với dữ liệu đã có trong CPU. Một syscall thường yêu cầu **chuyển qua ranh giới đặc quyền**, kiểm tra tham số, tra cứu object, thực hiện công việc và trở về.

Một mô hình khái niệm:

\[
T_{\text{syscall}}
\approx T_{\text{entry/exit}}+T_{\text{validation}}
+T_{\text{work}}+T_{\text{wait}}+T_{\text{copy}}.
\]

Các thành phần không phải lúc nào cũng độc lập; đây không phải công thức đo bắt buộc. Một lời gọi lâu có thể do **chờ thiết bị** chứ không phải chỉ phí chuyển user/kernel.

### 18.2. Buffering giảm số lượt qua ranh giới

Nếu mỗi lần ghi một byte bằng syscall riêng, để gửi n bytes có thể cần n lần entry/exit. Gom vào các khối B bytes giúp số lời gọi lý tưởng hóa giảm về:

\[
\left\lceil\frac{n}{B}\right\rceil.
\]

Thực tế còn có partial write, giới hạn kernel, tín hiệu và buffering của thư viện. Ví dụ:

~~~python
def write_lines(path: str, lines: list[str]) -> None:
    with open(path, "w", encoding="utf-8") as file:
        for line in lines:
            file.write(line)
~~~

file.write là API ở tầng Python; mỗi lần gọi nó **không nhất thiết tạo một syscall write** do lớp buffering có thể gộp dữ liệu. Giảm syscall không nên bằng cách bỏ qua kiểm tra lỗi flush/close.

### 18.3. Batching ở cơ sở dữ liệu và mạng

Nếu ứng dụng hỏi DB 1000 lần để lấy 1000 học viên, chi phí mỗi round-trip có thể tích lũy. Một JOIN hoặc batch query phù hợp có thể giảm số lượt giao tiếp. Nhưng batch quá lớn có thể làm tăng RAM, độ trễ trước kết quả đầu, chi phí transaction và xử lý lỗi.

**Đo đạc** là cần thiết để chọn kích thước lô. Không nên xem “lô lớn nhất” luôn nhanh nhất.

### 18.4. Zero-copy không phải không có kernel

Một số đường I/O như sendfile hoặc các cơ chế truyền trang có thể giảm số lần sao chép dữ liệu giữa user buffer và kernel buffer.

~~~text
Đường thông thường:
  File/page cache -> user buffer -> socket buffer/network

Đường giảm copy:
  File/page cache ------> socket/network
~~~

Không phải mọi thiết bị, kernel và loại file đều hỗ trợ cùng tối ưu. Zero-copy không có nghĩa **không có syscall**, không có validation, hoặc tuyệt đối không có copy ở mọi tầng. Đôi khi phải quản lý page pinning và lifetime buffer cẩn thận hơn.

### 18.5. vDSO và thời gian

Trên một số Linux environment, **vDSO** cho phép thực hiện một số hàm lấy thông tin hệ thống ngay từ user mode theo cách được OS hỗ trợ, tránh syscall trap mỗi lần. Một ví dụ có thể là những biến thể của clock_gettime tùy kiến trúc và clock type.

**Không mặc định** mọi lời gọi lấy giờ đều vào kernel, hoặc mọi OS có cùng cơ chế vDSO.

### 18.6. Đo đúng loại chi phí

Để đánh giá hiệu năng cần xem:

- Wall-clock latency và CPU time.
- Chờ I/O so với thời gian CPU thực thi.
- Số syscall theo loại và latency tương ứng.
- Context switch, page fault và cache miss.
- Throughput, memory peak, P95/P99 dưới tải.
- Chi phí network và việc đọc từ page cache hay thiết bị.

Một chương trình dùng ít syscall vẫn có thể chậm vì đọc dữ liệu rất lớn hoặc thuật toán \(O(n^2)\). Sự phân biệt user/kernel giúp **đặt đúng câu hỏi hiệu năng**, không tạo một quy tắc tối ưu tuyệt đối.

## 19. I/O bất đồng bộ, readiness và completion

### 19.1. Blocking I/O

Nếu một thread gọi blocking read trong khi chưa có dữ liệu, kernel có thể đặt thread vào trạng thái đợi rồi chạy thread khác:

~~~text
T1 gọi read -> chờ dữ liệu
      |
      v
Scheduler chạy T2
      |
      v
Dữ liệu đến / I/O hoàn thành
      |
      v
Đánh thức T1
      |
      v
T1 được chọn chạy và nhận kết quả
~~~

Blocking I/O không đồng nghĩa cả CPU dừng làm việc; các thread khác có thể tiến triển.

### 19.2. Nonblocking I/O

Với fd nonblocking, một thao tác có thể trả ngay với dữ liệu sẵn có hoặc lỗi trạng thái như EAGAIN/EWOULDBLOCK khi chưa thể tiến hành. Event loop có thể chờ readiness qua các API:

- select/poll ở hệ hỗ trợ.
- epoll trên Linux.
- kqueue trên một số hệ BSD/macOS.
- Những cơ chế thông báo tương ứng ở OS khác.

Không thể coi tất cả là cùng một syscall hay đồng nhất điều kiện sẵn sàng ở mọi loại fd.

### 19.3. Event loop

~~~text
Đăng ký các socket cần theo dõi
           |
           v
Đợi kernel báo readiness
           |
           v
Xử lý socket đang sẵn sàng
           |
           v
Cập nhật state của kết nối
           |
           +----> trở lại vòng lặp
~~~

Một event loop có thể xử lý nhiều kết nối mà không cần một thread cho từng kết nối. Nhưng callback CPU nặng vẫn có thể chặn event loop; cần chính sách fairness và giới hạn buffer/queue.

### 19.4. epoll level-triggered và edge-triggered

Trên Linux, epoll có các mô hình notification:

- **Level-triggered:** readiness còn đúng có thể tiếp tục được báo theo giao thức API.
- **Edge-triggered:** notification liên quan thay đổi trạng thái; thông thường cần thao tác nonblocking tới EAGAIN theo mẫu phù hợp.

Một lỗi phổ biến với edge-triggered là nhận event rồi chỉ đọc một phần, để dữ liệu trong buffer mà không chắc có event mới đánh thức lại. Cần hiểu kỹ hợp đồng và vòng đọc.

### 19.5. Readiness không phải I/O completion

**Readiness** báo khả năng một thao tác có thể tiến triển ở điều kiện hiện tại. Nó không cam kết một lần recv trả đủ message.

**Completion** thường báo trạng thái của một thao tác đã được gửi cho hệ thống thực hiện. Một số API như IOCP trên Windows hoặc io_uring trong Linux phù hợp hỗ trợ các mô hình completion khác nhau. Buffer lifetime, cancellation, thứ tự và lỗi đều có hợp đồng riêng.

### 19.6. await không phải tên một syscall

~~~python
import asyncio


async def wait_a_moment():
    await asyncio.sleep(0.01)
    return "done"
~~~

await là một phần cơ chế bất đồng bộ ở mức ngôn ngữ/runtime; **không phải một syscall có tên await**. Runtime có thể dùng timer, event loop và syscall phía dưới.

Một chương trình async không tự bảo đảm không có đoạn blocking, không có syscall, hoặc không có memory pressure. Cần quan sát event loop, queue và các adapter đang dùng.

### 19.7. Backpressure

Khi ứng dụng nhận dữ liệu nhanh hơn khả năng xử lý, buffer và queue có thể tăng không giới hạn nếu thiếu chính sách. Nên dùng:

- Giới hạn kích thước request/frame.
- Giới hạn concurrent tasks/connections.
- Queue có dung lượng hữu hạn và chính sách từ chối/chờ.
- Cơ chế pause/resume đọc.
- Deadline và idle timeout.
- Giám sát bytes pending và memory peak.

Đây là cầu nối giữa **syscall**, **cấu trúc dữ liệu hàng đợi**, **thuật toán lập lịch** và khả năng chịu tải.

## 20. Quan sát syscall và tìm điểm nghẽn

### 20.1. strace trên Linux

Trong một môi trường Linux thích hợp, một lệnh minh họa:

~~~bash
strace -e trace=openat,read,write,close -o /tmp/syscall-trace.log ./app
~~~

Nó yêu cầu quan sát một số syscall khi chạy chương trình nếu đã cài công cụ và có quyền phù hợp. Đây là **ví dụ kiến thức**, không phải lệnh đã chạy trên hệ của người học.

Lưu ý:
- Tracing có overhead và có thể làm thay đổi timing.
- Trace có thể chứa path, dữ liệu hoặc metadata nhạy cảm.
- Một API user-level có thể sinh nhiều syscall hoặc không cần syscall do buffering.
- Một số thông tin được phục vụ qua vDSO/cache không xuất hiện dưới dạng syscall mỗi lần.
- Cần quyền và phạm vi giám sát được cho phép.

### 20.2. Công cụ khác

Windows có ETW và các công cụ performance/tracing thích hợp; các hệ Unix-like có các framework tracing riêng; Linux có thêm perf/eBPF trong những môi trường tương ứng.

Có thể cần quan sát số lần và thời gian của syscall, scheduling, page faults, I/O latency, lỗi quyền và lượng tài nguyên đang mở. Không có công cụ duy nhất luôn đo được mọi thứ không overhead.

### 20.3. Đọc trace mẫu

~~~text
openat(...) -> 3
read(3, ..., 4096) -> 4096
read(3, ..., 4096) -> 500
read(3, ..., 4096) -> 0
close(3) -> 0
~~~

Nếu đây là file thường và count dương:
1. Mở thành công, có fd 3.
2. Đọc 4096 bytes.
3. Đọc tiếp 500 bytes.
4. Read trả 0, phù hợp EOF.
5. Close descriptor.

Không được suy rằng có đúng **ba lần đọc đĩa vật lý**, vì dữ liệu có thể đến từ page cache.

### 20.4. Khi trace chậm

Nhiều write nhỏ gợi ý cần kiểm tra buffering, nhưng không tự chứng minh entry overhead là nguyên nhân chính. Read chậm có thể do chờ thiết bị, cache miss, network, lock hoặc scheduler. Cần thời gian, bytes, concurrency và hoàn cảnh workload để kết luận.

**Trace là phương tiện quan sát, không tự chứng minh chương trình đúng.** Một chương trình có thể dùng syscall hoàn toàn hợp lệ nhưng ghi sai đối tượng hoặc xử lý thiếu dữ liệu.

## 21. Tình huống xuyên suốt: phục vụ tệp bài học qua HTTP

Một nền tảng học tập cung cấp endpoint tải về tài liệu. Server phải xác thực, kiểm tra quyền xem bài, mở tệp, truyền bytes rồi thu dọn file/socket theo ownership.

### 21.1. Đường đi từ API đến kernel

~~~text
HTTP client
    |
    v
Web service ở user space
    |
    | xác thực + kiểm tra quyền nghiệp vụ
    v
File API / Socket API
    |
    | syscalls phù hợp
    v
Kernel
    | kiểm tra quyền hệ điều hành
    | page cache, filesystem, network stack
    v
Thiết bị lưu trữ / mạng
~~~

Kernel có thể biết server process được phép đọc file, nhưng **không tự biết học viên A có quyền xem bài B**. Ứng dụng phải thực thi phân quyền nghiệp vụ trước khi cung cấp dữ liệu.

### 21.2. Thiết kế cố tình có lỗi

~~~python
def download_bad(path, sock):
    file = open(path, "rb")
    content = file.read()
    sock.send(content)
    file.close()
~~~

Các vấn đề:
- Nếu read/send lỗi, file có thể không được đóng.
- read() toàn bộ có thể dùng RAM lớn.
- send() có thể gửi ít bytes hơn len(content).
- Không có HTTP framing/headers.
- Không có xác thực/phân quyền, timeout và giới hạn tài nguyên.
- Không rõ ai sở hữu socket.

Không dùng đoạn này làm server production.

### 21.3. Mẫu streaming dữ liệu có kiểm soát

~~~python
def send_file_chunks(path: str, sock, chunk_size: int = 64 * 1024) -> int:
    if chunk_size <= 0:
        raise ValueError("chunk_size phải dương")

    total = 0

    with open(path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break

            sock.sendall(chunk)
            total += len(chunk)

    return total
~~~

Ở đây hàm **sở hữu file** và đóng bằng with, còn socket **được mượn** từ caller, không tự close. Việc đọc theo khối giảm nhu cầu giữ toàn bộ file trong bộ nhớ.

**Đây chưa phải giao thức HTTP hoàn chỉnh**. Nó không sinh status/header, không hỗ trợ Range/Content-Length/chunked transfer, không giải quyết client chậm, framing hoặc timeout; sendall ném exception có thể xảy ra sau khi đã truyền một phần, nên total không chứng minh bytes cuối cùng đã được peer xử lý.

### 21.4. Cần thêm gì để dùng thật?

- Xác thực và phân quyền theo người dùng/tài liệu.
- Chống path traversal và symlink không mong muốn.
- Giới hạn file size, content type và concurrent downloads.
- HTTP response semantics đúng, kể cả trường hợp lỗi.
- Timeout và backpressure.
- Cleanup khi client ngắt hoặc task bị hủy.
- Giám sát bytes, latency, lỗi và tài nguyên mở.
- Tận dụng streaming/sendfile do web server cung cấp khi thích hợp.
- Kiểm thử file rỗng, rất lớn, không tồn tại, bị từ chối quyền và lỗi mạng.

### 21.5. Ước tính bộ nhớ

Nếu 1000 client cùng tải file 100 MB, cách đọc toàn bộ và giữ buffer cho từng client có thể yêu cầu:

\[
1000\times100\text{ MB}=100000\text{ MB},
\]

chưa kể overhead khác. Dùng các khối 64 KiB có thể giảm đáng kể vùng buffer **trên mỗi request**, nhưng kết nối, cache kernel và số task vẫn tiêu tốn tài nguyên.

Số liệu chỉ minh họa quy mô; MB và KiB dùng quy ước đơn vị khác nhau. Năng lực thực phải được xác định bằng giới hạn và phép đo.

## 22. Thực hành có hướng dẫn: theo dõi một lời gọi đọc/ghi

Mục tiêu của bài thực hành là **đọc hiểu đường dữ liệu qua ranh giới user/kernel**, nhận biết giá trị trả về và kiểm tra đường đóng tài nguyên. Các ví dụ C/POSIX dưới đây dùng cho môi trường hỗ trợ những API tương ứng; không phải chương trình native Windows.

### 22.1. Ví dụ chương trình C đọc tệp theo khối

~~~c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = open("input.txt", O_RDONLY);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    unsigned char buffer[4096];
    unsigned long long total = 0;
    int failed = 0;

    for (;;) {
        ssize_t n = read(fd, buffer, sizeof buffer);

        if (n > 0) {
            total += (unsigned long long)n;
            continue;
        }

        if (n == 0) {
            break; /* EOF cho file thường, count dương. */
        }

        if (errno == EINTR) {
            continue;
        }

        perror("read");
        failed = 1;
        break;
    }

    if (close(fd) < 0) {
        perror("close");
        failed = 1;
    }

    if (failed) {
        return 1;
    }

    printf("Total bytes: %llu\n", total);
    return 0;
}
~~~

**Cách phân tích:**

1. open yêu cầu kernel mở path theo chế độ chỉ đọc và trả descriptor hoặc lỗi.
2. Mỗi read yêu cầu một lượng bytes tối đa; n>0 là số bytes thực nhận.
3. n=0 là điều kiện kết thúc trong ngữ cảnh file thường và count dương.
4. EINTR có thể được retry trong phạm vi của thao tác đọc này.
5. Lỗi khác được báo; chương trình không tiếp tục dùng buffer như thể đã đọc thành công.
6. close được gọi một lần sau open thành công kể cả khi vòng đọc gặp lỗi.
7. Kết quả tổng bytes là một giá trị được tính từ những lần read trả dương.

**Giới hạn của ví dụ:** Không mở một sandbox an toàn cho đường dẫn do user nhập, không đặt quota file size, không thực hiện I/O phi chặn, và không xử lý tất cả chi tiết quyền/khả năng đóng trễ. Việc in tổng sau close cho thấy kết quả đọc, không có nghĩa file vẫn giữ nguyên giữa các lần chạy.

### 22.2. Vì sao cần xử lý lỗi close?

Với descriptor cho file hoặc tài nguyên khác, close có thể báo lỗi theo quy tắc OS. Ở những đường ghi, lỗi I/O có thể bị trì hoãn đến lúc sync/close. Không phải mọi ứng dụng cần retry close; **retry mù quáng** có thể nguy hiểm trên những hệ cho phép descriptor được cấp lại khi thao tác đóng có kết quả lỗi hoặc không rõ trạng thái.

Một thiết kế có thể ghi lại lỗi, quyết định trạng thái thành công của nghiệp vụ và dùng cơ chế recovery thích hợp. **Không tự gọi close(fd) lần nữa chỉ vì close trước đó báo lỗi** nếu chưa biết hợp đồng của OS/API.

### 22.3. Mã giả đường đọc tệp từ user đến kernel

~~~text
Ứng dụng:
    fd = open(path, READ_ONLY)
    n  = read(fd, user_buffer, capacity)

Kernel:
    xác định descriptor trong bảng fd
    kiểm tra trạng thái mở và quyền đọc
    kiểm tra vùng user_buffer theo phạm vi cần ghi
    lấy dữ liệu từ page cache / filesystem / device
    chuyển tối đa capacity bytes vào vùng user hợp lệ
    trả n hoặc lỗi

Ứng dụng:
    nếu n > 0: xử lý đúng n bytes
    nếu n == 0: xét EOF theo đối tượng và count
    nếu n < 0: xét errno và chính sách lỗi
    close(fd) khi không còn sở hữu
~~~

Mã giả không mô tả toàn bộ đường đi trong nhân. Với pipe/socket, nguồn dữ liệu và điều kiện blocking khác file thường; cũng có thể có partial result và page fault trong lúc thao tác. Điều cốt lõi là **fd, buffer, kích thước và quyền** đều nằm trên ranh giới được kiểm soát.

### 22.4. Thí nghiệm tư duy: read chỉ nhận một phần

Giả sử capacity=4096 nhưng read trả 1200. Ứng dụng được phép xử lý các byte ở chỉ số:

\[
0\le i<1200.
\]

Không được coi buffer[1200..4095] là dữ liệu mới vừa đọc; vùng đó có thể chứa giá trị cũ hoặc chưa khởi tạo tùy cách cấp phát. Nếu dữ liệu là chuỗi C, read **không tự thêm ký tự NUL**; phải dành chỗ và tự kết thúc chuỗi khi có hợp đồng văn bản.

Ví dụ:

~~~c
char buffer[4097];
ssize_t n = read(fd, buffer, 4096);

if (n >= 0) {
    buffer[n] = '\0';
    /* Chỉ xử lý như văn bản nếu encoding/protocol phù hợp. */
}
~~~

Nếu n<0, không dùng n làm chỉ số. Và nếu dữ liệu chứa byte 0 bên trong hoặc không phải văn bản, **không được coi toàn bộ buffer là một chuỗi C thông thường** chỉ vì đã gắn NUL ở cuối.

### 22.5. Thí nghiệm tư duy: giả sử mọi read đều là syscall thì sai ở đâu?

Trong Python:

~~~python
with open("input.txt", "rb") as file:
    a = file.read(1)
    b = file.read(1)
~~~

Đối tượng buffered reader có thể nạp một khối lớn từ kernel vào buffer của thư viện trong lần đọc đầu. Lần read(1) sau có thể chỉ lấy một byte từ buffer đó, **không cần syscall read mới ngay lúc ấy**.

Điều này cũng giải thích vì sao trộn các API đọc có buffer và không buffer trên cùng một descriptor mà không phối hợp đúng dễ làm lệch vị trí hoặc dữ liệu được quan sát.

### 22.6. Thí nghiệm tư duy: page fault khác read

Một chương trình truy cập:

~~~c
int x = array[i];
~~~

Nếu array[i] thuộc một vùng ảo hợp lệ nhưng trang chưa được nạp, CPU có thể gây **page fault**, kernel cấp/nạp trang, rồi cho chỉ thị tiếp tục. Không có nghĩa chương trình **đã gọi syscall read** ở dòng mã trên.

Cũng không phải mọi lần truy cập mảng đều gây page fault; phần lớn lần truy cập sau khi trang sẵn sàng có thể hoàn tất chỉ bằng các thao tác CPU/memory thông thường.

## 23. Checklist thiết kế giao diện user/kernel an toàn

Khi viết một ứng dụng dùng file, network, memory mapping hoặc tiến trình, có thể áp dụng trình tự:

**Bước 1 — Xác định thao tác có cần OS hỗ trợ không.** Một phép tính trên dữ liệu có sẵn không cần syscall chỉ vì code đang chạy trên hệ điều hành.

**Bước 2 — Chọn API được tài liệu hóa.** Ưu tiên thư viện/runtime/POSIX/Win32 phù hợp thay vì hardcode syscall number và register ABI, trừ khi tác vụ thực sự yêu cầu lập trình hệ thống ở mức thấp.

**Bước 3 — Định nghĩa đầu vào.** Đường dẫn, buffer, fd, length, flags, địa chỉ, quyền và format phải có miền hợp lệ.

**Bước 4 — Xác minh quyền nghiệp vụ trước khi yêu cầu OS.** Kernel kiểm tra quyền của process, nhưng thường không hiểu toàn bộ chính sách từng học viên/tài liệu của ứng dụng.

**Bước 5 — Gắn ownership tài nguyên.** Ai mở file/socket, ai mượn, ai đóng? Tránh use-after-close, double-close và fd thừa kế ngoài ý định.

**Bước 6 — Kiểm tra giá trị trả và lỗi.** Không dùng buffer trước khi biết bao nhiêu bytes thực nhận. Không xem return -1/errno là lỗi “có thể bỏ qua”.

**Bước 7 — Xử lý I/O một phần.** read/write/send/recv có thể trả ít hơn mong đợi; có thể cần loop, framing, deadline và giới hạn kích thước.

**Bước 8 — Phân biệt blocking với nonblocking.** Với EAGAIN, dùng readiness/completion phù hợp thay vì busy-spin. Với blocking, đặt timeout/deadline khi yêu cầu.

**Bước 9 — Phân biệt trạng thái dữ liệu đã commit.** Close khác fsync; gửi bytes khác bên nhận xử lý; timeout khác xác nhận không có tác dụng.

**Bước 10 — Xét đồng thời và thay đổi trạng thái.** Pointer, path, fd, file offset và dữ liệu đang mở có thể bị thay đổi bởi luồng khác; dùng đồng bộ/handle và API có hợp đồng phù hợp.

**Bước 11 — Xem xét performance.** Có buffer phù hợp không? I/O từ cache hay thiết bị? Có syscall nhỏ quá nhiều, copy dữ liệu dư thừa hoặc context switch do blocking không?

**Bước 12 — Quan sát và kiểm thử.** Test input rỗng, lỗi quyền, EOF, partial I/O, timeout, hủy, nhiều process và tải đồng thời. Dùng tracing/profiling khi được phép, tránh lộ dữ liệu nhạy cảm.

**Bước 13 — Xem xét chạy trong container/VM.** Namespace, seccomp, cgroups, guest kernel và giới hạn runtime có thể thay đổi lỗi và quyền so với máy phát triển.

**Bước 14 — Ghi giới hạn bảo đảm.** Tài liệu hóa yêu cầu OS/CPU, mức hỗ trợ, chính sách retry/idempotency, cam kết dữ liệu bền vững và cách phục hồi sau lỗi.

### 23.1. Một bản hợp đồng ví dụ

~~~text
Function: load_submission(student_id, submission_id)

Input:
  student_id, submission_id đã được xác thực kiểu và miền

Authorization:
  student_id được quyền xem submission_id
  kiểm tra tính nhất quán của quyền trước khi cung cấp dữ liệu

System API:
  mở object file theo handle/path đã xác minh
  đọc nội dung theo khối trong giới hạn cho phép

Resource ownership:
  hàm này sở hữu file handle và phải close khi xong
  response socket do web framework sở hữu

Success:
  dữ liệu phù hợp định dạng và trả response đúng giao thức

Failure:
  lỗi quyền -> không đọc/không công bố dữ liệu
  lỗi file -> trả trạng thái lỗi, không biến thành nội dung rỗng
  client cancel -> đóng file, ngừng truyền theo hợp đồng

Performance:
  streaming thay vì đọc toàn bộ file quá lớn
  giới hạn bytes/concurrency/deadline

Observability:
  metrics cho bytes, latency, error, active handles
  log không chứa nội dung cá nhân không cần thiết
~~~

Hợp đồng này kết hợp **trừu tượng hệ điều hành** với **bảo mật và tính đúng của ứng dụng**. Syscall là một phần của đường thực thi, không tự quyết định toàn bộ kết quả nghiệp vụ.

## 24. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao không đúng | Cách hiểu đúng |
| --- | --- | --- |
| “User space là bộ nhớ dùng chung của mọi user” | Mỗi process có không gian địa chỉ/ánh xạ riêng theo OS | User space là phạm vi chạy không có đặc quyền kernel |
| “Kernel space là một CPU khác” | Cùng core có thể chạy hai chế độ | Mode khác, không nhất thiết core khác |
| “Chỉ tài khoản admin mới gọi syscall” | Process user bình thường cũng gọi syscall | Kernel kiểm tra quyền từng yêu cầu |
| “Chạy ứng dụng với quyền admin là chạy kernel mode” | Danh tính và CPU privilege khác nhau | Quyền account không tự đổi ring/EL |
| “Mọi lời gọi hàm thư viện là syscall” | Nhiều hàm chỉ chạy user-space | Syscall là đường yêu cầu vào nhân |
| “Mỗi file.read() của Python ứng với đúng một read syscall” | Buffering có thể gom nhiều lần | Phân biệt API và syscall bên dưới |
| “Syscall luôn gây scheduler context switch” | Có thể xử lý và trả về cùng thread | Mode switch khác context switch |
| “Page fault luôn là lỗi truy cập trái phép” | Demand paging/COW có fault hợp lệ | Kernel có thể xử lý rồi chạy lại chỉ thị |
| “Page fault chính là syscall read” | Là exception do truy cập memory | Một syscall có thể không liên quan |
| “Mọi syscall đều đọc đĩa hoặc mạng” | Nhiều syscall xử lý metadata/process/memory | Dịch vụ kernel đa dạng |
| “Kernel tin pointer nếu user truyền” | Pointer/length có thể giả hoặc thay đổi | Kernel phải xử lý đầu vào không tin cậy |
| “read(4096) luôn trả 4096 bytes” | Read có thể trả ít hơn | Dùng n thực trả và loop nếu cần |
| “recv trả đúng một message TCP” | TCP là byte stream | Phải có framing riêng |
| “write thành công nghĩa peer nhận đủ và xử lý” | Chấp nhận bytes khác commit ứng dụng | Giao thức phải có acknowledgment riêng |
| “close làm dữ liệu chắc chắn bền qua mất điện” | Có nhiều tầng buffer/cache | Dùng sync/durability theo yêu cầu |
| “fd giữ một ID vật lý mãi mãi” | Kernel tái sử dụng số fd | Tránh use-after-close/double-close |
| “fork luôn sao chép toàn bộ RAM ngay” | COW có thể trì hoãn copy page | Hiệu năng tùy OS và workload |
| “exec tạo một tiến trình mới khác PID” | exec có thể thay image process hiện tại | Tách fork/spawn và exec |
| “Zombie là process còn đang chạy CPU” | Chủ yếu còn bản ghi kết thúc | Parent/reaper cần thu trạng thái |
| “Container có kernel riêng giống VM” | Container thường dùng kernel host | VM thường có guest kernel |
| “seccomp là phân quyền file hoàn chỉnh” | Chỉ giới hạn syscall theo chính sách | Cần kết hợp quyền, sandbox, validation |
| “KPTI loại bỏ mọi side-channel” | Chỉ giảm một số rủi ro trong điều kiện phù hợp | Defense in depth |
| “syscall càng ít thì chương trình càng nhanh” | I/O, thuật toán, cache, copy và latency vẫn quyết định | Profiling và đo theo workload |
| “Nonblocking nghĩa là API không có lỗi” | Có thể nhận EAGAIN/partial result | Dùng readiness, timeout và state machine |
| “await là một syscall của hệ điều hành” | await là cấu trúc ngôn ngữ/runtime | Runtime dùng cơ chế OS khi cần |
| “Một trace đúng nghĩa chương trình đúng” | Trace chỉ quan sát hành vi, không kiểm chứng nghiệp vụ | Cần đặc tả và test |


## 25. Bài tập tự luyện và hướng giải

### Bài tập 1 — Phân loại thao tác

Xét các hoạt động:

~~~text
A. Cộng hai số nguyên trong mảng đã có.
B. Gọi hàm thư viện tính sin(x).
C. Yêu cầu mở một tệp theo path.
D. Gửi dữ liệu qua TCP socket.
E. Đọc một byte từ buffer Python đã nạp sẵn.
F. Gọi wait để đợi process con.
~~~

Hoạt động nào nhất thiết phải được hiểu là syscall ở mỗi lần?

**Hướng giải:** C, D và F thường cần các cơ chế hệ điều hành tương ứng trên hệ POSIX, nhưng một API wrapper không nhất thiết ánh xạ **một lời gọi nguồn thành đúng một syscall**. A và B có thể được tính thuần ở user space. E có thể được đáp ứng từ buffer mà không cần syscall read ở lần đó. Nên phân biệt **mục đích cần OS hỗ trợ** với **số lần chuyển user/kernel thực tế**.

### Bài tập 2 — Privilege mode khác địa chỉ ảo

Hai process user-mode đều có một con trỏ giá trị 0x1000. Có thể kết luận hai con trỏ cùng chỉ một vị trí RAM vật lý không?

**Đáp án:** Không. Địa chỉ ảo được diễn giải theo các ánh xạ của không gian địa chỉ tương ứng. Cùng số địa chỉ có thể trỏ trang vật lý khác hoặc không được ánh xạ. Chỉ khi có vùng chia sẻ có chủ đích mới có thể cùng tham chiếu phần dữ liệu vật lý theo quyền cho phép.

### Bài tập 3 — Admin và kernel mode

Một ứng dụng chạy dưới tài khoản quản trị viên. Người viết cho rằng nó có thể dùng con trỏ để ghi trực tiếp vào bất kỳ bộ nhớ kernel nào. Nhận định đúng không?

**Đáp án:** Sai. Quyền tài khoản dùng cho chính sách OS không đồng nghĩa mã ứng dụng đang thực thi kernel mode. CPU/MMU và OS vẫn kiểm soát các trang supervisor-only. Những chức năng cần đặc quyền phải qua giao diện được thiết kế và được kiểm tra quyền.

### Bài tập 4 — Phân biệt ba đường vào nhân

Hãy phân loại:
1. Một tiến trình gọi read.
2. Một bộ điều khiển mạng thông báo có gói tin.
3. Một load từ một địa chỉ ảo hợp lệ nhưng trang chưa có trong RAM.

**Đáp án:** (1) syscall, một yêu cầu chủ động. (2) có thể là hardware interrupt/sự kiện thông báo bất đồng bộ theo kiến trúc. (3) có thể gây page fault, một exception đồng bộ với chỉ thị truy cập. Fault ở (3) có thể được xử lý bằng demand paging rồi chạy tiếp, không nhất thiết là lỗi chương trình.

### Bài tập 5 — Syscall có luôn đổi process?

Thread T gọi một syscall xử lý nhanh rồi nhận kết quả; không có luồng khác chạy giữa lúc ấy. Có bắt buộc xảy ra process context switch không?

**Đáp án:** Không. Có thể chỉ có chuyển **đặc quyền user→kernel→user** trong cùng thread. Context switch xảy ra khi scheduler chọn một luồng/tiến trình khác, ví dụ do T block hoặc preemption. Không đánh đồng hai sự kiện.

### Bài tập 6 — File descriptor là gì?

Một tiến trình mở file A, được fd=3, đóng fd=3 rồi mở file B, cũng được fd=3. Dùng fd=3 cũ sau khi đóng A có an toàn không?

**Đáp án:** Không. Con số descriptor có thể được OS cấp lại. Sau close, code giữ fd cũ không còn quyền dùng file A qua handle ấy; nếu số được cấp lại cho B, thao tác nhầm có thể ảnh hưởng B. Cần quản lý ownership và invalidation, tránh use-after-close/double-close.

### Bài tập 7 — Hai file descriptor cùng file path

Một chương trình open cùng file hai lần và nhận fd3, fd4. Có thể kết luận mọi read ở fd3 cũng tăng file offset của fd4 không?

**Đáp án:** Không. Hai lần open độc lập thường tạo những **open-file description** khác nhau và có offset riêng. Nhưng một descriptor tạo bằng dup hoặc được thừa kế qua fork có thể chia sẻ open-file description với descriptor khác, theo quy tắc OS. Phải xem **cách descriptor được tạo và chia sẻ**, không chỉ path.

### Bài tập 8 — Partial read

Gọi read(fd, buffer, 100) trả 35. Được phép sử dụng bao nhiêu bytes như dữ liệu vừa nhận?

**Đáp án:** Đúng **35 bytes** mới nhận (các chỉ số 0..34 của buffer) theo hợp đồng read thành công. Không được dùng phần còn lại như dữ liệu hợp lệ mới. Nếu ứng dụng cần đủ 100 bytes, phải tiếp tục đọc theo chính sách tới khi đủ, gặp EOF, lỗi hoặc deadline.

### Bài tập 9 — EOF và count bằng 0

Một ứng dụng gọi read(fd, buf, 0) và nhận 0. Người viết kết luận file đã hết dữ liệu. Đúng không?

**Đáp án:** Không. Read với count bằng 0 có ngữ nghĩa riêng, có thể trả 0 mà không thử đọc bytes. Chỉ với một thao tác đọc có count dương trên loại fd phù hợp, read trả 0 mới mang ý nghĩa EOF theo điều kiện. Luôn xét loại resource và số bytes yêu cầu.

### Bài tập 10 — Partial write

Một ứng dụng muốn ghi chuỗi bytes có độ dài 1000. write lần đầu trả 600. Lần sau nên truyền bao nhiêu và từ đâu?

**Đáp án:** Còn **400 bytes**, bắt đầu từ offset 600 của buffer ban đầu. Lặp nguyên 1000 bytes có thể ghi trùng 600 bytes đã được chấp nhận. Với fd nonblocking, phải xử lý EAGAIN/readiness; với lỗi khác hoặc tác dụng ngoài, cần hợp đồng retry rõ.

### Bài tập 11 — TCP byte stream

Một server gọi send hai lần, lần đầu gửi 20 bytes, lần sau gửi 30 bytes. Client gọi recv(100) đúng một lần. Có chắc nhận 50 bytes không?

**Đáp án:** Không. TCP có thể trả ít hơn số bytes yêu cầu; ranh giới của hai lần send không được giữ như ranh giới thông điệp. Client phải có **framing** và vòng đọc phù hợp. Một lần recv không bằng một lần send của bên kia.

### Bài tập 12 — Buffer không hợp lệ

Chương trình truyền con trỏ tới trang chỉ đọc để kernel ghi dữ liệu của read vào. Kernel nên xử lý thế nào?

**Đáp án:** Không tùy tiện ghi vào vùng không có quyền. Kernel phải tuân theo cơ chế kiểm tra/truy cập bộ nhớ user an toàn và trả lỗi hoặc xử lý phù hợp với syscall/OS (có thể là lỗi dạng EFAULT). Không tự giả định mọi trường hợp đều trả cùng một mã lỗi hoặc không có thao tác một phần.

### Bài tập 13 — Demand paging

Một chương trình vừa yêu cầu ánh xạ vùng nhớ 1 GB nhưng chỉ truy cập 4 KB đầu. Có bắt buộc hệ điều hành đã cấp 1 GB RAM vật lý khi tạo ánh xạ không?

**Đáp án:** Không. Với cơ chế demand paging/overcommit và điều kiện phù hợp, các trang có thể được cấp/nạp khi truy cập. Tuy nhiên mức cam kết, cấp phát, overcommit và lỗi thiếu tài nguyên phụ thuộc OS, mapping và chính sách. **Địa chỉ ảo đã được dành** không luôn bằng **RAM vật lý đã sử dụng**.

### Bài tập 14 — mmap và syscall

Người viết cho rằng sau khi mmap thành công, kernel không còn tham gia vào việc truy cập file. Đúng không?

**Đáp án:** Không. Tạo mapping là một thao tác OS; load/store sau đó có thể gây page fault do demand paging hoặc COW, và kernel quản lý page cache, quyền, sync theo hợp đồng. mmap giúp sử dụng vùng ánh xạ như bộ nhớ, **không loại bỏ mọi vai trò của nhân**.

### Bài tập 15 — fork và copy-on-write

Hai process sau fork ban đầu dùng chung một số trang vật lý COW. Khi child ghi vào một trang còn chia sẻ, điều gì có thể xảy ra?

**Đáp án:** Hệ thống có thể tạo một bản trang riêng cho child theo cơ chế copy-on-write và cập nhật ánh xạ, giữ nội dung bên parent không đổi ở trang tương ứng. Đây là tối ưu trì hoãn copy, không phải cam kết mọi chi phí fork bằng O(1).

### Bài tập 16 — exec và PID

Một process thực hiện execve thành công. Có nên cho rằng mã sau execve tiếp tục chạy như sau một hàm bình thường và luôn có process mới mang PID khác không?

**Đáp án:** Không. Exec thành công thay thế hình ảnh chương trình trong process tương ứng; không trở về code cũ theo đường bình thường. Không tự tạo process con như fork. Quy tắc PID và tài nguyên giữ lại theo OS, không thể suy chỉ từ tên chương trình mới.

### Bài tập 17 — Zombie

Một child đã thoát nhưng parent chưa gọi wait để thu trạng thái. Child đó có nhất thiết vẫn chạy CPU và giữ mọi handle không?

**Đáp án:** Không. Zombie là trạng thái giữ **bản ghi kết thúc** chờ parent/reaper xử lý; phần lớn tài nguyên thực thi đã được thu hồi. Parent thường cần thu nhận trạng thái con theo quy tắc OS để tránh tích lũy mục zombie.

### Bài tập 18 — Container và VM

Hai ứng dụng chạy lần lượt trong một container thông thường và một VM. Syscall của ứng dụng nào đi vào kernel host ngay theo mô hình chia sẻ kernel?

**Đáp án:** Ứng dụng trong container thông thường dùng **host kernel**; quyền và namespace/policy có thể giới hạn. Ứng dụng trong VM dùng syscall ABI của **guest kernel**; hoạt động guest có thể tương tác hypervisor/host ở các tầng phía dưới. Không coi container và VM là cùng loại cách ly.

### Bài tập 19 — Tracing và số lần đọc vật lý

Một syscall trace có ba dòng read từ một file. Có đủ cơ sở nói thiết bị lưu trữ đã thực hiện ba lần đọc vật lý không?

**Đáp án:** Không. Nội dung có thể được page cache phục vụ, read có thể được gộp hoặc I/O vật lý được tách ở tầng khác. Trace syscall chỉ cho biết những lần **giao tiếp tới giao diện kernel** được quan sát, không trực tiếp đếm mọi thao tác của thiết bị.

### Bài tập 20 — Tối ưu I/O

Một chương trình ghi một triệu byte từng byte một bằng syscall write trực tiếp. Nếu đổi thành các khối 4096 bytes, lý thuyết số lần syscall tối thiểu để gửi đủ bytes là bao nhiêu (bỏ qua partial write)?

**Đáp án:** 

\[
\left\lceil\frac{1\,000\,000}{4096}\right\rceil
=245.
\]

Số syscall lý tưởng giảm từ một triệu còn 245, nhưng thời gian thực tế phụ thuộc buffering của thư viện, thiết bị, latency và xử lý partial writes. Không suy rằng toàn bộ chương trình chắc chắn nhanh đúng một triệu chia 245 lần.

### Bài tập 21 — Không phải mọi lỗi là EINTR

Một nonblocking socket read trả EAGAIN. Có nên lặp read ngay liên tục cho tới khi có bytes?

**Đáp án:** Thường không, vì đó có thể tạo **busy-wait** tốn CPU. Nên dùng một cơ chế chờ readiness/completion hoặc event loop, tôn trọng deadline. EAGAIN chỉ phản ánh thao tác hiện chưa thể tiến triển theo điều kiện, không phải một phần dữ liệu mới.

### Bài tập 22 — Phân quyền nghiệp vụ khác quyền file

Một web server process có quyền đọc mọi tệp bài học, nhưng học viên A chỉ có quyền xem khóa của mình. Nếu kernel cho phép server mở tệp của học viên B, có nghĩa endpoint được phép trả tệp ấy cho A không?

**Đáp án:** Không. Kernel kiểm tra quyền **của process theo chính sách OS**. Ứng dụng phải kiểm tra quyền nghiệp vụ theo danh tính A và tài nguyên B trước khi phát dữ liệu. Quyền OS là tầng bảo vệ bổ sung, không thay thế authorization của ứng dụng.

### Bài tập 23 — Timeout và tác dụng từ xa

Client gửi yêu cầu tạo đơn hàng tới server qua socket nhưng timeout trước khi nhận phản hồi. Có thể kết luận đơn chưa được tạo không?

**Đáp án:** Không. Server có thể đã xử lý và commit trước khi phản hồi bị mất. Đóng socket chỉ giải phóng kết nối; cần request ID/idempotency, trạng thái giao dịch và chính sách retry/đối soát rõ ràng.

### Bài tập 24 — Tổng hợp nhiều khái niệm

Một ứng dụng mở file bằng open, ánh xạ bằng mmap, đọc một vùng, ghi kết quả vào socket, rồi đóng. Hãy mô tả những điểm có thể vào kernel và những thao tác vẫn có thể ở user space.

**Hướng giải:**

1. open và mmap thường yêu cầu kernel quản lý fd/ánh xạ/quyền.
2. Một load từ vùng mmap đã sẵn có thể thực hiện ở user mode mà không có syscall mới.
3. Load lần đầu vào trang chưa hiện diện có thể gây **page fault**, một exception được xử lý bởi kernel.
4. send/write socket có thể tạo syscall và I/O kernel.
5. close giải phóng fd/handle theo hợp đồng API.
6. Trong quá trình ấy scheduler có thể thực hiện context switch nếu luồng chờ I/O, nhưng không bắt buộc mọi lần chuyển vào kernel đều có context switch.
7. Nếu ứng dụng cần biết bên nhận **đã xử lý** dữ liệu, phải có giao thức xác nhận ở tầng ứng dụng; syscall thành công chưa đủ.

## 26. Tổng kết

**Không gian người dùng (user space)** là môi trường thực thi ít đặc quyền của ứng dụng; **không gian nhân (kernel space)** là phạm vi đặc quyền của nhân hệ điều hành; **lời gọi hệ thống (system call)** là cơ chế để ứng dụng yêu cầu nhân cung cấp dịch vụ có kiểm soát. CPU và MMU giúp thực thi sự phân quyền, đồng thời kernel quản lý file, tiến trình, bộ nhớ, I/O, mạng và quyền truy cập.

Ba phân biệt quan trọng:

1. **Mức đặc quyền khác không gian địa chỉ.** User/kernel mode là trạng thái thực thi; một process có không gian địa chỉ ảo riêng và những quyền truy cập trang cụ thể.
2. **System call khác interrupt/exception.** Syscall là yêu cầu của ứng dụng, interrupt thường là thông báo bất đồng bộ, exception như page fault liên quan đến chỉ thị đang thực hiện.
3. **Mode switch khác context switch.** Một syscall có thể vào và ra kernel trong cùng thread; việc scheduler đổi thread chỉ xảy ra khi có lý do và điều kiện tương ứng.

Gọi API thư viện không nhất thiết là gọi trực tiếp syscall. Những lớp buffering, vDSO, event loop và runtime có thể thực hiện nhiều công việc trong user space hoặc gom nhiều lời gọi cấp cao thành một số yêu cầu kernel. Ngược lại, một truy cập bộ nhớ user có thể gây page fault mà không có syscall do chương trình chủ động gọi.

Trên ranh giới syscall, **fd, pointer, length, flags và quyền** đều phải được xử lý theo hợp đồng và mô hình dữ liệu không tin cậy. Một read có thể trả ít bytes hơn mong đợi; một write có thể thực hiện một phần; TCP không tự có ranh giới message; timeout không chứng minh tác dụng từ xa chưa xảy ra. Đóng handle không thay thế commit transaction hoặc tính bền vững dữ liệu.

Hiểu ranh giới user/kernel giúp lập trình viên **chẩn đoán lỗi đúng tầng**, thiết kế vòng đời tài nguyên, tối ưu I/O và kiểm tra an toàn. Khi gặp một thao tác hệ thống, hãy hỏi: **“Dữ liệu nằm ở đâu?”, “Mã đang ở mức đặc quyền nào?”, “Cơ chế nào đưa yêu cầu tới nhân?”, “Ai kiểm tra quyền và tham số?”, “Syscall đã hoàn tất điều gì?”, “Có lỗi hoặc kết quả một phần không?”** và **“Bằng chứng nào cho thấy nghiệp vụ thật sự thành công?”**

Những câu hỏi ấy nối nền tảng khoa học máy tính với hành vi thực tế của chương trình trên hệ điều hành, mạng, bộ nhớ và cơ sở dữ liệu.