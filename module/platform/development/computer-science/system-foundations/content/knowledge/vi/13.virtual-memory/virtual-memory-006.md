# Lỗi trang hợp lệ, vi phạm truy cập và quá trình xử lý page fault

Khi một chương trình đọc hoặc ghi địa chỉ ảo, CPU và MMU phải xác định địa chỉ đó có được ánh xạ đến RAM hay không, đồng thời kiểm tra quyền truy cập. Nếu không thể hoàn tất thao tác theo page table hiện tại, phần cứng phát sinh **page fault** để chuyển quyền điều khiển cho kernel. Page fault không đồng nghĩa chương trình bị lỗi: nó có thể là một bước bình thường của demand paging, nạp trang từ file, cấp trang zero-fill hoặc copy-on-write. Chỉ khi kernel xác định truy cập không hợp lệ hoặc không thể phục hồi, chương trình mới nhận lỗi như **SIGSEGV** trên Linux.

Điểm quan trọng là phân biệt ba việc: **địa chỉ chưa có trang vật lý resident**, **địa chỉ có mapping nhưng cần xử lý một điều kiện đặc biệt**, và **truy cập vi phạm quyền hoặc không thuộc vùng hợp lệ**. Cùng một ngoại lệ phần cứng có thể dẫn đến việc kernel nạp trang thành công, sao chép trang, tăng kích thước stack hoặc kết thúc tiến trình.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này nối địa chỉ ảo, page table, TLB, MMU, bộ nhớ vật lý, filesystem, swap và cơ chế bảo vệ của hệ điều hành. Ta sẽ theo dõi đường đi của page fault, phân biệt lỗi hợp lệ với access violation, xem các ví dụ mmap()/mprotect() và học cách chẩn đoán lỗi bộ nhớ trong chương trình thực tế.

## 1. Page fault là gì?

**Page fault** là một exception xảy ra khi CPU không thể hoàn thành một truy cập bộ nhớ theo trạng thái ánh xạ và quyền hiện tại. Trong hệ thống phân trang, MMU dịch địa chỉ ảo thành địa chỉ vật lý bằng page table; nếu quá trình dịch hoặc kiểm tra quyền không thành công, CPU báo lỗi cho kernel.

Một page fault có thể xảy ra khi:

- Trang thuộc vùng địa chỉ hợp lệ nhưng chưa được nạp vào RAM.
- Trang được ánh xạ đến file nhưng nội dung chưa có trong page cache.
- Trang đã bị đưa ra swap và cần được đọc lại.
- Một trang được đánh dấu copy-on-write; lần ghi đầu tiên cần tạo bản sao riêng.
- Stack cần mở rộng trong giới hạn được hệ điều hành cho phép.
- Truy cập vi phạm quyền đọc/ghi/thực thi hoặc địa chỉ không thuộc vùng mapping hợp lệ.

Do đó, page fault là **cơ chế thông báo và phục hồi**, không phải tên gọi cho mọi lỗi lập trình. Kernel kiểm tra nguyên nhân và quyết định có thể giải quyết fault hay phải báo lỗi cho tiến trình.

### Page fault khác TLB miss

TLB là cache lưu các bản dịch địa chỉ ảo sang địa chỉ vật lý. Nếu CPU không tìm thấy bản dịch trong TLB, MMU có thể thực hiện page-table walk để tìm mapping. Nếu page table chứa mapping hợp lệ và quyền phù hợp, MMU nạp bản dịch vào TLB rồi tiếp tục truy cập mà không cần phát page fault.

Page fault có thể xuất hiện khi page-table walk phát hiện mapping không hợp lệ hoặc quyền không cho phép; một số protection fault cũng có thể được phát hiện từ bản dịch và quyền đang lưu trong TLB. Vì vậy:

- **TLB miss:** không tìm thấy bản dịch trong TLB; có thể xử lý hoàn toàn bằng phần cứng.
- **Page fault:** exception báo rằng mapping hoặc quyền hiện tại không đủ để hoàn tất truy cập; kernel phải kiểm tra và xử lý.

TLB miss thường xuyên có thể làm chậm truy cập bộ nhớ, nhưng không đồng nghĩa có page fault hay phải đọc đĩa.

## 2. Địa chỉ ảo, page table và quyền truy cập

Mỗi tiến trình thường có không gian địa chỉ ảo riêng. Không gian này được chia thành các trang (page); RAM vật lý được chia thành các khung trang (frame). Page table mô tả trang ảo nào ánh xạ đến frame nào và quyền truy cập tương ứng.

Một page-table entry (PTE) thường chứa hoặc tham chiếu đến:

- Trạng thái present/valid của mapping.
- Số hiệu frame vật lý hoặc thông tin mapping.
- Quyền đọc, ghi và thực thi.
- Các thuộc tính user/supervisor.
- Trạng thái accessed và dirty (tùy kiến trúc).
- Các thuộc tính cache, chia sẻ hoặc bảo vệ khác.

