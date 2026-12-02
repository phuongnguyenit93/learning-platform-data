# Truyền tham số, giá trị trả về và bảo toàn thanh ghi theo ABI

Khi một hàm gọi hàm khác, hai bên phải thống nhất cách truyền đối số, nơi đặt giá trị trả về, thanh ghi nào được phép thay đổi và cách tổ chức stack. Quy ước này được gọi là **calling convention**. Nó là một phần quan trọng của **Application Binary Interface (ABI)**, giúp mã được biên dịch từ các file hoặc thư viện khác nhau có thể gọi lẫn nhau đúng cách.

ABI quy định hợp đồng ở mức nhị phân. Một hàm có thể chạy đúng thuật toán nhưng vẫn làm hỏng chương trình nếu vi phạm ABI, chẳng hạn ghi đè thanh ghi callee-saved, làm sai stack alignment hoặc đọc đối số từ sai thanh ghi. Vì vậy, khi đọc assembly, viết hàm assembly hoặc liên kết thư viện, cần biết rõ ABI của nền tảng đang dùng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt ISA, ABI và calling convention.
- Mô tả chu trình gọi hàm, truyền đối số, tạo stack frame và trả về.
- Xác định thanh ghi truyền đối số và thanh ghi nhận giá trị trả về trên các ABI phổ biến.
- Phân biệt caller-saved và callee-saved registers.
- Giải thích trách nhiệm bảo toàn thanh ghi của caller và callee.
- Áp dụng quy tắc stack alignment và hiểu vai trò của shadow space/red zone.
- Giải thích cách ABI xử lý đối số floating-point, đối số trên stack, hàm variadic và aggregate return.
- Đọc ví dụ assembly x86-64 System V và Windows x64.
- Nhận diện lỗi ABI thường gặp khi viết assembly hoặc gọi thư viện.
- Dùng compiler output và debugger để kiểm tra cách truyền tham số thực tế.

## 1. ISA, ABI và calling convention

Ba khái niệm liên quan nhưng không đồng nghĩa:

- **Instruction Set Architecture (ISA):** tập lệnh mà CPU hiểu, các thanh ghi kiến trúc, kiểu dữ liệu, chế độ địa chỉ và hành vi lệnh. Ví dụ: x86-64 và AArch64.
- **Application Binary Interface (ABI):** hợp đồng để các thành phần đã biên dịch có thể tương tác ở mức nhị phân. ABI có thể quy định calling convention, kích thước/căn chỉnh kiểu dữ liệu, quy tắc symbol/linking, object format, exception/unwind và một số quy tắc hệ thống.
- **Calling convention:** phần quy định cụ thể cách gọi hàm: đối số đi qua thanh ghi hay stack, giá trị trả về nằm ở đâu, thanh ghi nào caller/callee phải bảo toàn và stack phải căn chỉnh ra sao.

Hai hệ thống cùng dùng ISA x86-64 vẫn có thể dùng ABI khác nhau. Ví dụ, Linux và nhiều hệ Unix dùng System V AMD64 ABI; Windows dùng Microsoft x64 calling convention. Một hàm assembly tuân theo quy tắc của Linux không thể mặc định được gọi an toàn theo ABI Windows.

### Vì sao cần một hợp đồng chung?

Giả sử chương trình C gọi một hàm được viết bằng assembly. Compiler của C cần biết đối số đầu tiên nằm ở đâu, giá trị trả về đọc từ đâu và thanh ghi nào còn giữ giá trị sau lệnh `call`. Hàm assembly cần làm đúng những điều đó. Nếu hai bên không cùng tuân theo ABI, chương trình có thể lỗi dù từng đoạn mã riêng lẻ có vẻ hợp lý.

ABI cũng cho phép thư viện được biên dịch độc lập với ứng dụng. Khi cả hai dùng cùng ABI và các điều kiện tương thích khác, linker có thể nối các object file thành chương trình thực thi.

## 2. Chu trình gọi và trả về của một hàm

Một lời gọi hàm thông thường có thể được hình dung qua các bước:

1. Caller chuẩn bị đối số theo calling convention.
2. Caller bảo vệ những giá trị trong caller-saved registers mà nó còn cần sau lời gọi.
3. Caller thực hiện lệnh gọi, chẳng hạn `call` trên x86-64 hoặc `bl` trên AArch64.
4. Callee nhận đối số, có thể lưu thanh ghi callee-saved mà nó sẽ sử dụng và tạo vùng stack cần thiết.
5. Callee thực hiện công việc, đặt kết quả vào vị trí ABI quy định.
6. Callee khôi phục các thanh ghi callee-saved đã thay đổi và trả quyền điều khiển về caller.
7. Caller đọc kết quả và tiếp tục.

