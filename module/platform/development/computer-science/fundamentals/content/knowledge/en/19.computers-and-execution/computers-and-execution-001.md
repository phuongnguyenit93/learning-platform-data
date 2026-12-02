# Mô hình chương trình lưu trong bộ nhớ

Khi bạn mở một ứng dụng học tập, nhấn nút “Kiểm tra đáp án” và nhận kết quả, máy tính phải thực hiện những thao tác cụ thể: lấy dữ liệu từ bộ nhớ, tính toán, so sánh, chọn đường xử lý và xuất kết quả. Nhưng **máy biết phải thực hiện những thao tác ấy theo thứ tự nào bằng cách nào?**

Một câu trả lời nền tảng là **mô hình chương trình lưu trong bộ nhớ** (*stored-program computer*): những **chỉ dẫn thực thi** của chương trình được biểu diễn thành dữ liệu số và được lưu trong một hệ thống bộ nhớ mà bộ xử lý có thể đọc. Bộ xử lý lần lượt **nạp, giải mã và thực thi** chỉ dẫn; một số chỉ dẫn có thể thay đổi địa chỉ chỉ dẫn kế tiếp. Chương trình vì thế không nhất thiết phải được “đấu dây lại” mỗi khi muốn giải một bài toán mới.

Ý tưởng đơn giản ấy kết nối nhiều kiến thức trong khoa học máy tính:

- **Biểu diễn thông tin:** cả lệnh lẫn dữ liệu đều được mã hóa bằng bit, nhưng được diễn giải khác nhau tùy ngữ cảnh.
- **Thuật toán và logic:** tuần tự, rẽ nhánh, vòng lặp trở thành các lệnh máy và chuyển trạng thái cụ thể.
- **Ngôn ngữ lập trình:** mã nguồn được dịch hoặc thông dịch thành những hành động mà máy thực thi.
- **Hệ điều hành:** chương trình được nạp, cấp vùng địa chỉ, bảo vệ và lập lịch.
- **Hệ thống thực tế:** bộ nhớ đệm, I/O, mạng, tiến trình, bảo mật và đồng thời quyết định cách một máy chạy chương trình ngoài mô hình đơn giản.

Bài học thuộc chương **Máy tính và thực thi** của **COMPUTER_SCIENCE_FUNDAMENTALS**, trong phạm vi xây dựng nền tảng khoa học máy tính từ thuật toán, cấu trúc dữ liệu tới hệ điều hành, mạng và cơ sở dữ liệu. Ta bắt đầu bằng một **máy giả lập rất nhỏ** rồi mở rộng sang máy tính hiện đại; mọi quy ước của máy giả lập sẽ được ghi rõ để tránh lẫn chúng với lệnh thật của x86, ARM hoặc RISC-V.

Sau bài này, bạn có thể giải thích:

1. “Lưu chương trình” khác gì với “lưu dữ liệu” và “cấu hình phần cứng để chạy một tác vụ”.
2. CPU, thanh ghi, bộ nhớ và I/O phối hợp như thế nào.
3. Một lệnh mã máy được biểu diễn, nạp, giải mã và làm thay đổi trạng thái ra sao.
4. Vì sao **program counter**, lệnh nhảy và điều kiện tạo được vòng lặp.
5. Các tầng giữa mã nguồn, mã máy, tiến trình và bộ nhớ ảo.
6. Giới hạn của mô hình cơ bản khi gặp cache, pipeline, song song, bảo vệ bộ nhớ và hệ thống phân tán.

## 1. “Chương trình lưu trong bộ nhớ” nghĩa là gì?

Một **chương trình** là sự mô tả hữu hạn các thao tác và quy tắc điều khiển mà một hệ thống có thể thực thi theo một ngôn ngữ hoặc bộ lệnh nào đó. Trong máy tính điện tử kiểu stored-program, những chỉ dẫn này được **mã hóa thành bit** và **đặt trong bộ nhớ có thể được CPU truy cập** khi cần thực hiện.

~~~text
           Trước khi thực thi

  Tệp chương trình / firmware / nguồn nạp
                    |
                    | nạp / ánh xạ / chuẩn bị
                    v
  +-----------------------------------------+
  | Bộ nhớ mà CPU có thể lấy lệnh            |
  |                                         |
  |   [lệnh 1] [lệnh 2] [lệnh 3] ...        |
  |   [dữ liệu] [dữ liệu] ...                |
  +-----------------------------------------+
                    ^
                    |
             CPU lấy chỉ dẫn
                    |
                    v
              Thực thi thao tác
~~~

Điểm quan trọng là **chỉ dẫn không phải những hành vi được ghim cố định bởi dây nối của một bộ điều khiển chỉ có một chức năng**. Ta có thể nạp một chương trình khác để làm công việc khác mà không cần thiết kế lại toàn bộ phần cứng.

### 1.1. Cùng phần cứng, nhiều nhiệm vụ

Một bộ xử lý tổng dụng có thể:

- Cộng điểm bài kiểm tra.
- Sắp xếp danh sách khóa học.
- Giải mã một tệp hình ảnh.
- Truy vấn cơ sở dữ liệu thông qua phần mềm.
- Gửi và nhận gói tin thông qua thiết bị mạng.

Các công việc khác nhau vì **chuỗi lệnh và dữ liệu** khác nhau, dù cùng CPU và nhiều thành phần phần cứng.

### 1.2. Lưu chung chương trình và dữ liệu không có nghĩa chúng luôn được phép sử dụng như nhau

Trong mô hình von Neumann kinh điển, chỉ dẫn và dữ liệu có thể được biểu diễn trong **một không gian bộ nhớ chính**. Nhưng trong máy hiện đại, từng vùng nhớ có thể có **quyền đọc, ghi và thực thi khác nhau**; bộ nhớ đệm lệnh và bộ nhớ đệm dữ liệu cũng có thể tách riêng.

Do đó:

\[
\text{đều mã hóa thành bit}
\not\Rightarrow
\text{mọi vùng dữ liệu đều được phép thực thi}.
\]

Một tệp ảnh có hàng triệu byte không trở thành một chương trình hợp lệ chỉ vì byte của nó nằm trong RAM. **Ngữ nghĩa** của một chuỗi bit phụ thuộc cách nó được giải mã và ngữ cảnh truy cập.

### 1.3. Chương trình trên đĩa chưa phải chương trình đang chạy

Một tệp thực thi trên SSD là **biểu diễn lưu trữ lâu dài**. Để chạy, hệ điều hành và bộ nạp chuẩn bị không gian địa chỉ, mã, dữ liệu và ngữ cảnh thực thi cần thiết. Một phần nội dung có thể được **ánh xạ/nạp theo nhu cầu**, không nhất thiết sao chép toàn bộ tệp vào RAM ngay lập tức.

Phân biệt:

- **Tệp chương trình**: dữ liệu được lưu trong hệ thống tệp.
- **Ảnh tiến trình**: các vùng mã và dữ liệu được ánh xạ để một tiến trình có thể thực thi.
- **Trạng thái CPU**: những thanh ghi và thông tin điều khiển tại thời điểm chạy.
- **Trạng thái nghiệp vụ**: ví dụ tiến độ học được lưu trong CSDL, có thể tồn tại qua nhiều lần chạy.

## 2. Bối cảnh tư tưởng: biến thao tác thành dữ liệu có thể đọc

Trong lịch sử điện toán, ý tưởng **điều khiển máy bằng một chuỗi chỉ dẫn được mã hóa và lưu trữ** là một bước quan trọng đối với máy tính đa dụng. Nhiều người và dự án có đóng góp vào quá trình hình thành và triển khai, nên không nên quy toàn bộ phát minh cho một cá nhân hoặc một mốc duy nhất.

Thuật ngữ **kiến trúc von Neumann** thường dùng để chỉ một mô hình tổ chức stored-program có **bộ nhớ chứa lệnh và dữ liệu**, CPU và cơ chế nhập/xuất. Tên gọi gắn với các mô tả kiến trúc đầu thế kỷ XX của máy tính điện tử và những tài liệu liên quan; trong giáo trình, nó là **mô hình khái niệm**, không phải mô tả byte-for-byte của mọi bộ xử lý ngày nay.

### 2.1. Điều gì được “lưu”?

Giả sử thuật toán cần:

~~~text
Nhận hai số a, b
Tính a + b
Ghi kết quả
~~~

Ở cấp phần cứng, một bộ lệnh có thể chứa các thao tác tương đương:

~~~text
LOAD A
ADD  B
STORE RESULT
HALT
~~~

Tên lệnh ở đây là **giả mã assembly minh họa**, không phải tập lệnh có sẵn trên mọi CPU. Một bộ lệnh thực có thể yêu cầu nhiều thanh ghi, địa chỉ, kiểu lệnh và thủ tục I/O khác.

Thay đổi chương trình tương ứng **thay đổi các chỉ dẫn được nạp và địa chỉ bắt đầu thực thi**. Không nhất thiết thay đổi mạch cộng trong ALU.

### 2.2. Vì sao đây là nền tảng của máy tính đa dụng?

Một máy có tập lệnh đủ biểu đạt phép tính, lưu trữ và điều khiển có thể triển khai nhiều thuật toán khác nhau. Các lệnh **rẽ nhánh có điều kiện** cho phép chương trình phụ thuộc dữ liệu; các lệnh nhảy cho phép **lặp**; đọc/ghi bộ nhớ cho phép giữ **trạng thái trung gian**.

Tuy nhiên, “lưu chương trình trong bộ nhớ” **không tự chứng minh** một hệ thống có năng lực tính toán phổ quát theo nghĩa lý thuyết. Khả năng biểu đạt còn phụ thuộc **bộ lệnh, điều khiển, mô hình bộ nhớ và giả thiết tài nguyên**. Máy thật luôn có giới hạn hữu hạn về bộ nhớ và thời gian.

## 3. Những thành phần của một máy tính stored-program

Một sơ đồ kinh điển:

~~~text
                     +---------------------+
                     |  Thiết bị nhập/xuất |
                     |  bàn phím, đĩa, mạng|
                     +----------+----------+
                                |
                                v
  +---------------------+  đường kết nối  +----------------------+
  |        CPU          |<--------------->|   Bộ nhớ chính       |
  |                     |                 |                      |
  | Control / decode    |                 |  Lệnh được mã hóa    |
  | ALU                 |                 |  Dữ liệu             |
  | Thanh ghi           |                 |  Stack/heap/...      |
  +---------------------+                 +----------------------+
~~~

Sơ đồ này giản lược các **cache, bộ điều khiển nhớ, interconnect, MMU, DMA và nhiều lõi xử lý**. Nó đủ để hiểu ý tưởng cơ bản, nhưng không được coi là bản thiết kế vật lý của một máy hiện đại.

### 3.1. CPU — bộ xử lý trung tâm

CPU thực hiện những thao tác như:

- Tính toán số học và logic.
- So sánh và đặt cờ điều kiện hoặc ghi kết quả so sánh.
- Nạp dữ liệu từ bộ nhớ vào thanh ghi.
- Ghi dữ liệu từ thanh ghi xuống bộ nhớ.
- Chọn địa chỉ chỉ dẫn tiếp theo.
- Phối hợp với cơ chế đặc quyền và ngắt của hệ thống.

Ở nhiều kiến trúc, các thao tác này được thực hiện bằng nhiều **đơn vị thực thi** và nhiều giai đoạn pipeline, không nhất thiết có một “ALU duy nhất” làm mọi việc.

### 3.2. Các thanh ghi

Thanh ghi là vùng trạng thái có thể truy cập rất nhanh trong bộ xử lý. Một số loại thường thấy:

| Khái niệm | Vai trò trừu tượng | Lưu ý |
| --- | --- | --- |
| **Program counter (PC)** / instruction pointer | Địa chỉ lệnh tiếp theo theo mô hình ISA | Tên và cách cập nhật phụ thuộc kiến trúc |
| **Instruction register (IR)** | Giữ lệnh đang được giải mã trong mô hình dạy học | CPU thực có thể dùng nhiều latch/buffer, không phải một IR duy nhất |
| **Thanh ghi đa dụng** | Giữ toán hạng, kết quả và địa chỉ | Số lượng và độ rộng phụ thuộc ISA |
| **Stack pointer (SP)** | Theo dõi vị trí stack theo quy ước | Stack có thể tăng/giảm theo hướng khác nhau |
| **Flags / status register** | Trạng thái so sánh, phép toán hoặc quyền điều khiển | Không phải mọi ISA tổ chức cờ như nhau |
| **Control / special registers** | Cấu hình bộ nhớ ảo, đặc quyền, ngắt... | Thường có ràng buộc quyền truy cập |

Không nên nhầm **PC** với tên biến `pc` trong một chương trình người dùng: PC là một phần trạng thái của quá trình thực thi lệnh máy; biến Python `pc` trong trình mô phỏng chỉ **mô hình hóa** nó.

### 3.3. ALU và đơn vị điều khiển

