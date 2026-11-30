# I/O có đệm, I/O trực tiếp và I/O đồng bộ xuống lưu trữ

Khi một chương trình ghi dữ liệu vào file, lời gọi ghi trả về không nhất thiết có nghĩa dữ liệu đã nằm an toàn trên thiết bị lưu trữ. Với buffered I/O, kernel thường nhận dữ liệu vào page cache rồi ghi xuống thiết bị sau. Với direct I/O, ứng dụng yêu cầu đường đọc/ghi file hạn chế việc dùng page cache. Với synchronous I/O, ứng dụng yêu cầu thao tác chỉ được xem là hoàn tất theo một điều kiện đồng bộ cụ thể; nếu cần độ bền vững, điều kiện đó phải bao gồm việc đồng bộ dữ liệu và metadata cần thiết xuống tầng lưu trữ.

Ba khái niệm này thường bị nhầm là ba lựa chọn loại trừ nhau. Thực tế, **buffered/direct** mô tả cách dữ liệu đi qua cache của kernel, còn **synchronous/asynchronous** mô tả cách ứng dụng chờ kết quả. **Durability** lại là câu hỏi dữ liệu có còn sau sự cố hay không. Một thao tác có thể dùng buffered I/O nhưng vẫn yêu cầu đồng bộ bằng fsync hoặc O_SYNC; một thao tác dùng O_DIRECT không tự động bảo đảm dữ liệu bền vững.

Trên Linux, buffered file I/O thường dùng page cache. Khi đọc, kernel có thể lấy dữ liệu từ page cache hoặc đọc từ storage rồi đưa vào cache. Khi ghi, kernel thường copy dữ liệu vào page cache, đánh dấu dirty và ghi xuống thiết bị sau. O_DIRECT yêu cầu giảm hoặc bỏ qua page cache cho dữ liệu file theo khả năng của filesystem và thiết bị, nhưng thường có yêu cầu alignment và không có nghĩa mọi thao tác đều zero-copy. O_SYNC/O_DSYNC, fsync và fdatasync cung cấp các mức đồng bộ khác nhau để ứng dụng kiểm soát thời điểm hoàn tất và độ bền vững.

Bài học tập trung vào cách chọn đúng cơ chế theo workload: file đọc lặp lại, database tự quản lý cache, log cần bảo toàn sau crash, ứng dụng ghi theo batch hoặc workload cần latency ổn định. Mục tiêu là hiểu rõ đường đi dữ liệu, giới hạn của từng API và cách kiểm chứng bằng công cụ Linux.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt buffered I/O, direct I/O, synchronous I/O, asynchronous I/O và durable I/O.
2. Mô tả đường đi của thao tác đọc/ghi qua user space, kernel page cache, filesystem, block layer, driver và thiết bị.
3. Giải thích cache hit/miss, read-ahead, dirty page và writeback trong buffered I/O.
4. Giải thích vai trò và giới hạn của cờ O_DIRECT.
5. Nhận biết các yêu cầu alignment của buffer, offset và length khi dùng direct I/O.
6. Phân biệt việc syscall trả về với việc dữ liệu đã được đồng bộ bền vững.
7. So sánh O_SYNC, O_DSYNC, fsync và fdatasync.
8. Giải thích vì sao fflush không tương đương fsync và close không tự bảo đảm durability.
9. Kết hợp direct I/O với yêu cầu đồng bộ khi workload cần cả hai.
10. Phân tích tính nhất quán khi trộn buffered I/O và direct I/O trên cùng file.
11. Xử lý partial read/write, EINTR, ENOSPC và lỗi writeback bị trì hoãn.
12. Chọn cơ chế I/O dựa trên working set, latency, throughput, memory budget và yêu cầu phục hồi.
13. Dùng strace, iostat, vmstat, /proc/PID/io và fio để quan sát, đo đạc I/O.
14. Thiết kế thử nghiệm có kiểm soát để so sánh buffered, direct và synchronous I/O.

## 1. Ba trục cần phân biệt

### 1.1. Buffered I/O

**Buffered I/O** là cách truy cập file sử dụng page cache của kernel cho dữ liệu file. Khi đọc, kernel có thể phục vụ từ cache; khi ghi, kernel thường nhận dữ liệu vào cache trước rồi ghi xuống thiết bị theo writeback policy.

Lợi ích:

- Tận dụng dữ liệu đã nằm trong RAM.
- Giảm số lần đọc storage khi truy cập lặp.
- Kernel có thể read-ahead cho truy cập tuần tự.
- Kernel có thể gom các lần ghi nhỏ thành I/O lớn.
- Ứng dụng không cần tự quản lý toàn bộ cache của file.

Đánh đổi:

- Dữ liệu có thể tồn tại đồng thời trong user buffer và page cache.
- Có thể có copy giữa user space và kernel space.
- Thời điểm write trả về thường sớm hơn thời điểm dữ liệu bền vững.
- Page cache có thể bị reclaim khi hệ thống chịu áp lực bộ nhớ.

### 1.2. Direct I/O

**Direct I/O** là chế độ yêu cầu đường đọc/ghi file hạn chế hoặc bỏ qua page cache cho dữ liệu file. Trên Linux, cờ thường dùng là O_DIRECT.

Lợi ích có thể có:

- Tránh làm nóng hoặc đẩy dữ liệu khác khỏi page cache.
- Giảm một số lần copy giữa page cache và user buffer.
- Phù hợp với ứng dụng tự quản lý cache hoặc workload có access pattern riêng.
- Giúp ứng dụng kiểm soát rõ hơn buffer và lịch I/O trong một số hệ thống.

Đánh đổi:

- Có thể yêu cầu alignment nghiêm ngặt.
- Ứng dụng phải tự quản lý cache và locality.
- Không tự bảo đảm dữ liệu bền vững.
- Có thể chậm hơn buffered I/O nếu dữ liệu được truy cập lặp lại.
- Tương tác với buffered I/O trên cùng file cần được xử lý cẩn thận.
- Không phải mọi filesystem và đường I/O đều hỗ trợ giống nhau.

### 1.3. Synchronous I/O

**Synchronous I/O** theo nghĩa API là thao tác mà luồng gọi chờ kết quả hoàn tất theo semantics của lời gọi. Ví dụ, read thông thường trên file có thể chờ dữ liệu sẵn sàng rồi mới trả về; write thông thường có thể trả về sau khi kernel đã nhận dữ liệu, dù dữ liệu vẫn còn dirty trong page cache.

Điểm quan trọng: **blocking syscall không đồng nghĩa durable write**. write có thể chặn cho đến khi kernel copy dữ liệu vào page cache nhưng không chờ thiết bị xác nhận dữ liệu đã bền vững. Muốn yêu cầu đồng bộ xuống storage, cần dùng O_SYNC/O_DSYNC hoặc fsync/fdatasync theo semantics thích hợp.

### 1.4. Asynchronous I/O

**Asynchronous I/O** cho phép ứng dụng gửi yêu cầu rồi tiếp tục làm việc khác; kết quả được thông báo sau qua completion event, callback, queue hoặc cơ chế tương đương.

