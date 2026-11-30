# Lệnh số học, logic, so sánh và chuyển kiểu dữ liệu

CPU thực hiện chương trình bằng các lệnh thao tác trên bit: cộng, trừ, nhân, chia, AND, OR, XOR, dịch bit, so sánh và chuyển đổi cách biểu diễn dữ liệu. Các lệnh này là nền tảng của biểu thức trong ngôn ngữ lập trình, phép tính địa chỉ, điều kiện rẽ nhánh, xử lý bit và chuyển dữ liệu giữa các kiểu.

Bài học thuộc chương **Tập lệnh và hợp ngữ** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối biểu diễn nhị phân, thanh ghi, ALU, tập lệnh và cách trình biên dịch biến biểu thức thành lệnh máy. Khi hiểu các thao tác ở mức bit, bạn có thể đọc hợp ngữ, phát hiện lỗi tràn số, phân biệt phép so sánh có dấu/không dấu và giải thích vì sao cùng một chuỗi bit có thể mang nhiều ý nghĩa tùy kiểu dữ liệu.

Sau bài này, bạn có thể:

- Nhận diện các nhóm lệnh số học và logic thường gặp.
- Giải thích cách phép toán số nguyên hoạt động trên độ rộng bit cố định.
- Phân biệt carry/borrow với signed overflow.
- Dùng phép AND, OR, XOR và shift để thao tác bit và tạo mặt nạ.
- Phân biệt so sánh có dấu và không dấu, cùng các cờ trạng thái thường gặp.
- Giải thích sign extension, zero extension, truncation và chuyển đổi số nguyên/số thực.
- Đọc ví dụ RISC-V và x86, đồng thời nhận ra khác biệt giữa ISA.

## 1. Toán hạng, độ rộng và ALU

Lệnh máy có opcode và thông tin về toán hạng. Một lệnh số học có thể lấy dữ liệu từ thanh ghi, hằng số immediate hoặc bộ nhớ tùy ISA. Nhiều kiến trúc RISC dùng mô hình load/store: lệnh số học thao tác trên thanh ghi, còn lệnh load/store riêng truy cập bộ nhớ.

Ví dụ ký hiệu tổng quát:

```text
ADD R3, R1, R2     ; R3 = R1 + R2
SUB R4, R3, #5     ; R4 = R3 - 5
AND R5, R1, R2     ; R5 = R1 AND R2 theo từng bit
```

Tên thanh ghi, thứ tự toán hạng, ký hiệu immediate và cách ghi chú phụ thuộc assembler. Ví dụ trên dùng cú pháp giả lập để giải thích ý tưởng, không phải một ISA cụ thể.

### 1.1. Độ rộng toán hạng quyết định cách diễn giải

Một thanh ghi 8 bit chỉ chứa được 256 mẫu bit; thanh ghi 32 bit chứa được 2^32 mẫu. Cùng mẫu bit có thể được hiểu là số không dấu, số bù hai có dấu, ký tự hoặc mặt nạ bit.

| Độ rộng | Số mẫu bit | Miền không dấu | Miền bù hai có dấu |
| ---: | ---: | ---: | ---: |
| 8 bit | 256 | 0 đến 255 | -128 đến 127 |
| 16 bit | 65.536 | 0 đến 65.535 | -32.768 đến 32.767 |
| 32 bit | 2^32 | 0 đến 2^32 - 1 | -2^31 đến 2^31 - 1 |
| 64 bit | 2^64 | 0 đến 2^64 - 1 | -2^63 đến 2^63 - 1 |

ALU thực hiện phép toán trên các bit với độ rộng do lệnh và kiến trúc quy định. Phần cứng không tự biết một mẫu bit là số âm hay số dương; cách diễn giải phụ thuộc opcode, cờ trạng thái và kiểu dữ liệu mà chương trình sử dụng.

### 1.2. Cùng phép cộng, khác kiểu dữ liệu

Với 8 bit:

```text
  1111 1111
+ 0000 0001
-----------
1 0000 0000
```

Nếu chỉ giữ 8 bit thấp, kết quả là `0000 0000`; bit thứ chín bị loại khỏi kết quả 8 bit. Nếu diễn giải toán hạng là không dấu, phép tính 255 + 1 vượt miền 0..255. Nếu diễn giải theo bù hai có dấu, mẫu đầu vào `1111 1111` là -1, nên phép tính là -1 + 1 = 0 và kết quả 8 bit hoàn toàn hợp lệ.

Điều này cho thấy phải xét đồng thời độ rộng và cách diễn giải, không chỉ nhìn các bit kết quả.

## 2. Lệnh số học

Lệnh số học thực hiện các phép tính số nguyên hoặc số thực. Các nhóm thường gặp gồm cộng, trừ, nhân, chia, tăng/giảm, cộng có carry và các biến thể immediate.

