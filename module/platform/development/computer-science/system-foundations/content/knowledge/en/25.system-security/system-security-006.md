# DEP, NX, ASLR, canary và giới hạn của từng biện pháp giảm thiểu

Lỗi bộ nhớ như buffer overflow, use-after-free và ghi vượt giới hạn có thể làm hỏng dữ liệu hoặc luồng điều khiển của chương trình. Một lỗi như vậy chưa tự động trở thành lỗ hổng khai thác được: kẻ tấn công còn phải biến trạng thái bộ nhớ bị hỏng thành hành vi có lợi cho mình. Các cơ chế **DEP/NX**, **ASLR** và **stack canary** làm việc đó khó hơn bằng cách hạn chế nơi CPU được phép thực thi mã, làm khó việc dự đoán địa chỉ và phát hiện một số dạng ghi đè stack.

Mỗi cơ chế bảo vệ một phần khác nhau của hệ thống. DEP/NX kiểm soát quyền thực thi của trang nhớ; ASLR thay đổi vị trí các vùng nhớ; canary phát hiện một số ghi đè vượt qua biến cục bộ và tiến đến dữ liệu điều khiển trên stack. Chúng bổ sung cho nhau, nhưng không sửa lỗi quản lý bộ nhớ trong chương trình và không bảo đảm ứng dụng miễn nhiễm với khai thác.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối bảo vệ hệ thống với địa chỉ ảo, page table, quyền trang, CPU, trình biên dịch và định dạng ELF. Ta sẽ tìm hiểu cách từng cơ chế hoạt động, cách kiểm tra một binary trên Linux, các giới hạn thường gặp và cách kết hợp nhiều lớp bảo vệ.

## 1. Từ lỗi bộ nhớ đến khả năng khai thác

Một chương trình có thể gặp nhiều dạng lỗi quản lý bộ nhớ:

- **Buffer overflow:** ghi nhiều dữ liệu hơn kích thước buffer.
- **Out-of-bounds access:** đọc hoặc ghi ngoài phạm vi mảng/đối tượng.
- **Use-after-free:** tiếp tục sử dụng vùng nhớ sau khi đã giải phóng.
- **Double free:** giải phóng cùng một vùng nhớ nhiều lần.
- **Uninitialized memory:** sử dụng dữ liệu chưa được khởi tạo.
- **Format-string misuse:** truyền dữ liệu không tin cậy làm chuỗi định dạng.

Hậu quả có thể là crash, rò rỉ dữ liệu, hỏng trạng thái ứng dụng hoặc thay đổi luồng điều khiển. Khai thác phụ thuộc vào nhiều điều kiện: vị trí lỗi, quyền của tiến trình, bố cục bộ nhớ, dữ liệu đầu vào có thể kiểm soát, phiên bản thư viện và các cơ chế bảo vệ đang bật.

Các mitigation được học trong bài này chủ yếu làm giảm khả năng chuyển một lỗi bộ nhớ thành thực thi mã hoặc kiểm soát luồng chương trình:

| Cơ chế | Đối tượng được bảo vệ | Ý tưởng chính |
|---|---|---|
| DEP/NX | Trang nhớ và luồng thực thi | Không cho CPU thực thi lệnh từ trang được đánh dấu không thực thi |
| ASLR | Bố cục không gian địa chỉ | Thay đổi vị trí các vùng nhớ để khó đoán địa chỉ |
| Stack canary | Một số stack frame | Phát hiện một số ghi đè stack trước khi hàm trả về |

Không cơ chế nào thay thế kiểm tra biên, quản lý vòng đời đối tượng, xác thực dữ liệu đầu vào hay thiết kế API an toàn.

## 2. DEP và NX: ngăn thực thi mã trên trang dữ liệu

**DEP (Data Execution Prevention)** là tên thường dùng cho chính sách ngăn thực thi mã từ các vùng nhớ được xem là dữ liệu. **NX (No-eXecute)** là thuộc tính phần cứng/kiến trúc đánh dấu trang nhớ không được phép lấy lệnh để thực thi. Trên một số kiến trúc hoặc tài liệu, tính năng tương tự có tên XD (Execute Disable), XN hoặc UXN/PXN.

Một tiến trình thường có nhiều vùng nhớ với mục đích khác nhau:

- Vùng mã chương trình (text/code) cần quyền đọc và thực thi.
- Vùng dữ liệu, heap và stack thường cần đọc/ghi nhưng không cần thực thi.
- Vùng chỉ đọc như hằng số có thể chỉ cần quyền đọc.

Khi NX được hỗ trợ và bật, page table có thể đánh dấu trang stack hoặc heap là non-executable. Nếu CPU cố lấy lệnh từ trang đó, MMU phát sinh lỗi bảo vệ và kernel xử lý như một access violation.

