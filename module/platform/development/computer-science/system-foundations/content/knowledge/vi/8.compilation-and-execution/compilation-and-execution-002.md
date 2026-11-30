# Tệp đối tượng, tệp thực thi và định dạng ELF, PE ở mức khái niệm

Khi một chương trình được biên dịch, kết quả không nhất thiết là một tệp có thể chạy ngay. Trình biên dịch thường tạo ra các tệp đối tượng chứa mã máy và thông tin để liên kết; trình liên kết kết hợp những phần này thành tệp thực thi hoặc thư viện; sau đó hệ điều hành và bộ nạp chương trình đưa nội dung cần thiết vào không gian địa chỉ của tiến trình. Tệp đối tượng và tệp thực thi vì thế là hai sản phẩm khác nhau trong vòng đời xây dựng và chạy chương trình.

Trên các hệ thống Unix-like, định dạng ELF (*Executable and Linkable Format*) mô tả tệp đối tượng, tệp thực thi, thư viện dùng chung và một số loại tệp lõi. Trên Windows, ảnh thực thi và thư viện DLL thường dùng định dạng PE (*Portable Executable*); các tệp đối tượng dùng định dạng COFF thuộc cùng họ cấu trúc và được đưa vào linker. Các định dạng này cung cấp thông tin để công cụ liên kết và bộ nạp hiểu mã máy, dữ liệu, ký hiệu, địa chỉ và các phụ thuộc của chương trình.

Hiểu ELF và PE giúp kết nối kiến thức biên dịch với hệ điều hành, bộ nhớ ảo, thư viện, quyền truy cập và gỡ lỗi. Khi một chương trình không liên kết được, không tìm thấy thư viện hoặc không khởi chạy được, nguyên nhân thường nằm ở một bước cụ thể trong chuỗi tạo tệp, liên kết hoặc nạp chương trình.

## 1. Từ mã nguồn đến chương trình đang chạy

Một chương trình thường đi qua nhiều giai đoạn trước khi CPU thực thi lệnh máy. Tên công cụ và số bước có thể khác nhau theo ngôn ngữ, hệ điều hành và chuỗi công cụ, nhưng luồng khái niệm phổ biến như sau:

~~~mermaid
flowchart LR
    SRC["Mã nguồn"] --> PRE["Tiền xử lý"]
    PRE --> COMP["Biên dịch"]
    COMP --> ASM["Mã hợp ngữ"]
    ASM --> AS["Hợp dịch"]
    AS --> OBJ["Tệp đối tượng"]
    OBJ --> LINK["Liên kết"]
    LIB["Thư viện và tệp đối tượng khác"] --> LINK
    LINK --> EXE["Tệp thực thi / thư viện"]
    EXE --> LOAD["Bộ nạp của hệ điều hành"]
    LOAD --> PROC["Không gian địa chỉ tiến trình"]
    PROC --> CPU["CPU thực thi"]
~~~

### Biên dịch và hợp dịch

Trình biên dịch phân tích mã nguồn, kiểm tra ngữ nghĩa, tối ưu và tạo mã cho kiến trúc đích. Tùy chuỗi công cụ, đầu ra trung gian có thể là mã hợp ngữ, mã máy hoặc một biểu diễn trung gian khác. Trình hợp dịch (*assembler*) chuyển mã hợp ngữ thành mã máy và tạo tệp đối tượng.

Tệp đối tượng thường chứa các đoạn mã và dữ liệu, bảng ký hiệu, thông tin định vị lại và metadata phục vụ linker. Một tệp đối tượng chưa chắc có địa chỉ cuối cùng cho mọi hàm hoặc biến. Ví dụ, một hàm trong tệp A gọi hàm được định nghĩa trong tệp B; tại thời điểm tạo tệp A, trình hợp dịch có thể chỉ biết tên ký hiệu mà chưa biết địa chỉ cuối cùng của hàm trong B.

### Liên kết

Trình liên kết (*linker*) kết hợp các tệp đối tượng và thư viện để giải quyết tham chiếu giữa các thành phần. Nó tìm định nghĩa của ký hiệu, kiểm tra các ký hiệu chưa được giải quyết, sắp xếp các đoạn mã và dữ liệu, xử lý relocation rồi tạo đầu ra theo định dạng mà hệ điều hành và kiến trúc đích hỗ trợ.

Liên kết có thể diễn ra theo hai cách thường gặp:

- **Liên kết tĩnh (*static linking*):** mã cần thiết từ thư viện được đưa vào tệp đầu ra. Tệp thường lớn hơn, nhưng giảm phụ thuộc vào việc tìm thư viện động tương ứng khi chạy. Việc cập nhật thư viện thường cần xây dựng lại chương trình để nhận mã mới.
- **Liên kết động (*dynamic linking*):** tệp thực thi giữ thông tin về các thư viện cần dùng. Khi chạy, dynamic loader hoặc bộ nạp hệ điều hành ánh xạ thư viện vào tiến trình và giải quyết các tham chiếu cần thiết. Cách này giúp chia sẻ mã thư viện và cập nhật thư viện độc lập, nhưng tạo thêm phụ thuộc về phiên bản, đường dẫn và cấu hình môi trường.

### Nạp và thực thi

