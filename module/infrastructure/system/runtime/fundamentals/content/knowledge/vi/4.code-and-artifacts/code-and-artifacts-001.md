# Mã nguồn, biểu diễn trung gian, bytecode và mã máy

## 1. Vì sao một chương trình có nhiều dạng “mã”?

Một chương trình có thể được mô tả dưới dạng văn bản dễ đọc, chuyển thành một hoặc nhiều biểu diễn dành cho công cụ, đóng gói thành tệp để phân phối và cuối cùng được thực thi bằng các lệnh máy trên CPU. Những dạng thể hiện này cùng diễn tả hành vi của chương trình nhưng **khác nhau về mục đích, người hoặc thành phần xử lý, và mức độ gắn với nền tảng**.

Trong chương **Mã và tạo tác** của mô-đun **RUNTIME_FUNDAMENTALS**, ta tìm hiểu bốn khái niệm nền tảng: **mã nguồn (source code)**, **biểu diễn trung gian (intermediate representation, IR)**, **bytecode** và **mã máy (machine code)**. Đây là kiến thức về **runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình**. Một hệ thống có thể dùng một trong các dạng này, nhiều dạng kết hợp, hoặc một pipeline đặc biệt; không nên lấy cách vận hành của một ngôn ngữ riêng làm quy luật cho mọi phần mềm.

Một phân biệt quan trọng là **mã (code)** và **tạo tác (artifact)**:

- **Mã** là một dạng biểu diễn chỉ dẫn, thao tác hoặc logic của chương trình. Mã có thể xuất hiện dưới dạng ký tự, cấu trúc dữ liệu trong bộ nhớ hoặc chuỗi byte.
- **Tạo tác** là kết quả cụ thể của quá trình xây dựng, biên dịch, liên kết hoặc đóng gói: tệp mã nguồn, tệp đối tượng, executable, gói bytecode, thư viện, tài nguyên, bản đồ ký hiệu... Một tạo tác có thể chứa mã, dữ liệu hoặc cả hai.
- **Thực thi** là hoạt động làm cho các thao tác được biểu diễn tạo ra hành vi thực tế. CPU chỉ thực thi **lệnh máy của ISA mà CPU hỗ trợ**; khi hệ thống nói “chạy bytecode” hoặc “chạy mã nguồn”, luôn có phần mềm hoặc cơ chế thực thi cuối cùng sử dụng các lệnh máy trên phần cứng.

### Bảng nhìn nhanh

| Dạng | Mục tiêu chính | Người hoặc thành phần xử lý trực tiếp | Khả năng phụ thuộc nền tảng |
|---|---|---|---|
| **Mã nguồn** | Diễn đạt ý định và thuật toán, cho người phát triển và công cụ xử lý | Parser, compiler, interpreter, công cụ phân tích | Có thể độc lập hoặc phụ thuộc API, thư viện, môi trường |
| **IR** | Biểu diễn phù hợp để phân tích, tối ưu và chuyển đổi mã | Các bước trong compiler, optimizer, backend | Tùy thiết kế: có IR gần mã nguồn, có IR gần lệnh máy |
| **Bytecode** | Biểu diễn lệnh cho một máy ảo hoặc mô hình thực thi xác định | Interpreter, VM, JIT compiler hoặc AOT compiler tương thích | Thường trừu tượng hóa CPU, nhưng vẫn phụ thuộc đặc tả và runtime |
| **Mã máy** | Lệnh nhị phân được CPU hiểu trực tiếp | Nhân CPU hỗ trợ ISA đó | Gắn với ISA và các tính năng phần cứng; sản phẩm dùng mã máy còn chịu ràng buộc ABI/OS |

**Không có thứ tự bắt buộc** “source → IR → bytecode → machine code” cho mọi chương trình. Bytecode có thể là một dạng IR chuyên dùng, hoặc được biên dịch tiếp thành mã máy; một compiler cũng có thể sinh mã máy trực tiếp từ IR mà không tạo bytecode. Mối quan hệ này sẽ được phân tích ở từng phần.

## 2. Mã nguồn: dạng diễn đạt chương trình trước khi thực thi

### 2.1. Mã nguồn là gì?

**Mã nguồn** là nội dung dùng để mô tả logic hoặc hành vi của chương trình theo cú pháp của một ngôn ngữ lập trình, ngôn ngữ chuyên biệt hoặc dạng mô tả đầu vào khác. Mã nguồn thường là văn bản, dù có những môi trường lưu hoặc chỉnh sửa cấu trúc chương trình theo cách riêng. Ví dụ dưới đây là **giả mã độc lập ngôn ngữ**:

~~~text
function calculate_total(a, b):
    total = a + b
    return total
~~~

Ở dạng này, con người dễ nhận ra tên hàm, tham số và ý định cộng hai giá trị. Tuy nhiên, CPU không tự hiểu các từ “function”, “total” hay cú pháp thụt dòng; chúng cần được một công cụ hiểu và thực hiện, hoặc được chuyển sang dạng có thể thực thi.

Một tệp văn bản trong dự án chưa chắc là **mã nguồn thực thi**. Nó có thể chỉ là tài liệu, bản mẫu, cấu hình hoặc dữ liệu. Ngược lại, hệ thống có thể **sinh mã nguồn** từ mô tả cấp cao, và mã được sinh ra vẫn là mã nguồn đối với giai đoạn biên dịch tiếp theo. Cách một tệp được sử dụng trong pipeline quan trọng hơn phần mở rộng của tên tệp.

### 2.2. Những thông tin có thể tồn tại ở mã nguồn

