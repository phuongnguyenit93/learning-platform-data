# Truyền tham số, giá trị trả về và bố trí dữ liệu qua ranh giới

Khi một thành phần gọi hàm nằm trong một module khác, một thư viện được biên dịch riêng, một plugin hoặc một runtime khác, hai phía phải thống nhất cách biểu diễn lời gọi ở mức máy. Bên gọi phải biết tham số nằm ở đâu; bên nhận phải biết đọc chúng như thế nào; cả hai phải hiểu giá trị trả về, cách bố trí struct, kích thước kiểu dữ liệu, alignment, ownership và lifetime của vùng nhớ. Nếu hai phía hiểu khác nhau, chương trình có thể biên dịch thành công nhưng vẫn đọc sai dữ liệu, phá hỏng stack hoặc giải phóng tài nguyên sai cách.

**ABI (Application Binary Interface)** là tập quy ước nhị phân cho phép các thành phần đã biên dịch tương tác với nhau. Bài học này tập trung vào ba phần đặc biệt quan trọng của ABI: **truyền tham số**, **trả giá trị** và **bố trí dữ liệu** qua ranh giới giữa module, thư viện, ngôn ngữ hoặc runtime.

Bài học thuộc chương **ABI và tương tác** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ dùng mô hình gọi hàm và cấu trúc dữ liệu phổ biến; quy tắc cụ thể phụ thuộc CPU, hệ điều hành, compiler, ABI, object format và runtime.

## 1. Ranh giới nhị phân xuất hiện ở đâu?

Một chương trình có thể được chia thành nhiều thành phần được xây dựng độc lập:

- Executable gọi một shared library.
- Một module gọi hàm trong module khác.
- Plugin được nạp vào host process.
- Thành phần viết bằng ngôn ngữ này gọi thư viện viết bằng ngôn ngữ khác.
- Runtime gọi native function hoặc ngược lại.
- Một tiến trình giao tiếp với kernel qua system call ABI.
- Một thành phần native gọi callback do thành phần khác cung cấp.

Trong mỗi trường hợp, hai phía phải thống nhất cách truyền thông tin. Nếu cùng dùng một compiler, một ngôn ngữ hoặc một source-level API, điều đó vẫn chưa đủ để bảo đảm ABI tương thích.

Ví dụ, bên gọi có thể đặt tham số thứ nhất trong một thanh ghi, nhưng bên nhận lại đọc tham số đó từ stack. Hoặc hai phía cùng gọi một cấu trúc là Point nhưng một bên đặt trường theo thứ tự khác, dùng padding khác hoặc căn chỉnh khác. Kết quả là dữ liệu bị diễn giải sai.

## 2. ABI là gì?

**ABI (Application Binary Interface)** quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân. ABI có thể bao gồm:

- Calling convention: cách truyền tham số và giá trị trả về.
- Register usage: thanh ghi nào chứa tham số, kết quả và thanh ghi nào phải được bảo toàn.
- Stack layout và stack alignment.
- Data type representation: kích thước và biểu diễn của kiểu dữ liệu.
- Aggregate layout: bố trí field, padding và alignment của struct/record.
- Symbol naming và name mangling.
- Quy tắc linkage, symbol visibility và dynamic linking.
- Exception/unwind convention.
- Thread-local storage và một số quy tắc runtime khác.
- Quy ước tương tác với hệ điều hành, bao gồm system call ABI ở ranh giới kernel.

ABI không phải một tiêu chuẩn duy nhất áp dụng cho mọi hệ thống. Nó là hợp đồng cụ thể của một nền tảng, kiến trúc và môi trường xây dựng.

### 2.1. ABI khác API

**API (Application Programming Interface)** là giao diện ở mức source hoặc mức lập trình: tên hàm, tham số, kiểu dữ liệu, hành vi và hợp đồng mà lập trình viên sử dụng.

**ABI** là quy ước nhị phân để mã đã biên dịch thực hiện giao tiếp đó.

| Khía cạnh | API | ABI |
| --- | --- | --- |
| Mức mô tả | Source-level hoặc logical interface | Binary-level interface |
| Người sử dụng trực tiếp | Lập trình viên và compiler | Compiler, linker, loader, runtime và mã máy |
| Ví dụ | Hàm nhận một số nguyên và trả về kết quả | Số nguyên nằm trong thanh ghi nào, kết quả trả ở đâu |
| Thay đổi | Có thể yêu cầu sửa và biên dịch lại source | Có thể làm binary cũ không còn tương thích |
| Phạm vi | Tên, kiểu, semantics và hợp đồng | Calling convention, layout, symbol, unwind và các quy tắc nhị phân |

Một API có thể giữ nguyên tên hàm nhưng ABI thay đổi. Ví dụ, thư viện thay đổi cách truyền struct hoặc kích thước field; source code vẫn nhìn có vẻ tương tự nhưng binary cũ có thể không còn gọi đúng.

Ngược lại, ABI có thể giữ ổn định trong khi API cấp cao được mở rộng bằng các hàm mới.

### 2.2. ABI khác ISA

**ISA (Instruction Set Architecture)** quy định tập lệnh CPU, thanh ghi kiến trúc, kiểu truy cập bộ nhớ và các hành vi máy mà phần mềm có thể dựa vào.

ABI dùng ISA làm nền tảng nhưng giải quyết một câu hỏi khác: các thành phần phần mềm phối hợp gọi nhau như thế nào.

Hai hệ thống có thể dùng cùng ISA nhưng khác ABI. Một CPU có thể chạy nhiều hệ điều hành hoặc nhiều môi trường nhị phân với calling convention và object format khác nhau.

## 3. Calling convention là gì?

**Calling convention (quy ước gọi hàm)** là phần ABI quy định cách bên gọi và bên nhận trao đổi tham số, kết quả và trạng thái thực thi khi gọi một hàm.

Nó thường xác định:

- Tham số được truyền qua register hay stack.
- Thứ tự phân bổ tham số.
- Thanh ghi nào dùng cho integer, pointer và floating-point argument.
- Thanh ghi nào caller phải bảo toàn.
- Thanh ghi nào callee phải bảo toàn.
- Stack alignment trước và trong lời gọi.
- Cách trả giá trị.
- Cách xử lý tham số biến thiên.
- Ai chịu trách nhiệm điều chỉnh stack sau lời gọi.
- Quy tắc xử lý hidden parameter hoặc return buffer.

Hai hàm có cùng tên và cùng kiểu tham số ở source level nhưng dùng calling convention khác nhau có thể không gọi trực tiếp cho nhau được.

### 3.1. Caller và callee

- **Caller:** thành phần thực hiện lời gọi.
- **Callee:** hàm hoặc thành phần được gọi.

Một lời gọi hàm cần một hợp đồng chung:

1. Caller chuẩn bị argument theo quy ước.
2. Caller chuyển quyền điều khiển tới callee.
3. Callee đọc argument theo đúng vị trí và kiểu.
4. Callee thực hiện công việc.
5. Callee đặt kết quả theo quy ước.
6. Quyền điều khiển trở lại caller.
7. Caller tiếp tục và sử dụng kết quả.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant A as ABI contract
    participant F as Callee
    C->>A: Chuẩn bị argument theo calling convention
    A->>F: Truyền register / stack / memory
    F->>F: Đọc tham số và thực hiện
    F->>A: Đặt return value theo ABI
    A->>C: Trả quyền điều khiển và kết quả
    C->>C: Tiếp tục thực thi
~~~

Nếu caller và callee không tuân theo cùng hợp đồng, lỗi có thể xuất hiện ngay cả khi mỗi phía riêng lẻ đều được compiler biên dịch thành công.

## 4. Truyền tham số qua register

Nhiều ABI truyền một số argument đầu tiên qua các thanh ghi để giảm thao tác bộ nhớ và tăng tốc lời gọi hàm.

Ví dụ minh họa:
 
~~~text
function calculate(a, b, c)

Caller:
    register R1 = a
    register R2 = b
    register R3 = c
    call calculate

Callee:
    a = R1
    b = R2
    c = R3
~~~

Đây chỉ là mô hình giả định. ABI thực tế có thể dùng các nhóm register khác nhau cho integer, pointer và floating-point argument; số argument được truyền qua register cũng khác nhau.

### 4.1. Nhóm thanh ghi theo loại dữ liệu

Một số ABI phân loại argument theo register class:

- Integer registers cho số nguyên, enum hoặc pointer.
- Floating-point/vector registers cho số thực và vector.
- Stack hoặc memory area cho argument không còn chỗ trong register.
- Register hoặc slot riêng cho hidden argument theo quy tắc ABI.

Một struct có thể được phân loại thành một hoặc nhiều register class tùy kích thước và layout. Không thể giả định mọi struct luôn được truyền như một con trỏ.

### 4.2. Vì sao thứ tự argument quan trọng?

Caller và callee phải thống nhất thứ tự phân bổ. Nếu caller đặt argument đầu vào register A nhưng callee đọc register B, giá trị sẽ bị đảo hoặc lấy nhầm.

Một số ABI có quy tắc phân bổ độc lập cho integer và floating-point argument; một số khác dùng quy tắc kết hợp. Khi argument phức tạp hoặc vượt số register có sẵn, quy tắc fallback sang stack cũng cần thống nhất.

## 5. Truyền tham số qua stack

Khi không đủ register hoặc ABI quy định argument phải nằm trong stack, caller đặt dữ liệu vào stack area theo layout đã thống nhất.

~~~text
Higher addresses
+---------------------------+
| argument N                |
+---------------------------+
| argument N-1              |
+---------------------------+
| ...                       |
+---------------------------+
| argument 2                |
+---------------------------+
| argument 1                |
+---------------------------+
| return address / frame    |
+---------------------------+
Lower addresses
~~~

Sơ đồ chỉ minh họa một cách bố trí. Stack tăng theo hướng địa chỉ cao xuống thấp hay ngược lại, vị trí return address, frame pointer, spill slot và argument area phụ thuộc kiến trúc cùng ABI.

### 5.1. Stack alignment

ABI có thể yêu cầu stack pointer được căn chỉnh theo một boundary nhất định tại điểm gọi hàm hoặc tại entry của callee. Alignment hỗ trợ truy cập dữ liệu hiệu quả và đáp ứng yêu cầu của lệnh CPU.

Nếu caller không căn chỉnh đúng:
 
- Callee có thể đọc dữ liệu sai vị trí.
- Lệnh vector hoặc thao tác bộ nhớ có thể gặp fault trên một số kiến trúc.
- Stack unwinding hoặc debugger có thể diễn giải sai frame.
- Mã được compiler sinh ra có thể hoạt động không đúng giả định.

### 5.2. Stack frame

**Stack frame** là vùng trạng thái trên stack gắn với một lần gọi hàm. Nó có thể chứa:

- Local variables cần lưu trên stack.
- Saved registers.
- Spill slots khi thiếu register.
- Stack canary hoặc dữ liệu bảo vệ.
- Temporary values.
- Outgoing arguments cho lời gọi hàm tiếp theo.
- Thông tin phục vụ unwind/debug tùy ABI.

Không phải mọi hàm đều cần frame pointer hoặc một stack frame giống nhau. Compiler có thể tối ưu, inline hàm hoặc giữ biến hoàn toàn trong register.

## 6. Caller-saved và callee-saved registers

ABI thường chia register thành hai nhóm theo trách nhiệm bảo toàn:

- **Caller-saved (volatile):** caller phải lưu nếu còn cần giá trị sau lời gọi; callee có thể ghi đè.
- **Callee-saved (nonvolatile):** nếu callee sử dụng, callee phải khôi phục giá trị ban đầu trước khi trả về.

~~~text
Caller:
    keep value in caller-saved register if needed
    save it before call
    call function
    restore/use saved value

Callee:
    save any callee-saved register it modifies
    perform work
    restore saved register
    return
~~~

Tên nhóm có thể gây nhầm. Caller-saved không có nghĩa caller luôn phải lưu mọi register; chỉ lưu những giá trị caller cần giữ qua lời gọi. Callee-saved cũng không có nghĩa callee phải lưu mọi register; chỉ lưu những register thuộc nhóm đó mà callee thực sự sửa.

### 6.1. Vì sao quy tắc này quan trọng?

Nếu callee ghi đè một register mà ABI yêu cầu bảo toàn, caller có thể nhận lại giá trị bị hỏng. Nếu callee không tuân thủ stack hoặc register preservation, lỗi có thể chỉ xuất hiện khi optimization thay đổi cách phân bổ register.

## 7. Trả giá trị từ hàm

ABI cũng quy định cách callee trả kết quả:
 
- Integer hoặc pointer có thể nằm trong một register kết quả.
- Floating-point có thể dùng register thuộc nhóm riêng.
- Một số kiểu nhỏ có thể trả trực tiếp qua một hoặc nhiều register.
- Aggregate lớn có thể trả qua vùng nhớ do caller cấp.
- Một số ABI dùng hidden return pointer hoặc sret parameter.

Ví dụ:
 
~~~text
result = calculate(a, b)

Callee:
    compute result
    place result in ABI-defined return register
    return

Caller:
    read ABI-defined return register
~~~

Không thể suy ra nơi chứa kết quả chỉ từ kiểu source-level. Cần biết ABI và kiểu dữ liệu cụ thể.

### 7.1. Hidden return parameter

Một struct lớn hoặc aggregate không phù hợp để trả qua register có thể được ghi vào vùng nhớ do caller cấp. Caller truyền địa chỉ vùng nhớ đó cho callee thông qua một tham số ẩn.

