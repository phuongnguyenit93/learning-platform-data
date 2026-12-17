# Tạo bản release với cấu hình môi trường phù hợp

Ứng dụng **Study Notes** được xây dựng bằng **Kotlin, Jetpack Compose, ViewModel/StateFlow, Room và WorkManager**. Trong quá trình phát triển, nhóm dùng máy chủ thử nghiệm để kiểm việc đăng nhập, lưu ghi chú và đồng bộ khi mất mạng; khi phát hành qua **Google Play**, ứng dụng phải dùng máy chủ production, giấy chứng nhận ký phù hợp và dữ liệu người dùng được bảo vệ. Chạy thành công lệnh `assembleRelease` chưa đủ chứng minh bản phát hành an toàn: một APK/AAB vẫn có thể trỏ sang staging, bật debug logging, chứa khóa thử nghiệm, có `applicationId` sai hoặc được ký bởi khóa không dùng được cho lần cập nhật tiếp theo.

Bài học thuộc chương **Ký và đóng gói** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Mục tiêu là **tạo bản release với cấu hình môi trường phù hợp**, kiểm chứng cụ thể từ **build variant → hằng số môi trường → merged manifest → nội dung APK/AAB → chữ ký → kiểm thử thiết bị → Google Play track**. Các đoạn mã minh họa cách tổ chức bản phát hành, không được coi là tập lệnh đã chạy trên repository thật. Luôn đối chiếu Android Gradle Plugin (AGP), version catalog và chính sách Play Console hiện hành trước khi phát hành.

> **Bất biến:** Tạo **`productionRelease`** cho cùng package đã công bố, chỉ kết nối **production HTTPS**, không bật debug hoặc đưa private key/secret vào gói app; app được ký theo quy trình **Play App Signing**, có `versionCode` thích hợp để cập nhật; ghi chú Room/outbox của user vẫn đúng khi nâng cấp. Bản **`sandboxRelease`** phải mang **applicationId khác** và chỉ dùng môi trường thử nghiệm. Không thay endpoint của một hàng outbox cũ bằng cách đổi một URL rồi âm thầm gửi dữ liệu sang môi trường khác.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **build type** (debug/release), **product flavor** (sandbox/production) và **build variant** (`sandboxDebug`, `sandboxRelease`, `productionDebug`, `productionRelease`).
2. Chọn cấu hình **`applicationId`, `namespace`, `versionCode`, `versionName`** đúng cho ứng dụng cài đặt và cập nhật qua Google Play.
3. Xác định **API base URL, OAuth redirect, nhãn app và feature flags** theo môi trường ở build time mà không nhúng bí mật vào APK/AAB.
4. Viết cấu hình AGP Kotlin DSL có `flavorDimensions`, `productFlavors`, `buildTypes`, `buildConfigField`, `resValue` và `manifestPlaceholders`.
5. Khóa những tùy chọn không an toàn ở release: `isDebuggable=false`, logging giảm dữ liệu, HTTPS, network security config phù hợp, không thêm debug trust anchors vào production.
6. Phân biệt **upload key, app signing key, certificate, keystore, alias, SHA-256 fingerprint** và luồng Play App Signing.
7. Tạo **signed AAB** cho Play và biết khi nào cần **signed APK** để phân phối ngoài Play/test cục bộ.
8. Đưa mật khẩu và khóa ký vào **secret store/CI credential provider**; hiểu tại sao `BuildConfig`, resources và manifest **không phải nơi cất secret**.
9. Kiểm **merged manifest**, thông tin APK/AAB, signing certificate và endpoint thực trên máy thử nghiệm trước khi upload.
10. Bảo toàn **Room migration, accountScopeKey, outbox WorkManager** và việc đồng bộ offline khi upgrade.
11. Bật **R8/resource shrinking** có kiểm thử và lưu `mapping.txt` để đọc stack traces đã obfuscate.
12. Kiểm versioning, khả năng **install/update** đúng signing identity, minSdk/targetSdk và tính tương thích manifest trên các nhóm thiết bị.
13. Chạy một **release gate** bằng kiểm thử tự động và kiểm tra thủ công trọng điểm, không dựa duy nhất vào build PASS.
14. Xác định lỗi khi release trỏ nhầm staging, ký bằng debug key, upload key khác, crash do shrinker hoặc callback OAuth sai.
15. Giải bài thực hành từ cấu hình fixture đến kiểm bảng biến thể, lệnh build và quy trình xử lý rủi ro.

## 2. Tình huống Study Notes: hai môi trường, một app production

Các tên miền dưới đây sử dụng hậu tố dự trữ **`.example`** và chỉ là **dữ liệu minh họa**, không phải máy chủ có thật. Tất cả ID/mốc thời gian dùng trong bài đều là fixture.

| Thông số | Sandbox | Production |
| --- | --- | --- |
| Mục đích | QA, kiểm thử đồng bộ/lỗi giả | Ghi chú thật của người dùng |
| Flavor | `sandbox` | `production` |
| Application ID của release | `com.example.studynotes.sandbox` | **`com.example.studynotes`** |
| API base URL | `https://staging-api.studynotes.example/` | **`https://api.studynotes.example/`** |
| OAuth redirect scheme | `studynotes-sandbox` | `studynotes` |
| App label | “Study Notes (Sandbox)” | “Study Notes” |
| Analytics/monitoring | Test property/environment | Production property/environment |
| Room/outbox | Dữ liệu thử nghiệm của sandbox | Dữ liệu thật của đúng account |
| Network | HTTPS; test backend có thể tiêm lỗi | HTTPS; production auth và rate limit |
| Release artifact | QA distribution, **không upload vào listing production** | Signed AAB đưa lên Play track đúng |
| Signing | QA keystore/track phù hợp | Upload key được Play Console đăng ký |
| Tác vụ nền | Sync với staging, dùng test accounts | Sync với production, dùng production accounts |

**Nhánh mục tiêu cuối bài:** tạo `productionRelease`, giữ package `com.example.studynotes`, phát hành phiên bản **1.2.0 / versionCode 120** thay cho **1.1.0 / versionCode 110** trên một listing đã dùng Play App Signing. Bản **`sandboxRelease`** là một sản phẩm cài song song với application ID khác, không phải bản cập nhật của production.

**Dữ kiện người dùng:** trước nâng cấp, tài khoản `scope-A` có `note-17`, `localRevision=5`, `syncedLocalRevision=4`, một lệnh outbox **R5 PENDING** chưa nhận ACK vì đang offline. Sau nâng cấp production→production, note và R5 phải còn nguyên; khi có mạng mới đồng bộ **với server production** bằng quyền đúng account. Đây là guardrail correctness, không chỉ một yêu cầu đóng gói.

### Luồng release cần chứng minh

~~~mermaid
flowchart TD
    A["Chọn productionRelease"] --> B["Gradle merge flavor + buildType"]
    B --> C["Merged manifest / API URL / app ID / flags"]
    C --> D{"Cấu hình production an toàn?"}
    D -->|Không| X["Fail gate, không ký/upload"]
    D -->|Có| E["Build AAB, R8, profile, resources"]
    E --> F["Ký upload AAB bằng upload key an toàn"]
    F --> G["Kiểm artifact + test upgrade/offline"]
    G --> H{"Pass tests và Play Console checks?"}
    H -->|Không| X
    H -->|Có| I["Upload đúng Google Play track"]
    I --> J["Play App Signing ký APK phân phối"]
    J --> K["Theo dõi crash/ANR/sync + staged rollout"]
~~~

Không có nhánh nào nói “build thành công → tự động gửi production” nếu chưa kiểm signing, endpoint, Room và dữ liệu sau update.

## 3. Ba khái niệm Gradle phải tách riêng

### Build type: cách build chạy

- **`debug`**: phục vụ phát triển, thường `debuggable=true` và ký bằng debug keystore, có thể bật debug-only telemetry/network trust rules có kiểm soát.
- **`release`**: tối ưu/obfuscate theo chính sách, `debuggable=false`, ký bằng signing config release nếu định phân phối; không đưa mock/test secret vào artifact.

### Product flavor: ứng dụng đang nói chuyện với môi trường nào

- **`sandbox`**: app label khác, application ID hậu tố `.sandbox`, endpoint staging, OAuth redirect sandbox, dữ liệu thử.
- **`production`**: app ID chính thức, endpoint production, OAuth redirect chính thức, Google Play listing.

### Build variant: tổ hợp của hai trục

| Variant | Application ID sau khi ghép | API endpoint | Debuggable? | Đường dùng |
| --- | --- | --- | --- | --- |
| `sandboxDebug` | `com.example.studynotes.sandbox.debug` | Staging HTTPS | Có | Dev/QA |
| `sandboxRelease` | `com.example.studynotes.sandbox` | Staging HTTPS | **Không** | Test release-like trên staging |
| `productionDebug` | `com.example.studynotes.debug` | Production HTTPS theo bảng flavor | Có | **Tránh** dùng với dữ liệu thật |
| **`productionRelease`** | **`com.example.studynotes`** | **Production HTTPS** | **Không** | **Ứng viên upload Play** |

**Điểm nguy hiểm của `productionDebug`:** một build debug có thể truy cập production vì flavor là production. Đừng phát cho QA chưa được phép và đừng cho phép debug logs/mitm của sản phẩm dùng dữ liệu thật. Có thể tắt variant này qua Android Components API nếu quy trình không cần nó; không dùng `productionDebug` để thử tài khoản người dùng thật.

**Không nhầm `applicationId` với `namespace`:**

- `applicationId` là danh tính app khi cài đặt, dùng bởi Google Play, package manager và nhiều integration.
- `namespace` quyết định package cho `R`/`BuildConfig` của module trong AGP hiện đại. Nó thường giống base applicationId trong ví dụ nhưng **không** được tự động đổi theo suffix.
- Thay `applicationId` của bản production khiến Android xem đây là **app khác**, không cập nhật dữ liệu của app cũ.

### Tại sao phải dùng flavors thay vì sửa URL bằng tay?

Nếu mỗi lần phát hành người lập trình tự sửa hằng số `BASE_URL` từ staging thành production và commit, rất dễ bỏ sót trong một module/Worker hoặc gửi artifact nhầm. Flavor giúp **biểu diễn môi trường trong cấu hình build** và cho phép CI chọn chính xác `bundleProductionRelease`. Tuy nhiên flavors không bảo đảm an toàn nếu chưa có **build-time/runtime assertions** kiểm đúng endpoint, manifest và signing identity.

## 4. Kotlin DSL: cấu hình app theo môi trường

Phần ví dụ này là **một cấu hình rút gọn cần tích hợp** với build script hiện có. Dùng Android Gradle Plugin và Kotlin/Compose version tương thích dự án; `compileSdk`, `minSdk`, `targetSdk` không được tự ý hạ/nâng chỉ để khớp ví dụ. Bản production release cần đáp ứng chính sách target API của Google Play **tại thời điểm nộp**, không lấy một số API hardcode trong tài liệu làm quy định vĩnh viễn.

~~~kotlin
// app/build.gradle.kts — mảnh cấu hình minh họa.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    // Plugin Compose/Kotlin, KSP, Hilt... theo project hiện có.
}

android {
    namespace = "com.example.studynotes"

    defaultConfig {
        applicationId = "com.example.studynotes"

        // minSdk, targetSdk, compileSdk và test runner theo dự án.
        versionCode = 120
        versionName = "1.2.0"
    }

    buildFeatures {
        // Cần nếu dùng BuildConfig fields trong AGP phù hợp.
        buildConfig = true
        compose = true
    }

    flavorDimensions += "environment"

    productFlavors {
        create("sandbox") {
            dimension = "environment"
            applicationIdSuffix = ".sandbox"

            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"https://staging-api.studynotes.example/\""
            )
            buildConfigField(
                "String",
                "ENVIRONMENT",
                "\"sandbox\""
            )
            resValue(
                "string",
                "environment_app_name",
                "Study Notes (Sandbox)"
            )
            manifestPlaceholders["oauthRedirectScheme"] =
                "studynotes-sandbox"
        }

        create("production") {
            dimension = "environment"

            buildConfigField(
                "String",
                "API_BASE_URL",
                "\"https://api.studynotes.example/\""
            )
            buildConfigField(
                "String",
                "ENVIRONMENT",
                "\"production\""
            )
            resValue(
                "string",
                "environment_app_name",
                "Study Notes"
            )
            manifestPlaceholders["oauthRedirectScheme"] =
                "studynotes"
        }
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            isDebuggable = true
            isMinifyEnabled = false
            // Dùng debug signing mặc định; đừng dùng upload key.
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

            // Ký upload release bằng config bảo mật ở mục sau.
            // signingConfig = signingConfigs.getByName("upload")
        }
    }
}
~~~

**Điểm cần kiểm khi copy vào project thật:** nếu đã có `plugins`/`android`/`flavorDimensions`/`productFlavors`, hãy **ghép**, không tạo hai khối config mâu thuẫn. Hệ thống Gradle sẽ merge source sets `main + flavor + build type + variant` với thứ tự ưu tiên nhất định; khi cùng một tên resource xuất hiện ở nhiều nơi, bản nào thắng phải được kiểm qua **merged resources**. `resValue("string","environment_app_name",...)` nên là resource duy nhất mang tên này; không đồng thời định nghĩa trùng tên với `strings.xml` ở cùng source set.

