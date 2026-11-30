# Bộ nhớ chia sẻ, ánh xạ chung và trách nhiệm đồng bộ

## 1. Bộ nhớ chia sẻ là gì?

Các tiến trình thường cần trao đổi dữ liệu để phối hợp công việc. Pipe, socket và hàng đợi thông điệp chuyển dữ liệu qua các thao tác gửi và nhận. Một lựa chọn khác là **bộ nhớ chia sẻ (shared memory)**: nhiều tiến trình cùng ánh xạ một vùng bộ nhớ vào không gian địa chỉ của mình, nhờ đó chúng có thể đọc và ghi cùng một vùng dữ liệu.

Bộ nhớ chia sẻ có thể giảm số lần sao chép dữ liệu và phù hợp với payload lớn hoặc trao đổi thường xuyên. Tuy nhiên, nó đặt thêm trách nhiệm lên ứng dụng: các tiến trình phải thống nhất cấu trúc dữ liệu, quyền truy cập, cách đồng bộ, cách phát hiện dữ liệu mới và cách phục hồi khi một tiến trình dừng giữa chừng.

Các khái niệm chính:

- **Vùng nhớ chia sẻ:** vùng lưu trữ có thể được nhiều tiến trình ánh xạ và truy cập.
- **Ánh xạ bộ nhớ (memory mapping):** kết nối một vùng của đối tượng lưu trữ hoặc đối tượng bộ nhớ với một khoảng địa chỉ ảo của tiến trình.
- **Đồng bộ liên tiến trình (process-shared synchronization):** cơ chế phối hợp để tránh đọc dữ liệu chưa hoàn chỉnh, ghi đè lẫn nhau hoặc quan sát trạng thái không nhất quán.
- **Cấu trúc dữ liệu dùng chung:** cách tổ chức dữ liệu mà mọi tiến trình tham gia đều hiểu cùng một định dạng.

Bộ nhớ chia sẻ không tự cung cấp ranh giới thông điệp như message queue. Nếu producer ghi nhiều bản ghi vào một vùng nhớ, ứng dụng phải tự định nghĩa vị trí, độ dài, trạng thái và cách consumer biết bản ghi nào đã sẵn sàng.

## 2. Ánh xạ chung và không gian địa chỉ

### 2.1. Nhiều tiến trình nhìn vào cùng vùng lưu trữ

Mỗi tiến trình có không gian địa chỉ ảo riêng. Cùng một vùng lưu trữ vật lý có thể được ánh xạ tại các địa chỉ ảo khác nhau trong từng tiến trình.

Ví dụ:

    Process A                         Process B
    Virtual address                   Virtual address
    0x7000_0000                       0x5000_0000
          |                                 |
          v                                 v
       Page table                        Page table
          |                                 |
          +---------------+-----------------+
                          |
                          v
                 Shared physical pages
                 [ header | data | state ]

Process A có thể nhìn vùng chia sẻ bắt đầu tại `0x7000_0000`, trong khi Process B nhìn cùng vùng đó tại `0x5000_0000`. Hai địa chỉ khác nhau nhưng ánh xạ tới cùng các trang vật lý.

Điều này giải thích vì sao không thể mặc định gửi một con trỏ thông thường từ tiến trình A sang B. Con trỏ chứa địa chỉ ảo có ý nghĩa trong không gian địa chỉ của A; tại B, cùng giá trị số có thể trỏ tới vùng khác hoặc địa chỉ không hợp lệ.

### 2.2. MAP_SHARED và MAP_PRIVATE

Trên hệ thống POSIX, `mmap()` ánh xạ tệp hoặc đối tượng bộ nhớ vào không gian địa chỉ của tiến trình. Hai cờ quan trọng:

- **MAP_SHARED:** các thay đổi trên vùng ánh xạ được chia sẻ với các ánh xạ khác của cùng đối tượng theo ngữ nghĩa nền tảng; với ánh xạ tệp, thay đổi có thể được ghi trở lại tệp.
- **MAP_PRIVATE:** tạo ánh xạ riêng theo cơ chế copy-on-write. Khi tiến trình ghi vào trang, nó nhận bản sao riêng; thay đổi đó không được chia sẻ như một cập nhật chung cho các ánh xạ khác và không ghi trở lại tệp theo ngữ nghĩa MAP_SHARED.

Vì vậy, nếu mục tiêu là nhiều tiến trình cùng đọc/ghi một vùng, cần dùng cơ chế chia sẻ phù hợp, chẳng hạn `MAP_SHARED`. Chọn nhầm `MAP_PRIVATE` có thể khiến mỗi tiến trình nhìn thấy bản sao riêng sau khi ghi.

### 2.3. Ánh xạ tệp và vùng nhớ chia sẻ ẩn danh

Ánh xạ bộ nhớ có thể dựa trên một tệp thông thường hoặc một đối tượng chia sẻ chuyên dụng:

- **Memory-mapped file:** nội dung tệp được ánh xạ vào không gian địa chỉ; nhiều tiến trình có thể cùng ánh xạ một tệp với `MAP_SHARED`.
- **POSIX shared memory:** tạo hoặc mở đối tượng bằng `shm_open()`, đặt kích thước bằng `ftruncate()`, rồi ánh xạ bằng `mmap()`.
- **System V shared memory:** tạo hoặc tìm segment bằng `shmget()`, gắn vào tiến trình bằng `shmat()` và tách bằng `shmdt()`.
- **Ánh xạ ẩn danh dùng chung:** một số hệ điều hành hỗ trợ vùng `MAP_SHARED | MAP_ANONYMOUS`, thường hữu ích giữa tiến trình có quan hệ như sau `fork()`; chi tiết khả dụng phụ thuộc nền tảng.

Các cơ chế này khác nhau về cách đặt tên, quyền truy cập và vòng đời, nhưng cùng dựa trên ý tưởng nhiều không gian địa chỉ ánh xạ tới một vùng lưu trữ chung.

## 3. POSIX shared memory

### 3.1. Vòng đời cơ bản

POSIX shared memory thường dùng các thao tác:

1. `shm_open()` tạo mới hoặc mở đối tượng theo tên.
2. `ftruncate()` đặt kích thước đối tượng.
3. `mmap()` ánh xạ đối tượng vào không gian địa chỉ.
4. Các tiến trình đọc/ghi vùng ánh xạ theo giao thức chung.
5. `munmap()` gỡ ánh xạ trong tiến trình.
6. `close()` đóng file descriptor.
7. `shm_unlink()` gỡ tên đối tượng để không còn tiến trình mới mở bằng tên đó.

Một đối tượng mới được tạo ban đầu có kích thước 0; cần đặt kích thước trước khi truy cập vùng dữ liệu. Khi tăng kích thước bằng `ftruncate()`, phần mới được mở rộng có nội dung zero theo quy tắc POSIX, nhưng điều đó không thay thế việc khởi tạo các primitive đồng bộ như mutex hoặc condition variable.

### 3.2. Ví dụ tạo và ánh xạ vùng nhớ

Ví dụ sau minh họa tiến trình khởi tạo một vùng nhớ. Nó chỉ trình bày phần tạo đối tượng và ánh xạ; chương trình thực tế phải có giao thức để các tiến trình khác không sử dụng cấu trúc trước khi khởi tạo hoàn tất.

~~~c
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdint.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

struct shared_data {
    uint32_t version;
    uint32_t ready;
    uint64_t item_count;
    uint32_t shutdown;
    pthread_mutex_t mutex;
    pthread_cond_t not_empty;
    pthread_cond_t not_full;
    char payload[4096];
};

int main(void) {
    const size_t region_size = sizeof(struct shared_data);

    int fd = shm_open("/demo_region",
                      O_CREAT | O_EXCL | O_RDWR,
                      0600);
    if (fd == -1) {
        perror("shm_open");
        return 1;
    }

    if (ftruncate(fd, (off_t)region_size) == -1) {
        perror("ftruncate");
        close(fd);
        shm_unlink("/demo_region");
        return 1;
    }

    struct shared_data *shared = mmap(
        NULL,
        region_size,
        PROT_READ | PROT_WRITE,
        MAP_SHARED,
        fd,
        0
    );

    if (shared == MAP_FAILED) {
        perror("mmap");
        close(fd);
        shm_unlink("/demo_region");
        return 1;
    }

    shared->version = 1;
    shared->item_count = 0;
    /* Khởi tạo mutex/semaphore process-shared ở đây. */
    /* Chỉ công bố ready sau khi mọi cấu trúc đã sẵn sàng. */

    munmap(shared, region_size);
    close(fd);
    /* shm_unlink() được gọi khi chủ sở hữu quyết định kết thúc vòng đời. */
    return 0;
}
~~~

`O_EXCL` giúp tiến trình biết nó là bên tạo mới đối tượng thay vì vô tình khởi tạo lại vùng đang được tiến trình khác sử dụng. Nếu `shm_open()` thất bại vì đối tượng đã tồn tại, chương trình cần đi theo nhánh mở và kiểm tra đối tượng hiện có, không được tự ý `ftruncate()` hoặc ghi đè cấu trúc đang hoạt động.

Trong ví dụ, `ready` mới là trường dữ liệu minh họa. Không nên dùng một biến thường để đồng bộ giữa các tiến trình mà không có primitive process-shared hoặc bảo đảm memory-ordering phù hợp. Cơ chế công bố trạng thái khởi tạo cần được thiết kế riêng.

### 3.3. Tiến trình tham gia mở vùng nhớ

Tiến trình tham gia thường:

1. Gọi `shm_open()` với tên đã thống nhất và quyền phù hợp.
2. Dùng `fstat()` để kiểm tra kích thước đối tượng.
3. Xác minh kích thước đủ chứa phiên bản cấu trúc mà nó hỗ trợ.
4. Gọi `mmap()` với `MAP_SHARED`.
5. Chờ giao thức khởi tạo xác nhận vùng dữ liệu đã sẵn sàng.
6. Truy cập dữ liệu thông qua primitive đồng bộ đã thống nhất.

Tiến trình tham gia không được giả định rằng vùng nhớ đã sẵn sàng chỉ vì `shm_open()` thành công. Đối tượng có thể đã được tạo nhưng tiến trình khởi tạo vẫn đang thiết lập mutex, semaphore hoặc metadata.

## 4. System V shared memory và các nền tảng khác

### 4.1. System V

System V IPC cung cấp shared memory qua các API:

- `shmget()`: tạo hoặc lấy segment theo key.
- `shmat()`: gắn segment vào không gian địa chỉ tiến trình.
- `shmdt()`: tách segment khỏi tiến trình.
- `shmctl()`: truy vấn, thay đổi hoặc đánh dấu xóa segment.

Một segment System V có thể được nhiều tiến trình gắn vào. Địa chỉ ảo có thể khác nhau giữa các tiến trình; vì vậy, cấu trúc dữ liệu vẫn nên dùng offset hoặc handle tương đối thay vì con trỏ tuyệt đối.

`IPC_RMID` đánh dấu segment để xóa theo quy tắc System V; việc giải phóng thực tế phụ thuộc trạng thái các tiến trình còn đang gắn segment. Quản lý vòng đời cần được phối hợp để không xóa hoặc tái sử dụng vùng nhớ khi consumer vẫn còn truy cập.

### 4.2. Windows file mapping

Trên Windows, các API thường gặp gồm `CreateFileMapping()` để tạo/mở đối tượng mapping và `MapViewOfFile()` để ánh xạ một view vào tiến trình. Các tiến trình có thể mở cùng named mapping object nếu có quyền và tên phù hợp.

Dù API khác POSIX, những vấn đề thiết kế vẫn tương tự: xác định kích thước, phiên bản cấu trúc, quyền truy cập, cách đồng bộ, vòng đời mapping và cách tránh dùng con trỏ không hợp lệ giữa các tiến trình.

## 5. Vì sao bộ nhớ chia sẻ luôn cần đồng bộ?

### 5.1. Chia sẻ dữ liệu không tự tạo thứ tự thực thi

Giả sử producer ghi payload rồi đặt cờ `ready = 1`. Consumer đọc cờ và thấy 1, sau đó đọc payload. Nếu không có đồng bộ phù hợp, consumer có thể quan sát trạng thái không đúng thứ tự mà ứng dụng mong đợi, hoặc nhiều producer có thể ghi đè cùng vùng dữ liệu.

Một vùng nhớ dùng chung chỉ làm cho dữ liệu có thể được truy cập từ nhiều tiến trình. Nó không tự bảo đảm:

- Hai thao tác ghi không xen lẫn.
- Consumer chỉ đọc sau khi producer ghi xong.
- Một cấu trúc nhiều trường được cập nhật như một đơn vị nguyên tử.
- Tiến trình đang đọc không thấy trạng thái dở dang.
- Khi một tiến trình crash, dữ liệu được khôi phục về trạng thái nhất quán.

### 5.2. Race condition

**Race condition** xảy ra khi kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác đồng thời. Ví dụ, hai tiến trình cùng tăng `item_count` bằng chuỗi đọc, cộng 1, ghi lại. Nếu cả hai cùng đọc giá trị 10 trước khi ghi, cả hai có thể cùng ghi 11; một lần tăng bị mất.

Đây là lost update. Một mutex process-shared có thể bảo vệ đoạn đọc-sửa-ghi để chỉ một tiến trình thực hiện tại một thời điểm.

### 5.3. Critical section

**Critical section** là đoạn mã truy cập trạng thái dùng chung cần được bảo vệ. Quy tắc thiết kế:

- Chỉ giữ lock quanh phần đọc/ghi trạng thái cần bảo vệ.
- Không giữ lock trong lúc chờ mạng, đĩa hoặc thao tác có thời gian không xác định.
- Xác định rõ lock bảo vệ những trường nào.
- Dùng cùng một giao thức lock ở mọi tiến trình tham gia.
- Xử lý lỗi và đường thoát sao cho lock luôn được giải phóng.
- Không dùng mutex riêng tư của một tiến trình để bảo vệ dữ liệu chia sẻ giữa nhiều process.

Lock cần có phạm vi process-shared; nếu dùng primitive mặc định chỉ chia sẻ giữa thread trong cùng tiến trình, các tiến trình khác có thể không được đồng bộ như mong muốn.

## 6. Primitive đồng bộ liên tiến trình

### 6.1. POSIX process-shared mutex

POSIX mutex mặc định thường dùng cho các thread trong cùng tiến trình. Để đặt mutex trong shared memory và dùng giữa nhiều tiến trình, cần khởi tạo thuộc tính `PTHREAD_PROCESS_SHARED` trước khi khởi tạo mutex.

Ví dụ khởi tạo:

~~~c
pthread_mutexattr_t attr;
pthread_mutexattr_init(&attr);

pthread_mutexattr_setpshared(
    &attr,
    PTHREAD_PROCESS_SHARED
);

pthread_mutex_init(&shared->mutex, &attr);
pthread_mutexattr_destroy(&attr);
~~~

Cấu trúc `shared` phải nằm trong vùng nhớ được ánh xạ chung và mọi tiến trình phải cùng nhìn thấy đúng đối tượng mutex. Kết quả trả về của các hàm pthread là mã lỗi trực tiếp; chương trình thực tế cần kiểm tra từng mã và xử lý lỗi khởi tạo.

Condition variable trong cùng cấu trúc cũng phải được khởi tạo với thuộc tính process-shared:

~~~c
pthread_condattr_t cond_attr;
pthread_condattr_init(&cond_attr);
pthread_condattr_setpshared(
    &cond_attr,
    PTHREAD_PROCESS_SHARED
);

