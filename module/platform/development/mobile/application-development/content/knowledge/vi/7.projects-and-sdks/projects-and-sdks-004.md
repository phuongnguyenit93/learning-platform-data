# Thiết lập bundle identifier, application ID và tên hiển thị

## Mục tiêu và bối cảnh

Khi tạo dự án di động mới, nhóm thường phải nhập tên ứng dụng, một chuỗi dạng `com.example.app`, tên package của mã nguồn và thông tin tài khoản nhà phát triển. Các giá trị trông tương tự nhưng có vai trò rất khác nhau. Nếu cấu hình nhầm, ứng dụng có thể cài đè lên bản production, không được cửa hàng nhận diện như bản cập nhật, không ký được, không nhận thông báo đẩy, hoặc hiển thị tên thử nghiệm cho người dùng thật.

Bài thuộc chương **Dự án và SDK** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android/iOS, sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá công nghệ đa nền tảng. Phạm vi bài này là **thiết lập danh tính ứng dụng và tên hiển thị ở mức dự án, cấu hình build, tích hợp dịch vụ và phát hành**. Các ràng buộc về SDK hay chính sách cửa hàng có thể thay đổi; trước khi phát hành phải đối chiếu công cụ và yêu cầu hiện hành.

Sau khi học, bạn có thể:

- Phân biệt **Android application ID**, **Android namespace**, **iOS bundle identifier**, **Apple App ID** và **tên hiển thị**.
- Thiết lập các giá trị tương ứng trong Android Studio/Gradle và Xcode/Info.plist mà không nhầm lẫn với tên target hoặc thư mục mã nguồn.
- Thiết kế danh tính riêng cho môi trường development, staging và production, đồng thời cài các bản song song khi cần.
- Hiểu tác động của định danh lên ký ứng dụng, đăng ký cửa hàng, deep link, thông báo, cấu hình SDK và dữ liệu cục bộ.
- Kiểm tra danh tính thực sự của bản dựng, tránh phát hành sai biến thể và đánh giá an toàn khi đổi tên sản phẩm.

## 1. Ba câu hỏi phải tách riêng ngay từ đầu

Một ứng dụng cần trả lời:

1. **Hệ điều hành và cửa hàng nhận diện ứng dụng nào?** Dùng *application ID* trên Android hoặc *bundle identifier* trên iOS.
2. **Mã nguồn được tổ chức và biên dịch dưới namespace nào?** Android có `namespace` và tên package Kotlin/Java; Swift có module/target riêng. Những tên này không đồng nhất với danh tính cài đặt.
3. **Người dùng nhìn thấy tên nào dưới biểu tượng?** Dùng `android:label` hoặc tên hiển thị trong Info.plist/iOS localization; có thể khác tên dự án và tên trên cửa hàng.

Ví dụ một sản phẩm kiểm kê nội bộ mang thương hiệu **Kiểm Kê Nhanh**:

| Giá trị | Android production | iOS production |
|---|---|---|
| Danh tính ứng dụng khi cài | `com.example.kiemke` — `applicationId` | `com.example.kiemke` — `CFBundleIdentifier` |
| Tổ chức code | `namespace = "com.example.kiemke"`, package Kotlin/Java tương ứng nếu chọn | Swift module/target, ví dụ `KiemKeApp` |
| Tên dưới biểu tượng | `Kiểm Kê Nhanh` từ resources/label | `Kiểm Kê Nhanh` từ `CFBundleDisplayName` |
| Tên trang sản phẩm cửa hàng | Metadata của Google Play | Metadata của App Store Connect |

Hai định danh Android và iOS **có thể dùng cùng một chuỗi** để dễ quản lý, nhưng mỗi hệ điều hành và cửa hàng kiểm tra trong phạm vi riêng. Việc cùng chuỗi không làm hai ứng dụng trở thành một binary hay một bản ghi phát hành chung.

### 1.1. Sơ đồ quan hệ

```mermaid
flowchart TB
    PRODUCT["Sản phẩm Kiểm Kê Nhanh"] --> A["Android app target"]
    PRODUCT --> I["iOS app target"]
    A --> AID["applicationId: com.example.kiemke"]
    A --> NS["namespace / code packages"]
    A --> AL["android:label / strings.xml"]
    AID --> GP["Google Play và dịch vụ gắn package"]
    I --> BID["CFBundleIdentifier: com.example.kiemke"]
    I --> MOD["Swift module / target"]
    I --> IL["CFBundleDisplayName / InfoPlist.strings"]
    BID --> APPID["Apple App ID, signing, capabilities"]
    APPID --> ASC["App Store Connect và dịch vụ gắn bundle"]
```

Chuỗi định danh **không phải chuỗi bí mật**. Không sử dụng `applicationId` hoặc bundle identifier làm khóa API, mật khẩu hay bằng chứng người dùng đã đăng nhập. Chúng chủ yếu xác định ứng dụng; **chữ ký, entitlement, xác thực người dùng và phân quyền máy chủ** vẫn phải được kiểm soát riêng.

## 2. Quy tắc chọn định danh trước khi bắt đầu dự án

### 2.1. Chọn chuỗi ổn định

Định danh thường theo phong cách *reverse domain name*: `com.tencongty.tensanpham` hoặc `vn.tencongty.tensanpham`. Chọn một tiền tố mà tổ chức có quyền quản lý và đặt quy ước dùng nhất quán. Tên hiển thị có thể được điều chỉnh khi thương hiệu thay đổi, còn **định danh phát hành phải được xem là cố định**.

| Quy tắc | Giải thích |
|---|---|
| Duy nhất trong phạm vi cần phát hành | Hai ứng dụng khác sản phẩm không được cố ý nhận cùng danh tính trong một cửa hàng/tài khoản; tránh trùng với ứng dụng tổ chức khác |
| Ổn định lâu dài | Đổi domain công ty hoặc tên thương hiệu không tự buộc đổi định danh đã phát hành |
| Không chứa thông tin nhạy cảm | Tên package/bundle được người dùng, hệ thống và công cụ có thể quan sát |
| Có quy ước cho môi trường | Ví dụ production `com.example.kiemke`, staging `com.example.kiemke.staging` |
| Phù hợp quy tắc mỗi nền tảng | Android application ID và iOS Bundle ID có giới hạn ký tự và cấu trúc khác nhau |
| Được quản lý như quyết định kiến trúc | Ghi người sở hữu, nơi đăng ký, ứng dụng liên quan, dịch vụ và các biến thể |