### Bảng biến thể mong đợi từ cấu hình

~~~text
sandboxDebug:
  applicationId = com.example.studynotes.sandbox.debug
  BuildConfig.API_BASE_URL = https://staging-api.studynotes.example/
  BuildConfig.ENVIRONMENT = sandbox
  debuggable = true

sandboxRelease:
  applicationId = com.example.studynotes.sandbox
  BuildConfig.API_BASE_URL = https://staging-api.studynotes.example/
  BuildConfig.ENVIRONMENT = sandbox
  debuggable = false

productionDebug:
  applicationId = com.example.studynotes.debug
  BuildConfig.API_BASE_URL = https://api.studynotes.example/
  BuildConfig.ENVIRONMENT = production
  debuggable = true (không phân phối cho user thật)

productionRelease:
  applicationId = com.example.studynotes
  BuildConfig.API_BASE_URL = https://api.studynotes.example/
  BuildConfig.ENVIRONMENT = production
  debuggable = false
  versionCode = 120
~~~

**Lưu ý tên `buildConfigField`:** `BuildConfig` được tạo dưới `namespace` và có thể trùng tên giữa app/library. Nếu một library networking dùng `BuildConfig` của **library** thay vì cấu hình app, nó sẽ **không tự nhận** endpoint từ flavor ứng dụng. Phải **inject AppEnvironment** qua DI/constructor vào networking/Repository/Worker.

## 5. Truyền cấu hình môi trường qua một chỗ, không rải hằng số URL

Phần lớn lỗi “bản release sai server” xảy ra khi UI sử dụng production URL, nhưng WorkManager hoặc một interceptor lại giữ base URL hardcode từ sandbox. Tạo một cấu hình bất biến tại **composition root** (Application/Hilt module):

~~~kotlin
package com.example.studynotes

data class AppEnvironment(
    val name: String,
    val apiBaseUrl: String,
    val isProduction: Boolean
)

fun resolveAppEnvironment(): AppEnvironment =
    AppEnvironment(
        name = BuildConfig.ENVIRONMENT,
        apiBaseUrl = BuildConfig.API_BASE_URL,
        isProduction =
            BuildConfig.ENVIRONMENT == "production"
    ).also { env ->
        require(env.apiBaseUrl.startsWith("https://")) {
            "Ứng dụng yêu cầu HTTPS"
        }
        if (env.isProduction) {
            require(
                env.apiBaseUrl ==
                    "https://api.studynotes.example/"
            ) { "Sai production endpoint" }
        }
    }
~~~

Trong dự án thật, backend URL có thể gồm versioned path, các domain failover hoặc tenant-specific hosts. Hãy dùng **allowlist/contract cấu hình được kiểm soát**, không chèn một URL duy nhất nếu hệ thống có nhiều host hợp lệ. Nhưng **không** cho phép URL tùy ý từ SharedPreferences của một bản production rồi gọi đó là cấu hình an toàn.

### DI cho Retrofit, Repository và Worker

~~~kotlin
// PSEUDOCODE DI: Retrofit/NotesApi/Repository được app định nghĩa.
fun provideNotesApi(
    environment: AppEnvironment,
    client: OkHttpClient
): NotesApi {
    return Retrofit.Builder()
        .baseUrl(environment.apiBaseUrl)
        .client(client)
        .build()
        .create(NotesApi::class.java)
}

class NotesSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: NotesRepository,
    private val environment: AppEnvironment
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        // Đọc hàng PENDING cho đúng môi trường/tài khoản.
        // Không lấy endpoint từ string Data của WorkManager.
        // Retry/ACK theo repository contract.
        return repository.syncPendingFor(environment)
    }
}
~~~

Đoạn Worker là **pseudocode phối hợp DI**: phải có custom `WorkerFactory`/HiltWorker hoặc cơ chế injection phù hợp; constructor có tham số tùy ý không thể được WorkManager mặc định tự tạo. `NotesApi`/`NotesRepository`/`syncPendingFor` là kiểu/method do ứng dụng định nghĩa. Mục tiêu là cho thấy **chỉ một AppEnvironment được chia sẻ**, không chứng nhận đoạn mã đã compile khi thiếu dependencies.

### Bản production có cần chọn server trong Settings?

Thông thường **không**. Để người dùng production tự chuyển sang staging là một rủi ro dữ liệu và phân quyền. Nếu sản phẩm thực sự cần multi-tenant/self-hosted endpoint, đó là một feature khác với **authentication, URL validation, data partitioning, certificate trust và migration** riêng — không được coi là cách nhanh thay product flavors.

## 6. Cấu hình tài nguyên và Manifest theo variant

Một AndroidManifest chung tham chiếu các giá trị được flavor cung cấp:

~~~xml
<!-- app/src/main/AndroidManifest.xml — phần cần ghép. -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />

    <application
        android:label="@string/environment_app_name"
        android:usesCleartextTraffic="false"
        android:networkSecurityConfig="@xml/network_security_config">

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>

            <!-- OAuth callback là ví dụ; cấu hình thật phải
                 phù hợp auth SDK, verified App Links/policy. -->
            <intent-filter>
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data
                    android:scheme="${oauthRedirectScheme}"
                    android:host="oauth-callback" />
            </intent-filter>
        </activity>
    </application>
</manifest>
~~~

**Cần kiểm riêng `exported`:** Activity có launcher/intent filter trên Android 12+ phải khai báo đúng `android:exported` theo vai trò. Bất kỳ custom URL scheme nào cũng có thể bị app khác đăng ký/giả lập; **đừng coi callback scheme là bằng chứng xác thực**. Với OAuth/OIDC, dùng state/PKCE và thư viện/chế độ redirect được nhà cung cấp hỗ trợ; khi sử dụng verified App Links, cấu hình host/path/assetlinks và certificate fingerprint riêng.

### Network Security Configuration cho release

~~~xml
<!-- app/src/main/res/xml/network_security_config.xml -->
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
</network-security-config>
~~~

Đây là chính sách chủ động **không chấp nhận HTTP cleartext**, không chỉ dựa vào default thay đổi theo `targetSdk`. TLS vẫn cần được thư viện networking kiểm chứng hostname/chứng chỉ đúng; **không** viết custom TrustManager “accept all” để làm sandbox hết lỗi SSL.

Nếu sandbox cần CA thử nghiệm (ví dụ proxy HTTPS nội bộ), cân nhắc dùng `src/debug/res/xml/network_security_config.xml` chứa `debug-overrides` và chỉ tin CA debug khi `android:debuggable=true`. **Không** đưa CA debug vào `base-config` của production để tiện QA. Một `sandboxRelease` không debuggable sẽ **không** dùng `debug-overrides`; chuẩn bị TLS hợp lệ cho staging release hoặc chính sách debug-specific đã được xem xét riêng. <https://developer.android.com/privacy-and-security/security-config>

### Quy tắc với manifestPlaceholders

`\${oauthRedirectScheme}` trong ví dụ là placeholder **được Gradle thay khi build**, không phải secret. Đối với redirect/callback:

- Sandbox và production phải đăng ký đúng scheme/callback với identity provider.
- Nếu app có nhiều flavor, kiểm **merged manifest của từng variant**, không chỉ file nguồn.
- Không dùng một callback URL duy nhất đăng ký cho cả hai app nếu có nguy cơ token bị trao cho app sai.
- Nếu dùng provider có OAuth client bị ràng buộc theo package/signing certificate, phải đăng ký đúng **package + app signing cert fingerprint**, không nhầm upload certificate.

## 7. Cấu hình không được nhầm là bí mật

**Rất quan trọng:** mọi thứ trong client APK/AAB có thể bị người nhận trích xuất. `BuildConfig.API_BASE_URL`, `resValue`, `manifestPlaceholders`, OAuth public client ID và remote config defaults **đều có thể được đọc**. Chúng dùng để **chọn hành vi**, không dùng để bảo vệ API, database hoặc khóa ký.

| Dữ liệu | Có thể đóng gói vào app? | Giải thích |
| --- | --- | --- |
| Production API base URL | Có | Public endpoint; backend phải auth |
| Feature flag không nhạy cảm | Có | Chỉ bật/tắt UI, không thay kiểm soát quyền |
| OAuth public client ID | Thường có, tùy provider | Không phải client secret; dùng PKCE/state |
| SHA-256 công khai của signing certificate | Có | Public fingerprint, không phải private key |
| **Upload keystore/private key** | **Không** | Chỉ ở secret manager/build signing step |
| **Keystore password/key password** | **Không** | Không log/commit/nhúng |
| **Backend admin API key** | **Không** | Chỉ trên server |
| **OAuth client secret** | **Không** | Native app không giữ được secret an toàn |
| **Production service account JSON** | **Không** | Không đính kèm app assets |
| User access token | Không hardcode/bundle | Nhận khi xác thực, lưu/bảo vệ theo policy |
| Test user credential hardcode | Không trong production | Có thể bị lạm dụng |
| Debug certificate authority | Không được tin ở release | Debug-only trust config có scope rõ |
| Private note content/outbox payload | Không là cấu hình build | Chỉ thuộc dữ liệu user, không in build log |

Nếu dự án dùng “API key” trong Android client (như Google Maps), xem đây là **public-ish key phải hạn chế scope bằng package/signature/quota** theo dịch vụ, không xem nó là private secret chỉ vì nằm trong `local.properties` trước build. Backend vẫn phải xác thực/ủy quyền đối với tài nguyên nhạy cảm.

## 8. Play App Signing: hai khóa khác nhau, hai công đoạn khác nhau

Với **Android App Bundle (AAB)** phát hành qua Google Play, phải hiểu vai trò của **upload key** và **app signing key**. Google Play App Signing ký APK được phân phối cho thiết bị người dùng bằng **app signing key**, còn bản AAB bạn gửi lên được ký bằng **upload key** đã đăng ký. Đối với các ứng dụng mới phát hành qua Play, Play App Signing là quy trình tiêu chuẩn; ứng dụng legacy có thể có lịch sử ký khác, cần xem cấu hình hiện tại trong Play Console. <https://developer.android.com/studio/publish/app-signing>

~~~mermaid
sequenceDiagram
    participant CI as Release CI
    participant Play as Google Play
    participant Device as Người dùng
    CI->>CI: Build productionRelease AAB
    CI->>CI: Ký AAB bằng upload private key
    CI->>Play: Upload signed AAB
    Play->>Play: Xác minh upload certificate
    Play->>Play: Sinh APK splits phù hợp thiết bị
    Play->>Play: Ký APK bằng app signing private key
    Play->>Device: Cài/cập nhật APK đã ký
    Device->>Device: Android kiểm appId + signing lineage + versionCode
~~~

| Khái niệm | Ai giữ/điều khiển? | Dùng làm gì? |
| --- | --- | --- |
| **Keystore** (`.jks`/`.keystore`) | Build/release team giữ an toàn | Chứa private key + cert theo alias |
| **Key alias** | Tên entry trong keystore | Chọn đúng key để ký |
| **Keystore password** | Secret store/CI | Mở kho, không đưa vào app |
| **Key password** | Secret store/CI | Sử dụng key entry, không in log |
| **Upload private key** | Nhóm phát hành/CI | Ký artifact gửi Play |
| **Upload certificate** | Công khai được | Play nhận biết artifact upload đúng danh tính |
| **App signing private key** | Google Play quản lý trong Play App Signing (theo cấu hình) | Ký APK phát đến người dùng |
| **App signing certificate** | Công khai được | Android update identity, đăng ký OAuth/API fingerprint |
| **SHA-256/SHA-1 fingerprint** | Dẫn xuất từ chứng chỉ công khai | Đăng ký nhà cung cấp API/callback, xác minh cert |

**Câu hỏi then chốt:** Khi một OAuth/Maps provider yêu cầu **SHA-256 của app được cài bởi Google Play**, đa số trường hợp cần **app signing certificate fingerprint**, **không** phải upload certificate fingerprint. Bản local signed bằng upload key có thể mang fingerprint khác; kiểm tài liệu provider và cấu hình package/signature theo từng đường cài. Không nhầm hai chứng chỉ chỉ vì cùng một tên ứng dụng.

### Tại sao tách hai khóa?

Nếu mất hoặc lộ **upload key**, có quy trình yêu cầu **reset upload key** trong Play Console khi đã tham gia Play App Signing, không nhất thiết phải đổi app signing identity đã được Play bảo vệ. Nhưng mất hoặc thay sai **app signing key** của một app phân phối ngoài Play có thể khiến Android từ chối cập nhật vì chữ ký không tương thích. Key upgrade cho app đã publish là quy trình riêng với hành vi khác nhau theo Android API/lineage; không tự thay keystore và giả định mọi máy vẫn update được.

### Không nhầm certificate với private key

