# Phụ thuộc trực tiếp, gián tiếp và đồ thị thành phần cần thiết khi chạy

Một chương trình hiếm khi hoạt động chỉ bằng một binary độc lập. Khi khởi động và xử lý công việc, nó có thể cần thư viện dùng chung, module runtime, plugin, driver, cấu hình, dữ liệu tài nguyên hoặc dịch vụ bên ngoài. Một số thành phần được khai báo trực tiếp; một số khác chỉ xuất hiện vì thành phần mà chương trình sử dụng lại cần chúng. Những mối quan hệ đó tạo thành **đồ thị phụ thuộc** (*dependency graph*).

Hiểu đồ thị này giúp trả lời các câu hỏi vận hành quan trọng: thành phần nào phải có để chương trình khởi động, thư viện nào được nạp gián tiếp, phiên bản nào có thể cùng tồn tại, vì sao máy phát triển chạy được nhưng máy triển khai lại thiếu thư viện, và một cập nhật nhỏ có thể ảnh hưởng đến những phần nào. Nếu chỉ nhìn danh sách phụ thuộc trực tiếp, ta có thể bỏ sót thành phần thiết yếu nằm sâu hơn trong đồ thị.

Trong module **RUNTIME_FUNDAMENTALS**, phụ thuộc được xét ở cấp chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Thư viện, module, package, runtime service và dịch vụ mạng là những loại thành phần khác nhau; chúng có thể cùng tham gia vào quá trình thực thi nhưng được phân giải, nạp và quản lý theo những cơ chế khác nhau.

## 1. Dependency là gì?

### 1.1. Thành phần phụ thuộc vào thành phần khác

Một thành phần có **dependency** (phụ thuộc) khi nó cần một thành phần, tài nguyên hoặc dịch vụ khác để thực hiện một chức năng hoặc đạt trạng thái hoạt động được.

Ví dụ:

- Một executable cần thư viện dùng chung để gọi hàm xử lý dữ liệu.
- Một module xử lý ảnh cần module giải mã định dạng.
- Một plugin cần runtime host cung cấp interface và dịch vụ quản lý vòng đời.
- Một dịch vụ cần database để đọc hoặc lưu trạng thái.
- Một worker cần message broker để nhận công việc.
- Một thành phần cần file cấu hình hoặc chứng thư để khởi tạo.

Mối quan hệ phụ thuộc có thể được biểu diễn:

~~~text
Ứng dụng A ── cần ──► Thư viện B
~~~

Mũi tên đi từ thành phần sử dụng đến thành phần mà nó cần. Đây là quy ước của bài; một số công cụ hiển thị đồ thị theo chiều ngược lại, vì vậy cần kiểm tra chú giải trước khi đọc sơ đồ.

### 1.2. Phụ thuộc không chỉ là thư viện

Trong thực tế, dependency có thể là:

- **Code dependency:** thư viện, module, package hoặc plugin cung cấp mã thực thi.
- **Runtime dependency:** thành phần phải hiện diện khi chương trình chạy, chẳng hạn shared library hoặc runtime host.
- **Resource dependency:** file cấu hình, schema, certificate, model hoặc dữ liệu đi kèm.
- **Platform dependency:** hệ điều hành, system library, driver hoặc khả năng phần cứng.
- **Service dependency:** database, message broker, identity provider hoặc dịch vụ mạng.
- **Configuration dependency:** biến môi trường, secret hoặc tham số khởi tạo.

Các loại này có thể liên quan nhau nhưng không thể thay thế khái niệm cho nhau. Một database là runtime dependency của ứng dụng, nhưng không phải shared library được loader nạp vào cùng tiến trình.

### 1.3. Dependency và ownership

Phụ thuộc mô tả một thành phần cần thành phần khác. Nó không tự nói ai sở hữu, ai cập nhật hoặc ai chịu trách nhiệm vận hành dependency.

Ví dụ, ứng dụng có thể phụ thuộc vào database do một nhóm nền tảng vận hành. Ứng dụng cần biết endpoint, phiên bản giao thức và cách xử lý lỗi; nó không nhất thiết sở hữu vòng đời database.

Khi lập sơ đồ, nên ghi riêng:

- Thành phần phụ thuộc.
- Thành phần được phụ thuộc.
- Lý do phụ thuộc.
- Cách phân giải hoặc kết nối.
- Ai cung cấp và ai vận hành.
- Điều kiện phiên bản hoặc capability.

## 2. Phụ thuộc trực tiếp và gián tiếp

### 2.1. Direct dependency

**Phụ thuộc trực tiếp** (*direct dependency*) là thành phần mà một thành phần khác khai báo hoặc sử dụng trực tiếp theo hợp đồng của nó.

Ví dụ, ứng dụng A gọi API của thư viện B:

~~~text
A ──► B
~~~

Ứng dụng A cần biết B tồn tại và cần một phiên bản hoặc capability phù hợp để thực hiện chức năng tương ứng.

### 2.2. Transitive dependency

**Phụ thuộc gián tiếp** (*transitive dependency*) là thành phần mà chương trình cần thông qua một hoặc nhiều dependency khác.

Nếu A cần B, và B cần C, thì C là dependency gián tiếp của A:

~~~text
A ──► B ──► C
│           ▲
└─ không ───┘
   gọi trực tiếp
~~~

A có thể không gọi API của C, nhưng C vẫn có thể cần được phân giải hoặc cung cấp để B hoạt động.

### 2.3. Ví dụ đồ thị nhỏ

Giả sử một ứng dụng dịch vụ sử dụng các thành phần:

~~~text
                 ┌──────────────► Logger
                 │
Application ─────┼──────────────► HTTP Client ─────► TLS Library
                 │                     │
                 │                     └────────────► Compression
                 │
                 └──────────────► Data Access ──────► Database Driver
                                       │
                                       └────────────► Serialization
~~~

Trong ví dụ:

- Logger, HTTP Client và Data Access là dependency trực tiếp của Application.
- TLS Library và Compression là dependency gián tiếp qua HTTP Client.
- Database Driver và Serialization là dependency gián tiếp qua Data Access.

