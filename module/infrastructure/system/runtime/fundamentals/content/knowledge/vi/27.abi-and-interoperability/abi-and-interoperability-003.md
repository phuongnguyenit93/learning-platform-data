# Quy ước gọi, thanh ghi sử dụng và bố trí ngăn xếp

## 1. Vì sao các thành phần đã biên dịch phải thống nhất cách gọi?

Khi một hàm được gọi, caller (bên gọi) phải chuyển các tham số cho callee (bên được gọi), chuyển quyền điều khiển, rồi nhận kết quả khi hàm trả về. CPU không tự biết tham số thứ nhất nằm ở đâu, thanh ghi nào được phép bị ghi đè hay stack phải được căn chỉnh thế nào. Các thành phần đã biên dịch phải tuân theo một hợp đồng nhị phân chung để hiểu đúng trạng thái máy tại ranh giới lời gọi.

Hợp đồng đó được mô tả bởi **Application Binary Interface (ABI)**. ABI quy định những chi tiết ở mức nhị phân như quy ước gọi, phân loại và truyền tham số, thanh ghi dùng cho tham số/kết quả, trách nhiệm bảo toàn thanh ghi, bố trí stack, căn chỉnh dữ liệu và một số quy tắc liên quan tới object/binary.

Bài học thuộc chương **ABI và tương tác** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Các nguyên lý áp dụng cho mã native, thư viện dùng chung, plugin, FFI, runtime, compiler, linker và các thành phần được xây dựng bằng công cụ/ngôn ngữ khác nhau.

**Ý chính:** caller và callee phải tuân theo cùng một calling convention. Nếu hai bên bất đồng về register, stack, kiểu dữ liệu hoặc quy tắc trả kết quả, chương trình có thể lỗi dù từng thành phần biên dịch riêng đều thành công.

## 2. ABI là gì?

**ABI (Application Binary Interface)** là tập quy tắc cho phép các thành phần đã biên dịch tương tác ở cấp máy/binary. ABI có thể bao gồm:

- Calling convention: cách gọi hàm và trả kết quả.
- Register convention: thanh ghi nào truyền tham số, giữ kết quả và phải được bảo toàn.
- Stack convention: cách căn chỉnh và sử dụng stack khi gọi hàm.
- Data representation/layout: kích thước, alignment và bố trí kiểu dữ liệu/aggregate.
- Symbol convention: cách tên symbol được biểu diễn và liên kết.
- Object/binary format và relocation theo nền tảng.
- Quy tắc unwind, exception/runtime metadata ở những môi trường có hỗ trợ.

Một ABI thường gắn với tổ hợp kiến trúc CPU, hệ điều hành, toolchain và môi trường runtime. Ví dụ, cùng kiến trúc x86-64 nhưng Windows và hệ thống Unix-like thường dùng calling convention khác nhau.

### ABI không phải API

| API | ABI |
| --- | --- |
| Hợp đồng ở mức mã nguồn: hàm, kiểu, hành vi và cách sử dụng | Hợp đồng ở mức binary: register, stack, layout, symbol và cách liên kết |
| Developer thường thấy trong header/interface/documentation | Compiler, linker, runtime và binary cần tuân thủ |
| Có thể giữ API giống nhau nhưng thay đổi cách triển khai nội bộ | Thay đổi ABI có thể làm binary cũ không còn tương thích |

Hai thư viện có thể cung cấp API tương tự nhưng không tương thích ABI nếu khác calling convention, layout struct hoặc cách quản lý object.

## 3. Calling convention là gì?

**Calling convention (quy ước gọi)** là phần ABI quy định caller và callee phối hợp ra sao tại một lời gọi hàm:

1. Tham số được đặt vào register hay stack nào.
2. Tham số số nguyên, con trỏ, số thực và aggregate được phân loại/truyền thế nào.
3. Hàm trả kết quả qua register hay vùng nhớ do caller cung cấp.
4. Thanh ghi nào caller có thể coi là bị ghi đè.
5. Thanh ghi nào callee phải khôi phục trước khi trả về.
6. Stack phải căn chỉnh ra sao tại điểm gọi.
7. Ai chịu trách nhiệm điều chỉnh stack cho các tham số đặt trên stack.

Compiler tạo mã máy theo calling convention được chọn. Khi caller và callee dùng hai quy ước khác nhau mà không có adapter, mỗi bên có thể đọc nhầm dữ liệu hoặc phá trạng thái của bên kia.

## 4. Caller và callee

