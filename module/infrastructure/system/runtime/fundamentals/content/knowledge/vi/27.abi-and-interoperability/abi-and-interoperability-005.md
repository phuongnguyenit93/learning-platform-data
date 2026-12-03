# Tên ký hiệu, khả năng nhìn thấy và xuất nhập chức năng

## Mục tiêu học tập

Trong chương **ABI và tương tác** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Hiểu symbol là gì và vì sao tên hàm trong mã nguồn có thể khác tên mà linker hoặc loader nhìn thấy.
2. Phân biệt tên nguồn, tên ký hiệu, linkage, visibility và trạng thái export/import.
3. Mô tả cách symbol được lưu trong object file và thư viện.
4. Hiểu khác biệt giữa symbol nội bộ, symbol có thể liên kết và symbol được xuất ra bên ngoài.
5. Giải thích static linker và dynamic loader tìm, liên kết và giải quyết symbol như thế nào.
6. Nhận biết name mangling, symbol collision, weak symbol và symbol versioning.
7. Hiểu vì sao xuất một hàm chưa đủ để bảo đảm tương tác ABI an toàn giữa các thành phần.
8. Chẩn đoán lỗi unresolved symbol, missing export và không tương thích ABI.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, độc lập với một ngôn ngữ lập trình cụ thể. Symbol có thể đại diện cho hàm, dữ liệu, biến toàn cục, đối tượng TLS hoặc mục tiêu liên kết khác. Ví dụ về ELF, PE/COFF, C ABI và công cụ hệ thống chỉ minh họa các cách triển khai phổ biến; chi tiết phụ thuộc object format, linker, loader, hệ điều hành và nền tảng.

## 1. Vì sao cần tên ký hiệu?

Một chương trình có thể được chia thành nhiều object file và thư viện. Một thành phần cần gọi hàm hoặc truy cập dữ liệu do thành phần khác cung cấp. Khi đó, hệ thống cần một định danh để nối nơi sử dụng với nơi định nghĩa.

Ví dụ, mã nguồn có thể khai báo một hàm tên là:

~~~c
int calculate_total(int quantity, int price);
~~~

Một object file chứa lời gọi tới hàm này có thể chưa biết địa chỉ cuối cùng của hàm. Nó ghi nhận một tham chiếu tới symbol tương ứng. Linker sẽ tìm định nghĩa phù hợp và tạo liên kết tĩnh hoặc để dynamic loader giải quyết khi chương trình được nạp/chạy.

**Symbol (ký hiệu)** là một định danh mà công cụ liên kết hoặc loader dùng để tham chiếu tới một thực thể trong chương trình, chẳng hạn:

- Hàm hoặc điểm vào thực thi.
- Biến toàn cục hoặc đối tượng dữ liệu.
- Dữ liệu thread-local.
- Bảng, descriptor hoặc đối tượng do toolchain công bố.
- Symbol đặc biệt do compiler, assembler hoặc linker tạo ra.

Symbol không nhất thiết là một hàm. Bài này tập trung vào tên symbol và cách công bố hàm, nhưng nhiều quy tắc tương tự cũng áp dụng cho dữ liệu.

## 2. Tên trong mã nguồn và tên symbol không luôn giống nhau

Tên mà lập trình viên viết trong mã nguồn là tên ở cấp ngôn ngữ hoặc module. Compiler có thể biến đổi tên đó trước khi ghi vào object file.

Các nguyên nhân thường gặp:

- Ngôn ngữ hỗ trợ overload, tức nhiều hàm cùng tên nhưng khác tham số.
- Hàm thuộc namespace, module, class hoặc kiểu dữ liệu.
- ABI mã hóa thông tin kiểu, namespace hoặc calling convention vào tên.
- Compiler tạo tên nội bộ cho lambda, template, coroutine hoặc hàm sinh tự động.
- Toolchain thêm prefix hoặc suffix theo quy ước nền tảng.

Quá trình biến đổi tên thành tên symbol thường được gọi là **name mangling** hoặc **name decoration**.

### Ví dụ về overload

~~~text
Tên ở cấp mã nguồn:
    convert(int)
    convert(float)

Tên symbol minh họa:
    _Z7converti
    _Z7convertf
~~~

Hai tên symbol trên chỉ là ví dụ theo một quy ước mangling cụ thể. Không nên tự tạo hoặc hard-code tên đã mangling; compiler và ABI quyết định dạng chính xác.

Name mangling giúp phân biệt các thực thể mà tên nguồn giống nhau nhưng chữ ký hoặc phạm vi khác nhau. Nó cũng có nghĩa tên symbol có thể thay đổi khi thay đổi compiler, ABI, namespace, kiểu tham số hoặc cách khai báo.

### Name mangling không phải mã hóa bảo mật