**Android:** `applicationId` phải là định danh hợp lệ theo quy tắc Android, thường gồm ít nhất hai phần ngăn bởi dấu chấm; mỗi phần bắt đầu bằng chữ cái và chỉ dùng chữ cái, chữ số, dấu gạch dưới theo quy tắc tương ứng. Các ví dụ ở đây sử dụng chữ thường và dấu chấm để dễ tương thích.

**iOS:** bundle identifier thường dùng chuỗi reverse-DNS, với chữ cái, chữ số, dấu chấm và dấu gạch nối theo quy tắc của Apple. Nên dùng chữ thường và quy ước nhất quán, dù tên người dùng thấy trên màn hình có dấu và khoảng trắng. Đừng đặt khoảng trắng hoặc ký tự tiếng Việt có dấu vào chính định danh.

Các tên miền `example.com` và chuỗi `com.example.*` trong bài chỉ để minh họa; dự án thật cần định danh thuộc quyền quản lý của tổ chức.

### 2.2. Danh tính không phải phiên bản

- **Android `applicationId`:** xác định ứng dụng. `versionCode` và `versionName` biểu diễn bản cập nhật/phiên bản trình bày.
- **iOS `CFBundleIdentifier`:** xác định app bundle. `CFBundleShortVersionString` và `CFBundleVersion` là thông tin phiên bản và build tương ứng.
- **Tên hiển thị:** chỉ là nhãn, không dùng làm chìa khóa phân biệt bản cài.

Nếu một app từ `1.0` lên `2.0`, thông thường **giữ nguyên định danh** rồi tăng phiên bản/build hợp lệ. Thay định danh sẽ tạo một danh tính cài đặt khác, không phải cách nâng version.

## 3. Android: application ID, namespace và tên launcher

### 3.1. `applicationId` là danh tính cài đặt

Trong dự án Android sử dụng Android Gradle Plugin hiện đại, `applicationId` của **app module** quy định danh tính cuối cùng dùng để cài ứng dụng, phân biệt các app và đăng ký Google Play. Các dịch vụ dựa trên package name, như cấu hình một số SDK và Android App Links, cũng thường tham chiếu ID này.

Ví dụ `app/build.gradle.kts`, giả định module đã áp dụng plugin `com.android.application`:

```kotlin
android {
    namespace = "com.example.kiemke"
    compileSdk = 35                 // Giá trị minh họa: chọn theo yêu cầu dự án.

    defaultConfig {
        applicationId = "com.example.kiemke"
        minSdk = 26                 // Giá trị minh họa.
        targetSdk = 35              // Giá trị minh họa.
        versionCode = 1
        versionName = "1.0.0"
    }
}
```

`compileSdk`, `minSdk` và `targetSdk` là những khái niệm khác:

- `compileSdk`: bộ API SDK Android dùng để biên dịch.
- `minSdk`: phiên bản Android thấp nhất ứng dụng khai báo hỗ trợ.
- `targetSdk`: mức API ứng dụng nhắm đến để hệ điều hành áp dụng các hành vi tương thích/phát hành tương ứng.

Các con số trong ví dụ **không phải** khuyến nghị cố định. Khi lập dự án hoặc phát hành, kiểm tra mức SDK phù hợp với nhu cầu tính năng, khả năng thiết bị và chính sách phân phối hiện hành. Thay `targetSdk` không đổi `applicationId`.

### 3.2. `namespace` và package Kotlin/Java là khái niệm khác

`namespace` quy định không gian tên cho những lớp/giá trị được build tạo như `R` và, khi cấu hình sinh, `BuildConfig`; nó cũng tham gia vào việc xác định các tên thành phần tương đối trong manifest theo cơ chế của công cụ build. Package khai báo ở đầu mỗi file Kotlin/Java quyết định tên lớp trong mã nguồn, ví dụ:

```kotlin
package com.example.kiemke.ui

class InventoryViewModel {
    // Logic trạng thái màn hình.
}
```

Trong cấu hình hiện đại, `namespace` **có thể khác** `applicationId`. Như vậy có thể phát hành bản staging với ID khác mà vẫn dùng lại source code và tên package:

```text
namespace:     com.example.kiemke
Kotlin package: com.example.kiemke.ui
applicationId (production): com.example.kiemke
applicationId (staging):    com.example.kiemke.staging
```

**Lưu ý:** khi di chuyển package của Activity, Service, Receiver, Provider hoặc đổi `namespace`, phải kiểm tra tên lớp trong manifest, deep link và các cấu hình phản chiếu. Việc đổi `applicationId` không tự di chuyển class Kotlin/Java. Với dự án cũ, thuộc tính `package` trong `AndroidManifest.xml` có thể từng đảm nhiệm một số vai trò; khi dùng AGP hiện đại nên quản lý namespace theo cấu hình Gradle phù hợp, không mặc định quy trình cũ còn nguyên.

### 3.3. Tên dưới biểu tượng Android

Trong `app/src/main/AndroidManifest.xml`:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="@string/app_name"
        android:icon="@mipmap/ic_launcher">
        <!-- Activities, services, receivers... -->
    </application>
</manifest>
```

Trong `app/src/main/res/values/strings.xml`:

```xml
<resources>
    <string name="app_name">Kiểm Kê Nhanh</string>