Asynchronous không tự động có nghĩa direct I/O hoặc buffered I/O. Một API async có thể dùng page cache hoặc direct I/O tùy cơ chế. Tương tự, async completion cũng không tự động có nghĩa dữ liệu đã bền vững nếu không có yêu cầu durability.

### 1.5. Durability

**Durability** là khả năng dữ liệu đã được xác nhận vẫn tồn tại sau sự cố trong phạm vi bảo đảm của filesystem, kernel, controller và thiết bị. Để đạt durability, cần xét cả:

- Buffer trong thư viện ở user space.
- Page cache và writeback của kernel.
- Filesystem journal/metadata.
- Block layer và lệnh flush/FUA.
- Cache ghi của controller hoặc thiết bị.
- Khả năng bảo vệ cache khi mất điện.

Một lời gọi write thành công chỉ nói rằng tầng API đã nhận số byte được báo. Nó không tự chứng minh toàn bộ đường lưu trữ đã hoàn tất đồng bộ.

### 1.6. Bảng phân biệt

| Khái niệm | Câu hỏi được trả lời | Cơ chế thường gặp |
| --- | --- | --- |
| Buffered | Dữ liệu file có đi qua page cache không? | read/write thông thường |
| Direct | Có yêu cầu hạn chế page cache cho file data không? | O_DIRECT |
| Synchronous | Luồng gọi chờ thao tác đến điều kiện hoàn tất nào? | read/write blocking, O_SYNC/O_DSYNC |
| Asynchronous | Ứng dụng có thể nhận completion sau khi tiếp tục làm việc không? | io_uring, AIO hoặc API async |
| Durable | Dữ liệu có được yêu cầu đồng bộ để tồn tại sau crash không? | fsync, fdatasync, O_SYNC/O_DSYNC |

Các cặp này không loại trừ nhau. Ví dụ, buffered + synchronous durability là một lựa chọn phổ biến cho ứng dụng ghi log theo batch; direct + synchronous durability có thể được dùng trong database hoặc workload tự quản lý cache.

## 2. Đường đi của buffered read

### 2.1. Cache hit

Khi ứng dụng gọi read và dữ liệu đã có trong page cache:

1. Luồng ứng dụng gọi syscall read.
2. CPU chuyển từ user mode sang kernel mode.
3. Kernel kiểm tra file descriptor, offset và quyền truy cập.
4. Filesystem tìm trang dữ liệu tương ứng trong page cache.
5. Kernel copy dữ liệu cần đọc vào buffer của ứng dụng.
6. read trả về số byte đã đọc.

~~~text
Application buffer
       ▲
       │ copy_to_user
       │
Kernel page cache (cache hit)
       │
       └── Không cần đọc lại storage trong lần này
~~~

Cache hit tránh I/O vật lý, nhưng buffered read thông thường vẫn có thể cần copy từ page cache sang user buffer. Vì vậy, cache hit không đồng nghĩa zero-copy.

### 2.2. Cache miss

Nếu trang chưa có trong page cache:

1. Kernel xác định vùng file cần đọc.
2. Filesystem tạo hoặc tìm cấu trúc quản lý trang/folio.
3. Yêu cầu đọc được đưa xuống block layer.
4. Driver chuẩn bị request và DMA mapping nếu thiết bị hỗ trợ.
5. Thiết bị đọc dữ liệu từ media và chuyển vào RAM.
6. Kernel đánh dấu dữ liệu sẵn sàng trong page cache.
7. Kernel copy phần dữ liệu cần thiết vào user buffer.
8. read trả về cho ứng dụng.

~~~text
Storage media
     │
     │ I/O request
     ▼
Device / controller
     │
     │ DMA
     ▼
RAM: kernel page cache
     │
     │ copy_to_user
     ▼
Application buffer
~~~

DMA giảm công việc CPU phải copy từng byte từ thiết bị vào RAM. Tuy nhiên, buffered read vẫn thường có bước copy page cache sang user space.

### 2.3. Read-ahead

Khi phát hiện truy cập tuần tự, kernel có thể đọc trước các vùng file kế tiếp. Nếu ứng dụng tiếp tục đọc theo thứ tự, dữ liệu có thể đã nằm trong page cache khi được yêu cầu.

Read-ahead có thể tăng throughput nhưng không phải lúc nào cũng hữu ích. Với truy cập ngẫu nhiên, đọc trước có thể đưa dữ liệu không cần thiết vào RAM, tiêu tốn I/O và đẩy cache hữu ích ra ngoài.

### 2.4. Khi buffered read phù hợp

Buffered read thường phù hợp khi:

- File được đọc lặp lại.
- Working set có thể nằm trong RAM.
- Ứng dụng muốn tận dụng page cache chung của hệ điều hành.
- Truy cập tuần tự và read-ahead có lợi.
- Ứng dụng không muốn tự quản lý alignment và cache.

Ví dụ: web server đọc file tĩnh, công cụ xử lý log, ứng dụng đọc cấu hình hoặc dịch vụ dùng thư viện chuẩn.

## 3. Đường đi của buffered write

### 3.1. write thường cập nhật page cache

Với buffered write, kernel thường copy dữ liệu từ user buffer vào page cache, đánh dấu trang là dirty và có thể trả về trước khi thiết bị lưu trữ ghi xong.

~~~text
Application buffer
       │
       │ copy_from_user
       ▼
Kernel page cache
       │
       │ mark dirty
       ▼
Background writeback
       │
       ▼
Block layer / driver
       │
       │ DMA
       ▼
Storage device
~~~

Cơ chế này giúp ứng dụng tiếp tục làm việc trong khi kernel gom nhiều thay đổi và ghi xuống thiết bị theo lô.

### 3.2. Dirty page và writeback

- **Clean page:** nội dung trong RAM khớp với backing file và thường có thể loại bỏ để đọc lại khi cần.
- **Dirty page:** đã thay đổi nhưng chưa được ghi lại đầy đủ xuống backing storage.
- **Writeback:** quá trình kernel ghi dirty pages xuống thiết bị.

Kernel có thể khởi động writeback khi số dirty pages vượt ngưỡng, theo timer, khi reclaim bộ nhớ hoặc khi ứng dụng yêu cầu đồng bộ.

### 3.3. Vì sao write trả về sớm?

Nếu mỗi write đều chờ storage hoàn tất vật lý, throughput có thể giảm mạnh. Buffered write cho phép kernel nhận dữ liệu vào RAM trước rồi gom nhiều lần ghi nhỏ thành request lớn hơn.

Ví dụ ứng dụng ghi 1.000 record:

- Ghi từng record bằng write nhỏ có thể tạo nhiều syscall.
- Thư viện hoặc ứng dụng gom record thành buffer.
- Kernel nhận các block dữ liệu vào page cache.
- Filesystem/block layer có thể kết hợp các vùng ghi tương thích.
- Writeback ghi dữ liệu theo lô.

Lợi ích là giảm overhead cố định. Đánh đổi là có một khoảng thời gian dữ liệu chỉ tồn tại trong bộ nhớ volatile.

