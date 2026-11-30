# Quyền đọc, ghi, thực thi và bảo vệ ở mức trang

## 1. Vì sao bộ nhớ cần quyền truy cập?

Một tiến trình có thể chứa mã máy, dữ liệu hằng, biến toàn cục, heap, stack và các vùng ánh xạ tệp. CPU cần biết vùng nào được phép đọc, ghi hoặc thực thi. Nếu một lỗi chương trình ghi đè mã lệnh, sửa dữ liệu chỉ đọc hoặc nhảy vào vùng dữ liệu không phải mã, hệ thống có thể bị hỏng hoặc bị khai thác.

Hệ điều hành và phần cứng phối hợp để đặt quyền truy cập cho các vùng bộ nhớ. Cơ chế phổ biến là **bảo vệ bộ nhớ theo trang (page-level memory protection)**: không gian địa chỉ ảo được chia thành các trang; mỗi ánh xạ trang mang thông tin về quyền và thuộc tính truy cập.

Ba quyền cơ bản thường được mô tả là:

- **Read (R):** cho phép đọc dữ liệu từ trang.
- **Write (W):** cho phép ghi hoặc sửa nội dung trang.
- **Execute (X):** cho phép CPU lấy và thực thi lệnh từ trang.

Trong thực tế, cách biểu diễn và kiểm tra quyền phụ thuộc kiến trúc CPU. Một số ISA có bit R/W/X riêng; kiến trúc khác biểu diễn quyền thực thi bằng bit cấm thực thi như NX. Ngoài R/W/X, hệ thống còn xét quyền user/supervisor, trạng thái trang, chế độ đặc quyền và các thuộc tính bảo vệ khác.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối bộ nhớ ảo, MMU, page table, tiến trình, hệ điều hành và bảo mật. Hiểu quyền trang giúp giải thích segmentation fault, page fault, ngăn thực thi dữ liệu và cách tiến trình được cô lập.

## 2. Địa chỉ ảo, trang và MMU

Mỗi tiến trình thường có không gian địa chỉ ảo riêng. CPU phát sinh địa chỉ ảo khi thực hiện lệnh load, store hoặc instruction fetch. **Memory Management Unit (MMU)** dịch địa chỉ ảo sang địa chỉ vật lý và kiểm tra quyền truy cập.

Không gian địa chỉ được chia thành các vùng có kích thước trang. Kích thước trang cơ sở thường là 4 KiB trên nhiều hệ thống, nhưng kiến trúc có thể hỗ trợ các kích thước khác và huge page.

~~~mermaid
flowchart TD
    CPU["CPU phát sinh địa chỉ ảo"]
    TLB["TLB: tra cứu bản dịch và quyền đã cache"]
    PT["Page table trong bộ nhớ"]
    MMU["MMU kiểm tra quyền và dịch địa chỉ"]
    RAM["Khung trang vật lý"]
    FAULT["Page fault / protection fault"]

    CPU --> TLB
    TLB -->|"Hit: có bản dịch"| MMU
    TLB -->|"Miss: đi page table"| PT
    PT --> MMU
    MMU -->|"Được phép"| RAM
    MMU -->|"Không hợp lệ hoặc bị cấm"| FAULT
~~~

MMU dùng các bảng trang (page tables) do kernel quản lý. Mỗi mục bảng trang (Page Table Entry, PTE) thường chứa:

- Số khung trang vật lý hoặc thông tin định vị trang.
- Trạng thái present/valid.
- Quyền đọc, ghi hoặc thực thi theo cách kiến trúc biểu diễn.
- Quyền user/supervisor hoặc mức đặc quyền.
- Các bit trạng thái như accessed và dirty.
- Một số thuộc tính cache, global, protection key hoặc thuộc tính kiến trúc khác.

TLB (Translation Lookaside Buffer) lưu cache các bản dịch địa chỉ và một phần quyền tương ứng. Khi quyền ánh xạ thay đổi, hệ thống phải bảo đảm bản dịch cũ trong TLB không tiếp tục được dùng sai; việc vô hiệu hóa TLB có thể cần phối hợp giữa nhiều lõi.

