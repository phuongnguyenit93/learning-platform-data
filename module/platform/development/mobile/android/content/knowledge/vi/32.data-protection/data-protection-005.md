# Tránh đưa bí mật vào mã nguồn, tài nguyên hoặc bản dựng

> **Học phần:** Bảo vệ dữ liệu  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức UI với ViewModel và luồng dữ liệu, dùng Room lưu dữ liệu ghi chú, WorkManager đồng bộ ngoại tuyến, kiểm thử trên thiết bị và phát hành qua Google Play. Bài này tập trung vào **giữ credential và bí mật hệ thống ra khỏi những thứ người dùng có thể tải xuống hoặc người khác có thể truy cập**: source code, Git history, Gradle, `BuildConfig`, tài nguyên, manifest, APK/AAB, tệp và log bản dựng.

## 1. Tình huống: “Đặt trong local.properties là an toàn rồi?”

Nhóm phát triển một ứng dụng ghi chú có các thành phần:

- App Android gọi backend để đăng nhập, đọc và đồng bộ ghi chú.
- Backend thay mặt app gọi một dịch vụ xử lý tài liệu có **khóa API có quyền tính phí**.
- Nhóm dùng CI/CD để build APK/AAB phát hành trên Google Play.
- Một người đặt khóa dịch vụ trong `local.properties`, rồi truyền vào `BuildConfig.SERVICE_KEY` để app gọi trực tiếp dịch vụ bên thứ ba.
- Một người khác để mật khẩu upload keystore trong `gradle.properties` đã commit.
- Một screenshot chứa token debug được gắn vào issue công khai.

Cả ba đều có thể làm lộ credential, nhưng qua **những bề mặt khác nhau**. Việc một file không được commit **không khiến giá trị truyền vào APK trở thành bí mật**.

Mục tiêu của bài là hiểu đúng câu hỏi:

> **Ai có thể đọc giá trị sau khi code đã commit, build đã chạy, APK được phát hành và request được gửi từ máy người dùng?**

Nếu một credential phải bí mật với người dùng ứng dụng, **không đặt credential đó ở bất kỳ vị trí nào cuối cùng được đưa lên thiết bị người dùng**.

## 2. Phân loại giá trị trước khi quyết định nơi lưu

Không phải mọi chuỗi trông như “key” đều là bí mật.

| Loại | Ví dụ minh họa | Có thể đóng gói vào app? | Biện pháp chính |
|---|---|---|---|
| **Cấu hình công khai** | Base URL của API, tên môi trường, feature flag không nhạy cảm. | Có. | Không coi đó là bí mật; server vẫn kiểm soát quyền. |
| **Định danh công khai của dịch vụ** | Project ID, OAuth client ID của ứng dụng public client. | Thường có, theo tài liệu dịch vụ. | Dùng hạn chế ứng dụng/API/quota khi nhà cung cấp hỗ trợ. |
| **Khóa client được thiết kế để công khai** | Một số Android API keys có thể giới hạn theo package + chứng chỉ ký. | Có thể, **chỉ theo contract của nhà cung cấp**. | API restriction, application restriction, quota, giám sát lạm dụng. |
| **Bí mật của backend** | Private API key tính phí, service-account private key, webhook signing secret. | **Không.** | Chỉ lưu trên server/secret manager, không gửi xuống app. |
| **Bí mật ký/phát hành** | Upload-keystore, mật khẩu ký, credential Google Play Publishing API. | **Không.** | CI secret store, quyền tối thiểu, kiểm soát bản dựng. |
| **Credential người dùng lúc chạy** | Access token/refresh token từ luồng login. | Có thể tồn tại trên thiết bị vì app phải sử dụng, nhưng **không hardcode**. | Thời hạn/ngữ cảnh/quyền hạn tối thiểu, bảo vệ lưu trữ, thu hồi. |
| **Dữ liệu riêng tư** | Nội dung ghi chú, attachment, URI cá nhân. | Chỉ khi thuộc quyền người dùng và cần cho chức năng. | Auth, quyền, mã hóa/lưu trữ thích hợp, hạn chế log và backup. |

**Hai câu hỏi khác nhau:**

1. **Giá trị này có được thiết kế để công khai không?** Ví dụ OAuth `client_id` của một public Android client không tương đương `client_secret` của confidential client.
2. **Giá trị này có thể bị lạm dụng nếu sao chép không?** Nếu một private key có thể tạo phí, sửa dữ liệu mọi người dùng hoặc ký request thay server, tuyệt đối không nhúng vào client.

Không đánh đồng tên `API_KEY` với “luôn bí mật”, cũng không mặc định “đã gọi là Android key thì an toàn khi public”. Phải dựa vào **contract cụ thể và quyền thực tế** của key.

## 3. Mô hình đe dọa: kẻ xem được những gì?

Một người có thể:

- Clone repository public hoặc đọc source từ một bản sao lưu bị chia sẻ.
- Xem commit, pull request, tag, lịch sử Git và nhánh đã xóa nhưng còn trong clone.
- Tải APK/AAB hoặc trích một APK được cài để phân tích bytecode, assets, manifest, resources.
- Xem nội dung string/resource, decompile lớp Kotlin/Java thành biểu diễn gần với source.
- Phân tích native library (NDK), tìm string hằng, giải mã Base64 hoặc nối các mảnh string.
- Đọc CI build logs, test reports, crash reports hoặc file đính kèm chứa thông tin nhạy cảm nếu có quyền.
- Điều khiển máy của **chính họ** để quan sát request và trạng thái runtime của app.

Mã hóa/obfuscation có thể tăng chi phí phân tích, nhưng **không tạo được bí mật vĩnh viễn trên thiết bị do đối phương kiểm soát**. Nếu app cần đọc được key để gửi request, một người có đủ quyền kiểm soát môi trường có thể tìm cách quan sát key lúc sử dụng.

Phạm vi bảo vệ thực tế:

- **Giữ server credentials ở server.**
- **Không để bí mật lưu trữ/phát hành trong source, output, cache và log.**
- **Giảm thiểu hậu quả khi token người dùng bị lấy cắp** bằng scope, tuổi thọ, revoke và kiểm tra quyền.
- **Phát hiện và xử lý lộ lọt** chứ không chỉ che chuỗi trong mã.

## 4. Các bề mặt dễ làm lộ bí mật trên Android

```mermaid
flowchart TD
    A["Credential / secret"] --> B{"Nơi được đưa vào?"}
    B --> C["Kotlin/Java, test fixture"]
    B --> D["Gradle, local.properties, CI env"]
    B --> E["strings.xml, manifest, res/raw, assets"]
    B --> F["C/C++ NDK / native .so"]
    B --> G["Runtime logs, crash reports"]
    D --> H["BuildConfig / resValue / manifestPlaceholders"]
    C --> I["APK / AAB / AAR"]
    E --> I
    F --> I
    H --> I
    G --> J["Logcat / CI artifacts / analytics"]
    I --> K["Thiết bị có thể phân tích"]
    D --> L["Git / build logs / cache / artifact store"]
```

**Bài học:** chuyển một chuỗi từ Kotlin sang XML hoặc Gradle không thay đổi vấn đề nếu kết quả cuối vẫn chứa chuỗi đó.

Ví dụ một private API key của backend có thể bị lộ khi:

```text
build.gradle.kts → buildConfigField → BuildConfig → DEX trong APK
local.properties → resValue → resources.arsc trong APK
CI environment → manifestPlaceholders → AndroidManifest.xml trong APK
assets/private.json → gói assets trong APK
NDK string literal → lib/*.so trong APK
```

Vì thế **đường đi của giá trị quan trọng hơn tên file ban đầu**.

## 5. Không hardcode credential trong mã nguồn Kotlin/Java

Anti-pattern, chỉ dùng placeholder không có hiệu lực:

```kotlin
// SAI: đây là minh họa, không phải credential thật.
private const val THIRD_PARTY_MASTER_KEY =
    "DEMO_ONLY_NEVER_USE_AS_REAL_SECRET"

suspend fun callPaidServiceDirectly(document: String) {
    // Client sẽ phải gửi MASTER_KEY, nên nó có thể bị quan sát.
}
```

Kể cả khi file này nằm trong module `data` thay vì `ui`, constant vẫn có thể đi vào bytecode hoặc nơi sử dụng. Các kỹ thuật sau **không khắc phục căn bản**:

- Đổi tên biến thành `CONFIG` hoặc `TOKEN_INTERNAL`.
- Chia string thành nhiều đoạn rồi nối lại.
- Chuyển sang `object`, `companion object`, Java static constant.
- Dùng Base64, XOR, Caesar cipher hoặc “mã hóa” với khóa giải mã cũng nằm trong app.
- Đặt trong native C/C++ và chỉ gọi qua JNI.
- Bật R8/ProGuard rồi kỳ vọng người khác không tìm được giá trị.

**Cách sửa:** nếu private key cho phép gọi dịch vụ có quyền của doanh nghiệp, ứng dụng Android phải gọi **backend có xác thực**, còn backend giữ key.

## 6. strings.xml, res/raw, assets và manifest đều có thể đọc

Ví dụ **không nên làm**:

```xml
<!-- res/values/strings.xml — SAI khi chứa bí mật. -->
<resources>
    <string name="private_service_key">
        DEMO_ONLY_NOT_A_REAL_KEY
    </string>
</resources>
```

```xml
<!-- AndroidManifest.xml — SAI cho server secret. -->
<application>
    <meta-data
        android:name="private_backend_key"
        android:value="DEMO_ONLY_NOT_A_REAL_KEY" />
</application>
```

`res/raw/secret.json` hoặc `assets/credentials.json` không được “ẩn” bởi đường dẫn. Chúng có thể được đóng gói vào APK, tùy cấu hình build. Tệp `google-services.json` cần đánh giá **từng trường**: nhiều giá trị là định danh/config public, nhưng **không được đưa private service-account JSON, client_secret của confidential client hoặc private key vào cùng thư mục**.

Thứ gì cần backend giữ kín thì **không có chỗ an toàn trong APK** dù tên resource là `internal_only`.

## 7. BuildConfig và resValue là cách đưa cấu hình vào app, không phải kho bí mật

Ví dụ Gradle Kotlin DSL:

```kotlin
// build.gradle.kts — minh họa cấu hình KHÔNG nhạy cảm.
android {
    buildFeatures {
        buildConfig = true
    }
    defaultConfig {
        buildConfigField(
            "String",
            "PUBLIC_API_BASE_URL",
            "\"https://api.example.test/\""
        )
        resValue(
            "string",
            "public_environment_name",
            "production"
        )
    }
}
```

Điều này hợp lý vì URL/tên môi trường **không phải bí mật**.

Anti-pattern:

```kotlin
// SAI: lấy giá trị nhạy cảm từ máy build rồi đóng gói vào APK.
// Dù CI giấu environment variable, output cuối vẫn lộ.
val masterKey =
    providers.environmentVariable("THIRD_PARTY_MASTER_KEY")
        .orNull ?: ""

android {
    defaultConfig {
        buildConfigField(
            "String", "THIRD_PARTY_MASTER_KEY",
            "\"$masterKey\""
        )
    }
}
```

Gradle environment variable chỉ **giấu đầu vào trước lúc build**; khi bạn đưa nó vào `BuildConfig`, secret đã trở thành một phần của artifact. Đây là lỗi phổ biến vì CI secret store làm người viết code có cảm giác đã bảo vệ toàn bộ đường đời của credential.

## 8. Manifest placeholders và Gradle properties cũng không biến một secret thành an toàn

Các cấu hình Gradle thường có:

- `gradle.properties` của project hoặc user.
- `local.properties` của máy phát triển.
- `providers.environmentVariable("...")`.
- `manifestPlaceholders` và `resValue`.
- Plugin sinh `BuildConfig` từ `secrets.properties` hoặc một file tương tự.

**Chỉ nhìn file gốc bị Git bỏ qua là chưa đủ.** Cần hỏi: giá trị có đi qua codegen, manifest merging, packaging, test report, logs hoặc CI artifact không?

```kotlin
// Hợp lý: application ID suffix, URL public, tên deeplink public.
android {
    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            manifestPlaceholders["publicHost"] = "dev.example.test"
        }
    }
}
```

`manifestPlaceholders` thích hợp cho **cấu hình** cần có trong manifest, không phải master key dùng để truy cập database hoặc dịch vụ bên thứ ba.

**Quy tắc thực dụng:** nếu nhìn thấy giá trị đó bằng công cụ inspect APK mà người khác có thể làm tương tự, nó không còn là secret. Không đặt nó vào output.

## 9. “Dùng .gitignore” giải quyết điều gì — và không giải quyết điều gì?

Một file `.gitignore` hợp lý có thể chứa:

```gitignore
# Tệp cục bộ chứa cấu hình riêng theo máy.
local.properties
*.jks
*.keystore

# File env / credential cục bộ theo quy ước dự án.
.env
.env.*
!*.example
secrets.properties

# Output và file phát sinh không cần đưa vào Git.
build/
**/build/
```

Những quy tắc này giúp **ngăn Git tự thêm file chưa được track**. Nhưng:

1. Nếu file từng được commit, thêm vào `.gitignore` **không xóa bản đã commit**.
2. Một key được copy từ file ignored vào `BuildConfig`/APK vẫn **bị lộ trong bản dựng**.
3. `.gitignore` không kiểm soát screenshot, CI logs, email hoặc file ZIP đã chia sẻ.
4. Ignore pattern `*.jks` không giúp nếu repository đã chứa một khóa mang phần mở rộng khác.
5. Một file bí mật bị commit ở một branch/tag khác vẫn cần xử lý sự cố.

`local.properties` trong dự án Android thường được sử dụng cho đường dẫn SDK local. Nó **không phải vault** và không nên được sử dụng như lời giải cuối để nhúng private API key vào app.

### Kiểm tra một file đã được Git track chưa

```bash
# Kiểm tra đường dẫn (không in nội dung file).
git ls-files --error-unmatch local.properties

# Kiểm tra Git có ignore một file mới theo rule hiện tại.
git check-ignore -v local.properties
```

Các lệnh này chỉ kiểm tra trạng thái Git theo repo hiện tại. Không chứng minh giá trị không tồn tại trong **lịch sử Git, artifact, tag hoặc fork**.

## 10. Đánh giá nơi cất bí mật theo đúng vòng đời

| Bí mật | Nơi lưu phù hợp | Không nên đặt ở |
|---|---|---|
| Key của dịch vụ backend | Secret manager / server environment có kiểm soát. | Android APK, remote config trả cho client, strings.xml. |
| Credential Google Play Publishing API | Kho credential CI có phân quyền tối thiểu; ưu tiên cơ chế ngắn hạn nếu được hỗ trợ. | Repository, source Android, build resources. |
| Upload-key private keystore | Kho ký/upload được quản lý an toàn; chỉ môi trường ký có quyền. | Git, `assets`, file test chia sẻ. |
| Mật khẩu keystore | CI secret store hoặc cơ chế bảo vệ tương đương. | `gradle.properties` đã commit, console log. |
| Signing key phía server | Secret manager server. | Android native library hoặc assets. |
| OAuth client secret | Backend/confidential client theo provider contract. | Android public client. |
| User access token | Bộ nhớ runtime khi cần; local store bảo vệ nếu yêu cầu duy trì session. | String constant, Crashlytics custom log, analytics event. |
| Public Android API key có restriction | App config nếu provider quy định được phép public. | Coi restriction là cách thay thế server-side authorization. |

Không có “một nơi bí mật cho tất cả”. **Bí mật của doanh nghiệp** cần ở server/CI; **credential người dùng** phải có thể tồn tại trên thiết bị để app hoạt động nhưng phải giới hạn quyền và thời hạn.

## 11. Kiến trúc đúng cho khóa API trả phí: Android → backend → nhà cung cấp

Giả sử ứng dụng ghi chú có tính năng trích xuất từ khóa, nhà cung cấp tính phí theo số request và dùng private API key.

**Thiết kế không đúng:**

```mermaid
flowchart LR
    A["Android APK chứa private API key"] --> B["Dịch vụ bên thứ ba"]
    B --> C["Tài khoản doanh nghiệp bị tính phí"]
```

**Thiết kế phù hợp hơn:**

```mermaid
sequenceDiagram
    participant UI as Android / Compose
    participant AUTH as Backend Auth
    participant API as Backend API
    participant SEC as Server Secret Manager
    participant EXT as Dịch vụ tính phí
    UI->>AUTH: Đăng nhập theo public-client flow
    AUTH-->>UI: Token user có scope/thời hạn
    UI->>API: POST /extract-keywords + token user
    API->>API: Kiểm tra owner/quota/permission/input
    API->>SEC: Lấy private provider credential
    SEC-->>API: Credential chỉ ở server
    API->>EXT: Request dùng private key
    EXT-->>API: Kết quả
    API-->>UI: Dữ liệu kết quả được phép xem
```

