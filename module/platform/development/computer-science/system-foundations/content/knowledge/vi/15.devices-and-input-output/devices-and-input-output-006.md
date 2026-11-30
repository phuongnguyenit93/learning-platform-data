# Bộ đệm, gộp yêu cầu, cache trang và chi phí sao chép dữ liệu

Một ứng dụng có thể ghi từng dòng log, đọc từng bản ghi hoặc truyền hàng gigabyte dữ liệu qua thiết bị lưu trữ và mạng. Nếu mỗi thao tác nhỏ đều đi qua toàn bộ đường gọi hệ thống, kernel, driver và thiết bị, chi phí điều phối có thể lớn hơn phần công việc hữu ích. Hệ điều hành và thư viện vì vậy sử dụng nhiều kỹ thuật để gom dữ liệu, giữ dữ liệu thường dùng gần nơi tiêu thụ và giảm số lần phải chuyển dữ liệu.

Bốn khái niệm cần phân biệt:

- **Buffering (đệm dữ liệu):** tạm giữ dữ liệu trong một vùng nhớ để điều hòa tốc độ giữa producer và consumer, gom các thao tác nhỏ hoặc xử lý dữ liệu theo lô.
- **Caching (lưu đệm để tái sử dụng):** giữ bản sao dữ liệu đã đọc hoặc đã tính để lần truy cập sau nhanh hơn.
- **Request batching/coalescing (gom/gộp yêu cầu):** kết hợp nhiều thao tác nhỏ thành ít yêu cầu lớn hơn hoặc hợp nhất các yêu cầu liền kề để giảm overhead.
- **Copying (sao chép dữ liệu):** chuyển byte từ vùng nhớ này sang vùng nhớ khác; việc này tiêu tốn băng thông bộ nhớ, chu kỳ CPU và có thể gây áp lực lên cache.

Trong I/O tệp trên Linux, page cache là một thành phần quan trọng: kernel giữ các trang dữ liệu tệp trong RAM, phục vụ lần đọc sau và trì hoãn việc ghi dữ liệu bẩn xuống thiết bị. Ở đường đi khác, DMA cho phép thiết bị chuyển dữ liệu giữa thiết bị và RAM mà không cần CPU tự thực hiện từng lần copy byte. Tuy nhiên, DMA không tự loại bỏ mọi bản sao giữa user space và kernel space. Muốn tối ưu đúng, cần nhìn toàn bộ đường đi dữ liệu, số lần gọi hệ thống, kích thước request, trạng thái cache, chi phí copy và yêu cầu về tính bền vững của dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt buffer, cache, queue, batching và request coalescing.
2. Mô tả các tầng buffer trong ứng dụng, thư viện, kernel và thiết bị.
3. Giải thích page cache của Linux, cache hit/miss, read-ahead, dirty page và writeback.
4. Lần theo đường đi của một thao tác đọc và ghi tệp qua user space, kernel, DMA và thiết bị.
5. Phân biệt số lần gọi hệ thống với số yêu cầu I/O thực sự tới thiết bị.
6. Giải thích cách gộp request liền kề ở tầng block I/O và lợi ích của batching.
7. Phân tích chi phí copy giữa user space và kernel space.
8. Phân biệt DMA, scatter/gather I/O, mmap, sendfile, splice và direct I/O.
9. Giải thích vì sao write/fflush không đồng nghĩa dữ liệu đã bền vững trên storage.
10. Chọn kích thước buffer, batch và chính sách flush phù hợp với workload.
11. Dùng các công cụ Linux để quan sát syscall, page cache, I/O throughput và latency.
12. Nhận diện các lỗi tối ưu như buffer quá lớn, flush quá thường xuyên, cache thrashing và benchmark sai điều kiện.

## 1. Buffer, cache, queue và batch

### 1.1. Buffer là vùng nhớ tạm

**Buffer** là vùng nhớ dùng để chứa dữ liệu trong lúc dữ liệu được tạo, chuyển hoặc tiêu thụ. Buffer giúp hai thành phần có tốc độ khác nhau làm việc hiệu quả hơn.

Ví dụ, ứng dụng ghi log từng dòng. Nếu mỗi dòng chỉ có vài chục byte, gọi write cho từng dòng tạo nhiều syscall nhỏ. Thư viện có thể gom nhiều dòng vào buffer 64 KiB rồi mới ghi xuống kernel. Số lần syscall giảm, trong khi ứng dụng vẫn có thể tạo log từng dòng.

~~~text
Không buffering:
Ứng dụng ─write(30 B)─> Kernel
Ứng dụng ─write(25 B)─> Kernel
Ứng dụng ─write(42 B)─> Kernel
Ứng dụng ─write(18 B)─> Kernel

Có buffering:
Ứng dụng ─┐
Ứng dụng ─┼─> Buffer 64 KiB ─write(115 B hoặc batch lớn hơn)─> Kernel
Ứng dụng ─┘
~~~

Buffer thường có vòng đời ngắn hơn dữ liệu gốc. Sau khi consumer xử lý hoặc dữ liệu được chuyển tiếp, vùng buffer có thể được tái sử dụng.

### 1.2. Cache giữ dữ liệu để dùng lại

**Cache** giữ bản sao của dữ liệu đã có ở nơi khác hoặc kết quả đã tính. Mục tiêu là tránh lấy lại từ nguồn chậm hoặc tính toán lại.

Ví dụ:

- Page cache giữ nội dung file trong RAM.
- CPU cache giữ cache line từ RAM gần lõi CPU.
- Ứng dụng có thể cache kết quả truy vấn hoặc metadata.
- Storage controller có thể có cache ghi/đọc riêng.

Cache thường có chính sách thay thế, ví dụ giữ dữ liệu thường dùng và loại bỏ dữ liệu ít được truy cập khi cần chỗ. Buffer không nhất thiết cần chính sách tái sử dụng như vậy.

### 1.3. Queue giữ công việc đang chờ

**Queue** chứa các đơn vị công việc hoặc dữ liệu chưa được xử lý. Queue có thể được triển khai bằng buffer vòng, linked list hoặc cấu trúc khác.

Ví dụ, ứng dụng gửi nhiều yêu cầu đọc; kernel hoặc driver đưa các yêu cầu vào hàng đợi để thiết bị xử lý. Queue giúp tách thời điểm yêu cầu được tạo với thời điểm thiết bị hoàn tất.

Queue quá lớn có thể che giấu tình trạng consumer xử lý chậm, làm tăng latency và bộ nhớ. Một queue có giới hạn giúp tạo backpressure.

### 1.4. Batching gom nhiều thao tác nhỏ

**Batching** gom nhiều thao tác ứng dụng thành một lô. Ví dụ:

- Ghi 100 bản ghi bằng một batch thay vì 100 lần gọi API.
- Đọc 128 KiB mỗi lần thay vì đọc 1 byte.
- Gửi nhiều message trong một lần ghi hoặc một transaction.
- Cập nhật nhiều hàng trong một transaction cơ sở dữ liệu.

Batching thường giảm số lần syscall, lock, chuyển ngữ cảnh và chi phí giao thức. Đổi lại, ứng dụng có thể phải chờ batch đầy hoặc hết thời gian flush, làm tăng latency và dùng thêm RAM.

### 1.5. Request coalescing và request merging