```mermaid
sequenceDiagram
    participant Caller
    participant ABI as Quy ước gọi hàm
    participant Callee
    Caller->>Caller: Chuẩn bị đối số
    Caller->>Callee: call / bl
    Note over Caller,Callee: Đối số ở register hoặc stack theo ABI
    Callee->>Callee: Prologue, lưu thanh ghi cần bảo toàn
    Callee->>Callee: Thực thi thân hàm
    Callee->>Callee: Đặt giá trị trả về
    Callee-->>Caller: ret / ret tương ứng
    Caller->>Caller: Đọc kết quả và tiếp tục
```

Trình biên dịch có thể tối ưu hoặc loại bỏ một số bước. Hàm leaf không gọi hàm khác có thể không cần lưu địa chỉ trả về ra stack ngoài cơ chế của lệnh gọi; compiler cũng có thể bỏ frame pointer hoặc dùng tail call. Dù cách triển khai thay đổi, hợp đồng ABI vẫn phải được giữ.

## 3. Truyền đối số bằng thanh ghi và stack

CPU có số lượng thanh ghi hữu hạn nhưng hàm có thể nhận nhiều đối số. ABI thường ưu tiên truyền các đối số đầu qua thanh ghi để giảm truy cập bộ nhớ. Khi số lượng hoặc loại đối số vượt khả năng thanh ghi, phần còn lại được đặt trên stack hoặc truyền qua vùng nhớ theo quy tắc ABI.

Ví dụ hàm C:

```c
long combine(long a, long b, long c) {
    return a + 2 * b + 3 * c;
}
```

Compiler cần ánh xạ `a`, `b`, `c` vào các vị trí mà caller và callee cùng hiểu. Trên x86-64 System V, ba đối số integer/pointer đầu thường nằm trong `RDI`, `RSI`, `RDX`. Trên Windows x64, chúng thường nằm trong `RCX`, `RDX`, `R8`.

Đối số vượt số thanh ghi được quy định sẽ nằm trên stack. Vị trí, padding và alignment phụ thuộc ABI; không nên tự suy ra bằng cách đếm số lệnh `push` trong một hàm đã tối ưu.

### Đối số không nhất thiết đều là integer

ABI thường phân loại đối số theo kiểu dữ liệu:

- Integer và pointer.
- Floating-point.
- Vector/SIMD.
- Aggregate như `struct` hoặc `union`.

Một số ABI có nhóm thanh ghi riêng cho floating-point/vector. Aggregate có thể được chia thành các phần và đặt vào nhiều thanh ghi, hoặc được truyền qua stack/vùng nhớ. Quy tắc cụ thể phải tra đúng ABI và kiểu dữ liệu.

## 4. Caller-saved và callee-saved registers

Đây là một trong những quy tắc quan trọng nhất khi gọi hàm.

### Caller-saved (volatile) registers

Caller-saved là các thanh ghi mà **callee được phép ghi đè**. Nếu caller đang giữ giá trị cần dùng sau lời gọi, caller phải tự lưu giá trị đó trước khi gọi và khôi phục sau khi hàm trả về.

Ví dụ: caller giữ biến tạm trong `R10`, rồi gọi hàm khác. Nếu ABI quy định `R10` là caller-saved, caller không được giả định `R10` còn nguyên sau `call`.

### Callee-saved (non-volatile) registers

Callee-saved là các thanh ghi mà **callee phải khôi phục giá trị ban đầu** nếu callee sử dụng và làm thay đổi chúng. Caller có thể dựa vào việc các thanh ghi này còn nguyên sau khi hàm trả về.

Nếu callee không dùng một thanh ghi callee-saved, nó không cần lưu/khôi phục thanh ghi đó. Nếu có dùng, cách phổ biến là lưu vào stack ở prologue và khôi phục ở epilogue.

### So sánh trách nhiệm

| Loại thanh ghi | Ai chịu trách nhiệm bảo toàn? | Caller được giả định điều gì sau call? |
|---|---|---|
| Caller-saved / volatile | Caller lưu nếu còn cần giá trị | Giá trị có thể đã thay đổi |
| Callee-saved / non-volatile | Callee khôi phục nếu đã thay đổi | Giá trị ban đầu được giữ nguyên |

Quy tắc này không nói thanh ghi nào “quan trọng hơn”. Nó chia chi phí lưu trạng thái giữa hai phía để compiler có thể tối ưu theo cách sử dụng thực tế.

## 5. Ví dụ caller-saved và callee-saved trên x86-64

