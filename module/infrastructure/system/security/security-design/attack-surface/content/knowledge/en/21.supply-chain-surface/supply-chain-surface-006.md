# Third-party SDK

Third-party SDK (Software Development Kit) là bộ thư viện, API client, framework hoặc công cụ do một nhà cung cấp bên ngoài phát hành để ứng dụng tích hợp dịch vụ hay chức năng. SDK có thể bao gồm mã nguồn, binary, native library, JavaScript bundle, package, plugin, tài liệu, code generator và thành phần runtime. Ví dụ thường gặp là SDK thanh toán, bản đồ, analytics, quảng cáo, đăng nhập, crash reporting, cloud storage, push notification, database, AI inference và thiết bị IoT.

SDK thường được đưa trực tiếp vào ứng dụng hoặc chạy trong cùng process với ứng dụng. Vì vậy, SDK có thể thừa hưởng quyền truy cập dữ liệu, network, filesystem, camera, location, credential và tài nguyên mà ứng dụng được cấp. Một SDK analytics có thể quan sát nhiều sự kiện; SDK thanh toán có thể xử lý token giao dịch; SDK native có thể chạy mã với quyền của ứng dụng. Nếu SDK bị compromise, phát hành bản cập nhật độc hại hoặc gửi dữ liệu tới endpoint không được kiểm soát, tác động có thể lan tới mọi ứng dụng tích hợp nó.

Trong quản lý supply chain attack surface, cần xem mỗi SDK là một dependency có hành vi và trust boundary riêng. Việc một SDK có mặt trên package registry phổ biến, được nhiều ứng dụng dùng hoặc có chữ ký hợp lệ không tự chứng minh rằng mã an toàn, dữ liệu được xử lý đúng hay nhà cung cấp có kiểm soát phù hợp. Cần xác minh nguồn gốc, maintainer, phiên bản, quyền runtime, dữ liệu được thu thập, endpoint liên lạc, chính sách cập nhật, license, lỗ hổng và khả năng thay thế hoặc gỡ bỏ.

Bài học này hướng dẫn cách kiểm kê và đánh giá third-party SDK; phân loại nhà cung cấp và mục đích tích hợp; xác minh package, binary, signature và provenance; giới hạn quyền truy cập và dữ liệu; kiểm soát telemetry, network và credential; quản lý version/update; bảo vệ CI/CD và build; giám sát hành vi runtime; đồng thời kiểm thử SDK trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao third-party SDK tạo ra một trust boundary trong software supply chain.
- Lập inventory SDK theo ứng dụng, nền tảng, phiên bản, nhà cung cấp và owner.
- Xác minh nguồn package, binary, maintainer, signature, digest và provenance.
- Đánh giá quyền runtime, dữ liệu truy cập và mục đích thu thập.
- Phân tích network endpoint, telemetry, remote configuration và update channel.
- Giảm nguy cơ dependency confusion, typosquatting, package takeover và malicious update.
- Quản lý API key, token, certificate và credential dùng bởi SDK.
- Kiểm soát SDK trong web, mobile, desktop, backend và IoT.
- Đánh giá lỗ hổng, license, privacy impact và vendor risk.
- Thiết kế approval, version pinning, rollout, rollback và removal.
- Tích hợp SBOM, scanning, provenance và policy gate vào CI/CD.
- Xây dựng monitoring, incident response và controlled tests cho SDK.

## 1. Third-party SDK trong kiến trúc ứng dụng

SDK thường cung cấp lớp trừu tượng để ứng dụng gọi dịch vụ bên ngoài. Thay vì tự triển khai giao thức hoặc xử lý API, ứng dụng thêm SDK vào dependency graph và gọi hàm do nhà cung cấp cung cấp.

Luồng tham chiếu:

~~~mermaid
flowchart LR
    A[Application source] --> B[Build and dependency resolution]
    B --> C[Third-party SDK package]
    C --> D[Application runtime]
    D --> E[Vendor API / service]
    D --> F[Local data and device capabilities]
    G[Vendor release and update channel] --> C
    H[CI scanning and provenance] --> B
    I[Identity, policy and approval] --> B
    J[Runtime monitoring and audit] <-->|Events| D
~~~

SDK có thể kết nối trực tiếp tới vendor service hoặc thông qua backend của tổ chức. Một số SDK tải thêm module, model, configuration hoặc script trong runtime. Những luồng này cần được đưa vào data flow và attack surface inventory, kể cả khi package ban đầu đã được review.

### 1.1. SDK khác gì API client tự viết?

SDK thường bao gồm logic bổ sung ngoài việc gửi HTTP request:

- Khởi tạo và quản lý session.
- Thu thập telemetry hoặc crash data.
- Lưu cache và dữ liệu local.
- Tự retry hoặc gửi batch.
- Tạo device identifier.
- Đăng ký callback hoặc background task.
- Tải remote configuration hoặc module.
- Thực hiện mã hóa, serialization hoặc file handling.
- Tích hợp native code và permission của nền tảng.

Do đó, đánh giá SDK phải bao gồm cả hành vi phụ trợ và side effect, không chỉ danh sách API mà ứng dụng chủ động gọi.

### 1.2. Các loại SDK phổ biến

| Loại SDK | Ví dụ chức năng | Bề mặt cần xem xét |
|---|---|---|
| Authentication/identity | OAuth, SSO, biometric | Token, redirect, session, device identity |
| Payment/financial | Thanh toán, ví, fraud detection | Payment token, transaction data, callback |
| Analytics/advertising | Event tracking, attribution, ads | PII, identifier, profiling, consent |
| Maps/location | Bản đồ, định vị, geocoding | Location, background access, API key |
| Push notification | Push token, in-app messaging | Device token, notification content |
| Crash/performance | Crash report, tracing, profiling | Stack trace, memory data, source path |
| Cloud/storage | Object storage, database, messaging | Credential, data access, network |
| AI/ML | Inference, model runtime, embeddings | Prompt, document, model, telemetry |
| IoT/device | Bluetooth, sensor, device control | Local network, firmware, hardware access |
| UI/media | Video, camera, document rendering | File parsing, camera, media buffers |

## 2. SDK inventory và ownership

Không thể quản lý rủi ro SDK nếu tổ chức không biết SDK nào đang được tích hợp, ở ứng dụng nào và ai chịu trách nhiệm. Inventory cần kết hợp dependency manifest, lockfile, SBOM, build artifact và runtime evidence.

Các trường nên ghi nhận:

| Nhóm | Thông tin |
|---|---|
| SDK identity | Tên, package coordinate, bundle ID, module name |
| Vendor | Nhà cung cấp, maintainer, website và support contact |
| Purpose | Use case nghiệp vụ, chức năng được sử dụng |
| Application | Ứng dụng, service, platform, environment |
| Version | Version khai báo, resolved version, binary digest |
| Source | Registry/repository, download URL, source commit nếu có |
| Build | Builder, pipeline, toolchain, build ID |
| Provenance | Signature, attestation, signer, source reference |
| Permissions | Runtime permission, capability, API scope |
| Data | Data category, fields, purpose, retention |
| Network | Hostname, port, protocol, region, endpoint owner |
| Identity | API key, OAuth client, workload identity, certificate |
| Update | Release channel, auto-update, remote config |
| Security | SBOM, vulnerability, scan, exception |
| License | License type, obligations, distribution restrictions |
| Lifecycle | Approval, owner, review date, deprecation, removal |
| Consumer | Application, downstream SDK, transitive dependency |

Không lưu secret, token, private key hoặc dữ liệu cá nhân trong inventory. Dùng secret reference, key identifier, principal reference và metadata đã được giảm nhạy cảm.

### 2.1. Inventory theo ứng dụng và nền tảng

Một vendor có thể cung cấp nhiều SDK khác nhau cho Android, iOS, web, desktop, backend và IoT. Cùng một tên sản phẩm không có nghĩa là package, quyền và hành vi giống nhau.

Ghi nhận tối thiểu:

- Package coordinate và ecosystem.
- Version được khai báo và version thực tế sau dependency resolution.
- Direct hay transitive dependency.
- Module hoặc feature được bật.
- Nền tảng, kiến trúc CPU và minimum OS/runtime.
- Native library và binary đi kèm.
- SDK có tải module hoặc config khi runtime không.
- App/service nào sử dụng SDK.
- Owner chịu trách nhiệm tích hợp và cập nhật.

### 2.2. Phát hiện SDK ngoài inventory

Đối chiếu các nguồn:

- Package manifest và lockfile.
- SBOM của build artifact.
- Mobile application package và native library inventory.
- JavaScript bundle và source map.
- Container image, binary và plugin directory.
- Build logs và dependency resolution report.
- CI cache và package registry access log.
- Runtime network telemetry.
- Mobile permission usage và app privacy manifest.
- Vendor dashboard và integration configuration.

Không chỉ tìm dependency trực tiếp. SDK có thể được kéo vào bởi SDK khác, plugin, framework hoặc build tool. Cần phân biệt direct dependency với transitive dependency và xác định component nào thực sự được đóng gói vào sản phẩm.

## 3. Trust boundary và threat model cho SDK

SDK thường chạy với quyền của process chứa nó. Khi ứng dụng import một thư viện, ranh giới tin cậy giữa mã tổ chức và mã vendor có thể trở nên mờ. Cần ghi rõ dữ liệu, quyền và hành động mà SDK có thể thực hiện.

### 3.1. Các trust boundary

- Source repository của tổ chức.
- Package registry hoặc vendor download site.
- Vendor source/build/release infrastructure.
- CI runner và dependency cache.
- Signing service và release identity.
- Application process và device permission.
- SDK backend, telemetry endpoint và remote config.
- Third-party subprocessor hoặc downstream service.
- Data store và analytics platform nhận dữ liệu từ SDK.

### 3.2. Threat scenario

| Mối đe dọa | Đường tấn công | Tác động có thể có |
|---|---|---|
| Package takeover | Chiếm maintainer hoặc account registry | Phát hành SDK độc hại |
| Dependency confusion | Resolve nhầm package cùng tên | Build tích hợp mã giả |
| Malicious update | Auto-update hoặc remote module | Thực thi hành vi mới ngoài review |
| Credential theft | SDK đọc key/token từ app | Lạm dụng API hoặc truy cập dữ liệu |
| Data exfiltration | Telemetry gửi field không cần thiết | Rò rỉ PII hoặc dữ liệu nội bộ |
| Endpoint substitution | DNS/config thay đổi destination | Gửi dữ liệu tới server giả |
| Vulnerable parser | SDK xử lý file/message không tin cậy | Crash, memory corruption hoặc code execution |
| Supply chain compromise | Vendor build/signing bị xâm nhập | Artifact độc hại có provenance giả |
| License violation | SDK có điều khoản không phù hợp | Rủi ro pháp lý và phân phối |
| Abandoned SDK | Không còn maintainer/security fix | Lỗ hổng tồn tại lâu dài |

### 3.3. Đánh giá theo mức ảnh hưởng

Ưu tiên đánh giá SDK theo:

- Mức nhạy cảm của dữ liệu có thể truy cập.
- Quyền runtime và khả năng thực thi native code.
- Phạm vi ứng dụng và số lượng người dùng bị ảnh hưởng.
- Khả năng kết nối ra ngoài và endpoint đích.
- Khả năng tự cập nhật hoặc tải code/config.
- Mức độ đặc quyền của credential.
- Mức độ quan trọng của nghiệp vụ phụ thuộc SDK.
- Khả năng thay thế, tắt hoặc rollback.

SDK analytics có thể có quyền dữ liệu rộng dù không có quyền admin; SDK native xử lý media có thể có rủi ro memory safety; SDK payment có thể tác động trực tiếp tới giao dịch. Đánh giá dựa trên hành vi và dữ liệu thực tế, không chỉ category marketing của vendor.

## 4. Vendor due diligence và nguồn gốc SDK

Trước khi tích hợp SDK, cần xác minh nhà cung cấp, nguồn phát hành và quy trình xử lý lỗ hổng. Không mặc định package tải từ registry công khai là package chính thức.

### 4.1. Xác minh vendor

- Tên pháp nhân và domain chính thức.
- Kênh phân phối và package namespace chính thức.
- Maintainer và lịch sử thay đổi ownership.
- Security contact và vulnerability disclosure policy.
- Release notes và changelog.
- Chính sách support và thời gian hỗ trợ version.
- Quy trình thông báo incident.
- Subprocessor và vị trí xử lý dữ liệu.
- Chính sách privacy, retention và deletion.
- Điều khoản license và commercial use.

### 4.2. Xác minh nguồn package

Tải SDK từ registry hoặc vendor endpoint được phê duyệt. Kiểm tra package coordinate, publisher identity, version, checksum và signature nếu có. Với binary tải trực tiếp, ghi URL, timestamp, digest, signer và evidence xác minh.

Không dùng file SDK được chia sẻ qua email, chat, drive cá nhân hoặc mirror không xác minh làm nguồn production. Nếu vendor cung cấp nhiều kênh như Maven, CocoaPods, Swift Package Manager, npm hoặc tải ZIP, chọn kênh có metadata và provenance tốt nhất, sau đó pin nguồn.

### 4.3. Maintainer và ownership change

Theo dõi thay đổi maintainer, publisher, signing certificate, domain và repository. Một package có lịch sử tốt vẫn có thể bị chiếm quyền phát hành. Thay đổi ownership hoặc signing identity cần được review trước khi tự động chấp nhận release mới.