Tên đã mangling thường vẫn có thể được giải mã một phần bằng công cụ phù hợp. Nó không phải cơ chế che giấu thông tin hay bảo vệ API. Không dùng tên khó đọc như một ranh giới bảo mật.

## 3. Symbol table trong object file

Object file thường chứa một hoặc nhiều bảng symbol. Mỗi mục có thể mô tả:

- Tên symbol hoặc tham chiếu tới chuỗi tên.
- Loại symbol, chẳng hạn function, object hoặc section.
- Binding/linkage, chẳng hạn local, global hoặc weak.
- Visibility.
- Section chứa định nghĩa nếu symbol đã được định nghĩa.
- Giá trị hoặc offset tương ứng.
- Kích thước nếu định dạng và toolchain cung cấp.

~~~mermaid
flowchart TD
    O["Object file"] --> S["Symbol table"]
    O --> R["Relocation records"]
    S --> D["Symbol definitions"]
    S --> U["Undefined references"]
    R --> L["Linker dùng symbol để sửa địa chỉ tham chiếu"]
    D --> L
    U --> L
~~~

Symbol table giúp linker biết object file định nghĩa những gì và đang cần những gì. Relocation record mô tả vị trí cần được linker hoặc loader điều chỉnh khi địa chỉ cuối cùng đã được xác định.

### Định nghĩa và tham chiếu chưa được giải quyết

Một symbol có thể ở một trong các trạng thái:

- **Defined:** object file có định nghĩa symbol.
- **Undefined:** object file sử dụng symbol nhưng chưa định nghĩa; một object hoặc thư viện khác phải cung cấp.
- **Common/tentative:** một số định dạng hoặc toolchain có cách biểu diễn khai báo dữ liệu toàn cục chưa có định nghĩa đầy đủ; linker có thể hợp nhất theo quy tắc riêng.
- **Absolute hoặc special:** symbol có giá trị đặc biệt không gắn với section thông thường.

Tên và trạng thái cụ thể phụ thuộc định dạng object file. Ý tưởng cốt lõi là linker phải nối mọi tham chiếu cần thiết tới định nghĩa phù hợp hoặc báo lỗi nếu không thể giải quyết.

## 4. Linkage: symbol thuộc phạm vi liên kết nào?

Linkage mô tả cách tên được nhận diện giữa các đơn vị biên dịch hoặc object file.

Các thuật ngữ thường gặp:

| Loại | Ý nghĩa khái quát |
| --- | --- |
| **Local/internal linkage** | Symbol chỉ được tham chiếu trong phạm vi object/module hoặc đơn vị liên kết được quy định |
| **Global/external linkage** | Symbol có thể được các object khác tham chiếu khi linker tìm định nghĩa |
| **Weak linkage** | Symbol có mức ưu tiên đặc biệt; có thể được thay thế bởi định nghĩa mạnh hơn theo quy tắc toolchain |

Không nên đồng nhất linkage với visibility. Một symbol có thể có external linkage ở cấp object nhưng bị ẩn khỏi dynamic symbol lookup bên ngoài shared library.

### Internal linkage

Hàm hoặc dữ liệu chỉ dùng trong một thành phần nên có thể được giữ ở phạm vi nội bộ. Điều này giảm nguy cơ xung đột tên và tránh vô tình tạo API liên kết.

~~~c
static int helper(int value)
{
    return value + 1;
}
~~~

Trong ví dụ C phổ biến, từ khóa static ở phạm vi file tạo internal linkage cho hàm. Đây là ví dụ theo ngôn ngữ C; ngôn ngữ khác có thể dùng module visibility hoặc cơ chế khác.

### External linkage

Một hàm được định nghĩa để object khác có thể tham chiếu thường có external linkage:

~~~c
int calculate_total(int quantity, int price)
{
    return quantity * price;
}
~~~

External linkage chỉ nói tới khả năng liên kết giữa các object trong phạm vi linker. Nó chưa bảo đảm hàm được đưa vào export table của shared library hoặc có thể được một module bất kỳ tìm thấy lúc chạy.

### Weak symbol

Một số object format và toolchain hỗ trợ weak symbol. Khi có cả weak definition và strong definition cùng tên, linker có thể ưu tiên strong definition theo quy tắc nền tảng.

Weak symbol có thể hữu ích cho:

- Default implementation có thể được thay thế.
- Hook tùy chọn.
- Một số cơ chế runtime hoặc thư viện hệ thống.

Nhưng quy tắc xử lý weak symbol không đồng nhất giữa mọi nền tảng. Không dùng weak symbol như cơ chế plugin phổ quát hoặc giả định nó luôn hoạt động giống nhau trên mọi linker.

## 5. Visibility: ai có thể nhìn thấy symbol?

**Visibility** mô tả phạm vi mà symbol có thể được tham chiếu hoặc tìm thấy ở các giai đoạn liên kết nhất định.