Giả sử một hàm cần giữ giá trị tạm qua lời gọi hàm khác. Compiler có thể đặt giá trị đó vào thanh ghi callee-saved, hoặc spill ra stack nếu phù hợp.

Ví dụ assembly theo System V AMD64:

```asm
; long wrapper(long x)
; long helper(long x)
;
; SysV: x được truyền trong RDI, kết quả trong RAX.

wrapper:
    push    rbx             ; RBX là callee-saved: lưu giá trị cũ
    lea     rbx, [rdi + 1]  ; giữ x + 1 qua lời gọi helper
    call    helper          ; helper có thể ghi đè caller-saved
    add     rax, rbx        ; kết quả helper + giá trị đã giữ
    pop     rbx             ; khôi phục RBX của caller
    ret
```

Ở ví dụ này, `wrapper` thay đổi `RBX`, nên phải khôi phục `RBX` trước khi trả về. `RDI` là caller-saved, nhưng không cần lưu vì wrapper không dùng lại đối số sau lệnh gọi `helper`. `RAX` chứa kết quả trả về của `helper` và cũng là thanh ghi caller-saved; wrapper dùng kết quả ngay sau call.

`push rbx` làm stack pointer giảm 8 byte. Khi vào hàm theo SysV AMD64, `RSP` thường có giá trị lệch 8 byte so với biên 16 byte vì lệnh `call` đã đẩy return address. Push thêm 8 byte làm `RSP` căn chỉnh về 16 byte trước lệnh `call helper`, đáp ứng yêu cầu alignment trong ví dụ này.

Nếu hàm lưu nhiều thanh ghi hoặc cấp phát local variables, compiler tính toàn bộ kích thước prologue sao cho stack vẫn đúng alignment tại mọi điểm cần thiết.

## 6. System V AMD64 ABI trên Linux và nhiều hệ Unix

System V AMD64 ABI là calling convention phổ biến cho chương trình x86-64 trên Linux và nhiều hệ Unix-like. Bảng sau mô tả quy tắc cơ bản cho lời gọi hàm thông thường; aggregate, vector, variadic và một số kiểu đặc biệt có quy tắc phân loại bổ sung.

### Thanh ghi truyền đối số

| Nhóm đối số | Thanh ghi theo thứ tự |
|---|---|
| Integer/pointer | `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9` |
| Floating-point | `XMM0` đến `XMM7` |

Hai nhóm thanh ghi được phân bổ độc lập theo phân loại đối số. Ví dụ:

```c
long calculate(long a, double scale, int mode, float bias, long count);
```

Với các kiểu scalar đơn giản, ánh xạ thường là:

| Đối số | Vị trí |
|---|---|
| `a` (`long`) | `RDI` |
| `scale` (`double`) | `XMM0` |
| `mode` (`int`) | `RSI` |
| `bias` (`float`) | `XMM1` |
| `count` (`long`) | `RDX` |

Nếu hết thanh ghi phù hợp hoặc aggregate không thể phân vào thanh ghi theo quy tắc ABI, đối số có thể được truyền qua stack. Không thể chỉ nhìn vị trí thứ nhất/thứ hai trong danh sách tham số để suy ra một thanh ghi duy nhất cho mọi loại dữ liệu.

### Thanh ghi giá trị trả về

| Kiểu kết quả phổ biến | Vị trí trả về |
|---|---|
| Integer/pointer scalar | `RAX` |
| Một số kết quả integer rộng hơn 64 bit | `RDX:RAX` theo quy tắc kiểu |
| `float`/`double` | `XMM0` |
| Một số aggregate nhỏ | Một hoặc nhiều thanh ghi integer/SSE theo phân loại ABI |

Aggregate lớn hoặc aggregate thuộc loại memory có thể được trả qua **hidden structure-return pointer**: caller cấp vùng nhớ, truyền địa chỉ vùng đó như đối số ẩn, callee ghi kết quả vào vùng nhớ và thường trả lại chính con trỏ trong `RAX`. Việc dùng thanh ghi hay hidden pointer phụ thuộc kích thước và phân loại aggregate, không chỉ dựa vào tên `struct`.

### Caller-saved và callee-saved

| Nhóm | Thanh ghi tiêu biểu |
|---|---|
| Caller-saved | `RAX`, `RCX`, `RDX`, `RSI`, `RDI`, `R8`–`R11` và các thanh ghi vector theo quy tắc SysV |
| Callee-saved | `RBX`, `RBP`, `R12`–`R15`, `RSP` |

