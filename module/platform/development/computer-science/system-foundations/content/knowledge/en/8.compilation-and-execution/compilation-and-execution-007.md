# ABI, bố trí dữ liệu và tương thích giữa các thành phần đã biên dịch

## Vì sao hai chương trình đã biên dịch vẫn có thể không tương thích?

Một chương trình có thể biên dịch thành công nhưng vẫn không liên kết được với thư viện, không nạp được trên hệ điều hành hoặc chạy sai khi gọi một thành phần khác. Nguyên nhân thường nằm ở hợp đồng nhị phân mà các thành phần phải tuân theo.

Khi biên dịch, compiler chuyển mã nguồn thành mã máy và thông tin đối tượng. Linker kết hợp các object file và thư viện; dynamic loader nạp executable cùng các thư viện cần thiết khi chương trình bắt đầu chạy. Ở mỗi bước, các thành phần phải thống nhất cách biểu diễn hàm, dữ liệu, symbol, địa chỉ, thanh ghi và quy tắc gọi.

**Application Programming Interface (API)** mô tả hợp đồng ở mức mã nguồn: tên hàm, kiểu tham số, kiểu trả về và cách sử dụng. **Application Binary Interface (ABI)** mô tả hợp đồng ở mức nhị phân: cách hàm nhận tham số, trả kết quả, bố trí dữ liệu trong bộ nhớ, tên symbol sau khi biên dịch, cách liên kết, xử lý ngoại lệ và tương tác với runtime hoặc hệ điều hành.

Hai thư viện có thể cung cấp API giống nhau nhưng ABI khác nhau. Khi đó, mã nguồn ứng dụng có thể biên dịch lại với thư viện mới, nhưng executable cũ không nhất thiết dùng được thư viện mới mà không build lại.

Bài học này thuộc mạch biên dịch và thực thi của COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS. Nó kết nối mã nguồn, compiler, linker, loader, kiến trúc CPU và hệ điều hành để giải thích vì sao các thành phần đã biên dịch cần tuân thủ cùng một hợp đồng nhị phân.

## ABI bao gồm những gì?

ABI không phải một quy tắc đơn lẻ. Nó là tập hợp quy ước để mã đã biên dịch có thể phối hợp.

| Thành phần ABI | Hợp đồng cần thống nhất | Hậu quả khi không tương thích |
|---|---|---|
| Calling convention | Tham số đặt ở thanh ghi hay stack; thanh ghi nào phải bảo toàn; cách trả kết quả | Hàm đọc sai tham số, hỏng thanh ghi hoặc stack |
| Kiểu dữ liệu và kích thước | Độ rộng integer, pointer, enum, bool và kiểu đặc thù | Đọc/ghi sai byte hoặc diễn giải sai giá trị |
| Bố trí cấu trúc | Thứ tự field, padding, alignment, packing, bitfield | Field nằm sai offset, ghi đè dữ liệu |
| Symbol và name mangling | Tên symbol mà linker tìm kiếm | Undefined symbol hoặc gọi nhầm hàm |
| Object format và relocation | ELF, PE/COFF, Mach-O; cách biểu diễn symbol và địa chỉ cần hiệu chỉnh | Linker/loader không đọc được hoặc không xử lý đúng object |
| Dynamic linking | SONAME, import/export, symbol versioning, search path | Không tìm thấy thư viện hoặc nạp nhầm phiên bản |
| Exception và stack unwinding | Metadata unwind, runtime exception, quy tắc truyền exception qua biên module | Crash, terminate hoặc unwind sai stack |
| Runtime và quản lý tài nguyên | Allocator, TLS, vtable, RTTI, ownership và callback | Free sai allocator, hỏng object hoặc lỗi khi hủy |
| Quy ước hệ điều hành | System call ABI, TLS, signal, process startup và một số cấu trúc kernel-user | Không thể chạy đúng trên OS hoặc môi trường đích |

Một hệ thống cụ thể có thể định nghĩa ABI theo nhiều lớp. Ví dụ, trên Linux x86-64, System V AMD64 ABI mô tả quy tắc gọi hàm và nhiều chi tiết nhị phân; ELF quy định định dạng object và executable; Linux user-space ABI quy định cách chương trình tương tác với kernel. Một executable thường cần thỏa mãn cả những hợp đồng liên quan.

### ABI không đồng nghĩa với API hay giao thức mạng

API là giao diện lập trình; ABI là giao diện ở mức máy. Giao thức mạng là hợp đồng trao đổi byte giữa các tiến trình qua một kênh truyền. Ba khái niệm có liên hệ nhưng khác phạm vi.

Ví dụ:

- Hai module C++ dùng chung header có thể thống nhất API, nhưng vẫn không tương thích nếu khác compiler ABI hoặc standard library ABI.
- Hai tiến trình có thể dùng cùng API ở mã nguồn nhưng trao đổi dữ liệu qua JSON hoặc Protocol Buffers; định dạng serialization mới là hợp đồng dữ liệu trên wire.
- Hai thư viện có ABI tương thích có thể được thay thế mà không cần biên dịch lại ứng dụng, nếu các điều kiện khác như symbol version, dependency và hành vi cũng được đáp ứng.

### Tương thích nguồn và tương thích nhị phân

- **Source compatibility:** mã nguồn cũ vẫn biên dịch được với header/API mới.
- **Binary compatibility:** executable hoặc thư viện đã biên dịch có thể tiếp tục liên kết và chạy với thành phần mới mà không cần build lại.
- **Backward compatibility:** phiên bản mới tiếp tục hỗ trợ client hoặc binary cũ.
- **Forward compatibility:** thành phần cũ có thể làm việc với client hoặc dữ liệu từ phiên bản mới trong phạm vi đã thiết kế.
- **Behavioral compatibility:** hành vi quan sát được vẫn đáp ứng hợp đồng, kể cả khi API và ABI đều còn nguyên.

Một thay đổi có thể giữ source compatibility nhưng phá binary compatibility. Ví dụ, thêm một field vào cuối struct công khai có thể khiến mã nguồn cũ vẫn biên dịch sau khi build lại, nhưng executable cũ vẫn cấp phát struct theo kích thước cũ. Nếu thư viện mới ghi vào field vừa thêm, nó có thể ghi vượt vùng nhớ của client.

## Calling convention: hai phía thống nhất cách gọi hàm

Calling convention quy định caller (bên gọi) và callee (hàm được gọi) phối hợp ra sao. Compiler dựa vào quy ước này để sinh mã máy cho lời gọi hàm và phần thân hàm.

Một calling convention thường xác định:

- tham số được truyền qua thanh ghi nào và tham số nào đặt trên stack;
- giá trị trả về nằm trong thanh ghi hay vùng nhớ do caller cung cấp;
- thanh ghi nào caller phải tự bảo toàn và thanh ghi nào callee phải khôi phục;
- stack tăng theo hướng nào và phải căn chỉnh bao nhiêu byte;
- ai chịu trách nhiệm dọn các tham số trên stack nếu chúng được đặt ở đó;
- cách truyền struct, vector, floating-point, variadic argument và giá trị lớn;
- cách gọi hàm thành viên, callback và hàm có linkage đặc biệt.

Nếu caller và callee dùng quy ước khác nhau, một bên có thể đọc tham số từ thanh ghi sai, làm hỏng stack hoặc hiểu sai giá trị trả về.

### Ví dụ: quy ước System V AMD64 trên Linux x86-64

Với các hàm integer/pointer thông thường, sáu tham số integer hoặc pointer đầu tiên thường được truyền qua các thanh ghi:

| Thứ tự tham số | Thanh ghi |
|---|---|
| 1 | RDI |
| 2 | RSI |
| 3 | RDX |
| 4 | RCX |
| 5 | R8 |
| 6 | R9 |
| Tiếp theo | Stack theo quy tắc ABI |

Giá trị integer/pointer trả về thường nằm trong RAX; kết quả floating-point thường dùng XMM0. Quy tắc thực tế còn phụ thuộc loại và cách phân loại tham số. Struct có thể được tách thành nhiều phần và truyền qua thanh ghi, hoặc được truyền qua vùng nhớ tùy kích thước và phân loại ABI.

Một số thanh ghi là caller-saved (caller phải lưu nếu còn cần giá trị sau lời gọi), số khác là callee-saved (callee phải khôi phục theo quy định). Stack pointer phải đáp ứng alignment tại các điểm được ABI quy định; trên System V AMD64, stack được căn chỉnh 16 byte tại ranh giới lời gọi theo quy tắc của ABI, với chi tiết liên quan đến địa chỉ return address được đẩy lên stack.

Các thanh ghi và quy tắc trên chỉ là ví dụ cho System V AMD64. Windows x64, AArch64 và các ABI khác dùng cách phân bổ thanh ghi, shadow space, alignment và quy tắc bảo toàn khác nhau. Không được suy rộng bảng thanh ghi này cho mọi CPU hoặc hệ điều hành.

### Caller và callee phối hợp

Giả sử mã nguồn có:

~~~c
long add(long left, long right)
{
    return left + right;
}
~~~

Compiler có thể sinh mã để caller đặt `left` và `right` vào thanh ghi theo ABI, sau đó nhảy đến địa chỉ hàm. Callee đọc các thanh ghi tương ứng, tính tổng và đặt kết quả vào vị trí trả về mà ABI quy định.

Nếu object file của caller được biên dịch theo một ABI, còn callee theo ABI khác, hai bên có thể vẫn có symbol tên `add` nhưng diễn giải thanh ghi khác nhau. Linker có thể không phát hiện được sai lệch này vì symbol resolution thường không kiểm tra đầy đủ calling convention của mọi hàm.

### Stack frame và alignment

Hàm thường dùng stack để lưu return address, biến cục bộ, thanh ghi cần bảo toàn và dữ liệu tạm. Compiler có thể tạo stack frame hoặc tối ưu bỏ frame pointer; hình dạng cụ thể không phải lúc nào cũng giống nhau.

Alignment là yêu cầu địa chỉ của một đối tượng phải chia hết cho một giá trị nhất định. Ví dụ, một kiểu 8 byte có thể yêu cầu địa chỉ căn chỉnh 8 byte. Alignment giúp CPU truy cập dữ liệu hiệu quả và đáp ứng yêu cầu của kiến trúc. Một số lệnh vector hoặc atomic có yêu cầu alignment riêng.

Nếu code ép con trỏ sang địa chỉ không đáp ứng alignment, hành vi có thể không xác định theo ngôn ngữ C/C++, có thể chậm hoặc gây fault tùy kiến trúc và lệnh được sinh ra. Vì vậy, không nên tự giả định mọi kiến trúc xử lý unaligned access giống nhau.

### Variadic functions

Các hàm nhận số tham số thay đổi như `printf` có quy tắc đặc biệt. Caller và callee cần thống nhất cách truyền tham số theo kiểu và cách truy cập danh sách biến thiên. Hàm variadic thường không có đủ thông tin kiểu tại runtime để tự phát hiện mọi cách gọi sai.

Ví dụ `printf("%d", value)` yêu cầu đối số tương ứng với định dạng `%d`. Nếu truyền một kiểu không phù hợp, chương trình có thể đọc sai thanh ghi hoặc stack và dẫn đến undefined behavior. ABI quy định cách truyền dữ liệu; format string vẫn là hợp đồng ở mức API của hàm.

## Bố trí dữ liệu trong bộ nhớ

ABI quy định kích thước, alignment và offset của các field trong struct, union và một số kiểu dữ liệu khác. Compiler có thể chèn padding bytes giữa các field hoặc ở cuối struct để thỏa alignment. Padding không phải field có ý nghĩa của ứng dụng, nhưng ảnh hưởng đến sizeof, offsetof, cách truyền struct và định dạng nhị phân nếu chương trình ghi trực tiếp struct ra file hoặc gửi qua mạng.

### Ví dụ về padding

~~~c
#include <stdint.h>
#include <stddef.h>

struct Record {
    uint8_t  kind;
    uint32_t count;
    double   value;
};
~~~

Trên một ABI phổ biến có uint32_t alignment 4 byte và double alignment 8 byte, bố trí có thể là:

| Thành phần | Offset ví dụ | Kích thước |
|---|---:|---:|
| kind | 0 | 1 byte |
| Padding | 1 | 3 byte |
| count | 4 | 4 byte |
| value | 8 | 8 byte |
| Tổng kích thước struct | 0–15 | 16 byte |

sizeof(struct Record) thường là 16 trên ABI được giả định. Đây là ví dụ minh họa, không phải bảo đảm chung cho mọi compiler, kiến trúc hoặc tùy chọn packing. ABI của nền tảng quyết định alignment và layout thực tế.

Có thể kiểm tra offset và kích thước bằng sizeof và offsetof:

~~~c
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>

struct Record {
    uint8_t  kind;
    uint32_t count;
    double   value;
};

int main(void)
{
    printf("sizeof(Record) = %zu\n", sizeof(struct Record));
    printf("kind           = %zu\n", offsetof(struct Record, kind));
    printf("count          = %zu\n", offsetof(struct Record, count));
    printf("value          = %zu\n", offsetof(struct Record, value));
    return 0;
}
~~~

