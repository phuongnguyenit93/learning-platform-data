# Bộ chọn, bộ giải mã và bộ cộng nhị phân

## 1. Ba khối mạch tổ hợp quan trọng

Mạch số xử lý thông tin bằng các mức logic, thường được biểu diễn thành bit 0 và 1. Từ các cổng logic cơ bản như AND, OR, NOT và XOR, người thiết kế có thể ghép thành những khối chức năng lớn hơn. Ba khối xuất hiện thường xuyên trong datapath của bộ xử lý và nhiều thiết bị số là **bộ chọn (multiplexer, MUX)**, **bộ giải mã (decoder)** và **bộ cộng nhị phân (binary adder)**.

Mỗi khối giải quyết một nhiệm vụ khác nhau:

- **MUX** chọn một trong nhiều đầu vào và đưa giá trị được chọn tới đầu ra.
- **Decoder** giải mã một mã nhị phân thành một hoặc nhiều tín hiệu đầu ra, thường dùng để chọn một đường hoặc kích hoạt một thành phần.
- **Bộ cộng nhị phân** thực hiện phép cộng các số biểu diễn bằng bit, tạo bit tổng và bit nhớ.

Các khối này thường được kết hợp. Ví dụ, một bộ xử lý dùng decoder để xác định lệnh cần thực hiện, MUX để chọn toán hạng hoặc kết quả phù hợp, và bộ cộng để tính địa chỉ hoặc thực hiện phép cộng số học.

## 2. Bộ chọn (Multiplexer)

### 2.1. Chức năng của MUX

**Multiplexer** là mạch tổ hợp có nhiều đầu vào dữ liệu, một hoặc nhiều tín hiệu chọn và một đầu ra dữ liệu. Tín hiệu chọn xác định đầu vào nào được truyền tới đầu ra.

MUX có thể xem như một công tắc số được điều khiển bằng bit. Với MUX có 2 đầu vào, cần 1 bit chọn; với 4 đầu vào cần 2 bit chọn; tổng quát, MUX có (2^n) đầu vào thường cần (n) bit chọn.

Ký hiệu chức năng:

    D0 ----    D1 -----\
    D2 ------> [ MUX ] ---- Y
    D3 -----/       ^
                   S1,S0

### 2.2. MUX 2:1

MUX 2:1 có hai đầu vào dữ liệu D0, D1, một tín hiệu chọn S và đầu ra Y.

| S | Đầu ra Y |
|---:|---|
| 0 | D0 |
| 1 | D1 |

Biểu thức Boolean:

\[
Y = \overline{S}D_0 + SD_1
\]

Khi S = 0, thành phần \(\overline{S}D_0\) cho phép D0 đi tới đầu ra. Khi S = 1, thành phần SD1 cho phép D1 được chọn. Dấu cộng trong biểu thức Boolean biểu thị phép OR, còn phép nhân biểu thị AND.

Có thể xây dựng MUX 2:1 từ hai cổng AND, một cổng OR và một cổng NOT. Trong mạch thực tế, thư viện logic hoặc cell chuyên dụng có thể triển khai chức năng này hiệu quả hơn.

### 2.3. MUX 4:1

MUX 4:1 có bốn đầu vào D0 đến D3 và hai bit chọn S1, S0. Bảng chọn:

| S1 | S0 | Y |
|---:|---:|---|
| 0 | 0 | D0 |
| 0 | 1 | D1 |
| 1 | 0 | D2 |
| 1 | 1 | D3 |

Biểu thức Boolean dạng tổng các tích:

\[
Y = \overline{S_1}\overline{S_0}D_0
+ \overline{S_1}S_0D_1
+ S_1\overline{S_0}D_2
+ S_1S_0D_3
\]

MUX 4:1 cũng có thể được tạo từ ba MUX 2:1: hai MUX ở tầng đầu chọn giữa D0/D1 và D2/D3 theo S0; MUX ở tầng sau chọn kết quả theo S1.

    D0 ----\
             [MUX 2:1] -- A --\
    D1 ----/       S0           \
                                  [MUX 2:1] ---> Y
    D2 ----\                    /       S1
             [MUX 2:1] -- B --/
    D3 ----/       S0

Cách ghép tầng giúp mở rộng số đầu vào. Với nhiều đầu vào, số tầng và độ trễ phụ thuộc cách tổ chức cây MUX và công nghệ triển khai.

### 2.4. MUX nhiều bit

Trong datapath, dữ liệu thường có độ rộng nhiều bit. Một MUX 32-bit không nhất thiết là một mạch chọn một bit; nó có thể được xem là 32 MUX 2:1 hoạt động song song, cùng dùng tín hiệu chọn S. Mỗi MUX chọn một bit tương ứng của hai toán hạng.

