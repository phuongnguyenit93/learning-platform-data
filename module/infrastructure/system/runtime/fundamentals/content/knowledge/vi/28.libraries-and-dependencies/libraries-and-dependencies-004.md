# Phiên bản thư viện và giới hạn tương thích khi thay thế

> **Chương:** Thư viện và phụ thuộc
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học giải thích phiên bản thư viện, hợp đồng tương thích, đồ thị phụ thuộc và các ràng buộc runtime, hệ điều hành, kiến trúc cần xem xét khi nâng cấp hoặc thay thế một thư viện.

## 1. Vì sao phiên bản thư viện quan trọng?

Một chương trình thường không tự triển khai mọi chức năng. Nó sử dụng thư viện để xử lý định dạng, mã hóa, lưu trữ, giao tiếp mạng, giao diện thiết bị hoặc các dịch vụ nền tảng. Thư viện có vòng đời phát triển riêng và có thể thay đổi theo thời gian.

Khi thư viện được cập nhật, một số điều có thể thay đổi:

- Hàm, kiểu dữ liệu hoặc giao diện mà chương trình gọi.
- Quy ước nhị phân mà chương trình và thư viện dùng để giao tiếp.
- Hành vi mặc định, thuật toán, thứ tự xử lý hoặc cách báo lỗi.
- Định dạng dữ liệu lưu trữ hoặc giao thức trên mạng.
- Phiên bản runtime, hệ điều hành, kiến trúc CPU hoặc thư viện nền mà nó yêu cầu.
- Các thư viện phụ thuộc gián tiếp mà nó cần khi chạy.

Vì vậy, phiên bản mới hơn không tự động có nghĩa là có thể thay thế an toàn. Một bản cập nhật có thể sửa lỗi bảo mật nhưng cũng thay đổi ABI, hành vi hoặc định dạng dữ liệu. Một bản thay thế có thể cung cấp chức năng tương tự nhưng không thực hiện cùng hợp đồng.

Sau bài học, bạn cần có khả năng:

1. Phân biệt tên thư viện, phiên bản phát hành, phiên bản API và ABI.
2. Đọc các quy ước versioning và hiểu giới hạn của chúng.
3. Phân tích phụ thuộc trực tiếp, gián tiếp và xung đột phiên bản.
4. Phân biệt tương thích mã nguồn, nhị phân, hành vi và dữ liệu.
5. Xác định ràng buộc runtime, hệ điều hành, kiến trúc và loader.
6. Lập kế hoạch thay thế thư viện có kiểm thử, rollout và rollback.
7. Duy trì khả năng tái lập build và kiểm soát rủi ro chuỗi cung ứng.

## 2. Thư viện và dependency là gì?

**Thư viện (library)** là thành phần phần mềm cung cấp một tập chức năng hoặc dịch vụ để chương trình khác sử dụng. Nó có thể được đóng gói thành mã nguồn, object code, binary, module, package hoặc một dịch vụ được nạp riêng.

**Dependency (phụ thuộc)** là một thành phần mà chương trình hoặc một thành phần khác cần đến để build, nạp hoặc thực hiện chức năng. Phụ thuộc có thể là:

- **Trực tiếp:** chương trình khai báo hoặc gọi thư viện đó.
- **Gián tiếp (transitive):** thư viện trực tiếp lại cần một thư viện khác.
- **Build-time:** cần để biên dịch, liên kết hoặc đóng gói.
- **Load-time:** cần để loader nạp chương trình hoặc module.
- **Run-time:** cần khi thực hiện một chức năng cụ thể.
- **Optional:** chỉ cần cho một tính năng hoặc môi trường nhất định.

Một thành phần có thể đồng thời thuộc nhiều nhóm. Ví dụ, thư viện nén có thể là dependency trực tiếp khi build, được nạp động lúc khởi động và chỉ được gọi khi ứng dụng mở một định dạng tệp nhất định.

## 3. Phiên bản không chỉ là một con số

Một thư viện có thể có nhiều định danh phiên bản:

| Định danh | Mô tả |
|---|---|
| Product/release version | Phiên bản phát hành mà nhà cung cấp công bố |
| Package version | Phiên bản package trong hệ thống phân phối |
| API version | Phiên bản hợp đồng giao diện mà caller sử dụng |
| ABI version | Phiên bản hợp đồng nhị phân giữa caller và thư viện |
| Protocol version | Phiên bản giao thức trao đổi dữ liệu giữa các thành phần |
| Data/schema version | Phiên bản cấu trúc dữ liệu được lưu hoặc truyền |
| Build/revision identifier | Định danh cụ thể của artifact hoặc lần build |

Các định danh này có thể thay đổi độc lập. Ví dụ, nhà cung cấp có thể phát hành bản vá mới nhưng giữ API version; một package có thể đổi số phiên bản dù ABI vẫn tương thích; một dịch vụ có thể giữ binary version nhưng nâng protocol version.

### 3.1. Version number không mô tả đầy đủ artifact

