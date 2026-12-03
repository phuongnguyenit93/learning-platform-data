# Đường dẫn tìm kiếm thư viện và thứ tự lựa chọn phụ thuộc

## Mục tiêu học tập

Trong chương **Nạp mã và liên kết** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích vì sao chương trình cần tìm và nạp thư viện/phụ thuộc trong lúc khởi động hoặc trong quá trình chạy.
2. Phân biệt **liên kết tĩnh**, **liên kết động**, **tìm tệp thư viện** và **giải quyết ký hiệu**.
3. Đọc thứ tự tìm kiếm phụ thuộc và hiểu ảnh hưởng của đường dẫn nhúng, biến môi trường, cache, thư mục hệ thống và cấu hình loader.
4. Nhận diện khác biệt giữa các nền tảng phổ biến mà không áp dụng một quy tắc tìm kiếm duy nhất cho mọi hệ điều hành.
5. Phân tích lỗi thiếu thư viện, nạp nhầm phiên bản, sai kiến trúc/ABI và xung đột phụ thuộc bắc cầu.
6. Đưa ra cách đóng gói, cấu hình và chẩn đoán giúp việc lựa chọn phụ thuộc có thể dự đoán và tái lập.

> **Phạm vi:** Runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ ELF/Linux, Windows và macOS chỉ minh họa những cơ chế phổ biến. Quy tắc chính xác phụ thuộc định dạng tạo tác, loader, phiên bản hệ điều hành, kiến trúc, chính sách bảo mật và cách triển khai.

## 1. Vì sao runtime phải tìm thư viện?

Một chương trình thường không chứa toàn bộ mã cần dùng. Nó có thể gọi các chức năng được cung cấp bởi thư viện hệ thống, thư viện dùng chung, plugin hoặc thành phần do nhà triển khai phân phối riêng. Khi chương trình bắt đầu hoặc khi một tính năng được gọi, môi trường thực thi phải xác định **thư viện nào đáp ứng yêu cầu**, tìm được tệp phù hợp và thiết lập cách sử dụng mã/dữ liệu trong đó.

Ví dụ, một ứng dụng có thể phụ thuộc vào:

- Thư viện hệ thống để thao tác với tệp, mạng hoặc giao diện hệ điều hành.
- Thư viện dùng chung do sản phẩm đóng gói cùng ứng dụng.
- Plugin được nạp khi người dùng bật một tính năng.
- Thành phần runtime hỗ trợ bộ giải mã, bộ xử lý dữ liệu hoặc engine.
- Một thư viện khác mà thư viện ban đầu lại phụ thuộc vào (phụ thuộc bắc cầu).

Nếu loader không tìm thấy thư viện, tìm thấy tệp nhưng tệp không tương thích, hoặc tìm được thư viện nhưng không giải quyết được ký hiệu cần thiết, chương trình có thể không khởi động hoặc tính năng tương ứng thất bại.

**“Tìm thấy một tệp có tên giống thư viện” chưa đủ để chứng minh đó là phụ thuộc đúng.** Cần xét danh tính thư viện, phiên bản/ABI, kiến trúc, các phụ thuộc tiếp theo, ký hiệu cần dùng và chính sách nạp của nền tảng.

## 2. Các giai đoạn cần phân biệt

Khi nói “tìm thư viện”, có nhiều bước khác nhau thường bị gộp làm một:

| Giai đoạn | Câu hỏi | Ví dụ kết quả |
| --- | --- | --- |
| **Khai báo phụ thuộc** | Chương trình yêu cầu thư viện hoặc chức năng nào? | Tên thư viện, định danh module, phiên bản hoặc import metadata |
| **Tìm tệp / module** | Loader hoặc cơ chế quản lý module tìm ở đâu? | Đường dẫn tệp, package, module đã có trong bộ nhớ |
| **Kiểm tra tương thích** | Tệp được tìm thấy có dùng được không? | Đúng kiến trúc, định dạng, ABI, phiên bản và chính sách |
| **Ánh xạ / nạp** | Nội dung được đưa vào ngữ cảnh chạy thế nào? | Memory mapping, nạp mã, giải nén hoặc tạo module instance |
| **Liên kết / giải quyết ký hiệu** | Tham chiếu tới hàm hoặc dữ liệu được nối với định nghĩa nào? | Địa chỉ hàm, bảng import, relocation hoặc symbol binding |
| **Khởi tạo module** | Thành phần đã nạp cần chuẩn bị trạng thái gì? | Constructor, initializer, đăng ký plugin, tạo tài nguyên |
| **Sử dụng** | Chương trình gọi thành phần ra sao? | Gọi hàm, truy cập dữ liệu, gọi qua interface hoặc dispatch table |