### 2.1. Cộng và trừ

Các lệnh cơ bản:

| Lệnh tổng quát | Ý nghĩa |
| --- | --- |
| `ADD Rd, Rs1, Rs2` | Rd nhận Rs1 + Rs2 |
| `ADDI Rd, Rs1, imm` | Rd nhận Rs1 + hằng số immediate |
| `SUB Rd, Rs1, Rs2` | Rd nhận Rs1 - Rs2 |
| `INC Rd` | Tăng Rd lên 1 trên ISA có lệnh riêng |
| `DEC Rd` | Giảm Rd đi 1 trên ISA có lệnh riêng |

Một số ISA không có INC/DEC hoặc không dùng chúng trong mọi trường hợp; compiler có thể dùng ADD/SUB với immediate. Cần đọc tập lệnh cụ thể để biết lệnh có cập nhật flags hay không.

Ví dụ:

```text
R1 = 20
R2 = 7
ADD R3, R1, R2     ; R3 = 27
SUB R4, R1, R2     ; R4 = 13
```

### 2.2. Cộng/trừ nhiều word với carry hoặc borrow

Khi số nguyên rộng hơn thanh ghi, chương trình có thể chia số thành nhiều word. Lệnh cộng có carry (*add with carry*) dùng cờ carry từ phép cộng trước để cộng tiếp word cao. Lệnh trừ có borrow tương tự dùng trạng thái mượn.

Ví dụ cộng hai số 16 bit bằng hai word 8 bit:

```text
A = 0x01FF
B = 0x0002

Word thấp: 0xFF + 0x02 = 0x01, carry = 1
Word cao:  0x01 + 0x00 + carry = 0x02

Kết quả: 0x0201
```

Trên một số ISA có các lệnh như ADC (add with carry) và SBB (subtract with borrow). Cách định nghĩa cờ carry/borrow khác nhau giữa một số kiến trúc, nhất là đối với phép trừ; phải xem tài liệu ISA thay vì suy đoán chỉ từ tên cờ.

### 2.3. Nhân

Phép nhân hai số n bit có thể tạo kết quả tới 2n bit. ISA có thể cung cấp:

- Lệnh trả về phần thấp của tích.
- Lệnh trả về phần cao của tích.
- Lệnh nhân có dấu và không dấu riêng.
- Lệnh nhân immediate hoặc lệnh nhân có toán hạng ngầm định.

Nếu chỉ giữ phần thấp, kết quả bị cắt theo độ rộng đích. Điều này có thể đúng theo modulo của số học không dấu, nhưng có thể làm mất thông tin nếu chương trình cần toàn bộ tích.

Ví dụ:

```text
12 × 10 = 120
0xFF × 0x02 = 0x01FE  ; tích đầy đủ của hai giá trị không dấu 8 bit
```

Trong ví dụ thứ hai, 0xFE là 8 bit thấp và 0x01 là 8 bit cao.

### 2.4. Chia và phần dư

Các lệnh chia thường có biến thể signed/unsigned:

| Phép toán | Ý nghĩa |
| --- | --- |
| RISC-V `div` / `divu` | `div` chia có dấu; `divu` chia không dấu (M extension) |
| x86 `idiv` / `div` | `idiv` chia có dấu; `div` chia không dấu |
| RISC-V `rem` / `remu` | Phần dư có dấu / không dấu (M extension) |

Ví dụ không dấu: 17 chia 5 có thương 3, dư 2. Với số âm, quy tắc làm tròn thương và dấu phần dư cần được xác định theo ISA hoặc ngôn ngữ. Trong C hiện đại, phép chia số nguyên bỏ phần lẻ theo hướng về 0; phần dư thỏa `a == (a / b) * b + a % b` khi phép chia hợp lệ.

Chia cho 0 không phải một phép tính hợp lệ trong C; hành vi ở mức chương trình là undefined behavior. Ở mức ISA, lệnh có thể phát sinh exception, trap hoặc có kết quả được kiến trúc định nghĩa riêng. Trường hợp số nguyên có dấu nhỏ nhất chia cho -1 cũng cần chú ý vì thương không biểu diễn được trong cùng độ rộng.

### 2.5. Ví dụ trên RISC-V

RISC-V cơ bản là kiến trúc load/store. Các phép toán số nguyên cơ bản nằm trong RV32I/RV64I; các lệnh nhân/chia số nguyên nằm trong phần mở rộng M.

```asm
addi t0, zero, 20    # t0 = 20
addi t1, zero, 7     # t1 = 7
add  t2, t0, t1      # t2 = 27
sub  t3, t0, t1      # t3 = 13

# Khi có phần mở rộng M:
mul  t4, t0, t1      # phần thấp của tích
div  t5, t0, t1      # chia có dấu
divu t6, t0, t1      # chia không dấu
rem  a0, t0, t1      # phần dư có dấu
remu a1, t0, t1      # phần dư không dấu
```

