# Chu trình lấy lệnh, giải mã và thực hiện

> **Chương:** Máy tính và thực thi  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối kiến thức với cách chương trình chạy trên CPU, hệ điều hành, bộ nhớ, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một dòng mã như `total = total + 1` trông đơn giản. Tuy nhiên, CPU không nhìn thấy trực tiếp tên biến `total` trong chương trình nguồn. Sau quá trình biên dịch hoặc thông dịch thích hợp, bộ xử lý thực hiện **các lệnh trong tập lệnh máy**: lấy một lệnh, nhận diện nó yêu cầu thao tác gì, đọc những toán hạng cần thiết, tính kết quả và cập nhật trạng thái. Quá trình đó thường được giới thiệu dưới tên **chu trình lấy lệnh – giải mã – thực hiện** (*fetch–decode–execute cycle*, còn gọi là *instruction cycle* theo một mô hình nhập môn).

Ví dụ, với lệnh máy trừu tượng `ADD R1, R2, R3`, bộ xử lý cần biết lệnh nằm ở đâu, các bit nào mã hóa phép cộng, thanh ghi nào là nguồn và đích, mạch tính toán nào được điều khiển và khi nào kết quả được ghi vào thanh ghi. Với lệnh `JUMP`, trạng thái thay đổi quan trọng lại là **địa chỉ lệnh tiếp theo**, không nhất thiết là một kết quả số học.

**Điểm cần nhớ ngay:** “lấy–giải mã–thực hiện” là **mô hình giải thích hành vi của CPU theo kiến trúc tập lệnh**. CPU hiện đại có thể cùng lúc lấy nhiều lệnh, giải mã nhiều lệnh, thực hiện chúng lệch thứ tự và ghi nhận kết quả theo những cơ chế phức tạp. Mô hình cơ bản vẫn rất hữu ích để hiểu điều mà một chương trình **có vẻ như** đang thực hiện tuần tự, nhưng không có nghĩa một lệnh máy luôn đi qua đúng ba xung đồng hồ hay ba mạch tách biệt.

Sau bài này, bạn có thể:

1. Phân biệt **chương trình nguồn, mã máy, tập lệnh ISA và vi kiến trúc CPU**.
2. Nhận diện vai trò của **PC**, **IR**, các **thanh ghi đa dụng**, **ALU**, **khối điều khiển**, **bộ nhớ** và các đường truyền dữ liệu.
3. Mô tả đầy đủ các bước **fetch**, **decode**, **execute**, **truy cập bộ nhớ**, **ghi kết quả** và **chọn địa chỉ lệnh tiếp theo**.
4. Truy vết chương trình nhỏ với `LOAD`, `ADD`, `STORE`, `SUB`, `BRANCH` và `HALT`.
5. Giải thích tại sao **PC không nhất thiết tăng tuần tự** khi gặp rẽ nhánh, lời gọi hàm, ngoại lệ hay ngắt.
6. Phân biệt **chu trình lệnh**, **chu kỳ xung nhịp** và **độ trễ/thông lượng**.
7. Giải thích nguyên lý **pipeline**, phụ thuộc dữ liệu, rẽ nhánh và ảnh hưởng của cache trong CPU hiện đại.
8. Hiểu cách **MMU**, quyền bộ nhớ, ngoại lệ, ngắt và chuyển ngữ cảnh kết nối CPU với hệ điều hành.
9. Biết sử dụng **trạng thái trước–sau** và **bất biến** để kiểm chứng một bước thực thi.
10. Liên hệ chu trình lệnh với biên dịch, chương trình thực tế, thiết bị ngoại vi, khả năng gỡ lỗi và bảo mật.

## 1. Bức tranh toàn cảnh: CPU đang làm gì khi “chạy chương trình”?

Trong mô hình máy tính lưu chương trình, các lệnh được mã hóa thành những mẫu bit; một CPU đọc những mã lệnh mà nó hiểu rồi thực hiện các chuyển đổi trạng thái tương ứng. Một chuỗi lệnh có thể:

- Tính toán trên số trong thanh ghi.
- Di chuyển dữ liệu giữa bộ nhớ và thanh ghi.
- So sánh giá trị, kiểm tra điều kiện.
- Chọn một địa chỉ lệnh mới để rẽ nhánh.
- Yêu cầu dịch vụ hệ điều hành hoặc tương tác với thiết bị theo cơ chế được cho phép.

Sơ đồ nhập môn:

~~~text
          CHƯƠNG TRÌNH MÁY TRONG BỘ NHỚ
               [lệnh 0][lệnh 1][lệnh 2] ...
                         |
                         v
                 +----------------+
                 | FETCH          |
                 | Lấy lệnh       |
                 +----------------+
                         |
                         v
                 +----------------+
                 | DECODE         |
                 | Giải mã        |
                 +----------------+
                         |
                         v
                 +----------------+
                 | EXECUTE        |
                 | Thực hiện      |
                 +----------------+
                         |
                         v
              Ghi kết quả / cập nhật PC
                         |
                         +------> tiếp tục một lệnh khác
~~~

Trong một CPU đơn giản, ba khâu có thể được tổ chức thành các bước tuần tự. Trong một CPU **pipeline**, khi lệnh A đang thực hiện, lệnh B có thể được giải mã và lệnh C đang được lấy. Khi giải thích **ngữ nghĩa của một lệnh**, ta vẫn có thể phân tích “lệnh lấy ở đâu, được hiểu là gì, gây cập nhật gì”.

### 1.1. “Chạy chương trình” không có nghĩa đọc từng dòng nguồn

Một file Python, C hoặc Java chứa ký tự và cấu trúc của **ngôn ngữ lập trình**. Bộ xử lý cụ thể không tự hiểu tất cả những cú pháp ấy. Chương trình phải đi qua một cơ chế phù hợp:

| Hình thức chương trình | Cách liên hệ với CPU |
|---|---|
| C/C++ được biên dịch cho kiến trúc đích | Compiler/linker tạo mã máy; CPU thực hiện lệnh máy đó |
| Chương trình Python thông dụng | Một trình thông dịch/runtime được CPU chạy; runtime đọc và thực hiện mã Python/bytecode theo cơ chế của nó |
| Java bytecode | JVM có thể thông dịch hoặc JIT biên dịch thành lệnh máy rồi thực thi |
| WebAssembly | Runtime xác minh và thực thi hoặc biên dịch mô-đun thành mã máy phù hợp |
| Chương trình assembly | Assembler mã hóa các mnemonic thành mã máy theo ISA và quy tắc cú pháp |

**Không nhầm hai tầng:** vòng lặp `for` trong Python có thể được xử lý bởi một runtime chứa nhiều lệnh máy; nó **không phải** một lệnh CPU phổ quát tên `FOR`.

### 1.2. Một chương trình làm việc với trạng thái

Ta có thể mô tả một phần trạng thái kiến trúc của CPU bằng:

\[
S=(PC,\ R,\ M,\ F,\ Mode,\ldots)
\]

trong đó:

- \(PC\): thông tin vị trí lệnh cần xử lý tiếp theo theo mô hình được chọn.
- \(R\): tập các giá trị thanh ghi.
- \(M\): nội dung bộ nhớ mà chương trình có thể quan sát theo quy tắc.
- \(F\): cờ/trạng thái điều kiện, **nếu ISA có những cờ ấy**.
- \(Mode\): chế độ thực thi hoặc quyền truy cập hiện tại nếu có.

Một lệnh là một chuyển đổi:

\[
\boxed{S_{k+1}=\operatorname{Step}(S_k,\ Instruction_k)}
\]

với giả định lệnh hợp lệ và không xảy ra sự kiện phải chuyển sang xử lý ngoại lệ. Không phải **mọi** lệnh đều sửa tất cả thành phần: phép cộng thanh ghi có thể chỉ sửa một thanh ghi đích và PC; lệnh lưu bộ nhớ có thể sửa vị trí nhớ; lệnh nhảy sửa đường đi điều khiển.

## 2. Các thành phần cần biết trong CPU và hệ nhớ

Một sơ đồ khái quát:

~~~text
                      +---------------------------+
                      |            CPU            |
                      |                           |
                      | PC → [đường lấy lệnh]     |
                      |            |              |
                      |         [IR/decoder]      |
                      |            |              |
                      | [tập thanh ghi] ↔ [ALU]   |
                      |            |              |
                      | [khối điều khiển]          |
                      +-------------|-------------+
                                    |
                        Cache / bus / giao tiếp nhớ
                                    |
                  +-----------------v----------------+
                  | Bộ nhớ chứa mã lệnh và dữ liệu    |
                  +----------------------------------+
~~~

Đây là **mô hình chức năng**, không phải sơ đồ chân tín hiệu của một CPU cụ thể. Các CPU thật có thể có nhiều lõi, nhiều tầng cache, đơn vị tải/lưu riêng, các bộ giải mã song song, nhiều ALU và nhiều hàng đợi.

### 2.1. PC — Program Counter

**PC** là thanh ghi kiến trúc hoặc trạng thái điều khiển tương đương dùng để xác định **địa chỉ trong luồng lệnh**. Trong mô hình CPU đơn giản, PC trỏ tới **lệnh cần được lấy**. Khi hoàn tất bước lấy, CPU thường xác định PC kế tiếp theo độ dài lệnh; rẽ nhánh có thể chọn một địa chỉ khác.

PC **không phải bộ đếm số lệnh đã chạy**, cũng không nhất thiết tăng **1** sau mỗi lệnh. Nếu một ISA dùng lệnh dài 4 byte cố định, địa chỉ tiếp theo thường là `PC+4`; với lệnh dài biến đổi, mức tăng phụ thuộc độ dài lệnh đã nhận.

### 2.2. IR — Instruction Register

Trong mô hình giáo khoa, **IR** lưu mã lệnh hiện đang được giải mã/thực hiện. Decoder đọc các trường trong IR để biết loại thao tác và toán hạng. Nhiều CPU hiện đại không có **một thanh ghi IR duy nhất** lộ rõ như sơ đồ nhập môn; lệnh có thể được giữ trong nhiều bộ đệm/hàng đợi dưới các dạng nội bộ.

### 2.3. Thanh ghi đa dụng

Thanh ghi như `R0`, `R1`, `R2` dùng để giữ các giá trị tạm, toán hạng và kết quả. Truy cập thanh ghi thường nhanh và khác bản chất so với việc truy cập DRAM qua hệ phân cấp bộ nhớ. Một ISA có thể có các thanh ghi chuyên dụng cho **stack pointer**, **flags**, **link register**, **vector/SIMD** hoặc những mục đích khác.

Khi nói `ADD R1,R2,R3`, ta cần biết **quy ước toán hạng**: trong bài, lệnh giả lập này nghĩa là `R1 ← R2 + R3`, nhưng các kiến trúc và cú pháp assembly thực tế có thể đặt **đích ở vị trí khác**.

### 2.4. ALU — Arithmetic Logic Unit

**ALU** thực hiện nhiều thao tác số học/logic như cộng, trừ, AND, OR, XOR, dịch bit và so sánh, tùy thiết kế. Những thao tác nhân, chia, số thực hoặc vector có thể dùng các **đơn vị chuyên biệt**, không nhất thiết cùng một ALU.

### 2.5. Khối điều khiển

**Khối điều khiển** nhận thông tin lệnh/trạng thái và phối hợp các đường dữ liệu, phép tính, truy cập nhớ, ghi kết quả và chọn địa chỉ lệnh tiếp theo. Tùy CPU, nó có thể dùng điều khiển bằng **mạch logic** hoặc **microcode** cho một phần hoạt động.

### 2.6. Bộ nhớ, địa chỉ và đường truyền

Bộ nhớ có thể lưu **mã lệnh** và **dữ liệu**. Truy cập thường thông qua các mức **cache**, đơn vị quản lý bộ nhớ và giao tiếp tải/lưu; việc lấy lệnh không đồng nghĩa mọi lần đều truy cập trực tiếp DRAM.

Một số sơ đồ nhập môn dùng:

- **MAR** (*Memory Address Register*): thanh ghi giữ địa chỉ nhớ được yêu cầu.
- **MDR/MBR** (*Memory Data/Buffer Register*): thanh ghi/đệm giữ dữ liệu truyền giữa CPU và bộ nhớ.

MAR/MDR là các **khái niệm hữu ích khi mô tả chu trình bộ nhớ**, không phải lời khẳng định mọi CPU thương mại đều có đúng hai thanh ghi được đặt tên như thế trong phần cứng hoặc tài liệu lập trình.

## 3. ISA và mã máy: bộ xử lý “hiểu” lệnh theo hợp đồng nào?

**ISA** (*Instruction Set Architecture*, kiến trúc tập lệnh) mô tả giao diện mà mã máy được phép sử dụng: lệnh, cách mã hóa, tập thanh ghi kiến trúc, kiểu dữ liệu, mô hình bộ nhớ, điều kiện rẽ nhánh, ngoại lệ và những quy tắc khác.

**Vi kiến trúc** (*microarchitecture*) là cách một CPU cụ thể hiện thực ISA ấy bằng mạch, pipeline, cache và bộ lập lịch bên trong. Hai CPU có thể cùng chạy một chương trình mã máy theo cùng ISA, nhưng có **độ dài pipeline, số ALU, thời gian truy cập và hiệu năng khác nhau**.

### 3.1. Assembly không phải mã máy nhị phân

Ví dụ cách viết assembly trừu tượng:

~~~asm
ADD R1, R2, R3
~~~

Lệnh máy thật là **một mẫu bit** đã được định nghĩa cho một ISA. Assembler biết cách biến mnemonic `ADD`, mã thanh ghi và trường điều khiển thành byte tương ứng. Không có mẫu bit “ADD R1,R2,R3” duy nhất đúng cho **mọi** kiến trúc.

### 3.2. Trường của lệnh có thể mang gì?

Một định dạng mã máy có thể chứa:

~~~text
+-------------+--------------+--------------+--------------+
| opcode      | source regs  | dest reg     | immediate    |
+-------------+--------------+--------------+--------------+
  phép toán      nguồn          nơi ghi        hằng/độ dời
~~~

Hoặc lệnh có thể sử dụng **địa chỉ tương đối PC**, trường chọn chế độ định địa chỉ, bit kích thước toán hạng và các trường khác. Một số lệnh có ít hơn ba toán hạng; không nên cho rằng hình minh họa là định dạng bắt buộc.

### 3.3. Kiến trúc Harvard và von Neumann

Mô hình **von Neumann** thường được giới thiệu với **không gian nhớ chung** cho mã lệnh và dữ liệu. Mô hình **Harvard** tách đường/không gian lưu mã lệnh và dữ liệu theo một cách nào đó. CPU hiện đại có thể dùng **cache lệnh và cache dữ liệu tách biệt** nhưng vẫn có **mô hình địa chỉ chương trình thống nhất** ở tầng ISA/OS.

Vì thế, không nên suy từ sơ đồ “lệnh và dữ liệu cùng bộ nhớ” rằng fetch và load luôn tranh nhau đúng một bus vật lý, hoặc từ cache tách biệt rằng ứng dụng có hai không gian địa chỉ hoàn toàn khác nhau.

### 3.4. Kích thước lệnh và việc cập nhật PC

Giả sử một **ISA giả lập dành riêng cho bài học** quy định mọi lệnh chiếm **4 byte**. Nếu lệnh ở địa chỉ `0x0100`, địa chỉ kế tiếp tuần tự là `0x0104`.

Trong ISA có chiều dài lệnh biến đổi, có thể phải biết **độ dài lệnh đang được lấy** trước khi xác định địa chỉ tuần tự; lệnh ở `0x0100` không nhất thiết có lệnh tiếp theo ở `0x0104`.