</resources>
```

Với ngôn ngữ khác, tạo tài nguyên `res/values-en/strings.xml`, `res/values-vi/strings.xml`... theo quy ước Android. Hệ thống chọn ngôn ngữ dựa trên cấu hình locale và resource fallback. Nếu launcher Activity đặt `android:label` riêng, tên được launcher hiển thị có thể chịu ảnh hưởng của label tại Activity hoặc `activity-alias`, nên phải kiểm tra manifest đã merge cuối cùng.

**Đổi `app_name` không đổi danh tính app.** Hai bản có `applicationId` khác nhau có thể cùng tên hiển thị và cùng icon, nhưng như vậy người kiểm thử dễ thao tác nhầm; nên thêm hậu tố “Thử nghiệm” và dùng icon phân biệt ở môi trường chưa phải production.

### 3.4. Tên ứng dụng trên Google Play

Tên trong trang cửa hàng được cấu hình bằng **metadata trong Google Play Console**, không tự động lấy theo `android:label` khi bạn thay file strings. Có thể dùng cùng thương hiệu để nhất quán, nhưng phải quản lý cả hai điểm. Đổi tên trang cửa hàng không làm ứng dụng đã cài thành một package khác.

## 4. iOS: bundle identifier, App ID, target và tên hiển thị

### 4.1. Bundle identifier là danh tính của app bundle

Trên iOS, bundle identifier được lưu ở khóa `CFBundleIdentifier` của Info.plist trong sản phẩm build. Với dự án Xcode, giá trị thường được quản lý qua build setting **Product Bundle Identifier** (`PRODUCT_BUNDLE_IDENTIFIER`) ở **target ứng dụng**.

Ví dụ trong Xcode:

```text
Project: KiemKeMobile
Target: KiemKeApp
Signing & Capabilities:
    Team: <Apple Developer Team của tổ chức>
    Bundle Identifier: com.example.kiemke
Build Settings:
    Product Bundle Identifier: com.example.kiemke
```

`Project`, `Target`, `Scheme`, tên module Swift và `Bundle Identifier` là các khái niệm khác nhau. Một Xcode project có thể có nhiều target, nhiều scheme và nhiều bundle: app chính, extension, widget, test target. **Mỗi bundle cần danh tính phù hợp phạm vi của nó**.

Trong Info.plist được build, cấu hình thường tương đương:

```xml
<key>CFBundleIdentifier</key>
<string>$(PRODUCT_BUNDLE_IDENTIFIER)</string>
```

Với dự án Xcode dùng **Generate Info.plist File**, không nhất thiết có một Info.plist nguồn chứa đầy đủ các khóa trên. Thay vì tự tạo nhiều khai báo gây xung đột, nên xác định dự án đang dùng Info.plist vật lý hay Info.plist được tạo từ build settings và đặt giá trị tại nguồn cấu hình đang có hiệu lực.

### 4.2. Apple App ID không đồng nghĩa tên ứng dụng

Trong hệ sinh thái Apple, **App ID** dùng cho signing/capabilities, thường gồm:

- **App ID prefix** do Apple quản lý, trong trường hợp thường gặp là Team ID.
- **Bundle ID** của ứng dụng. Với *explicit App ID*, nó khớp chính xác bundle identifier; *wildcard App ID* có phạm vi giới hạn và không phù hợp với một số capability.

Ví dụ minh họa:

```text
App ID prefix:  ABCDE12345
Bundle ID:      com.example.kiemke
App ID:         ABCDE12345.com.example.kiemke
```

Mã prefix ở đây giả định. Khi ứng dụng sử dụng push notification, Associated Domains, App Groups, Sign in with Apple hoặc các capability khác, cần đăng ký và cấu hình **đúng app identifier, Team, entitlement, provisioning/signing** theo yêu cầu của capability. Apple Developer portal và App Store Connect có những vai trò khác nhau: quản lý identifier/capability và quản lý bản ghi, metadata, build, phân phối của app.

**Không phải mọi ứng dụng có cùng chuỗi bundle ID đều có quyền dùng chung entitlement hay dữ liệu.** Team ký, quyền truy cập, cấu hình nhóm và quá trình phân phối vẫn có ý nghĩa.

### 4.3. Tên dưới biểu tượng iOS

iOS thường sử dụng khóa `CFBundleDisplayName` trong Info.plist làm tên hiển thị dưới biểu tượng; nếu không có, hệ thống có thể sử dụng tên bundle `CFBundleName` làm giá trị dự phòng. Ví dụ:

```xml
<key>CFBundleDisplayName</key>
<string>Kiểm Kê Nhanh</string>
```

Với dự án sử dụng Info.plist sinh tự động, có thể cấu hình **Display Name** trong phần target/build settings tương ứng (ví dụ build setting `INFOPLIST_KEY_CFBundleDisplayName`). Chỉ nên chọn một cơ chế làm nguồn giá trị chính, tránh đặt một giá trị ở Info.plist thực và giá trị khác ở generated settings mà không biết cái nào thắng.

Để bản địa hóa, có thể dùng `InfoPlist.strings` trong tài nguyên ngôn ngữ:

```text
vi.lproj/InfoPlist.strings
    CFBundleDisplayName = "Kiểm Kê Nhanh";

en.lproj/InfoPlist.strings
    CFBundleDisplayName = "Quick Inventory";
```

Đây là **hai nội dung tệp riêng biệt**, được trình bày chung để minh họa. Kiểm tra localization đã được đưa vào bundle và hệ thống chọn đúng ngôn ngữ. Các launcher có thể rút gọn tên quá dài; không có bảo đảm mọi tên dài sẽ hiện đầy đủ trên mọi kích thước màn hình.

### 4.4. Tên cửa hàng và tên trên máy là hai nơi cấu hình

Tên sản phẩm hiển thị trên App Store do metadata trong **App Store Connect** quản lý, còn tên dưới biểu tượng trên iPhone đến từ bundle/Info.plist được cài. Thay tên trang App Store không tự cập nhật Info.plist của một binary đã cài; thay Info.plist cần bản build/bản cập nhật mới để đến người dùng.

Trong Swift có thể đọc các giá trị đã đóng gói:

```swift
let bundleIdentifier = Bundle.main.bundleIdentifier
let displayName = Bundle.main.object(
    forInfoDictionaryKey: "CFBundleDisplayName"
) as? String

