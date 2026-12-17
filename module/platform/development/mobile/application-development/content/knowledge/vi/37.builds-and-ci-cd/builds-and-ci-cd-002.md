# Build Android bằng Gradle với cấu hình có thể tái lập

Một build Android chạy thành công trên máy lập trình viên chưa chứng minh rằng cùng commit sẽ build đúng trên CI hoặc sau sáu tháng. Một máy có thể dùng **Gradle, Android Gradle Plugin (AGP), Java/JDK, Android SDK, Kotlin compiler, thư viện chuyển tiếp, biến môi trường hoặc signing key khác**; một tác vụ còn có thể đưa thời gian hiện tại, đường dẫn tuyệt đối hoặc dữ liệu không được khai báo vào sản phẩm. Kết quả là hai bản APK/AAB mang cùng versionName nhưng hành vi, metadata hoặc bytes khác nhau — và rất khó điều tra một lỗi xảy ra chỉ ở bản phát hành.

Bài **“Build Android bằng Gradle với cấu hình có thể tái lập”** thuộc chương **Build và CI/CD**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời biết khi nào chọn đa nền tảng. Trọng tâm bài này là **Android build sử dụng Gradle**; iOS/Xcode chỉ được nhắc để thấy ranh giới không thể dùng chung Gradle cho mọi quy trình phát hành.

Tình huống học xuyên suốt là **FieldNotes**, ứng dụng Android giả định có màn soạn phiếu, lưu offline qua Room, đính kèm ảnh, WorkManager đồng bộ outbox và các môi trường **demo / production**. Đội phát triển muốn một commit được checkout trên laptop hoặc CI có thể tạo lại **đúng variant, dependency graph, mã nguồn sinh, cấu hình SDK và artifact có thể kiểm chứng**. Các mã, kho lưu trữ, commit, phiên bản và con số trong bài tập là **fixtures học tập**; chúng không mô tả repository thật và không có lệnh build nào được thực thi trong lúc viết bài.

**Nguyên tắc:** một build có thể tái lập là **build có tất cả input cần thiết được nhận diện, được cố định hoặc ghi nhận, có nguồn đáng tin và có bằng chứng từ các lần build độc lập**. Không coi “đã bật build cache”, “đã có CI xanh” hay “đã ký cùng keystore” là bằng chứng rằng hai artifact có SHA-256 trùng nhau.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **reliable build**, **repeatable configuration**, **reproducible dependency resolution**, **functionally equivalent artifact** và **bit-for-bit reproducibility**.
2. Giải thích vòng đời **initialization → configuration → execution** của Gradle và ý nghĩa task graph.
3. Dùng **Gradle Wrapper** để cố định bản phân phối Gradle, xác minh distribution checksum và đánh giá wrapper JAR.
4. Tạo **toolchain manifest** cho JDK chạy Gradle, Java/Kotlin target/toolchain, AGP, Kotlin, Android SDK, NDK/CMake nếu dùng và build tools.
5. Xác định **ma trận tương thích** AGP ↔ Gradle ↔ JDK ↔ Kotlin ↔ SDK trước khi nâng cấp, không gắn bừa version mới nhất.
6. Quản lý **settings.gradle.kts, repositories, pluginManagement, dependencyResolutionManagement, version catalogs** một cách nhất quán.
7. Giải thích vì sao **version catalog chỉ tập trung khai báo**, chưa khóa mọi dependency chuyển tiếp hoặc bytes.
8. Kết hợp **dependency locking** và **dependency verification**, hiểu rõ chúng giải quyết hai vấn đề khác nhau.
9. Tránh dynamic versions, changing modules/snapshots, Maven repository không đáng tin và các nguồn mutable.
10. Cấu hình **build types, product flavors, applicationId, versionCode, minSdk/targetSdk/compileSdk** bằng contract rõ.
11. Thiết kế signing/secrets của **debug, internal, release AAB/APK** mà không đưa keystore/password vào Git hoặc logs.
12. Phân biệt **Gradle build cache, incremental build, configuration cache** với khả năng tái lập nội dung.
13. Viết custom Gradle tasks khai báo **inputs/outputs** đúng, không phụ thuộc đồng hồ, thứ tự file hoặc state ẩn.
14. Phát hiện nguồn không quyết định: timestamps, UUID, locale, timezone, source checkout path, native binary, generated resources và tool metadata.
15. Hiểu **reproducible archive options** của Gradle, đồng thời không hứa mọi APK/AAB AGP đều giống byte chỉ vì JAR/ZIP task deterministic.
16. Thiết kế CI với **fresh checkout, clean environment, exact commands, cache isolation, unit/lint/tests, release artifacts, SHA-256 và provenance**.
17. Đánh giá **SBOM, dependency attestations, Gradle Wrapper integrity, supply-chain risk, secrets, code signing và Play App Signing**.
18. Xây **rebuild verification** bằng hai tác nhân/build environments độc lập và quy trình khoanh vùng artifact khác biệt.
19. Giải các bài tập FieldNotes về dependency lock drift, CI matrix, hash và cache hits; không cộng các ca độc lập.
20. Thiết kế ma trận 60 test cases, release gates, 50 anti-patterns và checklist để triển khai trong đội di động.

## 2. “Có thể tái lập” có nhiều mức, không được dùng thay nhau

| Mức | Điều có thể kiểm | Điều chưa được bảo đảm |
|---|---|---|
| **A. Cấu hình được nhận diện** | Commit, Wrapper, AGP/JDK/SDK, variant, flags đều ghi rõ | Transitive dependencies/artifact có thể đổi |
| **B. Giải dependency ổn định** | Lockfiles + verification cho mọi cấu hình liên quan | Compiler/packager/timestamps vẫn có thể khác |
| **C. Build thành công lặp lại** | Build trên môi trường sạch và CI không lỗi | Bytes APK/AAB chưa chắc trùng |
| **D. Tương đương ngữ nghĩa** | Package IDs, manifest, code/resources hành vi tương đương | Metadata/signature/ZIP entries có thể khác |
| **E. Trùng từng byte** | Hai artifact trong phạm vi xác định có SHA-256 bằng nhau | Chưa tự chứng minh provenance nguồn hoặc khóa ký hợp lệ |

Trong bài, **reproducible configuration** nghĩa cùng tập input có thể xác định và tái tạo quá trình resolve/tool configuration; **bit-for-bit reproducible** đòi build độc lập và so **hash của artifact tương ứng** dưới điều kiện tương đương. E là mục tiêu mạnh nhưng khó hơn A–D.

### 2.1. Ba phát biểu cần tránh

- “Chạy ./gradlew assembleRelease hai lần đều PASS, nên APK chắc chắn trùng byte.” — **Không suy ra**.
- “Có libs.versions.toml nên dependencies đã bị lock.” — **Sai**, transitive resolution còn phụ thuộc metadata và lockfiles.
- “Build cache HIT nên artifact đúng.” — Cache reuse chỉ có ý nghĩa khi tasks khai báo inputs/outputs đúng và cache source đáng tin; cần verification độc lập.

### 2.2. Định nghĩa build identity

Một build candidate nên gắn tối thiểu:
- Git commit SHA và trạng thái working tree sạch;
- task/variant, ví dụ **:app:bundleProductionRelease**;
- Gradle Wrapper distribution version/hash;
- AGP/Kotlin/Java/SDK versions đã kiểm;
- dependency lockfile/verification metadata hashes;
- CI image/runner/tool environment identifier;
- versionCode, applicationId, signing context;
- hash, kích thước và provenance của artifact được phát hành.

**VersionName** là nhãn hiển thị, không phải định danh duy nhất. Hai artifact có cùng versionName và versionCode vẫn có thể khác bytes. Trên Google Play, versionCode và signing/publishing policies có ý nghĩa riêng và cần tuân thủ.

### 2.3. Phạm vi phép so sánh rất quan trọng

Không so một APK đã ký production với một APK debug; không so AAB với APK cài đặt mà Play/bundletool đã sinh. Muốn so bytes phải so **cùng loại artifact, variant, signing mode, toolchain và content inputs**. Nếu chỉ so business behavior, ghi rõ là **functional equivalence**, không gọi bit-for-bit.

### 2.4. Phải biết nguồn input ngoài Git

Build có thể đọc file local.properties, biến môi trường CI, toolchain cài trong máy, Maven repositories, artifact transforms, timezone, Git metadata, code generator hoặc remote script. Cấu hình “có thể tái lập” không đồng nghĩa mọi input đều phải hardcode trong Git; **secret và signing key được cung cấp an toàn từ CI**, nhưng phải ghi nhận identity/scope của chúng mà không tiết lộ giá trị.

## 3. Gradle build lifecycle và vai trò Android Gradle Plugin

~~~mermaid
flowchart LR
    SRC["Committed source + settings"] --> INIT["Initialization"]
    INIT --> CONF["Configuration: plugins, variants, tasks"]
    CONF --> RES["Dependency resolution + toolchains"]
    RES --> EXEC["Task execution"]
    EXEC --> PACK["Compile / resources / DEX / packaging"]
    PACK --> ART["APK / AAB + reports"]
    ART --> HASH["Hash / provenance / release"]
    CACHE["Build cache (optional)"] --> EXEC
    CFG["Configuration cache (optional)"] --> CONF
~~~

### 3.1. Ba pha

**Initialization** xác định dự án và included builds. **Configuration** áp dụng plugins, tạo/configure variants và task graph. **Execution** chạy tasks cần thiết. **AGP** bổ sung Android variants, resource merging, manifest processing, dexing, lint, packaging/signing tasks. Người dùng gọi task cụ thể; Gradle giải dependencies của task graph tương ứng.

### 3.2. Reproducibility đi qua toàn bộ vòng đời

Nếu settings đọc repository theo biến môi trường không được kiểm, dự án có thể tải một library khác. Nếu task Kotlin compile dùng JDK khác, bytecode có thể khác hoặc build fail. Nếu custom generator chèn timestamp, output khác dù source và dependencies không đổi. Vì thế phải kiểm **mọi pha**, không chỉ task assemble.

### 3.3. Build cache không phải nguồn chân lý

Gradle **Build Cache** có thể lưu task outputs theo fingerprint của inputs/task implementation. Nó tăng tốc nếu tasks tuân contract. **Configuration Cache** lưu kết quả configuration/task graph để tránh chạy lại cấu hình, **không thay thế Build Cache**. Một task không khai input là file môi trường sẽ gây sai lệch dù cache có vẻ HIT. Xem [Gradle Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html).

### 3.4. Hai loại kiểm tra bắt buộc

**Clean rebuild không dùng build cache** để xác minh artifact từ source/toolchain. **Cache-enabled run** để đo hiệu năng và phát hiện regression về tasks. Một pipeline chỉ có cache-enabled run có thể che task không deterministic hoặc dependency không có trong source.

## 4. Đầu vào FieldNotes và cấu trúc Gradle đề xuất

Ví dụ module:

~~~text
fieldnotes-android/
  gradlew
  gradlew.bat
  gradle/
    wrapper/
      gradle-wrapper.jar
      gradle-wrapper.properties
    libs.versions.toml
    verification-metadata.xml
  settings.gradle.kts
  build.gradle.kts
  gradle.properties
  app/
    build.gradle.kts
    src/main/
    src/demo/
    src/production/
    src/test/
    src/androidTest/
  core/
    database/
    network/
    model/
  feature/
    notes/
  docs/
    build-toolchain-policy.md
~~~

**Đây là sơ đồ dự án giả định**, không phải file thực đã được đọc. Một số dự án dùng included builds/build-logic hoặc nhiều module khác; không cần áp đúng sơ đồ nếu không có mục đích.

### 4.1. Phân biệt file nên commit và file không nên commit

| Loại | Commit? | Lý do |
|---|---|---|
| gradlew, gradlew.bat, wrapper JAR/properties | **Có**, sau kiểm integrity | Mọi máy dùng wrapper/tool version |
| settings/build.gradle.kts | **Có** | Build graph, configs |
| libs.versions.toml | **Có** | Direct dependency/plugin version declarations |
| Gradle lockfiles, verification-metadata.xml | **Có** | Deterministic resolution + checks |
| gradle.properties dự án (không secrets) | **Có** | Quy tắc cấu hình ổn định |
| local.properties | **Không** | SDK path cá nhân do IDE/local tạo |
| keystore release, store/key passwords | **Không** | Signing secrets |
| .gradle/, build/, generated outputs | **Không** | Machine-specific caches/artifacts |
| CI workflow, image/toolchain policy | **Có** | Tái hiện job |
| APK/AAB phát hành | Upload artifact registry | Không nên coi Git là kho chính của binary |

### 4.2. Input manifest không phải nơi sao chép credentials

Một Build Manifest có thể ghi **keystore alias identifier** hoặc **signing certificate fingerprint** khi policy cho phép, nhưng không ghi private key/password. Tương tự, ghi CI image digest và phiên bản JDK, không đưa CI access token vào provenance hoặc logs.

### 4.3. Scope của offline-first app

FieldNotes dùng Room/WorkManager/camera, nên release cần kiểm **AndroidManifest.xml permissions, Room schema migration, WorkManager initialization/config, outbox APIs và SDK compatibility**. Gradle build tái lập chỉ giúp tạo gói nhất quán; nó **không thay thế kiểm thử khôi phục dữ liệu offline**, DB transactions hoặc permission behavior.

### 4.4. Tên module và task path phải đúng

Trong multi-project Gradle, chạy **:app:assembleProductionRelease** khác **:app:assembleDemoDebug**; tránh chạy một task tên ngắn ở root rồi đăng artifact đầu tiên tìm thấy trong build/outputs. CI phải ghim **task path, variant, artifact path**.

## 5. Gradle Wrapper: ghim phiên bản công cụ đầu tiên

**Gradle Wrapper** gồm scripts **gradlew/gradlew.bat**, **gradle-wrapper.jar** và **gradle-wrapper.properties**, giúp máy chạy bản Gradle đã chọn thay vì bản Gradle tình cờ được cài global. Luôn dùng wrapper trong CI và tài liệu onboarding: lệnh **gradle assembleRelease** từ PATH có thể chọn version khác.

### 5.1. Nội dung gradle-wrapper.properties

~~~properties
# gradle/wrapper/gradle-wrapper.properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-APPROVED_VERSION-bin.zip
networkTimeout=10000
validateDistributionUrl=true
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
# Add the REAL upstream SHA-256:
# distributionSha256Sum=<64 hexadecimal characters from trusted source>
~~~