## 4. Quy ước CPU giả lập để truy vết chính xác

Để không nhầm lẫn kiến trúc thực với minh họa, ta **định nghĩa một máy trừu tượng** dùng cho các ví dụ còn lại:

| Đặc tính | Quy ước của máy giả lập |
|---|---|
| Thanh ghi | `R0` tới `R7`, mỗi thanh ghi chứa một **số nguyên có dấu 32 bit**; những ví dụ không tràn |
| PC | Địa chỉ byte của lệnh **sắp lấy** |
| Kích thước lệnh | Mọi lệnh dài đúng **4 byte** |
| Bộ nhớ | Ánh xạ địa chỉ byte; ví dụ tải/lưu một từ dữ liệu 32 bit tại địa chỉ hợp lệ |
| Thứ tự thực hiện | Một lệnh hoàn tất trước khi bắt đầu lệnh tiếp theo |
| Lệnh hỗ trợ | `LI`, `LOAD`, `STORE`, `ADD`, `ADDI`, `SUBI`, `JMP`, `BNEZ`, `HALT` |
| Cách ghi kết quả | `Rđích ← ...` hoặc `M[địa_chỉ] ← ...` |
| Nhảy | Địa chỉ đích tuyệt đối ghi trong ký pháp minh họa |
| Ngoại lệ | Bỏ qua trong phần truy vết cơ sở; bàn riêng ở phần sau |
| Dừng | `HALT` làm máy vào trạng thái dừng, không lấy lệnh tiếp |

**Cảnh báo phạm vi:** `LI`, `BNEZ` và các mnemonic khác ở đây là **ngôn ngữ assembly giả lập**. Việc giả định mỗi lệnh dài 4 byte và có thể mang những địa chỉ được viết ra là một **quy ước ở mức ngữ nghĩa**; chúng ta không thiết kế bộ mã hóa nhị phân thật cho mọi trường địa chỉ/immediate trong ví dụ. Nếu muốn xây CPU giả lập chạy byte thật, phải định nghĩa bổ sung **opcode, số bit địa chỉ, cách mã hóa và quy tắc căn chỉnh** nhất quán.

### 4.1. Các lệnh và ý nghĩa

| Lệnh giả lập | Chuyển đổi trạng thái |
|---|---|
| `LI R1, #7` | `R1 ← 7` |
| `LOAD R1, [0x0200]` | `R1 ← M32[0x0200]` |
| `STORE [0x0200], R1` | `M32[0x0200] ← R1` |
| `ADD R1, R2, R3` | `R1 ← R2 + R3` |
| `ADDI R1, R1, #1` | `R1 ← R1 + 1` |
| `SUBI R1, R1, #1` | `R1 ← R1 - 1` |
| `JMP 0x0100` | `PC ← 0x0100` |
| `BNEZ R1, 0x0100` | Nếu `R1 ≠ 0`, `PC ← 0x0100`; nếu không, PC tuần tự |
| `HALT` | Ngừng thực hiện lệnh trong mô hình máy |

`M32[address]` được hiểu là **giá trị 32 bit** lưu bắt đầu ở địa chỉ byte được chỉ định. Các ví dụ sử dụng địa chỉ căn chỉnh phù hợp và tránh tràn số, nên chưa cần xử lý trường hợp sai căn chỉnh hoặc tràn.

### 4.2. Một nguyên tắc về PC trong bài

Ta chọn trình tự nhập môn:

1. **Fetch:** lấy lệnh từ địa chỉ PC hiện tại.
2. Đặt **PC tuần tự ← PC cũ + 4**.
3. Decode và execute.
4. Nếu lệnh là **rẽ nhánh lấy nhánh** hoặc jump, **ghi đè PC** bằng đích nhảy.

Như vậy, khi nói “PC đang trỏ tới lệnh nào?” phải nêu **thời điểm**: **trước fetch** hay **sau khi PC đã cập nhật tuần tự**. Một số giáo trình/ISA chọn biểu diễn khác, song các bảng trong bài luôn dùng quy ước này.

## 5. Bước FETCH — lấy lệnh từ địa chỉ hiện tại

Giả sử:

~~~text
PC = 0x0100
Mã lệnh tại 0x0100: LOAD R1, [0x0200]
~~~

Theo mô hình đơn giản có MAR/MDR/IR, chuỗi vi thao tác có thể được hình dung:

~~~text
MAR ← PC
MDR ← InstructionMemory[MAR]   (đọc đúng một lệnh)
IR  ← MDR
PC  ← PC + 4
~~~

Đó là **biểu diễn khái niệm**, không phải vi mã bắt buộc. Trong CPU thật, việc tìm byte lệnh có thể cần **địa chỉ ảo được dịch**, tra cache lệnh, xử lý TLB miss, yêu cầu nhiều khối dữ liệu hoặc fetch qua ranh giới cache line.

### 5.1. Vì sao cần PC?

Nếu không lưu vị trí trong luồng lệnh, CPU không thể tự biết sau khi thực hiện một phép cộng nên lấy lệnh nào tiếp theo. **PC là thành phần điều khiển trình tự**:

- Bình thường chọn lệnh liền sau.
- Với `JMP`, chọn địa chỉ khác.
- Với `BNEZ`, chọn giữa địa chỉ tuần tự và đích nhánh.
- Với ngoại lệ/ngắt, CPU có thể chuyển sang một **địa chỉ xử lý** do kiến trúc quy định.

### 5.2. Fetch là đọc mã lệnh, không phải LOAD dữ liệu

Một sai lầm phổ biến là coi `LOAD R1,[0x0200]` chính là thao tác fetch. Thực ra:

1. CPU **fetch mã máy của lệnh LOAD** từ vùng lưu lệnh, ví dụ `0x0100`.
2. Sau khi decode, phần execute của **lệnh LOAD** mới yêu cầu **đọc dữ liệu** tại địa chỉ `0x0200`.

Hai lần đọc phục vụ **hai mục đích khác nhau**: lấy **lệnh cần thực thi** và lấy **toán hạng dữ liệu**.

### 5.3. Fetch có thể thất bại?

Có. Nếu PC trỏ tới địa chỉ không được phép thực thi, địa chỉ chưa ánh xạ hoặc byte mã máy không thể được lấy hợp lệ, CPU có thể tạo **ngoại lệ lấy lệnh / page fault / protection fault** theo kiến trúc và OS. Trong máy giả lập cơ bản, ta **giả định** mọi địa chỉ lệnh ví dụ đều hợp lệ.

## 6. Bước DECODE — hiểu lệnh yêu cầu thao tác gì

Sau fetch, **bộ giải mã** dựa vào mẫu bit của lệnh và quy tắc ISA để xác định:

- **Opcode:** cộng, trừ, tải, lưu, nhảy hay một thao tác khác?
- **Toán hạng nguồn:** thanh ghi nào, hằng số nào, địa chỉ được tính bằng cách nào?
- **Đích:** thanh ghi hoặc vị trí bộ nhớ nào được ghi?
- **Kiểu/kích thước:** số nguyên bao nhiêu bit, dấu hay không dấu, vector hay scalar?
- **Kiểm tra quyền và hợp lệ:** lệnh có được cho phép trong chế độ hiện tại không?
- **Những tài nguyên cần dùng:** ALU, bộ tải/lưu, đơn vị rẽ nhánh, đơn vị vector…

### 6.1. Ví dụ giải mã lệnh ADD

~~~asm
ADD R1, R2, R3
~~~

Theo hợp đồng máy giả lập:

~~~text
Operation: ADD
Source 1: R2
Source 2: R3
Destination: R1
Memory access for data: none
Next PC: sequential
~~~

Lệnh này không yêu cầu bộ nhớ dữ liệu chỉ vì nó có ba toán hạng; các giá trị R2, R3 đã ở trong thanh ghi. Điều này giúp lý giải tại sao compiler thường muốn **giữ dữ liệu được sử dụng nhiều trong thanh ghi** khi có thể.

### 6.2. Ví dụ giải mã lệnh LOAD

~~~asm
LOAD R1, [0x0200]
~~~

Thông tin:

~~~text
Operation: LOAD word
Destination: R1
Effective address: 0x0200
Memory operation: read 32-bit word
Next PC: sequential
~~~

Trong ISA thật, địa chỉ hiệu dụng có thể được tính từ **base register + offset**, **base + index×scale + displacement** hoặc một chế độ khác. Ví dụ máy giả lập dùng địa chỉ tuyệt đối để người học dễ theo dõi.

### 6.3. Giải mã không phải tự động tính kết quả

Biết rằng lệnh là `ADD R1,R2,R3` chưa có nghĩa R1 đã nhận tổng. Decode chỉ **xác định thao tác và điều kiện thực hiện**; ở bước execute, các đơn vị tính toán mới tạo giá trị, rồi cơ chế ghi kết quả đưa nó vào trạng thái kiến trúc.

## 7. Bước EXECUTE — thực hiện phép biến đổi trạng thái

Execute phụ thuộc loại lệnh:

| Loại lệnh | Công việc thực hiện | Trạng thái có thể đổi |
|---|---|---|
| Số học/logic | ALU tính từ thanh ghi/hằng | Thanh ghi đích, đôi khi cờ trạng thái |
| LOAD | Tính địa chỉ, đọc dữ liệu | Thanh ghi đích |
| STORE | Tính địa chỉ, gửi dữ liệu ghi | Bộ nhớ |
| So sánh | Tính quan hệ giữa toán hạng | Cờ/trạng thái điều kiện hoặc thanh ghi đích |
| Branch | Đánh giá điều kiện và chọn địa chỉ | PC |
| Jump/call/return | Thay đổi luồng điều khiển | PC, có thể link register/stack |
| System/trap | Chuyển chế độ hoặc yêu cầu dịch vụ | Trạng thái đặc quyền, PC, ngữ cảnh |

### 7.1. Giai đoạn execute và writeback

Một sơ đồ sâu hơn đôi khi tách:

~~~text
Fetch → Decode → Execute → Memory access → Writeback
~~~

Với `LOAD`, địa chỉ được tính ở execute, dữ liệu được nhận ở memory stage, rồi thanh ghi đích được cập nhật ở writeback. Với `ADD`, kết quả ALU được ghi vào thanh ghi đích. Với `STORE`, dữ liệu được ghi vào bộ nhớ hoặc đưa vào cơ chế lưu đệm ghi, không có ghi vào thanh ghi đích theo cách tải thông thường.

**Không hiểu sơ đồ năm pha là quy tắc vật lý của mọi CPU.** Những pha này là cách **chia trách nhiệm** trong nhiều kiến trúc giáo khoa. Một CPU không pipeline có thể kết hợp các bước; một CPU out-of-order có nhiều giai đoạn và cơ chế commit khác.

### 7.2. Phép cộng minh họa

Nếu trước lệnh:

~~~text
R2 = 7
R3 = 5
R1 = 0
PC = 0x0100
~~~

và `InstructionMemory[0x0100] = ADD R1,R2,R3`, sau lệnh theo mô hình:

~~~text
R1 = 12
R2 = 7
R3 = 5
PC = 0x0104
~~~

Lệnh **không được phép tự thay R2 hoặc R3** trong máy giả lập theo hợp đồng. Đây là một ví dụ về **bất biến khung** (*frame condition*): những phần trạng thái không được chỉ định ghi phải giữ nguyên.

### 7.3. Nếu phép tính tràn số thì sao?

Với thanh ghi 32 bit, cộng hai giá trị có thể vượt miền biểu diễn. ISA thật quy định **kết quả modulo \(2^{32}\)**, cờ tràn, trap hoặc những quy tắc khác tùy loại lệnh. **Không tự giả định** CPU luôn tính được số nguyên không giới hạn như Python. Trong ví dụ cơ bản, ta cố ý chọn số nhỏ **không tràn**; phần sau sẽ phân tích thêm kết quả có dấu và cờ trạng thái.

## 8. Truy vết đầy đủ: tăng một biến trong bộ nhớ

Giả sử cần tăng biến lưu ở ô nhớ `0x0200` từ **41** thành **42**. Chúng ta có bốn lệnh giả lập:

~~~asm
; Mỗi dòng là một lệnh 4 byte trong mô hình bài học.
0x0100: LOAD  R1, [0x0200]
0x0104: ADDI  R1, R1, #1
0x0108: STORE [0x0200], R1
0x010C: HALT
~~~

Trước khi chạy:

~~~text
PC = 0x0100
R1 = 0
M32[0x0200] = 41
halted = false
~~~

### 8.1. Lệnh thứ nhất: LOAD

**Fetch:** lấy mã lệnh `LOAD R1,[0x0200]` từ vị trí `0x0100`, chuyển PC tuần tự thành `0x0104`.

**Decode:** nhận diện thao tác **LOAD 32 bit**, thanh ghi đích `R1`, địa chỉ dữ liệu `0x0200`.

**Execute/memory:** đọc giá trị **41** từ dữ liệu tại `0x0200`.

**Writeback:** `R1 ← 41`.

Trạng thái sau lệnh:

~~~text
PC = 0x0104
R1 = 41
M32[0x0200] = 41
~~~

Điểm cần thấy: LOAD **không sửa dữ liệu trong bộ nhớ**; nó chỉ chuyển giá trị sang thanh ghi theo hợp đồng.

### 8.2. Lệnh thứ hai: ADDI

**Fetch:** lệnh ở `0x0104`; PC tuần tự thành `0x0108`.

**Decode:** nhận diện cộng hằng số `#1` vào `R1`, ghi lại vào `R1`.

**Execute:** ALU tính `41 + 1 = 42`.

**Writeback:** `R1 ← 42`.

Trạng thái:

~~~text
PC = 0x0108
R1 = 42
M32[0x0200] = 41
~~~

**R1 đã đổi nhưng biến trong bộ nhớ vẫn là 41**. Nếu chương trình kết thúc ngay lúc này, giá trị tại `0x0200` chưa được thay bằng 42 theo mô hình đang dùng.

### 8.3. Lệnh thứ ba: STORE

**Fetch:** lệnh ở `0x0108`; PC tuần tự thành `0x010C`.

**Decode:** đây là một phép **STORE**, đọc giá trị từ thanh ghi nguồn `R1`, địa chỉ đích `0x0200`.

**Execute/memory:** yêu cầu ghi từ **42** vào `M32[0x0200]`.

Trạng thái:

~~~text
PC = 0x010C
R1 = 42
M32[0x0200] = 42
~~~

Trong mô hình tuần tự, STORE đã **cập nhật dữ liệu kiến trúc** khi lệnh hoàn tất. CPU thật có thể dùng **store buffer** và chỉ làm cho ghi nhìn thấy ở các thành phần khác theo quy tắc nhất quán bộ nhớ của kiến trúc; không nên đồng nhất phép gán trong mô hình với việc byte đã đến DRAM ngay lập tức.

### 8.4. Lệnh thứ tư: HALT

**Fetch:** nhận `HALT` ở `0x010C`; theo quy tắc cập nhật tuần tự, PC tạm thành `0x0110`.

**Decode/execute:** đặt `halted=true`.

CPU giả lập **không fetch lệnh tiếp**. `HALT` ở đây là thao tác riêng của máy mô hình, không đồng nghĩa với API kết thúc tiến trình của một hệ điều hành thật.

### 8.5. Bảng truy vết tổng hợp

| Bước | PC trước fetch | Lệnh | PC sau lệnh | R1 sau lệnh | M32[0x0200] sau lệnh |
|---:|---|---|---|---:|---:|
| Ban đầu | `0x0100` | — | `0x0100` | 0 | 41 |
| 1 | `0x0100` | LOAD | `0x0104` | 41 | 41 |
| 2 | `0x0104` | ADDI | `0x0108` | 42 | 41 |
| 3 | `0x0108` | STORE | `0x010C` | 42 | 42 |
| 4 | `0x010C` | HALT | `0x0110`, dừng | 42 | 42 |

