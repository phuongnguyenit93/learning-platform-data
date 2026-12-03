# Không tương thích nhị phân khi thay đổi kiến trúc hoặc hợp đồng

## 1. Vì sao hai thành phần cùng “hiểu API” vẫn có thể không chạy cùng nhau?

Hai thành phần phần mềm có thể thống nhất về ý nghĩa nghiệp vụ của một hàm nhưng vẫn không gọi được nhau ở mức nhị phân. Một bên có thể truyền tham số qua register, bên kia lại đọc tham số từ stack; một bên xem trường đầu tiên của cấu trúc nằm ở offset 8, bên kia đặt nó ở offset 4; một bên tạo mã máy cho kiến trúc CPU này, bên kia chạy trên kiến trúc khác. Khi đó source code hoặc tài liệu API có vẻ tương thích, nhưng binary được tạo ra không còn tuân theo cùng một hợp đồng.

**ABI (Application Binary Interface)** là tập quy ước ở mức nhị phân để các thành phần đã biên dịch có thể tương tác. ABI có thể quy định calling convention, cách truyền và trả giá trị, layout dữ liệu, alignment, symbol naming, object format, quy tắc linking/loading, exception/unwinding, TLS và những chi tiết phụ thuộc nền tảng.

**Không tương thích nhị phân (binary incompatibility)** xảy ra khi một binary được xây theo một hợp đồng không còn khớp với thành phần, runtime, thư viện, hệ điều hành hoặc kiến trúc mà nó đang tương tác. Thay đổi kiến trúc máy hoặc thay đổi hợp đồng ABI đều có thể gây ra lỗi, dù source code chưa chắc đã thay đổi.

Bài học thuộc chương **ABI và tương tác** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Trọng tâm là hiểu vì sao binary phụ thuộc kiến trúc và ABI, nhận diện các dạng thay đổi phá vỡ tương thích, và chọn cách versioning, đóng gói, rebuild hoặc tạo boundary ổn định.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **API** | Hợp đồng ở mức source hoặc giao diện logic mà caller sử dụng |
| **ABI** | Hợp đồng ở mức nhị phân giữa caller, callee, runtime, thư viện và hệ điều hành |
| **ISA** | Tập lệnh mà CPU có thể thực thi |
| **Calling convention** | Quy tắc truyền tham số, trả kết quả, dùng register, stack và bảo toàn trạng thái |
| **Data layout** | Cách field được bố trí trong bộ nhớ, gồm offset, size và alignment |
| **Object format** | Định dạng file object/executable/shared library |
| **Symbol** | Tên định danh của hàm hoặc dữ liệu ở mức linker/loader |
| **Binary compatibility** | Khả năng binary đã build tiếp tục tương tác/chạy đúng với phiên bản môi trường hoặc thành phần mới |
| **Wire protocol** | Hợp đồng biểu diễn dữ liệu khi trao đổi qua process/máy, độc lập với layout RAM nếu được thiết kế đúng |
| **Rebuild** | Biên dịch lại binary từ source theo target ABI/architecture mới |

**ABI không phải ISA.** ISA mô tả CPU hiểu những instruction nào; ABI mô tả các binary dùng instruction và trao đổi dữ liệu với nhau theo quy ước nào. Hai CPU có thể cùng ISA nhưng dùng ABI khác; một ABI có thể có các biến thể theo OS, compiler hoặc mục tiêu triển khai.

## 2. Phân biệt API, ABI, ISA và wire protocol

Bốn khái niệm thường liên quan nhưng trả lời các câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **API** | Developer viết source gọi thành phần như thế nào? | Hàm `open_resource(path)` và kiểu tham số công khai |
| **ABI** | Binary gọi hàm, truyền dữ liệu và liên kết symbol ra sao? | Register/stack convention, struct layout, symbol naming |
| **ISA** | CPU thực thi instruction nào? | x86-64, AArch64, RISC-V |
| **Wire protocol** | Các process/máy mã hóa và trao đổi message ra sao? | Header length, field encoding, byte order, version |

API có thể giữ nguyên nhưng ABI thay đổi nếu compiler đổi cách truyền struct hoặc thay đổi layout. ABI có thể giữ nguyên trong khi implementation nội bộ được tối ưu. Wire protocol có thể tương thích giữa hai kiến trúc khác nhau nếu dữ liệu được serialize theo format độc lập với memory layout.

### 2.1. Source compatibility không phải binary compatibility

Một thay đổi có thể khiến source cũ không biên dịch được nhưng binary cũ vẫn chạy với thư viện mới, nếu ABI được giữ nguyên. Ngược lại, source code vẫn biên dịch được sau khi nâng compiler nhưng binary mới có thể không tương thích với plugin cũ nếu ABI đã đổi.

### 2.2. API ổn định không bảo đảm ABI ổn định

Một thư viện có thể giữ nguyên tên hàm và tài liệu API nhưng đổi:

- Calling convention.
- Kích thước hoặc layout của kiểu dữ liệu công khai.
- Cách truyền struct theo giá trị.
- Symbol mangling.
- Cơ chế exception hoặc runtime type information.
- Phiên bản symbol hoặc dependency runtime.

Do đó, đánh giá compatibility phải kiểm tra binary contract, không chỉ so sánh header hoặc tài liệu API.

### 2.3. ABI ổn định không bảo đảm wire protocol ổn định

Hai process cùng dùng một ABI vẫn có thể gửi message không tương thích nếu schema hoặc encoding thay đổi. Ngược lại, hai process khác kiến trúc và ABI vẫn có thể giao tiếp qua wire protocol tương thích. Không nên dùng layout struct trong RAM làm wire format mặc định.

## 3. Kiến trúc CPU và binary được tạo ra

### 3.1. ISA quyết định instruction có thể thực thi

Compiler hoặc assembler tạo instruction cho một target architecture. Binary chứa instruction mà CPU đích phải hiểu. Binary build cho một ISA không tự động chạy trên ISA khác.

Ví dụ:

- Binary x86-64 chứa instruction thuộc kiến trúc x86-64.
- Binary AArch64 chứa instruction thuộc kiến trúc ARM 64-bit.
- Binary RISC-V phụ thuộc base ISA và các extension được chọn.

Một CPU khác kiến trúc có thể không hiểu instruction trong binary. Cần binary build riêng, lớp translation/emulation hoặc runtime có khả năng thực thi format trung gian phù hợp.

### 3.2. Cùng họ kiến trúc vẫn có feature khác nhau

Hai CPU cùng ISA cơ bản có thể hỗ trợ tập extension khác nhau. Binary được build với yêu cầu SIMD hoặc instruction extension mới có thể chạy trên máy không hỗ trợ feature đó và gặp illegal instruction.

Một ứng dụng phân phối rộng có thể:

- Build cho baseline ISA chung thấp nhất.
- Kiểm tra CPU feature rồi chọn implementation phù hợp.
- Đóng gói nhiều code path hoặc nhiều binary.
- Dùng dispatch động theo feature detection.

Không nên mặc định mọi CPU mang cùng tên kiến trúc đều hỗ trợ cùng extension.

### 3.3. Word size và pointer width

Kiến trúc 32-bit và 64-bit thường khác kích thước pointer và có thể khác kích thước các kiểu nguyên thủy phụ thuộc nền tảng. Điều này ảnh hưởng:

- Kích thước struct chứa pointer.
- Offset của field tiếp theo.
- Kích thước integer dùng để lưu địa chỉ.
- Calling convention và cách trả giá trị.
- Kích thước address space.
- Binary interface với thư viện hệ thống.

Không được cắt pointer 64-bit xuống 32-bit hoặc serialize địa chỉ bộ nhớ rồi dùng lại trên process/architecture khác.

## 4. Endianness, alignment và data layout

### 4.1. Endianness

Endianness quy định thứ tự byte của một giá trị nhiều byte trong bộ nhớ:

~~~text
Giá trị 0x12345678

Big-endian:
    12 34 56 78

Little-endian:
    78 56 34 12
~~~

Nếu hai binary trao đổi raw memory hoặc ghi struct trực tiếp ra file, khác biệt endianness có thể làm dữ liệu bị hiểu sai. Wire protocol nên định nghĩa byte order rõ ràng, ví dụ network byte order, thay vì dựa vào native representation.

### 4.2. Alignment

CPU/ABI có thể yêu cầu một kiểu dữ liệu được đặt tại địa chỉ chia hết cho một giá trị alignment. Compiler có thể chèn padding giữa field hoặc cuối struct để đáp ứng yêu cầu này.

~~~text
struct Example:
    uint8  kind
    uint64 value
    uint16 flags
~~~

Layout có thể chứa padding giữa `kind` và `value`, cũng như padding cuối struct. Kích thước và offset phụ thuộc ABI, compiler options, packing directives và alignment rules.

### 4.3. Thay đổi field có thể đổi layout

Thêm field, đổi thứ tự field, đổi kiểu hoặc packing có thể thay đổi:

- `sizeof` của struct.
- `alignof` của struct.
- Offset của field.
- Cách struct được truyền qua register hay stack.
- Cách caller cấp phát và callee đọc vùng nhớ.

Một binary cũ có thể cấp phát object theo layout cũ trong khi thư viện mới đọc theo layout mới, dẫn tới đọc sai field hoặc truy cập vượt vùng nhớ.

### 4.4. Padding không phải vùng dữ liệu ổn định

Padding có thể chứa byte không xác định hoặc thay đổi giữa compiler/build. Không nên so sánh struct bằng cách so sánh toàn bộ byte nếu padding không được chuẩn hóa; cũng không nên ghi raw struct làm định dạng lưu trữ lâu dài.

## 5. Calling convention: caller và callee phải thống nhất

Calling convention định nghĩa cách một hàm được gọi ở mức máy:

- Tham số được đặt trong register nào hoặc trên stack.
- Giá trị trả về nằm ở register hay vùng nhớ do caller cấp.
- Register nào caller-saved và callee-saved.
- Stack alignment và quy tắc quản lý stack frame.
- Cách truyền struct, vector, floating-point và variadic arguments.
- Cách xử lý return address, unwind metadata và exception propagation.

### 5.1. Mismatch gây lỗi như thế nào?

Giả sử caller đặt tham số đầu vào register A, nhưng callee đọc tham số đó từ register B. Cả hai binary có thể hợp lệ riêng lẻ, nhưng khi ghép lại, callee nhận giá trị sai.

Một mismatch khác có thể xảy ra khi caller nghĩ callee bảo toàn register X nhưng callee lại ghi đè. Caller tiếp tục dùng giá trị cũ trong X và nhận kết quả sai ở một vị trí tưởng như không liên quan.

### 5.2. Return value và hidden parameter

Một số ABI trả struct nhỏ bằng register, struct lớn qua vùng nhớ do caller cấp và truyền thêm hidden pointer. Nếu caller/callee không thống nhất quy tắc, stack/register state bị lệch và kết quả không hợp lệ.

### 5.3. Variadic function

Hàm nhận số lượng tham số thay đổi có thể dùng quy tắc riêng cho register và stack arguments, đặc biệt với floating-point. Nếu caller và callee không cùng hiểu ABI variadic, dữ liệu có thể bị đọc sai dù kiểu tham số nhìn qua có vẻ phù hợp.

### 5.4. Calling convention có thể là một phần của API công khai

Một thư viện plugin, callback hoặc FFI cần công bố calling convention chính xác. Không được giả định convention mặc định của compiler này giống compiler khác hoặc giống convention của OS.

## 6. Kiểu dữ liệu và layout phụ thuộc nền tảng

Một số kiểu có kích thước hoặc biểu diễn phụ thuộc ABI:

| Kiểu/thuộc tính | Vì sao có thể khác |
|---|---|
| Pointer/reference | Phụ thuộc address width và ABI |
| `long` hoặc kiểu integer native | Kích thước phụ thuộc data model của nền tảng |
| `size_t` | Được thiết kế để biểu diễn kích thước/độ dài phù hợp address space |
| Enum | Kích thước có thể phụ thuộc compiler option/ABI |
| `bool` | Representation và alignment phụ thuộc ABI/language contract |
| Floating-point | Quy tắc truyền, alignment, representation và calling convention |
| Vector/SIMD type | Yêu cầu alignment và register class đặc thù |
| Function pointer | Representation/calling convention có thể khác data pointer |

### 6.1. Data model ILP32, LP64 và LLP64

Một số hệ thống dùng các data model phổ biến:

| Data model | `int` | `long` | Pointer |
|---|---:|---:|---:|
| **ILP32** | 32 bit | 32 bit | 32 bit |
| **LP64** | 32 bit | 64 bit | 64 bit |
| **LLP64** | 32 bit | 32 bit | 64 bit |

Bảng là các mô hình thường gặp, không phải quy tắc cho mọi nền tảng. Code giả định `long` luôn bằng pointer width có thể chạy ở một hệ nhưng hỏng ở hệ khác. Dùng kiểu có độ rộng xác định cho dữ liệu có contract cố định và kiểu native phù hợp cho size/address theo API.

### 6.2. Floating-point ABI

ABI có thể quy định floating-point arguments được truyền qua floating-point registers hay general-purpose registers, cách trả kết quả, alignment và cách xử lý một số kiểu vector. Hai thành phần build với floating-point ABI khác nhau có thể không gọi được nhau dù cùng ISA.

### 6.3. Bitfield và enum

Layout bitfield, signedness, enum width và packing có thể phụ thuộc compiler/ABI. Nếu các kiểu này xuất hiện trong public binary interface, cần quy định rõ hoặc tránh phơi bày chúng qua boundary ổn định.

## 7. Symbol naming, object format và linker

### 7.1. Symbol là điểm kết nối giữa binary

Object file và shared library chứa symbol để linker/loader tìm hàm hoặc dữ liệu. Nếu tên symbol, visibility hoặc version thay đổi, binary consumer có thể không tìm thấy symbol mà nó mong đợi.

### 7.2. Name mangling

Một số ngôn ngữ hoặc compiler mã hóa tên hàm, namespace, overload và kiểu tham số thành symbol name. Quy tắc mangling có thể khác giữa compiler hoặc phiên bản ABI. Hai hàm có cùng tên source vẫn có thể có symbol name khác.

Một boundary dùng C ABI thường được chọn để giảm phụ thuộc vào name mangling của C++ hoặc ngôn ngữ khác, nhưng vẫn cần thống nhất calling convention, type layout và symbol export.

### 7.3. Object format

