# Thanh ghi, bộ đếm chương trình, con trỏ ngăn xếp và trạng thái máy

## 1. CPU cần lưu trạng thái nào khi thực thi chương trình?

CPU thực thi lệnh bằng cách đọc dữ liệu, tính toán và ghi kết quả. Để tiếp tục đúng tại vị trí đang chạy, CPU phải giữ một lượng trạng thái rất nhỏ nhưng quan trọng: các toán hạng đang xử lý, địa chỉ lệnh tiếp theo, vị trí ngăn xếp và thông tin kết quả của những phép toán trước đó.

Các thông tin này được lưu trong **thanh ghi (register)** và các cấu trúc trạng thái bên trong CPU. Thanh ghi là vùng lưu trữ rất nhanh, có độ rộng xác định và thường được truy cập trực tiếp bởi lệnh máy. So với RAM, số lượng thanh ghi kiến trúc nhỏ hơn nhiều nhưng thời gian truy cập thường thấp hơn.

Bốn nhóm trạng thái cần nắm:

- **Thanh ghi đa dụng (general-purpose registers, GPR):** giữ toán hạng, địa chỉ và kết quả trung gian.
- **Bộ đếm chương trình (program counter, PC):** xác định địa chỉ lệnh mà CPU sẽ lấy hoặc đang xử lý theo quy ước của kiến trúc.
- **Con trỏ ngăn xếp (stack pointer, SP):** theo dõi vùng đỉnh ngăn xếp của luồng thực thi.
- **Thanh ghi trạng thái máy (status register / flags register):** lưu các cờ điều kiện và một số trạng thái điều khiển của CPU.

Các thanh ghi này phối hợp trong chu trình lấy lệnh, giải mã, thực thi, gọi hàm, xử lý ngắt và chuyển ngữ cảnh. Trong môn **Computer Science System Foundations**, chúng là cầu nối giữa biểu diễn dữ liệu, tập lệnh, CPU, lời gọi hàm, tiến trình và hệ điều hành.

## 2. Thanh ghi là gì?

Thanh ghi là vị trí lưu trữ nằm trong CPU hoặc gắn trực tiếp với datapath của CPU. Mỗi thanh ghi có độ rộng, vai trò và quy tắc truy cập do kiến trúc tập lệnh (Instruction Set Architecture, ISA) quy định.

Ví dụ, CPU 64 bit thường có các thanh ghi đa dụng rộng 64 bit. Điều đó không có nghĩa mọi phép toán đều phải xử lý 64 bit; ISA có thể hỗ trợ phép toán 8, 16, 32 và 64 bit.

Thanh ghi giúp CPU giữ dữ liệu ngay gần các đơn vị thực thi:

- ALU có thể nhận toán hạng từ thanh ghi.
- Kết quả phép toán có thể được ghi trở lại thanh ghi.
- Lệnh load đưa dữ liệu từ bộ nhớ vào thanh ghi.
- Lệnh store ghi dữ liệu từ thanh ghi ra bộ nhớ.
- Các lệnh điều khiển có thể dùng giá trị thanh ghi làm địa chỉ hoặc điều kiện.

~~~mermaid
flowchart LR
    MEM["Bộ nhớ"] -->|"Load"| RF["Register file"]
    RF --> ALU["ALU / đơn vị thực thi"]
    ALU -->|"Kết quả"| RF
    RF -->|"Store"| MEM
    PC["Program Counter"] --> FETCH["Bộ phận lấy lệnh"]
    FETCH --> DEC["Giải mã lệnh"]
    DEC --> ALU
~~~

Sơ đồ là mô hình khái niệm. CPU hiện đại có pipeline, nhiều đơn vị thực thi, register renaming và nhiều tầng cache; luồng dữ liệu nội bộ phức tạp hơn. Tuy vậy, ISA vẫn cung cấp một tập trạng thái kiến trúc mà phần mềm nhìn thấy.

### 2.1. Register file và thanh ghi kiến trúc

**Register file** là cấu trúc lưu nhiều thanh ghi đa dụng trong CPU. Một lệnh có thể chỉ định thanh ghi nguồn và thanh ghi đích. Ví dụ về ý nghĩa:

