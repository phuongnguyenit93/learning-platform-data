# Quản lý upload key, keystore và Play App Signing

Một ứng dụng ghi chú Android có thể được xây dựng đúng bằng **Kotlin, Jetpack Compose, ViewModel/Flow, Room và WorkManager**, kiểm thử tốt trên emulator và thiết bị thật, nhưng vẫn **không thể phát hành bản cập nhật** nếu đội phát triển quản lý sai khóa ký. Một ví dụ quen thuộc: bản debug cài bình thường; nhóm tạo Android App Bundle (AAB) để đưa lên Google Play; sau vài tháng máy tính của lập trình viên hỏng, tệp keystore bị mất. Người mới vào dự án không biết đó là **upload key** hay **app signing key**, nên tạo keystore khác, ký AAB rồi thấy Play từ chối bản cập nhật. Cách xử lý tùy thuộc **khóa nào đã mất**, ứng dụng đã tham gia **Play App Signing** hay chưa, và ai thực sự nắm private key dùng ký APK được cài trên máy người dùng.

Bài thuộc chương **Ký và đóng gói**, giúp thiết kế quy trình quản lý **upload key, keystore và Play App Signing** từ lúc tạo ứng dụng tới phát hành, đổi người phụ trách, khôi phục sự cố và kiểm tra chứng chỉ sau khi người dùng cài đặt từ Google Play. Trọng tâm là hiểu đúng vòng đời private key, tạo và bảo vệ tệp khóa, cấu hình release trong Gradle/CI mà không lộ mật khẩu, đối chiếu **certificate SHA-256**, và phân biệt **reset upload key** với **nâng cấp app signing key**. Các thao tác trên Play Console có thể thay đổi theo loại ứng dụng/chính sách tại thời điểm thao tác; cần kiểm tra mục **App integrity / App signing** hiện có trước khi gửi yêu cầu thật.

## 1. Mục tiêu học tập và dữ kiện xuyên suốt

Sau bài này, bạn có thể:

1. Giải thích **private key, public key, certificate, keystore, alias** và vì sao **password không phải private key**.
2. Phân biệt **debug key**, **upload key** và **app signing key**; biết certificate nào nằm trên APK người dùng thực sự cài từ Play.
3. Mô tả luồng **Gradle → AAB ký bằng upload key → Google Play kiểm tra → APK phân phối ký bằng app signing key**.
4. Tạo keystore cho upload key bằng `keytool`, kiểm tra metadata và xuất **public certificate** mà không xuất private key.
5. Cấu hình Android Gradle Plugin/Kotlin DSL và CI để ký release **chỉ trên môi trường được bảo vệ**, không commit keystore/password.
6. Tạo **run manifest + checksum + certificate fingerprints** gắn với đúng artifact.
7. Xác định đúng SHA-1/SHA-256 cần cấu hình cho Google Sign-In/OAuth, Firebase, Android App Links và các dịch vụ kiểm tra app certificate.
8. Phân biệt quy trình **mất upload key** với **mất app signing key** hoặc khóa bị lộ; hiểu giới hạn khôi phục.
9. Kiểm tra các rủi ro của **upload-key reset**, **app-signing-key upgrade**, nhiều Android versions và phân phối qua nhiều cửa hàng.
10. Viết checklist hai người cùng kiểm tra trước upload lên Google Play, bao gồm signing, versionCode, backup/recovery và bằng chứng CI.

### 1.1. Dữ kiện giả định

Ta dùng ứng dụng sổ tay offline-first có:

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Application ID | `com.example.notes` |
| Module | `:app` |
| Release versionCode đang có trên Play | **120** |
| Release kế tiếp | **121** |
| Artifact muốn tải lên Play | `app-release.aab` |
| Upload key alias | `play-upload` |
| Upload keystore của CI | `upload-keystore.p12` |
| App signing key | Do **Google Play quản lý** theo giả định |
| Mục tiêu bản 121 | Giữ dữ liệu Room, outbox/WorkManager và khả năng nâng cấp từ 120 |

**Đây là fixture học tập, không phải thông tin từ một ứng dụng thật.** Không tự dùng application ID, alias, fingerprints hoặc versionCode trong bài để upload sản phẩm đang vận hành. Giá trị Play Console và chứng chỉ thực tế phải được đội phát triển lấy từ dự án có quyền truy cập.

### 1.2. Ba câu hỏi phải trả lời trước khi ký release

1. **APK trên thiết bị người dùng được ký bằng khóa nào?** Với Play App Signing, đó là **app signing key** do Play quản lý và sử dụng để ký APK phân phối.
2. **AAB đưa lên Play được xác thực bằng khóa nào?** Thông thường đó là **upload key** mà người phát triển/CI sử dụng để ký gói tải lên.
3. **Nếu mất khóa cục bộ, có thể tiếp tục cập nhật không?** Nếu chỉ mất **upload key** của app tham gia Play App Signing, có thể làm thủ tục **reset upload key** theo cơ chế của Play. Nếu mất **app signing key** của app tự ký/phân phối ngoài Play, tình huống khó hơn nhiều và không giải quyết bằng cách tạo upload key mới.

**Nguyên tắc:** không đặt mọi tệp `.jks/.p12` trong cùng một thư mục rồi gọi chung là “release key”; phải biết **chức năng, chủ sở hữu, quyền truy cập và quy trình khôi phục** của từng khóa.

## 2. Thuật ngữ: khóa, chứng chỉ và kho khóa

### 2.1. Private key không phải certificate

| Thành phần | Vai trò | Có được chia sẻ? |
| --- | --- | --- |
| **Private key** | Bí mật để tạo chữ ký số lên gói/app. | **Không** chia sẻ công khai, không commit Git, không gửi support. |
| **Public key** | Dùng kiểm tra chữ ký tương ứng. | Có thể phân phối. |
| **Certificate** | Gắn public key với thông tin chứng chỉ; Android dùng chứng chỉ để xác định signing identity. | **Public certificate có thể xuất/chia sẻ** cho cấu hình API. |
| **Certificate fingerprint** | SHA-256/SHA-1 tính từ nội dung certificate; dùng đối chiếu và đăng ký API. | Có thể công bố cho mục đích cần thiết; không phải private key. |
| **Keystore** | Container lưu một hoặc nhiều entries: private key/certificate/alias, có bảo vệ bằng password/cơ chế khác. | **Không** đưa keystore chứa private key vào repo hoặc artifact công khai. |
| **Alias** | Tên entry trong keystore, ví dụ `play-upload`. | Không phải bí mật; không dùng alias làm chứng chỉ. |
| **Store password** | Bảo vệ keystore ở mức container. | Bí mật; tách khỏi file. |
| **Key password** | Bảo vệ private-key entry trong các loại keystore hỗ trợ mật khẩu riêng. | Bí mật; có thể trùng store password trong PKCS12/toolchain. |

**Bẫy tư duy:** xuất file `upload_certificate.pem` không đồng nghĩa xuất private key. Một chứng chỉ PEM public thường chỉ gồm dữ liệu để bên khác **kiểm tra** chữ ký/chứng chỉ; nó **không ký được AAB**. Ngược lại, một tệp keystore chứa private key dù có mật khẩu vẫn là tài sản bảo mật quan trọng: nếu file và thông tin mở khóa cùng rò rỉ, kẻ khác có thể ký artifact bằng danh tính khóa đó.

### 2.2. Những tên “release keystore” không đủ để quyết định chức năng

Một đội có thể từng dùng cùng một private key để vừa ký APK phát hành ngoài Play, vừa ký upload lên Play. Đội khác dùng hai key riêng. Play App Signing cho ứng dụng mới có thể sinh app signing key do Google quản lý trong khi đội chỉ giữ upload key. **Tên file không chứng minh trách nhiệm của khóa.**

Hồ sơ nội bộ nên tách:

```text
APP SIGNING IDENTITY
  Provider/owner: Google Play (theo cấu hình app)
  Certificate: SHA-256 app-signing fingerprint (public)
  Private key: KHÔNG có trong máy dev/CI nếu Google tạo & giữ

UPLOAD SIGNING IDENTITY
  Provider/owner: nhóm phát hành
  Certificate: SHA-256 upload fingerprint (public)
  Private key: trong vault/secret-managed keystore
  Alias: play-upload
  Rotation/reset: qua Play Console khi được chấp thuận

DEBUG SIGNING IDENTITY
  Provider/owner: môi trường phát triển
  Certificate: debug fingerprint của môi trường/build
  Không dùng làm upload/release identity
```

Không đưa **path thật của secret store, password hay nội dung keystore** vào tài liệu public. Hồ sơ có thể lưu public fingerprints, owner role, backup policy, ngày kiểm tra và các ticket thay đổi đã được bảo vệ.

### 2.3. Chữ ký xác nhận gì và không xác nhận gì?

Chữ ký APK giúp nền tảng kiểm tra nguồn signing identity và toàn vẹn artifact theo các scheme thích hợp. Nó **không chứng minh** ứng dụng không có lỗi, không tự xác nhận người dùng đã cấp quyền, và không thay các kiểm tra quyền ở backend. Một AAB có chữ ký upload đúng vẫn có thể chứa code gây crash, Room migration sai hoặc bug WorkManager; Play App Signing không tự sửa những vấn đề đó.

Tương tự, **certificate SHA-256** và **APK SHA-256** khác nhau:

- Certificate fingerprint: nhận diện **chứng chỉ ký**.
- Artifact checksum: nhận diện **bytes một file cụ thể**.
- VersionCode: số thứ tự bản phát hành, **không phải** fingerprint/chữ ký.
- Git commit: nguồn checkout, **không tự bảo đảm** binary được build từ đúng toolchain/cấu hình.

### 2.4. Các scheme chữ ký Android ở đúng tầng

APK có các cơ chế ký theo phiên bản Android như APK Signature Scheme v1 (JAR), v2, v3 và những khả năng mới hơn tùy công cụ/thiết bị. Android Gradle Plugin/apksigner thường xử lý phù hợp với cấu hình build và phạm vi hệ điều hành. **AAB là đầu vào cho Play**, có cơ chế ký upload của bundle, **không** dùng `apksigner verify app.aab` như kiểm APK. APK người dùng tải từ Google Play được Play **ký lại** bằng app signing key (có thể tạo nhiều split APK), nên phải kiểm tra artifact **đúng tầng**.

## 3. Luồng Play App Signing và ranh giới trách nhiệm

### 3.1. Hai khóa trong cùng một lần phát hành

```text
Source code / Gradle CI (protected release job)
            │
            ▼
      Build Android App Bundle
            │
            ▼
      Ký AAB bằng UPLOAD PRIVATE KEY
            │  certificate: UPLOAD CERTIFICATE
            ▼
      Tải AAB lên Google Play
            │
            ├── Play kiểm tra danh tính upload
            │   + chính sách/định dạng release
            ▼
      Play App Signing service
            │
            ├── Tạo APK/splits phù hợp từng thiết bị
            └── Ký APK bằng APP SIGNING PRIVATE KEY
                    │ certificate: APP SIGNING CERTIFICATE
                    ▼
              Thiết bị người dùng
                    │
                    └── PackageManager kiểm tra chữ ký
                        và quy tắc nâng cấp ứng dụng
```

**Điểm cần nhớ:** tệp AAB upload có **upload certificate**; APK nhận từ Play có **app signing certificate**. Nếu hai keys khác nhau, chạy `apksigner verify` trên một APK release tự build cục bộ sẽ không tự cho ra chứng chỉ mà user nhận từ Play. Cần kiểm tra APK/split thực phân phối hoặc certificate ở Play Console phù hợp với cách phát hành.

### 3.2. Bản cài debug, bản tải Play và bản từ cửa hàng khác

| Nguồn cài | Chứng chỉ thường được dùng | Điểm cần kiểm tra |
| --- | --- | --- |
| Android Studio / `installDebug` | Debug key trên môi trường build | Không dùng debug cert để cấu hình chính cho Play release. |
| APK release tự build và ký bằng upload key | Upload certificate | Có thể **khác** chứng chỉ APK phát qua Play; không mặc nhiên update được bản Play. |
| Google Play (Play App Signing) | App signing certificate | Dùng fingerprint này khi API cần nhận diện bản cài từ Play. |
| Cửa hàng khác / phát hành trực tiếp | Chứng chỉ của APK do bạn phân phối | Phải duy trì identity/update path riêng, có thể khác Play. |

Nếu người dùng đã cài từ Play rồi chạy `adb install -r` với APK ký bằng một **chứng chỉ khác**, Android có thể từ chối cập nhật do **incompatible signing certificates**. **Không** khuyên user uninstall như một “cách sửa release” khi dữ liệu Room/outbox chưa được sao lưu/đồng bộ — uninstall thường làm mất dữ liệu app-private.

### 3.3. Đăng ký Play App Signing lúc tạo ứng dụng

