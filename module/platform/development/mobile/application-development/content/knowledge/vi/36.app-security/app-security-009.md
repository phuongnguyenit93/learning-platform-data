# Kiểm tra thư viện, SDK bên thứ ba và lỗ hổng phụ thuộc

Ứng dụng di động hiếm khi chỉ chứa mã do nhóm phát triển tự viết. Một ứng dụng Android có thể sử dụng AndroidX, OkHttp, Room, thư viện xử lý ảnh, SDK đăng nhập, phân tích hành vi và các Gradle plugin; ứng dụng iOS có thể liên kết các Swift packages, CocoaPods, XCFramework, static/dynamic frameworks và SDK cung cấp dưới dạng binary. Một SDK có thể mang theo **phụ thuộc bắc cầu (transitive dependencies)**, mở rộng quyền truy cập, tạo kết nối mạng, tự khởi tạo khi mở app hoặc thay đổi hành vi khi phiên bản được nâng cấp.

Vì vậy, “ứng dụng của chúng ta không có đoạn mã dễ bị tấn công” **không có nghĩa toàn bộ ứng dụng an toàn**. Khi xuất hiện một advisory mới, nhiệm vụ không chỉ là xem con số CVSS rồi nâng mọi package lên bản mới nhất. Phải xác định **artifact nào thực sự có trong bản phát hành, phiên bản nào được giải quyết, đường tấn công có chạm tới app hay không, SDK xử lý dữ liệu nào, có bản sửa đáng tin không, việc nâng cấp có gây hồi quy không và cần lưu bằng chứng gì**.

Bài **“Kiểm tra thư viện, SDK bên thứ ba và lỗ hổng phụ thuộc”** thuộc chương **Bảo mật ứng dụng**, trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline, công việc nền và đánh giá giải pháp đa nền tảng. Nội dung cung cấp một quy trình phòng thủ thực hành cho cả Android và iOS: kiểm kê thành phần, tìm dấu hiệu rủi ro, phân loại ảnh hưởng, sửa an toàn, kiểm chứng, lập hồ sơ trước phát hành và theo dõi về sau.

> **Nguyên tắc cốt lõi:** một cảnh báo bảo mật là **tín hiệu cần điều tra**, không tự động chứng minh phiên bản ứng dụng đang khai thác được; một kết quả scan “không có CVE” cũng **không tự động chứng minh SDK an toàn, đáng tin hoặc tuân thủ quyền riêng tư**. Cần xét đồng thời **mã được đóng gói, mã có thể chạy, luồng dữ liệu, cấu hình nền tảng và bằng chứng phát hành thực tế**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ dependency graph gồm **direct, transitive, build-time, runtime, debug/test, binary và native dependencies** cho Android/iOS.
2. Xác định thành phần thực sự đi vào **AAB/APK/IPA hoặc các binary/framework được phân phối** thay vì nhầm mọi dependency của môi trường build là runtime.
3. Thu thập danh mục thư viện và SDK kèm **tên, hệ sinh thái, phiên bản giải quyết, nguồn phân phối, owner nội bộ, chức năng, loại dữ liệu và phạm vi dùng**.
4. Phân biệt **CVE, GHSA, OSV/advisory, CWE, CVSS, EPSS** và những giới hạn của từng loại thông tin.
5. Triage lỗ hổng theo affected version range, reachability, điều kiện khai thác, nguồn input, mức phơi bày, hậu quả, khả năng có bản vá và rủi ro riêng tư.
6. Dùng Android Gradle dependency reports, dependency locking/verification, version catalogs và Merged Manifest để kiểm tra phạm vi phụ thuộc.
7. Dùng Swift Package Manager/`Package.resolved`, CocoaPods/`Podfile.lock`, binary XCFramework và privacy manifest để xem xét ứng dụng iOS.
8. Phân tích SDK bên thứ ba có thể thêm permissions, Android exported components, ContentProvider initializer, URL schemes, tracking/network endpoints hoặc thu thập dữ liệu ngay khi startup.
9. Thiết kế kiểm soát supply chain: nguồn đáng tin, pin version, checksum/signature, provenance khi có, least privilege, loại SDK thừa, kiểm soát CI và review thay đổi.
10. Tạo kế hoạch remediation, regression tests, rollback, exception có thời hạn và lịch theo dõi advisory khi chưa có bản sửa.

## 2. Tình huống xuyên suốt: hai ứng dụng “Nhật ký hiện trường”

Đội phát triển một sản phẩm giả định có **Android app** và **iOS app**. Người dùng đăng nhập, chụp hoặc chọn ảnh đính kèm vào ghi chú, lưu offline rồi đồng bộ. Ứng dụng muốn có crash diagnostics và analytics ở mức được cho phép. Để tái hiện quy trình security review, bài đặt tên **các thư viện, phiên bản và advisory giả hoàn toàn**. Không được đưa các tên/version trong bảng này vào ticket như thể chúng là package hay CVE có thật.

### 2.1. Danh sách fixture

| ID | Thành phần giả | Bản ví dụ | Dùng ở đâu | Điều cần xem |
|---|---|---|---|---|
| `LIB-01` | `FieldImageKit` | `2.4.0` | Android và iOS, decode thumbnail | Dữ liệu ảnh không tin cậy, native decoder |
| `LIB-02` | `FieldImageCore` | `1.7.0` | Phụ thuộc bắc cầu của LIB-01 | Một decoder có thể bị ảnh hưởng bởi advisory |
| `LIB-03` | `FieldAuthSDK` | `5.1.0` | Đăng nhập, refresh session | Token lifetime, keychain/keystore, redirect |
| `LIB-04` | `FieldMetricsSDK` | `3.0.0` | Analytics tùy chọn | Data collection, consent, SDK init, endpoints |
| `LIB-05` | `FieldCrashSDK` | `4.2.0` | Crash report | Stack traces, breadcrumbs và secrets |
| `LIB-06` | `FieldBuildPlugin` | `1.2.0` | Android build-time | Script/plugin có quyền môi trường CI |
| `LIB-07` | `FieldUIPreviewTools` | `0.9.0` | Debug/test only | Không được chui vào release runtime |
| `LIB-08` | `FieldNativeCodec.xcframework` | `2.4.0` | iOS binary framework | Binary origin, signing, privacy, architecture |

**Thông tin security giả định, không phải advisory thực tế:**

| Mã tình huống | Giả định | Ý nghĩa kiểm tra |
|---|---|---|
| `ADV-DEMO-001` | `FieldImageCore` trước `1.7.3` có lỗi memory safety nếu decode ảnh crafted; upstream phát hành bản giả `1.7.3` | Triage affected range, reachability, fix + regression |
| `ADV-DEMO-002` | `FieldMetricsSDK` có hành vi gửi location khi chưa có consent nếu cấu hình sai | Rủi ro quyền riêng tư có thể không xuất hiện trong CVE feed |
| `ADV-DEMO-003` | `FieldBuildPlugin` nhận thay đổi từ nguồn chưa được review | Build-time supply-chain risk ngoài package runtime |
| `ADV-DEMO-004` | Binary XCFramework có manifest/signature/changelog không đủ để xác định provenance | Evidence gap cần hỏi vendor hoặc chọn thay thế |

Không có CVE/GHSA thật được gán cho các tên trên; **các mã `ADV-DEMO-*` chỉ là bài tập**. Thời điểm hiện tại, cơ sở dữ liệu advisory và chính sách Apple/Google có thể thay đổi; mọi quyết định sản xuất cần xem thông báo gốc và tài liệu nền tảng phiên bản hiện hành, không dựa vào một bảng minh họa cố định.

### 2.2. Tài sản cần bảo vệ

- **Token và session:** access token, refresh token, cookies/session state, OAuth callback.
- **Dữ liệu người dùng:** ảnh hiện trường, ghi chú, attachment metadata/EXIF, vị trí nếu tính năng yêu cầu.
- **Dữ liệu cục bộ:** SQLite/Room, SwiftData/Core Data, file sandbox, outbox và cached thumbnails.
- **Tính toàn vẹn:** ảnh được giải mã mà không crash/đọc vượt vùng nhớ, bản ghi đồng bộ không bị sửa trái phép.
- **Build và release:** signing keys/certificates, CI tokens, release artifacts, dependency hashes, store metadata.
- **Quyền riêng tư:** không gửi analytics/location/clipboard/camera/microphone khi không có mục đích và hành động hợp lệ.

### 2.3. Mô hình luồng rủi ro

```mermaid
flowchart TD
  S["App source + dependency declarations"] --> R["Gradle / SwiftPM / CocoaPods resolution"]
  R --> B["Build scripts, plugins, downloaded artifacts"]
  B --> P["Packaged APK/AAB or IPA"]
  P --> L["Library / SDK runtime initialization"]
  L --> D["Device permissions + local data"]
  L --> N["Network endpoints / vendor backends"]
  D --> U["User data & app state"]
  N --> V["Third-party processing / retention"]
  R --> A["Advisory and provenance checks"]
  B --> A
  L --> Q["Dynamic behavior & privacy testing"]
  A --> G["Risk decision + remediation + CI gate"]
  Q --> G
```

Một dependency có thể chứa code **không được app gọi trực tiếp** nhưng vẫn khởi tạo qua manifest provider, iOS initialization hook, global singleton, background receiver hoặc plugin; ngược lại, package chỉ dùng trong test source set có thể không nằm trong release. Phân loại này phải dựa vào **resolved graph + artifact/build inspection + runtime evidence**, không chỉ nhìn tên khai báo trong một file.

## 3. Những khái niệm phải phân biệt

### 3.1. Direct, transitive và dependency graph

```text
Application
 ├─ FieldImageKit 2.4.0          (direct)
 │   └─ FieldImageCore 1.7.0    (transitive)
 ├─ FieldAuthSDK 5.1.0          (direct)
 ├─ FieldMetricsSDK 3.0.0       (direct)
 └─ FieldCrashSDK 4.2.0         (direct)

Build environment
 ├─ FieldBuildPlugin 1.2.0      (build-time)
 └─ FieldUIPreviewTools 0.9.0   (debug/test only)
```

Nếu `FieldImageCore` có lỗ hổng, việc tìm trong file khai báo trực tiếp có thể không thấy nó. Phải hỏi **ai kéo package đó vào**, version conflict được giải quyết ra bản nào và artifact nào thực sự đóng gói cho release variant. Một thư viện có thể xuất hiện **nhiều phiên bản trong nguồn khai báo** nhưng Gradle/SwiftPM giải quyết về một phiên bản (hoặc có các module/binary vendored khác nhau). Chỉ nhìn phiên bản gần một dòng dependency declaration chưa đủ.

### 3.2. Build-time và runtime có mô hình đe dọa khác nhau

| Loại | Có thể làm gì | Cách ưu tiên kiểm |
|---|---|---|
| Runtime library | Xử lý input, network, camera, storage, encryption, UI | Exploitability trên thiết bị, privacy, packaged code |
| Build plugin/script | Chạy code khi build, đọc env/secrets/CI workspace, sửa output | Provenance, plugin version, quyền CI, integrity |
| Test dependency | Chạy trong unit/instrumented test | Test data/secrets, CI scope, leak vào release |
| Debug tooling | Tạo traffic/logging/inspection | Không đóng gói trong release, không log PII |
| Binary framework | Mang mã precompiled, có thể thiếu source visibility | Signing/integrity, binary scan, vendor disclosure |
| Platform/system library | Do OS phân phối hoặc update | OS patch/SDK contract, embedded vs system component |

Một build plugin bị kiểm soát có thể nguy hiểm **dù không xuất hiện trong APK/IPA**, vì nó chạy trên CI có signing token hoặc sửa artifact trước khi ký. Ngược lại, một CVE trong tool build cũ chỉ ảnh hưởng trong điều kiện nhất định; cần triage đúng threat model, không tự quy mọi CVE build-time là remote exploit của app runtime.

### 3.3. Thư viện, SDK và dịch vụ vendor

Một **thư viện** thường cung cấp API/mã để ứng dụng gọi. Một **SDK** có thể gồm thư viện, manifest/plugin, native binaries, initialization hooks, analytics/crash transport, backend và điều khoản xử lý dữ liệu. Nhà cung cấp đôi khi ship cùng một package gồm nhiều thứ. Khi kiểm SDK, không dừng ở dependency version; phải xem **nó có hoạt động mặc định trước consent, dùng quyền gì, liên lạc host nào, tự cập nhật/config từ xa không, thu thập những field nào và vendor duy trì hỗ trợ ra sao**.

### 3.4. Security vulnerability, bug và privacy risk

| Hiện tượng | Có thể là | Vì sao kiểm riêng |
|---|---|---|
| Memory corruption khi parse ảnh crafted | Security vulnerability | Khả năng crash, disclosure hoặc thực thi code tùy chi tiết |
| SDK gửi tọa độ khi người dùng từ chối optional location | Privacy/consent violation | Có thể không có CVE nhưng vẫn không chấp nhận |
| API package gây crash trên Android mới | Compatibility bug | Không tự là exploit, vẫn ảnh hưởng release |
| SDK thu thêm app permissions khi merge manifest | Permission expansion | Cần chứng minh mục đích/least privilege |
| Build plugin tải binary từ URL không cố định | Supply-chain integrity risk | Artifact có thể thay ngoài code review |
| SDK deprecated, không còn security support | Lifecycle/maintenance risk | Rủi ro khi không có bản vá trong tương lai |
| License không tương thích/chưa có attribution | Legal/compliance risk | Liên quan quản trị dependency, không phải CVE |

Một kết quả scan advisory **không thay privacy assessment**, runtime behavior test, code review hoặc kiểm build provenance.

### 3.5. CVE, CWE, CVSS, EPSS và advisory có vai trò gì?

| Thuật ngữ | Cung cấp | Không cung cấp đủ |
|---|---|---|
| CVE | Định danh lỗ hổng công khai khi được cấp mã | Chắc chắn app có affected code hoặc đang khai thác được |
| CWE | Phân loại dạng điểm yếu (ví dụ validation/memory safety) | Fix version của package đang dùng |
| CVSS | Thước đo mức nghiêm trọng theo mô hình nhất định | Xác suất khai thác trên app cụ thể, mức phơi bày data riêng |
| EPSS | Ước lượng xác suất exploit theo mô hình dữ liệu công khai, khi có | Bảo đảm sẽ bị khai thác hoặc không bị khai thác |
| GHSA/OSV/vendor advisory | Package, affected ranges, mô tả/fix/reference | Có thể thiếu hệ sinh thái/binary vendored hoặc mới công bố |
| SBOM | Danh mục thành phần và mối liên hệ | Bằng chứng một component không có lỗ hổng hay license hợp lệ |
| SCA scan | Đối chiếu components với advisory database | Tự xác định reachability, runtime configuration hoặc PII |

**Không dùng điểm số CVSS làm quyết định duy nhất.** Ví dụ một lỗ hổng cần server-side module mà mobile app không đóng gói có thể không áp dụng; một SDK analytics không có CVE nhưng thu thập dữ liệu sai consent vẫn có thể cần chặn release ngay.

### 3.6. “Không tìm thấy” không đồng nghĩa “không tồn tại”

Scanner có thể bỏ sót vì package đổi tên, embedded vendor code, shaded/relocated class, fork, binary-only .so/framework, advisory chưa lập chỉ mục, lockfile không có metadata hoặc tool không phân tích đúng hệ sinh thái. Ngược lại, scanner có thể gắn một advisory vào package có tên giống nhưng khác artifact hoặc feature không được app đóng gói. Kết luận cần **đối chiếu nguồn gốc, affected version, exact binary và khả năng code được gọi**.

## 4. Quy trình kiểm tra một SDK trước khi thêm vào ứng dụng

### 4.1. Bước 1 — Hỏi mục đích trước khi tải package

Một dependency là một quyết định về **mã, quyền, dữ liệu và nhà cung cấp**. Trước khi thêm:

1. Tính năng nào cần SDK? Có API hệ điều hành sẵn đáp ứng mà không cần SDK không?
2. Có thể chỉ dùng module nhỏ thay vì SDK “all-in-one” không?
3. SDK cần chạy **khi nào**: startup, login, lúc mở ảnh, hay chỉ khi người dùng bật tính năng?
4. Input nào được gửi vào SDK: ảnh, URL, token, vị trí, contact list, device signals?
5. SDK truyền dữ liệu đến backend riêng, domain nào, khu vực nào và retention bao lâu?
6. SDK kéo thêm dependencies/transitive permissions/components gì?
7. Vendor có lịch phát hành/chính sách security disclosure, support lifetime và khả năng rollback?
8. SDK có thể hoạt động offline và không chặn chức năng chính nếu vendor mất mạng không?
9. Thư viện nguồn mở có build reproducibility, artifact signatures/hashes, changelog và release provenance đủ xem xét không?
10. Nếu SDK bị thu hồi hoặc không còn hỗ trợ, kế hoạch **remove/replace** là gì?

Không thêm analytics/ads/tracking SDK chỉ vì “mọi ứng dụng đều có”. Một thư viện ít dependencies nhưng thu thập dữ liệu trái mục đích có thể rủi ro hơn một thư viện nhiều dependencies được quản lý cẩn thận.

### 4.2. Bước 2 — Phân công owner và lớp rủi ro

Mỗi SDK nên có **owner chịu trách nhiệm** trong đội và các thuộc tính:

```text
componentId: com.example.field:field-image-kit
ecosystem: Maven / SwiftPM / CocoaPods / binary XCFramework
requestedVersion: 2.4.0
resolvedVersion: 2.4.0 (verify per release graph)
purpose: decode user-selected images into thumbnails
mobilePlatforms: Android / iOS
runtimeOrBuild: runtime
dataCategories: synthetic image bytes, optional EXIF
requiredPermissions: none expected for pure decode
initializer: user-action only
networkDestinations: none expected
ownerTeam: Mobile Media
vendorSupport: needs verification
lastReviewedAt: recorded in review system
```