Ví dụ trên dùng cú pháp GNU assembler cho RISC-V. Nếu target chỉ hỗ trợ RV32I/RV64I mà không có M extension, các lệnh nhân/chia trong phần ví dụ sẽ không hợp lệ.

## 3. Carry, borrow và signed overflow

Phép toán số nguyên độ rộng cố định có thể tạo ra kết quả toán học nằm ngoài miền biểu diễn. CPU có thể ghi phần kết quả thấp vào thanh ghi và cập nhật các cờ trạng thái để phần mềm biết điều gì đã xảy ra.

### 3.1. Carry và borrow

Với phép cộng không dấu, **carry** cho biết có bit nhớ vượt ra ngoài bit cao nhất. Ví dụ 8 bit:

```text
  255 = 1111 1111
+   1 = 0000 0001
-----------------
  256 = 1 0000 0000

Kết quả 8 bit = 0000 0000
Carry out      = 1
```

Với phép trừ không dấu, có thể cần một **borrow** (mượn) khi số bị trừ nhỏ hơn số trừ. Một số kiến trúc biểu diễn trạng thái này qua carry flag theo quy ước riêng; ví dụ x86 đặt CF khi phép trừ cần borrow.

### 3.2. Signed overflow

Với số bù hai có dấu, **overflow** xảy ra khi kết quả toán học nằm ngoài miền giá trị có dấu của độ rộng đang dùng.

Ví dụ 8 bit:

```text
  127 = 0111 1111
+   1 = 0000 0001
-----------------
 -128 = 1000 0000  (mẫu bit sau khi giữ 8 bit)
```

Kết quả toán học đúng là 128, nhưng 128 không nằm trong miền -128..127. Mẫu bit kết quả được diễn giải thành -128, nên cờ signed overflow được bật trên các kiến trúc có cờ này.

Carry và signed overflow là hai khái niệm khác nhau:

| Phép tính 8 bit | Carry out | Signed overflow |
| --- | --- | --- |
| 255 + 1 (không dấu) | Có | Không, nếu diễn giải hai mẫu là -1 + 1 |
| 127 + 1 (có dấu) | Không | Có |
| 1 + 1 | Không | Không |

Không thể dùng carry flag thay cho overflow flag hoặc ngược lại. Một phép tính có thể bật một cờ, cả hai cờ hoặc không cờ nào.

### 3.3. Các cờ trạng thái thường gặp

Trên kiến trúc có status flags, một số cờ phổ biến:

| Cờ | Ý nghĩa khái quát |
| --- | --- |
| ZF (Zero) | Kết quả bằng 0 |
| CF (Carry) | Carry trong phép cộng hoặc trạng thái carry/borrow theo quy ước ISA |
| OF (Overflow) | Tràn theo cách diễn giải số có dấu |
| SF (Sign) | Sao chép bit dấu của kết quả |
| PF (Parity) | Chẵn/lẻ số bit 1 trong một phần kết quả trên một số ISA |

Không phải ISA nào cũng có thanh ghi flags. x86 dùng EFLAGS/RFLAGS; RISC-V không có một thanh ghi cờ số học tổng quát như vậy. RISC-V thường tạo kết quả so sánh thành 0/1 trong thanh ghi hoặc dùng branch trực tiếp.

### 3.4. Phần mềm xử lý overflow

Tùy yêu cầu, chương trình có thể:

- Kiểm tra cờ hoặc dùng lệnh có điều kiện để phát hiện overflow.
- Dùng kiểu số rộng hơn nếu cần chứa kết quả.
- Dùng số học không dấu modulo khi wraparound là hành vi mong muốn.
- Kiểm tra giới hạn trước phép tính.
- Dùng thư viện số nguyên lớn khi cần độ chính xác vượt độ rộng máy.

Trong C, tràn số nguyên **không dấu** được định nghĩa theo modulo 2^N. Ngược lại, tràn số nguyên **có dấu** là undefined behavior theo chuẩn C; compiler có thể tối ưu dựa trên giả định rằng chương trình không tạo ra signed overflow. Không nên dựa vào việc CPU cụ thể thường giữ phần bit thấp để kết luận chương trình C có kết quả wraparound hợp lệ.

## 4. Lệnh logic và thao tác bit

Lệnh logic thao tác độc lập trên từng bit của toán hạng. Chúng thường dùng để bật, tắt, đảo hoặc kiểm tra các bit trong cờ, thanh ghi điều khiển, bitmap, quyền truy cập và trường dữ liệu đóng gói.

### 4.1. AND, OR, XOR và NOT

