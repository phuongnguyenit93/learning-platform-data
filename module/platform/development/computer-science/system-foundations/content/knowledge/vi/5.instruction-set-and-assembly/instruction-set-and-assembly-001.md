# Cấu trúc lệnh máy, mã thao tác và toán hạng

## 1. Vì sao cần hiểu cấu trúc lệnh máy?

CPU thực thi chương trình bằng cách xử lý các lệnh được mã hóa thành bit. Mỗi lệnh mô tả một thao tác mà bộ xử lý có thể thực hiện, chẳng hạn cộng hai giá trị, đọc dữ liệu từ bộ nhớ, ghi kết quả ra bộ nhớ hoặc chuyển hướng luồng điều khiển. Chuỗi bit biểu diễn lệnh là **mã máy**; cách viết bằng ký hiệu dễ đọc hơn cho con người là **hợp ngữ** (assembly).

Muốn giải thích một chương trình chạy như thế nào, ta cần biết CPU nhận diện thao tác gì, lấy dữ liệu từ đâu, ghi kết quả vào đâu và xác định lệnh kế tiếp ra sao. Những câu hỏi đó được trả lời bởi cấu trúc lệnh máy, mã thao tác và toán hạng.

Trong môn Computer Science System Foundations, chủ đề này nối biểu diễn nhị phân và logic số với hoạt động của CPU, thanh ghi và bộ nhớ. Nó cũng giúp ta hiểu trình biên dịch biến mã nguồn thành lệnh có thể thực thi, vì sao hai kiến trúc CPU có thể dùng tập lệnh khác nhau, và vì sao lựa chọn lệnh có ảnh hưởng đến hiệu năng của chương trình.

## 2. Tập lệnh và kiến trúc tập lệnh

**Tập lệnh** (Instruction Set) là tập hợp các thao tác máy mà một kiến trúc bộ xử lý định nghĩa, cùng với cách mã hóa và ý nghĩa của chúng. Tập lệnh thường được gọi là **ISA** (Instruction Set Architecture).

ISA là giao diện hợp đồng giữa phần mềm và bộ xử lý. Nó quy định những điều mà phần mềm có thể dựa vào, chẳng hạn:

- Các lệnh số học, logic, dịch bit, tải và lưu dữ liệu, so sánh và rẽ nhánh.
- Số lượng, tên gọi và vai trò của các thanh ghi mà chương trình có thể truy cập.
- Kích thước dữ liệu và cách diễn giải dữ liệu có dấu hoặc không dấu.
- Các kiểu địa chỉ hóa dùng để chỉ toán hạng.
- Cách lệnh được mã hóa thành bit và cách cập nhật trạng thái kiến trúc.

Một ISA có thể được hiện thực bằng nhiều thiết kế vi kiến trúc (microarchitecture) khác nhau. Ví dụ, hai CPU cùng hỗ trợ một ISA có thể có số tầng pipeline, bộ dự đoán nhánh, bộ nhớ đệm và số đơn vị thực thi khác nhau. Phần mềm vẫn nhìn thấy cùng một hợp đồng lệnh, dù hiệu năng và cách phần cứng tổ chức bên trong khác nhau.

Một số họ ISA phổ biến:

| Họ ISA | Đặc điểm khái quát | Ví dụ môi trường sử dụng |
|---|---|---|
| x86-64 | Họ ISA có lịch sử lâu đời, nhiều dạng lệnh và mã hóa độ dài thay đổi | Máy tính cá nhân, máy chủ |
| ARM/AArch64 | Họ ISA được dùng rộng rãi trên thiết bị di động và ngày càng phổ biến ở máy chủ, máy tính cá nhân | Điện thoại, máy tính bảng, máy chủ |
| RISC-V | ISA mở, thiết kế theo mô-đun với tập lệnh cơ sở và các phần mở rộng | Vi điều khiển, hệ thống nhúng, nghiên cứu và máy tính |

Các tên gọi RISC và CISC mô tả những hướng thiết kế tập lệnh có tính lịch sử. Chúng hữu ích để nhận biết xu hướng, nhưng không đủ để kết luận một CPU hiện đại nhanh hay chậm. Hiệu năng còn phụ thuộc vi kiến trúc, công nghệ chế tạo, bộ nhớ, trình biên dịch và đặc điểm chương trình.

## 3. Một lệnh máy gồm những gì?

Ở mức khái niệm, một lệnh máy thường cho biết:

1. **Thao tác cần thực hiện**: cộng, trừ, AND, tải, lưu, so sánh, nhảy...
2. **Toán hạng nguồn**: dữ liệu đầu vào hoặc nơi lấy dữ liệu.
3. **Toán hạng đích**: nơi nhận kết quả, nếu thao tác tạo ra kết quả.
4. **Thông tin phụ**: kích thước dữ liệu, điều kiện thực hiện, chế độ địa chỉ hóa hoặc phần mở rộng của mã thao tác.

Không phải lệnh nào cũng có đủ các thành phần trên. Một lệnh có thể không có toán hạng tường minh, có một toán hạng, hoặc có nhiều toán hạng. Một số kiến trúc quy định toán hạng ngầm định, chẳng hạn thanh ghi bộ đếm hoặc cờ trạng thái.

Ví dụ hợp ngữ RISC-V:

```asm
add x5, x6, x7
```

Lệnh này cộng nội dung thanh ghi `x6` với nội dung thanh ghi `x7`, rồi ghi kết quả vào thanh ghi `x5`. Có thể diễn tả ý nghĩa ở mức trừu tượng như sau:

```text
x5 ← x6 + x7
```

Trong cách viết trên, `add` là tên thao tác; `x6` và `x7` là toán hạng nguồn; `x5` là toán hạng đích. Dấu mũi tên biểu diễn việc cập nhật trạng thái thanh ghi, không phải một phép gán trong ngôn ngữ lập trình cấp cao.

### 3.1. Mã thao tác (opcode)

**Opcode** (operation code, mã thao tác) là trường mã giúp bộ xử lý nhận biết nhóm thao tác mà lệnh yêu cầu. Khi bộ giải mã lệnh đọc opcode, nó xác định cách diễn giải những trường còn lại và những hoạt động cần được điều khiển.

Một số nhóm thao tác thường gặp:

| Nhóm | Ví dụ ký hiệu | Ý nghĩa |
|---|---|---|
| Số học | `add`, `sub`, `mul` | Tính toán trên số nguyên hoặc số thực tùy ISA và phần mở rộng |
| Logic và bit | `and`, `or`, `xor`, `sll` | Thực hiện phép logic hoặc dịch bit |
| Truyền dữ liệu | `lw`, `sw`, `mov` | Đọc dữ liệu từ bộ nhớ, ghi dữ liệu ra bộ nhớ hoặc chuyển dữ liệu |
| So sánh và điều khiển | `beq`, `bne`, `jal` | Rẽ nhánh có điều kiện hoặc chuyển luồng điều khiển |
| Hệ thống | `ecall`, lệnh đặc quyền | Yêu cầu dịch vụ hệ thống hoặc thao tác trạng thái đặc quyền, tùy ISA |

Tên mnemonic như `add` là ký hiệu hợp ngữ do con người đọc. Opcode thực tế là một hoặc nhiều trường bit trong mã máy. Trong một số ISA, opcode chính chỉ xác định một nhóm lệnh; các trường khác như `funct3` và `funct7` tiếp tục phân biệt thao tác cụ thể. Vì vậy, không nên giả định rằng mỗi tên mnemonic luôn tương ứng với một opcode độc lập có cùng cách mã hóa trên mọi kiến trúc.

### 3.2. Toán hạng (operand)

**Toán hạng** là dữ liệu được lệnh sử dụng hoặc vị trí mà lệnh đọc/ghi dữ liệu. Tùy ISA, toán hạng có thể là:

- **Thanh ghi**: tên một thanh ghi CPU, ví dụ `x6`.
- **Hằng tức thời** (immediate): giá trị được mã hóa trực tiếp trong lệnh, ví dụ `12`.
- **Vị trí bộ nhớ**: địa chỉ hoặc địa chỉ được tính từ thanh ghi cơ sở và độ lệch.
- **Toán hạng ngầm định**: vị trí hoặc giá trị được ISA quy định sẵn mà lệnh không cần ghi ra trong cú pháp.

Ví dụ:

```asm
addi x5, x6, 12
```

Lệnh cộng giá trị tức thời `12` với nội dung `x6` rồi ghi vào `x5`. Số `12` là một phần thông tin của chính lệnh; CPU không cần đọc nó từ một ô dữ liệu riêng trong bộ nhớ.

So sánh với:

```asm
lw x5, 12(x6)
```