### 3.4. Khi buffered write phù hợp

Buffered write thường phù hợp khi:

- Throughput quan trọng hơn latency của từng lần ghi.
- Kernel page cache giúp gom và tối ưu I/O.
- Dữ liệu được đọc lại sau khi ghi.
- Ứng dụng chấp nhận đồng bộ theo batch hoặc theo transaction.
- Ứng dụng không cần tự quản lý cache.

Ví dụ: ghi log có thể mất một khoảng dữ liệu nhỏ khi crash, ghi file tải xuống rồi đồng bộ khi hoàn tất, hoặc xử lý file tuần tự.

## 4. Direct I/O với O_DIRECT

### 4.1. O_DIRECT làm gì?

Trên Linux, O_DIRECT là cờ truyền cho open để yêu cầu I/O file hạn chế tác động của page cache đối với dữ liệu. Mục tiêu là tránh page cache cho đường data I/O theo hỗ trợ của filesystem/kernel.

~~~c
int fd = open("data.bin", O_RDONLY | O_DIRECT);
~~~

O_DIRECT không có nghĩa:

- Mọi metadata đều bỏ qua cache.
- Không còn bất kỳ buffer nào trong kernel hoặc thiết bị.
- CPU hoàn toàn không copy dữ liệu.
- Thao tác tự động bền vững sau mất điện.
- Hiệu năng luôn cao hơn buffered I/O.

Cơ chế cụ thể phụ thuộc filesystem, kernel, thiết bị và loại file.

### 4.2. Đường đi direct read

Với direct read, kernel thường tránh đưa dữ liệu file vào page cache. Buffer user-space phải đáp ứng các yêu cầu alignment. Kernel/driver có thể pin hoặc map các trang và phối hợp DMA để thiết bị chuyển dữ liệu vào vùng RAM tương ứng.

~~~text
Application buffer (aligned)
       ▲
       │ data transfer theo direct-I/O path
       │
Kernel / filesystem / driver
       ▲
       │ DMA hoặc cơ chế thiết bị phù hợp
       │
Storage device
~~~

Sơ đồ khái quát. Direct I/O vẫn đi qua kernel, filesystem và driver để kiểm tra quyền, ánh xạ, quản lý request và xử lý lỗi. Không nên hiểu chữ direct là ứng dụng nói chuyện trực tiếp với thiết bị mà không qua kernel.

### 4.3. Alignment requirements

Direct I/O thường yêu cầu alignment cho một hoặc nhiều thành phần:

- Địa chỉ buffer trong RAM.
- File offset.
- Số byte yêu cầu đọc/ghi.

Alignment có thể phụ thuộc filesystem, thiết bị, loại file và kernel. Một số hệ thống yêu cầu căn theo logical block size hoặc memory alignment riêng; không nên mặc định mọi máy đều dùng 512 hoặc 4096 byte.

Linux có thể cung cấp thông tin alignment qua statx với cờ STATX_DIOALIGN trên các phiên bản kernel/filesystem hỗ trợ. Nếu không có, phải tra tài liệu filesystem hoặc kiểm tra điều kiện cụ thể của môi trường.

### 4.4. Cấp phát buffer có alignment

posix_memalign có thể cấp phát vùng nhớ theo alignment lũy thừa của hai và là bội của sizeof(void *):

~~~c
#include <stdlib.h>

void *buffer = NULL;
size_t alignment = 4096;
size_t length = 4096;

int rc = posix_memalign(&buffer, alignment, length);
if (rc != 0) {
    /* rc là mã lỗi */
}
~~~

4096 chỉ là giá trị minh họa thường gặp, không phải quy tắc chung cho mọi direct-I/O path. Ứng dụng thực tế phải lấy alignment đúng theo filesystem/thiết bị và bảo đảm offset, length cũng đáp ứng yêu cầu.

### 4.5. Ví dụ direct read trên Linux

~~~c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    const size_t alignment = 4096; /* minh họa; cần xác minh trên hệ thống */
    const size_t length = 4096;
    void *buffer = NULL;

    int rc = posix_memalign(&buffer, alignment, length);
    if (rc != 0) {
        fprintf(stderr, "posix_memalign failed: %d\n", rc);
        return 1;
    }

    int fd = open("data.bin", O_RDONLY | O_DIRECT);
    if (fd < 0) {
        perror("open");
        free(buffer);
        return 1;
    }

    ssize_t n;
    do {
        n = pread(fd, buffer, length, 0);
    } while (n < 0 && errno == EINTR);

    if (n < 0) {
        perror("pread");
        close(fd);
        free(buffer);
        return 1;
    }

    printf("read %zd bytes\n", n);

    close(fd);
    free(buffer);
    return 0;
}
~~~

Ví dụ đọc một vùng đầu file bằng buffer căn chỉnh 4096 byte. File descriptor, buffer, offset và length vẫn cần đáp ứng alignment mà filesystem yêu cầu. pread có thể trả về ít byte hơn yêu cầu, ví dụ gần EOF; ứng dụng phải kiểm tra số byte trả về. Nếu cần đọc tiếp, lần đọc sau phải tiếp tục đáp ứng alignment của offset, buffer và length.

Một số filesystem có thể từ chối O_DIRECT hoặc hỗ trợ với điều kiện khác. Nếu open trả EINVAL hoặc thao tác direct I/O thất bại, hãy kiểm tra alignment và hỗ trợ filesystem thay vì tự giả định kernel có lỗi.

### 4.6. Direct write

Direct write cũng yêu cầu buffer và offset/length phù hợp. Dữ liệu đi theo direct-I/O path và thường tránh page cache cho file data. Nhưng O_DIRECT tự nó không yêu cầu đồng bộ dữ liệu bền vững xuống media.

Nếu ứng dụng cần cả direct I/O và durability, cần kết hợp với cơ chế đồng bộ phù hợp, ví dụ O_DSYNC/O_SYNC hoặc fdatasync/fsync theo semantics của nền tảng. Direct và synchronous là hai lựa chọn độc lập.

### 4.7. Trộn buffered và direct I/O trên cùng file

Trộn buffered I/O và O_DIRECT trên cùng vùng file có thể gây vấn đề nhất quán hoặc hiệu năng nếu không tuân thủ quy tắc filesystem. Kernel có thể phải flush hoặc invalidate các trang cache liên quan; một số cách truy cập đồng thời có thể không được hỗ trợ hoặc có hành vi phụ thuộc filesystem.

Nguyên tắc thực hành:

- Tránh để nhiều luồng ghi cùng vùng file bằng hai chế độ khác nhau nếu không có đồng bộ rõ.
- Không giả định page cache và direct-I/O path luôn tự phối hợp tối ưu.
- Nếu cần chuyển chế độ, đồng bộ dữ liệu và tuân thủ hướng dẫn filesystem.
- Kiểm tra lỗi và semantics trên filesystem thực tế.
- Ưu tiên một chiến lược I/O nhất quán cho từng vùng dữ liệu.

### 4.8. Khi O_DIRECT phù hợp

Có thể cân nhắc direct I/O khi:

- Ứng dụng có cache riêng và không muốn kernel page cache giữ bản sao thứ hai.
- Workload truy cập dữ liệu lớn, ít tái sử dụng.
- Cần kiểm soát memory footprint và cache pollution.
- Database hoặc storage engine tự quản lý buffer pool.
- Đã đo được lợi ích trên filesystem và thiết bị đích.

Không nên bật O_DIRECT chỉ vì muốn “nhanh hơn”. Nếu file được đọc lặp lại, page cache có thể nhanh hơn đáng kể.

## 5. Synchronous I/O và điều kiện hoàn tất

### 5.1. Blocking read/write không phải durability

Một read thông thường có thể block cho đến khi dữ liệu được cung cấp. Một write thông thường có thể block do buffer, memory pressure hoặc writeback, nhưng khi trả về, dữ liệu vẫn có thể chỉ nằm trong page cache.

Ví dụ:

~~~c
ssize_t n = write(fd, data, length);
~~~

Nếu n bằng length, kernel đã nhận đủ số byte được báo. Điều đó không tự nói dữ liệu đã được ghi bền vững xuống thiết bị.

Cần phân biệt ba mốc:

1. Ứng dụng đã chuyển byte xuống kernel.
2. Filesystem/kernel đã gửi và hoàn tất I/O theo một điều kiện nhất định.
3. Dữ liệu và metadata cần thiết đã được yêu cầu đồng bộ bền vững theo semantics của filesystem và thiết bị.

### 5.2. O_SYNC

O_SYNC yêu cầu mỗi write trên file descriptor hoàn tất theo synchronized I/O file integrity completion. Khái quát, thao tác phải đồng bộ dữ liệu và metadata cần thiết để bảo đảm file có thể được đọc lại đúng với kết quả ghi.

~~~c
int fd = open("ledger.dat",
              O_WRONLY | O_CREAT | O_APPEND | O_SYNC,
              0640);
~~~

Với O_SYNC, write có thể tốn latency cao hơn vì phải chờ đồng bộ. Nó phù hợp khi mỗi lần ghi cần mức bảo đảm mạnh hơn và ứng dụng không muốn gom nhiều write trước một lần sync.

O_SYNC không phải cam kết vượt ngoài những gì filesystem, driver, controller và thiết bị thực sự bảo đảm. Thiết bị phải thực hiện đúng các lệnh flush/FUA hoặc cơ chế tương đương mà stack lưu trữ sử dụng.

### 5.3. O_DSYNC

O_DSYNC yêu cầu synchronized I/O data integrity completion. Nó đồng bộ dữ liệu cùng metadata cần thiết để truy xuất dữ liệu đó, nhưng không nhất thiết đồng bộ mọi metadata không liên quan đến nội dung dữ liệu.

Ví dụ, metadata thay đổi chỉ để cập nhật thời điểm truy cập có thể không cần cùng mức đồng bộ như dữ liệu file. Metadata như kích thước file khi ghi nối dài vẫn cần được đồng bộ nếu cần để đọc lại dữ liệu đúng.

~~~c
int fd = open("records.bin",
              O_WRONLY | O_CREAT | O_APPEND | O_DSYNC,
              0640);
~~~

O_DSYNC có thể giảm một phần công việc so với O_SYNC tùy workload và filesystem, nhưng hiệu quả thực tế cần đo. Không nên tự suy ra nó luôn nhanh hơn.

### 5.4. O_SYNC và O_DSYNC khác nhau thế nào?

| Cờ | Điều kiện đồng bộ khái quát | Trọng tâm |
| --- | --- | --- |
| O_SYNC | Data integrity + file integrity completion | Dữ liệu và metadata file cần đồng bộ theo semantics mạnh hơn |
| O_DSYNC | Data integrity completion | Dữ liệu và metadata cần thiết để đọc lại dữ liệu |
| Không có cờ sync | write thường có thể trả về khi kernel nhận dữ liệu | Writeback có thể diễn ra sau |

Tên và semantics chính xác cần tham chiếu tài liệu POSIX/Linux. Các cờ này ảnh hưởng hành vi write; chúng không thay thế việc thiết kế transaction hoặc bảo đảm tính nhất quán của nhiều file.

### 5.5. fsync

fsync yêu cầu đồng bộ dữ liệu đã sửa đổi của file cùng metadata file cần thiết. Lời gọi thường chờ cho đến khi filesystem báo hoàn tất theo semantics của hệ thống.

~~~c
if (fsync(fd) != 0) {
    perror("fsync");
}
~~~

Ứng dụng thường dùng fsync sau khi ghi một nhóm record hoặc sau khi cập nhật file cần bảo đảm. Gọi fsync sau mỗi record có thể tăng latency và giảm throughput; gom nhiều record rồi sync theo batch tạo một cửa sổ dữ liệu có thể mất nếu crash trước lần sync tiếp theo.

### 5.6. fdatasync

fdatasync yêu cầu đồng bộ dữ liệu file và metadata cần thiết để truy xuất dữ liệu. Nó có thể tránh đồng bộ một số metadata không ảnh hưởng việc đọc lại nội dung, ví dụ một số cập nhật timestamp.

~~~c
if (fdatasync(fd) != 0) {
    perror("fdatasync");
}
~~~

Nếu việc ghi làm thay đổi file size, metadata kích thước cần được đồng bộ để dữ liệu mới có thể được truy xuất đúng. fdatasync thường phù hợp khi mục tiêu là bảo toàn nội dung file và không cần đồng bộ mọi metadata như fsync.

### 5.7. fflush không phải fsync

Với C stdio, fprintf/fwrite có thể chỉ cập nhật buffer user-space của thư viện. fflush đẩy dữ liệu còn trong buffer thư viện xuống file descriptor, thường thông qua write. Nó không tự yêu cầu filesystem đồng bộ dữ liệu xuống thiết bị.

~~~c
if (fflush(fp) != 0) {
    perror("fflush");
}

if (fsync(fileno(fp)) != 0) {
    perror("fsync");
}
~~~

Nếu cần đồng bộ dữ liệu đã ghi qua stdio, trước hết phải kiểm tra fflush thành công, sau đó mới gọi fsync hoặc fdatasync trên file descriptor tương ứng. Nếu bỏ qua fflush, dữ liệu có thể vẫn nằm trong buffer user space và fsync không nhìn thấy các byte đó.

### 5.8. close không thay thế fsync

close/fclose giải phóng file descriptor/stream và có thể làm thư viện flush buffer của nó. Tuy nhiên, đóng file không mặc định tương đương fsync. Dữ liệu dirty trong page cache có thể vẫn được ghi xuống sau đó.

Một số lỗi ghi bị trì hoãn có thể chỉ được báo ở fsync hoặc close. Ứng dụng cần kiểm tra giá trị trả về của write, fflush, fsync/fdatasync và close theo yêu cầu.

### 5.9. sync_file_range không phải durability thay thế