Mã nguồn có thể chứa tên dễ hiểu, chú thích, cấu trúc module, thông tin kiểu, biểu thức cấp cao, cấu trúc xử lý lỗi hoặc các quy tắc miền nghiệp vụ. Khi chuyển đổi sang dạng thấp hơn, một số thông tin chỉ phục vụ việc đọc và xây dựng chương trình có thể bị lược bỏ hoặc biến đổi. Chẳng hạn, tên biến của lập trình viên có thể không tồn tại dưới dạng nguyên gốc trong executable đã tối ưu.

Điều này không có nghĩa công cụ biên dịch luôn loại bỏ mọi thông tin cấp cao. Nó có thể tạo thêm **debug symbols**, **source maps** hoặc metadata giúp ánh xạ mã đang chạy trở lại vị trí mã nguồn. Việc bảo toàn thông tin nào phụ thuộc công cụ và cấu hình build.

### 2.3. “Chạy mã nguồn” thực sự diễn ra thế nào?

Khi người dùng khởi chạy một tệp mã nguồn bằng một công cụ, có nhiều khả năng:

1. Công cụ **phân tích và thực hiện** từng phần hoặc từng cấu trúc của chương trình bằng một interpreter.
2. Công cụ **dịch sang IR/bytecode** rồi thực thi biểu diễn mới bằng interpreter hoặc VM.
3. Công cụ **biên dịch sang mã máy** trước khi bắt đầu phần việc chính, hoặc biên dịch những phần cần thiết trong quá trình chạy.
4. Công cụ **kết hợp** nhiều cách trên tùy từng đoạn mã.

Ngay cả ở trường hợp đầu tiên, CPU vẫn chạy các lệnh máy của **chính interpreter**, rồi interpreter hiện thực ngữ nghĩa của các cấu trúc trong mã nguồn. Vì vậy, “chạy trực tiếp mã nguồn” là cách nói ở **góc nhìn người dùng**, không có nghĩa CPU đọc ký tự văn bản và coi đó là lệnh máy.

## 3. IR: biểu diễn trung gian để phân tích và biến đổi chương trình

### 3.1. IR nằm ở đâu trong pipeline?

**Intermediate representation (IR)** là dạng diễn đạt chương trình mà compiler hoặc công cụ xử lý dùng giữa các bước chuyển đổi. Nhiều compiler không tối ưu trực tiếp trên ký tự mã nguồn và cũng chưa cần vội sinh lệnh máy. Chúng dùng IR để phản ánh các thao tác quan trọng theo cấu trúc thuận tiện hơn.

Ví dụ một phép cộng ở giả mã nguồn:

~~~text
total = a + b
~~~

Có thể được chuyển thành một dạng **IR giả định**:

~~~text
v1 = READ a
v2 = READ b
v3 = ADD_INTEGER v1, v2
WRITE total, v3
~~~

Đây **không phải cú pháp IR chuẩn** của một công cụ cụ thể. Nó chỉ minh họa việc tách biểu thức cấp cao thành các thao tác mà compiler dễ phân tích. Một compiler thực có thể chọn biểu diễn theo đồ thị, mã ba địa chỉ, SSA, cây biểu thức hoặc định dạng khác; nó cũng có thể không cần các bước READ/WRITE nếu giá trị đã nằm sẵn trong một dạng lưu trữ nội bộ.

### 3.2. IR được thiết kế để làm gì?

Tùy công cụ, IR giúp:

- **Chuẩn hóa** các cấu trúc khác nhau về một tập thao tác ít biến thể hơn.
- **Phân tích luồng điều khiển (control flow)**: nhánh điều kiện, vòng lặp, điểm bắt đầu và kết thúc.
- **Phân tích luồng dữ liệu (data flow)**: giá trị được tạo ở đâu, dùng ở đâu, liệu một phép tính có còn cần thiết.
- **Tối ưu hóa**: hằng hóa biểu thức, loại bỏ mã chết, đơn giản hóa nhánh, nội tuyến lời gọi hoặc tối ưu vòng lặp khi hợp lệ.
- **Tách phần frontend và backend**: frontend xử lý ngữ nghĩa đầu vào; backend chọn lệnh và quy ước cho kiến trúc đích.
- **Làm đầu vào cho các bước khác**: phân tích tĩnh, kiểm tra, đo lường, instrument chương trình hoặc sinh mã cho nhiều kiến trúc.

Ví dụ tối ưu trên IR giả định:

~~~text
Trước:
    v1 = MUL_INTEGER 6, 7
    v2 = ADD_INTEGER v1, 5
    RESULT v2

Sau khi gộp hằng (nếu ngữ nghĩa cho phép):
    RESULT 47
~~~

Đây là ví dụ về **constant folding**: tính trước một biểu thức khi các giá trị và quy tắc phép toán đã được xác định. Với những phép toán có tràn số, ngoại lệ hoặc hiệu ứng phụ, compiler phải giữ đúng ngữ nghĩa của hệ thống; không thể tùy tiện thay bất kỳ biểu thức nào bằng một con số.

### 3.3. IR cấp cao và IR cấp thấp

Không phải IR nào cũng có cùng độ trừu tượng:

| Đặc điểm | IR tương đối cấp cao | IR tương đối cấp thấp |
|---|---|---|
| Cấu trúc thường thấy | Hàm, nhánh, vòng lặp, kiểu hoặc thao tác miền nghiệp vụ | Phép toán đơn giản, load/store, thanh ghi ảo, lệnh gần ISA |
| Mục đích | Phân tích ngữ nghĩa và tối ưu ở mức chương trình | Chuẩn bị phân bổ thanh ghi, lựa chọn lệnh và sinh mã máy |
| Độ phụ thuộc đích | Có thể chưa gắn CPU cụ thể | Thường có nhiều thông tin về kiến trúc đích hơn |