Trong luồng tạo app, Play Console có thể đưa ra lựa chọn liên quan tới **Google-generated app signing key**, nhập khóa hiện có hoặc chuyển đổi app cũ theo điều kiện. Đối với ứng dụng mới phân phối bằng Android App Bundle trên Google Play, hãy xem Play App Signing là một phần thiết lập phát hành. Việc đăng ký và các tùy chọn cụ thể phụ thuộc loại app/lịch sử phát hành.

**Không chọn phương án chỉ vì nó dễ thao tác**. Trước khi đăng ký:

1. Xác nhận app có cần **cùng signing identity** trên nhiều cửa hàng/thiết bị enterprise không.
2. Xác nhận có bản APK trước đây đã phát hành bằng **app signing key hiện có** không.
3. Quyết định ai giữ app signing private key, ai chỉ giữ upload private key.
4. Ghi certificate fingerprints và chính sách backup/recovery.
5. Xem ảnh hưởng tới OAuth/Firebase/App Links và signature-level integrations.
6. Xác nhận update path của người dùng cũ theo chính sách Play hiện có.

Khi Google giữ app signing private key, **private key đó không được tải về từ Play Console chỉ vì cần ký APK ở máy phát triển**. Nếu có kênh phân phối ngoài Play cần cùng identity, phải giải quyết khả năng kiểm soát khóa ngay từ quyết định thiết kế; không chờ tới lúc bản release đã cài trên hàng nghìn thiết bị mới phát hiện không thể tự ký cùng khóa.

### 3.4. Không nhầm quyền truy cập Play Console với quyền sở hữu private key

Một người có quyền upload release trên Play Console **không mặc nhiên có quyền lấy app signing private key**. Ngược lại, ai giữ upload private key nhưng **không có quyền phát hành** trong Play Console cũng không tự đăng release được chỉ bằng việc ký AAB. Một quy trình an toàn cần **cả hai rào chắn**: bảo vệ khóa cục bộ và phân quyền/two-step approval cho thao tác phát hành.

## 4. Tạo upload keystore và ghi lại danh tính chứng chỉ

Khi ứng dụng đã có phương án Play App Signing rõ ràng, nhóm có thể tạo **upload key riêng** nếu đó là quy trình của app. Ví dụ dùng JDK `keytool`, định dạng **PKCS12**, và để công cụ **nhắc nhập password tương tác**. Không đưa password vào câu lệnh chạy trên máy dùng chung, shell history, file script hoặc ảnh chụp tài liệu.

### 4.1. Tạo upload key trên máy/quy trình tin cậy

```bash
# Ví dụ chạy ở máy an toàn, với JDK có keytool.
# Password được công cụ yêu cầu tương tác; đừng thêm
# -storepass/-keypass với giá trị bí mật trong lệnh lưu log.
keytool -genkeypair \
  -keystore upload-keystore.p12 \
  -storetype PKCS12 \
  -alias play-upload \
  -keyalg RSA \
  -keysize 3072 \
  -validity 10000 \
  -v
```

Đây là **ví dụ thuật toán/tham số để học**, không phải một yêu cầu cố định rằng mọi sản phẩm phải dùng RSA-3072 hoặc chứng chỉ có thời hạn 10.000 ngày. Khi triển khai cần đối chiếu hướng dẫn hiện hành của Android/Google Play và chính sách mật mã của tổ chức, đặc biệt với app legacy đã dùng key khác. Lệnh tạo **keystore chứa private key** — đây là tài sản bí mật, khác hẳn public certificate sẽ xuất ở bước sau.

**Chú ý định dạng:** tên file `.jks` không bảo đảm nội dung là JKS; các phiên bản JDK mới thường mặc định PKCS12. Nếu cần JKS do toolchain cũ, chỉ định `-storetype JKS` rõ và test tương thích. Tệp `.p12` trong ví dụ được tạo với `-storetype PKCS12` để tránh nhầm tên/định dạng.

### 4.2. Kiểm tra entry và fingerprint, không in private key

```bash
keytool -list -v \
  -keystore upload-keystore.p12 \
  -storetype PKCS12 \
  -alias play-upload
```

Kết quả mô tả alias, thuật toán public key, certificate validity và SHA-1/SHA-256 fingerprint. Đây là **public certificate metadata**, có thể ghi vào **hồ sơ ký nội bộ được bảo vệ**. Tuy nhiên đầu ra vẫn có thể có tên tổ chức/định danh trong certificate subject; không tự đăng nguyên toàn bộ console output ra issue công khai nếu có thông tin không cần thiết.

Phân biệt:

```text
upload keystore              (CHỨA PRIVATE KEY) → SECRET
upload certificate PEM       (CHỈ PUBLIC CERT)  → Có thể gửi nơi yêu cầu
SHA-256 certificate          (FINGERPRINT)      → Dùng đối chiếu
store password / key password                 → SECRET
```

### 4.3. Xuất upload certificate để đăng ký/đối chiếu

```bash
keytool -exportcert -rfc \
  -keystore upload-keystore.p12 \
  -storetype PKCS12 \
  -alias play-upload \
  -file upload_certificate.pem
```

File `upload_certificate.pem` xuất từ lệnh trên chứa **chứng chỉ công khai**, không phải keystore/private key. Quy trình Play Console reset/upload-certificate có thể yêu cầu định dạng cụ thể; kiểm tra hướng dẫn ngay trong phần quản lý upload key thay vì tự gửi private key cho bất kỳ người nào nói “cần certificate”.

Có thể xem fingerprint của PEM:

```bash
keytool -printcert -file upload_certificate.pem
```

**Giới hạn:** lệnh trên xác nhận fingerprint của certificate **trong file**. Nó chưa chứng minh Play Console đang chấp nhận chứng chỉ đó. Bước xác minh sau cùng là đối chiếu với **upload key certificate** của chính app trên Play Console, hoặc trạng thái đăng ký/đổi key đã được xác nhận.

### 4.4. Inventory của upload key cần lưu gì?

| Field | Ví dụ | Chính sách |
| --- | --- | --- |
| Application ID | `com.example.notes` | Dùng để gắn key với app đúng. |
| Purpose | `PLAY_UPLOAD` | Không gộp với DEBUG/APP_SIGNING. |
| Keystore format | `PKCS12` | Giúp toolchain đọc đúng. |
| Alias | `play-upload` | Không phải secret, vẫn cần chính xác. |
| Certificate SHA-256 | `<fingerprint do keytool tính>` | Public metadata để đối chiếu; không bịa giá trị. |
| Certificate validity | Theo cert thật | Theo dõi ngày hết hạn và policy thay key. |
| Custodian/owner role | `Release engineering` | Vai trò, không ghi password. |
| Secret storage | Vault/secret manager đã phê duyệt | Không ghi location nhạy cảm vào public docs. |
| Backup / recovery test | Theo hồ sơ nội bộ | Phải kiểm tra trước khi xảy ra sự cố. |
| Last review / reset ticket | ID nội bộ | Có audit trail, không gồm secret. |

Không cần ghi “mật khẩu dự phòng” vào bảng. Nếu chính sách tổ chức yêu cầu cơ chế **break-glass access**, nó phải nằm trong hệ thống quản lý secrets có auditing/two-person control chứ không phải một dòng trong Markdown/repository.

### 4.5. Backup không phải copy tệp ra mọi nơi

Một upload keystore có thể bị mất vì máy hỏng, nhân viên nghỉ việc hoặc credential store bị xóa. Nên có **bản sao an toàn có kiểm soát** và quy trình **thử khả năng khôi phục**:

1. Xác định kho gốc đã mã hóa, quyền người quản lý và cơ chế kiểm toán.
2. Lưu keystore và secret unlock theo **những rào chắn tách biệt**.
3. Có ít nhất một phương án phục hồi được phê duyệt, không đồng nhất với việc ai cũng có file.
4. Định kỳ thử **khôi phục vào môi trường không-production** và đối chiếu fingerprint công khai, không ký/upload bản release thật.
5. Ghi ai đã tham gia, thời điểm, pass/fail và lý do.
6. Xóa các bản copy tạm khỏi runner/dev machine sau khi dùng, hiểu rằng máy có backup tự động cần policy riêng.

Đặt keystore trong thư mục mà cả đội chia sẻ public **không phải backup an toàn**. Mật khẩu mạnh không thay thế được kiểm soát truy cập, mã hóa, logging và thu hồi quyền.

## 5. Cấu hình Gradle Kotlin DSL để ký AAB mà không đưa mật khẩu vào mã nguồn

Android Gradle Plugin hỗ trợ `signingConfigs` gắn với `release`. Bài này sử dụng **môi trường release có quyền truy cập secret**, đọc các biến môi trường được inject khi thực sự chạy release task. Developer làm việc bình thường có thể chạy `assembleDebug` **không cần** download upload private key.

### 5.1. Tách việc bật ký upload ra khỏi build debug

```kotlin
// app/build.gradle.kts — phần cấu hình minh họa.
// Android Gradle Plugin/Kotlin DSL cần khớp version dự án.

val playUploadSigningEnabled = providers
    .gradleProperty("playUploadSigningEnabled")
    .map(String::toBoolean)
    .getOrElse(false)

fun requiredSigningEnv(name: String): String {
    val value = providers.environmentVariable(name).orNull
    require(!value.isNullOrBlank()) {
        // Chỉ log TÊN biến thiếu, không log value/secret.
        "Missing required signing environment: " + name
    }
    return value
}

android {
    signingConfigs {
        if (playUploadSigningEnabled) {
            create("playUpload") {
                val path = requiredSigningEnv(
                    "PLAY_UPLOAD_KEYSTORE_PATH"
                )
                val candidate = file(path)
                require(candidate.isFile) {
                    "Upload keystore file is not available."
                }
                storeFile = candidate
                storePassword = requiredSigningEnv(
                    "PLAY_UPLOAD_STORE_PASSWORD"
                )
                keyAlias = requiredSigningEnv(
                    "PLAY_UPLOAD_KEY_ALIAS"
                )
                keyPassword = requiredSigningEnv(
                    "PLAY_UPLOAD_KEY_PASSWORD"
                )
            }
        }
    }

    buildTypes {
        getByName("release") {
            if (playUploadSigningEnabled) {
                signingConfig = signingConfigs.getByName(
                    "playUpload"
                )
            }
        }
    }
}
```

**Cách dùng:** runner release inject 4 biến môi trường qua secret manager rồi chạy `./gradlew :app:bundleRelease -PplayUploadSigningEnabled=true`. Nếu thiếu biến/keystore, Gradle **fail trước khi ký** và chỉ báo tên biến thiếu, không in password. Nếu mục tiêu là upload Play, pipeline còn phải xác minh **release bundle thật đã ký**; không chấp nhận build release unsigned rồi publish nhầm.

**Đây là trích đoạn** thêm vào file `build.gradle.kts` hiện có, không phải script Gradle đầy đủ: `plugins`, `android { namespace/defaultConfig/... }`, dependency và version AGP vẫn cần cấu hình. Nếu một dự án có product flavors, Android Gradle Plugin có thể tạo nhiều variants; mỗi đường ký/release phải rõ flavor/variant, không ký nhầm bản staging có endpoint debug rồi đưa lên production.

### 5.2. Vì sao không ghi secret vào `gradle.properties` đã commit?

Ví dụ sai:

```properties
# KHÔNG ĐƯỢC COMMIT CÁC GIÁ TRỊ THẬT:
# playStorePassword=real-secret
# playKeyPassword=real-secret
# playStoreFile=./keys/release-upload.jks
```

`gradle.properties` có thể phù hợp cho **thiết lập không bí mật** hoặc cấu hình secret cục bộ được loại khỏi Git và có policy; tuy nhiên nếu commit mật khẩu thật, người đọc repository hoặc artifact có thể lấy được. Biến môi trường cũng **không phải tự nhiên an toàn**: logs, `env` dump, child processes và cấu hình CI sai có thể làm lộ. Vì vậy phải kết hợp secret store, quyền job tối thiểu, không `set -x`, không echo secrets và dọn file tạm.

### 5.3. Không bật ký release trên mọi PR

Workflow nên tách:

```text
PR build/test (untrusted code)
  - Lint/unit/instrumented tests
  - assembleDebug hoặc release-like unsigned build nếu cần
  - KHÔNG có keystore upload/Play publishing token

Protected release workflow
  - Chỉ chạy từ trusted ref/tag + approval
  - Tải khóa từ secret manager có kiểm toán
  - bundleRelease với playUploadSigningEnabled=true
  - Verify signed AAB/certificate
  - Upload qua Play Console/API theo quyền phù hợp
  - Xóa keystore tạm ở runner và lưu evidence không chứa key
```

Điều kiện release phải dựa vào **quyền thực tế của môi trường protected** và chính sách tổ chức, không chỉ là tên nhánh `main`. Không chạy untrusted PR scripts với signing/publishing credentials rồi tin rằng vì workflow có tên “Release” nên nó an toàn.