Backend phải:

- Xác thực tài khoản bằng credential người dùng và xác định quyền tài nguyên.
- Giới hạn lượng request, kích thước đầu vào, quota theo user/tenant.
- Không biến proxy thành endpoint công khai cho phép gọi dịch vụ bằng key công ty không giới hạn.
- Giữ provider key trong secret manager/biến môi trường server được kiểm soát; không trả key trong JSON API.
- Ghi log vừa đủ cho giám sát, không chứa provider key hoặc toàn bộ nội dung ghi chú.
- Hỗ trợ rotate/revoke key khi sự cố xảy ra.

**Không phải cứ chuyển request qua backend là đã an toàn** nếu backend không auth, không có quota hoặc trả lại key trong response.

## 12. Kotlin client chỉ cần token người dùng với quyền tối thiểu

Ví dụ interface Retrofit:

```kotlin
import retrofit2.http.Body
import retrofit2.http.POST

data class KeywordRequest(
    val noteId: String
)

data class KeywordResult(
    val keywords: List<String>
)

interface NotesBackendApi {
    @POST("v1/notes/extract-keywords")
    suspend fun extractKeywords(
        @Body request: KeywordRequest
    ): KeywordResult
}
```

Auth interceptor của ứng dụng lấy token của **người dùng đang được phép truy cập** qua nguồn session an toàn, không nhét private provider key vào app.

Để tránh lỗi đổi tài khoản:

- Mỗi request được gắn owner/session scope đúng lúc tạo.
- Nếu request đang chạy khi A → B, không dùng token B để retry request của A.
- Backend kiểm tra note thuộc user/tenant từ token, không tin riêng `noteId` do client gửi.
- Repository kiểm tra session generation trước khi nhận kết quả vào Room/UI.

`NotesBackendApi` là client tới **backend**, không phải client gọi nhà cung cấp bằng key bí mật.

## 13. OAuth trên Android là public client, không giữ client_secret

Ứng dụng Android là **public client** trong OAuth: người dùng có thể kiểm soát app binary và quá trình request. Không kỳ vọng `client_secret` của một ứng dụng confidential client có thể được bảo vệ khi nhúng trong APK.

Thiết kế thường thích hợp là **Authorization Code Flow with PKCE** và redirect URI được cấu hình/kiểm tra đúng theo hướng dẫn của identity provider.

Khái niệm:

```text
Android:
  public client_id
  per-request code_verifier (ngẫu nhiên, giữ tạm)
  code_challenge = derived from verifier
  authorization request
  authorization code -> token endpoint theo policy provider

Không đặt:
  confidential client_secret cố định vào APK
```

PKCE bảo vệ một lớp của quá trình trao đổi authorization code; nó **không thay thế** xác thực server, kiểm tra redirect URI hay quản lý access/refresh token.

Đăng nhập bằng tài khoản Google, enterprise SSO hoặc nhà cung cấp khác phải tuân theo SDK/hướng dẫn chính thức tương ứng; đừng tự tạo OAuth flow chỉ dựa vào tên biến.

## 14. Khóa API công khai của SDK: dùng restriction, không gọi là secret

Một số SDK Android được nhà cung cấp **thiết kế** để nhận API key công khai trong app. Khi đó:

1. Xác nhận **loại key đó được phép đóng gói** qua tài liệu provider.
2. Giới hạn key theo **Android package/application ID** và **chữ ký chứng chỉ** nếu provider hỗ trợ.
3. Giới hạn API/endpoint được phép gọi, quota và budget alert.
4. Dùng các key khác nhau cho debug/release nếu nhu cầu/quy tắc chứng chỉ khác nhau.
5. Theo dõi lạm dụng và chuẩn bị kế hoạch đổi key.
6. Không coi restriction là một credential “bí mật” hay thay thế kiểm tra quyền người dùng.

Ví dụ một key cho Maps SDK có mô hình restriction khác với **private server key** gọi dịch vụ có quyền quản trị. Không sao chép chính sách giữa hai API chỉ vì cả hai cùng tên `apiKey`.

### SHA-1/SHA-256 fingerprint không phải private key

Khi provider yêu cầu package + certificate fingerprint, fingerprint là thông tin dùng để ràng buộc ứng dụng; nó **không phải upload keystore private key**. Đừng vì thấy chuỗi fingerprint dài mà đánh đồng với bí mật; cũng không gửi private key để “tạo restriction”.

Với Google Play App Signing, cần kiểm tra certificate fingerprint **của ứng dụng người dùng nhận từ Google Play**, không nhầm với upload certificate khi hai chứng chỉ khác nhau.

## 15. Runtime token: cần bảo vệ nhưng không thể bất khả xâm phạm

Ứng dụng đã đăng nhập phải gửi access token trong request. Đây là trường hợp khác với **hardcode server master key**.

Bảo vệ runtime token bằng:

- Quyền tối thiểu: chỉ truy cập dữ liệu của user/tenant được cấp.
- Access token có thời hạn ngắn, refresh token theo policy hỗ trợ revoke/rotation.
- Chỉ gửi qua HTTPS với kiểm tra chứng chỉ chuẩn; không tắt xác minh TLS.
- Giới hạn nơi token đi vào: tránh logcat, analytics, crash breadcrumbs và clipboard.
- Không truyền token qua intent public, URI deep link hoặc notification text.
- Nếu cần lưu lâu hơn RAM, dùng một cách lưu trữ có bảo vệ phù hợp; cân nhắc Android Keystore để bảo vệ khóa mã hóa local.
- Khi logout, hủy session/cancel request cũ và xóa credential theo chính sách.

**Không hứa “đã dùng Android Keystore thì server token không thể bị lấy”**. Môi trường runtime do người dùng/thiết bị kiểm soát; trong lúc app dùng token, một thiết bị bị xâm nhập vẫn có thể bị quan sát. Thiết kế server phải chịu được khả năng token bị đánh cắp.

## 16. Android Keystore có vai trò gì?

Android Keystore cung cấp cơ chế tạo/lưu khóa mã hóa với thuộc tính khó hoặc không thể xuất khóa thô trong các cấu hình được hỗ trợ. Đây là công cụ cho **bảo vệ dữ liệu trên thiết bị**, không phải nơi “giấu” một master key đã hardcode trong APK.

Ví dụ về việc dùng Keystore ở mức kiến trúc:

```mermaid
flowchart TD
    A["User login: nhận refresh token"] --> B["Repository"]
    B --> C["Encrypt token bằng key do Android Keystore quản lý"]
    C --> D["Lưu ciphertext + IV/metadata vào app-private storage"]
    D --> E["Khi cần session hợp lệ"]
    E --> F["Giải mã trong process theo quyền/policy"]
    F --> G["Auth request tới server qua HTTPS"]
```

Các chi tiết bắt buộc khi triển khai mã hóa thực:

- Dùng thuật toán/chế độ AEAD phù hợp, ví dụ AES-GCM, với nonce/IV đúng quy tắc (không tái sử dụng cùng key+nonce).
- Xử lý xác thực tag/giải mã lỗi, key invalidation và trường hợp dữ liệu restore nhưng keystore key không còn.
- Dữ liệu backup phải được thiết kế tương thích; không mặc định ciphertext phục hồi sang máy khác sẽ giải mã được.
- Có thể yêu cầu khóa ràng buộc user authentication cho trường hợp cần thiết, nhưng điều đó thay đổi trải nghiệm và rủi ro mất quyền sau thay đổi sinh trắc học/khóa màn hình.
- Không tự phát minh giao thức mã hóa nếu ứng dụng có thư viện/giải pháp đã được kiểm định theo policy tổ chức.

**Giới hạn rõ ràng:** Keystore bảo vệ **khóa lưu trên thiết bị**, không biến private API key nhúng sẵn thành bí mật của nhà phát triển. Nếu client phải dùng private key đó để gọi server của nhà cung cấp, vẫn phải đưa key sang backend.

## 17. Không xem mã hóa, NDK hoặc obfuscation là nơi giữ bí mật

Ba kỹ thuật dễ bị hiểu sai:

| Kỹ thuật | Có ích cho | Không thể bảo đảm |
|---|---|---|
| R8/obfuscation | Khó đọc tên class/method, giảm kích thước app. | Không loại bỏ credential cần tồn tại để app hoạt động. |
| Native C/C++/JNI | Tính năng native, xử lý hiệu năng/chuyên biệt. | Không ngăn trích string/key đã đưa trong `lib/*.so`. |
| Mã hóa bằng khóa hardcode | Tránh chuỗi lộ ngay bằng tìm text đơn giản. | Không bảo vệ trước người phân tích app có thể truy hồi khóa/giải mã. |
| Remote Config | Cập nhật cấu hình/tính năng. | Không giữ bí mật giá trị được gửi xuống client. |
| TLS | Bảo vệ dữ liệu trên đường truyền tới endpoint được xác thực. | Không làm credential hardcode trong APK thành bí mật. |
| Play Integrity | Hỗ trợ đánh giá tín hiệu về tính toàn vẹn/nguồn gốc request theo contract. | Không thay auth/authorization, không giữ key server an toàn trong APK. |

Có thể kết hợp nhiều biện pháp để tăng độ khó bị lạm dụng, nhưng **đừng đưa một private backend credential xuống thiết bị rồi kỳ vọng tầng khó đọc sẽ bảo vệ nó**.

## 18. Firebase/Google configuration: đánh giá từng trường, không kết luận theo tên file

`google-services.json` trong Android thường chứa các **giá trị cấu hình kết nối project** như project ID, app ID và API key dành cho client. Nhiều giá trị loại này có thể được thiết kế để đi cùng app, nhưng vẫn cần:

- Xác định API key có restriction/quota phù hợp.
- Không trộn file cấu hình client với **service-account JSON có private_key**.
- Không đặt credential Admin SDK, token quản trị hoặc khóa ký service vào resources.
- Kiểm tra security rules, backend authorization và phân quyền dữ liệu từ server.
- Đối với các dịch vụ có rule-based access, **quy tắc quyền** mới là ranh giới an ninh, không phải kỳ vọng người khác không biết project ID.

**Không xóa bừa file cấu hình cần thiết** chỉ vì thấy `api_key` trong một SDK; cũng không chấp nhận mọi key chỉ vì nó nằm trong file do tool tạo. Phải kiểm tra **mức quyền của từng giá trị**.

## 19. Google Play App Signing và upload key

Phân biệt:

- **App signing key:** khóa dùng để ký bản ứng dụng cuối mà người dùng nhận; nếu dùng Google Play App Signing, phần app signing key được quản lý theo mô hình dịch vụ đó.
- **Upload key:** khóa mà nhà phát triển dùng để ký bản upload gửi Google Play; việc bảo vệ upload key vẫn rất quan trọng.
- **Keystore password/key password:** thông tin dùng trong quá trình ký; không được phát hành kèm app.
- **Publishing API credential:** quyền tự động đẩy bản phát hành lên Play Console; không nên nằm trong repository.

Một sơ đồ:

```mermaid
flowchart LR
    A["CI build AAB"] --> B["Ký upload bằng upload key"]
    B --> C["Google Play Console"]
    C --> D["Play App Signing (khi bật)"]
    D --> E["Bản phân phối đã ký cho thiết bị"]
    F["CI secret store / kho khóa"] --> B
```

**Không đặt upload keystore trong `assets`/`res/raw` hay commit mật khẩu vào Gradle.** File ký chỉ cần xuất hiện trong môi trường được quyền ký, không được đóng gói kèm app.

Nếu upload key bị lộ, cần làm theo **quy trình bảo mật và khôi phục/reset upload key** do Google Play hỗ trợ, thay vì tự suy rằng chỉ đổi mật khẩu file là thu hồi được một khóa đã bị sao chép.

## 20. Cấp secret cho Gradle khi ký mà không nhúng vào ứng dụng

Ví dụ **phác thảo** Gradle Kotlin DSL để lấy thông tin ký từ biến môi trường ở **máy build có quyền**:

```kotlin
// app/build.gradle.kts — minh họa đường truyền credential
// trong môi trường ký, KHÔNG phải cách đưa key vào BuildConfig.
val uploadStorePath =
    providers.environmentVariable("ANDROID_UPLOAD_KEYSTORE_PATH")
val uploadStorePassword =
    providers.environmentVariable("ANDROID_UPLOAD_STORE_PASSWORD")
val uploadKeyAlias =
    providers.environmentVariable("ANDROID_UPLOAD_KEY_ALIAS")
val uploadKeyPassword =
    providers.environmentVariable("ANDROID_UPLOAD_KEY_PASSWORD")

android {
    signingConfigs {
        create("ciUpload") {
            // CI cung cấp tất cả giá trị trước task ký release.
            val path = uploadStorePath.orNull
            if (path != null) {
                storeFile = file(path)
            }
            storePassword = uploadStorePassword.orNull
            keyAlias = uploadKeyAlias.orNull
            keyPassword = uploadKeyPassword.orNull
        }
    }

    buildTypes {
        getByName("release") {
            signingConfig = signingConfigs.getByName("ciUpload")
        }
    }
}
```

Đây là **mã minh họa**, chưa chứa plugin DSL, dependency, cấu hình tất cả build variants hoặc validation release đầy đủ. Một pipeline production phải **fail closed** khi biến ký bắt buộc thiếu, bảo đảm Gradle không in password hoặc path nhạy cảm, và cấu hình môi trường build tránh ghi bí mật ra cache/log/artifact.

Chìa khóa tư duy: Gradle sử dụng upload keystore/password **để ký**, nhưng **không đưa chúng vào bytecode/resources/manifest**. Đừng chuyển các biến đó sang `BuildConfig`.

### Điều kiện riêng cho bản debug

Nên để developer build debug mà không cần credential release. Có thể ký debug bằng debug keystore mặc định của môi trường phát triển, dùng cấu hình public/dev backend đã giới hạn. Không dùng upload key của production cho debug chỉ vì tiện.

## 21. CI/CD: quyền tối thiểu, secret injection và log an toàn

CI là nơi hợp lý để thực hiện bước ký và phát hành, nhưng CI cũng có nhiều đường rò:

- Secret được in khi bật shell tracing `set -x` hoặc in toàn bộ environment.
- Artifact upload vô tình gồm file keystore, JSON service account, `local.properties` chứa thông tin riêng.
- Build/test runner tải dependency hoặc script không đáng tin trước khi secret được cấp.
- Một pull request từ fork không được tin cậy chạy trên runner có quyền release.
- Cache dùng chung giữa untrusted job và trusted release job chứa file credential.
- Quyền của publishing service account rộng hơn mức cần thiết.

Checklist thiết kế CI:

1. **Tách build/test không có secret** khỏi job ký/phát hành có quyền.
2. Secret được inject **chỉ vào bước cần dùng**, không vào mọi job theo mặc định.
3. Dùng runner và branch/tag approval rules phù hợp với tổ chức.
4. Giới hạn quyền ghi Play Console/API, chính sách rotation và audit.
5. Mask/redact dữ liệu nhạy cảm trong log; không dựa duy nhất vào masking tự động.
6. Xóa credential file tạm sau job và bảo đảm chúng không nằm trong artifact/cache.
7. Với nhà cung cấp hỗ trợ credential ngắn hạn, ưu tiên cơ chế liên kết danh tính thay cho private key tĩnh lâu dài.
8. Kiểm tra output thực tế trước publish, không chỉ source tree.

**Không có một cấu hình CI phổ quát**: GitHub Actions, GitLab CI, Jenkins hay một hệ thống khác có cách lưu secret/quyền khác nhau. Nguyên tắc không thay đổi: **credential chỉ xuất hiện ở môi trường được tin cậy và đúng công đoạn cần dùng**.

## 22. Quy trình build an toàn: từ developer tới Google Play

```mermaid
flowchart TD
    A["Developer: code + public config"] --> B["Local lint/test và secret scan"]
    B --> C["PR review: config/Gradle/manifest"]
    C --> D["CI build/test không có signing secrets"]
    D --> E["Static scan nguồn + artifact kiểm tra"]
    E --> F{"Có dấu hiệu rò bí mật?"}
    F -->|Có| G["Block release + phân loại và rotate khi cần"]
    F -->|Không| H["Job release tin cậy có quyền ký"]
    H --> I["Ký AAB bằng upload key"]
    I --> J["Kiểm tra artifact/log/upload scope"]
    J --> K["Google Play"]
```

**Không đợi đến trước khi upload AAB mới kiểm tra**. Phần lớn lỗi như copy secret vào `strings.xml` hoặc `BuildConfig` dễ phát hiện hơn ở PR, nhưng việc inspect artifact cuối vẫn cần vì codegen/Gradle có thể tạo ra giá trị không có sẵn nguyên văn trong source.

