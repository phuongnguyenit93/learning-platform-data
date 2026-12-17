# Kiểm tra application ID, version và khả năng nâng cấp từ bản đang dùng

## Mục tiêu học tập

Trong chương **Phát hành Android** thuộc học phần **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS không chỉ cần build và chạy mà còn phải được phát hành, bảo trì và **cập nhật an toàn trên thiết bị người dùng**. Đội phát triển phải quản lý SDK, vòng đời, quyền truy cập, dữ liệu offline và background work xuyên qua nhiều phiên bản. Với Android, việc kiểm tra ba yếu tố **application ID — version — update compatibility** là cổng kiểm soát trước mọi đợt phát hành.

Sau bài học, người học có thể:

1. Phân biệt `applicationId`, `namespace`, Kotlin/Java package, final manifest `package`, label và danh tính ứng dụng trong Google Play.
2. Hiểu `versionCode`, `versionName`, version ordering, biến thể build và giới hạn phân phối của Play, tránh nhầm số bản hiển thị với số dùng để quyết định update.
3. Kiểm tra signing certificate/App Signing, `applicationId` và versionCode của **artifact thật** thay vì tin vào screenshot cấu hình Gradle.
4. Giải thích điều kiện để Android nhận bản cập nhật, vai trò của Google Play library, tester eligibility, release tracks, device targeting và staged rollout.
5. Phân biệt **fresh install**, **install over existing app**, **Play update**, **cross-store update**, **app reinstall**, **backup/restore** và **key rotation**.
6. Thiết kế chiến lược versionCode cho production, hotfix, internal/closed/open tests, product flavors và các kênh phân phối, không tạo phiên bản bị kẹt.
7. Đánh giá ảnh hưởng của `minSdk`, target SDK, ABI, feature modules, OS compatibility, signing và Google APIs tới thiết bị đang dùng bản cũ.
8. Kiểm thử nâng ứng dụng có **Room/SQLite, phiên đăng nhập Keystore, bản nháp offline và hàng đợi đồng bộ bền vững**, tránh mất dữ liệu.
9. Tổ chức **CI/CD release gates, báo cáo kiểm chứng trên thiết bị, rollout/rollback, monitor theo app build** và hỗ trợ khách hàng.
10. Thực hiện các ca kiểm thử độc lập, giải tình huống quyết định và viết checklist nghiệm thu trước khi tăng tỷ lệ phân phối.

**Phạm vi:** Bài chỉ viết cho chủ đề `menuLevel2` **“Kiểm tra application ID, version và khả năng nâng cấp từ bản đang dùng”** trên Android; một số so sánh iOS/đa nền tảng chỉ nhằm tránh nhầm lẫn. `SPECIAL_NOTE` của bài rỗng. Mọi ứng dụng, tài khoản, số liệu và mốc build sau đây là **giả định dùng để học**, không phải trạng thái production, phiên bản Play Console hay biên bản kiểm thử đã thực thi.

## 1. Bản phát hành thành công không chỉ là “build xanh”

### 1.1. Ba câu hỏi mà release owner phải trả lời

**Câu 1 — Đây có phải đúng ứng dụng không?** Kiểm `applicationId` trong signed APK/AAB và Play listing. Nếu khác bản đang dùng, Android xem như **ứng dụng khác**; người dùng có thể phải cài thêm app, còn dữ liệu app-private không tự chuyển.

**Câu 2 — Đây có phải bản mới hơn không?** Kiểm `versionCode` so với bản đang cài và lịch sử version đã upload. `versionName` như `1.9.0` dùng để giao tiếp với người dùng nhưng không quyết định thứ tự update trên Android.

**Câu 3 — Bản này có thực sự cài đè được mà không mất dữ liệu không?** Kiểm danh tính signing, OS/device eligibility, source store, APK splits và upgrade-in-place có dữ liệu cũ. Một AAB được Play nhận **chưa chứng minh** mọi người dùng bản 1.8.0 sẽ nhận và chạy được 1.9.0.

### 1.2. Bốn lớp kiểm chứng

| Lớp | Cần kiểm | Ví dụ thất bại |
| --- | --- | --- |
| **Build** | Gradle `applicationId`, version, variant | Build nhầm staging |
| **Artifact** | Final manifest/package, code, signer | CI override versionCode |
| **Distribution** | Play track, targeting, certificate, available release | Testers nhận bản production cao hơn |
| **On device** | Installed package/code/signature, data migration, core flow | Cài đè fail hoặc mất 200 pending |

Không dùng một lớp làm bằng chứng thay cả bốn lớp.

### 1.3. Vì sao đây là cổng bắt buộc?

Một thay đổi `applicationId` sai có thể khiến Google Play xem bản nộp là app khác; một `versionCode` lặp lại có thể chặn upload; một APK ký bằng key khác có thể không cập nhật bản cũ; một lần nâng Room thiếu migration có thể làm mất phiếu chưa sync. Cả bốn lỗi đều có thể xảy ra dù Kotlin unit tests và Android Studio build pass.

### 1.4. Những điều signing không bảo đảm

Chữ ký hợp lệ xác nhận một identity được phép update theo Android rules, **không chứng minh** dữ liệu được giữ khi code mở DB, token còn đọc được, backend vẫn tương thích, UI không crash hoặc tác vụ nền hoàn thành. Vì vậy bài học gắn kiểm update với **business invariants**.

### 1.5. Người chịu trách nhiệm

Developer/Android lead sở hữu variant và code; Release/CI owner sở hữu signed artifact/tracks/version ledger; Security/Play owner sở hữu signing identity; QA/Data owner xác minh in-place data; Backend owner xác minh app cũ còn đồng bộ; Support owner nắm hướng dẫn không làm mất dữ liệu.

## 2. Tình huống xuyên suốt: Field Inspection

### 2.1. Ứng dụng giả định

Giả sử **Field Inspection** là ứng dụng dành cho kỹ thuật viên hiện trường, Android sử dụng Kotlin/Jetpack Compose, Room/SQLite, WorkManager, Android Keystore, CameraX, location và HTTPS API. Bản iOS có dữ liệu tương tự nhưng **không dùng application ID/versionCode của Android**.

| Thuộc tính | Dữ kiện synthetic | Mục đích |
| --- | --- | --- |
| Production application ID | `com.example.fieldinspection` | Danh tính Android |
| Dev application ID | `com.example.fieldinspection.dev` | Cài song song, không update prod |
| Bản cũ | `1.8.0` / `versionCode=1800` | Đã phát hành |
| Bản mới | `1.9.0` / `versionCode=1900` | Candidate |
| Production minSdk | API 26 | OS minimum của fixture |
| Android target SDK | Ghi thực trong artifact | Không suy theo OS test |
| Signing distribution | Google Play App Signing | App signing ≠ upload key |
| DB schema | Room v3 → v4 | Kiểm migration |
| User A / user B | U7 / U8 | Tách dữ liệu tài khoản |
| Bản ghi của U7 | 1.000 | Data integrity |
| Outbox `PENDING_SYNC` | 200 | Dữ liệu chưa có trên server |
| Phiếu mẫu | INSP-0204, revision 7, áp suất 120 kPa | Golden record |
| Backend | API v1/v2 cùng tồn tại có kiểm soát | App version compatibility |

Số 1.000/200 và U7/U8 là test fixtures, **không phải thông tin người dùng thật**; không đưa production DB, access token hay ảnh có PII vào build logs.

### 2.2. Hai hành trình bắt buộc

**Hành trình A — người dùng mới:** tải và cài app 1.9.0, đăng nhập, thao tác, kiểm permission và mạng.

**Hành trình B — người dùng đang có bản 1.8.0:** cài bản 1.8.0 đúng kênh, tạo 1.000 phiếu và 200 outbox commands **khi offline**, cập nhật 1.9.0 **không xóa app data**, mở DB, xem phiếu, tiếp tục lưu, rồi mới reconnect/sync.

Nếu chỉ chạy hành trình A thì không thể nói “1.8.0 nâng lên 1.9.0 an toàn”.

### 2.3. Bất biến xuyên suốt

~~~text
APP-01: Final installed package remains com.example.fieldinspection.
APP-02: Play candidate versionCode 1900 > published 1800.
APP-03: Update signer is compatible with installed version.
APP-04: Device and user are eligible for the release track.
DATA-01: 1000 U7 records remain after update.
DATA-02: All 200 PENDING_SYNC operations remain while offline.
DATA-03: INSP-0204 revision=7 and pressure=120 kPa remain correct.
DATA-04: Attachments and local references are consistent.
AUTH-01: U7 data never appears under logged-in account U8.
SYNC-01: Reconnect does not duplicate server operations.
UX-01: "Đã lưu trên máy" is distinct from "Đã đồng bộ".
~~~

### 2.4. Một sơ đồ xét khả năng cập nhật

~~~mermaid
flowchart TD
    A["Candidate 1.9.0 / 1900"] --> B{"Cùng application ID?"}
    B -->|Không| X["Ứng dụng khác; không update in-place"]
    B -->|Có| C{"Signer tương thích?"}
    C -->|Không| Y["Cài đè bị chặn / xem lineage"]
    C -->|Có| D{"VersionCode/track hợp lệ?"}
    D -->|Không| Z["Không có bản update đủ điều kiện"]
    D -->|Có| E{"OS/ABI/device/user eligible?"}
    E -->|Không| N["Không có update phù hợp"]
    E -->|Có| F["Cài update, giữ app data"]
    F --> G{"Migration + auth + offline tests?"}
    G -->|Fail| H["No-Go hoặc hotfix/mitigation"]
    G -->|Pass| I["Eligible for monitored rollout"]
~~~

Điều kiện signer còn phụ thuộc cơ chế key rotation và OS; điều kiện Play còn phụ thuộc account library, regional/device targeting và rollout. Sơ đồ là **cây chẩn đoán**, không phải thuật toán thay toàn bộ chính sách Android/Google Play.

## 3. Application ID là danh tính Android của ứng dụng

### 3.1. Khái niệm

`applicationId` xác định duy nhất một ứng dụng trên thiết bị Android và trên Google Play. Ví dụ `com.example.fieldinspection` khác `com.example.fieldinspection.dev` dù icon/name giống nhau. Một thiết bị thông thường chỉ cài **một app cho cùng application ID** ở cùng phạm vi cài tương ứng.

### 3.2. Không được đổi sau phát hành theo cách thông thường

Nếu app đang publish dưới `com.example.fieldinspection` và bản 1.9.0 đổi thành `com.example.fieldinspection2`, Play coi đó là app khác; Android cũng không dùng nó như update package cũ. Không có thao tác “rename applicationId” an toàn như đổi display name. Muốn thực sự chuyển app identity cần **kế hoạch sản phẩm, phân phối và dữ liệu migration riêng**, có thể không đảm bảo local data continuity.

### 3.3. Quy tắc tên

Android application ID trông giống tên package Java/Kotlin, thường có ít nhất hai thành phần phân tách bằng dấu chấm, mỗi đoạn theo quy tắc ký tự được Android/AGP chấp nhận. Nên dùng domain sở hữu theo chiều ngược như `vn.example.fieldinspection` khi triển khai thật, tránh mượn ID công ty khác. Ví dụ `com.example.*` ở đây chỉ để đào tạo.

### 3.4. Danh tính app không phải label

| Thuộc tính | Ví dụ | Đổi có tạo app mới? |
| --- | --- | --- |
| `applicationId` | `com.example.fieldinspection` | **Có**, với update thông thường |
| App label | “Field Inspection” | Không |
| Launcher icon | Icon mới | Không |
| Kotlin class package | `com.example.fi.ui` | Không nếu ID cuối giữ nguyên |
| `namespace` | `com.example.fieldinspection` | Không nếu applicationId explicit/giữ nguyên |
| `versionName` | “1.9.0” | Không |
| `versionCode` | 1900 | Không; quyết định thứ tự bản |

### 3.5. `namespace` khác `applicationId`

Trong Android Gradle Plugin hiện đại, `namespace` dùng cho không gian tên mã tạo ra như `R` và `BuildConfig`; `applicationId` định danh app được đóng gói/cài. Thường nên giữ giống nhau để đơn giản, **nhưng có thể khác có chủ đích**. Điều then chốt: định nghĩa `applicationId` rõ ràng trong build file để thay `namespace` không vô tình đổi danh tính ứng dụng.

### 3.6. Java/Kotlin package của class không cố định app ID

Code có thể dời từ `com.example.fieldinspection.ui` sang `com.example.fi.feature.home` trong một đợt refactor, miễn module/manifest references và namespace được cấu hình đúng. Việc đổi package code **không bắt buộc** đổi applicationId. Ngược lại, nếu `applicationId` bị suy ra từ `namespace` chưa khai explicit, thay namespace có thể khiến application ID đổi ngoài ý muốn.

### 3.7. Manifest đầu vào và final manifest

Trong build Android hiện đại, `applicationId` từ Gradle trở thành `package` cuối của merged manifest dùng bởi Android/Play, còn source AndroidManifest ở module có thể không khai trực tiếp `package`. **Inspect final merged manifest hoặc APK/AAB**, không chỉ mở `src/main/AndroidManifest.xml` để suy app ID. Cần lưu ý manifest merger từ flavors/library modules có thể làm thay đổi components/permissions dù applicationId giữ nguyên.

### 3.8. API runtime giúp kiểm danh tính

~~~kotlin
// Read-only metadata, works inside the installed app.
val installedAppId: String = applicationContext.packageName
// Compare with release manifest/account configuration expected for this variant.
~~~

Đừng hiển thị raw account IDs/tokens cùng app ID trong analytics. `Context.packageName` trả danh tính package của app đang chạy, không thay kiểm package của artifact đã upload.

### 3.9. Biến thể và suffix

`applicationIdSuffix = ".debug"` tạo một app có ID khác để cài song song. Điều đó tốt cho phát triển, nhưng debug app không phải bản update của production; QA phải dùng **đúng applicationId** khi test nâng cấp.

### 3.10. Checkpoint

Trước khi phát hành, ghi **expected production ID** vào release manifest/provenance và so với artifact đã build. Nếu khác, **No-Go** trước khi nộp Play — không coi việc người dùng chưa cài là “sẽ tự sửa ở Play”.

## 4. VersionCode và versionName: hai con số với hai mục tiêu

### 4.1. `versionCode`

Đây là số nguyên dương dùng để phân biệt thứ tự các phiên bản. Cần tăng versionCode theo chiến lược release; Google Play yêu cầu **mỗi app bundle/APK upload có versionCode chưa dùng và bản cập nhật được phân phối có code cao hơn bản đang cài**. Tham số hiện tại của Google Play có giới hạn tối đa versionCode; phải kiểm chính sách theo ngày phát hành.

### 4.2. `versionName`

Là chuỗi hiển thị cho người dùng, ví dụ `1.9.0`, `2.0-beta` hoặc tên release. Android không dùng thứ tự từ điển hay semantic versioning của versionName để xác định bản update mới hơn. `"10.0"` không tự được xem cao hơn `"9.9"` nếu versionCode thấp.

### 4.3. Bảng tình huống

| Bản | versionName | versionCode | Quyết định với app đang cài 1800 |
| --- | --- | ---: | --- |
| A | 1.8.0 | 1800 | Bản đang cài |
| B | 1.9.0 | 1900 | Có thứ tự code mới hơn |
| C | 2.0.0 | 1700 | Tên mới hơn nhưng code thấp hơn |
| D | 1.8.1 | 1850 | Bản hotfix mới hơn A |
| E | 1.8.0 | 1900 | Có code mới hơn, dù tên không tăng |
| F | 3.0.0 | 1800 | Code bằng, Play không xem là bản update mới |

Với B/D/E, **version ordering đạt** chưa đủ: phải còn thỏa application ID, signer, device, track, data compatibility.

### 4.4. Android installer và Google Play không cùng một rule đơn giản

Tài liệu Android nêu trình cài có thể chấp nhận APK mới với versionCode **cao hơn hoặc bằng** bản cũ trong một số luồng cài với signer compatible; nhưng **Google Play xác định “out of date” khi bản được phân phối có versionCode cao hơn bản đã cài**, và Play không cho nộp lại code đã dùng cho bản khác. Do đó chiến lược phát hành luôn **tăng versionCode**, không lợi dụng khả năng cài lại cùng code trên lab.

### 4.5. Giới hạn Play hiện hành và lập kế hoạch code

Tài liệu Play Console tại lúc biên soạn cho biết versionCode upload tối đa **2.100.000.000**. Đây là policy phân phối, **khác giới hạn kiểu số nguyên của Android**, và có thể thay đổi. Không xây scheme dùng epoch milliseconds trực tiếp làm versionCode vì nhanh vượt giới hạn. Nếu dùng các bits cho ABI/flavor, tính upper bound và khoảng trống cho nhiều năm phát hành.

### 4.6. VersionName không nhất thiết đồng bộ semantic version

Team có thể chọn `major.minor.patch` để support, nhưng Gradle không tự biến `1.9.10` thành code đúng thứ tự. Cần explicit versionCode ledger hoặc logic CI được kiểm với overflow/duplicate guards. Tránh parse versionName bằng so chuỗi `"1.10" > "1.9"` sai.

### 4.7. VersionCode chỉ dùng được một lần trên Play

Nếu bản internal test 1901 đã upload, không thể “thu hồi” code 1901 rồi dùng lại cho artifact khác theo quy tắc Play. Một hotfix mới cần code **mới, chưa dùng**, và cần tính các testing/production tracks khi chọn. Source commit bị revert không có nghĩa versionCode quay về code cũ hợp lệ.

### 4.8. VersionCode là số phiên bản, không là timestamp

Version code monotonic thuận lợi nhưng không cần chứa ngày tháng. Một scheme `YYYYMMDDxx` có thể vượt giới hạn khi dùng trực tiếp, hoặc gặp xung đột nhiều builds/ngày. Nếu cần date traceability, ghi commit/build metadata riêng hoặc kiểm công thức được phê duyệt.

### 4.9. Khi phát hành hotfix

Giả sử production A=1800, closed test B=1900, production hotfix 1.8.1=1850. Người dùng **đã nhận 1900** không thể được Play hạ về 1850 chỉ vì 1850 là hotfix “mới ký”. Cần kế hoạch **roll-forward** với code cao hơn code đang có trong các cohorts cần được phục vụ, cùng bản sửa và migration compatibility.