### 5.4. Mẫu giải mã keystore trên runner tạm, không lưu trong artifact

Một secret manager có thể cấp tệp nhị phân hoặc chuỗi Base64 của PKCS12. Nếu hạ tầng chỉ hỗ trợ secret string, CI có thể **tạm giải mã**:

```bash
# Trên runner Linux riêng của job release, sau khi CI inject secret.
# Không thêm -x; tuyệt đối không echo nội dung secret ra logs.
set -eu
umask 077

release_key_dir="${RUNNER_TEMP:?}/play-upload"
mkdir -p "$release_key_dir"

# PLAY_UPLOAD_KEYSTORE_B64 được CI secret manager cung cấp.
# Base64 chỉ là biểu diễn bytes, KHÔNG phải mã hóa bảo vệ.
printf '%s' "${PLAY_UPLOAD_KEYSTORE_B64:?}" |
  base64 --decode > "$release_key_dir/upload-keystore.p12"

chmod 600 "$release_key_dir/upload-keystore.p12"
export PLAY_UPLOAD_KEYSTORE_PATH="$release_key_dir/upload-keystore.p12"

# PLAY_UPLOAD_STORE_PASSWORD, PLAY_UPLOAD_KEY_PASSWORD,
# PLAY_UPLOAD_KEY_ALIAS đã được secret manager cung cấp.
./gradlew :app:bundleRelease -PplayUploadSigningEnabled=true
```

Sau build, runner cần cleanup keystore tạm bằng cơ chế **always/finally** phù hợp và ưu tiên máy runner **ephemeral**. Script trên là fragment của job release: không tự giả định runner bị dọn khi fail/cancel hoặc `RUNNER_TEMP` luôn an toàn nếu dùng máy tự quản lý lâu dài. **Base64 không làm key an toàn**; bản Base64 cũng phải được giữ như bí mật và không đính kèm ticket.

Nếu secret store hỗ trợ cung cấp **file ephemeral** an toàn trực tiếp, dùng nó thay cho việc tạo chuỗi Base64 lớn; đường tạo file luôn cần kiểm soát quyền/retention và không được upload vào CI artifacts.

### 5.5. Chặn release chưa ký hoặc ký nhầm debug key

Trước khi upload:

1. Kiểm tra `bundleRelease` thành công.
2. Xác minh AAB được ký bằng **upload certificate đang đăng ký** cho app, không phải debug certificate.
3. Đối chiếu `applicationId`/flavor/variant/versionCode và các cấu hình release.
4. Kiểm tra AAB checksum/provenance của **chính job protected**.
5. Khi dùng Play upload API, ghi lại mã release/track và phản hồi xác nhận; **tạo AAB ≠ đã publish**.

Một signed AAB ký bằng **upload key khác** có thể trông hợp lệ về mặt mật mã nhưng Play vẫn từ chối vì certificate không đúng với app hiện có. Bởi vậy “bundle signed: true” là điều kiện **cần, chưa đủ**.

## 6. Xác minh chứng chỉ trong từng artifact và trên Play Console

### 6.1. Xem upload certificate thực của keystore

```bash
keytool -list -v \
  -keystore upload-keystore.p12 \
  -storetype PKCS12 \
  -alias play-upload
```

Ghi `SHA-256` của certificate (có thể ghi SHA-1 nếu API cụ thể yêu cầu). **Không ghi mật khẩu hoặc dump khóa.** Đối chiếu với mục **Upload key certificate** của đúng ứng dụng trên Play Console, không so nhầm sang **App signing key certificate**.

### 6.2. Xác minh AAB được ký bằng upload key

Một AAB là ZIP/JAR-style bundle được ký cho mục đích tải lên, nên có thể kiểm tra thông tin chữ ký bằng công cụ JAR phù hợp:

```bash
# Chạy trên AAB release được bảo vệ.
# Kiểm tra chữ ký và certificates theo toolchain JDK.
jarsigner -verify -verbose -certs \
  app-release.aab

# Xem certificate signer từ artifact (tùy JDK/tool output).
keytool -printcert -jarfile app-release.aab
```

Các lệnh trên giúp kiểm tra chữ ký/chứng chỉ của **AAB artifact**. Phải đọc và **đánh giá exit code/verification warnings** (bao gồm những thông báo về certificate validity/algorithm), không grep một dòng “jar verified” rồi bỏ hết cảnh báo. Đối chiếu fingerprint thu được với **upload certificate Play đang chấp nhận** và metadata AAB. Nếu JDK/toolchain của dự án trình bày output khác, kiểm tra tài liệu công cụ và dùng cách parse có kiểm soát.

**Không chạy `apksigner verify app-release.aab`** như thể AAB là APK; `apksigner` là công cụ kiểm chữ ký cho APK. Muốn kiểm tra APK mà người dùng Play thực sự cài, phải lấy đúng APK/split có nguồn tin cậy.

### 6.3. Xác minh APK từ Play hoặc APK build cục bộ

```bash
# APK có sẵn từ nguồn test/Play được phép, không phải .aab
apksigner verify \
  --verbose \
  --print-certs \
  app-release.apk
```

Với APK phát qua Play, fingerprint signer phải được so với **app signing certificate phù hợp** trong Play Console. Với APK tự build cục bộ bằng upload key, nó có thể hiện **upload certificate**; không lấy kết quả ấy làm bằng chứng chứng chỉ của bản tải từ Play nếu hai keys khác nhau.

Nếu thiết bị nhận **split APKs**, chỉ kiểm một APK không mô tả toàn bộ lựa chọn splits/ABI/density. Dùng Play test track/bundletool phù hợp để tái hiện lắp đặt, xác nhận nguồn và signing identity theo chế độ cài thực tế.

### 6.4. Đừng gộp certificate fingerprint với checksum file

```bash
# SHA-256 của bytes AAB cụ thể: thay đổi nếu file thay đổi
sha256sum app-release.aab

# Fingerprint của certificate signer: thông tin riêng biệt
keytool -printcert -jarfile app-release.aab
```

Hai lệnh trả giá trị mang **ý nghĩa khác**. Cùng certificate có thể ký hàng trăm AAB/APK khác nội dung, nên certificate SHA-256 có thể giữ nguyên trong khi `sha256sum` của mỗi artifact khác nhau. Nếu một file CI bị thay bytes nhưng vẫn dùng tên cũ, checksum giúp phát hiện; nếu nó ký bằng certificate không được Play chấp nhận, kiểm tra signer giúp phát hiện.

## 7. Certificate của dịch vụ tích hợp: OAuth, Firebase, Android App Links

Một lỗi phát hành phổ biến là ứng dụng đã cài từ Play mở được nhưng **Google Sign-In thất bại**, liên kết `https://...` không mở vào app hoặc một API từ chối certificate. Team kiểm tra `keytool` trên upload keystore, thấy fingerprint đã đăng ký trong Google Cloud/Firebase rồi tưởng “đúng”. Tuy nhiên bản cài từ Play có thể được ký bằng **app signing certificate**, khác upload certificate.

### 7.1. Ma trận loại certificate và mục đích

| Mục tiêu | Certificate cần xét | Vì sao |
| --- | --- | --- |
| Ký AAB tải lên Google Play | **Upload key certificate** | Play dùng để nhận diện quyền tải bản release mới. |
| Kiểm tra signer của APK tải từ Play | **App signing certificate** | APK được Play ký để cài trên thiết bị. |
| Google Sign-In / Android OAuth client cho bản Play | Fingerprint phù hợp yêu cầu OAuth của **APK thực cài**, thường là app signing cert | Package + signing cert xác định Android client. |
| Google Sign-In trên debug emulator | Debug certificate của build debug | Debug và Play release có thể có signer khác. |
| Firebase/Google APIs có hạn chế signing certificate | Các SHA-1/SHA-256 mà dịch vụ yêu cầu theo từng build/distribution | Không mặc định một SHA đủ cho mọi provider. |
| Android App Links / Digital Asset Links | **SHA-256 certificate** của APK distribution cần xác minh | File `assetlinks.json` gắn package với certificate fingerprint. |
| APK cài trực tiếp ngoài Play | Certificate của APK ngoài Play | Có thể khác app signing key của Play. |

**Bước kiểm tra không thể bỏ:** lấy **đúng app ID và đúng signer certificate** cho từng kênh. Các dashboard có thể yêu cầu SHA-1, SHA-256 hoặc cả hai tùy tích hợp; không “nâng” mọi yêu cầu thành SHA-256 nếu provider chỉ nhận field SHA-1, và không lấy SHA-1 của upload key rồi cho rằng release Play sẽ hoạt động.

### 7.2. Android OAuth và cấu hình ứng dụng ghi chú

Ví dụ app đăng nhập Google để đồng bộ ghi chú lên backend. Khi chạy debug, OAuth Android client có thể được cấu hình bằng:

```text
applicationId = com.example.notes
SHA-1 = fingerprint chứng chỉ DEBUG của máy/test build
```

Khi bản phát hành được cài qua Play, cần cấu hình client có:

```text
applicationId = com.example.notes
SHA-1 = fingerprint APP SIGNING certificate của Play
```

Ở những nhà cung cấp hỗ trợ thêm SHA-256, đăng ký đúng fingerprint theo tài liệu tương ứng. Có thể tồn tại nhiều OAuth clients cho debug/test/production, nhưng mỗi client phải có **quyền và môi trường backend rõ ràng**; không đưa production OAuth secrets vào debug APK rồi coi certificate là một lớp bảo vệ bí mật đủ mạnh.

Nếu một tài khoản đăng nhập ở debug được nhưng bản Play bị lỗi xác thực, câu hỏi đầu tiên nên là **certificate nào ký bản đang chạy**, chứ không phải vội tạo lại upload keystore. Upload key đúng không đồng nghĩa các dịch vụ phụ thuộc fingerprint cũng đã cấu hình đúng.

### 7.3. App Links với SHA-256 của bản Play

File mẫu `https://notes.example.test/.well-known/assetlinks.json` (domain giả) có thể biểu diễn quan hệ giữa website và app:

```json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.notes",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:...:<FINGERPRINT_APP_SIGNING_THẬT>"
      ]
    }
  }
]
```

Chuỗi fingerprint trên là **placeholder minh họa**, không phải giá trị hợp lệ để triển khai. Phải thay bằng fingerprint SHA-256 thật ở dạng mà Digital Asset Links yêu cầu, file JSON phải được host công khai đúng đường dẫn/HTTPS/content-type theo nền tảng, và app cần khai báo intent-filter/autoVerify phù hợp. Đăng ký nhầm **upload certificate** có thể làm domain verification fail cho APK tải từ Play.

Nếu app hỗ trợ **nhiều certificate có hiệu lực** do upgrade hoặc kênh phân phối khác nhau, cần cân nhắc danh sách fingerprints phù hợp với thiết bị/đường phát hành thật; không xóa cert cũ khỏi cấu hình chỉ vì đã bấm nâng cấp khóa cho một tập thiết bị mới.

### 7.4. Những thư viện đòi “cùng chữ ký”

Một số cơ chế Android dùng **signature-level permission**, tích hợp giữa nhiều apps của cùng hãng hoặc kiểm tra chữ ký của package trên thiết bị. Khi app signing key thay đổi, có thể ảnh hưởng:

- Quyền signature được cấp giữa hai ứng dụng.
- Các API/backend đối chiếu certificate fingerprint.
- App-to-app trust, ContentProvider/IPC có yêu cầu signer.
- Các ràng buộc legacy dùng shared user identity hoặc hành vi update.

Vì vậy **nâng cấp app signing key** cần audit integrations, không chỉ thay một mục trong Play Console rồi chạy lại unit tests. Trong tương lai có nhiều certificate theo Android version, code tự kiểm tra signer cũng cần xử lý signing history/rotation đúng API, không so duy nhất một fingerprint hard-code trong mọi trường hợp.

### 7.5. Debug `signingReport` là thông tin hỗ trợ, không phải nguồn duy nhất

```bash
# Trên repository Android có module :app.
./gradlew :app:signingReport
```

Task này có thể hiển thị fingerprints của các variants được Gradle cấu hình. Nó **không** chứng minh certificate của APK đã được Play ký lại cho người dùng. Với bản Play, đối chiếu **App signing key certificate** ở Console và signer của APK thực được phân phối.

Không upload toàn bộ `signingReport` vào ticket công khai nếu output chứa path/môi trường build hoặc dữ kiện không cần thiết; trích các trường an toàn đúng phạm vi, không in password. Với release secrets chỉ tồn tại trong protected CI, `signingReport` chạy ở máy dev có thể không có thông tin release và đó không phải lỗi nếu thiết kế tách quyền hợp lý.

## 8. Mất hoặc lộ upload key: xử lý khác nhau thế nào?

