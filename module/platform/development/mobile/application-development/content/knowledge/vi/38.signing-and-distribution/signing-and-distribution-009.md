# Đối chiếu bundle hoặc application identifier với hồ sơ phân phối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **application identifier/bundle identifier** trong việc hệ điều hành và cửa hàng ứng dụng nhận diện một app Android/iOS, phân biệt với tên hiển thị và phiên bản.
2. Phân biệt Android **Gradle `applicationId`**, Android `namespace`, tên package của lớp Kotlin/Java, trường `package` trong manifest cuối và **package name trong Google Play Console**.
3. Phân biệt iOS **`PRODUCT_BUNDLE_IDENTIFIER`**, `CFBundleIdentifier`, **Bundle ID được đăng ký trong Apple Developer**, **App ID (prefix + Bundle ID)**, Team/App ID prefix và bản ghi ứng dụng trong **App Store Connect**.
4. Giải thích tại sao **tên app, tên product, display name, application label, SKU, release version và mã build** không thay cho danh tính phân phối.
5. Đối chiếu **application ID/Bundle ID giữa các tầng**: source config → build variant/scheme → manifest/Info.plist trong artifact → cấu hình ký → hồ sơ store → bản đã phát hành.
6. Biết cách đọc Android **AAB/APK**, kiểm mã package, version và chứng chỉ liên quan; không nhầm **upload key** với **Google Play app-signing key**.
7. Biết cách đọc iOS **archive/IPA, Info.plist, code-signing entitlements và provisioning profile**, không tự coi `CODE_SIGN_IDENTITY` là Bundle ID.
8. Thiết kế chính sách cho **dev/staging/production** với application ID/Bundle ID riêng, build flavors, `applicationIdSuffix`, Xcode schemes/configurations và provisioning profiles đúng.
9. Kiểm cách **widgets, share/notification extensions, companion targets và framework bundles** có identifiers khác host app nhưng cần quan hệ embedding/entitlements hợp lệ.
10. Lập bảng phụ thuộc dịch vụ theo identity: **Firebase/FCM/APNs, App Links/Universal Links, OAuth redirect URI, Keychain/App Groups, FileProvider authority, entitlement và store in-app products**.
11. Phân biệt vấn đề **identifier mismatch**, **signing mismatch**, **version collision**, **wrong store account/track**, **permission/entitlement mismatch** và **backend authorization**.
12. Xây **release identity manifest** ghi thông tin dự kiến, sau đó kiểm **actual signed artifacts** và store records; tránh sửa tay metadata sau QA.
13. Thiết kế kiểm tự động **fail-closed** trong CI trước upload, với quyền hạn rõ cho pipeline phát hành và không làm lộ khóa ký, token, provisioning profile.
14. Hiểu vì sao việc **đổi identity production** thường không phải một bản cập nhật thông thường: có thể dẫn tới app mới, sandbox khác, links/push/OAuth khác và yêu cầu kế hoạch chuyển đổi dữ liệu/người dùng.
15. Kiểm đường nâng từ bản cũ khi user đang có **dữ liệu offline, ảnh pending, token và background work**, chứ không chỉ xem app mới cài thành công.
16. Triển khai test matrix gồm **64 ca**, 16 tiêu chí nghiệm thu, phân biệt tình trạng PASS/FAIL/BLOCKED/NOT_RUN và lưu bằng chứng chính xác.
17. Xử lý thực tế các lỗi thường gặp: Google Play báo package không khớp, iOS provisioning “doesn't include” App ID, extension/entitlement mismatch, FCM/APNs không nhận token, callback OAuth sai.
18. Tự xây bảng đối chiếu cho một release Android/iOS nhiều môi trường và giải bài tập độc lập trước khi đưa ra quyết định phát hành.

Bài thuộc chương **Ký và phân phối** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc, làm việc với vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Trong thực tế, **một lần ký thành công không đồng nghĩa đang ký đúng ứng dụng**. Nếu release pipeline dùng sai identifier, binary có thể được hệ điều hành coi là ứng dụng mới, không cập nhật bản cũ, không nhận push hoặc không gắn đúng hồ sơ phân phối.

**Nguyên tắc xuyên suốt:** *Đối chiếu identity phải dựa trên giá trị **đã resolve trong artifact cuối**, ký đúng và liên kết với **đúng bản ghi của store**, không chỉ dựa vào tên app hoặc một dòng cấu hình dự án.* Các nền tảng có hệ thống định danh riêng và dịch vụ liên quan; không thể lấy cùng một chuỗi để chứng minh hai store đã được cấu hình đúng.

## 1. Tình huống xuyên suốt: FieldInspection Mobile bị trỏ nhầm môi trường

### 1.1. Bối cảnh nghiệp vụ

**FieldInspection Mobile** có Android Kotlin và iOS Swift. Nhân viên hiện trường tạo biên bản, chụp ảnh, lưu ngoại tuyến, đăng nhập, đồng bộ bằng tác vụ nền và mở thông báo qua deep link. Nhóm chuẩn bị phát hành bản **2.6.1**, nhưng dự án có cả **staging** và **production**:

- Android flavor `production` và `staging`.
- iOS scheme/configuration `Production` và `Staging`.
- Hai ứng dụng có thể cùng nằm trên thiết bị QA; phải tách dữ liệu, push, redirect và quyền ký.
- CI có một workflow dùng chung và đang có nguy cơ chọn nhầm target khi archive.

### 1.2. Bộ dữ liệu tình huống (toàn bộ synthetic)

| Thành phần | Production | Staging | Giải thích |
| --- | --- | --- | --- |
| Android `applicationId` | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | Hai ứng dụng cài đặt khác nhau |
| Android Gradle `namespace` | `com.example.fieldinspection.android` | Giữ namespace source chung | Không phải applicationId |
| Google Play app record | `play-prod-FI` | `play-test-FI` (nếu có) | Mã record giả định |
| iOS Bundle ID | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | Hai hồ sơ Bundle ID |
| Apple Team ID | `TEAMFIA123` | `TEAMFIA123` | Ví dụ Team ID, không khẳng định App ID prefix trong mọi tình huống |
| App Store Connect app | `asc-prod-FI` | `asc-test-FI` (nếu tạo) | Mã record giả định |
| Android version | `2.6.1 / code 560021` | `2.6.1-stg / code 1802` | Khác namespace/phân phối |
| iOS version | `2.6.1 / build 622` | `2.6.1 / build 122` | Marketing format theo Apple |
| Backend | `api.production.example` | `api.staging.example` | Tên miền giả, không tồn tại theo cam kết |
| Android push | `FCM-prod-project` | `FCM-stage-project` | Cần client package/credentials phù hợp |
| Apple push | Production APNs entitlement/profile | Sandbox/dev APNs config theo channel | Environment khác nhau tùy distribution |
| Deep links | `app.example.test` | `staging.app.example.test` | Domain giả, association file phải kiểm |
| Test run | `run-identity-042` | Cùng một fixture run | Không phải deployment thực |
| Dữ liệu offline A | `INSPECTOR-A/TENANT-NORTH`, `INSP-804`, `OP-804-1` | Fixture tương ứng nếu cần | Kiểm update path |

**Không có PRACTICE_CONTEXT do Prime cung cấp.** Bảng này chỉ là **dữ liệu giảng dạy**: package names, Team ID, FCM projects, domains, versions và store IDs đều giả định, không được dùng để đăng ký bundle, publish hoặc gửi push thật. Chỉ tạo dữ liệu synthetic trong sandbox được cấp phép khi áp dụng bài.

### 1.3. Sự cố giả định cần chẩn đoán

CI gắn nhãn “Production Release”, nhưng dùng `stagingRelease` Android variant và `Staging` iOS scheme. Android AAB chứa `com.example.fieldinspection.staging`, còn hồ sơ Play production là `com.example.fieldinspection`. Trên iOS, archive chứa Bundle ID staging nhưng release engineer chọn App Store Connect record production.

Đây là **identity mismatch**. Thay tên hiển thị thành “FieldInspection” hoặc tăng versionCode/build number **không sửa** sự khác biệt. Phải sửa config/variant/scheme, tạo **artifact mới**, ký/inspect/QA lại và chỉ upload lên đúng hồ sơ phân phối.

### 1.4. Sáu bất biến của một release hợp lệ

1. **Đúng identity:** Android applicationId cuối đúng package name của app record được chọn; iOS CFBundleIdentifier cuối đúng Bundle ID của app record.
2. **Đúng signing lineage/team:** Android certificate/update signing path đúng quy định; iOS team/profile/capabilities đúng.
3. **Đúng môi trường:** Production không tham chiếu push, backend, OAuth và deep-link registrations của staging.
4. **Đúng artifact:** SHA/commit/build/version khớp bản QA đã kiểm, không sửa metadata sau ký.
5. **Đúng embedded targets:** iOS extensions, Android providers/services và entitlements liên quan khớp app identity có chủ đích.
6. **Đúng đường cập nhật:** Nếu là update, vẫn giữ dữ liệu người dùng/worker/file offline; không tự thay package/bundle identity rồi giả dữ liệu tự chuyển.

### 1.5. Đường dữ liệu kiểm chứng

~~~mermaid
flowchart TB
  SOURCE["Release intent / Git commit"] --> BUILD["Gradle variant / Xcode scheme"]
  BUILD --> ART["Signed AAB/APK / Archive IPA"]
  ART --> ID["Actual package / CFBundleIdentifier"]
  ART --> SIGN["Actual signing and entitlements"]
  ID --> MATCH{"Matches selected store app record?"}
  SIGN --> MATCH
  MATCH -->|No| BLOCK["Stop: identity/config mismatch"]
  MATCH -->|Yes| SERVICES["Push / OAuth / links / extensions"]
  SERVICES --> QA["QA signed candidate + update path"]
  QA --> STORE["Authorized distribution and monitoring"]
~~~

Vòng đối chiếu cần **đi từ source ra artifact rồi so ngược với store record**; không tạo giá trị “expected” bằng cách đọc lại chính artifact đang sai mà bỏ hồ sơ phát hành độc lập.

## 2. Identity nào là cố định, metadata nào có thể đổi?

### 2.1. Bảng tách khái niệm

| Khái niệm | Android | iOS | Có phải identity phân phối? |
| --- | --- | --- | --- |
| Tên hiển thị | `android:label` / string resource | `CFBundleDisplayName` | **Không** |
| Tên module/target | `:app`, flavor/build type | Xcode project, target, scheme | **Không** |
| Namespace nguồn | Gradle `namespace` | Swift module name | **Không** |
| Định danh ứng dụng | Final `applicationId` / manifest package | Final `CFBundleIdentifier` | **Có** |
| Hồ sơ developer | Play app package record / Google account | Apple Developer registered Bundle ID / App ID | **Có, để đối chiếu** |
| Hồ sơ store | Google Play Console app | App Store Connect app record | **Có** |
| Ký/phân phối | Upload key / Play app-signing key | Distribution cert / provisioning profile/team | **Liên quan, không thay ID** |
| Phiên bản sản phẩm | `versionName` | `CFBundleShortVersionString` | Không thay identity |
| Số build | `versionCode` | `CFBundleVersion` | Phân biệt build, không thay identity |

### 2.2. Tên hiển thị có thể trùng

Hai ứng dụng có thể cùng hiển thị “FieldInspection” nhưng mang IDs khác nhau; hệ điều hành có thể cho cài song song nếu thỏa các điều kiện ký/phân phối. Ngược lại, đổi display name từ “FieldInspection” sang “FieldInspection Pro” không tự tạo một app mới nếu identity giữ nguyên và update path hợp lệ.

**Không dùng tên trên màn Home hoặc icon để suy package/bundle ID.** QA cần lấy identity từ hệ điều hành hoặc artifact.

### 2.3. Package/bundle identity không phải tên source

Refactor code Android từ `com.old.ui` sang `com.new.ui`, đổi Kotlin package declarations hoặc đổi Gradle `namespace` không bắt buộc đổi applicationId production. Trong iOS, đổi `PRODUCT_NAME`, Swift module name hoặc tên `.xcodeproj` không bắt buộc đổi `PRODUCT_BUNDLE_IDENTIFIER`.

Đây là tách biệt có chủ đích giúp **refactor cấu trúc code** trong khi giữ **đường cập nhật và dữ liệu người dùng**.

### 2.4. Bản ghi cửa hàng không phải tên file

File `fieldinspection-release.aab` hay `FieldInspection.ipa` có thể chứa identity staging. Đổi tên file **không đổi metadata bên trong**. Build number tăng cũng không khiến hồ sơ store production “nhận đại” một identifier khác. **Đọc artifact; không đoán từ filename.**

### 2.5. Một chuỗi trên Android và iOS vẫn là hai namespace

Ví dụ cả hai platforms dùng `com.example.fieldinspection`. Hai hệ sinh thái quản đăng ký, signing, thiết bị và stores **độc lập**. Tên chuỗi giống nhau chỉ giúp consistency trong team; **không chứng minh** Apple Team và Google Play account cùng sở hữu ứng dụng hoặc backend phải cấp cùng OAuth configuration.

## 3. Android: applicationId khác namespace và package của mã nguồn

### 3.1. Gradle applicationId quyết định danh tính cài đặt/phân phối

Với ứng dụng Android dùng Android Gradle Plugin hiện đại, `applicationId` trong cấu hình Gradle là danh tính app mà Android và Play sử dụng cho bản phân phối. **Final manifest package** được sinh/resolve khi build. Mỗi variant có thể khác applicationId do flavors, suffix hoặc variant APIs.

### 3.2. namespace phục vụ code/resources

Gradle `namespace` thường được dùng để xác định namespace cho generated R/BuildConfig và code, không phải tự động luôn là app package được phân phối. Cấu hình gợi ý:

~~~kotlin
// app/build.gradle.kts (simplified illustrative excerpt)
android {
    namespace = "com.example.fieldinspection.android"

    defaultConfig {
        applicationId = "com.example.fieldinspection"
        minSdk = 26
        versionCode = 560021
        versionName = "2.6.1"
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
~~~

**Lưu ý:** giá trị `minSdk=26` và số version chỉ là ví dụ; code chưa bao gồm plugin declarations/signing settings. Một ứng dụng production phải kiểm API/targetSdk và cấu hình thực theo tài liệu tương ứng. `namespace` và `applicationId` khác nhau **không mặc nhiên là lỗi**.

### 3.3. Đường kiểm từ Gradle tới AAB/APK

~~~text
app/build.gradle.kts:
  defaultConfig.applicationId = com.example.fieldinspection

variant productionRelease:
  resolved applicationId = com.example.fieldinspection

final AAB / APK:
  manifest package = com.example.fieldinspection

Google Play production app record:
  package name = com.example.fieldinspection
~~~

**Đúng phải so giá trị resolved/final**, không chỉ `defaultConfig`. Khi dùng `applicationIdSuffix`, product flavors, convention plugins hoặc CI overrides, kết quả final có thể khác ý định ban đầu.

### 3.4. Tại sao đổi applicationId là nguy hiểm?

Khi package name thay đổi, Android thường coi là ứng dụng **khác** về cài đặt/sandbox/update lineage. Hậu quả:

- User có thể thấy hai icon/apps hoặc không nhận update của app cũ.
- Private app data, databases, files và Keystore aliases không tự chuyển.
- Notification channels, app links, OAuth redirects, providers, FCM registration phải cấu hình lại.
- Backend có thể thấy client mới nhưng offline operations cũ còn nằm trong app cũ.
- Store record và signing/update history của app cũ không tự gắn sang package mới.

Nếu tổ chức **chủ ý** đổi danh tính ứng dụng, đó là **dự án chuyển đổi sản phẩm/dữ liệu**, không phải bản sửa versionCode. Phải có kế hoạch di chuyển/đồng bộ với đồng ý, quyền riêng tư và khả năng khôi phục phù hợp.

## 4. Google Play: đối chiếu package name với hồ sơ ứng dụng

### 4.1. Hồ sơ Play là điểm neo độc lập

Google Play Console có bản ghi một ứng dụng với **package name** cụ thể. Khi đưa AAB/APK tới đúng app record, package identity trong artifact phải phù hợp. App title, developer display name, icon hay store listing text không thay package name.

Không tạo một app record mới chỉ để vượt lỗi **package mismatch** khi mục tiêu là update ứng dụng production hiện có. Một package record mới có thể đại diện **ứng dụng khác** và không kế thừa installs/data/distribution lịch sử.

### 4.2. Các phạm vi cần kiểm

| Đối tượng | Giá trị synthetic | Câu hỏi |
| --- | --- | --- |
| Release intent | `android-prod-2.6.1` | Có quyền phát hành vào production không? |
| CI selected task | `:app:bundleProductionRelease` | Task/variant có đúng? |
| Resolved `applicationId` | `com.example.fieldinspection` | Có suffix/flavor nào đổi? |
| Final AAB manifest | `com.example.fieldinspection` | Đọc từ AAB, không từ filename |
| Play selected record | `play-prod-FI` | Record package name có khớp không? |
| Artifact upload identity | Upload certificate reference | Có đúng upload signing policy không? |
| Play distribution identity | App signing certificate lineage | Có đúng bản app đã phát hành không? |

**App-signing key** và **upload key** có thể là hai chứng chỉ khác nhau trong Google Play App Signing. **Không** chỉ so upload cert fingerprint với cert mà thiết bị thấy từ APK Play-delivered rồi kết luận sai app. So mỗi chứng chỉ theo **đúng vai trò và hồ sơ Play**.

### 4.3. Upload key và app-signing key

- **Upload key:** thường dùng để ký Android App Bundle được gửi tới Play, cho phép Play xác thực người upload.
- **App-signing key:** được Google Play sử dụng để ký các APK phân phối tới thiết bị trong cơ chế Play App Signing; có lifecycle/upgrade/rotation theo chính sách.
- **Package name:** danh tính app, độc lập với việc chứng chỉ upload/app-signing được quản bởi những bên nào.

Một error upload-key mismatch cần điều tra **certificate/signer** và quy trình reset/rotation theo Play, không “sửa” bằng cách đổi package ID hoặc tên hiển thị. Nếu app được phân phối ngoài Play, update-signature rules và signing certificates phải kiểm theo **kênh phân phối đó**, không áp assumptions của Play App Signing.

### 4.4. Internal, closed và production tracks

Các tracks cùng tham chiếu **app record/package identity**, không phải mỗi track là package riêng. Một `stagingRelease` có `.staging` suffix không được upload như bản update vào app record production. Nếu muốn thử staging app trên Play, phải quản một **app record riêng** và đáp ứng chính sách của kênh.

Với tester cần thử R2 cùng package production, phải kiểm **track eligibility, signing, versionCode/update ordering và dữ liệu cũ**; đừng cho bản có schema không tương thích tự đi tới cohort đang cài bản khác.

### 4.5. API publishing và nhầm hồ sơ

Một CI bot có thể có quyền đối với nhiều ứng dụng. Nếu job chọn sai `packageName` trong publishing API, dù AAB đúng về cấu hình, upload có thể bị từ chối hoặc phát đến record khác nếu bạn đã build cho record đó. Cần check **hai hướng**:

1. Selected Play app record package === release manifest expected package.
2. Signed AAB actual package === same expected package.

Không để pipeline lấy expected identity từ **chính tham số upload chưa được phê duyệt** rồi tuyên bố cả hai khớp.

## 5. Android: build variants, applicationIdSuffix và kiểm artifact thật

### 5.1. Một cấu hình Gradle có thể sinh nhiều app identities

~~~kotlin
// app/build.gradle.kts — simplified example, not a full build script.
android {
    namespace = "com.example.fieldinspection.android"

    defaultConfig {
        applicationId = "com.example.fieldinspection"
        versionCode = 560021
        versionName = "2.6.1"
    }

    flavorDimensions += "environment"
    productFlavors {
        create("production") {
            dimension = "environment"
        }
        create("staging") {
            dimension = "environment"
            applicationIdSuffix = ".staging"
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
~~~

Trong cấu hình minh họa:

| Variant | Expected applicationId | Mục đích |
| --- | --- | --- |
| `productionRelease` | `com.example.fieldinspection` | Upload vào Play production record |
| `productionDebug` | `com.example.fieldinspection.debug` | Debug tách biệt |
| `stagingRelease` | `com.example.fieldinspection.staging` | Phân phối staging riêng |
| `stagingDebug` | `com.example.fieldinspection.staging.debug` | Debug staging |

Đây là **quy tắc ghép suffix của ví dụ**, không áp dụng nếu project dùng thêm overrides/convention plugins/AGP Variant API. Phải đọc **resolved variant** và final binary. `applicationIdSuffix` không phải cơ chế bảo vệ secrets; từng biến thể vẫn cần backend, credentials, signing và push config đúng.

### 5.2. namespace và package của Activity không đổi app record

Ví dụ mã Kotlin:

~~~kotlin
package com.example.fieldinspection.android

import android.app.Activity
import android.os.Bundle

class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
    }
}
~~~

Class nằm trong package `com.example.fieldinspection.android` không có nghĩa Play record phải đăng ký đúng chuỗi đó. **Gradle applicationId mới là điểm kiểm identity**, còn Activity/component names được resolve theo manifest/namespace/code. Khi refactor namespace, kiểm manifest class references, `android:authorities`, deep link intents và any reflection.

### 5.3. Kiểm manifest đã merge

Một library có thể khai báo ContentProvider/service/receiver; `manifest merger` tạo final manifest từ app, flavors, build types và thư viện. Giá trị như provider authority có thể dùng `${applicationId}` placeholder:

~~~xml
<provider
    android:name=".files.AppFileProvider"
    android:authorities="${applicationId}.files"
    android:exported="false"
    android:grantUriPermissions="true" />
~~~

Trong source XML, literal `${applicationId}` là **manifest placeholder được Gradle resolve**, không phải biểu thức phải điền tay trong runtime. Dự án thật còn cần khai báo `androidx.core.content.FileProvider` hoặc provider class phù hợp, `meta-data`/paths và URI permission policy. **Không copy đoạn XML thiếu các trường bắt buộc như một cấu hình production hoàn chỉnh.**

Nếu staging có package `com.example.fieldinspection.staging`, expected authority sau resolve là `com.example.fieldinspection.staging.files`. Nếu code hardcode `com.example.fieldinspection.files`, hai apps có thể xung đột authority hoặc không chia sẻ file đúng cách. **Đối chiếu component-specific identities sau merge**, không chỉ package name chính.

### 5.4. Kiểm AAB và APK bằng công cụ phù hợp

Ví dụ sử dụng **bundletool** cho Android App Bundle:

~~~bash
# Illustrative inspection only: requires a real AAB and bundletool.
bundletool dump manifest \
  --bundle=app-production-release.aab \
  --xpath=/manifest/@package
~~~

Ví dụ dùng Android SDK `aapt` cho APK:

~~~bash
# Illustrative inspection only: requires a real APK and aapt.
aapt dump badging app-production-release.apk
~~~

Đọc các trường `package: name='...'`, `versionCode`, `versionName` khi có trong output tương ứng; tool versions có thể khác chi tiết hiển thị. **bundletool dùng với AAB**, còn `apksigner verify --print-certs` dùng với **APK**, không giả ký/kiểm APK và AAB bằng cùng một lệnh:

~~~bash
# APK certificate check, not an AAB signing command.
apksigner verify --print-certs app-production-release.apk

# AAB is a JAR-like signed bundle; inspect as appropriate.
jarsigner -verify -verbose -certs app-production-release.aab
~~~

Khi có Google Play App Signing, **chứng chỉ upload AAB** có thể không phải **chứng chỉ APK do Play ký để cài trên máy**. So certificate fingerprints với **đúng mục trên Play Console** (upload certificate hoặc app-signing certificate), không coi khác nhau là lỗi nếu mô hình ký vốn dự kiến khác.

### 5.5. Những gì artifact inspection phải ghi

~~~text
artifact_type = AAB | APK
file_sha256 = measured from exact file
resolved_applicationId = from packaged manifest
versionName = from packaged manifest
versionCode = from packaged manifest
build_variant = productionRelease (validated separately)
minSdk / targetSdk = final metadata
signer_fingerprint = role-labelled upload or app signer
CI_source_sha = verified build provenance
expected_Play_record = approved independent mapping
~~~

Nếu muốn kiểm **APK được Play sinh và phân phối**, dùng phương pháp phù hợp để lấy/test **Play-delivered APKs** hoặc một artifact/provenance có thể xác nhận theo quy trình của cửa hàng; không lấy chữ ký upload AAB làm bằng chứng duy nhất cho thiết bị.

### 5.6. Runtime package name giúp chẩn đoán

Android có thể đọc `context.packageName`:

~~~kotlin
fun installedIdentity(context: android.content.Context): String =
    context.packageName
~~~

Đây là identity của **ứng dụng đã cài** và hữu ích khi QA kiểm app có nhãn/icon giống nhau. Tuy nhiên một ứng dụng bị sửa hoặc môi trường instrumentation có thể trả metadata do chính binary cung cấp; backend **không dùng giá trị client báo để cấp quyền dữ liệu**.

### 5.7. Không sửa AAB/APK sau khi đã ký và QA

Nếu AAB sai package, quy trình đúng là **sửa Gradle/config/selected variant → rebuild → ký → inspect → retest → upload**. Đừng chỉnh ZIP/manifest bytes thủ công sau khi QA vì có thể làm sai chữ ký, checksum và provenance. Rebuild dù cùng source commit cũng có thể tạo artifact khác; cần artifact identity mới và kiểm delta.

## 6. Android: Firebase, push, App Links và OAuth theo applicationId

### 6.1. Firebase Android application registration

Firebase project có thể đăng ký **Android app** với package name cụ thể, kèm cấu hình SDK và có thể có fingerprints cho một số tính năng. Một `google-services.json` có thể chứa các client definitions, nhưng plugin **phải chọn đúng client** cho variant đang build. Production package khác staging package, do đó **không** mặc định một config staging áp cho production.

Lưu ý: package name **không phải thông tin bí mật**, nhưng config/service credentials vẫn cần được quản theo đúng quyền/secret policy. Với Firebase Authentication, App Check, Dynamic Links (nếu còn dùng theo support lifecycle), OAuth hoặc FCM, các bước đăng ký phụ thuộc SDK và sản phẩm; không được giả chỉ copy file cấu hình là xong.

### 6.2. Ma trận dịch vụ Android

| Dịch vụ | Gắn với identity nào? | Điều phải xác minh |
| --- | --- | --- |
| Firebase Android app | Android package name | Chọn đúng Firebase client/project của variant |
| FCM | Firebase project/app registration + device token | Token thuộc app/project đúng, backend routing đúng |
| Google Sign-In/OAuth | Package + certificate fingerprints / OAuth client settings theo provider | Release signer, redirect và scopes đúng |
| Android App Links | Package + signing certificate SHA-256 và verified domain association | `assetlinks.json` gắn đúng package/signer |
| FileProvider | Unique provider authority, thường ghép applicationId | Không collision; URI permissions đúng |
| ContentProvider | Authority trong manifest cuối | Không hardcode prod authority ở staging |
| In-app billing | Store app/product association | Đúng Play app record; purchase verification ở backend |
| App Check/attestation | App identity/signing/project registration theo provider | Thực hiện server validation, không tin header version |

**Không** suy “Firebase token vẫn hoạt động nên Play identity đúng”; backend/FCM có thể trỏ project khác. Cần đối chiếu từng hệ thống độc lập với approved release intent.

### 6.3. App Links và fingerprint ký

Android App Links dùng association data trên domain (thường qua Digital Asset Links), có thể chứa:

~~~json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldinspection",
      "sha256_cert_fingerprints": [
        "SYNTHETIC-CERT-FINGERPRINT-REPLACE-FROM-REAL-PLAY-SIGNING"
      ]
    }
  }
]
~~~

**Đây là cấu trúc minh họa**: fingerprint placeholder không hợp lệ để deploy; phải lấy fingerprint thực từ **app-signing certificate được dùng trên thiết bị**, không vô điều kiện lấy upload certificate. Test cả debug/staging nếu các app đó cũng được domain association; không đưa fingerprints staging vào production nếu không có chủ đích.

### 6.4. OAuth callbacks thường lộ lỗi identity

Nhà cung cấp OAuth có thể gắn Android client identity với **package name + certificate SHA fingerprint** hoặc redirect URI theo cấu hình cụ thể. Khi applicationId/staging/signing đổi:

1. Kiểm đúng OAuth client registration.
2. Kiểm redirect URI/deep link handler/scheme/host.
3. Kiểm state, nonce, PKCE và session ownership (tùy protocol).
4. Kiểm không dùng client credentials production trong debug build tùy tiện.
5. Test auth callback sau browser/OS process recovery.

**Không** tắt kiểm signature, redirect validation hoặc PKCE chỉ để login chạy khi identity sai. Fix bằng đăng ký đúng app client và secure flow.

### 6.5. In-app purchases và billing identity

Store products/subscriptions và xác thực giao dịch gắn với **store app/product identifiers**, không chỉ display name. Một staging applicationId không tự có quyền dùng production product list hoặc entitlement. Backend phải validate purchase/signed transaction theo protocol đúng nền tảng và product ownership; không cho app gửi một package string để “chứng minh” quyền mua hàng.

### 6.6. Nguyên tắc tách môi trường

~~~text
PRODUCTION:
  Android ID: com.example.fieldinspection
  Play record: play-prod-FI
  Firebase: FCM-prod-project
  Backend: api.production.example
  App Links: app.example.test

STAGING:
  Android ID: com.example.fieldinspection.staging
  Play record: play-test-FI (if registered)
  Firebase: FCM-stage-project
  Backend: api.staging.example
  App Links: staging.app.example.test
~~~

Chỉ một điểm lệch cũng phải được giải thích và test nếu có chủ đích (ví dụ staging truy cập một endpoint mock chung). Không kết luận “environment=production” chỉ từ tên build task khi **binary thực** vẫn chứa ID staging.

## 7. iOS: bundle identifier, App ID và hồ sơ Apple Developer

### 7.1. PRODUCT_BUNDLE_IDENTIFIER tới CFBundleIdentifier

Trong Xcode, `PRODUCT_BUNDLE_IDENTIFIER` là build setting phổ biến để xác định **Bundle ID**, và final app `Info.plist` chứa `CFBundleIdentifier`. Một project có thể dùng generated Info.plist, các `.xcconfig` files hoặc overrides theo configuration/target.

~~~text
Xcode scheme: FieldInspection-Production
Xcode configuration: Release-Production
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldinspection

Resolved archived app Info.plist:
CFBundleIdentifier = com.example.fieldinspection

Apple Developer registered Bundle ID:
com.example.fieldinspection

App Store Connect selected app record:
Bundle ID = com.example.fieldinspection
~~~

Nếu một hàng khác, phải tìm lý do, không chỉ đổi tên `.ipa`. **Display Name, Product Name, Swift module name, scheme và Bundle ID** có quan hệ trong cấu hình nhưng không thay thế nhau.

### 7.2. App ID có prefix + Bundle ID

Trong hệ thống Apple Developer, **App ID** kết hợp **App ID prefix** và identifier của app; trong các cấu hình hiện đại prefix thường tương ứng Team ID, nhưng **không nên hardcode giả định cho mọi hồ sơ/legacy account**. Ví dụ:

~~~text
Apple Team ID (synthetic): TEAMFIA123
Bundle ID: com.example.fieldinspection
Application identifier entitlement (illustrative):
  TEAMFIA123.com.example.fieldinspection
~~~

Giá trị entitlement phải so theo **App ID prefix và hồ sơ được Apple thực sự cấp**, không dựng bằng cách nối chuỗi rồi coi là thật. Team có thể quản nhiều Bundle IDs/capabilities/profiles; chọn đúng Team chưa đủ nếu chọn sai App ID.

### 7.3. Explicit và wildcard App IDs

Apple có khái niệm **explicit** và **wildcard App IDs** trong một số ngữ cảnh phát triển/ký, nhưng nhiều capabilities và store workflows cần **explicit Bundle ID/App ID**. Đừng sử dụng wildcard như cách bỏ qua việc đăng ký đúng App ID production, đặc biệt với push notifications, App Groups, Associated Domains, in-app purchases và các dịch vụ có ràng buộc cụ thể.

Quy trình: ghi rõ registered Bundle ID đã được chọn, capabilities được bật và provisioning profile phù hợp. Nếu ký tự động bằng Xcode, vẫn phải **kiểm artifact và Apple Developer resources thực** sau archive/export.

### 7.4. Team ID, certificate và provisioning profile là ba thứ khác

| Thành phần | Vai trò chính | Không chứng minh điều gì? |
| --- | --- | --- |
| Team ID | Định danh Apple Developer team | Không tự xác nhận Bundle ID/capabilities |
| App ID / Bundle ID | Danh tính app và capabilities registration | Không tự xác nhận signing cert được phép |
| Distribution certificate | Tham gia ký bản phân phối theo workflow | Không tự xác nhận App Store record đúng |
| Provisioning profile | Liên kết App ID, entitlement, certificate/device/distribution constraints theo loại profile | Không thể dùng cho bundle khác tùy ý |
| App Store Connect app record | Bản ghi store gắn với Bundle ID | Không tự xác nhận archive vừa build đúng |

Một **provisioning profile** có loại dùng development/ad hoc/App Store/enterprise theo điều kiện Apple, với profile metadata tương ứng; không dùng development profile để suy đã cấu hình App Store distribution. Một số workflow store có bước Apple xử lý lại chữ ký; lấy bằng chứng từ **đúng giai đoạn** và đừng cho rằng embedded profile/certificate ở thiết bị sau store luôn giống archive upload.

### 7.5. Tại sao đổi Bundle ID không phải đổi phiên bản?

Khi `CFBundleIdentifier` thay từ `com.example.fieldinspection` sang `com.example.fieldinspection.staging`, iOS có thể xem đó là **một ứng dụng khác**, với container, Keychain access group và entitlement routes tùy cấu hình; App Store Connect cũng cần bản ghi phù hợp. Một bản build version cao hơn vẫn **không tự nâng bản app production** nếu Bundle ID khác.

Nếu muốn tách staging/prod để cài song song, đây là **điều mong muốn**. Nhưng nếu muốn **update khách production**, ID phải giữ đúng và dữ liệu/schema cũng cần tương thích.

## 8. iOS: đối chiếu provisioning profile, signing và entitlements

### 8.1. Tại sao chỉ kiểm CFBundleIdentifier là chưa đủ?

Một archive có `CFBundleIdentifier=com.example.fieldinspection` nhưng được ký bằng một **team/profile không sở hữu App ID hoặc capability tương ứng** có thể không export, không cài/được store chấp nhận hoặc không dùng được dịch vụ như APNs/Associated Domains. Ngược lại signing thành công trong development **không** bảo đảm quy trình App Store distribution đã đúng.

Các lớp cần kiểm độc lập:

~~~mermaid
flowchart TD
    X["Xcode scheme + target + configuration"] --> B["Resolved CFBundleIdentifier"]
    X --> S["Signing configuration"]
    S --> CERT["Actual signing certificate / Team"]
    S --> PROFILE["Provisioning profile or managed signing"]
    PROFILE --> APPID["Registered App ID + capabilities"]
    B --> MATCH{"Matches selected ASC Bundle ID?"}
    CERT --> MATCH
    APPID --> MATCH
    MATCH -->|No| STOP["Reject / correct signing and identity"]
    MATCH -->|Yes| ENT["Inspect final code-sign entitlements"]
    ENT --> QA["Install + push/links/keychain + store checks"]
~~~

Với automatic signing, Xcode có thể quản/tạo certificate và profile. **Điều đó không loại bỏ trách nhiệm xác minh** giá trị trong final archive và app record.

### 8.2. Những entitlement cần đối chiếu

| Entitlement/capability | Liên quan tới | Cách kiểm |
| --- | --- | --- |
| `application-identifier` | App ID prefix + Bundle ID | Khớp App ID đã được Apple cấp |
| `com.apple.developer.team-identifier` | Team của bản đã ký | Khớp distribution owner dự kiến |
| `keychain-access-groups` | Keychain identity và nhóm truy cập | Không trỏ vào nhóm staging ngoài ý định |
| `com.apple.security.application-groups` | App Groups chia sẻ giữa host/extensions | Nhóm được enable trong đúng profile/capabilities |
| `com.apple.developer.associated-domains` | Universal Links/credentials | Domains đúng production |
| `aps-environment` | APNs push environment | Đúng distribution/authorization path |
| Các entitlement đặc thù | iCloud/Sign in with Apple, v.v. | Phù hợp feature và developer registration |

Không phải app nào cũng cần các entitlement trên; **thiếu entitlement của feature đang dùng** khác **đã cố tình không bật feature**. Keychain access group và App Group có **chức năng khác nhau**; tên prefix gần giống không có nghĩa chúng hoán đổi được.

### 8.3. application-identifier entitlement không phải Info.plist

Ví dụ minh họa:

~~~text
Final Info.plist:
  CFBundleIdentifier = com.example.fieldinspection

Code-sign entitlement:
  application-identifier =
    TEAMFIA123.com.example.fieldinspection

Developer App ID (illustrative):
  App ID prefix = TEAMFIA123
  Bundle ID = com.example.fieldinspection

ASC app record:
  Bundle ID = com.example.fieldinspection
~~~

**Cần kiểm App ID prefix thật**: lịch sử tài khoản/cấu hình có thể khác Team ID, vì vậy không chứng minh entitlement hợp lệ chỉ bằng cách nối Team ID + Bundle ID trên giấy. Bundle ID phải khớp chính xác; app ID entitlement không được trỏ sang `.staging` nếu phát production.

### 8.4. Đọc Xcode build settings

Với workspace/scheme thật trên máy macOS có Xcode:

~~~bash
# Illustrative inspection. Replace workspace and scheme as needed.
xcodebuild -showBuildSettings \
  -workspace FieldInspection.xcworkspace \
  -scheme FieldInspection-Production \
  -configuration Release
~~~

Trong output cần tìm `PRODUCT_BUNDLE_IDENTIFIER`, `DEVELOPMENT_TEAM`, `CODE_SIGN_STYLE`, `CODE_SIGN_IDENTITY`, `PROVISIONING_PROFILE_SPECIFIER` khi có, cùng các build settings của **từng target**. Lệnh này chỉ cho thấy **dự kiến ở bước build**, chưa chứng minh archive cuối đúng.

### 8.5. Kiểm archived app/IPA

Một archive Xcode thường có app tại cấu trúc tương tự:

~~~text
FieldInspection.xcarchive/
  Products/Applications/FieldInspection.app/
    Info.plist
    PlugIns/InspectionWidget.appex/
      Info.plist
    embedded.mobileprovision (when present)
~~~

Đường dẫn chính xác phụ thuộc project/export và loại distribution. Đối với IPA, có thể mở container để inspect `Payload/<AppName>.app/Info.plist` (không chỉnh sửa bytes sau ký).

Ví dụ các lệnh **chỉ đọc** trên macOS:

~~~bash
# Paths are placeholders: use actual archive/app paths.
plutil -p \
  "FieldInspection.xcarchive/Products/Applications/FieldInspection.app/Info.plist"