Khi hai module cùng build bằng một ABI và cùng định nghĩa struct, compiler thường tạo layout thống nhất. Nhưng nếu một bên dùng pragma pack, compiler option khác, header khác phiên bản hoặc ABI khác, offset có thể thay đổi. Kết quả là một bên đọc field ở vị trí mà bên kia đang lưu field khác.

### Field order, alignment và packed struct

Field có alignment lớn đặt trước có thể giảm padding. Tuy nhiên, thay đổi thứ tự field trong một struct công khai là thay đổi ABI vì offset của các field đổi. Chỉ nên sắp xếp lại khi kiểm soát được mọi bên sử dụng và có thể build lại chúng.

C cung cấp _Alignof trong các phiên bản chuẩn tương ứng; C++ dùng alignof. Địa chỉ của một object phải thỏa alignment mà kiểu yêu cầu. Compiler có thể chèn padding vào struct để field bắt đầu ở offset phù hợp và kích thước struct thường là bội số của alignment lớn nhất trong struct.

Một số compiler hỗ trợ pragma pack hoặc thuộc tính packed để giảm padding. Đây là extension của compiler, không phải cú pháp portable của C chuẩn. Field có thể nằm ở offset không căn chỉnh. Trên một số kiến trúc, truy cập trực tiếp có thể chậm hoặc không hợp lệ; compiler có thể sinh mã đặc biệt để xử lý. Packed struct phù hợp khi mô tả layout nhị phân đã được đặc tả, nhưng khi giải mã byte buffer, thường an toàn hơn nếu kiểm tra chiều dài rồi copy hoặc giải mã từng field.

Compiler flags cũng có thể là một phần của ABI: -fshort-enums có thể thay đổi kích thước enum, -fpack-struct thay đổi alignment của field, tùy chọn target như -mabi có thể chọn quy ước nhị phân, còn -fabi-version của GCC điều khiển một số lựa chọn C++ ABI. Không nên trộn object file được build với các tùy chọn không tương thích trong cùng một thư viện.

### Union, bitfield và flexible array member

union cho phép nhiều member dùng chung vùng nhớ. Kích thước union đủ để chứa member lớn nhất theo quy tắc alignment của ABI. Các bên phải thống nhất member nào đang hoạt động và cách diễn giải byte.

Bitfield như unsigned mode : 3; có cách phân bổ bit phụ thuộc implementation và ABI: thứ tự bit trong storage unit, cách chọn đơn vị chứa, padding và signedness có thể khác. Không nên dùng bitfield làm định dạng trao đổi nhị phân portable nếu không có đặc tả ABI cụ thể.

Flexible array member ở cuối struct, ví dụ uint8_t data[];, cho phép cấp phát struct kèm vùng dữ liệu biến thiên. ABI của phần header vẫn phải thống nhất; code cấp phát cần cộng kích thước có kiểm tra overflow. Không được giả định sizeof(struct) đã bao gồm phần payload.

### Enum, bool, pointer và kích thước kiểu

Không phải kiểu nào cũng có kích thước giống nhau trên mọi nền tảng:

- char có kích thước 1 byte theo định nghĩa C, nhưng số bit trong byte và signedness của plain char có thể phụ thuộc implementation.
- int, long và long long có giới hạn kích thước tối thiểu theo chuẩn; ABI cụ thể xác định kích thước thực tế.
- size_t có thể biểu diễn kích thước object và thường có cùng độ rộng với pointer trên ABI phổ biến, nhưng không nên giả định mọi kiểu integer có độ rộng cố định.
- Kích thước và biểu diễn của enum trong C có thể phụ thuộc implementation; C++ có thể chỉ định underlying type cho enum class.
- Pointer phụ thuộc kiến trúc và ABI; không thể coi pointer là số nguyên 32-bit cố định.
- wchar_t, time_t, off_t và một số typedef của hệ điều hành có thể khác giữa nền tảng hoặc cấu hình build.

Hai data model thường gặp trên nền tảng 64-bit:

| Data model | int | long | Pointer | Ví dụ phổ biến |
|---|---:|---:|---:|---|
| LP64 | 32 bit | 64 bit | 64 bit | Linux/Unix 64-bit |
| LLP64 | 32 bit | 32 bit | 64 bit | Windows 64-bit |

Vì vậy, struct có field long có thể khác kích thước giữa Linux 64-bit và Windows 64-bit dù cả hai đều dùng pointer 64-bit. Nếu ABI cần dùng chung giữa các nền tảng, hãy chọn kiểu có độ rộng xác định như uint32_t, int64_t cho các trường cần kích thước cố định; dùng size_t hoặc pointer-sized integer chỉ khi hợp đồng thực sự muốn phụ thuộc độ rộng địa chỉ.

### Endianness

Endianness quy định thứ tự byte của một giá trị nhiều byte trong bộ nhớ:

- Little-endian: byte ít quan trọng nhất nằm ở địa chỉ thấp hơn.
- Big-endian: byte quan trọng nhất nằm ở địa chỉ thấp hơn.

Giá trị 32-bit 0x12345678 được lưu thành các byte khác nhau:

| Địa chỉ tăng dần | Little-endian | Big-endian |
|---|---|---|
| byte 0 | 0x78 | 0x12 |
| byte 1 | 0x56 | 0x34 |
| byte 2 | 0x34 | 0x56 |
| byte 3 | 0x12 | 0x78 |

Trong một tiến trình, các module native thường chạy trên cùng CPU và dùng cùng native endianness. Nhưng nếu ghi nguyên struct vào file, chia sẻ memory với một thiết bị hoặc gửi byte trực tiếp qua network, endianness trở thành một phần của định dạng dữ liệu. Giao thức mạng Internet thường quy định network byte order là big-endian cho các trường số nhiều byte; cần chuyển đổi bằng hàm phù hợp như htonl/ntohl trong môi trường hỗ trợ.

Không nên gửi trực tiếp sizeof(struct) byte qua socket rồi giả định bên nhận có layout giống hệt. Hãy serialize từng field theo wire format đã định nghĩa, kiểm tra độ dài và chuyển đổi byte order rõ ràng.

## Symbol, object file và liên kết

Compiler thường tạo object file chứa mã máy, dữ liệu, symbol và relocation. Linker kết hợp các object file và thư viện, giải quyết tham chiếu giữa các symbol rồi tạo executable hoặc shared library.

