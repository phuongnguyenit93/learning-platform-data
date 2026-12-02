# Gói triển khai

## Đóng gói phụ thuộc và kiểm tra tương thích môi trường chạy

Một gói triển khai đáng tin cậy phải mang theo đủ thành phần mà ứng dụng cần để khởi động và hoạt động trong môi trường đích, đồng thời phải tương thích với hệ điều hành, kiến trúc CPU và runtime tại đó. Nếu thiếu một thư viện, dùng sai phiên bản runtime hoặc phụ thuộc vào một thành phần chỉ có trên máy build, ứng dụng có thể build thành công nhưng thất bại khi triển khai.

Đóng gói phụ thuộc là quá trình xác định, quản lý và đưa các thư viện cần thiết vào artifact theo một cách có thể tái lập. Kiểm tra tương thích môi trường chạy là quá trình xác minh artifact có thể được cài đặt, khởi động và thực thi trên môi trường đích với các phiên bản và giới hạn đã khai báo. Hai hoạt động này liên kết trực tiếp: nội dung gói quyết định những gì môi trường phải cung cấp, còn môi trường quyết định gói có thể chạy được hay không.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, artifact được xem là đầu vào xác định của hoạt động triển khai. Vì vậy, nhóm cần biết artifact chứa những gì, được tạo ra bằng công cụ và phiên bản nào, yêu cầu runtime ra sao, và đã được kiểm tra trên môi trường tương thích hay chưa.

### 1. Phân biệt ứng dụng, phụ thuộc và môi trường chạy

Một ứng dụng thường gồm mã do nhóm phát triển sở hữu và nhiều thành phần được cung cấp từ bên ngoài. Các thành phần này có thể được chia thành những nhóm sau:

- **Mã ứng dụng:** mã nguồn, tài nguyên tĩnh, template, file cấu hình mặc định và các thành phần do dự án trực tiếp phát triển.
- **Phụ thuộc trực tiếp:** thư viện hoặc package mà mã ứng dụng gọi trực tiếp, chẳng hạn thư viện HTTP, bộ phân tích JSON hoặc driver database.
- **Phụ thuộc bắc cầu:** package được một phụ thuộc khác yêu cầu. Ứng dụng có thể không gọi trực tiếp package này nhưng vẫn cần nó để hoạt động.
- **Phụ thuộc lúc chạy:** thành phần cần có khi ứng dụng khởi động hoặc xử lý request, ví dụ thư viện runtime, driver, framework hoặc native library.
- **Phụ thuộc lúc build và kiểm thử:** compiler, build tool, test framework, linter, code generator và các công cụ chỉ cần trong pipeline.
- **Nền tảng thực thi:** hệ điều hành, kiến trúc CPU, runtime ngôn ngữ, ABI, thư viện hệ thống, biến môi trường và dịch vụ mà ứng dụng cần truy cập.

Không phải mọi dependency đều phải được đóng gói vào artifact. Một thư viện có thể được đóng cùng ứng dụng, được cài vào image nền hoặc được cung cấp sẵn bởi nền tảng. Điều quan trọng là xác định rõ thành phần nào nằm trong artifact và thành phần nào là yêu cầu của môi trường. Nếu ranh giới này không rõ, ứng dụng có thể vô tình dựa vào package đã cài sẵn trên máy phát triển.

Ví dụ, một ứng dụng Java có thể đóng gói các thư viện Java vào một JAR độc lập nhưng vẫn cần JVM tương thích. Một ứng dụng Node.js có thể đóng gói mã và package trong thư mục triển khai nhưng vẫn cần phiên bản Node.js phù hợp. Một ứng dụng Python có thể được đóng thành wheel hoặc chạy trong container, nhưng các extension đã biên dịch còn phụ thuộc vào ABI Python, kiến trúc và thư viện hệ thống tương ứng.

### 2. Xác định đúng tập phụ thuộc cần thiết

Danh sách dependency ban đầu thường chỉ thể hiện các package trực tiếp. Công cụ quản lý package sẽ giải quyết thêm dependency bắc cầu dựa trên metadata và quy tắc phiên bản. Tập hợp đầy đủ này được gọi là dependency closure: toàn bộ package cần thiết để cài đặt hoặc chạy ứng dụng theo một cấu hình cụ thể.

