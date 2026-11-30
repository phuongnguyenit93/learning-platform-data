# Lời gọi hàm, khung ngăn xếp và quy ước gọi hàm

Khi một chương trình gọi hàm, CPU phải biết chuyển đến mã lệnh nào, truyền đối số ở đâu, lưu địa chỉ quay về và nhận kết quả bằng cách nào. Nếu hàm gọi một hàm khác, rồi hàm đó tiếp tục gọi hàm thứ ba, mỗi lần gọi cần có trạng thái thực thi riêng để khi quay về chương trình tiếp tục đúng vị trí.

Hệ thống dùng **ngăn xếp lời gọi (call stack)** và **khung ngăn xếp (stack frame)** để quản lý phần lớn trạng thái này. **Quy ước gọi hàm (calling convention)** quy định cách bên gọi và bên được gọi trao đổi đối số, giá trị trả về, thanh ghi, vùng stack và cách bảo toàn trạng thái. Các quy tắc này là một phần của **Application Binary Interface (ABI)**, giúp mã được biên dịch từ các thành phần khác nhau có thể gọi lẫn nhau.

Bài học này đi từ lệnh gọi và quay về, cấu trúc stack frame, prologue/epilogue đến các quy ước phổ biến trên x86-64 System V, Windows x64 và AArch64. Qua ví dụ hợp ngữ, người học sẽ hiểu vì sao cùng một hàm C có thể được biên dịch thành mã khác nhau trên các nền tảng, cách debugger lần theo lời gọi và những lỗi có thể xảy ra khi vi phạm ABI.

## 1. Vì sao cần quy ước gọi hàm?

Một chương trình thường được chia thành các hàm để tái sử dụng mã, chia trách nhiệm và kiểm soát độ phức tạp. Ví dụ:

~~~c
long add(long a, long b) {
    return a + b;
}

int main(void) {
    long result = add(10, 20);
    return (int)result;
}
~~~

Khi main gọi add, CPU cần thực hiện một chuỗi công việc:

1. Đặt các đối số vào vị trí mà hàm add mong đợi.
2. Lưu địa chỉ của lệnh tiếp theo trong main.
3. Chuyển luồng điều khiển đến phần mã của add.
4. Cho phép add sử dụng thanh ghi và vùng nhớ theo quy tắc đã thống nhất.
5. Đặt giá trị trả về vào vị trí quy định.
6. Khôi phục trạng thái cần thiết và quay về địa chỉ đã lưu.

Nếu compiler của main và compiler của add không thống nhất vị trí đối số hoặc thanh ghi cần bảo toàn, hàm có thể nhận sai dữ liệu hoặc làm hỏng trạng thái của bên gọi.

Calling convention giải quyết vấn đề đó bằng một hợp đồng nhị phân. Nó không chỉ là cú pháp của ngôn ngữ lập trình; nó quyết định cách các thành phần đã biên dịch giao tiếp ở mức máy.

## 2. Lệnh gọi và lệnh quay về

### 2.1. Lời gọi hàm trên x86

Trên x86 và x86-64, lệnh CALL thường thực hiện hai việc:

- Đẩy địa chỉ lệnh tiếp theo (return address) lên stack.
- Chuyển instruction pointer đến địa chỉ của hàm được gọi.

Lệnh RET lấy địa chỉ quay về từ stack rồi chuyển điều khiển đến địa chỉ đó.

Mô hình:

    Caller                         Callee
      |                               |
      | chuẩn bị đối số               |
      | CALL function                 |
      |------------------------------>|
      |         CPU lưu return address|
      |                               | thực hiện hàm
      |                               |
      |<------------------------------|
      | RET: lấy return address       |
      | tiếp tục lệnh sau CALL        |

CALL không tự hiểu ý nghĩa của đối số hay kiểu dữ liệu. Nó chỉ điều khiển luồng thực thi và lưu địa chỉ quay về. Việc truyền đối số và trả kết quả do calling convention quy định.

### 2.2. Lệnh gọi trên AArch64

Trên AArch64, lệnh BL (Branch with Link) chuyển đến hàm và lưu địa chỉ quay về trong thanh ghi link register x30 (LR). Lệnh RET thường dùng LR để quay về.

Vì địa chỉ quay về nằm trong thanh ghi thay vì tự động được đẩy lên stack như CALL trên x86, một hàm AArch64 gọi tiếp hàm khác thường phải lưu LR nếu còn cần quay về caller ban đầu. Thông thường LR được lưu trong stack frame của hàm không phải leaf.

Đây là khác biệt quan trọng giữa kiến trúc tập lệnh. Khái niệm lời gọi hàm giống nhau, nhưng cơ chế phần cứng và quy ước ABI có thể khác nhau.

## 3. Call stack và thứ tự lời gọi hàm

