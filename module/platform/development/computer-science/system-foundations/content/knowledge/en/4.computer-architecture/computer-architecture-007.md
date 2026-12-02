# Kiến trúc 32 bit, 64 bit: độ rộng dữ liệu và không gian địa chỉ

## 1. Ý nghĩa của kiến trúc 32 bit và 64 bit

Các thuật ngữ **32 bit** và **64 bit** thường dùng để mô tả kiến trúc bộ xử lý, môi trường thực thi hoặc mô hình dữ liệu của một chương trình. Chúng liên quan tới độ rộng thanh ghi, phép toán số nguyên, con trỏ và khả năng biểu diễn địa chỉ. Tuy nhiên, không nên hiểu rằng mọi thành phần của máy tính đều rộng đúng 32 hoặc 64 bit.

Khi nói một hệ thống là 64 bit, cần xác định đang nói tới lớp nào:

- **ISA (Instruction Set Architecture):** tập lệnh và trạng thái kiến trúc mà CPU cung cấp, gồm các thanh ghi, kiểu toán hạng và chế độ thực thi.
- **CPU implementation:** cách vi xử lý thực hiện lệnh, tổ chức ALU, pipeline, cache và các đơn vị xử lý.
- **Hệ điều hành:** kernel, driver, memory manager và ABI mà hệ điều hành hỗ trợ.
- **Application binary interface (ABI):** quy ước nhị phân giữa chương trình, compiler, thư viện và hệ điều hành, gồm kích thước kiểu dữ liệu, cách truyền tham số, alignment và layout cấu trúc.
- **Process/application:** chương trình được biên dịch và chạy theo ABI 32 bit hoặc 64 bit.

Một CPU 64 bit có thể chạy ứng dụng 32 bit nếu kiến trúc, hệ điều hành và thư viện tương thích hỗ trợ. Ngược lại, một hệ điều hành 32 bit thường không thể chạy trực tiếp binary 64 bit vì kernel và môi trường thực thi không cung cấp ABI cần thiết.

Để hiểu đúng khác biệt, cần tách riêng độ rộng dữ liệu, độ rộng địa chỉ ảo, địa chỉ vật lý và mô hình dữ liệu của ABI.

## 2. Bit, byte, word và độ rộng thanh ghi

### 2.1. Bit và byte

Bit là đơn vị thông tin cơ bản, có giá trị 0 hoặc 1. Một byte trong các nền tảng máy tính hiện đại thường gồm 8 bit. C chuẩn C biểu diễn số bit trong một byte bằng hằng `CHAR_BIT`; trên các nền tảng phổ biến, giá trị này là 8.

Một số nguyên 32 bit có thể biểu diễn \(2^{32}\) mẫu bit; số nguyên 64 bit có thể biểu diễn \(2^{64}\) mẫu bit. Với kiểu unsigned, các giá trị tương ứng bắt đầu từ 0. Với kiểu signed, miền giá trị phụ thuộc cách biểu diễn và chuẩn ngôn ngữ; các CPU hiện đại thường dùng two's complement.

### 2.2. Word size

**Word size** là độ rộng dữ liệu mà kiến trúc hoặc tài liệu CPU xem là đơn vị tự nhiên trong một số thao tác. Tuy nhiên, từ “word” không có một định nghĩa duy nhất cho mọi ISA. Có tài liệu dùng word để chỉ độ rộng thanh ghi tổng quát, có tài liệu dùng để chỉ đơn vị dữ liệu của một kiến trúc cụ thể.

Vì vậy, khi đọc thông số phần cứng, nên kiểm tra cụ thể:

- Độ rộng general-purpose register (GPR).
- Độ rộng toán hạng số nguyên mà ISA hỗ trợ.
- Độ rộng thanh ghi địa chỉ hoặc con trỏ theo ABI.
- Độ rộng bus dữ liệu và bus địa chỉ, nếu đang nói về thiết kế phần cứng.

Các độ rộng này có liên quan nhưng không nhất thiết bằng nhau.

### 2.3. Thanh ghi 32 bit và 64 bit

Thanh ghi là vùng lưu trữ rất nhỏ và nhanh bên trong CPU. Thanh ghi tổng quát giữ toán hạng, địa chỉ, kết quả trung gian hoặc giá trị mà lệnh cần xử lý.

Một thanh ghi 32 bit chứa 32 bit dữ liệu. Một thanh ghi 64 bit chứa 64 bit dữ liệu. Với phép toán unsigned, số bit quyết định miền giá trị có thể biểu diễn trong thanh ghi:

\[
0 \leq x \leq 2^n - 1
\]

Trong đó \(n\) là số bit. Với \(n=32\), giá trị lớn nhất là 4.294.967.295; với \(n=64\), giá trị lớn nhất là 18.446.744.073.709.551.615.

CPU 64 bit vẫn có thể thực hiện phép toán 8, 16 hoặc 32 bit. Ví dụ, x86-64 hỗ trợ nhiều dạng lệnh 8/16/32/64 bit. Do đó, “CPU 64 bit” không có nghĩa mọi phép toán đều phải xử lý 64 bit.

### 2.4. ALU và dữ liệu

ALU (Arithmetic Logic Unit) thực hiện các phép toán số học và logic. Kiến trúc 64 bit thường cung cấp các phép toán số nguyên 64 bit trực tiếp trong ISA. Tuy nhiên, độ rộng ALU vật lý, số cổng thực thi và cách chia nhỏ phép toán là chi tiết của từng vi kiến trúc.

Một CPU có thể thực hiện nhiều phép toán song song trên các đơn vị khác nhau. Vector/SIMD register còn có thể rộng 128, 256, 512 bit hoặc hơn, dù CPU được gọi là 64 bit. Đây là một lý do khác khiến không nên đồng nhất word size với mọi độ rộng dữ liệu trong chip.

## 3. Không gian địa chỉ: 32 bit và 64 bit

### 3.1. Địa chỉ byte

Trong mô hình bộ nhớ byte-addressable, mỗi địa chỉ trỏ tới một byte. Nếu có \(n\) bit địa chỉ và mọi mẫu bit đều được dùng làm địa chỉ byte, không gian địa chỉ lý thuyết là:

\[
2^n \text{ byte}
\]

Với 32 bit:

\[
2^{32} = 4.294.967.296 \text{ byte} = 4 \text{ GiB}
\]

Với 64 bit:

\[
2^{64} \text{ byte} = 16 \text{ EiB}
\]

Đây là giới hạn toán học của không gian địa chỉ byte với đúng số bit đó. Nó không nói rằng máy có từng ấy RAM, hoặc CPU và hệ điều hành thực sự triển khai toàn bộ các bit địa chỉ.

### 3.2. Không gian địa chỉ ảo của tiến trình

Mỗi process thường có **không gian địa chỉ ảo (virtual address space)** riêng. Chương trình dùng địa chỉ ảo; MMU và page table giúp ánh xạ địa chỉ đó tới trang vật lý hoặc vùng nhớ được quản lý theo cơ chế khác.

Không gian địa chỉ ảo 32 bit có tối đa \(2^{32}\) địa chỉ byte trong mô hình đơn giản, tương đương 4 GiB. Trên hệ điều hành thực tế, một phần không gian có thể dành cho kernel, vùng bảo vệ, thư viện hoặc mapping, nên ứng dụng không nhất thiết dùng được toàn bộ 4 GiB.

Với process 64 bit, không gian địa chỉ ảo có thể lớn hơn nhiều. Tuy nhiên, không phải hệ thống 64 bit nào cũng triển khai đủ 64 bit địa chỉ ảo.

### 3.3. 64 bit không có nghĩa CPU dùng đủ 64 bit địa chỉ ảo

Một kiến trúc có thể dùng con trỏ 64 bit trong ABI nhưng chỉ một phần số bit được phép dùng làm địa chỉ ảo hợp lệ. Các bit còn lại có thể phải tuân theo quy tắc canonical address hoặc được dành cho mở rộng trong tương lai.

Ví dụ, các thế hệ x86-64 phổ biến triển khai địa chỉ ảo 48 bit; một số nền tảng hỗ trợ chế độ 57 bit. AArch64 có nhiều cấu hình kích thước địa chỉ ảo tùy CPU, page granule và hệ điều hành. Những con số cụ thể phụ thuộc nền tảng và cấu hình khởi động.

Điều cần nhớ: **độ rộng con trỏ của ABI, số bit địa chỉ ảo được CPU triển khai và số bit địa chỉ vật lý là ba đại lượng khác nhau**.

### 3.4. Địa chỉ vật lý và dung lượng RAM

Địa chỉ vật lý dùng để xác định vị trí trong không gian bộ nhớ vật lý mà phần cứng quản lý. Số bit địa chỉ vật lý do CPU, memory controller, chipset và nền tảng quyết định.

Dung lượng RAM có thể nhỏ hơn rất nhiều giới hạn địa chỉ vật lý. Một CPU hỗ trợ địa chỉ vật lý rộng không có nghĩa bo mạch chủ, firmware, memory controller hoặc hệ điều hành hỗ trợ lắp lượng RAM tối đa tương ứng.