Một cây phụ thuộc minh họa:

~~~text
orders-api
├── web-framework
│   ├── http-core
│   └── json-parser
├── database-client
│   └── connection-pool
└── telemetry-sdk
    ├── metrics-api
    └── tracing-api
~~~

Khi package `web-framework` thay đổi phiên bản, các dependency bắc cầu của nó cũng có thể thay đổi. Nếu chỉ kiểm tra danh sách dependency trực tiếp, nhóm có thể bỏ sót thư viện mới được thêm, package bị gỡ hoặc một phiên bản bắc cầu có lỗi bảo mật.

Nên phân loại dependency theo mục đích:

| Loại dependency | Ví dụ | Có cần trong môi trường production? |
|---|---|---|
| Runtime | Framework, thư viện xử lý request, driver database | Có, nếu ứng dụng cần khi chạy |
| Build | Compiler, bundler, code generator | Thường không cần sau khi artifact đã được tạo |
| Test | Unit test framework, mock server, test fixture | Không nên đưa vào gói runtime trừ khi có lý do rõ ràng |
| Development | Linter, formatter, công cụ phát triển cục bộ | Không |
| Optional/feature-specific | SDK chỉ dùng khi bật một tính năng | Chỉ khi tính năng đó được triển khai |
| Platform-specific | Extension native cho Linux x86-64 hoặc thư viện theo hệ điều hành | Phụ thuộc nền tảng đích |

Việc phân loại giúp giảm kích thước artifact, hạn chế bề mặt tấn công và tránh cài công cụ không cần thiết trong production. Tuy nhiên, không được loại bỏ một package chỉ vì nó không được import trực tiếp: dependency bắc cầu hoặc thành phần được nạp động vẫn có thể cần thiết lúc chạy.

Với dependency tùy chọn, cần kiểm tra cấu hình tính năng thực tế. Nếu production bật một tính năng sử dụng SDK riêng, SDK đó phải được cài và kiểm thử. Một lần chạy test chỉ bao phủ tính năng mặc định có thể không phát hiện package tùy chọn bị thiếu.

### 3. Quản lý phiên bản và khóa dependency

Khai báo phiên bản dependency thường có hai mục đích khác nhau:

- **Version constraint** xác định những phiên bản được phép sử dụng, ví dụ một khoảng phiên bản tương thích.
- **Lockfile** ghi lại tập phiên bản cụ thể đã được giải quyết, bao gồm cả dependency bắc cầu và thông tin cần thiết để tái tạo việc cài đặt.

Constraint quá rộng có thể khiến hai lần build ở hai thời điểm khác nhau nhận những dependency khác nhau. Constraint quá chặt có thể làm việc cập nhật bản vá trở nên khó khăn. Lockfile giúp kiểm soát kết quả giải quyết dependency và cần được quản lý cùng mã nguồn đối với hệ sinh thái có hỗ trợ.

Ví dụ các file quản lý dependency phổ biến:

| Hệ sinh thái | Khai báo dependency | File khóa hoặc cơ chế khóa thường gặp |
|---|---|---|
| Node.js | `package.json` | `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml` |
| Python | `pyproject.toml`, file requirements | Lockfile do công cụ quản lý môi trường tạo ra; có thể dùng hash để khóa artifact |
| Java | `pom.xml`, `build.gradle` hoặc `build.gradle.kts` | Dependency locking hoặc version catalog theo build tool |
| .NET | File project `.csproj` | `packages.lock.json` khi bật package lock |

Tên file và khả năng khóa phụ thuộc vào công cụ, phiên bản và cấu hình dự án. Không nên giả định chỉ cần có file khai báo dependency là kết quả cài đặt đã bất biến.

Một quy trình build có kiểm soát nên:

1. Khai báo constraint có chủ đích và cập nhật dependency qua thay đổi được review.
2. Tạo hoặc cập nhật lockfile bằng công cụ chính thức của hệ sinh thái.
3. Dùng chế độ cài đặt tuân thủ lockfile trong CI, chẳng hạn chế độ frozen hoặc locked tương ứng.
4. Xác minh hash hoặc checksum của package khi hệ sinh thái hỗ trợ.
5. Kiểm tra thay đổi trong cây dependency, license và cảnh báo bảo mật trước khi chấp nhận cập nhật.

