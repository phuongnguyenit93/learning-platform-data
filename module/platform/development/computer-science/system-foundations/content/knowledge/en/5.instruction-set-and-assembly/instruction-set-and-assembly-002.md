# Các kiểu định địa chỉ: tức thời, thanh ghi, trực tiếp và gián tiếp

Một lệnh máy không chỉ nói CPU cần làm phép toán gì; nó còn phải chỉ ra **toán hạng nằm ở đâu**. Giá trị có thể được ghi ngay trong lệnh, nằm trong một thanh ghi, được lưu tại một địa chỉ bộ nhớ đã biết hoặc được truy cập thông qua một địa chỉ lấy từ nơi khác. Quy tắc xác định vị trí toán hạng đó được gọi là **kiểu định địa chỉ** (*addressing mode*).

Bài học thuộc chương **Tập lệnh và hợp ngữ** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Hiểu định địa chỉ giúp đọc hợp ngữ, giải thích cách CPU truy cập thanh ghi và bộ nhớ, hiểu trình biên dịch sinh lệnh, cũng như phân tích hiệu năng và lỗi trong chương trình hệ thống. Cùng một phép cộng hoặc tải dữ liệu có thể cần những lệnh khác nhau tùy ISA (Instruction Set Architecture — kiến trúc tập lệnh) và cách toán hạng được đặt.

Sau bài này, bạn có thể:

- Phân biệt **giá trị tức thời**, **toán hạng thanh ghi** và **toán hạng trong bộ nhớ**.
- Giải thích định địa chỉ trực tiếp và gián tiếp bằng địa chỉ hiệu dụng.
- Lần theo các lần đọc bộ nhớ khi một lệnh sử dụng con trỏ hoặc con trỏ tới con trỏ.
- Đọc ví dụ hợp ngữ tổng quát và nhận ra cú pháp cụ thể của RISC-V/x86.
- Phân biệt định địa chỉ cơ sở, chỉ số, PC-relative và các dạng mở rộng thường gặp.
- Tránh nhầm lẫn giữa nạp một hằng số địa chỉ với đọc dữ liệu đang nằm tại địa chỉ đó.

## 1. Lệnh máy phải xác định toán hạng

Một lệnh thường có **opcode** (mã thao tác) và một hay nhiều thông tin mô tả toán hạng. Ví dụ, lệnh cộng có thể cộng hai thanh ghi; lệnh tải có thể đọc một giá trị từ bộ nhớ; lệnh so sánh có thể so sánh một thanh ghi với hằng số.

Xét ý tưởng:

```text
ADD R3, R1, R2
```

CPU hiểu rằng cần cộng giá trị ở R1 với giá trị ở R2 rồi ghi kết quả vào R3. Cả hai toán hạng nguồn nằm trong thanh ghi.

Một lệnh khác:

```text
LOAD R3, [0x1000]
```

Theo ký hiệu giả lập trong bài, CPU đọc dữ liệu tại địa chỉ bộ nhớ 0x1000 rồi đưa vào R3. Dấu ngoặc vuông biểu thị **truy cập bộ nhớ tại địa chỉ được nêu** trong cú pháp giả lập này.

Kiểu định địa chỉ trả lời câu hỏi: *lệnh lấy giá trị toán hạng bằng cách nào?* Để trả lời chính xác, cần phân biệt ba khái niệm:

- **Giá trị (value):** số hoặc chuỗi bit mà phép toán sử dụng.
- **Địa chỉ (address):** vị trí xác định trong không gian địa chỉ.
- **Địa chỉ hiệu dụng (effective address, EA):** địa chỉ bộ nhớ cuối cùng được tính hoặc lấy ra để truy cập toán hạng.

Một thanh ghi có thể chứa giá trị số bình thường hoặc chứa một địa chỉ. CPU không tự biết ý nghĩa của bit trong thanh ghi; ngữ nghĩa của lệnh quyết định chúng được dùng làm dữ liệu hay địa chỉ.

### 1.1. Phân biệt toán hạng tức thời và toán hạng bộ nhớ

Hai lệnh sau có ý nghĩa khác nhau:

```text
MOV R1, #0x1000
LOAD R1, [0x1000]
```

Theo ký hiệu tổng quát:

- Lệnh thứ nhất **đưa chính giá trị 0x1000 vào R1**. Không cần đọc nội dung tại địa chỉ 0x1000.
- Lệnh thứ hai **đọc dữ liệu trong bộ nhớ tại địa chỉ 0x1000** rồi đưa dữ liệu đó vào R1.

Nếu MEM[0x1000] = 0x2A, xét từng lệnh độc lập từ cùng trạng thái ban đầu: lệnh thứ nhất làm R1 chứa 0x1000; lệnh thứ hai làm R1 chứa 0x2A. Nhầm lẫn giữa hai thao tác này là một trong những lỗi phổ biến khi đọc hợp ngữ và làm việc với con trỏ.