Lệnh này tính địa chỉ hiệu dụng bằng nội dung `x6` cộng độ lệch `12`, đọc một từ dữ liệu từ bộ nhớ tại địa chỉ đó và đưa dữ liệu vào `x5`. Ở đây `12` vẫn là hằng tức thời, nhưng biểu thức `12(x6)` mô tả cách tính địa chỉ bộ nhớ. Giá trị được tải là nội dung tại địa chỉ hiệu dụng, không phải chính số `12`.

## 4. Các trường mã hóa và định dạng lệnh

Để CPU giải mã được lệnh, ISA quy định vị trí và ý nghĩa của các trường bit. Một định dạng có thể chứa opcode, số hiệu thanh ghi, trường chức năng và trường tức thời. Kích thước và vị trí các trường phụ thuộc ISA cũng như loại lệnh.

Trong RISC-V cơ sở RV32I/RV64I, nhiều lệnh có độ dài 32 bit và sử dụng một số định dạng phổ biến:

| Định dạng | Trường chính | Thường dùng cho |
|---|---|---|
| R-type | `opcode`, `rd`, `funct3`, `rs1`, `rs2`, `funct7` | Phép toán thanh ghi với thanh ghi |
| I-type | `opcode`, `rd`, `funct3`, `rs1`, `imm[11:0]` | Hằng tức thời, tải dữ liệu, một số lệnh điều khiển |
| S-type | `opcode`, `funct3`, `rs1`, `rs2`, các phần của `imm` | Lưu dữ liệu |
| B-type | `opcode`, `funct3`, `rs1`, `rs2`, các phần của `imm` | Rẽ nhánh có điều kiện |
| U-type | `opcode`, `rd`, `imm[31:12]` | Nạp hằng tức thời có độ rộng lớn hơn |
| J-type | `opcode`, `rd`, các phần của `imm` | Nhảy tương đối theo bộ đếm chương trình |

Các trường `rs1`, `rs2` thường chỉ thanh ghi nguồn; `rd` chỉ thanh ghi đích. Tên trường và cách ghép bit là quy ước của RISC-V, không phải định dạng chung cho mọi ISA.

Ví dụ minh họa định dạng R-type của RISC-V:

```text
31       25 24    20 19    15 14  12 11     7 6       0
+----------+--------+--------+------+--------+---------+
|  funct7  |  rs2   |  rs1   |funct3|   rd   | opcode  |
+----------+--------+--------+------+--------+---------+
```

Với lệnh `add x5, x6, x7`, các trường có giá trị:

| Trường | Giá trị nhị phân | Ý nghĩa |
|---|---:|---|
| `funct7` | `0000000` | Chọn biến thể phép toán |
| `rs2` | `00111` | Thanh ghi `x7` |
| `rs1` | `00110` | Thanh ghi `x6` |
| `funct3` | `000` | Mã chức năng phụ |
| `rd` | `00101` | Thanh ghi `x5` |
| `opcode` | `0110011` | Nhóm lệnh phép toán thanh ghi |

Ghép các trường theo thứ tự trên tạo thành mã máy 32 bit:

```text
0000000 00111 00110 000 00101 0110011
00000000011100110000001010110011
0x007302B3
```

Đây là một ví dụ cụ thể cho thấy hợp ngữ và mã máy liên hệ với nhau: hợp ngữ đặt tên cho thao tác và toán hạng, còn bộ mã hóa ánh xạ chúng vào các trường bit theo quy tắc ISA.

### 4.1. Độ dài lệnh và cách mã hóa

Không phải ISA nào cũng dùng lệnh có cùng độ dài. RISC-V cơ sở thường dùng lệnh 32 bit, đồng thời có phần mở rộng mã hóa lệnh nén 16 bit. x86-64 sử dụng mã hóa độ dài thay đổi, nên bộ giải mã phải xác định ranh giới lệnh trước khi diễn giải đầy đủ các trường.

Độ dài lệnh ảnh hưởng đến mật độ mã, việc tìm ranh giới lệnh, thiết kế bộ giải mã và cách CPU lấy lệnh từ bộ nhớ. Lệnh ngắn có thể giảm dung lượng mã; định dạng đơn giản và đều đặn có thể hỗ trợ giải mã hiệu quả. Tuy nhiên, tác động thực tế còn phụ thuộc thiết kế CPU và chương trình.

## 5. Các kiểu địa chỉ hóa toán hạng

**Địa chỉ hóa** (addressing mode) quy định cách lệnh xác định toán hạng. Cùng một phép toán có thể sử dụng dữ liệu lấy từ thanh ghi, từ hằng tức thời hoặc từ bộ nhớ, tùy tập lệnh.