~~~text
ADD R1, R2, R3
~~~

Trong một ISA giả định, lệnh này có thể mang nghĩa R1 = R2 + R3. Thứ tự toán hạng và cú pháp cụ thể phụ thuộc ISA; ví dụ chỉ minh họa việc đọc hai thanh ghi và ghi một thanh ghi.

Cần phân biệt:

- **Thanh ghi kiến trúc:** được ISA công bố và có ngữ nghĩa mà chương trình có thể dựa vào.
- **Thanh ghi vật lý:** tài nguyên thực bên trong vi kiến trúc CPU. CPU có thể dùng nhiều thanh ghi vật lý hơn số thanh ghi kiến trúc nhờ register renaming.
- **Thanh ghi điều khiển/trạng thái:** dùng để cấu hình hoặc quan sát các chức năng của CPU và hệ thống, thường chỉ truy cập được ở mức đặc quyền.

## 3. Các nhóm thanh ghi thường gặp

Tên và số lượng thanh ghi khác nhau giữa các ISA, nhưng có thể phân loại theo chức năng.

| Nhóm | Vai trò | Ví dụ tên thường gặp |
|---|---|---|
| Thanh ghi đa dụng | Giữ toán hạng, kết quả, địa chỉ | RAX, RBX; X0–X30; x1–x31 |
| Thanh ghi PC/IP | Xác định luồng lệnh | RIP, PC |
| Thanh ghi SP | Theo dõi đỉnh ngăn xếp | RSP, SP |
| Thanh ghi FP/BP | Tham chiếu khung ngăn xếp khi dùng | RBP, FP, x8 trên một số quy ước |
| Thanh ghi cờ | Lưu điều kiện phép toán | RFLAGS, NZCV |
| Thanh ghi điều khiển | Cấu hình chế độ CPU, MMU, ngắt | CR0, CR3; system control registers |
| Thanh ghi vector/FPU | Phép toán dấu phẩy động và SIMD | XMM/YMM/ZMM; V0–V31; F registers |

Không phải ISA nào cũng có một thanh ghi riêng cho từng vai trò. Một số kiến trúc dùng thanh ghi đa dụng làm SP hoặc FP theo quy ước. Một số kiến trúc có các thanh ghi trạng thái và điều khiển riêng biệt.

## 4. Thanh ghi đa dụng (GPR)

GPR giữ dữ liệu mà chương trình đang tính toán hoặc địa chỉ mà chương trình cần truy cập. Trình biên dịch cố gắng giữ các biến đang dùng thường xuyên trong thanh ghi để giảm số lần đọc/ghi RAM.

Ví dụ mã C:

~~~c
int sum(int a, int b) {
    int result = a + b;
    return result;
}
~~~

Trình biên dịch có thể đặt a, b và result trong các thanh ghi. Trên một ISA cụ thể, lệnh cộng sẽ đọc hai thanh ghi nguồn và ghi kết quả vào thanh ghi đích. Nếu số biến đang sống nhiều hơn số thanh ghi có thể sử dụng, trình biên dịch có thể **spill** một số giá trị ra stack hoặc vùng nhớ khác.

### 4.1. Tên thanh ghi phụ thuộc ISA

Một số ví dụ:

- **x86-64:** có các GPR như RAX, RBX, RCX, RDX, RSI, RDI, RBP, RSP và R8–R15. Các tên EAX, AX, AL chỉ các phần có độ rộng nhỏ hơn của một số thanh ghi.
- **AArch64:** có các thanh ghi X0–X30 rộng 64 bit; W0–W30 truy cập 32 bit thấp tương ứng. XZR/WZR biểu diễn thanh ghi zero trong các ngữ cảnh quy định.
- **RISC-V:** có các thanh ghi nguyên x0–x31. x0 luôn đọc ra 0 và bỏ qua thao tác ghi; các tên ABI như ra, sp, a0 và s0 là bí danh theo quy ước.

Các tên này không thể thay thế lẫn nhau giữa mọi kiến trúc. Khi đọc assembly hoặc debug, cần biết ISA và ABI đang dùng.