~~~text
Caller:
    allocate result_storage
    call function(hidden_result_pointer, explicit_arguments...)

Callee:
    write result fields into result_storage
    return status or control
~~~

Ở source level, hàm có thể trông như trả về một struct. Ở binary level, ABI có thể biểu diễn lời gọi như một hàm nhận thêm con trỏ ẩn.

Vị trí hidden parameter, cách trả giá trị phụ và quy tắc register phụ thuộc ABI.

### 7.2. Trả nhiều giá trị

Một API source-level có thể trả nhiều kết quả bằng tuple, record hoặc object. ABI có thể biểu diễn chúng bằng nhiều register, một aggregate, một vùng nhớ do caller cấp hoặc một con trỏ output parameter.

Do đó, không nên giả định tuple luôn tương ứng với một cách truyền nhị phân cố định.

## 8. Integer, boolean, enum và kích thước kiểu

Hai phía phải thống nhất kích thước và biểu diễn của từng kiểu dữ liệu.

Các kiểu source-level như integer, boolean và enum có thể có kích thước khác nhau giữa compiler, kiến trúc hoặc tùy chọn build. Ví dụ, một kiểu integer phụ thuộc kích thước word có thể khác trên nền tảng 32-bit và 64-bit.

Khi thiết kế ABI ổn định, thường ưu tiên kiểu có kích thước xác định hoặc quy định rõ:
 
- Số bit của integer.
- Signed hay unsigned.
- Biểu diễn boolean.
- Kích thước enum.
- Quy tắc overflow hoặc miền giá trị.
- Alignment của kiểu.

### 8.1. Boolean representation

Một bên có thể biểu diễn boolean bằng một byte, bên khác dùng integer rộng hơn hoặc quy ước giá trị true khác. Nếu truyền boolean qua ABI mà không thống nhất, hai phía có thể đọc sai hoặc đọc cả những byte không được khởi tạo.

Với ABI công khai, cần xác định:
 
- Kích thước field/argument.
- Giá trị false và true.
- Có chấp nhận giá trị khác 0 như true hay chỉ một giá trị cụ thể.
- Quy tắc padding nếu boolean nằm trong struct.

### 8.2. Enum representation

Enum có thể được biểu diễn bằng integer với kích thước do compiler lựa chọn hoặc do tùy chọn build quyết định. Thêm enum variant có thể ảnh hưởng ABI nếu kích thước hoặc miền giá trị thay đổi.

Với ABI dài hạn, có thể dùng fixed-width integer cho enum và quy định cách xử lý giá trị chưa biết để hỗ trợ versioning.

## 9. Floating-point và vector arguments

Floating-point có thể được truyền và trả qua các register class riêng. Quy tắc phụ thuộc ABI và kiến trúc.

Các điểm cần thống nhất:
 
- Kiểu float hay double.
- IEEE 754 hoặc representation được nền tảng định nghĩa.
- Register class và thứ tự argument.
- Cách truyền vector hoặc SIMD aggregate.
- Quy tắc alignment.
- Calling convention cho variadic function.
- Các trạng thái floating-point environment có được bảo toàn hay không.

Một hàm có cả integer và floating-point argument có thể dùng hai nhóm register độc lập. Vì thế, thứ tự source-level không nhất thiết ánh xạ tuần tự vào một dãy register duy nhất.

## 10. Struct và aggregate layout

**Struct/record layout** là cách các field được bố trí trong một vùng nhớ liên tục. ABI cần quy định hoặc phụ thuộc compiler vào:
 
- Thứ tự field.
- Kích thước từng field.
- Alignment từng field.
- Padding giữa các field.
- Padding cuối struct.
- Quy tắc nested struct.
- Quy tắc bit-field nếu được hỗ trợ.
- Quy tắc packed/aligned attribute nếu có.

Ví dụ:
 
~~~c
struct Record {
    char tag;
    int value;
    short flags;
};
~~~

Giả sử char cần 1 byte, int cần alignment 4 byte và short cần alignment 2 byte. Một layout có thể là:
 
~~~text
Offset 0: tag        (1 byte)
Offset 1-3: padding  (3 bytes)
Offset 4-7: value    (4 bytes)
Offset 8-9: flags    (2 bytes)
Offset 10-11: tail padding (2 bytes)
Total size: 12 bytes
~~~

Đây là ví dụ minh họa, không phải layout bảo đảm của mọi compiler hoặc ABI. Một ABI khác có thể quy định alignment, packing hoặc kiểu integer khác.

### 10.1. Padding có ý nghĩa gì?

Padding là byte đệm được thêm để field tiếp theo hoặc toàn struct đáp ứng alignment. Padding không nhất thiết chứa dữ liệu có ý nghĩa và không nên được dùng làm nơi lưu thông tin.

Nếu một bên serialize nguyên byte của struct bao gồm padding, byte padding có thể khác giữa lần chạy, compiler hoặc nền tảng. Điều này có thể làm lộ dữ liệu chưa khởi tạo hoặc tạo kết quả so sánh/hash không ổn định.

### 10.2. Struct size và array stride

Kích thước struct thường bao gồm tail padding để mỗi phần tử trong array được căn chỉnh đúng. Với array, địa chỉ phần tử tiếp theo được tính theo stride của struct, không chỉ tổng kích thước các field có ý nghĩa.

Nếu hai phía không thống nhất struct size, việc truy cập phần tử thứ hai trở đi có thể sai lệch.

## 11. Alignment và padding

**Alignment** là yêu cầu địa chỉ của một giá trị phải chia hết cho một boundary nhất định. Một kiểu có thể cần alignment 1, 2, 4, 8 hoặc giá trị khác tùy ABI.

Ví dụ:
 
~~~text
Memory address:
0 1 2 3 4 5 6 7 8 9 10 11

byte field:
[ x ]

integer field requiring 4-byte alignment:
[ padding ][ integer bytes ]
~~~

Alignment có thể ảnh hưởng:
 
- Địa chỉ bắt đầu của từng field.
- Tổng kích thước struct.
- Cách truyền aggregate qua register hoặc stack.
- Hiệu năng truy cập bộ nhớ.
- Khả năng sử dụng lệnh vector hoặc atomic.
- Tính tương thích giữa module.

### 11.1. Packed structure

Một số compiler cho phép yêu cầu layout packed để giảm padding. Điều này có thể hữu ích khi khớp định dạng nhị phân hoặc thiết bị, nhưng có rủi ro:
 
- Field có thể không được căn chỉnh tự nhiên.
- CPU có thể xử lý truy cập unaligned chậm hoặc không hỗ trợ.
- Compiler có thể sinh mã truy cập đặc biệt.
- Cùng một packed declaration không nhất thiết có semantics giống nhau trên mọi compiler.
 