Trong hệ sinh thái ELF, một số mức visibility phổ biến:

- **Default:** symbol có thể được nhìn thấy từ bên ngoài shared object theo quy tắc dynamic linking thông thường.
- **Hidden:** symbol không được phân giải trực tiếp từ bên ngoài shared object; tham chiếu nội bộ vẫn có thể sử dụng nó.
- **Protected:** symbol có thể được công bố ra bên ngoài, nhưng tham chiếu bên trong shared object có quy tắc ràng buộc riêng đối với định nghĩa đó.
- **Internal:** mức đặc biệt có ý nghĩa phụ thuộc toolchain và nền tảng.

Tên và semantics của visibility trên PE/COFF hoặc các hệ thống khác có thể khác. Không áp dụng nguyên xi các nhãn ELF cho mọi nền tảng.

### Visibility ảnh hưởng gì?

- Symbol nào được dynamic linker tìm thấy từ shared library.
- Symbol nào có thể được module khác tham chiếu trực tiếp.
- Khả năng interposition hoặc thay thế định nghĩa ở một số nền tảng.
- Tối ưu hóa nội bộ của compiler/linker khi biết symbol không bị truy cập từ bên ngoài.
- Kích thước dynamic symbol table và bề mặt API được công bố.

### Hidden không có nghĩa là mã không tồn tại

Một hàm hidden vẫn có thể tồn tại trong machine code và được hàm khác bên trong cùng thư viện gọi. Hidden chỉ giới hạn khả năng nhìn thấy/liên kết theo quy tắc của object format; nó không xóa hàm khỏi chương trình.

## 6. Export và import là gì?

**Export** là công bố symbol để thành phần khác có thể liên kết hoặc tra cứu theo cơ chế của nền tảng.

**Import** là khai báo hoặc ghi nhận rằng thành phần hiện tại cần một symbol được cung cấp từ nơi khác.

Ví dụ:

~~~text
Library A:
    export calculate_total

Application B:
    import calculate_total
    call calculate_total(...)
~~~

Khai báo import trong mã nguồn hoặc metadata không tự tạo ra implementation. Khi build hoặc load, hệ thống phải tìm được symbol tương ứng trong thư viện hoặc module được chỉ định.

### Export không đồng nghĩa public API ổn định

Một symbol được export có thể được công cụ khác tìm thấy, nhưng điều đó không tự cam kết:

- ABI sẽ không thay đổi trong các phiên bản sau.
- Cách gọi hàm và bố trí dữ liệu tương thích.
- Quyền sở hữu bộ nhớ được xác định.
- Hàm an toàn khi gọi đồng thời.
- Hàm có thể được gọi từ mọi thread hoặc mọi thời điểm.

Export là một phần của khả năng liên kết; hợp đồng API/ABI cần được định nghĩa riêng.

## 7. Static linking và dynamic linking

### Static linking

Với static linking, linker lấy mã và dữ liệu cần thiết từ object file hoặc static library rồi kết hợp vào executable hoặc binary đầu ra.

~~~mermaid
flowchart LR
    A["Application object"] --> L["Static linker"]
    B["Static library objects"] --> L
    C["Other object files"] --> L
    L --> E["Executable đã liên kết"]
~~~

Trong trường hợp thông thường, symbol được giải quyết ở thời điểm build. Chương trình không cần dynamic loader tìm implementation từ shared library đó khi chạy.

Ưu điểm:

- Ít phụ thuộc vào việc thư viện động có sẵn khi khởi động.
- Có thể đóng gói triển khai đơn giản hơn.
- Linker có thể tối ưu hoặc loại bỏ phần không dùng theo cấu hình.

Đánh đổi:

- Binary có thể lớn hơn.
- Nhiều executable có thể chứa bản sao của cùng thư viện.
- Cập nhật thư viện thường cần build/triển khai lại executable.
- Static linking không tự bảo đảm mọi dependency hệ thống đã được đóng gói.

### Dynamic linking

Với dynamic linking, executable hoặc shared library giữ thông tin về các dependency và symbol cần được giải quyết khi load hoặc trong quá trình chạy.

~~~mermaid
flowchart TD
    A["Executable"] --> L["Dynamic loader"]
    B["Shared library A"] --> L
    C["Shared library B"] --> L
    L --> R["Resolve imports và relocation"]
    R --> X["Chương trình có thể chạy"]
~~~

Dynamic loader tìm thư viện, nạp chúng vào address space, xử lý relocation và giải quyết các symbol theo quy tắc của nền tảng.

Ưu điểm:

- Nhiều process có thể dùng chung thư viện trong một số điều kiện.
- Có thể cập nhật thư viện độc lập với executable nếu ABI tương thích.
- Hỗ trợ plugin hoặc thành phần được nạp khi chạy.