Các thanh ghi vector XMM/YMM/ZMM thông thường là volatile theo SysV AMD64. ABI còn có quy tắc cho thanh ghi điều khiển floating-point, trạng thái vector và một số thanh ghi đặc biệt; khi viết mã assembly dùng SIMD hoặc floating-point nâng cao, cần tra đúng phiên bản ABI và target ISA.

### Stack alignment

Với lời gọi hàm SysV AMD64 thông thường:

- Caller căn chỉnh `RSP` theo biên 16 byte trước khi thực hiện `call`.
- Lệnh `call` đẩy return address 8 byte.
- Khi callee bắt đầu, thông thường `RSP mod 16 = 8`.
- Sau prologue, callee phải tổ chức stack đúng alignment trước khi tự gọi hàm khác hoặc dùng lệnh yêu cầu alignment.

Một số trường hợp truyền vector qua stack có thể yêu cầu alignment lớn hơn, chẳng hạn 32 byte cho một số đối số stack chứa `__m256`. Vì vậy 16 byte là quy tắc nền tảng, nhưng không phải mọi trường hợp đều chỉ cần 16 byte.

### Red zone

SysV AMD64 dành một **red zone 128 byte** ngay dưới địa chỉ `RSP` hiện tại cho mã user-space. Hàm leaf có thể dùng vùng này cho dữ liệu tạm mà không cần dịch `RSP`, vì ABI bảo vệ vùng đó khỏi bị signal/interrupt handler ở user-space ghi đè theo quy tắc nền tảng.

Red zone không phù hợp cho kernel code hoặc môi trường không tuân theo quy tắc user-space ABI. Khi biên dịch kernel hoặc mã đặc biệt, compiler thường được cấu hình không dùng red zone.

## 7. Windows x64 calling convention

Windows x64 dùng một quy tắc khác System V AMD64, dù cùng ISA x86-64. Khác biệt này rất quan trọng khi gọi DLL, viết assembly trên Windows hoặc liên kết mã giữa các môi trường.

### Bốn vị trí đối số đầu

Windows x64 dùng bốn vị trí thanh ghi theo **vị trí tham số**:

| Vị trí tham số | Integer/pointer | Floating-point |
|---:|---|---|
| 1 | `RCX` | `XMM0` |
| 2 | `RDX` | `XMM1` |
| 3 | `R8` | `XMM2` |
| 4 | `R9` | `XMM3` |

Khác với SysV, đây là các slot theo vị trí. Nếu tham số thứ nhất là integer và tham số thứ hai là double, chúng thường dùng `RCX` và `XMM1`, không phải `RCX` và `XMM0`.

Các tham số sau bốn vị trí đầu được truyền qua stack theo layout và alignment của ABI.

### Shadow space (home space)

Caller phải dành **32 byte shadow space** trên stack cho bốn vị trí đối số thanh ghi trước mỗi lời gọi hàm. Callee có thể dùng vùng này để spill các đối số thanh ghi nếu cần. Caller cũng dành vùng stack cho các đối số bổ sung.

Tại entry của callee, return address nằm ở `[RSP]`; vùng shadow space thường bắt đầu ở `[RSP+8]` và chiếm 32 byte tiếp theo. Đối số thứ năm trở đi nằm sau vùng đó theo layout stack của ABI.

### Thanh ghi trả về và bảo toàn

| Loại | Quy tắc phổ biến |
|---|---|
| Integer/pointer return | `RAX` |
| Floating-point return | `XMM0` |
| Caller-saved GPR | `RAX`, `RCX`, `RDX`, `R8`–`R11` |
| Callee-saved GPR | `RBX`, `RBP`, `RDI`, `RSI`, `R12`–`R15`, `RSP` |
| Caller-saved vector | `XMM0`–`XMM5` |
| Callee-saved vector | `XMM6`–`XMM15` |

Các kiểu aggregate và vector trả về có quy tắc riêng; một số struct được trả trong `RAX` hoặc cặp thanh ghi, một số cần hidden return pointer. Cần tra Microsoft x64 ABI cho kiểu cụ thể.

### Stack alignment và red zone

Windows x64 yêu cầu stack được căn chỉnh 16 byte tại các điểm gọi hàm theo quy ước. Khi vào callee sau lệnh `call`, return address làm `RSP` lệch 8 byte so với biên 16 byte. Caller phải cấp shadow space và vùng đối số stack; callee tổ chức prologue/epilogue phù hợp.

Windows x64 **không có red zone** tương đương SysV. Không được dùng vùng dưới `RSP` như vùng local tạm mà không điều chỉnh stack theo ABI.

### Variadic functions