### Quyền trang nhớ

Một trang nhớ thường được mô tả bằng các quyền như:

| Quyền | Ý nghĩa |
|---|---|
| Read (R) | Cho phép đọc dữ liệu |
| Write (W) | Cho phép ghi dữ liệu |
| Execute (X) | Cho phép CPU lấy lệnh từ trang để thực thi |

Ví dụ về chính sách mong muốn:

| Vùng nhớ | Quyền thường dùng |
|---|---|
| Code/text | R-X |
| Hằng số/rodata | R-- |
| Heap | RW- |
| Stack | RW- |
| Buffer dữ liệu | RW- |

Các quyền thực tế còn phụ thuộc kiến trúc, kernel, loader và chương trình. Một số trang có thể được map theo cách khác trong quá trình khởi tạo hoặc chạy.

### NX được kiểm tra ở đâu?

CPU phối hợp với MMU để kiểm tra quyền của page-table entry khi thực hiện instruction fetch. Nếu trang có thuộc tính không thực thi, CPU không cho lệnh chạy từ trang đó. Kernel nhận exception và thường báo lỗi cho tiến trình.

~~~mermaid
flowchart TD
    A["CPU cần lấy lệnh tại địa chỉ ảo"] --> B["MMU tra TLB / page table"]
    B --> C{"Trang có quyền Execute?"}
    C -->|Có| D["Cho phép instruction fetch"]
    C -->|Không| E["Phát lỗi bảo vệ"]
    E --> F["Kernel xử lý access violation"]
    F --> G["Báo lỗi tiến trình nếu không thể phục hồi"]
~~~

DEP/NX đặc biệt hữu ích khi lỗi ghi dữ liệu khiến nội dung không tin cậy xuất hiện trên stack hoặc heap. Trang vẫn có thể đọc/ghi theo quyền được cấp, nhưng CPU không được phép thực thi lệnh từ trang đó.

## 3. W^X: không cho một trang vừa ghi vừa thực thi

**W^X (Write XOR Execute)** là nguyên tắc thiết kế theo đó một vùng nhớ không đồng thời có quyền ghi và quyền thực thi. Ý tưởng là mã được tạo hoặc cập nhật phải ở trạng thái có thể ghi; khi chuyển sang thực thi thì bỏ quyền ghi. Cách này giảm nguy cơ một vùng dữ liệu có thể bị sửa nội dung rồi lập tức chạy như mã.

Một chính sách W^X thường hướng đến:

- Code đã nạp: đọc và thực thi, không ghi.
- Buffer dữ liệu: đọc/ghi, không thực thi.
- Vùng mã động: ghi trong giai đoạn tạo mã, sau đó chuyển sang đọc/thực thi.

Trên Linux, mmap() và mprotect() cho phép yêu cầu quyền trang như PROT_READ, PROT_WRITE và PROT_EXEC. Kernel có thể từ chối một số tổ hợp quyền tùy kiến trúc, cấu hình và chính sách bảo mật. Không nên xem W^X là một bảo đảm tự động đồng nhất trên mọi hệ điều hành.

### JIT và mã được tạo lúc chạy

Trình biên dịch JIT (Just-in-Time) tạo mã máy trong lúc chương trình chạy. Nó cần một quy trình cấp phát và chuyển quyền có kiểm soát. Một cách thường dùng là tạo vùng có quyền ghi, phát sinh mã, sau đó chuyển vùng sang quyền thực thi và bỏ quyền ghi. Một số runtime dùng hai mapping khác nhau cho cùng backing memory để tách quyền ghi và thực thi.

JIT cần được xem là thành phần có quyền đặc biệt: nếu kẻ tấn công điều khiển được dữ liệu đầu vào của JIT hoặc có thể sửa vùng mã động, chính sách NX/W^X có thể không đủ để ngăn hành vi nguy hiểm.

## 4. DEP/NX ngăn được gì và không ngăn được gì?

DEP/NX làm cho việc chạy trực tiếp dữ liệu được ghi vào trang non-executable khó hơn. Tuy nhiên, CPU vẫn có thể thực thi mã hợp lệ đã có trong các trang executable. Kẻ tấn công có thể tìm cách lợi dụng các đoạn mã sẵn có hoặc thay đổi dữ liệu điều khiển để chương trình thực hiện hành động ngoài dự kiến.

### Code-reuse attack

Các kỹ thuật như **return-to-libc**, **ROP (Return-Oriented Programming)** và **JOP (Jump-Oriented Programming)** tái sử dụng các đoạn lệnh đã có trong vùng mã được phép thực thi. Chúng không cần đặt mã mới trên stack rồi yêu cầu CPU thực thi trang stack đó.