**Call stack** là vùng stack được dùng để quản lý các lần gọi hàm đang hoạt động. Khi hàm A gọi B, rồi B gọi C, trạng thái các lần gọi được xếp theo thứ tự lồng nhau:

    main()
      |
      +--> A()
             |
             +--> B()
                    |
                    +--> C()

Khi C kết thúc, chương trình quay về B. Khi B kết thúc, chương trình quay về A. Cuối cùng A quay về main. Thứ tự này tuân theo nguyên tắc vào sau, ra trước (LIFO).

Mỗi lần gọi hàm có thể tạo một **activation record** (bản ghi kích hoạt), thường được biểu diễn bằng stack frame. Frame chứa hoặc tham chiếu đến thông tin cần để lần gọi đó tiếp tục và kết thúc đúng cách.

Một stack frame có thể chứa:

- Địa chỉ quay về hoặc thông tin liên kết để tìm địa chỉ quay về.
- Thanh ghi callee-saved mà hàm cần sử dụng và phải khôi phục.
- Biến cục bộ cần đặt trên stack.
- Vùng tạm (spill slots) khi compiler cần lưu giá trị thanh ghi.
- Đối số được truyền qua stack nếu ABI yêu cầu.
- Vùng căn chỉnh hoặc vùng phục vụ lời gọi hàm khác.

Không phải hàm nào cũng cần cấp một frame có đầy đủ các thành phần trên. Hàm đơn giản có thể không dùng stack frame rõ ràng; compiler có thể giữ biến trong thanh ghi hoặc tối ưu bỏ frame pointer.

### 3.1. Stack thường phát triển theo hướng nào?

Trên nhiều kiến trúc phổ biến như x86-64 và AArch64, stack của một luồng thường phát triển về phía địa chỉ thấp hơn: thao tác cấp thêm vùng stack làm stack pointer giảm. Tuy nhiên, đây không phải quy luật bắt buộc cho mọi kiến trúc.

Stack là vùng bộ nhớ ảo được hệ điều hành cấp cho từng luồng. Mỗi luồng thường có stack riêng, trong khi heap và dữ liệu toàn cục thuộc không gian địa chỉ tiến trình và được các luồng cùng tiến trình chia sẻ.

## 4. Stack frame nhìn từ x86-64

Một khung stack đơn giản có thể được hình dung như sau:

    Địa chỉ cao hơn
    +-------------------------------+
    | Đối số truyền qua stack       |  nếu có
    +-------------------------------+
    | Return address                |  do CALL đặt lên stack
    +-------------------------------+
    | Saved frame pointer (RBP)     |  nếu dùng frame pointer
    +-------------------------------+
    | Thanh ghi cần lưu             |
    +-------------------------------+
    | Biến cục bộ / spill slots     |
    +-------------------------------+
    | Vùng căn chỉnh / vùng tạm     |
    +-------------------------------+
    | RSP hiện tại                  |
    +-------------------------------+
    Địa chỉ thấp hơn

Đây là sơ đồ khái niệm, không phải bố trí bắt buộc. Vị trí đối số, thanh ghi lưu, biến cục bộ và vùng đệm thay đổi theo ABI, compiler, mức tối ưu hóa và hàm cụ thể.

### 4.1. RSP và RBP

Trên x86-64:

- RSP (Stack Pointer) trỏ đến đỉnh stack hiện tại.
- RBP (Base/Frame Pointer) có thể được dùng làm mốc ổn định để truy cập các vị trí trong frame.

Khi dùng frame pointer, compiler thường thiết lập RBP ở đầu hàm. Các biến cục bộ và thông tin lưu có thể được truy cập bằng độ lệch âm so với RBP; đối số trên stack và return address có thể nằm ở độ lệch dương.

Tuy nhiên, RBP là thanh ghi đa dụng trong x86-64. Compiler tối ưu có thể bỏ frame pointer và dùng RBP cho mục đích khác. Debugger khi đó dựa vào thông tin unwind/debug do compiler sinh ra để lần theo stack.

## 5. Function prologue và epilogue

**Function prologue** là phần đầu hàm thiết lập trạng thái cần thiết. **Function epilogue** là phần cuối khôi phục trạng thái và chuẩn bị quay về caller.

Một prologue/epilogue điển hình trên x86-64 có thể:

~~~asm
function:
    push rbp
    mov  rbp, rsp
    sub  rsp, 32       ; dành vùng cho biến cục bộ, ví dụ minh họa

    ; thân hàm

    mov  rsp, rbp
    pop  rbp
    ret
~~~

Giải thích:

1. PUSH RBP lưu frame pointer cũ của caller.
2. MOV RBP, RSP thiết lập frame pointer cho hàm hiện tại.
3. SUB RSP, 32 dành thêm 32 byte trên stack.
4. Thân hàm thực hiện công việc.
5. MOV RSP, RBP bỏ vùng stack cục bộ.
6. POP RBP khôi phục frame pointer cũ.
7. RET lấy return address và quay về caller.