Với hàm variadic như `printf`, Windows x64 yêu cầu một số đối số floating-point trong bốn vị trí đầu được nhân đôi vào thanh ghi integer tương ứng để hỗ trợ quy tắc varargs. Đây là khác biệt cần lưu ý khi viết lời gọi assembly trực tiếp.

## 8. So sánh nhanh System V AMD64 và Windows x64

| Thuộc tính | System V AMD64 | Windows x64 |
|---|---|---|
| Đối số integer/pointer đầu | `RDI`, `RSI`, `RDX`, `RCX`, `R8`, `R9` | `RCX`, `RDX`, `R8`, `R9` theo bốn vị trí |
| Đối số FP đầu | `XMM0`–`XMM7`, phân bổ độc lập | `XMM0`–`XMM3` theo vị trí tham số |
| Thanh ghi integer trả về | `RAX` | `RAX` |
| Thanh ghi FP trả về | `XMM0` | `XMM0` |
| Shadow space | Không có vùng 32 byte bắt buộc kiểu Windows | Caller dành 32 byte |
| Red zone | 128 byte trong user-space ABI | Không có |
| Callee-saved GPR tiêu biểu | `RBX`, `RBP`, `R12`–`R15`, `RSP` | `RBX`, `RBP`, `RDI`, `RSI`, `R12`–`R15`, `RSP` |
| Callee-saved vector tiêu biểu | Vector registers thông thường volatile | `XMM6`–`XMM15` |

Không được trộn hai cột. Một hàm assembly nhận đối số đầu trong `RDI` nhưng được gọi theo Windows x64 sẽ đọc sai dữ liệu nếu caller đã đặt đối số vào `RCX`.

## 9. Tổng quan AArch64 (ARM 64-bit)

Trên AArch64, AAPCS64 là quy ước thủ tục phổ biến trong hệ sinh thái ARM. Với các đối số scalar thông thường:

| Mục đích | Thanh ghi |
|---|---|
| Đối số integer/pointer | `X0`–`X7` |
| Đối số floating-point/SIMD | `V0`–`V7` |
| Giá trị integer trả về | `X0` (một số kết quả rộng dùng thêm `X1`) |
| Giá trị FP/vector trả về | `V0` (một số kết quả dùng thêm `V1`) |
| Callee-saved GPR tiêu biểu | `X19`–`X29` và `SP` theo quy tắc AAPCS64 |

`X30` là link register (LR), được lệnh `BL` ghi địa chỉ trở về. Hàm leaf có thể trả về trực tiếp bằng `RET`; hàm non-leaf cần giữ địa chỉ trở về nếu sẽ gọi hàm khác và làm thay đổi LR, thường bằng cách lưu LR vào stack trong prologue.

Stack pointer AArch64 phải giữ alignment 16 byte tại các điểm giao tiếp công khai theo AAPCS64. Các quy tắc chi tiết cho SIMD, scalable vector, aggregate, `X18` và platform register phụ thuộc ABI/platform; khi viết assembly cần dùng đúng AAPCS64 variant của hệ điều hành.

## 10. Truyền đối số trên stack và stack frame

Khi số lượng đối số vượt thanh ghi được cấp, ABI đặt phần còn lại trên stack. Stack thường tăng trưởng xuống địa chỉ thấp hơn trên x86-64 và AArch64, nhưng cách sắp xếp đối số, padding và alignment được quy định bởi ABI.

Stack frame của một hàm có thể chứa:

- Return address (được lệnh gọi lưu hoặc được lưu trong link register tùy ISA).
- Thanh ghi callee-saved cần khôi phục.
- Local variables và temporary values.
- Spill slots khi compiler cần đưa giá trị từ register ra stack.
- Vùng outgoing arguments cho các hàm mà callee sẽ gọi.
- Shadow/home space theo ABI Windows x64.

```text
Địa chỉ cao
┌──────────────────────────────┐
│ Đối số được truyền trên stack│
├──────────────────────────────┤
│ Return address / saved LR    │
├──────────────────────────────┤
│ Saved callee-saved registers │
├──────────────────────────────┤
│ Local variables              │
├──────────────────────────────┤
│ Spill slots / outgoing args  │
└──────────────────────────────┘
Địa chỉ thấp (stack thường tăng xuống)
```

Đây là hình minh họa, không phải layout cố định cho mọi hàm. Compiler có thể bỏ frame pointer, dùng register cho local variables hoặc tái sử dụng vùng stack khi lifetime của biến không chồng lấp.

### Frame pointer không bắt buộc trong mọi hàm