ROP ghép các đoạn lệnh ngắn (gadget) kết thúc bằng lệnh chuyển điều khiển, thường dựa trên địa chỉ có sẵn trong binary hoặc thư viện. DEP/NX vẫn hoạt động đúng: CPU chỉ chạy lệnh từ trang executable. Vấn đề là chương trình bị điều khiển để chạy sai chuỗi lệnh hợp lệ.

### Giới hạn của DEP/NX

- Không ngăn ghi tràn buffer; nó chỉ hạn chế thực thi từ trang không có quyền X.
- Không ngăn đọc/ghi trái phép nếu trang vẫn có quyền R/W.
- Không ngăn ROP/JOP hoặc tái sử dụng mã trong vùng executable.
- Không tự phát hiện use-after-free, double free hay lỗi logic.
- Không bảo đảm vùng mã executable không bị lạm dụng qua luồng điều khiển đã bị chiếm.
- JIT, plugin hoặc cơ chế nạp mã động có thể cần quyền thực thi và phải được thiết kế cẩn thận.

DEP/NX là lớp giảm thiểu hậu quả của một số lỗi bộ nhớ, không phải cơ chế kiểm tra an toàn bộ nhớ.

## 5. ASLR: ngẫu nhiên hóa bố cục không gian địa chỉ

**ASLR (Address Space Layout Randomization)** thay đổi vị trí các vùng nhớ trong không gian địa chỉ của tiến trình mỗi khi chương trình được khởi chạy theo cách hỗ trợ. Thay vì luôn đặt stack, heap, thư viện dùng chung và các vùng mapping ở cùng địa chỉ, hệ điều hành chọn các vị trí khác nhau trong phạm vi cho phép.

Các vùng thường được ngẫu nhiên hóa:

- Stack của tiến trình.
- Vùng heap.
- Vùng mapping dùng cho shared libraries.
- Vùng mmap và các mapping anonymous khác.
- Vị trí nạp executable chính nếu binary được build dạng PIE.

Mục tiêu là khiến địa chỉ cần đoán cho một khai thác khó dự đoán hơn. ASLR không mã hóa bộ nhớ và không thay đổi ý nghĩa logic của chương trình; nó thay đổi vị trí mà các thành phần được nạp vào.

### ASLR cần PIE cho executable chính

Một executable ELF truyền thống dạng ET_EXEC thường được liên kết để nạp tại địa chỉ cố định. ASLR vẫn có thể ngẫu nhiên hóa stack, heap và shared libraries, nhưng địa chỉ code của executable chính có thể không thay đổi.

**PIE (Position-Independent Executable)** cho phép executable chính được nạp tại base address có thể thay đổi. Trên GCC/Clang, thường cần biên dịch với -fPIE và liên kết với -pie.

Shared library thường được build dưới dạng position-independent code (-fPIC) để có thể nạp ở nhiều địa chỉ khác nhau.

### ASLR và KASLR

- **ASLR user space:** ngẫu nhiên hóa bố cục địa chỉ của tiến trình user.
- **KASLR (Kernel ASLR):** ngẫu nhiên hóa vị trí kernel hoặc một số vùng kernel khi khởi động, tùy hệ thống.

KASLR giúp tăng độ khó khi khai thác lỗi trong kernel, nhưng cũng có giới hạn riêng và có thể bị ảnh hưởng bởi rò rỉ địa chỉ kernel hoặc các kênh phụ.

## 6. Entropy và chất lượng của ASLR

ASLR hiệu quả phụ thuộc vào số vị trí có thể chọn và mức độ khó đoán của lựa chọn đó. **Entropy** mô tả lượng bất định của vị trí. Nếu có N vị trí độc lập, phân bố đều, entropy lý tưởng là:

\[
H = \log_2(N) \text{ bits}
\]

Ví dụ, 256 vị trí có entropy lý tưởng 8 bit. Đây chỉ là ví dụ toán học; entropy thực tế của từng vùng phụ thuộc độ rộng địa chỉ, alignment, kiến trúc, kernel, giới hạn không gian địa chỉ và cách triển khai.

Một số yếu tố làm ASLR yếu đi:

- Không gian địa chỉ nhỏ, đặc biệt trên một số môi trường 32-bit.
- Binary chính không phải PIE nên code của executable có thể ở địa chỉ cố định.
- Bố cục có ít vị trí khả dụng do giới hạn mapping hoặc cấu hình.
- Thông tin địa chỉ bị rò rỉ qua log, lỗi, API debug hoặc lỗ hổng đọc bộ nhớ.
- Tiến trình con được tạo bằng fork() có thể kế thừa cùng bố cục từ tiến trình cha; các lần thử trong cùng họ tiến trình không nhất thiết có layout độc lập.
- Một dịch vụ bị restart theo cách tạo lại tiến trình có thể có layout mới, nhưng hành vi còn tùy môi trường và cách khởi chạy.

