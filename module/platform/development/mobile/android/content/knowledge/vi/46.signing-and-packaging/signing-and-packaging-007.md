# Kiểm tra chữ ký, applicationId và mã phiên bản trước khi tải lên

> **Chương:** Ký và đóng gói  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, dùng ViewModel/Flow quản lý màn hình, Room lưu ghi chú, WorkManager đồng bộ offline và Google Play phát hành ứng dụng.

**Tình huống:** Nhóm đang chuẩn bị đưa bản mới của ứng dụng ghi chú **NotePocket** lên Google Play. CI đã tạo file `app-release.aab` thành công và unit tests xanh, nhưng uploader vẫn có thể gặp các lỗi: *The Android App Bundle was signed with the wrong key*, *Version code has already been used*, *Package name does not match* hoặc *App bundle is not signed*. Nếu sửa sai bằng cách đổi `applicationId`, dùng keystore bất kỳ hoặc tăng ngẫu nhiên `versionCode`, đội phát triển có thể mất khả năng cập nhật app đang cài trên thiết bị người dùng.

Ba thông tin phải được xác minh **trên chính artifact định tải lên**, chứ không chỉ trong IDE hoặc `build.gradle.kts`:

1. **Chữ ký / signer certificate:** file đã được ký hợp lệ bằng **upload key/certificate được Play chấp nhận** (nếu dùng Play App Signing).
2. **`applicationId`:** package identity trùng **đúng ứng dụng** trong Play Console và không chứa suffix/flavor dành cho dev/staging.
3. **`versionCode`/`versionName`:** mã phiên bản phù hợp với lịch sử upload, tăng đúng quy tắc, nằm trong giới hạn; tên phiên bản đúng kế hoạch phát hành.

```mermaid
flowchart TD
    A["CI build release artifact"] --> B{"Artifact đúng biến thể?"}
    B -->|Không| X["STOP: không upload"]
    B -->|Có| C["Đọc manifest của AAB/APK"]
    C --> D{"applicationId + versionCode + versionName đúng?"}
    D -->|Không| X
    D -->|Có| E["Xác minh chữ ký + SHA-256 signer cert"]
    E --> F{"Đúng upload certificate trên Play?"}
    F -->|Không| X
    F -->|Có| G["Kiểm tra Play Console / version history / policy"]
    G --> H{"Đã qua release gates?"}
    H -->|Không| X
    H -->|Có| I["Upload đúng file SHA-256 + theo dõi Play processing"]
```

> **Phạm vi và giả định:** Bài dùng ứng dụng **NotePocket** với module `:app`, phát hành bản **Android App Bundle (AAB)** thông qua **Play App Signing**, và có thể build một APK release để kiểm tra cài đặt/phân phối ngoài Play. Các tên package, alias, mã phiên bản, SHA-256 ví dụ và đường dẫn trong bài là **giả định**, trừ khi được nêu là giá trị/quy tắc chính thức. Không có keystore, Android app hay upload thật nào được tạo trong bài. Ngày phát hành và yêu cầu target API của Google Play thay đổi theo thời gian: **kiểm tra quy định Play Console hiện hành** trước mỗi lần gửi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **package identity** (`applicationId`), Kotlin namespace, `versionCode`, `versionName` và variant/flavor thực tế.
2. Mô tả **Play App Signing**, **app signing key** khác **upload key**, cùng hai SHA-256 fingerprints hiển thị trong Play Console.
3. Biết tại sao **AAB ký bằng `jarsigner`**, còn **APK xác minh chữ ký bằng `apksigner`**; không hoán đổi công cụ.
4. Tự đọc manifest của AAB bằng `bundletool dump manifest` để lấy package, versionCode và versionName.
5. Tự đọc metadata của APK release bằng `aapt dump badging`, rồi chạy `apksigner verify --print-certs`.
6. Dùng `jarsigner -verify` và `keytool -printcert -jarfile` để kiểm tra AAB signer certificate với SHA-256 mong đợi.
7. Tính và kiểm tra `versionCode` mới với mã đã upload ở các track, tránh sử dụng lại hoặc vượt ngưỡng **2.100.000.000** của Google Play.
8. Hiểu sự khác nhau giữa **đã build**, **đã ký**, **đúng upload key**, **đã được Play tiếp nhận** và **đã phát hành cho người dùng**.
9. Phát hiện lỗi `applicationIdSuffix`, flavor staging, signing config sai, alias sai, debug build, `testOnly` hoặc artifact cũ.
10. Tạo **release gate** trong CI: kiểm file duy nhất, đọc metadata từ artifact, so đúng expected values, so SHA signer với Play certificate, khóa upload nếu sai.
11. Bảo vệ keystore/secret và điều tra các tình huống **mất upload key**, **đổi app signing key**, cài lại app/OTA.
12. Lập phiếu **pre-upload audit** và giải bài tập tình huống có dữ kiện, đáp án và các nhánh độc lập.

## 1. Nhận diện đúng artifact trước khi kiểm tra

Android Studio/AGP có thể tạo ra nhiều outputs: debug APK, release APK, release AAB, AAB của từng product flavor, file cũ từ một build trước và generated APK sets từ `bundletool`. **Không phải output nào cũng được phép upload vào cùng một app trên Google Play.**

| Artifact | Ví dụ đường dẫn | Dùng trong trường hợp nào? |
| --- | --- | --- |
| **AAB release** | `app/build/outputs/bundle/release/app-release.aab` | Đầu vào phổ biến cho upload Google Play qua Play App Signing. |
| APK release | `app/build/outputs/apk/release/app-release.apk` | Thử cài trực tiếp hoặc kênh phân phối phù hợp; cách ký phụ thuộc mục tiêu. |
| APK debug | `app/build/outputs/apk/debug/app-debug.apk` | Phát triển/test; thường dùng debug keystore và có thể có `applicationIdSuffix`. |
| AAB flavor staging | `.../bundle/stagingRelease/app-staging-release.aab` | Test nội bộ khi thiết kế flavor riêng; **không** tự động là artifact production. |
| `.apks` từ bundletool | `notepocket.apks` | Tập APK được tạo cho thiết bị/local testing; **không** upload thay AAB. |
| APK Play-generated | Tải từ Play Console / test track | Được Play tạo và ký bằng **app signing key** trong mô hình Play App Signing. |

**Chuỗi bất biến cần kiểm:**

```text
Git commit + release plan
  -> Gradle variant cụ thể (ví dụ :app:bundleProductionRelease)
  -> file .aab đúng đường dẫn
  -> package + version + signing cert đọc từ file đó
  -> hash của đúng file đó
  -> upload đúng artifact SHA-256 đã audit
```

**Không** đọc `versionCode` từ `defaultConfig` rồi mặc định AAB có giá trị đó: `productFlavors`, `buildTypes`, generated version values, variant APIs, APK split overrides và CI scripts có thể đổi metadata. Dự án có nhiều module `:app`/`:demo` cũng có thể khiến pipeline lấy nhầm file.

### 1.1. App Bundle và APK không giống nhau

- **AAB** là định dạng *publishing*: code/resources/metadata để Google Play tạo APK tối ưu theo thiết bị. AAB không phải APK cài trực tiếp bằng `adb install`.
- **APK** là định dạng Android có thể cài sau khi được ký hợp lệ. Khi cài update, hệ điều hành xét package identity và signing compatibility (có thể liên quan key rotation/lineage), cùng quy tắc version/downgrade.
- Với **Play App Signing**, APK thực tải từ Play có thể **không cùng certificate** với file AAB upload vì Google Play ký lại APK bằng **app signing key**.
- `bundletool build-apks` mô phỏng việc tạo APK từ AAB cho kiểm thử cục bộ, nhưng **không** tự chứng minh APK đó đã được Google Play ký bằng production app signing key.

### 1.2. Sự khác biệt giữa build thành công và file đủ điều kiện upload

`BUILD SUCCESSFUL` chỉ nói Gradle tasks hoàn tất. Một release AAB có thể **chưa ký** nếu chưa được cấu hình signing; Android Studio cũng có workflow tạo unsigned release bundle. Trước upload, cần tối thiểu:

```text
[ ] Đã chọn đúng module/variant và artifact path
[ ] File tồn tại, không rỗng, đúng commit
[ ] applicationId và version metadata đọc trực tiếp từ file đúng
[ ] AAB có JAR signature hợp lệ
[ ] Signer SHA-256 đúng upload certificate đã đăng ký
[ ] versionCode hợp lệ, chưa dùng, theo release plan
[ ] Chính sách Play, target API, testing và quyền upload hợp lệ
[ ] Artifact hash được lưu và chính file đó được upload
```

Đây là **pre-upload checks**; Play Console còn áp thêm kiểm tra về target API, thiết bị, chính sách, SDK, release track và tính hợp lệ của bundle.

## 2. Chữ ký: ai ký AAB, ai ký APK đến thiết bị?

### 2.1. Hai cặp key/certificate trong Play App Signing

```mermaid
sequenceDiagram
    participant CI as CI release pipeline
    participant PLAY as Google Play Console
    participant DEVICE as Thiết bị người dùng

    CI->>CI: Build AAB productionRelease
    CI->>CI: Ký AAB bằng private upload key
    CI->>PLAY: Upload signed AAB
    PLAY->>PLAY: So upload certificate đã đăng ký
    PLAY->>PLAY: Tạo APK/splits phù hợp thiết bị
    PLAY->>PLAY: Ký APK bằng app signing key
    PLAY->>DEVICE: Phân phối APK đã ký
    DEVICE->>DEVICE: Kiểm package + signing identity khi update
```

| Khái niệm | Vai trò | Nơi quản lý | Kiểm ở đâu? |
| --- | --- | --- | --- |
| **Upload private key** | Ký AAB/APK đưa lên Play và chứng minh quyền upload. | Developer/CI secret store; **không commit**. | Ký AAB; certificate fingerprint. |
| **Upload certificate** | Public certificate mà Google dùng để xác minh upload. | Play Console → mục App signing/App integrity. | **SHA-256 của signer AAB phải khớp** mục này. |
| **App signing private key** | Ký APK Google Play phân phối. | Google quản lý khi bật Play App Signing, hoặc mô hình đặc biệt đã đăng ký. | Không cần có trong CI nếu Google giữ key. |
| **App signing certificate** | Identity của APK được cài từ Play. | Play Console; public certificate có thể xuất. | Dùng khi cấu hình dịch vụ liên kết certificate/thiết bị. |

**Nhớ:** SHA-256 của **upload certificate** và SHA-256 của **app signing certificate** thường **khác nhau có chủ đích**. Nếu AAB được ký đúng upload key, SHA của nó **không cần bằng** SHA app signing certificate. So sai cột trong Console dẫn đến báo động giả hoặc, tệ hơn, kết luận cho phép ký sai.

Với ứng dụng mới sử dụng AAB, Play App Signing là luồng chuẩn. Với các ứng dụng APK lịch sử được phát hành trước thời điểm Play App Signing bắt buộc cho app mới, có trường hợp khác; kiểm tra cách app đó đang được quản lý thay vì áp quy tắc AAB cho mọi app cũ.

### 2.2. Certificate không đồng nghĩa private key

- **Private key:** bí mật dùng tạo chữ ký; nếu lộ sẽ có rủi ro chiếm quyền upload/định danh.
- **Certificate:** dữ liệu **public** chứa public key và metadata; có thể chia sẻ fingerprint với Google API, Firebase, OAuth hoặc đối tác cần nhận diện app.
- **Fingerprint SHA-256:** digest đại diện certificate, hiển thị dạng dấu hai chấm hoặc hex liền; dùng để **so sánh**, không thể dùng thay private key để ký.
- **Key alias:** tên mục trong keystore; **không phải fingerprint**, không phải applicationId và không phải mã phiên bản.

Ví dụ **hư cấu**:

```text
Production applicationId: dev.notepocket.app
Upload key alias:        notepocket-upload
Upload cert SHA-256:     AA:11:BB:22:CC:33:DD:44:... (ví dụ rút gọn)
App signing cert SHA:   77:88:99:AA:BB:CC:DD:EE:... (ví dụ rút gọn)

=> SHA khác nhau là bình thường nếu đã đăng ký hai key riêng.
=> Khi audit signed AAB, phải so Upload cert, KHÔNG so App signing cert.
```

Trong một bài kiểm tra thật cần dùng **full fingerprint SHA-256 (32 bytes / 64 ký tự hex)**; chuỗi dấu `...` ở trên chỉ minh họa cách đọc, **không** dùng làm giá trị CI.

### 2.3. Mất upload key và đổi app signing key không phải một việc

Nếu **upload private key** bị mất hoặc nghi bị lộ khi dùng Play App Signing, chủ sở hữu ứng dụng có thể yêu cầu **reset upload key** trên Play Console bằng một key/certificate mới. Điều này **không tự thay đổi** app signing key mà Play dùng để ký APK phân phối.

Ngược lại, **nâng cấp app signing key** có cơ chế riêng trong Play Console và có thể liên quan khả năng cập nhật trên các phiên bản Android khác nhau, key rotation và kênh phân phối. Không thay `upload.jks` rồi tuyên bố đã xoay app signing key của mọi APK. Không đổi `applicationId` để “giải quyết” sai chứng chỉ; như vậy tạo ứng dụng có identity khác.

### 2.4. Cài bản upload-signed APK đè lên Play-signed APK

Giả sử điện thoại đã cài NotePocket từ Play, certificate của APK là **app signing cert A**. CI tạo APK cục bộ bằng **upload cert U** rồi chạy:

```bash
adb install -r app-release.apk
```

Nếu A và U là hai key khác nhau, hệ thống có thể trả `INSTALL_FAILED_UPDATE_INCOMPATIBLE` vì signer không tương thích. Đây **không nhất thiết** là lỗi của AAB upload; đó là hành vi bảo vệ cập nhật ứng dụng. Để kiểm thử cập nhật như người dùng thật, dùng **internal/closed testing track** hay APK do Play cung cấp và ký đúng app signing key, không lấy một APK ký upload key làm đại diện APK từ Play.

**Không gỡ app của người dùng để lách** lỗi signer trên thiết bị có dữ liệu Room/ghi chú offline thật: uninstall có thể mất dữ liệu local và gây hậu quả không phục hồi.

## 3. applicationId, namespace, variant và package thực tế

### 3.1. applicationId là identity; namespace dành cho mã nguồn

```kotlin
// app/build.gradle.kts — cấu hình minh họa
android {
    namespace = "dev.notepocket.core"

    defaultConfig {
        applicationId = "dev.notepocket.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 140
        versionName = "2.4.0"
    }
}
```

