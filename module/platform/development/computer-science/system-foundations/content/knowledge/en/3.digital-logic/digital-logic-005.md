# ALU và cách kết hợp phép toán số học với phép toán logic

CPU thực hiện chương trình bằng cách lấy lệnh, giải mã lệnh, đọc toán hạng, tính toán và ghi kết quả. Bộ phận thực hiện phần lớn phép tính trên các giá trị nhị phân là **ALU (Arithmetic Logic Unit — đơn vị số học và logic)**. ALU có thể cộng, trừ, so sánh, thực hiện các phép AND/OR/XOR, dịch bit và tạo những cờ trạng thái mà CPU dùng để quyết định bước tiếp theo.

ALU là một phần của datapath trong bộ xử lý. Nó nhận dữ liệu từ các thanh ghi hoặc đường dữ liệu bên trong CPU, nhận tín hiệu điều khiển cho biết cần làm phép toán nào, rồi đưa kết quả tới thanh ghi đích hoặc một thành phần khác. Phép toán số học và phép toán logic cùng hoạt động trên các bit, nhưng diễn giải kết quả theo những quy tắc khác nhau.

## 1. ALU nằm ở đâu trong CPU?

Một CPU đơn giản thường có các thành phần chính:

- **Register file (tập thanh ghi):** lưu các toán hạng và kết quả trung gian mà lệnh cần sử dụng.
- **ALU:** thực hiện phép toán số học, logic và một số phép toán trên bit.
- **Control unit (bộ điều khiển):** giải mã opcode và phát tín hiệu điều khiển cho datapath.
- **Program counter (PC):** giữ địa chỉ lệnh tiếp theo theo mô hình kiến trúc.
- **Memory interface:** kết nối CPU với bộ nhớ lệnh và dữ liệu.
- **Status/condition register:** lưu các cờ trạng thái nếu kiến trúc có sử dụng.

```mermaid
flowchart LR
    RF[Register file] --> A[Ngõ vào A]
    RF --> B[Ngõ vào B]
    CU[Control unit] -->|ALU control| ALU[ALU]
    A --> ALU
    B --> ALU
    ALU --> R[Kết quả]
    ALU --> F[Status flags]
    R --> WB[Write-back / datapath]
    WB --> RF
    F --> CU
```

Ví dụ với lệnh cộng hai thanh ghi, control unit giải mã opcode, chọn giá trị của hai thanh ghi làm đầu vào ALU và chọn phép cộng. ALU tạo kết quả, sau đó datapath ghi kết quả về thanh ghi đích. Với lệnh so sánh, ALU có thể trừ hai toán hạng để cập nhật cờ trạng thái nhưng không ghi kết quả số học vào thanh ghi.

Không phải mọi CPU đều có một khối ALU duy nhất. Bộ xử lý hiện đại có thể có nhiều ALU integer, các đơn vị load/store, multiplier, divider, vector unit và floating-point unit (FPU). Trong bài học, ALU được dùng như mô hình khái niệm cho đường thực thi số nguyên và logic.

## 2. Độ rộng bit và cách diễn giải dữ liệu

ALU thường xử lý các toán hạng có độ rộng cố định, ví dụ 8, 16, 32 hoặc 64 bit. Nếu ALU rộng `n` bit, kết quả số học cơ bản được giữ trong `n` bit; bit tràn ra ngoài có thể được đưa vào cờ carry hoặc bị loại khỏi kết quả tùy phép toán và kiến trúc.

Với `n` bit, có đúng \(2^n\) mẫu bit khác nhau. Cùng một mẫu bit có thể được diễn giải theo nhiều cách:

- Số nguyên không dấu (unsigned), có miền từ \(0\) đến \(2^n-1\).
- Số nguyên có dấu theo bù hai (two's complement), có miền từ \(-2^{n-1}\) đến \(2^{n-1}-1\).
- Một mặt nạ bit, trường cờ hoặc dữ liệu ký tự.

Ví dụ với 8 bit, mẫu `11111111` có thể biểu diễn số không dấu 255 hoặc số có dấu -1 theo bù hai. ALU vẫn xử lý cùng các bit; ý nghĩa phụ thuộc vào lệnh và cách chương trình diễn giải kết quả.

## 3. Phép cộng nhị phân

ALU thực hiện phép cộng bằng mạch cộng nhị phân. Ở mỗi vị trí bit, mạch cộng hai bit đầu vào cùng bit nhớ vào (carry-in), tạo ra bit tổng và bit nhớ ra (carry-out).

Bảng cộng một bit:

| A | B | Carry-in | Sum | Carry-out |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Mạch **full adder** có thể mô tả bằng hai biểu thức:

\[
S = A \oplus B \oplus C_{in}
\]

\[
C_{out} = (A \land B) \lor
\big(C_{in} \land (A \oplus B)\big)
\]

Trong đó `S` là bit tổng, `Cin` là carry-in và `Cout` là carry-out. Các full adder có thể ghép nối để tạo bộ cộng nhiều bit.

### Ripple-carry adder

Trong **ripple-carry adder**, carry-out của bit thấp hơn trở thành carry-in của bit cao hơn. Mạch đơn giản và dễ xây dựng, nhưng carry phải truyền qua nhiều tầng. Với số bit lớn, độ trễ truyền carry có thể làm chậm đường thực thi.

### Carry-lookahead và các bộ cộng nhanh

Các thiết kế nhanh hơn tính toán trước điều kiện sinh carry và truyền carry để giảm độ trễ. Carry-lookahead adder dùng các tín hiệu generate/propagate; những thiết kế hiện đại còn có thể dùng prefix adder hoặc cấu trúc lai.

Việc chọn cấu trúc bộ cộng là một đánh đổi giữa tốc độ, diện tích mạch, công suất và độ phức tạp. CPU hiệu năng cao thường dùng các cấu trúc nhanh hơn ripple-carry cho những đường dữ liệu quan trọng.

## 4. Phép trừ bằng số bù hai

Phần lớn ALU số nguyên có thể dùng cùng bộ cộng để thực hiện cả cộng và trừ. Trong biểu diễn bù hai, số đối của `B` được tạo bằng cách đảo từng bit rồi cộng 1:

\[
-B = \overline{B} + 1
\]

Do đó:

\[
A - B = A + \overline{B} + 1
\]

ALU có thể dùng tín hiệu điều khiển `SUB` để chọn giữa cộng và trừ. Với `SUB = 0`, giữ nguyên `B` và carry-in bằng 0. Với `SUB = 1`, đảo `B` bằng XOR với `SUB` và đặt carry-in bằng 1.

```text
SUB = 0: B' = B XOR 000...000 = B
        Result = A + B' + 0

SUB = 1: B' = B XOR 111...111 = NOT B
        Result = A + B' + 1
```

Đây là cách chia sẻ phần cứng cộng cho phép trừ. Một tín hiệu điều khiển nhỏ làm thay đổi đầu vào B và carry-in, trong khi phần lớn mạch cộng vẫn được dùng chung.

### Ví dụ phép trừ 8 bit

Tính `0x35 - 0x12`:

```text
 A = 0x35 = 0011 0101
 B = 0x12 = 0001 0010
NOT B     = 1110 1101
Carry-in  = 0000 0001
-------------------
Result    = 1 0010 0011
```

Bỏ carry ra ngoài 8 bit, kết quả là `0010 0011` = `0x23`, đúng với \(53 - 18 = 35\). Việc diễn giải carry/borrow của phép trừ trong status flag phụ thuộc quy ước của kiến trúc; không nên suy ra chỉ từ phép cộng bù hai mà bỏ qua tài liệu ISA.

## 5. Phép toán logic theo từng bit

ALU cũng thực hiện các phép toán Boolean độc lập trên từng cặp bit. Các phép toán này không truyền carry giữa các vị trí bit.

### AND

`A AND B` cho kết quả 1 tại một vị trí khi cả hai bit tương ứng đều bằng 1.

| A | B | A AND B |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

AND thường dùng để **mask** bit: giữ lại những vị trí có mask bằng 1 và xóa các vị trí mask bằng 0.

Ví dụ:

```text
  A     = 1011 0110
  Mask  = 0000 1111
  AND   = 0000 0110
```

Phép toán này giữ lại 4 bit thấp của A.

### OR

`A OR B` cho kết quả 1 nếu ít nhất một trong hai bit bằng 1. OR thường dùng để bật một hoặc nhiều bit mà không làm thay đổi các bit khác:

```text
  A     = 1010 0000
  Mask  = 0000 0101
  OR    = 1010 0101
```

### XOR

`A XOR B` cho kết quả 1 khi hai bit khác nhau. XOR thường dùng để đảo có chọn lọc các bit theo mask, so sánh khác biệt giữa hai mẫu bit hoặc hỗ trợ các mạch cộng.

```text
  A     = 1010 1100
  Mask  = 0000 1111
  XOR   = 1010 0011
```

### NOT

NOT đảo từng bit: 0 thành 1 và 1 thành 0. Với toán hạng 8 bit:

```text
 A      = 0011 0101
 NOT A  = 1100 1010
```

NOT phụ thuộc độ rộng toán hạng. Khi viết biểu thức ở ngôn ngữ lập trình, kiểu dữ liệu và quy tắc integer promotion có thể làm kết quả khác với việc chỉ đảo đúng 8 bit; cần mask hoặc ép kiểu phù hợp nếu muốn giữ độ rộng cụ thể.

## 6. Phép dịch và xoay bit

Nhiều ALU hỗ trợ các phép dịch bit:

- **Logical shift left (SHL):** dịch trái, đưa 0 vào các bit thấp; các bit cao bị đẩy ra ngoài.
- **Logical shift right (SHR):** dịch phải, đưa 0 vào các bit cao.
- **Arithmetic shift right (SAR/ASR):** dịch phải và sao chép bit dấu vào vị trí trống trong cách biểu diễn số có dấu bù hai.
- **Rotate (ROL/ROR):** xoay bit vòng quanh; bit bị đẩy ra một đầu quay lại đầu kia.

Ví dụ với 8 bit:

```text
Ban đầu:          1001 0110
Logical shift L:  0010 1100
Logical shift R:  0100 1011
Arithmetic R:    1100 1011
Rotate right:    0100 1011
```

Trong ví dụ trên, arithmetic shift right giữ bit dấu 1 ở bên trái; rotate right đưa bit thấp nhất ban đầu về bit cao nhất. Logical shift và rotate có kết quả khác nhau dù cùng dịch các vị trí bit.

Ở mức số học, dịch trái một bit thường tương ứng nhân với 2 nếu không có tràn và xét miền số phù hợp. Dịch phải số không dấu thường tương ứng chia nguyên cho 2. Với số có dấu âm, cách dịch phải và quy tắc làm tròn phụ thuộc ISA/ngôn ngữ; không nên đồng nhất mọi phép shift với phép chia số học.

## 7. ALU kết hợp số học và logic bằng tín hiệu điều khiển

ALU có nhiều phép toán nhưng thường dùng chung các đường dữ liệu đầu vào và đầu ra. **ALU control** chọn phép toán cần thực hiện dựa trên opcode và các bit điều khiển do control unit giải mã.

Một bảng điều khiển minh họa:

| ALU control | Phép toán | Kết quả |
| --- | --- | --- |
| `0000` | AND | `A AND B` |
| `0001` | OR | `A OR B` |
| `0010` | ADD | `A + B` |
| `0110` | SUB | `A - B` |
| `0111` | SLT | `1` nếu `A < B`, ngược lại `0` |
| `1100` | NOR | `NOT (A OR B)` |
| `1101` | XOR | `A XOR B` |

Đây chỉ là mã điều khiển ví dụ theo một kiểu datapath thường gặp; mã ALU control và tập phép toán thực tế phụ thuộc thiết kế CPU. Một ISA có thể mã hóa phép toán trong opcode theo cách hoàn toàn khác.

Ở mức mạch, các khối thực hiện phép toán có thể tính song song từ A và B, sau đó một **multiplexer (MUX)** chọn kết quả theo tín hiệu điều khiển. Thiết kế khác có thể chia sẻ một số phần cứng, chẳng hạn dùng cùng adder cho ADD và SUB.

```mermaid
flowchart TD
    A[Toán hạng A] --> AR[Khối số học]
    B[Toán hạng B] --> AR
    A --> LG[Khối logic AND/OR/XOR/NOT]
    B --> LG
    A --> SH[Khối shift/rotate]
    B --> SH
    AR --> M[MUX chọn kết quả]
    LG --> M
    SH --> M
    C[ALU control] --> M
    M --> R[Kết quả ALU]
```

Control unit giải mã lệnh và tạo mã điều khiển. MUX chọn đúng kết quả; datapath sau đó quyết định ghi kết quả vào thanh ghi, gửi tới đơn vị địa chỉ hay chỉ cập nhật flags.

## 8. Các cờ trạng thái (status flags)

Sau phép toán, ALU có thể tạo ra các cờ trạng thái. CPU dùng các cờ này cho lệnh nhảy có điều kiện, so sánh và một số thao tác điều khiển.

Các cờ thường gặp trong kiến trúc CPU:

| Cờ | Tên thường gặp | Ý nghĩa khái quát |
| --- | --- | --- |
| Z | Zero | Kết quả bằng 0. |
| N hoặc S | Negative/Sign | Bit cao nhất của kết quả bằng 1; trong bù hai thường biểu thị kết quả âm. |
| C | Carry | Có carry ra khỏi bit cao nhất trong phép cộng; ý nghĩa với phép trừ phụ thuộc ISA. |
| V hoặc OF | Overflow | Kết quả số học có dấu vượt miền biểu diễn. |
| P | Parity | Một quy tắc đếm số bit 1, có trên một số kiến trúc như x86. |

Không phải CPU nào cũng có tất cả các cờ này hoặc lưu chúng trong cùng một thanh ghi. Một số kiến trúc có condition code register; một số dùng cờ riêng, thanh ghi trạng thái hoặc lệnh so sánh trả kết quả trực tiếp.

### Zero flag

Zero flag được bật khi tất cả bit kết quả bằng 0:

\[
Z = 1 \quad \text{nếu } R = 0
\]

Ví dụ `5 - 5 = 0`, nên Z được bật. Lệnh nhảy bằng nhau có thể kiểm tra Z để quyết định có chuyển tới nhãn hay không.

### Negative/sign flag

Trong hệ bù hai, bit cao nhất (MSB) là bit dấu. Nếu MSB bằng 1, mẫu bit được diễn giải là số âm. Nhiều kiến trúc đặt N hoặc S bằng MSB của kết quả. Cờ này không tự cho biết phép tính có overflow hay không.

### Carry flag và overflow flag khác nhau

Đây là hai khái niệm rất dễ nhầm:

- **Carry (C):** phản ánh carry ra khỏi độ rộng toán hạng trong phép cộng, thường hữu ích cho số không dấu và phép toán nhiều word.
- **Overflow (V/OF):** phản ánh kết quả không biểu diễn được trong miền số có dấu của độ rộng đó.

Ví dụ với 8 bit:

```text
  250 = 1111 1010  (unsigned 250, signed -6)
 + 10 = 0000 1010  (unsigned 10, signed 10)
-----------------------------------------
  260 = 1 0000 0100
 8-bit result = 0000 0100 = 4
```

Có carry ra ngoài nên C = 1 theo cách hiểu carry của phép cộng. Nhưng nếu diễn giải hai toán hạng là số có dấu, `-6 + 10 = 4`, kết quả vẫn nằm trong miền -128 đến 127 nên V = 0.

Một ví dụ overflow có dấu:

```text
  100 = 0110 0100
 + 60 = 0011 1100
-----------------
  160 = 1010 0000  (kết quả 8-bit)
```

Hai toán hạng đều dương nhưng bit dấu của kết quả bằng 1, tương ứng -96 theo bù hai. Kết quả có dấu đã vượt miền biểu diễn nên V = 1. Trong phép cộng này không có carry ra ngoài bit cao nhất, nên C = 0.

Với phép trừ, quy ước carry/borrow khác nhau giữa ISA. Ví dụ, x86 đặt CF khi phép trừ không dấu cần borrow; một số kiến trúc dùng cờ carry để biểu diễn “không borrow”. Luôn kiểm tra định nghĩa cờ theo ISA cụ thể.

## 9. So sánh thường được thực hiện bằng phép trừ

Lệnh so sánh không nhất thiết cần một mạch so sánh riêng. ALU có thể tính `A - B`, bỏ kết quả số học và chỉ cập nhật flags. Control unit hoặc lệnh nhánh sau đó đọc các flags để quyết định quan hệ.

Ví dụ giả mã:

```text
CMP R1, R2       ; tính R1 - R2 và cập nhật flags
BEQ equal_label  ; nhảy nếu bằng nhau, thường kiểm tra Z = 1
BLT less_label   ; nhảy nếu nhỏ hơn theo quy tắc signed của ISA
```

Điều kiện `A == B` có thể được suy ra từ kết quả trừ bằng 0. Quan hệ nhỏ hơn hoặc lớn hơn cần xét đúng tổ hợp cờ và cách diễn giải signed/unsigned.

### Signed và unsigned comparison

Cùng một mẫu bit có thể cho kết quả so sánh khác nhau nếu diễn giải có dấu hoặc không dấu. Ví dụ 8 bit:

```text
A = 1111 0000 = 240 unsigned = -16 signed
B = 0000 0010 =   2 unsigned =   2 signed
```

Theo unsigned, A lớn hơn B. Theo signed, A nhỏ hơn B. Vì vậy, ISA thường có điều kiện nhánh riêng hoặc quy tắc cờ riêng cho so sánh signed và unsigned.

Trên một số CPU, cờ Z, C, N và V được kết hợp để đánh giá quan hệ. Ví dụ, quan hệ nhỏ hơn có dấu có thể dựa trên `N != V`, còn nhỏ hơn không dấu có thể dựa trên carry/borrow. Công thức chính xác phụ thuộc kiến trúc.

## 10. Ví dụ tổng hợp: cùng hai đầu vào, nhiều phép toán

Cho hai toán hạng 8 bit:

```text
A = 0x35 = 0011 0101
B = 0x12 = 0001 0010
```

ALU có thể tạo các kết quả sau tùy mã điều khiển:

| Phép toán | Kết quả nhị phân | Hex | Diễn giải |
| --- | --- | ---: | --- |
| ADD | `0100 0111` | `0x47` | 53 + 18 = 71 |
| SUB | `0010 0011` | `0x23` | 53 - 18 = 35 |
| AND | `0001 0000` | `0x10` | Chỉ giữ bit 1 ở cả A và B |
| OR | `0011 0111` | `0x37` | Bật bit nếu A hoặc B có bit 1 |
| XOR | `0010 0111` | `0x27` | Bật bit nếu A và B khác nhau |
| NOT A | `1100 1010` | `0xCA` | Đảo 8 bit của A |
| SHL A, 1 | `0110 1010` | `0x6A` | Dịch trái một bit, bỏ bit cao bị đẩy ra |
| SHR A, 1 | `0001 1010` | `0x1A` | Dịch phải logic một bit |

Đầu vào không đổi; chỉ tín hiệu ALU control thay đổi. Kết quả được chọn từ khối số học, logic hoặc dịch bit. Flags được tính theo phép toán và quy tắc của kiến trúc.

## 11. Một ví dụ về datapath khi thực thi lệnh

Giả sử CPU thực thi lệnh giả định:

```text
ADD R3, R1, R2
```

Ý nghĩa là lấy nội dung R1 cộng nội dung R2 rồi ghi kết quả vào R3. Một datapath đơn giản có thể hoạt động như sau:

1. **Fetch:** PC cung cấp địa chỉ để lấy mã lệnh từ bộ nhớ hoặc instruction cache.
2. **Decode:** control unit nhận diện opcode ADD và các thanh ghi nguồn/đích.
3. **Register read:** register file xuất giá trị R1 và R2.
4. **Execute:** ALU control chọn phép ADD; ALU cộng hai giá trị.
5. **Write-back:** kết quả được ghi vào R3.
6. **PC update:** CPU chuyển tới lệnh kế tiếp hoặc địa chỉ nhánh theo luồng điều khiển.

Với lệnh logic như `AND R3, R1, R2`, các bước tương tự nhưng ALU control chọn AND. Với lệnh compare, kết quả có thể chỉ cập nhật flags. Nhờ dùng chung register file, đường dữ liệu và cơ chế điều khiển, CPU thực hiện nhiều loại phép toán mà không cần một datapath hoàn toàn riêng cho mỗi lệnh.

## 12. ALU, MUX và control unit phối hợp ra sao?

ALU không tự quyết định lệnh hiện tại là ADD hay XOR. Control unit giải mã opcode, trường chức năng (funct) và các bit điều khiển để tạo tín hiệu cho datapath.

Một thiết kế đơn giản có thể:

- Đọc hai toán hạng từ register file.
- Chọn toán hạng thứ hai từ register file hoặc immediate bằng một MUX.
- Gửi hai toán hạng tới ALU.
- Phát mã ALU control để chọn phép tính.
- Chọn kết quả ALU hoặc dữ liệu load từ memory bằng MUX write-back.
- Điều khiển có ghi thanh ghi hay cập nhật cờ trạng thái không.

MUX là thành phần quan trọng vì một datapath cần chọn giữa nhiều nguồn dữ liệu. ALU thực hiện phép toán, còn control unit và MUX phối hợp để dữ liệu đi đúng đường.

## 13. Phép nhân, chia và số thực có luôn nằm trong ALU không?

Tên ALU gợi ý một khối thực hiện phép toán số học và logic, nhưng cách phân chia phần cứng thực tế không cố định:

- Một ALU đơn giản có thể chỉ hỗ trợ cộng, trừ, logic, so sánh và dịch bit.
- Phép nhân có thể dùng multiplier riêng hoặc được triển khai bằng nhiều bước cộng/dịch.
- Phép chia thường phức tạp hơn và có thể dùng divider riêng hoặc thuật toán nhiều chu kỳ.
- Phép toán dấu phẩy động thường do FPU hoặc floating-point execution unit xử lý.
- CPU vector/SIMD có các đơn vị thực thi xử lý nhiều lane dữ liệu song song.

Một số bộ xử lý tích hợp các chức năng này trong một cụm execution unit và tài liệu có thể gọi rộng là ALU. Khi học kiến trúc, cần phân biệt mô hình chức năng với cách nhà sản xuất bố trí mạch vật lý.

## 14. Từ logic tổ hợp tới chu kỳ clock

Phần lớn phép toán cơ bản của ALU được xây dựng từ mạch logic tổ hợp: đầu ra phụ thuộc vào các đầu vào hiện tại và không tự lưu trạng thái. Register file và các thanh ghi trạng thái mới là nơi lưu dữ liệu giữa các chu kỳ.

Trong datapath đồng bộ, kết quả ALU phải ổn định trước cạnh clock mà thanh ghi đích chốt dữ liệu. Đường từ thanh ghi nguồn qua ALU, MUX và tới thanh ghi đích được gọi là một phần của **critical path**. Nếu đường này quá dài so với chu kỳ clock, CPU phải giảm tần số, chia pipeline hoặc thiết kế lại mạch để đáp ứng timing.

Các yếu tố ảnh hưởng tới độ trễ ALU:

- Độ rộng toán hạng và độ sâu của mạch carry.
- Số tầng logic trong phép toán và MUX chọn kết quả.
- Fan-out của tín hiệu điều khiển.
- Công nghệ bán dẫn, điện áp và điều kiện nhiệt.
- Việc ALU được đặt trong pipeline hoặc execution cluster như thế nào.

Không phải phép toán nào cũng có cùng độ trễ. Cộng số nguyên có thể hoàn thành trong một đường pipeline, trong khi nhân hoặc chia có thể cần nhiều chu kỳ hoặc dùng đơn vị thực thi riêng.

## 15. Lỗi hiểu thường gặp

- **Nhầm carry với signed overflow:** carry phản ánh bit nhớ ra ngoài độ rộng; overflow phản ánh kết quả có dấu vượt miền biểu diễn.
- **Cho rằng bit 1 ở MSB luôn có nghĩa số âm:** chỉ đúng khi diễn giải mẫu bit theo bù hai có dấu; với unsigned, đó chỉ là bit có trọng số cao nhất.
- **Cho rằng AND/OR/XOR có carry:** các phép logic bitwise thông thường xử lý từng vị trí độc lập, không truyền carry.
- **Cho rằng NOT luôn đảo đúng số bit mong muốn:** độ rộng toán hạng và quy tắc kiểu dữ liệu ảnh hưởng kết quả.
- **Cho rằng mọi CPU dùng cùng mã ALU control hoặc cùng flags:** tập lệnh và cách mã hóa phụ thuộc ISA và vi kiến trúc.
- **Cho rằng mọi phép nhân/chia/dấu phẩy động đều nằm trong một ALU:** CPU có thể dùng execution unit chuyên biệt.
- **Cho rằng phép compare cần ghi kết quả trừ vào thanh ghi:** nhiều ISA chỉ cập nhật flags hoặc trả kết quả điều kiện.

## Ghi nhớ

- ALU là đơn vị thực hiện các phép toán số học và logic trong datapath; control unit chọn phép toán qua tín hiệu ALU control.
- Phép cộng dùng mạch cộng nhiều bit; carry được truyền giữa các vị trí bit và có thể trở thành đường quyết định độ trễ.
- Phép trừ thường dùng bù hai: \(A-B=A+\overline{B}+1\), nhờ đó có thể chia sẻ bộ cộng.
- AND, OR, XOR và NOT xử lý các bit theo từng vị trí; shift và rotate di chuyển hoặc xoay vị trí bit.
- Status flags như Z, N, C và V hỗ trợ so sánh và nhánh có điều kiện; định nghĩa cụ thể phụ thuộc ISA.
- Carry và signed overflow là hai khái niệm khác nhau; signed/unsigned comparison cũng có thể cho kết quả khác nhau trên cùng mẫu bit.
- MUX, register file và control unit phối hợp với ALU để thực hiện lệnh và ghi kết quả đúng nơi.
- Multiplier, divider, FPU và vector unit có thể là các đơn vị riêng; cách bố trí phụ thuộc kiến trúc CPU.