Trong mã thật, compiler có thể dùng LEAVE thay cho hai lệnh khôi phục RSP/RBP; có thể lưu thêm thanh ghi callee-saved hoặc không tạo frame pointer. Nếu hàm không cần biến cục bộ hay thanh ghi phải lưu, prologue có thể rất ngắn hoặc bị loại bỏ.

### 5.1. Ví dụ hàm x86-64 System V

Với quy ước System V AMD64, ba đối số nguyên hoặc con trỏ đầu tiên được truyền lần lượt qua RDI, RSI, RDX. Giá trị nguyên trả về thường nằm trong RAX.

Mã C:

~~~c
long add3(long a, long b, long c) {
    return a + b + c;
}
~~~

Hợp ngữ minh họa:

~~~asm
add3:
    push rbp
    mov  rbp, rsp

    lea  rax, [rdi + rsi]
    add  rax, rdx

    pop  rbp
    ret
~~~

Khi caller gọi hàm:

~~~asm
    mov  edi, 10       ; a
    mov  esi, 20       ; b
    mov  edx, 30       ; c
    call add3
    ; RAX chứa 60
~~~

Ví dụ lược bỏ phần thiết lập stack alignment và các chi tiết xung quanh một hàm caller hoàn chỉnh để tập trung vào đối số và giá trị trả về. Trong chương trình thật, caller phải tuân thủ đầy đủ ABI, bao gồm căn chỉnh stack và bảo toàn thanh ghi.

## 6. Calling convention và ABI

**Calling convention** quy định cách gọi hàm ở mức máy. **ABI** rộng hơn, bao gồm calling convention cùng các quy tắc tương thích nhị phân khác như:

- Quy tắc đặt và truyền đối số.
- Quy tắc trả giá trị.
- Thanh ghi caller-saved và callee-saved.
- Căn chỉnh stack.
- Cách biểu diễn kiểu dữ liệu và cấu trúc dữ liệu.
- Quy tắc đặt tên symbol, liên kết thư viện và xử lý ngoại lệ/unwind.

ABI là hợp đồng giữa compiler, assembler, linker, runtime và mã thư viện. Hai thành phần có thể được biên dịch riêng nhưng vẫn gọi được nhau nếu dùng ABI tương thích.

### 6.1. Caller-saved và callee-saved

Các thanh ghi thường được chia thành hai nhóm:

- **Caller-saved (volatile):** caller phải tự lưu giá trị nếu còn cần sau lời gọi. Callee có thể ghi đè các thanh ghi này.
- **Callee-saved (nonvolatile):** nếu callee sử dụng và làm thay đổi thanh ghi, callee phải khôi phục giá trị ban đầu trước khi trả về.

Ví dụ, caller có một giá trị quan trọng trong thanh ghi volatile trước khi gọi hàm. Nếu muốn dùng giá trị đó sau lời gọi, caller phải lưu nó vào stack hoặc một nơi an toàn theo ABI.

Ngược lại, callee chỉ cần lưu các thanh ghi nonvolatile mà nó thực sự sử dụng. Quy tắc này giúp tránh việc mọi hàm phải lưu toàn bộ thanh ghi CPU ở mỗi lần gọi.

### 6.2. Vì sao phải có quy tắc?

Giả sử caller giữ biến x trong một thanh ghi. Nếu callee tự ý ghi đè thanh ghi đó mà không tuân thủ quy tắc, caller có thể dùng nhầm giá trị sau khi quay về.

Calling convention cho phép compiler quyết định:

- Giá trị nào cần giữ qua lời gọi.
- Giá trị nào có thể đặt trong thanh ghi volatile.
- Thanh ghi nào callee phải bảo toàn.
- Khi nào cần spill giá trị xuống stack.

Không có quy tắc chung áp dụng cho mọi kiến trúc. Cần xác định ABI cụ thể của chương trình đang phân tích.

## 7. System V AMD64 ABI trên Linux và nhiều hệ Unix

Trên hệ thống x86-64 dùng System V ABI, các quy tắc cơ bản với đối số scalar thường gặp:

### 7.1. Đối số nguyên và con trỏ

Sáu đối số integer/pointer đầu tiên được truyền qua:

| Thứ tự | Thanh ghi |
|---:|---|
| 1 | RDI |
| 2 | RSI |
| 3 | RDX |
| 4 | RCX |
| 5 | R8 |
| 6 | R9 |

Các đối số tiếp theo được truyền qua stack theo quy tắc ABI. Với kiểu số thực dấu phẩy động, các thanh ghi XMM được sử dụng theo quy tắc phân loại đối số; không thể chỉ đếm vị trí rồi mặc định mọi kiểu dùng chung một dãy thanh ghi.

### 7.2. Giá trị trả về

