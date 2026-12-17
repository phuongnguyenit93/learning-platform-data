# Quản lý version name, version code và build number

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **phiên bản sản phẩm hiển thị cho người dùng**, **mã định danh build phục vụ phân phối** và **danh tính ứng dụng** trên Android/iOS.
2. Giải thích chính xác vai trò của Android `versionName` và `versionCode`; iOS `CFBundleShortVersionString` và `CFBundleVersion`; hiểu các biến build `MARKETING_VERSION`/`CURRENT_PROJECT_VERSION`.
3. Thiết kế quy tắc đặt **marketing version** dễ đọc, đồng thời cấp **mã build không xung đột** giữa CI, release branches, hotfixes, stores và các kênh kiểm thử.
4. Đọc cấu hình `build.gradle.kts`, manifest cuối, Xcode build settings, `Info.plist`, ứng dụng đã đóng gói và xác minh version **trên binary thực tế**.
5. Lựa chọn chiến lược build number **tăng đơn điệu**, phân tích nhược điểm của cách nhúng major/minor/patch trực tiếp vào versionCode và cách dùng số commit, timestamp hay CI run number một cách an toàn.
6. Phân biệt việc **trùng số build, nhảy số, sửa/rebuild cùng commit, retry pipeline, rerun failed job** và release bị từ chối do identifier không hợp lệ hoặc đã sử dụng.
7. Tổ chức version cho **debug/release, flavors, applicationIdSuffix, build configurations, app extensions, widgets** mà không làm sai danh tính và dữ liệu của app production.
8. Xác định rõ phạm vi của **release tracks, staged rollout, TestFlight, internal testing**, đồng thời không giả số phiên bản tự bảo đảm khả năng quay về bản cũ.
9. Xây **version manifest** liên kết Git tag/commit, CI build ID, dependency locks, package/bundle ID, versionName/versionCode, marketing version/build number, signing và hash của artifact.
10. Thiết kế cơ chế **cấp số build nguyên tử** để hai pipelines song song/hotfix không cấp trùng, và kiểm invariant bằng unit/CI tests.
11. Hiểu khác biệt giữa **app version**, **OS version/API level/target SDK**, **backend API version**, **database schema version**, **migration version** và **protocol/capability version**.
12. Lập kế hoạch **tăng phiên bản khi sửa lỗi, thêm tính năng, phát hành beta/RC/hotfix**, phân biệt thông tin người dùng với metadata nội bộ.
13. Kiểm phiên bản trong ứng dụng để hỗ trợ debugging nhưng **không xem version do client tự khai là chứng cứ phân quyền hay tính toàn vẹn**.
14. Đánh giá việc nâng/giảm build khi người dùng có dữ liệu ngoại tuyến, token, tác vụ nền và các bản mobile cũ vẫn đang gọi backend.
15. Kiểm **version gate** trước khi publish: tính hợp lệ của strings/numbers, không trùng, tăng phù hợp, đúng bundle ID/applicationId, đúng ký và đúng candidate.
16. Thiết kế **rollback, roll-forward, staged rollout, version deprecation và forced update** có xem xét khách còn offline/không hỗ trợ OS mới.
17. Viết **ma trận kiểm thử 64 ca**, phân biệt PASS/FAIL/BLOCKED với kết quả store thực, và đưa ra quyết định chặn hay cho phép phát hành từ bằng chứng.
18. Giải một tình huống hai nhánh release chồng lấn, hoàn thành bài tập độc lập với dữ liệu khác, sử dụng checklist để vận hành CI/CD lâu dài.

Bài thuộc chương **Build và CI/CD** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền, đồng thời xem xét giải pháp đa nền tảng. Trong bối cảnh đó, quản lý version **không chỉ là đặt con số trên màn hình About**. Nó điều khiển việc hệ điều hành/store nhận bản cập nhật, QA xác định đúng binary, server giữ khả năng tương thích và nhóm vận hành có thể truy vết sự cố đến đúng source và signing.

> **Nguyên tắc:** Một release có hai mối quan tâm độc lập: **người dùng đang dùng phiên bản sản phẩm nào** và **store/CI đang phân phối chính xác build nào**. Không dùng một giá trị cho cả hai mục đích nếu chúng có quy tắc thay đổi khác nhau. Số build hợp lệ không chứng minh bản mới an toàn để cập nhật dữ liệu.

## 1. Bài toán thực tế: hai nhánh phát hành chồng lấn

### 1.1. FieldInspection Mobile

**FieldInspection Mobile** có ứng dụng Android Kotlin và iOS Swift. Kỹ thuật viên đăng nhập, tạo biên bản, chụp ảnh hiện trường, lưu ngoại tuyến và đồng bộ bằng worker khi có mạng. Nhóm vừa chuẩn bị bản chức năng **2.5.0** trên nhánh chính, vừa phải phát hành **hotfix 2.4.1** cho bản **2.4.0** đang production.

Trong một ngày có thể xảy ra:

1. Production đang phân phối `2.4.0`.
2. Pipeline của `2.5.0-rc1` tạo build nội bộ.
3. Khách báo lỗi ảnh và nhóm tạo `2.4.1-rc1` từ nhánh hotfix cũ.
4. QA yêu cầu rebuild hotfix khi sửa thêm một test case.
5. Sau đó nhóm lại tạo `2.5.0-rc2`.

Nếu CI tự ghép `major.minor.patch` thành versionCode, một hotfix **2.4.1** có thể có **mã số thấp hơn** bản thử **2.5.0** đã được tải lên một track. Nếu mỗi branch dùng bộ đếm riêng, hai pipelines có thể cấp **cùng versionCode** cho **cùng applicationId**. Tương tự iOS build numbers và marketing versions cần theo dõi đúng phạm vi store/version.

### 1.2. Bộ dữ liệu xuyên suốt (toàn bộ là synthetic)

| Trường | Giá trị dùng trong bài | Giải thích |
| --- | --- | --- |
| Run | `run-version-042` | Dữ liệu giả định, không phải release đã triển khai |
| Module | `MOBILE_APPLICATION_DEVELOPMENT` | Android và iOS cùng sản phẩm |
| Android production application ID | `com.example.fieldinspection` | Placeholder, không phải package đang sở hữu |
| Android non-production application ID | `com.example.fieldinspection.dev` | Ứng dụng tách biệt |
| iOS production bundle ID | `com.example.fieldinspection` | Placeholder, namespace độc lập với Android |
| iOS non-production bundle ID | `com.example.fieldinspection.dev` | Có signing/entitlements riêng |
| Production marketing version | `2.4.0` | Người dùng thấy trên cả hai nền tảng |
| Android versionCode đã phát hành | **420100** | Mã build do bộ cấp phát trung tâm cấp |
| iOS CFBundleVersion đã phát hành | **310** | Build number minh họa |
| Nhánh feature | `release/2.5.0` | Release candidate chưa ship production |
| Nhánh hotfix | `hotfix/2.4.1` | Sửa bản sản phẩm đang phát hành |
| Backend | `api-v1 + api-v2` | Cửa sổ tương thích giả định |
| Database local | `schema 6` (production) | Bản mới có thể migrate schema 7 |
| Tenant và tài khoản | `TENANT-NORTH/INSPECTOR-A`, `TENANT-SOUTH/INSPECTOR-B` | Kiểm dữ liệu không lẫn scope |
| Upload chờ xử lý | `OP-704-1`, biên bản `INSP-704` | Giữ nguyên khi nâng app |
| Ngày kịch bản | **15/12/2026** | Ngày cố định của ví dụ, không phải log thực |

**Không có PRACTICE_CONTEXT riêng được cung cấp.** Mọi IDs, số build, nhánh, mã ứng dụng, người dùng và tình huống trong bài là **dữ liệu tổng hợp minh họa**, không được dùng để khai báo một phiên bản trên store thật hay suy ra chính sách store hiện hành.

### 1.3. Câu hỏi cần trả lời

- Nếu **versionName = 2.4.1** nhưng **versionCode = 420103**, có hợp lý không?
- Nếu build `2.5.0-rc1` đã dùng 420101, liệu bản `2.4.1` có thể dùng **420102** để cập nhật những người đang ở 420100 không?
- Làm sao tránh hai pipeline cùng yêu cầu 420102?
- Với iOS, bản `2.4.1` build 313 khác marketing version thế nào so với `2.5.0` build 311?
- QA có thể xác nhận “đã test RC” nếu pipeline **build lại** từ cùng commit nhưng cấp code khác, thay dependencies hoặc signing config không?
- Nếu một thiết bị đã cài bản nội bộ **2.5.0/schema 7**, có an toàn khi cài hotfix **2.4.1/schema 6** dù có versionCode cao hơn không?

Các câu trả lời dẫn đến **policy tách marketing version, release build number và compatibility/migration**, thay vì một công thức số duy nhất.

## 2. Bốn định danh dễ nhầm lẫn

### 2.1. Khung so sánh Android và iOS

| Mục đích | Android | iOS | Có hiển thị người dùng không? |
| --- | --- | --- | --- |
| Danh tính ứng dụng | `applicationId` / package name của ứng dụng đã phân phối | `CFBundleIdentifier` / Bundle ID | Thường không |
| Phiên bản sản phẩm | `versionName` | `CFBundleShortVersionString` (Marketing Version) | Thường có |
| Định danh build/phát hành | `versionCode` | `CFBundleVersion` (Build Number) | Chủ yếu kỹ thuật; có thể hiển thị trong About |
| Hệ điều hành tối thiểu/mục tiêu | `minSdk`, `targetSdk`, `compileSdk` | Deployment Target, Xcode/iOS SDK | Không phải app version |

**Quan trọng:** `versionName` và `CFBundleShortVersionString` không phải cùng một trường kỹ thuật; chúng là **hai cơ chế nền tảng khác nhau phục vụ khái niệm marketing version gần tương đương**. `versionCode` là **số nguyên**, còn `CFBundleVersion` được lưu dưới dạng **chuỗi có cú pháp version/build number** theo Apple; không đồng nhất kiểu dữ liệu.

### 2.2. Phiên bản sản phẩm: “Người dùng nhìn thấy gì?”

Một màn About có thể hiển thị **FieldInspection 2.4.1 (Android build 420103)** hoặc **FieldInspection 2.4.1 (iOS build 313)**. Người dùng có thể dùng `2.4.1` để biết tính năng và sửa lỗi đã nhận; đội hỗ trợ dùng **build code/number** và artifact ID để xác định chính xác bản binary.

Không yêu cầu marketing version phải thay đổi ở mỗi lần chạy CI hoặc mỗi bản phát hành nội bộ; hai RC có thể cùng `2.4.1` nhưng build number khác. Ngược lại **một build không nên bị gắn lại vào versionName khác** sau khi đã ký/test vì truy vết sẽ sai.

### 2.3. Build identity: “Những byte nào đã được build?”

Ngay cả khi cùng Git commit, hai lần build có thể khác do build number, dependencies được resolve lại, env var, compiler, timestamp, ký hoặc configuration. Vì vậy build identity nên có:

~~~text
platform: android | ios
application_id_or_bundle_id: ...
marketing_version: 2.4.1
platform_build_identifier: 420103 | 313
source_commit: <full commit SHA from CI>
dependency_lock_revision: <commit or hash>
build_pipeline_run: <CI run ID>
build_configuration: release
artifact_sha256: <computed hash>
signing_identity_fingerprint_or_reference: <non-secret identifier>
~~~

Đây là **hồ sơ phải lấy từ build thực**, không được tự điền hash trong release report. Hash APK/AAB/IPA không nhất thiết bằng hash các bytes mà store xử lý và phát cho thiết bị; cần liên kết bằng provenance và store publishing records.

### 2.4. Cùng marketing version không đồng nghĩa cùng chức năng tuyệt đối

Android và iOS có thể phát hành `2.4.1` ở các ngày khác nhau, có patch platform-specific hoặc chênh lệch cấu hình OS. **Không** kết luận “Android 2.4.1 = iOS 2.4.1” về binary, entitlement, API behavior hay data schema. Nếu đội muốn giữ một **release train** chung, phải mô tả rõ:

- Những user-facing changes giống nhau.
- Các nền tảng/OS được hỗ trợ.
- Platform-specific fixes/known limitations.
- Backend API capabilities mà từng bản yêu cầu.
- Build IDs/QA evidence khác nhau của Android và iOS.

### 2.5. Không đổi danh tính ứng dụng để sửa số build

Trên Android, `applicationId` là một phần của danh tính phân phối/cài đặt; trên iOS, Bundle ID cùng signing/distribution identity xác định ứng dụng. Nếu đổi chúng khi hotfix, hệ điều hành/store có thể coi là **ứng dụng khác**, không cập nhật cùng app/data sandbox như mong muốn. **Version collision không được sửa bằng cách đổi package ID production**.

Tách `.dev`/`.staging` app ID/bundle ID **có chủ đích** cho môi trường thử là hợp lý, nhưng chúng là các ứng dụng độc lập, có cấu hình deep link, push, Keychain/Keystore, entitlement và backend riêng.

## 3. Android versionName và versionCode

### 3.1. versionName là chuỗi cho người dùng

`versionName` thường dùng dạng `major.minor.patch`, ví dụ `2.4.1`. Android không bắt nó đóng vai trò bộ đếm phân phối, và hệ thống cập nhật không nên dựa vào việc tự parse chuỗi này để quyết định version mới hơn. Tên có thể mang suffix nội bộ, nhưng format kênh store/display phải theo chính sách đội và kiểm khả năng được chấp nhận.

### 3.2. versionCode là số thứ tự build dùng khi phân phối

`versionCode` là giá trị số dùng để phân biệt trình tự APK/AAB updates cho **cùng applicationId**. Store yêu cầu mã phù hợp ràng buộc của kênh phát hành, không tái sử dụng một mã đã dùng ở phạm vi không cho phép; **đừng giả upload lại cùng code sẽ thay artifact cũ**. Google Play có giới hạn numeric và quy tắc publishing cụ thể; kiểm tài liệu đang áp dụng cho target release thay vì chỉ dựa vào một con số trong bài.

Ví dụ:

| Bản | versionName | versionCode | Diễn giải |
| --- | --- | ---: | --- |
| Production | `2.4.0` | **420100** | Đã phát hành, không đổi mã |
| Internal feature RC | `2.5.0` | **420101** | Số mới, chưa phải production |
| Hotfix RC1 | `2.4.1` | **420102** | Số mới sau RC feature |
| Hotfix RC2 | `2.4.1` | **420103** | Rebuild có bản sửa, số mới |
| Feature RC2 | `2.5.0` | **420104** | Cấp sau hotfix, không quay lui |

Điểm chính: **versionCode không bắt buộc chứa marketing version**, nên `2.4.1` có versionCode **lớn hơn** một `2.5.0` RC được cấp trước. Đây là thiết kế **bộ đếm trung tâm**, không có nghĩa store tự động coi 2.4.1 là bản business feature mới hơn 2.5.0.

### 3.3. Version code tăng không bảo đảm cập nhật an toàn

Một thiết bị cài **2.5.0 RC/schema 7** có thể gặp vấn đề nếu chuyển sang **2.4.1 hotfix/schema 6**, dù numeric versionCode mới cao hơn. Cần xét:

- Store/track có cho thiết bị nhận build đó trong cấu hình phát hành thực không.
- Database migrations/downgrade compatibility.
- Feature flags và backend API protocol của từng binary.
- Signing identity và app installation path.
- Test cohorts (tránh thử hai release trains xung đột trên cùng thiết bị mà không có kế hoạch).

**Phân phối được != tương thích dữ liệu**. Thiết kế track/cohort và release migration phải ngăn **downgrade logic** dù build number tăng.

### 3.4. Android Gradle Kotlin DSL: giá trị cho production

~~~kotlin
// app/build.gradle.kts — illustrative; plugin/toolchain details omitted.
android {
    namespace = "com.example.fieldinspection"

    defaultConfig {
        applicationId = "com.example.fieldinspection"
        minSdk = 26               // Example support policy
        targetSdk = 35            // Example, NOT a current store requirement
        versionCode = 420103
        versionName = "2.4.1"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
        }
        getByName("release") {
            isDebuggable = false
        }
    }
}
~~~

Đây là **đoạn minh họa, không phải cấu hình build đầy đủ**. Các số `minSdk/targetSdk` chỉ là ví dụ và không khẳng định chính sách Play hiện hành. Android Gradle plugin version có thể thay đổi cú pháp và variant configuration. Debug có applicationId `com.example.fieldinspection.dev`, nên không phải update production app; cần deep links, Firebase/push config, signing và backend test riêng.

### 3.5. versionNameSuffix không làm versionCode tự tăng

`versionNameSuffix = "-dev"` làm string trở thành `2.4.1-dev` cho debug variant; **không tự cấp một code mới**. Nếu debug dùng applicationId khác, việc trùng code với production có thể không xung đột phân phối trực tiếp do hai apps khác nhau. Nhưng với hai variants **cùng applicationId** và cùng kênh upload, trùng `versionCode` có thể thành lỗi release.

Không áp suffix `-rc1` cho production store theo thói quen mà không xem quy tắc publishing và thông điệp người dùng. RC có thể được đánh dấu **trong internal release metadata** trong khi final marketing version vẫn `2.4.1`.

### 3.6. AAB, APK splits và multiple APK

App Bundle phân phối có thể được store sinh ra APKs cho từng thiết bị; số versions/splits do toolchain và store xử lý. Với **multiple APK** phân phối cho cùng app, có thể cần quy hoạch versionCode để selection/ordering đúng theo policy. Đừng thiết kế “mỗi ABI flavor tự cấp code bằng branch counter” mà không xét giới hạn, matching devices, versionCode ordering và các kênh dùng chung package.

Điều cần kiểm trên **artifact thực** là resolved package ID/versionCode/versionName/target SDK/signing, không chỉ code trong `defaultConfig`. Store có thể nhận AAB nhưng users cài APK splits; cần ghi nguồn từ release artifact đến distribution.

### 3.7. Android OS API level không phải versionCode

`compileSdk`, `targetSdk`, `minSdk` là cấu hình tương thích hệ điều hành; chúng **không thay** `versionCode` hoặc `versionName`. Đổi target SDK có thể kích hoạt behavior changes về quyền, notifications, background work và storage mà không đổi marketing version của app. Tuy vậy **mọi artifact phát hành mới** vẫn cần mã build phù hợp với store và CI policy.

## 4. iOS marketing version và build number

### 4.1. CFBundleShortVersionString

`CFBundleShortVersionString` là **marketing/release version** hiển thị cho người dùng và App Store Connect theo hợp đồng của Apple, thường dạng `2.4.1` với các thành phần số phân tách bằng dấu chấm. Trong Xcode, build setting `MARKETING_VERSION` thường được tham chiếu bởi `Info.plist`.

Không tùy ý đưa `-beta`/`-rc` vào giá trị store-facing này mà không kiểm cú pháp được Apple cho phép. Beta/RC nên được quản lý qua **TestFlight/build number/release metadata** phù hợp; version string theo policy và validation của App Store Connect.

### 4.2. CFBundleVersion

`CFBundleVersion` là **build number** bên trong bundle; thường cấu hình bằng `CURRENT_PROJECT_VERSION` trong Xcode. Apple quy định cú pháp/quan hệ tăng số theo release/version và việc tải build lên App Store Connect; **kiểm tài liệu hiện hành cho target** và không trùng số ở phạm vi mà portal yêu cầu.

Khác Android `versionCode` là số nguyên, CFBundleVersion được lưu dưới dạng **chuỗi** (thường `"313"` hoặc số phân đoạn tương thích quy tắc). Đừng làm phép toán so sánh bằng **lexicographic string**: `"100"` có thể được sắp xếp sai so với `"99"` nếu so chuỗi đơn giản.

### 4.3. Xcode build settings + Info.plist

Một cấu hình dự án:

~~~text
MARKETING_VERSION = 2.4.1
CURRENT_PROJECT_VERSION = 313
PRODUCT_BUNDLE_IDENTIFIER = com.example.fieldinspection
~~~

Trong `Info.plist` có thể dùng:

~~~xml
<key>CFBundleIdentifier</key>
<string>$(PRODUCT_BUNDLE_IDENTIFIER)</string>
<key>CFBundleShortVersionString</key>
<string>$(MARKETING_VERSION)</string>
<key>CFBundleVersion</key>
<string>$(CURRENT_PROJECT_VERSION)</string>
~~~