Đây là nhánh sự cố quan trọng nhất của bài. Giả sử app đã tham gia **Play App Signing**, Google quản lý **app signing key**, còn tổ chức giữ **upload key**. Nếu ổ cứng chứa upload keystore bị hỏng, không thể ký AAB bằng khóa đã đăng ký, nhưng **chứng chỉ trên APK người dùng tải qua Play không tự thay đổi**.

### 8.1. Quy trình khi upload key bị mất

```text
Không còn truy cập được UPLOAD private key
            │
            ▼
Xác minh: đây là upload key, không phải app signing key?
            │
            ▼
Thử quy trình recovery/backup đã được phê duyệt
            │
            ├── Khôi phục thành công
            │      └── Kiểm fingerprint, phân quyền, tiếp tục ký an toàn
            │
            └── Không thể khôi phục
                   │
                   ▼
             Tạo upload key MỚI trong môi trường an toàn
                   │
                   ▼
             Xuất PUBLIC upload certificate mới
                   │
                   ▼
             Yêu cầu RESET UPLOAD KEY trong Play Console
                   │ theo quyền/quy trình hiện hành
                   ▼
             Đợi Play xác nhận key mới có hiệu lực
                   │
                   ▼
             Cập nhật CI secret và test upload ký bằng key mới
                   │
                   ▼
             Xác minh app signing cert vẫn đúng
```

Không coi việc sinh keystore mới là đủ. **Play còn cần chấp nhận upload certificate mới cho ứng dụng đó**. Trong thời gian yêu cầu chưa có hiệu lực, ký AAB bằng key mới rồi tải lên có thể bị Play từ chối. Không hứa thời gian xử lý cố định; tiến độ và quyền xử lý tùy tài khoản, chính sách và trạng thái Play Console.

### 8.2. Khi upload key bị lộ: phải coi là sự cố bảo mật

Nếu keystore và password bị đẩy lên Git, CI logs hoặc artifact, hãy:

1. **Chặn ngay hoạt động ký/upload không cần thiết**; bảo vệ protected release environment.
2. Thu hồi quyền truy cập liên quan và điều tra phạm vi rò rỉ, không post thêm file vào ticket.
3. Nếu có dấu hiệu key có thể được sử dụng trái phép, thực hiện quy trình **reset upload key** qua Play theo quyền/chính sách.
4. Phân biệt rủi ro **upload signing** với quyền **Play Console/API**: kẻ có upload private key vẫn cần các điều kiện/quyền phát hành để đưa app lên đúng Play listing, nhưng không vì thế mà coi rò key là vô hại.
5. Nếu token Play API/CI secret cũng lộ, **rotate/revoke** chúng theo chính sách độc lập.
6. Tạo key mới ở môi trường sạch, lưu có kiểm toán; cập nhật CI sau khi Play xác nhận.
7. Kiểm tra release history, artifacts, audit logs và đường publish cho những hành vi đáng ngờ.

Không chỉ xóa commit cuối rồi tuyên bố file đã biến mất: key có thể đã lưu trong Git history, cache, fork hoặc artifact đã tải về. Giảm phạm vi phát tán, thu hồi theo quy trình và **giả định key có thể đã bị sao chép** nếu có bằng chứng truy cập trái phép.

### 8.3. Reset upload key **không** thay app signing key

| Khía cạnh | Trước reset | Sau reset upload key được Play chấp nhận |
| --- | --- | --- |
| Upload certificate | `U1` | `U2` |
| App signing certificate trên Play | `S1` | **Vẫn S1** |
| Dữ liệu Room của bản đang cài | Có | Không bị xóa chỉ vì reset upload key |
| AAB mới muốn tải | Ký với U1 | Ký với **U2** sau khi effective |
| App Links/OAuth cho bản Play | Thường cấu hình theo S1 | Không tự đổi sang U2 |
| APK update được Play phân phối | Ký bằng S1 | Vẫn theo signer Play phù hợp |

**Bẫy:** sau khi reset U1→U2, kỹ sư chỉnh OAuth/`assetlinks.json` từ S1 sang U2 vì nghĩ “đổi chữ ký app”. Đây là **sai tầng**: upload cert mới dùng ở gói tải lên; certificate của APK phát cho người dùng **không phải U2**.

### 8.4. Phân biệt mất password, mất alias và mất file

- **Quên alias** nhưng còn keystore/password: có thể kiểm tra entries bằng `keytool -list`, không cần rotate key chỉ vì tên alias bị quên.
- **Quên store/key password** nhưng còn file: kiểm tra secret manager/backup hợp lệ; không có một phép “đọc plaintext private key không cần password” đáng tin để giải quyết tùy ý.
- **Mất file keystore** nhưng còn password: password **không tái tạo private key**; thử backup/recovery, sau đó xem upload-key reset.
- **Đổi tên file**: nếu bytes private key/cert vẫn vậy, certificate identity không tự đổi; cần sửa path của Gradle.
- **Thay alias và tạo entry mới**: có thể tạo **private key khác**; Play sẽ nhìn certificate khác, không phải chỉ thay tên.

Không chạy lệnh tạo key mới trên tệp keystore cũ với cùng path khi chưa có backup; nếu ghi đè hoặc tạo entry khác ngoài ý muốn, bạn có thể làm mất đường signing đang hoạt động.

### 8.5. Khi nào chưa nên reset?

Nếu team vẫn khôi phục được upload keystore an toàn và không có nghi ngờ rò rỉ, reset không nhất thiết là bước đầu tiên. Reset tạo thêm công việc phối hợp, thay đổi certificate upload và có thể làm gián đoạn release trong khi yêu cầu chờ hiệu lực. Nhưng nếu có bằng chứng key bị lộ, ưu tiên incident response thay vì tiếp tục dùng key rủi ro chỉ để tránh thay đổi quy trình.

### 8.6. Xác nhận sau reset bằng phát hành test an toàn

Khi Play xác nhận:

1. Đối chiếu fingerprint **U2** của local public certificate với upload cert trên Console.
2. Cập nhật secret store/CI protected release; không commit U2 private key.
3. Tạo AAB ký U2, xác minh certificate signer của AAB.
4. Upload vào **track thử nghiệm hợp lệ** theo quyền và policy, không tự đẩy production nếu chưa được phê duyệt.
5. Cài bản từ Play test track và kiểm app data, Room migrations, WorkManager, Google Sign-In, App Links.
6. Đối chiếu **app signing certificate S1** trên APK nhận từ Play; trừ khi có quy trình app signing key upgrade riêng, nó không phải U2.
7. Thu hồi/giới hạn U1 theo quy trình, cập nhật key inventory và lưu bằng chứng reset/approval.

**Không bảo đảm** mọi thiết bị update thành công chỉ vì AAB được Play chấp nhận; cần test đường nâng cấp đúng versionCode, chữ ký, database migration và các ràng buộc phát hành khác.

## 9. App signing key upgrade: bài toán khác upload-key reset

**App signing key upgrade** là thao tác liên quan tới khóa Play dùng để **ký APK người dùng cài**, không phải chỉ thay chứng chỉ upload. Google Play có thể cung cấp cơ chế upgrade cho những ứng dụng đủ điều kiện, với cách phân phối khóa/chữ ký tương thích tùy Android version và lịch sử phát hành. Không coi nút nâng cấp khóa là thao tác tùy ý luôn có sẵn cho mọi app.

### 9.1. So sánh hai quy trình

| Tiêu chí | Reset **upload key** | Upgrade **app signing key** |
| --- | --- | --- |
| Mục đích | Thay danh tính ký AAB tải lên Play. | Thay/nâng cấp danh tính ký APK phân phối. |
| Private key liên quan | Upload private key do team giữ. | App signing private key do Play quản lý hoặc luồng lịch sử có điều kiện. |
| Đổi cert trên APK người dùng | **Không** chỉ do reset. | **Có thể có**, tùy thiết bị/kênh và chính sách upgrade. |
| OAuth/App Links cert cho bản Play | Thường không đổi. | **Phải đánh giá/cập nhật** các cert được chấp nhận. |
| Rủi ro update/signature permissions | Chủ yếu ảnh hưởng việc upload. | Ảnh hưởng khả năng update/tích hợp chữ ký giữa app. |
| Có thể tự làm bằng một keystore mới trong CI? | **Không**: Play phải chấp nhận U2. | **Không**: cần quy trình key upgrade chính thức. |

### 9.2. Tại sao có thể tồn tại nhiều certificate theo Android version?

Android có các cơ chế hỗ trợ **signing key rotation** tùy phiên bản hệ điều hành và cách phân phối. Khi một app nâng cấp app signing key qua Play, không nên giả định mọi thiết bị và mọi API ngay lập tức nhận APK ký bằng cùng một certificate mới. Những thiết bị có quy tắc update khác nhau có thể cần đường tương thích và certificate cũ.

Thay vì ghi trong tài liệu rằng “sau ngày X mọi máy đều ký S2”, hãy:

1. Đọc điều kiện/cách phân phối nêu trong **Play Console cho chính app đó**.
2. Ghi **fingerprints S1/S2** và phân nhóm thiết bị/Android version theo cơ chế đang áp dụng.
3. Kiểm tra cập nhật tại chỗ trên các API levels được hỗ trợ, bao gồm device cũ đã có dữ liệu Room.
4. Cập nhật OAuth, Firebase, App Links và certificate allowlist ở backend theo **những signer thực tế**.
5. Kiểm tra signature permissions, cross-app integrations và các SDK kiểm chứng package.
6. Không xóa fingerprint S1 khỏi service config khi còn nhóm thiết bị đang dùng S1.

### 9.3. App signing key upgrade không giải quyết mọi vấn đề mất khóa

Nếu app **chưa** dùng Play App Signing và đã tự phân phối APK ký bằng khóa riêng, mất private key gốc có thể làm người dùng **không thể cập nhật tại chỗ** bằng một APK ký khác, tùy khả năng rotation/update path và hạ tầng phân phối cụ thể. Không hứa rằng Play Console sẽ “reset app signing key” giống reset upload key cho mọi trường hợp.

Với app tham gia Play App Signing, nếu Google giữ app signing key, developer **không có bản private key trên laptop để mất theo cách mất upload keystore**. Nhưng nếu đã có hệ thống ký ngoài Play, các rủi ro của khóa riêng đó vẫn tồn tại và phải được quản lý.

### 9.4. Chứng thư mới tác động lên những gì?

```text
APP SIGNING certificate S1 → (nếu upgrade được) S2
        │
        ├── Android update rules / signing lineage
        ├── App Links SHA-256 fingerprints
        ├── Android OAuth client / Firebase SHA configs
        ├── Backend trusted certificate identities
        ├── SDK signature-based allowlists
        ├── Signature-level permissions / cross-app integration
        └── App distribution ngoài Play (nếu có)
```

Đây là checklist điều tra, **không phải tuyên bố** tất cả tích hợp sẽ hỏng. Test dựa trên phiên bản thiết bị và cấu hình triển khai thực tế; một số API hỗ trợ nhiều fingerprints hoặc signing history. Không hard-code duy nhất U1/U2 (upload certificates) để xác thực bản Play nếu mục tiêu thực là S1/S2.

## 10. Phân phối ngoài Play và dữ liệu người dùng khi đổi khóa

Một ứng dụng sổ tay có thể được phát qua Google Play, kênh enterprise và tệp APK cài trực tiếp. **App identity khi cập nhật Android gắn với signing certificate/lineage hợp lệ**, nên đường phân phối cần được quyết định **trước** khi triển khai nhiều kênh.

### 10.1. Cùng application ID không có nghĩa cùng identity

Giả sử:

```text
Google Play:
  applicationId = com.example.notes
  app signing certificate = S1 (Google-managed)

Website tải APK trực tiếp:
  applicationId = com.example.notes
  certificate = E1 (team tự giữ)
```

Nếu S1 khác E1 và không có đường cập nhật/chuyển đổi hợp lệ, APK từ website **không thể mặc nhiên update lên bản cài Play**, mặc dù package name giống nhau. Cố gắng giải quyết bằng cách gỡ app rồi cài lại có thể làm mất dữ liệu Room, attachments và outbox chưa đồng bộ.

### 10.2. Cân nhắc mô hình phát hành sớm

| Mô hình | Điều cần quản lý |
| --- | --- |
| Chỉ phát hành qua Google Play | Phân biệt upload key team giữ với app signing key Play quản lý. |
| Play + cửa hàng khác cần cùng signing identity | Xác định cách dùng/giữ app signing key thích hợp từ đầu; Google-generated key không được giả định có thể export private key. |
| Enterprise APK chỉ trong tổ chức | Có chiến lược certificate, update và phân phối an toàn riêng; không dùng debug key. |
| Nhiều product flavors/application IDs | Mỗi app ID + signing identity + CI protected environment phải được ghi riêng. |
| White-label apps | Quyền sở hữu app/key và khả năng chuyển giao khi hết hợp đồng cần rõ. |

