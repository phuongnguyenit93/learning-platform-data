# Base image

## Mục tiêu bài học

Sau bài này, bạn có thể đánh giá độ tin cậy của base image được dùng để tạo container; xác minh publisher, registry, digest, chữ ký và provenance; lựa chọn image phù hợp với runtime và mức độ tối giản; quản lý OS package, thư viện nền tảng và vòng đời hỗ trợ; đồng thời xây dựng quy trình cập nhật, quét lỗ hổng và promotion có thể truy vết. Bạn cũng sẽ biết cách xử lý image đa kiến trúc, registry mirror, SBOM, ngoại lệ bảo mật và kiểm thử việc sử dụng base image trong phạm vi được phê duyệt.

## 1. Base image là gì?

**Base image** là image nền mà một bước trong container build sử dụng làm điểm khởi đầu. Nó thường cung cấp filesystem root, hệ điều hành hoặc userland tối thiểu, thư viện hệ thống, certificate store, shell, runtime hoặc các công cụ cần thiết để build và chạy ứng dụng.

Trong Dockerfile, một instruction `FROM` chọn base image cho build stage. Một image có thể dùng nhiều base image trong multi-stage build: stage đầu chứa compiler và tool build; stage cuối dùng một runtime image nhỏ hơn để chạy ứng dụng.

Base image có thể đến từ:

- Image chính thức do dự án/ngôn ngữ hoặc nhà cung cấp phát hành.
- Image do cloud provider hoặc nền tảng container cung cấp.
- Image Linux distribution như Debian, Ubuntu, Alpine hoặc Red Hat UBI.
- Image runtime như Node.js, Python, Java, .NET hoặc Go.
- Image tối giản như distroless hoặc `scratch`.
- Image nội bộ do tổ chức tự xây dựng và duy trì.
- Image chuyên dụng có sẵn agent, certificate, runtime hoặc thư viện nghiệp vụ.

Base image là một thành phần trực tiếp của software supply chain. Nếu image nền bị thay thế, chứa package độc hại hoặc không còn được vá, mọi image downstream kế thừa nó có thể mang theo cùng rủi ro. Một base image phổ biến được dùng bởi hàng trăm service có thể tạo ra blast radius lớn khi có lỗ hổng hoặc sự cố nguồn cung ứng.

## 2. Vì sao base image thuộc attack surface?

Base image ảnh hưởng đến code và thành phần chạy bên trong container. Nó có thể chứa package manager, shell, libc, OpenSSL, CA certificates, runtime, user/group, cron, SSH client, debug tool và các thư viện native. Những thành phần này có thể mở rộng bề mặt khai thác ngay cả khi ứng dụng không trực tiếp sử dụng chúng.

Rủi ro thường gặp:

- **Nguồn không đáng tin:** image được lấy từ namespace hoặc registry giả mạo publisher.
- **Tag mutable:** cùng một tag có thể trỏ đến nội dung khác vào những thời điểm khác nhau.
- **Image lỗi thời:** OS package hoặc runtime hết hỗ trợ, không còn nhận bản vá.
- **Package dư thừa:** image chứa shell, compiler, package manager hoặc service không cần ở runtime.
- **Supply-chain compromise:** tài khoản publisher, build pipeline hoặc registry bị chiếm.
- **Dependency confusion/typosquatting:** image có tên gần giống nguồn chính thức nhưng do bên khác kiểm soát.
- **Platform mismatch:** manifest đa kiến trúc trỏ đến image khác nhau theo CPU/OS mà không được kiểm tra.
- **Provenance không rõ:** không biết image được build từ source, builder và quy trình nào.
- **Chữ ký không được xác minh:** image được kéo về và triển khai chỉ dựa trên tên/tag.
- **Cập nhật không có kiểm soát:** nâng base image gây thay đổi runtime hoặc compatibility mà không được test.

Base image có thể được tin cậy ở thời điểm build nhưng trở nên không an toàn khi một CVE mới được công bố, support lifecycle kết thúc hoặc publisher thu hồi artifact. Vì vậy, trust phải được duy trì trong suốt vòng đời image, không chỉ kiểm tra một lần khi thêm vào Dockerfile.

## 3. Base image trong chuỗi cung ứng container

Một luồng điển hình:

```mermaid
flowchart TD
    S[Approved publisher / source] --> R[Trusted registry or mirror]
    R --> V[Verify digest, signature and provenance]
    V --> B[Build stage uses pinned base image]
    B --> I[Application image]
    I --> Q[Scan and generate SBOM]
    Q --> A[Sign and attest final image]
    A --> P[Promote same digest]
    P --> D[Deployment verifies policy]
```

Các trust boundary cần xác định:

- Publisher và hệ thống build image gốc.
- Registry công khai, private registry và mirror nội bộ.
- DNS, TLS và authentication khi truy cập registry.
- Manifest list và image manifest cho từng platform.
- Digest, signature, provenance và SBOM.
- Build runner, builder và cache.
- Dockerfile hoặc build definition tham chiếu base image.
- Registry lưu application image cuối.
- Policy gate, promotion và deployment runtime.

Không giả định rằng image nằm trong private registry thì đã được xác minh. Mirror nội bộ có thể chỉ sao chép image mà không xác nhận publisher, signature hoặc digest. Cần kiểm soát nguồn đầu vào trước khi image được phép đi vào build pipeline.