**Những values là minh họa**, không phải hướng dẫn sửa trực tiếp `Info.plist` mỗi lần. Một số Xcode project quản lý Info.plist theo build settings/generated Info.plist; hãy kiểm **giá trị được resolve trong archive/IPA**. Khi project chứa extension/watch app, xác minh version/build combinations đáp ứng packaging/distribution requirements tương ứng; không giả mọi target tự đồng bộ.

### 4.4. Bảng minh họa iOS

| Kênh/nhánh | Marketing Version | Build Number | Ghi chú |
| --- | --- | ---: | --- |
| Production hiện tại | `2.4.0` | **310** | Build đã phát hành |
| Feature RC1 (nội bộ) | `2.5.0` | **311** | Số mới, version khác |
| Hotfix RC1 (nội bộ) | `2.4.1` | **312** | Build hotfix, không trùng |
| Hotfix RC2 | `2.4.1` | **313** | Cùng marketing version, build mới |
| Feature RC2 | `2.5.0` | **314** | Số mới cho nhánh feature |

Trong ví dụ, nhóm **chủ ý dùng bộ đếm tăng toàn cục** cho iOS để đơn giản hóa quản lý CI, dù phạm vi Apple yêu cầu tăng có thể được định nghĩa theo marketing version/build upload workflow. **Đây là policy nội bộ chặt hơn**, không có nghĩa mọi App Store Connect workflow đều yêu cầu build number tăng toàn cục qua mọi marketing version. Khi phát hành thực, thứ tự marketing versions giữa các tracks và khả năng update/downgrade vẫn phải được xét riêng.

### 4.5. TestFlight và App Store Connect

TestFlight có khái niệm build, nhóm thử nghiệm, thông tin phiên bản/expiry và trạng thái xử lý. Việc upload một archive mới cần version/build metadata đáp ứng App Store Connect constraints, signing/entitlements và API publishing flow. **Một build number đã dùng không thể được tái sử dụng tùy tiện để thay bytes build khác**.

Không đồng nhất TestFlight build với production store version: một build có thể đã được test nội bộ nhưng chưa được phê duyệt/chọn để đưa production. Theo dõi chính xác **uploaded build ID, internal/external testing availability, final submission và app review status**.

### 4.6. iOS bundle identity và extensions

Giữ Bundle ID production ổn định khi cập nhật, dùng IDs riêng có kế hoạch cho dev/staging. Widgets, share extension, notification service extension và watch targets có **bundle IDs, version metadata, entitlements** riêng cần được kiểm về tính tương thích với containing app và store validation. Việc đổi bundle ID để “sửa trùng build number” có thể tách sandbox/keychain access groups và làm user tưởng đây là app khác.

### 4.7. Không “đặt build number lớn” để vượt mọi kiểm duyệt

Chọn `CFBundleVersion=999999` không sửa được lỗi signing, syntax, bundle ID, bundle relationship, marketing version chronology hoặc binary rejection. Hệ thống cấp phát cần có **giới hạn/validation và tính truy vết**, không dùng số cực lớn để tránh xung đột trước mắt.

## 5. Quy ước marketing version và chính sách thay đổi

### 5.1. Marketing version gắn với nội dung sản phẩm

Một đội có thể chọn quy ước **MAJOR.MINOR.PATCH** lấy cảm hứng từ Semantic Versioning, nhưng phải xác định **public contract** là gì: đối với app dành cho người dùng, thay đổi giao diện, dữ liệu, khả năng hỗ trợ và backend có thể không khớp chính xác quy tắc SemVer của thư viện API. Vì vậy đây là **quy ước release nội bộ**, không phải cam kết mọi app đều phải dùng SemVer.

| Tình huống | Bản cũ | Bản mới gợi ý | Lý do |
| --- | --- | --- | --- |
| Sửa bug nhỏ, không đổi tính năng công khai | `2.4.0` | `2.4.1` | Patch theo policy |
| Thêm một feature tương thích | `2.4.1` | `2.5.0` | Minor theo policy |
| Phá hợp đồng dữ liệu/UX được công bố | `2.5.0` | `3.0.0` | Major nếu thật sự là thay đổi lớn |
| Rebuild cùng hotfix trước khi ship | `2.4.1` | **Giữ `2.4.1`** | Chỉ đổi build identifier |
| Thay CI runner không đổi binary behavior | `2.4.1` | Có thể giữ `2.4.1` | Release metadata/build mới nếu phân phối |
| Phát hành sửa lỗi bảo mật không thêm UI | `2.4.1` | `2.4.2` nếu là release kế tiếp | Vẫn cần marketing/release notes |

**Không suy** số marketing version lớn hơn đồng nghĩa an toàn hơn hoặc có nhiều tính năng hơn trên mọi platform; cần release notes và supported API capabilities.

### 5.2. Tách trạng thái phát hành khỏi version string

Ba dữ liệu khác nhau:

~~~text
marketing_version = 2.4.1
release_stage = INTERNAL_RC / TESTFLIGHT / PRODUCTION
candidate_iteration = rc2
~~~

Android `versionName` của bản nội bộ có thể mang suffix để QA phân biệt tùy kênh/config, nhưng iOS `CFBundleShortVersionString` phải tuân định dạng Apple. Tốt nhất CI/release manifest quản `release_stage`/`candidate_iteration` riêng, không cố nhét mọi thông tin vào store-facing version.

### 5.3. Marketing version giữa hai nền tảng

Nhóm sản phẩm có thể muốn cả Android và iOS cùng hiển thị `2.4.1` cho cùng đợt sửa lỗi. Nhưng:

- Android có thể được review/published sớm hơn iOS.
- Một fix chỉ áp dụng iOS có thể ra dưới `2.4.2` trên iOS, không buộc Android phải giả tăng version.
- Một đợt rollout dừng trên Android nhưng đã ra trên iOS không nên bị che trong dashboard.
- Release train có thể chung `release_id` nhưng **build IDs, signing, store states và QA tests** là riêng.

Không biến "cross-platform version alignment" thành yêu cầu phải phát hành code chưa kiểm chỉ để hai chuỗi hiển thị giống nhau.

### 5.4. Pre-release và build metadata

SemVer có khái niệm prerelease `2.5.0-rc.1` và build metadata `2.5.0+build.42`. Đây là cú pháp của **SemVer**, không mặc định hợp lệ cho **iOS marketing version** hoặc cho mọi console/store workflow. Khi áp dụng:

1. Chọn string người dùng/store chấp nhận.
2. Ghi `rc_iteration`, Git tag và CI build ID trong manifest.
3. Dùng versionCode/CFBundleVersion phù hợp cho candidate có phân phối.
4. Không tạo hai artifacts khác bytes nhưng ghi **cùng bộ release identifiers** trên cùng kênh.

### 5.5. Version policy cần viết thành một trang

~~~yaml
# Pseudodata for a policy example, not a deployment config.
marketing_version_format: "MAJOR.MINOR.PATCH"
android:
  display: "versionName"
  distribution: "versionCode"
  build_allocator_scope: "production applicationId across all tracks"
ios:
  display: "CFBundleShortVersionString"
  distribution: "CFBundleVersion"
  internal_policy: "monotonic build numbers across release trains"
release:
  source_of_truth: "signed release manifest + allocation registry"
  prohibit_reuse_after_upload: true
  promote_verified_artifact_without_unreviewed_rebuild: true
hotfix:
  allocate_new_codes_even_from_older_branch: true
  require_data_compatibility_check: true
~~~

Đây không phải chính sách Apple/Google được áp dụng cho mọi app. Mỗi trường phải được đối chiếu với **quy định store thật, hạn chế numeric và cách team đang upload**.

## 6. Chọn chiến lược cấp số build

### 6.1. Một bộ đếm nguyên tử cho từng phạm vi phân phối

Chiến lược đơn giản, dễ audit: hệ thống trung tâm trả `nextCode` tăng đơn điệu và ghi lại **app identity + platform + allocation purpose**. Với Android production `com.example.fieldinspection`, mọi nhánh/kênh dùng chung **một bộ đếm** để tránh đụng `versionCode`. Với iOS team chọn **global increasing build number** cho cùng bundle ID để đơn giản; đây là policy nội bộ, không phải cách Apple buộc tất cả app phải sử dụng.

**Cần tách các namespaces**: ứng dụng `.dev` có thể dùng bộ đếm khác; Android và iOS cũng dùng bộ đếm/giới hạn và cú pháp riêng. Không dùng một integer giống nhau rồi mặc định nó có ý nghĩa hệ thống ở cả hai store.

### 6.2. Một pipeline có thể cần nhiều lần cấp số

Với CI:

| Tác vụ | Cấp số mới? | Vì sao |
| --- | --- | --- |
| Lint/unit tests không đóng gói artifact phân phối | Không nhất thiết | Không cần store identifier |
| Local debug build `.dev` | Tùy policy riêng | Namespace khác production |
| Internal Android AAB để upload Play track | **Có**, khi cần unique versionCode | Build mới có bytes khác |
| iOS archive để upload TestFlight | **Có**, theo uniqueness/ordering policy | Build number gắn upload |
| Retry upload **chính xác cùng artifact** | Không cấp lại nếu workflow cho phép | Idempotent publishing; store state cần kiểm |
| Rebuild từ cùng commit nhưng với môi trường khác | **Có nếu phân phối build mới** | Artifact mới không được giả chính là build trước |
| Fix source để tạo RC2 | **Có** | RC2 là binary khác |
| Promotion từ track testing lên production **cùng artifact đã kiểm** | Không tự rebuild | Preserve provenance và release identity |

Nếu upload thất bại sau khi số được cấp, mã đó có thể được đánh dấu **reserved/consumed** thay vì tự trả về kho. Có thể chấp nhận **gaps** trong sequence; tính liên tục tuyệt đối không phải mục tiêu nếu đánh đổi an toàn cấp phát.

### 6.3. Vì sao không dùng số commit làm mã duy nhất?

Các cách tự suy mã:

- **Git commit count:** thay đổi khi checkout shallow history, rewrite history, clone repo khác hoặc branch không có cùng ancestor.
- **CI run number:** có thể chỉ tăng trong phạm vi workflow/repository, không toàn store/app; retry/matrix jobs/restore run counters có thể gây duplicate.
- **Timestamp theo giây:** hai jobs có thể bắt đầu cùng giây; timezone/clock drift và giới hạn số lớn.
- **SemVer packing:** mã có thể giảm khi phát hotfix từ branch cũ sau release train mới.
- **Short Git SHA parse integer:** không monotonic, có nguy cơ collision/overflow.

Chúng có thể dùng làm **debug/provenance metadata**; không mặc định hợp lệ làm store build sequence. Nếu dùng CI run number, phải chứng minh **phạm vi tăng, dải giá trị, uniqueness dưới concurrency và bất biến trên mọi track/app identity**.

### 6.4. Cẩn thận với công thức “major/minor/patch/build”

Giả sử một team đề xuất:

\[
\mathrm{code}=10^6\cdot\mathrm{major}
+10^4\cdot\mathrm{minor}
+10^2\cdot\mathrm{patch}
+\mathrm{attempt}.
\]

Với các thành phần giới hạn giả định `minor ≤ 99`, `patch ≤ 99`, `attempt ≤ 99`, công thức **chỉ giữ thứ tự marketing version nếu các dải không tràn**. Ví dụ:

\[
\begin{aligned}
\mathrm{code}(2.4.1,\mathrm{attempt}=1)&=2\,040\,101,\\
\mathrm{code}(2.5.0,\mathrm{attempt}=1)&=2\,050\,001.
\end{aligned}
\]

Nếu `2.5.0` RC đã được phân phối cho một cohort rồi cần hotfix `2.4.1`, code **2.040.101 nhỏ hơn 2.050.001**. Đó có thể cản trở cập nhật những client đã nhận build lớn hơn, và dù cấp một attempt cao, dải attempt nhỏ cũng không giải quyết. **Không** ép các con số tràn giới hạn của store chỉ để vá logic.

### 6.5. Dải code và numeric overflow

Android versionCode có ràng buộc kiểu số, Store cũng có upper limit; khi dùng long APIs để đọc code không có nghĩa Gradle/Play cho phép arbitrary 64-bit build code. Với iOS `CFBundleVersion`, cần xác thực cú pháp và ordering theo chính sách Apple, không giả một integer vô hạn là hợp lệ. Vì thế bộ cấp phát cần kiểm **max/format**, cảnh báo trước khi cạn dải, không fallback thành 1 hoặc tái sử dụng mã cũ.

### 6.6. Hai pipelines song song: một phép kiểm race

~~~mermaid
sequenceDiagram
    participant H as Hotfix pipeline
    participant F as Feature pipeline
    participant R as Atomic version registry
    H->>R: Reserve build for hotfix/2.4.1
    F->>R: Reserve build for release/2.5.0
    R-->>H: android=420102, reservation=H
    R-->>F: android=420103, reservation=F
    H->>H: Build signed candidate from H SHA
    F->>F: Build signed candidate from F SHA
    H->>R: Bind artifact hash + status
    F->>R: Bind artifact hash + status
~~~

**Đây là mô hình**, không là API registry cụ thể. Nếu hai jobs cùng yêu cầu `420102` từ một shared file mà không lock/transaction, có thể sinh race; cần **atomic increment/transactional reservation** ở một dịch vụ hoặc pipeline có serial critical section thật.

### 6.7. Idempotency của việc cấp số khác idempotency upload

Cần phân biệt:

1. **Allocation:** cùng request/retry do timeout có thể lấy lại cùng reservation **nếu đó đúng cùng build attempt chưa thay đổi**, hoặc một allocation mới nếu đã tạo artifact khác.
2. **Build:** tạo binary từ source/config/version code cố định; kết quả phải gắn hash.
3. **Publishing:** kiểm build number/version đã được store chấp nhận/chưa; retry **đúng file** nếu workflow và store hỗ trợ, không upload file khác dưới cùng mã.
4. **Promotion:** di chuyển/đưa chính release candidate đã được QA xác minh sang kênh khác theo khả năng nền tảng, không silently rebuild.

Nếu hệ thống cấp phát idempotent nhưng không ràng buộc **source SHA/config/artifact**, kẻ hoặc lỗi CI có thể sử dụng lại reservation cho code khác. Registry phải ghi snapshot và không cho gán lại metadata tùy tiện.

## 7. Registry cấp mã an toàn khi CI chạy song song

### 7.1. Một record cần chứa gì?

~~~text
application_identity
platform = ANDROID | IOS
environment = PRODUCTION | DEV
release_train_id
branch / source_sha
marketing_version
build_identifier
allocation_id / idempotency_key
allocated_at_utc
build_job_id
status = RESERVED | BUILT | UPLOADED | PROMOTED | ABANDONED
artifact_sha256 (when built)
store_upload_id (when available)
~~~

**Uniqueness scope** phụ thuộc nền tảng/store, nhưng registry có thể chọn policy **chặt hơn**: với một production application identity, không bao giờ cấp trùng integer Android code; với một iOS bundle identity, cấp numeric build strings tăng theo policy team và validate release version scope. Nếu dùng nhiều app IDs, có thể tách counters mà vẫn log đủ store account/team identity.

### 7.2. Pseudocode transaction cấp mã

~~~text
allocateBuild(request):
    assert requester has release-build permission
    assert request.appIdentity and platform are approved
    assert marketingVersion matches release policy

    begin transaction
      existing = findAllocation(request.idempotencyKey)
      if existing exists:
          assert existing.sourceSha == request.sourceSha
          assert existing.appIdentity == request.appIdentity
          assert existing.marketingVersion == request.marketingVersion
          return existing      # same immutable reservation only

      lock counter row for (platform, appIdentity)
      number = counter.nextValue
      assert number satisfies platform numeric/format constraints
      counter.nextValue = number + 1
      insert immutable allocation with unique number and request fields
    commit transaction

    return allocation
~~~

Đây là pseudocode transactional, **không phải SQL chạy được trên mọi DB**. Nếu dùng PostgreSQL row lock/sequence, Redis atomic counter, transactional key-value store hay CI concurrency lock, phải kiểm semantics của công cụ thật. Đồng thời cần **unique constraints**, không dựa vào "check then insert" ngoài transaction.

### 7.3. Cấp số và build phải có quyền khác nhau

Không cho một PR từ fork không tin cậy tự dùng production signing/publishing token chỉ vì cần `versionCode` cho unit tests. Mô hình đề xuất:

- Pull request tests: build debug/non-production namespace, **không** được cấp production release reservation.
- Protected branch/release workflow: service identity được cấp quyền allocate production identifiers.
- Signing/publish: nằm ở bước bảo vệ riêng, yêu cầu conditions/approvals.
- Registry: có audit log ai cấp mã, cho source SHA nào.

**Build number registry là tài nguyên vận hành**, không phải nơi lưu private signing key; không ghi secrets vào manifest hay log cấp số.

### 7.4. Rerun, retry và trạng thái bất định

| Sự kiện | Hành vi an toàn |
| --- | --- |
| CI request bị timeout trước nhận response | Retry cùng idempotency key; query reservation đã tạo |
| Job build fail trước khi có artifact | Giữ/gắn trạng thái ABANDONED; số gap được chấp nhận |
| Cùng attempt được retry sau lỗi mạng | Có thể dùng reservation cũ nếu **cùng immutable build inputs** |
| Source/config đã đổi | Tạo build attempt mới, cấp số mới |
| Upload thành công nhưng CI chưa nhận ACK | Query publishing state; không mặc định upload lại binary khác |
| Store từ chối version duplicate | Kiểm registry/store source of truth; không sửa metadata sau ký |
| Build ra bytes khác từ cùng source | Điều tra nondeterminism/build config; không ghi cùng một artifact hash |

Một CI retry làm ra **artifact khác** dù Git SHA giống nhau có thể cần mã mới và QA lại. Nếu chỉ retry upload **file cũ đúng hash**, không tự cấp mã mới cho file đó.

### 7.5. DB transaction không thay kiểm store state

Registry tránh **team tự cấp trùng**, nhưng không tự biết một build đã được upload thủ công từ máy local hoặc qua một tool khác. Vì vậy trước publish, hệ thống phải đối chiếu với **store authoritative state**, ghi received build identifiers và chặn đường upload ngoài pipeline được quản lý. Nếu tổ chức vẫn cho upload thủ công, cần policy nhập lại lịch sử vào registry, không giả dữ liệu registry đầy đủ.

### 7.6. Chống “reservation hijack” khi metadata đổi

Khi allocation `A-420103` được gắn `source SHA X`, `marketing 2.4.1`, `applicationId production`, không cho job khác lấy cùng code rồi gắn `SHA Y` hoặc `2.5.0`. **Version numbers không phải bí mật** nhưng reuse có thể làm hệ thống nhầm artifact và dẫn tới việc kiểm một bản, phát một bản khác.

### 7.7. Khi registry không sẵn sàng

Đừng fallback về `versionCode=1`, timestamp không kiểm hoặc số ngẫu nhiên để tiếp tục ship. Đối với production publishing, nên **fail closed** hoặc dùng quy trình cấp số thủ công có kiểm toán/khóa/approval trong phạm vi policy. Unit/debug builds có thể tiếp tục với namespace khác, nhưng không coi chúng là production candidate.

## 8. Nối Git, CI, version manifest và binary đã ký

### 8.1. Quy trình dữ liệu đề xuất

~~~mermaid
flowchart TD
    SOURCE["Protected source commit / release tag"] --> POLICY["Marketing version policy"]
    SOURCE --> LOCK["Dependency lock / build configuration"]
    POLICY --> ALLOC["Atomic build ID reservation"]
    ALLOC --> MAN["Immutable release manifest"]
    LOCK --> MAN
    MAN --> BUILD["Android AAB / iOS archive"]
    BUILD --> VERIFY["Inspect resolved version + signing + hash"]
    VERIFY --> QA["Unit + integration + device regression"]
    QA --> GATE{"Release gates satisfied?"}
    GATE -->|No| FAIL["Stop, retain evidence / issue new candidate"]
    GATE -->|Yes| STORE["Upload / distribute verified candidate"]
    STORE --> OBS["Record store ID, track, status, rollout"]
~~~

### 8.2. Một version manifest đủ để đối soát