## 5. Package integrity, signature và provenance

Digest xác định nội dung package; signature xác minh package được ký bởi identity có thể tin cậy theo policy. Provenance mô tả package được tạo từ source và builder nào.

### 5.1. Integrity

- Tính hoặc xác minh SHA-256 digest khi tải và lưu artifact.
- Ghi digest vào dependency inventory hoặc release record.
- So sánh digest khi cache, replicate và promote.
- Pin version và checksum trong lockfile/package verification.
- Phát hiện cùng coordinate/version nhưng nội dung thay đổi.
- Không dùng filename hoặc tag làm bằng chứng integrity.

### 5.2. Signature verification

Kiểm tra:

- Signature có hợp lệ với package bytes không.
- Certificate chain hoặc key có được tin cậy không.
- Signer identity có khớp vendor/package namespace không.
- Signing key còn hiệu lực và không bị revoke không.
- Signature có được tạo qua release process được công bố không.
- Artifact subject/digest có khớp package được tích hợp không.

Một signature hợp lệ chỉ chứng minh artifact được ký bởi một identity có private key tương ứng. Nếu vendor signing key hoặc release pipeline bị compromise, signature vẫn có thể hợp lệ về mặt mật mã. Cần đánh giá signer identity, provenance và release context.

### 5.3. Provenance và attestation

Provenance nên liên kết:

- Package name/version và digest.
- Source repository và immutable commit.
- Build system, workflow và builder identity.
- Toolchain, dependency và build parameters.
- Release event và signer.
- SBOM hoặc component inventory.
- Security scan và policy result nếu có.

Nếu vendor không cung cấp provenance, ghi nhận đây là khoảng trống và tăng cường kiểm soát khác như pin digest, kiểm tra binary, sandbox, review release notes và hạn chế quyền runtime. Không tự tạo provenance thay vendor bằng cách ghi lại URL tải file.

## 6. Dependency graph và transitive SDK

SDK có thể kéo theo nhiều package phụ thuộc. Một SDK được review không có nghĩa tất cả dependency của nó đã được review. Cần dựng dependency graph và xác định các component có khả năng ảnh hưởng runtime.

### 6.1. Direct và transitive dependency

- Direct dependency: ứng dụng khai báo trực tiếp.
- Transitive dependency: được kéo vào bởi một dependency khác.
- Optional dependency: chỉ được dùng khi feature hoặc platform cụ thể bật.
- Build-time dependency: chạy trong quá trình build, có thể không được đóng gói.
- Runtime dependency: được đưa vào artifact và chạy trong ứng dụng.

Build-time dependency vẫn có thể có quyền đọc source, secret và cache trong CI. Không loại nó khỏi threat model chỉ vì nó không có mặt trong binary cuối cùng.

### 6.2. Dependency graph review

- Xác định version thực tế từ lockfile.
- Ghi dependency path từ application tới SDK.
- Tìm package trùng tên hoặc namespace tương tự.
- Kiểm tra version range rộng.
- Kiểm tra dependency không còn được duy trì.
- Đánh giá native transitive library và platform-specific artifact.
- Phát hiện duplicate version và class/library conflict.
- Theo dõi dependency được tải từ nhiều registry.

### 6.3. Pinning và lockfile

Dùng lockfile và version constraint phù hợp với ecosystem. Tránh range không giới hạn cho dependency nhạy cảm. Lockfile cần được review khi thay đổi; pipeline production nên dùng chế độ frozen/locked để không tự giải quyết version mới ngoài review.

Pinning giúp tái lập build nhưng không thay thế việc cập nhật bảo mật. Cần quy trình chủ động nâng version khi có bản vá.

## 7. Quyền runtime và capability minimization

SDK thường chạy trong cùng process với ứng dụng và có thể gọi API mà process được phép. Cần đánh giá permission/capability thật sự cần cho use case.

### 7.1. Mobile SDK

Rà soát quyền:

- Camera và microphone.
- Location foreground/background.
- Contacts, calendar và photo library.
- Bluetooth, nearby devices và local network.
- Motion/activity sensors.
- Notifications và device identifiers.
- Clipboard, file access và storage.
- Background execution và task scheduling.

Chỉ yêu cầu permission khi người dùng kích hoạt chức năng cần thiết. Không cấp quyền rộng chỉ vì SDK có thể dùng tới trong một feature không được bật. Kiểm tra cả permission do ứng dụng khai báo và hành vi SDK thực tế.

### 7.2. Browser/web SDK

- Giới hạn quyền đọc DOM và browser storage.
- Không expose secret hoặc privileged token trong JavaScript bundle.
- Kiểm tra cookie, localStorage, sessionStorage và IndexedDB access.
- Rà soát Content Security Policy và allowed script origin.
- Hạn chế third-party script và dynamic code loading.
- Xác định SDK có đọc form field hoặc page content không.
- Kiểm soát iframe, postMessage origin và callback.
- Không để SDK truy cập trang admin hoặc dữ liệu nhạy cảm ngoài mục đích.

JavaScript SDK chạy trong origin của ứng dụng có thể truy cập DOM và dữ liệu mà page có quyền đọc. Public API key có thể được thiết kế để nhúng vào client, nhưng cần giới hạn domain, API scope, quota và không dùng thay secret backend.

### 7.3. Backend/server SDK

- Dùng service identity riêng cho SDK integration.
- Giới hạn quyền database, object storage và cloud API.
- Hạn chế filesystem và subprocess.
- Giới hạn network egress tới vendor endpoint.
- Chạy process/container với quyền tối thiểu.
- Không truyền credential của toàn hệ thống vào SDK nếu chỉ cần scope nhỏ.
- Tách integration service nếu SDK có quyền cao hoặc độ tin cậy thấp.

### 7.4. Native code và FFI

SDK có native library hoặc foreign function interface có thể gây rủi ro memory safety, ABI mismatch và crash. Xác minh architecture, binary origin, symbol, code signing và compatibility. Không tải native module động từ nguồn không được xác minh.

## 8. Data access, minimization và privacy

SDK chỉ nên nhận dữ liệu cần thiết cho mục đích đã được phê duyệt. Dữ liệu có thể được gửi qua API call, automatic instrumentation, event listener, crash report hoặc background telemetry.

### 8.1. Data inventory

Với mỗi SDK, ghi:

- Data element được đọc hoặc tạo.
- Nguồn dữ liệu và chủ thể liên quan.
- Mục đích xử lý.
- Có gửi tới vendor hay không.
- Destination và region.
- Retention và deletion.
- Subprocessor/recipient.
- Consent hoặc legal basis theo policy.
- Có thể disable, redact hoặc aggregate không.

### 8.2. Data minimization

