# Ánh xạ tệp vào bộ nhớ và ánh xạ ẩn danh

Ánh xạ bộ nhớ (memory mapping) cho phép một tiến trình dùng các địa chỉ ảo để truy cập một vùng dữ liệu do kernel quản lý. Với ánh xạ tệp, vùng địa chỉ ảo được liên kết với nội dung của một tệp. Với ánh xạ ẩn danh (anonymous mapping), vùng nhớ không gắn với một tệp thông thường; nó thường được dùng cho heap riêng, buffer lớn, vùng nhớ chia sẻ giữa tiến trình hoặc cấu trúc dữ liệu cần cấp phát theo trang.

Trên Unix-like systems, lời gọi mmap() tạo ánh xạ trong không gian địa chỉ của tiến trình. Kernel thường nạp trang theo nhu cầu khi chương trình truy cập, thay vì phải đọc toàn bộ tệp ngay tại thời điểm gọi. Cơ chế này kết nối trực tiếp bộ nhớ ảo, page table, page cache, page fault và hệ thống tệp.

Hai cờ quan trọng nhất là MAP_SHARED và MAP_PRIVATE. Ánh xạ shared cho phép thay đổi được chia sẻ qua các ánh xạ liên quan và có thể ghi lại vào tệp. Ánh xạ private cung cấp ngữ nghĩa copy-on-write: thay đổi của tiến trình không làm thay đổi nội dung tệp hoặc các ánh xạ private khác.

Bài học này giải thích cách tạo, bảo vệ, đồng bộ và giải phóng ánh xạ; phân biệt file-backed mapping với anonymous mapping; phân tích page fault, page cache và copy-on-write; đồng thời trình bày các trường hợp lỗi như truy cập vùng vượt cuối tệp. Người học sẽ thực hành bằng C trên Linux/POSIX và biết khi nào memory mapping phù hợp hơn read()/write().

## 1. Ánh xạ bộ nhớ trong không gian địa chỉ ảo

Mỗi tiến trình nhìn thấy một không gian địa chỉ ảo riêng. Một vùng địa chỉ ảo có thể được kernel liên kết với:

- Trang bộ nhớ vật lý đang có trong RAM.
- Trang file-backed được lấy từ page cache.
- Trang anonymous được cấp phát khi cần.
- Vùng chưa có trang vật lý nhưng đã được thiết lập quyền và metadata ánh xạ.

Page table mô tả cách địa chỉ ảo được dịch sang địa chỉ vật lý và những quyền truy cập được phép. Khi chương trình truy cập một trang chưa được nạp hoặc vi phạm quyền, CPU phát sinh page fault để kernel xử lý.

    Tiến trình
    +--------------------------------------+
    | Không gian địa chỉ ảo                |
    |                                      |
    | 0x7000...  +----------------------+  |
    |            | File mapping         |------> File / page cache
    |            +----------------------+  |
    |                                      |
    | 0x6000...  +----------------------+  |
    |            | Anonymous mapping    |------> Anonymous pages
    |            +----------------------+  |
    +--------------------------------------+
                         |
                         v
                     Page table
                         |
                         v
                    RAM / storage

Sơ đồ chỉ mô tả quan hệ khái niệm. Kernel có thể ánh xạ nhiều địa chỉ ảo đến cùng một trang vật lý, thay đổi mapping theo thời gian hoặc chưa cấp trang vật lý cho đến khi có truy cập.

### 1.1. Mapping là metadata cộng với quyền truy cập

Gọi mmap() không có nghĩa toàn bộ dữ liệu lập tức được đọc vào RAM. Kernel tạo một vùng mapping với thông tin như:

- Khoảng địa chỉ ảo.
- File hoặc loại backing store.
- Offset bắt đầu trong file.
- Độ dài mapping.
- Quyền đọc, ghi, thực thi.
- Ngữ nghĩa shared hoặc private.
- Thông tin cần thiết để xử lý page fault.

Khi chương trình truy cập từng trang, kernel mới có thể nạp trang từ file, cấp trang zero-filled hoặc tạo bản sao copy-on-write.

### 1.2. Mapping không phải địa chỉ vật lý

Con trỏ trả về từ mmap() là địa chỉ ảo trong tiến trình gọi. Không được dùng nó như địa chỉ vật lý hoặc giả định tiến trình khác có cùng địa chỉ ảo.

Hai tiến trình có thể map cùng một file offset tại hai địa chỉ ảo khác nhau nhưng vẫn chia sẻ cùng các trang vật lý khi dùng MAP_SHARED.

## 2. Lời gọi mmap()

Trên POSIX, prototype thường có dạng:

~~~c
#include <sys/mman.h>

void *mmap(void *addr, size_t length, int prot,
           int flags, int fd, off_t offset);
~~~

Các tham số:

| Tham số | Ý nghĩa |
|---|---|
| addr | Địa chỉ gợi ý để đặt mapping; thường truyền NULL để kernel chọn |
| length | Kích thước vùng địa chỉ ảo cần ánh xạ |
| prot | Quyền truy cập như PROT_READ, PROT_WRITE, PROT_EXEC |
| flags | Ngữ nghĩa như MAP_SHARED, MAP_PRIVATE, MAP_ANONYMOUS |
| fd | File descriptor của tệp được ánh xạ; bị bỏ qua với anonymous mapping trên các hệ hỗ trợ |
| offset | Offset byte bắt đầu trong tệp, phải thỏa yêu cầu căn chỉnh |

Nếu thành công, mmap() trả về địa chỉ bắt đầu mapping. Nếu thất bại, nó trả MAP_FAILED và đặt errno.

Không kiểm tra lỗi bằng cách so sánh con trỏ với NULL; NULL không phải giá trị lỗi chuẩn của mmap().

### 2.1. Độ dài và căn chỉnh offset

length là số byte mà ứng dụng muốn map. offset trong file thường phải là bội số của page size. Có thể lấy page size bằng sysconf(_SC_PAGE_SIZE) trên POSIX.

Nếu dữ liệu cần truy cập bắt đầu ở offset không căn trang, ứng dụng có thể:

1. Làm tròn offset xuống bội số page size.
2. Tính phần lệch từ đầu mapping đến dữ liệu cần dùng.
3. Map length + delta byte.
4. Dùng con trỏ mapping + delta để truy cập dữ liệu.
5. Khi giải phóng, truyền đúng địa chỉ mapping ban đầu và độ dài phù hợp cho munmap().

Ví dụ: cần truy cập từ offset 5000, page size 4096. Offset map có thể là 4096 và delta là 904 byte.

Trước khi map, cần kiểm tra file descriptor, kích thước file và phép tính offset + length. Với dữ liệu không tin cậy, kiểm tra tràn số trước khi tính delta + length; bảo đảm vùng cần truy cập nằm trong file và xử lý trường hợp file có thể bị truncate đồng thời.


### 2.2. Địa chỉ gợi ý

Thông thường nên truyền NULL để kernel chọn vùng địa chỉ trống phù hợp. Truyền một địa chỉ cụ thể không có nghĩa kernel luôn đặt mapping chính xác tại đó.

MAP_FIXED yêu cầu đặt mapping đúng địa chỉ và có thể thay thế mapping hiện có trong vùng đó trên các hệ hỗ trợ. Dùng sai có thể làm mất mapping khác hoặc phá hỏng trạng thái tiến trình. Chỉ dùng khi đã chủ động quản lý vùng địa chỉ.

## 3. Quyền bảo vệ với prot

prot xác định loại truy cập được phép trên mapping:

| Cờ | Ý nghĩa |
|---|---|
| PROT_NONE | Không cho phép đọc, ghi hoặc thực thi |
| PROT_READ | Cho phép đọc |
| PROT_WRITE | Cho phép ghi |
| PROT_EXEC | Cho phép thực thi lệnh |

Có thể kết hợp quyền, ví dụ PROT_READ | PROT_WRITE.

Quyền mapping phải tương thích với loại mapping, file descriptor và chính sách của hệ điều hành. Chẳng hạn, mapping shared có quyền ghi thường yêu cầu file descriptor được mở với quyền ghi.

### 3.1. Quyền mapping không thay thế quyền file

Quyền truy cập tệp được kiểm tra khi mở file và tạo mapping theo quy tắc hệ điều hành. Sau đó, page protection điều khiển truy cập qua vùng địa chỉ ảo.

Không nên xem PROT_READ là cơ chế xác thực nội dung hoặc PROT_WRITE là quyền ghi bền vững. Đây là quyền truy cập bộ nhớ; semantics lưu trữ còn phụ thuộc MAP_SHARED, filesystem và đồng bộ.

### 3.2. Nguyên tắc W^X

Nhiều hệ thống áp dụng chính sách Write XOR Execute (W^X): một vùng nhớ không nên đồng thời writable và executable. Điều này giảm nguy cơ dữ liệu bị ghi rồi thực thi như mã.

Không tạo mapping PROT_WRITE | PROT_EXEC nếu không có yêu cầu đặc biệt và kiểm soát bảo mật phù hợp. Khi cần tạo mã động, runtime thường dùng các bước cấp quyền ghi, hoàn tất nội dung rồi chuyển sang quyền thực thi theo chính sách nền tảng.

## 4. File-backed mapping

File-backed mapping liên kết một vùng địa chỉ ảo với một đoạn của tệp. Khi chương trình đọc địa chỉ trong mapping, kernel có thể lấy trang tương ứng từ page cache hoặc đọc dữ liệu từ thiết bị vào RAM.

Ví dụ, map một tệp có nội dung:

    offset 0       +-----------------------+
                   | Header                |
    offset 4096   +-----------------------+
                   | Record 0              |
                   | Record 1              |
                   | Record 2              |
                   | ...                   |
                   +-----------------------+

Ứng dụng có thể truy cập các byte như một vùng nhớ liên tục, nhưng dữ liệu vẫn được backing bởi tệp theo offset và ngữ nghĩa mapping.

### 4.1. Dùng mapping để đọc tệp

Một chương trình có thể:

1. open() tệp ở chế độ đọc.
2. Dùng fstat() lấy kích thước.
3. Kiểm tra kích thước có phù hợp và không bằng 0 nếu muốn map.
4. Gọi mmap() với PROT_READ và MAP_PRIVATE.
5. Truy cập các byte qua con trỏ.
6. Gọi munmap() và close().

Nếu mapping bắt đầu tại địa chỉ ảo A và tương ứng với file offset O, địa chỉ A + d tương ứng với file offset O + d, miễn là d nằm trong phạm vi mapping. Quan hệ này giúp ứng dụng truy cập record theo offset; khi offset yêu cầu không căn trang, cần dùng mapping base cùng delta như phần căn chỉnh ở trên.

File descriptor có thể được đóng sau khi mapping thành công; mapping vẫn tồn tại theo semantics của hệ thống. Tuy vậy, giữ descriptor mở trong suốt thao tác có thể giúp quản lý vòng đời và đồng bộ file rõ ràng hơn.

### 4.2. Mapping không bảo đảm toàn bộ file còn nguyên

Một tiến trình khác có thể thay đổi hoặc truncate file trong lúc mapping đang được sử dụng. Nếu ứng dụng cần snapshot ổn định, cần thiết kế cơ chế khóa, versioning, copy hoặc giao thức cập nhật phù hợp.

Mapping chỉ tạo cách truy cập dữ liệu qua bộ nhớ; nó không tự tạo transaction hay snapshot bất biến.

## 5. MAP_SHARED

MAP_SHARED tạo mapping mà các thay đổi được chia sẻ qua các mapping tương thích khác của cùng vùng file, và các thay đổi có thể được ghi lại vào file theo cơ chế writeback.

    Process A                         Process B
    MAP_SHARED                        MAP_SHARED
        |                                 |
        v                                 v
    Virtual address A                Virtual address B
        |                                 |
        +---------------+-----------------+
                        |
                        v
                  Shared page cache
                        |
                        v
                      File

### 5.1. Quan sát thay đổi từ tiến trình khác

Nếu hai tiến trình map cùng file region bằng MAP_SHARED, một tiến trình ghi vào vùng shared có thể được tiến trình còn lại quan sát thông qua mapping của nó.

Không nên hiểu điều này là mọi lần đọc ở mọi CPU đều lập tức nhìn thấy dữ liệu theo một thứ tự nghiệp vụ mong muốn. Khi có nhiều writer, cần synchronization và memory ordering thích hợp.

### 5.2. Ghi thay đổi vào file

Thay đổi qua shared mapping được đánh dấu dirty và kernel có thể ghi lại xuống file sau. Việc ghi có thể diễn ra bất đồng bộ theo writeback policy.

Nếu ứng dụng cần chờ đồng bộ vùng mapping, có thể dùng msync() với MS_SYNC. Để bảo đảm yêu cầu durability của ứng dụng, cần hiểu thêm filesystem, metadata, write cache của thiết bị và khi cần thì dùng fsync() trên file descriptor.

### 5.3. MAP_SHARED không phải transaction

Nếu ứng dụng cập nhật nhiều trường trong một cấu trúc, tiến trình khác có thể quan sát trạng thái trung gian nếu không có giao thức đồng bộ. MAP_SHARED không tự bảo đảm atomicity cho một nhóm phép ghi.

Hãy dùng mutex process-shared, semaphore hoặc cơ chế đồng bộ phù hợp khi nhiều tiến trình cùng truy cập cấu trúc dữ liệu.

## 6. MAP_PRIVATE và copy-on-write

MAP_PRIVATE tạo mapping với thay đổi riêng cho tiến trình. Ban đầu, trang có thể được đọc từ cùng file-backed page cache. Khi tiến trình ghi vào trang, kernel tạo bản sao riêng theo cơ chế copy-on-write (COW).

    File / page cache
          |
          +--------------------+
          |                    |
          v                    v
       Process A             Process B
       MAP_PRIVATE           MAP_PRIVATE
          |                    |
       read shared page     read shared page
          |
       first write
          |
          v
       private copy

Sau khi COW xảy ra, thay đổi trong mapping private không được ghi ngược vào file và không được chia sẻ như thay đổi của MAP_SHARED.

### 6.1. Khi nào COW xảy ra?

Mapping private thường có thể dùng chung trang read-only ban đầu. Khi tiến trình ghi vào trang, page fault xảy ra do trang chưa writable theo cách ánh xạ hiện tại. Kernel cấp một trang riêng, sao chép nội dung cần thiết, cập nhật page table và tiếp tục lệnh ghi.

Không nhất thiết toàn bộ mapping được sao chép ngay khi gọi mmap(). COW xảy ra theo từng trang khi có ghi.

### 6.2. MAP_PRIVATE không phải bản sao đầy đủ ngay lập tức

Nếu chỉ đọc mapping private, các trang có thể tiếp tục dùng chung dữ liệu từ page cache. Chi phí bộ nhớ riêng chỉ phát sinh cho những trang bị ghi hoặc các tình huống cần trang riêng.

Điều này hữu ích khi đọc dữ liệu tệp rồi sửa tạm trong bộ nhớ mà không làm thay đổi file gốc.

### 6.3. Thay đổi đồng thời ở file gốc