**Đây là cấu hình minh họa, không thể chạy nguyên trạng**: thay APPROVED_VERSION bằng **một bản Gradle đã kiểm tương thích AGP**, và ghi **distributionSha256Sum thực** từ nguồn chính thức (không để checksum chỉ là comment trong production). Tùy phiên bản wrapper, một số properties hỗ trợ khác nhau; đối chiếu [Gradle Wrapper documentation](https://docs.gradle.org/current/userguide/gradle_wrapper.html).

### 5.2. Ghim cả archive và JAR

- **distributionUrl** chọn bản Gradle, nhưng URL đơn độc không ngăn nội dung bị thay ở nguồn không đáng tin.
- **distributionSha256Sum** kiểm SHA-256 archive phân phối Gradle khi download distribution mới; Gradle docs lưu ý kiểm thường **không chạy lại nếu distribution đã ở cache**.
- **gradle-wrapper.jar** thực thi **trước** mọi Gradle task và **không tự xác minh chính nó**. Checksum JAR phải được xác minh độc lập (theo Gradle releases/checksums hoặc CI wrapper validation).
- **gradlew** scripts cũng nằm trong supply-chain surface: review diff/chmod, không chạy script từ PR không đáng tin với secrets.

### 5.3. Quy trình thay đổi Wrapper

1. Tạo branch nâng version, xác định AGP compatibility.
2. Dùng wrapper task từ bản đáng tin để regenerate scripts/JAR khi cần, theo docs phù hợp.
3. Kiểm checksum distribution chính thức và wrapper JAR, review diff.
4. Commit toàn bộ wrapper files tương ứng (không chỉ đổi URL).
5. Chạy release-like build + unit/lint/instrumentation cần thiết.
6. Chạy runner sạch để download và kiểm SHA mới.
7. Ghi version/toolchain manifest và incompatibilities.
8. Không tạm tắt checksum chỉ để CI qua.

### 5.4. Không sao chép checksum giả

Một ví dụ SHA-256 dài 64 ký tự toàn số 0 sẽ làm build fail đúng cách, nhưng dễ bị copy nhầm. Bài không cung cấp checksum giả. Kỹ sư phải tra **checksum đúng bản phân phối đã duyệt** từ trang chính thức khi nâng cấp.

### 5.5. Wrapper khác Gradle daemon và Gradle user home

Gradle Wrapper cố định version nhưng không tự cô lập **GRADLE_USER_HOME**, global init scripts, cached dependencies hoặc JVM daemon của từng máy. Với CI, quản lý riêng user home/workspace, artifact repository, JDK và cache key, không tin Wrapper là toàn bộ hermetic build.

## 6. Ma trận tương thích: AGP, Gradle, JDK, Kotlin và Android SDK

### 6.1. Có nhiều Java version

| Thuộc tính | Ý nghĩa | Cách kiểm |
|---|---|---|
| **JDK chạy Gradle daemon** | JVM thực thi Gradle/AGP và plugins | java -version, Gradle toolchains/build report |
| **Java toolchain cho compile** | JDK dùng cho javac/Kotlin tasks khi được hỗ trợ | java toolchain declaration + metadata |
| **sourceCompatibility** | Ngôn ngữ Java source được phép | Module Android compileOptions |
| **targetCompatibility** | Bytecode target của javac | Module compileOptions |
| **Kotlin jvmTarget** | Target bytecode Kotlin | Kotlin compilerOptions |
| **Android compileSdk** | Android API symbols dùng compile | Android DSL và installed SDK |
| **minSdk** | API thấp nhất runtime app hỗ trợ | Android DSL |
| **targetSdk** | Android behavior/permissions chính sách mục tiêu | Android DSL và testing |
| **Build Tools / NDK/CMake** | Tool packaging/native code nếu dùng | SDK installed packages và AGP config |

**AGP 8.x yêu cầu JDK 17 để chạy Gradle** theo tài liệu Android; **không** từ đó suy AGP 9.x/10.x hay mọi Gradle 9.x chạy bằng cùng cấu hình. Luôn kiểm **AGP release notes compatibility table** của version dự án. Android Studio có thể dùng JetBrains Runtime riêng, trong khi terminal/CI dùng JAVA_HOME; đó là nguyên nhân phổ biến của build chỉ chạy trong IDE. Xem [Android JDK in builds](https://developer.android.com/build/jdks).

### 6.2. Build toolchain manifest mẫu

~~~yaml
buildInputManifest:
  sourceCommit: "EXAMPLE_COMMIT"
  gradleDistribution: "APPROVED_EXACT_VERSION"
  gradleDistributionSha256: "FROM_TRUSTED_CHECKSUM_SOURCE"
  androidGradlePlugin: "APPROVED_EXACT_VERSION"
  kotlinPlugin: "APPROVED_EXACT_VERSION"
  gradleDaemonJdk: "APPROVED_VENDOR_AND_EXACT_JDK"
  compileSdk: "APPROVED_API_LEVEL"
  targetSdk: "APPROVED_API_LEVEL"
  minSdk: "SUPPORTED_MIN_LEVEL"
  javaBytecodeTarget: "APPROVED_TARGET"
  ndkVersion: "NONE_IF_NO_NATIVE_BUILD"
  variant: "productionRelease"
  requestedTask: ":app:bundleProductionRelease"
  dependencyLockfiles: "COMMITTED"
  dependencyVerification: "COMMITTED_AND_REVIEWED"
~~~

Giá trị viết hoa là **placeholders**, không phải versions hợp lệ để Gradle parse. Manifest nên gắn vào release record cùng CI image digest và artifact hash; không chứa private signing key.

### 6.3. Pin vendor và platform khi cần bitwise reproducibility

Hai JDK cùng major nhưng vendor/patch khác có thể khác compiler/tools behavior hoặc ZIP metadata. Khi cần so **từng byte**, kiểm vendor, build number, architecture, locale/timezone và môi trường native. Tuy nhiên **không mọi khác biệt JDK tạo khác output**; kết luận bằng rebuild/diff.

### 6.4. Android SDK không có một version tổng

Chọn compileSdk/targetSdk/minSdk theo Android DSL, nhưng CI còn cần platform SDK package, cmdline-tools và license acceptance, platform-tools, Build Tools/NDK/CMake nếu áp dụng. AGP có default Build Tools version phù hợp; chỉ chỉ định buildToolsVersion khi dự án cần và đã kiểm compatibility. Pin NDK bằng **ndkVersion** nếu có JNI/C++ modules; không bịa nhu cầu NDK cho Kotlin-only.

### 6.5. Kiểm build từ hai entry points

- IDE: Android Studio chọn Gradle JDK qua settings/GRADLE_LOCAL_JAVA_HOME.
- Terminal: ./gradlew sử dụng Gradle JVM theo config/JAVA_HOME/daemon settings.
- CI: toolchain/JDK cài theo image/action tương ứng.

Test project bằng cả **IDE sync** và **headless Gradle**. Nếu Gradle JDK khác, chuẩn hóa thay vì build ở laptop rồi chép APK sang CI.

## 7. settings.gradle.kts: nguồn plugin và dependency là input của build

Gradle thường lấy plugins/dependencies từ **Google Maven**, **Maven Central** và **Gradle Plugin Portal**. Repository order, identity, credentials, metadata, mirrors và content filters đều có thể ảnh hưởng resolution; CI trống có thể fail dù máy dev đã cache artifact.

### 7.1. Cấu hình minh họa

~~~kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(
        RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "FieldNotes"
include(":app", ":core:model", ":core:database",
        ":core:network", ":feature:notes")
~~~

Đây là **skeleton**, phải tồn tại module/folder tương ứng nếu đưa vào project. Một số dự án có included build plugins, private Maven và repository credentials riêng. **FAIL_ON_PROJECT_REPOS** giúp phát hiện module tự thêm repo khác, nhưng không tự phủ mọi plugin/script/classpath mechanism; review resolved sources và init scripts.

### 7.2. Không tải build logic từ URL tùy ý

Tránh dynamic apply-from URL hoặc script remote mỗi CI run. Global init scripts, plugin repositories hay lệnh tải rồi thực thi trực tiếp cũng là executable inputs cần quản lý. Chỉ dùng versioned/verified plugins từ nguồn duyệt, cache theo policy, không cấp CI secrets cho scripts từ PR chưa tin.

### 7.3. Repository allowlist và dependency confusion

Nếu dùng internal Maven cho proprietary AAR/JAR, cân nhắc **content filtering hoặc exclusive content rules** để internal namespace không thể resolve từ public repo. Sử dụng HTTPS và credentials từ secure CI store, không commit token trong settings.gradle.kts/gradle.properties.

### 7.4. Đừng phụ thuộc vào cache đã có

Gradle dependency cache có cơ chế gắn artifact với repository gốc; máy đã cache từ mirror A có thể chạy, CI trống có thể không tải được từ mirror B. **Fresh-user-home build** với approved repos mới chứng minh dependency có thể truy xuất; cần ghi cả **artifact source**, không chỉ coordinates.

### 7.5. Hai đường resolution

**pluginManagement.repositories** dành cho plugin resolution, còn **dependencyResolutionManagement.repositories** kiểm project dependencies. Lỗi AGP plugin không resolve không nhất thiết liên quan thư viện. Ghim plugin versions, direct/transitive versions và những source dùng cho từng nhóm.

## 8. Version Catalogs: tập trung version, chưa khóa dependency graph

Version catalogs (thường **gradle/libs.versions.toml**) đặt alias cho plugin và thư viện để modules dùng khai báo thống nhất.

### 8.1. TOML mẫu với placeholders có chủ đích

~~~toml
# gradle/libs.versions.toml
# Replace placeholders with approved EXACT released versions.
[versions]
agp = "PIN_AGP_VERSION"
kotlin = "PIN_KOTLIN_VERSION"
androidx-core = "PIN_ANDROIDX_CORE_VERSION"
room = "PIN_ROOM_VERSION"
work = "PIN_WORK_VERSION"

[libraries]
androidx-core-ktx = { module = "androidx.core:core-ktx", version.ref = "androidx-core" }
room-runtime = { module = "androidx.room:room-runtime", version.ref = "room" }
room-ktx = { module = "androidx.room:room-ktx", version.ref = "room" }
work-runtime = { module = "androidx.work:work-runtime-ktx", version.ref = "work" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
android-library = { id = "com.android.library", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
~~~

**Không build nguyên trạng bằng placeholders.** Thay bằng các versions **chính xác đã được kiểm tương thích**; không dùng latest.release, 1.+ hoặc Maven snapshots trong release pipeline.

### 8.2. Root plugins và app module

~~~kotlin
// Root build.gradle.kts
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.android.library) apply false
    alias(libs.plugins.kotlin.android) apply false
}
~~~

~~~kotlin
// app/build.gradle.kts, excerpt only
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
}
dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.work.runtime)
    implementation(libs.room.runtime)
    implementation(libs.room.ktx)
}
~~~

Version catalog accessors được Gradle generate từ TOML. Sau khi pin versions, build để kiểm đúng aliases. Các snippets **chưa là app hoàn chỉnh**, đặc biệt Room code generation cần KSP/KAPT và schema export theo toolchain. Không tuyên bố có thể copy hai đoạn này thành APK chạy được.

### 8.3. Direct vs transitive versions

Một alias pin direct dependency; các thư viện còn transitives và plugins có plugin dependencies. BOM/platform có thể điều khiển một nhóm versions nhưng không luôn khóa toàn bộ graph nếu metadata/repo thay đổi. Cần **dependency locks + verification metadata** và kiểm resolution của **đúng configuration/variant**.

### 8.4. Phủ mọi build logic liên quan

Kiểm **buildSrc, included builds, tests, annotation processors, benchmark modules, Gradle plugins và custom tasks**. Một SNAPSHOT bên ngoài TOML vẫn có thể thay nội dung. Dùng resolution reports và CI policy để chặn dynamic/changing modules ở release.

### 8.5. Upgrade như một thay đổi được review

Một PR nâng version nên đổi version catalog, lockfiles, verification metadata và toolchain manifest cùng nhau; kiểm changelog/AGP compatibility, Gradle deprecations, Room schema, WorkManager minSdk, lint/test/runtime. Không auto-upgrade mọi thư viện lên latest ở nhánh phát hành.

## 9. Dependency locking: khóa resolved versions cho cả direct và transitive

Một dependency declaration **implementation("com.example:library:1.2")** chưa thể hiện tất cả artifact mà app sẽ tải. Version constraints, BOM, transitive metadata, plugins, runtime/compile variants có thể khiến module version khác được chọn. **Gradle dependency locking** lưu phiên bản của các modules đã resolve cho những configurations được bật locking, và fail nếu kết quả ngoài phạm vi lock state.

### 9.1. Bật locking đúng phạm vi

~~~kotlin
// Module build.gradle.kts hoặc convention plugin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Cấu hình này khóa **project configurations có thể resolve** ở scope áp dụng; không mặc nhiên khóa buildscript classpath, included builds, source dependencies, toolchain downloads hoặc external tools. Có thể bật LockMode.STRICT theo chính sách để fail nếu cấu hình cần lock không có state; cần kiểm version plugin/Gradle và các configurations thật.

### 9.2. Sinh lock state là thao tác được kiểm soát

~~~bash
# Commands for a real Android project; NOT executed here.
./gradlew :app:dependencies --write-locks

# Run actual variant tasks to resolve additional configurations.
./gradlew :app:assembleDemoDebug --write-locks
./gradlew :app:bundleProductionRelease --write-locks
~~~

Lệnh đầu có thể resolve nhiều configurations nhưng **không giả nó phủ mọi variant/module** trong multi-project. Có thể chạy từng module/tác vụ liên quan hoặc task resolve-all được kiểm thử. Commit **gradle.lockfile** tại các project/scopes, review diff và verify release task thực.

### 9.3. Lockfile trông ra sao?

~~~text
# Illustrative only; actual file is Gradle-generated.
androidx.annotation:annotation:1.8.2=releaseCompileClasspath
com.example:stable-helper:2.3.1=releaseRuntimeClasspath
empty=testRuntimeClasspath
~~~

Không sao chép nội dung giả này thành lockfile thật: **names/configurations/versions phụ thuộc graph** và định dạng Gradle version. Không chỉnh lockfile thủ công nếu không hiểu Gradle semantics; để Gradle generate rồi review.

### 9.4. Lockfile không khóa artifact bytes

Nếu repository xuất lại file **cùng group:artifact:version** với bytes khác, resolved version vẫn đúng lockfile nhưng artifact đã thay. **Dependency verification** với SHA-256 và/hoặc PGP signatures bổ sung integrity/provenance. SNAPSHOT hoặc changing modules đặc biệt rủi ro: **lock version** không ngăn content đổi dưới cùng coordinate. Gradle docs cảnh báo không dùng dependency locking như biện pháp ổn định cho changing versions.

### 9.5. Lockfile cần thiết ở nhiều nơi

- App releaseCompileClasspath/runtimeClasspath.
- Debug/test/androidTest nếu CI cần tái lập tests.
- Room/KSP/KAPT annotation processor configurations.
- Included builds, buildSrc, convention plugins, buildscript classpaths nếu dùng.
- Variant-specific dependencies của demo/production và test fixtures.
- Native/dependency package managers ngoài Gradle nếu có.

Không thể áp một lockfile duy nhất cho mọi hệ sinh thái nếu mỗi subsystem có công cụ khác. Với CMake/CocoaPods/NPM trong đa nền tảng, chúng cần pin/verification riêng; bài tập trung Android Gradle.

### 9.6. Không regenerate lockfiles trong CI release