print("Bundle ID:", bundleIdentifier ?? "(missing)")
print("Display Name:", displayName ?? "(fallback)")
```

Đoạn mã nhằm **xác minh cấu hình tại runtime**, không dùng Bundle ID làm phương pháp xác thực người dùng hoặc thay cho cấu hình backend.

## 5. Cài song song bản development, staging và production

### 5.1. Vì sao nên tách danh tính môi trường?

Đội phát triển thường muốn một nhân viên QA cài cùng lúc app production và bản staging để so sánh dữ liệu, kiểm thử regression và nhận diện sự cố trước khi phát hành. Nếu cả hai dùng cùng `applicationId` hoặc bundle identifier, hệ điều hành có thể coi chúng là **cùng một ứng dụng** để cập nhật/thay thế, phụ thuộc vào chữ ký và quy tắc cài. Điều này làm tăng nguy cơ ghi đè hoặc xóa dữ liệu thử nghiệm.

Quy ước minh họa:

| Môi trường | Android `applicationId` | iOS bundle identifier | Tên hiển thị |
|---|---|---|---|
| Development | `com.example.kiemke.dev` | `com.example.kiemke.dev` | Kiểm Kê Dev |
| Staging | `com.example.kiemke.staging` | `com.example.kiemke.staging` | Kiểm Kê Thử |
| Production | `com.example.kiemke` | `com.example.kiemke` | Kiểm Kê Nhanh |

Đây là **quy ước đề xuất**, không phải hậu tố bắt buộc. Có dự án dùng bản debug riêng với hậu tố `.debug` và bản staging release với `.staging`. Cần thống nhất trước để không tạo nhiều ID khó quản lý.

### 5.2. Android product flavors và build types

Ví dụ Kotlin DSL trong app module, giả định plugin `com.android.application`:

```kotlin
android {
    namespace = "com.example.kiemke"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.kiemke"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"
    }

    flavorDimensions += "environment"
    productFlavors {
        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
        }
        create("production") {
            dimension = "environment"
        }
    }
    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
        getByName("release") {
            // Thiết lập signing, shrinker... theo dự án.
        }
    }
}
```

Kết quả ID cuối cùng theo cấu hình ví dụ:

| Variant | Application ID cuối cùng | Mục đích |
|---|---|---|
| `productionRelease` | `com.example.kiemke` | Ứng viên phát hành chính thức |
| `stagingRelease` | `com.example.kiemke.staging` | Bản staging riêng |
| `productionDebug` | `com.example.kiemke.debug` | Debug nhánh production |
| `stagingDebug` | `com.example.kiemke.staging.debug` | Debug staging |

Hậu tố của **flavor và build type có thể cùng áp dụng**; cần kiểm tra ID của artifact cuối, không suy từ riêng `defaultConfig`. Nếu đã có nhiều flavor dimensions, cách ghép và mức ưu tiên source set phải được kiểm tra cụ thể.

Để tách tên hiển thị, có thể đặt cùng khóa `app_name` trong **source set riêng từng flavor**:

```text
app/src/main/AndroidManifest.xml
    android:label="@string/app_name"

app/src/production/res/values/strings.xml
    <resources><string name="app_name">Kiểm Kê Nhanh</string></resources>

app/src/staging/res/values/strings.xml
    <resources><string name="app_name">Kiểm Kê Thử</string></resources>