Một quy trình bảo mật tốt không buộc tất cả kênh dùng cùng key nếu đó không phải nhu cầu; nhưng **nếu** yêu cầu update/cài đè xuyên kênh, không thể tùy tiện dùng các key khác nhau rồi trông chờ Android cho phép.

### 10.3. Giữ dữ liệu Room và outbox khi nâng cấp

Signing đúng chỉ cho phép hệ điều hành chấp nhận đường cập nhật; **bảo toàn dữ liệu** còn phụ thuộc code:

- Giữ application ID và dữ liệu app-private theo đường nâng cấp hợp lệ.
- Có Room migration giữa schema của bản 120 và 121.
- Không dùng `fallbackToDestructiveMigration()` để che lỗi schema khi người dùng có ghi chú offline.
- Không để WorkManager upload operation của account A bằng token account B sau restore.
- Kiểm tra content URI grants, attachments và background tasks khi app được update.
- Nếu user đã gỡ/cài lại, không giả định database local tự xuất hiện trở lại.

Khi app v120 đã lưu note chưa đồng bộ, mục tiêu thử v121 phải là **cài cập nhật tại chỗ, mở database cũ và đối chiếu note/outbox**, không chỉ “v121 mở được màn login”.

### 10.4. Chuẩn bị trường hợp chuyển quyền sở hữu sản phẩm

Khi chuyển app giữa tổ chức hoặc chuyển giao từ agency sang khách hàng, cần bàn giao:

1. Quyền quản trị Play Console/ứng dụng theo quy trình phù hợp.
2. Danh mục upload certificate và app signing certificate fingerprints.
3. Ai giữ keystore/upload private key hoặc quy trình reset có quyền yêu cầu.
4. Backup/secret manager policy, account 2FA và release approvals.
5. OAuth/Firebase/App Links/backend certificate integrations.
6. Danh sách phân phối ngoài Play và update dependencies.
7. Release artifacts/provenance/mapping và cách phục hồi CI.

Không bàn giao bằng cách gửi file keystore và password chung trong một email, hoặc upload chúng làm “tài liệu chuyển giao” công khai. Chuyển quyền phải có xác nhận, audit và thu hồi quyền của bên bàn giao.

## 11. Quy trình release được bảo vệ: từ commit tới bản thử trên Play

Phát hành là một **chuỗi các bước có quyền khác nhau**, không phải một lần chạy `bundleRelease` rồi tải file bất kỳ lên Play. Với ứng dụng offline-first, cần kiểm tra cả **khả năng cài cập nhật** và **dữ liệu trong máy** sau update.

### 11.1. Phân vùng quyền CI và người phê duyệt

```text
Developer / Pull request
       │
       ▼
Build + unit/instrumented tests không có production secrets
       │
       ▼
Protected ref/tag + review + quality gate
       │
       ▼
Protected signing environment
       │
       ├── Secret manager cấp keystore và password tạm
       ├── Chạy bundleRelease (versionCode mới)
       ├── Verify upload certificate + checksum AAB
       └── Tạo provenance không có private key
       │
       ▼
Play Console / Play Developer API (quyền hạn chế)
       │
       ├── Upload đến internal/closed track phù hợp
       ├── Xác nhận Play chấp nhận app/track/versionCode
       └── Người được cấp quyền duyệt bước phát hành tiếp
       │
       ▼
Thiết bị test cài từ Play → verify app signing cert
       → kiểm Room/WorkManager/đăng nhập/App Links
```

Một người có quyền sửa code **không nên tự động** có quyền tải private key về máy riêng. Một job chạy mã PR chưa tin cậy **không nên** có cả upload keystore và Play publishing credentials. Kho khóa và quyền publish phải được bảo vệ **riêng**, vì mất một trong hai không nhất thiết đồng nghĩa đã chiếm được toàn bộ kênh release.

### 11.2. Workflow protected ví dụ (không tự upload lên Play)

Ví dụ GitHub Actions sau chỉ **kiểm tra, ký AAB và lưu bằng chứng được phép**. Nó **không** sử dụng Play Developer API, không giả vờ đã publish và không tạo điều kiện chạy release với mã PR từ fork. Để ký thật, tổ chức phải chuẩn bị environment protected có approval và các secrets tương ứng.

```yaml
# .github/workflows/release-signing.yml — ví dụ triển khai
name: Protected Android signing

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  signed_bundle:
    name: Build signed Play upload bundle
    runs-on: ubuntu-latest
    environment: production-signing
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - uses: gradle/actions/setup-gradle@v4

      - name: Restore keystore into temporary protected path
        shell: bash
        env:
          PLAY_UPLOAD_KEYSTORE_B64: ${{ secrets.PLAY_UPLOAD_KEYSTORE_B64 }}
        run: |
          set -eu
          umask 077
          mkdir -p "$RUNNER_TEMP/play-upload"
          printf '%s' "$PLAY_UPLOAD_KEYSTORE_B64" |
            base64 --decode > "$RUNNER_TEMP/play-upload/key.p12"
          chmod 600 "$RUNNER_TEMP/play-upload/key.p12"

      - name: Build upload-signed release AAB
        shell: bash
        env:
          PLAY_UPLOAD_KEYSTORE_PATH: ${{ runner.temp }}/play-upload/key.p12
          PLAY_UPLOAD_STORE_PASSWORD: ${{ secrets.PLAY_UPLOAD_STORE_PASSWORD }}
          PLAY_UPLOAD_KEY_PASSWORD: ${{ secrets.PLAY_UPLOAD_KEY_PASSWORD }}
          PLAY_UPLOAD_KEY_ALIAS: ${{ vars.PLAY_UPLOAD_KEY_ALIAS }}
        run: |
          set -eu
          ./gradlew :app:bundleRelease \
            -PplayUploadSigningEnabled=true
          test -s app/build/outputs/bundle/release/app-release.aab

      - name: Verify AAB signer and record checksums
        shell: bash
        run: |
          set -eu
          aab=app/build/outputs/bundle/release/app-release.aab
          mkdir -p app/build/release-evidence
          jarsigner -verify -verbose -certs "$aab" \
            > app/build/release-evidence/jarsigner-verify.txt
          sha256sum "$aab" \
            > app/build/release-evidence/app-release.aab.sha256
          printf 'commit=%s\nrun=%s\nattempt=%s\n' \
            "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" \
            > app/build/release-evidence/provenance.txt

      - name: Delete temporary signing key copy
        if: always()
        shell: bash
        run: |
          rm -f "$RUNNER_TEMP/play-upload/key.p12"

      - name: Store non-secret release evidence
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: play-upload-bundle-${{ github.run_id }}-a${{ github.run_attempt }}
          path: |
            app/build/outputs/bundle/release/app-release.aab
            app/build/release-evidence/
          if-no-files-found: error
          retention-days: 7
```

**Đây là bộ khung chưa có mọi gate cần thiết để phát hành thật.** Trước khi dùng production:

- Các action tags `@v4` chỉ là ví dụ; **pin commit SHA** và version được phê duyệt theo chính sách supply chain.
- Khóa environment `production-signing` phải có **approval và giới hạn branch/ref**; một `workflow_dispatch` trên nhánh tùy ý không tự bảo vệ được môi trường nếu chính sách không cấu hình.
- Cần có **job gate** độc lập kiểm unit/instrumented tests, Room migration, dependency/security scan và đúng versionCode trước khi ký. Workflow không giả vờ đã chạy các checks đó.
- Lệnh `jarsigner -verify` cần kiểm **kết quả và warnings**; một bước so **certificate fingerprint** với upload certificate Play đã được tổ chức lưu và duyệt còn phải bổ sung.
- Tệp `jarsigner-verify.txt` là báo cáo từ artifact AAB, phải kiểm nội dung trước upload vì certificate subject/đường dẫn có thể không phù hợp chia sẻ rộng.
- Artifact AAB dù không chứa private key vẫn là **bản phát hành cần kiểm soát quyền**; retention 7 ngày chỉ là mẫu, với bản release chính thức cần chiến lược lưu giữ riêng.
- Password và Base64 phải được giữ dưới dạng **secret**; chỉ alias không nhạy cảm mới có thể là GitHub variable. Nếu tổ chức xem alias nhạy cảm, cũng để trong secret.
- Xóa file tạm bằng `rm` là cleanup hợp lý trên runner ephemeral, **không chứng minh secure erase** trên ổ đĩa đã có snapshot/backup; chọn runner trusted, ephemeral và chính sách disk destruction phù hợp.
- Trong tình huống runner bị kill đột ngột, cleanup step **không bảo đảm chạy**; đây là lý do không nên dùng runner tự quản lý dùng chung lâu dài mà không có chính sách cách ly.

### 11.3. Cổng Play upload khác cổng GitHub artifact

`upload-artifact` thành công chỉ chứng minh có file được CI lưu; **không** chứng minh file được Play nhận. Upload Play có các điều kiện như:

- Application ID đúng ứng dụng.
- AAB ký bằng upload certificate Play đang chấp nhận.
- VersionCode phù hợp quy tắc tăng version và không trùng bản đã tải.
- Package metadata, target API và các quy định/phê duyệt của Play tại thời điểm phát hành.
- Track phù hợp, quyền người đăng/upload API và trạng thái review.
- Bản build kiểm thử thực tế đủ điều kiện phát hành theo policy của đội.

Khi Play từ chối, phân loại lỗi **certificate, versionCode, bundle format, quyền, policy hoặc track**; không đổi upload key chỉ vì thấy thông báo upload thất bại mà chưa xác định nguyên nhân.

### 11.4. Bằng chứng cần giữ nhưng không chứa private key

| Artifact | Có thể lưu trong protected release record? | Lý do |
| --- | --- | --- |
| AAB đã ký upload | Có, theo quyền release | Khôi phục đúng artifact nếu cần đối chiếu. |
| AAB SHA-256, commit, run/attempt, versionCode | Có | Nguồn gốc/tính toàn vẹn. |
| Upload certificate fingerprint U1/U2 | Có, public metadata | Đối chiếu keystore và Play. |
| App signing certificate fingerprint S1/S2 | Có, public metadata | Đối chiếu APK nhận từ Play. |
| Keystore `.p12/.jks` chứa private key | **Không** trong release artifact | Secret, thuộc kho khóa riêng. |
| Store/key passwords | **Không** | Secret, cần quản lý tách biệt. |
| Play publishing API credentials | **Không** | Không đưa vào artifact/logs. |
| Mapping file R8 | Có điều kiện, quyền riêng | Tái giải mã crash đúng build. |
| JUnit XML, migration test report | Có sau review dữ liệu test | Bằng chứng quality gate. |
| Thông tin Play track/upload acknowledgement | Có trong audit record có quyền | Phân biệt upload và publish. |

### 11.5. Trước khi nâng versionCode 120→121

Một checklist ngắn:

1. VersionCode **121** trong AAB đúng với release dự kiến và chưa dùng cho artifact khác trên cùng listing.
2. Build dùng protected release environment, upload keystore đúng app.
3. Upload certificate fingerprint khớp Play hiện tại.
4. AAB checksum/provenance được ghi; không có keystore/password trong artifacts.
5. Room migration đã thử từ database v120, **không mất note/outbox**.
6. WorkManager offline retry, đăng nhập/đổi account, Compose navigation được kiểm theo fixture.
7. Release thử từ Play cài đè v120 được trên device matrix, app signing cert và API integrations phù hợp.
8. Chỉ khi phát hành đã được duyệt mới chuyển track production, ghi nhận thay đổi và khả năng rollback/mitigation.

**Lưu ý rollback:** Android thường không cho **downgrade versionCode** cài đè theo đường update thông thường. “Có file bản 120” không đồng nghĩa user đang ở 121 có thể cài lại 120 mà không ảnh hưởng dữ liệu. Kế hoạch rollback cần làm rõ Play track/rollout halt, forward-fix và migration backward compatibility.

## 12. Kiểm thử chữ ký, cập nhật và bảo toàn dữ liệu

Không chỉ kiểm lệnh ký release “exit code 0”. Signing/packaging là một phần trong hành vi ứng dụng khi người dùng nâng cấp và khi các dịch vụ xác minh certificate.

### 12.1. Ma trận 25 ca kiểm thử

