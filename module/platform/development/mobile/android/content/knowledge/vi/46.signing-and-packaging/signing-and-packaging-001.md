# Phân biệt APK cài thử với Android App Bundle phân phối

> **Học phần:** Ký và đóng gói  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức ViewModel/luồng dữ liệu, lưu Room, đồng bộ offline qua WorkManager, kiểm thử thiết bị/hiệu năng và phát hành qua Google Play.  
> **Chủ đề:** phân biệt **APK cài thử trực tiếp** với **Android App Bundle (AAB) để hệ thống phân phối tạo APK phù hợp**, đồng thời hiểu chữ ký ứng dụng, định danh bản phát hành, kiểm thử luồng cài đặt/cập nhật và bảo vệ dữ liệu.

## 1. Tình huống: cùng ứng dụng Sổ Tay nhưng hai cách giao bản build

Nhóm phát triển ứng dụng **Sổ Tay** có chức năng ghi chú offline-first: người dùng chỉnh sửa trên màn Jetpack Compose, ViewModel lưu Room, WorkManager gửi lệnh đồng bộ khi mạng trở lại.

Một bạn QA muốn có file để **cài ngay lên máy Android** qua ADB. Một bạn phụ trách phát hành muốn có artifact để **đưa lên Google Play internal testing**, sau đó phân phối cho beta testers.

Developer chạy:

```bash
./gradlew :app:assembleDebug
./gradlew :app:bundleRelease
```

Hai file xuất hiện:

```text
app/build/outputs/apk/debug/app-debug.apk
app/build/outputs/bundle/release/app-release.aab
```

Đường dẫn/tên trên là **ví dụ với module `:app` và không có product flavor**; thực tế phụ thuộc module, variant, phiên bản Android Gradle Plugin (AGP) và cấu hình project.

QA hỏi: **“Tại sao `adb install app-release.aab` không được? AAB chẳng phải bản Android release sao?”** Người phụ trách phát hành hỏi tiếp: **“Nếu debug APK chạy đúng, liệu upload AAB lên Play là đủ để kết luận bản Play chạy đúng?”**

Trả lời ngắn: **APK là định dạng cài đặt Android; AAB là định dạng đóng gói để dịch vụ phân phối tạo những APK phù hợp với thiết bị.** Việc cài bản debug không chứng minh Play-signed build, tài nguyên split, key identity, version upgrade và quy trình phân phối hoạt động đúng.

## 2. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích vì sao một `.apk` có thể cài, còn `.aab` không thể cài trực tiếp bằng `adb install`.
2. Phân biệt debug APK, release-signed APK, Android App Bundle và APK set `.apks` do `bundletool` tạo.
3. Hiểu Google Play tạo **base/configuration/feature APKs** và lựa chọn cho cấu hình thiết bị.
4. Giải thích quan hệ giữa `applicationId`, `versionCode`, signing certificate và khả năng cập nhật ứng dụng.
5. Phân biệt **debug key**, **upload key** và **app signing key** trong Play App Signing.
6. Dùng Gradle Wrapper để build đúng variant cho QA và cho Play.
7. Chọn quy trình cài thử bằng `adb install`, `bundletool install-apks` hoặc Google Play testing track.
8. Tránh bẫy chữ ký không khớp khi cài APK local đè bản được Play phân phối.
9. Kiểm tra chứng chỉ APK bằng `apksigner` và kiểm bundle bằng `bundletool`/công cụ ký phù hợp.
10. Thiết kế CI bảo vệ keystore, mật khẩu và quyền phát hành.
11. Đọc kích thước artifact đúng: AAB size, universal APK size, download size và installed footprint không đồng nghĩa.
12. Kiểm đủ Room migration, WorkManager và session/account qua đường nâng cấp bản thật.
13. Phân biệt kiểm thử split APK local với kiểm thử phân phối thực qua Play.
14. Lập ma trận thiết bị/variant/đường cài đặt và evidence release.
15. Viết tiêu chí **GO/NO-GO** cho AAB trước khi triển khai tester/production.

## 3. Bốn định dạng/artifact cần gọi đúng tên

| Artifact | Nội dung/ý nghĩa | Cài bằng ADB trực tiếp? | Dùng chính |
|---|---|---|---|
| **`.apk`** | Android Package; mã/tài nguyên/manifest theo APK đã đóng gói và ký. | **Có**, nếu APK hoàn chỉnh/tương thích và chữ ký hợp lệ. | Debug trực tiếp, sideload, kiểm install/cập nhật ngoài Play. |
| **`.aab`** | Android App Bundle; code/resources/modules và metadata phục vụ tạo APK. | **Không** bằng `adb install`. | Upload lên hệ thống phân phối như Google Play. |
| **`.apks`** | APK set archive do `bundletool build-apks` tạo, chứa nhiều APK lựa chọn. | **Không** bằng `adb install file.apks`; dùng `bundletool install-apks`. | Thử phân phối split APK local. |
| **`universal.apk`** | APK đơn tạo từ bundle ở mode universal, thường chứa nhiều cấu hình hơn. | **Có** nếu đã ký/tương thích. | Thử cài một APK, nhưng không mô phỏng đầy đủ on-demand/splits Play. |

**Cần phân biệt:** một **split APK** riêng lẻ trong `.apks` thường **không đủ** để cài và chạy app độc lập. Nó được cài cùng các APK liên quan (base + cấu hình + modules) theo cơ chế cài nhiều split.

## 4. Chu trình từ nguồn Kotlin tới thiết bị người dùng

```mermaid
flowchart TD
    SRC["Kotlin + Compose + Room + resources"] --> GRADLE["Gradle / AGP build variants"]
    GRADLE --> DEBUG["Debug APK: signed by debug key"]
    GRADLE --> RELEASE["Release AAB: signed by upload key"]
    GRADLE --> SIDELOAD["Release APK: signed for direct distribution"]
    DEBUG --> ADB["ADB / Android Studio Run"]
    SIDELOAD --> MANUAL["Direct APK install / other store"]
    RELEASE --> PLAY["Play Console + Play App Signing"]
    PLAY --> SPLITS["Google Play generates and signs device APKs"]
    SPLITS --> DEVICE["Install base + relevant config/feature APKs"]
    RELEASE --> BUNDLE["bundletool locally creates .apks archive"]
    BUNDLE --> LOCAL["bundletool install-apks"]
```

Đây là **hai con đường kiểm thử/phân phối khác nhau**. App code có thể giống nhau nhưng artifact/variant/chữ ký/cấu hình tài nguyên/cách cài có thể khác.

## 5. APK là định dạng thực sự được Android cài đặt

Một APK chứa các thành phần cần thiết tương ứng với cách build, thường gồm:

- `AndroidManifest.xml` đã được đóng gói.
- Mã ứng dụng biên dịch thành DEX (`classes.dex` và có thể nhiều DEX).
- Resources/assets theo variant/configuration.
- Thư viện native trong `lib/<abi>/` nếu ứng dụng có.
- Metadata và cấu trúc liên quan đến chữ ký.

**Một APK đơn** (như `app-debug.apk`) có thể chứa mọi cấu hình tài nguyên cần thiết và cài bằng `adb install`. **Một ứng dụng đã cài từ Play có thể là nhiều APK cùng lúc**, khi hệ điều hành nhận nhiều split APKs như **một** ứng dụng.

Không nói “mọi APK đều tự cài độc lập”: một configuration APK tách rời có thể phụ thuộc base APK; một APK cho ABI sai sẽ không chạy trên máy; APK chưa ký/không hợp lệ không cài được.

## 6. AAB là publishing format, không phải file để chạy trực tiếp

Android App Bundle chứa dữ liệu để công cụ phân phối có thể **tạo ra APKs**:

- **Base module:** thành phần cơ bản của ứng dụng, manifest, mã và resource bắt buộc.
- **Configuration splits:** resource theo **ngôn ngữ, mật độ màn hình hoặc ABI** khi cấu hình cho phép.
- **Dynamic feature modules:** mã/resource tính năng được giao theo cơ chế install-time/conditional/on-demand.
- **Asset packs:** dùng cho một số ứng dụng có tài nguyên lớn, với cơ chế Play Asset Delivery nếu dự án sử dụng.
- Metadata về module, cấu hình và cách delivery.

`bundletool` là công cụ được Google Play/AGP sử dụng để tạo APKs từ bundle theo cấu hình được hỗ trợ.

**Điểm cốt lõi:** `.aab` không phải APK “mở rộng”. Android Package Installer không nhận bundle làm artifact cài trực tiếp; cần **chuyển bundle thành APKs** hoặc để Google Play xử lý.

## 7. Google Play tạo APKs tối ưu theo thiết bị ra sao?

Ví dụ minh họa (không phải số liệu thực):

```text
Bundle Sổ Tay:
  Base code/resources
  arm64-v8a libraries
  armeabi-v7a libraries
  density hdpi/xhdpi/xxhdpi
  languages vi/en/ja
  optional feature: export-to-pdf

Thiết bị X:
  CPU = arm64-v8a
  density = xxhdpi
  locale = vi
  required features = base

Play có thể cung cấp:
  base APK
  ABI configuration APK cho arm64-v8a (nếu có native libs)
  density configuration APK cho xxhdpi
  language APK vi khi cơ chế split áp dụng
  feature APK theo delivery config
```

Khi tài nguyên/khả năng device thay đổi, các APK cần thiết cũng có thể thay đổi. Cơ chế cụ thể phụ thuộc version Android, cấu hình bundle, cài đặt Play và tình trạng module/asset.

**Không kết luận** “bundle luôn giảm 50% dung lượng”: mức tiết kiệm phụ thuộc số ABI, ngôn ngữ, assets và cách cấu hình delivery. Nếu app chỉ có ít resource, lợi ích có thể thấp.

## 8. Base APK, configuration APK, feature APK và asset pack

| Thành phần | Dùng cho | Điều cần test |
|---|---|---|
| **Base APK** | Tối thiểu để ứng dụng chạy, thành phần chính của manifest. | Startup, navigation, Room/WorkManager cơ bản. |
| **Configuration APK** | Tài nguyên theo ngôn ngữ/density/ABI. | Đổi ngôn ngữ; màn hình nhiều density; native libs đúng ABI. |
| **Feature APK** | Mã/resource của feature module theo chính sách delivery. | Feature chưa tải, tải lỗi, on-demand sau đăng nhập, fallback/offline. |
| **Asset pack** | Tài nguyên lớn qua Play Asset Delivery nếu dùng. | Download/caching/offline, chính sách storage và lỗi kết nối. |