- **Caller:** đoạn mã thực hiện lời gọi. Nó chuẩn bị tham số, bảo đảm các điều kiện ABI trước khi chuyển quyền điều khiển và xử lý kết quả khi hàm trả về.
- **Callee:** hàm được gọi. Nó nhận tham số theo ABI, bảo toàn các trạng thái mà ABI yêu cầu và trả kết quả theo đúng quy tắc.

Ví dụ khái niệm:

~~~text
caller:
    prepare arguments
    call function
    consume return value

callee:
    receive arguments
    execute function body
    preserve required registers
    return result
~~~

Đây là mô hình logic. Compiler có thể inline hàm, loại bỏ lời gọi hoặc tối ưu hóa toàn bộ chuỗi nếu không cần tạo một ranh giới call thực tế.

## 5. Tham số được truyền bằng register hay stack?

ABI thường ưu tiên register cho một số tham số đầu tiên vì truy cập register nhanh và tránh thao tác bộ nhớ. Khi số lượng/loại tham số vượt khả năng register hoặc theo quy tắc phân loại của ABI, một phần tham số được đặt trên stack.

Các nhóm thường gặp:

- Integer và pointer.
- Floating-point.
- Vector/SIMD.
- Aggregate như struct/record.
- Tham số biến thiên (variadic).

Không phải mọi ABI đều phân loại theo cùng cách. Một struct nhỏ có thể được chia thành nhiều register; một struct lớn có thể được truyền qua vùng nhớ; một số kiểu có thể dùng register floating-point riêng. Quy tắc phụ thuộc ABI, kích thước, alignment và cách khai báo hàm.

## 6. Register dùng cho tham số và kết quả

CPU có nhiều register tổng quát và register chuyên cho floating-point/vector. ABI quy định một số register được dùng cho:

- Tham số đầu vào.
- Giá trị trả về.
- Địa chỉ trả về (return address) hoặc trạng thái điều khiển.
- Stack pointer và frame pointer.
- Giá trị tạm thời.

Ví dụ minh họa:

~~~text
argument registers:
    arg1, arg2, arg3, ...

return registers:
    result

stack:
    overflow arguments
    saved state
    local storage
~~~

Một hàm có thể nhận tham số integer trong general-purpose registers và tham số floating-point trong vector registers. Caller phải phân loại theo ABI thay vì chỉ đếm «tham số thứ nhất, thứ hai, thứ ba».

## 7. Caller-saved và callee-saved registers

Đây là một trong những quy tắc quan trọng nhất của calling convention.

- **Caller-saved (volatile):** callee được phép ghi đè. Nếu caller còn cần giá trị trong register sau lời gọi, caller phải tự lưu hoặc tái tạo nó.
- **Callee-saved (non-volatile):** nếu callee sử dụng và thay đổi register, callee phải khôi phục giá trị ban đầu trước khi trả về.

Ví dụ:

~~~text
caller:
    value = keep_in_register
    save value if it is in a volatile register
    call callee
    restore/use value

callee:
    save any non-volatile register it will modify
    use registers
    restore non-volatile registers
    return
~~~

### Vì sao chia thành hai nhóm?

Nếu caller cần giữ nhiều giá trị qua một lời gọi, nó có thể lưu các giá trị sống trong volatile registers. Callee không phải lưu mọi register, chỉ cần bảo toàn nhóm non-volatile mà nó thực sự sử dụng.

Quy tắc này giúp compiler tối ưu hóa việc lưu/khôi phục trạng thái và tạo ranh giới lời gọi có thể dự đoán.

## 8. Ví dụ về register convention trên x86-64 System V

Trên các hệ thống dùng **System V AMD64 ABI** (phổ biến ở Linux và nhiều Unix-like x86-64), quy tắc thường gặp cho tham số scalar:

| Nhóm tham số | Register đầu tiên thường dùng |
| --- | --- |
| Integer/pointer | RDI, RSI, RDX, RCX, R8, R9 |
| Floating-point/vector scalar | XMM0 đến XMM7 theo phân loại |
| Integer/pointer return | RAX (một số aggregate có thể dùng thêm RDX) |
| Floating-point return | XMM0 (có thể thêm register theo loại kết quả) |

Những register callee-saved phổ biến:

- RBX
- RBP
- R12, R13, R14, R15

Các general-purpose registers khác trong danh sách tham số/tạm thời thường là caller-saved theo ABI này. Có thêm quy tắc riêng cho vector registers, flags, stack pointer và các loại dữ liệu aggregate.

**Đây là ví dụ cụ thể của một ABI**, không phải quy tắc chung cho mọi CPU x86-64. Windows x64 dùng cách phân bổ tham số và nhóm register bảo toàn khác.

