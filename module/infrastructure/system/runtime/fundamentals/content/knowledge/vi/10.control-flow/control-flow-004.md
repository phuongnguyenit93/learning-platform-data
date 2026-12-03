# Khung gọi, địa chỉ quay về và dữ liệu cục bộ của lời gọi

## 1. Vì sao một lời gọi hàm cần khung gọi?

Khi chương trình gọi một hàm, CPU chuyển quyền điều khiển sang đoạn mã của hàm đó. Hàm cần biết **sẽ tiếp tục từ đâu khi hoàn tất**, cần truy cập **tham số và dữ liệu cục bộ**, đồng thời phải bảo toàn những trạng thái mà phần mã gọi cần sử dụng sau khi hàm trả về. Nếu một hàm gọi tiếp hàm khác, mỗi lần gọi cần có trạng thái riêng để các lời gọi không ghi đè dữ liệu của nhau.

Nhiều hệ thống thực thi giải quyết vấn đề này bằng **call stack (ngăn xếp lời gọi)** và **stack frame/call frame (khung gọi)**. Mỗi lời gọi đang hoạt động có một khung chứa hoặc tham chiếu đến thông tin cần thiết để lời gọi đó tiếp tục và kết thúc đúng cách. Khi hàm trả về, khung tương ứng được thu hồi hoặc trạng thái thực thi được khôi phục.

Bài học thuộc chương **Điều khiển thực thi** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Các ngôn ngữ, compiler, VM và kiến trúc CPU có thể tổ chức chi tiết khác nhau, nhưng các vấn đề về lời gọi, dữ liệu cục bộ, địa chỉ tiếp tục và vòng đời lời gọi đều xuất hiện ở nhiều mô hình thực thi.

| Khái niệm | Ý nghĩa |
|---|---|
| **Function/procedure call** | Chuyển quyền điều khiển từ vị trí gọi sang một đơn vị mã có thể thực thi |
| **Return address** | Vị trí mà luồng điều khiển cần tiếp tục sau khi lời gọi hoàn tất |
| **Call stack** | Cấu trúc ngăn xếp lưu các lời gọi đang hoạt động theo mô hình thực thi |
| **Stack frame/call frame** | Trạng thái gắn với một lần gọi, có thể gồm tham số, dữ liệu cục bộ, địa chỉ quay về và thanh ghi cần bảo toàn |
| **Stack pointer (SP)** | Thanh ghi hoặc trạng thái chỉ vị trí đỉnh stack hiện tại |
| **Frame pointer (FP)** | Thanh ghi/con trỏ tùy chọn giúp định vị khung gọi hiện tại |
| **Local data** | Dữ liệu gắn với một lần gọi, thường có vòng đời kết thúc khi lời gọi kết thúc |

**Khung gọi là một khái niệm của mô hình thực thi/ABI, không phải một cấu trúc cố định giống nhau trong mọi chương trình.** Compiler có thể bỏ frame pointer, giữ biến trong thanh ghi, tối ưu bỏ dữ liệu không cần thiết hoặc nội tuyến hàm khiến không còn khung gọi vật lý riêng.

## 2. Call stack: quản lý các lời gọi đang hoạt động

### 2.1. Vì sao dùng cấu trúc ngăn xếp?

Các lời gọi hàm thông thường có quan hệ lồng nhau: hàm A gọi B, B gọi C; C hoàn tất trước B, B hoàn tất trước A. Đây là thứ tự **vào sau, ra trước (last-in, first-out – LIFO)**, phù hợp với cấu trúc stack.

~~~text
main()
  └── load_data()
        └── parse_record()
              └── decode_field()
~~~

Tại thời điểm `decode_field()` đang chạy, các lời gọi `main`, `load_data`, `parse_record` vẫn đang chờ kết quả. Khi `decode_field()` trả về, trạng thái của nó được kết thúc và quyền điều khiển trở lại `parse_record`. Sau đó `parse_record` có thể tiếp tục, trả về `load_data`, rồi cuối cùng trở lại `main`.

### 2.2. Minh họa các frame trên call stack

~~~mermaid
flowchart TB
    subgraph Stack["Call stack tại thời điểm decode_field đang chạy"]
        F4["Frame decode_field<br/>locals + return address"]
        F3["Frame parse_record<br/>locals + return address"]
        F2["Frame load_data<br/>locals + return address"]
        F1["Frame main<br/>locals + return address"]
    end
    F4 --> F3
    F3 --> F2
    F2 --> F1
    SP["Stack pointer → vùng frame hiện tại"]
~~~