Hai artifact có cùng chuỗi phiên bản vẫn có thể khác nhau do build flags, compiler, target architecture, cấu hình tính năng, bản vá của nhà phân phối hoặc nguồn build. Khi cần tái lập chính xác, nên ghi nhận checksum, build identifier, nguồn tải và metadata của artifact.

### 3.2. Version range là một điều kiện, không phải kết quả

Một khai báo như thư viện cần phiên bản từ một mức trở lên mô tả tập phiên bản được chấp nhận. Resolver vẫn phải chọn một phiên bản cụ thể dựa trên toàn bộ dependency graph, nguồn package, platform marker và chính sách khóa phiên bản.

## 4. Các quy ước versioning phổ biến

Nhiều dự án dùng Semantic Versioning với dạng MAJOR.MINOR.PATCH:

- **MAJOR:** thay đổi không tương thích theo hợp đồng versioning của dự án.
- **MINOR:** bổ sung chức năng theo cách được tuyên bố tương thích ngược.
- **PATCH:** sửa lỗi tương thích trong cùng dòng phiên bản.

Ví dụ, phiên bản 3.4.2 có thể được hiểu là major 3, minor 4, patch 2 nếu dự án thực sự tuân theo quy ước này.

### 4.1. SemVer là cam kết của nhà phát hành

SemVer chỉ hữu ích khi dự án định nghĩa API công khai rõ ràng và áp dụng quy tắc nhất quán. Nó không tự chứng minh ABI, hành vi, schema hoặc mọi phụ thuộc đều tương thích. Dự án có thể vô tình phá tương thích trong bản patch; một thay đổi hành vi cũng có thể gây lỗi dù chữ ký hàm không đổi.

### 4.2. Pre-release và build metadata

Một phiên bản có thể có nhãn alpha, beta, preview hoặc release candidate. Đây thường là dấu hiệu artifact chưa được xem như bản phát hành ổn định. Build metadata có thể phân biệt artifact mà không thay đổi thứ tự precedence theo quy ước SemVer.

Không nên tự động đưa pre-release vào production chỉ vì nó thỏa một so sánh chuỗi phiên bản. Hãy xem chính sách resolver và trạng thái hỗ trợ của nhà phát hành.

### 4.3. Không phải hệ thống nào cũng dùng SemVer

Một số nhà cung cấp dùng số năm, số build, nhánh phát hành dài hạn, mã ABI hoặc quy ước riêng. Không nên so sánh chuỗi version theo thứ tự từ điển; ví dụ phiên bản 2.10 không nhất thiết nhỏ hơn 2.9 chỉ vì ký tự đầu tiên khác nhau. Cần dùng quy tắc so sánh của hệ thống phát hành.

## 5. API compatibility và ABI compatibility

**API (Application Programming Interface)** là hợp đồng ở mức mã nguồn hoặc giao diện logic: tên hàm, tham số, kiểu, kiểu trả về, semantics và điều kiện lỗi.

**ABI (Application Binary Interface)** là hợp đồng ở mức nhị phân: cách truyền tham số, layout cấu trúc, tên symbol, quy ước gọi hàm, cách trả kết quả, alignment, exception/unwind metadata và các chi tiết liên kết/nạp.

Một chương trình có thể biên dịch lại thành công với API mới nhưng binary cũ vẫn không thể nạp thư viện mới nếu ABI đã thay đổi. Ngược lại, ABI có thể giữ nguyên nhưng semantics hàm thay đổi khiến chương trình chạy sai.

### 5.1. Ví dụ thay đổi API

Giả sử phiên bản cũ cung cấp:

~~~text
result = parse(input, options)
~~~

Phiên bản mới đổi tên tham số, thay kiểu options hoặc đổi cách trả lỗi. Caller có thể cần sửa mã và build lại. Đây là thay đổi API, dù thư viện vẫn cung cấp chức năng phân tích dữ liệu.

### 5.2. Ví dụ thay đổi ABI

Một thư viện đổi layout của cấu trúc được chia sẻ trực tiếp giữa caller và library, thay calling convention hoặc bỏ symbol mà binary cũ cần. Binary cũ có thể không liên kết hoặc không chạy đúng khi dùng thư viện mới.

### 5.3. API/ABI không bao quát toàn bộ tương thích

Ngay cả khi API và ABI tương thích, thư viện vẫn có thể thay đổi thời gian timeout, thứ tự callback, chính sách retry, giá trị mặc định, cách xử lý Unicode, quy tắc đồng bộ hoặc nội dung lỗi. Những thay đổi này thuộc hành vi và có thể phá giả định của ứng dụng.

## 6. Các chiều tương thích

Khi thay thế thư viện, hãy kiểm tra nhiều chiều riêng biệt:

| Chiều tương thích | Câu hỏi cần trả lời |
|---|---|
| Source compatibility | Mã nguồn hiện tại có build với giao diện mới không? |
| Binary compatibility | Binary hiện tại có link/load và gọi đúng ABI không? |
| Behavioral compatibility | Kết quả, thứ tự, lỗi, timeout và side effect có còn đúng không? |
| Data compatibility | Dữ liệu cũ có đọc được và dữ liệu mới có được consumer cũ hiểu không? |
| Protocol compatibility | Các thành phần triển khai phiên bản khác nhau có giao tiếp được không? |
| Runtime compatibility | Runtime, loader và thư viện nền có hỗ trợ artifact không? |
| Platform compatibility | OS, architecture, CPU feature và ABI hệ thống có phù hợp không? |
| Operational compatibility | Cấu hình, logging, metrics, resource limits và cách triển khai có phù hợp không? |

### 6.1. Tương thích ngược và xuôi

Tương thích ngược thường mô tả phiên bản mới tiếp tục hỗ trợ caller hoặc dữ liệu từ phiên bản cũ. Tương thích xuôi thường mô tả phiên bản cũ có thể làm việc với caller hoặc dữ liệu từ phiên bản mới trong một phạm vi được định nghĩa.

Hai khái niệm này luôn cần xác định đối tượng so sánh. Một thư viện có thể tương thích ngược ở API nhưng không tương thích xuôi về schema dữ liệu; một protocol có thể cho phép client mới nói chuyện với server cũ nhưng chỉ khi client không dùng tính năng mới.

### 6.2. Tương thích không có nghĩa mọi hành vi giống hệt

Một phiên bản mới có thể sửa bug hoặc thay đổi hành vi chưa từng được cam kết. Tuy nhiên, ứng dụng có thể vô tình phụ thuộc vào hành vi đó. Khi đánh giá thay thế, cần phân biệt hợp đồng được tài liệu hóa với hành vi quan sát được trong hệ thống hiện tại.

## 7. Đồ thị phụ thuộc và xung đột phiên bản

Một ứng dụng có thể phụ thuộc trực tiếp vào thư viện A và B. A lại cần C phiên bản 2, trong khi B cần C phiên bản 3. Đây là xung đột phụ thuộc gián tiếp.

~~~mermaid
flowchart TD
    App[Ứng dụng] --> A[Thư viện A]
    App --> B[Thư viện B]
    A --> C2[C phiên bản 2]
    B --> C3[C phiên bản 3]
~~~

Không phải runtime nào cũng cho phép hai phiên bản của cùng một thư viện cùng tồn tại trong một process. Một số hệ thống có thể nạp side-by-side nếu tên, namespace, symbol hoặc isolation khác nhau; hệ thống khác chỉ có một bản được chọn hoặc có thể gặp xung đột symbol.

### 7.1. Dependency graph

Đồ thị phụ thuộc mô tả các thành phần và quan hệ yêu cầu giữa chúng. Resolver phải tìm một tập phiên bản thỏa các ràng buộc đồng thời, bao gồm:

- Version range của từng dependency.
- Phiên bản runtime hoặc platform tối thiểu.
- Kiến trúc CPU và loại binary.
- Package source, repository và trust policy.
- Tính loại trừ hoặc tương thích giữa các package.
- Ràng buộc tính năng và các thành phần optional.

### 7.2. Dependency hell

Dependency hell là tình trạng khó tìm một tập phiên bản có thể cùng build, load hoặc chạy. Nguyên nhân có thể là range xung đột, phụ thuộc không được khai báo đầy đủ, package thay đổi artifact, symbol trùng, ABI không tương thích hoặc hai thành phần yêu cầu các phiên bản runtime khác nhau.

### 7.3. Một dependency có thể được nạp ở nhiều thời điểm

Build system có thể dùng một phiên bản để compile, linker chọn một ABI, loader tìm binary ở thời điểm khởi động, và plugin loader lại tìm thư viện khác khi chạy một tính năng. Vì thế, kiểm tra dependency graph khi build chưa chắc mô tả chính xác mọi module được nạp ở runtime.

## 8. Version constraint và dependency resolution

Khai báo dependency có thể dùng phiên bản chính xác, khoảng phiên bản, wildcard, nhánh, feature hoặc platform marker. Cú pháp cụ thể tùy package manager.

Các chiến lược phổ biến:

- **Exact pin:** yêu cầu đúng một phiên bản.
- **Range:** chấp nhận một khoảng phiên bản.
- **Floating/latest:** resolver chọn phiên bản mới nhất thỏa điều kiện tại thời điểm giải quyết.
- **Feature selection:** chỉ chọn các phần tính năng cần thiết.
- **Platform condition:** chỉ áp dụng dependency trên OS, architecture hoặc môi trường cụ thể.

### 8.1. Exact pin

Pin phiên bản cụ thể giúp kết quả build dễ tái lập hơn, nhưng cần có quy trình cập nhật định kỳ để nhận bản vá bảo mật và sửa lỗi. Pin cũ mãi mãi có thể biến thành rủi ro bảo trì.

### 8.2. Version range

Range linh hoạt hơn và có thể nhận bản vá hoặc tính năng tương thích. Tuy nhiên, cùng một khai báo có thể resolve ra phiên bản khác nhau vào hai thời điểm khác nhau nếu không khóa kết quả.

### 8.3. Resolver không thể suy ra semantics