Bộ nạp chương trình (*loader*) đọc định dạng tệp, kiểm tra thông tin cần thiết, thiết lập không gian địa chỉ, ánh xạ các vùng mã và dữ liệu, chuẩn bị ngăn xếp, heap và trạng thái ban đầu, rồi chuyển quyền điều khiển đến điểm vào chương trình. Với chương trình liên kết động, loader còn phối hợp với dynamic linker để nạp thư viện và hoàn tất các tham chiếu động.

Tệp thực thi vì thế không đơn giản là một dãy byte được chép nguyên xi vào RAM. Loader diễn giải metadata để biết vùng nào cần ánh xạ, quyền truy cập nào áp dụng, địa chỉ tương đối được tính ra sao và các phụ thuộc nào cần được xử lý.

## 2. Tệp đối tượng và tệp thực thi khác nhau thế nào?

Tệp đối tượng (*object file*) và tệp thực thi (*executable file*) có thể cùng chứa mã máy, nhưng phục vụ các giai đoạn khác nhau.

| Đặc điểm | Tệp đối tượng | Tệp thực thi |
|---|---|---|
| Mục đích | Đầu vào cho linker hoặc công cụ xử lý nhị phân. | Đầu vào cho loader để tạo tiến trình hoặc chạy chương trình. |
| Địa chỉ | Nhiều ký hiệu và đoạn dữ liệu còn cần relocation. | Các vùng đã được tổ chức theo quy tắc nạp; có điểm vào hoặc thông tin khởi tạo phù hợp. |
| Ký hiệu | Thường có ký hiệu định nghĩa và ký hiệu chưa giải quyết. | Có thể đã loại bỏ nhiều ký hiệu không cần cho chạy, nhưng vẫn có thể giữ symbol/debug information. |
| Phụ thuộc | Có thể tham chiếu các tệp đối tượng và thư viện khác. | Có thể liên kết tĩnh hoặc khai báo thư viện động cần nạp. |
| Cách sử dụng | Thường không được hệ điều hành chạy trực tiếp như chương trình hoàn chỉnh. | Được loader nhận diện và nạp nếu kiến trúc, hệ điều hành và quyền truy cập phù hợp. |

Một thư viện cũng có thể là đầu ra của linker. Thư viện tĩnh thường là tập hợp các tệp đối tượng được đóng gói để linker lấy những phần cần thiết. Thư viện động là một ảnh có thể được ánh xạ vào không gian địa chỉ tiến trình và cung cấp các ký hiệu cho chương trình khác.

Đuôi tên tệp như .o, .obj, .a, .lib, .so, .dll hoặc .exe là quy ước phổ biến, không phải bằng chứng tuyệt đối về nội dung. Cần xem cấu trúc nhị phân và metadata bên trong để biết tệp thực sự thuộc định dạng nào và được tạo cho kiến trúc nào.

## 3. Các khái niệm nhị phân dùng chung

Trước khi xem ELF và PE, cần hiểu một số khái niệm mà các định dạng thực thi thường biểu diễn.

### Header và metadata

Header chứa thông tin giúp công cụ diễn giải phần còn lại của tệp. Tùy định dạng, header có thể mô tả kiến trúc CPU, loại tệp, kích thước cấu trúc, vị trí bảng, điểm vào, địa chỉ cơ sở dự kiến và đặc điểm nạp.

Metadata là dữ liệu mô tả dữ liệu khác. Ví dụ, một bảng có thể cho biết đoạn mã bắt đầu ở byte nào trong tệp, cần được ánh xạ đến địa chỉ ảo nào, có kích thước bao nhiêu và được phép đọc, ghi hay thực thi.

### Section và segment

Hai khái niệm này thường gây nhầm lẫn:

- **Section** là đơn vị tổ chức nội dung ở góc nhìn của linker và công cụ phân tích. Ví dụ, mã có thể nằm trong .text, dữ liệu chỉ đọc trong .rodata và dữ liệu có thể ghi trong .data.
- **Segment** là đơn vị mô tả vùng cần nạp hoặc ánh xạ ở góc nhìn của loader. Một segment có thể bao gồm nội dung từ nhiều section.

Trong ELF, section header table mô tả các section; program header table mô tả các segment mà loader quan tâm. Với tệp thực thi ELF, loader chủ yếu dựa vào program header để ánh xạ các vùng vào bộ nhớ. Không phải mọi tệp ELF đều cần section header table khi chạy.

PE tổ chức nội dung thành các section trong section table. Loader Windows dùng thông tin header và section để ánh xạ các vùng vào bộ nhớ theo đặc tính của từng section. Cách gọi và chi tiết cấu trúc khác ELF, nên không nên coi section của hai định dạng là các cấu trúc giống hệt nhau.

### File offset, địa chỉ ảo và địa chỉ thực

Một byte trong tệp có **file offset**: vị trí tính từ đầu tệp. Khi được nạp, byte đó có thể xuất hiện tại một địa chỉ trong không gian địa chỉ ảo của tiến trình. CPU phát sinh địa chỉ ảo; phần cứng quản lý bộ nhớ và hệ điều hành phối hợp ánh xạ nó đến trang vật lý khi cần.

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| File offset | Vị trí byte trong tệp trên thiết bị lưu trữ. |
| Virtual address (VA) | Địa chỉ trong không gian địa chỉ của tiến trình. |
| Physical address | Địa chỉ vị trí trong bộ nhớ vật lý sau khi dịch địa chỉ. |