`RBP` trên x86-64 hoặc `X29` trên AArch64 thường có thể dùng làm frame pointer, nhưng compiler có thể dùng thanh ghi đó cho mục đích khác khi tối ưu bỏ frame pointer. Debugger vẫn có thể unwind stack nhờ metadata unwind hoặc quy tắc ABI nếu được tạo đầy đủ.

## 11. Stack alignment và lỗi khó tìm

Một số lệnh SIMD hoặc mã thư viện giả định stack được căn chỉnh theo ABI. Nếu hàm assembly làm sai `RSP`, lời gọi tiếp theo có thể crash hoặc đọc/ghi sai vùng nhớ.

Ví dụ lỗi thường gặp trên SysV AMD64:

```asm
bad_function:
    sub     rsp, 16
    call    helper          ; có thể gọi helper với stack sai alignment
    add     rsp, 16
    ret
```

Ở entry SysV AMD64 thông thường, `RSP mod 16 = 8`. Trừ 16 không đổi phần dư, nên `RSP` vẫn lệch 8 byte ngay trước `call`; đây là lỗi alignment. Nếu chỉ cần cấp 8 byte trong trường hợp entry chuẩn, `sub rsp, 8` sẽ đưa `RSP` về bội số 16. Tuy nhiên, phải tính toàn bộ các lệnh push/cấp phát của prologue, không copy một đoạn chỉnh stack mà không kiểm tra trạng thái hiện tại.

Quy tắc thực tế: xác định alignment tại entry, tính số byte đã push/cấp phát, rồi bảo đảm `RSP` đạt alignment yêu cầu ngay trước mỗi lệnh call. Khôi phục chính xác stack trước khi return.

## 12. Hàm variadic và default argument promotions

Hàm variadic nhận số lượng đối số thay đổi, ví dụ:

```c
printf("count=%d value=%.2f\n", count, value);
```

Compiler và callee phải tuân theo quy tắc ABI cho phần đối số cố định và phần biến thiên. Trong C, default argument promotions áp dụng cho đối số sau dấu `...`: `float` được nâng thành `double`, các kiểu integer hẹp được integer-promote thường thành `int` hoặc `unsigned int`.

Trên SysV AMD64, `%al` truyền **giới hạn trên** của số thanh ghi vector được dùng để truyền đối số cho lời gọi variadic theo quy tắc ABI. Trên Windows x64, floating-point arguments trong các vị trí register đầu được nhân đôi vào register integer tương ứng cho lời gọi variadic. Đây là lý do không nên tự viết lời gọi `printf` bằng assembly nếu chưa nắm ABI cụ thể.

Đối số variadic phải khớp với format string và kiểu mà callee đọc. Nếu format string yêu cầu `double` nhưng caller truyền sai kiểu, hành vi có thể không xác định hoặc gây lỗi dữ liệu.

## 13. Aggregate, struct và hidden return pointer

Với hàm trả về scalar, vị trí kết quả thường đơn giản như `RAX` hoặc `XMM0`. Với `struct`, `union` hoặc vector lớn, ABI cần quy định cách phân loại và truyền kết quả.

Ví dụ:

```c
struct Pair {
    long first;
    long second;
};

struct Pair make_pair(long a, long b);
```

Trên một ABI, `Pair` nhỏ có thể được trả qua hai thanh ghi. Với aggregate lớn hơn hoặc bị phân loại là memory, caller có thể cấp vùng nhớ và truyền con trỏ ẩn cho callee ghi kết quả. Con trỏ ẩn này có thể làm thay đổi vị trí các đối số tường minh.

Do quy tắc aggregate khác nhau giữa SysV, Windows và AArch64, không nên viết assembly dựa trên kích thước struct một cách cảm tính. Hãy kiểm tra ABI và compiler output cho đúng target.

## 14. Caller và callee cần làm gì?

### Trách nhiệm của caller

1. Đặt đối số vào thanh ghi hoặc stack theo đúng thứ tự/phân loại ABI.
2. Cấp shadow space hoặc vùng stack cần thiết nếu ABI yêu cầu.
3. Căn chỉnh stack đúng trước lệnh gọi.
4. Lưu các giá trị trong caller-saved registers nếu còn cần sau call.
5. Giả định caller-saved registers có thể bị thay đổi sau call.
6. Đọc kết quả từ đúng thanh ghi hoặc vùng nhớ trả về.

### Trách nhiệm của callee

1. Đọc đối số theo đúng ABI.
2. Nếu dùng thanh ghi callee-saved, lưu giá trị cũ và khôi phục trước khi return.
3. Duy trì stack alignment và stack pointer theo quy tắc ABI.
4. Đặt kết quả vào đúng thanh ghi hoặc vùng nhớ.
5. Khôi phục stack frame và các trạng thái cần bảo toàn.
6. Trả quyền điều khiển đúng cách.