~~~text
Virtual address
      |
      v
  Page table
      |
      +-- PTE present + permission OK --> Physical frame --> RAM
      |
      +-- PTE not present / permission fault
                         |
                         v
                    Page fault
                         |
                         v
                    Kernel handler
~~~

Một PTE không present không nhất thiết có nghĩa địa chỉ đó không hợp lệ. Kernel có thể biết trang thuộc một vùng hợp lệ và có thể dựng lại nội dung từ file, swap hoặc bằng cách cấp trang zero-fill. Một PTE present cũng không có nghĩa mọi thao tác đều được phép: ví dụ trang chỉ đọc sẽ gây fault nếu chương trình ghi vào.

### Vùng nhớ ảo (VMA)

Trên Linux, kernel quản lý các vùng địa chỉ ảo bằng cấu trúc vùng nhớ (Virtual Memory Area, VMA). Mỗi vùng mô tả một khoảng địa chỉ liên tục với thuộc tính như:

- Địa chỉ bắt đầu và kết thúc.
- Quyền đọc, ghi, thực thi.
- Loại mapping: anonymous hoặc file-backed.
- File và offset nếu là mapping dựa trên file.
- Các thuộc tính chia sẻ, riêng tư và chính sách liên quan.

VMA mô tả **vùng địa chỉ hợp lệ và ý nghĩa của nó**. PTE mô tả trạng thái ánh xạ ở mức trang. Một VMA có thể tồn tại trong khi một số trang bên trong chưa có PTE present; lần truy cập đầu tiên có thể tạo page fault hợp lệ.

## 3. Phân loại page fault: hợp lệ và không hợp lệ

Trong thực tế, nên phân loại fault theo việc kernel có thể giải quyết truy cập hay không.

### Fault hợp lệ (resolvable/valid fault)

Địa chỉ thuộc vùng mapping hợp lệ và thao tác có thể được thực hiện sau khi kernel hoàn tất một bước:

- Cấp trang vật lý mới và zero-fill cho anonymous memory.
- Đọc nội dung trang từ file hoặc page cache.
- Đọc trang đã swap ra bộ nhớ phụ.
- Tạo bản sao riêng do copy-on-write.
- Cập nhật trạng thái quyền hoặc page table theo quy tắc hợp lệ.
- Mở rộng stack nếu truy cập nằm trong giới hạn được phép.

Sau khi giải quyết, kernel cập nhật mapping/PTE và CPU thử lại lệnh gây fault.

### Fault không hợp lệ (unresolvable fault)

Địa chỉ không thuộc vùng mapping hợp lệ, hoặc thao tác vi phạm quyền mà kernel không có cơ chế hợp lệ để cho phép:

- Dereference con trỏ NULL hoặc con trỏ chưa khởi tạo.
- Truy cập vùng địa chỉ đã được munmap().
- Ghi vào mapping chỉ đọc không có copy-on-write.
- Thực thi mã từ trang không có quyền execute (NX).
- Truy cập vùng user memory vượt ranh giới hoặc dùng sai địa chỉ.

Kernel thường gửi tín hiệu hoặc exception cho tiến trình, ví dụ Linux SIGSEGV. Một số tình huống liên quan mapping file có thể dẫn đến SIGBUS, chẳng hạn truy cập vùng của file mapping nằm ngoài phần file hiện còn hợp lệ hoặc lỗi thiết bị backing.

### Cùng một fault phần cứng có thể có kết quả khác nhau

Một lần ghi vào PTE chỉ đọc có thể là:

- **Hợp lệ:** trang được đánh dấu copy-on-write; kernel cấp bản sao riêng rồi cho phép ghi.
- **Không hợp lệ:** mapping thực sự chỉ đọc; kernel từ chối và báo access violation.

Vì vậy, không thể kết luận “ghi vào trang read-only luôn là lỗi chương trình” nếu chưa biết chính sách mapping.

## 4. Đường đi tổng quát khi xảy ra page fault

Một lần truy cập bộ nhớ thường đi qua các bước:

1. Lệnh CPU tạo địa chỉ ảo cần đọc, ghi hoặc thực thi.
2. MMU kiểm tra TLB; nếu miss, thực hiện page-table walk.
3. Nếu mapping hoặc quyền không đáp ứng, phần cứng phát page-fault exception.
4. CPU chuyển vào exception handler ở mức đặc quyền phù hợp và lưu trạng thái cần thiết; nếu fault phát sinh từ user mode, CPU chuyển sang kernel mode.
5. Kernel xác định địa chỉ gây fault, loại truy cập và ngữ cảnh tiến trình.
6. Kernel tra vùng nhớ ảo và kiểm tra địa chỉ/quyền có hợp lệ không.
7. Nếu fault có thể phục hồi, kernel cấp hoặc nạp trang, cập nhật PTE và đồng bộ TLB khi cần.
8. Kernel trở về ngữ cảnh bị gián đoạn (user mode hoặc kernel mode); CPU thử lại lệnh đã gây fault.
9. Nếu không thể phục hồi, kernel báo lỗi cho tiến trình hoặc xử lý lỗi kernel tùy ngữ cảnh.