**Bất biến cần kiểm tra:** PC thay đổi theo quy tắc lệnh; các lệnh không có ghi bộ nhớ thì `M32[0x0200]` không thay đổi; sau STORE, giá trị bộ nhớ bằng nguồn R1 đã được ghi.

## 9. Rẽ nhánh: PC không luôn đi tới lệnh kế tiếp

Chương trình thực tế cần `if`, vòng lặp và lời gọi hàm. Tất cả đều liên hệ với khả năng **thay đổi luồng điều khiển** của CPU.

### 9.1. Nhảy không điều kiện

~~~asm
0x0100: JMP 0x0140
0x0104: ADDI R1, R1, #1
...
0x0140: HALT
~~~

Sau khi fetch `JMP` từ `0x0100`, PC tuần tự có thể tạm thành `0x0104`. Execute của `JMP` chọn **đích `0x0140`**, vì vậy lệnh ở `0x0104` **không được thực hiện** trong luồng tuần tự của mô hình này.

### 9.2. Nhảy có điều kiện

~~~asm
BNEZ R1, 0x0104
~~~

Theo hợp đồng:

\[
PC_{\text{after}}=
\begin{cases}
0x0104,&R1\ne0,\\
PC_{\text{before}}+4,&R1=0.
\end{cases}
\]

Trong ví dụ, `BNEZ` kiểm tra trực tiếp R1. ISA khác có thể rẽ nhánh dựa trên **cờ Z/N/C/V**, giá trị thanh ghi hoặc một kết quả so sánh, nên không nên cho rằng mọi bộ xử lý đều có đúng lệnh `BNEZ`.

### 9.3. Nhảy khác vòng lặp ở cấp ngôn ngữ nguồn

Một vòng `while x > 0` ở cấp nguồn phải được chuyển thành các bước như:

1. Kiểm tra điều kiện.
2. Nếu điều kiện sai, nhảy qua thân vòng lặp.
3. Nếu đúng, chạy thân vòng lặp.
4. Nhảy trở lại phần kiểm tra.

Một ISA có thể không có một opcode `WHILE`; compiler dựng cấu trúc điều khiển từ **so sánh, rẽ nhánh và các lệnh khác**.

## 10. Truy vết vòng lặp: đếm xuống từ hai về không

Khởi tạo dữ liệu `M32[0x0200]=2`, chạy:

~~~asm
0x0100: LOAD  R1, [0x0200]
0x0104: SUBI  R1, R1, #1
0x0108: STORE [0x0200], R1
0x010C: BNEZ  R1, 0x0104
0x0110: HALT
~~~

Ta phân tích bằng bảng trạng thái:

| Lượt lệnh | PC lấy lệnh | Lệnh | R1 sau lệnh | M32[0x0200] | PC sau lệnh |
|---:|---|---|---:|---:|---|
| 1 | `0x0100` | LOAD | 2 | 2 | `0x0104` |
| 2 | `0x0104` | SUBI | 1 | 2 | `0x0108` |
| 3 | `0x0108` | STORE | 1 | 1 | `0x010C` |
| 4 | `0x010C` | BNEZ | 1 | 1 | **`0x0104`** |
| 5 | `0x0104` | SUBI | 0 | 1 | `0x0108` |
| 6 | `0x0108` | STORE | 0 | 0 | `0x010C` |
| 7 | `0x010C` | BNEZ | 0 | 0 | **`0x0110`** |
| 8 | `0x0110` | HALT | 0 | 0 | Dừng |

### 10.1. Vì sao vòng lặp dừng?

Ta bắt đầu với R1=2 sau LOAD. Mỗi lần đi qua SUBI, giá trị R1 giảm **đúng 1**. Khi R1 vẫn khác 0, BNEZ quay lại SUBI. Khi R1 bằng 0, BNEZ không lấy nhánh, PC chuyển đến HALT.

Một **đại lượng tiến triển** cho dữ liệu ví dụ là giá trị nguyên không âm của R1 tại đầu mỗi vòng lặp. Nó giảm từ 2 xuống 1, rồi 0, nên vòng dừng sau **2 lần trừ**.

**Không tổng quát hóa thiếu điều kiện:** nếu bắt đầu bằng số âm và vẫn trừ 1, hoặc nếu số học tràn theo kiểu vòng modulo, quá trình có thể khác. Mã mẫu chỉ minh họa bộ đếm **dương ban đầu và không tràn**.

### 10.2. Chỉ số vòng lặp khác số lệnh đã thực hiện

Ở đây **hai vòng giảm** tương ứng **6 lần thực hiện** ba lệnh `SUBI`–`STORE`–`BNEZ`, cộng một LOAD ban đầu và một HALT ở cuối, tổng **8 lệnh kiến trúc**.

Nếu CPU thật chạy nhiều lệnh trong pipeline, số **lệnh hoàn tất** vẫn phải được phân biệt với số **chu kỳ xung nhịp** và số **vi thao tác**.

### 10.3. Điều kiện vòng lặp được mã hóa bằng rẽ nhánh

Trong ngôn ngữ cấp cao:

~~~python
x = 2
while x != 0:
    x -= 1
~~~

Ta có một ý tưởng điều khiển tương ứng, nhưng **không khẳng định** compiler Python tạo đúng năm lệnh máy ở trên. Python sử dụng runtime, kiểu số và ngữ nghĩa biến riêng; bảng lệnh là **một sơ đồ tương tự về luồng điều khiển**, không phải output biên dịch của Python.

## 11. Bộ đếm chương trình, lời gọi hàm và ngăn xếp

Một lời gọi hàm cần thực hiện thêm công việc so với nhảy thông thường: CPU hoặc quy ước gọi hàm phải biết **quay lại đâu** sau khi hàm kết thúc.

~~~text
MAIN:
  ... đặt đối số ...
  CALL function
  ... tiếp tục ở địa chỉ trở về ...

FUNCTION:
  ... tính kết quả ...
  RET
~~~

### 11.1. Địa chỉ trở về

Một số ISA dùng **link register** để lưu địa chỉ trở về khi gọi; một số khác đẩy địa chỉ trở về lên **stack** hoặc dùng quy tắc liên quan. `CALL` thường vừa lưu thông tin cần để quay lại, vừa chọn PC của hàm. `RET` lấy địa chỉ trở về theo quy ước và thay đổi PC.

### 11.2. Stack frame

Chương trình thực tế có thể dùng **stack pointer** và các vùng nhớ để giữ:

- Biến cục bộ chưa đặt được trong thanh ghi.
- Một số thanh ghi cần được bảo toàn qua lời gọi.
- Địa chỉ trả về hoặc dữ liệu hỗ trợ nó.
- Đối số bổ sung và vùng tạm theo ABI.

Cách tổ chức cụ thể phụ thuộc **ISA**, **ABI** (*Application Binary Interface*) và compiler, không phải phần bắt buộc của từng CPU. Việc gọi hàm đệ quy có thể tạo nhiều khung stack đồng thời.

### 11.3. Phân biệt ba địa chỉ

| Địa chỉ | Mục đích |
|---|---|
| PC hiện tại | Nơi lấy lệnh |
| Địa chỉ hàm | Nơi CALL chuyển điều khiển tới |
| Địa chỉ trở về | Nơi RET sẽ chuyển lại sau hàm |

Nếu một chương trình gặp lỗi **stack overflow**, đó thường không phải vì PC không biết tăng; có thể vì quá nhiều khung lời gọi hoặc dùng stack vượt giới hạn.

## 12. Cờ điều kiện, so sánh và biểu diễn số

Máy giả lập của bài dùng `BNEZ R1,target` nên không cần cờ riêng. Trong các ISA khác, một lệnh như `CMP` hoặc phép trừ có thể tạo **cờ trạng thái** được lệnh nhảy sau dùng.

Các cờ thường gặp trong một số kiến trúc:

| Cờ | Ý nghĩa khái niệm | Điều cần phân biệt |
|---|---|---|
| **Z (Zero)** | Kết quả bằng 0 | Không đồng nghĩa “hai toán hạng bằng nhau” trừ khi lệnh so sánh tạo ra cờ tương ứng |
| **N/S (Negative/Sign)** | Bit dấu/kết quả âm theo quy ước | Chỉ đúng khi xem theo biểu diễn dấu của ISA |
| **C (Carry)** | Carry/borrow trong phép toán không dấu theo quy tắc ISA | Không đồng nhất với signed overflow |
| **V/O (Overflow)** | Tràn số học có dấu | Khác việc bit carry ra ngoài |

### 12.1. Tràn số có dấu và không dấu

Với 8 bit để dễ minh họa:

~~~text
0111 1111 = 127 (signed 8-bit)
0000 0001 =   1
------------------
1000 0000 = -128 nếu diễn giải two's complement
~~~

Trong biểu diễn 8-bit có dấu dạng **bù hai**, 127+1 toán học bằng 128 nhưng 128 **không biểu diễn được**; chuỗi bit kết quả `1000 0000` biểu diễn −128. Đây là **tràn có dấu**, không đơn thuần là một phép cộng số nguyên toán học.

### 12.2. Carry không có nghĩa overflow có dấu

Ví dụ cũng với 8 bit:

~~~text
1111 1111 (unsigned 255)
0000 0001 (unsigned   1)
-------------------------
1 0000 0000   (bit carry ra ngoài)
~~~

Nếu chỉ giữ 8 bit thấp, kết quả là 0 và có carry. Nhưng trong **signed two's complement**, cùng bit đầu là −1; \(-1+1=0\) **không tràn có dấu**. Do vậy logic nhảy khi “lớn hơn/nhỏ hơn” phải xét **so sánh có dấu hay không dấu** và các cờ theo ISA.

### 12.3. Không phải mọi ISA đều có cờ điều kiện chung

Một số kiến trúc dùng phép so sánh ghi vào thanh ghi rồi rẽ nhánh dựa trên thanh ghi; một số có flags; một số hỗ trợ cả hai. Đừng dùng mô hình x86 flags để suy ra quy tắc bắt buộc của một ISA khác.

## 13. LOAD, STORE, địa chỉ và cách biểu diễn dữ liệu

Lệnh LOAD/STORE kết nối các thanh ghi nhanh với dữ liệu ở bộ nhớ có địa chỉ. **Địa chỉ** là một giá trị dùng để chọn vùng nhớ, không phải bản thân giá trị được lưu trong vùng ấy.

~~~text
R1 = 0x0200               ← một giá trị trông giống địa chỉ
M32[0x0200] = 41          ← dữ liệu tại địa chỉ đó
~~~

Lệnh `LOAD R2,[0x0200]` sẽ làm **R2=41**, chứ không nhất thiết là `0x0200`.

### 13.1. Byte addressing và word size

Trong nhiều ISA hiện đại, địa chỉ được tính theo **byte**. Nếu mỗi từ là 32 bit = 4 byte, các lần tải từ 32 bit ở địa chỉ `0x0200`, `0x0204` có thể chọn hai vùng dữ liệu khác nhau gồm 4 byte. **Không nên mặc định** một địa chỉ trỏ tới đúng một “ô số nguyên” ở mọi kiến trúc.

### 13.2. Endianness

Giả sử giá trị 32 bit `0x12345678` được lưu bắt đầu ở `0x0200`:

| Địa chỉ | Little-endian | Big-endian |
|---|---|---|
| `0x0200` | `78` | `12` |
| `0x0201` | `56` | `34` |
| `0x0202` | `34` | `56` |
| `0x0203` | `12` | `78` |

Đây là thứ tự **các byte của một giá trị nhiều byte**, không phải quy tắc đổi thứ tự **các bit trong từng byte**. Khi LOAD một từ theo đúng quy tắc endianness của CPU, giá trị thanh ghi vẫn có thể là `0x12345678`.

### 13.3. Căn chỉnh (alignment)

Một số ISA yêu cầu hoặc ưu tiên dữ liệu 32 bit bắt đầu ở địa chỉ chia hết cho 4. Địa chỉ `0x0200` thỏa căn chỉnh 4 byte, còn `0x0201` không. Với lệnh tải/lưu không căn chỉnh, kiến trúc có thể:

- Cho phép nhưng chậm hơn trong vài tình huống.
- Xử lý bằng nhiều truy cập nội bộ.
- Phát sinh ngoại lệ căn chỉnh.

Không có một quy tắc giống nhau cho mọi CPU và mọi loại lệnh.

### 13.4. Memory-mapped I/O

Trong một số hệ thống, địa chỉ nhất định ánh xạ tới **thanh ghi của thiết bị** thay vì RAM thông thường. Lệnh LOAD/STORE tới đó có thể **đọc trạng thái thiết bị hoặc phát lệnh điều khiển**. Điều này giải thích vì sao **không thể xem mọi truy cập bộ nhớ là phép tính thuần không có tác dụng bên ngoài**.

Thiết bị có thể yêu cầu **thứ tự truy cập**, độ rộng và barrier riêng; không được dùng các quy tắc tối ưu RAM bình thường một cách tùy ý lên vùng MMIO.

## 14. Mô phỏng chu trình lệnh bằng Python: hiểu trạng thái thay vì đoán

Ta có thể mô phỏng **ngữ nghĩa kiến trúc** của CPU giả lập bằng Python. Chương trình dưới đây **không phải trình mô phỏng tín hiệu mạch**, không giải mã byte mã máy thật. Nó lưu các lệnh đã được giải mã thành **tuple**, rồi mô phỏng trạng thái `PC`, thanh ghi và dữ liệu.

### 14.1. Trạng thái máy

~~~python
from dataclasses import dataclass, field


@dataclass
class Machine:
    pc: int = 0x0100
    registers: dict[str, int] = field(
        default_factory=lambda: {f"R{i}": 0 for i in range(8)}
    )
    memory32: dict[int, int] = field(default_factory=dict)
    halted: bool = False


Instruction = tuple
Program = dict[int, Instruction]
~~~

Các thanh ghi giả lập ở đây được chứa bằng **số nguyên Python**, nhưng ta đặt **tiền điều kiện bài học**: mọi phép toán dùng các giá trị trong miền signed 32 bit và không tràn. Nếu cần mô phỏng chính xác phần cứng 32 bit, phải bổ sung quy tắc **mask, chuyển dấu, xử lý tràn và ngoại lệ**.

### 14.2. Một hàm thực hiện một bước lệnh

~~~python
def step(machine: Machine, program: Program) -> None:
    """Một bước lệnh theo hợp đồng của máy giả lập trong bài."""
    if machine.halted:
        return

    old_pc = machine.pc
    if old_pc not in program:
        raise ValueError(f"No instruction at PC=0x{old_pc:04x}")

    # FETCH + PC tuần tự
    instruction = program[old_pc]
    machine.pc = old_pc + 4

    # DECODE
    op = instruction[0]
    r = machine.registers
    m = machine.memory32

    # EXECUTE
    if op == "LI":
        _, dst, immediate = instruction
        r[dst] = immediate

    elif op == "LOAD":
        _, dst, address = instruction
        r[dst] = m[address]

    elif op == "STORE":
        _, address, src = instruction
        m[address] = r[src]

    elif op == "ADD":
        _, dst, left, right = instruction
        r[dst] = r[left] + r[right]

    elif op == "ADDI":
        _, dst, src, immediate = instruction
        r[dst] = r[src] + immediate

    elif op == "SUBI":
        _, dst, src, immediate = instruction
        r[dst] = r[src] - immediate

    elif op == "JMP":
        _, target = instruction
        machine.pc = target

    elif op == "BNEZ":
        _, src, target = instruction
        if r[src] != 0:
            machine.pc = target

    elif op == "HALT":
        machine.halted = True

    else:
        raise ValueError(f"Unknown operation: {op}")