### 4.10. Rule kiểm version độc lập nguồn

~~~text
Given currently installed versionCode = v_old
and candidate distributed versionCode = v_new:
  Android package update: requires v_new >= v_old
  (plus same app ID + compatible signing, with OS/install rules)
  Google Play update eligibility: needs v_new > v_old,
  user/device/track eligible, code not previously uploaded.
Never use versionName ordering in this comparison.
~~~

## 5. Cấu hình Gradle: namespace, applicationId, version và variants

### 5.1. Ví dụ ứng dụng dùng Kotlin DSL

~~~kotlin
// app/build.gradle.kts -- illustrative module-level fragment.
// Exact AGP/plugin versions belong to the actual project.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.fieldinspection"
    compileSdk = 35

    defaultConfig {
        // Keep this explicit even if the code namespace is refactored.
        applicationId = "com.example.fieldinspection"
        minSdk = 26
        targetSdk = 35
        versionCode = 1900
        versionName = "1.9.0"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
        getByName("release") {
            isMinifyEnabled = true
            // Signing is supplied by the approved release configuration.
        }
    }
}
~~~

Đây là **mẫu cấu hình**, không phải project hoàn chỉnh đã build. Số API 35 và phiên bản 1.9.0 chỉ để minh họa; phải đối chiếu yêu cầu Play/current OS/devices và toolchain trong môi trường thật. Các thư viện, Compose compiler, signingConfigs, build features, permission manifest và release checks nằm ở cấu hình cụ thể của dự án.

### 5.2. Refactor namespace nhưng giữ ID

~~~kotlin
android {
    namespace = "com.example.fieldinspection.refactored"
    defaultConfig {
        applicationId = "com.example.fieldinspection" // preserved
    }
}
~~~

Nếu chọn đổi namespace, cần sửa imports `R`, generated classes và manifest component references. **Không** để `applicationId` mặc định theo namespace rồi vô tình tạo một app khác. So final manifest của hai artifacts trước khi merge.

### 5.3. Dùng flavor tách môi trường

~~~kotlin
android {
    flavorDimensions += "environment"
    productFlavors {
        create("development") {
            dimension = "environment"
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
        }
        create("production") {
            dimension = "environment"
            // No applicationIdSuffix: production ID stays stable.
        }
    }
}
~~~

Với `debug` build type ở ví dụ trước, `developmentDebug` có thể thành `com.example.fieldinspection.dev.debug`, còn `productionRelease` vẫn là `com.example.fieldinspection`. Test **đúng variant**; không tự coi `productionDebug` tương đương app production vì nó có suffix `.debug`.

### 5.4. Một bảng đánh dấu variant

| Variant | Expected application ID | Dùng kiểm gì? |
| --- | --- | --- |
| `developmentDebug` | `com.example.fieldinspection.dev.debug` | Phát triển riêng, dữ liệu riêng |
| `developmentRelease` | `com.example.fieldinspection.dev` | Môi trường dev release-like |
| `productionDebug` | `com.example.fieldinspection.debug` | Debug code prod, không update app prod |
| `productionRelease` | `com.example.fieldinspection` | Ứng dụng production và update 1.8.0 |

Cần xét overlays trong Gradle thật; bảng là kết quả **dự kiến** khi ghép đúng các fragments. Không thay kiểm artifact cuối.

### 5.5. `versionNameSuffix` không thay versionCode

`versionName = "1.9.0"` và `versionNameSuffix = "-dev"` tạo chuỗi hiển thị như `1.9.0-dev`, nhưng versionCode vẫn là giá trị được cấu hình. Nếu nhiều variants dùng cùng ID trên Play legacy multi-APK, có policy code ranges/targeting riêng; không tự dùng versionNameSuffix để giải quyết trùng code.

### 5.6. Release versionCode nhập từ CI

Có thể sử dụng version ledger/Gradle property được xác minh để cấp số. Quy tắc:

- Cấp số **duy nhất** cho artifact dự kiến upload lên Play.
- Số **tăng phù hợp** theo mọi track/các bản cao đã phát hành.
- Xử lý số đã cấp nhưng build fail/không publish theo policy.
- Chặn khi vượt giới hạn Play hoặc vượt kế hoạch tương lai.
- Ghi commit, variant, artifact hash, track và người duyệt.

Không lấy timestamp milliseconds thô làm code; không dùng “bản lớn. bản nhỏ .bản vá” chỉ làm string compare.

### 5.7. CI fail closed nếu version lệch

~~~text
Expected production:
  appId = com.example.fieldinspection
  versionCode = 1900
  versionName = 1.9.0
  variant = productionRelease
  signer = approved Play upload credential
  target track = explicitly approved

If any actual artifact value differs:
  STOP release; do not silently rewrite metadata after signing.
~~~

### 5.8. Version trong thư viện Android khác app

Mỗi library module có version Maven/package namespace riêng; **nó không quyết định Play app identity**. Khi nâng SDK dependency hoặc tái cấu trúc modules, kiểm Android app module đang xuất bản vẫn có đúng `applicationId`/versionCode. Một library có `namespace` mới không nhất thiết đổi ID app.

### 5.9. Multi-module manifest merger

Permissions, activities, services, intent filters và `uses-feature` có thể được hợp nhất từ libraries. Một plugin camera/analytics thay manifest có thể làm Play targeting thay dù applicationId không đổi. Cần inspect **merged manifest và published AAB/APK** thay vì chỉ code trong `app/src/main`.

### 5.10. Không khóa version bằng cách sửa file build thủ công sau ký

Metadata package/version nằm trong signed artifact; nếu chỉnh APK/AAB sau signing, chữ ký có thể không hợp lệ. Đổi version trong Gradle/source metadata, build lại, verify signer và artifact mới, lưu traceability. Không “patch AndroidManifest.xml trong APK” để cứu một số bị trùng.

## 6. Xác minh application ID và version trên artifact thực

### 6.1. Vì sao phải nhìn artifact?

CI có thể truyền Gradle properties, chọn flavors, dùng version code automation và ký AAB khác biến thể bạn đang mở trong Android Studio. Bản `productionRelease` trên máy developer và artifact thực nộp Play có thể khác nếu environment/gradle plugin overrides. **Artifact bytes cuối cùng mới là đối tượng cần kiểm.**

### 6.2. Đọc package/version của APK bằng Android SDK

~~~sh
# Run on an authorized test APK.
# aapt is from an installed Android SDK Build Tools package.
aapt dump badging app-production-release.apk
~~~

Đối chiếu các trường `package: name=... versionCode=... versionName=...`, `sdkVersion`, `targetSdkVersion`, supported features và launchable activity. Cú pháp/output có thể khác theo phiên Build Tools; ghi tool version trong release evidence.

### 6.3. `apkanalyzer` đọc metadata

~~~sh
apkanalyzer manifest application-id app-production-release.apk
apkanalyzer manifest version-code app-production-release.apk
apkanalyzer manifest version-name app-production-release.apk
apkanalyzer manifest min-sdk app-production-release.apk
apkanalyzer manifest target-sdk app-production-release.apk
~~~

Các câu lệnh phục vụ **APK**; khi artifact nguồn là AAB thì cần công cụ phù hợp để đọc bundle manifest, không tự đổi đuôi `.aab` thành `.apk`.

### 6.4. AAB dùng `bundletool`

~~~sh
# Run on a real built bundle in a trusted lab/CI.
bundletool validate --bundle=app-production-release.aab
bundletool dump manifest \
  --bundle=app-production-release.aab \
  --module=base
~~~

Kết quả phải được parse/đối chiếu metadata của `base` module và targeting khác; `bundletool validate` chỉ kiểm tính hợp lệ của bundle, **không** xác nhận Play đã nhận phiên bản, signer/track/update/user data.

### 6.5. Kiểm chữ ký APK

~~~sh
apksigner verify --verbose --print-certs app-production-release.apk
~~~

Đối chiếu signer certificate SHA-256 với **certificate của installed APK** cần phục vụ update. Khi dùng Play App Signing, signed APK từ Play có thể được ký bằng **app signing key**, còn AAB upload dùng **upload key**. Hai cert khác nhau không mặc định là lỗi.

### 6.6. Không trộn hai loại SHA-256

**Artifact SHA-256** được tính trên bytes APK/AAB để chứng minh tính giống nhau của file; **certificate SHA-256 fingerprint** được tính trên public certificate để nhận diện signer. Không lấy hash APK rồi nhập làm fingerprint OAuth/Google Maps.

### 6.7. Đọc metadata trên thiết bị test

~~~sh
# Use only on an authorized test device.
adb devices
adb shell pm list packages com.example.fieldinspection
adb shell dumpsys package com.example.fieldinspection
adb shell pm path com.example.fieldinspection
~~~

Tìm installed `versionCode`/`versionName`, package, install flags/user/device policy. `dumpsys` có output dài và có thể chứa dữ liệu nhạy cảm về thiết bị; lọc trường cần thiết, không tự động đưa raw dump lên public ticket. `pm path` chỉ chỉ đường APK, **không chứng minh certificate** nếu chưa kiểm đúng package/artifact.

### 6.8. Đọc longVersionCode ở runtime

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build

@Suppress("DEPRECATION") // For API-level fallback shown in this example.
fun installedBuildMetadata(context: Context): Pair<String, Long> {
    val pm = context.packageManager
    val packageName = context.packageName
    val info = if (Build.VERSION.SDK_INT >= 33) {
        pm.getPackageInfo(
            packageName,
            PackageManager.PackageInfoFlags.of(0)
        )
    } else {
        pm.getPackageInfo(packageName, 0)
    }
    return packageName to versionCodeCompat(info)
}
~~~

Ví dụ minh họa đọc **installed package ID và version code dạng Long** bằng helper `versionCodeCompat` ngay bên dưới. API 28+ hỗ trợ `getLongVersionCode`, còn minSdk=26 yêu cầu nhánh fallback. Có thể dùng `PackageInfoCompat.getLongVersionCode` từ AndroidX Core khi phù hợp; không gọi `longVersionCode` vô điều kiện trên API cũ.

### 6.9. Mẫu tương thích minSdk 26 an toàn

~~~kotlin
import android.content.pm.PackageInfo
import android.os.Build

@Suppress("DEPRECATION") // PackageInfo.versionCode before API 28.
fun versionCodeCompat(info: PackageInfo): Long {
    return if (Build.VERSION.SDK_INT >= 28) {
        info.longVersionCode
    } else {
        info.versionCode.toLong()
    }
}
~~~

Không dùng runtime versionCode để tự quyết định **đẩy app update thay Play**; nó chỉ là metadata hỗ trợ diagnostics/features. Người dùng có thể ở channel/OS khác và bản được phép nhận do Play quyết định.

### 6.10. Kiểm bản đang dùng trước upgrade

Trên lab, lưu installed package/version/signature, DB fixture hash, account state, URI attachments và pending outbox **trước** khi cài candidate. Khi test thất bại, có thể biết lỗi do application ID/signer/OS hay migration, thay vì chỉ nhận ảnh “App not installed”.

## 7. Định danh chữ ký và cập nhật được Android chấp nhận

### 7.1. Chữ ký là điều kiện đồng thời

Android cập nhật package khi certificate của bản mới tương thích với certificate đang cài hoặc có **proof-of-rotation** hợp lệ theo OS/signing scheme; cùng applicationId và versionCode cao **không thay** signing identity. Nếu đổi private signing key mà không có lineage/Play key-upgrade path hợp lệ, update có thể bị từ chối.

### 7.2. Play App Signing

Với Google Play App Signing, developer ký **AAB** bằng upload key để Play nhận; Play ký APK giao thiết bị bằng app signing key. Khi so signer trên thiết bị với candidate từ Play, lấy **app signing certificate** của Play, không dùng fingerprint upload key làm kết luận về APK người dùng đang có.

### 7.3. Lý do một APK local không cài đè được bản Play

Nếu app Play 1.8.0 có signer P mà local release 1.9.0 APK ký upload key U, hai signer khác nhau, `adb install -r` có thể báo incompatibility. **Đó không tự chứng minh bản 1.9.0 trên Play sẽ fail**: đường Play sẽ ký APK bằng P hoặc key lineage theo cấu hình. Test qua đúng track của Play.

### 7.4. Key rotation có điều kiện theo phiên Android

Android APK Signature Scheme v3/v3.1 và Play App Signing upgrade có thể cho phép signing lineage; đường Play upgrade thường phân phối key mới cho Android 13+ và key cũ cho Android thấp hơn theo chính sách/cấu hình. Vì vậy cần test signer trên OS minimum và các mốc API liên quan, không giả **một fingerprint duy nhất** xuất hiện trên mọi version sau rotation.

### 7.5. Khác certificate ở nhiều cửa hàng

App cùng ID nhưng Play dùng signer P, MDM/OEM APK dùng signer M khác: cross-store update không mặc nhiên hoạt động. Với app có 200 phiếu offline, **không hướng dẫn uninstall để vượt signature mismatch**; có thể xóa dữ liệu app-private. Xác định source distribution và data recovery trước.

### 7.6. Provider APIs phụ thuộc fingerprint

Google Sign-In/OAuth, Firebase, Maps hoặc Android App Links có thể ràng buộc **package + signing certificate fingerprint**. Khi app local/debug chạy nhưng bản Play lỗi, kiểm certificate của Play-installed app, provider configuration và target app ID, không tắt authorization.

### 7.7. Những thứ signature không giữ thay bạn

Một update có chữ ký compatible vẫn có thể:

- Crash ở Room migration.
- Xóa drafts vì destructive migration.
- Đổi KeyStore alias khiến token cũ không đọc được.
- Thay backend contract làm app cũ không sync.
- Làm camera/location permission flow lỗi.
- Tăng memory hoặc network retry gây pin tụt.

Do đó **“signature PASS” là necessary gate, không là acceptance của toàn bản nâng**.

### 7.8. Chẩn đoán signature mismatch

~~~text
CHECK:
  Installed applicationId (exact string)
  Candidate artifact applicationId (exact string)
  Installed signer and certificate chain / rotation lineage
  Candidate distributed signer (not just local upload signer)
  OS API level (rotation support differs)
  Store/installer path and versionCode
DO NOT:
  clear storage, uninstall or re-sign a Play-installed APK
  to "make the test green" when legacy data must survive.
~~~

## 8. Khả năng nhận update theo Google Play: nhiều điều kiện hơn versionCode

### 8.1. Công thức eligibility

Play thường xem xét: ứng dụng trên Play có **cùng applicationId**, signing certificate compatible, user đã sở hữu app trong library hoặc app được preloaded theo điều kiện, user/device nằm trong targeting/track hợp lệ, và code mới **cao hơn code cài**. Người dùng có thể có auto-update preferences, mạng hạn chế hoặc rollout chưa tới lượt.

### 8.2. Play testing tracks không tạo một dòng version riêng biệt cho người dùng

Production, internal, closed, open tracks có thể có nhiều bản và tập người dùng khác nhau. Khi user **đủ điều kiện nhiều tracks**, Play có thể phân phối bản có **versionCode cao nhất tương thích** trong các tracks họ eligible; tester không luôn nhận đúng bản “closed” nếu production có code cao hơn.

### 8.3. Ví dụ hai tracks

| Track | versionCode | Người dùng |
| --- | ---: | --- |
| Production | 1905 | Mọi user production eligible |
| Closed testing | 1900 | Người đã opt-in đúng closed track |

Một closed tester eligible ở cả hai có thể nhận **production 1905** thay vì closed 1900. “Tôi đã add tester vào closed track” chưa chứng minh user sẽ cài 1900. Muốn test candidate mới, phải thiết kế code/track và eligibility tương ứng.

### 8.4. Eligibility và opt-in

User phải được phép tham gia track và thường cần **opt-in** theo quy trình Play; internal testing có cơ chế enrollment riêng. Một email được thêm vào danh sách tester nhưng account trên thiết bị chưa opt-in/đang dùng Play account khác có thể không thấy update. Test bằng test account thực, không suy từ screenshot danh sách emails.

### 8.5. Device targeting

Play có thể lọc theo minSdk, ABI/CPU, screen/device category, `uses-feature` required, country/region, availability, policy hoặc conditions của App Bundle. App candidate 1.9.0 ký đúng và code cao hơn vẫn có thể **không được offer** cho một Android API 25 nếu minSdk tăng lên 26.

### 8.6. Staged rollout

Một bản release đang rollout cho một phần user không được mọi thiết bị eligible nhận ngay. Không nên trả lời “versionCode đã tăng nên chắc tất cả cập nhật rồi”; phải ghi rollout percentage/track, available cohorts và monitoring. Pause rollout có thể ngăn thêm users nhận update, **không tự hạ binary** trên máy đã cập nhật.

### 8.7. Không suy từ cache Play Store

Play Store cache, sync account, user preferences và mạng có thể làm bản mới xuất hiện muộn. Khác biệt với lỗi package/signer/version hard blocker cần được xác minh bằng Play Console release status và thiết bị test; không yêu cầu user clear app data của Field Inspection để “ép” hiện update.

### 8.8. Release notes và app version không đồng nhất

Store listing/release notes có thể chứa “1.9.0”, nhưng thực tế artifact có code 1901 nếu team đã build lại. Release notes/marketing không là nguồn sự thật kỹ thuật. Ghi artifact build/code/track trong ticket; nếu user báo “tôi đang 1.9”, yêu cầu xem màn about có `versionName` và **diagnostic buildCode**.

### 8.9. Chốt trạng thái

~~~text
BUILT: Artifact exists.
SIGNED: Artifact has expected upload signing identity.
UPLOAD_ACCEPTED: Play Console accepted the bundle.
AVAILABLE: Eligible Play track/targeting offers it.
INSTALLED: Device actually received versionCode X.
UPGRADE_VERIFIED: Existing data survived and core flow passes.
~~~

Chuyển thẳng từ BUILT sang “mọi users đã update” là báo cáo không chính xác.

## 9. Thiết kế versionCode ledger không gây tắc đường phát hành

### 9.1. Vì sao cần ledger?

Một tổ chức có nhiều developers, CI builds, hotfixes, internal/closed tracks và production có thể cấp cùng versionCode nếu chỉ tự sửa số trong Gradle. Một khi code đã được Play dùng, không thể nộp lại artifact khác bằng cùng code. **Ledger** ghi số đã cấp, số đã upload, trạng thái, app/variant, commit, hash và track.

