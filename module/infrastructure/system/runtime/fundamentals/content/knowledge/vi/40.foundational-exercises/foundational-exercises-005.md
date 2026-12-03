# Theo dõi lời gọi hệ thống và giải thích một chuỗi đọc ghi dữ liệu

## 1. Mục tiêu của bài thực hành

Một chương trình đọc dữ liệu từ file rồi ghi sang file khác có vẻ chỉ thực hiện hai thao tác đơn giản. Nhưng bên dưới, runtime và hệ điều hành có thể phối hợp qua nhiều bước: mở file, tạo hoặc lấy file descriptor, kiểm tra metadata, đọc từng phần dữ liệu, ghi dữ liệu, chờ I/O, đồng bộ dữ liệu và đóng handle.

Theo dõi system call giúp quan sát ranh giới giữa chương trình và kernel. Từ trace, người học có thể trả lời:

- Chương trình đã yêu cầu hệ điều hành làm gì?
- File nào được mở và file descriptor nào đại diện cho file đó?
- Mỗi lần đọc hoặc ghi yêu cầu bao nhiêu byte và thực tế hoàn tất bao nhiêu byte?
- Vì sao một thao tác đọc có thể trả ít byte hơn yêu cầu?
- Khi nào đã tới EOF?
- Vì sao một lần ghi thành công chưa chắc dữ liệu đã bền vững trên thiết bị lưu trữ?
- Vì sao một lời gọi API đọc/ghi ở cấp ứng dụng không nhất thiết tương ứng với đúng một system call?

Bài thực hành dùng một chuỗi đọc/ghi file làm ví dụ nền tảng. Các nguyên tắc áp dụng cho runtime của **chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình. Tên system call, công cụ trace và chi tiết I/O có thể khác giữa hệ điều hành.

### Kết quả cần đạt

Sau bài học, người học có thể:

1. Giải thích ranh giới user space/kernel space và vai trò của system call.
2. Đọc một trace mở, đọc, ghi và đóng file.
3. Theo dõi quan hệ giữa process, file descriptor, đường dẫn và số byte.
4. Phân biệt short read, EOF, partial write và lỗi I/O.
5. Giải thích buffering, page cache và khác biệt giữa write completion với durability.
6. Nhận biết các đường I/O khác như memory mapping hoặc fast-copy operation.
7. Tách thời gian syscall khỏi thời gian xử lý tổng thể của ứng dụng.
8. Hoàn thành bài tập đọc trace và kiểm chứng kết quả bằng dữ liệu đầu ra.

## 2. System call là gì?

System call là giao diện mà chương trình dùng để yêu cầu kernel thực hiện một dịch vụ được bảo vệ, chẳng hạn mở file, đọc dữ liệu, ghi dữ liệu, tạo process, cấp phát mapping hoặc giao tiếp qua socket.

Chương trình thường chạy ở user mode. Kernel thực thi ở kernel mode và kiểm soát những tài nguyên mà process không thể tùy ý thao tác trực tiếp. Khi chương trình cần một dịch vụ kernel, nó đi qua một cơ chế chuyển quyền điều khiển được hệ điều hành định nghĩa.

~~~text
Application / Runtime
        |
        | API hoặc thư viện I/O
        v
User-space library / runtime wrapper
        |
        | system call boundary
        v
Kernel
        |
        +---- filesystem / page cache
        |
        +---- device / storage driver
        |
        v
Storage device
~~~

Sơ đồ chỉ mô tả một đường đi khái niệm. Dữ liệu có thể được phục vụ từ cache, được buffer ở nhiều lớp hoặc đi qua một cơ chế I/O khác.

### 2.1. System call không phải là một lời gọi hàm thông thường

Lời gọi hàm thông thường chuyển điều khiển trong phạm vi process và không nhất thiết chuyển sang kernel. System call yêu cầu kernel thực hiện thao tác được bảo vệ, thường cần chuyển execution context qua ranh giới user/kernel.

### 2.2. API cấp cao có thể bao bọc nhiều system call

Một API như đọc một stream có thể kiểm tra buffer, gọi syscall khi cần, cập nhật trạng thái và trả dữ liệu cho caller. Một API cấp cao không nhất thiết tương ứng một syscall.

### 2.3. Một syscall có thể phục vụ nhiều thao tác ứng dụng

Runtime có thể gom nhiều lần ghi nhỏ vào một buffer rồi phát một syscall ghi lớn. Một lần syscall đọc có thể lấy nhiều byte để đáp ứng nhiều lần đọc cấp ứng dụng tiếp theo.

### 2.4. Không phải mọi I/O đều đi qua read/write

Memory mapping, asynchronous I/O, file-copy operation, direct I/O hoặc API thiết bị có thể tạo ra đường đi khác. Trace cần quan sát đủ loại operation liên quan.

## 3. Phân biệt API I/O và system call

Các lớp thường gặp:

| Lớp | Vai trò | Ví dụ khái niệm |
| --- | --- | --- |
| Application API | Giao diện mà logic chương trình sử dụng | read stream, write buffer, copy file |
| Runtime/library | Buffering, chuyển đổi kiểu dữ liệu, quản lý trạng thái | stdio, stream wrapper, I/O library |
| OS API | Giao diện dịch vụ của hệ điều hành | file API, handle API |
| System call | Điểm yêu cầu kernel thực hiện thao tác | open, read, write, close |
| Kernel subsystem | Xử lý filesystem, cache, socket hoặc thiết bị | VFS, page cache, driver |
| Device | Thực hiện I/O vật lý hoặc ảo | SSD, disk, network adapter |

### 3.1. Vì sao số lần gọi khác nhau?

Ứng dụng có thể gọi write 100 lần với buffer nhỏ. Runtime có thể gom dữ liệu thành 2 lần syscall write. Ngược lại, một lần API đọc lớn có thể cần nhiều syscall nếu dữ liệu đến từng phần hoặc operation bị ngắt.

### 3.2. Buffering làm thay đổi trace

Buffered I/O có thể trì hoãn syscall tới khi buffer đầy, flush được yêu cầu hoặc stream đóng. Vì vậy, thời điểm syscall xuất hiện có thể muộn hơn lời gọi API ban đầu.

### 3.3. API cấp cao có thể gọi thêm syscall phụ