## 4. Inventory base image

Tổ chức cần biết những base image nào đang được tham chiếu, image nào đã thực sự được build và workload nào đang chạy image kế thừa chúng.

| Trường | Nội dung cần ghi nhận |
|---|---|
| Base image ID | Định danh nội bộ ổn định |
| Repository/name | Registry, namespace và image name |
| Tag | Tag dùng trong build, nếu có |
| Digest | Digest bất biến của manifest hoặc platform image |
| Publisher | Vendor, project hoặc team nội bộ chịu trách nhiệm |
| Source/provenance | Repository source, builder và attestation reference |
| Signature | Signer identity, key/certificate và verification result |
| OS/distribution | Distribution, release, variant và architecture |
| Runtime | Ngôn ngữ/runtime và version nếu có |
| Package inventory | OS package, native library và tool có trong image |
| Support lifecycle | Ngày phát hành, end-of-life và patch policy |
| Consumer | Dockerfile, build pipeline, application image và workload |
| Scan status | CVE, malware/policy result và thời điểm scan |
| Owner | Team chịu trách nhiệm cập nhật và ngoại lệ |
| Last verified | Thời điểm xác minh digest, signature và support status |

Nguồn khám phá gồm Dockerfile, build manifest, lockfile nếu có, CI build record, image registry, SBOM, provenance, Kubernetes workload spec và runtime inventory. Cần tìm cả base image dùng trong stage build lẫn stage runtime; image build stage cũng có thể tải dependency, xử lý source và truy cập secret.

## 5. Chọn publisher và nguồn image đáng tin

Tên image dễ nhận biết không đủ để chứng minh tính xác thực. Có thể tồn tại nhiều repository có tên tương tự, namespace giả mạo hoặc image được cộng đồng duy trì mà không có cam kết support.

Khi chọn nguồn:

- Xác định publisher chính thức và kênh phân phối được công bố.
- Kiểm tra tổ chức sở hữu repository, maintainer và quy trình phát hành.
- Ưu tiên registry và namespace được tổ chức phê duyệt.
- Xác minh image documentation, release cadence và security policy.
- Kiểm tra support lifecycle và cách publisher công bố advisory.
- Xác minh chữ ký/provenance nếu publisher cung cấp.
- Tránh image không có owner, không có lịch sử phát hành hoặc không có cơ chế nhận bản vá.
- Không pull image từ URL hoặc registry do PR/user không đáng tin tùy ý chỉ định.

### 5.1. Official image và verified publisher

Nhãn “official”, “verified” hoặc tên tổ chức có thể giúp nhận diện nguồn, nhưng ý nghĩa cụ thể phụ thuộc registry và nền tảng. Cần hiểu registry đã xác minh điều gì: danh tính publisher, quy trình build, chữ ký, hay chỉ thông tin tài khoản. Không xem badge hiển thị là thay thế cho kiểm tra digest và provenance.

### 5.2. Image nội bộ

Image nội bộ có thể chuẩn hóa CA, timezone, telemetry agent hoặc runtime. Tuy nhiên, image nội bộ tạo thêm một sản phẩm cần duy trì: Dockerfile, package source, builder, signing identity, patch cadence và owner. Nếu chỉ copy một base image công khai rồi không cập nhật, private registry không làm nó an toàn hơn.

### 5.3. Registry mirror

Mirror giúp giảm phụ thuộc Internet, cải thiện availability và kiểm soát nguồn package/image. Cần bảo đảm mirror giữ đúng digest, metadata, signature và provenance; có quy trình đồng bộ, retention, access control và audit. Không cho phép mirror âm thầm thay đổi nội dung dưới cùng một tag.

## 6. Tag, digest và tính bất biến

Tag là tên tham chiếu có thể thay đổi. Ví dụ `runtime:stable` hoặc `ubuntu:24.04` có thể trỏ đến digest khác khi publisher cập nhật. Điều này thuận tiện cho cập nhật nhưng không bảo đảm build tái lập.

Digest định danh nội dung manifest/image cụ thể. Khi Dockerfile tham chiếu digest, builder lấy đúng nội dung tương ứng với digest đó, miễn là registry và transport được xác minh.

Ví dụ cú pháp:

```dockerfile
FROM registry.example.internal/platform/node-runtime:22-slim@sha256:<APPROVED_DIGEST>
```

`<APPROVED_DIGEST>` là placeholder minh họa, không phải digest có thể triển khai. Cần lấy digest thật từ registry đã xác minh và quy trình phê duyệt.

Nguyên tắc:

- Dùng digest cho build/release cần tái lập và có thể kiểm toán.
- Ghi tag dễ đọc cùng digest thực tế trong build metadata.
- Không dựa vào tag `latest`, `stable` hoặc version tag mutable làm bằng chứng duy nhất.
- Bật tag immutability ở registry khi hỗ trợ.
- Theo dõi tag mới và digest mới để cập nhật có chủ đích.
- Không coi digest pinning là giải pháp vá lỗ hổng; digest cũ vẫn có thể chứa CVE.

### 6.1. Digest của multi-platform image

Một tag có thể trỏ đến manifest list/index chứa nhiều image cho `linux/amd64`, `linux/arm64` hoặc platform khác. Digest của index xác định tập hợp manifest; mỗi platform có digest riêng. Cần ghi nhận builder đã chọn platform nào và scan các image tương ứng.

