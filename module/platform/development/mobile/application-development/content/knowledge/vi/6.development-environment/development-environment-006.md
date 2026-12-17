# Tổ chức kho mã, cấu hình môi trường và tài liệu khởi tạo

## 1. Vì sao môi trường phát triển là một phần của chất lượng ứng dụng?

Một ứng dụng có thể chạy tốt trên máy của người viết mã nhưng thất bại khi đồng nghiệp tải về, khi pipeline CI dựng bản phát hành, hoặc khi kỹ sư kiểm thử cần kết nối máy chủ thử nghiệm. Những lỗi như sử dụng nhầm API production, thiếu quyền ký iOS, không thống nhất phiên bản SDK hay nhập nhầm khóa bí mật thường xuất phát từ cách tổ chức dự án và cấu hình thiếu rõ ràng.

Trong chương **Môi trường phát triển** của module **MOBILE_APPLICATION_DEVELOPMENT**, người học xây dựng quy ước để thiết kế, kiểm thử và phát hành ứng dụng trên **Android và iOS**. Các quy ước cần phục vụ cả SDK gốc, vòng đời ứng dụng, quyền thiết bị, lưu trữ ngoại tuyến, tác vụ nền và quyết định có dùng công nghệ đa nền tảng hay không. Mục tiêu không phải tạo nhiều thư mục cho đẹp, mà là để bất kỳ thành viên được cấp quyền phù hợp nào cũng có thể **dựng đúng ứng dụng, đúng môi trường và giải thích được nguồn gốc của bản build**.

Sau bài học, người học có thể:

- Chọn cách tổ chức một hay nhiều repository cho ứng dụng Android/iOS và xác định ranh giới module, mã chia sẻ, cấu hình, kiểm thử và tài liệu.
- Phân biệt môi trường phát triển, kiểm thử, staging và production với cấu hình build, thông tin bí mật và dữ liệu người dùng.
- Thiết lập quy ước Android build variants và iOS schemes/configurations; hiểu giới hạn của file `.env` trong ứng dụng mobile.
- Quản lý phiên bản công cụ, dependency, signing và tài liệu khởi tạo sao cho đồng nghiệp/CI có thể tái tạo bản build.
- Thiết kế checklist onboarding, xử lý sự cố, xác minh cấu hình và bàn giao trước khi phát hành.

## 2. Ba câu hỏi cần trả lời trước khi tạo cấu trúc thư mục

Trước khi chọn monorepo hay tách kho, thống nhất ba điều:

1. **Một thay đổi nghiệp vụ ảnh hưởng đến những thành phần nào?** Ví dụ đổi trạng thái đơn giao có thể cần sửa Android, iOS, hợp đồng API và dữ liệu dùng chung.
2. **Những ai sở hữu và phát hành từng phần?** Android/iOS có cùng nhóm, lịch phát hành và quy trình review hay mỗi nền tảng độc lập?
3. **Đầu vào nào cần tái tạo một bản build?** Mã nguồn, phiên bản SDK, dependency đã khóa, cấu hình môi trường, signing, biến CI và quyền vào dịch vụ bên ngoài.

Một cấu trúc tốt có các tính chất kiểm chứng được:

| Nguyên tắc | Dấu hiệu đạt |
| --- | --- |
| **Dễ tìm** | Từ màn hình hoặc tính năng biết đường tới presentation, domain, data, platform adapter và test tương ứng |
| **Ranh giới rõ** | Mã Android không vô tình dùng API iOS, mã domain không phụ thuộc trực tiếp SDK camera/notification |
| **Dễ tái tạo** | Hai máy cùng công cụ và cấu hình có thể build/test theo tài liệu; khác biệt có lý do và được ghi nhận |
| **An toàn** | Mật khẩu, private key, token CI và certificate không nằm trong lịch sử Git |
| **Phân môi trường nhất quán** | Bản dev không âm thầm gửi dữ liệu sang production; Android/iOS trỏ tới backend tương ứng |
| **Dễ kiểm chứng** | Build variant/scheme và nguồn cấu hình được hiển thị trong log CI hoặc thông tin build ở nơi phù hợp |
| **Dễ tiếp nhận thành viên mới** | README dẫn đến đường chạy mẫu, yêu cầu công cụ, thiết lập quyền và cách xử lý lỗi phổ biến |

Tài liệu phải khớp mã nguồn đang tồn tại. Ví dụ dưới đây là **mẫu đề xuất**, không phải cấu trúc mặc định do Android Studio, Xcode hay framework tự sinh ra.

## 3. Chọn mô hình repository phù hợp

### 3.1. Một kho mã (monorepo)

Monorepo giữ Android, iOS, tài liệu và phần chia sẻ trong cùng một lịch sử Git. Cách này phù hợp khi hai nền tảng phát triển cùng một sản phẩm và cần review thay đổi đồng bộ.

**Lợi ích:** cùng tham chiếu một commit cho hợp đồng nghiệp vụ, tài liệu và kiểm thử; dễ mở pull request chỉnh nhiều nền tảng; CI có thể xác định phần bị ảnh hưởng.

**Chi phí:** repository lớn hơn, pipeline phải tách công việc cho đúng nền tảng, phân quyền đọc/ghi có thể khó hơn nếu nhiều nhóm hoặc tích hợp chứa tài sản cần hạn chế riêng.

### 3.2. Hai kho Android và iOS, có hợp đồng chung

Hai repository độc lập hợp lý nếu nhóm, lịch phát hành hoặc yêu cầu quyền truy cập tách biệt. Tuy nhiên, cần có **phiên bản hợp đồng API, chuẩn dữ liệu, thiết kế UI và quy trình đối chiếu tính năng** rõ ràng để tránh một nền tảng âm thầm khác nền tảng kia.

**Chi phí:** thay đổi liên nền tảng cần theo dõi nhiều pull request/phiên bản; việc tìm toàn bộ lịch sử tính năng có thể khó hơn. Khi phụ thuộc vào thư viện dùng chung, cần cách phát hành/tag/version để mỗi ứng dụng biết chính xác đang dùng phiên bản nào.

### 3.3. Kho mã đa nền tảng

Với **Flutter**, **React Native** hoặc **Kotlin Multiplatform**, kho mã thường có phần chia sẻ nhưng vẫn cần thư mục Android/iOS cho SDK native, signing và cấu hình nền tảng.