Trước khi đọc file, thư viện có thể kiểm tra metadata, mở file, truy vấn trạng thái hoặc thiết lập buffer. Trace có thể có các syscall phụ ngoài read/write.

### 3.4. Trace là bằng chứng ở một tầng

System call trace cho biết những lời gọi kernel được quan sát. Nó không nhất thiết cho biết toàn bộ lời gọi hàm trong ứng dụng, nội dung logic của request hay thao tác vật lý trên thiết bị.

## 4. Những system call thường gặp trong chuỗi file I/O

Tên và chữ ký cụ thể phụ thuộc hệ điều hành. Trên hệ thống Unix-like, một chuỗi cơ bản có thể dùng:

| Operation | Mục đích |
| --- | --- |
| open/openat | Mở file và nhận file descriptor |
| read | Đọc tối đa số byte được yêu cầu |
| write | Ghi tối đa số byte được yêu cầu |
| close | Đóng file descriptor |
| fstat/stat | Lấy metadata của file |
| lseek | Thay đổi vị trí đọc/ghi hiện tại |
| pread/pwrite | Đọc/ghi tại offset chỉ định mà không thay đổi offset dùng chung |
| fsync/fdatasync | Yêu cầu đồng bộ dữ liệu theo semantics của hệ điều hành |
| mmap/munmap | Ánh xạ hoặc bỏ ánh xạ file vào không gian địa chỉ |

Trên Windows, các công cụ quan sát thường hiển thị hoạt động như CreateFile, ReadFile, WriteFile và CloseFile ở lớp API/file I/O; ETW có thể cung cấp sự kiện kernel chi tiết hơn. Không nên coi tên event của một công cụ là tên syscall tương đương trên mọi nền tảng.

## 5. File descriptor và handle

Khi process mở file thành công, hệ điều hành trả về một định danh để process sử dụng trong các thao tác tiếp theo.

Trên Unix-like systems, định danh này thường là **file descriptor (FD)**, một số nguyên không âm trong bảng descriptor của process. Trên Windows, ứng dụng thường làm việc với **handle**.

### 5.1. Descriptor gắn với process

FD 3 trong một process không nhất thiết là FD 3 trong process khác. Khi process kết thúc, descriptor của nó được hệ điều hành thu hồi theo quy tắc nền tảng.

### 5.2. Descriptor không phải đường dẫn

Đường dẫn dùng để tìm đối tượng file khi mở. Sau khi mở, read/write thường dùng descriptor/handle. File có thể được rename hoặc unlink trong khi descriptor vẫn tham chiếu tới đối tượng đã mở theo semantics của filesystem.

### 5.3. Descriptor có thể được tái sử dụng

Sau khi close, số FD đó có thể được cấp cho một lần open tiếp theo. Khi đọc trace dài, cần theo dõi vòng đời open-close thay vì giả định một số FD luôn đại diện cùng một file.

### 5.4. Standard input/output/error

Trên Unix-like systems, FD 0, 1 và 2 thường được dùng cho standard input, standard output và standard error. Một file mới mở thường nhận FD còn trống tiếp theo, nhưng không nên mặc định luôn là 3.

### 5.5. File descriptor và open file description

Trên một số hệ thống Unix-like, descriptor tham chiếu tới open file description chứa trạng thái như file offset và file status flags. Descriptor được duplicate hoặc thừa kế có thể chia sẻ một số trạng thái. Vì vậy, hai FD không phải lúc nào cũng có offset độc lập.

## 6. Chuỗi đọc ghi dữ liệu cơ bản

Một chương trình copy file theo cách đơn giản có thể thực hiện:

1. Mở file nguồn để đọc.
2. Mở hoặc tạo file đích để ghi.
3. Đọc một phần dữ liệu vào buffer.
4. Ghi số byte đã đọc sang file đích.
5. Lặp lại cho tới khi hết dữ liệu.
6. Đóng các descriptor.

~~~text
             open source
                  |
                  v
             open target
                  |
                  v
             read(source)
                  |
                  v
             write(target)
                  |
             more data?
              /       \
            yes        no
             |          |
             +-- read   v
                     close
~~~

### 6.1. Vì sao mở file đích có thể dùng truncate?

Một chương trình copy thường muốn file đích chứa đúng nội dung mới. Trên Unix-like systems, flag O_TRUNC có thể làm rỗng file đã tồn tại khi mở để ghi. Nếu không truncate hoặc không thay thế file, phần đuôi cũ có thể còn lại khi dữ liệu mới ngắn hơn.

### 6.2. Vì sao cần buffer?

Buffer là vùng nhớ tạm để chứa dữ liệu đọc từ nguồn trước khi ghi sang đích. Kích thước buffer ảnh hưởng số lần syscall, memory usage và hiệu năng.

### 6.3. Vì sao cần lặp?

read có thể trả ít byte hơn số yêu cầu. write cũng có thể chỉ ghi được một phần. Chương trình phải tiếp tục cho tới khi toàn bộ dữ liệu cần chuyển đã được xử lý hoặc có lỗi.

### 6.4. Đóng cả hai descriptor

Sau khi hoàn tất hoặc gặp lỗi, chương trình phải giải phóng các descriptor theo đúng ownership. Nếu open file đích thành công nhưng open file nguồn thất bại, descriptor đích vẫn phải được đóng.

## 7. Ví dụ trace: mở, đọc, ghi và đóng

Giả sử file nguồn có 4.608 byte và chương trình dùng buffer 4.096 byte. Trace minh họa trên Unix-like system:

~~~text
openat(AT_FDCWD, "input.dat", O_RDONLY|O_CLOEXEC) = 3
openat(AT_FDCWD, "output.dat", O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC, 0644) = 4
read(3, 4096) = 4096
write(4, 4096) = 4096
read(3, 4096) = 512
write(4, 512) = 512
read(3, 4096) = 0
close(3) = 0
close(4) = 0
~~~

Đây là trace giản lược để học cách đọc; công cụ thực tế có thể hiển thị địa chỉ buffer, nội dung rút gọn, flags, timestamp, PID/TID và thời lượng.

### 7.1. Hai lần open

Lần open đầu mở input chỉ đọc và trả FD 3. Lần thứ hai tạo hoặc mở output để ghi, truncate nội dung cũ và trả FD 4.

### 7.2. Lần read đầu

Chương trình yêu cầu tối đa 4.096 byte và nhận đủ 4.096 byte. Điều này không có nghĩa mọi lần read đều phải trả đủ số byte được yêu cầu.