Bảng chân trị cho từng cặp bit:

| A | B | A AND B | A OR B | A XOR B |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

- **AND:** kết quả là 1 khi cả hai bit đều bằng 1.
- **OR:** kết quả là 1 khi ít nhất một bit bằng 1.
- **XOR:** kết quả là 1 khi hai bit khác nhau.
- **NOT:** đảo từng bit 0 thành 1 và 1 thành 0 trong độ rộng toán hạng.

Ví dụ 8 bit:

```text
A = 1100 1010
B = 1010 0110

A AND B = 1000 0010
A OR  B = 1110 1110
A XOR B = 0110 1100
NOT A  = 0011 0101
```

NOT phụ thuộc độ rộng. Nếu chỉ xét 8 bit, NOT của 1100 1010 là 0011 0101; nếu phép toán được thực hiện trên 32 bit sau integer promotion, kết quả có 32 bit và cần mask nếu chỉ muốn giữ 8 bit thấp.

### 4.2. Dùng mask để bật, tắt và đảo bit

Giả sử một byte cấu hình có các cờ:

```text
bit 0: enabled
bit 1: verbose
bit 2: encrypted
bit 3: reserved
```

Các thao tác thường dùng:

| Mục tiêu | Biểu thức | Ý nghĩa |
| --- | --- | --- |
| Bật bit k | `x = x OR (1 << k)` | Bit k thành 1, các bit khác giữ nguyên |
| Tắt bit k | `x = x AND NOT (1 << k)` | Bit k thành 0 |
| Đảo bit k | `x = x XOR (1 << k)` | 0 thành 1, 1 thành 0 |
| Kiểm tra bit k | `(x AND (1 << k)) != 0` | Kiểm tra bit k có bằng 1 không |

Ví dụ:

```c
uint32_t flags = 0;
const uint32_t ENCRYPTED = 1u << 2;
const uint32_t VERBOSE   = 1u << 1;

flags |= ENCRYPTED;        // bật bit 2
flags &= ~VERBOSE;         // tắt bit 1
if ((flags & ENCRYPTED) != 0) {
    /* chế độ mã hóa đang bật */
}
```

Với C, nên dùng kiểu unsigned có độ rộng xác định khi thao tác bit và kiểm tra số bit của kiểu trước khi dịch. Biểu thức `1u << k` chỉ hợp lệ khi k nằm trong miền dịch cho kiểu đã được integer promotion.

### 4.3. Trích xuất và cập nhật trường bit

Giả sử byte có trường 3 bit bắt đầu ở bit 4. Để trích xuất:

```text
field = (value >> 4) AND 0b111
```

Để cập nhật trường mà không làm thay đổi các bit khác:

```text
mask  = 0b111 << 4
value = (value AND NOT mask) OR ((new_field AND 0b111) << 4)
```

Mask giới hạn new_field trong 3 bit trước khi dịch. Cách làm này thường xuất hiện khi đọc/ghi thanh ghi thiết bị, phân tích header giao thức hoặc đóng gói dữ liệu.

### 4.4. Lệnh logic trên RISC-V

```asm
and  t0, t1, t2
or   t3, t1, t2
xor  t4, t1, t2
andi t5, t1, 15
ori  t6, t1, 8
xori a0, t1, 1
```

Các lệnh này thao tác bit trên thanh ghi; biến thể immediate dùng hằng số được mã hóa trong lệnh theo độ rộng và quy tắc sign-extension của ISA.

## 5. Dịch bit và xoay vòng

Dịch bit di chuyển các bit sang trái hoặc phải. Bit bị đẩy ra ngoài bị loại; các vị trí trống được điền theo loại phép dịch.

### 5.1. Logical shift left/right

- **Logical shift left (SLL/SHL):** dịch trái, điền 0 ở các bit thấp.
- **Logical shift right (SRL/SHR):** dịch phải, điền 0 ở các bit cao.

Ví dụ 8 bit:

```text
0010 1101 << 2 = 1011 0100
1010 1101 >> 2 = 0010 1011   (logical right)
```

Dịch trái một bit tương đương nhân 2 trong số học không dấu nếu không mất bit cao và không vượt độ rộng. Dịch phải logical trên số không dấu tương đương chia nguyên cho lũy thừa 2, làm tròn xuống.

### 5.2. Arithmetic shift right

**Arithmetic shift right (SRA/SAR)** giữ bit dấu bằng cách sao chép bit cao nhất vào các vị trí trống. Nó thường dùng để dịch phải số bù hai có dấu:

```text
8-bit -44 = 1101 0100
Arithmetic shift right 2:
             1111 0101
```

Kết quả là -11 theo cách diễn giải bù hai 8 bit trong ví dụ này. Logical shift right trên cùng mẫu bit sẽ điền 0 và cho kết quả khác.

