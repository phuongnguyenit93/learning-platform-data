# Thiết lập build và phát hành thư viện chia sẻ

Một module Kotlin Multiplatform (KMP) có thể chứa logic dùng chung cho Android và iOS, nhưng để ứng dụng tiêu thụ được, đội phải đóng gói và phát hành đúng artifact cho từng hệ sinh thái. Android thường nhận thư viện qua Maven repository dưới dạng metadata cùng Android AAR và các variant phù hợp; iOS nhận framework binary hoặc source integration, thường đóng gói các slice thiết bị/máy mô phỏng trong một **XCFramework**. Hai phía cần API ổn định, dependency rõ ràng, build tái lập được và quy trình phát hành có thể xác minh.

Bài **“Thiết lập build và phát hành thư viện chia sẻ”** thuộc chương **Chia sẻ mã và tích hợp**, module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Bài này tập trung vào **đóng gói một thư viện chia sẻ để đội Android và iOS có thể tích hợp, nâng cấp, kiểm thử và phát hành an toàn**.

Ví dụ xuyên suốt là thư viện giả định **FieldCore**: chứa domain models, validation, trạng thái đồng bộ, retry policy và một số repository contracts. Android tiêu thụ artifact qua Maven; iOS tích hợp XCFramework qua Swift Package Manager (SPM) hoặc CocoaPods. Mã package, phiên bản, lệnh và CI trong bài là **mẫu học tập**; cần điều chỉnh theo phiên bản Kotlin Gradle Plugin, Android Gradle Plugin, Xcode và repository thực tế.

**Nguyên tắc:** một lần build thành công chưa đủ để phát hành thư viện. Phải chứng minh artifact đúng target, consumer tích hợp được, API/ABI tương thích, dependencies được phân phối, build có provenance và release có thể rollback hoặc ngừng nâng cấp an toàn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt source module, Gradle project, Maven publication, Android AAR, Kotlin/Native framework và XCFramework.
2. Thiết kế cấu trúc KMP module với **commonMain**, **androidMain**, **iosMain** và test source sets.
3. Xác định public API, internal implementation và platform-specific boundary.
4. Phân biệt **api** và **implementation** trong dependency exposure.
5. Cấu hình Android target và tạo AAR phù hợp release variant.
6. Hiểu iOS device/simulator slices và đóng gói XCFramework.
7. Chọn static hay dynamic framework theo consumer/runtime constraints.
8. Cấu hình framework base name, linker options, exported dependencies và Objective-C/Swift API surface.
9. Tích hợp thư viện vào Android consumer qua Maven Local và remote Maven repository.
10. Phân biệt root KMP publication với target-specific publications và Gradle Module Metadata.
11. Tích hợp XCFramework vào iOS consumer qua SPM, CocoaPods hoặc Xcode.
12. Tạo Swift package binary target với URL và checksum.
13. Quản lý versioning, API compatibility, ABI compatibility và deprecation.
14. Kiểm thử consumer compatibility trên Android/iOS thật.
15. Thiết kế CI matrix, clean builds, artifact retention và release promotion.
16. Bảo vệ credentials, ký publication và tạo checksum/SBOM.
17. Xử lý transitive dependencies, native frameworks, resources và linker settings.
18. Tổ chức release candidate, immutable artifact, changelog và rollback.
19. Phát hiện các lỗi phổ biến trong KMP publication và iOS binary distribution.
20. Xây dựng 60 ca kiểm thử và ba bài tập phát hành thư viện độc lập.
21. Viết release checklist và artifact manifest có thể audit.
22. Phân biệt việc publish artifact thành công với việc ứng dụng đã tích hợp và phát hành.

## 2. Vòng đời của thư viện chia sẻ

### 2.1. Từ source tới consumer

Một thư viện chia sẻ có chuỗi công việc:

~~~mermaid
flowchart TD
    SRC["KMP source sets"] --> API["Public API and dependency boundary"]
    API --> TEST["Common/platform tests"]
    TEST --> BUILD["Build per target"]
    BUILD --> AND["Android AAR + metadata"]
    BUILD --> IOS["iOS framework slices"]
    IOS --> XCF["XCFramework"]
    AND --> PUB["Publish immutable version"]
    XCF --> PUB
    PUB --> CONS["Android Maven / iOS SPM or CocoaPods"]
    CONS --> VERIFY["Consumer compile + integration tests"]
    VERIFY --> REL["Release notes, signatures, checksums, provenance"]
~~~

Mỗi bước có đầu ra riêng. Compile metadata pass không chứng minh AAR đã publish; XCFramework build pass không chứng minh Swift consumer import được; upload thành công không chứng minh dependency metadata đầy đủ.

### 2.2. Source module và published library khác nhau

- **Source module:** cấu trúc project mà contributor chỉnh sửa.
- **Gradle component/publication:** mô tả variant, artifact và dependencies cho Gradle/Maven.
- **AAR:** Android library archive, có thể chứa bytecode, resources, manifest và native libraries.
- **Kotlin/Native framework:** binary framework cho một target Apple cụ thể.
- **XCFramework:** bundle chứa các framework/library slices cho nhiều Apple platforms/architectures.
- **Swift package:** package manifest và target definitions để Xcode/SwiftPM tiêu thụ binary hoặc source.
- **Maven coordinate:** groupId:artifactId:version, định danh publication trong repository.

Không đổi tên file AAR hoặc framework rồi cho rằng đã tạo đúng publication. Variant metadata và dependency graph cũng là một phần của contract.

### 2.3. Artifact không đồng nghĩa application release

Phát hành thư viện FieldCore version 1.2.0 chỉ phát hành dependency. App Android/iOS vẫn phải:
- Chọn version;
- Resolve dependencies;
- Build/sign binary riêng;
- Chạy tests;
- Phát hành qua store hoặc enterprise distribution;
- Quản lý rollout và compatibility với backend.

Không gắn nhãn “app released” khi chỉ upload thư viện.

### 2.4. Một release cần ba hợp đồng

1. **API contract:** consumer gọi được những symbol nào, semantics và error behavior ra sao.
2. **Binary/build contract:** target, architectures, linkage, minimum OS, compiler/runtime và dependencies.
3. **Distribution contract:** coordinates/URL, version immutability, checksums/signatures, repository access và release notes.

Một hợp đồng hỏng có thể làm cả release không dùng được.

## 3. Thiết kế cấu trúc KMP library

### 3.1. Source sets theo trách nhiệm

Một cấu trúc điển hình:

~~~text
field-core/
  build.gradle.kts
  src/
    commonMain/kotlin/
      model/
      validation/
      sync/
      repository/
    commonTest/kotlin/
      validation/
      sync/
    androidMain/kotlin/
      storage/
      platform/
    androidUnitTest/kotlin/
    iosMain/kotlin/
      storage/
      platform/
    iosTest/kotlin/
  README.md
  CHANGELOG.md
~~~

**commonMain** chứa code chỉ dùng API portable; **androidMain** và **iosMain** chứa adapter cần platform APIs. Cấu trúc thực tế có thể thêm **nativeMain**, **appleMain**, **jvmMain**, **iosSimulatorArm64Main** hoặc source set hierarchy tùy targets. Không tạo source set chỉ vì có thể; tạo khi có code/test/dependency cần ranh giới đó.

### 3.2. Đặt business logic trong common code

Ví dụ:

~~~kotlin
data class WorkOrder(
    val id: String,
    val title: String,
    val status: WorkOrderStatus
)

enum class WorkOrderStatus {
    DRAFT,
    PENDING_SYNC,
    SYNCED
}

class WorkOrderValidator {
    fun validateTitle(value: String): ValidationResult =
        if (value.isBlank()) {
            ValidationResult.Invalid("title_required")
        } else {
            ValidationResult.Valid
        }
}

sealed interface ValidationResult {
    data object Valid : ValidationResult
    data class Invalid(val code: String) : ValidationResult
}
~~~

Đây là API minh họa. Production API cần xác định localization ownership, error code stability, serialization, nullability và whether models should be immutable. Tránh trả native exception hoặc Android/iOS classes qua commonMain.

### 3.3. Interface cho platform capability

~~~kotlin
interface SecureTokenStore {
    suspend fun read(): String?
    suspend fun write(value: String)
    suspend fun clear()
}

interface BackgroundSyncScheduler {
    fun enqueueUniqueSync(accountScope: String)
}
~~~

Android và iOS có thể implement qua platform-specific source sets hoặc inject từ native composition root. Shared module nên sở hữu contract/policy; platform adapter sở hữu Keystore/Keychain, WorkManager/BGTaskScheduler và lifecycle.

### 3.4. expect/actual dùng có chủ đích

~~~kotlin
// commonMain
expect fun currentPlatformLabel(): String

// androidMain
actual fun currentPlatformLabel(): String = "Android"

// iosMain
actual fun currentPlatformLabel(): String = "iOS"
~~~

expect/actual hữu ích khi cần platform implementation được ghép tại compile time. Không dùng nó cho mọi dependency nếu constructor injection/interface đơn giản hơn và testable hơn. Public API không nên expose implementation detail chỉ để tránh viết adapter.

### 3.5. Public API nhỏ và có chủ đích

Expose các entry points consumer thực sự cần:
- Facade/use cases;
- Stable data types;
- Typed errors/results;
- Configuration objects;
- Version/capability information nếu cần;
- Lifecycle hooks được mô tả rõ.

Giữ database driver, HTTP engine, internal serialization models và platform handles ở implementation layer trừ khi consumer có lý do thực tế để sử dụng. API nhỏ làm giảm compatibility burden.

### 3.6. api và implementation

Trong Gradle dependency declarations:
- **api(...)**: dependency type có thể xuất hiện trong public API hoặc cần consumer nhìn thấy trên compile classpath theo contract.
- **implementation(...)**: dependency nội bộ, không nên trở thành compile-time dependency trực tiếp của consumer.

Không chọn api chỉ để sửa lỗi compile của consumer. Nếu public method trả về type của dependency, hãy quyết định rõ type đó có phải một phần public API không; nếu không, wrap bằng type của thư viện.

### 3.7. Tránh leak implementation types

Nếu FieldCore public function trả HttpClient, RoomDatabase, NSURLSession hoặc Context, consumer bị coupling với implementation. Hãy trả domain result/contract và cung cấp extension points có versioning. Platform-specific entry points có thể tồn tại nhưng phải được đặt ở target-specific API.

## 4. Chọn targets và supported matrix

### 4.1. Chỉ declare targets có người sở hữu

Ví dụ FieldCore hỗ trợ:
- Android library target;
- iOS device iosArm64;
- iOS simulator Apple Silicon iosSimulatorArm64;
- iOS simulator Intel iosX64 nếu tổ chức còn cần;
- Các Apple targets khác chỉ khi có consumer và test owner.

Không thêm watchOS/macOS/tvOS vì “KMP hỗ trợ” nếu không có nhu cầu, dependency support và release tests.

### 4.2. Minimum OS và SDK versions

Ghi:
- Android minSdk/compile SDK/target SDK policy;
- iOS deployment target;
- Kotlin compiler/Kotlin Gradle Plugin;
- Android Gradle Plugin/Gradle wrapper;
- Xcode version;
- Swift language/toolchain compatibility;
- Native dependencies and their minimum versions.

Minimum deployment target là một phần binary compatibility contract. Nâng nó có thể loại bỏ consumer devices; giảm nó không tự bảo đảm mọi dependency hỗ trợ.

### 4.3. Target matrix phải gắn với tests