### 4.2. Register pressure

Register pressure là mức độ cạnh tranh để sử dụng các thanh ghi. Khi nhiều giá trị cần tồn tại đồng thời, compiler có thể phải spill và reload.

Điều này có thể làm tăng:

- Số lệnh load/store.
- Lưu lượng truy cập cache và bộ nhớ.
- Kích thước mã máy.
- Độ trễ của một đoạn mã nếu các lần load phụ thuộc nhau.

Tuy nhiên, không phải cứ viết ít biến hơn là chương trình nhanh hơn. Compiler có thể tối ưu, loại bỏ biến hoặc dùng thanh ghi theo cách khác. Cần đo và xem mã máy khi hiệu năng thực sự quan trọng.

## 5. Bộ đếm chương trình (Program Counter)

**Program Counter (PC)**, còn gọi là instruction pointer trong một số kiến trúc, giữ địa chỉ liên quan đến lệnh tiếp theo trong luồng thực thi.

Trong mô hình đơn giản:

1. CPU dùng PC để xác định vị trí lệnh cần lấy.
2. Lệnh được đọc từ bộ nhớ lệnh hoặc instruction cache.
3. Bộ giải mã xác định thao tác và toán hạng.
4. CPU thực thi lệnh.
5. PC được cập nhật để tiếp tục luồng lệnh.

Nếu chương trình chạy tuần tự, PC thường chuyển sang lệnh kế tiếp. Nếu gặp lệnh nhảy, rẽ nhánh, gọi hàm hoặc trả về, PC được cập nhật theo địa chỉ đích.

~~~mermaid
flowchart TD
    A["PC chứa địa chỉ lệnh"] --> B["Fetch: lấy lệnh"]
    B --> C["Decode: giải mã"]
    C --> D["Execute: thực thi"]
    D --> E{"Có nhảy / rẽ nhánh?"}
    E -->|"Không"| F["PC sang lệnh kế tiếp"]
    E -->|"Có"| G["PC nhận địa chỉ đích"]
    F --> A
    G --> A
~~~

### 5.1. PC không nhất thiết hiển thị cùng một cách trên mọi ISA

Tên và ngữ nghĩa PC phụ thuộc kiến trúc. Trên một số kiến trúc, giá trị PC quan sát được trong một ngữ cảnh có thể là địa chỉ lệnh hiện tại; trên kiến trúc khác, quy ước hoặc cách hiển thị có thể phản ánh địa chỉ kế tiếp. Pipeline cũng khiến trạng thái lấy lệnh nội bộ phức tạp hơn một bộ đếm đơn giản.

Điểm quan trọng ở mức lập trình là lệnh điều khiển luồng làm thay đổi địa chỉ thực thi tiếp theo theo quy tắc ISA. Không nên suy ra quy tắc PC của một kiến trúc từ tên thanh ghi của kiến trúc khác.

### 5.2. Rẽ nhánh và cập nhật PC

Ví dụ giả mã:

~~~text
CMP R1, R2
BEQ equal_label
ADD R3, R3, 1
equal_label:
~~~

Nếu điều kiện bằng nhau đúng, CPU chuyển PC đến nhãn equal_label; lệnh ADD có thể bị bỏ qua. Nếu điều kiện sai, CPU tiếp tục lệnh tuần tự. Trong CPU pipeline, dự đoán nhánh có thể dự đoán trước đường đi; khi dự đoán sai, CPU phải loại bỏ các thao tác sai đường và tiếp tục từ PC đúng.

### 5.3. PC trong debug và exception

Khi xảy ra exception hoặc ngắt, kiến trúc thường lưu một địa chỉ liên quan đến điểm cần tiếp tục hoặc xử lý. Kernel và trình gỡ lỗi dùng thông tin này để xác định lệnh đang thực thi hoặc vị trí xảy ra lỗi. Ý nghĩa chính xác của PC được lưu phụ thuộc loại exception và ISA.

## 6. Con trỏ ngăn xếp (Stack Pointer)