Symbol là tên mà toolchain dùng để tham chiếu đến hàm, biến hoặc thực thể được export. Object file có thể định nghĩa symbol cho hàm calculate và có tham chiếu chưa được giải quyết đến hàm log_message. Linker tìm định nghĩa tương ứng trong object file hoặc thư viện.

Tên symbol ở mức nhị phân không nhất thiết giống tên trong mã nguồn. Với C++, compiler thường thực hiện name mangling để mã hóa namespace, tên class, tên hàm và kiểu tham số vào symbol. Nhờ đó, có thể có nhiều hàm overload cùng tên nguồn nhưng khác symbol.

~~~cpp
namespace math {
    int add(int left, int right);
    double add(double left, double right);
}
~~~

Hai overload có cùng tên add ở mức nguồn nhưng compiler tạo symbol khác nhau. Quy tắc name mangling phụ thuộc ABI của compiler và nền tảng. GCC và Clang trên nhiều hệ Unix thường dùng quy tắc Itanium C++ ABI; MSVC dùng quy tắc riêng. Không thể giả định symbol C++ từ một toolchain luôn tương thích với toolchain khác.

### C linkage và extern C

C++ cho phép khai báo hàm với C language linkage:

~~~cpp
extern "C" int plugin_init(int version);
~~~

Điều này thường yêu cầu symbol dùng quy tắc liên kết kiểu C, tránh name mangling theo C++ cho hàm đó. Đây là kỹ thuật phổ biến để tạo plugin interface hoặc FFI ổn định hơn.

Tuy nhiên, extern C không tự biến toàn bộ ABI thành portable. Calling convention, kích thước kiểu, struct layout, symbol visibility, exception, allocator và quy tắc ownership vẫn phải thống nhất. Cũng không nên truyền C++ class, template, STL container hoặc exception qua biên C linkage rồi kỳ vọng các compiler khác nhau hiểu giống nhau.

### Object format và relocation

Các hệ điều hành và toolchain dùng định dạng object khác nhau:

- ELF phổ biến trên Linux và nhiều hệ Unix.
- PE/COFF dùng trên Windows cho object, executable và DLL.
- Mach-O dùng trên macOS và các hệ điều hành Apple.

Relocation là thông tin để linker hoặc loader điều chỉnh địa chỉ tham chiếu khi ghép object hoặc nạp chương trình. Với shared library, địa chỉ thực tế có thể chỉ được xác định khi loader đặt thư viện vào không gian địa chỉ tiến trình. Position-independent code (PIC) cho phép mã thư viện dùng được dù địa chỉ load thay đổi.

Nếu object file sai định dạng hoặc sai kiến trúc, linker thường báo lỗi file format không hợp lệ hoặc kiến trúc không tương thích. Nếu symbol không tìm thấy, lỗi có thể là undefined reference ở bước link hoặc undefined symbol khi nạp/chạy.

### Kiểm tra symbol và object file

Trên Linux, một số công cụ thường dùng:

~~~bash
file app
readelf -h app
readelf -Ws libexample.so
nm -D --defined-only libexample.so
objdump -T libexample.so
~~~

- file nhận diện định dạng và kiến trúc.
- readelf -h hiển thị ELF header, class, endianness và machine.
- readelf -Ws liệt kê symbol trong ELF.
- nm -D xem dynamic symbol table.
- objdump -T hiển thị dynamic symbol và thông tin liên quan.

Trên Windows có thể dùng dumpbin /EXPORTS và /DEPENDENTS; trên macOS có thể dùng otool và nm.

## Static linking và dynamic linking

Static linking kết hợp mã thư viện cần thiết vào executable trong quá trình link. Executable thường ít phụ thuộc vào shared library tương ứng lúc chạy, nhưng file có thể lớn hơn và bản vá thư viện thường yêu cầu link lại hoặc phát hành lại executable.

Dynamic linking để executable tham chiếu đến shared library được nạp khi chạy. Nhiều tiến trình có thể chia sẻ trang mã thư viện trong RAM; thư viện có thể được cập nhật độc lập nếu ABI được giữ tương thích và loader tìm được phiên bản phù hợp.

| Tiêu chí | Static linking | Dynamic linking |
|---|---|---|
| Thành phần thư viện | Mã được đưa vào executable khi link | Thư viện được nạp lúc chạy |
| Kích thước executable | Thường lớn hơn | Thường nhỏ hơn |
| Cập nhật thư viện | Thường cần link/phát hành lại executable | Có thể cập nhật thư viện độc lập nếu ABI tương thích |
| Phụ thuộc lúc chạy | Ít phụ thuộc shared library hơn | Phải tìm được đúng shared library |
| Chia sẻ mã trong RAM | Các executable có thể chứa bản mã riêng | Có thể chia sẻ trang mã của cùng thư viện |
| Rủi ro | Binary cũ có thể giữ mã thư viện có lỗ hổng | Thay thư viện sai ABI có thể làm chương trình lỗi |

Static linking không loại bỏ mọi dependency: executable vẫn có thể phụ thuộc kernel ABI, thiết bị, cấu hình hoặc các thư viện khác nếu không liên kết tĩnh toàn bộ. Dynamic linking cũng không tự động làm chương trình an toàn hơn; lợi ích cập nhật phụ thuộc quy trình quản lý phiên bản và triển khai.

### Shared library trên Linux: SONAME

Một shared library thường có tên file thật kèm phiên bản, ví dụ:

~~~text
libexample.so.2.4.1
~~~

Nó có thể có symbolic link:

~~~text
libexample.so.2 -> libexample.so.2.4.1
libexample.so -> libexample.so.2
~~~

- libexample.so.2.4.1 là file thư viện cụ thể.
- libexample.so.2 thường là SONAME được executable ghi nhận làm dependency.
- libexample.so thường được dùng khi link từ mã nguồn và thường thuộc gói development.

SONAME biểu thị ABI major của thư viện theo chính sách phát hành. Nếu thay đổi ABI không tương thích, nhà phát triển thường tăng SONAME major để executable cũ không vô tình nạp thư viện mới có ABI khác.

SONAME không tự chứng minh hai bản thư viện tương thích. Nhà phát hành phải tuân thủ chính sách ABI và kiểm tra thay đổi; một thư viện vẫn có thể phá ABI dù giữ nguyên SONAME nếu quy trình phát hành sai.

### Dynamic loader tìm thư viện như thế nào?

Executable ELF có thể chứa dependency trong dynamic section. Loader tìm shared library theo quy tắc của nền tảng, có thể xét RPATH/RUNPATH, biến môi trường như LD_LIBRARY_PATH, cache linker và các thư mục mặc định. Thứ tự và chi tiết phụ thuộc loader, tag ELF, secure-execution mode và cấu hình hệ thống.