### 7.3. Lần read thứ hai

Chương trình yêu cầu 4.096 byte nhưng chỉ nhận 512 byte còn lại. Đây là short read hợp lệ, không phải lỗi.

### 7.4. Lần read thứ ba

read trả 0, báo EOF đối với file thông thường: hiện không còn byte nào để đọc ở vị trí hiện tại. Đây là cách vòng lặp biết đã hoàn tất.

### 7.5. Hai lần write

Số byte write trả về bằng số byte chương trình yêu cầu ghi trong ví dụ. Chương trình vẫn phải kiểm tra giá trị trả về thay vì giả định mọi write đều hoàn tất toàn bộ buffer.

### 7.6. Hai lần close

FD 3 và FD 4 được đóng. Sau đó, không được tiếp tục dùng các descriptor này như thể chúng vẫn đại diện file đang mở.

## 8. Đọc kết quả trả về của read

read thường nhận descriptor, địa chỉ buffer và số byte tối đa cần đọc. Kết quả trả về cho biết số byte thực tế đã đọc hoặc lỗi.

### 8.1. Giá trị dương

Nếu read trả về N lớn hơn 0, có N byte đã được đọc vào buffer. N có thể nhỏ hơn số byte yêu cầu.

### 8.2. Giá trị 0

Với file thông thường, 0 thường biểu thị EOF tại vị trí hiện tại. Với pipe hoặc socket, 0 thường biểu thị phía gửi đã đóng luồng theo semantics tương ứng. Với thiết bị đặc biệt, cần đọc contract riêng.

### 8.3. Giá trị lỗi

Lỗi thường được biểu diễn bằng giá trị trả về đặc biệt và mã lỗi đi kèm. Trên Unix-like systems, trace có thể hiển thị tên như EINTR, EAGAIN hoặc EBADF.

### 8.4. EINTR

System call có thể bị signal làm gián đoạn. Tùy syscall và platform, chương trình có thể cần thử lại nếu chưa có dữ liệu được chuyển. Không nên lặp vô hạn khi lỗi không phải loại có thể retry.

### 8.5. EAGAIN/EWOULDBLOCK

Với descriptor non-blocking, hiện chưa có dữ liệu sẵn sàng không nhất thiết là lỗi nghiêm trọng. Chương trình có thể chờ readiness event rồi thử lại.

### 8.6. Short read không phải EOF

Một lần read trả ít byte hơn yêu cầu có thể do dữ liệu hiện có, pipe/socket, signal, chế độ non-blocking hoặc semantics của thiết bị. Chỉ dựa vào giá trị 0 để nhận biết EOF của file thông thường.

## 9. Đọc kết quả trả về của write

write thường nhận descriptor, buffer và số byte cần ghi. Giá trị trả về cho biết số byte đã được chấp nhận bởi operation.

### 9.1. Ghi đủ

Nếu write trả đúng số byte yêu cầu, toàn bộ số byte đó đã được write operation chấp nhận theo contract của hệ điều hành.

### 9.2. Partial write

Nếu write trả N nhỏ hơn số byte yêu cầu, chương trình phải tiếp tục ghi phần còn lại, tính từ offset buffer đã ghi. Không được bỏ qua phần còn lại.

### 9.3. Lỗi ghi

Lỗi có thể do disk đầy, quota, permission, thiết bị lỗi, pipe đóng hoặc descriptor không hợp lệ. Trace thường hiển thị error name hoặc error code.

### 9.4. Broken pipe

Ghi vào pipe/socket mà đầu nhận đã đóng có thể tạo lỗi broken pipe hoặc signal tùy nền tảng. Chương trình cần xử lý theo contract.

### 9.5. Ghi thành công chưa đồng nghĩa dữ liệu đã bền vững

Kernel có thể nhận dữ liệu vào page cache hoặc buffer và ghi xuống thiết bị sau. write thành công thường chỉ xác nhận bytes đã được chấp nhận, không tự chứng minh dữ liệu đã nằm bền vững trên storage.

## 10. File offset và thứ tự đọc ghi

Với thao tác read/write tuần tự trên một open file description, hệ điều hành thường duy trì vị trí hiện tại (file offset).

### 10.1. Offset tăng theo số byte đã xử lý

Nếu read trả 512 byte, offset thường tiến thêm 512 byte. Nếu write chỉ trả 100 byte, phần còn lại cần được ghi tiếp từ vị trí thích hợp.

### 10.2. lseek

Trên Unix-like systems, lseek thay đổi file offset. Trace có thể có lseek khi chương trình tua file, xác định kích thước hoặc ghi đè một vùng.

### 10.3. pread/pwrite

pread/pwrite nhận offset tường minh và không thay đổi file offset dùng chung theo semantics Unix-like. Chúng hữu ích khi nhiều worker cần đọc/ghi các vùng khác nhau mà không tranh chấp offset.

### 10.4. O_APPEND

Với O_APPEND, mỗi write được định vị ở cuối file theo semantics của hệ điều hành, giúp tránh một số race giữa kiểm tra end-of-file và ghi. Nó không tự bảo đảm một chuỗi nhiều syscall trở thành một transaction nguyên tử.

### 10.5. Concurrent access

Nếu nhiều thread/process cùng đọc hoặc ghi file, cần hiểu descriptor có chia sẻ open file description hay không, có lock hoặc atomicity nào được bảo đảm và dữ liệu có thể xen kẽ ra sao.

## 11. Buffering ở user space

Một runtime hoặc thư viện I/O có thể giữ buffer trong user space trước khi gọi kernel.

~~~text
Application write calls
       |  |  |  |
       v  v  v  v
User-space output buffer
          |
          | flush / buffer full / close
          v
       write syscall
          |
          v
     Kernel page cache
          |
          v
      Storage layer
~~~

### 11.1. Nhiều API write có thể thành một syscall

Nếu caller ghi nhiều mẩu nhỏ vào buffered stream, runtime có thể gom chúng lại rồi gọi write một lần với buffer lớn hơn.

### 11.2. Một API write có thể chưa tạo syscall ngay

API có thể chỉ copy dữ liệu vào buffer user space và trả về. Syscall write chỉ xảy ra khi buffer đầy, flush được gọi hoặc stream đóng.

### 11.3. Flush user-space buffer

