# Yêu cầu tập lệnh, thư viện hệ thống và phiên bản dịch vụ runtime

Một gói phần mềm không chỉ gồm các file chương trình. Để chạy được trên máy đích, nó còn có thể cần tập lệnh khởi động, interpreter, shell, thư viện hệ thống, dynamic loader, runtime engine, dịch vụ nền và một tập phiên bản API hoặc protocol tương thích. Gói có thể được cài đặt thành công nhưng vẫn không khởi động được nếu thiếu một interpreter; có thể tìm thấy thư viện nhưng không nạp được vì sai ABI; hoặc kết nối được tới một dịch vụ nhưng không hiểu phiên bản protocol mà dịch vụ đó cung cấp.

**Tương thích khi triển khai (deployment compatibility)** là khả năng artifact hoạt động đúng trong môi trường đích với các dependency, phiên bản, quyền và hợp đồng runtime đã xác định. Để đạt điều đó, nhóm phát triển cần mô tả rõ yêu cầu của tập lệnh, thư viện hệ thống và dịch vụ runtime; kiểm tra chúng trước khi chạy; đồng thời có chiến lược nâng cấp khi môi trường thay đổi.

Bài học thuộc chương **Đóng gói và tương thích** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ bao gồm shell script, công cụ dòng lệnh, ứng dụng native, process được quản lý, daemon, container, database và message broker; trọng tâm là hợp đồng giữa artifact với môi trường thực thi.

## 1. Artifact cần một hợp đồng môi trường

Artifact là thứ được đưa tới môi trường triển khai: executable, thư viện, script, image, package, bundle hoặc tập file cấu hình. Artifact chỉ chạy được khi môi trường cung cấp đủ thành phần mà nó cần.

Một hợp đồng môi trường có thể mô tả:

- Kiến trúc CPU và hệ điều hành được hỗ trợ.
- Interpreter hoặc shell cần có để chạy script.
- Quyền thực thi, quyền đọc/ghi và thư mục làm việc.
- Environment variables và các tham số khởi động.
- Thư viện hệ thống và ABI tối thiểu.
- Runtime engine hoặc daemon cần cài đặt.
- Dịch vụ ngoài như database, broker, identity provider hoặc storage.
- Phiên bản API/protocol và khả năng mà dependency phải hỗ trợ.
- Giới hạn tài nguyên, quyền truy cập và chính sách bảo mật.

Không nên coi việc package manager cài đặt thành công là bằng chứng đủ về khả năng chạy. Package manager có thể kiểm tra một số dependency khai báo, nhưng không nhất thiết xác minh mọi script, symbol, quyền truy cập, endpoint hoặc protocol trong lúc vận hành.

### 1.1. Ba nhóm yêu cầu trong bài học

| Nhóm | Thành phần cần xác định | Câu hỏi cần trả lời |
| --- | --- | --- |
| Tập lệnh | Interpreter, shell, encoding, quyền, PATH, environment | Script được gọi bằng gì và trong điều kiện nào? |
| Thư viện hệ thống | Shared library, loader, ABI, symbol và kiến trúc | Binary cần thư viện nào và có tương thích không? |
| Dịch vụ runtime | Runtime engine, daemon, API, protocol và service version | Dependency nào phải hoạt động và phiên bản nào được hỗ trợ? |

Ba nhóm có thể phụ thuộc lẫn nhau. Script khởi động có thể gọi một công cụ hệ thống; công cụ đó cần shared library; ứng dụng sau đó kết nối tới một dịch vụ runtime ở phiên bản phù hợp.

## 2. Yêu cầu của tập lệnh khởi động

Tập lệnh thường thực hiện công việc chuẩn bị trước khi chạy chương trình chính:

- Thiết lập environment variables.
- Xác định thư mục làm việc.
- Kiểm tra file cấu hình và secret.
- Tạo thư mục hoặc quyền truy cập cần thiết.
- Chạy migration hoặc preflight check.
- Khởi động process chính và chuyển tiếp signal.
- Thu thập exit code và xử lý shutdown.

Script cũng là một phần của artifact và có dependency riêng. Một script viết cho shell cụ thể có thể không chạy trên shell khác; một script có interpreter đúng nhưng thiếu quyền execute vẫn có thể thất bại.

### 2.1. Shebang và interpreter

Trên các hệ thống hỗ trợ shebang, dòng đầu file có thể chỉ định interpreter dùng để thực thi script:

~~~
#!/bin/sh
~~~

hoặc:

~~~
#!/usr/bin/env bash
~~~

Hai cách có semantics khác nhau:

- Đường dẫn tuyệt đối như /bin/sh yêu cầu interpreter ở đúng vị trí đó.
- Dùng env tìm interpreter theo PATH của process.
- Interpreter có thể không được cài đặt hoặc nằm ở vị trí khác trên image tối giản.
- Script có thể dùng cú pháp chỉ được hỗ trợ bởi một phiên bản shell nhất định.

Shebang không tự cài interpreter. Package hoặc image phải khai báo và cung cấp dependency này.

### 2.2. Quyền thực thi và filesystem

Trên một số filesystem, script cần executable bit để được gọi trực tiếp. Ngay cả khi file có quyền execute, việc chạy vẫn có thể thất bại nếu:

- User không có quyền traverse thư mục cha.
- Filesystem được mount với tùy chọn cấm thực thi.
- Interpreter không tồn tại hoặc không thể đọc.
- File bị mã hóa hoặc có line ending không phù hợp.
- Chính sách bảo mật của host từ chối thực thi.

Quyền của file và quyền của thư mục là hai điều kiện khác nhau. Có quyền đọc file không đồng nghĩa có quyền đi qua mọi thư mục trong đường dẫn.

### 2.3. Encoding và line ending

Script nên dùng encoding được interpreter hỗ trợ và line ending phù hợp với nền tảng. File có CRLF có thể gây lỗi với một số interpreter hoặc công cụ Unix nếu không được xử lý đúng. Ngược lại, script được tạo trên Unix có thể cần chuyển đổi khi dùng công cụ chỉ chấp nhận định dạng dòng của nền tảng khác.

Nên chuẩn hóa encoding và line ending trong quá trình build/package, rồi kiểm tra artifact thực tế sau khi đóng gói.

## 3. Shell dialect và tính portable của script

Tên gọi shell không xác định một tập cú pháp duy nhất. POSIX shell, Bash, Zsh, PowerShell và các shell khác có khác biệt về:

- Cú pháp biến và expansion.
- Array và cấu trúc dữ liệu.
- Pipeline và xử lý exit status.
- Redirection và quoting.
- Signal handling.
- Process substitution và command substitution.
- Built-in command và option.

Nếu script khai báo /bin/sh, không nên vô tình dùng cú pháp chỉ có ở Bash. Nếu script yêu cầu PowerShell, package cần nêu phiên bản PowerShell tối thiểu và nền tảng hỗ trợ.

### 3.1. Khai báo shell một cách rõ ràng

Script nên:

- Chọn dialect phù hợp với tính năng đang sử dụng.
- Khai báo interpreter trong shebang hoặc tài liệu triển khai.
- Tránh phụ thuộc vào shell tương tác của người dùng.
- Không giả định mọi shell có cùng built-in hoặc option.
- Kiểm tra script bằng interpreter mục tiêu trong build/CI.

### 3.2. Tránh phụ thuộc vào trạng thái shell tương tác

Shell tương tác có thể nạp profile, alias, function, PATH tùy chỉnh hoặc biến môi trường riêng. Service manager, cron, container và orchestrator thường khởi chạy process với môi trường khác.

Script không nên dựa vào alias của người dùng, thư mục hiện tại tình cờ đúng hoặc một biến chỉ tồn tại trong terminal cá nhân.

### 3.3. Exit status và lỗi trong pipeline

Script cần định nghĩa cách xử lý khi một lệnh con thất bại. Exit status của pipeline có thể khác giữa shell. Một lệnh thất bại nhưng kết quả của lệnh cuối thành công có thể làm script báo thành công sai nếu không kiểm tra đúng.

Nên kiểm tra kết quả của những bước quan trọng, ghi thông báo đủ ngữ cảnh và trả exit code phù hợp cho supervisor hoặc hệ thống triển khai.

## 4. PATH, working directory và environment variables

Script thường gọi các executable khác theo tên. Việc tìm thấy executable phụ thuộc PATH, còn việc tìm file cấu hình hoặc dữ liệu có thể phụ thuộc current working directory.

### 4.1. PATH không phải một hợp đồng ổn định nếu không được khai báo

PATH của process service có thể ngắn hơn PATH trong terminal. Công cụ có trong máy phát triển có thể không có trong production image.

Các cách giảm phụ thuộc:

- Khai báo package cung cấp executable cần dùng.
- Dùng đường dẫn đã xác định khi tính portable cho phép.
- Kiểm tra command tồn tại trước khi sử dụng.
- Không thêm thư mục không tin cậy vào đầu PATH.
- Ghi nhận phiên bản công cụ trong preflight.

### 4.2. Working directory

Đường dẫn tương đối được diễn giải từ current working directory, không nhất thiết từ thư mục chứa script. Service manager hoặc container có thể chọn một working directory khác với lúc chạy thủ công.

Nếu file phải nằm cạnh script, hãy xác định vị trí script theo cơ chế phù hợp với nền tảng. Nếu file thuộc thư mục dữ liệu, nên dùng path cấu hình rõ ràng.

### 4.3. Environment variables

Environment variables thường được process kế thừa khi khởi chạy. Chúng có thể cung cấp:

- Mode hoặc profile.
- Đường dẫn config.
- Endpoint dependency.
- Locale và timezone.
- PATH và thư mục tạm.
- Tham số giới hạn tài nguyên.

Không nên giả định biến có trong shell của operator cũng có trong service. Cần khai báo biến ở service manager, container spec hoặc deployment manifest theo hợp đồng.

### 4.4. Environment có thể chứa secret

Environment variables có thể xuất hiện trong dump, log, crash report hoặc công cụ quản trị process tùy nền tảng. Với secret có yêu cầu bảo mật cao, cân nhắc secret manager hoặc file/descriptor được cấp quyền phù hợp. Dù dùng nguồn nào, không ghi giá trị bí mật vào log chẩn đoán.

## 5. Locale, timezone, umask và signal

Script và chương trình có thể phụ thuộc vào các thuộc tính môi trường ngoài PATH:

- Locale ảnh hưởng định dạng số, ngày tháng, sắp xếp và encoding.
- Timezone ảnh hưởng cách hiển thị hoặc diễn giải thời gian lịch.
- Umask ảnh hưởng quyền mặc định của file/thư mục được tạo.
- Signal policy ảnh hưởng cách process nhận yêu cầu dừng.
- Resource limits và process limits ảnh hưởng khả năng tạo tài nguyên.

Nếu script parse output của công cụ hệ thống, locale khác có thể làm output thay đổi. Nếu tạo file chứa secret, umask quá rộng có thể làm lộ dữ liệu.

### 5.1. Shutdown và signal forwarding

Script wrapper có thể trở thành process cha của ứng dụng. Khi supervisor gửi tín hiệu dừng, script cần chuyển tiếp tín hiệu hoặc dùng cơ chế thay thế process để ứng dụng nhận được yêu cầu shutdown đúng cách.

Nếu wrapper không chuyển tiếp signal, ứng dụng có thể không cleanup, không flush dữ liệu hoặc bị kết thúc cưỡng bức sau grace period.

### 5.2. Không dựa vào cleanup của shell khi bị kill cưỡng bức

Cleanup trong trap hoặc handler hữu ích với những tín hiệu có thể xử lý, nhưng không bảo đảm chạy khi process bị kill cưỡng bức, host mất điện hoặc kernel crash. Dữ liệu và tài nguyên quan trọng cần có cơ chế phục hồi độc lập.

## 6. Thư viện hệ thống là dependency của binary

Executable có thể phụ thuộc vào thư viện được chia sẻ thay vì chứa toàn bộ implementation bên trong. Khi chạy, loader tìm và nạp các shared library cần thiết.

Các thư viện hệ thống có thể cung cấp:

- Hàm hệ điều hành và C runtime.
- TLS/cryptography.
- DNS resolver và network support.
- Compression.
- Database client.
- Image/audio codec.
- GUI hoặc graphics.
- Device interface.

Thư viện có thể được cung cấp bởi OS package, application bundle, vendor package hoặc image. Cần xác định nguồn và phiên bản được hỗ trợ.

### 6.1. Static linking và dynamic linking

| Cách liên kết | Đặc điểm | Đánh đổi |
| --- | --- | --- |
| Static linking | Một phần implementation được đưa vào executable/artifact | Ít phụ thuộc shared library lúc chạy hơn, nhưng artifact lớn và cần rebuild để nhận bản sửa dependency |
| Dynamic linking | Binary tham chiếu shared library được nạp khi chạy | Có thể dùng thư viện chung và cập nhật độc lập, nhưng phụ thuộc loader, đường dẫn và ABI |

Một artifact có thể dùng cả hai cách cho các dependency khác nhau. Static linking không loại bỏ mọi dependency hệ thống: executable vẫn có thể cần kernel interface, device, data file hoặc dịch vụ ngoài.

## 7. Dynamic loader và cách tìm shared library

Khi khởi chạy executable, dynamic loader đọc metadata liên kết và tìm các thư viện cần thiết. Cơ chế tìm kiếm phụ thuộc hệ điều hành và định dạng binary.

Các nguồn tìm kiếm có thể gồm:

- Đường dẫn được ghi trong executable.
- Runtime search path như RPATH/RUNPATH trên một số nền tảng.
- Biến môi trường được loader hỗ trợ.
- Cache hoặc cấu hình hệ thống.
- Thư mục thư viện mặc định.
- Application bundle hoặc thư mục đi kèm.

Không nên giả định loader trên mọi OS có cùng thứ tự tìm kiếm hoặc cùng quy tắc ưu tiên.

### 7.1. Dependency bắc cầu

Ứng dụng có thể liên kết thư viện A; A lại phụ thuộc B và C. Việc tìm thấy A chưa bảo đảm B và C cũng có mặt hoặc tương thích.

Package metadata và kiểm tra triển khai cần xét cả dependency bắc cầu. Một thư viện phụ thuộc có thể được nâng cấp độc lập và làm ứng dụng không còn nạp được.

### 7.2. Search path và rủi ro bảo mật

Nếu loader tìm thư viện trong thư mục mà user không tin cậy có thể ghi, kẻ tấn công có thể đặt thư viện giả để được nạp vào process. Cần kiểm soát quyền thư mục, search path và biến môi trường ảnh hưởng loader.

Không nên dùng đường dẫn thư viện có thể bị thay đổi bởi user không tin cậy cho service có quyền cao.

## 8. ABI và tương thích nhị phân

Một thư viện tồn tại trên máy vẫn có thể không tương thích với binary. **ABI (Application Binary Interface)** quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân, bao gồm:

- Calling convention và cách truyền tham số.
- Kích thước, alignment và layout của kiểu dữ liệu.
- Cách biểu diễn symbol và linkage.
- Quy tắc exception hoặc error boundary.
- Version của symbol và binary interface.
- Quy tắc cấp phát/giải phóng tài nguyên ở ranh giới.

Nếu caller được build theo một ABI nhưng library cung cấp ABI khác, chương trình có thể không nạp được hoặc gặp lỗi runtime.

### 8.1. API compatibility không đồng nghĩa ABI compatibility