- Chỉ gửi field cần thiết.
- Tắt automatic collection không cần.
- Redact token, password, email, phone và payment data.
- Không gửi toàn bộ URL nếu query string có dữ liệu nhạy cảm.
- Không đưa document, prompt hoặc nội dung user vào telemetry mặc định.
- Dùng pseudonymous identifier khi phù hợp.
- Aggregate event trước khi gửi nếu use case cho phép.
- Giới hạn retention và access ở vendor dashboard.

### 8.3. Consent và user choice

SDK analytics, ads, location hoặc tracking cần tuân thủ consent và preference của người dùng theo yêu cầu pháp lý/chính sách. Không khởi tạo collection trước khi trạng thái consent được xác định nếu policy yêu cầu opt-in. Khi người dùng rút consent, xác minh SDK ngừng thu thập và không tiếp tục gửi queue dữ liệu đã lưu ngoài policy.

### 8.4. Data deletion

Xác định cách xóa dữ liệu ở SDK local storage, vendor backend, analytics export và backup. Gỡ SDK khỏi ứng dụng không tự xóa dữ liệu đã gửi. Cần biết vendor có hỗ trợ deletion API, retention control và xác nhận hoàn tất hay không.

## 9. Telemetry, analytics và crash reporting

Nhiều SDK tự thu thập telemetry để cải thiện dịch vụ hoặc hỗ trợ debugging. Đây là hành vi cần review riêng.

Cần kiểm tra:

- Event tự động được bật khi khởi tạo.
- Device ID, advertising ID và installation ID.
- IP address, approximate location và locale.
- Screen/view name và navigation path.
- Crash stack trace, breadcrumb và log buffer.
- Memory snapshot, attachment và diagnostic bundle.
- Network request metadata và response code.
- User property và custom event.
- Session replay, screen capture hoặc interaction tracking.
- Data sampling và batching.
- Offline queue và retry sau khi reconnect.

Không giả định tùy chọn "disable analytics" tắt mọi telemetry. Đọc cấu hình và test network behavior để xác định event thực sự được gửi. Kiểm tra SDK có thu thập dữ liệu trước khi initialization/configuration hoàn tất không.

### 9.1. Crash report

Crash report có thể chứa stack trace, source path, method name, request context, memory value hoặc breadcrumb. Không đính kèm raw request/response, token hay user input nhạy cảm. Dùng scrubber trước khi gửi và xác minh scrubber áp dụng cho cả automatic event lẫn custom event.

### 9.2. Session replay và screen capture

Session replay có thể ghi form, thao tác và nội dung giao diện. Mask field nhạy cảm ở nguồn, không chỉ ở dashboard. Kiểm tra các màn hình đăng nhập, thanh toán, hồ sơ cá nhân và trang quản trị có được loại trừ. Xác minh mask không bị mất khi UI thay đổi.

## 10. Network egress và endpoint control

SDK có thể tạo kết nối tới vendor API, telemetry, CDN, remote config, crash collector hoặc endpoint tải module. Cần lập danh sách host và protocol theo từng feature.

### 10.1. Endpoint inventory

Ghi nhận:

- Hostname/FQDN và domain owner.
- Port và protocol.
- Direction và connection trigger.
- Data category được gửi/nhận.
- Region hoặc data residency.
- TLS certificate và validation.
- Redirect/CDN behavior.
- Proxy requirement.
- Endpoint thay đổi theo remote config hay không.
- Fallback host và retry behavior.

### 10.2. Egress allowlist

Với backend hoặc workload có thể kiểm soát network, giới hạn egress tới domain/service cần thiết. Tránh allowlist wildcard domain rộng khi SDK chỉ cần một số endpoint. Theo dõi DNS change và certificate rotation; không chỉ pin IP nếu vendor dùng CDN hoặc dynamic endpoint.

Trên mobile/web client, egress thường khó kiểm soát tuyệt đối bằng firewall. Có thể giảm rủi ro bằng CSP, platform network security config, domain allowlist ở proxy, certificate validation và review SDK endpoint behavior.

### 10.3. Redirect và endpoint substitution

Kiểm tra SDK có theo redirect tới host khác không, có nhận endpoint từ remote config hay response không, và có cho phép caller truyền URL tùy ý không. Không để untrusted input điều khiển destination. Với backend SDK, hạn chế SSRF bằng egress policy và destination allowlist.

## 11. Credential, API key và token

SDK có thể dùng API key, OAuth client, access token, refresh token, certificate hoặc device credential. Phải phân biệt public identifier có thể nhúng trong client với secret có quyền xác thực.

### 11.1. Public key và secret

Một số vendor gọi mọi credential là API key. Cần xác định key nào được thiết kế public và key nào phải giữ bí mật. Public key cần giới hạn domain/package, API scope, quota và abuse protection. Secret key không được nhúng trong mobile app, JavaScript bundle, desktop binary hoặc container image.

### 11.2. Credential handling

- Lưu secret backend trong secret manager.
- Cấp token ngắn hạn theo least privilege.
- Ràng buộc OAuth scope và audience.
- Không ghi token vào log hoặc crash report.
- Không truyền credential qua query string.
- Rotate/revoke khi nghi ngờ compromise.
- Hạn chế refresh token và lưu trữ an toàn.
- Tách credential theo environment và integration.
- Kiểm tra SDK có cache credential trong plaintext không.

### 11.3. Token delegation

Không chuyển credential của người dùng hoặc service vào SDK nếu SDK không cần. Nếu SDK gọi thay mặt user, dùng cơ chế delegation có scope, audience, expiry và consent phù hợp. Backend nên giữ secret của vendor và cung cấp API trung gian cho client khi cần bảo vệ credential.

## 12. Remote configuration, feature flags và dynamic code

Một số SDK nhận remote configuration để thay đổi behavior mà không cần phát hành app mới. Remote config có thể điều khiển endpoint, feature, collection, sampling hoặc experiment. Một số hệ thống còn tải script, plugin, model hoặc code module trong runtime.

### 12.1. Remote config trust

- Xác thực nguồn config và TLS.
- Kiểm tra signature/integrity nếu nền tảng hỗ trợ.
- Giới hạn field/setting được phép thay đổi.
- Không cho remote config bật permission hoặc data collection vượt consent.
- Không cho config chọn arbitrary URL hoặc code source.
- Version hóa, audit và rollback config.
- Theo dõi thay đổi bất thường và rollout percentage.
- Xác minh config cache và behavior offline.

### 12.2. Dynamic code loading

Dynamic code làm thay đổi bề mặt thực thi sau khi ứng dụng đã được review. Không cho SDK tải executable code từ nguồn không được xác minh hoặc vượt policy của nền tảng. Nếu feature cần plugin/module, cần signature verification, source allowlist, compatibility check, sandbox và approval. Đánh giá cả model file hoặc script có thể điều khiển behavior.

### 12.3. Feature flag