## 9. Ví dụ về register convention trên Windows x64

Với Windows x64 calling convention phổ biến:

| Vị trí tham số | Integer/pointer | Floating-point |
| --- | --- | --- |
| Tham số thứ nhất | RCX | XMM0 |
| Tham số thứ hai | RDX | XMM1 |
| Tham số thứ ba | R8 | XMM2 |
| Tham số thứ tư | R9 | XMM3 |

Việc chọn register dựa trên **vị trí tham số** và loại tham số. Những tham số tiếp theo được truyền qua stack theo quy tắc ABI.

Một số general-purpose non-volatile registers gồm RBX, RBP, RDI, RSI, RSP và R12–R15. XMM6–XMM15 có phần trạng thái được yêu cầu bảo toàn theo quy tắc Windows x64. Chi tiết chính xác về register class và prolog/epilog nằm trong ABI của nền tảng.

### Shadow space (home space)

Caller thường dành 32 byte shadow/home space trên stack cho bốn vị trí tham số register đầu tiên. Callee có thể dùng vùng này theo quy tắc ABI để lưu các tham số register nếu cần.

Đây là điểm khác biệt đáng chú ý so với System V AMD64. Một hàm được biên dịch theo một ABI không thể tùy tiện gọi hàm theo ABI còn lại chỉ vì cả hai cùng chạy trên x86-64.

## 10. Ví dụ về register convention trên AArch64

Với AAPCS64 phổ biến trên ARM 64-bit:

| Nhóm | Register thường dùng |
| --- | --- |
| Integer/pointer arguments | X0–X7 |
| Floating-point/SIMD arguments | V0–V7 |
| Integer/pointer return | X0, có thể thêm X1 tùy kiểu |
| Floating-point/vector return | V0, có thể thêm register theo kiểu |
| Frame pointer/link register | X29 / X30 |

Các register X19–X28 thường thuộc nhóm callee-saved; X29 thường được dùng làm frame pointer khi cần; X30 là link register nhận địa chỉ trở về từ lệnh gọi nhánh có liên kết. AAPCS64 còn có quy tắc chi tiết về SIMD/FP registers, stack, platform register và aggregate.

### So sánh nhanh

| Đặc điểm | System V AMD64 | Windows x64 | AAPCS64 |
| --- | --- | --- | --- |
| Kiến trúc | x86-64 | x86-64 | AArch64 |
| Integer args đầu tiên | RDI, RSI, RDX, RCX, R8, R9 | RCX, RDX, R8, R9 | X0–X7 |
| FP args | XMM0–XMM7 theo phân loại | XMM0–XMM3 theo vị trí | V0–V7 |
| Stack alignment | 16 byte tại ranh giới call theo ABI | 16 byte theo quy tắc ABI | 16 byte |
| Điểm riêng dễ nhận biết | Red zone 128 byte ở user-space ABI | Shadow space 32 byte | Link register X30 |

Không dùng bảng này để suy luận mọi chi tiết của aggregate, variadic call, vector ABI hoặc unwind. Những trường hợp đó có quy tắc bổ sung.

## 11. Return address và cách hàm quay lại caller

Sau khi callee hoàn tất, CPU phải biết địa chỉ tiếp tục thực thi ở caller. ABI và kiến trúc quy định cách lưu địa chỉ này:

- Trên x86-64, lệnh CALL thường đẩy return address lên stack.
- Trên AArch64, lệnh BL ghi địa chỉ trở về vào link register X30; callee có thể cần lưu X30 nếu tiếp tục gọi hàm khác hoặc cần giữ địa chỉ này.

Khác biệt này ảnh hưởng tới stack frame và prolog/epilog của hàm. Không nên giả định mọi kiến trúc đều lưu return address trên stack.

## 12. Stack là gì trong lời gọi hàm?

**Call stack (ngăn xếp lời gọi)** là vùng bộ nhớ được dùng để lưu trạng thái của các lời gọi hàm và dữ liệu tạm theo quy ước của runtime/ABI.

Một stack frame có thể chứa:

- Return address hoặc bản lưu link register.
- Register callee-saved mà hàm cần khôi phục.
- Local variables không được giữ trong register.
- Spill slots cho giá trị tạm.
- Tham số đặt trên stack.
- Vùng dành cho lời gọi hàm con.
- Padding để đáp ứng alignment.
- Metadata hoặc vùng đặc biệt theo ABI/runtime.