API là hợp đồng mà source code hoặc client nhìn thấy. ABI là hợp đồng ở mức binary. Một thay đổi có thể giữ tên hàm và ý nghĩa API nhưng thay layout struct hoặc calling convention khiến binary cũ không còn tương thích.

Ngược lại, implementation nội bộ có thể thay đổi mà vẫn giữ ABI nếu các quy tắc nhị phân công khai được bảo toàn.

### 8.2. SONAME, symbol version và cơ chế tương đương

Một số nền tảng dùng tên định danh shared library, SONAME hoặc symbol version để quản lý tương thích. Hệ điều hành khác có cơ chế tên DLL, install name hoặc framework version riêng.

Không nên chỉ kiểm tra tên file. Cần xác minh binary thực sự yêu cầu symbol/ABI nào và thư viện trên máy có cung cấp đúng hợp đồng đó không.

## 9. Kiến trúc CPU, word size và OS interface

Binary còn phụ thuộc môi trường phần cứng và hệ điều hành:

- Instruction set architecture (ISA).
- 32-bit hay 64-bit execution mode.
- Endianness nếu dữ liệu nhị phân phụ thuộc byte order.
- Calling convention của nền tảng.
- Kernel/system call interface.
- Phiên bản OS hoặc mức API tối thiểu.
- CPU feature như instruction extension tùy chọn.

Binary được build cho một kiến trúc có thể không chạy trên kiến trúc khác nếu không có translation/emulation phù hợp.

### 9.1. CPU feature và runtime detection

Nếu binary yêu cầu instruction extension không có trên CPU đích, process có thể lỗi ngay khi thực thi instruction đó. Có thể cung cấp nhiều code path và chọn theo feature detection, hoặc công bố CPU baseline tối thiểu.

Không nên chỉ dựa vào model CPU của máy build để suy ra mọi máy triển khai đều có cùng khả năng.

### 9.2. Kernel và system call

Một executable hoặc thư viện có thể cần system call hay OS API chỉ có từ một phiên bản kernel nhất định. Cần xác định minimum supported OS/kernel và hành vi fallback nếu tính năng không có.

## 10. Thư viện hệ thống và phiên bản tối thiểu

Một dependency declaration nên xác định ít nhất:

- Tên package hoặc library identity.
- Phiên bản tối thiểu và tối đa nếu có.
- ABI hoặc symbol version yêu cầu.
- Kiến trúc được hỗ trợ.
- Nguồn cung cấp và cách cập nhật.
- Dependency bắc cầu quan trọng.
- Cách kiểm tra khi khởi động.

Ví dụ khái niệm:

~~~
required_system_components:
  - library: tls-provider
    minimum_version: 3.x
    required_capabilities:
      - modern-protocol
      - certificate-validation
  - library: compression-provider
    minimum_version: 1.y
    required_capabilities:
      - streaming-decompression
~~~

Đây là schema minh họa, không phải định dạng package manager cụ thể. Trong thực tế cần dùng tên package, version syntax và capability thực tế của nền tảng.

### 10.1. Minimum version và tested version

Minimum version là mức thấp nhất mà nhà phát triển cam kết hỗ trợ. Tested version là phiên bản đã được kiểm thử trong CI hoặc staging. Hai giá trị có thể khác nhau.

Nếu chỉ ghi “latest”, deployment khó tái lập và có thể tự nhận một bản chưa được kiểm thử. Nếu chỉ ghi minimum mà không kiểm thử các bản mới, upgrade có thể làm lộ incompatibility.

### 10.2. Version range cần có semantics

Range như >=2 và <4 có thể bao gồm nhiều thay đổi API/ABI. Cần biết versioning policy của dependency, có breaking change giữa minor release hay không và range được package manager diễn giải thế nào.

## 11. Dịch vụ runtime và dependency ngoài process

Một chương trình có thể cần một dịch vụ đang chạy bên ngoài process:

- Database server.
- Message broker.
- Cache service.
- Identity/authentication provider.
- Service discovery.
- Storage service.
- Runtime daemon hoặc container engine.
- Agent quản lý thiết bị hoặc telemetry.

Các dịch vụ này có vòng đời và phiên bản độc lập với artifact. Cài đặt client library không có nghĩa server service đã được cài, đang chạy hoặc có thể truy cập.

### 11.1. Phân biệt client library với server service

Ví dụ một ứng dụng sử dụng database:

- Client library cung cấp API để tạo connection và gửi query.
- Database server thực thi query và lưu dữ liệu.
- Wire protocol quy định cách client và server trao đổi.
- Authentication và TLS xác định cách kết nối được bảo vệ.

Client library version và database server version là hai dependency khác nhau. Cả hai cần nằm trong compatibility range đã kiểm tra.

### 11.2. Dịch vụ runtime có thể có API/protocol riêng

Service có thể thay đổi:

- Endpoint và discovery mechanism.
- Wire protocol.
- Authentication method.
- Schema hoặc message format.
- API endpoint và semantics.
- TLS version/cipher policy.
- Feature/capability được hỗ trợ.

Chỉ kiểm tra process service đang chạy là chưa đủ; cần kiểm tra nó cung cấp đúng API/protocol mà client yêu cầu.

## 12. Phiên bản dịch vụ và capability negotiation