~~~mermaid
flowchart TD
    A["CPU truy cập địa chỉ ảo"] --> B["MMU: TLB lookup / page-table walk"]
    B --> C{"Mapping và quyền hợp lệ?"}
    C -->|Có| D["Truy cập RAM"]
    C -->|Không| E["Page-fault exception"]
    E --> F["Kernel lưu trạng thái, đọc fault address"]
    F --> G{"Địa chỉ thuộc vùng hợp lệ?"}
    G -->|Không| H["Báo lỗi tiến trình: SIGSEGV/SIGBUS..."]
    G -->|Có| I{"Nguyên nhân có thể phục hồi?"}
    I -->|Có| J["Cấp/nạp/copy trang, cập nhật PTE"]
    J --> K["Cập nhật hoặc invalidate TLB nếu cần"]
    K --> L["Trở lại và thử lại lệnh"]
    I -->|Không| H
~~~

Kernel không nhất thiết đọc đĩa trong mọi page fault. Một số fault chỉ cần cấp trang RAM, cập nhật metadata hoặc sao chép một trang đã có. Nếu cần I/O, tiến trình có thể phải ngủ chờ thiết bị và được đánh thức khi dữ liệu sẵn sàng.

## 5. Phần cứng báo gì cho kernel?

Page fault là exception do phần cứng phát sinh, nhưng chi tiết phụ thuộc kiến trúc CPU.

### Ví dụ trên x86/x86-64

Trên x86, page fault dùng exception vector 14. CPU lưu địa chỉ tuyến tính gây fault vào thanh ghi CR2 và cung cấp error code mô tả loại truy cập/điều kiện fault. Kernel dùng các thông tin này cùng trạng thái page table và VMA để phân loại lỗi.

Một số bit cơ bản trong error code:

| Bit | Tên thường gọi | Ý nghĩa khái quát |
|---|---|---|
| P (bit 0) | Present | 0: lỗi do page không present; 1: protection violation trên mapping hiện có |
| W/R (bit 1) | Write/Read | 1: truy cập ghi; 0: truy cập đọc |
| U/S (bit 2) | User/Supervisor | 1: truy cập từ user mode; 0: truy cập supervisor mode |
| RSVD (bit 3) | Reserved bit | 1: phát hiện bit dành riêng không hợp lệ trong page-table entry |
| I/D (bit 4) | Instruction fetch | 1: fault trong lúc lấy lệnh để thực thi |

Các CPU hiện đại có thêm bit liên quan protection key, shadow stack, SGX hoặc tính năng khác. Không nên giả định error code chỉ có năm bit này trên mọi CPU.

### Kiến trúc khác

ARM/AArch64 và các kiến trúc khác cũng có translation fault, access-flag fault và permission fault, nhưng mã syndrome, thanh ghi fault address và quy trình exception khác x86. Nguyên tắc chung vẫn là: phần cứng cung cấp địa chỉ và loại truy cập gây lỗi; kernel đối chiếu mapping và quyền để quyết định phục hồi.

## 6. Demand-zero: cấp trang khi chương trình chạm lần đầu

Khi ứng dụng yêu cầu một vùng anonymous memory, hệ điều hành có thể chỉ ghi nhận vùng địa chỉ ảo mà chưa cấp frame vật lý ngay. Lần đầu chương trình đọc hoặc ghi vào một trang, page fault xảy ra. Kernel cấp một frame mới, xóa nội dung về 0 để tránh lộ dữ liệu của tiến trình khác, cài PTE rồi tiếp tục.

Đây là **demand-zero paging**. Nó giúp hệ điều hành không phải cấp RAM cho mọi trang mà ứng dụng khai báo nhưng không bao giờ sử dụng.

Ví dụ, một tiến trình cấp vùng nhớ 1 GiB nhưng chỉ chạm 10 MiB. Với cấp phát theo nhu cầu, hệ điều hành có thể chỉ cần cấp các trang đã được chạm, cộng với overhead và các trang phụ trợ.

Một số hệ thống dùng chung một trang zero chỉ đọc cho các lần đọc anonymous memory chưa được ghi; khi có ghi, kernel tạo trang riêng. Đây là một tối ưu triển khai, không phải yêu cầu bắt buộc của mọi hệ điều hành.

### Ví dụ với mmap anonymous trên Linux

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    size_t length = 16 * 1024 * 1024;
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        perror("sysconf");
        return 1;
    }

    char *memory = mmap(NULL, length,
                        PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS,
                        -1, 0);
    if (memory == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    printf("page size = %ld bytes\n", page_size);
    memory[0] = 42;  // lần chạm đầu tiên có thể gây demand-zero fault
    printf("first byte after write = %d\n", memory[0]);

    if (munmap(memory, length) != 0) {
        perror("munmap");
        return 1;
    }
    return 0;
}
~~~

mmap() thành công không có nghĩa toàn bộ 16 MiB đã có frame vật lý riêng. Những trang chưa được chạm có thể chưa được cấp vật lý. Lệnh đọc/ghi đầu tiên vào mỗi trang có thể kích hoạt fault và cấp trang theo nhu cầu. Hành vi chi tiết tùy kernel, cấu hình overcommit, page size và các tối ưu hiện hành.