- File chứng chỉ PEM/DER công khai có thể dùng để đăng ký Google/API.
- File `.jks` chứa **private signing material**; không đưa vào Git, artifact public, email nhóm hoặc APK assets.
- Fingerprint `SHA-256` là **hash của public certificate**, không phải mật khẩu để ký.
- Một upload key có thể được dùng cho nhiều biến thể nếu CI cấu hình như vậy, nhưng QA và production nên có chính sách release credential riêng để giảm nhầm lẫn.

## 9. Tạo và lưu khóa ký an toàn

Có thể dùng **Android Studio → Build → Generate Signed Bundle / APK** để tạo keystore/upload key và xem thông tin ký. Với CI, nên có quy trình tạo/cấp phát một lần cho **upload key được quản lý**; không tạo key ngẫu nhiên mỗi lần build.

### Ví dụ tạo keystore bằng keytool (chạy thủ công trong môi trường bảo mật)

~~~bash
# Ví dụ minh họa. KHÔNG chạy trong repository này ở bước viết bài.
# Lệnh sẽ yêu cầu thông tin/mật khẩu bằng cách tương tác.
keytool -genkeypair -v \
  -keystore studynotes-upload.jks \
  -alias studynotes-upload \
  -keyalg RSA -keysize 3072 -validity 10000
~~~

Khi dùng Windows PowerShell, lệnh đa dòng dấu `\` ở ví dụ trên thuộc shell kiểu POSIX. Trên Windows hãy dùng một dòng hoặc nối dòng theo PowerShell. **Không thêm `-storepass <mật_khẩu>`, `-keypass <mật_khẩu>` vào câu lệnh CI hoặc shell history** vì có thể rò qua process list/log. Tổ chức của bạn có thể dùng Android Studio GUI, HSM hoặc secret manager thay vì keytool thủ công.

### Quản trị key theo vòng đời

1. Tạo upload key một lần theo chính sách phát hành.
2. Sao lưu keystore **được mã hóa** theo chính sách doanh nghiệp, phân quyền ít nhất có thể.
3. Đăng ký **upload certificate** với Play Console nếu dùng khóa riêng.
4. Lưu `keystore`/password/alias trong **secret manager hoặc credential vault** cho CI, không lưu file plaintext vào workspace lâu dài.
5. Giới hạn release signing job, tránh PR không tin cậy có quyền đọc secret.
6. Có quy trình xoay credential và xử lý compromise; audit quyền truy cập/signing jobs.
7. Giữ tài liệu phân biệt signing certificate fingerprint (Play) và upload certificate fingerprint (local).
8. Không copy private key vào file `local.properties` rồi commit, kể cả file bị `.gitignore` trong một nhánh; tránh vô tình upload vào cloud artifacts.

### Xem chứng chỉ keystore mà không lộ private key

~~~bash
# In thông tin chứng chỉ từ keystore, không xuất private key.
keytool -list -v \
  -keystore studynotes-upload.jks \
  -alias studynotes-upload
~~~

Thông tin `SHA-256` có thể ghi vào release manifest metadata **nếu cần công khai**, nhưng không hiển thị mật khẩu. Khi file này chứa private key thật, chỉ thao tác trong môi trường được phê duyệt, không tạo mới một keystore mẫu bằng cùng alias/password trên máy ngẫu nhiên rồi dùng cho production.

## 10. SigningConfig Kotlin DSL lấy credential từ môi trường CI

**Nguyên tắc:** Chữ ký release sử dụng dữ liệu **ngoài source repository**; Gradle tạo cấu hình từ biến môi trường do secret manager/CI cung cấp. Không in giá trị ra log, không nhúng vào `BuildConfig`.

~~~kotlin
// app/build.gradle.kts — ghép vào android { ... } hiện có.
android {
    signingConfigs {
        create("upload") {
            val storePath = providers
                .environmentVariable(
                    "STUDYNOTES_UPLOAD_KEYSTORE_PATH"
                )
                .orNull

            storeFile = storePath?.let { file(it) }
            storePassword = providers
                .environmentVariable(
                    "STUDYNOTES_UPLOAD_STORE_PASSWORD"
                )
                .orNull
            keyAlias = providers
                .environmentVariable(
                    "STUDYNOTES_UPLOAD_KEY_ALIAS"
                )
                .orNull
            keyPassword = providers
                .environmentVariable(
                    "STUDYNOTES_UPLOAD_KEY_PASSWORD"
                )
                .orNull
        }
    }

    buildTypes {
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true

            // Trong ví dụ này, cả sandboxRelease và
            // productionRelease chia sẻ buildType "release".
            // Nếu QA/production cần khóa tách biệt, tạo
            // policy signing riêng theo variant.
            signingConfig = signingConfigs.getByName("upload")
        }
    }
}
~~~

**Cảnh báo vận hành:** `signingConfig` trên build type `release` áp dụng cho **mọi flavor release** trong ví dụ này, không chỉ `productionRelease`. Một hệ thống nghiêm ngặt có thể dùng riêng QA signing config/variant-specific wiring, hoặc pipeline chỉ có quyền upload key trong job productionRelease. Đừng đưa production upload key vào job QA không cần ký artifact gửi Play.

**Biến môi trường mẫu (chỉ tên, không có giá trị secret):**

~~~text
STUDYNOTES_UPLOAD_KEYSTORE_PATH
STUDYNOTES_UPLOAD_STORE_PASSWORD
STUDYNOTES_UPLOAD_KEY_ALIAS
STUDYNOTES_UPLOAD_KEY_PASSWORD
~~~

Nếu thiếu credential, build có thể không tạo được **signed** release hoặc tác vụ ký thất bại. **Không fallback về debug keystore**, không dùng một password mặc định để “CI xanh”. Để bảo đảm fail sớm, CI phải có một preflight kiểm **đủ bốn secret, file keystore tồn tại, alias hợp lệ**, rồi hậu kiểm artifact được ký bằng upload certificate mong đợi; không ghi giá trị secret vào build log.

### So sánh phương án ký

| Phương án | Ưu điểm | Điều kiện/rủi ro |
| --- | --- | --- |
| Android Studio Generate Signed Bundle/APK | Hợp cho build thủ công có người giữ khóa | Quy trình phải lưu alias/cert đúng |
| Gradle signingConfigs + CI secrets | Tự động, tái lập, phân quyền job | Bảo vệ PR không tin cậy, secrets/masking |
| Play App Signing | Play quản lý app signing key, tạo split APK | Vẫn phải giữ upload key, đúng track/package |
| Chèn keystore vào repo | Không có lợi ích bảo mật | **Không dùng** cho key production |
| Dùng debug keystore upload Play | Nhanh trên máy dev | **Sai quy trình phát hành**, debug key không phù hợp |
| Mỗi build tự sinh upload key mới | Không cần quản lý lâu dài? | **Không**: signing identity upload không khớp Play |
| Dùng keystore production cho mọi sandbox CI | Ít config | Rộng quyền bí mật và dễ nhầm artifact |

**Không khẳng định secret “an toàn vì là environment variable”:** biến môi trường cũng có thể bị leak qua process dump, log, fork/PR runner hoặc debug console. Secret manager, quyền tối thiểu, masking và quy trình xóa file tạm đều cần thiết.

## 11. AAB cho Google Play và APK cho mục đích khác

### Android App Bundle (AAB)

AAB chứa các module/resources/DEX để Google Play hoặc `bundletool` sinh **APK splits theo thiết bị**. Với app mới trên Google Play, **AAB** là đường phát hành được yêu cầu theo chính sách hiện hành của Play đối với phần lớn ứng dụng. Play App Signing sử dụng **upload-signed AAB**, sau đó Play ký APK được phân phối bằng **app signing key**. **AAB không được cài trực tiếp bằng `adb install`** như APK.

~~~bash
# Từ thư mục project, trên Linux/macOS:
./gradlew :app:bundleProductionRelease

# Windows:
gradlew.bat :app:bundleProductionRelease
~~~

Output điển hình (tên có thể thay theo module/AGP):

~~~text
app/build/outputs/bundle/productionRelease/
  app-production-release.aab
~~~

**Không tự suy `bundleRelease` luôn chọn production:** khi đã có flavors, phải dùng đúng `bundleProductionRelease`, đọc artifact và kiểm metadata. Nếu project có nhiều dimensions, tên task sẽ gồm nhiều flavor theo thứ tự dimension.

### Signed APK để kiểm tra/phân phối ngoài Play

~~~bash
./gradlew :app:assembleProductionRelease
~~~

Output điển hình:

~~~text
app/build/outputs/apk/production/release/
  app-production-release.apk
~~~

**Cực kỳ quan trọng khi test update:** nếu Play App Signing dùng **app signing key khác upload key**, một APK bạn tự build rồi ký bằng **upload key** có thể **không được cài đè** lên bản do Play phân phối đã ký bằng **app signing key**. Hệ điều hành sẽ từ chối update vì signing certificate không khớp. **Không “fix” bằng cách uninstall bản production của người dùng** vì có thể xóa Room data/outbox chưa đồng bộ. Để test upgrade thực từ bản Play trước đó, phân phối bản mới qua **Play internal/closed testing track**, hoặc dùng APK do Play phân phối với signing identity đúng và thiết bị test được chuẩn bị hợp lệ.

### AAB vs APK: không phải chỉ đổi đuôi file

| Tiêu chí | AAB | APK |
| --- | --- | --- |
| Phân phối Google Play hiện đại | **Thường là artifact upload chính** | Play sinh APK cho thiết bị |
| Cài trực tiếp bằng adb | **Không** | Có thể với chữ ký tương thích |
| Ký trước upload | Upload key | Tùy kênh, APK phải ký để cài |
| App signing key đến user | Play áp vào APK phân phối | Tự quản với kênh không dùng Play App Signing |
| Module/density/language splits | Play/bundletool xử lý | APK đơn/universal có thể lớn hơn |
| Kiểm thực tế người dùng Play | Upload rồi test track/Play | Cần xem APK do Play phân phối |
| Quyền sở hữu update identity | Package + app signing cert/lineage | Package + signing cert/lineage |

### Kiểm tương thích cho sideload/enterprise

Nếu tổ chức có cả kênh Google Play và enterprise store, cần **chiến lược signing key nhất quán** nếu người dùng phải chuyển kênh mà vẫn cập nhật cùng app package. Play tạo khóa riêng có thể làm signing identity giữa các store khác nhau; xác định chính sách từ lúc thiết kế, không đợi khi người dùng đã có data thật rồi mới phát hiện APK không update được.

## 12. R8, resource shrinking và cấu hình release đúng

Bản release thường sử dụng **R8** để loại code không cần thiết, tối ưu và obfuscate. Resource shrinking có thể loại tài nguyên không sử dụng khi kết hợp với code shrinking. **Không bật bằng cách mù quáng rồi kết luận app “tối ưu”**; các luồng Room, WorkManager, Retrofit/serialization, Hilt, Compose navigation, FileProvider, OAuth callback phải được kiểm trong artifact thật.

~~~kotlin
// Một phần buildTypes.release trong app/build.gradle.kts
getByName("release") {
    isDebuggable = false
    isMinifyEnabled = true
    isShrinkResources = true
    proguardFiles(
        getDefaultProguardFile("proguard-android-optimize.txt"),
        "proguard-rules.pro"
    )
}
~~~

### Những chỗ cần kiểm khi R8 có thay đổi

| Thành phần | Nguy cơ sau shrink/obfuscate | Kiểm gì? |
| --- | --- | --- |
| Room | Migration/DAO/Entity mappings không đồng nhất | Mở DB cũ, read/write, migration tests |
| Serialization/Moshi/Gson/kotlinx | Reflection/field names thay đổi | Parse payload server và Room outbox |
| WorkManager | Worker không khởi tạo được nếu dùng reflection/DI không đúng | WorkerFactory, enqueue/retry thực |
| Hilt/DI | Binding/entrypoint fail theo variant | Cold start/sync/detail release |
| Compose Navigation | Deep link/route args/parcelables | Open URL, restore màn note |
| OAuth redirect | Intent filter, PKCE/state/session sai | Sandbox vs production auth callback |
| FileProvider | Authorities/paths/URI grants sai | Share note attachment có quyền đúng |
| Baseline Profile | Rules không khớp code sau R8 | Kiểm `baseline.prof` đúng release |
| Crash stacktrace | Tên method bị obfuscate | Lưu mapping/retrace đúng version |

Nếu thư viện có consumer ProGuard/R8 rules, tận dụng trước; chỉ bổ sung **keep rules hẹp và có bằng chứng**. Không thêm `-keep class ** { *; }` trên toàn app để che lỗi reflection — làm vô hiệu phần lớn shrinking/obfuscation mà vẫn không bảo đảm mọi lỗi biến mất.

### Lưu mapping.txt theo mỗi bản phát hành

Đường dẫn điển hình:

~~~text
app/build/outputs/mapping/productionRelease/mapping.txt
~~~

AGP có thể đưa metadata mapping vào AAB cho Play; vẫn nên giữ **bản mapping chính xác** theo build/commit/versionCode ở kho artifact an toàn để retrace sự cố. **Không ghi đè/đánh mất mapping sau khi build bản kế tiếp.** Nếu app có mã native, cần chính sách lưu/upload **native debug symbols** phù hợp riêng.

## 13. Kiểm merged manifest và artifact trước khi gửi Play

**Source manifest đúng chưa đủ.** Gradle hợp nhất manifest từ app, flavor, build type và dependency. Một thư viện hoặc source set riêng có thể thêm permission, provider, exported component hoặc debug behavior ngoài dự kiến.

### Checklist merged manifest `productionRelease`

- Package/application ID đúng `com.example.studynotes`.
- `android:debuggable` **không** bật trong final manifest.
- `android:usesCleartextTraffic=false`; `networkSecurityConfig` chỉ tin CA dự kiến.
- Launcher/main Activity được khai báo `exported` đúng; không có dev-only receiver/activities export bừa.
- OAuth/deep link scheme/hosts chính xác cho production, không còn `studynotes-sandbox`.
- WorkManager, FileProvider, ContentProvider authorities dùng `${applicationId}` hoặc giá trị đúng; không collision với sandbox.
- Permissions đúng: không có permission debug/tạm thời không cần cho release.
- `minSdk/targetSdk` đáp ứng app compatibility và Play policy mới nhất.
- `allowBackup`/data extraction rules phù hợp dữ liệu nhạy cảm, account/session và Room/outbox.
- Resource label/icon production; không hiện “Sandbox” cho người dùng.

**Không chỉ tìm text raw trong build.gradle.kts:** endpoint có thể nằm trong XML, BuildConfig, JNI/native resources, library hoặc remote config. Kiểm **artifact cuối cùng** và chạy smoke test network có quan sát host, nhưng không log token/raw note để làm bằng chứng.

### Các công cụ hậu kiểm

~~~bash
# Inspect generated bundle manifest (có bundletool):
bundletool dump manifest \
  --bundle=app-production-release.aab \
  --module=base

# Inspect local APK metadata nếu có apkanalyzer:
apkanalyzer manifest application-id app-production-release.apk

# Xác minh APK có chữ ký hợp lệ (apksigner của Android SDK):
apksigner verify --verbose --print-certs app-production-release.apk

# Xác minh AAB JAR signature bằng JDK khi dùng upload-signed AAB:
jarsigner -verify -verbose -certs app-production-release.aab
~~~

**Không chạy nguyên các lệnh này ở repo người học trong bước viết bài.** Các công cụ cần được cài và đường dẫn artifact phải khớp build thật. `apksigner` kiểm APK, **không phải cách xác minh trực tiếp AAB**; `jarsigner` cho AAB có thể kiểm chữ ký JAR, nhưng **vẫn cần so upload certificate fingerprint** với Play Console.

### Nếu cần mô phỏng APK thiết bị từ AAB

~~~bash
# bundletool tạo tập APK theo thiết bị đang kết nối.
# Dùng keystore test phù hợp và KHÔNG đưa mật khẩu vào shell history.
bundletool build-apks \
  --bundle=app-production-release.aab \
  --output=studynotes-device.apks \
  --connected-device
~~~

Đây là ví dụ ở mức thao tác; khi `bundletool` cần key/cấu hình ký, phải chủ động cung cấp **keystore thử nghiệm hợp lệ** cho đường cài local. Các APK tạo bởi bundletool cục bộ **không mặc nhiên mang app signing certificate của Google Play**, vì vậy không dùng để chứng minh khả năng update trực tiếp bản đã cài qua Play. Kiểm từ **Play internal test track** khi cần đường cài đặt giống user thực.

## 14. Room và WorkManager: release phải bảo toàn dữ liệu qua upgrade

Đối với app **offline-first**, packaging đúng là điều kiện cần, nhưng **upgrade từ bản cũ** mới cho thấy release có làm mất dữ liệu hay không. Trong fixture, trước khi cập nhật người dùng `scope-A` có:

~~~text
App version: 1.1.0, versionCode 110
applicationId: com.example.studynotes
App signing identity: Play app signing certificate hiện hữu

Room:
  note(scope-A, note-17):
    title = "Room và Flow"
    localRevision = 5
    syncedLocalRevision = 4
  outbox:
    R5(accountScopeKey=scope-A,
       noteId=note-17,
       targetLocalRevision=5,
       state=PENDING)

Network:
  OFFLINE; R5 chưa được ACK.
~~~

Sau cập nhật lên **`productionRelease` v1.2.0/versionCode 120**, trước khi có mạng:

~~~text
Room:
  note(scope-A, note-17): v5, syncedLocalRevision=4
  outbox: R5 PENDING, payload v5 vẫn nguyên

Worker:
  Có thể được lập lịch lại/reconcile từ Room.
  Chưa được xóa R5 chỉ vì app mới đã cài.

Endpoint:
  https://api.studynotes.example/
  Không phải https://staging-api.studynotes.example/

UI:
  "Đã lưu cục bộ, chờ đồng bộ";
  KHÔNG tự hiện "Đã đồng bộ" nếu server chưa ACK.
~~~

### Phải thử cập nhật tại chỗ

**Không** dùng `adb uninstall` rồi cài v1.2.0 để kết luận migration thành công: thao tác uninstall thông thường xóa dữ liệu app. Cách test đúng là **cập nhật trên cùng package + signing identity tương thích + versionCode cao hơn**, sau đó đọc Room và outbox. Với Play App Signing, bản v1.1.0 và v1.2.0 nên đến từ **Play testing track** hoặc một chuỗi test packages cùng signing identity, tránh trộn upload-signed local APK với Play-signed APK.

### Room schema và migration

- Đổi phiên bản app không nhất thiết đổi schema, nhưng nếu Room `@Database(version=...)` thay đổi, cần **Migration** bảo toàn notes, outbox và account owner.
- Không dùng `fallbackToDestructiveMigration()` trong production database chứa ghi chú/outbox quan trọng chỉ để tránh crash.
- Kiểm column/default/index mới với fixture DB của bản cũ, bao gồm row PENDING và một account B cùng noteId để bắt query thiếu scope.
- Kiểm upgrade khi offline: Room phải mở và UI dùng được mà không cần server.
- Nếu dùng SQLCipher/Keystore encryption, test thêm vòng đời khóa và restore; không đổi key/quy trình backup âm thầm khi build flavor khác.
- Giữ rollback data migration là vấn đề quan trọng: app đã nâng schema rồi downgrade binary cũ có thể không đọc được. **Không giả định Play rollback tự đảo ngược migration.**

### WorkManager và outbox

WorkManager quản lý lịch chạy nền, nhưng **Room outbox là source of truth** cho các lệnh cần server ACK. Sau upgrade, nếu WorkerSpec cũ được restore và tên class Worker đổi/loại bỏ, có thể cần migration hoặc xử lý tương thích; không để WorkManager crash vô hạn khiến R5 không còn được đồng bộ.

~~~kotlin
// PSEUDOCODE minh họa source of truth cho pending.
data class PendingNoteCommand(
    val operationId: String,
    val environmentId: String,
    val accountScopeKey: String,
    val noteId: String,
    val payload: String,
    val state: String
)

suspend fun reconcilePending(
    environment: AppEnvironment,
    activeAccountScopeKey: String,
    dao: PendingCommandDao,
    scheduler: SyncScheduler
) {
    // Dao phải lọc đồng thời môi trường và tài khoản.
    val pending = dao.pendingFor(
        environmentId = environment.name,
        scopeKey = activeAccountScopeKey
    )

    if (pending.isNotEmpty()) {
        scheduler.enqueueFor(
            environment = environment.name,
            accountScopeKey = activeAccountScopeKey
        )
    }
}
~~~

`PendingCommandDao`, `SyncScheduler` và `enqueueFor` là interface giả định; đoạn này không chứng minh scheduling bền vững khi process death. Cần test worker/job thật, operation idempotency, retry và reconnect.

### Tại sao cần `environmentId` trong command?

Dù sandbox và production được cài song song bằng applicationId khác, một app có thể có cấu hình cũ, remote config hoặc quá trình chuyển tenant/backend. Gắn **environment identity bất biến** vào command/operation giúp chặn việc gửi payload đã tạo cho staging sang production chỉ vì URL bị đổi. Định danh này **khác** `accountScopeKey`, vì cùng email hoặc userId có thể xuất hiện trong hai môi trường độc lập.

Nếu hệ thống đã có database file tách hẳn theo môi trường với chính sách migration nghiêm ngặt, `environmentId` vẫn là guardrail hữu ích cho audit/test. Tuy nhiên app không nên cho phép runtime đổi tùy ý environment production thông qua một string preference.

## 15. Authentication, OAuth và fingerprint: lỗi chỉ xuất hiện ở release

Một ứng dụng có thể đăng nhập tốt trong `sandboxDebug` nhưng không nhận callback ở `productionRelease` vì **package name và chứng chỉ chữ ký khác**.

### Danh sách cần đăng ký đúng cho nhà cung cấp identity

| Biến thể | Package | Chứng chỉ cài đặt | Redirect |
| --- | --- | --- | --- |
| `sandboxDebug` | `com.example.studynotes.sandbox.debug` | Debug signing cert | `studynotes-sandbox://oauth-callback` |
| `sandboxRelease` | `com.example.studynotes.sandbox` | QA signing cert theo kênh | `studynotes-sandbox://oauth-callback` |
| `productionDebug` | `com.example.studynotes.debug` | Debug signing cert; tránh dữ liệu production | `studynotes://oauth-callback` nếu vẫn cho phép |
| **`productionRelease` qua Play** | **`com.example.studynotes`** | **Play app signing cert** | **`studynotes://oauth-callback`** |