Nếu chỉ kiểm tra một platform, image được triển khai trên kiến trúc khác có thể chứa package hoặc binary khác. Deployment policy nên xác minh đúng platform manifest được sử dụng.

## 7. Manifest, layer và thành phần bên trong image

Container image thường gồm manifest, config và một tập layer. Base image đóng góp các layer filesystem cùng metadata như environment, entrypoint, user và history.

Khi đánh giá, xem xét:

- OS release và package repository.
- Kernel-facing userland library như libc và thư viện network/crypto.
- OpenSSL hoặc TLS library tương đương.
- CA certificate bundle.
- Shell, core utilities và package manager.
- Runtime và native extension.
- User/group, file permission và default working directory.
- Entrypoint, CMD, environment và exposed metadata.
- Setuid/setgid binary hoặc file capability nếu có.
- Package không được ứng dụng sử dụng nhưng vẫn tồn tại.

Không phải mọi file có trong image đều có thể khai thác từ ứng dụng; cần đánh giá reachability và runtime exposure. Tuy nhiên, package dư làm tăng số thành phần cần theo dõi, tạo thêm công cụ cho attacker sau khi chiếm container và có thể kéo theo lỗ hổng chưa được vá.

## 8. Minimal image, slim, distroless và scratch

Image nhỏ thường giảm package và công cụ không cần thiết, nhưng lựa chọn phải phù hợp runtime, debug, certificate, timezone, locale và yêu cầu vận hành.

### 8.1. Slim image

Các biến thể `slim` thường loại bớt tài liệu, cache hoặc package phụ so với image đầy đủ. Chúng vẫn có thể chứa shell, package manager và thư viện hệ thống. Cần kiểm tra inventory thực tế thay vì suy luận chỉ từ hậu tố tên.

### 8.2. Distroless

Distroless image thường chỉ chứa runtime và thư viện cần thiết để chạy ứng dụng, loại bỏ shell và package manager. Lợi ích là giảm công cụ có thể bị lạm dụng sau khi container bị xâm nhập.

Trade-off:

- Debug trực tiếp trong container khó hơn.
- Cần hiểu rõ CA certificates, timezone, user và runtime dependencies.
- Một số ứng dụng cần shell, dynamic linker hoặc native library không có sẵn.
- Cần quy trình debug riêng bằng ephemeral debug container hoặc môi trường kiểm thử.
- Image distroless vẫn cần xác minh publisher, digest, signature, CVE và support lifecycle.

Không có shell không đồng nghĩa container không thể bị khai thác. Ứng dụng vẫn có thể có lỗi, runtime có thể bị lạm dụng và process vẫn có thể truy cập network/data theo quyền được cấp.

### 8.3. Scratch

`scratch` là base rỗng, phù hợp với binary tĩnh hoặc artifact đã đóng gói đầy đủ. Image cần tự mang theo các file runtime cần thiết như CA bundle hoặc timezone data nếu ứng dụng yêu cầu. Một binary động có thể thất bại khi thiếu libc hoặc shared library.

### 8.4. Chọn theo threat model

Chọn image nhỏ nhất có thể vận hành và vá được. Nếu debug tool cần thiết, giữ chúng trong build/debug stage hoặc ephemeral debug image riêng, không thêm vào production runtime image theo mặc định.

## 9. OS package và dependency lifecycle

Base image có thể chứa nhiều package được phân phối qua package manager của OS. Mỗi package có version, maintainer, advisory và thời hạn hỗ trợ riêng.

Kiểm soát:

- Xác định OS release và repository được cấu hình.
- Dùng repository chính thức hoặc mirror đã phê duyệt.
- Theo dõi package version và security advisory.
- Cập nhật base image định kỳ và khi có bản vá khẩn cấp.
- Loại package không cần thiết nếu quy trình build cho phép.
- Pin package version hoặc repository snapshot khi cần tái lập, nhưng phải có quy trình cập nhật snapshot.
- Không dùng repository không xác minh hoặc script tải package từ URL tùy ý.
- Kiểm tra native library và package được cài gián tiếp.

### 9.1. Patch và rebuild

Container image thường bất biến sau khi build. Khi OS package có bản vá, cách thông thường là cập nhật base image hoặc package đầu vào, build image mới, quét, ký và triển khai image mới. Không dựa vào việc vào container production rồi chạy package manager để vá tại chỗ; trạng thái runtime khi đó lệch khỏi artifact đã kiểm tra và khó tái lập.

### 9.2. Rebuild cadence

Thiết lập lịch rebuild theo mức độ rủi ro, support lifecycle và advisory. Image nền có package critical đang bị khai thác cần quy trình cập nhật nhanh hơn lịch rebuild thông thường. Với image không thay đổi source ứng dụng, vẫn có thể cần rebuild chỉ để nhận bản vá OS.

### 9.3. End-of-life

Khi OS distribution hoặc runtime hết hỗ trợ, image có thể không còn nhận security update. Lập kế hoạch migration trước ngày EOL, kiểm tra compatibility và loại bỏ image cũ khỏi allowlist. Exception cần owner, risk acceptance, compensating controls và ngày kết thúc rõ ràng.