| Lựa chọn | Phần thường chia sẻ | Phần vẫn cần chú ý riêng |
| --- | --- | --- |
| Android Kotlin + iOS Swift native | API contract, tài liệu, quy tắc nghiệp vụ được viết nhất quán | Hai dự án build, UI, permission, signing, vòng đời |
| Flutter | Phần lớn UI và logic Dart | Android Gradle, iOS Xcode, plugin/platform channel, quyền, phát hành |
| React Native | UI/logic JavaScript hoặc TypeScript | Android/iOS native modules, runtime và bridge, SDK, signing |
| Kotlin Multiplatform | Domain, dữ liệu, networking và phần UI tùy kiến trúc | Xcode integration, adapter quyền/nền, dependency hệ điều hành |

**Quy tắc:** kho mã chia sẻ không làm mất nhu cầu kiểm thử riêng trên Android và iOS; một plugin camera hoặc tác vụ nền vẫn chịu giới hạn của từng hệ điều hành.

## 4. Một cấu trúc thư mục tham khảo

Giả sử sản phẩm giao nhận tên **Delivery**, có Android, iOS, một số hợp đồng kỹ thuật dùng chung và tài liệu vận hành. Cấu trúc có thể là:

~~~text
delivery-mobile/
├── README.md
├── CONTRIBUTING.md
├── .gitignore
├── .editorconfig
├── docs/
│   ├── setup-android.md
│   ├── setup-ios.md
│   ├── architecture.md
│   ├── environments.md
│   ├── api-contract.md
│   ├── testing.md
│   ├── release.md
│   └── troubleshooting.md
├── android/
│   ├── app/
│   ├── core/
│   │   ├── domain/
│   │   ├── data/
│   │   └── designsystem/
│   ├── features/
│   │   ├── orders/
│   │   └── deliveryproof/
│   ├── gradle/
│   │   ├── wrapper/
│   │   └── libs.versions.toml
│   ├── build.gradle.kts
│   ├── settings.gradle.kts
│   └── gradlew
├── ios/
│   ├── Delivery.xcodeproj/
│   ├── Delivery/
│   ├── Features/
│   │   ├── Orders/
│   │   └── DeliveryProof/
│   ├── Core/
│   │   ├── Domain/
│   │   ├── Data/
│   │   └── DesignSystem/
│   ├── Config/
│   │   ├── Base.xcconfig
│   │   ├── Development.xcconfig
│   │   ├── Staging.xcconfig
│   │   └── Production.xcconfig
│   └── DeliveryTests/
├── contracts/
│   └── api/
├── scripts/
│   ├── check-environment.sh
│   └── verify-config.sh
└── .github/
    └── workflows/
        ├── android-ci.yml
        └── ios-ci.yml
~~~

Đây là sơ đồ **minh họa trách nhiệm**, không có nghĩa các script, workflow hoặc module đã tồn tại sẵn. Với dự án thực, chỉ thêm đường dẫn khi có người sở hữu và mục đích rõ. Nếu chọn Flutter/React Native, thay phần ứng dụng bằng cấu trúc framework tương ứng, vẫn giữ nhóm `docs/`, `contracts/` và cấu hình native cần thiết.

### 4.1. Tổ chức theo tính năng hay theo lớp?

- **Theo tính năng** (`features/orders`, `features/deliveryproof`): mã giao diện, state và logic gần nhau, dễ review một luồng sản phẩm.
- **Theo lớp** (`presentation`, `domain`, `data`): dễ làm rõ hướng phụ thuộc, tái sử dụng giao diện repository, chuẩn hóa các thành phần nền.
- **Kết hợp:** tổ chức tính năng ở mức cao, bên trong mỗi tính năng có presentation/domain/data nếu cần; phần thật sự dùng chung được đưa vào `core/` hoặc module chia sẻ.

Chọn ranh giới từ **thay đổi có khả năng xảy ra**, không chỉ từ loại file. Không nên đưa tất cả hàm vào `utils/` hoặc tạo một module “common” chứa mọi phụ thuộc, vì sẽ làm ranh giới kiến trúc mất ý nghĩa.

### 4.2. Quy tắc phụ thuộc

~~~mermaid
flowchart TD
    UI["Feature UI / màn hình"] --> UC["Use case / domain"]
    UI --> DS["Design system"]
    UC --> API["Repository interface"]
    AD["Data adapter"] --> API
    AD --> DB["Local storage"]
    AD --> NW["Backend client"]
    PL["Platform adapter"] --> OS["Android/iOS SDK"]
    UC --> PA["Platform capability interface"]
    PL --> PA
~~~

Mũi tên chỉ việc **một phần sử dụng hoặc triển khai hợp đồng**. Khi triển khai dependency injection, phải làm rõ thành phần nào xây dependency và nơi nào tạo instance, không buộc domain tự khởi tạo SDK hoặc database. Việc chia module Gradle/Xcode chỉ có ích khi giúp kiểm soát hướng phụ thuộc và chu kỳ build; dự án nhỏ có thể bắt đầu gọn hơn.

## 5. Những tệp nên theo dõi trong Git và những thứ cần loại trừ

### 5.1. Những gì thường nên commit

| Nhóm | Ví dụ | Lý do |
| --- | --- | --- |
| Mã và cấu hình build | Kotlin/Swift/Dart/TypeScript, Gradle Kotlin DSL, file dự án Xcode | Tái tạo cách build |
| Công cụ wrapper và phiên bản | Gradle wrapper cùng checksum/phân phối đáng tin, catalog dependency, công cụ quản lý phiên bản | Giảm lệch phiên bản giữa máy và CI |
| File khóa dependency | Lockfile phù hợp hệ sinh thái như `Package.resolved`, `Podfile.lock`, `pubspec.lock`, `package-lock.json` hoặc `yarn.lock` | Biết phiên bản dependency đã được chọn trong ứng dụng |
| Cấu hình môi trường **không chứa secret** | Android flavors, iOS `.xcconfig` được kiểm tra, file ví dụ `.env.example` | Biết cách chọn endpoint và tên môi trường |
| Tài liệu và kiểm thử | README, ADR, setup, test, CI workflow, API schema | Hỗ trợ onboarding và thay đổi có kiểm chứng |

Việc commit lockfile phụ thuộc loại dự án và công cụ; với **ứng dụng** cần build lặp lại, nên có chính sách khóa dependency rõ ràng và nhất quán cho CI. Hạn chế dùng version wildcard hoặc phụ thuộc `latest` không kiểm soát ở các đường build chính.

### 5.2. Những gì không nên commit

- Private key, `.p12`, provisioning/certificate bí mật, keystore phát hành, mật khẩu ký APK/AAB.
- Token truy cập API hoặc Git, tài khoản dịch vụ, khóa bí mật backend, mật khẩu database và nội dung thực tế trong secret store.
- `local.properties` và các file chỉ mô tả đường SDK hoặc cấu hình máy cá nhân.
- Thư mục build/cache như `build/`, `DerivedData/`, IDE cache không cần chia sẻ và tập tin log chứa dữ liệu nhạy cảm.
- File `.env.local` hoặc tên tương tự chứa cấu hình cá nhân/secret; **không** bỏ qua `.env.example` đã làm sạch.