- Giá trị nguyên hoặc con trỏ đơn giản thường trả về trong RAX.
- Giá trị số thực dấu phẩy động thường trả về trong XMM0.
- Một số kiểu cấu trúc có thể được trả về trong một hoặc nhiều thanh ghi.
- Một số kiểu dữ liệu lớn hoặc có phân loại đặc biệt được trả qua vùng nhớ do caller cấp và truyền địa chỉ ẩn cho callee.

Quy tắc trả struct phụ thuộc kích thước và phân loại kiểu theo ABI; không nên giả định mọi struct đều được trả trong RAX.

### 7.3. Thanh ghi callee-saved và caller-saved

Với các thanh ghi integer phổ biến:

| Nhóm | Thanh ghi |
|---|---|
| Callee-saved | RBX, RBP, R12, R13, R14, R15 |
| Caller-saved | RAX, RCX, RDX, RSI, RDI, R8, R9, R10, R11 |

RSP phải được khôi phục đúng để caller tiếp tục sử dụng stack. Các thanh ghi vector và quy tắc bổ sung có phần riêng trong ABI; bảng trên chỉ tóm tắt nhóm thanh ghi integer tổng quát.

### 7.4. Căn chỉnh stack

System V AMD64 yêu cầu stack được căn chỉnh theo ranh giới 16 byte tại điểm gọi hàm theo quy tắc cơ bản. Vì lệnh CALL đẩy return address 8 byte lên stack, khi callee vừa bắt đầu, giá trị RSP thường lệch 8 byte so với ranh giới 16 byte.

Prologue cần tính đến trạng thái này khi cấp vùng local hoặc gọi tiếp hàm khác. Một số trường hợp truyền vector qua stack có yêu cầu căn chỉnh lớn hơn; compiler xử lý theo ABI và loại đối số.

### 7.5. Red zone

System V AMD64 định nghĩa vùng **red zone** 128 byte ngay bên dưới RSP. Mã user-space có thể dùng vùng này cho dữ liệu tạm mà không cần giảm RSP, theo hợp đồng ABI.

Red zone không phải vùng dùng chung giữa các luồng và không phải nơi lưu dữ liệu cần tồn tại qua mọi loại lời gọi. Kernel code không dùng red zone theo quy tắc thông thường; các môi trường khác có thể không hỗ trợ vùng này. Không được giả định red zone tồn tại trên Windows x64.

## 8. Windows x64 calling convention

Windows x64 dùng quy ước gọi hàm riêng. Với các đối số thông thường, bốn vị trí đối số đầu tiên dùng thanh ghi theo vị trí:

| Vị trí đối số | Nguyên / con trỏ | Số thực |
|---:|---|---|
| 1 | RCX | XMM0 |
| 2 | RDX | XMM1 |
| 3 | R8 | XMM2 |
| 4 | R9 | XMM3 |

Các đối số tiếp theo được truyền qua stack. Quy tắc thực tế còn phụ thuộc kiểu dữ liệu và trường hợp variadic.

### 8.1. Shadow space / home space

Caller phải dành 32 byte **shadow space** (còn gọi là home space) trên stack cho callee, ngay cả khi bốn đối số đầu tiên được truyền qua thanh ghi. Callee có thể dùng vùng này để lưu các đối số thanh ghi khi cần.

Vùng shadow space thuộc giao thức gọi hàm; nó không đồng nghĩa với biến cục bộ của callee. Caller cũng phải duy trì căn chỉnh stack theo ABI.

### 8.2. Thanh ghi được bảo toàn

Các thanh ghi integer nonvolatile phổ biến gồm RBX, RBP, RDI, RSI và R12–R15; RSP phải được khôi phục. Nhóm volatile thường gồm RAX, RCX, RDX và R8–R11.

Với thanh ghi vector, Windows x64 phân biệt XMM0–XMM5 là volatile và XMM6–XMM15 là nonvolatile theo quy tắc ABI. Vì vậy, khi viết hợp ngữ hoặc mã native gọi qua biên thư viện, cần tuân thủ cả quy tắc integer lẫn vector.

### 8.3. Không thể trộn tùy ý hai ABI x86-64

Một hàm được biên dịch theo System V thường mong đợi đối số đầu trong RDI; một hàm theo Windows x64 thường mong đợi đối số đầu trong RCX. Nếu caller dùng quy tắc này nhưng callee dùng quy tắc kia, hàm có thể nhận sai đối số, phá hỏng thanh ghi hoặc làm lệch stack.

Compiler có thể hỗ trợ thuộc tính hoặc thunk chuyển đổi calling convention, nhưng mã phải khai báo và liên kết rõ ràng. Không nên gọi trực tiếp hai hàm khác ABI như thể chúng dùng cùng hợp đồng.

## 9. Calling convention trên AArch64