codesign -dv --verbose=4 \
  "FieldInspection.xcarchive/Products/Applications/FieldInspection.app"

codesign -d --entitlements :- \
  "FieldInspection.xcarchive/Products/Applications/FieldInspection.app"
~~~

`codesign` có syntax/diagnostics khác giữa toolchains; chọn lệnh đọc entitlement theo phiên bản macOS/Xcode thực. **Không** xuất full provisioning profile, cert/private key hoặc log có secrets vào public CI logs; entitlements và identifiers có thể được trích/so theo allowlist trong evidence hạn chế.

### 8.6. Kiểm provisioning profile khi có

Nếu archive/export có `embedded.mobileprovision`, có thể inspect metadata bằng công cụ `security cms` phù hợp:

~~~bash
# Illustrative, macOS, for a profile present at this path.
security cms -D \
  -i "FieldInspection.app/embedded.mobileprovision"
~~~

Tìm đúng **App ID/prefix, Team, allowed entitlements, distribution method, expiry/certificates** theo profile type. Không giả mọi store-delivered app đều giữ embedded profile giống local archive, hoặc mọi automatic signing flow xuất cùng một đường dẫn. **Khi profile không được nhúng ở giai đoạn đang inspect**, dùng records của developer account/CI signing và artifact entitlements phù hợp, không đánh dấu thất bại chỉ vì thiếu một file không bắt buộc trong tình huống đó.

### 8.7. Ký tự động và ký thủ công

| Kiểu | Điều cần kiểm | Sai lầm thường gặp |
| --- | --- | --- |
| Automatic signing | Team được chọn, App ID/capabilities Xcode tạo/sử dụng, archive final | Tưởng “Automatically manage signing” bảo đảm ASC app record đúng |
| Manual signing | Certificate/provisioning profile/Bundle ID/entitlements được chỉ rõ | Chọn nhầm staging distribution profile |
| CI managed signing | Secrets quyền hạn tối thiểu, provenance, profile lifecycle | PR không tin cậy có quyền production signing |
| Store processing | Store acceptance, app record, signing state | Nhầm upload state với bản đã được phát hành |

Một lỗi signing có thể xuất hiện trước upload; lỗi hồ sơ ASC record mismatch có thể xuất hiện sau khi build/archive thành công. **Không trộn lỗi** khi chẩn đoán.

## 9. iOS: đối chiếu App Store Connect với Developer Bundle ID

### 9.1. Ba lớp đăng ký riêng

1. **Apple Developer resource:** registered Bundle ID và capabilities tương ứng trong team.
2. **Xcode signing/provisioning:** build/config dùng App ID, team và entitlements phù hợp.
3. **App Store Connect app record:** app được chọn có Bundle ID đúng.

Một team quản hai apps production/staging có thể có hai registered Bundle IDs. Việc signed archive dùng team đúng **chưa** chứng minh nó là production app record; phải so **chính xác Bundle ID**.

### 9.2. Selected app record là nguồn độc lập

Hồ sơ App Store Connect (ASC) chứa Bundle ID được gắn khi tạo app, cùng metadata như SKU, app name, platform, version submissions. Trong một bản cập nhật bình thường, Bundle ID là danh tính ổn định; đừng coi SKU hoặc app name là khóa nhận diện cài đặt. Có những ràng buộc chỉnh sửa sau khi tạo/phát hành app, nên việc đổi Bundle ID không phải thao tác sửa một ô tùy ý.

CI cần lấy hoặc nhận **expected ASC Bundle ID từ release intent đã phê duyệt**, không tự chọn record bằng cách tìm tên hiển thị gần giống.

### 9.3. Mẫu bảng đối chiếu iOS

| Điểm kiểm | Expected production | Actual staging (lỗi giả định) | Kết luận |
| --- | --- | --- | --- |
| ASC selected app | `asc-prod-FI` | `asc-prod-FI` | Record đúng |
| ASC Bundle ID | `com.example.fieldinspection` | `com.example.fieldinspection` | Đúng |
| Xcode resolved target | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | **FAIL** |
| Archived CFBundleIdentifier | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | **FAIL** |
| Code-sign App ID | Production App ID | Staging App ID | **FAIL** |
| Embedded extension IDs | Production prefixes | Staging prefixes | **Review/FAIL** |
| APNs/associated domains | Production config | Staging config | **FAIL** |

Đây là **tình huống giả định**, không phải kết quả kiểm store thật. Có thể build/archive thành công vì staging signing resources hợp lệ, nhưng **không phải artifact phù hợp production ASC app**.

### 9.4. Bundle ID thường có dạng reverse-DNS nhưng không là URL

`com.example.fieldinspection` có hình thức reverse-DNS, không phải domain để DNS tự chứng minh quyền sở hữu, cũng không phải OAuth redirect URI. App ID/Bundle ID phải được đăng ký/kiểm theo Apple Developer. Dùng một tên miền mà team quản có thể giúp quản trị naming, nhưng không thay developer account ownership.

### 9.5. App record thuộc team nào?

Một tổ chức có thể quản nhiều teams/accounts (ví dụ sản phẩm công ty mẹ/con). Cần kiểm **App Store Connect account/team**, Apple Developer Team, App ID prefix và signing cert/profile tương ứng. Nếu chuyển app giữa teams, hãy xem quy trình **app transfer** và các dịch vụ bị ảnh hưởng theo Apple, không sửa Team ID hoặc Bundle ID thủ công trong IPA rồi coi như đã chuyển.

### 9.6. App transfer không giống app clone

Chuyển quyền sở hữu một ứng dụng hiện có có thể có workflow, eligibility và hậu quả với Keychain, push, associated services, purchases theo policy Apple; lập kế hoạch và kiểm thiết bị sau transfer. **Tạo một app record mới với Bundle ID mới** thường là một ứng dụng khác, không tự nhận history/users của app cũ. Không hứa giữ toàn bộ data qua transfer mà không kiểm các nền tảng và app capabilities thực.

### 9.7. Store version/build number là kiểm tra bổ sung

Khi Bundle ID và Team đúng, còn phải kiểm `CFBundleShortVersionString`, `CFBundleVersion`, submission state và signing/entitlement policies. **Version number tăng không sửa Bundle ID mismatch**, và Bundle ID đúng không sửa build number đã dùng. Đây là các gates **riêng** trong release checklist.

## 10. iOS: host app, widgets, notification extensions và embedded bundles

### 10.1. Mỗi executable bundle có identity riêng

Ví dụ:

~~~text
Containing iOS app:
  com.example.fieldinspection

Widget extension:
  com.example.fieldinspection.widget

Notification service extension:
  com.example.fieldinspection.notification-service

Share extension:
  com.example.fieldinspection.share
~~~

Các strings chỉ là tên đề xuất; Xcode/Apple có requirements cụ thể cho extension identifiers và relationship với containing app. **Không** cho mọi extension cùng `CFBundleIdentifier` với host, cũng không coi một extension là app store record độc lập chỉ vì nó có Bundle ID riêng.

### 10.2. Kiểm quan hệ host và extension

| Kiểm | Vì sao quan trọng |
| --- | --- |
| Embedded extension Bundle ID đúng prefix/relationship | Tránh extension belongs to wrong host/config |
| Extension signed với Team/App ID phù hợp | Không phát triển extension từ tài khoản khác ngoài chính sách |
| App Group entitlement đồng nhất khi cần shared data | Host/widget thấy đúng container có quyền |
| Keychain access group phù hợp khi cần chia sẻ credential | Không rò token giữa staging/prod |
| `aps-environment`/notification capability | Push extension được cấu hình cùng hướng phù hợp |
| Bundle/build metadata thỏa validation rules | Không bị store reject do embedded target mismatch |
| Extension deployment target/frameworks | Chạy được trên OS mục tiêu |

**Không** suy rằng Team ID giống là đủ. Hai extensions dùng App Group production trong staging có thể truy cập dữ liệu không đúng môi trường nếu group/migration/permissions được cấu hình thiếu phân tách.

### 10.3. Ví dụ project build settings

~~~text
Target FieldInspection:
  PRODUCT_BUNDLE_IDENTIFIER =
    com.example.fieldinspection

Target InspectionWidget:
  PRODUCT_BUNDLE_IDENTIFIER =
    com.example.fieldinspection.widget

Target NotificationService:
  PRODUCT_BUNDLE_IDENTIFIER =
    com.example.fieldinspection.notification-service

All targets:
  correct approved team/profile/entitlements,
  release configuration and supported iOS versions
~~~