Địa chỉ trong tệp không nhất thiết bằng địa chỉ khi chạy. Loader có thể ánh xạ một vùng tại địa chỉ khác, đặc biệt khi dùng ASLR (*Address Space Layout Randomization*). Một định dạng cần có quy tắc để liên hệ vị trí dữ liệu trong tệp với địa chỉ ảo và xử lý các tham chiếu phụ thuộc địa chỉ.

### Symbol và relocation

**Symbol** là tên đại diện cho một thực thể như hàm, biến hoặc đối tượng dữ liệu. Trong quá trình biên dịch, một tệp có thể tham chiếu symbol được định nghĩa ở tệp khác. Linker cần tìm địa chỉ của symbol đó và cập nhật các vị trí trong mã hoặc dữ liệu đang trỏ đến nó.

**Relocation** là thông tin mô tả vị trí cần được điều chỉnh và cách tính giá trị mới. Ví dụ, lệnh gọi hàm có thể chứa trường địa chỉ tương đối; linker hoặc loader sẽ tính độ lệch từ vị trí lệnh đến hàm đích rồi ghi giá trị thích hợp. Có nhiều loại relocation khác nhau tùy kiến trúc, định dạng và kiểu liên kết.

### Vùng mã và dữ liệu

Các vùng thường gặp trong chương trình:

| Vùng | Nội dung điển hình | Đặc tính khi chạy |
|---|---|---|
| .text | Lệnh máy. | Thường đọc và thực thi, không cần ghi. |
| .rodata | Hằng số và chuỗi chỉ đọc. | Thường chỉ đọc. |
| .data | Biến toàn cục hoặc static đã khởi tạo. | Đọc và ghi. |
| .bss | Biến toàn cục hoặc static chưa khởi tạo hoặc khởi tạo bằng 0. | Đọc và ghi; vùng nhớ được cấp phát và khởi tạo về 0 khi nạp. |

Tên section là quy ước thông dụng, không phải tất cả định dạng hoặc tệp đều phải có đầy đủ các tên trên. Một số section chỉ phục vụ linker hoặc debug, không cần được ánh xạ vào bộ nhớ khi chương trình chạy.

## 4. ELF là gì?

ELF (*Executable and Linkable Format*) là định dạng nhị phân phổ biến trên Linux và nhiều hệ thống Unix-like. ELF được dùng cho tệp đối tượng, tệp thực thi, thư viện dùng chung và tệp core ghi lại trạng thái tiến trình khi có sự cố.

ELF có thể chứa mã cho nhiều kiến trúc. Trường nhận dạng và header cho biết tệp được tạo cho lớp ELF 32-bit hay 64-bit, thứ tự byte, kiến trúc máy và loại tệp. Loader cần kiểm tra những thông tin này trước khi nạp.

### Các loại tệp ELF

Trường e_type trong ELF header phân biệt một số loại chính:

| Giá trị | Tên | Ý nghĩa |
|---|---|---|
| ET_REL | Relocatable file | Tệp đối tượng cần được linker sắp xếp và xử lý relocation. |
| ET_EXEC | Executable file | Tệp thực thi theo mô hình địa chỉ truyền thống. |
| ET_DYN | Shared object | Thường là thư viện dùng chung; cũng được dùng cho executable dạng PIE có thể nạp tại địa chỉ thay đổi. |
| ET_CORE | Core file | Ảnh chụp trạng thái tiến trình phục vụ phân tích lỗi. |

Không thể kết luận rằng mọi ET_DYN đều là thư viện. Tệp thực thi PIE (*Position Independent Executable*) cũng thường dùng ET_DYN để có thể được nạp tại địa chỉ cơ sở thay đổi. Cần xem thêm metadata và cách tệp được sử dụng.

### Cấu trúc tổng thể của ELF

Một tệp ELF thường có ELF header, nội dung các section và có thể có program header table:

~~~text
+------------------------------+
| ELF Header                   |
| - magic, class, endianness    |
| - machine, type, entry point |
| - offsets and table sizes    |
+------------------------------+
| Program Header Table         |
| - segments for loading       |
+------------------------------+
| Section contents             |
| - .text, .rodata, .data      |
| - .bss metadata, symbols     |
| - relocation, debug, etc.    |
+------------------------------+
| Section Header Table         |
| - describes sections         |
+------------------------------+
~~~

Sơ đồ chỉ biểu diễn quan hệ khái niệm. Vị trí và thứ tự thực tế của các bảng, section và vùng dữ liệu phụ thuộc tệp. Một số tệp đã loại bỏ section header table hoặc có bố cục khác với sơ đồ minh họa.

### ELF header

ELF header nằm ở đầu tệp và giúp công cụ nhận diện định dạng. Những trường quan trọng gồm:

- e_ident: nhận diện ELF, lớp 32/64-bit, thứ tự byte và phiên bản.
- e_type: loại tệp như ET_REL, ET_EXEC hoặc ET_DYN.
- e_machine: kiến trúc đích, chẳng hạn x86-64 hoặc AArch64.
- e_entry: địa chỉ điểm vào khi tệp được nạp theo quy tắc tương ứng.
- e_phoff và e_phnum: vị trí và số lượng program header.
- e_shoff và e_shnum: vị trí và số lượng section header.

Điểm vào không nhất thiết là hàm main trong mã nguồn. Với chương trình C/C++ thông thường, điểm vào ở mức ELF thường là mã khởi động runtime; mã này chuẩn bị môi trường rồi mới gọi main.

### Section header table