Resolver có thể xác nhận các range khai báo không xung đột và package có thể cài đặt. Nó không nhất thiết biết hai thư viện có dùng chung global state, có tương thích ABI, có thể đọc cùng schema hay có hành vi giống nhau không. Những điều đó cần metadata đáng tin cậy và kiểm thử ở cấp ứng dụng.

## 9. Lockfile, artifact identity và build tái lập

Lockfile hoặc dependency lock record lưu kết quả giải quyết dependency: phiên bản cụ thể, nguồn package và đôi khi checksum hoặc thông tin artifact. Mục tiêu là để những lần build khác nhau dùng cùng tập dependency đã được xác nhận.

Một build tái lập cần kiểm soát thêm:

- Phiên bản compiler, linker, runtime và build tool.
- Target OS, architecture, ABI và feature flags.
- Nguồn package và quy tắc xác thực.
- Checksum hoặc chữ ký của artifact.
- Biến môi trường và cấu hình ảnh hưởng build.
- Script tạo mã hoặc bước generate phụ thuộc thời gian.

### 9.1. Lockfile không đảm bảo runtime sẽ nạp đúng binary

Lockfile giúp khóa dependency ở cấp build/package. Khi deploy, loader vẫn có thể tìm một shared library khác qua search path, system directory, environment hoặc plugin directory. Cần xác minh artifact thực sự được nạp trong môi trường chạy.

### 9.2. Không nên sửa lockfile thủ công mà không hiểu resolver

Thay đổi một dòng version trong lockfile có thể làm mất metadata, checksum hoặc quan hệ dependency đã được resolver tính toán. Nên dùng package manager tương ứng để cập nhật và review diff của toàn bộ graph.

### 9.3. Reproducibility và freshness là hai mục tiêu cần cân bằng

Build tái lập dùng cùng đầu vào cho cùng kết quả; cập nhật dependency nhằm nhận bản sửa lỗi và bảo mật. Một quy trình tốt giữ lockfile ổn định trong từng release nhưng vẫn có lịch rà soát, nâng cấp và phát hành lại.

## 10. Ràng buộc runtime, hệ điều hành và kiến trúc

Một thư viện không chỉ phụ thuộc vào phiên bản của chính nó. Artifact có thể được build cho một tập điều kiện cụ thể:

- Hệ điều hành và phiên bản API nền tảng tối thiểu.
- Kiến trúc CPU, instruction set và word size.
- ABI của hệ thống và quy ước gọi hàm.
- Runtime hoặc system library cần có.
- Kiểu binary, định dạng object và định dạng thư viện.
- Feature flags, driver hoặc thiết bị được hỗ trợ.

Một thư viện build cho kiến trúc hoặc ABI khác có thể không được loader chấp nhận dù tên và version giống nhau. Một thư viện yêu cầu runtime mới hơn có thể nạp thất bại hoặc thiếu symbol trên môi trường cũ.

### 10.1. Architecture và CPU feature

Binary có thể yêu cầu instruction set hoặc extension mà CPU đích không hỗ trợ. Một số package phát hành nhiều biến thể binary cho các kiến trúc hoặc mức CPU khác nhau. Cần chọn artifact đúng target và kiểm tra CPU feature trước khi chạy đường mã tương ứng.

### 10.2. Runtime baseline

Thư viện có thể yêu cầu một phiên bản runtime tối thiểu, một tập API hoặc một cơ chế quản lý bộ nhớ cụ thể. Nâng thư viện có thể kéo theo yêu cầu nâng runtime của toàn ứng dụng. Cần đánh giá thay đổi này như một migration riêng.

### 10.3. System library và driver

Một dependency có thể dựa vào thư viện hệ thống, driver, firmware hoặc dịch vụ nền. Package manager có thể không quản lý các thành phần đó. Môi trường chạy thực tế cần được kiểm tra để phát hiện thiếu dependency bên ngoài.

## 11. Static library và dynamic/shared library

Có hai cách phổ biến để cung cấp mã thư viện cho chương trình:

| Cách liên kết | Thời điểm kết hợp | Đặc điểm chính |
|---|---|---|
| Static linking | Mã thư viện được đưa vào binary trong quá trình liên kết | Artifact độc lập hơn về việc tìm thư viện lúc chạy, nhưng cần build lại để nhận bản cập nhật |
| Dynamic/shared linking | Binary tham chiếu tới thư viện được loader nạp khi chạy | Có thể chia sẻ một bản giữa nhiều chương trình và cập nhật riêng, nhưng phụ thuộc vào khả năng tìm và tương thích ABI lúc load |

### 11.1. Static linking không loại bỏ mọi dependency

Binary liên kết tĩnh vẫn có thể phụ thuộc runtime hệ thống, loader, kernel interface, driver hoặc thư viện được nạp động ở phần khác. Ngoài ra, bản vá thư viện static thường yêu cầu rebuild và phát hành lại binary.

### 11.2. Dynamic linking tạo ràng buộc ở thời điểm load