**Đừng chỉ kiểm main target** rồi gán PASS cho IPA. Xcode có thể dùng `Release-Staging` cho widget trong khi host dùng `Release-Production` nếu project settings sai; phải inspect **archived PlugIns/*.appex/Info.plist và entitlements**.

### 10.4. App Groups khác Bundle IDs

`group.com.example.fieldinspection` (minh họa) là **App Group identifier**, không phải Bundle ID chính. Host và extension có thể được cấp cùng App Group để chia sẻ dữ liệu theo policy, nhưng staging nên có group riêng nếu cần cô lập. Việc đổi Bundle ID/Team có thể ảnh hưởng khả năng truy cập container dữ liệu chia sẻ; cần migration/recovery tests.

### 10.5. Keychain access groups và logout

Keychain access groups thường được namespaced bằng App ID prefix và access-group value; không tạo tên bằng suy đoán. Khi ứng dụng đổi Bundle ID hoặc Team, việc mở lại Keychain items cũ không mặc nhiên được bảo đảm. Auth SDK hoặc extension có thể giữ reference cũ; kiểm **mở app sau nâng/transfer, refresh/logout, biometric/locked-state** và không sao chép credentials sang plaintext để workaround.

### 10.6. Widget và notification service có thể bị bỏ quên khi đổi môi trường

Một lỗi thường gặp: app chính staging đã có `.staging` suffix, còn notification extension vẫn dùng production bundle và App Group. Archive có thể lỗi signing hoặc production notification data chảy vào container sai. Cần **mapping per-target** và CI assert tất cả embedded identities, không chỉ filter `CFBundleIdentifier` của `Bundle.main`.

### 10.7. Framework bundle identifiers không đồng nghĩa app record

Một embedded framework/resource bundle có thể có `CFBundleIdentifier` riêng, nhưng **không** đồng nghĩa là app cần một App Store Connect app record độc lập cho framework đó. Kiểm packaging/signing/licensing và tránh trộn framework ID với host app/extension IDs trong validator.

## 11. iOS: APNs, Universal Links, OAuth và capability ownership

### 11.1. APNs gắn với topic, entitlement và distribution

APNs thường dùng app topic liên quan tới **Bundle ID** cho push notifications, với entitlement/certificate/token-based provider credentials, environment và device token behavior theo distribution. Khi chuyển Bundle ID từ production sang staging:

- Cần registration/provisioning/entitlement tương ứng.
- Device token của app/environment không được coi hoán đổi tự động.
- Backend push provider cần chọn đúng topic/credentials/environment.
- Notification service extension/capabilities phải khớp.

**Không** lấy một device token staging và thử gửi với production topic rồi kết luận APNs bị lỗi hệ thống. Phân biệt **environment/topic/authentication mismatch** với app chưa cấp quyền nhận thông báo.

### 11.2. Universal Links phụ thuộc app association

Universal Links dùng domain association (ví dụ `apple-app-site-association`) gắn **App ID prefix + Bundle ID**, các paths/components và entitlement Associated Domains. Khi Bundle ID hoặc Team/App ID prefix thay, association file và entitlement phải được review.

Ví dụ nội dung sơ lược:

~~~json
{
  "applinks": {
    "details": [
      {
        "appID": "TEAMFIA123.com.example.fieldinspection",
        "paths": ["/inspections/*"]
      }
    ]
  }
}
~~~

Đây là **mô hình biểu diễn cú pháp một kiểu association file**; phiên bản cấu trúc `apps/details/components`, domain hosting, caching và OS support phải được kiểm theo tài liệu Apple tại thời điểm triển khai. `TEAMFIA123` là synthetic prefix, **không phải giá trị thật để deploy**. Không suy domain association đúng chỉ vì browser có thể mở URL.

### 11.3. OAuth redirect và Bundle ID

Các nhà cung cấp login có thể dùng custom URL scheme, Universal Link redirect hoặc cơ chế SDK-specific gắn Bundle ID/Team/Keychain. Khi đổi Bundle ID/scheme phải:

1. Kiểm client registration và redirect URI allowlist của nhà cung cấp.
2. Kiểm `CFBundleURLTypes`, Associated Domains và auth callback handler trên actual target.
3. Kiểm `state`, nonce/PKCE và auth-session ownership theo protocol.
4. Kiểm Keychain groups, refresh token migration hoặc re-login UX phù hợp.
5. Thử app cold start/scene restoration và account switch.

Không tắt redirect matching để “bỏ qua lỗi Bundle ID”. Nếu login SDK nhận callback cho staging vào production, có thể phát sinh **cross-environment session confusion**.

### 11.4. Sign in with Apple và iCloud capabilities

Một tính năng sử dụng Sign in with Apple, iCloud containers hoặc App Groups có resource identifiers/capabilities gắn với Apple Developer Team/App ID. Chuyển Bundle ID hoặc app transfer cần xem migration/association requirements theo feature. **Không** giả rằng mọi capability tự theo app chỉ vì app name giống nhau.

### 11.5. Bảng dịch vụ iOS

| Dịch vụ | Cần đối chiếu | Negative test |
| --- | --- | --- |
| APNs | Bundle/topic, `aps-environment`, provider auth | Gửi với topic staging bị deny/misroute, không nhận production push sai |
| Universal Links | Associated Domains entitlement + association `appID` | Domain staging không mở production app ngoài chủ đích |
| OAuth | Registered redirect/URL scheme, Bundle ID theo provider | Staging callback không authenticate production |
| App Groups | Registered group + host/extensions entitlements | Widget staging không mở production shared container |
| Keychain | App ID prefix/access groups + session lifecycle | Token production không hiện trong app staging |
| App Store purchases | ASC app/products + signed transaction validation | Receipt từ app khác không mở entitlement |
| Notifications extension | Bundle ID/provisioning/host embedding | Wrong embedded target không đạt release gate |

Những negative tests cần môi trường được phép và fixtures synthetic; không thử lấy receipt/credential hoặc dữ liệu người dùng ngoài phạm vi.

## 12. Bảng identity contract xuyên suốt build–signing–store

### 12.1. Dùng một hợp đồng bản phát hành độc lập

Mỗi release candidate cần một **release identity contract** do release intent/owner phê duyệt. Không lấy expected values từ **artifact vừa build** rồi so ngược với chính nó; cách làm đó sẽ gắn PASS cho cả một artifact staging bị đưa nhầm production.

~~~yaml
# Illustrative release intent; all IDs are synthetic.
release_id: fieldinspection-mobile-2.6.1-rc2
environment: production
source_sha: "SOURCE_SHA_FROM_PROTECTED_BUILD"

android:
  expected_application_id: com.example.fieldinspection
  selected_variant: productionRelease
  play_app_record: play-prod-FI
  expected_play_package: com.example.fieldinspection
  upload_cert_reference: "PLAY_UPLOAD_CERT_PROD"
  app_signing_cert_reference: "PLAY_APP_SIGNING_CERT_PROD"
  expected_firebase_project: FCM-prod-project
  expected_api_origin: https://api.production.example
  version_name: "2.6.1"
  version_code: 560021

ios:
  expected_bundle_id: com.example.fieldinspection
  selected_scheme: FieldInspection-Production
  selected_configuration: Release
  apple_developer_team_id: TEAMFIA123
  registered_app_id_reference: "EXPLICIT_APP_ID_PROD"
  asc_app_record: asc-prod-FI
  expected_asc_bundle_id: com.example.fieldinspection
  distribution_signing_reference: "IOS_DIST_PROD"
  required_entitlements:
    - "application-identifier"
    - "aps-environment"
    - "com.apple.developer.associated-domains"
  marketing_version: "2.6.1"
  build_number: "622"

artifact_hashes: "CALCULATE_FROM_FINAL_BUILDS"
gate_status: "NOT_TESTED"
~~~

Đây là **hồ sơ minh họa, không phải CI config dùng ngay**. App signing certificate và upload certificate là các references **khác nhau** khi dùng Play App Signing. Trong iOS, các entitlements trong mẫu chỉ là **bề mặt kiểm theo tính năng giả định**, không phải tất cả apps đều buộc có.

### 12.2. Ma trận đối chiếu production/staging

| Kiểm | Android production | Android staging | iOS production | iOS staging |
| --- | --- | --- | --- | --- |
| Source config | `productionRelease` | `stagingRelease` | Production scheme | Staging scheme |
| App identity | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | `com.example.fieldinspection` | `com.example.fieldinspection.staging` |
| Developer registration | Play production package | Play staging record nếu dùng Play | Explicit production Bundle ID | Explicit staging Bundle ID |
| Store record | `play-prod-FI` | `play-test-FI` | `asc-prod-FI` | `asc-test-FI` |
| Signing | Production upload/app-signing records | Staging signing setup | Prod team/profile/cert | Staging team/profile/cert |
| Push | `FCM-prod-project` | `FCM-stage-project` | Production APNs/app topic | Staging APNs/app topic |
| Linked domain | `app.example.test` | `staging.app.example.test` | Production Associated Domains | Staging association |
| Backend | `api.production.example` | `api.staging.example` | Production API | Staging API |

Một tổ chức có thể cố ý dùng **chung một Apple Team ID** hoặc cùng network infrastructure cho cả staging/prod. Khi đó **Team giống nhau không là lỗi**, nhưng app IDs, scope, credentials, routing và data separation vẫn phải rõ. Bảng phải phản ánh kiến trúc được phê duyệt, không ép khác nhau mọi trường để “trông an toàn”.

### 12.3. Quy tắc so khớp

~~~text
Android:
  final AAB package
    == approved Android applicationId
    == selected Play app-record package

  AAB upload signer must match authorized Play upload role.
  Play-delivered app signer must match expected app-signing record.

iOS:
  final archive CFBundleIdentifier
    == approved production Bundle ID
    == registered Bundle ID in correct Developer team
    == selected App Store Connect Bundle ID

  signing entitlements / profile must authorize that App ID
  with required production capabilities and embedded targets.
~~~

Các phép so sánh signer/profile phải dựa vào **đúng giai đoạn/phân phối**, không đòi Android upload signer bằng Play app signer hay nhầm Apple code signing certificate với App ID.

### 12.4. “Đúng identity” vẫn chưa đủ để ship

Sau khi exact match, còn các gates:

- VersionCode/CFBundleVersion hợp lệ và không bị trùng ở store.
- Bản release có quyền ký chính xác, không lộ secrets.
- App có quyền/entitlement/feature flags phù hợp.
- QA đã chạy đúng artifact/hash.
- Không mất offline data khi cập nhật bản cũ.
- API/notification/deep links hoạt động với production credentials đúng.

Một manifest chỉ kiểm IDs mà không kiểm ký/binary/tracks/data có thể **ngăn nhầm app** nhưng chưa là **release readiness**.

## 13. CI/CD: kiểm danh tính trước build, sau build và trước publish

### 13.1. Ba tầng xác minh

~~~mermaid
flowchart TD
    INPUT["Approved release intent"] --> PRE["Pre-build: exact IDs and signing plan"]
    PRE --> BUILD["Build selected Android/iOS targets"]
    BUILD --> POST["Post-build: inspect signed artifacts"]
    POST --> VERIFY["Compare artifact to independent store records"]
    VERIFY --> GATE{"All required fields + tests pass?"}
    GATE -->|No| FAIL["Stop, no upload"]
    GATE -->|Yes| PUB["Upload correct artifact to correct app record"]
    PUB --> STORE["Record authoritative store acceptance/state"]
~~~

**Pre-build** có thể phát hiện operator chọn nhầm variant; **post-build** bắt config overridden hoặc stale artifacts; **pre-publish** xác minh record đích đúng và có quyền. Ba lần kiểm không dư thừa vì **source config, artifact và store account độc lập**.

### 13.2. Pre-build gate

~~~text
assert(release.intent == "production")
assert(request.approvedSourceSha == checkoutSourceSha)
assert(android.selectedVariant == "productionRelease")
assert(ios.selectedScheme == "FieldInspection-Production")
assert(android.expectedApplicationId == approvedPlayPackageName)
assert(ios.expectedBundleId == approvedAscBundleId)
assert(signingCredentialsScope == productionDistributionOnly)
assert(releaseBuildIsFromProtectedWorkflow)
~~~

Đây là **pseudocode**, không phải script thực thi. Đừng cho untrusted pull request tự chọn `release.intent=production` rồi được production signing token. Cần protected environments, least-privilege service credentials và approval policy.

### 13.3. Post-build gate cho Android

Các assertions:

~~~text
actualAabPackage == approvedPlayPackage
actualVariant == productionRelease
actualVersionCode == approvedReleaseCode
actualVersionName == approvedMarketingVersion
actualUploadSigner == approvedPlayUploadSigner
actualManifestAuthorities do not contain staging identities
actualReleaseEndpoints == approvedProductionEndpoints
artifactSha256 recorded and signed/reviewed
~~~

`actualVariant` không nhất thiết nằm như một field chuẩn trong AAB; phải chứng minh bằng **provenance build task + artifact metadata**. Không khẳng định một manifest dump cho phép đọc mọi endpoint hardcoded trong app; production configuration phải kiểm qua source/build constants/runtime integration và binary audit khi cần.

### 13.4. Post-build gate cho iOS

~~~text
archivedMainCFBundleIdentifier == approvedAscBundleId
actualCodeSignTeamAndAppIdPrefix == expectedDeveloperRegistration
requiredEntitlements match approved capabilities
archivedExtensions each match approved identity map
no staging App Group/Associated Domains/URL schemes in production
marketingVersion and buildNumber match release plan
archive/IPA hash and signing provenance recorded
~~~

Một entitlement có thể absent nếu feature không dùng; policy phải mô tả **required/forbidden/optional entitlements** chứ không chỉ “có càng nhiều càng tốt”. Excess permissions/capabilities cũng đáng review.

### 13.5. Pre-publish gate cho cả hai nền tảng

1. Chọn store account và app record **bằng allowlist/approval**, không bằng tìm tên app.
2. Query store record identity/version/build state bằng quyền chỉ đọc hoặc connector được phép.
3. So Play package hoặc ASC Bundle ID với **independent release manifest**.
4. So uploaded artifact hash với QA-approved artifact (theo khả năng quy trình).
5. Kiểm certificate/provisioning/entitlement policy theo đúng kênh.
6. Chặn upload nếu dữ liệu identity ở bất cứ điểm nào không khớp hoặc không quan sát được.
7. Ghi store upload/build ID, processing state và track vào release dossier.

Nếu không có quyền/query store state, ghi **BLOCKED**, không tự coi “có lẽ đúng vì job trước đã chạy” là PASS.

### 13.6. Không dùng cùng một biến làm expected và actual

Một test sai:

~~~text
expected = readPackageFromAab(file)
actual = readPackageFromAab(file)
assert(expected == actual) // Always true; proves nothing.
~~~

Test đúng:

~~~text
expected = approvedReleaseManifest.android.expectedApplicationId
actual = inspectAabManifestPackage(file)
store = queryPlayAppRecord(selectedRecord).packageName

assert(actual == expected)
assert(store == expected)
~~~

Tương tự cho iOS, expected Bundle ID phải đến từ **registered/approved app record**, không chỉ `PRODUCT_BUNDLE_IDENTIFIER` của target đang được kiểm.

### 13.7. Không sinh artifact mới bằng cách “sửa cho khớp”

Nếu archive sai identifier:

- **Dừng.** Ghi failing field, build ID và source/config.
- Sửa Gradle/Xcode/publishing settings ở nguồn.
- Rebuild/reencrypt nếu cần theo hệ thống ký, tạo **artifact mới và hash mới**.
- Chạy lại post-build and integration QA liên quan.
- Chỉ upload artifact mới khi release owner xác nhận.

**Không** sửa tay `Info.plist` bên trong IPA hoặc patch AAB ZIP sau khi đã ký/QA rồi dùng kết quả cũ làm bằng chứng. Thay bytes có thể làm chữ ký không hợp lệ và phá provenance.

### 13.8. Tích hợp version/checksum registry

Release identity record nên bao gồm:

~~~text
release_id / source_sha / build_pipeline_id
approved_environment
platform and distribution channel
approved_app_identity
resolved_binary_identity
signing_role_and_certificate_reference
marketing_version / platform_build_identifier
artifact_type / artifact_sha256
store_account_app_record_reference
store_upload_or_build_record_id
test_evidence_ids / reviewer / approval_time
~~~

Các fields không chứa **private signing keys**, full provisioning secrets hay access tokens. Nếu có fingerprint/certificate metadata cần bảo vệ, kiểm quyền đọc, retention và audit. **Store processing** có thể thay artifact được phân phối; phải lưu provenance liên kết chứ không mặc nhiên byte-identical.

## 14. Tự động hóa kiểm nhận diện, không làm lộ credentials

### 14.1. Chọn công cụ theo loại artifact

| Artifact/nguồn | Công cụ/cách kiểm | Cần chú ý |
| --- | --- | --- |
| Android AAB | `bundletool dump manifest`, JAR signature tools phù hợp | Đọc package và upload signer theo vai trò |
| Android APK | `aapt dump badging`, `apksigner verify` | Không dùng APK cert thay Play upload cert |
| Android merged manifest | AGP artifact/manifest report | Có thể khác AAB cuối nếu task/variant sai |
| iOS Xcode settings | `xcodebuild -showBuildSettings` | Chỉ trước/đang build |
| iOS archived Info.plist | `plutil`, plist parser | Đọc **sau** build |
| iOS code signature | `codesign` | Team/entitlements theo final .app/.appex |
| iOS provisioning profile | `security cms` khi profile hiện diện | Đừng giả mọi IPA đều có cùng profile |
| Store records | Play Console/Developer Publishing API, ASC/API | Cần quyền store tương ứng |

**Không chạy các lệnh trên tệp bài học**. Các snippets là hướng dẫn người học dùng khi có project/build thật, theo policies của tổ chức; worker không có quyền sử dụng store credentials hay chạy build trong nhiệm vụ viết tài liệu này.

### 14.2. CI release validator dạng pseudocode

~~~text
validateReleaseIdentity(intent, artifacts, storeRecords):
  require intent.approved and intent.sourceShaPinned
  require intent.environment == "production"

  android = inspectAndroidAab(artifacts.androidAab)
  ios = inspectIosArchive(artifacts.iosArchive)

  require android.packageName == intent.android.applicationId
  require android.packageName == storeRecords.play.packageName
  require android.uploadSigner == intent.android.uploadSignerReference
  require android.versionCode == intent.android.versionCode

  require ios.mainBundleId == intent.ios.bundleId
  require ios.mainBundleId == storeRecords.asc.bundleId
  require ios.signingTeamAndAppId == intent.ios.registeredAppId
  require ios.extensionsMatchApprovedMapping
  require ios.entitlementsMatchApprovedPolicy
  require ios.buildNumber == intent.ios.buildNumber

  require allRequiredServiceRegistrationsReviewed
  require signedArtifactsMatchQAEvidence
  return RELEASE_IDENTITY_PASS
~~~

Trên backend thật, các hàm này phải xử lý **unknown/missing values bằng fail closed**, không nhận string rỗng giống nhau là hợp lệ. Không đánh dấu PASS khi `storeRecords.play` là mock không được đối chiếu với hồ sơ production.

### 14.3. Secrets tối thiểu trong workflow

Một PR test job có thể chạy lint/unit tests và build `.debug` với cấu hình không nhạy cảm, nhưng **không cần** Apple production distribution certificate, private provisioning material hay Play upload credentials. Production release job phải sử dụng protected environment/service identity và chỉ cho phép **approved source/variant/record**.

**Sự giống nhau của package name không chứng minh người gọi CI có quyền phát hành.** Version numbers, source paths, usernames có thể bị giả; quyền ghi store và truy cập khóa ký phải được kiểm riêng.

### 14.4. Lưu bằng chứng không làm rò khóa

Chỉ lưu:

- Tên artifact, hash, ID, version, signer public fingerprint/reference.
- Team/App ID prefix/entitlement names/required values khi policy cho phép.
- Record identifiers và kết quả validation.
- Tool version, execution time, source SHA, status.

Không log full private certificate keychain export, `.p12` password, App Store Connect API private key, Play service-account JSON key hoặc OAuth client secrets. Khi in output `security cms`, tránh đổ toàn bộ profile/cert data vào artifacts public; trích fields đủ cho xác minh.

### 14.5. ID mismatch và security impact

Một biến thể staging với production `API base URL` và quyền xác thực rộng có thể gửi dữ liệu synthetic vào backend thật; đây **không chỉ là lỗi store upload**. Kiểm cấu hình môi trường và backend authorization/tenant isolation là điều kiện QA. **Không khắc phục mismatch bằng cách cho backend chấp nhận mọi app ID không xác minh**.

### 14.6. Lấy state từ store không có nghĩa đã phát hành

`UPLOADED`, `PROCESSING`, `READY_FOR_TESTING`, `IN_REVIEW` và `PUBLISHED` (tên cụ thể thay theo provider) là các trạng thái khác nhau. CI cần log **state thật** và không báo người dùng đã nhận update chỉ vì upload thành công. Đối chiếu app record là gate trước publish, còn **phân phối đang hoạt động** là một bằng chứng sau đó.

## 15. Khi chủ ý đổi applicationId hoặc Bundle ID

### 15.1. Đó là một kế hoạch sản phẩm mới, không phải “rename”

Có lý do hợp lệ để đổi identity: tách ứng dụng doanh nghiệp, rebrand thành app mới, hợp nhất sản phẩm, thay developer ownership, hoặc tạo staging side-by-side. Tuy nhiên, đường nâng thông thường cho **cùng app record** thường dựa vào identity ổn định, nên một thay đổi identity **có thể phá update path**.

Không để release engineer giải quyết lỗi package mismatch bằng một comment “đổi package cho khớp record mới” mà product/legal/security/data teams chưa phê duyệt.

### 15.2. Rủi ro dữ liệu offline

Ứng dụng cũ có:

~~~text
old app identity: com.example.fieldinspection
local DB: INSP-804, revision 3, owner=INSPECTOR-A
staged file: ASSET-804
outbox operation: OP-804-1, PENDING
auth credentials: secure app-scoped store
~~~

Nếu cài ứng dụng mới dưới `com.example.fieldinspection.new`, không có cơ chế Android/iOS chung nào tự chuyển toàn bộ DB, file sandbox, Keychain/Keystore và WorkManager/BGTask state sang app mới. Những dữ liệu đó có thể **mắc kẹt trong app cũ**. **Xuất/đồng bộ dữ liệu** nếu được phép và có consent/authorization cần được thiết kế, kiểm và có kế hoạch recovery.

### 15.3. Một migration có thể cần hai ứng dụng tồn tại song song

Kế hoạch giả định:

1. App cũ tiếp tục đồng bộ các outbox operations vào backend được xác thực.
2. Backend có protocol chuyển/khôi phục dữ liệu user với quyền phù hợp.
3. App mới đăng nhập và lấy dữ liệu canonical theo entitlement thật.
4. Files chưa upload phải có đường chuyển được phép; không đọc private sandbox của app khác bằng cách bypass OS.
5. User được thông tin rõ trước khi tắt app cũ, bao gồm tác động offline/unsupported devices.
6. Chỉ retire app cũ khi theo dõi adoption/dữ liệu pending đã đạt policy.

Đây là **chuyển đổi sản phẩm có quyền riêng tư/ủy quyền**, không phải thao tác copy thư mục app bằng shell.

### 15.4. Chuyển cửa hàng/tài khoản có workflow riêng

Việc chuyển quyền sở hữu ứng dụng giữa Google Play developer accounts hoặc Apple Developer teams có **điều kiện, thủ tục và những tài sản liên quan** (signing, billing, push, links, entitlements, privacy). **Không** tự suy rằng đổi package/bundle identifier cần thiết hay đủ cho app transfer; tra tài liệu chính thức cho trường hợp cụ thể. Có thể giữ app identity qua transfer khi được provider hỗ trợ, nhưng cần kiểm các dịch vụ/phân phối sau chuyển.

### 15.5. Đừng trộn rebranding với identity migration

Nếu chỉ đổi **display name/icon**, không cần đổi package/bundle ID. Giữ identity cũ thường đơn giản hơn để khách nhận update và giữ sandbox. Nếu muốn đổi developer/company name, cần hiểu quy trình store branding/account thay vì thay ID app một cách thiếu kiểm chứng.

### 15.6. Tính ngược tương thích của shared services

Khi tách app mới, phải xem:

| Dịch vụ/dữ liệu | Ảnh hưởng nếu identity mới? |
| --- | --- |
| APNs/FCM | Token/topic/project registration phải mới hoặc mapping rõ |
| Android App Links | Domain assetlinks thêm app ID/cert nếu được phép |
| Universal Links | AASA cập nhật appID prefix.Bundle ID |
| OAuth | Redirect clients/schemes, PKCE và session migration |
| App Groups/Keychain | Access groups/containers có thể đổi, cần strategy |
| In-app purchases | Product/transaction ownership phụ thuộc store app |
| DB/files/outbox | Không tự migrate giữa sandboxes |
| Push/deep-link URLs cũ | Có thể cần backward routing/deprecation window |
| Server authz/tenant | Không cấp quyền chỉ do app gửi ID mới |

Nếu một đường không thể migrate an toàn, phải **nêu giới hạn và fallback UX**, không hứa chuyển seamless.

### 15.7. Rollback sau identity migration

Nếu ứng dụng mới lỗi, việc tắt rollout không tự chuyển dữ liệu đã ghi trong app mới về app cũ. Hãy chuẩn bị **backend-mediated reconciliation**, account authorization và staged migration. **Không** khuyến nghị user gỡ app cũ khi còn pending records/file offline trừ khi đã có bằng chứng chúng an toàn.

## 16. Phân loại sai lệch và mức độ ảnh hưởng

### 16.1. Không phải mọi lỗi identity đều cùng nguyên nhân

| Lỗi quan sát | Identity có thể đúng? | Thành phần cần kiểm | Tác động có thể xảy ra |
| --- | --- | --- | --- |
| Play từ chối AAB do package không đúng | **Không** | AGP variant/manifest/selected Play record | Không thể cập nhật app dự kiến |
| Play từ chối chữ ký upload | **Có** | Upload certificate/Play app signing config | Upload bị chặn |
| APK sideload không update app cũ | Có thể | Package, signing lineage, versionCode/OS policy | Hai apps hoặc install fail |
| iOS provisioning “doesn't include” App ID | Có thể | Profile/App ID/team/build target | Archive/export/install fail |
| iOS main Bundle ID staging trong ASC prod | **Không** | Scheme/xcconfig/archived Info.plist | Submission fail/sai app |
| iOS extension bundle ID sai | Main ID có thể đúng | Embedded target IDs/signing/entitlements | Archive reject/extension fail |
| Push không tới production | **Có** | FCM/APNs topic/project/cert/permission/token | Notification mất/đi nhầm |
| Universal/App Links không mở app | **Có** | AASA/assetlinks, signing fingerprint, entitlements | Link fail/sai app |
| OAuth redirect loop | **Có** | App/client registration/redirect/scheme | Người dùng không đăng nhập |
| B thấy dữ liệu A | **Có** | Backend authz/local cache/outbox/session | **Security incident/stop-ship** |
| Store record đúng nhưng versionCode trùng | **Có** | Release numbering/portal state | Upload/order fail |

**Root cause phải được chứng minh.** Không xử lý Play upload signer mismatch bằng cách đổi package; không sửa iOS profile mismatch bằng cách thêm Bundle ID staging vào production allowlist mà không hiểu định hướng sản phẩm.

### 16.2. Severity theo hậu quả, không theo thông báo lỗi

Một lỗi package mismatch bị store reject thường là **release-blocking** nhưng có thể chưa ảnh hưởng người dùng. Nếu pipeline vẫn để bản staging tương tác với **production backend** hoặc phát sai cấu hình tới khách, mức độ có thể thành **bảo mật/quyền riêng tư/dữ liệu**. Một lỗi push routing nhầm tenant có thể nghiêm trọng hơn lỗi upload đơn thuần.

Đánh giá:

1. Có artifact đã phát cho người dùng hay chỉ ở CI?
2. Có mất/update sai app hoặc sandbox không?
3. Có secrets/PII/signed URLs/tenant data bị gửi sai dịch vụ không?
4. Có khả năng khắc phục bằng rebuild trước upload không?
5. Có cần rotate/revoke token, chặn backend, kiểm audit hoặc thông báo theo policy không?

### 16.3. Mô hình risk register minh họa

~~~yaml
finding_id: IDENTITY-01
release_candidate: fieldinspection-mobile-2.6.1-rc1
platform: android
expected_app_id: com.example.fieldinspection
observed_app_id: com.example.fieldinspection.staging
source_of_expected: approved_release_intent
source_of_observed: signed_aab_manifest
store_record: play-prod-FI
severity: BLOCKS_RELEASE
environment_data_risk: NEEDS_INVESTIGATION
owner: mobile-release
remediation: select correct variant, rebuild, verify, retest
status: OPEN_SYNTHETIC
~~~

**Không có phát hiện thật trong bài này.** Các trường “expected”, “observed” của hệ thống thật phải dựa trên evidence, không tự suy từ tên workflow hoặc tên file.

### 16.4. Không dùng một số “identity score” để bỏ gate

Giả sử 11/12 identity checks PASS nhưng **actual AAB package sai**. Tỷ lệ 91,7% không hợp thức upload. Các kiểm quan trọng như **app identity, signer/profile authorization và account/tenant boundary** là mandatory gates. Một signed candidate có ID sai cần sửa và kiểm lại, không accept bằng một giá trị điểm tổng.

### 16.5. Unknown != PASS

Nếu CI không có quyền query ASC Bundle ID/Play package name, kiểm “App Record” phải là `BLOCKED`, không phải PASS chỉ vì archive có Bundle ID đẹp. Nếu người chịu trách nhiệm có thể cung cấp **signed/approved independent mapping có thể xác minh** thay cho API access, tổ chức cần định nghĩa alternative evidence trong policy; không tự bỏ gate.

### 16.6. Evidence cần ít nhưng đủ

Một bằng chứng tốt:

~~~text
release_id:
source SHA:
artifact type + SHA-256:
expected app record ID and identity:
observed packaged identity:
signing role and public fingerprint:
associated capabilities/entitlements summary:
test environment:
observed result + tool version/time:
reviewer:
~~~

Hạn chế in toàn bộ certificate profiles hoặc private config. Hash là **định danh artifact bytes**, không phải secret; nhưng đường dẫn upload/keys/tokens phải được bảo vệ.

## 17. Chẩn đoán lỗi bằng chuỗi kiểm độc lập

### 17.1. Một cây quyết định thay vì sửa mò

~~~mermaid
flowchart TD
    START["Release/upload/install issue"] --> ID{"Final binary ID matches approved store ID?"}
    ID -->|No| VAR["Inspect variant/scheme and rebuild correct identity"]
    ID -->|Yes| SIGN{"Signing role/profile/team matches?"}
    SIGN -->|No| FIXSIGN["Repair signing and rebuild/verify"]
    SIGN -->|Yes| CAP{"Entitlements/linked services match?"}
    CAP -->|No| REG["Repair developer registration/config; retest"]
    CAP -->|Yes| STORE{"Store/version/track eligibility valid?"}
    STORE -->|No| PUBLISH["Review store record, version, account and rights"]
    STORE -->|Yes| RUN["Device update + auth/push/links/data tests"]
~~~

Khi vấn đề nhiều lớp, hãy ghi rõ **giai đoạn phát hiện**: build, export, upload, processing, install, first launch hay runtime integration. Không kết luận từ một error string rồi bỏ các bước còn lại.

### 17.2. Bước A — chốt release intent

Hỏi:

- Đây là app production hay app staging/dev **được phép phân phối ở kênh nào**?
- Google Play/ASC app record cụ thể nào được phê duyệt?
- Expected Android package và iOS Bundle ID là gì?
- Có những targets/extensions/flavors nào phải kiểm?
- Signing team/key/profile được phép là gì?
- FCM/APNs/links/OAuth nào là production?

Nếu các câu trả lời chưa có owner, dừng upload, không tự chọn record có tên gần giống.

### 17.3. Bước B — đọc final artifact

Android: inspect **AAB/APK đã được build**, phân biệt package, version, signer role và merged authorities. iOS: inspect **archived .app/IPA**, `CFBundleIdentifier`, code-sign entitlements và embedded `.appex`; không lấy chỉ `PRODUCT_BUNDLE_IDENTIFIER` trong source config.

Đối chiếu SHA của artifact với source/CI job và QA report. **Một archive staging được đổi tên thành production vẫn là staging**.

### 17.4. Bước C — kiểm store và developer registration

- Play: selected package name, upload certificate, app-signing certificate, track/version/rights.
- Apple Developer: registered Bundle ID/App ID/capabilities/Team/profile tương ứng.
- ASC: selected app record Bundle ID/version/build state.

Nếu query store thất bại, ghi BLOCKED và yêu cầu evidence từ người có quyền; đừng tự sửa source để làm “khớp” một store record được đoán.

### 17.5. Bước D — kiểm dịch vụ lệ thuộc identity

Kiểm **FCM/APNs registration** bằng synthetic device token, App/Universal Links domain associations, OAuth callback roundtrip, App Group/Keychain hoặc FileProvider, purchases khi có. Tách negative test **staging credentials không mở production service** và **production credential không bị đưa vào app staging**.

Không cho một successful login smoke test thay tất cả verification: app có thể login được với OAuth client production nhưng FCM project vẫn là staging.

### 17.6. Bước E — kiểm thiết bị đang có app cũ

Nếu là update, phải kiểm **installed package/bundle identity** trước và sau, data schema/tenant/operation ID, signing/update compatibility. Một build được store tiếp nhận không tự chứng minh app đã cài mới **kế thừa sandbox hợp lệ** hoặc vẫn mở được ảnh pending cũ.

### 17.7. Bước F — release decision có người chịu trách nhiệm

Ghi lỗi còn mở, những test chưa chạy, version/track eligibility và roll-forward/incident plan. **NO GO** nếu artifact ID sai, hồ sơ signing không hợp lệ, dữ liệu chéo môi trường bị lộ hoặc có lỗi authz. **BLOCKED** nếu không đủ bằng chứng store/identity bắt buộc; không đưa bản chưa kiểm lên production để “thử”.

## 18. Hai mươi bốn phản mẫu thường gặp

### 18.1. “App icon/tên giống thì là cùng app”

**Sai:** display name không phải package/bundle ID. **Thay thế:** đọc identity trong final artifact và store record.

### 18.2. “namespace Android chính là Play package”

**Sai:** Gradle namespace và applicationId có thể khác. **Thay thế:** kiểm resolved applicationId/final manifest.

### 18.3. “Tên package Kotlin quyết định Android applicationId”

**Sai:** refactor source package không nhất thiết đổi app identity. **Thay thế:** test component class paths, Gradle applicationId và manifest merger riêng.

### 18.4. “Staging variant có label Production thì đúng production”

**Sai:** label không đổi package/signing/backend. **Thay thế:** inspect artifact và config từng môi trường.

### 18.5. “Đổi tên APK/AAB/IPA là sửa app identifier”

**Sai:** filename không đổi manifest/Info.plist. **Thay thế:** sửa build config và tạo artifact mới.

### 18.6. “Upload certificate phải luôn bằng Play app-signing certificate”

**Sai:** Play App Signing có thể dùng hai certificates theo vai trò. **Thay thế:** so từng fingerprint với đúng hồ sơ.

### 18.7. “AAB ký được thì mọi kênh update được”

**Sai:** app ID, signing/update lineage và store records có thể khác. **Thay thế:** kiểm kênh phân phối và installed update path thực.

### 18.8. “Play tracks có app identity riêng dù cùng app record”

**Sai:** testing/production tracks tham chiếu một app record/package. **Thay thế:** phân biệt track với package record.

### 18.9. “Xcode scheme đặt tên Production bảo đảm Bundle ID prod”

**Sai:** scheme/configuration/xcconfig có thể resolve staging ID. **Thay thế:** inspect `CFBundleIdentifier` của archive.

### 18.10. “Chỉ cần Apple Team ID đúng”

**Sai:** Team có nhiều registered Bundle IDs/App IDs; profile có scope cụ thể. **Thay thế:** kiểm App ID prefix, Bundle ID, entitlements và ASC record.

### 18.11. “CFBundleIdentifier bằng application-identifier entitlement”

**Sai:** entitlement thường có **App ID prefix + Bundle ID**, không đồng nhất raw strings. **Thay thế:** phân tích đúng cấu trúc/đăng ký.

### 18.12. “Wildcard App ID có thể bật mọi capability”

**Sai:** nhiều dịch vụ cần explicit App ID/registration. **Thay thế:** kiểm requirements theo feature thực.

### 18.13. “Automatic signing nghĩa không cần review profile”

**Sai:** có thể chọn sai Team/target/capability. **Thay thế:** verify entitlements và developer records của final archive.

### 18.14. “Chỉ kiểm main app, bỏ embedded widget/extension”

**Sai:** extension có Bundle ID/entitlements/signing riêng. **Thay thế:** scan tất cả `.appex` và quan hệ host.

### 18.15. “App Group là Bundle ID”

**Sai:** App Group là resource identity phục vụ chia sẻ dữ liệu. **Thay thế:** đăng ký/kiểm App Group riêng, chỉ cấp cho targets cần.

### 18.16. “Firebase config chạy là chắc Play record đúng”

**Sai:** SDK có thể trỏ project khác. **Thay thế:** map package/client/project và kiểm store record riêng.

### 18.17. “APNs token staging gửi được với production topic”

**Sai:** token/topic/environment/credentials có ràng buộc. **Thay thế:** kiểm backend routing và authorization theo từng app registration.

### 18.18. “App Links đúng URL thì không cần certificate fingerprint”

**Sai:** Android association có package+signer requirements. **Thay thế:** dùng fingerprint signing **trên thiết bị được phân phối** và domain association.

### 18.19. “Bundle ID đổi nhưng OAuth redirect/Keychain tự chuyển”

**Sai:** registration, access groups và app sandbox có thể đổi. **Thay thế:** migration/re-registration/reauth flow được kiểm.

### 18.20. “Đổi production app ID để né trùng versionCode”

**Sai:** thường tạo app mới, mất update path. **Thay thế:** quản release numbering đúng namespace và signing.

### 18.21. “Build được là store app record đã khớp”

**Sai:** archive có thể ký bằng staging developer resources hợp lệ. **Thay thế:** pre-publish query và exact match ASC/Play records.

### 18.22. “Sửa Info.plist/AAB sau QA vẫn là cùng candidate”

**Sai:** bytes/chữ ký/provenance thay. **Thay thế:** rebuild, re-sign, inspect, retest và ghi hash mới.

### 18.23. “App-version/package header là bằng chứng server authz”

**Sai:** client báo gì không thay object/tenant permissions. **Thay thế:** backend identity/role/resource authorization.

### 18.24. “Đổi identity không ảnh hưởng dữ liệu offline”

**Sai:** data containers, key access, worker state không tự chuyển giữa apps. **Thay thế:** kế hoạch migration/roll-forward có consent và tests.

## 19. Ma trận 64 ca kiểm thử đối chiếu identity

### 19.1. Thiết kế test dựa trên bằng chứng

Mỗi ca `IDT-01` đến `IDT-64` có:

- **Fixture:** approved release intent, app record/sandbox và OS/device.
- **Input:** source commit, build variant/scheme, artifact type/hash, signing/profile reference.
- **Expected:** identity/capabilities/authorization định nghĩa trước.
- **Observed:** kết quả thực từ artifact, developer portal, CI, test server/device.
- **Owner/cleanup:** người sửa và cách dọn dữ liệu **synthetic** khi test xong.

Không yêu cầu chạy toàn bộ ma trận trên production thật: một số negative tests cần **sandbox, mock store records hoặc môi trường tổ chức được phép**. **Mock chỉ chứng minh logic validator**, không chứng minh store account/binary thực đã khớp.

### 19.2. Các case Android và Google Play

| ID | Đầu vào/thao tác | Expected/Oracle | Tầng |
| --- | --- | --- | --- |
| IDT-01 | Gradle productionRelease applicationId | Exact expected `com.example.fieldinspection` | Android config |
| IDT-02 | Gradle stagingRelease applicationId | Exact `com.example.fieldinspection.staging` | Android config |
| IDT-03 | Android namespace khác applicationId | Không tự coi mismatch; source/component references đúng | Architecture |
| IDT-04 | Kotlin package refactor | Play package identity không đổi | Source/manifest |
| IDT-05 | Debug suffix applied | Debug app tách identity, không thay production | Android variants |
| IDT-06 | Build task staging bị gắn label production | CI identity gate reject | Android CI |
| IDT-07 | Final AAB manifest production | Package == approved Play record | AAB artifact |
| IDT-08 | Final APK manifest production | Package == approved Play record | APK artifact |
| IDT-09 | AAB source config đúng nhưng final ID sai | Post-build gate FAIL | Artifact verification |
| IDT-10 | AAB renamed file “production.aab” | Tên file không ảnh hưởng package; gate phát hiện staging | Negative |
| IDT-11 | Play selected record package khác AAB | Block upload, không tạo app record khác tùy tiện | Store |
| IDT-12 | Play internal/closed/production tracks cùng app record | App ID nhất quán, không giả track tách ID | Store tracks |
| IDT-13 | AAB upload signer đúng Play upload cert | Match role-labelled approved certificate | Signing |
| IDT-14 | Play-delivered APK signer đúng Play app-signing record | Không nhầm với upload cert | Signing |
| IDT-15 | Upload cert khác app-signing cert nhưng đúng records | Không false-fail chỉ vì fingerprints khác | Signing roles |
| IDT-16 | APK sideload update app cũ | Same package + valid signing/update path + code ordering | Device update |
| IDT-17 | Play versionCode collision | Independent version gate rejects; không đổi package | Publishing |
| IDT-18 | Firebase config cho production package | Chọn đúng Firebase Android client/project | Firebase |
| IDT-19 | FCM token registration với wrong project | Negative route, không lẫn staging/prod | Push |
| IDT-20 | Android App Links package/signature mismatch | Domain association verification fails safely | App Links |
| IDT-21 | FileProvider authority sau staging suffix | Không collision với production authority | Android manifest |
| IDT-22 | OAuth package+signer/redirect mismatch | Login denied/handled, không tắt security checks | Auth |
| IDT-23 | Billing sản phẩm của app ID khác | Backend không cấp entitlement trái app record | Purchase |
| IDT-24 | Actual installed `context.packageName` | QA xác nhận đúng app identity, không chỉ icon | Device |

### 19.3. Các case iOS và App Store Connect

| ID | Đầu vào/thao tác | Expected/Oracle | Tầng |
| --- | --- | --- | --- |
| IDT-25 | Production `PRODUCT_BUNDLE_IDENTIFIER` | Expected `com.example.fieldinspection` | Xcode config |
| IDT-26 | Staging `PRODUCT_BUNDLE_IDENTIFIER` | Expected `com.example.fieldinspection.staging` | Xcode config |
| IDT-27 | Xcode scheme đúng tên nhưng xcconfig staging | Gate đọc resolved ID và reject | Xcode config |
| IDT-28 | Archived `CFBundleIdentifier` production | Exact match approved Bundle ID | iOS archive |
| IDT-29 | ASC selected app record | Bundle ID == archived main app Bundle ID | Store |
| IDT-30 | Team ID đúng nhưng App ID staging | Signing/App ID gate reject | Apple Developer |
| IDT-31 | App ID prefix khác giả định Team ID | Validator dùng actual registered prefix | Apple identity |
| IDT-32 | iOS development wildcard profile cho prod capability | Reject nếu không authorize required App ID/services | Signing |
| IDT-33 | Manual provisioning profile sai Bundle ID | Archive/export/signing gate FAIL | Signing |
| IDT-34 | Automatic signing chọn sai team | Post-archive Team/App ID mismatch FAIL | Signing |
| IDT-35 | Code-sign `application-identifier` | Matches approved registered App ID | Entitlements |
| IDT-36 | Keychain groups trỏ production trong staging | Reject/negative access isolation | Keychain |
| IDT-37 | App Groups host/widget không khớp | Sharing feature invalid; gate FAIL | Extensions |
| IDT-38 | Widget `CFBundleIdentifier` có ID staging trong prod archive | Embedded target mapping FAIL | Packaging |
| IDT-39 | Notification extension Bundle ID/profile sai | Packaging/signing gate FAIL | Packaging |
| IDT-40 | `aps-environment` sai môi trường | Push capability gate FAIL | APNs |
| IDT-41 | APNs topic/credential/registration mismatch | Không route notification tới app sai | Push |
| IDT-42 | AASA `appID` khác prefix+Bundle ID | Universal Link negative/verification failure | Links |
| IDT-43 | OAuth custom scheme/redirect staging trong prod | Callback/client registration FAIL safely | OAuth |
| IDT-44 | Extension app record suy ra từ display name | Validator không tạo ASC record cho embedded extension | Store model |
| IDT-45 | iOS `Bundle.main.bundleIdentifier` | Đúng installed identity, support diagnostics | Device |
| IDT-46 | ASC app transfer/owner change | Team/entitlements/services phải có approved migration plan | Governance |
| IDT-47 | App Store marketing/build mismatch | Gate riêng FAIL, không đổi Bundle ID để sửa | Publishing |
| IDT-48 | Profile không embedded ở artifact stage không bắt buộc | Dùng alternate evidence approved, không false-fail | Signing evidence |

### 19.4. Các case CI, dịch vụ và dữ liệu

| ID | Đầu vào/thao tác | Expected/Oracle | Tầng |
| --- | --- | --- | --- |
| IDT-49 | Approved intent vs AAB identity vs Play record | Ba nguồn độc lập exact match | Release gate |
| IDT-50 | Approved intent vs IPA identity vs ASC record | Ba nguồn độc lập exact match | Release gate |
| IDT-51 | CI expected lấy từ chính artifact sai | Test design review bác tautological check | CI test quality |
| IDT-52 | Android/iOS app identity đúng nhưng wrong backend | Environment service gate FAIL | Integration |
| IDT-53 | Production backend dùng Firebase staging | Config/push data isolation gate FAIL | Integration |
| IDT-54 | Production app nhận staging OAuth callback | Reject theo registered client/redirect policy | Auth |
| IDT-55 | PR từ fork yêu cầu production signing | Permissions deny | CI security |
| IDT-56 | AAB/IPA bị sửa sau QA | SHA/signing/provenance mismatch FAIL | Artifact integrity |
| IDT-57 | Same marketing version, wrong applicationId | Block; versionName không là identity | Versioning |
| IDT-58 | A→B account switch và late callback | Không rò record/cache/token khác tenant | Security |
| IDT-59 | User offline upgrade với same app identity | Draft, staged asset và operation ID còn | Data migration |
| IDT-60 | Update chuyển package/bundle ID ngoài ý định | Không coi đó là update preserving sandbox | Installation |
| IDT-61 | Manual upload chọn wrong store app record | Pre-publish selected-record validation FAIL | Store |
| IDT-62 | Thiếu quyền xem developer/store record | BLOCKED, không giả PASS từ mock | Governance |
| IDT-63 | Build QA-tested hash khác binary upload | Gate reject, new candidate/delta tests | Provenance |
| IDT-64 | Final release identity readiness | No mandatory identity/signing/ownership/data failures | Governance |

### 19.5. Oracle phải độc lập với đầu vào

Đối với `IDT-49`:

~~~text
APPROVED:
  Android = com.example.fieldinspection
  Play selected record package = com.example.fieldinspection
  source SHA = approved-commit-X

ACTUAL:
  signed AAB package = com.example.fieldinspection.staging

EXPECTED RESULT:
  FAIL, even if "appName" is FieldInspection and AAB upload
  signer is a valid staging certificate.
~~~

Không sửa expected thành staging để test chuyển PASS; phải xác định intent sản phẩm và chọn **đúng app record/variant**. Nếu thực sự muốn phát staging, cần **release intent khác, store record khác và bộ kiểm phù hợp**.

### 19.6. Xác định trạng thái chính xác

| Kết quả | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| PASS | Đã thử trên đúng artifact/record, observed == expected | Có giá trị trong scope |
| FAIL | Có bằng chứng mismatch/vi phạm | Fix root cause, rebuild và retest |
| BLOCKED | Thiếu portal access, profile/device, signing evidence | Không được coi PASS |
| NOT_RUN | Chưa chạy | Không được coi PASS |
| N/A | Không có bề mặt theo kiến trúc, có justification | Không cộng thành PASS |
| ACCEPTED_RISK | Exception có owner/scope/expiry theo policy | Không biến mandatory fail thành PASS |

Không dùng tổng `63/64 PASS` để hợp thức `IDT-49 FAIL`; **sai app identity production** là stop-ship bất kể tỷ lệ.

### 19.7. Những test không đủ nếu chỉ dùng mock

Unit tests có thể kiểm parser của `Info.plist` hoặc logic so strings. Nhưng chúng không chứng minh:

- ASC thực có Bundle ID nào và Developer Team nào sở hữu nó.
- Play Console app record/certificate thực đã đăng ký gì.
- AAB/IPA được ký đúng, có target extensions nào trong artifact.
- Token FCM/APNs đến đúng topic/project trên device thật.
- App Links/Universal Links được OS xác thực theo domain và signer.
- Dữ liệu offline của app cũ được bảo toàn sau over-install.

Những thuộc tính này cần **store/developer configuration evidence, signed artifact inspection và device/integration tests**. Nếu chưa thể chạy, ghi BLOCKED và nêu người phụ trách.

### 19.8. Device matrix nên tối ưu theo rủi ro

Một tối thiểu:

- Android min supported OS và một OS mới, có Play-delivered install khi mục tiêu là Play App Signing.
- Android staging app cài song song production để kiểm provider/app-link/push isolation.
- iOS physical device cho signing/Keychain/APNs/Universal Links khi có thể; simulator dùng bổ trợ UI và configuration.
- App đã cài phiên bản trước có local DB/outbox fixture, sau đó over-install bản update.
- Cold start từ deep link/push sau install và account switch.

Không cần tạo **mọi tổ hợp Cartesian** nếu chi phí quá lớn, nhưng các đường **chạm signing/identity/data** không được bị bỏ trống chỉ vì UI smoke PASS.

### 19.9. Bằng chứng regression sau fix

Nếu `IDT-38` fail vì widget staging ID, một bản fix phải:

1. Sửa target/scheme/xcconfig ở nguồn.
2. Rebuild và ký archive mới.
3. Inspect cả main `.app` và `.appex`.
4. Chạy widget launch/App Group/share test liên quan.
5. Ghi build hash/receipt mới, không giữ QA state của archive cũ.

Tương tự, sửa Android provider authority phải chạy **install side-by-side + URI share/security tests** chứ không chỉ search string.

## 20. Mười sáu release gates cho hồ sơ phân phối

### 20.1. Phân tách các loại evidence

Để đối chiếu identity, release gate cần ghép:

1. **Intent/provenance**: source SHA, app ID mục tiêu, app record và môi trường được duyệt.
2. **Binary/Signing**: final AAB/IPA chứa gì và được ký bằng gì.
3. **Provider/Store**: developer registration/store records có gì.
4. **Runtime/Data**: installation/update và linked services có còn hoạt động đúng.

Mỗi loại trả lời một câu hỏi khác; không có một “green badge” đại diện cho tất cả.

### 20.2. Bộ 16 tiêu chí

| ID | Gate bắt buộc | Minh chứng cần có |
| --- | --- | --- |
| DIST-01 | Release intent xác định production vs staging | Approved app identity, target records và source SHA |
| DIST-02 | Android resolved applicationId đúng production | AGP variant/task trace và manifest cuối |
| DIST-03 | Android final AAB package == Play app package | Artifact inspection + independent Play record |
| DIST-04 | Android signing đúng vai trò | Upload cert và Play app-signing cert checks theo scope |
| DIST-05 | Android components/authorities/links đúng | Merged manifest, FileProvider và App Links tests |
| DIST-06 | Android Firebase/FCM/OAuth đăng ký đúng | Package/client/project/cert mapping và device checks |
| DIST-07 | iOS final main Bundle ID == ASC Bundle ID | Archived Info.plist + independent ASC record |
| DIST-08 | iOS App ID/team/certificate/profile phù hợp | Developer registration, code-sign/provisioning evidence |
| DIST-09 | iOS entitlements đúng required/forbidden policy | App ID, APNs, Associated Domains, Keychain/App Groups |
| DIST-10 | iOS embedded targets đúng | Widget/notification/share `.appex` IDs và signing |
| DIST-11 | iOS APNs/Universal Link/OAuth đúng môi trường | Domain/topic/redirect/device integration |
| DIST-12 | Metadata/version/build và store eligibility đúng | Play/ASC validation, không xung đột số build |
| DIST-13 | QA test đúng signed artifact | SHA/source/dependency/config matches upload |
| DIST-14 | Update path và dữ liệu cũ được bảo toàn | Same identity; DB/outbox/file/session tests |
| DIST-15 | Không có security/privacy cross-environment leak | Negative authz/push/credentials/tenant tests |
| DIST-16 | Phân phối và ứng phó có owner | GO/NO GO, monitoring, staged rollout/incident runbook |

### 20.3. Chọn GO, CONDITIONAL GO hay NO GO

| Trạng thái | Điều kiện điển hình | Hành động |
| --- | --- | --- |
| **NO GO** | DIST-03/DIST-07 sai ID, ký sai, data leak, mất outbox | Fix/rebuild/retest, không upload |
| **BLOCKED** | Chưa có Play/ASC independent record hoặc device/QA evidence bắt buộc | Thu evidence, không giả PASS |
| **CONDITIONAL GO** | Tất cả mandatory identity/data/security gates PASS, chỉ còn rủi ro được policy cho phép và phê duyệt | Staged rollout + monitor |
| **GO** | Đầy đủ bằng chứng và phê duyệt theo quy trình, không còn blocker | Publish theo kế hoạch |

**Không chấp nhận một production artifact có identity sai bằng “rủi ro thấp”**: nó không phải cùng app record/dữ liệu mà release intent đã phê duyệt. Một ngoại lệ hợp lệ cần được giới hạn vào những vấn đề mà policy cho phép, ví dụ cosmetic warning không liên quan, chứ không được dùng để vượt mandatory identity gate.

### 20.4. Nội dung một dossier

~~~text
release_id / source commit / dependency snapshots
expected Play package and ASC Bundle ID
registered Android/iOS developer and store records
AGP variant / Xcode scheme and configuration
final AAB/IPA artifact hashes and versions
Android upload signer / Play app signer references
iOS Team/App ID prefix/profile/entitlement evidence
embedded extensions and provider authority mapping
linked Firebase/APNs/URLs/OAuth registrations
IDT-01..IDT-64 test statuses as applicable
DIST-01..DIST-16 evidence/owners
upgrade and offline-data continuity tests
publishing approval and incident/rollback plan
~~~

**Một dossier chỉ có dữ liệu mô phỏng không cho phép phát hành thật**; mọi source SHA/cert fingerprints/artifact hashes/store IDs cần được thu từ môi trường thực và kiểm bằng quyền phù hợp.

### 20.5. Không tự xóa dấu vết failure

Nếu RC1 fail vì chọn sai Xcode scheme, giữ report RC1 và tạo RC2 với source/config/build hash mới. Đừng chỉnh report cũ thành PASS để số liệu trông sạch; lịch sử lỗi là dữ liệu giúp cải thiện CI. Dùng hai trạng thái **fixed/retested** và **residual risk**, không xóa test failure đã xảy ra.

## 21. Tình huống nghiệm thu: FieldInspection 2.6.1 trỏ sai app record

### 21.1. Mục tiêu và snapshot được phê duyệt

Trong ngày **15/12/2026** (giả định), release manager chuẩn bị phát hành **FieldInspection 2.6.1** tới production ở hai nền tảng. Đội muốn xác minh **exact identity chain** từ CI, binary, signing và hồ sơ cửa hàng trước khi bắt đầu rollout. App hiện có dữ liệu offline nên “đưa nhầm app mới” cũng là lỗi đường cập nhật.

| Thành phần | Production expected | Ghi chú |
| --- | --- | --- |
| Run/test fixture | `run-identity-042` | Chỉ dữ liệu synthetic |
| Android applicationId | `com.example.fieldinspection` | Play record `play-prod-FI` |
| Android namespace | `com.example.fieldinspection.android` | Không phải package name của Play |
| Android build intended RC1 | `2.6.1 (560021)` | Reservation giả, chưa chứng minh upload |
| iOS Bundle ID | `com.example.fieldinspection` | ASC record `asc-prod-FI` |
| Apple Team ID | `TEAMFIA123` | App ID prefix kiểm theo developer registration |
| iOS build intended RC1 | `2.6.1 (622)` | Marketing + build number |
| Staging Android identity | `com.example.fieldinspection.staging` | Không phải Play production package |
| Staging iOS identity | `com.example.fieldinspection.staging` | Không phải ASC production Bundle ID |
| Backend | `api.production.example` | Domain synthetic |
| Push | `FCM-prod-project` / APNs production | Client/project/topic đúng |
| Old local DB | `schema 8` | Ứng dụng cũ |
| Existing offline fixture | **42 biên bản, 7 ảnh chờ upload** | Dữ liệu synthetic |
| Main record/outbox | `INSP-804`, `OP-804-1` | A/NORTH owner |
| User A | `INSPECTOR-A / TENANT-NORTH` | Chủ sở hữu |
| User B | `INSPECTOR-B / TENANT-SOUTH` | Negative authorization |

**Toàn bộ phát hiện, version, cert/profile, IDs và kết quả trong tình huống này là giả lập.** Không có AAB, IPA, store record, certificate hay thiết bị thật nào đã được kiểm chỉ vì bài có bảng này. Khi áp dụng sản phẩm thật, mọi expected fields phải lấy từ hồ sơ được phê duyệt, observed fields phải đo thực tế.

### 21.2. RC1 — CI gắn nhãn production nhưng chọn sai variant/scheme

Giả định CI của `fieldinspection-2.6.1-rc1` thực thi:

~~~text
Release intent:
  environment = production
  Android expected package = com.example.fieldinspection
  iOS expected Bundle ID = com.example.fieldinspection

Actual CI selection:
  Android Gradle task = :app:bundleStagingRelease
  iOS Xcode scheme = FieldInspection-Staging

Actual signed artifacts:
  AAB package = com.example.fieldinspection.staging
  IPA CFBundleIdentifier = com.example.fieldinspection.staging
  iOS code-sign App ID = staging App ID
  Firebase/project and Associated Domains = staging
~~~

**Lỗi phải phát hiện ở post-build gate** dù Android AAB có thể được ký bằng một chứng chỉ staging hợp lệ và iOS archive có thể export bằng staging profile. Chữ ký hợp lệ cho **một identity khác** không chứng minh nó phù hợp production store record.

### 21.3. Đối chiếu RC1 theo ba nguồn

| Kiểm | Approved intent | Binary observed (synthetic) | Store/Developer record | Status |
| --- | --- | --- | --- | --- |
| Android package | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | Play production `com.example.fieldinspection` | **FAIL** |
| Android signing | Production upload role | Staging signing reference | Play upload cert production | **FAIL/REVIEW** |
| Android Firebase | `FCM-prod-project` | `FCM-stage-project` | Production registration | **FAIL** |
| iOS Bundle ID | `com.example.fieldinspection` | `com.example.fieldinspection.staging` | ASC production Bundle ID | **FAIL** |
| iOS App ID/profile | Production registered App ID | Staging App ID/profile | Developer production record | **FAIL** |
| iOS APNs/links | Production entitlements | Staging topic/associated domains | Production registration | **FAIL** |
| Display name | “FieldInspection” | “FieldInspection” | Store name “FieldInspection” | **Không chứng minh gì** |

Đây là lỗi **identity/configuration**, không phải một bug có thể accept tạm. Khi app dùng sai backend/project, còn phải kiểm khả năng dữ liệu synthetic/production bị gửi lẫn môi trường. Không cho phép test “sửa” bằng cách bỏ qua kiểm signing hoặc ánh xạ staging package vào production record mà không có release intent hợp lệ.

### 21.4. Quyết định RC1: NO GO

Ngay cả nếu build logs ghi **BUILD SUCCESSFUL** và Xcode archive **SUCCEEDED**, bản RC1 không đáp ứng DIST-02/03/04/06/07/08/09/11. **NO GO** cho upload production. Tiến trình xử lý:

1. Giữ failing evidence và artifact hashes RC1.
2. Xác định vì sao workflow chọn `stagingRelease`/`FieldInspection-Staging`.
3. Sửa branch-protected config, mapping package/Bundle ID và store-record selection.
4. Review chứng chỉ, provisioning profiles và Firebase/APNs/service registrations.
5. Cấp **candidate identity mới** cho RC2 và rebuild/sign từ đúng source/config.
6. Kiểm post-build và QA; không sửa nhãn file AAB/IPA để “giữ RC1”.

### 21.5. RC2 — build IDs mới sau khi sửa

Giả sử đội cấp:

| Thành phần | RC1 intended | RC2 intended/actual giả định |
| --- | --- | --- |
| Android versionName | `2.6.1` | `2.6.1` |
| Android versionCode | **560021** | **560022** |
| Android identity | Production expected nhưng actual staging | Actual production |
| iOS marketing version | `2.6.1` | `2.6.1` |
| iOS build number | **622** | **623** |
| iOS identity | Production expected nhưng actual staging | Actual production |
| Store | Play/ASC production | Correct records selected |
| File hashes | RC1 hash records retained | New RC2 hashes measured and reviewed |

**Vì sao cấp số mới?** RC2 tạo binary khác với RC1; các bản phân phối mới cần build metadata được quản độc lập theo platform/store workflow và tránh reuse IDs. Nếu số RC1 chưa hề được upload, chính sách cụ thể có thể xử lý reservation khác, nhưng trong bài đội chủ ý **không tái sử dụng** để tránh nhầm provenance. Không ngụ ý Google/Apple buộc tăng số trong mọi CI failure trước upload; đó là quyết định an toàn của release registry.

### 21.6. Kiểm hậu phát hành: các dịch vụ phải trỏ đúng production

Các smoke tests cần:

~~~text
Android RC2:
  final package = com.example.fieldinspection
  Firebase = FCM-prod-project
  App Link association = package + Play app-signing fingerprint
  FileProvider authorities = production-specific
  OAuth callback = approved production client

iOS RC2:
  main CFBundleIdentifier = com.example.fieldinspection
  App ID/profile/team = registered production resources
  notification extension = approved production extension ID
  aps-environment = approved distribution environment
  Associated Domains = production registration
  Keychain/App Groups = approved production groups
~~~

Sau đó dùng synthetic devices/accounts để đăng nhập, nhận thông báo và mở links; không dùng token/biên bản của người dùng ngoài scope. **Cấu hình đúng nhưng chức năng fail** vẫn có thể là blocker liên quan, phải triage riêng.

### 21.7. Trước và sau over-install phải giữ đúng dữ liệu

Fixture:

~~~text
Before update from existing production app:
  package/bundle identity = com.example.fieldinspection
  local records = 42
  staged pending original photos = 7
  owner INSPECTOR-A / TENANT-NORTH
  operation OP-804-1 = PENDING

After installing correct RC2 production identity:
  installed identity unchanged
  local records = 42
  staged pending originals = 7 before ACK
  operation ID and owner unchanged
  app can authenticate/recover and resume sync according to OS policy
~~~

**Không tự suy 42/7 sẽ còn chỉ vì ID đúng**: DB migrations, cache cleanup, backup, target SDK, Keychain/Keystore vẫn có thể làm dữ liệu mất. Đây là **test độc lập** để chứng minh release an toàn cho người dùng đã cài app cũ.

### 21.8. Authz và tenant isolation sau update

Sau khi A có pending `OP-804-1`, giả lập A logout/B login:

- B không xem biên bản `INSP-804` hoặc ảnh A từ disk cache/late callback.
- B token không được dùng gửi outbox operation A.
- Backend từ chối B gọi API xem/sửa record thuộc TENANT-NORTH.
- Một header client báo `appIdentifier=com.example.fieldinspection` không cấp thêm quyền.

Một identity distribution chính xác **không thay thế authorization**. Nếu server cho B đọc A, đó là security stop-ship dù package/Bundle ID đã khớp.

### 21.9. Đánh giá 16 gates cho RC2

| Nhóm | Tiêu chí tương ứng | Minh chứng giả định phải thu |
| --- | --- | --- |
| Intent/provenance | DIST-01, DIST-13 | Source SHA và hashes RC2 mới |
| Android package/signing | DIST-02, 03, 04, 05 | Final AAB + Play records, providers |
| Android services | DIST-06 | Firebase/FCM/OAuth/App Links |
| iOS main identity/signing | DIST-07, 08, 09 | ASC Bundle ID, registered App ID, profile/entitlements |
| iOS embedded/services | DIST-10, 11 | Widget/notification extension, APNs/AASA/redirect |
| Distribution/versions | DIST-12 | Independent store/build state |
| Update/data | DIST-14 | 42/7 file/outbox and stable operation |
| Privacy/security | DIST-15 | A→B and environment isolation |
| Operations | DIST-16 | Release manager, rollout/incident ownership |

Nếu một điểm bắt buộc chưa được thực hiện thực tế, ghi **NOT_RUN/BLOCKED**. Không gọi RC2 “đã PASS” chỉ vì tình huống đặt điều kiện giả định rằng nó sẽ PASS.

### 21.10. Quyết định nghiệm thu có điều kiện

- **RC1:** **NO GO** ngay vì signed artifact IDs không khớp hồ sơ production.
- **RC2:** Có thể xem xét **CONDITIONAL GO trong tình huống giả định**, *nếu* tất cả DIST gates, QA/data/privacy/security tests và store eligibility có evidence thật, phê duyệt owner hợp lệ và rollout có kiểm soát.
- **Sau rollout:** nếu phát hiện push misroute, cross-account leak hoặc mất pending uploads, **pause rollout/incident response**, không giả sửa package ID trên máy users.

Trong bài này **không có sự kiện publish hay phê duyệt thật**. Một version status `APPROVED` ghi trong tài liệu mẫu không tự tạo quyền upload và không thay kết quả trên Play/ASC.

### 21.11. Bài học từ RC1

1. Tên workflow/scheme không đủ: **resolve actual artifact ID**.
2. Signing hợp lệ cho app staging không có nghĩa hợp lệ cho production.
3. Store record phải xác nhận độc lập, không đoán bằng display name.
4. Extension/profile/FCM/APNs/OAuth/domain có identities riêng cần mapping.
5. Rebuild sau sửa config là candidate mới, cần QA/hash mới.
6. Update path và dữ liệu offline là **quality gate độc lập** với identity.

### 21.12. Hồ sơ quyết định mẫu

~~~yaml
release_id: fieldinspection-mobile-2.6.1-rc2
decision: CONDITIONAL_GO_EXAMPLE_ONLY
android:
  app_id: com.example.fieldinspection
  version_code: 560022
  play_record: play-prod-FI
  artifact_hash: "MUST_BE_MEASURED"
ios:
  bundle_id: com.example.fieldinspection
  build_number: "623"
  asc_record: asc-prod-FI
  team: TEAMFIA123
  artifact_hash: "MUST_BE_MEASURED"
required_gates: "DIST-01..DIST-16"
required_test_matrix: "IDT-01..IDT-64 as applicable"
data_fixture: "42 records / 7 pending originals"
rollout: "staged, with monitoring and stop conditions"
owner: "authorized-release-manager"
approval_evidence: "NONE - synthetic case study"
~~~

Khi dùng thật, **không** để hashes là `MUST_BE_MEASURED`, cũng không gọi approval hoàn thành khi `approval_evidence` còn NONE. Đây là ví dụ về cấu trúc dossier, không phải lệnh phát hành.

## 22. Bài tập độc lập: StockCount Mobile phát hành bản 3.1.0

### 22.1. Đề bài

**StockCount Mobile** dùng Android/iOS để kiểm đếm hàng trong nhiều kho. Ứng dụng chụp ảnh, lưu phiếu đếm khi offline, đồng bộ khi có mạng, và gửi thông báo khi supervisor duyệt. Nhóm muốn phát hành **3.1.0** trên production nhưng phải đồng thời duy trì một app staging cho QA.

Người học nhận nhiệm vụ **release identity reviewer**: lập bảng mapping, phát hiện sai lệch, chọn nơi sửa, thiết kế tests và đưa ra quyết định **GO/NO GO**. **Không được dùng** app ID, Team ID, biên bản hoặc version 2.6.1 của FieldInspection cho bài này.

**Toàn bộ dữ kiện ở mục 22 là synthetic.** Không có hồ sơ Play, Apple Developer, ASC, Firebase, APNs hoặc dịch vụ thật nào được đăng ký/kiểm qua bài tập.

### 22.2. Hồ sơ được duyệt của StockCount

| Mục | Production approved | Staging approved |
| --- | --- | --- |
| Test run | `run-stockidentity-290` | Cùng fixture namespace |
| Android application ID | `org.example.stockcount.mobile` | `org.example.stockcount.mobile.staging` |
| Android namespace | `org.example.stockcount.android` | Namespace source chung có thể dùng |
| Play app record | `play-stock-prod` | `play-stock-test` (nếu phân phối qua Play) |
| Play package record | `org.example.stockcount.mobile` | `org.example.stockcount.mobile.staging` |
| iOS Bundle ID | `org.example.stockcount.mobile` | `org.example.stockcount.mobile.staging` |
| Apple Developer Team | `TEAMSTK789` | `TEAMSTK789` |
| ASC app record | `asc-stock-prod` | `asc-stock-test` |
| Widget extension Bundle ID | `org.example.stockcount.mobile.widget` | `org.example.stockcount.mobile.staging.widget` |
| App Group | `group.org.example.stockcount.prod` | `group.org.example.stockcount.staging` |
| Firebase project | `stock-fcm-prod` | `stock-fcm-stage` |
| APNs config | Production topic/resource | Staging/sandbox topic/resource phù hợp |
| Backend | `api.stock.production.example` | `api.stock.staging.example` |
| Link domain | `stock.example.test` | `staging.stock.example.test` |
| Release version | `3.1.0` | `3.1.0` (internal testing) |
| Android code | **780210** | **2105** |
| iOS build number | **910** | **105** |

**Các IDs là ví dụ**, không phải App IDs/entitlements đã được Apple cấp; mã `TEAMSTK789` giả định dùng làm Team ID trong bảng, còn **App ID prefix phải đọc từ registration/profile thật** nếu triển khai. URLs `.example`/`.test` là placeholder, không khẳng định có thể dùng để verify links.

### 22.3. Dữ liệu offline để test update path

Production app **3.0.2** trên một thiết bị QA có:

~~~text
Tenant C = DEPOT-WEST
User C = AUDITOR-C
Current local schema = 9
Records = 36 inventory counts
Staged original photos = 9
Record = CNT-780, revision 3
Outbox operation = OP-COUNT-780-1, PENDING
Owner = AUDITOR-C / DEPOT-WEST

Tenant D = DEPOT-EAST
User D = AUDITOR-D
Access to CNT-780 = forbidden
~~~

**Bản 3.1.0 production** được thiết kế giữ same app ID/Bundle ID và schema 9. Nếu vô ý đóng gói staging identity, app sẽ không tự update đúng app production và không tự truy cập local data như kỳ vọng.

### 22.4. Bốn lỗi giả định phát hiện ở RC1

| ID | Observed RC1 (synthetic) | Approved production | Vấn đề |
| --- | --- | --- | --- |
| STOCK-I1 | Android AAB package = `org.example.stockcount.mobile.staging` | `org.example.stockcount.mobile` | Sai Play app ID |
| STOCK-I2 | iOS main Bundle ID = production, widget Bundle ID = staging widget | Production widget ID | Embedded target mismatch |
| STOCK-I3 | Android App Links fingerprint từ **upload key**, còn test trên Play-delivered APK ký bằng app-signing key khác | App-signing fingerprint cho installed distribution | Verification có thể fail |
| STOCK-I4 | iOS production archive chứa App Group staging | Production App Group | Container/entitlement sai scope |

**Không có kết quả scan/test thật ở đây.** Bài mô tả lỗi có chủ đích để học cách triage; người học phải **không** “sửa” bằng cách đổi Play production record, cấp bừa App Groups hoặc copy certificate giữa teams.

### 22.5. Nhiệm vụ A — lập identity mapping

1. Vẽ một **đường đối chiếu** Android: Gradle `applicationId` → resolved production variant → final AAB package → Play app record → upload/app-signing certificates.
2. Vẽ đường iOS: Xcode `PRODUCT_BUNDLE_IDENTIFIER` → archived `CFBundleIdentifier` → registered Bundle ID/App ID/profile → ASC record.
3. Phân loại **display name, namespace, package source, app ID và versionCode**: trường nào quyết định app identity?
4. Định nghĩa **explicit App ID** và lý do không chọn wildcard để thay tất cả capabilities.
5. Ghi riêng **Team ID, App ID prefix và Bundle ID**; nếu chưa có App ID prefix thật, viết **UNKNOWN**, không tự suy.
6. Liệt kê đúng identity của main app/widget extension, không gán widget Bundle ID bằng Bundle ID của host.
7. Giải thích vì sao App Group khác Keychain access group và Bundle ID.
8. Tạo bảng required/forbidden/optional entitlements cho production/staging.

### 22.6. Nhiệm vụ B — sửa bốn findings

**STOCK-I1:** xác định Gradle task, flavor, `applicationIdSuffix`, CI job selection và AAB package. Tạo **AAB mới** với production identity và đúng signing/upload path. **Không** đổi tên file, không đổi Play record.

**STOCK-I2:** kiểm Xcode scheme/configuration, target Widget, xcconfig, archived `.appex/Info.plist` và code-signing. Sửa target, tạo archive mới, kiểm app + widget và shared data.

**STOCK-I3:** lấy fingerprint từ **Play app-signing certificate** cho distribution ở thiết bị, đối chiếu Digital Asset Links association và test verified links. Phân biệt upload key với app-signing key thay vì cố làm hai certificate bằng nhau.

**STOCK-I4:** kiểm App Group registration, code-sign entitlement ở app và widget, provisioning profile/capabilities và local shared container behavior. Sửa **đúng app group production** và test staging không truy cập production data.

Sau mỗi sửa, ghi **source commit, artifact hash, observed identity/signing**. Không giữ QA approval của RC1 cho RC2 chưa được kiểm.

### 22.7. Nhiệm vụ C — kiểm dịch vụ phụ thuộc identity

Thiết kế tối thiểu 8 negative/positive tests:

1. Production Android FCM client sử dụng `stock-fcm-prod`; staging dùng `stock-fcm-stage`.
2. Play-delivered Android APK mở App Link `stock.example.test` khi package+signer được verify.
3. Android FileProvider authorities staging/production **không trùng**.
4. iOS APNs production topic đúng Bundle ID và entitlement.
5. iOS Universal Links dùng đúng `appID` và Associated Domains.
6. Production OAuth callback không dùng registered client staging.
7. Widget production đọc App Group production theo quyền, staging không thấy data production.
8. iOS token/Keychain access group từ staging không cấp phiên production.

Nêu vì sao một test “app mở được màn Login” **không đủ** để chứng minh push, provider và Universal Links đúng.

### 22.8. Nhiệm vụ D — thiết kế CI validation

Viết pseudocode:

~~~text
releaseIntent = independently approved StockCount production mapping
androidActual = inspect final signed AAB
iosActual = inspect final archived .app and .appex
playRecord = authorized read of play-stock-prod
ascRecord = authorized read of asc-stock-prod

assert androidActual.package == releaseIntent.androidAppId
assert playRecord.package == releaseIntent.androidAppId
assert iosActual.bundle == releaseIntent.iosBundleId
assert ascRecord.bundle == releaseIntent.iosBundleId
assert iosWidget.bundle == releaseIntent.widgetId
assert signing/entitlements match developer registrations
assert linked services and offline-update tests pass
~~~

Thêm các điều kiện **fail-closed** khi store query thiếu quyền, file AAB/IPA không tồn tại, Team/App ID prefix không xác nhận được, target extension chưa inspect hoặc signer chưa đối chiếu.

### 22.9. Nhiệm vụ E — kiểm update với dữ liệu cũ

1. Cài app production 3.0.2 trên QA device có 36 records/9 staged originals.
2. Cài bản **3.1.0 production có cùng app identity** qua đường cập nhật được phép.
3. So schema 9, records count, owner C, operation ID và ảnh pending **trước ACK**.
4. Kill/relaunch rồi bật mạng, kiểm retry giữ `OP-COUNT-780-1`, backend xử lý idempotent.
5. Đăng xuất C, đăng nhập D; không để late callbacks/cache ghi dữ liệu C vào D.
6. Thử cài **staging app** song song, kiểm nó không tự lấy DB/Keychain/App Group production.
7. Không lấy một test fresh install staging để kết luận production update bảo toàn dữ liệu.
8. Đặt stop-ship nếu mất dù một original asset/tenant isolation fail.

### 22.10. Nhiệm vụ F — xây release gate và ra quyết định

Lập ít nhất **12 điều kiện bắt buộc**:

- Expected vs actual Android app ID và Play package.
- Upload signer vs Play app-signing signer đúng vai trò.
- Android FileProvider/App Links/Firebase mapping.
- iOS Bundle ID vs ASC/Developer records.
- Team/App ID prefix/profile/entitlement verification.
- iOS widget/host App Group and Keychain isolation.
- APNs/Universal Links/OAuth checks.
- Production/staging service isolation.
- Version/build/upload eligibility.
- Final artifact hash/QA provenance.
- Offline-data/authorization tests.
- Monitoring/rollback/incident owner.

Cho các tests trạng thái PASS/FAIL/BLOCKED/N/A với evidence **không giả**. Với dữ kiện RC1 đang có bốn lỗi, quyết định đúng là **NO GO** trước khi sửa.

### 22.11. Tự đối chiếu đáp án

| Tình huống | Kết luận |
| --- | --- |
| STOCK-I1 Android package staging, Play record production | **FAIL**; build đúng variant mới |
| STOCK-I2 Widget staging embedded trong prod IPA | **FAIL**; sửa target settings, rearchive |
| STOCK-I3 Fingerprint upload key thay Play-delivered signer | **FAIL** cho App Links verification policy; dùng signer đúng vai trò |
| STOCK-I4 Production app entitlement có staging App Group | **FAIL**; tách nhóm quyền và retest |
| VersionCode/CFBundleVersion lớn hơn nhưng identity staging | **Không** sửa được mismatch |
| Tên hiển thị giống production | **Không chứng minh** app cùng identity |
| Production app over-install còn 36 records/9 assets trước ACK | Điều kiện data **cần thử**, không tự PASS |
| Chỉ còn 8/9 staged assets | **FAIL/NO GO** vì mất original chờ upload |
| D cố đọc CNT-780/C | **DENY**, không rò cross-tenant |
| Store query bị chặn vì thiếu quyền | **BLOCKED**, không giả PASS |
| RC2 sửa đủ, có evidence mọi gate/approval | Có thể **CONDITIONAL GO** theo policy |

Tỷ lệ bảo toàn `8/9≈88,89%` không được làm tròn thành “gần đủ”. Đối với dữ liệu người dùng pending, **mất một asset cũng là lỗi cần xử lý** theo mandatory data integrity gate.

### 22.12. Câu hỏi tự kiểm tra

1. Android `namespace` khác `applicationId` ở đâu?
2. Thay package Kotlin có tự đổi Play package name không?
3. App label khác app identity như thế nào?
4. Vì sao không đổi package ID để sửa versionCode trùng?
5. Firebase config đúng có chứng minh Play record đúng không?
6. Upload certificate và app-signing certificate khác nhau ra sao?
7. App Links cần package ID và fingerprint của chữ ký nào?
8. Provider authority cần tách theo variant thế nào?
9. `CFBundleIdentifier` được sinh từ Xcode setting nào?
10. App ID prefix có luôn bằng Team ID trong mọi tài khoản không?
11. Apple Developer App ID và ASC app record khác nhau ở điểm nào?
12. Provisioning profile có quyền gì, có phải Bundle ID không?
13. Vì sao wildcard App ID không thay explicit App ID cho mọi capability?
14. Widget có thể dùng cùng Bundle ID với host không?
15. App Group khác Keychain access group như thế nào?
16. Khi APNs không tới, cần kiểm topic, entitlement hay user permission?
17. Vì sao wrong OAuth redirect không nên được “sửa” bằng bỏ validation?
18. Có thể dùng tên IPA để xác định Bundle ID không?
19. Vì sao expected identity phải lấy từ approved store mapping độc lập?
20. Vì sao final archive vẫn có thể khác `PRODUCT_BUNDLE_IDENTIFIER` trong một xcconfig?
21. Nếu store upload thành công, có chứng minh không mất dữ liệu offline không?
22. Đổi Bundle ID có thể làm gì với app sandbox và token cũ?
23. Khi nào phải lấy profile/entitlements từ artifact, khi nào từ Apple Developer record?
24. Một IDT case mandatory FAIL nhưng 63 cases khác PASS có được phát hành không?

## 23. Runbook xử lý lỗi khi đối chiếu bundle/application identifier

### 23.1. Quy trình 10 bước cho mọi sự cố identity

1. **Ghi nhận mức độ:** lỗi CI chưa upload, store rejection, install failure hay runtime/data incident?
2. **Xác định release intent:** app nào, môi trường nào, store account/record nào được phép?
3. **Ghi immutable source/build context:** Git SHA, variant/scheme, toolchain, binary hash.
4. **Đọc final artifact:** AAB/APK manifest hoặc IPA/archive main/extension Info.plist.
5. **Đọc signing data:** Android upload/app-signing cert theo kênh; iOS team/App ID/profile/entitlements.
6. **Đối chiếu developer/store records độc lập:** exact IDs; không dùng tên app.
7. **Kiểm identity-linked services:** FCM/APNs, links, OAuth, FileProvider/App Groups/Keychain.
8. **Xác định tác động tới clients/data:** update path, old app sandbox, offline queue, push misroute, authorization.
9. **Sửa nguồn đúng lớp và rebuild:** không patch artifacts hay đổi expected để tô PASS.
10. **Retest và quyết định:** QA/new hash/store validation/monitor/owner, ghi lại failure history.

### 23.2. Runbook A — Play Console báo package khác app record

**Triệu chứng giả:** Play production app record `com.example.fieldinspection`, AAB upload `com.example.fieldinspection.staging`.

- Dừng upload, ghi error state, store app record và AAB hash.
- Inspect AAB manifest package bằng bundletool hoặc công cụ hỗ trợ đúng version.
- Kiểm Gradle `applicationId`, `applicationIdSuffix`, product flavors, CI selected task và manifest merge.
- Sửa build task/config để production output có ID `com.example.fieldinspection`.
- Không đổi tên tệp AAB hoặc tạo Play app mới nếu mục tiêu là update app cũ.
- Rebuild, ký bằng upload identity được phép, inspect package và ký.
- Kiểm versionCode/store state, Play record, Firebase/App Links/Provider config và QA mới.

**Exit condition:** final AAB package == independently approved Play package, đúng signing role, đủ test/update path. Nếu thiếu chứng cứ Play record thật, trạng thái **BLOCKED**.

### 23.3. Runbook B — Android upload signing mismatch

**Triệu chứng giả:** Play chấp nhận package nhưng báo chứng chỉ upload không được công nhận.

1. Phân biệt **upload certificate** (AAB upload) với **app-signing certificate** (Play-delivered APK).
2. Kiểm CI signing configuration, keystore alias/password source qua secret manager, không in private keys.
3. Đối chiếu public fingerprint với **Play upload certificate** được đăng ký.
4. Nếu key bị mất/rotate, theo quy trình reset/rotation **chính thức của Play** với người có quyền; không tự thay package.
5. Rebuild/resign từ nguồn được phê duyệt, inspect signer và artifact hash.
6. Kiểm App Links/OAuth nếu signer cuối trên thiết bị có thay đổi.

**Không** lưu khóa ký hoặc `.jks`/`.keystore` trong public artifact chỉ để người review “dễ kiểm”.

### 23.4. Runbook C — iOS profile không bao gồm Bundle ID hoặc capability

**Triệu chứng giả:** Xcode export/install báo provisioning profile không authorize application identifier hoặc entitlements.

- Kiểm Xcode scheme/configuration/target và resolved `PRODUCT_BUNDLE_IDENTIFIER`.
- Đọc archived `CFBundleIdentifier`, code-sign `application-identifier`, Team và entitlements.
- Xác nhận registered explicit Bundle ID/App ID/capabilities trong đúng Apple Developer Team.
- Kiểm provisioning profile type, App ID prefix, allowed entitlements, certificate/expiry.
- Nếu automatic signing, xem Team/resources Xcode thực sự chọn.
- Sửa Developer registration/capabilities hoặc Xcode signing settings **theo quyền được phép**, regenerate profile nếu đúng workflow.
- Archive/sign và inspect lại; không chỉ chạy debug simulator rồi tuyên bố distribution đúng.

**Exit condition:** Bundle ID/Team/App ID/profile/entitlements và ASC record phù hợp, archive distribution được QA trên target phù hợp. Nếu không có quyền developer record, **BLOCKED**.

### 23.5. Runbook D — ASC từ chối app vì Bundle ID sai

Giả sử ASC chọn production record `com.example.fieldinspection`, IPA main chứa `com.example.fieldinspection.staging`.

1. Dừng submission, giữ IPA hash và processing error.
2. Truy vết Xcode scheme, `.xcconfig`, target, `PRODUCT_BUNDLE_IDENTIFIER`, generated Info.plist.
3. Đọc final archive và embedded extensions; kiểm signing App ID.
4. Sửa **production scheme/Bundle ID** và Developer signing resources.
5. Tạo archive mới, kiểm entitlements, version/build number và ASC record độc lập.
6. Chạy QA cần thiết (login/APNs/links/Keychain/data upgrade).
7. Upload đúng app record; đừng đổi ASC product name/SKU để “khớp” IPA.

Một lỗi tương tự có thể xảy ra khi app thuộc **sai Apple Team** hoặc chuyển team chưa hoàn thành; khi đó cần quy trình account/transfer chứ không chỉ sửa Bundle ID.

### 23.6. Runbook E — main app đúng, widget/notification extension sai

~~~text
Main app CFBundleIdentifier = com.example.fieldinspection
Widget .appex CFBundleIdentifier =
    com.example.fieldinspection.staging.widget  <-- wrong
~~~

Quy trình:

- Xem target list và mapping config trong workspace.
- Inspect từng `.appex/Info.plist` và entitlements trong archive.
- Kiểm App Groups/Keychain access groups/Associated Domains nếu extension dùng.
- Sửa target `PRODUCT_BUNDLE_IDENTIFIER`, provisioning/capability tương ứng.
- Rearchive/sign và test widget/extension shared data/notification.
- Không ép extension dùng **chính** Bundle ID host.

**Tách “Bundle ID sai” với “App Group sai”**: cả hai có thể gây lỗi, nhưng cách sửa khác nhau.

### 23.7. Runbook F — App Links/Universal Links không mở app

**Android:**

1. Đọc package name của app thực cài và signing fingerprint dùng ở distribution channel đó.
2. Kiểm domain `.well-known/assetlinks.json`, package/fingerprint association và HTTPS/response behavior.
3. Kiểm merged intent filters, `autoVerify`, host/path matching và OS verification state theo API thực.
4. Test cold/warm start và auth-gated navigation; đừng chỉ thấy browser mở URL là PASS.

**iOS:**

1. Đọc final Bundle ID, code-sign App ID prefix và Associated Domains entitlement.
2. Kiểm AASA domain/path/components matching và cache/hosting behavior.
3. Test physical device với installation/reinstallation behavior phù hợp.
4. Kiểm routing/deep-link authorization; URL không thay server access control.

**Không** thêm một association wildcard quá rộng để “cho link mở” nếu nó làm app bắt/chiếm URL không thuộc scope.

### 23.8. Runbook G — APNs/FCM không gửi hoặc không nhận

Phân loại:

| Môi trường | Câu hỏi |
| --- | --- |
| Android | Có đúng Firebase Android app/package/project/sender registration không? |
| Android | Backend có gửi qua đúng FCM project/token route không? |
| iOS | Bundle ID/APNs topic có khớp registered App ID không? |
| iOS | `aps-environment` và push provider authentication/environment đúng không? |
| Cả hai | OS permission/notification settings và app lifecycle có giải thích kết quả không? |
| Cả hai | Có account switch/tenant logout khiến token routing bị stale không? |

Nếu app chỉ **không hiển thị banner ở foreground**, đó không mặc định là identity mismatch; Android/iOS có hành vi foreground presentation khác nhau. Nếu **token production được đăng ký vào staging backend**, đó là routing/config issue cần xử lý.

### 23.9. Runbook H — OAuth login callback bị lỗi sau đổi ID

1. Kiểm package/bundle identity của signed binary, không dựa tên app.
2. Đọc OAuth provider app/client registration và redirect allowlist.
3. Android: kiểm package + certificate fingerprint theo provider.
4. iOS: kiểm custom URL scheme hoặc Universal Link redirect, Team/Bundle config nếu provider dùng.
5. Kiểm state/nonce/PKCE, app lifecycle và callback của đúng account.
6. Sửa registration/config; **không tắt redirect validation hay token verification**.
7. Test logout/relogin/cold start, A→B và deep-link auth gate.

### 23.10. Runbook I — production app bị cài như ứng dụng mới

Nếu user có hai icon sau khi cập nhật:

- Xác định **installed package/bundle identifiers** của cả hai apps.
- So release history và signing/update identity; không chỉ nhìn icon.
- Xác định local data/outbox/assets còn ở app cũ hay đã sync vào backend.
- Dừng rollout nếu app mới vô ý được phân phối thay update.
- Không yêu cầu xóa app cũ trước khi bảo toàn pending drafts/ảnh và quyền.
- Tạo migration/support plan qua backend hoặc cơ chế nền tảng được phép; phân tích store/account effects.
- Khắc phục release targeting để future updates giữ app identity phù hợp.

**Không** “khôi phục” bằng cách copy tùy tiện database/Keychain từ sandbox ứng dụng khác nếu không có quyền và thiết kế migration.

### 23.11. Runbook J — CI report PASS nhưng upload sai bản

Nguyên nhân thường gặp: CI dùng expected package đọc từ artifact sai, upload workflow chọn app record theo tên hiển thị, cache trỏ AAB/IPA cũ, hoặc artifact bị rebuild sau QA.

1. Ghi QA-approved artifact SHA và uploaded artifact SHA.
2. So source SHA, variant/scheme, package/bundle ID, signer/profile.
3. Kiểm app record được chọn từ **independent approved mapping**.
4. Tìm bước ghi đè filename/copy/upload path và quyền publish.
5. Dừng/pause rollout nếu phát hành sai app hoặc có rủi ro dữ liệu.
6. Sửa CI validator không tautological và khóa artifact provenance.
7. Tạo RC mới, retest và review store state; không sửa report cũ cho đẹp.

### 23.12. Mẫu ticket điều tra

~~~text
Incident/change ID:
Scope: Android / iOS / both
Production or staging:
Approved package/Bundle ID:
Actual signed binary package/Bundle ID:
Store/developer record and account:
Android upload / app-signing signer refs OR iOS Team/App ID/profile:
Associated extensions/services affected:
Source SHA / artifact SHA-256 / CI job ID:
Observed failure and timestamp:
User/data/security impact:
Root cause and remediation:
Rebuilt candidate hash:
Retest evidence:
Rollout/incident decision, owner and review:
~~~

Không đưa credential/private cert keys, provider tokens hay ảnh người dùng vào ticket. Nếu lỗi đã dẫn tới **cross-tenant exposure**, kích hoạt incident response riêng và giữ bằng chứng theo chính sách thay vì chỉ tạo bug Gradle/Xcode.

### 23.13. Sau sự cố phải bổ sung kiểm tự động

Một fix tốt:

- Sai `applicationIdSuffix` → thêm test post-build AAB package + app record.
- Sai ASC Bundle ID → thêm test post-archive app/ASC exact match.
- Sai widget ID → kiểm mọi embedded `.appex` và App Groups.
- App Links sai signer → phân biệt Play upload vs delivered app signer.
- APNs/Firebase staging leak → kiểm service registration theo môi trường.
- Dữ liệu offline mất do đổi identity → bắt buộc old-install update path tests.

Runbook không chỉ nhằm xử lý một lần; **chuyển root cause thành một invariant có thể chạy trước release** mới giảm nguy cơ tái phát.

## 24. Checklist phát hành, tài liệu tham khảo và tổng kết

### 24.1. Checklist xác định đúng app record

- [ ] Release intent nêu rõ **production/staging/dev**, app identity và người phê duyệt.
- [ ] Google Play Console account và app record được chọn theo **exact package name**, không theo tên hiển thị.
- [ ] Apple Developer Team và registered explicit Bundle ID/App ID được xác nhận.
- [ ] App Store Connect app record được chọn theo **Bundle ID**, không chỉ SKU/app name.
- [ ] Android `applicationId` và iOS `CFBundleIdentifier` được ghi thành **hai trường độc lập**, dù chuỗi giống nhau.
- [ ] App title/display name/versionName/CFBundleShortVersionString không được dùng thay identity.
- [ ] Nếu là update, identity/ownership phù hợp với ứng dụng đã phát hành.
- [ ] Nếu chủ ý tạo app mới, product/data/privacy/support có **migration/release plan riêng**.
- [ ] Team ID/App ID prefix được kiểm theo Apple resources thực, không dựng bằng suy đoán.
- [ ] Các mappings từ CI tới store record nằm trong nguồn **được phê duyệt độc lập**.

### 24.2. Checklist Android/Google Play

- [ ] AGP `namespace` được phân biệt với `applicationId`.
- [ ] Selected Gradle variant/task đúng `productionRelease` hoặc variant được duyệt.
- [ ] `applicationIdSuffix`, flavors và build types không đưa `.debug/.staging` vào production.
- [ ] Android manifest cuối/AAB có **exact production package**.
- [ ] Play app record package name khớp **exact** với AAB package.
- [ ] Android versionCode/versionName nằm trong release plan, đủ ordering/uniqueness và store policy.
- [ ] Upload certificate được kiểm với **Play upload certificate record**.
- [ ] App-signing certificate dùng cho APK phân phối được kiểm với **Play app-signing record**.
- [ ] Không đòi upload/app-signing fingerprints giống nhau khi dùng Play App Signing có hai khóa.
- [ ] Với APK ngoài Play, đã kiểm signing/update path theo kênh **ngoài Play** riêng.
- [ ] Firebase `google-services` client/package/project mapping đúng environment.
- [ ] FCM device token/backend routing không trộn production/staging.
- [ ] Android App Links association có đúng package và fingerprint của **signer trên thiết bị**.
- [ ] Provider authorities không xung đột giữa app production/staging, có đúng URI grants.
- [ ] OAuth/Google Sign-In client, certificate fingerprints, redirect URI đúng.
- [ ] Billing products/entitlements thuộc đúng store app và được server xác minh.
- [ ] Release AAB/APK được **inspect và hash**, không chỉ nhìn source Gradle.
- [ ] Không dùng file rename hoặc package Kotlin refactor như một cách đổi distribution identity.

### 24.3. Checklist iOS/Apple Developer/App Store Connect

- [ ] `PRODUCT_BUNDLE_IDENTIFIER` resolved từ đúng scheme/configuration/target.
- [ ] Main archived `CFBundleIdentifier` khớp registered Bundle ID.
- [ ] ASC selected app record chứa **exact same Bundle ID**.
- [ ] Apple Developer Team và **App ID prefix** được kiểm bằng registration/profile thật.
- [ ] Explicit App ID được sử dụng khi capability yêu cầu; không giả wildcard hỗ trợ mọi tính năng.
- [ ] Signing certificate/profile đúng distribution type/Team/App ID và còn hiệu lực theo quy trình.
- [ ] Code-sign `application-identifier` và Team entitlements đúng target.
- [ ] `keychain-access-groups` đúng app/team/scope; không trộn token staging/prod.
- [ ] App Groups được cấp đúng cho host/widget/extension cần chia sẻ.
- [ ] Associated Domains entitlement và AASA association đúng App ID/domain/paths.
- [ ] `aps-environment`/APNs topic/provider auth đúng kênh và app.
- [ ] OAuth redirect `CFBundleURLTypes`/Universal Link, nonce/state/PKCE được test.
- [ ] App Store purchases/product verification gắn đúng app và backend.
- [ ] Widgets/notification/share extensions có **Bundle IDs riêng hợp lệ**, signing và entitlements đúng.
- [ ] Không bỏ qua embedded `.appex` khi main app identity đúng.
- [ ] iOS marketing/build versions hợp lệ và phù hợp ASC submission state.
- [ ] Xcode automatic signing không thay việc inspect final archive.
- [ ] Đọc **archived Info.plist**, entitlements và profile evidence khi phù hợp.
- [ ] Không giả mọi IPA/app từ store đều nhúng profile như local archive; dùng alternate approved evidence.
- [ ] Có device tests cho Keychain/notifications/Universal Links/OS lifecycle khi feature yêu cầu.

### 24.4. Checklist CI security và artifact provenance

- [ ] Release workflow/branch/source SHA được bảo vệ; PR không tin cậy không có production signing/upload rights.
- [ ] App identity expected lấy từ **approved manifest**, không từ binary đang kiểm.
- [ ] Android post-build AAB package được đối chiếu cả manifest lẫn Play app record.
- [ ] iOS post-archive Bundle ID được đối chiếu cả archived plist lẫn ASC/Apple registration.
- [ ] Signer fingerprints được gắn nhãn **upload/app-signing/developer distribution** theo role, không trộn.
- [ ] Every embedded target được kiểm identity/entitlements khi có.
- [ ] Backend/FCM/APNs/OAuth/domain associations được map theo production/staging.
- [ ] Hash SHA-256 được tính từ **final signed build**, source SHA và build job được lưu.
- [ ] QA tests gắn đúng artifact hash, không dùng report của RC trước.
- [ ] Nếu artifact bị sửa/signed lại, QA và provenance được đánh giá lại.
- [ ] Thiếu quyền đọc Play/ASC/Apple records → **BLOCKED**, không tự PASS.
- [ ] Pipeline không upload sai app record dù có quyền publish nhiều apps.
- [ ] Không log `.p12` private key, keystore password, Play service account private JSON hoặc ASC API private key.
- [ ] Store upload/build/processing state được ghi thực, không gọi upload success là published.
- [ ] Một identity mismatch bắt buộc **fail closed**, không fallback staging/production tự động.

### 24.5. Checklist quyền riêng tư và dữ liệu khi cập nhật

- [ ] Nếu là update, same app identity đúng và signing/update path được xác minh.
- [ ] Đã test **cài đè bản cũ** với DB/ảnh/outbox synthetic, không chỉ fresh install.
- [ ] Biên bản, revision, owner tenant, operation ID và staged originals còn nguyên trước ACK.
- [ ] Backend còn hỗ trợ client cũ theo API compatibility policy.
- [ ] Người dùng có phiên offline dài không bị buộc gỡ app khi còn pending data.
- [ ] Không dùng staging package/Bundle ID để truy cập private sandbox production bằng đường trái quyền.
- [ ] Keychain/Keystore/token migration hoặc reauth được xử lý an toàn khi đổi Team/capabilities.
- [ ] A logout/B login không trộn session, caches, late callbacks và worker ownership.
- [ ] Cross-tenant authorization được backend xác minh, **không** dựa client-reported app identifier.
- [ ] Push/media/links/logs không chuyển PII giữa production/staging.
- [ ] Nếu buộc đổi identity, có kế hoạch **backend-mediated migration/retirement** hợp lệ, có consent khi cần.
- [ ] Mọi phát hiện mất pending originals hoặc lộ cross-account là **NO GO/incident trigger**.

### 24.6. Checklist người giữ release gate

- [ ] `IDT-01..IDT-64` có status PASS/FAIL/BLOCKED/NOT_RUN/N/A đúng nghĩa.
- [ ] `DIST-01..DIST-16` đủ evidence links, release IDs, owner và review.
- [ ] Artifact và store app record đã so **ba nguồn độc lập**: intent, binary, provider record.
- [ ] Sai package/Bundle ID production không được chấp nhận như một residual exception.
- [ ] Các certificate/profile/entitlement mismatches đã được sửa và retest đúng channel.
- [ ] Embedded targets và identity-linked services đã có negative tests phù hợp.
- [ ] Marketing/build number/upload eligibility đúng, riêng biệt với identifier equality.
- [ ] Có kế hoạch staged rollout, monitoring và rollback/roll-forward theo khả năng nền tảng.
- [ ] Không có UNKNOWN/BLOCKED ở mandatory release identity gate.
- [ ] Release owner đã xác nhận **đúng store account/app record**, quyền publish và artifact cuối.
- [ ] Có runbook dừng rollout, incident response cho PII/cross-tenant, và cách khôi phục offline data.
- [ ] Không đánh dấu published khi store còn processing/review.

### 24.7. Bảng lựa chọn nhanh khi gặp lỗi

| Câu hỏi | Bước ưu tiên |
| --- | --- |
| Android AAB package khác Play record? | Dừng, kiểm `applicationIdSuffix`/variant, rebuild |
| Kotlin package khác applicationId? | Không mặc định lỗi; kiểm namespace/manifest/QA |
| AAB upload cert khác Play app-signing cert? | Phân biệt role; so đúng hồ sơ |
| Android App Links không verify? | Kiểm package + **delivered app signer** + assetlinks |
| Firebase/FCM token đi sai project? | Kiểm package registration và backend push routing |
| iOS CFBundleIdentifier khác ASC Bundle ID? | Dừng, sửa Xcode scheme/target, rearchive |
| Team đúng nhưng profile “doesn't include” App ID? | Kiểm registered Bundle ID/capabilities/prefix |
| App đúng nhưng widget/extension ID sai? | Inspect embedded `.appex`, sửa target/profile |
| APNs/Universal Links lỗi? | Kiểm topic/environment/entitlement/AASA |
| Staging App Group trong production IPA? | Dừng, sửa entitlements và test data isolation |
| App có hai icons sau update? | Kiểm app identity và sandbox, dừng nếu sai |
| Play/ASC query không có quyền? | BLOCKED, lấy evidence có thẩm quyền |
| Artifact bytes thay sau QA? | Hash mới, build candidate mới và retest |
| Có app transfer/đổi owner? | Theo workflow provider, review signing/services/data |
| User mất draft/ảnh sau identity migration? | Incident/repair plan, không gỡ app cũ vội |

### 24.8. Hồ sơ ký và phân phối tối thiểu

~~~text
Release version / candidate:
Environment: production or staging
Approved source SHA / build job / release owner:
Approved Android applicationId:
Approved Play app record / developer account:
Approved Android upload certificate reference:
Approved Play app-signing certificate reference:
Actual signed AAB package / version / SHA256:
Resolved Android provider authorities / App Links / FCM:

Approved iOS Bundle ID / Apple Developer Team:
Registered App ID and actual App ID prefix:
Approved ASC app record:
Actual archived CFBundleIdentifier / build / SHA256:
Actual code signing Team, profile, entitlements:
Embedded widget/notification/share Bundle IDs:
Approved APNs / Associated Domains / App Groups / Keychain:

Backend API / OAuth redirect / notification routing:
Old-app upgrade path and durable data tests:
IDT test matrix and DIST gates:
Store state and upload/build references:
GO / CONDITIONAL GO / NO GO / BLOCKED:
Approver / time / rollout and incident plan:
~~~

Không dùng **literal placeholder** `MUST_BE_MEASURED` cho artifact hash, app ID prefix hoặc approval trong release dossier thật. Nếu một value không kiểm được, ghi **UNKNOWN/BLOCKED** và giao owner xử lý.

### 24.9. Tài liệu tham khảo chính thức

Để xác minh các giới hạn thay đổi theo thời gian, hãy tham khảo hướng dẫn của nền tảng tại **thời điểm phát hành**, không lấy số version/chứng chỉ/Team ID synthetic của bài làm cấu hình thật:

- [Android Developers — Configure the app module](https://developer.android.com/build/configure-app-module)
- [Android Developers — Set the application ID](https://developer.android.com/build/configure-app-module#set-application-id)
- [Android Developers — Build variants](https://developer.android.com/build/build-variants)
- [Android Developers — Merge multiple manifest files](https://developer.android.com/build/manage-manifests)
- [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle)
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing)
- [Android Developers — App Links](https://developer.android.com/training/app-links)
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider)
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/)
- [Google Play Developer Publishing API](https://developers.google.com/android-publisher)
- [Firebase — Add Firebase to your Android project](https://firebase.google.com/docs/android/setup)
- [Firebase — Cloud Messaging](https://firebase.google.com/docs/cloud-messaging)
- [Apple Developer — Bundle ID](https://developer.apple.com/help/account/identifiers/register-an-app-id/)
- [Apple Developer — Certificates, Identifiers & Profiles](https://developer.apple.com/account/resources/)
- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/)
- [Apple Developer — Code signing](https://developer.apple.com/documentation/xcode/configuring-your-project-to-use-automatic-signing)
- [Apple Developer — Distribute your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases)
- [Apple Developer — Entitlements](https://developer.apple.com/documentation/bundleresources/entitlements)
- [Apple Developer — Supporting Associated Domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Apple Developer — Universal Links](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [Apple Developer — Push notifications](https://developer.apple.com/notifications/)
- [Apple Developer — App Groups](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.application-groups)
- [Apple Developer — App transfer](https://developer.apple.com/help/app-store-connect/transfer-an-app/overview-of-app-transfer/)
- [Google Digital Asset Links](https://developers.google.com/digital-asset-links)

**Giới hạn của tài liệu:** các link nhằm để người học **tự đối chiếu** API/tooling và policy; bài không khẳng định chúng đã được truy vấn/kiểm online trong lần soạn. Khi một link, cú pháp CLI, trường entitlement hoặc App Store/Play requirement thay đổi, phải cập nhật workflow bằng tài liệu **chính thức của chính target/version đang dùng**.

### 24.10. Tóm tắt ba vòng đối chiếu

~~~text
1. SOURCE → ARTIFACT
   Android applicationId / iOS PRODUCT_BUNDLE_IDENTIFIER
   resolve to final AAB/IPA identity, signed and hashed.

2. ARTIFACT → DEVELOPER/STORE
   AAB package == Play app-record package
   IPA CFBundleIdentifier == registered/ASC Bundle ID
   signing/profile/entitlements match authorized identities.

3. ARTIFACT → RUNTIME/SERVICES
   FCM/APNs, App/Universal Links, OAuth, App Groups,
   provider authorities, accounts, offline data and update path.
~~~

Nếu vòng 1 fail, sửa build target/variant. Nếu vòng 2 fail, kiểm developer/store account, signer/profile/registration. Nếu vòng 3 fail, kiểm service mapping và end-to-end behavior. **Không đảo vòng bằng cách sửa store record cho khớp artifact sai mục đích.**

### 24.11. Kết luận

**Ghi nhớ:** Trong Android, **`applicationId` đã resolve trong AAB/APK** phải trùng package name của **đúng Google Play app record**; `namespace` hoặc tên package mã Kotlin không thay thế identity này. Trong iOS, **`CFBundleIdentifier` của app đã archive** phải phù hợp **registered Bundle ID/App ID** và **App Store Connect app record**, cùng Team, provisioning profile, signing và entitlements đúng; widgets/extensions có identifiers riêng cần đối chiếu. **Upload key ≠ Play app-signing key** khi dùng Play App Signing; **Bundle ID ≠ App ID prefix + Bundle ID** trong Apple entitlement. Firebase/FCM, APNs, App Links/Universal Links, OAuth, App Groups và Keychain cũng phụ thuộc vào hồ sơ đăng ký của từng môi trường. Nếu identity hoặc hồ sơ phân phối không khớp, **dừng upload, sửa cấu hình nguồn, rebuild/sign, inspect và retest đúng artifact**; không đổi tên file, app label hay tăng version number để che sai lệch. Cuối cùng, giữ nguyên dữ liệu offline, xác thực quyền backend và chuẩn bị rollback/roll-forward phù hợp: **đúng identity là điều kiện cần để update đúng ứng dụng, nhưng tính an toàn của người dùng còn đòi dữ liệu và hành vi hoạt động đúng sau cập nhật.**