Lockfile giúp tái lập tập dependency, nhưng không tự bảo đảm toàn bộ build có thể tái lập. Compiler, build image, biến môi trường, package registry và các file được tải từ bên ngoài cũng cần được kiểm soát.

### 4. Đóng gói dependency vào artifact

Có nhiều cách để đưa dependency đến môi trường chạy. Lựa chọn phụ thuộc vào ngôn ngữ, nền tảng và cách đội ngũ vận hành ứng dụng.

| Cách đóng gói | Cơ chế | Ưu điểm | Điểm cần chú ý |
|---|---|---|---|
| Bundle hoặc archive độc lập | Gộp mã ứng dụng và một phần hoặc toàn bộ thư viện vào một gói | Dễ chuyển giao, giảm thao tác cài package ở môi trường đích | Runtime hệ thống và thư viện native vẫn có thể là yêu cầu bên ngoài |
| Package kèm dependency | Phân phối ứng dụng cùng metadata và danh sách package cần cài | Tận dụng package manager, hỗ trợ cập nhật thành phần riêng | Cần registry, quyền truy cập và quy trình cài đặt nhất quán |
| Container image | Gộp ứng dụng, thư viện user-space và runtime cần thiết vào image | Môi trường user-space nhất quán giữa các nơi chạy | Vẫn phụ thuộc kernel, kiến trúc và runtime container của host |
| Artifact mỏng (thin package) | Chỉ đóng gói ứng dụng, lấy dependency từ runtime hoặc nền tảng | Gói nhỏ và tận dụng thành phần được quản lý | Phải khai báo rõ runtime, phiên bản và dependency bên ngoài |

**Bundle độc lập** có thể là JAR chứa dependency, ứng dụng JavaScript đã bundle hoặc package Python đã cài vào một thư mục triển khai. Cách này giảm phụ thuộc vào trạng thái package manager trên máy đích. Tuy nhiên, một JAR độc lập vẫn cần JVM; bundle JavaScript vẫn cần runtime nếu không được biên dịch thành dạng thực thi khác.

**Package kèm dependency** phù hợp khi môi trường cài đặt có quyền truy cập registry và dùng cùng công cụ quản lý package. Nên sử dụng repository đáng tin cậy, giới hạn nguồn package và lưu phiên bản chính xác. Nếu cài dependency trong lúc khởi động production, ứng dụng có thể không khởi động khi registry tạm thời không truy cập được; nên hoàn tất cài đặt trong giai đoạn build hoặc tạo image.

**Container image** đóng gói phần lớn dependency user-space vào image. Nó không mang theo kernel riêng, vì container dùng kernel của host. Do đó, image Linux vẫn cần host có khả năng chạy container Linux tương thích, và binary native vẫn phải phù hợp với kiến trúc cùng ABI của môi trường.

**Artifact mỏng** dựa vào thành phần do môi trường cung cấp. Cách này hợp lý khi nền tảng bảo đảm runtime và dependency theo hợp đồng rõ ràng. Nếu phiên bản runtime thay đổi ngoài dự kiến, artifact mỏng có thể hoạt động khác hoặc không khởi động.

Dù chọn phương pháp nào, artifact cần có định danh rõ ràng, nội dung được kiểm soát và quy trình triển khai không âm thầm tải thêm dependency không được ghi nhận.

### 5. Tương thích runtime và hệ điều hành

Một artifact chỉ chạy được khi các thành phần bên ngoài mà nó cần tương thích. Kiểm tra tương thích phải xét nhiều lớp, không chỉ phiên bản ngôn ngữ.

**Phiên bản runtime và ngôn ngữ.** Ứng dụng có thể yêu cầu một phiên bản tối thiểu hoặc một dải phiên bản cụ thể của Node.js, Python, Java, .NET hoặc runtime khác. Một thay đổi phiên bản có thể loại bỏ API cũ, thay đổi hành vi mặc định hoặc thay đổi cách quản lý bộ nhớ.