**Stack Pointer (SP)** là thanh ghi theo dõi vị trí đỉnh ngăn xếp của luồng thực thi. Stack thường được dùng để lưu:

- Địa chỉ trả về khi gọi hàm.
- Thanh ghi cần lưu tạm.
- Biến cục bộ.
- Tham số hoặc dữ liệu trung gian theo ABI.
- Trạng thái cần khôi phục sau lời gọi hàm hoặc exception.

Ngăn xếp là một vùng bộ nhớ, còn SP là thanh ghi chứa địa chỉ liên quan đến vùng đó. Mỗi luồng thường có stack riêng, dù các luồng trong cùng tiến trình chia sẻ không gian địa chỉ.

### 6.1. Stack tăng hay giảm?

Nhiều kiến trúc và ABI phổ biến dùng stack tăng về địa chỉ thấp hơn khi push dữ liệu; một số kiến trúc hoặc quy ước khác có thể dùng hướng khác. Vì vậy, không được xem hướng tăng/giảm là quy luật chung của mọi CPU.

Với stack tăng xuống, thao tác push khái niệm có thể là:

1. Giảm SP theo kích thước dữ liệu.
2. Ghi dữ liệu tại địa chỉ mới được SP chỉ ra.

Pop thực hiện ngược lại: đọc dữ liệu tại đỉnh stack rồi tăng SP. Chi tiết thứ tự cập nhật và cách lệnh push/pop hoạt động phụ thuộc ISA.

### 6.2. Stack frame

Mỗi lần gọi hàm có thể tạo một **stack frame** (khung ngăn xếp) để giữ dữ liệu cần thiết trong lần gọi đó.

~~~text
Địa chỉ cao
+---------------------------+
| Tham số / dữ liệu caller  |
+---------------------------+
| Địa chỉ trả về            |
+---------------------------+
| Frame pointer cũ          |
+---------------------------+
| Thanh ghi cần lưu         |
+---------------------------+
| Biến cục bộ               |
+---------------------------+
| Vùng spill / căn chỉnh    |
+---------------------------+ <- SP
Địa chỉ thấp
~~~

Đây là sơ đồ khái niệm, không phải layout cố định. ABI có thể truyền một số tham số trong thanh ghi, đặt phần còn lại trên stack, yêu cầu căn chỉnh 16 byte hoặc quy định vị trí lưu thanh ghi theo cách riêng. Compiler có thể bỏ frame pointer nếu không cần.

### 6.3. Stack Pointer và Frame Pointer

SP thay đổi khi cấp phát hoặc thu hồi vùng stack. **Frame Pointer (FP)** hoặc **Base Pointer (BP)** có thể giữ một mốc ổn định để truy cập biến và tham số trong stack frame.

FP hữu ích khi:

- Hàm có stack frame phức tạp.
- Cần debug hoặc unwind stack.
- SP thay đổi nhiều trong thân hàm.
- ABI hoặc công cụ yêu cầu frame chain.

Compiler có thể dùng một GPR khác thay FP hoặc loại bỏ FP để dành thêm thanh ghi cho tính toán. Do đó, không phải hàm nào cũng có frame pointer vật lý riêng.

## 7. Gọi hàm và trả về: PC, SP và thanh ghi phối hợp

Khi một hàm gọi hàm khác, chương trình phải biết quay lại vị trí nào sau khi hàm được gọi kết thúc. Địa chỉ quay lại có thể được lưu trong thanh ghi liên kết (link register), trên stack hoặc theo cơ chế khác do ISA quy định.

Một chuỗi thao tác khái quát:

1. Caller chuẩn bị tham số trong thanh ghi hoặc stack theo ABI.
2. Lệnh call/branch-and-link chuyển PC đến hàm và lưu địa chỉ trả về.
3. Hàm được gọi tạo stack frame nếu cần.
4. Hàm lưu các thanh ghi mà ABI yêu cầu phải bảo toàn.
5. Hàm thực hiện công việc và đặt kết quả theo quy ước trả về.
6. Hàm khôi phục SP và các thanh ghi cần thiết.
7. Lệnh return khôi phục luồng thực thi về địa chỉ trả về.