**Arithmetic Logic Unit (ALU)** thực hiện các phép số học/logic cơ bản theo thiết kế. **Đơn vị điều khiển** phối hợp hoạt động đọc lệnh, nhận dạng thao tác và tín hiệu điều khiển các đường dữ liệu.

Không phải tất cả CPU giải mã trực tiếp từng bit lệnh thành một chuỗi micro-operation cố định; có nhiều kỹ thuật triển khai như **microcode, hardwired control, decode thành micro-ops** và các dạng lai.

### 3.4. Bộ nhớ chính và I/O

Bộ nhớ chính giữ các byte/word của chương trình và dữ liệu khi chạy. Thiết bị I/O tạo đường giao tiếp với **tệp, màn hình, bàn phím, đĩa, mạng và thiết bị khác**.

I/O có thể thông qua lệnh chuyên biệt, **memory-mapped I/O**, hệ điều hành hoặc bộ điều khiển. Một chương trình Python gọi `print` không tự đi thẳng từ dòng mã tới màn hình trong một bước phần cứng duy nhất.

## 4. Bộ nhớ được đánh địa chỉ và lưu bit như thế nào?

Một mô hình bộ nhớ có thể xem là một ánh xạ:

\[
M:\mathrm{Address}\to\mathrm{StoredValue}.
\]

Địa chỉ xác định **vị trí logic** có thể đọc/ghi theo quy ước máy. Đối tượng được lưu có thể là byte hoặc word tùy mô hình.

### 4.1. Bộ nhớ đánh địa chỉ theo byte

Trong nhiều ISA phổ biến, một địa chỉ chỉ tới **một byte**. Các kiểu dữ liệu nhiều byte chiếm một hoặc nhiều địa chỉ liên tiếp.

~~~text
Địa chỉ byte   1000   1001   1002   1003   1004 ...
               +------+------+------+------+------
Nội dung       | 12   | 34   | 56   | 78   | ... |
               +------+------+------+------+------
~~~

Nếu bốn byte `12 34 56 78` được đọc như một số nguyên 32 bit, giá trị số phụ thuộc **endianness** và cách diễn giải kiểu.

- **Big-endian:** byte quan trọng nhất thường có địa chỉ thấp nhất.
- **Little-endian:** byte ít quan trọng nhất thường có địa chỉ thấp nhất.

Giá trị số học, biểu diễn bit, thứ tự byte và **địa chỉ của biến trong mã nguồn** là bốn điều cần phân biệt.

### 4.2. Địa chỉ theo word của máy giả lập

Để dễ lập vết, ta sẽ tạo máy giả lập với:

- Bộ nhớ có **4.096 vị trí**, đánh địa chỉ từ 0 đến 4095.
- Mỗi vị trí giữ **một word 16 bit**.
- Mỗi lệnh trong mô hình này **chiếm đúng một word**.

Do đó, `PC = 7` sẽ chỉ tới **word số 7**, không có nghĩa địa chỉ byte 7. Đây là **quy ước của máy đồ chơi**, không nên dùng để suy ra đặc tính của ARM/x86/RISC-V.

### 4.3. Một vị trí nhớ không tự có “nhãn lệnh” hoặc “nhãn dữ liệu”

Nếu một word chứa:

~~~text
0101 0000 0000 0011
~~~

thì bản thân dãy bit không nói người dùng phải coi đó là:

- Lệnh giả lập `LOADI 3` theo bộ mã ta sắp định nghĩa.
- Số nguyên không dấu 16 bit có giá trị \(0x5003\).
- Hai byte của một định dạng khác.

**Cách bộ xử lý sử dụng và giải mã dữ liệu mới quyết định ý nghĩa của nó.** Trong hệ thống thật, quyền trang nhớ, kiểu dữ liệu, alignment và bộ lệnh tạo thêm ràng buộc.

## 5. Tập lệnh (ISA): hợp đồng giữa phần mềm và phần cứng

**Instruction Set Architecture (ISA)** định nghĩa những gì lập trình viên mã máy hoặc phần mềm cấp thấp có thể dựa vào: bộ lệnh, thanh ghi nhìn thấy được, cách mã hóa, cách truy cập bộ nhớ, điều khiển luồng và các quy tắc thực thi khác.

Ví dụ ở cấp ý tưởng:

~~~text
LOAD   R1, [address]   ; đọc từ bộ nhớ vào thanh ghi
ADD    R1, R2          ; cộng
STORE  [address], R1   ; ghi vào bộ nhớ
JUMP   label           ; đổi vị trí thực thi
~~~

Các dòng trên chỉ là **assembly giả định**. ISA thực có thể là load/store hoặc cho phép toán tử làm việc trực tiếp với bộ nhớ, có nhiều độ rộng lệnh hoặc có định dạng điều kiện khác.

### 5.1. Opcode và operand

Một lệnh thường cần thông tin:

- **Opcode:** thực hiện thao tác nào?
- **Operand:** thao tác trên giá trị, thanh ghi hoặc địa chỉ nào?

Ví dụ lệnh trừu tượng:

~~~text
ADD R1, R2
    |   |
    |   +-- toán hạng/nguồn theo quy tắc ISA
    +------ toán hạng/đích theo quy tắc ISA
~~~

Lệnh thật được mã hóa thành bit. Bộ giải mã phải biết **định dạng lệnh** trước khi trích opcode và operand.

### 5.2. Assembly và machine code

**Assembly** là cách viết ký hiệu cho những lệnh gần với ISA. **Machine code** là biểu diễn được CPU giải mã theo ISA.

Một assembler chuyển các ký hiệu như `LOAD 200`, `JZ loop_end` và nhãn thành các mã bit/địa chỉ theo quy tắc của bộ lệnh đó.

Không có quy tắc rằng mỗi dòng **mã nguồn bậc cao** tương ứng một lệnh máy. Một phép nhân hoặc lời gọi hàm có thể tạo nhiều lệnh, hoặc bị tối ưu hóa không tạo lệnh riêng.

### 5.3. Instruction encoding có giới hạn

Nếu một lệnh có độ dài cố định \(16\) bit và dùng \(4\) bit opcode, còn \(12\) bit cho một trường operand, ta có:

\[
2^4=16\ \text{mã opcode có thể biểu diễn},
\]

\[
2^{12}=4096\ \text{giá trị operand có thể biểu diễn}.
\]

Không có nghĩa máy phải triển khai đủ 16 opcode; các mã không dùng có thể bị xem là **không hợp lệ**.

## 6. Định nghĩa một máy giả lập 16-bit để lập vết

Để tránh sự phức tạp của ISA thật, ta dùng **máy tích lũy (accumulator machine)** tự định nghĩa, gọi tắt là **M16**. Mọi quy tắc sau chỉ áp dụng cho ví dụ học tập.

### 6.1. Trạng thái M16

Mỗi bước thực thi có trạng thái:

\[
S=(PC,A,M,O,H),
\]

trong đó:

- \(PC\): địa chỉ word chứa lệnh kế tiếp, từ 0 đến 4095.
- \(A\): thanh ghi tích lũy không dấu **16 bit**, từ 0 đến 65535.
- \(M\): bộ nhớ 4096 word, mỗi word 16 bit.
- \(O\): danh sách các giá trị đã xuất ra để quan sát.
- \(H\): cờ đã dừng, ban đầu là False.

Để đơn giản, số học `ADD` và `SUB` được thực hiện **theo modulo \(2^{16}\)**:

\[
A\leftarrow (A\pm M[a])\bmod65536.
\]

Không có cờ carry, bộ nhớ ảo, ngắt hoặc nhiều luồng. Các chương trình minh họa dùng số nhỏ nên không gặp wraparound.

### 6.2. Định dạng của một lệnh

~~~text
 Word 16 bit:

  15          12 11                            0
  +-------------+-------------------------------+
  | opcode: 4 b | operand / address: 12 bit     |
  +-------------+-------------------------------+
~~~

Mỗi lệnh nằm trong một word. Với hầu hết lệnh, operand là **địa chỉ word**; với `LOADI`, nó là **giá trị tức thời không dấu**.

### 6.3. Bảng lệnh M16

| Opcode (hex) | Ký hiệu | Hiệu ứng trên trạng thái |
| --- | --- | --- |
| `0` | `HALT` | Đặt \(H=True\), dừng |
| `1` | `LOAD a` | \(A\leftarrow M[a]\) |
| `2` | `STORE a` | \(M[a]\leftarrow A\) |
| `3` | `ADD a` | \(A\leftarrow(A+M[a])\bmod65536\) |
| `4` | `SUB a` | \(A\leftarrow(A-M[a])\bmod65536\) |
| `5` | `LOADI k` | \(A\leftarrow k\), với \(0\le k<4096\) |
| `6` | `JUMP a` | \(PC\leftarrow a\) |
| `7` | `JZ a` | Nếu \(A=0\) thì \(PC\leftarrow a\) |
| `8` | `OUT` | Thêm giá trị \(A\) vào danh sách \(O\) |

Các opcode từ `9` đến `F` **không được định nghĩa**. Với `HALT` và `OUT`, trường operand bị bỏ qua trong mô hình này; ta quy ước viết 0 cho dễ đọc.

### 6.4. Quy tắc cập nhật PC

Ở đầu một bước, CPU dùng \(PC\) để lấy đúng một word lệnh. Theo quy ước M16:

1. Nếu lệnh là thao tác thường, **PC trở thành PC+1**.
2. Nếu lệnh `JUMP a`, PC trở thành `a`.
3. Nếu lệnh `JZ a` và `A=0`, PC trở thành `a`; nếu không, PC tăng 1.
4. Nếu `HALT`, quá trình dừng; PC sau đó không còn ảnh hưởng hành vi.

Ta giả định **mọi địa chỉ được truy cập đều hợp lệ** trong chương trình đã xây và không đi ra ngoài 0..4095. Một trình mô phỏng hoàn chỉnh cần xử lý địa chỉ không hợp lệ, opcode lạ và điều kiện dừng một cách tường minh.

### 6.5. Mã hóa một lệnh thành bit

`LOADI 3` có opcode `5` = `0101` và operand 3 = `000000000011`:

~~~text
  0101 0000 0000 0011
  |--| |------------|
   5          3

  Dưới dạng số hexadecimal: 0x5003
~~~

`STORE 100` có opcode `2` và địa chỉ 100 = `0x064`:

~~~text
  0010 0000 0110 0100
  => 0x2064
~~~

Cả hai là **word 16 bit**. Nếu lấy `0x5003` làm dữ liệu số và không thực thi nó, ý nghĩa chỉ là số nguyên `20483` trong cách diễn giải không dấu. **Một dãy bit chỉ trở thành lệnh khi được nạp và giải mã như lệnh của ISA đó.**

## 7. Ví dụ M16 thứ nhất: tính 2 + 3 và lưu vào bộ nhớ

Giả sử ta muốn tính \(2+3\) và ghi kết quả vào ô nhớ số 101. Chương trình:

~~~asm
; Assembly minh họa CHỈ dành cho máy giả lập M16
00  LOADI 2       ; A = 2
01  STORE 100     ; M[100] = 2
02  LOADI 3       ; A = 3
03  ADD 100       ; A = 3 + M[100] = 5
04  STORE 101     ; M[101] = 5
05  HALT          ; dừng
~~~

Đây là assembly được trình bày bằng dòng có địa chỉ; **M16 không phải CPU thương mại có assembler sẵn**. Dòng chú thích không nằm trong word lệnh thực thi.

### 7.1. Sơ đồ bộ nhớ trước khi chạy

~~~text
  Địa chỉ  Nội dung
  ------- --------------
      0    LOADI 2      (0x5002)
      1    STORE 100    (0x2064)
      2    LOADI 3      (0x5003)
      3    ADD 100      (0x3064)
      4    STORE 101    (0x2065)
      5    HALT         (0x0000)
      ...
    100    0             (dữ liệu khởi tạo)
    101    0             (dữ liệu khởi tạo)
~~~

Trạng thái đầu:

\[
PC=0,\quad A=0,\quad M[100]=0,\quad M[101]=0,\quad H=False.
\]

### 7.2. Lập vết từng lệnh

| Bước | PC trước | Lệnh | A sau | M[100] sau | M[101] sau | PC tiếp |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 1 | 0 | `LOADI 2` | 2 | 0 | 0 | 1 |
| 2 | 1 | `STORE 100` | 2 | 2 | 0 | 2 |
| 3 | 2 | `LOADI 3` | 3 | 2 | 0 | 3 |
| 4 | 3 | `ADD 100` | 5 | 2 | 0 | 4 |
| 5 | 4 | `STORE 101` | 5 | 2 | 5 | 5 |
| 6 | 5 | `HALT` | 5 | 2 | 5 | Dừng |

Sau bước 5:

\[
M[101]=5.
\]

Đó là **hậu điều kiện** của chương trình minh họa. Trình tự **tải giá trị, lưu trung gian, cộng, ghi kết quả** thể hiện rõ luồng dữ liệu trong máy tích lũy.

### 7.3. Vì sao phải lưu 2 vào `M[100]`?