Một pipeline có thể dùng nhiều tầng IR để hạ dần mức trừu tượng (**lowering**). Không phải mọi tầng đều được lưu ra tệp; nhiều IR chỉ tồn tại trong bộ nhớ của tiến trình compiler. Khi IR được tuần tự hóa (*serialize*) thành tệp, tệp đó trở thành **một tạo tác build** có thể dùng để lưu, chuyển giao hoặc kiểm tra.

### 3.4. IR có phải bytecode không?

**Không mặc nhiên.** “IR” nói về **vai trò trung gian** trong quá trình xử lý mã; “bytecode” thường nói về **một biểu diễn lệnh cụ thể** dành cho máy ảo hoặc công cụ thực thi tương thích. Một định dạng bytecode **có thể đồng thời là IR** nếu compiler dùng nó làm dạng trung gian. Nhưng nhiều IR dạng cây, đồ thị hay SSA không phải bytecode; ngược lại, một bytecode được phát hành như sản phẩm cuối cho VM có thể không phải dạng trung gian theo cách tổ chức của dự án.

Do đó, câu hỏi chính xác hơn là: **biểu diễn này được dùng để làm gì và ai có trách nhiệm xử lý nó?**

## 4. Bytecode: lệnh dành cho một mô hình thực thi ảo

### 4.1. Bytecode là gì?

**Bytecode** là một biểu diễn gồm các chỉ thị được mã hóa theo quy ước mà một **máy ảo (virtual machine, VM)**, interpreter hoặc compiler tiếp theo có thể hiểu. Tên “bytecode” bắt nguồn từ những mô hình lệnh được mã hóa bằng byte, nhưng độ dài lệnh và định dạng thực tế không nhất thiết là một byte cho mỗi lệnh.

Thay vì dùng các lệnh như “cộng thanh ghi x86-64”, bytecode có thể định nghĩa thao tác trừu tượng như “nạp hằng”, “đọc biến cục bộ”, “cộng hai số nguyên” hoặc “gọi hàm”. **Tập lệnh ảo** và định dạng của nó do một hệ thống bytecode xác định; CPU vật lý không tự động hiểu bộ lệnh đó.

### 4.2. Ví dụ bytecode dựa trên stack

Giả sử một máy ảo **giả định** có ngăn xếp toán hạng (*operand stack*) và các lệnh sau:

~~~text
LOAD_LOCAL a       ; đẩy giá trị biến a lên operand stack
LOAD_LOCAL b       ; đẩy giá trị biến b lên operand stack
ADD_INT            ; lấy hai phần tử trên cùng, cộng rồi đẩy kết quả
STORE_LOCAL total  ; lấy phần tử trên cùng, lưu vào total
~~~

Diễn biến có thể minh họa:

| Lệnh | Operand stack sau lệnh |
|---|---|
| Ban đầu | Rỗng |
| LOAD_LOCAL a | [a] |
| LOAD_LOCAL b | [a, b] |
| ADD_INT | [a + b] |
| STORE_LOCAL total | Rỗng; biến total nhận kết quả |

Đây là **mã lệnh minh họa, không thuộc một VM hay chuẩn bytecode cụ thể**. Khi máy ảo thực hiện ADD_INT, nó dùng các lệnh máy của chính runtime để lấy toán hạng, thực hiện phép cộng theo quy tắc ngôn ngữ/VM và lưu trạng thái mới.

Không phải bytecode nào cũng dùng operand stack. Một số máy ảo dùng **mô hình thanh ghi ảo (register-based VM)**: lệnh nêu trực tiếp vị trí nguồn và đích, ví dụ một lệnh giả định ADD_INT r3, r1, r2. Những “thanh ghi ảo” này **không nhất thiết là thanh ghi CPU vật lý**; interpreter hoặc JIT chịu trách nhiệm ánh xạ khi thực thi.

### 4.3. Các cách thực thi bytecode

| Cách | Điều xảy ra |
|---|---|
| **Thông dịch bytecode** | Interpreter/VM đọc từng lệnh hoặc nhóm lệnh ảo và thực hiện chúng bằng mã máy của interpreter |
| **JIT (just-in-time compilation)** | Khi chương trình đang chạy, runtime chuyển một phần bytecode/IR thành mã máy rồi thực thi mã đã tạo |
| **AOT (ahead-of-time compilation)** | Compiler chuyển bytecode thành mã máy trước khi đoạn chương trình tương ứng được chạy |
| **Kết hợp** | Runtime bắt đầu bằng thông dịch, chuyển các đoạn hay dùng sang JIT hoặc sử dụng những phần đã AOT compile |

Điểm cần nhớ: bytecode **không đồng nghĩa với thông dịch**. Nó là **dạng biểu diễn**; thông dịch, JIT và AOT là **cách xử lý biểu diễn đó và thời điểm chuyển đổi**.

### 4.4. Bytecode có di động không?

Một định dạng bytecode được định nghĩa độc lập với ISA có thể giúp cùng một tạo tác chạy trên nhiều thiết bị **nếu** mỗi thiết bị có runtime tương thích. Tính di động này đến từ **đặc tả bytecode và cách runtime hiện thực nó trên từng nền tảng**, chứ không phải từ bản thân phần mở rộng tệp.

Khả năng chạy còn phụ thuộc:

- Phiên bản bytecode và bộ lệnh mà VM hỗ trợ.
- Những thư viện, API hệ thống, quyền và tài nguyên chương trình cần.
- Khả năng tương thích khi bytecode tham chiếu đến thư viện có mã bản địa.
- Các giả định của chương trình về hệ điều hành, kiến trúc dữ liệu hoặc môi trường.