Cũng cần phân biệt:

- **Virtual address space:** phạm vi địa chỉ mà process nhìn thấy.
- **Physical address space:** phạm vi địa chỉ mà phần cứng dùng để định vị tài nguyên vật lý.
- **Installed RAM:** lượng RAM thực sự được lắp.
- **Usable RAM:** phần RAM hệ điều hành có thể sử dụng sau khi dành vùng cho firmware, thiết bị và các mục đích khác.

## 4. Phân biệt pointer width, virtual address width và physical address width

Ba đại lượng thường bị nhầm lẫn:

| Đại lượng | Ý nghĩa | Ví dụ thường gặp |
|---|---|---|
| Pointer width | Số bit của con trỏ trong ABI của chương trình | 32 bit hoặc 64 bit |
| Virtual address width | Số bit địa chỉ ảo hợp lệ mà CPU/OS triển khai | Có thể là 48 hoặc 57 bit trên một số x86-64 |
| Physical address width | Số bit địa chỉ vật lý mà nền tảng hỗ trợ | Thay đổi theo CPU và thế hệ phần cứng |

Một chương trình 64 bit thường có pointer 64 bit, nhưng không thể mặc định mọi bit trong con trỏ đều là bit địa chỉ vật lý. Con trỏ cũng có thể chứa hoặc tuân theo quy tắc kiến trúc, ABI, tagging hay capability trên một số nền tảng.

Một ví dụ khác là PAE trên một số hệ thống x86 32 bit. PAE mở rộng khả năng địa chỉ hóa bộ nhớ vật lý của hệ thống, cho phép kernel quản lý RAM vượt 4 GiB trên nền tảng hỗ trợ. Tuy vậy, một process 32 bit thông thường vẫn có không gian địa chỉ ảo bị giới hạn bởi con trỏ 32 bit và cách hệ điều hành chia vùng địa chỉ.

Vì vậy, có thể một máy cài nhiều hơn 4 GiB RAM nhưng một ứng dụng 32 bit riêng lẻ vẫn không thể ánh xạ một vùng liên tục lớn hơn giới hạn không gian địa chỉ của nó.

## 5. Paging và vai trò của MMU

### 5.1. Trang bộ nhớ

Hệ điều hành thường chia bộ nhớ ảo thành các **page** có kích thước cố định. Bộ nhớ vật lý được chia thành các **frame** tương ứng. Page table ánh xạ page ảo của process tới frame vật lý hoặc mô tả trạng thái chưa hiện diện, quyền truy cập và các thuộc tính khác.

Ví dụ, nếu page size là 4 KiB thì offset trong một page cần 12 bit vì:

\[
4 \text{ KiB} = 4096 = 2^{12} \text{ byte}
\]

Địa chỉ ảo được chia thành phần chỉ số trang và phần offset. Số cấp page table và số bit index phụ thuộc kiến trúc, page size và cấu hình địa chỉ.

### 5.2. Page table nhiều cấp

Không gian địa chỉ lớn khiến page table phẳng có thể rất tốn bộ nhớ. Nhiều kiến trúc dùng page table nhiều cấp để chỉ cấp phát cấu trúc cho những vùng địa chỉ đang được dùng.

Ví dụ khái quát:

    Virtual address
          |
          v
    Page table level 1
          |
          v
    Page table level 2
          |
          v
    Page table level N
          |
          v
    Physical frame + page offset

Đây là sơ đồ khái niệm; số cấp và tên các cấp không giống nhau giữa x86, ARM và các kiến trúc khác.

### 5.3. TLB

Translation Lookaside Buffer (TLB) lưu cache các phép dịch địa chỉ ảo sang địa chỉ vật lý gần đây. Nếu TLB hit, CPU có thể dùng kết quả dịch nhanh mà không phải đi qua toàn bộ page table. Nếu TLB miss, phần cứng hoặc hệ điều hành phải thực hiện quy trình page-table walk/translation tương ứng.

Không gian địa chỉ lớn và số lượng mapping lớn có thể làm tăng áp lực lên TLB/page table, nhưng hiệu năng thực tế phụ thuộc locality, page size, số process và thiết kế CPU. Khi TLB miss, MMU thường thực hiện page-table walk; nếu mapping không hiện diện hoặc quyền truy cập không phù hợp, CPU phát sinh page fault để hệ điều hành xử lý. Không thể kết luận mọi chương trình 64 bit sẽ chậm hơn chỉ vì pointer rộng hơn.

