# Chuẩn hóa công cụ phát triển và phụ thuộc theo loại dự án

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **chuẩn hóa công cụ và phụ thuộc theo loại dự án** giúp Internal Developer Platform (IDP) rút ngắn thời gian onboarding, giảm sai khác môi trường và hỗ trợ developer tự phục vụ.
2. Phân biệt **toolchain**, **runtime**, **dependency trực tiếp/gián tiếp**, **dịch vụ hỗ trợ phát triển** và **môi trường thực thi**; xác định phần nào cần chuẩn chung và phần nào được tùy biến.
3. Thiết kế một **hợp đồng môi trường phát triển (development environment contract)** cho các project type khác nhau: frontend, API/backend, worker, Python/data và Infrastructure as Code (IaC).
4. Áp dụng nguyên tắc **khóa phiên bản, lockfile, wrapper, image digest, registry đáng tin và khả năng tái tạo** mà không làm cản trở cập nhật bảo mật.
5. So sánh cách phát triển **native local, containerized local và remote workspace**, chọn golden path hợp lý theo điều kiện thiết bị, bảo mật, chi phí và trải nghiệm.
6. Đưa chuẩn công cụ vào template, developer portal, self-service API, CI và policy; kiểm tra drift, đo hiệu quả onboarding và vận hành chuẩn qua vòng đời dự án.

## 1. Vấn đề thực tế: “chạy được trên máy tôi” chưa phải trải nghiệm nền tảng tốt

Một developer mới gia nhập nhóm cần sửa **checkout-api**. Họ tải repository, mở README và phát hiện:

- Đồng nghiệp A dùng Java 17, đồng nghiệp B dùng Java 21; dự án dùng Gradle nhưng không nói rõ phiên bản.
- Nhóm frontend dùng Node.js 20, một công cụ nội bộ vẫn cần Node.js khác; có người dùng npm, người khác dùng pnpm.
- Một backend yêu cầu PostgreSQL và Kafka, nhưng tài liệu chỉ ghi “hãy cài database trên máy” và không có dữ liệu kiểm thử chuẩn.
- CI build thành công trên Linux, trong khi máy mới chạy Windows/WSL hoặc macOS Apple Silicon.
- Nhân viên phải nhờ ba người khác cấp quyền registry, tìm file cấu hình, dựng certificate và sửa từng biến môi trường.

Từng vấn đề nhỏ làm tăng **time to first successful build** và khiến developer mất thời gian sửa môi trường thay vì sửa tính năng. Với 100 service, nếu mỗi team tự đặt một lộ trình khác nhau, nền tảng khó cung cấp hỗ trợ nhất quán.

**Chuẩn hóa không có nghĩa mọi dự án dùng cùng một ngôn ngữ, cùng một IDE hay cùng một container.** Mục tiêu là: với **mỗi loại dự án**, có một bộ lựa chọn được hỗ trợ, manifest có thể kiểm tra, cách khởi tạo lặp lại được, đường nâng cấp và cơ chế ngoại lệ. Developer biết phải làm gì, platform team biết điều gì cần hỗ trợ.

Chủ đề thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun thiết kế **Internal Developer Platform như một sản phẩm nội bộ** cho phép developer tạo service, cấp tài nguyên, triển khai theo **golden path**, sử dụng service catalog, template, self-service API, chính sách bảo vệ và chỉ số trải nghiệm. Chuẩn công cụ phát triển là một phần quan trọng của lời hứa sản phẩm đó: **từ lúc chọn template tới lúc chạy, kiểm thử và deploy, các bước phải rõ ràng và kiểm chứng được**.

## 2. Những thành phần nào cần chuẩn hóa?

Trước hết phải tách các lớp trong môi trường phát triển.

| Lớp | Ví dụ | Vai trò | Lỗi thường gặp khi thiếu chuẩn |
|---|---|---|---|
| **Ngôn ngữ và runtime** | Node.js, JDK, Python, Go | Biên dịch hoặc chạy ứng dụng | Sai cú pháp/ABI hoặc không tương thích phiên bản |
| **Build tool/package manager** | Gradle, Maven, pnpm, npm, uv, pip, Go toolchain | Cài phụ thuộc, build, test, đóng gói | Máy cài phiên bản khác, kết quả giải dependency khác |
| **Framework và thư viện trực tiếp** | Spring Boot, Express, FastAPI, React | API và hành vi của code | Major version khác, cấu hình/kiểm thử không tương thích |
| **Phụ thuộc gián tiếp** | Thư viện do dependency kéo theo | Phần lớn dependency tree | Tái giải dependency, lỗi CVE hoặc thay đổi bất ngờ |
| **Công cụ chất lượng** | Formatter, linter, type checker, test runner, scanner | Tạo tiêu chuẩn trước khi merge | “CI đỏ, local xanh” vì lint/test khác |
| **Công cụ hạ tầng phát triển** | Container engine, local database, emulator, mock server | Chạy thử tích hợp mà không cần production | Phải tự dựng dịch vụ hoặc dùng chung môi trường không ổn định |
| **IDE/editor integration** | VS Code extensions, IntelliJ settings, EditorConfig | Hỗ trợ thao tác thường ngày | Định dạng không nhất quán, setup khó tái tạo |
| **Developer workflow** | make targets, scripts, task runner, dev CLI | Khởi tạo, chạy test, reset dữ liệu | Mỗi repo dùng tên lệnh khác nhau |
| **Quyền và network** | Registry, proxy, certificate, SSO, secret broker | Cho phép truy cập phụ thuộc cần thiết | Onboarding bị chặn, workaround không an toàn |
| **CI/container image** | Build image, toolchain image, test runner | Xác minh trong môi trường có kiểm soát | Không tái hiện được lỗi local/CI |

### 2.1. Dependency không chỉ là thư viện trong file manifest

Một API có thể **build** được nhưng không **chạy thử tích hợp** được khi thiếu database, queue hoặc auth emulator. Phải phân loại:

1. **Build-time dependencies:** compiler, package manager, code generator, build plugins.
2. **Application dependencies:** framework và thư viện runtime hoặc compile-time.
3. **Development-only dependencies:** linter, test runner, hot reload, formatter.
4. **Service dependencies:** PostgreSQL, Redis, Kafka, identity emulator, service mock.
5. **Platform dependencies:** container runtime, artifact registry, SSO, VPN hoặc network egress.

Các nhóm có vòng đời và yêu cầu bảo mật khác nhau. Không đẩy thông tin bí mật môi trường production vào file cấu hình phát triển chỉ để “setup nhanh”.

### 2.2. “Chuẩn hóa theo project type” nghĩa là gì?

**Project type** là một cách phân nhóm theo nhu cầu build, test và chạy, không chỉ theo ngôn ngữ. Ví dụ **Java REST API** và **Java batch worker** có JDK giống nhau nhưng khác service dependencies, health check và công cụ debug. Một **TypeScript frontend** khác một **Node.js API** ở browser tooling, build target và cách mock backend.

Một bộ loại khởi đầu có thể là:

| Project type | Toolchain gợi ý | Phụ thuộc thử nghiệm phổ biến | Golden path đầu tiên |
|---|---|---|---|
| **Frontend web** | Node.js LTS được hỗ trợ, một package manager/lockfile, TypeScript, formatter/linter | Mock API, local proxy, test browser | `dev`, `test`, `build` |
| **Node.js API** | Node.js LTS, package manager thống nhất, TypeScript nếu áp dụng | Database/cache, OpenAPI, test runner | `dev`, `test`, `test:integration` |
| **Java backend** | JDK được hỗ trợ, Gradle/Maven wrapper, test plugins | PostgreSQL, messaging, test containers | `run`, `test`, `integrationTest` |
| **Python API/data** | Python version, environment/lock manager, formatter/test/type checker | DB, object-store emulator hoặc dữ liệu mẫu | `sync`, `run`, `test` |
| **Go service/worker** | Go toolchain, go.mod/go.sum, formatter/static analysis | Queue, DB, fake gRPC/HTTP | `run`, `test`, `build` |
| **IaC/platform module** | Terraform/OpenTofu version, provider lock, policy/lint | Cloud test account, mock/plan | `fmt`, `validate`, `plan` |
| **Data pipeline/ML** | Python/Java/SQL tùy tổ chức, pinned package/env, dữ liệu kiểm thử | Dataset fixture, object store, compute profile | `validate`, `unit-test`, `local-run` |