Một bytecode chỉ được định nghĩa cho **một VM nội bộ** có thể không dùng được trên VM khác, dù cả hai đều được gọi là “máy ảo”. “Portable” phải luôn đi kèm câu hỏi: **di động giữa những môi trường tương thích nào?**

## 5. Mã máy: lệnh mà CPU hiểu theo ISA

### 5.1. Mã máy có đặc điểm gì?

**Machine code** là chuỗi lệnh nhị phân được mã hóa theo **instruction set architecture (ISA)**. Các ISA như x86-64, AArch64 và RISC-V quy định tập lệnh, thanh ghi kiến trúc và ngữ nghĩa thực thi mà bộ xử lý tương ứng hỗ trợ.

Ví dụ để minh họa cùng một phép cộng số nguyên có thể có cú pháp assembly khác nhau:

~~~asm
; x86-64, cú pháp Intel: cộng ebx vào eax, kết quả nằm ở eax
add eax, ebx

; AArch64: lấy x1 + x2 rồi ghi kết quả vào x0
add x0, x1, x2
~~~

Hai dòng trên là ví dụ **assembly riêng lẻ** cho hai ISA, không phải một chương trình hoàn chỉnh. **Assembly** là dạng ký hiệu con người đọc được cho lệnh máy; **mã máy** là cách lệnh đó thực sự được mã hóa thành byte. Công cụ assembler có thể chuyển assembly thành mã máy tương ứng. Sự khác biệt giữa hai ISA không chỉ nằm ở cách đặt tên thanh ghi mà còn ở **mã lệnh, cách mã hóa và các quy tắc kiến trúc**.

### 5.2. Mã máy đã đủ để chạy một chương trình chưa?

Một đoạn byte có chứa lệnh CPU hợp lệ **chưa chắc là tệp chương trình có thể khởi chạy**. Hệ điều hành thường cần thông tin đóng gói: các vùng mã và dữ liệu, điểm bắt đầu, quyền truy cập, thông tin liên kết, thư viện phụ thuộc và định dạng mà loader nhận ra.

Phân biệt:

| Tạo tác | Mô tả | Có thể khởi chạy trực tiếp? |
|---|---|---|
| **Object file** | Chứa mã máy, dữ liệu, ký hiệu và thông tin phục vụ liên kết; thường chưa giải quyết hết tham chiếu | Thông thường **chưa** |
| **Executable** | Được đóng gói để loader trong môi trường đích có thể nạp và bắt đầu chạy | **Có thể**, nếu đúng định dạng/ISA/ABI và đủ phụ thuộc |
| **Shared library** | Mã/dữ liệu dùng chung, được liên kết hoặc nạp bởi chương trình khác | Thông thường **không** được khởi chạy như ứng dụng độc lập |
| **Raw machine code** | Các byte lệnh máy, chưa kèm cấu trúc executable | Không thể mặc định đưa cho OS loader để chạy |

Những định dạng thường gặp là **ELF** trên nhiều hệ thống Unix/Linux, **PE/COFF** trên Windows và **Mach-O** trên hệ sinh thái Apple. Cùng ISA **không bảo đảm** binary dùng được trên mọi hệ điều hành: ngoài kiến trúc CPU, tạo tác còn phụ thuộc **ABI**, thư viện, giao diện OS và cơ chế nạp.

**ABI (application binary interface)** quy định những giao ước nhị phân quan trọng như cách truyền tham số khi gọi hàm, quy tắc giữ thanh ghi, bố trí dữ liệu và các quy ước liên kết. Nếu hai phần mã dùng ISA giống nhau nhưng khác ABI không tương thích, việc gọi qua lại có thể sai dù CPU đều hiểu lệnh.

### 5.3. Mã máy được tạo vào thời điểm nào?

- **AOT:** được compiler/assembler tạo trước khi phần mã cần chạy. Tạo phẩm có thể được lưu vào object, executable hoặc shared library.
- **JIT:** được sinh khi chương trình đang chạy, thường đưa vào vùng nhớ thực thi đã được quản lý và cấp quyền phù hợp.
- **Mã máy của interpreter/VM:** cũng được tạo trước hoặc JIT tùy cách phân phối chính runtime; nó thực hiện ngữ nghĩa của mã nguồn/bytecode ứng dụng.

“Native code” mô tả **mã máy dành cho môi trường phần cứng đích**; nó không xác định duy nhất thời điểm sinh mã. Mã do JIT tạo cũng có thể là native machine code.

## 6. So sánh bốn dạng trên cùng một phép tính

Ta xét ý định chung: **lấy hai số nguyên, cộng và lưu kết quả**. Dưới đây là bốn cách nhìn về cùng tác vụ, được đơn giản hóa để làm rõ vai trò:

### Bước 1 — Mã nguồn (giả mã)

~~~text
total = a + b
~~~

Ở mức này, chương trình nói **muốn tính gì**, chưa mô tả CPU nào, thanh ghi nào hay trình tự mã hóa nhị phân nào.

### Bước 2 — Một IR giả định

~~~text
v0 = GET_VALUE a
v1 = GET_VALUE b
v2 = ADD_INT v0, v1
SET_VALUE total, v2
~~~

IR biểu diễn luồng giá trị thành các bước dễ phân tích. Compiler có thể tối ưu, thay đổi hoặc xóa một số bước khi chứng minh được ngữ nghĩa vẫn giữ nguyên.

### Bước 3 — Một bytecode giả định cho stack VM