| Kiểu địa chỉ hóa | Cách xác định toán hạng | Ví dụ minh họa |
|---|---|---|
| Thanh ghi | Lấy giá trị trực tiếp từ thanh ghi | `add x5, x6, x7` |
| Tức thời | Giá trị nằm trong trường immediate của lệnh | `addi x5, x6, 12` |
| Cơ sở + độ lệch | Địa chỉ hiệu dụng = thanh ghi cơ sở + độ lệch | `lw x5, 12(x6)` |
| PC-relative | Địa chỉ đích được tính tương đối với PC theo quy tắc ISA | `beq x5, x6, label` |
| Ngầm định | ISA tự quy định toán hạng | Một số lệnh thao tác ngăn xếp hoặc cờ ở các ISA nhất định |

Một số ISA còn có địa chỉ hóa trực tiếp, gián tiếp, chỉ số hoặc kết hợp nhiều thanh ghi. Cú pháp và khả năng hỗ trợ khác nhau giữa các kiến trúc.

### 5.1. Địa chỉ hiệu dụng

Với lệnh tải dữ liệu kiểu cơ sở + độ lệch, CPU tính địa chỉ hiệu dụng trước khi truy cập bộ nhớ:

```asm
lw x5, 12(x6)
```

Nếu `x6` chứa địa chỉ `0x1000`, địa chỉ hiệu dụng là `0x100C`. CPU đọc một từ 32 bit tại địa chỉ đó theo ngữ nghĩa của lệnh `lw` trong RISC-V, sau đó ghi giá trị đã tải vào `x5` (với RV64I, giá trị được mở rộng dấu theo quy định của lệnh).

Độ lệch trong lệnh là một giá trị tức thời có độ rộng giới hạn bởi định dạng. Vì vậy, trình biên dịch thường kết hợp thanh ghi cơ sở với độ lệch để truy cập phần tử mảng, biến cục bộ hoặc trường của cấu trúc dữ liệu.

## 6. Một số nhóm lệnh và cách đọc hợp ngữ

Các ví dụ dưới đây dùng cú pháp RISC-V. Mục tiêu là nhận diện thao tác, nguồn dữ liệu và đích kết quả.

### 6.1. Số học và logic

```asm
add  x5, x6, x7     # x5 = x6 + x7
sub  x8, x5, x7     # x8 = x5 - x7
and  x9, x6, x7     # AND theo từng bit
or   x10, x6, x7    # OR theo từng bit
xor  x11, x6, x7    # XOR theo từng bit
slli x12, x6, 2     # dịch trái logic x6 đi 2 bit
```

Các lệnh số học và logic thường đọc toán hạng từ thanh ghi và ghi kết quả về thanh ghi. Phép dịch trái hai bit tương đương nhân với bốn trong một số trường hợp số học, nhưng cần xét kiểu dữ liệu, độ rộng thanh ghi và việc tràn số trước khi áp dụng cách diễn giải đó.

### 6.2. Tải và lưu dữ liệu

```asm
lw x5, 0(x6)        # đọc một word từ bộ nhớ vào x5
sw x5, 4(x6)        # ghi word trong x5 ra bộ nhớ
```

Lệnh tải (`load`) đưa dữ liệu từ bộ nhớ vào thanh ghi. Lệnh lưu (`store`) ghi dữ liệu từ thanh ghi ra bộ nhớ. Đây là thao tác thường gặp khi chương trình truy cập biến, mảng, cấu trúc và vùng dữ liệu trên stack.

Với RISC-V, `lw` tải một word 32 bit và `sw` lưu một word 32 bit. Các lệnh như `lb`, `lh`, `ld`, `sb`, `sh` hoặc `sd` có quy tắc về kích thước và mở rộng dữ liệu tương ứng với ISA và chế độ XLEN. Không nên suy ra kích thước truy cập chỉ từ tên biến trong mã nguồn; cần xem lệnh máy và kiểu dữ liệu được trình biên dịch chọn.

### 6.3. Rẽ nhánh và thay đổi luồng điều khiển

```asm
beq x5, x6, equal   # nếu x5 == x6 thì chuyển đến equal
addi x7, x7, 1      # lệnh tiếp theo nếu không rẽ nhánh
equal:
    addi x8, x8, 1
```

Lệnh `beq` so sánh hai thanh ghi và cập nhật bộ đếm chương trình (PC) theo kết quả. Nếu điều kiện đúng, CPU tiếp tục tại địa chỉ đích; nếu sai, CPU tiếp tục theo luồng tuần tự. Các nhãn như `equal` là ký hiệu dành cho assembler và được thay bằng độ lệch hoặc địa chỉ phù hợp khi tạo mã máy.