Sơ đồ chỉ minh họa quan hệ lồng nhau. Hướng tăng/giảm địa chỉ của stack, vị trí chính xác của SP và thứ tự trường trong mỗi frame phụ thuộc kiến trúc và ABI. Nhiều CPU phổ biến có stack tăng về phía địa chỉ thấp hơn, nhưng không nên coi đó là quy luật chung cho mọi máy.

### 2.3. Call stack không phải toàn bộ bộ nhớ của chương trình

Call stack chủ yếu quản lý trạng thái lời gọi. Nó không chứa toàn bộ dữ liệu của ứng dụng:

- **Heap** thường chứa đối tượng hoặc vùng cấp phát có vòng đời linh hoạt hơn một lời gọi.
- **Global/static data** tồn tại theo vòng đời module hoặc tiến trình theo mô hình tương ứng.
- **Thread-local storage (TLS)** chứa dữ liệu gắn với thread.
- **Code/text** chứa lệnh thực thi.
- **Call stack** giữ trạng thái của các lời gọi đang hoạt động của thread hoặc đơn vị thực thi.

Một đối tượng được tạo trong hàm không nhất thiết nằm trên stack. Nó có thể được cấp phát trên heap, trong vùng lưu trữ tĩnh hoặc được compiler giữ hoàn toàn trong thanh ghi.

## 3. Stack frame chứa những gì?

Một khung gọi có thể chứa nhiều thành phần:

| Thành phần | Mục đích | Có bắt buộc luôn xuất hiện? |
|---|---|---|
| **Return address** | Xác định vị trí tiếp tục sau lời gọi | Có thông tin tương đương cần thiết, nhưng có thể nằm trong thanh ghi hoặc metadata thay vì stack |
| **Parameters/arguments** | Cung cấp dữ liệu đầu vào cho hàm | Có thể nằm trong thanh ghi, stack hoặc vùng khác theo ABI |
| **Local variables** | Lưu dữ liệu cục bộ của lần gọi | Không nhất thiết có slot trên stack; có thể ở thanh ghi hoặc bị tối ưu bỏ |
| **Saved registers** | Bảo toàn thanh ghi mà callee phải khôi phục | Chỉ những thanh ghi cần bảo toàn theo ABI/cách sinh mã |
| **Frame pointer / saved FP** | Hỗ trợ định vị frame và phục hồi frame trước | Có thể không được dùng |
| **Outgoing arguments** | Vùng dành cho tham số mà hàm hiện tại truyền tiếp cho hàm khác | Phụ thuộc ABI và cách compiler bố trí |
| **Temporary/spill slots** | Lưu giá trị trung gian khi thiếu thanh ghi hoặc cần lưu qua call | Chỉ xuất hiện khi cần |
| **Alignment/padding** | Đáp ứng yêu cầu căn chỉnh stack | Có thể có theo ABI |
| **Exception/unwind metadata liên quan** | Hỗ trợ phục hồi trạng thái khi unwind | Thường có thể nằm ngoài frame, trong metadata riêng |

Không nên hình dung mọi frame luôn có đủ các trường theo cùng thứ tự. Một frame tối giản có thể không cần frame pointer hoặc local stack slot; một frame phức tạp có thể có vùng lưu thanh ghi, biến cục bộ, dữ liệu tạm, canary bảo vệ stack và vùng tham số cho lời gọi tiếp theo.

### 3.1. Ví dụ layout giả định

~~~text
Địa chỉ cao hơn
+------------------------------+
| Arguments truyền trên stack  |  (nếu ABI yêu cầu)
+------------------------------+
| Return address               |  (nếu được lưu trên stack)
+------------------------------+
| Saved frame pointer          |  (nếu có)
+------------------------------+
| Saved registers              |
+------------------------------+
| Local variable: count        |
+------------------------------+
| Local variable: buffer       |
+------------------------------+
| Temporary / spill slots      |
+------------------------------+
| Padding để căn chỉnh         |
+------------------------------+
Địa chỉ thấp hơn
~~~

Đây là **layout minh họa**, không phải chuẩn chung. Trên một số ABI, tham số được truyền chủ yếu bằng thanh ghi; return address nằm trong link register; frame pointer không được sử dụng; hoặc thứ tự vùng tham số và vùng lưu khác hoàn toàn. Dùng debugger hoặc tài liệu ABI của nền tảng để xác định layout thực tế.

## 4. Return address: nơi tiếp tục sau khi hàm hoàn tất

### 4.1. Return address có ý nghĩa gì?

Khi thực hiện lời gọi, hệ thống phải bảo toàn vị trí tiếp tục trong luồng điều khiển. Sau khi hàm kết thúc, CPU cần biết **lệnh nào sẽ được thực thi tiếp theo**. Vị trí đó là return address.