pthread_cond_init(&shared->not_empty, &cond_attr);
pthread_cond_init(&shared->not_full, &cond_attr);
pthread_condattr_destroy(&cond_attr);
~~~

Các lời gọi trong ví dụ cần được kiểm tra mã lỗi trong chương trình thực tế. Chỉ công bố trạng thái sẵn sàng sau khi mutex, condition variable và metadata đã được khởi tạo thành công.

Không được gọi `pthread_mutex_init()` nhiều lần trên cùng mutex đang được sử dụng. Cần có một tiến trình chịu trách nhiệm khởi tạo và một giao thức công bố trạng thái sẵn sàng.

### 6.2. Process-shared condition variable

Condition variable cho phép tiến trình chờ một điều kiện logic thay vì liên tục polling. Để dùng giữa các tiến trình, condition variable cũng cần thuộc tính `PTHREAD_PROCESS_SHARED`.

Mẫu sử dụng:

~~~c
pthread_mutex_lock(&shared->mutex);

while (shared->item_count == 0 && !shared->shutdown) {
    pthread_cond_wait(&shared->not_empty, &shared->mutex);
}

/* Kiểm tra điều kiện và xử lý dữ liệu khi đang giữ mutex. */

pthread_mutex_unlock(&shared->mutex);
~~~

`pthread_cond_wait()` nhả mutex khi đi vào trạng thái chờ và lấy lại mutex trước khi trả về. Phải kiểm tra điều kiện trong vòng `while`, không dùng `if`, vì có thể có spurious wakeup hoặc một tiến trình khác đã thay đổi trạng thái trước khi waiter chạy lại.

Condition variable chỉ thông báo rằng trạng thái có thể đã thay đổi; nó không lưu số lượng sự kiện. Điều kiện thực tế phải được lưu trong shared state và được kiểm tra dưới cùng mutex.

### 6.3. Semaphore dùng chung

Semaphore biểu diễn một bộ đếm đồng bộ. POSIX unnamed semaphore có thể đặt trong shared memory; tham số `pshared` của `sem_init()` phải khác 0 để semaphore được chia sẻ giữa các tiến trình:

~~~c
sem_t slots;
sem_init(&slots, 1, 8);   /* ban đầu có 8 slot trống */

sem_t items;
sem_init(&items, 1, 0);   /* ban đầu chưa có item */
~~~

Trong ví dụ producer-consumer, semaphore `slots` đếm số vị trí còn trống và `items` đếm số phần tử sẵn sàng. Semaphore không tự bảo vệ cấu trúc nhiều trường khỏi các cập nhật xen lẫn; có thể vẫn cần mutex cho vùng dữ liệu hoặc chỉ số queue.

Named semaphore qua `sem_open()` cũng có thể được dùng giữa các tiến trình độc lập. Vòng đời cần quản lý bằng `sem_close()` và `sem_unlink()` theo quy tắc POSIX.

### 6.4. Robust mutex và tiến trình chết khi đang giữ lock

Nếu tiến trình bị crash khi đang giữ mutex, tiến trình khác có thể bị chặn hoặc nhận trạng thái owner-dead tùy loại mutex. Một số nền tảng hỗ trợ robust process-shared mutex. Khi `pthread_mutex_lock()` trả `EOWNERDEAD`, tiến trình nhận lock nhưng phải phục hồi trạng thái dữ liệu trước khi gọi `pthread_mutex_consistent()`.

Robust mutex giúp phát hiện chủ sở hữu trước đã chết; nó không tự khôi phục payload. Ứng dụng vẫn cần journal, version, trạng thái giao dịch hoặc quy tắc kiểm tra để xác định cập nhật nào đã hoàn tất và cập nhật nào dở dang.

### 6.5. Atomic và memory ordering

Atomic operation giúp một số thao tác trên biến đơn lẻ không bị xé nhỏ và có thể cung cấp quan hệ thứ tự bộ nhớ. Tuy nhiên, không nên mặc định mọi implementation C/C++ đều hỗ trợ mọi atomic object trong shared memory giữa các tiến trình. Cần kiểm tra tài liệu nền tảng, yêu cầu thao tác lock-free khi phù hợp và dùng primitive có bảo đảm process-shared rõ ràng.

Cache coherence của CPU giúp các lõi quan sát dữ liệu nhất quán theo giao thức phần cứng, nhưng không thay thế mutex, semaphore hoặc memory-ordering. Cache coherence không tự biến chuỗi nhiều thao tác thành một giao dịch nguyên tử.

## 7. Thiết kế cấu trúc dữ liệu trong shared memory

### 7.1. Dùng offset thay cho con trỏ

Vì mỗi tiến trình có thể ánh xạ vùng nhớ tại địa chỉ khác nhau, con trỏ tuyệt đối không phải tham chiếu liên tiến trình an toàn. Thay vào đó, lưu offset tính từ đầu vùng nhớ:

~~~c
struct shared_header {
    uint64_t data_offset;
    uint64_t data_length;
};

/* Mỗi tiến trình tính địa chỉ cục bộ từ base mapping của chính nó. */
char *data = (char *)mapping_base + header->data_offset;
~~~

Cách này cho phép cùng một cấu trúc hoạt động khi mapping base khác nhau, miễn là offset nằm trong phạm vi và alignment hợp lệ.