Loader cần tìm đúng thư viện và symbol. Nếu thư viện không có, sai kiến trúc, sai ABI hoặc thiếu dependency bậc hai, chương trình có thể không khởi động được. Nếu loader tìm nhầm một bản có cùng tên nhưng không tương thích, lỗi có thể xuất hiện muộn hơn khi gọi symbol.

### 11.3. Side-by-side versioning

Một số môi trường cho phép cài nhiều phiên bản thư viện cạnh nhau bằng tên file, directory, namespace hoặc manifest khác nhau. Cách này hỗ trợ ứng dụng cũ và mới cùng tồn tại, nhưng cần quản lý search path và identity rõ ràng để tránh nạp nhầm.

### 11.4. Symbol collision và global state

Hai thư viện có thể export symbol trùng tên hoặc giữ singleton/global state mà caller kỳ vọng chỉ có một bản. Nạp hai phiên bản trong cùng process có thể dẫn đến symbol resolution không mong muốn, hai bản runtime quản lý tài nguyên khác nhau hoặc object được tạo bởi một allocator rồi giải phóng bởi allocator khác.

## 12. Thay thế thư viện: cùng chức năng chưa chắc cùng hợp đồng

Thay thư viện A bằng thư viện B có thể giảm chi phí, thay đổi giấy phép, cải thiện hiệu năng hoặc loại bỏ một dependency cũ. Tuy nhiên, hai thư viện có cùng mục đích không nhất thiết có cùng API, ABI, semantics hoặc mô hình tài nguyên.

Trước khi thay thế, cần xác định:

- Chức năng nào đang được sử dụng thực tế?
- Hợp đồng nào là public và hợp đồng nào chỉ là chi tiết triển khai?
- Dữ liệu hoặc định dạng nào được lưu lâu dài?
- Ai sở hữu buffer, object, handle và callback?
- Lỗi, timeout, retry và cancellation được biểu diễn ra sao?
- Có phụ thuộc vào thứ tự gọi, thread affinity hoặc global state không?
- Thư viện mới có đáp ứng yêu cầu license, bảo mật và platform không?

### 12.1. Compatibility adapter

Một adapter có thể giữ giao diện mà ứng dụng đang sử dụng, rồi chuyển đổi lời gọi sang thư viện mới. Adapter hữu ích khi khác biệt API nhỏ hoặc có thể ánh xạ rõ ràng.

Adapter không tự giải quyết khác biệt semantics. Nếu thư viện mới không hỗ trợ một hành vi cũ, adapter cần định nghĩa cách thay đổi hành vi, báo lỗi hoặc loại bỏ tính năng đó.

### 12.2. Data migration

Nếu thư viện thay đổi schema, cache format, index hoặc file format, việc thay binary có thể chưa đủ. Cần kế hoạch chuyển đổi dữ liệu, kiểm tra khả năng đọc dữ liệu cũ, xử lý dữ liệu tạo trong giai đoạn chuyển tiếp và quy trình rollback.

### 12.3. Ownership và allocator boundary

Nếu object hoặc buffer được cấp phát bởi một thư viện, cần giải phóng theo đúng hợp đồng sở hữu. Không nên tạo object bằng allocator của thư viện cũ rồi giải phóng bằng allocator của thư viện mới, trừ khi ABI quy định rõ điều đó an toàn. Cùng nguyên tắc áp dụng cho handle, callback và resource cleanup.

## 13. Chiến lược migration phiên bản

Một thay đổi dependency có thể triển khai theo từng giai đoạn:

~~~mermaid
flowchart TD
    A[Kiểm kê dependency hiện tại] --> B[Đọc release notes và compatibility contract]
    B --> C[Resolve graph và kiểm tra platform]
    C --> D[Build và test với phiên bản mới]
    D --> E[Chạy song song / shadow / canary]
    E --> F{Metrics và hành vi đạt yêu cầu?}
    F -->|Có| G[Rollout dần]
    G --> H[Theo dõi production]
    F -->|Không| I[Rollback hoặc disable feature]
    I --> J[Điều tra và sửa migration]
~~~

### 13.1. Inventory trước khi nâng cấp

Lập danh sách thư viện trực tiếp, gián tiếp, phiên bản thực tế được nạp, nguồn artifact, license, owner và chức năng sử dụng. Xác định dependency nào đã hết hỗ trợ hoặc có lỗ hổng cần ưu tiên.

### 13.2. Đọc release notes và compatibility policy

Tìm các thay đổi API/ABI, hành vi, schema, default, deprecation, yêu cầu runtime tối thiểu, platform support và migration note. Nếu nhà phát hành không công bố hợp đồng tương thích, cần kiểm thử sâu hơn và tránh suy luận từ số version.

### 13.3. Nâng theo bước nhỏ

Nếu nhiều dependency thay đổi cùng lúc, khi có lỗi sẽ khó xác định nguyên nhân. Có thể nâng theo nhóm nhỏ, khóa kết quả từng bước và ghi lại thay đổi dependency graph để dễ phân tích.

### 13.4. Canary và rollout