Feature flag có thể kích hoạt code path chưa được kiểm thử hoặc tăng data collection. Flag nhạy cảm cần authorization, audit, rollout limit và kill switch. Không để client tự gửi flag state có thể làm thay đổi quyền nghiệp vụ hoặc security control.

## 13. SDK update, version pinning và release management

SDK update có thể sửa lỗ hổng nhưng cũng có thể thay đổi API, permission, telemetry, endpoint hoặc behavior. Cần có quy trình update có thể lặp lại và rollback.

### 13.1. Version policy

- Pin version rõ ràng cho production.
- Dùng lockfile và frozen dependency resolution.
- Review changelog, release notes và breaking changes.
- Theo dõi security advisory và end-of-life.
- Tránh tự động cập nhật mọi version mới trong production.
- Tách update patch/minor/major theo risk.
- Ghi resolved version và digest trong build record.

### 13.2. Update review

Mỗi update cần xem:

- Package source, publisher và signature.
- Diff của source hoặc binary nếu có.
- Dependency tree mới.
- Permission và manifest change.
- Endpoint/telemetry change.
- Native binary và architecture.
- License change.
- CVE fixed/introduced.
- Provenance/SBOM mới.
- Compatibility và rollback plan.

### 13.3. Staged rollout

Triển khai theo dev, test, staging, canary rồi production. Theo dõi crash, latency, network egress, data event và permission. Có thể dùng kill switch hoặc feature flag để tắt integration nếu SDK có hành vi bất thường.

### 13.4. Rollback

Giữ artifact/version trước đó đã được xác minh. Rollback cần pin đúng package version/digest và kiểm tra schema/config compatibility. Nếu version bị compromise, không quay lại version cũ mà không đánh giá lỗ hổng hoặc nguyên nhân.

## 14. CI/CD và build isolation

Dependency resolution và SDK build có thể thực thi script, plugin hoặc native build step. Vì vậy, SDK phải được xem như code không tin cậy trong CI cho tới khi được xác minh.

Kiểm soát:

- Dùng ephemeral runner cho build.
- Không cấp production secret trong bước tải/cài dependency.
- Tách pull request không tin cậy khỏi release credential.
- Giới hạn egress tới registry/vendor endpoint được duyệt.
- Dùng lockfile và cache tách theo trust domain.
- Pin builder image và toolchain.
- Quét package trước khi đưa vào build.
- Kiểm tra install/build script và native build phase.
- Không chạy binary SDK từ cache chưa xác minh.
- Ghi source, version, digest và build identity vào provenance.

### 14.1. Cache poisoning

Cache dependency có thể bị đầu độc nếu nhiều pipeline trust khác nhau dùng chung cache hoặc cache key không bao gồm platform/lockfile/version phù hợp. Tách cache giữa fork/untrusted PR và protected release. Xác minh digest trước khi dùng artifact cache; không xem cache là nguồn gốc đáng tin cậy.

### 14.2. Reproducible build

Cố gắng tái lập build với version, toolchain và dependency đã pin. So sánh digest hoặc build output theo khả năng. Với SDK binary đóng, ghi rõ rằng source-level reproducibility không thể kiểm chứng và bổ sung kiểm tra binary/provenance.

## 15. Web SDK và third-party JavaScript

Web SDK thường được thêm qua package manager hoặc script tag. Nếu tải trực tiếp script từ CDN, ứng dụng có thể nhận code mới khi vendor cập nhật.

### 15.1. Package-managed SDK

- Pin version và lockfile.
- Bundle trong build artifact đã review.
- Quét dependency và source map.
- Kiểm tra dynamic import và runtime download.
- Review tree-shaking và optional module.
- Không expose server secret trong bundle.
- Kiểm tra CSP và allowed connect/script origins.

### 15.2. Script từ CDN

Nếu dùng script bên ngoài:

- Ưu tiên version URL bất biến.
- Dùng Subresource Integrity khi CDN và resource phù hợp hỗ trợ.
- Đặt CSP script-src/connect-src rõ ràng.
- Hạn chế quyền script theo origin.
- Review redirect và cache behavior.
- Theo dõi thay đổi content hash.
- Có phương án fallback/disable nếu vendor endpoint bị compromise.

SRI có thể giúp xác minh nội dung script đúng hash đã khai báo, nhưng không phù hợp với resource thay đổi liên tục hoặc script được tải động mà không có integrity metadata. Không dùng wildcard CSP để khắc phục lỗi tích hợp nếu chưa đánh giá.

### 15.3. Browser storage và DOM

SDK có thể đọc DOM, form, cookie hoặc browser storage trong cùng origin. Hạn chế dữ liệu nhạy cảm ở client, dùng HttpOnly/Secure/SameSite cookie phù hợp và không đặt bearer secret trong localStorage nếu có phương án an toàn hơn. Kiểm tra SDK có thêm event listener hoặc intercept network request không.

## 16. Mobile SDK: Android và iOS

Mobile SDK thường được đóng gói cùng ứng dụng và có thể yêu cầu permission, background execution hoặc native capability. Cần review manifest, entitlements, privacy declaration và network behavior.

### 16.1. Android

Rà soát:

- AndroidManifest merge và permission do SDK thêm.
- Exported Activity/Service/Receiver/Provider.
- Intent filter và deep link.
- Network Security Config và cleartext traffic.
- ContentProvider authority và file sharing.
- WebView bridge và JavaScript interface.
- Native .so library và ABI.
- Background service, JobScheduler và WorkManager.
- Gradle plugin, build script và transitive dependency.
- ProGuard/R8 rules và reflection.

SDK không nên tự thêm exported component hoặc permission không cần thiết. Kiểm tra merged manifest của build cuối, vì dependency có thể thay đổi manifest ngoài file ứng dụng.

### 16.2. iOS

Rà soát:

- Info.plist usage description và privacy manifest.
- Entitlements và capability.
- URL scheme, universal link và callback.
- Keychain access group.
- App Transport Security exception.
- Background mode và push notification.
- Framework/dylib và architecture.
- Swift Package/CocoaPods dependency.
- Privacy tracking declaration và required reason API.
- SDK initialization trước consent.

Kiểm tra archive cuối và entitlements thực tế. Không chỉ review project setting trước khi build.

### 16.3. Device identifier và advertising

SDK analytics/ads có thể đọc advertising identifier, vendor identifier hoặc tạo installation ID. Xác minh mục đích, consent, reset behavior, platform policy và data retention. Không kết hợp identifier để tái nhận diện người dùng trái policy.

## 17. Backend SDK và cloud integration

Backend SDK có thể có quyền truy cập cloud account, database, message broker, storage hoặc identity provider. Đây là rủi ro lớn nếu credential có scope rộng.

Cần:

- Dùng workload identity thay access key dài hạn khi hỗ trợ.
- Tách service account theo SDK/use case.
- Chỉ cấp API action/resource cần thiết.
- Giới hạn region, bucket, database hoặc namespace.
- Hạn chế network egress và DNS.
- Đặt timeout, retry budget và circuit breaker.
- Không cho SDK tự động follow redirect tới arbitrary host.
- Không log request/response nhạy cảm.
- Theo dõi SDK version và API permission changes.

Nếu SDK chỉ cần upload một loại object, không cấp quyền quản trị toàn bucket hoặc toàn account. Nếu SDK có quyền gọi API thay mặt user, xác minh authorization ở server trước khi chuyển tiếp.

## 18. AI/ML SDK và model integration

AI SDK có thể gửi prompt, document, embedding, image, audio hoặc telemetry tới vendor. Model runtime hoặc plugin có thể xử lý dữ liệu và tạo output ảnh hưởng tới ứng dụng.

Cần:

- Phân loại prompt, attachment và output.
- Xác định dữ liệu có được lưu hoặc dùng để cải thiện model không.
- Xác minh region, retention và subprocessor.
- Không gửi secret hoặc dữ liệu ngoài purpose.
- Giới hạn tool/function mà SDK được gọi.
- Kiểm tra model download, checksum và signature.
- Bảo vệ vector store credential và endpoint.
- Validate output trước khi dùng trong quyết định nghiệp vụ.
- Không coi output từ model là trusted command hoặc policy.
- Theo dõi version model và remote configuration.

Nếu SDK hỗ trợ function calling hoặc plugin, chỉ đăng ký tool được allowlist và kiểm tra authorization ở backend. Không để model output tự quyết định quyền truy cập.

## 19. SDK vendor, subprocessor và contractual controls

Technical controls cần đi cùng đánh giá vendor và điều khoản sử dụng. SDK có thể chuyển dữ liệu tới vendor hoặc subprocessor khác.

Xác minh:

- Data processing agreement khi cần.
- Purpose limitation và data category.
- Data residency và cross-border transfer.
- Subprocessor list và thông báo thay đổi.
- Retention/deletion và backup.
- Encryption và access control.
- Incident notification timeline.
- Vulnerability disclosure và patch SLA.
- Security audit/certification evidence.
- Business continuity và end-of-life notice.
- License, attribution và redistribution rights.
- Quyền audit hoặc yêu cầu evidence theo hợp đồng.

Chứng nhận vendor là một bằng chứng trong đánh giá, không thay thế review SDK cụ thể và data flow thực tế. Một vendor có hệ thống bảo mật tốt vẫn có thể phát hành SDK có permission hoặc telemetry không phù hợp với ứng dụng.

## 20. License và legal review

SDK có thể có license open source, commercial, source-available hoặc điều khoản riêng. License ảnh hưởng cách phân phối binary, modification, attribution, source disclosure và commercial use.

Cần:

- Xác định license của SDK và transitive dependencies.
- Kiểm tra license file và notice.
- Ghi nghĩa vụ attribution/copyright.
- Review copyleft hoặc linking obligation.
- Kiểm tra redistribution và sublicensing.
- Đánh giá export restriction hoặc usage restriction nếu có.
- Theo dõi license change giữa các version.
- Có owner xử lý exception.

Không suy luận license chỉ từ tên repository hoặc package registry metadata. Lưu bản license/terms áp dụng cho version cụ thể.

## 21. Vulnerability management và security advisory

SDK có thể có CVE trong chính package hoặc dependency transitive. Vendor có thể phát hành advisory qua website, mailing list, Git repository hoặc package registry.

Cần:

- Theo dõi advisory của vendor và ecosystem.
- Scan SBOM theo digest/version.
- Đánh giá exploitability và reachable code.
- Xác định ứng dụng và release đang dùng version bị ảnh hưởng.
- Ưu tiên lỗ hổng có exploit công khai hoặc ảnh hưởng dữ liệu/credential.
- Có SLA nâng version theo severity.
- Ghi exception với owner và expiry.
- Kiểm tra bản vá đã được vendor release có signature/provenance hợp lệ.
- Theo dõi end-of-life và unsupported version.

Không chỉ dựa vào CVE scanner. SDK binary đóng có thể thiếu metadata; cần vendor advisory, binary inventory và runtime evidence.

### 21.1. Vendor không phát hành bản vá

Nếu vendor không hỗ trợ hoặc chưa vá, lựa chọn gồm disable feature, giảm permission, chặn endpoint, cô lập integration, thay thế SDK hoặc chấp nhận exception có thời hạn với compensating control. Ghi rõ risk owner và điều kiện xem xét lại.

## 22. SDK behavior monitoring và runtime detection

Static review không thể phát hiện hết hành vi SDK trong mọi feature/configuration. Cần quan sát runtime trong môi trường test và production theo policy.

Các tín hiệu nên theo dõi:

- DNS lookup và outbound destination mới.
- TLS certificate/hostname thay đổi.
- Data volume và event type gửi đi.
- Permission access và background activity.
- File/system access bất thường.
- SDK version hoặc module được tải.
- Remote config và feature flag change.
- Crash, CPU, memory và battery impact.
- Unexpected retry hoặc request burst.
- API scope/credential usage.
- Telemetry sau khi user opt-out.
- Unexpected endpoint hoặc region.

### 22.1. Runtime baseline

Tạo baseline theo SDK version, feature và environment. Khi nâng version, so sánh endpoint, request count, payload category, permission và behavior. Không chỉ dựa vào hostname; domain vendor có thể dùng CDN hoặc subdomain thay đổi. Ghi certificate, DNS ownership, request metadata và data classification.

### 22.2. Kill switch

Với SDK quan trọng, thiết kế cách tắt integration hoặc feature từ server/config đã được bảo vệ. Kill switch cần fail-safe: khi remote config không khả dụng, ứng dụng không tự bật lại collection hoặc mở quyền ngoài policy. Tắt SDK có thể ảnh hưởng nghiệp vụ, vì vậy cần xác định fallback và owner.

## 23. SDK removal và decommission

Gỡ SDK cần xóa cả dependency và side effect còn tồn tại.

Checklist:

- Xóa direct dependency và kiểm tra transitive dependency còn lại.
- Gỡ plugin/build phase và code generator.
- Xóa permission, entitlement và manifest component không còn cần.
- Xóa API key, token và certificate.
- Gỡ endpoint khỏi egress allowlist/CSP.
- Xóa remote config và feature flag.
- Xác minh không còn telemetry hoặc background job.
- Xóa local cache/data theo policy.
- Yêu cầu vendor xử lý dữ liệu đã gửi nếu cần.
- Cập nhật SBOM, inventory và release record.
- Kiểm tra binary cuối không còn SDK code.
- Thu hồi integration credential và quyền vendor.

Không chỉ xóa import trong source. SDK có thể còn trong transitive dependency, static library, native binary, script bundle hoặc generated code.

## 24. Logging, audit và monitoring