| Target | Build host | Artifact | Consumer verification |
|---|---|---|---|
| Android | Linux/macOS CI | AAR + metadata | Android Gradle app |
| iOS device arm64 | macOS/Xcode | framework slice | iPhone device/simulator as appropriate |
| iOS simulator arm64 | macOS/Xcode | simulator slice | Apple Silicon simulator |
| iOS simulator x64 | macOS/Xcode | optional simulator slice | Intel simulator if supported |
| Common metadata | Supported Gradle host | KMP metadata | Gradle variant resolution |

Kotlin/Native có thể compile một số target từ host khác nhau, nhưng Apple framework build/linking, Xcode integration và device/simulator validation cần macOS/Xcode. Không suy từ khả năng cross-compile một task rằng full iOS release pipeline chạy trên mọi OS.

### 4.4. Tránh target declared = target supported

Một target chỉ được coi là supported khi:
- Build được bằng toolchain đã pin;
- Dependencies có variant tương thích;
- Public API compile được;
- Unit/contract tests chạy;
- Consumer sample resolve/import/link được;
- Release artifact được lưu và kiểm checksum;
- Có owner xử lý regressions.

Không silently remove target variant.
+
## 5. Signing, checksums, SBOM và artifact provenance

### 5.1. Integrity khác authenticity

- **Checksum:** phát hiện bytes khác với giá trị đã công bố.
- **Digital signature:** xác minh artifact/metadata được ký bởi key identity đã tin cậy.
- **Provenance:** mô tả source, builder, workflow và materials tạo ra artifact.
- **SBOM:** liệt kê components/dependencies trong release.

Một checksum tải từ cùng một endpoint bị xâm nhập không tự chứng minh publisher identity. Kết hợp authenticated repository, signature verification và trusted release metadata theo threat model.

### 5.2. Ký Maven publications

Gradle Signing Plugin hỗ trợ OpenPGP signatures cho publications. Cấu hình key từ CI secret store, ký publications và metadata theo repository policy. Không commit private key hoặc passphrase; không in secret vào build logs.

Ví dụ cấu hình khái niệm:

~~~kotlin
plugins {
    signing
}

signing {
    sign(publishing.publications)
}
~~~

Cú pháp và signatory setup phụ thuộc Gradle/plugin version. Một số repository yêu cầu PGP signatures, key publication/verification và staging metadata; làm theo yêu cầu repository thực tế. Local Maven publishing không chứng minh remote signatures đã được upload đúng.

### 5.3. Ký XCFramework

Apple hỗ trợ ký XCFramework bundle bằng code-signing identity để consumer xác minh nguồn gốc/tính toàn vẹn theo cơ chế code signing. Nếu phát hành framework binary, quyết định:
- Có ký XCFramework trước khi đóng gói không;
- Certificate identity nào được tin cậy;
- Cách consumer verify;
- Dynamic framework signing/embedding trong app;
- Certificate rotation/revocation policy.

Lệnh minh họa khi signing policy yêu cầu:

~~~bash
codesign --timestamp -s "<signing-identity>" FieldCore.xcframework
~~~

Không nhầm code signature của framework với checksum SHA-256 của ZIP Swift package. Chúng bảo vệ/kiểm tra các lớp khác nhau.

### 5.4. Checksum manifest

Mỗi release tạo manifest, ví dụ:

~~~text
artifact                         sha256
field-core-1.2.0.aar              <sha256>
field-core-1.2.0.pom              <sha256>
FieldCore-1.2.0.xcframework.zip   <sha256>
FieldCore-1.2.0.dsym.zip          <sha256>
sbom.cdx.json                     <sha256>
release-provenance.json           <sha256>
~~~

Tính hash sau khi artifact cuối cùng được tạo và trước khi upload. Consumer hoặc release verifier tính lại trên bytes tải xuống. Không cập nhật artifact sau khi manifest đã chốt.

### 5.5. SBOM

SBOM (Software Bill of Materials) liệt kê direct/transitive components, versions, licenses và identifiers. Chọn format như SPDX hoặc CycloneDX theo policy. SBOM phải phản ánh dependencies thật của Android và iOS artifact; không chỉ liệt kê common source dependencies mà bỏ CocoaPods/native binaries.

### 5.6. Provenance attestation

Ghi source repository/commit, protected tag, workflow identity, runner image, toolchain versions, dependency lock state, artifact digests và approval. Nếu có attestation/signing system, lưu reference trong release manifest. Không tự tuyên bố “SLSA compliant” nếu chưa đáp ứng đúng requirements của level đó.

### 5.7. Secrets và signing key lifecycle

- Least privilege và scoped tokens;
- Protected environments/approvals;
- Short-lived credentials khi có thể;
- Rotate/revoke keys theo policy;
- Audit access/use;
- Separate test and production signing identities;
- Không để fork PR truy cập secrets;
- Có incident plan nếu signing key bị compromise.

## 6. Immutable releases và repository governance

### 6.1. Version không được ghi đè

Khi đã phát hành version 1.2.0, mọi file dưới coordinates/version đó phải bất biến. Nếu phát hiện lỗi, phát hành 1.2.1 hoặc 2.0.1 theo compatibility policy. Không replace AAR/XCFramework bytes tại URL cũ vì consumer cache có thể giữ binary cũ trong khi checksum/metadata thay đổi.

### 6.2. Repository channels

Tách:
- **Snapshots/dev:** artifacts không ổn định, chỉ dùng test;
- **Staging/RC:** candidate trước khi release;
- **Releases:** immutable versions đã được approve;
- **Deprecated/archive:** versions còn cần cho consumer hiện tại nhưng không khuyến nghị dùng mới.

Không cho production app resolve snapshot hoặc dynamic latest version.

### 6.3. Repository retention và access

Định nghĩa:
- Retention của release và symbols;
- Access control theo team/project;
- Audit log;
- Backup/restore;
- Availability/SLA;
- Cache/proxy behavior;
- Download authorization cho proprietary packages;
- Policy với version bị yanked/deprecated.

Không xóa artifact đang được app version được hỗ trợ sử dụng nếu chưa có migration plan.

### 6.4. Release notes

Release notes cần:
- Version/date;
- Summary;
- Added/fixed/changed/deprecated/removed;
- API/ABI changes;
- Kotlin/Gradle/AGP/Xcode/Swift support;
- Android/iOS minimum versions;
- New native dependencies;
- Known issues;
- Migration steps;
- Artifact coordinates/URL/checksum;
- SBOM/signature/provenance references.

“Bug fixes” không đủ cho một library release mà nhiều app team phải upgrade.

### 6.5. Release manifest mẫu

~~~yaml
library: FieldCore
version: 1.2.0
source:
  commit: "COMMIT_SHA"
  tag: "fieldcore-1.2.0"
build:
  ciRun: "RUN_ID"
  kotlin: "PINNED_VERSION"
  gradle: "PINNED_VERSION"
  agp: "PINNED_VERSION"
  xcode: "PINNED_VERSION"
targets:
  android:
    artifact: "com.example.field:field-core:1.2.0"
    variant: "release"
  ios:
    artifact: "FieldCore-1.2.0.xcframework.zip"
    slices:
      - "ios-arm64"
      - "ios-arm64-simulator"
integrity:
  sha256: "MANIFEST_REFERENCE"
  signature: "SIGNATURE_REFERENCE"
  sbom: "SBOM_REFERENCE"
validation:
  androidConsumer: "PASS"
  swiftConsumer: "PASS"
  commonTests: "PASS"
  platformTests: "PASS"
approval:
  owner: "RELEASE_APPROVER"
  status: "APPROVED"
~~~

Template cần được điền từ CI output. Không điền PASS/APPROVED trước khi evidence và approval tồn tại.

## 7. Release lifecycle: từ candidate tới consumer adoption

### 7.1. Quy trình phát hành

1. Merge code sau PR checks.
2. Tạo version/tag theo release policy.
3. Build release AAR và mọi KMP publications.
4. Build iOS framework slices và XCFramework.
5. Kiểm API dump/compatibility.
6. Build Android sample consumer và Swift sample consumer từ clean environment.
7. Run unit/integration/device tests.
8. Generate symbols, checksums, signatures, SBOM và provenance.
9. Publish candidate vào staging.
10. Download artifacts từ staging và chạy smoke tests.
11. Approver xác nhận gates/release notes.
12. Promote đúng artifact bytes sang release repository.
13. Verify consumer resolution qua network/repository thực.
14. Announce version/migration notes cho app teams.
15. Theo dõi adoption/issues và deprecation windows.

### 7.2. Candidate không phải release

RC version có thể bị thay thế trước khi publish chính thức. Đặt rõ version suffix/repository channel và ngăn app production resolve RC. Khi promote, tránh rebuild cùng source bằng environment khác; promote chính artifact đã test.

### 7.3. Consumer adoption

Android app:
- Update dependency coordinate/version;
- Resolve from release repository;
- Build debug/release/minified;
- Run unit/integration tests;
- Verify native runtime dependencies.

iOS app:
- Update SPM version/tag or Pod version;
- Resolve XCFramework URL/checksum;
- Build simulator/device/archive;
- Verify embed/sign and resources;
- Run Swift integration tests.

Library team cần theo dõi consumer adoption, nhưng không tự cập nhật mọi app binary nếu không có release ownership.

### 7.4. Rollback và forward fix

Vì artifact version immutable, rollback thường là pin app về version library trước hoặc phát hành patch version mới. Quy trình:
- Stop new consumer upgrades;
- Mark version deprecated/yanked theo repository policy nếu an toàn;
- Cung cấp version known-good;
- Nêu data/API compatibility impact;
- Phát hành patch;
- Giữ old artifacts để build old app versions.

Không xóa artifact đang được app đã phát hành cần resolve lại trong clean build.

### 7.5. Binary compatibility với backend/data

Một library mới có thể thay serialization, database schema hoặc sync behavior. Kiểm:
- Old app + new backend;
- New app + old backend;
- Old local DB + new library;
- Downgrade app/library;
- Pending outbox across upgrade;
- Account switch and encrypted storage.

Library release không độc lập với backend contract và local data migration.

### 7.6. Deprecation và support policy

Ghi version cuối cùng còn hỗ trợ Kotlin/AGP/Xcode/iOS/Android target. Thông báo end-of-support, migration path và deadline theo policy. Giữ critical security fixes trong support window. Không silently bỏ iOS simulator slice hoặc Android variant.

## 8. Consumer integration: kiểm tra từ góc nhìn ứng dụng thật

### 8.1. Android sample consumer

Sample app cần:
- Resolve artifact từ Maven repository;
- Dùng đúng release variant;
- Compile Kotlin API;
- Run common/domain use case;
- Kiểm Android-specific adapters;
- Run minified release;
- Verify manifest/resources/native libs;
- Run device test.

### 8.2. Swift sample consumer

Sample app cần:
- Resolve SPM binary target hoặc Pod;
- Import framework module;
- Gọi public API;
- Kiểm nullability/errors/suspend bridging;
- Load resources;
- Build simulator/device;
- Archive/export;
- Verify dynamic embedding/signing nếu áp dụng;
- Run device test.

### 8.3. Consumer compatibility matrix

| Consumer | Library | Toolchain | Kết quả cần |
|---|---|---|---|
| Android app current | New patch | Current pinned AGP/KGP | Compile/run |
| Android app oldest supported | New minor | Minimum supported toolchain | Compatibility |
| iOS Swift app current | New XCFramework | Supported Xcode | Import/link/run |
| iOS app oldest supported | New framework | Minimum supported Xcode/iOS | Deployment target |
| Existing app binary | New backend | Supported API contract | Runtime behavior |
| New app binary | Old local DB | Migration fixture | Data integrity |

Không nhất thiết test mọi tổ hợp nếu ma trận lớn; chọn boundary/oldest/newest combinations có rationale.