## 10. Base image cho build stage và runtime stage

Build stage và runtime stage có yêu cầu khác nhau. Build stage có thể cần compiler, package manager, Git, header và toolchain; runtime thường chỉ cần binary, runtime library và certificate.

Multi-stage build giúp tách hai nhóm này:

```dockerfile
FROM registry.example.internal/build/go:1.24@sha256:<BUILD_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/service ./cmd/service

FROM registry.example.internal/runtime/distroless-static@sha256:<RUNTIME_DIGEST>
COPY --from=build /out/service /service
USER 65532:65532
ENTRYPOINT ["/service"]
```

Digest trong ví dụ là placeholder. Cần chọn image, digest và platform thực tế đã được phê duyệt; ví dụ chỉ minh họa việc tách build tool khỏi runtime.

Review:

- Build stage không trở thành runtime image cuối ngoài ý muốn.
- Chỉ copy artifact cần thiết sang final stage.
- Không copy `.git`, test fixture, secret hoặc build log sang runtime.
- Final stage có CA bundle, timezone hoặc thư viện mà ứng dụng thực sự cần.
- Runtime user không phải root nếu không có lý do.
- Base image của cả build và runtime đều được inventory và scan.

Không chỉ scan final image rồi bỏ qua build image. Build stage có thể chứa credential, source, dependency và toolchain; cần bảo vệ runner, cache, network và vòng đời của nó.

## 11. User, permission và metadata mặc định

Base image có thể đặt user mặc định là root hoặc tạo user không đặc quyền. Kiểm tra `USER`, UID/GID, home directory, filesystem ownership và quyền trên file runtime.

Nguyên tắc:

- Chọn image hỗ trợ chạy non-root hoặc tạo user riêng trong final stage.
- Không giả định UID cố định giữa các image/variant; xác minh theo publisher.
- Không cấp shell login hoặc home directory có secret nếu không cần.
- Giữ file binary và config chỉ writable ở vị trí cần thiết.
- Tránh file setuid/setgid và capability không cần.
- Xem xét read-only root filesystem ở runtime.
- Không đưa credential vào `ENV`, `LABEL`, history hoặc default command.

Base image không quyết định toàn bộ runtime security. Kubernetes securityContext, container runtime, seccomp, AppArmor/SELinux, capability và volume mount cũng cần được cấu hình. Nhưng image nên hỗ trợ chạy với quyền tối thiểu thay vì buộc deployment phải cấp đặc quyền.

## 12. CA certificates, TLS library và trust store

Base image thường cung cấp CA bundle và TLS library mà ứng dụng dùng để xác minh endpoint. CA bundle quá cũ có thể làm kết nối hợp lệ thất bại; CA không cần thiết hoặc không đáng tin có thể mở rộng tập trust.

Kiểm tra:

- CA bundle đến từ package nào và được cập nhật ra sao?
- Image có chứa private CA nội bộ không? Ai quản lý và rotate?
- Ứng dụng có dùng trust store của OS hay bundle riêng?
- Có tắt hostname verification hoặc certificate validation để khắc phục lỗi không?
- TLS library có version được hỗ trợ và nhận bản vá không?
- Private key/certificate có bị copy vào base image dùng chung không?

Không bake private key, service credential hoặc certificate riêng của một môi trường vào base image dùng chung. Nếu cần private CA, quản lý qua một layer cấu hình riêng có owner, version và rotation policy; không biến base image chung thành nơi lưu secret.

## 13. Multi-architecture và platform variants

Base image có thể cung cấp manifest list cho nhiều kiến trúc như `amd64` và `arm64`. Các platform image có thể khác nhau về package version, build flags, native library và nội dung filesystem.

Kiểm soát:

- Ghi platform mục tiêu trong build pipeline.
- Xác minh manifest index và platform-specific digest.
- Quét mọi platform được phát hành.
- Kiểm tra native dependency và binary compatibility.
- Test runtime trên từng kiến trúc được hỗ trợ.
- Không giả định một digest platform đã đại diện cho mọi platform.
- Kiểm tra builder không âm thầm chọn platform khác với deployment target.

Với cross-build, phân biệt build platform và target platform. Tool chạy trên host builder có thể khác binary/runtime được đưa vào image cuối. Kiểm tra kết quả build và provenance để tránh nhầm lẫn.

## 14. Chữ ký và xác minh base image

Chữ ký giúp xác minh artifact được ký bởi identity/key được tin cậy và nội dung chưa thay đổi kể từ lúc ký. Provenance cung cấp thông tin về source, builder và quy trình tạo artifact.

Một policy xác minh base image có thể yêu cầu:

- Repository/namespace thuộc publisher được phê duyệt.
- Digest khớp với nội dung được scan và lưu inventory.
- Signature hợp lệ theo trust root được cấu hình.
- Signer identity đúng publisher/project và không bị thu hồi.
- Provenance đến từ builder và source repository được phép.
- Build parameters, source ref và dependency phù hợp policy.
- SBOM hoặc package inventory có sẵn.
- Image không nằm trong danh sách bị thu hồi hoặc cấm sử dụng.

### 14.1. Key và trust root

Nếu xác minh chữ ký bằng key/certificate, quản lý trust root và rotation theo publisher. Không nhúng public key pin tùy tiện mà không có kế hoạch cập nhật; không chấp nhận mọi signer chỉ vì chữ ký hợp lệ về mặt mật mã.