### 5.3. Shift không phải lúc nào cũng tương đương nhân/chia

Dịch trái có thể làm mất bit cao; khi đó kết quả không còn bằng phép nhân toán học trong miền rộng hơn. Dịch phải số âm có thể có quy tắc khác giữa ngôn ngữ và ISA. Trong C, dịch phải số âm theo chuẩn C17 là implementation-defined; hành vi cụ thể cần xem chuẩn/ngôn ngữ và compiler mục tiêu. Shift count âm hoặc lớn hơn hay bằng độ rộng toán hạng sau integer promotion dẫn tới undefined behavior trong C.

### 5.4. Rotate

Một số ISA có phép **rotate**: bit bị đẩy ra ở một đầu được đưa vòng lại đầu kia, thay vì bị loại. Rotate hữu ích trong mật mã, checksum và thao tác bit cấp thấp. Rotate khác shift vì không tạo bit 0 mới; không phải ISA nào cũng có lệnh rotate riêng.

## 6. Lệnh so sánh

Lệnh so sánh xác định quan hệ giữa hai toán hạng: bằng, khác, nhỏ hơn, lớn hơn hoặc các quan hệ bao hàm bằng. Kết quả thường được dùng để rẽ nhánh, đặt một thanh ghi boolean hoặc chọn dữ liệu.

### 6.1. Compare như phép trừ không lưu kết quả

Trên x86, `CMP A, B` cập nhật flags như phép tính A - B nhưng không ghi kết quả trừ vào toán hạng. Lệnh nhánh có điều kiện đọc flags đó:

```asm
cmp eax, ebx
je  equal_label
jl  signed_less
jb  unsigned_below
```

`JE` kiểm tra bằng nhau (ZF = 1). `JL` kiểm tra nhỏ hơn có dấu (dựa trên SF và OF). `JB` kiểm tra nhỏ hơn không dấu (dựa trên CF). Các điều kiện này khác nhau vì cùng một mẫu bit có thể được hiểu theo signed hoặc unsigned.

### 6.2. So sánh có dấu và không dấu

Với 8 bit:

```text
1111 1111 = 255 nếu unsigned
1111 1111 = -1  nếu signed
0000 0001 = 1
```

Do đó:

- Không dấu: 255 > 1.
- Có dấu: -1 < 1.

Nếu dùng nhầm lệnh nhánh signed thay cho unsigned, chương trình có thể rẽ nhánh sai dù các bit đầu vào không đổi.

| Ý nghĩa | x86 ví dụ | Ghi chú |
| --- | --- | --- |
| Bằng | `JE` / `JZ` | ZF = 1 |
| Khác | `JNE` / `JNZ` | ZF = 0 |
| Nhỏ hơn có dấu | `JL` | SF khác OF |
| Lớn hơn hoặc bằng có dấu | `JGE` | SF bằng OF |
| Nhỏ hơn không dấu | `JB` / `JC` | CF = 1 |
| Lớn hơn hoặc bằng không dấu | `JAE` / `JNC` | CF = 0 |

### 6.3. So sánh trên RISC-V

RISC-V không dựa vào một thanh ghi flags tổng quát cho kết quả so sánh. Lệnh `slt` (set less than) và `sltu` ghi 1 hoặc 0 vào thanh ghi đích:

```asm
slt  t0, t1, t2     # t0 = 1 nếu t1 < t2 theo signed
sltu t3, t1, t2     # t3 = 1 nếu t1 < t2 theo unsigned
beq  t0, zero, not_less
bne  t0, zero, is_less
```

RISC-V cũng có branch trực tiếp như `beq`, `bne`, `blt`, `bge`, `bltu`, `bgeu`. Các biến thể `blt/bge` so sánh có dấu; `bltu/bgeu` so sánh không dấu.

### 6.4. So sánh số thực

So sánh dấu phẩy động có thêm trường hợp NaN (Not a Number). Theo IEEE 754, các phép so sánh có thứ tự như <, <=, >, >= với NaN thường cho kết quả false; phép != cho true. Một phép so sánh có thể có trạng thái unordered. Vì vậy, không thể áp dụng trực tiếp quy tắc so sánh số nguyên cho số thực.

## 7. Chuyển kiểu dữ liệu và chuyển độ rộng

Một phép chuyển kiểu thay đổi cách diễn giải hoặc biểu diễn giá trị. Ở mức máy, điều này có thể chỉ là đổi cách dùng cùng bit, mở rộng độ rộng, cắt bớt bit hoặc chuyển giữa định dạng số nguyên và dấu phẩy động.

### 7.1. Sign extension

Khi mở rộng số bù hai có dấu, CPU sao chép bit dấu vào các bit mới để giữ nguyên giá trị:

```text
8-bit:  1111 0100  = -12
16-bit: 1111 1111 1111 0100 = -12
```