ID và version trong khối trên chỉ là **fixture**. Trong dự án thực, cần lưu exact package coordinates (group/name/version), version resolution, module/artifact path và SBOM reference; đừng dùng tên marketing thay artifact ID. Với binary vendor, ghi checksum và commit/release của nguồn phân phối cùng architecture slices nếu biết.

### 4.3. Bước 3 — Liệt kê trực tiếp, bắc cầu và bundled code

```mermaid
flowchart TD
  A["Feature needs third-party SDK"] --> B["Declare direct dependency"]
  B --> C["Resolve actual release dependency graph"]
  C --> D["Identify transitive, native, vendored components"]
  D --> E["Inspect build output and merged platform configuration"]
  E --> F["Match components to advisories + provenance"]
  F --> G["Inspect privacy, permissions, network, lifecycle"]
  G --> H["Test and record approve/upgrade/remove decision"]
```

**Không chỉ chạy scanner trên package manifests** rồi coi đó là toàn bộ dependency graph. Android có AAR/JAR/native .so và Gradle plugins; iOS có SPM source/binary targets, CocoaPods vendored frameworks, embedded dependencies và system frameworks. Một SDK có thể gộp code bên trong binary không thể suy đầy đủ từ manifest.

### 4.4. Bước 4 — Xác minh nguồn phát hành

Kiểm:

- Package origin là repository/vendor chính thức đã được phê duyệt?
- Có bị **typosquatting** hoặc trùng tên với namespace khác không?
- Version/hash của artifact tải về có cố định và tái lập được không?
- Changelog/release notes có giải thích breaking changes?
- Có signature/provenance/attestation khi hệ sinh thái và vendor cung cấp không?
- Có thay đổi maintainer/repository owner hoặc ownership transfer bất thường không?
- Release mới có đòi thêm quyền, network endpoints hoặc file access không?
- Dependency tree mới có kéo một package nguồn lạ, version dynamic hoặc plugin khác không?

Checksum chứng minh artifact giống artifact đã phê duyệt, **không chứng minh artifact đáng tin** nếu hash ban đầu lấy từ nguồn bị chiếm quyền. Chữ ký chứng minh mối quan hệ với key/identity đã xác minh theo trust policy; nó cũng không chứng minh code không có lỗ hổng. Luôn gắn integrity với **provenance + review**.

### 4.5. Bước 5 — Tạo decision record

```text
Decision: APPROVE / UPDATE / DEFER_WITH_EXPIRY / REJECT
Component: package coordinates + resolved version
Used in: Android release / iOS release / build / debug / test
Why needed: user-visible purpose
Security findings: advisory IDs and original references
Privacy findings: data, permissions, initialization, endpoints
Evidence: dependency graph, artifact checksum, manifest diff,
          reproducible tests, vendor statement
Residual risk: description and compensating controls
Owner: responsible team
Review due: explicit date/event
Rollback/replacement plan: executable steps
```

Một dependency được phê duyệt cho **debug/test** không tự được duyệt cho **release runtime**. Nếu SDK không hỗ trợ trì hoãn analytics cho đến consent, cần đánh giá thay thế, không cố “che nút đồng ý” trong UI trong khi SDK đã thu thập từ App startup.

## 5. Android: kiểm đồ thị Gradle, artifact và manifest

### 5.1. Phân biệt các configuration

Android build thường dùng các configuration như `debugRuntimeClasspath`, `releaseRuntimeClasspath`, `testRuntimeClasspath`, buildscript/plugin classpath và variants theo flavors. Tên chính xác phụ thuộc Android Gradle Plugin, module và project configuration.

| Cần biết | Nhìn ở đâu | Sai lầm phổ biến |
|---|---|---|
| App release thực dùng version nào | Resolved release runtime graph | Chỉ đọc version catalog |
| Dependency đến từ đâu | Dependency insight/tree | Không thấy transitive package |
| Debug-only SDK có vào release không | So debug vs release variants | Nhìn source code imports rồi kết luận |
| Android manifest được merge thế nào | Merged Manifest và manifest merger outputs | Chỉ xem manifest ở `src/main` |
| Native code có trong APK/AAB không | Packaging/build artifact inspection | Chỉ scan Maven coordinates |
| Build plugin chạy trên CI | Settings/buildscript/plugin resolution | Chỉ scan release runtime |
| Version thay vì dynamic/range | Lockfiles/resolution policy | Chấp nhận `+` và build không tái lập |

### 5.2. Gradle: kiểm dependency tree của release

Lệnh **tham khảo để chạy trong dự án Android thực**, không được thực thi trong bài viết:

```bash
./gradlew :app:dependencies --configuration releaseRuntimeClasspath
./gradlew :app:dependencyInsight --configuration releaseRuntimeClasspath --dependency field-image-core
```

Thay tên module `:app`, configuration và package thật theo dự án. Trên Windows dùng `gradlew.bat` nếu phù hợp. `dependencyInsight` cho biết đường phụ thuộc và lý do version được chọn trong phạm vi configuration; **không cho toàn bộ sự thật về binary vendored code hoặc Gradle plugin**. Nếu project có flavors, configuration có thể là `prodReleaseRuntimeClasspath` thay vì `releaseRuntimeClasspath`.

### 5.3. Ví dụ cây phụ thuộc và version conflict

```text
releaseRuntimeClasspath
  +--- com.example.field:field-image-kit:2.4.0
  |    \\--- com.example.field:field-image-core:1.7.0
  +--- com.example.field:field-photo-viewer:1.1.0
  |    \\--- com.example.field:field-image-core:1.6.5 -> 1.7.0
  +--- com.example.field:field-auth-sdk:5.1.0
  \\--- com.example.field:field-crash-sdk:4.2.0
```

Đây là **output giả để giải thích**, không phải kết quả tool thật. Dòng `1.6.5 -> 1.7.0` có nghĩa một dependency yêu cầu version cũ hơn nhưng resolved graph trong ví dụ chọn `1.7.0`; nó **không** có nghĩa cả hai binary versions chắc chắn đóng gói. Nếu `ADV-DEMO-001` ảnh hưởng đến `FieldImageCore < 1.7.3`, resolved version 1.7.0 theo fixture là **ứng viên bị ảnh hưởng**, cần xác minh code path và cập nhật.

### 5.4. Version catalog giúp quản lý, không thay resolved graph

Một version catalog Kotlin DSL:

```toml
[versions]
fieldImageKit = "2.4.0"
fieldAuth = "5.1.0"

[libraries]
field-image-kit = { module = "com.example.field:field-image-kit", version.ref = "fieldImageKit" }
field-auth-sdk = { module = "com.example.field:field-auth-sdk", version.ref = "fieldAuth" }
```

Đây là tọa độ **giả định**. Version catalog giúp tập trung khai báo và review diff, nhưng **không khóa resolution của mọi transitive artifact**. Nếu một plugin/constraint/platform/BOM điều chỉnh version, actual release graph vẫn phải được kiểm. Đừng tin rằng update một dòng catalog đương nhiên vá tất cả code/binary của SDK.

### 5.5. Dependency locking và reproducible resolution

Trong các cấu hình được lựa chọn và được hỗ trợ, Gradle dependency locking có thể giúp giữ phiên bản đã giải quyết không biến động ngoài kiểm soát:

```kotlin
// Representative build.gradle.kts configuration.
dependencyLocking {
    lockAllConfigurations()
}
```

Và lệnh tạo/cập nhật lock data theo dự án:

```bash
./gradlew :app:dependencies --write-locks
```

**Không hiểu sai:** lock configuration của Gradle còn phụ thuộc Gradle/AGP/project setup; không phải câu lệnh trên sẽ tạo lock cho mọi variant/build plugin. Bản thân lockfiles không chứng minh version không có lỗ hổng, chỉ giúp kiểm soát thay đổi resolution. Mọi update lock cần có diff, advisory review và test. Không chạy `--write-locks` tự động trong CI mỗi build rồi commit bằng bot mà không review: như vậy “khóa” trở nên không có ý nghĩa kiểm soát.

### 5.6. Dependency verification, checksum và signature

Gradle có cơ chế verification metadata cho các artifacts đã được lựa chọn; ví dụ lệnh bootstrap **trong môi trường tin cậy**:

```bash
./gradlew --write-verification-metadata sha256 help
```

Sau khi sinh metadata, **review provenance và checksum từng artifact** trước khi coi nó đáng tin. Lệnh này không tự chứng minh artifact sạch; nó ghi lại hashes của thứ build đã resolve. Với một artifact độc hại lần đầu tải, máy có thể “ghi nhớ” hash độc hại nếu không kiểm nguồn. Mỗi plugin/metadata update cần kiểm integrity và lý do thay đổi. Với repository nội bộ, giới hạn credentials và scope theo least privilege; tránh mirror không được quản lý.

### 5.7. Merged Manifest là một phần của security diff

Một AAR có thể đóng góp Android components/permissions qua manifest merger. Ví dụ các yếu tố cần đọc sau khi thêm `FieldMetricsSDK`:

```xml
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
<application>
    <provider
        android:name="com.example.field.metrics.AutoInitProvider"
        android:authorities="com.example.app.fieldmetrics"
        android:exported="false" />
</application>
```

**Đoạn XML là ví dụ thay đổi cần phát hiện, không khuyên thêm các permissions đó.** Thực tế cấu hình permission/manifest còn phụ thuộc target SDK, install state và tính năng. Nếu analytics không cần location, phải điều tra vì sao permission xuất hiện, có runtime permission request/collection không, có thể loại bỏ module/manifest entry theo hướng dẫn vendor không, và kiểm sau build cuối. Việc remove permission tại app manifest **không đảm bảo** SDK không tự lấy location-derived data từ nguồn khác; cần runtime privacy tests.

### 5.8. Exported components và SDK auto-initialization

Từ Android 12/API 31, các components có intent filter được khai báo phù hợp phải đáp ứng quy tắc `android:exported` khi target theo policy. Một dependency có thể thêm Activity/Service/Receiver/Provider hoặc startup initializer. Kiểm:

- Component nào được exported ra ứng dụng khác, cần permission bảo vệ hay không?
- Deep link/intent filter có đi qua authentication và authorization guard không?
- ContentProvider có lộ data/URI grant hoặc side effect khi app mới khởi động không?
- SDK có auto init trước khi người dùng consent không?
- SDK có thêm background service, receiver boot, foreground service type hoặc notification behavior không?
- Có cleartext traffic/network security config bị thay ngoài ý muốn không?
- Có manifest placeholders/authorities bị trùng giữa flavors dẫn tới crash không?

Không kết luận `android:exported=false` là “SDK an toàn”; nó chỉ là một thuộc tính trong threat model. Với component exported có chức năng hợp lệ, cần test unauthorized caller/input validation; không chỉ kiểm giá trị boolean.

### 5.9. Android packaged native code và ABI

Một SDK xử lý ảnh có thể chứa `libfieldimage.so` (arm64-v8a, armeabi-v7a, x86_64...). Dù Maven dependency có một version, native binaries có thể chứa các thư viện C/C++ đã vendored tĩnh. Kiểm:

1. Binary slices được đóng gói trong release APK/AAB nào?
2. Tên/build ID/hash của native .so và vendor release mapping?
3. Ảnh từ camera/picker/network có thể đi vào native decoder không?
4. Bản vá cho thư viện C/C++ có được vendor rebuild và đóng gói vào AAR mới không?
5. Các ABI/Android API level cũ còn được cập nhật không?
6. Có crash reports với stack trace trỏ vào native library không?

Một SBOM chỉ nêu Maven artifact có thể **không phân giải đầy đủ** code C/C++ trong .so. Cần hỏi vendor hoặc dùng binary/component analysis phù hợp, xác nhận exact release artifact. Không suy từ việc Maven package lên bản mới rằng mọi native codec đã được cập nhật.

## 6. iOS: Swift Package Manager, CocoaPods và XCFramework

### 6.1. Swift Package Manager (SwiftPM) kiểm version thế nào?

SwiftPM hỗ trợ các dependency requirements theo version ranges, exact version, branch hoặc revision (tùy project). Quy tắc resolution và lock state cần kiểm theo **app workspace/package** thực. Ví dụ một package declaration kiểu minh họa:

```swift
// Package.swift of a hypothetical standalone Swift package.
// Names and URL are synthetic and not reachable.
import PackageDescription

let package = Package(
    name: "FieldNotesCore",
    platforms: [.iOS(.v16)],
    products: [
        .library(
            name: "FieldNotesCore",
            targets: ["FieldNotesCore"]
        )
    ],
    dependencies: [
        .package(
            url: "https://example.test/FieldImageKit.git",
            exact: "2.4.0"
        )
    ],
    targets: [
        .target(
            name: "FieldNotesCore",
            dependencies: [
                .product(
                    name: "FieldImageKit",
                    package: "FieldImageKit"
                )
            ]
        )
    ]
)
```

Đây chỉ minh họa *cách khai báo* cho một package, **không phải mô tả đầy đủ target của app Xcode**. Không cố tải URL `example.test`; project thực có thể dùng Xcode UI hoặc thư mục source control khác. Exact pin giảm nguy cơ trôi version, nhưng phải có lịch review/security updates. Với package library được tiêu thụ bởi nhiều apps, dùng exact versions có thể gây xung đột resolution; chính sách pin nên dựa vào nơi sở hữu app và `Package.resolved`, không áp máy móc cho mọi shared library.

### 6.2. `Package.resolved` và bản phát hành có gì?

File `Package.resolved` ghi resolved dependencies và revisions/versions theo định dạng phụ thuộc SwiftPM/Xcode version. Cần đối chiếu:

- Package identity và source repository URL.
- Version/revision được pin cho build release.
- Có branch-based dependency có thể thay đổi không?
- Lock state có được commit và sử dụng trong CI không?
- Có sự khác biệt giữa local, CI và archive build không?
- Một package có binary target trỏ tới artifact ngoài source repository không?
- SDK có sản phẩm/targets nào thật sự được liên kết vào app?

Tùy dự án, sử dụng Xcode **Package Dependencies** UI, xem `Package.resolved` hoặc công cụ SwiftPM trên package hỗ trợ:

```bash
swift package show-dependencies
```

Đây là lệnh **tham khảo** dành cho thư mục Swift package hợp lệ, không phải công cụ quét IPA và không luôn chạy nguyên trên mọi Xcode workspace. Tên file, format/đường dẫn `Package.resolved` có thể khác giữa project types và phiên bản công cụ. Không sửa lockfile bằng tay để “né scanner” mà chưa kiểm resolver/build.

### 6.3. SwiftPM source packages khác binary targets

Một SwiftPM package có thể tải hoặc liên kết binary XCFramework. Source package metadata có thể trỏ tới một URL archive và checksum, nhưng:

1. Checksum giúp phát hiện archive thay đổi so với giá trị đã pin, không tự chứng minh vendor là đáng tin.
2. Binary có thể chứa nhiều architectures/slices/frameworks.
3. Mã đã biên dịch có thể gom các native dependencies khác.
4. Library privacy manifest/data collection vẫn cần review.
5. Advisory có thể áp dụng cho codec được vendored trong XCFramework dù không có tên trong dependency tree.
6. Kiểm release artifact thật, không suy từ source package wrapper.

Với binary target, ghi **URL nguồn đã được duyệt, checksum, version, target, hash/signature, vendor release notes và nơi SDK được nhúng**. Khi có khả năng, yêu cầu vendor cung cấp SBOM/security bulletin và tuyên bố hỗ trợ security patch cho binary đó.

### 6.4. CocoaPods: `Podfile` khác `Podfile.lock`

Một dự án iOS có thể dùng:

```ruby
# Illustrative Podfile excerpt for a test project.
platform :ios, '16.0'
target 'FieldNotes' do
  pod 'FieldImageKit', '2.4.0'
  pod 'FieldCrashSDK', '4.2.0'
end
```

Các tên Pod chỉ là fixture giả; không tồn tại trên CocoaPods mặc định. `Podfile.lock` mô tả resolved pod versions và phụ thuộc được sử dụng trong lần resolve, kèm thông tin checksums tùy cấu hình. Khi kiểm:

- Commit và review `Podfile.lock` theo policy app.
- So `Podfile.lock` với build artifacts/Pods workspace của release.
- Phân biệt `pod install` (thường giữ locked versions phù hợp) với `pod update` (cho phép resolve updates theo phạm vi).
- Nếu team dùng Bundler, pin CocoaPods version qua `Gemfile.lock` để tránh thay đổi toolchain bất ngờ.
- Kiểm podspec có `vendored_frameworks`, script phases, resource bundles hoặc native libraries.
- Mỗi lần thêm SDK, diff Build Phases, Embedded Frameworks, linker flags và privacy manifests.

Lệnh CI ví dụ, **chỉ dùng nếu CocoaPods/Bundler phiên bản dự án hỗ trợ**:

```bash
bundle exec pod install --deployment
```

Không tự chạy trong bài này. Deployment mode nhằm giúp phát hiện mismatch giữa lock/config thay vì tự cập nhật tùy tiện; không phải scanner CVE. Một pod có thể chứa binary vendored không có source, cần kiểm riêng như XCFramework.

### 6.5. Binary XCFramework và quyền tin cậy

Khi vendor cung cấp `FieldNativeCodec.xcframework`:

| Kiểm tra | Câu hỏi | Evidence |
|---|---|---|
| Origin | Tải từ vendor/repository nào, có HTTPS và approved release channel? | URL theo allowlist, vendor record |
| Integrity | Hash/signature có khớp artifact được review? | Verified checksum/signing output |
| Platform slices | Có arm64 device/simulator phù hợp? | Binary architecture inspection |
| Dependency content | Có bundled third-party codecs/C libraries? | Vendor SBOM/binary inventory |
| Linkage | Dynamic embedded vs static linked, duplicate symbols? | Xcode build/archive link map |
| Runtime behavior | Xử lý ảnh từ nguồn nào, tải gì qua mạng? | Instrumented test với synthetic data |
| Privacy | Có analytics/location/identifier APIs hay data files? | Privacy manifest + behavior review |
| Patch policy | Có bản cập nhật cho affected native code? | Vendor bulletin/support commitment |