### 8.4. Consumer-driven contract tests

Định nghĩa behavior tests cho:
- Serialization/deserialization;
- Validation/error codes;
- Sync idempotency;
- Retry/backoff;
- Local persistence interfaces;
- Cancellation/lifecycle;
- Date/time/locale;
- Nullability and Swift API.

Nếu app consumers có expectations khác nhau, contract tests giúp phát hiện breaking changes trước release.

### 8.5. App integration ownership

Library team sở hữu artifact/API/release; app team sở hữu adoption, app-specific permissions, UI, signing và store release. Lỗi có thể nằm ở boundary: ghi rõ owner và evidence trước khi chuyển incident. Không coi việc library publish thành công là consumer đã tích hợp.


## 9. Android artifact: tạo và phát hành AAR

### 9.1. AAR chứa gì?

Android Archive (AAR) là gói library cho Android. Tùy build, AAR có thể chứa:
- Android manifest;
- Compiled classes/bytecode;
- Resources/assets;
- Consumer ProGuard/R8 rules;
- Native libraries theo ABI;
- Metadata và các file hỗ trợ build.

AAR không phải một JAR đổi đuôi. Android Gradle Plugin tạo artifact cùng metadata/variant phù hợp. Nếu consumer cần resources, manifest entries hoặc native libraries, hãy kiểm package thực tế và cách AGP merge chúng.

### 9.2. Cấu hình Android library target

Với KMP library mới, ưu tiên plugin chính thức **com.android.kotlin.multiplatform.library**. Tài liệu Android/Kotlin hiện yêu cầu tối thiểu AGP 8.10.0 và KGP 2.0.0; kiểm lại version matrix trước khi áp dụng. Block cấu hình target là **androidLibrary { }** trên AGP 8.10/8.11 và **android { }** từ AGP 8.12 trở lên; ví dụ dưới dùng AGP 8.12+. Plugin có single-variant model, không hỗ trợ product flavors/build types như plugin Android library truyền thống.

Ví dụ minh họa theo Android-KMP plugin:

~~~kotlin
plugins {
    kotlin("multiplatform")
    id("com.android.kotlin.multiplatform.library")
    id("maven-publish")
}

group = "com.example.field"
version = "1.2.0"

kotlin {
    android {
        namespace = "com.example.fieldcore"
        compileSdk = 36
        minSdk = 24

        compilerOptions {
            jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_11)
        }
    }

    iosArm64()
    iosSimulatorArm64()
}
~~~

Ví dụ lược bỏ test options nếu project không cần chúng; plugin Android-KMP không tạo host/device test source sets mặc định. Android resources và Java source compilation cũng cần opt-in khi dùng. Nếu project hiện hữu vẫn dùng **com.android.library** + **androidTarget**, đó là legacy integration; kiểm hướng dẫn migration và compatibility với AGP hiện hành. Không áp dụng hai Android plugin cho cùng target.

### 9.3. Chỉ publish variant consumer cần

Với Android-KMP plugin, target dùng single variant; không có build types/product flavors để chọn. Nếu cần variant matrix đặc thù, dùng một Android library module độc lập với plugin phù hợp và consume như dependency trong androidMain. Với legacy KMP integration, chỉ publish variant release mà consumer cần và kiểm mapping/build type. Trong cả hai mô hình, kiểm AAR, consumer rules, resources và dependency metadata.

### 9.4. Android consumer rules

Nếu R8/ProGuard có thể loại bỏ code được gọi qua reflection/serialization/JNI, phát hành consumer rules cần thiết cùng AAR. Rules phải tối thiểu và có test release/minified app. Không dùng keep-all package rộng chỉ để tránh crash mà không phân tích root cause.

### 9.5. Native dependencies trong AAR

Nếu library phụ thuộc C/C++/JNI hoặc SDK native, kiểm:
- ABI filters và architectures;
- Packaging/excludes;
- Duplicate native libraries;
- 16 KB page-size compatibility khi yêu cầu Android toolchain/device matrix;
- Native symbol retention/debugging;
- License/provenance của binary dependency.

Một AAR compile được nhưng thiếu .so cho ABI consumer sẽ fail khi package/install/runtime.

### 9.6. Kiểm AAR trước publish

Kiểm:
- File tồn tại và không rỗng;
- Manifest/namespace/minSdk đúng;
- Classes/resources cần thiết có mặt;
- Consumer rules đúng;
- Native libs có đúng ABI;
- Dependencies được mô tả ở POM/Gradle metadata;
- Release build sample app resolve, compile, shrink và run.

## 10. iOS artifact: framework và XCFramework

### 10.1. Một framework slice gắn với target cụ thể

Kotlin/Native framework build cho một Apple target cụ thể. Device arm64 và simulator arm64 là những target khác nhau dù cùng instruction set; không ghép chúng thành một fat binary tùy tiện. XCFramework giữ các variants riêng để Xcode chọn đúng slice.

### 10.2. Tạo XCFramework bằng Kotlin Gradle Plugin

Ví dụ cấu hình minh họa:

~~~kotlin
import org.jetbrains.kotlin.gradle.plugin.mpp.apple.XCFramework

kotlin {
    val xcframework = XCFramework()

    listOf(
        iosArm64(),
        iosSimulatorArm64()
    ).forEach { target ->
        target.binaries.framework {
            baseName = "FieldCore"
            isStatic = true
            xcframework.add(this)
        }
    }
}
~~~

Thêm iosX64() nếu còn hỗ trợ Intel simulator và dependencies/toolchain cho phép. Chỉ thêm target có consumer thực. Kotlin Gradle Plugin đăng ký task assembleXCFramework và các task theo build type/baseName như assembleFieldCoreReleaseXCFramework; tên thực tế phụ thuộc framework configuration. API/DSL có thể thay theo KGP version; xác nhận với documentation/plugin được pin trước khi đưa vào production build.

### 10.3. XCFramework cần đúng slices

Với iOS distribution tối thiểu thường cần:
- iOS device arm64;
- iOS simulator arm64;
- iOS simulator x86_64 nếu support Intel simulator còn nằm trong matrix.

Các platform khác như macOS, Mac Catalyst, watchOS, tvOS hoặc visionOS cần slices riêng. Không dùng lipo để gộp device và simulator binary thành một slice; XCFramework tồn tại để giữ các platform variants độc lập.

### 10.4. Static hay dynamic framework?

| Lựa chọn | Đặc điểm | Điều cần kiểm |
|---|---|---|
| Static framework | Code được link vào app binary | Duplicate symbols, size, dependencies, link settings |
| Dynamic framework | Framework được load/embed ở runtime | Embed & Sign, runtime search paths, signing, framework duplication |
| Static library trong XCFramework | .a + headers | Module map, linker flags, headers |
| Dynamic library trong XCFramework | Apple platform dynamic framework bundle | iOS platforms cần framework bundle, not arbitrary .dylib |

KMP framework thường có thể build static hoặc dynamic tùy binary configuration. Chọn theo app architecture, dependency graph, startup/runtime requirements và distribution constraints. Đừng đổi static→dynamic mà không kiểm consumer embedding/signing.

### 10.5. Framework base name và module identity

Base name ảnh hưởng framework bundle và module mà Swift import. Giữ tên ổn định giữa releases. Đổi baseName có thể làm consumer import/link fail dù Kotlin source không đổi. Không dùng tên khác nhau theo CI job hoặc build flavor nếu consumer không có lý do cần phân biệt.

### 10.6. Swift/Objective-C API surface

Kotlin/Native export tạo Objective-C-compatible surface để Swift/Objective-C consumer gọi. API design cần cân nhắc:
- Public declarations và visibility;
- Kotlin generics/collections/nullability;
- Sealed classes/data classes và cách biểu diễn ở Objective-C;
- Exceptions/error mapping;
- Suspend functions/coroutines bridging;
- Flow/stream APIs và callback/lifecycle;
- Exported dependency types;
- Swift naming and ergonomics.

Không giả Swift consumer nhìn thấy Kotlin API giống hệt source Kotlin. Tạo một sample Swift app để compile/import và viết tests cho API thật.

### 10.7. Export dependencies có chọn lọc

Nếu framework cần expose types từ một KMP dependency khác, cấu hình export theo hướng dẫn KGP và cân nhắc transitive export. Export quá rộng có thể làm binary lớn, leak dependency API và tăng compatibility burden. Nếu chỉ cần dependency nội bộ, giữ private/implementation.

### 10.8. Resources và native dependencies

KMP shared library có thể phụ thuộc resource framework, cinterop, CocoaPods dependencies hoặc native binaries. Xác định:
- Resource bundle nằm ở đâu và consumer load bằng cách nào;
- Linker flags/framework search paths;
- System frameworks cần link;
- Privacy manifest nếu SDK yêu cầu;
- Dynamic dependencies cần embed;
- License/notices và symbols.

Không giả XCFramework luôn chứa mọi resource/runtime dependency tự động.

### 10.9. Debug symbols

Giữ dSYM hoặc symbol artifacts tương ứng với build khi có thể, cùng build ID/UUID. Với Kotlin/Native/Objective-C interop, kiểm crash symbolication trong sample consumer. Không chỉ lưu XCFramework rồi xóa build archive/symbols.

## 11. Build configuration mẫu cho FieldCore

### 11.1. Cấu hình tối thiểu

Một build script thường xác định:
- Plugin versions ở plugin management/version catalog;
- group/version;
- targets/source sets;
- framework binaries;
- dependencies;
- Android namespace/minSdk/compileSdk;
- publication repositories;
- signing configuration;
- API compatibility checks.

Không nhét version secrets, repository password hoặc signing private key vào source code.

### 11.2. Skeleton Gradle Kotlin DSL

~~~kotlin
import org.jetbrains.kotlin.gradle.plugin.mpp.apple.XCFramework

plugins {
    kotlin("multiplatform")
    id("com.android.kotlin.multiplatform.library")
    id("maven-publish")
}

group = "com.example.field"
version = providers.gradleProperty("releaseVersion")
    .orElse("0.1.0-SNAPSHOT")
    .get()

kotlin {
    android {
        namespace = "com.example.fieldcore"
        compileSdk = 36
        minSdk = 24
        compilerOptions {
            jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_11)
        }
    }

    val xcframework = XCFramework()
    listOf(iosArm64(), iosSimulatorArm64()).forEach { target ->
        target.binaries.framework {
            baseName = "FieldCore"
            isStatic = true
            xcframework.add(this)
        }
    }

    sourceSets {
        commonMain.dependencies {
            // API-neutral dependencies only.
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
        androidMain.dependencies {
            // Android-only dependencies.
        }
    }
}
~~~

Skeleton này dùng Android-KMP plugin model. Khai báo plugin version trong version catalog/plugin management; phiên bản phải tương thích AGP/KGP. Trong project thực, repositories, framework export, Android resources/test opt-ins và compiler options phải pin theo phiên bản đã chọn. Nếu đang duy trì legacy com.android.library + androidTarget, dùng migration guide tương ứng; không trộn hai mô hình plugin trong cùng target. Không coi snippet là build.gradle.kts copy-paste universal.

### 11.3. Tách build logic và publication credentials

- Plugin/toolchain versions nằm trong version catalog hoặc plugin management;
- Release version đến từ CI parameter/tag;
- Repository URL đến từ environment/config;
- Username/password và signing key lấy từ secret store;
- Local developer build không cần quyền publish production;
- CI publish job chỉ chạy trên protected tag/approval.

### 11.4. Không hardcode version snapshot thành release

Một release phải dùng version immutable. Không tái sử dụng 1.2.0 cho binary khác sau khi upload. Snapshot/dev builds dùng repository riêng và không được resolve nhầm trong production app.