Ví dụ giả mã:

~~~text
1. prepare_input()
2. result = calculate(input)
3. save_result(result)
~~~

Khi `calculate(input)` được gọi ở bước 2, địa chỉ quay về thường trỏ tới vị trí sau lệnh gọi. Khi hàm trả về, CPU tiếp tục tại đoạn mã gán hoặc xử lý kết quả rồi thực hiện `save_result`.

### 4.2. Return address được lưu ở đâu?

Điều này phụ thuộc ISA và calling convention:

- Trên **x86/x86-64**, lệnh `call` thông thường đẩy địa chỉ lệnh tiếp theo lên stack rồi chuyển tới đích gọi; lệnh `ret` lấy địa chỉ quay về từ stack theo quy tắc kiến trúc.
- Trên **AArch64**, lệnh `BL` thường ghi địa chỉ quay về vào link register `x30` (LR). Nếu hàm cần dùng `x30` cho một lời gọi tiếp theo hoặc cần bảo toàn nó, compiler có thể lưu LR vào stack trong prologue.
- Trên một số kiến trúc khác, cơ chế link register, register window hoặc quy ước gọi có thể khác.

Vì vậy, câu “return address luôn nằm trên stack” là không chính xác. **Thông tin quay về phải được bảo toàn**, nhưng vị trí lưu trữ có thể là stack, thanh ghi hoặc kết hợp cả hai.

### 4.3. Ví dụ lệnh gọi và trả về

~~~asm
; Minh họa x86-64, cú pháp Intel
call calculate      ; đẩy return address lên stack và nhảy tới calculate
; tiếp tục tại đây sau khi calculate thực hiện ret

calculate:
    ; thực hiện công việc
    ret              ; lấy địa chỉ quay về theo quy tắc x86
~~~

Đây là ví dụ assembly đơn giản. Hàm thực tế có thể cần prologue/epilogue để lưu thanh ghi, thiết lập frame, điều chỉnh stack và trả kết quả. Một số hàm tối ưu có thể không tạo frame rõ ràng.

## 5. Stack pointer và frame pointer

### 5.1. Stack pointer (SP)

**Stack pointer** là thanh ghi hoặc trạng thái kiến trúc chỉ vị trí đỉnh stack. Khi cấp phát thêm vùng stack, hàm hoặc runtime điều chỉnh SP; khi thu hồi vùng đó, SP được khôi phục.

Ví dụ giả định trên một stack tăng về địa chỉ thấp:

~~~asm
sub rsp, 32     ; dành 32 byte trên stack
...
add rsp, 32     ; thu hồi 32 byte
~~~

Đoạn lệnh chỉ minh họa một cách điều chỉnh stack trên x86-64; kích thước và cách bố trí thật do compiler/ABI quyết định. Không phải mọi kiến trúc đều dùng cùng hướng tăng stack hoặc cùng lệnh.

### 5.2. Frame pointer (FP)

**Frame pointer** cung cấp một mốc tương đối ổn định để truy cập các thành phần trong frame hiện tại. Trong một số ABI, FP có thể là thanh ghi chuyên dụng; trong những ABI khác, một general-purpose register được dùng theo quy ước.

Nếu dùng FP, compiler có thể truy cập biến cục bộ và tham số bằng offset tương đối, ví dụ:

~~~text
FP + offset  → tham số hoặc dữ liệu phía trên frame
FP - offset  → vùng local/spill phía dưới frame
~~~

Hướng offset và layout cụ thể tùy kiến trúc. **FP không nhất thiết phải tồn tại trong mọi hàm**. Khi tối ưu, compiler có thể dùng SP trực tiếp, giải phóng thanh ghi FP cho mục đích khác hoặc loại bỏ frame pointer.

### 5.3. Prologue và epilogue

**Prologue** là phần mã đầu hàm chuẩn bị trạng thái cần thiết, ví dụ lưu thanh ghi, điều chỉnh stack và thiết lập FP. **Epilogue** là phần kết thúc khôi phục trạng thái và chuẩn bị return.

~~~asm
; Pseudocode kiểu x86-64, không phải prologue bắt buộc
push rbp
mov  rbp, rsp
sub  rsp, 32

; thân hàm

mov  rsp, rbp
pop  rbp
ret
~~~

Đoạn này là ví dụ minh họa một frame dùng RBP làm frame pointer. Compiler có thể sinh prologue/epilogue khác, đặc biệt khi tối ưu, dùng red zone, không cần local stack hoặc tuân thủ ABI khác.