**Đừng mặc định** Sổ Tay demo có dynamic feature hay asset pack; những thành phần này là **khả năng** của AAB, chỉ cần kiểm khi kiến trúc ứng dụng thật có cấu hình chúng.

## 9. Vì sao một universal APK không tương đương cài qua Play?

`bundletool --mode=universal` có thể tạo một APK tương thích nhiều cấu hình hơn, thuận tiện chia sẻ QA. Nhưng nó:

- Có thể **lớn hơn** tổng APKs mà Play gửi cho một thiết bị cụ thể.
- Không đại diện đầy đủ cho cách Play tải on-demand feature modules.
- Không nhất thiết đi qua signing key/cơ chế delivery giống bản Play.
- Có thể không chứa tất cả on-demand modules theo quy tắc fusing.
- Không tự kiểm chứng Play account eligibility, release track, staged rollout hoặc Play-specific update behavior.

**Hợp lý khi:** QA cần một file APK cài nhanh để smoke một tính năng thuộc base. **Không đủ khi:** release gate cần xác minh chính đường AAB → Play → tester install/update.

## 10. Chọn artifact theo mục tiêu kiểm thử

| Mục tiêu | Artifact/cách phân phối ưu tiên | Lý do |
|---|---|---|
| Debug Compose/ViewModel trên emulator | Debug APK + Android Studio/ADB. | Nhanh, có debugger. |
| QA cài build thử trên thiết bị trực tiếp | APK đã ký phù hợp với môi trường thử. | Cài bằng APK package installer/ADB. |
| Thử một bản gần release không cần Play | Release-like APK đã ký, dùng app ID riêng nếu cần. | Kiểm R8/feature flags/runtime mà không đụng bản Play. |
| Thử cấu hình split theo ABI/density/language | AAB → `bundletool build-apks` → `install-apks`. | Thử APKs chọn theo thiết bị. |
| Thử **đường phân phối Google Play thật** | AAB đã ký upload → internal/closed test track. | Play App Signing/delivery/update/eligibility. |
| Phát hành chính thức | AAB đạt quality gates → Play production rollout. | Dùng publish pipeline được phê duyệt. |
| Phân phối ngoài Google Play | APK ký phù hợp cửa hàng/kênh đích; kiểm chính sách riêng. | Không phụ thuộc Play delivery; signing/update tự quản. |

**Không đem debug key hoặc debug variant** làm release identity của ứng dụng Play. Tùy lịch sử app, có ngoại lệ phân phối APK cũ, nhưng với **ứng dụng mới đưa lên Google Play**, nên thiết kế theo **AAB + Play App Signing**.

## 11. Xác định build variants: debug, release, flavor

Ví dụ `build.gradle.kts` giản lược:

```kotlin
android {
    namespace = "com.example.notes"

    defaultConfig {
        applicationId = "com.example.notes"
        minSdk = 26
        targetSdk = 35
        versionCode = 7
        versionName = "0.9.0"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            isDebuggable = true
        }
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
        }
    }
}
```

**Chỉ là cấu hình minh họa**, không là yêu cầu phiên bản Android hiện hành. `minSdk=26`, `targetSdk=35`, `versionCode=7` đều là dữ kiện bài học, không phải khuyến nghị cố định. Trong dự án thật phải căn cứ chính sách Play hiện tại, nhu cầu thiết bị, AGP/R8 và build stack.

Ở ví dụ trên:

- Debug `applicationId = com.example.notes.debug`: có thể cài **song song** với bản `com.example.notes` nếu không xung đột provider/intent/config khác.
- Release `applicationId = com.example.notes`: đây là identity dùng khi phát hành nếu đã đăng ký.
- Khi `applicationId` khác, Room app-private storage về cơ bản thuộc sandbox ứng dụng khác, **không tự chia sẻ dữ liệu**.
- App ký bằng key khác nhưng cùng application ID **không thể tùy tiện cập nhật đè** bản đã cài có signer không tương thích.

Trước khi upload lần đầu, kiểm application ID thật, vì việc đổi ID sau khi phát hành thường có nghĩa tạo một ứng dụng khác.

## 12. Lệnh Gradle build APK và AAB

Với module app tên `:app`, debug/release build types:

```bash
./gradlew :app:assembleDebug
./gradlew :app:assembleRelease
./gradlew :app:bundleRelease
```

Kết quả thường gặp:

```text
app/build/outputs/apk/debug/app-debug.apk
app/build/outputs/apk/release/app-release.apk            # Nếu đã cấu hình signing
app/build/outputs/apk/release/app-release-unsigned.apk   # Ví dụ nếu chưa ký
app/build/outputs/bundle/release/app-release.aab
```

**Chữ ký cần kiểm riêng**:

- `assembleDebug` thường tạo **debug APK đã ký bằng debug key**.
- `assembleRelease` có thể tạo **release APK chưa ký** nếu không có signing config; tên có thể chứa `unsigned` như ví dụ. Cần ký đúng trước khi cài/ship.
- `bundleRelease` có thể tạo **AAB chưa ký** nếu chưa cấu hình upload signing; Play upload cần bundle ký hợp lệ.
- Nếu có flavor, task/file name đổi: `assembleStagingRelease`, `bundlePaidRelease`, v.v.
- Tên/path chính xác và AGP behavior phải xác minh bằng `./gradlew :app:tasks --all` và outputs thực.

**Không chỉ dựa vào đuôi file để kết luận artifact đã ký, đúng version hoặc đủ điều kiện Play.**

## 13. Cài APK trực tiếp lên emulator/thiết bị

Sau khi đã có APK tương thích và được ký:

```bash
adb devices
adb install app/build/outputs/apk/debug/app-debug.apk
```

Để cập nhật một app **cùng application ID và signer tương thích** mà không uninstall:

```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Các điều kiện có thể gây fail:

- Không có thiết bị ADB/USB debugging chưa được cho phép.
- APK unsigned/corrupt, APK targeting platform không phù hợp.
- `applicationId` trùng app cũ nhưng certificate không tương thích.
- Cố cài version thấp hơn bản đã cài khi hệ thống chặn downgrade.
- Native ABI không hỗ trợ hoặc thiếu feature yêu cầu.
- Dung lượng thiếu, storage policy hoặc user restrictions.
- Đang cài một split APK riêng lẻ thiếu base/dependencies.

**Không hướng dẫn QA “uninstall trước rồi cài” như mặc định**: uninstall thường xóa app-private data, gồm Room, outbox pending và trạng thái phiên; điều đó phá testcase **nâng cấp giữ dữ liệu**.

## 14. Phân biệt cài mới và cập nhật tại chỗ

| Hành động | Dữ liệu Room | Tính năng cần kiểm |
|---|---|---|
| Cài app lần đầu sau khi chưa có package | DB được tạo theo schema hiện hành. | First-run, account, permissions. |
| `adb install -r` cùng package và signer hợp lệ | Thường giữ app-private data. | Room migration, session/outbox continuity, WorkManager reschedule. |
| Update qua Google Play | Giữ data theo Android update model khi phù hợp. | Play-signed identity, version progression, splits/delivery, DB migration. |
| Uninstall rồi cài lại | Thường xóa app-private data; có thể có cơ chế backup/restore riêng. | First-run/restore, **không** thay migration test. |
| Đổi `applicationId` | Là package khác, không phải bản update của package cũ. | Onboarding/di chuyển dữ liệu nếu sản phẩm hỗ trợ. |
| Cài APK cùng ID nhưng signer không tương thích | Thường bị từ chối update, dữ liệu không tự chuyển sang APK mới. | Chứng chỉ upload vs app signing vs debug. |

**Nếu đang test dữ liệu thật hoặc pending sync thật**, sao lưu/chuẩn bị dữ liệu giả và thiết bị thử riêng; không tự xóa app người dùng để né lỗi ký.

## 15. “Ký app” là gì và bảo vệ điều gì?

Android yêu cầu các APK cài đặt được ký bằng chữ ký số hợp lệ. Chữ ký đóng vai trò:

- Giúp hệ thống kiểm tra **tính toàn vẹn** của package.
- Dùng **định danh signer** trong cơ chế cập nhật: APK mới phải đáp ứng yêu cầu tương thích signing identity/lineage của nền tảng và lịch sử app.
- Có liên hệ với một số permission/security relationships mà hệ điều hành quản lý.

Chữ ký **không tự chứng minh** app không chứa mã độc, không có bug hoặc được Google kiểm duyệt. Một chữ ký hợp lệ từ key bất kỳ không có nghĩa APK thuộc đúng nhà phát triển bạn kỳ vọng; cần so **certificate fingerprint tin cậy**.

**Không nhầm:** app signing là cơ chế về **tính xác thực và cập nhật package**, còn OAuth/session token, HTTPS/TLS và Room encryption giải quyết các bài toán bảo mật khác nhau.

## 16. Ba loại khóa/cert quan trọng

| Khái niệm | Nằm ở đâu/ai quản lý | Được dùng cho | Có nên công khai? |
|---|---|---|---|
| **Debug key** | Android SDK/Android Studio tạo trên máy phát triển (hoặc môi trường CI). | Ký debug APK cho local testing. | Private key không chia sẻ; không làm identity Play. |
| **Upload key** | Developer/CI phát hành giữ bí mật khi dùng Play App Signing. | Ký `.aab` (hoặc artifact upload theo quy trình) để Play xác minh nguồn upload. | **Không** công khai private key/mật khẩu. Có thể chia sẻ public certificate khi cần. |
| **App signing key** | Play App Signing quản lý cho app Play sau khi enroll; hoặc nhà phát triển tự quản lý ở kênh khác. | Ký các APK cuối được cài lên máy từ Play. | **Không** công khai private key. Public certificate/fingerprint có thể được dùng để xác minh. |

**Không đồng nhất upload key với app signing key.** Chúng có thể trùng trong một số cấu hình/đường chuyển tiếp, nhưng mô hình tách riêng là lựa chọn an toàn, và việc Play ký APK phát hành bằng app signing key mới là điểm phải hiểu.

## 17. Play App Signing: upload được xác minh, APK phân phối được ký lại

```mermaid
sequenceDiagram
    participant DEV as Release CI
    participant PLAY as Google Play
    participant SIGN as Play App Signing
    participant USER as Tester device
    DEV->>DEV: Build AAB release
    DEV->>DEV: Sign bundle with upload key
    DEV->>PLAY: Upload signed AAB
    PLAY->>PLAY: Validate package/version/policy
    PLAY->>SIGN: Generate device-specific APKs
    SIGN->>SIGN: Sign APKs with app signing key
    PLAY->>USER: Deliver/install compatible APKs
    USER-->>DEV: Verify release behavior through test track