Không nên dùng packed layout như một cách chung để bảo đảm ABI ổn định nếu chưa quy định chính xác kích thước, offset và cách truy cập.

## 12. Endianness và biểu diễn byte

**Endianness** mô tả thứ tự byte của một giá trị nhiều byte trong bộ nhớ.

Ví dụ giá trị 32-bit:
 
~~~text
Value: 0x11223344

Big-endian:
Address +0: 0x11
Address +1: 0x22
Address +2: 0x33
Address +3: 0x44

Little-endian:
Address +0: 0x44
Address +1: 0x33
Address +2: 0x22
Address +3: 0x11
~~~

Khi hai thành phần chạy trên cùng process và cùng ABI, chúng thường dùng cùng cách biểu diễn native. Nhưng khi dữ liệu được ghi ra file, gửi qua mạng hoặc trao đổi giữa máy khác kiến trúc, endianness phải được quy định rõ.

### 12.1. ABI và wire format khác nhau

ABI mô tả cách thành phần tương tác trong một môi trường nhị phân cụ thể. Wire format hoặc serialization format mô tả cách dữ liệu được mã hóa để truyền/lưu trữ độc lập hơn với máy đang chạy.

Không nên gửi nguyên byte của một struct native qua mạng rồi giả định máy nhận có cùng:
 
- Endianness.
- Field offset.
- Padding.
- Kích thước pointer.
- Kích thước integer.
- Compiler layout.
 
Đối với giao tiếp qua mạng hoặc file lâu dài, nên dùng định dạng serialization có schema hoặc quy tắc byte-level rõ ràng.

## 13. Pointer, reference và dữ liệu gián tiếp

Pointer thường được truyền như một giá trị địa chỉ theo ABI. Nhưng địa chỉ chỉ có ý nghĩa trong không gian địa chỉ mà nó thuộc về.

Một pointer không tự mô tả:
 
- Kích thước vùng nhớ.
- Kiểu dữ liệu thực tế.
- Ownership.
- Lifetime.
- Khả năng đọc/ghi.
- Alignment.
- Encoding của dữ liệu.
- Cách giải phóng.

Nếu API nhận pointer tới buffer, hai phía cần thống nhất ít nhất:
 
- Ai cấp phát buffer?
- Ai chịu trách nhiệm giải phóng?
- Buffer có writable không?
- Kích thước được truyền riêng hay suy ra từ dữ liệu?
- Buffer có được giữ lại sau khi hàm trả về không?
- Có thể gọi callback bất đồng bộ với buffer đó không?

### 13.1. Pointer không thể dùng xuyên process như địa chỉ trực tiếp

Một địa chỉ trong process A không có nghĩa là cùng địa chỉ đó trỏ tới cùng dữ liệu trong process B. Muốn chia sẻ dữ liệu giữa process cần shared memory mapping, IPC, handle có thể chuyển giao hoặc serialization.

Không nên gửi raw pointer qua socket hoặc lưu pointer vào file rồi mong tiến trình khác dùng được.

### 13.2. Buffer pointer và length

Một giao diện phổ biến truyền cặp pointer và length:
 
~~~c
int process_bytes(const unsigned char *data, size_t length);
~~~

Hợp đồng cần xác định:
 
- data có thể null khi length bằng 0 không?
- Hàm chỉ đọc hay có thể sửa buffer?
- Hàm có giữ pointer sau khi return không?
- Length là số byte hay số phần tử?
- Có giới hạn tối đa không?
- Hàm có trả số byte đã xử lý không?

Cặp pointer/length thường rõ ràng hơn việc giả định buffer luôn kết thúc bằng null, đặc biệt với dữ liệu nhị phân.

## 14. String và encoding qua ABI

String là một nguồn lỗi interoperability phổ biến vì các hệ thống có thể khác nhau về:
 
- Encoding: UTF-8, UTF-16, locale-specific hoặc encoding khác.
- Độ rộng code unit.
- Null termination.
- Length tính theo byte, code unit hay ký tự.
- Ownership và lifetime của buffer.
- Có cho phép embedded null hay không.

Ví dụ, một API dùng null-terminated byte string không tương đương với API dùng pointer cộng byte length. Một chuỗi Unicode cũng không nhất thiết có một byte cho mỗi ký tự.

### 14.1. Quy định string contract

Một ABI công khai nên ghi rõ:
 
- Encoding cụ thể.
- Có terminator hay không.
- Length tính theo đơn vị nào.
- Ai cấp phát và ai giải phóng.
- Dữ liệu có thể chứa null byte hay không.
- Buffer có thể được giữ sau lời gọi hay không.
- Hành vi khi dữ liệu không hợp lệ.

Không nên chỉ ghi kiểu "string" mà không nêu encoding và ownership.

## 15. Ownership và lifetime của dữ liệu

Hai phía có thể thống nhất cách truyền pointer nhưng vẫn không tương thích nếu hiểu khác nhau về lifetime.

Các mô hình phổ biến:
 
- **Borrowed input:** callee chỉ đọc hoặc sử dụng trong thời gian gọi; không giữ pointer sau khi return.
- **Mutable borrowed buffer:** callee được sửa buffer trong phạm vi đã quy định.
- **Transferred ownership:** caller chuyển quyền sở hữu cho callee; callee chịu trách nhiệm release.
- **Caller-allocated output:** caller cấp vùng nhớ, callee ghi kết quả vào đó.
- **Callee-allocated output:** callee cấp phát và cung cấp hàm release tương ứng.
- **Retained asynchronous buffer:** callee giữ buffer cho tới khi callback/completion xảy ra.

### 15.1. Allocator boundary

Không nên mặc định bộ nhớ do một runtime hoặc allocator cấp phát có thể được giải phóng an toàn bởi allocator khác. Hai phía có thể dùng heap, metadata, alignment hoặc quy tắc runtime khác nhau.

Một thiết kế ABI ổn định có thể:
 
- Thành phần cấp phát cung cấp hàm release tương ứng.
- Caller cấp sẵn output buffer.
- Dùng opaque handle để che cấu trúc nội bộ.
- Chuyển ownership rõ ràng bằng API riêng.
 
~~~c
void *library_create(void);
void library_destroy(void *object);
~~~

Trong ví dụ này, thư viện chịu trách nhiệm tạo và hủy object theo allocator của chính nó. Caller không tự giải phóng bằng một allocator tùy ý.

### 15.2. Lifetime bất đồng bộ

Nếu callee giữ pointer để xử lý sau khi hàm return, caller phải bảo đảm vùng nhớ còn sống tới khi completion hoặc cancellation được xác nhận. ABI cần mô tả thời điểm được phép tái sử dụng hoặc giải phóng buffer.

Một lỗi thường gặp là caller truyền địa chỉ của biến cục bộ, hàm return rồi worker bất đồng bộ vẫn dùng pointer đó. Đây là lỗi lifetime dù calling convention hoàn toàn chính xác.