~~~bash
readelf -d ./app
ldd ./app
ldconfig -p
~~~

readelf -d xem dynamic section và dependency. ldd hiển thị thư viện mà loader dự kiến dùng trong môi trường hiện tại; chỉ chạy ldd với binary đáng tin cậy vì cách triển khai trên một số hệ thống có thể thực thi code trong binary. ldconfig -p xem cache thư viện do hệ thống quản lý.

Không nên giải quyết mọi lỗi bằng cách thêm thư mục tùy tiện vào LD_LIBRARY_PATH. Một đường dẫn ưu tiên sai có thể làm chương trình nạp nhầm thư viện cùng tên nhưng khác ABI. Với ứng dụng đóng gói, cần quản lý runtime dependency và đường dẫn thư viện một cách có kiểm soát.

### Symbol versioning

Một số ABI, điển hình là ELF trên GNU/Linux, hỗ trợ symbol versioning. Một shared library có thể export các phiên bản symbol khác nhau để giữ tương thích với executable đã link trước đó.

Ví dụ, executable cũ có thể yêu cầu function@LIBEXAMPLE_1.0, trong khi executable mới yêu cầu function@LIBEXAMPLE_2.0. Thư viện có thể cung cấp cả hai phiên bản nếu nhà phát triển duy trì chúng. Đây là cơ chế hữu ích cho thư viện hệ thống, nhưng không thay thế kiểm thử ABI và chính sách versioning rõ ràng.

## C++ ABI và ranh giới giữa thư viện

C++ có nhiều đặc điểm làm ABI phức tạp hơn một tập hàm C đơn giản: overload, template, class layout, virtual dispatch, RTTI, exception, name mangling và standard library.

### Layout của class và vtable

Một class có thể chứa base class, member, virtual function, virtual inheritance và padding. ABI quyết định layout object, vị trí subobject, cách biểu diễn virtual table (vtable), cách gọi virtual function và cách chuyển con trỏ giữa base/derived.

~~~cpp
class Base {
public:
    virtual int value() const;
    int id;
};

class Derived : public Base {
public:
    int value() const override;
    double score;
};
~~~

Một object Derived có thể chứa phần Base, các field riêng và metadata cần cho virtual dispatch theo ABI. Nếu hai module hiểu layout hoặc vtable khác nhau, lời gọi virtual có thể nhảy đến địa chỉ sai hoặc đọc nhầm field.

Không nên coi layout của C++ class là định dạng dữ liệu ổn định giữa các compiler. Nếu cần một plugin ABI bền, thường nên cung cấp opaque handle và hàm C thay vì yêu cầu plugin tự cấp phát hoặc truy cập trực tiếp class nội bộ.

### Template và inline function

Template thường được instantiate ở phía sử dụng. Inline function có thể được compiler nhúng trực tiếp vào caller. Vì vậy, thay đổi nội dung template hoặc inline function trong header có thể khiến các module đã build trước đó tiếp tục chứa logic cũ trong khi module mới dùng logic mới.

Một thư viện có thể giữ ABI của các symbol export nhưng vẫn thay đổi hành vi khi client build với header mới. Để quản lý, cần xác định rõ phần nào là API header-only và phần nào là binary interface do thư viện cung cấp.

### Exception, RTTI và standard library

Truyền C++ exception qua biên shared library đòi hỏi các bên thống nhất exception ABI, runtime, unwind metadata và cách quản lý type information. Nếu compiler hoặc runtime khác nhau, việc unwind có thể không an toàn.

Các kiểu như std::string, std::vector, std::map, std::function hoặc smart pointer phụ thuộc ABI của standard library, allocator và compiler. Trên GNU libstdc++, lựa chọn dual ABI từng tạo ra hai ABI cho một số kiểu, thể hiện qua symbol name có phần std::__cxx11. Hai phía có thể cùng dùng tên kiểu ở mã nguồn nhưng không liên kết được nếu build với lựa chọn ABI khác.

Không nên truyền container STL, exception hoặc object được cấp phát bởi một runtime qua biên plugin nếu không kiểm soát chặt compiler, standard library, runtime và allocator ở mọi phía.

### Allocator và ownership

Một lỗi ABI phổ biến xuất hiện khi một module cấp phát bộ nhớ nhưng module khác giải phóng bằng allocator khác. Hai runtime có thể dùng heap, metadata hoặc quy tắc căn chỉnh khác nhau. Gọi free hoặc delete ở sai phía có thể gây heap corruption, crash hoặc rò rỉ bộ nhớ.

Một quy tắc an toàn cho plugin là thành phần nào cấp phát thì cung cấp hàm giải phóng tương ứng. Ví dụ, thư viện cung cấp engine_create thì cũng cung cấp engine_destroy. Client không tự gọi delete trên object nội bộ của thư viện.

Tương tự, phải quy định rõ ai sở hữu buffer, callback context và object handle; thời điểm nào dữ liệu hết hiệu lực; callback có thể được gọi đồng thời hay không; hàm hủy có được gọi từ thread khác không. Ownership mơ hồ là vấn đề API, nhưng khi object và allocator đi qua biên binary thì nó trở thành rủi ro ABI thực tế.

## Thiết kế ABI ổn định bằng giao diện C

C ABI thường được dùng làm ranh giới giữa các ngôn ngữ và compiler vì đơn giản hơn C++ ABI. Tuy nhiên, một C ABI bền vẫn cần quy định kiểu dữ liệu, layout, calling convention, symbol export, ownership và versioning.

### Ưu tiên opaque handle

Thay vì cho client biết cấu trúc nội bộ của thư viện, khai báo một kiểu không đầy đủ (incomplete type):

~~~c
#include <stdint.h>

struct engine;

int32_t engine_create(struct engine **out_engine);
int32_t engine_process(struct engine *engine,
                       const uint8_t *input,
                       uint32_t input_size);
void engine_destroy(struct engine *engine);
~~~

Client chỉ giữ con trỏ đến struct engine và không truy cập field bên trong. Thư viện tự cấp phát, quản lý và giải phóng object. Có thể thay đổi layout nội bộ mà không làm client phụ thuộc vào offset field.

Trong hợp đồng cần ghi rõ:

- engine_create trả handle do thư viện sở hữu và engine_destroy phải được gọi để giải phóng;
- input chỉ được mượn trong thời gian engine_process chạy, nếu đó là quy ước được chọn;
- hàm có thể trả mã lỗi nào và cách lấy thông tin lỗi;
- các hàm có thread-safe hay cần khóa bên ngoài;
- handle có được dùng sau khi destroy hay không;
- thư viện có giữ lại pointer input hoặc gọi callback bất đồng bộ hay không.