Version string là một cách mô tả khả năng, nhưng không phải lúc nào cũng đủ. Hai server cùng version có thể được cấu hình với feature khác nhau; một vendor có thể backport tính năng hoặc bản sửa mà không đổi version theo cách dự đoán.

Nếu protocol hỗ trợ, client có thể kiểm tra hoặc thương lượng capability:

- Protocol version.
- Feature flags.
- Authentication mechanism.
- Compression algorithm.
- Maximum message/frame size.
- Transaction hoặc consistency feature.
- Extension được hỗ trợ.

### 12.1. Version negotiation

Một giao thức có thể cho client và server trao đổi version range rồi chọn phiên bản chung. Nếu không có giao thức negotiation, client cần kiểm tra server version/capability bằng endpoint hoặc lệnh quản trị được công bố.

Không nên đoán capability chỉ từ tên sản phẩm hoặc từ một version string không có semantics rõ ràng.

### 12.2. Backward và forward compatibility

- **Backward compatibility:** phiên bản mới vẫn hỗ trợ client hoặc dữ liệu từ phiên bản cũ theo hợp đồng.
- **Forward compatibility:** thành phần cũ có thể xử lý một phần dữ liệu hoặc hành vi từ thành phần mới theo quy tắc đã định.

Forward compatibility thường cần thiết kế schema có field mở rộng, unknown-field policy hoặc capability negotiation. Nó không tự động xuất hiện chỉ vì protocol dùng JSON hay message format có tag.

## 13. Dependency manifest và package metadata

Artifact nên khai báo dependency trong manifest hoặc metadata của package:

- Runtime/interpreter cần thiết.
- Package hệ thống hoặc shared library.
- Phiên bản dịch vụ ngoài được hỗ trợ.
- Kiến trúc và OS target.
- Executable và script entry point.
- File cấu hình mặc định.
- Quyền hoặc capability cần thiết.
- Hook cài đặt, nâng cấp và gỡ bỏ.

Manifest giúp package manager, deployment system và operator hiểu yêu cầu trước khi chạy.

### 13.1. Dependency khai báo và dependency thực tế

Một package có thể khai báo trực tiếp dependency A nhưng không khai báo B dù A cần B. Nếu metadata thiếu, môi trường sạch có thể cài A nhưng ứng dụng vẫn không chạy.

CI nên kiểm tra artifact trong image/máy tối thiểu gần với production để phát hiện dependency bị thiếu do máy build đã có sẵn.

### 13.2. Optional dependency

Một dependency chỉ cần cho một tính năng có thể được khai báo là optional nếu ứng dụng có hành vi fallback rõ ràng. Nếu tính năng đó là bắt buộc trong production, preflight phải xác minh nó hiện diện.

Không nên đánh dấu optional chỉ để package cài được rồi để runtime lỗi muộn khi người dùng bật tính năng.

## 14. Version pinning, lockfile và reproducibility

Để tái lập môi trường, cần kiểm soát phiên bản dependency:

- Pin version chính xác khi cần kết quả tái lập.
- Dùng lockfile hoặc dependency snapshot.
- Ghi nhận checksum/digest của artifact.
- Lưu metadata build và runtime version.
- Xác định nguồn package và repository.
- Kiểm tra dependency bắc cầu.

### 14.1. Pinning và update policy

Pinning giảm nguy cơ dependency tự thay đổi giữa hai lần deploy, nhưng có thể giữ lại bản vá bảo mật cũ. Cần kết hợp pinning với quy trình cập nhật định kỳ, kiểm tra CVE, compatibility test và rollout có kiểm soát.

### 14.2. Reproducible build và reproducible deployment

Reproducible build cố gắng tạo artifact giống nhau từ cùng source và build inputs. Reproducible deployment cố gắng tái tạo môi trường runtime với dependency, config và service version đã xác định.

Hai việc liên quan nhưng không giống nhau. Artifact giống nhau vẫn có thể chạy khác nếu system library, kernel, environment hoặc service ngoài khác.

## 15. Container và cách đóng gói dependency

Container image có thể đóng gói executable, script và một phần system library để giảm phụ thuộc vào host. Tuy nhiên container vẫn dùng kernel của host và có thể phụ thuộc CPU feature, device, mounted secret, filesystem và service ngoài.

### 15.1. Base image là một phần compatibility contract

Base image quyết định:

- Userland và package manager.
- System library version.
- Dynamic loader.
- CA certificate và timezone data.
- Shell/interpreter có sẵn.
- User mặc định và filesystem layout.

Thay base image có thể làm thay đổi ABI, library search path, certificate trust hoặc shell behavior. Cần kiểm thử lại artifact trên image mới.

### 15.2. Image tối giản

Image tối giản giảm bề mặt tấn công và kích thước, nhưng có thể không có shell, package manager, diagnostic tool hoặc library mà script kỳ vọng.

Nếu startup script cần shell, image phải cung cấp shell tương ứng hoặc đổi entry point sang executable phù hợp. Không nên dựa vào tiện ích chỉ có trong image phát triển.

### 15.3. Container không đóng gói kernel

Container image thường không mang theo kernel riêng. System call và một số hành vi phụ thuộc kernel host. Vì vậy cần xác định minimum kernel/OS capability, đặc biệt khi dùng syscall mới, device hoặc filesystem feature.