Trước khi cộng offset, phải kiểm tra offset và length không vượt kích thước mapping để tránh integer overflow hoặc truy cập ngoài vùng. Không được tin offset do một tiến trình không đáng tin cậy ghi vào.

### 7.2. Layout và alignment

Các tiến trình phải thống nhất layout cấu trúc: kích thước trường, alignment, padding, thứ tự byte và phiên bản. Nếu hai chương trình được biên dịch với ABI hoặc định nghĩa struct khác nhau, cùng một vùng byte có thể bị diễn giải khác nhau.

Một header dùng chung nên có các trường như:

- Magic value để nhận diện vùng nhớ đúng loại.
- Version của cấu trúc.
- Total size của vùng.
- Offset và length của từng khu vực.
- Trạng thái khởi tạo và trạng thái shutdown.
- Các bộ đếm hoặc chỉ số queue có quy ước rõ.

Không lưu trực tiếp kiểu dữ liệu có layout phụ thuộc compiler nếu các tiến trình có thể dùng phiên bản compiler hoặc ABI khác nhau mà không có hợp đồng tương thích.

### 7.3. Kích thước và kiểm tra biên

Mọi tiến trình cần kiểm tra:

- Mapping đủ lớn trước khi truy cập trường.
- Offset không vượt vùng.
- `offset + length` không overflow và không vượt total size.
- Số phần tử không vượt capacity.
- Chuỗi có giới hạn và cách kết thúc rõ.
- Version và magic value phù hợp.

Dữ liệu trong shared memory có thể bị hỏng do lỗi chương trình hoặc tiến trình khác ghi sai. Cần coi nó như dữ liệu đầu vào có thể không hợp lệ.

## 8. Ví dụ producer-consumer với ring buffer

### 8.1. Ý tưởng vòng đệm vòng

Một **ring buffer** dùng mảng cố định và hai chỉ số:

- `head`: vị trí consumer sẽ lấy tiếp.
- `tail`: vị trí producer sẽ ghi tiếp.
- `capacity`: số slot trong mảng.

Khi chỉ số tới cuối mảng, nó quay về đầu. Cần quy định rõ cách phân biệt queue rỗng và đầy. Một cách đơn giản là dành một slot trống: queue rỗng khi `head == tail`, queue đầy khi vị trí kế tiếp của `tail` bằng `head`.

Sơ đồ:

    capacity = 8
    +----+----+----+----+----+----+----+----+
    |    | B  | C  | D  |    |    |    |    |
    +----+----+----+----+----+----+----+----+
           ^              ^
          head            tail

Consumer lấy B rồi C theo thứ tự. Producer tiếp tục ghi vào vị trí tail. Khi chỉ số chạm cuối mảng, nó quay vòng về slot đầu.

### 8.2. Bảo vệ ring buffer bằng mutex và condition variable

Với một producer và một consumer hoặc nhiều producer/consumer, có thể dùng mutex process-shared bảo vệ chỉ số và payload. Hai condition variable báo queue không rỗng và còn chỗ trống.

Mã giả consumer:

~~~c
lock(shared->mutex);

while (queue_empty(shared) && !shared->shutdown) {
    wait(shared->not_empty, shared->mutex);
}

if (queue_empty(shared) && shared->shutdown) {
    unlock(shared->mutex);
    return; /* dừng có trật tự */
}

item = pop(shared);
signal(shared->not_full);
unlock(shared->mutex);

process(item);
~~~

Mã giả producer:

~~~c
lock(shared->mutex);

while (queue_full(shared) && !shared->shutdown) {
    wait(shared->not_full, shared->mutex);
}

if (shared->shutdown) {
    unlock(shared->mutex);
    return;
}

push(shared, item);
signal(shared->not_empty);
unlock(shared->mutex);
~~~

Đây là mã giả, các hàm `queue_empty`, `queue_full`, `push`, `pop`, `lock`, `wait` và `signal` cần được triển khai bằng cấu trúc và API thực tế. Việc giữ lock chỉ trong lúc cập nhật queue giúp consumer không bị khóa trong toàn bộ thời gian xử lý nghiệp vụ.

### 8.3. SPSC và MPMC

- **SPSC (single producer, single consumer):** một producer và một consumer. Có thể dùng thuật toán lock-free với atomic index nếu nền tảng và memory ordering được xác định rõ.
- **MPSC (multiple producers, single consumer):** nhiều producer cùng ghi, một consumer đọc; cần đồng bộ thao tác cấp slot và công bố dữ liệu.
- **SPMC (single producer, multiple consumers):** một producer, nhiều consumer; cần đồng bộ việc lấy slot để tránh hai consumer nhận cùng item.
- **MPMC (multiple producers, multiple consumers):** nhiều bên ghi và đọc; cấu trúc phức tạp hơn, thường cần mutex hoặc thuật toán concurrent queue đã được kiểm chứng.

Không nên gọi ring buffer là lock-free chỉ vì dùng hai chỉ số. Nếu thao tác cập nhật chỉ số hoặc công bố slot có race, dữ liệu vẫn có thể bị ghi đè hoặc đọc dở dang.

## 9. Memory-mapped file và độ bền dữ liệu

### 9.1. Visibility khác durability