## 7. File-backed page fault: nạp dữ liệu từ file

Một vùng nhớ có thể được ánh xạ từ file bằng mmap(). Kernel có thể tạo VMA cho vùng file-backed mà chưa đọc toàn bộ dữ liệu vào RAM. Khi chương trình chạm một trang chưa resident, page fault khiến kernel tìm trang tương ứng trong page cache hoặc đọc từ filesystem/storage.

Quy trình khái quát:

1. Tính file offset tương ứng với trang ảo.
2. Kiểm tra file và mapping còn hợp lệ.
3. Tìm trang trong page cache.
4. Nếu chưa có, yêu cầu filesystem/block layer đọc dữ liệu.
5. Khi dữ liệu sẵn sàng, ánh xạ frame vào page table.
6. Tiếp tục lệnh gây fault.

Nếu trang đã có trong page cache, fault có thể được xử lý mà không cần đọc thiết bị lưu trữ. Nếu phải chờ I/O, đây thường được tính là major page fault trên Linux.

### MAP_SHARED và MAP_PRIVATE

- MAP_SHARED: các tiến trình ánh xạ cùng file có thể quan sát thay đổi theo quy tắc shared mapping; ghi có thể làm dirty page trong page cache và được ghi xuống file theo chính sách hệ thống.
- MAP_PRIVATE: thay đổi của tiến trình là riêng tư; ghi vào trang file-backed có thể kích hoạt copy-on-write để tạo trang anonymous riêng.

Không nên giả định một lần ghi vào MAP_SHARED đồng nghĩa dữ liệu đã bền vững trên thiết bị. Durability còn phụ thuộc msync(), fsync(), filesystem và hợp đồng lưu trữ.

## 8. Swap-in: nạp lại trang đã bị đưa ra bộ nhớ phụ

Khi áp lực RAM tăng, hệ điều hành có thể thu hồi một số trang. Trang anonymous đã thay đổi có thể được ghi ra swap; sau đó PTE có thể lưu thông tin để kernel tìm vị trí trang trong swap thay vì frame RAM hiện tại.

Nếu tiến trình truy cập lại trang đó:

1. MMU phát page fault vì trang không còn present.
2. Kernel nhận diện trạng thái swap entry.
3. Kernel tìm slot tương ứng và yêu cầu đọc dữ liệu từ swap.
4. Dữ liệu được nạp vào frame RAM.
5. Kernel cập nhật PTE và TLB.
6. Tiến trình tiếp tục.

Swap-in thường cần I/O nên có thể làm page fault chậm hơn nhiều so với demand-zero hoặc copy-on-write. Nếu hệ thống liên tục đưa trang ra swap rồi lại nạp vào vì working set lớn hơn RAM, nó có thể rơi vào **thrashing**: phần lớn thời gian dành cho paging thay vì công việc hữu ích.

Không phải mọi trang không present đều nằm trong swap. Một trang có thể được dựng lại từ file, cấp zero-fill, hoặc không có mapping hợp lệ.

## 9. Copy-on-write: page fault hợp lệ khi ghi

Copy-on-write (COW) cho phép nhiều mapping dùng chung một trang vật lý miễn là các bên chưa sửa đổi trang. Khi một tiến trình cần ghi, kernel tạo bản sao riêng rồi chuyển mapping của tiến trình đó sang bản sao.

Ví dụ kinh điển là fork() trên Unix-like systems:

1. Tiến trình cha gọi fork().
2. Tiến trình con nhận không gian địa chỉ logic tương tự cha.
3. Nhiều trang có thể được hai tiến trình cùng ánh xạ đến một frame vật lý và đánh dấu read-only để phát hiện lần ghi.
4. Khi một bên ghi, CPU phát protection page fault.
5. Kernel xác định mapping thuộc COW, cấp frame mới và sao chép nội dung.
6. Kernel cập nhật PTE của bên ghi thành writable/private; bên còn lại tiếp tục dùng trang cũ.

~~~mermaid
flowchart TD
    A["fork(): parent và child"] --> B["Cùng ánh xạ một frame"]
    B --> C["PTE read-only / COW"]
    C --> D["Child ghi vào trang"]
    D --> E["Protection page fault"]
    E --> F["Kernel cấp frame mới và copy dữ liệu"]
    F --> G["Child ánh xạ frame mới, writable"]
    B --> H["Parent vẫn dùng frame ban đầu"]
~~~

COW là một ví dụ quan trọng cho thấy protection fault không nhất thiết là access violation. Phần cứng chỉ biết thao tác ghi không được phép theo PTE hiện tại; kernel biết đây là mapping COW và có thể giải quyết hợp lệ.

### COW với MAP_PRIVATE

Một file mapping MAP_PRIVATE cũng có thể dùng COW. Ban đầu trang được đọc từ file và dùng chung qua page cache; khi tiến trình ghi, kernel tạo trang anonymous riêng cho tiến trình. Thay đổi không được ghi ngược vào file gốc qua mapping này.