**Đường callback minh họa**; OAuth/OIDC provider có thể yêu cầu HTTPS App Links với verified host, custom scheme khác hoặc các ràng buộc SDK cụ thể. Phải đăng ký đúng scheme/host và kiểm `state`/`PKCE`, không dựa vào custom scheme để xác thực danh tính người gửi.

**Chứng chỉ app signing vs upload:** Mã SHA-256 lấy từ file upload keystore của CI không nhất thiết khớp SHA-256 của APK tải từ Play. Trong Play Console, tìm chứng chỉ **app signing**, lấy fingerprint để cấu hình API provider theo quy định; upload cert dùng để Play kiểm artifact. Với **App Links**, `assetlinks.json` trên domain cần gắn đúng package và fingerprint của ứng dụng được cài, không chỉ URL giống nhau.

### Khi đăng nhập vẫn không hoạt động

1. Đọc chính xác app package ID và certificate fingerprint của **APK đang cài**, không đoán từ filename.
2. Kiểm URI callback trong **merged manifest**.
3. Kiểm public OAuth client ID/redirect URL được đăng ký tương ứng môi trường.
4. Kiểm `state`, PKCE, tenant và session; log lỗi với mã an toàn, **không** log authorization code/token.
5. Xác nhận build đang dùng production API URL và backend có cấu hình tương ứng.
6. Xác nhận app không trộn account A với staging tenant/account B khi Worker chạy.

Một chương trình “nếu auth lỗi thì bỏ certificate validation” sẽ tạo lỗ hổng bảo mật, không phải giải pháp release.

## 16. Release-safe logging, analytics và crash reporting

Môi trường production cần khả năng chẩn đoán, nhưng không được lấy cớ “cần debug” để bật log body chứa ghi chú, token hoặc outbox payload.

### Nguyên tắc logging theo môi trường

| Dữ liệu | SandboxDebug | ProductionRelease |
| --- | --- | --- |
| Basic lifecycle logs | Có kiểm soát | Giảm, tránh raw user data |
| Raw HTTP request/response bodies | Chỉ fixture giả và nếu policy cho phép | **Không** |
| `Authorization`/`Cookie` headers | **Không** | **Không** |
| Raw note title/content | **Không** | **Không** |
| Account email/session token | Không | Không |
| Request correlation ID ngẫu nhiên | Được phép khi không liên kết PII ngoài policy | Được, có retention |
| Error category, app version, device cohort | Được | Được |
| CI signing/env secrets | **Không** | **Không** |
| Crash stacktrace | Được kiểm soát | Được xử lý với mapping/retention |

Ví dụ dùng config để quyết định **mức** logging, không lấy `BuildConfig.DEBUG` làm lý do log token:

~~~kotlin
import okhttp3.logging.HttpLoggingInterceptor

fun createSafeHttpLogging(
    environment: AppEnvironment
): HttpLoggingInterceptor {
    return HttpLoggingInterceptor { message ->
        // Log sink cần redaction và privacy policy.
        // Ví dụ ở đây cố ý KHÔNG in URL/raw payload.
        if (environment.name == "sandbox") {
            // Chỉ dùng diagnostic message đã được phân loại,
            // không tự gửi message thô ra Logcat.
        }
    }.apply {
        // Cấm BODY/HEADERS trong production.
        // Với sandbox, vẫn nên dùng level NONE nếu fixture
        // có thông tin nhạy cảm; chọn BASIC rất thận trọng
        // vì URL/query có thể chứa dữ liệu.
        level = HttpLoggingInterceptor.Level.NONE
    }
}
~~~