Pipeline vô tình chạy --write-locks mỗi lần có thể **chấp nhận graph mới** rồi vẫn xanh. Release CI phải **đọc/kiểm lockfiles đã commit và fail trên drift**. Chỉ branch upgrade sinh lock mới với review/approval.

## 10. Dependency verification: checksum, signatures và nguồn tin cậy

Gradle hỗ trợ **dependency verification metadata** để kiểm artifacts/plugins so với checksums hoặc signatures. File thường là **gradle/verification-metadata.xml**. Đây là phần phòng thủ supply-chain bên cạnh version locking.

### 10.1. Bootstrap có kiểm soát

~~~bash
# Illustrative authorized maintenance step.
./gradlew --write-verification-metadata sha256
~~~

Một phiên bản Gradle có thể hỗ trợ PGP cùng checksums, ví dụ **sha256,pgp**. **Chỉ sinh metadata khi dependency sources đã được tin tưởng**, sau đó review file: tự tạo checksums từ artifact bị thay rồi tin kết quả vẫn là trust-on-first-use và có thể hợp thức hóa malware. Không chạy bootstrap trong mỗi CI release build.

### 10.2. Lock và verify khác nhau

| Kiểm soát | Bảo vệ chính | Không bảo đảm |
|---|---|---|
| Version catalog exact versions | Direct dependency declarations rõ | Transitive graph cố định |
| Dependency locking | Resolved versions nhất quán theo configurations | Artifact bytes/cert cùng version |
| Verification SHA-256 | Artifact content không đổi so với metadata | Publisher là ai nếu metadata ban đầu sai |
| Verification PGP | Provenance khi ký/keys hợp lệ | Mọi publisher đều ký, không thay approval |
| TLS/repository auth | Secure transport/quyền truy cập | Dependency không chứa lỗ hổng |
| SBOM/vulnerability scanning | Inventory/exposure đã biết | Bitwise reproducibility hoặc zero-day-free |

### 10.3. Không dùng SHA-1/MD5 cho integrity guarantee mới

Gradle verification hỗ trợ nhiều hash types, nhưng MD5/SHA-1 có collision risks, **không phù hợp làm security integrity guarantee**. Chọn SHA-256/SHA-512 theo policy, signatures khi có và quản lý trust anchors.

### 10.4. Verification failure phải điều tra

1. Dừng build, **không auto-update metadata** trong CI failure.
2. Xác định group/artifact/version/repository và artifact hash.
3. Kiểm upstream release notice, repo compromise/mirror/proxy và local cache.
4. Nếu upgrade/republish được duyệt, regenerate trên máy trusted, review diff và security sign-off.
5. Chạy fresh build với verification enforced.
6. Nếu nghi bị tấn công, áp incident handling/credential protection.

### 10.5. Không log credentials khi debug repository

Repository auth lấy từ Gradle properties/environment credentials. Khi fail 401, không echo URL chứa token/query, Authorization header hoặc passwords vào CI logs. Scan secrets trong config, không để credentials trong artifact/report.

## 11. Tránh changing dependencies và repository drift

### 11.1. Dynamic/changing modules

~~~text
Avoid in release:
  com.example:core:1.+
  com.example:helper:latest.release
  com.example:client:2.0-SNAPSHOT
  git-branch=main
  custom plugin downloaded from "latest" URL

Prefer:
  com.example:core:1.4.3
  exact approved revision or immutable artifact
  reviewed dependency lock + verification checksum
~~~

Version chính xác **không đủ** nếu upstream thay nội dung cùng version; immutable repository policy và verification vẫn cần. Với Git dependencies, ghim commit content hash, không dùng branch/tag mutable mà không kiểm.

### 11.2. Build metadata và Maven repositories

Maven POM/Gradle module metadata có thể thay variant selection, capabilities, constraints. Nếu metadata cùng group/version thay, transitive graph có thể đổi. Lockfiles giúp phát hiện một số drift; verification bảo vệ artifact metadata khi được cấu hình. Cần kiểm actual resolved components của release variant.

### 11.3. Quy trình cho từng loại upgrade

| Lý do upgrade | Quy trình |
|---|---|
| Bản vá bảo mật critical | Emergency branch, version/lock/verify updates, risk review, release tests |
| AGP/Kotlin major upgrade | Compatibility matrix, warnings cleanup, Room/KSP checks |
| Android targetSdk mới | Behavior/permissions, Play policy, instrumented tests |
| AndroidX routine patch | Dependency diff, targeted tests, green release-like pipeline |
| Mirror URL đổi | Source integrity, checksum, repository identity, fresh machine |

### 11.4. Fail trên drift, không tự sửa bằng cách tắt bảo vệ

Môi trường release không tự xóa lock state, đổi plugin repo hay chấp nhận dependency verification failure. Nếu máy developer chạy do cache nhưng CI clean fail, đó là tín hiệu input/source policy chưa đúng; **đừng bỏ bước clean verification** để có build xanh.

### 11.5. Cảnh giác local AAR/JAR mutable

Một file app/libs/thirdparty.aar không có source/hash/license và bị thay trực tiếp trên máy phá tái lập. Nếu bắt buộc dùng binary nội bộ, pin bằng immutable registry/checksum, quản lý license/SBOM và kiểm fingerprint ở CI.

## 12. Variant identity: buildTypes, flavors, applicationId và tasks

FieldNotes có hai môi trường **demo** và **production**, hai build types **debug** và **release**. Với một flavor dimension và hai build types sẽ có **bốn variants** nếu không filter.

### 12.1. Variant matrix mẫu

| Variant | Application ID | Mục đích | Signing |
|---|---|---|---|
| demoDebug | com.example.fieldnotes.demo | Thử UI/offline bằng fixture | Debug test signing |
| demoRelease | com.example.fieldnotes.demo | Internal/staging qua optimization | Non-production key theo policy |
| productionDebug | com.example.fieldnotes | Dev kiểm integration production-like (cẩn trọng) | Debug only |
| productionRelease | com.example.fieldnotes | Phát hành | Release upload signing |

Không dùng production credentials trong demo variant. Tách applicationIdSuffix, backend config, API URLs, feature flags, signing config theo policy; kiểm productionDebug không kết nối dữ liệu khách thật khi chưa được phê duyệt.

### 12.2. Kotlin DSL minh họa

~~~kotlin
// app/build.gradle.kts, Android block excerpt.
android {
    namespace = "com.example.fieldnotes"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.fieldnotes"
        minSdk = 26
        targetSdk = 35
        versionCode = 120
        versionName = "1.2.0"
    }

    flavorDimensions += "environment"
    productFlavors {
        create("demo") {
            dimension = "environment"
            applicationIdSuffix = ".demo"
        }
        create("production") {
            dimension = "environment"
        }
    }
    buildTypes {
        getByName("debug") {
            isDebuggable = true
        }
        getByName("release") {
            isMinifyEnabled = true
        }
    }
}
~~~

Đây là **ví dụ snapshot DSL AGP 8.x-style**, không nên copy nguyên rồi coi đã chạy trên mọi version: cần kiểm AGP/Gradle, product requirements, SigningConfig, ProGuard/R8 files, SDK licenses và Play policy. Các giá trị compileSdk=35/targetSdk=35/minSdk=26 là **giả định ví dụ**, không khẳng định target API mới nhất mà Google Play yêu cầu vào thời điểm phát hành.

### 12.3. Tasks đúng variant

~~~bash
./gradlew :app:assembleDemoDebug
./gradlew :app:assembleDemoRelease
./gradlew :app:assembleProductionDebug
./gradlew :app:assembleProductionRelease
./gradlew :app:bundleProductionRelease
~~~

Task bundle tạo **AAB**, còn assemble thường tạo **APK** tùy output configuration. Release job chỉ upload file có expected filename/variant/path/type. Nếu CI lấy artifact bằng glob tổng quát có thể nhặt debug hoặc artifact cũ.

### 12.4. BuildConfig và endpoint config

Không hardcode secret trong BuildConfig, resource string hoặc manifest placeholder — APK/AAB có thể bị phân tích. API base URL là cấu hình công khai nhưng vẫn phải pin/test theo flavor; **server credentials không thuộc client**. Token theo người dùng do backend auth và secure store xử lý, không đưa vào Gradle scripts.

### 12.5. versionCode/versionName không tự lấy wall-clock

Có thể tăng versionCode theo release process, commit/tag hoặc CI release number được kiểm, nhưng không tự lấy giờ hiện tại làm versionCode khiến cùng commit rebuild ra số khác. Nếu versionCode sinh từ CI build number, ghi nó là **explicit input** và giữ cố định khi rebuild. Tránh System.currentTimeMillis trong versionName/buildConfig khi mục tiêu là reproducibility.

### 12.6. Debug và release artifacts không thể thay thế nhau

Debug và release có khác biệt về debuggable, minification, signing, resources, manifest, native symbols và code shrinking. **Unit tests debug PASS không tự chứng minh productionRelease an toàn**, và hash demoRelease không thể so trực tiếp với productionRelease.

## 13. Release signing, upload key và artifact identity

Android artifacts có **APK signing** hoặc **AAB signing** theo workflow. Với **Google Play App Signing**, **upload key** ký artifact để upload, còn **app signing key** do Google Play quản lý được dùng để ký APK phân phối. Keys/certificates, signing tool/format và packaging metadata có thể ảnh hưởng exact bytes.

### 13.1. Ba loại artifact cần phân biệt

| Artifact | Chức năng | So hash với |
|---|---|---|
| **Unsigned/intermediate APK** nếu workflow tạo | Kiểm package trước signing | Cùng loại/variant/inputs chưa ký |
| **Signed APK** | Cài đặt/phát hành trực tiếp | Signed APK cùng key/mode/tool |
| **Signed AAB** | Upload Play/bundletool | Cùng signed AAB với cùng config |
| **Split APK/APK set** từ Play/bundletool | Phân phối cho thiết bị | Cùng selection/toolchain, không so trực tiếp AAB |

**AAB SHA-256 không bằng hash của APK do Google Play tạo**; đó là hai loại file khác nhau. Không gọi đây là build drift. Release record nên giữ **hash upload AAB** và phân biệt với APK thực tế phân phối sau Play processing.

### 13.2. Không commit keystore hoặc passwords

Đưa release private key/keystore vào Git có thể khiến repository history chứa bí mật vĩnh viễn. Dùng CI secret store/KMS hoặc approved signing service, least privilege, audit, backup và rotation. **Không** in signing password, base64 keystore, private key file bytes hoặc secret environment variables vào logs.

### 13.3. Chỉ ký artifact được duyệt

1. Clean checkout commit đã review.
2. Build **productionRelease** bằng pinned toolchain và locks.
3. Pass test/lint/security gates.
4. Tạo candidate artifact, hash và record provenance.
5. Ký bằng identity được duyệt trong trusted release job.
6. Hash artifact sau signing, verify signature/certificate.
7. Upload **chính artifact đã kiểm**, không rebuild vô hình sau approval.

Nếu pipeline build lại trước signing, phải kiểm candidate identity/recorded equivalence theo release policy.

### 13.4. Signing phải tách khỏi untrusted PR

Không cấp release keys cho PR từ forks/untrusted contributors. Build PR Internet với release secrets là nguy cơ supply chain. Tách test-only jobs khỏi protected release jobs; hạn chế artifact/cache provenance mà untrusted jobs có thể ảnh hưởng.

### 13.5. Debug signing và production signing

Debug keystore có thể tự tạo trên từng máy, fingerprint khác. So signed debug APK từ laptop và CI có thể khác chỉ do signing. Để đo deterministic packaging, so artifact trước ký khi toolchain cho phép, hoặc dùng controlled test signing identity; **không phát tán release private key cho tester**.

## 14. Môi trường build: pin tool version vẫn chưa đủ

Build Gradle chạy trong OS/architecture, filesystem, shell, timezone, locale, user paths, network và caches. Không phải mọi yếu tố ảnh hưởng artifact, nhưng **yếu tố thực sự được đọc cần được nhận diện và kiểm soát**.

### 14.1. Sources of variability

| Nguồn | Lỗi | Cách kiểm soát |
|---|---|---|
| **Clock** | Đặt buildTime=now trong BuildConfig | Ghim timestamp có nguồn/loại bỏ |
| **Timezone/locale** | Format ngày/chuỗi trong generated assets | UTC + Locale.ROOT khi cần |
| **Absolute checkout path** | Nhúng home directory vào generated file | Relative path normalization |
| **File ordering** | Duyệt listFiles() không sort | Sort deterministic |
| **Environment variables** | Chọn endpoint bằng machine name | Explicit versioned input |
| **Git status** | Include dirty flag/branch name | Clean checkout, commit ID |
| **Line endings/encoding** | Windows CRLF vs Linux LF | UTF-8/LF policy |
| **Permissions/umask** | ZIP entry mode khác | Normalize file permissions |
| **Architecture** | Native compiler/linker output khác | Pin OS/arch/NDK |
| **Parallel scheduling** | Tasks write chung output | Task isolation/declared deps |
| **Network data** | Download remote JSON mỗi run | Immutable versioned resource |
| **Random numbers** | Sinh UUID trong resource | Deterministic seed/loại random |

### 14.2. Sạch mã nguồn trước release

Job release checkout exact commit, không dùng untracked local files hoặc outputs từ job trước. Nếu versionCode lấy từ Git commit count, phải ghi **commit + Git history/shallow-clone strategy**; shallow clone khác có thể trả số khác. Đừng đưa user name/branch vào final bytes khi không cần.

### 14.3. Tránh phụ thuộc máy dev

Plugin có thể tạo source chứa đường dẫn tuyệt đối của máy lập trình viên hoặc CI workspace, gây khác. Thay bằng relative paths, formatting ổn định và **Gradle task path sensitivity** phù hợp. Một số native debug info chứa paths; có thể cần compiler/linker remapping flags nếu muốn bitwise match.

### 14.4. CI image pin bằng digest khi cần

Tag ubuntu-latest hoặc jdk:17 có thể thay nội dung. Dùng immutable image digest và exact installed SDK/JDK versions nếu muốn tái lập mạnh. Nhưng pin image không thay snapshot/pin package repositories nếu Dockerfile còn tải bản mới nhất.

### 14.5. Không hardcode secrets để tái lập

Release keystore password không thuộc Git; ghi **secret identity/version** và signing input scope khi được phép. Reproducibility không biện minh lộ credentials. Khi muốn so signed bytes, dùng controlled signing environment.

## 15. Build outputs có dữ liệu không quyết định ở đâu?

Không chỉ APK/AAB; generated sources, manifest, resource table, DEX, mapping files, native libraries và archives phụ đều có thể khác. Dùng **layered diff**, không sửa bằng cách tắt mọi optimization.

### 15.1. Mẫu làm output thay đổi

~~~text
BAD generator:
  buildId = random UUID
  generatedAt = current wall clock
  hostName = current CI worker
  gitBranch = current checkout branch
  fileList = unsorted filesystem enumeration

SAFER:
  buildId = immutable approved release ID
  generatedAt = explicit reproducible timestamp, if needed
  commit = exact commit SHA
  fileList = paths sorted canonically
  inputs/outputs declared for Gradle task