### Vì sao không phải callee lưu tất cả thanh ghi?

Nếu callee phải lưu mọi thanh ghi, mỗi lời gọi sẽ tốn nhiều thao tác memory không cần thiết. Nếu caller phải lưu mọi thanh ghi, chi phí cũng tăng. ABI chọn một tập volatile và non-volatile để mỗi phía chỉ trả chi phí cho trạng thái mà nó thực sự cần giữ.

## 15. Gọi hàm từ C và xem assembly

Tạo file `abi_demo.c`:

```c
long add3(long a, long b, long c) {
    return a + b + c;
}

double scale_value(double value, double factor) {
    return value * factor;
}

int main(void) {
    long total = add3(10, 20, 30);
    double scaled = scale_value(1.5, 4.0);
    return (total == 60 && scaled == 6.0) ? 0 : 1;
}
```

Trên Linux x86-64, biên dịch assembly để quan sát:

```bash
gcc -O0 -S -masm=intel abi_demo.c -o abi_demo.s
gcc -O2 -S -masm=intel abi_demo.c -o abi_demo_opt.s
```

Ở mức `-O0`, compiler thường tạo stack frame dễ quan sát hơn. Ở `-O2`, compiler có thể inline hàm, giữ giá trị trong register hoặc loại bỏ lời gọi nếu có thể chứng minh kết quả. Vì vậy hai file assembly có thể khác đáng kể dù cùng mã C.

Để kiểm tra binary đã liên kết:

```bash
objdump -d -Mintel ./abi_demo
readelf -Ws ./abi_demo
```

`objdump` hiển thị lệnh máy; `readelf` hiển thị symbol và metadata ELF. Trên Windows có thể dùng Visual Studio Developer Command Prompt với `dumpbin /DISASM` hoặc debugger tương ứng.

## 16. Quan sát thanh ghi bằng debugger

Với GDB trên Linux:

```bash
gcc -g -O0 abi_demo.c -o abi_demo
gdb ./abi_demo
```

Trong GDB:

```text
break add3
run
info registers rdi rsi rdx rax rsp rbp
disassemble /m add3
```

Khi dừng ở đầu `add3` theo SysV AMD64, có thể quan sát ba đối số trong `RDI`, `RSI`, `RDX`. Sau khi chạy đến lệnh `ret` hoặc đặt breakpoint ở caller sau lời gọi, kiểm tra `RAX` để thấy kết quả. Compiler optimization có thể làm vị trí và thứ tự lệnh thay đổi; dùng `-O0` cho lần quan sát đầu tiên.

## 17. ABI của function call khác ABI của system call

Lời gọi hàm trong cùng tiến trình dùng calling convention của ABI ngôn ngữ/nền tảng. System call chuyển từ user mode sang kernel mode và dùng quy ước riêng của hệ điều hành.

Ví dụ trên Linux x86-64:

- Số hiệu system call đặt trong `RAX`.
- Các đối số thường đi qua `RDI`, `RSI`, `RDX`, `R10`, `R8`, `R9`.
- Lệnh `syscall` ghi đè `RCX` và `R11` theo quy tắc kiến trúc.
- Kết quả hoặc mã lỗi được trả trong `RAX` theo Linux syscall ABI.

Điểm khác đáng chú ý là đối số thứ tư của Linux x86-64 syscall nằm trong `R10`, trong khi function call System V AMD64 thông thường dùng `RCX` cho đối số integer thứ tư. Không được dùng bảng thanh ghi của function call để tự viết syscall trực tiếp.

## 18. Các lỗi ABI thường gặp

**Đọc đối số từ sai thanh ghi.** Assembly viết cho SysV đọc `RDI`, nhưng caller Windows đặt đối số đầu trong `RCX`.

**Không khôi phục callee-saved register.** Hàm assembly thay đổi `RBX` hoặc `R12` rồi return mà không phục hồi, làm hỏng trạng thái caller.

**Giả định caller-saved vẫn giữ nguyên.** Caller giữ dữ liệu trong `R10`, gọi hàm rồi dùng lại `R10` mà không lưu; callee có quyền ghi đè.

**Sai stack alignment.** Prologue push/cấp phát số byte không phù hợp khiến lời gọi tiếp theo vi phạm ABI hoặc làm lệnh SIMD gặp lỗi.

**Quên shadow space trên Windows x64.** Caller tự viết assembly gọi hàm nhưng không dành 32 byte home space.

**Dùng red zone trên Windows hoặc kernel.** Red zone 128 byte là quy tắc user-space của SysV AMD64, không phải quy tắc chung của mọi môi trường.