## 16. Variadic functions và tham số biến thiên

Một hàm variadic nhận số lượng hoặc kiểu tham số thay đổi. Điều này đòi hỏi ABI có quy tắc đặc biệt để caller và callee cùng diễn giải danh sách argument.

Ví dụ:
 
~~~c
int log_message(const char *format, ...);
~~~

ABI cần xác định:
 
- Argument cố định và argument biến thiên được truyền ra sao.
- Integer promotion hoặc default argument promotion.
- Floating-point argument được đặt ở register class nào.
- Callee truy cập argument tiếp theo như thế nào.
- Có metadata hoặc register save area nào được dùng không.

### 16.1. Vì sao variadic dễ sai?

Nếu format yêu cầu integer nhưng caller truyền floating-point, callee có thể đọc sai register hoặc stack slot. Compiler không phải lúc nào cũng có đủ thông tin để phát hiện mismatch tại ranh giới nhị phân.

Với FFI hoặc ABI công khai, nên ưu tiên hàm có tham số tường minh hoặc truyền một struct có layout được quy định rõ thay vì phụ thuộc variadic khi không cần.

## 17. Callback và function pointer

Một thành phần có thể nhận function pointer hoặc callback để gọi lại code của phía caller.

~~~c
typedef void (*completion_callback)(
    void *context,
    int status,
    const unsigned char *data,
    size_t length
);
~~~

Hai phía cần thống nhất:
 
- Calling convention của callback.
- Kiểu và thứ tự argument.
- Cách trả kết quả.
- Thread nào được phép gọi callback.
- Callback có thể được gọi đồng bộ hay bất đồng bộ.
- Có thể gọi nhiều lần không.
- Context pointer thuộc ownership của ai.
- Khi nào callback registration hết hiệu lực.
- Cách hủy và chờ callback đang chạy.

### 17.1. Calling convention của callback

Function pointer không chỉ là địa chỉ code. Khi gọi địa chỉ đó, caller phải tuân theo calling convention mà function được biên dịch để nhận.

Nếu callback được khai báo theo convention A nhưng host gọi theo convention B, stack hoặc register state có thể bị hỏng. Một số nền tảng cung cấp convention mặc định; nền tảng khác cần chỉ định rõ convention trong declaration hoặc FFI metadata.

### 17.2. Reentrancy và concurrency

Callback có thể được gọi trong lúc host đang giữ lock hoặc cập nhật state. Nếu callback gọi ngược vào host, có thể tạo reentrancy hoặc deadlock.

Nếu callback chạy song song trên nhiều worker, context và state mà callback truy cập cần được đồng bộ. Hợp đồng ABI nên nêu rõ thread affinity, serialization và quy tắc hủy callback.

## 18. Exception và error propagation qua ABI

Exception mechanism thường phụ thuộc compiler, runtime và ABI. Việc ném exception từ một runtime qua module được xây dựng bằng runtime khác có thể không tương thích.

Các thành phần có thể khác nhau về:
 
- Exception object layout.
- Type metadata.
- Stack unwinding format.
- Personality routine hoặc exception runtime.
- Destructor/cleanup semantics.
- Runtime library version.
- Cách biểu diễn error code.

### 18.1. Không để exception vượt qua boundary nếu ABI không bảo đảm

Một quy tắc thực dụng cho ABI liên ngôn ngữ là bắt exception ở phía tạo ra nó và chuyển thành error code, status object hoặc error structure theo hợp đồng chung.

~~~text
foreign_api_call():
    try:
        perform_internal_operation()
        return STATUS_OK
    catch internal_exception:
        store_or_translate_error()
        return STATUS_FAILURE
~~~

Pseudocode minh họa ý tưởng. Cách bắt exception và chuyển lỗi phải dùng cơ chế phù hợp với runtime nguồn.

### 18.2. Error code cũng cần contract

Nếu dùng error code, cần quy định:
 
- Miền giá trị.
- Giá trị thành công.
- Giá trị lỗi.
- Error detail được lấy qua đâu.
- Có thể retry hay không.
- Error object thuộc ownership của ai.
- Có cần giữ lỗi cuối trong thread-local state không.

Không nên để một phía giả định mọi giá trị khác 0 là lỗi nếu phía kia dùng enum hoặc status code khác.

## 19. Name mangling và symbol linkage

Tên hàm ở source level có thể được compiler biến đổi thành symbol name ở object file. Quá trình này thường gọi là **name mangling**.

Compiler có thể mã hóa:
 
- Tên namespace hoặc module.
- Tên class/type.
- Danh sách tham số.
- Overload signature.
- Template/generic instantiation.
- ABI version hoặc convention riêng.

Một thư viện có thể export symbol với tên khác nhau giữa compiler hoặc ngôn ngữ.

### 19.1. Stable external symbol

Để cung cấp ABI dễ tương tác, nhiều thư viện chọn một tập symbol export ổn định, thường dùng naming convention đơn giản và tránh phụ thuộc vào chi tiết nội bộ của compiler.

Một C-compatible interface là lựa chọn phổ biến cho nhiều FFI vì quy tắc symbol và kiểu dữ liệu tương đối dễ mô tả. Tuy nhiên, "C ABI" vẫn phụ thuộc nền tảng và không tự giải quyết ownership, string encoding hay lifetime.

## 20. FFI: Foreign Function Interface

**FFI (Foreign Function Interface)** là cơ chế cho phép một thành phần gọi hàm hoặc trao đổi dữ liệu với thành phần được xây dựng bằng ngôn ngữ/runtime khác.

FFI thường cần:
 
- Khai báo ABI của hàm bên ngoài.
- Map kiểu dữ liệu giữa hai phía.
- Chuyển string và buffer.
- Quản lý ownership và lifetime.
- Chuyển error hoặc exception.
- Tạo wrapper cho callback.
- Xử lý thread/runtime initialization.
- Bảo đảm symbol được export và loader tìm thấy.

~~~mermaid
flowchart LR
    A["Runtime / Language A"] --> W["FFI wrapper / marshaling"]
    W --> B["ABI boundary"]
    B --> N["Native library / Runtime B"]
    N --> B
    B --> W
    W --> A
~~~

FFI không làm cho hai runtime tự động tương thích. Nó là lớp chuyển đổi giúp hai phía tuân thủ một hợp đồng nhị phân cụ thể.

### 20.1. Marshaling

**Marshaling** là quá trình chuyển dữ liệu từ representation của một phía sang representation mà phía kia mong đợi.

Ví dụ:
 
- String object của runtime A được encode thành UTF-8 buffer.
- Array managed được pin hoặc copy sang native buffer.
- Enum được chuyển sang fixed-width integer.
- Error object được chuyển thành status code và message.
- Native callback được bọc thành delegate hoặc function object.