Đánh đổi:

- Chương trình phụ thuộc vào việc tìm đúng thư viện lúc chạy.
- Sai phiên bản hoặc thiếu symbol có thể khiến load thất bại.
- Có thêm chi phí loader, relocation và quản lý dependency.
- Rủi ro nạp nhầm thư viện nếu search path hoặc môi trường không an toàn.

## 8. Static library, shared library và module được nạp động

Các dạng thư viện phổ biến:

| Dạng | Đặc điểm |
| --- | --- |
| **Static library** | Tập hợp object code được linker đưa vào binary khi build |
| **Shared library** | Mã được liên kết động và có thể được nhiều chương trình sử dụng |
| **Dynamic module/plugin** | Thành phần được ứng dụng hoặc runtime nạp theo yêu cầu, thường qua một entry point hoặc API plugin |

Trên các nền tảng khác nhau, phần mở rộng tệp và cơ chế triển khai khác nhau. Ví dụ, hệ thống ELF thường dùng shared object, Windows dùng DLL, còn macOS dùng dynamic library/bundle theo các định dạng của nền tảng.

Không nên suy ra bản chất static/dynamic chỉ từ phần mở rộng tên file; cần xét định dạng và cách linker/loader sử dụng nó.

## 9. Symbol export table và import table

Một binary có thể chứa thông tin riêng về symbol được công bố và symbol cần từ dependency.

### Export table

Export table mô tả các symbol mà binary hoặc shared library cung cấp cho thành phần khác. Thông tin có thể bao gồm tên, ordinal hoặc vị trí/địa chỉ theo định dạng.

Trên PE/COFF, DLL có export directory. Trên ELF, dynamic symbol table và các cấu trúc liên quan phục vụ dynamic linking; cách tổ chức không giống một bảng export duy nhất theo kiểu PE.

### Import table

Import metadata mô tả các symbol hoặc thư viện mà binary cần. Loader dùng thông tin này để tìm dependency và liên kết tham chiếu.

Một symbol có thể:

- Có tên import rõ ràng.
- Được tham chiếu thông qua relocation.
- Được tìm động theo tên tại runtime bằng API tra cứu.
- Được liên kết qua ordinal hoặc cơ chế đặc thù của nền tảng.

Import table là thông tin liên kết, không phải nơi chứa implementation của hàm được import.

## 10. Static linker giải quyết symbol như thế nào?

Ở mức khái niệm, static linker thực hiện các bước:

1. Đọc object file và thư viện đầu vào.
2. Thu thập symbol definition và unresolved reference.
3. Chọn định nghĩa phù hợp theo quy tắc binding, library order và object format.
4. Kiểm tra các symbol còn thiếu hoặc xung đột.
5. Tính layout section và địa chỉ cuối cùng.
6. Áp dụng relocation để cập nhật các tham chiếu.
7. Tạo executable hoặc shared library đầu ra.

~~~mermaid
flowchart TD
    A["Object files / libraries"] --> B["Collect symbol definitions"]
    A --> C["Collect unresolved references"]
    B --> D["Symbol resolution"]
    C --> D
    D --> E{"Đủ định nghĩa và hợp lệ?"}
    E -->|Không| F["Linker error"]
    E -->|Có| G["Layout và relocation"]
    G --> H["Binary output"]
~~~

### Unresolved symbol

Nếu một object cần symbol nhưng không có định nghĩa phù hợp trong các đầu vào hoặc thư viện được linker tìm kiếm, quá trình link có thể thất bại với lỗi undefined/unresolved symbol.

Nguyên nhân thường gặp:

- Quên thêm thư viện hoặc object file vào lệnh link.
- Tên symbol bị mangling khác với tên mà caller yêu cầu.
- Khai báo và định nghĩa khác chữ ký hoặc linkage.
- Symbol bị loại khỏi export/visibility cần thiết.
- Phiên bản thư viện không cung cấp symbol đó.
- Thứ tự hoặc chính sách tìm kiếm thư viện không phù hợp.

Không nên sửa bằng cách đổi tên symbol thủ công trước khi kiểm tra declaration, ABI và dependency thực tế.

## 11. Dynamic loader giải quyết symbol như thế nào?

Khi chương trình khởi động hoặc nạp module động, loader cần:

- Tìm các shared library dependency.
- Kiểm tra định dạng và kiến trúc tương thích.
- Ánh xạ segment vào address space.
- Xử lý relocation.
- Giải quyết symbol import theo quy tắc nền tảng.
- Chạy initialization routine nếu định dạng/runtime quy định.
- Thiết lập trạng thái cần thiết để chương trình tiếp tục.

Symbol có thể được giải quyết ngay khi load hoặc trì hoãn tới lần gọi đầu tiên tùy cơ chế lazy binding và cấu hình. Không phải mọi nền tảng đều dùng cùng chiến lược.