Section header table mô tả các section và thuộc tính của chúng. Một section header thường cung cấp tên section thông qua string table, loại section, cờ, địa chỉ ảo nếu có, file offset, kích thước và thông tin liên kết với section khác.

Một số section thường gặp:

| Section | Vai trò |
|---|---|
| .text | Mã máy. |
| .rodata | Dữ liệu chỉ đọc. |
| .data | Dữ liệu đã khởi tạo và có thể ghi. |
| .bss | Mô tả vùng dữ liệu chưa khởi tạo; thường không chiếm số byte tương ứng trong tệp. |
| .symtab | Bảng symbol thường phục vụ liên kết và phân tích. |
| .strtab | Chuỗi tên symbol. |
| .dynsym | Bảng symbol cần cho liên kết động. |
| .dynstr | Chuỗi tên liên quan đến symbol động. |
| .rela.* hoặc .rel.* | Thông tin relocation. |
| .dynamic | Thông tin phục vụ liên kết động. |
| .debug_* | Thông tin gỡ lỗi, thường không cần cho việc chạy thông thường. |

Tên section có thể thay đổi hoặc bị lược bỏ. Một tệp đã strip có thể không còn symbol và debug information thông thường, nhưng vẫn có thể chạy nếu metadata cần thiết cho loader còn đầy đủ.

### Program header table và segment

Program header table mô tả các segment. Mỗi program header cho biết loại segment, quyền truy cập, vị trí trong tệp, địa chỉ ảo, kích thước dữ liệu trong tệp và kích thước vùng nhớ sau khi nạp.

Một số loại program header:

| Loại | Vai trò |
|---|---|
| PT_LOAD | Mô tả vùng cần ánh xạ vào không gian địa chỉ tiến trình. |
| PT_INTERP | Chỉ ra đường dẫn đến dynamic linker nếu chương trình yêu cầu. |
| PT_DYNAMIC | Chứa thông tin phục vụ liên kết động. |
| PT_NOTE | Chứa ghi chú hoặc metadata bổ sung. |
| PT_TLS | Mô tả vùng dữ liệu dùng cho thread-local storage. |
| PT_GNU_STACK | Trên hệ sinh thái GNU, mang thông tin về thuộc tính stack, chẳng hạn yêu cầu stack có thực thi hay không. |

Với PT_LOAD, p_offset là vị trí bắt đầu trong tệp, p_vaddr là địa chỉ ảo mục tiêu theo mô hình ELF, p_filesz là số byte có nội dung trong tệp và p_memsz là kích thước vùng nhớ cần có. Nếu p_memsz lớn hơn p_filesz, phần còn lại được khởi tạo bằng 0; đây là cách phổ biến để biểu diễn vùng như .bss.

Quyền của segment thường thể hiện khả năng đọc, ghi và thực thi. Việc tách mã thực thi khỏi dữ liệu có thể ghi giúp áp dụng nguyên tắc trang mã không cần ghi và trang dữ liệu không cần thực thi. Loader cùng cơ chế bộ nhớ ảo thiết lập quyền trang phù hợp khi ánh xạ.

### Liên kết động trong ELF

Một chương trình ELF liên kết động thường chứa thông tin trong .dynamic và các cấu trúc liên quan để loader biết cần thư viện nào, tìm symbol ở đâu và xử lý relocation nào. PT_INTERP có thể chỉ ra dynamic linker, chẳng hạn một đường dẫn đến trình nạp động dành cho kiến trúc và môi trường cụ thể.

Dynamic linker nạp các thư viện phụ thuộc, ánh xạ các segment của chúng, giải quyết symbol và thực hiện relocation cần thiết. Một số tham chiếu hàm có thể được giải quyết lười (*lazy binding*) thông qua PLT (*Procedure Linkage Table*) và GOT (*Global Offset Table*); cấu hình khác có thể yêu cầu giải quyết sớm. Chi tiết phụ thuộc kiến trúc, ABI và tùy chọn liên kết.

Một chương trình có thể liên kết thành công nhưng không chạy được nếu thư viện cần thiết không tồn tại, sai kiến trúc, không tương thích ABI hoặc không được tìm thấy theo quy tắc của loader. Đây là lỗi ở giai đoạn nạp hoặc liên kết động, không nhất thiết là lỗi cú pháp hay lỗi biên dịch.

## 5. PE là gì?

PE (*Portable Executable*) là định dạng ảnh thực thi được dùng trong Windows cho các chương trình và thư viện như EXE và DLL. Họ định dạng này dựa trên cấu trúc COFF (*Common Object File Format*); các tệp đối tượng COFF cũng được dùng làm đầu vào cho linker.

PE hỗ trợ thông tin về kiến trúc, section, điểm vào, địa chỉ cơ sở, import, export, relocation, tài nguyên, ngoại lệ và các bảng dữ liệu khác mà loader hoặc công cụ hệ thống cần sử dụng.

### Cấu trúc tổng thể của PE

Một tệp PE điển hình có bố cục khái quát:

~~~text
+----------------------------------+
| DOS Header                       |
| - begins with MZ                 |
| - e_lfanew points to PE header   |
+----------------------------------+
| DOS Stub                         |
+----------------------------------+
| PE Signature: "PE\0\0"           |
+----------------------------------+
| COFF File Header                 |
| - machine, section count, flags |
+----------------------------------+
| Optional Header                  |
| - PE32 or PE32+                  |
| - entry point, image base        |
| - alignments, image size         |
| - data directories               |
+----------------------------------+
| Section Table                    |
+----------------------------------+
| Section Data                     |
| - .text, .rdata, .data, etc.     |
+----------------------------------+
~~~