M16 chỉ có **một thanh ghi tích lũy A** nhìn thấy được. Khi thực hiện `LOADI 3`, A không còn giữ 2. Vì vậy chương trình cần đặt 2 ở nơi khác — ô nhớ 100 — rồi `ADD 100` mới lấy nó ra cộng.

Một CPU thực có nhiều thanh ghi có thể giữ hai toán hạng trong hai thanh ghi và cộng mà không cần ghi trung gian ra bộ nhớ. **Cấu trúc ISA ảnh hưởng số lệnh và cách dịch thuật toán**, nhưng không thay đổi phép cộng toán học cần đạt.

### 7.4. M16 minh họa được điều gì?

- Lệnh và dữ liệu cùng có **dạng word trong bộ nhớ**.
- PC xác định **lệnh kế tiếp**.
- Một lệnh có thể đọc và ghi dữ liệu.
- CPU giữ trạng thái trung gian trong thanh ghi.
- Chương trình dừng khi gặp lệnh được định nghĩa là dừng.

Không nên lấy tốc độ hoặc số lệnh của M16 để suy ra tốc độ máy hiện đại; nó là **công cụ suy luận**, không phải benchmark.

## 8. Chu trình nạp – giải mã – thực thi

Một mô hình cổ điển của hoạt động CPU là:

~~~text
    +------------------+
    |  FETCH           |
    |  Lấy lệnh từ PC  |
    +--------+---------+
             |
             v
    +------------------+
    |  DECODE          |
    |  Xác định opcode |
    |  và toán hạng    |
    +--------+---------+
             |
             v
    +------------------+
    |  EXECUTE         |
    |  Thực hiện       |
    |  hiệu ứng lệnh   |
    +--------+---------+
             |
             v
    +------------------+
    |  UPDATE STATE    |
    |  Thanh ghi, PC,  |
    |  bộ nhớ, I/O     |
    +--------+---------+
             |
             +------> Lệnh tiếp / dừng / ngắt
~~~

Trong M16, các bước này có thể mô tả bằng giả mã:

~~~text
while not halted:
    instruction = memory[pc]
    opcode = instruction >> 12
    operand = instruction & 0x0FFF

    next_pc = pc + 1

    if opcode == HALT:
        halted = true
    elif opcode == LOAD:
        accumulator = memory[operand]
    elif opcode == STORE:
        memory[operand] = accumulator
    ...
    elif opcode == JUMP:
        next_pc = operand
    elif opcode == JZ and accumulator == 0:
        next_pc = operand
    else if opcode unknown:
        raise invalid_instruction

    if not halted:
        pc = next_pc
~~~

Đây là **pseudocode về ngữ nghĩa M16**, không phải cài đặt đầy đủ; những dấu `...` đại diện cho các opcode đã định nghĩa nhưng chưa chép lại. Một CPU thật không chạy vòng lặp `while` ở mức phần mềm như trên để thực thi từng lệnh máy của chính nó.

### 8.1. FETCH — lấy chỉ dẫn

CPU dùng địa chỉ từ **PC** để lấy word lệnh ở bộ nhớ/hệ thống cache của nó. Trong mô hình M16:

\[
IR\leftarrow M[PC].
\]

Một máy thật có thể lấy nhiều byte hoặc nhiều lệnh dự đoán trước; lệnh có độ dài biến đổi có thể cần nhiều bước xác định biên lệnh.

### 8.2. DECODE — phân biệt opcode và operand

Với word `0x3064`:

~~~text
hex  3       064
     |       |
     ADD     địa chỉ 100
~~~

Giải mã chỉ đúng theo **bảng lệnh của M16**. Cùng word đó ở một ISA khác có thể là lệnh khác hoặc dữ liệu không có nghĩa.

### 8.3. EXECUTE — biến đổi trạng thái

Với `ADD 100`:

\[
A'\leftarrow (A+M[100])\bmod65536.
\]

Lệnh này đọc A và `M[100]`, tạo giá trị A mới; nó **không tự ghi** `M[100]`. Vì vậy phân tích “lệnh nào đọc/ghi vị trí nào” là cách hữu ích để hiểu phụ thuộc dữ liệu.

### 8.4. UPDATE — chọn lệnh tiếp theo

Các lệnh tuần tự thường làm PC tiến tới lệnh tiếp, còn lệnh nhảy có thể chọn một địa chỉ khác. Trong M16, PC tăng 1 vì **mỗi lệnh đúng một word**. Với x86 hoặc nhiều ISA thật, instruction pointer thường tiến theo **độ dài byte đã giải mã**, không phải luôn cộng 1.

### 8.5. Vì sao mô hình này chưa phản ánh pipeline hiện đại?

Nhiều CPU có thể **đang nạp một lệnh, giải mã lệnh khác và thực thi những micro-operation của lệnh thứ ba** cùng lúc. Có thể có dự đoán nhánh, thực thi ngoài thứ tự và nhiều lõi. Tuy vậy, ISA thường quy định một **hành vi kiến trúc quan sát được** để phần mềm suy luận theo thứ tự phù hợp đối với một luồng thực thi.

Mô hình fetch–decode–execute vẫn là điểm khởi đầu tốt để hiểu **ý nghĩa lệnh**, nhưng không mô tả chính xác số chu kỳ hoặc mọi giai đoạn mạch.

## 9. Điều khiển luồng: vì sao máy chạy được `if` và `while`?

Chương trình không thể mô tả thuật toán tổng quát nếu bộ xử lý chỉ thực hiện một chuỗi lệnh cố định không phụ thuộc dữ liệu. **Lệnh nhảy** cho phép chọn địa chỉ kế tiếp theo kết quả tính toán.

### 9.1. Nhảy vô điều kiện

Trong M16:

~~~asm
JUMP 20
~~~

đặt `PC = 20`, khiến lệnh kế tiếp được lấy từ word số 20. Lệnh nhảy **không yêu cầu lệnh số 19 vừa chạy xong**; PC có thể chọn địa chỉ bất kỳ được phép theo định nghĩa của ISA.

### 9.2. Nhảy có điều kiện

~~~asm
JZ 12
~~~

nghĩa là: nếu thanh ghi A bằng 0, PC thành 12; nếu không, tiếp tục tới lệnh tuần tự kế tiếp.

Đây là một dạng hiện thực hóa lựa chọn:

~~~text
if A == 0:
    go_to(12)
else:
    execute_next_instruction()
~~~

### 9.3. Vòng lặp là điều khiển PC quay lại vị trí cũ

Một chuỗi có:

~~~text
kiểm tra điều kiện
    |
    +-- sai --> nhảy tới sau vòng lặp
    |
    +-- đúng --> thực hiện thân
                    |
                    v
                 quay lại kiểm tra
~~~

có thể biểu diễn một `while`. Mã nguồn bậc cao giúp che chi tiết địa chỉ/nhảy, nhưng CPU cuối cùng cần các hiệu ứng điều khiển tương ứng hoặc cơ chế thực thi có cùng ngữ nghĩa.

## 10. Ví dụ M16 thứ hai: đếm lùi 3, 2, 1

Quy tắc bài toán: xuất lần lượt 3, 2, 1 rồi dừng, không xuất 0. Ta đặt:

\[
M[200]=3,\qquad M[201]=1.
\]

Chương trình:

~~~asm
; M16 - OUT ghi A vào danh sách kết quả, không phải I/O vật lý
00  LOAD 200     ; A = 3
01  JZ 05        ; nếu A == 0 thì dừng
02  OUT          ; xuất giá trị hiện tại
03  SUB 201      ; A = A - 1
04  JUMP 01      ; quay lại kiểm tra
05  HALT

; Dữ liệu:
200  3
201  1
~~~

### 10.1. Lập vết theo vòng lặp

| Thời điểm | A tại `PC=1` | `JZ 05`? | Giá trị được `OUT` | A sau `SUB 201` |
| --- | ---: | --- | ---: | ---: |
| Lượt 1 | 3 | Không nhảy | 3 | 2 |
| Lượt 2 | 2 | Không nhảy | 2 | 1 |
| Lượt 3 | 1 | Không nhảy | 1 | 0 |
| Lượt 4 | 0 | Nhảy tới `HALT` | Không xuất | Không trừ |

Kết quả:

\[
O=[3,2,1].
\]

### 10.2. Bất biến và tính dừng

Tại đầu mỗi lần kiểm tra `JZ`, khi bắt đầu từ giá trị ban đầu 3:

- \(A\in\{3,2,1,0\}\).
- Danh sách `O` chứa những số nguyên đã đi qua theo thứ tự giảm từ 3 đến \(A+1\).

Nếu \(A>0\), một lượt thực thi `OUT`, sau đó `SUB` làm:

\[
A'\leftarrow A-1.
\]

Vì A là số nguyên không âm trong những trạng thái này và giảm sau mỗi lượt có thân, nó cuối cùng đạt 0; `JZ` chuyển tới `HALT`.

Chú ý: M16 dùng số học modulo \(2^{16}\), nên **phép trừ từ 0** sẽ tạo 65535. Chương trình tránh trường hợp đó nhờ kiểm tra `JZ` **trước** khi trừ. Nếu chuyển vị trí lệnh nhảy, lập luận tính dừng có thể không còn đúng.

### 10.3. Thứ tự lệnh và lỗi off-by-one

Nếu đặt `OUT` sau `SUB`, chương trình có thể xuất 2, 1, 0 thay vì 3, 2, 1. Nếu kiểm tra `JZ` sau `SUB`, chương trình có thể bỏ qua một giá trị cuối hoặc khiến số học wraparound trong cấu hình khác.

Lập vết **PC, A và O** giúp phát hiện lỗi biên trước khi tối ưu hoặc chuyển sang ngôn ngữ khác.

### 10.4. Dữ liệu điều khiển luồng

Lệnh ở địa chỉ 1 không thay đổi giữa các lượt, nhưng **giá trị A được thay đổi bởi lệnh ở địa chỉ 3**. Vì thế cùng một lệnh `JZ 05` lúc đầu **không nhảy**, còn ở lượt cuối **nhảy**.

Đây là điểm cốt lõi của máy tính đa dụng: **cùng một chuỗi chỉ dẫn có thể tạo những đường thực thi khác nhau theo dữ liệu và trạng thái**.

## 11. Mô hình chuyển trạng thái của CPU và chứng minh chương trình

Ta có thể viết một bước M16 như một quan hệ chuyển:

\[
S\xrightarrow{\text{step}}S'.
\]

Ở đây \(S=(PC,A,M,O,H)\). Khi \(H=True\), không còn bước thực thi bình thường theo định nghĩa của máy.

### 11.1. Quy tắc cho một lệnh

Nếu \(PC=p\), \(M[p]\) giải mã thành `LOAD a`, thì:

\[
(p,A,M,O,False)
\longrightarrow
(p+1,M[a],M,O,False).
\]

Nếu giải mã thành `STORE a`:

\[
(p,A,M,O,False)
\longrightarrow
(p+1,A,M[a\mapsto A],O,False).
\]

Ký hiệu \(M[a\mapsto A]\) nghĩa là bộ nhớ mới **giống M ở mọi địa chỉ khác a**, còn tại a có giá trị A.

### 11.2. Quy tắc cho nhánh

Với `JZ a`:

\[
PC'=
\begin{cases}
a,& A=0,\\
PC+1,& A\ne0.
\end{cases}
\]

Các thành phần khác giữ nguyên, theo mô hình M16.

### 11.3. Mối liên hệ với máy trạng thái và thuật toán

Một chương trình M16 cùng dữ liệu khởi đầu tạo một chuỗi:

\[
S_0,S_1,S_2,\ldots
\]

Để chứng minh chương trình trả kết quả đúng, ta có thể:

1. Xác định **tiền điều kiện** của dữ liệu/bộ nhớ.
2. Xác định **hậu điều kiện** muốn đạt.
3. Lập luận mỗi bước giữ **bất biến** thích hợp.
4. Chứng minh chương trình đi tới `HALT`, không lặp vô hạn, nếu yêu cầu **tính đúng toàn phần**.

Như vậy mô hình chương trình lưu trong bộ nhớ không chỉ giải thích cấu trúc máy; nó còn nối trực tiếp với **chứng minh tính đúng chương trình** và **mô hình tính toán**.

### 11.4. Bộ nhớ và trạng thái hữu hạn

M16 có số ô nhớ và độ rộng dữ liệu hữu hạn, nên **tập trạng thái khả dĩ là hữu hạn** (dù rất lớn). Nếu một chương trình chạy mãi mà không dừng và không gặp lỗi, sớm muộn sẽ **lặp lại một trạng thái** trong mô hình xác định này.

Điều đó không có nghĩa dễ dự đoán thời gian dừng của mọi chương trình thực. Lý thuyết tính toán thường xem các mô hình có **bộ nhớ có thể mở rộng không giới hạn theo giả thiết**, dẫn tới những kết quả như **bài toán dừng** không có thuật toán tổng quát giải được cho mọi chương trình. Không nên dùng tính hữu hạn vật lý của M16 để phủ nhận kết quả lý thuyết của những mô hình khác.

