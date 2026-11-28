# Transitive dependency

Một ứng dụng hiếm khi chỉ dùng những thư viện được khai báo trực tiếp trong source code. Mỗi thư viện có thể phụ thuộc vào nhiều package khác; các package đó tiếp tục kéo theo những package sâu hơn. Những thành phần được đưa vào thông qua chuỗi này được gọi là **transitive dependency** hay dependency gián tiếp. Chúng có thể được cài đặt, biên dịch, đóng gói hoặc chạy trong ứng dụng dù nhóm phát triển không chủ động chọn từng package.

**Transitive dependency** là package hoặc module được một dependency khác yêu cầu, thay vì được ứng dụng khai báo trực tiếp. Dependency gián tiếp có thể đến từ package runtime, thư viện build, plugin, compiler extension, framework, container base image hoặc công cụ triển khai. Bề mặt tấn công của chúng gồm nguồn phát hành, maintainer, phiên bản, cơ chế phân giải, script cài đặt, mã được thực thi, quyền truy cập, lỗ hổng, license, integrity và cách cập nhật.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê transitive dependency giúp xác định toàn bộ thành phần thực sự đi vào build và runtime, package nào có thể ảnh hưởng tới dữ liệu hoặc quyền của ứng dụng, đường phụ thuộc nào kéo package đó vào, và cách xác minh nguồn gốc cũng như phiên bản. Mục tiêu là giảm rủi ro từ package bị chiếm quyền, dependency confusion, package độc hại, lỗ hổng gián tiếp và thay đổi không được review trong chuỗi cung ứng phần mềm.

## 1. Direct dependency và transitive dependency

Direct dependency là package được project khai báo trực tiếp trong manifest hoặc cấu hình build. Transitive dependency được một direct dependency hoặc một dependency trung gian khác yêu cầu. Một package có thể là direct dependency của project này nhưng là transitive dependency của project khác.

Ví dụ:

~~~~text
Ứng dụng
└── web-framework (direct)
    ├── router-core (transitive)
    │   └── path-parser (transitive)
    └── template-engine (transitive)
        └── html-encoder (transitive)
~~~~

Ứng dụng có thể không import path-parser trực tiếp, nhưng package đó vẫn được cài và có thể xử lý URL do người dùng gửi. Nếu package có lỗi parsing hoặc bị thay bằng mã độc, ứng dụng có thể chịu ảnh hưởng thông qua framework.

### Phân biệt theo đường sử dụng

- **Direct runtime dependency:** được ứng dụng khai báo và sử dụng khi chạy.
- **Transitive runtime dependency:** được thư viện runtime kéo vào và có thể chạy trong tiến trình ứng dụng.
- **Build dependency:** được dùng để compile, bundle, generate code hoặc đóng gói.
- **Test dependency:** được dùng trong kiểm thử, fixture hoặc test runner.
- **Development dependency:** phục vụ phát triển và có thể không xuất hiện trong production artifact.
- **Optional/platform dependency:** chỉ được cài hoặc dùng trong một số hệ điều hành, kiến trúc hoặc tính năng.
- **Plugin/extension dependency:** được nạp bởi build tool, framework, IDE, server hoặc runtime.

Không nên kết luận package an toàn hoặc không ảnh hưởng production chỉ dựa trên việc nó là transitive hay nằm trong nhóm dev dependency. Build dependency có thể thực thi trong CI với quyền đọc secret hoặc publish artifact; test dependency có thể chạy trong pipeline release; optional dependency có thể trở thành active trên một nền tảng cụ thể.

## 2. Dependency graph và đường tấn công

Dependency graph biểu diễn quan hệ giữa project và các package mà nó sử dụng. Mỗi node đại diện cho một package/version hoặc một thành phần; mỗi edge thể hiện package nào yêu cầu package nào. Một node ở sâu trong graph vẫn có thể tác động tới ứng dụng nếu nó được tải hoặc thực thi trong luồng xử lý.

~~~~mermaid
flowchart TD
    APP["Application"] --> WEB["Web framework"]
    APP --> AUTH["Auth library"]
    WEB --> ROUTER["Router"]
    WEB --> TEMPLATE["Template engine"]
    ROUTER --> PARSER["Path parser"]
    TEMPLATE --> ENCODER["HTML encoder"]
    AUTH --> CRYPTO["Crypto provider"]
    CRYPTO --> PLATFORM["Native platform binding"]
    classDef app fill:#eaf7ef,stroke:#43845a,color:#17452a
    classDef direct fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef indirect fill:#fff4e5,stroke:#b7791f,color:#553300
    class APP app
    class WEB,AUTH direct
    class ROUTER,TEMPLATE,PARSER,ENCODER,CRYPTO,PLATFORM indirect
~~~~

Sơ đồ chỉ minh họa một graph nhỏ. Dependency graph thực tế có thể có hàng nghìn node, nhiều version của cùng package, dependency tùy chọn và nhánh chỉ hoạt động trong một số điều kiện.

### Đường tấn công

Một đường tấn công có thể bắt đầu từ package registry hoặc tài khoản maintainer, đi qua dependency resolver, cache hoặc build runner, rồi tới artifact và runtime. Ví dụ:

1. Attacker chiếm tài khoản maintainer hoặc quyền publish package.
2. Một phiên bản mới của package gián tiếp được phát hành.
3. Lockfile hoặc resolver cho phép phiên bản đó được chọn.
4. Build runner tải package và chạy install/build hook.
5. Mã độc đọc token hoặc sửa artifact.
6. Artifact được publish và triển khai.

Đường khác có thể không cần mã độc trong install script: một package runtime bị khai thác qua request do người dùng kiểm soát, từ đó truy cập dữ liệu hoặc thực thi code trong ứng dụng. Vì vậy, cần đánh giá cả thời điểm package được thực thi và quyền mà nó có.

## 3. Vì sao dependency gián tiếp mở rộng attack surface?

Dependency gián tiếp thường khó được chú ý vì nhóm phát triển không chọn hoặc review từng package. Một thay đổi trong thư viện cấp cao có thể làm thay đổi hàng chục package sâu hơn. Số lượng dependency lớn cũng khiến việc theo dõi maintainer, phiên bản, nguồn tải và vòng đời trở nên phức tạp.

Các rủi ro chính:

- Package gián tiếp có lỗ hổng đã biết.
- Maintainer bị chiếm tài khoản hoặc quyền publish.
- Package mới được phát hành có mã độc hoặc hành vi không mong đợi.
- Resolver tải package từ registry không đáng tin hoặc sai namespace.
- Dependency confusion khiến package nội bộ bị thay bằng package public cùng tên.
- Lockfile thiếu, lỗi thời hoặc không được kiểm tra trong review.
- Build/install script thực thi code trong runner.
- Dependency cache bị đầu độc.
- Package bị bỏ bảo trì hoặc chuyển quyền sở hữu mà không được theo dõi.
- Phiên bản không tương thích được chọn do constraint rộng.
- Một package có quyền truy cập quá rộng trong tiến trình hoặc build environment.
- Lỗ hổng chỉ có thể khai thác qua cấu hình hoặc feature ít được kiểm thử.
- License hoặc điều khoản phân phối của dependency không được nhận diện.

Rủi ro không chỉ phụ thuộc số lượng package hoặc độ sâu graph. Một package nhỏ nhưng xử lý dữ liệu đầu vào không tin cậy có thể quan trọng hơn nhiều package không được thực thi trong production. Cần kết hợp vị trí trong graph, chức năng, exposure, reachability và quyền.

## 4. Package resolution và version selection

Package manager giải quyết các yêu cầu version từ manifest và dependency của chúng để tạo tập package cụ thể. Quy tắc có thể bao gồm version range, semantic versioning, platform marker, peer dependency, optional dependency, repository priority, metadata và lockfile.

Ví dụ:

~~~~json
{
  "dependencies": {
    "web-framework": "^4.2.0"
  }
}
~~~~

Constraint trên cho phép resolver chọn phiên bản tương thích theo semantics của package manager. Nó không có nghĩa project luôn dùng đúng một patch version. Khi web-framework thay đổi dependency của nó, graph gián tiếp có thể thay đổi dù manifest trực tiếp không đổi.

### Các yếu tố ảnh hưởng resolution

- Version range hoặc constraint của package cha.
- Lockfile và trạng thái hiện tại của dependency graph.
- Registry, repository hoặc source được cấu hình.
- Platform, CPU architecture và runtime version.
- Optional, peer hoặc feature dependency.
- Dependency override, resolution rule hoặc version substitution.
- Metadata và yanked/deprecated version behavior của registry.
- Package manager version và thuật toán resolver.

Một lần build trên máy developer có thể chọn graph khác với CI nếu lockfile không được dùng đúng, package manager version khác hoặc platform khác nhau. Điều này làm giảm khả năng tái lập và khiến inventory không phản ánh artifact thực tế.

## 5. Lockfile và tính tái lập

Lockfile ghi lại các package/version cụ thể đã được resolver chọn, thường kèm source và checksum/integrity metadata. Nó giúp các lần cài đặt dùng cùng graph trong những điều kiện tương thích.

### Lockfile cần bảo vệ

- Đưa lockfile vào version control đối với ứng dụng khi package manager yêu cầu hoặc khuyến nghị.
- Kiểm tra lockfile thay đổi cùng manifest trong pull request.
- Dùng chế độ cài đặt tôn trọng lockfile, chẳng hạn frozen/locked mode trong CI.
- Không tự động regenerate lockfile trong release job mà không review.
- Kiểm tra package source và integrity field trong lockfile.
- Ghi nhận package manager version và platform khi cần tái lập.
- Review thay đổi transitive dependency, kể cả khi manifest trực tiếp không đổi.
- Không xóa lockfile chỉ để giải quyết lỗi cài đặt.

Lockfile không tự chứng minh package an toàn. Nếu package độc hại đã được chọn và ghi vào lockfile, việc tái lập có thể khiến mã độc tiếp tục được tải. Lockfile cần đi cùng registry trust, integrity verification, scanning và review.

### Khi nào lockfile chưa đủ?

Một số ecosystem hoặc library project có thể dùng version range thay vì lockfile theo cách ứng dụng sử dụng. Một số package manager tạo graph khác nhau theo platform hoặc feature. Khi đó, cần tạo inventory từ build thực tế, ghi lại resolver configuration và kiểm tra từng target được phát hành.

## 6. Dependency confusion và package source

Dependency confusion xảy ra khi package manager lấy package từ nguồn không mong muốn do tên package, namespace, registry priority hoặc cấu hình source không rõ ràng. Kẻ tấn công có thể phát hành package public trùng tên package nội bộ hoặc lợi dụng resolver ưu tiên nguồn không đáng tin.

### Các tình huống

- Package nội bộ không có namespace rõ và tên dễ đoán.
- CI có thể truy cập cả private registry và public registry.
- Resolver không ràng buộc package nội bộ với registry cụ thể.
- Public package version cao hơn được chọn theo quy tắc resolver.
- Một package mirror không xác minh nguồn upstream.
- Scope hoặc namespace bị cấu hình sai giữa developer machine và CI.

### Biện pháp

- Dùng namespace/scope riêng cho package nội bộ.
- Pin source/registry cho namespace hoặc package nhạy cảm khi ecosystem hỗ trợ.
- Dùng registry proxy nội bộ có policy rõ ràng.
- Chặn hoặc kiểm soát package name trùng giữa private và public namespace.
- Không cho resolver tự động chuyển nguồn khi private package không tìm thấy.
- Xác minh registry URL và TLS.
- Theo dõi package mới được publish trong namespace nội bộ.
- Review thay đổi registry config trong repository và runner image.
- Kiểm tra source thực tế trong lockfile và build log.

Không giả định mọi package manager đều xử lý registry priority giống nhau. Xác minh behavior theo toolchain và cấu hình đang dùng.

## 7. Package bị chiếm quyền và malicious release

Một package có thể trở nên độc hại do tài khoản maintainer bị chiếm, token publish bị lộ, repository bị takeover, pipeline phát hành bị sửa hoặc maintainer chủ động phát hành mã độc. Package gián tiếp cũng có thể bị ảnh hưởng nếu maintainer của dependency cấp thấp bị compromise.

Các dấu hiệu cần xem xét:

- Release mới có hành vi khác biệt so với lịch sử.
- Package thêm install/post-install script hoặc binary mới.
- Dependency graph thay đổi bất thường.
- Package yêu cầu quyền hoặc platform mới không giải thích được.
- Source repository, maintainer hoặc signing identity thay đổi.
- Artifact registry và source tag không khớp.
- Version phát hành ngoài lịch sử hoặc release process thông thường.
- Package có network call, obfuscation hoặc truy cập file không liên quan.

### Kiểm soát

- Theo dõi maintainer, repository, release cadence và provenance.
- Ưu tiên package có quy trình phát hành minh bạch và thông tin nguồn rõ.
- Dùng package proxy/cache có kiểm soát và quarantine phiên bản mới khi phù hợp.
- Review diff giữa version trước và sau đối với package quan trọng.
- Xác minh checksum, signature hoặc provenance nếu publisher cung cấp.
- Giới hạn script install và network access trong build.
- Có quy trình block version và purge cache khi có cảnh báo.
- Xác định mọi ứng dụng/artifact bị ảnh hưởng khi package bị compromise.