Nếu một thành phần được nhiều nhánh cùng cần, nó có thể xuất hiện như một node chung trong đồ thị thay vì được xem như nhiều bản độc lập.

### 2.4. Vì sao chỉ xem direct dependency là chưa đủ?

Một ứng dụng có thể khai báo đúng thư viện trực tiếp nhưng vẫn không chạy nếu:

- Một shared library bắc cầu bị thiếu.
- Hai nhánh yêu cầu các phiên bản không tương thích.
- Một dependency gián tiếp cần symbol không có trong thư viện được nạp.
- Một plugin phụ thuộc vào module runtime chưa được triển khai.
- Một dịch vụ ngoài không sẵn sàng.

Do đó, khi phân tích runtime, cần quan tâm đến toàn bộ **dependency closure** trong phạm vi thực thi.

### 2.5. Khai báo và sử dụng trực tiếp không phải lúc nào cũng trùng

Một thành phần có thể sử dụng API của dependency gián tiếp vì API đó vô tình được lộ ra qua một dependency khác. Đây thường là phụ thuộc ẩn hoặc phụ thuộc không được khai báo đúng.

Ví dụ, A gọi một kiểu dữ liệu do C cung cấp, nhưng chỉ khai báo B và dựa vào việc B kéo C vào. Nếu B thay đổi cấu trúc dependency, A có thể không còn build hoặc chạy được.

Nguyên tắc là thành phần nên khai báo trực tiếp những dependency mà interface hoặc logic của chính nó thực sự sử dụng, theo quy tắc của hệ thống quản lý dependency.

## 3. Dependency graph

### 3.1. Node và edge

Một đồ thị phụ thuộc gồm:

- **Node (đỉnh):** executable, thư viện, module, plugin, service, resource hoặc thành phần liên quan.
- **Edge (cạnh):** mối quan hệ một node cần node khác.

~~~text
       A
      / \
     ▼   ▼
     B   C
      \ /
       ▼
       D
~~~

Ở đây A cần B và C; cả B và C đều cần D. D là một dependency chung ở sâu hơn.

### 3.2. Đồ thị có hướng

Dependency graph thường là đồ thị có hướng vì quan hệ “A cần B” không có nghĩa “B cần A”.

Nếu A dùng B, B có thể không biết A tồn tại. Điều này giúp phân tách trách nhiệm và cho phép B được dùng bởi nhiều thành phần khác nhau.

### 3.3. Đồ thị có thể là DAG

Nếu quan hệ phụ thuộc không có chu trình, đồ thị là **Directed Acyclic Graph (DAG)**. DAG cho phép sắp xếp thứ tự khởi tạo hoặc build theo quan hệ trước-sau.

Ví dụ:

~~~text
A ──► B ──► D
│
└──► C ──► D
~~~

D có thể được chuẩn bị trước B và C; B và C có thể được chuẩn bị trước A, nếu các quan hệ đó là dependency bắt buộc trong giai đoạn đang xét.

### 3.4. Dependency cycle

Nếu A cần B và B lại cần A, đồ thị có chu trình:

~~~text
A ──► B
▲     │
└─────┘
~~~

Chu trình có thể gây khó khăn cho:

- Thứ tự khởi tạo.
- Liên kết hoặc load module.
- Quản lý version.
- Test độc lập.
- Thay thế một thành phần.
- Giải phóng tài nguyên khi shutdown.

Một số hệ thống cho phép cycle ở mức module hoặc package, nhưng có thể cần cơ chế khởi tạo nhiều pha hoặc trì hoãn việc truy cập. Cycle không tự động có nghĩa hệ thống không thể chạy; nó là dấu hiệu cần phân tích kỹ.

### 3.5. Strongly connected components

Trong một đồ thị có chu trình, một nhóm node mà mỗi node có thể đi đến mọi node khác trong nhóm được gọi là **strongly connected component**. Có thể xem nhóm đó như một cụm phụ thuộc liên kết chặt.

Nếu nhiều module nằm trong cùng một strongly connected component, việc tách, nâng cấp hoặc khởi tạo riêng lẻ thường khó hơn. Có thể cần gom chúng thành một đơn vị triển khai hoặc phá cycle bằng interface trung gian.

### 3.6. Dependency closure

**Dependency closure** của một node là tập hợp tất cả node có thể đi tới từ node đó theo các cạnh dependency, theo chiều quy ước của đồ thị.

~~~text
App ──► B ──► D
 │
 └────► C ──► E

Closure(App) = {B, C, D, E}
~~~

Closure cần được xác định theo loại dependency và giai đoạn:

- Build closure: mọi thành phần cần để build.
- Link closure: mọi thành phần cần để liên kết binary.
- Load closure: mọi module cần để loader nạp thành công.
- Runtime closure: mọi thành phần cần để tính năng hoạt động.
- Deployment closure: mọi artifact/config/resource cần triển khai.

Không nên mặc định các closure này giống hệt nhau.

## 4. Dependency graph theo giai đoạn

### 4.1. Build dependency

Build dependency là công cụ, thư viện hoặc tài nguyên cần để tạo artifact:

- Compiler hoặc build tool.
- Header/interface definition.
- Code generator.
- Thư viện chỉ dùng khi biên dịch.
- Test fixture và công cụ kiểm tra.

Một build dependency có thể không cần tồn tại trong môi trường production sau khi artifact đã được tạo.

### 4.2. Link dependency

Link dependency là thành phần mà linker cần để giải quyết symbol hoặc tạo liên kết trong binary. Tùy static/dynamic linking, thành phần có thể được đưa vào artifact hoặc được tham chiếu để load sau.

### 4.3. Load-time dependency

Load-time dependency là module mà loader cần tìm và nạp khi executable hoặc module được khởi tạo. Nếu thiếu một dependency bắt buộc, chương trình có thể thất bại trước khi vào logic chính.

### 4.4. Runtime dependency

Runtime dependency là thành phần cần trong lúc thực thi một chức năng. Nó có thể được nạp ngay lúc khởi động hoặc chỉ được nạp khi code đi vào nhánh tương ứng.