## 12. ISA khác microarchitecture và khác mã nguồn

Ba tầng thường bị nhầm:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mã nguồn / ngôn ngữ lập trình** | Lập trình viên mô tả phép tính thế nào? | `total += item` trong Python |
| **ISA** | Phần mềm mức máy nhìn thấy những lệnh và trạng thái nào? | Add, load, branch trên ARM/RISC-V/x86 |
| **Microarchitecture** | Một CPU cụ thể thực hiện ISA bằng mạch và pipeline thế nào? | Cache, decode, reorder buffer, execution units |

Cùng một ISA có thể được triển khai trên nhiều thế hệ CPU với **tốc độ, cache và mức song song khác nhau**. Một chương trình mã máy hợp lệ theo ISA có thể chạy trên nhiều CPU tương thích, trong giới hạn phiên bản tính năng và môi trường hệ thống.

### 12.1. Một câu lệnh bậc cao không nhất thiết là một lệnh máy

~~~python
total = sum(values)
~~~

Lệnh Python có thể dẫn đến:

- Bytecode của một máy ảo/ngữ nghĩa runtime.
- Lời gọi hàm thư viện.
- Một vòng lặp trong mã native của trình thông dịch/thư viện.
- Các thao tác kiểm tra kiểu, tăng số nguyên lớn, quản lý object...

Vì vậy không thể kết luận **một dòng Python = một chu kỳ CPU** hay **một lệnh máy**.

### 12.2. “Một chu kỳ” không phải “một lệnh”

CPU pipeline có thể hoàn thành nhiều lệnh mỗi chu kỳ trong những điều kiện phù hợp, hoặc một lệnh đặc biệt có độ trễ nhiều chu kỳ. Cache miss, nhánh dự đoán sai và giao tiếp bộ nhớ có thể kéo dài thời gian thực thi.

Mô hình fetch–decode–execute mô tả **ý nghĩa thứ tự lệnh ở cấp khái niệm**, không phải công thức thời gian chạy \(T=\text{số lệnh}\times\text{một chu kỳ}\).

### 12.3. Tập lệnh có thể thay đổi theo phiên bản

Trong một họ ISA, các mở rộng như vector instructions, atomic operations hoặc tính năng bảo mật có thể chỉ có ở một số CPU. Một tệp binary sử dụng lệnh mở rộng chưa được CPU đích hỗ trợ có thể thất bại khi chạy, dù cùng họ kiến trúc.

Thiết kế phần mềm cần phân biệt **tương thích ngữ nghĩa ISA**, **môi trường hệ điều hành/ABI** và **tính năng phần cứng cụ thể**.

## 13. Von Neumann và Harvard: điểm giống, khác và cách dùng thuật ngữ

Hai mô hình kinh điển:

### 13.1. Kiến trúc von Neumann kiểu giáo trình

~~~text
            CPU
             |
      một đường truy cập
             |
       Bộ nhớ chung
      [lệnh + dữ liệu]
~~~

CPU truy cập lệnh và dữ liệu từ cùng mô hình bộ nhớ chính. Nếu những truy cập phải dùng chung một đường băng thông hữu hạn, chúng có thể **cạnh tranh tài nguyên**.

### 13.2. Kiến trúc Harvard kiểu giáo trình

~~~text
                 CPU
              /       \
     truy cập lệnh    truy cập dữ liệu
           |                |
      Instruction         Data
        memory           memory
~~~

Mô hình Harvard tách **đường/vùng nhớ lệnh** và **đường/vùng nhớ dữ liệu**. Điều này có thể cho phép nạp lệnh và truy cập dữ liệu đồng thời, tùy thiết kế.

### 13.3. Harvard không có nghĩa “không lập trình lại được”

Máy có không gian lệnh riêng vẫn có thể **nạp firmware/chương trình mới** qua một cơ chế thích hợp. “Tách đường lệnh và dữ liệu” là đặc tính tổ chức bộ nhớ, không đồng nghĩa “lệnh cố định vĩnh viễn trong phần cứng”.

### 13.4. Modified Harvard ở máy hiện đại

Nhiều CPU thông dụng dùng **instruction cache** và **data cache** tách biệt ở một số cấp, nhưng vẫn có **không gian địa chỉ và bộ nhớ chính thống nhất** theo các quy tắc của ISA/hệ điều hành.

~~~text
                  CPU
                /     \
           I-cache   D-cache
                \     /
                Bộ nhớ/chia sẻ cấp dưới
~~~

Vì vậy, phân loại một máy hiện đại thành “von Neumann” hay “Harvard” theo đúng một nhãn là **quá đơn giản** nếu không nói rõ đang xét **bộ nhớ chính, cache, không gian địa chỉ hay cổng truy cập**.

### 13.5. Von Neumann bottleneck

Thuật ngữ **von Neumann bottleneck** thường chỉ giới hạn hiệu năng khi phải chuyển lệnh/dữ liệu qua những đường kết nối và băng thông bộ nhớ hữu hạn. Nếu CPU tính toán rất nhanh nhưng không nhận dữ liệu đủ nhanh, nó có thể bị chờ.

Những kỹ thuật như cache, prefetch, vectorization, nhiều kênh bộ nhớ và thay đổi layout dữ liệu cố giảm chi phí truy cập. Chúng **không loại bỏ mọi giới hạn băng thông hoặc độ trễ**; chúng thay đổi cách các giới hạn được biểu hiện.

## 14. Hệ thống phân cấp bộ nhớ: từ thanh ghi đến lưu trữ bền vững

Máy tính hiện đại không chỉ có một “bộ nhớ” với độ trễ đồng nhất. Một phân cấp thường gặp:

~~~text
Nhanh hơn, nhỏ hơn, gần bộ xử lý hơn
                 |
             Registers
                 |
             L1 cache
                 |
             L2 cache
                 |
           L3 / LLC cache
                 |
             Main memory
                 |
            SSD / HDD
                 |
       Lưu trữ từ xa / mạng
                 |
Chậm hơn theo nhiều trường hợp, dung lượng lớn hơn
~~~

Sơ đồ mang tính khái niệm: một số CPU không có đủ tất cả cấp cache, L3 có thể chia sẻ giữa nhiều lõi, SSD không được CPU truy cập giống một ô RAM và dịch vụ từ xa có ngữ nghĩa I/O riêng.

### 14.1. Vì sao cache hữu ích?

Hai kiểu **tính cục bộ** thường được khai thác:

- **Temporal locality:** dữ liệu/lệnh vừa được dùng có thể sớm được dùng lại.
- **Spatial locality:** những địa chỉ gần dữ liệu/lệnh vừa dùng có thể sớm được truy cập.

Ví dụ quét mảng liên tiếp:

~~~python
def total(values: list[int]) -> int:
    result = 0
    for value in values:
        result += value
    return result
~~~

Đối với dữ liệu đặt tương đối gần nhau trong bộ nhớ, việc truy cập theo thứ tự có thể khai thác **cache line** và cơ chế nạp trước. Tuy nhiên, list Python không chứa các `int` theo cùng biểu diễn như một mảng C kiểu `int[]`; chi phí runtime và layout object vẫn ảnh hưởng.

### 14.2. Cache instruction và cache data

Instruction cache (I-cache) có thể lưu những lệnh CPU hay đọc; data cache (D-cache) có thể lưu dữ liệu. Một vòng lặp ngắn thường dùng lại cùng các chỉ dẫn, cho phép I-cache phát huy hiệu quả.

Nhưng nếu một chương trình thay đổi mã máy trong bộ nhớ, nó phải tuân thủ quy tắc **đồng bộ giữa việc ghi mã và thực thi mã** của kiến trúc/runtime; không được giả định I-cache tự nhìn thấy ngay mọi thay đổi dữ liệu theo cách giống D-cache.

### 14.3. Cache miss và chi phí không đều

Trong mô hình RAM đơn giản, `M[a]` là một thao tác đọc. Trong máy thật, phép đọc có thể:

1. Tìm thấy dữ liệu trong L1.
2. Trượt L1 rồi tìm trong L2/L3.
3. Phải lấy từ RAM.
4. Gặp page fault cần hệ điều hành xử lý.

Độ trễ phụ thuộc tình trạng cache, truy cập đồng thời, NUMA, loại bộ nhớ và nhiều điều kiện khác. Vì thế **một phép tải ISA** không có độ trễ bất biến.

### 14.4. Tại sao dùng cấu trúc dữ liệu liên quan?

So sánh một mảng liên tiếp và danh sách liên kết:

~~~text
Mảng:
  [x0][x1][x2][x3][x4]
       các phần tử gần nhau

Danh sách liên kết:
  [x0,next] ----> [x1,next] ----> [x2,next]
       các nút có thể phân tán trong bộ nhớ
~~~

Cả hai có thể duyệt \(n\) phần tử trong \(O(n)\), nhưng locality khác nhau có thể tạo chênh lệch hiệu năng đáng kể. Đây là điểm nối giữa **cấu trúc dữ liệu** và **kiến trúc bộ nhớ**.

## 15. Pipeline, thực thi ngoài thứ tự và ngữ nghĩa quan sát được

Ở M16, ta mô tả mỗi bước như “nạp xong → giải mã xong → thực thi xong”. Một CPU hiện đại có thể thực hiện nhiều giai đoạn **chồng lấp**:

~~~text
Thời điểm      1       2       3       4       5
Lệnh A       Fetch   Decode Execute Retire
Lệnh B               Fetch  Decode Execute Retire
Lệnh C                       Fetch  Decode Execute Retire
~~~

Đây là hình minh họa, **không phải lịch chu kỳ cố định** của CPU thực.

### 15.1. Pipelining giúp gì?

Nếu từng giai đoạn dùng phần cứng khác nhau, nhiều chỉ dẫn có thể đang được xử lý **ở những giai đoạn khác nhau**. Điều đó cải thiện **throughput** trong điều kiện thuận lợi, nhưng không nhất thiết giảm **latency** của một chỉ dẫn đơn lẻ.

Lúc này, cần phân biệt:

- **Latency:** thời gian từ khi bắt đầu tới khi có kết quả cho một thao tác.
- **Throughput:** số thao tác hoàn thành trên một đơn vị thời gian.

Một CPU có thể có throughput cao dù mỗi phép tải từ RAM có latency lớn.

### 15.2. Phụ thuộc dữ liệu (data hazard)

~~~text
Lệnh 1: R1 <- R2 + R3
Lệnh 2: R4 <- R1 * 2
~~~

Lệnh 2 cần **kết quả từ lệnh 1**. Phần cứng phải bảo đảm lệnh 2 không dùng giá trị R1 cũ sai ngữ nghĩa. Một số CPU dùng forwarding/bypassing, sắp lịch hoặc chờ.

### 15.3. Nhánh và dự đoán nhánh

Khi gặp lệnh điều kiện, CPU có thể chưa biết ngay địa chỉ tiếp theo. **Branch prediction** dự đoán để giữ pipeline hoạt động. Nếu đoán sai, các công việc suy đoán có thể phải bị bỏ và thực thi tiếp theo đường đúng.

Điều này giải thích tại sao hiệu năng phụ thuộc cả **mẫu điều khiển luồng**, không chỉ số lượng phép cộng.

### 15.4. Out-of-order execution không đồng nghĩa chương trình bị đảo nghĩa

Một CPU có thể thực hiện một số micro-operation **ngoài thứ tự lệnh mã máy** khi có thể bảo toàn hành vi được ISA và memory model yêu cầu. Cần phân biệt:

- **Thứ tự thực thi nội bộ** mà phần cứng chọn.
- **Thứ tự/hiệu ứng kiến trúc** chương trình được phép quan sát.
- **Thứ tự quan sát giữa các luồng** dưới memory model.

Mô hình một luồng tuần tự là điểm bắt đầu để chứng minh thuật toán; chương trình nhiều luồng cần thêm quy tắc **atomic, ordering và synchronization**.

### 15.5. Speculative execution và bảo mật

Một số kỹ thuật thực thi suy đoán có thể tạo **hiệu ứng vi kiến trúc** lên cache và tài nguyên bên trong ngay cả khi lệnh không được ghi nhận như kết quả kiến trúc. Điều này là nền tảng của một số lớp **side-channel**. Nó không có nghĩa chương trình được phép nhận những kết quả sai rõ ràng trong thanh ghi theo hợp đồng ISA; vấn đề nằm ở **thông tin vô tình rò qua thời gian và trạng thái phần cứng**.

Trong bài nhập môn này, chỉ cần nhớ rằng **ngữ nghĩa ISA và đặc điểm vi kiến trúc là hai lớp khác nhau**.

## 16. Từ mã nguồn đến chỉ dẫn nằm trong bộ nhớ

Người lập trình thường không viết trực tiếp các word lệnh như `0x5003`. Một quy trình biên dịch điển hình:

~~~text
Mã nguồn bậc cao
      |
      v
Compiler / front-end
  parse, type-check, phân tích
      |
      v
Biểu diễn trung gian (IR)
  tối ưu, chuyển đổi
      |
      v
Sinh mã máy / assembly
      |
      v