Đây là sơ đồ khái niệm; kích thước và vị trí cụ thể phụ thuộc loại PE32 hay PE32+, số section và các trường trong header. Trường e_lfanew trong DOS header cho biết vị trí bắt đầu PE signature và các header theo sau.

### DOS header và PE signature

Tệp PE thường bắt đầu bằng hai byte nhận dạng MZ. DOS header có trường e_lfanew trỏ đến PE signature. Phần DOS stub có thể chứa thông báo hoặc mã tương thích rất đơn giản cho môi trường DOS cũ; hệ điều hành Windows hiện đại dùng PE header để xử lý ảnh thực thi.

PE signature là chuỗi byte PE theo sau bởi hai byte 0. Nó giúp công cụ xác định vị trí PE header. Nếu chữ ký hoặc offset không hợp lệ, tệp có thể bị từ chối hoặc được xem là tệp hỏng.

### COFF file header

COFF header mô tả thông tin cơ bản của ảnh, bao gồm:

- Machine: kiến trúc đích, ví dụ AMD64 hoặc ARM64.
- NumberOfSections: số section trong section table.
- TimeDateStamp: trường dấu thời gian theo định dạng COFF; cách diễn giải có thể phụ thuộc công cụ tạo tệp.
- SizeOfOptionalHeader: kích thước optional header.
- Characteristics: các cờ mô tả đặc điểm tệp.

### Optional header

Tên gọi optional header có thể gây hiểu nhầm: với ảnh thực thi PE thông thường, phần này rất quan trọng và thường bắt buộc để loader hiểu cách nạp ảnh. Nó có hai dạng chính:

- PE32, thường dùng cho ảnh 32-bit.
- PE32+, thường dùng cho ảnh 64-bit.

Một số trường đáng chú ý:

| Trường | Vai trò |
|---|---|
| AddressOfEntryPoint | RVA của điểm vào trong ảnh. |
| ImageBase | Địa chỉ cơ sở ưu tiên mà ảnh mong muốn được nạp. |
| SectionAlignment | Căn chỉnh section trong bộ nhớ. |
| FileAlignment | Căn chỉnh dữ liệu section trong tệp. |
| SizeOfImage | Kích thước tổng thể của ảnh sau khi ánh xạ vào bộ nhớ. |
| SizeOfHeaders | Kích thước phần header được tính trong ảnh. |
| Subsystem | Loại môi trường hệ thống mà ảnh hướng đến, ví dụ giao diện Windows hoặc console. |
| DllCharacteristics | Các cờ liên quan đến đặc tính nạp và bảo vệ, tùy phiên bản và công cụ. |

### RVA, VA và ImageBase

PE dùng **RVA** (*Relative Virtual Address*) để biểu diễn địa chỉ tương đối so với ImageBase. Địa chỉ ảo thực tế khi ảnh được nạp thường được tính:

~~~text
VA = ActualLoadBase + RVA
~~~

ActualLoadBase có thể bằng ImageBase nếu vị trí mong muốn còn trống và chính sách nạp cho phép. Nếu ảnh được nạp ở vị trí khác, loader có thể cần áp dụng base relocation nếu ảnh có thông tin relocation phù hợp. ASLR có thể làm vị trí nạp thay đổi để gây khó khăn cho việc dự đoán địa chỉ.

RVA không phải file offset. Muốn tìm byte tương ứng trong tệp, công cụ phải xác định section chứa RVA đó rồi chuyển đổi dựa trên VirtualAddress và PointerToRawData cùng các kích thước section. Header và dữ liệu chưa được lưu dưới dạng raw bytes trong tệp có thể cần xử lý riêng.

### Section table và các section thường gặp

Section table mô tả từng section, thường gồm tên, VirtualSize, VirtualAddress, SizeOfRawData, PointerToRawData, các cờ và thông tin relocation/line number nếu có.

| Section thường gặp | Nội dung phổ biến |
|---|---|
| .text | Mã máy thực thi. |
| .rdata | Dữ liệu chỉ đọc, hằng số và một số bảng. |
| .data | Dữ liệu đã khởi tạo có thể ghi. |
| .bss | Dữ liệu chưa khởi tạo hoặc vùng cần cấp phát khi chạy; cách biểu diễn cụ thể phụ thuộc công cụ. |
| .idata | Dữ liệu import, mô tả thư viện và symbol cần nhập. |
| .edata | Dữ liệu export do DLL cung cấp. |
| .rsrc | Tài nguyên như biểu tượng, hộp thoại, chuỗi hoặc dữ liệu giao diện. |
| .reloc | Thông tin base relocation. |

Tên section là quy ước thường thấy. Chúng có thể khác, được gộp hoặc bị đổi tên; loader dựa vào metadata và cờ section chứ không chỉ dựa vào tên dễ đọc.

### Data directories, import và export

Optional header có các data directory trỏ đến cấu trúc quan trọng bên trong ảnh. Các directory có thể mô tả import, export, resource, exception, security, base relocation, TLS và các bảng khác.

**Import table** cho biết ảnh cần sử dụng thư viện nào và các hàm hoặc symbol nào từ thư viện đó. Loader Windows nạp các DLL cần thiết và điền các địa chỉ hàm đã giải quyết vào Import Address Table (IAT). Mã chương trình có thể gọi qua các ô địa chỉ trong IAT.