## 6. Mô hình dữ liệu của ABI: ILP32, LP64 và LLP64

### 6.1. Vì sao cần data model?

ISA xác định những gì CPU có thể thực thi; ABI xác định cách compiler biểu diễn kiểu dữ liệu và giao tiếp nhị phân. Hai hệ thống cùng là 64 bit có thể có kích thước kiểu `long` khác nhau.

Ba mô hình thường gặp:

| Data model | `int` | `long` | `long long` | Pointer |
|---|---:|---:|---:|---:|
| ILP32 | 32 bit | 32 bit | Ít nhất 64 bit | 32 bit |
| LP64 | 32 bit | 64 bit | Ít nhất 64 bit | 64 bit |
| LLP64 | 32 bit | 32 bit | Ít nhất 64 bit | 64 bit |

Tên gọi biểu thị các kiểu có kích thước tương ứng với mô hình: I là int, L là long, P là pointer. Bảng thể hiện các ABI phổ biến, không thay thế tài liệu ABI cụ thể.

### 6.2. LP64

LP64 thường gặp trên Unix-like 64 bit như Linux và macOS:

- `int` thường 32 bit.
- `long` 64 bit.
- Con trỏ 64 bit.
- `long long` ít nhất 64 bit và thường 64 bit.

Điều này có nghĩa chương trình dùng `long` để lưu một giá trị 32 bit cố định có thể thay đổi layout khi chuyển từ ILP32 sang LP64.

### 6.3. LLP64

LLP64 thường gặp trên Windows 64 bit:

- `int` 32 bit.
- `long` vẫn 32 bit.
- `long long` 64 bit.
- Con trỏ 64 bit.

Vì vậy, không được giả định `sizeof(long) == sizeof(void *)` chỉ vì chương trình đang chạy trên hệ điều hành 64 bit. Đây là nguồn lỗi portability khi chuyển mã giữa Windows và Unix-like.

### 6.4. size_t, ptrdiff_t và kiểu cố định độ rộng

`size_t` là kiểu unsigned dùng để biểu diễn kích thước đối tượng và kết quả `sizeof`. `ptrdiff_t` là kiểu signed dùng cho hiệu giữa một số con trỏ trong cùng đối tượng mảng theo quy tắc ngôn ngữ. Trên các ABI 64 bit phổ biến, hai kiểu này thường rộng 64 bit; trên ILP32 thường 32 bit.

Khi cần kiểu có độ rộng xác định cho file format, giao thức mạng hoặc dữ liệu nhị phân, dùng các kiểu như `uint32_t`, `int32_t`, `uint64_t` từ `<stdint.h>` khi implementation cung cấp chúng. Không dùng `long` chỉ vì nghĩ rằng nó luôn 64 bit.

## 7. Độ rộng con trỏ ảnh hưởng tới chương trình thế nào?

### 7.1. Kích thước con trỏ

Trên ABI 32 bit phổ biến, một con trỏ thường chiếm 4 byte. Trên ABI 64 bit phổ biến, con trỏ thường chiếm 8 byte. Do đó:

- Mảng một triệu con trỏ có thể tăng khoảng 3,8 MiB khi mỗi con trỏ tăng từ 4 lên 8 byte (tăng 4.000.000 byte).
- Cấu trúc chứa nhiều pointer có thể lớn hơn.
- Pointer-heavy data structure có thể dùng nhiều RAM và cache hơn.
- Một số layout struct thay đổi do alignment và padding.

Ví dụ, linked list, cây, hash table hoặc object graph có rất nhiều pointer có thể chịu tác động rõ hơn một mảng số nguyên thuần.

### 7.2. Alignment và padding

Compiler có thể chèn padding giữa các trường hoặc ở cuối struct để đáp ứng alignment. Khi pointer tăng kích thước, vị trí và kích thước cấu trúc có thể thay đổi.

~~~c
#include <stdint.h>

struct record {
    uint8_t kind;
    void *next;
    uint32_t length;
};
~~~

Kích thước `struct record` không chỉ là tổng kích thước các trường. Nó còn phụ thuộc alignment của pointer, alignment của kiểu số và quy tắc ABI. Không nên serialize trực tiếp bytes của một struct có pointer hoặc padding sang file/network rồi mong mọi kiến trúc đọc giống nhau.

### 7.3. Bộ nhớ cache

Cache line có kích thước phụ thuộc CPU. Khi con trỏ và cấu trúc lớn hơn, số đối tượng có thể chứa trong một cache line giảm. Điều này có thể làm tăng cache miss trong workload pointer-heavy.