Ví dụ `.gitignore` chỉ mang tính tham khảo, cần điều chỉnh theo cấu trúc thật:

~~~gitignore
# Android / local machine
**/build/
**/local.properties
*.jks
*.keystore

# Xcode / developer machine
**/DerivedData/
*.p12
*.mobileprovision

# Local environment
.env
.env.local
.env.*.local
**/Secrets.local.xcconfig
**/secrets.properties

# Các file ví dụ không chứa bí mật vẫn được commit:
!.env.example
~~~

Không áp dụng kiểu loại trừ bừa bãi `*.xcconfig` hoặc toàn bộ thư mục `Config/`, vì cấu hình build iOS đã kiểm tra nên được theo dõi trong Git. Cần xem xét ngoại lệ cho file được sinh mà hệ thống build thực sự yêu cầu. Quan trọng hơn: **Git ignore không xóa bí mật đã từng commit**; nếu secret đã lộ, phải thu hồi/đổi secret và xử lý lịch sử/phạm vi truy cập theo quy trình bảo mật.

## 6. Thiết kế ma trận môi trường trước khi viết biến cấu hình

**Môi trường chạy/backend** và **kiểu build** là hai trục khác nhau:

- **Environment:** dịch vụ nào được sử dụng, dữ liệu thuộc phạm vi nào (`development`, `staging`, `production`).
- **Build configuration:** ứng dụng được biên dịch với chế độ tối ưu/debug nào (`debug`, `release`) và có thể khác theo nền tảng.
- **Deployment channel:** bản build được cài bằng máy cá nhân, internal testing, TestFlight hay kho ứng dụng chính thức; cùng một cách build chưa nói hết môi trường đích.

Đừng mặc định `debug == development` hay `release == production`. Một bản **stagingRelease** là tình huống hợp lệ để thử gần với phát hành thật nhưng vẫn tránh dùng dữ liệu production.

| Trục | Development | Staging | Production |
| --- | --- | --- | --- |
| Backend | Server dev hoặc mock có kiểm soát | Hệ thống gần production, dữ liệu kiểm thử | Hệ thống phục vụ người dùng |
| App ID/bundle ID | Đuôi `.dev` để cài song song | Đuôi `.staging` hoặc ID riêng | App ID chính thức |
| Tên/biểu tượng | Phân biệt rõ “DEV” | Phân biệt rõ “STAGING” | Nhãn sản phẩm chính thức |
| Telemetry | Log kỹ thuật có kiểm soát, không lộ dữ liệu nhạy cảm | Thu thập lỗi và đo kiểm thử | Thu thập theo chính sách riêng tư |
| Push/deep link | Credential và domain riêng khi cần | Dùng thử cấu hình liên kết thật | Credential, domain và policy chính thức |
| Dữ liệu offline | CSDL tách theo app ID và phiên bản schema | Kiểm thử migration/khôi phục | Dữ liệu thật, chính sách xóa và backup |
| Quyền thiết bị | Cùng đường cấp quyền, tránh nới quyền vô cớ | Gần điều kiện thật | Chỉ các quyền được chấp nhận |
| Phát hành | Thiết bị nội bộ | Kênh kiểm thử thích hợp | Kênh store được duyệt |

Điểm dễ nhầm: khác `API_BASE_URL` **không đủ** để tạo một môi trường cách ly. Push/APNs/FCM, Universal Links/App Links, OAuth redirect URI, database offline, log và analytics cũng phải gắn với môi trường phù hợp. Có thể cần một số nguồn lực chung, nhưng phải được quyết định và kiểm soát rõ, không xảy ra do cấu hình thiếu.

## 7. Tách cấu hình công khai, secret và feature flag

### 7.1. Cấu hình công khai có thể nằm trong ứng dụng

Ví dụ `.env.example` ở mức tài liệu hoặc đầu vào cho build tool:

~~~dotenv
APP_ENV=development
API_BASE_URL=https://dev-api.example.invalid
APP_DISPLAY_NAME=Delivery DEV
LOG_LEVEL=debug
FEATURE_SCAN_QR=true
~~~

Các giá trị ở đây chỉ là mẫu và địa chỉ `.invalid` không dùng để kết nối thật. `.env` **không tự được Android SDK, Xcode, Flutter hoặc React Native hiểu giống nhau**: mỗi công cụ cần một bước đọc và truyền vào build riêng, được nêu trong setup. Không xây tính năng dựa trên giả định rằng chỉ cần đặt file ở root là app tự tải.

Đừng để client quyết định nguồn backend bằng một biến tùy ý do người dùng sửa trong màn hình production, trừ khi đó là tính năng được thiết kế và bảo vệ riêng; cấu hình đầu vào cần được kiểm tra và xác nhận ở pipeline.

### 7.2. Secret không trở thành an toàn chỉ vì đặt trong file môi trường

Bất cứ giá trị nào **được nhúng vào IPA/APK/AAB** đều có khả năng bị phân tích từ phía client. Một “API key” dùng để định danh ứng dụng, có hạn chế theo package/bundle ID và service-side rules, có tính chất khác với **backend signing key hoặc mật khẩu hệ thống**. Secret thực sự chỉ dành cho server hoặc secret manager phía pipeline, không đưa vào app để che giấu bằng tên biến.

Phân loại tối thiểu:

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Cấu hình công khai | API hostname, tên môi trường, nhãn UI | Có thể đưa vào build, kiểm tra sai môi trường |
| Thông tin nhận diện client có hạn chế | Client identifier, public API key thuộc loại có thể phân phối theo SDK | Dùng hạn chế và policy của dịch vụ, không coi là secret bảo vệ backend |
| Secret của pipeline | Store upload credentials, private signing key, token CI | Secret store/CI credential, cấp quyền tối thiểu, rotation |
| Secret backend | Mật khẩu DB, private API secret, signing secret của server | Chỉ server lưu và sử dụng, tuyệt đối không nhúng vào ứng dụng |
| Dữ liệu nhạy cảm người dùng | Auth token, bản ghi cá nhân, dữ liệu ảnh | Quản lý thời hạn, quyền và lưu bảo mật trên thiết bị theo nhu cầu |

### 7.3. Feature flag và remote configuration

Feature flag giúp bật/tắt một chức năng theo môi trường hoặc nhóm thử nghiệm. Tuy nhiên:

- Flag **không phải** cơ chế phân quyền hay bảo mật. Backend vẫn phải thực thi authorization.
- Flag không thể cấp thêm camera permission hoặc entitlement mà bản build chưa khai báo.
- Nếu flag phụ thuộc dịch vụ từ xa, ứng dụng cần giá trị mặc định hợp lý khi offline.
- Với tính năng rủi ro cao, cần quy tắc thay đổi flag, người sở hữu và cách khôi phục khi cấu hình sai.

Ghi rõ flag nào được biên dịch tại build, flag nào được tải runtime; đừng gọi cả hai là “biến môi trường” rồi để nội dung mâu thuẫn.

## 8. Android: build variants, flavors và config có kiểm soát

Trong dự án Android dùng Gradle, **build type** thường thể hiện đặc tính debug/release; **product flavor** có thể biểu diễn môi trường. Một variant được tạo từ tổ hợp của chúng, ví dụ `devDebug`, `stagingRelease` hoặc `prodRelease`.

Ví dụ Kotlin DSL dưới đây chỉ minh họa phần cấu hình trong file Gradle của module Android ứng dụng đã cài plugin Android application, cần điều chỉnh theo cấu hình dự án thực:

~~~kotlin
android {
    flavorDimensions += "environment"

    productFlavors {
        create("dev") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            resValue("string", "app_name", "Delivery DEV")
            resValue("string", "api_host", "dev-api.example.invalid")
        }

        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
            resValue("string", "app_name", "Delivery STAGING")
            resValue("string", "api_host", "staging-api.example.invalid")
        }

        create("prod") {
            dimension = "environment"
            resValue("string", "app_name", "Delivery")
            resValue("string", "api_host", "api.example.invalid")
        }
    }
}
~~~

**Giải thích:**

- `applicationIdSuffix` giúp dev/staging có application ID riêng và có thể cài đồng thời với app chính. App ID thực phải được đồng bộ với cấu hình OAuth, App Links, push và hệ thống phân phối.
- `resValue` tạo resource string trong APK để mã Android đọc. Đây là **cấu hình công khai**; không chứa server secret hay mật khẩu.
- Nếu cần áp dụng luật HTTPS và certificate pinning theo yêu cầu sản phẩm, kiểm tra riêng từng môi trường. Đừng nới mạng cleartext hoặc bỏ kiểm tra TLS ở bản production để “chạy được trên staging”.
- Mặc định tránh để flavor `prod` là nguồn điền môi trường khi thiếu tham số trong script; pipeline cần truyền/kiểm tra chính xác variant đích trước khi build.

Ví dụ lệnh từ thư mục Android (chỉ hoạt động sau khi project có các flavor tương ứng):

~~~bash
./gradlew :app:assembleDevDebug
./gradlew :app:testDevDebugUnitTest
./gradlew :app:assembleStagingRelease
~~~

Tên task cụ thể còn phụ thuộc module, flavor và loại test. Trên Windows có thể dùng `gradlew.bat` thay cho `./gradlew`; Java/Android SDK phải phù hợp phiên bản công cụ được khóa trong dự án.

**Android signing:** keystore và mật khẩu production phải được cung cấp qua giải pháp secret được cấp quyền. Build dev và release nên có cấu hình ký phù hợp, tránh kiểm thử giả định “debug APK sẽ giống bản phát hành”. Khi dùng Play App Signing, khóa upload và khóa app-signing có vai trò khác nhau; tài liệu phát hành cần ghi ai được phép sử dụng và phương án khôi phục.

## 9. iOS: Xcode schemes, configurations và xcconfig

Trên iOS, **scheme** cho phép chọn các hành động build/run/test/archive; **build configuration** quyết định tập build settings, thường là Debug/Release hoặc các biến thể riêng. Có thể ghép scheme `DeliveryDev` với cấu hình `DevelopmentDebug`, scheme `DeliveryStaging` với `StagingRelease` và scheme `DeliveryProd` với `ProductionRelease` tùy nhu cầu.

Một cách tổ chức dễ kiểm soát là đặt các file `.xcconfig` không chứa bí mật dưới `ios/Config/`, gắn chúng với các build configuration trong Xcode project. Ví dụ:

~~~xcconfig
// Base.xcconfig: cấu hình chung, không chứa secret
SWIFT_VERSION = 5.0
APP_API_SCHEME = https
~~~

~~~xcconfig
// Development.xcconfig
#include "Base.xcconfig"
APP_API_HOST = dev-api.example.invalid
APP_DISPLAY_NAME = Delivery DEV
PRODUCT_BUNDLE_IDENTIFIER = com.example.delivery.dev
~~~

~~~xcconfig
// Production.xcconfig
#include "Base.xcconfig"
APP_API_HOST = api.example.invalid
APP_DISPLAY_NAME = Delivery
PRODUCT_BUNDLE_IDENTIFIER = com.example.delivery
~~~

**Lưu ý triển khai:** iOS không tự đưa mọi khóa tùy biến từ `.xcconfig` vào runtime. Muốn Swift đọc `APP_API_HOST`, cần ánh xạ build setting tương ứng vào `Info.plist` hoặc tạo cấu hình runtime được quản lý; tên key và cách ánh xạ phải được mô tả trong tài liệu. Chỉ gắn file vào project mà không kiểm tra cách đọc ở runtime sẽ khiến developer tưởng đã đổi môi trường trong khi app vẫn trỏ endpoint cũ.

Ví dụ khi đã khai báo một khóa `AppAPIHost` trong `Info.plist` có giá trị `$(APP_API_HOST)`:

~~~swift
import Foundation

enum AppConfigurationError: Error {
    case missingAPIHost
}

struct AppConfiguration {
    let apiURL: URL

    init(bundle: Bundle = .main) throws {
        guard let host = bundle.object(
            forInfoDictionaryKey: "AppAPIHost"
        ) as? String, !host.isEmpty else {
            throw AppConfigurationError.missingAPIHost
        }

        var components = URLComponents()
        components.scheme = "https"
        components.host = host

        guard let url = components.url else {
            throw AppConfigurationError.missingAPIHost
        }
        apiURL = url
    }
}
~~~

Cấu trúc trên minh họa cách xây URL từ hostname. Ứng dụng thực phải kiểm tra **host có thuộc danh sách môi trường cho phép**, vì cấu hình sai có thể dẫn dữ liệu kiểm thử đến dịch vụ không mong muốn.

Để kiểm tra scheme và đích chạy trong một dự án đã cấu hình:

~~~bash
xcodebuild -list -project ios/Delivery.xcodeproj
xcodebuild -project ios/Delivery.xcodeproj -scheme DeliveryDev -showdestinations
~~~