## 3. Quyền đọc, ghi và thực thi

Một vùng bộ nhớ thường được cấp một tập quyền. Bảng sau mô tả ý nghĩa ở mức khái niệm:

| Quyền | Thao tác được cho phép | Ví dụ |
|---|---|---|
| R | Đọc dữ liệu | Đọc hằng số, đọc biến |
| W | Ghi dữ liệu | Cập nhật biến, ghi buffer |
| X | Lấy và thực thi lệnh | CPU chạy mã máy tại vùng đó |

Một số tổ hợp thường gặp:

| Quyền | Cách sử dụng thường thấy |
|---|---|
| R-- | Hằng số hoặc dữ liệu chỉ đọc |
| RW- | Dữ liệu có thể thay đổi như heap và stack |
| R-X | Mã chương trình và thư viện |
| RWX | Vừa ghi vừa thực thi; thường cần tránh hoặc giới hạn rất chặt |

Dấu gạch ngang biểu thị quyền không được cấp trong cách viết minh họa. Đây là mô hình dễ hiểu, không phải cú pháp PTE thống nhất cho mọi CPU.

### 3.1. Đọc dữ liệu

Lệnh load yêu cầu đọc từ địa chỉ ảo. MMU kiểm tra ánh xạ có hợp lệ và chế độ hiện tại có quyền đọc hay không. Nếu trang không được phép truy cập, CPU phát sinh exception để kernel xử lý.

Trên một số kiến trúc, quyền đọc không được biểu diễn bằng một bit độc lập như bảng R/W/X khái niệm. Ví dụ, x86 thường dùng trạng thái present, user/supervisor và read/write; trang present về cơ bản có thể đọc được theo các quy tắc đặc quyền. Do đó, cần phân biệt mô hình quyền khái niệm với các bit thật trong PTE.

### 3.2. Ghi dữ liệu

Lệnh store yêu cầu ghi vào địa chỉ ảo. Nếu trang chỉ đọc, thao tác ghi có thể gây protection fault. Kernel có thể kết thúc tiến trình, gửi tín hiệu lỗi hoặc xử lý đặc biệt nếu trang được đánh dấu copy-on-write.

Quyền ghi đặc biệt quan trọng với trang dùng chung. Một thư viện có thể được nhiều tiến trình ánh xạ cùng lúc ở chế độ chỉ đọc; mỗi tiến trình không thể tùy ý sửa nội dung dùng chung đó.

### 3.3. Thực thi lệnh

Instruction fetch cũng là một truy cập bộ nhớ và phải tuân theo quyền thực thi. Nếu trang có dữ liệu nhưng bị cấm thực thi, CPU không được phép lấy lệnh từ đó.

Quyền X giúp ngăn chương trình thực thi mã từ những vùng chỉ dành cho dữ liệu. Trên nhiều kiến trúc, cơ chế này được triển khai bằng bit NX/XD (No Execute / Execute Disable) hoặc các thuộc tính tương đương.

## 4. Quyền user và supervisor

Quyền R/W/X chưa đủ để cô lập tiến trình. Hệ thống còn phải phân biệt truy cập từ chế độ người dùng (user mode) và chế độ đặc quyền (supervisor/kernel mode).

- **User mode:** mã ứng dụng chạy với quyền hạn hạn chế, chỉ được truy cập các trang được ánh xạ và cho phép ở mức người dùng.
- **Supervisor/kernel mode:** kernel chạy với quyền đặc quyền, có thể truy cập các vùng bộ nhớ phục vụ quản lý hệ thống theo quy tắc kiến trúc.

Một PTE thường có thuộc tính phân biệt trang chỉ dành cho kernel với trang user-accessible. Khi mã user truy cập trang kernel, MMU chặn truy cập và phát sinh exception.