Flush thường đẩy dữ liệu từ buffer của thư viện xuống kernel thông qua syscall hoặc API hệ điều hành. Flush không nhất thiết đồng nghĩa thiết bị lưu trữ đã ghi bền vững.

### 11.4. Unbuffered hoặc direct I/O

Một số API hoặc mode có thể giảm hoặc bỏ buffering ở một lớp. Tuy nhiên, kernel, controller hoặc thiết bị vẫn có thể có cache riêng. Cần đọc semantics của mode cụ thể.

### 11.5. Trace không hiển thị mọi lần API được gọi

Nếu chỉ trace syscall, các lần write được phục vụ hoàn toàn bởi user-space buffer sẽ không xuất hiện. Muốn thấy API-level calls, cần instrumentation ở tầng thư viện/runtime hoặc profiler phù hợp.

## 12. Page cache và ý nghĩa của write completion

Hệ điều hành thường dùng page cache hoặc cơ chế buffering tương tự để tăng hiệu năng file I/O.

### 12.1. Write có thể cập nhật cache trước

Kernel có thể copy dữ liệu từ user buffer vào cache và đánh dấu các trang là dirty. Việc ghi xuống thiết bị có thể diễn ra sau.

### 12.2. Write completion không phải durability guarantee

Một write thành công không tự bảo đảm dữ liệu sống sót sau mất điện hoặc lỗi thiết bị. Mức bảo đảm phụ thuộc filesystem, mount options, storage stack và API đồng bộ.

### 12.3. fsync

Trên Unix-like systems, fsync yêu cầu đồng bộ dữ liệu và metadata liên quan của file theo contract nền tảng. Nó thường được dùng khi ứng dụng cần một mức durability rõ ràng.

### 12.4. fdatasync

fdatasync tập trung vào dữ liệu và metadata cần thiết để truy xuất dữ liệu đó. Khác biệt chính xác với fsync phụ thuộc hệ điều hành và filesystem.

### 12.5. Tên file và directory durability

Nếu ứng dụng tạo hoặc rename file rồi cần bảo đảm tên file mới tồn tại bền vững sau crash, đồng bộ file có thể chưa đủ. Trên một số filesystem Unix-like, cần đồng bộ cả directory chứa entry sau thao tác thay đổi tên.

### 12.6. Windows

Windows cung cấp các API flush như FlushFileBuffers cho những trường hợp cần yêu cầu đẩy buffer xuống thiết bị theo contract. Không nên suy diễn trực tiếp semantics từ fsync sang API khác.

## 13. Các đường I/O khác ngoài read/write

Nếu không thấy read/write trong trace, chương trình vẫn có thể đang đọc hoặc ghi dữ liệu.

### 13.1. Memory mapping

Ứng dụng có thể mmap file vào address space rồi truy cập dữ liệu như memory. Việc đọc/ghi có thể gây page fault và kernel xử lý page; không nhất thiết có một syscall read/write cho mỗi vùng dữ liệu.

### 13.2. copy_file_range hoặc sendfile

Một số hệ thống hỗ trợ operation copy dữ liệu giữa file hoặc từ file sang socket mà không cần chuyển toàn bộ payload qua user-space buffer. Trace có thể thấy syscall copy chuyên dụng.

### 13.3. Asynchronous I/O

Ứng dụng có thể submit yêu cầu I/O rồi nhận completion event sau. Trace cần theo dõi cả submission, completion và trạng thái buffer, không chỉ tìm read/write đồng bộ.

### 13.4. io_uring và cơ chế tương tự

Một số runtime có thể dùng submission/completion queue để giảm syscall overhead và hỗ trợ nhiều operation bất đồng bộ. Chi tiết phụ thuộc kernel và thư viện.

### 13.5. Direct I/O

Direct I/O có thể bỏ qua hoặc giảm vai trò page cache ở một số đường đi, đồng thời đặt yêu cầu alignment và semantics riêng. Không nên giả định direct I/O luôn nhanh hơn buffered I/O.

### 13.6. Windows overlapped I/O

Windows có thể dùng overlapped I/O và completion mechanism. Một thao tác ReadFile/WriteFile có thể hoàn tất đồng bộ hoặc bất đồng bộ tùy handle và cấu hình.

## 14. Timestamp và thời lượng syscall

Trace thường ghi timestamp hoặc duration để hỗ trợ phân tích.

### 14.1. Timestamp đầu vào

Timestamp có thể biểu thị thời điểm syscall bắt đầu hoặc thời điểm tracer quan sát event. Cần đọc tài liệu công cụ để hiểu semantics.

### 14.2. Duration

Duration thường đo khoảng thời gian syscall chưa trả về. Khoảng này có thể gồm thời gian chờ kernel, scheduling và I/O; không đồng nghĩa toàn bộ thời gian đó là thời gian thiết bị vật lý đọc/ghi.

### 14.3. Syscall nhanh không có nghĩa operation tổng thể nhanh

Ứng dụng có thể dành nhiều thời gian xử lý dữ liệu, chờ lock hoặc nằm trong user-space buffer mà syscall trace không đo.

### 14.4. Syscall chậm không luôn là disk chậm

read có thể chờ page fault, lock filesystem, remote filesystem, device hoặc scheduler. Cần ghép với disk/network telemetry và stack.

### 14.5. Dùng monotonic clock cho duration

Đo thời lượng nên dựa trên monotonic clock nếu công cụ hỗ trợ. Wall clock có thể bị điều chỉnh và không phù hợp để tính duration chính xác.

## 15. Những trường cần đọc trong một trace

Một trace file I/O thường có một số trường:

| Trường | Câu hỏi |
| --- | --- |
| Timestamp | Sự kiện xảy ra khi nào? |
| PID/TID | Process hoặc thread nào thực hiện? |
| Operation | open, read, write, close hay operation nào? |
| Path/FD/Handle | Đối tượng nào được thao tác? |
| Requested size | Caller yêu cầu tối đa bao nhiêu byte? |
| Returned value | Bao nhiêu byte đã xử lý hoặc operation trả kết quả gì? |
| Error | Nếu thất bại, lỗi nào được báo? |
| Duration | Syscall mất bao lâu mới trả về? |
| Flags/offset | File được mở hoặc truy cập theo mode nào? |

### 15.1. Ghép open với read/write