Canary cho phép một phần traffic hoặc một nhóm worker sử dụng phiên bản mới. So sánh error rate, latency, resource use, crash, output correctness và các chỉ số nghiệp vụ với phiên bản cũ trước khi mở rộng.

## 14. Kiểm thử tương thích trước khi phát hành

Một bộ kiểm thử thay thế thư viện nên bao phủ nhiều lớp:

- **Build test:** mã nguồn và liên kết có thành công với dependency mới không?
- **Load test:** loader có tìm và nạp đúng artifact, symbol và dependency bậc hai không?
- **API/ABI test:** giao diện và binary contract có đáp ứng yêu cầu không?
- **Behavior test:** đầu vào đại diện có cho kết quả, lỗi và side effect mong đợi không?
- **Data compatibility test:** dữ liệu cũ, dữ liệu mới và quá trình migration có hoạt động không?
- **Integration test:** các dependency có phối hợp đúng trong ứng dụng thật không?
- **Performance test:** latency, throughput, CPU, memory và I/O có thay đổi ngoài dự kiến không?
- **Failure test:** timeout, cancellation, resource exhaustion và lỗi dependency được xử lý đúng không?

### 14.1. Compatibility matrix

Kiểm thử trên một môi trường duy nhất có thể bỏ sót khác biệt platform. Có thể lập ma trận theo:

| Trục | Các biến thể cần cân nhắc |
|---|---|
| OS | Phiên bản hệ điều hành được hỗ trợ |
| Architecture | CPU architecture và feature level |
| Runtime | Phiên bản runtime và system library |
| Deployment | Container, VM, bare metal hoặc thiết bị nhúng |
| Dependency set | Tổ hợp thư viện trực tiếp và gián tiếp |
| Data state | Dữ liệu mới, dữ liệu cũ và dữ liệu sau migration |

Không nhất thiết chạy mọi tổ hợp nếu số lượng quá lớn. Hãy chọn các tổ hợp đại diện, các biên hỗ trợ và môi trường có rủi ro cao nhất.

### 14.2. Contract test và golden test

Contract test xác nhận thư viện mới vẫn đáp ứng những hành vi mà caller phụ thuộc. Golden test so sánh kết quả với tập dữ liệu chuẩn đã được xác minh. Cần cập nhật golden output có review khi thay đổi là có chủ đích; không nên chấp nhận mọi khác biệt chỉ để làm test xanh.

### 14.3. Test binary và loader trong môi trường deploy

Chạy thử artifact đã đóng gói trong image hoặc máy gần với production. Kiểm tra search path, biến môi trường, symbol resolution, quyền truy cập, thư viện nền và module/plugin được nạp muộn. Một test chạy trong máy build có thể thành công nhờ thư viện cài sẵn nhưng artifact deploy lại thiếu dependency.

## 15. Bảo mật và chuỗi cung ứng thư viện

Dependency là một phần của bề mặt tấn công. Mỗi thư viện có thể đưa vào mã thực thi, parser, protocol handler, script build hoặc công cụ triển khai. Rủi ro không chỉ đến từ bug trong mã mà còn từ nguồn package và quy trình phân phối.

Các điểm cần kiểm tra:

- Nguồn tải và danh tính nhà phát hành.
- Checksum hoặc chữ ký của artifact.
- Lịch sử lỗ hổng và thời gian hỗ trợ.
- Dependency gián tiếp và package không còn được duy trì.
- Script cài đặt, build hook và mã chạy trong quá trình build.
- License và nghĩa vụ phân phối.
- Quyền truy cập mà thư viện được cấp khi chạy.

### 15.1. Phiên bản mới có thể chứa bản vá bảo mật

Không nên trì hoãn mọi nâng cấp chỉ vì muốn giữ build ổn định. Cần đánh giá mức độ nghiêm trọng, khả năng bị khai thác, phạm vi sử dụng và phiên bản đã được vá. Với lỗ hổng nghiêm trọng, có thể cần cập nhật ngoài chu kỳ thông thường nhưng vẫn phải chạy các kiểm tra tương thích thiết yếu.

### 15.2. Pin phiên bản không đủ để xác thực artifact

Một version tag có thể trỏ đến artifact khác nhau nếu repository hoặc quy trình phát hành bị thay đổi. Checksum, chữ ký và nguồn tin cậy giúp xác nhận nội dung thực tế. Lockfile nên ghi nguồn và hash khi hệ sinh thái hỗ trợ.

### 15.3. Theo dõi end-of-life

Thư viện hết hỗ trợ có thể không còn nhận bản vá hoặc không còn tương thích với runtime/OS mới. Cần có owner và kế hoạch nâng cấp, thay thế hoặc cô lập; tránh để dependency vô chủ tồn tại vô thời hạn.

## 16. Rollback và khả năng quay lại phiên bản cũ

Rollback chỉ an toàn nếu phiên bản cũ vẫn có thể chạy với trạng thái dữ liệu và môi trường hiện tại.

Trước khi triển khai, hãy xác định:

- Binary/package cũ có còn được lưu và xác thực không?
- Dependency graph cũ có được khóa và tái tạo không?
- Schema dữ liệu mới có đọc được bởi phiên bản cũ không?
- Có migration một chiều nào đã chạy không?
- Cấu hình hoặc protocol đã thay đổi có tương thích với bản cũ không?
- Có thể chạy song song hai phiên bản trong giai đoạn chuyển tiếp không?

### 16.1. Expand-contract migration

Với thay đổi schema hoặc protocol, có thể dùng quy trình expand-contract:

1. Mở rộng schema để hỗ trợ cả định dạng cũ và mới.
2. Phát hành consumer có thể đọc cả hai định dạng.
3. Chuyển producer sang ghi định dạng mới.
4. Xác minh không còn consumer cũ.
5. Loại bỏ hỗ trợ định dạng cũ trong một release sau.

Cách này tạo khoảng tương thích trong thời gian rollout. Nó không phù hợp với mọi thay đổi và cần quản lý chính xác thứ tự triển khai.

### 16.2. Rollback binary và rollback dữ liệu là hai việc khác nhau

Quay lại binary cũ không tự đảo ngược dữ liệu đã chuyển đổi. Nếu migration phá tương thích ngược, cần backup, reverse migration, dual-read/dual-write hoặc kế hoạch forward-fix. Phải thử quy trình phục hồi trước khi dựa vào nó trong production.

### 16.3. Giữ nguyên dependency set của từng release

Nên lưu artifact, lockfile, build metadata và cấu hình triển khai cho mỗi release. Nhờ đó có thể tái tạo phiên bản cũ mà không phải resolve lại các range theo trạng thái repository hiện tại.

## 17. Tình huống thực tế: thay thư viện lưu trữ

Một dịch vụ dùng thư viện A để ghi và đọc file dữ liệu. Nhóm phát triển muốn thay bằng thư viện B vì A đã hết hỗ trợ và B có hiệu năng tốt hơn. Hai thư viện cùng cung cấp thao tác đọc/ghi, nhưng khác nhau về ABI, schema và cách quản lý buffer.

### 17.1. Kiểm tra hợp đồng

Trước hết, nhóm cần lập danh sách những gì ứng dụng thật sự dùng: hàm đọc/ghi, kiểu dữ liệu, lỗi trả về, timeout, callback, ownership của buffer và cách đóng handle. Chỉ so sánh tên hàm tương đương là chưa đủ.

### 17.2. Kiểm tra dữ liệu

Nếu B dùng schema hoặc file format mới, phải xác định B có đọc được dữ liệu A đã tạo hay không. Nếu không, cần converter, dual-read hoặc một giai đoạn migration riêng. Cũng cần xác định phiên bản ứng dụng cũ có thể đọc dữ liệu do B tạo không.

### 17.3. Kiểm tra runtime và deploy

Nhóm xác minh binary B đúng kiến trúc, ABI và runtime baseline của môi trường production. Họ kiểm tra loader tìm đúng shared library, dependency bậc hai có mặt và license cho phép cách phân phối dự kiến.

### 17.4. Kiểm thử và rollout

Build test xác nhận tích hợp, contract test xác nhận hành vi, data test xác nhận file cũ, performance test đo tải đại diện. Sau đó một nhóm worker dùng B trong canary; metrics và output được so sánh với A trước khi rollout toàn bộ.

### 17.5. Kế hoạch rollback

Trước khi phát hành, nhóm lưu artifact A, lockfile cũ và cấu hình triển khai. Nếu B đã ghi dữ liệu theo format mới, rollback binary chỉ an toàn khi A đọc được dữ liệu đó hoặc có bước phục hồi dữ liệu. Nếu không, phải dùng expand-contract, backup hoặc forward-fix.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Version mới hơn luôn tương thích. | Cần kiểm tra API, ABI, hành vi, dữ liệu và platform. |
| Cùng major version luôn an toàn. | Điều này chỉ có ý nghĩa nếu nhà phát hành tuân thủ hợp đồng versioning. |
| Build thành công chứng minh runtime tương thích. | Loader, ABI, dependency bậc hai và môi trường deploy vẫn có thể lỗi. |
| Cùng tên thư viện là cùng artifact. | Cần xác minh nguồn, checksum, build identity và target. |
| Dependency trực tiếp là toàn bộ dependency. | Phụ thuộc gián tiếp có thể kéo theo xung đột hoặc lỗ hổng. |
| Lockfile bảo đảm production nạp đúng binary. | Loader có thể tìm thư viện khác qua search path hoặc môi trường. |
| Static linking không còn dependency. | Runtime, kernel, driver và thành phần động khác vẫn có thể cần. |
| Dynamic linking luôn cho phép thay thư viện độc lập. | ABI, symbol, global state và search path có thể ràng buộc caller. |
| Adapter tự làm hai thư viện tương thích. | Adapter chỉ ánh xạ được các khác biệt có semantics xác định. |
| Rollback binary là đủ. | Dữ liệu, schema, protocol và side effect cũng cần tương thích ngược. |
| Pin phiên bản là đủ an toàn. | Cần xác thực artifact, theo dõi lỗ hổng và end-of-life. |
| Canary chỉ cần xem ứng dụng có khởi động không. | Cần so sánh output, lỗi, latency, resource use và chỉ số nghiệp vụ. |