Compiler có thể không tạo frame pointer riêng, có thể giữ local variable trong register và có thể tối ưu hóa frame gần như biến mất. «Một hàm» không nhất thiết tương ứng với một stack frame cố định dễ nhìn trong mọi binary.

## 13. Stack pointer và frame pointer

- **Stack pointer (SP/RSP):** trỏ tới vị trí hiện tại của stack theo quy tắc kiến trúc/ABI.
- **Frame pointer (FP/RBP/X29):** register có thể được dùng làm mốc ổn định để truy cập dữ liệu trong frame.

Frame pointer hữu ích cho debugging, stack walking và một số cách truy cập local/argument. Nhưng compiler thường có thể bỏ frame pointer để dành register cho tính toán, dùng SP-relative addressing hoặc unwind metadata.

Vì vậy:

- Không phải hàm nào cũng có frame pointer.
- Không nên suy luận stack layout chỉ từ một register FP.
- Stack unwinding có thể cần metadata ngoài chuỗi frame pointer.

## 14. Bố trí stack frame khái quát

Một stack frame trên nhiều nền tảng có thể chứa các vùng như:

~~~text
Địa chỉ cao hơn
+-----------------------------+
| Caller frame / arguments    |
+-----------------------------+
| Return address or saved LR  |  (tùy kiến trúc/call path)
+-----------------------------+
| Saved callee-saved registers|
+-----------------------------+
| Local variables             |
| Spill slots                 |
| Temporary storage           |
+-----------------------------+
| Outgoing call area          |
+-----------------------------+
Địa chỉ thấp hơn
~~~

Đây chỉ là sơ đồ khái niệm. Thứ tự thật, hướng tăng/giảm địa chỉ, vị trí tham số, return address và vùng outgoing-call khác nhau theo kiến trúc và ABI. Nhiều kiến trúc phổ biến dùng stack tăng về địa chỉ thấp hơn, nhưng không nên coi đó là định nghĩa phổ quát của stack.

## 15. Stack alignment

**Alignment** là yêu cầu địa chỉ phải chia hết cho một bội số nhất định. ABI thường yêu cầu stack pointer được căn chỉnh tại ranh giới gọi hàm để:

- Hỗ trợ lệnh tải/lưu dữ liệu có yêu cầu alignment.
- Đảm bảo callee có thể tạo frame theo giả định thống nhất.
- Hỗ trợ SIMD/vector và kiểu dữ liệu có alignment lớn.
- Giúp compiler và runtime tạo mã máy hiệu quả.

Ví dụ, một số ABI 64-bit yêu cầu stack alignment 16 byte tại điểm gọi. Một số kiểu dữ liệu hoặc vùng stack có thể cần alignment lớn hơn theo điều kiện riêng.

Nếu caller làm sai alignment, callee có thể dùng lệnh giả định địa chỉ đã căn chỉnh và gặp lỗi hoặc hành vi không đúng trên một số kiến trúc.

### Alignment tại entry có thể khác tại call site

Trên x86-64 System V, stack được căn chỉnh theo quy tắc tại điểm CALL; lệnh CALL đẩy return address nên giá trị RSP quan sát khi vào callee có quan hệ lệch 8 byte so với ranh giới trước CALL. Trên các ABI khác, quy tắc entry/call-site cần đọc theo tài liệu tương ứng.

## 16. Red zone và shadow space

Hai khái niệm này thuộc những ABI cụ thể:

### Red zone của System V AMD64

System V AMD64 user-space ABI định nghĩa một vùng 128 byte ngay dưới stack pointer mà leaf function có thể dùng tạm mà không cần điều chỉnh RSP. Cơ chế này giúp một số hàm không phải tạo stack frame chỉ để lưu dữ liệu tạm.

Red zone không phải quy tắc chung của Windows x64, không nên dùng tùy tiện trong kernel code và không áp dụng nếu môi trường thực thi không tuân theo ABI tương ứng.

### Shadow/home space của Windows x64

Windows x64 yêu cầu caller dành vùng 32 byte cho bốn vị trí tham số register đầu tiên. Callee có thể dùng vùng đó theo quy tắc ABI. Nó là vùng thuộc call frame, không giống red zone.

Hai cơ chế có mục đích và vị trí khác nhau; không thể thay thế cho nhau.

## 17. Tham số đặt trên stack và trách nhiệm dọn stack

Khi tham số không được truyền hết bằng register, một số ABI đặt phần còn lại vào stack. Caller và callee phải thống nhất:

- Tham số nằm ở offset nào so với SP/frame pointer.
- Alignment và padding của từng tham số.
- Thứ tự các tham số trên stack.
- Ai điều chỉnh vùng stack dành cho lời gọi.