```

Với ứng dụng mới trên Google Play, Play App Signing là một phần của quy trình phát hành. Có ngoại lệ lịch sử cho ứng dụng cũ đã phát hành tự ký APK trước các thay đổi yêu cầu.

Lợi ích:

- Quản lý app signing key trong hệ thống của Play.
- Tách key dùng **upload** khỏi key dùng **ký APK cài đặt**.
- Tạo APKs theo cấu hình thiết bị từ AAB.
- Hỗ trợ quy trình quản lý/khôi phục upload key và key upgrade theo khả năng Play.

**Một upload key bị mất** có thể có quy trình reset khi app đã enroll Play App Signing. **App signing key** không thể được xem như một file có thể lấy lại từ Play Console để tùy ý dùng; việc upgrade/rotation theo quy trình riêng và khả năng tương thích Android cần nghiên cứu kỹ.

## 18. Upload certificate fingerprint khác app signing certificate fingerprint

Một app Play thường có hai public certificate fingerprints:

```text
Upload certificate (minh họa):
  SHA-256: UPLOAD-KEY-FINGERPRINT

App signing certificate (minh họa):
  SHA-256: APP-SIGNING-KEY-FINGERPRINT
```

Đây chỉ là **ký hiệu**, không phải hash thực.

- Upload certificate giúp Google Play nhận diện artifact upload đúng.
- App signing certificate đại diện cho **APK thực cài từ Play**.
- Nếu bên thứ ba yêu cầu SHA-1/SHA-256 certificate fingerprint cho app **người dùng cài qua Play** (ví dụ một số SDK/identity integrations), phải xác định họ cần **app signing certificate**, không tự lấy upload certificate.
- Debug APK có thể mang fingerprint thứ ba, nên cấu hình test backend/API providers có thể cần đăng ký riêng theo chính sách của nhà cung cấp.

Không đưa private key hoặc mật khẩu vào issue/email để “gửi SHA-256”. Public certificate/fingerprint có thể chia sẻ theo nhu cầu, private key thì không.

## 19. Chữ ký cập nhật: “cùng applicationId” vẫn chưa đủ

Ví dụ:

```text
Đã cài từ Play:
  applicationId = com.example.notes
  versionCode = 7
  signer = Play App Signing key P

Developer build local:
  applicationId = com.example.notes
  versionCode = 8
  signer = Upload key U (U != P)
```

`adb install -r` của APK local đó **không mặc nhiên cập nhật được** bản Play đã cài vì signer không tương thích. Một lỗi thường gặp là `INSTALL_FAILED_UPDATE_INCOMPATIBLE` hoặc thông báo về signing certificates.

**Không giải quyết bằng cách uninstall trên thiết bị đang giữ dữ liệu quan trọng.** Để thử cập nhật Play→Play, upload AAB lên test track và cập nhật qua Play; để thử update local, dùng một chuỗi APK ký bằng **cùng local test key** hoặc build flavor có application ID khác, đảm bảo hai testcase độc lập.

Có cơ chế **key rotation/lineage** trong Android và Play-managed key upgrade, nên không viết “mọi chữ ký khác vĩnh viễn không thể update” một cách tuyệt đối. Tuy nhiên rotation là quy trình chính thức có ràng buộc phiên bản Android, không phải cách tùy tiện thay keystore.

## 20. VersionCode, versionName và package identity

Ví dụ cấu hình:

```kotlin
android {
    defaultConfig {
        applicationId = "com.example.notes"
        versionCode = 8
        versionName = "0.9.1"
    }
}
```

- `applicationId`: định danh package phân phối; có ảnh hưởng quyết định đến app update/installation.
- `versionCode`: số nguyên máy/Play sử dụng để phân biệt trình tự bản build; khi upload bản mới theo quy trình Play, thường phải **tăng** so với bản đã phát hành theo policy.
- `versionName`: chuỗi hiển thị cho người dùng, không nên dùng làm số thứ tự kỹ thuật.
- Chữ ký, manifest, minSdk/targetSdk, yêu cầu thiết bị và trạng thái rollout cũng ảnh hưởng khả năng phát hành/cài đặt.

Một build `versionName=1.0` không nhất thiết mới hơn `versionName=0.9.9` nếu `versionCode` thấp hơn. Và một app có `versionCode` cao hơn nhưng signer sai vẫn không cập nhật được bản cũ.

**Quy tắc đóng gói nên chốt trước khi đưa AAB lên Play**: correct application ID, monotonic versionCode, release track, signing config, release artifact identity.

## 21. Play App Signing upload key bị mất và app signing key khác nhau thế nào?

**Tình huống A: mất upload key** khi ứng dụng đã sử dụng Play App Signing và đăng ký upload certificate:

- Không đơn giản tạo key mới rồi upload tiếp ngay; Play sẽ từ chối khi certificate upload không khớp.
- Theo quy trình Play Console hiện hành, chủ sở hữu app có thể **yêu cầu reset upload key**, đăng ký certificate mới và tiếp tục upload hợp lệ sau khi được xử lý.
- Việc reset upload key **không tự đổi app signing key** dùng để ký APK đang cài của người dùng.
- Phải giữ quyền Play Console phù hợp, kiểm security incident và theo dõi mọi artifact cũ/đã ký.

**Tình huống B: app signing key bị lộ/cần nâng cấp**:

- Không xử lý giống “reset upload key”.
- Kiểm quy trình **app signing key upgrade/rotation** của Play, phiên bản Android và khả năng cập nhật của app cũ.
- Với app phân phối ở nhiều cửa hàng bằng cùng key, cần đánh giá chiến lược signing đa kênh.
- Không tự giả định Play có thể xuất private app signing key cho bạn.

**Kết luận:** upload key dùng để **xác minh thứ bạn đưa lên Play**, app signing key quyết định **danh tính APK nhận được trên máy người dùng**.

## 22. Ký debug APK và release APK khác nhau

Android Studio/AGP thông thường tự ký debug build bằng certificate dành cho phát triển. File debug APK thường có thể cài ngay.

**Release APK** phân phối trực tiếp cần:

1. Tạo hoặc sử dụng đúng keystore/private key đã được tổ chức kiểm soát.
2. Build release variant, cấu hình code shrinking/obfuscation nếu dự án sử dụng.
3. Align/sign với quy trình công cụ phù hợp (AGP có thể làm tự động khi đã cấu hình signing).
4. Verify chữ ký APK và metadata trước khi đưa cho tester hoặc kênh ngoài Play.
5. Đảm bảo cùng signer identity với bản đang cài nếu kiểm nâng cấp tại chỗ.

Khi dùng `apksigner` thủ công, **không chỉnh sửa APK sau khi ký** vì thay đổi byte có thể làm chữ ký vô hiệu. Với công cụ đóng gói thủ công, quy trình thông thường là **zipalign trước, ký APK sau**, hoặc để AGP quản lý.

**Không dùng release APK chưa ký** làm vật thay thế chỉ vì nó tên `app-release.apk`.

## 23. Cách ký AAB và vì sao không dùng apksigner cho bundle

Đối với bundle để upload Play:

- AAB phải được **ký bằng key upload hợp lệ** theo Play App Signing configuration.
- Có thể dùng Android Studio **Build → Generate Signed Bundle / APK → Android App Bundle**.
- Có thể cấu hình signing trong Gradle để `bundleRelease` tạo signed AAB.
- Khi cần ký bundle ở bước riêng, tài liệu Android chỉ cách dùng **`jarsigner`**; `apksigner` là công cụ **ký và verify APK**, **không dùng để ký `.aab`**.

Ví dụ **kiểm tra** chữ ký bundle đã có, không tạo key:

```bash
jarsigner -verify -verbose -certs app/build/outputs/bundle/release/app-release.aab
```

Ví dụ kiểm tra APK:

```bash
apksigner verify --verbose --print-certs app/build/outputs/apk/debug/app-debug.apk
```

Các công cụ phải được cài tương ứng với JDK/Android SDK Build Tools. Lệnh `apksigner` có thể cần path tuyệt đối hoặc từ thư mục Build Tools trong `ANDROID_HOME`; không mặc định command luôn sẵn trên PATH.

**Verify bundle signature** chỉ xác nhận tính hợp lệ ở tầng JAR signing của bundle. Nó **không chứng minh** Play đã chấp nhận package, App Signing enrollment đúng, policy hợp lệ hay APKs Play-generated chạy tốt.

## 24. Quản lý secrets signing trên local và CI

Một release pipeline cần bảo vệ:

- File keystore `.jks`/`.keystore`: **private key** dùng ký upload hoặc direct APK.
- Store password, key password, alias (alias thường không bí mật nhưng nên quản lý nhất quán).
- Play Developer API service account credentials nếu tự động hóa upload.
- Các biến môi trường và log job có thể vô tình in secrets.
- Signing configuration và khả năng dùng key khi PR từ fork chưa tin cậy.

**Không commit keystore/private key/mật khẩu vào Git**; không đưa mật khẩu vào `build.gradle.kts`, `gradle.properties` được commit, shell command history, CI artifact hoặc issue. Dùng secret manager/CI protected environments và runner tin cậy.

Một sơ đồ quyền:

```mermaid
flowchart TD
    PR["PR from contributor / fork"] --> CHECK["Build + lint + unit tests"]
    CHECK --> NOSECRET["No signing secrets / read-only permissions"]
    MAIN["Reviewed & approved revision"] --> RELEASE["Protected release workflow"]
    RELEASE --> SECRET["Upload key from secret store"]
    SECRET --> SIGN["Sign AAB"]
    SIGN --> VERIFY["Verify artifact + hash + version"]
    VERIFY --> APPROVE["Approval + Play test track"]