```

Đây là **minh họa cây tệp và nội dung tương ứng**, không phải một tệp XML duy nhất. Nếu dùng cách này, tránh tạo thêm giá trị `app_name` trùng trong cùng source set hoặc từ cơ chế generated resources không phù hợp. Các chuỗi không liên quan đến tên ứng dụng có thể để trong `src/main` để chia sẻ.

### 5.3. Xcode schemes, configurations và xcconfig

Trên iOS, có thể dùng nhiều **build configurations** (ví dụ Debug, Staging, Release), **schemes** để chọn cấu hình, và file `.xcconfig` để quản lý giá trị tương ứng. Một cấu hình minh họa cho target iOS dùng Info.plist sinh tự động:

```text
// Staging.xcconfig
PRODUCT_BUNDLE_IDENTIFIER = com.example.kiemke.staging
INFOPLIST_KEY_CFBundleDisplayName = KiemKe Staging
```

```text
// Release.xcconfig
PRODUCT_BUNDLE_IDENTIFIER = com.example.kiemke
INFOPLIST_KEY_CFBundleDisplayName = KiemKe
```

Các cấu hình trên chỉ là **mảnh ví dụ**, cần gắn đúng xcconfig với build configuration và target. Với tên tiếng Việt và bản địa hóa, có thể đặt `CFBundleDisplayName` trong Info.plist/`InfoPlist.strings` theo cấu hình dự án, thay vì phụ thuộc một chuỗi ASCII của ví dụ. Nếu dự án dùng Info.plist thực, kiểm tra việc thay thế biến build setting hoặc khóa cấu hình sao cho bản build nhận đúng giá trị.

Với app extension, widget và các target bổ sung, phải **cấu hình riêng bundle identifier/capability/signing** của từng target; chỉ đổi ID của app chính không tự xử lý tất cả extension.

### 5.4. Danh tính và dữ liệu ở các môi trường phải đi cùng nhau

Mỗi môi trường thường còn có:

- Backend URL, tập dữ liệu, cấu hình OAuth và tài khoản thử nghiệm tương ứng.
- Cấu hình push notification, Firebase hoặc dịch vụ tương tự được đăng ký theo danh tính thật.
- Chứng chỉ/signing và quyền truy cập phù hợp kênh phân phối.
- Icon/badge và tên dễ nhận diện để nhân viên không nhập dữ liệu thật vào staging.
- Cơ chế lưu trữ, Keychain/Keystore và App Groups được kiểm soát để không vô tình chia sẻ dữ liệu không mong muốn.

**Không suy backend URL chỉ từ việc đọc bundle ID/app ID bằng chuỗi con** nếu ứng dụng có nhiều biến thể phức tạp. Nên dùng cấu hình build có kiểu, được kiểm tra trong CI, với thông tin không nhạy cảm. Bí mật xác thực không được nhúng trực tiếp vào repository hoặc coi một ID công khai là secret.

## 6. Đăng ký định danh, ký và đưa ứng dụng lên cửa hàng

### 6.1. Android: application ID, ký và Google Play

Thông thường, **cùng `applicationId` và cơ chế signing/update hợp lệ** là điều kiện quan trọng để một bản được cập nhật thành phiên bản mới của cùng ứng dụng Android. Khi dùng Google Play, app được nhận diện bởi **package name/application ID** gắn với bản ghi phát hành; quy tắc version code và signing phải tuân theo kênh phân phối.

Quy trình kiểm tra:

1. Chốt ID production thuộc quyền quản lý của tổ chức trước khi đăng ký ứng dụng trên Google Play.
2. Cấu hình `applicationId` trong app module và xác minh ID cuối của variant production release.
3. Thiết lập quy trình ký, bảo vệ khóa upload/signing và phân quyền người tạo bản phát hành.
4. Tăng `versionCode` hợp lệ cho bản cập nhật cùng package; đặt `versionName` phục vụ hiển thị.
5. Kiểm tra bản phân phối nội bộ/beta với **đúng ID và đúng dữ liệu môi trường**.
6. Đối chiếu metadata trang cửa hàng, tên hiển thị trong app, quyền, chính sách dữ liệu và bản build trước khi xuất bản.

**Không đổi `applicationId` như cách đổi tên ứng dụng.** Với app đã đăng ký/phát hành, package name là phần nhận diện sản phẩm; chọn ID mới về thực chất là tạo danh tính ứng dụng khác, không phải một bản cập nhật thông thường.

### 6.2. iOS: Bundle ID, Team, provisioning và App Store Connect

Đối với iOS:

1. Chọn bundle identifier production và đăng ký/thiết lập identifier thích hợp trong tài khoản Apple Developer.
2. Chọn **Team** và cấu hình **Signing & Capabilities** trong Xcode; sử dụng automatic hoặc manual signing theo quy trình của nhóm.
3. Đảm bảo provisioning profile/certificate/entitlements tương ứng đúng app ID, thiết bị và loại phân phối khi cần.
4. Chuẩn bị App Store Connect app record gắn với đúng bundle ID; phân biệt bản thử TestFlight và build phát hành.
5. Cập nhật version/build number hợp lệ, kiểm tra quyền truy cập và dữ liệu khai báo.
6. Archive và phân phối đúng scheme/configuration; xác minh danh tính của bundle thực sự được upload.

Đối với ứng dụng đã được tạo và phân phối trên App Store, **bundle identifier phải được xem là danh tính cố định**. Đổi sang bundle ID mới thông thường tương đương phát hành một ứng dụng khác; không tự chuyển dữ liệu sandbox, đăng ký push hoặc lịch sử cài đặt của ứng dụng cũ qua danh tính mới.

### 6.3. Vì sao app build được vẫn có thể phát hành sai?

Build tool chủ yếu xác minh cú pháp, liên kết và cấu hình có đủ điều kiện tạo artifact. Nó không biết tổ chức có vô tình dùng endpoint staging cho app production, đưa nhầm label “Test” cho người dùng, hay chưa đăng ký push topic cho ID mới. Vì vậy cần **kiểm tra artifact cuối** cùng với signing, phiên bản và cấu hình dịch vụ, không chỉ dựa vào lệnh build thành công.

## 7. Dịch vụ SDK liên quan trực tiếp đến định danh

Định danh ứng dụng được nhiều cơ chế coi là đầu vào cấu hình hoặc điều kiện bảo mật:

| Dịch vụ/tính năng | Android thường cần | iOS thường cần | Hậu quả khi sai |
|---|---|---|---|
| Firebase hoặc dịch vụ tương tự | Client cấu hình theo package name/`applicationId`, đôi khi thêm SHA của chứng chỉ ký | Client cấu hình theo bundle ID, SDK options/file đúng target | Khởi tạo sai app, xác thực hoặc nhận thông báo thất bại |
| Push notification | Package/SDK cấu hình và quyền Android liên quan | APNs environment/topic, bundle ID, capability và entitlement thích hợp | Token hoặc thông báo không sử dụng được |
| Android App Links / iOS Universal Links | Domain association liên hệ package name và chứng chỉ ký | Associated Domains và tệp association liên hệ App ID/bundle | Nhấn liên kết không mở đúng app hoặc không được hệ thống xác thực |
| OAuth / đăng nhập bằng bên thứ ba | Redirect URI, package và dấu vân tay chứng chỉ khi provider yêu cầu | Bundle/client ID và URL schemes/redirect được đăng ký | Callback đăng nhập không về app |
| App Groups / chia sẻ dữ liệu extension | Cấu hình provider/authority hay các cơ chế chia sẻ có kiểm soát | App Groups entitlement và định danh nhóm của những target được phép | Widget/extension không truy cập dữ liệu như thiết kế |
| Provider, FileProvider hoặc IPC | Authority phải duy nhất theo danh tính cài | Bundle/extension identifier và entitlement tương ứng | Xung đột authority hoặc truy cập nhầm thành phần |

Ví dụ Android `FileProvider` thường dùng authority có hậu tố từ ID cuối cùng của app để các variant có thể cài song song:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
```

`\${applicationId}` ở trên là **manifest placeholder** do Android Gradle Plugin thay khi merge manifest, không phải mã Kotlin/Java. Mẫu là minh họa kỹ thuật; dự án thật phải xác nhận đúng cấu hình `FileProvider`, tài nguyên path và chính sách chia sẻ URI. Nếu viết cứng authority `com.example.kiemke.fileprovider` cho cả staging lẫn production, cài song song có thể phát sinh xung đột.

**Đối với push và tác vụ nền:** thêm một bundle ID/app ID mới thường đòi hỏi thêm cấu hình riêng cho push/capability. Không nên chỉ copy cấu hình production sang staging rồi thử bắn notification vào cùng token. API permission, hạn chế chạy nền và cách hệ điều hành định tuyến thông báo vẫn phải được thử trên Android/iOS thực.

### 7.1. Nhiều bundle trong một ứng dụng iOS

Một ứng dụng iOS có thể chứa notification service extension hoặc widget. Ví dụ:

```text
App chính:
    com.example.kiemke
NotificationServiceExtension:
    com.example.kiemke.NotificationService
WidgetExtension:
    com.example.kiemke.Widget
```

Các target mở rộng dùng **bundle ID riêng** và cần signing, entitlement và cấu hình tài nguyên riêng; hậu tố minh họa phải phù hợp các ràng buộc của loại extension và khả năng đăng ký của tổ chức. Nếu extension muốn dùng chung dữ liệu, cần App Groups và quy tắc truy cập có kiểm soát; không tự động có quyền đọc sandbox của app chính chỉ vì bundle ID có chung tiền tố.

## 8. Đổi tên thương hiệu và thay đổi danh tính: khác nhau hoàn toàn

### 8.1. Đổi tên hiển thị là thay đổi giao diện/metadata

Giả sử thương hiệu “Kiểm Kê Nhanh” đổi thành “Kho Gọn”. Thông thường nhóm có thể:

- Đổi `android:label`/`app_name` trong Android resources.
- Đổi `CFBundleDisplayName`/bản địa hóa trên iOS.
- Cập nhật biểu tượng, tên trong giao diện, tài liệu hỗ trợ và metadata cửa hàng.
- Phát hành phiên bản mới, kiểm tra người dùng thấy đúng tên sau khi cập nhật.