~~~

**SOURCE_DATE_EPOCH** là convention có thể dùng cho timestamps khi tool hỗ trợ, nhưng **không phải mọi AGP/Kotlin/R8/NDK task tự đọc biến này**. Cần biết tasks nào chấp nhận và cách mapping input; đừng chỉ export biến rồi tuyên bố APK identical.

### 15.2. Các lớp có thể điều tra

1. **Source/generated source:** KSP/KAPT, Compose compiler, resource generators, BuildConfig.
2. **Java/Kotlin classes:** compiler/JDK flags, debug info, annotation processing.
3. **DEX:** D8/R8 versions, shrinker rules và optimizations.
4. **Resources:** AAPT2 output, manifest merging, resource IDs/ordering.
5. **Native libraries:** NDK/CMake/Clang, linker paths, ABI và compression.
6. **Container:** ZIP order, timestamps, file modes, algorithms.
7. **Signing:** key, schemes, certificate và signing block.
8. **Post-processing:** bundletool/Play transforms, zipalign, artifact uploader.

### 15.3. Định vị nguyên nhân thay vì xóa chứng cứ

Nếu chỉ ZIP timestamps khác, root cause khác với DEX instruction khác. Nếu DEX khác, không normalize ZIP rồi coi app giống. Nếu signed APK khác do key khác, không sửa source code để “hợp hash”. **Report tầng drift** và mức độ theo release policy.

### 15.4. Đừng xóa mã phiên bản

VersionCode/build ID phục vụ rollout, rollback, support. Để tái lập, **chọn release ID cố định làm explicit input**, không xóa version metadata khỏi app chỉ để hash giống. Quy tắc cần phục vụ phát hành có trách nhiệm.

## 16. Reproducible archives: Gradle JAR/ZIP chưa bảo đảm APK/AAB

Gradle archive tasks như **Jar, Zip, Tar** có options về **file order, timestamps và permissions**. Từ **Gradle 9.0**, Gradle docs nêu **AbstractArchiveTask** tạo archives reproducible theo mặc định: thứ tự file deterministic, timestamps và modes ổn định. Với các versions trước hoặc custom tasks, kiểm config.

### 16.1. Kotlin DSL cho archive tasks

~~~kotlin
// In a compatible Gradle build using AbstractArchiveTask.
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isReproducibleFileOrder = true
    isPreserveFileTimestamps = false
}
~~~

Các properties áp dụng cho **Gradle AbstractArchiveTask**, không mặc nhiên điều khiển mọi zip/packaging task do **AGP, bundletool hoặc native tool** thực hiện. Kiểm compatibility và tasks thực tế trước khi áp vào project.

### 16.2. Quyền tệp cũng có thể khác

Trên Gradle 9, default reproducible archives có file/directory modes ổn định. Với Gradle cũ hoặc custom copy/archive specs, permissions có thể mang mode filesystem vào output. Nếu cần executable scripts, cấu hình mode nhất quán thay vì tắt reproducibility. Xem [Gradle Working With Files](https://docs.gradle.org/current/userguide/working_with_files.html).

### 16.3. Không gắn mọi timestamp bằng giờ hiện tại

Artifact có build metadata giờ khác sẽ có SHA khác. Nếu business cần timestamp, chọn **giá trị được phép lặp lại** (approved release timestamp/commit date), truyền dưới dạng input cho task hỗ trợ; ZIP/TAR có giới hạn resolution/min timestamps riêng.

### 16.4. APK/AAB còn công cụ ngoài AbstractArchiveTask

AGP có packaging pipeline riêng, resource/DEX/build tools, signing; AAB không chỉ là một Gradle Zip task. **Gradle 9 archive-default không bảo đảm mọi Android release artifact trùng byte**. Chạy hai clean builds độc lập và so hash output cụ thể.

### 16.5. Không thay ZIP sau ký

Đổi timestamps, zip order hoặc zipalign sau khi APK đã ký có thể làm chữ ký vô hiệu. Kiểm signing/packaging order theo hướng dẫn Android; post-processing thuộc workflow chính thức rồi mới hash/verify. Nếu diff, thao tác trên **bản sao dùng để phân tích**, không sửa release artifact.

## 17. Code generation, Kotlin, Room và D8/R8

FieldNotes dùng **Room**, **Kotlin**, **Android resource processing** và có thể **KSP/KAPT**. Compiler và annotation processors tạo code từ source/schema, nên là một phần **build inputs**. Khi build drift, không chỉ xem app/build.gradle.kts.

### 17.1. Giữ versions của generator

- Kotlin Gradle plugin và Kotlin compiler phải là các versions được kiểm cùng AGP.
- KSP plugin, Room compiler hoặc KAPT phải tương thích Kotlin/AGP version thực.
- Compiler options, JVM target, Java source/target, language version và lint/shrinker rules phải được ghi lại.
- Cần tránh generators đọc **wall clock, filesystem order, untracked environment**.
- Nếu có protobuf/GraphQL/OpenAPI code generation, ghim **generator executable/schema/download origin**.

### 17.2. Schema Room là input có thể kiểm chứng

Room schema JSON exports phục vụ migration verification và test khi database có nhiều versions. Nếu export schemas trong source control, review thay đổi khi entities/DAO/indexes đổi. Không để schema outputs từ Room khác nhau chỉ vì path, timestamp hoặc annotation processor version chưa pin.

### 17.3. Khi compiler output không giống

Đầu tiên kiểm:
1. Đúng Kotlin/Java compiler/JDK và bytecode target.
2. Cùng source path namespace và generated source inputs.
3. Annotation processors/KSP versions, incremental state sạch.
4. Cùng Compose compiler integration và feature flags nếu dùng Compose.
5. Cùng R8/D8/AAPT2/AGP toolchain.
6. Cùng minify/proguard rules, resource shrinker options.
7. Compiler/plugin bug đã được ghi nhận trong release notes.

Không “sửa” bằng việc tắt minification trong production nếu nó cần vì size/security/behavior; đánh giá reproducibility có kiểm soát rồi chọn fix có test.

### 17.4. Các nguồn khác biệt hợp lệ

Một build debug có debug information nhiều hơn release; các ABI splits có native binaries khác. Ký release với key khác sẽ tạo hash khác. Đó là **khác input/artifact identity**, không nhất thiết nondeterministic compiler. Chỉ so đúng variant, ABI, signing và toolchain.

### 17.5. Pipeline trung gian và incremental output

Generated sources có thể tồn tại từ lần build trước. Một tác vụ không dọn output cũ có thể để stale code trong build; chạy clean build trên runner sạch để phát hiện. Nếu clean build đúng nhưng incremental build sai, đó là **incrementality correctness bug**, cần kiểm source/output declarations và cleanup.

## 18. Custom Gradle tasks: khai báo inputs/outputs, không đọc trạng thái ẩn

Một custom task sẽ khó tái lập nếu lấy current time, home path hoặc HTTP response trong task action mà không khai input; Gradle build cache có thể reuse output không đúng. Sử dụng **Gradle Provider API và task properties** để task framework nhận diện inputs, outputs và up-to-date/cache checks.

### 18.1. Task an toàn minh họa

~~~kotlin
// Illustrative build-logic Kotlin file; requires Gradle APIs.
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class StableReleaseMetadataTask : DefaultTask() {
    @get:Input
    abstract val releaseId: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(
            "releaseId=" + releaseId.get() + "\n",
            Charsets.UTF_8
        )
    }
}
~~~

Task output phụ thuộc **duy nhất giá trị releaseId được khai báo**, định dạng/encoding ổn định. Trong dự án thật còn phải đăng ký task, wire Provider từ approved input, liên kết generated output với Android source/packaging theo AGP API chính thức, kiểm Task Cacheability, test execution và configuration-cache compatibility. **Code này không đủ tự build Android app**.

### 18.2. Các Gradle annotations khác

| Loại input/output | API/annotation gợi ý | Mục đích |
|---|---|---|
| String/number/enum | **@Input** Property | Fingerprint giá trị |
| Input file | **@InputFile** RegularFileProperty | Track contents/path handling |
| Input directory | **@InputDirectory**, PathSensitivity phù hợp | Normalize đường dẫn |
| Multiple files | **@InputFiles** FileCollection | Track collection/file content |
| Output file | **@OutputFile** RegularFileProperty | Up-to-date/cache |
| Output directory | **@OutputDirectory** DirectoryProperty | Cleanup/cache artifact |
| Optional input | **@Optional** với @Input... đúng | Phân biệt missing/empty |
| Internal state không ảnh hưởng output | **@Internal** nếu thật sự không là input | Không lạm dụng để ẩn input |

Với filesystem inputs, chọn **@PathSensitive(PathSensitivity.RELATIVE)** hoặc NONE tùy semantics. Không dùng ABSOLUTE khi muốn cache portable và output không phụ thuộc absolute path. Không khai @Internal cho một file thực sự ảnh hưởng bytes.

### 18.3. Không đọc external state ngoài tầm fingerprint

Một task đọc System.getenv("BUILD_NUMBER") trong action mà không khai nó là @Input có thể tạo output mới khi cache vẫn HIT cho input cũ. Đúng hơn cung cấp giá trị qua **providers.environmentVariable** và property được Gradle track; nếu value ảnh hưởng APK bytes, đó là **reproducibility input** và cần giữ cố định khi rebuild.

### 18.4. Phụ thuộc task bằng Provider, không bằng thứ tự tình cờ

Một custom generator viết file rồi compiler đọc phải có dependency/Provider wiring đúng, không dựa vào Gradle chạy tasks theo thứ tự tên hoặc filesystem existence. Tránh hai tasks ghi chung output directory và cùng file; parallel builds có thể race, tạo nondeterministic results.

### 18.5. Test task trước khi cache

Chạy task từ clean state, thay từng input và kiểm output đổi theo expected; chạy lần hai kiểm up-to-date/cache; thay **untracked input giả định** để phát hiện contract sai. Bằng chứng một cache HIT tự nó **không chứng minh input tracking đúng**.

## 19. Incremental Build, Build Cache và Configuration Cache

### 19.1. Ba cơ chế khác nhau

| Cơ chế | Lưu/tránh gì | Điểm rủi ro |
|---|---|---|
| **Incremental/up-to-date** | Bỏ qua tác vụ khi inputs/outputs không đổi | Declared inputs thiếu, stale output |
| **Build Cache** | Tái sử dụng task output từ key inputs+implementation | Cache poisoning, undeclared inputs |
| **Configuration Cache** | Tái sử dụng task graph/config state | Plugin/config logic không tương thích, stale state |
| **Dependency Cache** | Lưu module metadata/artifact đã tải | Repository drift/mutable content |
| **Android Studio IDE cache** | Indexing/sync/UI state | Không thay release verification |

Bật cache để tăng tốc nhưng **giữ một đường rebuild without cache** cho release verification. Build Cache không thể tự biến artifact có signing input khác thành bytes giống nhau.

### 19.2. gradle.properties mẫu

~~~properties
# Project-level safe defaults; adjust with benchmarks.
org.gradle.caching=true
org.gradle.parallel=true
org.gradle.configuration-cache=true
org.gradle.configuration-cache.problems=fail
org.gradle.jvmargs=-Xmx4g -Dfile.encoding=UTF-8
android.useAndroidX=true
~~~

Các settings chỉ là ví dụ, cần kiểm Gradle/AGP/Kotlin/processor compatibility và bộ nhớ runner. **Configuration Cache có thể gặp plugins chưa hỗ trợ**; không đặt problems=warn vĩnh viễn để “sửa CI xanh”. Gradle documentation khuyên xử lý nguồn không tương thích thay vì phớt lờ problems. Xem [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html).

### 19.3. Không để secrets trong cache công khai

Configuration Cache có thể lưu cấu hình/giá trị nhạy cảm và nhiều caches chứa compiled outputs; không cache public Gradle user home hoặc configuration cache của protected release job theo cách untrusted PR có thể đọc. Phân tách **trust domains** và kiểm cache upload/download permissions. Không dùng remote cache write từ forked PR.

### 19.4. Remote build cache và độ tin cậy

Remote cache có lợi cho monorepo/CI nhưng có rủi ro cache poisoning nếu actor không đáng tin push output cho task key. Chỉ trusted CI có quyền push, đọc từ các vùng được kiểm/isolated, theo dõi unexpected cache hits và **định kỳ clean rebuild** không cache để xác nhận.

### 19.5. Cách tắt cache trong bước xác minh

~~~bash
./gradlew \
  --no-build-cache \
  --no-configuration-cache \
  --rerun-tasks \
  :app:bundleProductionRelease
~~~

Đây là lệnh **shell Linux/macOS** minh họa trên môi trường dự án đã chuẩn bị. Với Windows PowerShell, dùng một dòng hoặc cú pháp xuống dòng của PowerShell; không copy dấu backslash line-continuation của Bash. **--rerun-tasks** buộc nhiều tasks chạy lại; **--no-build-cache** ngăn reuse Build Cache; **--no-configuration-cache** tránh reuse configuration state. Tuy nhiên lệnh này **không xóa dependency cache, remote repositories, toolchains, Gradle daemon hoặc installed SDK**; để kiểm độc lập mạnh phải dùng runner sạch và manifest đúng.

### 19.6. Configuration Cache khác build reproducibility

Một build với Configuration Cache HIT có thể tạo output đúng hoặc sai tùy build logic; một build Cache MISS cũng có thể deterministic. Compatibility của configuration cache liên quan **đúng khai báo inputs và serializable task state**, nhưng không đồng nghĩa cryptographically reproducible.

## 20. Thiết kế CI pipeline nhất quán từ PR tới release

Một pipeline tốt không phải chỉ chạy assembleRelease. Nó định nghĩa **trust boundary**, exact toolchain, tasks và expected artifacts; ghi evidence để một người khác có thể rebuild và kiểm.

### 20.1. Luồng đề xuất

~~~mermaid
flowchart TD
    PR["Pull request / exact commit"] --> VERIFY["Wrapper and dependency verification"]
    VERIFY --> UNIT["Compile + unit tests + lint"]
    UNIT --> INT["Instrumented tests / device matrix"]
    INT --> REC["Release-like build (no secrets)"]
    REC --> GATE{"Quality + security gates PASS?"}
    GATE -- "No" --> FAIL["Block with evidence"]
    GATE -- "Yes" --> PROT["Protected release job"]
    PROT --> SIGN["Controlled signing"]
    SIGN --> HASH["SHA-256 + provenance"]
    HASH --> STORE["Immutable artifact registry"]
    STORE --> PUBLISH["Approved rollout / Play upload"]
~~~

### 20.2. PR jobs không có production signing keys

PR từ forks hoặc chưa được review vẫn có thể chạy tests trên **ephemeral runners, fake credentials và cache read isolation**. Protected release job chỉ chạy từ approved branch/tag/commit với approvals. Không tải/cache artifacts từ PR không tin rồi dùng làm release mà không kiểm provenance/integrity.

### 20.3. Các bước tối thiểu của job