~~~json
{
  "release_id": "fieldinspection-2.4.1-hotfix-rc2",
  "source_sha": "SYNTHETIC-COMMIT-ABCDEF",
  "marketing_version": "2.4.1",
  "candidate_iteration": "rc2",
  "android": {
    "application_id": "com.example.fieldinspection",
    "version_name": "2.4.1",
    "version_code": 420103,
    "artifact": "fieldinspection-2.4.1-420103.aab",
    "artifact_sha256": "SHA256-MUST-BE-COMPUTED"
  },
  "ios": {
    "bundle_id": "com.example.fieldinspection",
    "marketing_version": "2.4.1",
    "build_number": "313",
    "artifact": "fieldinspection-2.4.1-313.ipa",
    "artifact_sha256": "SHA256-MUST-BE-COMPUTED"
  },
  "backend_compatibility": ["api-v1", "api-v2"],
  "required_migration_test": ["schema6-to-schema7"],
  "state": "EXAMPLE_NOT_PUBLISHED"
}
~~~

**Các hashes, commit, files và IDs là placeholder**, không phải dấu vết build thật. Khi dùng thực, **không thể giữ string “SHA256-MUST-BE-COMPUTED”** mà nói artifact provenance PASS. Nên tạo manifest từ nguồn duy nhất và **xác minh ngược** từ AAB/IPA đã được build.

### 8.3. Vì sao không sửa Info.plist/Gradle values sau QA?

Giả sử QA đã test IPA có `CFBundleVersion=313`. Nếu release engineer sửa thành **314** và rebuild/sign lại rồi upload, **đó là artifact mới**. Một số hành vi không đổi, nhưng ít nhất:

- Binary/config/signature/hash khác.
- Release metadata khác, có thể ảnh hưởng analytics/crash identifiers.
- Build pipeline có thể đã resolve dependencies/toolchain khác.
- QA evidence cho 313 không tự suy sang 314.

Do đó **cấp số trước build**, verify trước QA, **promote chính artifact được kiểm** khi nền tảng/quy trình cho phép; mọi rebuild khác phải có **delta review và phần test tương ứng**.

### 8.4. Git tag không tự chứng minh binary đúng tag

Một tag `v2.4.1` dễ đọc nhưng có thể bị move (nếu không được bảo vệ) hoặc build từ uncommitted changes. Release process nên:

1. Sử dụng protected commit/tag và source SHA đầy đủ.
2. Xác minh working tree/checkout theo policy CI.
3. Pin toolchain/dependencies hoặc có log resolved versions.
4. Ghi manifest source hash và artifact hash.
5. Ký/phát hành từ pipeline có quyền, không từ local machine tùy tiện.

Giữ **signing identity references** được audit; không nhúng private keys hoặc store API token vào metadata hiển thị người dùng.

### 8.5. Xem metadata đã resolve từ artifact

Trong build thực:

- Android: inspect AAB/APK manifest/package metadata và versionName/versionCode từ **artifact** hoặc metadata công cụ chính thức.
- iOS: inspect archived app/IPA bundle `Info.plist` sau khi Xcode xử lý build settings, đồng thời xác minh bundle identifier, entitlements, signing.
- Cả hai: so với manifest và release job parameters; nếu lệch, **STOP trước upload**.

Không chấp nhận chỉ nhìn file Gradle/Xcode project: một **product flavor, build scheme, generated Info.plist hay CI override** có thể làm giá trị final khác source config.

### 8.6. CI matrix: một commit, hai platform, nhiều artifacts

~~~text
release manifest:
  release_id = fieldinspection-2.4.1-hotfix-rc2
  source_sha = X
  marketing_version = 2.4.1

Android job:
  reserve 420103 for com.example.fieldinspection
  build release AAB, inspect actual versionCode/name, sign
  attach hash + store track + QA report

iOS job:
  reserve 313 for com.example.fieldinspection
  build archive/export IPA, inspect CFBundleVersion/ShortVersion
  attach hash + TestFlight/App Store submission + QA report
~~~

**Release ID chung không có nghĩa versionCode của Android và build number iOS phải bằng nhau**. Chúng là hai namespaces; cùng marketing version chỉ thể hiện một release train nghiệp vụ khi product đã định nghĩa.

## 9. Android CI: truyền version vào build và kiểm variant

### 9.1. Source of truth không nên có ba bản sao thủ công

Nếu CI lưu `2.4.1` trong workflow, Gradle lưu `2.4.0`, còn màn About có string hardcoded `2.4.2`, cùng một artifact sẽ tự mô tả thành **ba phiên bản**. Cách khắc phục:

1. Xác định marketing version từ **release policy/manifest đã được duyệt**.
2. Cấp `versionCode` từ **allocator/registry** hoặc một nguồn có kiểm soát đã chứng minh uniqueness.
3. Truyền đúng hai giá trị vào build.
4. Đọc version từ **artifact sau build** rồi so với manifest.
5. Màn About lấy version từ package runtime metadata, không có string độc lập.

### 9.2. Ví dụ Gradle nhận parameters từ pipeline

~~~kotlin
// Simplified excerpt of app/build.gradle.kts for a release pipeline.
// Real build scripts must define Android/Kotlin plugins and variants.
val releaseCodeText = providers.gradleProperty("releaseVersionCode").orNull
    ?: error("Missing releaseVersionCode for this release build")
val releaseCode = releaseCodeText.toIntOrNull()
    ?: error("releaseVersionCode must be an integer")
require(releaseCode > 0) { "versionCode must be positive" }

val marketing = providers.gradleProperty("marketingVersion").orNull
    ?: error("Missing marketingVersion for this release build")
require(Regex("""\d+\.\d+\.\d+""").matches(marketing)) {
    "Expected team marketing version format MAJOR.MINOR.PATCH"
}

android {
    defaultConfig {
        applicationId = "com.example.fieldinspection"
        versionCode = releaseCode
        versionName = marketing
    }
}
~~~

**Đây là đoạn release-only minh họa**, không tự dùng được cho mọi project/local debug sync. Trong project thật, tách policy debug variants hoặc inject version từ một convention plugin/config tập trung; không đặt fallback **production code cũ** khi CI quên biến. Regex áp **quy ước nội bộ**, không khẳng định Android chỉ cho dạng ba thành phần số. Validate thêm dải số theo store và tổ chức.

Một lời gọi CI minh họa:

~~~bash
# The version registry has already reserved these values.
./gradlew :app:bundleRelease \
  -PreleaseVersionCode=420103 \
  -PmarketingVersion=2.4.1
~~~

Lệnh chỉ là ví dụ; cần Gradle wrapper/project/Android SDK/toolchain có thật, phù hợp tên property và đường module. **Không chạy lệnh nào trong bài học này**. Hãy kiểm `.aab` cuối cùng, vì một plugin, flavor hoặc task custom có thể override config.

### 9.3. Cẩn thận nếu có flavors

Một app có thể có:

~~~text
productFlavors:
  dev       -> com.example.fieldinspection.dev
  staging   -> com.example.fieldinspection.staging
  production-> com.example.fieldinspection

buildTypes:
  debug
  release
~~~

Trong cấu hình này, `productionRelease` phải dùng application ID production và code được cấp từ **production namespace**. `stagingRelease` có thể được cấp từ namespace riêng nếu nó thực sự là applicationId khác. **Tên flavor không tạo identity riêng** nếu cấu hình applicationId giống nhau.

Khi dùng `versionNameSuffix`, `applicationIdSuffix` hoặc per-output `versionCode` overrides, phải inspect **mỗi artifact được phân phối**, không giả `defaultConfig` là final truth.

### 9.4. Gradle tests cho version invariants

Một số assertions trước khi ký:

~~~text
assert(finalApplicationId == reservedApplicationId)
assert(finalVersionName == reservedMarketingVersion)
assert(finalVersionCode == reservedVersionCode)
assert(finalVersionCode > 0)
assert(finalVersionCode <= currentStoreMaxAllowedCode)
assert(notPreviouslyPublished(finalApplicationId, finalVersionCode))
assert(signedReleaseVariantMatchesPolicy())
assert(artifactHashRecordedAfterFinalBuild())
~~~

`currentStoreMaxAllowedCode` cần lấy từ **chính sách Google Play hiện hành** khi triển khai thực. Test `notPreviouslyPublished` cần registry và store state; một unit test mock không chứng minh đã được nhận trên store.

### 9.5. Nhiều release artifacts từ cùng build

Nếu có Android AAB để Play và APK để QA sideload, cần xác định chúng **thuộc cùng source/config/code** nhưng có thể khác format, signature và hash. Không ghi SHA-256 AAB vào trường `apk_sha256` hoặc giả APK QA được cài sẽ có bytes trùng AAB. Ghi **artifact type**, file hash, signing reference và pipeline job đã tạo ra nó.

Nếu Google Play App Signing tham gia quy trình, cần phân biệt **upload key** và **app-signing key** theo hệ thống phân phối; việc đổi upload key không phải giải pháp nâng versionCode. QA nên kiểm bản có hành vi/phân phối tương đương và provenance liên kết nguồn AAB upload.

### 9.6. Android đọc version ở runtime

Một màn About/Support thường đọc package metadata. Ví dụ Kotlin dùng AndroidX:

~~~kotlin
import android.content.Context
import androidx.core.content.pm.PackageInfoCompat

data class InstalledAndroidVersion(
    val name: String,
    val code: Long
)

fun installedAndroidVersion(context: Context): InstalledAndroidVersion {
    val info = context.packageManager.getPackageInfo(
        context.packageName,
        0
    )
    return InstalledAndroidVersion(
        name = info.versionName.orEmpty(),
        code = PackageInfoCompat.getLongVersionCode(info)
    )
}
~~~

**Chú thích:** API `getPackageInfo(String, Int)` có các hình thức mới trên Android versions mới; trong production nên chọn overload/compatibility theo `minSdk/targetSdk` và xử lý lỗi package lookup. `PackageInfoCompat` cần dependency AndroidX Core phù hợp. Code đọc version **đã cài trên thiết bị**, không chứng minh APK đang chạy đúng hash QA nếu application đã được đóng gói/thay đổi ngoài quy trình.

### 9.7. Không đưa mã version vào quyền truy cập API

Một HTTP header như `X-App-Version: 2.4.1` giúp support/backend đo adoption, nhưng client có thể tự tạo header. **Không dùng header này làm bằng chứng bảo mật**, không cấp quyền biên bản chỉ vì user khai `2.4.1`. Authorization dựa trên identity/session/tenant/action, còn attestation/signing trust khi dùng phải có protocol và validation riêng.

## 10. iOS CI: MARKETING_VERSION, CURRENT_PROJECT_VERSION và các targets

### 10.1. Phiên bản ở đâu?

Với Xcode project thông thường:

- `MARKETING_VERSION` ánh xạ marketing version.
- `CURRENT_PROJECT_VERSION` thường ánh xạ build number.
- `PRODUCT_BUNDLE_IDENTIFIER` xác định Bundle ID cho mỗi target/config.
- `Info.plist` có thể chứa **build-setting substitutions** hoặc được Xcode generate.
- Extensions/watch targets có project/build settings riêng, cần kiểm theo cấu trúc app.

Do đó tránh patch một chuỗi thô trong một Info.plist rồi xem như đã đổi version trên mọi targets.

### 10.2. Đầu vào pipeline iOS

Manifest release dành cho iOS:

~~~yaml
platform: ios
release_train: fieldinspection-2.4.1-hotfix-rc2
bundle_id: com.example.fieldinspection
marketing_version: "2.4.1"
build_number: "313"
xcode_version: "FROM_LOCKED_CI_IMAGE"
source_sha: "FROM_GIT_CHECKOUT"
configuration: Release
scheme: FieldInspection
signing_profile_reference: "FROM_SECURE_CI"
~~~

Các giá trị `FROM_*` là placeholder và **phải được ghi bằng dữ liệu thực** trước khi cho phép phát hành. Build number nên được cấp từ registry **trước** `archive`.

### 10.3. Cách sửa build settings có chủ đích

Một quy trình có thể thiết lập `MARKETING_VERSION`/`CURRENT_PROJECT_VERSION` qua build configuration được kiểm soát hoặc công cụ quản lý version phù hợp project. Công cụ `agvtool` có thể hỗ trợ projects cấu hình Apple Generic Versioning; không tự giả nó hoạt động trên mọi workspace.

Ví dụ **trên CI macOS đã cấu hình**:

~~~bash
# Inspection only; these example names must match the actual project.
xcodebuild -showBuildSettings \
  -workspace FieldInspection.xcworkspace \
  -scheme FieldInspection \
  -configuration Release
~~~

**Đọc build settings trước và đọc Info.plist trong archived app sau**. Một tham số CLI override chưa chắc cập nhật mọi extension/target như mong muốn. Không dùng `sed` thay tất cả occurrences của số `313` trong project; dễ sửa nhầm resource/SDK version/other configuration.

### 10.4. Info.plist cuối và dữ liệu kiểm chứng

~~~text
Expected in final archived app:
  CFBundleIdentifier = com.example.fieldinspection
  CFBundleShortVersionString = 2.4.1
  CFBundleVersion = 313

Also inspect:
  extension bundle IDs and version metadata
  app/group entitlements
  signing configuration/provisioning
  iOS deployment target
  privacy manifests/resources in packaged targets
~~~

Không chốt PASS chỉ từ `MARKETING_VERSION=2.4.1` hiển thị trong Xcode UI. **Archive content** phải được so khớp với registry và candidate đã ký. Store processing/re-signing có thể tạo artifact khác bytes nhưng phải có distribution provenance.

### 10.5. Nếu build extension có số khác

Một notification extension hoặc widget có thể có:

~~~text
Containing app:
  marketing=2.4.1
  build=313
  bundle=com.example.fieldinspection

Widget extension:
  marketing=2.4.0   <-- suspicious; review requirements
  build=312         <-- suspicious; review requirements
  bundle=com.example.fieldinspection.widget
~~~

Cần kiểm yêu cầu version synchronization/validation của Apple cho **đúng loại embedded target và build distribution**. Không tự sửa bằng cách ép mọi bundle ID bằng nhau (extension phải có identity riêng), cũng không bỏ qua vì app chính chạy được trên simulator.

### 10.6. CFBundleVersion là string, đừng dùng so sánh từ điển

Ví dụ giả:

~~~swift
let a = "99"
let b = "100"
// Do not use a < b as your universal build-number ordering policy.
// Compare normalized numeric components using validated format rules.
~~~

Nếu hệ thống cấp số của team chỉ dùng **một số nguyên dương dưới dải được Apple chấp nhận**, parse và so **kiểu số** sau validation là đơn giản hơn. Nếu cho `1.2.3`, phải định nghĩa precedence numeric components theo policy và validate syntax trước. **Không** so arbitrary version strings bằng lexical order hoặc tự triển khai comparator rồi bỏ qua rules của App Store Connect.

### 10.7. Swift đọc version đã cài

~~~swift
import Foundation

struct InstalledIOSVersion {
    let marketing: String
    let build: String
}

func installedIOSVersion() -> InstalledIOSVersion {
    let bundle = Bundle.main
    return InstalledIOSVersion(
        marketing: bundle.object(
            forInfoDictionaryKey: "CFBundleShortVersionString"
        ) as? String ?? "unknown",
        build: bundle.object(
            forInfoDictionaryKey: "CFBundleVersion"
        ) as? String ?? "unknown"
    )
}
~~~

Ví dụ chỉ đọc `Bundle.main`, không có network/version-check. Nếu crash/analytics SDK tự thêm version labels, cần kiểm nó ghi đúng hai giá trị và **không làm lộ token/account/PII**.

### 10.8. Promotion TestFlight → App Store

Release manager phải chọn **đúng build** đã được QA kiểm và được chấp nhận trong App Store Connect, cùng marketing version, bundle ID, extension/signing metadata và legal/privacy fields. Nếu tải IPA mới có `CFBundleVersion=314` thay vì 313, đó là **candidate mới**, cần QA/delta review. Không coi TestFlight test của 313 là tự động chứng minh 314 an toàn vì cả hai hiển thị `2.4.1`.

## 11. Validation độc lập trước build và trước upload

### 11.1. Validation có hai thời điểm

1. **Pre-build validation:** manifest/allocator/branch policy có hợp lệ không? Chặn tạo release candidate với code trùng/sai dải, marketing version sai format, application identity sai, unauthorized branch.
2. **Post-build validation:** artifact thực chứa đúng các values được cấp, ký đúng, hash và provenance có thể truy vết không? Chặn upload nếu sai.

Một check pre-build PASS không đảm bảo source project/CI override không viết giá trị khác sau đó. Ngược lại, artifact có `420103` không chứng minh registry đã reserve 420103.

### 11.2. Invariants cấp phát

Với cùng Android applicationId trong production:

~~~text
For every two distinct uploaded release artifacts A and B:
    A.versionCode != B.versionCode

For any intended update from installed build A to candidate B:
    require platform/store update ordering is valid
    require signing identity and app ID remain compatible
    require data/schema/backend compatibility is verified

For an already reserved allocation:
    sourceSHA, app ID, marketing version, build inputs immutable
~~~

Không cố chứng minh **A.versionCode != B.versionCode** cho mọi debug builds trên các app IDs khác nhau, vì scope khác. Với iOS, enforce uniqueness/ordering cho từng marketing version theo **portal rules**, đồng thời có thể áp policy tăng toàn cục của team.

### 11.3. Cấp số âm, zero, quá dải và định dạng sai

Các test:

- Android `versionCode <= 0` bị chặn theo policy.
- Android input không phải số nguyên, vượt kiểu số/Play limit bị chặn.
- iOS build string rỗng, chứa chữ/suffix không cho phép, có cấu trúc không theo policy bị chặn.
- Marketing version thiếu thành phần hoặc chứa pre-release syntax ở nơi store không chấp nhận bị chặn.
- Branch hotfix cố dùng lại code đã cấp bị chặn.
- Bundle ID/applicationId không nằm trong allowlist publishing job bị chặn.
- Attempt sửa code **sau khi artifact đã ký/test** bị coi là build mới.

Không hardcode chính sách "mọi iOS build phải 3 số" nếu team/Apple validation của workflow đang sử dụng có cấu trúc khác; tuân theo rules và test của đúng target.

### 11.4. Ví dụ validator thuần logic (pseudocode)

~~~text
validateVersionCandidate(c):
    require c.platform in {ANDROID, IOS}
    require app identity belongs to authorized publishing namespace
    require c.marketing matches approved product release plan
    require c.sourceSHA is pinned and protected

    if c.platform == ANDROID:
        code = parseInteger(c.platformBuildIdentifier)
        require code > 0 and code <= currentStoreLimit
        require no previous allocation/upload uses same code
        require code satisfies target track update ordering

    if c.platform == IOS:
        require CFBundleVersion format accepted by Apple/store policy
        require no duplicate in scope of marketing version/upload
        require build ordering matches release plan

    require versionCode/buildNumber is reserved and bound to inputs
    require no release signing available to untrusted CI trigger
    return validationResult
~~~

Đây là **hợp đồng logic**, không phải implementation đã chạy. **Pre-upload** phải đối chiếu store state thật để tránh registry missing manual uploads; không kiểm trên một mock rồi gọi publish-safe.

### 11.5. JSON manifest đối chiếu với binary

~~~text
declaredMarketingVersion == binaryMarketingVersion
declaredBuildID == binaryBuildID
declaredAppIdentity == binaryAppIdentity
declaredVariant == binaryDistributionVariant
declaredCommit == CICheckoutCommit
artifactHash == hash(immutableBuiltArtifact)
signingIdentity == expectedDistributionSigningIdentity
~~~

Khi fail, **dừng upload**, không chỉnh manifest cho khớp bừa với artifact chưa được xác minh. Truy dấu nguồn: branch? CI parameter? flavor? generated Info.plist? stale cache? Đưa correction vào build mới và chạy lại tests phù hợp.

### 11.6. Non-production tests không tạo quyền production

Một PR có thể tự test `versionCode=1` và `versionName="dev"` trong `.dev` namespace. Nó **không** có quyền dùng production signing, publish credential, distribution registry hoặc override versionCode của production app. Đây là **CI security boundary** độc lập với version parser.

### 11.7. Exhaustion và maintenance

Chọn bộ đếm toàn cục đơn giản nhưng cần tính:

- Bắt đầu ở số không quá gần giới hạn.
- Không cấp mã production cho mọi unit test nhỏ.
- Monitor khoảng dải còn lại và tốc độ consume.
- Lưu records của reserved/abandoned để debug gaps.
- Có quy trình migration allocator policy **trước khi cạn dải**, không tái cấp số cũ.