**Export table** mô tả những hàm hoặc symbol mà DLL cung cấp cho ảnh khác. Việc liên kết import/export cho phép chương trình sử dụng chức năng từ DLL mà không cần sao chép toàn bộ mã thư viện vào EXE.

Nếu DLL không tìm thấy, sai kiến trúc hoặc thiếu symbol được yêu cầu, tiến trình có thể thất bại khi nạp. Do đó, một tệp EXE hợp lệ về cấu trúc vẫn có thể không chạy được vì phụ thuộc động không được đáp ứng.

## 6. So sánh ELF và PE

ELF và PE cùng phục vụ mục tiêu mô tả mã, dữ liệu, symbol, relocation và cách nạp chương trình, nhưng tổ chức dữ liệu theo các quy tắc khác nhau.

| Khía cạnh | ELF | PE |
|---|---|---|
| Môi trường thường gặp | Linux và nhiều hệ Unix-like. | Windows. |
| Họ định dạng | ELF cho object, executable, shared object và core. | PE cho EXE, DLL; object COFF là đầu vào liên kết cùng họ. |
| Nhận diện đầu tệp | Magic bytes 0x7F, E, L, F. | Thường bắt đầu MZ, sau đó có PE signature tại vị trí được chỉ ra bởi e_lfanew. |
| Thông tin kiến trúc | ELF header, e_machine và class. | COFF machine field và PE32/PE32+. |
| Tổ chức linker | Section header table, symbol table, relocation sections. | COFF symbols/relocations ở object; section table và các directory trong ảnh PE. |
| Đơn vị nạp chính | Program headers mô tả segments, đặc biệt PT_LOAD. | PE headers, section table và thuộc tính section. |
| Địa chỉ | Địa chỉ ảo và relocation theo ABI ELF; ET_DYN thường hỗ trợ nạp linh hoạt. | RVA tương đối với ImageBase; base relocation khi cần. |
| Liên kết động | Dynamic section, symbol tables, relocation, PLT/GOT và dynamic linker. | Import/export directories, IAT và DLL loader. |
| Thông tin debug | Có thể dùng DWARF trong các section .debug_*. | Thường dùng CodeView/PDB và thông tin debug liên quan. |

Không nên so sánh trực tiếp một ELF section với một PE section rồi kết luận chúng có vai trò giống hệt. ELF phân biệt rõ section phục vụ linker và segment phục vụ loader; PE có section table cùng các directory và thuộc tính phục vụ việc ánh xạ ảnh. Muốn so sánh đúng cần xét chức năng cụ thể như mã máy, dữ liệu chỉ đọc, import hay relocation.

## 7. Điều gì xảy ra khi loader tạo tiến trình?

Loader thực hiện nhiều công việc phối hợp với hệ điều hành và bộ nhớ ảo. Các bước sau là mô hình khái niệm; trình tự và chi tiết khác nhau giữa ELF/Linux, PE/Windows và các môi trường khác.

1. **Nhận diện và kiểm tra ảnh:** xác định định dạng, kiến trúc, loại tệp, quyền thực thi và các thông tin header cần thiết.
2. **Tạo không gian địa chỉ:** thiết lập không gian địa chỉ ảo mới cho tiến trình, bao gồm các vùng dành cho ảnh chương trình, thư viện, stack, heap và các vùng quản lý khác.
3. **Ánh xạ ảnh chương trình:** ánh xạ các segment ELF hoặc section PE vào địa chỉ ảo, thiết lập quyền đọc/ghi/thực thi và căn chỉnh cần thiết.
4. **Chuẩn bị dữ liệu khởi tạo:** phần dữ liệu có trong tệp được ánh xạ hoặc nạp; vùng chưa khởi tạo được cấp phát và khởi tạo theo quy tắc định dạng.
5. **Xử lý địa chỉ và thư viện:** áp dụng relocation khi cần, nạp thư viện phụ thuộc và giải quyết symbol động.
6. **Thiết lập môi trường ban đầu:** chuẩn bị stack, tham số dòng lệnh, biến môi trường, dữ liệu khởi tạo runtime và các cấu trúc mà chương trình cần.
7. **Chuyển đến điểm vào:** thiết lập trạng thái CPU ban đầu và chuyển quyền điều khiển đến entry point phù hợp.

### Ánh xạ file vào bộ nhớ

Hệ điều hành thường dùng cơ chế bộ nhớ ảo để ánh xạ vùng của tệp vào không gian địa chỉ tiến trình. Nhờ đó, không nhất thiết phải đọc toàn bộ tệp vào RAM ngay lập tức. Các trang có thể được nạp khi tiến trình truy cập chúng (*demand paging*), tùy chính sách hệ điều hành và loại vùng nhớ.

Một vùng mã có thể được ánh xạ chỉ đọc và thực thi; vùng dữ liệu có thể được ánh xạ đọc/ghi nhưng không thực thi. Các trang có thể được chia sẻ giữa nhiều tiến trình nếu cùng ánh xạ một thư viện hoặc phần mã không thay đổi. Khi tiến trình ghi vào trang dùng cơ chế copy-on-write, hệ điều hành có thể tạo bản sao riêng cho tiến trình đó.