Các lệnh trên mang tính ví dụ; scheme `DeliveryDev` phải được chia sẻ trong cấu hình project để CI và máy khác có thể nhìn thấy. **Build và ký ứng dụng iOS bằng Xcode cần môi trường macOS phù hợp**. Máy Windows có thể phát triển Android, viết mã và kiểm tra tài liệu, nhưng không thay thế macOS/Xcode khi build/sign iOS theo quy trình chuẩn.

**iOS signing:** định danh Bundle ID, Team, entitlements, provisioning và certificate cần khớp môi trường, phương thức phân phối và tài khoản phát triển. Credentials nhạy cảm không ghi trong repo; pipeline phải có quyền truy cập được quản lý và không đưa private key vào log.

## 10. Khi dùng Flutter, React Native hoặc Kotlin Multiplatform

Phần chia sẻ giúp giảm số lần viết logic, nhưng cấu hình môi trường vẫn có **ít nhất hai tầng**: tầng framework và tầng native.

| Công nghệ | Cấu hình trong phần chia sẻ | Phần native vẫn phải duy trì |
| --- | --- | --- |
| **Flutter** | Entry point riêng, compile-time define như `--dart-define` hoặc cơ chế config của dự án | Android Gradle flavors, iOS schemes/configurations, permission, URL schemes, signing |
| **React Native** | Script build/config theo hệ thống JS và công cụ bundler; runtime config theo thư viện được chọn | Android variants, iOS configurations/schemes, native modules và quyền |
| **Kotlin Multiplatform** | Logic shared dùng interface cấu hình, Gradle và dependency chung | Android manifest/build, iOS Xcode integration, adapter native, signing |
| **Native riêng** | Hợp đồng API và quy ước môi trường dùng chung bằng tài liệu/tooling | Hai hệ cấu hình và pipeline độc lập cần đối chiếu |

Ví dụ Flutter dùng biến compile-time từ lệnh:

~~~bash
flutter run --flavor dev --dart-define=APP_ENV=development
flutter build apk --flavor staging --dart-define=APP_ENV=staging
~~~

Các lệnh hoạt động khi dự án đã cấu hình flavor/entry point tương ứng. Giá trị truyền bằng `--dart-define` vẫn có thể xuất hiện trong binary hoặc dữ liệu build: **không truyền secret backend**. Cấu hình ứng dụng JS cũng không tạo nơi giấu bí mật; bundle được phân phối tới thiết bị.

Với framework đa nền tảng, nên có phép kiểm tra tự động đảm bảo **tên môi trường của code chia sẻ khớp application ID/bundle ID, endpoint và push/deep link native**. Nếu tầng Dart/JS nói `staging` nhưng Android flavor là `prod`, pipeline cần từ chối trước khi tạo bản phát hành.

## 11. Khóa phiên bản công cụ và dependency

“Máy tôi chạy được” thường là do dùng phiên bản công cụ khác nhau. Một tài liệu setup đáng tin phải chỉ rõ **phiên bản được hỗ trợ, cách kiểm tra và nguồn thay đổi**.

| Công cụ/phụ thuộc | Cần xác định gì? | Cách giảm sai lệch |
| --- | --- | --- |
| Android Studio / JDK | Phiên bản IDE và JDK tương thích với Android Gradle Plugin (AGP) | Ghi phiên bản hỗ trợ, dùng wrapper và kiểm tra JDK ở CI |
| Gradle / AGP / Kotlin | Phiên bản plugin và Gradle wrapper tương thích | Commit wrapper, catalog/định nghĩa phiên bản đã review |
| Android SDK | Compile SDK, min SDK, target SDK và package cần cài | Khai báo ở build scripts; ghi hướng dẫn SDK Manager/CI |
| Xcode / Swift / iOS SDK | Xcode được CI hỗ trợ và deployment target | Chốt image Xcode của CI, ghi cách chọn Xcode trên Mac |
| Swift Package Manager / CocoaPods | Version dependency và lock/resolution | Commit lockfile/`Package.resolved` cho app khi phù hợp, kiểm tra tải mới |
| Flutter / Node / package manager | Version SDK, runtime, package manager, lockfile | Ghi file pin version thích hợp và dùng cùng lệnh install trong CI |
| Công cụ sinh mã | OpenAPI/protobuf/codegen hoặc formatter | Pin version, quy định nguồn schema và cách regenerate |

Ví dụ kiểm tra phiên bản trên máy đã có công cụ:

~~~bash
java -version
./gradlew --version
xcodebuild -version
swift --version
~~~

`xcodebuild` và bộ toolchain iOS cần chạy trên macOS phù hợp. Không đẩy các đường dẫn tuyệt đối kiểu máy cá nhân vào file cấu hình chung. Dù SDK Android có thể được cài ở vị trí khác nhau, dự án nên dùng biến chuẩn hoặc cấu hình local không commit, và CI ghi nhận môi trường build.

### 11.1. Build có tái tạo được không?

Có **mức độ tái tạo** khác nhau:

- **Tái tạo logic và dependency:** cùng commit, cùng công cụ, cùng dependency resolution và config cho hành vi dự kiến giống nhau.
- **Tái tạo artefact giống từng byte:** khó hơn vì signing, timestamp, toolchain và metadata đóng gói có thể khác. Đừng tuyên bố hash APK/IPA luôn giống nhau nếu chưa có phép thử tương ứng.
- **Truy nguyên bản build:** lưu commit SHA, version/app build number, target environment, variant/scheme, phiên bản toolchain và định danh pipeline; đây là cơ sở để điều tra lỗi.

Thay đổi lockfile hoặc Gradle wrapper là thay đổi kỹ thuật cần review, đặc biệt khi plugin native và SDK yêu cầu phiên bản tương thích.

## 12. Thiết kế tài liệu khởi tạo theo đường đi của người mới

### 12.1. README là điểm vào duy nhất

`README.md` nên trả lời trong vài phút đầu: dự án làm gì, cần gì trước khi chạy, đường dẫn hướng dẫn Android/iOS ở đâu, lệnh kiểm tra cơ bản và ai phụ trách khi gặp lỗi. Không dồn toàn bộ trang thiết lập dài vào README.

Mẫu nội dung:

~~~markdown
# Delivery Mobile

Ứng dụng giao nhận cho Android và iOS.

## Bắt đầu
- Android: xem docs/setup-android.md
- iOS (cần macOS/Xcode): xem docs/setup-ios.md
- Môi trường và endpoint: xem docs/environments.md
- Quy ước code, test và PR: xem CONTRIBUTING.md