Ví dụ:

- Một shared library được load ngay khi process start.
- Một plugin chỉ được load khi người dùng bật tính năng.
- Một driver chỉ được mở khi truy cập thiết bị.
- Một dịch vụ mạng chỉ được gọi khi xử lý một loại request.

### 4.5. Test và development dependency

Test framework, mock service, debugger hoặc công cụ phát triển thường không phải runtime dependency của bản phát hành. Tuy nhiên, nếu chúng vô tình được đóng gói hoặc được code production tham chiếu, chúng có thể trở thành dependency thật trong runtime.

### 4.6. Bảng phân biệt

| Giai đoạn | Câu hỏi | Ví dụ |
|---|---|---|
| Build | Cần gì để tạo artifact? | Compiler, generator, build tool |
| Link | Cần gì để giải quyết symbol? | Object file, static/shared library |
| Load | Cần gì để module được nạp? | Shared library, loader metadata |
| Runtime | Cần gì để chức năng hoạt động? | Plugin, driver, service, config |
| Deploy | Cần đưa gì vào môi trường? | Binary, library, resource, secret reference |
| Test | Cần gì để kiểm tra? | Test framework, mock, fixture |

Một thành phần có thể thuộc nhiều giai đoạn. Điều quan trọng là xác định rõ vì sao nó cần thiết và ở thời điểm nào.

## 5. Library, module, package và service

### 5.1. Library

**Library** là tập hợp mã hoặc chức năng có thể được thành phần khác sử dụng. Library có thể được link tĩnh, nạp động hoặc truy cập qua một runtime abstraction.

### 5.2. Module

**Module** là đơn vị tổ chức hoặc nạp của một hệ thống phần mềm. Module có thể là thành phần trong process, plugin, assembly, package code hoặc đơn vị runtime khác. Không phải mọi module đều là file thư viện độc lập.

### 5.3. Package

**Package** là đơn vị phân phối hoặc quản lý phiên bản. Một package có thể chứa nhiều module, library, resource và metadata dependency.

Package manager có thể giải quyết quan hệ giữa package, nhưng runtime loader vẫn phải tìm được binary và thỏa mãn ABI khi chương trình chạy.

### 5.4. Service

**Service** là thành phần cung cấp chức năng qua một ranh giới giao tiếp, thường là IPC hoặc mạng. Service dependency không nhất thiết được load vào cùng process.

Ứng dụng có thể phụ thuộc vào service nhưng vẫn khởi động được khi service tạm thời chưa sẵn sàng. Khi đó dependency là điều kiện để một chức năng hoạt động, không nhất thiết là điều kiện để process tồn tại.

### 5.5. Không đánh đồng các đơn vị

| Đơn vị | Vai trò | Cơ chế kết nối thường gặp |
|---|---|---|
| Library | Cung cấp code/function | Link hoặc load |
| Module | Đơn vị tổ chức/nạp | Module loader/runtime |
| Package | Đơn vị phân phối/version | Package manager/deployment |
| Plugin | Extension được host nạp | Plugin ABI/interface |
| Service | Chức năng ở process/service khác | IPC hoặc network protocol |
| Resource | Dữ liệu cần cho chức năng | File/resource loader |

Một package có thể cung cấp nhiều library; một service có thể chạy trong container riêng; một plugin có thể được đóng gói như package. Tên gọi không tự quyết định cơ chế runtime.

## 6. Static linking và dynamic linking

### 6.1. Static linking

Với **static linking**, mã hoặc dữ liệu cần thiết từ library được đưa vào executable hoặc artifact khi build, theo cơ chế của linker.

~~~text
Build time:
  Application object ──┐
                       ├──► Linker ──► Executable
  Static library ──────┘

Runtime:
  Executable chứa phần mã đã link
~~~

Ưu điểm thường gặp:

- Giảm phụ thuộc vào shared library riêng tại thời điểm load.
- Dễ tạo artifact tự chứa hơn đối với phần code đã link.
- Tránh một số xung đột do nhiều phiên bản shared library trong môi trường.

Giới hạn:

- Artifact có thể lớn hơn.
- Cập nhật library thường cần build và phát hành lại executable.
- Nhiều executable có thể chứa bản sao cùng một library.
- Vẫn còn phụ thuộc vào OS, system interface, runtime support và dịch vụ ngoài.

### 6.2. Dynamic linking

Với **dynamic linking**, binary tham chiếu đến library được nạp và liên kết bởi loader khi chạy hoặc khi module được yêu cầu.

~~~text
Executable
    │ cần symbol từ
    ▼
Dynamic loader
    │ tìm và nạp
    ▼
Shared library
    │ resolve symbol
    ▼
Chương trình tiếp tục
~~~

Ưu điểm thường gặp:

- Nhiều process có thể dùng chung một bản library trong bộ nhớ theo cơ chế hệ thống.
- Library có thể được cập nhật độc lập nếu ABI tương thích.
- Plugin và module có thể được nạp theo nhu cầu.
- Executable có thể nhỏ hơn.

Rủi ro:

- Thiếu library khiến load thất bại.
- Tìm nhầm phiên bản có thể gây ABI mismatch.
- Search path và môi trường triển khai ảnh hưởng kết quả.
- Library thay đổi có thể ảnh hưởng nhiều ứng dụng cùng sử dụng.

### 6.3. Static và dynamic không phải lựa chọn tuyệt đối

Một ứng dụng có thể link tĩnh một số thành phần và link động những thành phần khác. Nó vẫn có thể phụ thuộc vào shared library của hệ điều hành, plugin, driver hoặc service.

Do đó, “đã static link” không đồng nghĩa “không còn dependency”.

### 6.4. Dependency được nhúng trong binary

Khi library được link tĩnh, nó có thể không còn xuất hiện như một node độc lập trong runtime loader graph. Nhưng về mặt nguồn gốc và quản lý phiên bản, mã đó vẫn là một dependency đã được tích hợp vào artifact.

Khi điều tra runtime, cần phân biệt:

- Dependency riêng được loader nạp.
- Code đã được link vào binary.
- Dependency chỉ được gọi qua service/protocol.

