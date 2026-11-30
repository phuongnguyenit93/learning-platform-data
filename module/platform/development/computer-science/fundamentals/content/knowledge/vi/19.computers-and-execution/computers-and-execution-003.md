# Lệnh máy, tập lệnh và vai trò của hợp ngữ

Khi viết `total = a + b`, lập trình viên đang mô tả một phép tính ở mức ngôn ngữ bậc cao. Bộ xử lý không “hiểu” trực tiếp cú pháp Python, C hay Java của đoạn mã ấy theo nghĩa thông thường. Để chương trình hoạt động trên phần cứng, phải có một **cơ chế thực thi**: dịch sang mã máy, thông dịch, biên dịch tức thời hoặc kết hợp các cách đó. Ở tầng gần giao diện phần cứng, chương trình được mô tả bằng các **lệnh máy** mà một kiến trúc bộ xử lý định nghĩa.

Ví dụ, một phép cộng có thể cần đưa toán hạng vào thanh ghi, thực hiện phép cộng rồi ghi kết quả về nơi cần lưu. Nhưng **không phải mọi ngôn ngữ đều biên dịch cùng cách**, và thậm chí cùng một chương trình có thể tạo mã máy khác nhau theo kiến trúc CPU, tùy chọn tối ưu, ABI và runtime.

Bài học thuộc chương **Máy tính và thực thi** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Ta sẽ nối tư duy thuật toán, biểu diễn nhị phân, cấu trúc dữ liệu và độ phức tạp với cách chương trình đi qua trình biên dịch, hợp ngữ, linker, bộ nạp của hệ điều hành và cuối cùng trở thành hành vi trên CPU, bộ nhớ và thiết bị.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **lệnh máy** là gì và vì sao **mã máy** khác với văn bản hợp ngữ.
2. Phân biệt **ISA (Instruction Set Architecture)** với **vi kiến trúc (microarchitecture)** và phần mềm dùng ISA.
3. Nhận diện các thành phần khái niệm: **PC, thanh ghi, ALU, bộ nhớ, cờ điều kiện, lệnh nhảy và bộ điều khiển**.
4. Đọc các lệnh kiểu tải–lưu, số học, so sánh, rẽ nhánh, gọi hàm và trả về ở mức nguyên lý.
5. Phân tích một **ISA giả định 16 bit**: giải mã opcode, trường toán hạng, byte, immediate và theo vết thực thi.
6. Nêu đúng vai trò của **assembler, compiler, linker, loader, ABI** và mã thực thi.
7. Giải thích tại sao cùng một thuật toán có thể chạy trên nhiều ISA nhưng **không dùng trực tiếp cùng byte mã máy**.
8. Nêu các giới hạn khi suy đoán hiệu năng từ số lệnh, độ dài lệnh hay nhãn “RISC/CISC”.
9. Liên hệ lệnh máy với **bảo vệ bộ nhớ, syscall, cache, pipeline, tính nguyên tử và an ninh**.
10. Tự kiểm tra kiến thức bằng bài tập đọc mã lệnh, lần vết chương trình và xác định sai lầm phổ biến.

## 1. Bức tranh từ bài toán tới lệnh máy

Quá trình triển khai có thể đi qua nhiều tầng:

~~~mermaid
flowchart TD
    A["Bài toán và đặc tả"] --> B["Thuật toán, cấu trúc dữ liệu"]
    B --> C["Mã nguồn cấp cao"]
    C --> D["Compiler / interpreter / JIT"]
    D --> E["Mã máy và/hoặc bytecode"]
    E --> F["Loader, runtime và hệ điều hành"]
    F --> G["CPU thực thi theo ISA"]
    G --> H["Thanh ghi, bộ nhớ, I/O và kết quả"]
~~~

Đây là **sơ đồ khái niệm**, không phải tuyến đường bắt buộc của tất cả hệ thống:

- Chương trình C/C++ thường có thể được **biên dịch** thành tệp object, **liên kết** thành executable hoặc thư viện, rồi chạy dưới sự điều phối của hệ điều hành.
- Python trong một triển khai phổ biến như CPython thường xử lý mã nguồn qua **bytecode và máy ảo**. Những bytecode đó **không phải** mã máy ISA của CPU.
- Runtime JavaScript hiện đại có thể **thông dịch, tạo mã máy bằng JIT và tối ưu nhiều mức**.
- Một chương trình chạy trên máy ảo, thiết bị nhúng hoặc WebAssembly có đường thực thi khác nhau.

**Điểm chung:** ở hệ thống có CPU, những phần việc thực sự do CPU thực hiện cuối cùng phải tuân theo ISA của CPU; song không nhất thiết toàn bộ chương trình cấp cao được dịch trực tiếp thành một chuỗi lệnh cố định trước khi chạy.

### 1.1. Ai đảm nhiệm điều gì?

| Tầng | Vai trò chính | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| Đặc tả | Định nghĩa kết quả cần đúng | Không chỉ rõ từng lệnh CPU |
| Thuật toán | Mô tả cách giải bài toán | Chưa có mã hóa bit của ISA |
| Ngôn ngữ cấp cao | Biểu đạt điều khiển, dữ liệu, hàm | Không phải mỗi dòng tương ứng một lệnh |
| Compiler/interpreter/runtime | Ánh xạ hoặc thực hiện ngữ nghĩa chương trình | Không tự chứng minh nghiệp vụ đúng |
| ISA | Quy định tập thao tác và trạng thái kiến trúc | Không quy định mọi chi tiết phần cứng bên trong |
| Microarchitecture | Hiện thực ISA bằng mạch, cache, pipeline... | Không tự thay thế hợp đồng ISA |
| Hệ điều hành | Quản lý tiến trình, bộ nhớ, quyền, I/O | Không bắt buộc tồn tại trên mọi vi điều khiển |

## 2. Lệnh máy là gì?

**Lệnh máy (machine instruction)** là một thao tác được định nghĩa ở **mức ISA**: bộ xử lý biết cách nhận dạng mã hóa của lệnh và thực hiện tác động kiến trúc được quy định. Ví dụ nhóm thao tác thường gặp:

- Chuyển dữ liệu giữa thanh ghi và bộ nhớ.
- Tính toán số học hoặc logic bit.
- So sánh giá trị hoặc tính điều kiện.
- Thay đổi luồng điều khiển: nhảy, gọi hàm, trở về.
- Thực hiện thao tác đồng bộ hoặc đặc quyền khi được phép.

**Mã máy (machine code)** là biểu diễn bằng các bit/byte của những lệnh ấy, cùng dữ liệu và metadata cần thiết theo định dạng cụ thể.

**Hợp ngữ (assembly language)** là cách viết **ký hiệu dễ đọc hơn** cho các thao tác ISA, chẳng hạn tên lệnh `ADD`, `LOAD`, thanh ghi `R1`, label `loop`. Một **assembler** chuyển văn bản hợp ngữ thành mã hóa máy tương ứng và có thể tạo thông tin để linker xử lý.

### 2.1. Một lệnh không đồng nghĩa một câu lệnh cấp cao

~~~c
int add_two(int a, int b) {
    return a + b;
}
~~~

Đoạn mã C chỉ dài một dòng thân hàm, nhưng cách hiện thực thực tế có thể khác theo:

- ISA đích và quy ước truyền tham số.
- Mức tối ưu compiler.
- Dữ liệu đang ở thanh ghi hay phải lấy từ stack/bộ nhớ.
- Hàm được gọi riêng hay được **inline** vào caller.
- Kiểu dữ liệu, khả năng tràn số và các bảo đảm ngôn ngữ.

Do đó không có quy tắc “mỗi dòng C ứng với đúng một lệnh máy”.

### 2.2. Binary không có nghĩa chỉ nhìn thấy hai ký tự 0 và 1

Một tệp executable là dãy **byte**, thường được hiển thị dạng **hexadecimal** để người đọc dễ quan sát. Ví dụ `0xA5` tương ứng `1010 0101` trong hệ nhị phân. Byte `0xA5` chỉ có ý nghĩa “lệnh gì” sau khi biết **ISA, chế độ thực thi và ngữ cảnh giải mã**.

Cùng một dãy byte có thể là mã lệnh của một ISA, nhưng là dữ liệu hoặc lệnh không hợp lệ của ISA khác.

## 3. Trạng thái kiến trúc của CPU: những gì lệnh tác động

Khi mô tả ISA, ta quan tâm tới các phần trạng thái có ý nghĩa quan sát được bởi chương trình:

- **PC/IP (Program Counter/Instruction Pointer)**: xác định vị trí lệnh tiếp theo theo quy tắc của ISA.
- **Thanh ghi tổng quát**: giữ toán hạng, địa chỉ hoặc kết quả tạm.
- **Thanh ghi đặc biệt**: trạng thái điều khiển, cờ, stack pointer và những giá trị kiến trúc khác, tùy ISA.
- **Bộ nhớ địa chỉ hóa**: giữ mã lệnh hoặc dữ liệu; đọc/ghi có ràng buộc về địa chỉ, quyền, căn chỉnh.
- **Trạng thái đặc quyền và hệ thống**: chế độ người dùng/hạt nhân, cấu hình bảo vệ bộ nhớ, một số thanh ghi điều khiển.

### 3.1. Register khác RAM

Thanh ghi CPU là trạng thái kiến trúc được lệnh tham chiếu trực tiếp; số thanh ghi thường tương đối giới hạn so với dung lượng bộ nhớ. RAM là nơi lưu dữ liệu và chương trình ở quy mô lớn hơn, thường truy cập qua hệ thống cache và bộ nhớ.

Trong một ISA kiểu load/store, phép cộng thường nhận toán hạng từ **thanh ghi**, còn muốn tính với dữ liệu trong RAM phải thực hiện lệnh **load** trước. Không nên coi mọi ISA đều cho phép cộng trực tiếp hai ô RAM; quy tắc toán hạng khác nhau giữa các ISA.

### 3.2. ALU và bộ điều khiển

**ALU (Arithmetic Logic Unit)** thực hiện nhiều phép toán số học/logic. **Khối điều khiển** và những thành phần khác tổ chức giải mã, di chuyển dữ liệu, cập nhật PC, truy cập bộ nhớ và xử lý tình huống đặc biệt.

Sơ đồ tối giản:

~~~mermaid
flowchart LR
    PC["PC"] --> F["Fetch instruction"]
    F --> D["Decode"]
    D --> R["Register operands"]
    R --> ALU["ALU / execute"]
    ALU --> WB["Write result"]
    WB --> R
    D --> M["Load/store memory"]
    M --> WB
    D --> N["Next PC / branch"]
    N --> PC
~~~

CPU hiện đại có thể giải mã nhiều lệnh cùng lúc, suy đoán hướng nhảy, thực hiện vi thao tác và sắp xếp lại thứ tự thực thi nội bộ. Sơ đồ trên chỉ mô tả **nghĩa logic**, không phải hoạt động từng chu kỳ đồng hồ của mọi CPU.

## 4. Chu trình fetch–decode–execute ở mức mô hình

Ở mô hình CPU đơn giản, một bước có thể diễn ra như sau:

1. **Fetch**: đọc mã hóa lệnh tại vị trí PC.
2. **Decode**: xác định opcode và các trường toán hạng.
3. **Read operands**: lấy giá trị thanh ghi, immediate, hoặc dữ liệu bộ nhớ.
4. **Execute**: thực hiện phép toán hoặc đánh giá điều kiện.
5. **Writeback/commit**: cập nhật trạng thái kiến trúc được phép.
6. **Update PC**: chuyển tới lệnh kế tiếp hoặc đích rẽ nhánh.