## 23. Kiểm tra Git working tree và lịch sử

Một số lệnh gợi ý để kiểm tra **trong repository do bạn được phép làm việc**, không in ra giá trị bí mật nếu không cần:

```bash
# Xác định file nào đang track.
git ls-files

# Tìm các ĐƯỜNG DẪN file nghi vấn, không in toàn bộ file.
git ls-files '*keystore*' '*.jks' '*secret*' '*.p12' '*.pem'

# Xem các commit chạm một đường dẫn nghi vấn.
git log --oneline --all -- path/to/suspected-file
```

Đừng đưa output của `git grep` chứa credential thực lên issue/chat/log công khai. Lệnh search pattern có thể in **toàn bộ dòng chứa bí mật**, vì vậy trong CI nên dùng scanner có redaction, cho ra **đường dẫn, loại phát hiện và trạng thái** nhưng không phát tán lại giá trị.

Nếu tool phát hiện một file `secrets.properties` đã nằm trong Git từ tháng trước, **việc xóa file ở commit mới không xóa lịch sử**. Phải xử lý như khả năng credential đã lộ, không chỉ sửa `.gitignore`.

## 24. Secret scanning cần quét nhiều lớp

Một chiến lược kiểm tra nên có:

| Lớp kiểm tra | Tìm gì? | Không thể thay thế |
|---|---|---|
| **Pre-commit/hook** | Key/PEM/password/credential có pattern hoặc độ ngẫu nhiên cao. | Review cấu hình và mô hình phân quyền. |
| **CI source scan** | Dữ liệu ở commit/PR, cả file config và test fixtures. | Phân tích lịch sử + artifact cuối. |
| **Repository history scan** | Giá trị đã commit trong nhánh/tag cũ. | Credential revocation/rotation. |
| **Dependency/build script review** | Script, plugin, bước codegen có thể đẩy bí mật vào output. | Sandbox/trust boundary CI. |
| **APK/AAB inspect** | Strings/resources/manifest/DEX/assets/native libs. | Xác minh server không gửi private key lúc runtime. |
| **CI artifacts/log scan** | File đã upload, test report, environment dump. | Secret manager và quyền truy cập. |
| **Runtime observability review** | Logcat, crash, analytics, network tracing. | Auth/authorization và bảo vệ device storage. |

Công cụ secret scanner (ví dụ Gitleaks, TruffleHog hoặc hệ thống của tổ chức) giúp phát hiện nhiều trường hợp, **không bảo đảm không có false positive hoặc false negative**. Một chuỗi bị chia mảnh hoặc encode có thể thoát rule; một public API key có thể bị cảnh báo như private key.

Quan trọng: scanner phát hiện dấu hiệu; **con người hoặc chính sách bảo mật phân loại** key có phải bí mật và phạm vi ảnh hưởng.

## 25. Kiểm tra APK/AAB được phát hành

APK/AAB là **gói phát hành**, không phải một kho secret. Trong kiểm thử security có thể:

- Liệt kê file đóng gói để xem có `assets/credentials.json`, file `.pem` hoặc keystore không.
- Xem merged AndroidManifest và `meta-data`.
- Xem `resources.arsc`, string resources, DEX/bytecode và thư viện native.
- So khớp marker thử nghiệm do nhóm tự tạo **không phải secret thật**.
- Kiểm tra bản **release variant**, không chỉ debug variant; build flavor có thể khác nhau.

Lệnh minh họa (cần công cụ tương ứng được cài trong môi trường kiểm thử):

```bash
# Kiểm tra danh sách file trong APK, không cần mở bí mật.
unzip -l app-release.apk

# Các công cụ SDK/apk analysis có thể xem manifest/resources.
# Tên lệnh/đường dẫn phụ thuộc Android SDK được cài.
apkanalyzer manifest print app-release.apk
```

Không giả định file AAB có cùng layout với APK. AAB cũng có thể được phân tích; việc Google Play tạo APK theo thiết bị **không làm secret trong input AAB tự biến mất**.

**Chỉ kiểm tra marker là chưa đủ:** nếu bí mật được mã hóa/ngụy trang, scan text có thể bỏ sót. Mục tiêu cao nhất là **thiết kế không đưa bí mật server vào app ngay từ đầu**.

## 26. Canary giả lập để chứng minh secret bị nhúng trong output

Đừng cố ý đưa một API key thật vào app để “xem có lấy được không”. Hãy dùng **chuỗi marker không có quyền truy cập**, chẳng hạn:

```text
DEMO_CANARY_NOT_A_REAL_CREDENTIAL_2026
```

Một bài thử trong project học tập:

1. Đặt marker vào một biến `buildConfigField` của debug demo.
2. Build bản debug demo.
3. Inspect DEX/resources hoặc tìm marker trong chuỗi đã trích xuất.
4. Quan sát marker có thể tìm được, dù giá trị gốc được nạp từ `local.properties`.
5. Xóa thử nghiệm, bảo đảm marker không vào release.

**Mục tiêu:** chứng minh “không commit giá trị” và “không đóng gói giá trị” là hai kiểm soát khác nhau. Không dùng token thật trong test, screenshot hay public CI log.

### Canary không chứng minh an toàn tuyệt đối

Không tìm thấy marker chưa có nghĩa là mọi credential đều an toàn: compiler có thể loại constant không dùng, biến có thể được biến đổi/encode, hoặc secret nằm trong một artifact khác. Bài thử là **minh họa đường đi**, không phải chứng nhận bảo mật.

## 27. Không để token và dữ liệu riêng tư trong log hoặc crash report

Ví dụ logging không phù hợp:

```kotlin
// SAI: in credential và dữ liệu riêng tư vào logcat/crash breadcrumbs.
Log.d("Auth", "Authorization: Bearer DEMO_TOKEN_ONLY")
Log.d("Notes", "Request body: " + note.body)
```

Ngay cả token chỉ được nhận lúc runtime cũng có thể lộ qua logging, crash analytics, báo lỗi SDK, HTTP interceptor dùng trong debug và screenshot.

Cách xử lý:

- Chỉ log mã lỗi, thời lượng, trạng thái/số lượng và request ID nếu không chứa dữ liệu nhạy cảm.
- Redact `Authorization`, `Cookie`, `Set-Cookie`, password và body private.
- Không bật HTTP body logging trong production cho API chứa thông tin đăng nhập/ghi chú.
- Cẩn thận với crash report custom keys: chúng được lưu/đẩy ra hệ thống bên ngoài.
- Review telemetry/analytics schema để không tự động thu thập nội dung input TextField hoặc URI file.
- Không để email/userId nhạy cảm trong WorkManager tag, notification hay tên file có thể chia sẻ.

```kotlin
// TỐT HƠN: log trạng thái không chứa token hoặc note content.
Log.i("NotesSync", "HTTP sync failed, code=503, retryable=true")
```

Trong hệ thống nhiều tài khoản, log scope đã ẩn hóa nếu cần để chẩn đoán; không đưa khóa định danh cá nhân nguyên văn vào log nếu policy không cho phép.

## 28. Build log, Gradle và exception cũng là đường rò

Một Gradle task có thể vô tình in key:

```kotlin
// SAI: không in biến môi trường chứa secret.
val secret =
    providers.environmentVariable("UPLOAD_PASSWORD").orNull

// println(secret)  // TUYỆT ĐỐI KHÔNG
```

Các cách vô tình lộ:

- In toàn bộ `System.getenv()` để debug CI.
- Viết `println("Signing password = ...")`.
- Shell step bật tracing và command line có chứa secret.
- Ghi credential vào `build/reports`, test snapshot hoặc generated source.
- Lưu secret trong command line arguments, vì args có thể bị ghi lại.
- Dùng Gradle build cache dùng chung giữa trusted/untrusted jobs khi task output có secret.

Kiểm soát thực tế: **secret chỉ dùng trong bước ký/upload**, mask log, review build script, hạn chế runner, không tải artifact chứa credential lên CI hoặc kho chia sẻ.

## 29. Không đưa secret vào WorkManager Data, Room hay DataStore một cách tùy tiện

`WorkManager.Data` được WorkManager lưu bền vững để worker có thể chạy sau. Vì vậy không thích hợp để mang access token nguyên văn hoặc private provider key.

**Nên dùng:**