Ví dụ trên dùng uint8_t và uint32_t để làm rõ độ rộng dữ liệu. Kích thước buffer bị giới hạn bởi uint32_t theo hợp đồng; nếu cần xử lý buffer lớn hơn, phải thiết kế lại kiểu độ dài hoặc có hàm phiên bản mới. Không truyền struct C++ hoặc STL qua interface này.

### Không truyền exception qua C boundary

Nếu implementation bên trong dùng C++, hàm export C nên bắt exception và chuyển thành mã lỗi:

~~~cpp
#include <stdint.h>
#include <new>

extern "C" int32_t engine_process(
    engine *handle,
    const uint8_t *input,
    uint32_t input_size)
{
    try {
        return handle->process(input, input_size);
    } catch (const std::bad_alloc &) {
        return ERROR_NO_MEMORY;
    } catch (...) {
        return ERROR_INTERNAL;
    }
}
~~~

Đây là ví dụ khung, giả định kiểu engine và các mã lỗi đã được định nghĩa trong implementation. Cần kiểm tra handle, pointer, kích thước và trạng thái trước khi sử dụng. Mọi exception phải được xử lý bên trong module trước khi trả về qua ABI C. Mã lỗi cần được định nghĩa ổn định và không dùng giá trị phụ thuộc enum layout ngoài hợp đồng.

### Struct có size và version

Khi cần truyền nhiều tùy chọn, có thể dùng struct có trường size và version:

~~~c
#include <stdint.h>

struct engine_options_v1 {
    uint32_t size;
    uint32_t version;
    uint32_t worker_count;
    uint32_t flags;
    uint64_t timeout_ns;
};

int32_t engine_create_with_options(
    const struct engine_options_v1 *options,
    struct engine **out_engine);
~~~

Client khởi tạo size bằng sizeof(struct engine_options_v1) và version bằng 1. Thư viện kiểm tra pointer, size tối thiểu, version được hỗ trợ và chỉ đọc những field nằm trong vùng mà client cho biết là hợp lệ.

Nếu phiên bản sau thêm field ở cuối, thư viện mới có thể đọc field đó khi size đủ lớn; với client cũ, thư viện dùng giá trị mặc định. Nếu thư viện cần ghi dữ liệu vào struct do client cấp, phải tôn trọng size mà client truyền và không ghi vượt vùng nhớ. Cần xác định rõ field nào bắt buộc, field nào có mặc định và cách xử lý version không hỗ trợ.

Mô hình size/version chỉ có ích khi hai phía tuân thủ quy tắc kiểm tra kích thước. Nó không tự làm cho mọi thay đổi struct tương thích. Không được chèn field vào giữa, đổi kiểu field cũ hoặc thay đổi alignment của struct công khai nếu muốn giữ ABI cũ.

### Quy ước ownership và buffer

Một API binary ổn định cần định nghĩa rõ:

| Tài nguyên | Câu hỏi phải trả lời |
|---|---|
| Handle | Thành phần nào tạo và hủy? Handle có thể copy không? |
| Buffer đầu vào | Thư viện mượn trong thời gian gọi hay giữ lại sau khi return? |
| Buffer đầu ra | Ai cấp phát và ai giải phóng? Có hàm release riêng không? |
| String | Encoding là UTF-8 hay encoding khác? Có null terminator không? |
| Callback | Có thể gọi đồng thời, gọi sau khi hàm gốc return hoặc từ thread khác không? |
| Error | Dùng mã lỗi cố định, error object hay hàm truy vấn chi tiết? |
| Thread safety | Hàm nào an toàn khi gọi đồng thời trên cùng handle? |
| Version | Cách phát hiện phiên bản runtime và tính năng được hỗ trợ? |

Nếu thư viện trả pointer đến vùng nhớ nội bộ, cần quy định thời hạn pointer còn hợp lệ. Một lần gọi tiếp theo có thể làm buffer bị thay thế; client giữ pointer quá lâu có thể đọc dữ liệu đã hết hiệu lực.

### Export symbol có kiểm soát

Thư viện nên chỉ export các symbol thuộc public ABI. Symbol nội bộ có thể đặt visibility hidden hoặc dùng export map/definition file. Điều này giảm bề mặt ABI cần duy trì và tránh vô tình biến hàm nội bộ thành hợp đồng lâu dài.

Trên Windows, DLL thường dùng cơ chế export như __declspec(dllexport) hoặc file .def; client liên kết với import library hoặc dùng API nạp động. Trên ELF, có thể dùng visibility attribute hoặc version script. Trên Mach-O, linker có các tùy chọn kiểm soát symbol export. Cú pháp và công cụ khác nhau nhưng mục tiêu giống nhau: public surface phải rõ ràng.

## FFI: gọi qua ranh giới ngôn ngữ

Foreign Function Interface (FFI) cho phép một ngôn ngữ gọi hàm hoặc truy cập dữ liệu được định nghĩa bằng ngôn ngữ khác. FFI chỉ an toàn khi hai phía thống nhất ABI và cách chuyển kiểu.

Ví dụ:

- Python dùng ctypes hoặc cffi để gọi thư viện C shared library.
- Rust dùng khai báo extern C và repr(C) để tương tác với ABI C.
- Java có JNI hoặc Foreign Function and Memory API để gọi native code.
- C# có P/Invoke để gọi hàm trong DLL hoặc shared library.
- C/C++ có thể gọi thư viện được viết bằng Rust, Go hoặc ngôn ngữ khác nếu thư viện cung cấp C ABI phù hợp.

Không được coi ABI nội bộ mặc định của mọi ngôn ngữ là ổn định. Ví dụ, Rust ABI mặc định không phải một hợp đồng tương thích lâu dài; khi cần giao tiếp native phổ biến, phải khai báo C ABI và layout tương ứng. Với Rust, repr(C) điều khiển layout theo quy tắc C cho kiểu được đánh dấu, còn extern C xác định calling convention của hàm. Cả hai cần dùng đúng nơi.

FFI cũng phải xử lý lifetime, ownership, thread affinity, exception/panic và callback. Một con trỏ hợp lệ về mặt ABI vẫn có thể trỏ đến vùng nhớ đã giải phóng; FFI không tự kiểm tra được mọi quy tắc an toàn của ngôn ngữ nguồn.

## Quản lý phiên bản và tiến hóa ABI

Một thư viện cần chính sách rõ ràng về những thay đổi nào được phép trong bản vá, bản minor và bản major. Semantic Versioning là quy ước hữu ích, nhưng chỉ có ý nghĩa khi nhóm phát triển định nghĩa rõ ABI nào được cam kết ổn định.