Tìm FD được trả về từ open rồi theo dõi FD đó ở các dòng read, write và close sau. Nhớ rằng FD có thể được tái sử dụng sau close.

### 15.2. Nhận diện path

Một số tracer hiển thị đường dẫn khi open hoặc dùng tùy chọn phân giải FD thành path. Nếu không có path, cần lần theo FD lifecycle.

### 15.3. Đọc requested size và returned bytes

Không chỉ xem số byte yêu cầu. So sánh với số byte trả về để phát hiện short read, partial write hoặc EOF.

### 15.4. Đọc error đúng ngữ cảnh

Lỗi có thể là điều kiện bình thường trong non-blocking I/O hoặc một nhánh retry. Cần xem operation, descriptor mode và cách ứng dụng xử lý.

### 15.5. Tách PID và TID

Nhiều thread có thể thực hiện I/O trong cùng process. Trace theo PID בלבד có thể làm mất thông tin về thread nào phát sinh operation hoặc bị block.

## 16. Bài lab: theo dõi một chuỗi copy file trên Linux

Phần này là ví dụ cụ thể dùng Linux và GNU userland. Các khái niệm cần học vẫn độc lập với ngôn ngữ lập trình; trên nền tảng khác, dùng công cụ trace tương đương.

### 16.1. Chuẩn bị

Tạo một thư mục thử nghiệm riêng và một file input nhỏ có nội dung đã biết. Ghi lại kích thước file. Dùng tên output mới để tránh ghi đè dữ liệu cần giữ.

Ví dụ tạo file trên Linux:

~~~sh
printf 'Runtime I/O exercise\nSecond line\n' > input.dat
wc -c input.dat
~~~

Lệnh trên tạo một file văn bản ngắn và in số byte của file. Kết quả phụ thuộc chính xác nội dung và line ending.

### 16.2. Chạy lệnh copy có trace

Với GNU dd và strace, có thể thử:

~~~sh
strace -f -ttT -yy -e trace=openat,read,write,close,fsync -o trace.log \
  dd if=input.dat of=output.dat bs=4096 status=none
~~~

Ý nghĩa các tùy chọn chính:

- -f: theo dõi process con nếu có.
- -tt: hiển thị timestamp chi tiết.
- -T: hiển thị thời lượng syscall.
- -yy: cố gắng hiển thị thông tin path gắn với descriptor trên phiên bản strace hỗ trợ.
- -e trace=...: lọc các operation quan tâm.
- -o: ghi trace ra file.

Tùy phiên bản công cụ và cách triển khai copy, trace có thể có thêm syscall phụ hoặc dùng operation copy chuyên dụng. Nếu không thấy read/write như dự kiến, mở rộng filter để quan sát metadata và fast-copy operation.

### 16.3. Kiểm tra nội dung đầu ra

Trên Linux, có thể so sánh hai file:

~~~sh
cmp input.dat output.dat
sha256sum input.dat output.dat
~~~

Nếu cmp không báo khác biệt và hash giống nhau, nội dung hai file trùng nhau theo phép kiểm tra đã dùng. Đây là bước xác minh kết quả, không thay thế việc đọc trace.

### 16.4. Lưu điều kiện thử nghiệm

Ghi OS/kernel, phiên bản công cụ, kích thước file, buffer size, lệnh chạy, thời điểm và các tiến trình khác có thể ảnh hưởng kết quả. Chạy lại với file lớn hơn để quan sát nhiều chu kỳ I/O.

### 16.5. Giới hạn quyền

Trace process của chính mình thường dễ hơn trace process của user khác hoặc system service. Attach có thể cần quyền quản trị hoặc policy đặc biệt. Chỉ dùng quyền cần thiết và theo quy định môi trường.

## 17. Cách đọc trace của bài lab

Khi mở trace.log, tìm các dòng open đầu tiên rồi ghi lại FD trả về.

### 17.1. Lập bảng descriptor

| FD | Path | Mục đích | Thời điểm close |
| ---: | --- | --- | --- |
| 3 | input.dat | Nguồn đọc | Khi kết thúc vòng lặp |
| 4 | output.dat | Đích ghi | Sau khi ghi xong |

FD cụ thể có thể khác do các descriptor khác đã được mở trước đó.

### 17.2. Lập bảng read/write

Với mỗi read, ghi requested bytes và returned bytes. Với mỗi write, ghi requested bytes và returned bytes. Cộng dồn số byte thực tế đã đọc và đã ghi.

| Lần | Operation | FD | Requested | Returned | Diễn giải |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | read | 3 | 4096 | 4096 | Nhận đủ buffer |
| 2 | write | 4 | 4096 | 4096 | Ghi đủ phần vừa đọc |
| 3 | read | 3 | 4096 | 512 | Short read hợp lệ |
| 4 | write | 4 | 512 | 512 | Ghi phần còn lại |
| 5 | read | 3 | 4096 | 0 | EOF |

Đây là dữ liệu minh họa; trace thực tế phụ thuộc kích thước file và hành vi công cụ.

### 17.3. Đối chiếu tổng byte

Tổng byte read dương phải bằng kích thước dữ liệu nguồn đã đọc trong ví dụ copy đơn giản. Tổng byte write thành công phải bằng số byte cần ghi. Nếu có partial write, phải cộng số byte thực tế và kiểm tra các lần retry.

### 17.4. Kiểm tra thứ tự

Thông thường output phải được mở trước khi ghi. Mọi write vào FD đích phải xảy ra sau open thành công. close phải xảy ra sau lần sử dụng cuối của descriptor.

### 17.5. Tìm lỗi

Nếu open thất bại, không mong đợi read tiếp tục trên FD chưa được tạo. Nếu read lỗi, kiểm tra chương trình có retry hoặc kết thúc đúng. Nếu write lỗi, output có thể không đầy đủ.

## 18. Bài tập: phân tích một trace mẫu

Đọc trace giả định dưới đây:

~~~text
10:00:00.001 openat("source.bin", O_RDONLY) = 5
10:00:00.002 openat("target.bin", O_WRONLY|O_CREAT|O_TRUNC) = 6
10:00:00.004 read(5, 2048) = 2048
10:00:00.005 write(6, 2048) = 2048
10:00:00.006 read(5, 2048) = 700
10:00:00.007 write(6, 700) = 300
10:00:00.008 write(6, 400) = 400
10:00:00.009 read(5, 2048) = 0
10:00:00.010 close(5) = 0
10:00:00.011 close(6) = 0
~~~