ASLR là ngẫu nhiên hóa bố cục, không phải cơ chế giữ bí mật tuyệt đối. Một khi địa chỉ quan trọng bị tiết lộ, lợi ích của việc khó đoán địa chỉ có thể giảm mạnh.

## 7. ASLR ngăn được gì và không ngăn được gì?

ASLR làm khó việc dự đoán địa chỉ của code, stack, heap và thư viện. Nó có thể làm một khai thác phụ thuộc địa chỉ cố định trở nên không ổn định hoặc thất bại.

Nhưng ASLR không ngăn bản thân lỗi bộ nhớ:

- Không ngăn buffer overflow, use-after-free hoặc out-of-bounds access.
- Không ngăn rò rỉ dữ liệu; thậm chí một lỗi đọc bộ nhớ có thể tiết lộ địa chỉ để giảm tác dụng ASLR.
- Không ngăn khai thác nếu địa chỉ được biết hoặc có thể đoán với đủ lần thử.
- Không ngăn các kỹ thuật không cần địa chỉ tuyệt đối hoặc tận dụng thông tin tương đối.
- Không tự bảo vệ binary không PIE khỏi vị trí code cố định.
- Không ngăn lỗi logic hoặc tấn công không dựa trên địa chỉ bộ nhớ.

ASLR phát huy tốt hơn khi kết hợp với PIE, NX, canary, kiểm soát luồng thực thi và loại bỏ các lỗ hổng rò rỉ thông tin.

## 8. Stack canary: phát hiện một số ghi đè stack

**Stack canary** là giá trị kiểm tra được compiler đặt vào stack frame của một số hàm. Giá trị này nằm giữa vùng biến cục bộ có nguy cơ bị ghi tràn và dữ liệu điều khiển như saved frame pointer hoặc return address, theo bố cục do ABI/compiler lựa chọn.

Khi hàm bắt đầu, mã do compiler sinh ra lưu giá trị guard vào stack frame. Trước khi hàm trả về, chương trình so sánh giá trị trên stack với guard gốc. Nếu hai giá trị khác nhau, chương trình gọi hàm xử lý lỗi và thường kết thúc tiến trình.

~~~mermaid
flowchart TD
    A["Hàm được gọi"] --> B["Compiler lưu stack guard"]
    B --> C["Hàm thực hiện công việc"]
    C --> D["Trước khi return: so sánh guard"]
    D --> E{"Guard còn nguyên?"}
    E -->|Có| F["Tiếp tục return"]
    E -->|Không| G["Stack smashing detected / terminate"]
~~~

### Bố cục stack frame minh họa

~~~text
Địa chỉ cao
+-----------------------------+
| Return address              |
+-----------------------------+
| Saved frame pointer (nếu có)|
+-----------------------------+
| Stack canary                |
+-----------------------------+
| Local buffers / variables   |
+-----------------------------+
Địa chỉ thấp
~~~

Đây là sơ đồ khái niệm, không phải bố cục cố định cho mọi compiler, kiến trúc hay hàm. Compiler có thể sắp xếp biến, bỏ frame pointer hoặc đặt guard theo ABI và chiến lược tối ưu hóa.

### Compiler chọn hàm nào để bảo vệ?

Các compiler có thể cung cấp nhiều mức stack protection. Với GCC, những lựa chọn thường gặp:

- -fstack-protector: thêm guard cho một số hàm có đối tượng stack được xem là có nguy cơ, ví dụ buffer có kích thước nhất định.
- -fstack-protector-strong: mở rộng phạm vi hàm được bảo vệ, bao gồm nhiều trường hợp có local array hoặc tham chiếu đến frame.
- -fstack-protector-all: bảo vệ mọi hàm đủ điều kiện theo cơ chế compiler.
- -fstack-protector-explicit: bảo vệ các hàm được đánh dấu rõ ràng bằng thuộc tính tương ứng.

Mức độ bao phủ và chi tiết lựa chọn hàm phụ thuộc compiler/version. Không nên suy ra rằng chỉ bật một cờ là mọi hàm và mọi loại lỗi đều được bảo vệ.

## 9. Stack canary phát hiện được gì và giới hạn ở đâu?

Canary có thể phát hiện một số dạng ghi tràn stack làm thay đổi giá trị guard trước khi hàm trả về. Khi phát hiện, chương trình dừng thay vì tiếp tục dùng return address hoặc trạng thái stack đã bị ghi đè.

Các giới hạn quan trọng:

- **Chỉ bảo vệ một số stack frame:** hàm không được instrument có thể không có canary.
- **Không bảo vệ heap hoặc global:** ghi tràn trên heap, dữ liệu static hoặc vùng nhớ khác không được stack canary kiểm tra.
- **Không phát hiện mọi ghi đè dữ liệu:** một lỗi ghi có thể thay đổi biến quan trọng mà không chạm đến canary.
- **Không ngăn lỗi trước khi kiểm tra:** dữ liệu trong stack frame có thể đã bị hỏng và được sử dụng trước khi hàm đi đến phần kiểm tra guard.
- **Có thể bị ảnh hưởng bởi rò rỉ thông tin:** nếu giá trị canary bị lộ, cơ chế dựa trên bí mật của guard suy yếu.
- **Không thay thế kiểm tra biên:** chương trình vẫn thực hiện thao tác ghi sai; canary chỉ phát hiện một số hậu quả ở thời điểm kiểm tra.
- **Không tự bảo vệ mọi kiểu điều khiển:** lỗi ghi đè function pointer, callback hoặc dữ liệu điều khiển ở nơi khác có thể không đi qua canary của stack frame đó.

Stack canary chủ yếu là cơ chế phát hiện ghi đè stack có khả năng làm thay đổi dữ liệu điều khiển. Nó không phải giải pháp tổng quát cho mọi lỗi memory corruption.

## 10. So sánh ba cơ chế

| Tiêu chí | DEP/NX | ASLR | Stack canary |
|---|---|---|---|
| Bảo vệ chính | Quyền thực thi trang nhớ | Vị trí các vùng nhớ | Một số stack frame |
| Tác động | Chặn instruction fetch từ trang NX | Làm địa chỉ khó dự đoán | Phát hiện guard bị ghi đè |
| Cần hỗ trợ | CPU/MMU, kernel và quyền trang | Kernel, kiến trúc; PIE cho executable chính | Compiler, runtime hỗ trợ guard |
| Bảo vệ ROP/JOP | Không trực tiếp | Làm khó nếu chưa biết địa chỉ | Có thể phát hiện một số đường ghi đè return address, không phải mọi trường hợp |
| Bảo vệ heap overflow | Không ngăn ghi; chỉ hạn chế thực thi từ trang NX | Có thể làm khó đoán địa chỉ heap | Không |
| Giới hạn nổi bật | Code reuse vẫn có thể chạy mã executable | Rò rỉ địa chỉ làm giảm tác dụng | Không bao phủ mọi hàm/vùng nhớ và có thể bị lộ guard |

Ba cơ chế có vai trò khác nhau. DEP/NX kiểm soát quyền trang, ASLR làm khó việc dự đoán địa chỉ, còn canary phát hiện một số thay đổi bất thường trong stack frame. Kết hợp chúng tạo nhiều rào cản độc lập hơn.

## 11. Một kịch bản minh họa về các lớp bảo vệ

Giả sử một ứng dụng có lỗi ghi vượt giới hạn trong buffer trên stack. Một chuỗi hậu quả có thể gồm:

1. Dữ liệu đầu vào quá dài ghi vượt khỏi buffer.
2. Nếu thao tác ghi làm thay đổi canary, kiểm tra ở cuối hàm phát hiện sai lệch và tiến trình bị kết thúc.
3. Nếu canary không bị thay đổi hoặc hàm không có canary, ASLR làm địa chỉ các vùng nhớ khó dự đoán hơn.
4. Nếu dữ liệu bị ghi nằm trên stack/heap có quyền NX, CPU không thể thực thi trực tiếp nội dung đó.
5. Tuy vậy, nếu luồng điều khiển bị chiếm, mã có sẵn trong vùng executable vẫn có thể bị lạm dụng; ASLR và các cơ chế bổ sung cần tiếp tục làm khó hành vi đó.

Đây là mô hình tư duy để hiểu vai trò từng lớp, không phải quy trình khai thác. Nó cho thấy một mitigation có thể thất bại hoặc không áp dụng cho một tình huống, trong khi lớp khác vẫn còn tác dụng.

## 12. PIE, ELF và kiểm tra ASLR trên Linux

ASLR user space có thể ngẫu nhiên hóa vị trí nạp executable chính khi binary được build dạng PIE. Với ELF, ET_EXEC thường là executable không PIE truyền thống; ET_DYN được dùng cho shared object và cũng thường là kiểu ELF của PIE executable.

Kiểm tra header:

~~~bash
readelf -h ./program
~~~

Tìm trường Type. DYN là dấu hiệu của PIE hoặc shared object; cần kết hợp thông tin từ file, lệnh liên kết và ngữ cảnh để xác định chính xác loại binary.

Kiểm tra các program header:

~~~bash
readelf -W -l ./program
~~~

Đặc biệt xem GNU_STACK. Một stack không thực thi thường được thể hiện bằng quyền RW thay vì RWE. Nếu thấy RWE, cần điều tra lý do và cấu hình build/linker.