Tuy nhiên, 64 bit cũng có thể đem lại lợi ích: nhiều thanh ghi hơn trên một số ISA, ít thao tác ghép số nguyên lớn, không gian địa chỉ rộng hơn và khả năng dùng bộ nhớ lớn trực tiếp. Cần đo workload thay vì kết luận từ kích thước pointer riêng lẻ.

## 8. Tác động tới hiệu năng

### 8.1. 64 bit không tự động nhanh gấp đôi

Chuyển từ 32 bit sang 64 bit không làm mọi chương trình nhanh gấp đôi. Tốc độ phụ thuộc:

- Tỷ lệ phép toán 64 bit trong workload.
- Số lượng và loại thanh ghi của ISA.
- Compiler và tối ưu hóa.
- Cache, TLB và memory bandwidth.
- Kích thước working set.
- Thư viện và ABI.
- Hệ điều hành, driver và thiết bị.

Một workload xử lý số nguyên 64 bit hoặc cần nhiều thanh ghi có thể hưởng lợi. Một workload chứa hàng triệu pointer và cấu trúc nhỏ có thể tăng footprint bộ nhớ, gây áp lực cache.

### 8.2. Số thanh ghi và ISA

x86-64 bổ sung các thanh ghi general-purpose 64 bit và tăng số lượng GPR so với x86 32 bit. Điều này có thể giúp compiler giữ nhiều giá trị trong thanh ghi, giảm spill ra stack trong một số workload.

AArch64 cũng có bộ thanh ghi tổng quát và tập lệnh riêng cho chế độ 64 bit. Chi tiết số thanh ghi và quy tắc ABI khác x86-64.

Lợi ích không chỉ đến từ việc thanh ghi rộng gấp đôi; nó còn đến từ những thay đổi trong ISA, calling convention và khả năng tối ưu của compiler.

### 8.3. Memory footprint và cache pressure

Với pointer-heavy application, chuyển pointer từ 4 lên 8 byte có thể làm tăng:

- Dung lượng mảng pointer.
- Kích thước node của linked list/tree.
- Kích thước bảng hash có pointer.
- Số page cần ánh xạ.
- Áp lực lên cache và TLB.

Nếu ứng dụng dùng mảng dữ liệu liên tục, compact representation hoặc offset 32 bit trong một arena có giới hạn phù hợp, có thể giảm footprint. Tuy nhiên, các kỹ thuật nén pointer/offset cần kiểm tra phạm vi, alignment, overflow và lifetime; không được đánh đổi tính đúng đắn lấy vài byte.

### 8.4. Khi nào 32 bit vẫn có ích?

Một môi trường 32 bit có thể phù hợp với thiết bị nhúng, firmware hoặc ứng dụng có giới hạn RAM, không cần không gian địa chỉ lớn và có hệ sinh thái thư viện tương thích. Một số thiết bị nhỏ dùng CPU 32 bit vì chi phí, điện năng hoặc yêu cầu sản phẩm.

Tuy nhiên, quyết định còn phụ thuộc hỗ trợ bảo mật, vòng đời phần cứng, toolchain, driver và khả năng duy trì phần mềm. Không nên chọn 32 bit chỉ vì binary hoặc pointer nhỏ hơn nếu hệ thống cần RAM lớn hoặc thư viện hiện đại không còn hỗ trợ.

## 9. Tương thích giữa 32 bit và 64 bit

### 9.1. CPU 64 bit chạy chương trình 32 bit

Một số kiến trúc cung cấp chế độ tương thích để CPU 64 bit thực thi mã 32 bit. Hệ điều hành cũng phải hỗ trợ ABI tương ứng và cung cấp thư viện 32 bit cần thiết.

Trên x86-64, CPU có các chế độ thực thi khác nhau, gồm long mode và compatibility mode cho một số mã 32 bit. Trên ARM, khả năng chạy AArch32 phụ thuộc thế hệ CPU và hỗ trợ của hệ điều hành; không phải mọi CPU AArch64 đều còn hỗ trợ AArch32.

### 9.2. Kernel 64 bit và process 32 bit

Một hệ điều hành 64 bit có thể chạy process 32 bit qua compatibility layer nếu được cấu hình và cài thư viện phù hợp. Process 32 bit vẫn có pointer và ABI 32 bit, nên không tự động có không gian địa chỉ 64 bit chỉ vì kernel là 64 bit.

Ngược lại, một process 64 bit thường cần kernel và runtime hỗ trợ chế độ 64 bit. Một hệ điều hành 32 bit thông thường không cung cấp môi trường đó.