| ID | Ca kiểm thử | Expected |
| --- | --- | --- |
| K01 | Debug APK chạy từ Android Studio | Dùng debug certificate, không nhầm upload cert. |
| K02 | CI release thiếu upload keystore path | Fail khi bật signing, không tự dùng debug key. |
| K03 | CI release thiếu store/key password | Fail an toàn, không in secret. |
| K04 | Alias được cấu hình sai | Ký không thành công; không tạo key khác âm thầm. |
| K05 | Keystore PKCS12 mở được | `keytool -list` đọc alias/cert đúng, không lộ private key. |
| K06 | Public certificate PEM được xuất | PEM có certificate, không private key. |
| K07 | AAB ký bằng upload cert U1 đang đăng ký | Chữ ký kiểm được và fingerprint khớp Play. |
| K08 | AAB ký bằng cert U2 khi Play vẫn chấp nhận U1 | Upload bị từ chối theo mismatch; không coi AAB unsigned. |
| K09 | Play chấp nhận AAB release đúng U1 | Chỉ chứng minh upload/policy gate liên quan, chưa kết luận test UX PASS. |
| K10 | APK tải từ Play sau upload U1 | Signer khớp app signing S1, không mặc định U1. |
| K11 | APK tự build bằng upload U1 cài đè bản Play S1 khác U1 | Có thể bị từ chối certificate mismatch; không khuyên uninstall dữ liệu thật. |
| K12 | Google Sign-In hoạt động debug nhưng fail Play | So debug vs Play app signing fingerprint; check OAuth config. |
| K13 | Android App Links fail bản Play | So `assetlinks.json` SHA-256 với app signing cert thực. |
| K14 | Room v120→v121 cài tại chỗ qua Play test track | Giữ note, attachments, outbox và đúng account. |
| K15 | WorkManager pending trước update | Sau update không gửi trùng/sai account, state bền và ACK đúng. |
| K16 | Upload key U1 bị mất, có backup hợp lệ | Khôi phục được và đối chiếu cùng fingerprint. |
| K17 | Upload key U1 mất, không backup | Tạo U2 và xin reset theo Play, chờ hiệu lực. |
| K18 | Reset U1→U2 được xác nhận | AAB mới ký U2, app signing S1 giữ nguyên. |
| K19 | Secret U1 bị lộ | Incident response, kiểm quyền, reset/thu hồi theo policy. |
| K20 | App signing key upgrade S1→S2 (nếu eligible) | Test từng nhóm Android/certificate, OAuth/App Links/update. |
| K21 | Phát hành ngoài Play ký E1 ≠ S1 | Không coi APK E1 là update hợp lệ của bản Play S1. |
| K22 | PR từ fork yêu cầu release keystore | Không cấp secret production; job untrusted chỉ build/test. |
| K23 | GitHub artifact chứa keystore/password | **FAIL nghiêm trọng**, chặn phát tán và incident response. |
| K24 | AAB SHA-256 mismatch sau download | Không upload/cài file chưa xác minh, điều tra provenance. |
| K25 | AAB được Play tiếp nhận nhưng app crash sau nâng cấp | Phân biệt signing PASS với runtime/Room migration FAIL. |

**K02–K04 nên chạy trên bản giả định/CI test không dùng private key thật**; không cố xóa secret trên runner release đang phục vụ sản phẩm để “xem có fail không”. **K17–K20** chỉ thực hiện trên app test hoặc theo quy trình release/incident được cấp quyền, không gửi yêu cầu reset/upgrade thật chỉ để hoàn thành một bài tập.

### 12.2. Test đường nâng cấp trên Play internal test track

Với fixture app v120 đã được Play phân phối:

1. Cài **v120 từ đúng Play test track** lên emulator/thiết bị test.
2. Đăng nhập bằng tài khoản **giả**; lưu note thử có `localRevision=7`, `acknowledgedRevision=6` và outbox op-007 pending.
3. Ghi trạng thái Room/WorkManager bằng **test-only diagnostics an toàn**, không dump note data riêng tư.
4. Upload bản **v121 AAB ký upload key hợp lệ**, được Play chấp nhận và phân phối trên track thử tương ứng.
5. **Cập nhật tại chỗ** v120→v121 qua Play, không uninstall/clear storage.
6. Mở app v121, kiểm Room migration giữ note/outbox; session và sync vẫn scope đúng account.
7. Bật mạng, cho WorkManager retry; backend xác nhận revision thì Room mới lưu ACK và UI cập nhật.
8. Kiểm OAuth/App Links hoạt động trên **APK ký app signing cert của Play**, không chỉ trên local release APK.

**Điều kiện so sánh:** cùng application ID/Play listing/track, phiên bản được test phù hợp với thiết bị. Nếu test không cập nhật được vì bản 121 chưa được phân phối tới tester hoặc versionCode chưa phù hợp, kết quả là **NOT RUN/INCONCLUSIVE** cho upgrade test; không chữa bằng `adb install -r` một APK ký khác lên máy có dữ liệu thật.

### 12.3. Kiểm tra Android certificate trên thiết bị test

Với ứng dụng đang cài, có thể dùng tooling Android phù hợp để xác định APK/certificate của installed package. Trong app nếu cần đọc signing info bằng PackageManager, sử dụng API đã được Android hỗ trợ theo API level và policy.

Ở API 28+, `PackageManager.GET_SIGNING_CERTIFICATES` cùng `PackageInfo.signingInfo` hỗ trợ thông tin certificates và lịch sử ký phù hợp; các API cũ có cơ chế khác và được deprecate. **Đừng tự viết code chỉ lấy signer đầu rồi khẳng định không bao giờ có key rotation/history**. Nhiều chữ ký, lineage và thiết bị cũ cần xử lý khác nhau; security decisions nên tận dụng API/phương pháp xác minh được Android khuyến nghị thay vì tạo một allowlist tự phát.

Ví dụ test-only assertion **không hard-code fingerprint thật**:

```kotlin
// Pseudocode dành cho instrumented verification.
// expectedSigningFingerprints lấy từ cấu hình test bảo vệ,
// KHÔNG lấy từ upload key khi APK đang test là bản Play.
val installedPackage = "com.example.notes"
val expectedSigningFingerprints = playTestConfig.expectedAppSigningShas
val actual = testCertificateInspector.readAcceptedSignerShas(
    packageName = installedPackage
)
check(actual.any { it in expectedSigningFingerprints }) {
    "Unexpected signing certificate for the installed test app"
}
```

Lớp `testCertificateInspector` và `playTestConfig` là **dependency giả định** của harness, không phải Android API sẵn có. Sản phẩm thật cần xác định quy tắc **active signer vs signing history** và phân nhóm Android version trước khi viết assertion bảo mật; không chấp nhận bất kỳ cert nào chỉ vì nó từng xuất hiện trong lịch sử nếu policy yêu cầu signer hiện hành.

### 12.4. Kiểm tra quyền liên quan và file dữ liệu

Một app sổ tay thường có các phụ thuộc cần kiểm sau signing/update:

- **Account/session:** token refresh có đúng account, không để Worker của A dùng token B.
- **Room schema:** migration giữ nguyên note, localRevision, ackRevision và outbox.
- **URI permissions:** ảnh/document được người dùng cấp quyền có còn hợp lệ theo vòng đời grant.
- **Compose navigation/deep links:** App Links đúng SHA-256, route mở đúng note/account sau update.
- **Local notifications/background jobs:** WorkManager cần được khôi phục/đối soát theo constraints, không hứa chạy tức thời.
- **Play Integrity/SDK checks:** nếu sử dụng, verify đúng gói/identity/kết quả server và không nhầm upload key certificate.

Chữ ký hợp lệ là điều kiện phân phối quan trọng; nó **không thay** test nghiệp vụ và bảo mật dữ liệu trong app.

## 13. Runbook sự cố khóa: phân loại đúng trước khi thay đổi gì

Trong sự cố release, dễ xảy ra áp lực “cần đẩy hotfix ngay”. Nhưng tạo keystore mới hoặc hạ permissions sai cách có thể làm vấn đề tệ hơn. Một **runbook** nên quyết định theo nguồn sự cố, loại khóa và bằng chứng đã có.

### 13.1. Triệu chứng khác nhau, bước đầu khác nhau

| Triệu chứng | Có thể là | Hành động đầu tiên |
| --- | --- | --- |
| Gradle báo keystore file không tìm thấy | Path/env secret injection lỗi, hoặc file mất | Kiểm đường path/secret availability; **không tạo key mới ngay**. |
| Gradle báo password không đúng | Store/key password sai, secret bị đổi | Kiểm secret manager/audit; không log plaintext. |
| Gradle báo alias không tồn tại | Alias sai hoặc keystore khác | `keytool -list` với quyền thích hợp, đối chiếu inventory. |
| AAB ký thành công nhưng Play báo upload key mismatch | Certificate của bundle không đúng upload cert Play | So U1/U2 và trạng thái reset, không đổi S1. |
| Play báo versionCode đã dùng/không hợp lệ | Versioning/release policy | Kiểm build metadata, không reset key. |
| App từ Play không đăng nhập Google, debug đăng nhập được | OAuth Android client/cert SHA khác | Kiểm fingerprint **app signing cert S1** và package ID. |
| App Links chỉ hỏng trên bản Play | `assetlinks.json` thiếu S1/S2 | Kiểm domain verification, fingerprints theo distribution. |
| APK local không cài đè APK Play | Signing certificate khác nhau | Kiểm U/S/E và đường phân phối; **không uninstall** để “test sửa” với dữ liệu thật. |
| Người quản lý keystore nghỉ việc | Governance/secret access gap | Quy trình chuyển quyền được audit, recovery drill. |
| Private key xuất hiện trong public repo | Security incident | Hạn chế truy cập, đánh giá rò, reset/rotate theo loại key. |

### 13.2. Incident flow có điểm dừng bắt buộc

```text
Release/signing problem
        │
        ▼
Xác minh đúng applicationId, track, artifact SHA, CI run
        │
        ▼
Lỗi ở bước nào?
        ├── build / missing keystore → cấu hình CI hoặc backup
        ├── AAB signer mismatch   → upload certificate U
        ├── installed APK identity→ app signing certificate S
        ├── OAuth/App Links       → downstream certificate config
        └── runtime/Room/Worker   → test ứng dụng, không reset key
        │
        ▼
Nếu nghi private key lộ:
        ├── dừng upload không cần thiết
        ├── cô lập logs/artifacts, khóa quyền liên quan
        ├── thông báo owner/security theo policy
        └── chọn RESET U hoặc kế hoạch khác dựa trên KEY TYPE
        │
        ▼
Chỉ sau khi root issue và quyền rõ ràng mới thực hiện thay đổi
        │
        ▼
Kiểm thử trên track test + ghi audit/provenance
```

Không dùng cùng một “rotate key” button giả định cho mọi trường hợp. Khi có lỗi OAuth, tăng versionCode hoặc reset upload key **không tự sửa fingerprint** mà provider đang dùng. Khi keystore bị lộ, việc chỉ xóa dòng password trong Gradle code cũng **không thu hồi khóa đã lộ**.

### 13.3. Checklist nhanh khi Play từ chối AAB

1. Có **đúng application ID** của app Play listing không?
2. File thực upload có SHA-256 giống artifact CI protected không?
3. AAB signer fingerprint có trùng **upload certificate** Play đang chấp nhận không?
4. Có yêu cầu reset upload key đang chờ và key mới đã **effective** chưa?
5. VersionCode có tăng đúng/không trùng bản khác trên cùng listing không?
6. App Bundle/target SDK/declarations và yêu cầu phát hành hiện hành có đáp ứng không?
7. Tài khoản/API có đủ quyền upload tới track đó không?
8. Có thông báo policy/review riêng của Play không?

Ghi kết quả thành bảng **bằng chứng**, không chụp toàn bộ Play Console màn có thông tin tài khoản/secret rồi đăng nơi công cộng.

### 13.4. Checklist khi mất quyền truy cập kho khóa

1. Có keystore backup được bảo vệ không?
2. Thông tin unlock còn trong secret manager độc lập không?
3. Alias/certificate fingerprint của bản backup có trùng inventory không?
4. Bản backup có bị sao chép ngoài phạm vi đáng tin không?
5. Team còn quyền Play Console để yêu cầu reset upload key nếu cần không?
6. Ai có quyền phê duyệt incident/change?
7. Có release hotfix bị chặn bởi deadline/policy nào cần phối hợp không?
8. Sau recovery, CI có thể **ký trong môi trường test protected** không?

Với keystore **không có backup**, đừng tự suy rằng fingerprint/certificate PEM đủ để khôi phục private key. **Public certificate không có private key** và không thể dùng để tạo chữ ký hợp lệ mới.

### 13.5. Trường hợp có AAB cũ nhưng mất upload keystore

AAB cũ đã được ký bằng key U1, nhưng **không giúp ký AAB mới** nếu private key U1 không còn. Bạn có thể giữ AAB cũ làm bằng chứng/provenance, dùng nó để đối chiếu signer public cert và kiểm tra version, nhưng không “trích xuất” upload private key từ chữ ký/bundle.

Tương tự, từ APK người dùng tải Play ký S1 không thể khôi phục app signing private key S1. Chữ ký số được thiết kế để public verifier kiểm tra mà **không** lộ private key.

### 13.6. Không lạm dụng command-line để tìm mật khẩu