Tên lệnh trong bảng là **hợp đồng trải nghiệm đề xuất**, không phải lệnh mặc định của mọi toolchain. Tổ chức có thể chọn một tập nhỏ phù hợp stack đang vận hành, rồi mở rộng theo mức độ sử dụng thực tế.

## 3. Các mức chuẩn hóa: cái gì bắt buộc, cái gì được chọn?

Một sai lầm là đồng nhất “golden path” với “cấm mọi cách khác”. Kết quả có thể là developer bỏ qua nền tảng vì dự án có nhu cầu khác thường. Nên dùng các mức:

| Mức | Nội dung | Ai quyết định | Ví dụ |
|---|---|---|---|
| **Security baseline** | Quy tắc không được bỏ qua, trừ ngoại lệ được duyệt | Security/platform | Không commit secret, registry được phép, kiểm tra lỗ hổng |
| **Supported runtime matrix** | Những runtime/tool version được nền tảng hỗ trợ | Platform + domain tech leads | Node.js LTS A/B, JDK version X/Y |
| **Golden path per project type** | Cấu hình mặc định và đường nâng cấp | Platform product team | Template Java API + wrapper + test |
| **Project-specific extensions** | Plugin, thư viện, service mock riêng | Service owner trong giới hạn policy | PostgreSQL và Kafka cho checkout |
| **Managed exception** | Stack ngoài danh mục hoặc version đặc biệt | Owner + platform/security | Compiler cũ để duy trì sản phẩm legacy |

**Chuẩn tốt phải có đường ngoại lệ rõ và có hạn**, không khuyến khích “fork template rồi tự chịu mọi thứ” vô thời hạn. Khi nhiều nhóm lặp lại cùng ngoại lệ, đó là tín hiệu platform team nên hỗ trợ thêm project type hoặc thay baseline.

### 3.1. Không thiết kế tiêu chuẩn từ danh sách công cụ trước

Bắt đầu từ nhiệm vụ của developer:

- Sau khi clone, làm sao chạy test đầu tiên?
- Muốn đổi API contract cần công cụ gì?
- Có thể tạo dữ liệu mẫu, bật debugger và chạy service offline đến mức nào?
- Khi lỗi xảy ra, ai chịu trách nhiệm toolchain và ai chịu trách nhiệm logic dự án?
- Nâng cấp toolchain có cần sửa 50 repository bằng tay không?

Sau đó mới chọn công cụ và phương thức cài đặt. Một bản chuẩn chỉ ghi “dùng Docker, Java, Node” nhưng không mô tả cách vào ngày làm việc đầu tiên sẽ khó đạt mục tiêu sản phẩm.

## 4. Development environment contract: bản giao kèo giữa project và nền tảng

Mỗi project type nên có một **hợp đồng rõ đầu vào, đầu ra, giới hạn và phương thức kiểm chứng**. Những trường cốt lõi:

| Trường hợp đồng | Câu hỏi phải trả lời |
|---|---|
| **Template/profile ID** | Đây là Java API, Node API, frontend hay IaC project type nào? |
| **Runtime/tool versions** | Phiên bản nào được hỗ trợ, cài ở đâu, cách xác minh? |
| **Dependency sources** | Registry nào được tin cậy, lockfile ở đâu, cách cập nhật? |
| **Bootstrap command** | Bước chuẩn để tạo môi trường lần đầu là gì? |
| **Run/test/build commands** | Lệnh ổn định developer và CI cùng dùng là gì? |
| **Local services** | Database, queue, mock cần chạy ra sao, phiên bản nào, dữ liệu mẫu gì? |
| **Secrets/credentials** | Nhận token qua SSO/secret broker bằng phương thức nào? |
| **Configuration schema** | Các biến môi trường bắt buộc, optional và giá trị local an toàn? |
| **Resource requirements** | CPU/RAM/disk, kiến trúc chip và yêu cầu network? |
| **Supported host matrix** | Linux, macOS, Windows/WSL, ARM64/x86_64 có được hỗ trợ? |
| **Validation** | Smoke test nào xác nhận setup đã hoàn tất? |
| **Owner and support** | Ai duy trì template, ai sửa lỗi setup, thời hạn hỗ trợ? |
| **Upgrade path** | Cách tăng major/minor version và xử lý project cũ? |

### 4.1. Ví dụ manifest profile ở tầng IDP

Một platform team có thể quản lý **profile tùy biến** trong catalog hoặc Git registry. Ví dụ YAML dưới đây **không phải schema chuẩn của Backstage hay Dev Container**:

~~~yaml
apiVersion: platform.example/v1
kind: DevelopmentEnvironmentProfile
metadata:
  name: node-api
  version: "2026.12"
spec:
  description: Golden path cho TypeScript REST API
  runtime:
    name: node
    versionChannel: "organization-approved-lts"
  packageManager:
    name: pnpm
    versionSource: package-json-packageManager
    requireLockfile: true
  commands:
    setup: "pnpm install --frozen-lockfile"
    run: "pnpm dev"
    unitTest: "pnpm test"
    build: "pnpm build"
  services:
    - name: postgres
      purpose: integration-testing
  security:
    allowedRegistriesOnly: true
    secretsFromBroker: true
  support:
    team: platform-developer-experience
    docsUrl: "https://example.org/platform/node-api"
~~~

Nội dung minh họa quan trọng hơn tên file: project khai báo **nó chọn profile nào**, còn profile chỉ ra chuẩn bắt buộc và công cụ nền tảng sẽ kiểm tra. Nếu không dùng một registry profile riêng, có thể bắt đầu bằng template repository, scripts, tài liệu, CI policy và service catalog metadata.

### 4.2. Tránh hai nguồn sự thật cho phiên bản

Nếu template ghi Node 20, file `package.json` ghi Node 22, devcontainer cài Node 18 và CI dùng image Node khác, không có một chuẩn có thể tin. Cần xác định:

- Runtime version lấy từ file nào, ví dụ `mise.toml`, `.node-version`, `.nvmrc`, `gradle.properties` hoặc một profile registry?
- CI và devcontainer đọc được từ cùng nguồn hay được **kiểm tra khớp**?
- Khi profile thay đổi, repository có **được nâng cấp tự động** hay phải mở pull request để review?

Đừng tuyên bố “single source of truth” chỉ bằng cách viết cùng một version ở bốn file. Nếu phải copy giá trị vì giới hạn tool, hãy tạo một **bài kiểm tra consistency** để phát hiện drift.

## 5. Reproducibility: quản lý phiên bản và dependency graph

**Khả năng tái tạo (reproducibility)** ở mức thực dụng là: với cùng source revision, lockfiles và môi trường chuẩn được hỗ trợ, developer và CI có thể dựng được một bộ phụ thuộc và kết quả kiểm thử tương đương trong giới hạn đã công bố.

Điều đó không đồng nghĩa byte-for-byte identical ở mọi hệ điều hành, chip, thời điểm hoặc dữ liệu ngoài. Cần định nghĩa **mức tái tạo mong muốn**, ví dụ “install cùng phiên bản dependency, unit test đạt, build chạy được trên Linux x86_64 và ARM64”.

### 5.1. Pin version khác với khóa phiên bản hiệu quả