Ví dụ giả định:

~~~text
PC = 10
Instruction = ADD R1, R2
R1 = 7, R2 = 5

Thực hiện:
    R1 <- R1 + R2
    R1 trở thành 12
    PC chuyển tới vị trí lệnh tiếp theo theo ISA
~~~

Mô tả này không cho biết lệnh tốn **bao nhiêu nanosecond**, có bị cache miss hay pipeline stall không. Đó là các câu hỏi liên quan tới vi kiến trúc và môi trường thực thi.

### 4.1. PC thường đếm địa chỉ, nhưng đơn vị cần được nói rõ

Ở những ISA thực, PC thường biểu diễn **địa chỉ lệnh** trong không gian địa chỉ của CPU, có quy tắc căn chỉnh và kích thước lệnh cụ thể. Trong mô hình đồ chơi của bài, ta sẽ dùng **chỉ số lệnh** để dễ lần vết; đây là lựa chọn của mô hình, **không phải quy tắc chung của x86-64, AArch64 hoặc RISC-V**.

### 4.2. Fetch không bắt buộc luôn lấy trực tiếp từ RAM

Trên CPU hiện đại, fetch thường tương tác với **instruction cache** và cơ chế dịch địa chỉ, trong khi lệnh load/store dùng đường dữ liệu có thể đi qua những cấp cache khác. Bộ nhớ chính không nhất thiết bị truy cập trực tiếp cho từng lệnh hay từng phép cộng.

## 5. ISA: hợp đồng giữa phần mềm ở mức máy và bộ xử lý

**Instruction Set Architecture (ISA)** là đặc tả giao diện kiến trúc mà mã máy dựa vào. Tùy ISA và bộ phần mở rộng, nó quy định những điều như:

- Bộ thanh ghi được thấy ở mức chương trình.
- Các lệnh và ngữ nghĩa của từng opcode.
- Các kiểu toán hạng và chế độ địa chỉ hóa.
- Định dạng/độ dài/mã hóa lệnh.
- Kích thước dữ liệu và các phép toán số học.
- Cách xử lý ngoại lệ, trap và một số trạng thái hệ thống.
- Quy tắc mô hình bộ nhớ, các phép đồng bộ khi thích hợp.
- Những extension hoặc tính năng tùy chọn.

Đó là **hợp đồng hành vi**, không chỉ là danh sách tên lệnh.

### 5.1. Mã máy gắn với ISA

Một tệp chứa lệnh cho x86-64 không tự chạy trực tiếp như mã AArch64. Để dùng đúng nghĩa cần:

- CPU hỗ trợ ISA và những extension cần thiết; **hoặc**
- Có một tầng **emulator/translator** thực hiện ngữ nghĩa ISA đích trên môi trường khác.

Ngay cả khi CPU hỗ trợ ISA, chương trình còn phải phù hợp **hệ điều hành, định dạng executable, ABI, thư viện và quyền truy cập**. “Cùng ISA” không mặc nhiên nghĩa “mọi executable đều chạy ở mọi máy”.

### 5.2. ISA và microarchitecture khác nhau

| ISA | Microarchitecture |
| --- | --- |
| Quy định **đầu ra kiến trúc** của một lệnh | Quy định **cách phần cứng thực hiện** những lệnh đó |
| Những thanh ghi/lệnh được phần mềm nhìn thấy | Pipeline, cache, branch predictor, execution units |
| Đặc tả sự tuân thủ chức năng | Quyết định phần lớn đặc điểm hiệu năng/điện năng |
| Ví dụ: tập lệnh nền và extension của RISC-V | Ví dụ: hai thiết kế lõi khác nhau cùng chạy mã RISC-V tương thích |

Hai CPU có thể thực hiện cùng một ISA nhưng có độ trễ, thông lượng, năng lượng và kích thước cache rất khác. Vì vậy **một ISA không tương ứng duy nhất với một cách xây CPU**.

## 6. Opcode, toán hạng và mã hóa nhị phân

Lệnh máy thường chứa thông tin:

- **Opcode**: mã xác định loại thao tác.
- **Định danh thanh ghi**: chọn thanh ghi nguồn/đích.
- **Immediate**: một giá trị số được mã hóa ngay trong lệnh.
- **Chế độ địa chỉ**: toán hạng đến từ đâu hoặc địa chỉ được tính thế nào.
- **Trường điều kiện/biến thể**: tùy ISA.

Ví dụ tưởng tượng:

~~~text
ADD R1, R2
 ^  ^   ^
 |  |   +-- Thanh ghi nguồn
 |  +------ Thanh ghi đích, đồng thời là toán hạng
 +--------- Tên thao tác
~~~

**Assembler** biết các quy tắc mã hóa, ví dụ `ADD` tương ứng opcode nào, `R1` là mã thanh ghi nào. Nhưng **một văn bản hợp ngữ chưa phải byte mã máy** nếu chưa được lắp ráp bằng assembler theo đúng ISA.

### 6.1. Immediate khác dữ liệu trong RAM

~~~text
LDI R0, 42       ; Nạp hằng số 42 được mã hóa trong lệnh
LOAD R0, [42]    ; Đọc byte tại địa chỉ dữ liệu 42
~~~

Hai lệnh chỉ là cú pháp của **ISA giả định** sẽ định nghĩa ở phần sau. Chúng **không tương đương**:

- `42` trong `LDI` là **giá trị**.
- `[42]` trong `LOAD` là **địa chỉ của nơi chứa giá trị**.

Nhầm immediate với địa chỉ là một lỗi quan trọng khi đọc hợp ngữ.

## 7. Xây một ISA giả định đủ nhỏ để tự giải mã

Để quan sát thật rõ mối quan hệ giữa ký hiệu và bit, ta tạo **Tiny-16** — một ISA **chỉ dùng trong bài học**, không phải bộ lệnh của CPU thật.

**Các quy tắc Tiny-16:**

- Có **4 thanh ghi** `R0`, `R1`, `R2`, `R3`; mỗi thanh ghi giữ một số nguyên **8 bit không dấu**, từ 0 đến 255.
- Có **256 byte bộ nhớ dữ liệu**, địa chỉ từ 0 đến 255.
- Mỗi lệnh mã hóa **đúng 16 bit = 2 byte**.
- Mã chương trình và bộ nhớ dữ liệu là **hai không gian tách rời** trong mô hình này (mô hình kiểu Harvard).
- **PC là chỉ số lệnh**, bắt đầu từ 0; thông thường tăng 1 sau mỗi lệnh.
- Mỗi word lệnh được lưu thành **byte cao trước, byte thấp sau** trong dãy mã.
- Phép cộng/trừ thanh ghi lấy kết quả theo **modulo 256**.
- Không có hệ điều hành, ngắt, stack, gọi hàm, cờ điều kiện hoặc địa chỉ ảo trong mô hình nhỏ này.

### 7.1. Định dạng một word lệnh

~~~text
15          12 11     10 9       8 7                  0
+-------------+---------+---------+--------------------+
| opcode: 4   | rd: 2   | rs: 2   | immediate: 8       |
+-------------+---------+---------+--------------------+
~~~

Ký hiệu:

- `opcode`: số 4 bit chọn thao tác.
- `rd`: số 2 bit chọn thanh ghi đích hoặc thanh ghi cần kiểm tra.
- `rs`: số 2 bit chọn thanh ghi nguồn.
- `immediate`: số 8 bit, dùng làm hằng, địa chỉ dữ liệu hoặc **chỉ số lệnh đích**.

Giá trị word được tính:

\[
\texttt{word}=(\texttt{opcode}\ll12)
\;|\;(\texttt{rd}\ll10)
\;|\;(\texttt{rs}\ll8)
\;|\;\texttt{immediate}.
\]

Ký hiệu \(\ll\) là dịch bit trái, \(|\) là OR theo bit. Những trường không dùng trong một opcode được **bỏ qua ở mô hình**; với mã mẫu, ta đặt chúng bằng 0 để đơn giản.

### 7.2. Tập lệnh Tiny-16

| Opcode hex | Hợp ngữ | Tác động | PC kế tiếp |
| --- | --- | --- | --- |
| `0x0` | `NOP` | Không đổi thanh ghi hoặc dữ liệu | PC + 1 |
| `0x1` | `LDI Rd, k` | `Rd = k` | PC + 1 |
| `0x2` | `ADD Rd, Rs` | `Rd = (Rd + Rs) mod 256` | PC + 1 |
| `0x3` | `SUB Rd, Rs` | `Rd = (Rd - Rs) mod 256` | PC + 1 |
| `0x4` | `LOAD Rd, [a]` | `Rd = memory[a]` | PC + 1 |
| `0x5` | `STORE Rd, [a]` | `memory[a] = Rd` | PC + 1 |
| `0x6` | `JNZ Rd, p` | Nếu `Rd != 0` thì `PC = p` | p hoặc PC + 1 |
| `0x7` | `JMP p` | `PC = p` | p |
| `0x8` | `HALT` | Dừng thực thi | Không lấy lệnh tiếp |

Trong bảng, `k`, `a`, `p` chính là trường `immediate`. `memory[a]` truy cập **1 byte**. Với chương trình có nhiều nhất 256 vị trí lệnh, địa chỉ nhảy 8 bit có thể chỉ tới mọi vị trí hợp lệ; trình thực thi vẫn phải kiểm tra nhảy không vượt **độ dài chương trình đang nạp**.

### 7.3. Vì sao chọn một ISA tưởng tượng?

Các mã `0x1`, `0x2`, `0x8` ở đây chỉ có nghĩa trong **Tiny-16**. Chúng **không phải encoding chuẩn** của `LDI`, `ADD` hay `HALT` trong x86-64, ARM/AArch64 hoặc RISC-V.

Làm rõ điều này giúp người học hiểu rằng **tên mnemonic dễ đọc** và **các bit encoding** chỉ liên hệ với nhau thông qua **ISA được định nghĩa cụ thể**.

## 8. Mã hóa một vài lệnh của Tiny-16

Ví dụ `LDI R0, 3`:

~~~text
opcode = 0x1   = 0001 (4 bit)
rd     = R0    = 00   (2 bit)
rs     = R0    = 00   (2 bit, trường không dùng)
imm    = 3     = 00000011

word = 0001 00 00 00000011
     = 0001 0000 0000 0011
     = 0x1003
bytes = 0x10 0x03
~~~

Ví dụ `ADD R1, R0`:

~~~text
opcode = 0x2
rd = 1
rs = 0
imm = 0

word = (2 << 12) | (1 << 10) | (0 << 8) | 0
     = 0x2400
bytes = 0x24 0x00
~~~

Ví dụ `STORE R1, [20]`:

~~~text
opcode = 0x5
rd = 1
rs = 0 (không dùng)
imm = 20 = 0x14
word = 0x5414
bytes = 0x54 0x14
~~~

**Chú ý cách đọc số:** `20` trong hợp ngữ là **số thập phân hai mươi**; `0x14` là chính số ấy viết theo hệ mười sáu. Trái lại `0x20` là **ba mươi hai** trong hệ thập phân.

## 9. Chương trình Tiny-16: tính 3 + 2 + 1

Đề bài:

> Khởi tạo R0 = 3, R1 = 0. Trong khi R0 khác 0, cộng R0 vào R1 và giảm R0 đi 1. Cuối cùng ghi tổng R1 vào byte dữ liệu tại địa chỉ 20, rồi dừng.

Hợp ngữ Tiny-16:

~~~asm
        LDI   R0, 3
        LDI   R1, 0
        LDI   R2, 1
loop:   ADD   R1, R0
        SUB   R0, R2
        JNZ   R0, loop
        STORE R1, [20]
        HALT
~~~

`loop` là **label của assembler**; CPU Tiny-16 không đọc chữ “loop”. Assembler phải ánh xạ label ấy thành **chỉ số lệnh 3**.

### 9.1. Từ nhãn tới byte

| PC | Lệnh hợp ngữ | Word hex | Hai byte theo thứ tự đã quy định |
| ---: | --- | --- | --- |
| 0 | `LDI R0, 3` | `0x1003` | `10 03` |
| 1 | `LDI R1, 0` | `0x1400` | `14 00` |
| 2 | `LDI R2, 1` | `0x1801` | `18 01` |
| 3 | `ADD R1, R0` | `0x2400` | `24 00` |
| 4 | `SUB R0, R2` | `0x3200` | `32 00` |
| 5 | `JNZ R0, 3` | `0x6003` | `60 03` |
| 6 | `STORE R1, [20]` | `0x5414` | `54 14` |
| 7 | `HALT` | `0x8000` | `80 00` |

Chuỗi 16 byte chương trình:

~~~text
10 03 14 00 18 01 24 00 32 00 60 03 54 14 80 00
~~~

Cặp byte `60 03` chỉ là `JNZ R0, 3` **theo quy tắc Tiny-16**. Nếu một trình giải mã khác không biết ISA này, nó không thể tự suy ra nghĩa của cặp byte.

## 10. Theo vết chương trình từng lệnh

Trước khi chạy: R0–R3 = 0, các byte memory = 0, PC = 0. Bảng ghi **trạng thái sau khi lệnh được thực hiện**, với `HALT` không di chuyển PC.

| Bước | PC lệnh | Thao tác | R0 sau lệnh | R1 sau lệnh | PC tiếp |
| ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 0 | `LDI R0, 3` | 3 | 0 | 1 |
| 2 | 1 | `LDI R1, 0` | 3 | 0 | 2 |
| 3 | 2 | `LDI R2, 1` | 3 | 0 | 3 |
| 4 | 3 | `ADD R1, R0` | 3 | 3 | 4 |
| 5 | 4 | `SUB R0, R2` | 2 | 3 | 5 |
| 6 | 5 | `JNZ R0, 3` | 2 | 3 | 3 |
| 7 | 3 | `ADD R1, R0` | 2 | 5 | 4 |
| 8 | 4 | `SUB R0, R2` | 1 | 5 | 5 |
| 9 | 5 | `JNZ R0, 3` | 1 | 5 | 3 |
| 10 | 3 | `ADD R1, R0` | 1 | 6 | 4 |
| 11 | 4 | `SUB R0, R2` | 0 | 6 | 5 |
| 12 | 5 | `JNZ R0, 3` | 0 | 6 | 6 |
| 13 | 6 | `STORE R1, [20]` | 0 | 6 | 7 |
| 14 | 7 | `HALT` | 0 | 6 | Dừng |

Kết quả:

\[
\texttt{memory}[20] = 3+2+1 = 6.
\]

Hãy phân biệt:

- **PC = 5**: chỉ số lệnh cần thực hiện là `JNZ`.
- **Đích nhảy = 3**: chỉ số lệnh có label `loop`.
- **Địa chỉ dữ liệu = 20**: vị trí byte dùng bởi `STORE`.
- **R1 = 6**: giá trị kết quả, **không** phải địa chỉ.

Chương trình có 8 **lệnh tĩnh** nhưng thực hiện **14 lệnh động** vì vòng lặp. Điều này sẽ quan trọng khi phân tích hiệu năng.

## 11. Hiện thực trình giải mã và máy thực thi Tiny-16 bằng Python

Một mô phỏng nhỏ giúp tách **định dạng mã lệnh** khỏi **cách phần cứng hiện thực**. Đoạn Python sau là **một interpreter của ISA giả định**, không phải emulator x86, ARM hay RISC-V.

### 11.1. Hàm mã hóa word lệnh

~~~python
OP_NOP = 0x0
OP_LDI = 0x1
OP_ADD = 0x2
OP_SUB = 0x3
OP_LOAD = 0x4
OP_STORE = 0x5
OP_JNZ = 0x6
OP_JMP = 0x7
OP_HALT = 0x8


def encode(op: int, rd: int = 0, rs: int = 0, imm: int = 0) -> int:
    if type(op) is not int or not 0 <= op <= 8:
        raise ValueError("Opcode ngoài tập lệnh Tiny-16")
    if type(rd) is not int or not 0 <= rd < 4:
        raise ValueError("rd phải nằm trong 0..3")
    if type(rs) is not int or not 0 <= rs < 4:
        raise ValueError("rs phải nằm trong 0..3")
    if type(imm) is not int or not 0 <= imm <= 255:
        raise ValueError("imm phải nằm trong 0..255")

    return (op << 12) | (rd << 10) | (rs << 8) | imm


assert encode(OP_LDI, rd=0, imm=3) == 0x1003
assert encode(OP_ADD, rd=1, rs=0) == 0x2400
assert encode(OP_STORE, rd=1, imm=20) == 0x5414
~~~

### 11.2. Máy thực thi với bước tối đa

~~~python
from dataclasses import dataclass


@dataclass
class MachineResult:
    registers: list[int]
    data_memory: bytearray
    pc: int
    executed: int


def run_tiny16(program: bytes, max_steps: int = 1000) -> MachineResult:
    if type(program) is not bytes:
        raise TypeError("program phải là bytes")
    if not program or len(program) % 2 != 0:
        raise ValueError("program phải chứa số byte chẵn và khác rỗng")
    if len(program) // 2 > 256:
        raise ValueError("Tiny-16 tối đa 256 vị trí lệnh")
    if type(max_steps) is not int or max_steps <= 0:
        raise ValueError("max_steps phải là số nguyên dương")

    registers = [0, 0, 0, 0]
    data_memory = bytearray(256)
    pc = 0
    executed = 0
    instruction_count = len(program) // 2

    while executed < max_steps:
        if not 0 <= pc < instruction_count:
            raise RuntimeError(f"PC ngoài chương trình: {pc}")

        # Tiny-16: PC đếm chỉ số lệnh; mỗi lệnh chiếm 2 byte.
        offset = 2 * pc
        word = int.from_bytes(program[offset:offset + 2], "big")
        op = (word >> 12) & 0xF
        rd = (word >> 10) & 0x3
        rs = (word >> 8) & 0x3
        imm = word & 0xFF

        executed += 1
        next_pc = pc + 1

        if op == OP_NOP:
            pass
        elif op == OP_LDI:
            registers[rd] = imm
        elif op == OP_ADD:
            registers[rd] = (registers[rd] + registers[rs]) & 0xFF
        elif op == OP_SUB:
            registers[rd] = (registers[rd] - registers[rs]) & 0xFF
        elif op == OP_LOAD:
            registers[rd] = data_memory[imm]
        elif op == OP_STORE:
            data_memory[imm] = registers[rd]
        elif op == OP_JNZ:
            if registers[rd] != 0:
                next_pc = imm
        elif op == OP_JMP:
            next_pc = imm
        elif op == OP_HALT:
            return MachineResult(
                registers, data_memory, pc, executed
            )
        else:
            raise RuntimeError(f"Opcode chưa định nghĩa: {op}")

        pc = next_pc

    raise TimeoutError("Vượt giới hạn số bước thực thi")
~~~

**Các quyết định cố ý của interpreter:**

- Dùng `bytearray(256)` cho bộ nhớ dữ liệu **8 bit**.
- Dùng `& 0xFF` sau ADD/SUB để thực hiện **modulo 256**.
- Có giới hạn `max_steps` để tránh ví dụ chạy mãi khi nhảy vòng lặp.
- Kiểm tra PC trước khi fetch, nên nhảy ra ngoài đoạn mã sẽ thành lỗi.
- Không đặt mã và dữ liệu vào chung một vùng; `STORE` không thể ghi sửa word lệnh.
- Không mô phỏng cache, thiết bị, pipeline, cờ hay quyền của hệ điều hành.

### 11.3. Ghép các word thành byte mã máy rồi thực thi

~~~python
words = [
    encode(OP_LDI, rd=0, imm=3),    # PC 0
    encode(OP_LDI, rd=1, imm=0),    # PC 1
    encode(OP_LDI, rd=2, imm=1),    # PC 2
    encode(OP_ADD, rd=1, rs=0),    # PC 3
    encode(OP_SUB, rd=0, rs=2),    # PC 4
    encode(OP_JNZ, rd=0, imm=3),    # PC 5
    encode(OP_STORE, rd=1, imm=20), # PC 6
    encode(OP_HALT),               # PC 7
]

program = b"".join(
    word.to_bytes(2, "big") for word in words
)
assert program.hex() == "10031400180124003200600354148000"

state = run_tiny16(program, max_steps=100)
assert state.registers[0] == 0
assert state.registers[1] == 6
assert state.registers[2] == 1
assert state.data_memory[20] == 6
assert state.pc == 7
assert state.executed == 14
~~~

Đây là **mã mẫu để người học tự chạy**, không phải báo cáo đã chạy chương trình trên một CPU hoặc toolchain thật. Giá trị trong `assert` được suy ra từ đặc tả Tiny-16 và bảng theo vết ở phần 10.

### 11.4. Thử lỗi cố ý

~~~python
# JMP về chính nó, không có HALT nào đạt tới.
infinite_loop = encode(OP_JMP, imm=0).to_bytes(2, "big")

try:
    run_tiny16(infinite_loop, max_steps=20)
except TimeoutError:
    pass
else:
    raise AssertionError("Phải dừng theo giới hạn bước")

# Opcode 0xF chưa định nghĩa trong Tiny-16.
invalid_program = bytes.fromhex("F000")
try:
    run_tiny16(invalid_program)
except RuntimeError:
    pass
else:
    raise AssertionError("Phải từ chối opcode không hợp lệ")
~~~

Trong CPU thật, hành vi đối với encoding không hợp lệ được ISA và cơ chế ngoại lệ quy định; không nhất thiết được biểu diễn thành **ngoại lệ Python**. Interpreter ở đây dùng ngoại lệ Python để làm rõ điều kiện lỗi.

## 12. Cách địa chỉ hóa: operand ở đâu?

**Addressing mode** trả lời cách một lệnh xác định nguồn/dích của dữ liệu. Những dạng thường gặp gồm:

| Dạng | Minh họa ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Immediate | `LOADI R1, 7` | Giá trị 7 được mã hóa trong lệnh |
| Register | `ADD R1, R2` | Toán hạng nằm trong thanh ghi |
| Direct/absolute | `LOAD R1, [100]` | Truy cập địa chỉ đã nêu |
| Register indirect | `LOAD R1, [R2]` | Địa chỉ lấy từ nội dung thanh ghi |
| Base + displacement | `LOAD R1, [R2 + 8]` | Địa chỉ = thanh ghi cơ sở + offset |
| PC-relative | `BRANCH +12` | Đích tương đối với vị trí lệnh theo ISA |
| Scaled index | `[base + index * scale]` | Thích hợp truy cập phần tử mảng theo kích thước |