Không chạy thử hàng nghìn password, gửi keystore lên website “unlock keystore”, chuyển file cho bên thứ ba hoặc ghi mật khẩu vào command history để copy cho tiện. Một số công cụ có thể chấp nhận `-storepass` và `-keypass` trực tiếp nhưng giá trị có thể lộ qua process arguments/history/logs. Nếu có kịch bản tự động thật, dùng secret manager/Gradle integration được duyệt, không in plaintext ra artifacts.

Nếu tổ chức xác định khóa đã mất không thể khôi phục, dùng quy trình **reset upload key** nếu app đủ điều kiện; không tự tìm đường phá mã keystore để bỏ qua kiểm soát.

## 14. Các sai lầm cần tránh khi ký và đóng gói Android

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Gọi mọi keystore là “app signing key”. | Không biết khóa nào mất/đổi, reset sai quy trình. | Inventory tách DEBUG / UPLOAD / APP_SIGNING. |
| Coi certificate PEM là private key. | Không ký được AAB, hiểu sai rủi ro. | Phân biệt public certificate và keystore chứa private key. |
| Cho rằng password tự khôi phục private key đã mất. | Không có artifact cần ký release. | Backup keystore + secret access có kiểm soát. |
| Tạo keystore mới mỗi lần release. | Certificate upload đổi liên tục, Play từ chối. | Giữ một upload identity hợp lệ, reset có phối hợp khi cần. |
| Dùng alias khác rồi nghĩ chỉ đổi tên key. | Có thể ký bằng entry/private key khác. | Kiểm alias và fingerprint trước release. |
| Đặt private key trong public Git repo. | Mọi người có quyền đọc có thể lấy key. | Secret manager/vault; revoke/reset khi lộ. |
| Đẩy password vào `build.gradle.kts`. | Lộ qua Git, fork, build logs. | Protected CI secrets, không log values. |
| Lưu keystore và password trong cùng một attachment. | Đánh mất hai lớp bảo vệ cùng lúc. | Quản lý và phân quyền tách biệt. |
| Dùng Base64 và gọi là encryption. | Bất kỳ ai lấy chuỗi đều decode được bytes. | Treat Base64 secret như raw keystore. |
| Dùng `-storepass SECRET` trong command chia sẻ. | Secret có thể lọt history/arguments. | Interactive/tool integration và secret manager. |
| Không backup upload keystore. | Release bị chặn khi máy hỏng/người nghỉ. | Backup kiểm soát, khôi phục thử định kỳ. |
| Backup ở shared drive ai cũng xem. | Tăng nguy cơ lộ private key. | Vault, least privilege và audit. |
| Cho untrusted PR chạy release signing. | Mã chưa review có thể exfiltrate key/secrets. | Tách trusted protected release environment. |
| Bật secrets trong `pull_request_target` và checkout PR code tùy ý. | Rủi ro lộ production credentials. | Cách ly trusted/untrusted và review workflow. |
| Log toàn bộ `env` khi build fail. | Có thể in store/key password và API token. | Chỉ log tên biến bị thiếu, không value. |
| Upload keystore cùng AAB để “dễ tái hiện”. | Bí mật signer thoát khỏi vault. | Artifact chỉ AAB/checksum/public cert metadata. |
| Chỉ kiểm `bundleRelease` chạy xong. | AAB có thể ký nhầm key/variant. | Verify signer/upload cert, appId, versionCode, checksum. |
| Dùng `apksigner verify` trực tiếp lên AAB. | Sai loại artifact; kết luận không đáng tin. | Kiểm AAB theo bundle/JAR signing, APK theo apksigner. |
| Lấy SHA-256 của AAB rồi cho là certificate fingerprint. | So sánh hai dữ liệu khác bản chất. | Phân biệt file checksum và certificate fingerprint. |
| Lấy upload certificate làm App Links fingerprint cho bản Play. | Domain verification có thể fail. | Dùng app signing certificate của installed Play APK. |
| Lấy debug SHA cho OAuth release Play. | Đăng nhập debug được nhưng release lỗi. | Đăng ký fingerprints theo kênh build thực. |
| Chỉ đăng ký app signing SHA mới, xóa SHA cũ ngay. | Thiết bị còn dùng signer cũ có thể lỗi. | Test upgrade/signer matrix theo Android version. |
| Reset upload key khi backend OAuth lỗi. | Không sửa chứng chỉ của APK Play. | Sửa provider config dựa vào app signing cert. |
| Tạo U2 rồi upload ngay trước khi Play chấp nhận reset. | Play từ chối mismatched upload certificate. | Đợi trạng thái effective, đối chiếu fingerprint. |
| Coi upload-key reset là app-signing-key upgrade. | Cập nhật nhầm certificates và update plan. | Tách U1→U2 khỏi S1→S2. |
| Coi app-signing-key upgrade luôn có sẵn. | Kế hoạch release dựa trên quyền không tồn tại. | Kiểm eligibility và hướng dẫn Console của app. |
| Cho rằng sau upgrade mọi Android version đều dùng S2. | Có thể còn cohort nhận S1, lỗi integrations. | Verify signer thực theo device/track/API. |
| Mất khóa APK ngoài Play rồi hứa Play reset sẽ sửa. | Play không tự thay signer ngoài Play của bạn. | Quản lý riêng đường update của mỗi kênh. |
| Cài APK ký U1 đè bản Play S1 khác U1. | Package certificate mismatch; có thể không cài. | Dùng Play test track/cùng signer hợp lệ. |
| Bảo user uninstall khi update lỗi ký. | Xóa Room/outbox local chưa đồng bộ. | Điều tra certificate/update path, ưu tiên bảo vệ dữ liệu. |
| Dùng `fallbackToDestructiveMigration()` cho app sổ tay offline. | Mất dữ liệu, dù chữ ký/cài đè thành công. | Room migrations có test v120→v121. |
| Chỉ test “app mở lên”. | Bỏ sót OAuth, App Links, pending sync, data migration. | End-to-end upgrade test trên Play test track. |
| Không ghi fingerprints trước khi chuyển giao agency. | Không xác minh được key được bàn giao. | Inventory/public cert fingerprints/owner/audit. |
| Đưa Play API key vào artifact public. | Người ngoài có thể chiếm quyền publish nếu credential đủ. | Protected secret store, rotate/revoke khi lộ. |
| Coi AAB có mặt nghĩa là đã publish. | Nhầm artifact/build/upload/review/rollout. | Lưu trạng thái Play upload/track/release độc lập. |
| Giả định cài downgrade 121→120 luôn an toàn. | Android và Room schema có thể không hỗ trợ. | Forward fix, staged rollout và rollback policy thực. |
| Thấy certificate khác rồi xóa tài khoản app để “sửa”. | Có thể mất dữ liệu/local session, không chữa signing identity. | Xác minh nguồn/kênh và update policy trước. |

### 14.1. Vì sao không nên “thêm chữ ký dự phòng” tùy tiện?

Không thể tùy ý đặt **hai private keys** vào signing config rồi kỳ vọng Android tự chấp nhận bất kỳ khóa nào ở lần update sau. APK signing schemes, nhiều signer và key rotation có quy tắc platform/toolchain cụ thể; một bản ký bằng certificate khác thường không được Android coi là bản cập nhật hợp lệ nếu không có cơ chế lineage/transition được hỗ trợ. **Không** tự chế luồng rotation để vượt qua quy tắc phát hành Play.

### 14.2. Nếu cần đánh giá trạng thái sẵn sàng phát hành

Có thể dùng checklist quyết định:

```text
SIGNED AAB ready?
   │
   ├── Mật khẩu/keystore chưa an toàn → FAIL SECURITY
   ├── Upload fingerprint không khớp → FAIL SIGNING
   ├── VersionCode/track chưa phù hợp → FAIL RELEASE CONFIG
   ├── Room upgrade mất dữ liệu → FAIL DATA SAFETY
   ├── OAuth/App Links signer mismatch → FAIL INTEGRATION
   ├── Chưa test bản phát qua Play → INCONCLUSIVE E2E
   └── Các gate chính xác đạt + authorized approval
          → đủ điều kiện bước phát hành kế tiếp
```

Một chữ ký đúng là **một gate**, không thể thay toàn bộ gate khác. Khi thiếu bằng chứng test nâng cấp trên Play, ghi **INCONCLUSIVE** thay vì “sẽ ổn vì debug chạy được”.

## 15. Bài thực hành: quản lý upload key, xử lý khóa thất lạc và phát hành an toàn

**Đề bài.** Nhóm phát triển ứng dụng sổ tay offline-first **`com.example.notes`**. App dùng Kotlin/Compose, ViewModel/Flow, Room và WorkManager; phát hành qua Google Play và **đã tham gia Play App Signing**. Trong fixture của bài, **Google quản lý app signing key**; team sở hữu upload keystore trên protected release CI. Người học phải phân biệt chữ ký của **AAB tải lên** với chứng chỉ của **APK người dùng nhận**.

### 15.1. Dữ kiện chung của tám ca

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Application ID | `com.example.notes` |
| Upload key hiện tại | Private key **U1** trong `upload-keystore.p12` |
| Upload alias | `play-upload` |
| Upload cert fingerprint | **U1_SHA** (ký hiệu giả, không phải SHA hợp lệ) |
| App signing key của Play | **S1**, Google quản lý |
| App signing cert fingerprint | **S1_SHA** (ký hiệu giả) |
| Debug signer | **D1**, khác U1/S1 |
| Version đang phát hành | **120** |
| Version muốn upload | **121** |
| Tệp build tải Play | `app-release.aab` |
| Tệp cài trên thiết bị người dùng | APK/splits do Play phân phối, ký theo S1 hoặc lộ trình nâng cấp được Play hỗ trợ |
| Dữ liệu cần giữ khi update | Room note `note-42`, `localRevision=7`, `ackRev=6`, outbox `op-007` của `acct-A` |
| Quy tắc nâng cấp | Không uninstall/clear storage giữa v120 và v121 |

**Ký hiệu U1_SHA, S1_SHA, D1 không thể dùng làm certificate fingerprint thật.** Trong một ứng dụng đang vận hành phải thay bằng certificate public metadata có xuất xứ; không tự sao chép giá trị từ bài sang Play Console. **Các ca A–H độc lập**: reset về fixture chung trước mỗi ca, trừ thay đổi được nêu ngay trong ca; đặc biệt không dùng kết quả reset U1→U2 của ca B để giải ca D nếu D không nói key đã reset.

### 15.2. Ca A — Kiểm tra đúng loại chứng chỉ trên từng file

CI đã tạo AAB v121 bằng upload key U1 và Play đã chấp nhận upload lên internal test track. Người kiểm thử tải bản v121 từ Play, lấy thông tin ký của APK đang cài. Team cũng lưu một debug APK đã được ký bằng D1.

**Câu hỏi:**

1. Certificate nào phải có trên **AAB tải lên** nếu app chưa reset upload key?
2. Certificate nào phải có trên **APK cài từ Play** nếu chưa có app signing key upgrade?
3. Chứng chỉ nào thường có trên debug APK?
4. Dùng `jarsigner` hay `apksigner` để kiểm đúng loại artifact?
5. Nếu SHA-256 **của file AAB** khác SHA-256 **certificate U1**, có phải lỗi ký không? Vì sao?
6. Có được kết luận Play đã phát hành production chỉ vì AAB xuất hiện trên internal track không?

### 15.3. Ca B — Mất upload keystore, Google vẫn giữ app signing key

Độc lập với A: laptop của release engineer bị hỏng, upload private key U1 không có backup hợp lệ. Play vẫn giữ S1. Team tạo một upload key mới **U2**, xuất public certificate **U2_SHA** nhưng chưa có xác nhận reset của Play.

**Câu hỏi:**

1. Team có thể dùng U2 ký AAB rồi upload ngay trước khi Play chấp nhận không?
2. Quy trình chính thức cần đi qua đâu và ai phải có quyền?
3. Trong giai đoạn chờ, APK người dùng cũ được ký bằng S1 có tự đổi chữ ký không?
4. Sau khi reset được Play chấp nhận, file nào đưa vào secret manager/CI, file nào gửi khi yêu cầu public certificate?
5. OAuth/App Links đã cấu hình theo S1 có cần thay thành U2_SHA chỉ vì reset upload key không?
6. Nêu hai bằng chứng cần xác nhận sau khi upload AAB v121 ký bằng U2.

### 15.4. Ca C — Keystore còn nhưng quên password

Độc lập với A/B: tệp `upload-keystore.p12` vẫn nằm trong vault đúng phiên bản, alias `play-upload` theo inventory; tuy nhiên người mới không biết password, và một teammate muốn dùng dịch vụ web “unlock keystore” miễn phí.

**Câu hỏi:**