## 7. Phân giải dependency khi chạy

### 7.1. Dependency resolution

**Dependency resolution** là quá trình xác định thành phần cụ thể sẽ được dùng để thỏa mãn một yêu cầu phụ thuộc.

Quá trình này có thể dựa trên:

- Tên library hoặc module.
- Đường dẫn tìm kiếm.
- Phiên bản hoặc ABI version.
- Architecture và OS.
- Symbol/capability cần có.
- Cấu hình của ứng dụng.
- Metadata từ package hoặc loader.

### 7.2. Search path

Loader hoặc runtime có thể tìm dependency theo một hoặc nhiều vị trí:

- Thư mục ứng dụng.
- Thư mục thư viện của hệ thống.
- Đường dẫn được cấu hình.
- Search path của runtime.
- Vị trí package hoặc plugin.
- Cache hoặc repository đã được đăng ký.

Thứ tự tìm kiếm có thể ảnh hưởng library nào được chọn. Nếu hai file cùng tên nằm ở nhiều vị trí, chương trình có thể load nhầm phiên bản ngoài ý muốn.

### 7.3. Dependency hijacking

Nếu kẻ tấn công có thể đặt một file cùng tên vào vị trí được tìm trước library thật, loader có thể chọn file giả. Đây là một dạng dependency hijacking hoặc library search path attack.

Giảm rủi ro bằng cách:

- Hạn chế search path không tin cậy.
- Dùng đường dẫn hoặc cơ chế phân giải an toàn theo nền tảng.
- Không cho thư mục có quyền ghi rộng đứng trước thư mục tin cậy.
- Xác minh nguồn và chữ ký artifact khi phù hợp.
- Giới hạn quyền của process.

### 7.4. Dependency resolution tĩnh và động

Một số dependency được giải quyết khi build hoặc link. Một số khác được resolve lúc process khởi động. Một số chỉ được tìm khi ứng dụng gọi API load plugin hoặc truy cập tính năng.

Vì vậy, một dependency thiếu có thể không được phát hiện trong startup mà chỉ xuất hiện khi một chức năng ít dùng được gọi.

### 7.5. Lazy loading

**Lazy loading** trì hoãn việc nạp dependency đến khi cần. Nó có thể giảm thời gian khởi động và tài nguyên ban đầu, nhưng chuyển một số lỗi load sang thời điểm chạy tính năng.

Nếu chức năng là thiết yếu, ứng dụng có thể chủ động kiểm tra dependency trước khi báo readiness hoặc trước khi bật tính năng.

## 8. Phiên bản và ràng buộc tương thích

### 8.1. Dependency version

Một dependency thường có phiên bản. Phiên bản giúp xác định code và contract cụ thể, nhưng số phiên bản tự nó không chứng minh tương thích.

Cần biết:

- API có tương thích không?
- ABI có tương thích không?
- Protocol có tương thích không?
- Schema dữ liệu có tương thích không?
- Có yêu cầu runtime hoặc OS tối thiểu không?
- Phiên bản có còn được hỗ trợ bảo mật không?

### 8.2. Version constraint

Một thành phần có thể yêu cầu:

- Phiên bản chính xác.
- Tối thiểu một phiên bản.
- Một khoảng phiên bản.
- Một major version cụ thể.
- Một capability hoặc ABI level.

Constraint quá rộng có thể cho phép phiên bản mới không tương thích; constraint quá chặt có thể làm khó cập nhật bản vá tương thích.

### 8.3. Semantic versioning không phải bảo đảm ABI tuyệt đối

Semantic Versioning là quy ước quản lý phiên bản phổ biến, nhưng ý nghĩa của major/minor/patch chỉ có giá trị khi nhà cung cấp tuân thủ quy ước và xác định rõ phạm vi public interface.

Một package ghi patch version vẫn có thể chứa lỗi hoặc thay đổi ngoài dự kiến. Một binary cần kiểm tra ABI thực tế, release notes và compatibility contract, không chỉ dựa vào chuỗi phiên bản.

### 8.4. ABI compatibility

Hai binary có thể có API gần giống nhưng không tương thích ABI do khác calling convention, layout, symbol hoặc runtime support. Dependency graph vì vậy cần mang thông tin target platform và ABI khi các thành phần được link/load trực tiếp.

### 8.5. Platform-specific dependency

Một dependency có thể chỉ tồn tại trên một OS, architecture hoặc môi trường. Package có thể cung cấp nhiều artifact cho các target khác nhau.

Build trên một target không chứng minh dependency closure của target khác đầy đủ. Cần kiểm tra đúng artifact và môi trường triển khai.

## 9. Conflict và dependency diamond

### 9.1. Dependency diamond

Một dạng phổ biến là hai dependency cùng cần một thành phần:

~~~text
       Application
         /     \
        ▼       ▼
       Lib A   Lib B
          \     /
           ▼   ▼
          Lib C
~~~

Đây là dependency diamond. Nếu A và B yêu cầu các phiên bản khác nhau của C, resolver phải chọn cách xử lý phù hợp.

### 9.2. Version conflict

Ví dụ:

~~~text
Application ──► Library A ──► Core C v1
      │
      └────────► Library B ──► Core C v2
~~~

Các khả năng:

- Chọn một phiên bản nếu các constraint giao nhau và ABI tương thích.
- Dùng nhiều phiên bản song song nếu hệ thống cho phép cô lập namespace hoặc package.
- Nâng cấp một nhánh để cả hai dùng cùng phiên bản.
- Dùng adapter hoặc wrapper.
- Từ chối giải quyết nếu không có tổ hợp hợp lệ.

Không nên ép hai phiên bản vào cùng một process nếu chúng không thể coexist theo ABI hoặc global state.

### 9.3. Một tên library không đồng nghĩa một instance

Hai module có thể yêu cầu cùng một library name nhưng loader có thể chọn một instance dùng chung, nhiều instance tách biệt hoặc từ chối load, tùy cơ chế namespace và loader.

Nếu library có global state, TLS hoặc singleton, việc nạp hai bản có thể tạo hai bộ trạng thái khác nhau và gây hành vi khó đoán.