Đây là **sign extension**. Nó thường được dùng khi tải một byte/halfword có dấu vào thanh ghi rộng hơn hoặc khi mở rộng immediate có dấu.

### 7.2. Zero extension

Với số không dấu, mở rộng bằng cách điền 0 vào các bit cao:

```text
8-bit:  1111 0100 = 244 unsigned
16-bit: 0000 0000 1111 0100 = 244
```

Đây là **zero extension**. Chọn sign extension hay zero extension phụ thuộc kiểu toán hạng nguồn và ngữ nghĩa lệnh.

### 7.3. Narrowing và truncation

Khi chuyển từ kiểu rộng sang kiểu hẹp, các bit cao có thể bị loại:

```text
16-bit: 0000 0001 0010 1101 = 301
8-bit:                 0010 1101 = 45
```

Kết quả giữ 8 bit thấp là 45. Việc cắt bit có thể làm thay đổi giá trị đáng kể. Một số ISA cung cấp lệnh lấy byte/halfword hoặc ghi thanh ghi con; một số thao tác được thực hiện bằng lệnh mask.

### 7.4. Chuyển giữa signed và unsigned

Chuyển signed sang unsigned cùng độ rộng thường giữ nguyên mẫu bit nhưng thay đổi cách diễn giải. Ví dụ 8 bit `1111 1111` là -1 signed và 255 unsigned.

Khi đổi độ rộng, phải xác định quy tắc mở rộng:

| Nguồn | Đích | Cách thường dùng |
| --- | --- | --- |
| Signed 8 bit | Signed 32 bit | Sign extension |
| Unsigned 8 bit | Unsigned 32 bit | Zero extension |
| Signed 8 bit | Unsigned 32 bit | Chuyển đổi giá trị theo modulo 2^32 trong C |
| 32 bit | 8 bit | Narrowing, giữ/cắt theo quy tắc ISA hoặc ngôn ngữ |

Đặc biệt trong C, khi chuyển một số nguyên sang kiểu unsigned N bit, giá trị được chuyển theo modulo 2^N. Khi chuyển sang kiểu signed mà giá trị không biểu diễn được, quy tắc phụ thuộc chuẩn C và implementation; không nên mặc định mọi compiler đều wrap giống nhau.

### 7.5. Chuyển số nguyên sang số dấu phẩy động

Chuyển integer sang float phải mã hóa giá trị vào định dạng dấu phẩy động (ví dụ IEEE 754 binary32/binary64). Số nguyên lớn có thể không biểu diễn chính xác vì float có số bit significand hữu hạn.

Ví dụ binary32 có 24 bit độ chính xác significand (tính cả bit ẩn với số chuẩn hóa), nên mọi số nguyên liên tiếp chỉ được biểu diễn chính xác tới 2^24; các số nguyên lớn hơn có thể bị làm tròn.

### 7.6. Chuyển số dấu phẩy động sang số nguyên

Chuyển float sang integer cần xử lý phần lẻ và giá trị ngoài miền đích. Nhiều lệnh chuyển đổi phổ biến cắt phần lẻ về 0, nhưng một số lệnh hoặc môi trường có thể dùng rounding mode khác.

Ví dụ:

```text
int( 3.9) -> 3
int(-3.9) -> -3
```

Nếu giá trị NaN, vô cực hoặc vượt miền số nguyên đích, kết quả phụ thuộc ngôn ngữ, ISA và quy tắc chuyển đổi; một số lệnh có thể báo invalid exception hoặc tạo kết quả chỉ định. Chương trình nên kiểm tra miền giá trị trước khi chuyển đổi nếu đầu vào không được bảo đảm.

### 7.7. Ví dụ chuyển kiểu trong RISC-V và x86

Trên RISC-V, các lệnh load có biến thể signed/unsigned:

```asm
lb  t0, 0(a0)     # tải byte có dấu, sign-extend
lbu t1, 0(a0)     # tải byte không dấu, zero-extend
lh  t2, 0(a0)     # tải halfword có dấu
lhu t3, 0(a0)     # tải halfword không dấu
```

Trên x86, các lệnh như `MOVSX` và `MOVZX` mở rộng có dấu/không dấu; các họ lệnh `CVT...` chuyển giữa integer và floating-point:

```asm
movsx eax, byte ptr [rdi]   ; sign-extend byte lên 32 bit
movzx ecx, byte ptr [rdi]   ; zero-extend byte lên 32 bit
cvtsi2ss xmm0, eax          ; integer signed -> float scalar
cvttss2si edx, xmm0         ; float -> integer, truncate toward zero
```

Cú pháp và các điều kiện hợp lệ phụ thuộc chế độ, kích thước toán hạng và assembler. Tên lệnh là ví dụ cụ thể để liên hệ khái niệm; không phải mọi CPU đều hỗ trợ cùng họ lệnh.