**Signing/code signature không phải phép kiểm “không có mã độc”**. Chữ ký và certificate chỉ có nghĩa sau khi đã xác minh trust chain, identity của nhà phát hành và tính toàn vẹn artifact. Một vendor hợp lệ vẫn có thể phát hành version chứa bug; cần advisory scanning và tests.

### 6.6. Apple privacy manifest và SDK requirements

Apple cung cấp cơ chế **privacy manifests** và chính sách đối với một số commonly used third-party SDKs, required-reason APIs, tracking/data collection và SDK signatures trong các điều kiện cụ thể. Để review một SDK:

1. Xác định app và SDK có chịu yêu cầu privacy manifest/signature theo chính sách Apple hiện hành không.
2. Đọc file `PrivacyInfo.xcprivacy` nếu có; kiểm danh mục data collection/tracking/reasoned API phù hợp behavior thực tế.
3. So app privacy disclosure/App Store Connect metadata với data flows từ cả SDK, **không chỉ dựa tên API**.
4. Kiểm SDK có gọi API yêu cầu reason và reason khai báo có đúng mục đích thực tế không.
5. Kiểm SDK được đóng gói đầy đủ privacy manifest trên binary release, không chỉ source repository.
6. Kiểm data collection khởi tạo trước consent/opt-out hay không.
7. Theo dõi policy Apple, danh sách SDK và yêu cầu upload lúc phát hành vì **có thể thay đổi theo thời gian**.

Một `PrivacyInfo.xcprivacy` khai báo “không thu thập dữ liệu” **không tự chứng minh** SDK thực sự không gửi telemetry. Dùng runtime network/privacy tests, quan sát OS permissions và vendor statements để đối chiếu. Ngược lại, nếu SDK có khai báo data collection, cần kiểm chính sách sản phẩm, consent/user choice, processing contracts và khả năng tắt SDK khi tính năng không cần thiết.

### 6.7. iOS entitlements, Info.plist, URL schemes

Một SDK có thể cần `Info.plist` usage descriptions, URL schemes, associated domains, keychain access groups, background modes hoặc app group entitlements. Kiểm:

- SDK thật sự cần capability nào? Ai là owner của request?
- Usage description có phản ánh việc thu thập thật không?
- Callback URL/OAuth deep links được validate state/nonce, không nhận kết quả từ app lạ?
- SDK có thêm App Transport Security exceptions, HTTP plaintext hoặc redirect sang host lạ không?
- Background modes, push, geolocation hay camera/microphone được bật chỉ khi sản phẩm cần?
- Keychain access groups chia sẻ với app extension có đủ least privilege?
- SDK chứa file/tệp cache riêng, có retention phù hợp và logout cleanup không?

Thêm usage description không cấp quyền tự động; user vẫn có thể từ chối. Và một SDK không yêu cầu quyền OS mới vẫn có thể truy cập dữ liệu đã được app cấp cho nó hoặc do app chuyển vào API, nên data flow review vẫn cần thiết.

### 6.8. iOS link-time không phải runtime behavior test

Một package có trong `Package.resolved` không nhất thiết đã link vào IPA; một binary được link có thể có code path chưa kích hoạt trong workflow bình thường; một SDK static linked có thể bị build optimizer loại mã không dùng. Vì vậy cần hai câu hỏi riêng:

1. **Phơi nhiễm (exposure):** exact version/code có hiện diện trong release binary và có đường input gọi đến không?
2. **Hành vi (behavior):** code/SDK thực sự khởi tạo, xin quyền, đọc/ghi và gửi data gì trong các flows app?

Không được lấy việc “không thấy network request trong một lần test” làm bằng chứng SDK không bao giờ gửi dữ liệu: có thể có delayed collection, background retry, remote-config flag, crash-only event, telemetry theo user segment hoặc SDK initialization khác trên thiết bị thật.

## 7. Kiểm kê bằng SBOM và đối chiếu advisory

### 7.1. SBOM là gì và cần đủ những thành phần nào?

**Software Bill of Materials (SBOM)** là bảng thành phần phần mềm của một artifact hoặc sản phẩm tại một thời điểm xác định. Đối với app di động, SBOM hữu ích khi:

- Có thông báo advisory mới và cần tìm các bản app liên quan.
- Nhiều team cùng dùng một SDK nhưng các release versions khác nhau.
- Một dependency transitive không có khai báo trực tiếp.
- Cần truy vết native library/binary SDK trong AAB/IPA.
- Cần biết release version nào còn nhúng code bị ảnh hưởng.
- Cần gửi thông tin thành phần theo chuẩn phù hợp cho quy trình an toàn chuỗi cung ứng.

Các chuẩn thường gặp gồm **CycloneDX** và **SPDX**, với dữ liệu về package/artifact ID, version, hashes, suppliers và relationships tùy mức hỗ trợ. Không cố đưa secrets, private repository credentials hoặc dữ liệu người dùng vào SBOM.

### 7.2. Một entry SBOM tối thiểu trong bài tập

```json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "version": 1,
  "components": [
    {
      "type": "library",
      "name": "field-image-core",
      "group": "com.example.field",
      "version": "1.7.0",
      "purl": "pkg:maven/com.example.field/field-image-core@1.7.0"
    }
  ]
}
```

**Đây là mô tả rút gọn để học**, không là một SBOM đầy đủ cho release, không có bom-ref/dependency relationships/hashes/tools/licenses. Mã version/URL nhóm tên giả định, không phát hành như manifest thực. Với CycloneDX/SPDX phiên bản/implementation khác, schema fields và các trường bắt buộc có thể thay đổi; generate bằng tool hỗ trợ và validate output theo standard tương ứng.

### 7.3. Package URL và identity matching

Một package coordinate có thể biểu diễn bằng Package URL (purl) khi ecosystem được hỗ trợ, ví dụ:

```text
pkg:maven/com.example.field/field-image-core@1.7.0
pkg:swift/FieldImageCore@1.7.0
```

**Dòng Swift chỉ minh họa ý niệm purl cho ecosystem/package name; purl syntax thực phải theo specification của ecosystem và generator đang dùng.** Không tự chế purl rồi gửi scanner nếu tool đòi canonical identity/repository URL. Một package marketing “FieldImageCore” có thể tồn tại ở Maven, SwiftPM, CocoaPods hoặc vendored XCFramework, mỗi artifact có origin/versioning khác. Advisory matching phải dựa **ecosystem + package identity + affected ranges** thay vì so tên thuần.

### 7.4. Chốt SBOM theo exact build

```text
Release candidate identity:
  Android applicationId + versionCode + variant + artifact hash
  iOS bundleId + CFBundleVersion + archive identity + artifact hash

SBOM evidence:
  source revision
  dependency resolution/lock state
  exact packaged runtime components
  build-time components (separate if needed)
  native/vendor binaries and known nested components
  SBOM generator + tool/version
  generation date and coverage limitations
```

Với split APK, dynamic feature modules, App Bundles hoặc architecture-specific slices, một artifact có thể khác thành phần theo platform/device. Lưu rõ SBOM scope: “source graph”, “resolved dependencies” hay “packaged binary”. Không ghi “SBOM covers 100% native code” nếu binary SDK không cung cấp nested component inventory.

### 7.5. Nguồn advisory và khả năng cập nhật

Quy trình có thể tham khảo **vendor advisories, CVE/NVD, OSV, GitHub Security Advisories**, security bulletins của Google/Apple và thông báo từ maintainer, theo quyền truy cập và cơ chế phù hợp. Sự hiện diện/khả năng tra cứu của một package tùy hệ sinh thái, tên package và database coverage.

Trước khi quyết định một finding, lưu:

| Trường | Ý nghĩa |
|---|---|
| Advisory ID và URL gốc | Tránh suy từ bản sao/tiêu đề giật gân |
| Publish/modified date | Phân biệt ngày công bố với ngày bản fix |
| Ecosystem + package identity | Đúng Maven/SwiftPM/CocoaPods/binary |
| Affected ranges | Version nào thực sự bị ảnh hưởng |
| Fixed versions / mitigation | Có fix không, thay đổi gì |
| Vulnerability mechanism | Loại input/feature/capability gây lỗi |
| Preconditions | Auth, network, crafted image, user interaction, platform |
| Severity + confidence | CVSS nếu có, EPSS nếu có, vendor notes |
| Applicability trong app | Code present? Feature enabled? Reachable? |
| Owner + remediation due | Ai phải xử lý và khi nào |

**Không áp máy móc một con số CVSS/EPSS từ bài này** vì không có advisory thật được đưa vào fixture. Với release production, dữ liệu score/advisory phải được xác minh tại thời điểm triage và cập nhật khi nguồn thay đổi.

### 7.6. SCA — công cụ tìm cảnh báo chứ không phải bộ não quyết định

**Software Composition Analysis (SCA)** thường làm:

```text
Input (manifest/lockfile/SBOM/artifact)
    -> normalize package identity/version
    -> match against vulnerability knowledge base
    -> emit findings (affected range/severity/fix reference)
    -> team validates reachability and treatment
```

Một tool có thể:

- Không quét binary `.so` hoặc XCFramework nếu chỉ đọc lockfile.
- Không thấy transitive SDK được vendor tĩnh liên kết.
- Báo advisory của package không thực sự packaged trong release.
- Không biết tính năng affected bị feature flag disable hay không.
- Không hiểu app đã dùng vendor backport cho cùng version.
- Không biết runtime permission/data flow của SDK.
- Có cache advisory cũ hoặc bị rate limit/lỗi truy cập mạng.

Vì thế **pipeline cần kiểm độ phủ và trạng thái scan**. `SCAN_FAILED` do mất Internet/API quota **không** được hiển thị thành “không phát hiện lỗ hổng”.

### 7.7. Lệnh scanner minh họa và giới hạn

Trong một dự án có cài công cụ SCA được phê duyệt, có thể scan lockfile/SBOM hoặc artifact theo interface của **phiên bản tool thực tế**. Một ví dụ khái niệm, **không phải lệnh được bảo đảm chạy cho mọi bản OSV-Scanner**:

```text
sca scan --input <approved-sbom-or-lockfile>
sca report --format json --output <ci-artifact>
```

Đây là **pseudocommand** để diễn đạt luồng, không dùng nó làm copy-paste CI. Chọn một công cụ có coverage Maven/SwiftPM/CocoaPods/embedded binary phù hợp, pin version của tool, đọc tài liệu phiên bản thực và không gửi source/private lockfiles sang dịch vụ bên ngoài khi chưa có quyền. Với CI không truy cập advisory service, báo lỗi nguồn dữ liệu riêng thay vì bỏ gate một cách im lặng.

### 7.8. Ghép nhiều loại bằng chứng

| Nguồn | Trả lời câu hỏi |
|---|---|
| Release dependency graph | Version nào được resolve? |
| Lockfile/checksum | Version và artifact có cố định không? |
| Packaged binary scan | Code/binary nào vào AAB/APK/IPA? |
| SBOM | Component inventory nào có thể machine-read? |
| Advisory database | Có known vulnerability matching? |
| Source/binary review | Affected implementation code có thực sự ở đây? |
| Runtime trace | SDK được init/gọi, request/data nào xuất hiện? |
| Platform manifest/plist | Quyền/capabilities/network changes nào được merge? |
| Vendor statement | Fix/backport/support và privacy commitments? |
| Regression tests | Sau remediation có phá UX/auth/offline không? |

Một bản release chỉ được đánh giá mạnh khi **các bằng chứng độc lập khớp nhau**. Ví dụ scan lockfile không thấy warning nhưng runtime proxy test thấy SDK gửi location ngoài mục đích, đó vẫn là finding cần xử lý.

## 8. Triage lỗ hổng: ảnh hưởng thực tế thay vì nhìn mỗi độ nghiêm trọng

### 8.1. Quy trình tám câu hỏi

Khi nhận `ADV-DEMO-001`:

1. **Identity:** advisory nói tới đúng `FieldImageCore` Maven/SwiftPM/native code hay chỉ trùng tên?
2. **Version:** resolved/bundled version 1.7.0 có nằm trong affected range trước 1.7.3 không?
3. **Artifact:** release Android/iOS có thực sự chứa affected decoder/binary slice?
4. **Reachability:** ảnh chọn từ người dùng/server có đi qua decoder vulnerable không?
5. **Preconditions:** attacker có thể đưa crafted image vào app bằng workflow nào? Có cần người dùng mở file?
6. **Impact:** crash, memory corruption, data exfiltration hoặc ảnh hưởng khác theo advisory thật là gì?
7. **Fix/mitigation:** bản 1.7.3 đã vá đúng code path chưa? Vendor đã rebuild tất cả target?
8. **Evidence/decision:** update/remove/config workaround, tests và residual risk/owner?

Kết quả không chỉ là “CVE severity: HIGH”. Cần một **quyết định dựa trên dữ liệu** và đủ chi tiết để review độc lập.

### 8.2. Cây quyết định

```mermaid
flowchart TD
  A["Scanner/advisory finding"] --> B{"Match correct ecosystem + artifact?"}
  B -->|"No"| C["Document false match with evidence"]
  B -->|"Yes"| D{"Resolved/bundled version affected?"}
  D -->|"No"| E["Document not affected + verify build"]
  D -->|"Yes"| F{"Affected code present and reachable?"}
  F -->|"Yes/Unknown"| G["Treat as potential exposure; prioritize"]
  F -->|"Demonstrably no"| H["Document applicability evidence + monitor"]
  G --> I{"Safe fixed artifact available?"}
  I -->|"Yes"| J["Update/pin/verify + regression + release"]
  I -->|"No"| K["Mitigate/remove/replace, exception expiry + monitor"]
  H --> L["Retest if dependency, features or advisories change"]
  J --> L
  K --> L
```

**Unknown reachability không phải `NOT_AFFECTED`.** Nếu scanner không thể inspect binary decoder, cần coi đó là thiếu bằng chứng, dùng vendor disclosure/containment/tests phù hợp. Việc app hiện tại chỉ tải thumbnail từ một domain tin cậy không tự ngăn crafted image nếu người dùng có thể import ảnh tùy ý hoặc backend có upload data từ nhiều nguồn.

### 8.3. Phân biệt impact, likelihood và urgency

| Yếu tố | Câu hỏi thực hành |
|---|---|
| Severity | Có thể gây hậu quả gì theo advisory nguồn gốc? |
| Exploit prerequisites | Cần crafted file, user interaction, privilege, network access? |
| Exposure | Feature có bật cho bao nhiêu users, trong foreground/background? |
| Reachability | Có call path đến vulnerable code không? |
| Existing controls | Sandboxing, validation, memory safety options, auth/rate limits có giảm rủi ro thật không? |
| Data sensitivity | Decoder đọc ảnh riêng tư, auth SDK xử lý token hay crash SDK nhận breadcrumbs? |
| Exploit activity | Có bằng chứng đang bị khai thác/khuyến cáo vendor khẩn? |
| Fix availability | Có bản sửa/backport được xác nhận, breaking change? |
| Business deadline | Release đang phát hành/đang trong app store review? |

Một thư viện ảnh dễ bị lỗi memory safety nhưng chỉ decode **file nội bộ được hardcode/đã kiểm checksum** có exposure khác so với decode ảnh do người dùng tải lên. Tuy nhiên nếu server/client flow sau này thay đổi, kết luận áp dụng phải xem lại. Tránh những câu tuyệt đối kiểu “sandbox Android/iOS nên không thể có hậu quả” nếu advisory có code execution/privilege escalation phức tạp.

### 8.4. Bảng triage fixture

| Finding | Bằng chứng giả | Kết luận sơ bộ | Hành động |
|---|---|---|---|
| `ADV-DEMO-001` | Resolved `FieldImageCore 1.7.0`, affected range dưới 1.7.3 | **Potentially affected**, cần xác minh decoder path | Upgrade thử 1.7.3+, test ảnh synthetic và release artifacts |
| `ADV-DEMO-002` | Analytics SDK init trước consent và gửi location trong fake capture | **Privacy finding** dù không có CVE | Disable init/pre-consent, remove module hoặc thay SDK; verify |
| `ADV-DEMO-003` | Plugin build từ unreviewed source | **Supply-chain uncertainty** trên CI | Pin source/version/hash, review plugin permissions, rotate tokens nếu có incident |
| `ADV-DEMO-004` | Binary XCFramework thiếu provenance/manifest evidence | **Evidence gap** | Hỏi vendor, cách ly phạm vi sử dụng, ưu tiên alternative nếu không chứng minh được |

Đây là kết luận **theo giả định trong bài học**, không phải kiểm định thực tế của một package. Nếu có advisory thật cho một package khác, thay toàn bộ bảng bằng bằng chứng phù hợp.

### 8.5. Phân loại false positive, not affected, deferred

- **False positive matching:** scanner gán advisory cho sai ecosystem/package ID hoặc sai version range. Lưu chứng cứ exact coordinates và nguồn advisory.
- **Not affected by configuration:** code có trong artifact nhưng feature path bị loại/vô hiệu theo cách có thể chứng minh; vẫn theo dõi nếu config/feature đổi.
- **Not present:** package chỉ nằm ở test tool không vào runtime; nhưng có thể vẫn là build/CI risk.
- **Fixed by vendor backport:** resolved version trông cũ, nhưng vendor có mã vá được xác nhận; cần evidence binary/source và tương ứng advisory.
- **Accepted temporarily:** affected, chưa thể update, có mitigation và exception có owner, deadline và điều kiện rollback.
- **Unknown:** thiếu data về binary/feature/reachability; không chuyển thành “no risk”.

Một exception không phải cách xóa finding vĩnh viễn khỏi dashboard. Đến hạn cần review lại; nếu version/feature/data flow thay đổi, exception phải được đánh giá mới.

### 8.6. Không nên làm gì khi thấy advisory

Đừng:

1. Bật version range `+` để luôn lấy “mới nhất” tự động trong release.
2. Vội ép transitive version cao hơn mà chưa test API/ABI compatibility.
3. Bỏ qua SDK binary vì scanner không đọc được XCFramework.
4. Gọi CVE “không áp dụng” chỉ do app hiện tại chưa crash.
5. Coi một manifest privacy là chứng minh hành vi runtime.
6. Tắt crash/analytics logging để ẩn warning mà SDK vẫn được đóng gói/init.
7. Nâng SDK trong release build rồi không test login, offline, permissions, startup.
8. Xóa warning bằng rule ignore vô thời hạn hoặc keyword wildcard rộng.
9. Scan chỉ sau khi publish; phải có gate trước release và monitoring sau phát hành.
10. Chia sẻ logs chứa token/user photos qua issue tracker công khai.

## 9. Kiểm quyền, riêng tư và luồng dữ liệu của SDK

### 9.1. Mô hình data flow trước và sau khi thêm SDK

Ví dụ `FieldMetricsSDK` ban đầu được đội sản phẩm dùng để đếm số lần mở tính năng camera. Tuy nhiên một SDK có thể truy cập:

```text
App events / screen names
    -> SDK initialization & event queue
    -> device properties, app instance ID, locale, IP metadata
    -> local SDK cache / batch uploads
    -> vendor endpoint(s)
    -> vendor retention, subprocessors, analytics dashboard
```

Ngay cả khi app chỉ truyền event name `photo_opened`, SDK có thể tự thêm fields ở tầng khác; cần xác minh **mã/lifecycle, documentation, manifest và runtime behavior**. Một event chứa report ID, filename, GPS hoặc raw note text có thể biến analytics thành nơi lưu dữ liệu nhạy cảm không cần thiết.

### 9.2. Phân loại dữ liệu theo mức độ nhạy cảm

| Loại | Ví dụ | Câu hỏi bắt buộc |
|---|---|---|
| Session secrets | Access/refresh token, OAuth code, cookie | Vì sao SDK cần? Có phương án không chuyển? |
| PII | Email, số điện thoại, tên, account IDs | Có tối thiểu hóa/pseudonymize đúng policy? |
| Location/sensor | GPS, accelerometer, BLE proximity | Có mục đích, consent và OS permission phù hợp? |
| Camera/media | Ảnh người dùng, EXIF metadata | SDK đọc raw image/metadata để làm gì? |
| Device identifiers | Advertising/installation/device identifiers | Tracking policy và store disclosures? |
| Operational diagnostics | Crash traces, API URLs, breadcrumbs | Có token/PII trong stack/URL? |
| Local database | Drafts/outbox, cached thumbnails | SDK có khả năng đọc dữ liệu ngoài phạm vi cần? |
| Network metadata | Host, IP, request timing | Có phát sinh data processing bên thứ ba? |

Một SDK không xin OS permission mới vẫn có thể thu thập PII nếu app **chủ động truyền** vào event. Ngược lại, một SDK cần camera permission cho tính năng user-driven không tự là malicious; xét context và quyền tối thiểu.

### 9.3. Consent và SDK initialization

```mermaid
stateDiagram-v2
  [*] --> Unknown
  Unknown --> Denied: User declines optional analytics
  Unknown --> Granted: User opts in
  Granted --> Active: Initialize allowed SDK modules
  Active --> Disabled: Consent withdrawn
  Denied --> Granted: User changes choice
  Disabled --> Granted: User reconsents
  Denied --> [*]: No optional collection
```

**Đây là sơ đồ conceptual**. App có thể được yêu cầu thực thi các quyền riêng tư/consent theo pháp luật và quy tắc cửa hàng khác nhau; không tự giả một màn “Đồng ý analytics” là đủ cho mọi loại tracking/location. Quy trình đúng cần:

1. Chỉ khởi tạo optional SDK sau khi mục đích/consent đáp ứng policy.
2. Khi user từ chối, app vẫn dùng tính năng cốt lõi nếu tracking là tùy chọn.
3. Nếu SDK auto-initialize từ manifest/provider, cần disable theo cơ chế vendor hoặc **loại SDK** nếu không thể kiểm soát.
4. Khi rút consent, tắt future collection và xử lý queued events/vendor deletion theo policy.
5. Không gửi cached pre-consent events khi user opt-in sau đó nếu policy không cho.
6. Backend/SDK vendor cần thực hiện retention/deletion theo thỏa thuận, không chỉ clear local queue.
7. Kiểm test trên cold start, background restart, process death, account switch và network reconnect.

Nếu app đã khởi tạo SDK trong static initializer trước UI consent screen, việc ẩn nút Send hoặc cài một Boolean trong ViewModel **không ngăn** SDK gửi dữ liệu nền.

### 9.4. Permission delta khi thay SDK

Một security review phải so:

| Platform | Trước | Sau giả định | Cần kiểm |
|---|---|---|---|
| Android | Không có ACCESS_FINE_LOCATION | SDK AAR tự thêm location permission | Ai cần, có hợp đồng, có thể loại bỏ? |
| Android | Không có exported receiver | SDK thêm receiver với intent filter | Permission guard, exported scope, abuse risk |
| Android | Foreground service không dùng | SDK thêm service type | OS limits, notification, power/privacy |
| iOS | Không có tracking description/capability | SDK yêu cầu tracking-related data flow | Store policy, consent, ATT khi áp dụng |
| iOS | Không dùng background modes | SDK yêu cầu background mode | Chính đáng không, năng lượng/đăng ký OS |
| iOS | Không chia sẻ keychain group | SDK yêu cầu access group | Scope secrets, extensions, least privilege |

**Delta phải kiểm sau merge/build**, không chỉ nhìn README vendor. Nếu SDK có module tùy chọn, ưu tiên bỏ module không dùng thay vì thêm permission chỉ để build qua.

### 9.5. Network allowlist và đường đi ẩn

Một SDK có thể gọi:

```text
api.vendor.example.test      analytics payloads
config.vendor.example.test   remote feature configuration
upload.vendor.example.test   crash reports / attachments
```

Tất cả hostname ở đây là **synthetic documentation names**. Đừng cho phép network requests tới các URL chưa được phê duyệt trong debug integration test. Không log full request body/token để “kiểm host”; log method/route template/data category và quan sát traffic synthetic theo quyền.

Kiểm:

- SDK khởi tạo kết nối trước user action không?
- Khi không có consent, SDK gửi heartbeat/identifier không?
- SDK có gửi retry queue sau khi online trở lại không?
- Có endpoint ở domain không nêu trong docs?
- TLS certificate/ATS/Android network security config có đúng không?
- Redirect sang host khác có truyền Authorization hay signed URL không?
- SDK có remote configuration thay đổi data collection behavior mà chưa qua app review không?

Allowlist network là **defense-in-depth**, không thay vendor contract hoặc privacy tests; library có thể dùng một endpoint được cho phép nhưng gửi dữ liệu không phù hợp.

### 9.6. Android test SDK auto-init

Với một debug test app đã cài `FieldMetricsSDK`, quan sát:

```text
Test A:
  clear app data and install fresh debug build
  launch app without opening analytics consent screen
  deny optional tracking/analytics
  network test proxy records zero unauthorized event uploads

Test B:
  opt in explicitly (if product policy permits)
  initialize allowed analytics
  send synthetic event without personal fields

Test C:
  withdraw consent, switch account, restart app
  no additional unauthorized collection/queue flush
```

Không kết luận Test A PASS nếu chỉ ấn nút Deny rồi tắt app sau 100 ms; SDK có thể batch upload muộn hoặc chạy từ Android provider/WorkManager. Kiểm khoảng thời gian/hệ điều hành đủ theo test policy, dùng fake vendor endpoint hoặc routing sandbox có quyền. Không bắt traffic tài khoản thực.

### 9.7. iOS test privacy manifest và behavior

```text
Static:
  inspect PrivacyInfo.xcprivacy in final app/archive/sdk
  compare declared collected data and API reasons
  review Info.plist/capabilities/linkage

Dynamic:
  fresh install, consent denied
  launch/background/reopen
  verify no unauthorized SDK data transfers to test endpoint
  grant consent, perform synthetic event
  withdraw consent, clear/reject future queue per policy
```

Với iOS, các policy cụ thể của Apple về privacy manifest, required-reason APIs và SDK signatures phải được xác minh theo thời điểm phát hành. Một **network capture trống** không chứng minh SDK không bao giờ gửi: test có thể không kích hoạt code path, app bị offline/ATS chặn, hoặc thư viện dùng batch upload sau đó. Cần kết hợp static + dynamic evidence.

### 9.8. Crash/diagnostic SDK phải đặc biệt chú ý

Crash SDK có thể nhận:

- Stack traces chứa URL/SQL query/exception messages có token/PII.
- Breadcrumbs chứa text nhập, report IDs hoặc user actions.
- Attachment/screenshot khi crash nếu tính năng bật.
- Device/OS/app build identifiers và user ID được gắn qua API.
- Background batches gửi lại khi online.

**Đừng set raw token/email/nội dung ghi chú làm user identifier hoặc breadcrumb.** Dùng opaque IDs được cấp quyền/giới hạn retention, redact error messages, tắt screenshots/attachments nếu chưa có mục đích hợp pháp và review vendor processing agreement. Một SDK “giúp debug” không có đặc quyền xem mọi dữ liệu người dùng.

### 9.9. Offline-first làm tăng yêu cầu quản lý SDK data queue

Nếu app mất mạng, SDK analytics/crash có thể lưu queue riêng trong sandbox, không cùng Room/SwiftData outbox của app. Khi logout hoặc rút consent:

1. Xác định SDK có queue persistence không.
2. Xác định queue có owner identity/PII không.
3. Gọi shutdown/reset/delete SDK APIs nếu có và đã được kiểm chứng.
4. Kiểm queue **không được gửi lại dưới account B** hoặc sau consent withdrawal.
5. Nếu SDK không hỗ trợ clear queue/disable, đánh giá remove/replace.
6. Không xóa nhầm user drafts/outbox nghiệp vụ khi chỉ muốn clear analytics.

Một SDK xóa cache local vẫn có thể đã gửi data lên vendor. Data deletion và retention phía vendor cần quy trình riêng, không coi local logout là yêu cầu xóa server hoàn tất.

## 10. Remediation: cập nhật, thay thế, cô lập hoặc chấp nhận có thời hạn

### 10.1. Phân cấp hành động

Khi finding có căn cứ, các lựa chọn có thể theo mức:

1. **Loại bỏ dependency** nếu tính năng không cần hoặc bị thay bằng API OS/native đủ đáp ứng.
2. **Nâng cấp lên bản fixed** với version + artifact được xác minh, test compatibility.
3. **Chuyển sang SDK/thư viện khác** có security support, provenance và privacy behavior tốt hơn.
4. **Vô hiệu hóa affected feature/code path** khi có thể kiểm chứng không còn reachable, tách khỏi artifact nếu cần.
5. **Hạn chế dữ liệu/input/exposure**, cải thiện validation, permissions, network policy như compensating controls.
6. **Chặn tạm rollout** nếu chưa có bằng chứng đủ hoặc impact cao.
7. **Chấp nhận rủi ro có thời hạn**, owner và mốc review rõ, khi mitigation/việc nâng cấp chưa khả thi và chính sách cho phép.

Đây không phải thứ tự tuyệt đối cho mọi vấn đề. Một SDK gửi location trái consent có thể phải **gỡ ngay** thay vì chờ bản mới; một lỗ hổng ở native codec có bản vá tin cậy thì update có thể là cách nhanh và ít rủi ro hơn viết decoder riêng.

### 10.2. Update direct dependency chưa chắc sửa transitive vulnerable component

Giả sử:

```text
Before:
  FieldImageKit 2.4.0 -> FieldImageCore 1.7.0 (affected)

After updating parent:
  FieldImageKit 2.4.1 -> FieldImageCore 1.7.0 (still affected)
```

Nâng parent từ 2.4.0 lên 2.4.1 **không chứng minh** transitive core đã được vá. Cần nhìn resolved graph. Nếu upstream phát hành `FieldImageKit 2.5.0 -> Core 1.7.3`, có thể đánh giá nâng cả hai. Nếu core version constraint xung đột, hãy xem migration/upgrade cả dependency tree hoặc thay thư viện, không ép bằng force rule một cách mù quáng.

### 10.3. Direct version override: khi nào nguy hiểm?

Trên Gradle, dependency constraints/strict versions/platform/forces có thể điều chỉnh phiên bản bắc cầu, nhưng:

- Thư viện cha có thể dùng API/ABI không còn tương thích với bản core mới.
- Một vendor đã tĩnh liên kết native code thì Gradle override không thay đổi binary embedded đó.
- Một class có thể được shaded/relocated trong jar, không bị đổi khi thêm dependency mới.
- Force resolution có thể che conflict đến khi runtime crash.
- Thay một transitive package có thể làm khác behavior auth/TLS/serialization.

Nếu buộc phải override, tạo **documented constraint** với advisory reference, kiểm bytecode/runtime tests, ghi owner và hạn review. Ưu tiên upstream-supported combination. Với SwiftPM/CocoaPods, package resolution và binary targets có semantics khác Gradle; không copy chiến thuật force version từ hệ này sang hệ khác.

### 10.4. Chia update thành các thay đổi dễ review

Một pull request cập nhật SDK nên gồm:

```text
PR title: Update FieldImageKit to reviewed fixed release
Reason: ADV-DEMO-001 affects transitive FieldImageCore < 1.7.3
Before: resolved FieldImageCore 1.7.0
After:  resolved FieldImageCore 1.7.3 or higher fixed version
Scope: Android release + iOS package/binary as applicable
Artifact proof: lockfile hashes, release packaged graph, SBOM delta
Security: original advisory and affected path, no remaining vulnerable binary
Privacy diff: manifest, capabilities, network/data collection unchanged or reviewed
Compatibility: startup, image decode, thumbnails, offline attachments
Regression: unit, integration, UI/device matrix, crash/ANR check
Rollout: staged, metrics, rollback version/feature fallback
```

**Toàn bộ package versions và advisory trong ví dụ là synthetic.** Một PR có thể nâng từng platform khác lúc nếu vendor không phát hành đồng thời, nhưng phải ghi **release nào/platform nào vẫn affected**. Không ghi “fixed everywhere” từ một Android dependencyInsight khi iOS đang dùng binary version cũ.

### 10.5. Regression quan trọng sau nâng SDK

| SDK | Kiểm chức năng | Kiểm security/privacy |
|---|---|---|
| Image decoder | JPEG/PNG/HEIC fixture, crop/rotate/EXIF, OOM/error | Malformed input theo bộ regression an toàn, không làm app crash/truy cập trái phép |
| Auth | Login, SSO redirect, refresh, MFA, logout, offline expiry | State/nonce, token storage, account isolation, TLS |
| Analytics | User action event, retry khi offline | No data pre-consent, opt-out/queue clearing, PII minimization |
| Crash | Crash report test synthetic và symbolication | Redaction, retention, upload endpoint, no tokens |
| Camera/media SDK | Capture/picker permission denied, device rotation | Optional permission only, no hidden background recording |
| Network SDK | TLS, HTTP errors, timeouts, redirects | Cert trust/pinning, no cleartext/secret logging |
| Storage/DB | Migrations, transactions, local drafts | Encryption/owner partition, logout cleanup |
| Build plugin | Deterministic build, correct signing/proguard | No unexpected network/file access, CI secret exposure |

Đừng kiểm chỉ **happy path**. Nâng SDK phiên bản lớn có thể đổi initialization, default data collection, deep link behavior, certificate validation hoặc callbacks. Test cả **permission denied, offline, lifecycle, background, account switch, malformed input và process recreation** trong phạm vi khả thi.

### 10.6. Rollback không đồng nghĩa downgrade an toàn

Nếu phát hiện bản SDK mới gây crash:

- Feature flag có thể vô hiệu hóa code path **chỉ khi app thực sự không init/execute affected code**.
- Downgrade về version từng có lỗ hổng chưa chắc chấp nhận được; có thể phải hotfix/disable feature, thay SDK hoặc chặn rollout.
- Backend/API có thể đã đổi schema; rollback client cần compatibility.
- iOS/Android app đã phát hành không thể thu hồi ngay mọi bản cũ; hãy thiết kế server-side mitigation/deprecation/telemetry theo policy.
- Data migrations/caches do SDK mới tạo có thể không tương thích khi downgrade; cần plan recovery.
- Cần biết chính xác app versions còn affected để ưu tiên release notes và support người dùng.

Một `kill switch` không xóa vulnerable binary khỏi bản app trên thiết bị; nếu code có thể bị kích hoạt qua exported component, reflection, initializer hoặc malicious input, disable UI không đủ mitigation. Chứng minh **unreachability** hoặc gỡ code mới có thể đưa rủi ro về mức chấp nhận.

### 10.7. Khi không có bản vá

Xây một decision record:

```text
Finding: ADV-DEMO-001, hypothetical
Affected artifact: FieldImageCore 1.7.0 in release candidate
Fixed version: none available for this platform (hypothetical branch)
Exposure: user-provided image path, currently enabled
Interim control: disable untrusted image import/codec path;
                 server-side validation where appropriate
Control evidence: test confirms no vulnerable path reachable
Remaining risk: binary still packaged / other entrypoints unknown
Owner: Mobile Security + Feature Owner
Expiry/review: explicit date; monitor vendor advisory/patch
Decision: BLOCK_RELEASE or TEMPORARY_EXCEPTION per risk policy
```

Nếu affected image decoder vẫn có thể xử lý ảnh crafted qua camera/import, **không có mitigation được chứng minh** thì quyết định an toàn có thể là block/restrict release. Không khuyến khích người học “tự viết exploit để xác nhận” trên production; dùng test fixture phòng thủ hoặc vendor regression cases trong môi trường kiểm soát.

## 11. CI/CD và chính sách dependency security

### 11.1. Chọn gate theo loại bằng chứng