### 9.2. Mô hình record

~~~yaml
# Synthetic release ledger entry, not a file created by this lesson.
applicationId: "com.example.fieldinspection"
versionCode: 1900
versionName: "1.9.0"
gitRevision: "RECORD_ACTUAL_COMMIT"
variant: "productionRelease"
artifactSha256: "COMPUTE_ACTUAL_HASH"
track: "closed-testing"
state: "UPLOADED"
createdBy: "authorized-release-operator"
updatedAt: "YYYY-MM-DDTHH:mm:ssZ"
notes: "Candidate; pending upgrade-in-place tests"
~~~

Không đặt signing keystore, private token, Play service-account JSON hoặc danh sách email testers vào ledger công khai.

### 9.3. Các trạng thái code

~~~text
RESERVED -> BUILT -> SIGNED -> UPLOADED -> PUBLISHED
         |         |         |
         v         v         v
       FAILED    FAILED   REJECTED / WITHDRAWN
~~~

Nếu code chưa upload và build fail, có thể tái dùng theo policy có kiểm soát, nhưng nếu đã upload vào Play thì **không tự tái sử dụng** chỉ vì release bị dừng. Nên ưu tiên cấp code mới thay vì mạo hiểm không rõ history.

### 9.4. Chiến lược số đơn giản

Đối với một app: 1800 → 1801 (hotfix) → 1900 (minor) → 1901 (hotfix). Chỉ an toàn khi **không có code lớn hơn đã giao** cho cohorts cần update. Nếu closed test đã nhận 1950, bản hotfix production 1901 có thể không nâng được nhóm tester đó. Cần code phát hành mới lớn hơn cohort mục tiêu hoặc chiến lược versioning có kiểm soát.

### 9.5. Tránh “một branch giữ một dãy số” không phối hợp

~~~text
main/prod: 1800, 1801, 1802
beta:      2000, 2001
hotfix:    1803
~~~

Nếu beta users đã cài code 2001 và hotfix 1803 cần áp cho cả họ, Play sẽ không **downgrade** 2001 xuống 1803. Hãy phát hành bản roll-forward có code >2001 hoặc giữ beta track tương thích với bản sửa. Không sửa code 2001 đang phát hành để “đổi nhãn thành 1803”.

### 9.6. Tính giới hạn trước khi cấp code theo công thức

Một scheme mã hóa nhiều yếu tố như `major*1_000_000 + minor*10_000 + patch*100 + variant` cần proof về khoảng giá trị, collision, growth và giới hạn Play. Nếu một minor tăng tới 100 hoặc variant dùng quá 100 slots, có thể collision. Không giới thiệu công thức này như chuẩn: nó chỉ là ví dụ để team chứng minh bất biến **unique + increasing + within bound**.

### 9.7. Không tính trừ để rollback

Rollback code branch ≠ rollback binary trên thiết bị. Nếu bản 1900 đã cài, phát 1800 với mã nguồn cũ để “quay về” sẽ không được Play coi là update. Giải pháp là **roll-forward**: code 1901+ chứa logic cũ đã khôi phục và migration được thiết kế an toàn.

### 9.8. Multi-APK legacy và AAB

Ứng dụng cũ có thể dùng multiple APKs với versionCode khác nhau cho CPU/OS và phân phối chọn APK phù hợp. Android App Bundle giúp Play tạo APK tối ưu cho thiết bị và giảm nhu cầu tự đặt dãy code theo ABI. Không tự áp công thức mã hóa ABI cũ vào app bundle mới mà không xem yêu cầu hiện hành và lịch sử release.

### 9.9. Quy tắc release approval

Trước khi cấp code cho production, Release owner so:

1. Tất cả code đã nộp/publish liên quan.
2. Các tracks mà users đang nhận, kể cả internal/closed.
3. Code cao nhất trong tập người dùng được hỗ trợ.
4. VersionCode candidate và kế hoạch hotfix.
5. Giới hạn Play và service constraints.
6. Signed artifact metadata thực.

### 9.10. Audit code cần có owner

Một build pipeline tự tăng versionCode mà không ghi ledger khiến khó truy ngược “1901 nào đã chạy migration?”. Phải có ánh xạ một-một `versionCode + artifact hash + source revision` trong từng kênh và nhận diện nếu build lại cùng số. Một `versionName` đẹp không thay traceability.

## 10. Device eligibility: minSdk, ABI, features và app bundles

### 10.1. MinSdk là rào hỗ trợ runtime

`minSdk=26` nghĩa bản app yêu cầu Android API 26 hoặc cao hơn. Thiết bị API 25 đang dùng bản cũ minSdk 23 **không được nhận bản 1.9.0 minSdk 26**; có thể tiếp tục chạy bản tương thích cũ theo distribution/support policy. Không ghi “mọi user 1.8.0 sẽ nhận 1.9.0” chỉ vì versionCode cao hơn.

### 10.2. `compileSdk` không quyết định thiết bị được cài

`compileSdk` xác định bộ Android APIs dùng lúc compile; có thể tăng mà giữ `minSdk` nếu code có guards/fallback. `targetSdk` ảnh hưởng behavior/policy của Android, không đồng nghĩa `minSdk`. Muốn đổi mức OS tối thiểu, đó là **quyết định riêng**, cần review số users/devices bị loại và kế hoạch hỗ trợ.

### 10.3. Target SDK thay đổi hành vi khi update

Bản 1.9.0 có thể giữ applicationId/signing/version chính xác nhưng crash hoặc mất chức năng vì target SDK tăng, thay permission notification, foreground service, background location hoặc system-bar behavior. Release QA phải kiểm changes theo API levels đi qua; app installable **không bằng app usable**.

### 10.4. Native ABI và CPU

Nếu AAB chứa native `.so` từ Camera/ML/database SDK, Play/device cần APK phù hợp ABI (ví dụ `arm64-v8a`, `armeabi-v7a` hay `x86_64` tùy nhóm được hỗ trợ). Thiếu ABI có thể làm app không eligible hoặc crash khi load JNI. Test physical device thay vì chỉ emulator; không thêm ABI filter tùy tiện để “pass packaging”.

### 10.5. Required device features

Manifest `uses-feature` với `required="true"` có thể làm Play lọc thiết bị không có camera/NFC/GPS/telephony tương ứng. Khi plugin/library update tự thêm feature/permission hoặc manifest merger thay attributes, release targeting có thể đổi dù `minSdk` và code giữ nguyên.

### 10.6. Vì sao feature optional quan trọng?

Field Inspection có thể cho nhập dữ liệu bằng tay khi không có camera hoặc location chính xác, tùy business requirements. Nếu feature thật sự optional, manifest nên biểu thị chính xác tính optional và code xử lý fallback; đừng khai required camera để loại bỏ toàn bộ thiết bị chỉ vì có một màn chụp ảnh phụ.

### 10.7. Android App Bundle và splits

AAB cho phép Play tạo APK phù hợp cấu hình thiết bị: base, language/density/ABI splits, dynamic features/asset packs khi có. Không suy “AAB build xanh” là mọi split đã phù hợp. Cần kiểm conditional/dynamic feature delivery, missing module và mã chạy trên đúng API/ABI. Một APK local do bundletool tạo có thể dùng signer/targeting khác APK Play giao.

### 10.8. Screen/device categories và Play catalog

Phone, tablet, foldable, ChromeOS hoặc thiết bị chuyên dụng có feature/OS/ABI khác nhau. Nếu sản phẩm hỗ trợ tablet, tăng minSdk hoặc thêm required feature có thể vô tình loại tablet không có camera. Ghi matrix dựa trên **device catalog/telemetry** thay vì chỉ dùng flagship Android emulator.

### 10.9. Rủi ro khi nâng minSdk

| Tác động | Câu hỏi |
| --- | --- |
| Khả năng cập nhật | Bao nhiêu thiết bị vẫn chạy API dưới minimum mới? |
| Bảo mật | Bản cuối còn được backend hỗ trợ bao lâu? |
| Dữ liệu offline | User không thể cập nhật nhưng còn phiếu chưa sync? |
| Hỗ trợ | Có thông báo, export/sync, hướng dẫn nâng OS/máy? |
| Release QA | Có physical devices cho API minimum cũ/mới? |
| Chính sách Play | Targeting và yêu cầu API ở thời điểm phát hành ra sao? |

### 10.10. Điều kiện đúng khi người dùng không thấy update

Không chỉ kiểm versionCode. Xem device OS/API, ABI, required features, country/account/track, Play app ownership, rollout phase, package signature và network preferences. Một app bị lọc do minSdk không được “chữa” bằng tăng versionName.

## 11. Nguồn cài đặt và chuyển kênh phân phối

### 11.1. Google Play → Google Play

Đây là đường thông thường. Cần cùng applicationId, app signing compatible, code mới, Play track/availability và runtime/data compatibility. Test bằng bản A được Play phân phối, update B qua đúng test/production track; không tự thay APK tải từ Play bằng file upload-key-signed trên lab rồi kết luận Play update fail.

### 11.2. Direct APK → Direct APK

Thiết bị nhận bản tự phân phối qua MDM hoặc sideload trong phạm vi được phép. Cần same ID/signing identity và compatible code, OS/install permissions; có thể kiểm bằng `adb install -r` trên **device lab** nhưng không dùng lệnh này như hướng dẫn support cho users có drafts chưa sync.

### 11.3. Direct APK → Google Play

Nếu installed APK ký bằng signer khác APK Play phân phối, cross-store update có thể fail. Nếu cùng signer/valid lineage, về mặt Android có thể chấp nhận, nhưng Play còn điều kiện **user library/preload/track eligibility/installer behavior**. Kiểm cả Android và Play; không hứa cross-store seamless chỉ từ cùng applicationId.

### 11.4. Google Play → OEM/MDM

Tương tự, nếu OEM/MDM dùng signer khác Play, không bảo đảm cài đè. Với Google-generated Play app signing key, developer không mặc nhiên có private key đó để ký APK tự do; có thể dùng APK được Play ký và cung cấp từ các kênh Play hỗ trợ trong giới hạn, nhưng phải kiểm policy/cách phân phối và update behavior thực tế.

### 11.5. Nguyên tắc tránh update “bất ngờ”

Android không nhất thiết khóa mọi update theo installer gốc khi signer/ID/code tương thích. Nhiều stores có thể đưa bản cao hơn, gây bất ngờ nếu doanh nghiệp muốn user ở managed channel. Có thể cần chiến lược versionCode/management policy/channel coordination; không thiết kế code conflict để “bảo mật” kênh một cách không kiểm soát.

### 11.6. App có cùng ID nhưng tên khác

Store listing/app label có thể đổi, nhưng update identity vẫn theo applicationId và signing compatibility. Không dựa vào icon/branding để quyết định cài bản MDM “Field Inspection Pro” đè lên “Field Inspection”: kiểm package thực.

### 11.7. Có thể uninstall để đổi signer không?

Gỡ app rồi cài mới có thể xóa dữ liệu app-private/DB/outbox trên thiết bị. Nếu còn 200 pending chưa có server backup, thao tác này **mất dữ liệu nghiệp vụ**. Chỉ xem migration/cài mới như đường thay thế khi có explicit data export/sync/recovery đã test và được user/owner phê duyệt.

### 11.8. Store cung cấp bản thấp hơn

Nếu thiết bị đã có versionCode 2000 từ beta, OEM store chỉ có 1900, store không thể coi 1900 là update bản mới; vấn đề này vẫn xảy ra khi signing identity giống. Bổ sung hotfix code cao hơn hoặc sử dụng kênh đã đăng ký hợp lệ. Đừng xóa data chỉ để hạ code.

### 11.9. Bằng chứng multi-store

~~~text
Installed source: Play / direct / OEM / MDM
Installed app ID + code + signer certificate
Candidate source: named store/track
Candidate ID + code + signer/rotation lineage
Device OS / account and target eligibility
Migration path and user data backup status
Actual install-over-existing result
~~~

Chỉ ghi “multi-store update supported” sau khi kiểm đường **từ từng nguồn cài sang nguồn đích thực sự cần**.

## 12. Upgrade-in-place: kiểm tính bền vững dữ liệu người dùng

### 12.1. Cài đè không phải fresh install

Fresh install không có dữ liệu app cũ; upgrade-in-place thực sự giữ app-private data theo update model khi hệ thống chấp nhận package/signer/code. Nhưng **code mới vẫn phải đọc và migrate dữ liệu cũ đúng**. App mở được màn login chưa chứng minh Room DB không mất 200 operations.

### 12.2. Quy trình fixture U7

~~~text
PREPARE with official/supported app version 1.8.0:
  Install A from intended channel.
  Login as U7 with synthetic authorized credentials.
  Seed 1000 inspections in Room schema v3.
  Include INSP-0204 revision=7, pressure=120 kPa.
  Create 200 PENDING_SYNC operations while offline.
  Preserve fixture checksums, attachment refs and operation IDs.

UPDATE:
  Install candidate B 1.9.0 over A; DO NOT uninstall/clear data.
  Verify Android accepts same application identity.
  Open app, migrate DB v3->v4 if changed, no network.
  Check 1000 rows and 200 pending remain; save one new draft.
  Kill process and relaunch; verify new draft persists.
  Reconnect; verify server idempotency and account isolation.
~~~

### 12.3. Vì sao phải offline khi update?

Nếu thiết bị có mạng, worker có thể đồng bộ 200 pending trước/giữa test; lúc đó count giảm là behavior hợp lệ, nhưng ta không biết migration có bảo toàn queue. **Cố định network offline cho giai đoạn kiểm local persistence**, sau đó có giai đoạn reconnect riêng.

### 12.4. Invariants dữ liệu

| Trước update | Sau update offline | Giải thích |
| --- | --- | --- |
| 1.000 phiếu U7 | 1.000 phiếu U7 | Không mất/hợp nhất sai |
| 200 pending | 200 pending | Không bị xóa/mark synced sai |
| INSP-0204 rev 7 | Rev 7 | Không tự tăng revision |
| Áp suất 120 kPa | 120 kPa | Không đổi đơn vị giá trị |
| Attachment hashes | Không đổi | Tham chiếu file đúng |
| Current login U7 | Phiên hợp lệ/re-auth an toàn | Token policy độc lập dữ liệu |
| Outbox op IDs | Tập ID được giữ | Idempotency khi reconnect |

### 12.5. Room migration minh họa

Nếu app 1.9.0 đổi schema 3→4 và thêm cột timestamp:

~~~kotlin
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

val MIGRATION_3_4 = object : Migration(3, 4) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL(
            "ALTER TABLE inspection " +
            "ADD COLUMN last_local_edit_at INTEGER NOT NULL DEFAULT 0"
        )
    }
}
~~~

Ví dụ chỉ áp cho schema training giả định đã có bảng `inspection` và chưa có cột đó; phải kiểm Room migration registration/exported schemas và semantics timestamp `0`. Không copy SQL nếu model thực khác, không bật `fallbackToDestructiveMigration` để che thiếu migration khi còn pending drafts.

### 12.6. Migration có thể bị kill giữa chừng

Android có thể kết thúc process khi đang mở DB, hết bộ nhớ hoặc bị user tắt app. Migration cần transaction/rollback consistency theo framework và file attachments ngoài DB cần recovery logic. Test app crash/kill trước, trong và sau migration trên synthetic fixture.

### 12.7. Uninstall có thể phá bằng chứng

Nếu test engineer gặp lỗi update rồi uninstall A trước khi cài B, họ vừa xóa cơ sở kiểm in-place data. Báo cáo đúng là **fresh install after uninstall**, không là upgrade PASS. Giữ snapshot/fixture synthetic để tái hiện và không dùng thiết bị user có data thật để thử.

### 12.8. Khi dữ liệu không hiện nhưng DB còn

Có thể query/filter/account scope, migration, serialization hoặc UI load lỗi; không vội tuyên bố “data lost” chỉ vì màn danh sách rỗng. Ngược lại, 1.000 rows còn nhưng 200 outbox bị xóa **vẫn là data loss**. Đối chiếu cả business records và sync metadata.

### 12.9. Filesystem và DB

Ảnh camera/file attachments thường nằm ở app-private filesystem hoặc URI khác DB. Một Room transaction không tự bao cả file operation; kiểm references/checksums, orphan cleanup, file access permissions sau restart và storage migration. Không chỉ `SELECT COUNT(*) FROM inspection` rồi coi dữ liệu hoàn chỉnh.

### 12.10. Đóng gate nâng cấp

Khi applicationId/signer/code tương thích nhưng migration FAIL, release **No-Go** hoặc dừng rollout/roll-forward hotfix. Không đánh đạt chỉ vì app đã được Android Package Installer chấp nhận — đó mới là gate hệ thống.

## 13. Dữ liệu nhạy cảm, đăng nhập và Android Keystore sau update

### 13.1. Signing key không phải Android Keystore key của app

Certificate ký APK bảo vệ identity của package lúc phân phối, còn **Android Keystore** có thể giữ key cho token/encryption trong runtime. Một APK 1.9.0 cập nhật thành công không có nghĩa mã mới chắc chắn tìm được keystore alias cũ, giải mã đúng encrypted preferences hoặc refresh token vẫn được server chấp nhận.

### 13.2. Bốn loại trạng thái cần tách

| Trạng thái | Sau update có thể xảy ra | Ứng xử |
| --- | --- | --- |
| Local DB còn | Có nhưng UI query fail | Không xóa DB |
| Keystore key còn | Có, nhưng alias/config thay | Migration hoặc re-auth policy |
| Refresh token còn | Có, nhưng đã expired/revoked | Re-auth có kiểm soát |
| Play signing cert đúng | Có, nhưng provider config thiếu cert | Sửa OAuth/Firebase/API config |

### 13.3. Login loop sau khi tăng version

Nếu 1.8.0 login được mà 1.9.0 loop, kiểm auth SDK migration, redirect callback, token storage, Android Keystore policy, account ID và backend errors. Đừng quy cho `versionCode` tăng, cũng đừng yêu cầu user xóa app data để reset session nếu có offline drafts.

### 13.4. Khôi phục phiên khác dữ liệu nghiệp vụ

Khi KeyStore alias mất/khóa bị invalidated, re-login có thể là cách hợp lệ để lấy token mới. Tuy nhiên **1.000 records và 200 pending U7** vẫn phải được bảo vệ, không tự coi là cache xóa được. Dữ liệu chưa đồng bộ không thể tái tải từ server.