### 1.2. Cú pháp phụ thuộc ISA và assembler

Các tên như *immediate*, *register*, *direct* và *indirect* là cách phân loại khái niệm. Mỗi kiến trúc có tập lệnh và cú pháp riêng:

- Có ISA cho phép toán hạng bộ nhớ xuất hiện trực tiếp trong lệnh số học; ISA khác yêu cầu tải dữ liệu vào thanh ghi trước rồi mới tính toán.
- Có ISA mã hóa địa chỉ tuyệt đối trong một lệnh; ISA khác ưu tiên địa chỉ tương đối theo PC hoặc dùng lệnh tạo địa chỉ.
- Một assembler có thể hỗ trợ **pseudo-instruction** (lệnh giả) được mở rộng thành nhiều lệnh máy.

Vì vậy, ví dụ dạng LOAD R1, [R2] trong bài là **ký hiệu hợp ngữ tổng quát** để giải thích cơ chế. Khi đọc mã thực, cần xác định ISA, chế độ thực thi, quy ước assembler và kích thước toán hạng.

## 2. Định địa chỉ tức thời (immediate addressing)

Với **định địa chỉ tức thời**, giá trị toán hạng được mã hóa ngay trong phần lệnh. CPU lấy giá trị từ các bit của lệnh đã giải mã, thay vì đọc giá trị đó từ một thanh ghi dữ liệu hoặc một ô nhớ riêng.

```text
LOAD R1, #25
ADD  R2, R1, #7
```

Diễn giải:

1. LOAD R1, #25: nạp hằng số 25 vào R1.
2. ADD R2, R1, #7: cộng R1 với hằng số 7 rồi ghi kết quả vào R2, nếu ISA hỗ trợ dạng cộng có toán hạng tức thời.

Dấu # là quy ước trong một số cú pháp, không phải ký tự bắt buộc của mọi assembler. Một số assembler viết MOV EAX, 25, còn RISC-V có dạng ADDI t0, zero, 25.

### 2.1. Ưu điểm và giới hạn

**Ưu điểm**

- Không cần một lần đọc dữ liệu riêng từ bộ nhớ để lấy hằng số.
- Thích hợp với hằng số nhỏ, mặt nạ bit, độ lệch hoặc giá trị điều khiển.
- Làm rõ giá trị mà lệnh đang sử dụng.

**Giới hạn**

- Trường immediate có độ rộng hữu hạn, nên không phải hằng số nào cũng biểu diễn trực tiếp trong một lệnh.
- Một số ISA chỉ hỗ trợ một tập giá trị hoặc cách mã hóa nhất định (ví dụ immediate có dấu, dịch bit hoặc ghép nhiều trường).
- Muốn dùng hằng số lớn, assembler/trình biên dịch có thể sinh nhiều lệnh để tạo giá trị hoặc nạp giá trị từ vùng dữ liệu.

Ví dụ, nếu một trường immediate rộng 12 bit và được hiểu là số nguyên không dấu, nó biểu diễn được từ 0 đến 4095. Nếu cùng 12 bit được hiểu theo bù hai có dấu, miền giá trị là -2048 đến 2047. Độ rộng và quy tắc mở rộng dấu/không dấu do ISA quy định.

### 2.2. Immediate không phải địa chỉ bộ nhớ

Một immediate có thể *mang một con số trông giống địa chỉ*, nhưng bản thân kiểu định địa chỉ vẫn là tức thời:

```text
MOV R0, #4096       ; R0 nhận giá trị 4096
LOAD R1, [R0]       ; đọc dữ liệu tại địa chỉ đang nằm trong R0
```

Sau lệnh đầu, R0 chứa số 4096. Chỉ lệnh thứ hai mới dùng số đó như địa chỉ bộ nhớ. Muốn xác định một toán hạng là immediate hay memory operand, hãy nhìn xem lệnh lấy **giá trị** trực tiếp từ trường lệnh hay thực hiện truy cập bộ nhớ.

## 3. Định địa chỉ thanh ghi (register addressing)

Với **định địa chỉ thanh ghi**, toán hạng nằm trong một thanh ghi CPU được chỉ định bởi lệnh. Lệnh mã hóa số hiệu hoặc tên thanh ghi; CPU đọc giá trị từ thanh ghi đó.

```text
MOV R1, R2
ADD R3, R1, R2
SUB R4, R4, R5
```

Ví dụ với R1 = 12, R2 = 8:

```text
ADD R3, R1, R2
=> R3 = 12 + 8 = 20
```

Không cần đọc toán hạng nguồn từ RAM. CPU thường có thể truy cập các thanh ghi đa dụng nhanh hơn truy cập bộ nhớ chính, dù thời gian thực tế còn phụ thuộc pipeline, phụ thuộc dữ liệu, loại thanh ghi và vi kiến trúc.