Một package phổ biến hoặc có nhiều lượt tải không mặc nhiên đáng tin. Mức độ phổ biến có thể làm tăng blast radius khi package bị chiếm quyền.

## 8. Maintainer, ownership và vòng đời package

Rủi ro của dependency còn phụ thuộc ai duy trì package, cách quản lý quyền publish và liệu package có còn được cập nhật hay không.

Các yếu tố:

- Số lượng maintainer có quyền phát hành.
- Tài khoản và MFA của maintainer.
- Token publish dài hạn hay ngắn hạn.
- Repository có branch protection và required review không.
- Release có build từ source được xác minh không.
- Package có bị abandoned hoặc archive không.
- Có transfer ownership hoặc đổi domain không.
- Có security policy và kênh báo cáo vulnerability không.
- Có quy trình thông báo security advisory không.
- Package có phụ thuộc vào một maintainer duy nhất không.

### Đánh giá ownership

- Xác định publisher và source repository.
- Kiểm tra thay đổi maintainer/owner theo thời gian.
- Đánh giá tần suất cập nhật và thời gian phản hồi lỗ hổng.
- Xác định package đã deprecated, archived hoặc end-of-life.
- Xác định ai có quyền publish và cách token được bảo vệ.
- Theo dõi thay đổi package namespace và registry owner.
- Có kế hoạch thay thế package khi không còn được duy trì.

Package ít thay đổi không nhất thiết là rủi ro; một thư viện ổn định có thể không cần release thường xuyên. Cần đánh giá cùng mức độ quan trọng, exposure và khả năng xử lý issue bảo mật.

## 9. Install script, build hook và code execution

Nhiều package manager hỗ trợ script hoặc hook chạy trong quá trình cài đặt, build, test hoặc publish. Một transitive dependency có thể thực thi code trong CI ngay cả khi ứng dụng không gọi trực tiếp API của package đó.

Các cơ chế có thể gặp:

- Preinstall/postinstall hoặc lifecycle script.
- Build plugin, compiler plugin và code generator.
- Setup.py, build backend hoặc hook của Python package.
- Maven/Gradle plugin và task.
- Native extension compilation.
- Git submodule hoặc custom fetch script.
- Package manager hook hoặc repository script.

### Rủi ro

- Script đọc environment variable và CI token.
- Script gửi dữ liệu ra network.
- Script thay file trong workspace hoặc artifact.
- Script cài binary ngoài package archive.
- Script sửa cấu hình build hoặc test result.
- Script thực thi bằng quyền cao của runner.

### Biện pháp

- Xác định package nào có lifecycle/build script.
- Tắt hoặc hạn chế script tự động khi không cần và khi package manager hỗ trợ.
- Chạy install trong runner cách ly, không có production secret.
- Giới hạn network egress trong dependency installation.
- Review script mới hoặc thay đổi script trong dependency update.
- Verify binary/native artifact được tải hoặc build.
- Tách bước resolve/download dependency khỏi bước có credential đặc quyền.
- Theo dõi process và outbound connection bất thường.

Không phải mọi install script đều độc hại; một số package cần biên dịch native extension hoặc tạo file. Mục tiêu là hiểu code nào chạy, quyền nào có và nguồn nào được phép.

## 10. Build dependency và runtime dependency

Dependency gián tiếp có thể ảnh hưởng ở nhiều giai đoạn. Cần xác định package chỉ phục vụ build hay được đóng gói và thực thi trong production.

| Loại | Thời điểm sử dụng | Bề mặt tấn công |
|---|---|---|
| Runtime dependency | Ứng dụng đang chạy | Request/data path, process memory, network và quyền ứng dụng |
| Build dependency | Compile, bundle, generate code | CI runner, source, secret và artifact |
| Test dependency | Unit/integration test | Test runner, fixture, report và pipeline |
| Development dependency | Developer workflow | Workstation, editor, local token và source |
| Optional dependency | Theo platform/feature | Chỉ một số target hoặc cấu hình runtime |
| Plugin dependency | Khi host nạp plugin | Plugin API, host process và credential |

Một package build-only vẫn có thể có mức rủi ro cao nếu pipeline có quyền ký hoặc publish release. Ngược lại, package runtime ít quyền có thể chỉ ảnh hưởng một chức năng. Không nên loại bỏ dependency khỏi inventory chỉ vì nó không nằm trong final application bundle.

## 11. Dependency reachability và exploitability

Số lượng lỗ hổng trong dependency graph không phản ánh trực tiếp mức rủi ro. Một package có CVE có thể không được code sử dụng, không nằm trên đường xử lý dữ liệu không tin cậy hoặc chỉ ảnh hưởng tính năng không bật. Một package khác có thể ít nghiêm trọng trên giấy tờ nhưng được gọi trực tiếp với input attacker kiểm soát.

### Các lớp đánh giá

- **Present:** package có trong graph hoặc artifact.
- **Loaded:** package được runtime hoặc build tool nạp.
- **Reachable:** code hoặc API dễ bị ảnh hưởng có thể được gọi trong luồng thực tế.
- **Exposed:** input hoặc actor không tin cậy có thể kích hoạt đường đó.
- **Impactful:** package có quyền hoặc dữ liệu đủ để gây hậu quả đáng kể.

### Câu hỏi

- Package có được bundle vào artifact production không?
- Module hoặc class bị ảnh hưởng có được import/nạp không?
- Hàm dễ bị lỗi có được gọi không?
- Input có thể đi tới hàm đó từ API, file, message hoặc user data không?
- Feature hoặc cấu hình khai thác có được bật không?
- Process chạy với quyền nào?
- Có sandbox, validation hoặc control bù trừ nào không?
- Bản vá có làm thay đổi behavior hoặc compatibility không?

Reachability analysis giúp ưu tiên nhưng không nên dùng để tuyên bố package không có rủi ro nếu dữ liệu chưa đầy đủ. Dynamic path, reflection, plugin loading và runtime configuration có thể khiến phân tích tĩnh bỏ sót.

## 12. Vulnerability trong transitive dependency

Lỗ hổng trong package gián tiếp có thể ảnh hưởng ứng dụng thông qua thư viện cha. Việc sửa thường cần nâng package cha, thêm override hoặc thay dependency graph.

### Nguồn phát hiện

- Software Composition Analysis (SCA).
- Package manager audit/advisory database.
- OS/package vulnerability scanner.
- Container image scanner.
- SBOM vulnerability matching.
- Security advisory từ upstream maintainer.
- CVE/NVD và ecosystem advisory.
- Vendor notification và threat intelligence nội bộ.

### Thông tin cần thu thập