## 6. Tham số và giá trị trả về đi qua đâu?

### 6.1. Tham số của hàm

Khi gọi hàm, caller truyền dữ liệu theo **calling convention** của ABI. Tham số có thể được truyền qua:

- Thanh ghi đa dụng.
- Thanh ghi dấu phẩy động/vector.
- Stack.
- Vùng dữ liệu hoặc con trỏ tới cấu trúc được chuẩn bị riêng.

Nhiều ABI truyền một số tham số đầu tiên qua thanh ghi để giảm truy cập bộ nhớ; những tham số còn lại có thể nằm trên stack. Quy tắc cụ thể phụ thuộc OS/ABI/ISA, kiểu dữ liệu và số lượng tham số.

### 6.2. Giá trị trả về

Giá trị trả về có thể được truyền qua:

- Thanh ghi quy định bởi ABI.
- Một cặp hoặc nhóm thanh ghi với giá trị rộng/vector.
- Vùng nhớ do caller chuẩn bị và truyền địa chỉ cho callee (hidden return pointer/sret) đối với một số kiểu dữ liệu.

Hàm không nhất thiết ghi kết quả vào một biến local trên stack. Sau khi return, caller tiếp tục sử dụng giá trị theo quy ước ABI.

### 6.3. Caller-saved và callee-saved registers

Calling convention quy định trách nhiệm bảo toàn thanh ghi:

- **Caller-saved/volatile registers:** caller phải tự lưu nếu còn cần giá trị sau khi gọi một hàm khác.
- **Callee-saved/non-volatile registers:** callee phải khôi phục giá trị ban đầu nếu sử dụng các thanh ghi này.

Ví dụ khái niệm:

~~~text
Caller:
    giữ giá trị cần dùng sau lời gọi
    lưu các caller-saved register cần thiết
    call function
    tiếp tục dùng giá trị sau khi khôi phục nếu cần

Callee:
    nếu dùng callee-saved register:
        lưu giá trị cũ
    thực hiện công việc
    khôi phục giá trị cũ
    return
~~~

Phân loại cụ thể từng thanh ghi phụ thuộc ABI. Đây là một phần quan trọng để nhiều module được biên dịch độc lập vẫn có thể gọi nhau an toàn.

## 7. Dữ liệu cục bộ và vòng đời của lời gọi

### 7.1. Local variable là gì?

**Local variable (biến cục bộ)** là dữ liệu gắn với phạm vi hoặc lần gọi cụ thể. Nếu cùng một hàm được gọi nhiều lần, mỗi lần gọi thường cần giá trị local độc lập.

~~~text
function calculate(value):
    temporary = value * 2
    result = temporary + 1
    return result
~~~

Khi hàm được gọi đồng thời từ hai thread, mỗi lần gọi có `temporary` và `result` riêng về mặt ngữ nghĩa. Nếu compiler lưu chúng trên stack, mỗi lần gọi có slot riêng trong frame; nếu giữ trong thanh ghi, trạng thái thanh ghi của mỗi thread/call vẫn được bảo toàn theo cơ chế thực thi.

### 7.2. Local variable không nhất thiết nằm trên stack

Compiler có thể:

- Giữ biến trong thanh ghi nếu có thể.
- Dùng stack slot khi cần địa chỉ hoặc khi thiếu thanh ghi (**register spilling**).
- Loại bỏ biến nếu không cần thiết (**dead code elimination**).
- Tính lại giá trị thay vì lưu.
- Gộp nhiều biến dùng ở các thời điểm không chồng lấn vào cùng một vị trí.
- Nội tuyến hàm để biến local được kết hợp vào frame của caller.

Do đó, debug build và optimized build có thể cho thấy local variable rất khác nhau. Debugger đôi khi hiển thị “optimized out” vì giá trị không còn một vị trí lưu cố định để quan sát.

### 7.3. Địa chỉ của local variable và escape

Nếu chương trình lấy địa chỉ một biến cục bộ rồi lưu tham chiếu đó để dùng sau khi hàm kết thúc, cần đảm bảo vùng dữ liệu còn tồn tại. Một local stack thông thường hết vòng đời khi lời gọi kết thúc; giữ con trỏ tới vùng đó có thể tạo **dangling pointer**.

Nếu dữ liệu cần sống lâu hơn lời gọi, hệ thống thường cấp phát trên heap, chuyển quyền sở hữu sang đối tượng khác hoặc lưu trong một vùng có vòng đời dài hơn. Không nên giả định một biến “khai báo trong hàm” chắc chắn ở stack hoặc chắc chắn bị hủy ngay tại dấu ngoặc kết thúc; cần xét mô hình bộ nhớ và tối ưu của môi trường.