~~~text
LOAD_LOCAL a
LOAD_LOCAL b
ADD_INT
STORE_LOCAL total
~~~

VM có thể **thông dịch** các chỉ thị này, hoặc một compiler khác có thể chuyển chúng thành mã máy. Lệnh ADD_INT là **lệnh ảo** của ví dụ, chưa phải một opcode CPU cụ thể.

### Bước 4 — Giả assembly gần mã máy

~~~asm
LOAD  R1, [a]
LOAD  R2, [b]
ADD   R3, R1, R2
STORE [total], R3
~~~

Các ký hiệu LOAD, STORE, R1–R3 trong đoạn này là **giả assembly**; cú pháp không phải hợp lệ chung trên mọi CPU. Trình biên dịch sinh mã máy thật phải chọn các lệnh, thanh ghi và quy ước theo **ISA/ABI đích**. Mỗi lệnh được mã hóa thành byte mà CPU phù hợp có thể hiểu.

**Cảnh báo về ví dụ:** bốn đoạn chỉ có **cùng ý định cấp cao**, không chứng minh mọi phép cộng trong mọi hệ thống có đúng các bước này. Bộ tối ưu có thể giữ toàn bộ giá trị trong thanh ghi, tính trước một kết quả hằng hoặc loại bỏ việc ghi vào bộ nhớ. Ngoài ra, ngữ nghĩa tràn số, kiểu dữ liệu và hiệu ứng phụ phải được giữ theo hợp đồng của ngôn ngữ/runtime.

### Điều gì được giữ và điều gì biến đổi?

| Thuộc tính | Mã nguồn | IR | Bytecode | Mã máy |
|---|---|---|---|---|
| Tên biến dễ hiểu | Thường có | Có thể còn hoặc được thay bằng tên tạm | Có thể là index/slot hoặc metadata | Không buộc phải còn |
| Cấu trúc biểu thức cấp cao | Có | Có thể được hạ thành thao tác nhỏ hơn | Phụ thuộc bộ lệnh ảo | Thường thành các lệnh cụ thể |
| CPU đích | Có thể chưa xác định | Có thể chưa hoặc đã xác định phần nào | Thường theo VM; có ngoại lệ | Phải phù hợp ISA |
| Khả năng CPU thực thi trực tiếp | Không | Không theo nghĩa IR thông thường | Không, trừ trường hợp có phần cứng hỗ trợ riêng | Có, nếu CPU hỗ trợ ISA và điều kiện chạy phù hợp |
| Nhu cầu xử lý tiếp | Parser/compiler/interpreter | Optimizer/backend/interpreter tùy hệ thống | Interpreter/JIT/AOT/VM | Nạp, ánh xạ, quản lý runtime, rồi thực thi |

## 7. Những pipeline thực thi phổ biến

Mô hình dưới đây nhấn mạnh **các đường đi có thể lựa chọn**:

~~~mermaid
flowchart TB
    S["Mã nguồn"] --> C["Frontend: phân tích, chuyển đổi"]
    C --> IR["IR (có thể có nhiều tầng)"]
    IR --> AOT["AOT backend"]
    AOT --> OBJ["Object / executable native"]
    OBJ --> OS["OS loader"]
    OS --> CPU["CPU thực thi mã máy"]

    C --> BC["Bytecode của VM"]
    BC --> INT["Interpreter / VM"]
    INT --> CPU
    BC --> JIT["JIT: sinh mã máy khi chạy"]
    JIT --> CPU
    BC --> AOTBC["AOT: chuyển bytecode thành mã máy trước khi chạy"]
    AOTBC --> OBJ
~~~

Đây là sơ đồ **minh họa các khả năng**, không khẳng định mỗi phần mềm sử dụng tất cả các nút. Một trình thông dịch có thể đọc mã nguồn trực tiếp, một backend có thể sinh mã máy không qua bytecode, một VM có thể thực thi mã trong môi trường không dùng OS loader theo cách được vẽ và một hệ thống có thể dùng cả AOT lẫn JIT.

### 7.1. Pipeline AOT tạo native executable

~~~text
Source → Parser/Compiler → IR (nếu có) → Machine code/Object
                                             ↓
                                         Linker
                                             ↓
                                       Executable
                                             ↓
                                      OS loader → CPU
~~~

Trọng tâm là **công việc tạo mã máy đã hoàn thành trước khi chạy**. Khi khởi chạy, OS loader cùng các thành phần runtime chuẩn bị không gian địa chỉ, thư viện và tài nguyên. AOT không đồng nghĩa không cần runtime.

### 7.2. Pipeline thông dịch trực tiếp hoặc thông qua bytecode

~~~text
Source ──→ Interpreter ───────────────┐
                                     ├──→ Mã máy của interpreter chạy trên CPU
Source → Compiler → Bytecode → VM ───┘
~~~

Ở dạng này, interpreter/VM giữ trách nhiệm “đọc một thao tác trừu tượng và hiện thực nó bằng các lệnh máy của chính runtime”. CPU không đọc bytecode như lệnh phần cứng của nó.

### 7.3. Pipeline JIT

~~~text
Source / IR / Bytecode
          ↓
     Runtime/JIT
          ↓
Mã máy được sinh khi đang chạy
          ↓
         CPU
~~~

JIT có thể chuyên biệt hóa hoặc tối ưu các đoạn thường xuyên sử dụng dựa trên dữ liệu quan sát trong lúc chạy, đổi lại phải trả chi phí sinh mã và quản lý mã. Không phải mọi hệ thống JIT đều phải bắt đầu bằng bytecode, và cũng không phải runtime nào có JIT đều biên dịch tất cả đoạn mã.