Nếu một tiến trình khác sửa file trong khi tiến trình đang dùng MAP_PRIVATE, cách quan sát thay đổi đối với các vùng chưa bị COW có thể phụ thuộc hệ điều hành và thời điểm. POSIX không cung cấp snapshot bất biến chỉ nhờ MAP_PRIVATE.

Không dùng MAP_PRIVATE như cơ chế snapshot nhất quán cho file đang được cập nhật đồng thời. Cần khóa, versioned file, copy hoặc cơ chế snapshot ở filesystem nếu nghiệp vụ yêu cầu.

## 7. Anonymous mapping

Anonymous mapping là vùng địa chỉ ảo không được backing bởi một file thông thường. Trên Linux/POSIX, có thể tạo bằng MAP_ANONYMOUS (một số hệ thống cũ dùng tên MAP_ANON).

Ví dụ:

~~~c
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    size_t length = 4 * 4096;
    char *memory = mmap(NULL, length,
                        PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS,
                        -1, 0);
    if (memory == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    strcpy(memory, "anonymous memory");
    puts(memory);

    if (munmap(memory, length) < 0) {
        perror("munmap");
        return 1;
    }
    return 0;
}
~~~

Với anonymous mapping, fd thường truyền -1 và offset là 0; các giá trị này bị bỏ qua theo semantics của nền tảng. Vùng nhớ mới có nội dung zero-filled khi được cấp phát theo các quy tắc của hệ điều hành.

### 7.1. Anonymous private mapping

MAP_PRIVATE | MAP_ANONYMOUS tạo vùng nhớ riêng của tiến trình. Nó phù hợp với:

- Buffer lớn có vòng đời rõ ràng.
- Vùng nhớ cần căn theo page.
- Arena hoặc allocator riêng.
- Vùng nhớ tạm cho thuật toán xử lý dữ liệu.
- Guard page hoặc vùng reserve kết hợp mprotect().

Nó không tự động chia sẻ dữ liệu với tiến trình khác.

Nếu muốn quan sát demand allocation, có thể ghi vào từng trang bằng memset() thay vì chỉ tạo mapping. Chạm vào toàn bộ vùng làm nhiều trang trở thành resident; chỉ tạo mapping mà không truy cập mọi trang thường chưa buộc kernel cấp trang vật lý riêng cho toàn bộ vùng.


### 7.2. Anonymous shared mapping

MAP_SHARED | MAP_ANONYMOUS tạo vùng nhớ không có file backing nhưng có thể chia sẻ giữa các tiến trình có mapping liên quan, chẳng hạn tiến trình con sau fork().

Mô hình:

    Parent
      |
      | mmap(MAP_SHARED | MAP_ANONYMOUS)
      v
    Shared anonymous pages
      ^
      | fork()
      |
    Child

Sau fork(), parent và child có thể truy cập cùng vùng shared anonymous. Cần synchronization nếu nhiều tiến trình đọc/ghi đồng thời.

### 7.3. Anonymous mapping và heap

Vùng heap truyền thống thường được quản lý qua allocator của runtime; trên Linux, allocator có thể dùng brk() hoặc mmap() tùy kích thước và chiến lược. Không phải mọi malloc() đều tạo một mmap riêng.

Gọi mmap() trực tiếp hữu ích khi ứng dụng cần kiểm soát vùng nhớ theo page, protection, sharing hoặc vòng đời độc lập. Nhưng nó không thay thế allocator tổng quát cho các object nhỏ.

## 8. So sánh file-backed và anonymous mapping

| Tiêu chí | File-backed mapping | Anonymous mapping |
|---|---|---|
| Backing | File và page cache/filesystem | Không gắn với file thông thường |
| Khởi tạo nội dung | Đọc từ file theo offset | Trang mới có nội dung zero-filled khi được cấp |
| Persistence | MAP_SHARED có thể ghi thay đổi về file | Không tự lưu bền vững vào file |
| Chia sẻ | MAP_SHARED hoặc file được map ở nhiều process | MAP_SHARED có thể chia sẻ qua mapping liên quan |
| Copy-on-write | MAP_PRIVATE | MAP_PRIVATE và fork() cũng có thể dùng COW |
| Use case | Index, file lớn, database, parser | Buffer, IPC, allocator, scratch space |
| Đồng bộ bền vững | msync()/fsync() theo yêu cầu | Cần cơ chế lưu trữ riêng nếu muốn persistence |

### 8.1. Chọn loại mapping

Chọn file-backed mapping khi dữ liệu đã tồn tại trong file và ứng dụng cần truy cập theo offset hoặc chia sẻ dữ liệu qua page cache.

Chọn anonymous mapping khi ứng dụng cần vùng nhớ mới không gắn với file, muốn kiểm soát page protection hoặc muốn chia sẻ vùng nhớ giữa các tiến trình liên quan mà không tạo file tạm.

Nếu dữ liệu cần lưu bền vững, anonymous mapping tự nó không đáp ứng yêu cầu đó. Ứng dụng phải ghi dữ liệu ra file hoặc dùng một cơ chế persistent memory phù hợp.

## 9. Demand paging và page fault

Memory mapping thường dùng demand paging: kernel chỉ thiết lập hoặc nạp trang khi chương trình thực sự truy cập. Lần truy cập đầu tiên vào một trang có thể phát sinh page fault.

### 9.1. Minor page fault

Minor fault được xử lý mà không cần đọc trang từ storage. Ví dụ:

- Trang đã có trong page cache nhưng chưa được map vào page table của tiến trình.
- Trang zero page hoặc anonymous page có thể được xử lý bằng cách cập nhật mapping/cấp trang.
- Cần cập nhật quyền hoặc trạng thái mapping.

Minor fault vẫn tốn CPU và thời gian xử lý kernel, nhưng thường rẻ hơn việc đọc dữ liệu từ thiết bị.

### 9.2. Major page fault

Major fault cần I/O để lấy dữ liệu từ backing storage hoặc chờ I/O tương ứng hoàn tất. Với file mapping, nếu trang chưa có trong page cache, kernel có thể phải đọc trang từ thiết bị.

Major fault thường có latency cao hơn nhiều so với minor fault, nhưng cách phân loại counter phụ thuộc hệ điều hành và công cụ.

### 9.3. Page fault không luôn là lỗi chương trình

Page fault là cơ chế bình thường để triển khai demand paging và copy-on-write. Chỉ khi kernel không thể xử lý truy cập hợp lệ, chẳng hạn địa chỉ không thuộc mapping hoặc quyền không cho phép, tiến trình mới có thể nhận signal như SIGSEGV.

Với file mapping bị truncate, truy cập một số trang có thể phát sinh SIGBUS.

### 9.4. Fault theo từng trang

Nếu chương trình quét tuần tự một tệp lớn, các trang có thể được nạp dần. Nếu truy cập ngẫu nhiên, page fault có thể phân tán và làm locality kém.

Kích thước trang cơ bản, huge page, read-ahead và cache state đều ảnh hưởng số fault và chi phí thực tế.

## 10. Page cache và file mapping

Page cache là cache của kernel dành cho nội dung file. File-backed mapping thường truy cập các trang được quản lý trong page cache; read()/write() buffered cũng thường sử dụng cùng cache.

    File trên storage
          |
          v
       Page cache
          |
          +------------------+
          |                  |
          v                  v
      read() buffer       mmap() region
          |                  |
          v                  v
       Application        Application

Điều này giúp nhiều cách truy cập file có thể dùng chung dữ liệu đã cache. Tuy nhiên, ứng dụng vẫn phải hiểu semantics của filesystem, direct I/O, concurrent writes và synchronization.