Các dòng là **ký pháp khái niệm**, không phải cú pháp có thể lắp ráp nguyên văn trên mọi ISA.

### 12.1. Địa chỉ và giá trị không đồng nghĩa

Giả sử byte dữ liệu tại địa chỉ 100 là 7:

- `LDI R1, 100` đưa **100** vào R1.
- `LOAD R1, [100]` đưa **7** vào R1.
- `STORE R1, [100]` ghi **giá trị R1** vào byte địa chỉ 100.

Điều gì xảy ra nếu địa chỉ không hợp lệ, không được phép truy cập hoặc chưa ánh xạ? Trên hệ thực, có thể xảy ra **exception/fault**, không phải lúc nào load cũng trả về 0.

### 12.2. Offset của mảng

Nếu mảng gồm các phần tử 4 byte, phần tử thứ i thường nằm ở:

\[
\text{address}(a[i])=\text{base}+4i
\]

trong một biểu diễn mảng liên tục đơn giản. Nhưng trình biên dịch còn phải tuân theo **kích thước kiểu, alignment, layout và những quy tắc bộ nhớ** của môi trường.

### 12.3. Endianness là chuyện khác opcode

Với một **giá trị đa byte** `0x1234`:

- Big-endian thường lưu byte có trọng số lớn trước: `12 34`.
- Little-endian thường lưu byte có trọng số nhỏ trước: `34 12`.

Đây là cách **sắp xếp byte của dữ liệu đa byte trong bộ nhớ**. Việc **mã hóa instruction** cũng có quy tắc riêng theo ISA. Không thể suy từ “CPU little-endian” rằng mọi trường bit và mọi word lệnh đều được viết ngược như một chuỗi ký tự.

## 13. Cờ điều kiện, phép so sánh và lệnh rẽ nhánh

Một số ISA dùng **status flags** như zero/carry/negative/overflow cho những phép toán và nhánh có điều kiện. Những ISA khác thường thực hiện so sánh hoặc kiểm tra giá trị thanh ghi ngay trong lệnh nhánh.

Trong Tiny-16, `JNZ R0, 3` trực tiếp kiểm tra **R0 có khác 0 không**; không có cờ Z riêng.

### 13.1. Tại sao chương trình cần rẽ nhánh?

Nếu chỉ có các lệnh số học và load/store theo PC tăng đều, chương trình chỉ thực thi một chuỗi tuyến tính. Để hiện thực:

- `if`/`else`.
- Vòng lặp `while`/`for`.
- Tìm kiếm và dừng khi tìm thấy.
- Xử lý lỗi hoặc nhánh theo quyền người dùng.

thì phải có cơ chế **thay đổi luồng điều khiển**, chẳng hạn jump/branch hoặc lựa chọn có điều kiện theo tính năng ISA.

### 13.2. Nhánh và số biểu diễn

Với số nguyên 8 bit không dấu ở Tiny-16:

~~~text
R0 = 0
SUB R0, R2  (R2 = 1)
R0 = (0 - 1) mod 256 = 255
~~~

Do Tiny-16 **không có cờ borrow và số có dấu**, `255` chỉ là giá trị 8 bit. Nếu muốn nhánh dựa trên **nhỏ hơn, lớn hơn, âm hay tràn**, phải định nghĩa thêm các lệnh và ngữ nghĩa tương ứng.

Trong các ISA thực, phép so sánh có dấu/không dấu và cờ cần được hiểu theo **mã biểu diễn số** và **ngữ nghĩa lệnh**.

## 14. Hợp ngữ không chỉ để đọc: nhãn, symbol và pseudo-instruction

Hợp ngữ là một ngôn ngữ có quy tắc cú pháp; assembler không chỉ “thay chữ ADD bằng số”. Nó có thể xử lý:

- **Label/symbol** đại diện vị trí mã hoặc dữ liệu.
- **Directive** chỉ cách phát byte, căn chỉnh, đặt section.
- **Biểu thức hằng** và macro theo assembler.
- **Pseudo-instruction** được mở rộng thành một hoặc nhiều lệnh thật.
- **Relocation** khi địa chỉ chưa thể xác định tại thời điểm assemble.

### 14.1. Label được định nghĩa một lần, dùng nhiều lần

~~~asm
loop:
    ; ... lệnh xử lý ...
    ; ... lệnh nhảy về loop ...
~~~

Ở mức mã máy, CPU xử lý **địa chỉ hoặc offset đã mã hóa**, không xử lý tên `loop`. Assembler/linker có trách nhiệm giải tên symbol theo quy tắc.

### 14.2. Directive không nhất thiết tạo lệnh CPU

Ví dụ trong một số cú pháp assembler:

~~~asm
.data
counter:
    .word 42

.text
entry:
    ; mã của chương trình
~~~

`.data`, `.text` và `.word` là **các chỉ thị cho assembler** trong hệ sinh thái hỗ trợ chúng. `.word 42` có thể tạo **dữ liệu** trong một section, không phải bắt CPU thực hiện một opcode “WORD”.

Tên directive và chi tiết kích thước phụ thuộc **assembler, ISA và định dạng object**; không nên coi cú pháp này là chuẩn chung cho mọi môi trường.

### 14.3. Pseudo-instruction không nhất thiết là một lệnh máy

Ví dụ trong RISC-V, `ret` thường được dùng như **pseudo-instruction** cho một dạng `jalr` theo quy ước register. Tính tiện dụng của cú pháp hợp ngữ không có nghĩa ISA phải chứa **opcode riêng** mang tên `ret`.

Tương tự, một pseudo-instruction “nạp hằng lớn” có thể cần **nhiều lệnh thật** vì trường immediate của một lệnh đơn không chứa đủ bit.

## 15. Assembler là gì và không làm gì?

**Assembler** nhận văn bản hợp ngữ của một hệ sinh thái cụ thể rồi tạo mã máy (hoặc tệp object kèm relocation/symbol cần liên kết).

Một quá trình khái niệm:

~~~mermaid
flowchart LR
    S["Assembly source"] --> A["Assembler"]
    A --> O["Object: machine bytes + symbols + relocations"]
    O --> L["Linker"]
    L --> E["Executable/library"]
~~~

Một assembler có thể cần **hai hoặc nhiều lượt xử lý** để xác định label tham chiếu tới vị trí chưa đọc ở lần đầu. Không bắt buộc mọi assembler đều được viết theo thuật toán hai lượt; đây là kỹ thuật triển khai phổ biến để minh họa.

### 15.1. Hợp ngữ có “cấp cao” hơn mã máy không?

Hợp ngữ thuận tiện hơn mã hex vì dùng tên thao tác và nhãn, nhưng thường vẫn **gần ISA**, buộc người viết quan tâm tới thanh ghi, calling convention, giới hạn immediate hoặc cách địa chỉ hóa.

Ngôn ngữ cấp cao cho phép diễn đạt các khái niệm trừu tượng như lớp, iterator, coroutine hoặc generic mà không phải trực tiếp quản lý toàn bộ lệnh CPU.

### 15.2. Có thể viết chương trình hoàn toàn bằng hợp ngữ không?

Có trong những môi trường và mục tiêu phù hợp, nhưng việc này thường tốn công bảo trì và làm chương trình **phụ thuộc kiến trúc**. Nhiều hệ thống hiện đại chỉ viết hợp ngữ ở những phần cần:

- Khởi động mức thấp, đổi chế độ CPU, quản lý ngắt đặc biệt.
- Tương tác instruction mà công cụ cấp cao chưa cung cấp đầy đủ.
- Tối ưu rất đặc thù sau khi đã đo và xác minh.
- Phân tích ngược, debug hoặc giảng dạy kiến trúc máy.

**Viết hợp ngữ không tự bảo đảm nhanh hơn compiler tối ưu.** Compiler hiện đại có thể áp dụng những tối ưu mà code tay không tận dụng hết.

## 16. ISA thật: x86-64, AArch64 và RISC-V

Ba họ ISA thường được nhắc đến:

| Họ ISA | Nét tiêu biểu ở mức tổng quan | Cần cẩn trọng |
| --- | --- | --- |
| **x86-64** | Kế thừa dài từ x86, mã lệnh có độ dài biến thiên; phổ biến trên nhiều PC/server | Encoding, privilege, extension và ABI khá phong phú |
| **AArch64** | Tập lệnh 64-bit thuộc kiến trúc ARM, nhiều lệnh mã hóa 32 bit; được dùng ở nhiều thiết bị/server | Không nên nhầm AArch64 với mọi chế độ ARM 32-bit |
| **RISC-V** | ISA modular với tập nền và nhiều extension; thường minh họa rõ mô hình load/store | Extension và ABI cụ thể quyết định tập lệnh có sẵn |

Không có bảng nào ở đây là so sánh tốc độ. Hai CPU thuộc **cùng ISA** cũng có thể khác hiệu năng nhiều hơn hai CPU thuộc ISA khác trong những workload cụ thể.

### 16.1. Một phép cộng trong RISC-V

Minh họa cú pháp RISC-V:

~~~asm
add a0, a0, a1
~~~

Ý nghĩa: đặt vào `a0` tổng của hai giá trị đang ở `a0` và `a1`, theo bề rộng và ngữ nghĩa phép cộng của biến thể ISA. Trong một **ABI RISC-V phổ biến**, `a0`/`a1` cũng là tên các thanh ghi dùng cho tham số/giá trị trả về.

Đó **không phải** encoding 16 bit của Tiny-16; người đọc không nên suy ra byte mã máy chỉ từ việc cả hai đều có mnemonic `ADD`.

### 16.2. RISC-V có thể dùng immediate

~~~asm
addi a0, zero, 5
~~~

`zero` trong tập thanh ghi nguyên RISC-V luôn đọc ra giá trị 0. Lệnh trên cho `a0 = 0 + 5` theo ngữ nghĩa `addi`. Đây là ví dụ lệnh **tạo hằng nhỏ** nhờ immediate, không phải truy cập RAM tại địa chỉ 5.

### 16.3. Cùng tên lệnh không bảo đảm cùng mã hóa và ngữ nghĩa chi tiết

`add` là tên dễ hiểu, nhưng các ISA có thể khác:

- Số toán hạng ghi trong lệnh.
- Nơi lưu kết quả.
- Bề rộng 32/64 bit.
- Cách đặt và cập nhật cờ.
- Cách xử lý phép toán số có dấu, không dấu.
- Các trường bit và cách biểu diễn lệnh.

Khi đọc tài liệu kỹ thuật hoặc debug một binary, **xác định đúng ISA và chế độ chạy trước**.

## 17. “RISC” và “CISC” không đủ để kết luận CPU nhanh hay chậm

Hai nhãn lịch sử thường gặp:

- **RISC (Reduced Instruction Set Computer)**: nhấn mạnh những ý tưởng như tập lệnh tương đối đều đặn, nhiều thao tác xử lý trên thanh ghi, load/store riêng và khả năng hiện thực pipeline hiệu quả.
- **CISC (Complex Instruction Set Computer)**: gắn với những ISA có nhiều dạng thao tác/mã hóa, trong lịch sử có thể cho phép lệnh thực hiện công việc phức tạp hơn trong một lệnh.

Đây là cách phân loại định hướng, **không phải hai hộp tuyệt đối**. Nhiều CPU x86 hiện đại có thể giải mã những instruction thành các **micro-operation (µop)** nội bộ; một CPU RISC cũng có thể chứa những bộ giải mã, bộ dự đoán nhánh, cache và execution engine rất phức tạp.