Trên một số calling convention 32-bit x86 cũ:

- cdecl thường để caller dọn phần stack arguments.
- stdcall thường để callee dọn phần stack arguments.

Trên các ABI 64-bit phổ biến hiện nay, quy tắc khác và thường caller quản lý vùng outgoing arguments của nó. Không được áp dụng ví dụ 32-bit cũ cho mọi nền tảng.

## 18. Tham số floating-point và vector

Floating-point và vector arguments thường có register class riêng. ABI có thể dùng XMM/YMM/ZMM trên x86 hoặc V-register trên AArch64.

Điều này có nghĩa hai hàm có cùng số tham số nhưng loại tham số khác nhau có thể dùng register khác nhau. Ví dụ:

~~~text
function f(integer a, floating b, integer c)

ABI may assign:
    a -> general-purpose argument register
    b -> floating-point/vector argument register
    c -> next eligible general-purpose argument register
~~~

Quy tắc phân bổ có thể phụ thuộc cả thứ tự và class của tham số, không chỉ vị trí tuyến tính. Với vector lớn hoặc kiểu đặc biệt, ABI có thể quy định thêm alignment và register class.

## 19. Aggregate: struct, record và kiểu lớn

Một aggregate có thể được truyền theo nhiều cách:

- Chia thành một hoặc nhiều register nếu ABI cho phép.
- Dùng floating-point/vector registers nếu các trường phù hợp.
- Truyền qua vùng nhớ trên stack.
- Truyền địa chỉ tới vùng nhớ do caller chuẩn bị.

Quy tắc phụ thuộc kích thước, alignment, field layout và phân loại ABI. Một struct nhỏ có thể đi trong register; struct lớn có thể được truyền gián tiếp.

### Hidden return pointer (sret)

Nếu kết quả quá lớn hoặc không thuộc loại trả trực tiếp qua register, ABI có thể dùng một con trỏ ẩn tới vùng nhớ caller cấp phát. Callee ghi kết quả vào vùng đó.

Con trỏ này thường được gọi là **structure return pointer** hoặc sret. Nó có thể chiếm một vị trí tham số theo quy tắc ABI, khiến vị trí register của các tham số nhìn thấy trong mã nguồn bị dịch chuyển.

Đây là một lý do việc suy luận register chỉ từ chữ ký ở mức ngôn ngữ có thể sai.

## 20. Variadic functions và tham số biến thiên

Hàm variadic nhận số lượng tham số thay đổi, ví dụ các hàm dạng printf-style. Caller và callee cần thống nhất:

- Tham số cố định được truyền thế nào.
- Các tham số biến thiên được phân loại theo kiểu nào.
- Thông tin cần thiết để callee đọc đúng register/stack arguments.
- Quy tắc promotion của kiểu dữ liệu ở tầng ngôn ngữ nếu có.

ABI có thể cần metadata hoặc quy tắc bổ sung để callee truy cập các tham số variadic nằm ở nhiều register class và stack. Không nên tự đọc stack theo một offset cố định.

### Rủi ro khi prototype không khớp

Nếu caller khai báo sai chữ ký hoặc kiểu tham số, callee có thể đọc sai register, sai kích thước hoặc sai cách diễn giải dữ liệu. Lỗi có thể không xuất hiện ngay mà chỉ lộ ra với một tổ hợp tham số khác.

## 21. Stack frame khi hàm gọi hàm khác

Khi callee lại gọi hàm khác, nó có thể cần:

- Bảo toàn return address hiện tại.
- Lưu các callee-saved registers mà nó sẽ sửa.
- Chuẩn bị outgoing arguments cho lời gọi con.
- Duy trì stack alignment trước call.
- Bảo đảm local values còn sống không bị ghi đè.

Một hàm leaf (không gọi hàm khác) có thể cần ít stack setup hơn. Compiler có thể tối ưu prolog/epilog, tail-call hoặc inline để giảm chi phí.

### Tail call

Tail call xảy ra khi một hàm kết thúc bằng cách chuyển tiếp sang hàm khác mà không cần tiếp tục công việc sau lời gọi. Nếu ABI và điều kiện tối ưu cho phép, compiler có thể tái sử dụng frame thay vì tạo frame mới. Điều này ảnh hưởng stack trace và số frame quan sát được.

## 22. Prolog và epilog

- **Prolog:** phần đầu hàm thiết lập trạng thái cần thiết, ví dụ điều chỉnh stack, lưu register và thiết lập frame pointer.
- **Epilog:** phần cuối hàm khôi phục register, điều chỉnh stack và trả quyền điều khiển.