### 13.5. Account U7→U8

Nếu U7 logout và U8 login ngay khi callback refresh U7 về muộn, app 1.9.0 không được chấp nhận callback cũ vào state U8. Test session generation, DB partition, encrypted key references, WorkManager tasks và backend authorization. Một version update không cho phép thư viện auth bỏ qua tenant isolation.

### 13.6. Backup/restore không tương đương in-place update

Android Auto Backup và device-to-device restore có rules riêng: app-private data có thể được restore theo cấu hình, nhưng **Android Keystore keys không được bảo đảm chuyển cùng** encrypted data. Bản 1.9.0 cài mới trên thiết bị mới rồi restore local DB là test khác A→B trên cùng máy. Cần recovery/reauth flow riêng.

### 13.7. Multi-user/work profile

Một package ID có thể xuất hiện trong các user profiles/managed environments của Android; file/DB/credential state có thể riêng theo user profile. Khi QA kiểm cài đè, phải ghi profile/installer/MDM policy, không lấy kết quả ở personal profile suy business work profile đã được update và giữ dữ liệu.

### 13.8. Hậu kiểm

~~~text
Given: U7 has offline drafts and a prior authenticated session.
When: Android app updates 1.8.0/1800 -> 1.9.0/1900.
Then:
  U7 data remains in the correct account partition.
  Keystore/accessibility errors are classified, not swallowed.
  Credentials are not logged or copied into shared preferences.
  If re-auth is needed, pending data remains durable.
  U8 cannot view/send U7 operations after account switch.
~~~

## 14. Backend compatibility: bản cũ còn tồn tại sau khi release bản mới

### 14.1. Google Play không ép mọi người update ngay

User có thể offline lâu ngày, tắt auto-update, thiết bị bị Play targeting loại, dùng MDM hoặc ở rollout cohort chưa được chọn. Backend phải tiếp tục hỗ trợ các **app versions trong support window**; không được xóa endpoint/field mà app 1.8.0 vẫn cần chỉ vì 1.9.0 đã xuất bản.

### 14.2. Contract version khác versionCode

`versionCode=1900` là định danh bản ứng dụng, không tự bằng API schema v2 hay DB schema v4. Một client mới có thể hỗ trợ API v1 và v2; một client cũ có thể còn pending commands v1. Backend cần version negotiation/capabilities theo contract, không dùng so chuỗi versionName để đoán JSON format.

### 14.3. Expand–migrate–contract

1. **Expand:** backend hỗ trợ cả old/new request structures hoặc phiên bản endpoints.
2. **Migrate:** clients mới gửi payload format mới, telemetry theo build và capabilities.
3. **Observe:** kiểm users còn bản cũ, offline backlog age và errors.
4. **Contract:** chỉ thu hồi support cũ khi đáp business/policy, có hướng dẫn/recovery cho người còn lại.

### 14.4. Operation IDs và idempotency

Nếu client 1.8.0 gửi `op-82`, server commit nhưng HTTP response bị mất, client 1.9.0 sau upgrade không được tự tạo `op-83` cho cùng logical operation rồi tạo duplicate. Cần giữ operation ID bền trong outbox và server deduplication/reconciliation contract.

### 14.5. Revision conflicts

INSP-0204 có local revision 7 trong khi server đã revision 8 do người khác sửa. Sau reconnect, không retry HTTP 409 vô hạn hoặc overwrite âm thầm; cần merge/conflict resolution theo nghiệp vụ và giữ local draft. Một update thành công về signing/version không giải quyết conflict tự động.

### 14.6. Nâng minSdk làm users ở lại bản cũ

Nếu minSdk tăng từ 23 lên 26, nhóm API 23–25 không nhận candidate. Support policy phải nói server hỗ trợ app version cuối tương thích bao lâu và cách người dùng đồng bộ/export dữ liệu. Không khóa backend ngay sau release khiến những người **không thể nâng OS** mất quyền gửi phiếu.

### 14.7. Force-update là quyết định rủi ro cao

Feature flag `minimumSupportedVersion` có thể ngăn app cũ truy cập backend. Nhưng app đang offline có 200 phiếu chưa sync có thể mắc kẹt nếu không có đường restore/export. Force-update cần được chứng minh app có bản mới eligible cho thiết bị và data-preserving path, hoặc cung cấp recovery hỗ trợ. Không chỉ so `versionName` lexicographically.

### 14.8. Hậu kiểm với app cũ

~~~text
Server candidate:
  accepts 1.8.0 supported client payload (API v1)
  accepts 1.9.0 payload (API v2 or compatible)
  enforces auth/account ownership and revisions
  deduplicates stable operation IDs
  returns recoverable error codes for unsupported cases
  does not silently discard 30-day-old pending work
~~~

### 14.9. Không lấy versionName làm security boundary

Client có thể giả header `X-App-Version`. Backend authorization phải dựa token/claims/server policy và validate payload đúng contract, không coi một client báo code 1900 là được phép bỏ qua access controls.

## 15. Quyền truy cập, background work và UI sau khi cài update

### 15.1. Update giữ permissions đến đâu?

Khi cập nhật cùng package trên cùng thiết bị, hệ thống có thể giữ một số permission grants/app data theo Android rules, nhưng **không thể mặc định mọi quyền luôn được cấp**. User có thể thu hồi, OS auto-reset, target SDK/permission model mới thay behavior. Test denied/granted/revoked flows trên phiên OS hỗ trợ.

### 15.2. Runtime permissions

Camera, location, media library và notification permissions phải được hỏi/làm việc theo Android API/target policies. Một bản 1.9.0 có target SDK mới có thể cần logic runtime permission khác bản 1.8.0; đó là **regression sau update**, dù package/version/signature đều chuẩn.

### 15.3. WorkManager và process death

Jobs pending có thể bị OS defer, constraints thay, process chết trong update, hoặc logic scheduler mới làm duplicate/out-of-order. 200 outbox commands phải nằm bền trong Room, worker reconciliation idempotent, không phụ thuộc một callback trong RAM sống qua installation.

### 15.4. Exact timing không được đảm bảo

Android WorkManager không hứa công việc chạy vào đúng giây do mình chọn. Nếu U7 lưu local khi offline, app phải thể hiện trạng thái “chưa đồng bộ”, retry với backoff/jitter khi hợp lệ, có đường foreground/user-initiated sync nếu product yêu cầu. Không diễn giải 200 pending trong 5 phút offline là data loss.

### 15.5. Foreground service, alarms và target SDK

Thay `targetSdk` có thể kích hoạt restrictions khác về foreground services, background starts, exact alarms hoặc notification permissions. Không mở rộng quyền OS và chạy service vô thời hạn để “giữ update chạy”; kiểm behavior changes tại từng API level và sử dụng supported scheduler.

### 15.6. Navigation, deep links và App Links

App sau update phải xử lý callback login từ browser, App Links, deep links vào phiếu; signing certificate có thể ảnh hưởng verified links khi đổi app signing key. Test từ Play-installed build cùng account U7; không chỉ mở app từ launcher.

### 15.7. Cách đo người dùng thấy gì

| User action | Hệ thống cần chứng minh |
| --- | --- |
| Mở app sau update | Không crash, đúng account |
| Mở INSP-0204 | Đúng local data |
| Lưu draft | DB+outbox commit trước “Đã lưu” |
| Mất mạng | Draft còn; UI không báo synced |
| Chuyển foreground/background | State durable |
| Reconnect | Sync đúng idempotency/revision |
| Logout U7/login U8 | Không lộ dữ liệu |
| Mở deep link | Không bypass auth/permission |

### 15.8. Đánh dấu test rõ phạm vi

Một emulator API 35 dùng debug variant không chứng minh camera physical, Play app signing, U7 DB migration trên production release hay Android API 26 fallback. QA cần phân tầng **unit / integration / emulator / physical / Play-distributed**.

## 16. Chuẩn bị bản 1.9.0: release workflow từng checkpoint

### 16.1. Mốc R0 — Inventory bản đang dùng

Tập hợp **app IDs thực đã phát hành**, versionCodes, versionNames, Play tracks, signing certificate, minSdk/ABI targeting, rollout cohorts, OS distribution và known user data. Lấy từ release records/Play Console/telemetry có quyền; không phỏng đoán từ source hiện tại nếu binary cũ được build bằng pipeline khác.

### 16.2. Mốc R1 — Chọn số code

Tra release ledger và các tracks, đặt unique code 1900 **chỉ nếu** không xung đột với bản đã dùng và đáp yêu cầu mọi cohorts cần nâng. Nếu internal track đã nhận 2050, đặt 1900 có thể hợp lệ cho một nhóm nhưng không update được tester đã nhận 2050; quyết định rõ trước phát hành.

### 16.3. Mốc R2 — Cấu hình Gradle

Xác nhận release `productionRelease` dùng đúng `applicationId` và version. Kiểm Gradle wrapper, JDK/AGP, target/minSdk, product flavors, manifest merger, native dependencies và build scripts. **Không** tăng minSdk để xóa lỗi runtime khi chưa có quyết định support.

### 16.4. Mốc R3 — Release-like artifact

Tạo signed AAB/APK theo kênh. Kiểm package/version của **artifact cuối** với `bundletool`/`apkanalyzer` và signer với công cụ thích hợp. Với Play, đối chiếu upload certificate và app signing certificate tách biệt.

### 16.5. Mốc R4 — Test offline/data

Chạy 1.8.0→1.9.0 upgrade-in-place từ bản đang phát hành trên test device; giữ dữ liệu, Room migration, auth, app links, permissions, process death, camera và background flows. Dùng dữ liệu synthetic, không “tẩy” DB để pass.

### 16.6. Mốc R5 — Play internal/closed track

Upload bản được phê duyệt, xác minh Play accepted, tester opt-in/eligible, code cao nhất theo tracks; cài bản thực trên device. Signed local APK hoặc build debug **không** thay bằng chứng distribution.

### 16.7. Mốc R6 — Quan sát và quyết định

Theo dõi crash-free sessions/ANR, login/API errors, update/install failures, outbox backlog age và data integrity theo **app build + OS/device/cohort**. Đặt Go/No-Go, mức phân phối từng giai đoạn và người có quyền dừng/giảm tác động.

### 16.8. Mốc R7 — Production rollout

Xác minh signed artifact/track/availability, staged rollout rules, release notes, support comms và versionCode đã cấp. Khi dừng rollout, không nói tất cả đã rollback: các máy đã cài bản 1900 vẫn cần hỗ trợ/hotfix nếu lỗi.

### 16.9. Mốc R8 — Hậu kiểm adoption

Theo dõi tỷ lệ devices trên 1800/1900, cohorts không eligible vì OS hoặc track, app version cũ còn đồng bộ backend; không xóa API v1 chỉ vì production traffic của 1900 tăng.

### 16.10. Nhánh Go/No-Go

~~~mermaid
flowchart TD
    A["Source reviewed / version reserved"] --> B["Signed artifact metadata checked"]
    B --> C{"App ID + code + signing đúng?"}
    C -->|Fail| STOP["No-Go: sửa build/phát hành"]
    C -->|Pass| D["Play track upload + device install"]
    D --> E{"Upgrade-in-place dữ liệu có an toàn?"}
    E -->|Fail| STOP
    E -->|Pass| F["Backend/permissions/performance tests"]
    F --> G{"Critical regression?"}
    G -->|Có| STOP
    G -->|Không| H["Staged rollout + cohort monitoring"]
    H --> I["Expand / Pause / Roll-forward"]
~~~

Các checkpoint là **bằng chứng phải thu**, không phải cam kết mọi release có thể tự động đẩy đến người dùng sau một lần CI xanh.

## 17. CI/CD: cách chặn nhầm ID và số bản trước khi nộp

### 17.1. CI phải kiểm artifact, không chỉ biến cấu hình

CI cần dùng source revision đã review, verified toolchain, đúng variant, ký bằng credential của môi trường phù hợp, kiểm metadata của **AAB** và khi có APK test thì kiểm signer. Một string `versionCode=1900` trong file Gradle không đủ khi CI override hoặc build nhầm variant.

### 17.2. Guardrails nguồn và build

- Protected release branch/tag; code review/approval.
- Toolchain và resolved dependencies được pin.
- Production ID được xác minh qua final manifest.
- VersionCode unique, within bound và compatible release ledger.
- Target/min SDK và device targeting có impact review.
- Không cấp production signing secrets cho untrusted PR.
- Signed AAB hash/commit/variant/build ID được lưu.

### 17.3. Mẫu manifest của release evidence

~~~yaml
# Synthetic. Store in approved release records, not private keys.
service: MOBILE_APPLICATION_DEVELOPMENT
platform: android
appId: com.example.fieldinspection
versionName: "1.9.0"
versionCode: 1900
sourceRevision: "ACTUAL_COMMIT_TO_FILL"
variant: productionRelease
artifactType: AAB
artifactSha256: "COMPUTE_AFTER_BUILD"
uploadCertificateSha256: "VERIFY_UPLOAD_CERT"
playAppSigningSha256: "VERIFY_PLAY_CERT"
minSdk: 26
track: "closed-testing"
installTest:
  fromCode: 1800
  toCode: 1900
  upgradeInPlace: NOT_RUN
  offlineRecordsPreserved: NOT_RUN
approvedBy: "PENDING"
~~~

### 17.4. Shell gate không cần private key

~~~sh
# Example lab/CI inspection with installed Android SDK tools.
apkanalyzer manifest application-id app-production-release.apk
apkanalyzer manifest version-code app-production-release.apk
apksigner verify --verbose --print-certs app-production-release.apk
~~~

Việc so expected values/exit codes cần được CI script thực hiện bằng cách parse ổn định hoặc tool API phù hợp, không chỉ in output ra log. Không ghi mật khẩu/signing key vào shell args.

### 17.5. Kiểm bundle và upload

~~~sh
bundletool validate --bundle=app-production-release.aab
bundletool dump manifest --bundle=app-production-release.aab \
  --module=base
~~~

Sau build, artifact hash phải khớp file nộp. Upload Play accepted và bản đã phân phối có signing identity đúng là bước **khác** so `bundletool validate`.

### 17.6. Test signed release, không chỉ debug

R8/minification, manifest, applicationIdSuffix, App Links và SDK configs có thể khác nhau. Debug APK ký debug key không thể đại diện signer của Play; test production release-like và Play track trên thiết bị phù hợp.

### 17.7. Bảo vệ report

Release evidence có thể chứa fingerprints public, hashes, commit và build IDs. Không chứa keystore private/password, refresh token, user DB/ảnh hoặc Play API credentials. Nếu QA cần dữ liệu, dùng synthetic fixture với hash thay vì đính kèm bản ghi thực.

### 17.8. CI không thể tự chứng minh mọi đường

Một job build xanh có thể xác minh metadata, signing và unit/integration tests, nhưng **không tự xác minh** Play user opt-in, staged rollout cohort, min OS hardware, Room migration từ bản đang cài nếu thiếu fixture/device, hoặc notification/Keystore behavior. Kết quả chưa chạy phải là **NOT_RUN/BLOCKED**.

## 18. Ma trận thử Android versions, thiết bị và đường cài

### 18.1. Nhiều chiều, không phải một emulator mới nhất

Các trục cần cân nhắc: versionCode cũ, versionCode mới, Android OS minimum/phổ biến/mới, app signer, distribution source, network, permissions, legacy DB, work profile, ABI và device class. Tích Đề-các toàn bộ có thể quá lớn; dùng **risk-based combinations**, nhưng mọi đường dữ liệu/identity quan trọng cần trực tiếp kiểm.

### 18.2. Matrix ví dụ

| ID | Thiết bị/OS | Đường test | Rủi ro chính |
| --- | --- | --- | --- |
| M1 | Android API 26 physical | Play A 1800 → B 1900 | MinSdk, database, signer |
| M2 | Android API 28 lab | APK A → APK B cùng signer | v2/v3, API guards |
| M3 | Android API 32 lab | Play staged tester | Track, old rotation path |
| M4 | Android API 33+ | Play A → B, signing upgrade nếu có | App signing key rotation |
| M5 | arm64 device | AAB delivery | Native ABI/split/Camera |
| M6 | Tablet không camera | Play device catalog | Required feature filtering |
| M7 | Work profile/MDM | Managed A → B | Installer and profile data |
| M8 | API 25 legacy user | A supported, B minSdk 26 | Update unavailable and support |
| M9 | Offline U7 device | 1.000 rows/200 pending | Data migration |
| M10 | Closed tester with prod code higher | Track selection | Tester received unexpected code |

Đây là **test plan**, không phải các thử nghiệm đã chạy. API 25 ở M8 chỉ là user của bản cũ có minimum thấp hơn candidate, không phải máy dùng test `minSdk=26`.

### 18.3. Thiết lập baseline

Ghi thiết bị model/OS/ABI, release track/account, package/signature/version, network state, camera/location feature availability, DB counts và timestamps; không chạy build A với profile sạch rồi so B với data đã migrated. Sử dụng cùng fixture cho A/B khi có thể.

### 18.4. Test đường thất bại có chủ đích

Các thử nghiệm negative cần chứng minh **cơ chế chặn đúng**:

- Sai application ID → không phải update app cũ.
- Sai signing certificate → update-incompatible.
- Version code thấp hơn → không là bản update Play.
- Thiết bị dưới minSdk → không eligible/cài không thành công theo OS.
- Required feature thiếu → Play targeting loại.
- Room migration thiếu → No-Go, không destructive reset.

Không cố bypass Android signature/security checks để biến negative tests thành PASS.

### 18.5. Bằng chứng đúng tier

| Test | Đủ bằng chứng từ unit? | Cần thêm |
| --- | --- | --- |
| Version comparison pure logic | Có | Release code ledger |
| Gradle merged manifest | Không chỉ unit | Artifact inspection |
| Signer continuity | Không | APK/Play-installed certificate + device |
| Device eligible | Không | Play/device catalog/track |
| Room v3→v4 | Không chỉ fake | Legacy DB migration test |
| Camera/Keystore | Không | Physical device |
| Staged rollout selection | Không | Play track/tester account |
| Outbox server reconcile | Không | Integration/backend/device |

### 18.6. Test theo cặp chưa đủ cho data loss