Ví dụ, khi bộ xử lý cần chọn một trong hai giá trị 32-bit để đưa vào ALU, các bit chọn thường được dùng chung để toàn bộ bus dữ liệu được chọn đồng nhất.

### 2.5. Ứng dụng của MUX

- **Chọn toán hạng ALU:** chọn dữ liệu từ thanh ghi, hằng số tức thời hoặc kết quả trung gian.
- **Chọn nguồn ghi thanh ghi:** chọn kết quả từ ALU, bộ nhớ hoặc đường dữ liệu khác.
- **Chọn địa chỉ:** chọn giữa địa chỉ tuần tự và địa chỉ đích của lệnh nhảy.
- **Chọn tín hiệu vào:** điều phối nhiều nguồn dữ liệu dùng chung một khối xử lý.
- **Thiết kế datapath:** kết nối các khối chức năng mà không cần tạo một đường dữ liệu riêng cho mọi trường hợp.

MUX có thể làm tăng độ trễ trên đường dữ liệu. Một cây MUX nhiều tầng có thể trở thành đường tới hạn (critical path), vì vậy thiết kế CPU cân nhắc số tầng chọn, độ rộng bus và vị trí đặt MUX.

## 3. Bộ giải mã (Decoder)

### 3.1. Chức năng của decoder

**Decoder** nhận một mã nhị phân ở đầu vào và kích hoạt đầu ra tương ứng với mã đó. Với decoder n-to-(2^n), có n bit đầu vào và tối đa (2^n) đường đầu ra.

Decoder 2-to-4 nhận hai bit A1, A0 và có bốn đầu ra Y0, Y1, Y2, Y3. Trong decoder active-high thông thường, đúng một đầu ra ở mức 1 cho mỗi tổ hợp đầu vào khi enable được bật.

| A1 | A0 | Y0 | Y1 | Y2 | Y3 |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 0 | 0 |
| 1 | 0 | 0 | 0 | 1 | 0 |
| 1 | 1 | 0 | 0 | 0 | 1 |

Các phương trình:

\[
Y_0 = \overline{A_1}\overline{A_0}
\]

\[
Y_1 = \overline{A_1}A_0
\]

\[
Y_2 = A_1\overline{A_0}
\]

\[
Y_3 = A_1A_0
\]

Mỗi đầu ra tương ứng với một minterm của các bit đầu vào. Các cổng AND và NOT có thể tạo ra các điều kiện này.

### 3.2. Tín hiệu Enable và đầu ra active-low

Nhiều decoder có chân **Enable (EN)** để cho phép hoặc vô hiệu hóa hoạt động. Khi EN không được kích hoạt, tất cả đầu ra có thể về trạng thái không hoạt động. Cực tính của enable và đầu ra phụ thuộc linh kiện.

Một số decoder có đầu ra **active-low**: đầu ra được chọn ở mức 0, còn các đầu ra khác ở mức 1. Khi đọc sơ đồ hoặc datasheet, cần chú ý dấu gạch trên tên tín hiệu, ký hiệu vòng tròn nhỏ ở chân hoặc cách ghi như /Y0, Y0_n. Không thể giả định mọi decoder đều dùng mức 1 để báo chọn.

### 3.3. Mở rộng decoder

Có thể ghép các decoder nhỏ thành decoder lớn hơn. Ví dụ, để tạo decoder 3-to-8 từ hai decoder 2-to-4:

- Hai bit thấp A1, A0 được đưa tới cả hai decoder.
- Bit cao A2 điều khiển enable để chỉ một decoder hoạt động tại một thời điểm.
- Decoder thứ nhất tạo các đầu ra tương ứng với nhóm A2 = 0.
- Decoder thứ hai tạo các đầu ra tương ứng với nhóm A2 = 1.

Như vậy, ba bit đầu vào chọn một trong tám đầu ra. Cách mở rộng này minh họa việc dùng một tín hiệu để phân chia nhóm lựa chọn.

### 3.4. Ứng dụng của decoder

- **Giải mã địa chỉ:** chọn chip nhớ, thanh ghi hoặc thiết bị ngoại vi dựa trên các bit địa chỉ.
- **Điều khiển thanh ghi:** xác định thanh ghi đích cần được ghi.
- **Giải mã lệnh:** giải mã opcode hoặc trường lệnh để tạo tín hiệu điều khiển.
- **Chọn thiết bị:** kích hoạt một đường điều khiển trong hệ thống số.
- **Hiển thị:** chuyển mã số thành tín hiệu điều khiển các phần tử hiển thị, chẳng hạn bộ giải mã BCD sang 7 đoạn.