## 16. Kiểm tra dependency trước khi khởi chạy

Một preflight check tốt kiểm tra các yêu cầu có thể xác minh trước khi process nhận traffic:

1. Kiến trúc và OS phù hợp.
2. Interpreter và shell đúng phiên bản.
3. Script có encoding, line ending và quyền phù hợp.
4. Executable và command cần thiết có mặt.
5. Shared library và symbol cần thiết có thể được nạp.
6. ABI và runtime engine nằm trong range hỗ trợ.
7. Config và secret reference có thể truy cập.
8. Dịch vụ ngoài reachable và protocol/capability tương thích.
9. Quyền, resource limit và thư mục cần thiết hợp lệ.
10. Các dependency bắt buộc đã sẵn sàng.

### 16.1. Phân biệt installed, loadable và usable

Một thư viện có thể:

- Đã được cài trên disk.
- Được loader tìm thấy.
- Nạp được vì ABI/symbol tương thích.
- Nhưng vẫn không hoạt động do thiếu capability hoặc cấu hình.

Tương tự, service có thể có process đang chạy nhưng chưa ready, chưa nhận connection hoặc chưa phục vụ protocol version cần thiết.

### 16.2. Không kiểm tra dependency bằng tên file đơn thuần

Tên file không chứng minh ABI, symbol hoặc capability. Nên dùng metadata, loader diagnostics, package query hoặc API kiểm tra chính thức của thành phần.

## 17. Startup failure và thông báo lỗi hữu ích

Khi dependency không tương thích, thông báo nên chỉ rõ:

- Thành phần nào không đáp ứng.
- Phiên bản hoặc capability yêu cầu.
- Phiên bản/capability phát hiện được.
- Nguồn kiểm tra.
- Bước khắc phục phù hợp.

Ví dụ thông báo:

~~~
Startup check failed:
  component: system TLS library
  required capability: certificate verification API
  detected capability: unavailable
  action: install a supported system package or use a compatible application image
~~~

Không nên ghi secret, token, private key hoặc connection string đầy đủ trong log lỗi.

### 17.1. Fail fast với dependency bắt buộc

Nếu database là dependency bắt buộc để phục vụ request, service cần có readiness check và chính sách startup phù hợp. Có thể process khởi động nhưng chưa ready; không nên nhận traffic rồi trả lỗi hàng loạt vì dependency chưa sẵn sàng.

### 17.2. Optional dependency và degraded mode

Nếu dependency chỉ phục vụ chức năng phụ, service có thể chạy ở degraded mode khi nó thiếu, miễn là hành vi fallback được thiết kế và công bố rõ. Không nên biến dependency bắt buộc thành optional chỉ để startup không thất bại.

## 18. Nâng cấp thư viện và dịch vụ runtime

Nâng cấp dependency có thể thay đổi API, ABI, protocol, performance, default configuration hoặc security policy.

Một quy trình an toàn:

1. Xác định dependency và version hiện tại.
2. Đọc compatibility/deprecation notes.
3. Kiểm tra range tương thích của caller và service.
4. Chạy integration test trên phiên bản mục tiêu.
5. Kiểm tra system library/ABI trên base image.
6. Thử canary hoặc staging.
7. Theo dõi error rate, latency và resource usage.
8. Rollout theo giai đoạn.
9. Giữ đường rollback tương thích với dữ liệu và protocol hiện tại.

### 18.1. Expand-and-contract cho protocol/schema

Khi nâng cấp service hoặc schema dùng chung, một cách giảm downtime là:

1. Mở rộng server để hỗ trợ cả format cũ và mới.
2. Nâng cấp client để dùng format mới.
3. Xác nhận không còn client cũ.
4. Sau đó mới loại bỏ format cũ.

Không nên deploy client mới yêu cầu field hoặc protocol mà server cũ chưa hỗ trợ nếu rollout không bảo đảm thứ tự.

### 18.2. Client/server version matrix

Nên duy trì ma trận phiên bản:

| Client | Server cũ | Server hiện tại | Server kế tiếp |
| --- | --- | --- | --- |
| Client cũ | Đã kiểm thử | Đã kiểm thử | Cần xác minh |
| Client hiện tại | Đã kiểm thử nếu hỗ trợ | Đã kiểm thử | Đang kiểm thử |
| Client kế tiếp | Không hỗ trợ hoặc chưa xác minh | Cần xác minh | Mục tiêu kiểm thử |

Các trạng thái trong bảng cần dựa trên test thực tế hoặc cam kết tương thích của nhà cung cấp, không tự suy ra chỉ từ số version.

## 19. Supply chain và tính toàn vẹn của dependency

Dependency không chỉ cần tương thích mà còn cần đáng tin cậy:

- Lấy package từ nguồn được phê duyệt.
- Xác minh checksum hoặc chữ ký khi có.
- Pin digest của container image.
- Kiểm kê dependency bắc cầu.
- Quét lỗ hổng và license theo policy.
- Hạn chế script cài đặt chạy với quyền cao.
- Tách quyền build, publish và deploy.
- Lưu SBOM hoặc inventory tương đương nếu quy trình yêu cầu.