~~~mermaid
flowchart TD
    U["Lệnh ở user mode"]
    K["Lệnh ở kernel / supervisor mode"]
    PTE["PTE: quyền và mức đặc quyền"]
    ALLOW["Cho phép truy cập"]
    DENY["Protection fault"]

    U --> PTE
    K --> PTE
    PTE -->|"Trang user-accessible và quyền phù hợp"| ALLOW
    PTE -->|"Trang kernel-only hoặc quyền không phù hợp"| DENY
~~~

Kernel thường có không gian địa chỉ riêng hoặc phần ánh xạ kernel được bảo vệ trong page table. Một số hệ thống ánh xạ một phần kernel trong không gian địa chỉ của tiến trình nhưng đặt quyền supervisor-only; một số cấu hình dùng kỹ thuật tách page table để giảm bề mặt tấn công. Chi tiết phụ thuộc hệ điều hành và kiến trúc.

## 5. Page Table Entry và cách phần cứng biểu diễn quyền

PTE là mục trong cấu trúc bảng trang mô tả cách một trang ảo được ánh xạ. Các bit chính xác khác nhau giữa ISA và chế độ paging.

| Thuộc tính khái niệm | Vai trò |
|---|---|
| Present / Valid | Ánh xạ hiện có và có thể được dùng theo trạng thái hiện tại |
| Read / Write | Kiểm soát đọc hoặc ghi theo kiến trúc |
| Execute / NX | Cho phép hoặc cấm instruction fetch |
| User / Supervisor | Phân biệt truy cập user với truy cập đặc quyền |
| Accessed | Ghi nhận trang đã được truy cập |
| Dirty | Ghi nhận trang đã bị ghi |
| Global | Cho phép một số bản dịch tồn tại qua thay đổi address space theo quy tắc kiến trúc |
| Protection key | Bổ sung cơ chế kiểm soát quyền ở một số kiến trúc |

Không phải mọi kiến trúc đều có tất cả các trường trên. Kernel thiết lập PTE thông qua các cơ chế đặc quyền; chương trình user không được tùy tiện sửa page table.

### 5.1. Ví dụ trên x86-64

Trong paging x86-64, các bit phổ biến gồm:

- P (Present): mục ánh xạ có hiệu lực.
- R/W: phân biệt quyền ghi với chỉ đọc.
- U/S: phân biệt user với supervisor.
- NX: khi được bật và CPU hỗ trợ NX, cấm thực thi từ trang.

x86 không dùng một bộ ba bit R/W/X đơn giản theo đúng cách viết trong bảng khái niệm. Khả năng ghi và truy cập ở user/supervisor còn phụ thuộc trạng thái điều khiển của CPU, chẳng hạn bit WP trong CR0 ảnh hưởng việc supervisor có phải tuân theo quyền read-only của trang hay không. Hệ điều hành hiện đại thường cấu hình cơ chế này để tăng bảo vệ kernel.

### 5.2. Ví dụ trên ARM và RISC-V

Trên AArch64, quyền truy cập được kết hợp từ các thuộc tính như AP (Access Permission), PXN/UXN hoặc XN để kiểm soát thực thi ở các mức đặc quyền. Cách đặt tên và ý nghĩa chi tiết phụ thuộc chế độ dịch địa chỉ.

Trên RISC-V, PTE có các bit R, W, X và U. R/W/X biểu thị quyền đọc, ghi và thực thi; U xác định trang user-accessible. Một số tổ hợp bit không hợp lệ theo đặc tả và được xử lý như page fault. Kernel phải tuân thủ quy tắc ISA khi tạo PTE.

Các ví dụ này cho thấy cùng một mục tiêu bảo vệ có thể được biểu diễn bằng các trường khác nhau. Khi đọc tài liệu CPU, cần dùng đúng manual của ISA và chế độ paging đang chạy.

## 6. NX/XD và nguyên tắc W^X

**NX (No Execute)** hoặc **XD (Execute Disable)** là cơ chế đánh dấu trang không được dùng để thực thi lệnh. Trên ARM có các thuộc tính XN tương tự.