### 10.1. mmap() không đồng nghĩa zero-copy tuyệt đối

Mapping có thể tránh một lần copy tường minh từ kernel buffer sang user buffer như đường read() buffered thông thường. Nhưng dữ liệu vẫn có thể cần được đọc từ storage, ánh xạ page table, xử lý fault và đi qua cache hierarchy.

Ứng dụng có thể tạo thêm copy khi parse, transform hoặc serialize dữ liệu. Do đó không nên khẳng định mmap() luôn nhanh hơn read().

### 10.2. Buffered read và mmap có thể dùng cùng page cache

Nếu một tiến trình đọc file bằng read() và tiến trình khác map file, page cache có thể phục vụ cả hai. Lợi ích chính phụ thuộc access pattern, chi phí system call, copy, page fault, parser và memory pressure.

### 10.3. Direct I/O là đường đi khác

O_DIRECT cố gắng giảm hoặc bỏ qua page cache cho I/O file theo các ràng buộc của hệ thống. Nó có yêu cầu alignment và semantics riêng. Không nên trộn direct I/O với mapping cùng vùng file mà không hiểu quy tắc coherence và đồng bộ của nền tảng.

## 11. Copy-on-write và fork()

fork() tạo tiến trình con với không gian địa chỉ ban đầu giống tiến trình cha. Kernel thường dùng copy-on-write để tránh sao chép ngay toàn bộ trang vật lý.

    Trước fork:
       Parent page table ---> Physical page A

    Sau fork:
       Parent page table ---> Physical page A
       Child page table  ---> Physical page A
                              (read-only/COW)

    Khi Child ghi:
       Parent page table ---> Physical page A
       Child page table  ---> Physical page B

Với private anonymous pages và MAP_PRIVATE file mappings, COW cho phép parent và child ban đầu chia sẻ trang read-only; khi một bên ghi, kernel tạo bản riêng.

### 11.1. Chi phí COW

COW giảm chi phí fork khi child sớm gọi exec() hoặc chỉ đọc dữ liệu. Nhưng nếu nhiều trang bị ghi sau fork:

- Kernel phải cấp trang mới.
- Nội dung trang có thể phải được copy.
- Page table và TLB có thể cần cập nhật.
- RSS của các tiến trình có thể tăng.
- Page fault và memory bandwidth tăng.

Vì vậy, fork() trên tiến trình có address space lớn vẫn có thể có chi phí đáng kể dù chưa sao chép mọi trang ngay lập tức.

### 11.2. Shared mapping qua fork()

Các mapping MAP_SHARED vẫn có ngữ nghĩa shared sau fork(): parent và child có thể nhìn thấy thay đổi trên cùng vùng shared. Mapping MAP_PRIVATE giữ ngữ nghĩa private và dùng COW khi ghi.

## 12. Chia sẻ anonymous mapping giữa các tiến trình

Ví dụ sau tạo một số nguyên trong shared anonymous mapping, sau đó fork() để child cập nhật và parent đọc kết quả sau waitpid().

~~~c
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *shared = mmap(NULL, sizeof(*shared),
                       PROT_READ | PROT_WRITE,
                       MAP_SHARED | MAP_ANONYMOUS,
                       -1, 0);
    if (shared == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    *shared = 10;
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        munmap(shared, sizeof(*shared));
        return 1;
    }

    if (pid == 0) {
        *shared = 42;
        _exit(0);
    }

    if (waitpid(pid, NULL, 0) < 0) {
        perror("waitpid");
        munmap(shared, sizeof(*shared));
        return 1;
    }

    printf("shared value = %d\n", *shared);
    munmap(shared, sizeof(*shared));
    return 0;
}
~~~

Parent đọc được 42 sau khi child kết thúc. waitpid() tạo điểm đồng bộ vòng đời tiến trình trong ví dụ này. Nếu parent và child cùng truy cập vùng shared đồng thời, cần primitive đồng bộ process-shared; chỉ dùng MAP_SHARED không bảo đảm an toàn race.

## 13. Giải phóng mapping bằng munmap()

Prototype:

~~~c
#include <sys/mman.h>

int munmap(void *addr, size_t length);
~~~

munmap() hủy mapping trong khoảng địa chỉ được chỉ định. Sau khi unmap, chương trình không được tiếp tục dereference con trỏ cũ.

### 13.1. Quản lý đúng địa chỉ gốc

Nếu ứng dụng map từ offset đã làm tròn rồi cộng delta để lấy con trỏ dữ liệu, khi gọi munmap() phải dùng địa chỉ bắt đầu mapping ban đầu, không phải con trỏ đã cộng delta.

    mapping_base = mmap(...)
    data_pointer = mapping_base + delta

    munmap(mapping_base, mapped_length)

Không dùng:

    munmap(data_pointer, mapped_length)

trừ khi data_pointer đúng là địa chỉ mapping ban đầu.

### 13.2. Unmap một phần

POSIX cho phép unmap một vùng địa chỉ đã map theo các điều kiện căn chỉnh trang. Vùng còn lại có thể tiếp tục được map. Điều này hữu ích với mapping lớn nhưng làm quản lý pointer và range phức tạp hơn.

### 13.3. Đóng file descriptor

Sau khi mmap() thành công, có thể close() file descriptor mà mapping vẫn tồn tại. Mapping giữ tham chiếu đến đối tượng backing theo semantics của kernel. Tuy nhiên, nếu cần gọi fsync() hoặc thực hiện thao tác file khác, ứng dụng cần giữ hoặc mở descriptor phù hợp.

## 14. Thay đổi quyền với mprotect()

mprotect() thay đổi quyền truy cập của một vùng trang đã map:

~~~c
#include <sys/mman.h>

int mprotect(void *addr, size_t length, int prot);
~~~

Địa chỉ bắt đầu thường phải căn theo page boundary. Vùng được thay đổi quyền phải nằm trong mapping hợp lệ và tuân thủ giới hạn của hệ điều hành.

### 14.1. Guard page

Một kỹ thuật phổ biến là đặt một trang PROT_NONE cạnh vùng buffer hoặc stack để phát hiện truy cập vượt biên:

    +-------------------------+
    | Guard page: PROT_NONE   |  <-- truy cập gây fault
    +-------------------------+
    | Usable memory           |
    |                         |
    +-------------------------+

Nếu chương trình vượt khỏi vùng usable vào guard page, CPU phát sinh fault và kernel thường gửi SIGSEGV. Đây là cách phát hiện lỗi truy cập, không phải cơ chế xử lý lỗi nghiệp vụ.

### 14.2. Chuyển quyền sau khi ghi

Runtime tạo mã động có thể map vùng nhớ writable, ghi nội dung, sau đó đổi sang executable và loại bỏ quyền write. Cách này hỗ trợ nguyên tắc W^X.

Không nên thay đổi quyền tùy tiện trên vùng nhớ chứa dữ liệu dùng chung hoặc khi thread khác vẫn đang truy cập. Việc thay đổi page protection ảnh hưởng đến mọi truy cập trong vùng mapping tương ứng của tiến trình.

## 15. Đồng bộ dữ liệu shared mapping với file bằng msync()

Prototype:

~~~c
#include <sys/mman.h>

int msync(void *addr, size_t length, int flags);
~~~

msync() yêu cầu đồng bộ các thay đổi của vùng mapped file theo flags:

- MS_SYNC: chờ việc đồng bộ hoàn tất trước khi trả về.
- MS_ASYNC: yêu cầu đồng bộ bất đồng bộ theo hỗ trợ của hệ thống.
- MS_INVALIDATE: yêu cầu làm mất hiệu lực các bản cache phù hợp theo semantics nền tảng.