Trong RISC-V, `beq` không dựa vào một thanh ghi cờ so sánh chung; điều kiện được xác định trực tiếp từ hai toán hạng. Các ISA khác có thể dùng cờ trạng thái được cập nhật bởi lệnh trước đó.

## 7. Từ mã nguồn đến lệnh máy

Trình biên dịch biến chương trình cấp cao thành một chuỗi thao tác phù hợp với ISA mục tiêu. Tùy công cụ, quá trình thường gồm phân tích mã nguồn, tạo biểu diễn trung gian, tối ưu hóa, chọn lệnh, cấp phát thanh ghi, rồi sinh hợp ngữ hoặc mã máy. Assembler mã hóa hợp ngữ thành mã máy; linker kết hợp các đơn vị mã và giải quyết tham chiếu giữa chúng để tạo chương trình có thể nạp.

Ví dụ mã C:

```c
int sum(int a, int b) {
    return a + b;
}
```

Một đoạn hợp ngữ RISC-V có thể biểu diễn phép cộng theo quy ước truyền tham số của môi trường biên dịch:

```asm
add a0, a0, a1
ret
```

Trong quy ước gọi hàm RISC-V phổ biến, `a0` và `a1` nhận hai tham số, còn `a0` chứa giá trị trả về. `ret` là mnemonic giả (pseudo-instruction), thường được assembler triển khai bằng lệnh nhảy gián tiếp qua thanh ghi địa chỉ trả về. Cách sinh mã chính xác có thể khác theo ABI, tùy chọn biên dịch và ngữ cảnh tối ưu hóa.

Một dòng mã nguồn có thể tạo ra nhiều lệnh máy; ngược lại, trình biên dịch có thể gộp, sắp xếp lại hoặc loại bỏ thao tác khi vẫn bảo toàn hành vi quan sát được theo quy tắc ngôn ngữ. Do đó, không có quan hệ một-một cố định giữa câu lệnh C và lệnh máy.

## 8. CPU sử dụng cấu trúc lệnh như thế nào?

Ở mức khái quát, CPU lặp lại chu trình lấy lệnh, giải mã và thực thi. CPU lấy các byte lệnh tại địa chỉ do PC xác định, giải mã trường opcode và toán hạng, đọc các toán hạng cần thiết, thực hiện thao tác rồi cập nhật thanh ghi, bộ nhớ hoặc PC theo ngữ nghĩa lệnh.

```mermaid
flowchart TD
    A["PC xác định địa chỉ lệnh"] --> B["Lấy lệnh từ bộ nhớ"]
    B --> C["Giải mã opcode và các trường"]
    C --> D["Đọc toán hạng"]
    D --> E["Thực hiện phép toán hoặc tính địa chỉ"]
    E --> F["Ghi kết quả và cập nhật PC"]
    F --> A
```

Đây là mô hình khái niệm. CPU hiện đại thường chồng lấp nhiều giai đoạn của nhiều lệnh bằng pipeline; chúng cũng có thể thực thi ngoài thứ tự và dự đoán nhánh. Những kỹ thuật đó thay đổi cách tổ chức nội bộ nhưng phải duy trì hành vi kiến trúc mà ISA quy định.

Ví dụ, khi CPU thực hiện `lw x5, 12(x6)`, bộ giải mã nhận diện đây là lệnh tải, xác định thanh ghi cơ sở `x6`, trường độ lệch `12` và thanh ghi đích `x5`. Phần cứng tính địa chỉ hiệu dụng, yêu cầu dữ liệu từ hệ thống bộ nhớ, rồi cập nhật `x5` khi dữ liệu sẵn sàng. Nếu dữ liệu không có trong cache, CPU có thể phải chờ truy cập tầng bộ nhớ chậm hơn. Vì thế, cấu trúc lệnh là điểm giao giữa ISA và hệ thống phân cấp bộ nhớ.

## 9. Vì sao cấu trúc lệnh ảnh hưởng đến hiệu năng?

Một chương trình có thể thực hiện cùng công việc bằng những chuỗi lệnh khác nhau. Số lệnh, mức độ phụ thuộc dữ liệu, khả năng dự đoán nhánh, số lần truy cập bộ nhớ và khả năng khai thác song song đều ảnh hưởng đến thời gian chạy.

Một số yếu tố cần xem xét:

- **Số lệnh và độ dài mã**: nhiều lệnh hơn có thể làm tăng công việc giải mã và lấy lệnh; mã dài hơn cũng có thể tạo áp lực lên cache lệnh.
- **Truy cập bộ nhớ**: tải/lưu dữ liệu thường có độ trễ khác với phép toán chỉ dùng thanh ghi. Cache miss có thể khiến lệnh phải chờ lâu.
- **Phụ thuộc dữ liệu**: nếu lệnh sau cần kết quả của lệnh trước, CPU có thể phải chờ hoặc dùng cơ chế chuyển tiếp dữ liệu.
- **Rẽ nhánh**: nhánh khó dự đoán có thể làm pipeline phải loại bỏ công việc đã thực hiện suy đoán.
- **Khả năng song song**: các lệnh độc lập có thể được thực thi đồng thời nếu CPU có đủ tài nguyên và không vi phạm phụ thuộc.

Không thể đánh giá hiệu năng chỉ bằng cách đếm số dòng hợp ngữ hoặc nhìn vào một opcode. Cần xét kiến trúc CPU, dữ liệu đầu vào, hệ thống bộ nhớ, trình biên dịch và phép đo trên workload thực tế.

## 10. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| ISA | Đặc tả tập lệnh và trạng thái kiến trúc mà phần mềm nhìn thấy | RV64I, AArch64, x86-64 |
| Vi kiến trúc | Cách một CPU cụ thể hiện thực ISA | Pipeline, cache, bộ dự đoán nhánh |
| Mã máy | Dãy bit/byte mã hóa lệnh theo ISA | `0x007302B3` |
| Hợp ngữ | Cách viết lệnh bằng mnemonic và toán hạng | `add x5, x6, x7` |
| Opcode | Trường mã nhận diện thao tác hoặc nhóm thao tác | `0110011` trong ví dụ R-type |
| Operand | Dữ liệu hoặc vị trí được lệnh sử dụng | `x6`, `x7`, `12` |
| Immediate | Giá trị hằng được mã hóa trong lệnh | `12` trong `addi x5, x6, 12` |
| Địa chỉ hiệu dụng | Địa chỉ bộ nhớ được tính từ các thành phần địa chỉ hóa | `x6 + 12` trong `lw x5, 12(x6)` |

Opcode không phải là toàn bộ lệnh. Một lệnh hoàn chỉnh còn cần các trường khác để xác định thanh ghi, hằng tức thời, điều kiện hoặc cách diễn giải. Tương tự, một toán hạng tức thời không nhất thiết là địa chỉ bộ nhớ; nó có thể là số cần cộng, mặt nạ bit, độ lệch hoặc một tham số khác tùy lệnh.

## 11. Tự kiểm tra

1. Trong `add x5, x6, x7`, lệnh đọc những toán hạng nào và ghi kết quả vào đâu?
2. Trong `addi x5, x6, 12`, vì sao `12` được gọi là hằng tức thời?
3. Với `lw x5, 12(x6)` và `x6 = 0x1000`, địa chỉ hiệu dụng là bao nhiêu? Dữ liệu nào được ghi vào `x5`?
4. Opcode và các trường chức năng phụ phối hợp với nhau như thế nào để xác định thao tác?
5. Vì sao hai CPU cùng hỗ trợ một ISA vẫn có thể có hiệu năng khác nhau?

**Gợi ý trả lời:** Lệnh `add` đọc `x6`, `x7` và ghi tổng vào `x5`; `12` nằm ngay trong mã hóa lệnh `addi`; địa chỉ hiệu dụng trong ví dụ tải là `0x100C`, còn `x5` nhận nội dung bộ nhớ tại địa chỉ đó; opcode có thể xác định nhóm lệnh trong khi các trường phụ chọn biến thể cụ thể; hiệu năng còn phụ thuộc vi kiến trúc, cache, pipeline, dự đoán nhánh và các đặc điểm của workload.

## 12. Kết luận

Cấu trúc lệnh máy mô tả cách một thao tác được biểu diễn thành các trường bit để CPU giải mã và thực thi. Opcode xác định thao tác hoặc nhóm thao tác; toán hạng chỉ dữ liệu và vị trí mà lệnh sử dụng; định dạng lệnh quy định cách các thông tin này được mã hóa. Khi đọc được hợp ngữ và liên hệ nó với mã máy, ta có thể theo dõi dữ liệu đi qua thanh ghi và bộ nhớ, hiểu luồng điều khiển, cũng như giải thích cách trình biên dịch và CPU phối hợp để chạy chương trình.