**Request coalescing** kết hợp nhiều yêu cầu gần nhau về thời gian hoặc vị trí dữ liệu. Trong block I/O, nếu hai yêu cầu đọc/ghi cùng thiết bị truy cập các vùng block liền kề, kernel có thể hợp nhất chúng thành một request lớn hơn nếu điều kiện cho phép.

~~~text
Trước khi merge:
Request A: LBA 100 ───── 107
Request B: LBA 108 ───── 115

Sau khi merge:
Request A+B: LBA 100 ───────────────── 115
~~~

Gộp request có thể giảm số lệnh gửi tới thiết bị và tận dụng hiệu quả hơn băng thông. Không phải mọi request đều có thể gộp: chúng cần tương thích về thiết bị, hướng I/O, vùng dữ liệu, ràng buộc thứ tự và các thuộc tính khác.

### 1.6. Phân biệt các kỹ thuật

| Kỹ thuật | Giữ gì/kết hợp gì? | Mục tiêu chính | Đánh đổi |
| --- | --- | --- | --- |
| Buffering | Byte tạm thời | Điều hòa tốc độ, gom dữ liệu | RAM và thời gian chờ flush |
| Caching | Bản sao dữ liệu để dùng lại | Giảm truy cập nguồn chậm | Dung lượng, tính nhất quán |
| Queueing | Công việc đang chờ | Tách producer/consumer | Queue dài làm tăng latency |
| Batching | Nhiều thao tác ứng dụng | Giảm số lần gọi và overhead cố định | Chờ batch, RAM tăng |
| Coalescing/merging | Nhiều request tương thích | Giảm số request tới tầng dưới | Cần theo dõi thứ tự và ranh giới |
| DMA | Chuyển dữ liệu giữa thiết bị và RAM | Giảm CPU phải copy từng byte | Cần thiết lập descriptor và đồng bộ |

Các kỹ thuật này có thể cùng xuất hiện trong một đường I/O. Một ứng dụng batch nhiều lần ghi; kernel đặt dữ liệu vào page cache; block layer gộp request; DMA chuyển dữ liệu tới thiết bị.

## 2. Các tầng buffer trong hệ thống

### 2.1. Buffer ở ứng dụng

Ứng dụng có thể tự quản lý buffer để gom dữ liệu trước khi gọi API. Ví dụ chương trình xử lý file đọc từng block 128 KiB vào một mảng byte rồi xử lý tuần tự.

Buffer ở ứng dụng cho phép:

- Tự chọn kích thước đọc/ghi.
- Tách logic xử lý khỏi kích thước syscall.
- Giữ dữ liệu đủ lớn để vectorize hoặc xử lý theo batch.
- Điều tiết tốc độ giữa các giai đoạn pipeline.

Nhược điểm là ứng dụng phải quản lý vòng đời, giới hạn kích thước, xử lý lỗi và đồng bộ khi nhiều luồng cùng dùng buffer.

### 2.2. Buffer của thư viện I/O

Thư viện C stdio cung cấp FILE và các hàm như fread/fwrite. Thư viện có thể giữ user-space buffer để giảm số lần gọi read/write hệ thống.

Các chế độ thường gặp:

- **Fully buffered:** thư viện gom dữ liệu và flush khi buffer đầy, khi yêu cầu hoặc khi đóng stream.
- **Line buffered:** thường flush khi gặp newline trên một số loại stream, phổ biến với terminal.
- **Unbuffered:** chuyển thao tác nhỏ xuống tầng dưới gần như ngay lập tức.

Có thể cấu hình bằng setvbuf trước khi thực hiện I/O trên stream:

~~~c
#include <stdio.h>

int main(void) {
    FILE *fp = fopen("output.log", "w");
    if (fp == NULL) {
        return 1;
    }

    if (setvbuf(fp, NULL, _IOFBF, 64 * 1024) != 0) {
        fclose(fp);
        return 1;
    }

    for (int i = 0; i < 10000; ++i) {
        fprintf(fp, "record=%d\n", i);
    }

    if (fclose(fp) != 0) {
        return 1;
    }

    return 0;
}
~~~

setvbuf phải được gọi trước các thao tác I/O trên stream. fclose flush buffer của thư viện và đóng file descriptor bên dưới nếu phù hợp, nhưng điều đó không tự bảo đảm dữ liệu đã được ghi bền vững xuống thiết bị.

### 2.3. Buffer và cache trong kernel

Kernel có nhiều vùng nhớ phục vụ I/O:

- Page cache cho nội dung file.
- Buffer/metadata cho filesystem và block layer.
- Socket buffer cho dữ liệu mạng.
- Queue chứa request I/O đang chờ.
- Buffer hoặc descriptor dùng để trao đổi với driver và thiết bị.

Các thành phần này có mục đích và vòng đời khác nhau. Không nên coi mọi bộ nhớ kernel dùng cho I/O đều là page cache.

### 2.4. Buffer trong thiết bị

Thiết bị lưu trữ, network interface và controller có thể có buffer hoặc cache riêng. Ví dụ SSD có DRAM cache hoặc vùng cache nội bộ; NIC có receive/transmit ring và descriptor queue.

Buffer thiết bị giúp điều hòa tốc độ bus và thiết bị, nhưng ứng dụng không nhất thiết nhìn thấy trực tiếp. Tính bền vững của cache thiết bị phụ thuộc khả năng bảo vệ mất điện, lệnh flush/FUA và việc firmware tuân thủ giao thức.

### 2.5. Pipeline giữa các tầng

~~~text
Application producer
       │
       ▼
User-space buffer
       │ batch / flush
       ▼
System call boundary
       │
       ▼
Kernel page cache / socket buffer
       │
       ▼
Block layer / network stack queue
       │ merge / schedule
       ▼
Driver descriptors
       │ DMA
       ▼
Device controller buffer
       │
       ▼
Storage media / network
~~~

Không phải mọi I/O đều đi qua tất cả tầng trong sơ đồ. Direct I/O, mmap, network I/O và các thiết bị khác nhau có đường đi riêng. Sơ đồ thể hiện các vị trí thường gặp của buffering và queueing.

## 3. Page cache trên Linux

### 3.1. Page cache là gì?

**Page cache** là cache trong RAM do kernel quản lý để lưu nội dung file. Khi ứng dụng đọc file bằng buffered I/O, kernel có thể phục vụ dữ liệu từ page cache nếu trang đã có. Nếu chưa có, kernel đọc dữ liệu từ storage vào page cache rồi cung cấp cho ứng dụng.

Page cache giúp:

- Tránh đọc lặp lại cùng dữ liệu từ thiết bị.
- Tận dụng RAM nhàn rỗi làm cache.
- Hỗ trợ file-backed mmap.
- Gom và trì hoãn ghi dữ liệu.
- Hỗ trợ read-ahead khi kernel dự đoán ứng dụng sẽ đọc tiếp vùng liền kề.

Page cache không giống CPU cache. Page cache nằm trong RAM do kernel quản lý; CPU cache nằm trong/gần CPU và lưu cache line từ bộ nhớ.

### 3.2. Đường đọc khi page cache hit

Khi ứng dụng gọi read trên file đã có dữ liệu trong page cache:

1. CPU chuyển vào kernel qua syscall.
2. Kernel kiểm tra file offset và mapping tương ứng.
3. Kernel tìm thấy trang dữ liệu trong page cache.
4. Kernel copy dữ liệu cần đọc từ page cache vào buffer user-space.
5. read trả số byte đã đọc.