### 15.1. msync() áp dụng cho file-backed mapping

msync() được dùng với vùng mapping phù hợp, đặc biệt là shared file mapping. Nó không biến thay đổi trong MAP_PRIVATE thành thay đổi của file gốc.

Địa chỉ bắt đầu cần thỏa yêu cầu căn chỉnh của hệ thống; length xác định phạm vi đồng bộ. Khi cần đồng bộ cả file, ứng dụng phải tính đúng vùng mapping hoặc dùng các thao tác file thích hợp.

### 15.2. MS_SYNC và durability

MS_SYNC chờ kernel hoàn tất đồng bộ vùng mapping theo semantics filesystem. Nếu ứng dụng cần durability sau mất điện, cần xem xét cả metadata và write cache của thiết bị. Một quy trình thường gặp là msync(MS_SYNC) trên vùng dữ liệu rồi fsync() file descriptor khi yêu cầu durability cần được bảo đảm ở cấp file.

Không được suy luận rằng một lần ghi vào con trỏ MAP_SHARED đồng nghĩa dữ liệu đã nằm bền vững trên media.

### 15.3. msync() không phải transaction

msync() không cung cấp atomic commit cho nhiều vùng hoặc nhiều trường dữ liệu. Nếu tiến trình khác đọc đồng thời, nó vẫn có thể nhìn thấy trạng thái cập nhật từng phần. Cần protocol đồng bộ riêng nếu phải duy trì invariant.

### 15.4. Anonymous mapping

Anonymous mapping không có file thông thường để msync() ghi lại. Nếu cần lưu nội dung, ứng dụng phải serialize hoặc copy dữ liệu sang một backing store phù hợp.

## 16. Truncate file và SIGBUS

Một rủi ro quan trọng của file-backed mapping là file có thể bị truncate sau khi mapping được tạo.

Giả sử:

1. Process A map 1 MiB của file.
2. Process B truncate file xuống 4 KiB.
3. Process A truy cập một trang nằm hoàn toàn sau EOF mới.

Trên Linux, truy cập vào các trang mapping tương ứng với vùng file đã bị cắt có thể gây SIGBUS. Đây là signal khác với SIGSEGV và thường chỉ ra truy cập không thể được hỗ trợ bởi backing object.

### 16.1. Trang cuối không đầy đủ

Nếu kích thước file không phải bội số page size, phần còn lại của trang cuối sau EOF được đọc như các byte zero theo semantics Linux; thay đổi ở phần ngoài EOF của trang cuối không được ghi vào file.

Truy cập một trang đầy đủ nằm ngoài cuối file có thể gây SIGBUS. Không nên dùng hành vi zero-fill của phần cuối trang để suy luận rằng mọi địa chỉ vượt EOF đều an toàn.

### 16.2. Tránh truncate khi còn mapping đang dùng

Nếu một tiến trình có thể truncate hoặc thay thế file, các tiến trình đang map cần một giao thức phối hợp:

- Giữ khóa hoặc reference protocol trong thời gian mapping được sử dụng.
- Dùng file mới và atomic rename theo thiết kế versioned file.
- Dùng header version/length có đồng bộ.
- Không truy cập vùng có thể bị thu nhỏ khi mapping còn hoạt động.
- Bắt và xử lý SIGBUS nếu ứng dụng có yêu cầu phục hồi phù hợp.

Signal handler không thể biến một mapping đã mất backing thành dữ liệu hợp lệ. Phòng ngừa bằng protocol file lifecycle thường an toàn hơn.

### 16.3. File tăng kích thước

Nếu file được mở rộng sau khi mapping tạo, vùng địa chỉ đã map có thể chỉ bao phủ một phần kích thước mới. Muốn truy cập vùng lớn hơn, ứng dụng thường cần tạo mapping có length phù hợp; không được truy cập ngoài phạm vi mapping chỉ vì file đã lớn lên.

## 17. Đồng bộ giữa các tiến trình dùng MAP_SHARED

MAP_SHARED chia sẻ byte, không tự cung cấp mutual exclusion hay atomic transaction.

Nếu hai process cùng tăng một counter:

    counter = counter + 1

Phép toán này có thể gồm load, cộng và store. Hai tiến trình có thể cùng đọc giá trị cũ rồi ghi cùng kết quả, làm mất một lần cập nhật.

### 17.1. Process-shared mutex

POSIX pthread mutex có thể được cấu hình dùng chung giữa tiến trình nếu mutex nằm trong vùng nhớ shared và được khởi tạo với PTHREAD_PROCESS_SHARED.

~~~c
#include <pthread.h>
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>

typedef struct {
    pthread_mutex_t mutex;
    unsigned long counter;
} SharedState;

int main(void) {
    SharedState *state = mmap(NULL, sizeof(*state),
                              PROT_READ | PROT_WRITE,
                              MAP_SHARED | MAP_ANONYMOUS,
                              -1, 0);
    if (state == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    pthread_mutexattr_t attr;
    if (pthread_mutexattr_init(&attr) != 0 ||
        pthread_mutexattr_setpshared(&attr, PTHREAD_PROCESS_SHARED) != 0 ||
        pthread_mutex_init(&state->mutex, &attr) != 0) {
        fprintf(stderr, "mutex initialization failed\n");
        munmap(state, sizeof(*state));
        return 1;
    }
    pthread_mutexattr_destroy(&attr);
    state->counter = 0;

    /* Các tiến trình cùng mapping sẽ lock mutex trước khi cập nhật. */
    pthread_mutex_lock(&state->mutex);
    state->counter++;
    pthread_mutex_unlock(&state->mutex);

    pthread_mutex_destroy(&state->mutex);
    munmap(state, sizeof(*state));
    return 0;
}
~~~

Đoạn code minh họa cách khởi tạo mutex process-shared trong shared mapping. Trong ứng dụng thật, không được destroy mutex khi vẫn có tiến trình khác đang sử dụng; cần protocol khởi tạo, shutdown và xử lý lỗi đầy đủ. Một số nền tảng không hỗ trợ mọi loại mutex attribute.

### 17.2. Semaphore process-shared

POSIX semaphore không tên có thể được khởi tạo trong shared mapping với pshared khác 0 trên hệ thống hỗ trợ. Nó có thể dùng để báo hiệu producer/consumer giữa các tiến trình.

### 17.3. Atomic và memory ordering

Atomic operation có thể hữu ích cho counter hoặc trạng thái đơn giản, nhưng cần xác minh ABI, alignment, tính lock-free và semantics liên tiến trình của nền tảng. Không nên giả định mọi atomic object trong mọi runtime đều an toàn để chia sẻ giữa process chỉ vì nó an toàn giữa thread.

Từ khóa volatile không thay thế mutex, semaphore hoặc atomic synchronization.

## 18. Ví dụ đọc file bằng MAP_PRIVATE

Ví dụ sau map một file ở chế độ chỉ đọc. Chương trình kiểm tra file size trước khi map để tránh trường hợp length bằng 0.

~~~c
#define _FILE_OFFSET_BITS 64
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s FILE\n", argv[0]);
        return 2;
    }

    int fd = open(argv[1], O_RDONLY);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    struct stat st;
    if (fstat(fd, &st) < 0) {
        perror("fstat");
        close(fd);
        return 1;
    }

    if (!S_ISREG(st.st_mode) || st.st_size <= 0) {
        fprintf(stderr, "expected a non-empty regular file\n");
        close(fd);
        return 1;
    }

    size_t length = (size_t)st.st_size;
    if ((off_t)length != st.st_size) {
        fprintf(stderr, "file is too large for this process\n");
        close(fd);
        return 1;
    }

    unsigned char *data = mmap(NULL, length, PROT_READ,
                               MAP_PRIVATE, fd, 0);
    if (data == MAP_FAILED) {
        perror("mmap");
        close(fd);
        return 1;
    }

    /* Ví dụ: đếm byte newline. */
    size_t lines = 0;
    for (size_t i = 0; i < length; ++i) {
        if (data[i] == '\n') {
            lines++;
        }
    }
    printf("newline count = %zu\n", lines);

    if (munmap(data, length) < 0) {
        perror("munmap");
        close(fd);
        return 1;
    }
    close(fd);
    return 0;
}
~~~