Các quyền trang là một phần của bảo vệ bộ nhớ. NX/DEP giúp ngăn thực thi mã từ vùng không được đánh dấu thực thi. ASLR làm thay đổi vị trí nạp của các vùng để giảm khả năng đoán địa chỉ. Các cơ chế này hỗ trợ giảm rủi ro khai thác, nhưng không thay thế kiểm tra đầu vào, phân quyền hoặc sửa lỗi phần mềm.

### Điểm vào và hàm main

Điểm vào được khai báo trong metadata tệp là địa chỉ mà quá trình nạp sẽ chuyển quyền điều khiển đến theo quy tắc nền tảng. Trong nhiều chương trình C/C++, entry point thường thuộc runtime startup code. Runtime thiết lập môi trường thư viện, xử lý khởi tạo toàn cục và sau đó gọi hàm main. Khi main trả về, runtime có thể thực hiện dọn dẹp và chuyển giá trị trả về thành trạng thái kết thúc tiến trình.

Vì vậy, entry point trong ELF hoặc PE không nên được hiểu đơn giản là địa chỉ của hàm main trong mã nguồn. Trình biên dịch, runtime và linker cùng quyết định chuỗi khởi động cụ thể.

## 8. Liên kết động và quản lý thư viện

Liên kết động giúp nhiều chương trình dùng chung thư viện trong bộ nhớ và cho phép cập nhật một thư viện mà không cần đóng gói lại toàn bộ mã thư viện vào từng chương trình. Tuy nhiên, chương trình phải tìm được đúng thư viện và giao diện nhị phân phải tương thích.

### Thư viện được tìm như thế nào?

Quy tắc tìm thư viện phụ thuộc hệ điều hành, định dạng, loader, cấu hình và môi trường. Các yếu tố có thể gồm đường dẫn được ghi trong tệp, thư mục hệ thống, cache thư viện, biến môi trường, manifest hoặc cơ chế tìm kiếm đặc thù của nền tảng.

Không nên dựa vào thư mục làm việc hiện tại hoặc một biến môi trường không được kiểm soát để tìm thư viện quan trọng trong ứng dụng đặc quyền. Nếu kẻ tấn công có thể đặt một thư viện giả vào vị trí được ưu tiên, chương trình có thể nạp mã ngoài ý muốn.

### Tương thích ABI

ABI (*Application Binary Interface*) quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân, gồm quy ước gọi hàm, cách truyền tham số, bố trí dữ liệu, tên symbol, cách xử lý ngoại lệ và các quy tắc liên quan. Hai thư viện có cùng tên hàm ở mã nguồn vẫn có thể không tương thích ABI nếu khác kiến trúc, quy ước gọi, phiên bản symbol hoặc cách bố trí kiểu dữ liệu.

Lỗi thiếu symbol, symbol version không phù hợp, DLL sai kiến trúc hoặc runtime không tương thích thường xuất hiện ở bước liên kết hoặc nạp động. Cần phân biệt chúng với lỗi logic xảy ra sau khi chương trình đã bắt đầu chạy.

## 9. Quan sát và phân tích tệp

Có thể dùng các công cụ phân tích nhị phân để kiểm tra metadata mà không cần chạy tệp. Công cụ phù hợp phụ thuộc hệ điều hành và định dạng.

### Trên Linux và hệ Unix-like

~~~bash
file program
readelf -h program
readelf -S program
readelf -l program
readelf -d program
readelf -Ws program
objdump -x program
~~~

Ý nghĩa ở mức khái niệm:

- file nhận diện loại tệp dựa trên nội dung.
- readelf -h hiển thị ELF header.
- readelf -S liệt kê section.
- readelf -l hiển thị program header và segment.
- readelf -d hiển thị thông tin liên kết động.
- readelf -Ws hiển thị bảng symbol.
- objdump có thể hiển thị header, section và nội dung disassembly tùy tùy chọn.

### Trên Windows

Các công cụ như dumpbin, link và công cụ phân tích PE trong Windows SDK hoặc Visual Studio có thể hiển thị header, section, import, export và symbol. Ví dụ:

~~~powershell
dumpbin /headers program.exe
dumpbin /sections program.exe
dumpbin /imports program.exe
dumpbin /exports library.dll
~~~

Các lệnh trên chỉ là ví dụ cho môi trường có cài công cụ tương ứng. Tên tùy chọn và đầu ra có thể thay đổi theo phiên bản công cụ.

### Đọc kết quả theo câu hỏi

Khi phân tích một tệp, nên đặt câu hỏi cụ thể:

- Tệp được tạo cho kiến trúc nào và 32-bit hay 64-bit?
- Đây là object, executable, shared library hay loại tệp khác?
- Điểm vào ở đâu?
- Có những vùng mã và dữ liệu nào?
- Segment hoặc section nào được phép ghi hay thực thi?
- Tệp phụ thuộc thư viện nào?
- Có symbol chưa giải quyết hoặc relocation nào cần xử lý?
- Định dạng có metadata debug không?
- Vì sao loader có thể từ chối tệp?

Không nên kết luận một tệp an toàn chỉ vì header hợp lệ hoặc antivirus không cảnh báo. Phân tích định dạng cho biết cách tệp được cấu trúc và nạp; nó không chứng minh mã bên trong không độc hại.

## 10. Lỗi thường gặp trong biên dịch, liên kết và nạp