## Chạy bản thử
1. Kiểm tra yêu cầu công cụ trong tài liệu nền tảng.
2. Chọn môi trường development.
3. Dựng ứng dụng theo lệnh của nền tảng.
4. Mở danh sách đơn và kiểm tra API host hiển thị là dev.

## Hỗ trợ
- Lỗi build/signing: xem docs/troubleshooting.md
- Thay đổi cấu hình môi trường: cập nhật docs/environments.md
~~~

Chỉ đưa đường dẫn mà repository **thực sự có**. Nếu chưa có `scripts/bootstrap.sh`, không viết README nói người dùng chạy script đó. Hướng dẫn setup phải được kiểm tra định kỳ bằng máy/cấu hình sạch.

### 12.2. Setup Android: nội dung tối thiểu

Một file `docs/setup-android.md` hữu ích nên chứa:

1. OS được hỗ trợ, phiên bản Android Studio/JDK, Android SDK/Build Tools cần cài và cách kiểm tra tương thích với Gradle wrapper.
2. Cách clone repository, kiểm tra phiên bản Java/Gradle, mở thư mục Android và sync dự án.
3. Cách chọn `devDebug` hoặc variant cụ thể; cách tạo emulator hoặc nối thiết bị thật và bật quyền debug hợp lệ.
4. Cách nhận các giá trị cấu hình dev **không chứa secret**, quy trình yêu cầu quyền truy cập dịch vụ nếu cần; giải thích file nào không được commit.
5. Lệnh assemble, unit test, instrumentation test nếu đã cấu hình; cách kiểm tra application ID và API host của bản vừa cài.
6. Cách xử lý tình huống SDK chưa có, không đúng JDK, máy ảo thiếu cấu hình, thiếu credential hoặc thiết bị từ chối cài app.

Mẫu quy trình terminal từ thư mục Android (giả định đã có flavor `dev`):

~~~bash
java -version
./gradlew --version
./gradlew :app:assembleDevDebug
./gradlew :app:testDevDebugUnitTest
~~~

Không cần yêu cầu mọi thành viên chạy `clean` hoặc xóa cache ngay từ đầu: trước tiên xác định lỗi cụ thể và thử phương án ít tốn kém hơn.

### 12.3. Setup iOS: nội dung tối thiểu

`docs/setup-ios.md` cần giải thích:

1. Yêu cầu **Mac**, phiên bản macOS/Xcode được dự án và CI chấp nhận; cách kiểm tra Command Line Tools.
2. Cách mở đúng `.xcodeproj` hoặc `.xcworkspace` theo hệ thống dependency; lệnh resolve package hoặc công cụ quản lý dependency nếu có.
3. Cách chọn scheme `DeliveryDev`, simulator/device và build configuration gắn `Development.xcconfig`.
4. Cách nhận provisioning và quyền Team để chạy trên iPhone thật; phân biệt chạy simulator với archive/cài lên thiết bị.
5. Cách chạy unit/UI test, kiểm tra bundle ID, API hostname, entitlement và thông tin signing.
6. Lỗi thường gặp: scheme chưa share, missing provisioning profile, Xcode sai phiên bản, simulator chưa có runtime, package resolution lỗi.

Ví dụ tự kiểm tra trên macOS (tên project/scheme chỉ là ví dụ):

~~~bash
xcodebuild -version
xcodebuild -list -project ios/Delivery.xcodeproj
xcodebuild -project ios/Delivery.xcodeproj -scheme DeliveryDev -showdestinations
~~~

### 12.4. Một tài liệu `docs/environments.md` phải là nguồn quy ước

Tài liệu này nên ghi bảng **environment → backend hostname → application ID/bundle ID → variant/scheme → kênh phân phối → push/deep link/analytics**. Gắn người sở hữu và quy trình yêu cầu hoặc thay đổi credential mà không ghi secret. Bất cứ thay đổi nào làm dev trỏ sang staging hay production phải có review, và tài liệu phải thay đổi cùng lúc.

## 13. Tự động kiểm tra cấu hình trong CI

CI nên thực hiện các phép kiểm tra theo **mức độ tin cậy từ thấp tới cao**, tránh để đến bước archive/signing mới phát hiện một lỗi đã có thể bắt ở PR.

~~~mermaid
flowchart TD
    PR["Pull request"] --> A["Kiểm tra cấu trúc, định dạng, lint và secret scan"]
    A --> B["Resolve dependency theo version/lockfile"]
    B --> C["Unit test và kiểm tra hợp đồng"]
    C --> D["Android dev/staging build + test thích hợp"]
    C --> E["iOS simulator build/test trên runner macOS"]
    D --> F["Kiểm tra môi trường, app ID/bundle ID, permissions"]
    E --> F
    F --> G{"Đủ điều kiện release?"}
    G -->|Không| H["Dừng, hiển thị lỗi và hướng dẫn sửa"]
    G -->|Có| I["Pipeline ký và phân phối có quyền riêng"]
~~~

Một pipeline cơ bản thường cần:

- **PR gate:** lint/format/test, kiểm tra cấu hình môi trường và dependency lock; không cần quyền upload production.
- **Build matrix:** Android variant tương ứng, iOS scheme phù hợp trên macOS; test cần thiết chạy độc lập.
- **Secret handling:** credential chỉ cấp cho job được bảo vệ, không in secret vào log, giới hạn người có quyền chạy job phát hành.
- **Artifact metadata:** tên bản build, commit SHA, environment, phiên bản ứng dụng và ngày/ID pipeline để truy nguyên.
- **Release gate:** kiểm tra bundle/application ID, endpoint, ký đúng khóa, quyền truy cập, policy store và vòng phê duyệt phù hợp.
- **Artifact retention:** quy định lưu APK/AAB/IPA, symbol mapping/dSYM và báo cáo kiểm thử ở nơi có phân quyền để điều tra crash.

Một phép kiểm tra giá trị cao là **từ chối bản production nếu API host thuộc danh sách dev/staging**, và từ chối bản staging nếu bundle/application ID là production. Phép kiểm tra cần đọc artefact hoặc build settings thực tế, không chỉ tin tên file cấu hình.

Không dùng CI để “khôi phục” secret bằng cách ghi chúng vào repository. Pipeline có thể tạo file tạm trong môi trường build từ secret store, rồi hủy theo chính sách sau khi hoàn thành.

## 14. Môi trường còn ảnh hưởng đến offline, permission và tác vụ nền

Việc tổ chức kho mã và build không dừng ở endpoint. Mobile có các tình huống phụ thuộc mạnh vào hệ điều hành:

### 14.1. Cơ sở dữ liệu offline và migration

Dữ liệu local nên có:

- Schema version và cách migration khi nâng phiên bản app.
- Quy tắc xóa hoặc giữ dữ liệu khi đổi tài khoản, khi người dùng yêu cầu xóa hay khi app bị gỡ.
- Hàng đợi đồng bộ/outbox có operation ID ổn định; retry an toàn; phân biệt “đã lưu local” và “server xác nhận”.
- Bộ kiểm thử migration với dữ liệu mẫu **được khử thông tin nhạy cảm**.

**Chỉ thay API URL từ production sang staging không nhất thiết xóa local DB.** Cần tránh tình huống một bản app dùng dữ liệu production cũ rồi ghi lên staging hoặc ngược lại. Tách app ID/bundle ID theo môi trường là một cách giảm nguy cơ lẫn container dữ liệu; với một app có khả năng chuyển môi trường trong runtime, còn cần cơ chế tách dữ liệu và tài khoản rõ hơn.

### 14.2. Quyền và khả năng thiết bị

Khi build variant/scheme, phải kiểm tra:

| Vùng tích hợp | Android | iOS |
| --- | --- | --- |
| Camera/micro/vị trí | Manifest, yêu cầu quyền runtime theo phiên bản OS | Usage description key tương ứng và yêu cầu quyền qua SDK |
| Deep link | Intent filters, App Links, domain verification | URL types, Associated Domains và Universal Links |
| Thông báo đẩy | Notification permission khi cần, token/provider config | Notification authorization, APNs environment/capability |
| Chạy nền | WorkManager và cơ chế phù hợp loại công việc, giới hạn OS | BGTaskScheduler và background mode hợp lệ, giới hạn OS |
| Bảo mật/ký | Package/application ID, signing và cấu hình mạng | Bundle ID, Team, entitlements và provisioning |

Mỗi môi trường cần có cấu hình chính xác, nhưng không tự cấp mọi quyền chỉ vì đó là bản dev. Luồng từ chối/thu hồi quyền vẫn phải chạy đúng để kiểm thử UX.

### 14.3. Vì sao không dùng giả lập làm bằng chứng duy nhất?

Simulator/emulator thích hợp với nhiều unit/UI test nhưng có giới hạn với camera, BLE, NFC, pin, cảm biến, push và cơ chế nền. Quy trình setup và test matrix cần nêu rõ **thiết bị thật** tối thiểu để kiểm tra permission, offline, deep link, hành vi khi khóa màn hình và khởi động lại. Android và iOS có cơ chế nền khác nhau; một script CI xanh không đủ bảo đảm đồng bộ luôn chạy đúng giờ.

## 15. Quy trình thay đổi cấu hình để không gây sự cố

Khi một thành viên muốn thêm biến như `PAYMENT_PROVIDER_URL`, nên yêu cầu thay đổi đi qua các bước:

1. **Xác định phạm vi:** biến dùng ở build, runtime hay server? Có phải secret? Có bản dev/staging/prod tương ứng không?
2. **Đặt chủ sở hữu:** adapter hoặc module nào đọc biến; nếu thiếu thì app phải báo lỗi rõ ở build hay runtime?
3. **Định nghĩa mặc định an toàn:** không để production âm thầm dùng endpoint dev. Với giá trị bắt buộc, fail sớm và thông báo cấu hình thiếu.
4. **Cập nhật mọi nền tảng liên quan:** Android flavors, iOS configurations, mã chia sẻ và các tài nguyên như push, deep link, auth redirect.
5. **Kiểm thử chéo:** xác minh từng variant/scheme sử dụng đúng host, app ID, quyền và behavior offline.
6. **Cập nhật tài liệu:** `docs/environments.md`, setup, release checklist và quyết định thiết kế nếu thay đổi đáng kể.
7. **Review và phát hành:** cho CI xác nhận cấu hình dự định, sau đó mới ký/phân phối theo quyền hạn.

### Ví dụ sự cố: staging gửi nhầm dữ liệu production

Một kỹ sư đổi cấu hình `staging` ở phần JavaScript sang API thử nghiệm nhưng quên cập nhật native module Android đang sử dụng endpoint production. Lúc chạy, màn hình đơn hàng hiển thị staging, nhưng tác vụ tải ảnh nền âm thầm gửi dữ liệu lên production.

**Nguyên nhân gốc:** mỗi thành phần tự tạo config, không có một hợp đồng environment duy nhất và kiểm tra tích hợp. **Biện pháp:** chuẩn hóa config qua interface, kiểm tra ở startup và test rằng endpoint của màn hình, background worker và native module đều thuộc môi trường được chọn; bổ sung guard tại backend nếu thích hợp.

Không xử lý bằng cách ghi thủ công một đường URL vào mỗi màn hình. Làm vậy sẽ khiến sự cố tái diễn khi thêm tính năng.

## 16. Bài thực hành: khởi tạo kho ứng dụng giao nhận Android/iOS

### Bối cảnh

Một nhóm có hai ứng dụng native: Android Kotlin và iOS Swift. Sản phẩm tên **Delivery** có tính năng xem đơn, chụp ảnh biên bản, lưu offline khi mất mạng và đồng bộ về backend. Nhóm muốn có bản **development**, **staging** và **production**. Để đơn giản, giả định nhóm dùng **một monorepo**, backend cấp hostname riêng, CI có runner Android và macOS, mọi credential nhạy cảm do hệ thống quản lý secret cấp.

Giả định về môi trường:

| Môi trường | API hostname minh họa | Android application ID | iOS bundle ID |
| --- | --- | --- | --- |
| Development | `dev-api.example.invalid` | `com.example.delivery.dev` | `com.example.delivery.dev` |
| Staging | `staging-api.example.invalid` | `com.example.delivery.staging` | `com.example.delivery.staging` |
| Production | `api.example.invalid` | `com.example.delivery` | `com.example.delivery` |

Các hostname `.invalid` chỉ là dữ liệu bài tập và **không thể dùng làm backend thực**. Nhóm dùng HTTPS, tách kho dữ liệu local theo app ID/bundle ID và không commit signing credential.

### Yêu cầu

1. Đề xuất cây thư mục chỉ rõ phần Android, iOS, contracts, tài liệu, CI và nơi đặt test. Giải thích một quyết định về phân chia module theo tính năng/lớp.
2. Viết ma trận các variant Android và scheme/config iOS cần có để cài dev/staging song song với production.
3. Chọn ít nhất sáu biến/cấu hình cần quản lý; phân loại **public config / secret CI / secret server / user data**. Giải thích vì sao không thể ẩn backend password bằng `.env` trong app.
4. Viết dàn ý `README.md`, `docs/setup-android.md`, `docs/setup-ios.md` và `docs/environments.md`; nêu một lệnh kiểm tra công cụ và một phép thử chạy ứng dụng cho mỗi hệ điều hành.
5. Đề xuất hai phép kiểm tra CI để bắt lỗi **staging trỏ production**, hai trường hợp kiểm thử offline/permission trên thiết bị thật và một quy tắc giữ operation ID khi retry đồng bộ.
6. Đề xuất quy trình bàn giao quyền ký/credential cho người thực hiện phát hành mà không đưa private key vào Git.