Assembler / object file
      |
      v
Linker
  ghép code và tham chiếu thư viện
      |
      v
Executable / shared library
      |
      v
OS loader / runtime
  ánh xạ bộ nhớ, thiết lập trạng thái
      |
      v
CPU thực thi chỉ dẫn
~~~

Đây là đường đi **một trường hợp phổ biến**, không phải luật bắt buộc. JIT compiler, interpreter, firmware, ahead-of-time compilation và dynamic linking có thể chia các bước khác đi.

### 16.1. Compiler làm gì?

Compiler chuyển mã trong một ngôn ngữ nguồn sang biểu diễn khác theo **quy tắc ngữ nghĩa**. Nó có thể:

- Phân tích cú pháp và phạm vi tên.
- Kiểm tra kiểu.
- Tối ưu những phép tính không làm đổi kết quả quan sát được theo hợp đồng.
- Chọn lệnh ISA và cách dùng thanh ghi.
- Sinh mã để gọi thư viện/runtime.

Không thể suy luận **một dòng C = một lệnh máy**. Cùng một mã nguồn, hai compiler hoặc hai chế độ tối ưu có thể sinh mã máy khác nhau nhưng vẫn thỏa ngữ nghĩa chương trình hợp lệ.

### 16.2. Assembler và linker

Assembler đổi ký hiệu lệnh và nhãn thành **mã máy cùng thông tin liên kết**. Linker ghép các phần từ nhiều object file, giải quyết các tham chiếu và tạo hình thức có thể nạp theo định dạng hệ thống.

Ví dụ đơn giản:

~~~c
int add(int a, int b) {
    return a + b;
}
~~~

Ở ISA có thanh ghi thích hợp, compiler có thể tạo vài chỉ dẫn để lấy đối số, cộng và trả kết quả. **Calling convention/ABI** quyết định quy ước chuyển tham số, nhận kết quả và bảo toàn một số thanh ghi.

### 16.3. Relocation và địa chỉ chưa biết trước

Trong lúc biên dịch riêng lẻ một module, compiler thường chưa biết **địa chỉ cuối cùng** của mọi hàm hoặc dữ liệu. Linker/loader có thể xử lý **relocation** hoặc các cơ chế tham chiếu vị trí tương đối để chương trình chạy khi được ánh xạ ở địa chỉ phù hợp.

Điều đó giải thích tại sao địa chỉ trong mã nguồn hoặc object file không nhất thiết là địa chỉ ảo cuối cùng trong tiến trình.

### 16.4. Chương trình không phải chỉ có code

Một tệp thực thi có thể bao gồm hoặc tham chiếu:

- Mã thực thi.
- Dữ liệu chỉ đọc.
- Dữ liệu khởi tạo.
- Thông tin kích thước dữ liệu chưa khởi tạo.
- Bảng symbol/relocation.
- Metadata phục vụ loader, debugger hoặc runtime.

Cách các thành phần được tổ chức phụ thuộc **định dạng binary và hệ điều hành**.

### 16.5. Chương trình được “nạp” không nhất thiết nằm nguyên một khối liên tiếp

Hệ điều hành có thể ánh xạ những đoạn của executable vào các **vùng địa chỉ ảo khác nhau** với quyền truy cập tương ứng. Các trang có thể được nạp theo nhu cầu.

Ta không nên tưởng tượng bộ nạp lúc nào cũng đọc hết file rồi chép byte từ địa chỉ 0 tới một vị trí RAM cố định.

## 17. Hệ điều hành tạo môi trường để chương trình chạy

Khi người dùng khởi động một ứng dụng, hệ điều hành (OS) có thể:

1. Xác định định dạng chương trình và yêu cầu thực thi.
2. Tạo hoặc chuẩn bị **tiến trình / không gian địa chỉ**.
3. Ánh xạ mã, dữ liệu và các thư viện cần thiết.
4. Thiết lập stack, tham số khởi động, môi trường và ngữ cảnh runtime.
5. Thiết lập quyền bộ nhớ, cơ chế bảo vệ và tài nguyên.
6. Đặt ngữ cảnh để CPU bắt đầu tại **entry point** phù hợp.

Đây là mô hình cấp cao; thứ tự và cơ chế cụ thể khác nhau giữa Windows, Linux, macOS, hệ điều hành nhúng và runtime.

### 17.1. Process và thread

- **Process (tiến trình)** thường là một đơn vị tài nguyên và không gian địa chỉ theo mô hình OS.
- **Thread (luồng)** là một luồng điều khiển thực thi trong ngữ cảnh tiến trình; các luồng cùng tiến trình thường chia sẻ nhiều vùng bộ nhớ, nhưng có **trạng thái thanh ghi và stack điều khiển riêng**.

Hai tiến trình thông thường có không gian địa chỉ ảo riêng. Hai luồng cùng tiến trình có thể cùng truy cập các object dữ liệu chia sẻ. Điều này quan trọng khi giải thích **đồng thời và vùng nhớ**.

### 17.2. Program counter của từng luồng

Nếu một tiến trình có ba luồng đang chạy các phần mã khác nhau, không thể mô tả chính xác nó bằng **một PC duy nhất** cho toàn bộ tiến trình. Mỗi ngữ cảnh thực thi có vị trí lệnh tiếp theo và trạng thái thanh ghi riêng theo mô hình OS/ISA.

M16 có một PC vì nó cố ý mô hình hóa **một luồng tuần tự đơn giản**.

### 17.3. Context switch

OS có thể tạm dừng một luồng và chuyển CPU sang luồng khác. Để tiếp tục đúng, hệ thống cần bảo toàn hoặc tái tạo **trạng thái kiến trúc cần thiết**, ví dụ các thanh ghi và vị trí tiếp tục.

Một bước scheduler không đồng nghĩa “cài lại chương trình từ đầu”; nó thường là **chuyển ngữ cảnh để tiếp tục một luồng đã có trạng thái**.

### 17.4. Địa chỉ ảo và địa chỉ vật lý

Một địa chỉ mà tiến trình sử dụng thường là **địa chỉ ảo**. Bộ quản lý bộ nhớ (MMU) và OS phối hợp ánh xạ nó tới vùng nhớ vật lý hoặc cơ chế lưu trữ thích hợp:

~~~text
Process A: VA 0x1000 ---> physical page P
Process B: VA 0x1000 ---> physical page Q
~~~

Hai tiến trình có thể có **cùng giá trị địa chỉ ảo** nhưng **không truy cập cùng trang vật lý**. Ngược lại, OS cũng có thể thiết lập ánh xạ chia sẻ.

### 17.5. Page fault

Một truy cập địa chỉ có thể gây **page fault**, để OS:

- Nạp hoặc cấp phát trang theo nhu cầu.
- Xử lý copy-on-write.
- Phát hiện vùng địa chỉ không hợp lệ hoặc vi phạm quyền.

Không phải mọi page fault đều là lỗi lập trình: nhiều page fault được xử lý bình thường. Nhưng truy cập không hợp lệ có thể dẫn đến tín hiệu/lỗi như segmentation fault tùy hệ thống.

### 17.6. ASLR và địa chỉ không cố định

**Address Space Layout Randomization (ASLR)** có thể thay đổi vị trí ánh xạ các vùng mã và dữ liệu giữa những lần chạy, tăng khó khăn cho một số kiểu khai thác lỗi.

Do đó, **giá trị địa chỉ runtime** không phải ID nghiệp vụ bền vững và không nên được ghi vào tệp cấu hình như “địa chỉ hàm không bao giờ thay đổi”.

## 18. Bố cục bộ nhớ tiến trình: text, data, heap và stack

Một mô hình mô tả ảnh tiến trình:

~~~text
Không gian địa chỉ ảo (không theo tỷ lệ, không cố định thứ tự)

    +--------------------------------------+
    | Stack của một/một số luồng          |
    +--------------------------------------+
    | Memory mappings / shared libraries  |
    +--------------------------------------+
    | Heap / vùng cấp phát động            |
    +--------------------------------------+
    | Data / BSS / dữ liệu tĩnh            |
    +--------------------------------------+
    | Read-only data                       |
    +--------------------------------------+
    | Text / executable code               |
    +--------------------------------------+
~~~

Cách đặt các vùng, hướng tăng stack/heap và quyền truy cập phụ thuộc nền tảng. Một tiến trình đa luồng có thể có **nhiều stack**.

### 18.1. Text segment

Vùng **text** thường chứa mã máy và được ánh xạ với quyền thích hợp để CPU **lấy và thực thi lệnh**. Trong chính sách bảo vệ thường gặp, nó không cho chương trình người dùng sửa trực tiếp một cách tùy ý.

### 18.2. Read-only data

Các hằng chuỗi hoặc bảng dữ liệu có thể nằm trong vùng chỉ đọc. Không phải mọi hằng trong mã nguồn đều nhất thiết có ô nhớ riêng: compiler có thể đưa nó trực tiếp vào lệnh hoặc tối ưu bỏ.

### 18.3. Data/BSS

Trong các định dạng thực thi phổ biến, dữ liệu tĩnh khởi tạo và dữ liệu tĩnh chưa khởi tạo rõ trong mã nguồn có thể được biểu diễn ở những vùng/section khác nhau. `BSS` thường mô tả **dung lượng dữ liệu zero-initialized** không cần ghi nguyên một dải byte zero trong file thực thi.

Không nên coi các tên section này là **cấu trúc bắt buộc của mọi ngôn ngữ**.

### 18.4. Heap

Heap là khái niệm cho những vùng cấp phát động không phải lúc nào cũng có lifetime gắn với một lần gọi hàm. Trong nhiều runtime có garbage collection, object được cấp phát và thu hồi theo cơ chế runtime.

~~~python
def build_courses():
    courses = [{"id": "CS-101"}, {"id": "CS-102"}]
    return courses


catalog = build_courses()
assert len(catalog) == 2
~~~

Danh sách và các dict vẫn có thể được truy cập sau khi lời gọi hàm kết thúc. **Scope của tên `courses`** không đồng nghĩa **lifetime của object mà nó tham chiếu**.

### 18.5. Stack và lời gọi hàm

Một stack frame có thể giữ địa chỉ quay về, trạng thái tạm và những dữ liệu cần khôi phục. Ví dụ:

~~~text
main()
  -> handle_request()
       -> calculate_score()
            -> validate_answers()
~~~

Thứ tự quay về thường theo **last in, first out (LIFO)**. Tuy nhiên, trình biên dịch có thể dùng thanh ghi, inline hàm hoặc tối ưu hóa khiến **không tồn tại một khung stack vật lý** cho mỗi hàm nguồn.

### 18.6. Stack overflow và heap exhaustion

Đệ quy quá sâu có thể vượt giới hạn stack hoặc runtime. Cấp phát quá nhiều object có thể hết bộ nhớ/cấu hình giới hạn. Hai loại lỗi này khác nhau về cơ chế và biểu hiện, dù đều liên quan đến tài nguyên.

Trong Python, lỗi `RecursionError` có thể phát sinh khi vượt độ sâu đệ quy được runtime kiểm soát. Điều đó không chứng minh mọi lần đệ quy đều bị giám sát an toàn trong mọi môi trường và extension C.

## 19. Thiết bị ngoại vi, ngắt và system call

Trong M16, `OUT` chỉ thêm A vào danh sách kết quả \(O\). Máy thật phải tương tác với thiết bị, hệ điều hành hoặc phần mềm hệ thống để xuất nội dung ra màn hình, tệp hay mạng.

### 19.1. Memory-mapped I/O

Một số thiết kế ánh xạ **thanh ghi điều khiển thiết bị** vào một khoảng địa chỉ, để CPU dùng thao tác đọc/ghi có hình thức gần giống truy cập bộ nhớ. Nhưng những địa chỉ ấy có **tác dụng phụ đặc biệt**, không nhất thiết có hành vi giống một ô RAM bình thường.

Ví dụ ghi một giá trị vào thanh ghi thiết bị có thể yêu cầu truyền dữ liệu hoặc kích hoạt I/O. Không được tự suy ra mọi địa chỉ là RAM hoặc có thể cache theo cách giống dữ liệu thường.

### 19.2. Ngắt (interrupt) và ngoại lệ (exception/trap)

Khi một sự kiện cần xử lý, CPU/OS có thể chuyển điều khiển tới một **handler**:

- Một thiết bị báo hoàn tất I/O.
- Bộ định thời báo cần lập lịch.
- Một lệnh gây exception do truy cập không hợp lệ.
- Chương trình gọi một cơ chế chuyển sang chế độ hệ điều hành.

Các khái niệm **hardware interrupt**, **synchronous exception/trap** và **software signal** có điểm liên hệ nhưng không đồng nhất. Tên và thứ tự xử lý phụ thuộc ISA/OS.

### 19.3. System call

Ứng dụng thường không trực tiếp có quyền thao tác mọi thiết bị hoặc bảng trang. Nó yêu cầu dịch vụ OS qua **system call** với giao diện đã định nghĩa.