### 9.4. Dependency convergence

Dependency convergence là việc các nhánh trong graph thống nhất sử dụng một phiên bản của một dependency khi chính sách hệ thống yêu cầu. Điều này có thể giảm duplicate code và conflict, nhưng chỉ an toàn nếu các nhánh thực sự tương thích với phiên bản đã chọn.

### 9.5. Conflict không chỉ là phiên bản

Các conflict khác gồm:

- Cùng export symbol name nhưng semantics khác.
- Cùng tên plugin nhưng ABI khác.
- Hai library cùng sửa một global resource.
- Hai phiên bản schema không tương thích.
- Hai service endpoint có capability khác nhau.
- Hai module giả định runtime configuration khác nhau.

## 10. Thứ tự khởi tạo và dependency cycle

### 10.1. Dependency có thể tạo thứ tự khởi tạo

Nếu A cần B đã sẵn sàng trước khi A khởi tạo, B phải được chuẩn bị trước A:

~~~text
B khởi tạo thành công
       │
       ▼
A khởi tạo
       │
       ▼
A báo READY
~~~

Đồ thị DAG có thể được dùng để tính thứ tự khởi tạo. Nhưng chỉ có cạnh dependency không đủ nếu không biết dependency cần thiết ở giai đoạn nào.

### 10.2. Eager initialization

Eager initialization chuẩn bị dependency ngay khi process hoặc module khởi động. Nó giúp phát hiện lỗi sớm nhưng có thể tăng thời gian startup và làm process không thể chạy nếu một dependency tùy chọn không có.

### 10.3. Lazy initialization

Lazy initialization trì hoãn khởi tạo đến khi chức năng được sử dụng. Nó giảm công việc ban đầu nhưng có thể làm lỗi xuất hiện ở request đầu tiên hoặc trong một thời điểm tải cao.

Nếu nhiều thread cùng kích hoạt lazy initialization, cần đồng bộ để tránh tạo nhiều instance hoặc quan sát trạng thái khởi tạo dở.

### 10.4. Initialization cycle

Nếu A cần B trong lúc khởi tạo, còn B lại gọi A trước khi A hoàn tất, có thể xảy ra:

- Đọc trạng thái chưa được khởi tạo.
- Deadlock khi hai bên chờ nhau.
- Tạo instance trùng.
- Callback chạy vào object chưa sẵn sàng.

Một số hệ thống dùng khởi tạo nhiều pha: tạo cấu trúc trước, nối dependency sau, rồi mới đánh dấu READY. Cách khác là tách interface để phá cycle.

### 10.5. Readiness khác với existence

Một thư viện đã được load chưa chắc đã khởi tạo xong. Một service có process đang chạy chưa chắc đã sẵn sàng nhận request. Runtime cần phân biệt:

- Đã tìm thấy artifact.
- Đã load thành công.
- Đã resolve symbol.
- Đã khởi tạo.
- Đã sẵn sàng phục vụ chức năng.

## 11. Dependency tùy chọn, weak và runtime-loaded

### 11.1. Optional dependency

Một dependency tùy chọn chỉ cần cho một số tính năng. Nếu không có, ứng dụng có thể vẫn chạy ở chế độ giảm chức năng.

Ví dụ:

- Module export PDF chỉ cần khi người dùng xuất PDF.
- Plugin phân tích nâng cao chỉ cần cho một loại báo cáo.
- Driver thiết bị chỉ cần khi thiết bị đó được kết nối.

Ứng dụng cần công bố rõ tính năng nào phụ thuộc thành phần nào và hành vi khi dependency vắng mặt.

### 11.2. Weak dependency

Một số hệ thống có khái niệm weak dependency hoặc weak symbol: tham chiếu có thể không bắt buộc được resolve như dependency mạnh. Nếu không có symbol, chương trình phải có đường xử lý thay thế hợp lệ.

Weak reference là cơ chế kỹ thuật cụ thể của một số object format/loader; không nên giả định mọi runtime đều hỗ trợ hoặc có cùng semantics.

### 11.3. Dynamic loading

Ứng dụng có thể chủ động load module theo tên hoặc path khi chạy:

~~~text
Người dùng bật tính năng
        │
        ▼
Ứng dụng kiểm tra module
        │
        ▼
Load module
        │
        ▼
Resolve entry point
        │
        ▼
Kiểm tra version/capability
        │
        ▼
Khởi tạo và sử dụng
~~~

Dynamic loading giúp mở rộng hệ thống, nhưng lỗi thiếu file, sai architecture, thiếu symbol hoặc ABI mismatch có thể chỉ xuất hiện khi module được yêu cầu.

### 11.4. Plugin discovery

Một plugin manager có thể quét thư mục, đọc metadata hoặc nhận danh sách plugin được cấu hình. Cần kiểm tra:

- Plugin có được phép nạp không?
- Nguồn có đáng tin cậy không?
- ABI version có phù hợp?
- Dependency của plugin có đủ?
- Plugin có quyền truy cập nào?
- Unload có an toàn không?

Không nên nạp mọi file tìm thấy trong một thư mục có quyền ghi rộng.

## 12. Runtime dependency bên ngoài process

### 12.1. Service dependency

Ứng dụng có thể cần database, cache, broker hoặc service xác thực. Những dependency này không được loader nạp vào process; chúng được truy cập qua network hoặc IPC.

### 12.2. Hard dependency và soft dependency

- **Hard dependency:** chức năng hoặc process không thể hoạt động đúng nếu dependency không sẵn sàng.
- **Soft dependency:** hệ thống vẫn có thể chạy ở chế độ giảm chức năng, dùng cache hoặc trì hoãn thao tác.

Phân loại phụ thuộc vào nghiệp vụ. Một dịch vụ gửi email có thể là soft dependency đối với việc tạo đơn hàng, nhưng là hard dependency đối với chức năng gửi thông báo bắt buộc.

### 12.3. Startup dependency và request-time dependency