## 12. Publish Android/KMP artifacts qua Maven

### 12.1. Maven coordinates

Ví dụ:

~~~text
groupId    = com.example.field
artifactId = field-core
version    = 1.2.0
coordinate = com.example.field:field-core:1.2.0
~~~

Giữ groupId/artifactId ổn định. Rename coordinates là migration cho consumer; dùng relocation metadata hoặc deprecation window khi repository hỗ trợ, không xóa artifact cũ đột ngột.

### 12.2. KMP tạo nhiều publications

KMP plugin có thể tạo:
- Root multiplatform publication chứa metadata/entry point;
- Android publication;
- iOS/native target publications nếu publish trên host hỗ trợ;
- Các publication khác cho JVM/Native targets được declare.

Root publication giúp Gradle chọn target variant thích hợp. Chỉ publish root metadata mà thiếu target artifacts sẽ khiến consumer resolve metadata nhưng không tải được target publication. Dùng aggregate task publish all publications khi có thể.

### 12.3. Publish local để thử consumer

Trong local development, dùng Maven Local:

~~~bash
./gradlew :field-core:publishToMavenLocal
~~~

Android consumer thêm repository local trong settings/build configuration theo policy:

~~~kotlin
repositories {
    mavenLocal()
    google()
    mavenCentral()
}
~~~

Sau đó khai báo dependency:

~~~kotlin
dependencies {
    implementation("com.example.field:field-core:1.2.0")
}
~~~

Maven Local chỉ phù hợp developer/CI smoke test. Không dùng Maven Local trên production CI như nguồn artifact tin cậy vì nội dung cache có thể stale hoặc không đồng nhất giữa runners.

### 12.4. Publish lên Maven repository

Ví dụ generic repository configuration:

~~~kotlin
publishing {
    repositories {
        maven {
            name = "internalReleases"
            url = uri(
                providers.environmentVariable("MAVEN_RELEASE_URL").get()
            )
            credentials {
                username = providers.environmentVariable("MAVEN_USER").orNull
                password = providers.environmentVariable("MAVEN_PASSWORD").orNull
            }
        }
    }
}
~~~

Đây là ví dụ cấu trúc. Repository có thể là Nexus, Artifactory, GitHub Packages hoặc Maven Central; endpoint, authentication, staging và metadata requirements khác nhau. Không commit credentials vào build file hoặc Gradle properties trong repo.

### 12.5. Publish toàn bộ publications

Task names tùy publication/repository. Với KMP, dùng task aggregate tương ứng, ví dụ publish all publications to repository hoặc publishToMavenLocal. Trước khi phát hành, kiểm:
- Root metadata;
- Android release publication;
- Native target publications nếu repository dùng chúng;
- POM and Gradle module metadata;
- Sources/docs artifacts nếu repository yêu cầu;
- Signatures/checksums.

### 12.6. POM và Gradle Module Metadata

POM truyền group/artifact/version và dependency information theo mô hình Maven. Gradle Module Metadata bổ sung variant-aware details như target attributes/capabilities/dependencies. Nếu chỉ kiểm POM, có thể bỏ sót variant resolution của KMP. Đảm bảo repository giữ .module metadata; không proxy/filter mất file này.

### 12.7. Dependency scopes

Review api vs implementation, platform-specific dependencies và versions. Không publish dynamic versions hoặc dependency constraints không kiểm soát. Dùng dependency locking/strict versions khi phù hợp; xác minh consumer resolve đúng graph từ repository sạch.

## 13. Versioning và compatibility của thư viện

### 13.1. SemVer là policy, không phải phép màu

Một policy phổ biến:
- **MAJOR:** breaking public API/ABI, remove symbol, thay semantics không tương thích, tăng minimum platform theo policy;
- **MINOR:** thêm API tương thích ngược;
- **PATCH:** bug/security fix không đổi contract.

KMP library có nhiều consumer surfaces: Kotlin metadata, Android/JVM bytecode/AAR, Kotlin/Native framework và generated Objective-C headers. Một thay đổi có thể tương thích ở Kotlin nhưng gây break cho Swift wrapper hoặc native dependency. SemVer cần được định nghĩa cho từng public surface.

### 13.2. API compatibility và ABI compatibility

- **Source/API compatibility:** consumer source code còn compile với version mới không.
- **Binary/ABI compatibility:** binary đã compile có thể link/load với version mới trong phạm vi được hỗ trợ không.
- **Behavioral compatibility:** semantics/errors/state transitions có giữ như contract không.
- **Dependency compatibility:** consumer toolchain/repository có resolve đúng graph không.

Không gọi API-compatible là ABI-compatible. iOS framework rebuild thường đòi app consumer link lại; không assume binary drop-in replacement chỉ vì function names không đổi.

### 13.3. Deprecation window

Khi thay API:
1. Mark deprecated;
2. Nêu replacement;
3. Cung cấp migration example;
4. Giữ API cũ qua thời gian đã công bố nếu có thể;
5. Kiểm consumer usage;
6. Remove trong major release;
7. Cập nhật changelog và migration guide.

Không xóa public method âm thầm vì “chưa thấy ai dùng”. Không thể biết tất cả consumer apps từ repository downloads.

### 13.4. Public API dump

Commit API baseline và review diff:
- New public symbols;
- Removed/renamed declarations;
- Constructor/signature changes;
- Nullability/visibility;
- Sealed subclasses/enum cases;
- Exported dependency types;
- Swift generated header changes.

API dump cần được kết hợp với Android consumer compile test và Swift/Xcode sample compile test.

### 13.5. Kotlin/Native framework versioning

Giữ framework name, exported module name, platform minimums và dependency surface ổn định. Nếu framework thay từ static sang dynamic, hoặc đổi public ObjC names, cần migration note và consumer validation. Swift package version/tag không tự bảo đảm XCFramework bên trong tương thích.

### 13.6. Dependency version alignment

Library cần pin/test versions của Kotlin, kotlinx libraries, coroutine, serialization, database, native SDK và AndroidX dependencies. Nếu consumer buộc dùng một dependency version khác, ghi compatibility range và test conflict resolution. Tránh publish dependency version động.

## 14. Dependency graph và artifact completeness

### 14.1. Dependencies là một phần của release

Một KMP library có thể phụ thuộc:
- Common Kotlin libraries;
- AndroidX/Android SDK artifacts;
- Kotlin/Native libraries;
- CocoaPods/SPM native dependencies;
- C interop libraries;
- Native system frameworks;
- Runtime resources/configuration.

Artifact được upload nhưng thiếu dependency metadata hoặc binary phụ thuộc là release không hoàn chỉnh.

### 14.2. Transitive dependency policy

Quyết định dependency nào:
- Expose qua public API;
- Publish trong POM/Gradle module metadata;
- Export vào iOS framework;
- Để consumer tự cung cấp;
- Bundle/copy vào artifact;
- Require native link/embed configuration.

Ghi rationale. Không bundle dependency đã được consumer link sẵn nếu điều đó tạo duplicate symbols hoặc duplicate class definitions.

### 14.3. Android dependency resolution

Kiểm:
- POM dependencies;
- Gradle Module Metadata variants;
- Android attributes/build types/flavors;
- Transitive constraints;
- Duplicate classes;
- Consumer ProGuard rules;
- Native libraries/resources.

Test resolve từ repository sạch, không có cache local vô tình che thiếu publication.

### 14.4. iOS dependency resolution

Kiểm:
- Framework link dependencies;
- Static/dynamic linkage;
- Required system frameworks;
- Native library search paths;
- Pod dependencies hoặc SPM package dependencies;
- Resources/bundle lookup;
- Minimum OS compatibility;
- Architecture slices.

Nếu binary phụ thuộc framework dynamic, consumer cần embed dependency runtime đúng cách. Nếu phụ thuộc static library, kiểm duplicate symbols và link order.

### 14.5. Resource bundles

Nếu library cần localization, certificates, SQL migrations, templates hoặc assets, quyết định resource owner và bundle lookup. Static framework không có behavior bundle loading giống dynamic framework ở mọi integration setup. Viết test từ consumer app để xác nhận resource được tìm thấy trong app archive, không chỉ trong Gradle build folder.

### 14.6. Privacy manifests và SDK disclosures

Nếu thư viện đóng gói third-party Apple SDK cần privacy manifest hoặc required-reason API declarations, kiểm theo yêu cầu Apple hiện hành. Android SDK dependencies cũng có data collection disclosures. Phát hành manifest/metadata cùng artifact khi cần; không cho rằng app consumer tự biết library thu thập gì.

### 14.7. License and notices

Ghi license của FieldCore và transitive dependencies. Nếu binary distribution, cung cấp notices/license files theo điều kiện license. Không đóng gói dependency có license không tương thích với mục đích phân phối mà không review.

## 15. Reproducible build và build provenance

### 15.1. Pin toolchain

Pin:
- Kotlin/Kotlin Gradle Plugin;
- Gradle wrapper;
- Android Gradle Plugin;
- JDK;
- Android SDK/NDK;
- Xcode/macOS image;
- Swift compiler/toolchain;
- CocoaPods/SPM tooling nếu dùng;
- Plugin/dependency versions.

Một release cần biết chính xác toolchain nào tạo artifact. “Latest” không phải version policy.

### 15.2. Dependency locking và verification

Dùng Gradle dependency locking/verification khi phù hợp, checksum/pin cho downloaded artifacts, Swift package version/resolved file policy và lockfile của CocoaPods nếu dùng. CI phải fail nếu dependency graph đổi ngoài policy. Review transitive changes và security advisories.

### 15.3. Clean build

CI build từ clean checkout/cache policy rõ:
- Không dựa file trong developer home;
- Không phụ thuộc Maven Local;
- Không dùng Xcode DerivedData stale;
- Không dùng XCFramework artifact cũ;
- Generated source/Codegen được tạo deterministic;
- Environment variables cần thiết được khai báo.

Có thể cache để tăng tốc, nhưng build phải có cách chứng minh cache không làm artifact sai.

### 15.4. Build provenance

Mỗi artifact ghi:
- Source commit/tag;
- CI run/build ID;
- Toolchain versions;
- Target/architectures;
- Build configuration;
- Dependency lock state;
- Artifact SHA-256;
- Build timestamp;
- Release owner/approval;
- Test report references.

Không embed secrets hoặc personal data vào manifest.

### 15.5. Reproducibility và deterministic output

Nếu build cùng source/toolchain/dependencies mà artifact digest khác nhau, xác định nguyên nhân: timestamps, archive metadata, code signing, generated IDs hoặc non-deterministic compilation. Không bắt buộc mọi platform binary luôn bit-for-bit reproducible nếu toolchain không bảo đảm, nhưng cần provenance và explainable differences.

### 15.6. Artifact retention

Giữ immutable copies của:
- Android AARs/POM/module metadata;
- XCFramework ZIP/bundle;
- dSYM/native symbols;
- Checksums/signatures;
- SBOM/notices;
- Release notes/API dump;
- CI logs/test reports;
- Consumer sample build evidence.

Retention phải đủ dài để debug app versions còn đang được hỗ trợ.

## 16. CI pipeline: build/test/publish theo các gate độc lập

### 16.1. Pipeline stages