Executable/shared library có thể dùng định dạng khác nhau, ví dụ ELF, PE/COFF hoặc Mach-O. Loader của hệ điều hành cần hiểu định dạng, relocation, symbol table và metadata tương ứng.

Binary đúng ISA nhưng sai object format hoặc OS ABI vẫn không thể được loader nạp trực tiếp.

### 7.4. Dynamic linking và symbol versioning

Một chương trình có thể liên kết động tới shared library. Khi runtime loader tìm dependency, nó cần tìm được library phù hợp và symbol có version/contract mà binary yêu cầu.

Thay đổi symbol bị xóa, đổi version, đổi visibility hoặc đổi ABI của function có thể làm chương trình cũ không load được hoặc lỗi khi gọi. Symbol versioning giúp duy trì nhiều phiên bản contract trong một số hệ thống, nhưng cần được quản lý có chủ đích.

## 8. Shared library: thay đổi nào phá binary cũ?

Một shared library có thể thay implementation nội bộ mà giữ ABI, nhưng các thay đổi sau thường có nguy cơ phá tương thích:

- Xóa hoặc đổi tên exported symbol.
- Đổi signature ở mức ABI.
- Đổi calling convention.
- Đổi layout của kiểu công khai.
- Đổi size/alignment của struct caller cấp phát.
- Đổi cách sở hữu hoặc giải phóng memory.
- Đổi semantics exception/unwinding qua boundary.
- Đổi dependency hoặc minimum runtime/OS version.

### 8.1. Thêm hàm mới thường ít rủi ro hơn

Thêm symbol mới mà không đổi symbol/contract cũ thường có thể giữ binary compatibility cho consumer cũ. Nhưng vẫn cần xem symbol table, versioning, loader behavior và dependency.

### 8.2. Đổi implementation không nhất thiết phá ABI

Có thể thay thuật toán, cấu trúc dữ liệu nội bộ hoặc cách quản lý cache mà không làm đổi ABI nếu layout và contract bên ngoài được giữ nguyên. Đây là lý do opaque handle hữu ích: consumer không phụ thuộc cấu trúc nội bộ.

### 8.3. Semantics cũng là một phần của hợp đồng

Một thay đổi không làm đổi calling convention vẫn có thể phá compatibility thực tế nếu hàm đổi ownership, thread-safety, callback timing hoặc quy tắc lifetime. ABI thường nói tới binary contract, nhưng khả năng tương tác đúng còn cần semantics ổn định.

## 9. Struct, class, vtable và callback

### 9.1. Struct công khai

Nếu caller tự cấp phát struct rồi truyền pointer cho thư viện, cả hai phải thống nhất size, alignment và field offsets. Thêm field vào cuối struct không tự động an toàn: caller cũ có thể cấp phát struct ngắn hơn, trong khi library mới đọc field mới ở ngoài vùng nhớ.

### 9.2. Class layout và vtable

Trong ABI của một số ngôn ngữ hướng đối tượng, class có thể chứa vtable pointer, base-class subobject, virtual base metadata và field theo layout compiler. Thêm virtual method hoặc đổi inheritance có thể thay đổi vtable layout và vị trí slot.

Binary consumer cũ gọi slot theo layout cũ có thể gọi nhầm function khi library mới đổi vtable. Chi tiết phụ thuộc ABI của ngôn ngữ/compiler.

### 9.3. Callback và function pointer

Callback cần thống nhất:

- Function signature và calling convention.
- Kiểu dữ liệu của context/user-data pointer.
- Thread/execution context gọi callback.
- Callback có thể được gọi đồng bộ hay bất đồng bộ.
- Lifetime của context và thời điểm unregister.
- Quy tắc error/exception qua callback boundary.

Nếu một bên hủy context trong khi bên kia còn giữ callback, lỗi có thể xảy ra dù function pointer vẫn có địa chỉ hợp lệ.

### 9.4. Không để exception tùy tiện đi qua ABI boundary

Exception propagation qua binary boundary phụ thuộc runtime, compiler ABI và unwind metadata. Nếu hai thành phần không cùng contract, stack unwinding có thể không hoạt động đúng. Một boundary ổn định thường bắt exception ở phía sở hữu runtime rồi chuyển thành error code/result theo giao diện đã định nghĩa.

## 10. Memory ownership và allocator compatibility

Một ABI contract cần nói rõ ai cấp phát và ai giải phóng bộ nhớ:

- Caller cấp phát, callee chỉ ghi vào buffer.
- Callee tạo object và cung cấp hàm destroy tương ứng.
- Hai bên dùng chung allocator/runtime đã thống nhất.
- Object được giữ opaque và chỉ truy cập qua API.

### 10.1. Vì sao allocate ở một bên, free ở bên kia có thể nguy hiểm?

Hai module có thể dùng allocator khác nhau, heap khác nhau hoặc runtime khác nhau. Nếu module A cấp phát object nhưng module B giải phóng bằng allocator không tương thích, heap metadata có thể bị hỏng.