Ví dụ `open`, `read`, `write` của chương trình có thể được thư viện/runtime chuyển thành các lời gọi hệ điều hành phù hợp. Một dòng:

~~~python
print("Xin chào")
~~~

có thể liên quan tới buffer của runtime, mã hóa ký tự, thao tác ghi ra stream và nhiều tầng khác, chứ không chỉ một lệnh máy “PRINT”.

### 19.4. DMA và I/O không cần CPU sao chép từng byte

**Direct Memory Access (DMA)** cho phép những thiết bị/bộ điều khiển thích hợp trao đổi dữ liệu với bộ nhớ dưới sự điều phối của hệ thống mà CPU không cần thực thi một lệnh copy riêng cho **mọi byte**.

Điều đó không có nghĩa CPU không tham gia I/O: nó vẫn có thể cấu hình thao tác, chuẩn bị buffer, xử lý quyền, đồng bộ cache và nhận thông báo hoàn tất.

### 19.5. Từ một lệnh đến yêu cầu mạng

~~~text
Ứng dụng
   |
   v
Thư viện mạng / socket API
   |
   v
OS networking stack
   |
   v
Driver / NIC
   |
   v
Gói tin qua mạng
~~~

Một yêu cầu có thể gặp timeout, mất gói, trùng lặp hoặc không rõ kết quả ở phía từ xa. **Chuỗi chỉ dẫn trên một CPU** không tự bảo đảm một thao tác mạng sẽ kết thúc thành công.

## 20. Lệnh và dữ liệu đều là bit: hệ quả cho bảo mật

Khả năng mã hóa chỉ dẫn thành bit làm máy tính linh hoạt, nhưng cũng buộc hệ thống phân biệt **dữ liệu không đáng tin** với **mã được phép thực thi**.

### 20.1. Một nguyên tắc bảo vệ quan trọng

Hệ điều hành và phần cứng hiện đại thường hỗ trợ quyền bộ nhớ như:

- **R**: đọc.
- **W**: ghi.
- **X**: thực thi.

Một chính sách phổ biến là **W^X** — tránh để cùng một vùng có quyền **vừa ghi vừa thực thi đồng thời**. Tính năng như **NX/execute-disable** có thể đánh dấu trang dữ liệu không được phép thực thi.

Điều này không mâu thuẫn với stored-program: chỉ dẫn **vẫn được lưu như byte/word trong bộ nhớ**, nhưng **quyền truy cập** hạn chế ai có thể sửa hoặc thực thi chúng.

### 20.2. Dữ liệu không được tự biến thành lệnh đáng tin

Nếu ứng dụng lấy trực tiếp chuỗi người dùng rồi **nối thành biểu thức để thực thi** trong shell, SQL hoặc một ngôn ngữ động, nó có thể biến dữ liệu thành **cú pháp điều khiển** ngoài ý muốn.

Ví dụ về nguyên tắc an toàn, không phải một hướng dẫn khai thác:

~~~python
# Không xây lệnh thực thi bằng cách nối tùy tiện dữ liệu người dùng.
# Hãy dùng API có tham số và cơ chế escape/validation
# phù hợp với đúng ngữ cảnh (SQL, shell, template, ...).
~~~

**Injection** trong SQL hoặc shell không đòi dữ liệu trở thành lệnh CPU trực tiếp; vấn đề là **dữ liệu bị diễn giải như mã/cú pháp trong một tầng ngôn ngữ khác**.

### 20.3. Tệp mã và kiểm tra nguồn gốc

Việc một tệp có thể được nạp như executable không chứng minh tệp ấy đáng tin. Hệ thống cần cơ chế phù hợp để kiểm tra **quyền, tính toàn vẹn, nguồn gốc, chữ ký hoặc quy trình cập nhật** tùy mức rủi ro.

Một bản cập nhật phần mềm là **thay đổi những chỉ dẫn mà máy sẽ thực thi**, nên cần xem như thay đổi có khả năng tác động đến mọi dữ liệu và tài nguyên mà chương trình có quyền truy cập.

### 20.4. Self-modifying code và JIT

Ở một số môi trường, phần mềm có thể tạo mã máy trong runtime, ví dụ **JIT compiler**, hoặc có cơ chế cập nhật code. Việc đó cần tuân thủ quy tắc:

- Cấp phát/ánh xạ vùng phù hợp.
- Ghi nội dung mã với quyền thích hợp.
- Thực hiện các bước đồng bộ instruction cache nếu kiến trúc yêu cầu.
- Chuyển trạng thái quyền/bảo vệ cần thiết trước khi thực thi.

Không thể mặc định “chỉ cần viết byte vào RAM rồi PC trỏ tới đó” là hợp lệ trong mọi hệ thống. Đó là **một sự khác biệt giữa mô hình stored-program trừu tượng và bảo vệ máy thật**.

## 21. Đa lõi và tính đúng của trạng thái chia sẻ

M16 chỉ có một accumulator và một PC. Máy hiện đại có thể có nhiều lõi, nhiều luồng và nhiều cấp cache; hai luồng có thể thao tác trên cùng một đối tượng được chia sẻ.

### 21.1. Một lỗi mất cập nhật

Giả sử bộ đếm hoàn thành ban đầu bằng 0. Hai luồng đều muốn tăng:

~~~text
Luồng A                Luồng B
-------                -------
đọc counter = 0
                       đọc counter = 0
tính 1
                       tính 1
ghi counter = 1
                       ghi counter = 1
~~~

Kết quả cuối là 1 chứ không phải 2. **Một dòng `counter += 1` không tự mang bảo đảm nguyên tử đa luồng cho mọi ngôn ngữ/runtime**.

### 21.2. Atomicity, visibility và ordering

Ba yếu tố cần phân biệt:

- **Atomicity:** thao tác được quan sát như một đơn vị nguyên tử theo hợp đồng.
- **Visibility:** một luồng nhìn thấy cập nhật của luồng khác khi nào.
- **Ordering:** quan hệ thứ tự quan sát được giữa các thao tác.

CPU có cache và có thể thực hiện ngoài thứ tự; ngôn ngữ lập trình/ISA quy định **memory model** để xây dựng những bảo đảm đồng bộ.

### 21.3. Một ví dụ đồng bộ trong Python

~~~python
import threading


class CompletedCounter:
    def __init__(self):
        self._value = 0
        self._lock = threading.Lock()

    def add_one(self) -> None:
        with self._lock:
            self._value += 1

    def get(self) -> int:
        with self._lock:
            return self._value


counter = CompletedCounter()
counter.add_one()
assert counter.get() == 1
~~~

Nếu tất cả luồng truy cập **cùng instance** theo giao diện khóa này, phép tăng và đọc được bảo vệ trong phạm vi tiến trình. Khóa `threading.Lock` **không đồng bộ hóa tự động** dữ liệu giữa các tiến trình riêng biệt hoặc các máy khác nhau.

### 21.4. CSDL và dữ liệu bền vững

Nếu tiến độ học được lưu ở CSDL, hai yêu cầu có thể đi qua **hai tiến trình web** khác nhau. Cần bảo vệ bất biến tại nguồn lưu trữ, ví dụ:

- Ràng buộc duy nhất đối với cặp người học–bài học.
- Transaction.
- Thao tác cập nhật có điều kiện.
- Kiểm soát xung đột và retry phù hợp.

Không thể dùng một mutex cục bộ trong một tiến trình để bảo đảm tính nhất quán cho toàn bộ hệ thống phân tán.

### 21.5. Mô hình tuần tự vẫn hữu ích

Khi kiểm tra một luồng riêng, ta vẫn dùng ý tưởng:

\[
\text{lệnh}+\text{trạng thái}\longrightarrow\text{trạng thái mới}.
\]

Với nhiều luồng, bổ sung **cách xen kẽ các chuyển trạng thái và quy tắc đồng bộ**. Trong hệ thống phân tán, còn thêm **thông điệp, độ trễ, lỗi và trạng thái không xác định**.

## 22. Hiệu năng: đếm lệnh chưa đủ, nhưng là bước khởi đầu

Ở máy M16, ta có thể đếm số lệnh thực thi. Ví dụ chương trình tính \(2+3\) ở phần 7 thực thi **6 lệnh**, tính cả `HALT`.

Chương trình đếm lùi ở phần 10 có:

- 1 lệnh `LOAD` ban đầu.
- 3 lượt đầy đủ của 4 lệnh `JZ, OUT, SUB, JUMP`.
- 1 lượt `JZ` cuối nhảy đến `HALT`.
- 1 lệnh `HALT`.

Vì vậy tổng số lệnh thực thi trong mô hình:

\[
1+3\cdot4+1+1=15.
\]

Số lệnh khác với **số dòng mã nguồn**, và hai chương trình có cùng kết quả có thể cần số lệnh khác nhau.

### 22.1. Công thức thời gian CPU thường dùng để ước lượng

Trong một mô hình hiệu năng đơn giản:

\[
T_{\mathrm{CPU}}
\approx
\frac{N_{\mathrm{instructions}}\cdot CPI}
{f_{\mathrm{clock}}},
\]

trong đó:

- \(N_{\mathrm{instructions}}\): số lệnh ISA đã thực thi theo cách đếm đã quy định.
- \(CPI\): số chu kỳ CPU trung bình cho mỗi lệnh trong hoàn cảnh đang xét.
- \(f_{\mathrm{clock}}\): tần số xung nhịp, nếu có thể xem gần như ổn định trong khoảng đo.

CPI không nhất thiết là một hằng số cho mọi chương trình: nhánh, cache miss, độ song song và mẫu dữ liệu đều ảnh hưởng. Công thức cũng không trực tiếp tính **thời gian chờ I/O bên ngoài CPU** hoặc ảnh hưởng đổi tần số.

### 22.2. Độ phức tạp thuật toán và máy thật

Một vòng quét \(n\) phần tử có thể có độ phức tạp thời gian \(\Theta(n)\) theo mô hình phép toán hằng. Nhưng nếu mỗi phần tử gây một truy vấn mạng, độ trễ thực tế tăng theo **chi phí I/O**.

Một phép tra cứu hash có thể có kỳ vọng \(O(1)\), nhưng vẫn phải xét **hashing, cache, kích thước khóa và va chạm**.

Big-O trả lời “**chi phí tăng như thế nào theo kích thước đầu vào** trong một mô hình?”, không trả lời “**đoạn mã chạy bao nhiêu mili-giây trên CPU này?**”.

### 22.3. Băng thông và độ trễ bộ nhớ

Giả sử một thuật toán cần đọc liên tiếp \(B\) byte từ RAM, với băng thông bền vững hiệu dụng \(R\) byte/giây. Trong tình huống bị giới hạn bởi truyền dữ liệu, một cận thời gian lý tưởng:

\[
T\gtrsim \frac{B}{R}.
\]

Đây không phải dự đoán chính xác cho mọi chương trình vì có cache, nén, song song, overhead và nhiều yếu tố khác; nó chỉ nhấn mạnh **không thể xử lý lượng dữ liệu lớn hơn tốc độ dữ liệu tới nơi xử lý**.

### 22.4. Tối ưu theo dữ liệu, không chỉ theo lệnh

Đối với nền tảng học tập, thay vì đọc từng bài học qua một request riêng:

~~~python
for lesson_id in lesson_ids:
    lesson = repository.find_one(lesson_id)
    ...
~~~

có thể dùng một giao diện truy vấn **nhiều bài một lần** nếu phù hợp:

~~~python
lessons = repository.find_many(lesson_ids)
~~~

Giảm số lần round-trip có thể hữu ích hơn tối ưu một phép cộng CPU. Nhưng cần định nghĩa **thứ tự kết quả, ID bị thiếu, ID trùng, giới hạn batch và quyền truy cập** để bảo toàn tính đúng.

## 23. Interpreter, bytecode và máy ảo: vẫn là chương trình được lưu

Không phải mã Python, Java hay JavaScript đều được nạp như **lệnh CPU trực tiếp** của ứng dụng.

### 23.1. Một tầng máy ảo

~~~text
Mã nguồn Python
       |
       v
Bytecode / cấu trúc runtime (tùy triển khai)
       |
       v
Trình thông dịch / runtime
       |
       v
Mã máy của chính runtime
       |
       v
CPU thật
~~~

Trong triển khai như CPython, runtime có thể biên dịch mã nguồn sang **bytecode**, rồi thực thi theo máy ảo và các đoạn mã native của runtime/thư viện. Bytecode ấy không tự động là tập lệnh x86 hay ARM.

### 23.2. “Interpreter” có phải máy không dùng stored-program?

Không. Trình thông dịch cũng là **một chương trình** có các lệnh máy chạy trên CPU. Nó đọc biểu diễn của chương trình đích và thực hiện hành vi tương ứng.

Ở đây có hai lớp:

1. **Máy vật lý** thực thi lệnh của interpreter/runtime.
2. **Máy trừu tượng** mà interpreter mô phỏng hoặc triển khai cho bytecode/ngôn ngữ.

Việc có một tầng interpreter **không thay đổi nguyên lý** rằng CPU vật lý đang thực thi những chỉ dẫn được lưu trữ.