- Package name, ecosystem và version chính xác.
- PURL hoặc định danh tương đương.
- Advisory/CVE và affected version range.
- Fixed version hoặc workaround.
- Dependency path từ application tới package.
- Artifact, service, environment và image bị ảnh hưởng.
- Reachability, exposure và impact.
- Có exploit công khai hoặc khai thác thực tế không.
- Khả năng nâng version và compatibility risk.

Không chỉ nhìn điểm CVSS. Cần kết hợp severity, exploitability, reachability, exposure, privilege và mức quan trọng của ứng dụng.

## 13. Dependency update, override và resolution strategy

Khi package gián tiếp có vấn đề, có thể cần nâng package cha, thay package, thêm override/resolution hoặc chờ upstream release. Mỗi cách có trade-off.

### Ưu tiên xử lý

1. Nâng direct dependency lên phiên bản đã cập nhật graph gián tiếp.
2. Nếu chưa có release phù hợp, kiểm tra override/resolution được package manager hỗ trợ.
3. Thay package cha hoặc package gián tiếp bằng lựa chọn được duy trì.
4. Áp dụng mitigation ở ứng dụng nếu chưa thể nâng ngay.
5. Ghi exception có owner, expiry và điều kiện theo dõi.

### Override cần kiểm soát

- Ghi rõ package bị override và lý do.
- Xác minh package cha tương thích với version bị ép.
- Kiểm tra API, ABI và behavior thay đổi.
- Không override package chỉ để làm scanner hết cảnh báo nếu chưa xác minh.
- Test mọi platform/feature target.
- Theo dõi khi upstream đã tích hợp bản sửa để gỡ override.
- Ghi lại trong inventory và change review.

Override có thể giải quyết nhanh một CVE nhưng cũng có thể phá vỡ assumptions của package cha hoặc bỏ qua một version constraint có chủ đích. Cần xác minh graph sau resolution.

## 14. Dependency confusion và registry governance

Registry là trust boundary giữa project và package publisher. Việc tải package từ registry sai nguồn có thể đưa mã không được review vào build.

### Registry governance

- Chỉ định registry nguồn cho từng ecosystem và namespace.
- Dùng proxy/mirror nội bộ có authentication và audit.
- Kiểm soát upstream allowlist và package namespace.
- Không cho package nội bộ fallback sang public registry ngoài policy.
- Xác minh TLS và certificate.
- Giới hạn ai được publish package nội bộ.
- Tách quyền publish, delete và administer registry.
- Có retention/quarantine cho package đáng ngờ.
- Theo dõi package mới, package takeover và thay đổi metadata.
- Dùng immutable package version hoặc cấm overwrite khi nền tảng hỗ trợ.

### Package provenance

Với package quan trọng, ghi lại source repository, release tag/commit, publisher identity, build system, checksum và provenance/attestation nếu có. Xác minh artifact trong registry tương ứng với release được phê duyệt.

Không phải mọi ecosystem cung cấp provenance đầy đủ. Khi thiếu, có thể giảm rủi ro bằng registry proxy, package allowlist, checksum verification, review release và hạn chế quyền build.

## 15. Integrity, checksum và signature

Integrity metadata giúp xác định package được tải có khớp với nội dung đã được lock hoặc phát hành hay không. Checksum trong lockfile có thể phát hiện archive thay đổi so với giá trị đã ghi; chữ ký có thể cung cấp bằng chứng publisher/issuer tùy mô hình trust.

### Kiểm soát

- Dùng integrity hash được tạo từ nguồn tin cậy.
- Xác minh chữ ký theo key/identity đã tin cậy.
- Không tự động tin checksum được lấy từ cùng nguồn đã bị compromise.
- Bảo vệ lockfile và registry metadata trong review.
- Lưu package artifact trong cache/proxy có kiểm soát.
- Ghi digest trong SBOM hoặc build provenance.
- Kiểm tra tính toàn vẹn trước khi sử dụng artifact.

Checksum không xác minh tác giả hoặc ý định của package; nó chỉ so sánh nội dung với digest kỳ vọng. Chữ ký cũng chỉ có giá trị khi issuer và quy trình phát hành được tin cậy.

## 16. Software Bill of Materials (SBOM)

SBOM là danh sách thành phần phần mềm trong một artifact hoặc sản phẩm, thường bao gồm package, version, supplier, identifier và quan hệ dependency. SBOM giúp biết package nào có mặt và hỗ trợ truy vấn ảnh hưởng khi có advisory hoặc sự cố supply chain.

Các định dạng thường gặp:

- **CycloneDX:** mô tả component, dependency, service và các metadata liên quan.
- **SPDX:** định dạng SBOM và license/compliance metadata.

### SBOM cần phản ánh gì?

- Direct và transitive dependency.
- Package manager/ecosystem.
- Version và package URL (PURL) khi có.
- Supplier/publisher và source.
- Dependency relationship.
- License metadata nếu có.
- Hash/digest khi được cung cấp.
- Scope: runtime, build, test hoặc optional.
- Artifact/image digest và build context.

SBOM có thể thiếu dependency do dynamic download, vendored code, runtime plugin hoặc scanner không hiểu ecosystem. Cần ghi công cụ, thời điểm tạo, phạm vi và giới hạn.

### Quản lý SBOM

- Tạo SBOM từ build/artifact đã xác định.
- Gắn SBOM với digest bất biến của artifact.
- Lưu cùng release metadata.
- Cập nhật khi dependency graph thay đổi.
- Kiểm tra SBOM với inventory và advisory.
- Hạn chế công khai SBOM nếu metadata làm lộ cấu trúc nội bộ hoặc dependency nhạy cảm theo threat model.

## 17. Software Composition Analysis (SCA)

SCA phân tích package và dependency graph để phát hiện lỗ hổng, license, package không được duy trì hoặc nguồn đáng ngờ. Công cụ có thể phân tích manifest/lockfile, source, binary hoặc container image.

### Các chế độ

- **Manifest/lockfile scan:** đọc package khai báo và graph đã resolve.
- **Source scan:** phát hiện thư viện vendored hoặc dependency được nhúng.
- **Binary scan:** nhận diện component trong artifact đã build.
- **Container scan:** kiểm tra package ứng dụng và OS package trong image.
- **Reachability analysis:** đánh giá đường code có thể gọi tới phần bị ảnh hưởng.
- **Policy evaluation:** áp dụng ngưỡng severity, license hoặc nguồn package.

### Hạn chế

- Advisory database có thể chưa có package mới hoặc thông tin chính xác.
- Package fork/private có thể không khớp định danh upstream.
- Version detection trong binary có thể sai hoặc không đầy đủ.
- Reachability analysis có thể bỏ sót reflection, dynamic loading hoặc runtime config.
- Scanner có thể tạo false positive hoặc false negative.
- Một số scanner không bao phủ build tool, plugin hoặc package tải động.