### Gợi ý tự đối chiếu

- Cấu trúc có `android/`, `ios/`, `docs/`, `contracts/` và workflow CI tách riêng là một lời giải hợp lý; nếu chỉ có hai app không dùng chung code, không cần tự tạo module shared rỗng.
- Android có thể dùng flavors `dev`, `staging`, `prod` kết hợp Debug/Release; iOS có schemes và configurations tương ứng; cần xác minh tên scheme được share.
- App ID khác nhau để tránh cài đè, giúp tách container data và các định danh dịch vụ; ngoài API host còn phải so khớp push/deep link/OAuth.
- `APP_ENV`, `API_HOST`, tên app là cấu hình có thể phân phối; private signing key là secret CI; backend database password chỉ được lưu ở backend.
- README chỉ dẫn đường tới setup theo OS. Android test ít nhất build devDebug và kiểm tra API host; iOS chọn DeliveryDev, build trên macOS và xác minh bundle ID.
- CI production phải thất bại nếu hostname thuộc dev/staging, và CI staging phải thất bại nếu application/bundle ID là production. Có thể mở rộng kiểm tra trên artefact cuối.
- Offline: tạo biên bản khi mất mạng → outbox còn sau app restart → đồng bộ đúng một lần khi server xác nhận; permission: thu hồi camera rồi quay lại app → UI thông báo chính xác và có đường phục hồi.

## 17. Các lỗi thường gặp và hướng xử lý

| Biểu hiện | Nguyên nhân thường gặp | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Android build chạy máy A, lỗi máy B | AGP/JDK/SDK lệch, thiếu wrapper hoặc dependency không khóa | So phiên bản theo tài liệu, dùng Gradle wrapper, kiểm tra SDK và dependency resolution |
| iOS chạy trên simulator nhưng không cài được iPhone | Signing, Bundle ID, Team hoặc provisioning không khớp | Đọc lỗi Xcode, xác minh quyền Team và cấu hình device/signing |
| Build staging nhưng gọi production | Mapping environment sai giữa tầng chia sẻ và native | Đọc build config thực tế, assert host và ID tại CI/startup |
| CI không thấy scheme iOS | Scheme chưa chia sẻ hoặc pipeline chọn nhầm project/workspace | Share scheme đúng, kiểm tra bằng `xcodebuild -list` |
| Bản dev đăng nhập được nhưng push/deep link không hoạt động | Credentials/domain/callback chưa tương ứng application ID | Kiểm tra mapping provider và domain cho từng môi trường |
| Đổi môi trường nhưng thấy dữ liệu cũ | Cache/outbox dùng chung hoặc chưa có quy tắc cách ly | Tách app ID/container hoặc tách namespace dữ liệu, đối chiếu server |
| Mất dữ liệu khi app bị đóng | Biên bản chỉ nằm trong RAM, chưa commit DB/outbox | Ghi bền vững với transaction, tái tạo state sau restart |
| Pipeline có log lộ token | In biến hoặc command vào log, quyền runner rộng | Thu hồi token, chặn log nhạy cảm, dùng secret manager và giảm quyền |
| README hướng dẫn lệnh không tồn tại | Tài liệu không được cập nhật theo thay đổi build | Kiểm tra onboarding trên máy sạch, cập nhật tài liệu cùng PR |
| Để file local secret trong Git | Nhầm file cấu hình công khai với bí mật | Thu hồi/đổi credential, kiểm tra lịch sử và bổ sung kiểm soát |

Không nên giải quyết mọi lỗi build bằng việc xóa toàn bộ cache hoặc nâng mọi dependency cùng lúc. Hãy xác định **bước đầu tiên bị lỗi**, phiên bản công cụ thực tế, environment đang chọn và phần thay đổi gần nhất; sửa nguyên nhân rồi bổ sung phép kiểm tra để lỗi không tái diễn.

## 18. Checklist trước khi bàn giao kho mã

- [ ] Repo và module có ranh giới rõ, mã Android/iOS, phần dùng chung, test và tài liệu dễ tìm.
- [ ] Có README hướng dẫn điểm bắt đầu và tài liệu setup riêng cho Android/iOS với phiên bản công cụ được hỗ trợ.
- [ ] Các lệnh build, unit test và cách chọn emulator/simulator/device được kiểm tra trên môi trường mới.
- [ ] Dependency và toolchain có chính sách khóa phiên bản; CI dùng phiên bản được hỗ trợ.
- [ ] Có ma trận dev/staging/prod cho API host, app ID/bundle ID, push, deep link, OAuth, analytics và nơi phân phối.
- [ ] Có cách phát hiện sớm bản build trỏ sai môi trường; config bắt buộc bị thiếu phải báo lỗi rõ.
- [ ] Repository không chứa private key, token, mật khẩu hoặc dữ liệu người dùng; secret store có quy trình cấp quyền và thu hồi.
- [ ] Android signing và iOS provisioning có chủ sở hữu, quy trình CI và hướng dẫn khôi phục quyền phù hợp.
- [ ] Local DB, outbox, schema migration và retry được kiểm thử trên Android/iOS thật cho các trường hợp sản phẩm cần hỗ trợ.
- [ ] Tài liệu giải thích quyền camera/vị trí, hạn chế background và cách kiểm chứng, bao gồm khác biệt giữa giả lập và thiết bị thật.
- [ ] Có quy trình review PR, kiểm tra CI, lưu thông tin bản build, symbol và tài liệu phát hành.
- [ ] Có ít nhất một người khác với tác giả ban đầu làm theo hướng dẫn và dựng được bản development mà không cần hướng dẫn miệng.

**Điểm cần nhớ:** kho mã tốt giúp truy vết thay đổi; cấu hình môi trường tốt giúp build đúng đích và tránh lẫn dữ liệu; tài liệu khởi tạo tốt giúp người mới và CI tái tạo được kết quả. Với ứng dụng Android/iOS, ba điều này phải bao phủ cả SDK gốc, quyền thiết bị, vòng đời, offline, tác vụ nền và signing, kể cả khi phần lớn code được chia sẻ bằng framework đa nền tảng.