### 23.3. JIT compilation

Một **Just-In-Time compiler** có thể dịch một phần bytecode hoặc biểu diễn trung gian thành **mã máy trong lúc chương trình chạy**, để CPU thực thi trực tiếp đoạn mã đó theo các điều kiện đã chọn.

JIT phải tuân thủ quyền bộ nhớ, lifetime của vùng chứa code và các cơ chế đồng bộ phù hợp. Nó cũng có thể cần quay về đường thực thi tổng quát nếu giả định tối ưu không còn đúng.

### 23.4. Container và máy ảo hệ thống

Một **container** thông thường chia sẻ kernel của hệ điều hành chủ; nó không tự thêm một CPU vật lý mới. Một **system virtual machine** có thể mô phỏng/ảo hóa phần cứng và chạy một OS khách.

Dù chạy native, trong container hay trong VM, cuối cùng các phép tính đều được triển khai bởi **phần cứng hoặc tầng mô phỏng** theo một mô hình thực thi. Không nên đồng nhất **máy ảo ngôn ngữ** như JVM với **máy ảo hệ thống** chạy một OS khách.

## 24. Case study: xử lý bài kiểm tra trên nền tảng học tập

Ta nối các tầng bằng tình huống thực tế: học viên gửi đáp án, server tính điểm và lưu kết quả.

### 24.1. Thuật toán ở mức nghiệp vụ

Quy tắc minh họa:

- Có \(n\) câu hỏi.
- Mỗi câu đúng được 1 điểm.
- Câu sai hoặc bỏ trống 0 điểm.
- Hệ thống trả số câu đúng và lưu kết quả theo chính sách đã xác định.

Một hàm tính điểm thuần:

~~~python
def count_correct(
    submitted: list[str | None],
    expected: list[str],
) -> int:
    if len(submitted) != len(expected):
        raise ValueError("Số câu trả lời không khớp")

    total = 0
    for answer, correct_answer in zip(submitted, expected):
        if answer == correct_answer:
            total += 1
    return total


assert count_correct(
    ["A", None, "C"],
    ["A", "B", "C"],
) == 2
~~~

Hàm trình bày rõ các bước **đọc phần tử, so sánh và cập nhật bộ đếm**. Với \(n\) câu và giả thiết độ dài/so sánh chuỗi được giới hạn phù hợp, thời gian là \(\Theta(n)\) và bộ nhớ phụ là \(O(1)\) trong mô hình đơn giản.

### 24.2. Từ hàm tới chỉ dẫn thực thi

Tùy ngôn ngữ và runtime, `for` có thể biến thành:

1. Chuẩn bị iterator hoặc chỉ số.
2. Lấy cặp giá trị.
3. So sánh.
4. Rẽ nhánh nếu khác nhau.
5. Tăng bộ đếm nếu bằng nhau.
6. Quay lại bước lấy phần tử, hoặc thoát khi hết.

Ở tầng CPU, các bước tương ứng được hiện thực bằng **lệnh máy** hoặc bởi runtime dùng những lệnh máy đó. Một CPU không hiểu trực tiếp từ khóa `for` của Python theo cú pháp mã nguồn.

### 24.3. Từ HTTP request tới dữ liệu trong RAM

~~~text
Học viên gửi đáp án
        |
        v
Thiết bị mạng / hệ điều hành
        |
        v
Web server / framework
        |
        v
Parse JSON / kiểm tra dữ liệu
        |
        v
Ứng dụng gọi count_correct(...)
        |
        v
Tạo kết quả và chuẩn bị ghi dữ liệu
        |
        v
Database transaction
        |
        v
HTTP response
~~~

Ở mỗi tầng, dữ liệu có thể **được sao chép, chuyển mã, tạo object mới hoặc tham chiếu chung**. Không thể mặc định cùng một biến tên `answers` là **một vùng RAM duy nhất** xuyên qua browser, server và CSDL.

### 24.4. Bảo vệ ranh giới tin cậy

`expected` — đáp án đúng — phải được lấy từ **nguồn tin cậy phía server** theo quyền truy cập phù hợp. Không được tin dữ liệu `expected` do người học gửi như một cách tự định nghĩa đáp án đúng.

Việc tính điểm đúng trong một hàm thuần **không tự chứng minh** toàn bộ quy trình an toàn. Cần thêm:

- Xác thực phiên làm bài.
- Giới hạn lượt nộp.
- Kiểm tra thời hạn.
- Quy tắc chống nộp trùng.
- Phân quyền đọc/ghi.
- Xử lý transaction và thay đổi đồng thời.

### 24.5. Trạng thái kết quả có nhiều mốc

~~~text
Đã tính điểm trong RAM
          |
          v
Đã gửi lệnh ghi
          |
          v
Đã commit ở CSDL
          |
          v
Đã gửi phản hồi
          |
          v
Client đã nhận phản hồi
~~~

Các mốc không tương đương. Nếu client timeout sau commit, **điểm có thể đã lưu** dù người học chưa thấy thông báo thành công.

Một thiết kế có thể dùng **attempt ID**, unique constraint và API tra cứu kết quả để tránh chấm/lưu hai lần ngoài ý muốn khi yêu cầu được gửi lại.

### 24.6. Liên hệ với stored-program

Máy chủ không cần phần cứng riêng cho từng bài kiểm tra: **cùng chương trình đánh giá** đọc dữ liệu câu hỏi/đáp án khác nhau, chạy các nhánh/chu trình lặp và lưu kết quả. Mã lệnh nằm trong các vùng thực thi của tiến trình; dữ liệu nghiệp vụ nằm trong RAM, cache hoặc CSDL theo những tầng khác nhau.

Hiểu mô hình stored-program giúp phân biệt **thuật toán**, **lệnh CPU**, **quản lý trạng thái** và **bảo đảm nghiệp vụ** thay vì gộp tất cả thành một “hàm tính điểm”.

## 25. Cách quan sát và kiểm thử một chương trình khi chạy

### 25.1. Lập vết PC và thanh ghi

Với M16, một **trình mô phỏng bước đơn** chỉ cần hiển thị:

~~~text
Step #:
  PC before
  Encoded instruction word
  Decoded opcode / operand
  Accumulator before / after
  Memory cells changed
  Output appended
  PC after / halted
~~~

Một log như vậy giúp tìm:

- Lệnh nhảy tới sai địa chỉ.
- Dữ liệu bị đọc trước khi khởi tạo.
- Lệnh `STORE` ghi nhầm ô nhớ.
- Điều kiện `JZ` đặt sai chỗ.
- Vòng lặp không giảm biến đếm.

### 25.2. Breakpoint và single stepping

Debugger của chương trình thật thường cho phép đặt **breakpoint**, thực thi từng bước và xem stack, biến, thanh ghi hoặc disassembly tùy công cụ và quyền truy cập.

Tuy nhiên, khi compiler tối ưu mạnh:

- Một biến nguồn có thể bị giữ trong thanh ghi hoặc bị tối ưu bỏ.
- Các dòng nguồn có thể không ánh xạ một-một với địa chỉ lệnh.
- Một lời gọi hàm có thể được inline.

Nếu debugger báo một biến `optimized out`, không nên ngay lập tức kết luận **mã nguồn sai**; cần hiểu cách compiler tổ chức mã máy.

### 25.3. Disassembler

Disassembler diễn giải byte mã máy thành các ký hiệu lệnh theo một ISA và cách tổ chức địa chỉ. Nhưng nó **không tự tái tạo nguyên vẹn mã nguồn**, tên biến hoặc ý định nghiệp vụ ban đầu.

Một dãy byte có thể không phải code thực thi, và việc giải mã từ **địa chỉ sai giữa lệnh** (đối với ISA có lệnh độ dài biến đổi) có thể tạo kết quả khác. Cần có ngữ cảnh về định dạng binary và entry point.

### 25.4. Profiler và hiệu năng

Nếu muốn biết đoạn nào chậm:

1. Đo thời gian thực tế bằng phương pháp phù hợp.
2. Xác định phần CPU, I/O, database hoặc mạng.
3. Dùng profiler để tìm thao tác chiếm thời gian hoặc cấp phát.
4. Đề xuất thay đổi.
5. Kiểm tra tính đúng và đo lại.

Số lệnh ISA và thời gian CPU là thông tin hữu ích trong một số trường hợp, nhưng **không đủ** khi nguyên nhân chính là hàng nghìn truy vấn CSDL hoặc mạng.

### 25.5. Kiểm thử lỗi và giới hạn của quan sát

Một chương trình M16 chạy đúng với dữ liệu `3` chưa chứng minh vòng lặp của nó đúng với mọi giá trị từ 0 đến 65535. Cần kiểm tra:

- Giá trị 0.
- Giá trị 1.
- Ngưỡng lớn nhất của trường immediate.
- Địa chỉ đầu/cuối hợp lệ.
- Hành vi modulo với số tràn.
- Opcode không hợp lệ và vùng nhớ không thể truy cập nếu trình mô phỏng định nghĩa lỗi.

Trong ứng dụng thật, còn phải kiểm thử **quyền truy cập, đồng thời, transaction, timeout và dữ liệu đặc biệt**.

## 26. Những ngộ nhận cần tránh

| Ngộ nhận | Vì sao không chính xác | Cách hiểu hữu ích hơn |
| --- | --- | --- |
| “Chương trình chỉ tồn tại trên đĩa.” | CPU cần chỉ dẫn có thể lấy qua hệ thống bộ nhớ khi chạy. | Phân biệt file binary với ảnh tiến trình/firmware được nạp hoặc ánh xạ. |
| “Dữ liệu và lệnh đều là bit nên mọi dữ liệu đều thực thi được.” | ISA và quyền bộ nhớ quyết định cách truy cập/giải mã. | Bit chỉ có nghĩa theo ngữ cảnh. |
| “CPU trực tiếp hiểu Python `for`.” | Python thường dùng bytecode/interpreter hoặc mã dịch khác. | Mã nguồn có tầng dịch/runtime. |
| “Mỗi lệnh máy luôn chạy đúng một chu kỳ.” | Pipeline, cache, độ trễ và throughput khác nhau. | Dùng mô hình hiệu năng và đo thực tế. |
| “PC luôn tăng 1.” | Lệnh có thể có độ dài khác nhau, branch đổi địa chỉ. | PC tiến theo quy tắc của ISA và luồng điều khiển. |
| “Mọi CPU có đúng một IR và ALU.” | Vi kiến trúc có thể nhiều đơn vị/pipeline. | IR/ALU đơn là mô hình dạy học. |
| “Von Neumann nghĩa là máy hiện đại không có I-cache riêng.” | Nhiều CPU có cache lệnh và cache dữ liệu tách. | Phân biệt bộ nhớ chính, cache và đường truy cập. |
| “Harvard nghĩa là không cập nhật chương trình được.” | Firmware có thể được nạp lại theo cơ chế phù hợp. | Tách không gian lệnh/dữ liệu không đồng nghĩa mã cứng vĩnh viễn. |
| “Một tên biến phải có một ô RAM.” | Compiler có thể dùng thanh ghi, tối ưu bỏ hoặc object reference. | Phân biệt tên/giá trị với cách triển khai. |
| “Địa chỉ ảo chính là địa chỉ vật lý.” | MMU và OS cung cấp ánh xạ, bảo vệ. | Phân biệt address space của tiến trình với RAM. |
| “Bộ nhớ là một vùng có độ trễ như nhau.” | Có register, cache, RAM, paging, I/O. | Xem phân cấp bộ nhớ và locality. |
| “Page fault luôn là lỗi chương trình.” | Có page fault được OS xử lý bình thường. | Xem nguyên nhân và quyền ánh xạ. |
| “Đọc một lệnh `LOAD` luôn nhanh như nhau.” | Cache hit/miss, contention, paging ảnh hưởng. | Phân biệt ngữ nghĩa ISA với latency. |
| “Hai tiến trình có cùng địa chỉ ảo thì dùng chung dữ liệu.” | Ánh xạ thường riêng biệt. | Chỉ dùng chung khi hệ thống thiết lập chia sẻ. |
| “Một mutex Python bảo vệ được mọi máy.” | Mutex trong tiến trình không thay thế giao dịch CSDL. | Đồng bộ đúng ranh giới chia sẻ dữ liệu. |
| “Timeout cho biết lệnh ghi chưa thực thi.” | Server có thể đã commit nhưng phản hồi bị mất. | Cần idempotency/đối soát. |
| “Nhiều microservice là nhiều CPU thực thi riêng tất cả lệnh cùng lúc.” | Scheduler, máy chủ, container và tài nguyên có quan hệ phức tạp. | Phân biệt phân chia phần mềm với phần cứng thực. |
| “Một lần debugger đi đúng là đã chứng minh chương trình.” | Một trace chỉ chứng minh một đường đi với dữ liệu cụ thể. | Kết hợp bất biến, kiểm thử và giả thiết. |

## 27. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Chương trình khác dữ liệu ở đâu?

**Đề:** M16 có word `0x5003`. Khi nào đó là một lệnh `LOADI 3`, khi nào chỉ là số 20483?