### 7.1. Ví dụ trên RISC-V

RISC-V ABI thường dùng:

- sp (x2): stack pointer.
- ra (x1): return address.
- a0–a7: thanh ghi đối số; a0/a1 thường dùng cho kết quả.
- s0–s11: thanh ghi được callee bảo toàn theo ABI.
- t0–t6: thanh ghi tạm, caller không được giả định giữ nguyên qua lời gọi.

Ví dụ hàm gọi một hàm khác nên lưu ra nếu cần quay lại sau lời gọi:

~~~asm
# Ví dụ RISC-V RV64, minh họa một stack frame 16 byte
function:
    addi sp, sp, -16
    sd   ra, 8(sp)
    sd   s0, 0(sp)

    # Phần thân hàm; có thể gọi hàm khác tại đây

    ld   s0, 0(sp)
    ld   ra, 8(sp)
    addi sp, sp, 16
    ret
~~~

Ví dụ giả định s0 được hàm sử dụng và cần khôi phục. Stack pointer được điều chỉnh 16 byte để giữ căn chỉnh theo ABI RISC-V phổ biến. Một hàm lá (leaf function) không gọi hàm khác có thể không cần lưu ra, tùy cách sử dụng thanh ghi.

### 7.2. Caller-saved và callee-saved

ABI thường phân loại thanh ghi:

- **Caller-saved:** nếu caller cần giữ giá trị qua lời gọi, caller phải tự lưu trước khi gọi.
- **Callee-saved:** hàm được gọi phải khôi phục giá trị ban đầu trước khi trả về nếu nó sử dụng các thanh ghi đó.

Quy ước này giúp nhiều hàm phối hợp mà không làm mất dữ liệu của nhau. Danh sách thanh ghi cụ thể phụ thuộc ABI, không chỉ ISA.

## 8. Thanh ghi trạng thái máy và cờ điều kiện

Sau phép toán, CPU có thể cập nhật một số bit trạng thái để mô tả kết quả. Những bit này thường nằm trong **flags register**, **status register**, hoặc một phần của thanh ghi trạng thái kiến trúc.

Các cờ điều kiện thường gặp:

| Cờ khái niệm | Ý nghĩa thường gặp |
|---|---|
| Z (Zero) | Kết quả bằng 0 |
| N hoặc S (Negative/Sign) | Bit dấu hoặc kết quả âm theo quy ước |
| C (Carry) | Có carry hoặc borrow theo quy ước phép toán |
| V hoặc O (Overflow) | Tràn số học có dấu |

Ví dụ, phép trừ hai giá trị có thể cập nhật cờ Z nếu kết quả bằng 0. Một lệnh branch-if-equal có thể kiểm tra cờ Z để quyết định có chuyển PC hay không.

Cần lưu ý ý nghĩa và cách đặt tên cờ phụ thuộc ISA. Trên x86, các cờ thường gặp gồm CF, ZF, SF và OF trong RFLAGS. Trên ARM, các cờ điều kiện thường được gọi là N, Z, C, V trong trạng thái PSTATE/CPSR tùy phiên bản kiến trúc. Cờ carry/borrow của phép trừ không có cùng quy ước hiển thị ở mọi ISA.

### 8.1. Cờ không giống kết quả

Flags không thay thế giá trị kết quả. Phép cộng vẫn ghi kết quả vào thanh ghi đích; cờ chỉ bổ sung thông tin để lệnh sau có thể sử dụng.

Ví dụ giả mã:

~~~text
SUB R1, R2
BRANCH_IF_ZERO done
~~~

Lệnh SUB tạo kết quả và có thể cập nhật cờ Z. Lệnh branch kiểm tra cờ đó. Nếu một lệnh khác xen vào và ghi đè flags, nhánh sau có thể không còn kiểm tra kết quả của phép trừ ban đầu. Trình biên dịch và ISA phải bảo đảm chuỗi lệnh phù hợp với ngữ nghĩa chương trình.

## 9. Thanh ghi điều khiển và trạng thái đặc quyền

Ngoài GPR và flags, CPU còn có các thanh ghi dùng để điều khiển hoạt động hệ thống. Chúng có thể lưu:

- Cấu hình bộ quản lý bộ nhớ (MMU).
- Địa chỉ bảng trang hoặc cấu trúc dịch địa chỉ.
- Mức đặc quyền và trạng thái thực thi.
- Mặt nạ ngắt.
- Địa chỉ vector exception/interrupt.
- Nguyên nhân và thông tin phụ khi exception xảy ra.
- Cấu hình bảo vệ hoặc mở rộng kiến trúc.

Truy cập các thanh ghi này thường yêu cầu chế độ đặc quyền. Chương trình người dùng không thể tùy ý thay đổi bảng trang hay vô hiệu hóa ngắt hệ thống; kernel hoặc hypervisor thực hiện các thao tác đó theo quy tắc ISA.

Ví dụ tên thanh ghi tùy kiến trúc:

- x86 có các control register như CR0, CR2, CR3 và CR4.
- ARM có các system register ở các exception level, chẳng hạn thanh ghi điều khiển dịch địa chỉ và trạng thái exception.
- RISC-V có các CSR (Control and Status Registers), ví dụ mstatus, mtvec, mepc ở machine mode.

Tên và quyền truy cập là đặc thù kiến trúc. Không nên dùng trực tiếp các thanh ghi điều khiển từ mã ứng dụng thông thường.

## 10. PC, SP và trạng thái khi xảy ra ngắt hoặc exception

Ngắt (interrupt) thường báo một sự kiện bất đồng bộ như timer hoặc thiết bị I/O. Exception thường phát sinh do lệnh đang thực thi, chẳng hạn chia cho 0 theo kiến trúc, truy cập bộ nhớ không hợp lệ hoặc system call. Cách phân loại chi tiết phụ thuộc ISA.

Khi nhận sự kiện, CPU chuyển sang một điểm xử lý do kiến trúc quy định. Để có thể tiếp tục hoặc xử lý đúng, trạng thái liên quan phải được lưu:

- Địa chỉ lệnh cần tiếp tục hoặc địa chỉ lệnh gây exception.
- Trạng thái cờ và mức đặc quyền trước sự kiện.
- Một phần hoặc toàn bộ GPR tùy cơ chế phần cứng và mã xử lý.
- Thông tin nguyên nhân, địa chỉ lỗi hoặc mã exception nếu có.

~~~mermaid
sequenceDiagram
    participant P as Chương trình đang chạy
    participant CPU as CPU
    participant H as Trình xử lý ngắt / exception
    P->>CPU: Thực thi lệnh
    CPU->>CPU: Nhận sự kiện
    CPU->>H: Chuyển tới handler, lưu trạng thái theo ISA
    H->>H: Lưu thêm thanh ghi cần thiết và xử lý
    H->>CPU: Khôi phục trạng thái / return from exception
    CPU->>P: Tiếp tục hoặc chuyển theo quy tắc exception
~~~

Không phải mọi kiến trúc đều tự động đẩy toàn bộ GPR lên stack. Có kiến trúc lưu một tập trạng thái tối thiểu trong thanh ghi đặc biệt; phần mềm handler phải lưu thêm các thanh ghi có thể bị thay đổi. Một số exception không quay lại lệnh tiếp theo mà yêu cầu sửa lỗi hoặc kết thúc tiến trình.

## 11. Lưu trạng thái trong context switch

Hệ điều hành có thể tạm dừng một luồng và cho luồng khác sử dụng CPU. Để luồng đầu tiên tiếp tục đúng sau này, kernel phải lưu trạng thái thực thi cần thiết và khôi phục trạng thái của luồng tiếp theo.

Một context của luồng thường bao gồm:

- PC hoặc địa chỉ tiếp tục thực thi.
- SP và thông tin stack.
- Các GPR cần bảo toàn.
- Trạng thái flags hoặc trạng thái điều khiển có liên quan.
- Trạng thái FPU/vector nếu luồng đã sử dụng và hệ thống cần lưu.
- Thông tin quản lý khác do kernel duy trì.