```

**Nguyên tắc:** CI kiểm PR và CI phát hành **không phải cùng trust boundary**. Không cho mã PR không tin cậy chạy với Play publishing credentials/keystore private key.

## 25. Mẫu cấu hình Gradle signing không chứa mật khẩu trong source

Ý tưởng Kotlin DSL để giải thích trường hợp **secret chỉ được cấp trong job release**:

```kotlin
// Trong build.gradle.kts của module Android app.
// Đây là đoạn hướng dẫn rút gọn, cần tích hợp theo AGP phiên bản đang dùng.
val keystorePath = providers.environmentVariable("UPLOAD_KEYSTORE_PATH").orNull
val keystorePassword = providers.environmentVariable("UPLOAD_STORE_PASSWORD").orNull
val keyAliasValue = providers.environmentVariable("UPLOAD_KEY_ALIAS").orNull
val keyPasswordValue = providers.environmentVariable("UPLOAD_KEY_PASSWORD").orNull

android {
    // Chỉ tạo signing config nếu đủ 4 biến.
    // Debug PR không cần secrets release.
    if (
        !keystorePath.isNullOrBlank() &&
        !keystorePassword.isNullOrBlank() &&
        !keyAliasValue.isNullOrBlank() &&
        !keyPasswordValue.isNullOrBlank()
    ) {
        signingConfigs.create("playUpload") {
            storeFile = file(keystorePath)
            storePassword = keystorePassword
            keyAlias = keyAliasValue
            keyPassword = keyPasswordValue
        }
        buildTypes.getByName("release") {
            signingConfig = signingConfigs.getByName("playUpload")
        }
    }
}
```

**Hạn chế và bắt buộc khi triển khai thật:**

- Đây là **minh họa conditional signing**; cần kiểm AGP DSL, module và Gradle/Kotlin versions của project.
- Job release phải **FAIL rõ ràng** nếu thiếu bất kỳ secret nào, không được xuất unsigned AAB rồi tự gọi là thành công.
- Kiểm đầu ra có chữ ký, certificate và artifact hash; tránh vô tình ký bằng debug key.
- Không in giá trị biến môi trường/Gradle properties vào logs hoặc upload artifacts.
- Secret file có thể được dựng tạm từ vault, phải xử lý quyền file/cleanup và kiểm runner.
- Tham chiếu `providers.environmentVariable` không làm cho PR từ fork an toàn nếu job của PR vẫn được cấp secrets; bảo vệ tại **workflow permission boundary** là quan trọng nhất.

Để giảm độ phức tạp, Android Studio Generate Signed Bundle/APK trên máy release được quản lý cũng là lựa chọn hợp lệ cho nhóm nhỏ nếu có quy trình bảo vệ keys.

## 26. Tạo AAB thử nghiệm không cần upload Play

Nếu chỉ muốn **xem nội dung bundle** và tạo bộ APK local, có thể build:

```bash
./gradlew :app:bundleDebug
```

Kết quả mẫu:

```text
app/build/outputs/bundle/debug/app-debug.aab
```

Bundle debug được dùng với `bundletool` để test local APK generation/installation; nó **không phải release artifact** dù đuôi `.aab` giống nhau. Debuggable flag, signing key, minification và dependencies có thể khác release.

Khi cần test gần release, tạo `bundleRelease` được ký phù hợp hoặc một variant release-like riêng. Không phát hành nhầm debug AAB lên Play vì tên file là bundle.

## 27. bundletool: công cụ tạo APK set từ AAB

Ví dụ giả định đã có `bundletool.jar` phiên bản phù hợp và `app-release.aab` ở working directory:

```bash
java -jar bundletool.jar build-apks --bundle=app-release.aab --output=local-test.apks
```

Lệnh tạo `local-test.apks`, **không phải APK đơn**.

Nếu không truyền signing parameters khi tạo APK set, `bundletool` có thể dùng **debug key** để ký APKs local. Điều đó tiện cho môi trường test nhưng **không tương đương app signing identity của Google Play**.

Để test cập nhật/chữ ký sát release, cần chọn keystore và signing options phù hợp, theo hướng dẫn `bundletool`. **Không đặt password rõ trong command-line arguments** khi scripts/logs có thể lưu lại chúng; tham khảo cách dùng input/password files được bảo vệ hoặc secret handling của build environment.

## 28. Cài bộ APKs đúng cấu hình thiết bị

Sau khi đã tạo `local-test.apks`:

```bash
java -jar bundletool.jar install-apks --apks=local-test.apks
```

`bundletool` sẽ chọn bộ split APK tương ứng với thiết bị được kết nối và dùng cơ chế cài đặt Android thích hợp. Nếu có nhiều thiết bị, chỉ định `--device-id` theo document/version của công cụ.

Không dùng:

```bash
adb install local-test.apks
adb install app-release.aab
```

Hai lệnh trên **không đúng định dạng đầu vào** của `adb install`. `adb install` cần APK cài trực tiếp phù hợp; để cài bundle đã chia split, dùng `bundletool install-apks` (hoặc cơ chế cài nhiều APK chuẩn với đúng set).

**Điểm cần ghi lại:** thiết bị/API, ABI, density, ngôn ngữ, bộ APK đã chọn, chứng chỉ được ký, app version và kết quả cài. Nếu app có dynamic feature module, kiểm thêm delivery state.

## 29. Tạo bộ APK cho thiết bị cụ thể

`bundletool` có thể lấy thông số thiết bị:

```bash
java -jar bundletool.jar get-device-spec --output=device-spec.json
```

Sau đó tạo APK set theo cấu hình:

```bash
java -jar bundletool.jar build-apks --bundle=app-release.aab --output=device-specific.apks --device-spec=device-spec.json
```

Hoặc khi thiết bị đang kết nối:

```bash
java -jar bundletool.jar build-apks --bundle=app-release.aab --output=connected-device.apks --connected-device
```

Các lệnh chỉ **minh họa cú pháp**. Nếu output đã tồn tại, công cụ có thể từ chối ghi đè; chọn tên output mới hoặc dùng option hợp lệ theo version.

`device-spec.json` chứa thông tin cấu hình thiết bị chứ không phải private key. Tuy vậy, vẫn chỉ chia sẻ thông tin phần cứng/thiết bị khi phù hợp quyền riêng tư.

## 30. Tạo universal APK để cài thử nhanh

Ví dụ:

```bash
java -jar bundletool.jar build-apks --bundle=app-release.aab --output=universal-set.apks --mode=universal
```

Archive `universal-set.apks` chứa một universal APK tương ứng (được ký theo cấu hình local build-apks); file `.apks` **vẫn không phải APK để adb install trực tiếp**.

Có thể dùng:

```bash
java -jar bundletool.jar install-apks --apks=universal-set.apks
```

Nếu thực sự cần phân phối một `universal.apk` riêng, cần giải nén đúng entry từ archive, giữ nguyên APK đã ký và verify trước khi share. Không chạy zipalign/sửa APK **sau** khi ký rồi nghĩ chữ ký vẫn còn hợp lệ.

**Trade-off:** universal APK thuận tiện QA, nhưng thường lớn hơn device-targeted delivery và không thay thế thử nghiệm Play test track/splits/on-demand modules.

## 31. So kích thước đúng: AAB size không phải Play download size

Có ít nhất bốn số **khác nhau**:

1. **AAB file size:** kích thước bundle upload chứa mã/tài nguyên cho nhiều cấu hình.
2. **Universal APK size:** APK chung chứa nhiều cấu hình, phục vụ cài thuận tiện.
3. **Device-targeted compressed download size:** kích thước các APKs người dùng cụ thể phải tải.
4. **Installed/on-disk size:** sau giải nén/install, kèm native libs/compiled artifacts/cache theo OS.

Ví dụ **số giả định**:

| Loại | Dung lượng giả định |
|---|---:|
| AAB upload | 38 MB |
| Universal APK | 45 MB |
| Thiết bị X tải base + splits | 24 MB |
| Dung lượng app sau cài, chưa tính user data | 61 MB |

**Không kết luận** “AAB 38 MB, vậy người dùng tải 38 MB”. Một APK có thể bị nén khác với bundle, và dữ liệu sau cài khác cả hai.

Để đánh giá download size, dùng công cụ ước lượng APK sets/Play Console download size report theo cấu hình thiết bị; không dùng mỗi `ls -lh app-release.aab`.

## 32. Tài nguyên ngôn ngữ và ABI có thể làm bản Play khác APK cài thử

Ví dụ:

- Dev build universal APK có cả tiếng Việt và tiếng Nhật.
- Play delivery chỉ gửi language resources theo cài đặt thiết bị.
- Người dùng đổi ngôn ngữ trong app sang tiếng Nhật khi thiết bị đang đặt tiếng Việt.
- Nếu app tự quản lý ngôn ngữ mà không xử lý tải resource bổ sung, màn có thể thiếu chuỗi hoặc hành vi khác.

Android có cấu hình để điều chỉnh language split và cơ chế tải resource, phụ thuộc kiến trúc/AGP. **Không tắt toàn bộ splits chỉ vì một testcase lỗi** mà chưa cân nhắc kích thước download/behavior.

Tương tự với native libraries: QA phải test ABI thực có `.so` phù hợp. Nếu chỉ test một emulator x86_64 nhưng Play cài trên arm64, native crash có thể xuất hiện riêng.

## 33. Dynamic features/on-demand và offline

Nếu Sổ Tay dùng feature module “Xuất PDF” được tải theo yêu cầu:

```text
Cài base từ Play khi online.
Người dùng vào Export.
Feature chưa có.
App yêu cầu download/install module.
Thiết bị mất mạng.
Feature download thất bại/tạm dừng.
App cần thông báo và cho thử lại.
```

Một universal APK có thể đóng gói feature theo quy tắc khác; nó **không tự chứng minh** on-demand delivery path. Cần test với `bundletool --local-testing` khi phù hợp và qua **Play test track** để xác minh đường phân phối thực.

**Không đặt đường truy cập Room/outbox quan trọng vào dynamic feature có thể chưa được tải** nếu app cần offline core note functionality; thiết kế module dependencies theo yêu cầu sản phẩm.

## 34. Các ký hiệu ký APK: v1, v2, v3, v4 không phải bốn app khác nhau

Android có các **APK Signature Schemes** theo các thế hệ Android. Việc có scheme nào, minSdk/targetSdk nào và công cụ ký tương ứng tùy build/signing configuration.

- Chữ ký APK cần được Android phiên bản mục tiêu hỗ trợ/verify.
- `apksigner verify` giúp xem APK đã ký đúng trên tập Android API được khai báo.
- `apksigner sign` phục vụ APK, **không** ký AAB.
- Không tự thay đổi APK bytes sau signing.
- Key rotation/lineage là vấn đề chuyên biệt, không đơn giản “đổi SHA-256 tùy ý”.

**Không cần tự viết signing scheme** trong ứng dụng Kotlin; dùng AGP/Android SDK tools và quản trị khóa đúng.

## 35. Kiểm manifest, version và certificate trước khi giao QA

Một bộ bước kiểm tra artifact:

```text
1. Build commit SHA / Gradle task đúng variant
2. Artifact path và sha256 checksum
3. applicationId chính xác
4. versionCode/versionName đúng
5. minSdk/targetSdk theo release policy hiện tại
6. debuggable flag đúng (release phải theo chính sách)
7. APK/AAB signing certificate đúng mục đích
8. Permissions/exported components không phát sinh bất ngờ
9. Native ABI/language/density support phù hợp
10. Play Console checks / test track upload result
```

Không gửi file signing keystore chỉ để reviewer kiểm certificate: dùng **public fingerprint** và artifact đã ký. Nếu artifact thay đổi một byte, hash thay đổi; hash được ghi vào release manifest/report để đối chiếu test và phát hành.

## 36. Dùng APK Analyzer và bundletool inspect

Công cụ Android Studio **Analyze APK** giúp kiểm manifest/resources/DEX/native libs của APK và một số metadata từ AAB. `bundletool` có lệnh validate/dump để phân tích bundle theo hỗ trợ của version.

Ví dụ kiểm bundle:

```bash
java -jar bundletool.jar validate --bundle=app-release.aab
```

Ví dụ kiểm APK signature:

```bash
apksigner verify --print-certs app-release.apk
```

**Không đồng nhất:** `bundletool validate` kiểm cấu trúc bundle, không xác minh **toàn bộ** Play Console/policy/release tracking; `apksigner verify` kiểm APK signature, không kiểm business logic hay backend.

Để xem signer của **APK thực từ Play**, đối chiếu certificate fingerprint của package được phân phối với **app signing certificate trong Play Console**; local bundle signing fingerprint thường là **upload certificate**.

## 37. Play internal testing khác việc gửi APK trực tiếp

**Gửi APK trực tiếp**:

- Tester nhận file APK ký phù hợp, cài bằng Android installer/ADB.
- Không bắt buộc tham gia Play testing track.
- Không tự kiểm đường Play App Signing/optimized APK delivery.
- Nếu APK cùng application ID nhưng ký khác Play, có thể không update đè được bản Play.

**Play internal testing**:

- Developer upload **signed AAB** đúng app/version/track.
- Play xử lý app signing/delivery, tester tham gia đúng list/opt-in.
- Tester cài/cập nhật qua **Google Play**, gần hơn với production distribution.
- Có thể phát hiện issue về Play-generated splits, version continuity, signing identity và entitlement.

Một cơ chế khác là **Internal App Sharing** của Play Console: được dùng chia sẻ build nhanh, nhưng có **quy tắc cấp quyền/chữ ký/đường cài khác**; **không đồng nhất nó với internal testing track** khi báo cáo QA.

## 38. Quy trình Play test track an toàn cho bản Sổ Tay beta

Một quy trình mẫu:

1. Merge commit đã review; chạy CI Kotlin compile, Android Lint, unit tests.
2. Tạo signed **release AAB** bằng upload key đúng, từ **trusted release workflow**.
3. Kiểm đúng `applicationId`, `versionCode`, min/target SDK policy, signing certificate, checksum.
4. Upload AAB lên **Play internal testing** hoặc closed testing theo mức độ QA được chọn.
5. Xem kết quả validation, warnings/errors và device compatibility trong Play Console.
6. Cấp quyền/opt-in testers đúng nhóm, chia sẻ link chính thức.
7. Tester cài **bằng Google Play**, không cài một local APK khác rồi báo “đã test Play”.
8. Kiểm app start, Compose screens, Room/offline outbox, login/session, WorkManager retry, notification/permissions.
9. Tester đang có bản trước **cập nhật trực tiếp** để kiểm DB migrations và dữ liệu pending tồn tại.
10. Ghi device, OS, ABI, app version, build hash và kết quả; chỉ sau khi QA đạt mới đề xuất tăng phạm vi rollout.

**Không upload production/chuyển track** chỉ vì một dòng `bundleRelease SUCCESS`. Play có các yêu cầu về app content, chính sách, target SDK, đăng ký tester/điều kiện tài khoản; kiểm Play Console/docs tại thời điểm phát hành.

## 39. Local bundletool vs Play track: so sánh coverage

| Điều kiện | Debug APK qua ADB | AAB qua bundletool local | AAB qua Play test track |
|---|---|---|---|
| Dễ debug/attach IDE | Tốt. | Tùy variant/flags. | Hạn chế hơn nếu release non-debuggable. |
| Kiểm Android package install | Có. | Có, sau khi tạo APK set. | Có. |
| Kiểm ABI/density/language splits | Có giới hạn với một APK đơn. | **Có**, theo device spec. | **Có**, qua Play delivery. |
| Kiểm Play App Signing thực | **Không**. | **Không**, thường local signing. | **Có**. |
| Kiểm eligibility/test track | Không. | Không. | **Có**. |
| Kiểm update từ bản Play cũ | Không đủ nếu signer khác. | Không đủ nếu signer khác. | **Có**, dùng đúng app/track. |
| Kiểm Room logic/offline | Có nếu setup đúng. | Có nếu setup đúng. | Có trong đường phát hành thực. |
| Kiểm release R8/flags | Không với debug. | Có nếu AAB là release-like. | Có nếu AAB release. |
| Kiểm on-demand Play delivery | Không đầy đủ. | Mô phỏng local một phần. | **Đường thực tế**. |

Ba phương án **bổ sung cho nhau**. Không nên bỏ debug APK vì nó nhanh, cũng không nên bỏ Play track vì test local không bao phủ toàn bộ distribution.

## 40. Một lỗi thực tế: tester cài Play bản cũ, developer đưa release APK local

Thiết bị có:

```text
Play install:
  package = com.example.notes
  versionCode = 7
  signer = P (app signing certificate)
  Room A/N01 = "Kế hoạch A"
  Pending outbox R1