### 9.3. Dữ liệu giữa process 32 bit và 64 bit

Khi hai process khác ABI trao đổi dữ liệu qua file, socket, shared memory hoặc IPC, không nên gửi raw struct chứa pointer. Layout, kích thước kiểu và alignment có thể khác nhau.

Dùng protocol có trường độ rộng xác định, byte order rõ ràng và version. Nếu shared memory dùng chung giữa hai ABI, cần thiết kế layout độc lập ABI, thường dùng fixed-width integer và offset tương đối thay cho pointer tuyệt đối.

## 10. Những lỗi lập trình khi chuyển từ 32 bit sang 64 bit

### 10.1. Cắt cụt pointer

Nếu ép con trỏ 64 bit vào biến 32 bit, các bit cao có thể bị mất. Khi chuyển ngược lại thành pointer, địa chỉ có thể sai.

~~~c
#include <stdint.h>

void *object = (void *)0; /* chỉ minh họa kiểu con trỏ */
uintptr_t raw = (uintptr_t)object;

/* Không được lưu pointer 64 bit bằng cách ép xuống uint32_t. */
uint32_t truncated = (uint32_t)raw;
~~~

Ví dụ minh họa thao tác cắt cụt; chương trình thực tế không nên làm điều này. Nếu cần lưu handle, dùng ID hoặc offset có định nghĩa rõ thay vì cắt địa chỉ pointer.

### 10.2. Giả định long bằng pointer

Code cũ đôi khi dùng `long` để chứa pointer hoặc địa chỉ. Cách này có thể hoạt động trên LP64 nhưng sai trên LLP64 vì `long` vẫn 32 bit. Dùng kiểu phù hợp với mục đích và API, chẳng hạn `uintptr_t` khi implementation cung cấp và khi thực sự cần chuyển pointer sang integer; tốt hơn là tránh lưu pointer dưới dạng số nếu không cần.

### 10.3. Format string sai

Kích thước kiểu thay đổi có thể khiến format specifier cũ không còn đúng. Ví dụ, `size_t` nên in bằng `%zu`, pointer dùng `%p`, còn kiểu fixed-width nên dùng macro format trong `<inttypes.h>` như `PRIu64`.

~~~c
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>

int main(void) {
    size_t count = 123;
    uint64_t total = 5000000000ULL;

    printf("count=%zu\n", count);
    printf("total=%" PRIu64 "\n", total);
    return 0;
}
~~~

Không dùng `%lu` cho mọi kiểu số lớn hoặc `%x` để in pointer. Mismatch giữa format specifier và kiểu đối số có thể gây hành vi không xác định.

### 10.4. Tràn số trong phép tính kích thước

Khi tính kích thước mảng, cần kiểm tra phép nhân trước khi cấp phát. Chuyển sang 64 bit có thể làm giới hạn lớn hơn, nhưng không loại bỏ integer overflow. Một phép nhân trên `size_t` vẫn có thể overflow nếu dữ liệu đầu vào đủ lớn.

~~~c
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>

void *allocate_items(size_t count, size_t item_size) {
    if (item_size != 0 && count > SIZE_MAX / item_size) {
        return NULL;
    }

    return malloc(count * item_size);
}
~~~

Kiểm tra này ngăn phép nhân vượt miền của `size_t`. Ứng dụng vẫn cần giới hạn nghiệp vụ và xử lý lỗi cấp phát.

## 11. Kiểu dữ liệu cố định và thiết kế dữ liệu portable

### 11.1. Dùng fixed-width integer cho giao thức

Nếu file format hoặc protocol quy định trường 32 bit, dùng `uint32_t` hoặc encoding 4 byte rõ ràng. Không dùng `int`, `long` hoặc `size_t` cho trường trên wire nếu kích thước của chúng không được chuẩn giao thức cố định.

Ví dụ, trường length 32 bit trong packet phải được đọc theo byte order đã quy định, kiểm tra giới hạn và chuyển sang `size_t` sau khi xác minh giá trị phù hợp với nền tảng.

### 11.2. Không serialize raw struct

Một struct có thể chứa:

- Padding không được khởi tạo.
- Pointer chỉ có nghĩa trong process hiện tại.
- Kiểu `long` hoặc `size_t` khác kích thước giữa ABI.
- Alignment khác nhau giữa compiler/architecture.
- Biểu diễn phụ thuộc endian.

Vì vậy, ghi nguyên bytes của struct xuống đĩa hoặc gửi qua mạng thường không portable và có thể làm lộ dữ liệu padding. Hãy serialize từng trường theo định dạng đã định nghĩa.