## 8. Hàm lồng nhau, đệ quy và nhiều frame

### 8.1. Hàm gọi hàm

Mỗi lời gọi chưa kết thúc cần giữ đủ trạng thái để tiếp tục. Khi A gọi B, B tạo hoặc sử dụng trạng thái frame riêng. Khi B gọi C, trạng thái của B vẫn được giữ để sau khi C return, B tiếp tục.

~~~mermaid
sequenceDiagram
    participant A as caller A
    participant B as function B
    participant C as function C
    A->>B: call B
    B->>C: call C
    C-->>B: return result
    B-->>A: return result
~~~

Địa chỉ quay về của C dẫn về vị trí tiếp tục trong B; địa chỉ quay về của B dẫn về vị trí tiếp tục trong A. Các frame có thể được giữ trên call stack theo thứ tự lồng nhau.

### 8.2. Đệ quy (recursion)

Một hàm có thể gọi lại chính nó:

~~~text
function factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

Với mỗi lần gọi chưa kết thúc, chương trình cần giữ giá trị `n` và trạng thái tiếp tục tương ứng. Khi `factorial(4)` gọi `factorial(3)`, rồi `factorial(2)`, mỗi lần gọi có trạng thái riêng. Khi trường hợp cơ sở trả về, các lời gọi trước tiếp tục theo thứ tự ngược.

~~~mermaid
flowchart TD
    A["factorial(4)"] --> B["factorial(3)"]
    B --> C["factorial(2)"]
    C --> D["factorial(1)"]
    D --> E["Return 1"]
    E --> F["factorial(2) tiếp tục"]
    F --> G["factorial(3) tiếp tục"]
    G --> H["factorial(4) tiếp tục"]
~~~

Nếu đệ quy quá sâu, lượng stack cần thiết có thể vượt giới hạn. Hệ thống có thể phát sinh **stack overflow** hoặc lỗi truy cập bộ nhớ tùy OS/runtime. Không phải mọi kiểu đệ quy đều tạo thêm frame: compiler có thể tối ưu tail call trong điều kiện phù hợp.

## 9. Tail call, inlining và tối ưu hóa làm thay đổi call frame

### 9.1. Tail call optimization

Một lời gọi là **tail call** khi kết quả của lời gọi được trả về trực tiếp mà caller không cần thực hiện thêm công việc sau khi callee hoàn tất:

~~~text
function forward(value):
    return transform(value)
~~~

Nếu ABI và điều kiện tối ưu cho phép, compiler có thể thay call/return bằng một dạng jump, tái sử dụng frame hiện tại thay vì tạo frame mới. Đây là **tail call optimization (TCO)**.

TCO có thể giảm tăng trưởng stack trong một số dạng đệ quy hoặc chuỗi gọi. Tuy nhiên, không phải mọi compiler/runtime đều bảo đảm TCO; một số điều kiện như xử lý ngoại lệ, cleanup, ABI hoặc debug mode có thể ngăn tối ưu.

### 9.2. Function inlining

Compiler có thể **inline** thân hàm vào vị trí gọi. Khi đó không nhất thiết còn lệnh call/return hoặc frame riêng của hàm được inline. Điều này có thể giảm chi phí gọi và mở thêm cơ hội tối ưu, nhưng làm mã máy lớn hơn và stack trace/debugging có thể phức tạp hơn.

### 9.3. Frame pointer omission

Compiler có thể không dùng frame pointer riêng nếu có thể truy cập dữ liệu bằng SP hoặc metadata unwind khác. Điều này giải phóng một thanh ghi và có thể cải thiện tối ưu. Nhưng công cụ gỡ lỗi/profiling cần thông tin unwind phù hợp để tái dựng call stack đáng tin cậy.

| Tối ưu | Ảnh hưởng có thể thấy |
|---|---|
| **Tail call optimization** | Tái sử dụng frame, giảm độ sâu call stack |
| **Inlining** | Không còn frame vật lý riêng cho hàm được inline |
| **Register allocation** | Local/parameter nằm trong thanh ghi thay vì stack |
| **Spill/reload** | Một số giá trị được ghi tạm ra stack khi thiếu thanh ghi |
| **Frame pointer omission** | Không có chuỗi FP truyền thống để lần ngược frame |
| **Dead code elimination** | Local hoặc thao tác không còn cần có thể biến mất |

Do vậy, call stack hiển thị trong debugger có thể là **stack logic được tái dựng**, không phải bản sao một-một của các frame vật lý luôn tồn tại trong bộ nhớ.

## 10. Stack overflow và bảo vệ stack