```kotlin
import androidx.work.workDataOf

val input = workDataOf(
    "accountStorageId" to "safe-local-id",
    "pendingBatchId" to "batch-42"
)
```

Worker đọc outbox/queue tương ứng **bằng quyền account hiện hành**, lấy credential từ nguồn auth an toàn tại lúc chạy, và xác minh lại trước khi gửi/ACK.

**Không nên dùng:**

```kotlin
// SAI: gói credential vào persistent WorkRequest Data.
val input = workDataOf(
    "accessToken" to "DEMO_NOT_A_REAL_TOKEN"
)
```

Room và DataStore cũng là dữ liệu trên thiết bị, không mặc nhiên được mã hóa và **không phù hợp để giữ server master key**. Chúng có thể lưu token người dùng khi có biện pháp bảo vệ/phân quyền/backup phù hợp, nhưng không nhầm với kho secret manager của backend.

## 30. Sao lưu và khôi phục: bí mật không chỉ nằm trong APK

Ngay cả khi app không nhúng secret trong build, runtime storage vẫn cần kiểm soát:

- Token hoặc private note có thể nằm trong SharedPreferences/Room/file nội bộ.
- Android backup/restore có thể sao chép một số dữ liệu ứng dụng tùy cấu hình.
- File đính kèm có thể được export qua SAF hoặc chia sẻ ra ngoài.
- Cache ảnh và database cũ vẫn tồn tại sau chuyển tài khoản/logout nếu không dọn theo policy.
- Một ciphertext mã hóa bằng Keystore của thiết bị cũ có thể không còn giải mã được khi restore sang thiết bị khác.
- Test file/log được backup bằng quy trình nội bộ có thể chứa token dù APK sạch.

**Thiết kế backup rules cụ thể:** loại trừ dữ liệu nhạy cảm khi cần, xác định vùng nào được lưu/khôi phục và xử lý trường hợp session/token invalid sau restore. Backup rules/behavior khác nhau theo version Android và target SDK; phải kiểm thử bản app mục tiêu, không chỉ đọc một file config rồi giả định.

**Không coi “app-private storage” là tương đương “được mã hóa”**. App-private hạn chế app khác truy cập dưới sandbox thông thường, nhưng yêu cầu bảo vệ dữ liệu ở trạng thái lưu trên đĩa cần xem xét thêm.

## 31. Phân biệt dữ liệu người dùng và credential dịch vụ

Một ghi chú riêng tư và một private API key cần **hai loại chính sách**:

| Tình huống | Bản chất | Thiết kế |
|---|---|---|
| Note của A lưu trong Room để offline | Dữ liệu người dùng được phép có trên thiết bị A. | Lọc account, bảo vệ local store/backup, không log, cleanup theo policy. |
| Token của A dùng để sync | Credential runtime của A. | Hạn chế thời gian, bảo vệ khi lưu, revoke/logout và owner check. |
| Master key của dịch vụ trích xuất tài liệu | Bí mật dùng được với quyền doanh nghiệp. | Chỉ trên server, không ở Room/Keystore của client. |
| Upload keystore của bản release | Tài sản ký phát hành. | Kho khóa CI/trusted signing environment, không trong APK/Git. |
| Public project ID của dịch vụ | Định danh cấu hình. | Có thể công khai; server rules vẫn bắt buộc. |

**Không cố “giải quyết tất cả” bằng một thư viện mã hóa local.** Nó không bảo vệ một credential mà client phải gửi ra khi người dùng kiểm soát thiết bị.

## 32. Secret bị commit: xử lý sự cố chứ không chỉ xóa dòng code

Nếu phát hiện một private key thật từng được commit:

1. **Ngừng phát hành và thông báo đầu mối security/owner** theo quy trình tổ chức.
2. **Xác định phạm vi:** key thuộc dịch vụ nào, quyền gì, có thể bị truy cập từ đâu, đã đi qua repo/public branch/CI/artifact/APK nào.
3. **Revoke hoặc vô hiệu hóa credential đã lộ** khi có thể; tạo key mới với scope/quota tối thiểu.
4. **Cập nhật backend/CI** để dùng secret mới ở nơi được bảo vệ, không nhúng lại vào client.
5. **Kiểm tra access/audit logs** và dấu hiệu sử dụng trái phép; xử lý billing/quyền nếu cần.
6. **Dọn nguồn phát tán:** history Git theo quy trình phối hợp, artifacts, logs, issue attachments, backups, mirrors/forks trong khả năng cho phép.
7. **Bổ sung kiểm soát:** secret scanner, CODEOWNERS/review rule, CI least privilege.
8. **Xác minh lại** artifact release và các đường request thực tế.

**Thứ tự quan trọng:** không chỉ rewrite Git history rồi nghĩ key an toàn trở lại. Một bản sao có thể đã tồn tại. **Rotation/revocation thường là hành động thiết yếu** nếu credential có thể bị lạm dụng.

### Vì sao lịch sử Git cần phối hợp?

Rewrite history có thể đổi commit hashes, ảnh hưởng clone, branch, tag, PR và CI. Phải có kế hoạch team, hướng dẫn đồng bộ lại repository và làm sạch artifact/cache. Không tự force-push rewrite một repository chung nếu chưa có thẩm quyền và quy trình.

## 33. Nếu secret đã nằm trong một APK/AAB từng phát hành

Tình huống khó hơn: private provider key đã được đóng gói trong app release và phát hành tới người dùng.

Cần giả định giá trị đó **có thể đã bị lấy**, dù chưa có bằng chứng bị lạm dụng.

Quy trình:

1. Thu hồi/rotate credential phía nhà cung cấp; không chờ mọi người dùng cập nhật ứng dụng.
2. Chuyển quyền nhạy cảm sang backend và phát hành client mới **không chứa key**.
3. Phân tích ảnh hưởng tới API/quota/billing và quyền truy cập.
4. Nếu key từng cho phép admin/database write, đánh giá dữ liệu có bị thao túng hay không.
5. Giám sát request dùng key cũ và ngăn dùng lại theo khả năng provider.
6. Cập nhật CI/release pipeline để key tương tự không quay lại trong artifacts.
7. Nếu signing/upload credential lộ, theo đúng quy trình bảo mật/phục hồi khóa tương ứng của hệ sinh thái phát hành.

**Không thể “thu hồi bí mật khỏi các APK đã được tải về”** bằng một lần xóa commit hoặc push app mới. Chỉ có thể thu hồi **giá trị sử dụng** của secret thông qua cơ chế server/provider và thay kiến trúc.

## 34. Viết test để tránh tái tạo lỗi

Bài này cần cả **test logic phân loại** và **kiểm thử artifact**.

### 34.1. Test policy: private key không được xuất hiện trong client config

```kotlin
enum class ConfigSensitivity {
    PUBLIC,
    USER_RUNTIME_CREDENTIAL,
    SERVER_SECRET,
    RELEASE_SIGNING_SECRET
}

enum class ConfigDestination {
    ANDROID_BUILD_RESOURCE,
    ANDROID_RUNTIME_PROTECTED_STORE,
    BACKEND_SECRET_STORE,
    CI_SIGNING_CONTEXT
}

fun isAllowed(
    sensitivity: ConfigSensitivity,
    destination: ConfigDestination
): Boolean = when (sensitivity) {
    ConfigSensitivity.PUBLIC ->
        true

    ConfigSensitivity.USER_RUNTIME_CREDENTIAL ->
        destination == ConfigDestination.ANDROID_RUNTIME_PROTECTED_STORE

    ConfigSensitivity.SERVER_SECRET ->
        destination == ConfigDestination.BACKEND_SECRET_STORE

    ConfigSensitivity.RELEASE_SIGNING_SECRET ->
        destination == ConfigDestination.CI_SIGNING_CONTEXT
}
```

Đây là **model chính sách đơn giản để học**, không thay thế quyết định security thực tế. Nó coi credential runtime chỉ được lưu ở kho bảo vệ khi phải persist; có trường hợp token chỉ sống trong RAM và cần bổ sung loại destination riêng. Public không có nghĩa nên log ở mọi nơi.

