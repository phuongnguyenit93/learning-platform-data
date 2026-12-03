# Bảng ký hiệu, tìm kiếm ký hiệu và phân giải tham chiếu

## 1. Vì sao chương trình cần bảng ký hiệu và phân giải tham chiếu?

Một chương trình thường được chia thành nhiều tệp mã, module, object file và thư viện. Khi một phần mã gọi hàm hoặc truy cập dữ liệu do phần khác cung cấp, nó cần biết **địa chỉ hoặc cách định vị thành phần được tham chiếu**. Nhưng địa chỉ cuối cùng thường chưa được biết khi compiler tạo từng object file riêng lẻ. Linker và loader phải kết hợp các phần mã, tìm định nghĩa phù hợp và tính toán những địa chỉ cần thiết.

Đó là vai trò của **symbol (ký hiệu)**, **symbol table (bảng ký hiệu)**, **symbol lookup (tìm kiếm ký hiệu)** và **symbol resolution (phân giải ký hiệu/tham chiếu)**. Bài học thuộc chương **Nạp mã và liên kết** của **RUNTIME_FUNDAMENTALS**; phạm vi là runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.

Ví dụ một module sử dụng chức năng ghi log được cung cấp bởi thư viện:

~~~text
Module A:
    xử lý yêu cầu
    gọi write_log(message)

Module B (thư viện):
    định nghĩa write_log(message)
~~~

Khi biên dịch riêng Module A, compiler có thể biết tên `write_log` và quy ước gọi hàm, nhưng chưa biết địa chỉ cuối cùng của phần mã định nghĩa hàm đó. Object file của A có thể ghi nhận một **tham chiếu chưa được giải quyết**. Linker hoặc dynamic loader sẽ tìm định nghĩa phù hợp, xác định cách liên kết và cập nhật thông tin địa chỉ cần thiết.

Quy trình tổng quát:

~~~mermaid
flowchart TD
    A["Compiler / assembler tạo object file"] --> B["Symbol table + relocation entries"]
    B --> C["Linker thu thập các định nghĩa và tham chiếu"]
    C --> D["Symbol lookup: tìm định nghĩa phù hợp"]
    D --> E{"Đã phân giải được?"}
    E -->|"Không"| X["Báo lỗi liên kết hoặc để tham chiếu cho runtime"]
    E -->|"Có"| F["Tính địa chỉ / offset và áp dụng relocation"]
    F --> G["Executable hoặc shared library"]
    G --> H["Loader / dynamic linker"]
    H --> I["Nạp thư viện, tra cứu và xử lý relocation còn lại"]
    I --> J["Mã có thể gọi hoặc truy cập tham chiếu"]
~~~

Đây là mô hình khái niệm. Có tham chiếu được giải quyết hoàn toàn ở build time, có tham chiếu được xử lý khi nạp, và có tra cứu được thực hiện trong lúc chương trình chạy. Không phải mọi symbol đều tồn tại trong executable cuối cùng; một số symbol chỉ cần trong object file hoặc phục vụ gỡ lỗi.

## 2. Symbol là gì?

**Symbol** là tên hoặc định danh mà công cụ xây dựng hay runtime dùng để đại diện cho một thực thể trong chương trình. Trong ngữ cảnh linker, symbol thường đại diện cho:

- Hàm hoặc điểm bắt đầu của một đoạn mã.
- Biến hoặc vùng dữ liệu.
- Đối tượng, hằng số hoặc dữ liệu được xuất ra từ một module.
- Một điểm vào, nhãn hoặc section đặc biệt mà công cụ cần tham chiếu.
- Một thực thể được import từ thư viện khác nhưng chưa có định nghĩa trong module hiện tại.

Tên symbol thường có thể là tên hàm hoặc biến trong mã nguồn, nhưng không phải lúc nào cũng trùng với tên con người nhìn thấy. Compiler có thể biến đổi tên (**name mangling**), tạo symbol nội bộ, thêm tiền tố/hậu tố hoặc sinh các symbol phục vụ runtime.

### 2.1. Định nghĩa và tham chiếu

Hai khái niệm cơ bản:

- **Symbol definition (định nghĩa):** module cung cấp thực thể tương ứng với symbol, chẳng hạn chứa phần mã của hàm `write_log`.
- **Symbol reference (tham chiếu):** module cần sử dụng thực thể đó, chẳng hạn có lệnh gọi tới `write_log` nhưng không chứa phần định nghĩa.

Ví dụ giả lập:

~~~text
object_A:
    UNDEFINED: write_log
    REFERENCE: call write_log

object_B:
    DEFINITION: write_log
    ADDRESS: vùng mã của hàm write_log
~~~

Nếu linker tìm được một định nghĩa phù hợp trong các object file hoặc thư viện được cung cấp, nó có thể giải quyết tham chiếu. Nếu không, tùy loại liên kết và nền tảng, linker có thể báo lỗi ngay hoặc ghi lại thông tin để dynamic linker xử lý khi chạy.