Pairwise coverage giảm số trường hợp, nhưng lỗi mất dữ liệu có thể cần tương tác **API 26 + upgraded legacy DB + offline + signer P + U7 credential** cùng lúc. Với critical invariants, chọn explicit end-to-end cases thay vì dựa hoàn toàn vào pairwise.

### 18.7. Kết quả chưa chạy là NOT_RUN

Trên máy không có Android API 26 hoặc Play tester enrollment, không tự ghi PASS vì build targetSdk cao hơn. Nếu thiết bị không khả dụng, ghi **NOT_RUN với owner và kế hoạch bổ sung/đánh giá rủi ro**.

### 18.8. Release installation path phải tương đương thực tế

Test upgrade từ A ký local self-signed sang B ký same local key có thể chứng minh installer-level logic, nhưng không chứng minh bản Play App Signing 1.8.0→1.9.0. Để kiểm đường người dùng thật, cài **Play-distributed A và B** trên test account.

### 18.9. Dữ liệu thực không dùng làm fixture mặc định

Không lấy 1.000 phiếu khách hàng thật/refresh token làm dữ liệu CI. Có thể tạo data synthetic với IDs/ảnh giả/độ trễ tương ứng, giữ kiểm đếm và checksums. Nếu cần chẩn đoán trên user device, tuân theo consent/authorization/privacy/retention policy.

### 18.10. Test sau update phải kiểm thêm một phiên offline

Cài B xong thì tắt mạng, sửa phiếu và kill process, mở lại để kiểm durable local save. Sau đó reconnect cho sync; tách hai giai đoạn để phát hiện outbox mất trước khi server có thể nhận và xóa các commands hợp lệ.

## 19. Chẩn đoán lỗi cài đặt và không nhìn thấy bản cập nhật

### 19.1. Cách triage nhanh

1. Xác định app A có trên máy và source Play/MDM/direct.
2. Đọc installed `applicationId`/code/signature.
3. Đọc candidate artifact `applicationId`/code/signature.
4. Xác định OS API, required features, Play account/track/region.
5. Phân biệt installer rejection, Play ineligibility và runtime crash.
6. Chọn recovery **không xóa dữ liệu** và ghi tình trạng evidence.

### 19.2. `INSTALL_FAILED_UPDATE_INCOMPATIBLE`

Thường liên quan package cùng ID nhưng signer không tương thích. Xác minh certificates và rotation lineage; không đổi versionName để sửa, cũng không gỡ app có dữ liệu offline. Với Play-installed app, thử đúng Play track thay vì APK upload-key-signed.

### 19.3. `INSTALL_FAILED_VERSION_DOWNGRADE`

Một APK có versionCode thấp hơn installed thường bị hệ thống từ chối trong update path. Một số developer options/tool flags dùng trên lab có thể cho đường đặc biệt, nhưng **không dùng để suy Google Play sẽ phân phối downgrade** và không hướng dẫn người dùng bypass.

### 19.4. `INSTALL_FAILED_OLDER_SDK`

Thiết bị có API dưới minSdk của candidate. Kiểm minSdk trong **artifact thực**, không chỉ Gradle source. Cần giữ bản cũ/hỗ trợ nâng OS hoặc điều chỉnh app minimum có kiểm thử; không thể bắt Android API 25 chạy API được đánh dấu chỉ có ở API 26 một cách an toàn.

### 19.5. `INSTALL_FAILED_MISSING_SHARED_LIBRARY` hoặc native errors

Manifest `uses-library`/required features hoặc các native `.so` không tương thích có thể cản cài/chạy. Kiểm merged manifest, ABI splits, dependency versions và thiết bị; không quy tất cả cho versionCode.

### 19.6. “App not installed” thiếu bằng chứng

Đây chỉ là mô tả UI; có thể do signer, package, version, storage, policy hoặc invalid APK/splits. Thu sanitized installer error code trên lab, app metadata và OS; không hướng dẫn users “Reset Factory” trước chẩn đoán.

### 19.7. Play chỉ hiện bản cũ

Kiểm:

- Có release B được Play accepted/published trong đúng track không?
- User có eligible/opt-in account và country/device target không?
- B code có **cao hơn installed code** và cao nhất trong eligible tracks không?
- App đã có trong user library/OEM preload khi Play xem xét update không?
- App OS/ABI/features có tương thích B không?
- Có staged rollout chưa tới cohort không?

Không sửa signing key của app vì “Play Store cache chưa refresh” khi chưa có evidence.

### 19.8. App mở nhưng không thấy dữ liệu

Đây là **runtime/data incident**, không còn đơn thuần installer issue. Kiểm Room migration, DB ownership/query, encrypted prefs/auth token, current account, outbox và UI. Không tuyên bố update PASS đầy đủ chỉ vì `adb install -r` trả success.

### 19.9. Client dùng code 1900 nhưng server nói unsupported

Có thể backend minimum-client-version policy, schema compatibility hoặc authentication issue. Kiểm server contract/capability negotiation và error codes, không chỉ tăng `versionName` hoặc giả header mới. Nếu user còn 200 pending, cần recovery trước khi khóa họ khỏi đồng bộ.

### 19.10. Tạo incident record

~~~text
Symptoms: Play update not offered / install failed / app crashes
Installed: package, code, signer, OS, source store, profile
Candidate: package, code, signer, track, targeting
Known: exact error code and time if available
Unknown: data state, backend status, account eligibility
Safety: do not clear app data if pending offline drafts exist
Owner: Android + Release + Data as indicated
Next: one bounded read-only verification step with evidence
~~~

## 20. Cập nhật có rollback được không?

### 20.1. Ba nghĩa của “rollback”

**Rollback source:** Git revert một thay đổi. **Rollback distribution:** dừng/phân phối lại bản trên store theo khả năng và chính sách. **Rollback user data/schema:** làm dữ liệu sau migration trở về dạng app cũ đọc được. Ba việc **không tự kéo theo nhau**.

### 20.2. VersionCode không giảm để cứu bản lỗi

Nếu người dùng đã cài 1900, release một AAB 1800/1850 từ nhánh code cũ **không phải** cách cập nhật bình thường trên Play. Để khôi phục logic cũ, thường phải làm **roll-forward** trong build 1901+ với code đã sửa/đảo logic, giữ package/signing identity và kiểm DB v4.

### 20.3. Schema có thể không downgrade

Sau Room v3→v4, app 1.8.0 viết cho schema v3 có thể không mở database v4; ép hạ APK không bảo đảm phục hồi. Phải thiết kế migration reversible/forward-compatible **trước release** hoặc phát hotfix đọc được schema v4. Không xóa DB để app cũ mở được.

### 20.4. Pause rollout chỉ tác động người chưa cập nhật

Nếu B rollout 10%, dừng rollout không làm những máy đã nhận 1900 quay về 1800. Trạng thái đúng: “paused; affected installed cohort still on 1900”. Cần feature flag mitigation và hotfix plan cho chính cohort đó.

### 20.5. Feature flags

Có thể tắt nhánh UI/API mới nếu app còn đọc config và có fallback. Nhưng nếu startup crash **trước khi tải remote config**, kill switch không có tác dụng trên máy đã cài. Design last-known safe defaults hoặc roll-forward hotfix.

### 20.6. Backend compatibility

Nếu server deploy mới phá API v1, có thể phục hồi contract cũ nhanh hơn app store hotfix. Nhưng server fix không làm Room v4 migration tự sửa. Đánh giá impact path trước khi chọn, không sửa “bất kỳ thứ gì có thể restart”.

### 20.7. Kế hoạch hai cohort

~~~text
Cohort A: still on 1800 (not yet updated)
  -> pause new rollout if B unsafe
  -> keep backend v1 compatibility

Cohort B: already on 1900 (possibly DB schema 4)
  -> mitigate if supported
  -> prepare 1901+ hotfix compatible with DB schema 4
  -> validate in-place upgrade from 1900

Both:
  monitor login/outbox/data loss and stop further damage
~~~

### 20.8. Khi versionCode “nhảy xa”

Nếu beta tester đã cài 2100, hotfix prod 1901 không update được họ qua Play. Team cần phát code cao hơn tới eligible testers hoặc điều chỉnh release strategy; không bắt tester uninstall nếu họ có dữ liệu. Đây là lý do ledger phải xem **mọi tracks**.

### 20.9. Đặt stop rule

**No-Go:** sai ID/signer/code, data loss, cross-account leak, login core broken, missing device support không được duyệt, Play rejection hoặc unsigned/mismatched artifact. Metrics performance/ANR có budget, nhưng **hard safety findings** không được làm mờ bởi rollout sample nhỏ.

### 20.10. Báo cáo chính xác

Không nói “rollback completed” chỉ vì bấm pause. Nêu code bị ảnh hưởng, % installed/eligible, dữ liệu đã migrate, mitigation còn tác dụng trên nhóm nào, hotfix number/track và lỗi chưa được xác minh.

## 21. Đo hiệu quả cập nhật sau khi phát hành

### 21.1. Adoption theo installed versionCode

Phân tầng daily active devices/users theo app code, OS, model, track khi đo được. Một user offline chưa gửi telemetry có thể không xuất hiện trong dashboard; **0 reported users trên code 1800 không đồng nghĩa không còn ai chạy 1800**.

### 21.2. Crash-free sessions và ANR

Rate phải có denominator nhất quán. Ví dụ synthetic:

~~~text
1800: 9,500 daily devices, 95 devices with ANR -> 1.00%.
1900:   500 daily devices, 10 devices with ANR -> 2.00%.
~~~

Raw count 10 thấp hơn 95 nhưng rate bản 1900 cao gấp đôi. Đây là tín hiệu xem xét pause, sau đó cần so matched OS/device/usage cohorts và uncertainty trước khi kết luận causal.

### 21.3. Tỷ lệ cập nhật thành công không phải tỷ lệ download

Mỗi bước có thể có tỷ lệ khác: eligible, offered, download started, install completed, first launch successful, user authenticated, data migrated, core flow usable. Khi store báo delivery completed mà first launch crash, không tuyên bố release healthy.

### 21.4. Outbox và backend metrics

Theo dõi pending count, oldest pending age, retries, 401/409/5xx, accepted operations, idempotency conflicts, offline session ratio và data-loss reports. Số pending tăng trong lúc mất mạng có thể hợp lệ; sau reconnect cần nhìn **reconciliation success và queue age**.

### 21.5. Performance regression

So startup/scroll/frame-time/memory/DB save latency trước-sau với cùng workload, device/OS/cache/thermal state. Một bản B load 800 phiếu trong 650ms thay vì A load đủ 1.000 trong 900ms không phải tối ưu nếu query bỏ 200 records.

### 21.6. Những nhóm dễ bị bỏ sót

- Thiết bị minSdk thấp hơn bản mới.
- App cài từ MDM/third-party stores.
- Users offline nhiều tuần, không gửi telemetry.
- Tablet hoặc Android Go/low-memory.
- OS/ABI cụ thể có native SDK issue.
- Tester nhận code cao hơn production.
- Work profile người dùng doanh nghiệp.

### 21.7. Cập nhật support scripts

Nếu khách hỏi “Tại sao tôi không thấy 1.9.0?”, support cần kiểm versionCode, OS, installed source, Play account/track và eligibility theo thông tin được phép thu. **Không** khuyên clear Field Inspection app data khi người đó còn 200 bản nháp chưa đồng bộ.

### 21.8. Trạng thái nên công bố

~~~text
Release 1.9.0 / code 1900:
  uploaded = confirmed / not confirmed
  available track = named
  canary percentage = actual value
  installed cohort = actual estimated count
  crash/ANR and sync SLO = actual evidence
  update-in-place tested = actual device and fixture
  blocked devices = known OS/targeting list
  unresolved incidents = linked and owned
~~~

Không điền số giả vào báo cáo production.

## 22. Quyết định phát hành, thông báo người dùng và bàn giao

### 22.1. Go/No-Go thuộc nhiều owner

Android lead có thể xác minh build; Security sở hữu signing identity; Release owner quyết định Play track và code; QA/Data bảo đảm 200 pending; Backend xác nhận old-client support; Support xác nhận người dùng ở OS cũ hiểu khả năng nâng cấp. Một ô CI xanh không thay chữ ký của các owner.

### 22.2. Bảng trách nhiệm tối thiểu

| Hạng mục | Owner chính | Chứng cứ |
| --- | --- | --- |
| `applicationId`/variant | Android lead | Merged manifest/artifact |
| `versionCode`/ledger | Release owner | Ledger + Play records |
| Signer/app signing identity | Release/Security | Cert fingerprints/Play Console |
| minSdk/device targeting | Android/QA | Device catalog/OS tests |
| Track/user eligibility | Play operator | Testing enrollment/release status |
| Data migration/outbox | Data/Mobile | A→B fixture, counts/checksums |
| Backend old clients | Backend owner | Contract tests |
| Support/incident | Support/IC | Approved scripts/runbook |

### 22.3. Truyền thông khi có user không eligible

Ví dụ một thiết bị Android API 25 đang dùng bản cũ nhưng bản mới minSdk=26: hướng dẫn rõ yêu cầu nâng OS/thiết bị theo khả năng, cách giữ và đồng bộ dữ liệu với bản đang dùng, support window và các chức năng có giới hạn. Không nói “lỗi do mạng của bạn” khi thiết bị bị targeting loại.

### 22.4. Mẫu thông điệp khi update bị lỗi

~~~text
Chúng tôi đang kiểm tra vấn đề cập nhật Field Inspection
trên một số thiết bị. Nếu bạn đang lưu phiếu ngoại tuyến
hoặc thấy trạng thái "Chưa đồng bộ", vui lòng không gỡ
ứng dụng hoặc xóa dữ liệu để tự khắc phục.

Để đội hỗ trợ kiểm tra, hãy cung cấp phiên bản Android,
phiên bản ứng dụng hiển thị và thông báo lỗi không chứa
thông tin nhạy cảm qua kênh hỗ trợ chính thức.
Chúng tôi sẽ cập nhật hướng dẫn đã được xác minh.
~~~

Không yêu cầu user gửi password, refresh token, ảnh tài liệu hoặc raw SQLite DB.

### 22.5. Mẫu handover release

~~~yaml
# Training handover; fields require real evidence for production.
releaseId: "FI-ANDROID-1900-EXAMPLE"
applicationId: "com.example.fieldinspection"
currentVersionCode: 1800
candidateVersionCode: 1900
candidateVersionName: "1.9.0"
track: "closed-testing"
artifactSha256: "COMPUTE_ACTUAL"
playUploadCertSha256: "VERIFY_ACTUAL"
playAppSigningCertSha256: "VERIFY_ACTUAL"
osMinimum: 26
targetingEvidence: "PENDING"
updateFrom1800Test: "NOT_RUN"
roomMigrationTest: "NOT_RUN"
pendingOutboxPreserved: "NOT_RUN"
backendOldClientSupport: "PENDING"
rolloutDecision: "NO_GO_UNTIL_VERIFIED"
owner: "Release role"
receiverAcknowledged: false
~~~

### 22.6. Không đưa secret vào handover

Ghi public certificate fingerprint và tham chiếu secret manager có quyền, không chèn private `.p12`/`.jks`, Play service account key, password hay production token. Người nhận phải có quyền release tương ứng và xác nhận đã tiếp nhận; không gửi file ký qua chat để “bàn giao nhanh”.

### 22.7. Nếu release owner rời nhóm

Rủi ro không chỉ “mất người click Play”: thiếu release ledger/version strategy, người quản lý signing key, Play IAM, thiết bị test và cách phân biệt bản Play signed với local upload-signed. Bàn giao phải có backup owner và diễn tập với **nonproduction/synthetic app** trước khi nhận quyền.

### 22.8. Tài liệu cần cập nhật sau mỗi major change

Nếu nâng AGP/Gradle, Play key rotation, minSdk, product flavor scheme, Room schema hoặc backend API, revising release guide là một hạng mục của PR/release. Không giữ screenshot Play Console cũ như lời đảm bảo cách thức hiện hành.

### 22.9. Postmortem khi phát nhầm ID/code

Phân tích vì sao CI không chặn nhầm variant, release code ledger thiếu quyền/traceability, approval chỉ xem versionName hoặc tester track bị code thấp. Thêm **prevent/detect/mitigate actions** có owner/evidence, không chỉ nhắc “release engineer chú ý hơn”.

### 22.10. Kiến thức cần giữ qua các năm

Giữ lịch sử signing cert/lineage, package IDs, versionCode ledger, artifact hashes, store tracks, OS support và migration constraints. Một code 1800 phát hành từ hai năm trước vẫn có thể tồn tại trên thiết bị offline; thiếu hồ sơ bản cũ khiến hotfix 2100 không còn đường test từ DB schema v1/v2.

## 23. Mười hai tình huống tổng hợp

### 23.1. Case A — Refactor namespace làm đổi applicationId ngoài ý muốn

**Given:** App production A có `applicationId=com.example.fieldinspection`, nhưng project không khai explicit và suy từ `namespace`. **When:** developer refactor namespace thành `com.example.fi`, build B thành app ID mới. **Tín hiệu:** Play từ chối upload cho listing cũ hoặc máy cài thành app khác. **Xử lý:** đặt `applicationId` explicit theo ID đã phát hành, xác minh final manifest của `productionRelease`; không tự tạo listing mới khi user có dữ liệu offline. **Test:** artifact ID A=B, update-in-place, DB 1.000/200 vẫn còn.

### 23.2. Case B — UI ghi 2.0 nhưng versionCode thấp hơn

**Given:** A versionName `1.8.0` code 1800; B versionName `2.0.0` code 1700. **Tín hiệu:** Play không coi B là bản update hoặc không chấp nhận release. **Xử lý:** cấp code mới cao hơn theo ledger và mọi tracks, build/ký lại artifact; không đổi chỉ tên hiển thị. **Test:** kiểm Play version records, installed update.

### 23.3. Case C — Tester nhận production thay closed test

**Given:** Production code 1905, closed test code 1900, tester opt-in closed. **Tín hiệu:** thiết bị báo version 1905. **Giải thích:** user eligible ở cả hai tracks và Play chọn versionCode cao nhất tương thích. **Xử lý:** xem track strategy/candidate code, điều kiện enrollment, không gọi Play bug khi logic đúng. **Test:** test account+installed code trên Play track.

### 23.4. Case D — Cài APK local không cập nhật bản Play