Đoạn này minh họa **chính sách tắt HTTP logging**. Trong app thật có thể dùng network event listener/structured logging riêng đã redaction. **Bật `Level.BASIC` không luôn vô hại**: URL có thể chứa query token hoặc note identifier. Phân loại log sink và hạn chế sample/retention vẫn quan trọng.

### Crash report và analytics

- Tách project/DSN/property sandbox và production; build đúng nhưng gửi telemetry sai môi trường cũng là lỗi phát hành.
- Tắt debug-only event payload/full screenshots ngoài ý muốn.
- Sau R8 shrink, giữ mapping tương ứng `versionCode` để retrace stacktraces.
- Nếu user chọn không thu analytics theo policy, flavor/build không được tự lách consent.
- Không dùng BuildConfig field chứa **private API key** để gửi crash report.

## 17. Kiểm thử release variant: một bộ test debug không đủ

**Cần ít nhất ba tầng:**

1. **Unit/config tests**: giá trị `BuildConfig.ENVIRONMENT`, `API_BASE_URL`, validation URL và policy cờ compile.
2. **Integration/instrumentation trên release-like**: đăng nhập/Room/WorkManager/deep links/trợ năng cùng R8/manifest chính xác.
3. **Play internal/closed track upgrade smoke**: cài bản cũ Play, offline fixture, nâng lên bản mới Play, đọc Room/outbox, đăng nhập & sync khi mạng trở lại.

### Test BuildConfig tách variant

Một kiểm thử nhỏ ở **source set đúng variant** (ví dụ `src/testProductionRelease` tùy AGP/project setup) có thể viết:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class ProductionReleaseConfigTest {

    @Test
    fun productionReleaseUsesExpectedEndpoint() {
        assertEquals(
            "production",
            BuildConfig.ENVIRONMENT
        )
        assertEquals(
            "https://api.studynotes.example/",
            BuildConfig.API_BASE_URL
        )
        assertEquals(
            "com.example.studynotes",
            BuildConfig.APPLICATION_ID
        )
        assertFalse(BuildConfig.DEBUG)
    }
}
~~~

**Điều kiện test có giá trị:** Phải xác minh test thực sự được compile/chạy với **`productionRelease`**. Nếu CI chỉ chạy mặc định `testSandboxDebugUnitTest`, test trên chỉ có thể xác nhận **debug** (hoặc không được phát hiện). Gradle task naming/Android testBuildType tùy AGP; không tự giả định có task `connectedProductionReleaseAndroidTest` khi project chỉ bật instrumentation cho debug.

### Test backend identity mà không ghi dữ liệu người dùng

- Trên sandbox, dùng mock/staging backend có khả năng tiêm lỗi, kiểm host và auth.
- Trên production-like track, dùng **test account được phép** và **read-only/safe operations** với phân quyền; không tạo ghi chú thử vào tài khoản thật.
- Chặn build nếu production package chứa staging URL/sandbox callback trong merged config.
- Chặn build nếu release bật debuggable/cleartext hoặc chứa debug CA.
- Dùng fixture ID không có PII; nếu test request body để xác minh host, chỉ gửi tới test server được kiểm soát.

### Test nâng cấp theo đúng signing identity

~~~text
1. Trên thiết bị kiểm thử, cài Study Notes v1.1.0
   từ Play test track, appId=com.example.studynotes.
2. Đăng nhập scope-A test.
3. Lưu note-17 v5 khi offline, outbox R5=PENDING.
4. Cập nhật lên v1.2.0/versionCode120
   qua track thích hợp, không uninstall.
5. Mở app:
     title/revision v5 đúng;
     R5 vẫn PENDING, không dup/ACK giả;
     appId và database không đổi;
     endpoint = production.
6. Kết nối Internet có kiểm soát.
7. Worker gửi R5 bằng credential đúng scope-A,
   dùng operationId R5 để retry idempotent.
8. Server ACK, Room cập nhật synced rev phù hợp;
   không còn R5 PENDING sau ACK transaction.
9. Kiểm scope-B cùng note ID không bị ảnh hưởng.
~~~

Đây là **kịch bản test cần triển khai**, không phải bằng chứng một APK mẫu đã qua thử nghiệm. Nếu app đang dùng Play app signing, đừng thay bước 4 bằng `adb install -r` của upload-signed local APK rồi gặp signature mismatch và xóa dữ liệu để tiếp tục.

## 18. Tự động hóa release gate trong CI

**Release gate** là tập các điều kiện cần PASS trước khi đưa artifact lên Play. Trong nhóm, Gradle task PASS chỉ là một hàng.

~~~mermaid
flowchart TD
    A["Protected release branch/tag"] --> B["Checkout verified commit"]
    B --> C["Compile + unit + Room migration tests"]
    C --> D["Release-like instrumentation & UI tests"]
    D --> E["Đọc secrets ở signing job được phép"]
    E --> F["bundleProductionRelease"]
    F --> G["Validate AAB, cert, appId, version, manifest"]
    G --> H["Play internal/closed track install+upgrade"]
    H --> I["QA offline Room/WorkManager/auth/feature flows"]
    I --> J{"Tất cả release gates PASS?"}
    J -->|Không| K["STOP: không promote production"]
    J -->|Có| L["Promote rollout có kiểm soát"]
    L --> M["Theo dõi vitals/crash/sync, halt khi lỗi"]
~~~

### Gợi ý cấu trúc một pipeline

| Job | Dữ liệu/đặc quyền | Output |
| --- | --- | --- |
| **Verify source/CI** | Không có signing secret | Unit tests, static analysis, dependency policy |
| **Build release-like** | Không cần production private key nếu chỉ kiểm unsigned/test key artifact | Tests, R8 mapping, merged manifest |
| **Sign productionRelease** | **Chỉ protected job** có upload keystore | Signed AAB và signing metadata |
| **Artifact inspection** | Không cần lộ private key | applicationId, version, endpoint/manifest, upload cert |
| **Play test track** | Quyền upload theo least privilege | Artifact đã được Play ký và phát cho testers |
| **Device upgrade QA** | Test account/data và release APK thực | Kết quả update/offline/Worker/Room |
| **Promote** | Có bước kiểm soát quyền | Track rollout, giám sát/stop conditions |

### Preflight ký: fail sớm mà không lộ secrets

~~~text
release_job_preflight (PSEUDOCODE, KHÔNG PHẢI SCRIPT CHẠY):
  verify protected branch/tag and reviewed commit
  verify four keystore secret variables are present
  verify keystore exists inside approved temporary dir
  verify key alias and upload certificate match Play metadata
  select only productionRelease
  confirm versionCode > currently published/update baseline
  confirm applicationId = com.example.studynotes
  confirm ENVIRONMENT = production
  confirm API_BASE_URL begins HTTPS and matches allowlist
  fail on any mismatch; do not print secret values

after_build:
  inspect merged manifest and signed AAB
  verify no debug entrypoints/trust anchors
  verify R8 mapping is archived by build fingerprint
  upload only to approved test track after checks
~~~

**Không đưa giá trị `STUDYNOTES_UPLOAD_STORE_PASSWORD` ra `echo`, `printenv`, Gradle `println` hoặc GitHub Actions output**. Hầu hết CI cung cấp masking nhưng masking không phải bảo đảm dữ liệu không rò. Khi chạy PR từ fork, không cấp quyền truy cập signing secrets cho untrusted code; dùng protected environments/release approval và xác minh commit/artefact được ký thực sự là commit đã qua test.

### Artifact integrity

Một artifact tốt có thể gắn **checksums và build provenance** trong báo cáo CI để bảo đảm file QA kiểm và file Play upload là **cùng tệp**. Đừng rebuild một lần nữa sau QA bằng configuration khác rồi upload file mới mà vẫn lấy kết quả QA cũ làm bằng chứng. Lưu build hash, versionCode, appId, build variant, upload certificate fingerprint, mapping ID và checksum artifact; không lưu keystore private key.

## 19. Ma trận kiểm tra release: môi trường, chữ ký, dữ liệu và phân phối

Các trường hợp dùng fixture ở mục 2, trừ khi ghi một biến thể riêng. Một số dòng cần kiểm trong **Gradle/CI**, một số bằng **inspection APK/AAB**, số khác chỉ xác minh được trên **thiết bị/Play test track**. Không dùng một test UI với mock repository để kết luận chữ ký production đã hợp lệ.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| R01 | `sandboxDebug` | `com.example.studynotes.sandbox.debug`, staging |
| R02 | `sandboxRelease` | `com.example.studynotes.sandbox`, staging, non-debuggable |
| R03 | `productionDebug` | `com.example.studynotes.debug`, production host; không phân phối |
| R04 | `productionRelease` | `com.example.studynotes`, production HTTPS, non-debuggable |
| R05 | `productionRelease` có applicationId suffix | **FAIL**: không update đúng app |
| R06 | `namespace` thay đổi nhưng applicationId không đổi | Kiểm R/BuildConfig và manifest, đừng nhầm identity |
| R07 | Production flavor vẫn có staging URL | **FAIL** trước signing/upload |
| R08 | UI production host nhưng Worker staging host | **FAIL**; DI env dùng chung |
| R09 | Release app label hiện “Sandbox” | Kiểm merged resources và manifest |
| R10 | OAuth redirect production dùng sandbox scheme | **FAIL**, sửa placeholder/provider config |
| R11 | OAuth provider dùng SHA-256 upload cert cho bản Play-signed | Dùng **app signing certificate** khi provider yêu cầu cert của app được cài |
| R12 | Release có `isDebuggable=true` | **FAIL** security gate |
| R13 | Release cho phép HTTP cleartext | **FAIL**, giữ HTTPS và CA policy |
| R14 | Release tin CA debug trong base-config | **FAIL**, không đưa debug trust vào production |
| R15 | Code có TrustManager chấp nhận mọi cert | **FAIL** dù XML không cho cleartext |
| R16 | Upload keystore được commit vào repo | Security incident, thu hồi/xoay theo policy |
| R17 | CI echo password/signing secret | **FAIL**, kiểm log exposure/quyền |
| R18 | PR không tin cậy có thể dùng signing secrets | **FAIL**, protected release job |
| R19 | Mất một trong bốn secret signing | Dừng job, không fallback debug key |
| R20 | Alias của keystore sai | Signing fail; không tự tạo key mới |
| R21 | AAB có upload cert khác Play Console | Dừng upload; kiểm signing config/cert |
| R22 | Signed AAB nhưng appId sai | Dừng; chữ ký đúng không cứu sai package |
| R23 | Đã cài bản Play-signed, cố update bằng upload-signed local APK | Có thể bị signing mismatch; dùng Play track |
| R24 | `bundleSandboxRelease` đi vào production listing | AppId không khớp; CI phải chặn từ trước |
| R25 | versionCode 120, production đã phát 110 | Thỏa điều kiện tăng ở fixture |
| R26 | Internal track đã có versionCode 125 | Xem lại ordering trước khi promote 120 |
| R27 | Chỉ tăng versionName | Chưa đủ thay versionCode cho update |
| R28 | Artifact unsigned | Không phải release-ready; kiểm JAR signature/AAB |
| R29 | Dùng apksigner để verify AAB | Sai; apksigner dành cho APK |
| R30 | R8 làm serialization fail | Test release-like payload/Room/API, keep rules hẹp |
| R31 | Resource shrink loại ảnh/provider path cần dùng | Test resource/attachment trên release APK |
| R32 | Không lưu mapping của productionRelease | **FAIL** khả năng truy vết crash |
| R33 | Native code có nhưng không upload debug symbols | Bổ sung theo policy crash reporting |
| R34 | Merged manifest có debug-only exported receiver | **FAIL**, kiểm manifest cuối |
| R35 | Permission debug xuất hiện trong production | **FAIL** security review |
| R36 | FileProvider authorities trùng sandbox/prod | Dùng `applicationId` identity đúng |
| R37 | targetSdk không đáp ứng Play policy ngày nộp | Cập nhật + test behavior mới |
| R38 | minSdk tăng ngoài ý muốn | Xem thiết bị bị loại và migration policy |
| R39 | Sandbox và production có applicationId riêng | Hai data directories, cài song song |
| R40 | Sandbox và production dùng cùng app ID | Có thể thay thế/mix dữ liệu; **FAIL** |
| R41 | User scope-A có R5 PENDING trước upgrade | Sau upgrade R5 còn nguyên |
| R42 | Migration mới gọi destructive reset | **FAIL** vì xóa notes/outbox |
| R43 | App tăng syncedLocalRevision khi chưa ACK | **FAIL** offline correctness |
| R44 | Worker mới không đọc được pending command cũ | Migration/recovery cần sửa |
| R45 | Worker gửi R5 với credential account B | **FAIL** tenant/account isolation |
| R46 | Worker gửi R5 staging sau upgrade production | **FAIL** env isolation |
| R47 | Server response mất | Retry cùng operationId/payload, không tạo bản sao |
| R48 | UI báo Synced chỉ vì Room commit | **FAIL**; phân biệt SavedLocal/ACK |
| R49 | Kiểm update bằng uninstall/reinstall | Không chứng minh bảo toàn dữ liệu |
| R50 | Release test chỉ chạy sandboxDebug | Không đủ bằng chứng productionRelease |
| R51 | Merged manifest có callback scheme sai dù Gradle đúng | Chặn theo artifact thực |
| R52 | Local APK chạy tốt, Play-generated splits crash | Test Play track/device-specific splits |
| R53 | Release gửi analytics vào staging project | **FAIL** phân tách telemetry |
| R54 | HTTP logging ghi raw note/token | **FAIL** privacy gate |
| R55 | Crash stack đã obfuscate nhưng mapping không khớp | Lưu mapping theo artifact hash/version |
| R56 | Artifact được QA và file upload có hash khác | QA lại, không dùng chứng cứ cũ |
| R57 | Production debug build dùng tài khoản thật | Không dùng; policy hạn chế truy cập |
| R58 | Production app có backend secret trong BuildConfig | **FAIL**; chuyển server-side |
| R59 | App Links dùng SHA fingerprint sai | Kiểm package + Play app signing cert |
| R60 | Signing job chạy từ nhánh chưa review | **FAIL** protected release/provenance |
| R61 | Play Console nhận AAB nhưng không test upgrade offline | Chưa đạt data-preserving release gate |
| R62 | Outbox note-17 B cùng ID bị sync bằng scope-A | **FAIL** account isolation |
| R63 | Quy trình chỉ đo performance trên debug APK | Không đại diện release/R8/Play |
| R64 | Crash/ANR tăng mạnh sau staged rollout | Pause rollout và điều tra |
| R65 | Thay signing key tùy tiện để fix lỗi update | **Không**: quy trình key upgrade/reset riêng |
| R66 | Bản phát hành dùng cùng appId nhưng sai endpoint | **FAIL** dù update được |
| R67 | App cài thành công nhưng email/secret lộ trong logs | **FAIL** privacy/security |
| R68 | Build PASS nhưng chưa kiểm Play upload cert/metadata | **Chưa** được promote production |