### Symbol lookup scope

Khi có nhiều thư viện cùng chứa tên symbol, loader cần một quy tắc xác định định nghĩa nào được dùng. Kết quả phụ thuộc:

- Dependency graph và thứ tự load.
- Global/local lookup scope.
- Symbol visibility và binding.
- Namespace hoặc module isolation.
- Cơ chế interposition của nền tảng.
- Cách nạp module và cờ loader.

Vì vậy, hai thư viện có cùng tên symbol không bảo đảm loader luôn chọn định nghĩa mà tác giả dự kiến.

## 12. Symbol collision và interposition

**Symbol collision** xảy ra khi nhiều thành phần công bố tên symbol trùng nhau nhưng không có ý định dùng chung một định nghĩa hoặc không tương thích.

Hậu quả có thể gồm:

- Linker báo duplicate definition.
- Loader chọn nhầm định nghĩa theo lookup order.
- Một thư viện vô tình thay thế symbol của thư viện khác.
- Plugin dùng symbol nội bộ của host hoặc plugin khác ngoài dự kiến.

**Symbol interposition** là khả năng một định nghĩa symbol khác được chọn hoặc chèn vào quá trình phân giải theo cơ chế của một số nền tảng. Nó có thể được dùng cho instrumentation, profiling hoặc thay thế hàm, nhưng cũng có thể gây hành vi khó dự đoán nếu symbol namespace không được kiểm soát.

### Giảm xung đột

- Giữ symbol nội bộ ở visibility hidden/local khi phù hợp.
- Dùng namespace hoặc prefix có quy ước.
- Chỉ export API cần thiết.
- Tránh dựa vào thứ tự load ngẫu nhiên.
- Dùng module isolation hoặc lookup scope rõ ràng khi nền tảng hỗ trợ.
- Không xem tên symbol nội bộ của dependency là API ổn định.

## 13. Name mangling và tương tác giữa ngôn ngữ

Hai ngôn ngữ có thể dùng quy tắc đặt tên symbol khác nhau. Một ngôn ngữ hỗ trợ overload hoặc namespace có thể mangling tên theo ABI riêng; ngôn ngữ khác có thể mong đợi một tên symbol đơn giản.

Để tạo ranh giới tương tác ổn định, hệ thống thường dùng một ABI đã thống nhất, chẳng hạn một C ABI trên nhiều nền tảng.

Ví dụ minh họa:

~~~c
#ifdef __cplusplus
extern "C" {
#endif

int library_add(int left, int right);

#ifdef __cplusplus
}
#endif
~~~

Trong môi trường C++, khai báo extern "C" yêu cầu dùng language linkage C cho symbol theo quy tắc compiler. Nó thường loại bỏ C++ name mangling cho hàm đó, giúp caller dùng C ABI tìm symbol theo tên phù hợp.

Nhưng extern "C" **không** tự làm mọi kiểu dữ liệu, exception, object layout hoặc ownership trở nên tương thích giữa các ngôn ngữ. Nó chủ yếu giải quyết language linkage/name mangling cho khai báo tương ứng.

## 14. Export hàm không đủ để bảo đảm ABI tương thích

Hai bên tìm thấy cùng một tên symbol vẫn có thể gọi hàm sai nếu không thống nhất ABI.

Caller và callee phải tương thích ít nhất ở các điểm liên quan:

- Calling convention: tham số được truyền qua register hay stack theo quy tắc nào.
- Kiểu và kích thước tham số.
- Thứ tự, alignment và layout của struct.
- Quy tắc trả về giá trị.
- Quyền sở hữu và cách giải phóng bộ nhớ.
- Quy tắc xử lý exception/error.
- Quy tắc callback và function pointer.
- Thread safety và lifetime của object.
- Phiên bản ABI và kiến trúc CPU.

Ví dụ, caller nghĩ hàm nhận một con trỏ tới struct có ba trường, còn callee được build với layout khác. Symbol vẫn có thể được resolve thành công nhưng dữ liệu truyền vào bị diễn giải sai.

### API và ABI

| Khái niệm | Trọng tâm |
| --- | --- |
| **API** | Hợp đồng mà người viết chương trình nhìn thấy: tên hàm, kiểu, ý nghĩa và cách sử dụng |
| **ABI** | Hợp đồng ở mức binary: symbol, calling convention, data layout, alignment, register use, linkage và các quy tắc tương thích |

API có thể giữ nguyên tên và chữ ký nguồn nhưng ABI vẫn thay đổi nếu compiler, cấu trúc dữ liệu, calling convention hoặc quy tắc binary thay đổi.

## 15. Symbol versioning

Khi một shared library phát triển, có thể cần duy trì nhiều phiên bản ABI của cùng một chức năng.