~~~mermaid
flowchart TD
    A["Luồng A đang chạy"]
    SAVE["Kernel lưu context A"]
    LOAD["Kernel khôi phục context B"]
    B["Luồng B tiếp tục chạy"]
    A -->|"Timer interrupt / trap"| SAVE --> LOAD --> B
~~~

Trong thực tế, kernel có thể lưu một phần thanh ghi trên stack kernel và phần khác trong cấu trúc quản lý luồng. Tập trạng thái cần lưu phụ thuộc ABI, kernel, loại chuyển đổi và cơ chế phần cứng.

**Context switch** có chi phí vì CPU phải lưu/khôi phục trạng thái và có thể làm thay đổi working set trong cache, TLB hoặc predictor. Chuyển giữa hai luồng cùng tiến trình có thể không cần đổi không gian địa chỉ; chuyển giữa hai tiến trình thường có thể cần thay đổi cấu trúc quản lý bộ nhớ. Chi tiết phụ thuộc hệ điều hành và kiến trúc.

### 11.1. Mỗi luồng có trạng thái CPU riêng

Các luồng trong cùng tiến trình chia sẻ code, heap và nhiều tài nguyên tiến trình, nhưng mỗi luồng có:

- PC riêng.
- SP riêng và stack riêng.
- Tập thanh ghi riêng khi được lập lịch.
- Trạng thái thực thi riêng.

Đây là lý do nhiều luồng có thể chạy các hàm khác nhau trong cùng một không gian địa chỉ. Khi chuyển CPU từ luồng này sang luồng khác, kernel phải bảo toàn trạng thái để mỗi luồng tiếp tục từ vị trí riêng.

## 12. Mối quan hệ giữa thanh ghi và bộ nhớ

Thanh ghi và RAM có vai trò khác nhau:

| Đặc điểm | Thanh ghi CPU | RAM |
|---|---|---|
| Vị trí | Bên trong hoặc gắn trực tiếp với lõi CPU | Bộ nhớ chính ngoài lõi |
| Dung lượng | Rất nhỏ | Lớn hơn nhiều |
| Độ trễ truy cập | Rất thấp | Cao hơn thanh ghi |
| Cách truy cập | Được chỉ định trực tiếp trong lệnh | Thường qua địa chỉ và lệnh load/store |
| Vai trò | Toán hạng và trạng thái đang hoạt động | Code, stack, heap và dữ liệu chương trình |

Thanh ghi không thay thế RAM. Chương trình có thể có hàng triệu biến và đối tượng, trong khi số thanh ghi kiến trúc chỉ ở mức vài chục hoặc vài trăm tùy ISA. Compiler quyết định giá trị nào nên ở thanh ghi và giá trị nào ở bộ nhớ tại từng thời điểm.

CPU còn có cache L1/L2/L3 giữa lõi và RAM. Cache giữ bản sao của các cache line trong RAM, còn thanh ghi giữ các giá trị được lệnh sử dụng trực tiếp. Hai cơ chế này bổ sung cho nhau.

## 13. Ví dụ lần theo trạng thái khi gọi hàm

Giả sử chương trình gọi hàm sum(a, b). Một trình biên dịch có thể tạo luồng thao tác khái quát:

1. Caller đặt a và b vào các thanh ghi đối số theo ABI.
2. Lệnh call lưu địa chỉ trả về và cập nhật PC đến hàm.
3. Hàm dùng GPR để cộng hai đối số.
4. Kết quả được đặt vào thanh ghi trả về.
5. Nếu hàm cần stack frame, SP được điều chỉnh và các thanh ghi cần bảo toàn được lưu.
6. Lệnh return khôi phục PC từ địa chỉ trả về.
7. Caller tiếp tục từ lệnh sau lời gọi và đọc kết quả trong thanh ghi trả về.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant CPU as CPU state
    participant F as Hàm sum
    C->>CPU: Đặt tham số vào GPR
    C->>CPU: Call: lưu địa chỉ trả về, cập nhật PC
    CPU->>F: Bắt đầu thực thi hàm
    F->>CPU: Dùng GPR và có thể điều chỉnh SP
    F->>CPU: Đặt kết quả vào thanh ghi trả về
    F->>CPU: Return: khôi phục PC
    CPU->>C: Tiếp tục sau lệnh call