## 8. Ngôn ngữ C và các phép toán ở mức máy

Compiler ánh xạ biểu thức C sang lệnh ISA, nhưng ngữ nghĩa C có thể khác với hành vi phần cứng quan sát được. Cần phân biệt điều ngôn ngữ bảo đảm với cách một CPU cụ thể thường thực hiện.

### 8.1. Integer promotions và usual arithmetic conversions

Trong C, các kiểu integer hẹp như char và short thường được nâng lên int hoặc unsigned int trước nhiều phép toán. Sau đó, **usual arithmetic conversions** xác định kiểu chung cho hai toán hạng.

Ví dụ:

```c
unsigned int u = 1;
int s = -2;

if (s < u) {
    /* có thể không chạy: s được chuyển sang unsigned */
}
```

Trong ví dụ này, phép so sánh dùng kiểu unsigned chung theo quy tắc chuyển đổi số nguyên thông thường, nên s chuyển thành một giá trị unsigned lớn. Kết quả có thể khác trực giác nếu chỉ đọc dấu của biến nguồn.

### 8.2. Phép toán bit nên dùng kiểu unsigned

Thao tác bit trên kiểu unsigned giúp tránh nhiều vấn đề liên quan dịch bit có dấu và biểu diễn dấu. Ví dụ:

```c
#include <stdint.h>

uint32_t set_bit(uint32_t value, unsigned bit) {
    if (bit >= 32) {
        return value;
    }
    return value | (UINT32_C(1) << bit);
}
```

Hàm kiểm tra bit trước khi dịch, tránh shift count bằng hoặc vượt độ rộng kiểu. Với dữ liệu không tin cậy, cần quyết định rõ hành vi khi chỉ số bit ngoài miền: trả lỗi, giữ nguyên hoặc báo trạng thái riêng.

### 8.3. So sánh và chuyển kiểu phải có chủ ý

Khi trộn signed và unsigned, cần kiểm tra kiểu sau integer promotion. Khi chuyển float sang integer, cần kiểm tra giá trị hữu hạn và miền đích. Khi cộng số nguyên có dấu, cần bảo đảm kết quả nằm trong miền hoặc dùng kiểu rộng hơn/kiểu unsigned theo đúng mục đích.

Compiler có thể tối ưu mạnh dựa trên quy tắc ngôn ngữ. Nếu chương trình dựa vào signed overflow, shift âm hoặc ép kiểu ngoài miền mà chuẩn không định nghĩa, kết quả tối ưu hóa có thể khác điều quan sát được khi chạy bản debug.

## 9. Ví dụ tổng hợp: kiểm tra cờ và rẽ nhánh

Giả sử thanh ghi status chứa các bit:

```text
bit 0: READY
bit 1: ERROR
bit 2: BUSY
```

Logic giả lập:

```text
if (READY is set) and (ERROR is clear):
    process()
else:
    wait_or_report()
```

Có thể kiểm tra bằng mask:

```text
READY_MASK = 0000 0001
ERROR_MASK = 0000 0010

ready = (status AND READY_MASK) != 0
error = (status AND ERROR_MASK) != 0
```

Nếu ISA có lệnh test/compare và branch, compiler có thể sinh các lệnh ANDI/BEQ/BNE hoặc TEST/Jcc tùy kiến trúc. Cần xem assembly thực tế để biết compiler giữ kết quả trung gian trong thanh ghi hay dùng flags.

## 10. Hiệu năng và các lưu ý khi đọc assembly

Lệnh số học, logic và so sánh thường có độ trễ thấp, nhưng hiệu năng phụ thuộc vi kiến trúc:

- Phép cộng số nguyên đơn giản có thể có latency thấp và throughput cao.
- Nhân/chia có thể có latency khác nhau; chia thường đắt hơn cộng/trừ.
- Phụ thuộc dữ liệu giữa các lệnh có thể buộc pipeline chờ hoặc dùng forwarding.
- So sánh kết hợp branch có thể chịu branch misprediction penalty.
- Lệnh chuyển đổi giữa integer và floating-point có thể đi qua execution unit riêng.
- Truy cập bộ nhớ để lấy toán hạng có thể tốn thời gian hơn thao tác thanh ghi, đặc biệt khi cache miss.

Khi đọc assembly, hãy xác định:

1. Độ rộng toán hạng và thanh ghi đích.
2. Toán hạng được hiểu signed hay unsigned.
3. Lệnh có cập nhật flags hoặc thanh ghi trạng thái không.
4. Kết quả giữ toàn bộ hay bị cắt theo độ rộng.
5. Có sign/zero extension hoặc conversion nào xảy ra không.
6. Lệnh sau dùng kết quả hoặc flags ra sao.