**Có symbol không đồng nghĩa có một hàm/biến đang được nạp vào RAM.** Symbol có thể chỉ là thông tin trong object file; symbol có thể bị loại bỏ khi tối ưu hoặc strip; một symbol động có thể được giữ lại để phục vụ liên kết runtime.

### 2.2. Symbol không phải địa chỉ

Symbol là **định danh và metadata về thực thể**. Địa chỉ là vị trí cụ thể trong không gian địa chỉ. Một symbol có thể được mô tả bằng section và offset trước khi linker biết địa chỉ cuối cùng.

Ví dụ:

~~~text
Tên symbol: process_record
Section:    .text
Offset:     0x120
~~~

Giá trị `0x120` ở đây là offset tương đối trong section, không phải địa chỉ ảo cuối cùng mà CPU sẽ nhảy tới. Sau khi linker sắp xếp các section và loader ánh xạ image, địa chỉ thực tế có thể được xác định bằng cách kết hợp base address với offset và các quy tắc relocation.

## 3. Bảng ký hiệu lưu thông tin gì?

**Symbol table** là cấu trúc dữ liệu trong object file, executable hoặc shared library, mô tả các symbol mà công cụ cần biết. Tùy định dạng tệp và loại symbol, một entry có thể chứa:

| Trường thông tin | Ý nghĩa |
|---|---|
| **Name** | Tên hoặc định danh symbol |
| **Value** | Giá trị liên quan đến symbol, thường là địa chỉ hoặc offset theo quy tắc định dạng |
| **Size** | Kích thước thực thể nếu được xác định |
| **Type** | Phân loại như function, object/data, section, file hoặc loại đặc biệt |
| **Binding** | Phạm vi liên kết như local, global hoặc weak trong các định dạng hỗ trợ |
| **Visibility** | Quy định symbol có thể được nhìn thấy hoặc tra cứu từ phạm vi nào |
| **Section index** | Section chứa định nghĩa hoặc trạng thái đặc biệt nếu không thuộc section thông thường |
| **Version / auxiliary metadata** | Thông tin bổ sung để phân biệt phiên bản hoặc ngữ nghĩa symbol theo định dạng |

Không phải mọi định dạng đều có đúng những trường trên hoặc dùng tên gọi giống nhau. Đây là cách hiểu khái quát; các định dạng như ELF, PE/COFF và Mach-O có cấu trúc và quy tắc riêng.

### 3.1. Local, global và weak symbol

Trong nhiều hệ thống object file, symbol có thể được phân loại theo **binding**:

| Binding | Ý nghĩa khái quát | Ví dụ tình huống |
|---|---|---|
| **Local** | Chỉ có ý nghĩa trong phạm vi object/module nhất định; không được dùng như định nghĩa toàn cục để giải quyết tham chiếu từ object khác | Hàm trợ giúp nội bộ của một object file |
| **Global/strong** | Định nghĩa có thể được dùng để giải quyết tham chiếu từ các module khác | Hàm API được thư viện cung cấp |
| **Weak** | Định nghĩa có mức ưu tiên hoặc quy tắc xử lý đặc biệt so với strong symbol | Giá trị mặc định có thể bị một định nghĩa strong thay thế trong mô hình hỗ trợ weak |

Quy tắc chọn giữa nhiều định nghĩa phụ thuộc định dạng, linker và tùy chọn build. Trong một số mô hình, hai định nghĩa strong trùng tên gây lỗi; weak có thể được thay thế bởi strong. **Không nên coi quy tắc weak/strong là giống nhau trên mọi nền tảng hoặc mọi loại symbol**.

### 3.2. Symbol được export và import

Ở ranh giới thư viện:

- **Exported symbol** là symbol mà một module/thư viện công bố để thành phần khác có thể liên kết tới.
- **Imported symbol** là symbol mà executable hoặc module cần lấy từ một module khác.

Một thư viện có thể chứa hàng nghìn hàm nội bộ nhưng chỉ export một tập API nhỏ. Việc giới hạn export giúp giảm xung đột tên, ổn định ABI công khai và tránh phụ thuộc vào chi tiết triển khai.

Ví dụ:

~~~text
Library Report:
    EXPORT: create_report
    EXPORT: close_report
    INTERNAL: parse_header
    INTERNAL: allocate_buffer

Application:
    IMPORT: create_report
    IMPORT: close_report
~~~

`parse_header` và `allocate_buffer` vẫn có thể là symbol trong object file, nhưng không nhất thiết được công bố như API động cho ứng dụng bên ngoài.

## 4. Những loại bảng ký hiệu và thông tin symbol thường gặp

### 4.1. Symbol table phục vụ liên kết

Trong giai đoạn build, object file thường chứa thông tin về định nghĩa và tham chiếu để linker:

- Tìm định nghĩa symbol giữa các object file.
- Phát hiện symbol chưa được định nghĩa hoặc định nghĩa trùng.
- Kết hợp các section và tính địa chỉ/offset.
- Áp dụng relocation.
- Quyết định phần mã/dữ liệu nào cần giữ lại theo các tùy chọn tối ưu và loại liên kết.

Sau khi liên kết, một số thông tin symbol chỉ phục vụ linker có thể không còn cần cho quá trình nạp bình thường.

### 4.2. Dynamic symbol table

Một executable hoặc shared library có liên kết động có thể giữ **dynamic symbol table** hoặc cấu trúc import/export tương đương. Loader/dynamic linker dùng thông tin này để:

- Tìm symbol mà thư viện phụ thuộc cần.
- Xác định symbol mà module hiện tại công bố.
- Giải quyết tham chiếu giữa các shared libraries.
- Xử lý relocation động hoặc cập nhật bảng địa chỉ hàm/dữ liệu.

Trong ELF, các tên thường gặp là `.symtab` và `.dynsym`; `.dynsym` chứa tập symbol cần thiết cho liên kết động, còn `.symtab` có thể chứa thông tin phong phú hơn phục vụ linker hoặc công cụ khác. Tên section và chi tiết này là **đặc thù ELF**, không áp dụng nguyên xi cho PE/COFF hoặc Mach-O.

### 4.3. Debug symbols

**Debug symbols** cung cấp thông tin để ánh xạ địa chỉ/lệnh máy trở lại tên hàm, biến, kiểu dữ liệu, dòng mã nguồn và cấu trúc phục vụ debugger. Chúng có thể được lưu riêng, tách khỏi executable hoặc shared library.

Không nên nhầm:

- **Dynamic symbols:** phục vụ liên kết/nạp động.
- **Debug symbols:** phục vụ gỡ lỗi, phân tích stack trace và profiling.
- **Static/linker symbols:** phục vụ quá trình liên kết hoặc tra cứu ở cấp object file.

Một binary đã strip debug symbols vẫn có thể chạy bình thường và vẫn có thể giữ đủ thông tin dynamic linking. Ngược lại, có debug symbols không đảm bảo mọi tham chiếu động đều đã được giải quyết.

### 4.4. Export table và import table trong các định dạng khác

Khái niệm symbol tồn tại ở nhiều định dạng, nhưng cách biểu diễn khác nhau:

| Định dạng | Cấu trúc thường gặp | Mục đích |
|---|---|---|
| **ELF** | `.symtab`, `.dynsym`, hash tables, relocation sections | Symbol cho linker, dynamic linker và công cụ |
| **PE/COFF** | COFF symbol information, export directory, import directory, import address table | Liên kết object file, xác định API xuất/nhập từ DLL |
| **Mach-O** | Symbol table, dynamic symbol table, bind/rebase information, export trie ở các biến thể | Liên kết và nạp trong hệ sinh thái Apple |

Tên gọi và chi tiết thay đổi theo phiên bản định dạng, kiến trúc và toolchain. Điều cần giữ là **cùng một bài toán phân giải tham chiếu có thể được biểu diễn bằng các cấu trúc khác nhau**.

## 5. Tìm kiếm symbol: linker tìm định nghĩa ở đâu?

### 5.1. Tìm trong các object file

Khi liên kết tĩnh hoặc liên kết các object file trực tiếp, linker thu thập các định nghĩa và tham chiếu từ những object file đầu vào. Nếu một object file A tham chiếu `write_log` và object file B định nghĩa `write_log`, linker có thể ghép chúng.

~~~mermaid
flowchart TD
    A["Object A: undefined write_log"] --> L["Static linker"]
    B["Object B: definition write_log"] --> L
    C["Object C: definition parse_record"] --> L
    L --> Q{"Có đúng định nghĩa phù hợp?"}
    Q -->|"Có"| R["Gắn tham chiếu với định nghĩa"]
    Q -->|"Không"| E["Báo unresolved symbol hoặc xử lý theo tùy chọn"]
    R --> O["Executable / library"]
~~~

Việc linker nhìn thấy object file nào phụ thuộc **danh sách đầu vào**, thứ tự và quy tắc xử lý thư viện archive, symbol visibility, versioning và các tùy chọn liên kết.

### 5.2. Tìm trong static library/archive

Static library thường là một archive chứa nhiều object file. Linker có thể sử dụng **index symbol** của archive để biết object file nào có thể cung cấp một symbol đang cần. Trong nhiều toolchain, archive member được lấy vào khi nó giải quyết một tham chiếu chưa được đáp ứng; quy tắc cụ thể và tác động của thứ tự thư viện phụ thuộc linker.

Ví dụ khái niệm:

~~~text
Application.o cần: create_report

libreport.a:
    report_api.o    định nghĩa create_report
    report_parse.o  định nghĩa parse_header
    report_format.o định nghĩa format_output
~~~