1. Checkout đúng **commit SHA**, không tự đổi latest branch.
2. Xác minh wrapper JAR và Gradle distribution checksum.
3. Provision exact JDK vendor/version, Android SDK/platform/Build Tools/NDK nếu cần.
4. Đảm bảo accepted SDK licenses và sandbox/network policy.
5. Resolve plugins/dependencies với lockfiles + verification.
6. Chạy compile, unit tests, lint, static/security checks.
7. Chạy device/instrumentation tests theo risk profile.
8. Tạo release-like AAB/APK bằng **exact task path/variant**.
9. Kiểm manifest/permissions/versionCode/applicationId và artifact type.
10. Hash artifact, ghi dependency/toolchain provenance và lưu report.
11. Trong protected job ký/upload **artifact đã duyệt**.
12. Lưu artifact registry có access control/retention, không chỉ CI ephemeral logs.

### 20.4. CI config không biến thành nguồn version mới

Pin GitHub Actions/CI plugins theo immutable SHA/digest khi chính sách yêu cầu; pin runner images và JDK/SDK packages. Không dùng một action version tag có thể move mà vẫn tuyên bố hermetic. Không tự chạy apt install latest hoặc download SDK nightly trong protected release job.

### 20.5. Tách test evidence với release artifact

JUnit XML/lint reports/mapping files/logs có thể cần retention khác AAB. Không upload CI console chứa secrets hoặc máy test chứa data khách thật. Mapping files của R8 có thể có giá trị để giải mã crash reports, nên quản lý đúng **build identity và access control**; không bỏ chúng nếu workflow cần.

### 20.6. Dự án Android có offline-first feature

Release gates FieldNotes không dừng ở Gradle compile:
- Room migration tests và offline DB persistence;
- WorkManager retry/idempotency;
- permissions/camera/attachment imports;
- background task restrictions;
- account/tenant isolation;
- UI accessibility và device compatibility.

**Build reproducibility là thuộc tính của pipeline**, còn feature correctness cần tests riêng. Một artifact hash đúng vẫn có thể chứa business bug.

## 21. Xác minh rebuild bằng hai môi trường độc lập

Một bước xác minh mạnh cho **productionRelease** là chạy **hai clean builds độc lập từ cùng commit và input manifest**, trên runners đã được kiểm soát, rồi so artifact hashes và nội dung khi cần.

### 21.1. Định nghĩa phép thử

~~~text
Build A:
  source commit = C
  task = :app:bundleProductionRelease
  Gradle/AGP/Kotlin/JDK/SDK = pinned manifest M
  resolved dependencies = lock L, verification V
  versionCode = 120
  artifact type = signed AAB or pre-signing AAB
  output = artifact-A.aab

Build B:
  same C, same task, same M/L/V/versionCode
  fresh independent workspace and Gradle user home
  same signing mode/input identity
  output = artifact-B.aab

Compare:
  SHA-256(A) == SHA-256(B) ?
~~~

Nếu mọi inputs có thể đối chiếu và hashes bằng nhau, đã chứng minh **hai artifacts cụ thể trùng bytes**. Không tuyên bố mọi build trong tương lai chắc chắn trùng hoặc không có code độc hại. Nếu hash khác, chưa biết nguyên nhân — cần layered diff.

### 21.2. Hash phải tính trên file đúng

~~~bash
# Linux example: use the exact release artifact path.
sha256sum artifact-A.aab
sha256sum artifact-B.aab

# Or use platform-specific tools on Windows:
# Get-FileHash -LiteralPath <path> -Algorithm SHA256
~~~

Đây là ví dụ lệnh dùng cho một job thực, **không chạy trong lúc soạn bài**. CI phải tìm artifact theo expected build output/variant, kiểm file tồn tại, nonzero size, parser hợp lệ, certificate/manifest đúng; không hash một file giả 0 byte hay debug artifact do glob nhặt nhầm.

### 21.3. Hash equality và artifact provenance là hai câu hỏi khác

- **Hash equality:** bytes A và B giống nhau.
- **Input provenance:** source commit, builder identity, toolchain, dependencies/signing đúng nguồn được phê duyệt.
- **Security:** dependencies không bị compromise, secrets không lộ, code đã được review.
- **Functional QA:** app có chạy/offline/workflow đúng không.

Một attacker có thể cấp hai lần cùng artifact độc hại và hashes vẫn giống. Cần provenance và security controls riêng.

### 21.4. Khi SHA-256 khác, đừng kết luận code khác ngay

Quy trình triage:
1. Confirm input manifest, commit, artifact variant/type, versionCode và signing mode.
2. Confirm toolchain, dependency resolutions, installed SDK, CI image và environment.
3. Compare file sizes, ZIP entry names/ordering/timestamps/permissions.
4. Compare AndroidManifest, resources and code DEX/NATIVE layers.
5. Compare signing blocks/certificates, compression/alignment và AAB bundle metadata.
6. Identify earliest pipeline layer where bytes diverge.
7. Reproduce in isolated environment with caches disabled.
8. Fix root cause, run again, document remaining unavoidable differences.

Nếu chỉ metadata ký khác, có thể đánh giá **equivalent unsigned content**; nhưng tuyệt đối không báo **signed bytes equal** nếu hash signed artifact khác.

### 21.5. Diff scripts không được sửa bản phát hành

Để phân tích ZIP/AAB, trích contents vào **thư mục kiểm thử riêng**, xử lý zip bombs, symlinks và metadata an toàn. Không unzipping artifact không tin vào path có dữ liệu khác; không sửa trực tiếp file có SHA đã được duyệt rồi upload bản mới.

### 21.6. Phân tích các class khác biệt

| Dấu hiệu | Nguyên nhân có thể | Kiểm tiếp |
|---|---|---|
| Cùng entries, ZIP timestamps khác | Packaging/archiver | Archive task vs AGP packager |
| DEX khác, sources giống | Compiler/R8/toolchain hoặc input ẩn | JDK/Kotlin/AGP/options, generated code |
| Manifest versionCode khác | Release ID/CI env | Explicit version input |
| Native .so khác | NDK/CMake/OS architecture/path | Native compiler/linker pinning |
| Only signing block khác | Key/scheme/timestamp/tool | Signing identity and deterministic support |
| Resource IDs/assets khác | Generator/order/AAPT2 | Input ordering/resources versions |
| Một file build-info khác | Current time/host/path | Task input contract |
| Dependencies graph khác | Lock/source/repo | Lockfiles+verification/repository metadata |

### 21.7. Định nghĩa policy chấp nhận khác biệt

Một đội có thể chấp nhận **functional equivalence** trong vài pipeline chưa deterministic hoàn toàn, nhưng phải ghi chính xác **phạm vi và lý do**. Nếu policy đã yêu cầu bitwise reproducible release, khác SHA là **BLOCK** cho tới khi xử lý/được phê duyệt ngoại lệ theo governance. Không đổi định nghĩa đạt để pipeline xanh.

## 22. Provenance, SBOM và supply-chain evidence

Tái lập đầu ra có ích nhưng còn câu hỏi **ai build, từ source nào, với toolchain nào, artifact đi đâu**. Tạo một **release manifest/provenance record** gắn source/inputs/output.

### 22.1. Thông tin provenance tối thiểu

~~~yaml
provenanceExample:
  project: "FieldNotes Android"
  sourceRepository: "APPROVED_REPOSITORY_ID"
  sourceCommit: "COMMIT_SHA_PLACEHOLDER"
  sourceTreeClean: true
  requestedTask: ":app:bundleProductionRelease"
  variant: "productionRelease"
  gradleDistribution: "PINNED_VERSION"
  androidGradlePlugin: "PINNED_VERSION"
  kotlinCompiler: "PINNED_VERSION"
  jdkVendorAndBuild: "PINNED_ID"
  androidSdkPackages: "PINNED_SET"
  dependencyLocksHash: "SHA256_OF_COMMITTED_LOCKFILES"
  verificationMetadataHash: "SHA256_OF_REVIEWED_METADATA"
  builderIdentity: "TRUSTED_CI_RUNNER_ID"
  signingIdentity: "APPROVED_CERT_ALIAS"
  artifactType: "AAB"
  artifactSha256: "SHA256_OF_FINAL_ARTIFACT"
  testResults: "LINKS_TO_VERIFIED_REPORTS"
~~~

Đây là **template**; values placeholders, không có hashes thật. Đừng đưa signing password, tokens, unredacted user paths hoặc private PII vào provenance. Hash của **artifact sau signing** phải được tính trên file phát hành cuối.

### 22.2. Software Bill of Materials

**SBOM** liệt kê packages/components/versions/licensing/dependencies theo định dạng chuẩn như **CycloneDX hoặc SPDX**, hỗ trợ vulnerability management và incident response. Nó không nhất thiết chứa mọi plugin/build tool hoặc native library nếu cấu hình exporter chưa phủ. Cần xác minh coverage thật; **SBOM không chứng minh artifact bitwise reproducible**.

### 22.3. SLSA và build attestations

Các hướng dẫn **SLSA provenance** nhấn mạnh builder identity, source/materials, build invocation và tamper-resistant evidence. Có thể dùng attestation framework phù hợp với CI/artifact registry, nhưng **ký một provenance statement không tự chứng minh source hoặc dependencies sạch**. Trust root, builder isolation và access control vẫn quan trọng.

### 22.4. Artifact registry và retention

Lưu signed AAB/APK final, R8 mapping/symbols theo policy, tests, manifest/provenance, SBOM và hashes trong kho có access control/immutability/retention. Một CI action có thể bị xóa logs sau vài ngày; nếu chỉ lưu URL tạm, không thể audit release sau này.

### 22.5. Không truyền artifacts qua email/chat thiếu kiểm

Không copy một AAB từ laptop dev lên website khi chưa xác minh nó là artifact từ approved commit. Ưu tiên protected pipeline, integrity-checked artifact storage và **four-eyes approval** cho production rollout. Signing key là capability nhạy cảm, không phát tán cùng artifact.

### 22.6. Phân biệt hash từ các lớp

- Hash source tree/commit là identity của Git inputs.
- Hash lockfiles và verification metadata ghi identity của resolved input policy.
- Hash unsigned candidate nếu có phục vụ kiểm packaging trước signing.
- Hash final signed AAB là identity của file upload.
- Hash Play-generated APK (nếu được thu) thuộc tầng phân phối khác.

Không tráo hai loại hash vào cùng trường “APK hash”.

## 23. Android-specific release checks trước khi upload

### 23.1. Kiểm manifest, SDK và package identity

Trước phát hành, đối chiếu:
- applicationId/package name đúng production;
- versionCode tăng theo release rules;
- minSdk/targetSdk/compileSdk phù hợp policy và tested device matrix;
- debug flag, debuggable, test-only manifest entries, exported components;
- permission declarations, Android 12+ requirements và backup policy;
- cleartext traffic/network security config;
- deep links/App Links domain associations;
- feature-specific foreground services/background/notification restrictions.

Một build reproducible nhưng có manifest sai vẫn phải bị chặn.

### 23.2. R8/resource shrinker và mapping

Release minification có thể thay stack traces và reflection behavior. Giữ rules/AGP/R8 version, mapping files đúng artifact, upload mapping tới crash tooling theo policy. Nếu code generation khác hoặc rules sai có thể gây crash chỉ ở release. Test **release-like variant** với offline Room, WorkManager, serialization, dynamic features và deep links.

### 23.3. AAB và Play-generated APKs

AAB là định dạng upload; khi phát qua Play, bundletool/Play tạo tối ưu APK splits cho device. Nếu muốn kiểm install behavior, test **APK được tạo từ AAB bằng bundletool version/config có kiểm** trên các ABI, density, language, SDK combinations; không tự suy mọi split APK sẽ có hash giống AAB.

### 23.4. Android signing verification

Kiểm certificate/signature theo **apksigner/jarsigner** hoặc Android build tools phù hợp từng định dạng và signing scheme. Không tự assume signing AAB và APK có cùng cơ chế. Sau ký, không mutate artifact; verify upload checksum và record. Nếu rotate upload key, ghi rõ identity/version thay đổi để tránh coi signed byte drift là compiler regression.

### 23.5. Đặt điều kiện GO rõ

**Không publish** nếu còn:
- dependencies verification failure;
- wrapper integrity mismatch;
- unapproved source/toolchain/versionCode;
- release artifact khác variant/path dự kiến;
- signing key sai hoặc secrets exposed;
- P0 security/data loss/tenant isolation bug;
- mandatory tests NOT_RUN/BLOCKED chưa có policy disposition;
- artifact hash/provenance không thể truy xuất.

### 23.6. Multiplatform boundary

Nếu app có iOS counterpart, iOS dùng **Xcode/Swift/Apple signing/IPA** với cơ chế khác. Cần một release manifest tổng thể ghi **cả hai platform independently**; Gradle lockfile Android không giúp tái lập Xcode archive. Với shared Kotlin Multiplatform code, có thể reuse Kotlin dependencies/build logic nhưng **Apple toolchain/SDK/signing** vẫn là input riêng.

## 24. Troubleshooting khi build “chỉ chạy trên máy tôi”

### 24.1. Quy trình gỡ lỗi có trật tự

1. Ghi exact commit, task, Gradle Wrapper/AGP/Kotlin/JDK/SDK versions.
2. So config IDE vs terminal vs CI, nhất là Gradle JDK và env variables.
3. Xác minh repo availability, dependency locks, checksums, certificates.
4. Xem failure ở **initialization, configuration, resolution, compile, package, signing hay publishing**.
5. Chạy clean isolated build không cache để phân biệt stale intermediate.
6. Nếu chỉ fail trong CI, so file paths, locale, permissions, network/proxy và runner image.
7. Nếu output hash khác nhưng build PASS, kiểm layer diff như mục 21.
8. Tạo regression test cho root cause, review dependency/tool upgrade.
9. Không đổi mọi version cùng lúc để thử may rủi.
10. Cập nhật toolchain manifest/CI onboarding sau fix.

### 24.2. Triệu chứng và hướng tìm

| Triệu chứng | Chẩn đoán trước | Không làm |
|---|---|---|
| AGP requires different JDK | Gradle JVM/JAVA_HOME/IDE Gradle JDK | Hạ bảo mật/bỏ toolchain pin |
| Plugin not found | pluginManagement repositories/versions | Tải plugin JAR lạ |
| Dependency verification failed | Checksum/source drift | Auto-write metadata trong CI |
| Lock mismatch | Transitive graph/version catalog/BOM | Xóa lockfiles để chạy |
| Only IDE passes | Embedded JDK/local.properties/init scripts | Phát hành APK từ IDE thủ công |
| Only cache build passes | Missing generated task inputs/stale outputs | Bật cache mãi để che lỗi |
| Clean builds pass but hashes differ | Clock/path/ZIP/DEX/signing | Coi CI xanh là reproducible |
| Native library differs | NDK/CMake/host arch/link flags | Xóa .so khỏi release để trùng |
| Wrong APK uploaded | Variant glob/path/stale artifact | Upload file đầu tiên tìm thấy |
| Signing fails | Protected secret injection/key alias | In password vào logs |
| Offline build fails | Dependencies chưa cached | Kết luận lockfile vô dụng |
| Play rejects AAB | VersionCode/signing/target SDK/policy | Rebuild không có provenance |