**Hệ điều hành và thư viện hệ thống.** Binary có thể cần thư viện như OpenSSL, ICU, libstdc++ hoặc một phiên bản libc nhất định. Build trên một bản phân phối Linux mới rồi chạy trên bản cũ có thể thất bại do symbol hoặc ABI không tồn tại. Tương tự, package dành cho Windows không thể mặc định chạy trên Linux.

**Kiến trúc CPU.** Artifact native thường được build riêng cho `x86_64`, `aarch64` hoặc kiến trúc khác. Một image đa kiến trúc cần chứa manifest và image tương ứng cho từng nền tảng. Không nên suy luận rằng image chạy được trên mọi máy chỉ vì image được lưu trong registry.

**ABI và binary interface.** ABI quy định cách binary tương tác với runtime và thư viện ở mức thấp, bao gồm calling convention, symbol và cách biểu diễn dữ liệu. Extension native có thể build thành công nhưng không nạp được nếu ABI của runtime hoặc thư viện hệ thống trên môi trường đích khác với môi trường build.

**Tài nguyên và giới hạn thực thi.** Một ứng dụng có thể tương thích về mặt binary nhưng vẫn không chạy ổn định nếu cần nhiều bộ nhớ, CPU, file descriptor hoặc thời gian khởi động hơn giới hạn nền tảng cung cấp.

Ma trận tương thích nên ghi ít nhất:

| Thành phần | Cần ghi nhận | Ví dụ |
|---|---|---|
| Hệ điều hành | Họ hệ điều hành và phiên bản nền | Linux distribution và phiên bản đã kiểm thử |
| Kiến trúc | Kiến trúc CPU của artifact | `x86_64`, `arm64` |
| Runtime | Tên, phiên bản và phạm vi hỗ trợ | Node.js 22.x hoặc Java 21 |
| ABI/native library | Phiên bản ABI và thư viện hệ thống cần có | glibc tối thiểu, OpenSSL ABI |
| Package manager | Công cụ và phiên bản dùng để cài dependency | npm, pip, Maven, NuGet |
| Nền tảng triển khai | Loại môi trường và giới hạn dịch vụ | Linux container, managed app runtime |

### 6. Những trường hợp tương thích đặc thù theo hệ sinh thái

Các hệ sinh thái có quy tắc tương thích riêng. Nhóm triển khai nên hiểu những khác biệt này khi tạo artifact.

**Java và JVM.** JAR có thể chứa bytecode và thư viện Java, nhưng cần JVM tương thích. Phiên bản JDK dùng để biên dịch có thể khác phiên bản JRE/JVM chạy production; cần đặt target bytecode phù hợp với runtime đích và kiểm tra API mà ứng dụng sử dụng. Nếu dùng JNI hoặc thư viện native, cần kiểm tra thêm hệ điều hành, kiến trúc và ABI của thư viện đó. Một JAR có dependency đầy đủ không đồng nghĩa có thể chạy trên mọi phiên bản JVM.

**Node.js.** Package có thể chứa JavaScript thuần hoặc native addon. Native addon thường phụ thuộc ABI Node.js hoặc Node-API, hệ điều hành và kiến trúc. Nếu cài package trên Windows rồi chuyển thư mục `node_modules` sang Linux, các binary native đã cài có thể không tương thích. Nên cài/build dependency trong môi trường cùng loại với môi trường chạy, hoặc dùng quy trình build đa nền tảng có kiểm soát.

**Python.** Wheel có thể là pure Python hoặc binary wheel gắn tag theo phiên bản Python, ABI và nền tảng. Nếu không có wheel phù hợp, pip có thể phải build từ source và cần compiler cùng thư viện header. Một wheel được build cho một ABI hoặc kiến trúc cụ thể không mặc định dùng được ở nơi khác. Cần kiểm tra tag của wheel, phiên bản Python và thư viện native.

**.NET.** Ứng dụng có thể chạy theo mô hình framework-dependent, cần runtime .NET tương ứng trên máy đích, hoặc self-contained, mang theo runtime cần thiết cho một runtime identifier (RID) cụ thể. Self-contained vẫn phụ thuộc hệ điều hành và kiến trúc tương ứng; không phải một gói duy nhất cho mọi nền tảng.