AArch64 (ARM 64-bit) thường dùng AAPCS64, một phần của Arm Architecture Procedure Call Standard.

Các quy tắc cơ bản:

- Đối số integer/pointer đầu tiên thường đi qua x0 đến x7.
- Đối số dấu phẩy động và vector được truyền qua các thanh ghi SIMD/floating-point v0 đến v7 theo phân loại kiểu.
- Giá trị integer trả về thường nằm trong x0; một số giá trị có thể dùng thêm x1.
- x19 đến x28 là các thanh ghi callee-saved phổ biến.
- x29 thường được dùng làm frame pointer (FP) khi cần.
- x30 là link register (LR), giữ địa chỉ quay về do lệnh BL ghi.
- Stack pointer phải đáp ứng yêu cầu căn chỉnh 16 byte tại các điểm quy định của ABI.

### 9.1. Vì sao hàm không phải leaf phải lưu LR?

Một **leaf function** là hàm không gọi hàm khác. Khi được gọi bằng BL, LR chứa địa chỉ quay về caller và hàm có thể dùng RET để trở về.

Nếu hàm gọi một hàm khác bằng BL, lệnh BL mới ghi đè LR. Nếu hàm vẫn cần quay về caller ban đầu, nó phải lưu LR trước khi thực hiện lời gọi lồng nhau, thường bằng cách đẩy vào stack frame.

Sơ đồ:

    Caller --BL--> Function A
                     |
                     | lưu LR
                     |
                     +--BL--> Function B
                     |
                     | khôi phục LR
                     |
    Caller <--RET----+

Đây là ví dụ điển hình cho thấy stack frame không chỉ chứa biến cục bộ; nó còn bảo vệ trạng thái điều khiển cần thiết qua các lời gọi lồng nhau.

## 10. Đối số, biến cục bộ và vùng nhớ

Một hàm có thể nhận đối số qua thanh ghi hoặc stack. Biến cục bộ có thể được đặt trên stack, giữ trong thanh ghi hoặc bị compiler tối ưu bỏ nếu không cần lưu trữ vật lý.

Không nên hiểu rằng mọi biến cục bộ trong mã C đều chắc chắn nằm trên stack. Ví dụ:

~~~c
int square(int x) {
    int y = x * x;
    return y;
}
~~~

Compiler có thể giữ x và y trong thanh ghi, rồi trả kết quả mà không cần cấp stack frame riêng. Khi bật tối ưu hóa, hàm thậm chí có thể được inline vào caller và không còn lời gọi hàm thực tế.

### 10.1. Register spilling

CPU có số lượng thanh ghi hữu hạn. Nếu compiler cần giữ nhiều giá trị sống hơn số thanh ghi khả dụng, nó có thể **spill** một số giá trị ra stack hoặc vùng nhớ khác. Khi cần dùng lại, giá trị được nạp trở lại thanh ghi.

Spill slot thường nằm trong stack frame nhưng không nhất thiết tương ứng với biến cục bộ do lập trình viên khai báo. Debugger có thể hiển thị vị trí biến thay đổi giữa thanh ghi và stack theo từng thời điểm.

### 10.2. Stack và heap

| Đặc điểm | Stack | Heap |
|---|---|---|
| Quản lý | Theo vòng đời lời gọi/luồng, thường do compiler và runtime điều phối | Cấp phát/thu hồi động qua allocator hoặc runtime |
| Dữ liệu điển hình | Return address, trạng thái gọi hàm, local/spill | Đối tượng và vùng dữ liệu có vòng đời linh hoạt |
| Phạm vi | Thường riêng cho từng luồng | Thường thuộc tiến trình và có thể được các luồng chia sẻ |
| Giới hạn | Dung lượng stack mỗi luồng có giới hạn | Bị giới hạn bởi bộ nhớ ảo, RAM, chính sách và allocator |
| Lỗi thường gặp | Stack overflow, ghi tràn stack | Memory leak, use-after-free, heap corruption |

Stack không phải nơi duy nhất chứa dữ liệu tự động và heap không tự động an toàn khi nhiều luồng cùng truy cập. Cả hai đều cần được quản lý đúng.

## 11. Hàm lồng nhau và đệ quy

Khi hàm gọi hàm khác, mỗi lần gọi có trạng thái riêng. Đệ quy là trường hợp một hàm gọi lại chính nó, trực tiếp hoặc gián tiếp.

Ví dụ:

~~~c
unsigned long factorial(unsigned int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}
~~~

Với factorial(3), các lần gọi lồng nhau là:

    factorial(3)
      -> factorial(2)
           -> factorial(1)
           <- trả 1
      <- trả 2
    <- trả 6

Mỗi lần gọi cần giữ giá trị n và địa chỉ quay về riêng. Các frame được tháo theo thứ tự ngược với lúc tạo.

### 11.1. Stack overflow