~~~mermaid
flowchart TD
    PR["Pull request"] --> LINT["Format / static analysis"]
    LINT --> TEST["Common and platform tests"]
    TEST --> API["API compatibility check"]
    API --> AND["Build Android release AAR"]
    API --> IOS["Build iOS device/simulator frameworks"]
    AND --> CONS["Android consumer sample"]
    IOS --> XCF["Assemble XCFramework"]
    XCF --> SWIFT["Swift/Xcode consumer sample"]
    CONS --> GATE["All required gates pass"]
    SWIFT --> GATE
    GATE --> RC["Create immutable release candidate"]
    RC --> SIGN["Sign / checksum / SBOM / provenance"]
    SIGN --> STAGE["Publish to staging repository"]
    STAGE --> SMOKE["Clean consumer smoke tests"]
    SMOKE --> APPROVE["Authorized release approval"]
    APPROVE --> PROD["Promote/publish immutable version"]
~~~

### 16.2. Pull request CI

PR pipeline nên:
- Compile common code;
- Run common tests;
- Build Android target and run unit tests;
- Build iOS frameworks on macOS;
- Run API compatibility check;
- Validate generated sources;
- Build consumer samples;
- Run lint/static analysis;
- Upload test reports and non-release artifacts.

PR không được publish release coordinates production.

### 16.3. Release candidate CI

Tag/branch protected:
- Clean checkout;
- Resolve locked dependencies;
- Build release AAR and all supported iOS slices;
- Assemble XCFramework;
- Build Android sample app;
- Build/archive Swift sample app;
- Run integration tests;
- Generate API diff, SBOM, checksums and provenance;
- Sign artifacts;
- Publish to staging/temporary repository.

### 16.4. Promotion

Sau khi smoke tests pass và approver xác nhận:
- Promote đúng artifact bytes sang release repository;
- Không rebuild lại bằng environment khác;
- Record repository URL and coordinates;
- Verify download from consumer network;
- Update release notes/changelog;
- Notify consumers through approved channel.

Nếu repository hỗ trợ staging/close/release, dùng cơ chế đó. Nếu không, dùng immutable version + staged repository path rồi promote.

### 16.5. macOS runners cho iOS

Full Apple framework build/link, Xcode archive và Swift consumer verification cần macOS/Xcode. Linux runner có thể chạy common/JVM/Android jobs tùy setup, nhưng không thể thay toàn bộ iOS validation. CI cost/queue time và Xcode image availability là phần TCO. Với một KMP Maven release nhiều targets, publish tất cả publications từ một release host/job được kiểm soát để tránh duplicate coordinates khi nhiều host cùng publish root/target modules.

### 16.6. CI permissions

PR từ fork/untrusted branch không được nhận signing keys hoặc publish tokens. Chỉ protected release job có quyền publish; secrets giới hạn scope/expiry. Tách build credentials, repository write credentials và signing identity nếu có thể.

### 16.7. Pipeline failure semantics

Phân biệt:
- Build failed;
- Test failed;
- Target unsupported;
- Infrastructure unavailable;
- Signing unavailable;
- Repository publish failed;
- Consumer resolution failed;
- Approval pending.

Không biến infra outage thành “tests pass”; không retry publish vô hạn với version đã tồn tại. Version immutable cần fail fast nếu coordinates đã được dùng.


## 17. Tích hợp iOS consumer: SPM, CocoaPods và Xcode

### 17.1. Ba cách phân phối

| Cách | Phù hợp | Điều cần quản lý |
|---|---|---|
| Swift Package Manager binary target | XCFramework đã build và host ở URL | ZIP, checksum, versioned URL |
| CocoaPods | Tổ chức đã dùng Pods hoặc cần podspec | Podspec, source/binary integration, repo specs |
| Xcode manual/local | Prototype hoặc app nội bộ nhỏ | Path, version pin, copy/embed/link steps |

Ưu tiên một đường phân phối chính thức có thể tái lập. Không để mỗi app team tự copy XCFramework từ thư mục build local.

### 17.2. Tạo ZIP chứa XCFramework

Đối với remote Swift package binary target:
1. Build đúng device/simulator slices;
2. Kiểm XCFramework structure và architectures;
3. Đặt XCFramework bundle ở root của ZIP;
4. Tạo ZIP có tên/version immutable;
5. Tính checksum SHA-256 bằng Swift Package Manager;
6. Upload archive lên HTTPS artifact host;
7. Dùng URL và checksum đó trong Package.swift;
8. Consumer resolve từ clean cache.

Apple yêu cầu ZIP remote binary target chứa XCFramework và checksum khớp archive. Thay đổi một byte sau khi tính checksum làm resolve thất bại.

### 17.3. Swift Package manifest

Ví dụ:

~~~swift
// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "FieldCorePackage",
    platforms: [
        .iOS(.v15)
    ],
    products: [
        .library(
            name: "FieldCore",
            targets: ["FieldCore"]
        )
    ],
    targets: [
        .binaryTarget(
            name: "FieldCore",
            url: "https://artifacts.example.com/fieldcore/1.2.0/FieldCore-1.2.0.zip",
            checksum: "REPLACE_WITH_COMPUTED_SHA256"
        )
    ]
)
~~~

Tên binary target phải khớp module/artifact name. Package version, iOS deployment target, binary URL và checksum phải cùng một release. Ví dụ chỉ là template; binary target không tự chứa source wrapper hoặc dependencies ngoài XCFramework.

### 17.4. Tính checksum

~~~bash
swift package compute-checksum FieldCore-1.2.0.zip
~~~

Chạy sau khi ZIP cuối cùng đã được tạo. Lưu checksum trong release manifest và Package.swift. Không tính checksum trên thư mục XCFramework rồi dùng giá trị đó cho ZIP; checksum áp dụng archive bytes.

### 17.5. Static và dynamic qua SPM

SPM khai báo binary target; linkage nằm trong XCFramework binary. Với static framework, app link code vào executable và thường không embed framework như dynamic runtime dependency. Với dynamic framework, Xcode cần embed/sign theo build settings và tránh thiếu runtime framework. Consumer sample phải kiểm cả Debug/Release, simulator/device và archive/export.

### 17.6. Swift wrapper target

Nếu cần API Swift-friendly hoặc adapter layer, tạo source target bọc binary target:

~~~swift
import PackageDescription

let package = Package(
    name: "FieldCorePackage",
    platforms: [.iOS(.v15)],
    products: [
        .library(
            name: "FieldCore",
            targets: ["FieldCoreWrapper", "FieldCoreBinary"]
        )
    ],
    targets: [
        .binaryTarget(
            name: "FieldCoreBinary",
            url: "https://artifacts.example.com/fieldcore/1.2.0/FieldCore.xcframework.zip",
            checksum: "REPLACE_WITH_SHA256"
        ),
        .target(
            name: "FieldCoreWrapper",
            dependencies: ["FieldCoreBinary"]
        )
    ]
)
~~~

Wrapper có thể map Kotlin exported types sang Swift idioms, nhưng wrapper cũng trở thành public API cần versioning/tests. Không tạo wrapper chỉ để đổi tên mọi type nếu consumer không có nhu cầu.

### 17.7. CocoaPods qua podspec

Một podspec cho binary XCFramework có thể dùng cấu trúc:

~~~ruby
Pod::Spec.new do |s|
  s.name = 'FieldCore'
  s.version = '1.2.0'
  s.summary = 'Shared business logic for mobile clients'
  s.homepage = 'https://example.com/fieldcore'
  s.license = { :type => 'Proprietary' }
  s.author = { 'Mobile Platform Team' => 'mobile@example.com' }
  s.platform = :ios, '15.0'
  s.vendored_frameworks = 'FieldCore.xcframework'
end
~~~

Đây là podspec minh họa. Production podspec phải có source/checksum/tag policy, license, authorship, deployment target, dependencies, resource bundles và linkage settings phù hợp. Với proprietary library, xác định repo authentication và consumer access.

### 17.8. KMP CocoaPods plugin hay vendored XCFramework?

- **KMP CocoaPods plugin/source integration:** phù hợp khi consumer tích hợp KMP project qua podspec và cần build framework từ source Gradle project.
- **Vendored XCFramework:** phù hợp khi đội muốn phát hành binary đã build/test, version immutable, không yêu cầu app consumer chạy Kotlin Gradle build.
- **SPM binary target:** phù hợp khi iOS consumers dùng SwiftPM và binary artifact đã có sẵn.

Không trộn cả ba cơ chế mà không xác định source of truth. KMP CocoaPods integration không dùng đồng thời với cơ chế direct Xcode integration qua embedAndSignAppleFrameworkForXcode; chọn một integration path cho mỗi consumer. Nếu hỗ trợ nhiều kênh, phát hành cùng một binary identity và test mỗi channel.

### 17.9. Xcode manual integration

Manual integration có thể dùng cho POC:
- Add XCFramework vào project/package;
- Configure Link Binary With Libraries;
- Dynamic framework: Embed & Sign nếu cần;
- Static framework: link theo linkage, không embed như dynamic runtime library;
- Kiểm framework search paths/module import;
- Archive/export và test app.

Manual path dễ drift; không dùng làm distribution contract duy nhất cho nhiều consumer teams.

### 17.10. Consumer sample phải import module thật

Trong Swift sample app:
- Import module đúng tên;
- Tạo instance/use case;
- Gọi suspend/async API;
- Kiểm nullability/errors;
- Kiểm framework resources;
- Build simulator và device;
- Archive Release;
- Kiểm symbols/crash reporting.

Không chỉ mở Xcode project hoặc resolve package mà kết luận integration PASS.

## 18. Swift API và Objective-C interop contract

### 18.1. Exported API là một sản phẩm

Swift consumers thường nhìn thấy Kotlin/Native framework qua Objective-C-compatible headers. API có thể biểu diễn khác Kotlin source. Thiết kế public surface cho người dùng Swift, không chỉ cho người viết Kotlin.

### 18.2. Nullability và collections

Kotlin nullable/non-nullable values được export với nullability annotations/Objective-C representation; collections có thể chuyển thành Foundation collection types. Test Swift type signatures thực tế. Không assume Kotlin immutable collection semantics tự động trở thành Swift value types.

### 18.3. Exceptions và error handling

Xác định API nào throw/return typed result, error code ổn định và cách Objective-C/Swift consumer nhận lỗi. Không để raw implementation exception trở thành contract vô tình. Error code phải có semantics và deprecation policy.

### 18.4. Suspend functions và async Swift

Kotlin suspend APIs có thể được expose theo interop conventions phụ thuộc Kotlin version/compiler features. Kiểm API generated cho đúng toolchain, cancellation behavior và callback threading. Nếu muốn Swift-native async/await surface, xác minh compiler support cụ thể và tạo wrapper/test; không giả mọi Kotlin suspend function luôn xuất hiện đúng signature async mà app mong muốn.

### 18.5. Flow, callbacks và lifecycle

Không expose stream mà không mô tả:
- Ai bắt đầu collection;
- Ai cancel/dispose;
- Callback chạy trên queue/thread nào;
- Điều gì xảy ra khi scene/app background;
- Error/completion semantics;
- Memory ownership.

Có thể tạo Swift wrapper dùng AsyncSequence/Combine khi phù hợp, nhưng wrapper phải test cancellation và no-leak.

### 18.6. API dump và compatibility

Duy trì public API dump/review trong pull request. Thay đổi public declarations, constructor, enum cases, sealed hierarchies, exported dependency types hoặc generated headers có thể ảnh hưởng consumers. Dùng Kotlin binary compatibility validation khi plugin/version/target support phù hợp, đồng thời compile Swift sample app vì API dump Kotlin không bao phủ mọi integration concern của Xcode.

## 19. Ma trận 60 ca kiểm thử cho build và phát hành thư viện

Đây là **test plan**, không phải report đã chạy. Mỗi ca cần ghi library version, source commit, CI run, toolchain, target, artifact digest, consumer version, action, expected, observed, PASS/FAIL/BLOCKED/NOT_RUN và evidence. Không điền PASS từ build logs thiếu artifact identity.