1. Có nên tải keystore lên website bên thứ ba không?
2. Password còn thiếu có thể lấy từ public certificate PEM không?
3. Nên kiểm tra nguồn recovery nào trước?
4. Nếu chỉ quên alias nhưng có password, công cụ nào kiểm được entries?
5. Khi không thể khôi phục khả năng sử dụng U1, trường hợp này có thể xử lý bằng upload-key reset không?
6. Một bản sao keystore còn nhưng có bằng chứng đã bị người ngoài truy cập thì cần xử lý gì ngoài việc khôi phục password?

### 15.5. Ca D — Debug Google Sign-In được nhưng Play release lỗi

Độc lập với A–C: ứng dụng đăng nhập Google thành công khi cài debug APK ký D1. Team đã cấu hình OAuth Android client cho `com.example.notes` với **D1_SHA** và **U1_SHA** nhưng **không có S1_SHA**. Bản v121 tải từ Play vẫn dùng S1.

**Câu hỏi:**

1. Những chứng chỉ nào đang được dùng ở build debug, AAB upload và APK Play?
2. Vì sao OAuth của bản Play có thể lỗi dù upload key đúng?
3. Nên bổ sung fingerprint nào theo cấu hình provider đang dùng?
4. Nếu Android App Links cũng không hoạt động ở bản Play, fingerprint nào cần có trong `assetlinks.json`?
5. Có nên reset U1 hoặc tạo U2 chỉ để sửa Sign-In không?
6. Kết quả đăng nhập trên debug có chứng minh bản Play đã PASS không?

### 15.6. Ca E — Nghĩ cùng application ID là đủ để cập nhật

Độc lập với A–D: người dùng đã cài bản v120 từ Google Play ký S1. Team đưa lên website một APK v121 tự ký bằng upload private key U1; trong ca này **U1 khác S1**. Người dùng thử `adb install -r app-release.apk` để cập nhật.

**Câu hỏi:**

1. Android có thể từ chối cập nhật vì điều gì?
2. Việc cả hai có application ID `com.example.notes` có đủ không?
3. Có nên hướng dẫn người dùng uninstall rồi cài APK v121 website không?
4. Để test nâng cấp chính xác của bản Play, nên dùng kênh nào?
5. Ngoài chữ ký, cần kiểm data gì của Room/WorkManager trước/sau update?
6. Nếu sản phẩm thực sự cần cập nhật xuyên hai cửa hàng, phải quyết định điều gì **trước** khi phát hành?

### 15.7. Ca F — Release workflow lộ upload keystore

Độc lập với A–E: một contributor thêm `upload-keystore.p12` và file chứa `PLAY_UPLOAD_STORE_PASSWORD` vào Git để “CI build dễ hơn”. Nhánh này đã được push tới một fork; CI còn upload cả folder chứa keystore vào artifact.

**Câu hỏi:**

1. Có thể coi key an toàn vì repo chính đã xóa commit chứa file không?
2. Nêu những nơi bản copy có thể còn tồn tại.
3. Hai nhóm quyền/bí mật nào cần xem xét riêng: **upload key** và **Play publishing/API**?
4. Hành động đầu tiên của incident response là gì?
5. Có thể chỉ đổi password keystore mà chắc chắn kẻ đã copy private key không dùng được không?
6. Quy trình phát hành nào ngăn untrusted PR tiếp cận production signing secrets?

### 15.8. Ca G — Đề xuất nâng cấp app signing key S1→S2

Độc lập với A–F: Play Console cho app test trong ca này hiển thị một lựa chọn nâng cấp app signing key **S1→S2** và team đang xem xét. Bản cũ v120 đã được cài trên nhiều Android API khác nhau; app sử dụng App Links, Google Sign-In và một signature permission để chia sẻ thông tin với app cùng tổ chức.

**Câu hỏi:**

1. Quy trình này có giống reset U1→U2 không?
2. Có thể mặc định ngay sau upgrade tất cả thiết bị đều dùng S2 không?
3. Nêu ít nhất bốn thành phần cần audit khi app signer thay đổi.
4. App Links có nên loại S1_SHA ngay sau khi tạo S2_SHA không?
5. Cần thử những nhóm thiết bị/cách cài/update nào?
6. Nếu Play Console không cho một app khác dùng nâng cấp key, có được tự tạo S2 và upload như thường không?

### 15.9. Ca H — Chữ ký Play hợp lệ nhưng dữ liệu offline mất

Độc lập với A–G: Play chấp nhận AAB v121 ký U1; thiết bị cập nhật tại chỗ v120→v121 với certificate S1. Nhưng Room migration từ schema cũ đã vô tình dùng destructive fallback: note-42 và outbox op-007 bị mất, dù màn đăng nhập và Compose khởi chạy.

**Câu hỏi:**

1. Signing gate và Play upload gate có PASS không?
2. Có thể báo release overall PASS vì APK đã cài được và signer đúng không?
3. Những assertions nào phải tồn tại ở upgrade test để phát hiện dữ liệu mất?
4. Cách sửa là thay upload key hay sửa Room migration?
5. Nếu outbox bị mất trước khi server ACK, tác động gì tới offline-first UX?
6. Vì sao test cài APK lên database trống không đủ?

### 15.10. Đáp án tự đối chiếu

| Ca | Kết luận chính xác |
| --- | --- |
| A — AAB | Ký bằng **U1**, upload certificate U1_SHA; dùng công cụ JAR/bundle signing để verify. |
| A — APK Play | Ký bằng **S1**, app signing certificate S1_SHA; dùng `apksigner` cho APK. |
| A — Debug | D1, không lấy D1 để xác thực bản Play. |
| A — Hai loại SHA-256 | File checksum khác certificate fingerprint; không so chúng với nhau như cùng đại lượng. |
| A — Release | Internal track ≠ production publish, phải xét track/review/rollout. |
| B — Trước reset | U2 chưa được Play chấp nhận thì không thể mặc định dùng để upload app hiện có. |
| B — Quy trình | Quyền Play Console phù hợp → yêu cầu reset upload key → chờ xác nhận → cập nhật CI → test upload. |
| B — S1 | **Không đổi chỉ vì reset U1→U2**, dữ liệu user không bị xóa bởi reset. |
| B — Secrets | U2 private key/keystore trong vault; public certificate U2 PEM cho thủ tục Play nếu yêu cầu. |
| B — OAuth/App Links | Vẫn cấu hình theo signer APK Play S1, **không** thay thành U2_SHA. |
| B — Verify | Play upload chấp nhận bundle signer U2 và installed APK vẫn signer S1; kiểm data/UX riêng. |
| C — Website unlock | **Không** đưa private key/keystore lên dịch vụ web tùy tiện. |
| C — PEM/password | Public certificate không chứa password/private key; recovery qua vault/backup/owner role. |
| C — Alias | `keytool -list` khi có quyền mở keystore. |
| C — Khi mất khả năng ký | Nếu app dùng Play App Signing và không khôi phục được U1, dùng quy trình reset upload key. |
| C — Nghi rò | Incident response/reset/thu hồi quyền, không chỉ lấy lại password. |
| D — Root cause | Debug dùng D1, AAB dùng U1, Play APK dùng S1; OAuth chưa đăng ký fingerprint S1 phù hợp. |
| D — App Links | Cần SHA-256 certificate S1 theo Play distribution; cấu hình domain/assetlinks đúng. |
| D — Không rotate | Không tạo U2/reset upload key để chữa lỗi OAuth/App Links. |
| D — Test | Debug login PASS không chứng minh Play release login PASS. |
| E — Cài đè | S1 khác U1 có thể gây incompatible signing certificate khi update. |
| E — Data | Không uninstall dữ liệu thật; test upgrade từ Play test track, kiểm Room/outbox/attachments/account. |
| E — Nhiều cửa hàng | Quyết định signing identity và update path trước khi phân phối. |
| F — Rò key | Xóa commit không xóa fork/Git history/cache/artifacts đã tải. |
| F — Incident | Chặn phát tán, hạn chế quyền, đánh giá phạm vi, reset upload key theo Play; xem Play API credentials riêng. |
| F — Password | Nếu key bytes và password từng lộ, chỉ đổi password trên bản của mình không thu hồi bản đã copy. |
| F — CI | Protected environment, least privilege, không cấp secrets cho untrusted PR. |
| G — Upgrade | S1→S2 là **app signing key upgrade**, không phải upload U1→U2. |
| G — Thiết bị | Không mặc định tất cả dùng S2; verify signer/update theo Android API và Play eligibility. |
| G — Integration | OAuth/Firebase, App Links, signature permissions, backend/SDK allowlist, cross-store updates. |
| G — SHA | Không xóa S1_SHA khi còn cohort dùng S1; không tự upgrade bằng keystore mới nếu Play không hỗ trợ. |
| H — Gates | Signing và upload có thể PASS, **release overall FAIL** vì mất dữ liệu offline. |
| H — Sửa | Fix Room migration, không đổi upload key; test từ DB cũ có note/outbox pending. |
| H — Offline-first | Mất op-007 có thể làm thay đổi local chưa được server nhận bị mất vĩnh viễn. |

### 15.11. Checklist cuối trước khi phát hành Android qua Play

1. **Application ID và Play listing** đúng app đang phát hành.
2. **VersionCode** mới hợp lệ, không nhầm variant debug/staging.
3. **Play App Signing status** của app được xác nhận trên Console.
4. **Upload certificate** U đang active được ghi inventory; **app signing certificate** S được ghi riêng.
5. Keystore và password ở **secret manager** có quyền/audit, không trong Git/artifact.
6. Có backup/recovery drill cho upload key; không tạo key mới mỗi release.
7. Protected CI chỉ ký từ trusted ref với approval, không chạy code PR tùy ý cùng secrets.
8. AAB thực được ký bằng **upload key active**, signer verify thành công, không có warnings chưa xử lý.
9. Checksum SHA-256 của AAB và run provenance gắn cùng commit/attempt.
10. Không đưa upload keystore/private key, password, publishing token vào reports hoặc artifacts.
11. Google Play chấp nhận đúng upload cert và versionCode; trạng thái track/review được ghi riêng.
12. APK phát qua Play có app signing cert được dự kiến, không nhầm với upload cert.
13. OAuth/Firebase/App Links có fingerprints đúng **bản phân phối**, bao gồm rotation cohorts nếu có.
14. Test **update tại chỗ** từ bản đã cài, không uninstall/clear storage để “làm sạch”.
15. Room migration giữ note, revision, attachments và outbox.
16. WorkManager retry đúng account, không gửi trùng hoặc mất offline edits sau update.
17. Test trên device/API matrix được hỗ trợ và ít nhất một Play internal testing path.
18. Với upload-key reset, chỉ ký U2 sau khi Play xác nhận U2 active; không tự đổi S.
19. Với app-signing-key upgrade, audit update path/signing history/permissions/fingerprints trước rollout.
20. Có rollback/forward-fix/incident-response runbook và record người phê duyệt.

### 15.12. Tài liệu nền tảng để đối chiếu với phiên bản Play hiện hành

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): ký APK/AAB, Play App Signing và các kiểu key.
- [Google Play Console Help — Use Play App Signing](https://support.google.com/googleplay/android-developer/answer/9842756): cấu hình app signing, upload key và các tùy chọn quản lý/đổi khóa.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): AAB, phân phối APK/splits và test trên thiết bị.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): verify signature và certificates của APK.
- [Android Developers — Android App Links](https://developer.android.com/training/app-links): cấu hình deep links/verification và Digital Asset Links.
- [Digital Asset Links — Asset Links JSON](https://developers.google.com/digital-asset-links/v1/getting-started): package và certificate SHA-256 fingerprints.
- [Android Developers — Room migration](https://developer.android.com/training/data-storage/room/migrating-db-versions): test nâng cấp và bảo toàn dữ liệu.
- [Android Developers — Play Integrity](https://developer.android.com/google/play/integrity): các tín hiệu integrity, không nhầm với upload-key certificate.
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/): quy trình/điều kiện phát hành, reset upload key và hỗ trợ app signing tại thời điểm triển khai.

**Kết luận:** quản lý **upload key, keystore và Play App Signing** bắt đầu từ việc hiểu **hai danh tính khác nhau**: nhóm phát triển dùng upload private key ký AAB gửi Play, còn Play dùng app signing private key ký APK giao người dùng. Vì vậy **reset upload key U1→U2 không tự đổi app signing certificate S1**, không sửa lỗi OAuth/App Links do cấu hình sai S1 và không làm mất Room data. Ngược lại, **app signing key upgrade S1→S2** có thể ảnh hưởng cập nhật, phân phối và các dịch vụ dựa vào signer; phải qua quy trình chính thức và kiểm thử từng nhóm thiết bị. Một release an toàn cần keystore/secret manager được bảo vệ, xác minh certificate **đúng tầng**, CI protected có provenance, và kiểm thử nâng cấp tại chỗ để bảo toàn ghi chú cùng outbox. **Khóa đúng giúp cập nhật được; migration và nghiệp vụ đúng mới giúp người dùng không mất dữ liệu.**