### 7.4. Một hệ thống có thể chứa nhiều dạng cùng lúc

Một ứng dụng có thể được phân phối bằng **bytecode**, dùng **native library** cho I/O, chạy **interpreter** lúc khởi động, rồi **JIT** những hàm sử dụng nhiều lần. Trong cùng tiến trình có thể đồng thời tồn tại bytecode, IR nội bộ, mã máy trong shared library, mã máy do JIT sinh ra, cùng các dữ liệu và metadata.

Vì vậy, câu hỏi “ứng dụng chạy bằng dạng mã gì?” cần được cụ thể hóa thành **“thành phần nào, ở giai đoạn nào, được biểu diễn và thực thi bằng dạng gì?”**

## 8. Tệp, module và tạo tác: mã được đóng gói ra sao?

Một sản phẩm phần mềm không chỉ chứa chuỗi lệnh. Giai đoạn xây dựng có thể sinh nhiều **tạo tác** có vai trò khác nhau:

| Tạo tác | Có thể chứa | Mục đích thường gặp |
|---|---|---|
| **Tệp mã nguồn** | Văn bản lập trình, chú thích, khai báo | Chỉnh sửa, review, đầu vào của compiler/interpreter |
| **Tệp IR/bitcode được lưu** | Biểu diễn nội bộ đã serialize và metadata | Tối ưu liên bước, truyền giữa công cụ hoặc biên dịch tiếp |
| **Tệp bytecode** | Chỉ thị VM, bảng hằng, metadata, chỉ số ký hiệu | Phân phối hoặc nạp vào VM, kiểm tra/biên dịch tiếp |
| **Object file** | Mã máy, dữ liệu, ký hiệu, relocation | Đầu vào cho linker |
| **Static library/archive** | Nhiều object file hoặc đơn vị liên kết | Tái sử dụng mã ở giai đoạn liên kết |
| **Shared library** | Mã/dữ liệu bản địa cùng thông tin xuất nhập ký hiệu | Dùng chung hoặc nạp động lúc chạy |
| **Executable** | Mã máy, metadata loader, thông tin thư viện phụ thuộc | Tệp đầu vào cho quá trình nạp/khởi chạy |
| **Debug symbols / source maps** | Liên hệ địa chỉ/lệnh với tên hàm, dòng mã nguồn | Gỡ lỗi, phân tích stack trace, profiling |
| **Package/archive triển khai** | Binary, bytecode, manifest, thư viện, tài nguyên | Cài đặt, phân phối hoặc chạy ứng dụng |

**Phần mở rộng tệp không quyết định bản chất tạo tác.** Hai tệp có cùng phần mở rộng vẫn có thể thuộc kiến trúc, phiên bản định dạng hoặc môi trường khác nhau. Khi cần xác minh, công cụ phù hợp phải đọc **header, cấu trúc và metadata thực tế** của tệp.

### 8.1. Module và thư viện không đồng nhất với một dạng mã

“Module” có thể là cách chia mã nguồn thành các phần, đơn vị quản lý/nhập tên trong một runtime hoặc đơn vị tạo tác có định dạng cụ thể. “Thư viện” có thể là tập mã nguồn, bytecode, object file hoặc mã máy đã liên kết. **Tên gọi về cấu trúc phần mềm** và **dạng biểu diễn mã** là hai chiều phân loại khác nhau.

Ví dụ, thư viện cùng cung cấp chức năng mã hóa dữ liệu có thể được phát hành dưới dạng **mã nguồn**, **static library** hoặc **shared library**, tùy nền tảng và mô hình triển khai. Không nên đồng nhất “thư viện” với một file thực thi duy nhất.

### 8.2. Linker làm gì với object file?

Khi mã máy đã được sinh thành object file, nhiều địa chỉ tham chiếu có thể **chưa được xác định hoàn toàn**. Linker kết hợp các đơn vị, giải quyết ký hiệu và thực hiện hoặc chuẩn bị các hiệu chỉnh vị trí (**relocation**). Một phần công việc liên kết động có thể được hoàn tất bởi loader/dynamic linker khi chạy.

Điều này giải thích tại sao **có mã máy rồi vẫn chưa chắc có executable**. Bên cạnh byte lệnh, hệ thống còn cần cấu trúc tệp thích hợp và những quan hệ phụ thuộc đã được xử lý theo cơ chế của nền tảng.

## 9. Từ tạo tác đến runtime: chính xác ai thực thi điều gì?

Giả sử người dùng khởi chạy một ứng dụng. Hãy tách các lớp:

1. **Công cụ khởi chạy/OS loader** tiếp nhận tạo tác tương thích, chuẩn bị không gian địa chỉ, vùng mã và dữ liệu, thư viện, stack, quyền truy cập và trạng thái ban đầu.
2. Nếu tạo tác chứa **native executable**, CPU sẽ thực thi mã máy được ánh xạ, cùng các lệnh máy của thư viện và hệ điều hành khi cần.
3. Nếu tạo tác là **bytecode hoặc mã nguồn dành cho runtime**, một executable khác thường được khởi chạy trước để hiện thực interpreter/VM. CPU thực thi mã máy của interpreter/VM; chương trình ứng dụng được diễn giải hoặc biên dịch tiếp theo mô hình runtime đó.
4. Nếu runtime có **JIT**, mã máy mới có thể được sinh và bố trí trong vùng nhớ phù hợp để CPU thực thi; nó đồng thời chịu các quy tắc bảo vệ bộ nhớ và quản lý vòng đời mã.
5. Trong mọi trường hợp, chương trình vẫn cần tài nguyên khi chạy: **CPU, thanh ghi, RAM/cache, I/O, luồng/tiến trình** và các cơ chế quản lý bộ nhớ, lỗi, đồng bộ tùy hệ thống.