### 17.1. Một lệnh kiến trúc không nhất thiết là một thao tác phần cứng đơn

Trong Tiny-16, ta coi `ADD` là một bước logic. Trên CPU thực, **số chu kỳ thực hiện** và số vi thao tác có thể phụ thuộc:

- Các toán hạng sẵn trong thanh ghi hay đang chờ bộ nhớ.
- Pipeline có đang bận không.
- Lệnh trước có phụ thuộc dữ liệu vào kết quả này không.
- Vi kiến trúc, độ rộng thực thi, tần số và trạng thái nguồn.

Do đó “ISA A cần ít instruction hơn ISA B” **không tự chứng minh** A thực thi nhanh hơn.

### 17.2. RISC-V cũng có extension

Một bản triển khai RISC-V có thể hỗ trợ các extension cho nhân/chia, số dấu chấm động, vector, atomic hoặc lệnh nén theo cấu hình. Vì vậy khi nói “CPU hỗ trợ RISC-V”, còn cần biết **bộ phần mở rộng** tương thích với binary, ví dụ một chương trình dùng lệnh vector sẽ không chạy nguyên dạng trên CPU không hỗ trợ extension đó.

**Nguyên tắc:** mô tả **đúng tập lệnh và tính năng được triển khai**, thay vì dùng tên họ ISA làm lời hứa bao trùm.

## 18. Từ compiler tới assembler: chương trình cấp cao được hạ thấp thế nào?

Compiler thường gồm nhiều bước khái niệm:

~~~mermaid
flowchart TD
    A["Mã nguồn cấp cao"] --> B["Parse và kiểm tra ngữ nghĩa/kiểu"]
    B --> C["IR: biểu diễn trung gian"]
    C --> D["Tối ưu thuật toán/cấu trúc IR trong phạm vi cho phép"]
    D --> E["Chọn instruction, phân bổ thanh ghi, bố trí stack"]
    E --> F["Assembly hoặc mã object"]
    F --> G["Assembler / machine encoding"]
~~~

**IR (Intermediate Representation)** là biểu diễn nội bộ giúp compiler phân tích, biến đổi và hạ thấp chương trình. IR không nhất thiết là mã máy thật, và các compiler khác nhau có nhiều loại IR.

### 18.1. Phép cộng cấp cao nhìn từ ISA

Đoạn C:

~~~c
int add_two(int a, int b) {
    return a + b;
}
~~~

Trong một **ví dụ giả định theo ABI RISC-V**, khi a và b đã ở các thanh ghi đối số, ý tưởng mã có thể gần với:

~~~asm
addw a0, a0, a1
ret
~~~

`addw` là dạng cộng độ rộng 32 bit trên **RV64** và trả kết quả có quy tắc mở rộng dấu; `ret` là pseudo-instruction trở về theo calling convention. Ví dụ chỉ minh họa **ý nghĩa**, không phải lời khẳng định một phiên bản compiler cụ thể chắc chắn phát ra đúng hai dòng như vậy.

Nếu kiến trúc là RV32, mã, danh sách lệnh và quy tắc về giá trị có thể khác; nếu compiler inline hàm, **lời gọi có thể biến mất hoàn toàn**.

### 18.2. Compiler có thể làm công việc nhiều hơn chuyển từng dòng

Ví dụ:

~~~c
int calculate(void) {
    int x = 7;
    int y = 3;
    return x + y;
}
~~~

Nếu không có ràng buộc quan sát đặc biệt, compiler có thể tính trước `7+3` ở thời điểm biên dịch (*constant folding*) và tạo mã trả về hằng 10, thay vì phát hai lệnh tải và một lệnh cộng lúc chạy.

Từ đó:

- Không thể suy ra một–một giữa **biến trong mã nguồn** và **thanh ghi CPU**.
- Không thể chắc chắn một biểu thức xuất hiện trong mã nguồn sẽ còn tồn tại nguyên dạng trong machine code.
- Debugger ở chế độ tối ưu có thể cho thấy biến được tối ưu mất hoặc nằm ở vị trí khác dự kiến.

### 18.3. Compiler không được tự tiện đổi nghĩa chương trình

Tối ưu phải tuân theo **ngữ nghĩa quan sát được** mà ngôn ngữ và chế độ biên dịch cho phép. Tuy nhiên với mã có **undefined behavior** theo ngôn ngữ, compiler không cần duy trì cách chạy tưởng tượng của lập trình viên ở trường hợp đó.

Đây là lý do mã C/C++ truy cập ngoài mảng hoặc có data race không được xem là “chạy ổn vì thử một lần không lỗi”.

## 19. File assembly, file object và executable khác nhau

Một chuỗi xây dựng phổ biến:

~~~text
source.c
   |
   v
compiler
   |
   v
source.s (assembly tùy cấu hình)
   |
   v
assembler
   |
   v
source.o (object file)
   |
   v
linker + những object/library khác
   |
   v
program (executable hoặc thư viện)
~~~

Trên thực tế compiler có thể ghi **object trực tiếp**, không nhất thiết xuất file `.s` trung gian. Đuôi file cũng là convention, không phải bản chất kỹ thuật.

### 19.1. Object file chứa nhiều thứ hơn bytes của instruction

Một file object có thể chứa:

- **Section `.text`**: mã hoặc những nội dung được quy định cho vùng code.
- **Section `.data`**: dữ liệu đã khởi tạo.
- **Section `.bss`**: thông tin cấp vùng dữ liệu chưa có byte khởi tạo lưu sẵn, tùy định dạng.
- **Symbol table**: tên hàm và đối tượng liên kết.
- **Relocation entries**: chỗ cần cập nhật địa chỉ sau khi biết vị trí cuối.
- Debug information, metadata và những section khác.

Các tên như `.text`, `.data`, `.bss` thường gặp trong hệ sinh thái ELF nhưng không nên coi mọi binary trên mọi OS đều có chính xác cùng layout.

### 19.2. Relocation là gì?

Giả sử file A gọi hàm `compute` được định nghĩa ở file B. Khi assembler xử lý A, vị trí cuối của `compute` trong executable có thể chưa được biết.

Relocation cho biết **vị trí trong mã/dữ liệu cần hiệu chỉnh** và **symbol cùng kiểu tính địa chỉ** cần áp dụng khi liên kết hoặc nạp.

Không phải mọi relocation đều là “ghi nguyên địa chỉ tuyệt đối”; nhiều kiến trúc dùng **PC-relative addressing** hoặc cơ chế xử lý địa chỉ khác.

### 19.3. Static linking và dynamic linking

- **Static linking** thường đưa mã/thành phần thư viện cần thiết vào artifact ở thời điểm liên kết theo mô hình tương ứng.
- **Dynamic linking** để một số symbol hoặc thư viện được kết nối trong quá trình nạp/chạy.

Điều này tác động tới kích thước gói, cập nhật thư viện, vị trí địa chỉ, bảo mật và triển khai. **Dynamically linked executable** vẫn có nhiều byte mã máy trong file của nó; không phải “mã máy chỉ xuất hiện khi chạy”.

## 20. Loader: từ bytes trên đĩa thành tiến trình

Một executable là tệp lưu trên đĩa. Để CPU chạy nó dưới hệ điều hành, cần một **bộ nạp (loader)** và cơ chế tạo tiến trình.

Mô hình:

~~~mermaid
flowchart LR
    A["Executable trên đĩa"] --> B["OS loader"]
    B --> C["Ánh xạ code/data vào địa chỉ ảo"]
    B --> D["Thiết lập stack, tham số, môi trường"]
    C --> E["Entry point / runtime startup"]
    D --> E
    E --> F["Thực thi instruction theo ISA"]
~~~

Loader có thể:

1. Xác nhận định dạng tệp và kiến trúc hỗ trợ.
2. Thiết lập không gian địa chỉ ảo, quyền đọc/ghi/thực thi.
3. Ánh xạ các segment thích hợp.
4. Thiết lập stack ban đầu và những metadata tiến trình.
5. Hỗ trợ dynamic linking hoặc khởi động runtime liên quan.
6. Chuyển quyền điều khiển tới **entry point** theo quy định của hệ.

### 20.1. Entry point không luôn là hàm `main`

Trong nhiều môi trường C/C++ trên OS, mã khởi động của runtime thực hiện các bước thiết lập trước khi gọi `main`; sau đó nó xử lý kết thúc chương trình. CPU bắt đầu tại **entry point trong binary/loader contract**, không nhất thiết tại dòng đầu của `main`.

Với thiết bị nhúng, hệ điều hành, firmware hoặc runtime khác, quy trình khởi động có thể rất khác.

### 20.2. Địa chỉ ở tệp và địa chỉ lúc chạy khác nhau

File offset là vị trí byte trong tệp; địa chỉ ảo lúc chạy là vị trí tiến trình sử dụng. Chúng được **ánh xạ** theo các segment/section và chính sách loader, không phải luôn là cùng một số.

**ASLR (Address Space Layout Randomization)** có thể làm vị trí nhiều vùng thay đổi giữa các lần chạy. Một số dạng mã **position-independent** hỗ trợ việc nạp ở nhiều địa chỉ mà không phải sửa mọi instruction theo cách tuyệt đối.

## 21. ABI và calling convention: máy hiểu lời gọi hàm như thế nào?

ISA xác định **các thao tác**; **ABI (Application Binary Interface)** còn quy định nhiều quy tắc để mã đã biên dịch tương tác:

- Thanh ghi nào dùng truyền đối số và trả kết quả.
- Thanh ghi nào **caller** hoặc **callee** phải bảo toàn.
- Bố trí stack, căn chỉnh và quy tắc tạo/hủy frame.
- Biểu diễn kiểu dữ liệu theo biên ABI.
- Cơ chế name mangling, exception, dynamic linking tùy môi trường.

### 21.1. Cùng ISA có thể có nhiều ABI

Hai hệ điều hành có thể cùng chạy CPU x86-64 nhưng dùng calling convention, định dạng executable hoặc quy tắc syscall khác nhau. Vì vậy chỉ “cùng x86-64” **chưa đủ để đảm bảo** một executable xây cho môi trường A chạy trực tiếp ở B.

### 21.2. Call stack dùng để làm gì?

Một lời gọi hàm có thể cần lưu:

- Địa chỉ trở về sau khi hàm được gọi kết thúc.
- Một số thanh ghi cần bảo toàn.
- Biến/khối dữ liệu không giữ được toàn bộ trong thanh ghi.
- Thông tin giúp truy vết stack hoặc xử lý exception.

~~~text
Hàm main
    gọi foo
        gọi bar
            bar trả về foo
        foo trả về main
    main tiếp tục
~~~

LIFO của lời gọi lồng nhau phù hợp khái niệm **stack**, nhưng **không phải mọi ngôn ngữ, compiler và kiểu gọi đều cần tạo đúng một stack frame vật lý cho mỗi lời gọi**. Tail-call optimization, inlining và coroutine có thể thay đổi layout thực.

### 21.3. Trả về và nhảy không tương đương hoàn toàn

Lệnh nhảy đơn thuần thay đổi địa chỉ thực thi. Lời gọi hàm còn phải có cách **giữ vị trí cần quay về** và tuân thủ ABI. Một ISA có thể dùng lệnh call riêng, thanh ghi liên kết (*link register*) hoặc chuỗi lệnh để thiết lập return address.