Trên Linux, có thể xem mức randomization hệ thống:

~~~bash
cat /proc/sys/kernel/randomize_va_space
~~~

Các giá trị phổ biến:

| Giá trị | Ý nghĩa khái quát |
|---:|---|
| 0 | Tắt ASLR |
| 1 | Bật randomization cho một số vùng như stack, mmap, shared libraries và PIE |
| 2 | Bật thêm randomization cho heap trong cấu hình Linux phổ biến |

Phạm vi chi tiết phụ thuộc kernel và kiến trúc. Đây là thiết lập toàn hệ thống; không thay đổi nó trên máy dùng chung hoặc máy sản xuất chỉ để thử nghiệm.

## 13. Kiểm tra canary và thuộc tính bảo vệ của binary

Có thể kiểm tra symbol liên quan stack protector:

~~~bash
readelf -sW ./program | grep -E '__stack_chk_fail|__stack_chk_guard'
~~~

Sự hiện diện của __stack_chk_fail là dấu hiệu có code liên quan stack protector được liên kết, nhưng không chứng minh mọi hàm đều được bảo vệ. Compiler có thể dùng cơ chế khác hoặc symbol bị tối ưu/ẩn theo toolchain.

Nếu có công cụ checksec, có thể xem nhanh các thuộc tính:

~~~bash
checksec --file=./program
~~~

checksec là công cụ tiện ích bên ngoài, không phải thành phần bắt buộc của Linux. Kết quả là bản tóm tắt; cần đối chiếu ELF header, program header và cách build để xác nhận.

## 14. Build một chương trình với các mitigation phổ biến

Ví dụ một lệnh GCC thường dùng cho chương trình C trên Linux:

~~~bash
gcc -O2 -Wall -Wextra \
    -fstack-protector-strong \
    -D_FORTIFY_SOURCE=3 \
    -fPIE -pie \
    -Wl,-z,relro,-z,now \
    -Wl,-z,noexecstack \
    -o secure-example secure-example.c
~~~

Ý nghĩa các cờ:

- -fstack-protector-strong: yêu cầu compiler chèn stack guard cho nhiều hàm có nguy cơ.
- -D_FORTIFY_SOURCE=3: bật một số kiểm tra bổ sung cho các hàm thư viện khi compiler/libc hỗ trợ; mức hỗ trợ phụ thuộc phiên bản và tối ưu hóa.
- -fPIE -pie: tạo executable có thể nạp tại base address thay đổi.
- -Wl,-z,relro,-z,now: bật RELRO đầy đủ trong cấu hình linker hỗ trợ, làm một số vùng dữ liệu relocation trở thành chỉ đọc sau khi relocation hoàn tất.
- -Wl,-z,noexecstack: yêu cầu đánh dấu stack không thực thi trong ELF metadata.

Các cờ này không thay thế việc viết code an toàn. Cấu hình build có thể khác theo toolchain, hệ điều hành, ABI và yêu cầu triển khai. Hãy xác minh binary sau khi liên kết thay vì chỉ tin rằng lệnh build đã bật đúng mọi thuộc tính.

### Ví dụ chương trình tối giản

~~~c
#include <stdio.h>
#include <string.h>

static void print_message(const char *message) {
    char buffer[64];
    if (snprintf(buffer, sizeof buffer, "%s", message) < 0) {
        return;
    }
    puts(buffer);
}

int main(int argc, char **argv) {
    const char *message = argc > 1 ? argv[1] : "Hello";
    print_message(message);
    return 0;
}
~~~

Đoạn chương trình dùng snprintf() để giới hạn số byte ghi vào buffer và có thể được biên dịch với các cờ mitigation phía trên. Canary, PIE và NX bổ sung lớp bảo vệ; giới hạn độ dài đầu ra trong code vẫn là biện pháp trực tiếp để tránh ghi vượt buffer.

## 15. ASLR, PIE và thông tin rò rỉ địa chỉ

Một chương trình có thể bật ASLR nhưng vô tình tiết lộ địa chỉ qua:

- Log debug chứa con trỏ hoặc địa chỉ hàm.
- API trả về địa chỉ nội bộ.
- Lỗi format string hoặc đọc ngoài giới hạn.
- Crash report chứa thông tin mapping.
- Giao diện chẩn đoán cho phép truy cập /proc/<pid>/maps khi quyền kiểm soát không phù hợp.

Nếu attacker biết base address của một vùng, nhiều địa chỉ khác trong cùng binary/library có thể suy ra từ offset. Vì vậy, tránh rò rỉ địa chỉ là phần quan trọng để duy trì hiệu quả của ASLR.