Decoder có thể tạo nhiều đường đầu ra, nhưng số đường tăng theo hàm mũ của số bit đầu vào. Với n bit, có thể có (2^n) tổ hợp; khi n lớn, thiết kế thường dùng phân cấp hoặc giải mã từng phần để quản lý độ phức tạp.

## 4. Phân biệt MUX và decoder

Hai khối đều dùng các bit điều khiển hoặc bit mã hóa, nhưng nhiệm vụ khác nhau.

| Tiêu chí | Multiplexer | Decoder |
|---|---|---|
| Đầu vào chính | Nhiều đường dữ liệu và bit chọn | Mã nhị phân |
| Đầu ra | Một đường dữ liệu được chọn (hoặc một bus) | Một trong nhiều đường đầu ra được kích hoạt |
| Mục đích | Chọn dữ liệu từ nhiều nguồn | Giải mã mã đầu vào thành tín hiệu điều khiển |
| Ví dụ | Chọn toán hạng cho ALU | Chọn thanh ghi hoặc chip nhớ |
| Số bit chọn/địa chỉ | n bit chọn được (2^n) nguồn | n bit đầu vào xác định tối đa (2^n) đầu ra |

Một decoder có thể giúp tạo tín hiệu chọn cho nhiều thành phần; MUX dùng tín hiệu chọn để quyết định dữ liệu nào đi qua. Hai khối thường phối hợp trong một hệ thống số nhưng không thể thay thế nhau một cách trực tiếp.

## 5. Bộ cộng nhị phân

Bộ cộng nhị phân là mạch tổ hợp thực hiện phép cộng các số biểu diễn bằng bit. Vì hệ thống số thường lưu dữ liệu ở dạng nhị phân, bộ cộng là thành phần quan trọng trong ALU, bộ tăng bộ đếm, tính địa chỉ và nhiều mạch điều khiển.

Khi cộng từng cột nhị phân, kết quả ở một vị trí có thể tạo ra **bit nhớ (carry)** chuyển sang vị trí cao hơn. Vì vậy, bộ cộng cần tạo cả bit tổng và bit nhớ.

### 5.1. Bộ cộng bán phần (Half Adder)

Half Adder cộng hai bit A và B, không có bit nhớ đầu vào. Nó tạo:

- S: bit tổng (Sum).
- C: bit nhớ ra (Carry).

Bảng chân trị:

| A | B | S | C |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Phương trình Boolean:

\[
S = A \oplus B
\]

\[
C = A B
\]

XOR cho kết quả 1 khi hai đầu vào khác nhau; AND cho kết quả 1 khi cả hai đầu vào đều bằng 1.

### 5.2. Bộ cộng toàn phần (Full Adder)

Full Adder cộng ba bit: A, B và Cin (carry-in). Nó tạo bit tổng S và bit nhớ ra Cout (carry-out).

| A | B | Cin | S | Cout |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 0 |
| 0 | 1 | 0 | 1 | 0 |
| 0 | 1 | 1 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 0 | 0 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Phương trình:

\[
S = A \oplus B \oplus C_{in}
\]

\[
C_{out} = AB + AC_{in} + BC_{in}
\]

Một cách viết tương đương:

\[
P = A \oplus B, \quad G = AB
\]

\[
S = P \oplus C_{in}
\]

\[
C_{out} = G + P C_{in}
\]

Trong đó P thường gọi là tín hiệu propagate và G là generate:

- G = 1 khi A và B tự tạo ra carry, bất kể Cin.
- P = 1 khi carry đầu vào sẽ được truyền sang đầu ra theo cách định nghĩa propagate dùng XOR.

Một Full Adder có thể được ghép từ hai Half Adder và một cổng OR để kết hợp hai tín hiệu carry.

    A ----+------[Half Adder]---- P ----[Half Adder]---- S
          |             ^                 ^
    B ----+-------------|                 |
                        |                 |
    Cin ----------------------------------+
          Carry 1                  Carry 2
                 \                  /
                  +------ OR -------+
                           |
                          Cout

## 6. Bộ cộng nhiều bit

### 6.1. Ripple-carry adder

Để cộng hai số n bit, có thể ghép n Full Adder theo chuỗi. Carry-out của bit thấp trở thành carry-in của bit kế tiếp. Cấu trúc này gọi là **ripple-carry adder**.

Ví dụ cộng hai số nhị phân 4 bit:

\[
A = 0101_2 = 5_{10}
\]