## 10. Stack growth và guard page

Stack của thread thường tăng hoặc giảm theo quy ước kiến trúc. Kernel có thể cấp thêm trang khi truy cập chạm vùng mở rộng stack hợp lệ. Trang guard được đặt để phát hiện truy cập vượt quá giới hạn stack hoặc vùng bảo vệ.

Một page fault gần cuối stack có thể là:

- Fault hợp lệ để mở rộng stack trong giới hạn cho phép.
- Stack overflow nếu truy cập vượt guard region hoặc giới hạn tài nguyên.
- Truy cập sai con trỏ không liên quan đến stack growth.

Không phải mọi kiến trúc hoặc hệ điều hành đều mở rộng stack theo cùng một cách. Trên Linux, vùng stack được mô tả trong VMA và kernel áp dụng các giới hạn/heuristic để tránh nhầm một truy cập tùy ý rất xa với yêu cầu mở rộng stack hợp lệ.

## 11. Access violation: lỗi truy cập bộ nhớ

Access violation xảy ra khi một thao tác đọc, ghi hoặc thực thi không được phép. Những nguyên nhân thường gặp:

- **Invalid address:** con trỏ trỏ đến địa chỉ không được map.
- **Read-only violation:** ghi vào trang chỉ đọc và không phải COW.
- **Execute violation:** thực thi mã trên trang NX/no-execute.
- **User/supervisor violation:** user mode truy cập trang chỉ dành cho kernel.
- **Use-after-free:** chương trình tiếp tục dùng con trỏ sau khi vùng nhớ đã được giải phóng hoặc mapping đã bị thu hồi.
- **Buffer overrun:** truy cập vượt giới hạn đối tượng, có thể chạm vùng không map hoặc vùng khác không có quyền phù hợp.

Phần cứng chỉ phát hiện vi phạm ở cấp trang/quyền. Một lỗi logic như ghi vượt cuối mảng nhưng vẫn nằm trong cùng trang có thể không gây page fault; chương trình có thể làm hỏng dữ liệu âm thầm. Vì vậy, page protection không thay thế kiểm tra biên ở cấp đối tượng và công cụ phát hiện lỗi bộ nhớ.

### Ví dụ: ghi vào vùng chỉ đọc

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    char *p = mmap(NULL, (size_t)page_size,
                   PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS,
                   -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    p[0] = 'A';
    if (mprotect(p, (size_t)page_size, PROT_READ) != 0) {
        perror("mprotect");
        munmap(p, (size_t)page_size);
        return 1;
    }

    puts("Mapping is now read-only.");
    /* p[0] = 'B';  // bỏ comment để minh họa SIGSEGV */

    munmap(p, (size_t)page_size);
    return 0;
}
~~~

Sau mprotect(PROT_READ), mapping không còn quyền ghi. Nếu bỏ comment ở dòng ghi, chương trình thường nhận SIGSEGV trên Linux. Đây là ví dụ minh họa lỗi; hãy chạy trong tiến trình thử nghiệm vì process có thể bị kết thúc.

## 12. Từ page fault đến SIGSEGV, SIGBUS và exception của ứng dụng

Trên Linux, khi kernel không thể giải quyết fault trong không gian địa chỉ user, nó có thể gửi signal:

- **SIGSEGV:** truy cập địa chỉ không hợp lệ hoặc vi phạm quyền bảo vệ.
- **SIGBUS:** lỗi bus hoặc một số lỗi truy cập mapping file, chẳng hạn trang nằm ngoài kích thước file hiện hành.

Signal handler có thể được cài đặt để ghi log hoặc thực hiện một số hành động giới hạn, nhưng không nên cố tiếp tục chạy tùy tiện sau lỗi bộ nhớ nghiêm trọng. Dữ liệu và trạng thái chương trình có thể đã bị hỏng.

Trên Windows, lỗi truy cập bộ nhớ thường được biểu diễn thành exception như STATUS_ACCESS_VIOLATION (0xC0000005). Cơ chế báo lỗi khác nhau giữa hệ điều hành, nhưng nguyên nhân nền tảng vẫn thường là địa chỉ hoặc quyền truy cập không hợp lệ.

### Vì sao SIGSEGV không có nghĩa luôn là segmentation fault theo nghĩa phần cứng?

Tên SIGSEGV xuất phát từ segmentation violation, nhưng trên hệ thống phân trang hiện đại, signal có thể được gửi sau nhiều loại page fault khác nhau. Tên signal là giao diện của hệ điều hành; nó không nói rằng CPU nhất thiết đang dùng cơ chế segmentation cổ điển.

## 13. Major fault và minor fault trên Linux

Linux thường phân loại page fault theo việc có cần I/O để đưa dữ liệu vào RAM hay không:

- **Minor page fault:** kernel giải quyết fault mà không cần đọc dữ liệu từ thiết bị lưu trữ. Ví dụ có thể gồm cấp trang zero-fill, COW hoặc tìm thấy trang cần thiết trong page cache.
- **Major page fault:** cần I/O để nạp trang, ví dụ đọc trang từ file hoặc swap.