**Nhóm tối thiểu phải có bằng chứng:** R01–R11 (variant, endpoint, OAuth), R12–R29 (security, ký, versioning), R30–R38 (release artifact/R8), R39–R50 (offline data), R51–R68 (phân phối, riêng tư, vận hành). Bảng có 68 trường hợp, nhưng không nhất thiết là 68 UI tests; chọn **đúng tầng** cho từng case.

## 20. Chẩn đoán theo vị trí lỗi, không đổi key/URL ngẫu nhiên

| Lỗi nhìn thấy | Có thể sai ở đâu? | Bước xác minh |
| --- | --- | --- |
| Gradle `bundleProductionRelease` fail | DSL/variant dependency/secret file | Đọc lỗi đầu tiên, xác nhận task/flavor |
| AAB không được ký | SigningConfig chưa nối hoặc biến môi trường thiếu | Kiểm JAR signature, upload cert |
| Play từ chối certificate | Upload key không đăng ký đúng | So upload certificate SHA với Play Console |
| Play từ chối package | Build sai flavor/applicationId | Inspect final AAB manifest |
| Device không cài update | App signing cert/lineage hoặc versionCode | So signed APK identity và version |
| Login debug tốt, Play release lỗi | OAuth callback/Play app signing SHA | Kiểm provider config và merged manifest |
| Release gọi staging | BuildConfig/library/Worker dùng hằng số khác | Kiểm AppEnvironment từ host thật, không log token |
| R8 release crash nhưng debug ổn | Serialization/reflection/DI/manifest | Test release-like và retrace mapping |
| Room mất note sau upgrade | Destructive migration hoặc đổi package | Kiểm data-preserving update từ Play track |
| R5 PENDING không được sync | WorkerFactory/class/constraint/auth/owner | Đọc WorkInfo và outbox (không raw content) |
| App hiển thị Synced khi offline | UI map sai local commit | Phân biệt server ACK vs SavedLocal |
| Share attachment lỗi sau shrink | FileProvider authority/resource paths | Test release APK và grant URI |
| Source manifest đúng, final sai | Source-set/dependency manifest merger | Inspect merged manifest theo variant |
| APK từ bundletool cài được, Play bản chính lỗi | Kênh ký/splits/asset delivery khác | Play testing track trên thiết bị thật |

### Sơ đồ giải quyết