**Nhầm vị trí đối số FP giữa hai ABI.** SysV phân bổ nhóm integer và FP độc lập; Windows x64 dùng slot theo vị trí tham số.

**Trả struct sai cách.** Callee đặt kết quả vào `RAX` dù ABI yêu cầu hidden return pointer hoặc nhiều thanh ghi.

**Viết lời gọi variadic sai.** Caller bỏ qua default promotions hoặc metadata thanh ghi mà ABI yêu cầu.

**Dùng nhầm function ABI cho system call.** Các thanh ghi đối số và clobber rule có thể khác.

## 19. Quy trình đọc một hàm assembly

Khi phân tích một hàm, hãy lần lượt:

1. Xác định target ISA và ABI từ hệ điều hành, compiler target hoặc binary format.
2. Đọc prototype C/C++ nếu có để biết số lượng và kiểu đối số.
3. Ánh xạ từng đối số vào register/stack theo đúng ABI.
4. Xác định register nào là caller-saved và callee-saved.
5. Đọc prologue: push, sub stack pointer, lưu frame pointer hoặc thanh ghi cần bảo toàn.
6. Theo dõi giá trị qua các lệnh và lời gọi hàm lồng nhau.
7. Xác định vị trí kết quả trả về.
8. Đọc epilogue: khôi phục thanh ghi, stack pointer và lệnh return.
9. Kiểm tra alignment tại mọi lệnh call.
10. Nếu có aggregate, vector hoặc variadic, tra quy tắc phân loại cụ thể.

## Câu hỏi tự kiểm tra

1. ISA và ABI khác nhau ở điểm nào?
2. Caller-saved register có nghĩa là callee bắt buộc phải lưu nó không?
3. Nếu callee thay đổi `RBX` theo SysV AMD64, nó phải làm gì trước khi return?
4. Ba đối số integer đầu của hàm theo SysV AMD64 được truyền trong những thanh ghi nào?
5. Bốn vị trí đối số đầu của Windows x64 dùng cặp thanh ghi integer/FP nào?
6. Shadow space trên Windows x64 dùng để làm gì?
7. Vì sao stack alignment quan trọng trước một lệnh `call`?
8. Vì sao một hàm trả `struct` có thể nhận thêm hidden pointer?
9. Đối số thứ tư của Linux x86-64 syscall khác function call SysV ở đâu?
10. Vì sao không thể lấy quy tắc truyền đối số của Windows x64 áp dụng cho Linux x86-64?

### Gợi ý trả lời

- ISA quy định tập lệnh và trạng thái kiến trúc; ABI quy định hợp đồng nhị phân giữa các thành phần, trong đó có calling convention.
- Caller-saved nghĩa là callee được phép ghi đè; caller tự lưu nếu còn cần giá trị.
- Callee phải lưu giá trị `RBX` cũ và khôi phục trước khi return.
- SysV AMD64 dùng `RDI`, `RSI`, `RDX` cho ba đối số integer/pointer đầu.
- Windows x64 dùng các slot `RCX/XMM0`, `RDX/XMM1`, `R8/XMM2`, `R9/XMM3` theo vị trí.
- Shadow space là 32 byte caller dành để callee có thể spill/home bốn đối số thanh ghi.
- Stack alignment đáp ứng giả định của callee và lệnh truy cập dữ liệu có yêu cầu căn chỉnh.
- Aggregate lớn hoặc phân loại memory có thể được trả qua vùng nhớ caller cấp, địa chỉ truyền ẩn.
- Linux x86-64 syscall dùng `R10` cho đối số thứ tư; function call SysV dùng `RCX`.
- Hai môi trường cùng ISA nhưng ABI khác nhau nên vị trí đối số, register preservation và stack layout khác.

## Ghi nhớ

ABI là hợp đồng nhị phân giúp caller và callee phối hợp về đối số, giá trị trả về, thanh ghi và stack. Caller-saved registers có thể bị callee ghi đè, nên caller phải lưu nếu còn cần; callee-saved registers phải được callee khôi phục nếu đã thay đổi. System V AMD64 và Windows x64 cùng chạy trên x86-64 nhưng khác cách truyền đối số, shadow space, red zone và tập thanh ghi được bảo toàn. AArch64 dùng AAPCS64 với các nhóm thanh ghi riêng. Stack alignment, aggregate return và variadic calls cũng tuân theo quy tắc ABI cụ thể. Khi đọc hoặc viết assembly, hãy xác định đúng ABI trước, rồi kiểm tra từng đối số, thanh ghi clobber, stack frame và đường trả về.