Không nên kết luận một lệnh luôn mất một chu kỳ chỉ từ tên opcode. Cần xem tài liệu CPU mục tiêu và đo trên workload thật nếu mục tiêu là tối ưu hiệu năng.

## 11. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Carry và signed overflow là một.” | Carry liên quan bit nhớ/borrow của phép toán không dấu; overflow phản ánh kết quả có dấu vượt miền biểu diễn. |
| “Cùng bit pattern thì phép so sánh luôn cho cùng kết quả.” | Signed và unsigned có thể cho thứ tự khác nhau với cùng mẫu bit. |
| “AND/OR/XOR là phép toán logic chỉ trả true/false.” | Lệnh bitwise áp dụng trên từng bit của toán hạng; kết quả có thể là một word nhiều bit. |
| “Dịch trái luôn tương đương nhân 2.” | Chỉ tương đương khi không mất bit và không vi phạm miền biểu diễn/ngữ nghĩa kiểu. |
| “NOT trên byte luôn trả về một byte.” | Độ rộng thực tế của phép toán phụ thuộc kiểu toán hạng và integer promotion; có thể cần mask. |
| “Ép kiểu hẹp luôn giữ nguyên giá trị.” | Narrowing có thể cắt bit hoặc phụ thuộc quy tắc chuyển kiểu của ngôn ngữ. |
| “CPU có flags nên mọi ISA đều có flags.” | x86 có EFLAGS/RFLAGS; RISC-V dùng kết quả so sánh trong thanh ghi hoặc branch trực tiếp. |
| “Mọi ISA đều có cùng lệnh DIV hay MUL.” | Tập lệnh phụ thuộc ISA và extension; ví dụ RISC-V đặt nhân/chia số nguyên trong M extension. |
| “Phép compare đã bảo đảm điều kiện nghiệp vụ.” | Lệnh compare chỉ tạo kết quả điều kiện ở mức máy; logic chương trình phải xác định ý nghĩa nghiệp vụ. |

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Với số nguyên 8 bit không dấu, 255 + 1 cho kết quả 8 bit và carry như thế nào?

**Trả lời:** Kết quả 8 bit là 0 và carry out bằng 1.

**Câu 2.** Với số bù hai 8 bit, 127 + 1 tạo mẫu bit nào và có signed overflow không?

**Trả lời:** Mẫu bit là 1000 0000, được diễn giải thành -128; signed overflow xảy ra vì 128 nằm ngoài miền -128..127.

**Câu 3.** Muốn bật bit thứ 3 (đếm từ 0) của biến unsigned, dùng phép toán nào?

**Trả lời:** OR với mask `1u << 3`, sau khi bảo đảm chỉ số dịch hợp lệ.

**Câu 4.** Cùng mẫu 8 bit 1111 1111 được so sánh với 0000 0001 theo unsigned và signed cho kết quả thứ tự nào?

**Trả lời:** Unsigned: 255 lớn hơn 1. Signed bù hai: -1 nhỏ hơn 1.

**Câu 5.** Sign extension và zero extension khác nhau ở đâu?

**Trả lời:** Sign extension lặp bit dấu vào các bit cao để giữ giá trị có dấu; zero extension điền 0 vào bit cao để giữ giá trị không dấu.

**Câu 6.** Vì sao không nên dựa vào wraparound khi cộng hai số nguyên có dấu trong C?

**Trả lời:** Signed overflow là undefined behavior theo chuẩn C; compiler có thể tối ưu với giả định không xảy ra overflow. Muốn modulo rõ ràng, dùng kiểu unsigned phù hợp.

**Câu 7.** Khi chuyển số thực -3,9 sang số nguyên theo quy tắc cắt phần lẻ về 0, kết quả là bao nhiêu?

**Trả lời:** -3. Phần lẻ bị bỏ theo hướng về 0, không phải làm tròn xuống -4.

## Ghi nhớ

Lệnh **số học** cộng, trừ, nhân, chia và xử lý carry; lệnh **logic** thao tác từng bit; lệnh **so sánh** xác định quan hệ để tạo kết quả hoặc điều khiển nhánh; lệnh **chuyển kiểu** thay đổi độ rộng hoặc cách biểu diễn giá trị. Mỗi thao tác cần được hiểu cùng độ rộng toán hạng, signedness và quy tắc của ISA.

Khi phân tích một biểu thức, hãy lần theo mẫu bit đầu vào, phép toán, flags/kết quả và kiểu đích. Phân biệt carry với signed overflow, signed compare với unsigned compare, sign extension với zero extension và chuyển đổi số nguyên với số thực. Đây là nền tảng để đọc mã máy chính xác và tránh các lỗi số học khó phát hiện trong chương trình hệ thống.