Nếu đệ quy không có điều kiện dừng hoặc độ sâu quá lớn, stack có thể vượt giới hạn. Hệ điều hành hoặc runtime có thể phát hiện truy cập vào vùng guard page và kết thúc tiến trình hoặc báo lỗi phù hợp.

Đệ quy không phải lúc nào cũng gây vấn đề; điều quan trọng là độ sâu tối đa, kích thước frame và khả năng tối ưu của compiler/runtime.

## 12. Leaf function, tail call và tối ưu hóa

### Leaf function

Leaf function là hàm không gọi hàm khác. Nó có thể không cần lưu return address bổ sung hoặc cấp frame lớn. Trên AArch64, hàm leaf thường có thể giữ LR trong x30 đến khi RET. Trên x86-64, lệnh CALL đã đặt return address trên stack trước khi vào hàm.

### Tail call

Một **tail call** xảy ra khi hàm kết thúc bằng cách gọi hàm khác và trả trực tiếp kết quả của hàm đó, không cần thực hiện thêm công việc sau khi hàm được gọi.

Compiler có thể tối ưu tail call thành JUMP thay vì tạo một frame mới. Khi đó, stack frame của caller có thể được tái sử dụng và số frame không tăng theo chuỗi tail call.

### Inlining

Compiler có thể thay lời gọi hàm bằng phần thân hàm tại vị trí gọi. Inlining giảm chi phí CALL/RET và mở thêm cơ hội tối ưu, nhưng có thể làm mã máy lớn hơn.

Vì vậy, khi debug mã đã tối ưu, call stack quan sát được có thể khác cấu trúc hàm trong mã nguồn. Một số hàm có thể bị inline, loại bỏ hoặc biến đổi thành dạng khác.

## 13. Hàm variadic và kiểu dữ liệu phức tạp

Hàm **variadic** nhận số lượng đối số thay đổi, ví dụ printf:

~~~c
printf("%d %s %.2f\n", count, name, ratio);
~~~

Compiler và ABI phải có quy tắc để callee xác định cách lấy từng đối số. Trong C, va_start, va_arg và va_end cung cấp giao diện truy cập danh sách đối số biến đổi; cách dữ liệu được truyền qua thanh ghi và stack phụ thuộc ABI.

Một số ABI có quy tắc đặc biệt cho hàm variadic, nhất là khi có đối số floating-point. Vì vậy, không thể tự viết một callee variadic bằng hợp ngữ mà chỉ giả định tất cả đối số nằm liên tiếp trên stack.

### 13.1. Trả về struct

Giá trị trả về có thể là scalar, vector hoặc struct. ABI quyết định giá trị nào trả qua thanh ghi và giá trị nào cần vùng nhớ do caller cấp.

Nếu struct được trả qua vùng nhớ ẩn, caller có thể truyền thêm một con trỏ đến vùng kết quả. Callee ghi kết quả vào vùng đó rồi trả về theo quy tắc ABI. Đối số ẩn này có thể làm thay đổi vị trí của các đối số nhìn thấy trong mã nguồn.

Đây là lý do khi đọc hợp ngữ do compiler sinh ra, số thanh ghi đối số có thể không khớp trực quan với số tham số được viết trong khai báo C/C++.

## 14. Debugger, stack trace và unwind

Debugger cần lần theo chuỗi lời gọi để hiển thị stack trace. Nó có thể sử dụng:

- Frame pointer nếu compiler giữ lại.
- Metadata debug như DWARF trên nhiều nền tảng Unix.
- Unwind information theo định dạng nền tảng, chẳng hạn Windows x64 unwind metadata.
- Thông tin về thanh ghi, stack pointer và quy tắc khôi phục trạng thái.

Không có frame pointer không đồng nghĩa không thể tạo stack trace. Compiler có thể sinh metadata để debugger hoặc runtime tái dựng cách khôi phục frame.

Unwinding còn được dùng khi xử lý exception, stack trace, profiler và một số cơ chế runtime. Nếu hợp ngữ tự viết không tuân thủ ABI hoặc thiếu metadata cần thiết, debugger và cơ chế exception có thể không lần theo stack chính xác.

### 14.1. Đọc stack trace

Một stack trace thường liệt kê frame hiện tại trước, sau đó là các caller:

    crash_here()
    parse_request()
    handle_connection()
    worker_loop()
    main()

Danh sách này mô tả đường đi của các lời gọi đang hoạt động tại thời điểm thu thập. Tối ưu hóa như inlining, tail-call elimination và frame omission có thể khiến stack trace không giống hoàn toàn cấu trúc mã nguồn.

## 15. Bảo vệ stack và lỗi thường gặp

Stack frame chứa địa chỉ quay về và trạng thái điều khiển, nên lỗi ghi bộ nhớ có thể gây hậu quả nghiêm trọng.

### 15.1. Stack buffer overflow