~~~

Ý nghĩa của các đoạn mã:

- **Fetch:** dùng PC làm khóa tìm lệnh trong `program`.
- **Cập nhật tuần tự:** đặt `machine.pc = old_pc + 4` theo quy tắc ISA giả lập.
- **Decode:** đọc `op = instruction[0]` để chọn nhánh xử lý.
- **Execute:** thực hiện đúng phép đổi trạng thái đã định nghĩa.
- **Branch:** ghi đè PC khi điều kiện thành công.
- **HALT:** ngừng vòng thực thi.

Để tập trung vào chu trình lệnh, mã chưa kiểm tra đầy đủ **số phần tử tuple**, thanh ghi hợp lệ, quyền bộ nhớ, địa chỉ căn chỉnh, lỗi tải/lưu, tràn 32 bit hay giao diện I/O. Với `LOAD` từ địa chỉ chưa có trong `memory32`, Python sẽ ném `KeyError`, không phải page fault đúng theo một ISA thật.

### 14.3. Chạy chương trình tăng biến

~~~python
increment_program: Program = {
    0x0100: ("LOAD", "R1", 0x0200),
    0x0104: ("ADDI", "R1", "R1", 1),
    0x0108: ("STORE", 0x0200, "R1"),
    0x010C: ("HALT",),
}

machine = Machine(memory32={0x0200: 41})

for _ in range(4):
    step(machine, increment_program)

assert machine.registers["R1"] == 42
assert machine.memory32[0x0200] == 42
assert machine.halted is True
assert machine.pc == 0x0110
~~~

Các `assert` là **kỳ vọng minh họa**, không phải báo cáo đã chạy mã trong quá trình biên soạn bài. Để tự kiểm tra, hãy chép định nghĩa `Machine`, `step` và chương trình cùng vào một tệp Python rồi chạy trong môi trường phù hợp.

### 14.4. Vòng lặp có nhảy

~~~python
countdown_program: Program = {
    0x0100: ("LOAD", "R1", 0x0200),
    0x0104: ("SUBI", "R1", "R1", 1),
    0x0108: ("STORE", 0x0200, "R1"),
    0x010C: ("BNEZ", "R1", 0x0104),
    0x0110: ("HALT",),
}

machine = Machine(memory32={0x0200: 2})
steps = 0

while not machine.halted and steps < 20:
    step(machine, countdown_program)
    steps += 1

assert machine.halted
assert steps == 8
assert machine.memory32[0x0200] == 0
~~~

Giới hạn `steps < 20` cho phép **phát hiện vòng lặp không dừng trong bài minh họa**. Việc dùng giới hạn bước như thế là một kỹ thuật thực dụng trong mô phỏng và kiểm thử đầu vào không tin cậy, dù không chứng minh một chương trình bất kỳ sẽ dừng.

### 14.5. Mô phỏng giá trị lệnh khác mô phỏng CPU thật

Đây là **interpreter của ISA giả lập**: cấu trúc `tuple` đã đóng vai trò lệnh được giải mã. Một trình mô phỏng CPU chạy mã máy thật sẽ phải:

1. Đọc **byte lệnh** từ vùng nhớ lệnh.
2. Xác định **độ dài và mã hóa bit** theo ISA.
3. Giải mã các trường opcode/thanh ghi/immediate.
4. Áp dụng **kích thước toán hạng, overflow, privilege, exceptions**.
5. Thực hiện các cơ chế hệ nhớ, I/O, đồng hồ và ngắt ở mức chi tiết phù hợp mục tiêu.

Nếu chỉ cần kiểm tra kết quả chương trình theo ISA, mô hình trạng thái như trên có thể hữu ích. Nếu cần kiểm tra **timing, pipeline hoặc cache**, phải bổ sung mô hình vi kiến trúc; bộ mô phỏng trên **không dự đoán số chu kỳ của CPU vật lý**.

## 15. Chu trình lệnh khác chu kỳ xung nhịp

**Chu trình lệnh** nói về công việc cần hoàn tất để xử lý một lệnh theo mô hình. **Chu kỳ xung nhịp** (*clock cycle*) là một khoảng thời gian của tín hiệu đồng hồ đồng bộ trong phần cứng.

Hai khái niệm **không đồng nhất**:

- CPU đơn giản có thể cần **nhiều chu kỳ** để hoàn tất một lệnh.
- CPU có pipeline có thể **hoàn tất nhiều lệnh trong những chu kỳ liên tiếp** sau khi pipeline được lấp đầy.
- CPU superscalar có thể hoàn tất **nhiều lệnh trong cùng một chu kỳ** trong điều kiện thích hợp.
- Một lệnh chờ bộ nhớ có thể mất nhiều chu kỳ hơn một phép cộng thanh ghi.

### 15.1. Tần số xung nhịp

Nếu một bộ xử lý chạy ở tần số \(f\) chu kỳ/giây, thời gian trung bình của **một chu kỳ đồng hồ** ở tần số đó là:

\[
T_{\text{clock}}=\frac{1}{f}.
\]

Ví dụ, nếu \(f=2\,\text{GHz}\), một chu kỳ lý tưởng dài:

\[
\frac{1}{2\times10^9}\ \text{giây}=0{,}5\ \text{ns}.
\]

Nhưng điều này **không nói rằng mỗi lệnh chỉ mất 0,5 ns**: một lệnh có thể trải qua nhiều chu kỳ, nhiều lệnh chồng lấp và thời gian còn phụ thuộc chờ bộ nhớ.

### 15.2. CPI và công thức thời gian CPU

**CPI** (*cycles per instruction*) là số chu kỳ CPU trung bình cho một lệnh kiến trúc hoàn tất trong một phép đo cụ thể. Mô hình đơn giản:

\[
\boxed{
CPU\ Time
\approx
Instruction\ Count\times CPI\times Clock\ Period
}
\]

hay:

\[
CPU\ Time
\approx
\frac{Instruction\ Count\times CPI}{Clock\ Frequency}.
\]

Ở đây cần nêu phạm vi đo (một lõi, một luồng công việc, tần số có biến thiên không) và biết rằng CPI bị ảnh hưởng bởi pipeline, chờ cache, nhánh, phụ thuộc và nhiều yếu tố khác.

### 15.3. Ví dụ so sánh không nên dựa riêng GHz

Giả sử hai máy chạy cùng chương trình có **100 triệu lệnh kiến trúc** trong mô hình so sánh:

| Máy | Tần số | CPI trung bình | Chu kỳ ước tính | Thời gian ước tính |
|---|---:|---:|---:|---:|
| A | 2 GHz | 1 | 100 triệu | 0,05 giây |
| B | 3 GHz | 2 | 200 triệu | khoảng 0,0667 giây |

Dù B có **xung nhịp cao hơn**, phép đo giả lập cho thấy A hoàn tất sớm hơn trong tình huống này. Đây là **ví dụ công thức**, không phải số đo của hai CPU cụ thể. ISA khác nhau cũng có thể có **instruction count khác nhau** cho cùng công việc cấp cao.

### 15.4. Latency và throughput

**Độ trễ** (*latency*) của một lệnh/tác vụ là khoảng thời gian từ khi bắt đầu tới khi có kết quả cần thiết. **Thông lượng** (*throughput*) là số công việc được hoàn tất trên một đơn vị thời gian.

Một pipeline có thể **tăng thông lượng** mà không giảm độ trễ của từng lệnh; trong vài thiết kế, một lệnh còn phải đi qua nhiều tầng hơn. Vì vậy không đồng nhất “CPU chạy nhiều lệnh trên một chu kỳ” với “mỗi lệnh mất dưới một chu kỳ từ đầu đến cuối”.

## 16. Pipeline: nhiều lệnh cùng tiến qua các khâu

Hình dung một dây chuyền: khi công đoạn A hoàn tất bước của sản phẩm 1, nó có thể bắt đầu sản phẩm 2 trong khi sản phẩm 1 chuyển sang công đoạn B.

Đối với CPU, một pipeline 5 khâu **giáo khoa** có thể là:

| Ký hiệu | Khâu | Công việc điển hình |
|---|---|---|
| **IF** | Instruction Fetch | Lấy lệnh |
| **ID** | Instruction Decode/Register Read | Giải mã và đọc thanh ghi |
| **EX** | Execute | Thực hiện ALU/tính địa chỉ |
| **MEM** | Memory | Đọc/ghi dữ liệu nếu cần |
| **WB** | Writeback | Ghi kết quả thanh ghi nếu cần |

### 16.1. Ba lệnh độc lập trên pipeline lý tưởng

Giả sử ba lệnh **độc lập dữ liệu**, mỗi khâu mất một chu kỳ, pipeline không có stall:

~~~asm
I1: ADD R1, R2, R3
I2: ADD R4, R5, R6
I3: ADD R7, R0, R2
~~~

Chỉ để minh họa lịch pipeline, ta giả định R0 là thanh ghi thông thường của máy giả lập (không cố định bằng 0). Bảng lịch:

| Chu kỳ | IF | ID | EX | MEM | WB |
|---:|---|---|---|---|---|
| 1 | I1 | — | — | — | — |
| 2 | I2 | I1 | — | — | — |
| 3 | I3 | I2 | I1 | — | — |
| 4 | — | I3 | I2 | I1 | — |
| 5 | — | — | I3 | I2 | I1 |
| 6 | — | — | — | I3 | I2 |
| 7 | — | — | — | — | I3 |

Trong mô hình lý tưởng này, 3 lệnh đi qua 5 khâu trong **7 chu kỳ**, tức \((5+3-1)\). Sau khi pipeline đầy, có thể **hoàn tất trung bình một lệnh mỗi chu kỳ** nếu liên tục có lệnh sẵn sàng, dù từng lệnh vẫn đi qua 5 khâu.

### 16.2. Công thức lý tưởng cho N lệnh

Nếu pipeline có k khâu, mỗi khâu một chu kỳ và không stall:

\[
\boxed{Cycles_{\text{ideal}}=k+N-1.}
\]

Với N lớn, CPI trung bình tiến gần 1. Nhưng nếu có hazard, cache miss, nhánh dự đoán sai hay các độ trễ khác, số chu kỳ thực **lớn hơn** mô hình lý tưởng.

### 16.3. Pipeline không làm một lệnh biến thành năm lệnh

Lệnh `ADD` vẫn là **một lệnh kiến trúc**. IF, ID, EX, MEM, WB chỉ là **các pha xử lý** của nó. Không được cộng số khâu pipeline vào **instruction count** như thể chương trình có thêm lệnh máy mới.

## 17. Hazards: khi pipeline không thể tiến hoàn toàn lý tưởng

**Hazard** là tình huống khiến các lệnh trong pipeline không thể đi theo lịch lý tưởng nếu muốn giữ tính đúng của chương trình.

### 17.1. Data hazard: lệnh sau cần dữ liệu của lệnh trước

~~~asm
ADD  R1, R2, R3
SUBI R4, R1, #1
~~~

Lệnh thứ hai cần **giá trị R1 mới** do lệnh thứ nhất tạo. Nếu nó đọc **R1 cũ** trước khi kết quả mới sẵn sàng, chương trình sai.

Đây là phụ thuộc **read-after-write** (**RAW**, đọc sau ghi). Các cách xử lý:

- **Forwarding/bypassing:** chuyển kết quả trực tiếp từ khâu tạo sang khâu cần dùng, không chờ tới khi giá trị đã đi qua đường ghi thanh ghi bình thường.
- **Stall/bubble:** tạm ngừng lệnh phụ thuộc một hoặc nhiều chu kỳ.
- **Lập lịch lệnh:** compiler/CPU sắp xếp các lệnh độc lập xen vào khi được phép.

### 17.2. Load-use hazard

~~~asm
LOAD R1, [0x0200]
ADD  R4, R1, R5
~~~

Kết quả của LOAD thường chỉ sẵn sàng sau **truy cập dữ liệu**, muộn hơn kết quả ALU thông thường. Ngay cả pipeline có forwarding cũng có thể cần **một hoặc nhiều bubble** nếu ADD đến sớm hơn dữ liệu LOAD có thể cung cấp.

Không có số bubble cố định cho mọi CPU; phụ thuộc cách thiết kế pipeline và cache.

### 17.3. Control hazard: chưa biết PC tiếp theo

~~~asm
BNEZ R1, target
ADD  R2, R3, R4
~~~

Khi pipeline đang fetch lệnh `ADD` tuần tự, bộ xử lý có thể chưa biết `BNEZ` **có lấy nhánh hay không**. Nếu nhánh được lấy, `ADD` sau đó có thể không thuộc luồng đúng.

Phương án:

- **Đợi** điều kiện nhánh được giải quyết.
- **Dự đoán nhánh** và fetch theo đường dự đoán.
- Nếu đoán sai, **hủy các lệnh sai đường** và phục hồi trạng thái phù hợp.

### 17.4. Structural hazard: tranh chấp tài nguyên

Nếu hai khâu cùng cần một phần cứng chỉ phục vụ được một yêu cầu trong chu kỳ, một khâu phải đợi. Ví dụ CPU giáo khoa có **một cổng nhớ dùng chung** cho fetch lệnh và LOAD dữ liệu có thể xảy ra xung đột.

Thiết kế nhiều cổng hoặc cache lệnh/dữ liệu riêng có thể giảm kiểu hazard này, nhưng đó là **lựa chọn vi kiến trúc** và chi phí phần cứng.

### 17.5. WAR và WAW

Trên CPU có thực hiện lệch thứ tự, còn cần xử lý:

- **WAR** (*write-after-read*): lệnh sau ghi vào nơi mà lệnh trước vẫn phải đọc.
- **WAW** (*write-after-write*): hai lệnh ghi cùng đích, phải giữ đúng thứ tự kết quả kiến trúc.

**Đổi tên thanh ghi** (*register renaming*) có thể loại bỏ nhiều phụ thuộc **giả** WAR/WAW giữa các lệnh sử dụng cùng tên thanh ghi kiến trúc, trong khi phụ thuộc dữ liệu thật RAW vẫn phải được bảo đảm. Các quan hệ tương tự trên bộ nhớ đòi hỏi theo dõi địa chỉ và thứ tự truy cập riêng.

## 18. CPU hiện đại: thực thi lệch thứ tự và ghi nhận theo thứ tự

CPU hiệu năng cao có thể có **nhiều bộ giải mã, nhiều đơn vị thực thi, hàng đợi lệnh và bộ lập lịch**. Các lệnh độc lập có thể bắt đầu hoặc hoàn thành phần tính toán theo **thứ tự khác thứ tự chương trình**, miễn là bộ xử lý bảo đảm **ngữ nghĩa quan sát được của ISA** theo mô hình bộ nhớ và ngoại lệ đã quy định.

### 18.1. Vì sao có lợi?

Giả sử:

~~~asm
I1: LOAD R1, [slow_address]
I2: ADD  R4, R5, R6
I3: ADD  R7, R1, R4
~~~

Nếu I1 phải chờ dữ liệu từ cache thấp hơn hoặc DRAM, I2 **không phụ thuộc I1** có thể được thực hiện trước khi LOAD hoàn thành. I3 phụ thuộc cả R1 từ I1 và R4 từ I2, nên phải chờ các toán hạng tương ứng.

Một CPU chỉ chạy nghiêm ngặt từng lệnh có thể để ALU rỗi trong lúc I1 chờ nhớ. CPU có **out-of-order execution** tìm công việc độc lập để tận dụng tài nguyên.