Các ví dụ này cho thấy “đã đóng gói” và “độc lập với môi trường” là hai khái niệm khác nhau. Artifact có thể chứa toàn bộ package của ngôn ngữ nhưng vẫn yêu cầu một runtime, ABI hoặc thư viện hệ thống cụ thể.

### 7. Quy trình tạo artifact có thể tái lập

Một build có thể tái lập cần kiểm soát đầu vào và công cụ để cùng một revision tạo ra kết quả có thể dự đoán. Trong thực tế, byte-for-byte reproducibility có thể khó đạt nếu công cụ tạo timestamp hoặc metadata biến đổi, nhưng vẫn cần giảm tối đa yếu tố không xác định.

Quy trình gợi ý:

1. **Chốt source revision:** ghi commit hoặc revision chính xác được dùng để tạo artifact.
2. **Chọn build environment:** dùng build image hoặc runner có phiên bản xác định; ghi nhận hệ điều hành, kiến trúc và toolchain.
3. **Khóa dependency:** cài theo lockfile và xác minh nguồn package.
4. **Build trong môi trường sạch:** không dựa vào package cài thủ công hoặc cache không được kiểm soát trên máy cá nhân.
5. **Chạy kiểm tra:** unit test, integration test phù hợp, kiểm tra tương thích runtime và kiểm tra artifact sau khi đóng gói.
6. **Tạo metadata:** ghi phiên bản ứng dụng, commit, thời gian build, toolchain, runtime target và định danh dependency.
7. **Lưu artifact bất biến:** publish vào registry/repository, gắn phiên bản và digest; không ghi đè artifact đã được phát hành.
8. **Promotion cùng artifact:** chuyển đúng artifact đã kiểm thử sang staging và production, chỉ thay cấu hình theo môi trường.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Source revision"] --> B["Build environment có phiên bản"]
    B --> C["Cài dependency theo lockfile"]
    C --> D["Build và đóng gói"]
    D --> E["Kiểm tra dependency và runtime target"]
    E --> F{"Tất cả kiểm tra đạt?"}
    F -->|Không| G["Sửa source, dependency hoặc build config"]
    G --> B
    F -->|Có| H["Tạo metadata, SBOM và digest"]
    H --> I["Lưu artifact bất biến"]
    I --> J["Promotion qua các môi trường"]
~~~

Cache có thể tăng tốc build nhưng không nên trở thành nguồn đầu vào không rõ ràng. Cache cần được phân vùng theo toolchain, nền tảng và lockfile hoặc checksum phù hợp. Khi cache không khớp, pipeline cần có khả năng build lại từ nguồn đã khai báo.

### 8. Kiểm tra tương thích trước khi triển khai

Kiểm tra tương thích cần diễn ra ở nhiều thời điểm. Kiểm tra sớm giúp phát hiện lỗi với chi phí thấp; kiểm tra trên môi trường gần production xác minh rằng artifact thực sự chạy được trong điều kiện mục tiêu.

| Giai đoạn | Kiểm tra | Lỗi có thể phát hiện |
|---|---|---|
| Resolve dependency | Dependency closure, conflict, version constraint và lockfile | Xung đột phiên bản, package bị thiếu hoặc constraint không giải quyết được |
| Build | Compiler, toolchain, ABI và target platform | API không tồn tại, binary build sai kiến trúc |
| Kiểm tra artifact | Nội dung archive, entry point, file quyền thực thi, package metadata | Thiếu file, sai đường dẫn, thiếu runtime dependency |
| Kiểm tra bảo mật | Lỗ hổng package, license, nguồn tải và secret bị đóng gói nhầm | Dependency có CVE, license không phù hợp, lộ credential |
| Test trong môi trường mục tiêu | Cài đặt, khởi động, health check và integration test | Runtime không tương thích, thiếu thư viện hệ thống hoặc cấu hình sai |
| Smoke test sau triển khai | Luồng nghiệp vụ quan trọng và chỉ số vận hành | Artifact khởi động được nhưng không xử lý request đúng |

Nên kiểm tra trên các tổ hợp thực sự được hỗ trợ thay vì thử mọi tổ hợp có thể. Nếu production chạy Linux x86-64 với Java 21, pipeline cần ít nhất một job tương ứng. Nếu sản phẩm phát hành cho cả Linux ARM64 và x86-64, cần kiểm tra từng kiến trúc hoặc xác minh manifest đa kiến trúc cùng image tương ứng.