Marshaling có thể copy dữ liệu, cấp phát bộ nhớ và phát sinh chi phí. Cần hiểu dữ liệu được copy hay chia sẻ, và ai chịu trách nhiệm lifetime.

### 20.2. Pinning và moving garbage collector

Nếu runtime dùng moving garbage collector, object có thể được di chuyển trong lúc thu gom. Native code giữ raw pointer tới object managed có thể làm pointer trở nên lỗi thời nếu object không được pin hoặc truy cập qua handle an toàn.

Các runtime cung cấp cơ chế khác nhau:
 
- Pin object trong thời gian native access.
- Dùng handle mà runtime có thể cập nhật khi object di chuyển.
- Copy dữ liệu sang native buffer.
- Dùng vùng memory không do GC quản lý.

Không nên giữ raw pointer tới managed object qua thời gian bất đồng bộ nếu runtime không bảo đảm lifetime và địa chỉ ổn định.

## 21. Layout của nested struct và array

Một struct có thể chứa struct khác, array hoặc union. Layout của field lồng nhau phụ thuộc quy tắc alignment và padding của từng kiểu.

~~~c
struct Header {
    unsigned int type;
    unsigned short version;
};

struct Message {
    struct Header header;
    unsigned int length;
    unsigned char payload[16];
};
~~~

Hai phía phải thống nhất:
 
- Layout của Header.
- Alignment của Header trong Message.
- Offset của length.
- Kích thước payload.
- Tail padding của Message.
- Có packed attribute hay không.

Nếu một field thay đổi kích thước, offset của các field sau có thể thay đổi. Một binary cũ có thể đọc nhầm field hoặc vượt khỏi vùng dữ liệu được cấp.

### 21.1. Flexible array và variable-sized data

Một số ABI dùng header cố định kèm vùng dữ liệu có kích thước thay đổi. Khi đó hợp đồng cần xác định cách tính tổng kích thước, alignment của payload và giới hạn length.

Không nên chỉ truyền pointer tới header rồi giả định phía nhận biết được payload dài bao nhiêu nếu length không được cung cấp hoặc không có contract.

## 22. Opaque handles và ABI bền vững

Một cách giảm phụ thuộc layout nội bộ là dùng **opaque handle**. Caller chỉ giữ một định danh hoặc pointer không được dereference trực tiếp; thư viện giữ cấu trúc thật bên trong.

~~~c
typedef struct Engine Engine;

Engine *engine_create(void);
int engine_run(Engine *engine);
void engine_destroy(Engine *engine);
~~~

Caller biết Engine là một kiểu handle nhưng không biết field bên trong. Thư viện có thể thay đổi cấu trúc nội bộ mà không làm thay đổi ABI công khai, miễn là contract hàm và representation của handle vẫn tương thích.

### 22.1. Vì sao opaque handle hữu ích?

- Che layout nội bộ.
- Giảm rủi ro thay đổi struct phá binary.
- Kiểm soát ownership và lifetime qua API.
- Có thể thêm field nội bộ mà không thay đổi header công khai.
- Cho phép validate handle trước khi thao tác.

Opaque handle vẫn cần quy tắc rõ về null, invalid handle, thread safety, ownership, destruction và version compatibility.

## 23. ABI versioning và compatibility

Một ABI được nhiều binary sử dụng cần chiến lược versioning. Thay đổi layout hoặc calling convention có thể làm binary cũ không còn hoạt động.

Các thay đổi có thể phá ABI:
 
- Đổi calling convention.
- Đổi kích thước hoặc signedness của field.
- Chèn field vào giữa struct công khai.
- Thay alignment hoặc packing.
- Đổi cách trả aggregate.
- Đổi symbol name hoặc visibility.
- Đổi exception/unwind contract.
- Đổi ownership hoặc lifetime mà binary phụ thuộc.
- Đổi representation của enum hoặc boolean.

### 23.1. Thêm field vào cuối struct có luôn tương thích không?

Không phải lúc nào cũng vậy. Nếu caller cấp một struct theo kích thước cũ nhưng callee mới đọc field mới, callee có thể đọc ngoài vùng nhớ được cấp. Nếu callee ghi struct lớn hơn vào buffer cũ, có thể ghi tràn.

Một thiết kế mở rộng an toàn có thể dùng:
 
- Struct có field size/version ở đầu.
- Caller truyền kích thước struct.
- API có hàm tạo/cập nhật object thay vì chia sẻ layout.
- Reserved fields với quy tắc rõ.
- Opaque handles và accessor functions.

### 23.2. Size-versioned structure

Một pattern phổ biến:
 
~~~c
struct Options {
    unsigned int struct_size;
    unsigned int flags;
    unsigned int timeout_ms;
};
~~~

Caller đặt struct_size theo kích thước phiên bản mà nó biết. Callee chỉ đọc field nằm trong phần caller đã cung cấp, theo contract được quy định.

Pattern này cần quy tắc rõ cho field bị thiếu, field reserved và phiên bản tương lai. Chỉ thêm struct_size mà không định nghĩa cách diễn giải không tự tạo ra compatibility.

## 24. ABI compatibility, source compatibility và binary compatibility

Ba loại tương thích cần được phân biệt:

| Loại | Ý nghĩa | Ví dụ thay đổi có thể ảnh hưởng |
| --- | --- | --- |
| **Source compatibility** | Source cũ vẫn biên dịch với API mới | Xóa tên hàm, đổi kiểu tham số, đổi overload |
| **ABI compatibility** | Binary cũ vẫn tương tác đúng với thành phần mới | Đổi calling convention, layout hoặc symbol |
| **Behavioral compatibility** | Hành vi quan sát được vẫn đáp ứng contract cũ | Đổi semantics error, threading hoặc ownership |

Một thay đổi có thể giữ source compatibility nhưng phá ABI. Một thay đổi giữ ABI vẫn có thể phá behavioral compatibility nếu thư viện đổi semantics của hàm.

## 25. Serialization không phải ABI

Hai khái niệm thường bị nhầm:

- **ABI layout:** cách dữ liệu được biểu diễn trong memory để mã nhị phân trên một nền tảng tương tác.
- **Serialization format:** cách dữ liệu được mã hóa thành chuỗi byte để lưu trữ hoặc truyền đi theo một schema/format.

| Khía cạnh | Native ABI layout | Serialization format |
| --- | --- | --- |
| Phạm vi | Thành phần nhị phân trong môi trường tương thích | Lưu trữ hoặc giao tiếp giữa hệ thống |
| Pointer | Có thể xuất hiện nhưng chỉ có ý nghĩa trong address space phù hợp | Không nên lưu raw pointer |
| Padding | Có thể tồn tại theo ABI | Thường không được đưa vào trừ khi format quy định |
| Endianness | Theo nền tảng/ABI | Nên quy định rõ |
| Versioning | Theo ABI contract | Theo schema/protocol version |
| Lifetime | Memory lifetime của process/runtime | Vòng đời dữ liệu lưu/truyền |
 