### 18.2. Thực hiện và “retire” không giống nhau

Nhiều CPU out-of-order giữ các kết quả đã tính trong bộ đệm nội bộ, sau đó **retire/commit** các lệnh theo một thứ tự được kiểm soát để bảo đảm trạng thái kiến trúc và ngoại lệ phù hợp.

~~~text
Thứ tự chương trình: I1, I2, I3

Tính toán nội bộ:
    I2 có thể hoàn thành sớm
    I1 hoàn thành khi dữ liệu tới
    I3 hoàn thành sau khi có các phụ thuộc

Ghi nhận kiến trúc:
    tuân thủ cơ chế commit/retirement của CPU
~~~

Không thể suy rằng “I2 hoàn thành sớm” nghĩa là chương trình đang quan sát được mọi hiệu ứng của I2 **trước** I1 trong mọi bối cảnh. Phải phân biệt **trạng thái đầu cơ/nội bộ** với **trạng thái kiến trúc đã commit**.

### 18.3. Branch prediction và speculative execution

Để tránh dừng fetch chờ điều kiện rẽ nhánh, CPU có thể **dự đoán** đích và bắt đầu xử lý lệnh theo đường dự đoán.

- Nếu dự đoán đúng, CPU tiết kiệm thời gian chờ.
- Nếu dự đoán sai, CPU cần **hủy tác động kiến trúc** của các lệnh sai đường và quay về đường đúng.

Tuy nhiên, công việc đầu cơ có thể tác động đến **trạng thái vi kiến trúc** như cache hoặc bộ dự đoán, ngay cả khi không commit kết quả kiến trúc. Đây là nguồn gốc khái niệm của một số **kênh rò rỉ vi kiến trúc**; không nên mặc định “hủy lệnh đầu cơ” đồng nghĩa **mọi dấu vết vật lý đều biến mất**.

### 18.4. Precise exceptions

Một mục tiêu của nhiều thiết kế CPU là hỗ trợ **ngoại lệ chính xác** (*precise exceptions*): khi báo một ngoại lệ kiến trúc, trạng thái có thể được hiểu như các lệnh trước điểm ngoại lệ đã hoàn tất theo thứ tự thích hợp, còn các lệnh sau chưa có hiệu ứng kiến trúc không được phép.

Những cơ chế như **reorder buffer** giúp hiện thực hành vi này. Nhưng chi tiết chính xác của ngoại lệ, ngắt và trạng thái commit khác nhau tùy CPU; không có một cấu trúc reorder buffer bắt buộc cho mọi kiến trúc.

### 18.5. Vì sao mô hình ba bước vẫn có giá trị?

Ngay cả khi phần cứng giải mã song song và thực thi lệch thứ tự, người lập trình vẫn cần hiểu:

1. **Lệnh kiến trúc nào** đang được nói tới?
2. **Toán hạng** của lệnh là gì?
3. **Kết quả kiến trúc** mà lệnh phải tạo là gì?
4. **Điều kiện nào** làm nó đổi PC hoặc phát sinh ngoại lệ?

Fetch–decode–execute là một cách mô tả **ý nghĩa của lệnh**, còn pipeline/out-of-order giải thích **cách phần cứng tối ưu việc hiện thực nhiều lệnh**.

## 19. Cache và MMU: vì sao địa chỉ trong lệnh chưa phải vị trí DRAM

Một chương trình có thể sử dụng địa chỉ ảo như `0x0200`, nhưng CPU hiện đại trong hệ điều hành có bộ nhớ ảo thường phải:

1. Xem địa chỉ có thuộc không gian ảo hợp lệ của tiến trình không.
2. **Dịch địa chỉ ảo sang địa chỉ vật lý** theo cơ chế MMU và bảng trang.
3. Kiểm tra quyền truy cập thích hợp.
4. Tìm dữ liệu qua **cache** hoặc bộ nhớ bên dưới.

Sơ đồ:

~~~text
Lệnh LOAD từ địa chỉ ảo
          |
          v
      Address generation
          |
          v
   MMU / TLB / page tables
          |
          v
  Địa chỉ vật lý + kiểm tra quyền
          |
          v
    Cache L1 → L2 → L3 (nếu có) → RAM
          |
          v
       Giá trị đọc được
          |
          v
        Thanh ghi đích
~~~

Thứ tự chi tiết của **dịch địa chỉ, tra TLB và tra cache** khác nhau giữa các vi kiến trúc; một số bước có thể diễn ra song song. Sơ đồ trên minh họa **các trách nhiệm**, không phải lịch tín hiệu cố định.

### 19.1. Cache là gì?

Cache giữ **bản sao dữ liệu** gần CPU hơn để giảm độ trễ trung bình so với việc mỗi lần đều truy cập DRAM. Tùy thiết kế có thể có:

- **L1 instruction cache** cho lấy lệnh.
- **L1 data cache** cho tải/lưu dữ liệu.
- Những tầng **L2/L3** được chia sẻ hoặc riêng theo lõi.

Lấy lệnh từ cache **vẫn là fetch**, vì mục đích của thao tác không thay đổi. Bộ xử lý không nhất thiết đọc lại DRAM khi cùng một vòng lặp thực hiện nhiều lần.

### 19.2. Cache hit và cache miss

- **Hit:** dữ liệu/lệnh cần dùng đã có ở mức cache đang tra.
- **Miss:** phải tìm ở mức khác, có thể gây trì hoãn đáng kể.

Độ trễ một LOAD có thể lớn hơn nhiều phép cộng ALU vì **địa chỉ không có trong cache**. Vì vậy, chỉ nhìn số lượng phép cộng không đủ dự đoán thời gian chương trình có nhiều truy cập bộ nhớ.

### 19.3. TLB và bảng trang

**TLB** (*Translation Lookaside Buffer*) lưu những bản dịch địa chỉ ảo–vật lý thường được sử dụng. Khi TLB không có bản dịch, phần cứng hoặc phần mềm theo kiến trúc có thể thực hiện **page-table walk** hay cơ chế khác để tìm ánh xạ.

**TLB miss không đồng nghĩa page fault.** Có thể TLB miss nhưng bảng trang vẫn có ánh xạ hợp lệ, chỉ cần nạp bản dịch. Page fault có thể xảy ra khi truy cập địa chỉ chưa được ánh xạ phù hợp, trang chưa hiện diện hoặc gặp điều kiện bảo vệ khác theo hệ thống.

### 19.4. Quyền thực thi khác quyền đọc/ghi

Các ánh xạ bộ nhớ có thể quy định những quyền như **read**, **write**, **execute**, kết hợp với chế độ user/kernel. Một trang có dữ liệu đọc được chưa chắc **được phép thực thi như mã lệnh**. Điều này hỗ trợ các cơ chế bảo vệ, ví dụ **NX/XD** trong các nền tảng phù hợp.

**Không mặc định** mọi CPU đều có chính xác cùng định dạng trang/quyền; đó là đặc tính ISA/OS.

### 19.5. Code và data có thể có yêu cầu đồng bộ riêng

Nếu chương trình tự sửa byte mã lệnh rồi muốn thực thi các byte mới, trên một số kiến trúc cần thực hiện các **bước đồng bộ cache lệnh, cache dữ liệu và luồng lệnh** theo quy tắc kiến trúc. Việc STORE vào vùng nhớ không nhất thiết làm một pipeline đã fetch trước đó tự động thấy ngay lệnh mới trong mọi CPU.

Đó là lý do các trình biên dịch JIT hoặc runtime tạo mã máy phải tuân thủ giao thức **phát hành mã mới** thích hợp, chứ không chỉ ghi vài byte rồi nhảy vào chúng.

## 20. Ngoại lệ, ngắt và lời gọi hệ thống: khi chu trình lệnh bị chuyển hướng

Mô hình “PC tăng đều hoặc rẽ nhánh” chưa đủ cho một máy có hệ điều hành và thiết bị. CPU có thể chuyển sang một **trình xử lý** do ngoại lệ hoặc ngắt.

### 20.1. Ngoại lệ đồng bộ

**Ngoại lệ đồng bộ** thường liên hệ trực tiếp với **lệnh đang được thực hiện** hoặc địa chỉ nó truy cập:

- Lệnh không hợp lệ (*illegal instruction*).
- Truy cập bộ nhớ không hợp lệ hoặc sai quyền.
- Chia cho 0 trên những ISA/lệnh phát sinh trap.
- Vi phạm căn chỉnh theo quy tắc kiến trúc.
- Lệnh `syscall/trap` có chủ đích để vào chế độ đặc quyền.

Ví dụ CPU phát hiện một LOAD truy cập trang chưa sẵn sàng. Tùy hệ thống, nó có thể phát sinh **page fault**; kernel kiểm tra điều kiện và có thể **nạp trang rồi thử lại lệnh**, hoặc gửi tín hiệu/lỗi tới tiến trình nếu truy cập không hợp lệ.

### 20.2. Ngắt bất đồng bộ

**Ngắt phần cứng** thường xuất phát từ một sự kiện bên ngoài luồng lệnh, chẳng hạn:

- Bộ hẹn giờ báo hết khoảng thời gian.
- Thiết bị lưu trữ hoàn thành yêu cầu.
- Bộ điều khiển mạng có thông tin mới.

CPU cần chuyển sang một địa chỉ xử lý theo **cơ chế ngắt**, lưu trạng thái cần thiết và sau đó có thể trở lại chương trình đang chạy.

**Sự phân biệt hữu ích:** ngoại lệ do lệnh và ngắt do sự kiện không phụ thuộc trực tiếp vào lệnh có thể cần cách xử lý/điểm báo khác nhau. Một số kiến trúc dùng thuật ngữ và phân nhóm riêng, nên không nên áp dụng một tên gọi cho mọi hệ thống.

### 20.3. Sơ đồ xử lý sự kiện

~~~text
Chương trình người dùng đang thực hiện
              |
              | ngoại lệ/ngắt/syscall
              v
      Lưu trạng thái cần thiết
              |
              v
       Chuyển sang handler
       (thường trong kernel)
              |
              +--> xử lý page fault
              +--> hoàn tất I/O
              +--> lập lịch
              +--> xử lý syscall
              |
              v
      Khôi phục trạng thái phù hợp
              |
              v
       Trở về chương trình hoặc
       chuyển sang tiến trình khác
~~~

Đây là sơ đồ trách nhiệm. Thực tế CPU có thể lưu **một số trạng thái tự động**, còn kernel phải lưu tiếp các thanh ghi theo ABI/hợp đồng kiến trúc; không nhất thiết toàn bộ trạng thái được phần cứng đẩy lên stack một lần.

### 20.4. Syscall và lệnh đặc quyền

Một chương trình user-mode không nên tự ý thao tác với mọi thiết bị hoặc bảng trang. Nó yêu cầu dịch vụ hệ điều hành qua **system call**, thường được kích hoạt bằng một chỉ dẫn ISA được quy định hoặc cơ chế trap.

Ví dụ yêu cầu đọc file:

~~~text
Ứng dụng: read(file_descriptor, buffer, size)
        |
        v
Thư viện/runtime chuẩn bị tham số theo ABI
        |
        v
Lệnh syscall/trap chuyển vào kernel
        |
        v
Kernel kiểm tra quyền, thực hiện thao tác I/O
        |
        v
Trở về ứng dụng với kết quả hoặc lỗi
~~~

Mã C `read(...)` không phải một **lệnh máy duy nhất tên READ**. Nó có thể gọi thư viện chuẩn và cuối cùng sử dụng cơ chế syscall thích hợp cho OS/ISA.

### 20.5. Lệnh lỗi có bị tính là đã hoàn tất?

Khi một lệnh gây **ngoại lệ chính xác**, hệ thống thường có quy tắc xác định lệnh cần **thử lại**, **bỏ qua** hay **chấm dứt tiến trình**. Không nên tự tăng PC trước rồi cho rằng mọi ngoại lệ đều tiếp tục ở địa chỉ `PC+4`; PC được lưu/phục hồi có thể chỉ về **lệnh lỗi hoặc địa chỉ tiếp theo**, tùy loại ngoại lệ và kiến trúc.

Vì vậy, bảng truy vết cơ bản cố tình **không đưa ngoại lệ vào**; khi phân tích CPU/OS thật phải dựa trên **quy tắc exception của ISA**.

## 21. Tiến trình, luồng và chuyển ngữ cảnh: nhiều chương trình chia sẻ CPU

Một CPU có thể chuyển giữa nhiều **luồng thực thi** (*threads*) mà mỗi luồng có trạng thái:

- Vị trí lệnh hiện tại hoặc vị trí sẽ tiếp tục (**PC/instruction pointer**).
- Giá trị các thanh ghi cần giữ qua lập lịch.
- Stack pointer và dữ liệu ngữ cảnh khác.
- Trạng thái quyền/không gian địa chỉ liên quan.

### 21.1. Context switch

**Chuyển ngữ cảnh** là quá trình lưu trạng thái của luồng/tiến trình hiện tại và khôi phục trạng thái của một luồng/tiến trình khác để CPU tiếp tục thực thi luồng mới.

~~~text
Thread A: PC_A, registers_A, stack_A
                |
                | timer interrupt / blocking / scheduling
                v
          Scheduler quyết định
                |
                v
Thread B: PC_B, registers_B, stack_B
~~~

Khi CPU quay lại A, nó cần khôi phục đủ trạng thái để các lệnh A tiếp tục **như được thực thi theo hợp đồng của hệ điều hành**, ngoại trừ những tương tác được phép với môi trường và các luồng khác.

### 21.2. CPU không tự “đọc hai file chương trình cùng một PC”

Mỗi luồng thực thi có **ngữ cảnh PC riêng theo logic**, dù một lõi CPU vật lý tại một thời điểm có thể sử dụng những thanh ghi phần cứng cụ thể để chạy một luồng. Sau context switch, PC trên phần cứng được gán từ **ngữ cảnh luồng mới**.

Một số CPU hỗ trợ **simultaneous multithreading** với nhiều ngữ cảnh phần cứng cùng tồn tại; điều này khác việc OS thay luồng trên một ngữ cảnh phần cứng duy nhất. Không nên giả định một dạng cho mọi máy.

### 21.3. Chi phí chuyển ngữ cảnh

Chuyển ngữ cảnh có thể tốn thời gian do lưu/khôi phục thanh ghi, thay đổi trạng thái địa chỉ, ảnh hưởng cache/TLB và công việc lập lịch. Đó là lý do không thể tính hiệu năng thực chỉ bằng “số phép cộng và nhảy” của một tiến trình trong môi trường đa nhiệm.

### 21.4. Từ bộ xử lý tới concurrency

Hai luồng cùng thực hiện:

~~~text
LOAD counter
ADDI counter, 1
STORE counter
~~~

không tự biến ba thao tác thành **một phép tăng nguyên tử**. Nếu cả hai luồng đọc cùng giá trị cũ trước khi STORE, một lần tăng có thể bị mất. Cần **synchronization/atomic operations/transactions** theo môi trường.

Đây là liên hệ quan trọng giữa **chu trình lệnh** và những lỗi đồng thời: mỗi lệnh có thể đúng riêng lẻ, nhưng **chuỗi đọc–sửa–ghi** chưa chắc nguyên tử.

## 22. Thứ tự bộ nhớ và lệnh nguyên tử: giới hạn của suy luận tuần tự

Khi có nhiều lõi, những phép LOAD/STORE từ các luồng khác nhau có thể được nhìn thấy theo thứ tự chịu ảnh hưởng của **memory consistency model**, compiler, cache coherence và cơ chế đồng bộ.