Nạp một tệp tạo tác vào RAM không tự biến mọi byte của nó thành “lệnh đang chạy”. File có thể chứa **header, mã, dữ liệu, metadata hoặc thông tin debug**. Chỉ những vùng mã hợp lệ, được thực thi theo cơ chế của CPU/runtime tương ứng, mới là đường đi thực hiện lệnh.

### Mã máy có được bảo đảm an toàn hoặc đúng đắn?

Không. CPU hiểu được lệnh máy **không có nghĩa** chương trình không có bug, không truy cập tài nguyên trái phép hoặc không vi phạm điều kiện môi trường. Quyền truy cập, bảo vệ bộ nhớ, cô lập tiến trình và các kiểm tra runtime vẫn cần được áp dụng.

Tương tự, bytecode **không tự động an toàn** chỉ vì dùng VM. Một số VM có bước kiểm tra tính hợp lệ của bytecode (*bytecode verification*), mô hình quản lý bộ nhớ và sandbox, nhưng **khả năng an toàn phụ thuộc vào đặc tả, triển khai và quyền được cấp**. Một VM vẫn có thể gọi mã bản địa hoặc truy cập I/O nếu nền tảng cho phép.

## 10. Khả năng di động, tương thích và hiệu năng

### 10.1. Di động của biểu diễn không đồng nghĩa di động của ứng dụng

| Điều muốn di chuyển | Điều kiện đáng kiểm tra |
|---|---|
| **Mã nguồn** sang hệ khác | Ngôn ngữ/công cụ, thư viện, API, giả định về dữ liệu và OS có hỗ trợ không? |
| **IR** sang compiler khác | IR có định dạng được hỗ trợ, phiên bản và ngữ nghĩa tương thích không? |
| **Bytecode** sang VM khác | VM có hiểu định dạng, phiên bản, lệnh và thư viện mà bytecode yêu cầu không? |
| **Mã máy** sang máy khác | ISA và phần mở rộng CPU tương thích không? Nếu là executable, ABI, OS, loader và thư viện có phù hợp không? |

Ví dụ, cùng là executable **x86-64**, một bản build cho Windows vẫn có thể không chạy trực tiếp trên Linux vì khác **định dạng executable, ABI, API và loader**. Cùng là bytecode “độc lập CPU”, một file chỉ chạy trên những VM thực hiện đúng đặc tả và phiên bản tương thích.

### 10.2. Dạng mã có quyết định chương trình nhanh hay chậm?

**Không thể suy trực tiếp chỉ từ tên dạng mã.** Một số xu hướng có thể xuất hiện:

- **Mã máy AOT** có thể giảm công việc biên dịch lúc khởi động nhưng vẫn chịu chi phí cấp phát, I/O, tương tác hệ điều hành và giới hạn của phần cứng.
- **Interpreter** phải thực hiện thêm thao tác điều phối ngữ nghĩa của lệnh trừu tượng; đổi lại có thể đơn giản hóa khả năng khởi động và hỗ trợ tính năng động.
- **JIT** có thể tận dụng số liệu thực tế và tối ưu các đoạn nóng; đổi lại tiêu tốn thời gian và bộ nhớ để sinh, lưu và quản lý mã máy.
- **Bytecode/IR** có thể được tối ưu mạnh hoặc kém tùy công cụ. Việc “có bytecode” tự nó không chỉ ra liệu CPU thực thi được ít lệnh hơn hay không.

Một ứng dụng cũng có thể bị giới hạn bởi **mạng, đĩa, bộ nhớ, khóa đồng bộ hoặc thuật toán**, không phải cơ chế xử lý mã. Khi so sánh, phải đo đúng **workload**, phiên bản runtime, điều kiện khởi động, thời gian chạy, mức bộ nhớ và phần cứng.

## 11. Nhận diện dạng mã trong thực tế

Hãy phân tích ba tình huống, đều **không phụ thuộc một ngôn ngữ lập trình cụ thể**.

### Tình huống A — Compiler phát hành executable cho hai kiến trúc

Một sản phẩm được phát triển từ cùng logic nguồn, rồi build hai phiên bản: cho **Linux x86-64** và **Linux AArch64**.

~~~mermaid
flowchart TD
    S["Mã nguồn ứng dụng"] --> C["Compiler + IR + tối ưu"]
    C --> X["Sinh object/machine code x86-64"]
    C --> A["Sinh object/machine code AArch64"]
    X --> LX["Link executable ELF x86-64"]
    A --> LA["Link executable ELF AArch64"]
    LX --> RX["Linux x86-64 loader + CPU"]
    LA --> RA["Linux ARM64 loader + CPU"]
~~~

Đây là ví dụ **AOT sinh mã máy**. Hai executable có thể thực hiện cùng logic nhưng **chứa các lệnh máy khác nhau**. Nếu build phát sinh thêm các tệp object hoặc debug symbols, chúng cũng là tạo tác của sản phẩm, nhưng không nhất thiết được người dùng khởi chạy trực tiếp.

### Tình huống B — Phân phối bytecode cho một VM

Một hệ thống chuyển mã nguồn thành bytecode, sau đó phát hành bytecode và yêu cầu máy đích cài runtime tương thích.

~~~text
Nguồn → Compiler → Bytecode package
                         |
                         v
                VM trên từng nền tảng
                         |
              Interpreter / JIT / AOT
                         |
                  Mã máy → CPU
~~~

Bytecode được tái sử dụng giữa các môi trường khi **runtime hỗ trợ cùng đặc tả**. Nhưng một phụ thuộc native không tương thích hoặc một API hệ thống không tồn tại vẫn có thể khiến ứng dụng không chạy.