Ví dụ khái niệm:

~~~text
function entry:
    save required registers
    allocate local stack space
    align stack if needed
    execute body
    restore registers
    release stack space
    return
~~~

Compiler có thể bỏ một số bước nếu không cần. Một hàm đơn giản có thể chỉ thực hiện lệnh return; một hàm khác có thể có prolog/epilog phức tạp do stack allocation, exception handling hoặc register pressure.

## 23. Stack unwinding và debugging

**Stack unwinding** là quá trình lần ngược các frame lời gọi để xác định đường gọi hoặc phục hồi trạng thái khi exception, signal, debugger hay profiler cần đi qua stack.

Unwinding có thể dựa vào:

- Frame pointer chain nếu có.
- Unwind metadata do compiler/linker tạo.
- Quy tắc ABI và thông tin register/stack.
- Runtime-specific metadata cho exception handling.

Nếu binary thiếu hoặc có unwind metadata sai, stack trace có thể bị cắt, debugger không đi qua được frame hoặc exception propagation thất bại.

### ABI và exception xuyên ranh giới

Calling convention tương thích chưa chắc bảo đảm có thể ném exception từ runtime/ngôn ngữ này qua runtime/ngôn ngữ khác. Exception ABI, personality routine, object lifetime và cách cleanup phải tương thích. Với ranh giới C/FFI, thường nên bắt exception ở phía nguồn và chuyển thành error code/result theo contract thay vì để exception tùy ý vượt qua ABI boundary.

## 24. ABI mismatch gây ra lỗi gì?

Nếu caller và callee không thống nhất calling convention, các lỗi có thể gồm:

- Callee đọc nhầm register và nhận sai tham số.
- Giá trị trả về bị đọc từ sai register/vùng nhớ.
- Callee ghi đè register mà caller kỳ vọng được bảo toàn.
- Stack pointer bị lệch hoặc khôi phục sai.
- Sai alignment làm lệnh load/store lỗi.
- Stack bị dọn hai lần hoặc không được dọn.
- Aggregate/variadic arguments bị giải mã sai.
- Unwind/debugging không thể khôi phục call stack.

Những lỗi này có thể gây crash, memory corruption hoặc dữ liệu sai mà không có thông báo rõ ràng.

## 25. Vì sao ABI phải thống nhất ở ranh giới FFI?

**Foreign Function Interface (FFI)** cho phép thành phần được viết hoặc biên dịch từ môi trường khác gọi nhau. Khi đi qua FFI, hai phía phải thống nhất:

- Calling convention.
- Kích thước và layout dữ liệu.
- Alignment và ownership.
- Cách truyền chuỗi, buffer, callback và handle.
- Cách biểu diễn lỗi.
- Quy tắc cấp phát/giải phóng bộ nhớ.
- Threading và callback lifetime.

Một wrapper có thể chuyển đổi giữa ABI của hai phía. Ví dụ, adapter nhận tham số theo ABI A rồi sắp xếp lại register/stack và chuyển dữ liệu sang ABI B. Adapter phải xử lý cả kiểu dữ liệu, không chỉ lệnh gọi.

## 26. C ABI thường được dùng làm ranh giới tương tác

C ABI thường được chọn làm boundary giữa các ngôn ngữ vì nhiều compiler/runtime hỗ trợ gọi hàm theo C-compatible ABI. Tuy nhiên, «C ABI» vẫn phụ thuộc nền tảng và toolchain.

Khi thiết kế interface tương tác:

- Dùng kiểu dữ liệu có kích thước và ý nghĩa rõ.
- Tránh để struct có layout phụ thuộc compiler không được kiểm soát.
- Cung cấp hàm tạo/hủy object thay vì để caller tự giải phóng bằng allocator khác.
- Dùng opaque handle khi không muốn công bố layout nội bộ.
- Quy định rõ ownership và lifetime của buffer.
- Trả error code/result thay vì để exception vượt boundary không tương thích.

Một C header giống nhau không đủ bảo đảm ABI ổn định nếu layout, packing, calling convention hoặc compiler flags thay đổi.

## 27. Symbol naming và name mangling

Compiler có thể biến tên hàm ở mã nguồn thành tên symbol khác trong binary để biểu diễn namespace, overload, kiểu tham số hoặc thông tin khác. Cơ chế này thường gọi là **name mangling**.

Nếu hai thành phần không thống nhất symbol naming, linker có thể không tìm được hàm hoặc liên kết nhầm symbol. Một số ngôn ngữ cung cấp cách khai báo symbol theo C linkage để dùng tên theo quy tắc tương thích C ABI.