~~~mermaid
flowchart TD
    A["Release candidate có lỗi"] --> B{"Lỗi xảy ra ở đâu?"}
    B -->|Build/ký| C["Kiểm variant, secret presence, upload cert"]
    B -->|Play upload| D["Kiểm appId, versionCode, upload cert"]
    B -->|Cài/update| E["Kiểm package, app signing cert, SDK"]
    B -->|Login/network| F["Kiểm URL, redirect, Play fingerprint"]
    B -->|Runtime/Room/Worker| G["Traces, R8 mapping, migration, auth scope"]
    C --> H["Sửa rồi tạo lại artifact"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Chạy lại toàn bộ gate liên quan"]
~~~

**Không “chữa” mismatch signature bằng `adb uninstall` trên thiết bị có dữ liệu thật**. Nếu cần reset một máy test, phải hiểu dữ liệu sẽ mất; dùng thiết bị/fixture chuyên biệt và Play-signed update để kiểm đường nâng cấp của người dùng.

## 21. Phát hành nhầm môi trường: cách dừng và khôi phục an toàn

**Sự cố minh họa:** `productionRelease` versionCode 120 đã lên Play internal track. AppId và chữ ký đúng, nhưng một thư viện WorkManager vẫn dùng staging endpoint và có thể gửi R5 của `scope-A` tới máy chủ thử nghiệm. Đây là **rủi ro dữ liệu** nghiêm trọng, không chỉ lỗi hiển thị.

**Xử lý theo thứ tự ưu tiên:**

1. **Dừng promote/rollout** bản bị ảnh hưởng. Xác nhận build hash, versionCode, device/test cohorts và thời điểm tiếp xúc.
2. **Ngăn phát sinh gửi sai** bằng biện pháp server/config được phép, nhưng không xóa âm thầm Room outbox local của người dùng.
3. **Xác định phạm vi ảnh hưởng**: operation IDs, môi trường và account scopes bị liên quan; không copy raw notes/tokens vào ticket/log.
4. **Giữ bằng chứng đúng quyền** và phối hợp bộ phận bảo mật/pháp lý nếu dữ liệu thật đã đến môi trường không đúng.
5. **Sửa DI/environment guard**, thêm regression test Worker endpoint và outbox owner, tạo artifact **versionCode mới hợp lệ**.
6. **Cập nhật qua Play test track trước**, kiểm note v5 + R5 PENDING vẫn bảo toàn; chỉ promote khi đủ release gate.
7. **Giám sát hậu phát hành**: crash, ANR, login, sync ACK, pending outbox và báo cáo lỗi; tránh dùng một metric “upload thành công” làm bằng chứng không mất dữ liệu.

**Rollback Play khác rollback Room:** không có bảo đảm chung rằng người dùng đã nhận code 120 sẽ tự quay về code 110 cùng dữ liệu. Android chống downgrade, schema Room mới có thể không tương thích code cũ. Thường cần **hotfix versionCode cao hơn**, staged rollout/stop thích hợp và migration bảo toàn dữ liệu. Không tuyên bố bấm “rollback” sẽ tự hoàn tác những HTTP request đã gửi.

**Vì sao tách sandbox appId có ích nhưng chưa đủ?** Nếu lỡ upload `sandboxRelease` vào listing production, package ID khác giúp Play phát hiện mismatch. Tuy nhiên bản **`productionRelease` trỏ staging URL** vẫn có package ID hợp lệ. Cần xác minh đồng thời **app identity, môi trường, chữ ký, source of truth và artifact contents**.

## 22. Bài thực hành: tạo và xác minh productionRelease của Study Notes

### Dữ kiện ca cơ sở (không gộp với các biến thể lỗi)

Đội Android chuẩn bị phát hành **Study Notes 1.2.0**. Ứng dụng trước đó **1.1.0** đã được phân phối qua **Google Play** với Play App Signing.

| Nhóm | Dữ kiện cố định |
| --- | --- |
| Service | `ANDROID_APPLICATION_DEVELOPMENT` |
| Module Gradle | `:app`, namespace `com.example.studynotes` |
| App ID production đã đăng ký Play | **`com.example.studynotes`** |
| App ID sandbox release | `com.example.studynotes.sandbox` |
| Build types | `debug`, `release` |
| Flavor dimension | `environment` |
| Flavors | `sandbox` và `production` |
| Ứng viên cần upload | **`productionRelease`** |
| Bản cũ đã phát hành | versionName **1.1.0**, versionCode **110** |
| Bản mới dự kiến | versionName **1.2.0**, versionCode **120** |
| Endpoint sandbox | `https://staging-api.studynotes.example/` |
| Endpoint production | **`https://api.studynotes.example/`** |
| OAuth redirect sandbox | `studynotes-sandbox://oauth-callback` |
| OAuth redirect production | **`studynotes://oauth-callback`** |
| App signing certificate trên Play | **P-CERT-SHA256** (ký hiệu fixture) |
| Upload certificate đăng ký Play | **U-CERT-SHA256** (ký hiệu fixture) |
| Debug signing certificate | **D-CERT-SHA256** (ký hiệu fixture) |
| Định dạng phát hành | **Upload-signed AAB** lên Google Play internal track trước |
| Build bảo mật | Release non-debuggable, HTTPS, R8 + resource shrink, không raw HTTP logs |
| Credential | Keystore và passwords từ protected CI secrets |
| Test device | Android API33 và API35, máy thật; cùng Play test track |
| Account test | `scope-A`; account `scope-B` tồn tại độc lập |
| Trạng thái mạng lúc update | **OFFLINE** |
| Room của bản cũ | Note `scope-A/note-17`, `localRevision=5`, `syncedLocalRevision=4` |
| Outbox trước update | **R5 PENDING** của `scope-A/note-17`, snapshot v5, chưa ACK |
| Room schema | Bản cũ v7 → bản mới v8, có **migration giữ toàn bộ dữ liệu** |
| Kỳ vọng sau update offline | Note v5, synced rev 4, R5 PENDING, không đổi account |
| Kỳ vọng khi có mạng trở lại | Worker dùng endpoint production, gửi R5 đúng owner, ghi server ACK |
| Tài liệu policy | Kiểm Play Console requirements/target API tại ngày nộp |

**Các chữ P-CERT/U-CERT/D-CERT chỉ là tên tượng trưng**, không phải fingerprint thực hay khóa. Tình huống yêu cầu kiểm **identity chứng chỉ**, không cần biết private key/password để giải. Không giả định API production fixture thực tồn tại.

### Timeline ca release thành công

~~~text
09:00  Git tag/commit ứng viên đã review, CI dùng protected job.
       Unit + migration tests PASS. Keystore secret chỉ cấp ở signing job.

09:05  Build :app:bundleProductionRelease.
       Flavor=production, type=release.
       final appId=com.example.studynotes, versionCode=120.
       BuildConfig.API_BASE_URL=https://api.studynotes.example/
       debug=false; cleartext=false.

09:10  AAB được ký bằng upload key có certificate U-CERT-SHA256.
       Artifact được kiểm appId, versionCode, merged manifest,
       upload signature và R8 mapping.

09:15  Upload đúng Play internal testing track.
       Play kiểm U-CERT rồi tạo APK được ký bằng
       app signing key P-CERT-SHA256.

09:20  Trên test device: bản v1.1.0 đã có R5 PENDING offline.
       Update tại chỗ qua Play lên v1.2.0, KHÔNG uninstall.

09:25  Room v7→v8 migration PASS:
       note A.note-17 vẫn v5, synced rev 4;
       outbox R5 vẫn PENDING; B.note-17 không đổi.
       UI báo "Đã lưu cục bộ, chờ đồng bộ".

09:30  Bật mạng test có kiểm soát.
       Worker dùng production endpoint + credential scope-A,
       gửi đúng operationId R5. Server nhận và ACK.
       Room ghi ACK, synced rev lên 5.
       Không lặp operation, không sửa scope-B.

09:35  Chỉ promote sau đủ QA và có cơ chế theo dõi
       crash/ANR, login, sync và rollback/hotfix policy.
~~~

**Chú ý:** Các mốc giờ là thứ tự **giả lập**, không phải thời lượng thực tế của build, review hoặc rollout. Trong đề này không có bước server ACK trước 09:30. Tại 09:25, R5 vẫn PENDING; không tự cộng kết quả 09:30 vào snapshot trước đó.

### Câu hỏi

1. Tại sao `productionRelease` phải có applicationId **không hậu tố**, còn sandboxRelease có `.sandbox`?
2. Với `namespace=com.example.studynotes`, giải thích vì sao không thể chỉ nhìn namespace để xác định package được Play cập nhật.
3. Liệt kê bốn build variants từ hai build types và hai flavors, cùng appId tương ứng.
4. Viết mảnh `productFlavors` thiết lập endpoint sandbox/production và nhãn ứng dụng; chỉ rõ cách quote string cho `buildConfigField("String",...)`.
5. Tại sao không nên đặt backend admin secret trong `BuildConfig` hay `local.properties` rồi đóng gói app?
6. Viết cách truyền `AppEnvironment` vào cả Retrofit và WorkManager để chặn library dùng staging host.
7. Vì sao `productionDebug` là biến thể nguy hiểm nếu có thể kết nối production bằng debug build?
8. Nêu ba trường của **merged manifest** phải kiểm trước phát hành: `debuggable`, `usesCleartextTraffic`, OAuth redirect.
9. Với app đang dùng PKCE, tại sao một redirect scheme riêng không đủ để bảo vệ quá trình auth?
10. Phân biệt **upload private key** và **app signing private key** trong Play App Signing.
11. AAB được ký bằng **U-CERT-SHA256**, APK người dùng nhận có cert nào trong fixture? Cert nào dùng cho API provider yêu cầu fingerprint của app được cài từ Play?
12. Nếu mất upload key, nhóm có được tự tạo một key mới rồi ký và upload ngay không? Quy trình an toàn hơn là gì?
13. Đặt tên bốn biến môi trường CI chứa đường dẫn keystore, store password, alias và key password. Tại sao không in chúng vào logs?
14. Viết lệnh Gradle tạo **AAB** đúng variant trên Windows và POSIX; phân biệt với lệnh tạo APK.
15. Dùng công cụ nào để kiểm **APK** signature, công cụ nào kiểm **AAB** có JAR signature?
16. Vì sao AAB không cài trực tiếp bằng `adb install` và `bundletool` local không tự thay thế kiểm thử Play-signed update?
17. Vì sao tăng `versionName` từ 1.1.0 lên 1.2.0 mà không tăng `versionCode` là chưa đủ?
18. Trong fixture, versionCode 120 có lớn hơn 110 không? Điều gì phải xác minh thêm ở Play test tracks?
19. Sau update offline lúc 09:25, note và outbox phải chứa những giá trị nào? Có ACK server chưa?
20. Nếu Room migration v7→v8 dùng `fallbackToDestructiveMigration` và xóa R5, bài test có PASS không? Vì sao?
21. Nếu WorkManager sau update lấy `scope-B` đang active để gửi command `scope-A`, cần check nào để ngăn rò dữ liệu?
22. Tại sao không cài đè bản Play P-CERT bằng một local APK chỉ ký U-CERT rồi dùng kết quả đó làm test update?
23. Tại sao cần `mapping.txt` chính xác của productionRelease và test app có R8 bật?
24. Khi QA kiểm AAB hash `H1` nhưng release job upload AAB hash `H2`, có thể dùng kết quả QA trước đó không?
25. Nếu sau release analytics gửi staging property và app vẫn sync production đúng, có coi toàn bộ cấu hình môi trường đã đúng không?
26. Một khi đã có 20% người dùng cài versionCode 120, nhóm có thể ép họ cài lại versionCode 110 để rollback mọi thay đổi không?
27. Nêu thứ tự release gates cần PASS trước khi promote từ Play internal track ra production.
28. Viết một **kết luận phát hành có điều kiện**, phân biệt những gì được xác minh trong fixture và những điều còn phải kiểm trên thiết bị/Play thật.

### Tự kiểm về phiên bản và dữ liệu

| Đối tượng | Trước update 09:20 | Sau update offline 09:25 | Sau ACK 09:30 |
| --- | --- | --- | --- |
| App versionCode | 110 | **120** | 120 |
| Application ID | `com.example.studynotes` | **Giữ nguyên** | Giữ nguyên |
| Cài đặt | APK ký P-CERT từ Play | APK mới ký **P-CERT** từ Play | Cùng app |
| A.note-17.localRevision | **5** | **5** | **5** |
| A.note-17.syncedLocalRevision | **4** | **4** | **5** (ACK) |
| A.outbox.R5 | PENDING | **PENDING** | ACK/đã xử lý theo policy |
| B.note-17 | Không đổi | **Không đổi** | **Không đổi** |
| Worker destination | Production theo app hiện tại | **Production** | **Production** |
| User-visible status | “Chờ đồng bộ” | **“Chờ đồng bộ”** | Có thể hiển thị “Đã đồng bộ” |
| Room schema | v7 | **v8**, migration giữ dữ liệu | v8 |

*Không suy `R5` đã ACK chỉ vì WorkManager scheduler báo work completed; phải có receipt/ACK thực từ server được Room ghi lại trong transaction phù hợp.*

## 23. Đáp án tự đối chiếu và các biến thể độc lập

### Lời giải cho ca release cơ sở

**Câu 1–3 — chọn biến thể và danh tính:** Production `applicationId=com.example.studynotes` phải giữ nguyên để Android/Play nhận đây là bản cập nhật của app đã cài, không tách dữ liệu Room sang package mới. Sandbox có `.sandbox` để cài song song/dữ liệu riêng. `namespace` liên quan mã generated `R/BuildConfig`, còn `applicationId` là danh tính package đã cài.

| Variant | App ID | API host | Có dùng để upload listing production không? |
| --- | --- | --- | --- |
| `sandboxDebug` | `com.example.studynotes.sandbox.debug` | Staging | **Không** |
| `sandboxRelease` | `com.example.studynotes.sandbox` | Staging | **Không** |
| `productionDebug` | `com.example.studynotes.debug` | Production theo fixture; nguy hiểm nếu dùng tài khoản thật | **Không** |
| **`productionRelease`** | **`com.example.studynotes`** | **Production** | **Có, sau gate** |

**Câu 4 — chọn config tại build time:** cấu hình `flavorDimensions += "environment"`, flavor sandbox đặt `applicationIdSuffix=".sandbox"`, `BuildConfig.API_BASE_URL` với chuỗi Kotlin DSL được escape thành `"\"https://staging-api.studynotes.example/\""`; production không suffix và dùng `"\"https://api.studynotes.example/\""`. `resValue("string","environment_app_name",...)` và manifest placeholder phân biệt nhãn/redirect. Mẫu ở mục 4 đủ thành phần cần thiết.

**Câu 5 — bí mật:** Mọi field/resources/strings trong app bundle có thể được trích xuất. Backend admin secret/CI signing key không bao giờ nằm ở `BuildConfig`; `local.properties` không làm secret an toàn nếu giá trị được đưa vào compiled app. Dùng backend ủy quyền, secrets manager và khóa hạn chế quyền nếu nhà cung cấp API yêu cầu public client identifier.

**Câu 6–7 — phân tách domain:** Tạo `AppEnvironment` bất biến tại composition root, inject cho HTTP client và `NotesSyncWorker`. Worker DAO lọc `environmentId` cùng `accountScopeKey`. `productionDebug` không nên cấp cho tester dùng dữ liệu thật vì debug build có thể có logs/trust policy làm lộ dữ liệu dù endpoint trỏ production.

**Câu 8–9 — manifest/auth:** `productionRelease` phải non-debuggable, cleartext không được bật, OAuth scheme/host của production đúng. Callback custom scheme có thể bị app khác đăng ký; dùng OAuth state + PKCE/provider checks/verified App Links theo SDK, không chỉ dựa scheme.

**Câu 10–12 — ký Play:** Upload private key do release CI/team quản lý để ký AAB; Play nhận và xác minh bằng **U-CERT-SHA256**. Play App Signing dùng app signing key tạo APK người dùng có **P-CERT-SHA256**. Khi nhà cung cấp cần fingerprint của APK Play-installed, dùng P-CERT (theo provider contract). Nếu upload key mất/lộ, dùng quy trình **upload key reset** với Play Console cho app đang tham gia Play App Signing; không tự dùng key mới upload khi chưa đăng ký.

**Câu 13 — bí mật CI:** `STUDYNOTES_UPLOAD_KEYSTORE_PATH`, `STUDYNOTES_UPLOAD_STORE_PASSWORD`, `STUDYNOTES_UPLOAD_KEY_ALIAS`, `STUDYNOTES_UPLOAD_KEY_PASSWORD`. Dùng protected job/secret manager và file tạm có quyền hạn chế; không in giá trị ra logs/PR artifacts.

**Câu 14–16 — tạo artifact và kiểm công cụ:**

~~~bash
# POSIX:
./gradlew :app:bundleProductionRelease
./gradlew :app:assembleProductionRelease

# Windows (PowerShell/cmd):
gradlew.bat :app:bundleProductionRelease
gradlew.bat :app:assembleProductionRelease

# APK đã ký:
apksigner verify --verbose --print-certs app-production-release.apk

# AAB upload-signed:
jarsigner -verify -verbose -certs app-production-release.aab
~~~

Dòng `bundle...` tạo AAB, `assemble...` tạo APK. AAB là nguồn cho Play/bundletool sinh APK splits; không cài bằng `adb install file.aab`. `bundletool` local có thể tạo APK dùng signing identity khác **P-CERT** của Play, nên test update Play-signed phải qua Play test track/artefact Play-signed đúng.

**Câu 17–18 — version:** `versionName` chỉ nhãn hiển thị, còn `versionCode` dùng so thứ tự update. **120 > 110** theo fixture; phải kiểm không có track/distribution đang phát versionCode lớn hơn hay đã dùng code 120, và tuân thủ Play Console version rules trước upload.

**Câu 19–21 — dữ liệu offline:** Tại 09:25, Room note `scope-A/note-17` vẫn **local v5, synced v4**; R5 vẫn **PENDING**, chưa có ACK, note B không đổi. Migration v7→v8 phải giữ notes/outbox, **không** destructive reset. Worker query/credential phải gắn owner scope-A và environment production, không dùng `activeAccount=scope-B` để đổi owner command đã tạo.

**Câu 22 — chữ ký update:** Nếu Play APK đã ký bằng P-CERT còn local APK ký U-CERT, Android có thể không cho update. Uninstall bản có dữ liệu thật **không phải cách test bảo toàn dữ liệu**. Dùng Play internal track hoặc bản thử với signing identity tương thích.

**Câu 23 — R8:** R8 có thể đổi tên lớp/method, serializer, reflection. Phải test trên bản release-like có shrink, lưu đúng `mapping.txt` với artifact để đọc stacktrace khi crash. Giữ rules hẹp theo lỗi thực, không tắt R8 bừa.

**Câu 24–25 — provenance và telemetry:** Nếu H1 khác H2, artifact QA khác artifact upload, **không được tái sử dụng kết quả QA** cho H2. Release gửi analytics vào staging cũng **sai môi trường** dù data API production đúng; cần tách crash/analytics project và kiểm quyền riêng tư.

**Câu 26 — rollback:** Không có phép bảo đảm đơn giản cho mọi thiết bị quay xuống versionCode 110 sau khi đã cài 120; Android chống downgrade và schema Room có thể đã đổi. Ưu tiên pause rollout, điều tra và hotfix versionCode cao hơn với migration/data retention.

**Câu 27 — thứ tự gates:**

~~~text
Protected source/CI
  → Unit/static/Room migration verification
  → Release-like UI/network/Worker integration
  → productionRelease build
  → AAB upload cert/appId/version/manifest inspection
  → signed artifact hash + R8 mapping archive
  → Play internal testing installation/update
  → offline note+R5 retention, then production sync ACK
  → QA sign-off / controlled rollout / telemetry watch
~~~

**Câu 28 — kết luận mẫu:**

> “Với cấu hình giả lập, ứng viên `productionRelease` được thiết kế dùng package `com.example.studynotes`, production HTTPS, versionCode 120, upload key U-CERT và quy trình Play ký APK bằng P-CERT. Bản cập nhật đúng phải giữ note v5/R5 PENDING trong Room khi offline và chỉ ACK khi WorkManager đồng bộ thành công. Các thuộc tính này là **tiêu chí kiểm**, chưa phải bằng chứng đã chạy build/CI trên thiết bị thật; chỉ được promote khi signing, final artifact, upgrade/migration, Play track và security gates đều PASS.”

### Các biến thể độc lập (mỗi biến thể thay dữ kiện được ghi)

**Biến thể A — endpoint production sai**

Thay **một dữ kiện**: `productionRelease` có appId/chữ ký/versionCode đúng, nhưng `BuildConfig.API_BASE_URL=https://staging-api.studynotes.example/`.

**Đáp án:** **FAIL và không upload/promote**. Sai môi trường có thể chuyển ghi chú thật sang staging. Sửa flavor/DI, kiểm host của cả Retrofit và Worker, build lại AAB và test. AppId đúng không cứu một base URL sai.

**Biến thể B — thiếu upload key trong CI**

Thay **một dữ kiện**: Keystore file bị xóa khỏi secret storage, CI vẫn có alias/password đã cache.

**Đáp án:** Signing phải FAIL; không dùng debug key hoặc tạo keystore mới không đăng ký. Phối hợp quản trị secret/Play Console để khôi phục key hoặc thực hiện thủ tục reset upload key nếu cần, rồi kiểm fingerprint U-CERT trước khi phát hành.

**Biến thể C — Play app signing và upload certificate bị nhầm**

Thay **một dữ kiện**: OAuth provider đăng ký **U-CERT** cho `com.example.studynotes`, trong khi bản cài qua Play mang **P-CERT**.

**Đáp án:** OAuth/API signature verification có thể thất bại dù người dùng cài app bình thường. Đăng ký P-CERT theo quy định provider cho Play-installed app; giữ upload certificate để Play xác thực upload, không tự đổi app signing key.

**Biến thể D — bản thử nghiệm có versionCode lớn hơn**

Thay **một dữ kiện**: Play internal track đã nhận versionCode **125**, trong khi candidate production đang là **120**.

**Đáp án:** Không thể giả định tester đang ở 125 sẽ được update xuống 120; với kế hoạch track/rollout cần chọn versionCode mới hợp lệ, độc nhất và thỏa quy tắc Play. Đừng dùng cùng 120 lần nữa chỉ vì `versionName` khác.

**Biến thể E — Room migration destructive reset**

Thay **một dữ kiện**: `RoomDatabase` từ schema v7 lên v8 nhưng bật `fallbackToDestructiveMigration()` và xóa notes/outbox.

**Đáp án:** **FAIL**, vì mất note-17 và R5 đang PENDING. Viết migration bảo toàn dữ liệu và test upgrade offline, không dùng “sửa crash bằng reset DB” để qua QA.

**Biến thể F — Play-signed update bị thay bằng local upload-signed APK**

Thay **bước 09:20**: tester đang dùng bản 110 ký P-CERT, nhóm chạy `adb install -r` APK 120 ký U-CERT.

**Đáp án:** Android có thể báo signing mismatch. Không uninstall app để ép cài vì mất dữ liệu cần test. Tạo update từ Play test track hoặc có APK đã ký đúng signing lineage trong môi trường hợp lệ; test lại trên cùng dữ liệu.

**Biến thể G — R8 làm Worker không tạo được**

Thay **một điều kiện**: `sandboxDebug` chạy tốt, nhưng `productionRelease` Worker liên tục thất bại vì class/factory/serialization sau shrink.

**Đáp án:** Build PASS nhưng **release chưa đạt**. Chạy integration/Worker test trên release-like có R8, xem retraced stack, sửa DI/consumer rules hoặc keep rules tối thiểu; lưu mapping và chạy lại toàn bộ sync/Room tests.

**Biến thể H — release bật HTTP logging body**

Thay **một điều kiện**: App `productionRelease` dùng `HttpLoggingInterceptor.Level.BODY` và ghi raw R5/Authorization vào Logcat.

**Đáp án:** **FAIL privacy/security**, dù server hoạt động. Tắt logging body, bảo đảm redaction/retention, kiểm không có token/note bị ghi; xem xét phạm vi rò rỉ nếu đã phát hành/test trên dữ liệu thật.

**Biến thể I — màn đọc được nhưng callback OAuth trỏ sandbox**

Thay **một điều kiện**: Production manifest còn scheme `studynotes-sandbox`, còn identity provider đăng ký `studynotes`.

**Đáp án:** Có thể đăng nhập/refresh session lỗi chỉ trong productionRelease. Sửa flavor manifestPlaceholder, kiểm merged manifest và auth callback với Play-signed APK, không thay cert validation để “qua” lỗi.

**Biến thể J — app update nhưng nhầm tài khoản**

Thay **bước 09:30**: Sau khi scope-A logout, scope-B login; Worker lấy token B rồi gửi R5 được tạo bởi A.

**Đáp án:** **FAIL account/data isolation**. WorkManager/DAO phải lọc owner account scope và môi trường, chỉ gửi khi có credential hợp lệ cho A; không “gán” R5 sang B. R5 vẫn Pending/NeedsAuth theo policy, không xóa vì chuyển account.

**Biến thể K — artifact upload khác artifact QA**

Thay **một dữ kiện**: QA đã kiểm AAB hash **H1**, nhưng pipeline tạo lại `bundleProductionRelease` sau đó bằng dependency/version khác, thu được **H2** và upload H2.

**Đáp án:** Không thể lấy test kết quả H1 làm chứng cứ H2. Giữ nguyên signed artifact đã QA và upload đúng checksum; nếu buộc rebuild, xác minh/retest H2 đầy đủ. Log versionCode, appId, upload cert và artifact provenance.

**Biến thể L — phát hành nhầm sandboxRelease**

Thay **một dữ kiện**: artifact `sandboxRelease` có appId `com.example.studynotes.sandbox`, nhóm upload vào Play listing `com.example.studynotes`.

**Đáp án:** Package không khớp listing, Play từ chối hoặc CI phải chặn từ trước. Đừng sửa appId bằng cách đổi tên file `.aab`; phải build lại **`productionRelease`** và xác minh URL, resources, manifest, signed identity.

**Biến thể M — chậm đồng bộ khi offline, UI báo lỗi Save**

Thay **một dữ kiện**: Người dùng bấm Lưu offline và Room transaction note v5 + R5 PENDING **đã commit**, nhưng WorkManager chưa thể kết nối backend.

**Đáp án:** Không gọi Save failure chỉ vì sync chưa chạy; UI nên báo **đã lưu cục bộ, chờ đồng bộ**. Worker retry khi đủ điều kiện; chỉ báo synced sau ACK. Việc thay release build không được phá semantics offline-first.

## 24. Checklist bàn giao, tài liệu chính thức và tổng kết

### Checklist trước khi cho phép một bản productionRelease rời CI

| Kiểm tra | Bằng chứng cần giữ | Điều kiện PASS |
| --- | --- | --- |
| **Source commit** | Protected tag/commit/hash | Đúng phiên bản đã review |
| **Gradle variant** | Task `bundleProductionRelease` và output | Không phải sandboxRelease/debug |
| **Application ID** | Final AAB/manifest | **`com.example.studynotes`** |
| **Version** | AAB versionCode/versionName + Play tracks | 120 tăng hợp lệ, chưa dùng/trùng track |
| **Namespace vs ID** | BuildConfig/manifest check | Không nhầm generated namespace với install identity |
| **Endpoint** | BuildConfig, DI, observed safe host | **Production HTTPS**, không staging |
| **OAuth/deep links** | Merged manifest + provider registration | Redirect và Play app signing cert đúng |
| **App name/icon** | Final merged resources | Production, không còn Sandbox |
| **Debug flags** | Manifest/BuildConfig/runtime | `debuggable=false` |
| **TLS/CA policy** | Network security config + connection test | Không cleartext, không trust-all/debug CA |
| **Secrets** | CI audit/secret scanning | Không có keystore/private secret trong source/artifact |
| **Upload signing** | AAB JAR signature/cert fingerprint | Đúng **U-CERT** đã đăng ký |
| **Play distribution** | Play test track/app signing metadata | APK người dùng dùng **P-CERT** |
| **R8/shrinking** | Release-like tests + mapping archive | Không lỗi reflection/DI/serialization |
| **Resources** | APK/AAB Analyzer/smoke tests | Provider/deeplink/icons/assets hoạt động |
| **Room migration** | Upgrade DB v7→v8 tests | Note v5/R5 tồn tại offline |
| **Outbox/Worker** | Integration test với owner/environment | R5 PENDING tới khi đúng ACK |
| **Account isolation** | scope-A/scope-B same noteId test | Không trộn ghi chú/tokens |
| **Analytics/crash** | Runtime environment capture có privacy | Tới đúng project, không lộ raw payload |
| **APK/AAB build** | Artifact inspection + signing verification | Gói cuối cùng dùng đúng variant |
| **Checksum** | Signed artifact hash | File QA kiểm = file upload |
| **Device testing** | Kết quả từ API/device cohorts | UI/auth/Worker/splits hoạt động |
| **Play upgrade** | Cài app cũ từ test track → update tại chỗ | Không uninstall/làm mất Room |
| **Play policy** | Kiểm target API, permissions, declarations tại ngày upload | Đạt yêu cầu hiện hành |
| **Monitoring** | Vitals/crash/sync dashboard + rollback/hotfix plan | Có người chịu trách nhiệm theo dõi |
| **Release sign-off** | Checklist/QC/approval | Không promote khi có FAIL nghiêm trọng |

**Không phải mọi kiểm tra đều có thể tự động hóa 100%:** ký/manifest/version có thể tự động trong CI, nhưng auth callback trên bản Play-signed, upgrade dữ liệu offline và xử lý sự cố cần test thiết bị/thực nghiệm có kiểm soát. **Build xanh không thay cho release sign-off**.

### Một mẫu báo cáo phát hành không chứa bí mật

~~~text
RELEASE CANDIDATE — STUDY NOTES
Artifact       : app-production-release.aab
Module/variant : :app / productionRelease
App ID         : com.example.studynotes
Namespace      : com.example.studynotes
Version        : 1.2.0 / code 120
Endpoint       : https://api.studynotes.example/
Network        : HTTPS, release cleartext disabled
Release flags  : non-debuggable, R8 + shrink enabled
Signing flow   : Upload key -> Play App Signing
Upload cert    : U-CERT-SHA256 (fixture fingerprint label)
Play cert      : P-CERT-SHA256 (fixture fingerprint label)
Room           : Schema v7 -> v8 migration PASS (test target)
Offline data   : note-17 v5 + R5 PENDING retained (test target)
Backend sync   : R5 ACK after network returns (test target)
QA install     : via Play internal testing track
Artifacts      : checksum, AAB inspection, R8 mapping
Approval       : only after required gates PASS
No keystore/private passwords/raw note data in report.
~~~

Các giá trị `PASS` trong mẫu chỉ mô tả **mục tiêu báo cáo của một lần chạy có thật**. Bài Markdown này **không** chạy Gradle, chưa ký AAB, chưa tải lên Google Play và chưa chứng minh các tests đã chạy; không lấy báo cáo mẫu làm chứng chỉ release.

### Tài liệu chính thức để kiểm đối chiếu khi triển khai

- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants): build types, product flavors, flavor dimensions, suffix và manifest merge.
- [Android Developers — Set the application ID](https://developer.android.com/build/configure-app-module#set-application-id): namespace vs applicationId, package identity và cập nhật.
- [Android Developers — Gradle build tips](https://developer.android.com/build/gradle-tips): `buildConfigField`, `resValue` và quản lý build configuration.
- [Android Developers — Network Security Configuration](https://developer.android.com/privacy-and-security/security-config): HTTPS/cleartext, trust anchors và debug overrides.
- [Android Developers — Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices): credential, TLS, debug policy.
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): upload key, app signing key, signing certificate và Play App Signing.
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): versionCode/versionName, upgrade/downgrade.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): cấu trúc bundle và phân phối APK splits.
- [Android Developers — bundletool](https://developer.android.com/tools/bundletool): build APK sets từ AAB cho thiết bị.
- [Android Developers — APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): kiểm nội dung APK/AAB/resources/manifests.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): xác minh APK signature.
- [Android Developers — Shrink, obfuscate, and optimize](https://developer.android.com/build/shrink-code): R8, resource shrinking và keep rules.
- [Android Developers — Troubleshoot app optimization](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization): retrace/mapping và lỗi do R8.
- [Android Developers — Room migration](https://developer.android.com/training/data-storage/room/migrating-db-versions): bảo toàn schema và dữ liệu người dùng qua update.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền, constraints, retry và persistence.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room là local source of truth, đồng bộ có thể trễ.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): tối ưu code path cần thiết và kiểm đóng gói.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): giám sát lỗi sau rollout.
- [Google Play Console Help — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): kiểm yêu cầu target API và thời hạn áp dụng theo kỳ phát hành.

### Tóm tắt

**Tạo bản release với cấu hình môi trường phù hợp** không chỉ là chọn menu **Generate Signed Bundle**. Trong Study Notes, **`sandbox`** và **`production`** phải khác endpoint, OAuth redirect, nhãn và application ID; **`debug`** và **`release`** phải khác quyền gỡ lỗi, chính sách ký và tối ưu. Artifact cuối cùng cho Google Play là **`productionRelease` có applicationId chính thức, versionCode cập nhật, HTTPS và upload-signed AAB**. Google Play sau đó dùng **app signing key** để ký APK phân phối; cần phân biệt hai chứng chỉ khi tích hợp OAuth/App Links và kiểm update.

Một quy trình an toàn sử dụng **secret manager cho signing credentials**, không nhúng private key/backend secrets vào client; kiểm **merged manifest, BuildConfig, artifact signature, R8 mapping và nội dung AAB**; thử **cài/update qua Play testing track** trên thiết bị thật. Đặc biệt, phiên bản mới phải **giữ nguyên Room note v5 cùng R5 PENDING khi offline**, chỉ gửi command bằng đúng **account scope và production environment** rồi xác nhận sau server ACK. Nếu bất kỳ gate nào về danh tính, endpoint, chữ ký, dữ liệu hoặc quyền riêng tư thất bại, **dừng promote và sửa/tạo lại artifact** — không coi “Gradle BUILD SUCCESSFUL” là bằng chứng người dùng đã có một bản cập nhật an toàn.