Trong RISC-V, `jal ra, target` là ví dụ lệnh **jump and link**: nó nhảy và ghi địa chỉ trở về vào `ra` theo ISA; `ret` theo convention sẽ nhảy trở lại vị trí tương ứng.

### 21.4. Đừng sửa register tùy tiện trong hợp ngữ xen kẽ

Nếu dùng inline assembly hoặc viết hàm thuần hợp ngữ gọi từ C, người viết cần tuân thủ **ABI** và khai báo đúng các register/memory clobber theo công cụ. Chương trình có thể hợp cú pháp assembly nhưng sai khi gọi từ ngôn ngữ cấp cao vì làm hỏng thanh ghi callee-saved hoặc giả định sai stack alignment.

## 22. Mã máy và hệ điều hành: user mode, kernel mode, syscall

CPU hiện đại thường có nhiều **mức đặc quyền**. Chương trình người dùng không thể tùy ý:

- Đọc/ghi vùng nhớ của tiến trình khác.
- Cấu hình trực tiếp mọi thanh ghi điều khiển CPU.
- Truy cập tự do mọi thiết bị vật lý.
- Thay đổi ánh xạ bộ nhớ hệ thống.

Muốn yêu cầu dịch vụ từ OS, chương trình dùng **system call** hoặc API thư viện cuối cùng đi qua cơ chế hệ điều hành.

### 22.1. Syscall không chỉ là một hàm C bình thường

Một lời gọi như `read`/`write` ở tầng thư viện có thể dẫn tới cơ chế **chuyển điều khiển có kiểm soát** sang kernel qua instruction/trap được ISA và hệ điều hành hỗ trợ.

~~~mermaid
flowchart TD
    U["User code: yêu cầu đọc tệp"] --> L["Thư viện/runtime"]
    L --> T["Syscall/trap instruction"]
    T --> K["Kernel kiểm tra và phục vụ"]
    K --> R["Trả kết quả hoặc lỗi"]
    R --> U
~~~

Số hiệu syscall, thanh ghi truyền đối số và cách trả lỗi là **giao diện của OS/ABI cụ thể**, không phải đặc điểm thống nhất cho mọi CPU có cùng ISA.

### 22.2. Exception, interrupt và syscall cần phân biệt

- **Exception/fault đồng bộ**: thường do instruction hiện tại gây ra, ví dụ truy cập bộ nhớ sai quyền.
- **Interrupt**: thường gắn với sự kiện từ thiết bị hoặc cơ chế hệ thống, được phần cứng/OS xử lý theo mô hình tương ứng.
- **Syscall/trap có chủ đích**: chương trình yêu cầu một dịch vụ đặc quyền qua lối vào được cho phép.

Thuật ngữ và cơ chế chính xác phụ thuộc ISA, nhưng không nên gọi tất cả là “CPU nhảy ngẫu nhiên”.

### 22.3. Vì sao không thể chạy mọi instruction ở user mode?

Nếu mọi ứng dụng đều được sửa cấu hình trang nhớ hoặc thiết bị không kiểm soát, tiến trình này có thể phá trạng thái tiến trình khác. **Phân cấp đặc quyền và bảo vệ bộ nhớ** là nền tảng để hệ điều hành cách ly chương trình và áp dụng quyền.

## 23. Bộ nhớ, cache, alignment và endianness khi thực thi lệnh

Một instruction load có thể cần dữ liệu ở địa chỉ ảo X. Trên hệ thống hiện đại, CPU có thể dùng:

- **MMU** và TLB để dịch địa chỉ ảo sang địa chỉ vật lý hoặc điều khiển quyền.
- **L1/L2/L3 cache** để tăng tốc truy cập dữ liệu/code.
- Bộ nhớ chính khi cache không có dữ liệu cần thiết.
- Cơ chế phát hiện lỗi trang, lỗi quyền hoặc lỗi căn chỉnh theo ISA.

### 23.1. Cache miss khác sai địa chỉ

- **Cache miss**: dữ liệu không có ở cấp cache đang xét; phần cứng có thể lấy từ cấp dưới, thường không phải lỗi chương trình.
- **Page fault**: cơ chế bộ nhớ ảo phát hiện một điều kiện cần xử lý, có thể hợp lệ (nạp trang) hoặc dẫn tới lỗi nếu không có quyền/ánh xạ.
- **Out-of-bounds trong C/C++**: có thể tạo hành vi không xác định **ngay cả khi địa chỉ vật lý tình cờ thuộc trang được ánh xạ**.

### 23.2. Alignment

Một số ISA hoặc kiểu instruction yêu cầu địa chỉ nhiều byte được **căn chỉnh** theo ranh giới nhất định; các ISA khác có thể hỗ trợ truy cập không căn chỉnh với chi phí hoặc quy tắc khác.

Ví dụ dữ liệu 4 byte tại địa chỉ chia hết cho 4 là trường hợp tự nhiên của căn chỉnh 4 byte. Nhưng **không được suy** rằng mọi truy cập 4 byte ở địa chỉ không chia hết cho 4 đều lỗi trên mọi CPU.

### 23.3. Dữ liệu số nguyên và byte order

Giả sử có số nguyên 32 bit:

\[
x=\texttt{0x12345678}.
\]

Thứ tự byte của giá trị trong bộ nhớ:

| Kiểu byte order | Byte ở địa chỉ tăng dần |
| --- | --- |
| Big-endian | `12 34 56 78` |
| Little-endian | `78 56 34 12` |

Byte order phải được **quy định trong giao thức nhị phân** khi dữ liệu đi qua mạng hoặc file. Nếu một dịch vụ đọc blob 4 byte theo endianness khác với nơi ghi, giá trị có thể đổi nghĩa.

### 23.4. Instruction cache và data cache

CPU có thể có những đường cache khác cho **fetch instruction** và **load/store data**. Điều này liên quan đặc biệt tới code được tạo hoặc sửa lúc chạy (ví dụ JIT): hệ thống phải bảo đảm **tính nhất quán instruction/data theo quy tắc kiến trúc và OS**, chứ không thể đơn giản ghi byte rồi giả định mọi CPU lập tức fetch phiên bản mới.

## 24. Pipeline và thực thi ngoài thứ tự: khái niệm máy thật

Một CPU đơn giản có thể hoàn tất instruction rồi mới bắt đầu instruction sau. CPU hiện đại thường dùng **pipeline** để chồng lấp nhiều giai đoạn, và có thể thực thi ngoài thứ tự trong khi giữ những bảo đảm kiến trúc cần thiết.

Mô hình pipeline 5 bước thường dùng để dạy:

~~~text
IF : Instruction fetch
ID : Instruction decode / register read
EX : Execute / address calculate
MEM: Data memory access
WB : Write back
~~~

Ví dụ lịch tưởng tượng:

~~~text
Chu kỳ:    1   2   3   4   5   6   7
Lệnh A:   IF  ID  EX MEM  WB
Lệnh B:       IF  ID  EX MEM  WB
Lệnh C:           IF  ID  EX MEM  WB
~~~

Đây là ví dụ của **một pipeline lý tưởng hóa**, không phải biểu đồ đúng cho mọi instruction hoặc tất cả CPU hiện đại.

### 24.1. Pipeline hazard

- **Data hazard**: instruction sau cần kết quả instruction trước chưa sẵn.
- **Control hazard**: chưa biết hướng branch, khiến fetch tiếp có thể sai.
- **Structural hazard**: nhiều thao tác muốn dùng cùng tài nguyên phần cứng.

Kỹ thuật như forwarding/bypassing, stall, branch prediction hoặc out-of-order execution có thể giảm tác động, với chi phí thiết kế và năng lượng.

### 24.2. Lệnh được giải mã theo thứ tự khác kết quả kiến trúc?

Một vi kiến trúc có thể thực hiện các vi thao tác ở thứ tự khác để tối ưu, nhưng phải tuân thủ **ngữ nghĩa ISA** và các bảo đảm về ngoại lệ/mô hình bộ nhớ. Đối với một luồng lệnh thông thường, phần mềm quan sát trạng thái kiến trúc theo những quy tắc cho phép; ta không được coi thứ tự nội bộ tùy ý là một ngôn ngữ lập trình mới.

### 24.3. Speculative execution

**Thực thi suy đoán** thử làm việc trước khi biết chắc nhánh hoặc điều kiện có đúng không. Khi dự đoán sai, kết quả kiến trúc cần được hủy/sửa theo quy tắc.

Tuy nhiên, một số **tác động vi kiến trúc** như trạng thái cache có thể ảnh hưởng phép đo thời gian. Đây là nền tảng của nhiều nghiên cứu **side-channel**, nên phân tích an toàn hiện đại cần xét không chỉ đúng sai ở mức trạng thái thanh ghi.

Không nên hiểu câu “kết quả suy đoán bị hủy” là mọi dấu vết vật lý đều biến mất.

## 25. Ngữ nghĩa bit và số nguyên: vì sao cùng ADD có thể gây lỗi?

ISA phải định nghĩa cách phép toán tác động tới chuỗi bit. Các ngôn ngữ cấp cao lại có **quy tắc số và tràn riêng**.

### 25.1. Tiny-16 modulo 256

\[
(250+10)\bmod 256=4.
\]

Do ta đã định nghĩa `ADD` trên thanh ghi 8 bit theo modulo 256, sau lệnh:

~~~text
R0 = 250
R1 = 10
ADD R0, R1
R0 = 4
~~~

Kết quả `4` **đúng theo ISA giả định**, nhưng **sai yêu cầu** nếu bài toán nghiệp vụ cần giữ tổng toán học `260` không cắt bớt.

### 25.2. Có dấu và không dấu

Cùng byte `11111111` có thể được hiểu:

- **255** nếu xem là số nguyên không dấu 8 bit.
- **-1** nếu xem là số bù hai có dấu 8 bit.

ISA và instruction quyết định phép so sánh, mở rộng dấu, overflow hoặc carry được xử lý ra sao. Cú pháp `ADD` không đủ để kết luận chương trình đang xử lý tiền, độ dài, offset hay số âm đúng yêu cầu.

### 25.3. Không đánh đồng tràn của ISA với ngôn ngữ C/C++

Trong C/C++, các quy tắc overflow của **signed integer** khác với phép toán modulo của kiểu **unsigned**. Compiler tối ưu theo **ngữ nghĩa của ngôn ngữ nguồn**, không thể suy rằng “CPU ADD luôn wrap nên mọi biểu thức int có dấu trong C cũng bắt buộc wrap”.

Một chương trình muốn tính toán chính xác phải:

- Chọn kiểu dữ liệu có miền đủ rộng.
- Kiểm tra trước nguy cơ overflow.
- Hiểu chính sách bão hòa, wrap hoặc báo lỗi.
- Kiểm thử giá trị biên.

### 25.4. Phân biệt tính đúng với điều kiện dừng

Chương trình Tiny-16 ở phần 9 sử dụng **vòng lặp kiểm tra R0 sau khi trừ**, nên hoạt động đúng với giá trị ban đầu 3. Nếu đổi thành `LDI R0, 0`, nó vẫn **đi vào thân vòng lặp lần đầu** và `SUB` làm R0 wrap về 255. Khi đó chương trình sẽ không đáp ứng đặc tả “tính tổng từ 1 tới n với n=0 bằng 0”.

Vì thế việc hiểu instruction chính xác là cần thiết để **chứng minh thuật toán**, không chỉ để đọc mã hex.