Tên gọi minor/major mô tả chi phí I/O theo cách thống kê của hệ điều hành, không phải mức độ nghiêm trọng của lỗi. Một minor fault vẫn có chi phí kernel và có thể ảnh hưởng latency; một major fault không nhất thiết luôn rất chậm nếu thiết bị hoặc dữ liệu có cache ở tầng khác, nhưng thường có khả năng chờ I/O đáng kể.

### Xem số liệu fault

getrusage() có thể cung cấp số minor và major faults của tiến trình:

~~~c
#include <sys/resource.h>
#include <stdio.h>

int main(void) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        perror("getrusage");
        return 1;
    }

    printf("minor faults: %ld\n", usage.ru_minflt);
    printf("major faults: %ld\n", usage.ru_majflt);
    return 0;
}
~~~

Các bộ đếm này thường là tích lũy từ khi tiến trình bắt đầu hoặc theo phạm vi được chọn; để đo một đoạn cụ thể, lấy mẫu trước và sau đoạn đó rồi tính chênh lệch. Cần kiểm tra tài liệu hệ điều hành vì cách hạch toán chi tiết có thể khác nhau.

## 14. Page fault trong user mode và kernel mode

Page fault có thể xảy ra khi CPU đang chạy mã user hoặc mã kernel. Hai tình huống có hậu quả khác nhau:

- **User-mode fault:** kernel thường kiểm tra VMA và có thể nạp trang hoặc gửi signal cho tiến trình.
- **Kernel-mode fault:** có thể là truy cập kernel hợp lệ đến vùng user memory chưa resident, hoặc lỗi nghiêm trọng do kernel dereference con trỏ sai.

Kernel thường có các đường xử lý đặc biệt cho thao tác copy dữ liệu giữa user space và kernel space, ví dụ copy_from_user()/copy_to_user() trên Linux. Các hàm này phải xử lý trường hợp con trỏ user không hợp lệ hoặc trang chưa sẵn sàng mà không để lỗi của ứng dụng làm sập kernel.

Nếu kernel truy cập địa chỉ kernel không hợp lệ ngoài các vùng được xử lý an toàn, hệ thống có thể phát sinh oops hoặc panic. Do đó, page fault không phải lúc nào cũng chỉ tác động đến tiến trình gây lỗi.

## 15. TLB, page table update và đồng bộ sau khi xử lý fault

Khi kernel cấp frame hoặc thay đổi quyền, nó cập nhật page table. Nhưng CPU có thể vẫn giữ bản dịch cũ trong TLB. Kernel cần bảo đảm bản dịch cache không làm truy cập tiếp theo dùng mapping hoặc quyền đã lỗi thời.

Các bước đồng bộ có thể gồm:

- Ghi PTE mới với thứ tự bộ nhớ phù hợp.
- Invalidate TLB entry liên quan trên CPU hiện tại.
- Phát TLB shootdown đến các CPU khác đang dùng cùng address space khi cần.
- Đồng bộ page-table update theo yêu cầu kiến trúc.
- Chỉ thu hồi frame sau khi chắc chắn không còn CPU hoặc thiết bị có thể truy cập mapping cũ.

Trong tiến trình đa luồng, nhiều CPU có thể cùng dùng một address space. Thay đổi page table vì vậy cần phối hợp với các CPU khác để tránh một luồng tiếp tục dùng bản dịch cũ sau khi quyền đã bị thu hồi.

Chi phí TLB shootdown có thể đáng kể nếu hệ thống thường xuyên thay đổi mapping trên nhiều CPU. Đây là một trong các lý do kernel cố gắng gom thay đổi page table và tránh cập nhật không cần thiết.

## 16. Page fault và hiệu năng

Một lần page fault thường đắt hơn truy cập RAM bình thường vì phải chuyển vào kernel, kiểm tra mapping, cập nhật page table và có thể chờ I/O. Chi phí phụ thuộc nguyên nhân:

| Loại fault | Công việc thường cần | Chi phí tương đối |
|---|---|---|
| Demand-zero | Cấp frame, zero-fill, cập nhật PTE | Có kernel overhead; thường không cần storage I/O |
| COW | Cấp frame, copy nội dung, cập nhật mapping | Phụ thuộc kích thước trang và chi phí copy |
| File-backed, page cache hit | Tìm trang cache và map vào tiến trình | Không cần đọc storage trong trường hợp cache hit |
| File-backed, cache miss | Đọc dữ liệu từ filesystem/storage | Có thể phải chờ I/O |
| Swap-in | Đọc trang từ swap và cập nhật mapping | Có thể có latency I/O cao |
| Protection violation | Kiểm tra quyền rồi báo lỗi | Tiến trình có thể bị dừng; không phục hồi mapping |

### Working set và thrashing

Working set là tập trang mà workload đang cần trong một khoảng thời gian. Nếu working set của các tiến trình vượt quá RAM khả dụng, hệ điều hành có thể liên tục reclaim và nạp lại trang. Khi đó major fault tăng, I/O tăng, throughput giảm và latency tăng.

Các cách giảm áp lực:

- Giảm số tiến trình hoặc mức concurrency.
- Giảm footprint bộ nhớ và tránh giữ dữ liệu không cần thiết.
- Tăng locality, truy cập dữ liệu theo cụm và tái sử dụng trang.
- Điều chỉnh giới hạn bộ nhớ hoặc cấp thêm RAM khi phù hợp.
- Xem xét huge pages cho workload có pattern thích hợp, nhưng không dùng như giải pháp chung cho mọi trường hợp.

## 17. Huge pages và kích thước trang

Kích thước trang ảnh hưởng số lượng PTE, TLB reach và chi phí quản lý mapping. Trang lớn có thể giảm số entry page table và tăng phạm vi địa chỉ được TLB bao phủ, nhưng cũng có thể gây lãng phí bộ nhớ nếu workload chỉ chạm một phần nhỏ của trang.

Huge pages có thể giảm áp lực TLB trong workload truy cập vùng nhớ lớn, liên tục. Tuy nhiên:

- Cấp phát trang lớn cần vùng RAM vật lý phù hợp hoặc cơ chế transparent huge pages.
- Copy-on-write trên trang lớn có thể tốn chi phí copy lớn hơn.
- Fragmentation và reclaim có thể phức tạp hơn.
- Không phải mọi mapping hoặc workload đều hưởng lợi.

Page fault vẫn xảy ra với huge pages nếu mapping chưa resident hoặc quyền truy cập vi phạm. Cơ chế phân trang nhiều cấp và cách xử lý phụ thuộc kiến trúc, kernel và cấu hình.

## 18. Chẩn đoán page fault trên Linux

### Xem bản đồ bộ nhớ tiến trình

~~~bash
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
~~~

maps liệt kê các vùng địa chỉ, quyền rwx, kiểu shared/private, offset và file backing. smaps cung cấp thêm thống kê như RSS, PSS, dirty pages và thông tin huge page cho từng vùng.

### Xem trạng thái bộ nhớ và fault

~~~bash
cat /proc/<pid>/status
cat /proc/<pid>/stat
~~~

status hiển thị các trường bộ nhớ dễ đọc như VmSize, VmRSS, VmData, VmStk và VmSwap nếu có. stat chứa các bộ đếm fault dạng số; khi phân tích tự động cần xử lý đúng định dạng trường comm có thể chứa dấu cách và dấu ngoặc.

### Dùng time và resource usage

~~~bash
/usr/bin/time -v ./program
~~~

Trên nhiều bản Linux, output có các trường Minor (reclaiming a frame) page faults và Major (requiring I/O) page faults. Đây là số tích lũy trong lần chạy, không chỉ ra trực tiếp dòng code gây fault.

### Dùng perf

~~~bash
perf stat -e page-faults,minor-faults,major-faults ./program
~~~

Sự kiện và quyền truy cập của perf phụ thuộc kernel, cấu hình PMU và policy bảo mật. Hãy kiểm tra các event được hỗ trợ trên máy đang dùng. Nếu cần xác định vị trí fault, có thể dùng profiling/tracing phù hợp, nhưng cần cân nhắc overhead.

### Xem log lỗi

~~~bash
dmesg | tail -n 50
journalctl -k -b
~~~

Kernel có thể ghi thông tin về OOM kill, lỗi thiết bị, page allocation failure hoặc fault nghiêm trọng. Không phải mọi page fault hợp lệ đều được ghi log; thiếu log không có nghĩa không có fault.

## 19. Ví dụ thực hành: quan sát demand paging

Đoạn chương trình sau cấp vùng anonymous memory và chạm một byte trong mỗi trang. Nó in số page fault trước và sau để minh họa cơ chế demand paging.

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <sys/resource.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static long minor_faults(void) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        perror("getrusage");
        exit(1);
    }
    return usage.ru_minflt;
}

int main(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        perror("sysconf");
        return 1;
    }
    size_t pages = 4096;
    size_t length = pages * (size_t)page_size;

    char *p = mmap(NULL, length, PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    long before = minor_faults();
    for (size_t i = 0; i < pages; ++i) {
        p[i * (size_t)page_size] = 1;
    }
    long after = minor_faults();

    printf("page size: %ld\n", page_size);
    printf("minor faults during touch: %ld\n", after - before);

    munmap(p, length);
    return 0;
}
~~~

Biên dịch và chạy:

~~~bash
cc -O0 -Wall -Wextra -o demand_fault demand_fault.c
./demand_fault
~~~

Số fault quan sát được có thể khác số trang vì kernel có thể cấp phát theo cụm, dùng huge pages, đã có mapping phụ trợ hoặc áp dụng tối ưu khác. Để thí nghiệm dễ diễn giải, chạy chương trình mới, giữ kích thước vùng nhớ vừa phải và ghi nhận page size, kernel, cấu hình huge pages cùng các bộ đếm trước/sau.