Nếu `report_api.o` được kéo vào, nó có thể phát sinh tham chiếu mới tới `parse_header` và `format_output`; linker tiếp tục tìm các định nghĩa cần thiết. Không nhất thiết mọi object file trong archive đều được đưa vào executable.

Đây là lý do **thứ tự truyền static library** có thể ảnh hưởng kết quả ở một số linker: thư viện xuất hiện trước khi tham chiếu được phát hiện có thể không được quét lại tự động, tùy cơ chế. Một số linker có group option hoặc cách xử lý archive khác để giải quyết phụ thuộc vòng.

### 5.3. Tìm trong shared library lúc nạp

Với liên kết động, executable thường chứa thông tin về shared libraries cần thiết và các symbol được import. Khi khởi chạy, dynamic linker:

1. Tìm thư viện theo cơ chế tìm kiếm của nền tảng.
2. Nạp/ánh xạ các thư viện và phụ thuộc bắc cầu.
3. Xây dựng phạm vi tìm kiếm symbol theo quy tắc liên kết động.
4. Tìm định nghĩa phù hợp cho từng symbol import.
5. Xử lý relocation và cập nhật vị trí tham chiếu.

**Thứ tự tìm kiếm và phạm vi symbol không giống nhau trên mọi OS.** Trong ELF, thứ tự phụ thuộc có thể liên quan tới executable, preload, dependency graph, visibility và namespace; Windows có quy tắc tìm DLL và import riêng; Mach-O dùng cơ chế dyld và metadata tương ứng. Không thể suy ra quy tắc chung chỉ từ tên thư viện.

## 6. Phân giải tham chiếu (symbol resolution)

### 6.1. Phân giải là gì?

**Symbol resolution** là quá trình xác định định nghĩa nào đáp ứng một tham chiếu. Quá trình này thường cần:

- Xác định tên hoặc định danh symbol sau các bước biến đổi tên.
- Xác định phạm vi tìm kiếm và các module được phép cung cấp.
- Áp dụng quy tắc binding, visibility, version và loại symbol.
- Chọn một định nghĩa hợp lệ hoặc báo lỗi nếu không tìm được.
- Ghi nhận mối quan hệ giữa vị trí tham chiếu và symbol được chọn để bước relocation có thể sử dụng.

**Lookup** là thao tác tìm ứng viên; **resolution** là kết quả xác định cách tham chiếu được đáp ứng. Trong tài liệu và công cụ, hai thuật ngữ đôi khi được dùng gần nghĩa, nhưng có thể phân biệt như trên để hiểu quy trình.

### 6.2. Những trường hợp kết quả tìm kiếm

| Trường hợp | Hành vi có thể xảy ra |
|---|---|
| Chỉ có một định nghĩa phù hợp | Tham chiếu được gắn với định nghĩa đó |
| Không có định nghĩa | Linker báo lỗi unresolved/undefined symbol, hoặc để runtime xử lý nếu mô hình cho phép |
| Nhiều định nghĩa strong trùng nhau | Thường báo lỗi multiple definition trong nhiều mô hình liên kết tĩnh |
| Có weak và strong definition | Quy tắc ưu tiên của linker/định dạng quyết định kết quả |
| Symbol bị hidden/private | Không thể được tra cứu từ phạm vi bên ngoài theo quy tắc visibility |
| Symbol có version khác nhau | Bộ liên kết có thể yêu cầu đúng version hoặc áp dụng quy tắc tương thích |
| Module chưa được nạp | Dynamic lookup có thể yêu cầu nạp module trước hoặc tìm trong phạm vi hiện tại |

Một symbol cùng tên **không đảm bảo cùng ABI hoặc cùng ngữ nghĩa**. Nếu thư viện mới có cùng tên hàm nhưng thay đổi quy ước gọi, bố trí dữ liệu hoặc hành vi, việc lookup thành công vẫn có thể dẫn đến lỗi ở runtime.

## 7. Name mangling, namespace và symbol version

### 7.1. Vì sao tên trong symbol table có thể khó đọc?

Nhiều hệ thống cho phép nhiều hàm hoặc thực thể có tên nguồn giống nhau nhưng khác namespace, module, kiểu tham số hoặc signature. Toolchain có thể biến đổi tên nguồn thành **mangled name** để mã hóa thông tin cần phân biệt.

Ví dụ giả lập:

~~~text
Tên trong mã nguồn: calculate(int)
Tên symbol sau biến đổi: _Z9calculatei
~~~

Đây chỉ là ví dụ theo một quy ước name mangling cụ thể, không phải tên phổ quát. Một số ABI dùng cách mã hóa khác; một số hàm được xuất theo tên C hoặc tên không mangling để hỗ trợ giao tiếp giữa toolchain.

### 7.2. Visibility và phạm vi symbol

Visibility quy định nơi symbol có thể được nhìn thấy hoặc dùng để phân giải:

- **Default/public:** có thể được export hoặc tra cứu từ phạm vi phù hợp.
- **Hidden/internal:** không được tra cứu từ module bên ngoài theo quy tắc định dạng.
- **Protected hoặc biến thể khác:** có thể thay đổi cách tham chiếu nội bộ và bên ngoài được phân giải, tùy nền tảng.
- **Local/private:** chỉ có ý nghĩa trong module/object file tương ứng.

Giới hạn visibility có thể giảm xung đột tên, thu hẹp API nhị phân công khai, cho phép tối ưu và làm rõ ranh giới module. Nhưng cần cấu hình phù hợp nếu ứng dụng dự định tra cứu symbol bằng tên ở runtime.

### 7.3. Symbol versioning

Thư viện được cập nhật theo thời gian có thể giữ nhiều phiên bản API hoặc ABI. Một số nền tảng cho phép gắn **version** với symbol để executable có thể yêu cầu một phiên bản cụ thể. Điều này giúp phân biệt các định nghĩa cùng tên và hỗ trợ tương thích theo quy tắc của nền tảng.

Versioning không tự làm hai ABI bất kỳ tương thích. Nó chỉ cung cấp thông tin và cơ chế chọn phiên bản; nhà phát triển thư viện vẫn phải duy trì hợp đồng tương thích và kiểm thử.

## 8. Từ symbol tới địa chỉ: relocation

### 8.1. Vì sao cần relocation?

Khi compiler tạo object file riêng lẻ, nó thường không biết:

- Section của object sẽ được linker đặt ở vị trí nào.
- Thư viện động sẽ được loader ánh xạ tại địa chỉ nào.
- Địa chỉ cuối cùng của hàm/dữ liệu được định nghĩa ở object khác.
- Lệnh gọi cần dùng địa chỉ tuyệt đối, offset tương đối với PC hay một cơ chế gián tiếp.

Vì vậy object file có thể chứa **relocation entry**: thông tin cho linker/loader biết vị trí cần điều chỉnh, loại phép tính cần áp dụng và symbol liên quan.

Một relocation entry khái niệm có thể chứa:

| Thành phần | Ý nghĩa |
|---|---|
| **Offset/location** | Vị trí trong section cần cập nhật |
| **Relocation type** | Quy tắc tính giá trị cần ghi, tùy ISA/ABI |
| **Symbol reference** | Symbol mà vị trí này tham chiếu |
| **Addend** | Giá trị cộng thêm nếu loại relocation yêu cầu |

### 8.2. Ví dụ tính relocation đơn giản

Giả sử lệnh cần tham chiếu tới symbol `target`, và kiến trúc dùng **PC-relative offset**. Nếu địa chỉ đích là `S`, vị trí tính tương đối là `P`, addend là `A`, giá trị minh họa có thể có dạng:

\[
R = S + A - P
\]

Trong đó:

- \(S\): địa chỉ symbol đã phân giải.
- \(A\): addend theo loại relocation.
- \(P\): địa chỉ vị trí relocation hoặc vị trí tham chiếu theo quy ước relocation.
- \(R\): giá trị được ghi vào trường lệnh hoặc dữ liệu theo quy tắc ISA/ABI.

**Công thức chính xác phụ thuộc relocation type và kiến trúc.** Một số loại dùng base address, symbol size, GOT entry, PLT stub hoặc phép tính khác. Ví dụ trên chỉ minh họa vì sao linker/loader cần biết địa chỉ symbol và vị trí tham chiếu.

### 8.3. Link-time relocation và load-time relocation

| Loại | Ai xử lý? | Khi nào? |
|---|---|---|
| **Static/link-time relocation** | Static linker | Khi kết hợp object file, trước khi tạo executable/library |
| **Dynamic/load-time relocation** | Dynamic linker/loader | Khi nạp executable hoặc shared library, sau khi biết địa chỉ ánh xạ |
| **Runtime fixup/dynamic lookup** | Runtime hoặc API loader | Khi chương trình yêu cầu nạp module, tra cứu symbol hoặc giải quyết một tham chiếu muộn |

Việc dùng địa chỉ tuyệt đối có thể khó tương thích với ASLR hoặc việc nạp thư viện ở base address thay đổi. Các relocation và cơ chế gián tiếp giúp điều chỉnh tham chiếu theo địa chỉ thực tế mà không phải giả định mọi module luôn được nạp tại cùng một vị trí.

## 9. Cơ chế gián tiếp khi gọi hàm: GOT, PLT và các cấu trúc tương đương

Một số ABI và định dạng executable sử dụng các bảng hoặc stub để hỗ trợ tham chiếu đến symbol động.

### 9.1. Ý tưởng chung

Thay vì ghi cứng địa chỉ hàm vào mọi nơi gọi, mã có thể đi qua một **ô địa chỉ gián tiếp** hoặc **stub**. Dynamic linker cập nhật ô địa chỉ đó khi phân giải symbol; lệnh gọi sau đó đi qua đường dẫn đã được thiết lập.