Một service có thể cần database để khởi tạo schema hoặc tải cấu hình, nên database là startup dependency. Một service khác có thể khởi động mà chưa kết nối database và chỉ cần nó khi có request, nên đó là request-time dependency.

Điều này ảnh hưởng readiness, retry và health check.

### 12.4. Dependency timeout và circuit breaker

Service dependency có thể chậm hoặc mất kết nối. Runtime cần deadline, timeout, retry có điều kiện, circuit breaker và fallback phù hợp. Không nên chờ vô hạn chỉ vì dependency được khai báo là bắt buộc.

### 12.5. Không tạo dependency cycle ở cấp dịch vụ một cách vô tình

Nếu service A chỉ sẵn sàng khi B sẵn sàng, còn B chỉ sẵn sàng khi A sẵn sàng, cả hai có thể không bao giờ báo READY. Cần phân biệt dependency khởi động với dependency chỉ cần khi xử lý request, hoặc thiết kế bootstrap/health semantics để phá vòng chờ.

## 13. Deployment closure

### 13.1. Tập thành phần cần triển khai

**Deployment closure** là tập artifact, resource, cấu hình và thành phần ngoài cần có để một ứng dụng hoặc chức năng hoạt động trong môi trường mục tiêu.

Nó có thể gồm:

- Executable.
- Shared libraries.
- Runtime host.
- Plugin bắt buộc.
- Native driver hoặc system package.
- File cấu hình và schema.
- Certificate hoặc secret reference.
- Service endpoint và quyền truy cập.
- Model/data/resource cần thiết.

### 13.2. Build thành công chưa chứng minh deployment đầy đủ

Máy build có thể đã cài sẵn library hoặc runtime mà package phát hành không chứa. Artifact chạy được trên máy build nhưng lỗi trên máy sạch do thiếu dependency.

Đây là lý do cần kiểm thử trên môi trường gần với deployment thực tế, tốt nhất là môi trường sạch hoặc image/container được tạo từ chính artifact phát hành.

### 13.3. Bundling và self-contained deployment

Ứng dụng có thể đóng gói runtime và library vào cùng thư mục hoặc image. Cách này giúp kiểm soát phiên bản và giảm phụ thuộc vào môi trường máy đích.

Tuy nhiên, self-contained không có nghĩa không có dependency:

- Vẫn phụ thuộc kernel và system call.
- Có thể phụ thuộc driver hoặc CPU feature.
- Có thể cần DNS, database hoặc dịch vụ ngoài.
- Có thể cần quyền, secret và cấu hình.

### 13.4. Container image

Container image có thể chứa executable, shared libraries, runtime và resource. Nhưng container vẫn dùng kernel của host và có thể cần volume, secret, network, device hoặc service bên ngoài.

Không nên coi image build thành công là bằng chứng toàn bộ dependency vận hành đã sẵn sàng.

### 13.5. Minimal image và missing dependency

Image tối giản có thể bỏ các thư viện mà ứng dụng vô tình dựa vào trên môi trường build. Cần phân tích dependency closure và chạy smoke test trên image cuối cùng, không chỉ trên stage build.

## 14. Quản lý dependency và lock

### 14.1. Dependency manifest

Một manifest có thể khai báo:

- Thành phần cần dùng.
- Phiên bản hoặc range.
- Nguồn package.
- Platform/architecture.
- Optional/required.
- Capability hoặc feature.

Manifest giúp công cụ resolver tạo graph nhất quán.

### 14.2. Lockfile

**Lockfile** ghi lại lựa chọn cụ thể của resolver, thường gồm phiên bản, nguồn và checksum hoặc metadata liên quan. Nó giúp các lần build/deploy tái tạo cùng một dependency set trong điều kiện phù hợp.

Lockfile không thay thế việc kiểm tra tính tương thích hoặc bảo mật. Một phiên bản đã khóa vẫn có thể chứa lỗ hổng hoặc không phù hợp môi trường đích.

### 14.3. Reproducible resolution

Để tái tạo dependency graph, cần kiểm soát:

- Manifest và lockfile.
- Repository/source.
- Phiên bản resolver.
- Platform target.
- Feature flags và optional dependency.
- Artifact integrity.

Nếu chỉ khóa phiên bản trực tiếp mà không khóa dependency bắc cầu, graph có thể thay đổi giữa các lần build tùy công cụ và nguồn package.

### 14.4. Vendoring

Vendoring là đưa mã hoặc package dependency vào repository hoặc artifact của dự án để kiểm soát nguồn và phiên bản. Nó có thể tăng khả năng tái tạo, nhưng cần quy trình cập nhật, kiểm tra bản vá và ghi nhận license.

### 14.5. Dependency update policy

Một chính sách cập nhật nên xác định:

- Cập nhật bảo mật khẩn cấp.
- Cập nhật bản vá định kỳ.
- Kiểm thử compatibility.
- Thời gian hỗ trợ phiên bản.
- Cách rollback.
- Người chịu trách nhiệm khi dependency gây sự cố.

Không cập nhật dependency cũng có rủi ro vì lỗ hổng và lỗi tích lũy theo thời gian.

## 15. Security và supply chain

### 15.1. Dependency là một phần bề mặt tấn công

Mỗi dependency thêm code, quyền và nguồn có thể ảnh hưởng đến chương trình. Một package bị xâm phạm có thể chạy mã trong quyền của ứng dụng hoặc thay đổi dữ liệu.

### 15.2. Nguồn và tính toàn vẹn

Nên xác minh:

- Package đến từ repository tin cậy.
- Artifact có checksum hoặc chữ ký hợp lệ.
- Phiên bản đúng với manifest/lockfile.
- Nguồn tải được kiểm soát.
- Build artifact có provenance phù hợp.

Checksum xác nhận nội dung khớp giá trị kỳ vọng; nó không tự chứng minh nguồn phát hành đáng tin nếu checksum cũng đến từ nguồn bị xâm phạm.

### 15.3. Transitive dependency cũng cần quản lý

Một dependency gián tiếp có thể chứa lỗ hổng hoặc mã độc dù ứng dụng không khai báo trực tiếp. Vì vậy, kiểm kê bảo mật cần bao phủ toàn bộ dependency closure, bao gồm dependency tùy chọn hoặc chỉ được load theo một tính năng.