### Câu hỏi

1. File nguồn và file đích dùng descriptor nào?
2. File nguồn có bao nhiêu byte đã được đọc?
3. Vì sao lần read thứ hai trả 700 byte mà không phải 2.048 byte?
4. Lần write thứ hai chỉ trả 300 byte. Chương trình cần làm gì?
5. Tổng số byte đã ghi thành công là bao nhiêu?
6. Giá trị read bằng 0 có ý nghĩa gì trong ví dụ này?
7. Trace có chứng minh dữ liệu đã bền vững trên thiết bị không?
8. Vì sao không thể kết luận chương trình chỉ gọi hai hàm I/O ở cấp ứng dụng từ trace này?

### Lời giải

1. source.bin dùng FD 5; target.bin dùng FD 6.
2. Tổng read dương là 2.048 + 700 = 2.748 byte.
3. read được phép trả ít hơn số byte yêu cầu. File chỉ còn 700 byte ở lần đọc đó hoặc operation chỉ cung cấp từng phần.
4. Tiếp tục write 400 byte còn lại. Trace cho thấy lần write kế tiếp đã ghi 400 byte.
5. Tổng write thành công là 2.048 + 300 + 400 = 2.748 byte.
6. Với file thông thường, read trả 0 báo EOF ở vị trí hiện tại.
7. Không. Trace chỉ cho thấy write hoàn tất theo syscall contract; không có fsync hoặc bằng chứng durability tương ứng.
8. Runtime có thể buffer, chia nhỏ, gom nhiều lần API hoặc gọi thêm operation phụ. Trace chỉ hiển thị system call được quan sát.

## 19. Bài tập: phát hiện lỗi trong chuỗi I/O

Xét trace:

~~~text
openat("input.bin", O_RDONLY) = 3
openat("output.bin", O_WRONLY|O_CREAT|O_TRUNC) = 4
read(3, 1024) = 1024
write(4, 1024) = 1024
read(3, 1024) = 512
write(4, 512) = -1 ENOSPC
close(3) = 0
close(4) = 0
~~~

### Câu hỏi

1. Operation nào thất bại?
2. ENOSPC thường chỉ tình huống gì?
3. Có thể kết luận output chứa đủ dữ liệu nguồn không?
4. close thành công có làm cho lần write lỗi trở thành thành công không?
5. Ứng dụng nên báo trạng thái công việc thế nào?

### Lời giải

1. write vào FD 4 thất bại.
2. ENOSPC thường biểu thị không còn đủ không gian lưu trữ hoặc quota liên quan để hoàn tất thao tác.
3. Không. Chỉ 1.024 byte đầu được ghi thành công; phần 512 byte sau thất bại.
4. Không. close giải phóng descriptor; nó không đảo ngược lỗi write trước đó.
5. Báo copy thất bại hoặc output không hoàn chỉnh, ghi nhận lỗi và tránh công bố file đích như một bản copy thành công.

### Câu hỏi mở rộng

Nếu chương trình ghi trực tiếp vào file đích đang được người dùng đọc, người dùng có thể nhìn thấy file dở dang. Một thiết kế an toàn hơn có thể ghi vào file tạm, kiểm tra hoàn tất, đồng bộ theo durability requirement rồi rename sang tên đích. Tính nguyên tử và durability của quy trình còn phụ thuộc filesystem và việc đồng bộ directory.

## 20. Bài tập: phân biệt buffering với syscall

Giả sử ứng dụng gọi API write 100 lần, mỗi lần 10 byte, vào một buffered stream. Trace chỉ thấy một syscall write 1.000 byte khi flush.

### Câu hỏi

1. Có phải 99 lần gọi API đã bị mất không?
2. Vì sao chỉ thấy một syscall?
3. Nếu process crash trước flush, dữ liệu có thể ra sao?
4. Nếu flush thành công, dữ liệu đã bền vững chưa?

### Lời giải

1. Không. Các lần API write có thể đã copy dữ liệu vào buffer user space.
2. Runtime gom dữ liệu và phát một syscall lớn khi buffer được flush.
3. Dữ liệu còn trong user-space buffer có thể mất khi process kết thúc đột ngột.
4. Chưa chắc. Flush user-space buffer thường chỉ đẩy dữ liệu xuống kernel; durability cần cơ chế đồng bộ phù hợp như fsync hoặc API tương đương.

## 21. Bài tập: đọc thời lượng syscall

Trace giả định:

~~~text
10:01:00.000 read(3, 4096) = 4096 <0.0002>
10:01:00.010 read(3, 4096) = 4096 <0.0850>
10:01:00.096 read(3, 4096) = 0 <0.0001>
~~~

### Câu hỏi

1. Lần read nào mất thời gian lâu nhất?
2. Có thể khẳng định lần thứ hai đã đọc từ thiết bị vật lý không?
3. Những nguyên nhân nào có thể giải thích duration dài?
4. Cần ghép thêm dữ liệu nào để xác định bottleneck?

### Lời giải

1. Lần read thứ hai có duration khoảng 85 ms.
2. Không. Nó có thể chờ page fault, remote filesystem, lock, scheduler hoặc I/O thiết bị; trace đơn lẻ không xác định chính xác nguồn chờ.
3. Cache miss, storage latency, network filesystem, contention, scheduler delay hoặc các tầng kernel khác.
4. Ghép disk/network metrics, filesystem context, process/thread state, stack sample và các operation liên quan.

## 22. Công cụ theo dõi trên các hệ điều hành

Không có một công cụ duy nhất phù hợp mọi nền tảng. Chọn công cụ theo tầng cần quan sát.

| Nền tảng | Công cụ thường gặp | Loại dữ liệu |
| --- | --- | --- |
| Linux | strace | System call, argument, return value, duration |
| Linux | perf, tracepoints, eBPF tools | Kernel event, scheduling, I/O path và latency |
| Windows | Process Monitor | File/process/registry/network-related events ở lớp quan sát của công cụ |
| Windows | ETW/WPR/WPA | Event tracing từ kernel và provider của hệ thống/ứng dụng |
| macOS | Instruments, fs_usage và công cụ tracing hệ thống | File activity, syscall/kernel activity tùy công cụ và quyền |

### 22.1. Linux strace