**Given:** Play 1.8.0 ký app signing cert P, APK local 1.9.0 ký upload cert U khác P. **Tín hiệu:** signature mismatch. **Xử lý:** lấy 1.9.0 qua Play testing track/đúng signer, không uninstall. **Test:** Play A→Play B, 200 pending còn; không dùng local upload-key-signed APK để suy Play signer.

### 23.5. Case E — Tăng minSdk loại thiết bị thực địa

**Given:** A minSdk 23 có người dùng API 25, B minSdk 26. **Tín hiệu:** một nhóm devices không nhận update dù code tăng. **Xử lý:** xem Play device targeting/OS telemetry, đánh giá business support, giữ backend/API compatible cho app cũ hoặc có đường nâng OS/thiết bị. **Test:** API 25 bản A vẫn sync an toàn, không đổ lỗi network.

### 23.6. Case F — Required camera feature lọc tablet

**Given:** SDK camera update thêm `android.hardware.camera` required trong merged manifest, một số tablet doanh nghiệp không camera. **Tín hiệu:** Play catalog loại tablet. **Xử lý:** nếu camera thật sự optional, sửa manifest merger/feature và UX fallback; nếu required, có quyết định sản phẩm và support. **Test:** kiểm final manifest/device targeting và tablet.

### 23.7. Case G — Fresh install PASS, update làm mất outbox

**Given:** B Room v4 fresh install bình thường, nhưng A v3→B v4 dùng destructive migration xóa 200 pending. **Tín hiệu:** sau update danh sách có thể còn cloud records nhưng phiếu local chưa sync mất. **Xử lý:** No-Go, test migration từ fixture A, giữ data, explicit migration và hotfix nếu cần. **Test:** 1.000 rows/200 pending và ID checksums.

### 23.8. Case H — MDM signer khác Play

**Given:** MDM A signer M, Play B signer P, cùng applicationId và code B mới hơn. **Tín hiệu:** Android từ chối cập nhật. **Xử lý:** xác minh multi-store signer compatibility và Play library/eligibility; nếu không hỗ trợ, cung cấp lộ trình data-preserving migration/giữ MDM channel. **Không** yêu cầu uninstall U7 có 200 pending.

### 23.9. Case I — Bản hotfix code thấp hơn bản beta

**Given:** Beta code 2100, production A code 1800, prod hotfix code 1901. **Tín hiệu:** beta users không nhận 1901 qua Play. **Xử lý:** phát bản roll-forward code cao hơn 2100 theo policy/track, giữ migration compatibility. **Test:** cả beta 2100→hotfix và prod 1800→hotfix.

### 23.10. Case J — Login lỗi sau khi ký Play

**Given:** B package/signer/update đều hợp lệ, nhưng Google Sign-In chỉ hoạt động ở debug. **Tín hiệu:** OAuth config error trên Play-installed B. **Xử lý:** kiểm Play app signing certificate fingerprint, đúng Android OAuth client/package, backend callback, không tự đổi app signing key để làm login chạy. **Test:** app từ đúng Play track trên device.

### 23.11. Case K — Pause rollout nhưng người đã cài vẫn crash

**Given:** B code 1900 rollout cho 10%, startup crash; Release pause. **Tín hiệu:** crash từ cohort 1900 vẫn tiếp diễn. **Giải thích:** pause không hạ bản trên máy. **Xử lý:** mitigation/hotfix 1901+, không xóa DB, monitor cohort cũ/mới và thông báo đúng trạng thái. **Test:** B→hotfix và A→hotfix đều pass.

### 23.12. Case L — VersionCode đúng nhưng backend chặn app cũ

**Given:** Backend v2 xóa endpoint v1 đúng ngày B production release, U7 1.8.0 đang offline ba tuần. **Tín hiệu:** U7 reconnect nhận 400/401, không sync được 200 pending. **Xử lý:** expand–contract/API compatibility hoặc recovery policy, không đánh dấu 1.8.0 “đã biến mất”. **Test:** 1.8.0 và 1.9.0 cùng được server hỗ trợ theo window, giữ idempotency.

## 24. Ma trận 80 ca kiểm thử application ID, version và upgrade

Các ca **REL-01 đến REL-80** là **test specifications**, **không phải** 80 tests đã chạy. Với mỗi ca, khi áp dụng phải ghi exact `applicationId`, `versionCode`, source/release track, signer certificate, OS/API/ABI, fixture, preconditions, steps, expected, actual, evidence và `PASS/FAIL/BLOCKED/NOT_RUN`. Không chuyển NOT_RUN thành PASS chỉ vì đã đọc tài liệu Android hay xây dựng được mã nguồn.

### 24.1. Danh tính ứng dụng và build variants (REL-01 đến REL-12)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-01 | Build production candidate | Artifact app ID đúng `com.example.fieldinspection` |
| REL-02 | Refactor code package | App ID vẫn giữ nguyên |
| REL-03 | Đổi `namespace` nhưng app ID explicit | Merged manifest giữ installed identity |
| REL-04 | Xóa explicit `applicationId` và đổi namespace | Gate phát hiện ID vô tình đổi |
| REL-05 | Debug build dùng suffix `.debug` | Là app riêng, không cập nhật production |
| REL-06 | Development flavor dùng suffix `.dev` | Cài song song, không lẫn data |
| REL-07 | `productionRelease` được CI chọn | Đúng app ID/variant, không phải staging |
| REL-08 | Thay app label/icon | Không coi là thay applicationId |
| REL-09 | Chỉ đọc source manifest | CI yêu cầu kiểm final manifest |
| REL-10 | Library module đổi namespace | Không suy library ID là Play app ID |
| REL-11 | Final manifest merge thêm feature | Targeting diff được review |
| REL-12 | Candidate applicationId mới | No-Go cho cập nhật app cũ, cần migration plan |

### 24.2. VersionName, versionCode và code ledger (REL-13 đến REL-24)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-13 | A 1800, B 1900 | Version ordering đúng |
| REL-14 | A 1800, B `versionName=2.0` code 1700 | Không coi B mới hơn theo name |
| REL-15 | B dùng cùng code 1800 | Play release gate từ chối reuse |
| REL-16 | Candidate code vượt giới hạn Play | Gate ngăn upload |
| REL-17 | CI build hai artifacts cùng code khác hash | Phát hiện conflict |
| REL-18 | Code đã upload rồi release bị dừng | Không tái sử dụng mù |
| REL-19 | Beta code 2100, hotfix code 1901 | Beta cannot receive lower-code update |
| REL-20 | Product flavor có code ranges | Không collision, trong giới hạn |
| REL-21 | `versionName` dạng `1.10` vs `1.9` | Không dùng lexicographic ordering |
| REL-22 | Rollback Git rồi cấp code 1800 | Không coi đó là Play hotfix |
| REL-23 | Production code 1905, closed code 1900 | Tester nhận code cao eligible được giải thích |
| REL-24 | Ledger thiếu commit/hash/track | Release evidence incomplete |

### 24.3. Signing, artifacts và installer (REL-25 đến REL-36)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-25 | `aapt dump badging` đọc APK | Đúng app ID/code/name/minSdk |
| REL-26 | `apkanalyzer` đọc APK | Đối chiếu app ID, code, OS metadata |
| REL-27 | `bundletool validate` AAB | Không nhầm validate với Play acceptance |
| REL-28 | AAB upload ký upload key U | Play nhận đúng registered U |
| REL-29 | Play installed APK ký app signer P | Dùng P để kiểm installed update identity |
| REL-30 | Local APK ký U cài đè app Play ký P | Mismatch được chẩn đoán, không clear data |
| REL-31 | APK signer đúng nhưng app ID sai | Update blocked như app khác |
| REL-32 | Chữ ký khác, không lineage hợp lệ | Không vượt signature enforcement |
| REL-33 | Signing key upgrade có rotation | OS-dependent compatibility được kiểm |
| REL-34 | APK bị sửa sau ký | Verify fail, No-Go |
| REL-35 | MDM APK M update Play APK P | Chỉ đánh supported nếu signers compatible/tested |
| REL-36 | Device nhận candidate code thấp | Không giả installer/tool bypass là Play update |

### 24.4. Google Play tracks, OS và device targeting (REL-37 đến REL-48)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-37 | Tester chưa opt-in track | Không suy họ được nhận B |
| REL-38 | Device API 25, B minSdk 26 | Không offer update, support plan đúng |
| REL-39 | Tablet không camera, manifest required camera | Device targeting được giải thích |
| REL-40 | Candidate thiếu native ABI | Catalog/install/native loader test phát hiện |
| REL-41 | AAB split thiếu dynamic feature | App not marked usable before delivery check |
| REL-42 | Closed test có 1900, production 1905 | Eligible tester receives highest compatible code |
| REL-43 | User đủ Play track nhưng không thuộc region | Availability được ghi chính xác |
| REL-44 | Play rollout mới ở 10% | Không nói mọi users có bản mới |
| REL-45 | App A từ MDM chưa thuộc Play library | Play eligibility được kiểm riêng |
| REL-46 | Android API 26 physical | Candidate install/update/core flow pass |
| REL-47 | Work profile dùng MDM | Kiểm source/owner/profile và local data |
| REL-48 | Target SDK bump ảnh hưởng permission | Runtime behavior test đạt, không chỉ install |

### 24.5. Dữ liệu cũ, migration và offline (REL-49 đến REL-60)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-49 | Fresh install B vào máy sạch | Không nhầm thành upgrade PASS |
| REL-50 | A 1800→B 1900 không gỡ app | Upgrade-in-place đạt |
| REL-51 | Room v3 có 1.000 rows | Schema v4 giữ đủ 1.000 |
| REL-52 | U7 có 200 pending offline | B giữ nguyên 200 pending |
| REL-53 | INSP-0204 rev 7 | Revision/data 120 kPa không đổi |
| REL-54 | Attachments trong filesystem | Checksums và DB references còn |
| REL-55 | Migration v3→v4 bị process kill | Recovery không corrupt DB |
| REL-56 | Room migration thiếu, destructive fallback bật | No-Go vì data loss |
| REL-57 | B save draft rồi process death | Local commit bền qua restart |
| REL-58 | B reconnect sau 30 ngày offline | Idempotent, không duplicate ops |
| REL-59 | Client update nhưng server 409 | Conflict workflow, không overwrite |
| REL-60 | Hướng dẫn user uninstall khi còn drafts | Runbook chặn, có đường recovery |

### 24.6. Auth, backend, UI và hiệu năng (REL-61 đến REL-72)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-61 | Android Keystore alias cũ mất khả năng đọc | Reauth, không xóa drafts |
| REL-62 | U7 logout, U8 login sau update | Late U7 callback không rò dữ liệu |
| REL-63 | App 1.8.0 gửi API v1 | Backend còn support theo window |
| REL-64 | VersionName `1.9.0` bị giả header | Server authZ vẫn đúng |
| REL-65 | Deep link login từ browser trên B | Callback đúng account, manifest/assetlinks |
| REL-66 | Android permission denied sau target bump | UI fallback, không crash |
| REL-67 | WorkManager defer lúc offline | Outbox bền, không hứa job chạy đúng phút |
| REL-68 | Camera SDK có native mismatch | Physical device check phát hiện |
| REL-69 | B load 800 thay A 1.000 nhưng nhanh hơn | Performance improvement bị loại vì thiếu data |
| REL-70 | Release R8 làm app crash | Signed release-like smoke test bắt được |
| REL-71 | Google Sign-In debug pass, Play fail | Đăng đúng Play app signing cert/provider |
| REL-72 | App B báo synced trước server acceptance | Guardrail phát hiện sai trạng thái |

### 24.7. Rollout, khôi phục và bàn giao (REL-73 đến REL-80)

| ID | Given–When | Điều kiện PASS |
| --- | --- | --- |
| REL-73 | Crash tăng sau rollout 10% | Pause đúng track/build và giữ monitor |
| REL-74 | Pause nhưng devices đã cài B vẫn crash | Status chỉ là mitigated, không Resolved |
| REL-75 | DB v4 không mở được bằng binary A | Có roll-forward/hotfix path |
| REL-76 | Hotfix code 1901 nhưng tester có 2100 | Kế hoạch code cao hơn cho cohort tester |
| REL-77 | User API 25 không nhận B | Support và backend old-client plan |
| REL-78 | Release metadata ghi pass khi device chưa test | Trạng thái NOT_RUN/BLOCKED giữ đúng |
| REL-79 | Bản B làm mất 200 pending hoặc rò U7→U8 | Hard No-Go dù signing/build pass |
| REL-80 | Handover release owner | Ledger, signer, tracks, tests, risks và ACK đầy đủ |

### 24.8. Một ca test hoàn chỉnh

~~~text
ID: REL-50 / InPlaceUpgrade_Play_A1800_to_B1900
Platform: Android physical lab device, OS/API and ABI recorded
From: 1.8.0, versionCode 1800, Play-distributed signing identity
To:   1.9.0, versionCode 1900, same Play app identity
App ID: com.example.fieldinspection
User fixture:
  U7; Room schema v3; 1000 records; 200 PENDING_SYNC;
  INSP-0204 revision=7; pressure=120 kPa
Given:
  Install A from approved Play test track with synthetic data.
  Make device offline. Snapshot/checksum dataset and artifact.
When:
  Install/update B through Play without uninstall or clearing data.
Then:
  Android accepts same package/signer-compatible update.
  Installed versionCode is 1900.
  App opens and Room v4 migration is correct.
  1000 records, 200 pending and attachments remain.
  Save/restart/reconnect work without duplicate writes.
Evidence:
  Build/cert/track/OS/fixture checks, logs redacted,
  data counts, server idempotency record.
Status:
  NOT_RUN until this scenario is actually executed.
~~~

### 24.9. Điểm quan trọng của ma trận

**80 ca** là cách phủ các ranh giới có thể gây lỗi, không phải 80 lần hệ thống đã PASS. Một release có 79 expected PASS trên giấy nhưng **REL-52** mất 200 pending không thể được duyệt. Chọn device/fixture phù hợp và giữ giới hạn rõ: script kiểm Gradle metadata không thay Play tester/physical device.

## 25. Những nhầm lẫn thường gặp khi phát hành bản Android mới

**“Đổi namespace là đổi tên app trên Play.”** Không. `namespace` phục vụ generated code, còn `applicationId` là identity cài đặt; nếu không explicit ID, refactor namespace có thể vô tình đổi ID.

**“Đổi tên lớp Activity là phải đổi applicationId.”** Không. Các tên class/package có thể refactor khi manifest và code được sửa tương ứng.

**“Có logo và tên Field Inspection giống nhau thì là cùng app.”** Không. ID/namespace/certificate/version phải kiểm trực tiếp.

**“App ID đổi rồi Play tự chuyển user data.”** Không. ID mới là một ứng dụng khác; app-private data không tự chuyển.

**“Nếu Android Studio build pass, package trên Play chắc đúng.”** Không. Có thể build nhầm flavor/variant hoặc CI override.

**“Source AndroidManifest luôn ghi đúng final package.”** Không. Gradle/manifest merger quyết định final manifest.

**“`com.example.fi` và `com.example.fi.dev` là cùng ứng dụng.”** Không. Android coi là hai package IDs khác.

**“Chỉ cần `applicationIdSuffix` để debug chạy, test update prod cũng đạt.”** Không. Suffix đổi identity, nên không kiểm in-place production.

**“`versionName=2.0` cao hơn `1.9` nên Play phát hành bản mới.”** Không. Version ordering dựa vào `versionCode`.

**“VersionCode bằng 1800 có thể nộp lại file khác vì code giống bản gốc.”** Play không cho reuse code đã dùng cho upload release khác; cấp code mới.

**“Android installer cho equal code thì Play cũng coi là update mới.”** Không. Play thường yêu cầu code **cao hơn** installed code và unique upload.

**“Có thể phát versionCode dưới 0 để test.”** Không. VersionCode là số nguyên dương theo app versioning.

**“Số versionCode có thể lớn vô hạn.”** Không. Có giới hạn Play, phải tránh overflow và vượt policy.

**“Dùng epoch milliseconds làm code cho tiện.”** Dễ vượt giới hạn Play, không phải versioning scheme phù hợp.

**“VersionCode nên gắn cứng với versionName, không thể khác.”** Hai trường phục vụ hai mục đích; cần ledger rõ.

**“Bản hotfix 1.8.1 code 1801 sẽ nâng được beta 2.0 code 2100.”** Không. Người đã cài code 2100 sẽ không được Play downgrade 1801.

**“Tester closed track chắc chắn nhận bản closed track.”** Không nếu production/open track có code cao hơn mà họ eligible.

**“Upload thành công nghĩa là bản mới đã có trên mọi máy.”** Không. Còn review, rollout, targeting, user eligibility và network conditions.

**“Chỉ cần kiểm app trong danh sách testing emails.”** Cần tester opt-in và đúng account trên thiết bị.

**“Bản đã publish ở Play thì mọi OS đều nhận.”** Không. `minSdk`, ABI, required features, thiết bị/vùng và device catalog hạn chế.

**“`compileSdk=35` nghĩa app minSdk=35.”** Không. Compile SDK khác runtime minimum.

**“`targetSdk=35` nghĩa app chỉ cài trên Android 35.”** Không. Target SDK là behavioral/app policy parameter; minSdk quyết định minimum.

**“Tăng minSdk chỉ ảnh hưởng developer.”** Nó có thể loại hàng nghìn thiết bị cũ khỏi khả năng cập nhật.

**“Cứ khai required camera để xin quyền chụp.”** Required feature có thể làm Play lọc devices không có camera; permission và hardware requirement khác nhau.

**“AAB build xanh nghĩa mọi ABI split đầy đủ.”** Không. Cần kiểm native libraries/delivery/device.

**“`bundletool validate` chứng minh Play app đã được cài và chạy.”** Không. Nó kiểm cấu trúc AAB, không thay device test.

**“Upload key và Play app signing key luôn giống nhau.”** Với Play App Signing thường là hai key riêng, certificate khác.

**“Local APK ký upload key luôn cài đè Play APK.”** Không khi signer P/U khác.

**“Cùng applicationId và code cao là đủ để update.”** Cần signing compatibility và OS/installer eligibility.

**“Chỉ cần tải APK rồi re-sign bằng key mới để sửa lỗi.”** Re-sign thay identity và có thể phá update.

**“Hai stores có cùng listing/name thì tự cập nhật qua nhau.”** Không. Phải kiểm app ID, cert, code, store eligibility và data.