| Triệu chứng | Giai đoạn có thể liên quan | Hướng kiểm tra |
|---|---|---|
| Undefined reference hoặc unresolved external symbol | Liên kết | Kiểm tra tệp đối tượng/thư viện đầu vào, tên symbol, thứ tự liên kết và kiến trúc. |
| Wrong format hoặc bad executable format | Nhận diện/nạp | Kiểm tra magic, loại tệp, kiến trúc và hệ điều hành đích. |
| Cannot open shared object hoặc DLL not found | Nạp động | Kiểm tra phụ thuộc, đường dẫn tìm kiếm và cấu hình môi trường. |
| Symbol not found hoặc entry point not found | Liên kết động | Kiểm tra phiên bản thư viện, export/import và ABI. |
| Permission denied | Quyền hệ thống tệp hoặc chính sách thực thi | Kiểm tra quyền tệp, mount option, chính sách bảo mật và vị trí chạy. |
| Segmentation fault hoặc access violation sau khi bắt đầu chạy | Thực thi | Phân tích địa chỉ truy cập, quyền trang, con trỏ, stack và lỗi bộ nhớ. |

Một lỗi có thể xuất hiện ở nhiều giai đoạn. Ví dụ, thư viện sai kiến trúc có thể bị linker từ chối khi xây dựng hoặc bị loader từ chối khi chạy. Cần xác định thông báo lỗi xuất hiện tại thời điểm nào trước khi chọn hướng xử lý.

## 11. Các nguyên tắc bảo mật liên quan đến tệp thực thi

Định dạng nhị phân và quy trình nạp chương trình cũng là một phần của bề mặt tấn công. Một số nguyên tắc cần quan tâm:

- **Nguồn gốc và tính toàn vẹn:** chỉ cài đặt chương trình từ nguồn đáng tin cậy; xác minh chữ ký hoặc hash theo quy trình phù hợp. Hash chỉ xác nhận nội dung khớp với giá trị tham chiếu; chữ ký số còn hỗ trợ xác minh người ký nếu chuỗi tin cậy được thiết lập đúng.
- **Phụ thuộc phần mềm:** theo dõi thư viện động, phiên bản, nguồn cung cấp và cập nhật bản vá. Một ứng dụng có thể an toàn ở mã riêng nhưng vẫn chịu rủi ro từ thư viện phụ thuộc.
- **Quyền nạp và thực thi:** giới hạn ai được cài đặt, thay thế hoặc cấu hình đường dẫn thư viện; tránh để ứng dụng đặc quyền nạp mã từ thư mục mà người dùng không tin cậy có thể sửa.
- **Phân quyền khi chạy:** chạy tiến trình với quyền tối thiểu để lỗi trong ứng dụng không tự động trở thành quyền quản trị toàn hệ thống.
- **Bảo vệ bộ nhớ:** tận dụng ASLR, NX/DEP, stack protection và các cơ chế bảo vệ phù hợp của nền tảng. Đây là lớp giảm thiểu, không loại bỏ nhu cầu viết mã an toàn.
- **Thông tin debug:** cân nhắc tách symbol và dữ liệu debug khỏi gói triển khai công khai khi chúng làm lộ thông tin nội bộ, nhưng vẫn lưu trữ an toàn để phục vụ chẩn đoán.

## 12. Tự kiểm tra mức độ hiểu

Hãy thử trả lời các câu hỏi sau:

1. Vì sao tệp đối tượng có thể chứa tham chiếu symbol chưa được giải quyết?
2. Linker thực hiện những công việc gì để tạo tệp thực thi từ nhiều tệp đối tượng?
3. Phân biệt static linking với dynamic linking về kích thước tệp, phụ thuộc và cập nhật thư viện.
4. Vì sao ELF có cả section header table và program header table? Loader quan tâm bảng nào khi ánh xạ chương trình?
5. PT_LOAD biểu diễn điều gì? Vì sao p_memsz có thể lớn hơn p_filesz?
6. ET_DYN luôn là thư viện dùng chung hay còn có thể là loại chương trình nào?
7. Trong PE, RVA khác file offset và VA như thế nào?
8. Import Address Table có vai trò gì khi chương trình dùng DLL?
9. Vì sao entry point không nhất thiết trùng với hàm main?
10. Một tệp có cấu trúc PE hợp lệ nhưng vẫn có thể không chạy vì những nguyên nhân nào?

Nếu có thể giải thích mối quan hệ giữa object file, linker, executable, loader, địa chỉ ảo và thư viện động, bạn đã nắm được chuỗi cơ bản từ sản phẩm biên dịch đến tiến trình đang chạy.

## Kết luận

Tệp đối tượng là sản phẩm trung gian chứa mã máy, dữ liệu, symbol và relocation để linker kết hợp các thành phần. Tệp thực thi mô tả chương trình theo cách loader có thể kiểm tra, ánh xạ vào không gian địa chỉ và khởi chạy. Liên kết tĩnh đưa mã thư viện vào ảnh đầu ra; liên kết động để loader tìm và kết nối thư viện khi chạy.

ELF và PE giải quyết các nhu cầu chung bằng cấu trúc riêng. ELF dùng section cho tổ chức và liên kết, program header để mô tả segment nạp; PE dùng header, section table và data directory để mô tả ảnh, import, export và relocation. Khi hiểu file offset, RVA, địa chỉ ảo, symbol và relocation, người học có thể đọc metadata nhị phân, chẩn đoán lỗi liên kết/nạp và hiểu rõ hơn cách hệ điều hành biến một tệp trên đĩa thành tiến trình mà CPU thực thi.