### 3.1. Thanh ghi có vai trò gì?

Thanh ghi là vùng lưu trữ nhỏ, tốc độ cao nằm trong CPU hoặc gắn chặt với lõi xử lý. Tùy ISA, có thể gặp:

- **General-purpose registers (GPR):** lưu số nguyên, địa chỉ, kết quả trung gian và dữ liệu tổng quát.
- **Program Counter (PC):** giữ địa chỉ lệnh tiếp theo theo quy ước kiến trúc.
- **Stack Pointer (SP):** thường trỏ tới đỉnh stack của luồng/chương trình.
- **Thanh ghi trạng thái/flags:** lưu các cờ như zero, carry, sign hoặc overflow trên kiến trúc có các cờ này.
- **Thanh ghi dấu phẩy động/vector:** phục vụ dữ liệu số thực, SIMD hoặc vector.

Khi một lệnh dùng thanh ghi làm toán hạng, nội dung của thanh ghi được dùng như giá trị. Nếu lệnh tải/ghi dùng thanh ghi làm địa chỉ cơ sở, nội dung đó lại được diễn giải thành địa chỉ. **Vai trò phụ thuộc lệnh**, không phụ thuộc riêng tên thanh ghi.

### 3.2. Register addressing và register indirect khác nhau

Hai dạng sau không giống nhau:

```text
ADD R0, R1, R2
LOAD R0, [R1]
```

- ADD R0, R1, R2: R1 và R2 chứa **giá trị** được cộng; không có truy cập bộ nhớ để lấy toán hạng.
- LOAD R0, [R1]: R1 chứa **địa chỉ**; CPU dùng địa chỉ đó để đọc dữ liệu trong bộ nhớ.

Lệnh thứ hai thường được xếp vào **định địa chỉ gián tiếp qua thanh ghi** (register-indirect), không phải định địa chỉ thanh ghi thuần túy.

## 4. Định địa chỉ trực tiếp (direct addressing)

Với **định địa chỉ trực tiếp**, trường địa chỉ của lệnh chỉ ra trực tiếp vị trí toán hạng trong bộ nhớ (hoặc một độ lệch được kiến trúc diễn giải trực tiếp thành địa chỉ). CPU dùng địa chỉ đó để đọc hoặc ghi dữ liệu.

Ký hiệu giả lập:

```text
LOAD R1, [0x1000]
STORE [0x1004], R1
```

Giả sử:

```text
MEM[0x1000] = 42
MEM[0x1004] = 0
```

Sau LOAD R1, [0x1000], R1 nhận giá trị 42. Sau STORE [0x1004], R1, nội dung ở địa chỉ 0x1004 được ghi thành 42.

### 4.1. Vì sao gọi là “trực tiếp”?

Địa chỉ toán hạng được xác định từ trường địa chỉ trong lệnh mà không phải đọc một con trỏ từ vị trí khác trước. Luồng truy cập có thể hình dung:

```text
Các bit địa chỉ trong lệnh
          |
          v
Địa chỉ hiệu dụng (EA)
          |
          v
Đọc/ghi ô nhớ tại EA
```

Trường địa chỉ không nhất thiết chứa toàn bộ địa chỉ vật lý cuối cùng. Một số kiến trúc kết hợp trường địa chỉ với segment, base hoặc quy tắc ánh xạ; một số ISA dùng PC-relative hoặc relocation. Cách gọi “direct” trong giáo trình có thể hơi khác nhau, nên cần dựa vào định nghĩa của ISA đang học.

### 4.2. Ưu điểm và giới hạn

Định địa chỉ trực tiếp dễ hiểu vì địa chỉ nằm ngay trong lệnh, phù hợp với một số biến toàn cục, vùng dữ liệu cố định hoặc thanh ghi thiết bị ánh xạ bộ nhớ. Tuy nhiên:

- Trường địa chỉ trong lệnh có kích thước giới hạn.
- Mã có thể khó di chuyển nếu chứa địa chỉ tuyệt đối cần được sửa khi nạp ở vị trí khác.
- Một địa chỉ cố định không thuận tiện cho mảng, cấu trúc dữ liệu động hoặc nhiều bản sao dữ liệu.
- Một số ISA hiện đại không hỗ trợ dạng absolute memory operand tổng quát trong mọi chế độ; chúng dùng PC-relative hoặc tạo địa chỉ trong thanh ghi.

Ví dụ minh họa kiểu trực tiếp trong một chế độ x86 32 bit (cú pháp phụ thuộc assembler):

```asm
; Ví dụ khái niệm trong chế độ 32 bit
mov eax, dword [0x00401000]  ; đọc 4 byte tại địa chỉ cố định
```