```

Developer đưa APK local:

```text
Local APK:
  package = com.example.notes
  versionCode = 8
  signer = U (upload certificate)
```

Nếu P ≠ U và không có signing lineage hợp lệ, installer từ chối update.

**Điều không nên làm:** “Gỡ bản Play để cài APK local” trên máy có dữ liệu thử quan trọng. Gỡ app khiến Room/outbox bị xóa theo quy trình hệ thống thông thường, khiến **không còn bài test migration/pending sync**.

**Cách đúng:** tạo AAB versionCode 8 ký upload key U, upload vào Play test track rồi để tester update từ Play; Play sẽ ký APK phân phối bằng P. Hoặc dùng application ID riêng với key riêng để test local mà không đụng bản Play.

**Một lỗi ký là lỗi packaging/install identity**, không phải lỗi Room hoặc Kotlin. Nhưng cách “sửa tắt” lỗi ký bằng uninstall có thể **che lỗi dữ liệu** và tạo kết luận QA sai.

## 41. Kiểm thử nâng cấp phải giữ Room và outbox qua cùng package

Trong ứng dụng Sổ Tay offline-first, một bản cập nhật không chỉ thay code/UI. Nó có thể mang theo:

- Room schema migration.
- DataStore preferences và session/account state.
- WorkManager database và pending/background jobs.
- Files/attachments nằm trong app-private storage.
- Notification/channel/deep link configuration.
- Quy tắc API/serialization và idempotency của outbox.

Bộ fixture **cố ý đặt hai tài khoản cùng có noteId N01**:

| Trường | Account A | Account B |
|---|---|---|
| Account scope | A | B |
| Note key | (A,N01) | (B,N01) |
| Title trước update | “Kế hoạch A” | “Báo cáo B” |
| Pending outbox | R1: update A/N01 | Không có |
| Local state | Chưa ACK server | Đã đồng bộ |

Quy trình test update **giữ data**:

1. Cài **bản cũ** với đúng app ID/chữ ký theo đường sẽ kiểm; seed A/N01, B/N01 và pending R1.
2. Không uninstall, không clear storage.
3. **Cập nhật tại chỗ** lên bản mới cùng signing identity hợp lệ: nếu app phát qua Play, dùng **Play test track** theo đúng đường.
4. Mở app, cho Room migration chạy và kiểm cả hai owner vẫn có N01 đúng title.
5. Kiểm outbox R1 còn owner=A, commandId=R1, frozen payload/sequence đúng.
6. Login A khi được phép, cấp network, cho WorkManager retry với đúng credential A.
7. Server ACK đúng R1, không update B/N01; app không tạo R9 trùng.
8. Thử cold restart và offline reopen sau update, đảm bảo UX Compose/Room/Flow ổn định.

**Không biến test update thành fresh-install test** bằng cách gỡ app lúc lỗi ký. Nếu không thể update do signer mismatch, phải ghi rõ **PACKAGING BLOCKER**, không tự thay đổi mục tiêu kiểm thử.

## 42. Đừng nhầm app ID suffix với dữ liệu của cùng một ứng dụng

Ví dụ:

```text
Debug flavor:
  applicationId=com.example.notes.debug
  Room DB=/data/user/0/com.example.notes.debug/databases/...

Play release:
  applicationId=com.example.notes
  Room DB=/data/user/0/com.example.notes/databases/...