~~~

Ví dụ này không quy định một ABI cụ thể. Trên x86-64 System V, Windows x64, AArch64 hay RISC-V, thanh ghi đối số, thanh ghi trả về và quy tắc bảo toàn khác nhau.

## 14. Quan sát thanh ghi khi debug

Trình gỡ lỗi có thể hiển thị trạng thái thanh ghi của luồng đang dừng. Ví dụ với GDB:

~~~sh
gdb ./program
~~~

Trong GDB:

~~~text
break main
run
info registers
x/i $pc
x/16gx $sp
stepi
continue
~~~

Ý nghĩa khái quát:

- info registers: xem các thanh ghi mà GDB hỗ trợ cho kiến trúc hiện tại.
- x/i $pc: xem lệnh tại địa chỉ PC theo cú pháp GDB.
- x/16gx $sp: xem một vùng nhớ bắt đầu từ SP; cách trình bày phụ thuộc kiến trúc và cú pháp debugger.
- stepi: thực thi một lệnh máy.
- continue: tiếp tục chạy đến breakpoint hoặc khi chương trình dừng.

Tên thanh ghi và cú pháp biểu thức phụ thuộc kiến trúc, target và debugger. Khi debug đa luồng, cần chọn đúng thread vì mỗi luồng có PC, SP và context khác nhau.

## 15. Những lỗi và hiểu lầm thường gặp

- **“PC luôn chứa địa chỉ lệnh kế tiếp theo cùng một quy tắc.”** Ngữ nghĩa quan sát của PC phụ thuộc ISA và trạng thái pipeline.
- **“SP chính là stack.”** SP chỉ là thanh ghi chứa địa chỉ liên quan đến đỉnh stack; stack là vùng bộ nhớ.
- **“Mọi stack đều tăng về địa chỉ thấp.”** Hướng phát triển stack phụ thuộc kiến trúc và ABI.
- **“Mỗi hàm luôn có frame pointer.”** Compiler có thể bỏ FP và dùng SP hoặc GPR khác để truy cập stack.
- **“Mọi thanh ghi đều được tự động lưu khi có ngắt.”** Phần cứng thường chỉ lưu trạng thái theo quy tắc kiến trúc; handler có thể phải lưu thêm.
- **“Các luồng cùng tiến trình dùng chung PC và SP.”** Mỗi luồng có trạng thái CPU và stack riêng.
- **“Thanh ghi CPU và cache là một.”** Thanh ghi giữ toán hạng trực tiếp của lệnh; cache giữ bản sao dữ liệu từ các tầng bộ nhớ.
- **“Tên thanh ghi giống nhau trên mọi ISA.”** Tên, độ rộng và quy ước sử dụng phụ thuộc ISA và ABI.

## 16. Ghi nhớ

- Thanh ghi là vùng lưu trữ rất nhanh để giữ toán hạng, kết quả và trạng thái thực thi của CPU.
- GPR dùng cho dữ liệu và địa chỉ; số lượng, tên và độ rộng phụ thuộc ISA.
- PC xác định luồng lệnh; nhảy, rẽ nhánh, gọi hàm và exception có thể làm thay đổi địa chỉ thực thi.
- SP theo dõi đỉnh stack; stack frame có thể lưu địa chỉ trả về, thanh ghi, biến cục bộ và dữ liệu tạm.
- FP/BP là mốc tham chiếu stack frame tùy ABI và có thể bị compiler loại bỏ.
- Flags/status register lưu kết quả điều kiện như zero, sign, carry và overflow; ý nghĩa cụ thể phụ thuộc ISA.
- Thanh ghi điều khiển chứa trạng thái đặc quyền như cấu hình MMU, ngắt và exception.
- Khi ngắt hoặc context switch, trạng thái cần thiết được lưu và khôi phục để luồng có thể tiếp tục chính xác.
- Mỗi luồng có PC, SP và context riêng dù các luồng cùng tiến trình chia sẻ không gian địa chỉ.