Linux có sync_file_range để điều khiển writeback của một vùng file trong một số tình huống. API này có thể hữu ích cho streaming write hoặc quản lý dirty pages, nhưng không cung cấp cùng bảo đảm durability như fsync. Không dùng nó thay fsync khi yêu cầu là dữ liệu phải bền vững sau crash.

## 6. Các tổ hợp I/O thường gặp

### 6.1. Buffered + asynchronous

Ứng dụng dùng API async nhưng dữ liệu file vẫn đi qua page cache. Điều này có thể tăng concurrency mà vẫn tận dụng cache. Completion của thao tác async phải được hiểu theo API cụ thể; nó không tự có nghĩa dữ liệu đã được sync xuống media.

### 6.2. Buffered + synchronous durability

Ứng dụng ghi qua page cache rồi gọi fdatasync/fsync theo transaction hoặc batch. Đây là mô hình phổ biến cho log/database khi muốn tận dụng buffering nhưng vẫn kiểm soát điểm commit.

~~~text
Application writes
       │
       ▼
Page cache (dirty)
       │
       │ fdatasync/fsync
       ▼
Filesystem / block layer
       │
       ▼
Storage completion
       │
       ▼
Application confirms commit
~~~

### 6.3. Direct + synchronous

Ứng dụng dùng O_DIRECT để hạn chế page cache, rồi kết hợp O_DSYNC/O_SYNC hoặc lời gọi đồng bộ phù hợp. Mô hình này có thể hữu ích cho storage engine tự quản lý buffer pool hoặc workload cần kiểm soát cache.

Tuy nhiên, direct I/O vẫn cần xử lý alignment, partial I/O, concurrency, metadata và durability. Không được bỏ qua fsync chỉ vì dùng O_DIRECT.

### 6.4. Direct + asynchronous

Một ứng dụng có thể gửi direct I/O bất đồng bộ bằng API hỗ trợ phù hợp. Điều này cho phép nhiều request outstanding và tránh block một luồng cho từng thao tác. Nhưng ứng dụng phải quản lý buffer lifetime, alignment, completion, cancellation và ordering.

### 6.5. Ma trận lựa chọn

| Buffered/direct | Sync/async | Đặc điểm | Ví dụ workload |
| --- | --- | --- | --- |
| Buffered | Blocking sync syscall, không có durability flag | Thường dùng page cache; write có thể trả về trước writeback | File thông thường, xử lý tuần tự |
| Buffered | Async | Tận dụng page cache với nhiều request đang chờ | Server I/O concurrency |
| Buffered | Sync durability | Page cache + fsync/fdatasync hoặc O_SYNC/O_DSYNC | Log/transaction cần commit |
| Direct | Blocking | Hạn chế page cache; caller chờ thao tác | Storage engine quản lý cache |
| Direct | Async | Direct path với completion bất đồng bộ | Database hoặc I/O engine chuyên dụng |
| Direct | Sync durability | Direct path kết hợp yêu cầu đồng bộ | Workload có yêu cầu cache và durability riêng |

Tổ hợp cụ thể có thể bị giới hạn bởi filesystem, kernel, API và thiết bị. Hãy kiểm tra hỗ trợ thay vì suy ra chỉ từ tên cờ.

## 7. Durability qua các tầng lưu trữ

### 7.1. Các tầng dữ liệu có thể đang chờ

~~~text
C stdio buffer (user space)
       │ fflush
       ▼
Kernel page cache (dirty)
       │ writeback / fsync
       ▼
Filesystem / journal
       │ block I/O + flush/FUA
       ▼
Controller/device cache
       │
       ▼
Non-volatile media
~~~

Mỗi tầng có thể xác nhận hoàn tất ở một thời điểm khác nhau. Ứng dụng phải chọn API và giao thức sao cho yêu cầu durability của mình được truyền qua toàn bộ stack.

### 7.2. Filesystem journal

Filesystem journaling giúp bảo vệ cấu trúc filesystem và phục hồi metadata sau crash theo chế độ journal cụ thể. Không nên suy ra rằng mọi nội dung file được ghi gần đây đều chắc chắn bền vững chỉ vì filesystem có journal.

Các chế độ journaling và ordering khác nhau có semantics khác nhau. Ứng dụng vẫn cần fsync/fdatasync khi yêu cầu bảo toàn dữ liệu theo transaction.

### 7.3. Atomicity và durability khác nhau

- **Atomicity:** thao tác xuất hiện như một đơn vị không bị quan sát ở trạng thái nửa chừng theo phạm vi bảo đảm.
- **Durability:** sau khi commit được xác nhận, dữ liệu tồn tại qua sự cố theo mức bảo đảm đã chọn.
- **Consistency:** trạng thái dữ liệu tuân theo invariant của ứng dụng.
- **Ordering:** các thao tác được quan sát theo thứ tự mà ứng dụng yêu cầu.

fsync giúp đồng bộ file data/metadata nhưng không tự biến nhiều write thành một transaction nguyên tử. Ứng dụng cần transaction log, journal riêng, rename protocol hoặc cơ chế filesystem phù hợp để đạt atomicity.

### 7.4. Ghi file tạm rồi rename

Một mẫu cập nhật file cấu hình an toàn hơn là:

1. Tạo file tạm trong cùng filesystem/thư mục.
2. Ghi đầy đủ nội dung.
3. fsync file tạm.
4. rename file tạm thành tên đích.
5. fsync thư mục chứa entry nếu cần bảo đảm rename/create tồn tại sau crash.

~~~text
write temp file
      │
      ▼
fsync(temp file)
      │
      ▼
rename(temp, target)
      │
      ▼
fsync(parent directory)
      │
      ▼
commit update
~~~

Đây là mẫu khái quát trên POSIX/Linux; cần xử lý quyền, file hiện có, lỗi từng bước và semantics filesystem. fsync file không nhất thiết làm cho directory entry mới hoặc rename đã bền vững; đồng bộ thư mục có thể cần thiết.

### 7.5. Cache ghi của thiết bị

Thiết bị có thể báo hoàn tất khi dữ liệu còn trong cache ghi. Filesystem/block layer dùng flush hoặc Force Unit Access (FUA) theo khả năng giao thức để yêu cầu dữ liệu đến vùng không mất khi mất điện hoặc được bảo vệ bằng power-loss protection.

Nếu firmware hoặc thiết bị không tuân thủ semantics đã báo, phần mềm không thể tạo durability tuyệt đối chỉ bằng cách gọi fsync. Hệ thống quan trọng cần kiểm tra thiết bị, controller, pin/PLP và cấu hình cache.

## 8. Xử lý lỗi và partial I/O

### 8.1. read/write có thể trả ít byte hơn yêu cầu

Một lần read hoặc write có thể trả về số byte nhỏ hơn length. Điều này không nhất thiết là lỗi. Ví dụ EOF, signal, socket/file đặc thù hoặc giới hạn request có thể làm thao tác hoàn tất một phần.

Ứng dụng cần kiểm tra số byte trả về và tiếp tục phần còn lại nếu giao thức cho phép.

### 8.2. EINTR

