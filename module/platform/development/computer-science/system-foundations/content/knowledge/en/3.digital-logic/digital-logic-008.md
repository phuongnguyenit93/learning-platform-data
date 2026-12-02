# Từ thanh ghi đến bộ nhớ: tổ chức ô nhớ và tín hiệu đọc, ghi

Máy tính cần lưu trạng thái ở nhiều quy mô: một bit trong mạch tuần tự, một nhóm bit trong thanh ghi CPU, một từ trong register file và hàng triệu đến hàng tỷ bit trong bộ nhớ. Dù dung lượng và công nghệ khác nhau, một thao tác lưu trữ đều cần trả lời ba câu hỏi: **địa chỉ nào được chọn, dữ liệu nào được đọc hoặc ghi, và tín hiệu điều khiển nào cho phép thao tác xảy ra**.

Trong logic số, thanh ghi được tạo từ các phần tử nhớ như latch hoặc flip-flop. Một mảng bộ nhớ tổ chức nhiều bit thành các hàng và cột; mạch giải mã địa chỉ chọn một hàng, các đường bit truyền dữ liệu, còn tín hiệu đọc/ghi điều khiển hướng truyền. Hiểu cấu trúc này giúp nối kiến thức cổng logic và mạch tuần tự với register file, SRAM, DRAM và giao tiếp bộ nhớ của CPU.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt latch, flip-flop, thanh ghi và mảng bộ nhớ.
- Giải thích cách tổ chức dung lượng theo số địa chỉ và số bit mỗi từ.
- Tính số bit địa chỉ cần thiết cho một mảng có số từ xác định.
- Mô tả vai trò của address decoder, wordline, bitline và sense amplifier.
- Phân biệt đường địa chỉ, đường dữ liệu và đường điều khiển.
- Giải thích chức năng của chip select, output enable và write enable.
- Mô tả trình tự đọc và ghi trong bộ nhớ bất đồng bộ.
- Phân biệt SRAM và DRAM ở cấp ô nhớ, cách đọc và yêu cầu refresh.
- Giải thích khác biệt giữa giao tiếp bộ nhớ đồng bộ và bất đồng bộ.
- Nhận diện setup time, hold time, access time và nguy cơ bus contention.
- Phân tích ví dụ kết nối nhiều chip nhớ và chọn vùng địa chỉ.

## 1. Từ một bit trạng thái đến thanh ghi

Mạch tổ hợp chỉ tạo đầu ra từ các đầu vào hiện tại. Để lưu trạng thái qua thời gian, mạch cần phần tử nhớ. Hai loại phần tử cơ bản là latch và flip-flop.

### Latch

Latch là phần tử lưu trạng thái nhạy theo mức (*level-sensitive*). Khi tín hiệu enable ở mức cho phép, dữ liệu đầu vào có thể truyền tới đầu ra; khi enable đóng, latch giữ giá trị trước đó.

### Flip-flop

Flip-flop thường lấy mẫu đầu vào tại cạnh lên hoặc cạnh xuống của clock (*edge-triggered*). Sau cạnh kích hoạt, đầu ra giữ trạng thái cho đến cạnh clock phù hợp tiếp theo.

### Thanh ghi

Một thanh ghi n-bit ghép n phần tử lưu trữ để giữ một từ dữ liệu n bit. Thanh ghi thường có thêm tín hiệu điều khiển:

- `CLK`: clock đồng bộ.
- `RESET`: đưa thanh ghi về trạng thái xác định theo thiết kế.
- `LOAD` hoặc `EN`: cho phép nạp giá trị mới.
- `D[n-1:0]`: đầu vào dữ liệu.
- `Q[n-1:0]`: đầu ra trạng thái đã lưu.

```mermaid
flowchart LR
    D[Data input n bit] --> REG[Thanh ghi n bit]
    CLK[Clock] --> REG
    EN[Load / Enable] --> REG
    RESET[Reset] --> REG
    REG --> Q[Data output n bit]
```

Nếu `EN` không được kích hoạt, thanh ghi giữ giá trị cũ. Nếu `EN` được kích hoạt tại cạnh clock, thanh ghi nạp dữ liệu đầu vào theo quy tắc của mạch.

### Thanh ghi khác mảng bộ nhớ ở điểm nào?

Thanh ghi thường được đặt gần datapath và có số lượng nhỏ, truy cập qua các tín hiệu chọn/enable chuyên biệt. Mảng bộ nhớ có nhiều vị trí được đánh địa chỉ; mạch giải mã địa chỉ chọn vị trí cần đọc hoặc ghi. Register file của CPU là trường hợp trung gian: một tập thanh ghi được tổ chức thành mảng và có các cổng đọc/ghi.

## 2. Tổ chức mảng bộ nhớ: số từ và độ rộng từ

Một bộ nhớ có thể được mô tả bằng hai con số:

- **Số từ (depth):** số vị trí có thể được chọn.
- **Độ rộng từ (width):** số bit trong mỗi vị trí.

Ví dụ, bộ nhớ `16 × 8` có 16 từ, mỗi từ 8 bit:

\[
Capacity = 16\times 8 = 128\ bits = 16\ bytes
\]

Vì có 16 vị trí, cần 4 bit địa chỉ:

\[
Address\ bits = \log_2(16)=4
\]

Địa chỉ `0000` chọn từ đầu tiên; `1111` chọn từ thứ 16. Mỗi lần đọc trả về 8 bit của từ được chọn.

| Tổ chức | Số từ | Bit mỗi từ | Tổng dung lượng | Số bit địa chỉ |
|---|---:|---:|---:|---:|
| `8 × 8` | 8 | 8 | 64 bit | 3 |
| `16 × 8` | 16 | 8 | 128 bit | 4 |
| `256 × 8` | 256 | 8 | 2.048 bit | 8 |
| `256 × 16` | 256 | 16 | 4.096 bit | 8 |
| `1024 × 32` | 1.024 | 32 | 32.768 bit | 10 |

Với số từ là lũy thừa của 2, số bit địa chỉ bằng log cơ số 2 của số từ. Nếu số vị trí không phải lũy thừa của 2, số bit địa chỉ vật lý cần ít nhất là \(\lceil\log_2 N\rceil\), nhưng một số mã địa chỉ sẽ không tương ứng vị trí hợp lệ.

### Địa chỉ chọn từ, không phải từng bit

Trong bộ nhớ `16 × 8`, 4 bit địa chỉ chọn một trong 16 hàng/từ. 8 đường dữ liệu biểu diễn 8 bit được đọc hoặc ghi cùng lúc. Địa chỉ và dữ liệu là hai khái niệm khác nhau: tăng độ rộng từ không nhất thiết làm tăng số bit địa chỉ.

## 3. Các khối chính trong một mảng bộ nhớ

Một mảng bộ nhớ số có thể được mô hình hóa bằng các khối:

- **Memory cells:** phần tử lưu từng bit.
- **Address decoder:** giải mã địa chỉ thành tín hiệu chọn hàng hoặc cột.
- **Wordline:** đường chọn một hàng ô nhớ.
- **Bitline:** đường mang tín hiệu đọc/ghi cho các cột bit.
- **Sense amplifier:** khuếch đại và quyết định giá trị nhỏ trên bitline khi đọc.
- **Write driver:** điều khiển bitline để ghi giá trị mới.
- **Control logic:** kết hợp chip select, read/write, enable và timing.

```mermaid
flowchart TB
    ADDR[Address bits] --> DEC[Address decoder]
    DEC --> WL[Wordline select]
    CTRL[Control signals] --> CTRLLOGIC[Control logic]
    CTRLLOGIC --> WL
    DIN[Data input] --> WD[Write drivers]
    WD --> BL[Bitlines]
    WL --> ARRAY[Memory cell array]
    BL <--> ARRAY
    ARRAY --> SA[Sense amplifiers]
    SA --> DOUT[Data output]
```

Sơ đồ là mô hình khái niệm. Mạch thực tế có thể chia decoder thành row decoder và column decoder, dùng nhiều bank/subarray, precharge circuit, sense amplifier theo nhóm cột và các mạch timing riêng.

## 4. Address decoder và chọn đúng ô nhớ

Address decoder nhận một mã nhị phân và kích hoạt đúng một đường chọn trong tập đường đầu ra. Với 4 bit địa chỉ, decoder 4-to-16 có 16 đầu ra; tại một thời điểm chỉ đầu ra tương ứng với địa chỉ hợp lệ được kích hoạt.

Ví dụ:

| Địa chỉ A3 A2 A1 A0 | Đầu ra được chọn |
|---|---|
| `0000` | `Y0` |
| `0001` | `Y1` |
| `0010` | `Y2` |
| `0111` | `Y7` |
| `1111` | `Y15` |

Trong một mảng tổ chức theo hàng/cột, một phần bit địa chỉ có thể chọn hàng và phần còn lại chọn cột. Cách chia cụ thể tùy kích thước mảng và thiết kế mạch.

### Tại sao không nối mọi ô nhớ thẳng vào đầu ra?

Nếu tất cả các ô cùng lái đường dữ liệu, nhiều giá trị sẽ tranh chấp trên một dây. Decoder bảo đảm chỉ hàng được chọn tham gia hoạt động đọc/ghi; mạch chọn cột hoặc multiplexer đưa đúng bit/từ ra bus dữ liệu.

## 5. Wordline, bitline và đường đọc/ghi bên trong

Trong mảng SRAM/DRAM, các ô nhớ được bố trí thành hàng và cột:

- Một **wordline** thường điều khiển transistor truy cập của các ô trong một hàng.
- Các **bitline** chạy dọc cột, mang tín hiệu từ/đến ô nhớ.
- Khi wordline được chọn, ô nhớ nối với bitline qua transistor truy cập.
- Mạch sense amplifier đọc chênh lệch điện áp hoặc điện tích nhỏ trên bitline và tạo mức logic rõ ràng.

```text
                 Bitline 0    Bitline 1    Bitline 2    Bitline 3
                    |            |            |            |
Wordline 0  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
                    |            |            |            |
Wordline 1  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
                    |            |            |            |
Wordline 2  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
                    |            |            |            |
Wordline 3  ------ [cell] ----- [cell] ----- [cell] ----- [cell]
```

Hình vẽ minh họa kết nối hàng/cột, không thể hiện đầy đủ transistor và mạch khuếch đại. Mỗi giao điểm đại diện một bit cell; nhiều bit cell trên cùng hàng thường được chọn đồng thời để tạo thành một từ.

## 6. Ba nhóm tín hiệu của giao tiếp bộ nhớ

Một giao tiếp bộ nhớ song song cơ bản thường có ba nhóm tín hiệu.

### Address bus — bus địa chỉ

Bus địa chỉ chỉ ra vị trí cần truy cập. Nếu có \(k\) bit địa chỉ, có thể biểu diễn tối đa \(2^k\) địa chỉ khác nhau. Địa chỉ có thể là địa chỉ byte hoặc địa chỉ từ tùy kiến trúc.

### Data bus — bus dữ liệu

Bus dữ liệu mang dữ liệu giữa CPU/bộ điều khiển bộ nhớ và chip nhớ. Với bus rộng 8 bit, một lần truyền dữ liệu cơ bản có thể mang 8 bit; giao thức có thể truyền nhiều beat hoặc nhiều byte trong một giao dịch.

Đường dữ liệu thường hai chiều về mặt chức năng:

- Khi đọc, bộ nhớ lái dữ liệu ra bus.
- Khi ghi, CPU hoặc memory controller lái dữ liệu vào bộ nhớ.

### Control signals — tín hiệu điều khiển

Các tín hiệu điều khiển cho biết chip có được chọn không và thao tác nào đang diễn ra. Một số tên phổ biến trong bộ nhớ bất đồng bộ:

| Tín hiệu | Ý nghĩa thường gặp | Tác dụng |
|---|---|---|
| `CS` hoặc `CE` | Chip Select / Chip Enable | Chọn hoặc kích hoạt chip nhớ |
| `OE` | Output Enable | Cho phép chip lái dữ liệu đọc ra |
| `WE` | Write Enable | Cho phép ghi dữ liệu vào chip |
| `CLK` | Clock | Đồng bộ thao tác ở giao tiếp đồng bộ |
| `BYTE_EN` / `BE` | Byte Enable | Chọn byte lane nào được đọc/ghi |

Tên, cực tính và timing thay đổi theo loại chip. Nhiều SRAM bất đồng bộ dùng tín hiệu active-low ký hiệu `CS#`, `OE#`, `WE#`; dấu `#` thường chỉ tín hiệu có hiệu lực ở mức thấp. Không được giả định mọi giao diện DRAM/DDR có cùng bộ chân điều khiển đơn giản này.

## 7. Tín hiệu active-high và active-low

Một tín hiệu **active-high** được kích hoạt khi ở mức logic 1. Một tín hiệu **active-low** được kích hoạt khi ở mức logic 0.

Ví dụ, nếu `WE#` là active-low:

- `WE# = 1`: không yêu cầu ghi.
- `WE# = 0`: write enable đang được kích hoạt.

Ký hiệu gạch trên đầu như \(\overline{WE}\), hậu tố `#`, hoặc tiền tố `nWE` thường được dùng để chỉ active-low. Phải đọc quy ước của datasheet hoặc sơ đồ mạch cụ thể.

## 8. Chu trình đọc trong SRAM bất đồng bộ

Với một SRAM bất đồng bộ điển hình có `CS#`, `OE#` và `WE#` active-low, thao tác đọc khái niệm như sau:

1. Bộ điều khiển đặt địa chỉ lên address bus.
2. Kích hoạt chip bằng cách kéo `CS#` xuống mức thấp.
3. Giữ `WE#` ở mức không hoạt động để không ghi.
4. Kích hoạt output bằng `OE#` mức thấp.
5. Chờ địa chỉ và các tín hiệu điều khiển ổn định đủ thời gian truy cập.
6. SRAM lái dữ liệu hợp lệ lên data bus.
7. Bộ điều khiển lấy mẫu dữ liệu trong cửa sổ hợp lệ.
8. Nhả `OE#`/`CS#` khi kết thúc chu kỳ; đầu ra chip trở về high-impedance theo đặc tả.

Trạng thái điều khiển đọc minh họa:

| Tín hiệu | Mức trong lúc đọc |
|---|---|
| `CS#` | 0 — chọn chip |
| `OE#` | 0 — cho phép output |
| `WE#` | 1 — không ghi |
| Address | Địa chỉ cần đọc, ổn định |
| Data bus | SRAM lái dữ liệu ra |

Các chip có thể định nghĩa timing và ưu tiên tín hiệu khác nhau. Bảng trên là ví dụ điển hình để học nguyên lý, không thay thế datasheet.

### Timing đọc khái niệm

```text
Thời gian  ---------------------------------------------------->

Address   ----< địa chỉ hợp lệ và giữ ổn định >-----------------
CS#       --------\______________________/----------------------
OE#       ------------\____________/----------------------------
WE#       -------------------------------------------------------  (không hoạt động)
Data      ZZZZZZZZZZZZ<------ dữ liệu hợp lệ ------>ZZZZZZZZZZZZ
                         ^ lấy mẫu trong cửa sổ hợp lệ
```

`Z` biểu thị trạng thái high-impedance của bus khi chip không lái dữ liệu. Độ trễ từ khi địa chỉ hợp lệ đến khi dữ liệu hợp lệ thường được mô tả bằng access time; độ trễ do thay đổi `CS#` hoặc `OE#` có thể có thông số riêng.

## 9. Chu trình ghi trong SRAM bất đồng bộ

Trong thao tác ghi, CPU hoặc memory controller lái dữ liệu vào data bus và kích hoạt write enable.

1. Đặt địa chỉ đích lên address bus.
2. Đặt dữ liệu cần ghi lên data bus.
3. Chọn chip bằng `CS#`.
4. Kích hoạt `WE#` theo timing ghi của chip.
5. Giữ địa chỉ và dữ liệu ổn định trong khoảng setup/hold được yêu cầu.
6. Kết thúc write pulse và nhả tín hiệu điều khiển.
7. Sau write cycle, ô nhớ lưu giá trị mới; chỉ đọc lại sau khi đáp ứng recovery time và timing liên quan.

Trạng thái điều khiển ghi minh họa:

| Tín hiệu | Mức trong lúc ghi |
|---|---|
| `CS#` | 0 — chọn chip |
| `WE#` | 0 — kích hoạt ghi |
| `OE#` | Thường 1/không hoạt động để tránh chip lái bus khi bên ngoài đang ghi |
| Address | Địa chỉ đích, ổn định theo timing |
| Data bus | CPU/controller lái dữ liệu vào |

### Timing ghi khái niệm

```text
Thời gian  ---------------------------------------------------->

Address   ----< địa chỉ hợp lệ và giữ ổn định >-----------------
Data      ----< dữ liệu ghi hợp lệ và giữ ổn định >--------------
CS#       --------\______________________/----------------------
WE#       ------------\____________/----------------------------
OE#       -------------------------------------------------------  (không hoạt động)
                         ^ write event / vùng lấy mẫu theo chip
```

Vị trí chính xác mà chip chốt dữ liệu phụ thuộc datasheet: có chip chốt theo cạnh kết thúc write pulse, có chip quy định cửa sổ ghi theo mức tín hiệu và thời điểm nhả `WE#`/`CS#`. Luôn dùng timing diagram của linh kiện cụ thể.

## 10. Setup time, hold time và access time

Các thông số thời gian xác định khi nào dữ liệu và điều khiển phải ổn định để mạch hoạt động đúng.

- **Setup time:** khoảng thời gian dữ liệu/địa chỉ phải ổn định trước cạnh hoặc sự kiện chốt.
- **Hold time:** khoảng thời gian dữ liệu/địa chỉ phải tiếp tục ổn định sau cạnh hoặc sự kiện chốt.
- **Access time:** khoảng trễ từ sự kiện kích hoạt/địa chỉ hợp lệ đến khi dữ liệu đầu ra hợp lệ, theo cách định nghĩa trong datasheet.
- **Write pulse width:** độ rộng tối thiểu của xung ghi.
- **Cycle time:** khoảng thời gian tối thiểu giữa hai chu kỳ truy cập liên tiếp.
- **Output disable time:** thời gian từ lúc nhả điều khiển output đến khi chip ngừng lái bus.

```mermaid
sequenceDiagram
    participant C as Controller
    participant M as Memory
    C->>M: Đặt address và control
    Note over C,M: Chờ access time
    M-->>C: Data valid
    C->>C: Lấy mẫu dữ liệu
    C->>M: Nhả chip/output enable
```

Nếu dữ liệu thay đổi quá sớm hoặc được lấy mẫu quá sớm, mạch có thể đọc sai hoặc vi phạm timing. Với mạch đồng bộ, setup/hold violation có thể làm flip-flop đi vào trạng thái metastability hoặc chốt giá trị không xác định trong khoảng thời gian cần xét.

## 11. Bus contention và high-impedance