### 14.2. Chữ ký hợp lệ không đồng nghĩa image an toàn

Chữ ký chứng minh nội dung được ký bởi identity tương ứng; publisher có thể phát hành image chứa lỗ hổng hoặc package không phù hợp. Cần kết hợp signature, provenance, SBOM, vulnerability scan, support status và runtime policy.

### 14.3. Kiểm tra trước build và trước deploy

Xác minh base image trước khi builder sử dụng để tránh kéo image không được duyệt. Sau khi tạo application image, ký và xác minh artifact cuối trước deploy. Hai bước bảo vệ hai ranh giới khác nhau: nguồn đầu vào và artifact phát hành.

## 15. SBOM và vulnerability scanning

SBOM (Software Bill of Materials) liệt kê các thành phần phần mềm trong image. Với base image, SBOM giúp xác định package, version, supplier và dependency để đối chiếu advisory.

Nên:

- Tạo hoặc lấy SBOM gắn với digest cụ thể.
- Bao gồm OS package, runtime, native library và application dependency khi có thể.
- Lưu thông tin platform/architecture.
- Theo dõi CVE và vendor advisory theo package version.
- Scan image đầu vào và application image cuối.
- Quét lại khi advisory mới được công bố, kể cả image chưa rebuild.
- Giữ lịch sử scan gắn với digest và thời điểm.

### 15.1. Ưu tiên CVE

Không chỉ dựa vào CVSS. Xem xét:

- Có exploit công khai hoặc dấu hiệu khai thác thực tế không?
- Package có được nạp hoặc reachable trong runtime không?
- Service có public exposure hoặc quyền cao không?
- Lỗ hổng nằm ở parser, TLS, libc, runtime hay công cụ không cần thiết?
- Publisher đã phát hành bản vá hoặc hướng dẫn mitigation chưa?
- Image được dùng ở bao nhiêu workload và môi trường?
- Có thể rebuild và deploy bản vá trong thời gian nào?

Không bỏ qua CVE chỉ vì package được cho là không sử dụng nếu chưa xác minh khả năng reachability và cách runtime nạp thư viện. Cũng không cần coi mọi CVE trong build-only package có cùng mức rủi ro với thư viện chạy trong production.

### 15.2. Scanner có giới hạn

Scanner có thể thiếu package database, không nhận diện custom binary hoặc báo false positive. SBOM cũng có thể không đầy đủ. Kết hợp scanner với provenance, package manager metadata, image inspection, vendor advisory và runtime inventory.

## 16. Cập nhật base image và quản lý phiên bản

Digest pinning tạo tính ổn định, nhưng cần quy trình cập nhật có chủ đích. Một quy trình tốt:

1. Theo dõi release, security advisory và EOL của publisher.
2. Xác định digest mới và xác minh publisher/signature/provenance.
3. Tạo diff package giữa digest cũ và mới.
4. Quét CVE và kiểm tra thay đổi runtime/CA/TLS library.
5. Cập nhật tham chiếu base image trong source/IaC.
6. Chạy build, unit/integration test và compatibility test.
7. Tạo SBOM/provenance cho image mới.
8. Review policy gate và exception còn tồn tại.
9. Ký, lưu registry và promote digest mới.
10. Theo dõi deployment và loại bỏ image cũ theo retention policy.

### 16.1. Security update khẩn cấp

Khi có CVE critical hoặc exploit đang bị khai thác, cần xác định image nào bị ảnh hưởng qua SBOM và base-image lineage. Ưu tiên rebuild các image có package vulnerable, test tối thiểu theo mức rủi ro và triển khai theo quy trình khẩn cấp. Không chỉ cập nhật tag ở Dockerfile rồi cho rằng workload hiện tại đã được vá; image đang chạy phải được rebuild và redeploy.

### 16.2. Pinning và tự động update

Có thể dùng bot để mở PR cập nhật digest. Bot cần tạo diff có package change, advisory và support information. PR vẫn cần kiểm tra và approval phù hợp; không tự động merge mọi digest mới nếu image hoặc publisher có rủi ro.

## 17. Custom base image và golden image

Tổ chức có thể tạo custom/golden base image để chuẩn hóa runtime, CA, timezone, telemetry hoặc policy. Đây là lựa chọn hữu ích khi có nhiều ứng dụng cùng yêu cầu, nhưng làm tổ chức chịu trách nhiệm duy trì một artifact nền.

Quy trình quản lý nên có:

- Owner và mục đích rõ ràng.
- Source Dockerfile/build definition có version control.
- Danh sách package được phê duyệt và lý do cần thiết.
- Builder cô lập và dependency source đáng tin.
- Build provenance, SBOM và signature.
- Scan và policy gate trước phát hành.
- Release cadence và security patch SLA.
- Versioning và deprecation policy.
- Compatibility test với consumer.
- Quy trình thu hồi image và thông báo tới team sử dụng.

Không dùng custom base image để gom mọi công cụ tiện lợi vào một image chung. Mỗi package thêm vào làm tăng chi phí patch và bề mặt khai thác cho tất cả consumer.

### 17.1. Golden image không có nghĩa immutable forever