SCA là một nguồn bằng chứng. Kết quả cần được đối chiếu với build graph, artifact, runtime và owner của ứng dụng.

## 18. License và nguồn gốc pháp lý

Transitive dependency có thể mang theo license và nghĩa vụ phân phối. Một package được thêm gián tiếp vẫn có thể ảnh hưởng tới điều kiện phát hành sản phẩm.

Các điểm cần xem:

- License của package và dependency sâu hơn.
- License file có khớp metadata registry không?
- Package có dual license hoặc exception không?
- Có yêu cầu notice, attribution hoặc source disclosure không?
- Package bị fork hoặc sửa đổi có giữ nguyên license không?
- Dependency có source hoặc supplier không rõ?
- Có package bị cấm theo policy nội bộ hoặc hợp đồng không?

### Kiểm soát

- Thu thập license metadata qua SBOM/SCA.
- Xác minh license của package quan trọng và package không rõ.
- Đặt policy allow/deny/review theo loại license và cách phân phối.
- Lưu quyết định ngoại lệ cùng owner.
- Kiểm tra thay đổi license khi nâng version hoặc đổi maintainer.
- Không giả định license của package cha áp dụng cho toàn graph.

Đánh giá pháp lý cần dựa trên cách sử dụng và phân phối cụ thể; scanner chỉ hỗ trợ phát hiện, không thay thế quyết định của bộ phận có thẩm quyền.

## 19. Optional, platform-specific và dynamic dependency

Không phải mọi package trong graph đều được cài trên mọi máy hoặc được thực thi ở mọi cấu hình. Optional dependency, platform marker, feature flag và dynamic plugin có thể tạo graph khác nhau giữa môi trường.

Các câu hỏi:

- Package nào chỉ được cài trên Windows, Linux, macOS hoặc architecture cụ thể?
- Có native binary tải sau install không?
- Feature nào kích hoạt package tùy chọn?
- Production image có cài dev/test dependency không?
- Runtime có tải plugin hoặc module theo cấu hình không?
- Có package được download động từ URL hoặc Git trong lúc chạy không?
- Build trên nhiều target có cùng lockfile hay graph khác nhau?

Biện pháp:

- Tạo SBOM cho từng artifact/platform được phát hành.
- Ghi platform marker và optional dependency trong inventory.
- Kiểm tra package tải động và plugin directory.
- Không dùng một kết quả scan của Linux để đại diện cho Windows image nếu graph khác.
- Giới hạn nguồn tải runtime và xác minh integrity.
- Ghi feature/configuration thực tế của production.

## 20. Vendored code, submodule và dependency không qua package manager

Một số project sao chép source dependency vào repository, dùng Git submodule hoặc tải binary thủ công. Những thành phần này có thể không xuất hiện đầy đủ trong package manager lockfile.

Rủi ro:

- Vendored code không được cập nhật khi upstream có lỗ hổng.
- Submodule trỏ branch thay vì commit cố định.
- Binary tải từ URL không có checksum.
- Source copy bị sửa mà không lưu lại upstream version.
- License và supplier không được ghi nhận.

Biện pháp:

- Ghi nguồn, version/commit và owner cho vendored code.
- Theo dõi upstream advisory.
- Pin submodule theo commit.
- Verify checksum/signature của binary tải thủ công.
- Đưa component vào SBOM và inventory.
- Có quy trình cập nhật, review và xóa dependency không còn dùng.

## 21. Container base image và OS-level dependency

Transitive dependency không chỉ là package trong ngôn ngữ ứng dụng. Container base image chứa OS package, shell, TLS library, libc, package manager và công cụ hệ thống. Một image có thể mang theo nhiều component không xuất hiện trong application manifest.

Kiểm tra:

- Base image và digest.
- OS distribution, version và support lifecycle.
- OS package cùng version.
- Package manager cache và repository source.
- Binary được copy từ stage khác.
- Runtime package khác build stage.
- Image layer cũ còn chứa file hoặc secret.
- Image được publish và promote theo digest hay mutable tag.

Biện pháp:

- Dùng base image tối thiểu và được duy trì.
- Pin digest cho release build.
- Scan cả OS package và application package.
- Dùng multi-stage build để loại toolchain không cần ở runtime.
- Rebuild image khi base image có bản vá.
- Xác minh image provenance và signature.
- Tránh đưa credential vào layer hoặc build argument.

## 22. Dependency trong plugin và extension ecosystem

Plugin có thể chạy trong process của host hoặc có quyền truy cập dữ liệu, filesystem và network tương tự ứng dụng. Plugin thường có dependency riêng, có thể khác với graph chính.

Ví dụ:

- Plugin cho build tool hoặc compiler.
- Extension cho IDE hoặc editor.
- Plugin của web server hoặc CMS.
- Database driver và migration extension.
- Browser extension dùng trong workflow phát triển.
- Plugin cho observability, security agent hoặc deployment tool.

Biện pháp:

- Inventory plugin và dependency riêng của chúng.
- Xác định quyền API, filesystem, network và secret.
- Chỉ cho phép plugin từ nguồn được duyệt.
- Pin version và verify publisher.
- Tách plugin không tin cậy khỏi process đặc quyền khi khả thi.
- Theo dõi update, maintainer và vulnerability.
- Xóa plugin không còn sử dụng.

## 23. Dependency trong CI/CD và build environment

Build dependency có thể thực thi trong pipeline với quyền đọc source, token, registry và artifact. Một dependency gián tiếp bị compromise có thể tác động tới mọi project dùng chung runner hoặc build image.

Kiểm soát:

- Tách dependency graph của từng project và trust tier.
- Không dùng một global package cache cho job không cùng mức tin cậy.
- Cài dependency trong runner ephemeral hoặc workspace riêng.
- Hạn chế egress khi install/build.
- Không cấp secret production cho dependency install/test.
- Pin toolchain, plugin và reusable workflow.
- Scan build dependency và runtime dependency riêng.
- Tạo SBOM/provenance từ build thực tế.
- Không cho dependency hook sửa release metadata hoặc signing config.
- Kiểm tra package manager plugin và registry credential.

Một package có thể chỉ xuất hiện trong build stage nhưng vẫn có khả năng thay artifact. Vì vậy, đánh giá theo quyền của build process thay vì chỉ theo nơi package được cài.

## 24. Transitive dependency và quyền trong runtime

Package runtime thường chạy trong process của ứng dụng và có thể kế thừa quyền của process. Nếu ứng dụng có quyền đọc file, truy cập database hoặc gọi cloud API, mã trong dependency có thể có khả năng tương tự nếu không có sandbox hoặc ranh giới riêng.