Ghi nhận hoạt động liên quan tới việc thêm, cập nhật, cấu hình và sử dụng SDK mà không lưu secret hoặc payload nhạy cảm.

Sự kiện nên theo dõi:

- SDK/package added, removed hoặc version changed.
- Registry/source/maintainer change.
- Digest/signature/provenance verification result.
- Permission/manifest/entitlement change.
- New network endpoint hoặc domain.
- API key/token issue, rotate và revoke.
- Remote config/feature flag update.
- Data collection/consent configuration change.
- Vulnerability finding, exception và patch.
- Vendor advisory và incident notification.
- SDK disable/rollback/removal.
- CI build identity và dependency resolution.

### 24.1. Metrics hữu ích

| Chỉ số | Mục đích |
|---|---|
| SDK count by application | Theo dõi phạm vi dependency |
| Unapproved SDK count | Phát hiện tích hợp ngoài quy trình |
| SDK version age | Phát hiện dependency lỗi thời |
| Vulnerable SDK instances | Xác định ứng dụng bị ảnh hưởng |
| Signature/provenance failures | Phát hiện nguồn package không tin cậy |
| New permissions by release | Phát hiện capability expansion |
| New outbound domains | Phát hiện endpoint drift |
| Telemetry event volume | Phát hiện data collection bất thường |
| Credential age and rotation status | Theo dõi secret hygiene |
| SDK crash/error rate | Theo dõi stability sau update |
| Remote config changes | Phát hiện behavior change |
| Unsupported/EOL SDK count | Theo dõi vendor support risk |
| Removal completion status | Xác minh decommission |

Không đưa user ID, token hoặc raw payload vào metric label. Dùng SDK name/version, app ID nội bộ đã được phê duyệt, environment và event category có cardinality giới hạn.

## 25. Ví dụ: tích hợp SDK analytics vào ứng dụng mobile

Một ứng dụng mobile muốn dùng SDK analytics để đo số lần mở màn hình và lỗi ứng dụng. SDK chạy trong process của ứng dụng, có thể tạo installation ID và gửi event tới vendor.

| Thành phần | Quyết định | Kiểm soát |
|---|---|---|
| SDK package | Chọn package chính thức | Pin version, verify source/digest |
| Initialization | Chỉ sau consent theo policy | Consent gate và test startup |
| Event | Screen category và error code | Allowlist event/field |
| Identifier | Pseudonymous installation ID | Không gửi account/email mặc định |
| Network | Vendor collection endpoint | TLS, endpoint inventory |
| Credential | Public client key nếu vendor thiết kế như vậy | Domain/app restriction, quota |
| Update | Review release mới trước rollout | Changelog, scan, staged rollout |
| Removal | Tắt integration và gỡ package | Revoke key, xóa permission/data theo policy |

Quy trình tham chiếu:

1. Product owner xác định mục đích analytics và event tối thiểu.
2. Security/privacy review đánh giá data category, consent và vendor terms.
3. Developer thêm package từ registry chính thức với version pin.
4. CI xác minh lockfile, digest, SBOM và vulnerability policy.
5. Team review permission, initialization, auto-collection và endpoint.
6. SDK được khởi tạo sau khi trạng thái consent phù hợp đã được xác định.
7. Chỉ event nằm trong allowlist được gửi; field nhạy cảm được redact ở nguồn.
8. QA kiểm tra network traffic, offline queue, opt-out và data deletion behavior.
9. Rollout canary và theo dõi endpoint, event volume, crash và battery impact.
10. Nếu có hành vi ngoài policy, tắt feature/integration, revoke credential và điều tra.

Nếu SDK bắt đầu gửi raw URL hoặc device identifier mới sau một bản cập nhật, inventory và runtime baseline giúp phát hiện thay đổi. Việc disable collection cần được xác minh bằng network capture và vendor configuration, không chỉ dựa trên dashboard toggle.

## 26. Mẫu hồ sơ kiểm soát third-party SDK

YAML sau minh họa inventory cho một SDK analytics. Các giá trị cần thay bằng cấu hình đã xác minh.

~~~yaml
third_party_sdk:
  id: mobile-analytics-sdk
  owner: mobile-platform-team
  vendor:
    name: approved-vendor
    package_source: approved-registry
    security_contact: vendor-security-channel
    support_status: supported
  integration:
    application: customer-mobile-app
    platforms:
      - android
      - ios
    purpose: aggregate_product_usage
    initialization: after_consent_evaluation
    version_policy: pinned_and_reviewed
  artifact:
    coordinate: vendor.analytics.sdk
    version: policy_approved_version
    digest: verified_sha256_reference
    signature: required_when_available
    provenance: reviewed_or_gap_recorded
    sbom: required
  permissions:
    camera: false
    microphone: false
    location: false
    contacts: false
    background_access: policy_defined
  data:
    classification: internal_or_policy_defined
    allowed_events:
      - screen_category
      - application_error_code
    prohibited_fields:
      - password
      - access_token
      - payment_data
      - raw_user_identifier
    consent_gate: required
    retention: vendor_policy_reviewed
  network:
    allowed_endpoints:
      - approved-analytics-domain
    tls: required
    endpoint_change_review: required
  credentials:
    key_reference: managed_client_key_reference
    scope: application_restricted
    rotation: required
  operations:
    vulnerability_monitoring: required
    runtime_baseline: required
    remote_config_audit: required
    kill_switch: available
    removal_runbook: documented
  review:
    last_verified: "2026-11-28"
    test_suite: third-party-sdk-security
~~~

Các trường như consent_gate, allowed_events, endpoint_change_review và runtime_baseline là metadata kiểm soát tham chiếu, không phải schema chuẩn của SDK vendor. Cần ánh xạ sang code, platform manifest, vendor console, CI policy và runtime monitoring.

## 27. Kiểm thử third-party SDK trong phạm vi được duyệt

Kiểm thử dùng ứng dụng, SDK version, tài khoản test, dữ liệu tổng hợp và endpoint được cấp. Không gửi dữ liệu người dùng thật tới vendor sandbox hoặc production nếu chưa có approval; không thay credential hay bật collection ngoài scope.

### 27.1. Inventory và provenance

- Xác định direct/transitive SDK dependency.
- Đối chiếu version với lockfile và SBOM.
- Xác minh package source, publisher và digest.
- Kiểm tra signature/provenance theo khả năng vendor.
- Kiểm tra maintainer, release notes và security advisory.
- Xác định SDK có tải module/config runtime không.

### 27.2. Permission và data access

- Đối chiếu permission/entitlement trước và sau tích hợp.
- Kiểm tra SDK chỉ truy cập capability cần thiết.
- Dùng dữ liệu tổng hợp để kiểm tra event và payload.
- Xác minh token, PII và secret không bị gửi.
- Kiểm tra auto-collection và background collection.
- Xác minh consent/opt-out được tôn trọng.
- Kiểm tra crash report, breadcrumb và attachment masking.