**Gợi ý giải:** khi PC trỏ tới word đó và bộ giải mã M16 coi nó là lệnh, nó được diễn giải theo opcode `5`, operand 3. Khi chương trình đọc word đó như dữ liệu số không dấu, nó là giá trị \(0x5003=20483\). **Dãy bit không tự quyết định vai trò**.

### Bài 2 — Mã hóa một lệnh

**Đề:** Trong M16, mã hóa `LOADI 7` thành nhị phân và hex.

**Gợi ý giải:** opcode `5` là `0101`, operand 7 là `000000000111`. Ghép lại `0101 0000 0000 0111`, tương ứng `0x5007`.

### Bài 3 — Mã hóa địa chỉ

**Đề:** M16 có `STORE 100`. Opcode 2, operand 100. Mã hex là gì?

**Gợi ý giải:** \(100=0x064\), nên word lệnh là `0x2064`.

### Bài 4 — Giải mã word

**Đề:** M16 gặp word `0x3065` ở PC. Nó thực hiện lệnh gì?

**Gợi ý giải:** opcode 3 = `ADD`, operand `0x065=101`. Vậy lệnh là `ADD 101`, nghĩa là \(A\leftarrow(A+M[101])\bmod65536\).

### Bài 5 — PC sau lệnh thường

**Đề:** PC=10, lệnh ở địa chỉ 10 là `LOADI 2`. PC tiếp theo là gì?

**Gợi ý giải:** 11, vì M16 quy định mỗi lệnh một word và lệnh không nhảy làm PC tăng 1.

### Bài 6 — PC sau lệnh nhảy

**Đề:** PC=10, A=0, lệnh `JZ 20`. PC tiếp theo là gì? Nếu A=1 thì sao?

**Gợi ý giải:** nếu A=0 thì PC=20; nếu A=1 thì PC=11. Điều kiện nhảy dựa vào **giá trị A lúc thực thi**, không phải vị trí văn bản của lệnh trong chương trình.

### Bài 7 — Lập vết cộng

**Đề:** Với chương trình phần 7, sau bước thực thi `ADD 100` thì A và `M[100]` bằng bao nhiêu?

**Gợi ý giải:** A=5; `M[100]=2`. `ADD` đọc ô 100 để cộng nhưng không ghi lại ô 100.

### Bài 8 — Wraparound

**Đề:** Trong M16, A=65535, `M[50]=1` và thực hiện `ADD 50`. A mới là gì?

**Gợi ý giải:** \((65535+1)\bmod65536=0\). Đây là **quy tắc modulo do ta định nghĩa cho M16**, không được áp dụng một cách mù quáng cho mọi kiểu số ở mọi ngôn ngữ.

### Bài 9 — Số lượt lặp

**Đề:** Nếu sửa dữ liệu `M[200]=2` trong chương trình đếm lùi phần 10, danh sách O là gì?

**Gợi ý giải:** `[2,1]`. `JZ` kiểm tra khi A còn 2 và 1 thì không nhảy; sau hai lần trừ, A=0 và dừng trước `OUT`.

### Bài 10 — Điều kiện trước phép trừ

**Đề:** Vì sao chương trình đếm lùi nên kiểm tra A=0 trước khi `SUB 201`?

**Gợi ý giải:** để không trừ 1 từ 0 gây wraparound thành 65535 theo số học modulo 16-bit, và để không xuất 0 khi quy tắc chỉ yêu cầu 3,2,1.

### Bài 11 — Tách instruction/data

**Đề:** Máy Harvard có bộ nhớ lệnh tách với bộ nhớ dữ liệu. Nó có thể là máy nạp lại firmware được không?

**Gợi ý giải:** có, nếu thiết kế có cơ chế phù hợp để cập nhật hoặc nạp bộ nhớ lệnh. Tách kênh truy cập không đồng nghĩa mọi lệnh được đấu dây cố định.

### Bài 12 — Stored-program và interpreter

**Đề:** Python thường chạy qua bytecode/runtime. Vậy CPU có đang thực thi stored-program không?

**Gợi ý giải:** có. CPU thực thi những lệnh mã máy của interpreter/runtime; runtime đọc bytecode hoặc cấu trúc chương trình và triển khai ngữ nghĩa của chúng.

### Bài 13 — Cache và Big-O

**Đề:** Hai thuật toán đều quét \(n\) phần tử trong \(O(n)\). Vì sao tốc độ có thể rất khác nhau?

**Gợi ý giải:** locality dữ liệu, số cache miss, layout object, vectorization và overhead khác nhau. Big-O mô tả tăng trưởng theo \(n\), không đo mọi yếu tố phần cứng.

### Bài 14 — Địa chỉ tiến trình

**Đề:** Tiến trình A và B cùng đọc địa chỉ ảo `0x1000`. Chúng có chắc nhận cùng byte không?

**Gợi ý giải:** không. Chúng thường có ánh xạ ảo→vật lý riêng. Chỉ khi có cơ chế chia sẻ phù hợp mới có thể truy cập cùng trang vật lý.

### Bài 15 — Page fault

**Đề:** Một lần truy cập hợp lệ gặp page fault. Điều đó chứng minh chương trình sai?

**Gợi ý giải:** không. OS có thể cần nạp/cấp phát trang theo nhu cầu. Chỉ một số page fault phản ánh truy cập không hợp lệ hoặc vi phạm quyền.

### Bài 16 — Lỗi lost update

**Đề:** Hai luồng cùng tăng một bộ đếm từ 0 nhưng cuối cùng được 1. Vì sao?

**Gợi ý giải:** cả hai đọc 0, cùng tính 1 rồi ghi 1. Cần đồng bộ hoặc cập nhật nguyên tử theo ranh giới dùng chung.

### Bài 17 — Kiểm tra an toàn mã và dữ liệu

**Đề:** Vì sao hệ điều hành đánh dấu một vùng dữ liệu là **không thực thi** dù chương trình được lưu trong bộ nhớ?

**Gợi ý giải:** stored-program chỉ yêu cầu chỉ dẫn được biểu diễn và có thể nạp/thực thi tại vùng được phép; **không có yêu cầu mọi byte dữ liệu đều được phép thực thi**. Quyền NX/W^X giúp giảm rủi ro an ninh.

### Bài 18 — Compiler và mã nguồn

**Đề:** Một hàm C có ba biến cục bộ. Có chắc mã máy sẽ cấp ba ô stack không?

**Gợi ý giải:** không. Compiler có thể dùng thanh ghi, inline, tối ưu bỏ hoặc hợp nhất lưu trữ khi ngữ nghĩa cho phép. Mã nguồn không mô tả layout vật lý bắt buộc.

### Bài 19 — Đếm lệnh

**Đề:** Chương trình M16 đếm lùi từ 3 trong phần 10 thực thi bao nhiêu lệnh tính cả `HALT`?

**Gợi ý giải:** 15 lệnh: 1 `LOAD` + 3 lượt × 4 lệnh + 1 `JZ` cuối + 1 `HALT`.

### Bài 20 — Từ dữ liệu RAM đến kết quả bền vững

**Đề:** Server đã tính điểm trong biến `score=8`. Có thể nói “điểm đã được lưu” chưa?

**Gợi ý giải:** chưa. Giá trị trong RAM chưa đồng nghĩa transaction ghi điểm đã commit; có thể cần ghi CSDL, xử lý xung đột và trả phản hồi theo hợp đồng.

### Bài 21 — Timeout sau commit

**Đề:** Client không nhận phản hồi sau yêu cầu lưu điểm. Có thể gửi lại vô điều kiện rồi tự tăng số lượt làm bài không?

**Gợi ý giải:** không. Server có thể đã commit. Nên có attempt ID, idempotency hoặc API tra cứu/đối soát để không tạo hai lượt nộp ngoài ý muốn.

### Bài 22 — ISA và microarchitecture

**Đề:** Hai CPU chạy cùng mã máy của một ISA nhưng thời gian chạy khác nhau. Điều đó có mâu thuẫn với hợp đồng ISA?

**Gợi ý giải:** không. ISA quy định **hành vi kiến trúc của chỉ dẫn**, không buộc các CPU có cùng tốc độ, cache, pipeline hoặc số đơn vị thực thi.

### Bài 23 — Kiểm thử theo trạng thái

**Đề:** Trình mô phỏng M16 chạy một chương trình lặp. Nên ghi những thông tin gì để xác định lỗi nhảy sai?

**Gợi ý giải:** PC trước/sau, word mã, opcode/operand, giá trị accumulator trước/sau, những ô nhớ bị ghi, output và cờ halted.

### Bài 24 — Máy thật và mô hình đơn giản

**Đề:** Vì sao từ “CPU luôn thực hiện fetch → decode → execute tuần tự một lệnh xong mới lấy lệnh sau” không đúng với nhiều CPU hiện đại?

**Gợi ý giải:** pipeline, prefetch, dự đoán nhánh và thực thi ngoài thứ tự cho phép **chồng lấp nhiều giai đoạn**. Tuy nhiên, phần mềm vẫn dựa trên ngữ nghĩa ISA và memory model để suy luận hành vi.

## 28. Checklist hiểu mô hình chương trình lưu trong bộ nhớ

~~~text
[ ] Tôi giải thích được stored-program là gì và lợi ích của nó.
[ ] Tôi phân biệt tệp executable với trạng thái chương trình đang chạy.
[ ] Tôi biết CPU, thanh ghi, bộ nhớ và I/O tham gia ở đâu.
[ ] Tôi hiểu PC chọn chỉ dẫn kế tiếp theo ISA.
[ ] Tôi phân biệt opcode với operand và địa chỉ với giá trị.
[ ] Tôi biết instruction và data đều có thể mã hóa thành bit.
[ ] Tôi không đồng nhất "dữ liệu là bit" với "mọi dữ liệu thực thi được".
[ ] Tôi biết lệnh LOAD, STORE, ADD, JUMP và JZ của máy giả lập.
[ ] Tôi lập vết được PC, accumulator và những ô nhớ thay đổi.
[ ] Tôi hiểu một vòng lặp hình thành bằng nhảy và trạng thái dữ liệu.
[ ] Tôi có thể phát biểu bất biến và điều kiện dừng của vòng lặp nhỏ.
[ ] Tôi nhớ M16 đánh địa chỉ theo word, không suy rộng sang ISA thật.
[ ] Tôi phân biệt mã nguồn, bytecode, ISA và microarchitecture.
[ ] Tôi không giả định mỗi dòng nguồn là một lệnh máy/một chu kỳ.
[ ] Tôi hiểu khác biệt cơ bản giữa von Neumann và Harvard.
[ ] Tôi biết cache và bandwidth có thể chi phối hiệu năng.
[ ] Tôi hiểu loader, process, thread và không gian địa chỉ ảo.
[ ] Tôi không nhầm địa chỉ ảo với địa chỉ vật lý.
[ ] Tôi hiểu code, dữ liệu, stack và heap là các vùng/khái niệm khác.
[ ] Tôi biết chương trình tương tác I/O qua runtime/OS/thiết bị.
[ ] Tôi biết quyền đọc/ghi/thực thi ảnh hưởng bảo vệ bộ nhớ.
[ ] Tôi không xem một phép tăng chia sẻ là nguyên tử khi chưa có bảo đảm.
[ ] Tôi phân biệt kết quả tính trong RAM với kết quả đã commit ở CSDL.
[ ] Tôi xét timeout, retry và idempotency khi thao tác qua mạng.
[ ] Tôi dùng trace/debugger/profiler đúng câu hỏi cần trả lời.
[ ] Tôi kiểm tra cả tính đúng và chi phí theo mô hình phù hợp.
~~~

**Kết luận:** Mô hình **chương trình lưu trong bộ nhớ** cho phép một máy tính đa dụng thực hiện nhiều nhiệm vụ bằng cách lưu **chỉ dẫn mã hóa** và **dữ liệu**, rồi sử dụng trạng thái CPU — đặc biệt là **program counter** — để chọn những chỉ dẫn cần thực thi. Chu trình **nạp, giải mã, thực thi và cập nhật trạng thái** là hình ảnh nền tảng giúp hiểu phép gán, rẽ nhánh, vòng lặp và cách thuật toán trở thành hành vi máy tính.

Tuy nhiên, mô hình giáo trình không phải bản sao đầy đủ của máy hiện đại: **compiler, runtime, cache, pipeline, hệ điều hành, địa chỉ ảo, bảo vệ bộ nhớ và nhiều luồng** tạo thêm các tầng và ràng buộc. Một chương trình lưu trong bộ nhớ có thể tính đúng ở cấp CPU mà quy trình nghiệp vụ vẫn sai khi dữ liệu dùng chung không được đồng bộ, giao dịch chưa commit hoặc phản hồi mạng bị mất. Hiểu rõ **lệnh nào được thực thi, trạng thái nào được thay đổi, và tầng nào chịu trách nhiệm bảo đảm kết quả** là cầu nối từ kiến trúc máy tính tới thiết kế phần mềm đáng tin cậy.