Không nên dùng nguyên ví dụ này để suy ra mọi dạng mã hóa x86-64: địa chỉ tuyệt đối có giới hạn mã hóa, và mã vị trí độc lập thường dùng tham chiếu RIP-relative hoặc tạo địa chỉ theo cách khác.

## 5. Định địa chỉ gián tiếp (indirect addressing)

Với **định địa chỉ gián tiếp**, lệnh không chỉ tới dữ liệu cuối cùng ngay trong trường địa chỉ. Thay vào đó, nó xác định một nơi chứa **địa chỉ của toán hạng**. CPU phải lấy địa chỉ đó rồi mới truy cập dữ liệu.

Một cách hình dung:

```text
Lệnh
 |
 v
Đọc địa chỉ con trỏ
 |
 v
Địa chỉ hiệu dụng của dữ liệu
 |
 v
Đọc/ghi dữ liệu
```

Khái niệm này rất gần với **con trỏ (pointer)** trong ngôn ngữ lập trình: biến con trỏ lưu địa chỉ của đối tượng khác. Định địa chỉ gián tiếp giúp xử lý cấu trúc dữ liệu động, mảng, danh sách liên kết, bảng hàm và bộ đệm.

### 5.1. Gián tiếp qua thanh ghi (register-indirect)

Địa chỉ của toán hạng nằm trong một thanh ghi:

```text
LOAD R1, [R2]
```

Nếu R2 = 0x2000 và MEM[0x2000] = 99, CPU đọc dữ liệu 99 vào R1. Địa chỉ hiệu dụng là:

```text
EA = R2 = 0x2000
R1 = MEM[EA] = 99
```

Thanh ghi R2 chứa địa chỉ, không phải giá trị 99. Đây là mẫu thường gặp khi trình biên dịch truy cập qua con trỏ.

### 5.2. Gián tiếp qua bộ nhớ (memory-indirect)

Trong một số kiến trúc hoặc ký hiệu lệnh, trường địa chỉ chỉ tới một ô nhớ đang lưu con trỏ; CPU đọc con trỏ rồi truy cập địa chỉ được trỏ tới. Dạng tổng quát:

```text
LOAD R1, [[0x1000]]
```

Nếu:

```text
MEM[0x1000] = 0x3000
MEM[0x3000] = 77
```

thì CPU đọc con trỏ 0x3000 ở 0x1000, rồi đọc dữ liệu 77 ở 0x3000. Kết quả R1 bằng 77.

Ký hiệu hai cặp ngoặc vuông chỉ là cách viết giải thích; không phải cú pháp chung của mọi ISA. Nhiều kiến trúc không có một lệnh đơn hỗ trợ memory-indirect tổng quát; phần mềm thực hiện bằng hai lần tải:

```text
LOAD R2, [0x1000]   ; R2 = MEM[0x1000] = 0x3000
LOAD R1, [R2]       ; R1 = MEM[0x3000] = 77
```

### 5.3. Gián tiếp nhiều cấp và con trỏ tới con trỏ

Trong C, một con trỏ có thể trỏ tới một con trỏ khác:

```c
int value = 77;
int *p = &value;
int **pp = &p;

int a = *p;    // đọc value thông qua p
int b = **pp;  // qua pp tới p, rồi tới value
```

Về ý tưởng, p chứa địa chỉ của value; pp chứa địa chỉ của biến con trỏ p. Khi đọc **pp, chương trình phải lần theo hai cấp tham chiếu. Trình biên dịch có thể dùng nhiều lệnh tải, nhưng số lệnh và cách lưu tạm phụ thuộc kiến trúc và tối ưu hóa.

### 5.4. Ưu điểm và chi phí

Định địa chỉ gián tiếp linh hoạt: cùng một lệnh có thể truy cập các phần tử khác nhau khi thanh ghi con trỏ thay đổi. Nó là nền tảng của mảng, danh sách liên kết, đối tượng cấp phát động và nhiều cấu trúc dữ liệu.

Đổi lại, mỗi cấp gián tiếp có thể cần thêm lần đọc bộ nhớ. Nếu địa chỉ con trỏ chưa có trong cache, CPU có thể phải chờ dữ liệu từ cache cấp thấp hoặc RAM. Truy cập gián tiếp phụ thuộc dữ liệu trước đó, nên thường khó song song hóa hơn nhiều truy cập độc lập. Tuy nhiên, không thể kết luận một addressing mode luôn có số chu kỳ cố định: cache, dự đoán, pipeline, vi kiến trúc và ISA đều ảnh hưởng.

## 6. Ví dụ tổng hợp: cùng dữ liệu, bốn kiểu định địa chỉ

Giả sử bộ nhớ byte-addressed và các lệnh LOAD/STORE trong ví dụ giả lập tải/ghi một giá trị 32 bit. Trạng thái ban đầu:

| Vị trí | Nội dung |
| --- | --- |
| R1 | 0x1000 |
| R2 | 0x2000 |
| MEM[0x1000] | 42 |
| MEM[0x1004] | 0x2000 |
| MEM[0x2000] | 99 |

Các lệnh:

| Kiểu | Lệnh giả lập | Kết quả |
| --- | --- | --- |
| Tức thời | MOV R0, #42 | R0 nhận hằng số 42 |
| Thanh ghi | MOV R0, R1 | R0 nhận giá trị đang có trong R1, tức 0x1000 |
| Trực tiếp | LOAD R0, [0x1000] | R0 nhận MEM[0x1000], tức 42 |
| Gián tiếp qua thanh ghi | LOAD R0, [R1] | R0 nhận MEM[R1], tức 42 |
| Gián tiếp qua bộ nhớ hai cấp | LOAD R0, [[0x1004]] | Đọc con trỏ 0x2000, rồi đọc MEM[0x2000], tức 99 |

Hai lệnh MOV R0, #42 và LOAD R0, [0x1000] có thể cho cùng kết quả R0 bằng 42, nhưng đường lấy dữ liệu khác nhau: một lệnh lấy hằng số trong instruction, lệnh kia truy cập bộ nhớ.

### 6.1. Sơ đồ so sánh luồng lấy toán hạng

```mermaid
flowchart TD
    I["Tức thời: giá trị nằm trong lệnh"] --> V["Giá trị toán hạng"]
    R["Thanh ghi: đọc giá trị từ Rn"] --> V
    D["Trực tiếp: địa chỉ trong trường lệnh"] --> M["Đọc/ghi MEM[EA]"]
    G["Gián tiếp: lấy địa chỉ từ con trỏ"] --> EA["Địa chỉ hiệu dụng"]
    EA --> M
```

Sơ đồ tóm tắt cách lấy toán hạng. Với gián tiếp nhiều cấp, CPU có thể phải đọc thêm một hay nhiều con trỏ trước khi tới dữ liệu cuối cùng.

## 7. Các dạng định địa chỉ liên quan thường gặp

Bốn nhóm ở trên là nền tảng. Trong tài liệu ISA, bạn sẽ gặp nhiều dạng kết hợp, đặc biệt khi tính địa chỉ mảng, biến cục bộ, stack và nhánh.

### 7.1. Base + displacement (cơ sở + độ lệch)

CPU cộng một độ lệch được mã hóa trong lệnh với giá trị thanh ghi cơ sở:

```text
EA = Rbase + displacement
LOAD R1, [R2 + 12]
```

Nếu R2 bằng 0x1000, địa chỉ hiệu dụng là 0x100C. Dạng này rất hữu ích để truy cập trường trong cấu trúc, biến cục bộ hoặc phần tử ở vị trí cố định so với con trỏ.

### 7.2. Indexed addressing (định địa chỉ theo chỉ số)

Địa chỉ được tính từ địa chỉ cơ sở và chỉ số:

```text
EA = base + index × element_size
```

Ví dụ mảng số nguyên 4 byte, phần tử thứ 3 (đếm từ 0):

```text
base = 0x4000
index = 3
element_size = 4
EA = 0x4000 + 3 × 4 = 0x400C
```

Một số ISA mã hóa hệ số scale trong lệnh; ISA khác cần lệnh dịch hoặc cộng để tính địa chỉ. Cần phân biệt **chỉ số phần tử** với **độ lệch byte**: với phần tử 4 byte, index 3 tạo độ lệch 12 byte.

### 7.3. Base + index + displacement

Một dạng tổng quát thường gặp:

```text
EA = base + index × scale + displacement
```

Trong x86-64, một toán hạng bộ nhớ có thể dùng base, index, scale và displacement trong một biểu thức. Ví dụ Intel syntax:

```asm
mov eax, DWORD PTR [rbx + rcx*4 + 8]
```

Lệnh đọc một giá trị 32 bit tại địa chỉ RBX + RCX × 4 + 8. Đây là ví dụ base-indexed với displacement; địa chỉ cuối cùng vẫn được tính trước khi truy cập bộ nhớ.

### 7.4. PC-relative (tương đối theo bộ đếm chương trình)

Địa chỉ đích được tính từ PC và một độ lệch:

```text
EA hoặc target = PC + displacement
```

Dạng PC-relative thường được dùng cho nhánh có điều kiện, nhánh không điều kiện hoặc truy cập dữ liệu gần vị trí lệnh. Nó hỗ trợ mã vị trí độc lập và giảm nhu cầu mã hóa địa chỉ tuyệt đối đầy đủ. Quy ước PC chỉ tới lệnh hiện tại, lệnh kế tiếp hay một điểm cụ thể khác tùy ISA.