Kiểm tra tương thích không dừng ở việc lệnh cài đặt thành công. Một package có thể cài được nhưng ứng dụng vẫn lỗi khi nạp module tùy chọn, mở kết nối TLS, thực thi native extension hoặc xử lý một request thực tế.

### 9. Kiểm soát nội dung và nguồn gốc artifact

Artifact là đầu vào trực tiếp của triển khai, vì vậy cần có khả năng truy xuất và xác minh nguồn gốc. Một artifact nên đi kèm metadata tối thiểu:

- Tên ứng dụng và phiên bản phát hành.
- Source revision hoặc commit đã tạo artifact.
- Build run hoặc pipeline identifier.
- Phiên bản compiler, build tool, runtime và build image.
- Danh sách dependency trực tiếp và bắc cầu hoặc SBOM.
- Hệ điều hành/kiến trúc mục tiêu và yêu cầu runtime.
- Digest/checksum của artifact.
- Kết quả test, scan và các bước phê duyệt liên quan.

**SBOM (Software Bill of Materials)** mô tả các thành phần phần mềm có trong một artifact. SBOM giúp đội ngũ xác định ứng dụng có sử dụng package bị ảnh hưởng khi một lỗ hổng mới được công bố hay không. SBOM nên được tạo từ chính artifact cuối cùng hoặc từ quy trình build có thể chứng minh mối liên hệ với artifact.

**Provenance** ghi nhận artifact được tạo từ source, toolchain và quy trình nào. Khi kết hợp với chữ ký số hoặc cơ chế xác minh tương đương, provenance giúp bên triển khai kiểm tra artifact đến từ pipeline đáng tin cậy và chưa bị thay đổi sau khi publish.

**Checksum và digest** xác minh tính toàn vẹn của file hoặc image. Tag như `latest` hoặc `stable` có thể trỏ sang nội dung khác theo thời gian; digest định danh nội dung cụ thể. Với triển khai production, nên lưu digest đã được kiểm thử và sử dụng lại digest đó khi promotion.

Không nên coi tên file hoặc tag là bằng chứng đầy đủ về nguồn gốc. Hai file có cùng tên có thể chứa nội dung khác nhau; artifact tải từ registry không đáng tin cậy có thể bị thay thế. Quyền publish, quyền đọc và quy trình ký/xác minh cần được kiểm soát.

### 10. Ví dụ thực hành: đóng gói ứng dụng Node.js

Giả sử dịch vụ `orders-api` sử dụng Node.js và có một dependency native để xử lý hình ảnh. Nhóm phát triển làm việc trên Windows, còn production chạy Linux x86-64.

Nếu nhóm cài dependency trên máy Windows rồi sao chép toàn bộ thư mục `node_modules` lên production, native addon có thể là binary dành cho Windows và không nạp được trên Linux. Mã JavaScript có thể giống nhau nhưng phần binary bên trong package không tương thích.

Một quy trình phù hợp hơn là:

1. Commit file khai báo package và lockfile vào repository.
2. Pipeline chạy trong build image Linux x86-64 có phiên bản Node.js đã xác định.
3. Cài dependency theo lockfile trong chế độ CI, không tự giải quyết phiên bản mới.
4. Build ứng dụng và chạy unit/integration test trên môi trường Linux mục tiêu.
5. Đóng gói ứng dụng hoặc tạo container image từ base image đã chọn.
6. Quét dependency, kiểm tra nội dung image và tạo SBOM.
7. Publish image, lưu digest và triển khai chính digest đó lên staging rồi production.
8. Sau triển khai, kiểm tra endpoint sức khỏe và một luồng xử lý ảnh thực tế bằng dữ liệu thử nghiệm.

Ví dụ này cũng cho thấy vì sao build và cài dependency cần gần với môi trường đích. Nếu production dùng ARM64, pipeline phải tạo và kiểm tra artifact dành cho ARM64 hoặc tạo image đa kiến trúc có đủ manifest và nội dung tương ứng.