Một thư viện có thể được tìm và nạp thành công nhưng **không cung cấp ký hiệu** mà chương trình cần. Ngược lại, tên thư viện có thể được giải quyết đúng nhưng initializer của nó thất bại do thiếu cấu hình hoặc phụ thuộc khác.

## 3. Liên kết tĩnh và liên kết động

Hai cách phân phối phổ biến có ảnh hưởng trực tiếp đến thời điểm tìm thư viện:

| Đặc điểm | Liên kết tĩnh (static linking) | Liên kết động (dynamic linking) |
| --- | --- | --- |
| Mã thư viện | Các phần cần thiết thường được đưa vào tạo tác cuối cùng khi build/link | Tạo tác giữ thông tin phụ thuộc để loader tìm và nạp thư viện lúc chạy |
| Tìm thư viện khi chạy | Thường không cần tìm lại chính thư viện đã liên kết tĩnh | Cần tìm và kiểm tra thư viện động, trực tiếp hoặc gián tiếp |
| Kích thước phân phối | Có thể lớn hơn do mã được đưa vào tạo tác | Có thể nhỏ hơn cho mỗi ứng dụng nếu thư viện được dùng chung; tổng gói triển khai vẫn phải chứa/đảm bảo phụ thuộc |
| Cập nhật | Thường cần build/phân phối lại tạo tác để nhận phiên bản thư viện mới | Có thể cập nhật thư viện độc lập nếu tương thích và chính sách cho phép |
| Cô lập phiên bản | Mỗi tạo tác có thể mang bản mã riêng; có thể trùng mã giữa nhiều ứng dụng | Có nguy cơ xung đột khi nhiều ứng dụng cần các phiên bản khác nhau |
| Lỗi thường gặp | Thiếu mã khi build, cấu hình linker, license/triển khai hoặc phụ thuộc vẫn được nạp động | Thiếu thư viện, chọn nhầm bản, ABI không tương thích, lỗi phụ thuộc bắc cầu |

**Liên kết tĩnh không đồng nghĩa chương trình không có phụ thuộc runtime.** Chương trình vẫn có thể cần hệ điều hành, driver, dữ liệu, plugin hoặc thư viện động khác. Một tạo tác cũng có thể kết hợp phần mã liên kết tĩnh và phần phụ thuộc động.

## 4. Đường dẫn tìm kiếm là gì?

**Đường dẫn tìm kiếm (search path)** là một hoặc nhiều vị trí mà cơ chế nạp dùng để tìm tệp hoặc module theo tên/định danh phụ thuộc. Vị trí có thể được lấy từ:

- Thông tin gắn trong tạo tác lúc build/link.
- Biến môi trường của tiến trình hoặc người dùng.
- Cấu hình hệ thống hay cache do hệ điều hành quản lý.
- Thư mục ứng dụng, thư mục cài đặt hoặc thư mục thư viện chuẩn.
- Đường dẫn được truyền trực tiếp khi ứng dụng yêu cầu nạp module.
- Quy tắc tìm kiếm riêng của framework, plugin manager hoặc runtime engine.

Một search path thường là **danh sách có thứ tự**. Loader thử các nguồn theo quy tắc của nó; vị trí đứng trước có thể ảnh hưởng thư viện nào được chọn. Tuy nhiên, thứ tự và độ ưu tiên chính xác **không giống nhau giữa các nền tảng** và có thể thay đổi trong chế độ bảo mật đặc biệt.

### Mô hình tìm kiếm khái niệm

~~~mermaid
flowchart TD
    A["Yêu cầu thư viện X"] --> B{"Đã có module phù hợp<br/>trong ngữ cảnh hiện tại?"}
    B -->|Có| C["Dùng module đã nạp<br/>nếu cơ chế cho phép tái sử dụng"]
    B -->|Không| D["Xác định quy tắc tìm kiếm<br/>của loader / runtime"]
    D --> E["Thử các nguồn theo thứ tự<br/>được nền tảng quy định"]
    E --> F{"Tìm được ứng viên?"}
    F -->|Không| G["Lỗi không tìm thấy"]
    F -->|Có| H["Kiểm tra định dạng,<br/>kiến trúc, ABI, phiên bản"]
    H --> I{"Tương thích?"}
    I -->|Không| J["Báo lỗi / thử ứng viên khác<br/>nếu loader hỗ trợ"]
    I -->|Có| K["Nạp / ánh xạ và giải quyết ký hiệu"]
    K --> L{"Phụ thuộc và initializer<br/>đều thành công?"}
    L -->|Có| M["Công bố module để sử dụng"]
    L -->|Không| N["Thất bại khi nạp / khởi tạo"]