~~~mermaid
flowchart LR
    C["Mã gọi hàm"] --> P["Stub / PLT entry nếu có"]
    P --> G["Ô địa chỉ gián tiếp / GOT nếu có"]
    G --> F["Địa chỉ hàm trong shared library"]
    L["Dynamic linker"] -->|"Cập nhật ô địa chỉ"| G
~~~

Sơ đồ thể hiện **một kiểu triển khai phổ biến**, không phải mọi nền tảng đều có PLT/GOT.

### 9.2. PLT và GOT trong ELF

Trong một số môi trường ELF:

- **PLT (Procedure Linkage Table)** cung cấp các entry/stub cho lời gọi hàm qua liên kết động.
- **GOT (Global Offset Table)** cung cấp các ô địa chỉ được dùng để truy cập symbol hoặc dữ liệu động.
- Dynamic linker có thể cập nhật GOT entry sau khi tìm được symbol phù hợp.

Với **lazy binding**, việc phân giải một số lời gọi hàm có thể bị trì hoãn tới lần gọi đầu tiên. Entry ban đầu chuyển quyền tới resolver; sau khi phân giải, ô địa chỉ được cập nhật để những lần gọi tiếp theo đi trực tiếp hơn. Với chế độ **eager binding/now**, linker xử lý những tham chiếu đó sớm hơn trong quá trình nạp.

Lazy binding có thể giảm công việc ban đầu nếu một hàm không bao giờ được gọi, nhưng nó chuyển khả năng lỗi sang lần gọi đầu và làm đường đi lần gọi đầu phức tạp hơn. Eager binding có thể phát hiện lỗi sớm hơn nhưng tăng công việc lúc khởi động.

**PLT/GOT là thuật ngữ đặc thù trong các ABI ELF phổ biến**. PE/COFF có Import Address Table và các cơ chế import tương ứng; Mach-O có bind/rebase và cơ chế của dyld. Không nên dùng PLT/GOT làm tên chung cho mọi loader.

## 10. Tìm kiếm symbol ở runtime

### 10.1. Dynamic lookup theo tên

Một ứng dụng có thể nạp plugin hoặc thư viện tùy chọn sau khi đã khởi động. Khi đó, nó có thể yêu cầu loader:

1. Nạp module hoặc tìm module đã nạp.
2. Tìm symbol theo tên/định danh trong phạm vi module.
3. Trả về địa chỉ hoặc handle để chương trình gọi/đọc theo ABI.
4. Giải phóng module khi không còn dùng, theo quy tắc quản lý vòng đời.

Các API cụ thể khác nhau theo OS. Ví dụ, POSIX cung cấp họ API như `dlopen`/`dlsym`/`dlclose` trong môi trường hỗ trợ; Windows có `LoadLibrary`/`GetProcAddress`/`FreeLibrary`. Đây là ví dụ API nền tảng, **không phải cơ chế bắt buộc của mọi runtime**.

### 10.2. Ví dụ plugin

Giả sử ứng dụng hỗ trợ plugin xử lý định dạng:

~~~text
Application:
    module = load_library("plugin_csv")
    create = lookup_symbol(module, "create_plugin")
    plugin = create()
    plugin.process(input)
~~~

Đây là giả mã. Ứng dụng cần biết **tên symbol công khai**, ABI của hàm, kiểu dữ liệu truyền qua ranh giới module, quy tắc sở hữu bộ nhớ và cách xử lý lỗi. Nếu plugin được biên dịch theo ABI khác, lookup có thể thành công nhưng gọi hàm vẫn gây lỗi hoặc hành vi không xác định.

### 10.3. Symbol lookup không phải reflection tổng quát

Symbol lookup thường tìm một định danh trong metadata liên kết của module. **Reflection** là khái niệm rộng hơn: runtime có thể tra cứu kiểu, thuộc tính, phương thức, annotation hoặc metadata cấp cao. Một số runtime hiện thực reflection dựa trên metadata và symbol, nhưng hai khái niệm không đồng nhất.

Một executable đã strip symbol vẫn có thể hỗ trợ reflection nếu runtime giữ metadata riêng. Ngược lại, có symbol table không có nghĩa runtime có đủ thông tin để liệt kê toàn bộ kiểu hoặc trường dữ liệu của ứng dụng.

## 11. Các lỗi phân giải symbol thường gặp