### Thay đổi thường phá ABI

Các thay đổi sau thường có nguy cơ phá binary compatibility:

- đổi calling convention hoặc cách truyền/nhận tham số;
- đổi kiểu trả về hoặc kiểu tham số đã export;
- đổi tên symbol hoặc name mangling;
- xóa symbol public hoặc đổi visibility;
- đổi offset, alignment, kích thước hoặc thứ tự field của struct/class công khai;
- thêm field vào struct mà client cũ cấp phát trực tiếp, đặc biệt khi thư viện ghi vào field mới;
- thay đổi layout class, base class, virtual function hoặc vtable;
- đổi kiểu underlying hoặc kích thước enum;
- thay đổi exception ABI, allocator hoặc runtime ownership;
- đổi SONAME major hoặc yêu cầu runtime dependency không còn tương thích.

Ngay cả khi một thay đổi không làm symbol name đổi, nó vẫn có thể phá ABI. Linker thường kiểm tra tên và một phần metadata, không xác minh đầy đủ cách hai phía diễn giải từng tham số hoặc layout object.

### Thay đổi có thể giữ ABI nếu hợp đồng cho phép

Một số thay đổi có thể tương thích nếu thiết kế ban đầu đã dự trù:

- thêm symbol mới mà không xóa hay đổi symbol cũ;
- thêm một API mới thay vì đổi signature cũ;
- bổ sung field ở cuối một struct versioned khi cả hai phía tuân thủ trường size/version;
- thêm giá trị enum nếu ABI và client được thiết kế để xử lý giá trị chưa biết;
- sửa implementation nội bộ mà không thay đổi observable contract;
- tối ưu code hoặc thay đổi cấu trúc private không lộ ra public ABI.

Không có danh sách tuyệt đối áp dụng cho mọi nền tảng. Ví dụ, thêm field vào struct có thể tương thích trong một giao thức versioned cụ thể, nhưng không tương thích nếu struct được truyền by value, nhúng trong struct khác hoặc client cũ cấp phát kích thước cũ mà thư viện mới ghi toàn bộ struct.

### Versioning của shared library

Trên Linux, dự án có thể dùng SONAME để biểu thị ABI major và giữ symlink runtime phù hợp. Hệ thống build như CMake có thể khai báo VERSION và SOVERSION cho shared library; cách đóng gói cụ thể phụ thuộc project và distribution.

Một chính sách đơn giản:

- bản patch sửa lỗi nhưng giữ ABI;
- bản minor bổ sung symbol/API mới mà không phá ABI cũ;
- bản major có thể phá ABI và tăng SONAME major.

Chính sách chỉ có giá trị khi được kiểm chứng. Không nên chỉ đổi số phiên bản vì quy trình release yêu cầu; cần so sánh ABI thực tế và chạy kiểm thử với client đã biên dịch từ phiên bản trước.

### Plugin ABI

Ứng dụng hỗ trợ plugin thường cần tồn tại lâu hơn một phiên bản compiler hoặc thư viện runtime. Vì vậy, plugin interface nên được thiết kế như một hợp đồng công khai:

- dùng C linkage và kiểu có độ rộng xác định;
- dùng opaque handle thay vì public class layout;
- export một entry point ổn định để lấy API table;
- đặt version và size trong API table;
- cung cấp hàm create/destroy ở cùng module;
- quy định callback, thread safety, ownership và thứ tự shutdown;
- không để exception hoặc panic vượt qua ranh giới;
- quy định chính sách tương thích giữa host và plugin.

Nếu host unload plugin trong khi callback hoặc object của plugin vẫn còn được dùng, tiến trình có thể nhảy vào code đã bị tháo khỏi memory. Vì vậy, API cần có quy trình unregister callback, chờ tác vụ đang chạy hoàn tất và hủy object trước khi unload.

## Kiểm thử và kiểm tra ABI trong quy trình phát hành

Kiểm thử source code không đủ để phát hiện mọi lỗi ABI. Một thư viện có thể build thành công với header mới nhưng làm executable cũ crash khi chạy. Nên kết hợp kiểm tra symbol, ABI diff và chạy binary từ phiên bản trước.

### Quy trình kiểm tra

1. Lưu lại public headers, shared library và build artifacts của bản phát hành trước.
2. Build bản mới bằng cùng kiến trúc, toolchain và cấu hình mục tiêu.
3. So sánh symbol export, symbol version, SONAME và dependency.
4. Dùng công cụ ABI diff để phát hiện thay đổi type, field, function signature và symbol.
5. Link một client mới với thư viện mới để kiểm tra source/API compatibility.
6. Chạy client đã biên dịch từ bản cũ với thư viện mới để kiểm tra backward binary compatibility.
7. Kiểm thử FFI/plugin bằng các client build từ toolchain được hỗ trợ.
8. Chạy test trên các kiến trúc, hệ điều hành và data model nằm trong phạm vi hỗ trợ.
9. Kiểm tra ownership, allocator, callback, exception boundary và unload/reload.
10. Chỉ phát hành khi thay đổi ABI đã được phân loại, ghi nhận và có kế hoạch versioning phù hợp.

### Công cụ trên Linux

| Công cụ | Mục đích |
|---|---|
| `file` | Nhận diện kiến trúc và định dạng binary |
| `readelf` | Xem ELF header, section, symbol, relocation và dynamic section |
| `nm` | Liệt kê symbol trong object hoặc thư viện |
| `objdump` | Xem disassembly, symbol và thông tin object |
| `ldd` | Xem shared library dependency mà loader dự kiến dùng |
| `abidiff` | So sánh ABI giữa hai phiên bản ELF library/executable trong hệ sinh thái libabigail |
| `abi-dumper` và `abi-compliance-checker` | Tạo và so sánh báo cáo ABI trong một số quy trình Linux |

Ví dụ kiểm tra binary và symbol:

~~~bash
file ./app
readelf -h ./app
readelf -d ./app
nm -D --defined-only libexample.so
readelf -Ws libexample.so
~~~

Nếu có libabigail, có thể so sánh hai bản thư viện:

~~~bash
abidiff old/libexample.so new/libexample.so
~~~

Kết quả công cụ cần được đọc cùng chính sách ABI của dự án. Công cụ có thể phát hiện thay đổi type hoặc symbol trong phạm vi metadata có sẵn, nhưng không chứng minh hành vi ứng dụng đúng, không phát hiện mọi lỗi ownership và không thay thế kiểm thử runtime.

### Kiểm tra layout ngay trong build