Nếu syscall bị gián đoạn bởi signal trước khi hoàn tất, nó có thể trả -1 và errno là EINTR. Mẫu xử lý thường là thử lại nếu thao tác chưa có side effect được báo. Nếu syscall đã chuyển một phần dữ liệu, nó thường trả số byte đã xử lý thay vì EINTR; ứng dụng cần tiến offset theo số byte đó.

### 8.3. ENOSPC và EDQUOT

Buffered write có thể trả thành công lúc đầu rồi lỗi ENOSPC hoặc EDQUOT xuất hiện ở lần writeback/fsync/close sau đó. Vì vậy, ứng dụng cần kiểm tra cả lỗi đồng bộ và đóng file, đặc biệt khi dữ liệu quan trọng.

### 8.4. EIO và lỗi thiết bị

Lỗi I/O có thể xuất hiện khi thiết bị, controller, filesystem hoặc đường truyền báo lỗi. Với buffered I/O, lỗi có thể bị trì hoãn đến khi kernel thực sự ghi dirty pages. Không bỏ qua lỗi fsync chỉ vì các write trước đó đều thành công.

### 8.5. Retry và idempotency

Nếu fsync trả lỗi hoặc kết nối storage có sự cố, ứng dụng có thể không biết chính xác dữ liệu đã được ghi tới mức nào. Retry một thao tác không idempotent có thể tạo bản ghi trùng hoặc trạng thái sai.

Thiết kế transaction nên dùng sequence number, transaction ID, checksum hoặc write protocol có thể phục hồi để phân biệt thao tác đã commit với thao tác cần retry.

## 9. Chọn buffer và chiến lược đồng bộ

### 9.1. Sync mỗi write

Ưu điểm:

- Cửa sổ dữ liệu chưa sync nhỏ.
- Logic ứng dụng đơn giản.
- Mỗi lần write có completion theo semantics sync.

Nhược điểm:

- Latency mỗi record có thể cao.
- Throughput giảm do chờ storage nhiều lần.
- Có thể tạo nhiều flush/FUA hoặc transaction commit nhỏ.

### 9.2. Batch nhiều write rồi fdatasync

Ứng dụng ghi nhiều record vào page cache rồi gọi fdatasync sau mỗi batch.

Ưu điểm:

- Gom được nhiều record vào ít lần sync.
- Có thể tăng throughput.
- Xác định được điểm commit theo batch.

Đánh đổi:

- Nếu crash trước sync, các record trong batch có thể mất.
- Batch lớn tăng RAM và latency trước commit.
- Cần ghi nhận chính xác batch nào đã được xác nhận.

### 9.3. Chọn chu kỳ sync theo RPO

Recovery Point Objective (RPO) là mức dữ liệu tối đa có thể chấp nhận mất trong sự cố. Nếu ứng dụng chấp nhận mất tối đa 100 ms log, có thể sync theo chu kỳ ngắn hơn hoặc bằng ngưỡng phù hợp, nhưng cần tính thời gian flush thực tế và burst.

RPO không chỉ là timer. Nếu một transaction quan trọng cần xác nhận ngay, phải sync theo transaction đó thay vì chờ batch timer.

### 9.4. Buffer size và sync interval

Khi chọn buffer, xem xét:

- Kích thước record và batch.
- Throughput thiết bị.
- Latency p95/p99.
- RAM tối đa được phép dùng.
- Số luồng ghi đồng thời.
- Tần suất sync và lượng dữ liệu có thể mất.
- Khả năng phục hồi khi writeback lỗi.

Buffer lớn hơn không luôn tốt hơn. Batch lớn có thể tăng throughput nhưng tăng latency và lượng dữ liệu chưa commit.

## 10. Quan sát buffered/direct/synchronous I/O

### 10.1. strace: xem syscall và cờ mở file

~~~sh
strace -ttT -e trace=openat,read,write,pread64,pwrite64,fsync,fdatasync,close ./program
~~~

strace giúp xem ứng dụng gọi API nào, kích thước request, giá trị trả về và thời gian syscall. Nó có overhead, vì vậy không dùng thời gian đo từ strace làm kết quả benchmark cuối cùng.

### 10.2. /proc/PID/io

~~~sh
cat /proc/1234/io
~~~

Các trường thường gặp trên Linux:

- rchar/wchar: byte tiến trình đọc/ghi qua syscall theo kế toán kernel.
- read_bytes/write_bytes: byte được tính là đọc/ghi ở tầng storage theo định nghĩa kernel.
- cancelled_write_bytes: một số write đã bị hủy trước khi hoàn tất theo cách kernel thống kê.

rchar có thể tăng khi đọc cache hit nhưng read_bytes không tăng tương ứng. Vì vậy, hai nhóm số liệu trả lời câu hỏi khác nhau.

### 10.3. iostat

~~~sh
iostat -xz 1
~~~

Quan sát:

- r/s và w/s: request đọc/ghi mỗi giây.
- rkB/s và wkB/s: throughput.
- await: thời gian chờ trung bình theo cách công cụ tính.
- aqu-sz: độ dài queue trung bình.
- %util: tỷ lệ thời gian thiết bị bận theo cách công cụ báo.

Với NVMe hoặc thiết bị xử lý song song, %util không phải lúc nào cũng mô tả đầy đủ mức bão hòa. Kết hợp throughput, latency, queue depth và đặc tính thiết bị.

### 10.4. vmstat và memory pressure

~~~sh
vmstat 1
cat /proc/meminfo
~~~

Buffered I/O có thể làm page cache và dirty pages tăng. Theo dõi Dirty, Writeback, MemAvailable, swap-in/out để nhận biết áp lực bộ nhớ hoặc writeback.

### 10.5. fio

fio có thể tạo workload đọc/ghi với block size, queue depth, job count, direct flag và fsync policy khác nhau.

~~~sh
fio --name=buffered-read --filename=/mnt/test/data.bin \
    --rw=read --bs=128k --iodepth=1 --direct=0 \
    --runtime=30 --time_based --group_reporting

fio --name=direct-read --filename=/mnt/test/data.bin \
    --rw=read --bs=128k --iodepth=16 --direct=1 \
    --runtime=30 --time_based --group_reporting
~~~

Hai lệnh là ví dụ cấu hình, không phải benchmark kết luận. Cần tạo file test phù hợp, xác định trạng thái cache, dung lượng dataset, filesystem, thiết bị, quyền và tránh chạy trên dữ liệu production. direct=1 yêu cầu direct I/O; fio có thể cần alignment phù hợp với block size và thiết bị.

### 10.6. Benchmark cần kiểm soát điều kiện

Khi so sánh:

- Dùng cùng thiết bị, filesystem, file size và workload.
- Tách warm-cache khỏi cold-cache.
- Chạy warm-up và nhiều lần lặp.
- Đo throughput, IOPS, p50/p95/p99 latency và CPU.
- Ghi rõ block size, queue depth, concurrency và direct flag.
- Giữ cùng yêu cầu durability; nếu một phép thử fsync mỗi write còn phép kia không sync thì kết quả không thể so sánh công bằng.
- Không xóa cache toàn host production để tạo cold-cache.
- Dùng dữ liệu lớn hơn RAM hoặc môi trường thử nghiệm nếu cần đo storage thực.