\[
B = 0011_2 = 3_{10}
\]

Kết quả:

\[
0101_2 + 0011_2 = 1000_2
\]

Tính từ bit thấp nhất:

| Vị trí bit | A | B | Carry vào | Sum | Carry ra |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 1 | 0 | 1 |
| 2 | 1 | 0 | 1 | 0 | 1 |
| 3 | 0 | 0 | 1 | 1 | 0 |

Carry lan truyền từ bit thấp lên bit cao. Với ripple-carry adder, bit cao phải chờ carry từ các bit thấp hơn, nên độ trễ tăng theo số tầng cộng trong trường hợp xấu nhất.

### 6.2. Carry propagation và độ trễ

Tín hiệu carry là yếu tố ảnh hưởng lớn đến thời gian cộng. Nếu mỗi tầng Full Adder cần một khoảng trễ để tạo Cout, một bộ cộng ripple n bit có đường lan truyền carry qua tối đa n tầng. Điều này làm bộ cộng đơn giản, diện tích nhỏ nhưng có thể chậm khi độ rộng dữ liệu lớn.

Thiết kế cần cân bằng diện tích, công suất và tốc độ. Trong mạch nhỏ, ripple-carry có thể là lựa chọn phù hợp vì cấu trúc đơn giản. Trong datapath hiệu năng cao, người thiết kế có thể chọn cấu trúc tạo carry nhanh hơn.

### 6.3. Carry-lookahead adder

Carry-lookahead adder giảm thời gian chờ bằng cách tính carry từ các tín hiệu generate và propagate. Với bit i:

\[
G_i = A_i B_i
\]

\[
P_i = A_i \oplus B_i
\]

\[
C_{i+1} = G_i + P_i C_i
\]

Thay vì chờ carry đi lần lượt qua từng Full Adder, mạch khai triển biểu thức để tính trước nhiều carry. Ví dụ:

\[
C_2 = G_1 + P_1G_0 + P_1P_0C_0
\]

Cách tính trước giúp giảm độ sâu logic, đổi lại cần thêm cổng và dây nối. Với số bit lớn, thiết kế có thể dùng các cấu trúc phân cấp như nhóm propagate/generate để cân bằng độ trễ và diện tích.

### 6.4. Bộ cộng và bộ trừ

Phép trừ nhị phân có thể được triển khai bằng cách dùng biểu diễn bù hai. Với số n bit:

\[
A - B = A + (\overline{B} + 1)
\]

Vì vậy, một ALU có thể dùng chung bộ cộng cho phép cộng và trừ. Tín hiệu điều khiển SUB có thể chọn giữ nguyên B hoặc đảo các bit B; đồng thời đưa SUB làm carry-in ban đầu. Khi SUB = 0, mạch thực hiện A + B; khi SUB = 1, mạch thực hiện A + NOT(B) + 1.

Cấu trúc khái quát:

    B bus ----[XOR với SUB]----+
                               |
    A bus ---------------------+----[Adder]---- Result
                               |
    SUB -----------------------+---- Carry-in ban đầu

Cách triển khai cụ thể phụ thuộc ISA và thiết kế ALU, nhưng nguyên tắc dùng bù hai giúp tái sử dụng phần cứng cộng.

## 7. Carry, overflow và biểu diễn số có dấu

Carry-out và overflow là hai khái niệm khác nhau.

- **Carry-out** là bit nhớ ra khỏi vị trí cao nhất trong phép cộng không dấu.
- **Overflow** xảy ra khi kết quả toán học nằm ngoài phạm vi biểu diễn của kiểu số có dấu đang dùng.

Với số n bit không dấu, miền giá trị là từ 0 đến (2^n - 1). Với số bù hai có dấu, miền giá trị là từ (-2^{n-1}) đến (2^{n-1}-1).

Ví dụ với 4 bit:

\[
0111_2 + 0001_2 = 1000_2
\]

Nếu diễn giải không dấu, 7 + 1 = 8, biểu diễn 1000 là hợp lệ và không có carry-out. Nếu diễn giải bù hai có dấu, 0111 là +7 và 1000 là -8; phép cộng +7 + 1 vượt phạm vi từ -8 đến +7, nên có signed overflow.

Một cách phát hiện overflow trong phép cộng bù hai là carry vào bit dấu khác carry ra khỏi bit dấu:

\[
V = C_{in,MSB} \oplus C_{out,MSB}
\]

Không nên dùng carry-out như cờ overflow cho số có dấu. ALU thường tạo các cờ trạng thái riêng như zero, negative, carry và overflow để lệnh điều kiện sử dụng đúng ngữ nghĩa.