Data bus có thể được nối với nhiều chip nhớ. Chỉ chip được chọn mới được phép lái bus khi đọc. Các chip còn lại phải ở trạng thái high-impedance (`Z`) hoặc được cách ly bằng multiplexer/buffer.

**Bus contention** xảy ra khi hai driver cùng lái một đường ở mức khác nhau, ví dụ một chip lái logic 1 trong khi chip khác lái logic 0. Điều này có thể tạo dòng điện lớn, làm sai dữ liệu và gây hư hỏng phần cứng.

Các biện pháp tránh contention:

- Dùng chip select để chỉ bật một chip phù hợp.
- Điều khiển output enable đúng thời điểm.
- Đảm bảo chip cũ đã nhả bus trước khi chip mới lái bus.
- Dùng multiplexer hoặc bus transceiver có enable khi kiến trúc cần cách ly.
- Kiểm tra thời gian turn-around khi đổi chiều đọc sang ghi hoặc ghi sang đọc.

Không phải mọi bus hiện đại dùng tri-state nội bộ; nhiều thiết kế dùng mux hoặc interconnect point-to-point để tránh nhiều driver trên cùng đường vật lý.

## 12. SRAM: lưu bit bằng latch và transistor

**Static RAM (SRAM)** lưu mỗi bit bằng một mạch hồi tiếp giữ trạng thái, thường dùng cell 6 transistor (6T) trong SRAM CMOS phổ biến.

Một cell 6T điển hình gồm:

- Hai inverter mắc hồi tiếp chéo tạo thành latch lưu một trong hai trạng thái ổn định.
- Hai access transistor nối node lưu trữ với cặp bitline khi wordline được kích hoạt.

Khi không mất nguồn, cell SRAM giữ dữ liệu mà không cần refresh định kỳ. Khi đọc, bitline được precharge và cell làm lệch điện áp giữa hai bitline; sense amplifier phát hiện chênh lệch. Khi ghi, write driver ép bitline theo giá trị mới và wordline mở để cập nhật latch.

Ưu điểm:

- Độ trễ thấp, phù hợp cache và register file.
- Không cần refresh định kỳ như DRAM.
- Giao diện cell/array có thể hỗ trợ truy cập nhanh.

Nhược điểm:

- Mỗi bit cần nhiều transistor, diện tích lớn hơn DRAM.
- Mật độ lưu trữ thấp hơn và chi phí trên mỗi bit cao hơn.
- Rò rỉ và năng lượng vẫn tồn tại; “static” không có nghĩa không tiêu thụ điện.

SRAM thường được dùng trong cache CPU, buffer và một số register file. Không nên hiểu mọi register file đều là SRAM 6T; một số được xây từ flip-flop hoặc cấu trúc chuyên biệt để hỗ trợ nhiều cổng đọc/ghi.

## 13. DRAM: lưu bit bằng điện tích tụ điện

**Dynamic RAM (DRAM)** phổ biến dùng cell 1T1C: một access transistor và một tụ điện nhỏ biểu diễn bit bằng mức điện tích.

- Tụ có điện tích tương ứng một trạng thái logic và mức điện tích thấp tương ứng trạng thái còn lại theo cách mã hóa của thiết kế.
- Điện tích rò theo thời gian nên cần **refresh** định kỳ.
- Khi đọc, charge sharing làm thay đổi điện áp bitline rất nhỏ; sense amplifier khuếch đại và quyết định giá trị.
- Quá trình đọc DRAM truyền thống mang tính phá hủy: điện tích cell bị thay đổi trong quá trình cảm nhận, nên giá trị cần được khôi phục (*restore*) sau khi đọc.

Ưu điểm:

- Cell nhỏ, mật độ bit cao.
- Giá thành trên mỗi bit thấp hơn SRAM.
- Phù hợp làm bộ nhớ chính dung lượng lớn.

Nhược điểm:

- Cần refresh và quản lý hàng (row), bank, timing phức tạp.
- Độ trễ truy cập thường cao hơn SRAM.
- Có các ràng buộc như activate, precharge, refresh và giới hạn thời gian giữa lệnh.

### So sánh SRAM và DRAM

| Thuộc tính | SRAM | DRAM |
|---|---|---|
| Phần tử lưu bit điển hình | Latch hồi tiếp, thường 6T | Tụ điện + transistor, thường 1T1C |
| Refresh | Không cần refresh định kỳ khi còn nguồn | Cần refresh định kỳ |
| Đọc | Thông thường không phá hủy dữ liệu logic | Đọc làm thay đổi điện tích, cần restore |
| Mật độ | Thấp hơn | Cao hơn |
| Độ trễ | Thường thấp hơn | Thường cao hơn |
| Ứng dụng | Cache, buffer, một số register file | Bộ nhớ chính hệ thống |

Các giá trị thực tế phụ thuộc thế hệ công nghệ và thiết kế; bảng so sánh mô tả đặc điểm điển hình.

## 14. Từ bộ nhớ bất đồng bộ đến bộ nhớ đồng bộ