Khi nhiều tiến trình cùng ánh xạ một tệp bằng `MAP_SHARED`, thay đổi có thể được nhìn thấy qua các ánh xạ khác theo ngữ nghĩa của hệ điều hành. Tuy nhiên, **nhìn thấy thay đổi trong bộ nhớ** không đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ.

Với memory-mapped file, `msync()` có thể yêu cầu đồng bộ các trang ánh xạ với backing file. Tùy yêu cầu độ bền và nền tảng, ứng dụng có thể cần phối hợp thêm `fsync()` hoặc API tương ứng để đồng bộ dữ liệu/metadata. Chi tiết đảm bảo sau mất điện phụ thuộc filesystem, thiết bị, cache và cách hệ điều hành triển khai.

POSIX shared memory không nhất thiết là tệp dữ liệu lâu dài theo nghĩa ứng dụng. Nếu cần lưu trữ bền vững, phải xác định rõ cơ chế backing store và quy trình flush.

### 9.2. MAP_PRIVATE và copy-on-write

Với `MAP_PRIVATE`, các trang ban đầu có thể được chia sẻ vật lý khi chỉ đọc. Khi tiến trình ghi, hệ điều hành tạo bản sao riêng cho tiến trình đó (copy-on-write). Thay đổi không trở thành cập nhật chung cho các tiến trình khác.

Cơ chế này hữu ích khi tiến trình cần một bản làm việc riêng từ tệp hoặc vùng ánh xạ, nhưng không phù hợp để xây dựng vùng dữ liệu đồng bộ hai chiều.

### 9.3. Flush không thay thế giao dịch

Ngay cả khi dữ liệu đã được flush, ứng dụng vẫn có thể gặp trạng thái cập nhật dở dang nếu crash giữa nhiều lần ghi. Ví dụ, producer cập nhật payload rồi cập nhật chỉ số tail; nếu hệ thống dừng giữa hai thao tác, consumer có thể thấy metadata và dữ liệu không khớp.

Nếu cần khôi phục sau crash, hãy thiết kế trạng thái giao dịch, sequence number, checksum, journal hoặc cơ chế copy-on-write phù hợp. Đồng bộ CPU và độ bền lưu trữ là hai vấn đề riêng.

## 10. Hiệu năng và các vấn đề phần cứng

### 10.1. Giảm sao chép dữ liệu

Message queue hoặc socket thường cần sao chép dữ liệu giữa buffer ứng dụng và buffer kernel, tùy API và đường đi. Shared memory cho phép producer ghi trực tiếp vào vùng mà consumer cũng ánh xạ, giảm một số lần copy lớn.

Tuy vậy, shared memory không đồng nghĩa zero-copy tuyệt đối. Hệ thống vẫn có thể cần copy để chuyển đổi định dạng, bảo vệ quyền sở hữu buffer, xử lý cache hoặc giao tiếp với thiết bị.

### 10.2. Cache coherence và false sharing

Các lõi CPU có cache riêng hoặc cache theo tầng. Khi nhiều tiến trình/cpu ghi các biến khác nhau nhưng nằm trên cùng cache line, giao thức coherence có thể làm cache line liên tục chuyển quyền sở hữu. Đây là **false sharing**: dữ liệu logic độc lập nhưng vị trí vật lý gần nhau khiến các lõi tranh chấp cache line.

Cách giảm:

- Tách các bộ đếm thường xuyên được ghi vào cache line khác nhau khi phù hợp.
- Gom dữ liệu được một tiến trình cập nhật cùng nhau.
- Giảm số lần ghi vào metadata dùng chung.
- Dùng batching để cập nhật theo lô.
- Đo bằng profiler trước khi tối ưu padding, vì padding cũng tăng footprint bộ nhớ.

### 10.3. NUMA và vị trí bộ nhớ

Trên hệ thống NUMA, thời gian truy cập bộ nhớ phụ thuộc vị trí node CPU và node RAM. Một vùng shared memory được khởi tạo hoặc chạm trang đầu tiên bởi một CPU có thể được cấp phát vật lý gần node đó theo chính sách first-touch của hệ thống. Tiến trình ở node khác truy cập thường xuyên có thể chịu chi phí truy cập từ xa.

Cần xem xét CPU affinity, memory policy, vị trí worker và cách khởi tạo trang nếu workload nhạy với latency. Đây là tối ưu nâng cao; trước hết phải đo để xác định truy cập NUMA có thực sự là nút thắt.

## 11. Vòng đời, crash và dọn dẹp

### 11.1. Ai tạo và ai xóa?

Một quy ước thường gặp là một tiến trình chịu trách nhiệm tạo và khởi tạo shared memory; các tiến trình khác chỉ attach. Chủ sở hữu cũng cần xác định ai có quyền unlink hoặc đánh dấu xóa.

Với POSIX:

- `munmap()` gỡ view trong tiến trình hiện tại.
- `close()` đóng descriptor; mapping đang tồn tại vẫn có thể tiếp tục dùng.
- `shm_unlink()` gỡ tên đối tượng; các mapping/descriptor đang mở có thể tiếp tục tồn tại cho tới khi được giải phóng theo quy tắc hệ thống.

Không nên gọi `shm_unlink()` ngay khi một tiến trình kết thúc nếu các tiến trình khác vẫn cần mở đối tượng theo tên. Thời điểm unlink là quyết định vòng đời, không phải thao tác dọn dẹp tùy tiện.