Nếu hàm ghi quá giới hạn của một buffer cục bộ trên stack, dữ liệu kế bên có thể bị ghi đè. Tùy bố trí frame và cơ chế bảo vệ, lỗi có thể làm hỏng biến khác, thanh ghi được lưu hoặc địa chỉ điều khiển.

### 15.2. Stack canary

Compiler có thể chèn một giá trị kiểm tra (stack canary) vào frame. Trước khi hàm trả về, mã kiểm tra xem giá trị này có bị thay đổi hay không. Nếu bị ghi đè, runtime có thể dừng chương trình thay vì tiếp tục với trạng thái stack có thể đã bị phá hoại.

Canary giúp phát hiện một số dạng ghi tràn stack; nó không ngăn mọi lỗi bộ nhớ và không thay thế kiểm tra kích thước buffer.

### 15.3. NX, ASLR và shadow stack

- **NX/DEP:** đánh dấu vùng dữ liệu không được thực thi như mã lệnh.
- **ASLR:** ngẫu nhiên hóa vị trí một số vùng bộ nhớ để làm khó việc dự đoán địa chỉ.
- **Shadow stack:** lưu bản sao bảo vệ của địa chỉ quay về trong vùng được kiểm soát riêng; phần cứng hoặc hệ điều hành có thể kiểm tra tính nhất quán khi quay về.

Các cơ chế này bổ sung cho nhau và phụ thuộc kiến trúc, hệ điều hành, compiler cùng cấu hình triển khai. Không cơ chế nào bảo đảm chương trình không có lỗi bộ nhớ.

### 15.4. Vi phạm ABI

Các lỗi hợp ngữ hoặc mã native thường gặp:

- Đặt đối số sai thanh ghi.
- Không bảo toàn thanh ghi callee-saved.
- Làm thay đổi RSP/SP nhưng không khôi phục trước khi return.
- Căn chỉnh stack sai trước khi gọi hàm khác.
- Dùng nhầm System V ABI và Windows x64 ABI.
- Không lưu LR trên AArch64 trước một lời gọi lồng nhau khi cần quay về caller ban đầu.
- Trả kết quả ở sai thanh ghi hoặc sai cách với struct/variadic.

Những lỗi này có thể gây crash, dữ liệu sai hoặc chỉ xuất hiện trong một số cấu hình tối ưu hóa.

## 16. Phân biệt lời gọi hàm và system call

Lời gọi hàm thông thường chuyển điều khiển giữa các đoạn mã trong cùng ngữ cảnh đặc quyền của chương trình. Nó tuân theo calling convention của ABI.

**System call** là yêu cầu dịch vụ từ kernel, chẳng hạn đọc tệp hoặc tạo tiến trình. Nó sử dụng cơ chế chuyển đặc quyền do kiến trúc cung cấp và có quy ước truyền tham số riêng.

Ví dụ trên Linux x86-64, lệnh SYSCALL dùng quy ước system call riêng; số hiệu system call thường đặt trong RAX và các đối số dùng nhóm thanh ghi theo quy tắc kernel. Quy tắc này không giống hoàn toàn System V function calling convention. Không nên nhầm CALL một hàm thư viện với SYSCALL vào kernel.

Một hàm thư viện như read() có thể là wrapper: nó chuẩn bị tham số rồi thực hiện system call phù hợp. Mã ứng dụng gọi hàm thư viện theo ABI; wrapper giao tiếp với kernel theo system call ABI.

## 17. Bảng so sánh các quy ước phổ biến

| Đặc điểm | System V AMD64 | Windows x64 | AArch64 AAPCS64 |
|---|---|---|---|
| Đối số integer đầu tiên | RDI | RCX | x0 |
| Nhóm đối số integer tiếp theo | RSI, RDX, RCX, R8, R9 | RDX, R8, R9 | x1–x7 |
| Đối số floating-point | XMM0–XMM7 theo phân loại ABI | XMM0–XMM3 theo vị trí | v0–v7 |
| Giá trị integer trả về | RAX | RAX | x0 |
| Return address | CALL đẩy lên stack | CALL đẩy lên stack | BL ghi vào LR (x30) |
| Stack alignment cơ bản | 16 byte tại điểm gọi | 16 byte tại điểm gọi | SP căn chỉnh 16 byte theo ABI |
| Vùng gọi đặc biệt | Red zone 128 byte trong user-space ABI | Shadow space 32 byte do caller cấp | LR cần lưu nếu lời gọi lồng nhau ghi đè |

Bảng là tóm tắt cho các trường hợp phổ biến. Kiểu dữ liệu phức tạp, vector, variadic, đối số vượt số thanh ghi và giá trị trả về lớn có quy tắc chi tiết hơn. Khi viết mã tương thích nhị phân, cần tham khảo đúng phiên bản ABI của nền tảng.

## 18. Quy trình phân tích một lời gọi hàm trong hợp ngữ