### 19.1. Build targets và artifact integrity — B01–B20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **B01** | Clean common metadata build | Source sets và dependencies resolve |
| **B02** | Android release AAR build | AAR tồn tại, đúng version/variant |
| **B03** | Android minified consumer | Consumer R8 rules đủ và tối thiểu |
| **B04** | Android ABI matrix | Native libs có đúng ABI |
| **B05** | iOS device arm64 framework | Device slice build/link |
| **B06** | iOS simulator arm64 framework | Simulator slice build/link |
| **B07** | iOS simulator x64 nếu support | Intel slice build/link |
| **B08** | XCFramework assembly | Info.plist/slices/architectures đúng |
| **B09** | Static framework consumer | Link thành công, không embed nhầm |
| **B10** | Dynamic framework consumer | Embed & Sign/runtime load đúng |
| **B11** | Swift module import | Module/baseName khớp |
| **B12** | Public API header review | Exported symbols đúng contract |
| **B13** | Resources lookup | Resource bundle load trong app archive |
| **B14** | dSYM/symbol artifacts | UUID/build identity khớp |
| **B15** | Dependency graph inspection | Không thiếu/duplicate dependencies |
| **B16** | Minimum OS deployment check | Không link API ngoài support policy |
| **B17** | Clean build without Maven Local | Không dựa cache local |
| **B18** | Rebuild with pinned toolchain | Provenance/outputs explainable |
| **B19** | API dump comparison | Breaking changes detected |
| **B20** | Target unsupported by dependency | Build gate fails explicitly |

### 19.2. Publication và distribution — P01–P20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **P01** | Publish all KMP publications to Maven Local | Root + target artifacts present |
| **P02** | Android release publication | Coordinate/variant đúng |
| **P03** | Root KMP metadata publication | Gradle metadata references targets |
| **P04** | Remote Maven staging upload | POM/.module/AAR present |
| **P05** | Repository proxy keeps .module | Variant resolution intact |
| **P06** | Maven signature verification | Signature matches trusted key |
| **P07** | XCFramework ZIP creation | Bundle at archive root |
| **P08** | Swift package checksum | SHA-256 matches exact ZIP |
| **P09** | SPM binary target resolution | URL/checksum/module name valid |
| **P10** | CocoaPods vendored framework | Podspec and XCFramework resolve |
| **P11** | Xcode manual link path | Correct link/embed settings |
| **P12** | Immutable version already exists | Publish fails; no overwrite |
| **P13** | Wrong repository credentials | Safe failure; no secret logging |
| **P14** | Repository download from clean runner | Auth/network access works |
| **P15** | SBOM generation | Android/iOS components represented |
| **P16** | Artifact checksum manifest | All final artifact hashes match |
| **P17** | XCFramework code signature | Identity and verification policy pass |
| **P18** | Release provenance attestation | Commit/build/toolchain/artifact linked |
| **P19** | Staging promotion | Same tested artifact bytes promoted |
| **P20** | Snapshot accidentally selected by app | Production dependency policy blocks |

### 19.3. Consumer compatibility và release safety — C01–C20

| ID | Tình huống | Kết quả cần xác minh |
|---|---|---|
| **C01** | Current Android app consumes new release | Resolve/compile/run |
| **C02** | Oldest supported Android toolchain | Compatibility policy holds |
| **C03** | Current Swift app imports XCFramework | Build/archive/run |
| **C04** | Oldest supported Xcode/iOS target | Deployment compatibility |
| **C05** | Consumer public API usage | Expected symbols and semantics |
| **C06** | Suspend/coroutine cancellation | No stuck work/leak |
| **C07** | Flow/callback disposal | No callback after owner disposed |
| **C08** | Kotlin nullable API in Swift | Nullability contract preserved |
| **C09** | Error mapping in Swift | Typed errors stable |
| **C10** | Transitive dependency conflict | Resolution or documented constraint |
| **C11** | Android consumer R8 release | Runtime reflection/serialization works |
| **C12** | iOS app dynamic framework embedding | Launch and archive valid |
| **C13** | iOS static framework linkage | No duplicate symbols |
| **C14** | Account switch using shared module | Tenant/cache isolation |
| **C15** | Old DB schema with new library | Migration and rollback policy |
| **C16** | Old app with new backend | API compatibility |
| **C17** | New app with old backend | Graceful capability handling |
| **C18** | Consumer uses deprecated API | Migration warning/guide clear |
| **C19** | Rollback app to previous library | Old immutable artifact available |
| **C20** | Security advisory in transitive dependency | Patch/mitigation/release owner assigned |

**Tổng cộng 60 ca:** B01–B20, P01–P20, C01–C20. Test Android không thay test iOS; publish task thành công không thay consumer tests.

### 19.4. Execution record mẫu

~~~text
TEST_ID                : P08
LIBRARY_VERSION        : 1.2.0
SOURCE_COMMIT          : [commit]
CI_RUN                 : [run id]
ARTIFACT               : FieldCore-1.2.0.xcframework.zip
ARTIFACT_SHA256        : [digest]
ACTION                 : compute-checksum and resolve SPM binary target
EXPECTED               : manifest checksum equals downloaded archive
OBSERVED               : [fill from run]
CONSUMER_XCODE         : [version]
STATUS                 : NOT_RUN
EVIDENCE               : [report/log reference]
OWNER                  : iOS release engineering
~~~

### 19.5. Release blockers

Không release nếu:
- AAR/XCFramework thiếu supported slice;
- Consumer sample không import/link;
- Checksum/signature không khớp;
- Version đã tồn tại nhưng artifact bytes khác;
- Dependency graph thiếu hoặc chứa vulnerable/unlicensed binary;
- Public API break không được version/migration;
- Secrets bị lộ trong logs/artifact;
- Tenant/data invariants fail ở shared code.

Không lấy số lượng test pass để bù một blocker.

## 20. Case study A — Publish FieldCore lên Maven cho Android

### 20.1. Bối cảnh

FieldCore version **1.2.0** có common domain/sync code và Android adapter. Đội Android cần resolve qua repository nội bộ. Publication có root KMP metadata và Android release AAR. Consumer app dùng minSdk 24 và AGP/KGP version đã pin. Case giả định không có iOS target trong publication này; iOS binary sẽ được kiểm riêng.

### 20.2. Artifact inventory

| Artifact | Mục đích |
|---|---|
| Root KMP publication | Metadata entry point/variant selection |
| Android release publication | AAR cho Android consumer |
| POM | Maven coordinates/dependencies |
| Gradle Module Metadata | Variant-aware resolution |
| Sources/API metadata nếu cấu hình | Debug/review/public API |
| Signature/checksum | Integrity/authenticity |
| SBOM/provenance | Dependency/build audit |

### 20.3. Build và local consumer

1. Build/test common và Android source sets.
2. Build release AAR.
3. Publish tất cả KMP publications vào Maven Local.
4. Tạo Android sample consumer sạch, chỉ khai báo coordinate 1.2.0.
5. Xác nhận Gradle resolve root metadata và Android target artifact.
6. Compile, run unit/integration/device tests.
7. Build minified release và kiểm consumer rules.
8. Inspect AAR/POM/module metadata.
9. Ghi digest và CI provenance.

### 20.4. Tính số lượng publications

Giả sử release có:
- 1 root KMP publication;
- 1 Android release publication;
- 2 native target publications (iOS device và simulator) được build/publish trên macOS.

Tổng target/root publications là **1 + 1 + 2 = 4**. Con số này là fixture của case, không phải số publication cố định cho mọi KMP project; target list và host/build plugin quyết định thực tế.

### 20.5. Câu hỏi Case A

1. Maven coordinate đầy đủ của FieldCore là gì?
2. Root KMP publication có vai trò gì?
3. Nếu chỉ publish root metadata mà thiếu Android publication, consumer có thể gặp vấn đề gì?
4. Vì sao cần Gradle Module Metadata ngoài POM?
5. Có bao nhiêu publications trong fixture?
6. Tại sao chỉ publish release variant?
7. Khi nào dependency nên dùng api thay vì implementation?
8. Vì sao Maven Local không phải release repository?
9. Những checks nào cần chạy trên minified Android consumer?
10. Nếu coordinate 1.2.0 đã tồn tại với bytes khác, pipeline nên xử lý thế nào?

## 21. Case study B — XCFramework và Swift Package Manager

### 21.1. Bối cảnh

FieldCore version **1.2.0** cần cung cấp API cho Swift app. KMP module tạo framework tĩnh cho iOS device arm64 và iOS simulator arm64. Đội muốn consumer tích hợp qua Swift Package Manager binary target. Archive chứa XCFramework ở root; artifact được host tại URL immutable.

### 21.2. Build slices

Hai target trong fixture:
- iosArm64 cho iOS device;
- iosSimulatorArm64 cho Apple Silicon simulator.

Nếu còn hỗ trợ Intel simulator, thêm iosX64 và test toolchain/dependency compatibility. Không dùng device arm64 slice thay cho simulator arm64 chỉ vì architecture name giống nhau.

### 21.3. Distribution sequence

1. Build framework cho từng target.
2. Assemble XCFramework.
3. Inspect Info.plist, architectures, module name và linkage.
4. Zip XCFramework bundle.
5. Compute SHA-256 checksum trên ZIP.
6. Upload ZIP lên artifact host.
7. Tạo Swift package manifest với binaryTarget URL/checksum.
8. Consumer resolve từ clean package cache.
9. Build Swift sample cho simulator/device/archive.
10. Lưu XCFramework, ZIP, dSYM, checksum và release manifest.

### 21.4. Checksum fixture

Giả sử ZIP cuối cùng có kích thước **84 MiB**. SHA-256 digest biểu diễn bằng **64 ký tự hex** (256 bit / 4 bit mỗi ký tự). Con số 84 MiB chỉ là dữ kiện giả định; checksum thực phải được tính từ bytes thật bằng Swift Package Manager. Không suy digest từ kích thước file.

### 21.5. Static framework consumer

Vì fixture dùng static framework:
- Xcode link code vào app binary;
- Không embed như dynamic runtime framework;
- Kiểm duplicate symbols và transitive static dependencies;
- Archive/export app và kiểm symbols/resources.

Nếu đổi sang dynamic framework, cần kiểm Embed & Sign, runtime search paths, code signing và dependency embedding.

### 21.6. Câu hỏi Case B

1. XCFramework trong case này chứa những slices nào?
2. Vì sao iOS device arm64 và simulator arm64 không thể coi là một slice?
3. ZIP cần đặt XCFramework ở vị trí nào để remote binary target theo template resolve đúng?
4. Checksum được tính trên file/thư mục nào?
5. SHA-256 digest có bao nhiêu bit và bao nhiêu ký tự hex?
6. Vì sao 84 MiB không đủ để tính checksum?
7. Static framework khác dynamic framework ở khâu consumer integration thế nào?
8. Những bước nào phải test trong Swift sample consumer?
9. Nếu đổi framework baseName, tác động tới consumer là gì?
10. Nếu checksum trong Package.swift không khớp ZIP tải xuống, Xcode/SwiftPM phải xử lý thế nào?

## 22. Case study C — Release pipeline, API compatibility và rollback

### 22.1. Bối cảnh

FieldCore 1.2.0 đã được app Android/iOS sử dụng. Team chuẩn bị 1.3.0 với một API mới và cập nhật retry behavior. Trong PR, một public method bị xóa và một field trong serialization model đổi semantics. CI build thành công nhưng API compatibility check phát hiện breaking change. Release owner phải quyết định có thể phát hành 1.3.0 hay cần đổi version/migration.

### 22.2. Phân loại thay đổi