- `namespace` giúp xác định tên package cho generated code như `R`/`BuildConfig` và cấu trúc Java/Kotlin của module.
- `applicationId` là **package identity của app trên thiết bị/Play**. Nó có thể khác namespace. Trong APK/AAB manifest thành phẩm, trường `package` thể hiện application ID cuối cùng.
- `Context.packageName` trong app trả application ID, không nhất thiết là namespace Kotlin.
- **Đổi applicationId sau khi app đã phát hành** khiến Play coi là ứng dụng khác. Không làm vậy để chạy một bản update trong cùng listing.

Tài liệu chính thức: [Configure the app module](https://developer.android.com/build/configure-app-module).

### 3.2. Cạm bẫy applicationIdSuffix và productFlavors

```kotlin
// Ví dụ dự án có staging và production.
android {
    namespace = "dev.notepocket.core"

    defaultConfig {
        applicationId = "dev.notepocket.app"
        versionCode = 140
        versionName = "2.4.0"
    }

    flavorDimensions += "environment"
    productFlavors {
        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"
        }
        create("production") {
            dimension = "environment"
            // Không thêm suffix vào package production.
        }
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
        getByName("release") {
            isDebuggable = false
        }
    }
}
```

**Package dự kiến** (giả sử không có override khác):

| Variant | `applicationId` thành phẩm | `versionName` dự kiến | Upload app production? |
| --- | --- | --- | --- |
| `productionRelease` | `dev.notepocket.app` | `2.4.0` | **Có**, sau gate chữ ký/version/Play. |
| `stagingRelease` | `dev.notepocket.app.staging` | `2.4.0-staging` | **Không** upload vào listing `dev.notepocket.app`. |
| `productionDebug` | `dev.notepocket.app.debug` | `2.4.0` (trong ví dụ) | **Không**. |
| `stagingDebug` | `dev.notepocket.app.staging.debug` | `2.4.0-staging` | **Không**. |

**Không suy tên package từ tên file**. Một file tên `notepocket-prod.aab` có thể chứa `dev.notepocket.app.staging` nếu CI copy nhầm artifact. Cần đọc **manifest của chính AAB đang chuẩn bị upload**.

### 3.3. Vì sao manifest source không đủ?

`src/main/AndroidManifest.xml` có thể không chứa package (các phiên bản AGP mới dùng namespace Gradle) và có **manifest merging** từ flavor, build type và library modules. Kể cả `defaultConfig.applicationId` đúng, output thực vẫn có thể khác khi cấu hình theo variant.

Sử dụng ba lớp kiểm tra:

1. **Review Gradle configuration** để hiểu ý định.
2. **Inspect merged/output manifest** (APK Analyzer hoặc task/tool phù hợp) để biết variant thực.
3. **Pre-upload CI assertion trên AAB/APK bytes cuối cùng** để đảm bảo upload đúng artifact.

Không kết luận “package đúng” chỉ bằng cách tìm `applicationId = ...` trong một file `build.gradle.kts`.

## 4. versionCode và versionName: đúng mã cho một lần upload mới

### 4.1. Hai giá trị phục vụ hai mục tiêu khác nhau

```kotlin
// app/build.gradle.kts — phần versioning minh họa
android {
    defaultConfig {
        applicationId = "dev.notepocket.app"
        versionCode = 140
        versionName = "2.4.0"
    }
}
```

| Thuộc tính | Kiểu/ý nghĩa | Có bắt buộc tăng khi update? | Ví dụ |
| --- | --- | --- | --- |
| `versionCode` | **Số nguyên dương** để Android/Play phân biệt bản mới/cũ. | **Có** cho bản upload mới; không tái sử dụng mã đã dùng. | `140` rồi `141`. |
| `versionName` | Chuỗi hiển thị cho người dùng và hỗ trợ release note. | **Không có quy tắc Android phải tăng số học**; nên nhất quán theo release plan. | `"2.4.0"`, `"2.4.1"`. |
| `targetSdk` | Mức Android behavior/app policy. | Thay theo kế hoạch nâng API/Play requirement, **không dùng làm versionCode**. | `35`. |
| `applicationId` | Identity của app. | **Phải giữ ổn định cho app đã phát hành**. | `dev.notepocket.app`. |

Google Play công bố **giới hạn `versionCode` tối đa 2.100.000.000**, thấp hơn giá trị lớn nhất của số nguyên signed 32-bit. Phải chọn số trong khoảng cho phép và không “nhảy” quá nhanh rồi hết dải mã. Kiểm tra quy định hiện hành trước khi upload. [Nguồn: Play Console — Version codes](https://support.google.com/googleplay/android-developer/answer/17367361?hl=en).

**Lưu ý về giới hạn:** Điều kiện bài tập dưới đây dùng `1 <= versionCode <= 2_100_000_000`. Một bản upload có mã vượt ngưỡng sẽ bị Play từ chối. Đây là giới hạn **Google Play**, không phải lời hứa rằng Android sẽ chạy đúng mọi trường hợp dùng các mã sát ngưỡng.

### 4.2. Mã đã dùng không được nộp lại như một artifact mới

Giả sử lịch sử NotePocket trong Play Console:

| Track/artifact đã được Play ghi nhận | Mã | Ghi chú |
| --- | ---: | --- |
| Internal testing | 137 | Test trước đó. |
| Closed testing | 138 | Test beta. |
| Production | 139 | Bản người dùng đang cài. |
| Candidate hiện tại | 140 | Dự định upload mới. |

Ở tình huống này, **140** có thể là mã hợp lệ nếu **chưa từng được dùng** cho artifact của app trong Console và các quy tắc track/version khác đều đạt. Nếu 140 đã được upload vào internal test dù chưa phát hành production, **không upload lại một AAB mới có versionCode 140**: hãy dùng lại artifact đã có trong Play Console cho track khác khi hợp lệ, hoặc tạo bản mới với **141**.

Đừng chỉ xem “mã production cao nhất là 139” rồi cho rằng 140 chắc chắn còn trống: **các track test và lịch sử artifacts** cũng cần kiểm tra. Với nhiều APK/ABI splits và các mô hình phân phối đặc biệt, Play có quy tắc về versionCode ranges; không áp một phép so đơn giản với bản production hiện tại cho mọi hệ thống nhiều APK.

### 4.3. Chọn mã phiên bản có chiến lược

Ví dụ chiến lược đơn giản cho một app phân phối AAB duy nhất:

```text
Release plan:
2.4.0 -> versionCode 140
2.4.1 -> versionCode 141
2.5.0 -> versionCode 142
...
Quy tắc: mỗi artifact mới được upload có versionCode
duy nhất; để dành khoảng đủ lớn cho nhiều năm cập nhật.
```

Có thể tạo versionCode từ CI build number, nhưng phải có **phép ánh xạ bền vững**, không bị reset khi thay CI, không tăng quá nhanh đến 2.100.000.000 và không tạo số trùng khi hai release branch chạy song song. **Timestamp `yyyyMMddHHmm` không phải luôn phù hợp**: dễ vượt giới hạn và dùng hết dải nhanh. CI không tự tạo số tùy ý mà không đọc lại mã đã dùng trong Play Console.

Với app có nhiều flavor:

```kotlin
// Không tự động suy versionCode riêng của production
// chỉ từ chuỗi này; inspect variant artifact.
defaultConfig {
    versionCode = 140
    versionName = "2.4.0"
}
```

Nếu productFlavor/variant output logic ghi đè versionCode, **giá trị trong AAB cuối cùng mới là nguồn xác nhận** cho pre-upload gate.

### 4.4. Rollback không đồng nghĩa upload lại versionCode cũ

Giả sử versionCode 140 đã phát hành, người dùng phát hiện crash khi mở ghi chú. Đội phát triển muốn quay lại tính năng của bản 139.

- Không upload lại **một AAB mới versionCode 139** như update bình thường: Play đã dùng mã đó.
- Nếu Console hỗ trợ lựa chọn artifact/version đã tồn tại cho một thao tác release/track cụ thể thì phải tuân theo logic phân phối và điều kiện version của track đó; không coi đây là quyền tái upload file mới cùng mã.
- Để sửa và phân phối một **bản cập nhật mới**, có thể áp mã nguồn ổn định của bản trước, thêm fix cần thiết, tạo **versionCode 141** và ký/kiểm tra như một release mới.
- Không xoá cơ sở dữ liệu Room hay đổi applicationId để “ép” thiết bị coi phiên bản cũ là mới.

Ngoài versionCode, việc quay về một schema Room cũ còn có nguy cơ **không đọc được dữ liệu đã migration**. Cần xem xét tương thích dữ liệu, WorkManager queue và cơ chế đồng bộ trước khi tuyên bố rollback an toàn.

### 4.5. versionName và nhãn release không phải bản ghi bất biến

`versionName = "2.4.0"` có thể được đặt ở hai build khác nhau nhưng **không đảm bảo chúng có cùng code**. Khi xử lý sự cố nên ghi cả:

```text
applicationId = dev.notepocket.app
versionCode   = 140
versionName   = 2.4.0
Git commit    = <full SHA>
AAB SHA-256   = <64 hex digest>
upload cert   = <64 hex digest>
CI run ID     = <identifier>
```

Không dựa vào mỗi `versionName` để đối chiếu crash report, migration hoặc artifact đã tải lên.

## 5. Tạo release AAB đúng biến thể và giữ bí mật ký

### 5.1. Không nhầm Generate Bundle với Generate Signed Bundle

Trong Android Studio:

- **Build → Generate Bundle(s) / APK(s)** có thể tạo release AAB **chưa ký**, tùy cấu hình signing của variant.
- **Build → Generate Signed Bundle / APK** hướng dẫn chọn đúng keystore, alias, release variant và ký.
- Trong Gradle, `:app:bundleProductionRelease` tạo bundle cho variant production/release (nếu dự án có flavor tương ứng). Bundle được ký trong build khi variant **có signingConfig hợp lệ**; nếu không, artifact có thể unsigned.

Do đó không kết luận chỉ từ việc `bundleProductionRelease` trả exit code 0 rằng AAB đã có signer đúng. **Luôn chạy `jarsigner -verify` và so signer SHA-256 của AAB thực.** [Nguồn: Build your app for release](https://developer.android.com/build/build-for-release).

### 5.2. Gradle signingConfig mẫu không hardcode secret

Đoạn minh họa Kotlin DSL dưới đây dùng **biến môi trường từ job được bảo vệ**, và **chỉ định một signingConfig cho production release** khi đã cung cấp đủ thông tin. Với app có staging/production, nhóm phải cấu hình variant đúng; các tên env ở đây là ví dụ, **không phải credentials thực**.

```kotlin
// app/build.gradle.kts — đoạn minh họa chính sách signing
// Không đặt private keystore/password trong repository.

val uploadKeystorePath =
    providers.environmentVariable("NP_UPLOAD_KEYSTORE").orNull
val uploadStorePassword =
    providers.environmentVariable("NP_UPLOAD_STORE_PASSWORD").orNull
val uploadKeyAlias =
    providers.environmentVariable("NP_UPLOAD_KEY_ALIAS").orNull
val uploadKeyPassword =
    providers.environmentVariable("NP_UPLOAD_KEY_PASSWORD").orNull

val hasUploadSecrets = listOf(
    uploadKeystorePath,
    uploadStorePassword,
    uploadKeyAlias,
    uploadKeyPassword
).all { !it.isNullOrBlank() }

android {
    signingConfigs {
        if (hasUploadSecrets) {
            create("uploadRelease") {
                storeFile = file(requireNotNull(uploadKeystorePath))
                storePassword = requireNotNull(uploadStorePassword)
                keyAlias = requireNotNull(uploadKeyAlias)
                keyPassword = requireNotNull(uploadKeyPassword)
            }
        }
    }

    buildTypes {
        getByName("release") {
            isDebuggable = false
            if (hasUploadSecrets) {
                signingConfig =
                    signingConfigs.getByName("uploadRelease")
            }
        }
    }
}
```

**Đọc ví dụ đúng phạm vi:** Nếu thiếu secret, đoạn này có thể tạo **unsigned release bundle** (để build/debug logic), nên một job **upload bắt buộc phải kiểm tra đầy đủ bốn env và chữ ký artifact** trước khi cho qua gate. Trong hệ thống production nên cấu hình tách job release, báo lỗi sớm khi thiếu secret; tuyệt đối không âm thầm “fallback” sang debug signing key để upload.

Với flavors phức tạp, signing config có thể nằm ở build type/flavor hoặc variant API; tên cuối cùng vẫn phải được audit trên artifact. Điều quan trọng là **không commit keystore, password, private key**, không ghi secret ra CI log.

### 5.3. Lệnh build chính xác

```bash
# Linux/macOS, từ root repository đã tin cậy.
./gradlew --version
./gradlew --no-daemon \
  :app:lintProductionRelease \
  :app:testProductionReleaseUnitTest \
  :app:bundleProductionRelease

# Đường dẫn là ví dụ; xác minh output thực.
AAB="app/build/outputs/bundle/productionRelease/app-production-release.aab"
test -s "$AAB"
sha256sum "$AAB"
```

`lintProductionRelease` và `testProductionReleaseUnitTest` là tên task minh họa cho variant `productionRelease`; nếu dự án không có flavor đó, dùng các task `lintRelease`, `testReleaseUnitTest`, `bundleRelease` tương ứng. Cần đảm bảo dependencies/plugins/AGP phù hợp, Gradle Wrapper đã kiểm và runner đúng SDK/JDK.

Với **Windows PowerShell**, dùng `.\gradlew.bat`, `Get-FileHash` và cách nối lệnh PowerShell riêng; không copy bash `test -s`/`sha256sum` và mong nó hoạt động trên PowerShell.

### 5.4. Không sửa nội dung sau khi đã ký

Một AAB đã được ký mà bị chỉnh `base/manifest`, DEX, resources hoặc thay đổi ZIP entries **sau khi ký** sẽ không còn chữ ký JAR hợp lệ. Tương tự, với APK đã ký bằng `apksigner`, các thay đổi nội dung/zip alignment sau ký có thể làm hỏng chữ ký; `zipalign` nếu áp thủ công cần chạy **trước `apksigner sign`**.

Nếu cần đổi versionCode, versionName, applicationId hay resources, hãy **đổi build config/source rồi rebuild + ký lại + verify**, không mở ZIP bằng script và thay field manifest trong artifact đã ký.

## 6. Kiểm tra applicationId và version thực trong AAB bằng bundletool

`bundletool` có khả năng đọc manifest/resources của Android App Bundle. Công cụ cần được tải từ **nguồn chính thức** và pin/checksum trong CI; nó **không tự có trong PATH** chỉ vì đã cài Android SDK command-line tools.

### 6.1. Chuẩn bị tool có nguồn gốc rõ

```bash
# Đặt đường dẫn JAR bundletool đã được nhóm
# tải và xác minh SHA-256 từ official release.
BUNDLETOOL_JAR="/opt/android-tools/bundletool-all-<pinned>.jar"

AAB="app/build/outputs/bundle/productionRelease/app-production-release.aab"
test -s "$AAB"
test -f "$BUNDLETOOL_JAR"
java -jar "$BUNDLETOOL_JAR" version
```

`<pinned>` là placeholder phiên bản thật của release bundletool, không dùng trực tiếp. Trong CI hãy pin phiên bản, download từ GitHub chính chủ `google/bundletool` hoặc nguồn do tổ chức phê duyệt, kiểm chứng file hash trước khi chạy JAR. Không tải JAR từ một URL không tin cậy rồi thực thi ngay trong runner có signing secrets.

### 6.2. In manifest base của AAB

```bash
java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" \
  --module=base
```

Phần gốc có thể chứa:

```xml
<manifest
    package="dev.notepocket.app"
    android:versionCode="140"
    android:versionName="2.4.0"
    ... >
    ...
</manifest>
```

Đây là **ví dụ nội dung**. Cấu trúc namespace, resource hoặc thuộc tính được công cụ in ra có thể thay theo phiên bản, nhưng `bundletool dump manifest` là cách trực tiếp xem metadata trong AAB thay vì đọc Gradle config.

### 6.3. Truy vấn ba thuộc tính chính qua XPath

```bash
# Giá trị package/applicationId:
java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" \
  --xpath=/manifest/@package

# Android versionCode:
java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" \
  --xpath=/manifest/@android:versionCode

# Android versionName:
java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" \
  --xpath=/manifest/@android:versionName
```

Ví dụ output khi dùng đúng release artifact:

```text
dev.notepocket.app
140
2.4.0
```

Đây là ba **lệnh riêng**, không phải một output chứa ba dòng nếu chạy một lần. Bản `bundletool` mới có thể hỗ trợ syntax XPath khác nếu namespaces thay đổi; hãy kiểm tra `bundletool dump manifest --help` của phiên bản đã pin. Mã nguồn lệnh chính thức có ví dụ `--xpath=/manifest/@versionCode`; các môi trường thường dùng `@android:versionCode` theo biểu diễn namespace, cần kiểm tra output thực. [Nguồn: bundletool](https://developer.android.com/tools/bundletool).

### 6.4. Đọc cả targetSdk, debuggable, testOnly khi audit

Một gate tối thiểu phải xác minh ba trường chính; nhưng với bản sản xuất nên xem thêm:

- `android:debuggable` **không bật** trong output release.
- `android:testOnly` **không bật**.
- `minSdkVersion`/`targetSdkVersion` phù hợp thiết kế và yêu cầu Play hiện hành.
- Các permissions, backup/data extraction, network security config đúng mục tiêu release.
- App links, providers/authorities dựa vào đúng applicationId, không sót suffix `.staging`.

Để xem nhiều thông tin, dump manifest đầy đủ thay vì cố đoán XPath khi thuộc tính không có/được merge khác. Nếu `debuggable` hoặc `testOnly` không xuất hiện, đó thường là mặc định không bật; cần biết semantics của manifest/AGP phiên bản đang dùng.

### 6.5. Android Studio APK Analyzer cũng hữu ích

Khi cần kiểm tra thủ công, **Build → Analyze APK** (hoặc mở file APK/AAB bằng APK Analyzer trong Android Studio) cho phép xem manifest, resources, DEX, size và những thông tin khả dụng. Nhưng với CI cần quyết định tự động, **`bundletool` + kiểm tra signer** vẫn cần vì mắt người dễ bỏ sót và kết quả Analyzer không tự gắn vào gate.

## 7. Xác minh chữ ký AAB: jarsigner và certificate fingerprint

**AAB dùng cơ chế ký JAR**, vì vậy cần `jarsigner` và `keytool` của JDK, **không dùng `apksigner` để ký AAB**. Android Developers xác nhận: bundle có thể được ký riêng bằng `jarsigner`, còn `apksigner` dành cho APK. [Nguồn: Build from command line](https://developer.android.com/build/building-cmdline).

### 7.1. Kiểm tra AAB có chữ ký hợp lệ

```bash
AAB="app/build/outputs/bundle/productionRelease/app-production-release.aab"

# JDK jarsigner verify bundle:
jarsigner -verify -verbose -certs "$AAB"
```

Tìm kết quả **`jar verified.`** cùng thông tin các signed entries/certificates. **Chú ý:** những JDK phiên bản khác nhau có thể báo cảnh báo về chứng chỉ tự ký, chain, timestamp hoặc digest thuật toán. Một số output `jar is unsigned`/**không có signer** cần bị **từ chối** ngay cả khi lệnh chỉ in cảnh báo, vì thế gate nên kiểm cả thông điệp/certificate, không chỉ exit code.

Không mặc định cảnh báo “self-signed certificate” nghĩa Android release không hợp lệ: keystore Android dùng keypair/certificate tự ký là tình huống phổ biến. Nhưng nếu có lỗi chứng chỉ hết hạn, thuật toán yếu, timestamp sai hoặc cảnh báo bảo mật khác, phải review theo chính sách ký và điều kiện Play hiện hành; không tắt toàn bộ kiểm tra bằng cách bỏ `-verify`.

**Ghi chú bảo mật:** ký AAB rồi sửa ZIP sau đó có thể làm hỏng signature hoặc khiến vùng dữ liệu không được ký; vì vậy **verify trên đúng file cuối cùng** sau mọi thao tác build/copy, không chỉ trên file trung gian.

### 7.2. In certificate của AAB bằng keytool

```bash
# In public certificate của JAR signer, không cần
# private keystore/password của đội phát hành.
keytool -printcert -jarfile "$AAB"
```

Ví dụ trường thường gặp:

```text
Signer #1:

Owner: CN=NotePocket Upload, O=Example Team, ...
Issuer: CN=NotePocket Upload, O=Example Team, ...
Serial number: ...
Valid from: ... until: ...
Certificate fingerprints:
         SHA1: ...
         SHA256: AA:11:BB:...  # minh họa rút gọn
Signature algorithm name: SHA256withRSA
```

- Đọc **SHA256 certificate fingerprint** với **64 ký tự hex sau khi bỏ dấu hai chấm**.
- Đối chiếu với **Upload key certificate → SHA-256** của đúng NotePocket app trong **Play Console → App integrity / App signing** (tên mục có thể thay đổi).
- Đừng so với `App signing key certificate` khi audit **AAB đang upload**, trừ khi app có cấu hình upload cùng key với app signing và biết chắc policy.
- `Owner/Issuer` hoặc alias giống tên team không đủ: tên tự khai có thể trùng; **phải so fingerprint đầy đủ**.
- Đừng nhầm **SHA-256 của file AAB** (định danh bytes artifact) với **SHA-256 của certificate** (định danh public signer). Chúng có cấu trúc và ý nghĩa khác nhau.

### 7.3. Đối chiếu upload key trên máy ký (điều tra có kiểm soát)

Khi kiểm tra trong runner có quyền ký, có thể xem thông tin public của key trong keystore:

```bash
# Chỉ chạy trong môi trường release bảo vệ secret.
# keytool có thể yêu cầu password qua prompt.
keytool -list -v \
  -keystore "/secure/keys/notepocket-upload.jks" \
  -alias "notepocket-upload"
```

Kết quả SHA-256 của certificate tại alias phải trùng signer của **AAB thực**, và trùng **upload certificate của Play**. Nếu keystore chứa nhiều aliases, việc chọn nhầm alias có thể tạo AAB có chữ ký hợp lệ về mật mã nhưng bị Play từ chối vì **không phải certificate đã đăng ký**.

**Không** ghi `-storepass MẬT_KHẨU`, `-keypass MẬT_KHẨU` trong ví dụ công khai, process arguments, shell history, Gradle logs hoặc issue tracker. Dùng secret store, prompt/secure credential mechanism thích hợp và không xuất private key vào build artifact.

### 7.4. Chỉ một fingerprint đúng chưa đủ nếu có nhiều signers

Ví dụ tiêu chuẩn giả định AAB chỉ có một JAR signer. Nếu bundle ký bằng nhiều người ký, gate phải liệt kê **toàn bộ signer certificates**, đảm bảo chính sách Play của app cho phép và không tự chọn một SHA hợp lệ rồi bỏ qua signer khác không mong đợi. Cách an toàn là giới hạn expected signer set theo release plan, thay vì `head -n 1` không hiểu cấu trúc.

### 7.5. Tại sao signingReport không thay verification artifact?

```bash
./gradlew :app:signingReport
```

Task `signingReport` giúp nhìn **cấu hình ký của variants**: store path/alias/certificate fingerprints tùy khả năng plugin. Nó là bước chẩn đoán **trước build**, không chứng minh AAB tại đường dẫn CI sẽ upload có đúng package/signature. Sau khi chọn artifact, vẫn cần:

1. `bundletool dump manifest` từ **AAB thực**.
2. `jarsigner -verify` trên **AAB thực**.
3. `keytool -printcert -jarfile` từ **AAB thực**.
4. So fingerprint với **Play Console** và kiểm tra file hash để upload chính file đó.

## 8. APK cần bộ công cụ khác: aapt và apksigner

Đôi khi NotePocket phân phối APK trên một kênh ngoài Play, cần thử direct install hoặc kiểm tra APK do Play tạo. **Không đem cú pháp kiểm AAB áp trực tiếp lên APK**.

### 8.1. Metadata APK bằng aapt

```bash
# Ví dụ APK release cục bộ:
APK="app/build/outputs/apk/production/release/app-production-release.apk"

# aapt của SDK Build Tools có trong PATH của ví dụ:
aapt dump badging "$APK"
```

Ví dụ output rút gọn:

```text
package: name='dev.notepocket.app' versionCode='140' versionName='2.4.0'
sdkVersion:'26'
targetSdkVersion:'35'
application-label:'NotePocket'
...
```

`aapt` không có trong PATH nếu chưa cấu hình Android SDK Build Tools. Trên runner có thể gọi đường dẫn `"$ANDROID_HOME/build-tools/<version>/aapt"`. Với nhiều APK splits/flavors, **kiểm từng file cần cài/phân phối**, không coi metadata của một split là đại diện cho toàn bộ hệ thống phát hành.

### 8.2. APK signature bằng apksigner

```bash
APK="app/build/outputs/apk/production/release/app-production-release.apk"
APKSIGNER="$ANDROID_HOME/build-tools/35.0.0/apksigner"

test -s "$APK"
test -x "$APKSIGNER"

"$APKSIGNER" verify --verbose --print-certs "$APK"
```

**Lưu ý về version Build Tools trong lệnh:** `35.0.0` ở đường dẫn là **ví dụ môi trường đã cài Build Tools 35** cho release audit. Nếu dự án/runner dùng bản khác tương thích, **dùng đúng bản `apksigner` đã cài**, không sao chép path và bỏ qua lỗi `No such file or directory`.

Ví dụ các dòng output cần xem:

```text
Verifies
Verified using v1 scheme (JAR signing): ...
Verified using v2 scheme (APK Signature Scheme v2): ...
Verified using v3 scheme (APK Signature Scheme v3): ...
Signer #1 certificate SHA-256 digest: ...
```

Thực tế các scheme được dùng phụ thuộc `minSdk`, AGP, signingConfig và công cụ; không bắt buộc v1/v2/v3/v4 đều là `true` cho mọi APK. `apksigner verify` đánh giá signature có thể được Android xác thực trên các API hỗ trợ theo manifest và options; đọc **exit code + signer digest + cảnh báo**. [Nguồn: apksigner](https://developer.android.com/tools/apksigner).

- Với **APK do Google Play phân phối**, signer nên khớp **app signing certificate** của app theo hệ thống khóa/rotation đang áp dụng.
- Với **APK cục bộ ký bằng upload key**, signer có thể là **upload certificate**, vì vậy chưa chắc cài đè được APK đã cài từ Play.
- Với **APK debug**, signer có thể là **Android debug certificate** tự sinh; đây không phải bằng chứng release upload hợp lệ.
- Với **AAB**, `apksigner verify app.aab` **sai định dạng/mục đích**; kiểm bằng `jarsigner`.

### 8.3. Signing lineage và Android key rotation

Android hỗ trợ các cơ chế **APK Signature Scheme v3/v3.1** và **signing certificate lineage** cho một số trường hợp rotate key. Khi app đã nâng app signing key qua Play, dấu certificate của APK phân phối có thể khác theo **phiên bản Android hoặc chiến lược Play**. Đừng chỉ hardcode một dấu SHA-256 app signing cho mọi APK/Android API rồi kết luận Play sai.

Trong một luồng phát hành **AAB upload key** đơn giản, so **upload certificate của AAB** vẫn là gate đầu vào quan trọng. Để xác minh APK trên thiết bị sau Play key upgrade, cần kiểm tra chính sách key upgrade, lineage và release artifacts theo target Android version. Đây là chủ đề khác với việc đổi upload key.

### 8.4. Chữ ký đúng nhưng package sai vẫn là sai release

Ví dụ một APK signed đúng upload key nhưng package là `dev.notepocket.app.staging`. `apksigner verify` sẽ PASS vì signature hợp lệ, nhưng **không** trở thành update của app `dev.notepocket.app`. Cần check **cả package và certificate**, không dùng một bước thay cho bước khác.

### 8.5. Kiểm tra cài update: thử nghiệm không gây mất dữ liệu

Một integration test hữu ích:

1. Tạo tài khoản test và ghi chú giả trên phiên bản production/track test.
2. Cài phiên bản **Play-signed** cũ, tạo dữ liệu local Room/outbox cần giữ.
3. Cập nhật bằng **track Play hợp lệ** lên version mới có certificate compatibility.
4. Xác nhận note/Room migration/WorkManager state vẫn đúng, không phát sinh lỗi cài đặt hoặc mất dữ liệu.
5. Nếu update fail, chẩn đoán package, certificate, versionCode, minSdk/targetSdk và Play delivery, **không tự xóa app để “sửa”**.

APK install success không chứng minh AAB upload đúng Play certificate; AAB upload accepted cũng không chứng minh room migration trên mọi thiết bị.

## 9. Tự động hóa pre-upload gate: kiểm metadata và signer trực tiếp từ AAB

Một release gate thực sự phải **fail closed**: nếu thiếu artifact, có nhiều file không biết chọn cái nào, sai version/package/certificate, thiếu tool hay không có approved version history thì **exit khác 0**, không upload.

### 9.1. Inputs tối thiểu do release plan/Play Console xác nhận

Giả định job protected có các biến **không chứa private key**:

```text
NP_EXPECTED_PACKAGE=dev.notepocket.app
NP_EXPECTED_VERSION_CODE=140
NP_EXPECTED_VERSION_NAME=2.4.0
NP_MAX_USED_VERSION_CODE=139
NP_EXPECTED_UPLOAD_CERT_SHA256=<64-hex SHA-256 ở Play Console>
BUNDLETOOL_JAR=/opt/android-tools/bundletool-all-<pinned>.jar
```

- `NP_EXPECTED_PACKAGE` lấy từ **đúng listing** trên Play Console, không chỉ từ build config.
- `NP_MAX_USED_VERSION_CODE` là mã đã dùng **cao nhất theo lịch sử artifact relevant của app** trong ví dụ app AAB đơn giản; release manager/automation có quyền đọc Play Console phải kiểm tra giá trị này sát thời điểm upload.
- `NP_EXPECTED_VERSION_CODE`/`NAME` lấy từ **release plan đã phê duyệt**, không tự điều chỉnh để vừa với AAB bị build nhầm.
- SHA-256 lấy từ **Upload key certificate** của app, **không** từ App signing key certificate.
- `BUNDLETOOL_JAR` trỏ tới JAR được tải/xác minh checksum trong runner hoặc image tin cậy.

Với app có nhiều artifacts/track phân phối phức tạp, phải mở rộng version policy; điều kiện `candidate > max-used` dưới đây là quy tắc **thận trọng cho một AAB production kế tiếp**, không là mô hình đầy đủ cho mọi multi-APK hoặc track promotion.

### 9.2. Script Bash minh họa — kiểm tất cả điều kiện then chốt

Đây là **nội dung tham khảo** cho tệp giả định `ci/verify-release-aab.sh`; bài này **không tạo file đó**. Khi đưa vào repository thật, yêu cầu Linux/Bash, JDK có `jarsigner`/`keytool`, `bundletool` và đường dẫn output phù hợp dự án.

```bash
#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

fail() {
  printf 'RELEASE_GATE_FAILED: %s\n' "$1" >&2
  exit 1
}

required_env() {
  local name="$1"
  [[ -n "${!name:-}" ]] ||
    fail "Missing required setting: $name"
}

for name in \
  NP_EXPECTED_PACKAGE \
  NP_EXPECTED_VERSION_CODE \
  NP_EXPECTED_VERSION_NAME \
  NP_MAX_USED_VERSION_CODE \
  NP_EXPECTED_UPLOAD_CERT_SHA256 \
  BUNDLETOOL_JAR
do
  required_env "$name"
done

command -v java >/dev/null || fail "Missing Java"
command -v jarsigner >/dev/null || fail "Missing jarsigner"
command -v keytool >/dev/null || fail "Missing keytool"
command -v sha256sum >/dev/null || fail "Missing sha256sum"
[[ -f "$BUNDLETOOL_JAR" ]] ||
  fail "bundletool JAR is not provisioned"

# Chỉ chọn một release bundle production.
shopt -s nullglob
artifacts=(
  app/build/outputs/bundle/productionRelease/*.aab
)
[[ ${#artifacts[@]} -eq 1 ]] ||
  fail "Expected exactly one production release AAB"
AAB="${artifacts[0]}"
[[ -s "$AAB" ]] || fail "AAB empty or not found"

read_manifest_value() {
  local xpath="$1"
  java -jar "$BUNDLETOOL_JAR" dump manifest \
    --bundle="$AAB" \
    --module=base \
    "--xpath=$xpath"
}

package="$(read_manifest_value '/manifest/@package')"
code="$(read_manifest_value '/manifest/@android:versionCode')"
name="$(read_manifest_value '/manifest/@android:versionName')"

[[ "$package" == "$NP_EXPECTED_PACKAGE" ]] ||
  fail "applicationId differs from approved Play listing"

[[ "$code" =~ ^[1-9][0-9]*$ ]] ||
  fail "Artifact versionCode is not a positive integer"
[[ "$NP_EXPECTED_VERSION_CODE" =~ ^[1-9][0-9]*$ ]] ||
  fail "Approved versionCode must be positive integer"
[[ "$NP_MAX_USED_VERSION_CODE" =~ ^[0-9]+$ ]] ||
  fail "Max used versionCode is not a nonnegative integer"

[[ "$code" == "$NP_EXPECTED_VERSION_CODE" ]] ||
  fail "Artifact versionCode differs from release plan"
(( code > NP_MAX_USED_VERSION_CODE )) ||
  fail "Version code not higher than last used code"
(( code <= 2100000000 )) ||
  fail "Version code exceeds Play maximum"

[[ "$name" == "$NP_EXPECTED_VERSION_NAME" ]] ||
  fail "Artifact versionName differs from release plan"

# Kiểm chữ ký JAR trên CHÍNH AAB.
if ! jar_report="$(
  jarsigner -verify -verbose -certs "$AAB" 2>&1
)"; then
  fail "AAB JAR signature verification error"
fi
grep -q 'jar verified\.' <<< "$jar_report" ||
  fail "AAB is unsigned or not verified"

# Đọc public cert của AAB signer.
if ! cert_report="$(keytool -printcert -jarfile "$AAB")"; then
  fail "Cannot extract AAB signer certificate"
fi

# Ví dụ chỉ chấp nhận một signer; hỗ trợ nhiều
# signer cần parser/policy riêng.
mapfile -t cert_shas < <(
  printf '%s\n' "$cert_report" |
  sed -nE \
    's/^[[:space:]]*SHA256:[[:space:]]*([0-9A-Fa-f:]+)[[:space:]]*$/\1/p'
)
[[ ${#cert_shas[@]} -eq 1 ]] ||
  fail "Expected exactly one cert SHA-256 fingerprint"

normalize_sha() {
  tr -d '[:space:]:' |
  tr '[:lower:]' '[:upper:]'
}
actual_sha="$(
  printf '%s' "${cert_shas[0]}" | normalize_sha
)"
expected_sha="$(
  printf '%s' "$NP_EXPECTED_UPLOAD_CERT_SHA256" |
    normalize_sha
)"
[[ "$expected_sha" =~ ^[0-9A-F]{64}$ ]] ||
  fail "Expected upload certificate SHA-256 invalid"
[[ "$actual_sha" == "$expected_sha" ]] ||
  fail "AAB signer differs from Play upload certificate"

printf 'RELEASE_GATE_PASS package=%s code=%s name=%s\n' \
  "$package" "$code" "$name"
printf 'UPLOAD_CERT_SHA256=%s\n' "$actual_sha"
sha256sum "$AAB"
```

**Giải thích các điểm quan trọng:**

- `shopt -s nullglob` và đếm đúng **một AAB** tránh chọn ngẫu nhiên file cũ từ folder build.
- `read_manifest_value` đọc metadata từ **AAB cuối cùng**, không đoán từ Gradle DSL/filename.
- `versionCode` vừa phải **bằng mã approved** vừa **lớn hơn mã đã dùng** và không vượt tối đa Play trong kịch bản đã định.
- `jarsigner -verify` cần xác minh **có chữ ký thật**; script kiểm thông điệp `jar verified.`. Không dùng mỗi exit code nếu tool có thể coi unsigned JAR là một trường hợp chỉ cảnh báo.
- `keytool -printcert -jarfile` chỉ đọc certificate public; không cần private keystore trong bước audit.
- Fingerprint được **chuẩn hóa** bỏ dấu hai chấm/space và không phân biệt chữ hoa; sau đó yêu cầu **đủ 64 ký tự hex**.
- Bài dùng parser text của JDK với `LC_ALL=C`. Khi JDK thay format/locale hoặc nhiều signer, parser có thể **fail closed**, không mở cổng cho release. Hãy cập nhật parser có test trước, không xóa bước kiểm.
- Script in **certificate fingerprint và artifact SHA-256**, không in secret. Certificate public vẫn phải được so với nguồn đã phê duyệt, không tin một biến env bị PR tùy tiện thay.

**Giới hạn của script minh họa:** Chưa gọi Google Play Developer Publishing API để truy vấn lịch sử artifacts thực; `NP_MAX_USED_VERSION_CODE` phải do quy trình release cung cấp và xác minh trước upload. Chưa kiểm `targetSdk`, policy, ứng dụng chứa native 64-bit, SDK Data safety, debug/testOnly flags bằng parser chuẩn hóa hoặc signing lineage phức tạp. Đây là **gate cốt lõi**, không thay đầy đủ release review.

### 9.3. Vì sao release gate cần biết mã Play Console ngay trước upload?

Hai nhánh `release/2.4` và `hotfix/2.3` có thể cùng xây AAB `versionCode=140` trong thời gian sát nhau. Nếu cả hai chỉ so mã với file ở Git là 139, cả hai đều vượt cổng **local**; nhưng nhánh được upload sau bị Play từ chối vì mã đã được dùng.

Để phòng race:

1. Một **release coordinator** hoặc job có lock/serial concurrency cấp mã đã phê duyệt.
2. Trước khi upload, tra lại **lịch sử versionCode trên Play** theo app/track/artifact, hoặc dùng hệ thống release ledger đã đồng bộ chính xác với Play.
3. Nếu một upload khác đã chiếm mã, tạo **build mới** với mã kế tiếp, ký và audit lại, không sửa trực tiếp manifest AAB đã ký.
4. Không cho hai job có quyền release sử dụng cùng một versionCode mà không có cơ chế điều phối.

### 9.4. Bổ sung gate cho debug/testOnly/target SDK

Một job sản xuất còn nên dump manifest đầy đủ bằng `bundletool` rồi kiểm:

```bash
java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" --module=base

# Các giá trị cần kiểm trong manifest:
#   applicationId/package
#   android:versionCode / versionName
#   uses-sdk / targetSdkVersion / minSdkVersion
#   android:debuggable / android:testOnly
#   permissions, exported components, providers
```

**Không** bỏ qua `targetSdk` chỉ vì app có thể cài được trên thiết bị test. Google Play có yêu cầu target API theo ngày/năm phát hành riêng; đọc **policy hiện hành** thay vì hardcode con số từ bài học. Tương tự, R8/ProGuard, backup rules và exported components phải được kiểm tra theo bản build release, không chỉ debug.

### 9.5. Kiểm tra đúng file trước và sau khi copy/upload

```bash
# Ví dụ chọn và duy trì một artifact đã kiểm.
sha256sum "$AAB" > /tmp/notepocket-release.aab.sha256

# Nếu copy sang thư mục phát hành:
install -m 0644 "$AAB" "/secure-release/staging/app.aab"

# So hash của bản copy với hash gốc:
test "$(
  sha256sum "$AAB" | awk '{print $1}'
)" = "$(
  sha256sum /secure-release/staging/app.aab |
  awk '{print $1}'
)"
```

Ở đây `/tmp` và `/secure-release/staging` là **đường dẫn ví dụ**, không phải lời khuyên lưu keystore/secret ở đó. Nếu hệ thống đã có artifact store immutable, nên gắn ID/digest và upload trực tiếp **chính artifact đã được audit**. Tránh build lại cùng tên file sau khi gate PASS rồi upload file mới chưa được kiểm.

## 10. Ghép release gate vào CI bảo vệ khóa ký

Một release pipeline đủ tin cậy nên **tách job kiểm PR** khỏi **job tạo artifact production**. PR từ fork/untrusted branch không được đọc production keystore hoặc Google Play upload credentials. Chỉ branch/tag đã review và người có quyền mới được kích hoạt job release.

### 10.1. Hai tầng CI khác quyền hạn

| Tầng | Được phép | Không nên được phép |
| --- | --- | --- |
| **Pull request** | Lint, unit test, Compose tests trên fake, `assembleDebug`, kiểm versioning policy tĩnh, không cần signing secret. | Đọc production upload keystore, Play Publishing API key, ghi release track. |
| **Protected release** | Checkout commit đã duyệt, build release variant, inject upload key từ secret manager, kiểm AAB signer/package/version, xuất artifact SHA, mở approval/upload. | Tự sửa `versionCode` ngầm; lấy token của PR fork; bỏ gate khi mismatch. |

Một app có backend sync như NotePocket còn cần kiểm tra **release notes/Room migrations/WorkManager worker compatibility** để nâng app mà không mất dữ liệu. Những kiểm thử đó bổ sung cho ba gate chữ ký/package/version, không thay thế chúng.

### 10.2. Workflow GitHub Actions mẫu — chỉ tạo và audit artifact

Dưới đây là **khung YAML giáo dục**, giả sử repository đã có script `ci/verify-release-aab.sh` từ mục 9.2 và bundletool JAR **đã được cấp từ nguồn tin cậy** ở đường dẫn được cấu hình. Bài này không tạo workflow, không yêu cầu user cài plugin và không triển khai release thật.

```yaml
# .github/workflows/release-audit.yml (mẫu)
name: Audit Android release bundle

on:
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: notepocket-production-release
  cancel-in-progress: false

jobs:
  audit:
    runs-on: ubuntu-24.04
    environment: production-release
    timeout-minutes: 45

    env:
      NP_EXPECTED_PACKAGE: dev.notepocket.app
      NP_EXPECTED_VERSION_CODE: '140'
      NP_EXPECTED_VERSION_NAME: '2.4.0'
      NP_MAX_USED_VERSION_CODE: '139'

      # SHA-256 certificate public, lấy từ Play Console.
      NP_EXPECTED_UPLOAD_CERT_SHA256: ${{ vars.PLAY_UPLOAD_CERT_SHA256 }}

      # Chỉ protected environment cấp các secrets này.
      NP_UPLOAD_KEYSTORE_BASE64: ${{ secrets.NP_UPLOAD_KEYSTORE_BASE64 }}
      NP_UPLOAD_STORE_PASSWORD: ${{ secrets.NP_UPLOAD_STORE_PASSWORD }}
      NP_UPLOAD_KEY_ALIAS: ${{ secrets.NP_UPLOAD_KEY_ALIAS }}
      NP_UPLOAD_KEY_PASSWORD: ${{ secrets.NP_UPLOAD_KEY_PASSWORD }}

      # File JAR này phải được CI provision và verify trước.
      BUNDLETOOL_JAR: /opt/android-tools/bundletool-all-pinned.jar

    steps:
      - name: Checkout approved source
        uses: actions/checkout@v7

      - name: Set up Java
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - name: Set up Android SDK
        uses: android-actions/setup-android@v4

      - name: Install Android SDK packages
        shell: bash
        run: |
          set -euo pipefail
          sdkmanager --install \
            "platforms;android-35" \
            "build-tools;35.0.0"

      - name: Set up Gradle and verify Wrapper
        uses: gradle/actions/setup-gradle@v6

      - name: Prepare upload keystore securely
        shell: bash
        run: |
          set -euo pipefail
          test -n "$NP_UPLOAD_KEYSTORE_BASE64"
          test -n "$NP_UPLOAD_STORE_PASSWORD"
          test -n "$NP_UPLOAD_KEY_ALIAS"
          test -n "$NP_UPLOAD_KEY_PASSWORD"
          umask 077
          printf '%s' "$NP_UPLOAD_KEYSTORE_BASE64" |
            base64 --decode > "$RUNNER_TEMP/upload.jks"
          echo "NP_UPLOAD_KEYSTORE=$RUNNER_TEMP/upload.jks" \
            >> "$GITHUB_ENV"

      - name: Build production AAB
        shell: bash
        run: |
          ./gradlew --no-daemon \
            :app:lintProductionRelease \
            :app:testProductionReleaseUnitTest \
            :app:bundleProductionRelease

      - name: Verify AAB identity, version and signature
        shell: bash
        run: |
          bash ./ci/verify-release-aab.sh

      - name: Upload audited AAB artifact for approval
        uses: actions/upload-artifact@v7
        with:
          name: notepocket-production-release-aab
          path: app/build/outputs/bundle/productionRelease/*.aab
          if-no-files-found: error
          retention-days: 7

      - name: Cleanup temporary signing key
        if: always()
        shell: bash
        run: |
          rm -f "$RUNNER_TEMP/upload.jks"
```

**Các điều kiện để dùng YAML thật:**

- `setup-android` cần cài **Command-line Tools/SDK** tương thích với AGP của repo, đã chấp nhận license theo quy định; ví dụ chỉ nêu packages cần có chứ chưa pin toàn bộ SDK CLI revision.
- `BUNDLETOOL_JAR` trong ví dụ **chưa được provision** bởi các steps này; người triển khai cần thêm một bước bảo đảm JAR tồn tại, kiểm tra SHA-256 và đặt đường dẫn, **trước khi gọi audit**. Vì vậy không tuyên bố YAML copy nguyên sẽ chạy trên runner trống.
- `NP_EXPECTED_VERSION_CODE`/`MAX_USED_VERSION_CODE` đang là **giá trị tình huống học**. Trong sản phẩm thực phải được cấp từ release plan và tra lại Play lịch sử ngay sát upload, không giữ số `139` cố định mãi.
- Base64 của keystore **chỉ là cách vận chuyển bytes, không phải mã hóa bảo mật**. Bảo mật đến từ secret store, protected environment, quyền truy cập và xóa file tạm; không log env hoặc echo chuỗi base64 ra console.
- `rm -f` giúp giảm file tồn tại sau job nhưng **không phải bằng chứng xóa dữ liệu hoàn toàn trên storage snapshot**. Ưu tiên ephemeral runner và quy trình hủy secrets/runner an toàn.
- Các action dùng **major version tags** (ví dụ `@v7`); muốn khóa chính xác mã action, pin full commit SHA đã review, đồng thời cập nhật khi có bản vá.
- Workflow dùng **`workflow_dispatch` + environment** để nhấn mạnh release là hành động có phê duyệt, **không** tự upload Play. Để upload thật, cần thêm một job có **approval, ít quyền, artifact digest và Publishing API/Play Console controls** tương ứng.

### 10.3. Phiên bản JDK/SDK cũng thuộc release input

Nếu CI chạy Gradle bằng JDK sai, Bundletool/Jarsigner chạy không tương thích hoặc AGP khác phiên bản đã review, gate có thể hỏng/có kết quả khác. Vì vậy trước build release, ghi:

```bash
java -version
./gradlew --version
sdkmanager --list_installed
sha256sum gradle/wrapper/gradle-wrapper.jar
grep '^distributionUrl=' \
  gradle/wrapper/gradle-wrapper.properties
```

Dùng **Gradle Wrapper** `./gradlew` thay vì Gradle toàn cục; release pipeline phải dùng cùng commit/toolchain đã kiểm thử. Một AAB signer đúng vẫn có thể chứa lỗi code, target API không hợp lệ hoặc dependencies không như dự kiến.

### 10.4. Không upload lại file bị thay sau gate

Job tạo artifact nên có:

```text
Release approval identity:
  commit=<approved commit SHA>
  applicationId=<from AAB>
  versionCode=<from AAB>
  versionName=<from AAB>
  upload cert SHA-256=<from AAB>
  artifact SHA-256=<hash from final AAB>
  build toolchain=<recorded fingerprint>
  test reports=<artifact links>
  approver=<protected workflow identity>
```

Job upload phải dùng **đúng SHA artifact** đã approve. Một lần build lại sau approval có thể tạo AAB khác vì version/config/signing metadata thay đổi. Nếu thực sự rebuild, cần **re-audit và re-approval** theo release policy.

## 11. Chuẩn bị Play Console: bằng chứng ngoài file build

CI không thể thay toàn bộ xác minh từ **Play Console**. Trước khi upload, release manager cần kiểm tra bối cảnh app và track cụ thể.

### 11.1. App integrity và hai fingerprints

Trong **đúng listing NotePocket**, mở mục App integrity/App signing (vị trí menu UI có thể thay đổi):

1. Ghi **application ID/package name** chính thức của app.
2. Ghi **Upload key certificate SHA-256** đang có hiệu lực.
3. Ghi **App signing key certificate SHA-256** để làm việc với OAuth/Firebase hoặc APK phân phối, **không thay cột upload**.
4. Nếu mới reset upload key, xác nhận trạng thái reset đã **được Google chấp nhận/áp dụng** trước khi gửi file ký bằng key mới.
5. Nếu app đã nâng app signing key, ghi nhận cách ký APK phân phối theo phiên bản Android/track.

Đừng copy SHA từ **một ứng dụng khác trong cùng tài khoản Play** chỉ vì chúng dùng tên “NotePocket” hoặc chung release team.

### 11.2. Lịch sử versionCode và quyền phát hành

Release manager kiểm:

- Mã đã dùng cho **các bản upload** ở internal/closed/open/production hoặc artifact library của app.
- Mã của candidate **chưa từng được dùng**, phù hợp chiến lược versioning/multi-APK (nếu có) và không vượt giới hạn.
- Đúng **release track** và đúng app listing; Play có thể từ chối version không cập nhật được thiết bị đang ở track cao hơn.
- Nếu muốn phát hành **một artifact đã upload ở internal sang production**, xem cơ chế **promote/reuse existing artifact** của Play, không tự giả định phải upload lại cùng bytes và versionCode.
- Không có bản release song song đang chuẩn bị dùng cùng mã.

Một mã `141` lớn hơn mã production `139` **có thể vẫn sai** nếu track internal đã từng dùng `141`. Do đó gate CI cần chính sách kết hợp **approved code và Play history**, không chỉ `versionCode++` cục bộ.

### 11.3. Các điều kiện khác sau khi package/key/version đúng

| Điều kiện | Vì sao cần? | Ví dụ lỗi không giải quyết bằng đổi versionCode |
| --- | --- | --- |
| Target API level theo kỳ Play hiện hành | Chính sách Google Play với app mới/update. | AAB đúng signer nhưng `targetSdk` không đạt. |
| Min SDK, ABI/64-bit/native libraries | Khả năng phân phối và hỗ trợ thiết bị. | NDK chỉ phát hành 32-bit khi cần 64-bit. |
| Manifest permissions/exported components | Security, chức năng và chính sách. | Component nhầm `exported=true`. |
| SDK/Data safety/privacy disclosures | Tính minh bạch dữ liệu thu thập và chia sẻ. | Analytics SDK không khai báo đúng. |
| Version release notes/store listing | Thông tin người dùng và QA. | `versionName=2.4.1` nhưng ghi chú là 2.4.0. |
| Testing track/review/rollout | Kiểm chất lượng và phạm vi tác động. | Release production ngay khi chưa test migration. |
| Room/WorkManager migration | Dữ liệu ghi chú offline và sync. | Nâng app làm mất note hoặc gửi outbox lặp. |
| Play Billing (nếu có) | Quyền lợi người dùng/acknowledge purchases. | Upgrade app khiến entitlement cache sai account. |
| App links/API key certificates | Identity của APK Play-signed ở thiết bị. | Firebase/OAuth cấu hình nhầm **upload** thay vì **app signing** cert. |

**Kết luận:** package đúng, certificate đúng và mã phiên bản hợp lệ là **điều kiện cần**. Play Console và nhóm phát hành còn cần kiểm tra **policy, kỹ thuật, người dùng và khả năng rollout**; một pipeline xanh không bảo đảm “đã có mặt trên Google Play”.

### 11.4. Ngày hết hạn certificate và key inventory

Android Developers nêu yêu cầu certificate dùng ký app cho Google Play phải có **thời hạn kết thúc sau 22/10/2033** theo hướng dẫn hiện hành. Cần kiểm tra certificate validity khi lập key và trước release, nhưng không suy certificate gần hết hạn có thể “đổi key tùy ý” rồi cập nhật app cũ: việc đổi upload key khác việc upgrade app signing key và ảnh hưởng đến khả năng cập nhật.

Duy trì inventory có giới hạn quyền truy cập: người quản lý upload private key, nơi lưu backup, ngày tạo/hết hạn public certificate, quy trình reset và người phê duyệt, **không** ghi private key/password vào inventory công khai. [Nguồn: App signing](https://developer.android.com/studio/publish/app-signing).

## 12. Bảng lỗi thường gặp: chẩn đoán đúng trước khi sửa

| Lỗi/triệu chứng | Nguyên nhân có thể | Hành động đúng |
| --- | --- | --- |
| `The Android App Bundle was not signed` | `bundleRelease` tạo AAB unsigned hoặc signingConfig chưa áp dụng. | Cấu hình release signing, rebuild; kiểm `jarsigner -verify` trên AAB cuối. |
| `The Android App Bundle was signed with the wrong key` | Alias/keystore sai, dùng debug key hoặc upload key cũ đã reset. | So **AAB signer SHA-256** với **Play upload certificate** của app; kiểm alias và quy trình reset. |
| AAB signer SHA khác **App signing certificate** | Có hai key riêng trong Play App Signing. | So với **Upload key certificate**; khác App signing cert có thể hoàn toàn bình thường. |
| `keytool -printcert -jarfile` không tìm được signer | AAB unsigned, file hỏng hoặc lệnh không chạy trên AAB thật. | Kiểm path, `jarsigner -verify`, build/sign lại. |
| `jarsigner -verify` báo unsigned | Gradle build release không có signing config hoặc artifacts bị thay. | Không upload; ký bằng đúng upload key rồi verify lại. |
| `jarsigner -verify` báo warning self-signed | Android signing cert thường tự ký; warning có thể không là lỗi upload. | Phân biệt warning vs verification fail; kiểm validity/algorithm/security policy. |
| AAB đúng JAR signature nhưng Play từ chối | Certificate không phải **đúng upload key đã đăng ký**, package/version/policy sai. | So fingerprint trong Console, manifest, version history và Play validation. |
| `apksigner verify some.aab` lỗi | Dùng công cụ APK cho AAB. | AAB: `jarsigner/keytool`; APK: `apksigner`. |
| `jarsigner -verify app.apk` trả thành công nhưng thiếu APK scheme | JAR verify không kiểm đủ APK signing schemes. | Dùng `apksigner verify --print-certs` trên APK. |
| `package name differs from ...` | Staging suffix, sai flavor, sai listing hoặc manifest override. | Đọc `bundletool dump manifest`; build đúng `productionRelease`. |
| Gradle `applicationId` đúng nhưng AAB sai | Variant/`applicationIdSuffix`/pipeline copy nhầm output. | Đọc artifact thực và kiểm duy nhất một AAB candidate. |
| Tự đổi applicationId để giải quyết wrong key | Tạo một app **mới**, không còn là update NotePocket cũ. | Khôi phục đúng signing config/upload key; không đổi package đã phát hành. |
| `Version code 140 has already been used` | 140 đã upload ở internal/other track. | Reuse existing artifact khi hợp lệ hoặc **build mới code 141**; không tái upload cùng mã. |
| `Version code must be higher` | Version candidate không phù hợp với bản cần cập nhật/track logic. | Tra lịch sử Play và release track, chọn số cập nhật đúng, rebuild. |
| `versionCode > 2100000000` | Vượt giới hạn Google Play. | Thiết kế lại chiến lược mã trước khi chạm ngưỡng, liên hệ Play support nếu kẹt. |
| `versionCode=0` hoặc text không parse | Cấu hình/CI generation sai. | Fail gate; dùng số nguyên dương hợp lệ. |
| `versionName` đúng nhưng `versionCode` trùng | Nhầm display label với mã hệ thống. | Tăng `versionCode` hợp lệ, kiểm lại artifact. |
| APK có `versionCode 141` nhưng AAB `140` | Build artifacts từ hai commits/variants khác nhau. | Chọn đúng target, in metadata/hash của file sẽ upload. |
| Script CI chọn file `*.aab` bằng `head -n1` | Thư mục chứa nhiều output/cũ. | Kiểm có đúng một candidate, chọn path variant xác định. |
| Gate PASS nhưng uploader gửi file mới | Rebuild/copy sau audit không đối chiếu hash. | Gắn artifact immutable digest, so lại ngay trước upload. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | APK cài mới khác package signer với APK đã có. | So **Play app signing cert** của bản cài và local APK; test qua Play track. |
| Cài APK ký upload key không đè APK từ Play | Upload key **khác** app signing key. | Đây có thể là expected; không uninstall dữ liệu thật; dùng Play test track. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | APK có mã thấp hơn bản đang cài (hoặc policy install). | Build bản mới hợp lệ; không dùng flag downgrade để chứng minh Play update. |
| OAuth/Firebase production login lỗi sau Play | Cấu hình SHA của **upload cert** thay vì **Play app signing cert**. | Đăng ký đúng applicationId + app signing cert theo API provider. |
| Upload key bị mất | Không thể ký bằng private upload key hiện hành. | Quy trình **reset upload key** trên Play Console; không tự đổi app signing key. |
| Upload key reset rồi AAB mới vẫn bị từ chối | Play chưa áp dụng certificate mới, dùng nhầm keystore cũ. | Xác nhận trạng thái reset, so fingerprint thực với Console. |
| App signing key upgrade có APK hash/cert khác | Play thay khóa phân phối trên nhóm Android hỗ trợ. | Đọc chính sách upgrade/key lineage, phân biệt upload vs distribution. |
| `applicationIdSuffix = ".debug"` trên release | BuildType hoặc variant cấu hình sai. | Không upload; sửa cấu hình/flavor, rebuild đúng release. |
| `android:testOnly=true` | Artifact từ lệnh Run/variant test-only. | Build release bundle đúng cách; kiểm manifest output. |
| `android:debuggable=true` trong release | Build type/signing config sai hoặc override. | Fail release policy; sửa và rebuild. |
| Play báo target API không đạt | Policy Play đã nâng yêu cầu. | Nâng targetSdk/AGP/SDK theo kế hoạch, test behavior/data. |
| Một bản debug chạy được nhưng release crash | R8/resource shrinker/signing/network config khác nhau. | Test **release variant** và mapping/Room/WorkManager behavior riêng. |
| Java keystore/trust warning trong `jarsigner` | JDK, algorithm/certificate validity hoặc signing không phù hợp. | Xem thông báo cụ thể và policy; không tắt verification đại trà. |
| `keytool` SHA hex khác nhau do chữ hoa/dấu hai chấm | Cùng bytes nhưng khác format hiển thị. | Chuẩn hóa hex, vẫn yêu cầu đúng **64 ký tự SHA-256**. |
| SHA của AAB file khác upload certificate SHA | So nhầm **artifact digest** với **cert fingerprint**. | Tính/ghi hai loại hash ở hai trường khác nhau. |
| Upload xong nhưng chưa xuất hiện trên Store | Processing/review/track/rollout chưa hoàn tất. | Theo dõi Play Console, testing rollout và thời gian xét duyệt. |
| CI PR từ fork không có signing secret | Intentional security boundary. | Chỉ chạy debug/static checks; protected release job mới có secret. |
| Room data mất sau “cài đè để thử” | Gỡ app hoặc đổi package/signing khiến cài như app khác. | Test trên tài khoản/dữ liệu giả và track Play; không uninstall máy dữ liệu thật. |

### 12.1. Trình tự xử lý khi Play báo sai key

```mermaid
flowchart TD
    E["Play rejects: wrong key"] --> A{"AAB có ký hợp lệ?"}
    A -->|Không| A1["Kiểm signingConfig và rebuild"]
    A -->|Có| B["Đọc SHA-256 signer bằng keytool"]
    B --> C["Mở đúng Play app -> Upload key certificate"]
    C --> D{"SHA trùng?"}
    D -->|Có| D1["Kiểm app listing, artifact, reset status, Play processing"]
    D -->|Không| E1{"Upload key reset trước đó?"}
    E1 -->|Có| E2["Kiểm hiệu lực reset và keystore mới"]
    E1 -->|Không| E3["Sửa alias/keystore; không đổi applicationId"]
    E2 --> F["Rebuild, re-audit, upload lại theo phép thử"]
    E3 --> F
```

**Nguyên tắc:** Chữ ký **mật mã hợp lệ** chưa có nghĩa **đúng chứng chỉ mà Play đã đăng ký**; một file ký tốt nhưng sai app/alias vẫn bị từ chối.

### 12.2. Trình tự xử lý khi Play báo code đã dùng

```text
Play rejection: versionCode already used
    ↓
Xác nhận đúng app/package và artifact từ CI
    ↓
Tra lịch sử versionCode trên mọi track liên quan
    ↓
Nếu muốn dùng đúng bản đã upload:
    chọn/promote existing artifact theo Play UI/policy
Nếu là bản build mới:
    cấp versionCode chưa dùng, phù hợp release plan
    sửa build source/config → rebuild → ký → verify
    ↓
Đối chiếu SHA-256 và upload đúng file mới
```

Không sửa trực tiếp `base/manifest/AndroidManifest.xml` bên trong AAB để “tiết kiệm một lượt build”; điều này làm sai signed artifact và mất provenance.

### 12.3. Những sai lầm liên quan offline-first nhưng không nằm trong ba trường chính

Đúng package/key/version là điều kiện để **được nhận diện là update**, nhưng sau update NotePocket vẫn cần:

- **Room migration** không xóa note/outbox của user; schema version/indices đúng.
- **WorkManager** không gửi duplicate operations khi app/process restart, giữ idempotency.
- **ViewModel/Flow** không hiển thị ghi chú tài khoản A cho tài khoản B khi session thay đổi.
- **Compose/UI tests** với release R8/minification và resources shrink nếu cấu hình.
- **Play Billing** (nếu có): quyền Pro đã mua vẫn được xác minh và khôi phục sau update, không lệ thuộc app versionName.

Không dùng một pre-upload gate chữ ký thay cho regression tests dữ liệu.

## 13. Ma trận kiểm thử pre-upload của NotePocket

Bảng dưới giúp nhóm QA/Release Engineering thiết kế kiểm thử gate theo đúng ý nghĩa business:

| ID | Đầu vào/giả lập | Expected của gate |
| --- | --- | --- |
| `R01` | AAB ký đúng upload key, package đúng, code mới. | **PASS pre-upload cốt lõi**, tiếp tục policy/Play review. |
| `R02` | AAB chưa được ký. | **FAIL** trước upload. |
| `R03` | AAB ký bằng debug keystore. | **FAIL fingerprint**. |
| `R04` | AAB ký hợp lệ bằng keystore app khác. | **FAIL fingerprint**. |
| `R05` | Alias khác trong cùng JKS. | **FAIL fingerprint**, không coi cùng file JKS là đủ. |
| `R06` | Fingerprint người audit copy từ **app signing** thay vì upload cert. | Fail/flag sai nguồn; sửa expected source, không xoay key vô cớ. |
| `R07` | Upload key đã reset trên Console, CI còn key cũ. | FAIL; cập nhật protected signing secret sau reset có hiệu lực. |
| `R08` | SHA fingerprint cùng bytes, khác chữ hoa/dấu hai chấm. | PASS sau normalize (đủ 64 hex). |
| `R09` | Expected SHA chỉ 16 hex chars. | **FAIL expected config invalid**. |
| `R10` | AAB có hai signers, gate yêu cầu một. | FAIL theo policy; review signer set. |
| `R11` | Package `dev.notepocket.app`. | PASS package khi đúng listing. |
| `R12` | Package `dev.notepocket.app.staging`. | FAIL package. |
| `R13` | File tên `app-prod.aab` nhưng package staging. | FAIL package theo manifest. |
| `R14` | Namespace `dev.notepocket.core` nhưng applicationId đúng. | **Không phải lỗi**: identity = applicationId. |
| `R15` | Code 140, chưa dùng, max Play=139, plan=140. | PASS version trong case đơn giản. |
| `R16` | Code 140 đã upload internal trước đó. | FAIL khi upload artifact **mới** cùng code. |
| `R17` | Code 139 bằng max-used. | FAIL, không cao hơn. |
| `R18` | Code 0 hoặc âm. | FAIL. |
| `R19` | Code 2.100.000.001. | FAIL vượt giới hạn Play. |
| `R20` | Code 141 nhưng plan ghi 140. | FAIL approved plan mismatch; không tự thay plan. |
| `R21` | Name `2.4.0-staging` trên production. | FAIL versionName plan. |
| `R22` | Name giống bản cũ nhưng code mới. | Vẫn có thể hợp lệ về Play code, nhưng review release naming. |
| `R23` | Code mới đúng nhưng AAB có `testOnly=true`. | FAIL release policy. |
| `R24` | AAB có `debuggable=true`. | FAIL release policy. |
| `R25` | Hai file `*.aab` trong folder candidate. | FAIL ambiguous artifact selection. |
| `R26` | File AAB 0 bytes/không có. | FAIL. |
| `R27` | AAB bị đổi bytes sau khi ký. | FAIL signature/hash/provenance. |
| `R28` | Bundletool JAR không có. | FAIL: không skip metadata gate. |
| `R29` | Java `jarsigner`/`keytool` thiếu trên runner. | FAIL toolchain, không upload. |
| `R30` | CI release job chạy từ PR fork, không có secret. | Không cấp secret; chạy PR checks riêng. |
| `R31` | Play-signed APK khác upload-signed APK certificate. | Có thể **đúng mô hình Play App Signing**. |
| `R32` | Local upload-signed APK không cài đè được Play APK. | Expected khi key khác; dùng Play test track. |
| `R33` | AAB đúng ba trường nhưng target API không đạt. | Pre-upload cốt lõi PASS; **release gate tổng thể FAIL**. |
| `R34` | Code mới nhưng Room migration mất note. | Không đủ điều kiện ship; integration tests FAIL. |
| `R35` | Release artifact digest đổi sau approval. | FAIL artifact identity, phải audit/approve lại. |
| `R36` | Artifact được Play nhận, release chưa rollout. | Không nói “đã phát hành”; theo dõi processing/rollout. |

**Quy tắc khi chạy test:** dùng **fixture/certificate giả hoặc môi trường QA**, không cố ý upload AAB sai vào production track để chứng minh gate. Với lỗi Play-specific cần tích hợp thực, dùng đúng app sandbox/test track và user/permission được phê duyệt.

## 14. Bài thực hành: chọn đúng AAB của NotePocket trước khi upload

**Bối cảnh học:** Nhóm NotePocket chuẩn bị phát hành **3.1.0**. Ứng dụng có mã nguồn Kotlin/Compose, lưu note trong Room, dùng WorkManager để đồng bộ khi offline. Repository có hai flavor `staging` và `production`, build type `debug/release`. Sản phẩm đã dùng **Play App Signing** với **hai certificate khác nhau**: upload key (CI giữ private key) và app signing key (Play dùng ký APK phân phối).

Trong bài, mọi SHA/fingerprint, mã artifact, thời gian, cert và tài khoản là **dữ kiện giả để tính toán**, không phải signing certificate dùng được ngoài đời. Để dễ đọc, hai fingerprints giả được viết đầy đủ 32 bytes dưới dạng 32 cặp hex, ngăn bởi dấu hai chấm.

### 14.1. Dữ liệu cố định — tính đến T0

| Trường | Giá trị |
| --- | --- |
| App listing Google Play | **NotePocket** |
| `applicationId` production | `dev.notepocket.app` |
| Namespace Kotlin | `dev.notepocket.core` |
| Staging flavor suffix | `.staging` |
| Debug suffix | `.debug` |
| Release plan dự kiến | `versionName="3.1.0"`, `versionCode=209` |
| Production code đang phát | **206** |
| Closed testing code đã upload | **207** |
| Internal testing code đã upload | **208** |
| Mã cao nhất đã dùng tại T0 | **208** |
| Giới hạn code Google Play | **2.100.000.000** |
| Release artifact kind | **AAB productionRelease** |
| CI signer count policy | **Đúng một signer** |
| Build/test status | Unit/lint PASS giả định; Play policy/rollout kiểm riêng. |

**Upload certificate U — giả định:**

```text
A1:B2:C3:D4:E5:F6:07:18:29:3A:4B:5C:6D:7E:8F:90:
A1:B2:C3:D4:E5:F6:07:18:29:3A:4B:5C:6D:7E:8F:90
```

**Play app signing certificate S — giả định:**

```text
11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:
11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00
```

Những fingerprints phía trên được xuống dòng **cho dễ đọc**; khi so sánh, ghép hai dòng và bỏ khoảng trắng/dấu hai chấm. Giá trị U ≠ S. App phát hành bằng Play App Signing và Google quản lý app signing key S.

### 14.2. Timeline chính

**T0 — duyệt release plan**

Release manager kiểm Play Console và xác nhận versionCode 208 là mã cao nhất đã dùng. Release plan chốt `3.1.0 / 209` cho AAB mới của listing `dev.notepocket.app`.

**T1 — CI tạo bốn artifacts**

| Artifact | Filename minh họa | Manifest package | Code | Name | Cert dùng ký |
| --- | --- | --- | ---: | --- | --- |
| **A** | `app-production-release.aab` | `dev.notepocket.app` | **209** | `3.1.0` | **U** |
| **B** | `app-staging-release.aab` | `dev.notepocket.app.staging` | **209** | `3.1.0-staging` | **U** |
| **C** | `app-production-release-alt.aab` | `dev.notepocket.app` | **209** | `3.1.0` | **S** |
| **D** | `app-production-release-old.aab` | `dev.notepocket.app` | **208** | `3.1.0` | **U** |

Giả định **cả A/B/C/D đã được ký hợp lệ về mặt mã hóa**; không artifact nào được gửi Play ở T1. CI chọn một đường dẫn release riêng và cần so ba thông tin **package, code, cert**, không dùng file tên gần giống để suy.

**T2 — hai nhánh release cạnh tranh**

Một nhóm khác upload **artifact A (code 209)** lên **internal testing** và Play đã nhận artifact đó vào lịch sử app, nhưng chưa rollout production. Nhóm hotfix ở nhánh khác rebuild AAB `app-production-release-hotfix.aab` cũng với `versionCode=209`, package đúng và cert U đúng; hai AAB khác bytes.

**T3 — release coordinator duyệt lại**

Để phát hành **một AAB mới khác artifact A**, nhóm phải chọn mã **chưa dùng**. Giả định coordinator duyệt **`versionCode=210`** cho bản mới, vẫn `versionName="3.1.0"`, package và U không đổi; CI rebuild/re-sign rồi audit từ đầu.

**T4 — kiểm tra cài đặt trên thiết bị đã có NotePocket từ Play**

Điện thoại test có app production được phân phối từ Play, package `dev.notepocket.app`, signer **S**. Kỹ sư thử cài đè APK cục bộ `dev.notepocket.app` versionCode **210** nhưng ký bằng **U**.

**T5 — Play xử lý bản release**

Một AAB đúng package, U, code mới đã qua upload, nhưng Play Console đang ở trạng thái **internal testing/processing** và chưa tạo production rollout. Không có dữ liệu nào nói người dùng production đã nhận bản này.

### 14.3. Ca độc lập — không được cộng dồn dữ kiện

Các ca sau **độc lập** với timeline; ở mỗi ca hãy xét đúng điều kiện riêng được nêu:

| Ca | Dữ liệu | Câu hỏi chính |
| --- | --- | --- |
| **S1 — Unsigned AAB** | AAB có package/code đúng nhưng `jarsigner` báo `jar is unsigned`. | Có cho upload không? |
| **S2 — Debug signer** | AAB ký bằng một debug cert khác U/S. | Vì sao JAR verify PASS vẫn chưa đủ? |
| **S3 — Wrong alias** | Một JKS có hai aliases; CI dùng alias của app khác. | Kiểm tra nào phát hiện? |
| **S4 — Wrong fingerprint column** | Expected SHA của gate được lấy từ cột **App signing S** thay vì upload U. | Gate nên kết luận gì; phải sửa ở đâu? |
| **S5 — App signing key rotation** | Play nâng khóa phân phối theo cơ chế chính thức; upload cert U không đổi. | Pre-upload AAB phải so SHA nào? |
| **S6 — Reset upload key** | Play vừa phê duyệt upload certificate U2; CI còn ký bằng U. | Khắc phục thế nào? |
| **S7 — Version limit** | Candidate `versionCode=2.100.000.001`. | Có được upload không? |
| **S8 — Same versionName** | Code 211 mới và hợp lệ, name vẫn là `3.1.0`. | Đây tự thân có phải lỗi Play không? |
| **S9 — Version suffix** | Build `stagingRelease` có package `dev.notepocket.app.staging`. | Có được upload listing production không? |
| **S10 — Same code uploaded** | Candidate có code 209 và Play đã nhận một artifact khác code 209. | Re-upload mới hay reuse artifact? |
| **S11 — APK signature mismatch** | Play APK ký bằng S, local APK ký bằng U. | Vì sao `adb install -r` có thể thất bại? |
| **S12 — Artifact changed** | AAB đã audit digest H1, job ký/xử lý lại sinh digest H2 ≠ H1. | Có thể upload H2 dựa trên PASS của H1 không? |
| **S13 — Old build file** | CI thư mục candidate có 3 AAB, script lấy file đầu `head -n1`. | Vì sao nguy hiểm? |
| **S14 — Private key leak** | Upload keystore/secret xuất hiện trong log PR từ fork. | Phải xử lý như sự cố gì? |
| **S15 — Target API rule** | AAB signer/package/version đều đúng nhưng `targetSdk` không đạt policy Play đang áp dụng. | Gate tổng thể có PASS không? |
| **S16 — Room downgrade** | Kỹ sư muốn upload lại AAB code 206 để lùi dữ liệu. | Có an toàn và đúng quy tắc không? |

### 14.4. Câu hỏi thực hành

1. Ở **T0**, mã **209** có hợp lệ cho một artifact mới xét riêng lịch sử versionCode không? Nêu hai điều kiện bổ sung trước upload.
2. Ở **T1**, chọn **artifact A, B, C hay D** để qua gate package/version/signer đã nêu, và vì sao ba artifact còn lại bị loại?
3. Phân biệt **Upload certificate U** và **App signing certificate S**. SHA nào cần đọc khi kiểm signed AAB sắp upload?
4. Nếu `jarsigner -verify` báo `jar verified` cho cả A, B, C, D, tại sao không đủ quyết định artifact được upload?
5. Viết các lệnh `bundletool` đọc **package**, **versionCode** và **versionName** từ artifact A; giả định `BUNDLETOOL_JAR` và `AAB` đã có.
6. Viết lệnh **xác minh chữ ký AAB** và lệnh **in certificate signer** không đòi private key.
7. Kết quả `namespace=dev.notepocket.core` khác `applicationId=dev.notepocket.app` có tự là lỗi phát hành không? Đâu là identity trên Google Play?
8. Ở **T2**, nếu hotfix tạo **AAB mới khác bytes** với code 209, Play có cho tải như artifact mới không? Vì sao việc 209 mới xuất hiện ở internal testing cũng quan trọng?
9. Ở **T3**, muốn phát hành AAB mới code 210, cần cập nhật những gì, và **không** nên sửa bằng cách nào?
10. Ở **T3**, `versionName` giữ `3.1.0` dù `versionCode` chuyển 209→210 có tự bị Android/Play cấm không? Rủi ro quản lý release là gì?
11. Ở **T4**, APK local có code 210 lớn hơn bản Play cũ nhưng vẫn không cài đè được. Nguyên nhân ưu tiên là gì?
12. Ở **T5**, Play đã nhận AAB nhưng đang internal testing/processing. Có thể thông báo “đã phát hành production cho tất cả người dùng” không?
13. **S1:** AAB unsigned nhưng package/code đúng; gate nên PASS hay FAIL? Nếu release Gradle có thể build AAB unsigned, phải làm gì?
14. **S2/S3:** AAB có chữ ký hợp lệ bằng debug key/alias khác. Những công cụ và fingerprint nào chỉ ra sai signer?
15. **S4:** Khi gate expected lấy từ app signing S, so với artifact A ký U sẽ mismatch. Nên thay key ký A thành S hay sửa expected source của gate?
16. **S5/S6:** Phân biệt nâng cấp **app signing key** và **reset upload key**; cái nào đổi AAB upload fingerprint?
17. **S7:** Tính mức `2.100.000.001 - 2.100.000.000` và kết luận về giới hạn Play. Có được chọn `Int.MAX_VALUE` làm mã không?
18. **S8:** Cùng versionName có tự chứng minh một release đã dùng code? Hãy nêu trường cần dùng để quyết định update.
19. **S9:** Vì sao không được đổi package staging thành app mới trên Play rồi gọi đó là bản cập nhật production?
20. **S10:** Nếu muốn đưa **chính artifact 209 đã upload** từ internal sang production, có thể xem hướng xử lý nào thay vì upload lại một file mới code 209?
21. **S11:** Khác ký key U/S có liên quan đến việc Android giữ an toàn update và dữ liệu Room thế nào?
22. **S12/S13:** Vì sao gate phải gắn với digest của một file duy nhất? Viết tối thiểu hai kiểm tra giúp phát hiện nhầm file.
23. **S14:** Base64 của keystore có được coi là mã hóa bí mật không? Nêu các hành động khi private upload key đã lộ.
24. **S15/S16:** Vì sao đúng ba thông số vẫn không đủ release, và vì sao không đơn giản upload lại code 206 để rollback?
25. Trình bày đúng thứ tự ít nhất **10 bước** pre-upload review cho một release NotePocket (từ commit, build variant, bundletool, signer đến Play processing).
26. Tạo một test matrix tối thiểu **8 ca**, có wrong package, wrong key, code reused, version limit, unsigned, artifact change, Play-signed APK và target API policy.
27. Một kỹ sư đề xuất `apksigner verify --print-certs app-release.aab` làm gate. Bạn phản biện thế nào và chọn công cụ gì?
28. Nếu AAB có đúng upload cert nhưng **OAuth login production** thất bại trên APK cài từ Play, cần kiểm tra certificate nào với provider?
29. Nếu muốn chạy thử release trên thiết bị có sẵn dữ liệu thật từ Play mà cài local APK ký U thất bại, có nên uninstall app rồi cài mới không? Đề xuất đường kiểm thử an toàn hơn.
30. Các giá trị “AAB SHA-256”, “Upload cert SHA-256” và “App signing cert SHA-256” dùng cho ba phép kiểm khác nhau thế nào?

## 15. Tự đối chiếu: phân tích đúng từng nhánh release

**1. T0, mã 209:** Trong ví dụ app AAB đơn giản, 209 **lớn hơn** mã cao nhất đã dùng 208 và **không vượt** 2.100.000.000 nên phù hợp để đề xuất một artifact mới **tại thời điểm T0**. Tuy nhiên cần (i) kiểm lịch sử artifact/track ngay sát upload, bảo đảm chưa ai dùng 209, (ii) kiểm đúng package, upload certificate, target API/policy và các release gates khác. “Chưa dùng tại T0” không là lời cam kết mã vẫn trống ở T2.

**2. Artifact A:** A có `dev.notepocket.app`, code **209**, name **3.1.0** và signer **U**; phù hợp ba cổng chính ở T1. B bị loại vì `.staging` và versionName staging; C bị loại vì ký bằng **S** trong khi Play yêu cầu **U** ở ví dụ; D bị loại vì code **208** đã dùng ở internal testing, thấp hơn plan **209**. Chữ ký hợp lệ về mặt mật mã của B/C/D không làm chúng trở thành release đúng.

**3. U và S:** **U** là certificate công khai tương ứng **upload private key** dùng ký AAB gửi Play. **S** là certificate của **app signing key** dùng ký APK phân phối từ Play. Pre-upload AAB kiểm SHA-256 của **U** trong mục **Upload key certificate** ở đúng app listing. Kiểm APK Play-signed/service provider thường dùng **S**. U ≠ S là thiết kế có chủ đích.

**4. `jar verified` chưa đủ:** Nó kiểm AAB có JAR signature hợp lệ, không biết đó là upload signer được Play đăng ký, package có đúng, code có mới hay artifact có đúng flavor. A, B, C, D đều có chữ ký hợp lệ theo giả định nhưng chỉ A đáp ứng cả ba yêu cầu tại T1.

**5. Đọc ba giá trị từ AAB:**

```bash
AAB="app/build/outputs/bundle/productionRelease/app-production-release.aab"

java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" --xpath=/manifest/@package

java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" --xpath=/manifest/@android:versionCode

java -jar "$BUNDLETOOL_JAR" dump manifest \
  --bundle="$AAB" --xpath=/manifest/@android:versionName
```

Kỳ vọng cho A: `dev.notepocket.app`, `209`, `3.1.0`. Nếu tool/namespace khác, xác nhận bằng `dump manifest` toàn bộ trước khi sửa parser XPath.

**6. Xác minh và xem signer certificate:**

```bash
jarsigner -verify -verbose -certs "$AAB"
keytool -printcert -jarfile "$AAB"
```

`jarsigner` xác minh JAR signature, `keytool` in public certificate của signer và SHA256 fingerprint; không cần private upload key để **kiểm tra**. Cần so đầy đủ fingerprint với U và không nhận unsigned AAB chỉ vì một command không trả mã lỗi như kỳ vọng.

**7. Namespace khác applicationId:** Không tự là lỗi. `namespace = dev.notepocket.core` xác định tên package mã/generated code, còn **`applicationId = dev.notepocket.app`** mới là package identity ở Play và trên thiết bị. Kiểm trường package trong manifest artifact, không chỉ đọc namespace.

**8. T2, code 209 đã dùng:** Google Play đã ghi nhận artifact A code 209 dù mới internal testing. Một **AAB mới khác bytes** với cùng versionCode 209 không được coi là một release upload mới hợp lệ cho app đó. Các track đều quan trọng; không chỉ nhìn mã production 206. Phải chọn mã mới chưa dùng hoặc dùng **chính artifact A** qua cơ chế promotion/reuse phù hợp.

**9. T3, chuyển sang 210:** Coordinator cập nhật release plan, source/Gradle versionCode = **210**, build đúng `productionRelease`, ký bằng U, đọc manifest, kiểm JAR signer SHA, ghi artifact hash mới, chạy tests và audit Play history ngay trước upload. **Không** mở AAB đã ký và sửa byte trong manifest; cũng không đổi applicationId hoặc lấy keystore khác để làm Play chấp nhận.

**10. versionName giữ 3.1.0:** Android/Play dùng **versionCode**, không bắt buộc versionName phải tăng số học. Code 210 với name `3.1.0` có thể hợp lệ về versioning. Tuy nhiên release manager cần phân biệt bản **3.1.0–209** và **3.1.0–210** trong crash reports, hỗ trợ và release notes; nên có quyết định đặt tên rõ ràng.

**11. T4, update không cài được:** APK trên thiết bị từ Play ký bằng **S**, local APK ký **U**. Chênh lệch signer khi update app cùng package có thể gây `INSTALL_FAILED_UPDATE_INCOMPATIBLE` dù code 210 mới hơn. Cần test qua **Google Play internal/closed track** hoặc APK Play-signed tương thích, không tháo an toàn ký.

**12. T5, chưa production:** Không. Play nhận upload/đang processing/internal testing **không** có nghĩa đã rollout production hay tất cả người dùng nhận bản mới. Cần xem trạng thái review, target track, rollout %, quốc gia/thiết bị và các điều kiện Play trước khi thông báo.

**13. S1 unsigned:** **FAIL**. Package/code đúng không bù cho AAB chưa ký. Kiểm `signingConfig` release và protected secrets, ký AAB đúng upload key, chạy `jarsigner -verify`/`keytool` trên file cuối rồi mới tiếp tục.

**14. S2/S3 sai signer:** `jarsigner -verify` có thể cho biết signature hợp lệ; `keytool -printcert -jarfile` in SHA của signer AAB; `keytool -list -v -keystore ... -alias ...` ở môi trường bảo vệ cho phép xem cert của alias đang được dùng. So tất cả với **Play Upload cert U**; nếu khác, **FAIL**. Tên alias/owner không là bằng chứng đủ.

**15. S4 chọn nhầm cột:** **Sửa expected certificate source của gate** sang **Upload key certificate U** của app đang phát hành, sau khi kiểm lại Console. Không thay key ký A sang S chỉ để “PASS” một expected fingerprint sai. S có thể là key Play giữ và không nằm trong CI.

**16. S5/S6 hai loại thay đổi khóa:** Play **app signing key upgrade** thay/chuyển identity ký APK phân phối theo cơ chế chính thức, không tự đổi upload cert U; AAB vẫn đối chiếu **U** trong case S5. **Upload key reset** thay certificate mà Play chấp nhận để upload sang **U2** khi reset có hiệu lực; CI phải ký AAB bằng private key của U2 và audit đúng SHA U2. Một việc không thể suy ra việc kia.

**17. S7 giới hạn:** `2.100.000.001 − 2.100.000.000 = 1` — vượt Play limit **một đơn vị**; **FAIL**. `Int.MAX_VALUE` = **2.147.483.647**, cũng vượt giới hạn Play. Không dùng integer max làm version code. Tài liệu Play quy định ngưỡng thấp hơn.

**18. S8 versionName:** `versionName` là **chuỗi**; cùng `3.1.0` không chứng minh code đã dùng và không tự cấm upload. Để xác định update cần **`applicationId`, `versionCode`, lịch sử Play** và khi phát hành còn cần certificate đúng. Nên có tên release/CI hash rõ để tránh nhầm vận hành.

**19. S9 staging package:** `dev.notepocket.app.staging` là **một ứng dụng identity khác** so với `dev.notepocket.app`. Có thể lập listing khác nếu có sản phẩm staging hợp pháp, nhưng điều đó **không phải** cập nhật của NotePocket production và không giữ cùng dữ liệu cài đặt. Muốn update production phải build variant đúng.

**20. S10 reuse artifact:** Nếu muốn đưa **chính artifact 209 đã upload** sang production, tìm cơ chế **promote/reuse existing artifact** trong Play Console theo track policy/điều kiện hiệu lực. Không upload lại **một AAB mới code 209** và không đổi package để lách duplicate versionCode.

**21. S11 package + signer bảo vệ dữ liệu:** Android dùng signing identity để ngăn một app khác giả update cùng package, bảo vệ code và dữ liệu app. Việc thay signer không hợp lệ làm cài đè thất bại, tránh ứng dụng lạ được quyền đọc Room/SharedPreferences của app. Không uninstall app có dữ liệu thật để qua bài test; dùng Play signing flow đúng.

**22. S12/S13 artifact digest:** Pre-upload audit chỉ có ý nghĩa với **đúng bytes** được duyệt. Nếu file thay H1→H2, thông tin signer/package/version đã audit trên H1 không bảo đảm H2. Tối thiểu cần (i) chọn **đúng một** AAB theo variant/path, fail nếu nhiều file, (ii) tính và so **SHA-256 artifact** trước upload/copy và sau copy hoặc theo artifact registry immutable; (iii) đối chiếu commit/build run ID.

**23. S14 key bị lộ:** Base64 **không phải encryption**, ai đọc base64 có thể decode JKS. Cần coi đây là **sự cố bảo mật**, thu hồi quyền/log artifact, cô lập runner, điều tra phạm vi truy cập, xoay secrets, tạo upload key mới và **yêu cầu reset upload key qua Play Console** theo quy trình; không khẳng định đổi local keystore là đủ. Báo incident cho owner/security theo chính sách.

**24. S15/S16 phát hành/rollback:** Đúng package, cert và version chưa đủ nếu target API/permissions/SDK policy không đạt, migration Room/WorkManager gây mất dữ liệu hoặc Play vẫn review. Upload lại code **206** sau khi đã phát hành/nhận mã cao hơn thường không là update mới và có thể bị chặn. Muốn quay về chức năng cũ phải tạo **bản sửa mới code cao hơn**, bảo toàn database schema/migrations và theo đúng track release.

**25. Thứ tự pre-upload audit tối thiểu:**

1. Checkout **commit được review** và record full SHA/CI run.
2. Xác định đúng app listing và **approved release plan**.
3. Kiểm toolchain JDK/SDK/Gradle Wrapper/AGP và build type/flavor.
4. Chọn `productionRelease`, kiểm không dùng debug/staging suffix.
5. Cấp upload keystore từ **protected secret store** cho job trusted.
6. Build `:app:bundleProductionRelease` và chạy lint/unit/instrumentation gates theo policy.
7. Chỉ chọn **một** AAB nonempty, tính artifact SHA-256.
8. Dùng `bundletool dump manifest` lấy **package/code/name** từ AAB thực.
9. Đối chiếu package/name/code với Play listing và release plan, tra **version history mọi track**.
10. Dùng `jarsigner -verify` kiểm AAB có ký hợp lệ.
11. Dùng `keytool -printcert -jarfile` so signer SHA với **upload certificate** của Play.
12. Kiểm `debuggable/testOnly`, target API và các Play/release requirements còn lại.
13. Duyệt protected release, lưu chứng cứ/approved artifact hash.
14. Upload **chính AAB đã kiểm**, xác minh hash không đổi và theo dõi Play processing/review/rollout.

**26. Test matrix tám ca:** (i) `.staging` package phải FAIL; (ii) wrong upload key/alias FAIL SHA; (iii) reused code FAIL; (iv) 2.100.000.001 FAIL; (v) unsigned AAB FAIL; (vi) artifact digest đổi sau approval FAIL; (vii) Play APK signer S khác upload APK signer U — có thể là thiết kế đúng, local cài đè thường không hợp lệ; (viii) targetSdk không đạt Play policy — **không được ship** dù core gate ba giá trị PASS. Có thể thêm duplicate AAB, missing bundletool, debug build và reset upload key.

**27. `apksigner` trên AAB:** **Sai công cụ/định dạng**. `apksigner` dùng cho **APK** và APK signing schemes; **AAB** dùng JAR signing. AAB: `jarsigner -verify -verbose -certs` + `keytool -printcert -jarfile`; package/version: `bundletool dump manifest`. APK: `apksigner verify --print-certs` và `aapt dump badging`.

**28. OAuth trên APK Play-signed:** Kiểm **Play app signing certificate S** (và applicationId package) trong cấu hình API provider/Firebase/OAuth dành cho bản Play. SHA của **upload cert U** trên AAB không nhất thiết là certificate của ứng dụng trên thiết bị. Với Play signing key rotation, xem fingerprint phù hợp với Android API/device/Play policy.

**29. Không uninstall dữ liệu thật:** Không nên dùng uninstall để “chữa” signer mismatch trên máy có ghi chú Room/outbox quan trọng vì có thể mất local data. Dùng máy QA/tài khoản test, **internal/closed Play track** hoặc artifact Play-signed được tạo qua quy trình hợp lệ; kiểm Room migration và data retention ở môi trường test.

**30. Ba SHA-256 khác nhau về đối tượng kiểm:**

- **AAB file SHA-256**: hash **toàn bộ bytes AAB**; dùng xác định chính file được build/audit/copy/upload, kiểm artifact không đổi.
- **Upload cert SHA-256**: hash của **X.509 public certificate** tương ứng upload private key; dùng Play kiểm quyền gửi AAB.
- **App signing cert SHA-256**: hash của **certificate ký APK Google Play phân phối**; dùng đối chiếu signer trên thiết bị và cấu hình các dịch vụ nhận diện ứng dụng. Nó có thể khác upload cert, và có ngoại lệ theo key upgrade/Android version.

**Cảnh báo về đáp án:** Các quyết định PASS trong ví dụ chỉ nói về những điều kiện được đề bài cung cấp, **không** tuyên bố app chắc chắn được Google Play chấp thuận. Vẫn cần target API/policy, test, quyền phát hành và app integrity hợp lệ.

## 16. Checklist release: 5 phút cuối trước upload

Khi tạo một bản NotePocket production, nhóm có thể dùng checklist sau như điều kiện **STOP/GO**. Mỗi ô nên có bằng chứng từ **cùng một AAB**; không xác nhận chỉ bằng lời người build.

### 16.1. Định danh và mã phiên bản

- **Commit cố định:** build từ full Git SHA đã review, không trộn local changes/stale outputs.
- **Variant đúng:** `productionRelease`, không phải `stagingRelease`, `debug` hay module demo.
- **AAB đúng:** chỉ một candidate, file tồn tại, không rỗng; lưu SHA-256 của artifact.
- **Package đúng:** `bundletool dump manifest` trả chính xác `dev.notepocket.app`, không suffix.
- **Namespace không gây nhầm:** không lấy `dev.notepocket.core` thay applicationId; identity lấy từ output manifest.
- **versionCode đúng release plan:** số nguyên dương, cao hơn mã đã dùng theo policy app, chưa từng upload artifact mới với mã đó, không quá **2.100.000.000**.
- **versionName phù hợp:** `3.1.0` hoặc tên đã được product/release phê duyệt, có release notes tương ứng.
- **Mã không bị race:** có coordinator/concurrency lock; kiểm lại Play history sát upload, kể cả internal/closed/open.
- **Mọi thay đổi code/name/ID dẫn đến rebuild:** không sửa bytes bên trong AAB đã ký.

### 16.2. Chữ ký và khóa

- **Đúng loại chữ ký:** AAB dùng JAR signing; không dùng `apksigner` trên AAB.
- **AAB JAR verify:** `jarsigner -verify` xác nhận `jar verified`, không unsigned/corrupted.
- **Đúng signer certificate:** `keytool -printcert -jarfile` trả SHA-256 khớp **Upload key certificate** của đúng listing.
- **Không nhầm với app signing cert:** key Play dùng ký APK phân phối là identity khác khi có hai key riêng.
- **Giới hạn signer set:** đúng số/loại certificate được phép, không im lặng bỏ qua signer dư.
- **Key validity/algorithm:** xem hạn certificate và yêu cầu ký của Play hiện hành, không bỏ qua cảnh báo bảo mật.
- **Upload key reset (nếu có):** chứng chỉ mới được Google xác nhận có hiệu lực trước khi đổi CI signer.
- **Không lộ secrets:** private JKS, password/alias credential và API tokens chỉ dùng trong protected job; không commit hoặc in log.
- **APK signature riêng:** nếu có APK ngoài Play, kiểm bằng `apksigner verify --print-certs` và app signing compatibility theo kênh phân phối.

### 16.3. Build, kiểm thử và chính sách Play

- **Toolchain rõ:** Gradle Wrapper, JDK, AGP, Android SDK/Build Tools được ghi lại; không dùng một build từ runner không xác định.
- **Release build không debug/testOnly:** inspect manifest cho `android:debuggable`, `android:testOnly`; không upload artifact từ IDE Run.
- **Target/min SDK hợp lệ:** kiểm theo quy tắc Play mới nhất và thiết bị dự kiến; không dùng con số trong bài làm policy mãi mãi.
- **Manifest quyền và component:** kiểm provider authorities, permissions, backup/exported rules, app links và network security config.
- **Compose/Room/WorkManager:** chạy các tests quan trọng cho release variant, đặc biệt migration và retry/outbox offline.
- **Device/update smoke:** dùng Play internal/closed testing trên test account và dữ liệu giả để xác nhận cài/cập nhật.
- **Play Billing/SDK:** nếu app có thanh toán, quyền lợi và chính sách Billing được test đúng, không phụ thuộc versionName.
- **CI/release rights:** PR job không đọc signing secrets, protected job có approval/concurrency.
- **Track/rollout:** đúng listing, target track, staged rollout %, quốc gia, trạng thái review.
- **Artifact provenance:** hash và metadata kiểm trên AAB H1 phải khớp **file upload H1**; nếu H2 mới, phải audit lại.
- **Thông báo hoàn thành đúng trạng thái:** phân biệt `built`, `signed`, `uploaded`, `processed`, `published` và `rolled out`.

### 16.4. Tờ ghi nhận pre-upload ngắn gọn

```text
RELEASE CANDIDATE AUDIT — NOTEPOCKET (MẪU)

App listing:         NotePocket / dev.notepocket.app
Git commit:          <full-commit-sha>
Build variant:       productionRelease
Artifact:            app-production-release.aab
Artifact SHA-256:    <full-64hex>
Manifest package:    dev.notepocket.app
Manifest versionCode:210
Manifest versionName:3.1.0
Play max-used code:  209 (đã kiểm theo thời điểm audit)
AAB signer verify:   PASS / JAR verified
Upload cert SHA-256: <full-64hex>
Matches Play upload: YES
App signing cert:    <reference only, not AAB expected>
Debug/testOnly:      false/not set
Target API policy:   APPROVED (theo policy đang áp dụng)
QA migration/offline:PASS
Release approver:    <protected reviewer>
Track:               internal -> production sau approval
Upload digest same:  YES
Play status:         PENDING / PROCESSING / REVIEW / LIVE
```

**Các chuỗi `<...>` là placeholders, không phải giá trị được xác nhận.** Tờ ghi nhận ghi **SHA-256 public certificate** là được, nhưng không được ghi private key, password, secret token hoặc tài khoản nội bộ không cần thiết. Luôn dùng thống nhất tên sản phẩm thật NotePocket trong hồ sơ phát hành.

### Ghi nhớ

**Đúng một bản cập nhật Android cần đúng ba lớp định danh:**

1. **`applicationId`** nói “đây là ứng dụng nào”.
2. **Signer certificate** nói “bản tải lên đến từ khóa nào có quyền ký”, trong Play App Signing phải phân biệt **upload certificate** với **app signing certificate**.
3. **`versionCode`** nói “đây có phải bản cập nhật mới hợp lệ không”; `versionName` giúp người dùng/nhóm hiểu bản phát hành nhưng không thay mã số.

**Hãy kiểm ba lớp đó trên AAB/APK cuối cùng**, không chỉ trong source/build scripts. Một file được ký hợp lệ vẫn có thể dùng sai key; một package đúng vẫn có thể dùng lại code; một version mới vẫn có thể ký nhầm debug key. Chỉ sau khi **CI audit + Play Console verification + release policy + thiết bị QA** đạt mới chuyển sang upload/rollout.

Đối với NotePocket offline-first, cập nhật thành công còn phải giữ **Room notes, WorkManager outbox, ViewModel state và quyền của người dùng**. Việc đổi package hoặc gỡ app để lách chữ ký có thể khiến dữ liệu local không còn được kế thừa; vì vậy **an toàn cập nhật** là một phần của chất lượng phát hành.

## 17. Tài liệu chính thức để đối chiếu lúc phát hành

Tài liệu Google/Android/Gradle có thể thay đổi khi phiên bản công cụ và Play policy cập nhật. Các đường dẫn dưới đây giúp xác minh **công cụ cụ thể, các yêu cầu signing/versioning và chức năng Play App Signing** trước khi dùng workflow trên hệ thống thật.

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): Android signing certificates, upload key, app signing key, reset upload key, Play App Signing, `signingReport` và bảo vệ keystore.
- [Android Developers — Build your app for release to users](https://developer.android.com/build/build-for-release): build unsigned/signed AAB và quy trình Generate Signed Bundle / APK.
- [Android Developers — Build from command line](https://developer.android.com/build/building-cmdline): Gradle tasks, AAB `jarsigner` và giới hạn `apksigner` dành cho APK.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): `verify --print-certs`, APK signing schemes, ký và ZIP alignment.
- [Android Developers — bundletool](https://developer.android.com/tools/bundletool): dump AAB manifest/resources, build APK sets để kiểm thử, cách sử dụng công cụ.
- [google/bundletool — Official source and releases](https://github.com/google/bundletool): release JAR, command `dump manifest` và XPath.
- [Android Developers — Configure the app module](https://developer.android.com/build/configure-app-module): `applicationId` và namespace, product flavors, `applicationIdSuffix`, `versionCode` và `versionName`.
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): quy tắc mã phiên bản, update, multiple APKs.
- [Google Play Console Help — Version codes](https://support.google.com/googleplay/android-developer/answer/17367361?hl=en): upper bound **2.100.000.000**, quản lý mã bền vững qua nhiều releases.
- [Google Play Console Help — Create and set up your app](https://support.google.com/googleplay/android-developer/answer/9859152?hl=en): giới hạn versionCode và các yêu cầu thiết lập app.
- [Android Developers — App Bundle FAQ](https://developer.android.com/guide/app-bundle/faq): AAB và Play App Signing, sự khác nhau giữa phân phối APK và bundle upload.
- [Android Developers — Prepare your app for release](https://developer.android.com/studio/publish/preparing): certificate validity, chuẩn bị ký và các điều kiện trước upload.
- [Google Play Console Help — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878?hl=en): chính sách targetSdk thay đổi theo kỳ phát hành.
- [Google Play Console Help — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348?hl=en): release tracks, review, staged rollout và quản lý phát hành.
- [Android Developers — App signing key upgrade](https://developer.android.com/studio/publish/app-signing#upgrade-app-signing-key): quy trình key upgrade của Play; không nhầm reset upload key.
- [Android Developers — APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer): inspect APK/AAB manifest, DEX, resources và size.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): schema migrations và bảo toàn dữ liệu ghi chú qua update.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): bảo toàn tác vụ nền/sync và retry khi người dùng nâng cấp app.
- [Android Developers — Google Play Billing](https://developer.android.com/google/play/billing): khôi phục quyền lợi và purchase acknowledgment khi có tính năng trả phí.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): khóa Gradle build engine cho các release jobs.
