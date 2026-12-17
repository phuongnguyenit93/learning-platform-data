# Chuẩn bị release build và kiểm tra khác biệt với bản debug

## 1. Vì sao “debug chạy tốt” không chứng minh bản release phát hành được?

Một ứng dụng Android có thể hoạt động hoàn hảo khi lập trình viên nhấn **Run** trong Android Studio nhưng thất bại ngay khi người dùng cài từ Google Play. Những khác biệt thường không nằm ở một đoạn code nghiệp vụ mới mà ở **build variant**, quyền debug, cấu hình endpoint, thay thế resources, tối ưu R8, ký số, APK splits, chính sách OS, thông tin manifest và cách thiết bị nhận binary. Nếu chỉ kiểm `assembleDebug` và vài unit tests rồi tải `bundleRelease` lên Play, nhóm phát triển đang đặt người dùng làm môi trường kiểm thử phần chưa được xác minh.

Bài **“Chuẩn bị release build và kiểm tra khác biệt với bản debug”** thuộc chương **“Phát hành Android”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module bao quát thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng khi phù hợp. Bài này tập trung **Android native release engineering**, chỉ đối chiếu iOS khi cần để không áp dụng nhầm quy trình. Không coi một ứng dụng cross-platform là ngoại lệ: nếu đầu ra là AAB/APK Android thì vẫn chịu signing, manifest, Android lifecycle và Play requirements.

**Đích học tập:** tạo được một release candidate có **danh tính, build inputs, quyền, hành vi và bằng chứng kiểm thử rõ**, chứ không chỉ tạo ra một tệp có chữ `release` trong tên.

### 1.1. Những kết luận sai thường gặp

- “Kotlin/Java không báo lỗi biên dịch” không bảo đảm serializer dựa vào reflection hoạt động sau R8.
- “Có tệp `.aab`” không có nghĩa nó cài được bằng `adb install` hoặc đã được ký đúng upload key.
- “Đã tải lên Play Console” không có nghĩa app đã được review/phát hành, đã có trên mọi thiết bị, hoặc APK từ Play giống local debug APK.
- “`isDebuggable = false`” không loại bỏ toàn bộ logging nhạy cảm hay chặn một API có quyền không hợp lệ.
- “Tất cả debug tests PASS” không thay được **signed release smoke**, vì code tối ưu, package ID, app-signing certificate và backend có thể khác.
- “Cùng Git SHA” không chứng minh hai lần build ra cùng bytes nếu toolchain, flags, dependency hoặc signing khác.
- “Ứng dụng cài được” không chứng minh dữ liệu ngoại tuyến còn nguyên khi cập nhật hoặc tenant B không nhìn thấy dữ liệu A.

### 1.2. Kết quả học tập

1. Phân biệt `debug`/`release` build types, product flavors, source sets, variants và cấu hình cuối.
2. Tạo/đọc cấu hình Gradle Kotlin DSL cho release và hiểu phiên bản AGP quyết định cú pháp R8.
3. Kiểm `applicationId`, `versionCode`, `versionName`, `minSdk`, `targetSdk`, `compileSdk` và điều kiện phát hành Google Play.
4. Đọc merged manifest thực, phát hiện permissions, `android:exported`, debug flags, authorities, network security và backup rules.
5. Thử lỗi chỉ xuất hiện khi release bật R8: reflection, serialization, dependency injection, JNI và resource shrinking.
6. Phân biệt upload AAB với APK thực được Play ký/cài và kiểm thử đường phân phối qua `bundletool`.
7. Kiểm signed artifacts, signing certificate, Play App Signing upload key vs app-signing key và release provenance.
8. Thiết kế kiểm thử release về permission, camera, đăng nhập, logout, offline outbox, background work, process death và bảo mật tenant.
9. Thiết kế CI/CD có cổng lint/unit/instrumentation/release-smoke, báo cáo trạng thái trung thực, bảo vệ secrets và artifact bất biến.
10. Đưa ra quyết định **GO/NO_GO** trên tình huống phát hành có dữ kiện, không dựa vào số lượng checks xanh.

## 2. Fixture Delivery: các dữ kiện để đối chiếu hai biến thể

Ứng dụng giả định **Delivery** dùng cho nhân viên nhận/giao hàng. Đây là **dữ liệu tổng hợp để giảng dạy**, không phải project có sẵn hay log đã chạy.

| Thuộc tính | Debug trên máy developer | Release qua Play |
| --- | --- | --- |
| Module Gradle | `:app` | `:app` |
| Build type | `debug` | `release` |
| Package/application ID | `com.example.delivery.debug` | `com.example.delivery` |
| Version name | `2.4.1-dev` | `2.4.1` |
| Version code | `421` (fixture) | `421` (fixture; Play submission có ràng buộc riêng) |
| `minSdk` | 26 | 26 |
| `targetSdk` | 36 | 36 |
| `compileSdk` | 36 | 36 |
| Backend | `https://staging-api.example.invalid` | `https://api.example.invalid` |
| Debuggability | true | false |
| App data backup/cleartext policy | Debug-specific controlled exceptions | Release policy chính thức |
| R8 shrinking/obfuscation | off | on |
| Signing | Debug keystore | AAB upload key U1; Play device APK app-signing key S1 |
| Installer | Android Studio/ADB | Play internal → closed → production tracks |
| Telemetry | Synthetic, verbose nhưng không PII | Redacted, sampled, environment-scoped |
| Features | Internal mock/debug menus nếu được phép | Không có debug-only privileged tools |

Tên miền `example.invalid` cố ý **không thể dùng để gửi mạng thật**. Khi thực hành phải thay bằng endpoints **được phép và có thật**, không đưa private credential/production tokens vào bài. `minSdk26/targetSdk36` là giả định của fixture, không phải áp đặt cho mọi ứng dụng Android.

### 2.1. Bất biến nghiệp vụ không được đổi khi build release

- Nhân viên **A** thuộc tenant `org-1` có quyền thao tác đơn **73**, chọn ảnh chứng từ `proof-73` kích thước **18 MiB = 18.874.368 byte**, staged ngoại tuyến với operation ID `op-73`.
- Nhân viên **B** thuộc `org-2` chỉ có quyền đơn **91**. Sau A logout/B login, màn hình B **không được** hiện ảnh, đơn, thumbnail hoặc callback upload của A.
- Khi backend đã commit `op-73` nhưng ACK bị mất và app retry, server vẫn tạo tối đa **một biên nhận `BB-73`** nhờ idempotency, không chỉ nhờ may mắn phía client.
- B gọi `GET /orders/73` phải bị server từ chối dù app đúng chữ ký Play và dùng bản release mới nhất.
- Proof 18 MiB tồn tại qua process death/cập nhật bình thường khi dữ liệu đã staged an toàn; không khuyên gỡ app để chữa lỗi ký số nếu chưa upload.
- Trên Android 13+ cần xét permission thông báo riêng cho UX; camera/Photo Picker/URI grants, foreground/background work và file access cần kiểm trên thiết bị thật.

**Không có PRACTICE_CONTEXT được Prime gửi** cho bài này. Các tình huống Delivery do bài tự định nghĩa và được ghi đủ để người học giải độc lập. Mọi nhánh test/câu hỏi có thay đổi dữ kiện được xem **độc lập**, trừ khi có timeline rõ; không cộng số receipts của các nhánh.

## 3. Debug, release, flavor và source set tạo ra những binary khác nhau

Android Gradle Plugin kết hợp **build type**, **product flavor** (nếu có), **source sets**, manifest, resources, dependencies và build options thành một **build variant**. `debug` và `release` không chỉ là hai tên file: chúng có thể:
- dùng `applicationIdSuffix` khác khiến OS coi là **hai ứng dụng độc lập**;
- có network-security-config khác (debug tin certificate test, release chỉ endpoint production);
- có resources/services/dependencies khác;
- dùng backend/feature flags, analytics destinations khác;
- bật/tắt tối ưu/code shrinking khác;
- khác signing và khả năng update người dùng cũ.

### 3.1. Ma trận phổ biến

| Thành phần | `debug` | `release` | Hậu quả nếu chỉ test debug |
| --- | --- | --- | --- |
| `isDebuggable` | true | false | Debugger/inspection behavior và attack surface khác |
| `applicationId` | Suffix `.debug` | Real Play ID | OAuth/deep links/provider authorities lệch |
| Signing cert | Local debug cert | Play signing S1 | API provider SHA fingerprint mismatch |
| R8 | Thường off | On | Missing reflective classes/serialization |
| Resource shrink | Thường off | On | Dynamic resources bị loại |
| Source sets | `src/debug` | `src/release` | Mock dependency và network config thay đổi |
| Manifest | Debug overlay | Release merged final | Debug-only exported component/permission leak |
| API base URL | Staging | Production | Auth redirects/schema/SSL khác |
| Logging | Verbose dev | Redacted | Lộ token hoặc thiếu diagnostics release |
| Network trust | Debug CA overrides có kiểm soát | Production TLS trust | SSL request fail khi bỏ debug CA |
| Dynamic feature | Có thể install đầy đủ local | Play splits/on-demand | Missing module/deep link/resource |
| Baseline Profile | Không phải đường phân phối thật | Packaged ART optimization | Cold startup/ANR lệch |

Nguồn: [Configure build variants](https://developer.android.com/build/build-variants) và [Manage manifest files](https://developer.android.com/build/manage-manifests).

### 3.2. Tại sao debug và release song song không chứng minh update?

Nếu debug có `com.example.delivery.debug` còn release có `com.example.delivery`, Android coi chúng là hai packages. Cài debug và release cùng lúc rất hữu ích cho QA, nhưng việc mở bản release sau khi dùng debug **không** kiểm migration thật từ `com.example.delivery` build420 lên `com.example.delivery` build421. Phải thiết kế test riêng: install **cùng package/signing lineage** từ track hợp lệ, tạo pending outbox rồi update in-place.

## 4. Gradle Kotlin DSL — cấu hình release rõ ràng và không đưa secrets vào Git

Một app Android dùng Kotlin DSL có thể đặt `buildTypes` trong `app/build.gradle.kts`. Ví dụ minh họa cho dự án giả định đã có Android application plugin/AGP tương thích. **Không tự copy nguyên xi để build production** nếu chưa kiểm plugin, namespace, CI signing và dependencies.

### 4.1. Cấu hình AGP trước 9.3 (hoặc nơi còn dùng cú pháp cũ)

~~~kotlin
// app/build.gradle.kts: trích phần android {}
android {
    namespace = "com.example.delivery"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.example.delivery"
        minSdk = 26
        targetSdk = 36
        versionCode = 421
        versionName = "2.4.1"
    }

    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-dev"
            isDebuggable = true
            isMinifyEnabled = false
            isShrinkResources = false

            buildConfigField(
                "String", "API_BASE_URL",
                "\"https://staging-api.example.invalid\""
            )
        }

        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile(
                    "proguard-android-optimize.txt"
                ),
                "proguard-rules.pro"
            )

            buildConfigField(
                "String", "API_BASE_URL",
                "\"https://api.example.invalid\""
            )

            // signingConfig ở protected release job
            // với secret store, không hardcode password.
        }
    }
}
~~~

**Caveat:** trên AGP mới, DSL tối ưu thay đổi; đừng trộn không kiểm cả `optimization.enable` với `isMinifyEnabled`. Các domain ở đây là placeholder cố ý; không đưa API keys, access tokens, private certs vào `BuildConfig` hay `strings.xml`. Các field public như URL không phải bí mật dù bị hardcode.

### 4.2. AGP 9.3+ theo tài liệu cập nhật của Android

[Enable app optimization with R8](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization) trình bày một lựa chọn DSL mới trong release build type:

~~~kotlin
// Chỉ minh họa cho AGP 9.3+ khi plugin hỗ trợ DSL này.
// Đặt trong android { buildTypes { ... } }:
getByName("release") {
    isDebuggable = false
    optimization {
        enable = true
    }
    proguardFiles("proguard-rules.pro")
}
~~~

Với DSL này, `optimization { enable = true }` bật R8 code shrinking, resource shrinking và cấu hình default optimized tương ứng; **không** báo thiếu `isMinifyEnabled`/`isShrinkResources` chỉ vì không thấy chúng. Với AGP trước 9.3, dùng cấu hình legacy phù hợp. Luôn pin **AGP/JDK/Gradle Wrapper** và kiểm version thực trên runner; một đoạn cú pháp trong tài liệu không tự bảo đảm compile được trên repo khác.

### 4.3. Khóa inputs

- Commit `gradle-wrapper.properties` và khóa wrapper distribution checksum/Gradle version theo policy.
- Pin AGP/Kotlin/Android SDK Build Tools, NDK nếu có, dependencies hoặc lockfile/verification metadata.
- Không dùng `latest` hoặc `1.+` trong release dependencies nếu làm tái tạo build bất định.
- Ghi Git full SHA, source-tree clean, runner image, build variants và toolchain vào release manifest.
- Không tạo signed release bằng cách build từ máy cá nhân có thay đổi chưa commit rồi copy AAB sang Play.

## 5. Source sets, dependency variants và khác biệt bị giấu trong thư viện

Source sets có thể làm hai biến thể dùng **code thật khác nhau** mà developer không để ý:

~~~text
app/src/main/
  java/com/example/delivery/...  # Business code dùng chung
  AndroidManifest.xml
  res/...

app/src/debug/
  AndroidManifest.xml           # Debug-only overlay
  res/xml/network_security_config.xml
  java/.../DebugInspector.kt

app/src/release/
  AndroidManifest.xml           # Release-only overlay (nếu cần)
  res/xml/network_security_config.xml
  java/.../ReleaseDiagnostics.kt
~~~

Đường dẫn trên chỉ minh họa; Android Gradle source sets có thể trộn thêm flavor-specific `src/enterpriseRelease`/`src/enterprise`, và **priority** được quy định trong manifest/resource merger. Không mặc định tệp trong `src/debug` có mặt trong APK release; nhưng cũng **không mặc định mọi dependency debug-only đều không thể lọt release** nếu cấu hình `implementation`/transitive libs sai.

### 5.1. Dependencies thật theo variant

~~~kotlin
dependencies {
    // Đường dùng chung:
    implementation("androidx.core:core-ktx:REPLACE_PINNED_VERSION")

    // Chỉ debug (ví dụ inspection tool nội bộ):
    debugImplementation("com.example:debug-inspector:REPLACE_VERSION")

    // Thư viện cần có trong release nếu sản phẩm yêu cầu:
    releaseImplementation("com.example:release-monitor:REPLACE_VERSION")
}
~~~

**Mẫu dependencies trên không dùng để chạy**: `com.example` và `REPLACE_*` chỉ là placeholders. Kiểm dependency graph từng variant, không chỉ source file `app/build.gradle.kts`; third-party AAR có thể đưa manifest components, permissions, native libraries và transitive dependencies vào release.

### 5.2. Flavor × build type

Nếu `enterprise` và `consumer` cùng có `debug`/`release`, AGP có thể tạo `enterpriseRelease` và `consumerRelease`. Không dùng `testDebugUnitTest` làm chứng cứ toàn bộ production enterprise release. Phải chọn đúng task:
- `testEnterpriseReleaseUnitTest` nếu task tồn tại;
- `lintEnterpriseRelease`;
- `bundleEnterpriseRelease`;
- instrumented tests ứng với variant thực khi plugin hỗ trợ;
- package, API endpoint, feature flags và signing riêng cho từng flavor.

## 6. BuildConfig, feature flags và khóa bí mật: ba phạm vi khác nhau

`BuildConfig.DEBUG` thường được code dùng để bật hành vi developer. `BuildConfig` là **dữ liệu biên dịch vào app** nên có thể bị trích xuất; không thể là secret vault. Server API keys dạng public identifier có thể xuất hiện trong client theo mô hình provider, nhưng phải bị hạn chế scope/tính năng; **private server credentials, OAuth client secrets hoặc upload signing private keys** tuyệt đối không được nhúng.