### 18.1. Điều kiện file không bị thay đổi

Ví dụ lấy kích thước bằng fstat() rồi map. Nếu một tiến trình khác truncate file sau bước này, việc truy cập vùng bị cắt có thể gây SIGBUS. Trong môi trường nhiều writer, cần khóa hoặc giao thức bảo vệ vòng đời file.

### 18.2. File rỗng

Không thể tạo mapping có length bằng 0 theo cách thông thường; mmap() sẽ thất bại. Chương trình cần xử lý file rỗng trước khi gọi mmap().

## 19. Ví dụ ghi file bằng MAP_SHARED

Ví dụ này tạo file tạm, mở rộng file đến một trang, map shared, ghi một thông điệp rồi đồng bộ vùng mapping.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char path[] = "/tmp/mmap-shared-XXXXXX";
    int fd = mkstemp(path);
    if (fd < 0) {
        perror("mkstemp");
        return 1;
    }

    size_t length = 4096;
    if (ftruncate(fd, (off_t)length) < 0) {
        perror("ftruncate");
        close(fd);
        unlink(path);
        return 1;
    }

    char *data = mmap(NULL, length, PROT_READ | PROT_WRITE,
                      MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) {
        perror("mmap");
        close(fd);
        unlink(path);
        return 1;
    }

    const char message[] = "shared mapping example";
    memcpy(data, message, sizeof(message));

    if (msync(data, length, MS_SYNC) < 0) {
        perror("msync");
        munmap(data, length);
        close(fd);
        unlink(path);
        return 1;
    }

    if (fsync(fd) < 0) {
        perror("fsync");
        munmap(data, length);
        close(fd);
        unlink(path);
        return 1;
    }

    printf("file updated: %s\n", path);
    munmap(data, length);
    close(fd);
    unlink(path);
    return 0;
}
~~~

Đây là ví dụ về đường đồng bộ dữ liệu. Việc gọi msync(MS_SYNC) và fsync() không biến nhiều thao tác ghi thành transaction nguyên tử; nếu cần crash consistency, ứng dụng phải thiết kế format, thứ tự ghi và recovery protocol.

## 20. Ví dụ copy-on-write với MAP_PRIVATE

Ví dụ tạo anonymous private mapping trước fork(). Child ghi giá trị mới; parent vẫn nhìn thấy giá trị ban đầu sau khi child kết thúc.

~~~c
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *value = mmap(NULL, sizeof(*value),
                      PROT_READ | PROT_WRITE,
                      MAP_PRIVATE | MAP_ANONYMOUS,
                      -1, 0);
    if (value == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    *value = 10;
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        munmap(value, sizeof(*value));
        return 1;
    }

    if (pid == 0) {
        *value = 42; /* kích hoạt COW trong child */
        dprintf(STDOUT_FILENO, "child value = %d\n", *value);
        _exit(0);
    }

    if (waitpid(pid, NULL, 0) < 0) {
        perror("waitpid");
        munmap(value, sizeof(*value));
        return 1;
    }

    printf("parent value = %d\n", *value);
    munmap(value, sizeof(*value));
    return 0;
}
~~~

Kết quả mong đợi là child in 42 còn parent in 10. Mỗi tiến trình có thay đổi riêng sau COW. Ví dụ dùng dprintf() trong child để tránh vấn đề buffer stdout được nhân đôi qua fork().

## 21. mmap() so với read()/write()

Không có API nào luôn nhanh hơn. Cần chọn theo access pattern, kích thước dữ liệu, vòng đời và yêu cầu đồng bộ.

| Tiêu chí | mmap() | read()/write() |
|---|---|---|
| Mô hình truy cập | Dùng con trỏ như vùng nhớ | Gọi system call với buffer |
| Nạp dữ liệu | Thường demand paging | read() yêu cầu kernel đưa byte vào buffer |
| Copy | Có thể tránh copy tường minh sang user buffer trong một số đường đi | Buffered read thường copy dữ liệu vào user buffer |
| Random access | Dễ truy cập offset qua pointer | Thường dùng pread() hoặc seek |
| Vòng đời | Phải quản lý mapping và fault | Quản lý buffer và số byte đọc/ghi |
| Lỗi khi file thay đổi | Có thể gặp SIGBUS sau truncate | read() có thể trả EOF/error theo thời điểm |
| Đồng bộ ghi | msync() và file sync theo yêu cầu | write(), fdatasync()/fsync() |
| Khả năng portable | POSIX và khác biệt nền tảng | POSIX và khác biệt nền tảng |

### 21.1. mmap() phù hợp khi

- Dữ liệu lớn, truy cập theo offset hoặc cấu trúc.
- Có nhiều lần truy cập lại cùng vùng file.
- Cần chia sẻ file-backed pages giữa tiến trình.
- Cần COW để tạo bản sửa riêng trong bộ nhớ.
- Parser hoặc database cần thao tác trên vùng dữ liệu được map.

### 21.2. read()/write() phù hợp khi

- Luồng dữ liệu tuần tự đơn giản.
- Cần kiểm soát chính xác số byte mỗi lần xử lý.
- Dữ liệu đến từ pipe, socket hoặc file stream.
- Cần dễ dàng áp dụng timeout, cancellation hoặc backpressure ở tầng ứng dụng.
- Kích thước dữ liệu nhỏ hoặc vòng đời buffer ngắn.

### 21.3. mmap() không miễn phí

Mapping có thể tạo page fault, page table entry, TLB pressure và memory pressure. Với truy cập ngẫu nhiên trên working set lớn, page fault và storage latency có thể làm ứng dụng chậm.

Không nên chuyển read() sang mmap() chỉ vì nghe rằng mapping nhanh hơn. Hãy benchmark workload thực tế và đo CPU, page fault, RSS, latency cùng throughput.

### 21.4. TLB, page table và huge pages

Mapping một vùng file rất lớn có thể cần nhiều page table entry. TLB cache các bản dịch địa chỉ; khi working set lớn hơn khả năng chứa của TLB, TLB miss và page walk có thể làm tăng chi phí truy cập.

Huge pages có thể giảm số lượng translation entry và cải thiện TLB reach trong một số workload. Đổi lại, chúng có thể làm tăng internal fragmentation, khó cấp phát vùng liên tục, tăng áp lực memory compaction và không phù hợp với mọi access pattern. Huge pages cũng có thể làm chi phí copy-on-write hoặc quản lý trang lớn khác đi. Chỉ dùng khi số liệu TLB/page-walk và memory footprint cho thấy lợi ích.


## 22. Hints và prefetch

Ứng dụng có thể cung cấp gợi ý access pattern để kernel tối ưu cache hoặc read-ahead.

### 22.1. madvise()

Trên Linux/POSIX, madvise() áp dụng lời khuyên cho một vùng virtual memory:

~~~c
#include <sys/mman.h>

int madvise(void *addr, size_t length, int advice);
~~~

Một số advice thường gặp trên Linux:

- MADV_NORMAL: hành vi mặc định.
- MADV_RANDOM: truy cập ngẫu nhiên, giảm giả định read-ahead tuần tự.
- MADV_SEQUENTIAL: truy cập tuần tự, có thể tăng read-ahead.
- MADV_WILLNEED: báo trước vùng sắp được truy cập.
- MADV_DONTNEED: báo rằng nội dung hiện tại không còn cần thiết theo semantics hệ thống.

Advice chỉ là gợi ý. Hiệu quả và semantics chi tiết phụ thuộc kernel; không được dùng madvise() như primitive đồng bộ hoặc bảo đảm dữ liệu đã được nạp.

### 22.2. posix_fadvise()

posix_fadvise() cung cấp gợi ý access pattern cho file descriptor và một vùng offset. Nó có thể hữu ích với ứng dụng read/write truyền thống.

Không nhầm madvise() (vùng địa chỉ mapping) với posix_fadvise() (file descriptor và vùng file).

### 22.3. Prefault và MAP_POPULATE

Một số hệ hỗ trợ tùy chọn như MAP_POPULATE trên Linux để yêu cầu chuẩn bị page table hoặc nạp trang trước trong phạm vi hỗ trợ. Nó có thể làm chi phí chuyển sang thời điểm tạo mapping và không bảo đảm mọi trang sẽ luôn resident.

Prefaulting có thể giảm fault trong critical path nhưng làm tăng thời gian khởi tạo và áp lực RAM. Chỉ dùng khi latency mục tiêu và memory budget cho phép.

## 23. Bộ nhớ, RSS, PSS và virtual size

Memory mapping có thể làm virtual size tăng ngay cả khi các trang chưa được chạm. Vì vậy, virtual size không đồng nghĩa lượng RAM thực đang dùng.

- **Virtual size (VSZ):** tổng không gian địa chỉ ảo mà tiến trình có mapping.
- **RSS:** số trang đang resident được tính cho tiến trình theo cách công cụ báo cáo.
- **PSS:** chia tỷ lệ trang shared cho các tiến trình cùng map trang đó.
- **Anonymous memory:** trang không backing bởi file thông thường.
- **File-backed resident pages:** trang file mapping hiện có trong RAM.

### 23.1. Shared pages và RSS

Nếu nhiều tiến trình cùng map một file, một trang vật lý có thể được tính vào RSS của từng tiến trình. Cộng RSS của mọi process có thể đếm trùng trang shared.

PSS phân bổ một phần của trang shared cho từng process theo số mapping, giúp ước lượng tổng footprint công bằng hơn trong một số trường hợp.

### 23.2. COW và memory usage

Trước khi ghi, nhiều tiến trình có thể cùng map một trang. Sau COW, mỗi tiến trình ghi có thể có bản trang riêng. RSS hoặc anonymous memory có thể tăng dù virtual size không đổi.

### 23.3. Quan sát trên Linux

Một số công cụ:

~~~sh
cat /proc/<PID>/maps
cat /proc/<PID>/smaps
pmap -x <PID>
~~~

maps cho biết các vùng địa chỉ, quyền và backing file. smaps cung cấp thông tin chi tiết hơn về RSS, PSS, anonymous/file pages và một số thuộc tính khác. Cấu trúc trường phụ thuộc kernel.

## 24. Vòng đời nâng cao: mremap(), fork() và exec()

### 24.1. Thay đổi kích thước với mremap()

Linux cung cấp mremap() để thay đổi kích thước mapping và, trong một số trường hợp, di chuyển mapping sang địa chỉ ảo khác. Đây là API riêng của Linux, không phải POSIX portable.

Nếu mapping được di chuyển, con trỏ cũ không còn hợp lệ. Ứng dụng phải cập nhật mọi tham chiếu tới vùng nhớ và không được giữ pointer cũ trong cấu trúc khác. Việc tăng kích thước mapping file cũng không tự mở rộng file backing; ứng dụng phải điều chỉnh file bằng cơ chế thích hợp trước khi truy cập phần mới.

### 24.2. Mapping qua fork()

fork() tạo tiến trình con với mapping được kế thừa theo semantics của từng mapping:
- MAP_SHARED tiếp tục tham chiếu vùng shared, nên hai tiến trình có thể quan sát thay đổi chung.
- MAP_PRIVATE tiếp tục dùng ngữ nghĩa copy-on-write; thay đổi của mỗi bên sau fork được tách riêng khi ghi.

Kernel thường chia sẻ trang ban đầu và chỉ tạo bản sao khi cần. Điều này giảm chi phí sao chép ngay lúc fork nhưng không loại bỏ chi phí nếu cả hai tiến trình sửa nhiều trang.

### 24.3. Mapping qua exec()

exec() thay thế image của tiến trình bằng chương trình mới. Các mapping thông thường của image cũ bị loại bỏ khi không gian địa chỉ được thay thế; chương trình mới tạo mapping của riêng nó. Không giả định pointer hoặc mapping từ trước exec vẫn dùng được sau exec.

## 25. Cập nhật file, rename và durability của metadata

### 25.1. Mapping gắn với đối tượng file

Trên nhiều hệ thống POSIX, mapping gắn với đối tượng file đã được mở, không đơn giản gắn với tên pathname. Nếu một tiến trình tạo file mới rồi rename đè lên pathname cũ, mapping hiện tại thường tiếp tục tham chiếu đối tượng file cũ; một lần open() mới theo pathname sẽ thấy đối tượng file mới.

Điều này cho phép một số mô hình cập nhật file theo phiên bản: writer tạo file mới, ghi nội dung hoàn chỉnh rồi rename để chuyển pathname sang phiên bản mới. Reader đang map file cũ có thể tiếp tục dùng đối tượng cũ trong khi reader mới mở file mới. Chi tiết phụ thuộc filesystem và hệ điều hành.

### 25.2. Đồng bộ rename

Nếu ứng dụng cần crash consistency khi tạo file mới rồi rename:
1. Tạo file tạm trong filesystem đích.
2. Ghi nội dung và metadata cần thiết.
3. Dùng fsync() trên file theo yêu cầu durability.
4. Rename file tạm sang pathname chính.
5. Khi cần bảo đảm thay đổi tên thư mục bền vững, fsync() file descriptor của thư mục cha theo semantics nền tảng.

msync() đồng bộ vùng mapping; fsync(file) đồng bộ nội dung/metadata file theo hợp đồng hệ thống; fsync(directory) liên quan đến tính bền vững của thay đổi directory entry. Chúng giải quyết các phần khác nhau của quy trình.

### 25.3. Không truncate file đang được map nếu thiếu phối hợp

Truncate có thể làm mapping hiện hữu mất backing và gây SIGBUS khi truy cập. Nếu cần thay thế nội dung, versioned file cùng rename có thể an toàn hơn việc sửa kích thước file đang được nhiều reader map, nhưng vẫn cần quản lý vòng đời, quyền truy cập và durability.

## 26. Ứng dụng thực tế của hai loại mapping

### 26.1. File-backed mapping

- Database index hoặc cấu trúc dữ liệu lớn được truy cập theo offset.
- Parser, search engine và công cụ phân tích cần random access trên file lớn.
- Executable và shared library: loader có thể map các segment; trang code read-only có thể được chia sẻ vật lý giữa nhiều tiến trình.
- Nhiều tiến trình cần truy cập cùng vùng dữ liệu file bằng MAP_SHARED.
- MAP_PRIVATE có thể cung cấp bản làm việc copy-on-write khi chương trình cần chỉnh sửa dữ liệu trong RAM mà không ghi vào file gốc.

### 26.2. Anonymous mapping