strace có thể theo dõi syscall của process được launch hoặc attach. Bộ lọc giúp giới hạn output vào open/read/write/close và operation liên quan. Tùy chọn và khả năng hiển thị path phụ thuộc phiên bản.

### 22.2. Linux perf và eBPF

Các công cụ này hữu ích khi cần phân tích scheduling, I/O latency, kernel stack hoặc hành vi trên diện rộng với overhead được kiểm soát. Chúng đòi hỏi hiểu event, privilege và kernel support.

### 22.3. Windows Process Monitor

Process Monitor giúp lọc theo process, path và operation như CreateFile, ReadFile, WriteFile hoặc CloseFile. Đây là cách quan sát hoạt động file ở lớp công cụ; không nên gọi mọi event hiển thị là một syscall thô.

### 22.4. Windows ETW

ETW cho phép thu thập event từ kernel và provider khác. Windows Performance Recorder/Analyzer có thể hỗ trợ phân tích file I/O, disk activity và thời gian.

### 22.5. macOS

Công cụ hệ thống có thể hiển thị hoạt động file và kernel. Một số công cụ yêu cầu quyền đặc biệt hoặc bị giới hạn bởi cơ chế bảo vệ hệ thống.

### 22.6. Đọc đúng lớp abstraction

Trước khi diễn giải, xác định công cụ ghi system call, OS API, filesystem event, device I/O hay application span. Tên event giống nhau không bảo đảm semantics giống nhau.

## 23. Quyền truy cập, overhead và dữ liệu nhạy cảm

Tracing làm tăng lượng dữ liệu và có thể tác động tới timing của chương trình.

### 23.1. Quyền

Attach vào process khác hoặc thu thập kernel event có thể cần quyền quản trị, capability hoặc policy cho phép. Không cố vượt qua cơ chế bảo vệ của hệ thống.

### 23.2. Overhead

Trace từng syscall với timestamp và argument có thể làm thay đổi latency, đặc biệt với workload có nhiều syscall nhỏ. Bắt đầu bằng filter hẹp rồi mở rộng khi cần.

### 23.3. Buffer và payload

Một số công cụ có thể ghi nội dung buffer hoặc dữ liệu nhạy cảm nếu bật chế độ phù hợp. Mặc định chỉ thu thập metadata cần thiết cho bài tập.

### 23.4. Trace file

Trace có thể chứa username, path, tên file, endpoint và cấu trúc dữ liệu. Lưu trong thư mục kiểm soát quyền, đặt retention và xóa khi hết mục đích.

### 23.5. Tránh kết luận từ một lần đo

Tracing có overhead và môi trường có nhiễu. Nếu đang benchmark hiệu năng, so sánh run có tracing và không tracing để hiểu tác động của công cụ.

## 24. Những trường hợp trace không giống chuỗi mẫu

Một trace thực tế có thể có nhiều dòng hơn hoặc ít dòng hơn ví dụ.

### 24.1. Metadata calls

Có thể thấy stat, fstat, newfstatat, access hoặc operation tương tự để kiểm tra file và metadata.

### 24.2. Descriptor phụ

Process có thể mở thư viện, log, config, locale hoặc file runtime khác trước khi mở file input. FD của input/output vì thế không nhất thiết là 3 và 4.

### 24.3. Read/write được chia nhỏ

Runtime, kernel hoặc application logic có thể chia operation theo buffer size, readiness, signal hoặc giới hạn thiết bị.

### 24.4. Retry

Trace có thể lặp read/write sau EINTR, EAGAIN hoặc lỗi tạm thời. Cần kiểm tra retry policy và tránh retry vô hạn.

### 24.5. Memory mapping

Thấy mmap/munmap và page fault-related events thay vì read/write thông thường có thể là dấu hiệu file được truy cập qua mapping.

### 24.6. Copy offload

Thấy copy_file_range, sendfile hoặc operation tương đương có thể giải thích vì sao không có cặp read/write cho từng buffer.

### 24.7. Asynchronous completion

Submission và completion có thể cách xa nhau. Phải nối operation ID hoặc request ID nếu công cụ cung cấp.

## 25. Checklist phân tích một chuỗi đọc ghi

Khi nhận một trace, lần lượt kiểm tra:

- Xác định process instance và thread thực hiện I/O.
- Tìm open/create thành công và ghi lại FD/handle.
- Ghép FD/handle với path và flags.
- Xác định file nguồn, file đích và mode truy cập.
- Đọc requested bytes và returned bytes của từng operation.
- Tách short read khỏi EOF.
- Kiểm tra partial write và phần còn lại đã được ghi tiếp chưa.
- Theo dõi file offset, append mode hoặc explicit offset nếu có.
- Tìm lỗi và xem ứng dụng có retry/cleanup đúng không.
- Tìm flush, fsync hoặc operation durability nếu yêu cầu dữ liệu bền vững.
- Xác định close và kiểm tra descriptor không bị dùng sau close.
- Đối chiếu tổng byte với kích thước và nội dung file đích.
- Xem buffering, mmap, async I/O hoặc fast-copy path có thay đổi đường đi không.
- Đọc duration cùng scheduling và device metrics trước khi kết luận bottleneck.

## 26. Mẫu báo cáo kết quả bài thực hành

Một báo cáo ngắn nên có:

| Mục | Nội dung cần ghi |
| --- | --- |
| Môi trường | OS/kernel, filesystem, công cụ và phiên bản |
| Workload | Lệnh chạy, file input, kích thước, buffer size |
| Process | PID/instance, process con nếu có |
| Open | Path, flags, FD/handle trả về |
| Read | Số lần gọi, requested/returned bytes, EOF/error |
| Write | Số lần gọi, requested/returned bytes, partial/error |
| Timing | Duration đáng chú ý và cách đo |
| Buffering | Có user-space buffering hoặc async path không |
| Durability | Có flush/fsync hoặc cơ chế tương đương không |
| Close | Descriptor/handle đã được đóng chưa |
| Verification | So sánh kích thước, nội dung hoặc checksum |
| Conclusion | Chuỗi operation và giới hạn của bằng chứng |

### 26.1. Kết luận cần phân biệt dữ kiện và suy luận

Ví dụ: “Trace ghi nhận read FD 3 trả 512 byte” là dữ kiện. “File chỉ còn 512 byte” là suy luận hợp lý nếu đã xác minh offset và loại file. “Ổ đĩa vật lý đọc mất 85 ms” cần thêm bằng chứng ngoài duration của syscall.