### 27.3. Network và credential

- Ghi hostname, protocol, port và data category.
- Xác minh TLS và certificate validation.
- Kiểm tra redirect và remote endpoint change.
- Xác minh public key/client key có restriction phù hợp.
- Kiểm tra secret không có trong client bundle hoặc binary.
- Xác minh egress policy và CSP/network security config.
- Kiểm tra SDK không gửi dữ liệu sau khi feature bị tắt.

### 27.4. Runtime behavior

- So sánh network traffic trước/sau tích hợp.
- Quan sát file, storage, background task và permission usage.
- Kiểm tra retry, offline queue và batching.
- Quan sát CPU, memory, battery và crash.
- Kiểm tra remote config và feature flag change.
- Xác minh SDK không tải code ngoài policy.
- Kiểm tra behavior khi endpoint unavailable hoặc certificate invalid.

### 27.5. Update và removal

- Kiểm tra version update trong branch test.
- So sánh dependency tree, permission, endpoint và data behavior.
- Xác minh rollback về version đã được phê duyệt.
- Thử revoke credential trong môi trường test.
- Gỡ SDK và kiểm tra binary/manifest không còn component.
- Xác minh background task và telemetry đã dừng.
- Cập nhật inventory và SBOM sau removal.

### 27.6. Điều kiện dừng

Dừng kiểm thử nếu SDK gửi dữ liệu thật không được phép, truy cập permission ngoài scope, tải code từ endpoint không xác minh, credential bị lộ, hoặc test gây tác động tới giao dịch/dữ liệu production. Ghi application ID, SDK/version, principal, endpoint, data category, thời điểm và kết quả; không lưu secret hoặc payload nhạy cảm. Báo đầu mối theo Rules of Engagement.

## 28. Sai lầm thường gặp

**Chỉ review SDK API được gọi.** SDK có thể thu thập telemetry, chạy background task hoặc tải remote config. Review behavior toàn bộ package và runtime.

**Tin package vì nằm trên registry phổ biến.** Package takeover hoặc dependency confusion vẫn có thể xảy ra. Xác minh namespace, publisher, digest và provenance.

**Cấp toàn bộ permission mà SDK yêu cầu.** SDK có thể yêu cầu quyền vượt use case. Chỉ cấp capability tối thiểu và kiểm tra hành vi thực tế.

**Đưa secret vào mobile hoặc JavaScript client.** Binary và bundle có thể bị phân tích. Giữ secret ở backend và dùng token scope ngắn hạn.

**Không kiểm tra telemetry mặc định.** SDK có thể tự gửi identifier, URL hoặc crash context. Kiểm tra network payload và tắt collection không cần.

**Chỉ dùng dashboard toggle để chứng minh opt-out.** SDK có thể còn queue hoặc background event. Kiểm tra traffic sau khi opt-out và behavior offline.

**Cho phép SDK tự cập nhật không review.** Update có thể thay permission, endpoint và code. Pin version, review release và staged rollout.

**Tin chữ ký là đủ.** Signer có thể bị compromise hoặc không đúng vendor identity. Verify identity, provenance và release context.

**Bỏ qua transitive dependency.** SDK có thể kéo thư viện native hoặc parser vulnerable. Dùng SBOM và dependency graph.

**Dùng chung credential giữa các ứng dụng.** Một app bị compromise có thể ảnh hưởng toàn bộ integration. Tách key/token theo app và environment.

**Không giới hạn network egress.** SDK có thể liên hệ endpoint ngoài dự kiến. Inventory destination và áp dụng allowlist phù hợp.

**Không đánh giá vendor/subprocessor.** Dữ liệu có thể được chuyển tiếp hoặc lưu ở region khác. Review terms, data flow và retention.

**Không có kill switch hoặc removal plan.** Khi vendor bị compromise, tổ chức khó dừng collection nhanh. Chuẩn bị disable, revoke và decommission runbook.

**Chỉ scan khi thêm SDK.** CVE mới và vendor advisory có thể xuất hiện sau release. Theo dõi version và rescan định kỳ.

**Gỡ import nhưng giữ binary và credential.** SDK có thể còn trong bundle, native library hoặc transitive dependency. Xác minh artifact cuối và thu hồi credential.

## 29. Quy trình rà soát third-party SDK

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê SDK direct/transitive trong ứng dụng, service, plugin và build tooling.
2. Ghi vendor, purpose, owner, package source, version, digest và platform.
3. Xác minh maintainer, release channel, signature, provenance và SBOM.
4. Vẽ dependency graph và xác định build-time/runtime component.
5. Rà soát permission, capability, API scope và credential.
6. Phân loại dữ liệu SDK đọc, tạo, lưu và gửi; kiểm tra consent và retention.
7. Kiểm kê endpoint, TLS, redirect, remote config và dynamic code.
8. Review vendor security contact, advisory, subprocessor, license và support lifecycle.
9. Kiểm tra CI isolation, lockfile, cache, scanning và provenance.
10. So sánh runtime behavior với baseline: network, data event, permission và resource use.
11. Đánh giá vulnerability, exception, update, rollback, kill switch và removal plan.
12. Thực hiện controlled tests với dữ liệu tổng hợp và identity được cấp.
13. Ghi phát hiện, evidence, owner, mức ưu tiên và thời hạn khắc phục.
14. Cập nhật attack surface inventory khi SDK, version, permission, endpoint hoặc data purpose thay đổi.

Mỗi SDK cần có owner, purpose, version, source, digest, permission, data category, endpoint, credential, vendor contact, support status, scan/provenance evidence và removal plan. Khi inventory được liên kết với SBOM, build record và runtime telemetry, tổ chức có thể truy vết một SDK từ nguồn phát hành tới ứng dụng đang chạy và đánh giá phạm vi ảnh hưởng khi vendor hoặc package bị compromise.

## Kết luận

Third-party SDK mở rộng chức năng ứng dụng nhưng cũng đưa mã, quyền runtime, luồng dữ liệu và kênh cập nhật của nhà cung cấp vào trust boundary của tổ chức. Bảo vệ SDK cần kiểm kê direct/transitive dependency; xác minh vendor, package source, digest, signature và provenance; giới hạn permission, API scope và dữ liệu; kiểm soát telemetry, network endpoint, remote config và dynamic code; bảo vệ credential và CI/CD; theo dõi vulnerability, license và vendor lifecycle; đồng thời chuẩn bị staged update, rollback, kill switch và removal. Review cần bao gồm cả hành vi runtime và dữ liệu thực sự được gửi, không chỉ API được gọi trong source. Khi SDK inventory được nối với SBOM, build evidence và monitoring, tổ chức có thể phát hiện thay đổi ngoài dự kiến và giới hạn tác động của sự cố trong software supply chain.