### 10.2. API tạo/hủy cặp đôi

Một boundary có thể cung cấp:

~~~text
library_create(options) -> handle
library_use(handle, ...)
library_destroy(handle)
~~~

Handle opaque giúp library sở hữu layout và allocator nội bộ. Consumer không tự `free` vùng nhớ mà library cấp; nó gọi hàm destroy do library cung cấp.

### 10.3. Ownership phải bao gồm callback và buffer

Ngoài object chính, cần quy định ai sở hữu buffer, string, callback context, error object và memory được trả về. Nếu buffer chỉ hợp lệ trong thời gian callback, consumer không được giữ pointer sau callback.

## 11. Thay đổi kiến trúc: cùng source nhưng binary khác

Khi chuyển từ một architecture hoặc ABI sang architecture khác, source code có thể cần được rebuild:

~~~text
Source code
    |
    +--> Compiler target A --> Binary A
    |
    +--> Compiler target B --> Binary B
~~~

Binary A không tự biến thành Binary B. Quá trình rebuild có thể cần:

- Compiler/toolchain hỗ trợ target mới.
- Header và system library cho target.
- Dependency được build đúng architecture.
- Linker và object format phù hợp.
- Runtime/OS ABI tương ứng.
- Kiểm thử trên phần cứng hoặc emulator mục tiêu.

### 11.1. Cross-compilation

Cross-compiler chạy trên host nhưng tạo binary cho target khác. Cần phân biệt build machine, host machine và target machine theo vai trò của toolchain. Build thành công không chứng minh binary chạy được trên target nếu sysroot, ABI hoặc dependency sai.

### 11.2. Fat binary và multi-architecture package

Một số nền tảng cho phép đóng gói nhiều slice/architecture trong cùng package hoặc executable container. Loader chọn slice phù hợp. Package vẫn cần metadata đúng, dependency tương thích và test cho từng target.

### 11.3. Emulation và binary translation

Emulator hoặc translation layer có thể chạy binary của ISA khác bằng cách mô phỏng/chuyển đổi instruction và một phần môi trường ABI. Nó không bảo đảm mọi binary đều tương thích: system call, device interface, CPU feature, timing và binary dependency vẫn có thể khác.

## 12. OS ABI và system call boundary

Binary không chỉ tương tác với thư viện mà còn với hệ điều hành:

- System call number và calling convention.
- Cách truyền pointer/structure qua kernel boundary.
- Kiểu dữ liệu và alignment của system interface.
- Signal, thread, TLS và process startup conventions.
- Executable loader và dynamic linker behavior.

Một binary có thể đúng ISA nhưng không chạy trên OS khác vì system call interface, object format hoặc runtime dependency không tương thích.

### 12.1. User-space ABI và kernel ABI

ABI giữa application và shared library trong user space không nhất thiết giống ABI của system call. Thay đổi kernel internal function không nhất thiết phá user-space ABI nếu kernel giữ system-call contract. Ngược lại, một system call hoặc structure công khai thay đổi không tương thích có thể ảnh hưởng binary.

### 12.2. Syscall không phải API portable

Ứng dụng thường nên dùng OS API hoặc runtime wrapper phù hợp thay vì hard-code system call number/structure nếu không cần lập trình mức thấp. Wrapper giúp che một phần khác biệt giữa OS version và architecture, nhưng vẫn có contract riêng.

## 13. FFI và ranh giới giữa các runtime

Foreign Function Interface (FFI) cho phép thành phần được xây bằng các ngôn ngữ/runtime khác nhau gọi nhau. FFI thường dựa trên ABI chung, ví dụ một C-compatible interface hoặc protocol khác.

### 13.1. Những điều FFI phải thống nhất

- Calling convention.
- Kiểu số nguyên có độ rộng rõ.
- Pointer/reference và ownership.
- String encoding và length.
- Struct layout và alignment.
- Callback signature và lifetime.
- Error/status representation.
- Threading và synchronization.
- Exception không được vượt boundary nếu hai runtime không chia sẻ unwind contract.

### 13.2. C ABI thường dùng làm boundary

C ABI được dùng rộng rãi làm giao diện nhị phân giữa nhiều toolchain vì quy ước tương đối đơn giản và được nhiều runtime hỗ trợ. Tuy nhiên, “dùng C ABI” không tự giải quyết mọi vấn đề: vẫn cần quy định compiler target, data layout, calling convention, ownership, versioning và semantics.

### 13.3. Chuyển kiểu ở boundary

Không nên truyền trực tiếp object phức tạp có layout nội bộ của runtime này sang runtime khác. Thay vào đó, chuyển thành kiểu scalar có độ rộng xác định, opaque handle hoặc cấu trúc wire-like được định nghĩa rõ.

## 14. Binary compatibility qua plugin và extension

Plugin thường được nạp động vào process host. Hai bên cần tương thích không chỉ về ABI mà còn về lifecycle:

- Plugin entry point và symbol export.
- ABI version mà plugin yêu cầu.
- Kích thước/version của function table.
- Host/plugin dùng chung runtime hay tách runtime.
- Memory ownership và allocator.
- Callback threading và reentrancy.
- Unload behavior và resource cleanup.
- CPU feature và OS minimum version.

### 14.1. Version handshake

Host có thể hỏi plugin về ABI version hoặc capability trước khi gọi các entry point còn lại. Nếu version không tương thích, host từ chối load hoặc dùng adapter phù hợp.

### 14.2. Capability negotiation

Thay vì chỉ so sánh một version nguyên, hai bên có thể thương lượng tập capability: plugin hỗ trợ asynchronous callback, compression, streaming hoặc feature version nào. Capability phải được định nghĩa ổn định và có quy tắc fallback.

### 14.3. Không unload khi callback còn hoạt động

Nếu host unload plugin trong khi worker hoặc callback vẫn chạy code của plugin, process có thể nhảy vào vùng code đã được unmap. Cần shutdown protocol: ngừng nhận việc, hủy/hoàn tất callback, chờ in-flight call kết thúc rồi mới unload.

## 15. Binary compatibility và wire compatibility

Hai loại tương thích này phục vụ boundary khác nhau:

| Thuộc tính | Binary compatibility | Wire compatibility |
|---|---|---|
| Boundary | Trong cùng process hoặc giữa binary/library theo ABI | Giữa process/máy qua dữ liệu trao đổi |
| Phụ thuộc | ISA, OS ABI, calling convention, layout, symbol | Encoding, field schema, framing, version |
| Pointer | Có thể xuất hiện trong interface nội bộ nhưng phụ thuộc address space | Không nên truyền raw pointer |
| Endianness | Có thể phụ thuộc native representation | Phải quy định trong wire format |
| Rebuild | Có thể cần khi ABI/architecture đổi | Không nhất thiết nếu wire contract giữ nguyên |
| Ví dụ | Plugin và host cùng process | Client/server qua RPC |

Một ứng dụng có thể chuyển từ plugin ABI sang process boundary với IPC/RPC để giảm phụ thuộc binary giữa các runtime. Đổi lại, cần serialization, protocol versioning, authentication, latency và failure handling.

### 15.1. Không serialize raw memory layout

Ghi trực tiếp bytes của struct có thể mang padding, pointer, enum width và endianness của máy hiện tại. Khi đọc ở architecture khác hoặc phiên bản khác, dữ liệu có thể không còn ý nghĩa.

Wire format nên encode field theo kiểu và byte order xác định, có length/version, và không chứa địa chỉ bộ nhớ của process gửi.

## 16. Phân loại thay đổi theo nguy cơ phá tương thích

| Thay đổi | Nguy cơ ABI | Lý do |
|---|---|---|
| Đổi implementation nội bộ, giữ public layout/symbol | Thấp hơn | Caller không phụ thuộc chi tiết nội bộ |
| Thêm exported function mới | Thường thấp với consumer cũ | Symbol cũ còn nguyên; vẫn cần kiểm tra dependency |
| Xóa/đổi tên symbol | Cao | Binary cũ không resolve được symbol |
| Đổi calling convention | Rất cao | Caller/callee truyền dữ liệu khác cách |
| Đổi struct field hoặc packing | Cao | Offset/size/alignment có thể đổi |
| Thêm field vào struct công khai | Có thể cao | Caller cũ cấp phát kích thước cũ |
| Đổi kiểu trả về hoặc tham số | Cao | Register/stack/hidden return convention có thể đổi |
| Đổi allocator ownership | Cao | Hai bên có thể giải phóng sai heap |
| Đổi C++ class/vtable layout | Cao | Slot và object layout có thể đổi |
| Đổi ISA target | Rất cao với binary hiện có | CPU/loader có thể không thực thi binary |
| Đổi endianness/data model | Cao nếu dùng raw representation | Byte order và kích thước kiểu khác |
| Đổi wire field có backward-compatible rule | Tùy schema | Consumer cũ có thể bỏ qua field mới hoặc không hiểu field bắt buộc |

Mức nguy cơ còn phụ thuộc contract cụ thể, platform và cách API được sử dụng. Bảng dùng để sàng lọc thay đổi, không thay thế ABI diff và integration testing.

## 17. Thiết kế ABI ổn định hơn

### 17.1. Dùng opaque handle

Thay vì công khai struct nội bộ:

~~~text
// Public interface
typedef opaque_handle Resource;

Resource* resource_create(options);
status resource_read(Resource*, buffer, capacity, out_length);
void resource_destroy(Resource*);
~~~

Library giữ quyền kiểm soát layout và có thể thay đổi implementation mà không buộc caller biết kích thước struct nội bộ. Cần quy định ownership, thread-safety và lifetime của handle.

### 17.2. Versioned struct và size field

Nếu cần public struct, có thể thêm `struct_size` hoặc `version`:

~~~text
struct Options:
    uint32 struct_size
    uint32 version
    uint32 flags
    uint32 timeout_ms
    // field mới có thể được thêm sau
~~~

Library chỉ đọc field nằm trong phần caller khai báo có sẵn. Cách này hỗ trợ mở rộng theo hướng tương thích nếu quy tắc field, default và size được thiết kế ngay từ đầu. Nó không tự làm mọi thay đổi an toàn; đổi offset của prefix hoặc thay semantics field cũ vẫn có thể phá ABI.

### 17.3. Dùng kiểu có độ rộng xác định

Với interface công khai, ưu tiên kiểu số nguyên có độ rộng xác định khi giá trị có contract cố định. Dùng kiểu native như `size_t` khi ý nghĩa thực sự là kích thước trong address space của process và hai bên đã thống nhất ABI.

### 17.4. Giữ boundary đơn giản

Boundary càng ít phơi bày chi tiết runtime càng dễ duy trì:

- Scalar và buffer pointer với length rõ ràng.
- Opaque handles.
- Function table có version/size.
- Error/status code ổn định.
- API create/use/destroy.
- Không để exception hoặc object runtime nội bộ vượt qua boundary.

### 17.5. Tách ABI version khỏi product version

Một phiên bản sản phẩm có thể thêm tính năng nhưng giữ ABI. Ngược lại, một bản vá nhỏ có thể vô tình phá ABI do đổi compiler flag hoặc dependency. Nên quản lý ABI version/compatibility policy riêng, kèm build metadata và test.

## 18. Chiến lược khi cần thay đổi ABI

Khi không thể giữ ABI cũ, có một số hướng:

1. **Rebuild toàn bộ consumer:** phù hợp khi kiểm soát source và deployment cùng lúc.
2. **Side-by-side versions:** cài nhiều phiên bản thư viện với SONAME/symbol namespace khác nhau.
3. **Compatibility shim/adapter:** chuyển đổi giữa ABI cũ và ABI mới.
4. **Stable C facade:** giữ một boundary C ổn định, implementation bên trong có thể thay đổi.
5. **Process boundary:** tách thành phần thành process riêng và giao tiếp bằng IPC/RPC.
6. **Emulation/translation:** dùng khi cần chạy binary của ISA khác và nền tảng hỗ trợ.
7. **Multi-architecture packaging:** phân phối nhiều binary slice cho các target khác nhau.

Không có phương án nào miễn phí. Rebuild cần source/toolchain; side-by-side tăng chi phí vận hành; adapter cần bảo trì; process boundary thêm serialization và failure modes; emulation có thể giảm hiệu năng hoặc thiếu feature.

## 19. Kiểm tra và phát hiện binary incompatibility

### 19.1. ABI diff

Công cụ ABI analysis có thể so sánh hai phiên bản thư viện để phát hiện:

- Symbol bị xóa hoặc đổi.
- Function signature thay đổi.
- Struct/class size, alignment hoặc member offset thay đổi.
- Vtable hoặc inheritance layout thay đổi.
- Version metadata khác.

ABI diff giúp phát hiện thay đổi có nguy cơ phá binary nhưng không chứng minh toàn bộ semantics vẫn tương thích.

### 19.2. Build matrix

Kiểm thử nên bao gồm các tổ hợp:

| Chiều kiểm tra | Ví dụ |
|---|---|
| Architecture | x86-64, ARM64, 32-bit target nếu còn hỗ trợ |
| OS/ABI | Các hệ điều hành và ABI được công bố hỗ trợ |
| Compiler/toolchain | Phiên bản compiler được hỗ trợ |
| Runtime/library | Phiên bản runtime và shared dependencies |
| Consumer version | Binary cũ và binary mới |
| Plugin version | Host mới với plugin cũ và ngược lại |
| CPU feature | Baseline và extension tùy chọn |

### 19.3. Test compatibility theo chiều nâng cấp

Các tình huống cần thử:

- Binary cũ với shared library mới.
- Binary mới với library cũ nếu policy tuyên bố hỗ trợ.
- Plugin cũ trên host mới.
- Plugin mới trên host cũ.
- Binary chạy trên CPU chỉ có baseline ISA.
- Upgrade/rollback trong lúc process còn dùng library.
- Error path, callback và memory cleanup qua boundary.

### 19.4. Kiểm tra metadata artifact

Kiểm tra architecture, object format, ABI tag, minimum OS/runtime version, dynamic dependencies và CPU feature requirement trước khi triển khai. Tên file hoặc extension không đủ để xác định binary target.

## 20. Ví dụ: plugin cũ không tương thích với host mới

Giả sử host phiên bản 2 công bố:

~~~text
struct PluginApi:
    uint32 version
    function initialize
    function process
    function shutdown
~~~

Plugin cũ được build với layout function table chỉ có ba field theo ABI version 1. Host mới thêm field `configure` vào giữa `initialize` và `process`, rồi gọi theo layout mới. Plugin cũ có thể hiểu nhầm function pointer, gọi sai địa chỉ hoặc crash.