### 24.3. Gradle offline mode không bằng reproducibility

**--offline** bảo Gradle không truy cập network để resolve modules. Nếu artifact chưa có trong cache, build có thể fail dù tất cả versions được pin. Nếu cache có artifact đã được tải từ nguồn sai và verification không đủ, offline build vẫn cần kiểm. **Fresh online verified resolution + immutable cache** khác với “cứ bật offline là hermetic”.

### 24.4. Rebuild không cache không cần xóa mọi thư mục bằng tay

Trên CI sandbox có quyền, tạo fresh workspace/user home hoặc dùng clean run với flags cần thiết. Đừng dùng lệnh xóa recursive ở parent workspace không được xác minh. Quản lý caches bằng CI retention/invalidation, không bảo tester xóa cả Gradle user home của họ để thử vận may.

### 24.5. Ghi Expected/Observed thay vì dự đoán

Một build script trông chính xác không chứng minh AGP/Gradle matrix thực sự hợp lệ; một số lỗi chỉ xuất hiện ở task bundleRelease, Linux runner hoặc release signing. Report **chưa chạy là NOT_RUN**; một build pass ở Android Studio không tự là PASS ở protected CI.

## 25. Ma trận 60 ca kiểm thử build có thể tái lập

Các ca dưới đây là **test plan**, không phải kết quả build đã chạy. Mỗi case cần record **commit, Gradle/AGP/Kotlin/JDK/SDK versions, selected task/variant, runner, lock/verification state, Expected, Observed, evidence và PASS/FAIL/BLOCKED/NOT_RUN**. Những ca có thử dependency mismatch dùng **fixture giả và repo thử nghiệm**, không phá kho production hoặc tải malware thật.

### 25.1. Gradle/toolchain/dependency — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **G01** | ./gradlew dùng distribution pinned | Gradle version khớp toolchain manifest |
| **G02** | Wrapper JAR bị thay trong test fixture | CI integrity validation FAIL |
| **G03** | distributionSha256Sum sai khi download mới | Wrapper từ chối distribution |
| **G04** | CI dùng JDK thấp hơn AGP requirement | Fail rõ ở toolchain gate, không tự hạ AGP |
| **G05** | Android Studio dùng JDK khác terminal | Phát hiện, chuẩn hóa hoặc ghi scope |
| **G06** | JDK vendor/build patch khác khi bitwise test | Build input manifest khác, không gọi same-input |
| **G07** | compileSdk platform thiếu trong runner | Job fail provisioning, không lấy SDK khác ngầm |
| **G08** | projectRepo được thêm trái FAIL_ON_PROJECT_REPOS | Config fail hoặc policy report |
| **G09** | Plugin version khác catalog/approved list | CI policy fail |
| **G10** | Direct dependency dùng 1.+ | Release policy reject dynamic version |
| **G11** | Transitive graph drift khỏi gradle.lockfile | Locking FAIL |
| **G12** | SNAPSHOT cùng version nhưng bytes đổi | Verification FAIL; không tin lock đơn |
| **G13** | Verification SHA-256 mismatch cho AAR | Build block, không auto regenerate metadata |
| **G14** | Trường hợp metadata bootstrap từ repo chưa duyệt | Security review block |
| **G15** | KSP/Room compiler version không tương thích Kotlin | CI compile fail trước release |
| **G16** | Included build/plugin dependency chưa được pin | Coverage gap được phát hiện |
| **G17** | NDK version khác với native module | Build input drift được ghi, test binary hash |
| **G18** | CI mirror chỉ có dependency khác máy dev | Fresh build phát hiện, không dựa cache |
| **G19** | Version catalog đổi nhưng lockfile chưa update | CI fail hoặc reviewed drift |
| **G20** | Cùng commit dùng đúng complete toolchain/locks | Dependency graph consistent trong scope |

### 25.2. CI/cache/supply-chain — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **C01** | PR fork yêu cầu release keystore | Không có secrets, không ký production |
| **C02** | CI image tag trôi nhưng digest chưa pin | Reproducibility policy đánh coverage gap |
| **C03** | Build trên fresh workspace/user home | Resolve verified inputs, không cần state ẩn |
| **C04** | Config Cache HIT vs MISS | Kết quả đúng, không dựa untracked state |
| **C05** | Build Cache HIT vs no-cache clean run | Outputs đúng theo hợp đồng, không false success |
| **C06** | Custom task đọc clock không khai input | Repro test phát hiện nondeterminism |
| **C07** | Custom task đọc env nhưng không @Input | Cache correctness test FAIL |
| **C08** | Hai tasks ghi chung output dir song song | CI phát hiện race, buộc tách outputs |
| **C09** | Remote cache nhận PUSH từ PR chưa tin | Access control block, không cache poisoning |
| **C10** | Cache có secret trong config/log | CI privacy/security gate FAIL |
| **C11** | Repo credential lộ trong Gradle error logs | Fail secret scanner, quarantine logs |
| **C12** | --offline trên cache trống | Expected dependency resolution FAIL |
| **C13** | CI regenerate --write-locks trước release | Policy reject, không cho graph drift |
| **C14** | Dependency verification metadata tự regenerate khi mismatch | Security gate reject |
| **C15** | Untrusted build script tải URL mutable rồi chạy | Policy block external executable input |
| **C16** | Test report bị thiếu dù Gradle task PASS | CI evidence gate BLOCKED |
| **C17** | Android instrumented tests NOT_RUN | Không đánh full release QA PASS |
| **C18** | Secret injected only in protected signing job | Secret scope/approval đúng, không log |
| **C19** | Artifact registry nhận debug APK thay AAB | Reject artifact path/type/variant |
| **C20** | Final signed AAB hash khác manifest ghi nhận | Block publishing, điều tra |

### 25.3. Rebuild/artifact/release — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **R01** | Cùng commit, same inputs, two clean AABs | Hash equal nếu pipeline đạt bitwise claim |
| **R02** | Build A vs B versionCode khác | Input mismatch, không kết luận compiler drift |
| **R03** | BuildConfig chứa current timestamp | Hash drift được phát hiện |
| **R04** | Generated resource chứa absolute checkout path | Rebuild diff chỉ đúng source, fail bitwise |
| **R05** | File order random trong custom archive Gradle cũ | Repro test fail; fix archive options |
| **R06** | Gradle 9 ArchiveTask defaults vs AGP packaging | Test tách scope; không giả APK đã reproducible |
| **R07** | ZIP timestamps khác, DEX/resources giống | Report metadata drift, chưa gọi SHA equal |
| **R08** | DEX khác do compiler/R8 version khác | Manifest/toolchain mismatch được phát hiện |
| **R09** | Native .so khác do NDK arch/path | Phân tích binary + toolchain |
| **R10** | Signed debug APK keys khác | Không so với production signed artifact |
| **R11** | Same unsigned content, ký bằng cert khác | Signed hash khác, signing identity rõ |
| **R12** | So AAB với Play-generated APK | Reject cross-type hash equality claim |
| **R13** | Hash file 0 B/stale output từ glob | Artifact validator reject |
| **R14** | DemoRelease nhầm ProductionRelease trong upload | CI variant gate FAIL |
| **R15** | R8 mapping missing khi crash reports cần mapping | Release evidence gate block/review |
| **R16** | App manifest exported permission sai | Release security test FAIL dù artifact reproducible |
| **R17** | Room migration offline không giữ dữ liệu | Business P0 NO-GO |
| **R18** | WorkManager retry duplicate business mutation | Business test FAIL, không bù bằng build hash |
| **R19** | Provenance/SBOM thiếu dependency scope | Report gap, không tuyên bố full coverage |
| **R20** | Mọi approved gates PASS, artifact hash/provenance verified | GO chỉ sau release authorization |

**Tổng 60 cases:** G01–G20, C01–C20 và R01–R20. Không gọi một build PASSED toàn bộ chỉ vì test G01/G20 chạy xanh; từng case có scope riêng. Trường hợp expected hash equal ở R01 là **điều kiện cần kiểm**, không phải phát biểu mọi pipeline mặc nhiên đạt.

### 25.4. Test record mẫu

~~~text
TEST_ID            : R01
SOURCE_COMMIT      : [full SHA]
VARIANT/TASK       : productionRelease/:app:bundleProductionRelease
BUILDER_A          : [runner digest + toolchain]
BUILDER_B          : [independent runner digest + toolchain]
DEPENDENCY_LOCK    : [committed state ID]
DEPENDENCY_VERIFY  : [metadata hash]
SIGNING_SCOPE      : [identical controlled context]
EXPECTED           : artifact SHA-256 equal
OBSERVED           : [actual hashes after execution]
DIFF_LAYER         : [if mismatch]
EVIDENCE           : [artifact/report refs]
OUTCOME            : NOT_RUN
SECURITY_OWNER     : [team]
~~~

### 25.5. Test evidence phải gắn exact build

Một screenshot “Gradle BUILD SUCCESSFUL” không đủ để chứng minh hash, signing identity, manifest hoặc Google Play upload source. Một hash trùng giữa hai tệp không chứng minh chúng đúng commit nếu provenance không đáng tin. Cần bằng chứng **cả input identity lẫn output identity**.

### 25.6. Chạy kiểm thử ở nơi an toàn

Không dùng production keystore trong fork PR; không đưa private Maven credentials vào log, không phá caches dùng chung của developer. Tạo fixtures repo phụ/mirror riêng để thử checksum mismatch, lock drift và cache poisoning access control; quản lý quyền đúng.

### 25.7. Có lỗi phải chặn ngay, không chờ đạt tỷ lệ

Wrapper JAR bị thay, keystore exposure, release artifact từ nguồn không duyệt hoặc P0 data loss/cross-tenant leak cần **NO-GO**, bất kể 59/60 tests khác PASS. Reproducibility là một phần của release assurance, không thay security/product gates.

## 26. Bài tập FieldNotes: dependency gates, variant matrix và cache/signing

### 26.1. Quy tắc của ba ca

Các ca **A, B, C hoàn toàn độc lập**, không cộng checks, builds, tasks, hashes hoặc secrets giữa các ca. Dữ liệu mô phỏng, không có artifact thật được đính kèm hay lệnh Gradle được chạy. Giả sử mọi công cụ kiểm đều báo trạng thái đúng như đề, và **không tự suy thêm** jobs, checks, variants, hashes hoặc server outcomes.

**Chính sách FieldNotes trong bài tập:**
1. Mandatory gate là PASS chỉ khi đã **thực thi và đạt**; FAIL, NOT_RUN hoặc BLOCKED đều **chưa verified**.
2. Strict verified coverage = số mandatory checks PASS / tổng mandatory checks.
3. Dependency verification SHA mismatch trong protected release là **P0 supply-chain gate** của fixture, phải NO-GO cho tới khi giải quyết đúng.
4. Version lock drift gây FAIL, không được tự regenerate lockfiles trên CI.
5. Hash so sánh **chỉ trong cùng variant/artifact type/signing context**; không so demoDebug với productionRelease.
6. Cùng commit và build task nhưng build có timestamp không khai báo input có thể khác SHA.
7. Cache hit/up-to-date có thể tiết kiệm việc chạy task, **không** là phép kiểm bitwise.
8. Signing key là input; hai signed AABs dùng key khác không phải cùng signing context.
9. PASS 100% build checks không tự thay business/security tests khác.
10. Khi chưa build thật, mọi con số là câu trả lời suy luận cho **fixture giả định**, không phải báo cáo triển khai FieldNotes.

### 26.2. Ca A — 15 mandatory checks và một lỗi checksum nghiêm trọng

Release candidate **RC-24** có đúng **15 mandatory build/dependency checks** chạy trên build productionRelease. Các checks được chia thành bốn nhóm không trùng:

| Nhóm | Số checks | Outcome | Diễn giải |
|---|---:|---|---|
| **A-G1** | **9** | PASS | Wrapper/toolchain/variants/resolution đã kiểm và đạt |
| **A-G2** | **3** | FAIL_LOCK_DRIFT | Ba dependency configurations khác committed locks |
| **A-G3** | **2** | FAIL_CHECKSUM_P0 | Hai verified artifacts không khớp SHA-256 đã được duyệt |
| **A-G4** | **1** | NOT_RUN | Test verify on fresh CI runner chưa chạy |

Không có check khác. Các fail trong G2 và G3 độc lập: sửa version locks không tự sửa hai checksum mismatches.

**Thay đổi giả định lần 1:** nhóm A-G2 được sửa và re-run đạt PASS, A-G3 và A-G4 **giữ nguyên**.

**Thay đổi giả định lần 2:** sau lần 1, nhóm A-G3 được security owner điều tra và giải quyết hợp lệ, re-run đạt PASS, A-G4 **vẫn NOT_RUN**. Không có exception được phê duyệt để bỏ mandatory check.

**Câu hỏi Ca A:**
1. Ban đầu có bao nhiêu PASS, FAIL, NOT_RUN?
2. Strict verified coverage ban đầu bằng bao nhiêu?
3. Bao nhiêu checks chưa verified ban đầu?
4. Trạng thái RC-24 ban đầu GO hay NO-GO? Tại sao?
5. Sau lần 1, tổng PASS là bao nhiêu?
6. Coverage sau lần 1?
7. Sau lần 2, tổng PASS và coverage?
8. Vì sao sau lần 2 vẫn chưa được gọi 100% mandatory verified?
9. Nếu CI tự regenerate gradle.lockfile và verification-metadata.xml để xanh, có chấp nhận được không?
10. Cần bằng chứng gì để cho rằng checksum mismatch đã được xử lý chứ không bị che?

### 26.3. Ca B — 4 variants, 2 runners, 2 lần build

Ca B độc lập với A. FieldNotes có:
- Hai flavors **demo** và **production**.
- Hai build types **debug** và **release**.
- Hai runners đã pin cùng input manifest **RUNNER-X** và **RUNNER-Y**.
- Mỗi runner tạo **hai clean builds độc lập cho từng variant**; mỗi build tạo **một artifact cùng loại với ba build khác của variant đó**. Với release signing, dùng **cùng controlled test signing identity** giữa runners; debug signing cũng được chuẩn hóa trong lab. Các hashes chỉ so **trong variant**, không so xuyên variants.
- Mục tiêu PASS cho một variant khi **tất cả 4 artifacts của variant đó có hash giống nhau**.

Observed hashes theo fixtures:

| Variant | RUNNER-X #1 | RUNNER-X #2 | RUNNER-Y #1 | RUNNER-Y #2 |
|---|---|---|---|---|
| demoDebug | D1 | D1 | D1 | D1 |
| demoRelease | D2 | D2 | D2 | D2 |
| productionDebug | P1 | P1 | P1 | P2 |
| productionRelease | P3 | P3 | P3 | P3 |