Khi đọc một đoạn assembly có lời gọi hàm, có thể lần theo các bước:

1. Xác định kiến trúc và ABI: x86-64 System V, Windows x64 hay AArch64.
2. Tìm lệnh gọi như CALL hoặc BL.
3. Xác định các thanh ghi đối số và vùng stack được chuẩn bị trước lời gọi.
4. Xem stack alignment tại điểm gọi.
5. Đi vào hàm và tìm prologue: lưu thanh ghi, thiết lập frame pointer, cấp local stack.
6. Theo dõi các thanh ghi volatile/nonvolatile được dùng và khôi phục.
7. Xác định nơi đặt kết quả trả về.
8. Tìm epilogue và lệnh quay về như RET.
9. Nếu hàm gọi tiếp hàm khác, kiểm tra địa chỉ quay về và thanh ghi cần bảo toàn.

Ví dụ, với hàm System V AMD64 nhận ba số nguyên:

- Trước CALL, caller đặt đối số trong RDI, RSI, RDX.
- CALL đẩy địa chỉ quay về lên stack.
- Callee đọc các đối số từ thanh ghi.
- Callee đặt kết quả vào RAX.
- RET quay về caller.
- Caller đọc RAX và tiếp tục.

Quy trình này giúp phân biệt phần nào do lệnh CPU thực hiện, phần nào do compiler tạo và phần nào được quy định bởi ABI.

## 19. Những nhầm lẫn thường gặp

- **Stack frame không có một bố cục cố định cho mọi hàm.** Compiler có thể bỏ frame pointer, giữ biến trong thanh ghi hoặc tối ưu bỏ biến.
- **Không phải mọi đối số đều được truyền qua stack.** Nhiều ABI truyền các đối số đầu qua thanh ghi.
- **CALL trên x86 không tự truyền đối số.** Nó lưu return address và chuyển điều khiển; calling convention quyết định vị trí đối số.
- **RET cần stack hoặc thanh ghi quay về hợp lệ.** Làm hỏng địa chỉ quay về có thể khiến luồng thực thi nhảy sai.
- **Caller-saved không có nghĩa callee phải lưu.** Caller tự bảo vệ giá trị cần giữ qua lời gọi.
- **Callee-saved chỉ cần được lưu nếu callee sử dụng và thay đổi.** Không cần lưu mọi thanh ghi trong mọi hàm.
- **RBP không phải lúc nào cũng là frame pointer.** Compiler có thể dùng nó như thanh ghi đa dụng.
- **Stack và heap có vai trò khác nhau.** Biến cục bộ có thể nằm trong thanh ghi; dữ liệu heap có vòng đời động.
- **System V AMD64 và Windows x64 không dùng cùng quy ước đối số.** Mã hợp ngữ phải biết ABI đích.
- **Trên AArch64, BL lưu địa chỉ quay về vào LR.** Hàm không phải leaf thường cần bảo toàn LR trước lời gọi tiếp theo.
- **Nhiều hàm trong mã nguồn không nhất thiết tạo nhiều lời gọi máy.** Inlining và tail-call optimization có thể thay đổi call stack.
- **Có stack trace không đồng nghĩa mọi frame đều tương ứng một hàm nguồn riêng.** Tối ưu hóa có thể gộp, bỏ hoặc biến đổi frame.

## 20. Tự kiểm tra

1. Lệnh CALL trên x86 thực hiện những việc gì và lệnh RET làm gì?
2. Trên AArch64, BL và LR khác cơ chế CALL/stack return address của x86 như thế nào?
3. Call stack và stack frame có quan hệ gì?
4. Một stack frame có thể chứa những thông tin nào?
5. RSP và RBP có vai trò gì? Vì sao RBP có thể không được dùng làm frame pointer?
6. Function prologue và epilogue thực hiện những công việc nào?
7. Calling convention khác ABI ở phạm vi nào?
8. Caller-saved và callee-saved khác nhau ra sao?
9. Sáu đối số integer đầu tiên theo System V AMD64 được truyền qua thanh ghi nào?
10. Windows x64 shadow space dùng để làm gì?
11. Vì sao hàm AArch64 gọi hàm khác thường phải lưu LR?
12. Vì sao không phải mọi biến cục bộ đều nằm trên stack?
13. Đệ quy tạo nhiều stack frame như thế nào và có thể gây stack overflow vì sao?
14. Tail call và inlining có thể làm thay đổi call stack ra sao?
15. Vì sao system call không phải lời gọi hàm thông thường?

Khi trả lời được các câu hỏi này, người học có thể lần theo một lời gọi hàm từ caller đến callee và quay về, đọc được stack frame cơ bản, giải thích cách truyền đối số và giá trị trả về, phân biệt các quy ước gọi hàm phổ biến và nhận diện những lỗi ABI thường gặp trong mã máy.