### Tình huống C — Chương trình được mô tả là “chạy từ source”

Người dùng thực hiện một lệnh chạy tệp nguồn và nhận kết quả ngay. Điều quan sát được **chưa đủ** để xác định hệ thống:

- Đọc và thông dịch trực tiếp mã nguồn.
- Biên dịch mã nguồn sang bytecode rồi thông dịch.
- Biên dịch hoặc JIT mã nguồn/IR thành mã máy ngay trong quá trình chạy.

Cần quan sát tài liệu kỹ thuật hoặc cách công cụ thực hiện để kết luận. Tên của lệnh chạy, đuôi tệp và trải nghiệm “không cần build thủ công” **không chứng minh** nền tảng không có bước biên dịch.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mã nguồn là thứ CPU đọc để thực thi.” | CPU đọc **lệnh máy** của ISA; mã nguồn cần interpreter/compiler hoặc cơ chế chuyển đổi phù hợp. |
| “IR và bytecode là cùng một thứ.” | Bytecode **có thể** là một loại IR, nhưng nhiều IR không phải bytecode và bytecode có thể là tạo phẩm phân phối. |
| “Bytecode luôn được thông dịch.” | Bytecode có thể được thông dịch, JIT compile hoặc AOT compile. |
| “Bytecode luôn di động và an toàn.” | Tính di động/an toàn phụ thuộc đặc tả VM, phiên bản, thư viện, quyền và triển khai. |
| “Mã máy là một định dạng duy nhất trên mọi CPU.” | Mã máy gắn với ISA cụ thể; x86-64 và AArch64 có tập lệnh và mã hóa khác nhau. |
| “Assembly là đúng chuỗi byte chạy trên CPU.” | Assembly là **dạng ký hiệu**; assembler chuyển các chỉ thị phù hợp thành mã máy. |
| “Có mã máy trong object file là chạy được ngay.” | Linker/loader và cấu trúc executable cùng các phụ thuộc có thể vẫn cần được xử lý. |
| “Mã máy luôn được tạo trước khi chạy.” | JIT có thể tạo mã máy trong thời gian chạy. |
| “Có executable native thì không cần runtime.” | Chương trình vẫn cần loader, OS hoặc các dịch vụ/runtime library tùy cách xây dựng. |
| “Decompile binary sẽ thu lại chính xác mã nguồn ban đầu.” | Có thể tái dựng một biểu diễn gần ý nghĩa, nhưng cấu trúc, tên, chú thích và nhiều lựa chọn gốc thường đã mất. |
| “Phần mở rộng file đủ để xác định CPU đích.” | Cần kiểm tra header, định dạng tệp, metadata, ABI, ISA và các phụ thuộc. |

## 13. Cách đặt câu hỏi để hiểu bất kỳ hệ thống thực thi nào

Khi gặp một hệ thống phần mềm mới, thay vì chỉ hỏi “nó là compiled hay interpreted”, hãy lần lượt xác định:

1. **Đầu vào của công cụ là gì?** Mã nguồn, IR, bytecode, một mô hình khai báo hay một tạo tác đã build?
2. **Có những bước chuyển đổi nào?** Parser, optimizer, compiler, assembler, linker, serializer hoặc bước nạp của VM?
3. **Mỗi bước tạo ra dạng mã gì?** IR trong bộ nhớ, file bytecode, object file, mã máy trong executable hay mã máy JIT?
4. **Dạng nào được phân phối?** Có cần gửi mã nguồn, VM, thư viện hay tạo tác riêng cho từng nền tảng không?
5. **Ai thực thi các chỉ thị?** CPU trực tiếp chạy mã máy ứng dụng, hay đang chạy mã máy của interpreter/VM để xử lý chỉ thị trừu tượng?
6. **Khi nào mã máy được tạo?** Trước khi triển khai, khi khởi động hay sau khi runtime quan sát hoạt động?
7. **Điều kiện tương thích nào phải đáp ứng?** ISA, ABI, OS, phiên bản bytecode, VM, API, thư viện, quyền và tài nguyên?

Những câu hỏi này tách bạch **biểu diễn của chương trình**, **quy trình tạo tác** và **cơ chế thực thi runtime**.

## 14. Kết nối lại bức tranh tổng thể

**Mã nguồn** diễn đạt logic theo quy ước thuận tiện cho con người và công cụ. **IR** tạo môi trường cho compiler phân tích, tối ưu và chuyển đổi. **Bytecode** định nghĩa những chỉ thị mà máy ảo hoặc một bước biên dịch tiếp theo có thể xử lý. **Mã máy** là những lệnh nhị phân mà CPU hỗ trợ ISA tương ứng có thể thực thi.

Điểm liên kết quan trọng là: **mỗi tên gọi chỉ mô tả một loại biểu diễn, không tự quyết định toàn bộ đường đi đến CPU**. Một chương trình có thể qua nhiều IR, có thể không tạo bytecode, có thể phát hành mã máy AOT hoặc tạo mã máy bằng JIT trong lúc chạy. Tạo tác phân phối có thể chứa mã, metadata và dữ liệu; hệ điều hành và runtime vẫn cần nạp, cấp phát tài nguyên, liên kết các phụ thuộc và điều phối thực thi.

Hiểu được các ranh giới đó giúp đọc đúng kiến trúc phần mềm, giải thích vì sao một tạo tác không tương thích môi trường đích, phân biệt build time với run time và lựa chọn cách triển khai mà không phụ thuộc vào tên của một ngôn ngữ lập trình cụ thể.