Một dependency đúng version nhưng lấy từ nguồn bị thay thế vẫn có thể đưa mã độc vào runtime.

### 19.1. Script cài đặt có quyền cao

Install script có thể chạy với quyền administrator/root và thay đổi system library, user, permission hoặc service. Chỉ chạy script từ nguồn tin cậy, xem xét quyền cần thiết và ghi nhận thay đổi.

### 19.2. Dependency confusion và search path

Nếu hệ thống tìm package hoặc library từ nhiều nguồn mà không khóa namespace/source, một package cùng tên từ nguồn không tin cậy có thể được chọn. Cần pin source, package identity và search path.

## 20. Ví dụ: triển khai service có script, thư viện TLS và database

Một service được đóng gói thành image, có startup script, executable native, thư viện TLS hệ thống và kết nối tới database service.

Hợp đồng triển khai cần xác định:

- Shell/interpreter của startup script.
- Quyền execute và user chạy service.
- Working directory và PATH.
- Kiến trúc CPU và minimum OS/kernel.
- Dynamic loader và system TLS library ABI/capability.
- Runtime config và secret reference.
- Database server version/protocol range.
- TLS policy và authentication method.
- Readiness behavior khi database chưa sẵn sàng.

Luồng preflight:

```mermaid
flowchart TD
    A["Container starts"] --> B["verify interpreter and script permissions"]
    B --> C["verify executable architecture and OS requirements"]
    C --> D["load required system libraries"]
    D --> E["validate config and secret access"]
    E --> F["connect to database"]
    F --> G["negotiate/check protocol capabilities"]
    G --> H["run readiness checks"]
    H --> I["accept traffic"]
```

Luồng này thể hiện các bước kiểm tra theo thứ tự; implementation có thể thực hiện một số bước song song nếu dependency graph cho phép.

Nếu TLS library thiếu capability bắt buộc, process nên báo rõ dependency không tương thích. Nếu database chưa ready, service có thể chờ theo deadline hoặc giữ readiness false theo policy. Nếu database server có protocol quá cũ, không nên tiếp tục phục vụ với hành vi không được hỗ trợ.

## 21. Đo lường và chẩn đoán

Các thông tin hữu ích:

| Nhóm | Thông tin nên ghi nhận |
| --- | --- |
| Artifact | Build ID, package version, image digest |
| Platform | OS, kernel, CPU architecture và feature |
| Script | Interpreter path/version, shell dialect, exit status |
| Environment | Working directory, config revision và các biến không nhạy cảm |
| System libraries | Library identity, loaded path, version và ABI/symbol requirement |
| Runtime engine | Engine/daemon version và capability |
| External services | Endpoint identity, server version, protocol và readiness |
| Dependency graph | Direct/transitive dependency và source |
| Startup | Preflight duration, failure stage và error category |
| Compatibility | Client/server matrix và kết quả integration test |

### 21.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Script chạy trong terminal nhưng service start fail | PATH, working directory hoặc environment khác | So sánh process environment và service definition |
| Permission denied khi chạy script | Thiếu executable bit, quyền thư mục hoặc mount policy | Kiểm tra file mode, parent directory và mount |
| Interpreter không tìm thấy | Shebang path sai hoặc image thiếu shell | Kiểm tra interpreter path/version |
| Binary báo thiếu shared library | Loader không tìm được dependency | Kiểm tra dependency graph và search path |
| Library được tìm thấy nhưng symbol thiếu | ABI hoặc symbol version không tương thích | Kiểm tra binary requirement và library version |
| Chỉ lỗi trên một kiến trúc | Binary/CPU feature không được hỗ trợ | Kiểm tra ISA, word size và build target |
| Service đang chạy nhưng client không kết nối được | Chưa ready, sai endpoint hoặc protocol mismatch | Kiểm tra health, discovery và negotiation |
| Upgrade làm client cũ lỗi | Breaking API/protocol change | Kiểm tra version matrix và deprecation |
| Image mới chạy khác image cũ | Base image/system library thay đổi | So sánh digest, package inventory và ABI |
| Startup log làm lộ credential | Dump toàn bộ environment/config | Redact secret và dùng allowlist |

### 21.2. Quy trình điều tra

1. Xác định artifact/build ID và môi trường triển khai thực tế.
2. Kiểm tra interpreter, shell, quyền, PATH và working directory.
3. Kiểm tra OS, kernel, CPU architecture và feature baseline.
4. Kiểm tra loader, shared library, symbol và ABI.
5. Kiểm tra runtime engine/daemon version.
6. Xác minh service ngoài reachable, ready và hỗ trợ protocol/capability yêu cầu.
7. So sánh effective config và dependency inventory giữa môi trường tốt/xấu.
8. Kiểm tra direct và transitive dependency, nguồn package và digest.
9. Chạy preflight/integration test trong image sạch tương đương production.
10. Thử rollback hoặc compatibility path đã được xác minh nếu cần.

## 22. Các nguyên tắc thiết kế an toàn