**Gaps không phải lỗi**. Một chuỗi 420100, 420102, 420105 hoàn toàn có thể hợp lệ nếu mỗi build riêng có provenance, ordering và store constraints đúng.

## 12. Các loại version khác tuyệt đối không được trộn

### 12.1. Một ứng dụng có nhiều “version” đồng thời

| Tên | Ví dụ synthetic | Ai kiểm soát? | Dùng để làm gì? |
| --- | --- | --- | --- |
| Android marketing | `versionName=2.4.1` | Release/product | Hiển thị, support |
| Android build | `versionCode=420103` | CI/store publishing | Phân biệt thứ tự builds |
| iOS marketing | `CFBundleShortVersionString=2.4.1` | Release/product | Hiển thị, App Store |
| iOS build | `CFBundleVersion=313` | CI/App Store Connect | Phân biệt uploaded builds |
| Android OS API | `targetSdk=35` (ví dụ) | Platform/toolchain | OS behavior target |
| iOS OS support | `deploymentTarget=iOS 16` (ví dụ) | Platform/product | Tập thiết bị hỗ trợ |
| Backend API | `api-v1, api-v2` | Backend team | JSON/protocol/business semantics |
| Local DB schema | `schema 6, schema 7` | Mobile data team | Đọc/migrate dữ liệu bền |
| Worker/outbox schema | `outboxPayloadVersion=3` | Data/sync team | Giải mã persisted background jobs |
| Dependency version | `library X 4.2.0` (ví dụ) | Vendor/build | Tương thích code/library |

**Không tự suy**: `versionCode=420103` nghĩa DB schema 3, backend API v4 hoặc target SDK 42. Những số này là **namespaces độc lập**.

### 12.2. Khi nâng app nhưng không đổi schema

R2 đổi marketing `2.4.0→2.4.1`, Android code `420100→420103`, iOS build `310→313`, nhưng Room/Core Data schema vẫn **6** nếu không đổi dữ liệu. **Không cần migration DB chỉ vì versionCode tăng**.

Ngược lại một bugfix `2.4.1` có thể cần schema **6→7** nếu thay cách lưu outbox. Trong trường hợp đó, phải có **migration và upgrade tests**, không được bỏ qua vì marketing version chỉ tăng patch.

### 12.3. OS/API version không bằng app support

Nâng Android `targetSdk` hoặc iOS deployment target có thể làm thay permission/background/notification/backup behavior và loại thiết bị cũ. Store có thể thay submission requirements theo năm. **Không dùng số ví dụ trong bài để kết luận compliance**; kiểm Android Developers, Play Console và Apple Developer/App Store Connect khi phát hành.

### 12.4. Backend kiểm capability, không tin chuỗi version làm thẩm quyền

Một client gửi:

~~~json
{
  "appVersion": "2.4.1",
  "build": "420103",
  "supportedCapabilities": [
    "idempotent-upload-v2",
    "offline-draft-schema7"
  ]
}
~~~

Đây là **ví dụ metadata negotiation**, không là protocol chuẩn có sẵn. Backend phải quyết định **có tin những capabilities này hay không** theo session/API policy; không cho client tự claim `admin-v2` để bỏ qua authorization. Capabilities dùng để **chọn representation/feature**, còn phân quyền luôn kiểm ở server.

### 12.5. Lưu vết version không để mất privacy

Log có thể ghi `app_version, build_number, platform, OS_version, API_contract_version, request_id` để chẩn đoán. Không cần kèm raw access token, nội dung biên bản, EXIF GPS hay signed URLs. Kết hợp số version với device IDs/account IDs cần tuân data minimization, retention và quyền riêng tư.

### 12.6. Version gate ở backend là một policy riêng

Một backend có thể công bố **minimum supported app version** để hướng người dùng nâng cấp vì API/security. Nhưng:

- Không coi app-version header là trust anchor.
- Có clients offline lâu với pending drafts.
- Người dùng có thể không nâng được do OS/device không hỗ trợ.
- Forced update cần UX và cơ chế **không mất dữ liệu ngoại tuyến**.
- Chính sách support nên gắn **platform, app identity, capabilities, API mode**, không so Android integer code và iOS build number trực tiếp.

Ví dụ `420103 > 313` không mang ý nghĩa so sánh giữa Android/iOS. Ngay trong Android, một build code lớn hơn có thể thuộc nhánh tính năng cũ không tương thích với hotfix.

## 13. Release tracks, staged rollout và quy tắc phân phối

### 13.1. Một app identity có nhiều kênh, không có nhiều lịch sử độc lập

Trong một hệ thống phân phối Android, ứng dụng có thể xuất hiện ở **internal/closed/open testing và production**. Các kênh này không nên được xem như các ứng dụng riêng nếu cùng `applicationId`. Nếu một build đã được upload vào testing track, code của nó có thể ảnh hưởng việc dùng code mới hay đưa user sang bản khác theo **store ordering và eligibility rules**.

Tương tự trên iOS, TestFlight và App Store Connect quản **marketing versions, uploaded builds, tester groups và release states**. Không thể coi build đã upload như một file tùy ý mà release engineer có thể sửa rồi nạp lại với đúng ID cũ.

### 13.2. Version number và track eligibility là hai quyết định

| Câu hỏi | Version metadata có giúp? | Cần thêm gì? |
| --- | --- | --- |
| Đây là build 420103 hay 420102? | Có | Đọc actual artifact |
| Có thể upload build này không? | Một phần | Kiểm code uniqueness/range và store state |
| User đang có 420101 sẽ nhận 420103? | Không đủ | Track selection/device eligibility, signing, platform rules |
| 2.4.1 có nên thay 2.5.0 RC? | Không đủ | Branch/data/backend compatibility |
| QA đã test đúng build production? | Một phần | Artifact provenance/store submission record |
| Có thể pause rollout? | Không từ số build | Store controls và runbook |
| App đã cài có tự quay về bản cũ khi pause? | **Không** | Hotfix/roll-forward/OS/store policy |

Một bug thường gặp: để test feature 2.5.0, nhóm tăng versionCode rồi muốn phát hotfix 2.4.1 có versionCode nhỏ hơn. **Không** giải quyết bằng đổi `versionName`; store update ordering dựa vào platform identifiers và publishing rules, không dựa vào chuỗi marketing hiển thị.

### 13.3. Track testing có thể tác động tới production users

Nếu tester đang ở build `2.5.0/420101`, sau đó hotfix `2.4.1/420103` trở thành eligible, số lớn hơn **không cho phép kết luận** bản đó an toàn với tester. Có thể tester đã migrate DB schema 7, trong khi hotfix 2.4.1 chỉ hiểu schema 6. Lựa chọn an toàn:

- Tách **dev/test app identity** khi cần thử branch có schema không tương thích.
- Thiết kế track/cohort eligibility và versioning phù hợp theo store rules.
- Nếu cùng app identity, kiểm **tính tương thích đi tới mọi build có thể được nhận**.
- Dùng migration/roll-forward hotfix nếu đã phân phối schema mới, không “update về code cũ” chỉ vì numeric lớn hơn.

Không hứa một store có thể ngăn hoàn toàn mọi cross-track transition nếu team chưa kiểm routing/eligibility thực.

### 13.4. Internal release và public release có thể dùng cùng artifact

Khi kênh cho phép promotion của **đúng build đã upload**, quy trình tốt là:

1. Build một release candidate đủ conditions.
2. Ký/inspect hash, version metadata và release configuration.
3. QA trên chính candidate hoặc artifact tương đương có provenance rõ.
4. Upload vào kênh testing được phép.
5. Dựa trên kết quả, **promote cùng build** đến kênh tiếp theo nếu store hỗ trợ.

Nếu release manager **rebuild** để thay version number, entitlement, signing hoặc flavor thì đó là candidate khác. Không giữ nhãn “QA passed” của build cũ mà không có **delta review và tests cho build mới**.

### 13.5. Staged rollout không phải chiến lược versionCode

Staged rollout/phân phối theo tỷ lệ là cách **giảm exposure** khi cho phép user nhận bản đã đạt gate; versionCode/build number xác định artifact. Dù staged rollout nhỏ:

- Lỗi mất dữ liệu có thể tác động nghiêm trọng đến từng user đầu tiên.
- Số build không làm giảm hậu quả của migration sai.
- Nếu halt rollout, user đã cài bản mới vẫn có thể đang chạy.
- Store review/processing và thời gian phát hành thay đổi, không mặc định có rollback tức thì.

Phải có **data safety tests trước canary**, không dùng canary như phép thử duy nhất cho destructive migration.

### 13.6. App extension và watch companion

Với iOS app extensions/watch targets, bundle version/name và compatibility có thể cần đồng bộ theo rules của Apple và tình trạng signing/embedded binaries. Với Android, wear companion hoặc dynamic feature modules có thể có versioning/distribution rules riêng. **Không suy version của host tự được copy sang tất cả target**. Kiểm thông tin final packaged targets, không chỉ project root.

### 13.7. Privacy/metadata các kênh phân phối

Khi tạo RC, phát hành có thể cần release notes, screenshots, privacy disclosures, permission declarations, review credentials và version metadata. **Một build number mới không tự cập nhật các hồ sơ này**. Store rejection do metadata hoặc policy không nên được “chữa” bằng việc cấp một số mới mà không xử lý nguyên nhân.

### 13.8. Quy tắc verify ngay trước nhấn Publish

~~~text
Store app identity matches approved production app.
Uploaded build number/version code matches immutable manifest.
Selected marketing version matches approved release train.
Selected artifact belongs to the QA-tested candidate.
Signing and entitlement/permission reports match.
No current stop-ship findings remain.
Release notes, privacy and store declarations match artifact.
Rollout cohort and monitoring/incident owner are ready.
~~~

**Store acceptance không phải quality/security certification**; việc bản build đã được tiếp nhận không chứng minh app xử lý quyền, offline storage hoặc API đúng.

## 14. Versioning cho hotfix và maintenance nhiều nhánh

### 14.1. Tách hai trục: marketing release và thứ tự phân phối

Một nhánh `hotfix/2.4.1` có thể được tạo sau khi `release/2.5.0` đã dùng mã build mới hơn. Thứ tự marketing version được đặt theo **nội dung**, thứ tự build identifiers được cấp theo **lần tạo artifact phân phối**.

~~~mermaid
flowchart LR
    BASE["2.4.0 production<br/>Android 420100 / iOS 310"]
    FEATURE["2.5.0 RC1<br/>420101 / 311"]
    HOT1["2.4.1 hotfix RC1<br/>420102 / 312"]
    HOT2["2.4.1 hotfix RC2<br/>420103 / 313"]
    FEATURE2["2.5.0 RC2<br/>420104 / 314"]
    BASE --> FEATURE
    BASE --> HOT1
    HOT1 --> HOT2
    FEATURE --> FEATURE2
    HOT2 -. "Allocator orders build identities" .-> FEATURE2
~~~

Sơ đồ mô tả **thứ tự cấp phát mã**, không vẽ quan hệ mã nguồn giữa tất cả branches hay khẳng định mọi bản đã được store phân phối. Các bản feature và hotfix có thể có **schema/feature/backend requirements khác nhau**.

### 14.2. Hotfix release decision cần thêm compatibility