Nếu một trang chứa dữ liệu đầu vào, buffer hoặc heap, hệ điều hành thường đặt trang đó không thực thi. Khi CPU cố fetch lệnh từ trang này, phần cứng tạo exception thay vì chạy dữ liệu như mã.

**W^X (Write XOR Execute)** là nguyên tắc thiết kế yêu cầu một vùng nhớ không đồng thời có quyền ghi và quyền thực thi. Một trang thường ở một trong hai trạng thái:

- Writable, non-executable (RW-): có thể tạo hoặc sửa dữ liệu/mã.
- Read-only, executable (R-X): có thể chạy mã nhưng không sửa nội dung.

Nguyên tắc này giảm nguy cơ kẻ tấn công ghi mã tùy ý vào buffer rồi thực thi trực tiếp từ đó. W^X là chính sách bảo vệ; hệ thống cần phối hợp quyền trang, loader, runtime và các cơ chế khác để thực thi nhất quán.

### 6.1. Just-in-time compilation

Một runtime JIT có thể cần tạo mã máy trong lúc chương trình chạy. Cách làm an toàn hơn là:

1. Cấp phát vùng nhớ có quyền đọc/ghi nhưng không thực thi.
2. Ghi mã máy đã sinh vào vùng đó.
3. Chuyển quyền vùng nhớ sang đọc/thực thi, bỏ quyền ghi.
4. Thực hiện các thao tác đồng bộ instruction cache cần thiết trên kiến trúc yêu cầu.
5. Nhảy đến mã sau khi đã hoàn tất chuyển quyền.

Không nên để vùng mã JIT ở trạng thái RWX lâu dài. Một số runtime dùng hai ánh xạ cho cùng backing memory hoặc cơ chế đặc biệt do hệ điều hành cung cấp; việc đó phải tuân thủ chính sách bảo mật của nền tảng.

## 7. Quyền trang trong các vùng của tiến trình

Một tiến trình thường có nhiều vùng với mục đích và quyền khác nhau:

| Vùng | Nội dung điển hình | Quyền thường gặp |
|---|---|---|
| Text segment | Lệnh máy | R-X |
| Read-only data | Hằng số, chuỗi literal | R-- |
| Data/BSS | Biến toàn cục có thể thay đổi | RW- |
| Heap | Cấp phát động | RW-, NX |
| Stack | Biến cục bộ và dữ liệu gọi hàm | RW-, NX |
| Shared library code | Mã thư viện dùng chung | R-X |
| Memory-mapped file | Phụ thuộc mục đích ánh xạ | R--, RW- hoặc quyền khác |

Các quyền trên là cấu hình thường gặp, không phải quy luật bất biến. Loader và hệ điều hành thiết lập mapping dựa trên ELF program headers, thuộc tính file, ABI và chính sách bảo mật.

### 7.1. ELF segments và section

Trong file thực thi ELF, program header mô tả các segment được loader ánh xạ vào không gian địa chỉ. Thuộc tính PF_R, PF_W và PF_X chỉ ra quyền đọc, ghi và thực thi mong muốn của segment. Section header phục vụ tổ chức và liên kết; loader chủ yếu dựa trên program headers khi nạp chương trình.

Ví dụ:

- Segment chứa mã thường là R-X.
- Segment chứa dữ liệu có thể thay đổi thường là RW-.
- Segment dữ liệu chỉ đọc có thể là R--.

Các segment được căn chỉnh theo yêu cầu trang. Nếu hai segment có quyền khác nhau nhưng nằm chung một trang do căn chỉnh, loader hoặc linker cần bố trí phù hợp để không vô tình cấp quyền rộng hơn mong muốn.

## 8. Page fault và protection fault

**Page fault** là exception xảy ra khi truy cập địa chỉ ảo không thể hoàn tất theo trạng thái ánh xạ hiện tại. Page fault không luôn đồng nghĩa chương trình có lỗi; kernel có thể xử lý hợp lệ rồi cho CPU thử lại lệnh.

Hai trường hợp quan trọng:

1. **Trang chưa hiện diện (not present):** địa chỉ thuộc vùng hợp lệ nhưng trang chưa được nạp vào RAM. Kernel có thể nạp trang từ file hoặc swap, cấp trang zero-fill, rồi cập nhật PTE.
2. **Vi phạm quyền (protection violation):** trang đã có ánh xạ nhưng thao tác hiện tại không được phép, ví dụ ghi vào trang chỉ đọc hoặc thực thi trang NX. Kernel thường từ chối, trừ khi đây là cơ chế có chủ đích như copy-on-write.

~~~mermaid
flowchart TD
    A["CPU truy cập địa chỉ ảo"]
    B{"Có ánh xạ hợp lệ?"}
    C{"Quyền có cho phép thao tác?"}
    D["Not-present fault"]
    E["Protection fault"]
    F["Kernel kiểm tra VMA và nguyên nhân"]
    G["Nạp trang / cấp trang / cập nhật PTE"]
    H["Từ chối, báo lỗi cho tiến trình"]
    I["Thử lại lệnh"]

    A --> B
    B -->|"Không"| D --> F
    B -->|"Có"| C
    C -->|"Không"| E --> F
    C -->|"Có"| I
    F -->|"Trường hợp hợp lệ"| G --> I
    F -->|"Truy cập trái phép"| H
~~~

Trên Linux, truy cập bộ nhớ user không hợp lệ thường khiến tiến trình nhận SIGSEGV; trên Windows, ứng dụng có thể nhận access violation. Thông báo lỗi cụ thể phụ thuộc hệ điều hành và loại fault.

## 9. Copy-on-write: trang chỉ đọc nhưng có thể ghi sau khi xử lý fault

Copy-on-write (CoW) là kỹ thuật cho phép nhiều mapping tạm thời chia sẻ cùng một trang vật lý. Khi cần ghi, hệ thống tạo bản sao riêng cho bên ghi.

Ví dụ khi một tiến trình gọi fork:

1. Tiến trình cha và con ban đầu có thể cùng tham chiếu các trang vật lý.
2. Các mapping private writable thường được đánh dấu read-only theo cơ chế CoW.
3. Nếu một tiến trình ghi vào trang, MMU phát sinh protection fault.
4. Kernel nhận ra đây là CoW fault hợp lệ, cấp một trang vật lý mới và sao chép nội dung.
5. Kernel cập nhật PTE của tiến trình ghi thành writable, trỏ tới bản sao mới.
6. Lệnh store được thử lại và ghi vào trang riêng.

~~~mermaid
flowchart TD
    P["Cha và con cùng tham chiếu trang A"]
    RO["PTE CoW: chỉ đọc tạm thời"]
    WRITE["Một tiến trình thử ghi"]
    FAULT["Protection fault"]
    COPY["Kernel cấp trang B và copy nội dung"]
    UPDATE["Cập nhật PTE của tiến trình ghi sang B, cho phép W"]
    DONE["Ghi vào trang B; tiến trình kia vẫn dùng A"]

    P --> RO --> WRITE --> FAULT --> COPY --> UPDATE --> DONE
~~~

Trang chỉ đọc trong PTE ở giai đoạn CoW không có nghĩa chương trình bị cấm ghi vĩnh viễn. Kernel dùng fault để phân biệt thao tác ghi hợp lệ cần tách trang với thao tác ghi trái phép thật sự.

CoW tiết kiệm bộ nhớ và thời gian khi fork vì các trang chỉ được sao chép nếu có ghi. Nếu tiến trình con chỉ đọc hoặc nhanh chóng exec chương trình khác, nhiều trang không cần sao chép.

## 10. Quyền bộ nhớ và lời gọi hệ thống mmap/mprotect

Trên hệ điều hành kiểu Unix, ứng dụng có thể yêu cầu ánh xạ bộ nhớ với quyền cụ thể qua mmap. Hàm mprotect thay đổi quyền của một vùng mapping đã tồn tại, trong phạm vi và điều kiện hệ điều hành cho phép.