Một golden image được chuẩn hóa vẫn phải được cập nhật. Nếu team pin digest cũ nhưng không có cảnh báo khi hết hỗ trợ, chuẩn hóa sẽ vô tình làm lỗ hổng lan rộng. Cần đo lường consumer đang dùng digest nào và đặt deadline migration.

## 18. Registry, mirror và quyền truy cập

Registry là nơi phân phối base image và application image. Kiểm soát registry ảnh hưởng đến tính sẵn sàng, nguồn gốc và tính toàn vẹn artifact.

Kiểm soát:

- Authentication và TLS cho pull/push.
- Tách quyền pull, push, delete, overwrite và admin.
- Giới hạn repository theo team và purpose.
- Không cho anonymous push vào registry nội bộ.
- Bảo vệ robot account, deploy token và replication credential.
- Bật audit cho manifest/tag update, delete và replication.
- Dùng immutable tag nếu hỗ trợ; deployment tham chiếu digest.
- Giới hạn nguồn mirror và quy trình đồng bộ.
- Kiểm tra registry không thay đổi digest hoặc metadata chữ ký.
- Có retention/cleanup policy không xóa image cần cho rollback và điều tra.

Nếu mirror đồng bộ từ nhiều upstream, mỗi nguồn cần policy riêng. Không để namespace tùy ý ghi đè một base image có tên giống image chính thức.

## 19. Runtime hardening liên quan base image

Base image là một phần của runtime security. Image nên hỗ trợ deployment với quyền tối thiểu:

- Non-root user mặc định hoặc cấu hình rõ UID/GID.
- Không chứa SSH daemon, package manager hoặc debug tool nếu không cần.
- Entrypoint trực tiếp, hạn chế shell wrapper không cần thiết.
- Filesystem permission tối thiểu và hỗ trợ read-only root filesystem.
- Không chứa secret, private key hoặc config môi trường cụ thể.
- CA bundle và TLS library được duy trì.
- Không có setuid/setgid binary hoặc capability không cần thiết.
- Package và service không cần thiết được loại bỏ.

Runtime platform vẫn cần cấu hình `allowPrivilegeEscalation`, capability drop, seccomp, AppArmor/SELinux, network policy, read-only filesystem và resource limit. Base image non-root không tự ngăn container được chạy privileged hoặc mount host filesystem.

## 20. Xử lý image bị thu hồi hoặc nghi compromise

Nếu publisher thông báo image bị compromise, chữ ký bị thu hồi hoặc registry có dấu hiệu bị can thiệp:

1. Xác định repository, tag, digest, platform và thời gian image được pull.
2. Tìm mọi application image kế thừa base image đó qua SBOM/provenance/lineage.
3. Tạm dừng pull, build và promotion image bị ảnh hưởng theo quy trình incident.
4. Đưa digest vào denylist hoặc policy block có kiểm soát.
5. Bảo toàn registry audit, build log đã redact, provenance và image metadata.
6. Xác định builder, mirror, credential hoặc signing identity có thể đã bị xâm nhập.
7. Thu hồi/rotate credential liên quan nếu có dấu hiệu lộ.
8. Chọn base image thay thế đã xác minh hoặc rebuild từ source tin cậy.
9. Scan, tạo SBOM/provenance, ký và phát hành digest mới.
10. Redeploy workload bị ảnh hưởng và xác minh digest runtime.
11. Theo dõi hành vi bất thường của workload đã chạy image nghi compromise.
12. Cập nhật allowlist, policy và thông báo tới mọi consumer.

Không chỉ xóa tag khỏi registry rồi coi sự cố đã kết thúc. Image có thể đã được cache ở node, mirror hoặc runtime; workload đang chạy vẫn tiếp tục sử dụng filesystem cũ cho đến khi được thay thế.

## 21. Kiểm thử base image có kiểm soát

Kiểm thử cần xác định repository, base image, digest, platform, builder, registry, application image và môi trường. Không kéo image độc hại thật hoặc chạy thử payload không an toàn trên máy/cluster production.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê Dockerfile, stage, repository, platform và owner.
2. **Inventory nguồn:** kiểm tra registry, namespace, publisher và support lifecycle.
3. **Xác minh digest:** so sánh digest được khai báo với digest builder thực sự sử dụng.
4. **Xác minh signature/provenance:** dùng test policy để kiểm tra signer, source và builder identity.
5. **Kiểm tra manifest đa kiến trúc:** xác minh platform index và từng platform digest được phát hành.
6. **Kiểm tra package inventory:** tạo SBOM và đối chiếu OS/runtime/native package.
7. **Kiểm tra CVE:** xác minh scanner nhận diện package, version và advisory bằng image test có kết quả đã biết.
8. **Kiểm tra support:** đối chiếu release/EOL và quy trình cập nhật.
9. **Kiểm tra minimality:** xác minh shell, package manager, compiler và debug tool có cần trong runtime không.
10. **Kiểm tra non-root:** chạy image trong môi trường thử nghiệm với user và filesystem policy dự kiến.
11. **Kiểm tra CA/TLS:** xác minh trust store, certificate chain và hostname behavior.
12. **Kiểm tra mirror:** so sánh digest và metadata trước/sau đồng bộ.
13. **Kiểm tra update flow:** cập nhật digest thử nghiệm, chạy test và tạo SBOM/provenance mới.
14. **Kiểm tra deployment policy:** xác minh runtime từ chối digest chưa ký, bị thu hồi hoặc ngoài allowlist.
15. **Retest:** xác minh image được build, ký và triển khai đúng digest đã phê duyệt.