### 10.1. Nguyên nhân stack overflow

Stack có dung lượng hữu hạn. Có thể vượt giới hạn khi:

- Đệ quy quá sâu hoặc không có điều kiện dừng.
- Hàm tạo mảng cục bộ hoặc vùng dữ liệu stack quá lớn.
- Chuỗi lời gọi sâu, mỗi frame sử dụng nhiều stack.
- Nhiều thread được tạo với tổng stack reservation/commit quá lớn, gây áp lực địa chỉ ảo hoặc bộ nhớ.
- Coroutine/fiber stack nhỏ nhưng có call chain sâu.

Stack overflow có thể biểu hiện thành lỗi runtime, exception, signal hoặc process bị kết thúc. Hành vi cụ thể phụ thuộc OS, runtime và cách stack được cấp phát/guard.

### 10.2. Guard page và stack probing

Một số OS/runtime đặt **guard page** hoặc cơ chế phát hiện vượt ranh giới stack. Khi truy cập vượt qua vùng được cấp, hệ thống có thể phát hiện và báo lỗi thay vì âm thầm ghi đè vùng nhớ khác.

Với việc cấp phát stack lớn, compiler/runtime có thể dùng **stack probing**: chạm vào từng vùng trang theo quy tắc để bảo đảm guard mechanism hoạt động và phát hiện tràn theo cách an toàn hơn. Cơ chế này tùy ABI/compiler/OS.

### 10.3. Stack canary

Một số compiler có thể đặt **stack canary** trong frame để phát hiện một số kiểu ghi tràn qua vùng local và ghi đè dữ liệu điều khiển. Trước khi return, mã kiểm tra canary có bị thay đổi không. Đây là biện pháp giảm rủi ro, không bảo vệ mọi lỗi bộ nhớ và không thay thế kiểm tra biên hoặc thiết kế an toàn.

## 11. Unwinding: lần ngược call stack khi trả về hoặc gặp lỗi

### 11.1. Unwind là gì?

**Stack unwinding** là quá trình rời khỏi các frame đang hoạt động, thường khi hàm return, exception được ném, hoặc runtime cần phục hồi luồng điều khiển. Trong quá trình unwind, hệ thống có thể:

- Xác định frame hiện tại và frame tiếp theo.
- Khôi phục thanh ghi/trạng thái cần thiết.
- Chạy cleanup handler hoặc destructor theo quy tắc runtime.
- Tìm handler phù hợp cho exception.
- Tiếp tục tại điểm xử lý hoặc kết thúc luồng/process nếu không xử lý được.

Return thông thường có thể chỉ khôi phục frame hiện tại. Unwind do exception có thể bỏ qua nhiều frame và cần metadata để biết cách khôi phục trạng thái từng frame.

### 11.2. Unwind metadata

Với mã máy đã tối ưu, không phải lúc nào có thể lần frame bằng cách đọc một chuỗi frame pointer. Compiler có thể sinh **unwind metadata** mô tả cách phục hồi trạng thái tại các vùng lệnh. Các định dạng phổ biến gồm DWARF call frame information trên nhiều hệ Unix-like và unwind information trong định dạng PE/Windows.

Metadata này hỗ trợ debugger, profiler, exception runtime và crash reporter tái dựng call stack. Thiếu hoặc sai metadata có thể khiến stack trace không đầy đủ hoặc unwind thất bại, đặc biệt khi có tối ưu hóa.

### 11.3. Exception và cleanup

Một exception có thể bắt đầu từ frame sâu và được xử lý ở frame phía trên. Runtime lần ngược call stack, tìm handler tương thích và thực hiện cleanup theo hợp đồng của nền tảng.

~~~text
main()
  └── process()
        └── parse()
              └── decode()  ← phát sinh lỗi

Unwind:
    rời decode
    cleanup parse nếu cần
    tìm handler trong process
    nếu xử lý được: tiếp tục tại handler
~~~

Không phải mọi hệ thống đều dùng exception hoặc cleanup tự động. Một số runtime dùng error return, status code hoặc cancellation. Dù cơ chế khác nhau, việc kết thúc một lời gọi cần bảo đảm trạng thái và tài nguyên liên quan được xử lý đúng.

## 12. Call stack và các đơn vị thực thi khác nhau

### 12.1. Mỗi OS thread thường có stack riêng

Trong mô hình OS thread thông dụng, mỗi thread có stack riêng để giữ lời gọi đang hoạt động của thread đó. Hai thread cùng chạy một hàm có thể có hai chuỗi frame độc lập:

~~~mermaid
flowchart TD
    P["Process: shared code / heap / globals"]
    P --> T1["OS thread A"]
    P --> T2["OS thread B"]
    T1 --> S1["Call stack A<br/>main → handle → parse"]
    T2 --> S2["Call stack B<br/>main → worker → encode"]
~~~

Điều này giúp lời gọi ở thread A không ghi đè local của thread B. Nhưng nếu cả hai thread truy cập cùng global/heap object, vẫn cần synchronization.

### 12.2. Fiber/coroutine có thể dùng stack riêng hoặc continuation

Đơn vị runtime-managed có thể tổ chức trạng thái lời gọi theo hai hướng:

- **Stackful fiber/coroutine:** có stack riêng hoặc vùng stack được quản lý, có thể giữ call chain khi suspend.
- **Stackless coroutine/task:** compiler/runtime lưu state/continuation tại các điểm suspend; không nhất thiết giữ một stack lời gọi độc lập đầy đủ.

Khi task chuyển sang worker thread khác, runtime phải bảo toàn các local và trạng thái tiếp tục theo mô hình của nó. Vì thế **TLS của OS thread không tự động đi theo task**; runtime có thể cung cấp task-local context riêng.

### 12.3. Async stack trace có thể không giống call stack đồng bộ

Với chương trình bất đồng bộ, một hàm có thể khởi tạo task rồi return trước khi task hoàn tất. Sau đó task tiếp tục từ một callback/coroutine trên worker khác. Call stack vật lý ở thời điểm đó có thể không chứa caller ban đầu, dù về mặt logic có quan hệ async.

Runtime-aware debugger có thể tái dựng **async call chain** bằng metadata continuation/task, khác với việc lần ngược stack frame đồng bộ của một OS thread.

## 13. Ví dụ xuyên suốt: lời gọi lồng nhau và dữ liệu cục bộ

Giả sử chương trình xử lý một bản ghi:

~~~text
function handle_record(record):
    normalized = normalize(record)
    result = calculate_score(normalized)
    return format_result(result)

function calculate_score(value):
    subtotal = value.base + value.adjustment
    return subtotal * value.factor
~~~

Khi `handle_record` gọi `normalize`, frame của `handle_record` cần giữ trạng thái để tiếp tục sau khi `normalize` trả về. Khi gọi `calculate_score`, hàm này có tham số `value`, local `subtotal` và địa chỉ quay về tới vị trí gọi trong `handle_record`. Khi `calculate_score` hoàn tất, nó trả kết quả theo ABI; caller tiếp tục với `format_result`.

~~~mermaid
sequenceDiagram
    participant H as handle_record
    participant N as normalize
    participant C as calculate_score
    participant F as format_result
    H->>N: call normalize(record)
    N-->>H: return normalized
    H->>C: call calculate_score(normalized)
    C-->>H: return result
    H->>F: call format_result(result)
    F-->>H: return formatted
    H-->>H: return kết quả cho caller
~~~

### 13.1. Trạng thái nào thuộc mỗi lần gọi?

| Lời gọi | Tham số | Local/giá trị trung gian | Return address dẫn tới |
|---|---|---|---|
| `handle_record` | `record` | `normalized`, `result` nếu cần lưu | Caller của `handle_record` |
| `normalize` | `record` | Dữ liệu chuẩn hóa tạm | Vị trí sau call trong `handle_record` |
| `calculate_score` | `value` | `subtotal` | Vị trí sau call trong `handle_record` |
| `format_result` | `result` | Buffer/chuỗi định dạng nếu cần | Vị trí sau call trong `handle_record` |

Bảng mô tả **trạng thái logic**, không khẳng định mọi local đều được cấp slot stack. Compiler có thể giữ `result` trong thanh ghi, inline `normalize` hoặc `format_result`, hoặc tối ưu biểu thức để không tạo biến `subtotal` vật lý.

## 14. Quan sát call stack khi debug và profiling

Call stack giúp trả lời câu hỏi **luồng thực thi đã đi qua những lời gọi nào để tới vị trí hiện tại**.

### 14.1. Stack trace

Stack trace thường hiển thị chuỗi frame, tên hàm, địa chỉ và có thể kèm file/dòng mã nguồn. Khi crash, nó giúp xác định:

- Hàm nơi lỗi được phát hiện.
- Chuỗi caller dẫn đến hàm đó.
- Đường đi qua thư viện hoặc runtime.
- Thread nào gặp lỗi.
- Vị trí nào có thể đã làm hỏng stack hoặc trạng thái trước đó.

Stack trace không phải lúc nào cũng đầy đủ. Tối ưu inline, tail call, stripped symbols, thiếu unwind metadata, stack corruption hoặc async continuation có thể làm kết quả khác với cấu trúc mã nguồn.