- Buffer lớn cho xử lý ảnh, video, khoa học hoặc tính toán.
- Arena và allocation lớn do runtime/allocator quản lý.
- Scratch space có vòng đời độc lập.
- Guard page kết hợp mprotect() để phát hiện truy cập vượt vùng.
- Shared anonymous mapping giữa tiến trình có quan hệ, thường được tạo trước fork().
- Vùng private được hưởng lợi từ COW khi fork() rồi child chỉ đọc hoặc sớm exec().

Với các tiến trình độc lập không có quan hệ fork, có thể dùng POSIX shared memory object hoặc file-backed shared mapping để cùng mở một đối tượng. Anonymous mapping riêng lẻ không tự cung cấp tên để tiến trình bất kỳ tìm và mở.

## 27. Bảo mật và an toàn khi dùng memory mapping

### 27.1. Least privilege và W^X

Chỉ yêu cầu quyền cần thiết:
- PROT_READ nếu chỉ đọc.
- PROT_WRITE khi thực sự cần sửa.
- Tránh PROT_EXEC cho dữ liệu thông thường.
- Tránh kết hợp PROT_WRITE và PROT_EXEC nếu không có yêu cầu đặc biệt được kiểm soát.
- Chọn MAP_PRIVATE nếu không muốn ghi thay đổi vào file nguồn.

Quyền mapping không thay thế quyền truy cập file, xác thực hoặc authorization của ứng dụng.

### 27.2. Kiểm tra bounds và arithmetic

Trước khi map hoặc parse:
- Kiểm tra open(), fstat() và mmap() thành công.
- Xác minh loại file và kích thước phù hợp.
- Kiểm tra offset không âm và căn theo page size.
- Kiểm tra offset + length, delta + length và mọi phép nhân kích thước không overflow.
- Không đọc vượt length mapping hoặc kích thước file hợp lệ.
- Kiểm tra magic, version, record length, offset, encoding và cấu trúc của file không tin cậy.

### 27.3. File thay đổi đồng thời

Quyền đọc file tại thời điểm open không bảo đảm nội dung hoặc kích thước sẽ không thay đổi trong suốt vòng đời mapping. Cần kiểm soát writer bằng lock, versioning hoặc giao thức cập nhật; xử lý khả năng SIGBUS nếu backing bị truncate.

### 27.4. Dữ liệu nhạy cảm và COW

MAP_PRIVATE chỉ tách các thay đổi của mapping; nó không phải cơ chế xóa an toàn. Nội dung gốc có thể còn trong file, page cache, swap, snapshot hoặc backup. Nếu xử lý secret trong anonymous memory, ứng dụng cần chính sách riêng về thời gian lưu giữ, quyền truy cập, dump core và swap theo yêu cầu bảo mật.

## 28. Nguyên tắc thiết kế và vận hành

Khi thiết kế mapping, lần lượt xác định:
1. Dữ liệu có backing bởi file hay cần vùng anonymous?
2. Ai cần nhìn thấy thay đổi: một tiến trình, các thread, tiến trình con hay nhiều tiến trình độc lập?
3. Dùng MAP_SHARED hay MAP_PRIVATE, và vì sao?
4. Ai sở hữu file descriptor, mapping base và vòng đời munmap()?
5. Offset, length, page alignment và giới hạn file được kiểm tra ở đâu?
6. File có thể bị truncate, mở rộng hoặc rename trong khi mapping còn hoạt động không?
7. Cần mutex, semaphore hoặc atomic primitive nào để bảo vệ invariant?
8. Khi nào cần msync(), fsync() hoặc đồng bộ directory entry?
9. Access pattern là sequential hay random; có cần madvise(), readahead hoặc huge pages không?
10. Sẽ theo dõi page fault, RSS/PSS, TLB, latency và memory pressure bằng cách nào?

## 29. Những nhầm lẫn thường gặp

- **mmap() đọc toàn bộ file ngay lập tức:** không; trang thường được nạp theo demand paging.
- **Anonymous mapping là file tạm:** không; nó không có backing file thông thường để mở lại.
- **MAP_PRIVATE là snapshot bất biến:** không; thay đổi đồng thời ở file gốc có thể có semantics phụ thuộc nền tảng và thời điểm.
- **MAP_SHARED tự bảo đảm transaction:** không; nó chia sẻ dữ liệu nhưng không tạo atomicity hoặc mutual exclusion.
- **Một thay đổi được process khác nhìn thấy là đã durable:** không; visibility, writeback và durability là ba khái niệm khác nhau.
- **Page fault luôn là lỗi nghiêm trọng:** không; minor/major fault có thể là một phần bình thường của demand paging.
- **close() file descriptor làm mapping biến mất:** không; sau mmap() thành công, mapping thường tiếp tục tồn tại; munmap() mới bỏ mapping.
- **mmap() luôn nhanh hơn read()/write():** không; phải xét page fault, TLB, cache, access pattern và chi phí quản lý.
- **MAP_PRIVATE xóa dữ liệu nhạy cảm khỏi file:** không; nó chỉ tách thay đổi trong bộ nhớ.
- **File truncate tự điều chỉnh mapping an toàn:** không; truy cập vùng không còn backing có thể gây SIGBUS.
- **Anonymous MAP_SHARED tự cho mọi tiến trình khả năng tìm vùng nhớ:** không; các tiến trình cần có cách nhận cùng backing object, chẳng hạn quan hệ fork hoặc POSIX shared memory.

## 30. Kết nối kiến thức và tự kiểm tra

Memory mapping kết nối trực tiếp nhiều cơ chế trong hệ thống máy tính:
- Bộ nhớ ảo, MMU và page table quyết định translation và protection.
- Page fault, demand paging, TLB và page cache quyết định chi phí truy cập.
- Filesystem, block I/O, writeback, flush và durability quyết định khi nào dữ liệu tồn tại bền vững.
- fork(), exec(), address space và COW quyết định mapping được kế thừa hoặc thay đổi ra sao.
- Mutex, semaphore và atomic operation điều phối truy cập đồng thời.
- Quyền file, page protection, bounds checking và W^X bảo vệ dữ liệu và mã.

Câu hỏi tự kiểm tra:
1. File-backed mapping và anonymous mapping khác nhau ở backing store và persistence như thế nào?
2. Vì sao mmap() không nhất thiết đọc toàn bộ file ngay khi gọi?
3. Offset của mmap() cần căn chỉnh ra sao và vì sao phải kiểm tra overflow?
4. MAP_SHARED khác MAP_PRIVATE ở visibility và writeback như thế nào?
5. Copy-on-write xảy ra khi nào và vì sao nó giảm chi phí fork?
6. Minor page fault và major page fault khác nhau ra sao?
7. Page cache liên hệ thế nào với mmap() và buffered read()?
8. Vì sao close() file descriptor không làm mapping biến mất?
9. munmap(), mprotect() và mremap() có vai trò gì?
10. msync(), fsync(file) và fsync(directory) giải quyết những yêu cầu nào?
11. Vì sao truncate file đang được map có thể gây SIGBUS?
12. Rename file mới ảnh hưởng thế nào đến mapping đang tham chiếu file cũ?
13. MAP_SHARED cần synchronization nào khi nhiều tiến trình cùng cập nhật?
14. Huge pages có thể giảm TLB pressure nhưng tạo trade-off gì?
15. Khi nào nên chọn mmap() thay cho read()/write()?
16. Cần kiểm tra gì khi map và parse file không tin cậy?

Khi hoàn thành bài học, người học có thể chọn đúng loại mapping, thiết lập quyền và offset an toàn, giải thích COW/page fault/page cache, đồng bộ thay đổi shared, quản lý vòng đời file và mapping, đồng thời đánh giá hiệu năng cùng rủi ro vận hành trong một hệ thống đa tiến trình.