Đánh giá:

- Package chạy trong process nào?
- Process có quyền đọc secret, file, socket hoặc metadata nào?
- Package xử lý input từ internet, message, file upload hoặc database?
- Có thể gọi network hoặc DNS tùy ý không?
- Có plugin/module nào được nạp động không?
- Có native extension hoặc FFI vượt qua ranh giới ngôn ngữ không?
- Có sandbox, seccomp, container policy hoặc permission boundary không?

Biện pháp:

- Giảm quyền của process ứng dụng.
- Tách worker xử lý dữ liệu không tin cậy.
- Hạn chế egress và file system access.
- Validate input tại boundary của ứng dụng.
- Giới hạn plugin/native extension.
- Không cấp credential rộng cho process chỉ vì một thư viện cần truy cập một dịch vụ.
- Theo dõi network/file behavior bất thường.

## 25. Dependency graph drift và phát hiện thay đổi

Dependency graph có thể thay đổi dù developer không chỉnh manifest trực tiếp. Một bản nâng package cha, thay registry metadata, thay platform hoặc thay resolver có thể làm graph mới xuất hiện.

### Nguồn drift

- Manifest version range.
- Lockfile được regenerate.
- Package manager hoặc resolver update.
- Platform/architecture thay đổi.
- Registry priority hoặc mirror config thay đổi.
- Override/resolution được thêm hoặc xóa.
- Build script tải dependency động.
- Container base image được cập nhật.
- Plugin hoặc reusable workflow được nâng version.

### Kiểm soát

- So sánh dependency graph giữa các build.
- Review lockfile diff.
- Cảnh báo package mới, package bị thay source hoặc maintainer.
- Theo dõi direct-to-transitive path thay đổi.
- Gắn graph/SBOM với commit và artifact digest.
- Ghi lại package manager và resolver version.
- Chỉ chấp nhận thay đổi graph qua pull request có review.

Một diff chỉ cho biết package nào thay đổi; cần đánh giá vì sao thay đổi, ai yêu cầu và artifact nào chịu ảnh hưởng.

## 26. Vulnerability triage và remediation workflow

Khi scanner phát hiện CVE trong transitive dependency, cần xác định ứng dụng, graph path, artifact và mức exposure trước khi chọn cách xử lý.

### Quy trình

1. Xác định package, ecosystem, version và advisory chính xác.
2. Xác định direct dependency nào kéo package đó vào.
3. Tìm mọi repository, service, image và release artifact có package.
4. Kiểm tra affected/fixed version và điều kiện khai thác.
5. Đánh giá reachability, input path, feature/configuration và privilege.
6. Xác định upgrade path hoặc mitigation.
7. Tạo thay đổi dependency có review.
8. Build lại, chạy test và scan graph mới.
9. Tạo SBOM/provenance mới và liên kết với artifact digest.
10. Deploy theo quy trình và xác minh version thực tế.
11. Cập nhật exception và inventory.

### Ưu tiên

| Yếu tố | Câu hỏi |
|---|---|
| Severity | Mức ảnh hưởng theo advisory là gì? |
| Exploitability | Có exploit công khai hoặc dấu hiệu khai thác thực tế không? |
| Reachability | Code bị ảnh hưởng có thể được gọi không? |
| Exposure | Input attacker có thể đi tới đường đó không? |
| Privilege | Package/process có quyền truy cập gì? |
| Asset criticality | Service xử lý dữ liệu hoặc chức năng quan trọng nào? |
| Fix availability | Có bản vá hoặc workaround an toàn không? |
| Blast radius | Bao nhiêu artifact/service bị ảnh hưởng? |

Không đóng finding chỉ vì package được đánh dấu transitive hoặc scanner không tìm thấy call site. Cần lưu evidence, giả định và giới hạn phân tích.

## 27. Khi chưa thể nâng dependency

Có trường hợp chưa thể nâng package vì breaking change, upstream chưa phát hành bản sửa hoặc ứng dụng không tương thích. Khi đó, cần mitigation có thời hạn và kiểm soát rõ.

Các lựa chọn:

- Tắt feature hoặc code path bị ảnh hưởng nếu có thể.
- Chặn input/route cụ thể ở gateway hoặc application.
- Hạn chế network hoặc quyền của process.
- Thêm validation hoặc workaround theo advisory.
- Override sang fixed version đã kiểm tra compatibility.
- Fork và tự duy trì patch khi có năng lực.
- Thay package cha hoặc thư viện tương đương.

Exception cần có:

- Package, version và advisory.
- Ứng dụng/artifact bị ảnh hưởng.
- Lý do chưa thể nâng.
- Mitigation và evidence đã kiểm thử.
- Owner chịu trách nhiệm.
- Ngày hết hạn và lịch review.
- Điều kiện kích hoạt xử lý sớm.

Không dùng exception vô thời hạn. Nếu upstream đã phát hành bản sửa hoặc điều kiện rủi ro thay đổi, cần đánh giá lại.

## 28. Package allowlist, denylist và policy

Policy có thể giới hạn package được sử dụng, registry được tin cậy, version bị cấm hoặc license cần review. Allowlist/denylist cần được thiết kế theo ecosystem và workflow.

### Policy nên xem xét

- Registry và namespace được phép.
- Package bị cấm do compromise hoặc policy nội bộ.
- Version range tối thiểu hoặc phiên bản đã biết có vấn đề.
- Package không có maintainer/source rõ ràng.
- Package có install script trong trust tier nhạy cảm.
- License cần legal review.
- Dependency có vulnerability vượt ngưỡng.
- Package không có integrity/provenance theo yêu cầu release.
- Dependency mới cần owner approval.

### Tránh policy quá cứng

- Allowlist package quá hẹp có thể cản bản vá khẩn cấp.
- Denylist theo tên đơn thuần có thể bỏ sót fork hoặc namespace khác.
- Version policy cần hiểu semantic version và package manager behavior.
- Policy phải áp dụng cả manifest, lockfile, binary và container khi cần.
- Có quy trình exception khẩn cấp với owner và expiry.

Policy-as-code nên chạy trong pull request và release pipeline để phát hiện thay đổi trước khi artifact được phát hành.

## 29. Dependency inventory và data model

Inventory hữu ích cần biểu diễn cả package identity và đường dependency. Chỉ lưu danh sách tên package sẽ khó trả lời package đến từ đâu, ai kéo vào và artifact nào bị ảnh hưởng.

### Trường inventory đề xuất