### 14.2. Debugger và profiler

Debugger có thể hiển thị **backtrace/call stack**, chọn frame, xem tham số/local nếu còn thông tin, và chuyển giữa các thread. Profiler có thể lấy mẫu PC và unwind để xác định hàm nào tiêu tốn CPU.

Khi biến bị báo `optimized out`, không nhất thiết debugger bị lỗi; compiler có thể đã loại bỏ biến hoặc không giữ nó ở vị trí có thể truy xuất. Khi frame không xuất hiện, có thể hàm đã được inline hoặc tail-call optimized.

### 14.3. Khi nào stack trace không đáng tin?

- Stack pointer hoặc return address đã bị ghi đè bởi lỗi bộ nhớ.
- Unwind metadata không có, không khớp binary hoặc bị strip ngoài dự kiến.
- Mã được JIT sinh ra nhưng công cụ chưa nhận metadata tương ứng.
- Stack frame đã được tối ưu hoặc inline.
- Task đã suspend/resume và call chain logic không còn tương ứng một stack vật lý.

Khi điều tra, nên kết hợp stack trace với symbol phù hợp, debug metadata, log, crash dump, thread state và thông tin build chính xác.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mọi hàm đều có một frame giống nhau.” | Layout phụ thuộc ISA, ABI, compiler và tối ưu hóa; một số hàm không cần frame stack riêng. |
| “Return address luôn nằm trên stack.” | Có kiến trúc dùng link register hoặc cơ chế khác; thông tin quay về phải được bảo toàn nhưng không nhất thiết trên stack. |
| “Frame pointer luôn tồn tại.” | Compiler có thể bỏ FP và dùng SP hoặc unwind metadata. |
| “Mọi local variable đều nằm trên stack.” | Local có thể nằm trong thanh ghi, bị tối ưu bỏ hoặc lưu ở vùng khác. |
| “Call stack chứa toàn bộ dữ liệu của hàm.” | Nó chỉ giữ trạng thái lời gọi cần thiết; heap/global/TLS và các vùng khác có vòng đời riêng. |
| “Mỗi lần gọi hàm đều phải cấp phát một frame mới.” | Inlining, tail call hoặc tối ưu khác có thể loại bỏ frame vật lý riêng. |
| “Stack overflow chỉ do đệ quy.” | Stack local lớn, call chain sâu, stack nhỏ hoặc nhiều frame cũng có thể gây tràn. |
| “Interrupt hay system call luôn tạo frame hàm thông thường.” | Kernel entry và interrupt frame tuân theo quy ước kiến trúc/OS riêng. |
| “Stack trace luôn phản ánh đúng cây hàm trong source.” | Tối ưu, async, JIT và thiếu metadata có thể làm stack trace khác cấu trúc nguồn. |
| “Local của coroutine luôn gắn với một OS thread.” | Trạng thái coroutine có thể được lưu trong continuation và tiếp tục trên worker khác. |

## 16. Tóm tắt cách một lời gọi được quản lý

~~~mermaid
flowchart TD
    A["Caller chuẩn bị arguments"] --> B["Call: chuyển tới callee"]
    B --> C["Bảo toàn return address / trạng thái"]
    C --> D["Thiết lập frame và local state nếu cần"]
    D --> E["Thực thi thân hàm"]
    E --> F["Chuẩn bị return value"]
    F --> G["Khôi phục thanh ghi / stack state"]
    G --> H["Return tới địa chỉ tiếp tục"]
    H --> I["Caller tiếp tục"]
~~~

Đây là chuỗi khái niệm. Một số bước được kết hợp hoặc tối ưu bỏ; cách truyền tham số, lưu return address và khôi phục stack do ISA/ABI và compiler quyết định.

Một lần gọi cần bảo toàn **địa chỉ quay về**, **tham số**, **dữ liệu cục bộ cần thiết** và **trạng thái mà caller/callee có trách nhiệm giữ**. Call stack là mô hình LIFO tự nhiên cho các lời gọi lồng nhau; stack frame biểu diễn trạng thái của từng lần gọi. Nhưng frame vật lý không phải lúc nào cũng tồn tại đầy đủ: register allocation, inlining, tail call và tối ưu hóa có thể thay đổi cách lưu.

Hiểu được call frame, return address và local data giúp giải thích cách CPU chuyển giữa các hàm, tại sao đệ quy dùng stack, vì sao stack overflow xảy ra, cách exception unwind và vì sao debugger cần metadata để tái dựng call stack. Đây là những cơ chế nền tảng của runtime phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