Ưu tiên metadata, SBOM, test image và staging. Không cần thực thi image không rõ nguồn trên host đặc quyền để chứng minh nguồn không đáng tin; có thể chặn nó bằng policy và xác minh bằng manifest/signature. Nếu cần thử runtime behavior, dùng sandbox cô lập, không có secret và không có quyền truy cập mạng nhạy cảm.

## 22. Ghi nhận phát hiện và ưu tiên xử lý

Một finding base image nên ghi repository/tag/digest, platform, publisher, provenance, package/CVE, consumer workload, exposure, owner và bằng chứng. Không chỉ ghi tên tag vì tag có thể thay đổi.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Base image từ publisher không xác minh | Image giả mạo hoặc bị thay thế | Chỉ cho phép nguồn và signer được duyệt |
| Dockerfile dùng tag mutable | Build không tái lập, khó truy vết | Pin digest và ghi metadata |
| Image đã EOL | Không còn bản vá bảo mật | Migration sang release được hỗ trợ |
| Runtime image chứa compiler/debug tool dư | Tăng attack surface sau compromise | Dùng runtime image tối giản/multi-stage |
| OS package có CVE nghiêm trọng | Khai thác library hoặc tool nền | Rebuild từ digest đã vá và redeploy |
| Chữ ký/provenance không được xác minh | Không biết ai tạo artifact | Verification gate trước build |
| Mirror thay đổi nội dung dưới tag | Artifact substitution | So sánh digest, audit và immutable reference |
| Chỉ scan amd64, deploy arm64 | Bỏ sót lỗ hổng platform-specific | Scan/test mọi platform được phát hành |
| Golden image không có owner | Không cập nhật và không xử lý advisory | Gán owner, cadence và deprecation policy |
| Base image chứa private key/secret | Lộ credential cho mọi consumer | Loại secret, rotate và rebuild |
| Runtime chạy root do image mặc định | Tăng tác động khi ứng dụng bị khai thác | Non-root và runtime securityContext |

Ưu tiên theo mức độ phơi lộ, package có thể được thực thi, quyền của container, số workload kế thừa image và khả năng khai thác thực tế. Một CVE trong thư viện TLS được nạp bởi mọi service public có thể cần ưu tiên cao hơn package chỉ tồn tại trong build stage đã bị loại khỏi runtime, nhưng vẫn phải xem xét rủi ro của build pipeline.

## 23. Ví dụ: chuẩn hóa base image cho nền tảng SaaS

Một tổ chức có nhiều service Node.js và Go chạy trên Kubernetes. Trước đây mỗi team tự chọn image, một số dùng tag `latest`, một số dùng image đầy đủ có compiler và shell. Khi có advisory mới, nhóm platform không biết service nào kế thừa package bị ảnh hưởng.

Tổ chức thiết lập quy trình:

- Tạo catalog base image được phê duyệt theo runtime và platform.
- Mỗi image có owner, support lifecycle, digest, signature, provenance và SBOM.
- Dùng registry mirror nội bộ nhưng giữ nguyên digest và metadata nguồn.
- Dockerfile pin digest; bot mở PR khi có release hoặc security update.
- Build stage dùng image có toolchain riêng; runtime stage dùng slim/distroless phù hợp.
- Runtime image chạy non-root và không chứa secret hoặc debug tool dư.
- CI xác minh publisher/signature trước khi build và scan image cuối.
- SBOM/provenance liên kết application image với base digest.
- Policy gate chặn image EOL, digest ngoài allowlist hoặc chữ ký không hợp lệ.
- Runtime inventory liên kết digest đang chạy với catalog để tìm workload bị ảnh hưởng khi có CVE.

Trong một đợt review, nhóm phát hiện tag của base image đã trỏ đến digest mới ở mirror nhưng một pipeline vẫn build từ cache cũ. Họ so sánh digest upstream, mirror và build record, sau đó làm mới mirror có kiểm soát, rebuild image và xác minh SBOM. Họ cũng bổ sung cảnh báo khi build dùng digest không còn nằm trong catalog được phê duyệt.

## 24. Theo dõi thay đổi base image

Base image thay đổi khi publisher phát hành digest mới, OS package được vá, runtime nâng version, support lifecycle thay đổi hoặc registry/namespace được di chuyển.

Nên theo dõi:

- Digest/tag mới và thay đổi manifest list.
- Publisher, repository, namespace hoặc registry endpoint thay đổi.
- Signature, signer identity, provenance hoặc trust root thay đổi.
- OS release, runtime version và package inventory thay đổi.
- CVE/advisory mới và package được vá.
- Support/EOL date và deprecation notice.
- CA bundle, TLS library và native library thay đổi.
- Platform/architecture variant mới hoặc bị ngừng hỗ trợ.
- Registry mirror, replication và access policy thay đổi.
- Consumer Dockerfile pin digest cũ hoặc dùng image ngoài catalog.
- Runtime workload còn chạy digest bị thu hồi hoặc không còn được hỗ trợ.