```mermaid
flowchart TD
  A["Pull request changes dependency/SDK"] --> B["Resolve and lock version"]
  B --> C["Verify artifact hashes/provenance"]
  C --> D["Generate/compare SBOM + binary inventory"]
  D --> E["Run SCA/advisory checks"]
  E --> F["Security/privacy diff review"]
  F --> G["Unit/integration/UI regression"]
  G --> H{"Policy decision"}
  H -->|"PASS"| I["Sign/store release evidence"]
  H -->|"BLOCK"| J["Remediate or documented time-limited exception"]
  J --> B
```

Không nhất thiết mọi PR đều chạy đủ device matrix; có thể chia **PR gate**, nightly và release gate, nhưng một SDK version được ship ra production phải có bằng chứng tương ứng. Một “security gate” không nên chỉ kiểm scanner exit code và bỏ qua tool failure/network timeout.

### 11.2. Đầu vào và đầu ra cần công khai trong CI report

| Stage | Input | Output cần lưu |
|---|---|---|
| Dependency resolution | Exact source revision/lockfiles, tool versions | Resolved graph per release variant |
| Integrity | Approved repositories, hashes/signatures | Verification result và exceptions |
| Build | Signing policy, immutable inputs | Artifact hash, build provenance nếu có |
| SBOM | Manifest + packaged binaries | SBOM file, tool/coverage metadata |
| SCA | Exact component inventory | Findings với IDs/version, scan status |
| Privacy | Manifest diff, SDK list, config | Data-flow/permission review evidence |
| Regression | Synthetic fixtures, tests, device matrix | PASS/FAIL/BLOCKED theo tầng |
| Release decision | Findings + risk owners + exceptions | Signed-off decision, expiry/rollback |

Nếu scan service không thể truy cập, ghi `SCAN_UNAVAILABLE` và **fail-closed cho các gates quan trọng** theo policy; không tạo report rỗng `[]` rồi tuyên bố “0 vulnerabilities”. Có thể có cơ chế retry/quy trình vận hành ngoại lệ được phê duyệt cho CI outage, nhưng phải truy vết được, không mặc định bỏ qua.

### 11.3. Policy dạng pseudocode

```yaml
# Demonstration policy; not a specific scanner's real schema.
dependencySecurity:
  scope:
    - androidReleaseRuntime
    - iosReleaseDependencies
    - nativeBundledLibraries
    - buildPlugins
  rules:
    failIfScanUnavailable: true
    requireResolvedVersions: true
    requireApprovedSources: true
    requireSbomAndCoverageReport: true
    blockKnownExploitedApplicableFindings: true
    blockHighImpactReachableFindingsWithoutMitigation: true
    requirePrivacyReviewOnNewSdk: true
    requireExpiryAndOwnerForExceptions: true
  releaseEvidence:
    - artifactHash
    - sbomReference
    - reviewDecision
    - regressionSummary
```

Tất cả trường trên là **chính sách khái niệm**, không phải YAML hỗ trợ sẵn bởi Gradle/SwiftPM/scanner. Với policy thực, xác định rõ taxonomy/severity/affected determination, exceptions và security sign-off theo tổ chức. Không dùng một ngưỡng “block CVSS≥7” làm chính sách duy nhất: một SDK privacy violation không có CVSS vẫn đáng chặn.

### 11.4. CI bot cập nhật thư viện có cần duyệt không?

Dependency update bots có thể giảm thời gian phát hiện bản vá, nhưng phải:

1. Pin bot action/container/tool version và kiểm permissions.
2. Tạo PR có lockfile/manifest/merged permissions/privacy diff.
3. Scan exact candidate artifacts và kiểm vendor changelog.
4. Test nguồn API/ABI và security-sensitive flows.
5. Yêu cầu reviewer cho high-risk SDK (auth, camera, analytics, payment, network, native codec).
6. Không auto-merge major version/binary mới chỉ vì scanner “green”.
7. Đảm bảo bot không có quyền đọc/ghi signing keys hoặc publish artifacts khi không cần.

Một automated update chưa qua review có thể thay rủi ro version cũ bằng rủi ro supply chain của package mới. Automation giúp **phát hiện và tổ chức**, không thay accountability.

### 11.5. Least privilege trên CI

Build plugins/scripts được chạy trong môi trường có thể chứa credentials. Giảm blast radius:

- Tách build/test khỏi release signing, publish tokens chỉ cấp cho workflow cần.
- PR từ nhánh/fork không tin cậy không có quyền tới secrets/signing keys.
- Dùng temporary/short-lived credentials hoặc scoped identities khi hạ tầng hỗ trợ.
- Network egress được giới hạn theo policy trong sensitive jobs nếu khả thi.
- Pin dependencies/actions và review script phases Gradle/CocoaPods.
- Giữ artifact/checksum/logs với retention/quyền đọc phù hợp.
- Tách các môi trường production/staging và bảo vệ quyền ghi vào registry.
- Nếu nghi compromise, thực hiện incident response/rotate exposed tokens theo quy trình, không chỉ update package.

Security của app phụ thuộc cả **artifact đang ship** lẫn **pipeline tạo artifact**. Runtime SCA sạch không chứng minh build plugin không thể sửa mã khi CI ký release.

### 11.6. Exception phải hết hạn và chỉ đúng phạm vi

Một ngoại lệ ví dụ:

```text
Exception ID: SEC-EX-042 (synthetic)
Advisory: ADV-DEMO-001
Component: FieldImageCore / ecosystem / exact version
Affected builds: Android prod release candidate vX.Y.Z only
Reason: no compatible fix available before release freeze
Controls: image import disabled + verified no other decoder entrypoint
Owner: Mobile Security
Approver: designated risk owner
Expires: example date according to organization policy
Review triggers: new vendor fix, feature reenabled, package updated
```

Không đặt ignore rule wildcard cho mọi advisories của package. Exemption cần **exact finding + exact scope + evidence + review trigger**; nếu đổi target OS, thêm ảnh từ nguồn mới hoặc update decoder, phải triage lại. Một exception do team tự ký không thay quyền của tổ chức/cơ quan quản lý khi có yêu cầu bắt buộc.

### 11.7. Monitor sau phát hành

Lỗ hổng có thể được công bố **sau khi version đã được ship**. Vì vậy:

- Lưu SBOM/artifact inventory cho từng release đang được người dùng dùng.
- Theo dõi security advisories/vendor bulletins tương ứng thành phần.
- Có owner nhận notification và triage theo mức phơi bày thực.
- Biết app versions/platform/ABIs affected để ưu tiên rollout.
- Có cơ chế feature mitigation phù hợp và strategy xử lý users chưa update.
- Cập nhật privacy disclosures nếu SDK data practices thay đổi.
- Xác minh kill switch không thay việc phát hành bản vá khi code vẫn reachable.

Không đợi đến lần xây app mới mới scan lại dependency của app đã phát hành. Nhưng cũng không auto-trigger một emergency update từ mọi advisory thiếu context; cần xác minh nguồn và applicability.

## 12. Quy trình review thay đổi SDK trong pull request

### 12.1. Trước khi merge: so “trước / sau” có hệ thống

Một PR thay SDK không chỉ thay version number. Checklist diff:

```text
Source-level:
  dependency declarations, version catalogs
  Package.resolved / Podfile.lock
  vendor changelog, patch notes, license
  build scripts / post-install hooks / plugin tasks

Resolved/packaged:
  release dependency graph, transitive versions
  bundled AAR/JAR/.so/.framework/.xcframework
  artifact hashes, binary slices, embedded resources

Security/privacy:
  advisory matches, SBOM delta, unresolved findings
  Android Merged Manifest permissions/components
  iOS PrivacyInfo.xcprivacy, Info.plist, entitlements
  SDK endpoints, data collection, auto-init, consent

Runtime/regression:
  login, media, offline, lifecycle, permissions denied
  network TLS/redirects, memory/crash, account switch
  old-to-new app upgrade, release build smoke tests
```

Một PR chỉ có `build.gradle.kts` đổi một dòng nhưng kéo thêm hai .so files và một new exported Android component **không thể coi là low-risk edit**. Ngược lại, một version update đổi nhiều lockfile entries do resolver nhưng không đóng gói tất cả vào app vẫn cần phân loại đúng phạm vi runtime/build.

### 12.2. Review questions cho dependency PR

| Câu hỏi | Evidence tối thiểu |
|---|---|
| Vì sao cần thêm/nâng SDK? | Feature need hoặc advisory |
| Có native/platform alternative? | Short evaluation |
| Phiên bản resolved release là gì? | Graph/lockfile |
| Package origin và integrity? | Approved source, hash/signature khi có |
| Transitive graph thay đổi gì? | Before/after graph/SBOM delta |
| Quyền/entitlement nào thêm? | Merged Manifest/Info.plist diff |
| Data collection/retention thay đổi? | Vendor docs + tests |
| Có advisory chưa xử lý? | SCA report + triage evidence |
| API/ABI/behavior breaking? | Changelog + regression results |
| Có rollback/kill feature? | Release plan với điều kiện an toàn |
| Ai duyệt và khi nào tái kiểm? | Owner/decision record |

### 12.3. Phân quyền reviewer theo tác động

Không phải mọi thay đổi dependency đều cần cùng số người, nhưng với các SDK **đăng nhập, thanh toán, crypto/TLS, camera/media native decoder, crash/analytics và build/signing plugin**, nên có review chuyên sâu ở security/privacy/release đúng năng lực. Reviewer cũng cần biết:

- Package có làm đổi contract với backend không?
- Có cần update app store privacy disclosures hoặc permissions strings không?
- Có yêu cầu key rotation, data migration hoặc reconsent không?
- Có tác động tới users ở OS version tối thiểu không?
- SDK vendor có khả năng backport và thông báo khi có incident không?

Một chữ “approved” thiếu artifact identity và scope không hữu ích khi phải truy tìm 6 tháng sau.

### 12.4. Quan sát sau rollout

Sau khi thay SDK:

- Theo dõi crash/ANR rate, startup time, app size và memory regression.
- Kiểm số lượng/loại network destinations và data categories theo chính sách privacy.
- Theo dõi lỗi login/redirect/refresh, malformed media, permission denial và background tasks.
- So các app versions trên Android/iOS để biết platform nào đã nhận fix.
- Lưu exact release artifact hash/SBOM và review evidence.
- Nếu xảy ra regression, rollback/disable feature chỉ theo risk assessment và compatible data migrations.

Monitoring nên dùng data đã tối thiểu hóa: không lấy full user image hoặc raw token chỉ để kiểm SDK mới.

## 13. Thiết kế test cho SDK: static, integration, dynamic và privacy

### 13.1. Tại sao một loại test không đủ?

| Tầng | Kiểm được | Không thể tự chứng minh |
|---|---|---|
| Dependency graph unit/static | Resolved package versions, scopes | Chính xác mọi mã vendored trong binary |
| SBOM/SCA | Known advisory matches, inventory | Không có vulnerability chưa công bố |
| Build artifact inspection | Android/iOS packaged libs/permissions | SDK thật sự gửi dữ liệu trong mọi path |
| Unit fake SDK | Logic app gating consent, retry, logout | SDK vendor thực tuân thủ fake semantics |
| Integration sandbox SDK | Runtime init/actual requests của SDK bản được dùng | Behavior production trên mọi cấu hình/remote flags |
| Device privacy test | OS permissions, background, network, storage | Backend vendor retention/deletion hoàn toàn |
| Backend/vendor contractual check | Data flow/retention assurance | Mã SDK trên device hoàn toàn giống cam kết |
| Security review/provenance | Identity, trust, supply chain | Runtime code không có bug logic |

Một test “SDK không gửi request trong 1 giây sau cold start” chưa đủ cho SDK có batching 60 giây hoặc retry offline. Ngược lại, một scanner phát hiện impacted package nhưng không chứng minh app có đường gọi code đó. Kết hợp bằng chứng ở nhiều tầng và ghi rõ giới hạn.

### 13.2. Android: tách interface SDK khỏi domain

```kotlin
interface OptionalAnalytics {
    suspend fun initialize()
    suspend fun trackSafeEvent(event: String)
    suspend fun shutdownAndClearQueue()
}

sealed interface AnalyticsConsent {
    data object Unknown : AnalyticsConsent
    data object Denied : AnalyticsConsent
    data object Granted : AnalyticsConsent
}

class ConsentAwareAnalytics(
    private val sdk: OptionalAnalytics
) {
    private var consent: AnalyticsConsent =
        AnalyticsConsent.Unknown

    suspend fun setConsent(next: AnalyticsConsent) {
        if (consent == next) return
        val previous = consent
        consent = next

        if (next is AnalyticsConsent.Granted &&
            previous !is AnalyticsConsent.Granted) {
            sdk.initialize()
        } else if (next !is AnalyticsConsent.Granted &&
                   previous is AnalyticsConsent.Granted) {
            sdk.shutdownAndClearQueue()
        }
    }

    suspend fun track(event: String) {
        if (consent is AnalyticsConsent.Granted) {
            sdk.trackSafeEvent(event)
        }
    }
}
```

**Đây là skeleton giáo dục**, không phải consent engine production:

- Nó chưa xử lý crash/restart, state bền, concurrency, vendor network callbacks hoặc thread-safety.
- Trong một hệ thống thực, lưu consent theo owner/purpose theo chính sách, serialize transitions và kiểm SDK có thể auto-init ngoài interface hay không.
- Nếu `sdk.initialize()` throw, state của skeleton có thể được đặt Granted nhưng SDK chưa active; production phải có state machine/rollback/retry rõ.
- SDK không hỗ trợ shutdown/clear queue thì không thể khẳng định rút consent làm ngừng gửi data. Có thể phải remove/replace SDK.
- Event input nên là enum/allowlisted property schema, không cho raw user-entered string, token, email, filename hoặc location.
- Gating ở wrapper **không đủ** nếu Android manifest provider tự init SDK trước khi wrapper được gọi.

Điểm học tập là phải có một **biên rõ để test** sự khác nhau giữa `Denied` và `Granted`, không lạm dụng SDK singleton khắp UI khiến privacy audit không tìm được call sites.

### 13.3. Unit fake cho một số hành vi consent

```kotlin
class SpyAnalytics : OptionalAnalytics {
    var initializeCalls = 0
    var eventCalls = 0
    var shutdownCalls = 0

    override suspend fun initialize() {
        initializeCalls++
    }

    override suspend fun trackSafeEvent(event: String) {
        eventCalls++
    }

    override suspend fun shutdownAndClearQueue() {
        shutdownCalls++
    }
}

// Example assertions in a coroutine-capable unit test:
// val spy = SpyAnalytics()
// val policy = ConsentAwareAnalytics(spy)
// policy.setConsent(AnalyticsConsent.Denied)
// policy.track("photo_opened")
// check(spy.initializeCalls == 0 && spy.eventCalls == 0)
// policy.setConsent(AnalyticsConsent.Granted)
// policy.track("photo_opened")
// check(spy.initializeCalls == 1 && spy.eventCalls == 1)
```

Đây là đoạn logic để đặt vào test runner có hỗ trợ suspend/`runTest`. **Chưa có test nào được chạy trong bài**. Ngay cả khi check PASS, nó chỉ chứng minh wrapper không gọi fake trước consent, không chứng minh SDK thật không có auto-init hoặc background queue upload. Đó là lý do cần runtime privacy test riêng.

### 13.4. iOS: explicit dependency injection và gate

```swift
import Foundation

protocol OptionalMetricsSDK: Sendable {
    func initializeIfAllowed() async throws
    func recordAllowedEvent(_ event: String) async
    func disableAndClearQueue() async throws
}

enum MetricsPermission: Sendable, Equatable {
    case unknown
    case denied
    case granted
}

actor MetricsGate {
    private var permission: MetricsPermission = .unknown
    private let sdk: any OptionalMetricsSDK

    init(sdk: any OptionalMetricsSDK) {
        self.sdk = sdk
    }

    func setPermission(_ next: MetricsPermission) async throws {
        if permission == next { return }
        let wasGranted = permission == .granted

        if next == .granted {
            try await sdk.initializeIfAllowed()
        } else if wasGranted {
            try await sdk.disableAndClearQueue()
        }
        permission = next
    }

    func track(_ event: String) async {
        guard permission == .granted else { return }
        await sdk.recordAllowedEvent(event)
    }
}
```

**Mã giả định Swift Concurrency:** actor methods **reentrant khi await**, nên nếu hai tasks gọi `setPermission` liên tiếp, một lần init có thể hoàn thành sau một lần revoke. Production phải thêm transition generation/serialization hoặc adapter hỗ trợ cancel/disable một cách chắc chắn. Nếu vendor SDK không thread-safe, cần gọi trên đúng executor/main actor theo tài liệu. Nếu `disableAndClearQueue()` throw, cần trạng thái thất bại minh bạch và ngăn event mới, không tự đánh dấu “đã rút consent thành công”. Một ứng dụng yêu cầu quản lý consent tinh vi phải dùng state machine được review, không copy skeleton này vào production rồi cho rằng đã bảo đảm privacy.

### 13.5. Hãy kiểm chính SDK thật ở sandbox

```text
Fixture: fresh install, debug-only app, synthetic test account
Network: authorized test proxy / fake SDK vendor endpoint
Consent state: DENIED

Phase 1: launch app (no optional feature usage)
  Expected: no unauthorized SDK upload; check auto-init.

Phase 2: background and reopen after controlled wait/trigger
  Expected: no queued pre-consent data flush.

Phase 3: grant consent according to product policy
  Expected: only allowed synthetic events/data categories.

Phase 4: withdraw consent while offline
  Expected: future events blocked, queued events dealt with
            according to documented vendor/user policy.

Phase 5: reconnect, logout A, login B
  Expected: no event belonging to A gets sent as B.
```

**Không dùng dữ liệu/tài khoản người dùng thật**. Nếu SDK vendor endpoint thật bắt buộc được dùng trong test, cần thỏa thuận/permission riêng và thực hiện data minimization. Không bật HTTPS MITM bằng trust-all trong app release chỉ vì muốn bắt traffic.