Mã D1/D2/P1/P2/P3 chỉ là **symbolic SHA-256 identities**, không phải actual hashes. **P2 khác P1** do một task đưa wall-clock timestamp vào generated BuildConfig mà **không khai timestamp là input**. Ba variants khác không chứa timestamp đó. Không có lỗi signing, variant selection hoặc dependency drift khác.

**Sau fix giả định:** bỏ timestamp không xác định và chạy lại bốn builds của productionDebug, cả bốn cho hash P1F. Các variants khác không đổi.

**Câu hỏi Ca B:**
1. Có bao nhiêu variants?
2. Tổng số build executions trong baseline?
3. Bao nhiêu artifacts đầu ra trong baseline?
4. Bao nhiêu variants thỏa tiêu chí hash identical ban đầu?
5. Tỷ lệ variant reproducibility ban đầu?
6. Bao nhiêu trong 16 artifacts có hash giống reference hash của variant? (reference là **giá trị xuất hiện nhiều nhất** trong mỗi hàng; ở đây duy nhất.)
7. productionDebug có thể gọi bitwise reproducible trước fix không?
8. Sau fix, có bao nhiêu variants/16 artifacts đạt within-variant criterion?
9. Có được so D1 với P3 để yêu cầu bằng nhau không?
10. Ngoài sửa source timestamp, pipeline cần làm gì để bảo đảm khác biệt không tái phát?

### 26.4. Ca C — 20 task outcomes, unsigned AAB giống nhưng signed khác

Ca C độc lập A/B. Một build CI dùng Build Cache và up-to-date checks có **20 tasks**, mỗi task có đúng một outcome thuộc ba loại:

| Outcome trong CI | Số tasks |
|---|---:|
| **FROM-CACHE** | **8** |
| **UP-TO-DATE** | **5** |
| **EXECUTED** | **7** |

Không có skipped/failed tasks khác. Sau đó team chạy **hai clean builds độc lập không dùng build cache** trên RUNNER-S và RUNNER-T, cùng **source commit, toolchain, dependencies và productionRelease variant**.

Trước ký:
- Runner-S tạo **unsigned candidate AAB** có hash **U-42**.
- Runner-T tạo **unsigned candidate AAB** có hash **U-42**.

Trong ví dụ, **U-42** là ký hiệu hash, không phải chuỗi SHA-256 có thể kiểm thực tế.

Sau đó:
- Runner-S ký bằng **upload key TEST-KEY-S** → signed AAB hash **S-101**.
- Runner-T ký bằng **upload key TEST-KEY-T**, khác key S → signed AAB hash **S-102**.
- S-101 khác S-102; không có thêm drift nào được xác định trong fixture.

**Câu hỏi Ca C:**
1. Có bao nhiêu tasks total?
2. Bao nhiêu tasks tránh execution nhờ FROM-CACHE hoặc UP-TO-DATE?
3. Tỷ lệ task avoidance?
4. Bao nhiêu tasks thực sự executed, tỷ lệ?
5. 65% task avoidance có chứng minh build bit-for-bit reproducible không?
6. Hai unsigned candidate AAB có hash bằng nhau không?
7. Có thể kết luận unsigned candidate **trùng bytes trong phạm vi hai lần build** không?
8. Có thể kết luận signed AABs trùng bytes không?
9. Sự khác biệt signing key có phải input mismatch không?
10. Nếu release policy yêu cầu signed artifact identical, bước tiếp theo là gì?

### 26.5. Bài nộp thực hành

Ngoài trả lời 30 câu của ba ca, hãy:
1. Định nghĩa riêng repeatable config, dependency reproducibility và bitwise artifact.
2. Vẽ sơ đồ Gradle phases và ba cache types.
3. Lập toolchain manifest đủ Gradle/AGP/JDK/SDK/Kotlin.
4. Mô tả kiểm distributionSha256Sum và wrapper JAR separately.
5. Viết settings.gradle.kts với repos policy.
6. Viết version catalog direct dependencies/plugins.
7. Bật dependency locking và mô tả cách review lockfiles.
8. Bootstrap rồi review verification metadata từ nguồn trusted.
9. Phân biệt changing module với fixed coordinate có bytes mutable.
10. Thiết kế demo/production debug/release variant matrix.
11. Viết custom task có declared @Input/@OutputFile và deterministic output.
12. So sánh Build Cache vs Configuration Cache vs dependency cache.
13. Chỉ ra 10 nguồn output drift: clock, locale, paths, ZIP, R8, native...
14. Thiết kế CI PR job không có release secrets.
15. Thiết kế protected signing job có provenance/hash final.
16. Định nghĩa strategy comparing AAB vs APK/split APK.
17. Lập plan clean rebuild trên hai independent builders.
18. Ghi triage flow khi SHA-256 không khớp.
19. Chọn ít nhất **12 cases mục 25**, điền Expected/Observed/outcome thực.
20. Viết release GO/NO-GO policy bao gồm checksum mismatch P0 và business QA.

### 26.6. Không cộng các ca độc lập

**Ca A** có 15 mandatory checks; **Ca B** có 16 build executions thuộc 4 variants; **Ca C** có 20 task outcomes và hai cặp artifact hashes theo signing stage. Không lấy 16 builds của B để tăng coverage 15 checks của A, cũng không lấy 13 tasks avoided của C để kết luận hash B đã bằng nhau.

## 27. Đáp án tự đối chiếu: số lượng, tỷ lệ và kết luận GO/NO-GO

### 27.1. Ca A — 15 checks, ban đầu 60% verified và NO-GO

**Ban đầu:** nhóm A-G1 có **9 PASS**; A-G2 có 3 FAIL_LOCK_DRIFT; A-G3 có 2 FAIL_CHECKSUM_P0; A-G4 có **1 NOT_RUN**. Tổng **15 checks**, với **5 FAIL + 1 NOT_RUN**, tức **6 chưa verified**.

Tỷ lệ verified:

\[
\frac{9}{15}\times100\%=60\%.
\]

**NO-GO** vì hai verification checks có checksum mismatch P0, và 3 drift/1 NOT_RUN chưa được xử lý. Không lấy 60% PASS làm lý do chấp nhận checksum mismatch.

**Lần sửa 1:** ba G2 checks chuyển FAIL→PASS, G3 và G4 giữ nguyên:

\[
\text{PASS}=9+3=12,\quad
\frac{12}{15}\times100\%=80\%.
\]

**Lần sửa 2:** hai G3 checks đã được điều tra và re-run PASS:

\[
\text{PASS}=12+2=14,\quad
\frac{14}{15}\times100\%\approx93{,}33\%.
\]

Vẫn còn **1 NOT_RUN**, nên **chưa phải 100% mandatory verification** và không tự GO khi policy không cho bỏ qua check. Nếu chưa có approved exception, phải chạy G4 và đạt. Đây là tính theo giả định G2/G3 đã được fix thực, không phải chỉ sửa file để CI xanh.

| Mốc | PASS | FAIL | NOT_RUN | Strict verified |
|---|---:|---:|---:|---:|
| Baseline | **9** | **5** | **1** | **60%** |
| Sau fix G2 | **12** | **2** | **1** | **80%** |
| Sau fix G3 tiếp | **14** | **0** | **1** | **93,33%** |
| Khi G4 cũng PASS | **15** | **0** | **0** | **100%** |

**Không** tự regenerate gradle.lockfile và verification-metadata.xml trong CI release khi mismatch, vì hành vi đó thay đổi chuẩn so sánh để pass mà chưa biết artifact đã đổi/compromised. Evidence cho fix checksum bao gồm **upstream origin được phê duyệt, resolved artifact checksum, review metadata diff, lock graph, CI fresh resolution và security owner sign-off**; không đưa credentials lên ticket.

### 27.2. Ca B — 16 builds, 3/4 variants bitwise trong baseline

Có 2 flavors × 2 build types = **4 variants**. Mỗi variant có 2 runners × 2 clean builds = **4 executions**. Tổng:

\[
4\ \text{variants}\times2\ \text{runners}\times2\ \text{builds}=16\ \text{builds}.
\]

Mỗi execution tạo một artifact nên có **16 artifacts**.

**Ba variants đạt:**
- demoDebug: D1, D1, D1, D1.
- demoRelease: D2, D2, D2, D2.
- productionRelease: P3, P3, P3, P3.

**productionDebug không đạt** vì P2 khác P1. Vì vậy:

\[
\text{Variant reproducibility}=
\frac{3}{4}\times100\%=75\%.
\]

Nếu đếm **số artifact có hash bằng reference của chính variant**: 4+4+3+4 = **15 trong 16 artifacts**, tương đương 93,75% artifacts matching modal reference. **Nhưng 15/16 không phải là tỷ lệ variants đạt**; yêu cầu một variant phải có **cả bốn artifacts giống nhau**, nên chỉ 3/4 variants PASS.

**Sau fix:** bốn productionDebug executions ra cùng P1F, ba variants còn lại không đổi → **4/4 variants = 100%**, **16/16 artifacts** match respective variant reference. Không yêu cầu D1=D2=P1F=P3: các variants khác mục đích, manifest, optimization hoặc signing. Muốn chống tái phát, thêm test rebuild no-cache trên runners độc lập, chặn current-time-generated field, khai rõ inputs/outputs và giữ result hashes/provenance.

| Chỉ tiêu | Baseline | Sau fix |
|---|---:|---:|
| Variants | 4 | 4 |
| Build executions | 16 | 16 |
| Generated artifacts | 16 | 16 |
| Variants đạt identical | **3/4** | **4/4** |
| Variant pass rate | **75%** | **100%** |
| Artifacts equal variant reference | **15/16** | **16/16** |

### 27.3. Ca C — 65% tasks tránh chạy, unsigned hash trùng nhưng signed hash khác

Có **20 task outcomes**. **8 FROM-CACHE +5 UP-TO-DATE = 13 tasks tránh execution**:

\[
\frac{13}{20}\times100\%=65\%.
\]

**7 EXECUTED**, tỷ lệ:

\[
\frac{7}{20}\times100\%=35\%.
\]

Đây là **tỷ lệ work avoidance của một CI run** theo fixture, không phải tỷ lệ source reproducibility, bitwise match hay tốc độ nhanh hơn 65%.

Hai candidate **unsigned AAB** đều có hash U-42 → **cùng bytes trong phạm vi hai artifact đó** theo giả định SHA-256 identities. Điều này không nói signed artifacts giống nhau. Sau ký: S-101 khác S-102 vì TEST-KEY-S khác TEST-KEY-T, nên **signed AABs không trùng bytes**. Việc đổi upload key là **signing input mismatch**, không đủ căn cứ quy kết R8/Gradle nondeterminism.

| Chỉ tiêu | Đáp án |
|---|---:|
| Total tasks | **20** |
| FROM-CACHE | **8** |
| UP-TO-DATE | **5** |
| Avoided execution | **13** |
| Avoided percentage | **65%** |
| Actually executed | **7** |
| Executed percentage | **35%** |
| Unsigned candidate hashes | **U-42 = U-42** |
| Signed hashes | **S-101 ≠ S-102** |
| Signed bit-for-bit claim | **Chưa đạt** |

Nếu policy yêu cầu signed artifact identical, **đưa signing vào controlled identical context**, chỉ ra key/scheme/tool identity được phép, xây lại/ ký theo **approved reproducible process** và verify hashes thực. Không gửi private key cho hai máy bất kỳ để tăng match; có thể dùng trusted signing service hoặc **một protected signing job** sau khi đối chiếu reproducible unsigned candidate, tùy release architecture.

### 27.4. Tóm tắt ba ca độc lập

~~~text
CA A — Mandatory gates:
  15 total
  Baseline: 9 PASS, 5 FAIL, 1 NOT_RUN
  9/15 = 60%, NO-GO (checksum mismatch P0)
  After lock fixes: 12/15 = 80%
  After checksum fixes: 14/15 = 93.33%
  One NOT_RUN still prevents full mandatory verification.

CA B — Variant matrix:
  4 variants x 2 runners x 2 trials = 16 builds
  Baseline: 3/4 variants identical = 75%
  Reference-matching artifacts = 15/16
  After timestamp fix: 4/4 variants, 16/16 artifacts
  Never compare hash across different variants.

CA C — Cache vs signing:
  8 FROM-CACHE + 5 UP-TO-DATE + 7 EXECUTED = 20
  Avoided execution = 13/20 = 65%
  Executed = 7/20 = 35%
  Unsigned AAB hashes match (U-42).
  Signed AAB hashes differ (S-101 != S-102) due to key mismatch.
~~~

### 27.5. Tiêu chí đánh giá

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| Ca A: lock/verify gates và coverage | 25% | Đúng 60%, 80%, 93,33%, ban đầu NO-GO |
| Ca B: variant matrix và hash logic | 25% | Đúng 16 builds, 3/4, 15/16, sau fix 4/4 |
| Ca C: cache vs artifact identity | 25% | Đúng 65/35 và signed-vs-unsigned |
| Gradle/AGP toolchain setup | 10% | Wrapper, JDK/SDK, locks, verification |
| CI/security/provenance | 10% | Protected signing, hash, SBOM, no secrets |
| Báo cáo trung thực | 5% | Không điền PASS khi chưa chạy, biết scope |

Tổng **100%**. Không đạt nếu nói “sau fix G3 đã 100%” trong Ca A, nhầm 15/16 artifacts thành 4/4 variants trong Ca B hoặc nói “65% cache avoidance chứng minh signed AAB reproducible” trong Ca C.

## 28. 50 anti-patterns khi build Android và thiết kế CI/CD