### 11.3. Offset thay cho pointer trong shared memory

Nếu hai process ánh xạ cùng vùng shared memory tại địa chỉ ảo khác nhau, pointer tuyệt đối của process A không nhất thiết hợp lệ ở process B. Có thể lưu offset tính từ đầu mapping:

~~~c
#include <stddef.h>
#include <stdint.h>

struct shared_header {
    uint64_t data_offset;
    uint64_t data_length;
};

unsigned char *get_shared_data(void *mapping_base,
                               size_t mapping_size,
                               const struct shared_header *header) {
    if (mapping_base == NULL || header == NULL ||
        header->data_offset > mapping_size ||
        header->data_length > mapping_size - (size_t)header->data_offset) {
        return NULL;
    }

    return (unsigned char *)mapping_base + (size_t)header->data_offset;
}
~~~

Ví dụ kiểm tra offset và length trước khi tính địa chỉ; trong hệ thống thực tế còn cần xác minh offset phù hợp alignment của kiểu dữ liệu được truy cập. Offset là dữ liệu tương đối có thể dùng giữa các process; pointer vẫn được tính lại cục bộ trong từng process.

## 12. 32 bit và 64 bit trong bảo mật hệ thống

### 12.1. Không gian địa chỉ và ASLR

Không gian địa chỉ lớn hơn có thể cung cấp nhiều vị trí ngẫu nhiên hơn cho ASLR (Address Space Layout Randomization), làm khó việc đoán địa chỉ mapping. Tuy nhiên, hiệu quả phụ thuộc số bit thực sự được triển khai, entropy, cách nạp module và việc chương trình có làm lộ địa chỉ hay không.

64 bit không tự động làm chương trình an toàn. Buffer overflow, use-after-free, integer overflow và lỗi logic vẫn có thể xảy ra.

### 12.2. Pointer truncation và integer overflow

Việc cắt cụt pointer hoặc tính sai offset có thể dẫn tới truy cập sai vùng nhớ. Một chương trình 64 bit vẫn cần kiểm tra bounds, lifetime, signedness và phép tính kích thước.

Đừng giả định mở rộng từ 32 lên 64 bit sẽ tự sửa lỗi số nguyên. Một số biểu thức có thể vẫn được tính trong kiểu 32 bit trước khi gán vào biến 64 bit, tùy kiểu của toán hạng và quy tắc promotion.

### 12.3. Tính tương thích và bề mặt tấn công

Hỗ trợ nhiều ABI có thể yêu cầu nhiều thư viện, parser và đường code khác nhau. Các thành phần 32 bit cũ có thể thiếu bản vá hoặc phụ thuộc thư viện không còn được duy trì. Khi giữ compatibility layer, cần theo dõi vòng đời, nguồn cập nhật và chính sách bảo mật của từng thành phần.

## 13. Đo kích thước kiểu dữ liệu trên hệ thống thực tế

Không nên đoán data model chỉ từ tên hệ điều hành. Có thể viết chương trình nhỏ để quan sát kích thước các kiểu mà compiler hiện tại sử dụng:

~~~c
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>
#include <limits.h>

int main(void) {
    printf("CHAR_BIT       = %d\n", CHAR_BIT);
    printf("sizeof(char)   = %zu\n", sizeof(char));
    printf("sizeof(short)  = %zu\n", sizeof(short));
    printf("sizeof(int)    = %zu\n", sizeof(int));
    printf("sizeof(long)   = %zu\n", sizeof(long));
    printf("sizeof(llong)  = %zu\n", sizeof(long long));
    printf("sizeof(void*)  = %zu\n", sizeof(void *));
    printf("sizeof(size_t) = %zu\n", sizeof(size_t));
    printf("sizeof(ptrdiff_t) = %zu\n", sizeof(ptrdiff_t));

#if defined(UINTPTR_MAX)
    printf("sizeof(uintptr_t) = %zu\n", sizeof(uintptr_t));
#endif

    return 0;
}
~~~

`sizeof` trả kích thước theo byte của kiểu trong ABI đang biên dịch. Kết quả không nói CPU có bao nhiêu bit địa chỉ vật lý, cũng không cho biết lượng RAM đã lắp.

Nếu có toolchain hỗ trợ cross-compile, có thể biên dịch cùng mã nguồn cho target 32 bit và 64 bit rồi so sánh kết quả. Cần bảo đảm đã cài header, runtime và thư viện của target; chỉ thêm một cờ compiler không đảm bảo môi trường 32 bit hoàn chỉnh.

## 14. Ví dụ thực tế: chọn kiểu dữ liệu cho ứng dụng