### 13.6. Lỗ hổng decoder: test phòng thủ, không tự khai thác

Với `ADV-DEMO-001` giả định, các tests hợp lý:

- Đọc release binary/SBOM để chứng minh core version đã fixed.
- Kiểm ảnh synthetic JPEG/PNG/HEIC đúng, ảnh định dạng không hỗ trợ được reject an toàn.
- Kiểm ảnh hỏng/truncated/metadata bất thường bằng **fixtures hợp pháp** mà test harness kiểm soát.
- Kiểm app không OOM/crash khi ảnh có dimensions quá lớn; giới hạn decode size.
- Kiểm thumbnail lifecycle, cancellation, file URI access, EXIF removal khi cần.
- Kiểm actual native slice trên Android API/iOS device targets, không chỉ simulator.
- Theo dõi crashes có stack native codec sau staged rollout và đối chiếu symbols.

**Không cần viết hoặc phát tán payload exploit** để chứng minh quy trình review. Chạy bộ regression chính thức từ vendor hoặc test synthetic an toàn trên thiết bị được phép; nếu chưa có bộ test đủ coverage, ghi hạn chế vào decision record.

### 13.7. Security smoke test khi update auth SDK

Một SDK auth mới có thể thay đổi:

```text
OAuth authorization request/state/nonce
  -> system browser callback
  -> token exchange/session save
  -> app resume/deep link route
  -> token refresh and logout
```

Test:

1. Callback sai state/nonce bị từ chối, không cấp session.
2. Token/session secrets chỉ nằm trong approved storage, không trong Logcat/OSLog.
3. Redirect URL schemes/associated domains chỉ nhận callback từ nguồn hợp lệ.
4. Logout A rồi B login không hồi sinh account A qua callback tới muộn.
5. Token expiry/refresh revoked gây reauth, không giữ UI private sai.
6. Không gửi token sang host bên thứ ba khi redirect hoặc analytics event.
7. Offline app mở lại phân biệt cached UI và authenticated authorization.
8. SDK mới không yêu cầu excessive Keychain group/Android permission ngoài mục đích.

Một unit fake “login success” **không chứng minh OAuth/server authorization**; cần integration test và review backend configuration.

### 13.8. Test build plugin supply-chain boundary

Build plugin ở fixture `LIB-06` có quyền khác runtime app. Kiểm:

- Plugin version/repository được pin/allowlist.
- Có phát sinh file ngoài expected outputs, đọc env/secrets/keystore trái phép không?
- Có network egress ngoài approved build artifacts/repositories không?
- PR từ nguồn không tin cậy có vô tình chạy plugin với release secrets không?
- Outputs có deterministic trong môi trường kiểm soát không?
- Binary release hash/SBOM có khớp build evidence được review không?
- Nếu plugin từng bị compromise, signing/publish credentials đã được đánh giá/rotate theo incident playbook chưa?

Không cần cố khai thác CI. Dùng sandbox test build, least-privilege credentials hoặc test secrets, audit scripts và kiểm pipeline permission boundaries.

## 14. Ma trận kiểm thử thư viện, SDK và lỗ hổng phụ thuộc

**Các ca `SEC-01…SEC-80` dưới đây là test plan đề xuất, chưa thực thi.** Mã case không đồng nghĩa với số test scripts thực tế: một case có thể yêu cầu nhiều tầng. Báo cáo **PASS** khi chạy và có evidence đúng tầng; **FAIL** khi expected không đạt; **BLOCKED** khi thiếu thiết bị/vendor/test fixture; **N/A** nếu không áp dụng có lý do. Ví dụ `SEC-27` có thể `UNIT=PASS` nhưng `IOS_ARCHIVE=NOT_RUN`; không ghi chung “all PASS”.

### 14.1. Kiểm kê và dependency graph (SEC-01…SEC-16)

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **SEC-01** | Thêm `FieldImageKit 2.4.0` | Có inventory record owner/purpose/version/origin | Inventory |
| **SEC-02** | Graph có `FieldImageCore 1.7.0` bắc cầu | Tìm được transitive edge và resolved version | SCA/graph |
| **SEC-03** | Có 1.6.5 → 1.7.0 version conflict | Không nhận nhầm cả hai versions chắc chắn packaged | Gradle |
| **SEC-04** | Android debug-only preview tools | Không nằm trong release runtime nếu policy yêu cầu | Android variant |
| **SEC-05** | Gradle build plugin có quyền CI | Được kiểm separately, không bỏ do absent APK | Build security |
| **SEC-06** | Android release có arm64 .so | Binary inventory/SBOM ghi slice và vendor mapping | Binary |
| **SEC-07** | Binary codec chứa nested third-party C lib | Coverage gap/vendor SBOM được ghi, không claim full | SBOM |
| **SEC-08** | Xcode SPM package có pinned revision | `Package.resolved` được verify theo release | SwiftPM |
| **SEC-09** | SwiftPM branch-based version drift | Phát hiện unpinned/mutable resolution ngoài policy | SwiftPM/CI |
| **SEC-10** | `Podfile` đổi, `Podfile.lock` không cập nhật | CI báo mismatch, không silent re-resolve | CocoaPods |
| **SEC-11** | Pod có vendored XCFramework | Artifact binary được kiểm, không chỉ podspec text | iOS binary |
| **SEC-12** | Hai app release khác versions | SBOM phân tách Android/iOS/build/version | Inventory |
| **SEC-13** | Một library được linked static/shaded | Tìm coverage gap dù package name không hiển thị | Binary review |
| **SEC-14** | App AAB có dynamic feature module | Kiểm thành phần theo release/feature scope | Android artifact |
| **SEC-15** | Package đổi name nhưng content giống | Match theo origin/artifact, không chỉ marketing name | SCA |
| **SEC-16** | Component inventory không có owner nội bộ | Báo BLOCKED cho approval, yêu cầu assignment | Governance |

### 14.2. Advisory, reachability, triage (SEC-17…SEC-32)

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **SEC-17** | `ADV-DEMO-001` affected core dưới 1.7.3 | Resolved 1.7.0 được triage potential affected | Advisory |
| **SEC-18** | Scanner match package khác ecosystem trùng tên | False positive documented với exact identity | Triage |
| **SEC-19** | Release artifact không chứa affected code | Có proof not present, không chỉ suy từ UI | Binary |
| **SEC-20** | Affected decoder reachable từ ảnh import | Exposed path được ghi rõ, không claim no impact | Code review |
| **SEC-21** | Scanner không đọc được binary XCFramework | Kết quả UNKNOWN/BLOCKED, không gọi CLEAN | Coverage |
| **SEC-22** | Vendor backport fix cùng version cũ | Yêu cầu nguồn/binary evidence trước not affected | Triage |
| **SEC-23** | Advisory có CVSS cao, feature không có trong artifact | Phân biệt severity và applicability có bằng chứng | Triage |
| **SEC-24** | No CVE nhưng analytics gửi location không consent | Privacy finding vẫn được mở và xử lý | Privacy |
| **SEC-25** | Vendor advisory modified sau lần scan | Reevaluate affected range và fix mapping | Monitoring |
| **SEC-26** | Scanner service timeout/403/429 | SCAN_UNAVAILABLE, không báo zero findings | CI |
| **SEC-27** | Version 1.7.3 giả đã vá core | Verify exact Android packaged core artifact | Android release |
| **SEC-28** | Android đã fixed, iOS binary vẫn 2.4.0 | Report per-platform, không claim fixed everywhere | Release |
| **SEC-29** | Security exception hết hạn | Gate yêu cầu re-review hoặc block theo policy | Governance |
| **SEC-30** | Feature/config thay sau not-affected exception | Trigger fresh triage, không reuse conclusion | Governance |
| **SEC-31** | SDK không còn được hỗ trợ security | Plan replace/mitigate, không bỏ qua chỉ vì no CVE | Lifecycle |
| **SEC-32** | Multiple advisories tương quan cùng package | Dedupe identifiers nhưng giữ mọi affected conditions | SCA |

### 14.3. Integrity, provenance và build/release (SEC-33…SEC-48)

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **SEC-33** | Repository URL sai namespace/typosquat | Dependency bị chặn/flag trước resolution | Supply chain |
| **SEC-34** | Dependency artifact checksum đổi bất ngờ | Verification fails, cần provenance review | Integrity |
| **SEC-35** | Initial checksum lấy từ nguồn không tin | Review không coi checksum alone là trust proof | Security review |
| **SEC-36** | Dynamic Maven version trong release | Dependency locking/resolution policy phát hiện | Gradle |
| **SEC-37** | SwiftPM exact pin nhưng binaryTarget URL thay | Kiểm binary checksum/origin riêng | SwiftPM |
| **SEC-38** | CocoaPods post-install script thêm network task | Security review/CI permission boundary | Build |
| **SEC-39** | New Gradle plugin task đọc env secrets | Least-privilege sandbox/review, không phát hành | Build |
| **SEC-40** | PR từ fork chạy CI | Không được cấp signing keys/production tokens | CI |
| **SEC-41** | Release AAB/IPA hash không khớp reviewed artifact | Chặn publish, điều tra build provenance | Release |
| **SEC-42** | SBOM generator không thấy native codec | Coverage report nêu thiếu, yêu cầu vendor evidence | SBOM |
| **SEC-43** | Artifact được ký nhưng vendor identity sai | Reject/chặn cho tới khi xác minh trust chain | Provenance |
| **SEC-44** | Bot mở PR major auth SDK update | Không auto-merge thiếu review/test | PR governance |
| **SEC-45** | Release build chứa debug HTTP body interceptor | Fail security gate, remove interception | Android/iOS build |
| **SEC-46** | Artifact version changed nhưng SBOM cũ | CI phát hiện release hash/SBOM mismatch | Release |
| **SEC-47** | SBOM/source graph khác packaged binary | Phát hiện và ghi reconciliation gap | Supply chain |
| **SEC-48** | Vendor binary signing/manifest thiếu evidence | Review request/block/alternative plan | Vendor risk |

### 14.4. Manifest, privacy và hành vi SDK trên thiết bị (SEC-49…SEC-64)

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **SEC-49** | Android AAR tự thêm location permission | Merged Manifest diff được review, remove/justify | Android manifest |
| **SEC-50** | SDK thêm exported Activity/Receiver | Permission/intent guard và exported scope được test | Android security |
| **SEC-51** | SDK provider auto-init ở cold start | Phát hiện init trước user action/consent | Android device |
| **SEC-52** | SDK request cleartext/weak TLS config | Không mở network security toàn app ngoài policy | Android/iOS config |
| **SEC-53** | Optional analytics ở consent DENIED | Không upload events/identifiers trái policy | Device privacy |
| **SEC-54** | Consent GRANTED với synthetic data | Chỉ allowed events/fields gửi đúng endpoint | Integration |
| **SEC-55** | Withdraw consent khi SDK offline queued | No unauthorized future flush, queue xử lý đúng | Privacy/lifecycle |
| **SEC-56** | Logout A rồi B login khi analytics queue có A | Không gửi A event như B | Security |
| **SEC-57** | Crash SDK nhận exception chứa raw token | Redaction/no token trong outbound report | Privacy |
| **SEC-58** | SDK gửi ảnh/EXIF không cần thiết | Data minimization và consent review fail | Media security |
| **SEC-59** | iOS PrivacyInfo.xcprivacy thiếu theo requirement áp dụng | Pre-release compliance gate không pass | iOS archive |
| **SEC-60** | iOS SDK khai báo collected data khác behavior | Mở finding, không tin manifest tự chứng minh | Privacy |
| **SEC-61** | iOS SDK cần required-reason API | Reason/applied policy và actual use được review | iOS platform |
| **SEC-62** | iOS SDK thêm background mode/keychain group | Entitlements/Info.plist delta được kiểm | iOS configuration |
| **SEC-63** | SDK redirect sang host chưa duyệt | Không leak auth/trace tokens, URL policy rõ | Network security |
| **SEC-64** | OS permission denied, optional SDK feature không dùng được | App graceful fallback, không lạm quyền | UX/security |

### 14.5. Fix, regression, exception và hậu phát hành (SEC-65…SEC-80)

| Mã | Tình huống | Expected | Tầng |
|---|---|---|---|
| **SEC-65** | Update FieldImageKit parent nhưng Core còn 1.7.0 | Không đóng finding, resolved core vẫn affected | Dependency graph |
| **SEC-66** | Update core lên version fixed 1.7.3 giả | Lockfile/packaged binary/sbom delta đều khớp | Release |
| **SEC-67** | Override transitive core gây ABI regression | Test phát hiện crash/method mismatch | Android/iOS integration |
| **SEC-68** | Decoder nhận malformed synthetic image | Không crash/OOM; error handling đúng policy | Media device |
| **SEC-69** | Auth SDK update đổi OAuth callback | State/nonce/owner checks vẫn hoạt động | Auth security |
| **SEC-70** | Crash SDK update đổi default collection | No secrets/unauthorized screenshots in reports | Privacy |
| **SEC-71** | SDK update đổi network destination | Manifest/data-flow/allowlist review required | Network |
| **SEC-72** | Update gây 503 trong login/offline sync | Regression paths được kiểm, rollback plan rõ | End-to-end |
| **SEC-73** | Vendor không có fixed iOS binary | Quản release iOS riêng, không claim global fix | Release |
| **SEC-74** | High-impact applicable finding chưa có mitigation | Block/exception theo policy với owner và expiry | Governance |
| **SEC-75** | Exception wildcard mọi CVEs của SDK | Gate từ chối không đủ scope/evidence | Governance |
| **SEC-76** | Scanner PASS nhưng network privacy test FAIL | Release không được coi đạt | Release gate |
| **SEC-77** | Android/iOS device test chưa chạy | Status BLOCKED/NOT_RUN chứ không PASS | Evidence |
| **SEC-78** | Published version cũ sau advisory mới | Inventory tìm đúng affected app versions | Monitoring |
| **SEC-79** | Suspected plugin compromise và CI token exposed | Incident response/rotate credentials, không chỉ bump version | Supply chain |
| **SEC-80** | Fixture LIB-01…08/ADV-DEMO-001…004, hai nền tảng | Triage từng finding riêng + evidence từng scope | Case study |

### 14.6. Ưu tiên khi nguồn lực có hạn

Hãy ưu tiên **nguy cơ có thể lộ dữ liệu, mã không tin cậy và bản phát hành thiếu kiểm soát**: `SEC-17…24`, `SEC-33…48`, `SEC-49…63`, `SEC-73…79`. Tiếp theo kiểm remediation/compatibility `SEC-65…72`, sau đó hoàn thiện coverage cho inventory `SEC-01…16` và reporting. Cách ưu tiên phải điều chỉnh theo threat model; không mặc định 80 tests có cùng trọng số. Đặc biệt, nếu một SDK thu thập dữ liệu trái consent, đừng đợi hoàn tất mọi test không liên quan mới xử lý.

## 15. Bài thực hành tổng hợp: phát hiện phụ thuộc bắc cầu có rủi ro

### 15.1. Đề bài

Bạn là kỹ sư phụ trách bảo mật của ứng dụng **Nhật ký hiện trường** trên Android/iOS. Bản release candidate dùng thư viện image, auth, analytics, crash và plugin build theo các mã `LIB-01…LIB-08`. Security scanner vừa báo cảnh báo giả `ADV-DEMO-001` cho `FieldImageCore`, trong khi nhóm sản phẩm muốn bổ sung `FieldMetricsSDK` vào bản phát hành mới. Đội phát hành chỉ có một bộ tests synthetic, một Android test device và một iPhone test device; không có quyền truy cập toàn bộ mã nguồn vendor XCFramework.

**Nhiệm vụ:** quyết định từng finding là affected, not affected, unknown hay privacy risk; nêu evidence cần thu; đề xuất remediation, test và gate. **Tách từng nhánh** khi giả định khác nhau. Không có advisory thực hay kết quả scanner/device nào đã được cung cấp; kết luận chỉ áp dụng cho fixture.

### 15.2. Dữ liệu ban đầu

```text
Android release candidate:
  FieldImageKit 2.4.0
    -> FieldImageCore 1.7.0
  FieldAuthSDK 5.1.0
  FieldMetricsSDK 3.0.0 (new)
  FieldCrashSDK 4.2.0
  FieldBuildPlugin 1.2.0 (CI-only)

iOS release candidate:
  SwiftPM FieldImageKit 2.4.0
  FieldNativeCodec.xcframework 2.4.0 (binary)
  FieldAuthSDK 5.1.0
  FieldMetricsSDK 3.0.0
  FieldCrashSDK 4.2.0

Hypothetical findings:
  ADV-DEMO-001:
    FieldImageCore before 1.7.3, crafted-image decoder issue
    fixed version 1.7.3 on supported source platforms
  ADV-DEMO-002:
    analytics might send location before consent if misconfigured
  ADV-DEMO-003:
    build plugin source/provenance evidence is missing
  ADV-DEMO-004:
    native iOS binary provenance/privacy evidence is incomplete
```

**Quan trọng:** không suy rằng `FieldNativeCodec.xcframework 2.4.0` chắc chắn chứa đúng `FieldImageCore 1.7.0`. Đây là **một giả thuyết cần vendor/binary evidence**. Cũng không suy `FieldMetricsSDK 3.0.0` trên thiết bị thật đã gửi location; đó là nguy cơ trong fixture cần test.

### 15.3. Nhiệm vụ A — Triage direct/transitive trên Android

Giả định Gradle release graph synthetic:

```text
FieldImageKit 2.4.0
  -> FieldImageCore 1.7.0

Advisory affected: FieldImageCore < 1.7.3
Fixed: 1.7.3 (hypothetical)
```

Người học trả lời:

1. Version nào trong release graph cần xử lý?
2. Mở `dependencyInsight` cho artifact nào và configuration nào?
3. Phải xem đường nhập ảnh nào để chứng minh reachability?
4. Nâng `FieldImageKit` lên 2.4.1 có đủ nếu core vẫn 1.7.0 không?
5. Tại sao phải scan release .so nếu vendor xử lý ảnh bằng native binary?
6. Cần test những luồng camera/photo picker/ảnh offline nào sau update?
7. Nếu fix hiện có nhưng không tương thích Android API tối thiểu, nên quyết định gì?

**Tự đối chiếu:**

| Bước | Kết luận theo fixture |
|---|---|
| Resolved version | Core 1.7.0 nằm trong affected range giả định |
| Reachability | Có thể nhập ảnh từ người dùng → điều tra decoder path |
| Nâng cấp parent-only | Chưa đủ khi core vẫn 1.7.0 |
| Bằng chứng fix | Exact resolved/bundled 1.7.3+ trong Android release |
| Native | Vendor cần chứng minh binary/ABI đã rebuild fixed code |
| Regression | Decode synthetic, malformed media, offline attachment, device crashes/memory |
| Decision | Update/remove/mitigate; không mark FIXED trước khi kiểm chứng |

Đây là **suy luận theo dữ liệu dựng sẵn**, không là kết quả thực thi lệnh. Một app có thể chỉ decode ảnh do server tạo và không nhận external input; khi đó reachability khác, phải ghi rõ.

### 15.4. Nhiệm vụ B — iOS binary thiếu chứng cứ

Giả định `FieldNativeCodec.xcframework 2.4.0` không công bố list nested dependencies và không có security bulletin đủ chi tiết.

**Không được** viết “vẫn ở version 2.4.0 nên chắc chắn bị ADV-DEMO-001”; cũng không được viết “scanner không báo CVE nên chắc chắn an toàn”. Hãy:

1. Yêu cầu vendor mapping package version ↔ native codec source commit/security patch.
2. Xác minh hash/signature/binary slices của exact XCFramework nhúng vào IPA.
3. So privacy manifest/SDK required-reason usage theo chính sách Apple áp dụng.
4. Kiểm binary scan nếu tool có khả năng và ghi coverage limitations.
5. Test ảnh synthetic/malformed trên iPhone được cấp quyền.
6. Nếu không chứng minh được exposure/fix, giữ status **UNKNOWN/EVIDENCE_GAP** và xin quyết định risk owner hoặc dùng alternative đã được phê duyệt.

**Tự đối chiếu:** iOS cần **quyết định riêng** với Android. Một Gradle graph Android sạch không sửa rủi ro của binary XCFramework iOS.

### 15.5. Nhiệm vụ C — Analytics SDK có rủi ro quyền riêng tư

Giả định **một lượt test synthetic độc lập** cho thấy:

```text
Fresh test install -> app starts.
User has not granted optional analytics consent.
FieldMetricsSDK initializes automatically through platform hook.
Test network collector observes an event containing
  synthetic fine-location fields.
SDK may queue events while offline, then upload on reconnect.
```

**Yêu cầu học viên:**

1. Đây có cần chờ CVE mới mở finding không?
2. Nên kiểm manifest/Info.plist/privacy manifest và auto-init ở đâu?
3. Nếu user Deny và SDK vẫn gửi data, cần quyết định gì trước release?
4. Nếu app xóa local queue khi logout, có đủ đảm bảo vendor xóa server data đã nhận không?
5. Có thể giữ phần analytics bằng module tùy chọn, hoặc cần remove SDK không?
6. Unit fake gate PASS có đủ chứng minh SDK vendor thực không thu thập không?

**Tự đối chiếu:** đây là **privacy/consent failure** có bằng chứng runtime theo fixture; không cần CVE để yêu cầu remediation. Cần ngừng auto-init/collection trái mục đích, verify trên debug/device và xử lý queued events. Nếu SDK không cho disable/clear queue hoặc không chứng minh được compliance, ưu tiên remove/replace hoặc chặn phát hành tính năng đó. Privacy manifest/permission delta review chỉ là một phần, không thay runtime tests.

### 15.6. Nhiệm vụ D — Build plugin và ký phát hành

Nhánh **khác**: `FieldBuildPlugin 1.2.0` được pull từ repository chưa được team phê duyệt, nhưng chỉ chạy ở Gradle build process và không nằm trong APK.

```text
CI flow:
  PR triggers build plugin tasks
  Build job has access to workspace and some environment variables
  Release signing happens in a more privileged job
```

**Yêu cầu học viên:**

1. Có thể bỏ qua `ADV-DEMO-003` vì plugin không nằm trong release runtime không?
2. Plugin có thể gây hậu quả gì nếu CI job có access tokens?
3. Cần kiểm origin/version/hash, build scripts, network egress và logs nào?
4. Làm sao tách PR build job khỏi signing/publish secrets?
5. Nếu nghi plugin từng bị compromise, chỉ nâng version có đủ không?

**Tự đối chiếu:** plugin là **build-time supply-chain risk**, vẫn cần kiểm. Không thể từ một chỉ báo rủi ro chưa xác minh kết luận “plugin đã ăn cắp token”; nếu có incident evidence, xử lý theo incident response: điều tra exposure, revoke/rotate affected credentials, review released artifacts, pin trusted source, rebuild và thông báo theo policy. Quyền CI nên tối thiểu ngay cả khi plugin bình thường.

### 15.7. Nhiệm vụ E — PR update một phiên bản nhưng transitive chưa thay

Giả định một PR nâng `FieldImageKit 2.4.0 → 2.4.1`, nhưng resolved core vẫn `1.7.0`. PR ghi “Security fix complete”.

```text
before: FieldImageKit 2.4.0 -> FieldImageCore 1.7.0
after:  FieldImageKit 2.4.1 -> FieldImageCore 1.7.0
advisory: vulnerable < 1.7.3
```

**Tự đối chiếu:** PR **chưa chứng minh fixed**. Cần version graph và exact release artifact có core fixed, hoặc vendor backport được chứng minh. Đừng tự ép core `1.7.3` nếu chưa kiểm compatibility/ABI; có thể cần nâng parent mới hơn hoặc thay SDK. Nếu iOS XCFramework vẫn thiếu chứng cứ, quyết định release iOS vẫn cần xử lý riêng.

### 15.8. Nhiệm vụ F — Scanner không có mạng

Một CI job không truy cập được advisory database, scanner trả lỗi HTTP 503. Dashboard lại hiển thị “0 findings”.

**Tự đối chiếu:**

```text
Expected:
  scanStatus = UNAVAILABLE
  findings = UNKNOWN / not complete
  release gate = fail or approved incident exception per policy
  owner gets actionable error and retry path

Not acceptable:
  scanStatus = CLEAN
  findings = []
  release auto-merged with no further evidence
```

Lỗi kết nối scanner **không liên quan** tới việc app runtime đang có hay không có CVE. Phải tách **tool availability** khỏi **result content**. Một bản scan cũ có thể là tham chiếu hỗ trợ nhưng không thay xác minh mới nếu release policy yêu cầu current scan.

### 15.9. Nhiệm vụ G — Chuyển tài khoản khi SDK queue còn dữ liệu

Test:

```text
T0 test-A grants analytics and creates synthetic event E-A.
T1 device goes offline, SDK queues E-A.
T2 A logs out, test-B logs in.
T3 network reconnects.

Expected:
  E-A is not relabeled as belonging to B.
  Data processing follows A's consent, retention and logout policy.
  SDK queue cleared/partitioned as specified and tested.
  No account A tokens/PII appear in B analytics payloads.
```

**Tự đối chiếu:** không chỉ reset app UI hay đổi auth header; SDK có persistent queue riêng. Cần kiểm vendor SDK reset APIs/callbacks, owner identity, rút consent/deletion policy, và network requests khi reconnect. Nếu không có khả năng enforce privacy, đó là finding cấp kiến trúc, không giải quyết bằng `if (currentUser != null) track(...)` ở một UI button.

### 15.10. Điền bảng triage cuối cùng

| Nhánh | Loại rủi ro | Evidence phải bổ sung | Quyết định theo fixture |
|---|---|---|---|
| A Android Core 1.7.0 | Known hypothetical affected range | Release graph, decoder path, fixed artifact | UPDATE/REMOVE/MITIGATE |
| B iOS XCFramework | Unknown binary provenance/coverage | Vendor SBOM, hash, slices, privacy | EVIDENCE_GAP, không claim CLEAN |
| C Analytics pre-consent | Privacy behavior | Runtime test, init/capabilities/data flow | BLOCK/RECONFIGURE/REMOVE |
| D Build plugin | Supply-chain/CI permissions | Source, hash, build script, secrets boundary | PIN/REVIEW/ISOLATE |
| E Parent-only update | Remediation incomplete | Resolved graph after update | NOT_FIXED |
| F Scanner HTTP 503 | CI evidence unavailable | Scan status, retry/incident evidence | SCAN_UNAVAILABLE |
| G Queue A→B | Privacy/account isolation | SDK queue/reconnect/owner tests | FIX/REMOVE until safe |

Các nhánh **độc lập**: không cộng “scanner HTTP 503” với “core image bị ảnh hưởng” để suy scanner biết phiên bản; không lấy thiếu chứng cứ iOS làm bằng chứng image decoder đã bị khai thác; không coi analytics privacy violation là đúng cùng cơ chế với memory safety.

### 15.11. Mẫu báo cáo bài thực hành

```text
APP SECURITY DEPENDENCY REVIEW
Case: SEC-__
App / platform: Android / iOS
Release artifact identity: [real build/version/hash]
Source revision: [commit]
Dependency identity: [ecosystem, group, package, version, origin]
Declared version: [...]
Resolved version: [...]
Packaged evidence: [AAR/.so/framework/xcframework or absent]
Transitive path: [...]

Advisory:
  ID and authoritative source: [...]
  affected range / fixed version: [...]
  publication / modification date: [...]
  description and prerequisites: [...]
  scanner status / coverage: SUCCESS / UNAVAILABLE / PARTIAL

Applicability:
  code present?: YES / NO / UNKNOWN
  reachable from untrusted input?: YES / NO / UNKNOWN
  owner/user data categories: [...]
  permissions/entitlements change: [...]
  SDK initialization and network destinations: [...]

Decision:
  AFFECTED / NOT_AFFECTED / UNKNOWN / PRIVACY_FINDING
  UPDATE / REMOVE / MITIGATE / REPLACE / EXCEPTION_WITH_EXPIRY
  risk owner + reviewer: [...]
  due date / review trigger: [...]
  rollback/containment: [...]

Evidence by layer:
  DEP_GRAPH: PASS / FAIL / BLOCKED / N/A
  ARTIFACT: PASS / FAIL / BLOCKED / N/A
  SCA: PASS / FAIL / BLOCKED / N/A
  PRIVACY: PASS / FAIL / BLOCKED / N/A
  DEVICE: PASS / FAIL / BLOCKED / N/A
  CI_GATE: PASS / FAIL / BLOCKED / N/A
  Limitations: [...]
```

Không dùng những giá trị “PASS” mặc định trong template. Nếu thực hành chỉ có một paper exercise và chưa chạy Gradle/SwiftPM/scanner, báo `NOT_RUN/BLOCKED` cho validation runtime/artifact. Một bảng được điền trung thực hữu ích hơn một release approval giả dựa vào tên mã SEC.

## 16. Runbook: xử lý một cảnh báo dependency trong release candidate

### 16.1. Tình huống “scanner báo Critical nhưng không rõ package”

Đi theo các bước thay vì cập nhật ngẫu nhiên:

1. Lấy **advisory ID + ecosystem + package identifier + version** từ finding.
2. Kiểm scanner dùng version database nào, scan status và coverage.
3. Xem **release graph/lockfile** để biết phiên bản đã resolve thật.
4. Xác minh code có trong binary/variant/platform nào.
5. Tìm đường phụ thuộc trực tiếp → bắc cầu, nơi package được kéo vào.
6. Đọc advisory gốc về affected conditions, fix và mitigations.
7. Kiểm code path reachable: ảnh/URL/IPC/file/network/user input.
8. Phân loại urgency, owner và decision theo policy.
9. Nâng/remove/mitigate, test, build release-like, scan lại artifact.
10. Lưu evidence + rollout/exception expiry.

Một CVSS Critical trên package chỉ nằm trong test task có thể không gây runtime exposure, nhưng có thể là **rủi ro CI** nếu test chạy với secrets. Không xóa finding khi chưa phân loại tầng và điều kiện.

### 16.2. Tình huống “Gradle dependencies cho version khác build.gradle”

Nguyên nhân có thể:

- Dependency bắc cầu mang version constraint cao hơn/thấp hơn.
- BOM/platform/constraint/force rule override.
- Flavor/build type khác configuration đang xem.
- Một module dùng dependency local project khác với artifact publish.
- Version catalog chỉ thể hiện requested version.
- Plugin hoặc Gradle build cache lock state khác.

Giải quyết bằng cách **xem đúng resolved configuration của release** và `dependencyInsight` cho package, rồi so artifact/build output. Không sửa version catalog theo phản xạ nếu nguyên nhân là constraint/packaged binary khác.

### 16.3. Tình huống “Android manifest thêm permission sau update”

1. Diff Android Studio Merged Manifest hoặc manifest merger report.
2. Xác định dependency nào đóng góp permission/component.
3. Tìm feature/SDK path sử dụng permission và mục đích hợp lệ.
4. Kiểm user permission flow, denied behavior, OS restrictions.
5. Nếu không cần, xem cách disable module/component hoặc bỏ SDK theo vendor docs; không tự ý xóa permission rồi bỏ test.
6. Kiểm runtime network/location/media access trên test device.
7. So privacy disclosures và security reviewer decision trước release.

**Đừng thêm permission chỉ để sửa lỗi build** nếu tính năng người dùng không yêu cầu. Một permission được khai báo nhưng chưa được grant có security impact khác permission đã granted; nhưng việc khai báo vẫn ảnh hưởng store declaration/review và security surface.

### 16.4. Tình huống “SwiftPM/CocoaPods update không đổi bundled binary”

Cần kiểm:

- Version/revision wrapper package có đúng không?
- Binary target/checksum/URL có thay đổi không?
- XCFramework được link từ nguồn nào (SPM, CocoaPods, manual embed)?
- Có 2 copies của framework hoặc stale derived data/cache không?
- Artifact đang scan là **archive build mới** hay bản build cũ?
- Vendor có đổi version wrapper mà chưa rebuild nested codec không?
- App đang phân phối slice nào trên thiết bị thật?

Không xóa toàn bộ caches rồi tuyên bố fix; cần **evidence exact packaged artifact/hash**. Nếu supply chain không minh bạch, hỏi vendor hoặc thay thư viện.

### 16.5. Tình huống “SCA sạch nhưng app vẫn gửi location”

Scanner chỉ biết **known vulnerabilities**, không kiểm mọi data flow. Đi:

1. Inventory SDK nào có access tới location/identifier/event.
2. Kiểm Android manifest/iOS plist/entitlements/privacy manifest.
3. Kiểm auto-init, deferred queue, remote config, code paths.
4. Tái hiện trên synthetic account, denied consent, fresh install, offline/reconnect.
5. Thu metadata network an toàn; không bắt raw dữ liệu người thật.
6. Disable/remove offending SDK hoặc thay policy có chứng cứ.
7. Review server/vendor data retention/deletion và store disclosure.
8. Mở regression test trong CI/device suite.

“SCA sạch” là **không có known matching findings trong coverage đó**, không phải chứng chỉ privacy compliance.

### 16.6. Tình huống “vendor nói đã backport fix nhưng version không đổi”

Đừng bỏ qua vendor statement, cũng đừng tin tuyệt đối. Yêu cầu:

- Advisory/reference và giải thích backport scope.
- Artifact hash/signature và source commit/binary build mapping.
- Bằng chứng version/platform/architecture nào đã nhận patch.
- Vendor regression/test evidence nếu có và phù hợp.
- Independent static/binary/runtime validation trong phạm vi có thể.
- Document exception to scanner false-positive matching nếu đúng, có expiry/review triggers.

Nếu vendor không thể chứng minh, status **UNKNOWN/NEEDS_EVIDENCE**. Một exception mở vô hạn có thể làm bị bỏ sót advisory mới.

### 16.7. Tình huống “build plugin/SDK bị nghi compromise”

Đây là trường hợp có thể cần quy trình **security incident**, không chỉ dependency update:

1. Xác định nguồn evidence (vendor notice, artifact mismatch, unusual egress, compromised maintainer).
2. Giới hạn/cô lập affected build pipeline trong môi trường được phép.
3. Đối chiếu artifact hashes, source revisions và released builds.
4. Kiểm exposure của signing tokens, CI secrets, repository credentials và access logs.
5. Thực hiện revoke/rotate credentials theo incident plan khi cần.
6. Rebuild từ approved trusted inputs/isolated pipeline.
7. Đánh giá app versions đã ship và communication duties theo tổ chức.
8. Theo dõi và bảo vệ evidence chain, tránh chia sẻ secrets trong ticket.

Không tuyên bố đã bị tấn công chỉ vì có một checksum mismatch; có thể do build cache/config khác. Nhưng nếu xác nhận integrity bị vi phạm, cần escalations phù hợp, không chỉ nhấn “Run CI again” để làm warning biến mất.

### 16.8. Tình huống “SDK có CVE nhưng không có fix”

Phân tách:

| Câu hỏi | Nếu câu trả lời không rõ |
|---|---|
| Có affected binary trên thiết bị? | Review artifact/vendor inventory |
| Input không tin cậy có tới code không? | Threat modeling, safe runtime tests |
| Có thể tắt/gỡ feature/module không? | Test unreachability, not only hidden UI |
| Có alternative hỗ trợ OS cũ không? | PoC migration và regression |
| Có server-side containment không? | Test controls, note residual exposure |
| Có thể chặn rollout/hạn scope không? | Security/release owner decision |
| Ai chịu trách nhiệm và khi nào kiểm lại? | Time-limited exception hoặc block |