**“Signature mismatch có thể chữa bằng clear data.”** Clear data không làm hai certificates giống nhau; chỉ gây mất app data.

**“Uninstall user app là test upgrade-in-place hợp lệ.”** Không. Nó biến thành fresh install, có thể xóa offline drafts.

**“App cài đè được nghĩa Room v3→v4 migration pass.”** Không. Android PackageManager không kiểm nội dung DB nghiệp vụ.

**“Fresh install v4 pass chứng minh dữ liệu v3 không mất.”** Không. Cần fixture được tạo bởi binary/schema cũ.

**“Fallback destructive migration là cách hợp lệ để fix production.”** Có thể xóa 200 pending chưa có trên server, là data-loss regression.

**“Nếu login bị mất sau update, cứ xóa local DB rồi đăng nhập lại.”** Token recovery và data retention khác nhau.

**“Chỉ cần data row count, không cần outbox.”** 1.000 phiếu có thể còn trong DB nhưng 200 pending bị xóa.

**“Đã lưu local nghĩa chắc server nhận rồi.”** Không. Offline-first có trạng thái local save và server sync riêng.

**“Backend v1 có thể xóa vì phiên bản 1.9.0 đã release.”** Client 1.8.0 còn offline/không eligible có thể cần endpoint cũ.

**“API server tự tin user có version 1900 nếu header nói 1900.”** Header có thể giả, authZ phải do server kiểm.

**“Callback U7 về muộn có thể ghi state U8 sau update.”** Sai về account isolation, là security issue.

**“WorkManager phải sync ngay sau khi user update.”** OS schedule phụ thuộc constraints và không hứa chạy chính xác.

**“Production 1900 chạy trên emulator nghĩa mọi OEM sẽ chạy.”** Native/permissions/OS/device behaviors cần physical tests.

**“VersionCode đúng thì Google Sign-In/Maps chắc chạy.”** Provider certificate mapping có thể sai giữa debug/upload/Play signer.

**“Rollout pause nghĩa 1900 đã bị gỡ khỏi tất cả máy.”** Không. Người đã cài vẫn chạy binary đó.

**“Git revert và publish code 1800 là rollback update của code 1900.”** Không. Bản hotfix cần code mới/forward-compatible data.

**“Một bản ROM API mới có thể chắc chắn downgrade DB cùng APK.”** Không; schema forward-only có thể không đọc được bằng app cũ.

**“Crash count 10 thấp hơn 95 nên bản canary 1900 tốt hơn.”** Không so raw counts khi cohort sizes khác nhau; phải so rates.

**“Không thấy telemetry tức không có user app cũ.”** Thiết bị offline có thể không báo cáo.

**“Play accepted là đủ điều kiện đánh release Verified.”** Còn actual install, upgrade-in-place, data, backend, permissions và monitoring.

**“Một bản 1.9.0 mang versionName đẹp là bằng chứng release artifact.”** Cần app ID/code/hash/signing/track.

**“Dùng dữ liệu user thật để test migration là mặc định chấp nhận.”** Không. Cần synthetic fixtures hoặc quy trình consent/access bảo mật được duyệt.

**“Mọi thử nghiệm trên giấy đều có thể ghi PASS.”** Expected chưa có Actual/Evidence thì trạng thái phải NOT_RUN.

### 25.1. Năm câu hỏi phải có câu trả lời

1. **Cùng ứng dụng?** Artifact final `applicationId` có đúng ID đã cài không?
2. **Bản mới?** `versionCode` có duy nhất, tăng và phù hợp mọi tracks/users liên quan không?
3. **Cài đè hợp lệ?** Signer/lineage, OS và distribution source có tương thích không?
4. **Dữ liệu an toàn?** Room, Keystore, 200 pending, U7/U8, backend version hỗ trợ không?
5. **Có bằng chứng?** Play track, installed device, actual app code, tests/monitoring và owners rõ chưa?

## 26. Checklist nghiệm thu trước khi phát hành Android 1.9.0

### 26.1. Application identity và variants

- [ ] Production `applicationId` đã ghi thành nguồn sự thật.
- [ ] `namespace` khác ID nếu có đã được review có chủ đích.
- [ ] Refactor Kotlin packages không làm đổi ID final.
- [ ] Merged manifest/AAB package đã inspect.
- [ ] `productionRelease` đúng variant, không debug/staging.
- [ ] Product flavors/suffixes không lẫn production.
- [ ] Test app ID khác production được chỉ rõ.
- [ ] Permissions/uses-feature đã so với bản cũ.

### 26.2. Version và ledger

- [ ] `versionCode` 1900 được cấp hợp lệ, chưa dùng.
- [ ] Code cao hơn bản user cần cập nhật và tracks liên quan.
- [ ] Không vượt giới hạn Play hiện hành.
- [ ] `versionName` 1.9.0 đúng release notes.
- [ ] Artifact version thực khớp release ledger.
- [ ] Code/commit/hash/variant/track có provenance.
- [ ] Hotfix strategy có đủ khoảng code.
- [ ] Không dùng versionName ordering.

### 26.3. Signing và distribution

- [ ] AAB upload được ký bằng Play upload credential đúng.
- [ ] Play app signing certificate được xác minh riêng.
- [ ] APK cài từ Play có signer compatible với A.
- [ ] Không kiểm Play update bằng APK ký upload key khác.
- [ ] Bundle validation và manifest inspection đạt.
- [ ] Source-to-artifact SHA-256 provenance rõ.
- [ ] External store/MDM signing constraints được review.
- [ ] App Links/OAuth/Google APIs dùng đúng installed fingerprint.
- [ ] Không có private key/password/token trong logs/artifacts.

### 26.4. Android OS và targeting

- [ ] `minSdk` của B được đối chiếu thiết bị đang dùng A.
- [ ] `targetSdk` behavior changes được test trên OS liên quan.
- [ ] `compileSdk` không bị nhầm với minimum.
- [ ] ABI/native `.so` đủ cho thiết bị mục tiêu.
- [ ] `uses-feature` required/optional có chủ đích.
- [ ] AAB splits/dynamic features dùng được.
- [ ] Tablet/low-memory/work profile có coverage nếu hỗ trợ.
- [ ] Play device catalog/region/track targeting phù hợp.
- [ ] Có support plan cho máy không thể cập nhật B.

### 26.5. Update-in-place và offline

- [ ] Bản A thực 1800 được cài trước.
- [ ] Không uninstall/clear data giữa A và B.
- [ ] B update thành công qua intended Play/MDM path.
- [ ] Room v3→v4 dùng explicit migration khi cần.
- [ ] Đủ 1.000 synthetic records của U7.
- [ ] Đủ 200 `PENDING_SYNC` khi còn offline.
- [ ] INSP-0204 revision=7, pressure=120 kPa đúng.
- [ ] Attachment checksums/references giữ nguyên.
- [ ] Local save bền qua process death/restart.
- [ ] Reconnect không duplicate server operations.
- [ ] U7/U8 data isolation và token recovery đúng.
- [ ] App cũ A vẫn dùng backend theo support policy.

### 26.6. Runtime UX, permission và performance

- [ ] Startup/scroll/form/navigation trên signed build PASS.
- [ ] Camera/location/notification denied/revoked flows PASS.
- [ ] WorkManager/outbox scheduling không bỏ pending.
- [ ] Deep link/login callback/App Links được kiểm.
- [ ] Memory/ANR/crash-free metrics theo cohort ổn.
- [ ] Startup/DB save performance không regress ngoài budget.
- [ ] Accessibility/tablet layout không bị phá.
- [ ] Có physical-device tests cho hardware-related risks.

### 26.7. Play và operations

- [ ] Candidate đã upload/publish vào đúng track.
- [ ] Test accounts đúng opt-in/library/region/track.
- [ ] Tester kiểm actual installed code chứ không chỉ email.
- [ ] Production rollout percentage và stop rules rõ.
- [ ] Release note/support script không hứa update cho thiết bị excluded.
- [ ] Có cơ chế pause/roll-forward hotfix.
- [ ] Backend/camera/auth owners sẵn sàng hỗ trợ.
- [ ] Người nhận bàn giao có evidence links và ACK.
- [ ] NOT_RUN/BLOCKED không được đổi thành PASS vô căn cứ.

### 26.8. Bản ghi ký duyệt

~~~text
Application ID:
VersionName / VersionCode:
Source revision / artifact hash:
Play track and rollout eligibility:
Upload cert / app-signing cert expectations:
Device/OS and distribution test coverage:
Fresh install result:
Upgrade in place A -> B result:
Data integrity / outbox result:
Auth, backend, permission and UX result:
Known excluded devices/cohorts:
Open blockers / accepted risks:
Release decision + owner + timestamp:
Next monitoring owner / support plan:
~~~

Chỉ đánh **READY FOR PRODUCTION** khi hard gates được xác minh hoặc có risk acceptance được duyệt cho những điểm không nguy hiểm; mất dữ liệu/khác signing/không đúng ID không phải điều có thể bỏ qua vì deadline.

## 27. Hai mươi bài tập thực hành độc lập

**Hướng dẫn:** Mỗi bài dưới đây là một tình huống **độc lập**. Không mặc định dữ liệu của bài trước có trong bài sau, trừ khi đề nêu. VersionCodes, số thiết bị, IDs và accounts là **synthetic**; policy Play/OS cần được kiểm lại tại thời điểm phát hành thực. Khi trả lời hãy phân biệt: **tình huống đã biết, giả thuyết cần chứng minh, hành động an toàn, bằng chứng nghiệm thu và điểm dừng khi rủi ro dữ liệu/bảo mật cao**.

### Bài tập 1 — Phân biệt ba loại package

Một dự án Android có:

~~~text
Kotlin source package = com.example.fi.feature.home
Gradle namespace      = com.example.fi
Gradle applicationId  = com.example.fieldinspection
App display label     = "Field Inspection Pro"
~~~

Team nói: “Đổi package Kotlin sang `com.example.fi.v2` thì Google Play coi đây là app mới, nên phải sửa luôn applicationId.” Hãy đánh giá, giải thích ID nào là identity của app, và nêu **hai cách kiểm artifact** để bảo đảm không thay ID sản phẩm.

### Bài tập 2 — Refactor namespace khi applicationId không explicit

Một app cũ đã publish với app ID `com.example.fieldinspection` nhưng `build.gradle.kts` không đặt `applicationId` riêng; trước đây namespace trùng ID. Developer refactor `namespace="com.example.fi2"`. Hãy dự đoán rủi ro, cách sửa đúng và vì sao chỉ nhìn source `AndroidManifest.xml` chưa đủ.

### Bài tập 3 — VersionName không quyết định thứ tự

Ba artifacts với cùng app ID và signer:

~~~text
A: versionName=1.9.0, versionCode=1900 (installed)
B: versionName=2.0.0, versionCode=1850
C: versionName=1.9.1, versionCode=1901
~~~

Theo nguyên tắc Play update, B hoặc C có thể là bản mới hơn A? Vì sao tên `2.0.0` không tự khiến B mới hơn? Với C, còn những điều kiện nào phải kiểm?

### Bài tập 4 — Equal versionCode và Play

App A code 1800 đã upload/publish. Một developer sửa lỗi crash, giữ code 1800 và versionName `1.8.0-hotfix`. Trên lab APK cùng signer có thể được cài lại trong điều kiện cho phép, nên người đó đề nghị upload lên Play. Hãy phân biệt **Android installer** với **Play release policy**, đề xuất cách làm đúng và artifact evidence cần lưu.

### Bài tập 5 — VersionCode ledger bị xung đột

Ngày thử nghiệm, Closed testing đã nộp code 2050. Production đang ở 1800. Nhóm tạo hotfix production code 1901 cho toàn bộ người dùng, kể cả testers đang chạy 2050. Hãy chứng minh nhóm nào không nhận hotfix như update bình thường, đề xuất kế hoạch code/track và cách kiểm device thật.

### Bài tập 6 — Tính toán công thức versionCode

Một scheme giả định:

\[
\text{code}=M\times1{,}000{,}000+m\times10{,}000+p\times100+v
\]

với `M=2`, `m=5`, `p=12`, `v=3`. Tính code. Sau đó cho biết tại sao scheme này có nguy cơ collision nếu `p` hoặc `v` vượt khoảng được dự kiến; những bất biến nào CI phải kiểm? Đề chỉ dùng arithmetic, không áp nó làm scheme production.

### Bài tập 7 — Testers thấy bản production

Google Play production có code 1905, closed testing có code 1900. Tester đã opt-in closed track và thiết bị đủ điều kiện cả hai. Vì sao tester thấy 1905? Hãy đề xuất ba việc kiểm trong Play Console và test account trước khi gán là lỗi phát hành.

### Bài tập 8 — Không thấy update vì minSdk

Người dùng chạy Android API 25 với app A minSdk 23/code 1800. Candidate B minSdk 26/code 1900, cùng signer và ID. Người dùng báo Play không có bản mới. Xác định nguyên nhân chính và cách support/engineering xử lý. Có nên tăng versionCode lên 9999 để “ép” máy API 25 nhận bản B không?

### Bài tập 9 — Tablet bị lọc bởi feature

Một tablet doanh nghiệp chạy Android API 33, thiếu camera, dùng Field Inspection để nhập số liệu thủ công. Bản B thêm Android camera SDK, merged manifest khai `android.hardware.camera required=true`. Sau upload, tablet không thấy B. Phân tích targeting/manifest merger, lựa chọn sửa nếu camera chỉ là tính năng phụ, và hai tests chứng minh cách sửa.

### Bài tập 10 — Play signer khác local upload signer

App 1.8.0 Play-installed signer P, app 1.9.0 local APK signer U (Play upload key), `P ≠ U`. QA dùng `adb install -r` thấy signature incompatibility và kết luận “Play release 1.9.0 không thể cập nhật cho ai”. Nêu vì sao kết luận thiếu căn cứ, đường test đúng và hành động không được làm trên máy có 200 pending.

### Bài tập 11 — Cross-store update không chắc an toàn

Field Inspection 1.8.0 được cài bằng MDM, signer M. Candidate 1.9.0 từ Google Play signer P khác M, cùng app ID và code tăng. U7 có 200 bản nháp chưa sync vì nhiều tuần offline. Hãy viết decision tree cho việc chuyển kênh: kiểm gì về certificates, Play ownership/track, data recovery và những đường tuyệt đối không thử trên máy khách?

### Bài tập 12 — Upgrade-in-place Room v3→v4

App A 1.8.0 có DB v3 với 1.000 bản ghi U7, 200 `PENDING_SYNC` và INSP-0204 revision 7/120 kPa. App B 1.9.0 có schema v4, fresh install PASS. Developer đề xuất `fallbackToDestructiveMigration` để fix startup error. Thiết kế test sequence chính xác và giải thích vì sao phương án đề xuất có thể là hard No-Go.

### Bài tập 13 — Cài xong nhưng login loop

App B 1.9.0 có đúng app ID/signer/code và cập nhật được từ A. Nhưng user U7 liên tục bị logout sau update; local drafts có thể chưa sync. Đề xuất chẩn đoán Keystore/session/token refresh/backend và cách bảo toàn local data khi cần re-authentication. Có được coi lỗi này là versionCode problem không?

### Bài tập 14 — Offline sync và API backend v2

App 1.8.0 offline 30 ngày lưu 50 commands theo API v1, trong khi backend đã deploy v2 không còn chấp nhận field `baseRevision` từ v1. Người dùng reconnect và 400. Thiết kế expand–migrate–contract, cách quản lý idempotency và điều kiện ngừng hỗ trợ app cũ khi một nhóm thiết bị không thể nâng B vì minSdk.

### Bài tập 15 — CI kiểm artifact

Source `build.gradle.kts` khai `versionCode=1900` và `applicationId=com.example.fieldinspection`, nhưng CI build nhầm `developmentRelease` có suffix `.dev`. Viết một pipeline **ít nhất 8 gates** phát hiện nhầm ngay trước Play upload; phân biệt source config, actual AAB metadata, signing và track eligibility.

### Bài tập 16 — Ảnh hưởng của update đến permission

Bản A target SDK cũ cho phép user thao tác camera/location. B tăng target SDK nhưng vẫn minSdk=26 và app ID/code/signer đúng; sau update permissions denied/revoked hoặc foreground service fail ở OS mới. Nêu tại sao installer success không đủ, ma trận test cần gì, và fallback hợp pháp/không làm mất draft.

### Bài tập 17 — Phân biệt ba lỗi

Ba người gửi tickets:

~~~text
U1: "App not installed" when manually installing local APK B.
U2: Play shows only A, device Android API 25, B minSdk=26.
U3: Play updated to B and versionCode=1900, app crashes opening DB.
~~~

Hãy phân nhánh **signer/package/version/install**, **device targeting**, **runtime migration** và đề xuất một bước read-only đầu tiên/điều tuyệt đối không làm cho từng user.

### Bài tập 18 — VersionCode và canary metrics

Synthetic observation:

~~~text
A / code 1800: 9,500 active devices; 95 with ANR.
B / code 1900:   500 active devices; 10 with ANR.
~~~

Tính tỷ lệ ANR mỗi bản và risk ratio B/A. Vì sao chỉ so 10 với 95 sai? Chỉ ra ít nhất hai confounders/nhóm kiểm trước khi mở rollout từ 5% lên 100%.

### Bài tập 19 — Dừng rollout và roll-forward

App B code 1900 đã đến 10% users, Room đã nâng schema v3→v4. B crash trên một nhóm thiết bị. Release owner pause và nói “mọi máy tự quay về code 1800”. Hãy chỉ ra hai nhầm lẫn, viết mitigation/roll-forward plan và điều kiện test để phát hotfix C=1901; nếu beta testers đã chạy code 2100 thì điều gì đổi trong kế hoạch?

### Bài tập 20 — Thiết kế bộ nghiệm thu hoàn chỉnh

Lập tối thiểu **14 Given–When–Then tests** cho Field Inspection 1.8.0→1.9.0, bao phủ:

- Production `applicationId`, Gradle `namespace`, flavors và merged manifest.
- `versionCode` ledger, tên hiển thị và tester track với code cao nhất.
- Signed AAB/Play app signing và cross-store signer.
- MinSdk/ABI/uses-feature/device targeting.
- Play user eligibility và staged rollout.
- Room v3→v4, 1.000 records/200 pending, attachments.
- Auth/Keystore, U7/U8 isolation, backend v1/v2.
- Permission/background/camera/UX/performance.
- No-Go, roll-forward và support/handover.