`applicationId` và bundle identifier vẫn giữ `com.example.kiemke`. Đó là lựa chọn hợp lý vì định danh ổn định, còn tên thương hiệu có thể thay đổi.

### 8.2. Đổi định danh là thay đổi lớn về phân phối và dữ liệu

Nếu định chuyển `com.example.kiemke` sang `com.example.kho gon` thì trước hết **chuỗi mới có khoảng trắng và không hợp lệ**; ngay cả với chuỗi hợp lệ như `com.example.khogon`, đổi danh tính cũng có những hệ quả:

| Hệ quả | Vì sao cần quan tâm |
|---|---|
| Cài đặt/cập nhật | OS/cửa hàng coi đó là một danh tính khác; người dùng không tự nhận cập nhật như cùng app |
| Dữ liệu cục bộ | Sandbox/lưu trữ gắn với danh tính ứng dụng; app mới không tự thấy cơ sở dữ liệu app cũ |
| Quyền người dùng | Cấp quyền và cấu hình thông báo thường gắn với ứng dụng đã cài |
| Đăng nhập, OAuth | Redirect, client ID, deep link và cấu hình provider có thể phải đăng ký lại |
| Push | Token, capability/topic/registration phải được kiểm tra lại cho app mới |
| Deep/universal links | Cần đăng ký association cho danh tính mới |
| Signing và cửa hàng | Bản ghi phát hành, entitlement, profile và thông tin ký phải được thiết lập phù hợp |
| Vận hành | Crash analytics, hỗ trợ, thiết bị beta và tự động hóa CI/CD cần cấu hình theo bản mới |

**Không thay tên package/bundle giữa các bản cập nhật chỉ để cho thư mục và thương hiệu trông thống nhất.** Nếu thực sự có yêu cầu thay danh tính vì tái cấu trúc sản phẩm, cần một kế hoạch chuyển người dùng và dữ liệu được phê duyệt, có phân tích các cơ chế di chuyển hợp lệ trên từng nền tảng. Không hứa dữ liệu tự chuyển chỉ nhờ đổi tên trường cấu hình.

## 9. Kiểm tra giá trị thực trong artifact và thiết bị

### 9.1. Android: kiểm tra variant, manifest và bản cài

Các bước có thể sử dụng trong môi trường đã cài Android SDK/Gradle:

```bash
./gradlew :app:assembleStagingDebug
./gradlew :app:assembleProductionRelease
```

Đây là **ví dụ câu lệnh** cho dự án dùng Gradle wrapper; trên Windows có thể chạy `gradlew.bat` hoặc `.\gradlew.bat` trong PowerShell. Kiểm tra đường dẫn artifact thực tế sau build, không mặc định tên output không đổi qua các bản AGP.

Một số công cụ xác minh danh tính:

```bash
# Kiểm tra application ID ghi trong APK bằng công cụ thuộc Android SDK.
apkanalyzer manifest application-id path/to/app.apk

# Khi cài trên thiết bị, liệt kê package phù hợp.
adb shell pm list packages com.example.kiemke
```

Với Android App Bundle (AAB), kiểm tra metadata/build variant bằng công cụ phù hợp như bundletool hoặc báo cáo của pipeline; không sử dụng kết quả đọc APK khác để suy ra AAB sẽ phát hành chính xác. Xem **merged manifest** để kiểm tra launcher label, authority và meta-data SDK sau khi flavor/build type được áp dụng.

Trên thiết bị thử, cài **production và staging song song** nếu thiết kế yêu cầu, sau đó kiểm tra: có hai icon rõ ràng; mỗi app gọi đúng backend; không đọc nhầm dữ liệu cục bộ; deep link và thông báo mở đúng app.

### 9.2. iOS: kiểm tra Info.plist và signing cuối cùng

Sau khi build/archive, kiểm tra Info.plist của **app bundle thực tế**:

```bash
plutil -p path/to/KiemKeApp.app/Info.plist
```

Đối chiếu `CFBundleIdentifier`, `CFBundleDisplayName`, `CFBundleShortVersionString`, `CFBundleVersion` và quyền khai báo cần thiết. Có thể kiểm tra thêm entitlements/chữ ký bằng công cụ codesign của Apple:

```bash
codesign -d --entitlements :- path/to/KiemKeApp.app
```

Đây là **các lệnh minh họa cho môi trường có Xcode command line tools**, không phải công cụ được giả định có sẵn ở mọi hệ điều hành. Khi dùng Xcode Organizer, cần xác nhận đang archive đúng scheme, configuration, Team, target và bundle ID trước khi upload. Đối với extension, kiểm tra Info.plist và entitlement của **từng bundle** chứ không chỉ app chính.

Sau khi cài trên iPhone/simulator thích hợp, xác nhận tên dưới icon, khả năng mở app, quyền truy cập, luồng universal link, thông báo và kết nối đúng môi trường. Có thể kiểm tra giá trị lúc chạy bằng `Bundle.main.bundleIdentifier`, nhưng nên bảo đảm nhánh kiểm tra/debug không tiết lộ dữ liệu cấu hình nhạy cảm trong log production.

### 9.3. Ma trận kiểm thử định danh

| Kiểm thử | Android | iOS | Kỳ vọng |
|---|---|---|---|
| Danh tính bản production | application ID đúng trong artifact | `CFBundleIdentifier` đúng trong .app | Trùng cấu hình và bản ghi phát hành dự kiến |
| Bản staging cùng tồn tại | ID/hậu tố khác production | Bundle ID khác production | Cài song song, dễ phân biệt icon/label |
| Tên hiển thị và bản địa hóa | `android:label`/resources theo locale | `CFBundleDisplayName`/InfoPlist.strings | Đúng tên trên thiết bị được hỗ trợ |
| Liên kết và đăng nhập | App Links/OAuth theo package/cert | Universal Links/OAuth theo App ID/bundle | Callback mở đúng variant |
| Push và quyền | Cấu hình SDK/package và permission | APNs/capability/topic phù hợp | Token thuộc đúng môi trường; thông báo nhận đúng app |
| Cập nhật phiên bản | Same app ID, signing hợp lệ, `versionCode` thích hợp | Same bundle ID/signing hợp lệ, version/build hợp lệ | Dữ liệu cục bộ được giữ theo đường nâng cấp được hỗ trợ |
| Dữ liệu ngoại tuyến | Staging và production không nhầm dữ liệu | Sandbox/App Groups đúng thiết kế | Không vô tình dùng dữ liệu/tài khoản sai |
| Build phát hành | Release variant, endpoint và metadata đúng | Archive scheme, Team và entitlement đúng | Artifact được phân phối đúng môi trường |