- Thêm public API tương thích ngược: thường có thể là MINOR;
- Bug fix không đổi contract: thường PATCH;
- Xóa public method hoặc đổi behavior không tương thích: MAJOR theo SemVer policy;
- Thay serialization semantics có thể phá persisted data/backend compatibility dù function signatures còn compile;
- Thay static thành dynamic framework: binary/integration change cần migration/major policy tùy contract.

### 22.3. Quyết định release

Vì public method bị xóa và serialized behavior thay đổi không tương thích, không phát hành dưới dạng 1.3.0 minor như dự định. Các lựa chọn:
1. Khôi phục method cũ, deprecate và cung cấp replacement; giữ serialization backward compatible;
2. Nếu thực sự cần breaking change, phát hành major version, migration guide và test old DB/outbox;
3. Nếu đã publish candidate, không overwrite bytes; mark RC deprecated và tạo candidate/version mới.

### 22.4. Rollback

Giả sử app mới đang dùng FieldCore 1.3.0 candidate và phát hiện migration lỗi:
- Stop adoption/upgrades;
- App team pin về version known-good nếu tương thích data/backend;
- Không xóa 1.2.0 artifact;
- Nếu migration đã thay đổi local DB, cần forward recovery/migration; chỉ đổi dependency version có thể không khôi phục dữ liệu;
- Phát hành patch version mới sau tests;
- Record consumer impact và support owner.

### 22.5. Câu hỏi Case C

1. Xóa public method là loại thay đổi nào?
2. Thêm method tương thích ngược thường thuộc version bump nào?
3. Vì sao đổi serialization semantics có thể breaking dù API signature không đổi?
4. Có thể phát hành 1.3.0 minor như kế hoạch không?
5. Khi nào nên deprecate method trước khi remove?
6. Vì sao không overwrite RC artifact đã upload?
7. Rollback dependency có luôn đảo ngược database migration không?
8. Những tests nào phải chạy cho old DB/new library?
9. Ai sở hữu decision release và migration approval?
10. Những trường nào phải có trong release notes/migration guide?

## 23. Đáp án và giải thích ba case study

### 23.1. Case A — Maven publication

**Câu 1:** Coordinate là **com.example.field:field-core:1.2.0**.

**Câu 2:** Root KMP publication cung cấp metadata/entry point để Gradle nhận diện module đa nền tảng và chọn target-specific publication phù hợp consumer.

**Câu 3:** Gradle có thể resolve root metadata nhưng thiếu artifact Android mà metadata tham chiếu; consumer fail khi resolve variant/dependency hoặc không có AAR để compile.

**Câu 4:** POM mô tả dependency theo mô hình Maven; Gradle Module Metadata mang variant attributes/capabilities và target-specific dependency information. KMP cần variant-aware resolution.

**Câu 5:** Có **4 publications** trong fixture: 1 root + 1 Android + 2 native targets.

**Câu 6:** Release variant là artifact app production tiêu thụ; debug variant không cần phát hành nếu không có use case. Giảm ambiguity và tránh consumer vô tình phụ thuộc debug configuration.

**Câu 7:** Dùng api khi dependency types là một phần public API hoặc cần compile visibility cho consumer theo contract. Dùng implementation cho dependency nội bộ. Tránh leak type nếu muốn giữ dependency private.

**Câu 8:** Maven Local là cache cục bộ có thể stale/khác nhau giữa máy. Không có repository governance, immutable release policy và trust boundary như remote release repository.

**Câu 9:** Build minified app, verify reflection/serialization/JNI rules, manifest/resources, native libs, runtime behavior và mapping/obfuscation nếu cần.

**Câu 10:** Fail fast. Không overwrite coordinate/version đã phát hành. Tạo version mới sau khi xác định lỗi và giữ artifact cũ bất biến.

### 23.2. Case B — XCFramework/SPM

**Câu 1:** XCFramework chứa iOS device arm64 và iOS simulator arm64 slices.

**Câu 2:** Cùng CPU architecture không đồng nghĩa cùng platform/SDK target. Device slice link theo iOS SDK; simulator slice link theo simulator SDK. Xcode chọn slice dựa platform variant.

**Câu 3:** Đặt bundle XCFramework ở root của ZIP theo remote binary target distribution guidance trong case.

**Câu 4:** Checksum tính trên ZIP archive cuối cùng, không phải thư mục XCFramework.

**Câu 5:** SHA-256 có **256 bit**, biểu diễn thành **64 ký tự hex** vì mỗi ký tự hex biểu diễn 4 bit.

**Câu 6:** Kích thước chỉ đếm bytes, không xác định nội dung. Hai ZIP 84 MiB có thể có digest hoàn toàn khác.

**Câu 7:** Static framework link vào app executable, thường không embed như dynamic runtime dependency; dynamic framework phải embed/sign đúng, có runtime search paths và xử lý dependency dynamic.

**Câu 8:** Resolve package, import module, compile Swift API, test nullability/errors/cancellation/resources, build simulator/device, archive/export và verify symbols.

**Câu 9:** Module/import identity thay đổi; consumer có thể phải đổi import/module reference và integration configuration. Đây là breaking integration change nếu không có compatibility alias/migration.

**Câu 10:** Package manager từ chối binary artifact vì checksum mismatch. Không bỏ qua kiểm tra; xác minh URL/archive, tạo checksum mới chỉ sau khi release owner xác nhận bytes đúng.

### 23.3. Case C — Versioning và rollback

**Câu 1:** Xóa public method là breaking API change; theo SemVer policy cần MAJOR version.

**Câu 2:** Thêm method tương thích ngược thường là MINOR.

**Câu 3:** Serialization semantics quyết định cách persisted/network data được đọc/ghi. Signature không đổi nhưng dữ liệu cũ có thể parse khác, mất field hoặc thay state; đây là behavioral/data compatibility break.

**Câu 4:** Không, nếu xóa method và đổi semantics không tương thích. Khôi phục/deprecate hoặc chuyển sang major version với migration plan.

**Câu 5:** Deprecate trước khi remove để consumer thấy warning, có replacement/migration path và thời gian chuyển đổi.

**Câu 6:** Version immutable phải đại diện một bộ bytes cố định. Overwrite phá checksum/cache/provenance và có thể khiến consumer cùng coordinate nhận artifact khác nhau.

**Câu 7:** Không. Database migration có thể irreversible hoặc đã thay persisted data; pin dependency cũ không tự rollback schema/data. Cần recovery/forward migration.

**Câu 8:** Test old schema→new library, migration success/failure, process kill during migration, pending outbox, downgrade/forward recovery và data integrity.

**Câu 9:** Release owner/authorized approver quyết định library release; app data owner/product owner/security/QA tham gia theo impact. Migration phải có owner riêng.

**Câu 10:** Version/date, breaking/changed API, supported toolchains/OS, dependencies, known issues, migration steps, data/schema impact, artifact coordinates/URL/checksum, signatures/SBOM và support/deprecation window.

### 23.4. Bài học từ ba case

- Maven publication cần root metadata và target artifacts đầy đủ.
- XCFramework distribution cần đúng slices và checksum trên archive cuối.
- Versioning/rollback cần tính cả API, ABI, behavior và persisted data.

Không case nào chứng minh một lệnh publish đơn lẻ đủ để phát hành an toàn.

## 24. 50 anti-patterns khi build và phát hành thư viện chia sẻ

1. **Coi commonMain compile pass là library đã sẵn sàng**, chưa build target binaries.
2. **Chỉ publish root KMP metadata**, bỏ target-specific artifacts.
3. **Publish debug AAR cho production consumers**, variant không phù hợp.
4. **Đổi đuôi JAR thành AAR**, không dùng Android library packaging.
5. **Không kiểm manifest/resources/consumer rules**, app merge sai.
6. **Thiếu ABI native libraries trong AAR**, install/runtime fail trên một số thiết bị.
7. **Declare targets nhưng không test target**, support matrix chỉ tồn tại trên giấy.
8. **Gộp iOS device và simulator binary bằng lipo**, platform slices sai.
9. **Thiếu simulator arm64 slice**, Apple Silicon simulator không link.
10. **Giữ Intel simulator slice mà dependency không hỗ trợ**, build matrix không nhất quán.
11. **Đổi framework baseName tùy CI**, module import drift.
12. **Chọn static/dynamic không xem consumer graph**, duplicate symbols hoặc embed failure.
13. **Embed static framework như dynamic**, packaging sai.
14. **Quên Embed & Sign dynamic framework**, runtime không load.
15. **Không lưu dSYM/native symbols**, crash không symbolicate.
16. **Assume XCFramework tự chứa mọi resources**, runtime bundle lookup fail.
17. **Export toàn bộ dependencies sang Swift**, binary/API bloat.
18. **Public API leak internal dependency types**, consumer coupling.
19. **Expose Activity/Context/UIViewController vào common API**, shared code phụ thuộc platform.
20. **Dùng api cho mọi dependency**, transitive API surface không kiểm soát.
21. **Dùng implementation cho type xuất hiện trong public API**, consumer compile fail.
22. **Không kiểm generated Objective-C headers**, Swift API khác kỳ vọng.
23. **Assume suspend/Flow tự có Swift async semantics**, cancellation/threading sai.
24. **Không version API/ABI surfaces**, breaking change bị bỏ qua.
25. **Remove method mà không deprecate/migration**, app teams bị chặn.
26. **Publish dynamic dependency versions**, build consumer không tái lập.
27. **Bỏ Gradle Module Metadata khỏi repository proxy**, KMP variant resolution fail.
28. **Chỉ test Maven Local**, remote repository behavior chưa được kiểm.
29. **Dùng Maven Local trong production CI**, phụ thuộc cache của runner.
30. **Overwrite artifact cùng version**, checksum/provenance không còn tin cậy.
31. **Publish root publication nhưng quên target publication**, consumer resolve thiếu binary.
32. **Không build consumer sample**, chỉ kiểm publish task.
33. **Không test minified Android app**, R8 loại nhầm runtime code.
34. **Không test iOS archive/device**, simulator pass nhưng distribution fail.
35. **Package XCFramework ZIP sai cấu trúc**, SPM không tìm binary.
36. **Tính checksum trên folder thay vì ZIP**, SwiftPM checksum mismatch.
37. **Tính checksum rồi sửa archive**, manifest không còn đúng.
38. **Đặt URL không immutable**, bytes thay đổi sau release.
39. **Không sign publication theo repository policy**, authenticity không được kiểm.
40. **Dùng checksum như chữ ký publisher**, nhầm integrity với authenticity.
41. **Commit signing keys/password vào repository**, secrets bị lộ.
42. **Cho PR từ fork truy cập release secrets**, supply-chain compromise.
43. **Không tạo SBOM/license notices**, dependency inventory thiếu.
44. **Không pin Xcode/Kotlin/Gradle/AGP**, build thay đổi bất ngờ.
45. **Build iOS binary trên runner không có Xcode**, pipeline không chứng minh target.
46. **Promote bằng rebuild thay vì cùng artifact bytes**, RC và release khác nhau.
47. **Xóa artifact version cũ**, app cũ không build lại được.
48. **Rollback library mà bỏ qua database migration**, persisted data không tương thích.
49. **Gọi publish thành công là app đã phát hành**, bỏ consumer adoption/store release.
50. **Đánh dấu release PASS khi evidence thiếu**, báo cáo sai trạng thái.

### 24.1. Sửa lỗi đúng tầng