Thiết kế an toàn hơn:

- Giữ nguyên prefix của function table cũ.
- Thêm `struct_size`/ABI version.
- Chỉ truy cập field nếu kích thước/version cho phép.
- Có entry point handshake trước khi gọi function mới.
- Dùng capability negotiation để xác định feature thực sự hỗ trợ.
- Giữ adapter cho ABI cũ trong thời gian migration nếu cần.

## 21. Ví dụ: chuyển architecture nhưng giữ wire protocol

Một client x86-64 và server ARM64 không cần cùng ABI nếu chúng giao tiếp qua network protocol đã định nghĩa rõ:

~~~text
Request:
    version: uint16, big-endian
    length: uint32, big-endian
    operation: uint16
    payload: encoded fields
~~~

Mỗi phía deserialize bytes thành kiểu dữ liệu nội bộ của mình. Pointer width, struct padding và native endianness không được truyền trực tiếp. Nhờ vậy, hai binary có thể khác ISA/ABI nhưng vẫn tương tác nếu cùng hỗ trợ wire protocol version.

Protocol vẫn cần quy tắc versioning, field compatibility, maximum length, encoding và error mapping. Giữ wire format không tự bảo đảm semantics nghiệp vụ giống nhau.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “API không đổi thì binary chắc chắn tương thích.” | ABI có thể đổi dù source API giữ nguyên. |
| “ABI và ISA là một.” | ISA là tập lệnh CPU; ABI là quy ước tương tác giữa binary. |
| “Cùng x86-64 nghĩa là cùng ABI.” | OS, calling convention, object format, data model và toolchain vẫn có thể khác. |
| “Binary 64-bit chạy trên mọi CPU 64-bit.” | ISA extension, OS ABI và loader requirements có thể khác. |
| “Thêm field vào cuối struct luôn tương thích.” | Caller cũ có thể cấp phát struct ngắn hơn; cần version/size contract. |
| “Struct layout giống nhau vì field có cùng tên.” | Offset, padding, alignment và enum/bitfield representation có thể khác. |
| “Append field vào class không ảnh hưởng vtable.” | Thay đổi class/virtual layout có thể phá ABI tùy compiler ABI. |
| “C ABI tự giải quyết mọi interoperability.” | Vẫn cần thống nhất type width, ownership, calling convention, version và semantics. |
| “Binary cùng process thì có thể chia sẻ mọi pointer.” | Pointer chỉ có ý nghĩa trong address space và lifetime phù hợp; layout/runtime vẫn cần khớp. |
| “Ghi raw struct ra file là wire format.” | Padding, pointer, endianness và layout phụ thuộc ABI. |
| “TCP/RPC làm hai phía cần cùng ABI.” | Wire protocol đúng cách cho phép hai phía khác architecture/ABI. |
| “Thêm symbol mới luôn vô hại.” | Thường ít rủi ro nhưng vẫn phải xem symbol version, loader và dependency. |
| “Binary load được nghĩa là tương thích.” | Load thành công không chứng minh semantics, ownership hoặc callback contract đúng. |
| “Rebuild source là đủ.” | Cần đúng toolchain, target, sysroot, dependencies và kiểm thử trên target. |

## 23. Cách tư duy về binary incompatibility

~~~text
          COMPONENT BOUNDARY
                 |
        WHAT CONTRACT IS SHARED?
          /        |         \
        API       ABI     WIRE PROTOCOL
                   |
          ARCHITECTURE / OS
                   |
      CALLING CONVENTION + DATA LAYOUT
                   |
       SYMBOLS / LOADER / OWNERSHIP
                   |
          COMPATIBILITY CHECK
             /          \
          MATCH        MISMATCH
            |             |
         RUN/LOAD      REBUILD / ADAPT /
                       VERSION / ISOLATE
~~~

Binary incompatibility thường xuất hiện khi hai phía không còn thống nhất về ISA, OS ABI, calling convention, data layout, symbol hoặc ownership. Một thay đổi nhỏ trong source có thể làm thay đổi layout hoặc symbol; một thay đổi lớn trong implementation vẫn có thể giữ ABI nếu boundary được thiết kế ổn định. Wire protocol là một boundary khác, cho phép các binary khác architecture giao tiếp nếu schema và encoding tương thích.

Khi thay đổi kiến trúc hoặc hợp đồng, hãy xác định **binary nào được build cho target nào, ABI version nào được công bố, caller/callee truyền dữ liệu ra sao, kiểu công khai có layout phụ thuộc nền tảng không, ai sở hữu memory, loader cần symbol/dependency nào và consumer cũ có còn được hỗ trợ không**. Dùng ABI diff, build matrix, version handshake và test nâng cấp hai chiều giúp phát hiện sớm lỗi tương tác trước khi triển khai, trong runtime phần mềm nói chung và độc lập với một ngôn ngữ lập trình cụ thể.