Với struct công khai, có thể dùng static assertion để phát hiện layout thay đổi ngoài dự kiến:

~~~c
#include <stddef.h>
#include <stdint.h>

struct packet_header {
    uint16_t type;
    uint16_t flags;
    uint32_t length;
};

_Static_assert(sizeof(struct packet_header) == 8,
               "packet_header ABI size changed");
_Static_assert(offsetof(struct packet_header, length) == 4,
               "packet_header ABI offset changed");
~~~

Các assertion này phải gắn với ABI mục tiêu cụ thể. Nếu build cho nhiều kiến trúc có layout khác nhau, có thể dùng assertion theo target hoặc kiểm thử riêng cho từng ABI. Đừng ép một layout của nền tảng này thành tiêu chuẩn cho mọi nền tảng nếu hợp đồng không yêu cầu điều đó.

## Các lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| undefined reference khi link | Thiếu symbol, tên mangling khác, thư viện không được link | nm, readelf -Ws, kiểm tra linkage và thứ tự thư viện |
| undefined symbol khi chạy | Shared library thiếu symbol mà executable yêu cầu | readelf -d, readelf -Ws, SONAME và phiên bản thư viện |
| wrong ELF class hoặc sai machine | Trộn binary 32/64-bit hoặc kiến trúc khác | file, ELF header, target compiler |
| Hàm gọi được nhưng tham số sai | Calling convention hoặc kiểu tham số không khớp | Header, compiler flags, ABI target và disassembly |
| Field struct có giá trị vô lý | Offset, padding, packing hoặc kích thước kiểu khác | sizeof, offsetof, alignment và header hai phía |
| Crash khi free/delete | Bộ nhớ được cấp phát và giải phóng bởi allocator/runtime khác | Ownership contract và hàm destroy/release |
| Crash khi virtual call | Class layout, vtable hoặc compiler ABI không khớp | Compiler, standard library, class hierarchy và symbol |
| Exception làm terminate | Exception/unwind runtime không tương thích hoặc exception vượt biên | Catch exception trong module, kiểm tra runtime và unwind metadata |
| Plugin không load | Export symbol, object format, architecture hoặc dependency sai | file, readelf, loader log và symbol table |
| Chạy được ở máy build nhưng lỗi ở máy khác | Loader tìm thư viện khác, SONAME/dependency hoặc OS ABI khác | ldd, search path, package version và runtime environment |

### Ví dụ: nâng cấp thư viện làm hỏng client cũ

Giả sử phiên bản 1 có public struct:

~~~c
struct image_info {
    uint32_t width;
    uint32_t height;
};
~~~

Client cũ biên dịch và cấp phát đúng 8 byte cho struct. Phiên bản 2 thêm field:

~~~c
struct image_info {
    uint32_t width;
    uint32_t height;
    uint64_t stride;
};
~~~

Mã nguồn client khi build lại với header mới có thể hoạt động. Nhưng executable cũ vẫn chỉ cấp phát 8 byte. Nếu thư viện phiên bản 2 ghi cả stride vào struct mà không biết kích thước client cung cấp, nó ghi vượt vùng nhớ và có thể làm hỏng dữ liệu lân cận.

Các cách thiết kế an toàn hơn:

- dùng opaque handle và hàm getter để client không phụ thuộc layout;
- giữ struct v1 và tạo struct v2 cùng API mới;
- dùng trường size/version và chỉ đọc/ghi phần mà hai bên đã thỏa thuận;
- cung cấp hàm tạo/hủy và copy dữ liệu qua buffer do client cấp với capacity rõ ràng.

Đây là lý do thay đổi header và thay đổi ABI cần được xem xét riêng. Biên dịch lại toàn bộ có thể che giấu lỗi tương thích mà người dùng binary cũ vẫn gặp.

## Phạm vi tương thích: CPU, hệ điều hành và runtime

ABI thường gắn với một tổ hợp cụ thể gồm kiến trúc CPU, hệ điều hành, định dạng object, calling convention, compiler ABI và runtime. Một shared library Linux x86-64 không thể mặc nhiên nạp vào Windows x64 hoặc Linux AArch64 chỉ vì mã nguồn giống nhau.

Khi phân phối binary, cần xác định:

- kiến trúc và instruction set tối thiểu;
- hệ điều hành và phiên bản ABI hệ thống;
- object format và dynamic loader;
- calling convention và data model;
- phiên bản compiler runtime và standard library;
- shared library dependency và symbol version;
- yêu cầu alignment, endianness và tính năng CPU;
- chính sách hỗ trợ các phiên bản cũ của client.

Cross-compilation tạo binary cho target khác host. Compiler, linker và sysroot phải cùng mô tả ABI của target. Dùng nhầm header host hoặc link nhầm thư viện host có thể tạo binary build thành công nhưng không chạy đúng trên thiết bị đích.

Container không tự giải quyết mọi vấn đề ABI. Container thường chia sẻ kernel host; image có user-space library riêng nhưng vẫn phải tương thích kiến trúc CPU, kernel ABI và các interface host mà ứng dụng sử dụng. Một image x86-64 không chạy trực tiếp trên CPU ARM64 nếu không có binary phù hợp hoặc lớp giả lập/translation tương ứng.

## Ghi nhớ

ABI là hợp đồng nhị phân giữa các thành phần đã biên dịch. Nó bao gồm calling convention, kiểu dữ liệu, layout và alignment, symbol naming, object format, linking, runtime, exception và quy ước hệ điều hành. API giống nhau không bảo đảm ABI giống nhau; build thành công cũng không bảo đảm binary cũ chạy đúng với thư viện mới.

Struct layout phụ thuộc padding, alignment, data model và ABI. Pointer, long, enum, bitfield và endianness không nên được giả định giống nhau trên mọi nền tảng. Không gửi nguyên struct native qua network như một wire format portable; hãy serialize theo định dạng được đặc tả.

Dynamic linking giúp chia sẻ và cập nhật thư viện, nhưng đòi hỏi quản lý SONAME, symbol version và dependency. C++ ABI còn phụ thuộc name mangling, class layout, vtable, exception, standard library và allocator. Với plugin hoặc FFI, C interface, opaque handle, kiểu có độ rộng xác định, ownership rõ ràng và struct size/version thường tạo ranh giới bền hơn.

Muốn giữ binary compatibility, cần kiểm tra ABI diff, symbol export, layout, loader dependency và chạy executable cũ với thư viện mới. Phải xác định rõ target CPU, OS, compiler ABI và runtime trước khi phát hành. Versioning là cam kết kỹ thuật được kiểm chứng bằng công cụ và test, không chỉ là con số phiên bản.