Test:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ConfigPlacementPolicyTest {

    @Test
    fun serverSecretCannotGoIntoAndroidResource() {
        assertFalse(
            isAllowed(
                ConfigSensitivity.SERVER_SECRET,
                ConfigDestination.ANDROID_BUILD_RESOURCE
            )
        )
    }

    @Test
    fun uploadSigningSecretOnlyBelongsInSigningContext() {
        assertTrue(
            isAllowed(
                ConfigSensitivity.RELEASE_SIGNING_SECRET,
                ConfigDestination.CI_SIGNING_CONTEXT
            )
        )
        assertFalse(
            isAllowed(
                ConfigSensitivity.RELEASE_SIGNING_SECRET,
                ConfigDestination.ANDROID_BUILD_RESOURCE
            )
        )
    }
}
```

### 34.2. Test output: không chứa canary

Trong project demo hoặc CI có kiểm soát, tạo marker giả không có giá trị rồi kiểm tra release artifact không chứa marker đó trong resources/DEX/assets. Không hardcode một token thực để làm fixture.

### 34.3. Integration test: client gọi backend, không gọi provider bằng key

Fake backend xác minh Android chỉ gửi token người dùng và `noteId` cần xử lý; fake provider key **không** được cấp cho client. Dùng request logging **redacted** để test đường request, không chụp màn hình token.

### 34.4. CI policy check

Có thể yêu cầu job kiểm tra:

- Không có credential file trong danh sách Git track.
- Build script không đưa biến tên `PRIVATE_*` vào `buildConfigField`/`resValue`/`manifestPlaceholders`.
- APK/AAB không có marker/định dạng khóa nhạy cảm.
- Release job không công bố file keystore/service-account JSON trong artifact.
- Reviewer xác nhận key SDK public có restriction và quota.

**Scanner có false negative:** không coi “scan pass” là chứng cứ tuyệt đối không lộ secret. Kết hợp code review + test + kiến trúc server-side.

## 35. Đo lường và giám sát sau phát hành

Các tín hiệu hữu ích:

| Tín hiệu | Cách dùng |
|---|---|
| Phát hiện secret scanner theo repo/branch/artifact | Chặn PR hoặc phát hành có rò. |
| Key bị dùng từ nguồn bất thường | Điều tra credential có thể đã lộ. |
| Tăng đột biến quota/billing bên thứ ba | Phát hiện lạm dụng private API key hoặc proxy chưa có hạn mức. |
| Lỗi xác thực từ client sau key rotation | Đảm bảo app mới không còn lệ thuộc key cũ. |
| Token lộ trong log/crash pipeline | Sửa redaction và giới hạn truy cập telemetry. |
| CI job truy cập secret không đúng mục tiêu | Audit pipeline và quyền runner. |
| APK/AAB chứa file không dự kiến | Rà build scripts/resources/packaging. |
| Tỷ lệ logout còn credential local | Kiểm tra thu hồi/làm sạch theo chính sách. |

Không thu thập nội dung key thô để “quan sát bảo mật”. Nên lưu **số lượng/loại phát hiện, vị trí và metadata đã ẩn**, bảo vệ quyền đọc báo cáo security.

## 36. Những lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| “Secret không nằm trong Git nhưng bị lộ trong APK” | `local.properties` → `BuildConfig`. | Không đưa server secret vào build; chuyển sang backend. |
| Private key trong `strings.xml` | Nhầm resource với vault. | Xóa khỏi artifact, rotate credential. |
| App gửi request với service account JSON | Đặt quyền server trong public client. | Server proxy có auth/quota, service account ở backend. |
| “Bật R8 rồi nên key an toàn” | Obfuscation không bảo vệ runtime secret. | Thiết kế lại trust boundary. |
| Native SDK chứa master key | NDK không phải secret manager. | Đưa quyền nhạy cảm về server. |
| Key trong Git history dù đã ignore | `.gitignore` không gỡ file đã track. | Rotate + incident response + dọn history có phối hợp. |
| CI log có password | Task/shell in environment hoặc args. | Redact, giảm scope, không log giá trị. |
| Upload keystore đi kèm AAB | Packaging/upload artifact bị cấu hình sai. | Tách signing environment và kiểm tra output. |
| Client token nằm trong WorkManager Data | Đưa credential runtime vào persistence job. | Worker lookup auth an toàn, chỉ input owner ID. |
| “Ứng dụng có package restriction nên không cần auth” | Public API key restriction không thay user permissions. | Backend/server security rules và quota. |
| Bị charge lớn dù key “public” | API restriction/quota sai hoặc key loại phải bí mật. | Kiểm tra provider contract, restrict/rotate/backend. |
| App logout nhưng crash report còn token | Logging hoặc telemetry lộ credential. | Redact ở interceptor, logger và crash pipeline. |
| Local Keystore key không giải mã sau restore | Khóa có thể không được backup/restore giữa thiết bị. | Thiết kế backup và session restore đúng. |
| AAB không có cleartext marker nhưng vẫn lộ | Secret bị encode/split/runtime fetch. | Review data flow, không phụ thuộc text scan. |
| Người dùng cài APK cũ vẫn truy cập private provider | Rotate chưa revoke key cũ. | Thu hồi quyền phía provider và phát hành kiến trúc mới. |
| Dev build debug dùng upload key thật | Release secret bị cấp quyền quá rộng. | Tách debug/release signing, job trusted. |

## 37. Bài tập thực hành

### Bài 1 — Phân loại sáu giá trị

Cho sáu giá trị: `API_BASE_URL`, `GOOGLE_PROJECT_ID`, `SERVICE_ACCOUNT_PRIVATE_KEY`, `PLAY_UPLOAD_STORE_PASSWORD`, `USER_ACCESS_TOKEN`, `NOTE_TITLE`. Hãy phân loại public config, server/release secret, runtime credential hoặc dữ liệu riêng tư và chọn nơi lưu phù hợp.

### Bài 2 — Từ local.properties vào BuildConfig

Một người khai báo `THIRD_PARTY_MASTER_KEY` trong `local.properties`, đã thêm file vào `.gitignore`, rồi gọi `buildConfigField`. Vì sao key vẫn có thể lộ? Hãy mô tả đường dữ liệu từ build tới APK.

### Bài 3 — Đọc mã Kotlin có vấn đề

```kotlin
const val PROVIDER_KEY = "DEMO_ONLY_NOT_A_REAL_KEY"
fun send(note: String) {
    // Gửi PROVIDER_KEY trực tiếp tới dịch vụ tính phí.
}
```

Hãy thiết kế lại flow Android → backend → provider với xác thực và hạn mức, bảo đảm key không được gửi xuống app.

### Bài 4 — Public API key và OAuth

Một SDK Android yêu cầu API key hạn chế theo package/signing certificate. Một OAuth provider yêu cầu public client ID và PKCE. Vì sao không nên nhầm những giá trị đó với private service-account key hoặc OAuth confidential client secret?

### Bài 5 — Git ignore

Một file `secrets.properties` đã được commit từ tháng trước. Hôm nay thêm nó vào `.gitignore` và xóa khỏi working tree. Credential đã an toàn chưa? Nêu những bước cần làm.

### Bài 6 — Credential ký Android

Phân biệt upload key, app signing key và mật khẩu keystore. Trong môi trường Google Play App Signing, cái nào vẫn cần bảo vệ ở CI? Nếu upload key lộ, nên làm gì?

### Bài 7 — Thực hành canary

Tạo một marker giả không có giá trị như `DEMO_CANARY_NOT_A_REAL_CREDENTIAL_2026` trong build demo, đưa qua `buildConfigField`, inspect APK rồi gỡ. Vì sao không nên dùng một secret thật cho thí nghiệm? Nếu không tìm thấy marker thì có thể tuyên bố app không chứa secret không?

### Bài 8 — Kiểm tra CI

Một release job chạy trên mọi pull request và có quyền truy cập Play API credential. Hãy đề xuất tối thiểu năm thay đổi để giảm nguy cơ lộ key qua code chưa tin cậy, logs và artifact.

### Bài 9 — Runtime token

Ứng dụng lưu access token trong `WorkManager.Data` để worker chạy sau hai ngày. Có những rủi ro gì về tuổi thọ/quyền và lưu trữ? Đề xuất cách worker lấy credential khi thực sự cần, và xử lý khi user logout.

### Bài 10 — Incident ứng dụng đã phát hành

Một private API key được nhúng trong APK bản 1.4 đã phát hành, giờ được phát hiện ở bản 1.6. Chỉ xóa key khỏi 1.7 có đủ không? Nêu quy trình xử lý backend, provider, log và build.

### Bài 11 — DataStore và Keystore

Ứng dụng giữ một refresh token user để khôi phục phiên. Vì sao plain Preferences DataStore không tự là một kho được mã hóa? Android Keystore giúp ở điểm nào, và không giúp ở điểm nào?

### Bài 12 — Dữ liệu người dùng khác bí mật dịch vụ

Ghi chú của A có thể được lưu offline trong Room, nhưng private key dùng để tính phí xử lý ghi chú không được nằm trong Room của A. Vì sao hai loại dữ liệu này cần chính sách khác nhau?

### Bài 13 — Manifest và assets

Một teammate không dùng `BuildConfig` nữa mà đặt private key vào `assets/config.json` và một `meta-data` trong manifest. Có thay đổi được threat model không? Nêu cách verify artifact cuối.

### Bài 14 — Thực hành đánh giá release

Bạn chỉ được xem mã nguồn, build logs đã redact và bản release AAB/APK trong môi trường kiểm thử. Hãy lập checklist tối thiểu tám bước để đánh giá nguy cơ lộ credential trước publish.

## 38. Lời giải gợi ý và tự đối chiếu

**Bài 1.** `API_BASE_URL`/`GOOGLE_PROJECT_ID` thường public config; `SERVICE_ACCOUNT_PRIVATE_KEY` là server secret; `PLAY_UPLOAD_STORE_PASSWORD` là release secret; `USER_ACCESS_TOKEN` là runtime credential cần bảo vệ; `NOTE_TITLE` là dữ liệu người dùng cần quyền riêng tư nhưng không phải credential. Việc chia sẻ project ID không cho phép bỏ qua server access rules.

**Bài 2.** `.gitignore` chỉ hạn chế commit file local chưa track; `buildConfigField` sinh giá trị vào code/app, DEX có thể bị inspect. Giải pháp là backend giữ master key và Android gọi backend với auth user.

**Bài 3.** App gửi token user + `noteId` đến backend; backend xác thực quyền, quota và nội dung, lấy provider key từ secret manager rồi gọi service, chỉ trả kết quả được phép cho app. Không trả provider key cho client.

**Bài 4.** Public SDK key có contract cho client và restriction; OAuth public client ID không là bí mật. Service-account private key và confidential client secret cấp quyền cao/giả định được giữ kín, nên không đóng gói vào Android.

**Bài 5.** Chưa an toàn. Key có thể còn trong commit/tags/forks/CI; cần revoke/rotate, audit và xử lý nguồn lộ/history theo quy trình phối hợp. Chỉ ignore và xóa working tree không làm key cũ vô hiệu.

**Bài 6.** Upload key và mật khẩu ký là tài sản CI cần bảo vệ; Play App Signing có thể quản lý app signing key theo dịch vụ. Nếu upload key lộ, áp dụng quy trình bảo mật và yêu cầu reset/recover upload key theo hỗ trợ Google Play, không chỉ đổi password file.

**Bài 7.** Marker giả không gây quyền truy cập/chi phí. Nó chứng minh một số giá trị từ build vào APK có thể inspect. Không tìm thấy marker có thể do compiler loại bỏ/chuyển đổi hoặc đang inspect sai variant, không kết luận mọi secret đều an toàn.

**Bài 8.** Tách PR test không có secrets, chỉ job release được phép truy cập credential, branch/tag approvals, least-privilege Play role, log masking, disable env dump/tracing, không upload keystore/JSON, isolate trusted runners/cache, artifact scan và audit.

**Bài 9.** Token trong WorkRequest Data được persist, có thể hết hạn hoặc bị dùng sai account sau switch. Worker chỉ mang owner ID, lúc chạy xác minh auth/session và lấy token phù hợp từ nguồn được bảo vệ; nếu logout, chặn/hủy theo policy.

**Bài 10.** Không đủ: APK cũ vẫn có thể được tải/giữ. Cần revoke/rotate key tại provider, di chuyển quyền về backend, kiểm tra abuse/billing/log, thay pipeline, phát hành client mới và xác minh những artifact sau không chứa key.

**Bài 11.** Preferences DataStore không mặc định mã hóa bí mật. Keystore giúp quản lý khóa để mã hóa dữ liệu local; cần quản lý IV/tag, backup, invalidation và revoke server. Keystore không biến private server key trong app thành thứ không thể trích xuất.

**Bài 12.** Ghi chú là dữ liệu app được người dùng cấp quyền giữ để offline, cần cách ly account và bảo vệ local storage. Provider private key mang quyền của doanh nghiệp và có thể gây thiệt hại toàn dịch vụ; chỉ backend/CI phù hợp được giữ.

**Bài 13.** Không. Assets/manifest vẫn trong APK; cần inspect package, merged manifest/resources/assets/DEX và scan release variant, đồng thời đổi kiến trúc để provider key ở server.

**Bài 14.** Có thể gồm: (1) phân loại config/secret, (2) review Kotlin constants, (3) review Gradle/BuildConfig, (4) review strings/manifest/assets/NDK, (5) scan Git/history, (6) scan APK/AAB, (7) kiểm tra CI logs/artifacts, (8) verify signing credentials scope, (9) review runtime logging/telemetry, (10) xác minh backend auth/quota và rotation plan.

## 39. Checklist trước khi phát hành

- [ ] Đã phân loại public config, client-restricted key, server secret, upload credential, runtime token và dữ liệu người dùng.
- [ ] Không có private provider key, service-account private key hay OAuth client secret trong Kotlin/Java/NDK.
- [ ] Không có server secret trong `BuildConfig`, `resValue`, `manifestPlaceholders`, `strings.xml`, `res/raw` hoặc `assets`.
- [ ] Bất kỳ giá trị cấp cho Gradle qua env/secret store nào đều được kiểm tra **đích cuối** trước khi build.
- [ ] Secret file không được Git track; đã xem xét lịch sử Git và artifact cũ nếu từng bị commit.
- [ ] Các key public SDK được provider cho phép đóng gói và đã giới hạn API, package/signing certificate, quota theo khả năng.
- [ ] Android OAuth public client không nhúng confidential client secret; dùng PKCE theo hướng dẫn provider.
- [ ] Private service credentials ở backend secret manager, backend xác thực user, tài nguyên, quota và tenant.
- [ ] Android runtime token có thời hạn/quyền tối thiểu, được bảo vệ khi lưu và không đi vào log/intent/WorkManager Data.
- [ ] Android Keystore được dùng đúng vai trò bảo vệ khóa local, không được quảng bá như cách giấu master key.
- [ ] HTTP request không bị log Authorization/body private trong bản phát hành; crash/analytics được redact.
- [ ] Các job PR/test untrusted không có quyền dùng release signing/Play publishing credentials.
- [ ] Upload keystore và mật khẩu chỉ có ở môi trường ký trusted; không trong repository hay AAB/APK.
- [ ] CI secrets không xuất hiện trong shell tracing, Gradle logs, test reports, build cache hoặc artifact upload.
- [ ] Có quét source, history và APK/AAB release variant; false positives/negatives được đánh giá bằng review.
- [ ] File backup, Room/DataStore, cache file, logout và process death có chính sách dữ liệu nhạy cảm.
- [ ] User credential/workers được phân vùng theo account và xác minh quyền trước gửi/ACK.
- [ ] Có quy trình incident: revoke/rotate, audit, dọn lịch sử/artefact, phát hành bản sửa và giám sát.
- [ ] Không ghi giá trị bí mật thực vào bài test, screenshot hoặc tài liệu học tập.
- [ ] Bản release đã được đánh giá về đường đi credential **từ nguồn đến package và runtime**.

## 40. Tổng kết

**Tránh đưa bí mật vào mã nguồn, tài nguyên hoặc bản dựng** không có nghĩa chỉ thêm một dòng `.gitignore`. Mục tiêu là bảo đảm **secret thực sự không bao giờ đi qua trust boundary xuống thiết bị người dùng**. Các chỗ như `BuildConfig`, `strings.xml`, `manifest`, `assets`, `lib/*.so` và APK/AAB đều có thể bị phân tích; Gradle environment/CI secret store chỉ hữu ích khi secret **không bị đóng gói tiếp**.

Trong ứng dụng Android Kotlin và Jetpack Compose, hãy đưa private API key và credential dịch vụ lên **backend**, dùng auth/authorization/quota cho từng người dùng; bảo vệ **upload key và quyền Google Play** ở bước ký/phát hành; quản lý **runtime token** với thời hạn, Keystore/local protection và xử lý logout; kết hợp secret scanning, artifact review, log redaction và rotation. Chính việc đặt đúng **chủ sở hữu và nơi sử dụng của credential** mới giảm được rủi ro lộ dữ liệu và lạm dụng quyền khi app được phát hành.