| Trường | Nội dung |
|---|---|
| Component ID | PURL hoặc định danh package tương đương |
| Name/version | Tên package và version đã resolve |
| Ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo, RubyGems, OS package... |
| Direct/indirect | Dependency trực tiếp hay gián tiếp |
| Dependency path | Chuỗi package cha dẫn tới component |
| Scope | Runtime, build, test, dev, optional hoặc plugin |
| Source | Registry, repository, URL hoặc vendor |
| Digest/integrity | Checksum, signature hoặc artifact digest |
| Supplier/maintainer | Publisher, source owner và trạng thái duy trì |
| License | License expression và review status |
| Vulnerability | Advisory, affected range, fixed version |
| Reachability | Loaded, reachable, exposed và evidence |
| Artifact | Image, binary, package hoặc release chứa component |
| Environment | Development, staging, production |
| Owner | Team chịu trách nhiệm |
| Exception | Reason, mitigation, approver và expiry |
| Evidence | Lockfile, SBOM, scanner result, provenance |

### Nguồn dữ liệu

- Manifest và lockfile.
- Package manager dependency tree.
- Build log và resolved graph.
- SBOM từ artifact.
- Container image và OS package inventory.
- SCA/vulnerability scanner.
- Registry metadata và package provenance.
- Source repository, release tag và maintainer data.
- IaC và pipeline configuration.
- Runtime inventory hoặc software deployment catalog.

Đối chiếu lockfile với artifact thực tế. Một package có thể được tải động, vendored hoặc thêm trong container stage mà lockfile ứng dụng không mô tả.

## 30. Công cụ khám phá dependency graph

Các công cụ package manager có thể hiển thị dependency tree hoặc package được cài. Lệnh cần chạy trong repository và environment được phép, với đúng package manager version.

Ví dụ tham khảo:

~~~~bash
# Node.js / npm
npm ls --all
npm explain PACKAGE_NAME

# Python
python -m pip show PACKAGE_NAME
pipdeptree

# Go modules
go mod graph
go mod why -m MODULE_PATH

# Maven
mvn dependency:tree

# .NET
dotnet list package --include-transitive

# Rust
cargo tree
cargo tree -i CRATE_NAME
~~~~

Các lệnh trên chỉ minh họa cách khám phá. Kết quả phụ thuộc manifest, lockfile, target platform và package manager. Không chạy lệnh cài đặt hoặc cập nhật package trong môi trường production chỉ để lấy dependency tree.

### Kết hợp nhiều nguồn

- Manifest cho biết yêu cầu khai báo.
- Lockfile cho biết graph được khóa.
- Build output cho biết package thực sự được tải trong build.
- SBOM cho biết component được phát hiện trong artifact.
- Runtime telemetry cho biết module nào được nạp hoặc thực thi nếu hệ thống có khả năng quan sát.

Không nguồn nào riêng lẻ bao phủ toàn bộ. Hãy ghi thời điểm, commit, platform và artifact digest để so sánh đúng.

## 31. Controlled validation và kiểm thử

Kiểm thử dependency chỉ thực hiện trên repository, registry, runner và artifact được phê duyệt. Dùng package thử nghiệm vô hại hoặc registry sandbox. Không publish package giả mạo lên public registry, không thử chiếm tài khoản maintainer và không đưa mã độc vào build thật.

Các bước xác minh:

1. Tạo dependency graph từ lockfile và build target được hỗ trợ.
2. So sánh direct dependency với transitive dependency.
3. Xác định package build, runtime, test, optional và plugin.
4. Đối chiếu graph với SBOM của artifact.
5. Xác minh registry/source cho package nội bộ và public.
6. Kiểm tra lockfile có integrity metadata và CI dùng locked/frozen mode.
7. Review package mới, version mới, maintainer change và install script.
8. Kiểm tra SCA/advisory và reachability cho finding quan trọng.
9. Xác minh dependency cache được phân tách và có writer policy.
10. Kiểm tra build không có secret nhạy cảm khi cài package không tin cậy.
11. Verify checksum/signature/provenance khi có.
12. Test upgrade/override trong branch riêng và chạy test phù hợp.
13. Tạo SBOM/provenance mới và kiểm tra artifact digest.
14. Ghi exception có owner, mitigation và expiry nếu chưa thể sửa.

### Tiêu chí hoàn tất

- Dependency graph có thể truy nguyên tới commit và artifact.
- Package direct và indirect được nhận diện.
- Nguồn registry và publisher được xác định.
- Lockfile/resolution được review và tái lập trong CI.
- Build/runtime scope và dependency path được ghi rõ.
- Finding được ưu tiên theo severity, reachability và exposure.
- Update/override có test và evidence.
- SBOM/provenance gắn với artifact digest.
- Exception có owner, mitigation và expiry.

## 32. Lỗi quản lý thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Chỉ scan direct dependency | Bỏ sót package gián tiếp | Scan resolved graph và artifact |
| Không commit hoặc không dùng lockfile | Build nhận graph khác nhau | Lockfile và locked install trong CI |
| Private package có thể fallback sang public registry | Dependency confusion | Namespace và source binding |
| Không review lockfile diff | Package mới đi vào mà không được nhận diện | Review graph change trong pull request |
| Install script chạy với secret | Package độc hại lấy credential | Isolate install và cấp secret sau đó |
| Cache dùng chung giữa project | Cache poisoning và dữ liệu chéo | Cache scope theo project/trust tier |
| Chỉ dựa vào CVSS | Ưu tiên sai theo reachability/exposure | Kết hợp exploitability và context |
| Xóa finding vì package không import trực tiếp | Bỏ qua dynamic load hoặc build-time execution | Kiểm tra scope, reachability và evidence |
| Override không có test | Breaking change hoặc lỗi runtime | Compatibility test và expiry |
| Không inventory package vendored/plugin | Thành phần ngoài lockfile bị bỏ sót | Quét artifact/source và plugin catalog |
| Không tạo SBOM theo artifact | Không biết release chứa package nào | SBOM gắn digest |
| Dùng package abandoned không có kế hoạch | Lỗ hổng không được vá | Owner, fork/replace plan và review |

## 33. Ưu tiên rủi ro

Đánh giá dựa trên package, đường phụ thuộc, cách thực thi, nguồn, quyền và mức ảnh hưởng của artifact.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Transitive package có mã độc chạy trong CI với production secret | Lộ credential hoặc sửa artifact phát hành | Rất cao |
| Package runtime dễ bị khai thác qua input public và chạy trong process có quyền rộng | Thực thi code hoặc truy cập dữ liệu | Rất cao |
| Dependency confusion làm resolver tải package public thay package nội bộ | Chèn mã không được review vào build | Rất cao |
| Package gián tiếp có CVE nghiêm trọng và đường khai thác reachable | Compromise service hoặc dữ liệu | Cao |
| Package build-only có lỗ hổng nhưng chạy trên runner không secret và cô lập | Tác động giới hạn hơn, cần đánh giá exploitability | Trung bình đến cao |
| Package không còn maintainer nhưng không nằm trong production path | Rủi ro vòng đời và khả năng vá | Theo dõi/khắc phục theo kế hoạch |
| Dependency test không có quyền đặc biệt và chỉ dùng trong môi trường cách ly | Phạm vi tác động thấp hơn | Theo dõi |