~~~text
User buffer
    ▲
    │ copy_to_user
    │
Kernel page cache (hit)
    │
    └── không cần đọc storage trong lần này
~~~

Cache hit tránh I/O vật lý, nhưng buffered read thông thường vẫn có bước copy từ kernel page cache sang user buffer. Đây là lý do cache hit không có nghĩa là zero-copy.

### 3.3. Đường đọc khi page cache miss

Nếu trang chưa có trong page cache:

1. Kernel tạo hoặc tìm page/folio phù hợp.
2. Kernel gửi yêu cầu đọc xuống block layer.
3. Driver thiết lập descriptor và DMA mapping nếu thiết bị hỗ trợ.
4. Thiết bị chuyển dữ liệu vào RAM.
5. Kernel đánh dấu trang dữ liệu sẵn sàng.
6. Kernel copy phần dữ liệu cần thiết vào buffer user-space và trả về ứng dụng.

~~~text
Storage
   │
   │ DMA transfer
   ▼
RAM: page cache
   │
   │ copy_to_user
   ▼
User-space buffer
~~~

DMA giúp thiết bị chuyển dữ liệu vào RAM mà CPU không cần tự đọc từng byte từ thiết bị rồi ghi từng byte vào RAM. Nhưng buffered read vẫn thường cần copy từ page cache sang user-space buffer.

### 3.4. Read-ahead

Nếu ứng dụng đọc file tuần tự, kernel có thể dự đoán rằng vùng tiếp theo sẽ được đọc và đưa dữ liệu vào page cache trước khi ứng dụng yêu cầu. Đây là **read-ahead**.

Read-ahead giúp che giấu latency storage và tăng throughput với truy cập tuần tự. Tuy nhiên, nếu ứng dụng truy cập ngẫu nhiên hoặc chỉ dùng một phần nhỏ dữ liệu được đọc trước, read-ahead có thể đưa dữ liệu không cần thiết vào cache và gây áp lực RAM/I/O.

### 3.5. Cache hit, miss và locality

- **Temporal locality:** dữ liệu vừa dùng có khả năng được dùng lại.
- **Spatial locality:** dữ liệu gần vùng vừa dùng có khả năng được truy cập tiếp.
- **Sequential access:** đọc/ghi theo thứ tự liên tiếp, thuận lợi cho read-ahead và gộp request.
- **Random access:** truy cập rải rác, khó tận dụng read-ahead và có thể tăng số I/O nhỏ.

Thiết kế layout dữ liệu và cách truy cập có thể quan trọng không kém kích thước buffer.

## 4. Ghi dữ liệu và dirty page

### 4.1. Buffered write

Với buffered I/O, một thao tác write thường copy dữ liệu từ user-space vào page cache, đánh dấu các trang liên quan là dirty và trả về khi kernel đã nhận dữ liệu theo quy tắc API.

~~~text
User-space buffer
       │
       │ copy_from_user
       ▼
Kernel page cache
       │ mark dirty
       ▼
Writeback queue
       │
       │ DMA / device I/O
       ▼
Storage device
~~~

Ứng dụng có thể nhận kết quả write thành công trước khi dữ liệu được ghi xuống thiết bị. Kernel ghi dirty pages sau đó theo writeback policy, áp lực bộ nhớ hoặc yêu cầu đồng bộ.

### 4.2. Clean page và dirty page

- **Clean page:** nội dung trong RAM khớp với backing file; thường có thể loại bỏ và đọc lại từ file.
- **Dirty page:** đã được thay đổi nhưng chưa được ghi lại đầy đủ xuống backing storage.
- **Writeback page:** trang đang được ghi xuống storage.

Khi ứng dụng ghi file, kernel có thể giữ dữ liệu trong page cache và gom nhiều thay đổi thành các I/O lớn hơn. Điều này cải thiện hiệu năng, nhưng có nghĩa thời điểm write trả về khác thời điểm dữ liệu bền vững.

### 4.3. Writeback và flush

Kernel có thể bắt đầu writeback khi:

- Dirty pages vượt ngưỡng.
- Bộ nhớ cần reclaim.
- Một khoảng thời gian writeback đến hạn.
- Ứng dụng gọi fsync/fdatasync hoặc thao tác đồng bộ liên quan.
- Filesystem cần ghi metadata hoặc hoàn tất transaction.

Writeback theo nền giúp ứng dụng không phải chờ từng lần ghi vật lý. Nhưng khi cần bảo đảm dữ liệu, ứng dụng phải dùng API đồng bộ phù hợp và hiểu semantics của filesystem/storage.

### 4.4. write, fflush, fsync và fdatasync khác nhau

| API | Tầng tác động | Ý nghĩa |
| --- | --- | --- |
| fwrite | C stdio user space | Ghi vào buffer của thư viện hoặc chuyển xuống file descriptor |
| fflush | C stdio user space | Đẩy dữ liệu còn trong buffer của thư viện xuống tầng file descriptor |
| write | Kernel syscall | Yêu cầu kernel nhận byte; buffered write thường cập nhật page cache |
| fdatasync | Kernel/filesystem | Yêu cầu đồng bộ dữ liệu file và metadata cần thiết để truy xuất dữ liệu |
| fsync | Kernel/filesystem | Yêu cầu đồng bộ dữ liệu cùng metadata file theo semantics hệ thống |
| close/fclose | Thư viện/kernel | Đóng stream/file descriptor; không mặc định tương đương fsync |

Một chuỗi thao tác khi cần độ bền vững có thể là:

~~~c
if (fflush(fp) != 0) {
    /* xử lý lỗi */
}

if (fsync(fileno(fp)) != 0) {
    /* xử lý lỗi đồng bộ storage */
}
~~~

Sau khi dùng stdio, phải fflush trước để đẩy dữ liệu còn nằm trong buffer user-space xuống kernel. fsync sau đó yêu cầu filesystem đồng bộ dữ liệu file và metadata cần thiết. Với yêu cầu bền vững tên file mới tạo hoặc rename, có thể cần đồng bộ cả thư mục chứa entry theo semantics filesystem. Chi tiết phụ thuộc hệ điều hành và filesystem.

### 4.5. Cache thiết bị và độ bền vững

Ngay cả khi filesystem đã gửi lệnh ghi, dữ liệu có thể còn nằm trong cache của controller hoặc thiết bị. Hệ thống dùng lệnh flush, FUA hoặc cơ chế tương đương để yêu cầu thiết bị bảo đảm thứ tự và tính bền vững theo giao thức.

Nếu thiết bị báo hoàn tất khi dữ liệu vẫn ở cache volatile và không có bảo vệ mất điện, sự cố nguồn có thể làm mất dữ liệu. Phần mềm cần dựa vào guarantees của thiết bị, firmware, filesystem và cấu hình lưu trữ; không nên tự suy ra độ bền vững chỉ từ việc write trả về 0.

## 5. Gộp yêu cầu I/O ở các tầng

### 5.1. Gộp ở ứng dụng

Ứng dụng có thể gom nhiều thao tác nhỏ thành một lần gọi:

~~~text
Nhiều thao tác:
write 16 B
write 24 B
write 32 B
write 16 B

Gom:
write 88 B
~~~

Lợi ích là giảm số lần chuyển từ user mode sang kernel mode, giảm syscall overhead và có thể giảm số lần kiểm tra/khóa ở các tầng dưới.