### 15.4. Least privilege

Nếu một plugin hoặc service dependency không cần quyền truy cập toàn bộ hệ thống, hãy giới hạn quyền theo chức năng. ABI hoặc package boundary không tự tạo sandbox; cô lập quyền cần process, container hoặc cơ chế bảo vệ riêng.

### 15.5. SBOM

**Software Bill of Materials (SBOM)** là danh mục thành phần phần mềm có trong một artifact hoặc sản phẩm, có thể bao gồm tên, phiên bản, nguồn và quan hệ dependency.

SBOM hỗ trợ:

- Kiểm kê dependency.
- Đánh giá ảnh hưởng khi có lỗ hổng.
- Theo dõi license.
- Kiểm tra thành phần không được phép.
- Đối chiếu artifact giữa build và production.

SBOM chỉ hữu ích khi được tạo từ artifact thực tế, cập nhật và đủ phạm vi; một danh sách thủ công đã lỗi thời có thể bỏ sót dependency.

## 16. Chẩn đoán lỗi dependency

### 16.1. Lỗi thiếu dependency

Triệu chứng:

- Loader không tìm thấy library.
- Plugin không được load.
- Service không kết nối được.
- Resource hoặc config không tồn tại.
- Startup thất bại trước khi ứng dụng báo READY.

Kiểm tra:

- Tên và path thực tế.
- Search path và thứ tự tìm.
- Architecture/OS.
- Dependency closure.
- Quyền truy cập.
- Container image hoặc package đã triển khai.

### 16.2. Sai phiên bản hoặc ABI

Triệu chứng:

- Symbol không tồn tại.
- Symbol version không phù hợp.
- Module load được nhưng crash khi gọi.
- Kích thước/layout dữ liệu khác.
- Runtime support hoặc TLS không tương thích.

Kiểm tra:

- Phiên bản provider thực tế được nạp.
- ABI target của caller và callee.
- Binary metadata.
- Symbol table và dependency tree.
- Build flags và runtime version.

### 16.3. Dependency conflict

Triệu chứng:

- Hai module yêu cầu các phiên bản xung đột.
- Một thư viện được nạp từ path ngoài dự kiến.
- Hành vi khác nhau giữa máy do search path khác.
- Global state hoặc singleton bị nhân đôi.

Kiểm tra graph, resolver output, loader diagnostics và đường dẫn file thực tế được mở.

### 16.4. Dependency không sẵn sàng

Một service có thể được phân giải đúng nhưng không sẵn sàng:

- Database chưa hoàn tất startup.
- DNS chưa phân giải được.
- Broker đang phục hồi.
- Credential hết hạn.
- Connection pool chưa tạo được kết nối.

Phân biệt lỗi resolve artifact với lỗi availability của service. Cách phục hồi khác nhau: cài đúng library không giải quyết được database outage.

### 16.5. Công cụ quan sát

Tùy nền tảng có thể dùng:

- Dependency inspection của executable/shared library.
- Symbol table và binary metadata.
- Loader diagnostic log.
- Package manager graph hoặc lockfile.
- Process module map.
- Container/image inspection.
- Service health và connection telemetry.
- SBOM và vulnerability scanner.

Không có một công cụ duy nhất nhìn thấy mọi loại dependency. Cần ghép thông tin build, loader, process và service runtime.

## 17. Ví dụ tổng hợp: triển khai một dịch vụ

Một dịch vụ xử lý yêu cầu mạng, truy cập database và hỗ trợ plugin xuất báo cáo:

~~~text
Service executable
  ├──► Runtime host
  ├──► HTTP library
  │      ├──► TLS library
  │      └──► Compression library
  ├──► Data access library
  │      ├──► Database driver
  │      └──► Serialization library
  └──► Report plugin (optional)
         └──► Image/PDF library

External service dependencies:
  ├── Database service
  ├── Identity provider
  └── Message broker
~~~

### 17.1. Phân loại

- Runtime host, HTTP library và Data access library là dependency trực tiếp của executable theo thiết kế.
- TLS, Compression, Database driver và Serialization có thể là dependency gián tiếp.
- Report plugin là dependency tùy chọn được load khi tính năng được gọi.
- Database, Identity provider và Message broker là service dependency ngoài process.

### 17.2. Startup

Service cần load các shared library bắt buộc, resolve symbol và khởi tạo listener. Nếu database chỉ cần ở request time, service có thể vẫn khởi động nhưng chưa sẵn sàng cho một số chức năng. Chính sách readiness phải phản ánh điều này.

### 17.3. Khi bật tính năng báo cáo

Host tìm plugin, kiểm tra ABI version, resolve dependency của plugin rồi khởi tạo. Nếu Image/PDF library thiếu, chỉ tính năng báo cáo có thể thất bại; các chức năng khác vẫn hoạt động nếu dependency này thực sự optional.

### 17.4. Khi nâng cấp dependency

Nếu HTTP library được cập nhật, cần kiểm tra TLS/Compression version constraints, ABI compatibility, security fixes và test kết nối trên image triển khai cuối cùng.

### 17.5. Khi xảy ra lỗi production

Nếu loader báo thiếu TLS library, kiểm tra deployment closure và image. Nếu database timeout, kiểm tra service availability và network. Nếu plugin crash, kiểm tra ABI, version và dependency closure của plugin. Cùng là “dependency error” nhưng lớp nguyên nhân và cách xử lý khác nhau.

## 18. Nguyên tắc thiết kế đồ thị dependency