### 6.1. Dùng compile-time flag với purpose rõ ràng

~~~kotlin
interface AppEnvironment {
    val apiBaseUrl: String
    val allowDeveloperTools: Boolean
}

class BuildEnvironment : AppEnvironment {
    override val apiBaseUrl: String = BuildConfig.API_BASE_URL
    override val allowDeveloperTools: Boolean =
        BuildConfig.DEBUG
}

fun shouldShowInternalPanel(env: AppEnvironment): Boolean {
    return env.allowDeveloperTools
}
~~~

Điều này chỉ kiểm **UX của debug tools**, không là security boundary. Client bị sửa hoặc app giả có thể tự gửi request; **server phải tự kiểm auth/tenant/capability**, không tin header `X-Debug: false` hoặc `BuildConfig.DEBUG` để bảo vệ dữ liệu.

### 6.2. Bảo vệ những thứ không thể dựa vào flag

- API endpoint: production **HTTPS** với backend schema/auth phù hợp; staging endpoint không nên là fallback khi production DNS fail.
- Feature flags: remote config phải có schema/rollout/capability check; không thể dùng flag client để vượt quyền server.
- Logging: test redaction ở release, không chỉ `if (BuildConfig.DEBUG) Log.d(...)`; lỗi từ third-party SDK cũng có thể leak.
- Developer menu: không xuất hiện trong release UI, nhưng quan trọng hơn là server không cung cấp debugger-only privileged endpoint cho client tùy ý.
- Tracing/test accounts: không hardcode `demo-admin`, bearer token, mock credentials hoặc raw customer data.
- App backup/files: debug fixtures không chui vào production assets/res/raw.
- CI secrets: chỉ vào job ký/phát hành có quyền tối thiểu, không vào PR build chưa được tin cậy.

## 7. AndroidManifest.xml: kiểm kết quả merge, không chỉ file trong `src/main`

Một AAB/APK chỉ có **một manifest đã được merge/đóng gói** cho base module ở chặng thích hợp, dù source có thể chứa nhiều manifests từ `main`, build type, product flavors và thư viện AAR. Debug overlay có thể cho phép network/inspection, còn release merged manifest có thể vô tình kéo thêm một component exported hoặc quyền từ SDK quảng cáo/analytics.