Không xếp hạng chỉ dựa trên độ sâu graph hoặc số lượng CVE. Cần biết package được thực thi ở đâu, nhận input nào, có quyền gì và artifact nào chứa nó.

## 34. Quản lý thay đổi và vòng đời dependency

Dependency graph thay đổi trong quá trình phát triển, nâng framework, vá CVE, đổi registry hoặc thay toolchain. Mỗi thay đổi cần được review cùng source code và release.

| Giai đoạn | Việc cần làm |
|---|---|
| Đề xuất | Ghi package, version, purpose và owner |
| Resolution | Xác định direct/transitive path, source và lockfile |
| Review | Kiểm tra maintainer, license, script, vulnerability và provenance |
| Test | Chạy compatibility, security và integration test |
| Build | Dùng locked graph, runner phù hợp và secret tối thiểu |
| Release | Tạo SBOM/provenance và gắn artifact digest |
| Vận hành | Theo dõi advisory, maintainer change và runtime exposure |
| Thu hồi | Gỡ package, cập nhật graph và xử lý artifact cũ |

Dependency update bot có thể tạo pull request tự động, nhưng không nên tự động merge mọi update nếu package có quyền cao, thay đổi major version hoặc có script mới. Cần policy theo risk và owner review.

Khi loại bỏ package cha, kiểm tra package gián tiếp có còn được kéo vào bởi dependency khác hay không. Không giả định xóa một dòng manifest sẽ loại bỏ mọi đường phụ thuộc.

## 35. Ví dụ áp dụng: package gián tiếp trong dịch vụ web

Một dịch vụ web khai báo framework và thư viện xác thực là direct dependency. Framework kéo theo router và parser; thư viện xác thực kéo theo crypto provider. Scanner phát hiện parser có advisory nghiêm trọng. Nhóm phát triển ban đầu cho rằng ứng dụng không import parser trực tiếp nên không bị ảnh hưởng.

Nhóm kiểm tra graph và xác định router gọi parser để xử lý path từ request. Endpoint public chuyển URL vào router, vì vậy input của người dùng có thể tới code bị ảnh hưởng. Parser chạy trong process có quyền đọc cấu hình ứng dụng và gọi database.

Nhóm xử lý:

| Thành phần | Trạng thái ban đầu | Hành động |
|---|---|---|
| Framework | Direct dependency | Nâng lên release đã cập nhật parser |
| Router | Transitive dependency | Xác minh graph mới và API compatibility |
| Parser | Transitive, vulnerable | Kiểm tra fixed version và loại khỏi graph cũ |
| Lockfile | Được commit nhưng CI chưa dùng locked mode | Bật locked install và review diff |
| Registry | Public và private dùng chung cấu hình | Ràng buộc namespace nội bộ |
| Build | Cài dependency trong job có token publish | Tách install job khỏi publish job |
| SBOM | Chỉ tạo thủ công theo release | Tạo tự động và gắn artifact digest |

Nhóm nâng framework trong branch riêng, kiểm tra graph sau resolution và xác nhận parser đã chuyển sang fixed version. Họ chạy unit, integration và regression test cho URL/path handling, build lại artifact, scan SBOM mới và xác minh digest trước deploy. Nếu chưa thể nâng ngay, nhóm có thể áp dụng mitigation ở route bị ảnh hưởng, giới hạn exposure và ghi exception có thời hạn.

Ví dụ cho thấy package không cần được import trực tiếp để trở thành đường tấn công. Cần lần theo dependency path, xác định code có thể được gọi từ input nào và quyền của process chứa package đó.

## 36. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số direct và transitive component theo application/artifact.
- Tỷ lệ artifact có SBOM và provenance gắn với digest.
- Tỷ lệ repository có lockfile và locked install trong CI.
- Số package từ registry không nằm trong allowlist.
- Số package mới hoặc source/maintainer change trong mỗi release.
- Số dependency có install/build script.
- Số vulnerability theo severity, reachability và exposure.
- Thời gian từ advisory tới triage và remediation.
- Số override/exception còn hiệu lực và đã quá hạn.
- Số package abandoned hoặc end-of-life.
- Tỷ lệ dependency graph được đối chiếu giữa lockfile và artifact.
- Số cache namespace dùng chung giữa trust tier.
- Số release không có signature/provenance theo policy.

Định nghĩa rõ mẫu số, ecosystem và artifact scope. Số lượng package giảm không nhất thiết đồng nghĩa rủi ro giảm; mục tiêu là biết và kiểm soát các thành phần thực sự có mặt trong sản phẩm.

## 37. Danh sách tự kiểm tra

Trước khi coi transitive dependency đã được quản lý, hãy kiểm tra:

1. Đã thu thập dependency graph đầy đủ từ manifest, lockfile và artifact chưa?
2. Đã phân biệt direct, transitive, runtime, build, test, optional và plugin dependency chưa?
3. Mỗi package có version, ecosystem, source và dependency path rõ ràng không?
4. Lockfile có được review và CI có dùng locked/frozen mode không?
5. Registry, namespace và package source có được ràng buộc để ngăn dependency confusion không?
6. Package mới, maintainer change và release bất thường có được theo dõi không?
7. Install script, build hook và native extension có được xác định và chạy trong runner phù hợp không?
8. Build dependency có được tách khỏi job giữ production secret không?
9. Dependency cache có scope và integrity policy theo project/trust tier không?
10. SCA có bao phủ graph và artifact, đồng thời đánh giá reachability/exposure không?
11. SBOM có ghi direct/transitive component và gắn với artifact digest không?
12. Checksum, signature hoặc provenance có được xác minh khi có không?
13. Package abandoned, vendored, dynamic và platform-specific có trong inventory không?
14. Override, workaround và exception có test, owner và expiry không?
15. Dependency update có được review, test và scan lại trước release không?
16. Có thể xác định nhanh artifact/service nào bị ảnh hưởng khi package có advisory hoặc bị compromise không?

Nếu chưa thể trả lời, hãy ghi rõ package, version, ecosystem, dependency path, source, scope, artifact và người chịu trách nhiệm xác minh. Một transitive-dependency inventory hữu ích phải cho biết package nào đi vào hệ thống qua đường nào, được thực thi ở giai đoạn nào, nhận input và quyền gì, nguồn phát hành có đáng tin hay không, và cách cập nhật hoặc thu hồi package khỏi mọi artifact bị ảnh hưởng.