## 10. Tránh lỗi thường gặp khi cấu hình

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và sửa |
|---|---|---|
| Android báo ứng dụng chưa cài được hoặc xung đột | Hai bản cùng application ID nhưng ký khác hoặc version/đường cập nhật không phù hợp | Kiểm tra ID cuối, signing và version; tách ID staging nếu cần cài song song |
| Android bản staging cài đè production | Cấu hình suffix/flavor bị thiếu hoặc chọn sai variant | Đọc output của Gradle, APK/AAB metadata và merged manifest |
| Swift/iOS không ký hoặc provisioning không khớp | Bundle ID, Team, App ID/capability hoặc profile không tương ứng | Đối chiếu target Signing & Capabilities, Apple Developer và build artifact |
| Xcode chạy đúng trên simulator nhưng thiếu push trên máy thật | Push capability/entitlement/environment chưa đúng | Kiểm tra app ID, provisioning, APNs và log/thiết bị |
| Tên trên icon khác tên cửa hàng | Metadata store và label/Info.plist quản lý riêng | Chỉnh đúng nơi, tạo bản build mới nếu cần thay nhãn trong app |
| Tên staging vẫn là tên production | Không có strings/source set hoặc xcconfig được chọn sai | Kiểm tra variant/scheme và tài nguyên trong artifact cuối |
| Android `R`/class reference lỗi sau đổi `namespace` | Refactor package/class chưa đồng bộ; import cũ | Đối chiếu namespace, package, manifest và code generated |
| Dịch vụ bên thứ ba không hoạt động trên staging | Package/Bundle ID mới chưa được đăng ký hoặc dùng sai client config | Tạo/đăng ký client theo ID mới và kiểm tra ký/redirect |
| Deep link mở nhầm ứng dụng | Association/intent filter, scheme hoặc domain dùng chung không kiểm soát | Kiểm tra Android App Links, iOS Associated Domains và priority routing |
| Provider authority bị trùng | Giá trị authority hard-code cho nhiều flavor | Dùng placeholder ID cuối hoặc cơ chế đặt tên duy nhất |
| Widget không thấy dữ liệu | Extension dùng nhóm/entitlement không đúng | Kiểm tra App Groups và quyền truy cập từng target |
| Đổi bundle ID rồi không thấy dữ liệu cũ | Bundle mới có sandbox khác | Giữ ID cho cập nhật thông thường; nếu phải đổi cần kế hoạch chuyển dữ liệu |
| CI tạo đúng file nhưng upload sai app | Script chọn nhầm track/app record/scheme | Thêm bước xác minh ID artifact, target store và gate phê duyệt |

**Đừng giải quyết bằng cách gỡ cài đặt production của người dùng hoặc xóa dữ liệu cục bộ tùy tiện.** Với môi trường phát triển có thể xóa bản thử để điều tra, nhưng trên thiết bị thật đang chứa dữ liệu cần giữ, phải xác định rõ tác động trước khi thực hiện.

## 11. Tình huống xuyên suốt: dự án Kiểm Kê Nhanh

Đội đang thiết kế ứng dụng kiểm kê chạy trên cả Android và iOS. Tính năng gồm quét mã bằng camera, nhập mã thủ công khi quyền camera bị từ chối, lưu phiếu ngoại tuyến và đồng bộ khi có kết nối. Hai nhóm cần thử nghiệm riêng backend staging và production, còn người dùng cuối chỉ nhận bản production.

### 11.1. Quyết định định danh và cấu hình

| Hạng mục | Quyết định mẫu |
|---|---|
| Product identity | “Kiểm Kê Nhanh” là tên thương hiệu, có thể đổi sau này |
| Android production | `applicationId = "com.example.kiemke"` |
| Android staging | `applicationId = "com.example.kiemke.staging"` |
| Android namespace | `com.example.kiemke`, dùng chung giữa các flavor |
| iOS production | `CFBundleIdentifier = com.example.kiemke` |
| iOS staging | `CFBundleIdentifier = com.example.kiemke.staging` |
| Display name | Production “Kiểm Kê Nhanh”; staging “Kiểm Kê Thử” |
| Backend | URL và cấu hình auth riêng theo môi trường, được xác minh khi build |
| Push/deep link | Đăng ký và thử riêng theo từng danh tính cùng signing/capability cần thiết |
| Dữ liệu cục bộ | Mỗi bản dùng vùng dữ liệu theo thiết kế; không gửi outbox staging sang production |

### 11.2. Một sự cố cấu hình và cách tìm nguyên nhân

Sau khi cài `stagingDebug` lên Android, tester nhìn thấy icon “Kiểm Kê Thử” nhưng đăng nhập lại đi tới máy chủ production. Như vậy tên hiển thị và `applicationId` **có thể đã đúng**, còn cấu hình endpoint/OAuth chưa được tách theo variant. Sửa tên launcher không giải quyết được.

Quy trình:

1. Đọc `applicationId` của APK đang cài, xác nhận đúng `com.example.kiemke.staging.debug`.
2. Xác minh build variant, merged manifest và tài nguyên tên trong artifact.
3. Đọc cấu hình **không nhạy cảm** biểu thị môi trường backend; xác nhận file cấu hình SDK và OAuth client tương ứng.
4. Tạo lại bản thử, kiểm tra bằng tài khoản/dữ liệu staging không chứa thông tin thật.
5. Thêm kiểm tra CI để thất bại build/release khi artifact có ID staging nhưng cấu hình production ngoài chủ đích.

Sự cố tương tự trên iOS có thể là archive chọn `Release.xcconfig` trong khi tester nghĩ đang chạy Staging scheme. Cần đọc `CFBundleIdentifier` và build settings **của artifact**, sau đó kiểm tra cấu hình API/SDK thực sự được nhúng, thay vì chỉ nhìn tên scheme trong IDE.