### 22.1. Tính đúng tuần tự và tính đúng đồng thời

Trong máy giả lập một luồng:

~~~text
R1 ← M[0x0200]
R1 ← R1 + 1
M[0x0200] ← R1
~~~

ta có thể chứng minh với giá trị đầu 41 thì giá trị cuối là 42. Với **hai luồng** chạy cùng chuỗi, không thể kết luận giá trị cuối là 43 chỉ từ phép tính cục bộ; cần xét **lịch xen kẽ** và quy tắc đồng bộ.

### 22.2. Atomic read-modify-write

ISA và runtime có thể cung cấp cơ chế như:

- Lệnh **atomic fetch-and-add** hoặc dạng đọc–sửa–ghi khác.
- **Compare-and-swap** theo hợp đồng kiến trúc.
- **Load-linked/store-conditional** trên một số kiến trúc.
- Khóa mutex hoặc giao dịch ở tầng phần mềm.

Những cơ chế này cho phép xây giao thức cập nhật đúng trong điều kiện đồng thời, nhưng phải dùng đúng **thứ tự bộ nhớ, phạm vi đồng bộ và quyền truy cập**. Việc thấy một lệnh `ADD` là nguyên tử ở cấp thanh ghi **không chứng minh** phép tăng biến trong RAM giữa nhiều lõi là nguyên tử.

### 22.3. Compiler cũng có thể biến đổi thứ tự

Compiler tối ưu dựa trên **ngữ nghĩa ngôn ngữ** và quy tắc bộ nhớ của nó. Khi chương trình không có sự phụ thuộc quan sát hợp lệ, compiler có thể sắp xếp lại phép tính/tải/lưu. CPU cũng có thể thực hiện lệch thứ tự. Ngôn ngữ và ISA định nghĩa **những hành vi quan sát nào phải được bảo toàn**.

Trong C/C++ hoặc những ngôn ngữ có mô hình bộ nhớ chính thức, cần dùng **atomic types** hoặc cơ chế đồng bộ theo chuẩn để giao tiếp an toàn giữa luồng. Chỉ gắn ý nghĩ “CPU chạy lệnh theo dòng” lên mọi đoạn mã nguồn là không đủ.

## 23. Điều khiển cứng, microcode và vi thao tác

Một ISA có thể có những lệnh tương đối đơn giản hoặc phức tạp. Khối điều khiển CPU cần biến thông tin giải mã thành các **tín hiệu/micro-operations** (*µops*) điều khiển đường dữ liệu.

### 23.1. Hardwired control

Với **điều khiển mạch cứng** (*hardwired control*), logic tổ hợp và trạng thái tuần tự được thiết kế để tạo những tín hiệu cần thiết. Ví dụ lệnh ADD có thể khiến:

~~~text
Chọn R2 làm đầu vào A của ALU
Chọn R3 làm đầu vào B của ALU
Chọn phép ADD của ALU
Cho phép ghi kết quả vào R1
~~~

Đây là mô tả logic, không phải danh sách tín hiệu chuẩn cho mọi chip.

### 23.2. Microcode

Một số CPU dùng **microcode** để phối hợp một chuỗi vi thao tác cho một số lệnh/điều kiện. Việc này có thể giúp hiện thực những lệnh phức tạp hoặc cập nhật một số hành vi trong giới hạn thiết kế.

**Không nhầm microcode với mã máy của ứng dụng:** ứng dụng gửi **lệnh ISA**; microcode nếu có là một cơ chế **nội bộ của CPU** để hiện thực lệnh ấy, không phải các dòng assembly mà người dùng bình thường biên dịch từ chương trình C.

### 23.3. Một lệnh máy có thể thành nhiều µops

Một số vi kiến trúc dịch một lệnh ISA phức tạp thành **nhiều µops nội bộ**; có những lệnh khác có thể dùng ít hoặc có cơ chế gộp nhất định. Vì vậy:

\[
\text{số lệnh ISA}\ne\text{số µops}\ne\text{số xung clock}.
\]

Đếm `Instruction Count` cần biết đang đếm **lệnh kiến trúc hoàn tất**, **uops nội bộ** hay **lệnh nguồn**. Những đại lượng này phục vụ phân tích khác nhau.

### 23.4. Kiến trúc CISC/RISC không quyết định một cách máy móc hiệu năng

Những thuật ngữ như **CISC** và **RISC** mô tả các triết lý thiết kế ISA lịch sử, nhưng CPU hiện đại có nhiều kỹ thuật chung: pipeline, cache, µops, dự đoán nhánh, thực thi ngoài thứ tự. Không thể suy đơn giản rằng “lệnh càng ít thì chương trình luôn nhanh hơn” hoặc “mỗi lệnh RISC luôn đúng một chu kỳ”.

## 24. Từ mã nguồn tới tiến trình được CPU thực thi

Một dòng chương trình có thể đi qua nhiều bước trước khi CPU fetch được lệnh máy tương ứng:

~~~text
Mã nguồn
    |
    v
Compiler / assembler (nếu sử dụng)
    |
    v
Mã đối tượng, các lệnh và dữ liệu đã mã hóa
    |
    v
Linker / loader / runtime thích hợp
    |
    v
Không gian địa chỉ tiến trình
    +-- vùng mã có thể thực thi
    +-- vùng dữ liệu
    +-- stack
    +-- heap (nếu có)
    |
    v
OS tạo trạng thái thực thi ban đầu
    (entry point, stack, arguments, ...)
    |
    v
Scheduler cấp lượt chạy trên CPU
    |
    v
CPU bắt đầu fetch từ PC ban đầu
~~~

Các bước và trách nhiệm cụ thể thay đổi theo **hệ điều hành, dạng file thực thi, ABI và ngôn ngữ**. Với chương trình được thông dịch, CPU chạy **runtime** và runtime xử lý mã của ngôn ngữ nguồn, thay vì loader đưa trực tiếp mã nguồn vào PC làm lệnh máy.

### 24.1. Compiler, assembler và linker làm gì?

- **Compiler** chuyển mã nguồn cấp cao thành một biểu diễn thấp hơn, có thể tới mã máy hoặc mã trung gian.
- **Assembler** chuyển các câu lệnh assembly sang mã máy và thông tin đối tượng phù hợp.
- **Linker** kết hợp các phần mã/dữ liệu và giải quyết những tham chiếu cần liên kết, theo mô hình của nền tảng.
- **Loader** chuẩn bị ánh xạ, dữ liệu và điểm vào thực thi, phối hợp với OS/runtime.

Không phải mọi chương trình đều trải qua **một chuỗi công cụ giống hệt**. Một JIT compiler có thể tạo mã máy khi chương trình đang chạy; một interpreter có thể trực tiếp đánh giá bytecode.

### 24.2. Entry point không nhất thiết là `main`

Trong nhiều môi trường C/C++, `main` là điểm bắt đầu theo góc nhìn **chương trình nguồn**. Nhưng CPU có thể thực thi **mã khởi động runtime** ở một entry point khác trước khi lời gọi `main` xảy ra. Runtime có thể thiết lập thư viện, môi trường, bộ nhớ và những cơ chế khác.

Điều tương tự xảy ra với các ngôn ngữ có VM: điểm vào của **tiến trình hệ điều hành** khác với điểm vào của **chương trình ứng dụng** bên trong runtime.

### 24.3. CPU biết file nằm đâu không?

Sau khi loader đã chuẩn bị các ánh xạ hợp lệ, CPU fetch **byte lệnh từ không gian địa chỉ** theo cơ chế ISA/MMU. CPU không nhất thiết biết đường dẫn kiểu `C:\app.exe` hoặc `/usr/bin/app`; quản lý file, quyền và ánh xạ là trách nhiệm của OS/loader.

### 24.4. Kết thúc chương trình

Trên máy giả lập của bài, `HALT` dừng toàn bộ máy. Trong ứng dụng user-mode trên hệ điều hành đa nhiệm, một chương trình thường **trả về từ entry point** hoặc **yêu cầu dịch vụ thoát tiến trình** thay vì dùng một lệnh CPU có quyền dừng cả hệ thống.

Nói “lệnh HALT là cách kết thúc mọi chương trình” là sai khi chuyển từ **máy giáo khoa** sang **hệ điều hành đa nhiệm thật**.

## 25. Quan sát thực thi bằng debugger và instruction trace

Một debugger có thể hỗ trợ:

- Xem **instruction pointer/PC** tại thời điểm tạm dừng.
- Đọc các **thanh ghi** và biểu diễn giá trị của chúng.
- Xem **disassembly**: lệnh máy được trình bày dưới dạng mnemonic.
- Đặt **breakpoint** để dừng ở địa chỉ lệnh hoặc vị trí nguồn.
- **Step** từng lệnh hoặc từng dòng nguồn theo khả năng công cụ.
- Xem **stack** và các frame lời gọi.
- Theo dõi vùng nhớ và điều kiện khiến nhánh được lấy.

### 25.1. Instruction stepping và source stepping

**Step một lệnh máy** thường tiến qua một chỉ dẫn kiến trúc trong chế độ gỡ lỗi phù hợp. **Step một dòng nguồn** có thể tiến qua **nhiều lệnh máy** hoặc ít hơn cách người học mong đợi, vì một dòng nguồn có thể được biên dịch thành nhiều lệnh, tối ưu hóa, inline hoặc bị loại bỏ.

Ví dụ:

~~~c
int x = a + b;
~~~

Compiler có thể giữ cả ba giá trị trong thanh ghi; có thể tối ưu nếu kết quả không được dùng; hoặc cần nhiều thao tác nếu dữ liệu nằm trong bộ nhớ. Không nên mong đợi luôn có đúng một lệnh `ADD` và một `STORE` cho dòng trên.

### 25.2. Thực hiện trace thủ công theo mẫu

Khi phải đọc một đoạn assembly ngắn, hãy lập bảng:

| PC trước | Lệnh | Thanh ghi đọc | Địa chỉ dữ liệu đọc/ghi | Điều kiện nhánh | Thay đổi | PC sau |
|---|---|---|---|---|---|---|
| `0x0100` | LOAD R1,[addr] | — | Đọc `addr` | — | R1 nhận giá trị | `0x0104` |
| `0x0104` | ADDI R1,R1,#1 | R1 | — | — | R1 tăng 1 | `0x0108` |
| `0x0108` | BNEZ R1,target | R1 | — | R1 khác 0? | Chọn PC | `target` hoặc `0x010C` |

**Quy tắc vàng:** ở mỗi hàng, tính trên **trạng thái đầu vào của lệnh đó** rồi mới ghi trạng thái sau; đừng dùng **giá trị R1 của một lệnh chưa chạy** để quyết định nhánh hiện tại.

### 25.3. Breakpoint có thể ảnh hưởng việc quan sát

Debugger thật đôi khi dùng các kỹ thuật như **thay lệnh tạm thời bằng trap**, breakpoint phần cứng hoặc điều khiển qua OS. Việc debug có thể làm thay đổi thời điểm, lịch luồng và hành vi của những lỗi liên quan timing. **Trace có ích nhưng không bảo đảm tái hiện mọi race condition**.

### 25.4. Khi có tối ưu hóa compiler

Đừng quá tin rằng tất cả biến nguồn đều có **một vị trí bộ nhớ cố định**. Compiler có thể giữ biến trong thanh ghi, chia miền sống, xóa biến không cần hoặc gộp tính toán. Debugger cố ánh xạ mã máy về mã nguồn thông qua thông tin debug, nhưng việc ánh xạ có thể không đơn giản.

## 26. Kiểm chứng chu trình lệnh như một hệ chuyển trạng thái

Chúng ta có thể mô tả một CPU nhỏ bằng những **quy tắc toán học** thay vì chỉ vẽ hộp.

Đặt trạng thái:

\[
S=(pc,\ regs,\ mem,\ halted)
\]

và \(\operatorname{instr}(pc)\) là lệnh tại địa chỉ pc. Trong mô hình không tràn, không ngoại lệ:

### 26.1. Quy tắc ADDI

Nếu:

\[
\operatorname{instr}(pc)=ADDI(dst,src,k),
\]

thì:

\[
\begin{aligned}
regs'[dst]&=regs[src]+k,\\
pc'&=pc+4,\\
mem'&=mem,\\
halted'&=halted.
\end{aligned}
\]

Các thanh ghi khác `dst` giữ nguyên. Nếu `dst=src`, vế phải dùng **giá trị cũ** `regs[src]`, rồi ghi kết quả mới; điều này tránh nhầm thứ tự trong một phép cập nhật.

### 26.2. Quy tắc LOAD

Nếu:

\[
\operatorname{instr}(pc)=LOAD(dst,address),
\]

thì:

\[
regs'[dst]=mem32[address],\qquad
pc'=pc+4.
\]

Bộ nhớ vẫn giữ nguyên. Với máy thật, cần thêm điều kiện **địa chỉ hợp lệ**, quyền truy cập và quy tắc đọc dữ liệu.

### 26.3. Quy tắc STORE

Nếu:

\[
\operatorname{instr}(pc)=STORE(address,src),
\]

thì:

\[
mem32'[address]=regs[src],\qquad pc'=pc+4,
\]

còn các thanh ghi không đổi. Dấu phẩy ở đây chỉ kết hợp hai hậu điều kiện, không có nghĩa địa chỉ đích đang chứa một lệnh máy.

### 26.4. Quy tắc BNEZ

\[
pc'=
\begin{cases}
target,&regs[src]\neq0,\\
pc+4,&regs[src]=0.
\end{cases}
\]

Các thanh ghi và vùng nhớ không đổi trong lệnh BNEZ của máy giả lập.

### 26.5. Bất biến khung

Khi chứng minh chương trình, chỉ tính **giá trị mới** chưa đủ; cần xác định các phần trạng thái **không đổi**.

Ví dụ:

~~~text
LOAD:     thay Rđích; không ghi dữ liệu nhớ
ADDI:     thay Rđích; không ghi dữ liệu nhớ
STORE:    thay một từ dữ liệu nhớ; không thay thanh ghi
BNEZ:     thay PC theo điều kiện; không thay R hoặc dữ liệu nhớ
~~~

Đây là **bất biến khung** giúp loại lỗi trong mô phỏng, như vô tình dùng `STORE` để ghi vào thanh ghi đích hoặc để lệnh ADDI làm thay đổi một địa chỉ dữ liệu ngoài phạm vi.

### 26.6. Điều kiện dừng và vòng lặp

Với ví dụ bộ đếm dương ở mục 10, nếu đầu vòng lặp \(R1=k>0\), sau SUBI ta có \(R1=k-1\). Khi k đạt 0, BNEZ không lấy nhánh.

Một **chứng minh tính dừng** cần:

1. Một đại lượng không âm trong miền xét.
2. Đại lượng giảm nghiêm ngặt sau mỗi vòng lặp lặp lại.
3. Không có tràn, ngoại lệ hoặc thao tác ngoài làm phá giả định.
4. Có điểm dừng khi đại lượng đạt giá trị cơ sở.

Khi chỉ quan sát **một trace đã chạy xong**, ta mới chứng minh cho trace đó; muốn bảo đảm mọi đầu vào trong một miền đều dừng phải có lập luận tổng quát.

## 27. Một kịch bản xuyên tầng: dịch vụ HTTP đếm số yêu cầu

Giả sử một web service nhận HTTP request và tăng một bộ đếm `requests_total`. Người lập trình viết:

~~~python
requests_total += 1
~~~

Một cách nhìn xuyên tầng:

| Tầng | Điều gì xảy ra? |
|---|---|
| **Ngôn ngữ nguồn** | Phép tăng một biến theo quy tắc Python |
| **Runtime/bytecode** | Interpreter hoặc mã JIT thực hiện những hoạt động tương ứng |
| **Lệnh máy** | CPU thực hiện các phép tải, tính toán, kiểm tra, ghi hoặc thao tác đặc thù |
| **Bộ nhớ** | Cache/MMU và hệ phân cấp nhớ quyết định nơi tìm dữ liệu |
| **Hệ điều hành** | Lập lịch luồng, cung cấp I/O mạng, xử lý ngắt/sự kiện |
| **Mạng** | Dữ liệu yêu cầu đi qua thiết bị/stack mạng tới ứng dụng |
| **Đồng thời** | Nhiều yêu cầu có thể làm biến đếm bị cập nhật đua |
| **Dữ liệu bền vững** | Nếu muốn lưu bộ đếm qua khởi động lại, cần storage/DB |

### 27.1. Thực thi đúng một lệnh không bảo đảm kết quả nghiệp vụ đúng

Nếu hai yêu cầu tới cùng lúc, việc tăng biến có thể:

1. Đọc giá trị cũ.
2. Tính giá trị mới.
3. Ghi lại.

Hai tiến trình/luồng có thể **đọc cùng giá trị cũ**, rồi lần cập nhật sau **ghi đè** lần trước. Tùy môi trường Python/runtime và cách truy cập dữ liệu, không thể suy rằng câu lệnh nguồn `+=` tạo một phép tăng **nguyên tử xuyên mọi môi trường**.

Giải pháp phụ thuộc phạm vi:

- Nếu chỉ có **một luồng**, mô hình tuần tự có thể đủ.
- Nếu có **nhiều luồng**, dùng đồng bộ hoặc atomic theo runtime.
- Nếu có **nhiều tiến trình**, khóa trong một tiến trình có thể không đủ.
- Nếu có **nhiều máy**, cần cơ chế cập nhật đúng trong kho dữ liệu phân tán hoặc dịch vụ đếm.

### 27.2. CPU và dữ liệu phân tán

Một thao tác `STORE` vào RAM ở máy A **không đồng nghĩa** dữ liệu đã đến RAM máy B hay CSDL. Giao tiếp mạng, ghi đĩa, replication, xác nhận giao dịch và cơ chế phục hồi nằm ở những tầng khác.

Biết chu trình CPU giúp hiểu những phép toán vật lý cơ bản; để chứng minh **một bộ đếm toàn hệ thống là chính xác**, cần thêm mô hình đồng thời, giao dịch và phân tán.

### 27.3. Một request không tương ứng một instruction cycle

HTTP request có thể đi qua nhiều hàm, nhiều syscall, nhiều tác vụ kernel và hàng triệu lệnh CPU. “Một request” là **đơn vị công việc ứng dụng**, không phải **một lệnh máy**. Do đó hiệu năng request cần đo cả CPU, I/O, độ trễ mạng, DB và tải đồng thời.

## 28. Những sai lầm thường gặp khi học chu trình CPU

| Nhầm lẫn | Vì sao sai/thiếu | Cách nghĩ đúng |
|---|---|---|
| “CPU chạy từng dòng code Python.” | CPU chạy lệnh máy; runtime thực thi ngữ nghĩa Python | Phân biệt mã nguồn/VM/ISA |
| “Instruction cycle luôn gồm đúng ba xung.” | Fetch/decode/execute là các **giai đoạn khái niệm** | Phân biệt clock và instruction |
| “PC đếm số lệnh đã chạy.” | PC thường lưu địa chỉ trong luồng lệnh | Theo dõi PC trước/sau fetch |
| “Sau mỗi lệnh PC tăng 1.” | Địa chỉ theo byte và độ dài lệnh thay đổi | Cần biết kích thước ISA và nhánh |
| “FETCH lệnh LOAD chính là đọc biến.” | Fetch lấy **mã lệnh**; execute của LOAD đọc **dữ liệu** | Tách I-fetch và data load |
| “IR là một thanh ghi lộ rõ trên mọi CPU.” | IR giáo khoa có thể được hiện thực bởi nhiều cấu trúc | Phân biệt mô hình chức năng và phần cứng |
| “Decode đã tính ra kết quả.” | Decode nhận diện thao tác/toán hạng | Execute và writeback mới cập nhật kết quả |
| “ADD luôn truy cập RAM.” | Phép cộng thanh ghi có thể dùng toán hạng trong register | Xem chế độ định địa chỉ |
| “STORE thay đổi thanh ghi đích.” | STORE chủ yếu ghi dữ liệu từ nguồn ra bộ nhớ | Phân biệt LOAD và STORE |
| “HALT là cách mọi ứng dụng user-mode kết thúc.” | Thường ứng dụng yêu cầu OS thoát tiến trình | Phân biệt máy giả lập và OS |
| “Mọi kiến trúc đều có cờ Z/N/C/V.” | Thiết kế nhánh và cờ khác nhau | Xem ISA cụ thể |
| “Carry luôn đồng nghĩa tràn có dấu.” | Signed overflow và unsigned carry khác nhau | Xác định dấu/kích thước |
| “PC tăng tuần tự nên không thể có vòng lặp.” | Branch/jump ghi đè PC | Trace điều kiện và đích |
| “Lệnh đã xong thì dữ liệu đã vào DRAM.” | Store buffer và cache có thể giữ dữ liệu | Phân biệt commit, visibility, persistence |
| “Xung nhịp lớn hơn chắc chắn chạy nhanh hơn.” | Instruction count, CPI, memory stalls khác nhau | Phân tích cả ba yếu tố |
| “Pipeline làm một lệnh chỉ mất một chu kỳ.” | Pipeline chủ yếu tăng thông lượng | Tách latency và throughput |
| “CPU có thể tự dùng R1 mới dù phụ thuộc chưa sẵn.” | Hazard cần forwarding/stall/scheduling | Theo dõi RAW/load-use |
| “Out-of-order phá mọi thứ tự chương trình.” | CPU vẫn phải giữ ngữ nghĩa kiến trúc | Phân biệt internal execute và retire |
| “Cache miss là page fault.” | Cache miss, TLB miss, page fault là sự kiện khác | Xem từng tầng bộ nhớ |
| “Địa chỉ trong chương trình luôn là địa chỉ RAM thật.” | OS thường dùng bộ nhớ ảo/MMU | Phân biệt virtual và physical |
| “Mọi lệnh lỗi chỉ tăng PC rồi tiếp tục.” | Exception handler và quy tắc restart khác nhau | Xem exception semantics |
| “Một phép tăng trong code là atomic cho mọi luồng.” | Có thể là chuỗi đọc–sửa–ghi | Dùng synchronization/atomic |
| “Đếm số lệnh máy bằng số dòng source.” | Compiler và runtime ánh xạ không 1–1 | Dùng disassembly/profiler đúng tầng |
| “CPU chỉ cần làm đúng là toàn ứng dụng đúng.” | Dữ liệu, OS, mạng, giao dịch còn gây lỗi | Kiểm chứng xuyên tầng |

### 28.1. Ca biên và lỗi cần thử khi mô phỏng CPU

**PC không tồn tại trong bảng lệnh:** máy giả lập nên báo lỗi có kiểm soát, không tự thực thi dữ liệu tùy ý.

**Lệnh không hỗ trợ:** phải có quy tắc báo lệnh không hợp lệ.

**Thanh ghi đích trùng nguồn:** `ADDI R1,R1,#1` dùng R1 cũ để tính, rồi cập nhật.

**LOAD địa chỉ chưa hợp lệ:** cần quy định lỗi bộ nhớ, không tự hiểu là số 0 nếu không có trong hợp đồng.

**PC rẽ nhánh tới địa chỉ không căn chỉnh:** phải có quy tắc ISA/CPU giả lập về địa chỉ lệnh hợp lệ.

**Vòng lặp không dừng:** bộ mô phỏng dùng ngân sách bước để tránh chạy vô hạn trong bài kiểm thử.

**Tràn số:** nếu muốn mô phỏng thanh ghi 32 bit thật, cần mask kết quả và xử lý signed/unsigned chính xác.

**Ngắt/ngoại lệ:** không được ép mọi sự kiện vào cách PC tăng tuần tự.

**Hành vi đồng thời:** bộ mô phỏng tuần tự không thể tự kiểm chứng mọi lịch xen kẽ của hai luồng.

## 29. Bài tập vận dụng: tự truy vết như một CPU

Hãy tự giải trước khi xem đáp án. Từ Bài 4 đến Bài 13, mặc định sử dụng **CPU giả lập của bài** với mỗi lệnh dài 4 byte, PC bắt đầu từ địa chỉ lệnh sắp fetch, LOAD/STORE 32 bit, `BNEZ` kiểm tra thanh ghi, không có ngoại lệ và không tràn số. Các bài ngoài phạm vi này sẽ nêu điều kiện riêng.

**Bài 1 — Nhận diện ba bước.** Giải thích ngắn gọn mục đích của FETCH, DECODE và EXECUTE. Trong mô hình năm khâu, hai khâu bổ sung thường được gọi là gì?

**Bài 2 — Mã nguồn và mã máy.** Vì sao CPU không thể trực tiếp coi dòng `total += 1` viết bằng Python như một instruction của một ISA phổ quát? Hãy nêu một đường đi từ Python tới lệnh CPU.

**Bài 3 — Các thành phần.** Nêu vai trò khác nhau của `PC`, `IR`, thanh ghi `R1`, `ALU`, `MAR` và `MDR`. Thành phần nào là khái niệm giáo khoa có thể không có dưới đúng tên đó trên CPU thật?

**Bài 4 — Địa chỉ tuần tự.** Một lệnh dài 4 byte nằm ở địa chỉ `0x010C`. Sau fetch và trong trường hợp không có rẽ nhánh, PC của lệnh tiếp theo là bao nhiêu?

**Bài 5 — Hai lần đọc khác nhau.** Với `0x0100: LOAD R1,[0x0200]`, tại sao fetch ở `0x0100` không có nghĩa CPU đã lấy giá trị của biến ở `0x0200`?

**Bài 6 — Decode.** Với `ADD R5,R2,R4`, hãy xác định opcode, nguồn 1, nguồn 2 và đích theo quy ước trong bài. Giả sử R2=6, R4=9, sau lệnh R5 bằng bao nhiêu?

**Bài 7 — Bảng trạng thái.** Trước `ADDI R1,R1,#3`: R1=5, R2=8, PC=`0x0100`. Hãy tính R1, R2 và PC sau lệnh. Điều gì xảy ra với bộ nhớ dữ liệu?

**Bài 8 — Tăng biến.** Ban đầu R1=0, `M32[0x0200]=17`. Chạy tuần tự:

~~~asm
0x0100: LOAD  R1, [0x0200]
0x0104: ADDI  R1, R1, #2
0x0108: STORE [0x0200], R1
0x010C: HALT
~~~

Hãy cho biết R1 và `M32[0x0200]` sau mỗi lệnh, cùng PC khi dừng.

**Bài 9 — Nhảy không điều kiện.** Đoạn mã:

~~~asm
0x0100: LI   R1, #1
0x0104: JMP  0x0110
0x0108: ADDI R1, R1, #100
0x010C: ADDI R1, R1, #1000
0x0110: ADDI R1, R1, #2
0x0114: HALT
~~~

Sau khi dừng, R1 bằng bao nhiêu? Những lệnh nào không được thực hiện?

**Bài 10 — Nhánh điều kiện.** Với `0x010C: BNEZ R3,0x0100`, nếu R3=0 thì PC sau lệnh là bao nhiêu? Nếu R3=7 thì PC là bao nhiêu?

**Bài 11 — Vòng đếm xuống ba lần.** Dùng đúng chương trình `LOAD→SUBI→STORE→BNEZ→HALT` ở mục 10 nhưng `M32[0x0200]=3` ban đầu. Sau cùng dữ liệu bằng bao nhiêu? Có bao nhiêu lần thực hiện SUBI? Tổng bao nhiêu **lệnh kiến trúc** được thực hiện kể cả HALT?

**Bài 12 — Chứng minh tính dừng.** Với chương trình Bài 11, nêu một đại lượng tiến triển và các điều kiện cần để kết luận vòng lặp dừng.

**Bài 13 — Bất biến khung.** Với `STORE [0x0200],R1`, ngoài việc cập nhật dữ liệu tại địa chỉ đích và PC tuần tự, chương trình giả lập có được làm thay đổi R1 hay không? Vì sao?

**Bài 14 — Chu kỳ và thời gian.** Một tác vụ được đo là **20 triệu lệnh kiến trúc**, CPI trung bình **1,5** trên CPU chạy đều ở **1,5 GHz** trong mô hình đơn giản. Ước lượng số chu kỳ và thời gian CPU.

**Bài 15 — Pipeline lý tưởng.** Với pipeline 5 khâu và 8 lệnh độc lập, không stall, mỗi khâu một chu kỳ, cần tối thiểu bao nhiêu chu kỳ để lệnh thứ tám hoàn tất theo công thức của bài?

**Bài 16 — Latency/throughput.** Một pipeline có thể hoàn tất trung bình một lệnh mỗi chu kỳ khi đã đầy. Điều đó có chứng minh mỗi lệnh chỉ mất một chu kỳ từ lúc bắt đầu fetch tới writeback không?

**Bài 17 — RAW hazard.** Xét:

~~~asm
ADD R1, R2, R3
ADD R4, R1, R5
~~~

Phụ thuộc dữ liệu nào tồn tại? Nêu hai cách một pipeline có thể xử lý.

**Bài 18 — Load-use.** Vì sao `LOAD R1,[addr]` rồi `ADD R2,R1,R3` thường tạo tình huống phải chờ hơn so với hai phép cộng độc lập?

**Bài 19 — Branch hazard.** CPU đang fetch `ADD` liền sau `BNEZ` nhưng chưa biết nhánh có được lấy. Khi dự đoán sai, nó cần làm gì với các lệnh ở đường dự đoán sai?

**Bài 20 — Signed overflow.** Tính phép cộng 8-bit `0x7F+0x01` nếu giữ 8 bit thấp. Giải thích vì sao kết quả được đọc thành số âm theo bù hai dù phép cộng toán học bằng 128.

**Bài 21 — Carry và overflow.** Với 8 bit, `0xFF+0x01` tạo bit carry ra ngoài hay không? Nếu diễn giải hai toán hạng là số có dấu \(-1\) và \(1\), phép cộng có tràn số có dấu hay không?

**Bài 22 — Endianness.** Lưu từ 32 bit `0x12345678` tại địa chỉ `0x0200`. Hãy liệt kê bốn byte ở địa chỉ tăng dần trong little-endian và big-endian.

**Bài 23 — Alignment.** Tại sao với một số ISA, LOAD 32 bit tại `0x0201` có thể khác đáng kể về chi phí hoặc tính hợp lệ so với LOAD tại `0x0200`?

**Bài 24 — Cache và TLB.** Phân biệt **cache miss**, **TLB miss** và **page fault**. TLB miss có nhất thiết dẫn tới page fault không?

**Bài 25 — Quyền bộ nhớ.** Một trang bộ nhớ được phép đọc nhưng không được phép thực thi. Khi CPU dùng PC để fetch lệnh ở trang ấy, điều gì có thể xảy ra trên hệ thống hỗ trợ quyền execute?

**Bài 26 — Interrupt và exception.** Cho ví dụ một ngoại lệ gắn với lệnh đang chạy và một ngắt liên quan sự kiện thiết bị. Tại sao không thể mặc định PC luôn trở về `PC+4`?

**Bài 27 — System call.** Trong ứng dụng bình thường, tại sao `read(fd,buffer,n)` cần cơ chế giao tiếp với kernel thay vì chỉ đọc bất kỳ vùng nhớ/thiết bị nào theo ý chương trình?