## 11. Ví dụ C: buffered write và đồng bộ theo batch

### 11.1. Hàm write đầy đủ

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const void *data, size_t length) {
    const unsigned char *p = data;
    size_t remaining = length;

    while (remaining > 0) {
        ssize_t n = write(fd, p, remaining);

        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }

        if (n == 0)
            return -1;

        p += (size_t)n;
        remaining -= (size_t)n;
    }

    return 0;
}
~~~

Hàm xử lý partial write và EINTR. Nó chỉ bảo đảm byte được chuyển qua syscall write theo kết quả API; durability cần bước đồng bộ riêng.
Ví dụ giả định file descriptor ở chế độ blocking. Với descriptor non-blocking, cần xử lý EAGAIN/EWOULDBLOCK và chờ sự kiện có thể ghi trước khi tiếp tục.

### 11.2. Ghi batch rồi fdatasync

~~~c
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>
#include <unistd.h>

int append_batch(const char *path,
                 const void *batch,
                 size_t length) {
    int fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0640);
    if (fd < 0)
        return -1;

    if (write_all(fd, batch, length) != 0) {
        close(fd);
        return -1;
    }

    if (fdatasync(fd) != 0) {
        perror("fdatasync");
        close(fd);
        return -1;
    }

    if (close(fd) != 0) {
        perror("close");
        return -1;
    }

    return 0;
}
~~~

Ví dụ minh họa ghi một batch qua buffered I/O rồi đồng bộ dữ liệu. Trong chương trình thực tế, cần quyết định cách xử lý khi write, fdatasync hoặc close lỗi; lỗi close có thể báo vấn đề ghi bị trì hoãn. Nếu file vừa được tạo và ứng dụng cần bảo đảm tên file tồn tại sau crash, cần xem xét fsync thư mục chứa file.

### 11.3. Ghi mỗi record với O_DSYNC

~~~c
int fd = open("audit.log",
              O_WRONLY | O_CREAT | O_APPEND | O_DSYNC,
              0640);
~~~

Mỗi write yêu cầu data-integrity completion theo semantics O_DSYNC. Cách này đơn giản cho record cần đồng bộ ngay, nhưng có thể làm throughput giảm so với ghi batch rồi fdatasync.

## 12. Ví dụ C: O_SYNC và stdio

### 12.1. O_SYNC

~~~c
int fd = open("critical.dat",
              O_WRONLY | O_CREAT | O_TRUNC | O_SYNC,
              0600);

if (fd < 0) {
    perror("open");
    return 1;
}

if (write_all(fd, record, record_length) != 0) {
    perror("write");
    close(fd);
    return 1;
}

if (close(fd) != 0) {
    perror("close");
    return 1;
}
~~~

O_SYNC yêu cầu đồng bộ mỗi write theo file-integrity completion. close vẫn cần kiểm tra lỗi; việc đóng file không phải cơ chế thay thế O_SYNC hoặc fsync.
Nếu thao tác tạo một file mới và ứng dụng cần bảo đảm cả tên file/entry trong thư mục tồn tại sau crash, cần đồng bộ thư mục cha theo quy trình phù hợp; đồng bộ nội dung file không tự bảo đảm directory entry.

### 12.2. stdio cần fflush trước fsync

~~~c
FILE *fp = fopen("report.txt", "w");
if (fp == NULL) {
    perror("fopen");
    return 1;
}

if (fprintf(fp, "completed\n") < 0) {
    perror("fprintf");
    fclose(fp);
    return 1;
}

if (fflush(fp) != 0) {
    perror("fflush");
    fclose(fp);
    return 1;
}

if (fsync(fileno(fp)) != 0) {
    perror("fsync");
    fclose(fp);
    return 1;
}

if (fclose(fp) != 0) {
    perror("fclose");
    return 1;
}
~~~

Thứ tự quan trọng: fprintf có thể ghi vào user-space stdio buffer; fflush chuyển dữ liệu xuống file descriptor; fsync yêu cầu đồng bộ file; fclose giải phóng stream và vẫn cần kiểm tra lỗi.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi/hiểu lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ write trả về nghĩa dữ liệu đã bền vững | Mất dữ liệu khi crash | Dùng fsync/fdatasync hoặc O_SYNC/O_DSYNC theo yêu cầu |
| Nghĩ O_DIRECT đồng nghĩa O_SYNC | Direct write có thể chưa durable | Kết hợp cơ chế sync riêng nếu cần |
| Nghĩ blocking write là durable | Nhầm completion với persistence | Phân biệt syscall return và storage sync |
| Dùng buffer không đúng alignment với O_DIRECT | EINVAL hoặc fallback/không hỗ trợ | Lấy alignment theo filesystem và thiết bị |
| Dùng length/offset không aligned | Direct I/O thất bại | Căn chỉnh buffer, offset và length |
| Trộn buffered và direct trên cùng vùng file | Cache inconsistency hoặc hiệu năng xấu | Đồng bộ và dùng chiến lược nhất quán |
| Gọi fsync nhưng quên fflush | Dữ liệu vẫn ở stdio buffer | fflush trước fsync |
| Coi close là fsync | Dữ liệu chưa chắc durable | Gọi fsync/fdatasync rõ ràng |
| Bỏ qua lỗi fsync | Mất khả năng phát hiện lỗi writeback | Kiểm tra errno và phục hồi |
| Gọi fsync mỗi record không cần thiết | Throughput giảm mạnh | Batch theo yêu cầu RPO/transaction |
| So sánh direct và buffered với cache state khác nhau | Benchmark sai lệch | Kiểm soát warm/cold cache |
| Bỏ qua partial write | Thiếu dữ liệu | Lặp đến khi đủ hoặc xử lý lỗi |
| Dùng sync_file_range thay fsync | Tưởng dữ liệu durable khi chưa được bảo đảm | Dùng fsync/fdatasync cho durability |
| Nghĩ filesystem journal bảo đảm mọi file data | Có thể mất nội dung mới ghi | Hiểu journaling mode và sync file |

## 14. Quy trình chọn cơ chế I/O

1. **Xác định access pattern:** tuần tự, ngẫu nhiên, đọc lặp lại hay ghi một lần.
2. **Đo working set:** dữ liệu có thể nằm trong page cache hay ứng dụng tự quản lý cache?
3. **Xác định mục tiêu:** throughput, IOPS, tail latency, memory footprint hay durability.
4. **Bắt đầu với buffered I/O:** đây thường là lựa chọn đơn giản và tận dụng tốt kernel cache.
5. **Đo copy và cache pressure:** xem syscall count, CPU, page cache, dirty pages và storage I/O.
6. **Cân nhắc O_DIRECT:** chỉ khi có lý do rõ ràng và đã kiểm tra alignment/filesystem.
7. **Xác định commit boundary:** mỗi write, mỗi transaction hay mỗi batch.
8. **Chọn O_SYNC/O_DSYNC hoặc fsync/fdatasync:** dựa trên metadata cần bảo toàn và RPO.
9. **Xử lý lỗi đầy đủ:** partial I/O, EINTR, ENOSPC, EIO, fsync và close.
10. **Kiểm thử crash recovery:** dừng tiến trình hoặc thử nghiệm sự cố trong môi trường an toàn để xác minh invariant.
11. **Benchmark công bằng:** cùng cache state, block size, queue depth và durability semantics.
12. **Ghi lại giới hạn:** filesystem, kernel, thiết bị và cấu hình cache có thể thay đổi kết quả.