- Target artifact thiếu → sửa target/build publication matrix.
- Gradle resolve sai → kiểm root metadata, variants, POM và .module.
- Swift import/link fail → kiểm XCFramework slices, module name, linkage và headers.
- Checksum mismatch → xác minh archive bytes/URL, không tắt verification.
- Runtime resource fail → sửa resource packaging/bundle lookup.
- API break → deprecate/version/migration.
- CI non-reproducible → pin toolchain/dependencies và provenance.
- Release bị compromise → revoke credentials, quarantine artifacts và phát hành mới theo incident policy.

## 25. Checklist trước khi publish và promote release

### 25.1. Source/API

- [ ] Public API được review và có owner.
- [ ] commonMain không phụ thuộc Android/iOS implementation.
- [ ] expect/actual hoặc injection được dùng có chủ đích.
- [ ] api/implementation dependencies đúng.
- [ ] Public API dump được cập nhật/review.
- [ ] Error/nullability/coroutine/Flow contracts được tài liệu hóa.
- [ ] Deprecation và SemVer policy rõ.
- [ ] API breaking changes có migration guide.

### 25.2. Android AAR/Maven

- [ ] Android target/variant được khai báo đúng.
- [ ] Release AAR build từ clean checkout.
- [ ] Manifest/namespace/minSdk/resources/consumer rules đúng.
- [ ] Native libs có ABI slices cần thiết.
- [ ] Root KMP publication và Android publication có mặt.
- [ ] POM và Gradle Module Metadata đầy đủ.
- [ ] Remote repository giữ .module metadata.
- [ ] Android sample resolve/compile/run.
- [ ] Minified release/device test PASS.
- [ ] Maven coordinates/version immutable.

### 25.3. iOS/XCFramework

- [ ] Device/simulator targets được khai báo.
- [ ] XCFramework có slices đúng support matrix.
- [ ] Static/dynamic linkage được quyết định.
- [ ] Framework baseName/module identity ổn định.
- [ ] Swift/Objective-C headers/API được kiểm.
- [ ] Resources/native dependencies được đóng gói/link.
- [ ] dSYM/native symbols được giữ.
- [ ] SPM ZIP chứa XCFramework đúng cấu trúc.
- [ ] SHA-256 checksum tính trên ZIP cuối.
- [ ] SPM/CocoaPods/Xcode consumer sample build/archive.

### 25.4. CI, security và integrity

- [ ] Toolchain/dependencies được pin.
- [ ] Clean build không phụ thuộc local caches.
- [ ] Common/platform/integration tests chạy.
- [ ] Consumer sample tests chạy cho Android và iOS.
- [ ] Checksums/signatures/SBOM/provenance được tạo.
- [ ] Signing keys/tokens nằm trong secret store.
- [ ] Fork/untrusted PR không có release secrets.
- [ ] Staging artifact được tải lại và smoke test.
- [ ] Promote đúng artifact bytes đã test.
- [ ] Repository immutable version policy được enforce.

### 25.5. Release và consumer adoption

- [ ] Changelog/release notes đầy đủ.
- [ ] Supported Kotlin/Gradle/AGP/Xcode/OS matrix rõ.
- [ ] Migration/deprecation window được công bố.
- [ ] Known issues và rollback path được ghi.
- [ ] Consumer app owners nhận thông tin version/coordinates.
- [ ] Old artifacts/symbols giữ theo retention policy.
- [ ] Release approver đã xác nhận.
- [ ] Publish library không bị nhầm là app/store release.

### 25.6. Release decision

- **ACCEPT:** tất cả critical gates PASS, artifacts/consumers verified, approver xác nhận.
- **CONDITIONAL:** chỉ còn mitigations không critical, owner/deadline rõ.
- **HOLD:** signing/repository/toolchain/evidence còn BLOCKED hoặc UNKNOWN.
- **REJECT:** artifact/API/data/security gate fail.
- **ROLLBACK/STOP ADOPTION:** issue ảnh hưởng consumers; giữ artifact immutable và cung cấp known-good version/forward fix.

Không nâng trạng thái vì deadline hoặc vì upload command exit code 0.

## 26. Tài liệu chính thức để kiểm chứng build và distribution

Các nguồn dưới đây được đối chiếu ngày **15/12/2026**. DSL, plugin compatibility, target support và repository requirements thay đổi theo release. Khi áp dụng, pin version rồi đọc đúng tài liệu tương ứng; không coi một snippet từ tutorial cũ là cấu hình phổ quát.

### 26.1. Kotlin Multiplatform library publication

- [Kotlin — Setting up multiplatform library publication](https://kotlinlang.org/docs/multiplatform/multiplatform-publish-lib-setup.html)
- [Kotlin — Create your Kotlin Multiplatform library](https://kotlinlang.org/docs/multiplatform/create-kotlin-multiplatform-library.html)
- [Kotlin — Structure of KMP publications](https://kotlinlang.org/docs/multiplatform/multiplatform-publish-lib.html)

Đối chiếu root publication, target-specific publications, Maven Local, aggregate publish tasks, Android publication requirements, host constraints và Gradle metadata. KMP plugin publish root metadata cùng các target publications; phải publish đầy đủ các artifacts mà root metadata tham chiếu.

### 26.2. Android-KMP library plugin

- [Android Developers — Set up the Android Gradle library plugin for KMP](https://developer.android.com/kotlin/multiplatform/plugin)
- [Android Developers — Create an Android library](https://developer.android.com/studio/projects/android-library)

**Lưu ý version:** tài liệu hiện hành khuyến nghị plugin **com.android.kotlin.multiplatform.library** cho Android target của KMP library. Legacy KMP integration với **com.android.library** dùng các API AGP đã deprecated/require opt-in trong AGP 9+, với migration path sang Android-KMP plugin. Android-KMP plugin dùng single-variant model và cấu hình trong Kotlin DSL. Kiểm known issues/unsupported features trước khi migrate.

### 26.3. Kotlin/Native frameworks và XCFramework

- [Kotlin — Build final native binaries](https://kotlinlang.org/docs/multiplatform/multiplatform-build-native-binaries.html)
- [Kotlin — CocoaPods overview and setup](https://kotlinlang.org/docs/multiplatform/multiplatform-cocoapods-overview.html)
- [Kotlin — Direct integration](https://kotlinlang.org/docs/multiplatform/multiplatform-direct-integration.html)
- [Kotlin — Multiplatform Gradle DSL reference](https://kotlinlang.org/docs/multiplatform/multiplatform-dsl-reference.html)

Đối chiếu framework binary declarations, static/dynamic, XCFramework tasks, exported dependencies, transitive export, CocoaPods podspec và direct Xcode integration. Kotlin docs khuyến nghị chỉ export dependency cần thiết; transitive export có thể làm tăng compile time và binary size.

### 26.4. Apple XCFramework và Swift Package Manager

- [Apple — Creating a multiplatform binary framework bundle](https://developer.apple.com/documentation/xcode/creating-a-multiplatform-binary-framework-bundle)
- [Apple — Distributing binary frameworks as Swift packages](https://developer.apple.com/documentation/xcode/distributing-binary-frameworks-as-swift-packages)
- [Apple — Swift Package binary target checksum](https://developer.apple.com/documentation/packagedescription/target/checksum)
- [Apple — Creating a standalone Swift package with Xcode](https://developer.apple.com/documentation/xcode/creating-a-standalone-swift-package-with-xcode)

Đối chiếu device/simulator slices, XCFramework creation/signing, ZIP archive structure, binaryTarget, URL/checksum và Swift package manifest. Apple yêu cầu checksum của archive chứa XCFramework phải khớp bytes được host.

### 26.5. Gradle Maven publishing và signing

- [Gradle — The Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)
- [Gradle — Signing artifacts](https://docs.gradle.org/current/userguide/publishing_signing.html)
- [Gradle — Signing Plugin](https://docs.gradle.org/current/userguide/signing_plugin.html)

Đối chiếu publication/repository configuration, POM/module metadata, publish tasks, signing publications và credential handling. Repository requirements như Maven Central staging/metadata cần được kiểm riêng.

### 26.6. Quy trình kiểm tra khi nâng version

1. Kiểm Kotlin/AGP/Gradle/Xcode compatibility matrix.
2. Đọc migration notes của Android-KMP plugin nếu đang dùng legacy integration.
3. Build mọi declared targets trên host/toolchain phù hợp.
4. Kiểm AAR/XCFramework slices và dependency metadata.
5. Resolve từ clean Maven/SPM/CocoaPods consumer.
6. Verify checksum/signature và provenance.
7. Build signed consumer app cho simulator/device/archive.
8. Update support matrix, release notes và ADR.

Link tài liệu là điểm bắt đầu để kiểm chứng. Chúng không chứng minh plugin cụ thể của FieldCore đã được tích hợp hoặc artifact đã được publish.

## 27. Kết luận: thư viện chỉ được phát hành khi consumer dùng được artifact đã xác minh

Thiết lập build và phát hành thư viện chia sẻ đòi hỏi phối hợp source sets, target binaries, public API, dependency graph, repository metadata, toolchains và consumer integration. Android cần AAR cùng Maven/Gradle metadata đầy đủ; iOS cần framework slices đúng target, XCFramework và một đường tích hợp được kiểm như SPM hoặc CocoaPods. API/ABI versioning, signatures/checksums, SBOM/provenance và immutable versions bảo vệ consumer khỏi binary drift.

### 27.1. Sáu nguyên tắc mang về

1. **Build mọi target được công bố.** Không khai target mà không có CI/consumer test.
2. **Phát hành metadata cùng binary.** Root KMP publication, target publications, POM và Gradle Module Metadata phải nhất quán.
3. **Kiểm cả hai consumer platforms.** AAR resolve/compile/minify/run; XCFramework import/link/archive/run.
4. **Giữ artifact immutable và có provenance.** Checksum, signature, SBOM, commit, toolchain và CI run cần truy xuất được.
5. **Version API, ABI và data behavior.** Breaking changes cần deprecation/migration, không chỉ tăng version number.
6. **Tách library release khỏi app release.** Consumer teams vẫn chịu trách nhiệm tích hợp, signing và phát hành ứng dụng.

### 27.2. Quy trình release ngắn gọn

~~~text
Design public API and source-set boundaries.
    -> Declare Android/iOS targets and supported toolchains.
    -> Build AAR and Apple framework slices.
    -> Assemble XCFramework and verify architectures/linkage.
    -> Publish root + target Maven publications.
    -> Package XCFramework for SPM/CocoaPods/Xcode consumers.
    -> Run API compatibility and Android/Swift consumer tests.
    -> Generate symbols, SBOM, checksums, signatures and provenance.
    -> Publish immutable candidate to staging.
    -> Download and smoke-test the exact candidate artifacts.
    -> Approve and promote the same artifact bytes.
    -> Publish release notes and support/migration policy.
    -> Monitor consumer adoption and maintain old versions.
~~~

### 27.3. FieldCore: bằng chứng cuối cùng là consumer integration

Một release FieldCore chỉ được coi là sẵn sàng khi Android sample app resolve đúng Maven coordinate, build release/minified và chạy tests; Swift sample app resolve đúng XCFramework/checksum, import API, archive và chạy tests trên supported targets. CI phải liên kết những kết quả này với cùng source tag, toolchain, artifact digests và approval.

**Mục tiêu của “Thiết lập build và phát hành thư viện chia sẻ” là giúp đội tạo artifact Android/iOS có thể tái lập, xác minh, tiêu thụ và bảo trì qua nhiều phiên bản.** Tệp này được soạn ở **STEP 4**; các cấu hình, bài tập và test cases là tài liệu học tập. Không có FieldCore thật được build/publish, CI thật được chạy hoặc consumer app thật được release khi viết bài. Việc triển khai cần kiểm tra version/plugin cụ thể, real consumer builds và owner của cả Android/iOS.