**Symbol versioning** là một cơ chế mà một số nền tảng hỗ trợ để gắn symbol với phiên bản cụ thể. Loader hoặc linker có thể phân biệt phiên bản mà binary yêu cầu với phiên bản thư viện cung cấp.

Lợi ích:

- Cho phép thư viện tiến hóa mà vẫn giữ tương thích với binary cũ.
- Phân biệt ABI cũ và ABI mới.
- Giúp phát hiện dependency không đáp ứng phiên bản cần thiết.

Không phải mọi hệ điều hành hoặc object format đều hỗ trợ cùng cơ chế symbol versioning. Một số nền tảng dùng versioned DLL, framework version, SONAME hoặc quy ước tên/API khác.

### ABI compatibility

Khi thay đổi thư viện, cần xác định:

- Symbol cũ còn tồn tại không?
- Chữ ký binary và calling convention có giữ nguyên không?
- Layout dữ liệu mà caller truyền qua có thay đổi không?
- Hàm mới có cần export thêm không?
- Caller cũ có thể dùng thư viện mới không?
- Caller mới có thể chạy với thư viện cũ không?

Không nên chỉ kiểm tra tên export. Một symbol giữ nguyên tên nhưng đổi ABI có thể gây lỗi runtime hoặc hỏng dữ liệu.

## 16. Nạp và tìm symbol động lúc runtime

Một số ứng dụng cần nạp plugin hoặc module sau khi process đã chạy. Khi đó, ứng dụng có thể:

1. Tìm file module.
2. Yêu cầu OS/runtime nạp module.
3. Tìm một entry point đã quy ước bằng tên symbol.
4. Chuyển symbol thành function pointer hoặc handle tương ứng.
5. Kiểm tra phiên bản giao diện và khởi tạo module.
6. Gọi hàm qua ABI đã thống nhất.
7. Giải phóng module khi không còn code hoặc dữ liệu của nó được sử dụng.

Các API minh họa trên nền tảng:

- Hệ sinh thái POSIX thường có nhóm API như dlopen/dlsym/dlclose.
- Windows có nhóm API như LoadLibrary/GetProcAddress/FreeLibrary.

Tên API khác nhau nhưng mục tiêu chung là nạp module và tìm symbol được công bố.

### Entry point của plugin

Một plugin có thể chỉ export một số symbol ổn định:

~~~text
plugin_get_api_version
plugin_create
plugin_destroy
~~~

Các hàm nội bộ khác được giữ hidden để tránh phụ thuộc ngoài ý muốn. Host gọi entry point, kiểm tra phiên bản, lấy bảng function pointer hoặc interface descriptor rồi sử dụng plugin.

### Vì sao dùng một API table?

Thay vì export hàng trăm hàm riêng lẻ, plugin có thể export một entry point trả về bảng hàm có version và kích thước:

~~~c
struct plugin_api {
    unsigned int abi_version;
    unsigned int struct_size;
    int (*initialize)(void *host_context);
    int (*execute)(const void *input, void *output);
    void (*shutdown)(void);
};

const struct plugin_api *plugin_get_api(unsigned int requested_version);
~~~

Đây là ví dụ minh họa. API table giúp host và plugin thương lượng phiên bản, kiểm tra field có sẵn và mở rộng giao diện có kiểm soát. Hai bên vẫn phải thống nhất ABI của struct, function pointer, ownership và error handling.

## 17. Visibility và export trên các nền tảng

Các nền tảng dùng cơ chế khác nhau:

| Nền tảng/định dạng | Cách công bố symbol thường gặp |
| --- | --- |
| **ELF** | Binding và visibility trong symbol table; dynamic symbol table phục vụ dynamic linking |
| **PE/COFF** | DLL export directory; symbol có thể được công bố qua cơ chế export của toolchain |
| **Mach-O** | Symbol table và export information theo định dạng Mach-O; dynamic loader dùng metadata tương ứng |

Một số ví dụ cấu hình:

- Trong ELF toolchain, visibility default/hidden có thể được đặt ở declaration hoặc compiler option.
- Trên Windows, DLL thường dùng __declspec(dllexport) khi build thư viện và __declspec(dllimport) ở phía sử dụng, hoặc dùng module-definition file/exports theo toolchain.
- Trên một số nền tảng, linker version script có thể giới hạn tập symbol được công bố.

Đây là ví dụ nền tảng, không phải cú pháp dùng chung. Khi viết thư viện đa nền tảng, thường cần macro hoặc file cấu hình riêng cho từng toolchain.

## 18. Công cụ kiểm tra symbol

Khi một symbol không được tìm thấy hoặc thư viện không hoạt động, có thể kiểm tra binary thay vì chỉ đọc mã nguồn.

Một số công cụ thường dùng:

| Công cụ | Mục đích thường gặp |
| --- | --- |
| **nm** | Liệt kê symbol trong object file, executable hoặc library |
| **readelf** | Xem header, section, symbol và relocation của ELF |
| **objdump** | Kiểm tra nội dung object, symbol, relocation và disassembly tùy định dạng |
| **dumpbin** | Xem thông tin object/DLL và export/import trên toolchain Visual C++ |
| **otool** | Xem thông tin Mach-O và dependency trên hệ sinh thái Apple |
| **c++filt** | Demangle tên symbol theo quy ước được hỗ trợ |

Ví dụ lệnh minh họa:

~~~sh
nm -D --defined-only libexample.so
readelf --dyn-syms libexample.so
objdump -T libexample.so
dumpbin /exports example.dll
~~~

Không phải mọi lệnh có sẵn trên mọi hệ điều hành. Cần chọn công cụ đúng định dạng binary.

### Quy trình điều tra một symbol bị thiếu

1. Xác định caller đang yêu cầu chính xác tên symbol nào.
2. Kiểm tra tên đã mangling hay chưa; demangle nếu cần.
3. Kiểm tra thư viện dự kiến có định nghĩa symbol đó không.
4. Kiểm tra symbol có nằm trong dynamic/export table không.
5. Kiểm tra visibility và linkage.
6. Kiểm tra đúng thư viện/phiên bản/kiến trúc đã được nạp.
7. Kiểm tra symbol version hoặc calling convention nếu nền tảng có hỗ trợ.
8. Kiểm tra dependency search path và lookup scope.

## 19. Các lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Undefined reference khi link | Thiếu object/library hoặc tên symbol không khớp | Xem unresolved reference, library order và mangling |
| Symbol not found khi load | Shared library không export symbol cần thiết | Kiểm tra export/dynamic symbol table và phiên bản thư viện |
| Hàm có trong mã nhưng không thấy khi runtime | Internal linkage hoặc hidden visibility | Kiểm tra binding và visibility |
| C caller không tìm thấy hàm C++ | Tên bị C++ mangling | Dùng language linkage phù hợp và thống nhất header |
| Load nhầm implementation | Symbol collision hoặc lookup scope | Kiểm tra dependency graph, thứ tự load và namespace |
| Symbol resolve được nhưng crash khi gọi | ABI mismatch | Kiểm tra calling convention, kiểu, layout, alignment và ownership |
| Binary mới chạy với thư viện cũ bị lỗi | Thiếu symbol/ABI version không tương thích | Kiểm tra version requirement và compatibility |
| Plugin load được nhưng gọi API sai | Entry point hoặc API table không tương thích | Kiểm tra ABI version, struct size và function pointer signature |

## 20. Nguyên tắc thiết kế thư viện và plugin

1. **Chỉ export API cần thiết:** giữ symbol nội bộ ở phạm vi hidden/local khi phù hợp.
2. **Dùng tên ổn định:** quy định namespace/prefix và tránh phụ thuộc tên compiler tự sinh.
3. **Công bố ABI rõ ràng:** ghi calling convention, kiểu dữ liệu, layout và ownership.
4. **Có entry point/version:** plugin nên cho phép host kiểm tra ABI trước khi gọi chức năng.
5. **Tránh lộ symbol implementation:** thay đổi nội bộ sẽ dễ hơn khi không trở thành dependency bên ngoài.
6. **Kiểm tra symbol table trong build:** xác nhận export set đúng với API dự kiến.
7. **Quản lý tương thích phiên bản:** không đổi ABI âm thầm nếu binary cũ cần tiếp tục hoạt động.
8. **Quản lý lifetime của module:** không unload thư viện khi function pointer, object hoặc callback của nó vẫn còn được sử dụng.
9. **Không truyền exception tùy tiện qua ABI:** dùng error code hoặc cơ chế được hai phía thống nhất.
10. **Kiểm thử bằng caller độc lập:** build một chương trình nhỏ chỉ dùng public ABI để phát hiện phụ thuộc nội bộ ngoài ý muốn.

## 21. Ví dụ tổng hợp

### Ví dụ A — Hàm nội bộ không được export

Một shared library có hàm public gọi helper nội bộ. Helper vẫn có trong machine code nhưng được đặt hidden. Ứng dụng bên ngoài chỉ thấy hàm public.

Đây là cách thu hẹp bề mặt ABI và cho phép đổi helper mà không làm caller bên ngoài phụ thuộc vào nó.

### Ví dụ B — C và C++ cùng dùng một thư viện

Thư viện được viết bằng C++ nhưng cần cung cấp một entry point cho caller C. Hàm export dùng C language linkage và kiểu dữ liệu tương thích C. Các object C++ phức tạp được giữ phía sau opaque handle và thao tác qua các hàm create/use/destroy.

Cách này tránh yêu cầu caller C hiểu layout class, vtable hoặc exception model của C++.