- **Khai báo dependency đầy đủ:** gồm interpreter, shell, system library, runtime engine và service ngoài.
- **Nêu rõ platform baseline:** OS, kernel, CPU architecture và feature tối thiểu.
- **Định nghĩa script contract:** shebang, dialect, quyền, PATH, working directory và environment.
- **Kiểm tra binary dependency:** loader, shared library, ABI và symbol version.
- **Phân biệt client với server:** library version không thay thế service version.
- **Dùng compatibility range có ý nghĩa:** xác định minimum, tested và unsupported version.
- **Kiểm tra capability:** không suy ra mọi feature chỉ từ version string.
- **Khóa dependency có kiểm soát:** pin version/digest và vẫn có lịch cập nhật bảo mật.
- **Kiểm thử image sạch:** không dựa vào thư viện hoặc tool tình cờ có trên máy build.
- **Preflight trước khi nhận traffic:** xác minh dependency bắt buộc và readiness.
- **Rollout có thứ tự:** giữ tương thích client/server trong giai đoạn nâng cấp.
- **Bảo vệ supply chain:** xác minh nguồn, chữ ký/digest và quyền install script.
- **Ghi log an toàn:** lưu version và lỗi cần thiết nhưng không lộ secret.

## 23. Những nhầm lẫn thường gặp

**“Package cài được thì chắc chắn chạy được.”** Không đúng. Interpreter, ABI, quyền, service readiness hoặc protocol vẫn có thể không đáp ứng.

**“Shebang tự cài shell cần thiết.”** Không đúng. Shebang chỉ chỉ định interpreter; môi trường phải cung cấp interpreter đó.

**“Có file thư viện đúng tên là binary sẽ nạp được.”** Không đúng. Loader còn cần đúng kiến trúc, ABI, symbol và dependency bắc cầu.

**“API compatibility đồng nghĩa ABI compatibility.”** Không đúng. Source/API có thể tương thích nhưng binary layout hoặc calling convention đã thay đổi.

**“Static linking loại bỏ mọi dependency hệ thống.”** Không đúng. Kernel, CPU, device, config và service ngoài vẫn có thể là dependency.

**“Container chứa mọi thứ ứng dụng cần.”** Không nhất thiết. Container vẫn phụ thuộc kernel host, CPU feature, mount, secret và dịch vụ ngoài.

**“Client library mới luôn tương thích với server cũ.”** Không đúng nếu protocol hoặc capability không hỗ trợ.

**“Version mới hơn luôn tốt hơn.”** Không đúng. Nó có thể bỏ API, đổi default hoặc tăng minimum platform.

**“Pin version là đủ để an toàn.”** Không đúng. Dependency đã pin vẫn cần cập nhật bản vá và kiểm tra nguồn cung cấp.

**“Service process đang chạy nghĩa là dependency đã sẵn sàng.”** Không đúng. Cần kiểm tra readiness, authentication và protocol/capability.

## 24. Tự kiểm tra

**Câu 1.** Vì sao một package cài thành công vẫn có thể không khởi động được?

**Trả lời:** Package có thể thiếu interpreter, shared library, ABI/symbol phù hợp, quyền, config hoặc dịch vụ ngoài đang sẵn sàng.

**Câu 2.** Shebang có vai trò gì?

**Trả lời:** Nó chỉ định interpreter dùng để thực thi script trên nền tảng hỗ trợ shebang; nó không cài hoặc bảo đảm interpreter tồn tại.

**Câu 3.** Vì sao PATH và working directory cần được mô tả?

**Trả lời:** Service thường chạy với environment và thư mục hiện tại khác terminal của operator; script có thể không tìm thấy executable hoặc file tương đối.

**Câu 4.** Dynamic library được tìm thấy có bảo đảm tương thích không?

**Trả lời:** Không. Cần kiểm tra kiến trúc, ABI, symbol version và dependency bắc cầu.

**Câu 5.** API compatibility khác ABI compatibility thế nào?

**Trả lời:** API mô tả hợp đồng sử dụng ở mức giao diện; ABI mô tả cách các thành phần binary tương tác như calling convention, layout và symbol.

**Câu 6.** Vì sao cần kiểm tra server version dù client library đã được cài?

**Trả lời:** Client library và server là hai dependency riêng. Server cần hỗ trợ protocol, authentication và capability mà client yêu cầu.

**Câu 7.** Container có loại bỏ phụ thuộc kernel host không?

**Trả lời:** Không. Container thường dùng kernel của host nên syscall, device và một số tính năng OS vẫn phụ thuộc host.

**Câu 8.** Version pinning có nhược điểm gì?

**Trả lời:** Nó giúp tái lập môi trường nhưng có thể giữ dependency ở bản cũ có lỗ hổng; cần quy trình cập nhật và compatibility test.

**Câu 9.** Preflight nên phân biệt những trạng thái nào của dependency?

**Trả lời:** Đã cài đặt, loader tìm thấy, binary nạp được và dependency thực sự usable/ready với capability cần thiết.

**Ghi nhớ:** Khả năng chạy của artifact phụ thuộc vào hợp đồng giữa tập lệnh, thư viện hệ thống và dịch vụ runtime. Script cần đúng interpreter, shell dialect, quyền, PATH, working directory và environment. Binary cần đúng kiến trúc, loader, shared library, ABI và symbol. Dịch vụ ngoài cần reachable, ready và hỗ trợ API/protocol/capability tương thích. Hãy khai báo dependency, pin version có kiểm soát, kiểm tra trong image sạch, preflight trước khi nhận traffic và rollout theo compatibility matrix. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