| Cơ chế | Nó kiểm soát gì? | Giới hạn |
|---|---|---|
| **Runtime version** | Node/JDK/Python/Go nào được sử dụng | Không khóa dependency gián tiếp |
| **Build tool wrapper** | Dùng đúng Gradle/Maven wrapper hoặc tool bootstrap được duyệt | Cần phân phối wrapper an toàn, runtime vẫn phải tương thích |
| **Dependency manifest** | Khai báo phụ thuộc trực tiếp và constraint | Có thể cho phép nhiều phiên bản hợp lệ |
| **Lockfile** | Ghi dependency đã resolve, thường gồm dependency gián tiếp/checksum | Phụ thuộc cơ chế package manager, platform và registry |
| **Container image tag** | Tên một bản image hoặc channel | Tag có thể mutable, không đảm bảo byte cố định |
| **Container digest** | Định danh nội dung image cụ thể | Phải lưu ý architecture/platform, chu kỳ cập nhật |
| **Artifact checksum/signature** | Kiểm tra tính toàn vẹn và nguồn provenance | Không tự chứng minh code không có lỗ hổng |

Một file `package.json` với range **^x.y.z** không tự khóa toàn bộ cây thư viện. Trong Node.js, lockfile và lệnh cài theo lock mới đóng vai trò quan trọng. Trong Java, wrapper kiểm soát phiên bản Gradle, còn **dependency locking** cần được cấu hình riêng nếu muốn cố định các dependency giải ra. Với Python, pin trực tiếp trong `requirements.txt` chưa chắc đủ nếu thiếu khóa dependency gián tiếp.

### 5.2. Khóa có chủ đích và cập nhật có kỷ luật

**Pin mọi thứ rồi không bao giờ nâng cấp** không phải cách an toàn: công cụ và thư viện cũ có thể chứa CVE hoặc hết hỗ trợ. Cách vận hành nên gồm:

1. Chọn các **supported version channels** do platform team công bố.
2. Tạo lockfile/checksum và commit theo quy ước của stack.
3. Kiểm tra integrity, nguồn package/registry và dependency graph.
4. Tự động mở pull request cập nhật định kỳ, phân biệt patch/minor/major.
5. Chạy test, SAST/SCA phù hợp và kiểm thử tương thích.
6. Review, rollout và có đường rollback nếu cần.
7. Theo dõi ngoại lệ version cũ với owner và ngày hết hạn.

Một thư viện có advisory không tự động đồng nghĩa mọi consumer đều có khả năng bị khai thác; nhưng không được bỏ qua tín hiệu. Chính sách xử lý nên xét mức độ nghiêm trọng, độ phơi nhiễm, môi trường và khả năng cập nhật.

### 5.3. Xử lý registry và chuỗi cung ứng

Package manager lấy phụ thuộc từ registry; container engine lấy image từ registry. Đối với doanh nghiệp:

- Chọn registry được phép, mirror/cache khi phù hợp và kiểm soát egress.
- Hạn chế phụ thuộc trực tiếp vào nguồn không được quản trị, script tải binary qua mạng không có checksum hoặc thực thi mã tải động.
- Không ghi credential registry vào repository.
- Sử dụng **least privilege** cho token; rotate và audit.
- Kiểm tra package integrity, dependency vulnerability và provenance/signature nơi khả thi.
- Tạo SBOM/attestation cho artifact phát hành theo policy; SBOM là **danh sách thành phần**, không phải bằng chứng artifact an toàn tuyệt đối.

Một developer environment được tái tạo tốt giúp debug, nhưng chỉ là **một phần** của an toàn supply chain. Build production còn cần kiểm soát riêng về CI runner, ký artifact, quyền deploy và các bước policy.

## 6. Ba mô hình môi trường phát triển phổ biến

### 6.1. Native local development

Developer cài toolchain trực tiếp vào host qua version manager hoặc package manager. Ưu điểm: hiệu năng, debugger tích hợp, đơn giản với project nhỏ. Hạn chế: xung đột giữa các project, phụ thuộc OS, native libraries, certificate hoặc shell.

Phù hợp khi runtime được hỗ trợ tốt trên máy, đội có ít native dependencies và cần workflow local nhẹ. Để chuẩn hóa, dùng version manager và wrapper, không yêu cầu cài compiler “mới nhất”.

### 6.2. Containerized local development

Toolchain nằm trong container; host cần container engine/IDE hoặc CLI phù hợp. Ví dụ **Dev Containers** có thể mô tả environment bằng `.devcontainer/devcontainer.json`, hoặc project cung cấp image chạy công cụ và dịch vụ tích hợp qua Compose.

Ưu điểm: giảm sai khác host, dễ đóng gói OS libraries và setup, hỗ trợ nhiều project type. Hạn chế: tài nguyên máy, bind mount/UID permission, file watcher, performance filesystem trên Windows/macOS, GPU và hỗ trợ ARM64.

**Không phải cứ có Dockerfile thì local đã giống production.** Dev image có debugger, compiler và tiện ích không cần trong runtime image; production có thể chạy ở architecture, permission và mạng khác. Nên dùng cấu hình test/build chung ở điểm cần nhất, không ép mọi lớp trùng nhau.

### 6.3. Remote/cloud development workspace

Môi trường nằm trên máy/cluster từ xa, truy cập qua IDE remote, browser hoặc SSH được cấp phép. Ưu điểm: kiểm soát toolchain, cấp cấu hình máy mạnh hơn, giảm việc thiết lập host và hỗ trợ thiết bị giới hạn. Hạn chế: chi phí compute/storage, latency, offline không khả thi, quản lý secrets, data residency, quyền truy cập và vòng đời workspace.

Remote workspace chỉ thực sự self-service khi có **create/suspend/resume/delete**, timeout/TTL, quota, cleanup tài nguyên và trạng thái rõ. Một workspace bỏ quên có thể vừa tốn tiền vừa tạo bề mặt tấn công.

### 6.4. Bảng lựa chọn

| Tiêu chí | Native local | Container local | Remote workspace |
|---|---|---|---|
| Cách cô lập toolchain | Version manager/virtualenv | Image/container | Image/VM/workspace từ xa |
| Khởi tạo lần đầu | Phụ thuộc máy | Kéo image/build | Provision + kết nối |
| Offline | Có thể tốt nếu đã cache | Có thể nếu image/deps đã có | Thường không |
| Máy yếu | Có thể tốt với stack nhẹ | Hạn chế RAM/CPU | Thường phù hợp hơn nếu đường truyền ổn |
| Dữ liệu nội bộ nhạy cảm | Cần bảo vệ endpoint | Cần bảo vệ host/volume | Có thể kiểm soát tập trung, cần data policy |
| Hỗ trợ OS | Tùy toolchain | Phần lớn host nhưng vẫn có khác biệt | Tập trung server, IDE client vẫn có yêu cầu |
| Chi phí nền tảng | Hỗ trợ máy người dùng | Hỗ trợ images/cache | Compute, storage, network, vận hành |
| Debug/performance | Tốt với stack đơn giản | Phụ thuộc mount/network | Phụ thuộc latency và tooling |

Nên cung cấp **một đường mặc định được hỗ trợ** và nêu rõ những biến thể có support. Không nên triển khai cả ba ngay cho mọi team khi chỉ một mô hình đáp ứng đa số nhu cầu.

## 7. Template/golden path kết nối chuẩn công cụ với hành trình tạo dự án

~~~mermaid
flowchart LR
    D["Developer chọn project type"] --> T["IDP Template / Golden Path"]
    P["Version policy & supported toolchains"] --> T
    T --> R["Repository + Manifest + Lockfile + Tool configs"]
    R --> C["Dev environment / Bootstrap"]
    R --> CI["CI build/test/security checks"]
    C --> S["Local smoke test / Dev feedback"]
    CI --> Q["Quality gate & Artifact"]
    T --> CAT["Service catalog / Owner / Docs"]
    Q --> DEP["Deploy workflow được cấp phép"]
    DEP --> CAT
    S --> F["Phản hồi developer / DX metrics"]
    F --> P
~~~

Một golden path hữu ích không kết thúc khi template tạo xong code. Nó cần:

- Chọn project type phù hợp, xác minh owner/system.
- Tạo **manifest phiên bản**, lockfile và cách cài công cụ.
- Cung cấp scripts/CLI nhất quán cho setup, run, test, lint, build, cleanup.
- Tích hợp environment local hoặc remote được hỗ trợ.
- Tạo CI chạy cùng hợp đồng toolchain và dependency.
- Liên kết service catalog để developer tìm README, owner, docs, pipeline và chính sách.
- Đưa ra cách tạo/cấp database, queue, secret development theo self-service API có quyền.
- Có lộ trình nâng cấp template/version không làm hỏng project đang vận hành.

### 7.1. Tối thiểu các lệnh chung

Một quy ước có thể sử dụng Makefile, task runner hoặc script riêng; điều quan trọng là **tên và hành vi được công bố trong template**:

~~~text
dev setup      - chuẩn bị công cụ và phụ thuộc, idempotent
dev doctor     - kiểm tra runtime, package manager, quyền, cổng, secrets
dev run        - khởi chạy ứng dụng trong chế độ development
dev test       - chạy unit tests
dev test-int   - chạy integration tests có dịch vụ hỗ trợ
dev lint       - định dạng/kiểm tra static
dev build      - tạo artifact hoặc bundle kiểm thử
dev reset      - reset môi trường local theo scope được cho phép
dev help       - hướng dẫn và liên kết hỗ trợ
~~~

Đây là **CLI đề xuất của IDP**, không phải lệnh tự có sẵn trong hệ điều hành. Nếu tổ chức chọn `make setup`, `just setup` hay `task setup` thay vì `dev setup`, cần nêu rõ trong docs. Một lệnh reset phải yêu cầu xác nhận và chỉ tác động tới tài nguyên local/sandbox được định danh, không được chạm production.

## 8. Ví dụ A: TypeScript/Node.js API

Giả sử IDP có project type **node-api** dùng TypeScript, pnpm, PostgreSQL local và test runner. Ta cần kiểm soát phiên bản Node.js, package manager, dependency và lệnh chạy.

### 8.1. Package manifest và lockfile

Một ví dụ `package.json` rút gọn:

~~~json
{
  "name": "checkout-api",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "packageManager": "pnpm@9.15.4",
  "engines": {
    "node": ">=20 <23"
  },
  "scripts": {
    "dev": "tsx watch src/main.ts",
    "test": "vitest run",
    "lint": "eslint .",
    "build": "tsc -p tsconfig.json"
  },
  "dependencies": {
    "fastify": "5.2.0"
  },
  "devDependencies": {
    "@types/node": "22.10.2",
    "eslint": "9.17.0",
    "tsx": "4.19.2",
    "typescript": "5.7.2",
    "vitest": "2.1.8"
  }
}
~~~

**Các số phiên bản chỉ minh họa**, không phải tuyên bố chúng đang được hỗ trợ hoặc an toàn ở thời điểm triển khai. Cần lựa chọn theo supported runtime matrix đã được tổ chức xác minh; ví dụ phụ thuộc có thể có peer dependency cần kiểm tra.

Repository nên commit `pnpm-lock.yaml`, và cài bằng chế độ dùng lock:

~~~bash
# Khi đã cài đúng Node.js và package manager theo project policy
corepack enable
pnpm install --frozen-lockfile
pnpm test
pnpm build
~~~

Corepack có mức hỗ trợ/cài đặt khác nhau theo bản Node và cách phân phối; IDP phải công bố bootstrap path thực tế, không giả định mọi máy đã có Corepack. Nếu team dùng npm, lệnh chuẩn có thể là `npm ci` cùng `package-lock.json`; không nên trộn nhiều lockfile trong một project.

### 8.2. Đặt runtime version rõ ràng

Trong ví dụ, `engines.node` là **range tương thích**, không bắt buộc cài đúng một phiên bản Node cụ thể. Để giảm drift, team có thể dùng một file version manager (như `.node-version` hoặc `.nvmrc`) hoặc một manifest toolchain được CI/devcontainer kiểm tra. Với môi trường chứa binary native, major/minor/patch và architecture có thể ảnh hưởng kết quả.

Nếu developer dùng version manager khác nhau, không cần buộc họ dùng cùng CLI quản lý phiên bản, nhưng phải **cùng runtime version được chấp nhận**, cùng lockfile và cùng cách xác minh.

### 8.3. Dev Container minh họa

Một cấu hình `.devcontainer/devcontainer.json` có thể viết:

~~~json
{
  "name": "checkout-api-dev",
  "image": "mcr.microsoft.com/devcontainers/typescript-node:1-22-bookworm",
  "workspaceFolder": "/workspaces/checkout-api",
  "postCreateCommand": "corepack enable && pnpm install --frozen-lockfile",
  "forwardPorts": [3000],
  "customizations": {
    "vscode": {
      "extensions": [
        "dbaeumer.vscode-eslint"
      ]
    }
  }
}
~~~

Đây là **mẫu tham khảo**, chỉ dùng sau khi kiểm tra image có thật, phiên bản Node/pnpm khớp manifest và chính sách registry. Nếu dùng image tag có thể thay đổi, môi trường sản xuất của IDP nên cân nhắc **pin digest** và cập nhật qua PR/automation. Với workspace monorepo, `workspaceFolder` và folder mount thực tế phải được kiểm tra lại; không sao chép ví dụ mà bỏ qua đường dẫn repository.

**Quy tắc quan trọng:** lệnh `postCreateCommand` chỉ nên thực hiện việc an toàn và có thể chạy lại; không tự truy cập production, ghi secret vào file hoặc xóa volume dữ liệu.

## 9. Ví dụ B: Java backend với Gradle

Một golden path **java-api** có thể chọn một JDK version được hỗ trợ, dùng **Gradle Wrapper**, dependency versions được kiểm soát và môi trường kiểm thử database có tính cô lập.

### 9.1. Java toolchain và build tool