~~~

Đây là **mô hình tư duy**, không phải mô tả thuật toán chung của mọi loader. Có loader dừng ở ứng viên đầu tiên rồi báo lỗi tương thích; có cơ chế thử lựa chọn khác; có runtime kiểm tra module đã nạp trước khi tìm trên đĩa. Hãy tra đúng hợp đồng nền tảng khi cần biết chi tiết.

## 5. Tên thư viện và định danh phụ thuộc

Một chương trình có thể yêu cầu thư viện bằng tên tệp, tên logic, soname, install name, module identity, package identity hoặc một định danh khác.

| Dạng định danh | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **Tên tệp** | Tên vật lý được tìm trong thư mục | **libsample.so**, **sample.dll**, **libsample.dylib** |
| **SONAME** | Tên ABI logic mà thư viện ELF công bố để chương trình tham chiếu | **libsample.so.2** |
| **Install name / dylib identity** | Định danh đường dẫn hoặc tên mà Mach-O dùng để tham chiếu thư viện | **@rpath/libsample.dylib** |
| **Module / package name** | Định danh ở cấp framework hoặc runtime quản lý module | Tên module của một engine hay package |
| **Import identity** | Tên thư viện được ghi trong bảng import của một tệp thực thi | Tên DLL trong PE import table |

Không nên dùng tên tệp để suy ra phiên bản hoặc ABI. Ví dụ **libsample.so** có thể chỉ là symlink trỏ tới một phiên bản cụ thể; một tên **sample.dll** có thể được thay thế bởi bản có cùng tên nhưng ABI khác. Cần kiểm tra metadata và giao kèo tương thích, không chỉ so chuỗi tên.

## 6. Thứ tự tìm kiếm trên các nền tảng: phải đọc đúng quy tắc

Các ví dụ sau cho thấy những **nguồn cấu hình phổ biến** và cách chúng tham gia tìm kiếm. Đây không phải bảng ưu tiên áp dụng cho mọi bản phát hành hoặc mọi chế độ chạy.

### ELF trên Linux và các hệ thống tương tự

Với một executable ELF dùng dynamic linker, những cơ chế thường gặp gồm:

- **DT_RPATH / DT_RUNPATH:** metadata đường dẫn được linker ghi trong tạo tác. Chúng có khác biệt về quy tắc ưu tiên và phạm vi ảnh hưởng tới phụ thuộc bắc cầu; không nên coi hai trường này tương đương.
- **LD_LIBRARY_PATH:** biến môi trường có thể thêm thư mục tìm kiếm cho dynamic loader trong các chế độ thông thường. Nó có thể bị bỏ qua hoặc hạn chế trong secure-execution mode.
- **Cache và thư mục hệ thống:** loader có thể sử dụng cache do hệ thống tạo và các thư mục thư viện mặc định được cấu hình.
- **Đường dẫn tuyệt đối hoặc chứa dấu phân cách:** một số yêu cầu có thể được hiểu trực tiếp là tên đường dẫn thay vì tên thư viện cần dò qua các thư mục.

Với **glibc dynamic linker**, thứ tự khái quát cho một dependency được yêu cầu bằng tên **không chứa dấu /** trong chế độ thông thường là:

1. **DT_RPATH** của executable nếu không có **DT_RUNPATH**.
2. **LD_LIBRARY_PATH**, trừ những trường hợp loader bỏ qua biến này vì secure-execution mode.
3. **DT_RUNPATH** của object yêu cầu dependency; RUNPATH có phạm vi cho các dependency trực tiếp của object đó, không tự động truyền xuống toàn bộ cây phụ thuộc.
4. Cache **/etc/ld.so.cache** nếu được dùng.
5. Các thư mục mặc định của hệ thống, chẳng hạn **/lib** và **/usr/lib** hoặc biến thể theo kiến trúc/phân phối.