### Ví dụ C — Symbol name giống nhau trong hai plugin

Hai plugin cùng export một tên helper chung. Nếu loader đưa cả hai vào cùng lookup scope, có thể xảy ra collision hoặc lookup ngoài dự kiến. Giải pháp là chỉ export entry point có namespace riêng, giữ helper hidden và dùng lookup scope cô lập nếu nền tảng hỗ trợ.

### Ví dụ D — Symbol có nhưng ABI không khớp

Caller và callee cùng dùng tên symbol do thư viện export, nhưng một bên hiểu tham số là 32-bit còn bên kia dùng 64-bit; hoặc hai bên có cách căn chỉnh struct khác nhau. Loader resolve thành công, nhưng dữ liệu bị diễn giải sai.

Giải pháp là thống nhất ABI, dùng kiểu có kích thước xác định, version API và kiểm tra layout ở build/test.

### Ví dụ E — Plugin được unload quá sớm

Host lưu function pointer tới code trong plugin. Plugin bị unload trong khi một worker vẫn có thể gọi function pointer đó. Lần gọi sau nhảy tới vùng code không còn được ánh xạ hợp lệ.

Host cần quản lý reference/lifetime, dừng callback và worker liên quan, chờ mọi lời gọi hoàn tất rồi mới unload module.

## 22. Bài tập tự kiểm tra

**Câu 1.** Symbol là gì? Nó có nhất thiết đại diện cho một hàm không?

**Gợi ý trả lời:** Symbol là định danh phục vụ liên kết hoặc tra cứu; nó có thể đại diện cho hàm, dữ liệu, TLS hoặc thực thể liên kết khác.

**Câu 2.** Vì sao tên symbol có thể khác tên hàm trong mã nguồn?

**Gợi ý trả lời:** Compiler/toolchain có thể name-mangle hoặc decorate tên để mã hóa namespace, overload, kiểu và quy tắc ABI.

**Câu 3.** External linkage có đồng nghĩa symbol được export từ shared library không?

**Gợi ý trả lời:** Không. External linkage cho phép liên kết giữa object theo quy tắc linker; export/visibility quyết định symbol có được công bố cho dynamic lookup hay không.

**Câu 4.** Hidden visibility có nghĩa hàm bị xóa khỏi binary không?

**Gợi ý trả lời:** Không. Hàm vẫn có thể tồn tại và được gọi nội bộ; hidden giới hạn khả năng nhìn thấy/liên kết từ bên ngoài theo quy tắc nền tảng.

**Câu 5.** Export một hàm có đủ để hai ngôn ngữ gọi nhau an toàn không?

**Gợi ý trả lời:** Không. Hai phía còn phải thống nhất calling convention, kiểu dữ liệu, layout, ownership, error/exception và lifetime.

**Câu 6.** Static linker và dynamic loader giải quyết symbol ở thời điểm nào?

**Gợi ý trả lời:** Static linker làm việc trong quá trình build; dynamic loader xử lý dependency, relocation và symbol khi chương trình/module được nạp hoặc theo cơ chế runtime.

**Câu 7.** Vì sao symbol collision có thể nguy hiểm?

**Gợi ý trả lời:** Nhiều thành phần có cùng tên có thể dẫn tới duplicate definition hoặc loader chọn nhầm implementation theo lookup scope.

**Câu 8.** Vì sao plugin nên có ABI version hoặc API table?

**Gợi ý trả lời:** Host có thể kiểm tra khả năng tương thích, biết các field/hàm được hỗ trợ và mở rộng giao diện có kiểm soát.

**Câu 9.** Vì sao không được unload plugin khi function pointer của nó vẫn còn được dùng?

**Gợi ý trả lời:** Function pointer sẽ trỏ tới code không còn được ánh xạ hợp lệ; cần dừng và chờ mọi lời gọi/callback hoàn tất trước khi unload.

## 23. Ghi nhớ

**Symbol** là định danh mà linker hoặc loader dùng để nối nơi tham chiếu với nơi định nghĩa. Tên symbol có thể khác tên nguồn do name mangling; linkage xác định phạm vi liên kết; visibility quyết định khả năng nhìn thấy ở các phạm vi nhất định; export/import mô tả symbol được công bố hoặc được yêu cầu từ thành phần khác.

Static linker thường giải quyết symbol khi build; dynamic loader tìm dependency, xử lý relocation và giải quyết symbol khi nạp hoặc chạy. **Export thành công không đồng nghĩa ABI tương thích**: hai phía vẫn phải thống nhất calling convention, kiểu và layout dữ liệu, ownership, error handling, version và lifetime. Hãy công bố ít symbol cần thiết, version hóa hợp đồng và kiểm tra symbol table cùng binary thực tế khi chẩn đoán lỗi tương tác.