## 8. Kết hợp MUX, decoder và adder trong datapath

Ba khối này thường cùng xuất hiện trong CPU:

- Decoder giải mã opcode và các trường lệnh để tạo tín hiệu điều khiển.
- MUX chọn toán hạng từ thanh ghi, hằng số tức thời hoặc đường dữ liệu khác.
- Adder thực hiện phép cộng, trừ hoặc tính địa chỉ.

Ví dụ, khi CPU thực hiện lệnh cộng hai thanh ghi:

1. Decoder nhận opcode và tạo tín hiệu điều khiển cho phép đọc hai thanh ghi nguồn.
2. MUX chọn dữ liệu từ cổng đọc thanh ghi hoặc nguồn toán hạng phù hợp.
3. ALU dùng bộ cộng để tính tổng.
4. MUX ở đường ghi kết quả chọn đầu ra ALU.
5. Tín hiệu write-enable cho phép ghi kết quả vào thanh ghi đích.

Với lệnh nhảy có điều kiện, bộ cộng có thể tính địa chỉ kế tiếp hoặc địa chỉ đích, decoder xác định điều kiện, còn MUX chọn địa chỉ nào được đưa vào bộ đếm chương trình (PC).

Sơ đồ khái niệm:

    Mã lệnh
       |
       v
    [Decoder] ------ tín hiệu điều khiển
       |                       |
       v                       v
    [Register file]       [MUX chọn nguồn]
       |                       |
       +-----------------------+
                   |
                   v
                 [ALU]
              (Adder logic)
                   |
                   v
              [MUX kết quả]
                   |
                   v
             Thanh ghi đích

Đây là mô hình đơn giản. CPU thực tế có thể có nhiều cổng đọc, nhiều MUX, nhiều đơn vị thực thi và cơ chế pipeline.

## 9. Những nhầm lẫn thường gặp

**“MUX và decoder đều chỉ là mạch chọn.”** MUX chọn một đường dữ liệu trong nhiều đầu vào; decoder biến mã nhị phân thành các đường điều khiển đầu ra.

**“MUX 4:1 cần bốn bit chọn.”** MUX 4:1 cần hai bit chọn vì hai bit có bốn tổ hợp. Tổng quát, (2^n) lựa chọn cần n bit chọn.

**“Decoder luôn có đúng một đầu ra ở mức 1.”** Điều này đúng với decoder active-high được enable và không xét trạng thái không xác định; nhiều decoder dùng đầu ra active-low hoặc có chân enable với cực tính khác.

**“Half Adder có thể cộng ba bit.”** Half Adder chỉ cộng hai bit và không có carry-in. Full Adder nhận thêm carry-in để ghép thành bộ cộng nhiều bit.

**“Carry-out chính là overflow.”** Carry-out mô tả bit nhớ trong phép cộng không dấu; overflow mô tả kết quả vượt phạm vi biểu diễn số có dấu.

**“Ripple-carry và carry-lookahead có cùng độ trễ.”** Ripple-carry truyền carry qua từng tầng; carry-lookahead tính trước carry để giảm độ sâu logic, đổi lại tăng độ phức tạp phần cứng.

## 10. Kết nối với nền tảng hệ thống máy tính

Các khối mạch này là cầu nối giữa logic Boolean và hoạt động của CPU:

- **Biểu diễn nhị phân:** các bit dữ liệu, địa chỉ và mã lệnh là đầu vào của MUX, decoder và adder.
- **Logic số:** cổng AND, OR, XOR và NOT là nền tảng để xây dựng các phương trình Boolean của từng khối.
- **CPU và ISA:** decoder hỗ trợ điều khiển thực thi lệnh; MUX điều phối datapath; adder phục vụ ALU và tính địa chỉ.
- **Bộ nhớ:** decoder có thể chọn chip hoặc vùng nhớ; adder tính địa chỉ hiệu dụng; MUX chọn dữ liệu đọc hoặc ghi.
- **Biên dịch:** trình biên dịch tạo lệnh máy; bộ điều khiển và datapath của CPU giải mã và thực hiện những lệnh đó.
- **Hiệu năng:** độ trễ MUX và đường carry của adder góp phần quyết định đường tới hạn của mạch.

Khi phân tích một datapath, hãy hỏi tín hiệu nào quyết định nguồn dữ liệu, mã nhị phân nào được giải mã thành điều khiển, và phép toán số học được thực hiện bằng cấu trúc cộng nào. Từ ba câu hỏi này, có thể lần theo cách bit di chuyển và biến đổi trong CPU ở mức mạch số.