Nếu tên dependency chứa dấu **/**, loader xử lý nó như một đường dẫn thay vì dò theo danh sách thư mục ở trên. Đây là tóm tắt riêng cho glibc; loader khác, cấu hình hệ thống, secure mode và chi tiết của executable/shared object có thể làm quy tắc thay đổi. **DT_RPATH** kiểu cũ cũng có hành vi lan truyền theo cây phụ thuộc khác với **DT_RUNPATH**; không nên gom hai trường thành một mục có cùng độ ưu tiên.

Ví dụ đọc metadata ELF:

~~~sh
readelf -d ./app
readelf -l ./app
ldd ./app
~~~

Các lệnh trên có mục đích khác nhau: **readelf -d** đọc dynamic section, **readelf -l** đọc program headers, còn **ldd** hiển thị dependency theo cơ chế của môi trường. Chỉ dùng **ldd** với tệp đáng tin cậy; với tệp không tin cậy, ưu tiên công cụ đọc metadata tĩnh như **readelf** vì cách **ldd** hoạt động có thể phụ thuộc loader và nền tảng.

### Windows

Với DLL, Windows có quy tắc tìm kiếm phụ thuộc vào cách ứng dụng gọi **LoadLibrary / LoadLibraryEx**, tên được truyền, cờ tìm kiếm, cấu hình process và chính sách hệ thống. Các nguồn có thể liên quan:

- Thư mục chứa executable của ứng dụng.
- Các thư mục hệ thống Windows.
- Thư mục Windows.
- Thư mục hiện hành trong một số chế độ tương thích.
- Các thư mục được thêm bằng cơ chế như **AddDllDirectory** hoặc cờ tìm kiếm của **LoadLibraryEx**.
- **PATH** trong những tình huống và quy tắc tìm kiếm áp dụng.

**Không nên ghi nhớ một danh sách cố định rồi áp dụng cho mọi API nạp DLL.** Windows có cơ chế *safe DLL search mode*, package dependency, Known DLLs, redirection và các tùy chọn thay đổi thứ tự. Nếu ứng dụng dùng đường dẫn đầy đủ, kết quả cũng khác so với yêu cầu chỉ bằng tên DLL. Hãy kiểm tra tài liệu API và cấu hình process cụ thể.

### macOS và Mach-O

Mach-O dùng các load command để mô tả dependency và install name. Các cơ chế thường gặp:

- **@rpath:** placeholder được phân giải qua các runtime search paths được cung cấp bởi load commands như **LC_RPATH**.
- **@loader_path:** đường dẫn tương đối với image đang chứa tham chiếu.
- **@executable_path:** đường dẫn tương đối với executable chính.
- **Install name tuyệt đối hoặc tương đối:** có thể tham chiếu trực tiếp một vị trí hoặc đường dẫn theo quy ước.
- **Dyld shared cache:** có thể cung cấp nhiều thư viện hệ thống đã được tổ chức/cache theo cơ chế của hệ điều hành.

Các biến môi trường dyld có thể bị hạn chế bởi System Integrity Protection và chính sách bảo mật. Vì thế, một cấu hình hoạt động khi chạy ứng dụng tự build từ terminal không nhất thiết hoạt động giống hệt khi chạy app đã ký hoặc app được khởi chạy theo một cơ chế hệ thống khác.

### So sánh nhanh

| Nền tảng | Metadata trong tạo tác | Cấu hình runtime thường gặp | Điểm cần cẩn trọng |
| --- | --- | --- | --- |
| **ELF/Linux** | **DT_NEEDED**, **DT_RPATH**, **DT_RUNPATH** | **LD_LIBRARY_PATH**, loader cache, thư mục mặc định | RUNPATH và RPATH có quy tắc khác nhau; secure mode có thể hạn chế biến môi trường |
| **Windows/PE** | Import table, delay-load metadata | DLL search order, API flags, **PATH**, **AddDllDirectory** | Thứ tự phụ thuộc API, safe search mode, redirection và cấu hình process |
| **macOS/Mach-O** | Load commands, install name, **LC_RPATH** | **@rpath**, **@loader_path**, **@executable_path**, dyld | SIP/code signing có thể ảnh hưởng biến môi trường và đường dẫn |
| **Runtime/plugin engine riêng** | Metadata module hoặc manifest | Search path và registry do engine định nghĩa | Quy tắc có thể khác loader native của OS |

## 7. Đường dẫn tương đối và vị trí của module

Đường dẫn tương đối chỉ có ý nghĩa khi biết **nó được tính tương đối với đâu**. Một đường dẫn như **./plugins** có thể được hiểu theo thư mục hiện hành, thư mục executable, thư mục module đang nạp hoặc một base path do ứng dụng truyền vào.

Ba loại vị trí thường cần phân biệt:

1. **Current working directory (CWD):** thư mục làm việc của tiến trình. Nó có thể thay đổi và không nhất thiết là nơi chứa executable.
2. **Thư mục của executable:** vị trí của chương trình chính; hữu ích cho việc đóng gói ứng dụng cùng thư viện hoặc plugin.
3. **Thư mục của module/loader:** vị trí của thư viện đang yêu cầu một phụ thuộc khác; đặc biệt quan trọng khi plugin có dependency riêng.

Ví dụ một ứng dụng được cài đặt như sau:

~~~text
product/
  app
  lib/
    libcore.so
  plugins/
    image/
      image-plugin.so
      libcodec.so
~~~

Nếu **image-plugin.so** cần **libcodec.so**, đường dẫn tìm kiếm được thiết kế quanh executable **app** chưa chắc đủ. Cần xác định loader có xét đường dẫn tương đối theo plugin, RUNPATH của plugin hay cấu hình khác. Một plugin có thể hoạt động trên máy phát triển vì CWD tình cờ trỏ vào thư mục build, nhưng thất bại khi service chạy từ thư mục khác.

**Không nên dựa vào CWD ngầm định** cho thư viện hoặc tài nguyên thiết yếu. Hãy dùng đường dẫn xác định theo executable/module, cấu hình triển khai hoặc cơ chế tìm kiếm được nền tảng hỗ trợ.

## 8. Thứ tự lựa chọn phụ thuộc và dependency graph

Một ứng dụng có thể phụ thuộc A; A phụ thuộc B và C; C lại phụ thuộc D:

~~~mermaid
flowchart TD
    APP["Ứng dụng"] --> A["Thư viện A"]
    A --> B["Thư viện B"]
    A --> C["Thư viện C"]
    C --> D["Thư viện D"]
~~~

Loader phải giải quyết không chỉ phụ thuộc trực tiếp mà cả **phụ thuộc bắc cầu (transitive dependencies)**. Nếu A được tìm thấy nhưng C hoặc D không tìm thấy, quá trình nạp A hoặc ứng dụng có thể thất bại.

### Hai loại thứ tự khác nhau

| Thứ tự | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Thứ tự tìm kiếm (search precedence)** | Khi có nhiều nơi chứa ứng viên cho cùng một dependency identity, nguồn nào được xét trước? | Thư mục app, thư mục trong RUNPATH, cache, system directory theo quy tắc loader |
| **Thứ tự nạp/khởi tạo (load/initialization order)** | Các dependency được nạp, liên kết và initializer được chạy theo thứ tự nào? | Module phụ thuộc cần sẵn sàng trước module sử dụng nó, với các quy tắc và ngoại lệ của nền tảng |

Hai thứ tự có liên quan nhưng không giống nhau. Loader có thể tìm tệp theo một thứ tự, sau đó xử lý dependency graph theo một quy tắc khác. Việc một thư viện được tìm thấy trước **không tự động có nghĩa initializer của nó là đầu tiên** trong mọi nền tảng.

### Xung đột nhiều phiên bản

Giả sử ứng dụng có hai thư viện:

- A cần **libcodec** phiên bản ABI 1.
- B cần **libcodec** phiên bản ABI 2.

Nếu cả hai phụ thuộc đều được nhận diện bằng cùng một tên logic và cùng một namespace, loader có thể chọn một bản nhưng bản đó không đáp ứng cả hai phía. Tùy định dạng và cơ chế, hệ thống có thể:

- Từ chối nạp vì thiếu phiên bản/ký hiệu tương thích.
- Nạp một bản khiến thành phần còn lại lỗi khi liên kết hoặc chạy.
- Cho phép nhiều bản cùng tồn tại trong những namespace hoặc đường dẫn riêng.
- Dùng cơ chế đóng gói/isolation của ứng dụng hoặc runtime để tách dependency graph.

**Không có một giải pháp duy nhất cho mọi loader.** SONAME, symbol versioning, side-by-side assemblies, application-local DLLs, bundle frameworks, package isolation và plugin-specific paths là những cơ chế khác nhau cần được dùng đúng nền tảng.

## 9. Tìm tệp thành công chưa đủ: ABI và ký hiệu

Sau khi tìm được tệp, hệ thống còn phải xác định nó có tương thích với bên gọi không.

### Kiểm tra tương thích

- **Định dạng:** tệp có phải loại image/module mà loader hiểu không?
- **Kiến trúc:** x86-64, ARM64 hay kiến trúc khác có phù hợp tiến trình không?
- **ABI:** quy ước gọi hàm, layout dữ liệu, kích thước kiểu, exception/unwind, TLS và các quy tắc nhị phân có tương thích không?
- **Phiên bản:** thư viện có cung cấp phiên bản giao diện mà ứng dụng cần không?
- **Ký hiệu:** tên hàm/dữ liệu được yêu cầu có tồn tại và được export với phạm vi phù hợp không?
- **Phụ thuộc tiếp theo:** các dependency của chính thư viện đó có giải quyết được không?
- **Chính sách bảo mật:** chữ ký, quyền truy cập, vùng tin cậy hoặc chính sách nạp có cho phép không?

Một thư viện có thể có cùng tên và cùng kiến trúc nhưng **không tương thích ABI**. Ví dụ thay đổi cách truyền tham số, layout cấu trúc hoặc quy tắc ownership có thể làm ứng dụng lỗi dù symbol vẫn tìm được.

### Giải quyết ký hiệu (symbol resolution)

Tìm thư viện là tìm **module/image**. Giải quyết ký hiệu là tìm **định nghĩa cụ thể** cho một tham chiếu tới hàm hoặc dữ liệu. Trong liên kết động, việc này có thể sử dụng symbol table, import/export table, relocation, symbol version hoặc quy tắc namespace/visibility.

Một số loader cho phép symbol được giải quyết từ nhiều module đã nạp; thứ tự tìm kiếm symbol có thể ảnh hưởng định nghĩa nào được chọn. Một số nền tảng hoặc cơ chế plugin dùng namespace, scope hay handle riêng để giảm va chạm. Vì vậy cần tách:

1. **Library search path:** chọn tệp/module nào.
2. **Symbol lookup scope/order:** chọn định nghĩa nào bên trong các module được phép xem xét.
3. **Version/ABI check:** định nghĩa được chọn có đáp ứng hợp đồng nhị phân hay không.

## 10. Plugin và nạp động trong lúc chạy

Không phải mọi thư viện đều được nạp ngay lúc process khởi động. Ứng dụng có thể nạp plugin hoặc module tùy chọn khi người dùng bật tính năng. Khi đó, search path có thể do ứng dụng/plugin manager kiểm soát, hoặc được giao cho API loader của OS.

Một quy trình plugin điển hình:

~~~mermaid
flowchart TD
    A["Tính năng được yêu cầu"] --> B["Tìm manifest / plugin identity"]
    B --> C["Tìm tệp theo policy của ứng dụng"]
    C --> D["Loader nạp image và dependencies"]
    D --> E["Kiểm tra ABI / phiên bản interface"]
    E --> F["Gọi điểm khởi tạo plugin"]
    F --> G["Đăng ký chức năng"]
    G --> H["Sử dụng plugin"]
    E -->|Không tương thích| X["Từ chối plugin"]
    D -->|Nạp lỗi| X
    F -->|Khởi tạo lỗi| X
~~~

Với plugin, chỉ tìm thấy tệp không đủ. Ứng dụng cần một **hợp đồng plugin**: interface/version, cách truyền dữ liệu, quyền truy cập, quy tắc thread-safety, ownership tài nguyên và cách dừng/unload.

Nếu cho phép unload, phải chắc chắn không còn thread, callback, function pointer hoặc dữ liệu nào trỏ vào module sắp dỡ. Nếu không, có thể xảy ra lỗi gọi vào mã đã bị tháo khỏi bộ nhớ. Một số hệ thống chọn không unload plugin cho đến khi process kết thúc để đơn giản hóa vòng đời.

## 11. Rủi ro bảo mật của search path

Đường dẫn tìm kiếm không chỉ là cấu hình tiện lợi; nó quyết định **mã nào được tin cậy và thực thi**. Nếu kẻ tấn công có thể đặt một tệp giả vào thư mục được ưu tiên, ứng dụng có thể nạp mã không mong muốn (thường được gọi là DLL preloading/search-order hijacking hoặc library hijacking tùy nền tảng).

Các biện pháp giảm rủi ro:

- Tránh đưa thư mục hiện hành hoặc thư mục có quyền ghi rộng vào search path của thành phần đặc quyền.
- Dùng thư mục ứng dụng hoặc thư mục hệ thống có quyền ghi được kiểm soát.
- Xác định đường dẫn module rõ ràng khi API và mô hình triển khai cho phép.
- Kiểm tra chữ ký, nguồn gốc gói và quyền của tệp trong quy trình triển khai.
- Hạn chế biến môi trường có thể thay đổi search path ở tiến trình đặc quyền hoặc môi trường production.
- Không tải plugin từ vị trí mà người dùng không tin cậy có thể tùy ý ghi.
- Duy trì danh sách dependency và kiểm tra phiên bản/nguồn cung trong build và release.

Các biện pháp này phải áp dụng phù hợp với cơ chế của từng OS. Ví dụ, **LD_LIBRARY_PATH** bị hạn chế trong một số chế độ secure-execution; Windows có safe DLL search mode và API flags; macOS có các chính sách code signing/SIP. **Không nên giả định một biến môi trường có cùng hiệu lực ở mọi ngữ cảnh.**

## 12. Chẩn đoán lỗi tìm kiếm và lựa chọn phụ thuộc

Khi chương trình báo thiếu thư viện hoặc nạp nhầm bản, hãy đi theo trình tự:

1. **Xác định dependency identity:** tên mà tạo tác yêu cầu là gì? Có đường dẫn đầy đủ, SONAME, install name, DLL import hoặc module identity không?
2. **Xác định loader thực tế:** OS loader, runtime engine, plugin manager hay một bộ nạp tùy chỉnh?
3. **Xác định môi trường của process:** CWD, executable path, module path, biến môi trường, user, quyền và secure mode.
4. **Xem metadata của tạo tác:** direct dependency, RPATH/RUNPATH, import table, load commands, architecture và ABI.
5. **Theo dõi thứ tự ứng viên:** loader thử những thư mục/tệp nào, tệp nào được chọn, lý do loại ứng viên.
6. **Kiểm tra dependency graph:** thư viện được tìm thấy có dependency con nào thiếu hoặc xung đột không?
7. **Kiểm tra symbol và version:** thiếu tệp, thiếu symbol hay thiếu symbol version là ba dạng lỗi khác nhau.
8. **So sánh giữa môi trường chạy được và không chạy được:** khác biệt về đường dẫn, phiên bản, kiến trúc, quyền, biến môi trường và cách khởi chạy.

### Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| library not found / DLL not found | Thiếu tệp, search path không chứa thư mục, tên identity sai | Đọc dependency metadata, kiểm tra search order và file system |
| Tìm thấy thư viện nhưng báo sai định dạng/architecture | Nhầm x86/x64/ARM, image không hợp lệ, ABI/format không tương thích | Kiểm tra header, machine type, ABI và process architecture |
| Báo thiếu symbol/function | Thư viện cũ, symbol không export, visibility khác, sai phiên bản | Kiểm tra export/symbol table và phiên bản API |
| Chạy trên máy dev nhưng lỗi production | Dev có PATH/RPATH/CWD hoặc thư viện cài toàn hệ thống mà production thiếu | So sánh môi trường process, bundle và dependency closure |
| Nạp nhầm bản cùng tên | Search path ưu tiên thư mục khác, biến môi trường hoặc CWD tác động | Ghi nhận đường dẫn tuyệt đối của module thực sự được nạp |
| Ứng dụng khởi động được nhưng plugin lỗi | Plugin có dependency riêng, ABI không tương thích, policy khác | Kiểm tra dependency bắc cầu và interface plugin |
| Lỗi chỉ xảy ra sau một thời gian chạy | Nạp lazy, plugin load-on-demand, module unload hoặc đường code hiếm dùng | Theo dõi thời điểm load, module identity và lỗi khởi tạo |
| Có hai phiên bản cùng tồn tại nhưng symbol bị lấy nhầm | Namespace/symbol scope hoặc interposition | Kiểm tra symbol lookup scope, versioning và cách nạp |

### Công cụ tham khảo

| Nền tảng | Công cụ thường dùng | Mục đích |
| --- | --- | --- |
| ELF/Linux | **readelf**, **objdump**, **ldconfig -p**, **LD_DEBUG=libs** trong môi trường phù hợp | Xem dependency, metadata đường dẫn, cache và trace tìm thư viện |
| Windows | **dumpbin /DEPENDENTS**, **Dependencies**, Process Monitor, debugger loader events | Xem import, đường dẫn DLL thực tế và sự kiện nạp |
| macOS | **otool -L**, **otool -l**, dyld diagnostics theo môi trường | Xem install names, load commands và đường dẫn dependency |

Đây là công cụ chẩn đoán theo nền tảng; output phụ thuộc phiên bản OS/toolchain và chính sách bảo mật. Không bật chế độ debug loader trong production nếu chưa hiểu ảnh hưởng hiệu năng và thông tin nhạy cảm trong log.

## 13. Cách thiết kế dependency path ổn định

Một triển khai dễ tái lập cần kiểm soát cả **nguồn phụ thuộc** lẫn **thứ tự lựa chọn**:

- **Đóng gói cùng ứng dụng** các thư viện cần phiên bản riêng, theo đúng cơ chế được nền tảng hỗ trợ.
- **Dùng thư viện hệ thống** khi có hợp đồng tương thích và chính sách cập nhật rõ ràng; không giả định máy nào cũng cài đúng phiên bản.
- **Gắn metadata đường dẫn phù hợp** khi build (ví dụ RUNPATH hoặc rpath) và kiểm tra kết quả trên layout triển khai thật.
- **Không dựa vào PATH/CWD tình cờ** từ terminal phát triển; service, scheduled task, container và GUI launcher có thể có môi trường khác.
- **Kiểm tra dependency closure**: mọi thư viện bắc cầu cần thiết phải có thể được tìm thấy.
- **Quản lý ABI/version** bằng versioning, manifest, package lock hoặc chính sách tương đương.
- **Tách dependency của plugin** nếu cần nhiều phiên bản, dùng namespace hoặc cơ chế cô lập khi nền tảng hỗ trợ.
- **Kiểm soát quyền thư mục** và nguồn cung để tránh nạp mã không đáng tin cậy.
- **Kiểm tra từ môi trường sạch** (clean deployment/container/VM) thay vì chỉ trên máy đã cài nhiều thư viện.

### Ví dụ layout đóng gói

~~~text
app/
  bin/
    product
  lib/
    libcore.so.3
    libcodec.so.2
  plugins/
    report/
      report-plugin.so
      libreport-format.so.1
  config/
    product.conf
~~~

Layout chỉ có ý nghĩa nếu loader và metadata được cấu hình để tìm đúng **lib** và dependency riêng của plugin. Đặt tệp đúng thư mục **không tự động khiến loader tìm thấy nó**. Phải kiểm tra search path, quyền, ABI và hành vi của loader trên đúng nền tảng triển khai.

## 14. Bài tập tự kiểm tra

**Câu 1.** Một ứng dụng có direct dependency A, nhưng A phụ thuộc B. Máy production có A nhưng không có B. Ứng dụng có chắc khởi động được không?

**Gợi ý trả lời:** Không. B là dependency bắc cầu và loader có thể cần tìm/nạp nó khi xử lý A. Cần bảo đảm toàn bộ dependency graph được đáp ứng.

**Câu 2.** LD_LIBRARY_PATH chứa thư mục có thư viện cùng tên với thư viện trong thư mục hệ thống. Có thể kết luận loader luôn chọn bản trong biến môi trường không?

**Gợi ý trả lời:** Không. Phải xét loại metadata RPATH/RUNPATH, cách loader xử lý dependency, secure-execution mode và cấu hình hệ thống. Không được áp dụng một thứ tự đơn giản cho mọi trường hợp.

**Câu 3.** Chương trình tìm thấy DLL nhưng báo thiếu hàm được import. Đây có phải lỗi search path không?

**Gợi ý trả lời:** Tệp đã được tìm thấy; cần kiểm tra export/symbol, phiên bản, ABI và tính tương thích. Đường dẫn có thể đúng nhưng nội dung thư viện không đáp ứng hợp đồng.

**Câu 4.** Vì sao CWD có thể khiến plugin chạy được khi thử từ terminal nhưng thất bại khi chạy như service?

**Gợi ý trả lời:** CWD của service có thể khác. Nếu plugin hoặc ứng dụng dùng đường dẫn tương đối dựa vào CWD, vị trí tìm kiếm sẽ thay đổi. Nên dùng base path xác định hoặc search policy rõ.

**Câu 5.** Một ứng dụng có thể dùng hai phiên bản thư viện cùng tên cùng lúc không?

**Gợi ý trả lời:** Phụ thuộc loader, namespace, cách đóng gói và ABI. Một số cơ chế cho phép side-by-side hoặc namespace riêng; không thể giả định mọi loader cho phép.

**Câu 6.** Tại sao tìm đúng thư viện vẫn có thể gây lỗi khi chạy?

**Gợi ý trả lời:** Có thể sai ABI, thiếu symbol/version, dependency con không tương thích, initializer thất bại hoặc mã gọi vi phạm hợp đồng.

**Câu 7.** Đường dẫn thư viện được nhúng vào executable có bảo đảm ứng dụng an toàn khỏi library hijacking không?

**Gợi ý trả lời:** Không tự động. Cần kiểm soát quyền thư mục, nguồn gốc tệp, thứ tự tìm kiếm, chế độ bảo mật và những cơ chế override có hiệu lực.

## 15. Ghi nhớ

**Đường dẫn tìm kiếm thư viện** quyết định loader hoặc runtime tìm module ở đâu; **thứ tự lựa chọn phụ thuộc** quyết định ứng viên nào được chọn khi có nhiều nguồn. Sau khi tìm được tệp, hệ thống còn phải kiểm tra định dạng, kiến trúc, ABI, phiên bản, ký hiệu và toàn bộ dependency graph. Liên kết tĩnh, liên kết động, nạp plugin và symbol resolution là các giai đoạn/cơ chế khác nhau, không nên gộp thành một khái niệm.

Không có search order chung cho mọi nền tảng. Muốn chương trình chạy ổn định, cần hiểu đúng loader đang dùng, cấu hình đường dẫn có chủ đích, quản lý dependency bắc cầu và kiểm tra từ môi trường triển khai sạch. **Tệp cùng tên chưa chắc là thư viện đúng; thư viện được tìm thấy chưa chắc là thư viện tương thích.**