ASLR cũng không đảm bảo mọi tiến trình có layout độc lập hoàn toàn. Tiến trình tạo bằng fork() kế thừa trạng thái bộ nhớ của cha; các tiến trình worker cùng sinh từ một master có thể chia sẻ bố cục. Điều này không làm ASLR vô dụng, nhưng ảnh hưởng mô hình entropy và số lần thử mà hệ thống cho phép.

## 16. Canary và rò rỉ thông tin

Canary thường được tạo từ giá trị khó đoán và được lưu trong vùng mà tiến trình có thể dùng để kiểm tra. Nếu một lỗ hổng khác cho phép đọc bộ nhớ hoặc tiết lộ giá trị guard, lợi ích của tính bí mật giảm đi.

Một số triển khai dùng canary có byte đặc biệt để hạn chế khả năng bị sao chép qua một số API chuỗi cũ, nhưng không nên xem chi tiết này là bảo đảm phổ quát. Cách tạo, lưu, chia sẻ và kiểm tra guard phụ thuộc ABI, runtime và compiler.

Ngay cả khi canary không bị lộ, nó không phát hiện mọi lỗi dữ liệu. Một chương trình có thể ghi sai biến trạng thái, con trỏ hoặc cờ phân quyền mà không thay đổi guard. Kiểm soát biên và kiểm thử vẫn là nền tảng.

## 17. Các lớp bảo vệ bổ sung

DEP/NX, ASLR và canary tập trung vào một số đường khai thác memory corruption. Hệ thống thực tế thường bổ sung các cơ chế khác:

- **RELRO:** bảo vệ một số cấu trúc relocation của ELF sau khi loader hoàn tất công việc.
- **FORTIFY_SOURCE:** bổ sung kiểm tra kích thước cho một số hàm thư viện khi compiler có đủ thông tin.
- **CFI (Control-Flow Integrity):** hạn chế một số chuyển điều khiển gián tiếp khỏi tập mục tiêu hợp lệ.
- **Shadow stack:** lưu bản sao return address trong vùng được bảo vệ để phát hiện sửa đổi return address trên stack thông thường.
- **SafeStack:** tách một số dữ liệu stack nhạy cảm khỏi stack chứa buffer dễ bị ghi tràn, nếu toolchain hỗ trợ.
- **Memory-safe language:** giảm nhiều lớp lỗi như use-after-free và out-of-bounds bằng quy tắc ngôn ngữ/runtime.
- **Sandbox và least privilege:** giới hạn quyền của tiến trình nếu bị chiếm quyền điều khiển.

Các cơ chế này cũng có phạm vi và chi phí riêng. Ví dụ, CFI không xác thực mọi dữ liệu đầu vào; sandbox không ngăn lỗi logic trong ứng dụng; memory-safe language không tự bảo vệ mọi thành phần native hoặc FFI.

## 18. Tại sao defense in depth quan trọng?

Một hệ thống an toàn không phụ thuộc vào một cờ compiler duy nhất. Các lớp bảo vệ nên bao phủ những giả định khác nhau:

1. **Ngăn lỗi:** kiểm tra biên, API an toàn, ownership/lifetime rõ ràng, review và kiểm thử.
2. **Giảm khả năng thực thi dữ liệu:** DEP/NX và W^X.
3. **Làm khó dự đoán bố cục:** ASLR và PIE.
4. **Phát hiện một số ghi đè stack:** stack canary.
5. **Bảo vệ luồng điều khiển:** CFI hoặc shadow stack khi nền tảng hỗ trợ.
6. **Giới hạn hậu quả:** sandbox, quyền tối thiểu, tách tiến trình và giảm quyền truy cập dữ liệu.
7. **Phát hiện và phản ứng:** logging, crash reporting, giám sát và cập nhật bản vá.

~~~mermaid
flowchart TD
    A["Lỗi bộ nhớ trong ứng dụng"] --> B["Ngăn lỗi: API an toàn, kiểm tra biên"]
    B --> C["DEP/NX và W^X"]
    C --> D["ASLR và PIE"]
    D --> E["Canary / CFI / shadow stack"]
    E --> F["Sandbox và least privilege"]
    F --> G["Giám sát, vá lỗi và phản ứng"]
~~~

Sơ đồ mô tả các lớp phòng thủ theo mục tiêu, không phải chuỗi bắt buộc mà mọi request đều đi qua. Một lớp có thể thất bại, nhưng các lớp còn lại vẫn làm giảm xác suất hoặc hậu quả của sự cố.

## 19. Kiểm thử và xác minh mitigation

Để xác minh một binary:

1. Xác định compiler, linker, libc và kiến trúc đích.
2. Kiểm tra lệnh build và cờ compile/link.
3. Dùng readelf -h để kiểm tra ELF type và PIE.
4. Dùng readelf -W -l để xem GNU_STACK và các program header.
5. Dùng readelf -sW hoặc công cụ tương đương để tìm symbol stack protector khi có thể.
6. Kiểm tra kernel.randomize_va_space và chính sách hệ thống.
7. Xem layout của một tiến trình thử nghiệm qua /proc/<pid>/maps nếu có quyền.
8. Chạy test chức năng và sanitizer trên môi trường phát triển.
9. Kiểm tra mọi thư viện native và plugin được nạp, không chỉ executable chính.
10. Lưu kết quả kiểm tra theo artifact/build ID để có thể so sánh giữa các bản phát hành.

Không nên tắt ASLR, NX hoặc canary trên máy sản xuất để kiểm tra. Nếu cần so sánh hành vi khi mitigation tắt, hãy dùng VM hoặc môi trường lab cô lập, dữ liệu thử nghiệm và binary riêng.

## 20. Checklist đánh giá DEP/NX, ASLR và canary

- [ ] CPU, kernel và hệ điều hành có hỗ trợ NX/DEP không?
- [ ] Stack và các vùng dữ liệu có được đánh dấu non-executable không?
- [ ] Ứng dụng có nhu cầu JIT hoặc mã động không; nếu có, W^X được áp dụng thế nào?
- [ ] Executable chính có được build dạng PIE không?
- [ ] Shared libraries có position-independent code và được nạp với ASLR không?
- [ ] ASLR hệ thống có được bật theo chính sách triển khai không?
- [ ] Có log, API hoặc lỗi nào làm rò rỉ địa chỉ bộ nhớ không?
- [ ] Compiler có bật stack protector phù hợp không?
- [ ] Các hàm xử lý dữ liệu không tin cậy có nằm trong phạm vi instrument không?
- [ ] Binary có được kiểm tra GNU_STACK, ELF type và các thuộc tính linker không?
- [ ] Có cơ chế bổ sung như RELRO, CFI hoặc shadow stack khi phù hợp không?
- [ ] Tiến trình chạy với quyền tối thiểu và sandbox phù hợp không?
- [ ] Có test, sanitizer, review và quy trình cập nhật thư viện native không?

## 21. Những hiểu nhầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| DEP/NX ngăn mọi khai thác buffer overflow | Nó hạn chế thực thi từ trang non-executable; ghi tràn và code reuse vẫn có thể xảy ra |
| ASLR bật nghĩa là mọi địa chỉ đều không thể đoán | Entropy hữu hạn; binary không PIE, rò rỉ địa chỉ hoặc số lần thử có thể làm giảm hiệu quả |
| PIE chính là ASLR | PIE cho phép executable nạp ở base thay đổi; kernel ASLR quyết định randomization khi chạy |
| Canary bảo vệ mọi biến cục bộ | Canary chỉ phát hiện một số ghi đè stack frame và phụ thuộc phạm vi compiler instrument |
| Canary ngăn ghi sai ngay lúc xảy ra | Guard thường được kiểm tra trước khi hàm trả về; dữ liệu khác có thể đã bị hỏng |
| NX và W^X giống hệt nhau | NX đánh dấu trang không thực thi; W^X là chính sách tránh một vùng vừa ghi vừa thực thi |
| Bật nhiều cờ compiler làm code tự an toàn | Mitigation giảm khả năng khai thác; lỗi quản lý bộ nhớ vẫn phải được sửa |
| Một báo cáo checksec tốt chứng minh ứng dụng an toàn | Công cụ chỉ kiểm tra một số thuộc tính binary, không chứng minh logic và runtime không có lỗ hổng |

## 22. Kết nối với kiến trúc máy tính và bảo vệ hệ thống

DEP/NX dựa vào quyền thực thi của trang trong cơ chế dịch địa chỉ và bảo vệ bộ nhớ của CPU/MMU. ASLR dựa vào khả năng nạp các vùng địa chỉ ở vị trí thay đổi, cùng hỗ trợ từ kernel và executable dạng PIE. Stack canary được compiler chèn vào mã máy, dùng dữ liệu guard do runtime cung cấp để kiểm tra tính toàn vẹn của một số stack frame.

Ba cơ chế thể hiện ba cách tiếp cận khác nhau: **giới hạn quyền**, **làm khó dự đoán** và **phát hiện hỏng dữ liệu điều khiển**. Chúng giảm khả năng khai thác nhưng không loại bỏ lỗi phần mềm. Một hệ thống đáng tin cậy cần kết hợp mitigation ở CPU, kernel, compiler, runtime và quy trình phát triển; đồng thời ưu tiên loại bỏ lỗi bộ nhớ, giảm quyền tiến trình và giới hạn hậu quả nếu một lớp bảo vệ bị vượt qua.