### 26.2. Nêu giới hạn quan sát

Ghi rõ filter syscall, sampling, quyền, công cụ và những operation không được thu thập. Không thấy event trong trace không chứng minh operation không xảy ra nếu filter không bao gồm nó.

## 27. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Một API read tương ứng một syscall read.”**  
Runtime có thể buffer, gom hoặc chia nhỏ thao tác.

**Nhầm lẫn 2 — “read trả ít byte hơn yêu cầu nghĩa là lỗi.”**  
Short read có thể hoàn toàn hợp lệ; phải tiếp tục đọc theo contract.

**Nhầm lẫn 3 — “read trả 0 nghĩa là file rỗng.”**  
Trong chuỗi đọc file, nó thường biểu thị EOF tại offset hiện tại; file có thể đã được đọc một phần trước đó.

**Nhầm lẫn 4 — “write thành công nghĩa là dữ liệu đã xuống đĩa.”**  
Dữ liệu có thể mới được kernel nhận vào cache/buffer. Durability cần cơ chế đồng bộ phù hợp.

**Nhầm lẫn 5 — “Không thấy read/write thì không có file I/O.”**  
Ứng dụng có thể dùng mmap, copy offload, asynchronous I/O hoặc API khác.

**Nhầm lẫn 6 — “FD 3 luôn là file input.”**  
FD được cấp theo bảng descriptor của process và có thể khác giữa lần chạy.

**Nhầm lẫn 7 — “Close thành công chứng minh mọi dữ liệu bền vững.”**  
Close giải phóng descriptor; durability là contract riêng.

**Nhầm lẫn 8 — “Duration của read chính là thời gian thiết bị đọc.”**  
Duration syscall có thể gồm nhiều dạng chờ kernel và scheduling.

**Nhầm lẫn 9 — “Trace không có lỗi nghĩa là ứng dụng thành công.”**  
Lỗi có thể xảy ra ở user space, dependency hoặc operation không nằm trong filter.

**Nhầm lẫn 10 — “Một trace đầy đủ luôn không ảnh hưởng hiệu năng.”**  
Instrumentation có thể tạo overhead và làm thay đổi timing.

## 28. Tự kiểm tra kiến thức

### Tình huống A: read trả 300 byte

Chương trình yêu cầu 4.096 byte nhưng read trả 300. Có nên kết thúc vòng lặp ngay không?

**Gợi ý:** không. Nếu giá trị dương, xử lý 300 byte rồi tiếp tục đọc; chỉ EOF khi read trả 0 với file thông thường.

### Tình huống B: write trả ít hơn yêu cầu

write yêu cầu 1.000 byte nhưng chỉ trả 600. Còn phải làm gì?

**Gợi ý:** ghi tiếp 400 byte còn lại, xử lý lỗi và cập nhật offset buffer đúng.

### Tình huống C: không thấy read syscall

Ứng dụng đọc file nhưng trace chỉ thấy mmap. Có phải trace sai?

**Gợi ý:** chưa chắc. Ứng dụng có thể ánh xạ file vào address space và truy cập qua memory; page fault xử lý việc nạp trang.

### Tình huống D: write trả thành công nhưng mất điện

Có thể kết luận dữ liệu chắc chắn tồn tại sau khi máy bật lại không?

**Gợi ý:** không. Cần hiểu durability contract và dùng cơ chế đồng bộ phù hợp.

### Tình huống E: read mất 100 ms

Có thể kết luận thiết bị lưu trữ mất 100 ms để đọc không?

**Gợi ý:** không. Duration syscall có thể gồm page fault, network filesystem, lock hoặc scheduling delay.

### Tình huống F: 50 lần API write nhưng chỉ 2 syscall

Điều gì có thể giải thích?

**Gợi ý:** user-space buffering đã gom nhiều lần ghi trước khi flush xuống kernel.

### Tình huống G: close sau lỗi write

File descriptor close thành công sau khi write báo ENOSPC. File output có đầy đủ không?

**Gợi ý:** không. close không biến lần write thất bại thành thành công; phải báo output không hoàn chỉnh.

### Tình huống H: FD được dùng lại

Trace đóng FD 4 rồi mở một file khác cũng nhận FD 4. Có phải cùng file không?

**Gợi ý:** không. Descriptor được tái sử dụng; cần theo dõi từng khoảng open-close.

## 29. Ghi nhớ cốt lõi

**System call trace cho thấy cách chương trình yêu cầu kernel thực hiện I/O; muốn giải thích đúng một chuỗi đọc ghi, phải theo dõi descriptor, byte count, trạng thái trả về, buffering và durability.**

- System call là ranh giới yêu cầu dịch vụ kernel; API cấp cao và syscall không ánh xạ một-một.
- open/openat tạo descriptor/handle; read và write thao tác qua định danh đó; close kết thúc việc sử dụng descriptor.
- FD thuộc bảng descriptor của process, có thể được tái sử dụng và không phải tên file.
- read trả số byte thực tế; short read hợp lệ, 0 thường là EOF với file thông thường, giá trị lỗi cần được xử lý theo contract.
- write có thể partial; chương trình phải ghi phần còn lại hoặc báo lỗi.
- File offset, append mode và explicit offset ảnh hưởng vị trí dữ liệu được đọc/ghi.
- User-space buffering có thể gom nhiều API operation thành ít syscall; flush user buffer chưa chắc bảo đảm durability.
- Page cache có thể nhận dữ liệu trước khi storage ghi bền vững; fsync hoặc API tương đương được dùng khi cần durability theo contract.
- mmap, asynchronous I/O và copy offload có thể tạo đường I/O không xuất hiện thành cặp read/write đơn giản.
- Syscall duration không tự chứng minh thời gian thiết bị; cần ghép scheduling, filesystem và device telemetry.
- Trace cần filter phù hợp, quyền hợp lệ và bảo vệ dữ liệu nhạy cảm.
- Xác minh tổng byte và nội dung output để nối bằng chứng trace với kết quả thực tế.

Khi có thể giải thích từng lần open, read, write và close, đồng thời chỉ ra phần dữ liệu đã đi qua từng bước và giới hạn của trace, người học đã nắm được cách quan sát một chuỗi I/O ở ranh giới hệ điều hành. Đây là kỹ năng nền tảng cho việc tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