Khi tạo `2.4.1` sau `2.5.0 RC:

1. Marketing `2.4.1` được gắn cho thay đổi thuộc patch train.
2. CI cấp Android code/iOS build number mới từ registry.
3. QA kiểm hotfix với **data/schema đang tồn tại ở population mà hotfix sẽ đến**.
4. Backend phải hỗ trợ old/new mobile versions.
5. Không phát hotfix tới tester đã migrate schema tương lai nếu không có đường đọc an toàn.
6. Chỉ sau version/data/track validation mới phân phối.

Nếu không thể tránh việc hotfix đi tới thiết bị đã chạy 2.5 RC, có thể cần **backport/forward-port fixes**, tăng schema compatibility, tách app identity testing hoặc thay đổi track policy thay vì cố dùng mã build nhỏ/lớn.

### 14.3. Patch release không nhất thiết nâng mọi platform cùng ngày

R2 Android bị lỗi chụp ảnh nhưng iOS không bị. Một marketing version chung có thể tiện giao tiếp sản phẩm, song nếu iOS không có binary mới thì **không giả có build iOS mới**. Manifest nên có **platforms included, expected build IDs**. Nếu một platform không ship, không điền iOS build number “313” chỉ để bảng đẹp hơn.

### 14.4. Cherry-pick và source provenance

Hotfix thường cherry-pick một patch từ branch feature sang branch stable. Hai branches có thể chứa **cùng logic fix nhưng Git SHA khác**; number allocator vẫn cấp build numbers riêng. Manifest ghi đúng commit đã build, không ghi SHA của branch nơi patch được phát triển ban đầu.

Test **API schema, dependency versions và signing** của hotfix branch, vì backport có thể được compile với SDK/library cũ và có hành vi khác feature branch.

### 14.5. Không “sửa” sai code bằng thay versionName

Nếu production code `420103` đã được upload nhưng bạn muốn build mới:

- Đổi `versionName=2.4.2` và vẫn dùng code 420103 **không giải quyết reuse**.
- Đổi code lên số chưa cấp mà không đi qua registry **không giải quyết provenance**.
- Đổi applicationId production để upload dưới app mới có thể **mất upgrade path**.
- Tạo build mới có **code mới, source/config/hashes rõ, kiểm test phù hợp** là đường đi được quản lý.

Nếu không thể cấp mã do giới hạn dải hoặc lỗi store state, dừng publish và điều tra chính sách thật, không làm workaround phá identity.

### 14.6. Release branches và tag conventions

Một policy có thể đặt:

~~~text
release branch: release/2.5.0
hotfix branch: hotfix/2.4.1
marketing version: 2.4.1
candidate iteration: rc2
release tag after approval: mobile-v2.4.1
source SHA: immutable full commit
android code: 420103
ios build: 313
~~~

Tags/branch names có ý nghĩa **quy trình**, không thay uniqueness rule của store. Một version tag nên được bảo vệ/không move theo release governance; artifact build phải nối lại commit và CI job đã kiểm.

## 15. Phiên bản và dữ liệu người dùng: nâng code không đồng nghĩa nâng an toàn

### 15.1. Vòng đời cập nhật xảy ra giữa chừng công việc

Kỹ thuật viên A có biên bản `INSP-704`, ảnh pending và operation `OP-704-1`. App `2.4.0` có thể bị OS dừng rồi được cập nhật sang `2.4.1` trước khi worker upload. Sau cập nhật:

- DB/ảnh gốc phải còn, hoặc có policy repair rõ.
- Operation ID và tenant/account owner không được tự thay theo version.
- Token có thể đã hết hạn; worker không mượn B token.
- Backend API phải nhận đúng protocol hoặc phản hồi lỗi an toàn.
- Một response đến muộn từ phiên cũ không được ghi đè state của user mới.

**Số build chỉ định binary**, không mô tả đầy đủ app state đã migrate hoặc quyền backend hiện thời.

### 15.2. Nâng versionName nhưng schema không đổi

Ví dụ hotfix chỉ sửa UI ảnh và giữ schema **6**. Không cần tăng schema DB chỉ vì `versionCode 420100→420103`. Cần test app over-install giữ DB/Keychain/Keystore và file cache/outbox theo chính sách.

### 15.3. Schema thay đổi nhưng app version thấp hơn feature RC

Giả định feature `2.5.0 RC` đã nâng schema **6→7** và lưu `serverRevisionToken`. Hotfix `2.4.1` code cao hơn được build từ nhánh chỉ hiểu schema **6**. Đây là **downgrade về năng lực**, dù mã build tăng. Khi QA tester chuyển:

~~~text
Installed: 2.5.0-rc1 / Android code 420101 / local schema 7
Candidate: 2.4.1 / Android code 420103 / local schema 6
Numeric build order: increasing
Schema compatibility: NOT PROVEN; potentially destructive
Decision: DO NOT AUTO-PROMOTE WITHOUT MIGRATION/COHORT PLAN
~~~

Trên iOS, chuỗi marketing version cũng có ràng buộc store/update riêng; dù build number 313 lớn hơn 311, không kết luận nó là đường cập nhật hợp lệ/được đề xuất từ marketing 2.5.0 xuống 2.4.1.

### 15.4. Không dùng installed version để xóa DB vô điều kiện

Một lỗi thiết kế:

~~~text
if (oldVersionCode < newVersionCode) {
    deleteAllLocalData()  // WRONG for user-owned drafts/outbox
}
~~~

Đúng hơn, migrations dựa trên **schema versions và dữ liệu có mặt**, có transaction/backup khi phù hợp và tests với fixtures từ bản cũ. Nếu một cache thực sự có thể tái tạo, dọn cache có điều kiện được; nhưng không xóa pending-upload originals vì nâng app.

### 15.5. Backend old-client support và forced update

Nếu backend v2 cần app mới, phải cân nhắc:

- Bao nhiêu client còn dùng 2.4.0/old API?
- Client offline lâu đã có pending operations?
- Những máy không hỗ trợ min OS của bản mới phải làm gì?
- Có thể giữ v1 API trong một compatibility window không?
- Nếu forced update vì security, có cách **xuất/đồng bộ dữ liệu pending** mà không cho bypass authorization không?

**Version check** nên sử dụng để điều phối UX/capabilities, không thay server authz. Một forced update dialog không cứu dữ liệu đã mất do migration.

### 15.6. Phiên bản ở outbox và operation IDs

Nếu đổi serializer của worker, nên có **payload schema version** riêng:

~~~json
{
  "operationId": "OP-704-1",
  "ownerAccount": "INSPECTOR-A",
  "tenantId": "TENANT-NORTH",
  "payloadSchemaVersion": 3,
  "appVersionCreated": "2.4.0",
  "createdBuildCode": 420100,
  "state": "PENDING"
}
~~~

`payloadSchemaVersion=3` quyết định cách decode payload đã lưu; `createdBuildCode=420100` chỉ là dấu vết chẩn đoán, không dùng nó làm auth token hoặc migration schema chính. R2 phải đọc được các payload versions còn được hỗ trợ, và lỗi decode phải giữ dữ liệu để repair, không drop silent.

### 15.7. Backwards compatibility và app ID

Đổi `applicationId/Bundle ID` khi nâng app có thể làm hệ điều hành coi là ứng dụng mới, không cùng sandbox/session/push config. Nếu cố tình đổi tên thương hiệu hoặc tách ứng dụng, cần kế hoạch migration riêng; **không** coi đây là cách đơn giản để làm sạch lịch sử versionCode.

### 15.8. Tính toàn vẹn dữ liệu là một release gate độc lập

Ngay cả khi Android `versionCode`, iOS `CFBundleVersion`, signing và store upload đều PASS, một migration làm mất `OP-704-1` phải dẫn tới **NO GO** theo policy bảo vệ dữ liệu. **Đúng số version là điều kiện cần cho phân phối, không là điều kiện đủ cho chất lượng ứng dụng.**

## 16. Bảo mật, tính toàn vẹn và giới hạn của version metadata

### 16.1. Không dùng version như credential

`versionName`, `versionCode`, `CFBundleShortVersionString` và `CFBundleVersion` là metadata đọc được; client có thể bị sửa/instrument trên thiết bị do user kiểm soát. API backend không nên cho phép truy cập protected data chỉ vì `X-App-Version >= 2.4.1`.

**Authorization** cần dựa trên principal, session, tenant, role, object và action. Nếu muốn kiểm integrity/app authenticity, cần cơ chế nền tảng/server xác minh thực sự như app attestation khi phù hợp, không gắn “đã ký” vào một header tự khai.

### 16.2. CI cấp số là bề mặt phân quyền

Một attacker có quyền sửa workflow hoặc PR từ fork có thể cố:

- Cấp mã mới trong production registry và làm cạn dải.
- Tải app chưa QA bằng signing/release credentials.
- Thay source SHA/manifest sau khi QA.
- Dùng lại reservation để tráo artifact.
- Vô hiệu các bước kiểm version khi pipeline fail.

Controls: protected branches/environments, least-privilege CI identity, audit logs, immutable allocation, signing tách khỏi build PR, release approval và verification ở artifact cuối. Không ghi credentials vào version manifest.

### 16.3. Version code và release signing phải cùng đúng

Android **higher versionCode** không thể sửa vấn đề chữ ký/update identity không tương thích; iOS **higher CFBundleVersion** không thể thay Bundle ID/team/capabilities. Khi tổ chức rotate signing keys hay chuyển distribution account, cần quy trình nền tảng riêng, không chỉ tăng build number.

### 16.4. Crash analytics và build correlation

Một crash report nên có:

~~~text
platform = Android
marketing_version = 2.4.1
build_code = 420103
artifact_release_id = fieldinspection-2.4.1-hotfix-rc2
OS/API level = recorded by approved telemetry policy
exception = sanitized class + stack trace
~~~

Trên iOS dùng marketing version **2.4.1** và build number **313**. Nếu hệ thống gộp hai platforms chỉ theo “2.4.1”, nhóm không thể phân biệt crash từ hai binaries khác nhau. Cần dùng **platform + app identity + build ID**, và khi cần mapping/dSYM đúng artifact.

### 16.5. Không chứa secrets trong version strings

Không đặt tên version như `2.4.1-prod-token-ABC` hoặc ghi một signed URL/private API key trong build metadata. Marketing version là nội dung có thể xuất hiện công khai trên store, logs, app screens và support tickets; **không là kênh lưu bí mật**.

### 16.6. Compliance và store policies thay đổi theo thời gian

Google Play và Apple có thể điều chỉnh minimum target SDK, API requirements, version/build syntax limits và submission workflow. Bài mô tả **phân biệt khái niệm và quy trình có thể kiểm**, không đưa ra cam kết rằng một giới hạn numeric, hạn upload hoặc quyền promotion giữ nguyên mãi. Release manager phải kiểm nguồn chính thức trong **ngày phát hành thực**.

### 16.7. Không dùng mã build để làm primary key dữ liệu

Không định danh offline record bằng `recordId + versionCode` rồi tạo bản mới khi app update. Operation/record identity phải ổn định theo business scope và được backend đồng bộ/idempotency bảo đảm. Version được lưu **như metadata về nguồn tạo**, không nên làm user-owned data đổi identity mỗi lần nâng app.

## 17. CI/CD release gate: kiểm từ code đến store

### 17.1. Một version release pipeline có nhiều cổng

~~~mermaid
flowchart TB
    TR["Protected release intent + source SHA"] --> PR["Validate marketing version policy"]
    PR --> ALLOC["Reserve unique platform build identifiers"]
    ALLOC --> BUILD["Build production variants"]
    BUILD --> BIN["Inspect binary version / app identity / signing"]
    BIN --> QA["Unit + integration + upgrade + device tests"]
    QA --> SECURITY["Security/privacy/permissions/SBOM review"]
    SECURITY --> DEC{"Mandatory gates pass?"}
    DEC -->|No| BLOCK["NO GO; archive failed candidate"]
    DEC -->|Yes| PUBLISH["Publish exact verified build"]
    PUBLISH --> WATCH["Record store state and monitor rollout"]
~~~

Thứ tự có thể đổi theo pipeline: SAST/SCA chạy song song build; **điều không thay** là không publish khi registry/version hoặc artifact verification chưa đạt, và tests/approvals phải nối đúng candidate.

### 17.2. Giai đoạn 0 — release intent và nguồn

Input:

~~~text
release train: 2.4.1
platforms: [android, ios]
source SHA: approved protected commit
branch: hotfix/2.4.1
channel intent: internal candidate, later promotion to production
app identity: approved production IDs
rollout target: authorized cohort
~~~

CI phải kiểm người dùng/robot có quyền release, branch/tag được bảo vệ, dependency locks/toolchains được giải quyết theo policy và **không** lấy version string trực tiếp từ PR body/untrusted input rồi đưa vào shell/signing.

### 17.3. Giai đoạn 1 — cấp mã

CI gọi allocator và nhận **reservation**:

| Platform | Scope | Marketing | Allocated | State |
| --- | --- | --- | --- | --- |
| Android | `com.example.fieldinspection` | `2.4.1` | `420103` | RESERVED |
| iOS | `com.example.fieldinspection` | `2.4.1` | `313` | RESERVED |

Reservation gắn source SHA, build configuration và release train; không phát lại cho một artifact khác. Nếu job fail, giữ audit record; không cố tái dùng mã bằng cách sửa lại số trong local file.

### 17.4. Giai đoạn 2 — build và kiểm binary

Android release AAB/APK: extract final `applicationId`, `versionName`, `versionCode`, target SDK, signing reference. iOS archive/IPA: extract final `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion`, entitlements, signing/provisioning reference. So manifest/registry.

Nếu Android code trong binary là **420102** thay vì 420103, đó là **FAIL trước QA/publish**. Nếu iOS extension marketing version khác ứng dụng chính, cần xem packaging rules và sửa nếu vi phạm; không bỏ qua vì app chính hiển thị đúng.

### 17.5. Giai đoạn 3 — kiểm chức năng và migration

Test suite tối thiểu:

- Cài mới app R2.
- Cài R2 đè lên R1 với DB schema cũ và ảnh pending.
- Login/refresh/logout, account A→B và notification/deep link.
- Offline stage → process kill/relaunch → worker resume.
- HTTP timeout sau backend commit → retry cùng operation ID.
- Android target OS/permission paths và iOS locked/background Keychain/file behavior.
- Backend old/new API compatibility, tenant authorization.
- Memory/startup/crash/frames nếu đổi SDK ảnh/networking.

Nếu build number chuẩn mà một pending photo bị xóa khi upgrade, **NO GO**.

### 17.6. Giai đoạn 4 — release approval

Security/release owner xem:

| Phạm vi | Bằng chứng cần có |
| --- | --- |
| Store version eligibility | Numeric/format valid, no reuse, track rules checked |
| App identity and signing | Production ID, proper signing, entitlements/manifest |
| Source provenance | Commit, lockfiles, toolchain, artifact hash |
| QA | Tests on exactly identified candidate |
| Data compatibility | No destructive migration, offline owner/file preserved |
| Backend | Old clients and new clients supported per policy |
| Privacy | SDK data/permission changes reviewed |
| Rollout | Staging cohort, monitor, pause/hotfix/kill-switch plan |

**Phê duyệt release** khác việc có một green check từ registry; phiên bản mới có thể hợp lệ nhưng feature security fail. Approval cần artifact/build ID cụ thể.

### 17.7. Giai đoạn 5 — upload và query state

Publishing step kiểm:

1. Artifact hash bằng QA-approved hash hoặc có delta review rõ.
2. Registry reservation chưa được gắn upload khác.
3. Store không có conflict từ manual upload.
4. Release notes/metadata/privacy fields đúng.
5. Upload result có **store upload/build identifier** và processing state.
6. Rerun sau lost ACK **query store state** trước khi upload lại.

Store có thể còn processing/review, vì vậy **successful HTTP upload không đồng nghĩa ứng dụng đã được phát hành cho user**. Có các trạng thái riêng: `UPLOADED`, `PROCESSING`, `REVIEWED`, `ROLLOUT_ACTIVE` tùy hệ thống; cập nhật registry theo sự kiện thực, không suy đoán.

### 17.8. Pipeline skeleton (minh họa, không chạy trực tiếp)

~~~yaml
name: mobile-release-example

# Pseudoworkflow - not a copy-paste GitHub Actions workflow.
trigger: protected-release-approval
jobs:
  reserve:
    actor: authorized-release-bot
    action: atomic-reserve-android-and-ios-identifiers
  android_build:
    needs: [reserve]
    action: build-signed-aab-with-reserved-code
  ios_build:
    needs: [reserve]
    action: archive-and-export-ipa-with-reserved-number
  inspect:
    needs: [android_build, ios_build]
    action: compare-final-binaries-with-manifest
  quality:
    needs: [inspect]
    action: run-targeted-and-mandatory-regressions
  publish:
    needs: [quality]
    require_manual_approval: true
    action: promote-exact-verified-builds
~~~

Ví dụ dùng **pseudoworkflow fields**, không phải file cấu hình GitHub/GitLab/Jenkins hợp lệ. Mục tiêu là trình bày dependencies và security boundary; khi triển khai thực phải dùng schema CI provider thật, token permissions, secrets policy và có các tests cạnh tranh.

### 17.9. Khi pipeline ở trạng thái BLOCKED

Nếu registry không truy cập được, iOS signing/provisioning bị hết hạn hoặc Play Console báo duplicate versionCode: **không tự đổi sang mã random/hardcode**, không bỏ check, không cấp thêm quyền cho PR chưa tin cậy. Đánh dấu `BLOCKED`, điều tra registry/store/signing và phát hành một candidate mới khi đã giải quyết.

## 18. Version trong giám sát, hỗ trợ và ứng phó sau rollout

### 18.1. Không chỉ đo tỷ lệ crash theo marketing version

`2.4.1` Android có thể có build 420102 RC và 420103 final, còn iOS có 312/313. Nếu dashboard gộp **tất cả theo "2.4.1"**, một crash chỉ ở RC2 có thể không được nhận diện.

Đề xuất chiều phân tích:

~~~text
platform
applicationId or bundle ID
marketing version
build code / build number
distribution channel / cohort
OS version / supported device class
backend API mode
release train / artifact ID
~~~

Gắn ít nhất **platform + app identity + build identifier** khi chẩn đoán. Với user data/privacy, chỉ thu metadata cần thiết và áp policy retention/sampling. **Không log raw token/notes/ảnh** để tìm build.

### 18.2. Metrics cho bản 2.4.1

| Chỉ số | Phân nhóm | Mục đích |
| --- | --- | --- |
| Crash-free upgrade sessions | Android 420103 vs R1 420100; iOS 313 vs 310 | Phát hiện crash do update |
| Failed app upgrade count | OS/device/build | Phát hiện install/eligibility issue |
| API error rate | 401/403/409/503 theo client build/backend | Phát hiện sai protocol/session |
| Offline sync ACK rate | Pending ops theo build/schema | Kiểm không mất outbox |
| App startup p95 | OS/device/build | Regression khi đổi dependencies |
| Media upload failures | Version/build/network state | Quyền file/OS ảnh |
| Store rollout adoption | Marketing/build/track | Có thể chuẩn bị API sunset chưa |
| Support tickets | App build + reproducible steps | Gắn lỗi với candidate đúng |

Các metric này cần denominator rõ và data quality. Một build mới có ít sessions hơn thì crash-free rate có thể chưa có ý nghĩa thống kê; không mở rollout chỉ vì vài thiết bị đầu tiên không crash.

### 18.3. Phép tính minh họa

Giả sử canary synthetic:

- Android 420103 có **2.000 upgrade sessions**, **12 sessions có crash**.
- iOS 313 có **1.200 upgrade sessions**, **3 sessions có crash**.

\[
\operatorname{CrashFreeUpgradeRate}
=100\%\times\left(1-\frac{\text{sessions with crash}}{\text{upgrade sessions}}\right).
\]

Suy ra:

\[
\begin{aligned}
\operatorname{Android}&=100\%\times(1-12/2000)=99.40\%,\\
\operatorname{iOS}&=100\%\times(1-3/1200)=99.75\%.
\end{aligned}
\]

**Đây là số học của fixture, không phải kết quả đo thật.** Nó không chứng minh iOS tốt hơn Android vì thiết bị/OS/sample khác nhau; cần baseline theo platform, confidence và review lỗi. Nếu 12 crashes Android đều do một migration làm mất data, **không** dùng tỷ lệ 99.4% để qua gate.

### 18.4. Build number và symbolication

Android stacktraces có thể cần mapping files của đúng minified build; iOS crashes cần dSYM/symbol UUID của đúng binary. Lưu **mapping/dSYM theo artifact hash/build ID**, bảo vệ quyền truy cập vì traces có thể chứa dữ liệu nhạy cảm. Không dùng mapping từ build 420102 để symbolicate 420103 vì marketing version đều 2.4.1.

### 18.5. Rollback thực tế khi build đã được cài

Nếu canary `2.4.1/420103` lỗi:

- **Pause rollout** để giảm số cài mới.
- Server-side disable feature nếu an toàn và đã được test.
- Xem backend compatibility đối với R1/R2.
- Chuẩn bị **2.4.2 hoặc hotfix build mới** có code lớn hơn để sửa; trên iOS dùng marketing/build theo release policy và App Store Connect rules.
- Không giả có thể “thay file 420103 bằng file khác cũng code 420103”.
- Không giả app đã cài tự trở về build 420100 chỉ vì dừng rollout.

Nếu database đã migrate, cần **roll-forward/repair** thay vì ép downgrade binary có nguy cơ mất dữ liệu.

### 18.6. Ngưỡng dừng rollout có owner

Một release plan ví dụ:

~~~text
STOP immediately on:
  confirmed cross-account data display
  confirmed loss of durable pending upload
  signing or package identity mismatch
  serious credential/privacy disclosure

PAUSE and review on:
  statistically meaningful crash/ANR regression
  401/403 or sync failure spikes after upgrade
  device-specific availability problem

CONTINUE only with:
  valid artifact/version provenance
  release manager + risk owner authorization
  monitoring window and fallback plan
~~~

Ngưỡng số lượng/tỷ lệ cần đặt theo product SLO và dữ liệu đủ tin cậy; không có số “mặc định” chung cho mọi ứng dụng. **Một sự cố privacy/security nghiêm trọng có thể chặn ngay dù crash rate rất thấp.**

### 18.7. Telemetry có thể đến muộn

User offline có thể không gửi crash/sync metrics ngay. Nếu dashboard hiện “0 lỗi” trong 5 phút sau rollout, điều đó **không** chứng minh offline-first app an toàn sau 24 giờ. Khi nhìn adoption, phân biệt **đã tải bản**, **đã cài**, **đã mở app**, **đã migrate DB** và **đã hoàn tất đồng bộ**; các sự kiện không đồng nhất.

### 18.8. User support script

Khi tiếp nhận một lỗi:

~~~text
Please open Settings > About in the app.
Record:
  Product version: 2.4.1
  Platform: Android or iOS
  Build: 420103 or 313
  Device OS version:
  Approximate event time (with timezone):
  Safe error/request ID if available:
Do NOT ask user to paste tokens, password or private photo URLs.
~~~

**Support cần cả marketing version và build number** để không nhầm hai RC cùng sản phẩm nhưng khác binary. Nếu bug chỉ trên feature branch build, đừng đề xuất user production nâng sang bản internal chưa được phê duyệt.

## 19. Hai mươi bốn phản mẫu quản lý version

### 19.1. Đổi versionName nhưng giữ nguyên versionCode khi tạo artifact mới

**Sai:** Store/publishing không coi marketing string là bộ đếm build. **Sửa:** cấp Android versionCode mới cho artifact mới khi kênh yêu cầu, theo namespace/ordering rules.

### 19.2. Reuse iOS CFBundleVersion cho IPA khác bytes

**Sai:** Upload/release provenance bị nhầm hoặc store từ chối. **Sửa:** mỗi uploaded build mới có build number theo phạm vi Apple yêu cầu và policy team.

### 19.3. Dùng SemVer packing làm versionCode mà không xét hotfix

**Sai:** Hotfix 2.4.1 có thể có mã nhỏ hơn feature RC 2.5.0 đã phân phối. **Sửa:** bộ cấp phát độc lập marketing version hoặc chiến lược dải/track được chứng minh.

### 19.4. Dùng Git commit count như unique counter toàn cửa hàng

**Sai:** Clone/branch/shallow checkout/rebase có thể trùng hoặc nhảy lùi. **Sửa:** commit SHA làm provenance; store build ID lấy từ allocator có scope đúng.

### 19.5. Dùng timestamp theo giây làm số build

**Sai:** Hai CI jobs cùng giây, timezone/clock drift, overflow/limit. **Sửa:** atomic counter có transaction và bounds.

### 19.6. Mỗi release branch giữ bộ đếm production riêng

**Sai:** Hai branches có thể cấp cùng Android code cho cùng applicationId. **Sửa:** cùng production app identity dùng nguồn cấp không xung đột.

### 19.7. Xóa reservation thất bại để tái sử dụng mã

**Sai:** Không biết store đã chấp nhận upload hay chưa; một race tạo hai artifacts cùng code. **Sửa:** giữ ABANDONED/unknown, đối chiếu store và cấp mới cho candidate khác.

### 19.8. Coi rerun pipeline luôn sinh đúng binary cũ

**Sai:** Runner, dependencies, timestamps, secrets/config, signing có thể đổi. **Sửa:** hash/artifact identity; cùng file retry upload, build lại phải verify/delta test.

### 19.9. Sửa Info.plist sau khi QA đã ký

**Sai:** Artifact mới, QA evidence không còn ứng với bytes cuối. **Sửa:** cấp version trước build, inspect archived values, promote build đã test.

### 19.10. Đọc Gradle defaultConfig và bỏ qua flavors

**Sai:** Variant/CI override có thể đổi applicationId/version code/manifest. **Sửa:** inspect final AAB/APK của production variant.

### 19.11. Debug và production dùng chung app identity vô tình

**Sai:** Debug app có thể overwrite/ảnh hưởng cài đặt hoặc data của production, lẫn signing. **Sửa:** tách app ID/bundle ID, push/deep link config và backend credentials rõ.

### 19.12. Đổi production applicationId để né trùng versionCode

**Sai:** Hệ điều hành/store coi là ứng dụng khác, mất upgrade path/sandbox. **Sửa:** giữ identity, sửa allocator và version ordering.

### 19.13. Gọi iOS CFBundleVersion là kiểu Int trong Info.plist

**Sai:** Đây là string có cú pháp/versioning rules; parse/comparison cần policy. **Sửa:** validate string, numeric components và portal constraints.

### 19.14. So build numbers theo chuỗi từ điển

**Sai:** "100" có thể bị xếp trước "99" theo lexical order. **Sửa:** parse theo numeric build format đã kiểm.

### 19.15. Tăng targetSdk rồi tưởng versionCode đã thay

**Sai:** OS target version khác app distribution version. **Sửa:** quản versionCode và test behavior/permissions riêng.

### 19.16. Dùng versionCode như local DB schema

**Sai:** App build thay không nhất thiết schema thay; schema migration có thể cần dù versionName chỉ patch. **Sửa:** schema version/migration chain độc lập.

### 19.17. Dùng app-version header làm authorization

**Sai:** Client có thể tự khai version. **Sửa:** server object/role/tenant authorization; attestation nếu có là protocol khác.

### 19.18. Cho rằng Google Play tracks có các sequence độc lập

**Sai:** Cùng applicationId có version ordering/track eligibility liên quan; reuse có thể fail. **Sửa:** registry scope rộng và check store state trước upload.

### 19.19. Cho rằng TestFlight build mới là production release

**Sai:** Uploaded/processed/tested/reviewed/published là các trạng thái khác. **Sửa:** lưu store build ID và promotion/approval state rõ.

### 19.20. Xem build code cao hơn là nâng dữ liệu an toàn

**Sai:** Feature RC có thể đã migrate schema7, hotfix branch chỉ hiểu schema6. **Sửa:** data/cohort compatibility tests trước phân phối.

### 19.21. Chỉ kiểm APK/IPA debug

**Sai:** Release variant có signing, permissions, entitlement, shrinker khác. **Sửa:** validate signed distribution artifact.

### 19.22. Gộp Android và iOS bằng build number giống nhau

**Sai:** Hai hệ có namespaces/limits/rules riêng. **Sửa:** release ID chung, platform build identifiers độc lập.

### 19.23. Giảm versionCode để “rollback” trên thiết bị đã nâng

**Sai:** Store/OS update rules và local schema không bảo đảm downgrade. **Sửa:** pause rollout, server mitigation, roll-forward hotfix với mã mới.

### 19.24. Scan/build xanh nên phát hành ngay

**Sai:** Version hợp lệ không chứng minh không mất dữ liệu, lỗi auth hoặc privacy. **Sửa:** security/data/QA release gate riêng, gắn đúng binary và monitor cohort.

## 20. Ma trận 64 ca kiểm thử version name, code, number và CI/CD

### 20.1. Cấu trúc test record

Mỗi ca `VER-01` đến `VER-64` có **input/fixture, expected, observed, environment, artifact/build ID, evidence và owner**. Không biến test chưa chạy thành PASS. Dùng test namespace và account synthetic để kiểm version mà không chạm production publishing/secrets.

### 20.2. Ma trận chi tiết

| ID | Tình huống/đầu vào | Kết quả mong đợi/bằng chứng | Tầng |
| --- | --- | --- | --- |
| VER-01 | Android versionName 2.4.1 | Binary chứa chuỗi đúng marketing manifest | Android metadata |
| VER-02 | Android versionCode 420103 | Binary chứa số đúng reservation | Android metadata |
| VER-03 | iOS marketing 2.4.1 | Archived app CFBundleShortVersionString đúng | iOS metadata |
| VER-04 | iOS build 313 | Archived app CFBundleVersion đúng | iOS metadata |
| VER-05 | Android versionCode 0/âm | Validator reject, không build production | Pre-build |
| VER-06 | Android versionCode không phải integer | Validator reject, error rõ | Pre-build |
| VER-07 | Android code quá numeric/store limit | Reject theo current policy, không wrap/truncate | Pre-upload |
| VER-08 | iOS build string rỗng/sai cú pháp | Reject theo Apple/policy, không silent normalize | Pre-build |
| VER-09 | Marketing version sai product format | Reject/hold release intent với lý do | Version policy |
| VER-10 | Android và iOS cùng marketing 2.4.1 | Build IDs khác nhau được quản độc lập | Cross-platform |
| VER-11 | Cùng Android applicationId, hai jobs đồng thời | Hai unique codes bằng atomic allocator | Concurrency |
| VER-12 | Cùng iOS bundle ID, hai jobs đồng thời | Unique build reservations theo policy | Concurrency |
| VER-13 | Hotfix chạy sau 2.5 feature RC | Mã mới không quay về code trước | Branch policy |
| VER-14 | Git shallow clone/commit count khác | Không làm build code thay sai | CI provenance |
| VER-15 | Hai jobs có cùng timestamp | Allocator vẫn cấp khác số | Concurrency |
| VER-16 | Retry allocate sau timeout | Idempotent key trả đúng immutable reservation | Registry |
| VER-17 | Attempt dùng key cũ với SHA khác | Reject hoặc cấp attempt mới, không tráo source | Registry/security |
| VER-18 | Job build fail sau reservation | Record ABANDONED, không reuse tùy tiện | Registry |
| VER-19 | Lost publish ACK sau upload | Query store state, không upload binary khác cùng code | Publisher |
| VER-20 | Manual upload ngoài CI tồn tại | Pre-upload store check phát hiện conflict | Publisher |
| VER-21 | Rebuild từ cùng SHA nhưng file hash khác | Không coi same artifact; review/delta tests | Provenance |
| VER-22 | Promotion đúng artifact testing→production | Giữ version/hashes/provenance theo store flow | Publisher |
| VER-23 | Debug applicationIdSuffix .dev | Debug không overwrite production namespace | Android variants |
| VER-24 | Staging flavor dùng cùng production ID ngoài ý định | Gate reject incorrect applicationId | Android variants |
| VER-25 | Android versionNameSuffix=-dev | Chỉ đúng variant, không leak vào release | Android variants |
| VER-26 | Per-ABI/output override versionCode | Ordering/limits/identity kiểm theo artifacts | Android variants |
| VER-27 | AAB/APK metadata sau Gradle build | Manifest khớp approved version and identity | Android binary |
| VER-28 | Android signing/upload identity | Đúng production signing reference | Android release |
| VER-29 | Android minSdk/targetSdk thay | Không bị nhầm với versionCode; OS tests lên lịch | Android platform |
| VER-30 | Runtime PackageInfo version read | About hiển thị đúng actual installed values | Android runtime |
| VER-31 | Xcode MARKETING_VERSION override | Final IPA không sai khác manifest | iOS build |
| VER-32 | Xcode CURRENT_PROJECT_VERSION override | Final app CFBundleVersion đúng reservation | iOS build |
| VER-33 | Generated Info.plist vs checked-in plist | Đọc đúng archived resolved values | iOS build |
| VER-34 | iOS extension/widget version metadata | Đồng bộ/compatible theo distribution rules | iOS packaging |
| VER-35 | iOS archive signing/provisioning | Production Bundle ID/team/entitlements đúng | iOS release |
| VER-36 | Runtime Bundle.main version read | About hiển thị 2.4.1 (313), không hardcoded | iOS runtime |
| VER-37 | iOS lexical comparison 99 vs 100 | Validator numeric ordering đúng | Version logic |
| VER-38 | TestFlight build upload duplicate | Gate phát hiện/reject, không overwrite | Store validation |
| VER-39 | App Store Connect marketing version chronology | Kiểm policy thật; không assume downgrade được | Store |
| VER-40 | Same build number across different iOS marketing versions | Internal allocator policy rõ, portal validation | Version policy |
| VER-41 | Signed Android app update từ 420100→420103 | Identity/signing/update ordering đúng | Android install |
| VER-42 | Update track cho tester 420101→420103 | Không auto-promote nếu schema incompatible | Track compatibility |
| VER-43 | iOS TestFlight 2.5 RC→2.4 hotfix | Chặn “downgrade logic” khi chưa có plan | Track/data |
| VER-44 | DB schema 6→7 khi R2 được cài | Migration riêng, không suy từ build number | Data migration |
| VER-45 | App patch 2.4.0→2.4.1, schema giữ 6 | Không tự xóa DB hoặc tạo schema mới vô cớ | Data lifecycle |
| VER-46 | Pending OP-704-1 qua app upgrade | Stable op ID/owner/file, không duplicate | Offline |
| VER-47 | A logout, B login, A callback muộn | Không hiện A data trong B dù app version khác | Authorization |
| VER-48 | R1 mobile + backend dual API | Client cũ vẫn chạy theo support contract | Backend compatibility |
| VER-49 | Client gửi fake X-App-Version | Không bypass role/tenant/authorization | Security |
| VER-50 | Forced-update flow khi offline | Không làm mất pending drafts/outbox | Product/data |
| VER-51 | Android release BuildConfig/PackageInfo mismatch | Binary source of truth, issue traced | Diagnostics |
| VER-52 | iOS app target correct, extension wrong | Packaging gate fail/review, không bỏ qua | iOS binary |
| VER-53 | Source tag bị move hoặc SHA mismatch | Provenance validator reject | SCM security |
| VER-54 | PR không tin cậy gọi production allocator | Denied, no signing/publishing permission | CI security |
| VER-55 | SHA/signing/hash đã QA khác upload | Stop; issue new candidate/delta review | Release gate |
| VER-56 | Dependency lock changed after QA | Invalidate impacted evidence, rebuild/test | Provenance |
| VER-57 | Runtime logs build metadata | Có version/build nhưng không secrets/PII | Privacy |
| VER-58 | Crash symbolication build 420103 | Dùng đúng mapping/dSYM theo artifact | Diagnostics |
| VER-59 | Canary 2.4.1 vs 2.4.0 | Metrics theo platform/build/cohort/denominator | Monitoring |
| VER-60 | Rollout paused after installed builds | Không giả các máy đã cài tự downgrade | Recovery |
| VER-61 | Build registry near numeric limit | Early alert/review, no wrap to lower code | Operations |
| VER-62 | No store access trong CI validation | BLOCKED, không tự coi mock state là PASS | Governance |
| VER-63 | QA matrix gộp 420102 và 420103 | Gate phát hiện artifact mismatch | Release evidence |
| VER-64 | Final app version release gate | No collisions, metadata/signing/QA/data/security valid | Governance |

### 20.3. Tách bốn kiểu kết quả

| Trạng thái | Định nghĩa | Có phải PASS? |
| --- | --- | --- |
| **PASS** | Chạy trên đúng source/artifact, observed = expected | Có, trong phạm vi test |
| **FAIL** | Đã chạy, vi phạm expected | Không; root cause và fix |
| **BLOCKED** | Thiếu store access, device, signing, registry | Không; không giả đã kiểm |
| **NOT_RUN** | Chưa thực thi | Không |
| **N/A** | Thật sự không có bề mặt/variant, có justification | Không cộng thành PASS |
| **ACCEPTED_EXCEPTION** | Residual risk được owner phê duyệt theo policy | Không tự chuyển failing mandatory gate thành PASS |

Một release có 63/64 cases PASS nhưng **VER-46 FAIL làm mất pending operation** vẫn là **NO GO**. Không áp dụng tỷ lệ phần trăm chung để hợp thức mất dữ liệu hoặc cấp mã trùng.

### 20.4. Test pre-build khác post-build

~~~text
Pre-build:
  manifest has marketing=2.4.1 and code=420103
  registry reservation is unique and authorized
  CI sourceSHA and branch are approved

Post-build:
  final AAB actually contains versionName=2.4.1, code=420103
  signed IPA actually contains CFBundleShortVersionString=2.4.1,
    CFBundleVersion=313
  final IDs, signing and hashes match QA release manifest
~~~

Nếu một **CI plugin override** làm versionCode thành 420102, pre-build PASS nhưng post-build FAIL. Đó là lý do cần cả hai bước.

### 20.5. Test concurrency có thể tái hiện

Một integration test allocator dùng hai requests **cùng lúc** và một barrier để cả hai đòi code kế tiếp:

~~~text
Given currentNext(Android, production app) = 420102
When two distinct authorized build attempts reserve concurrently
Then:
  allocated values are distinct
  {420102, 420103} as a set (order may vary)
  counter next = 420104
  unique database constraints hold
  both allocation records have immutable source SHAs
~~~

Không assert job nào **nhất định** được 420102 nếu scheduler race nondeterministic. Với retry cùng **idempotency key**, kỳ vọng **một** reservation; với hai attempts khác key, kỳ vọng **hai mã khác nhau**.

### 20.6. Device install/upgrade tests không nên phá dữ liệu thật

Test `VER-41..47` phải dùng ứng dụng/thiết bị sandbox, accounts synthetic và local DB fixtures. Thử over-install với signed compatible builds theo capability của platform, không sửa versionCode/Bundle ID trên binary đã phát hành của người dùng. Việc giả lập app schema7 rồi “downgrade” sang schema6 có thể phá local fixture; phải có backup/test device scope.

### 20.7. Điều không thể xác nhận chỉ bằng unit tests

- Google Play hay App Store Connect **đã chấp nhận** build đó chưa.
- Store track eligibility sẽ đưa user vào build nào.
- APK split installation hoặc iOS extension packaging có thực sự đúng không.
- Signing/update compatibility trên thiết bị thật.
- App v2 có migrate DB bản v1/ảnh pending không.
- Backend còn phục vụ khách offline đời cũ không.

Những thuộc tính này cần **store/CI/device/API integration evidence**; nếu chưa có, giữ trạng thái BLOCKED hoặc NOT_RUN, không suy từ regex/version parser.

## 21. Tình huống nghiệm thu: FieldInspection hotfix 2.4.1 giữa feature train 2.5.0

### 21.1. Định nghĩa snapshot

Đội release dùng registry cấp số trung tâm theo `applicationId`/`Bundle ID` production, nhưng backend và database vẫn đang được nâng độc lập. Kịch bản bắt đầu với người dùng cài **2.4.0**, các pipelines bắt đầu tạo RC 2.5.0 và phải chèn hotfix 2.4.1.

| Trường | Giá trị synthetic | Mục đích |
| --- | --- | --- |
| Test run | `run-version-042` | Chỉ là dữ liệu bài |
| Android production app ID | `com.example.fieldinspection` | Namespace versionCode |
| iOS production bundle ID | `com.example.fieldinspection` | Namespace CFBundleVersion |
| Android đang production | `2.4.0 (420100)` | Baseline |
| iOS đang production | `2.4.0 (310)` | Baseline |
| Feature branch | `release/2.5.0` | Có khả năng chuyển DB schema 7 |
| Hotfix branch | `hotfix/2.4.1` | Giữ schema 6 để sửa bug ảnh |
| Dữ liệu R1 offline | **28** biên bản, **6** ảnh staged chờ upload | Synthetic fixture |
| Biên bản chính | `INSP-704` | Thuộc INSPECTOR-A |
| Upload chính | `OP-704-1` | Stable op ID |
| User A | `INSPECTOR-A / TENANT-NORTH` | Chủ sở hữu |
| User B | `INSPECTOR-B / TENANT-SOUTH` | Không được xem A |
| Backend | `api-v1 + api-v2` | Compatibility window |
| Thời điểm giả | **15/12/2026, UTC** | Test script, không phải publish log |

**Các số liệu, builds, trạng thái kiểm thử và quyết định trong mục 21 hoàn toàn giả định.** Không có build, store upload hay device test thực tế nào được thực hiện để viết bài. Không dùng mục này làm release approval trong hệ thống thật.

### 21.2. Lịch cấp số đã được mô phỏng

| Thời điểm UTC giả | Pipeline/build | Marketing | Android versionCode | iOS build | Registry state giả định |
| --- | --- | --- | ---: | ---: | --- |
| 09:00 | Production trước đó | `2.4.0` | **420100** | **310** | PUBLISHED |
| 09:10 | Feature RC1 | `2.5.0` | **420101** | **311** | BUILT/TESTING |
| 09:20 | Hotfix RC1 | `2.4.1` | **420102** | **312** | BUILT/TESTING |
| 09:35 | Hotfix RC2 | `2.4.1` | **420103** | **313** | CANDIDATE |
| 09:45 | Feature RC2 | `2.5.0` | **420104** | **314** | CANDIDATE |

Lịch này **cố ý** dùng build IDs tăng theo thời điểm cấp phát, không đóng gói SemVer trong số. Nếu feature RC1 chưa được upload store, mã 420101/311 vẫn có thể là **reservation nội bộ** và có thể để gap; lịch sử chính xác phải phân biệt **reserved, built, uploaded, published**.

Nếu hai jobs 09:35/09:45 đồng thời thực sự, ai nhận 420103/420104 có thể đảo theo lịch scheduler. Invariant là **hai số khác nhau**, không phải pipeline nào nhất định luôn được số nhỏ hơn.

### 21.3. Điểm xung đột được tìm thấy

Giả sử code cũ tính:

~~~text
androidCode = major*1_000_000 + minor*10_000
            + patch*100 + rcAttempt

feature 2.5.0-rc1 = 2,050,001
hotfix 2.4.1-rc2 = 2,040,102

hotfixCode < featureCode
~~~

Nếu tester cùng app identity đã cài feature build có mã lớn hơn, hotfix số thấp hơn có thể không được coi là update bình thường. **Thay `versionName` không giải quyết**. Đề xuất allocator độc lập marketing version:

~~~text
previous production: 420100
feature RC1:        420101
hotfix RC1:         420102
hotfix RC2:         420103
feature RC2:        420104
~~~

Nhưng dù mã đã tăng, còn phải giải quyết **schema 7 tester→schema 6 hotfix** và iOS marketing-version chronology/track rules. **Số mới ngăn một loại collision, không ngăn data incompatibility.**

### 21.4. Hai lượt CI song song giả định

Khi registry đang ở next=`420105`, hai build attempts được tạo đồng thời:

~~~text
request-1:
  app=com.example.fieldinspection
  source=SHA-HOTFIX-3
  marketing=2.4.1
  attempt=H-03

request-2:
  app=com.example.fieldinspection
  source=SHA-FEATURE-3
  marketing=2.5.0
  attempt=F-03

Atomic allocator expected:
  assigned codes = {420105, 420106}
  no duplicate
  next=420107
  request-specific binding immutable
~~~

**Không** gán trước request-1 chắc chắn được 420105; test concurrency chỉ kỳ vọng tính duy nhất và thứ tự cấp phát có thể kiểm toán. Khi request-1 timeout sau commit, retry cùng idempotency key **không** tự nhảy sang 420107 nếu cùng immutable attempt.

### 21.5. QA kiểm hotfix RC2 đúng artifact

Giả định release manifest có:

~~~text
release_id: fieldinspection-2.4.1-hotfix-rc2
source_sha: SHA-HOTFIX-2 (synthetic)

Android:
  versionName: 2.4.1
  versionCode: 420103
  applicationId: com.example.fieldinspection
  artifact_sha256: must be computed

iOS:
  CFBundleShortVersionString: 2.4.1
  CFBundleVersion: 313
  CFBundleIdentifier: com.example.fieldinspection
  artifact_sha256: must be computed

No post-QA rebuild allowed without revalidation.
~~~

QA cần inspect metadata **đã đóng gói**, signing và file hash, không chỉ so một release note trong ticket. Nếu build script override iOS extension build thành **312**, candidate bị giữ lại để kiểm packaging requirements; không tự sửa Info.plist trong IPA đã QA rồi phát.

### 21.6. Kiểm nâng app với dữ liệu offline

Fixture trước update:

~~~text
App installed:
  marketing=2.4.0
  Android build=420100 / iOS build=310
  local schema=6
  records=28
  staged pending photos=6
  operation OP-704-1:
    owner=INSPECTOR-A / TENANT-NORTH
    state=PENDING

After installing hotfix 2.4.1:
  local schema still 6
  records=28
  pending photos=6 before ACK
  OP-704-1 unchanged
  user authentication/owner still validated
~~~

Khi network online và backend xác thực quyền A, operation được retry theo contract idempotency; **không tạo operation ID mới chỉ vì app build tăng**. Nếu trước ACK mất một staged original hoặc B thấy ảnh của A, release **NO GO** dù numbers hợp lệ.

### 21.7. Test account switch độc lập marketing version

1. A có dữ liệu offline, bắt đầu tải ảnh `INSP-704`.
2. Callback response được giữ ở test server.
3. A logout, B login trên candidate hotfix.
4. Callback A đến muộn.
5. UI/cache/local DB của B **không** nhận dữ liệu A.
6. Backend từ chối B truy cập `INSP-704` dù B gửi fake app version lớn.

**Expected authorization** không dựa trên mã 420103 hay 313; đó là ràng buộc account/tenant/record từ server và local state.

### 21.8. Điểm dừng với feature RC2

Nếu QA tester đã cài **2.5.0 RC/schema 7**, đừng mặc định gửi hotfix **2.4.1/schema 6** chỉ vì Android 420103 cao hơn 420101. App mới có thể không mở được local schema 7. Các lựa chọn hợp lệ tùy thiết kế: giữ testing cohort riêng, dùng `.dev` identity, phát feature RC2 chứa fix hoặc tạo migration đọc ngược đã test (thường khó). Điều kiện store/tracks iOS cũng phải được kiểm.

**Quản lý build code phải gắn với ma trận cài đặt**, không chỉ dải số:

| Installed | Candidate | Numeric observation | Data decision |
| --- | --- | --- | --- |
| 2.4.0/schema6 | 2.4.1/schema6 | New build ID | Đường hotfix dự kiến, vẫn cần QA |
| 2.4.0/schema6 | 2.5.0/schema7 | New build ID | Có migration 6→7 được test |
| 2.5.0 RC/schema7 | 2.4.1/schema6 | Android code có thể tăng | **Không tự chấp nhận downgrade** |
| 2.5.0 RC/schema7 | 2.5.0 RC2/schema7 | New build ID | Kiểm schema/feature deltas |

### 21.9. Tình huống lỗi ở RC1: NO GO

Giả định kết quả **mô phỏng**:

- Hotfix RC1 Android có `versionCode=420102`, nhưng registry record bị gắn **source SHA khác** do rerun pipeline.
- iOS RC1 build **312** có extension Info.plist còn build **310**, chưa được kiểm theo policy phân phối.
- Bài upgrade offline làm mất **1/6** file staged vì image cache cleanup.

**Kết luận: NO GO**. Lỗi version provenance, extension packaging và mất dữ liệu đều chưa đạt. Không chỉ tăng code lên 420103 rồi nói lỗi đã hết; phải sửa root causes, build RC2, inspect signed binaries và retest old-data upgrade.

### 21.10. Điều kiện giả định của RC2

Giả sử RC2 sửa các vấn đề trên:

1. Registry cấp đúng Android code 420103 và iOS build 313, không trùng.
2. Source SHA/lockfiles/artifact hashes được ghi và so khớp.
3. Android AAB và iOS archived app có marketing/version đúng; embedded targets hợp lệ.
4. Data upgrade 2.4.0→2.4.1 giữ 28 records/6 files/operation ID.
5. A→B negative tests và backend authorization PASS.
6. Store upload eligibility được kiểm bằng **nguồn chính thức** cho đúng app/track/version.
7. Release/QA/security owners có bằng chứng và rollout/incident plan.

Trong bài, đây vẫn là **giả định điều kiện**, không phải test đã chạy hay phê duyệt thật. Không đưa một hàng `PASS` vào release dossier production chỉ dựa trên mô tả này.

### 21.11. Mười sáu tiêu chí nghiệm thu

| ID | Tiêu chí | Minh chứng cần có |
| --- | --- | --- |
| VERS-01 | Marketing version 2.4.1 có release plan/owner | Tag, branch, changelog, product approval |
| VERS-02 | Android versionCode unique và tăng hợp lệ | Registry + store code history across tracks |
| VERS-03 | iOS build 313 hợp lệ theo policy/portal | Registry + App Store Connect build/version state |
| VERS-04 | Hai platform dùng đúng production identities | Final AAB/IPA bundle/app IDs, signing |
| VERS-05 | Không có concurrent allocator race | Transaction/unique constraint integration tests |
| VERS-06 | Retry/rebuild không reuse code sai | Immutable reservation/source SHA/artifact binding |
| VERS-07 | Android binary chứa 2.4.1/420103 | Artifact metadata inspect |
| VERS-08 | iOS archive chứa 2.4.1/313 | Final Info.plist/embedded target validation |
| VERS-09 | QA thực hiện trên đúng signed candidate | Source/lock/build/hash/provenance linked |
| VERS-10 | Store tracks/marketing ordering phù hợp | Play/TestFlight/ASC eligibility review |
| VERS-11 | Upgrade 2.4.0→2.4.1 không mất dữ liệu | 28 records, 6 files, OP-704-1 retained |
| VERS-12 | Branch 2.5/schema7 không bị downgrade logic | Cohort/track/migration policy verified |
| VERS-13 | Backend old/new client support đúng | API/authorization/idempotency integration |
| VERS-14 | Runtime About và diagnostics đúng build | PackageInfo/Bundle.main, privacy-safe logs |
| VERS-15 | Security/privacy/build configuration đạt | No debug trust/signing/permissions drift |
| VERS-16 | Rollout và khôi phục có người phụ trách | Go/no-go approval, monitor/pause/hotfix plan |

### 21.12. Chấm gate: không dùng tỷ lệ tổng thay điều kiện bắt buộc

| Giai đoạn | Lý do | Quyết định mô phỏng |
| --- | --- | --- |
| RC1 | SHA binding sai, extension chưa kiểm, mất 1 file | **NO GO** |
| RC2 trước upload | Thiếu store eligibility evidence | **BLOCKED/NO GO** đến khi có |
| RC2 với đủ 16 VERS items đạt và approvals | Giả định artifact/protocol/data/safety đều đạt | Có thể **CONDITIONAL GO** |
| Canary phát hiện lost OP-704-1 | Critical integrity regression | **STOP rollout / incident / fix** |

**Không** suy ra rằng đã upload/publish thành công chỉ vì các điều kiện được viết thành bảng. Trong release thật, mỗi tiêu chí cần link tới test result hoặc artifact, trạng thái PASS/FAIL/NOT_RUN/BLOCKED và reviewer.

### 21.13. Chỉ số học tập: số code không thể cộng dồn như số người dùng

Các code đã cấp `420100..420104` là **năm định danh khác nhau**; không lấy tổng 420100+420101+... làm “số lượng release”. Cần đếm:

- **1** production baseline build;
- **2** feature candidates;
- **2** hotfix candidates;
- trạng thái upload/published riêng của từng build (chưa có evidence thật).

Nếu một build bị ABANDONED, dải số có thể bị nhảy; không cần liên tục mới đủ chất lượng. Điều quan trọng là **mã không bị tái sử dụng/tráo artifact** và ordering phù hợp release plan.

### 21.14. Hồ sơ nghiệm thu cuối

~~~text
Release-readiness dossier:
  release ID and product version
  source commit, dependency locks and toolchain versions
  Android app ID + code/name + signed artifact hash
  iOS bundle ID + build/marketing + archive/IPA hash
  allocation registry entries and idempotency keys
  store track/version eligibility and upload state
  VER-01..VER-64 results as applicable
  VERS-01..VERS-16 evidence and reviewers
  old-data upgrade/backward API compatibility results
  security/privacy/signing approvals
  staged rollout and incident/roll-forward runbook
~~~

Hồ sơ này chứng minh **quy trình ra quyết định có thể kiểm toán**, không cam kết không có mọi lỗi. Nếu binaries được rebuild, tất cả evidence liên quan phải đánh giá lại.

## 22. Bài tập độc lập: WarehouseAudit 1.7.5 hotfix và 2.0.0 beta

### 22.1. Bối cảnh bài tập

Ứng dụng **WarehouseAudit Mobile** dùng Android và iOS để kiểm kho, chụp ảnh hàng hóa, lưu phiếu ngoại tuyến rồi gửi API. Đội đang có **1.7.4** production và chuẩn bị **2.0.0 beta**. Một lỗi làm mất preview ảnh ở phiên bản production yêu cầu **1.7.5 hotfix**, nhưng pipeline 2.0.0 beta đã cấp build trước.

Người học đóng vai release engineer, phải xây **quy ước marketing/build numbers**, cấp số không xung đột, kiểm artifacts, thiết kế tests old-data upgrade và viết **go/no-go decision**.

**Đây là bài độc lập**, không dùng số 420100/310, INSP-704 hoặc dataset 28/6 của FieldInspection. Các version, accounts và store states sau đây đều **synthetic**, không phải build đã tồn tại.

### 22.2. Dữ kiện bắt buộc

| Thuộc tính | Giá trị | Mục đích |
| --- | --- | --- |
| Test run | `run-warehouse-880` | Namespace riêng |
| Android production app ID | `com.example.warehouseaudit` | Không phải package thật |
| iOS production Bundle ID | `com.example.warehouseaudit` | Namespace iOS độc lập |
| Android dev app ID | `com.example.warehouseaudit.dev` | Ứng dụng thử riêng |
| iOS dev Bundle ID | `com.example.warehouseaudit.dev` | Signing/config riêng |
| App đang phát hành | `1.7.4` | Marketing version baseline |
| Android code baseline | **730010** | Đã production giả định |
| iOS build baseline | **850** | Đã production giả định |
| Feature branch | `release/2.0.0` | Có thay schema local |
| Hotfix branch | `hotfix/1.7.5` | Sửa preview, giữ schema cũ |
| Feature beta first allocation | Android **730011**, iOS **851** | Reserved/built trước hotfix |
| Allocator next values | Android **730012**, iOS **852** | Dành cho next approved attempts |
| Local DB production | **schema 8** | Hotfix vẫn hiểu schema 8 |
| Local DB feature | **schema 9** | Có migration từ 8 |
| Tenant C | `DEPOT-WEST` | Quyền dữ liệu C |
| Account C | `AUDITOR-C` | Có phiếu INV-880 |
| Tenant D | `DEPOT-EAST` | Không có quyền phiếu C |
| Account D | `AUDITOR-D` | Negative test |
| Pending records/assets | **36** phiếu, **9** ảnh staged | Synthetic baseline |
| Pending operation | `OP-INV-880-1` | Owner C/WEST |
| Backend | `inventory-api-v2 + v3` | Compatibility window |
| Ngày mô phỏng | **16/12/2026** | Không phải release history |

### 22.3. Nhiệm vụ A — đặt tên phiên bản

1. Viết marketing version cho **beta 2.0.0** và **hotfix 1.7.5** dưới dạng Android `versionName`/iOS `CFBundleShortVersionString` theo policy được chọn.
2. Xác định nơi lưu **beta/rc iteration**, không giả Apple marketing field chấp nhận bất kỳ suffix tùy ý.
3. Phân biệt `applicationId/CFBundleIdentifier` với marketing/build values.
4. Định nghĩa khi nào marketing version thay đổi và khi nào chỉ thay build number.
5. Nêu vì sao không được đổi production app ID để tránh trùng code.
6. Xác định platform-specific release notes nếu beta mới có tính năng chỉ hỗ trợ iOS.

### 22.4. Nhiệm vụ B — cấp số khi hai pipelines song song

Giả sử hai build attempts mới đến gần như cùng lúc:

- `H-01`: hotfix 1.7.5 Android/iOS.
- `F-02`: feature 2.0.0 Android/iOS RC2.

Với counter next Android **730012**, iOS **852**:

1. Ghi **hai số khác nhau** cho Android, ví dụ 730012/730013.
2. Ghi **hai số khác nhau** cho iOS, ví dụ 852/853.
3. Thử cả hai thứ tự cấp phát, không ấn định job H luôn được số nhỏ.
4. Sau cả hai requests, counter next phải là Android **730014**, iOS **854**.
5. Mô tả tình huống H-01 bị timeout sau reservation commit rồi retry cùng key.
6. Mô tả H-01 được rebuild với source SHA khác: **không được tái sử dụng** reservation cũ.
7. Thiết kế điều kiện registry query trước upload nếu có người upload thủ công.
8. Giải thích vì sao gaps khi job failed/abandoned **được chấp nhận**.

**Không** dùng số của FieldInspection để tính tiếp. Cặp Android/iOS allocations được quản ở hai namespaces độc lập, dù cùng release train.

### 22.5. Nhiệm vụ C — chỉ ra lỗi của SemVer packing

Một teammate đề xuất công thức:

\[
\mathrm{code}=10^6\cdot\mathrm{major}
+10^4\cdot\mathrm{minor}
+10^2\cdot\mathrm{patch}
+\mathrm{attempt}.
\]

Tính:

- `code(1.7.5, attempt=2)`.
- `code(2.0.0, attempt=1)`.

So thứ tự và giải thích vì sao công thức làm bản hotfix có thể **không thay được beta đã cài** trong cùng applicationId/track. Sau đó giải thích **vì sao dùng mã 730012/730013 khắc phục thứ tự cấp mã nhưng không chứng minh beta schema 9→hotfix schema 8 an toàn**.

### 22.6. Nhiệm vụ D — version metadata Android/iOS

1. Viết `defaultConfig` của Android hotfix với `versionName="1.7.5"`, `versionCode` được cấp hợp lệ và `applicationId` production.
2. Viết build parameters Xcode `MARKETING_VERSION=1.7.5`, `CURRENT_PROJECT_VERSION=` với số được cấp từ allocator.
3. Đọc version **từ artifact** thay vì một dòng cấu hình.
4. Mô tả bước inspect Android AAB/APK metadata; kiểm signing và flavor đúng.
5. Mô tả bước inspect iOS archived Info.plist, embedded widgets/extensions, entitlements và signing.
6. Đặt scheme/flavor dev với ID `.dev` riêng để kiểm 2.0 beta không ảnh hưởng production sandbox.
7. So release manifest hash/source SHA với artifact đã QA.
8. Thiết kế một negative test: app iOS đúng build 852 nhưng widget vẫn build 850.

### 22.7. Nhiệm vụ E — dữ liệu offline và backend

Khi người dùng đã cài 1.7.4 có:

~~~text
local DB schema = 8
inventory records = 36
staged pending assets = 9
OP-INV-880-1:
  ownerAccount = AUDITOR-C
  tenantId = DEPOT-WEST
  state = PENDING
~~~

Yêu cầu:

1. Test over-install `1.7.4→1.7.5`, giữ schema 8 nếu hotfix không đổi schema.
2. Test `1.7.4→2.0.0`, schema 8→9 có migration thực.
3. Không ép `2.0.0 beta/schema9→1.7.5/schema8` khi chưa có recovery/migration strategy.
4. Kiểm 36 records/9 staged files/operation ID còn nguyên **trước remote ACK**.
5. Sau timeout/lost ACK, retry cùng `OP-INV-880-1` và kiểm server ledger.
6. Sau C logout/D login, callback C không hiện trong D UI/cache/DB.
7. Kiểm R1/R2 mobile clients với dual API inventory-v2+v3.
8. Không dùng client version header làm quyền truy cập tenant.

### 22.8. Nhiệm vụ F — release gate và monitoring

Tạo ít nhất **18 tests**, bao gồm:

- Registry uniqueness dưới concurrency, retry allocation, manual store upload conflict.
- Android/iOS final artifact metadata và signing.
- Marketing suffix/format policy, debug/staging identity.
- Release candidate QA hash/source/lockfiles.
- Feature beta→hotfix downgrade logic.
- 36 records/9 assets migration.
- Backend compatibility, owner/tenant authorization.
- TestFlight/Play track eligibility.
- Crash/sync/upgrade funnel monitoring.

Mỗi test phải có expected/observed/build/env/owner. Thiết kế **ít nhất 12 mandatory gates** và quy tắc dừng rollout khi có mất dữ liệu hoặc sai account.

### 22.9. Tự đối chiếu số học

| Đại lượng | Phép tính | Kết quả |
| --- | --- | --- |
| Hotfix packed code | 1×1.000.000 + 7×10.000 + 5×100 + 2 | **1.070.502** |
| Feature packed code | 2×1.000.000 + 0×10.000 + 0×100 + 1 | **2.000.001** |
| Quan hệ packed codes | 1.070.502 vs 2.000.001 | **Hotfix thấp hơn feature** |
| Android two allocations | 730012 và 730013 | Hai mã khác nhau |
| Android next counter | 730012 + 2 | **730014** |
| iOS two allocations | 852 và 853 | Hai mã khác nhau |
| iOS next counter | 852 + 2 | **854** |
| Số phiếu cần giữ sau upgrade | Theo fixture | **36/36** |
| Số ảnh staged cần giữ trước ACK | Theo fixture | **9/9** |
| Chỉ còn 8 ảnh nếu một file mất | 8/9×100% | **≈88,89%, FAIL** |

Số học nói **packed code trật tự ra sao**, nhưng không chứng minh một build sẽ được Play/App Store Connect chấp nhận. Những kênh đó phải được kiểm theo identity/tracks/portal thực; beta 2.0.0 có thể không có update path hợp lệ về marketing 1.7.5 dù iOS build tăng.

### 22.10. Tự đối chiếu về quyết định phát hành

Giả sử H-01 hotfix:

- Android AAB đúng `1.7.5/730012`, iOS IPA đúng `1.7.5/852`.
- Build provenance/registry không collision.
- **Nhưng** after-upgrade test chỉ còn **8/9** original pending files.
- iOS extension build mismatch vẫn chưa được xác minh.

**Đáp án: NO GO**. Mã version hợp lệ không cứu mất dữ liệu hoặc lỗi packaging chưa kiểm. Phải sửa file lifecycle, rebuild thành candidate mới có identifiers mới, chạy lại old-data upgrade và inspect embedded targets.

Nếu các lỗi được sửa trong RC2 với full evidence và store eligibility PASS, release owner có thể xem **CONDITIONAL GO** cho cohort phù hợp với schema 8, **không** tự gửi hotfix tới beta testers schema 9. Quyết định phải có approval thật trong sản phẩm thực.

### 22.11. Bài làm cần nộp

- **Version policy:** marketing format/branch/allocator scope/bounds/permissions.
- **Allocation audit:** requests H/F, idempotency behavior, next counters.
- **Artifact manifest:** source SHA, Android/iOS identifiers, hashes, signing references.
- **Compatibility matrix:** app 1.7.4/1.7.5/2.0.0, schema 8/9, backend v2/v3.
- **Test matrix và release decision:** observed/evidence (không giả PASS), mandatory gates, owner, rollout/rollback.
- **Risk register:** những chỗ còn unknown và phương án không gây mất dữ liệu.

### 22.12. Hai mươi câu hỏi tự kiểm tra

1. Vì sao versionName không thay versionCode?
2. Marketing version và build number khác nhau về nhịp tăng thế nào?
3. Android versionCode là kiểu gì, iOS CFBundleVersion là kiểu gì?
4. Cùng marketing version có thể có hai RC khác build number không?
5. Vì sao versionCode không cần chứa major/minor/patch?
6. Nếu hai jobs xin số cùng lúc, invariant nào quan trọng hơn job nhận số nào?
7. Tại sao không dùng timestamp hoặc Git commit count làm allocator mặc định?
8. Khi upload timeout, bước nào giúp tránh nạp file khác cùng mã?
9. Vì sao version manifest phải chứa source SHA và artifact hash?
10. Nếu iOS app version đúng nhưng extension version sai, làm gì?
11. Khi nào debug applicationIdSuffix ngăn xung đột với app production?
12. Vì sao không được đổi production app identity để tránh duplicate?
13. Tại sao versionCode lớn hơn không chứng minh downgrade schema an toàn?
14. Forced update có thể làm gì với offline drafts?
15. Backend có nên tin `X-App-Version` để cấp quyền không?
16. Khi nào một TestFlight build thực sự trở thành bản phát hành production?
17. Pause rollout có hạ cấp các thiết bị đã cài không?
18. Khi nào phải cấp code mới cho một rebuild từ cùng commit?
19. Vì sao 8/9 pending assets không thể được chấp nhận như pass của mandatory data gate?
20. Tại sao build number của Android và iOS không phải một dải số chung?

## 23. Runbook xử lý sự cố về version, build và phân phối

### 23.1. Nguyên tắc khi gặp lỗi store version

Đừng lập tức sửa `versionName`/`CFBundleShortVersionString` hoặc chọn một mã rất lớn. Trước tiên phân loại:

- **Syntax/range:** giá trị vi phạm quy tắc nền tảng/store.
- **Collision/ordering:** mã đã tồn tại hoặc không phù hợp thứ tự cập nhật.
- **Identity/signing:** applicationId/Bundle ID/chữ ký sai.
- **Configuration:** Gradle variant/Info.plist extension ghi khác release manifest.
- **Artifact mismatch:** build được upload không phải build đã QA.
- **Track/version chronology:** marketing version, app review hoặc eligibility không phù hợp.
- **Data compatibility:** numeric build hợp lệ nhưng schema/API không hỗ trợ installed state.

Phân loại giúp tránh “fix một lỗi bằng cách tạo lỗi mới”. Version incident là **release engineering incident**, không tự động là bug sản phẩm cho người dùng; tuy nhiên nếu đã ship sai binary, nó có thể thành incident về dữ liệu/availability/security.

### 23.2. Runbook A — Google Play báo versionCode đã dùng hoặc không thể cập nhật

1. Ghi **applicationId**, versionName/versionCode của **AAB upload thực**, track mục tiêu và store error code/message.
2. Kiểm code có từng upload ở **bất kỳ track liên quan tới cùng app identity** không.
3. So allocator registry: reservation, source SHA, uploaded/published state.
4. Kiểm có manual upload ngoài CI hoặc job retry với file khác không.
5. Nếu binary mới thực sự cần publish, cấp **versionCode mới có ordering/range hợp lệ**, không tái sử dụng mã.
6. Rebuild/sign và **inspect final artifact**; không patch AAB metadata ngoài quy trình.
7. Chạy QA/delta review trên candidate mới, cập nhật hash/manifest và store upload state.
8. Nếu track device eligibility/downgrade logic khác, kiểm update path/schema trước khi promote.

**Không** đổi production applicationId để “làm mới bộ đếm”; đó có thể là app khác và không thay bản production hiện có.

### 23.3. Runbook B — App Store Connect từ chối build number hoặc marketing version

1. Ghi final `CFBundleIdentifier`, `CFBundleShortVersionString`, `CFBundleVersion`, Xcode/build settings, app store version state.
2. Xem syntax/version ordering và build uniqueness requirements của **đúng marketing version/workflow** theo Apple.
3. Kiểm extension/watch targets version/build metadata và app signing/provisioning.
4. So `CURRENT_PROJECT_VERSION`/`MARKETING_VERSION` với **Info.plist trong archived app**, không chỉ Xcode UI.
5. Nếu thay value, tạo **archive mới**, inspect và ghi artifact hash mới.
6. Kiểm version train chronology: một `2.4.1` hotfix sau `2.5.0` testing không tự được phép replace/roll back mọi installation.
7. Upload candidate mới theo portal state; đừng gắn “TestFlight PASS” của build khác vào nó.

**Không** lách validation bằng một suffix lạ hoặc số build cực lớn mà không kiểm format/limits; lỗi có thể nằm ở version relationship, signing hoặc embedded targets.

### 23.4. Runbook C — hai CI pipelines cấp trùng versionCode

1. **Dừng publishing** cả hai candidates nếu source/hash không rõ.
2. Truy vấn registry cho app identity, code, idempotency key, source SHA và timestamps.
3. Xác định có dùng branch-local counter/file, CI run number, hoặc “check then insert” ngoài transaction không.
4. Xác nhận **unique constraint và atomic reservation** đang hoạt động.
5. Tách allocation retries **cùng immutable attempt** khỏi hai attempts thật sự khác nhau.
6. Gắn một code mới cho artifact cần rebuild, không tráo source SHA dưới mã cũ.
7. Kiểm store state do một candidate có thể đã upload dù CI báo fail.
8. Thêm concurrent integration test `VER-11/16/17/20` và audit logs.

Nếu hai jobs đã dùng cùng mã nhưng chưa upload, phải xử lý cả hai theo policy và **không giả có thể upload hai artifacts khác nhau cùng code**.

### 23.5. Runbook D — lỗi build metadata hiển thị khác release plan

Ví dụ `versionName=2.4.1` trong Gradle nhưng AAB có `2.4.1-dev`, hoặc IPA ghi build 312 khi manifest dự tính 313:

- Kiểm Android product flavor/build type/applicationIdSuffix/versionNameSuffix và Gradle property precedence.
- Kiểm Xcode target/scheme/configuration, generated Info.plist, `MARKETING_VERSION`/`CURRENT_PROJECT_VERSION`.
- Kiểm CI cache không đưa artifact cũ vào bước upload.
- Kiểm script copy/rename file và product-specific overrides.
- So actual binary hash/source/manifest/signing.
- **FAIL candidate**, không chỉ sửa nhãn trong dashboard.

Nếu đổi config, candidate mới có hash/version mới hoặc phải được bảo đảm là **cùng immutable artifact**. Không giữ QA approval của file khác.

### 23.6. Runbook E — upload thành công nhưng CI mất ACK

~~~mermaid
sequenceDiagram
    participant C as CI publishing job
    participant S as Store service
    participant R as Version registry
    C->>S: Upload exact artifact hash H, version V
    S->>S: Accept/queue processing
    S--xC: Network reply lost
    C->>R: Mark publishing status UNKNOWN
    C->>S: Query status by app/version/upload records
    S-->>C: Uploaded V, state PROCESSING
    C->>R: Record authoritative upload ID/state
    Note over C,R: Do not rebuild different bytes under V
~~~

**Unknown không bằng failed.** Trước retry, query portal/store state. Nếu API không có query phù hợp hoặc trạng thái chưa rõ, escalate owner và tạm dừng, không gửi file khác cùng code như một hành động "an toàn".

### 23.7. Runbook F — Android/iOS update đi sai nhánh

Khi tester nhận hotfix 2.4.1 sau khi cài feature 2.5.0 RC:

1. Ghi installed build, target build, application identity, store track và marketing version.
2. Kiểm OS/store thực sự đã cho update hay tester sideload.
3. Kiểm local DB schema, backend protocol, pending outbox và auth SDK versions.
4. **Không** chạy destructive reset để làm app mở lại khi còn dữ liệu cần giữ.
5. Nếu schema downgrade không hỗ trợ, giữ test fixture/evidence, đưa tester lên feature RC sửa hoặc roll-forward compatible version.
6. Sửa track/cohort policy hoặc tách dev app identity cho các nhánh không tương thích.
7. Thêm compatibility case `VER-42/43/44` vào release gate.

Một test phải chặn **downgrade logic** trước production, không cần đợi user mất draft để phát hiện.

### 23.8. Runbook G — build number đúng nhưng phiên bản trong About sai

Khả năng:

- Android UI hardcode `"2.4.0"`, không đọc PackageInfo.
- iOS UI đọc nhầm build setting của extension thay Bundle.main.
- Localization/resource cache cũ hiển thị marketing string sai.
- Analytics SDK ghi build metadata của test target.

Sửa **nguồn hiển thị** để lấy runtime metadata phù hợp; test `VER-30/36`. Không chỉnh versionCode của artifact chỉ để sửa text trong About nếu binary đã publish; tạo hotfix mới khi cần và trace artifact.

### 23.9. Runbook H — registry hoặc signing service không hoạt động

Production release job bị BLOCKED thì:

1. Giữ nguyên source SHA và release intent.
2. Ghi outage ID; không chuyển secrets cho PR workflow hoặc local user tùy tiện.
3. Kiểm registry đã tạo reservation trước lỗi chưa.
4. Khi phục hồi, query theo idempotency key; không cấp lại mù.
5. Nếu cần quy trình thủ công khẩn cấp, cần **hai người phê duyệt, lock/unique check và audit record** theo policy tổ chức.
6. Vẫn phải ký/inspect/test **candidate cuối** trước upload.

Không dùng `versionCode=1` hoặc iOS build `1` như fallback vô điều kiện cho production khi registry fail.

### 23.10. Runbook I — app cập nhật xong nhưng mất dữ liệu

Khi có dấu hiệu local DB bị reset hoặc pending assets mất:

- **Pause rollout** và đánh giá incident; đừng chờ crash rate tăng.
- Bảo toàn test evidence có quyền và logs đã redact; không lấy dữ liệu khách ngoài phạm vi.
- Xác định installed version/schema trước và after-upgrade artifact/build ID.
- Kiểm migration code, cache cleanup, file protection, old worker inputs.
- Với thiết bị đã nâng, ưu tiên **roll-forward repair** hoặc backend recovery có xác thực; không giả cài lại bản cũ sẽ đọc được schema mới.
- Truy vết số lượng operations bị ảnh hưởng; kiểm backend ledger/ACK và tránh gửi trùng.
- Tạo RC mới có build identifiers mới, kiểm lại old-data upgrade và release gates.

Lỗi này **không phải lỗi đặt số version đơn thuần**, nhưng release identifier là chìa khóa để khoanh vùng đúng binary và khôi phục chính xác.

### 23.11. Mẫu ticket version incident

~~~yaml
incident_id: VERS-INC-EXAMPLE
platform: android
app_identity: com.example.fieldinspection
marketing_version: "2.4.1"
build_identifier: 420103
source_sha: "SYNTHETIC-SHA"
artifact_sha256: "MUST_BE_MEASURED"
store_channel: "example-test-track"
registry_allocation_id: "synthetic-allocation-id"
backend_mode: "api-v1+api-v2"
observed: "Example: artifact mismatched approved version"
expected: "Version and signing match release manifest"
status: "EXAMPLE_NOT_A_REAL_INCIDENT"
evidence_ref: "restricted/synthetic-case"
owner: "release-engineering"
next_action: "investigate and rebuild if needed"
~~~

Trong sự cố thật, các trường phải lấy từ system logs/store/CI, người được phép review và không đính kèm raw signing keys, access tokens, PII hay ảnh. Số incident/paths ở đây là **synthetic**.

### 23.12. Sau khi xử lý sự cố phải sửa cả quy trình

Một lỗi trùng code không nên kết thúc bằng “đã tăng thêm 1”; cần sửa **atomic allocator/unique scope**. Một lỗi iOS extension build mismatch không nên kết thúc bằng “sửa tay Info.plist”; cần kiểm **post-archive packaged targets** trong CI. Một lỗi trộn release branch không nên chỉ đổi số lớn hơn; cần thiết kế **track/cohort và data compatibility**. Các hồi quy này phải có **test tự động mới** trước release kế tiếp.

## 24. Checklist phát hành, nguồn tra cứu và kết luận

### 24.1. Checklist chính sách marketing version

- [ ] Đội có **định dạng marketing version** rõ, ví dụ MAJOR.MINOR.PATCH, và giải thích lúc nào tăng major/minor/patch.
- [ ] Một marketing version phản ánh **nội dung sản phẩm**, không phải số lần pipeline chạy.
- [ ] Release iteration như RC/beta/hotfix được ghi **riêng** với store-facing version khi cần.
- [ ] Android `versionName` và iOS `CFBundleShortVersionString` tuân format/kênh được phép của từng nền tảng.
- [ ] Không dùng suffix/test token không hợp lệ trong iOS marketing version.
- [ ] Platform Android/iOS có thể có build numbers riêng dù dùng chung marketing release train.
- [ ] Nếu chỉ một platform phát hành, manifest nói rõ **platforms included**, không tự tạo số build cho platform không ship.
- [ ] Release notes/tính năng tương ứng marketing version được product owner review.
- [ ] Một release version không đồng nhất với API backend hoặc DB schema.
- [ ] Không đặt private key, token, signed URL hoặc PII vào versionName/build metadata.

### 24.2. Checklist Android version code và variants

- [ ] Production `applicationId` không bị thay tùy tiện khi hotfix.
- [ ] `versionCode` là số hợp lệ, trong giới hạn của hệ thống phân phối hiện hành.
- [ ] Android versionCode được cấp duy nhất theo **phạm vi app identity/tracks** mà tổ chức đang dùng.
- [ ] Không dựa đơn thuần vào SemVer packing/CI run number/timestamp/Git commit count làm bộ cấp số production.
- [ ] `versionName` và `versionCode` được truyền từ manifest đã approve vào production build.
- [ ] `versionNameSuffix`/`applicationIdSuffix` không lọt vào final production artifact.
- [ ] Debug/staging flavors có app identity và signing/backend config riêng theo policy.
- [ ] Các APK/AAB, split/multiple APK variants được kiểm version ordering/eligibility khi phù hợp.
- [ ] Android `compileSdk/targetSdk/minSdk` được quản/test riêng, không bị nhầm với versionCode.
- [ ] Final signed AAB/APK đã được inspect versionName/code/applicationId, manifest và signing.
- [ ] QA đã chạy trên cùng candidate/provenance, không chỉ debug build.
- [ ] Store state được truy vấn trước upload; manual uploads được đưa vào lịch sử mã.
- [ ] Mọi mã đã reserved/abandoned/uploaded có record, không tái sử dụng không kiểm soát.
- [ ] App About/Support đọc version bằng package runtime metadata phù hợp.

### 24.3. Checklist iOS marketing version/build number

- [ ] Production `CFBundleIdentifier` ổn định, đúng distribution app.
- [ ] `CFBundleShortVersionString` có cú pháp và marketing ordering phù hợp App Store Connect.
- [ ] `CFBundleVersion` có cú pháp/ordering/uniqueness phù hợp version/store workflow hiện hành.
- [ ] `MARKETING_VERSION` và `CURRENT_PROJECT_VERSION` lấy từ release manifest/allocator được duyệt.
- [ ] Không so CFBundleVersion strings theo lexical order khi định dạng dùng numeric components.
- [ ] Final archived app/IPA `Info.plist` có marketing/build values đúng.
- [ ] Xcode scheme/configuration và generated Info.plist được kiểm, không chỉ file source.
- [ ] Widgets/extensions/watch targets có bundle IDs và version metadata phù hợp packaging requirements.
- [ ] iOS signing/provisioning/entitlements đúng production app identity.
- [ ] Các IPA TestFlight và App Store builds được quản đúng trạng thái **uploaded/tested/reviewed/published**.
- [ ] Rebuild IPA với build number khác được coi là candidate khác và phải QA/delta review.
- [ ] App About/Support đọc `Bundle.main` metadata đúng, không hardcode.
- [ ] Không dùng Apple build number global sequence như luật Apple cho mọi app nếu thực tế chỉ là policy nội bộ.
- [ ] Đã kiểm chính sách Apple hiện hành, không dùng bất kỳ suffix/version string ngoài format được phép.

### 24.4. Checklist registry và CI concurrency

- [ ] Production allocator có **atomic increment/transaction** và **unique constraints**.
- [ ] Phạm vi counter xác định bởi platform/app identity/store distribution.
- [ ] Hai jobs song song không thể lấy cùng code cho hai immutable attempts khác nhau.
- [ ] Retry cùng idempotency key và cùng immutable inputs không tạo allocation thừa.
- [ ] Source SHA/config/marketing/app ID khác không thể nhận lại reservation cũ.
- [ ] Reservation đã cấp nhưng build fail không tự tái sử dụng không kiểm chứng.
- [ ] Đã có cảnh báo khi numeric range gần giới hạn, không wrap/restart counter.
- [ ] CI run number/Git SHA/timestamp là **provenance**, chỉ dùng làm code nếu đã chứng minh mọi invariants.
- [ ] Một job không tin cậy từ fork/PR không có production signing/publishing/allocator credentials.
- [ ] CI secrets, signing keys và store tokens có quyền tối thiểu/rotation/audit.
- [ ] Release branch/source SHA/tag được bảo vệ trước khi allocate.
- [ ] Không upload artifact mới dưới versionCode/CFBundleVersion đã gắn với artifact khác.
- [ ] Khi upload ACK mất, query authoritative store state trước khi retry.
- [ ] Registry lưu allocated, built, uploaded, published, abandoned states và store record IDs.
- [ ] Thay artifact sau QA yêu cầu **hash verification, new candidate identity và retest thích hợp**.

### 24.5. Checklist artifact và release provenance

- [ ] Version manifest có release ID, marketing, platform, app ID, build code/number, source SHA.
- [ ] Dependency lockfiles/toolchain/build configuration đã được ghi lại để điều tra khác biệt.
- [ ] SHA-256 của artifact được tính từ **file cuối**, không để placeholder.
- [ ] Source SHA trong manifest khớp checkout/build job, không chỉ tên branch.
- [ ] Version metadata được đọc từ final AAB/APK và archived app/IPA.
- [ ] Signing/provisioning, entitlements/manifest/permissions được kiểm từ artifact cuối.
- [ ] QA report gắn đúng artifact hash/build ID/backend version.
- [ ] Dữ liệu từ RC mới không được trộn với tests của RC trước khi source/config đổi.
- [ ] Khi testing→production promotion, dùng đúng approved build theo khả năng store.
- [ ] Store upload/build identifiers, processing/review/publish status được lưu và đối chiếu.
- [ ] Không gọi "đã phát hành" chỉ vì HTTP upload trả success.
- [ ] Crash mapping/dSYM lưu đúng bản build và được bảo vệ theo privacy/security policy.

### 24.6. Checklist migration, API và rollout

- [ ] Version bump không tự động kích hoạt xóa local DB/cache bền.
- [ ] Migrations dựa trên **schema version**, không lấy versionCode làm chỉ số thay thế.
- [ ] Existing app update R1→R2 với old database/drafts/outbox đã được test.
- [ ] Pending original media/files còn đủ và quyền sở hữu không đổi trước remote ACK.
- [ ] Background worker cũ giữ stable operation ID, không tạo duplicate sau upgrade.
- [ ] A logout/B login không làm callback/cache/outbox A rò sang B.
- [ ] Backend còn hỗ trợ old clients trong compatibility window theo chính sách.
- [ ] Force update có UX và data protection cho users offline/unsupported OS.
- [ ] Feature 2.5/schema7 beta không bị hotfix 2.4/schema6 downgrade logic ngoài ý định.
- [ ] Android/iOS store tracks và tester eligibility được review cho từng release train.
- [ ] Staged rollout metrics có cohort/version/build/OS và denominator rõ.
- [ ] Stop-ship nếu mất dữ liệu, sai authorization, ký sai hoặc version/identity mismatch.
- [ ] Có on-call owner, incident escalation, server mitigation và roll-forward hotfix plan.
- [ ] Dừng rollout không được mô tả như cơ chế tự downgrade user devices.
- [ ] Sau khi phát hành có cách truy vết version của user mà không lấy secrets/PII.

### 24.7. Quyết định nhanh cho release engineer

| Câu hỏi | Nếu chưa đạt |
| --- | --- |
| Marketing version có approval và format phù hợp không? | Không tạo candidate production |
| Android code/iOS build number có reservation unique hợp lệ không? | Block build/publish |
| Build mới dùng đúng app ID/Bundle ID/signing không? | **NO GO** |
| Đã đọc version từ AAB/IPA cuối và so manifest chưa? | Chưa upload |
| Artifact được QA kiểm có đúng hash và source không? | Rebuild/test hoặc delta review |
| Store state có conflict/manual upload không? | Query/escalate, không reuse |
| Hotfix branch có update path an toàn cho tester/user không? | Thiết kế cohort/schema compatibility |
| Dữ liệu offline/outbox còn nguyên sau update không? | **NO GO** |
| API authorization và old-client support đúng không? | **NO GO** khi mandatory |
| Privacy/signing/permissions review đầy đủ chưa? | Block approval |
| Rollout monitoring và incident owner sẵn sàng chưa? | Chưa release-ready |

### 24.8. Một trang “release version dossier”

~~~text
Product / marketing version:
Release train / candidate iteration:
Platforms included:
Source commit SHA and protected tag:
CI workflow / runner / toolchain versions:
Dependency lockfiles or resolved graph hash:

ANDROID:
  applicationId:
  versionName:
  versionCode:
  final AAB/APK artifact hash:
  signing/upload identity reference:
  store track and upload ID:

IOS:
  CFBundleIdentifier:
  CFBundleShortVersionString:
  CFBundleVersion:
  final archive/IPA artifact hash:
  signing/provisioning reference:
  TestFlight/App Store Connect build ID:

Allocator reservation IDs / approval:
QA and security/privacy evidence refs:
Database schema and backend API compatibility:
Update paths / eligible cohorts:
Rollout monitoring thresholds:
GO / CONDITIONAL GO / NO GO:
Release owner / approval time:
Known risks / expiry / recovery plan:
~~~

Không gửi hồ sơ này với các fields `artifact hash` hoặc `store ID` giả điền cho đủ. **Không quan sát được** thì ghi rõ BLOCKED/UNKNOWN; source SHA/metadata từ version string không thể thay một chứng cứ provenance thực.

### 24.9. Tài liệu tham khảo chính thức và giới hạn của bài

Các nguồn cần đọc với **toolchain, API level và phiên bản store portal đang áp dụng khi phát hành**:

- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning)
- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants)
- [Android Developers — Build and run your app](https://developer.android.com/studio/run)
- [Android Developers — Publish your app](https://developer.android.com/studio/publish)
- [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle)
- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing)
- [Google Play Console Help](https://support.google.com/googleplay/android-developer/)
- [Google Play Developer Publishing API](https://developers.google.com/android-publisher)
- [Apple Developer — CFBundleShortVersionString](https://developer.apple.com/documentation/bundleresources/information_property_list/cfbundleshortversionstring)
- [Apple Developer — CFBundleVersion](https://developer.apple.com/documentation/bundleresources/information_property_list/cfbundleversion)
- [Apple Developer — Configure app targets and build settings](https://developer.apple.com/documentation/xcode)
- [Apple Developer — Distributing your app](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases)
- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/)
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/)
- [Apple Developer — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi)
- [Gradle — Build Configuration](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Build environment and properties](https://docs.gradle.org/current/userguide/build_environment.html)
- [Semantic Versioning 2.0.0](https://semver.org/)

**Điểm cần xác minh ở thời điểm phát hành thật:** giới hạn versionCode hiện hành của Google Play, Android target SDK/publishing requirements, cú pháp/ordering/uniqueness của `CFBundleVersion` và `CFBundleShortVersionString` ở App Store Connect, TestFlight/App Store build promotion, extension version validation, quyền signing và quy trình rollout. Những tài liệu chính thức có thể được di chuyển hoặc cập nhật; các link là **điểm tra cứu**, không phải bằng chứng bài học đã truy vấn portal hôm nay.

### 24.10. Tóm tắt ba lớp cần quản lý

~~~text
PRODUCT LAYER
  What does the user have?
  Android versionName / iOS CFBundleShortVersionString

DISTRIBUTION LAYER
  Which exact build is installed or being uploaded?
  Android versionCode / iOS CFBundleVersion
  + app identity + signing + artifact hash + store state

COMPATIBILITY LAYER
  Will the update preserve user data and work correctly?
  old/new DB schema, offline outbox, backend API,
  OS permissions, cohorts, sessions and recovery
~~~

Một phiên bản phát hành được quản lý đúng **phải đạt cả ba lớp**: marketing có nghĩa, build có định danh phân phối/truy vết chuẩn và đường cập nhật an toàn cho dữ liệu người dùng.

### 24.11. Kết luận bài học

**Ghi nhớ:** Android dùng **`versionName`** cho phiên bản hiển thị và **`versionCode`** cho thứ tự phân phối; iOS dùng **`CFBundleShortVersionString`** và **`CFBundleVersion`** (thường qua `MARKETING_VERSION`/`CURRENT_PROJECT_VERSION`). Hãy cấp mã build từ **nguồn có tính duy nhất, atomic và có audit**, thay vì ghép SemVer/CI timestamp tùy tiện, đặc biệt khi có hotfix và feature release chạy song song. Ghi **source SHA, artifact hash, signing, package/bundle identity và store state** để không kiểm một binary rồi phát một binary khác. Version number **không đồng nghĩa** target SDK, backend protocol hoặc database schema; bản có số lớn hơn vẫn có thể mất offline drafts hay gây downgrade logic. Mọi candidate phải được kiểm **đúng final artifact**, giữ dữ liệu, API authorization và có kế hoạch rollout/roll-forward. **Số phiên bản chỉ có giá trị khi nó gắn đúng binary, đúng người dùng và một quy trình phát hành có thể kiểm chứng.**