Không khuyến khích “chấp nhận tạm vì chưa thấy exploit” khi lỗ hổng có thể ảnh hưởng dữ liệu nhạy cảm và code được gọi thường xuyên. Nếu bằng chứng exposure thiếu, xử lý như unknown chứ không phải zero risk.

### 16.9. Tình huống “scanner CI ngừng chạy do mất mạng”

Một lỗi infrastructure khác một kết quả clean:

```text
SCANNER_STATUS = FAILED_TO_FETCH_ADVISORIES
MATCHED_FINDINGS = UNKNOWN
LAST_SUCCESSFUL_SCAN = timestamp + coverage
RELEASE_GATE = BLOCK or documented policy exception
```

CI report phải hiển thị trạng thái này. Retry scan với backoff và kiểm kết nối được phép; không sửa YAML CI thành `continue-on-error: true` rồi gọi release an toàn. Nếu tổ chức có incident exception cho service outage, record owner, scope và required follow-up.

### 16.10. Tình huống “sau update, login/thumbnail bị lỗi”

Một security fix vẫn phải tương thích:

- Login SDK có đổi callback state, keychain access group, Android intent filter hoặc token storage không?
- Image library có đổi handling EXIF, orientation, content:// URI, memory behavior không?
- SDK binary có yêu cầu iOS/Android min version cao hơn không?
- R8/ProGuard shrinking có loại classes cần reflection không?
- Một SDK bị gỡ có còn initializer/callback/manifest entry tồn tại trong release không?
- Offline jobs đang chờ có còn parse/deserialize SDK-owned state không?
- Vendor network endpoint/certificate trust có đổi ngoài dự kiến không?

Ưu tiên fix/feature containment có chứng cứ. **Không hạ security check (TLS trust, cert pinning, consent)** chỉ để login hoặc thumbnail “chạy lại”.

## 17. Checklist trước khi release và khi cập nhật SDK

### 17.1. Inventory và xuất xứ

- [ ] Có owner, business purpose và ngày review cho mỗi SDK runtime/build.
- [ ] Ghi chính xác package ecosystem, coordinate, resolved version, repository/vendor URL.
- [ ] Direct và transitive dependencies được kiểm trên đúng release variant/platform.
- [ ] Android build plugin và iOS scripts/binary targets không bị bỏ khỏi supply-chain review.
- [ ] Debug/test dependencies được phân biệt và không chui vào release trái policy.
- [ ] Native .so/XCFramework/vendored components có inventory và coverage limitations.
- [ ] Version lock/resolution được kiểm trong CI, không dùng dynamic/range trôi không có kiểm soát.
- [ ] Artifact hashes/signatures/provenance được review theo trust policy.
- [ ] SBOM gắn đúng release artifact/source revision/build tool version và phạm vi coverage.
- [ ] Không có nguồn package/URL bất ngờ hoặc dependency typosquatting chưa được review.

### 17.2. Security triage

- [ ] Mỗi advisory có ID/reference gốc, affected range, fixed version và publish/modified context.
- [ ] Scanner status SUCCESS/UNAVAILABLE/PARTIAL được phân biệt với số findings.
- [ ] Version match dùng exact ecosystem/package identity, không chỉ tên marketing.
- [ ] Có chứng cứ code present/absent, reachability và exploit prerequisites.
- [ ] Không dùng chỉ CVSS/EPSS làm release decision.
- [ ] Package có code vendored hoặc vendor backport được xác minh riêng.
- [ ] Findings privacy/permission được theo dõi dù không có CVE.
- [ ] False positives/not affected/unknown đều có lý do và owner rõ.
- [ ] Unknown reachability không bị tự chuyển thành CLEAN.
- [ ] Exception chỉ đúng package/finding/build/expiry và có review trigger.

### 17.3. Android

- [ ] Resolved graph và `dependencyInsight` đúng flavor/release configuration.
- [ ] Merged Manifest được diff, bao gồm permissions, exported components, providers, receivers, services.
- [ ] SDK auto-init/AndroidX Startup/content providers không vượt consent policy.
- [ ] App target SDK/network security config/TLS behavior không bị nới lỏng vô ý.
- [ ] Native .so slices/ABI thuộc release đúng version/fix.
- [ ] R8/ProGuard/reflection/serialization behavior sau upgrade được test.
- [ ] WorkManager/background SDK jobs không dùng token sai account hoặc thu data ngoài mục đích.
- [ ] Release build không chứa debug interceptors/trust-all/secret logging.
- [ ] Runtime permission denied/one-time/limited flow có graceful fallback.
- [ ] App có thể xử lý dữ liệu offline cũ sau update mà không mất draft.

### 17.4. iOS

- [ ] `Package.resolved`/`Podfile.lock` và archive contents có thể đối chiếu.
- [ ] Binary targets/XCFramework URLs, checksums, slices và embedded frameworks được kiểm.
- [ ] PrivacyInfo.xcprivacy theo yêu cầu hiện hành được review cùng actual runtime behavior.
- [ ] Required-reason APIs/SDK signatures theo chính sách Apple áp dụng được kiểm trước upload.
- [ ] Info.plist usage descriptions, URL schemes, associated domains, background modes được diff.
- [ ] Keychain/app groups/entitlements không bị mở quyền không cần thiết.
- [ ] SDK không dùng ATS exceptions/HTTP plaintext ngoài policy.
- [ ] OAuth callbacks/SSO/refresh/logout không bị regression sau update.
- [ ] iOS device khác simulator có test media, network/privacy và background khi cần.
- [ ] No account A data leaked into B via SDK queue/cache sau logout.

### 17.5. Privacy và SDK behavior

- [ ] Data categories thu thập được kiểm từ docs/manifest **và** runtime tests.
- [ ] Optional SDK không tự init/collect trước khi user có lựa chọn hợp lệ.
- [ ] Denied/withdrawn consent thực sự chặn future events và xử lý queued data đúng policy.
- [ ] Crash SDK redacts tokens, passwords, report text và screenshots/attachments không cần thiết.
- [ ] SDK data retention/vendor deletion obligations được review.
- [ ] Network destinations, redirects và data processors được phê duyệt.
- [ ] Sử dụng test account/synthetic images, không capture dữ liệu người dùng thật.
- [ ] SDK không yêu cầu permissions/capabilities ngoài mục đích tính năng.
- [ ] App vẫn hữu ích nếu optional analytics/tracking không được bật.
- [ ] Privacy disclosures/data safety forms phù hợp hành vi thực tại thời điểm phát hành.

### 17.6. CI, regression, rollout và bằng chứng

- [ ] Security scanner chạy với tool/advisory data phù hợp; unavailable không được coi CLEAN.
- [ ] CI PR jobs không có release signing secrets nếu không cần.
- [ ] Không auto-merge risky major/binary SDK update thiếu reviewer.
- [ ] Có unit/integration/media/auth/offline/permission/device regression đúng risk scope.
- [ ] Đã kiểm exact packaged artifact sau remediation, không chỉ manifest version.
- [ ] Lưu before/after SBOM, merged config, advisory triage và approval.
- [ ] Có rollback/containment/feature disable plan được đánh giá về residual risk.
- [ ] Các test case `SEC-01…SEC-80` ghi PASS/FAIL/BLOCKED/N/A theo tầng, không đánh PASS chưa chạy.
- [ ] Release monitoring có danh sách app versions còn affected và owner nhận advisory.
- [ ] Báo cáo/ticket không chứa token, signing secrets, ảnh thật hoặc raw personal data.

## 18. Khi ứng dụng dùng Flutter, React Native hoặc Kotlin Multiplatform

### 18.1. Shared code không làm mất dependency risk của OS native

Một ứng dụng đa nền tảng có thể dùng package manager của framework **và** dependencies native được plugin kéo xuống:

```text
Flutter / React Native / Kotlin Multiplatform app
   -> shared Dart / JS / Kotlin modules
   -> plugins / bridges / native wrappers
   -> Android Maven/AAR/JAR/.so + Gradle plugins
   -> iOS SwiftPM/CocoaPods/XCFramework + build scripts
   -> platform permissions, privacy manifests, data flows
```

Với Flutter còn có Dart/pub dependencies; React Native có npm/yarn/pnpm JavaScript packages, Metro/babel/build tools và native packages; Kotlin Multiplatform có Gradle/Kotlin dependencies cùng target iOS frameworks. Một scanner chỉ đọc `package-lock.json` hoặc chỉ đọc `pubspec.lock` **không đủ** để chứng minh native binary và platform permissions an toàn.

### 18.2. Ma trận áp dụng nguyên tắc

| Khía cạnh | Android native | iOS native | Đa nền tảng |
|---|---|---|---|
| Dependency graph | Gradle variants, Maven, native .so | SwiftPM, CocoaPods, binary XCFramework | Graph framework **và** hai graphs native |
| Version pin | Catalog/lock/verification | Package.resolved, Podfile.lock | Lockfiles JS/Dart/Kotlin + native |
| Advisory matching | Maven/native/security bulletins | SwiftPM/CocoaPods/binary advisories | Nhiều ecosystems, duplicate IDs cần map đúng |
| Permissions | Merged Manifest, runtime grants | Info.plist, entitlements, privacy manifest | Plugin có thể thay cả hai |
| SDK init | Android provider/App startup | iOS initializer/SDK setup | Native plugin lifecycle dưới wrapper |
| Privacy traffic | OkHttp/SDK/network stack | URLSession/SDK/network stack | JS/Dart requests và native requests |
| Binary provenance | APK/AAB slices | IPA frameworks | Vẫn phải scan packaged artifacts từng OS |
| CI attack surface | Gradle/plugin scripts | CocoaPods/SwiftPM/build scripts | Npm/pub/build tooling và native scripts |

Nếu một plugin đa nền tảng thay đổi phụ thuộc Android và iOS cùng lúc, phải chạy **hai bài review** trên packaged builds. Một PR framework dependency “minor” có thể kéo Android permission hoặc iOS privacy manifest khác. Không kết luận cross-platform giúp security mặc định tốt hơn hoặc xấu hơn; cần đánh giá kiến trúc, vendor, code ownership và khả năng duy trì bản vá.

### 18.3. WebView và JavaScript packages

Một số app native/đa nền tảng nhúng WebView hoặc tải trang từ service. Ngoài package native:

- Frontend JS dependencies có thể có CVE/advisory riêng, không thấy trong Gradle runtime graph.
- WebView có origin/security model, navigation/URL allowlisting và JS bridge permissions.
- Không cho untrusted JS truy cập arbitrary native bridge methods chứa token/file/camera.
- CDN remote scripts có thể thay đổi behavior mà app binary không đổi; cần chính sách integrity/CSP/update.
- iOS/Android WebView OS patch state có thể khác embedded JS bundles.
- WebView analytics/tracking vẫn cần privacy review và user choice theo policy.

Nếu app đã tích hợp SDK camera native qua JS bridge, một finding trong plugin wrapper và một finding trong embedded native codec **là hai tầng khác**. Cần xác định điểm vào dữ liệu, artifact và fix tương ứng, không xử lý hai finding bằng một thay đổi JS version nếu native binary chưa cập nhật.

## 19. Câu hỏi tự kiểm tra

1. Vì sao ứng dụng không có code tự viết gây lỗi vẫn có thể có lỗ hổng từ SDK?
2. Thế nào là phụ thuộc trực tiếp và phụ thuộc bắc cầu trong ví dụ `FieldImageKit → FieldImageCore`?
3. Version khai báo trong Gradle/version catalog có chắc là version được đóng gói không?
4. Một build-time Gradle plugin có thể ảnh hưởng security ngay cả khi không nằm trong APK như thế nào?
5. Vì sao test/debug-only dependency cũng cần review trong CI?
6. SBOM giúp trả lời câu hỏi gì và **không thể** tự chứng minh điều gì?
7. Vì sao cần exact package ecosystem/coordinate thay vì chỉ tên marketing?
8. Một artifact checksum khớp có chứng minh package không có mã độc hoặc lỗ hổng không?
9. Khi binary XCFramework chỉ chứa mã precompiled, cần bằng chứng nào để xác minh provenance?
10. CVE, CWE, CVSS, EPSS và advisory khác nhau ở những vai trò nào?
11. Tại sao scanner báo “0 findings” khi database không tải được là sai?
12. Vì sao CVSS cao chưa đủ kết luận app đang khai thác được?
13. “Code present” và “code reachable from untrusted input” khác nhau thế nào?
14. Một CVE trong server-only module có nhất thiết ảnh hưởng runtime app Android không?
15. Với `ADV-DEMO-001` giả định và core 1.7.0, cần kiểm affected range và fix nào?
16. Nâng FieldImageKit 2.4.1 nhưng transitive Core vẫn 1.7.0 có đủ đóng finding không?
17. Vì sao không nên ép version bắc cầu lên 1.7.3 trước khi kiểm API/ABI compatibility?
18. Một lỗ hổng trong .so vendored có được sửa chỉ bằng đổi Maven dependency khác không?
19. Vì sao build release graph và build artifact phải được kiểm riêng?
20. Gradle dependency locking và verification metadata bảo vệ các khía cạnh khác nhau thế nào?
21. Android Merged Manifest có thể tiết lộ rủi ro gì sau khi thêm một AAR?
22. SDK Android có thể tự khởi tạo trước màn consent qua cơ chế nào?
23. `Package.resolved` và `Podfile.lock` có vai trò gì trong iOS dependency review?
24. Vì sao một SwiftPM binaryTarget checksum không thay được review vendor identity?
25. Apple privacy manifest được kiểm thế nào, và tại sao không thể chỉ tin khai báo static?
26. Info.plist, entitlements, usage descriptions khác actual OS authorization/data flow như thế nào?
27. SDK Analytics không có CVE nhưng gửi location trước consent có cần mở security/privacy finding không?
28. Vì sao một unit fake analytics gate PASS không chứng minh SDK vendor thật không upload?
29. Khi người dùng A logout, queued SDK events có thể gây lộ dữ liệu sang B như thế nào?
30. Crash SDK có thể vô tình ghi token/PII từ những nguồn nào?
31. Một release exception tốt cần scope, owner, deadline và review trigger ra sao?
32. Nếu vendor chưa có fix cho iOS binary nhưng Android đã cập nhật, release decision phải tách thế nào?
33. Vì sao downgrade SDK sau regression có thể quay lại trạng thái dễ bị ảnh hưởng?
34. CI của PR từ fork cần hạn chế loại secrets nào và vì sao?
35. Một dependency update bot có nên auto-merge major auth SDK upgrade chỉ vì scanner green không?
36. Khi nghi build plugin compromise, vì sao chỉ bump version là chưa đủ?
37. Một scan sạch có thể bỏ sót privacy/risk trong SDK binary vì những lý do nào?
38. Nếu app có Flutter/React Native, phải kiểm các dependency graphs native nào ngoài Dart/JS?
39. Khi test case `SEC-59` chưa có iOS archive để xem privacy manifest, có được đánh PASS không?
40. Một decision record cần những bằng chứng nào để sau sáu tháng có thể biết phiên bản app nào đã vá chính xác một finding?

## 20. Tóm tắt và quy trình có thể áp dụng ngay

Để đánh giá SDK/phụ thuộc của một ứng dụng di động, thực hiện chu trình:

```text
DEFINE PURPOSE AND DATA FLOW
   ↓
INVENTORY DIRECT / TRANSITIVE / BUILD / BINARY COMPONENTS
   ↓
RESOLVE EXACT AND PACKAGED VERSIONS BY PLATFORM
   ↓
VERIFY ORIGIN, HASH, SIGNATURE AND VENDOR SUPPORT
   ↓
GENERATE SBOM / RUN ADVISORY SCAN WITH COVERAGE STATUS
   ↓
TRIAGE APPLICABILITY, REACHABILITY AND PRIVACY BEHAVIOR
   ↓
UPDATE / REMOVE / MITIGATE / DOCUMENT EXPIRING EXCEPTION
   ↓
REGRESSION TEST ON ANDROID/iOS AND VERIFY FINAL ARTIFACTS
   ↓
RELEASE WITH EVIDENCE, MONITOR NEW ADVISORIES
```

Với **Android**, tập trung vào release Gradle dependency graph, transitive resolution, checksum/provenance, Merged Manifest, native .so và runtime privacy. Với **iOS**, đối chiếu SwiftPM/`Package.resolved`, CocoaPods/`Podfile.lock`, XCFramework signing/integrity, privacy manifests, Info.plist/capabilities và SDK behavior trên thiết bị. Với **đa nền tảng**, kiểm cả Dart/JS/Kotlin shared packages lẫn Gradle/SwiftPM/CocoaPods/native outputs.

Trong fixture của bài, `ADV-DEMO-001` không phải CVE có thật: nếu resolved core 1.7.0 thuộc affected range giả trước 1.7.3, Android cần triage và bản vá đúng artifact; nếu iOS binary thiếu mapping thì kết quả là **thiếu bằng chứng**, không phải chắc chắn an toàn hay chắc chắn bị khai thác. SDK analytics gửi location trước consent là vấn đề riêng tư dù scanner không tìm CVE. Build plugin thiếu nguồn gốc là một rủi ro CI khác, cần least privilege và provenance review. Không cộng các nhánh độc lập để kết luận sai.

**Kết luận:** bảo mật phụ thuộc không phải việc “nâng hết package lên mới nhất”, cũng không chỉ là chạy một công cụ quét. Nó là **quản lý vòng đời của mã bên ngoài**: biết mình đang phân phối gì, ai cung cấp, dữ liệu/permissions nào được sử dụng, lỗ hổng nào thực sự áp dụng, cập nhật có an toàn không và làm sao phát hiện vấn đề mới sau phát hành. Một ứng dụng đáng tin phải có **bằng chứng về thành phần, quyền riêng tư, tính toàn vẹn, bản vá và kiểm thử hồi quy**, đồng thời không đánh dấu thành công khi chưa kiểm đúng Android/iOS release artifacts và hành vi thực tế.