## 20. Những lỗi thường gặp khi đọc page fault

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi page fault đều là lỗi chương trình | Demand-zero, file-backed paging, swap-in và COW là các fault có thể phục hồi |
| TLB miss chính là page fault | TLB miss có thể được giải quyết bằng page-table walk mà không vào kernel |
| PTE not-present nghĩa địa chỉ chắc chắn không hợp lệ | Mapping có thể hợp lệ nhưng trang chưa resident hoặc có trạng thái swap/file |
| Ghi vào trang read-only luôn là access violation | Mapping COW có thể tạo protection fault hợp lệ rồi được kernel xử lý |
| SIGSEGV luôn có nghĩa CPU dùng segmentation | Signal là giao diện OS; nguyên nhân có thể là page protection hoặc mapping không hợp lệ |
| Minor fault không tốn thời gian | Vẫn có exception, kernel work và cập nhật page table/TLB |
| Major fault luôn là lỗi nghiêm trọng | Major mô tả việc cần I/O theo cách thống kê, không phải mức độ lỗi |
| Chạm một byte chắc chắn chỉ tạo một fault và một frame | Cấp phát theo cụm, page size, cache và huge pages có thể làm số liệu khác dự đoán |
| Tăng RAM giải quyết mọi SIGSEGV | SIGSEGV do con trỏ sai hoặc quyền không hợp lệ không được giải quyết bằng thêm RAM |
| Mọi lỗi bộ nhớ đều xuất hiện ngay tại dòng gây lỗi | Memory corruption có thể xảy ra trước đó và chỉ bị phát hiện khi truy cập vùng không hợp lệ về sau |

## 21. Quy trình điều tra access violation

Khi chương trình dừng vì lỗi truy cập bộ nhớ, hãy điều tra theo thứ tự:

1. **Thu thập thông tin:** signal/exception, địa chỉ fault, loại truy cập (read/write/execute), PID/TID và stack trace.
2. **Xác định vùng nhớ:** dùng debugger và /proc/<pid>/maps để xem địa chỉ nằm trong mapping nào.
3. **Kiểm tra quyền:** vùng có r, w, x tương ứng không; có mprotect() hoặc munmap() gần đó không?
4. **Kiểm tra vòng đời đối tượng:** con trỏ có bị free, hết scope hoặc invalidated không?
5. **Kiểm tra biên:** index, offset, kích thước buffer và phép tính pointer arithmetic có vượt giới hạn không?
6. **Kiểm tra concurrency:** một thread có thể giải phóng hoặc thay mapping trong lúc thread khác truy cập không?
7. **Phân biệt nguyên nhân:** null dereference, use-after-free, buffer overrun, stack overflow, file mapping lỗi hay COW?
8. **Tái hiện có kiểm soát:** dùng sanitizer, debugger hoặc test nhỏ để khoanh vùng; không dựa vào việc tăng RAM hoặc thay đổi ngẫu nhiên thời điểm chạy.

Các công cụ như AddressSanitizer, UndefinedBehaviorSanitizer, Valgrind hoặc debugger có thể phát hiện nhiều lỗi ở cấp đối tượng trước khi chúng gây page fault. Chúng bổ sung cho cơ chế bảo vệ trang của MMU.

## 22. Checklist phân tích một page fault

- [ ] Địa chỉ fault thuộc VMA/mapping hợp lệ nào?
- [ ] Thao tác là đọc, ghi hay thực thi?
- [ ] Trang đã present trong page table chưa?
- [ ] Đây là demand-zero, file-backed, swap-in, COW hay stack growth?
- [ ] Có cần storage I/O hay có thể giải quyết từ RAM/page cache?
- [ ] Quyền hiện tại có cho phép thao tác không?
- [ ] Nếu fault được phục hồi, PTE và TLB đã được cập nhật đồng bộ chưa?
- [ ] Nếu fault không phục hồi, tiến trình nhận SIGSEGV, SIGBUS hay exception tương ứng?
- [ ] Bộ đếm minor/major fault tăng như thế nào trong khoảng đo?
- [ ] Có dấu hiệu working set vượt RAM hoặc thrashing không?
- [ ] Lỗi là page-level protection hay lỗi logic ở cấp đối tượng/buffer?
- [ ] Có thể tái hiện bằng debugger hoặc sanitizer không?

## 23. Kết nối với bộ nhớ ảo và bảo vệ tiến trình

Page fault là điểm giao giữa phần cứng quản lý bộ nhớ và chính sách bộ nhớ của hệ điều hành. MMU kiểm tra mapping và quyền; CPU phát exception khi không thể tiếp tục; kernel dùng VMA, page table, filesystem, swap và allocator để quyết định cấp trang, nạp dữ liệu, sao chép COW hoặc từ chối truy cập.

Một fault hợp lệ có thể là chi phí bình thường của demand paging. Một protection fault có thể là bước cần thiết để thực hiện copy-on-write. Một access violation không phục hồi thường chỉ ra con trỏ sai, mapping đã bị thu hồi hoặc quyền truy cập không phù hợp. Hiểu rõ khác biệt này giúp phân biệt độ trễ do paging với lỗi bộ nhớ thực sự, đồng thời giải thích cách hệ điều hành bảo vệ không gian địa chỉ giữa các tiến trình.