### 11. Những lỗi đóng gói và tương thích thường gặp

**Thiếu dependency bắc cầu.** Một package trực tiếp được khai báo nhưng package con không được đưa vào artifact. Ứng dụng có thể chỉ lỗi khi gọi một chức năng ít được sử dụng. Cần kiểm tra dependency closure và chạy test bao phủ các chức năng quan trọng.

**Dùng dependency khác nhau giữa các lần build.** Pipeline cài theo constraint rộng và không dùng lockfile, khiến một build mới nhận phiên bản package khác. Cần khóa dependency, dùng chế độ cài đặt tuân thủ lockfile và review cập nhật.

**Build trên nền tảng khác với nền tảng chạy.** Native extension hoặc binary liên kết với thư viện hệ thống của máy build. Cần build trong môi trường tương thích hoặc dùng artifact được build riêng cho target.

**Nhầm runtime build với runtime production.** Build tool chạy bằng JDK mới nhưng bytecode hoặc API được tạo ra không phù hợp JVM production; tương tự, ứng dụng dùng API chỉ có ở phiên bản Node.js hoặc Python mới hơn. Cần khai báo target rõ ràng và kiểm tra trên runtime thực tế.

**Đóng gói thừa công cụ phát triển.** Test framework, compiler hoặc credential bị đưa vào image production. Cần tách build dependency khỏi runtime dependency và dùng giai đoạn build riêng nếu quy trình container hỗ trợ.

**Dựa vào package cài sẵn trên máy.** Ứng dụng chạy trên máy của người phát triển vì có một thư viện được cài thủ công, nhưng production không có thư viện đó. Cần build trong môi trường sạch và khai báo đầy đủ dependency bên ngoài.

**Dùng tag có thể thay đổi.** Pipeline kiểm thử một tag image nhưng production kéo lại tag sau khi nội dung đã bị thay thế. Cần triển khai bằng digest hoặc cơ chế định danh bất biến tương đương.

**Không kiểm tra tương thích của dữ liệu hoặc giao thức.** Binary có thể chạy nhưng phiên bản thư viện mới thay đổi hành vi serialization, TLS hoặc giao thức kết nối. Cần integration test với dịch vụ phụ trợ và dữ liệu đại diện.

### 12. Danh sách kiểm tra trước khi bàn giao artifact

Trước khi đánh dấu một artifact sẵn sàng triển khai, hãy xác nhận:

- [ ] Source revision, phiên bản ứng dụng và build run được ghi nhận.
- [ ] Dependency trực tiếp, bắc cầu, runtime, build và optional đã được phân loại.
- [ ] Lockfile được cập nhật và pipeline cài dependency theo đúng lockfile.
- [ ] Nguồn package, hash hoặc checksum được xác minh khi có hỗ trợ.
- [ ] Artifact chứa đủ file cần thiết, đúng entry point và quyền thực thi.
- [ ] Runtime, hệ điều hành, kiến trúc CPU và ABI mục tiêu được khai báo.
- [ ] Native library hoặc extension đã được build và kiểm tra trên target tương thích.
- [ ] Build và test chạy trong môi trường sạch, gần với production.
- [ ] Dependency scan, license review và kiểm tra secret đã hoàn tất.
- [ ] SBOM và metadata/provenance được tạo khi quy trình yêu cầu.
- [ ] Artifact có digest bất biến và được lưu ở registry/repository đáng tin cậy.
- [ ] Cùng một artifact đã kiểm thử sẽ được promotion qua các môi trường.

### Kết luận

Đóng gói phụ thuộc đúng cách bắt đầu từ việc hiểu đầy đủ dependency trực tiếp, bắc cầu, runtime và các thành phần chỉ cần khi build hoặc kiểm thử. Artifact cần được tạo theo lockfile và build environment có kiểm soát, sau đó kiểm tra với runtime, hệ điều hành, kiến trúc CPU và ABI của môi trường đích. Khi lưu kèm metadata, SBOM, provenance và digest bất biến, nhóm có thể truy xuất nội dung gói, xác minh nguồn gốc và triển khai đúng phiên bản đã được kiểm thử. Đây là nền tảng để giảm lỗi “chạy được trên máy build nhưng không chạy được trong production”.