### 7.5. Định địa chỉ stack

Stack thường được truy cập qua **Stack Pointer (SP)** và đôi khi **Frame Pointer (FP)**. Ví dụ, một biến cục bộ có thể nằm tại độ lệch âm so với FP trong một quy ước stack cụ thể:

```text
LOAD R1, [FP - 8]
```

Đây là dạng base + displacement, trong đó FP làm thanh ghi cơ sở. Lệnh PUSH/POP hoặc các lệnh stack chuyên dụng có thể cập nhật SP ngầm định. Stack thường chứa địa chỉ trả về, thanh ghi được lưu, biến cục bộ và dữ liệu tạm; bố cục chính xác do ABI, compiler và ISA quyết định.

### 7.6. Auto-increment và auto-decrement

Một số ISA hỗ trợ cập nhật con trỏ đồng thời với truy cập:

- **Post-increment:** dùng địa chỉ hiện tại rồi tăng con trỏ.
- **Pre-decrement:** giảm con trỏ trước rồi mới truy cập.

Mô hình:

```text
LOAD R0, [R1]+     ; R0 = MEM[R1], sau đó R1 = R1 + size
LOAD R0, -[R1]     ; R1 = R1 - size, rồi R0 = MEM[R1]
```

Đây chỉ là ký hiệu minh họa; cú pháp và việc hỗ trợ phụ thuộc ISA. size là kích thước toán hạng theo byte trong mô hình byte-addressed. Những dạng này hữu ích khi duyệt mảng hoặc stack, nhưng cần hiểu rõ thứ tự cập nhật để tránh lệch một phần tử.

## 8. Ví dụ trên ISA cụ thể

### 8.1. RISC-V: immediate, register và base + offset

RISC-V là ISA kiểu load/store: phép toán số nguyên thông thường làm việc trên thanh ghi; lệnh load/store riêng truy cập bộ nhớ. Ví dụ RV32I:

```asm
addi t0, zero, 25    # t0 = 25 (immediate)
addi t1, zero, 7     # t1 = 7
add  t2, t0, t1      # t2 = t0 + t1 (register)

lw   t3, 12(s0)      # t3 = word tại địa chỉ s0 + 12
sw   t3, 16(s0)      # ghi word từ t3 vào địa chỉ s0 + 16
```

Giải thích:

- ADDI dùng immediate có dấu trong lệnh.
- ADD lấy hai toán hạng từ thanh ghi.
- LW tính địa chỉ hiệu dụng từ thanh ghi cơ sở S0 cộng độ lệch 12 byte, rồi tải một word.
- SW tính địa chỉ tương tự và ghi word ra bộ nhớ.

RISC-V cơ bản không có lệnh load với địa chỉ tuyệt đối tùy ý trực tiếp như ký hiệu giả lập LOAD R1, [0x1000]. Assembler có thể cung cấp pseudo-instruction như LA để tạo địa chỉ symbol bằng một chuỗi lệnh phù hợp, sau đó LW/SW truy cập qua thanh ghi. Vì vậy, không nên gọi mọi dạng base + offset là direct addressing: địa chỉ hiệu dụng ở đây phụ thuộc giá trị thanh ghi cơ sở.

### 8.2. x86-64: thanh ghi, immediate, RIP-relative và gián tiếp

Ví dụ theo Intel syntax:

```asm
mov eax, 42                    ; immediate: EAX = 42
mov ebx, eax                   ; register: EBX = EAX
mov ecx, DWORD PTR [rbx]       ; register-indirect: đọc tại địa chỉ trong RBX
mov edx, DWORD PTR [rbx+8]     ; base + displacement
mov esi, DWORD PTR [rip+value] ; tham chiếu dữ liệu RIP-relative
```

Trong các toán hạng bộ nhớ, dấu ngoặc vuông biểu thị truy cập bộ nhớ. DWORD PTR chỉ kích thước 4 byte trong cú pháp assembler Intel; nó không phải một kiểu định địa chỉ riêng. RIP-relative tính địa chỉ dữ liệu từ vị trí lệnh theo quy tắc của x86-64, thường được dùng cho mã vị trí độc lập.

### 8.3. Một ví dụ C và cách compiler có thể dùng gián tiếp

```c
int read_item(const int *array, unsigned index) {
    return array[index];
}
```

Biểu thức array[index] tương đương về ý tưởng với *(array + index). Compiler cần tính địa chỉ phần tử từ con trỏ cơ sở và chỉ số đã nhân với kích thước phần tử, rồi tải giá trị. Trên một ISA, phép tính có thể nằm ngay trong addressing mode; trên ISA khác, compiler tạo địa chỉ bằng một hoặc nhiều lệnh số học trước khi load.

Điều quan trọng khi đọc mã máy là lần theo:

1. Thanh ghi nào đang giữ con trỏ cơ sở?
2. Chỉ số được nhân với kích thước phần tử bằng cách nào?
3. Độ lệch được cộng vào ở đâu?
4. Lệnh nào thực sự đọc bộ nhớ?
5. Kết quả được đặt vào thanh ghi nào?

## 9. So sánh bốn kiểu chính

| Kiểu định địa chỉ | Toán hạng được lấy từ đâu? | Có truy cập bộ nhớ dữ liệu? | Ví dụ ký hiệu tổng quát |
| --- | --- | --- | --- |
| Tức thời | Trường giá trị trong lệnh | Không cần đọc dữ liệu từ RAM để lấy toán hạng | ADD R1, R2, #5 |
| Thanh ghi | Thanh ghi được chỉ định | Không cần đọc toán hạng từ RAM | ADD R1, R2, R3 |
| Trực tiếp | Địa chỉ được nêu trực tiếp trong lệnh | Có, đọc/ghi tại địa chỉ đó | LOAD R1, [0x1000] |
| Gián tiếp | Một nơi chứa địa chỉ của dữ liệu | Có; có thể cần một lần đọc con trỏ trước khi đọc dữ liệu | LOAD R1, [R2] |

### 9.1. Cách nhận diện nhanh

- Thấy một hằng số được đặt như toán hạng và không có ký hiệu truy cập bộ nhớ: thường là **immediate**.
- Thấy tên thanh ghi làm toán hạng: thường là **register**.
- Thấy một địa chỉ bộ nhớ cố định được mã hóa trực tiếp trong lệnh: có thể là **direct** theo mô hình giáo trình.
- Thấy thanh ghi hoặc vùng nhớ chứa một địa chỉ rồi dùng địa chỉ đó để đọc/ghi dữ liệu: **indirect**.
- Thấy biểu thức base/index/displacement: tính EA trước, sau đó xem lệnh dùng EA để truy cập bộ nhớ hay dùng nó làm đích nhánh.

Các dấu hiệu cú pháp chỉ là gợi ý. Cần đọc tài liệu ISA để biết chính xác dấu #, dấu ngoặc, toán hạng symbol và cách assembler mã hóa chúng.

## 10. Tác động tới hiệu năng và thiết kế chương trình

Kiểu định địa chỉ ảnh hưởng đến kích thước lệnh, số lần truy cập bộ nhớ và khả năng tận dụng pipeline:

- Immediate nhỏ thường giúp tránh một lần tải dữ liệu riêng, nhưng hằng số lớn có thể cần nhiều lệnh hoặc một lần tải.
- Toán hạng thanh ghi thường tránh truy cập RAM cho dữ liệu nguồn và thuận lợi cho phép toán số học.
- Direct có thể đơn giản khi truy cập vùng dữ liệu cố định, nhưng địa chỉ tuyệt đối có thể làm mã khó di chuyển hoặc khó dùng chung.
- Indirect linh hoạt cho dữ liệu động, nhưng tạo phụ thuộc địa chỉ và có thể thêm lần đọc bộ nhớ.
- Base/indexed giúp truy cập mảng và cấu trúc hiệu quả; cách ISA mã hóa độ lệch/scale quyết định số lệnh cần thiết.

Không nên đánh giá hiệu năng chỉ bằng tên addressing mode. Trên CPU hiện đại, dữ liệu có thể nằm trong L1/L2/L3 cache; một lần tải từ cache có thể nhanh hơn nhiều so với RAM, và nhiều lệnh có thể được thực thi ngoài thứ tự. Ngược lại, chuỗi con trỏ phụ thuộc nhau có thể làm CPU phải chờ từng lần tải. Cần xem assembly thực tế, dữ liệu, cache behavior và phép đo trên đúng nền tảng.

### 10.1. Tính đúng đắn, kích thước và căn chỉnh

Khi đọc/ghi toán hạng bộ nhớ, ngoài EA cần kiểm tra:

- **Kích thước truy cập:** byte, halfword, word, doubleword hay vector.
- **Căn chỉnh (alignment):** một số ISA hoặc loại truy cập yêu cầu địa chỉ chia hết cho ranh giới nhất định; ISA khác hỗ trợ truy cập không căn chỉnh với chi phí hoặc hạn chế riêng.
- **Phạm vi hợp lệ:** EA phải nằm trong vùng nhớ được ánh xạ và tiến trình có quyền truy cập.
- **Kiểu dữ liệu và dấu:** cùng chuỗi bit có thể được diễn giải có dấu/không dấu hoặc theo kiểu khác.
- **Thứ tự bộ nhớ:** trong chương trình đa luồng/I/O, thứ tự load/store còn chịu quy tắc memory model và cơ chế đồng bộ.