Giả sử ứng dụng quản lý tệp lớn, có các trường:

- Kích thước tệp: có thể vượt 4 GiB.
- Offset trong tệp: có thể lớn hơn giới hạn 32 bit.
- Mã loại tệp: chỉ cần một số nguyên nhỏ.
- Số lượng phần tử trong một mảng: dùng `size_t` để phù hợp kích thước đối tượng trong process.

Một thiết kế hợp lý:

~~~c
#include <stdint.h>
#include <stddef.h>

struct file_record {
    uint32_t format_version;
    uint32_t file_type;
    uint64_t file_size_bytes;
    uint64_t file_offset_bytes;
};

struct in_memory_index {
    size_t entry_count;
    void *entries;
};
~~~

`file_record` có thể là một phần của định dạng dữ liệu nếu encoding và byte order được serialize rõ ràng; không nên ghi raw struct trực tiếp vì padding và endian. `in_memory_index` chỉ dành cho process hiện tại, vì nó chứa `size_t` và pointer phụ thuộc ABI.

Sự tách biệt này giúp dữ liệu bền vững/trao đổi giữa hệ thống có định dạng cố định, trong khi cấu trúc runtime dùng kiểu phù hợp với process đang chạy.

## 15. Những nhầm lẫn thường gặp

**“CPU 64 bit có nghĩa mọi thanh ghi đều 64 bit.”** Không. CPU có nhiều loại thanh ghi với độ rộng khác nhau, bao gồm thanh ghi vector rộng hơn 64 bit.

**“64 bit nghĩa là dùng được 16 EiB RAM.”** Không. Đây là giới hạn lý thuyết của 64 bit địa chỉ byte; địa chỉ ảo, địa chỉ vật lý, phần cứng và hệ điều hành thực tế giới hạn thấp hơn nhiều.

**“Pointer 64 bit nghĩa có 64 bit địa chỉ ảo hợp lệ.”** Không nhất thiết. Một phần bit có thể không được triển khai hoặc phải tuân theo quy tắc kiến trúc.

**“Máy có hơn 4 GiB RAM thì mọi ứng dụng 32 bit dùng được hết.”** Không. PAE có thể mở rộng địa chỉ vật lý của hệ thống hỗ trợ, nhưng từng process 32 bit vẫn có giới hạn không gian địa chỉ riêng.

**“Hệ điều hành 64 bit làm ứng dụng 32 bit thành 64 bit.”** Không. Process vẫn chạy theo ABI 32 bit nếu binary của nó là 32 bit.

**“long luôn bằng pointer.”** Không. LP64 và LLP64 có quy tắc khác nhau; Windows 64 bit thường dùng LLP64.

**“Chuyển sang 64 bit luôn nhanh hơn.”** Không. Lợi ích phụ thuộc workload, ISA, compiler, cache và memory footprint.

**“Struct có thể gửi nguyên bytes qua mạng.”** Không nên. Padding, endian, pointer và kích thước kiểu có thể khác nhau. Hãy dùng serialization có định dạng rõ.

## 16. Kết nối với nền tảng hệ thống máy tính

Kiến trúc 32 bit và 64 bit kết nối các lớp phần cứng và phần mềm:

- **Biểu diễn dữ liệu:** số bit quyết định miền giá trị, phép toán và nguy cơ tràn số.
- **CPU và ISA:** thanh ghi, ALU, chế độ thực thi và tập lệnh xác định cách chương trình xử lý dữ liệu.
- **Bộ nhớ ảo:** pointer width, virtual address width, page table và TLB quyết định cách process nhìn thấy bộ nhớ.
- **Hệ điều hành:** kernel, driver, PAE, paging và compatibility layer quản lý tài nguyên và binary.
- **Compiler và ABI:** data model ILP32/LP64/LLP64, calling convention, alignment và layout struct ảnh hưởng khả năng tương thích.
- **Lưu trữ và mạng:** file format/protocol cần kiểu fixed-width, endian và serialization rõ ràng.
- **Bảo mật:** ASLR, pointer truncation, integer overflow và tương thích thư viện ảnh hưởng độ an toàn của chương trình.

Khi đánh giá một hệ thống 32 bit hoặc 64 bit, hãy xác định ISA, ABI, kích thước pointer, số bit địa chỉ ảo và vật lý, lượng RAM thực tế, cùng workload của ứng dụng. Những thông tin đó mới cho biết hệ thống có thể xử lý dữ liệu lớn đến đâu, dùng bộ nhớ ra sao và cần điều chỉnh phần mềm như thế nào.