### Asynchronous memory

Ở bộ nhớ bất đồng bộ, thao tác được điều khiển chủ yếu bằng thay đổi địa chỉ và các tín hiệu điều khiển. Chip phản hồi sau một khoảng access time; không nhất thiết có clock chung chốt mọi lệnh truy cập.

Ví dụ SRAM bất đồng bộ thường có `CS#`, `OE#`, `WE#`, address và data. Bộ điều khiển phải giữ tín hiệu đủ lâu theo timing của chip.

### Synchronous memory

Ở bộ nhớ đồng bộ, thao tác gắn với clock. Lệnh hoặc địa chỉ được chốt tại cạnh clock theo giao thức; dữ liệu xuất hiện sau một số chu kỳ hoặc theo latency đã quy định.

SDRAM/DDR SDRAM là ví dụ bộ nhớ đồng bộ. Giao diện DDR hiện đại không đơn giản chỉ có `CS#`, `OE#`, `WE#` giống SRAM bất đồng bộ; nó có command/address bus, clock, data strobe, bank/row/column command và nhiều timing constraint.

### So sánh

| Đặc điểm | Bất đồng bộ | Đồng bộ |
|---|---|---|
| Điều khiển | Address/control thay đổi, chờ tín hiệu/delay theo chip | Lệnh và dữ liệu gắn với clock |
| Timing | Dựa trên access time và pulse width | Dựa trên chu kỳ clock, latency và timing giữa lệnh |
| Giao diện | Có thể đơn giản với SRAM nhỏ | Thường có controller và giao thức phức tạp hơn |
| Ví dụ | Asynchronous SRAM | SDRAM, DDR SDRAM |

## 15. Bộ điều khiển bộ nhớ và vai trò của CPU

CPU thường không trực tiếp điều khiển từng transistor trong chip DRAM. **Memory controller** nhận yêu cầu từ core/cache hoặc interconnect, chuyển địa chỉ thành thao tác phù hợp với giao diện bộ nhớ và quản lý timing.

Với DRAM, controller có thể:

- Chuyển địa chỉ thành channel, rank, bank, row và column theo mapping của hệ thống.
- Lập lịch lệnh activate/read/write/precharge.
- Tuân thủ timing giữa các lệnh và refresh.
- Sắp xếp request để tận dụng row buffer và tăng throughput.
- Phối hợp ECC hoặc các cơ chế bảo vệ dữ liệu nếu nền tảng hỗ trợ.

Do đó, một lệnh load của CPU có thể đi qua cache và memory controller trước khi tới DRAM. Bài này tập trung vào nguyên lý logic của cell và tín hiệu đọc/ghi; bộ điều khiển DRAM hiện đại có nhiều chi tiết hơn giao diện SRAM cơ bản.

## 16. Byte enable và ghi một phần từ

CPU có thể cần ghi một byte hoặc một phần của từ rộng 32/64 bit. Bộ nhớ hoặc interconnect có thể hỗ trợ **byte enable** để chọn byte lane được cập nhật.

Ví dụ từ 32 bit gồm bốn byte:

```text
Data word:  [ byte 3 ][ byte 2 ][ byte 1 ][ byte 0 ]
Byte enable:    BE3       BE2       BE1       BE0
```

Nếu `BE1` được bật, chỉ byte 1 được ghi; các byte khác giữ nguyên. Tên và cực tính của byte enable phụ thuộc bus. Nếu memory chip không hỗ trợ ghi từng byte, controller có thể phải thực hiện read-modify-write: đọc cả từ, thay byte cần sửa, rồi ghi lại toàn bộ từ. Thao tác này cần đồng bộ để tránh mất cập nhật khi nhiều tác nhân cùng truy cập.

## 17. Ghép nhiều chip để mở rộng dung lượng

Có hai cách mở rộng cơ bản:

### Tăng số từ (depth expansion)

Ghép nhiều chip có cùng độ rộng dữ liệu nhưng mỗi chip phụ trách một vùng địa chỉ. Các bit địa chỉ cao được đưa vào decoder ngoài để kích hoạt đúng chip bằng chip select.

Ví dụ ghép hai chip `256 × 8` thành `512 × 8`:

- Mỗi chip có 256 từ, cần 8 bit địa chỉ nội bộ.
- Bit địa chỉ thứ 9 chọn chip 0 hoặc chip 1.
- Hai chip dùng chung 8 bit địa chỉ thấp và bus dữ liệu 8 bit.
- Decoder dùng bit địa chỉ cao tạo `CS#` phù hợp.

### Tăng độ rộng từ (width expansion)

Ghép nhiều chip song song để tăng số bit dữ liệu cho cùng địa chỉ.

Ví dụ ghép hai chip `256 × 8` thành `256 × 16`:

- Cả hai chip nhận cùng địa chỉ.
- Một chip cung cấp byte thấp D[7:0].
- Chip còn lại cung cấp byte cao D[15:8].
- Tín hiệu chọn và đọc/ghi được phối hợp để hai chip hoạt động cùng lúc.

### Kết hợp cả hai

Có thể ghép nhiều chip theo hàng và cột để tăng cả depth lẫn width. Cần bảo đảm các chip được chọn đúng, bus không tranh chấp và timing giữa các chip tương thích.

## 18. Memory map và giải mã địa chỉ

CPU phát địa chỉ trong không gian địa chỉ. Hệ thống dùng decoder để xác định vùng địa chỉ thuộc RAM, ROM, thiết bị hoặc vùng dành riêng.

Ví dụ một không gian địa chỉ 16-bit có thể chia:

| Vùng địa chỉ minh họa | Thiết bị |
|---|---|
| `0x0000–0x7FFF` | RAM |
| `0x8000–0xBFFF` | ROM/Flash |
| `0xC000–0xC0FF` | Thanh ghi thiết bị I/O memory-mapped |
| `0xC100–0xFFFF` | Vùng dự phòng hoặc thiết bị khác |

Decoder kiểm tra các bit địa chỉ cao để tạo chip select cho từng vùng. Bên trong chip, các bit còn lại chọn vị trí cụ thể. Nếu hai thiết bị cùng được kích hoạt cho một địa chỉ và cùng lái bus, có thể xảy ra bus contention hoặc dữ liệu sai.

Memory-mapped I/O dùng cùng không gian địa chỉ load/store để truy cập thanh ghi thiết bị. Tuy nhiên, truy cập I/O có thể có side effect và yêu cầu memory ordering hoặc thuộc tính cache khác với RAM thông thường.

## 19. Ví dụ thiết kế: mảng nhớ 32 × 8

Thiết kế một mảng nhớ có 32 từ, mỗi từ 8 bit.

### Bước 1: tính địa chỉ

\[
Address\ bits = \log_2 32 = 5
\]

Có 5 đường địa chỉ `A4..A0` và 8 đường dữ liệu `D7..D0`.

### Bước 2: chọn hàng

Decoder 5-to-32 nhận `A4..A0` và kích hoạt một trong 32 wordline. Mỗi wordline nối đến 8 bit cell trong hàng.

### Bước 3: đọc

Khi `CS#` và `OE#` hoạt động, `WE#` không hoạt động, hàng được chọn nối các cell đến bitline. Sense amplifier tạo ra 8 bit dữ liệu và output driver đưa chúng ra bus.

### Bước 4: ghi

Khi `CS#` và `WE#` hoạt động, controller lái 8 bit dữ liệu vào. Write driver đưa các mức bit lên bitline; wordline được chọn cho phép cập nhật 8 cell trong từ.

### Bước 5: kiểm tra

- Dung lượng: \(32\times8=256\) bit = 32 byte.
- Mã địa chỉ hợp lệ: `00000` đến `11111`.
- Số đầu ra decoder: 32.
- Số bit dữ liệu mỗi lần truy cập từ: 8.
- Chỉ một wordline được chọn trong một truy cập đơn giản.

## 20. Các lỗi thường gặp khi thiết kế và đọc sơ đồ

**Nhầm số bit địa chỉ với độ rộng dữ liệu.** 5 bit địa chỉ chọn 32 từ; bus dữ liệu 8 bit cho biết mỗi từ có 8 bit.

**Nhầm `OE#` với `WE#`.** Output enable cho phép chip lái dữ liệu ra; write enable cho phép cập nhật nội dung. Kích hoạt sai có thể gây ghi ngoài ý muốn hoặc bus contention.

**Không xác định cực tính tín hiệu.** `WE` active-high và `WE#` active-low có mức kích hoạt ngược nhau.

**Cho nhiều chip cùng lái data bus.** Chip không được chọn phải nhả bus hoặc được cách ly bằng mạch mux/buffer.

**Lấy mẫu dữ liệu quá sớm.** Địa chỉ đã đổi không có nghĩa dữ liệu đầu ra đã hợp lệ; phải chờ access time và setup yêu cầu.

**Thay địa chỉ/dữ liệu quá sớm trong lúc ghi.** Vi phạm setup/hold hoặc write pulse width có thể khiến dữ liệu sai.

**Cho rằng DRAM không cần khôi phục sau đọc.** Đọc DRAM truyền thống làm thay đổi điện tích cell; sense amplifier và mạch điều khiển cần restore.

**Cho rằng SRAM hoàn toàn không cần năng lượng.** SRAM không cần refresh định kỳ nhưng vẫn cần nguồn để giữ trạng thái và có tiêu thụ điện.

**Dùng tín hiệu SRAM bất đồng bộ để mô tả DDR.** DDR có command protocol, clock/strobe và timing riêng; không thể rút gọn thành `CS#`, `OE#`, `WE#` đơn giản.