Với System V, `shmdt()` tách mapping của tiến trình; `shmctl(..., IPC_RMID, ...)` đánh dấu segment để xóa theo quy tắc System V.

### 11.2. Tiến trình chết giữa lúc cập nhật

Nếu một tiến trình ghi nửa cấu trúc rồi crash, vùng nhớ vẫn có thể chứa trạng thái dở dang. Mutex robust có thể giúp phát hiện owner chết, nhưng ứng dụng phải tự xác định dữ liệu nào hợp lệ.

Một số kỹ thuật phục hồi:

- Ghi trạng thái `IN_PROGRESS` trước khi cập nhật và `COMMITTED` sau khi hoàn tất.
- Dùng sequence counter để reader phát hiện dữ liệu thay đổi giữa lúc đọc.
- Dùng double buffer: ghi vào bản chưa hoạt động rồi chuyển chỉ số active sau khi hoàn tất.
- Ghi journal hoặc checksum để kiểm tra tính toàn vẹn.
- Cho một tiến trình giám sát phát hiện worker chết và khởi tạo lại vùng dữ liệu theo chính sách.

Các kỹ thuật này cần được thiết kế phù hợp với mức độ mất dữ liệu có thể chấp nhận. Chúng không thay thế backup hoặc lưu trữ bền vững khi dữ liệu phải tồn tại qua reboot.

### 11.3. Khởi tạo và shutdown có trật tự

Một giao thức vòng đời nên xác định:

1. Ai được tạo vùng nhớ và mutex/semaphore.
2. Cách tiến trình tham gia biết cấu trúc đã sẵn sàng.
3. Cách thêm tiến trình mới trong lúc hệ thống đang hoạt động.
4. Cách yêu cầu worker dừng và đánh thức các tiến trình đang chờ.
5. Cách xử lý tiến trình không phản hồi hoặc chết bất ngờ.
6. Khi nào được unlink, detach và giải phóng tài nguyên.

Cần tránh xóa vùng nhớ hoặc phá mutex trong khi tiến trình khác vẫn đang chờ hay sử dụng nó.

## 12. Bảo mật và ranh giới tin cậy

Shared memory cho phép nhiều tiến trình truy cập cùng vùng dữ liệu. Nếu một tiến trình có quyền ghi nhưng không đáng tin cậy, nó có thể sửa header, offset, chỉ số queue hoặc payload khiến tiến trình khác đọc dữ liệu sai.

Các biện pháp cần cân nhắc:

- Đặt quyền truy cập POSIX shared memory tối thiểu cần thiết, ví dụ mode `0600` khi chỉ cùng user được phép truy cập.
- Xác minh danh tính và quyền của tiến trình tham gia thông qua cơ chế hệ điều hành.
- Kiểm tra magic, version, size, offset và mọi trường trước khi sử dụng.
- Không lưu token, mật khẩu hoặc dữ liệu nhạy cảm nếu không có nhu cầu rõ ràng.
- Không tin con trỏ, length hoặc trạng thái do tiến trình khác ghi.
- Giới hạn kích thước mapping và số tiến trình có thể tham gia.
- Dọn dẹp đối tượng mồ côi theo chính sách có kiểm soát.

Tên shared memory có thể dễ đoán; tên không phải cơ chế xác thực. Quyền truy cập và kiểm tra tiến trình mới quyết định ai có thể mở và sử dụng vùng nhớ.

## 13. So sánh shared memory với các cơ chế IPC khác

| Cơ chế | Mô hình dữ liệu | Điểm mạnh | Chi phí / giới hạn |
|---|---|---|---|
| Shared memory | Nhiều tiến trình đọc/ghi cùng vùng nhớ | Hiệu quả với dữ liệu lớn, cập nhật thường xuyên | Ứng dụng tự đồng bộ, quản lý layout và vòng đời |
| Message queue | Thông điệp có ranh giới | Producer/consumer tách thời gian, dễ biểu diễn công việc | Copy/queue overhead, giới hạn kích thước và capacity |
| Pipe/FIFO | Byte stream | Đơn giản, phù hợp luồng một chiều | Cần framing, buffer hữu hạn |
| Unix domain socket | Stream hoặc datagram tùy loại | Giao tiếp tiến trình linh hoạt, có thể truyền descriptor | Có chi phí giao tiếp qua kernel |
| TCP socket | Byte stream qua mạng | Giao tiếp trên nhiều máy, có transport tin cậy theo TCP | Network latency, framing, lỗi từng phần |
| Signal | Thông báo sự kiện nhỏ | Báo hiệu đơn giản | Không phù hợp truyền payload lớn |

Shared memory thường phù hợp khi dữ liệu lớn hoặc tần suất trao đổi cao, các tiến trình cùng máy và có thể thống nhất giao thức đồng bộ. Message queue phù hợp hơn khi cần ranh giới công việc và tách producer khỏi consumer. Socket phù hợp khi cần giao tiếp qua ranh giới máy hoặc cần một giao thức truyền dữ liệu độc lập với cách bố trí bộ nhớ.

## 14. Ví dụ tổng hợp: pipeline xử lý ảnh

Giả sử một tiến trình thu nhận ảnh từ thiết bị và một nhóm worker xử lý ảnh:

1. Tiến trình capture tạo shared memory đủ chứa một số frame.
2. Mỗi slot có header gồm sequence number, kích thước, timestamp và trạng thái.
3. Capture ghi frame vào slot trống.
4. Sau khi ghi xong, capture cập nhật trạng thái và đánh thức worker bằng semaphore hoặc condition variable process-shared.
5. Worker lấy slot sẵn sàng, kiểm tra sequence và kích thước, xử lý ảnh.
6. Worker đánh dấu slot đã tiêu thụ và thông báo slot trống để capture tái sử dụng.
7. Khi shutdown, capture ngừng cấp frame, gửi trạng thái kết thúc và đánh thức toàn bộ worker đang chờ.

Nếu dùng message queue để gửi toàn bộ frame, dữ liệu lớn có thể phải copy nhiều lần. Với shared memory, queue hoặc semaphore chỉ cần truyền chỉ số slot/metadata; payload nằm trong vùng chung. Nhưng nếu worker xử lý quá chậm, slot sẽ đầy và capture cần backpressure, drop frame theo chính sách hoặc tăng capacity trong giới hạn RAM.

Ví dụ này cho thấy shared memory thường kết hợp với một cơ chế thông báo. Vùng nhớ chứa payload; semaphore, condition variable hoặc event báo khi nào dữ liệu sẵn sàng. Hai phần có vai trò khác nhau và cần một giao thức nhất quán.

## 15. Những nhầm lẫn thường gặp

**“Cùng ánh xạ shared memory nghĩa là cùng địa chỉ con trỏ.”** Không. Mỗi tiến trình có không gian địa chỉ ảo riêng; cùng trang vật lý có thể nằm ở địa chỉ ảo khác nhau. Dùng offset hoặc handle thay cho con trỏ tuyệt đối.

**“MAP_PRIVATE cũng chia sẻ cập nhật.”** Không. MAP_PRIVATE dùng copy-on-write; thay đổi sau khi ghi là riêng cho tiến trình.

**“Shared memory tự đồng bộ.”** Không. Nó chỉ chia sẻ khả năng truy cập vùng dữ liệu. Race condition, lost update và đọc trạng thái dở dang vẫn xảy ra nếu không có primitive đồng bộ.

**“Mutex mặc định dùng được giữa các tiến trình.”** Không nên giả định. POSIX mutex cần thuộc tính PTHREAD_PROCESS_SHARED khi đặt trong vùng nhớ dùng chung giữa các process.

**“Dữ liệu nhìn thấy ở tiến trình khác nghĩa là đã lưu xuống đĩa.”** Không. Visibility trong các mapping và durability trên backing storage là hai khái niệm khác nhau.

**“Gửi con trỏ qua shared memory giúp tiến trình khác dùng ngay.”** Không. Con trỏ ảo có ý nghĩa trong một tiến trình; hãy dùng offset tương đối và kiểm tra biên.

**“Robust mutex tự sửa dữ liệu khi owner chết.”** Không. Nó giúp phát hiện owner-dead; ứng dụng vẫn phải phục hồi trạng thái payload.

**“Shared memory luôn nhanh hơn mọi IPC.”** Nó có thể giảm copy, nhưng đồng bộ, cache coherence, NUMA, false sharing và contention có thể trở thành chi phí lớn. Cần đo theo workload.

## 16. Kết nối với nền tảng hệ thống máy tính

Bộ nhớ chia sẻ và ánh xạ chung kết nối các chủ đề về hệ điều hành, bộ nhớ và đồng thời:

- **Không gian địa chỉ ảo:** mỗi tiến trình có page table riêng; nhiều mapping có thể trỏ tới cùng trang vật lý.
- **Bộ nhớ và cache:** cache coherence, memory ordering, false sharing và NUMA ảnh hưởng tính đúng đắn và hiệu năng.
- **Tiến trình và luồng:** shared memory cho phép các process độc lập trao đổi dữ liệu; thread-shared và process-shared synchronization có phạm vi khác nhau.
- **Hệ điều hành:** shm_open, mmap, shmget, shmat, mutex và semaphore là các giao diện quản lý IPC.
- **Thiết bị và I/O:** vùng nhớ chung có thể làm buffer cho dữ liệu ảnh, âm thanh hoặc dữ liệu từ thiết bị; quyền sở hữu buffer cần được đồng bộ.
- **Hệ phân tán:** shared memory chỉ chia sẻ trong phạm vi máy hoặc cơ chế ánh xạ chung; giữa các máy thường cần message passing hoặc giao thức mạng.
- **Bảo mật và độ tin cậy:** quyền truy cập, kiểm tra cấu trúc, phục hồi sau crash và quản lý vòng đời quyết định vùng nhớ chung có an toàn hay không.

Khi chọn shared memory, hãy xác định ai tạo vùng nhớ, tiến trình nào được quyền đọc/ghi, địa chỉ được biểu diễn ra sao, primitive nào bảo vệ trạng thái, consumer nhận biết dữ liệu mới thế nào và điều gì xảy ra khi một tiến trình chết giữa cập nhật. Trả lời được các câu hỏi đó giúp khai thác hiệu năng của ánh xạ chung mà vẫn giữ dữ liệu nhất quán và quản lý tài nguyên có kiểm soát.