## 26. Lệnh nguyên tử và mô hình bộ nhớ đa luồng

Nếu hai core cùng truy cập một ô nhớ, kết quả còn phụ thuộc:

- Quy tắc **atomicity** của thao tác.
- **Memory ordering** do ISA và ngôn ngữ lập trình quy định.
- Các hàng đợi ghi/cache coherence và cơ chế đồng bộ.
- Quy tắc của compiler khi tối ưu code đa luồng.

### 26.1. Load rồi ADD rồi STORE chưa chắc nguyên tử

~~~text
Core A: LOAD counter -> 10
Core B: LOAD counter -> 10
Core A: ADD 1       -> 11
Core B: ADD 1       -> 11
Core A: STORE 11
Core B: STORE 11
~~~

Kết quả có thể là 11, dù hai yêu cầu đều muốn tăng 1. Đây là **lost update** khi không có đồng bộ phù hợp.

### 26.2. Một instruction atomic có thể giải quyết một phần vấn đề

Một số ISA hỗ trợ instruction hoặc nhóm instruction **atomic read-modify-write**, ví dụ atomic increment, compare-and-swap, load-reserved/store-conditional hoặc những dạng khác. Nhưng:

- Không phải mọi loại dữ liệu/kích thước/căn chỉnh đều hỗ trợ giống nhau.
- Dùng lệnh atomic không tự giải quyết **mọi bất biến trên nhiều biến**.
- Compiler và ngôn ngữ có **memory model** riêng; nên dùng primitive atomic được cung cấp đúng cách thay vì tự chèn instruction bất kỳ.

### 26.3. Memory fence/barrier

Một số instruction đồng bộ giúp giới hạn cách hệ thống sắp xếp/quan sát thao tác bộ nhớ. Không phải mọi ISA có cùng **memory ordering mặc định**. Vì thế code concurrent “chạy đúng” trên một CPU có thể không bảo đảm đúng trên CPU khác nếu chương trình thiếu ràng buộc đồng bộ.

**Quy tắc:** mô tả thuật toán đồng thời theo mô hình bộ nhớ của **ngôn ngữ** và dùng primitive tương ứng, sau đó kiểm tra tương thích ISA và runtime. Không dựa vào “tôi thấy thứ tự lệnh trong assembly” để kết luận hai core quan sát dữ liệu cùng thứ tự.

## 27. Bảo mật khi mã máy và dữ liệu gặp nhau

Máy tính thực thi byte mã máy nên các hệ thống cần phân biệt **dữ liệu** với **vùng được phép thực thi**.

### 27.1. Quyền R/W/X

Hệ điều hành và MMU thường hỗ trợ quyền đọc (**R**), ghi (**W**) và thực thi (**X**) cho những vùng bộ nhớ. Một chính sách như **W^X** tránh để một vùng vừa ghi được vừa thực thi cùng lúc theo mô hình triển khai phù hợp.

Điều này có thể giảm một số rủi ro từ việc dữ liệu bị ghi đè rồi thực thi như instruction, nhưng **không ngăn được mọi tấn công**.

### 27.2. ASLR, NX và control-flow integrity

Những lớp bảo vệ thường gặp:

- **NX/XD**: đánh dấu trang không thực thi.
- **ASLR**: thay đổi vị trí một số vùng địa chỉ giữa các lần chạy.
- **Stack canary**: phát hiện một số dạng ghi đè stack.
- **CFI/CET/PAC** hoặc các cơ chế tương ứng: nhằm hạn chế một số dạng điều khiển luồng thực thi trái phép, tùy nền tảng.

Các biện pháp phụ thuộc OS, compiler, phần cứng, cấu hình và có **giới hạn bảo vệ**. Phòng ngừa lỗi bộ nhớ và thiết kế quyền đúng vẫn rất quan trọng.

### 27.3. Mã máy hợp lệ không đồng nghĩa an toàn

Một chuỗi byte có thể giải mã thành instruction hoàn toàn hợp lệ nhưng vẫn:

- Truy cập dữ liệu trái quyền.
- Gọi syscall không được phép.
- Làm chương trình treo.
- Rò rỉ thông tin qua đầu ra hoặc side channel.

Vì vậy **tính hợp lệ của encoding** khác với **tính đúng và an toàn của chương trình**. Nếu chạy mã không tin cậy (ví dụ hệ thống chấm bài), cần cách ly môi trường thực thi, giới hạn tài nguyên và quyền.

## 28. Hiệu năng ở mức instruction: đếm lệnh chỉ là bước đầu

Đối với một chương trình, người ta có thể quan sát:

- **Instruction count**: tổng số instruction kiến trúc đã thực hiện.
- **CPI (cycles per instruction)**: số chu kỳ trung bình trên mỗi instruction theo định nghĩa phép đo.
- **Clock frequency**: chu kỳ đồng hồ mỗi giây.
- **Cache miss, branch misprediction, stall** và các sự kiện khác.

Mô hình hiệu năng đơn giản:

\[
T \approx \frac{I\cdot CPI}{f},
\]

trong đó:

- \(I\) là số instruction động thực hiện.
- \(CPI\) là số chu kỳ trung bình trên mỗi instruction.
- \(f\) là tần số chu kỳ/giây.

Mô hình này hữu ích để giải thích **nguyên nhân** thời gian thay đổi, nhưng không phải dự đoán chính xác cho mọi CPU: tần số có thể thay đổi, có thực thi bất đồng bộ, sleep, I/O, contention và khối lượng công việc nền.

### 28.1. Instruction tĩnh và động

Chương trình Tiny-16 có:

- **8 instruction tĩnh** trong mã.
- **14 instruction động** được thực hiện khi bắt đầu bằng R0 = 3.

Một vòng lặp chỉ có 3 instruction trong thân có thể tạo hàng triệu instruction động. Vì vậy kích thước binary nhỏ không đồng nghĩa lượng CPU cần dùng luôn nhỏ.

### 28.2. CPI không phải thuộc tính cố định của một ISA

CPI phụ thuộc workload, phụ thuộc dữ liệu, cache, pipeline và vi kiến trúc. Một lệnh đọc RAM khi cache miss có thể tốn thời gian khác với cùng lệnh khi dữ liệu đã ở L1.

Thậm chí đo CPI còn cần làm rõ công cụ thống kê đang đếm **retired instructions** hay một loại sự kiện khác.

### 28.3. Tối ưu thuật toán có thể quan trọng hơn từng lệnh

Nếu đổi thuật toán tìm kiếm từ quét O(n) sang bảng băm O(1) kỳ vọng, số thao tác ở quy mô lớn có thể giảm mạnh hơn việc tiết kiệm một instruction trong một vòng lặp đang thiết kế kém.

Khi tối ưu cần xét:

1. Tính đúng nghiệp vụ.
2. Thuật toán và cấu trúc dữ liệu.
3. Truy cập dữ liệu/cache và I/O.
4. Cách compiler biên dịch.
5. Instruction/microarchitecture sau khi profile.

Không mặc nhiên viết hợp ngữ để giải quyết một điểm nghẽn do cơ sở dữ liệu hoặc mạng gây ra.

## 29. Disassembler và debugger giúp đọc những gì máy có thể thực thi

**Disassembler** phân tích các byte mã máy theo ISA đã chọn và tạo lại một biểu diễn hợp ngữ. Nó có ích để:

- Kiểm tra compiler đã phát instruction nào.
- Lần theo luồng điều khiển của binary.
- Phân tích lỗi và crash dump.
- Hiểu calling convention, stack và vùng lưu dữ liệu.

**Debugger** có thể đặt breakpoint, từng bước theo source hoặc instruction, xem register, PC và bộ nhớ theo khả năng của công cụ.

### 29.1. Những câu hỏi nên hỏi khi xem assembly thật

- Đây là ISA và chế độ 32/64-bit nào?
- Byte thuộc **code** hay **data**?
- Địa chỉ đang xem là **file offset** hay **địa chỉ ảo**?
- Có symbol/relocation hoặc debug information không?
- Các register đang được dùng theo ABI nào?
- Compiler có tối ưu, inline hoặc loại bỏ biến không?
- Lệnh có đặc quyền hay yêu cầu extension không?

### 29.2. Disassemble không khôi phục nguyên văn mã nguồn

Từ machine code, có thể suy ra nhiều hành vi, nhưng thường **không thể khôi phục chắc chắn**:

- Tên biến và comment gốc.
- Cấu trúc hàm cấp cao ban đầu.
- Mục đích nghiệp vụ.
- Các kiểu cấp cao đã bị tối ưu mất.

Decompilation là suy diễn một biểu diễn cấp cao **tương đương theo bằng chứng hiện có**, không phải phép đảo chính xác của compiler.

### 29.3. Địa chỉ ở debugger không phải giá trị bất biến

Do ASLR, dynamic linking, cập nhật binary và cách bố trí bộ nhớ, địa chỉ của một hàm ở lần chạy này có thể khác lần chạy khác. Cần gắn địa chỉ với **phiên bản binary, process và map vùng nhớ** đang điều tra.

## 30. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “CPU chạy trực tiếp file Python” | Thường có runtime/bytecode/JIT hoặc tầng khác | Xem đường thực thi của bản triển khai cụ thể |
| “Lệnh máy là từ khóa ADD” | Mnemonic chỉ là ký hiệu assembly | Lệnh máy có encoding bit/byte theo ISA |
| “Mỗi dòng C thành một lệnh máy” | Compiler tối ưu, inline, tạo nhiều/không instruction | Xem mã build thực tế |
| “ISA chỉ là danh sách opcode” | Còn thanh ghi, trạng thái, ngữ nghĩa, memory model | Đọc đặc tả ISA |
| “ISA là microarchitecture” | Một ISA có thể có nhiều CPU khác nhau | Tách hợp đồng và hiện thực |
| “Cùng ISA là chạy được mọi executable” | ABI/OS/format/extension khác | Kiểm tra toàn bộ môi trường |
| “Immediate 20 nghĩa là địa chỉ 20” | Giá trị và địa chỉ có thể khác | Đọc addressing mode |
| “PC luôn tăng một byte” | Phụ thuộc ISA và biểu diễn PC | Nêu đơn vị PC cụ thể |
| “RISC có ít lệnh nên luôn nhanh” | Số lệnh, CPI và workload đều quan trọng | Benchmark công bằng trên workload |
| “x86-64 luôn giải mã một byte/lệnh” | Mã instruction biến độ dài | Theo quy tắc decoder |
| “AArch64, ARM 32 và RISC-V là một” | Là các ISA/chế độ khác | Xác định đích cụ thể |
| “Pseudo-instruction là opcode thật” | Có thể mở rộng thành instruction khác | Xem output assembler |
| “`.data` là lệnh CPU” | Là directive theo assembler | Phân biệt directive và instruction |
| “Object file = executable” | Object có thể cần liên kết/relocation | Phân biệt compile/assemble/link |
| “Entry point luôn là main” | Runtime/loader có bước khởi động | Xem ABI và entry point |
| “Cùng số địa chỉ là cùng ô RAM mọi tiến trình” | Không gian ảo có cách ánh xạ khác | Xem OS/MMU |
| “Một ADD 8 bit luôn bằng cộng số nguyên toán học” | Có bề rộng cố định và overflow/wrap | Xem ngữ nghĩa số |
| “Dùng atomic là mọi thứ đa luồng đều đúng” | Còn memory ordering và bất biến nhiều biến | Thiết kế đồng bộ theo hợp đồng |
| “Opcode hợp lệ nghĩa là chương trình an toàn” | Có thể làm sai quyền, rò dữ liệu, treo | Kết hợp bảo vệ và kiểm thử |
| “Ít instruction hơn luôn nhanh hơn” | CPI, cache, branch và clock khác | Profile/benchmark |
| “Disassembler trả lại mã nguồn gốc” | Tên, comment, cấu trúc có thể mất | Coi đây là biểu diễn suy diễn |