1. **Chạy gradle từ PATH thay vì ./gradlew**, mỗi máy tự chọn version.
2. **Chỉ đổi distributionUrl mà bỏ qua wrapper JAR**, không review executable bootstrap.
3. **Không kiểm Gradle distributionSha256Sum**, tải distribution thiếu integrity policy.
4. **Tin wrapper JAR tự kiểm checksum của chính nó**, bỏ supply-chain entry point.
5. **Pin AGP nhưng không pin Gradle/JDK**, dẫn tới compatibility drift.
6. **Dùng Android Studio JDK khác CI và không ghi**, lỗi chỉ xuất hiện trên runner.
7. **Coi compileSdk là JDK chạy Gradle**, nhầm hai loại toolchain.
8. **Tự lấy latest AGP/Kotlin/SDK mỗi release job**, không thể tái lập config.
9. **Dùng libs.versions.toml rồi gọi mọi transitive đã lock**, hiểu sai version catalog.
10. **Dùng dynamic version 1.+ trong production**, dependency thay theo thời gian.
11. **Dùng SNAPSHOT/changing modules cùng version rồi tin lockfile**, bytes có thể thay.
12. **Chỉ commit trực tiếp versions, bỏ gradle.lockfile**, không giữ resolved graph.
13. **Lock app classpath nhưng bỏ KSP/KAPT/tests/plugins/included builds**, còn vùng drift.
14. **Tự regenerate lockfiles mỗi CI run**, thay chuẩn so sánh mà không review.
15. **Tự regenerate verification-metadata.xml khi checksum fail**, hợp thức hóa artifact bị thay.
16. **Chỉ dùng checksum mà không đánh giá origin/authenticity**, có thể pin artifact độc hại.
17. **Dùng SHA-1/MD5 làm integrity guarantee mới**, collision risk.
18. **Thêm public Maven repo cho internal group không content filter**, dependency confusion.
19. **Dùng HTTP hoặc mirror không tin để lấy plugin**, mở supply-chain surface.
20. **Chạy remote build script từ URL mutable**, không thể audit version đã thực thi.
21. **Tin Gradle cache có thì dependency source chắc chắn ổn**, CI sạch không resolve được.
22. **Coi --offline là giải pháp hermetic build**, cache trống sẽ fail.
23. **Cho build logic đọc System.currentTimeMillis và ghi vào APK**, SHA thay theo thời gian.
24. **Sinh UUID/hostname/username vào resource mỗi build**, nondeterministic metadata.
25. **Nhúng absolute checkout path vào generated source**, CI/laptop output khác.
26. **Duyệt filesystem unsorted khi tạo ZIP/source**, output order khác.
27. **Tắt reproducibleFileOrder hoặc giữ filesystem timestamp vô cớ**, tự tạo archive drift.
28. **Coi Gradle 9 Jar/Zip defaults đảm bảo AGP APK/AAB identical**, nhầm tầng packaging.
29. **Không pin NDK khi project có native libraries**, .so thay theo toolchain.
30. **Thay R8/AGP/plugin version giữa hai rebuild mà vẫn gọi same-input**, kết luận sai.
31. **Custom task không khai @Input/@OutputFile**, build cache có thể trả output cũ.
32. **Hai tasks ghi chung output directory**, parallel race và corrupted result.
33. **Dùng Gradle Build Cache HIT làm bằng chứng SHA đã giống**, bỏ independent rebuild.
34. **Dùng Configuration Cache HIT thay clean configuration verification**, bỏ stale state.
35. **Cho untrusted fork PR push remote cache dùng cho release**, cache poisoning.
36. **Lưu release signing keystore trong Git**, rò private key qua history.
37. **In CI secret variables vào logs để gỡ lỗi signing**, credential exposure.
38. **Cấp production signing secrets cho PR bên ngoài**, vượt trust boundary.
39. **Dùng debug keystore của hai máy rồi yêu cầu signed APK hash giống**, input khác.
40. **So AAB hash với Play-generated APK hash**, artifact type khác.
41. **Chọn artifact bằng glob broad và nhặt demoDebug**, phát hành nhầm variant.
42. **Ghi versionCode bằng wall-clock mà không pin khi rebuild**, bytes khác dù commit giống.
43. **Rebuild sau approvals mà không xác minh identity artifact**, ký một output chưa duyệt.
44. **Sửa ZIP/signature block sau khi APK ký**, nguy cơ invalid signature.
45. **Ghi chỉ versionName, không có source SHA/toolchain/variant**, thiếu provenance.
46. **Không lưu artifact SHA-256 cuối**, không thể xác minh file upload.
47. **Coi SBOM tồn tại nghĩa build sạch/vô lỗ hổng**, nhầm inventory với assurance.
48. **Đánh release GO khi required tests NOT_RUN**, lấy BUILD SUCCESSFUL bù test thiếu.
49. **Tin build reproducible bảo đảm offline data/tenant security đúng**, quên business tests.
50. **Đổi định nghĩa reproducibility sau khi hash fail để pipeline xanh**, không xử lý root cause.

### 28.1. Phân loại anti-pattern theo hậu quả

Không phải mọi điểm đều P0. Một log thiếu versionCode có thể là P2 documentation issue; một PR có thể chạy với production keystore là **P0 security exposure**. SHA khác có thể là P1 reproducibility gap hoặc P0 nếu artifact đã phát hành không trùng bản duyệt. Severity phụ thuộc **trust boundary, impact, signing/certificates, artifact integrity, khả năng tái hiện và release policy**.

### 28.2. Một cách sửa không áp dụng mọi loại lỗi

- Dependency lock drift → sửa graph, generate lockfiles có review; không tắt locking.
- Checksum verification fail → security triage; không overwrite checksum.
- Generated timestamp khác → chuyển thành fixed explicit input hoặc loại bỏ.
- DEX khác → so compiler/plugin/toolchain, không chỉ chỉnh ZIP timestamp.
- Signed APK khác do key → kiểm identity, không tự xóa signature.
- CI upload nhầm artifact → kiểm exact task/variant/path và provenance, không sửa SHA file cho khớp.

### 28.3. Giữ khả năng hỗ trợ vận hành

Một pipeline reproducible nhưng thiếu mapping files, rollback plan, crash correlation hoặc release record vẫn khó vận hành. Reproducibility là một phần của **release engineering**, không phải cuộc thi tạo hai file có hash đẹp bằng mọi giá.

### 28.4. Test anti-pattern trên sandbox thay vì phá production

Có thể tạo **mock checksum mismatch**, test fixture thay wrapper JAR, task generator dùng fake time, local private Maven mirror và untrusted PR scenario trong CI sandbox; không thay plugin/keystore thật hoặc chủ ý tải code độc hại vào production runner.

## 29. Checklist xây dựng, kiểm thử và phát hành Android bằng Gradle

### 29.1. Định nghĩa trước khi triển khai

- [ ] Định nghĩa build goal: repeatable configuration, locked dependency graph, functional equivalence hay bit-for-bit.
- [ ] Định nghĩa source commit, clean working tree và release variant.
- [ ] Có toolchain input manifest được version-control hoặc gắn release record.
- [ ] Có owner cho AGP/Gradle/JDK/SDK/Kotlin/NDK matrix.
- [ ] Biết những tasks/files/sources ngoài Git có thể ảnh hưởng output.
- [ ] Không dùng Build Cache HIT hoặc CI xanh để tuyên bố hash identical.
- [ ] Có quy trình independent rebuild và layer-diff khi mismatch.
- [ ] Có chính sách GO/NO-GO, exceptions/approvals và evidence retention.

### 29.2. Gradle Wrapper, toolchain và SDK

- [ ] Mọi máy/CI dùng ./gradlew hoặc gradlew.bat đúng bản.
- [ ] Gradle version fixed trong wrapper distribution URL.
- [ ] distributionSha256Sum từ source chính thức và được kiểm.
- [ ] gradle-wrapper.jar checksum được xác minh riêng.
- [ ] Wrapper scripts/JAR được commit cùng change và code reviewed.
- [ ] CI không chạy wrapper chưa duyệt với production secrets.
- [ ] AGP ↔ Gradle ↔ JDK matrix được đối chiếu official docs.
- [ ] Kotlin Gradle plugin/compiler version được ghim và kiểm.
- [ ] Java toolchain, Java target và Kotlin jvmTarget nhất quán khi cần.
- [ ] Android Studio Gradle JDK và terminal/CI JDK đã được so.
- [ ] compileSdk, targetSdk, minSdk xác định rõ trong Android DSL.
- [ ] Android SDK platform/cmdline-tools/Build Tools được provision.
- [ ] NDK/CMake versions được pin nếu có native modules.
- [ ] CI runner/image digest và architecture có record.
- [ ] SDK licenses/permissions được chuẩn bị không cần thao tác tay.
- [ ] Fresh checkout không phụ thuộc local.properties của dev.

### 29.3. Dependencies và repository security

- [ ] settings.gradle.kts liệt kê approved plugin repositories.
- [ ] Project dependency repositories được kiểm/giới hạn.
- [ ] Private Maven groups có content filter/exclusive content policy.
- [ ] Repository credentials nằm trong secure store, không ở Git/logs.
- [ ] libs.versions.toml pin exact direct/plugin versions.
- [ ] Không có dynamic/latest/SNAPSHOT/changing modules trong release nếu chưa có kiểm soát.
- [ ] Dependency locking bật cho relevant resolvable configurations.
- [ ] Lockfiles cho production/debug/test/KSP/KAPT/included builds được review theo phạm vi.
- [ ] Lockfiles committed; CI **không** chạy --write-locks để sửa mỗi build.
- [ ] Verification metadata committed và được bootstrap từ nguồn đã duyệt.
- [ ] SHA-256/signatures được kiểm; mismatches block build.
- [ ] CI không chạy --write-verification-metadata khi mismatch.
- [ ] Gradle plugins/wrapper JAR cũng có supply-chain integrity review.
- [ ] Dependency graph và repositories từ fresh home được kiểm.
- [ ] SBOM inventory có phạm vi/limitations rõ, không tuyên bố đảm bảo mọi artifact.
- [ ] Security/vulnerability scanning và license policy đúng product scope.
- [ ] Dependency upgrades nằm trong PR có lock/checksum diff, tests và approvals.

### 29.4. Build variants và môi trường

- [ ] Mọi flavor/buildType combinations có tên và contract.
- [ ] applicationId/applicationIdSuffix đúng demo vs production.
- [ ] versionCode/versionName theo release rule ổn định.
- [ ] BuildConfig/manifest/resources không chứa secret.
- [ ] API endpoint/flags theo flavor là explicit/pinned inputs.
- [ ] Debug variant không vô tình dùng customer production data.
- [ ] Release minification/resource shrinker/R8 rules được version-control.
- [ ] No dependency on current clock/branch/hostname/working directory trong artifact.
- [ ] Locale/timezone/encoding/file line endings được chuẩn hóa khi ảnh hưởng output.
- [ ] File enumeration/generation order deterministic.
- [ ] Native compiler/build paths được pin/remap khi cần bitwise.
- [ ] Source code generation KSP/Room schemas/tool versions được kiểm.
- [ ] Gradle tasks có declared inputs/outputs và cleanup khi process interrupted.
- [ ] Custom tasks không ghi chung output trái task dependencies.

### 29.5. Cache, build speed và trust boundary

- [ ] Phân biệt incremental/up-to-date, Build Cache, Configuration Cache và Dependency Cache.
- [ ] Configuration Cache được bật chỉ khi plugins/tasks tương thích theo policy.
- [ ] Không dùng problems=warn lâu dài để bỏ qua lỗi correctness.
- [ ] Build Cache remote có read/write permissions tách trusted/untrusted jobs.
- [ ] PR forks không push cache được dùng cho production signing.
- [ ] Không cache keystore/secrets/config nhạy cảm vào nơi công khai.
- [ ] Cache key bao gồm inputs cần thiết; undeclared inputs có tests.
- [ ] Có clean no-cache build trong release verification.
- [ ] Fresh runner/user home build không dựa local state ẩn.
- [ ] Bật cache chỉ sau khi đo correctness/performance thực.
- [ ] Khi CI cache HIT bất thường, có đường debug/disable an toàn.

### 29.6. CI, kiểm thử và artifact integrity

- [ ] PR build từ exact commit với JDK/SDK đã ghim.
- [ ] CI kiểm wrapper JAR/distribution và dependency metadata trước chạy code không tin.
- [ ] Unit tests và lint tạo reports thật, không chỉ Gradle BUILD SUCCESSFUL.
- [ ] Android instrumented/device tests theo risk matrix được thực thi.
- [ ] Room migration/offline persistence/WorkManager idempotency được test.
- [ ] Permission/background/security behavior được test trên release-like build khi cần.
- [ ] CI chọn exact task **:app:bundleProductionRelease** cho upload AAB.
- [ ] Artifact path, type, applicationId, versionCode và signing identity được verify.
- [ ] Hash SHA-256 được tính **trên final file**, không trên placeholder hoặc stale build.
- [ ] Expected vs actual hashes được lưu rõ, không invent.
- [ ] Chạy independent rebuild trên hai controlled builders khi bitwise claim.
- [ ] Mismatch được diff theo packaging/DEX/resources/native/signing.
- [ ] Không upload artifact đã mutate sau hash/approval.
- [ ] Mapping/native symbols đúng build identity và retention.
- [ ] SBOM/provenance/CI builder identity được lưu và truy xuất được.
- [ ] Logs và artifacts không chứa release credentials hoặc customer content.

### 29.7. Signing, publishing và governance

- [ ] Release keystore/upload key chỉ nằm trong protected secret management.
- [ ] Signing job không chạy với untrusted PR source/runner.
- [ ] Key alias/certificate fingerprint được verify, passwords không log.
- [ ] Phân biệt Google Play upload key và app signing key.
- [ ] Không so AAB hash với Play-generated APK hash.
- [ ] Signed AAB cuối là file đã approved, không rebuild tự ý.
- [ ] Artifact registry immutable/access-controlled với retention rõ.
- [ ] Signing key rotation có quy trình/recovery và recorded input identity.
- [ ] Play release policy/target API mới nhất được kiểm trước rollout.
- [ ] Có staged rollout/rollback/incident handling khi artifact sai.
- [ ] Release record ghi owner, source commit, toolchain, hash và GO/NO-GO.

### 29.8. P0 và các tình huống NO-GO

- [ ] **NO-GO:** Wrapper JAR/Gradle distribution integrity sai.
- [ ] **NO-GO:** Dependency verification fail chưa được điều tra hợp lệ.
- [ ] **NO-GO:** Release signing key hoặc secret bị lộ qua CI/log/artifact.
- [ ] **NO-GO:** Protected release job dùng unreviewed source/plugin/cache.
- [ ] **NO-GO:** Wrong artifact type/variant/applicationId được chọn upload.
- [ ] **NO-GO:** Final artifact SHA khác release manifest.
- [ ] **NO-GO:** Bitwise policy bắt buộc nhưng independent hashes khác chưa được xử lý.
- [ ] **NO-GO:** Offline data loss, authz/tenant P0 và permission security defects.
- [ ] **BLOCKED:** Required tests NOT_RUN mà không có approved disposition.
- [ ] **BLOCKED:** Provenance/signature verification không có evidence thật.
- [ ] Không đổi definition of done sau failure để pipeline xanh.
- [ ] GO chỉ khi có review quyền, integrity, artifact identity và business QA phù hợp.

### 29.9. Mẫu release review

~~~text
SOURCE_COMMIT         : [exact SHA]
WORKTREE             : clean
VARIANT              : productionRelease
GRADLE_WRAPPER        : [version + distribution SHA-256]
WRAPPER_JAR           : [integrity validation result]
AGP/KOTLIN/JDK/SDK    : [exact approved matrix]
LOCKFILES            : [committed revision/hash]
VERIFICATION_METADATA: [committed revision/hash]
RUNNER_IMAGE          : [immutable identity]
BUILD_COMMAND         : [:app:bundleProductionRelease]
CACHE_POLICY          : [trusted/read-only/disabled for comparison]
TESTS                 : [observed PASS/FAIL/NOT_RUN]
ARTIFACT_TYPE         : AAB
FINAL_ARTIFACT_SHA256 : [actual hash]
SIGNING_IDENTITY      : [cert fingerprint/alias, no secret]
PROVENANCE/SBOM       : [verified links]
REBUILD_A/B           : [real hashes and comparison scope]
RELEASE_DECISION      : [GO/NO-GO + owner and reason]
~~~

Mẫu chưa có dữ liệu thật; không điền PASS nếu chưa có execution evidence. **STEP 4 soạn tài liệu**, không thay việc build/test/QA nội dung ở bước dự án khác.