| Lỗi/dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| **Undefined/unresolved symbol** | Không có module cung cấp định nghĩa, thiếu thư viện hoặc symbol không được export | Xác định symbol cần, danh sách object/library và export table |
| **Multiple definition** | Nhiều định nghĩa strong xung đột | Kiểm tra object/archive được đưa vào, binding và phạm vi symbol |
| **Symbol not found at load time** | Shared library thiếu symbol mà executable yêu cầu | Kiểm tra phiên bản library, symbol version, visibility và ABI |
| **Wrong symbol version** | Có tên nhưng không có phiên bản mà consumer yêu cầu | Kiểm tra version metadata và tương thích thư viện |
| **Undefined symbol sau khi nạp plugin** | Plugin hoặc dependency không export API cần thiết | Kiểm tra phạm vi lookup, export và thứ tự nạp |
| **Relocation error/overflow** | Loại relocation không phù hợp, khoảng cách vượt giới hạn hoặc định dạng/ISA sai | Kiểm tra target architecture, relocation type, linker options |
| **Crash khi gọi sau khi lookup thành công** | Sai ABI, signature, calling convention, dữ liệu hoặc module đã bị unload | Kiểm tra hợp đồng nhị phân và vòng đời handle |
| **Chạy nhầm phiên bản thư viện** | Cơ chế tìm kiếm nạp một file khác với mong đợi | Kiểm tra search path, environment, loader diagnostics |

Một lỗi “symbol not found” không nhất thiết xảy ra trong cùng giai đoạn. Nó có thể được phát hiện **khi link**, **khi load**, **khi gọi hàm lần đầu** nếu lazy binding, hoặc **khi plugin lookup** trong runtime.

## 12. Tên symbol, tìm kiếm và rủi ro bảo mật

Symbol lookup và tìm thư viện là một phần của ranh giới tin cậy. Nếu một ứng dụng nạp thư viện từ đường dẫn không an toàn, attacker có thể khiến chương trình nạp **thư viện giả mạo** có cùng tên hoặc cung cấp symbol độc hại.

Các rủi ro có thể gồm:

- **Library search path hijacking:** thư viện bị tìm thấy ở vị trí không đáng tin cậy trước vị trí mong đợi.
- **Symbol interposition:** một định nghĩa khác được chọn thay cho định nghĩa mà chương trình dự kiến, trong các môi trường cho phép cơ chế này.
- **Dependency confusion/version mismatch:** nạp nhầm phiên bản hoặc module không đáp ứng ABI.
- **Plugin loading không kiểm soát:** nạp module không đáng tin cậy với quyền của process chủ.
- **Lộ symbol nội bộ:** export quá nhiều symbol làm mở rộng bề mặt tương tác và ràng buộc ABI ngoài ý muốn.

Một số thực hành giảm rủi ro:

1. Dùng đường dẫn thư viện đáng tin cậy, giới hạn search path và tránh tìm trong thư mục có thể bị người không tin cậy ghi.
2. Giới hạn tập symbol export, định nghĩa API nhị phân rõ ràng.
3. Kiểm tra nguồn gốc, chữ ký hoặc tính toàn vẹn của plugin nếu mô hình triển khai yêu cầu.
4. Quản lý version và ABI; không giả định tên symbol giống nhau đồng nghĩa tương thích.
5. Giải phóng module chỉ khi không còn mã, callback hoặc đối tượng phụ thuộc vào nó.

## 13. Công cụ quan sát symbol và relocation

Các công cụ phụ thuộc định dạng và OS. Trên Linux/ELF, những công cụ thường gặp gồm:

| Công cụ | Mục đích điển hình |
|---|---|
| `nm` | Liệt kê symbol trong object file hoặc binary |
| `readelf -s` | Xem symbol table của ELF |
| `readelf -r` | Xem relocation entries |
| `objdump -t` | Hiển thị symbol table theo khả năng của định dạng |
| `objdump -R` | Hiển thị relocation động trong các trường hợp được hỗ trợ |
| `ldd` | Xem dependency shared library trong môi trường phù hợp; cần thận trọng với binary không tin cậy |

Ví dụ lệnh để **quan sát một ELF đáng tin cậy**:

~~~bash
nm -C app
readelf -Ws app
readelf -r app
objdump -T libexample.so
~~~

`-C` trong `nm` thường yêu cầu demangle tên symbol theo quy tắc toolchain hỗ trợ. Cú pháp và tùy chọn thay đổi giữa phiên bản công cụ. Trên Windows có các công cụ như `dumpbin` để xem export/import; trong hệ sinh thái Apple có `nm`, `otool` và công cụ liên quan Mach-O.

**Không chạy lệnh chẩn đoán trên binary không tin cậy một cách tùy tiện** trong môi trường nhạy cảm. Công cụ phân tích tệp cũng là phần mềm xử lý đầu vào nhị phân; nên dùng phiên bản cập nhật và môi trường thích hợp.

## 14. Ví dụ xuyên suốt: từ object file tới lời gọi thư viện động

Giả sử một ứng dụng có hai module:

~~~text
app.o:
    main_entry:
        call write_log

    undefined symbol:
        write_log

liblog.so:
    exported symbol:
        write_log
~~~

Một quy trình điển hình:

1. **Compiler/assembler** tạo `app.o`, trong đó có symbol tham chiếu tới `write_log` và relocation tại vị trí lệnh gọi.
2. **Static linker** tạo executable và ghi nhận phụ thuộc tới `liblog.so`; nếu liên kết động, nó có thể để symbol import cho dynamic linker.
3. Khi khởi chạy, **loader/dynamic linker** tìm và nạp `liblog.so`, xây dựng phạm vi tra cứu symbol.
4. **Symbol lookup** tìm `write_log` được export và kiểm tra các ràng buộc tương thích theo nền tảng.
5. **Relocation** cập nhật vị trí tham chiếu hoặc bảng gián tiếp để lệnh gọi có thể đến đúng địa chỉ.
6. Khi ứng dụng gọi hàm, CPU thực thi lệnh máy tương ứng; nếu dùng lazy binding, lần gọi đầu có thể kích hoạt resolver trước khi đường gọi được cập nhật.

~~~mermaid
sequenceDiagram
    participant A as app.o / executable
    participant L as Linker / Loader
    participant S as Symbol table / lookup scope
    participant D as liblog.so
    participant C as CPU
    A->>L: Tham chiếu write_log + relocation
    L->>D: Nạp dependency nếu cần
    L->>S: Tìm symbol write_log
    S-->>L: Định nghĩa và thông tin symbol
    L->>A: Áp dụng relocation / cập nhật ô gián tiếp
    A->>C: Gọi địa chỉ đã phân giải
    C->>D: Thực thi mã của write_log
~~~

Sơ đồ mô tả một đường đi minh họa. Tùy nền tảng, static linker có thể giải quyết một phần trước; dynamic linker có thể xử lý lúc nạp hoặc lần gọi đầu; bảng symbol và relocation cũng có định dạng khác nhau.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Symbol chính là địa chỉ RAM.” | Symbol là định danh/metadata; địa chỉ cuối cùng có thể chỉ được xác định sau link/load. |
| “Mọi biến và hàm trong mã nguồn đều còn trong symbol table.” | Tối ưu, nội tuyến, visibility và strip có thể loại bỏ hoặc biến đổi symbol. |
| “Symbol table và debug symbols là một.” | Symbol phục vụ liên kết khác metadata gỡ lỗi; chúng có thể được lưu riêng. |
| “Có tên symbol nghĩa là module đã được nạp.” | Symbol có thể chỉ tồn tại trong object file hoặc metadata trên đĩa. |
| “Linker luôn giải quyết mọi tham chiếu trước khi chạy.” | Dynamic linker hoặc runtime có thể xử lý tham chiếu ở load time hay runtime. |
| “Lookup thành công nghĩa là gọi hàm an toàn.” | Còn phải tương thích ABI, signature, ownership và vòng đời module. |
| “Mọi nền tảng dùng PLT/GOT.” | Đây là cơ chế phổ biến trong một số ABI ELF; nền tảng khác có cấu trúc riêng. |
| “Cùng tên symbol là cùng phiên bản API.” | Version, ABI và ngữ nghĩa có thể khác. |
| “Không có symbol table là chương trình không chạy được.” | Binary có thể đã strip thông tin không cần cho runtime, nhưng vẫn giữ metadata import/export cần thiết. |
| “Thư viện có trong máy thì chắc chắn loader tìm được.” | Search path, phiên bản, kiến trúc, ABI và chính sách nạp quyết định kết quả. |

## 16. Cách tư duy về symbol trong toàn bộ vòng đời

~~~text
  SOURCE / MODULE / OBJECT FILES
               |
       Symbol definitions
       Symbol references
       Relocation entries
               |
        STATIC LINKER
               |
      Lookup + resolution
      Section layout + relocation
               |
   EXECUTABLE / SHARED LIBRARY
               |
       LOADER / DYNAMIC LINKER
               |
  Dependency search + dynamic symbols
       Runtime lookup + relocation
               |
     Địa chỉ / ô gián tiếp hợp lệ
               |
       CPU thực thi lệnh máy
~~~

Khi đọc một lỗi liên kết, hãy tách ba câu hỏi: **symbol nào đang được tham chiếu; phạm vi nào được tìm để cung cấp định nghĩa; và tham chiếu được giải quyết/relocate ở thời điểm nào?** Sau đó kiểm tra thêm visibility, binding, version, ABI, thư viện và kiến trúc.

**Symbol table** cho công cụ biết những định nghĩa và tham chiếu có tên; **symbol lookup** tìm ứng viên trong phạm vi phù hợp; **symbol resolution** xác định định nghĩa đáp ứng tham chiếu; **relocation** điều chỉnh địa chỉ hoặc trường lệnh để mã có thể gọi/đọc đúng vị trí. Các bước có thể xảy ra ở build time, load time hoặc runtime. Hiểu ranh giới này giúp giải thích cách những module riêng rẽ trở thành một chương trình có thể thực thi, mà không phụ thuộc vào một ngôn ngữ lập trình cụ thể.