Đưa base image catalog và allowlist vào version control. Có thể dùng policy-as-code để chặn `latest`, registry không được phép, digest chưa xác minh, image EOL hoặc thiếu provenance. Bot update cần mở PR có diff package và advisory để owner review.

Chỉ số hữu ích:

- Tỷ lệ workload dùng base image có owner và support status.
- Tỷ lệ build pin digest và xác minh signature/provenance.
- Số digest ngoài catalog được phê duyệt.
- Số image EOL đang được sử dụng.
- Số CVE critical/high theo consumer và thời gian tồn tại.
- Thời gian từ advisory đến rebuild và redeploy.
- Tỷ lệ platform image được scan đầy đủ.
- Tỷ lệ runtime image chạy non-root và không có package dư.
- Số mirror digest mismatch hoặc registry policy violation.
- Số workload còn chạy digest đã bị thu hồi.

## 25. Những hiểu lầm thường gặp

- **“Image phổ biến chắc chắn đáng tin.”** Tên phổ biến không chứng minh publisher, digest hay provenance.
- **“Private registry đồng nghĩa image an toàn.”** Registry riêng có thể lưu image không được xác minh hoặc đã lỗi thời.
- **“Pin digest là đủ.”** Digest bảo đảm tham chiếu nội dung cố định, không bảo đảm nội dung không có lỗ hổng.
- **“Tag version không thay đổi.”** Registry có thể cho phép tag trỏ đến digest khác.
- **“Image nhỏ không có lỗ hổng.”** Minimal image vẫn chứa runtime và thư viện cần được vá.
- **“Distroless không thể bị khai thác.”** Ứng dụng và runtime vẫn có thể có lỗi; không có shell chỉ giảm một phần công cụ.
- **“CVE trong package không dùng đến có thể bỏ qua.”** Cần xác minh package có reachable/nạp ở runtime và đánh giá khả năng khai thác.
- **“Build stage không cần bảo vệ.”** Build stage có source, dependency, credential và network access.
- **“Golden image dùng chung không cần owner.”** Image nền dùng chung có blast radius lớn và cần lifecycle riêng.
- **“Scan pass nghĩa image đáng tin.”** Scanner không chứng minh publisher, provenance hoặc tính toàn vẹn.
- **“Mirror có thể thay tag mà không cần kiểm tra.”** Nội dung phải được đối chiếu digest và metadata nguồn.
- **“Cập nhật Dockerfile là đã vá workload.”** Cần rebuild, phát hành và redeploy digest mới.
- **“Non-root trong image ngăn mọi privilege escalation.”** Runtime securityContext và host/container configuration vẫn quan trọng.
- **“Một digest bao phủ mọi kiến trúc.”** Manifest index có thể tham chiếu platform image khác nhau.

## 26. Checklist base image review

- [ ] Base image được inventory ở mọi build stage và runtime stage chưa?
- [ ] Publisher, namespace, registry và source có được xác minh không?
- [ ] Image có owner, release cadence, security policy và support lifecycle không?
- [ ] Dockerfile có pin digest cho build cần tái lập không?
- [ ] Digest được đối chiếu với nội dung registry/mirror thực tế không?
- [ ] Signature, signer identity và provenance được xác minh trước khi sử dụng không?
- [ ] Multi-platform manifest và từng platform digest được inventory/scan chưa?
- [ ] OS release, runtime, CA bundle, TLS library và native package có được theo dõi không?
- [ ] Image có package, shell, compiler, package manager hoặc debug tool dư không?
- [ ] Có dùng slim/distroless/scratch phù hợp mà vẫn bảo đảm vận hành và patch không?
- [ ] Final runtime image có chạy non-root và hỗ trợ quyền filesystem tối thiểu không?
- [ ] Không có secret, private key hoặc cấu hình môi trường cụ thể trong base image chứ?
- [ ] Package source, mirror và replication có authentication, TLS, audit và digest verification không?
- [ ] SBOM gắn với digest và bao gồm OS/runtime/native dependency chưa?
- [ ] Vulnerability scan được chạy trên base image và application image cuối chưa?
- [ ] CVE được ưu tiên theo exploitability, reachability, exposure và consumer count không?
- [ ] Có lịch rebuild, security patch SLA và quy trình EOL/migration không?
- [ ] Custom/golden image có owner, build provenance, signature và deprecation policy không?
- [ ] Deployment xác minh digest/signature và chặn image bị thu hồi hoặc ngoài allowlist không?
- [ ] Runtime inventory có thể tìm workload đang dùng digest cũ hoặc bị ảnh hưởng không?
- [ ] Kiểm thử được thực hiện bằng test image/staging và trong phạm vi được phê duyệt chưa?

## Kết luận

Base image là nền tảng phần mềm được kế thừa bởi mọi image downstream và workload sử dụng nó. Quản lý an toàn cần xác minh publisher, registry, digest, chữ ký và provenance; hiểu rõ package/runtime bên trong; chọn image tối giản nhưng còn được hỗ trợ; cập nhật và rebuild theo advisory; đồng thời gắn SBOM, scan, policy và runtime inventory với digest cụ thể. Khi tổ chức quản lý base image như một artifact có owner và vòng đời rõ ràng, rủi ro từ image giả mạo, package lỗi thời, dependency dư thừa và thay đổi nguồn cung ứng có thể được phát hiện và xử lý trước khi lan rộng đến production.