```

Hai app ID là **hai sandbox khác nhau**, có thể cài song song. Nhưng:

- Không có cập nhật dữ liệu tự động từ debug DB sang release DB.
- Một screenshot khi debug có notes A/B **không chứng minh** release DB có notes ấy.
- Một feature dùng ContentProvider authority hardcode có thể xung đột khi cài cả hai variants.
- Deep link, Firebase/OAuth clients và notifications cần cấu hình cho đúng package/certificate.
- Nếu reviewer test migration của release, phải bắt đầu từ **bản release cũ với cùng ID**, không từ debug có suffix.

**Bài học:** `applicationIdSuffix` hữu ích để bảo vệ bản Play đang cài khi QA thử song song, nhưng chính vì là package khác nên **không phải đường test upgrade release→release**.

## 43. WorkManager sau cập nhật: dữ liệu bền và lịch chạy không đồng nghĩa

Sổ Tay có outbox command R1 đã commit trước khi update. Một sai lầm là chỉ kiểm `WorkInfo.SUCCEEDED` sau update rồi tuyên bố dữ liệu đã được đồng bộ.

Các tầng cần đối chiếu:

| Tầng | Dữ liệu cần đúng sau update |
|---|---|
| Room notes | A/N01, B/N01 theo owner và schema mới. |
| Room outbox | R1 thuộc A, status/sequence còn đúng. |
| WorkManager | Job được reschedule/khởi chạy khi constraints cho phép, không bị tạo vô hạn vì startup. |
| HTTP | R1 được gửi bằng token của A, idempotency key R1 giữ nguyên. |
| Backend | Một hiệu lực R1, không ghi nhầm B. |
| UI Compose | “Đã lưu trên máy” khi pending, “Đã đồng bộ” chỉ sau ACK đầy đủ. |

Trong một số trường hợp WorkManager sẽ xử lý công việc chưa chạy khi tiến trình được khởi động lại, nhưng việc có job còn tồn tại phụ thuộc enqueue, persistence, constraints và tình huống update. **Thiết kế reconciliation quét outbox** để không phụ thuộc hoàn toàn vào việc enqueue không hề thất bại sau Room commit.

Không lẫn **không cài được vì signing mismatch** với **cài được nhưng không sync vì WorkManager/credential bug**; đó là hai ranh giới khác nhau.

## 44. Tương thích thiết bị: ABI, SDK, mật độ và tài nguyên

Một AAB có thể upload thành công nhưng một số thiết bị vẫn không nhận được APK phù hợp hoặc app chạy lỗi nếu cấu hình sai.

Bộ câu hỏi:

- `minSdk` có loại bỏ một phần thiết bị tester không?
- `targetSdk` và permission/runtime behavior có thay đổi so bản cũ không?
- Có native `.so` cho ABI của máy không?
- Native libraries trong base/feature có được phân phối đúng không?
- Language resources xuất hiện đủ khi đổi ngôn ngữ trong app?
- Density-specific drawables/fonts đúng trên màn nhỏ, tablet/large screen?
- Dynamic module chỉ dùng khi đã tải và đã được xác minh?
- Release shrink/R8 có bỏ những class cần reflection/serialization/DI không?
- Có permission/component chỉ tồn tại trong manifest variant debug?
- Ứng dụng có cần Play services/Play-dependent APIs ở bối cảnh thiết bị đang test không?

**Đường verify hợp lý:** chọn thiết bị thật/emulator đại diện, tạo `.apks` theo device spec để kiểm split local, sau đó **cài từ Play test track** để kiểm đường phân phối thực.

## 45. Release-only issues: R8, resources, Compose và Room

Một bản debug APK có thể chạy trơn tru, nhưng AAB release gặp lỗi vì:

1. **R8/minification:** Reflection/Kotlin serialization/JSON adapter hoặc DI cần rules phù hợp.
2. **Resource shrink:** resource được tham chiếu động bị tối ưu hóa sai.
3. **Manifest merging:** provider authority, permission/exported config khác giữa variants.
4. **BuildConfig/feature flags:** release bật logic hoặc backend endpoint khác.
5. **API signing fingerprints:** bên thứ ba nhận debug/upload certificate nhưng không nhận app signing certificate của Play.
6. **Dynamic delivery:** code/tài nguyên của module chưa được tải lúc app truy cập.
7. **Native ABI:** thiết bị nhận bộ thư viện khác so emulator.
8. **Room migration:** schema mới chạy từ app update, không được test trong fresh install.
9. **Network security config:** debug cho phép endpoint/test certificate nhưng release không.
10. **Startup/WorkManager initialization:** behavior/constraints khác khi cài qua Play.

**Không “sửa release” bằng cách tắt R8 toàn cục rồi coi như xong** nếu chưa xác định nguyên nhân. Có thể tạm khoanh phạm vi để điều tra, sau đó bổ sung keep rules/correct configuration và regression tests cho đúng release artifact.

## 46. CI/CD: artifact provenance quan trọng hơn tên file

Một release record phải đủ thông tin tái lập:

```yaml
releaseCandidate:
  name: "SOTAY-BETA-008"           # Minh họa
  commitSha: "<source-commit-sha>"
  gradleWrapper: "<verified-version>"
  agpVersion: "<actual-version>"
  variant: "release"
  applicationId: "com.example.notes"
  versionCode: 8
  versionName: "0.9.1"
  artifactType: "AAB"
  artifactPath: "app/build/outputs/bundle/release/app-release.aab"
  sha256: "<artifact-file-sha256>"
  signingRole: "UPLOAD_KEY"
  uploadCertFingerprint: "<public-fingerprint>"
  playTrack: "internal"
  testBuildArtifact: "<play-generated-install-reference>"
  checks:
    kotlinCompile: "PASS"
    androidLint: "PASS"
    unitTests: "PASS"
    roomMigration: "PASS"
    deviceSmoke: "PASS"