Một con trỏ sai có thể khiến lệnh gián tiếp đọc vùng nhớ không hợp lệ, gây exception/page fault hoặc lỗi bảo mật. Định địa chỉ không tự kiểm tra rằng đối tượng mà con trỏ trỏ tới còn sống hay có đúng kiểu.

## 11. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “MOV R1, #0x1000 đọc ô nhớ 0x1000.” | Immediate nạp giá trị 0x1000 vào R1; cần một lệnh truy cập bộ nhớ để đọc nội dung tại địa chỉ đó. |
| “Thanh ghi luôn chứa địa chỉ.” | Thanh ghi chỉ chứa bit; lệnh quyết định chúng là dữ liệu, địa chỉ, mask hay giá trị điều khiển. |
| “Register và register-indirect là một.” | Register dùng nội dung thanh ghi làm giá trị; register-indirect dùng nội dung thanh ghi làm địa chỉ để truy cập bộ nhớ. |
| “Direct addressing luôn có địa chỉ vật lý đầy đủ trong instruction.” | Trường địa chỉ có thể được kết hợp với segment, relocation hoặc quy tắc kiến trúc; tên gọi phụ thuộc định nghĩa ISA. |
| “Mọi ISA có cú pháp LOAD R1, [R2].” | Đó là ký hiệu tổng quát; cú pháp và lệnh thực tế khác nhau theo ISA/assembler. |
| “Gián tiếp luôn chậm hơn một số chu kỳ cố định.” | Chi phí phụ thuộc cache, pipeline, vi kiến trúc, phụ thuộc dữ liệu và loại truy cập. |
| “Base + offset là địa chỉ trực tiếp.” | EA được tính từ thanh ghi cơ sở và displacement; đây thường là dạng kết hợp/indirect qua base, tùy cách phân loại của tài liệu. |
| “Một lần dereference luôn an toàn.” | Con trỏ có thể null, sai, hết vòng đời hoặc trỏ vùng không được phép truy cập. |

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Nếu R2 chứa 0x2000, MEM[0x2000] = 55, lệnh giả lập LOAD R1, [R2] đưa giá trị nào vào R1?

**Trả lời:** 55. R2 cung cấp địa chỉ hiệu dụng 0x2000; lệnh đọc dữ liệu tại địa chỉ đó.

**Câu 2.** Lệnh MOV R1, #0x2000 có đọc RAM tại 0x2000 không?

**Trả lời:** Không. Nó nạp hằng số 0x2000 vào R1. Muốn đọc RAM phải có một thao tác load với địa chỉ tương ứng.

**Câu 3.** Một biến con trỏ p chứa địa chỉ 0x3000. Sự khác nhau giữa dùng p như giá trị số và dùng *p trong C là gì?

**Trả lời:** p là giá trị địa chỉ 0x3000; *p truy cập đối tượng được lưu tại địa chỉ đó (với điều kiện con trỏ hợp lệ và đúng kiểu).

**Câu 4.** Một mảng gồm các phần tử 4 byte có base 0x4000. Địa chỉ phần tử index 5 là bao nhiêu?

**Trả lời:** 0x4000 + 5 × 4 = 0x4014.

**Câu 5.** Vì sao không thể nói mọi lệnh dùng immediate đều có thể nạp bất kỳ hằng số 32/64 bit chỉ trong một instruction?

**Trả lời:** Trường immediate có độ rộng và cách mã hóa giới hạn theo ISA. Hằng số lớn có thể cần nhiều lệnh, ghép trường hoặc tải từ bộ nhớ.

**Câu 6.** Trong một chuỗi hai lần dereference, nếu lần tải con trỏ đầu tiên sai thì điều gì có thể xảy ra?

**Trả lời:** Địa chỉ hiệu dụng ở lần tải tiếp theo có thể sai hoặc không hợp lệ, dẫn tới exception/page fault, đọc nhầm dữ liệu hoặc lỗ hổng an toàn bộ nhớ.

## Ghi nhớ

**Tức thời** lấy giá trị từ chính lệnh; **thanh ghi** lấy giá trị từ một thanh ghi; **trực tiếp** dùng địa chỉ được nêu trong lệnh để truy cập bộ nhớ; **gián tiếp** lấy địa chỉ toán hạng từ một con trỏ hoặc một nơi trung gian. Điểm phân biệt cốt lõi là CPU đang lấy **giá trị** hay đang lấy **địa chỉ để tiếp tục truy cập**.

Khi đọc một lệnh hợp ngữ, hãy xác định opcode, vị trí từng toán hạng, cách tính địa chỉ hiệu dụng, kích thước dữ liệu và số lần truy cập bộ nhớ. Sau đó đối chiếu cú pháp với ISA cụ thể. Cách làm này giúp nối tập lệnh với thanh ghi, bộ nhớ, con trỏ, trình biên dịch và hiệu năng của chương trình hệ thống.