Gom ở ứng dụng cũng cho phép sắp xếp dữ liệu theo layout phù hợp, giảm số vùng rời rạc và tăng khả năng I/O tuần tự.

### 5.2. Gộp bằng vectored I/O

POSIX readv/writev cho phép một syscall làm việc với nhiều buffer (iovec) mà không cần ứng dụng ghép tất cả thành một vùng nhớ liên tục trước.

~~~c
#include <sys/uio.h>
#include <unistd.h>

ssize_t send_parts(int fd) {
    char header[] = "TYPE=DATA\n";
    char payload[] = "hello";
    char suffix[] = "\n";

    struct iovec parts[3] = {
        { .iov_base = header,  .iov_len = sizeof(header) - 1 },
        { .iov_base = payload, .iov_len = sizeof(payload) - 1 },
        { .iov_base = suffix,  .iov_len = sizeof(suffix) - 1 }
    };

    return writev(fd, parts, 3);
}
~~~

Ví dụ minh họa việc gửi nhiều buffer trong một syscall. Trong chương trình thực tế, writev có thể ghi ít byte hơn tổng iov_len; ứng dụng phải xử lý partial write bằng cách cập nhật iovec và tiếp tục. Với non-blocking descriptor, còn cần xử lý EAGAIN/EWOULDBLOCK và chờ khả năng ghi.

Vectored I/O giảm nhu cầu ghép các buffer thành một buffer lớn ở user space, nhưng không mặc định loại bỏ copy từ user space sang kernel hoặc biến thao tác thành zero-copy.

### 5.3. Gộp ở block layer

Khi các yêu cầu block I/O liền kề và tương thích, block layer có thể merge chúng trước khi gửi tới driver. Ví dụ hai yêu cầu đọc các vùng sector liên tiếp có thể trở thành một yêu cầu lớn hơn.

Việc merge phụ thuộc:

- Cùng thiết bị và queue.
- Vùng block có thể ghép liền kề.
- Cùng hướng đọc/ghi và các thuộc tính tương thích.
- Ràng buộc thứ tự, barrier, flush hoặc giới hạn request.
- Chính sách và khả năng của kernel/driver.

Merge có thể giảm số request và overhead per-request, nhưng không nhất thiết giảm tổng số byte phải đọc/ghi.

### 5.4. Reordering khác merging

**Reordering** sắp xếp thứ tự thực hiện các request để tăng hiệu quả thiết bị, ví dụ giảm seek trên HDD hoặc tận dụng queue của SSD. **Merging** kết hợp nhiều request thành một request lớn hơn. Hai kỹ thuật khác nhau và có thể cùng được áp dụng.

Trên thiết bị hiện đại, queueing và command scheduling cũng quan trọng. NVMe hỗ trợ nhiều submission/completion queue; controller có thể xử lý nhiều command đồng thời. Nhiều command outstanding không có nghĩa chúng đã được merge thành một command.

### 5.5. Coalescing không phải lúc nào cũng tốt

Gom request có thể làm tăng thời gian chờ để đủ batch, dùng thêm buffer và làm một request lớn giữ tài nguyên lâu hơn. Với workload latency-sensitive, nhiều request nhỏ được xử lý ngay có thể tốt hơn chờ gom batch lớn.

Cần cân bằng throughput, tail latency, bộ nhớ và mức độ song song của thiết bị.

## 6. Chi phí sao chép dữ liệu

### 6.1. Copy giữa user space và kernel space

Trong buffered file I/O thông thường:

- read: dữ liệu thường được copy từ kernel page cache sang buffer user-space.
- write: dữ liệu thường được copy từ buffer user-space vào kernel page cache.

Copy tiêu tốn băng thông bộ nhớ và chu kỳ CPU. Với lượng dữ liệu lớn, chi phí này có thể đáng kể, đặc biệt nếu dữ liệu phải qua nhiều buffer trung gian.

~~~text
Buffered read:
Storage --DMA--> Kernel page cache --CPU copy--> User buffer

Buffered write:
User buffer --CPU copy--> Kernel page cache --DMA--> Storage
~~~

Sơ đồ khái quát; một số filesystem, thiết bị, đường I/O và tối ưu có thể dùng cơ chế khác.

### 6.2. Copy nhiều lần trong pipeline

Một pipeline kém hiệu quả có thể tạo nhiều bản sao:

~~~text
File
 │
 ▼
Kernel page cache
 │ copy #1
 ▼
Application buffer A
 │ copy #2
 ▼
Serialization buffer B
 │ copy #3
 ▼
Network library buffer C
 │
 ▼
Socket
~~~

Nếu dữ liệu không cần biến đổi, một số bản sao có thể được loại bỏ bằng cách thay đổi API hoặc kiến trúc pipeline. Nếu phải mã hóa, nén, chuyển định dạng hoặc kiểm tra nội dung, vẫn có thể cần đọc/ghi dữ liệu và tạo buffer mới.

### 6.3. CPU copy có thể gây cache pollution

Copy khối dữ liệu lớn khiến CPU đọc và ghi nhiều cache line. Dữ liệu này có thể đẩy dữ liệu hữu ích khác khỏi cache, làm các bước xử lý tiếp theo chậm hơn.

Một số kiến trúc và thư viện có kỹ thuật non-temporal store hoặc streaming copy để giảm tác động cache trong một số trường hợp. Nhưng đây là tối ưu phụ thuộc workload và kiến trúc; không nên dùng nếu dữ liệu vừa copy sẽ được CPU truy cập lại ngay.

### 6.4. Chi phí không chỉ là số byte

Tổng chi phí I/O còn có thể gồm:

- Syscall và kiểm tra quyền.
- Chuyển mode user/kernel.
- Lập lịch và context switch nếu luồng bị block.
- Khóa và đồng bộ buffer/queue.
- Cấp phát và giải phóng bộ nhớ.
- Copy dữ liệu.
- Cache/TLB miss.
- Driver và interrupt/completion processing.
- Queueing và latency thiết bị.

Giảm số lần copy chưa chắc cải thiện end-to-end latency nếu nút thắt chính là storage, network, lock contention hoặc thiết bị đã bão hòa.

## 7. DMA: thiết bị chuyển dữ liệu mà không cần CPU copy từng byte

### 7.1. DMA là gì?

**Direct Memory Access (DMA)** cho phép thiết bị hoặc DMA engine chuyển dữ liệu giữa thiết bị và RAM mà CPU không phải thực hiện từng thao tác load/store cho từng byte dữ liệu.

CPU vẫn tham gia thiết lập thao tác:

1. Driver chuẩn bị buffer hoặc vùng nhớ phù hợp.
2. Driver thiết lập DMA mapping/descriptor.
3. Driver thông báo cho thiết bị bắt đầu transfer.
4. Thiết bị dùng DMA để đọc/ghi dữ liệu.
5. Thiết bị báo hoàn tất qua interrupt hoặc cơ chế polling/completion queue.
6. Driver đồng bộ và thông báo kết quả cho tầng trên.

~~~text
CPU / Driver
     │ chuẩn bị descriptor
     ▼
Device queue / DMA engine
     │
     │ DMA transfer
     ▼
RAM buffer
     │
     ▼
Kernel / Application
~~~