## 19. Checklist đánh giá phiên bản và thay thế thư viện

Trước khi nâng hoặc thay một dependency, hãy hỏi:

1. Thư viện cung cấp chức năng nào và chức năng nào thực sự được ứng dụng sử dụng?
2. Phiên bản release, package, API, ABI, protocol và schema có được phân biệt không?
3. Nhà phát hành dùng SemVer hay quy ước versioning riêng?
4. Release notes có ghi breaking change, deprecation hoặc migration step không?
5. Có thay đổi API, ABI, hành vi, default, error handling hoặc threading model không?
6. Có thay đổi schema, file format hoặc protocol không?
7. Dependency graph trực tiếp và gián tiếp gồm những thành phần nào?
8. Version range có xung đột hoặc tạo nhiều kết quả resolve khác nhau không?
9. Lockfile có khóa đúng phiên bản, nguồn và checksum không?
10. Artifact có đúng OS, architecture, ABI, CPU feature và runtime baseline không?
11. Static/dynamic linking và loader search path có thay đổi không?
12. Có symbol collision, global state hoặc allocator boundary không?
13. License và nguồn artifact có được xác minh không?
14. Thư viện còn được hỗ trợ và đã có bản vá bảo mật phù hợp không?
15. Build, load, contract, integration, data và performance test đã chạy chưa?
16. Có kiểm thử trên môi trường deploy và các platform được hỗ trợ không?
17. Canary có metrics và ngưỡng dừng rõ ràng không?
18. Dữ liệu có thể đọc bởi phiên bản cũ nếu rollback không?
19. Artifact, lockfile và cấu hình của release trước có sẵn không?
20. Ai chịu trách nhiệm theo dõi dependency và lịch nâng cấp tiếp theo?

## 20. Bài tập vận dụng

### Bài 1 — Phân biệt các định danh phiên bản

Một thư viện phát hành package version mới nhưng giữ nguyên API version. Hãy nêu những thông tin cần kiểm tra trước khi kết luận binary cũ có thể dùng với package mới.

### Bài 2 — Đọc SemVer

Một dự án tuyên bố tuân theo SemVer và phát hành bản minor mới. Hãy giải thích thay đổi nào được kỳ vọng tương thích ngược và vì sao vẫn cần kiểm thử hành vi.

### Bài 3 — Xung đột dependency gián tiếp

Ứng dụng A cần thư viện B, B cần C phiên bản 2; thư viện D cũng được ứng dụng dùng và cần C phiên bản 3. Hãy phân tích các cách resolver hoặc kiến trúc runtime có thể giải quyết xung đột.

### Bài 4 — API hay ABI?

Một bản thư viện đổi layout cấu trúc được truyền trực tiếp qua ranh giới binary nhưng giữ nguyên tên hàm. Hãy giải thích vì sao API có thể vẫn nhìn giống nhau nhưng ABI có thể đã bị phá.

### Bài 5 — Lockfile và loader

Một build CI dùng lockfile và chạy thành công, nhưng production báo thiếu symbol khi khởi động. Hãy nêu các nguyên nhân có thể liên quan đến loader, search path, artifact và runtime baseline.

### Bài 6 — Static hay dynamic

Một sản phẩm cần cập nhật thư viện bảo mật thường xuyên nhưng cũng cần chạy trên nhiều máy có môi trường khác nhau. Hãy so sánh static linking và dynamic linking theo triển khai, cập nhật và kiểm soát ABI.

### Bài 7 — Thay thư viện lưu trữ

Thư viện mới có API tương tự nhưng file format khác. Hãy đề xuất adapter hoặc data migration và xác định điều kiện để phiên bản cũ có thể đọc dữ liệu mới sau rollback.

### Bài 8 — Lập kế hoạch rollout

Thiết kế một kế hoạch nâng thư viện qua canary. Nêu test, metrics, ngưỡng dừng, artifact cần giữ và cách xử lý khi lỗi chỉ xuất hiện trên một kiến trúc CPU.

## 21. Kết luận

Phiên bản thư viện là một phần của hợp đồng giữa các thành phần phần mềm. Khi nâng cấp hoặc thay thế, cần đánh giá API, ABI, hành vi, dữ liệu, protocol, dependency graph và ràng buộc runtime/platform. Version number hoặc kết quả build riêng lẻ không đủ chứng minh tương thích.

Một quy trình an toàn kiểm kê dependency, xác minh artifact, khóa kết quả build, kiểm thử trên môi trường deploy, rollout có quan sát và chuẩn bị rollback. Đặc biệt, rollback binary chỉ có ý nghĩa khi dữ liệu và protocol vẫn tương thích hoặc có kế hoạch phục hồi. Quản lý dependency tốt giúp hệ thống vừa nhận được bản vá và cải tiến, vừa giữ được khả năng tái lập, vận hành và phục hồi.