Name mangling là một phần của khả năng tương tác binary nhưng không phải toàn bộ ABI. Tên symbol khớp vẫn chưa bảo đảm calling convention, data layout và ownership đúng.

## 28. Kiểm tra ABI trong thực tế

Khi điều tra một lỗi chỉ xuất hiện ở ranh giới thư viện/plugin/FFI:

1. Xác định kiến trúc, OS, compiler và ABI mà mỗi binary được build.
2. So sánh calling convention của declaration và implementation.
3. Kiểm tra kiểu tham số/return, kích thước và alignment.
4. Kiểm tra register caller-saved/callee-saved.
5. Kiểm tra stack alignment và vùng shadow/red zone nếu ABI có.
6. Kiểm tra struct packing, enum size, pointer width và hidden parameters.
7. Kiểm tra symbol name và linkage.
8. Kiểm tra unwind metadata và exception boundary.
9. Dùng disassembler/debugger để xem register/stack tại call site và function entry.
10. Tạo một test nhỏ gọi qua đúng boundary với nhiều loại tham số và kết quả.

Không nên chỉ nhìn source prototype rồi kết luận ABI khớp. Cần kiểm tra binary và compiler target thực tế.

## 29. Ví dụ minh họa lời gọi có tham số và kết quả

Giả sử một hàm khái niệm:

~~~text
long combine(long a, double b, long c)
~~~

Tùy ABI:

- a có thể vào general-purpose argument register đầu tiên.
- b có thể vào floating-point/vector argument register.
- c có thể vào general-purpose register kế tiếp theo quy tắc phân loại.
- Kết quả long có thể trả qua integer return register.
- Caller phải bảo toàn các giá trị sống trong caller-saved registers.
- Callee phải khôi phục callee-saved registers mà nó thay đổi.
- Stack phải đúng alignment tại điểm gọi.

Không có một cách gán register duy nhất đúng cho mọi nền tảng. Ví dụ này dùng để thấy cùng một chữ ký logic vẫn cần ABI xác định cách truyền cụ thể.

## 30. Checklist thiết kế ABI boundary

- [ ] Caller và callee được build theo ABI tương thích.
- [ ] Calling convention được khai báo rõ ở cả hai phía.
- [ ] Parameter/return types có layout và kích thước thống nhất.
- [ ] Aggregate, variadic và hidden return parameters được hiểu đúng.
- [ ] Caller-saved/callee-saved registers được tuân thủ.
- [ ] Stack alignment và stack argument area đúng ABI.
- [ ] Red zone/shadow space chỉ dùng khi ABI tương ứng cho phép.
- [ ] Ownership và lifetime của object/buffer được định nghĩa.
- [ ] Cách cấp phát/giải phóng bộ nhớ không bị trộn allocator tùy tiện.
- [ ] Error/exception không vượt boundary ngoài contract.
- [ ] Symbol naming/linkage và versioning tương thích.
- [ ] Unwind/debug metadata phù hợp nếu cần stack trace/exception.
- [ ] Có test tích hợp với binary thật trên target platform.

## 31. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «ABI và API là một.» | API là hợp đồng mã nguồn/hành vi; ABI là hợp đồng nhị phân. |
| «Cùng CPU architecture nghĩa là cùng calling convention.» | Cùng kiến trúc có thể có ABI khác theo OS/toolchain, như System V và Windows x64. |
| «Tham số luôn được truyền theo thứ tự trên stack.» | Nhiều ABI dùng register cho integer, pointer và floating-point; aggregate có quy tắc riêng. |
| «Callee được phép thay đổi mọi register.» | Callee phải khôi phục các callee-saved registers mà nó thay đổi. |
| «Caller phải lưu mọi register trước khi gọi.» | Caller chỉ phải bảo toàn các giá trị cần sống qua call trong register volatile theo ABI. |
| «Mọi kiến trúc lưu return address trên stack.» | x86 CALL thường đẩy return address; AArch64 dùng link register X30. |
| «Hàm nào cũng có frame pointer.» | Compiler có thể omit frame pointer và dùng unwind metadata. |
| «Stack luôn tăng về địa chỉ thấp hơn.» | Đây là quy ước phổ biến trên nhiều nền tảng, không phải định nghĩa chung cho mọi kiến trúc. |
| «16-byte alignment áp dụng cho mọi ABI.» | Alignment phụ thuộc ABI, loại dữ liệu và ranh giới call. |
| «Red zone và shadow space là cùng một vùng.» | Red zone thuộc System V AMD64; shadow space thuộc Windows x64 và có mục đích khác. |
| «Struct luôn được truyền bằng cách copy toàn bộ lên stack.» | Aggregate có thể chia register, truyền gián tiếp hoặc đặt trên stack tùy ABI. |
| «Symbol name khớp nghĩa là ABI tương thích.» | Còn phải khớp calling convention, layout, register, stack và ownership. |
| «Có thể ném exception qua mọi FFI boundary.» | Exception/unwind runtime phải tương thích; thường cần chuyển lỗi thành result/error code ở boundary. |