```

Toàn bộ giá trị chỉ là **mẫu**. File artifact chỉ được xem là cùng bản với artifact đã QA khi kiểm **hash, commit, configuration, signing, version và đường phân phối**.

Không lưu store password, upload keystore, service-account private key trong release manifest hoặc artifact reports. Một hash công khai dùng để **đối chiếu bytes**, không phải chữ ký chứng nhận quyền của người phát hành.

## 47. CI phát hành nên tách quyền từ PR sang trusted release

Một policy mẫu:

- PR từ contributor/fork: checkout commit, chạy Kotlin compiler, Android Lint, unit tests; **không có upload signing secrets**.
- Sau review/merge: CI chạy release-like compilation/instrumentation/quality gate phù hợp.
- Job được bảo vệ: kiểm reviewer/approvals, lấy upload key an toàn, tạo signed AAB, verify file/cert, upload test track.
- QA: cài bản Play-generated, test update/Room/outbox/Compose và device matrix.
- Release approver: review evidence, quyết định internal → closed/open → production theo policy.
- Sau rollout: theo dõi crash/ANR, startup và feedback qua Google Play/telemetry được phép.

**Một pipeline có quyền ký/phát hành sẽ thực thi mã build scripts**. Vì vậy cần kiểm supply chain (Gradle Wrapper, plugins, dependencies, third-party actions), quyền CI và source provenance trước khi cấp credentials.

## 48. Cách đọc lỗi packaging thay vì đoán

| Dấu hiệu | Khả năng nguyên nhân | Hành động chẩn đoán |
|---|---|---|
| `adb install file.aab` fail | AAB không phải installable APK. | Dùng bundletool tạo .apks hoặc upload Play track. |
| `adb install file.apks` fail | .apks là archive của bundletool. | `bundletool install-apks --apks=...`. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Package ID trùng nhưng signer không tương thích. | So cert/đường cài; đừng uninstall bản có dữ liệu để che lỗi. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | Bản cài có versionCode cao hơn hoặc policy không cho downgrade. | Xác định version đang cài; dùng version progression hợp lệ. |
| `INSTALL_FAILED_NO_MATCHING_ABIS` | ABI native khác thiết bị. | Kiểm `.so`, device ABI, bundle splits. |
| APK build xong nhưng không cài được | Unsigned/corrupted/minSdk/storage/testOnly/installer policy. | Verify signature, manifest và error code thực. |
| AAB upload bị reject do signing | Upload certificate không khớp hoặc bundle unsigned. | So upload certificate trên Play Console, kiểm ký bundle. |
| AAB upload bị reject do version | versionCode không hợp lệ/không tăng đúng policy. | Kiểm base module versionCode và Play release history. |
| App ID đã đăng ký khác dự án | `applicationId` không trùng Play app. | Xác minh identity trước khi upload; không đổi tùy tiện. |
| Cài từ Play lỗi một locale | Language split/in-app language handling. | Test device spec/language delivery. |
| Play build crash nhưng debug chạy | R8, config/permissions, ABI, API keys/cert fingerprint. | So variant/certificate, log đã redact, device matrix. |
| Bundle local cài được nhưng Play không | Track access, policy, app signing, delivery/compatibility. | Kiểm Play Console/device/tester eligibility. |
| Tester báo dữ liệu Room mất sau cài mới | Uninstall trước đó, app ID mới hoặc backup/restore policy. | Phân biệt fresh-install với in-place update. |
| App update xong sync R1 lại hai lần | Retry/idempotency bug, outbox/WorkManager reconciliation. | Kiểm commandId/server ledger, không chỉ work success. |

**Phân loại đúng nguyên nhân** giúp tránh sửa sai tầng: một `adb install .aab` lỗi không thể sửa bằng Kotlin code; một Room migration bug không giải quyết bằng đổi keystore.

## 49. Ma trận 36 tình huống thực hành/kiểm thử

| ID | Kịch bản | Kỳ vọng |
|---|---|---|
| **S01** | `assembleDebug` tạo APK. | Đúng debug package/key; cài ADB được. |
| **S02** | `bundleRelease` tạo AAB. | Bundle tồn tại, ký đúng upload key khi chuẩn bị Play. |
| **S03** | Dùng `adb install` trên `.aab`. | Từ chối; chọn bundletool/Play. |
| **S04** | Dùng `adb install` trên `.apks`. | Từ chối; dùng `bundletool install-apks`. |
| **S05** | Tạo `.apks` từ bundle. | APKs được sinh theo cấu hình/khóa local hợp lệ. |
| **S06** | Cài base + config APKs phù hợp. | App start, tài nguyên/ABI đúng. |
| **S07** | Tạo universal APK. | Cài nhanh nhưng ghi rõ giới hạn so Play delivery. |
| **S08** | Debug và release có app ID khác. | Hai sandbox riêng, không gọi là update. |
| **S09** | Debug APK cùng ID cố đè Play install. | Signer mismatch được phát hiện; không xóa dữ liệu. |
| **S10** | Play AAB versionCode 8 cập nhật 7. | Cùng app ID, signing identity hợp lệ, giữ app data. |
| **S11** | versionCode không tăng hợp lệ khi upload. | Play validation fail; sửa versioning. |
| **S12** | `versionName` khác nhưng versionCode bằng. | Không giả định là một bản update hợp lệ. |
| **S13** | Release APK unsigned. | Không dùng để phát hành/cài; ký đúng. |
| **S14** | AAB unsigned đưa lên Play. | Từ chối; kiểm signing config/upload certificate. |
| **S15** | Ký AAB bằng `apksigner`. | Sai công cụ; dùng Gradle/Android Studio/jarsigner. |
| **S16** | `apksigner verify` APK. | Xác nhận APK signature/fingerprint được kiểm. |
| **S17** | Local APK signer U khác Play signer P. | Không coi local APK là bản cập nhật Play. |
| **S18** | Upload key mất. | Theo quy trình reset upload key trong Play App Signing. |
| **S19** | Muốn đổi app signing key. | Áp dụng Play key upgrade/lineage theo policy, không reset upload key thay thế. |
| **S20** | Cần SHA-256 cho SDK chạy trên Play. | Dùng app signing certificate khi SDK yêu cầu identity installed app. |
| **S21** | Test thiết bị arm64 với native libs. | ABI APK/feature tương thích. |
| **S22** | Thử language switch trong app. | Không thiếu resource do language split. |
| **S23** | Dynamic feature tải on-demand khi offline. | Có UX fallback/retry, không crash. |
| **S24** | AAB file 38MB, Play download 24MB. | Không coi hai kích thước bằng nhau. |
| **S25** | Tester cài qua internal test track. | Xác minh Play signing/distribution và opt-in. |
| **S26** | Tester dùng internal app sharing. | Báo đúng cơ chế, không nhận nhầm track. |
| **S27** | Room schema đổi sau update. | Migration không làm mất note/outbox. |
| **S28** | Hai owner A/B đều có N01. | Truy vấn/ACK không lẫn owner. |
| **S29** | R1 pending trước update. | R1 còn sau update, retry idempotent khi được phép. |
| **S30** | Reinstall thay update. | Chỉ gọi fresh-install/restore, không claim migration PASS. |
| **S31** | Debug chạy, Play crash vì R8. | Release gate FAIL, sửa config/rules và kiểm lại. |
| **S32** | PR từ fork yêu cầu release keystore. | Không cấp secrets cho untrusted PR. |
| **S33** | Bundle bytes thay sau QA. | Hash khác → tạo lại evidence/test đúng artifact. |
| **S34** | Play Console reject target policy. | Kiểm policy tại thời điểm release, không dựa số SDK trong ví dụ. |
| **S35** | Play APKs signed nhưng tài khoản không login được. | Kiểm app signing fingerprint/API provider config, không đổ lỗi APK mặc định. |
| **S36** | CI xanh nhưng Play install/update fail. | Release **NO-GO** cho tới khi track/device validation đạt. |

Bộ case là **khung kiểm thử đề xuất**, không phải Android/Google bắt buộc phải chạy đủ 36 ca với mọi ứng dụng. Chọn theo feature và rủi ro thực tế; các tình huống quan trọng cho **bản update có dữ liệu** phải được giữ lại.

## 50. Tiêu chí phát hành (GO / CONDITIONAL GO / NO-GO)

Một release gate **nội bộ minh họa**:

| AC | Điều kiện | Nếu không đạt |
|---|---|---|
| **PKG-01** | AAB bundle release đúng applicationId/versionCode/variant, signer là upload key đã đăng ký. | **NO-GO**. |
| **PKG-02** | Artifact hash và commit/provenance trùng bản đã QA. | **NO-GO** nếu không thể xác định artifact. |
| **PKG-03** | Play Console chấp nhận AAB và Play internal track phân phối được cho tester đã cấp quyền. | **NO-GO** cho Play release. |
| **PKG-04** | Test update Play→Play giữ Room/Preferences/outbox và migration đúng. | **NO-GO** nếu có nguy cơ mất dữ liệu. |
| **PKG-05** | Không có APK signing mismatch trong luồng update được hỗ trợ. | **NO-GO**. |
| **PKG-06** | Device matrix quan trọng: startup/ABI/language/resource/dynamic feature nếu dùng. | **NO-GO** khi crash/blocker. |
| **PKG-07** | Kotlin compile, Android Lint, unit/integration tests cần thiết PASS. | **NO-GO** nếu gate bắt buộc fail. |
| **PKG-08** | Signing secrets không lộ trong repo/log/artifact; release workflow quyền tối thiểu. | **NO-GO** khi phát hiện lộ key nghiêm trọng. |
| **PKG-09** | R8/release config và Android permissions được kiểm theo actual artifact. | **NO-GO** nếu runtime P0/P1 fail. |
| **PKG-10** | Người phê duyệt biết rõ đường build local và Play test khác nhau, evidence đầy đủ. | **CONDITIONAL GO** chỉ khi phần thiếu không thuộc gate P0/P1 theo policy đã duyệt. |

**Không áp dụng “CONDITIONAL GO” để bỏ qua mất dữ liệu, rò tài khoản, lộ signing key hoặc cài đặt không được.** Đây là quyết định nội bộ cho bài học, không là điều kiện chính thức của Play.

## 51. Bài tập thực hành

### Bài 1 — File nào cài trực tiếp?

QA nhận `app-debug.apk` và `app-release.aab`. Hãy chọn file có thể cài bằng `adb install` và giải thích vì sao file còn lại không dùng lệnh ấy.

### Bài 2 — Chọn Gradle task

Một app Android có module `:app`, variant debug/release. Hãy viết một lệnh tạo debug APK và một lệnh tạo release AAB. Điều gì cần kiểm thêm với artifact release?

### Bài 3 — Phân biệt .apks

Developer dùng `adb install out.apks` nhưng thất bại. `out.apks` là gì? Lệnh nào phù hợp để cài lên thiết bị?

### Bài 4 — Split optimization

AAB có resources vi/en/ja, ABIs arm64-v8a/x86_64 và nhiều density. Vì sao APK tải qua Play có thể nhỏ hơn universal APK?

### Bài 5 — App Bundle nhỏ hơn APK?

Một AAB 38 MB và universal APK 45 MB. Người dùng trên thiết bị X tải 24 MB. Con số nào dùng để nói download size của X? Có thể suy toàn bộ người dùng tải 24 MB không?

### Bài 6 — Chữ ký upload và app signing

AAB được ký với upload key U, người dùng nhận APK được Play ký bằng key P. U khác P có phải lỗi không? Khóa nào quan trọng khi cập nhật bản Play?

### Bài 7 — Signer mismatch

Bản `com.example.notes` từ Play có signer P và Room dữ liệu. Developer muốn `adb install -r` APK cùng ID nhưng ký U. Điều gì có thể xảy ra? Có nên uninstall để sửa nhanh không?

### Bài 8 — Đổi applicationId

Debug `com.example.notes.debug` cài song song với release `com.example.notes`. Có thể coi việc cài release là “update từ debug, giữ DB cũ” không?

### Bài 9 — versionName và versionCode

Bản cũ versionCode 7/versionName 0.9.0; bản mới versionCode 7/versionName 1.0.0. Có thể dựa vào tên mới để khẳng định Play coi là một update hợp lệ không?

### Bài 10 — Cấu hình ký AAB

CI tạo `app-release.aab` nhưng upload lên Play bị từ chối vì bundle unsigned. Bạn cần kiểm signing config, certificate và công cụ nào? Có dùng `apksigner` ký AAB không?

### Bài 11 — Upload key bị mất

App đang dùng Play App Signing và có upload key riêng. Team bị mất keystore upload, nhưng app signing key do Play quản lý. Hướng xử lý an toàn là gì?

### Bài 12 — SDK fingerprint

Ứng dụng login qua một provider yêu cầu certificate SHA-256 của app cài từ Play. Developer nhập fingerprint của debug keystore. Vì sao debug login có thể chạy nhưng Play login fail?

### Bài 13 — Local bundletool test

Hãy mô tả các bước từ AAB đến cài APK phù hợp một thiết bị qua `bundletool`, và một hạn chế so với Play test track.

### Bài 14 — In-app language switch

App có resource vi/ja, người dùng cài khi locale vi rồi đổi sang ja từ bộ chọn ngôn ngữ trong app. Vì sao local universal APK pass nhưng Play install có thể thiếu resources?

### Bài 15 — Dynamic feature offline

Tính năng Export PDF dùng on-demand module. Người dùng offline khi nhấn Export. Hệ thống nên xử lý thế nào? Universal APK có đủ chứng minh cơ chế Play delivery đúng không?

### Bài 16 — Room update giữ dữ liệu

A/N01, B/N01 và outbox R1 của A được seed ở versionCode 7. Hãy viết checklist ngắn nâng cấp lên versionCode 8 qua Play mà không mất dữ liệu.

### Bài 17 — WorkManager sau update

Cài bản mới thành công, UI hiện “Đã lưu trên máy”, WorkManager report success nhưng R1 vẫn PENDING. Có được đánh PASS sync không? Cần kiểm điều gì?

### Bài 18 — Internal testing và internal app sharing

Hai nhóm tester: một nhóm cài từ Play internal testing track; nhóm kia cài qua internal app sharing link. Có nên gộp evidence “đã test Play release update” của hai nhóm không?

### Bài 19 — R8 chỉ lỗi ở release

Debug APK chạy, signed release AAB từ Play crash khi mở màn note. Nêu ít nhất năm nhóm nguyên nhân nên kiểm trước khi sửa code.

### Bài 20 — Signing secrets trong CI

PR từ fork có thể sửa Gradle scripts, pipeline PR được cấp upload keystore và Play service account key. Đây là rủi ro gì và phải tách pipeline thế nào?

### Bài 21 — Kiểm chứng artifact

QA đã PASS AAB có hash H1; sau đó developer rebuild cùng versionName nhưng artifact hash H2. Có thể dùng kết quả QA cũ để phát hành H2 mà không xác minh gì thêm?

### Bài 22 — Đọc tín hiệu của Play Console

Play Console từ chối upload vì app ID/version hoặc target policy không hợp lệ, nhưng `bundletool validate` trả thành công. Có phải Play Console sai không?

## 52. Lời giải gợi ý và tự đối chiếu

**Bài 1.** `app-debug.apk` đã được ký/tương thích có thể cài bằng `adb install`. `.aab` là publishing format, phải qua bundletool tạo APKs hoặc Play phân phối.

**Bài 2.** `./gradlew :app:assembleDebug` và `./gradlew :app:bundleRelease`. Kiểm AAB đã ký upload key hợp lệ, đúng app ID/version/variant/hash và Play policy.

**Bài 3.** `.apks` là APK set archive. Dùng `bundletool install-apks --apks=out.apks` với đúng tool path/thiết bị; không đổi đuôi thành `.apk`.

**Bài 4.** Play chọn APKs chứa cấu hình ABI/language/density cần cho device thay vì nhiều resource không dùng, nên download có thể nhỏ hơn APK universal.

**Bài 5.** 24 MB là download size giả định của **thiết bị X**, không phải mọi máy. AAB upload size và universal APK size là các metric khác.

**Bài 6.** U khác P là mô hình Play App Signing bình thường khi tách keys. P/app signing identity là chữ ký APK phân phối, quyết định update Play dưới mô hình signing của Android.

**Bài 7.** APK local ký U có thể bị từ chối cập nhật vì signer mismatch, dù app ID và versionCode đúng. Không uninstall trên máy có data quan trọng; update bằng AAB qua Play test track hoặc dùng app ID test riêng.

**Bài 8.** Không. Application ID khác là package/sandbox khác, dữ liệu Room không tự chuyển. Dùng release cũ→release mới cùng app ID và signer để kiểm migration.

**Bài 9.** Không. versionCode và Play release rules mới là thứ tự kỹ thuật; versionName chỉ là chuỗi hiển thị. Phải kiểm tăng versionCode theo chính sách.

**Bài 10.** Kiểm Gradle signingConfigs/upload certificate, signed bundle output và `jarsigner -verify`; có thể ký bundle bằng Android Studio/Gradle/jarsigner. **Không dùng `apksigner` để ký AAB**.

**Bài 11.** Thực hiện quy trình reset upload key trong Play Console với quyền chủ sở hữu hợp lệ; tạo key/certificate mới và đăng ký sau khi được chấp thuận. Không trộn với app signing key upgrade.

**Bài 12.** Debug certificate khác app signing certificate của APK Play. Provider có thể từ chối fingerprint Play nếu đăng ký nhầm. Đăng ký app signing cert fingerprint theo hướng dẫn provider/Play; không chia sẻ private key.

**Bài 13.** Build AAB, dùng `bundletool build-apks` với bundle/output/signing phù hợp, dùng `install-apks` lên thiết bị, kiểm ABI/resources/launch. Local tool không chứng minh Play App Signing/track eligibility/delivery thực.

**Bài 14.** Play có thể không cung cấp ngay resource ja nếu delivery theo locale thiết bị; universal APK chứa nhiều resources nên che vấn đề. Cần cấu hình language delivery hoặc tải thêm resource đúng cơ chế, test qua Play.

**Bài 15.** Hiển thị trạng thái feature chưa có, yêu cầu mạng, retry/download với tiến trình và failure UX; không crash. Universal APK không chứng minh on-demand Play delivery, cần local testing và Play track.

**Bài 16.** Cài Play bản 7, seed A/B + R1, upload signed AAB versionCode 8, update trực tiếp không uninstall, kiểm Room migration, owner isolation, R1 frozen payload, worker retry/ACK, UI offline/online.

**Bài 17.** Không. WorkInfo success không thay bằng chứng ACK/outbox. Kiểm Room R1 status, backend ledger, credential A, sequence/owner, retry policy và UI projection.

**Bài 18.** Không gộp mù quáng. Internal testing track và internal app sharing có quy tắc/đường phân phối khác. Evidence update Play release cần đúng Play track và signer identity được kiểm.

**Bài 19.** Kiểm R8/keep rules, resource shrinking, manifest merge/permissions, SDK API certificate fingerprints, native ABI, dynamic feature/resource split, release-only network config/feature flags, Room schema/WorkManager startup.

**Bài 20.** Mã PR không tin cậy có thể đánh cắp secrets hoặc ký/phát hành artifact độc hại. PR CI chạy read-only không secret; job release protected sau review/approvals, vault signing keys, provenance và least privilege.

**Bài 21.** Không. Artifact bytes khác có thể do build config/dependency/signature khác. Kiểm provenance/diff và chạy lại test theo phạm vi thay đổi; quyết định release gắn đúng hash đang phát.

**Bài 22.** Không. `bundletool validate` kiểm cấu trúc bundle, Play còn kiểm app identity/version, signing, target API/policy và nhiều điều kiện khác. Sửa dữ liệu/cấu hình theo báo lỗi cụ thể, không xem bundle validate là đủ.

## 53. Checklist chọn và phát hành artifact

- [ ] Định nghĩa mục tiêu: debug cài trực tiếp, sideload QA hay phân phối Play.
- [ ] Debug APK đã ký debug key và có application ID phân biệt nếu cần chạy song song.
- [ ] Không dùng `adb install` với `.aab` hoặc `.apks`.
- [ ] Dùng `bundletool build-apks`/`install-apks` khi cần thử APKs từ AAB.
- [ ] Nếu tạo universal APK, hiểu hạn chế split/on-demand và kích thước.
- [ ] Build variant release-like và artifact Play được xác minh đúng commit/configuration.
- [ ] Không gọi một APK unsigned là release-signed APK chỉ vì tên file.
- [ ] Signed AAB dùng upload key hợp lệ theo Play App Signing configuration.
- [ ] Phân biệt upload certificate và app signing certificate trên Play Console.
- [ ] SDK/API provider cần fingerprint nào đã được kiểm cho đúng đường cài.
- [ ] Không dùng `apksigner` để ký AAB; kiểm AAB/APK bằng công cụ phù hợp.
- [ ] Keystore/private key/password không commit/log; trusted release workflow riêng.
- [ ] PR từ fork không được nhận secret ký/phát hành.
- [ ] applicationId đã xác định, versionCode hợp lệ tăng cho update.
- [ ] minSdk/targetSdk/permission/policy kiểm lại tại thời điểm upload.
- [ ] Có SHA256 artifact và release evidence gắn commit/build variant/version.
- [ ] AAB → APKs local được test theo ABI/density/language liên quan.
- [ ] Dynamic module/asset delivery được test nếu kiến trúc có dùng.
- [ ] Không lấy AAB file size thay cho download size từng thiết bị.
- [ ] Play internal testing dùng đúng tester opt-in/track và signed AAB.
- [ ] Internal app sharing không bị nhầm với internal testing track.
- [ ] Đã kiểm fresh install **và** in-place update như hai trường hợp khác nhau.
- [ ] Không uninstall app chỉ để vượt qua signer mismatch khi test migration.
- [ ] Room migrations giữ A/N01, B/N01 và pending outbox R1 theo owner.
- [ ] WorkManager/reconciliation không làm mất command hoặc double apply backend.
- [ ] Compose/ViewModel session UI không rò trạng thái account khác sau update.
- [ ] R8/resource shrink/release config được kiểm trên bản gần phát hành.
- [ ] Có device matrix, Play track evidence và bug report đã redact.
- [ ] GO/NO-GO dựa trên **artifact cuối thực sự được phân phối**.
- [ ] Sau release kiểm crash/ANR, feedback và khả năng rollout/rollback theo chính sách Play.

## 54. Tài liệu Android/Google Play chính thức

Những quy tắc về signing, target API, Play Console và release track có thể thay đổi. Trước khi triển khai thật, đối chiếu phiên bản tài liệu/công cụ tại thời điểm phát hành:

1. [About Android App Bundles](https://developer.android.com/guide/app-bundle/) — nguyên lý bundle, kích thước và phân phối.
2. [Android App Bundle FAQ](https://developer.android.com/guide/app-bundle/faq) — AAB vs APK, publishing vs installation.
3. [The Android App Bundle format](https://developer.android.com/guide/app-bundle/app-bundle-format) — cấu trúc base/configuration/feature APKs.
4. [Build your app from the command line](https://developer.android.com/build/building-cmdline) — Gradle assemble/bundle/install.
5. [Build your app for release](https://developer.android.com/build/build-for-release) — signing, debug testOnly, artifact outputs.
6. [Sign your app](https://developer.android.com/studio/publish/app-signing) — Play App Signing, upload key, app signing key, key reset/upgrade.
7. [bundletool](https://developer.android.com/tools/bundletool) — build-apks, install-apks, device-spec, universal mode.
8. [Build and test your Android App Bundle](https://developer.android.com/guide/app-bundle/test) — local testing và Play test track.
9. [apksigner](https://developer.android.com/tools/apksigner) — ký/verify APK và certificate.
10. [Configure the base module](https://developer.android.com/guide/app-bundle/configure-base) — versioning, ABI/density/language splits.
11. [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348) — release tracks, review/rollout.
12. [Set up open, closed or internal testing](https://support.google.com/googleplay/android-developer/answer/9845334) — tester access/opt-in.
13. [Share app bundles and APKs internally](https://support.google.com/googleplay/android-developer/answer/9844679) — Internal App Sharing.
14. [Android app architecture](https://developer.android.com/topic/architecture) — bảo toàn UI state/data flow.
15. [Room](https://developer.android.com/training/data-storage/room) — migration và dữ liệu offline.
16. [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — background sync qua cập nhật phiên bản.
17. [Google Play policy center](https://play.google.com/about/developer-content-policy/) — tra cứu điều kiện phát hành mới nhất.

**Giới hạn thực thi của bài:** các lệnh, project/package names và versionCode là ví dụ để học; chưa chạy Gradle, chưa tạo file ký, chưa upload Play và chưa chạy Content QA học thuật. Các bước phát hành thật cần sử dụng phiên bản SDK/AGP/Play Console và quyền thích hợp của dự án.

## 55. Tổng kết

**APK cài thử** và **Android App Bundle để phân phối** phục vụ hai giai đoạn khác nhau. APK là định dạng Android **cài trực tiếp** khi đủ chữ ký/tương thích; AAB chứa mã/tài nguyên/metadata phục vụ hệ thống phân phối **tạo những APK phù hợp** cho từng thiết bị. Muốn thử bundle local, dùng `bundletool` tạo `.apks` và `install-apks`; muốn xác minh đường Play App Signing và Play-generated APKs thật, phải cài **qua Google Play test track**.

Một ứng dụng được phát hành không chỉ cần build thành công. Phải kiểm **applicationId, versionCode, upload key, app signing certificate, variant release, splits, resource/ABI và artifact provenance**. Với Sổ Tay offline-first, **cập nhật tại chỗ giữ Room/outbox R1 của A và B/N01** là bài test bắt buộc khi thay schema; không được gỡ app để tránh lỗi signing rồi coi như migration đã đạt.

**Quy tắc nhớ lâu:** dùng APK để **cài/kiểm nhanh**, dùng AAB để **Play tạo và phân phối APKs**, kiểm chứng **chính artifact và đường cài đặt bạn định giao cho người dùng**, và bảo vệ private signing keys nghiêm ngặt. Không đánh đồng “debug APK chạy tốt” với “bản Play đã được QA đầy đủ”.