## 31. Bài tập tự luyện

### Bài 1 — Ba tầng khác nhau

Hãy giải thích sự khác nhau giữa:

1. Mã nguồn C/Python.
2. Văn bản assembly.
3. Dãy byte machine code.

Nếu có file `program.bin` mà không biết ISA, có thể xác định chắc mọi byte là opcode không?

### Bài 2 — ISA và microarchitecture

Hai bộ xử lý cùng chạy binary RISC-V tương thích nhưng một bộ nhanh gấp đôi bộ kia trong một benchmark. Điều đó có mâu thuẫn với việc chúng hỗ trợ cùng ISA không? Hãy chỉ ra ba đặc điểm phần cứng có thể tạo chênh lệch.

### Bài 3 — Giải mã Tiny-16

Cho word `0x1807`. Hãy tách `opcode`, `rd`, `rs`, `immediate` và diễn đạt ý nghĩa theo Tiny-16.

*Đối chiếu:* `opcode=1` (LDI), `rd=2` (R2), `rs=0` (không dùng), `immediate=7`. Nghĩa: `LDI R2, 7`.

### Bài 4 — Tự mã hóa

Viết word hex và hai byte của:

1. `LDI R3, 255`.
2. `ADD R0, R3`.
3. `STORE R2, [32]`.
4. `JMP 7`.

*Đối chiếu:* `0x1CFF`, `0x2300`, `0x5820`, `0x7007`. Mỗi word lưu byte cao trước.

### Bài 5 — Immediate hay địa chỉ?

Vì sao `LDI R0, 20` và `LOAD R0, [20]` không tương đương? Nếu `memory[20] = 6`, R0 nhận giá trị nào ở từng trường hợp?

### Bài 6 — Bảng theo vết

Trong chương trình tính tổng 3 + 2 + 1, `JNZ R0, 3` được thực hiện mấy lần? Nó nhảy về chỉ số 3 ở những lần nào? Tại sao có 8 lệnh tĩnh nhưng 14 lệnh động?

*Đối chiếu:* JNZ chạy ba lần; hai lần đầu nhảy, lần cuối khi R0 = 0 thì đi tiếp.

### Bài 7 — Biên của vòng lặp

Nếu sửa lệnh đầu thành `LDI R0, 0`, liệu chương trình Tiny-16 có tính tổng rỗng bằng 0 theo đặc tả không? Hãy dùng quy tắc SUB modulo 256 để giải thích và đề xuất cách sửa thuật toán ở mức điều khiển vòng lặp.

### Bài 8 — Theo vết overflow

Giả sử Tiny-16 có R0 = 250, R1 = 10 rồi thực hiện `ADD R0, R1`. R0 nhận mấy? Đó có phải kết quả toán học 260 không? Nếu bài toán đòi tổng chính xác, cần đổi điều gì?

### Bài 9 — Viết interpreter

Mở rộng Tiny-16 thêm opcode `0x9` là `XOR Rd, Rs`. Hãy mô tả mã hóa, ngữ nghĩa 8 bit và vị trí cập nhật trong `run_tiny16`. Cho một ca kiểm thử có hai giá trị xác định.

### Bài 10 — Địa chỉ nhảy không hợp lệ

Một chương trình chỉ có 4 lệnh nhưng chứa `JMP 200`. Interpreter Tiny-16 ở bài sẽ hành xử ra sao khi PC = 200? Tại sao phải kiểm tra PC trước fetch?

### Bài 11 — Đọc một đoạn RISC-V

Giải thích:

~~~asm
addi a0, zero, 5
add  a0, a0, a1
~~~

Nếu trước đó `a1=7`, giá trị `a0` sau lệnh thứ hai là bao nhiêu theo mô hình cộng tương ứng? Dòng đầu có đọc RAM địa chỉ 5 không?

### Bài 12 — Pseudo-instruction

Vì sao `ret` trên RISC-V là ví dụ tốt để phân biệt **hợp ngữ tiện dụng** với **opcode ISA**? Mô tả vai trò của `ra` theo calling convention.

### Bài 13 — Object và linker

File A có lệnh gọi `compute`, nhưng `compute` được định nghĩa ở file B. Ai giải quyết symbol và relocation? Vì sao assembler không phải lúc nào cũng biết địa chỉ cuối của hàm?

### Bài 14 — Loader và runtime

Khi gọi một executable được biên dịch từ C, CPU có nhất thiết chạy thẳng vào dòng đầu của `main` không? Nêu vai trò của loader, entry point và runtime startup.

### Bài 15 — ABI

Một hàm hợp ngữ sửa một thanh ghi mà ABI yêu cầu phải được bảo toàn qua lời gọi. Code có thể vẫn assemble thành công không? Tại sao việc gọi nó từ C/C++ lại có thể lỗi khó phát hiện?

### Bài 16 — Quyền hệ điều hành

Tại sao user process không thể tự đọc mọi địa chỉ kernel hoặc sửa bảng trang chỉ bằng việc viết một opcode hợp lệ? Hãy phân biệt ISA hỗ trợ instruction đặc quyền với việc ứng dụng có quyền chạy instruction đó.

### Bài 17 — Cache và địa chỉ

Phân biệt cache miss, page fault và out-of-bounds. Trường hợp nào nhất thiết là lỗi của thuật toán C/C++ ngay cả khi hardware tình cờ có trang RAM tương ứng?

### Bài 18 — Endianness

Giá trị `0x12345678` được lưu theo big-endian và little-endian thành bốn byte nào? Vì sao giao thức mạng phải xác định byte order?

### Bài 19 — Hiệu năng

Hai CPU có số instruction động và tần số đồng hồ khác nhau. Hãy giải thích vì sao không thể kết luận CPU ít instruction hơn chắc nhanh hơn. Dùng mô hình \(T \approx I\cdot CPI/f\) minh họa với những con số giả định.

### Bài 20 — Đồng thời

Hai thread cùng thực hiện LOAD–ADD–STORE để tăng bộ đếm. Hãy cho ví dụ tạo lost update và đề xuất cách đồng bộ phù hợp. Lệnh atomic có tự đảm bảo đúng mọi bất biến trong giao dịch nhiều bảng DB không?

### Bài 21 — Bảo mật

Giải thích sự khác nhau giữa “byte mã hóa thành instruction hợp lệ” và “chương trình an toàn”. Vai trò của quyền vùng nhớ, syscall, ASLR và cách ly khi chạy mã không tin cậy là gì?

### Bài 22 — Từ thuật toán tới instruction

Một thuật toán tìm kiếm dùng O(n²) phép so sánh ở quy mô lớn. Viết lại chính thuật toán ấy bằng hợp ngữ có làm bậc độ phức tạp đổi thành O(n) không? Hãy đề xuất điều cần tối ưu trước.

## 32. Quy trình kiểm tra một chương trình ở mức máy

Khi học, debug hoặc đánh giá một đoạn assembly/binary, hãy đi theo thứ tự:

1. **Xác định nguồn gốc**: mã nguồn, assembly, object hay executable?
2. **Xác định ISA và chế độ**: x86-64, AArch64, RISC-V, extension nào?
3. **Xác định ABI/OS**: gọi hàm, syscall, tệp thực thi, endianness.
4. **Xác định dữ liệu và mã**: vùng `.text`, `.data`, symbol, relocation?
5. **Đọc PC và các register liên quan**: đâu là toán hạng, đâu là kết quả?
6. **Giải thích opcode theo ISA**: không đoán từ mnemonic giống nhau giữa các ISA.
7. **Theo vết nhánh**: điều kiện, địa chỉ đích, vòng lặp, call/return.
8. **Kiểm tra load/store**: địa chỉ, bề rộng, alignment, quyền truy cập.
9. **Kiểm tra overflow và so sánh có dấu/không dấu**.
10. **Đối chiếu chức năng với đặc tả**: chạy được không có nghĩa trả đúng.
11. **Kiểm tra tài nguyên**: cache, bộ nhớ, stack, vòng lặp, OS I/O.
12. **Kiểm tra đồng thời và bảo mật**: atomic, memory ordering, quyền X/W.
13. **Dùng debugger/disassembler đúng cấu hình**: chú ý tối ưu compiler và ASLR.
14. **Đo số lệnh động, thời gian và cache khi cần**: đừng suy hiệu năng chỉ từ byte mã.
15. **Ghi rõ giới hạn bằng chứng**: mô phỏng, suy luận trên ISA, benchmark hay chạy trên phần cứng thật?

## Ghi nhớ

- **Lệnh máy** là thao tác có ngữ nghĩa và encoding được định nghĩa bởi ISA. **Hợp ngữ** là cách biểu diễn bằng mnemonic/label dễ đọc hơn; assembler chuyển nó thành machine bytes và metadata tương ứng.
- **ISA** định nghĩa hợp đồng kiến trúc; **microarchitecture** là cách CPU hiện thực hợp đồng ấy bằng pipeline, cache, execution units và cơ chế tối ưu.
- CPU dùng trạng thái như **PC, thanh ghi, bộ nhớ** để fetch, decode và execute. Chỉ số PC, kích thước instruction và cách địa chỉ hóa **phụ thuộc ISA**.
- Một giá trị **immediate** khác với **dữ liệu tại địa chỉ**. Một instruction load/store cần đọc đúng loại địa chỉ, kích thước và quyền.
- ISA giả định **Tiny-16** cho thấy cách encode bit thành byte, dùng label và chạy nhánh. Nó **không phải mã lệnh của x86-64, AArch64 hay RISC-V**.
- **Compiler, assembler, linker, loader, runtime và ABI** có trách nhiệm khác nhau; một executable là sản phẩm của cả chuỗi, không chỉ của phép đổi mnemonic thành opcode.
- **Lệnh tĩnh** khác **lệnh động**. Instruction count, CPI, cache, branch và tần số cùng ảnh hưởng hiệu năng; ít lệnh hoặc ngôn ngữ gần máy hơn **không tự bảo đảm nhanh hơn**.
- **Tràn số, đồng thời, bộ nhớ ảo, đặc quyền và bảo mật** là những phần của việc hiểu máy thực thi; encoding hợp lệ chưa chứng minh thuật toán hay hệ thống đúng.
- **Khi phân tích mã máy, luôn ghi rõ ISA, ABI, OS, định dạng, chế độ thực thi và nguồn bằng chứng** thay vì suy từ một chuỗi hex không có ngữ cảnh.

**Câu hỏi tự kiểm tra:** Cho một file chỉ chứa dãy byte `10 03 14 00 18 01 24 00 32 00 60 03 54 14 80 00`, bạn cần những thông tin gì để biết đó là mã lệnh hay dữ liệu? Nếu đó là Tiny-16, hãy giải mã, lần vết PC và các register, chứng minh byte dữ liệu 20 bằng 6 và giải thích vì sao không thể lấy kết luận đó áp dụng trực tiếp cho CPU x86-64 hoặc RISC-V.