Một struct native có thể được chuyển thành JSON, CBOR, Protocol Buffers hoặc một định dạng nhị phân khác, nhưng serialization phải định nghĩa riêng cách mã hóa field. Không nên coi memory dump của struct là wire format ổn định.

## 26. System call ABI và function ABI

ABI còn xuất hiện ở ranh giới ứng dụng-kernel. System call ABI quy định cách chương trình yêu cầu kernel service, nhưng không nhất thiết giống calling convention của hàm thông thường trong user space.

Một system call có thể dùng:
 
- Mã system call riêng.
- Register riêng để chứa số thao tác.
- Register khác cho các tham số.
- Lệnh chuyển privilege đặc thù của CPU.
- Quy tắc trả lỗi riêng.
 
Do đó, không thể lấy quy tắc gọi một hàm C bình thường rồi giả định đó là system call ABI. Wrapper hệ thống thường chịu trách nhiệm chuyển từ API sang system call convention.

## 27. Cross-platform ABI

Cùng một source code được build trên nhiều nền tảng không có nghĩa binary ABI giống nhau.

Các yếu tố có thể khác:
 
- CPU architecture và pointer width.
- Operating system ABI.
- Calling convention.
- Data model (kích thước long, pointer và integer).
- Endianness.
- Object file format.
- Symbol naming và dynamic loader.
- Runtime library và exception model.
- Alignment và aggregate passing rules.

### 27.1. 32-bit và 64-bit

Khi chuyển từ 32-bit sang 64-bit, pointer size có thể thay đổi; một số kiểu integer cũng có thể thay đổi tùy data model. Struct chứa pointer có thể thay đổi size và field offset.

Không nên dùng integer có kích thước không xác định để lưu pointer hoặc giả định mọi integer đều rộng bằng word CPU. Dùng kiểu pointer-sized hoặc fixed-width theo mục tiêu của ABI.

### 27.2. Build flags cũng có thể ảnh hưởng

Một số tùy chọn compiler có thể ảnh hưởng layout, packing, enum size, floating-point behavior hoặc calling convention. Nếu hai module được build với các tùy chọn không tương thích, chúng có thể vi phạm cùng ABI dù chạy trên cùng CPU và OS.

## 28. Thiết kế một ABI công khai dễ tương tác

Một ABI công khai nên tối giản và mô tả tường minh.

Các nguyên tắc hữu ích:
 
- Dùng kiểu có kích thước và representation rõ.
- Quy định calling convention.
- Hạn chế expose struct nội bộ.
- Dùng opaque handle khi cần che implementation.
- Quy định pointer, length, ownership và lifetime.
- Quy định encoding cho string.
- Dùng status/error code ổn định.
- Không để exception vượt qua boundary nếu không có contract tương thích.
- Định nghĩa thread safety và callback context.
- Có version/size cho cấu trúc mở rộng.
- Cung cấp hàm create/destroy hoặc allocator pair.
- Kiểm thử binary compatibility giữa phiên bản.

### 28.1. Ví dụ một API có contract rõ

~~~c
typedef struct Session Session;

typedef int32_t RuntimeStatus;

RuntimeStatus session_create(
    const uint8_t *config_bytes,
    uint64_t config_length,
    Session **out_session
);

RuntimeStatus session_process(
    Session *session,
    const uint8_t *input,
    uint64_t input_length,
    uint8_t *output,
    uint64_t output_capacity,
    uint64_t *out_written
);

void session_destroy(Session *session);
~~~

Đây chỉ là ví dụ thiết kế. Tài liệu ABI cần nêu thêm:
 
- config_bytes và input được mượn trong thời gian gọi hay được giữ lại?
- output do caller cấp và có thể ghi tối đa bao nhiêu?
- out_written có được cập nhật khi lỗi không?
- Session có thread-safe không?
- session_destroy có thể chạy đồng thời với process không?
- Giá trị RuntimeStatus nào biểu thị thành công, lỗi, buffer quá nhỏ hoặc cần retry?
- Có cho phép pointer null khi length bằng 0 không?
- Cấu trúc ABI có version không?

Một khai báo hàm không thay thế được contract lifetime và semantics.

## 29. Kiểm thử ABI giữa hai phía

Kiểm thử source-level không đủ để phát hiện mọi lỗi ABI. Cần kiểm tra binary interface bằng các thành phần được build độc lập.

Các hướng kiểm thử:
 
- Build caller bằng compiler hoặc version khác.
- Build callee bằng compiler hoặc version khác.
- Kiểm tra symbol export và import.
- Kiểm tra size, alignment và offset của struct.
- Kiểm tra integer/floating-point argument và return value.
- Kiểm tra callback qua lại.
- Kiểm tra error và exception boundary.
- Kiểm tra ownership và double-free.
- Kiểm tra 32-bit/64-bit hoặc kiến trúc hỗ trợ.
- Kiểm tra plugin cũ với host mới và ngược lại nếu contract yêu cầu.

### 29.1. Layout assertions

Trong môi trường native, có thể dùng compile-time assertion hoặc test runtime để kiểm tra:
 
~~~c
static_assert(sizeof(struct Record) == EXPECTED_SIZE);
static_assert(offsetof(struct Record, value) == EXPECTED_VALUE_OFFSET);
~~~

Ví dụ này phụ thuộc compiler/API và phải dùng expected value đúng theo ABI mục tiêu. Test chỉ xác minh layout của build hiện tại; cần chạy trên từng target được hỗ trợ.

### 29.2. Binary inspection

Công cụ phân tích object/binary có thể giúp kiểm tra:
 
- Symbol name.
- Exported/imported symbol.
- Calling convention metadata nếu có.
- Section và relocation.
- Debug/unwind information.
- Object format và architecture.
 
Kết quả cần được đối chiếu với ABI contract và build configuration, không chỉ nhìn thấy symbol tồn tại rồi kết luận tương thích.