DMA giảm CPU overhead cho việc di chuyển payload, nhưng CPU vẫn quản lý request, descriptor, đồng bộ, mapping và xử lý hoàn tất.

### 7.2. DMA không đồng nghĩa zero-copy

Ví dụ buffered read từ SSD:

1. Thiết bị DMA dữ liệu vào RAM/page cache.
2. Kernel copy dữ liệu từ page cache sang user buffer.

Ở đây DMA đã tránh CPU copy từ thiết bị sang RAM, nhưng vẫn còn một lần copy giữa kernel và user space.

Tương tự buffered write, ứng dụng copy dữ liệu vào page cache rồi thiết bị có thể DMA dữ liệu từ RAM xuống storage. DMA và zero-copy giải quyết các đoạn khác nhau của đường dữ liệu.

### 7.3. DMA mapping và cache coherency

Driver phải tuân thủ API DMA của kernel. Trên hệ thống cache-coherent, phần cứng có thể phối hợp cache và DMA theo cơ chế kiến trúc. Trên hệ thống không coherent hoặc một số vùng nhớ đặc biệt, driver cần thực hiện đồng bộ cache phù hợp.

Không được tự ý đưa địa chỉ virtual của user buffer cho thiết bị làm DMA address. Driver cần mapping đúng qua DMA API, xử lý IOMMU, giới hạn địa chỉ và lifetime buffer.

### 7.4. Scatter/gather DMA

Thiết bị có thể nhận danh sách nhiều vùng nhớ thay vì yêu cầu ứng dụng gom tất cả thành một vùng liên tục. Descriptor scatter/gather mô tả các đoạn dữ liệu riêng.

Điều này giúp tránh một bước copy để tạo buffer liên tục. Tuy nhiên, số descriptor có giới hạn; driver và thiết bị phải hỗ trợ, và dữ liệu vẫn cần được đồng bộ đúng.

## 8. Các API giảm copy và buffer trung gian

### 8.1. mmap: ánh xạ file vào address space

mmap cho phép ánh xạ vùng file vào không gian địa chỉ ảo của tiến trình. Ứng dụng truy cập dữ liệu qua con trỏ thay vì gọi read để copy từng khối vào buffer do ứng dụng cấp.

~~~c
#include <fcntl.h>
#include <stddef.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

int inspect_file(const char *path) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) {
        return -1;
    }

    struct stat st;
    if (fstat(fd, &st) != 0 || st.st_size <= 0) {
        close(fd);
        return -1;
    }

    void *mapping = mmap(NULL, (size_t)st.st_size,
                         PROT_READ, MAP_PRIVATE, fd, 0);
    if (mapping == MAP_FAILED) {
        close(fd);
        return -1;
    }

    /* Truy cập dữ liệu qua mapping */
    volatile unsigned char sample =
        ((const unsigned char *)mapping)[0];
    (void)sample;

    munmap(mapping, (size_t)st.st_size);
    close(fd);
    return 0;
}
~~~

Với file-backed mapping, các trang thường được phục vụ qua page cache. Khi truy cập trang chưa resident, page fault có thể kích hoạt việc nạp dữ liệu. mmap tránh một lần copy tường minh từ page cache sang buffer do read cung cấp, nhưng không có nghĩa không có page fault, không có I/O hoặc không có copy ở mọi đường xử lý.

mmap phù hợp khi truy cập dữ liệu theo vùng, nhiều lần hoặc cần chia sẻ mapping. Nó cũng có rủi ro như page fault bất ngờ, truy cập file bị truncate, quản lý đồng bộ và khó kiểm soát latency từng lần truy cập.

### 8.2. readv/writev: vectored I/O

readv và writev thao tác trên danh sách buffer trong một syscall. Chúng hữu ích khi dữ liệu đã nằm ở nhiều vùng nhớ và không muốn ghép thành một buffer liên tục.

Ưu điểm:

- Giảm số syscall so với nhiều read/write nhỏ.
- Không cần bước memcpy để ghép nhiều mảnh trước khi gửi.
- Giữ cấu trúc dữ liệu phân đoạn.

Giới hạn:

- Có thể trả partial read/write.
- Vẫn có thể copy giữa user space và kernel.
- Số iovec tối đa bị giới hạn.
- Không tự gộp các block I/O hoặc bảo đảm zero-copy.

### 8.3. sendfile: truyền file sang socket

Trên Linux, sendfile cho phép chuyển dữ liệu từ file descriptor sang socket mà không cần ứng dụng đọc file vào user buffer rồi write lại socket.

~~~c
#include <sys/sendfile.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

int send_file(int socket_fd, const char *path) {
    int file_fd = open(path, O_RDONLY);
    if (file_fd < 0) {
        return -1;
    }

    struct stat st;
    if (fstat(file_fd, &st) != 0) {
        close(file_fd);
        return -1;
    }

    off_t offset = 0;
    while (offset < st.st_size) {
        ssize_t n = sendfile(socket_fd, file_fd, &offset,
                             (size_t)(st.st_size - offset));
        if (n < 0) {
            close(file_fd);
            return -1;
        }
        if (n == 0) {
            break;
        }
    }

    close(file_fd);
    return 0;
}
~~~

Ví dụ minh họa đường đi cơ bản trên Linux; chương trình thực tế cần xử lý EINTR, EAGAIN/EWOULDBLOCK, socket non-blocking, giới hạn mỗi lần truyền, file thay đổi trong lúc gửi và lỗi kết nối. Không được coi một lần sendfile luôn gửi hết toàn bộ file.

sendfile có thể tránh việc copy dữ liệu file qua user-space buffer. Kernel và NIC có thể phối hợp page cache, socket buffer, DMA hoặc các cơ chế khác. Tùy thiết bị, kernel, giao thức và tính năng như TLS, vẫn có thể có copy nội bộ hoặc đường fallback. Vì vậy, “zero-copy” thường là mô tả mục tiêu giảm copy, không phải cam kết tuyệt đối rằng không byte nào được sao chép.

### 8.4. splice: chuyển dữ liệu qua pipe

Linux splice cho phép chuyển dữ liệu giữa file descriptor và pipe hoặc giữa pipe với file/socket theo những điều kiện nhất định. Nó có thể giúp nối các thành phần pipeline mà không cần đưa payload qua user-space buffer.

splice thường cần pipe làm điểm trung gian và có quy tắc riêng về descriptor, blocking, partial transfer và hỗ trợ của file system/device. Không phải mọi cặp descriptor đều hỗ trợ mọi cách splice.

### 8.5. copy_file_range

Linux copy_file_range có thể yêu cầu kernel sao chép dữ liệu giữa hai file descriptor. Filesystem có thể tối ưu bằng cách clone/reflink hoặc thực hiện copy hiệu quả hơn tùy trường hợp. API có thể fallback sang copy thông thường và có giới hạn theo filesystem/kernel.

Không nên giả định copy_file_range luôn là thao tác metadata-only hoặc luôn zero-copy. Hãy kiểm tra semantics và kết quả trên filesystem đích.

### 8.6. O_DIRECT: direct I/O

O_DIRECT yêu cầu đường I/O hạn chế hoặc bỏ qua page cache của kernel cho dữ liệu file theo hỗ trợ của filesystem và kernel. Nó có thể phù hợp với ứng dụng tự quản lý cache/buffer, database hoặc workload có yêu cầu đặc biệt.

Đổi lại:

- Buffer, offset và length thường phải đáp ứng yêu cầu alignment của filesystem/device.
- Truy cập buffered và direct trên cùng vùng file có thể gây phức tạp về nhất quán và hiệu năng.
- Direct I/O không bảo đảm luôn nhanh hơn buffered I/O.
- Nó không tự bảo đảm dữ liệu bền vững; vẫn cần đồng bộ theo yêu cầu.
- Một số filesystem hoặc trường hợp có thể dùng fallback hay giới hạn riêng.

O_DIRECT không đồng nghĩa DMA-only hoặc zero-copy. CPU vẫn có thể tham gia chuẩn bị, copy, mapping, xử lý metadata và completion tùy đường I/O.

### 8.7. So sánh các API

| API/cơ chế | Giảm loại chi phí nào? | Còn điều gì cần chú ý? |
| --- | --- | --- |
| fread/fwrite buffer lớn | Giảm syscall nhỏ | Buffer flush và durability |
| readv/writev | Giảm số syscall và copy ghép buffer ở ứng dụng | Partial I/O; vẫn có thể copy user/kernel |
| mmap | Tránh read-copy tường minh vào buffer ứng dụng | Page fault, mapping lifetime, latency |
| sendfile | Tránh vòng file → user buffer → socket | Hỗ trợ nền tảng, TLS/fallback, partial transfer |
| splice | Nối pipeline qua pipe, giảm user-space copy | Chỉ hỗ trợ một số loại descriptor/đường đi |
| copy_file_range | Kernel/filesystem tối ưu copy file | Có thể fallback, phụ thuộc filesystem |
| O_DIRECT | Giảm tác động page cache cho file data | Alignment, đồng bộ, không mặc định nhanh hơn |
| DMA | Giảm CPU copy từng byte giữa thiết bị và RAM | Driver, mapping, cache coherency và completion |

## 9. Kích thước buffer và batch

### 9.1. Buffer nhỏ

Buffer nhỏ:

- Dùng ít RAM.
- Có thể giảm latency nếu flush thường xuyên.
- Tạo nhiều syscall và request hơn.
- Có thể không tận dụng tốt throughput của thiết bị.

Buffer nhỏ phù hợp khi dữ liệu cần phản hồi nhanh, mỗi message có ý nghĩa riêng và chi phí flush thấp.

### 9.2. Buffer lớn

Buffer lớn:

- Gom được nhiều dữ liệu.
- Có thể giảm syscall và request overhead.
- Tăng cơ hội I/O tuần tự và coalescing.
- Dùng nhiều RAM hơn.
- Có thể tăng latency vì phải chờ buffer đầy.
- Tăng lượng dữ liệu mất nếu ứng dụng crash trước khi flush buffer user-space.

Không có kích thước buffer tối ưu chung. Một ứng dụng log, database, video pipeline và random read engine có đặc điểm khác nhau.

### 9.3. Batch theo kích thước và thời gian

Một chính sách phổ biến là flush khi một trong hai điều kiện đúng:

- Buffer đạt ngưỡng byte.
- Đã hết thời gian chờ tối đa.

Ví dụ, flush khi buffer đạt 256 KiB hoặc sau 10 ms. Cách này cân bằng throughput và latency: workload bận sẽ tạo batch lớn; workload ít dữ liệu vẫn có thể flush theo timer.

Timer và chính sách flush cần được thiết kế theo SLA. Nếu ứng dụng cần dữ liệu bền vững, flush khỏi user-space buffer vẫn chưa đủ; có thể cần fsync/fdatasync.

### 9.4. Bounded buffer và backpressure

Nếu producer nhanh hơn consumer, buffer không giới hạn sẽ tăng mãi. Dùng bounded buffer để quy định giới hạn bộ nhớ và phản ứng khi đầy:

- Producer block cho đến khi có chỗ.
- Producer giảm tốc hoặc tạm dừng đọc nguồn.
- Loại bỏ dữ liệu theo chính sách nếu dữ liệu có thể mất.
- Ghi ra storage tạm hoặc queue bền vững.
- Báo lỗi/áp dụng admission control.

Không chọn drop policy tùy tiện nếu dữ liệu cần bảo toàn.

### 9.5. Batch lớn có thể làm tail latency xấu

Batch lớn có thể tăng throughput trung bình nhưng khiến một request nhỏ phải chờ đủ batch. Khi nhiều client dùng chung queue, batching cũng có thể làm một nhóm request chậm hơn.

Đánh giá phải xem cả throughput và latency phân vị như p50, p95, p99, không chỉ MB/s trung bình.

## 10. Độ bền vững và tính nhất quán

### 10.1. Flush buffer không đồng nghĩa flush xuống thiết bị

Có nhiều tầng dữ liệu có thể đang chờ:

~~~text
Application buffer
       │ fflush
       ▼
Kernel page cache (dirty)
       │ writeback / fsync
       ▼
Block layer / device queue
       │ flush / FUA theo thiết bị
       ▼
Device cache / media
~~~

fflush đẩy dữ liệu của thư viện C xuống file descriptor. write chuyển dữ liệu xuống kernel. fsync yêu cầu đồng bộ theo semantics của filesystem. Thiết bị và controller còn có thể có cache riêng; giao thức flush/FUA và khả năng bảo vệ mất điện quyết định mức bền vững thực tế.

### 10.2. Durability và throughput là hai mục tiêu khác nhau

Gọi fsync sau mỗi record có thể tăng độ bền vững nhưng giảm throughput do phải chờ đồng bộ storage. Gom nhiều record rồi fsync theo batch tăng throughput, nhưng tạo một cửa sổ dữ liệu có thể mất nếu crash trước lần đồng bộ tiếp theo.

Ứng dụng phải xác định:

- Mất tối đa bao nhiêu dữ liệu khi crash?
- Có cần đồng bộ từng transaction không?
- Có thể gom nhiều transaction trong một lần fsync không?
- Metadata directory/file có cần đồng bộ riêng không?
- Thiết bị có bảo vệ cache ghi khi mất điện không?

Không hy sinh semantics durability chỉ để benchmark nhanh hơn.

### 10.3. Concurrent I/O và thứ tự

Nhiều luồng có thể cùng ghi file hoặc gửi request. Kernel có thể queue/reorder thao tác theo giới hạn giao thức. Nếu ứng dụng cần thứ tự logic, nó phải dùng synchronization, sequence number, transaction hoặc API đảm bảo thứ tự phù hợp.

Gộp request không được làm thay đổi semantics của dữ liệu. Các ràng buộc như flush, barrier, dependency và atomicity phải được giữ.

## 11. Quan sát và đo hiệu năng I/O trên Linux

### 11.1. Đếm syscall

strace có thể giúp quan sát số lần read/write và thời gian syscall:

~~~sh
strace -c -e trace=read,write,readv,writev ./program
~~~

Để xem thời gian từng syscall:

~~~sh
strace -ttT -e trace=read,write,fsync,fdatasync ./program
~~~

strace có overhead và có thể làm thay đổi timing. Dùng để hiểu mẫu gọi API, không dùng kết quả thời gian trace làm benchmark cuối cùng.

### 11.2. Xem I/O theo tiến trình

~~~sh
cat /proc/1234/io
~~~

Thay 1234 bằng PID cần xem. Một số trường Linux thường gặp:

- rchar: số byte tiến trình đọc qua các syscall đọc.
- wchar: số byte tiến trình ghi qua các syscall ghi.
- read_bytes: byte thực sự được lấy từ tầng storage theo cách kernel kế toán.
- write_bytes: byte được ghi ra tầng storage theo cách kernel kế toán.
- cancelled_write_bytes: một số write đã được hủy trước khi hoàn tất theo cách kernel tính.

rchar/wchar không đồng nghĩa với byte đọc/ghi vật lý. Ví dụ đọc trúng page cache có thể tăng rchar nhưng không tăng read_bytes tương ứng.

### 11.3. iostat

~~~sh
iostat -xz 1
~~~

Các trường thường xem:

- r/s, w/s: số request đọc/ghi mỗi giây.
- rkB/s, wkB/s: throughput đọc/ghi.
- await: thời gian chờ trung bình theo cách công cụ tính.
- aqu-sz: độ dài queue trung bình.
- %util: tỷ lệ thời gian thiết bị được bận theo định nghĩa công cụ.

Trên thiết bị song song như NVMe, %util không phải lúc nào cũng thể hiện đầy đủ mức bão hòa. Cần kết hợp throughput, latency, queue depth và đặc tính thiết bị.

### 11.4. vmstat và page cache

~~~sh
vmstat 1
cat /proc/meminfo
~~~

vmstat cho thấy xu hướng bộ nhớ, swap và I/O. /proc/meminfo có các trường như Cached, Dirty, Writeback, Buffers và MemAvailable. Không nên cộng page cache với RSS theo cách máy móc vì các tập trang có thể chồng lấp.

### 11.5. Đo throughput và latency

Với workload I/O, ghi lại:

- Throughput: byte/giây hoặc request/giây.
- IOPS: số thao tác I/O mỗi giây.
- Latency: p50, p95, p99 và max.
- Queue depth: số request đang chờ/đang xử lý.
- CPU utilization và syscall count.
- Cache hit/miss hoặc read_bytes/write_bytes nếu có.
- Dirty pages và thời gian writeback.
- Tỷ lệ page fault nếu mmap hoặc truy cập bộ nhớ.

Không chỉ đo một lần. Dùng workload đại diện, warm-up, nhiều lần chạy và cùng điều kiện cache.

### 11.6. Warm cache và cold cache

Benchmark đọc file có thể cho kết quả rất khác:

- **Warm cache:** dữ liệu đã ở page cache, phần lớn read có thể tránh storage I/O.
- **Cold cache:** dữ liệu chưa có trong cache, cần đọc từ thiết bị.
- **Mixed workload:** một phần hit, một phần miss.

Cần nói rõ benchmark đo trường hợp nào. Không nên xóa cache toàn hệ thống trên máy production chỉ để tạo cold-cache test; thao tác đó có thể làm ảnh hưởng mọi tiến trình. Dùng máy thử nghiệm hoặc dataset lớn hơn RAM và kiểm soát môi trường benchmark.

## 12. Ví dụ so sánh các cách đọc file

### 12.1. Đọc từng byte

~~~c
char ch;
while (read(fd, &ch, 1) == 1) {
    process(ch);
}
~~~

Cách này có thể tạo rất nhiều syscall, dù kernel hoặc thư viện có thể có các tối ưu nội bộ khác. Nó thường không phù hợp cho throughput cao.

### 12.2. Đọc theo block

~~~c
unsigned char buffer[64 * 1024];
ssize_t n;

while ((n = read(fd, buffer, sizeof(buffer))) > 0) {
    process_block(buffer, (size_t)n);
}
~~~

Đọc theo block giảm số lần syscall và cho phép xử lý dữ liệu theo batch. Mã sản xuất cần xử lý EINTR, lỗi và EOF; read có thể trả ít byte hơn kích thước buffer dù chưa EOF.

### 12.3. Đọc bằng stdio

~~~c
#include <stdio.h>

void process_file(FILE *fp) {
    unsigned char buffer[64 * 1024];
    size_t n;

    while ((n = fread(buffer, 1, sizeof(buffer), fp)) > 0) {
        process_block(buffer, n);
    }

    if (ferror(fp)) {
        /* xử lý lỗi đọc */
    }
}
~~~

stdio có thể buffer ở user space và gom các lần đọc nhỏ. Nhưng nếu chương trình đã có buffer lớn và gọi read theo block, thêm một tầng buffer stdio có thể không đem lại lợi ích đáng kể.

### 12.4. Cách chọn

- Dùng block I/O khi xử lý file lớn theo tuần tự.
- Dùng stdio khi cần API tiện lợi và buffering mặc định phù hợp.
- Dùng mmap khi truy cập vùng file theo địa chỉ hoặc cần chia sẻ mapping.
- Dùng vectored I/O khi dữ liệu nằm ở nhiều buffer.
- Dùng sendfile/splice cho pipeline truyền dữ liệu phù hợp.
- Dùng O_DIRECT chỉ khi đã đo, hiểu alignment và có lý do quản lý page cache riêng.

## 13. Những hiểu lầm và lỗi thường gặp

| Hiểu lầm/lỗi | Hậu quả | Cách hiểu hoặc xử lý đúng |
| --- | --- | --- |
| Buffer và cache là một | Thiết kế sai vòng đời dữ liệu | Buffer điều hòa/chờ xử lý; cache giữ dữ liệu để tái sử dụng |
| DMA nghĩa là zero-copy | Bỏ qua copy user/kernel còn lại | DMA chỉ giảm CPU copy giữa thiết bị và RAM |
| Page cache hit nghĩa không có copy | Đánh giá thấp chi phí buffered read | read buffered thường vẫn copy page cache sang user buffer |
| write trả thành công nghĩa dữ liệu đã bền vững | Mất dữ liệu khi crash | Hiểu writeback, fsync và cache thiết bị |
| fflush tương đương fsync | Buffer thư viện đã flush nhưng storage chưa chắc bền vững | fflush đẩy user buffer; fsync yêu cầu đồng bộ file |
| Một write luôn gửi đủ byte | Mất dữ liệu khi partial write | Kiểm tra giá trị trả về và tiếp tục phần còn lại |
| writev tự động zero-copy | Nhầm vectored I/O với DMA/zero-copy | writev gom nhiều buffer trong một syscall; vẫn có thể copy |
| O_DIRECT luôn nhanh hơn | Tăng latency hoặc giảm cache hit | Chỉ dùng sau khi đo workload và đáp ứng alignment |
| Buffer càng lớn càng tốt | Tăng RAM, latency và dữ liệu chưa flush | Chọn kích thước theo throughput/latency |
| Merge request luôn giảm latency | Có thể phải chờ batch hoặc tạo request lớn | Đo cả throughput và tail latency |
| Tổng RSS cộng page cache là RAM dùng | Có thể đếm trùng mapping file | Dùng số liệu kernel và hiểu các tập trang chồng lấp |
| %util 100% luôn chứng minh NVMe bão hòa | Diễn giải sai thiết bị song song | Kết hợp throughput, latency và queue depth |

## 14. Quy trình tối ưu I/O

Một quy trình thực tế:

1. **Xác định mục tiêu:** throughput, IOPS, latency hay durability.
2. **Đo baseline:** thời gian end-to-end, syscall count, CPU, device latency và queue depth.
3. **Xác định tầng tốn chi phí:** ứng dụng, syscall, copy, page cache, block layer, driver hay thiết bị.
4. **Chọn buffer:** thử vài kích thước đại diện, giữ giới hạn bộ nhớ.
5. **Batch có kiểm soát:** đặt ngưỡng kích thước và thời gian flush.
6. **Tận dụng locality:** đọc tuần tự hoặc sắp xếp truy cập nếu semantics cho phép.
7. **Giảm copy:** cân nhắc readv/writev, mmap, sendfile hoặc splice nếu phù hợp.
8. **Kiểm tra page cache:** phân biệt warm/cold workload, theo dõi dirty/writeback.
9. **Giữ đúng durability:** đo với fsync/fdatasync nếu ứng dụng thực sự cần.
10. **Kiểm tra concurrency:** tránh queue vô hạn và áp dụng backpressure.
11. **Benchmark lại:** so throughput và p95/p99 latency trên cùng điều kiện.
12. **Kiểm tra tính đúng:** đảm bảo không mất, lặp hoặc đảo thứ tự dữ liệu.

## 15. Bài tập tự kiểm tra

### Bài 1: Buffer hay cache?

Một chương trình giữ 64 KiB dữ liệu chưa ghi để gom thành một lần write. Đây là kỹ thuật gì?

**Gợi ý:** Buffering. Dữ liệu được giữ tạm để gom thao tác; mục tiêu chính là giảm overhead của nhiều lần ghi nhỏ.

### Bài 2: Page cache hit

Một file đã nằm trong page cache. Ứng dụng gọi read và nhận dữ liệu ngay. Có thể kết luận không xảy ra copy không?

**Gợi ý:** Không. Buffered read thông thường vẫn copy dữ liệu từ kernel page cache sang user-space buffer dù không cần đọc storage.

### Bài 3: DMA

Thiết bị SSD dùng DMA để đọc dữ liệu vào RAM/page cache. Vì sao CPU vẫn có thể phải copy dữ liệu?

**Gợi ý:** Buffered read có thể copy từ page cache sang buffer user-space sau khi DMA hoàn tất.

### Bài 4: Request merge

Hai request đọc các block liên tiếp trên cùng thiết bị được hợp nhất. Kỹ thuật này giảm điều gì?

**Gợi ý:** Giảm số request/command và overhead quản lý; tổng số byte cần đọc không nhất thiết giảm.

### Bài 5: writev

Ứng dụng có ba buffer rời rạc cần ghi liên tiếp. Vì sao writev có thể hữu ích?

**Gợi ý:** Gửi nhiều vùng nhớ trong một syscall mà không cần ghép chúng thành một buffer liên tục trước. Vẫn phải xử lý partial write và copy kernel nếu có.

### Bài 6: fflush và fsync

Sau fflush, dữ liệu đã chắc chắn nằm bền vững trên storage chưa?

**Gợi ý:** Chưa. fflush đẩy dữ liệu từ buffer của thư viện xuống file descriptor; fsync/fdatasync yêu cầu đồng bộ ở tầng filesystem/storage theo semantics nền tảng.

### Bài 7: mmap

mmap tránh được thao tác copy tường minh nào so với read vào buffer ứng dụng?

**Gợi ý:** Tránh bước copy từ page cache sang buffer do read cung cấp; truy cập mapping vẫn có thể gây page fault và I/O.

### Bài 8: O_DIRECT

Vì sao O_DIRECT có thể chậm hơn buffered I/O với một workload đọc lặp lại cùng dữ liệu?

**Gợi ý:** Nó hạn chế lợi ích page cache; các lần đọc có thể phải truy cập storage thay vì dùng cache. Còn có yêu cầu alignment và chi phí riêng.

### Bài 9: Buffer quá lớn

Một server tăng buffer từ 64 KiB lên 64 MiB và throughput tăng nhẹ nhưng p99 latency và RAM tăng mạnh. Nên đánh giá điều gì?

**Gợi ý:** Batch chờ lâu hơn, queueing, memory pressure và tail latency. Chọn điểm cân bằng theo SLA thay vì tối đa hóa buffer.

### Bài 10: Benchmark page cache

Hai benchmark đọc cùng file cho kết quả khác nhau rất lớn; một chạy sau khi file đã được đọc, một chạy trên dữ liệu chưa cache. Nguyên nhân có thể là gì?

**Gợi ý:** Warm-cache và cold-cache khác nhau. Cần ghi rõ trạng thái page cache và đo cả cache hit lẫn storage I/O theo mục tiêu.

## 16. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Buffering** | Giữ dữ liệu tạm để điều hòa tốc độ hoặc gom thao tác |
| **Caching** | Giữ bản sao dữ liệu để tái sử dụng |
| **Queue** | Danh sách công việc hoặc request đang chờ |
| **Batching** | Gom nhiều thao tác nhỏ thành một lô |
| **Request coalescing/merging** | Kết hợp các request tương thích thành request ít hơn/lớn hơn |
| **Page cache** | Cache nội dung file do kernel quản lý trong RAM |
| **Read-ahead** | Đọc trước vùng dữ liệu mà kernel dự đoán sẽ được truy cập |
| **Dirty page** | Trang đã thay đổi và chưa được ghi lại đầy đủ xuống backing storage |
| **Writeback** | Quá trình ghi dirty pages xuống thiết bị |
| **DMA** | Thiết bị chuyển dữ liệu giữa thiết bị và RAM mà CPU không copy từng byte |
| **Scatter/gather** | Mô tả dữ liệu qua nhiều vùng nhớ trong một thao tác |
| **Vectored I/O** | readv/writev thao tác với danh sách buffer trong một syscall |
| **mmap** | Ánh xạ file/vùng nhớ vào address space |
| **sendfile** | Chuyển dữ liệu giữa file descriptor và socket qua kernel |
| **splice** | Chuyển dữ liệu qua pipe theo cơ chế kernel trên Linux |
| **O_DIRECT** | Chế độ direct I/O hạn chế tác động page cache theo hỗ trợ nền tảng |
| **Partial write** | Một lần write chỉ ghi được một phần dữ liệu yêu cầu |
| **Durability** | Khả năng dữ liệu tồn tại sau sự cố theo mức bảo đảm đã chọn |
| **fsync/fdatasync** | API yêu cầu đồng bộ dữ liệu/metadata file |
| **Backpressure** | Điều tiết producer theo khả năng tiêu thụ của downstream |
| **IOPS** | Số thao tác I/O mỗi giây |
| **Throughput** | Lượng dữ liệu xử lý trong một đơn vị thời gian |
| **Latency** | Thời gian từ lúc gửi yêu cầu đến khi hoàn tất |

Hiệu năng I/O phụ thuộc cả kích thước thao tác lẫn đường đi của dữ liệu. Buffering giảm số lần gọi và điều hòa tốc độ; batching/coalescing giảm overhead của nhiều request nhỏ; page cache tránh đọc lặp từ storage; DMA giảm công việc CPU khi thiết bị chuyển dữ liệu. Các API như mmap, readv/writev, sendfile và splice có thể giảm một số bản sao hoặc syscall, nhưng mỗi API có điều kiện và đánh đổi riêng. **Hãy đo từ đầu đến cuối, phân biệt cache hit với I/O vật lý, và giữ đúng yêu cầu durability**; một tối ưu chỉ có ý nghĩa khi tăng throughput hoặc giảm latency mà vẫn bảo toàn dữ liệu và giới hạn tài nguyên.