1. **Khai báo đúng direct dependency.** Không dựa vào dependency gián tiếp tình cờ được kéo vào.
2. **Giữ graph đơn giản.** Tránh dependency không cần thiết và cycle khó kiểm soát.
3. **Phân biệt giai đoạn.** Build, link, load, runtime, test và deployment closure không giống nhau.
4. **Xác định version constraint.** Nêu rõ range, ABI và platform được hỗ trợ.
5. **Kiểm soát resolution.** Biết loader/package manager chọn artifact nào và từ đâu.
6. **Xác định required/optional.** Ghi rõ tính năng nào bị ảnh hưởng khi thiếu dependency.
7. **Định nghĩa startup/readiness.** Không báo sẵn sàng trước khi hard dependency cần thiết đã sẵn sàng.
8. **Quản lý cycle.** Phá vòng phụ thuộc hoặc dùng khởi tạo nhiều pha có hợp đồng rõ.
9. **Giới hạn public boundary.** Dùng interface ổn định và tránh lộ chi tiết nội bộ.
10. **Kiểm tra deployment closure.** Test trên môi trường sạch hoặc image cuối.
11. **Theo dõi supply chain.** Lock version, xác minh nguồn và tạo SBOM.
12. **Có chiến lược cập nhật/rollback.** Kiểm tra compatibility và tác động bắc cầu trước khi phát hành.

## 19. Checklist phân tích một dependency graph

Khi điều tra một ứng dụng, hãy trả lời:

- Node gốc là executable, plugin hay service nào?
- Những direct dependency được khai báo là gì?
- Dependency bắc cầu đi qua nhánh nào?
- Có cycle hoặc strongly connected component không?
- Thành phần nào cần ở build, link, load và request time?
- Thành phần nào được link tĩnh, thành phần nào được load động?
- Loader/package manager tìm dependency từ đâu?
- Phiên bản và ABI constraint có khớp không?
- Có dependency optional hoặc lazy-loaded không?
- Có service/resource/config dependency ngoài process không?
- Deployment image có đủ dependency closure không?
- Có conflict hoặc duplicate version không?
- Dependency có nguồn tin cậy, checksum/chữ ký và SBOM không?
- Khi dependency lỗi, ứng dụng fail, degrade, retry hay chờ?
- Có thể rollback hoặc thay thế dependency mà không phá dữ liệu không?

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Direct dependency là gì?

**Trả lời:** Là thành phần mà một thành phần khác khai báo hoặc sử dụng trực tiếp theo contract của nó.

**Câu 2.** Transitive dependency là gì?

**Trả lời:** Là thành phần được cần thông qua một hoặc nhiều dependency trung gian.

**Câu 3.** Vì sao dependency closure quan trọng?

**Trả lời:** Vì chương trình có thể cần các thành phần ở nhiều tầng để load hoặc thực hiện chức năng; chỉ kiểm tra direct dependency có thể bỏ sót thành phần bắt buộc.

**Câu 4.** Dependency graph thường là loại đồ thị nào?

**Trả lời:** Đồ thị có hướng; nếu không có chu trình thì là DAG và có thể sắp xếp thứ tự theo quan hệ phụ thuộc.

**Câu 5.** Dependency cycle có luôn làm chương trình không chạy được không?

**Trả lời:** Không luôn luôn. Một số hệ thống hỗ trợ cycle bằng khởi tạo nhiều pha hoặc cơ chế trì hoãn, nhưng cycle làm thứ tự khởi tạo và quản lý phiên bản phức tạp hơn.

**Câu 6.** Build dependency có nhất thiết là runtime dependency không?

**Trả lời:** Không. Compiler hoặc code generator có thể chỉ cần khi build; artifact production có thể không cần chúng.

**Câu 7.** Static linking có loại bỏ mọi dependency không?

**Trả lời:** Không. Nó đưa một số code vào artifact nhưng vẫn có thể còn phụ thuộc OS, runtime, driver, resource và service bên ngoài.

**Câu 8.** Lazy loading có lợi và rủi ro gì?

**Trả lời:** Nó giảm công việc startup nhưng chuyển lỗi thiếu hoặc không tương thích dependency sang thời điểm tính năng được sử dụng.

**Câu 9.** Dependency diamond có thể gây vấn đề gì?

**Trả lời:** Hai nhánh có thể yêu cầu phiên bản không tương thích của cùng một dependency, tạo version conflict hoặc duplicate instance.

**Câu 10.** Package manager giải quyết dependency có bảo đảm loader sẽ load đúng ABI không?

**Trả lời:** Không tự động. Package resolution và binary ABI compatibility là các kiểm tra liên quan nhưng khác nhau.

**Câu 11.** Service dependency khác shared library dependency thế nào?

**Trả lời:** Service thường ở process khác và được truy cập qua IPC/network; shared library được loader nạp vào process theo cơ chế linking/loading.

**Câu 12.** Vì sao cần kiểm tra deployment closure trên image cuối?

**Trả lời:** Môi trường build có thể chứa library hoặc runtime không được đưa vào artifact triển khai; chỉ image cuối mới cho biết các dependency thực sự có sẵn.

**Câu 13.** SBOM giúp ích gì?

**Trả lời:** Nó kiểm kê thành phần và quan hệ dependency để đánh giá lỗ hổng, license, nguồn gốc và phạm vi ảnh hưởng.

## 21. Tóm lược tư duy

Phụ thuộc trực tiếp là thành phần được sử dụng hoặc khai báo ngay tại một node; phụ thuộc gián tiếp xuất hiện qua các node trung gian. Tập hợp các dependency có thể đi tới tạo thành dependency closure. Đồ thị này có thể là DAG hoặc chứa cycle, và cần được hiểu theo từng giai đoạn: build, link, load, runtime, test và deployment.

Library, module, package, plugin, resource và service là các loại thành phần khác nhau. Static linking, dynamic linking, lazy loading và service discovery có cơ chế phân giải riêng. Phiên bản, ABI, platform, search path và thứ tự khởi tạo quyết định liệu các thành phần có thể phối hợp được hay không.

Để vận hành đáng tin cậy, hãy khai báo direct dependency đúng, quản lý toàn bộ dependency closure, kiểm soát nguồn và phiên bản, kiểm tra artifact trên môi trường triển khai cuối, xác định required/optional dependency và có cách xử lý khi thành phần thiếu hoặc không sẵn sàng. Đây là nền tảng để hiểu phụ thuộc trực tiếp, gián tiếp và đồ thị thành phần cần thiết khi chạy trong runtime của chương trình và phần mềm nói chung.