## 32. Tự kiểm tra

**Câu 1.** ABI khác API ở điểm nào?

**Câu 2.** Calling convention quy định những điều gì giữa caller và callee?

**Câu 3.** Caller-saved và callee-saved registers khác nhau thế nào?

**Câu 4.** Vì sao caller phải bảo toàn giá trị còn cần dùng nếu nó nằm trong volatile register?

**Câu 5.** Vì sao cùng x86-64 nhưng System V AMD64 và Windows x64 không thể tùy tiện gọi chéo?

**Câu 6.** Stack alignment giúp bảo đảm điều gì?

**Câu 7.** Red zone khác shadow space thế nào?

**Câu 8.** Vì sao một hàm có thể nhận hidden return pointer dù chữ ký nguồn không thể hiện con trỏ đó?

**Câu 9.** Vì sao stack trace vẫn có thể hoạt động khi compiler bỏ frame pointer?

**Câu 10.** Vì sao không nên để exception tùy ý vượt qua một C ABI boundary?

### Gợi ý đáp án

1. API mô tả giao diện và hành vi ở mức mã nguồn; ABI mô tả cách các binary tương tác ở mức register, stack, layout và linkage.
2. Cách truyền tham số, trả kết quả, bảo toàn register, căn chỉnh stack và trách nhiệm quản lý vùng tham số trên stack.
3. Caller-saved có thể bị callee ghi đè; callee-saved phải được callee khôi phục nếu nó thay đổi.
4. Vì callee được phép dùng volatile register; nếu caller cần giá trị sau call, caller phải lưu hoặc tái tạo nó.
5. Vì hai ABI dùng register arguments, stack layout, register preservation và vùng call frame khác nhau.
6. Đảm bảo địa chỉ stack đáp ứng yêu cầu của ABI và các lệnh load/store hoặc kiểu dữ liệu có alignment tương ứng.
7. Red zone là vùng 128 byte dưới RSP theo System V AMD64 user-space ABI; shadow space là 32 byte caller dành cho callee theo Windows x64.
8. Vì ABI có thể yêu cầu caller cấp vùng nhớ cho aggregate return lớn và truyền địa chỉ đó như tham số ẩn.
9. Compiler có thể phát sinh unwind metadata để debugger/runtime khôi phục frame mà không cần frame-pointer chain.
10. Vì exception object, unwinding, cleanup và runtime ABI có thể không tương thích; boundary nên bắt và chuyển thành error contract ổn định.

## 33. Ghi nhớ

Khi một hàm hoặc thư viện được gọi qua ranh giới binary, hãy hỏi:

1. **Hai phía dùng ABI nào?** Kiến trúc, OS và toolchain có tương thích không?
2. **Tham số nằm ở đâu?** General-purpose registers, FP/vector registers hay stack?
3. **Kết quả trả về thế nào?** Return register hay vùng nhớ do caller cấp phát?
4. **Register nào phải được bảo toàn?** Caller-saved và callee-saved đã được tuân thủ chưa?
5. **Stack có đúng layout và alignment?** Có shadow space, red zone, outgoing arguments hoặc saved state nào cần thiết?
6. **Boundary có thêm quy tắc nào?** Aggregate, variadic arguments, unwind, symbol naming, ownership và exception handling?

ABI là hợp đồng nhị phân giúp caller và callee thống nhất cách truyền tham số, trả kết quả, sử dụng register và tổ chức stack. Caller phải bảo toàn các giá trị sống trong volatile registers; callee phải khôi phục các non-volatile registers mà nó thay đổi; cả hai phải tuân thủ stack alignment và layout theo ABI. Những chi tiết như register map, red zone, shadow space, return address và aggregate classification khác nhau giữa System V AMD64, Windows x64, AAPCS64 và các ABI khác.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu calling convention và stack layout giúp tích hợp thư viện, plugin và FFI an toàn, chẩn đoán lỗi binary mismatch, xây dựng adapter tương thích và duy trì khả năng tương tác giữa các thành phần được biên dịch độc lập.