**Bài 28 — Context switch.** Nếu OS chuyển từ luồng A sang B rồi quay lại A, những phần trạng thái kiến trúc tối thiểu cần được bảo toàn để A tiếp tục đúng theo hợp đồng?

**Bài 29 — Đọc–sửa–ghi đồng thời.** Bộ đếm trong RAM ban đầu là 41. Hai luồng cùng làm `LOAD; ADDI #1; STORE` nhưng không đồng bộ. Hãy nêu một lịch xen kẽ khiến bộ đếm cuối cùng bằng **42**, không phải 43.

**Bài 30 — Out-of-order.** Trong ba lệnh, I1 là LOAD chậm, I2 là ADD độc lập, I3 dùng kết quả I1 và I2, tại sao CPU có thể làm I2 sớm? Điều này có nghĩa I2 luôn được nhìn thấy như đã commit trước I1 không?

**Bài 31 — Mô phỏng.** Trong mã Python mục 14, nếu PC trỏ tới địa chỉ không tồn tại trong `program`, hàm `step` làm gì? Vì sao kiểm tra ấy có ích?

**Bài 32 — Cấu trúc mô hình.** Tại sao mô phỏng bằng `tuple` như `("ADDI","R1","R1",1)` chưa phải mô phỏng fetch/decode byte mã máy thật?

**Bài 33 — Debugging.** Vì sao “step một dòng source” không luôn tương ứng một lần “step instruction”? Hãy nêu hai kỹ thuật tối ưu compiler khiến ánh xạ trở nên phức tạp.

**Bài 34 — Từ CPU tới ứng dụng.** Một dịch vụ HTTP xử lý yêu cầu chậm. Vì sao chỉ đếm số lệnh `ADD` trong mã của dịch vụ không đủ xác định nguyên nhân? Nêu ít nhất bốn tầng hoặc yếu tố khác.

**Bài 35 — Trace lỗi.** Một lệnh LOAD gây page fault do trang dữ liệu chưa có trong RAM nhưng ánh xạ có thể được hoàn thiện. Nếu kernel xử lý thành công, nó có thể làm gì để chương trình tiếp tục? Có được mặc định rằng lệnh LOAD đã hoàn thành trước fault không?

### Đáp án và lời giải

1. **FETCH** lấy lệnh cần xử lý từ vị trí do PC xác định; **DECODE** hiểu opcode, toán hạng và chế độ; **EXECUTE** thực hiện tác động theo ISA. Mô hình 5 khâu thường tách thêm **Memory access (MEM)** và **Writeback (WB)**.
2. Python là ngôn ngữ nguồn/runtime, không phải ISA chung của CPU. Một đường đi: mã Python → bytecode/cấu trúc runtime → trình thông dịch hoặc JIT → lệnh máy của runtime được CPU thực hiện. Chi tiết tùy triển khai.
3. **PC** định vị lệnh tiếp theo, **IR** là nơi giữ lệnh trong mô hình, **R1** chứa dữ liệu thanh ghi, **ALU** làm số học/logic, **MAR** chứa địa chỉ truy cập trong mô hình, **MDR** chứa dữ liệu truyền với nhớ. IR/MAR/MDR theo dạng một thanh ghi duy nhất là **mô hình chức năng**, không bắt buộc xuất hiện với đúng tên ở mọi CPU.
4. `0x010C + 4 = 0x0110`. Kích thước lệnh là **4 byte**, nên không tăng 1.
5. Fetch lấy **mã máy của LOAD tại `0x0100`**; sau decode, chính LOAD mới thực hiện **truy cập dữ liệu tại `0x0200`**. Đây là hai thao tác đọc với mục đích khác nhau.
6. Opcode **ADD**; nguồn **R2**, **R4**; đích **R5**. Theo quy ước `R5 ← 6+9 = 15`.
7. R1 mới **8**, R2 vẫn **8**, PC mới **`0x0104`**. ADDI không ghi dữ liệu nhớ theo hợp đồng. Việc R1 và R2 cùng bằng 8 không có nghĩa R2 đã bị ghi.
8. Sau LOAD: **R1=17, M=17, PC=0x0104**. Sau ADDI: **R1=19, M=17, PC=0x0108**. Sau STORE: **R1=19, M=19, PC=0x010C**. Sau HALT: giữ R1/M và **dừng với PC=0x0110** theo mô hình.
9. R1 nhận 1 từ LI, nhảy tới `0x0110`, rồi tăng 2 nên cuối cùng **R1=3**. Hai lệnh ở `0x0108` và `0x010C` **không được thực hiện** trên đường này.
10. Nếu R3=0, không lấy nhánh, PC **`0x0110`**. Nếu R3=7, lấy nhánh, PC **`0x0100`**.
11. Bộ nhớ cuối là **0**. SUBI thực hiện **3 lần**. Tổng lệnh: **1 LOAD + 3×(SUBI,STORE,BNEZ) + 1 HALT = 11 lệnh kiến trúc**.
12. Sau LOAD, R1=3 là số nguyên dương. Mỗi vòng giảm **1**; khi R1=0, BNEZ không nhảy. Điều kiện: dữ liệu đầu là số nguyên **không âm/dương**, không tràn, không có luồng khác sửa dữ liệu hay thanh ghi, lệnh và địa chỉ đúng.
13. **Không.** STORE đọc R1 làm toán hạng nguồn để ghi bộ nhớ; R1 giữ nguyên theo **bất biến khung**. PC chuyển tuần tự nếu không có sự kiện khác.
14. Chu kỳ \(20\text{ triệu}\times1{,}5=30\text{ triệu}\). Thời gian \(30\times10^6/(1{,}5\times10^9)=0{,}02\) giây, tức **20 ms**, theo giả định tần số/CPI cố định trong mô hình.
15. Với k=5 và N=8, số chu kỳ tối thiểu **\(5+8-1=12\)**, nếu hoàn toàn không stall và mỗi khâu một chu kỳ.
16. **Không.** Một lệnh vẫn đi qua các khâu, có thể mất 5 chu kỳ từ IF đến WB; **thông lượng** một lệnh/chu kỳ chỉ nói nhiều lệnh **chồng lấp**.
17. RAW trên **R1**: ADD thứ hai phải đọc giá trị R1 do ADD trước tạo. Có thể **forwarding/bypassing** hoặc **stall**, hoặc sắp xếp lệnh độc lập nếu hợp lệ.
18. Dữ liệu của LOAD chỉ sẵn sàng sau quá trình truy cập nhớ, có thể muộn hơn giá trị ALU. Lệnh ADD phụ thuộc R1 phải chờ dữ liệu hợp lệ; **load-use hazard** có thể cần bubble.
19. CPU phải **hủy hoặc vô hiệu tác động kiến trúc** của những lệnh sai đường, phục hồi đường fetch/PC đúng và tiếp tục. Dấu vết vi kiến trúc như cache có thể vẫn có tác động riêng.
20. Tổng bit 8 thấp là **`0x80` = `1000 0000`**. Theo bù hai 8 bit, nó biểu diễn **−128**, trong khi 127+1=128 vượt phạm vi signed 8-bit. Đây là **signed overflow**.
21. **Có carry** ra ngoài bit thứ tám, kết quả 8 bit thấp bằng 0. Với số có dấu, \(-1+1=0\) **không có signed overflow**.
22. Little-endian: **`78 56 34 12`** theo địa chỉ `0x0200..0x0203`. Big-endian: **`12 34 56 78`**.
23. `0x0200` chia hết cho 4, còn `0x0201` không. ISA/vi kiến trúc có thể cho phép LOAD không căn chỉnh với chi phí bổ sung hoặc phát sinh **alignment fault**.
24. **Cache miss:** dữ liệu/lệnh không có ở cache đang tra. **TLB miss:** chưa có bản dịch địa chỉ trong TLB. **Page fault:** ánh xạ/quyền/hiện diện trang tạo điều kiện ngoại lệ theo cơ chế OS/ISA. **TLB miss không bắt buộc có page fault**.
25. CPU có thể phát sinh **ngoại lệ bảo vệ thực thi**, ví dụ instruction fetch fault/NX violation, tùy ISA/OS. Quyền đọc không đồng nghĩa quyền execute.
26. Ngoại lệ: **LOAD truy cập trang chưa có hoặc sai quyền**. Ngắt: **timer hoặc thiết bị I/O**. Địa chỉ trở về tùy sự kiện, có thể cần **thử lại lệnh đang lỗi**, tiếp tục lệnh sau hoặc chuyển sang luồng khác; không tự chọn `PC+4`.
27. User-mode bị giới hạn quyền truy cập thiết bị/vùng nhớ đặc quyền. Lời gọi `read` qua thư viện/ABI và syscall cho phép kernel **kiểm tra quyền, quản lý file descriptor và I/O**.
28. Cần bảo toàn **PC/instruction pointer**, những **thanh ghi kiến trúc phải giữ**, **stack pointer**, trạng thái điều kiện/đặc quyền cần thiết và ngữ cảnh không gian địa chỉ theo hợp đồng. Chi tiết lưu do phần cứng/kernel/ABI cùng quy định.
29. Cả A và B **LOAD 41**, A tính 42, B cũng tính 42, A STORE 42, B STORE 42. Kết quả cuối **42**, mặc dù hai luồng đều thực hiện một phép tăng cục bộ. Cần atomic/synchronization để bảo vệ phép tăng logic.
30. I2 không phụ thuộc kết quả LOAD I1, nên đơn vị thực thi có thể xử lý I2 trong lúc I1 chờ dữ liệu. **Không**: tính toán nội bộ hoàn thành sớm không đồng nghĩa mọi hiệu ứng kiến trúc đã commit trước, vì CPU có cơ chế retirement/precise exceptions.
31. `step` kiểm tra `old_pc not in program` và ném **`ValueError`**. Việc này tránh âm thầm fetch “lệnh” không tồn tại và tạo cơ sở kiểm thử lỗi điều khiển.
32. `tuple` đã chứa opcode và toán hạng ở dạng Python, tức **đã giải mã về mặt cấu trúc**. Chưa có byte mã máy, bit opcode, chiều dài/định dạng bit, giải mã trường, quyền bộ nhớ hoặc timing.
33. Một dòng nguồn có thể tạo **nhiều lệnh máy**; compiler có thể **inline hàm**, **loại bỏ phép tính/biến không dùng**, **giữ giá trị trong thanh ghi**, **sắp xếp lại mã**. Vì vậy bước nguồn và bước lệnh không ánh xạ 1–1.
34. Cần xét **cache miss/DRAM**, **CPU pipeline/branch prediction**, **lập lịch OS**, **I/O mạng**, **truy vấn CSDL**, **khóa đồng thời**, **GC/runtime** và **tốc độ thiết bị**. Số ADD chỉ phản ánh một phần nhỏ của công việc.
35. Kernel có thể **nạp trang hoặc hoàn tất ánh xạ**, cập nhật trạng thái nhớ rồi **cho thử lại LOAD** theo quy tắc exception. Không được xem LOAD đã hoàn tất trước fault; cần biết chính xác các hiệu ứng kiến trúc được phép trước khi retry.

## 30. Checklist tự đánh giá

- [ ] Tôi mô tả được **fetch, decode, execute** và biết khi nào cần tách memory/writeback.
- [ ] Tôi phân biệt **ngôn ngữ nguồn**, **assembly**, **mã máy**, **ISA** và **vi kiến trúc**.
- [ ] Tôi nêu được vai trò của **PC, IR, ALU, tập thanh ghi, bộ điều khiển và bộ nhớ**.
- [ ] Tôi biết `MAR/MDR` là những **khái niệm mô hình bộ nhớ**, không bắt buộc có đúng tên ở mọi CPU.
- [ ] Tôi hiểu PC lưu **địa chỉ lệnh**, không phải số lượng lệnh đã chạy.
- [ ] Tôi có thể tính PC tuần tự theo **kích thước lệnh** và chỉ ra khi branch ghi đè PC.
- [ ] Tôi phân biệt **fetch lệnh LOAD** và **LOAD dữ liệu** của lệnh đó.
- [ ] Tôi hiểu lệnh ADD thanh ghi, LOAD, STORE, BNEZ và HALT thay những thành phần trạng thái nào.
- [ ] Tôi lập được bảng **PC trước, lệnh, thanh ghi đọc, dữ liệu đọc/ghi, PC sau**.
- [ ] Tôi tự truy vết được ví dụ **tăng biến** và **vòng đếm xuống**.
- [ ] Tôi hiểu điều kiện rẽ nhánh được biểu diễn bằng **trạng thái/flags/thanh ghi** theo ISA.
- [ ] Tôi phân biệt **carry** với **signed overflow**, số có dấu với không dấu.
- [ ] Tôi hiểu **byte addressing**, **endianness** và **alignment**.
- [ ] Tôi biết `CALL/RET` cần quản lý **địa chỉ trở về** và ngữ cảnh lời gọi.
- [ ] Tôi phân biệt **instruction cycle**, **clock cycle**, **latency**, **throughput** và **CPI**.
- [ ] Tôi tính được thời gian CPU xấp xỉ từ **instruction count, CPI và clock frequency**.
- [ ] Tôi hiểu vì sao **pipeline** tăng khả năng chồng lấp nhiều lệnh.
- [ ] Tôi nhận diện **RAW, load-use, control và structural hazard**.
- [ ] Tôi biết có thể dùng forwarding, stall, branch prediction hoặc register renaming để xử lý một số hazard.
- [ ] Tôi phân biệt **thực thi nội bộ lệch thứ tự** với **commit trạng thái kiến trúc**.
- [ ] Tôi biết cache miss, TLB miss và page fault **không phải cùng một sự kiện**.
- [ ] Tôi hiểu vai trò của **MMU, bảng trang, quyền đọc/ghi/thực thi**.
- [ ] Tôi phân biệt **ngoại lệ đồng bộ**, **ngắt phần cứng** và **system call**.
- [ ] Tôi hiểu OS lưu/khôi phục trạng thái khi **context switch**.
- [ ] Tôi biết phép đọc–sửa–ghi nhiều lệnh **không tự nguyên tử** giữa các luồng.
- [ ] Tôi có thể mô tả một CPU giả lập như **hệ chuyển trạng thái** và nêu bất biến khung.
- [ ] Tôi biết dùng trace/debugger để theo dõi **PC và thanh ghi** theo từng lệnh.
- [ ] Tôi phân biệt kết thúc tiến trình user-mode với **HALT CPU** trong máy giả lập.
- [ ] Tôi liên hệ được hoạt động CPU với **compiler, runtime, OS, mạng và CSDL**.
- [ ] Tôi hiểu sơ đồ ba bước là **nền tảng khái niệm**, không phải mô tả đầy đủ mọi chi tiết CPU hiện đại.

**Điểm cốt lõi:** khi thực thi một chương trình máy, CPU dùng **PC để xác định lệnh cần lấy**, giải mã bit lệnh theo **ISA** rồi thực hiện phép đổi trạng thái tương ứng — tính toán, tải/lưu dữ liệu, rẽ nhánh hoặc chuyển sang xử lý đặc biệt. Mô hình **lấy lệnh – giải mã – thực hiện** giúp truy vết chính xác từng bước và giải thích tại sao chương trình làm điều nó làm. Để hiểu máy tính thật, cần ghép mô hình này với **pipeline, cache, bộ nhớ ảo, ngoại lệ, ngắt, lập lịch và đồng thời**, đồng thời luôn phân biệt **hành vi kiến trúc của lệnh** với **cách vi kiến trúc triển khai và tối ưu hành vi ấy**.