## 30. Chẩn đoán lỗi interoperability

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Hàm gọi được nhưng tham số sai | Calling convention hoặc register/stack assignment khác | Xác minh ABI declaration ở caller và callee |
| Giá trị trả về bị hỏng | Return register hoặc hidden return pointer không khớp | Kiểm tra return type và aggregate return rules |
| Struct field sai giá trị | Offset, padding, alignment hoặc field width khác | Kiểm tra sizeof, alignof và field offsets |
| Lỗi chỉ xuất hiện ở 64-bit | Pointer width hoặc data model thay đổi | Kiểm tra kiểu pointer-sized và layout |
| Callback làm hỏng stack | Callback convention không khớp | Kiểm tra function pointer declaration và calling convention |
| Crash khi giải phóng buffer | Hai runtime dùng allocator khác nhau hoặc ownership không rõ | Xác định allocator owner và hàm release tương ứng |
| String bị cắt hoặc sai ký tự | Encoding, terminator hoặc length unit không khớp | Kiểm tra UTF-8/UTF-16, byte length và embedded null |
| Lỗi khi thêm field vào struct | Binary cũ và mới dùng layout khác | Kiểm tra version/size contract và ABI compatibility |
| Exception làm process crash | Exception runtime/unwind không tương thích | Bắt exception tại boundary và chuyển status |
| Plugin load được nhưng gọi lỗi | Symbol đúng nhưng ABI hoặc runtime dependency sai | Kiểm tra symbol, ABI version, dependencies và compiler flags |
| Dữ liệu đúng trên một máy, sai trên máy khác | Endianness, alignment hoặc data model khác | Kiểm tra target ABI và serialization format |
| Callback dùng dữ liệu đã giải phóng | Lifetime bất đồng bộ không được bảo đảm | Kiểm tra retention, completion và cancellation contract |

### 30.1. Thứ tự điều tra

Khi gặp lỗi ở boundary, nên kiểm tra theo lớp:
 
1. Hai binary có đúng architecture và object format không?
2. Symbol được export/import có đúng không?
3. Caller và callee có cùng calling convention không?
4. Argument register/stack và stack alignment có đúng không?
5. Return value có cùng quy tắc không?
6. Struct size, alignment, offset và type width có khớp không?
7. Pointer có hợp lệ trong address space và lifetime không?
8. Ownership và allocator có thống nhất không?
9. String encoding, error và callback semantics có khớp không?
10. Runtime, exception và dependency version có tương thích không?

## 31. Những ngộ nhận thường gặp

**“Cùng tên hàm và cùng kiểu source là ABI tương thích.”** Không. Calling convention, layout, symbol và runtime contract vẫn có thể khác.

**“ABI chỉ là cách truyền tham số.”** Không. ABI còn bao gồm return value, register preservation, stack, data layout, symbol, unwind và các quy ước khác.

**“Cùng CPU architecture thì dùng chung ABI.”** Không. Cùng ISA có thể có nhiều OS ABI và calling convention.

**“Struct có cùng field là có cùng layout.”** Không. Padding, alignment, field width và packing có thể khác.

**“Pointer có thể gửi sang process khác rồi dereference.”** Không. Pointer thuộc address space của process; cần shared memory, handle hoặc serialization.

**“Bộ nhớ cấp phát ở thư viện nào cũng có thể free ở thư viện khác.”** Không. Allocator và ownership phải được thống nhất.

**“String chỉ là một mảng byte.”** Không. Encoding, length, terminator và lifetime là một phần của contract.

**“Callback chỉ là một địa chỉ hàm.”** Không. Callback còn có calling convention, context, thread affinity, lifetime và quy tắc concurrency.

**“Exception luôn có thể truyền qua mọi module.”** Không. Exception runtime và unwind ABI có thể không tương thích.

**“Thêm field vào cuối struct luôn tương thích ngược.”** Không. Caller cũ có thể cấp vùng nhớ nhỏ hơn callee mới mong đợi.

**“Memory dump của struct là định dạng file ổn định.”** Không. Native layout phụ thuộc ABI; serialization cần format riêng.

**“Dùng C-compatible declaration là mọi vấn đề FFI được giải quyết.”** Không. Nó chỉ giúp thống nhất một phần binary interface; ownership, string, error, thread và lifetime vẫn cần contract.

## 32. Câu hỏi tự kiểm tra

**Tình huống 1.** Caller đặt tham số đầu tiên trong register A, còn callee đọc register B. Lỗi thuộc lớp nào?

Đây là mismatch calling convention hoặc ABI argument assignment. Hai phía không thống nhất nơi đặt và đọc tham số.

**Tình huống 2.** Hai module cùng khai báo một struct có ba field nhưng một bên báo size 12 byte, bên kia báo 16 byte. Vì sao?

Có thể khác alignment, padding, field width, packing hoặc target data model. Cần so sánh layout thực tế và ABI được dùng.

**Tình huống 3.** Một hàm trả struct lớn. Vì sao caller có thể phải truyền thêm một con trỏ ẩn?

ABI có thể dùng caller-provided return storage. Callee ghi kết quả vào vùng nhớ đó thay vì trả toàn bộ aggregate qua register.

**Tình huống 4.** Một thư viện tạo buffer bằng allocator nội bộ, caller dùng allocator của mình để giải phóng. Rủi ro là gì?

Hai allocator có thể dùng metadata và heap khác nhau. Việc release qua allocator sai có thể gây corruption hoặc crash. Thư viện nên cung cấp hàm release hoặc contract ownership rõ.

**Tình huống 5.** Một callback được đăng ký rồi caller giải phóng context ngay. Vì sao nguy hiểm?

Callback có thể còn được gọi bất đồng bộ và sử dụng context pointer. Caller phải giữ context sống tới khi unregister và mọi callback đang chạy đã kết thúc.

**Tình huống 6.** Vì sao không nên truyền nguyên struct native qua mạng?

Struct có thể chứa padding, pointer và layout phụ thuộc ABI/endianness. Wire format cần quy định encoding, field và version độc lập với memory layout của một máy.

**Tình huống 7.** Một API giữ nguyên header nhưng binary cũ crash sau khi nâng shared library. Có thể là loại incompatibility nào?

Có thể là ABI incompatibility do calling convention, layout, symbol, return rules hoặc runtime contract thay đổi dù source-level API có vẻ giữ nguyên.

**Tình huống 8.** Một runtime managed dùng moving GC, native library giữ raw pointer tới object managed sau khi lời gọi return. Rủi ro là gì?

GC có thể di chuyển object hoặc kết thúc lifetime theo semantics runtime. Native pointer có thể trở nên không hợp lệ; cần pinning, handle, copy hoặc cơ chế lifetime được runtime bảo đảm.

## Tổng kết

ABI là hợp đồng nhị phân giữa các thành phần đã biên dịch. Với lời gọi hàm, hai phía phải thống nhất calling convention, register và stack assignment, stack alignment, register preservation, cách trả kết quả và hidden parameter. Với dữ liệu, hai phía phải thống nhất kích thước kiểu, alignment, padding, field offset, endianness, pointer semantics, encoding và lifetime.

Ở ranh giới giữa module hoặc runtime, **đúng địa chỉ hàm chưa đủ để bảo đảm tương tác đúng**. Cần thống nhất ownership, allocator, callback, error/exception, thread context và versioning. Khi dữ liệu đi qua process hoặc mạng, hãy dùng handle/shared memory/serialization phù hợp thay vì dựa vào raw pointer hoặc memory layout native. Một ABI bền vững cần được mô tả, kiểm thử và duy trì như một hợp đồng công khai giữa caller và callee.