Mỗi test phải có **app build/artifact hash, OS/device/source track, synthetic fixture, preconditions, steps, expected, actual evidence, owner và status**. Bắt buộc có một negative signer mismatch, một test API 26, một test Play-distributed upgrade-in-place, một data-loss hard No-Go và một test backend vẫn tiếp nhận app cũ. **Không chạy thì ghi NOT_RUN.**

## 28. Gợi ý đáp án và tự đối chiếu

<details>
<summary>Xem đáp án tham khảo của 20 bài tập độc lập</summary>

**Bài 1 — Danh tính app.** `applicationId=com.example.fieldinspection` xác định ứng dụng trên Android/Play. Kotlin package `com.example.fi.feature.home` có thể đổi khi refactor mà không đổi ID; `namespace=com.example.fi` điều khiển generated code; app label chỉ hiển thị. Kiểm `aapt dump badging app-release.apk` và `apkanalyzer manifest application-id app-release.apk` (hoặc `bundletool dump manifest` cho AAB), so với bản A. Không thay ID production chỉ vì đổi Kotlin source package.

**Bài 2 — Refactor không explicit ID.** Nếu applicationId bị suy ra từ namespace, đổi namespace thành `com.example.fi2` có thể đổi final app ID, Play coi B như app khác. Khắc phục: đặt `applicationId="com.example.fieldinspection"` explicit trong `defaultConfig`, giữ namespace mới nếu code import/R/manifest đã phù hợp, build/inspect final artifact và test update A→B. Source manifest chưa phản ánh Gradle/manifest merger/variant overrides.

**Bài 3 — Số quyết định thứ tự.** B có code 1850 thấp hơn A 1900, không là bản update Play dù tên `2.0.0` cao hơn. C code 1901 là mới hơn A về số, nhưng cần signer compatible, cùng app ID, unique code chưa upload, đủ OS/device/track/Play library và migration/runtime tests. Cũng cần kiểm artifacts/variant thực chứ không chỉ Gradle strings.

**Bài 4 — Equal code khác Play.** Android platform có trường hợp chấp nhận cài APK cùng code bằng installer khi cùng ID/signer/đúng policy; Google Play yêu cầu bản update mới có code cao hơn bản đang cài và không cho upload artifact khác dùng lại code đã dùng. Cần cấp `versionCode=1801` (nếu hợp ledger/không đụng tracks), build/ký lại AAB, verify package/cert/version, upload track kiểm và update-in-place. Không dùng test `adb install -r` để chứng minh Play accept.

**Bài 5 — Tester bị kẹt.** User đã có code 2050 không nhận hotfix code 1901 như update Play thông thường. Prod 1800 có thể nhận 1901 nếu eligibility/other gates đúng. Lựa chọn: phát hotfix code >2050 cho nhóm tester qua eligible track, hoặc một release mới bao trùm cả cohorts có code đủ lớn và test data. Cập nhật code ledger, kiểm installed code trên tester device và track selection trước khi hứa “mọi users”.

**Bài 6 — Tính code.** `2×1.000.000 + 5×10.000 + 12×100 + 3 = 2.051.203`. Nếu `v≥100`, chữ số variant tràn vùng patch, hoặc `p≥100` tràn vùng minor, hai bộ tham số khác nhau có thể cho cùng code. Cần constraints, uniqueness, monotonicity với user cohorts, upper bound Play, không tái dùng code và release-ledger provenance. Con số tính ra không tự là code hợp lệ cho app thật nếu đã bị sử dụng.

**Bài 7 — Tester thấy production.** User eligible production và closed; Play phân phối bản tương thích có versionCode cao nhất, tức 1905 nếu đáp các conditions còn lại. Kiểm Play track actual published codes, closed eligibility/opt-in của test account và Play account trên thiết bị, OS/targeting/rollout availability. Không đánh lỗi signing khi bản 1905 được cài đúng theo rule.

**Bài 8 — MinSdk.** Android API 25 thấp hơn minSdk=26 của B, nên B không phù hợp. Tăng code lên 9999 không làm OS hỗ trợ API mới; developer phải phân tích liệu có giữ minSdk thấp bằng fallback, hay nâng minimum có phê duyệt và tiếp tục hỗ trợ A/backend cho API 25, giúp user sync/export data trước khi kết thúc support. Kiểm Play device catalog và actual A/B metadata.

**Bài 9 — Required feature.** Merged manifest có camera `required=true` khiến thiết bị không có camera bị Play lọc. Nếu camera không phải nghiệp vụ bắt buộc, sửa manifest feature declaration thành optional, đảm bảo runtime kiểm `hasSystemFeature`/fallback nhập thủ công và không gọi Camera API khi thiếu. Test 1: final AAB manifest/device catalog không còn loại tablet mục tiêu. Test 2: Play-distributed B cài/hoạt động trên tablet physical không camera, form data vẫn dùng được; thêm camera device test.

**Bài 10 — Upload signer vs Play signer.** Local APK ký U không giống APK Play-installed ký P, nên signature incompatibility khi test bằng `adb install -r` không chứng minh bản B **qua Play** sẽ bị từ chối. QA cần upload AAB ký U lên Play test track, nhận APK phân phối ký bằng P/rotation path và cài đè A từ Play, kiểm user/data. Không uninstall/clear storage của U7 với 200 pending để làm test “xanh”.

**Bài 11 — MDM → Play.** Kiểm cùng applicationId, signer M/P và supported signing lineage theo OS; nếu M khác P không có compatibility, update in-place có thể fail. Play còn account library/track/region/targeting conditions. Nhóm cần quyết định giữ user trong MDM với signer M, hoặc lập data-preserving migration/export/sync được kiểm, không tự buộc chuyển kênh bằng uninstall. Với 200 pending chưa lên server, **uninstall/clear app storage là nguy hiểm** và phải chặn.

**Bài 12 — Migration.** Cài A từ kênh dự định, seed DB v3 bằng **chính code/schema của A**, 1.000 rows/200 pending/INSP-0204, offline và ghi checksums. Cài đè B không xóa data, mở DB, verify v4 migration/row counts/outbox IDs/attachments, save/restart rồi reconnect/idempotency. `fallbackToDestructiveMigration` khi thiếu migration có thể xóa DB chứa 200 pending chưa tồn tại trên server; đó là hard data-loss No-Go. Fix explicit `Migration(3,4)` tương thích Room version/schema thật, không “fresh install PASS” thay upgrade.

**Bài 13 — Auth sau update.** Chữ ký/ID/code đúng chỉ chứng minh installer gate. Kiểm Android Keystore alias/backup, encrypted preferences, refresh token rotation/401, redirect callback, current account generation, backend availability và Google provider fingerprint nếu có. Có thể yêu cầu reauth khi credential invalidated, **nhưng giữ Room drafts/outbox**. Không phải lỗi versionCode đơn thuần khi app đã installed đúng code và runtime login loop.

**Bài 14 — API compatibility.** Backend phải expand để chấp nhận request v1 hợp lệ có `baseRevision` hoặc hỗ trợ versioned endpoint, đồng thời hỗ trợ v2; giữ idempotency operation IDs và conflict handling. Theo dõi adoption + 30-day offline/unsupported OS cohorts trước khi contract bỏ v1. Khi thiết bị không thể nâng B do minSdk, phải có support/reauth/export/sync plan, không loại 50 pending commands vì “version cũ”.

**Bài 15 — Pipeline gates.** Gợi ý: (1) protected branch/tag & approval, (2) kiểm version ledger không duplicate, (3) build `productionRelease`, (4) extract final AAB package ID bằng bundletool, (5) compare code/name/minSdk, (6) verify upload signing certificate và không để secrets lộ, (7) hash AAB và commit provenance, (8) scan manifest for required features/permissions, (9) upload đúng Play track, (10) check Play acceptance/eligibility, (11) install actual Play candidate over A on device, (12) verify data/auth/backend. Nhầm `.dev` fail ngay gate 4, không đến Play upload.

**Bài 16 — Runtime behavior.** `targetSdk` khác minSdk; update qua PackageManager có thể thành công nhưng camera/location permission prompts, notification policy, foreground service starts hoặc edge-to-edge thay. Test granted/denied/revoked trên OS API 26 và OS mới, foreground/background/process death, native hardware nếu dùng. Fallback hợp pháp: xử lý denied state, user-initiated action, WorkManager/foreground-service theo policy, giữ draft; không bật rộng mọi permission và không xóa data.

**Bài 17 — Ba branches.** U1: read-only installed/candidate package/code/signers/installer error, nghi signer/version; **không** uninstall. U2: read OS API và `minSdk` B từ artifact/Play targeting; API 25 excluded, hỗ trợ bản cũ hoặc nâng OS/máy; **không** ép cài incompatible APK. U3: candidate đã installed code 1900, nghi DB migration/schema/runtime; kiểm sanitized crash stack và legacy v3 fixture; **không** clear storage/destructive migrate trước khi hiểu 200 pending.

**Bài 18 — Canary ANR.** A `95/9500×100=1,00%`; B `10/500×100=2,00%`. Risk ratio `2,0×` trong fixture, dù raw 10 < 95. Xem OS/API, hardware/memory, app usage intensity, telemetry sampling, install path, feature flags, network/cohort composition và statistical uncertainty. Có thể pause theo stop rules, không mở 100% chỉ vì raw count thấp.

**Bài 19 — Pause và rollback.** Nhầm thứ nhất: pause chỉ ngăn thêm updates, người đã cài B vẫn chạy 1900. Nhầm thứ hai: dữ liệu đã schema v4 không tự trở lại v3 khi đổi binary. Mitigate bằng feature flag nếu startup có thể nhận, hoặc roll-forward hotfix C=1901 có Room v4 compatibility; test 1800→C và 1900→C, giữ 1.000/200 và signed identity. Nếu beta testers đã cài 2100, C=1901 không nâng được họ; cần candidate code >2100 phù hợp ledger/track, test thêm 2100→hotfix.

**Bài 20 — Bộ test đáp ứng.** Một bộ 16 ca khả thi: (1) production ID, (2) namespace refactor stable ID, (3) flavor negative wrong ID, (4) unique/increasing code and ledger, (5) versionName/code misordering, (6) tester highest eligible track, (7) Play AAB/upload cert vs installed app signer, (8) negative signature mismatch, (9) API 26 physical update, (10) tablet/no-camera device targeting, (11) MDM→Play cross-store decision, (12) Room v3→v4 1.000/200 update, (13) attachments+process death/reconnect/idempotency, (14) Keystore U7→U8 and backend v1/v2, (15) permissions/camera/WorkManager and UX, (16) staged rollout pause/hotfix/handover. Mỗi ca có build/hash/OS/track/actual observations. Nếu chưa chạy, status **NOT_RUN**, và data loss/signature mismatch/tenant leak là **No-Go**.

</details>

## 29. Nguồn chính thức cần kiểm khi chuẩn bị release Android

Các nguồn dưới đây hỗ trợ **xác minh application ID, versionCode, Google Play tracks và update compatibility** khi đưa bài học vào quy trình thật. Toolchain, Play Console UI, versionCode limits và targeting policies có thể thay đổi. Release owner phải kiểm tài liệu theo **app/version, ngày phát hành, tổ chức và đường phân phối thực tế**, không coi các ví dụ `1800→1900` là trạng thái đã được kiểm của Play.

### 29.1. Android Developers: app ID và version

1. **Configure the app module:** https://developer.android.com/build/configure-app-module
2. **Configure build variants:** https://developer.android.com/build/build-variants
3. **Version your app:** https://developer.android.com/studio/publish/versioning
4. **Build from the command line:** https://developer.android.com/build/building-cmdline
5. **Manifest merger:** https://developer.android.com/build/manage-manifests
6. **Prepare for release:** https://developer.android.com/studio/publish/preparing

Các trang này làm rõ: `applicationId` là danh tính trên Play/thiết bị, `namespace` dành cho generated code, final manifest được tạo khi build, còn `versionCode` xác định thứ tự phát hành. `versionName` là chuỗi hiển thị, không dùng để so bản cao/thấp.

### 29.2. Android và Google Play: cách app update hoạt động

1. **How app updates work:** https://developer.android.com/google/play/app-updates
2. **Sign your app / Play App Signing:** https://developer.android.com/studio/publish/app-signing
3. **Android App Bundle overview:** https://developer.android.com/guide/app-bundle
4. **bundletool:** https://developer.android.com/tools/bundletool
5. **APK signing via apksigner:** https://developer.android.com/tools/apksigner

Đặc biệt đọc **How app updates work** để phân biệt Android installer conditions (cùng ID, signer/lineage và code compatible) với điều kiện Google Play: app trong library/eligible, targeting và bản available có versionCode mới hơn. Không rút gọn thành “code lớn hơn là tự update”.

### 29.3. Play Console: phân phối và testing tracks

1. **Create and set up your app:** https://support.google.com/googleplay/android-developer/answer/9859152
2. **Prepare and roll out a release:** https://support.google.com/googleplay/android-developer/answer/9859348
3. **Set up an open, closed, or internal test:** https://support.google.com/googleplay/android-developer/answer/9845334
4. **Target API level requirements:** https://developer.android.com/google/play/requirements/target-sdk
5. **App compatibility overview:** https://developer.android.com/guide/app-compatibility

Theo tài liệu Play được đối chiếu trong lần biên soạn, versionCode upload tối đa **2.100.000.000** và phải tăng/không tái dùng code đã upload; testers eligible nhiều tracks có thể nhận code cao nhất tương thích. **Hãy kiểm lại chính sách khi dùng** vì chúng là quy định từ Google Play, không phải giá trị cố định tự suy ra từ Kotlin.

### 29.4. Android runtime và dữ liệu

1. **Room database migrations:** https://developer.android.com/training/data-storage/room/migrating-db-versions
2. **WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
3. **Android Keystore:** https://developer.android.com/privacy-and-security/keystore
4. **Android backup and restore:** https://developer.android.com/identity/data/autobackup
5. **Android platform versions / behavior changes:** https://developer.android.com/about/versions
6. **Android vitals:** https://developer.android.com/topic/performance/vitals

Các tài liệu này cần được review riêng khi tăng target/minSdk hoặc schema. **Ký, cài và versionCode đúng** không tự đảm bảo Room migration, token recovery, pending outbox hay nền/lifecycle sẽ tiếp tục hoạt động.

### 29.5. Mẫu bảng xác nhận phiên bản và nguồn

~~~text
Check: production applicationId remains stable
Evidence: final AAB manifest + installed Play app package
Source: official configure-app-module guide
Checked at: YYYY-MM-DD, by named owner

Check: versionCode is unique, within Play limit and higher
Evidence: release ledger + Play tracks + exact bundle code
Source: official versioning / Play Console guidance
Checked at: YYYY-MM-DD, by named owner

Check: signer and update compatibility are correct
Evidence: Play app signing cert + actual A->B installed update
Source: official app-signing / app-updates docs
Checked at: YYYY-MM-DD, by named owner

Check: existing local drafts and outbox survive
Evidence: A(v3)->B(v4) fixture with 1000 rows/200 pending
Source: Room migration and app-specific test contract
Checked at: YYYY-MM-DD, by named QA/Data owner

Status: NOT_RUN until real evidence exists.
~~~

### 29.6. Điều không thể kiểm chỉ bằng bài học

Bài Markdown này **không kết nối tài khoản Play Console**, không truy cập release ledger thực của doanh nghiệp, không chạy Gradle hay thiết bị, không tải app người dùng và không kiểm migration trên production DB. Tất cả mã `REL-01..REL-80` là **đặc tả kiểm thử**, không phải kết quả. Khi áp dụng, mỗi owner phải điền actual artifact, OS, signatures và test report thật.

## 30. Tổng kết

**Kiểm tra application ID, version và khả năng nâng cấp là ba việc liên quan nhưng không thay thế nhau.** `applicationId` quyết định **đây là ứng dụng nào** trên Android/Google Play; `namespace`/Kotlin packages có thể thay đổi độc lập nếu app ID được khai báo và giữ nguyên. `versionCode` quyết định **thứ tự bản**, còn `versionName` là chuỗi hiển thị. Với Google Play, cần code mới chưa từng sử dụng và **cao hơn bản installed/eligible** theo release policy, không chỉ có tên phiên bản lớn hơn.

Để update được, bản mới còn phải có **signing identity compatible**, đúng kênh/Play track, user library/opt-in và targeting phù hợp với OS, ABI, thiết bị và feature requirements. Play App Signing có **upload key** và **app signing key** riêng; một APK local ký bằng upload key không nhất thiết cập nhật được Play-installed APK. Bản được upload và bản được cài là hai mốc phải kiểm riêng bằng **certificate/metadata/artifact evidence**.

Khả năng **cài đè không đồng nghĩa nâng cấp an toàn**. Với Field Inspection, phép thử quan trọng là **từ bản đã phát hành 1.8.0/code 1800 nâng trực tiếp lên 1.9.0/code 1900**, không uninstall, giữ đủ **1.000 phiếu, 200 thao tác pending, INSP-0204 revision 7 và dữ liệu đính kèm**. Còn phải kiểm Room migration, Keystore/session, permissions, WorkManager, backend old-client support, U7/U8 isolation và idempotency khi kết nối lại.

Một bản phát hành tốt dùng **versionCode ledger, CI kiểm final artifact, Play internal/closed testing, ma trận device/OS, release gates, canary monitoring và handover rõ owner**. Nếu bản mới lỗi, **pause rollout không hạ binary đã cài**, và rollback source không hạ schema DB hay làm mã phiên bản đã sử dụng trở nên hợp lệ; thường cần hotfix **roll-forward** có code mới đủ lớn cho các cohorts, cùng chiến lược tương thích dữ liệu.

Nguyên tắc cần nhớ: **đúng application ID, code tăng và duy nhất, signer tương thích, thiết bị thực sự eligible, nâng đè giữ dữ liệu, kiểm kết quả đã cài trên thiết bị và tiếp tục quan sát sau rollout.** Đây là điều kiện để bản cập nhật Android phục vụ người đang dùng ứng dụng thay vì vô tình biến họ thành người cài mới hoặc làm mất công việc chưa đồng bộ.