## 15. Bài tập tự kiểm tra

### Bài 1: Buffered write

Một ứng dụng gọi write thành công nhưng máy mất điện ngay sau đó. Vì sao dữ liệu vừa ghi có thể mất?

**Gợi ý:** write thông thường có thể chỉ đưa dữ liệu vào page cache; writeback chưa hoàn tất và dữ liệu chưa được đồng bộ bền vững.

### Bài 2: Buffered hay direct?

Một server đọc cùng một file cấu hình hàng nghìn lần. Cơ chế nào thường tận dụng cache tốt hơn?

**Gợi ý:** Buffered I/O thường có lợi vì page cache giữ dữ liệu và phục vụ các lần đọc lặp lại.

### Bài 3: O_DIRECT

Một ứng dụng mở file bằng O_DIRECT nhưng truyền buffer không aligned. Điều gì có thể xảy ra?

**Gợi ý:** Thao tác có thể thất bại với EINVAL hoặc không được hỗ trợ. Alignment phụ thuộc filesystem/thiết bị và có thể áp dụng cho buffer, offset, length.

### Bài 4: Direct không phải durable

Một write dùng O_DIRECT trả về thành công. Có thể kết luận dữ liệu chắc chắn tồn tại sau mất điện không?

**Gợi ý:** Không. O_DIRECT chủ yếu kiểm soát page cache; cần cơ chế đồng bộ durability riêng như O_DSYNC/O_SYNC hoặc fdatasync/fsync theo semantics.

### Bài 5: O_SYNC và O_DSYNC

Ứng dụng cần bảo đảm dữ liệu và metadata cần để đọc lại nội dung, nhưng không cần đồng bộ mọi metadata khác. Cờ nào phù hợp để cân nhắc?

**Gợi ý:** O_DSYNC yêu cầu data-integrity completion; cần đối chiếu semantics và filesystem cụ thể.

### Bài 6: fflush

Một chương trình dùng fprintf rồi gọi fsync(fileno(fp)) mà không gọi fflush. Vì sao có thể chưa đồng bộ đủ dữ liệu?

**Gợi ý:** Một phần nội dung có thể còn nằm trong buffer user-space của stdio, chưa được chuyển xuống file descriptor.

### Bài 7: fdatasync và file size

Ứng dụng append làm file tăng kích thước rồi gọi fdatasync. Vì sao metadata kích thước vẫn cần được đồng bộ?

**Gợi ý:** Metadata cần thiết để truy xuất dữ liệu mới, bao gồm file size, phải được bảo toàn.

### Bài 8: Batch durability

Ứng dụng sync mỗi 100 record. Nếu crash sau record 150 nhưng trước lần sync tiếp theo, phần nào có thể mất?

**Gợi ý:** Batch thứ hai có thể chưa được đồng bộ; chính sách phải xác định rõ cửa sổ dữ liệu có thể mất và cách phục hồi.

### Bài 9: Trộn direct/buffered

Một tiến trình ghi vùng file bằng O_DIRECT trong khi tiến trình khác đọc cùng vùng qua buffered I/O. Vì sao cần thận trọng?

**Gợi ý:** Page cache và direct path có thể cần flush/invalidate phối hợp; semantics và hỗ trợ phụ thuộc filesystem. Cần đồng bộ và tránh truy cập chồng lấn không được kiểm soát.

### Bài 10: Benchmark

Một benchmark buffered read chạy nhanh hơn direct read. Có thể kết luận buffered luôn nhanh hơn không?

**Gợi ý:** Không. File có thể đã warm trong page cache; cần kiểm soát cache state, dataset, block size, queue depth, concurrency và yêu cầu sync.

## 16. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Buffered I/O** | Đọc/ghi file qua page cache của kernel |
| **Direct I/O** | Đường I/O hạn chế/bỏ qua page cache cho file data theo hỗ trợ nền tảng |
| **O_DIRECT** | Cờ Linux yêu cầu direct I/O |
| **Synchronous I/O** | Thao tác hoàn tất theo điều kiện đồng bộ trước khi trả kết quả |
| **Asynchronous I/O** | Ứng dụng nhận completion sau khi đã gửi yêu cầu và có thể làm việc khác |
| **Durability** | Dữ liệu đã commit tồn tại qua sự cố theo bảo đảm stack lưu trữ |
| **Page cache** | Cache nội dung file trong RAM do kernel quản lý |
| **Dirty page** | Trang đã thay đổi nhưng chưa được ghi lại đầy đủ xuống storage |
| **Writeback** | Quá trình ghi dirty pages xuống thiết bị |
| **O_SYNC** | Cờ yêu cầu synchronized I/O file integrity completion |
| **O_DSYNC** | Cờ yêu cầu synchronized I/O data integrity completion |
| **fsync** | Yêu cầu đồng bộ dữ liệu và metadata file theo semantics filesystem |
| **fdatasync** | Yêu cầu đồng bộ dữ liệu và metadata cần để truy xuất dữ liệu |
| **fflush** | Đẩy dữ liệu từ buffer của C stdio xuống file descriptor |
| **Partial write** | Một lần write chỉ ghi một phần số byte yêu cầu |
| **Alignment** | Ràng buộc căn chỉnh địa chỉ buffer, offset hoặc length |
| **DMA** | Cơ chế thiết bị chuyển dữ liệu giữa thiết bị và RAM |
| **FUA** | Force Unit Access, thuộc tính/lệnh yêu cầu ghi qua cache theo giao thức |
| **RPO** | Mức dữ liệu tối đa có thể chấp nhận mất sau sự cố |
| **Warm cache** | Dữ liệu đã có sẵn trong page cache |
| **Cold cache** | Dữ liệu chưa được cache và cần đọc từ tầng lưu trữ |
| **I/O completion** | Sự kiện thao tác I/O hoàn tất theo API |
| **Commit boundary** | Điểm mà ứng dụng xác nhận một nhóm dữ liệu/transaction đã commit |

Buffered I/O tận dụng page cache để giảm I/O lặp và gom thao tác; direct I/O hạn chế page cache khi ứng dụng muốn tự quản lý buffer hoặc cache; synchronous durability xác định thời điểm dữ liệu được yêu cầu đồng bộ trước khi ứng dụng xác nhận hoàn tất. **O_DIRECT không thay thế O_SYNC/O_DSYNC hoặc fsync/fdatasync, và write blocking không tự có nghĩa durable.** Hãy chọn cơ chế theo access pattern, memory budget và mức dữ liệu có thể mất; sau đó kiểm tra alignment, xử lý lỗi và benchmark với cùng điều kiện cache cùng yêu cầu durability.