Ví dụ Linux/POSIX-like minh họa cấp một trang đọc/ghi, ghi dữ liệu rồi chuyển thành chỉ đọc:

~~~c
#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>

int main(void) {
    long page_size = sysconf(_SC_PAGESIZE);
    if (page_size <= 0) {
        return 1;
    }

    void *p = mmap(NULL, (size_t)page_size,
                   PROT_READ | PROT_WRITE,
                   MAP_PRIVATE | MAP_ANONYMOUS,
                   -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    ((uint32_t *)p)[0] = 42;

    if (mprotect(p, (size_t)page_size, PROT_READ) != 0) {
        perror("mprotect");
        munmap(p, (size_t)page_size);
        return 1;
    }

    printf("%u\n", ((uint32_t *)p)[0]);

    munmap(p, (size_t)page_size);
    return 0;
}
~~~

Sau khi mprotect thành công, thao tác đọc vẫn được phép; thao tác ghi vào trang sẽ gây fault theo cơ chế hệ điều hành. Ví dụ dùng MAP_ANONYMOUS phổ biến trên Linux và một số Unix-like, nhưng không phải cờ được chuẩn POSIX bắt buộc trên mọi hệ thống.

Một số điểm cần lưu ý:

- Địa chỉ bắt đầu phải được căn chỉnh theo kích thước trang; độ dài xác định phạm vi và hệ điều hành áp dụng quyền cho các trang giao với phạm vi đó. Trên Linux, độ dài phải khác 0.
- Nếu vùng trải qua nhiều trang, thay đổi quyền có thể ảnh hưởng tất cả trang trong phạm vi.
- mprotect có thể thất bại nếu vùng mapping hoặc tổ hợp quyền không hợp lệ.
- Quyền thực thi có thể bị giới hạn bởi chính sách hệ thống, SELinux, seccomp hoặc cấu hình runtime.
- Thay đổi quyền có thể yêu cầu cập nhật page table và vô hiệu hóa TLB trên các lõi liên quan.

## 11. Quyền trang không phải quyền tệp

Quyền truy cập file và quyền trang bộ nhớ là hai lớp khác nhau.

- Quyền tệp (ví dụ mode bits của Unix) kiểm soát việc mở file và các thao tác filesystem.
- Quyền mapping kiểm soát cách tiến trình truy cập các trang sau khi file được ánh xạ vào không gian địa chỉ.
- Quyền trang là lớp bảo vệ phần cứng ở thời điểm CPU load, store hoặc fetch lệnh.

Một file có thể đọc được nhưng được ánh xạ chỉ đọc; một file có thể được mở đọc/ghi nhưng mapping cụ thể chỉ cho phép đọc. Ngược lại, file có thể đã được mở và ánh xạ, nhưng quyền mapping bị thay đổi bằng mprotect.

Với memory-mapped file, cờ chia sẻ như MAP_SHARED hoặc MAP_PRIVATE ảnh hưởng cách ghi được phản ánh vào backing file và cách các tiến trình nhìn thấy thay đổi. Chúng không thay thế quyền R/W/X của mapping.

## 12. Guard page, stack và bảo vệ vùng nhớ

Hệ điều hành có thể đặt một trang không được ánh xạ hoặc không có quyền truy cập ở cạnh vùng stack để phát hiện stack overflow. Trang đó gọi là **guard page**.

Khi stack tăng vượt giới hạn và chạm guard page, CPU phát sinh fault. Kernel có thể báo lỗi cho tiến trình hoặc mở rộng stack nếu đó là vùng stack động hợp lệ và đáp ứng điều kiện hệ điều hành.

Guard page cũng hữu ích quanh vùng heap hoặc buffer nhạy cảm để phát hiện truy cập vượt giới hạn. Nó không thay thế kiểm tra giới hạn trong chương trình, nhưng biến một số lỗi truy cập thành fault dễ phát hiện hơn.

Một số allocator đặt vùng không truy cập giữa các vùng cấp phát; sanitizer hoặc công cụ debug cũng có thể dùng vùng bảo vệ để phát hiện use-after-free và out-of-bounds.

## 13. ASLR và các lớp bảo vệ bổ sung

**Address Space Layout Randomization (ASLR)** làm thay đổi vị trí của một số vùng địa chỉ trong mỗi lần chạy hoặc lần tạo tiến trình, ví dụ vị trí stack, heap, thư viện dùng chung và vùng mapping. Mục tiêu là làm khó việc đoán địa chỉ chính xác để khai thác lỗi bộ nhớ.

ASLR bổ sung cho quyền trang:

- NX ngăn thực thi mã từ trang không được phép thực thi.
- W^X tránh vùng vừa ghi vừa thực thi.
- ASLR làm khó dự đoán vị trí vùng nhớ.
- Stack canary giúp phát hiện một số dạng ghi tràn stack.
- RELRO bảo vệ một số cấu trúc liên kết sau giai đoạn relocation.
- CFI hoặc các cơ chế kiểm soát luồng điều khiển giới hạn một số đích nhảy hợp lệ.

Không cơ chế đơn lẻ nào bảo đảm chương trình không thể bị khai thác. ASLR hiệu quả phụ thuộc entropy, chất lượng ngẫu nhiên và việc không để lộ địa chỉ. NX không ngăn mọi dạng khai thác; kẻ tấn công có thể tìm cách tái sử dụng mã đã có nếu chương trình còn lỗi.

## 14. Huge pages và độ hạt của bảo vệ

MMU thường hỗ trợ trang cơ sở và trang lớn (huge page). Trang lớn giảm số lượng mục page table và có thể cải thiện hiệu năng TLB cho vùng nhớ lớn, liên tục.

Tuy nhiên, quyền bảo vệ thường áp dụng cho toàn bộ trang được ánh xạ. Nếu hai vùng dữ liệu cần quyền khác nhau nhưng nằm chung một huge page, hệ thống có thể phải chia mapping hoặc chấp nhận độ hạt bảo vệ lớn hơn.

Ví dụ, trang 2 MiB chứa cả mã và dữ liệu sẽ khó áp dụng quyền R-X cho một phần và RW- cho phần còn lại nếu vẫn dùng cùng một mapping trang lớn. Kernel và loader phải bố trí hoặc tách mapping phù hợp để giữ chính sách bảo vệ.

Vì vậy, huge page là đánh đổi giữa hiệu năng dịch địa chỉ, bộ nhớ và độ hạt quản lý quyền.

## 15. TLB và thay đổi quyền truy cập

TLB cache kết quả dịch địa chỉ cùng các thuộc tính quyền. Nếu kernel thay đổi quyền PTE nhưng một lõi vẫn dùng entry TLB cũ, CPU có thể tiếp tục áp dụng quyền cũ trong một khoảng thời gian.

Do đó, khi thay đổi mapping hoặc quyền, kernel phải dùng các cơ chế đồng bộ thích hợp:

1. Cập nhật page table.
2. Vô hiệu hóa bản dịch TLB liên quan trên lõi hiện tại.
3. Nếu mapping được dùng trên lõi khác, gửi yêu cầu TLB shootdown hoặc cơ chế tương đương.
4. Bảo đảm các lõi không tiếp tục truy cập bằng quyền cũ trước khi thao tác được xem là hoàn tất.

TLB shootdown có chi phí, đặc biệt trên hệ thống nhiều lõi. Hệ điều hành cố gắng gom hoặc tối ưu các lần thay đổi mapping để giảm chi phí đồng bộ.

## 16. Chẩn đoán lỗi quyền truy cập bộ nhớ

Khi chương trình gặp segmentation fault hoặc access violation, có thể điều tra theo các câu hỏi:

1. Lệnh gây lỗi là load, store hay instruction fetch?
2. Địa chỉ ảo nào được truy cập?
3. Trang có mapping hợp lệ không?
4. Quyền hiện tại là R, W, X nào?
5. Truy cập xảy ra ở user hay supervisor mode?
6. Fault là not-present hay protection violation?
7. Vùng nhớ có liên quan đến CoW, stack growth, memory-mapped file hay JIT không?
8. Có lỗi use-after-free, out-of-bounds, con trỏ sai hoặc dữ liệu bị hỏng không?

Trên Linux, một số công cụ hữu ích:

~~~sh
cat /proc/<pid>/maps
cat /proc/<pid>/smaps
dmesg
~~~

Trong GDB:

~~~text
run
bt
info registers
x/i $pc
info proc mappings
~~~

**/proc/<pid>/maps** hiển thị các vùng mapping và ký hiệu quyền thường gặp như r, w, x, p hoặc s. **/proc/<pid>/smaps** cung cấp thêm thông tin chi tiết về từng vùng. Cần có quyền phù hợp để đọc thông tin của tiến trình khác.

Khi điều tra, cần phân biệt lỗi do quyền trang với lỗi logic ứng dụng. Ví dụ, ghi vào vùng chỉ đọc có thể là lỗi thiết kế; nhưng một CoW fault trong quá trình fork là hành vi hợp lệ được kernel xử lý.

## 17. Các lỗi thiết kế và hiểu lầm thường gặp

- **“Page fault luôn là lỗi nghiêm trọng.”** Demand paging và CoW có thể tạo page fault hợp lệ rồi được kernel xử lý.
- **“Trang chỉ đọc thì không bao giờ có thể ghi.”** CoW có thể dùng protection fault để cấp bản sao writable rồi thử lại lệnh.
- **“R/W/X được biểu diễn giống nhau trên mọi CPU.”** Cách mã hóa quyền phụ thuộc ISA; x86 dùng NX để cấm thực thi, còn RISC-V có bit R/W/X riêng.
- **“Quyền tệp quyết định hoàn toàn quyền truy cập bộ nhớ.”** Quyền file và quyền mapping là hai lớp kiểm soát khác nhau.
- **“NX đủ để bảo vệ chương trình.”** NX cần kết hợp W^X, ASLR, kiểm tra đầu vào, an toàn bộ nhớ và các cơ chế khác.
- **“Mỗi biến có một bộ quyền riêng.”** MMU thường kiểm soát theo trang; nhiều biến có thể nằm chung một trang.
- **“Thay đổi PTE là có hiệu lực ngay trên mọi lõi.”** TLB có thể giữ bản dịch cũ; kernel cần đồng bộ và vô hiệu hóa phù hợp.
- **“Huge page luôn tốt hơn.”** Trang lớn giảm áp lực TLB nhưng làm độ hạt quản lý quyền và bộ nhớ thô hơn.

## 18. Ghi nhớ

- MMU dịch địa chỉ ảo sang địa chỉ vật lý và kiểm tra quyền truy cập theo page table.
- Quyền R/W/X kiểm soát đọc dữ liệu, ghi dữ liệu và lấy lệnh để thực thi.
- PTE chứa địa chỉ khung trang cùng các bit trạng thái và quyền; cách biểu diễn khác nhau giữa x86, ARM và RISC-V.
- Quyền user/supervisor tách trang ứng dụng khỏi vùng chỉ dành cho kernel.
- NX/XD/XN cấm thực thi từ trang dữ liệu; W^X tránh trang đồng thời writable và executable.
- Page fault có thể do trang chưa hiện diện hoặc vi phạm quyền; kernel phân loại và xử lý theo nguyên nhân.
- Copy-on-write dùng protection fault có chủ đích để tạo bản sao trang khi có thao tác ghi.
- mmap và mprotect cho phép chương trình yêu cầu hoặc thay đổi quyền mapping trong giới hạn hệ điều hành.
- Guard page, ASLR, RELRO và các cơ chế khác bổ sung nhiều lớp bảo vệ.
- Thay đổi page table phải phối hợp TLB, kể cả các lõi khác đang dùng cùng mapping.
- Quyền được quản lý theo trang nên độ hạt bảo vệ phụ thuộc kích thước trang và cách bố trí mapping.