### 11.3. Tên hiển thị không thay thế trạng thái nghiệp vụ

Ứng dụng có thể mang đúng tên trên cả hai hệ điều hành nhưng vẫn xử lý dữ liệu ngoại tuyến sai. Sau khi kiểm tra danh tính, đội vẫn cần test: tạo phiếu khi offline, mở lại app, xác nhận phiếu còn trong lưu trữ cục bộ, rồi mới đồng bộ theo điều kiện hệ điều hành cho phép. **Định danh đúng giúp định tuyến các dịch vụ và dữ liệu đúng ứng dụng; nó không tự bảo đảm logic lưu trữ, quyền camera hay lịch chạy nền đúng.**

## 12. Bài tập áp dụng

### Đề bài

Nhóm Mobile có ba môi trường `development`, `staging`, `production` cho ứng dụng **Kho Gọn**, sử dụng Android native và iOS native. Dự án có sẵn:

```text
Android:
    namespace = "com.acme.stock"
    defaultConfig.applicationId = "com.acme.stock"
    debug.applicationIdSuffix = ".debug"

iOS:
    Target: StockApp
    Product Bundle Identifier (Release) = com.acme.stock
```

Yêu cầu:

- Mỗi nền tảng phải có ít nhất **bản staging và production cài song song** trên thiết bị kiểm thử.
- Tên dưới icon production là **Kho Gọn**, staging là **Kho Gọn Thử**; ứng dụng hỗ trợ tiếng Việt và tiếng Anh.
- Tài khoản đăng nhập, push notification và deep/universal link của staging không được vô tình dùng cấu hình production.
- Phiên bản tiếp theo đổi thương hiệu sản phẩm thành “Kho Gọn Pro”, nhưng phải là **bản cập nhật của ứng dụng production hiện có**.
- Có một notification service extension trên iOS.

Hãy:

1. Đặt `applicationId` Android và bundle ID iOS cho staging/production; giải thích lựa chọn **namespace** Android và tên target Swift.
2. Mô tả nơi cấu hình tên hiển thị theo locale trên hai hệ điều hành.
3. Đề xuất flavors/build types Android và scheme/build configuration iOS để tránh chọn sai môi trường.
4. Liệt kê ít nhất **năm nơi cần cập nhật** khi thêm danh tính staging (ngoài dòng bundle ID/application ID).
5. Nêu cách đặt danh tính và signing/capability cho extension iOS.
6. Giải thích vì sao không được đổi `com.acme.stock` sang một Bundle ID/package khác chỉ vì thương hiệu thành “Kho Gọn Pro”.
7. Đề xuất các bước kiểm tra artifact trước khi phát hành.

### Gợi ý tự đối chiếu

- **Production** giữ `com.acme.stock` trên cả hai hệ. **Staging** dùng `com.acme.stock.staging` (hoặc quy ước khác đã thống nhất) để cài song song. Nếu có suffix debug thì phải tính đến `com.acme.stock.staging.debug` khi build debug.
- Android `namespace` có thể tiếp tục là `com.acme.stock`; package Kotlin giữ nguyên. Tên target Swift `StockApp` có thể giữ nguyên, vì **tên target không phải danh tính cài đặt**.
- Android dùng `android:label` tham chiếu string resource được tách theo flavor/locale. iOS dùng `CFBundleDisplayName` và `InfoPlist.strings` nếu cần bản địa hóa.
- Khi thêm staging, cần xét: backend URL, OAuth/redirect, Firebase/push/APNs, App Links/Associated Domains, signing/provisioning, entitlement/App Groups, analytics, cấu hình cơ sở dữ liệu, source set/xcconfig và kiểm tra CI.
- Extension iOS có Bundle ID riêng, ví dụ `com.acme.stock.NotificationService`; staging extension cần danh tính tách biệt tương ứng nếu xây thành target riêng. Signing và capability phải tương ứng từng target, không tự kế thừa từ main app.
- Đổi thương hiệu thành “Kho Gọn Pro” chỉ cần thay tên dưới biểu tượng, metadata cửa hàng, nội dung UI và tài nguyên thương hiệu. **Giữ ID production** để đảm bảo đường cập nhật hợp lệ.
- Trước phát hành: xem ID thật trong APK/AAB hoặc iOS `.app`, kiểm tra tên/locale, signing, cấu hình môi trường, quyền, push/link, cập nhật version và chạy thử nâng cấp từ bản đã phát hành.

## 13. Checklist cuối bài

| Cần kiểm tra | Câu hỏi tự đánh giá |
|---|---|
| **Danh tính** | Tôi đã xác định đúng application ID/bundle identifier production và ghi rõ trách nhiệm sở hữu chưa? |
| **Ranh giới tên gọi** | Tôi có phân biệt tên thương hiệu, label/Display Name, namespace và tên store không? |
| **Môi trường** | Development/staging/production có ID, backend và cấu hình dịch vụ được kiểm soát riêng không? |
| **Android** | `applicationId`, `namespace`, flavor/build type, manifest, resources và signing có khớp artifact? |
| **iOS** | Bundle ID, Team, entitlement, provisioning, Info.plist, target/extension và scheme có khớp artifact? |
| **SDK/tính năng** | Firebase/OAuth, push, App Links/Universal Links, Provider và App Groups đã đăng ký đúng danh tính chưa? |
| **Người dùng** | Tên hiển thị đúng locale và bản staging dễ phân biệt production? |
| **Dữ liệu** | Cài song song và cập nhật có tránh nhầm dữ liệu, tài khoản, outbox và thông báo? |
| **Phát hành** | Pipeline xác nhận đúng ID và cấu hình trước khi đưa APK/AAB/IPA tới kênh phân phối? |
| **Đổi tên** | Khi chỉ đổi thương hiệu, chúng ta giữ danh tính ổn định để người dùng nhận bản cập nhật? |

**Điểm cần nhớ:** `applicationId` trên Android và `CFBundleIdentifier` trên iOS quyết định ứng dụng được hệ điều hành/cửa hàng nhận diện như thế nào; `namespace` và tên module giúp tổ chức mã nguồn; `android:label` và `CFBundleDisplayName` quyết định tên người dùng nhìn thấy. Một cấu hình tốt làm rõ các vai trò này, tách môi trường một cách có kiểm soát và kiểm tra danh tính **trong artifact cuối** trước khi phát hành.