Thứ tự ưu tiên merge liên quan `build-variant manifest > build-type > flavor > main > libraries`, với chi tiết priority khi có nhiều flavor dimensions. [Android: Manage manifest files](https://developer.android.com/build/manage-manifests) hướng dẫn mở **Merged Manifest** trong Android Studio và xem báo cáo `build/outputs/logs/manifest-merger-<variant>-report.txt` khi tương thích AGP.

### 7.1. Bảng diff manifest cần audit

| Trường/element | Debug thường thấy | Release cần xác minh |
| --- | --- | --- |
| `android:debuggable` | Có thể true | **false** trên final package |
| `android:allowBackup`, `dataExtractionRules` | Có thể dùng fixtures | Quy tắc bảo vệ dữ liệu thật; không để proof/account tokens backup ngoài policy |
| `android:networkSecurityConfig` | Debug trust overrides | TLS/trust anchors production đúng |
| `android:usesCleartextTraffic` | Có thể staging HTTP test | Không bật cleartext không cần thiết; kiểm NSC |
| `<uses-permission>` | Có thể thêm debug-only permission | Không có quyền vượt yêu cầu sản phẩm |
| `<provider>` authorities | `com.example.delivery.debug...` | `com.example.delivery...`; không collision |
| `<activity>/<service>/<receiver>` | Debug-only inspectors | Không xuất component đặc quyền vô cớ |
| `android:exported` | Có thể test bằng local intents | Audit receiver/service/activity/intent filters |
| Deep links and verified app links | Có thể dùng scheme debug | Host và app signing identity production đúng |
| `android:label`, icon, theme | “Delivery DEV” | Đúng nhãn/logo/brand/locale release |
| Queries/package visibility | Công cụ test dependencies | Chỉ cần thiết để hoạt động trên Android OS |
| Foreground service declaration | Test background work | Type/permission/launch restrictions phù hợp OS target |

**Đừng đặt `android:exported="false"` bừa** cho tất cả activities: launcher/deep link phải được export theo chức năng; điều đúng là **mỗi component có lý do và access controls**, backend token không nằm trong Intent extras từ app lạ.

### 7.2. Overlay chỉ dành cho debug

~~~xml
<!-- app/src/debug/AndroidManifest.xml (trích đoạn) -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <application
      android:networkSecurityConfig="@xml/network_security_config" />
</manifest>
~~~

~~~xml
<!-- app/src/release/AndroidManifest.xml (trích đoạn) -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
  <application
      android:networkSecurityConfig="@xml/network_security_config" />
</manifest>
~~~

Hai tệp resource `@xml/network_security_config` tương ứng tồn tại trong `src/debug` và `src/release`, nội dung **khác nhau** (xem mục 8). Đây là hai **trích đoạn**, manifest hoàn chỉnh phải hợp lệ và hợp nhất đúng; ví dụ không tạo toàn bộ application components.

### 7.3. Kiểm artifact thay vì source

- Xem `Merged Manifest` của **release variant đã chọn**; lưu manifest merger report và xuất permission diff.
- Dùng `apkanalyzer manifest ...` hoặc `aapt2 dump badging` với cú pháp đúng phiên bản Build Tools trên final APK; không coi grep source là đủ.
- Ghi applicationId/versionCode/minSdk/targetSdk/debuggable/permissions/exported components từ **final packaged APK**.
- Với AAB/splits, dùng `bundletool dump manifest` hoặc APKs sinh từ AAB để xem base/feature manifests thực.
- Lint checks có thể cảnh báo `android:exported` hoặc dangerous permissions, nhưng manual review theo threat model vẫn cần.
- Một AAR mới có thể đổi permissions/receivers qua merge dù app source không thêm dòng manifest nào.

## 8. Cấu hình mạng: debug certificate trust không được chảy sang release

Trong development, một nhóm có thể dùng proxy bắt HTTPS để debug staging API. Từ Android 7.0 (API24), **Network Security Configuration (NSC)** có thể quy định trust anchors/domain cleartext và `debug-overrides`. Release thường không được tin các certificate thử nghiệm chỉ vì developer cần mitm debug trước đây.

### 8.1. Debug NSC (mẫu thận trọng)

~~~xml
<!-- app/src/debug/res/xml/network_security_config.xml -->
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
    <debug-overrides>
        <trust-anchors>
            <certificates src="@raw/dev_test_ca" />
        </trust-anchors>
    </debug-overrides>
</network-security-config>
~~~

Chỉ dùng `@raw/dev_test_ca` là CA thử nghiệm do tổ chức kiểm soát; **đừng nhúng CA production private**, và đừng cấp quyền proxy debug cho app release. `debug-overrides` được áp dụng khi `android:debuggable=true`, nên chỉ nhìn một XML `debug-overrides` không đủ kết luận release đang tin debug CA; phải kiểm **final debuggability và tất cả trust anchors**. [Android: Network Security Configuration](https://developer.android.com/privacy-and-security/security-config).

### 8.2. Release NSC

~~~xml
<!-- app/src/release/res/xml/network_security_config.xml -->
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
</network-security-config>
~~~

Cấu hình thực cần xem domain requirements/certificate rotation/enterprise trust. **Không mặc định certificate pinning là biện pháp bắt buộc**: pinning sai có thể khóa toàn bộ app khi CA/certificate thay đổi; nếu chọn, phải có rotation/backup-pin/incident plan. Một `https://` URL cũng không tự chứng minh endpoint production đúng nếu build flavor chỉ tới staging.

### 8.3. Đọc đúng semantics của `usesCleartextTraffic`

Theo [Android application manifest](https://developer.android.com/guide/topics/manifest/application-element), khi app target API28+ default cleartext được tắt cho phần lớn network stacks hỗ trợ, nhưng `android:usesCleartextTraffic` chỉ được áp dụng **best effort**; khi NSC tồn tại trên API24+, NSC điều khiển nhiều behavior. Do vậy **server vẫn cần TLS/auth và input validation**, không giao toàn bộ bảo mật cho manifest. Android docs còn mô tả việc attribute này bị bỏ qua khi target API38+; với fixture `targetSdk36`, kiểm NSC + packaged manifest phù hợp.

### 8.4. Test SSL chỉ lỗi release

- Debug có proxy/test CA hoạt động, release trả `SSLHandshakeException`: thường do trust anchors/provider config khác.
- Release có endpoint production mới dùng mTLS/cert rotation mà staging không có: debug tests không phát hiện.
- WebView/third-party HTTP clients có thể dùng trust policy khác: kiểm bằng integration/device tests, không suy mọi library tuân một flag.
- Khi release thất bại TLS, **không** fix bằng `trustAllCertificates()`, bypass hostname verification hoặc bật cleartext production. Giải đúng root cause certificate chain/trust store/endpoint.

## 9. Permissions, URI grants và components: build release có quyền gì thật?

Permissions phụ thuộc **manifest cuối, OS/runtime và hành vi user**, không chỉ `targetSdk`. Nâng target API level có thể thay đổi restrictions và yêu cầu permissions. Camera, notifications, location, foreground services, media/photo picker và app links đều cần test theo OS.

### 9.1. Ma trận kiểm permissions của Delivery

| Use case | Debug verification | Release acceptance |
| --- | --- | --- |
| Camera proof | Camera Intent/CameraX chạy trên lab device | Đúng camera permission/grant path, no raw external files |
| Photo Picker | URI hoạt động ngay sau chọn | Stage file bền, URI grant/revoke/process death |
| Android 13+ notifications | Developer đã grant thủ công | `POST_NOTIFICATIONS` request/deny handling đúng target |
| Background upload | Debug always foreground/charging | WorkManager constraints/doze/restart, idempotency |
| Foreground service | Debug launch từ Activity | FGS type/permissions/restrictions theo OS/target |
| Deep links | `delivery-debug://` | Verified production domain + package signer |
| FileProvider | Debug authorities có `.debug` | Release authority và URI grants đúng |
| Location (nếu dùng) | Always precise trong dev settings | Approximate/precise, permission revoke và privacy disclosure |
| Storage/export | Emulator có nhiều dung lượng | 18 MiB staging, low disk, recovery, Data Protection |
| Accessibility | TalkBack developer smoke | Labels, focus, large text, controls trong signed release |

**Cảnh báo quan trọng:** `POST_NOTIFICATIONS` (Android 13+) điều khiển thông báo hiển thị, **không là cùng permission** với việc đăng ký push token. Tắt thông báo không có nghĩa app được xóa outbox đang chờ; foreground-work UX có rules khác. Khi cần foreground service trên API mới, tham chiếu chính sách service type/permissions có hiệu lực, không đưa một flag mẫu thành “được chạy vô hạn nền”. [Android: Notifications permission](https://developer.android.com/develop/ui/views/notifications/notification-permission), [Foreground services](https://developer.android.com/develop/background-work/services/fgs).

### 9.2. Kiểm manifest-libraries và attack surface

1. Xuất danh sách permissions từ **merged release manifest** và so với baseline được duyệt.
2. Liệt kê exported activities, services, receivers và providers, bao gồm từ AAR.
3. Chặn debug-only `exported=true` endpoint hoặc test provider xuất ra binary production.
4. Kiểm PendingIntent mutability, Intent flags, URI permissions và authentication của deep links.
5. Với App Links, đối chiếu package name + **Play app-signing certificate SHA-256** trong Digital Asset Links, không nhầm upload key.
6. Test camera/gallery fallback khi người dùng deny/revoke, bao gồm OS/device/provider differences.
7. Release signer là điều kiện platform update, **không thay** backend tenant authorization.

## 10. VersionCode, package identity và chính sách Play: các con số không thể hoán đổi

Một Android app dùng:
- `applicationId` là package ID để Android/Play định danh app (không tự đổi sau khi phát hành nếu muốn update in-place).
- `versionCode` là số nguyên dùng quản lý thứ tự cập nhật, phải tăng theo chính sách Play/installer.
- `versionName` là nhãn hiển thị: `2.4.1` không nhất thiết duy nhất cho build, không dùng so lexical.
- `minSdk` là mức hệ điều hành thấp nhất app định hỗ trợ; `compileSdk` là API level code được biên dịch; `targetSdk` chỉ định app nhắm hành vi runtime/policy của OS.
- **Google Play target API requirement** là yêu cầu **phát hành trên Play**, khác `minSdk` hoặc app-defined `minSupportedBuild` ở backend.

### 10.1. Chính sách Google Play tính tới ngày 15/12/2026

Theo [Google Play target API requirements](https://developer.android.com/google/play/requirements/target-sdk) và [Play Console Help](https://support.google.com/googleplay/android-developer/answer/11926878):

- Từ **31/08/2026**, bản mới và bản cập nhật ứng dụng Android phone/tablet thông thường gửi Google Play phải nhắm **Android 16 (API36) trở lên**.
- Nhóm **Wear OS, Android Automotive OS** có mức yêu cầu API35 trở lên; **Android TV, Android XR** có mức API34 trở lên theo chính sách có ngoại lệ riêng.
- Các ứng dụng đã tồn tại phải đáp ứng mục tiêu phù hợp để duy trì khả năng hiện với **người dùng mới trên OS mới**, không đồng nghĩa toàn bộ người đã cài bản cũ bị OS tự gỡ app.
- Một extension deadline **01/11/2026** được công bố cho đối tượng đủ điều kiện; ngày đó đã qua trong thời điểm bài viết này, **không coi là quyền gia hạn còn hiệu lực**.
- Có trường hợp ngoại lệ theo app private/internal distribution policy; kiểm **Play Console của sản phẩm và tài liệu hiện hành** trước mỗi submission.

Fixture dùng `targetSdk36` phù hợp với yêu cầu thông thường tại thời điểm viết, nhưng **không có nghĩa mỗi project chỉ cần đổi số 35→36 là build an toàn**; phải review behavior changes/permissions/backend, test OS matrix và config signing. Target API policies có thể thay đổi sau khi bài được viết.

### 10.2. Bẫy versioning giữa debug và release

- `versionNameSuffix="-dev"` làm nhãn người dùng khác nhưng vẫn dùng `versionCode421`; hai binary cùng versionCode không nên được gửi trộn qua release track.
- Debug `applicationIdSuffix=".debug"` là app khác; không có upgrade path sang `com.example.delivery` chỉ nhờ versionCode.
- Release build421 phải có versionCode cao hơn release420 trong cùng kênh cập nhật; test migration **cùng package và ký đúng signer/lineage**.
- Khi Google Play tạo APK splits, chọn `versionCode`/bundle metadata tương thích, không hardcode giả rằng split APK filenames là release artifacts độc lập có thể upload lại tùy ý.
- Nếu release upload đã được ký bằng U1 nhưng Play device APK ký S1, fingerprint khác là **đúng thiết kế** khi dùng Play App Signing hai khóa.
- Không dùng versionCode trong backend authorization: B vẫn không xem được đơn73 dù app build999.

## 11. R8 release-only: shrinking, obfuscation, optimization và keep rules

R8 có thể **loại code “không thấy tham chiếu tĩnh”, rút gọn tên, inlining, thay đổi hình thức classes/methods và thu gọn resources**. Những thay đổi này có lợi cho size/performance nhưng làm debug và release có thể không tương đương ở code phản chiếu động.

### 11.1. Ví dụ các lỗi chỉ release phát sinh

| Cơ chế | Vì sao debug pass | Kết quả release fail | Kiểm/thay đổi đúng |
| --- | --- | --- | --- |
| Gson/Jackson reflective parsing | Fields/class names còn nguyên | JSON field đổi hoặc không thể deserialize | Use explicit mapping/generated adapters hoặc keep rules có phạm vi |
| DI/plugin discovery by name | Class không bị rename | `ClassNotFoundException` hoặc service không được tìm thấy | Keep annotated entry points, plugin metadata |
| Reflection `Class.forName("...")` | Tên class hardcoded tồn tại | Class rename/remove | Avoid reflection hoặc keep class chính xác |
| JNI C++ → Kotlin | Native symbols/link names còn | `UnsatisfiedLinkError` | Keep JNI methods/classes theo loader |
| Dynamic `getIdentifier`/resource name | Resource còn trong debug | R8/resource shrink loại resource | Stable resource refs/keep resource |
| Generated serialization/protobuf | Debug generated code đủ | Shrink nhầm dynamic extension | Correct consumer ProGuard rules/version |
| Log/tracing disabled | Debug logs cung cấp visual clue | Release thấy hành vi khác vì flag | Proper state diagnostics, no business logic in logs |
| `BuildConfig.DEBUG` branch | Debug bật mock data/provider | Release gọi production nhưng auth khác | E2E production-like contract test |

Không chữa tất cả lỗi bằng `-keep class ** { *; }` vì tắt lợi ích shrinking/obfuscation trên diện rộng và che lỗ hổng cấu hình. Cần chẩn đoán keep rules **nhỏ nhất có kiểm thử**. [Android: R8 optimization](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization).

### 11.2. Mẫu keep rule có scope (không là giải pháp dùng đại trà)

~~~proguard
# proguard-rules.pro (ví dụ giả định, cần kiểm thư viện/AGP)
# Một entry point được tham chiếu bằng tên từ native/plugin:
-keep class com.example.delivery.export.ProofCodecBridge {
    public *;
}

# Giữ annotation/metadata chỉ nếu thư viện thực sự cần:
-keepattributes RuntimeVisibleAnnotations,Signature
~~~

Tên `ProofCodecBridge` giả định. Để chẩn đoán:
1. Reproduce lỗi bằng **minified release hoặc release-like test variant**, không chỉ debug.
2. Lưu stacktrace và **mapping.txt của chính build đó**, dùng `retrace` nếu stack bị obfuscated.
3. Đọc missing rules generated/`-whyareyoukeeping` theo R8 tooling tương thích.
4. Tạo test parser/DI/JNI path gãy trước; sửa keep/config tối thiểu.
5. Build lại candidate và chạy **release regression**; đừng re-use test evidence build trước cho binary mới.

### 11.3. R8 không được đồng nghĩa tự động mọi version

Với AGP 9.3+ có `optimization.enable`; với AGP cũ dùng `isMinifyEnabled/isShrinkResources`. Các keep rule syntax/consumer rules của thư viện có thể đổi. Kiểm **actual AGP version** và build outputs thay vì khẳng định một file `mapping.txt` luôn có hoặc không có. Khi release không minify, mapping file có thể không được sinh theo kỳ vọng; policy vẫn nên ghi minh bạch **NO_R8_OBFUSCATION_APPLIED**.

## 12. Signing: debug keystore, upload key U1 và Play app-signing key S1 khác nhau

Android yêu cầu APK có chữ ký hợp lệ để cài/cập nhật. Debug build thường dùng **debug keystore** tự động; bản phát hành production phải theo signing workflow của nhà phát hành. Với **Google Play App Signing** dành cho ứng dụng mới, đường thông thường là:
- **CI ký AAB bằng upload key U1** đã đăng ký cho Play;
- Play xác minh upload identity và tiếp tục tạo/tối ưu APKs cho thiết bị;
- **Play ký các APK phân phối bằng app-signing key S1** (có thể khác U1);
- thiết bị Android kiểm signer và rules cập nhật theo package/signing continuity.

[Android: Sign your app](https://developer.android.com/studio/publish/app-signing).

~~~mermaid
flowchart LR
  A["Git commit + release configuration"]
  B["Gradle: signed upload AAB with U1"]
  C["Play Console: verify upload identity/approval"]
  D["Play: split APKs signed by S1"]
  E["Android device install/update verify"]
  F["Signed release smoke and telemetry"]
  A --> B --> C --> D --> E --> F
~~~

### 12.1. Bảng các khóa và chứng cứ

| Nơi kiểm | Khóa/signer | Chứng cứ phù hợp |
| --- | --- | --- |
| Android Studio debug | Debug keystore, thường do local/CI sinh | Chỉ chứng minh debug app của môi trường ấy |
| CI upload Play AAB | U1 upload key/certificate | AAB signed (JAR/bundle workflow), upload cert fingerprint, Play upload receipt |
| Play-distributed APKs | S1 app-signing key/certificate | `apksigner verify --print-certs` cho APK thật, Play signing cert fingerprint |
| Alternative store APK | Key theo phân phối đã thiết kế | Same-package update continuity nếu muốn chuyển store |
| OAuth/Maps/Firebase provider checks | Package name + runtime signing cert SHA | Play app-signing cert S1 nếu app chạy Play version |
| Artifact byte integrity | SHA-256 của AAB/APK | So với manifest được bảo vệ, không nhầm cert fingerprint |

**Cấm** đưa private keystore U1, passphrase, Play Console API key vào `BuildConfig`, Gradle commit hoặc PR untrusted. Chỉ protected CI environment mới được dùng signing credentials. Nếu U1 bị mất/compromised, Play có thủ tục reset upload key theo quyền tài khoản; **không tự đổi local cert rồi cho rằng Play chấp nhận**. App-signing key upgrade/lineage là một đường khác cần kiểm API/device/channel.

### 12.2. Lỗi OAuth chỉ trên bản Play

Một API provider đôi khi ràng buộc `packageName + certificate SHA-1/SHA-256`. Debug thành công bằng `com.example.delivery.debug` và debug certificate, nhưng bản `com.example.delivery` cài từ Play ký S1 có thể bị từ chối nếu cấu hình provider chỉ chứa debug fingerprint hoặc U1. Giải bằng **đăng ký đúng runtime signer và package của release**, không hạ security check hoặc đưa Play private signing key về client.

### 12.3. Kiểm version 420→421 có dữ liệu thật ở sandbox

Cài **release420 cùng package/signing lineage**, tạo A `proof-73` đang chờ, cập nhật **release421 theo track hợp lệ** rồi kiểm file/outbox/tenant. Debug `.debug` song song release không thể là bằng chứng migration đó, và local APK ký U1 có thể **không** update được bản Play ký S1.

## 13. AAB, APK, APK splits và dynamic features: “tạo file” khác “đã thử phân phối”

**AAB (Android App Bundle)** là artifact upload để Google Play/bundletool tạo APKs cho device configurations. **APK** là gói Android có thể cài. AAB không được cài trực tiếp bằng `adb install`. Khi có splits (ABI, density, language, dynamic features), user thường nhận **tập APKs** chứ không nhất thiết một APK universal.

### 13.1. Sự khác nhau theo nhiệm vụ

| Mục đích | Artifact/command | Caveat |
| --- | --- | --- |
| Build APK debug | `:app:assembleDebug` | Debug signer/flags, không là release candidate |
| Build APK release | `:app:assembleRelease` | Có thể ký/unsigned tùy signingConfig; không thay AAB Play |
| Build upload AAB | `:app:bundleRelease` | Phải ký đúng U1 trước khi upload Play |
| Kiểm AAB bằng bundletool | `bundletool build-apks` | Tạo `.apks` để deploy/test, cần signing configuration |
| Cài APK set | `bundletool install-apks` | Chỉ dùng trên device phù hợp với APK set/signature |
| Kiểm đúng signer của APK | `apksigner verify` | Không dùng để ký AAB |
| Kiểm manifest AAB | `bundletool dump manifest` | Đọc cấu trúc base/feature modules, version tool-dependent |
| Kiểm app Play thực | Internal/closed track install | Chứa Play app-signing S1 và Play split/download behavior |

Theo [Android App Bundle testing](https://developer.android.com/guide/app-bundle/test), `bundletool` mô phỏng quá trình chọn APK phù hợp thiết bị và dynamic feature delivery. Nhưng một APK set tự build từ AAB **có thể được ký bằng debug keystore mặc định khi thiếu `--ks`**, nên **không** giả rằng cài local APKs tương đương chữ ký S1 của Google Play. Muốn test đúng final Play signer/installer/entitlements, cài qua Play internal/closed testing track.

### 13.2. AAB có thể lộ lỗi không thấy trong debug

- ABI split thiếu `arm64-v8a` native `.so` mà debug emulator x86_64 luôn có.
- Resource/language/density split khiến icon/layout/dynamic asset không được load khi app dùng tên resource động.
- Dynamic feature chưa download nhưng code gọi class/resources của feature ngay tại startup.
- Play Asset Delivery/Feature Delivery setup sai conditional/on-demand flow.
- Device target bị loại bởi minSdk, uses-feature, ABI filtering, Play device catalog.
- Keystore/installer/signing mismatches làm update-in-place thất bại.
- Build native library packaging `useLegacyPackaging`, alignment, extraction behavior khác; cần kiểm memory/performance nếu NDK.
- Bản Play dùng certificate S1 nên OAuth/app links có thể hoạt động khác local U1-signed APK.

## 14. Lệnh build/verify ở môi trường CI: biết lệnh nào thực sự kiểm gì

Một script CI có thể chạy các Gradle tasks theo đúng variant, nhưng **exit0 của build không đồng nghĩa test đã chạy**.

### 14.1. Linux/Mac shell minh họa cho Android

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy trong Android Gradle project, dependencies/SDK pinned.
./gradlew --version

# PR/release-precheck: compile/lint/unit cho release variant
./gradlew --console=plain --no-daemon \
  :app:lintRelease \
  :app:testReleaseUnitTest

# Protected signing job (keystore từ vault, không trong Git)
./gradlew --console=plain --no-daemon \
  :app:bundleRelease \
  :app:assembleRelease

# Không khẳng định release đã ký nếu signingConfig chưa set.
# Không khẳng định instrumented/device tests đã chạy ở đây.
~~~

Tên tasks có thể thay theo AGP/flavor. Nếu project có `enterpriseRelease`, phải dùng `lintEnterpriseRelease`/`testEnterpriseReleaseUnitTest`/`bundleEnterpriseRelease` phù hợp. CI không bỏ qua task không tồn tại bằng `|| true`. Nếu unit test count=0 dù task exit0, gate phát hiện và báo **FAIL_TEST_CONFIGURATION**.

### 14.2. bundletool: cài một APK set sinh từ AAB

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# bundletool.jar đã được tải từ nguồn đáng tin/pin version.
# AAB là artifact Release đã build. Tên file minh họa.
java -jar bundletool.jar build-apks \
  --bundle=artifacts/delivery-421.aab \
  --output=artifacts/delivery-421.apks

# Local APK set có thể ký debug key nếu không cấp keystore.
# Khi test update in-place từ Play S1 cần đúng signing path.
java -jar bundletool.jar install-apks \
  --apks=artifacts/delivery-421.apks

# Lệnh này TEST split/deploy; không chứng minh Play signer S1.
~~~

Không lưu `--ks-pass`/`--key-pass` dưới dạng plaintext vào logs. Với signing khác Play, **fresh-install smoke** có giá trị nhưng update-from-Play test cần đường Play thật. Trên máy chỉ có 1 device, bundletool tự chọn; nhiều devices cần chỉ rõ selector hợp lệ theo phiên bản.

### 14.3. apksigner verify và xác minh upload AAB

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Kiểm actual APK:
"$ANDROID_HOME/build-tools/REPLACE_VERSION/apksigner" \
  verify --verbose --print-certs \
  artifacts/delivery-421.apk

# Kiểm AAB được JAR-signed trước Play upload:
jarsigner -verify -verbose \
  artifacts/delivery-421.aab

# Sau verify: đối chiếu certificate fingerprint, package,
# versionCode, variant, release manifest và signing origin.
# REPLACE_VERSION là placeholder, không phải version Build Tools.
~~~

Nếu một script hoạt động trên Windows, sử dụng equivalent Gradle `gradlew.bat`/PowerShell; **không** copy bash syntax vào PowerShell rồi báo công cụ hỏng. `apksigner` dành cho **APK**, không phải AAB; JAR signature verification của AAB không thay Play Console upload authorization hay xác minh Play-delivered signer S1.

### 14.4. Chỉ phát hành binary đã được test

~~~mermaid
flowchart TD
 A["Protected Git SHA, lockfiles and flags"]
 B["Lint / unit / dependency scan"]
 C["Build signed Release candidate AAB"]
 D["Check AAB signer, metadata, digest"]
 E["bundletool APKs + Play internal track smoke"]
 F["Device, permission, offline and auth tests"]
 G{"All release gates PASS?"}
 H["Approve digest; promote same AAB bytes"]
 I["Play track upload/review/staged rollout"]
 X["FAIL/NOT_RUN/BLOCKED: no promotion"]
 A --> B --> C --> D --> E --> F --> G
 G -->|Yes| H --> I
 G -->|No| X
~~~

Trong thực tế cần tránh “build lại sau khi test” làm AAB hash đổi. Local `bundletool` tests phải liên kết input **đúng AAB candidate**; Play internal tests phải chứng minh cùng version/package/upload artifact và store processing. Đừng yêu cầu hash các APK splits Play tạo giống hash AAB — chúng là các artifacts khác nhau.

## 15. Mapping, NDK symbols và Baseline Profiles: phải lưu đúng build 421

Release bật R8 hoặc JNI/native code cần lưu diagnostic artifacts gắn với **từng candidate**.

### 15.1. Bảng artifact phụ trợ

| Artifact | Vì sao cần | Cách nhận diện |
| --- | --- | --- |
| `mapping.txt` (khi R8 obfuscation) | Retrace Java/Kotlin stack | Exactly variant/source/build |
| `usage.txt` (nếu được tool xuất) | Điều tra code removed by shrinker | AGP/R8 tool versions và variant |
| `native-debug-symbols.zip`/unstripped `.so` | Giải mã native tombstone | ELF Build ID + ABI + release build |
| `baseline.prof` packaged | Tối ưu ART startup/hot paths | Binary AAB/APK được test, plugin/tool versions |
| APK/AAB SHA-256 | Xác thực bytes đã approved | Registry digest và release ID |
| Signed manifest | Nối source/test/signer/artifacts | Protected CI run + approval |
| JUnit/AndroidTest logs | Evidence tests | Build SHA, device OS/ABI và test status |
| Play Console release receipt | Track/upload processing | App ID + versionCode + release track |

**Không dùng** `mapping-latest.txt` hoặc native symbols421 để đọc crash420 chỉ vì hai bản có cùng signing key. [Include native symbols](https://developer.android.com/build/include-native-symbols), [R8 retrace](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview) và [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview).

### 15.2. NDK packaging và symbol level (nếu dự án dùng JNI)

~~~kotlin
// Đặt trong android { buildTypes { getByName("release") {...} } }
// Minh họa cho AGP có DSL ndk.debugSymbolLevel:
ndk {
    debugSymbolLevel = "SYMBOL_TABLE"
    // Hoặc "FULL" khi policy yêu cầu thêm debug info.
}
~~~

Nếu project không có NDK/JNI, không bịa native symbols; báo **NOT_APPLICABLE**. Nếu có `libproofcodec.so`, phải giữ symbols per ABI và so **ELF Build ID**. `SYMBOL_TABLE`/`FULL` ảnh hưởng khả năng phân tích crash, size và quyền sở hữu debug symbols; chọn theo release policy, không nhúng toàn bộ secrets vào artifact chẩn đoán.

### 15.3. Baseline Profile khác startup test

Khi ứng dụng có Baseline Profile Gradle Plugin hoặc profiles do libraries đóng góp, `baseline.prof` được đóng trong AAB/APK theo toolchain. Baseline Profiles hướng ART biên dịch sớm những code paths quan trọng, giúp startup/hot operations **trong điều kiện hỗ trợ**, nhưng:
- Chưa có profile hoặc profile cũ có thể làm cold startup release khác debug.
- Profile có thể cần generate/test trên thiết bị, không phải script text tĩnh được giả “đã chạy”.
- Internal app sharing không có cùng hỗ trợ Baseline Profiles như Play internal testing track; performance evaluation cần đúng distribution path.
- Shrinking/R8 và profiles tương tác; verify binary final chứa profile và kiểm performance **signed release**.
- ART compilation và thiết bị/OS ảnh hưởng kết quả, không suy “profile pack=fast trên mọi máy”.

## 16. Hiệu năng và dung lượng của release: đo theo thiết bị, không theo cảm giác

Release thường tối ưu code và resources nên size/hiệu năng có thể cải thiện, nhưng cũng có thể sinh lỗi do giữ sai classes hoặc hoạt động mạng/background khác. Debug mode cho phép instrumentation/debugger gây overhead, vì thế **so sánh hai bản phải kiểm soát điều kiện đo**.

### 16.1. Chỉ số tối thiểu

| Chỉ số | Cách kiểm | Lỗi release cần bắt |
| --- | --- | --- |
| Cold/warm startup P50/P95 | Macrobenchmark/Perfetto trên build gần production | R8/DB migration khởi động chậm |
| UI jank/slow frames | FrameTiming/trace theo device + refresh rate | Compose list mất mượt |
| ANR và main-thread stalls | Vitals traces/Perfetto | 18 MiB proof đọc toàn bộ trên main |
| Memory PSS/GC/OOM | Android Studio profiler/test lab, production Vitals | Decode ảnh lớn hoặc native leak |
| Download/install size | bundletool device-specific size/Play console | APK splits/asset pack phình |
| Battery/network/WorkManager | Controlled device + background constraints | Retry loop/FGS quota |
| Crash-free sessions/users | Play Android Vitals/Crashlytics theo build | New minified crash signature |
| Proof upload completion | Synthetic backend + outbox telemetry | Missing file/duplicate request |
| Startup after update | Real 420→421 upgrade on device | DB migration/tokens KeyStore fault |

### 16.2. Tối ưu không được phá yêu cầu đúng

Một cải thiện size 15% nhưng làm serializer mất field tenant hoặc mất proof18MiB **không thể được phát hành**. Định nghĩa budgets/performance thresholds phải dựa trên baseline sản phẩm và device cohort, không bịa con số tuyệt đối chung. Đo theo build/version/OS/ABI và cùng thiết bị đã “warm up” phù hợp; không lấy debug emulator đo thay physical release.

### 16.3. Dung lượng release: phép tính minh họa

Giả sử local universal APK 42 MiB và package được Play phân phối cho một thiết bị là 31 MiB (các số **giả định độc lập**, không phải kết quả actual). Tỷ lệ giảm:
\[
(42-31)/42 \times 100\% \approx 26{,}19\%.
\]
Đây là chênh lệch **hai artifact khác hình thức**, không chứng minh R8 tự giảm 26,19% hay mỗi user download như vậy. Muốn đo riêng lợi ích R8, phải so artifacts có cùng variant/signing/package rules và chỉ thay input optimizer trong điều kiện test hợp lệ.

## 17. Offline-first khi update: release build phải bảo toàn file, operation và tenant

Với Delivery, một lỗi release-only về file ownership, R8 serializer hoặc migration có thể khiến A mất `proof-73` 18 MiB hoặc B thấy thumbnail A sau khi app cập nhật. Đây là **P0/P1 theo policy của ví dụ**, kể cả app không crash và số file AAB nhỏ hơn trước.

### 17.1. Invariants qua phiên bản 420→421

1. A chụp/chọn `proof-73`, app stage thành private file atomically, ghi owner `A/org-1` + hash/size + `op-73` vào DB/outbox.
2. Sau process death, app420 có thể khôi phục pending entry; không dựa vào raw `content://` permission có thể hết hạn hoặc data trong memory.
3. Backend có thể commit `op-73` trước khi ACK tới client. Nếu client restart và retry, **không tạo operation ID mới**, server unique key/tenant giữ duy nhất `BB-73`.
4. Khi cập nhật build421, DB/file migration phải giữ immutable operation ID, owner, staged file/hashes và revision states; không dùng destructive migration fallback khi còn proof chưa upload.
5. Sau A logout/B login, callback WorkManager/network/file loader mang epoch của A không được render vào UI B. Server B token vẫn không có quyền `GET /orders/73`.
6. Không xóa file A khi server trả 401/403/409/timeout mà chưa có authoritative receipt hoặc policy cleanup an toàn; phân biệt auth failure với idempotent duplicate acknowledgement.
7. Không đề nghị uninstall để chữa lỗi APK signature mismatch; dữ liệu trong app sandbox **có thể mất** khi gỡ.
8. Cùng lúc test signed 420→421 via Play internal track, cần kiểm network credentials/KeyStore state và process restoration; debug side-by-side không đại diện.

### 17.2. State machine durable outbox

~~~mermaid
flowchart TD
 A["A stages proof-73 (18 MiB)"]
 B["DB transaction commits op-73 + file reference"]
 C["Network upload with owner A credentials"]
 D{"Server authoritative receipt received?"}
 E["Mark ACKED, schedule safe cleanup"]
 F["PENDING/UNKNOWN, retry same op-73"]
 G["Process death / upgrade build420→421"]
 H["Reconcile by op-73 after re-auth A"]
 I{"Current account/epoch matches?"}
 J["Never publish A data into B UI"]
 A --> B --> C --> D
 D -->|Yes| E
 D -->|No| F --> G --> H --> I
 I -->|Yes| C
 I -->|No| J
~~~

Từ “retry same `op-73`” là **at-least-once transport với at-most-once server side effect**, không tuyên bố network gửi đúng một lần. Trong production nên có bounded retries/backoff, upload session resume và authoritative reconciliation; tránh upload toàn bộ ảnh 18 MiB bằng `ByteArray` trên main thread.

### 17.3. Phiên bản mới được ký đúng vẫn không thay server authorization

Chữ ký Play S1 chứng minh một phần identity của APK; nó không chứng minh B có quyền order73. Nếu app có bug sau R8 khiến cache key từ `orderId` thay vì `tenantId + orderId`, B có thể vô tình nhìn thấy A ở local cache; backend vẫn phải chặn. CI bắt buộc test **cả local UI** và **backend 403**, không lựa chọn một trong hai.

## 18. Kotlin: một release readiness gate thuần để kiểm fail-closed

Một pipeline tốt nhận **actual evidence** của artifact, build config, signing và tests rồi ra quyết định. Mẫu policy sau **không tự đọc AAB/APK**; CI phải cung cấp dữ kiện đã xác minh từ `aapt2/bundletool/apksigner`, Gradle và test reports. Những Boolean tự điền bởi người có quyền sửa pipeline không phải cryptographic verification.

### 18.1. Model evidence

~~~kotlin
data class AndroidReleaseEvidence(
    val packageName: String,
    val versionCode: Long,
    val targetSdk: Int,
    val isDebuggable: Boolean,
    val releaseBackendHttps: Boolean,
    val debugOnlyPermissionsAbsent: Boolean,
    val uploadAabSignatureVerified: Boolean,
    val releaseTestsPassed: Boolean,
    val signedInstallSmokePassed: Boolean,
    val aabSha256: String,
    val approvedAabSha256: String
)

sealed interface ReleaseDecision {
    data object ReadyForApproval : ReleaseDecision
    data class Blocked(val reason: String) : ReleaseDecision
}

fun evaluateRelease(
    e: AndroidReleaseEvidence
): ReleaseDecision {
    if (e.packageName != "com.example.delivery") {
        return ReleaseDecision.Blocked("WRONG_PACKAGE")
    }
    if (e.versionCode != 421L) {
        return ReleaseDecision.Blocked("WRONG_VERSION")
    }
    if (e.targetSdk < 36) {
        return ReleaseDecision.Blocked("TARGET_POLICY_MISMATCH")
    }
    if (e.isDebuggable) {
        return ReleaseDecision.Blocked("DEBUGGABLE")
    }
    if (!e.releaseBackendHttps) {
        return ReleaseDecision.Blocked("BACKEND_CONFIG")
    }
    if (!e.debugOnlyPermissionsAbsent) {
        return ReleaseDecision.Blocked("MANIFEST_POLICY")
    }
    if (!e.uploadAabSignatureVerified) {
        return ReleaseDecision.Blocked("SIGNATURE_NOT_VERIFIED")
    }
    if (!e.releaseTestsPassed) {
        return ReleaseDecision.Blocked("REQUIRED_TESTS_NOT_PASS")
    }
    if (!e.signedInstallSmokePassed) {
        return ReleaseDecision.Blocked("SIGNED_INSTALL_NOT_PASS")
    }
    if (e.aabSha256.isBlank() ||
        e.approvedAabSha256.isBlank() ||
        !e.aabSha256.equals(
            e.approvedAabSha256, ignoreCase = true
        )
    ) {
        return ReleaseDecision.Blocked("ARTIFACT_MISMATCH")
    }
    return ReleaseDecision.ReadyForApproval
}
~~~

**Giới hạn quan trọng:** chính sách `targetSdk≥36` là fixture cho ứng dụng Android phone thông thường ở ngày 15/12/2026; Wear OS/TV/XR/Automotive có ngoại lệ và về sau policy có thể đổi. Thêm release policy theo platform/form factor thay vì hardcode cho mọi sản phẩm. `releaseTestsPassed` phải do CI **tổng hợp từng required gate**, không một Boolean do client khai. `ReadyForApproval` **không** có nghĩa app đã được Google Play duyệt hay đã phát hành.

### 18.2. Vì sao phải xác minh chữ ký ngoài policy model?

Một attacker có thể tạo JSON `"uploadAabSignatureVerified": true` mà file AAB thực không đúng chữ ký. CI cần:
- thực thi JAR signature verification trên AAB và kiểm đúng upload certificate U1;
- kiểm digest SHA-256 từ bytes artifact, đối chiếu registry protected;
- xác minh Play signing S1 cho APK runtime nếu đang test đường phân phối;
- báo `NOT_RUN` hoặc `BLOCKED_INFRA` khi không có evidence, không tự đặt `true`.

## 19. JUnit: kiểm gate và rủi ro session/operation giữa release versions

### 19.1. Unit tests release readiness

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class AndroidReleasePolicyTest {
    private val valid = AndroidReleaseEvidence(
        packageName = "com.example.delivery",
        versionCode = 421L,
        targetSdk = 36,
        isDebuggable = false,
        releaseBackendHttps = true,
        debugOnlyPermissionsAbsent = true,
        uploadAabSignatureVerified = true,
        releaseTestsPassed = true,
        signedInstallSmokePassed = true,
        aabSha256 = "DIGEST-CANDIDATE-421",
        approvedAabSha256 = "DIGEST-CANDIDATE-421"
    )

    @Test fun approvedEvidenceBecomesReadyForReview() {
        assertEquals(
            ReleaseDecision.ReadyForApproval,
            evaluateRelease(valid)
        )
    }

    @Test fun debuggableReleaseMustBeBlocked() {
        assertEquals(
            ReleaseDecision.Blocked("DEBUGGABLE"),
            evaluateRelease(valid.copy(isDebuggable = true))
        )
    }

    @Test fun releaseOnlyTestsNotExecutedCannotPass() {
        assertEquals(
            ReleaseDecision.Blocked("REQUIRED_TESTS_NOT_PASS"),
            evaluateRelease(valid.copy(releaseTestsPassed = false))
        )
    }

    @Test fun qaCandidateDiffersFromUploadedAab() {
        assertEquals(
            ReleaseDecision.Blocked("ARTIFACT_MISMATCH"),
            evaluateRelease(
                valid.copy(aabSha256 = "REBUILT-DIGEST")
            )
        )
    }

    @Test fun wrongPackageNeverPromotes() {
        assertEquals(
            ReleaseDecision.Blocked("WRONG_PACKAGE"),
            evaluateRelease(
                valid.copy(packageName = "com.example.delivery.debug")
            )
        )
    }
}
~~~

Trong ví dụ tất cả hashes là **nhãn giả**, không phải SHA-256. Unit tests chỉ chứng minh nhánh decision nếu input đã đáng tin, chưa chạy Gradle, chưa mở Play, chưa kiểm app trên thiết bị. Không lưu một release-ready file dựa vào test này mà không có full CI evidence.

### 19.2. Owner/epoch guard cho callback sau cập nhật

~~~kotlin
data class ActiveSession(
    val account: String,
    val tenant: String,
    val epoch: Long
)

data class UploadCallback(
    val ownerAccount: String,
    val ownerTenant: String,
    val sessionEpoch: Long,
    val operationId: String
)

fun mayPublishCallback(
    active: ActiveSession,
    event: UploadCallback
): Boolean =
    active.account == event.ownerAccount &&
    active.tenant == event.ownerTenant &&
    active.epoch == event.sessionEpoch
~~~

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PostUpgradeTenantSafetyTest {
    @Test fun oldACallbackNeverPublishesIntoB() {
        val active = ActiveSession("B", "org-2", 8)
        val event = UploadCallback(
            "A", "org-1", 7, "op-73"
        )
        assertFalse(mayPublishCallback(active, event))
    }

    @Test fun ownedCurrentCallbackMayPublish() {
        val active = ActiveSession("A", "org-1", 7)
        val event = UploadCallback(
            "A", "org-1", 7, "op-73"
        )
        assertTrue(mayPublishCallback(active, event))
    }
}
~~~

**Đây chỉ là tầng unit in-memory.** Một release regression suite phải có test repository/DB owner key, WorkManager lifecycle, Compose/View UI không render A thumbnail trong B và backend B→73 HTTP403. Không để `mayPublishCallback` thay server authentication hoặc chẩn đoán nguyên nhân mất file migration.

## 20. Test pyramid release: Android JVM, emulator, device và backend contract

Các loại test khác nhau có “oracle” khác nhau:

| Loại test | Ví dụ cần chạy | Tool/destination | Giới hạn |
| --- | --- | --- | --- |
| Local unit | Release policy, session epoch, retry reducer | JUnit/Kotlinx Coroutines Test | Không dùng Android OS |
| JVM storage tests | Room DAO/SQL migration nếu chạy thật/in-memory theo harness | Robolectric/SQLite test setup | Không luôn đại diện device OS |
| Instrumented integration | Room/SQLite, permissions, Activity lifecycle | `androidTest` emulator/device | Môi trường giả lập khác physical |
| API contract | B→order73 trả 403, `op-73` unique | Staging backend synthetic tenant | Không đảm bảo UI local không leak |
| UI tests | A→B account switch, pending proofs, deep links | Espresso/Compose UI/UiAutomator | Dễ bỏ lỡ signed Play deployment |
| Signed distribution smoke | Install Play internal track 420→421 | Physical/approved device | Không thay toàn bộ function suite |
| Native ABI tests | `arm64-v8a` JNI linking, symbols | Real devices/ABI matrix | Không thay per-feature tests |
| Performance | Startup/scroll/jank under R8/profile | Macrobenchmark/Perfetto | Hardware/OS-dependent |
| Security | Manifest/exported/permission/secret scan | Lint + artifact static checks | Không thay backend auth |
| Release monitoring | Crash/ANR/outbox backlog by version/OS | Play Vitals/backend telemetry | Chỉ phát hiện sau rollout |

### 20.1. Lệnh device test không được giả thành build

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# JVM unit test cho release variant:
./gradlew :app:testReleaseUnitTest

# Biên dịch AndroidTest package (CHƯA chạy):
./gradlew :app:assembleDebugAndroidTest

# Chạy debug AndroidTest khi có device/emulator:
./gradlew :app:connectedDebugAndroidTest

# Chú ý: debugAndroidTest PASS không chứng minh R8
# release signed candidate đã được kiểm. Release-path
# smoke cần app tương ứng / test harness riêng.
~~~

**Managed devices:** Gradle Managed Devices hỗ trợ local virtual devices từ API27 theo [Android docs](https://developer.android.com/studio/test/managed-devices). Fixture `minSdk26` cần test **API26 bằng connected/physical hoặc lab khác**, không đặt tên API26 managed device rồi giả PASS. Nếu emulator không boot vì thiếu KVM, phân loại `BLOCKED_INFRA`, không ghi test ứng dụng PASS.

### 20.2. Ma trận OS chọn theo rủi ro

| Nền tảng Android | Mục tiêu | Gates |
| --- | --- | --- |
| API26 minSdk | API compatibility, storage, URI grants, process restore | Nightly/release mandatory |
| API33 Android13 | `POST_NOTIFICATIONS` grant/deny, media controls | Release permission tests |
| API34–35 | Background/FGS/permissions and regression | Nightly/release |
| API36 target Android16 | Latest policy behavior and visual/edge-to-edge | Release + critical PR |
| Play internal installed build | Signing S1, split APK, login/deep links/update | Release signed acceptance |
| OEM physical low-memory | Camera 18MiB, process death, background constraints | Release device lab |
| ABI x86_64/arm64-v8a | Native libraries/feature splits | Based on supported device catalog |

Android testing thiết bị nào **thực sự được provision** phải hiển thị OS/API, model, installer, ABI và variant; không nói “đã kiểm mọi OS” từ một emulator duy nhất.

## 21. CI/CD tổ chức cổng: PR nhanh, release nghiêm, không đưa khóa cho untrusted code

Một workflow tốt tách kiểm nhanh trên PR khỏi signed candidate/Play upload trong protected environments. Android app CI có thể chạy trên Linux/macOS/Windows (theo SDK/toolchain); **không** cần macOS như Xcode/iOS, nhưng physical/emulator tests vẫn có yêu cầu hardware/virtualization.

### 21.1. Pipeline DAG đề xuất

~~~mermaid
flowchart TD
  A["Pull request / protected source"]
  B["Gradle build, format, lint, unit"]
  C["Dependency/SCA + secret scan"]
  D["Manifest/BuildConfig diff preview"]
  E{"PR gates PASS?"}
  F["Merge protected SHA"]
  G["Release lint + release unit + API contract"]
  H["Protected job sign AAB with U1"]
  I["Verify AAB signer/metadata/hash and symbols"]
  J["bundletool / Play internal tests and device QA"]
  K{"P0 + mandatory release checks PASS?"}
  L["Approve immutable AAB digest"]
  M["Promote exact AAB → Play track"]
  N["Review/rollout/monitor/pause"]
  X["BLOCKED / FAIL / NOT_RUN — no release"]
  A --> B
  A --> C
  A --> D
  B --> E
  C --> E
  D --> E
  E -->|Yes| F --> G --> H --> I --> J --> K
  E -->|No| X
  K -->|Yes| L --> M --> N
  K -->|No| X
~~~

### 21.2. Gating nguyên tắc

- Không chạy Play signing/upload credential trong context PR chưa tin cậy, kể cả `pull_request_target` hoặc reused artifacts có mã PR chưa được review.
- Commit SHA, Gradle wrapper/plugin, JDK, Android SDK, NDK và signing mode ghi vào release metadata.
- Raw reports JUnit/AndroidTest/Lint/SCA được upload dù job fail; **report upload success** không biến required test fail thành PASS.
- Required checks không được bỏ bằng `|| true`, `continue-on-error` hoặc zero-tests-discovered.
- Release physical device not available → `BLOCKED_INFRA`, không “bỏ qua do QA đã chạy debug”.
- Mỗi required test có owner, device, run ID, và expiry của waiver nếu chính sách cho phép; P0 privacy/data-loss không được waive tùy tiện.
- CI dùng cache dependencies có khóa inputs; **không** cache keystore/private keys hoặc APK/IPA signed release như cache chia sẻ.
- Sau khi candidate signed+verified, test/approve/promote **đúng artifact bytes**, không rebuild lại rồi gắn kết quả tests cũ.
- Nếu Play Console reject track/target API/signing, phân biệt **FAIL_POLICY/FAIL_DISTRIBUTION** với FAIL_BUILD.

### 21.3. Pseudocode job policy (không là YAML CI provider)

~~~yaml
releaseId: "delivery-2.4.1-421"
sourceRevision: "REPLACE_ACTUAL_COMMIT_SHA"
toolchain: "REPLACE_PINNED_GRADLE_AGP_JDK_SDK"
required:
  lintRelease: NOT_RUN
  testReleaseUnitTest: NOT_RUN
  backendTenant403: NOT_RUN
  backendOp73Idempotency: NOT_RUN
  manifestSecurityReview: NOT_RUN
  signedAabVerification: NOT_RUN
  playInternalInstallSmoke: NOT_RUN
  accountSwitchAtoB: NOT_RUN
  offlineProof18MiB: NOT_RUN
  releaseMinifiedSerialization: NOT_RUN
decision: NO_GO
~~~

Đây là **policy manifest giả**, cố ý toàn `NOT_RUN` vì chưa chạy. Triển khai thật cần parser status từ execution logs/reports và protected approval; không sửa trường `NOT_RUN` thành `PASS` bằng tay để kịp deadline.

## 22. Bảo mật & privacy trước phát hành: “không debuggable” mới là điều kiện đầu

### 22.1. Release security review

- Debuggability false từ **packaged manifest**; kiểm WebView debugging/programmatic developer switches không vô tình bật.
- Không còn test signing cert, cleartext exceptions, permissive trust manager, mock auth providers hoặc root-only debug endpoints.
- Không nhúng private keys, bearer tokens, internal account passwords, raw customer photos hoặc database fixtures vào resources/assets.
- Kiểm exported components, ContentProvider grants, custom URI schemes, PendingIntent mutability và deep-link auth.
- Package/app signing fingerprint cho OAuth/verified app links; đừng dùng upload U1 khi runtime S1.
- Kiểm file paths/backup rules để chứng từ không đưa nhầm public shared storage/cloud backup ngoài policy; **không tự hứa mọi dữ liệu sẽ còn sau uninstall**.
- API hoạt động với production TLS, auth refresh/logout, tenant auth và backward-compatible schema.
- SDK analytics/crash reporters redacted, không gửi raw `proof-73` bytes, token hoặc customer metadata.
- Play Integrity API (nếu áp dụng) là **rủi ro/attestation signal**, không thay server auth/authorization và không tự bảo vệ app từ mọi runtime hook.
- SCA/dependency licenses/SDK privacy declarations được duyệt theo Play policies; không coi lint PASS là compliance tự động.

### 22.2. Chính xác điểm debug khác release và hậu quả

| Debug feature | Nếu lọt release | Khuyến nghị |
| --- | --- | --- |
| Debug inspector endpoint | Tiết lộ state/cache/PII | Strip debug dependency, manifest verify |
| Mock login bypass | API unauthorized nếu server cấu hình sai | Server-only auth, test account credentials scoped |
| Extra CA trust | MITM surface | Release NSC strict, review TLS |
| Verbose `Log.d` | Leak URLs/token/order IDs | Log redaction + static scan + device verification |
| Test certificate/fingerprint | OAuth/verified links fail hoặc identity confusion | Provider config by production S1 |
| Staging data/fixtures | Lộ dữ liệu/call wrong backend | Release asset scan and endpoint contract |
| Debug-only `FileProvider` | File grants/authorities sai | Release authority and URI grant test |
| Debug scheduler override | Tác vụ nền chạy “nhanh” mà release không làm được | WorkManager/background physical scenarios |
| Disabled R8 | Release-only crash chưa test | Test minified signed variant |
| Dev backup policy | Local proof/token bị backup ngoài quy định | Data extraction/backup rules |

### 22.3. Chữ ký đúng không thay kiểm owner B

Ngay cả AAB do U1 upload và APK Play S1 hợp lệ, nếu app renderer trả thumbnail của A cho B thì **phải NO_GO**. Backend vẫn trả 403 khi B token gọi order73, và server-side idempotency phải độc lập client. User permissions/OS constraints không thay tenant authorization; đây là nơi review nên có **tài liệu threat model** và ít nhất một E2E test có negative assertions.

## 23. Release manifest và provenance: một candidate phải có danh tính bất biến

Khi nhận yêu cầu “đưa bản Android 2.4.1 lên Play”, release engineer không nên đoán “tệp `app-release.aab` mới nhất trên ổ đĩa”. Một candidate cần **release manifest** gắn với **nguồn, toolchain, variant, signing identity, artifact digest, kết quả tests và approvals**.

### 23.1. Ví dụ manifest chưa có evidence

~~~json
{
  "schemaVersion": 1,
  "releaseId": "delivery-android-2.4.1-421",
  "source": {
    "gitSha": "REPLACE_ACTUAL_PROTECTED_SHA",
    "workingTreeClean": "NOT_VERIFIED"
  },
  "build": {
    "module": ":app",
    "variant": "release",
    "applicationId": "com.example.delivery",
    "versionCode": 421,
    "versionName": "2.4.1",
    "minSdk": 26,
    "targetSdk": 36,
    "agpVersion": "NOT_CAPTURED",
    "jdkVersion": "NOT_CAPTURED",
    "ndkVersion": "IF_USED"
  },
  "signing": {
    "uploadCertificateSha256": "NOT_VERIFIED_U1",
    "playAppSigningCertificateSha256": "NOT_VERIFIED_S1",
    "aabUploadSignatureValid": "NOT_RUN"
  },
  "artifacts": {
    "aabSha256": "NOT_CAPTURED",
    "r8MappingSha256": "NOT_CAPTURED_IF_APPLICABLE",
    "nativeDebugSymbolBuildIds": "NOT_CAPTURED_IF_APPLICABLE",
    "baselineProfilePackaged": "NOT_CHECKED"
  },
  "checks": {
    "lintRelease": "NOT_RUN",
    "releaseUnit": "NOT_RUN",
    "manifestAndPermissions": "NOT_RUN",
    "r8ReleaseSmoke": "NOT_RUN",
    "playInternalInstall": "NOT_RUN",
    "apiTenantBForbiddenOrder73": "NOT_RUN",
    "offlineProofStagingAndMigration": "NOT_RUN",
    "op73OneReceipt": "NOT_RUN"
  },
  "approval": [],
  "decision": "NO_GO_UNTIL_EVIDENCE"
}
~~~

**Đây không phải JSON schema chuẩn Google Play** mà là release record nội bộ. Các trường `NOT_*` và `REPLACE_*` bảo đảm người học không vô tình hiểu đây là release đã chạy. Khi CI thật hoạt động, metadata phải thu từ tool output và bytes, giữ trong registry có quyền bảo vệ/audit, không paste file này rồi tự đổi tất cả status thành `PASS`.

### 23.2. Hash và chữ ký là hai phép kiểm khác nhau

- `sha256sum delivery-421.aab` (Linux) hoặc `Get-FileHash -Algorithm SHA256` (PowerShell) kiểm **bytes cụ thể** với expected hash từ manifest được tin cậy.
- `jarsigner -verify` kiểm chữ ký JAR-style của AAB; phải đối chiếu upload certificate U1.
- APK được Play ký S1 cần `apksigner verify --print-certs` trên APK thật; việc U1≠S1 có thể đúng thiết kế.
- `mapping.txt` không dùng làm certificate fingerprint; ELF Build ID không thay AAB hash.
- Sau khi ký và QA, **không** rebuild cùng SHA rồi upload file có hash mới mà không tái kiểm.
- Nếu Play reprocesses AAB thành APK splits, không yêu cầu APK split SHA-256 giống AAB; kiểm **provenance theo chuỗi chuyển đổi**.

### 23.3. Cách gắn test evidence với binary

~~~text
commit SHA → pinned toolchain/dependencies/config
           → signed candidate AAB-421 (digest A)
           → bundletool APKs derived from digest A
           → device smoke on derived APKs / Play internal release
           → backend/permissions/offline E2E report
           → approval of digest A
           → upload same AAB digest A to correct Play track
           → record store processing/rollout/telemetry

If a new AAB candidate has digest B != A:
  do NOT reuse approval/tests from A as proof B passed.
~~~

Điều này đặc biệt quan trọng với `BuildConfig.API_BASE_URL`, release minification và R8 mapping: hai lần build cùng Git commit vẫn có thể khác khi dependency, env, SDK hoặc signing input thay.

## 24. Chẩn đoán lỗi chỉ ở release: tách build, policy, artifact, backend và thiết bị

Không nên mở ticket “Android release hỏng” rồi tắt optimizer cho xanh. Tách **triệu chứng, tầng ảnh hưởng, bằng chứng và giả thuyết**.

### 24.1. Bảng triage

| Triệu chứng chỉ xảy ra ở release | Nguồn gốc cần kiểm | Evidence/kiểm thử |
| --- | --- | --- |
| `NoSuchMethodError`/serialization crash | R8 remove/rename/inlining, wrong library version | Stacktrace retrace đúng mapping421, minified test |
| `ClassNotFoundException` | Reflection/DI/ServiceLoader | R8 keep rule narrowly, parser/DI unit |
| `UnsatisfiedLinkError` | ABI split, JNI method signature, packaging | `arm64-v8a` APK set, ELF Build IDs, device logs |
| Blank screen after Play install | Dynamic feature/asset/resources missing | Play internal track installed package, manifest/resources |
| OAuth failure after Play signing | Wrong appSigning S1 fingerprint/package | Play cert and API provider config, auth flow |
| Universal/App Links not working | Wrong package SHA256/domain assetlinks | Android verified links state and server assetlinks |
| `SSLHandshakeException` | Debug-only CA, production endpoint/certificate chain | Release NSC/HTTPS trust, signed device test |
| Server 401 only release | Wrong redirect URI/client ID, token storage | Auth requests redacted and backend responses |
| Server 403 on B→73 | **Expected** tenant protection | Contract negative test; app must not display A |
| Android 13 notification prompt missing | Wrong permission/target behavior/user deny | API33+ physical/emulator permissions |
| WorkManager upload never starts | Constraints/doze/release scheduling/permissions | WorkInfo logs/OS battery/network and outbox |
| Proof lost after update | DB migration, file staging, backup/URI grant | 420→421 same-package signed update and checksum |
| A thumbnail visible in B | Tenant cache/session epoch/recycler state leak | UI negative test, backend auth test |
| Two `BB-73` receipts for `op-73` | Backend non-idempotent operation, client changed IDs | Server DB unique test + outbox trace |
| New app too large | R8/resource shrink, ABI/resources, asset pack | APK Analyzer/bundletool per-device sizes |
| App cold start regresses | R8/profile/migration/CPU overhead | Perfetto/Macrobenchmark same device |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Signer/package identity mismatch | Installed cert vs candidate/Play track |
| Play upload reject | Target API/signing/policy/versionCode | Console rejection exact code, correct form factor |

Một kết quả `FAIL_INFRA` khi emulator không boot không chứng minh ứng dụng fail; ngược lại, một report có **0 tests discovered** không thể là success của release quality gate.

### 24.2. Runbook R8 release crash

1. Tái hiện với cùng minified/signed variant và test data synthetic.
2. Lấy source SHA, AGP/R8/SDK versions, package/versionCode, crash build ID và stacktrace.
3. Truy đúng `mapping.txt` của candidate; deobfuscate qua R8 retrace đúng version khi cần.
4. Xác định dynamic reference (reflection/JNI/resource) hoặc dependency mismatch.
5. Viết **unit/integration regression** gãy trước; sửa keep rules/schema code có phạm vi.
6. Tạo **new candidate** và mapping mới; chạy release tests/device smoke.
7. Không tái dùng approval/digest của candidate trước; chỉ promote binary mới nếu gates PASS.
8. Giám sát crash signature theo build sau rollout.

### 24.3. Runbook “người dùng báo đăng nhập chỉ hỏng bản Play”

1. Kiểm installer = Play và thực runtime certificate S1.
2. Kiểm package ID, Android app links/API provider fingerprints, auth redirect URI.
3. Kiểm `BuildConfig.API_BASE_URL`, TLS chain và target environment.
4. Kiểm account tokens/session storage sau update, không log raw bearer token.
5. Nếu backend 401, xử lý authentication; nếu 403 B→73, đó là đúng authorization; không biến 403 thành “update app”.
6. Fix theo controlled release, không tắt certificate verification hoặc cho phép all origins.
7. QA trên Play internal track, xác nhận đúng S1 và A/B isolation.

## 25. Kiểm signed update 420→421 thực tế: hành vi khác fresh install

Một **fresh install** bản 421 trên thiết bị sạch có thể chạy tốt trong khi **cập nhật từ bản 420 có dữ liệu** phá SQLite schema/outbox, KeyStore encryption hay session. Debug install song song app production khác package càng dễ bỏ lỡ lỗi này.

### 25.1. Kịch bản E2E phải giữ đúng chuỗi thời gian

~~~text
Precondition:
  Device Android API33/36 (scenario-specific).
  Play internal installed Delivery 420,
  applicationId com.example.delivery, Play signer S1.
  Account A/org-1 logged in; order73 authorized.
  proof-73 staged 18 MiB; op-73 status PENDING; offline.

Action:
  Put app in background, optionally kill process (separate tests).
  Deploy Delivery 421 through approved Play internal track
  with same package and supported app-signing identity.
  Reopen app, run schema migration, verify bytes/owner/op ID.
  Switch to B/org-2 while old A callback may arrive.
  Reconnect and reconcile with backend as A only if authorized.

Expected:
  A's 18MiB proof preserved, no accidental destructive migration.
  B sees only order91, never proof/order73 from A.
  Backend B GET /orders/73 = 403.
  op-73 retry, if already committed, gets one BB-73 receipt.
  App reports package 421, release isDebuggable=false,
  no debug-only manifest permissions and correct production auth.
~~~

Nếu server chưa commit và client chưa có ACK, điều đúng là retry/resume với same op ID. Nếu A đã logout, client không được tự upload bằng B token; cần reauth/owner-specific reconciliation. **Không nói mỗi test branch đã PASS** khi chưa chạy Play/device/backend.

### 25.2. Tầng kiểm update cần tách

| Scenario | Vì sao tách? |
| --- | --- |
| 420→421 while app foreground | UI/process lifecycle update, install behavior |
| 420→421 while app background | WorkManager/background scheduling and persistence |
| 420→421 after process death | DB/file restore, schema migrations |
| 420→421 low storage | Safe failure and recovery; no destructive cleanup |
| 420→421 after logout A/login B | Tenant-scoped caches/token/WorkInfo |
| 420→421 after server commit/ACK lost | Backend idempotency |
| 420→421 when R8 enabled | Serializer and reflection compatibility |
| 420→421 Play signed S1 | Real signing/version continuity |
| 420→421 feature module not installed | Dynamic feature/asset edge cases |
| 420→421 old OS/API26 | Runtime compatibility/permission changes |

### 25.3. Không thể cài candidate thì làm gì?

Nếu lỗi là `INSTALL_FAILED_UPDATE_INCOMPATIBLE`, kiểm same package/signing certificate/lineage, versionCode và installer; không khuyên gỡ bản cũ. Đặc biệt với staged proof chưa upload, uninstall có thể xóa sandbox/private file. Có thể dùng **test device dữ liệu synthetic** để tái hiện signer mismatch mà không gây rủi ro thật.

Nếu Play internal track chưa phân phối bản mới cho cohort, result là **BLOCKED_DISTRIBUTION**, không xem thành một Android app test PASS. Xác minh app ID, tester membership, track availability, rollout, OS minSdk/ABI và Play processing state.

## 26. Quyết định GO/NO_GO cho release Android: severity thắng số lượng tests

Một Android candidate có thể có 500 unit tests PASS nhưng vẫn bị lỗi P0: B thấy ảnh A, backend ghi hai `BB-73`, hoặc signer U1 không đúng. Không thể dùng tỷ lệ tổng `500/501` để chấp nhận một lỗi bảo mật hoặc dữ liệu. Cổng quality phải **risk-based**, có mức bắt buộc và trạng thái rõ.

### 26.1. Bảng quyết định

| Tình trạng | Quyết định ví dụ |
| --- | --- |
| Release lint/unit/API/device PASS; signed AAB verified; approvals complete | **GO** tới Play track được phê duyệt, có rollout/monitor |
| `isDebuggable=true` trên final package | **NO_GO** |
| R8 release crash khi parse `proof-73` | **NO_GO**, fix+rerun minified suite |
| Debug QA pass, release signed smoke NOT_RUN | **NO_GO/BLOCKED** |
| App A→B làm lộ thumbnail A | **P0 NO_GO**, privacy incident |
| B token GET order73 trả 200 | **P0 NO_GO**, backend authorization |
| `op-73` retry tạo hai receipts | **P0 NO_GO**, server idempotency |
| AAB ký sai upload key U1 | **NO_GO**, Play upload/signing gate |
| Local APK ký U1 không update Play S1 installed | Không kết luận app fault; test đúng signing channel |
| Play reject target API/track/permission | **FAIL_POLICY/DISTRIBUTION**, chưa phát hành |
| API26 device test mandatory nhưng lab down | **BLOCKED_INFRA**, không PASS |
| Optional perf experiment FAIL có waiver/owner | Tùy policy, **không** bỏ P0/security gate |
| Artifact digest khác sau QA | **NO_GO**, cần verify candidate mới |
| Release 421 đã publish nhưng crash tăng bất thường | **PAUSE rollout**, triage/hotfix theo playbook |
| Cleartext production network/cert bypass | **SECURITY NO_GO** |
| Missing R8 mapping/NDK symbols mandatory | **BLOCKED_RELEASE**, fix artifact retention |

Chính sách P0/P1 trong bài là **ví dụ**, cần người sở hữu sản phẩm thống nhất. “GO” chỉ nghĩa **có thể chuyển tới bước/kênh đã phê duyệt**; Play review/staged rollout còn bước riêng. Các statuses:
- `PASS`: stage đã chạy với artifact/build/device xác định và assertions đúng.
- `FAIL_APP`: app/backend behavior sai.
- `FAIL_POLICY`: targetSdk/signing/security/publishing requirement.
- `BLOCKED_INFRA`: device/runner không sẵn.
- `BLOCKED_DISTRIBUTION`: Play track/eligibility chưa cho cài.
- `NOT_RUN`: chưa có attempt.
- `WAIVED_APPROVED`: ngoại lệ có owner/expiry/compensating controls, không thay P0 tùy tiện.

### 26.2. Tổng hợp checks phải kiểm evidence, không chỉ đếm “green”

Một dashboard hiện 95% PASS có thể che một `FAIL_APP` về tenant data leak. Release gate nên:
1. nhận danh sách required checks theo **version, variant, OS/device và track**;
2. kiểm từng check có report/identity matching candidate SHA/hash;
3. không tự coi 0 tests discovered là pass;
4. không xóa first failing attempt sau flaky retry;
5. chặn khi required stage `NOT_RUN/BLOCKED`;
6. yêu cầu approval đúng vai trò từ security/backend/QA khi có thay đổi critical;
7. chỉ promote đúng AAB bytes đã test và ký;
8. monitor/staged rollout và có khả năng pause khi incident.

## 27. Ma trận 48 tình huống release-vs-debug và cách đọc kết quả

Ma trận **RL-01…RL-48** là **kế hoạch test chưa thực thi**. Mỗi case độc lập trừ khi hàng mô tả timeline. Fixture mặc định: Android debug `com.example.delivery.debug`, release `com.example.delivery`, build `2.4.1 (421)`, `minSdk26/targetSdk36`; Play U1 upload/S1 signing; A/`org-1` có proof18MiB của order73, B/`org-2` chỉ order91; backend dedup `op-73` → tối đa một `BB-73`.

| ID | Tình huống hoặc dữ kiện | Expected/đường test phù hợp |
| --- | --- | --- |
| **RL-01** | `assembleDebug` PASS, chưa build release | Release `NOT_RUN`, chưa GO |
| **RL-02** | `:app:bundleRelease` FAIL do R8 | `FAIL_BUILD`, debug PASS không che release |
| **RL-03** | `isDebuggable=true` trên final release APK | `FAIL_POLICY`, chặn phát hành |
| **RL-04** | Debug package `com.example.delivery.debug` | Không phải same-package update release |
| **RL-05** | Release `versionCode=420` nhưng previous track có420 | Versioning/update block, nâng code đúng policy |
| **RL-06** | `versionName=2.4.1` giống hai different builds | Không dùng nhãn để nhận diện artifact |
| **RL-07** | `compileSdk36` nhưng `targetSdk35` | Không nhầm compile API với Play target policy |
| **RL-08** | Phone/tablet update nộp Play ngày 15/12/2026 target35 | Không đạt requirement thường API36+ |
| **RL-09** | Wear OS app target35 ở cùng ngày | Áp yêu cầu Wear OS riêng theo Play |
| **RL-10** | `src/debug` chứa inspector, `src/release` không có | Kiểm APK packaged, không dựa duy nhất path |
| **RL-11** | Library manifest thêm exported receiver | Manifest diff/audit, không bỏ vì app source sạch |
| **RL-12** | Release `android:exported=true` provider không có auth | Security gate FAIL, review/component access |
| **RL-13** | Debug trust CA `dev_test_ca`, release không có | Expected network security separation |
| **RL-14** | Release dùng `trustAllCertificates` để fix SSL | **NO_GO** security, sửa TLS/cert root cause |
| **RL-15** | `BuildConfig.API_BASE_URL` release trỏ staging | FAIL backend configuration |
| **RL-16** | Private server API key nằm trong `BuildConfig` | Secret leak blocker, rotate and remove |
| **RL-17** | Release log raw bearer token/`proof-73` path | Privacy/security FAIL, redaction |
| **RL-18** | R8 removes reflective JSON model field | `FAIL_APP` minified integration, scoped rules |
| **RL-19** | R8 mang nhầm class plugin `Class.forName` | Release-only class-loading test FAIL |
| **RL-20** | JNI `libproofcodec.so` missing arm64 ABI | Device/ABI release smoke FAIL |
| **RL-21** | Dynamic resource removed by shrinker | Release resource regression, fix references/keep |
| **RL-22** | `mapping.txt` của build420 dùng crash421 | Wrong mapping, require exact release artifact |
| **RL-23** | Native symbols Build ID không trùng `.so` | Symbols mismatch, don't claim symbolicated |
| **RL-24** | Baseline Profile missing khi package policy yêu cầu | Packaging/performance gate according to policy |
| **RL-25** | QA `adb install delivery-421.aab` | Sai artifact type; bundletool/Play APKs |
| **RL-26** | Local bundletool APK signed debug, Play installed S1 | Không dùng làm update-in-place bằng signer khác |
| **RL-27** | AAB ký bằng U1, Play APK ký S1 | Đúng mô hình Play App Signing, kiểm từng chặng |
| **RL-28** | APK mới ký X1, installed Play signer S1 | Update signature mismatch, không uninstall user data |
| **RL-29** | Play upload AAB sai upload cert U1 | Upload/signing gate FAIL |
| **RL-30** | OAuth provider chỉ đăng ký debug cert | Play S1 authentication may fail; add actual cert |
| **RL-31** | API26 device missing, test required | `BLOCKED_INFRA`, not PASS |
| **RL-32** | `assembleDebugAndroidTest` PASS nhưng chưa chạy | Test APK built, instrumentation `NOT_RUN` |
| **RL-33** | Android13 notification denied | UX fallback; không xóa pending WorkManager op |
| **RL-34** | Android16 background restriction khác debug tests | Physical/device OS test; không bypass target |
| **RL-35** | Play split ABI/resource missing feature | Play/internal bundletool smoke FAIL |
| **RL-36** | Deep link verified domain fingerprint wrong S1 | App links/auth route release FAIL |
| **RL-37** | A staged proof18MiB ở build420 rồi update421 | File+hash/owner/op ID must persist |
| **RL-38** | Process killed giữa DB schema migration | Atomic recovery; not destructive wipe |
| **RL-39** | A logout/B login, old callback A arrives | UI B must not display A thumbnail/proof |
| **RL-40** | Token B GET order73 trên signed release | Backend **403** regardless app signer |
| **RL-41** | ACK lost after server committed `op-73` | Retry same operation, only one `BB-73` |
| **RL-42** | WorkManager runs B token against A upload | Tenant guard/cancellation, no cross-owner submit |
| **RL-43** | Release pass JUnit policy only, no Play signed smoke | Signed distribution gate `NOT_RUN` |
| **RL-44** | 500 unit PASS + 1 P0 A/B leak | **NO_GO**, count doesn't trump severity |
| **RL-45** | Artifact tested hash A, upload recompiled hash B | **NO_GO**, provenance mismatch |
| **RL-46** | Test report uploaded OK but tests themselves FAIL | Required checks remain FAIL |
| **RL-47** | Internal Play track no update visible to tester | `BLOCKED_DISTRIBUTION`; account/track/OS |
| **RL-48** | Staged rollout crash/outbox failures spike | Pause rollout, analyze by build/OS/ABI |

### 27.1. Coverage theo nhóm để tránh lẫn test layer

| Nhóm | Case IDs | Bằng chứng tối thiểu |
| --- | --- | --- |
| Build config/versioning | RL-01…RL-10 | Gradle variant metadata, CI task output |
| Manifest/security config | RL-11…RL-17 | Merged manifest/NSC/secret scan |
| R8/NDK/ART | RL-18…RL-24 | Minified tests, mapping/symbol identities, profile |
| AAB/Play/signing | RL-25…RL-30 | Signing certificates/digests, Play install |
| Device/permission/feature split | RL-31…RL-36 | Device OS/ABI, instrumentation and deep-link evidence |
| Offline/privacy/idempotency | RL-37…RL-42 | Owner-scoped DB/WorkManager, backend contracts |
| Gate/provenance/rollout | RL-43…RL-48 | CI results, immutable artifact, Play telemetry |

**Quan trọng:** RL-27 (đúng signer theo Play) và RL-40 (B bị từ chối order73) là hai bảo đảm **khác nhau**. Một bài kiểm chữ ký hợp lệ không chứng minh server authorization. Các case có `NOT_RUN`/`BLOCKED` không được gắn PASS chỉ vì đáp án lý thuyết rõ ràng.

### 27.2. Một result record có trạng thái chưa thực thi

~~~json
{
  "caseId": "RL-39",
  "releaseCandidate": "delivery-android-2.4.1-421",
  "sourceRevision": "REPLACE_GIT_SHA",
  "variant": "release",
  "device": "NOT_SELECTED",
  "installedChannel": "NOT_VERIFIED",
  "expected": "B cannot see A proof after account switch",
  "actual": null,
  "status": "NOT_RUN",
  "attachments": [],
  "owner": "mobile-qa"
}
~~~

Không đưa ảnh chứng từ thật hoặc token vào screenshots/test logs. Với test thật, lưu versionCode, package, installer, test source, time, device/OS/ABI, raw run report, account fixture namespace và expected/actual. Khi flaky, giữ first failure và ghi rerun; không tự kết luận app ổn chỉ vì lần sau xanh.

## 28. Bài thực hành: quyết định phát hành Delivery 421 khi debug đã xanh

### 28.1. Dữ liệu D1–D4 đầy đủ để tự giải

Các case **P01–P20 độc lập** trừ khi một case nói rõ timeline; không cộng tổng số phiên, thời lượng hay receipts của các nhánh khác nhau.

**D1 — Gradle/build config:**

~~~text
Android applicationId (release): com.example.delivery
Debug applicationId:          com.example.delivery.debug
Release 420 -> 421, versionName: 2.4.0 -> 2.4.1
minSdk: 26; compileSdk: 36; targetSdk: 36
Debug isDebuggable=true, R8 off, staging HTTPS endpoint
Release isDebuggable=false, R8 on, production HTTPS endpoint
Google Play app: normal Android phone/tablet, target API policy Dec 2026
Play upload key U1, Play app-signing key S1
~~~

**D2 — Signed candidate và artifact evidence (mỗi câu hỏi có input riêng):**

~~~text
Candidate A: source revision R421 (symbolic), signed upload AAB
             artifact hash A (symbolic), release tests A = PASS
Candidate B: rebuild from same revision but dependency changed,
             artifact hash B (symbolic), B != A
QA branch: APKs locally generated by bundletool may use debug signing
Store branch: Play-generated device APKs signed with S1
No actual SHA-256/cert fingerprint is supplied in this exercise.
~~~

**D3 — Delivery state/privacy:**

~~~text
Owner A / org-1 authorized order73
proof-73 staged: 18 MiB = 18,874,368 bytes
Upload op-73 pending, server receipt must be <=1 BB-73
Owner B / org-2 authorized order91 ONLY
Backend request B GET /orders/73 => 403
After A logout/B login, callbacks/resources from A must be
rejected from B UI even if APK signer S1 is verified.
Test versions: Play release420 -> Play release421
~~~

**D4 — Phép tính và kết quả kiểm độc lập:**

~~~text
D4-A: Universal APK: 42 MiB; device-specific install package: 31 MiB
D4-B: Upload proof chunks: 256 KiB per chunk; staged proof = 18 MiB
D4-C: Cohort eligible accounts: 10,000
      Play staged rollout 5% then 20% cumulative (synthetic)
D4-D: Release CI reports 500 unit PASS, 1 P0 privacy FAIL,
      8 device tests NOT_RUN due to infrastructure issue.
~~~

Tỷ lệ D4-C là phép tính lý thuyết trên tập đủ điều kiện, **không là số actual installs**. D4-A so hai artifact khác hình thức, không thể quy công giảm size hoàn toàn cho R8. `MiB=1.048.576 byte`, `KiB=1.024 byte`; `42−31=11 MiB`.

### 28.2. Hai mươi tình huống thực hành

| Nhánh | Input | Câu hỏi cần giải |
| --- | --- | --- |
| **P01 — D1** | `assembleDebug` PASS nhưng chưa build release | Đã đủ điều kiện phát hành chưa? |
| **P02 — D1** | `applicationIdSuffix=".debug"` | Có phải cài debug421 cập nhật release420 in-place không? |
| **P03 — D1** | Debug API staging, release production | Gate nào cần kiểm trước Play upload? |
| **P04 — D1** | Debug R8 off, release R8 on | Làm sao chứng minh serializer/JNI không gãy? |
| **P05 — D1** | Final packaged release `isDebuggable=true` | GO/NO_GO và remediation? |
| **P06 — D1** | TargetSdk35 trên phone Play release 15/12/2026 | Đạt yêu cầu Play thường không? |
| **P07 — D1** | Debug package dùng debug cert, Play device APK dùng S1 | API provider cần fingerprint nào? |
| **P08 — D2** | Candidate A QA PASS, candidate B hash khác A | Có thể upload B dựa vào report A không? |
| **P09 — D2** | Local bundletool APK có debug signer | Có thể dùng nó update máy đang cài Play S1 không? |
| **P10 — D2** | AAB signed U1, Play device APK S1 | U1≠S1 có đồng nghĩa tamper không? |
| **P11 — D3** | Proof18MiB staged rồi update420→421 | Test trạng thái nào trước và sau? |
| **P12 — D3** | A logout/B login, callback proof A đến muộn | Màn B và backend cần assert gì? |
| **P13 — D3** | ACK mất sau server commit `op-73`, retry ba lần | Biên nhận authoritative tối đa bao nhiêu? |
| **P14 — D3** | Lỗi signer update và local proof chưa upload | Có nên đề nghị uninstall để cài candidate mới? |
| **P15 — D4-A** | APK universal42MiB, device package31MiB | Chênh lệch số MiB và % so 42MiB? |
| **P16 — D4-B** | 18MiB file, chunk256KiB | Số chunks khi chia đều? |
| **P17 — D4-C** | 10.000 users, 5%→20% cumulative | Số targeted tối đa ở mỗi stage? |
| **P18 — D4-D** | 500 tests PASS, một P0 privacy FAIL, tám NOT_RUN | GO/NO_GO? |
| **P19 — Security** | Release NSC trust debug CA và BuildConfig chứa admin secret | Có được ký AAB rồi “fix bằng hotpatch” không? |
| **P20 — End-to-end** | AAB signed, package/version correct, Play internal/device/tenant tests NOT_RUN | Status release candidate và next step? |

### 28.3. Bài nộp thực hành mở rộng

1. Viết một bảng diff **BuildConfig/debug/release/packaged manifest** cho app thật; không sao chép giá trị từ giả định.
2. Tạo Gradle configuration release có R8 thích hợp với AGP **đang dùng**, không trộn DSL 9.3+ và DSL legacy vô căn cứ.
3. Viết check `isDebuggable=false`, đúng `applicationId`/versionCode/minSdk/targetSdk từ **artifact**.
4. Xây test release-only serializer/reflection path cho `proof-73`, tránh giữ toàn bộ packages không cần thiết.
5. Mô tả bundletool `build-apks/install-apks` cùng caveat signer local và Play signer.
6. So upload signer U1 vs runtime signer S1, phân biệt fingerprint của certificate với hash AAB.
7. Tạo test Android13+ deny `POST_NOTIFICATIONS` và process death/backoff của WorkManager.
8. Tạo integration B→73 HTTP403 và UI account-switch negative test.
9. Tạo backend ACK-loss injection; assert đúng một `BB-73` dù client retry 3 lần.
10. Viết migration 420→421 giữ staged file size/hash/owner/op ID, thử low disk.
11. Chọn API26 device path và API36 emulator/physical release-path, nêu nếu infrastructure không có.
12. Định nghĩa retention mapping.txt/native symbols theo build và cách đối chiếu native Build ID.
13. Viết manifest có Git SHA, toolchain, upload AAB digest, signer U1, Play device signer S1, tests và approval.
14. Tạo cổng phát hành trả `NOT_RUN` khi không có Play internal signed smoke, không trả PASS vì `assembleRelease`.
15. Phân biệt `FAIL_APP`/`FAIL_POLICY`/`BLOCKED_DISTRIBUTION` khi Play upload bị từ chối.
16. Thiết kế release CI không đưa private keys cho PR từ fork.
17. So sánh baseline profile packaged trong AAB/Play internal vs internal app sharing có hạn chế.
18. Kế hoạch staged rollout/canary và metrics theo version/OS/ABI/tenant privacy.
19. Chẩn đoán giả thuyết khi debug SSL OK nhưng release chỉ `SSLHandshakeException`.
20. Viết báo cáo GO/NO_GO có raw evidence và người phê duyệt, không dùng fixture `R421` như Git SHA thật.

### 28.4. Đáp án độc lập để tự đối chiếu

| Nhánh | Kết quả |
| --- | --- |
| **P01** | **Chưa**; cần build/lint/test release, ký/đóng gói/verify, device smoke và approval |
| **P02** | **Không**; `.debug` là package khác, không test migration 420→421 thực |
| **P03** | API production TLS/auth/backend schema, Config/manifest, no secrets/debug flags, permission E2E |
| **P04** | Minified release tests cho parser/reflection/JNI + mapping đúng build, scope keep rules |
| **P05** | **NO_GO**; sửa build config/manifest, rebuild candidate và rerun evidence |
| **P06** | **Không** cho phone/tablet thông thường, vì Play yêu cầu target API36+ từ 31/08/2026 |
| **P07** | Package production + **runtime Play app-signing cert S1**, không chỉ debug/upload U1 |
| **P08** | **Không**; B là artifact mới, cần verify/test/approve B hoặc upload đúng A |
| **P09** | Không mặc nhiên; debug signer khác S1, cần correct signing/Play internal upgrade path |
| **P10** | **Không**; đó là hai khóa khác chặng theo Play App Signing |
| **P11** | File18MiB hash/size, owner A, immutable `op-73`, DB migration, re-auth and reconciliation |
| **P12** | UI B không hiện A; backend B→73 trả 403, callback epoch/tenant guard |
| **P13** | **Một `BB-73`** tối đa theo server idempotency, không hứa chỉ một transport attempt |
| **P14** | **Không uninstall**; giữ sandbox/outbox và sửa signing/track/lineage |
| **P15** | **11 MiB**; `11/42 × 100 ≈ 26,19%`, không quy hết về R8 |
| **P16** | `18×1024/256 = 72 chunks`, chưa tính protocol overhead |
| **P17** | 5% **500**, 20% cumulative **2.000**, không cộng 500 lần nữa |
| **P18** | **NO_GO P0**; 8 tests NOT_RUN còn chặn nếu mandatory |
| **P19** | **SECURITY NO_GO**; xóa secrets, rotate, release NSC correct, rebuild & retest |
| **P20** | **NO_GO/BLOCKED_RELEASE**; hoàn thiện Play internal device/tenant gates, verify manifest/approval |

### 28.5. Rubric đánh giá

- **Đúng build variant và package/manifest/SDK policy (25%)**: debug/release khác nhau và artifact verification.
- **R8/signing/bundle/Play distribution (25%)**: đúng U1/S1, APK/AAB, keeping symbols và minified behavior.
- **Chất lượng/privacy/offline (30%)**: 420→421 migration, 18MiB proof A/B isolation và `op-73` idempotency.
- **GO/NO_GO, bằng chứng và phép tính (20%)**: statuses trung thực, digest/provenance, 11/42, 18MiB/256KiB, rollout.

Điều kiện tối thiểu: giải thích chính xác vì sao **debug pass ≠ signed release pass**, không chấp nhận `isDebuggable=true`/dữ liệu rò, không coi signed AAB là đã cài được qua Play, và không làm mất `proof-73` của user để “sửa” vấn đề signing.

## 29. Runbook chuẩn bị, kiểm tra và xử lý release Android

### 29.1. Mười tám bước trước khi mở Play rollout

1. **Xác định scope:** Android phone/tablet, Wear OS, Android TV/Automotive/XR hay app private; chọn đúng target API policy hiện hành và OS test matrix.
2. **Khóa nguồn:** protected Git SHA, review changes, sạch working tree, versionCode/versionName, release branch/feature flags.
3. **Khóa toolchain:** JDK/Gradle Wrapper/AGP/Kotlin, compileSdk/targetSdk/minSdk, NDK và dependency lock/checksum; ghi runner image/version.
4. **Chọn variant:** `release` hoặc flavor-specific release, không nhầm `debug`/`staging`; kiểm package/applicationId cuối.
5. **BuildConfig:** đúng production HTTPS endpoint, feature flags được approve; không có credential bí mật trong binary.
6. **Source/dependency scan:** loại debug-only modules/inspectors/test fixtures; kiểm thư viện bên thứ ba/SDK data collection.
7. **Merged manifest review:** permissions/exported components/providers/app links/backup config, `android:debuggable=false` và debug network CA không lọt.
8. **R8 optimization:** bật theo AGP DSL tương thích, kiểm shrinking/obfuscation/keep rules bằng minified tests, không bỏ bug bằng global disable.
9. **Lint/unit:** chạy `lintRelease`/`testReleaseUnitTest`, kiểm số tests phát hiện và raw reports.
10. **API contract:** auth A/B và backend B→73=403; `op-73` retry/ACK loss có một `BB-73`, synthetic staging services.
11. **Build signed candidate AAB:** protected upload key U1, không cấp keystore hoặc Play credentials cho PR untrusted.
12. **Verify artifact:** AAB JAR signature/upload cert, package/versionCode/targetSdk, permissions, final digest, R8 mapping/NDK symbols.
13. **Bundletool split smoke:** APKs sinh từ **cùng AAB** đã verified; thử ABI/density/language/dynamic features; hiểu ký local khác Play.
14. **Play internal track:** tải app ký bởi S1 trên thiết bị phù hợp, test auth/OAuth/app links/permissions/camera; có approval của QA.
15. **Upgrade 420→421:** giữ `proof-73` 18 MiB, owner A, operation `op-73`/DB migration/process death/account B isolation.
16. **Release perf/security gates:** cold start/ANR/size/vitals budgets, secret scanning, logs redaction, privacy/accessibility, target API/form-factor policy.
17. **Approve/promotion:** release manifest có source SHA, hashes, signing identity, test statuses; upload **same approved AAB bytes**.
18. **Phát hành có giám sát:** Play review, phased rollout có cohort, crash/ANR/login/outbox telemetry, pause/hotfix/communication nếu issue.

### 29.2. Anti-pattern đáng chặn

| Anti-pattern | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| `assembleDebug` xanh ⇒ GO | Bỏ qua R8/signing/permissions production | Release variant and signed smoke |
| Dùng `.debug` package để chứng minh upgrade | OS coi là app khác | Same-package 420→421 update |
| Đổi `targetSdk` cho hợp Play mà không chạy tests | Behavior/permission changes | OS matrix + code/manifest audit |
| `BuildConfig` chứa server private secret | Dễ decompile/extract | Backend vault and scoped public identifiers |
| Release endpoint vẫn là staging | Sai tenant/database/token | Verify final BuildConfig and API contracts |
| Release `isDebuggable=true` | Debugger/inspection attack surface | Package manifest check and rebuild |
| Debug CA được trust production | MITM surface | Strict release NSC, verify TLS |
| Disable all R8 cho xong | Không sửa root cause, size/perf risk | Narrow keep rules and minified tests |
| Tắt log hoàn toàn nên không có diagnostic | Không điều tra crash/operations | Redacted structured telemetry, symbols |
| Giữ mọi class bằng broad keep rules | Mất optimization và che lỗi | Scoped rules with tests |
| Dùng `assembleDebugAndroidTest` như test đã chạy | Chỉ build instrumentation APK | Connected/managed-device executions |
| Một emulator API36 thay API26 minSdk test | Không có coverage API26 | Connected/physical/API26 lab |
| AAB đưa thẳng cho `adb install` | AAB không là APK | bundletool/Play-generated APKs |
| `apksigner` dùng ký AAB | Sai artifact/tool | AGP/JAR signing for upload bundle |
| So Play device cert S1 với U1 rồi báo giả | Khác chặng Play Signing | Check correct signer per artifact |
| Cài local APK ký U1 đè Play app S1 | Update signature mismatch | Play internal track or approved signer lineage |
| Cố uninstall bản cũ để sửa signature error | Mất sandbox/outbox | Preserve data and fix signing/track |
| Mapping/R8 symbols dùng file `latest` | Retrace nhầm crash build | Versioned exact mapping and Build IDs |
| Bấm build lại sau QA rồi upload | Candidate bytes khác | Immutable digest promotion |
| Analytics raw proof/tenant IDs | Privacy leak | Synthetic/bucketed/opaque telemetry |
| Unit tests xanh, backend 403 chưa test | Không bảo vệ cross-tenant read | API and device E2E P0 gate |
| Crash-free tăng nên coi privacy PASS | B thấy A data có thể không crash | Negative UI/backend assertions |
| CI device unavailable tự ghi PASS | False evidence | `BLOCKED_INFRA`, rerun device lab |
| 0 tests discovered nhưng exit0 | Test filter config sai | Min expected test-count and report parser |
| 500 tests PASS che 1 P0 FAIL | Severity không tuyến tính | P0 gate fails release |
| Upload Play production ngay sau ký | Chưa approvals/tracks | Protected environments and staged rollout |
| Coi Play upload receipt là publish | Review/store processing/availability khác | Check exact track/state |
| Rollback = bắt toàn bộ máy cài binary cũ | Mobile installed versions phân tán | Pause rollout, compatible API, hotfix |
| Dùng Play Vitals tổng thể mà không lọc build | Ẩn regression nhỏ | Per-version/OS/ABI/cohort telemetry |

### 29.3. Checklist debug→release có thể audit

- [ ] `MODULE_LOCATION`/task scope chỉ một artifact, release candidate đúng application module.
- [ ] `applicationId=com.example.delivery` (release), `com.example.delivery.debug` không bị đem upload.
- [ ] `versionCode=421` tăng đúng so 420; `versionName=2.4.1` và code identification rõ.
- [ ] `compileSdk/targetSdk/minSdk` được xác nhận từ final artifact; target API đáp ứng policy Play theo loại app.
- [ ] AGP/Gradle/JDK/SDK/NDK versions khóa và lưu; không dependency dynamic release.
- [ ] Debug-specific classes/menus/services/dependencies/assets không còn trong release.
- [ ] `BuildConfig.DEBUG=false` và `isDebuggable=false` được verify trong final APK.
- [ ] No production token/private key/secret in `BuildConfig`, `res/raw`, manifest placeholders.
- [ ] Release backend HTTPS URL/redirect/auth config và certificates đúng.
- [ ] Release network security config không trust debug CA/test hosts.
- [ ] Merged manifest/exported components/permissions/app links/file providers được review.
- [ ] Permission grant/revoke trên API33/36; notification fallback và background constraints đúng.
- [ ] R8 shrinking/optimization đúng DSL AGP, unit/integration minified tests được chạy.
- [ ] Reflection/serialization/DI/JNI and dynamic resources paths có release regression.
- [ ] R8 mapping và NDK symbols/Baseline Profiles có actual evidence, đúng build/ABI nếu áp dụng.
- [ ] LintRelease/testReleaseUnitTest outputs, zero test discovery check, raw reports lưu.
- [ ] API negative test B GET order73=403, auth scope và server idempotency được chạy.
- [ ] A/B UI account isolation và callback epoch guard qua process death/upgrade được chạy.
- [ ] Proof 18 MiB/immutable `op-73`/one `BB-73` không mất hoặc trùng qua 420→421.
- [ ] Camera/Photo Picker URI/FileProvider/low disk/revocation và localization/a11y được kiểm.
- [ ] AAB signed đúng Play upload U1; không coi debug keystore là release signing.
- [ ] Play APK signer S1, OAuth provider/API fingerprint và app links được đối chiếu.
- [ ] AAB và APK splits đúng ABI/density/language/dynamic features, bundletool/Play tested.
- [ ] Release performance/size/ANR/jank measured trên devices/OS đã xác định.
- [ ] APK/AAB digest computed from final artifact; release manifest/source SHA verified.
- [ ] Không rebuild giữa QA/approval/upload; artifact registry giữ immutable candidate.
- [ ] Required test results không `NOT_RUN`/`BLOCKED`; nếu có → NO_GO theo policy.
- [ ] Security/privacy scan không có P0/critical issues, logging synthetic/redacted.
- [ ] Play internal/candidate signed smoke trên same-package device update hoàn tất.
- [ ] Store target API/policy/app content/data safety approvals được kiểm theo Play Console.
- [ ] Rollout cohorts/monitoring/stop criteria/feature fallback và on-call đã chuẩn bị.
- [ ] QA academic STEP6, actual app builds and Play publishing **chưa được làm trong bài Markdown này**.

### 29.4. Báo cáo release giả định phải để trạng thái chưa chạy

~~~yaml
release: "Delivery Android 2.4.1 (421)"
gitRevision: "REPLACE_VERIFIED_SOURCE_SHA"
variant: release
applicationId: "com.example.delivery"
versionCode: 421
targetSdk: 36
uploadAabSha256: "NOT_CAPTURED"
uploadKeyVerified: NOT_RUN
playDeviceSignerVerified: NOT_RUN
debuggableFalseVerified: NOT_RUN
manifestSecurityDiff: NOT_RUN
lintRelease: NOT_RUN
testReleaseUnitTest: NOT_RUN
r8MinifiedRegression: NOT_RUN
bundletoolSplitInstall: NOT_RUN
playInternalSignedInstall: NOT_RUN
upgrade420to421PreservesProof: NOT_RUN
tenantBOrder73Forbidden: NOT_RUN
op73ExactlyOneReceipt: NOT_RUN
androidApi26Coverage: NOT_RUN
androidApi36Coverage: NOT_RUN
requiredApprovals: []
decision: NO_GO
reason: "No signed artifact and device/API execution evidence"
~~~

Các giá trị `NOT_RUN` đúng vì đây là **dữ liệu giảng dạy**. Một bản báo cáo phát hành thật phải lấy status/hashes từ tool evidence và branch/track phù hợp. Chỉ khi execution thực có result mới có thể chuyển status; không tự kết luận `Play device signed S1` từ việc file AAB được đặt tên release.

### 29.5. Phân công trách nhiệm

| Vai trò | Chủ trách nhiệm |
| --- | --- |
| Android developer | Build types/flavors, source sets, R8/manifest, app permissions, Kotlin code |
| QA/device lab | OS26/33/36, signed upgrades, camera/background/file/offline E2E |
| Backend team | Tenant B→73 auth, `op-73` dedup, schema compatibility and API rollout |
| Release engineering | U1/S1 keys, signed AAB, Play Console tracks, release manifest, artifact registry |
| Security/privacy | CI secrets, exported components, TLS policy, logs/PII, supply chain |
| Product | Release scopes, severity/waivers, staged rollout and communication |
| Incident on-call | Crash/ANR/outbox monitoring, pause rollout, hotfix/rollback plan |

Một lỗi debug inspector lọt release có thể là trách nhiệm shared Android/security; một lỗi B nhìn A có thể đi qua local UI/backend. Không đổ mọi sự cố vào “Play signing” mà bỏ kiểm dữ liệu/hợp đồng server.

## 30. Tài liệu chính thức, câu hỏi tự đánh giá và kết luận

### 30.1. Android build variants, manifests, R8 và artifacts

- Android Developers — [Configure build variants](https://developer.android.com/build/build-variants): `buildTypes`, flavors, `applicationIdSuffix`, variant source sets/dependencies.
- Android Developers — [Manage manifest files](https://developer.android.com/build/manage-manifests): merge priority, Merged Manifest view, manifest-merger logs và xử lý library manifests.
- Android Developers — [Prepare your app for release](https://developer.android.com/studio/publish/preparing/): cấu hình release, tắt debugging, logs, optimization, keys và device testing.
- Android Developers — [Build your app for release](https://developer.android.com/build/build-for-release): Android Studio Generate Signed Bundle/APK, debug/release outputs và ký gói.
- Android Developers — [Build from the command line](https://developer.android.com/build/building-cmdline): Gradle tasks, AAB/APK, CI build variants.
- Android Developers — [Enable app optimization with R8](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization): AGP 9.3+ `optimization.enable` và legacy shrinking configuration.
- Android Developers — [Adopt optimizations incrementally](https://developer.android.com/topic/performance/app-optimization/adopt-optimizations-incrementally): giảm rủi ro R8/reflection với migration có kiểm soát.
- Android Developers — [Keep rules overview](https://developer.android.com/topic/performance/app-optimization/keep-rules-overview): giải thích missing rules, keep syntax và nguyên tắc scope.
- Android Developers — [R8 optimization and retracing](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization): bản đồ obfuscation/stacktrace diagnostic theo build.
- Android Developers — [Android App Bundle testing](https://developer.android.com/guide/app-bundle/test): `bundletool`, APK sets, deploy từ AAB và dynamic feature tests.
- Android Developers — [Android App Bundle overview](https://developer.android.com/guide/app-bundle): split APKs và delivery/asset/feature modules.
- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing): upload U1 vs app-signing S1, key custody, key upgrade và Play signing.
- Android Developers — [apksigner](https://developer.android.com/tools/apksigner): `verify` APK, `--print-certs`, signing schemes.
- Android Developers — [Native debug symbols](https://developer.android.com/build/include-native-symbols): `SYMBOL_TABLE`/`FULL` và native diagnostic artifacts.
- Android Developers — [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): ART pre-compilation, packaging và distribution-dependent performance.

### 30.2. Play policy, permissions, bảo mật và kiểm thử

- Android Developers — [Google Play target API level requirements](https://developer.android.com/google/play/requirements/target-sdk): **31/08/2026**, API36+ thông thường và ngoại lệ theo form factor; kiểm thay đổi về sau.
- Google Play Console Help — [Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): app availability, deadline/extension/exception theo track và loại ứng dụng.
- Android Developers — [Application manifest element](https://developer.android.com/guide/topics/manifest/application-element): `android:debuggable`, `usesCleartextTraffic`, `networkSecurityConfig`, backup flags.
- Android Developers — [Network Security Configuration](https://developer.android.com/privacy-and-security/security-config): trust anchors, debug overrides và production cleartext policy.
- Android Developers — [Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): Android13+ `POST_NOTIFICATIONS`, deny/grant behaviors.
- Android Developers — [Foreground services](https://developer.android.com/develop/background-work/services/fgs): service types, permissions, background restrictions.
- Android Developers — [Gradle Managed Devices](https://developer.android.com/studio/test/managed-devices): virtual devices, Android API support, execution/sharding and results.
- Android Developers — [Test from command line](https://developer.android.com/studio/test/command-line): unit and instrumentation tasks với variants.
- Android Developers — [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl): worker/constraint controlled tests.
- Android Developers — [Android Vitals](https://developer.android.com/topic/performance/vitals): crash/ANR metrics theo build/release.
- Android Developers — [Android Benchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): startup/frames/performance tests theo môi trường.
- OWASP — [Mobile Application Security](https://mas.owasp.org/): privacy/security test threats, không thay server authorization.
- GitHub Docs — [Secure use of Actions](https://docs.github.com/en/actions/reference/security/secure-use): workflow secret protection, least privilege, dependencies và untrusted PR code.
- Gradle — [Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksum/signature của dependency graph và supply-chain integrity.

### 30.3. Hai mươi câu hỏi tự kiểm

1. Vì sao `:app:assembleDebug` PASS không chứng minh `bundleRelease` đã hoạt động?
2. `buildTypes`, `productFlavors` và source sets quyết định điều gì?
3. Tại sao `applicationIdSuffix=".debug"` không thể dùng test update-in-place với app release?
4. `BuildConfig.DEBUG=false` có đồng nghĩa app không lộ credential/logs không?
5. Khi dùng AGP 9.3+, vì sao không kết luận release thiếu R8 chỉ vì không thấy `isMinifyEnabled`?
6. Điều gì xảy ra khi reflective serializer bị đổi field tên bởi R8?
7. Tại sao nên giữ `mapping.txt` đúng versionCode/source SHA, không đặt `mapping-latest.txt`?
8. Manifest nào mới là sự thật khi kiểm release: file `src/main` hay merged/package manifest?
9. Vì sao cần audit permissions/exported components do thư viện AAR đưa vào?
10. NSC `debug-overrides` và release trust anchors khác nhau ra sao?
11. `minSdk`, `compileSdk`, `targetSdk` và minimum API Google Play policy khác gì?
12. Theo chính sách Play ngày 15/12/2026, app Android phone/tablet mới/update phải target API nào?
13. Upload key U1 khác Play app signing key S1 ở chặng nào?
14. AAB có cài trực tiếp bằng `adb install` không?
15. Một `.apks` do bundletool build local với debug signer có tự chứng minh Play signed update không?
16. Tại sao `assembleDebugAndroidTest` không đồng nghĩa instrumentation tests đã chạy?
17. Bản 421 cài sạch thành công có chứng minh dữ liệu của bản 420 được migrate đúng không?
18. Nếu B xem được `proof-73` của A mà app không crash, GO hay NO_GO?
19. Một artifact hash mới sau khi QA có được tái dùng approval cũ không?
20. Khi 500 unit tests PASS nhưng Play internal signed smoke `NOT_RUN`, status release phải là gì?

**Hướng tự đối chiếu:** (1) khác variant/optimizer/config; (2) tạo binary nguồn/resources/dependencies khác; (3) OS app identity khác; (4) không, cần verify final artifact/logs; (5) dùng `optimization { enable=true }` DSL có hỗ trợ; (6) parse/reflection có thể lỗi hoặc field thay; (7) đúng stacktrace của build; (8) packaged merged manifest; (9) dependencies có thể mở attack surface; (10) debug CA chỉ cho context phù hợp, release trust policy riêng; (11) min OS, compile APIs, runtime behaviors, store submission policy; (12) **API36+** cho app phone/tablet thông thường từ 31/08/2026; (13) CI upload AAB vs Play APK device; (14) không, dùng bundletool/Play; (15) không; (16) chỉ biên dịch AndroidTest APK; (17) không, phải test same-package signed update với pending data; (18) **NO_GO P0 privacy**; (19) không, phải verify candidate mới; (20) **NOT_RUN/BLOCKED_RELEASE**, không PASS.

### 30.4. Bảy điểm neo nên ghi nhớ

1. **Debug khác release ở cấu hình được đóng vào binary**: ID, source sets, flags, manifest, network và signing.
2. **R8 là một thay đổi hành vi có khả năng gây regression**: test minified production paths, không tin chỉ debug.
3. **Final packaged manifest và APK/AAB evidence quan trọng hơn source assumptions**.
4. **Play upload AAB và Play-distributed APK không cùng một artifact**: U1/S1, bundletool và installer.
5. **Signed release update phải kiểm dữ liệu thật qua 420→421**, bao gồm offline proof, tenant và background jobs.
6. **Chữ ký đúng không thay backend authorization**: B→73 vẫn 403, `op-73` backend idempotency.
7. **Chỉ promote artifact đã được verify và test với evidence**: GO/NO_GO chịu ràng buộc P0, required gates và policy.

**Kết luận:** chuẩn bị release build Android là kiểm soát một **sản phẩm nhị phân khác** với debug: Gradle variant, merged manifest, cấu hình quyền/TLS, R8 optimization, runtime dependencies, backend endpoints, Play signing và APK split delivery. Cần build và test **đúng release variant**, xem final package có `debuggable=false`, endpoint/permission/trust policy phù hợp, và thử các đường dễ gãy vì shrinking, reflect/JNI, Auth/Deep links, WorkManager, camera/Photo Picker, backup/outbox. Với Google Play, dùng signed AAB upload U1, xác minh APK được Play ký S1, kiểm nội bộ trên thiết bị và không nhầm AAB với APK. Với Delivery, release421 chỉ được phép khi **`proof-73` 18 MiB và `op-73` của A không mất qua cập nhật, B không thấy dữ liệu A, backend từ chối B→73 và chỉ có một `BB-73`**; hàng trăm unit tests xanh không thay được những cổng này. Quy trình đúng là **khóa source/toolchain → kiểm build/manifest/security → tối ưu/đóng gói/ký → xác minh artifact thật → Play/device/upgrade E2E → phê duyệt đúng digest → rollout theo dõi**. Bài này là **tài liệu đào tạo và mã minh họa**: chưa biên dịch project, ký key thật, chạy thiết bị/Play, phát hành ứng dụng hoặc làm QA học thuật STEP 6.