Ví dụ `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}

tasks.test {
    useJUnitPlatform()
}

dependencyLocking {
    lockAllConfigurations()
}
~~~

Số phiên bản thư viện chỉ dùng minh họa, cần xác minh theo registry và chính sách tổ chức. `languageVersion=21` yêu cầu compilation toolchain Java 21, nhưng **Gradle daemon còn phải chạy trên JVM tương thích với bản Gradle đang dùng**. Toolchain tự tải JDK hay chỉ phát hiện JDK cài sẵn phụ thuộc cấu hình Gradle/toolchain resolver và policy máy.

Repository cần commit **Gradle Wrapper** (script, properties và wrapper JAR đã xác minh) để developer không phải cài Gradle phiên bản tùy ý. Dependency locking cần được **tạo, commit và duy trì lock state** phù hợp; chỉ thêm cấu hình `dependencyLocking` không tự làm toàn bộ dependency graph đã bị khóa.

### 9.2. Lệnh chuẩn có thể là

~~~bash
# Linux/macOS, sau khi script có quyền thực thi
./gradlew test
./gradlew build

# Ví dụ tạo/cập nhật lock state khi được phép cập nhật phụ thuộc
./gradlew dependencies --write-locks
~~~

Trên Windows thường dùng `gradlew.bat`; tài liệu hỗ trợ không nên giả định mọi developer chạy Bash. Với Maven, nguyên tắc tương tự là quản lý Maven Wrapper, phiên bản plugin và dependency resolution theo chính sách, không nhất thiết ép chuyển sang Gradle.

### 9.3. Test môi trường DB

Nếu dùng Testcontainers hoặc containerized integration tests, điều kiện tiên quyết có thể là container runtime tương thích. CI cũng phải hỗ trợ phương thức chạy test, cấu hình quyền tối thiểu và tài nguyên đủ; không nhúng Docker socket hoặc cấp quyền đặc biệt rộng nếu có phương án an toàn hơn. Nếu doanh nghiệp không cho phép chạy container trên laptop, cần test DB sandbox/remote được quản lý với isolation và data fixture phù hợp.

## 10. Ví dụ C: Python API/data worker

Python dễ gặp tình trạng khác nhau giữa **Python interpreter**, virtual environment, package resolution và native wheels theo hệ điều hành.

### 10.1. Khai báo phiên bản và phụ thuộc

Ví dụ `pyproject.toml` cho một FastAPI service dùng một tool quản lý environment/lock được tổ chức chọn:

~~~toml
[project]
name = "reporting-api"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = [
  "fastapi==0.115.6",
  "uvicorn==0.34.0"
]

[dependency-groups]
dev = [
  "pytest==8.3.4",
  "ruff==0.8.4"
]
~~~

Các phiên bản là **ví dụ minh họa**, không phải lựa chọn cập nhật hoặc khuyến nghị bảo mật. Khi dùng **uv** với dự án phù hợp, có thể tạo `uv.lock` đã review rồi sử dụng:

~~~bash
# Giả định uv và Python đã được cài theo profile được hỗ trợ
uv sync --frozen
uv run pytest
uv run ruff check .
~~~

`--frozen` giả định lockfile đã có và việc cài đặt thực tế cần phù hợp phiên bản tool. Nếu project dùng Poetry, pip-tools hoặc pip với requirements khóa, IDP cần chọn **một workflow chính thức theo loại dự án**, không trộn lockfile và môi trường của nhiều package manager trong cùng repo.

### 10.2. Data/ML có thêm ranh giới cần kiểm soát

- Mô hình và dataset có thể quá lớn để commit vào Git; dùng **versioned dataset/artifact store** cùng quyền truy cập.
- GPU/CUDA, native libraries, OS ABI và architecture có thể quyết định một lockfile có đủ để tái tạo hay không.
- Không dùng dữ liệu production có định danh cá nhân làm fixture local.
- Cần profile compute riêng cho data science/ML, không biến một image Python chung thành container khổng lồ chứa mọi thư viện.
- Mẫu dữ liệu kiểm thử cần đủ đại diện nhưng đã được tổng hợp/ẩn danh theo policy.

## 11. Ví dụ D: Go service và Infrastructure as Code

### 11.1. Go

Go quản lý dependency module qua `go.mod` và `go.sum`. Có thể dùng `go`/ `toolchain` directive khi phiên bản Go và cơ chế tải toolchain của tổ chức cho phép.

~~~go
module example.org/checkout-worker

go 1.23
~~~

Trong ví dụ này, `go 1.23` là yêu cầu về ngữ nghĩa/phiên bản Go tối thiểu ở mức module chứ không phải một cơ chế pin đầy đủ mọi bản vá runtime. Với policy không cho tải toolchain tự động, cần cấu hình môi trường và nguồn phân phối tương ứng. Repository commit `go.mod`, `go.sum`; CI chạy `go mod download`, `go test ./...` và `go build ./...` trong toolchain được chấp thuận.

### 11.2. Terraform/OpenTofu

Project type IaC có nhu cầu rất khác ứng dụng:

- Cần quản lý **CLI version**, **provider versions** và **provider lockfile**.
- Phải phân biệt `validate`/`plan` với `apply`; quyền apply production cần policy riêng.
- State backend, cloud credentials và secret không thuộc repo phát triển hoặc image công khai.
- `terraform plan` có thể truy cập cloud API, chịu ảnh hưởng tài nguyên hiện tại; vì thế **không hoàn toàn tái tạo như unit test thuần túy**.

Ví dụ HCL:

~~~hcl
terraform {
  required_version = "~> 1.9.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Đây là constraint minh họa, không phải phiên bản tối ưu cho triển khai mới. Với Terraform, commit `.terraform.lock.hcl` theo chính sách và dùng `terraform init -lockfile=readonly` trong CI kiểm tra lock. OpenTofu có hệ sinh thái và yêu cầu tương thích riêng; không giả định thay CLI là mọi module/provider đều tự hoạt động giống nhau.

Khi dùng multi-platform, phải đảm bảo lockfile chứa checksum phù hợp với các platform được hỗ trợ và provider binary lấy từ nguồn tin cậy. Việc cập nhật provider lock nên là thay đổi có review, không tự nâng major trong pipeline production.

## 12. Local services: database, queue và mock server có chuẩn

Một môi trường phát triển thực tế cần cả app và **các dịch vụ phụ thuộc ở chế độ an toàn**. Không phải lúc nào developer cũng cần Kubernetes cluster riêng; thường có thể dùng container hoặc emulator để chạy phần được kiểm thử.

### 12.1. Compose cho PostgreSQL local

Ví dụ `compose.dev.yaml`:

~~~yaml
services:
  postgres:
    image: postgres:16.6
    environment:
      POSTGRES_DB: app_local
      POSTGRES_USER: app_local
      POSTGRES_PASSWORD: local-only-example
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - pg_dev_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_local -d app_local"]
      interval: 5s
      timeout: 3s
      retries: 12

volumes:
  pg_dev_data:
~~~

Đây chỉ là ví dụ **development-only**: mật khẩu có thể nhìn thấy trong repo và không bao giờ được dùng cho production, staging dùng chung hoặc dữ liệu thật. Image tag cần được kiểm tra sự tồn tại và chính sách cập nhật; nếu cần tái tạo chính xác, có thể pin digest qua workflow riêng. Không expose database trên mọi interface khi chỉ cần kết nối từ host local.

Lệnh minh họa:

~~~bash
docker compose -f compose.dev.yaml up -d
docker compose -f compose.dev.yaml ps
docker compose -f compose.dev.yaml down
~~~

Lệnh `down` không xóa named volume theo mặc định; nếu muốn xóa dữ liệu local cần thao tác riêng và cảnh báo rõ. **Không đưa `down -v` vào lệnh reset mặc định** mà không xác nhận scope và nguy cơ mất dữ liệu.

### 12.2. Chọn mức phụ thuộc cho từng loại test

| Loại test | Cách cấp dependency phù hợp | Lưu ý |
|---|---|---|
| Unit | Mock/fake trong process, không cần mạng | Nhanh và ổn định, không thay thế integration |
| Component/API | Mock contract hoặc database test cô lập | Kiểm tra schema, migration và tương thích |
| Integration | Container/test environment được chuẩn hóa | Dữ liệu fixture, cleanup, tài nguyên CI |
| End-to-end | Môi trường ephemeral hoặc staging được quản lý | Tài nguyên, dữ liệu, quyền và độ ổn định |
| Performance | Môi trường chuyên dụng đủ gần điều kiện thực | Không lấy laptop làm benchmark production |

**Không dùng chung một database phát triển cho tất cả developer** nếu việc sửa schema, reset test data hoặc truy cập dữ liệu có thể ảnh hưởng nhau. Khi dùng shared services, cần namespace/tenant, credential và dữ liệu tách biệt cùng quota và cleanup.

### 12.3. Secret và cấu hình local

Nên commit `.env.example` chỉ chứa **tên biến và giá trị không nhạy cảm**:

~~~dotenv
APP_PORT=3000
DATABASE_HOST=127.0.0.1
DATABASE_PORT=55432
DATABASE_NAME=app_local
DATABASE_USER=app_local
DATABASE_PASSWORD=SET_LOCALLY_FOR_DEVELOPMENT_ONLY
LOG_LEVEL=debug
~~~

Không commit `.env` chứa credential thật. Với sandbox nội bộ, sử dụng SSO hoặc secret broker phát **credential ngắn hạn theo scope**; tài liệu phải chỉ ra cách lấy, revoke và báo lỗi access. Biến môi trường phát triển không được tự có quyền production.

## 13. Khả năng tương thích: hệ điều hành, architecture và network

Một profile được công bố “developer-ready” phải chỉ rõ **hệ nền hỗ trợ**. Chỉ kiểm tra Linux CI runner không chứng minh setup hoạt động trên Windows/WSL hoặc macOS ARM.

### 13.1. Ma trận hỗ trợ ví dụ

| Trường hợp | Mức hỗ trợ có thể công bố | Kiểm tra thiết yếu |
|---|---|---|
| Linux x86_64 | Supported | Bootstrap, build, unit/integration test |
| macOS ARM64 | Supported nếu toolchain/image đủ architecture | Native package, image manifest, file watcher, DB |
| Windows + WSL2 | Supported với đường dẫn qua WSL | File permissions, line ending, container runtime, DNS |
| Windows native | Best effort hoặc unsupported theo stack | Script shell, symlink, native toolchain |
| Remote Linux workspace | Supported cho stack có tài nguyên nặng | SSO, workspace TTL, network, persistence |
| Offline | Limited support | Cached image/deps, tài liệu và fixture có sẵn |

Đây là **ví dụ ma trận**, không phải cam kết khả năng thực tế của mọi công cụ. Platform team phải tự thử trên bộ thiết bị thuộc phạm vi tổ chức.

### 13.2. Các nguồn drift khó thấy

- **Architecture:** image không có manifest ARM64, package có native binary chỉ cho x86_64.
- **Filesystem:** phân biệt chữ hoa/thường, line ending, symlink, ownership, performance bind mount.
- **Clock và timezone:** unit test phụ thuộc giờ địa phương, chứng chỉ chưa hiệu lực hoặc lệch thời gian.
- **Network:** proxy, DNS, VPN, firewall, certificate chain và rate limits.
- **Locale:** encoding UTF-8, dấu phẩy/thập phân, sắp xếp chuỗi.
- **Resource limits:** laptop thiếu RAM hoặc disk, workspace hết quota.
- **Registry:** mirror không đồng bộ, image tag mutable, package/yank và lỗi credential.

Nên đưa các lỗi thường gặp vào **doctor command** với thông báo cụ thể, thay vì buộc developer tự đoán từ log mơ hồ.

## 14. Dev environment doctor: từ checklist tới kiểm tra tự động

Một developer có thể chạy `dev doctor` (hoặc script tương đương) và nhận kết quả:

~~~text
Project profile: node-api / 2026.12
Runtime: Node.js version                PASS
Package manager / lockfile consistency  PASS
Approved registry access               PASS
Container engine available             PASS
PostgreSQL local port                   PASS
Development credential scope           NEEDS_ACTION
Required environment variables         PASS
Repository docs/runbook links          PASS

Next action:
  Authenticate with organization SSO and request dev-only registry scope.
  See: https://example.org/platform/node-api/setup
~~~

Đây là **output minh họa**, không phải CLI có sẵn. Một doctor tốt cần:

1. Không cần quyền admin nếu không thật sự cần.
2. Phân biệt lỗi cục bộ (thiếu JDK) với lỗi nguồn từ xa (registry outage).
3. Không in credential, access token hoặc secret vào stdout/log.
4. Có remediation có thể làm ngay, liên kết tài liệu và người hỗ trợ.
5. Cho phép chạy lặp lại, không âm thầm thay đổi source hoặc tài nguyên.
6. Báo rõ profile/version và OS/architecture đang kiểm tra.
7. Chỉ dùng exit code phản ánh thành công/thất bại đúng hợp đồng; cảnh báo không bắt buộc nên tách khỏi lỗi chặn.

Với những kiểm tra có thể làm thay đổi môi trường (cài package, login, xóa cache), nên tách `doctor` **read-only** và `setup/repair` có side effect. Càng tự động hóa nhiều, càng cần biết ranh giới quyền và idempotency.

## 15. Giữ dev, CI và production tương thích mà không nhầm ba môi trường

**Dev/CI parity** nên tập trung vào những yếu tố ảnh hưởng tới kết quả build/test:

- Cùng runtime/toolchain version nằm trong phạm vi được hỗ trợ.
- Cùng dependency lockfile hoặc cơ chế resolve có kiểm soát.
- Cùng formatter/linter/type checking và test contracts.
- Cùng test fixtures hoặc dữ liệu giả định phù hợp.
- Cùng build steps cần thiết để tạo artifact.
- Có kiểm tra policy khi thay đổi runtime hoặc lockfile.

Nhưng CI, local và production **không cần giống hệt**:

| Đặc điểm | Local dev | CI | Production |
|---|---|---|---|
| Công cụ debug | Có thể có | Thường không cần | Nên tối thiểu |
| Secrets | Dev sandbox, short-lived | CI identity có scope | Runtime identity và secret management |
| Dữ liệu | Fixture/local synthetic | Test fixture | Dữ liệu nghiệp vụ thật |
| Dependency service | Container/mocks | Ephemeral test services | Managed services/cluster |
| Quyền | Developer scope | CI workflow scope | Runtime/service account scope |
| SLO | Ưu tiên feedback | Pipeline reliability | Reliability/security của dịch vụ |

Khi **build once, deploy many**, artifact được tạo trong CI có provenance và được promote qua môi trường, giảm việc build lại từ source ở từng environment. Điều này không có nghĩa môi trường dev phải dùng mọi quyền, secret hoặc endpoint production.

### 15.1. CI phát hiện drift

Một pipeline có thể kiểm tra:

1. Runtime version từ manifest/profile được CI nhận diện và hợp lệ.
2. Lockfile được commit, đồng bộ với manifest và không bị tự sửa bởi lệnh cài frozen.
3. Wrapper/build tool version đúng policy.
4. Static checks, unit tests và security checks đạt hoặc có exception.
5. Devcontainer/toolchain image nằm trong nguồn được phép.
6. Nếu profile đã hết hỗ trợ, tạo issue/PR nâng cấp với hạn xử lý, không âm thầm làm hỏng build mà không có lộ trình.

Đối với legacy project, có thể áp cảnh báo trước, rồi chuyển thành chặn khi đã có hỗ trợ nâng cấp và mức độ rủi ro phù hợp.

## 16. Supply-chain security trong môi trường phát triển

Developer environment có thể là một **điểm vào chuỗi cung ứng phần mềm**: package manager cài mã bên thứ ba, IDE extensions chạy code, container image có toolchain và post-create script có thể thực thi quyền của người dùng.

### 16.1. Những guardrail cần thiết

| Nguy cơ | Hướng bảo vệ |
|---|---|
| Dependency bị thay thế/chiếm quyền | Registry tin cậy, lockfile integrity, provenance và review |
| Image tag đổi nội dung | Pin digest khi cần, tạo image tập trung, cập nhật có kiểm soát |
| Post-install script tùy ý | Policy, sandbox và review nguồn dependency |
| Secret vào repo hoặc image | Secret scanning, `.gitignore`, secret broker, credential ngắn hạn |
| IDE extension rủi ro | Danh sách extensions được hỗ trợ, nguồn phân phối và quyền |
| Developer container chạy quyền quá rộng | Non-root mặc định, hạn chế privileged, không mount secret/host nhạy cảm |
| Remote workspace không được thu hồi | TTL, suspend/delete, quota, credential revocation |
| Dùng package hết hỗ trợ | Version lifecycle, CVE triage, PR nâng cấp và exception có thời hạn |
| Dữ liệu thử nghiệm nhạy cảm | Synthetic fixture, data classification, isolation, cleanup |

### 16.2. Container image và reproducibility

Một tag như `node:22` có thể giúp biểu thị version channel nhưng không khóa chính xác các bản cập nhật. Digest có thể xác định image content cụ thể; tuy nhiên việc chọn architecture và chu kỳ rebuild để vá lỗ hổng vẫn cần thiết. **Pin digest mà không có chiến lược cập nhật** dễ giữ mã nền cũ chứa lỗ hổng.

Nên duy trì **base images do platform team hỗ trợ**, công bố thành phần và lịch cập nhật, có test compatibility cho project type. Developer vẫn có thể dùng image tùy biến nếu có nhu cầu hợp lệ nhưng phải đáp ứng policy.

### 16.3. Chính sách exceptions

Một ứng dụng legacy chỉ build được với JDK cũ có thể cần ngoại lệ. Một exception có chất lượng phải có:

- Service owner chịu trách nhiệm.
- Lý do kỹ thuật và phạm vi dự án.
- Phân tích rủi ro, biện pháp giảm thiểu.
- Ngày hết hạn và kế hoạch nâng cấp.
- Người phê duyệt theo policy.
- Cảnh báo/scorecard để không bị quên.

Không nên để ngoại lệ trở thành lựa chọn mặc định vô hạn cho tất cả service.

## 17. Trải nghiệm developer: tránh chuẩn hóa thành rào cản

Một platform team có thể tối ưu tính đồng nhất mà quên người sử dụng. Nếu mỗi lần setup phải đợi approval nhiều ngày, hoặc image mặc định nặng 20 GB cho một frontend nhẹ, developer có thể bỏ qua chuẩn.

### 17.1. Thiết kế đường hỗ trợ thực tế

- **Tài liệu một trang để bắt đầu:** điều kiện tiên quyết, lệnh đầu tiên, kết quả mong đợi, nơi liên hệ.
- **Feedback cụ thể khi thất bại:** lệnh, nguyên nhân, hướng sửa, quyền yêu cầu, link docs.
- **Thành phần có thể tái sử dụng:** shared scripts, registry profile, base image, package proxy.
- **Chỉ kiểm tra thứ cần thiết:** không cài database nếu project type chỉ là frontend static.
- **Tối ưu đường phổ biến:** cache dependency, prebuild image và incremental build.
- **Hỗ trợ thiết bị thực tế:** Windows/WSL, macOS ARM, Linux và remote nếu nhu cầu đủ lớn.
- **Có đường thoát:** tài liệu về ngoại lệ và cách khai báo toolchain ngoài chuẩn.

### 17.2. Chuẩn hóa theo capability, không theo nhãn công nghệ

Hai team có thể cùng tạo REST API nhưng khác ngôn ngữ. Developer vẫn nên nhận được **capability** giống nhau:

- Tạo API từ template.
- Biết phiên bản runtime được hỗ trợ.
- Chạy unit/integration tests và lint bằng lệnh được tài liệu hóa.
- Cấp database/queue sandbox theo quyền.
- Truy cập service catalog, docs, dashboard, pipeline.
- Triển khai qua workflow guardrail giống nhau về mặt trách nhiệm và audit.

Đây là cách chuẩn hóa **trải nghiệm và chất lượng đầu ra** mà không bắt mọi team cùng dùng một build tool.

## 18. Vận hành các chuẩn qua thời gian

Không có chuẩn nào bất biến: runtime hết hạn hỗ trợ, framework phát hành bản mới, container base image có CVE và nhóm phát triển thay đổi nhu cầu.

### 18.1. Owner và nhịp cập nhật

| Hạng mục | Trách nhiệm đề xuất |
|---|---|
| **Profile/Golden path** | Platform Developer Experience team |
| **Runtime support matrix** | Platform + tech leads + security |
| **Dependency trực tiếp của service** | Service owner |
| **Base image/tool bootstrap** | Platform hoặc chuyên gia toolchain |
| **Registry/credentials/security policy** | Security, IAM, artifact platform |
| **Local service mocks/fixtures** | Service owner cùng platform hỗ trợ khung |
| **Compatibility testing** | Platform kiểm thử profile; service owner kiểm thử dự án cụ thể |
| **Exception/roadmap** | Owner đề xuất, bên có thẩm quyền duyệt và theo dõi |

### 18.2. Version lifecycle của một profile

~~~text
PROPOSED -> PILOT -> SUPPORTED -> MAINTENANCE -> DEPRECATED -> RETIRED
                         |                             |
                         +------ SECURITY UPDATE ------+
~~~

Đây là **mô hình quản trị profile do IDP có thể thiết kế**, không phải enum của một sản phẩm cụ thể. Mỗi lần thay đổi profile nên công bố:

- Changelog và lý do thay đổi.
- Mức tương thích (patch/minor/major theo quy ước tổ chức).
- Tool versions, image revisions, lockfile/commands có thay đổi không.
- Các project bị ảnh hưởng, người sở hữu và deadline.
- Migration guide, PR tự động hoặc script nâng cấp có thể review.
- Trường hợp ngoại lệ và ngày ngừng hỗ trợ.

Không tự động nâng cấp hàng trăm repository tới bản runtime mới nếu chưa kiểm thử và không có rollback; thay vì vậy, dùng bot mở PR theo đợt, chạy CI và ghi trạng thái rollout.

### 18.3. Phát hiện drift

Nguồn drift thường gặp:

1. Team sửa package manager hoặc runtime mà không cập nhật profile.
2. Devcontainer image đổi, CI image chưa đổi.
3. Lockfile cũ hoặc bị bỏ qua khi cài dependency.
4. Build plugin kéo phiên bản transitive chưa được khóa.
5. Script khởi tạo không còn chạy sau đổi OS/network.
6. Dự án fork từ template cũ không nhận cập nhật.

Một **scorecard** có thể hiển thị profile version, runtime, lockfile, CI checks và ngoại lệ. Scorecard không thay thế kiểm thử: một profile “compliant” trên giấy có thể vẫn không chạy được vì registry outage hoặc host architecture không tương thích.

## 19. KPI: đo xem chuẩn hóa có giảm ma sát hay không

| Chỉ số | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Time to first successful build** | Trung vị/P95 từ lúc developer bắt đầu setup đến khi build đầu tiên thành công | Onboarding nhanh không? |
| **Time to first local test** | Thời gian tới khi chạy được unit/integration test chuẩn | Công cụ và service dependencies có dễ dùng? |
| **Bootstrap success rate** | Số lần setup thành công theo test cuối / tổng lần setup hợp lệ | Profile có ổn định không? |
| **Setup support tickets** | Ticket setup mỗi tháng trên số developer hoặc service mới | Có vấn đề lặp lại cần platform xử lý? |
| **Environment drift rate** | Project không khớp baseline/tool versions trong phạm vi / tổng project được đo | Chuẩn có được áp dụng? |
| **Lockfile compliance** | Project có lockfile hợp lệ và CI install theo lock / project cần lock | Dependency có kiểm soát không? |
| **Profile adoption** | Project mới dùng golden path được hỗ trợ / tổng project mới thuộc loại phù hợp | Sản phẩm có được chọn không? |
| **Dependency update lead time** | Từ lúc có update được chấp thuận đến khi PR/test/rollout hoàn tất | Cập nhật có khả thi không? |
| **Security exception age** | Độ tuổi và số ngoại lệ quá hạn | Rủi ro có bị tích tụ? |
| **CI/local reproducibility incidents** | Sự cố do sai khác toolchain/lock/platform trong kỳ | Có giảm lỗi “máy tôi chạy được”? |
| **Developer task success** | Tỷ lệ người dùng hoàn thành setup, test, debug với tài liệu/CLI trong bài thử | Trải nghiệm có giá trị thật? |
| **Remote workspace utilization** | Thời gian dùng thực tế / tài nguyên đã cấp | Có tối ưu chi phí workspace? |

### 19.1. Ví dụ số liệu

Một nhóm thử nghiệm hai profile có **40 lần bootstrap hợp lệ**; trong đó **34 lần hoàn thành smoke test mà không cần can thiệp ngoài tài liệu**, 6 lần gặp lỗi cấu hình proxy hoặc native package:

~~~text
Bootstrap success rate = 34 / 40 × 100% = 85%
Bootstrap failures = 6 / 40 × 100% = 15%
~~~

Nếu median time-to-first-build giảm nhưng P95 vẫn cao, cần xem theo **hệ điều hành, project type, quyền registry và chất lượng mạng**. Trung bình chung có thể che khuất nhóm developer trên một platform đang bị chặn.

### 19.2. Đừng xem việc ép dùng template là thành công

Tỷ lệ adoption cao nhưng mọi team phải fork và sửa cấu hình sau khi tạo project là dấu hiệu golden path chưa đáp ứng nhu cầu. Nên đo thêm **tỷ lệ custom override**, số lần phải nhờ platform support, mức hoàn thành tác vụ và phản hồi định tính.

Không cố đạt mục tiêu số toolchain bằng một: sự đa dạng có kiểm soát có thể là lựa chọn hợp lý khi hệ thống có frontend, backend, data và infrastructure với nhu cầu khác nhau.

## 20. Lộ trình triển khai chuẩn hóa theo loại dự án

Một kế hoạch theo từng giai đoạn:

1. **Khảo sát thực trạng:** thống kê project type, runtime/build tools đang dùng, lỗi onboarding, hệ điều hành máy developer và yêu cầu bảo mật.
2. **Chọn hai project type phổ biến để pilot:** ví dụ Node.js API và Java backend; không cố bao phủ mọi stack ngay.
3. **Thiết kế hợp đồng:** versions, lockfile, commands, local services, secrets, support matrix, smoke test và owner.
4. **Tạo golden-path template:** sinh code, manifests, wrapper, docs, CI, service catalog descriptor và cách cấp sandbox.
5. **Kiểm thử đa môi trường:** máy mới, container local, CI và remote workspace nếu được hỗ trợ; bao gồm OS/architecture phổ biến.
6. **Thêm doctor và feedback:** kiểm tra setup, xử lý proxy/certificate/registry và tình huống thiếu quyền.
7. **Đặt guardrail phù hợp:** version/lockfile/security baseline bắt buộc; exception có owner/hạn và review.
8. **Cung cấp migration path:** bot PR, guide nâng cấp, compatibility CI; không ép legacy đổi ngay khi thiếu nguồn lực.
9. **Đo trải nghiệm:** bootstrap success, time-to-first-build, support tickets, local/CI drift và task success.
10. **Mở rộng dựa trên nhu cầu:** thêm frontend, Python, Go, IaC/data profiles khi có đủ người dùng và đội duy trì.

**Mục tiêu cuối:** một developer khi mở repository mới có thể trả lời “dùng runtime nào, chạy bằng cách nào, cần những dịch vụ gì, nhận quyền ở đâu, khi lỗi hỏi ai” mà không phải dò hỏi truyền miệng.

## 21. Bài tập thực hành: thiết kế hai môi trường chuẩn

**Bối cảnh:** một công ty có ba nhóm phát triển:

- Nhóm A xây frontend TypeScript, dùng Node.js nhưng có cả npm và pnpm, thỉnh thoảng lỗi lockfile.
- Nhóm B xây Java REST API với PostgreSQL, có người dùng Gradle cài global và người khác dùng wrapper.
- Nhóm C duy trì worker Python cần kết nối object storage, đôi khi xử lý dữ liệu thật trên máy local.

Developer dùng macOS ARM64, Windows/WSL2 và Linux x86_64. CI chạy Linux. Platform team muốn tạo hai golden path đầu tiên và một chính sách chung về phụ thuộc.

**Yêu cầu:**

1. Chọn hai project type để pilot và giải thích lựa chọn dựa trên số người dùng, số lần onboarding, rủi ro và khả năng duy trì; không nhất thiết phải chọn stack “hiện đại nhất”.
2. Liệt kê tối thiểu **runtime, package manager/build tool, lockfile, linter/test, local services, secrets, host matrix** cho từng profile.
3. Thiết kế `setup`, `doctor`, `run`, `test`, `build` với điều kiện đầu vào và kết quả mong đợi.
4. Với Node.js, giải thích vì sao chỉ ghi `engines` trong package manifest chưa đủ để cố định runtime và dependency.
5. Với Java, giải thích vai trò khác nhau của Gradle Wrapper, Java toolchain và dependency locking.
6. Với Python worker, nêu chính sách bảo vệ dữ liệu thử nghiệm và xử lý quyền object store, kể cả nếu chưa đưa vào golden path pilot.
7. Xây ma trận thử nghiệm cho Linux, macOS ARM64, Windows/WSL2. Nếu một môi trường chưa được hỗ trợ, nêu rõ phương án thay thế.
8. Đề xuất ba kiểm tra CI, hai bảo vệ supply chain và quy trình nâng cấp profile khi có CVE ở base image.
9. Thiết kế dashboard với hai KPI chất lượng kỹ thuật và hai KPI Developer Experience; chỉ ra mẫu số và cách phân nhóm.

**Gợi ý hướng giải:** nếu A và B tạo project mới thường xuyên nhất, pilot hai profile frontend TypeScript và Java REST API. Với TypeScript, chọn một package manager và lockfile duy nhất; kiểm tra runtime version, frozen install, lint/test/build. Với Java, commit wrapper, chọn JDK version tương thích, khóa dependency phù hợp và dùng DB test container hoặc sandbox được cô lập. Với Python, dùng synthetic fixtures và secret broker thay dữ liệu/tokens production. Các profile cần doctor và setup có lỗi rõ; CI xác nhận lockfile, version và test, cùng image/registry policy. Đo time-to-first-build, bootstrap success, drift và time-to-resolve setup tickets theo project type/OS.

## 22. Câu hỏi tự kiểm tra

1. Vì sao chuẩn hóa theo **project type** thường hữu ích hơn ép mọi repository dùng chung một Dockerfile và một ngôn ngữ?
2. Phân biệt runtime, build tool, dependency trực tiếp, dependency gián tiếp và service dependency.
3. Một file `package.json` có range version đã đủ tái tạo dependency tree không? Vì sao?
4. Wrapper của Gradle giải quyết khác gì Java toolchain hoặc dependency locking?
5. Vì sao container image tag không luôn bảo đảm nội dung bất biến? Pin digest có giải quyết toàn bộ vấn đề bảo mật không?
6. Khi dùng devcontainer, vì sao local không thể được coi là giống hệt production?
7. Điều gì cần công bố trong supported host matrix để tránh các lỗi ARM64/Windows/WSL?
8. Khi nào local mock là đủ, khi nào cần integration test với database/queue thật được cô lập?
9. Vì sao `doctor` nên tách khỏi lệnh có side effect như `setup` hoặc `reset`?
10. Tại sao không được commit production secret vào `.env.example` hoặc dev image?
11. Một team cần JDK ngoài supported matrix nên được hỗ trợ theo quy trình nào?
12. Cách nào giữ version giữa devcontainer, CI và manifest nhất quán?
13. Tại sao giảm số phiên bản runtime bằng mọi giá có thể làm giảm năng suất thay vì tăng?
14. Vì sao lockfile không thay thế được kiểm tra provenance, vulnerability và review phụ thuộc?
15. Những chỉ số nào phân biệt “template được dùng nhiều” với “onboarding thực sự dễ hơn”?
16. Một profile hỗ trợ Linux x86_64 nhưng không chạy trên macOS ARM64: team nên xử lý và truyền thông ra sao?
17. Dev environment liên hệ thế nào với service catalog, self-service API, golden path và guardrail?
18. Khi một image nền có lỗ hổng mới, vì sao phải vừa cập nhật có kiểm thử vừa giữ khả năng rollback?

## Kết luận

**Chuẩn hóa công cụ phát triển và phụ thuộc theo loại dự án** tạo ra môi trường phát triển **dễ hiểu, có thể kiểm chứng, tái tạo trong phạm vi công bố và có đường nâng cấp**. Chuẩn hiệu quả không bắt mọi nhóm dùng cùng công nghệ, mà thống nhất hợp đồng về runtime/toolchain, lockfile, lệnh setup–test–build, cách cấp dịch vụ phụ trợ, phân quyền và thông điệp khi có lỗi.

Trong **Internal Developer Platform**, các chuẩn này trở thành **golden path** gắn với **template, service catalog, self-service API, chính sách bảo vệ và vận hành nền tảng**. Một môi trường tốt không chỉ build thành công ở ngày đầu: developer cần cập nhật phụ thuộc an toàn, làm việc trên thiết bị được hỗ trợ, tìm được tài liệu và owner, đồng thời hoàn thành các tác vụ phát triển hằng ngày với ít trở ngại nhất.