## 21. Quy trình phân tích một giao tiếp bộ nhớ

1. **Đọc tổ chức:** xác định depth, width, tổng capacity và địa chỉ hợp lệ.
2. **Nhận diện cell/array:** latch, flip-flop, SRAM hay DRAM; số bank/row/column nếu được mô tả.
3. **Tách tín hiệu:** đánh dấu address, data và control; xác định hướng của data bus khi đọc/ghi.
4. **Kiểm tra cực tính:** active-high hay active-low; chip được chọn khi nào?
5. **Mô phỏng đọc:** xác định địa chỉ ổn định, tín hiệu enable, access time và thời điểm lấy mẫu.
6. **Mô phỏng ghi:** xác định dữ liệu đầu vào, write pulse, setup/hold và thời điểm kết thúc ghi.
7. **Kiểm tra bus:** bảo đảm chỉ có một driver hoạt động và có thời gian turn-around phù hợp.
8. **Kiểm tra timing:** đối chiếu datasheet, clock và timing budget của controller.
9. **Kiểm tra ghép chip:** xác định decoder, chip select, byte enable và vùng memory map.
10. **Kiểm chứng:** đọc/ghi pattern thử, kiểm tra dữ liệu và quan sát tín hiệu bằng logic analyzer hoặc simulator phù hợp.

## Câu hỏi tự kiểm tra

1. Latch khác flip-flop ở cách nhạy với tín hiệu điều khiển như thế nào?
2. Một bộ nhớ `64 × 16` có bao nhiêu bit dung lượng và cần bao nhiêu bit địa chỉ?
3. Address decoder có vai trò gì trong mảng bộ nhớ?
4. Wordline và bitline khác nhau ra sao?
5. Phân biệt address bus, data bus và control signals.
6. Với SRAM bất đồng bộ active-low, `CS#=0`, `OE#=0`, `WE#=1` biểu thị thao tác nào?
7. Vì sao chip không được chọn phải nhả data bus khi chip khác đang đọc?
8. SRAM và DRAM khác nhau ở phần tử lưu bit và refresh như thế nào?
9. Vì sao đọc DRAM truyền thống cần restore dữ liệu?
10. Setup time, hold time và access time mô tả những khoảng thời gian nào?
11. Ghép hai chip `256 × 8` để tạo `512 × 8` cần thêm bao nhiêu bit chọn chip?
12. Vì sao không thể áp dụng trực tiếp bảng chân `CS#/OE#/WE#` của asynchronous SRAM cho DDR SDRAM?

### Gợi ý trả lời

- Latch nhạy theo mức enable; flip-flop thường lấy mẫu ở cạnh clock.
- `64 × 16` có 1.024 bit = 128 byte; 64 từ cần 6 bit địa chỉ.
- Decoder biến mã địa chỉ thành tín hiệu chọn đúng hàng hoặc nhóm vị trí.
- Wordline chọn hàng; bitline mang dữ liệu theo cột.
- Address chọn vị trí, data mang giá trị, control xác định thao tác và thời điểm.
- Đây là chu kỳ đọc: chip được chọn, output được bật và write bị vô hiệu.
- Nếu hai driver lái mức khác nhau, bus contention có thể làm sai dữ liệu và gây dòng điện lớn.
- SRAM dùng latch hồi tiếp, không refresh định kỳ; DRAM dùng tụ điện và cần refresh.
- Điện tích cell thay đổi khi đọc, nên giá trị phải được khôi phục sau khi sense.
- Setup/hold là yêu cầu ổn định quanh sự kiện chốt; access time là độ trễ đến khi output hợp lệ.
- Cần 1 bit địa chỉ cao để chọn một trong hai chip.
- DDR dùng giao thức đồng bộ với command/address, clock, strobe và timing riêng.

## Ghi nhớ

Thanh ghi lưu một nhóm bit bằng latch hoặc flip-flop; mảng bộ nhớ tổ chức nhiều từ theo hàng/cột và dùng decoder để chọn vị trí. Address bus xác định nơi truy cập, data bus mang giá trị, còn control signals quyết định chip có được chọn và thao tác đọc/ghi nào được thực hiện. Trong SRAM bất đồng bộ điển hình, `CS#`, `OE#` và `WE#` thường active-low; đọc yêu cầu output enable và write disable, còn ghi yêu cầu write enable cùng địa chỉ/dữ liệu ổn định đúng timing. Wordline mở hàng cell, bitline truyền tín hiệu và sense amplifier quyết định dữ liệu đọc. SRAM dùng latch hồi tiếp và không cần refresh định kỳ; DRAM dùng tụ điện, cần refresh và restore sau đọc. Luôn kiểm tra cực tính, setup/hold, access time và trạng thái high-impedance để tránh đọc sai hoặc bus contention. Với DDR và bộ nhớ đồng bộ, phải tuân thủ command protocol và timing riêng của controller/chip.
