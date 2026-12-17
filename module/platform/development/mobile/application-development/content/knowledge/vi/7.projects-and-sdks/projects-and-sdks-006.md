# Tổ chức dependency bằng công cụ phù hợp từng nền tảng

## 1. Vì sao quản lý dependency là quyết định kỹ thuật quan trọng?

Một ứng dụng di động hiếm khi chỉ gồm mã do nhóm tự viết. Dự án có thể cần thư viện xử lý mạng, cơ sở dữ liệu ngoại tuyến, SDK đăng nhập, camera/Bluetooth, lập lịch tác vụ nền, công cụ tạo mã, framework kiểm thử và các module nội bộ. Để phát triển, kiểm thử và phát hành ổn định trên **Android và iOS**, những thành phần đó phải được **khai báo, phân loại, kiểm soát phiên bản và kiểm chứng tương thích**.

**Dependency (phụ thuộc)** là thành phần mà một thành phần khác cần để biên dịch, chạy hoặc kiểm thử. **Quản lý dependency** không chỉ là thêm thư viện cho build thành công; nó còn xác định mã nào được phép gọi mã nào, ai chịu trách nhiệm nâng cấp, những SDK nào truy cập quyền nhạy cảm và làm sao tạo lại một bản build từ cùng trạng thái nguồn.

Ví dụ xuyên suốt bài: ứng dụng **Ghi chú ngoại tuyến** có thể:

- Lưu ghi chú và ảnh đính kèm trên thiết bị khi mất mạng.
- Đồng bộ ghi chú lên API khi kết nối trở lại.
- Xin quyền phù hợp khi chọn hoặc chụp ảnh.
- Cho phép một số tác vụ được hệ điều hành thực hiện trong nền.
- Phát hành bản Android và iOS có khả năng tái tạo trên CI.

Nếu đưa mọi SDK vào cùng một module hoặc dùng phiên bản phụ thuộc không kiểm soát, chỉ một lần nâng thư viện mạng có thể kéo theo thay đổi SDK gốc, quyền truy cập hoặc chuỗi build. Bài học này chỉ ra cách tổ chức những phụ thuộc đó cho từng nền tảng.

### Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt thư viện, SDK, công cụ build, module nội bộ, dependency trực tiếp và dependency bắc cầu.
2. Tổ chức module và dependency trên Android bằng **Gradle**, trên iOS bằng **Swift Package Manager (SPM)** hoặc công cụ phù hợp với dự án.
3. Nhận biết các lớp dependency trong Flutter và React Native: package ngôn ngữ, plugin native và package manager của hệ điều hành.
4. Chọn chính sách khai báo phiên bản, lưu lockfile, cập nhật và kiểm tra lỗ hổng phù hợp.
5. Đánh giá tác động dependency tới vòng đời ứng dụng, quyền, dữ liệu ngoại tuyến, tác vụ nền và quy trình phát hành.

## 2. Bốn nhóm phụ thuộc cần phân biệt

| Nhóm | Mục đích | Ví dụ | Sai lầm dễ gặp |
|---|---|---|---|
| **Module nội bộ** | Chia trách nhiệm và tái sử dụng mã trong cùng dự án. | `:feature:notes`, `:core:domain`, `:data:notes`; Swift package nội bộ. | Cho module dữ liệu import ngược lớp màn hình. |
| **Thư viện/SDK chạy trong ứng dụng** | Cung cấp chức năng cho app đã phát hành. | HTTP client, database, SDK camera, login, analytics. | Không kiểm tra quyền, dữ liệu thu thập, license hoặc phiên bản OS hỗ trợ. |
| **Công cụ lúc build** | Biên dịch, tạo mã, kiểm tra hoặc ký ứng dụng. | Android Gradle Plugin, Kotlin plugin, KSP, Swift compiler, linter. | Nhầm phụ thuộc build với thư viện cần đóng vào app; cập nhật mà không xem tương thích. |
| **Phụ thuộc dùng trong test** | Kiểm thử đơn vị, tích hợp, UI. | JUnit, XCTest, thư viện fake/mock, công cụ emulator. | Đưa thư viện chỉ dùng khi test vào bản release. |

Hai cách phân loại khác cũng quan trọng:

- **Trực tiếp (direct):** dự án chủ động khai báo dependency, ví dụ app cần thư viện A.
- **Bắc cầu (transitive):** A cần thêm B và C nên B/C cũng tham gia cây dependency. Dự án không trực tiếp chọn chúng nhưng vẫn chịu tác động khi có lỗ hổng, trùng phiên bản hoặc xung đột.

**Phụ thuộc tại thời điểm build** khác **phụ thuộc lúc chạy**. Một bộ tạo mã chỉ cần chạy trên máy build, còn thư viện HTTP có thể được đóng vào gói ứng dụng. Với SDK native, còn có các tài nguyên đi kèm như framework động, tệp privacy manifest, asset hoặc cấu hình quyền cần xử lý đúng.

**Dependency injection (DI)** không phải package manager. Gradle/SPM quyết định mã nào được tải, liên kết và biên dịch; DI quyết định *instance nào* được cấp cho một lớp khi ứng dụng chạy. Có thể quản lý dependency chuẩn nhưng thiết kế DI kém, hoặc ngược lại.

## 3. Một đồ thị phụ thuộc có hướng và trách nhiệm rõ

Giả sử ứng dụng có UI màn hình ghi chú, use case nghiệp vụ, nguồn dữ liệu và adapter SDK. Một hướng phụ thuộc mã nguồn có thể là:

~~~mermaid
flowchart TD
    App[App / Composition root] --> UI[Feature: Notes UI]
    App --> Data[Data: Notes implementation]
    App --> Sync[Background sync adapter]
    UI --> Domain[Core: Domain + contracts]
    Data --> Domain
    Sync --> Domain
    Data --> Storage[Database / HTTP SDK]
    Sync --> OS[OS background API]
~~~

Trong sơ đồ, **mũi tên A → B nghĩa là mã trong A phụ thuộc vào mã/contract của B**, không nhất thiết chỉ ra chiều dữ liệu runtime. Tầng nghiệp vụ không cần import Android Activity, iOS UIViewController, SQLite hay implementation HTTP cụ thể. Tầng app/composition root được phép biết cả interface và implementation để nối chúng.

Một nguyên tắc quan trọng: **tránh vòng phụ thuộc ở cấp module**. Ví dụ `feature-notes → data-notes → feature-notes` khiến hai module phụ thuộc qua lại. Nếu repository phải báo kết quả cho UI, hãy trả giá trị hoặc công bố dòng dữ liệu qua hợp đồng, không import class màn hình.

### Quy tắc tổ chức có thể áp dụng

1. **Bắt đầu từ tính năng và trách nhiệm**, không tạo hàng chục module chỉ vì có thể.
2. **Tách phụ thuộc theo phạm vi sử dụng:** thư viện xử lý ảnh chỉ ở feature/adapter xử lý ảnh, không kéo vào mọi module.
3. **Đặt interface ở phía có nhu cầu sử dụng:** use case định nghĩa hợp đồng repository, data triển khai hợp đồng.
4. **Tránh chuyển kiểu SDK xuyên tầng:** domain trả `Note` thay vì trả trực tiếp DAO entity hoặc HTTP response.
5. **Ghi nhận đường biên native:** SDK camera/Bluetooth, quyền hoặc lập lịch nền được bọc ở adapter có thể kiểm thử.
6. **Theo dõi đồ thị thực tế:** package manager có thể hiển thị dependency bắc cầu khác đồ thị dự định ban đầu.

Không phải lúc nào cũng cần tách module vật lý: dự án nhỏ có thể áp dụng các ranh giới bằng package và interface trước, rồi tách module khi khả năng kiểm thử, thời gian build hoặc khả năng sở hữu mã chứng minh được lợi ích.

## 4. Android: dùng Gradle đúng vai trò

**Gradle** cùng Android Gradle Plugin quản lý việc xây dựng Android app, chọn biến thể build, khai báo dependency và thực thi task. Dự án Android hiện đại thường dùng file Kotlin DSL như `settings.gradle.kts` và `build.gradle.kts`.

### 4.1. Phân biệt các file

| File/thành phần | Vai trò |
|---|---|
| `settings.gradle.kts` | Khai báo project/module tham gia build, repository cho plugin và dependency, chính sách repository. |
| `build.gradle.kts` ở root | Khai báo hoặc cấu hình dùng chung ở phạm vi build theo nhu cầu. |
| `app/build.gradle.kts`, `feature/.../build.gradle.kts` | Áp dụng plugin và khai báo dependency **của từng module**, cấu hình Android variant. |
| `gradle/libs.versions.toml` | **Version catalog**: đặt tên alias và phiên bản được nhiều module sử dụng. |
| Gradle Wrapper | Cố định phiên bản Gradle dùng để chạy build giữa máy lập trình và CI. |
| Dependency lock/verification metadata | Khi được cấu hình: khóa phiên bản đã resolve và kiểm tra tính toàn vẹn artifact. |

Ví dụ các phần thiết yếu của `settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "OfflineNotes"
include(":app", ":feature:notes", ":core:domain", ":data:notes")
~~~

Đây là **mã minh họa** cho việc tập trung nguồn tải dependency và khai báo các module; từng module thực tế cần có plugin/cấu hình build tương ứng. `FAIL_ON_PROJECT_REPOS` giúp nhóm biết các nguồn artifact được phép sử dụng và ngăn module tự ý thêm repository không được duyệt.

Ưu tiên repository đáng tin như Google Maven và Maven Central; hạn chế repository bổ sung không cần thiết hoặc nguồn artifact không được quản trị. **Cấu hình repository là quyết định về chuỗi cung ứng phần mềm**, không chỉ là cách sửa lỗi “không tải được thư viện”.

### 4.2. Đặt dependency đúng module

Ví dụ trong `feature/notes/build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(project(":core:domain"))
    implementation(libs.androidx.lifecycle.viewmodel)
    testImplementation(libs.junit)
}
~~~

Ví dụ trong `data/notes/build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(project(":core:domain"))
    implementation(libs.room.runtime)
    ksp(libs.room.compiler)
    testImplementation(libs.junit)
}
~~~

Những đoạn trên giả định version catalog đã định nghĩa các alias tương ứng, module đã áp dụng plugin cần thiết (bao gồm KSP ở nơi sử dụng `ksp`), và phiên bản thư viện đã được kiểm tra tương thích. Đây không phải toàn bộ file có thể build độc lập.

**Lợi ích kiến trúc:** UI không import Room và data không import lớp màn hình. Một unit test use case có thể thay `NoteRepository` bằng fake mà không cần khởi chạy cơ sở dữ liệu thật.

### 4.3. Version catalog: tập trung khai báo, không đồng nghĩa khóa phiên bản

Tệp `gradle/libs.versions.toml` cho phép đặt alias dùng ở nhiều module:

~~~toml
# Giá trị phiên bản minh họa, không phải khuyến nghị phiên bản mới nhất.
[versions]
coroutines = "1.10.2"

[libraries]
coroutines-core = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-core", version.ref = "coroutines" }
~~~

Khi đó các module dùng `implementation(libs.coroutines.core)`. Version catalog làm thay đổi phiên bản **dễ quản trị hơn**, nhưng **không tự khóa toàn bộ dependency bắc cầu** và không tự bảo đảm thư viện không bị thay nội dung trên repository. Những vấn đề đó cần chính sách resolution, locking và verification riêng.

### 4.4. Các configuration phổ biến trong Gradle

| Configuration | Dùng khi nào? | Điều cần chú ý |
|---|---|---|
| `implementation` | Thư viện cần thiết cho implementation của module. | Thường nên là lựa chọn mặc định thay cho phơi toàn bộ API. |
| `api` | Một dependency là thành phần của API công khai mà module cung cấp cho module khác. | Dùng quá rộng làm tăng coupling và khả năng phải biên dịch lại. |
| `compileOnly` | Chỉ cần để biên dịch, không tự mang vào runtime. | Phải chắc chắn runtime thực sự cung cấp dependency nếu cần. |
| `runtimeOnly` | Chỉ cần ở runtime, không trực tiếp dùng để biên dịch. | Cẩn thận lỗi thiếu class nếu giả định sai. |
| `testImplementation` | Unit test chạy theo cấu hình test của module. | Không cần vào artifact release. |
| `androidTestImplementation` | Kiểm thử thiết bị/emulator. | Phân biệt với unit test chạy trên JVM. |
| `ksp` | Symbol processor tạo mã trong quá trình build. | Không phải dependency SDK chạy trong app; plugin processor phải tương thích. |
| `debugImplementation` | Chỉ build debug cần công cụ hỗ trợ. | Đảm bảo release không có mã/debug tool ngoài ý muốn. |

`api` và `implementation` có ý nghĩa phụ thuộc vào plugin module, đặc biệt với các module thư viện. Đừng đổi toàn bộ thành `api` chỉ để giải quyết một lỗi import; hãy tìm hiểu nơi kiểu hoặc contract cần được xuất công khai.

### 4.5. BOM, ràng buộc phiên bản và dependency bắc cầu

Một số hệ thư viện như Firebase cung cấp **Bill of Materials (BOM)** để thống nhất các phiên bản thành phần có liên quan. Ví dụ ý tưởng:

~~~kotlin
dependencies {
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.analytics)
}
~~~

Alias trong catalog phải được khai báo phù hợp với BOM và thư viện. BOM **không tự chọn phiên bản cho mọi dependency trong ứng dụng**, và không thay vai trò của kiểm thử tương thích Android SDK, Kotlin, Gradle plugin hay SDK bên thứ ba.

Khi cùng một thư viện bắc cầu xuất hiện với các phiên bản khác nhau, Gradle thực hiện cơ chế **dependency resolution** theo quy tắc và metadata. Không nên tự áp dụng `force` cho tất cả chỉ để build xanh: có thể dẫn đến lỗi runtime khi thư viện khác cần API của phiên bản không còn được chọn.

### 4.6. Kiểm tra cây phụ thuộc và phiên bản thực tế

Các lệnh thường dùng trong một dự án Gradle có cấu hình tương ứng:

~~~bash
./gradlew :app:dependencies --configuration debugRuntimeClasspath
./gradlew :app:dependencyInsight --dependency kotlinx-coroutines-core --configuration debugRuntimeClasspath
~~~

Trên Windows, có thể dùng `gradlew.bat` thay `./gradlew`. Tên configuration có thể khác theo plugin/variant, vì vậy cần xem danh sách cấu hình thực của dự án nếu lệnh trên không áp dụng.

Lệnh `dependencies` giúp quan sát dependency trực tiếp và bắc cầu; `dependencyInsight` giúp giải thích **vì sao một phiên bản được chọn**. Khi có lỗi “duplicate class”, “NoSuchMethodError” hoặc xung đột metadata, hãy điều tra cây dependency và tương thích artifact trước khi thêm cấu hình loại trừ tùy tiện.

## 5. iOS: Swift Package Manager và hệ sinh thái Apple

**Swift Package Manager (SPM/SwiftPM)** là công cụ quản lý package gắn với ngôn ngữ Swift và được Xcode hỗ trợ. Với app iOS, nhóm thường thêm package dependency qua Xcode; với module Swift riêng, nhóm có thể khai báo `Package.swift` để mô tả target, product và dependency.

### 5.1. Package, product và target

- **Package:** đơn vị phát hành và phân phối mã cùng manifest.
- **Product:** thư viện hoặc executable mà package công bố cho bên dùng.
- **Target:** đơn vị mã nguồn/kiểm thử có dependency riêng trong package.
- **Version requirement:** quy tắc chọn phiên bản, chẳng hạn khoảng tương thích theo semantic versioning, phiên bản chính xác hoặc revision theo nhu cầu.

Ví dụ **một Swift package nội bộ** dùng thư viện mã nguồn mở, với phiên bản chỉ nhằm minh họa:

~~~swift
// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "NotesCore",
    platforms: [.iOS(.v15)],
    products: [
        .library(name: "NotesCore", targets: ["NotesCore"])
    ],
    dependencies: [
        .package(
            url: "https://github.com/apple/swift-collections.git",
            from: "1.1.0"
        )
    ],
    targets: [
        .target(
            name: "NotesCore",
            dependencies: [
                .product(
                    name: "Collections",
                    package: "swift-collections"
                )
            ]
        ),
        .testTarget(
            name: "NotesCoreTests",
            dependencies: ["NotesCore"]
        )
    ]
)
~~~

Ví dụ này minh họa cú pháp manifest, **không khẳng định phiên bản dùng trong ví dụ là mới nhất** và không có nghĩa `NotesCore` bắt buộc cần `Collections`. Cần chọn phiên bản tools, iOS deployment target và thư viện tương thích với dự án thực tế. Với Xcode project, package dependency có thể được thêm trực tiếp vào project mà không cần tự viết manifest `Package.swift` cho toàn ứng dụng.

### 5.2. Khóa kết quả resolve và khả năng tái tạo build

**`Package.resolved`** ghi kết quả resolution của các package theo trạng thái project/workspace tương ứng. Với repository ứng dụng, nhóm nên xác định vị trí tệp resolve thực tế và **đưa vào kiểm soát phiên bản** theo quy ước của dự án, để CI và máy lập trình viên cùng kiểm thử tập revision đã được duyệt. Không nên xem điều kiện `from:` hay một dải phiên bản là tương đương việc mọi lần build luôn chọn cùng một revision.

Đối với thư viện phát hành cho bên ngoài, chính sách commit lockfile và resolution của người sử dụng có thể khác dự án ứng dụng. Hãy phân biệt **manifest mô tả tập phiên bản được chấp nhận** với **snapshot mà sản phẩm cụ thể đã kiểm chứng**.

### 5.3. Chọn SPM, XCFramework hay hệ thống cũ

| Cách tích hợp | Phù hợp khi | Kiểm tra cần thiết |
|---|---|---|
| **SwiftPM (mã nguồn)** | Package hỗ trợ SPM, có manifest và version/revision rõ. | Phiên bản Swift/Xcode, target iOS, dependency bắc cầu, license và test. |
| **Binary XCFramework** | SDK đóng gói cho nhiều kiến trúc/nền tảng, nhà cung cấp hỗ trợ. | Slice cho thiết bị và simulator, chữ ký/artifact, quyền phân phối, privacy và điều kiện liên kết. |
| **CocoaPods** | Dự án hiện hữu hoặc SDK/plugin đang yêu cầu Pods. | `Podfile`, `Podfile.lock`, phiên bản CocoaPods, lệnh install, podspec và xung đột khi kết hợp SPM. |
| **Framework nội bộ** | SDK tự xây dựng, yêu cầu cấu hình build hoặc tài nguyên riêng. | ABI/Swift compatibility phù hợp, ký, linking, dependency và thử trên thiết bị thực. |

**SPM thường là lựa chọn tự nhiên cho dự án Swift/Xcode mới nếu SDK hỗ trợ tốt**, nhưng không nên chuyển toàn bộ dependency cũ chỉ vì xu hướng. Một số nhà cung cấp cung cấp SDK qua CocoaPods hoặc binary artifact và có quy trình nâng cấp riêng. Đánh giá **hỗ trợ chính thức của SDK**, không chỉ package manager nào có tên phổ biến hơn.

### 5.4. Với CocoaPods và dự án hiện hữu

`Podfile` mô tả pod và quy tắc chọn phiên bản, còn `Podfile.lock` lưu tập phiên bản đã resolve. Khi làm việc với app, thường cần theo dõi `Podfile.lock` và sử dụng `pod install` theo chính sách nhóm để tái tạo cây phụ thuộc đã duyệt. `pod update` có thể đưa dependency lên phiên bản mới trong giới hạn cho phép; không nên chạy nó như phản xạ mỗi khi sửa lỗi build.

Nếu cùng một SDK bị đưa vào từ **SPM và CocoaPods** (hoặc một plugin khác), có thể gặp duplicate symbol, link lỗi hay hai phiên bản không tương thích. Cần xác định **một nguồn sở hữu** cho SDK, đặc biệt trong dự án React Native hoặc Flutter mà plugin iOS có thể tự kéo Pods vào.

## 6. Flutter: pubspec và package có phần native

Flutter/Dart dùng hệ sinh thái **pub**. File `pubspec.yaml` khai báo dependency và constraint, còn `pubspec.lock` ghi phiên bản đã resolve của package.

Ví dụ rút gọn:

~~~yaml
name: offline_notes
description: "Ví dụ quản lý dependency Flutter"
environment:
  sdk: ">=3.0.0 <4.0.0"
dependencies:
  flutter:
    sdk: flutter
  http: ^1.2.0
dev_dependencies:
  flutter_test:
    sdk: flutter
~~~

Các giá trị phiên bản ở đây **chỉ để minh họa cú pháp**, không phải cấu hình chuẩn cho một phiên bản Flutter hiện tại. Trong ứng dụng thực tế cần đối chiếu Dart/Flutter SDK đang dùng và compatibility của từng package.

Các lệnh hay dùng:

~~~bash
flutter pub get
flutter pub deps
flutter pub outdated
flutter pub upgrade
~~~

- `flutter pub get` giải quyết/cài dependency theo manifest và lockfile hiện có trong giới hạn hợp lệ.
- `flutter pub deps` cho biết cây dependency.
- `flutter pub outdated` giúp nhận diện phiên bản đang dùng và khả năng nâng cấp.
- `flutter pub upgrade` có thể cập nhật kết quả resolve; cần review diff `pubspec.lock` và chạy test.

**Với app Flutter, thông thường commit `pubspec.lock`** để có tập dependency nhất quán giữa thành viên và CI; với package/library dùng lại cho bên khác, thông lệ có thể khác. Không chỉnh tay một phiên bản trong lockfile rồi tin build đã kiểm chứng.

Một package Dart thuần khác với **Flutter plugin có mã native**. Plugin dùng camera, vị trí, Bluetooth, push notification hoặc database có thể mang thêm phụ thuộc **Gradle/Maven ở Android**, **SwiftPM/CocoaPods ở iOS**, yêu cầu permission/entitlement và tăng phiên bản OS tối thiểu. Vì vậy nâng một package trong `pubspec.yaml` có thể đồng thời làm thay đổi **hai cây phụ thuộc native**.

## 7. React Native: JavaScript package và native dependency

Một dự án React Native thường có ít nhất ba lớp cần theo dõi:

1. **JavaScript/TypeScript:** `package.json` và một package manager như npm, Yarn hoặc pnpm.
2. **Android native:** Gradle, Android Gradle Plugin, các thư viện Maven và module native.
3. **iOS native:** Xcode, Pods/SPM hoặc tích hợp framework theo yêu cầu của thư viện.

Ví dụ một `package.json` giản lược chỉ minh họa cách phân loại:

~~~json
{
  "name": "offline-notes",
  "private": true,
  "scripts": {
    "test": "jest"
  },
  "dependencies": {
    "react": "VERSION_DA_KIEM_CHUNG",
    "react-native": "VERSION_TUONG_THICH"
  },
  "devDependencies": {
    "jest": "VERSION_TUONG_THICH"
  }
}
~~~

Các chuỗi phiên bản ở trên **là placeholder**, không phải phiên bản semver hợp lệ. Khi thiết lập dự án thật, thay bằng bộ phiên bản React, React Native, công cụ build và thư viện test đã xác nhận tương thích. Mục đích ví dụ là phân biệt dependency runtime với `devDependencies`, không dùng nguyên mẫu để cài đặt.

Với npm, sử dụng `package-lock.json` cùng `npm ci` trong CI giúp cài theo lockfile và báo lỗi khi manifest/lock không nhất quán. Với Yarn hoặc pnpm, chọn cơ chế khóa và lệnh cài **frozen/immutable** tương ứng, không sử dụng đồng thời nhiều lockfile cho một ứng dụng mà không có quy tắc rõ.

`npm install` có thể cập nhật dependency và lockfile; vì thế cần review thay đổi, thay vì để mỗi máy tự resolve rồi commit kết quả khác nhau. Khi truy tìm một thư viện bắc cầu có vấn đề, có thể xem cây qua `npm ls` và kiểm tra các file lock.

**Autolinking** giúp nhiều thư viện React Native được tích hợp tự động nhưng **không bảo đảm mọi SDK native đều tự cấu hình hoàn chỉnh**. Vẫn phải kiểm tra plugin Android/iOS, quyền, entitlement, target OS, mã native tùy chỉnh, thay đổi kiến trúc React Native và tài liệu nhà cung cấp.

## 8. Bảng chọn công cụ quản lý theo nền tảng

| Hình thức ứng dụng | Công cụ chính | File khai báo quan trọng | Snapshot/lock cần xét | Phụ thuộc native bổ sung |
|---|---|---|---|---|
| **Android native** | Gradle + Android Gradle Plugin | `settings.gradle.kts`, `build.gradle.kts`, version catalog. | Dependency locking và verification nếu đã cấu hình; Gradle Wrapper. | Android SDK, Maven artifact, processor, bản OS/SDK tương thích. |
| **iOS native** | Xcode + SwiftPM; có thể thêm CocoaPods nếu cần. | Xcode project/workspace, `Package.swift` với Swift package, `Podfile` nếu dùng Pods. | `Package.resolved` tại vị trí áp dụng; `Podfile.lock` nếu dùng Pods. | Swift/Obj-C framework, XCFramework, entitlement, target iOS. |
| **Flutter** | pub cho Dart/Flutter. | `pubspec.yaml`. | `pubspec.lock` của ứng dụng. | Gradle/Android và SPM/Pods/iOS do plugin kéo theo. |
| **React Native** | npm/Yarn/pnpm cho JS/TS. | `package.json`; Android/iOS project. | Một JS lockfile nhất quán; Podfile.lock/Gradle locking tùy cách tích hợp. | Native module, Gradle, Xcode, Pods/SPM, codegen. |

**Một package manager không nhất thiết sở hữu toàn bộ cây dependency.** Ví dụ `flutter pub get` có thể giải quyết package Dart trong khi bản iOS vẫn cần resolve framework native. Vì vậy một build tái tạo được phải xét **toàn bộ chuỗi công cụ**, không chỉ một lockfile ở thư mục gốc.

## 9. Phiên bản, lockfile và bản build tái tạo được

Để xác định “bản ứng dụng này được xây từ những gì?”, cần phân biệt **quy tắc chọn phiên bản** với **kết quả dependency đã được chọn**.

| Cơ chế | Nhiệm vụ | Không tự bảo đảm |
|---|---|---|
| **Ràng buộc phiên bản** như khoảng semver hoặc phiên bản chính xác | Giới hạn tập phiên bản có thể resolve. | Không phải mọi package bắc cầu đều giữ nguyên qua các lần resolve. |
| **Lockfile/locking** | Ghi kết quả dependency resolution để lần build khác dùng lại phiên bản/revision đã chọn. | Không thay thế kiểm tra nguồn artifact, chữ ký, nội dung artifact hoặc toolchain. |
| **Version catalog / khai báo tập trung** | Quản trị tên và phiên bản dễ review. | Không khóa tất cả bản bắc cầu chỉ nhờ nằm chung một file. |
| **Build tool wrapper và toolchain pin** | Giữ môi trường build ổn định hơn giữa máy dev và CI. | Không khẳng định một SDK đã tương thích runtime trên thiết bị mục tiêu. |
| **Dependency verification** | Kiểm tra checksum/chữ ký hoặc metadata artifact theo cơ chế công cụ hỗ trợ. | Không đảm bảo code thư viện không có lỗ hổng logic hoặc license phù hợp. |
| **CI test từ checkout sạch** | Phát hiện khác biệt môi trường, xung đột và lỗi trong bản tích hợp. | Không thay thế kiểm thử thiết bị thật hay đánh giá bảo mật. |

**Semantic versioning (semver)** thường dùng bộ số major.minor.patch để mô tả kỳ vọng tương thích, nhưng thực tế SDK có thể có lỗi hoặc thay đổi hành vi ngay trong một bản minor/patch. Vì vậy **không lấy số phiên bản làm bằng chứng duy nhất** rằng ứng dụng không thay đổi hành vi.

### 9.1. Chính sách khóa phụ thuộc cho app

- **Android/Gradle:** ghi nhận phiên bản Gradle wrapper, Android Gradle Plugin và Kotlin plugin; sử dụng cơ chế dependency locking khi dự án yêu cầu kiểm soát phiên bản resolve. Gradle còn hỗ trợ dependency verification để kiểm tra artifact theo metadata đã được duyệt.
- **iOS/SwiftPM:** review `Package.resolved` áp dụng cho app/workspace; quản lý Xcode và Swift toolchain tương thích. Nếu có CocoaPods, giữ `Podfile.lock` theo quy trình nhóm.
- **Flutter:** với **ứng dụng**, commit `pubspec.lock` và kiểm tra plugin native sau khi giải quyết package.
- **React Native:** quản lý **một** lockfile JavaScript chính, chạy install theo chế độ cố định trên CI; đồng thời kiểm soát lớp Android/iOS native mà package JS có thể kéo theo.

Đây là chính sách phù hợp cho **ứng dụng phát hành**. Với **library/package phân phối cho người khác**, chính sách khóa phiên bản và việc không buộc consumer vào một tập dependency cụ thể có thể khác. Cần nêu rõ mục tiêu ngay từ đầu.

### 9.2. “Tái tạo được” cần thêm gì ngoài lockfile?

Hai lần build chỉ có thể so sánh đáng tin khi nhóm đã xác định:

1. Revision mã nguồn và **tất cả lockfile** của lớp JavaScript/Dart/native có liên quan.
2. Phiên bản Android Gradle Plugin, Gradle Wrapper, Kotlin/JDK hoặc Xcode/Swift và Flutter/Node khi áp dụng.
3. Nguồn repository và cách xác minh artifact, tránh phụ thuộc nguồn thay đổi ngoài kiểm soát.
4. Biến cấu hình build được phép nhúng; **khóa ký và secret** được cấp an toàn ở bước phù hợp, không commit.
5. Công việc tạo mã, bộ xử lý ký hiệu, script build và asset đi kèm.
6. Kiểm thử trên configuration/variant thực sự dùng để phát hành, không chỉ bản debug cục bộ.

“Build tái tạo” trong ngữ cảnh vận hành có thể có nhiều mức: **cùng phiên bản dependency và cùng hành vi** khác với yêu cầu nghiêm ngặt **binary giống từng byte**. Chữ ký, timestamp và một số thông số toolchain có thể ảnh hưởng byte đầu ra; nhóm phải nêu rõ tiêu chí mong muốn.

## 10. Chọn SDK trước khi thêm vào dự án

Không nên quyết định chỉ theo số sao trên repository hoặc việc SDK “có một đoạn code demo chạy được”. Với ứng dụng Android/iOS, hãy đánh giá ít nhất những chiều sau:

| Tiêu chí | Câu hỏi cụ thể | Bằng chứng cần có |
|---|---|---|
| **Năng lực chức năng** | SDK có thực hiện được luồng bắt buộc không? Có hỗ trợ offline, retry, lỗi và trạng thái bị từ chối quyền? | PoC cho tình huống thực, tài liệu API, kết quả test. |
| **Hỗ trợ nền tảng** | Android minSdk/target SDK, ABI, iOS deployment target, simulator, ngôn ngữ/kiến trúc có tương thích? | Yêu cầu SDK và build trên thiết bị đại diện. |
| **Tích hợp và cây phụ thuộc** | Có kéo nhiều runtime lib, processor hoặc framework trùng không? Có plugin native cho Flutter/RN không? | Dependency graph, manifest và hướng dẫn cài đặt. |
| **Bảo trì** | Nhà cung cấp còn phát hành bản vá? Phản hồi sự cố và lộ trình OS mới ra sao? | Release notes, support policy, issue tracker hoặc hợp đồng hỗ trợ. |
| **Bảo mật, quyền riêng tư** | SDK có thu thập dữ liệu, cần permission, gửi log hoặc chia sẻ dữ liệu bên thứ ba không? | Chính sách vendor, manifest/entitlement, công bố dữ liệu, kiểm thử mạng. |
| **Pháp lý/giấy phép** | License cho phép hình thức phân phối đang dùng? Có nghĩa vụ ghi công hoặc báo cáo thành phần không? | License/notice và rà soát pháp lý khi cần. |
| **Hiệu năng** | Ảnh hưởng startup, kích thước binary, RAM, pin và tác vụ nền? | Profile trên thiết bị yếu, đo trước/sau. |
| **Khả năng thay thế** | Có thể gọi qua interface riêng của ứng dụng không? Dữ liệu SDK có bị ràng buộc vào nhiều module? | Sơ đồ ranh giới và PoC dùng fake/adapter. |
| **Phát hành** | Có yêu cầu cấu hình signing, store declaration, privacy manifest hoặc extension không? | Kiểm tra build release và quy trình store trên hai OS. |

**Các ràng buộc bắt buộc** như khả năng chạy trên phiên bản OS tối thiểu, tuân thủ điều kiện phân phối hoặc an toàn dữ liệu phải được xét trước các tiêu chí tối ưu. SDK có điểm cộng đồng cao nhưng không hỗ trợ thiết bị chủ lực thì vẫn không phù hợp.

### 10.1. Phụ thuộc nào nên ở tầng nào?

- **UI/presentation:** toolkit trình bày, state holder, thư viện điều hướng nếu cần; tránh trực tiếp biết database và SDK mạng cụ thể.
- **Domain:** entity, use case và interface; thường chỉ cần thư viện ngôn ngữ hoặc utility thuần có thể kiểm thử.
- **Data:** HTTP client, DAO, local storage và bộ chuyển đổi DTO/entity; thư viện được cô lập phía sau hợp đồng.
- **Platform adapter:** camera, Bluetooth, notification, quyền, background scheduler; chỉ module liên quan biết SDK gốc.
- **App/composition root:** nối các implementation và khởi tạo SDK ở thời điểm hợp lý.
- **Test-only:** fake, assertion và test runner, không rò vào cấu hình release.

**Đặt đúng module giúp giảm bề mặt nâng cấp.** Nếu SDK ảnh bị thay, một adapter và bài test tương ứng thay đổi; không phải mọi màn hình và use case đều phải import API mới.

## 11. Quy trình nâng cấp dependency có kiểm soát

Nâng cấp thư viện không nên là thao tác “cập nhật hết lên phiên bản mới nhất”. Cần biết nguyên nhân, phạm vi và tiêu chí hoàn thành.

1. **Xác định lý do:** vá lỗ hổng, hỗ trợ OS mới, sửa crash, bổ sung tính năng, giải quyết xung đột hoặc kết thúc hỗ trợ phiên bản cũ.
2. **Liệt kê phạm vi:** package trực tiếp, bắc cầu, plugin tạo mã, version catalog/manifest và lockfile nào bị ảnh hưởng.
3. **Đọc thay đổi công khai của nhà cung cấp:** breaking changes, migration guide, min OS, quyền mới, định dạng lưu trữ và API bị loại bỏ.
4. **Chọn bản cập nhật mục tiêu:** ưu tiên bước nâng có thể kiểm chứng; không kết hợp cùng một lúc refactor kiến trúc, nâng SDK OS, đổi thư viện và đổi toolchain trừ khi bắt buộc.
5. **Tạo nhánh nâng cấp nhỏ:** thay khai báo version và chạy lệnh resolve chính thức để cập nhật lockfile, không chỉnh nội dung lock tùy tiện.
6. **Kiểm tra cây dependency:** xung đột class, symbol, phiên bản bắc cầu, framework trùng và processor không tương thích.
7. **Build tất cả variant/target liên quan:** Android debug/release, iOS simulator/device, app extension hoặc plugin native nếu có.
8. **Test theo rủi ro:** unit, integration, migration, UI, quyền, offline, background và thiết bị thật.
9. **Review artifact và giấy phép:** thay đổi permission, kích thước binary, privacy, thành phần đóng gói và điều kiện phát hành.
10. **Phát hành có kiểm soát:** thử nội bộ/beta, theo dõi crash và error theo phiên bản, chuẩn bị bản sửa tiếp theo.

### 11.1. Khi gặp lỗi sau nâng cấp

| Hiện tượng | Khả năng cần kiểm tra đầu tiên | Hành động có thể thử |
|---|---|---|
| Android `Duplicate class` | Hai artifact cùng chứa một class, SDK bị kéo từ hai nguồn hoặc phiên bản khác nhau. | Đọc `dependencies`/`dependencyInsight`; tìm module kéo vào, loại bỏ khai báo trùng đúng chỗ. |
| Android `NoSuchMethodError` hoặc `NoClassDefFoundError` | Phiên bản đã resolve khác kỳ vọng hoặc artifact runtime thiếu/không tương thích. | Kiểm tra runtimeClasspath đúng variant và compatibility matrix. |
| Kotlin/KSP build lỗi | Kotlin, processor hoặc Gradle plugin không tương thích. | Kiểm tra bộ phiên bản được hỗ trợ, cập nhật đồng bộ theo hướng dẫn. |
| iOS `duplicate symbols`, link không được framework | SDK được kéo nhiều nguồn, sai kiến trúc XCFramework, cấu hình linking không phù hợp. | Xem SwiftPM/Pods/binary linkage; xác định một nguồn sở hữu SDK. |
| Flutter plugin build Android được nhưng iOS lỗi | Package Dart đã resolve nhưng dependency native iOS chưa phù hợp. | Kiểm tra Podfile/SwiftPM, deployment target, entitlements và tài liệu plugin. |
| React Native nâng thư viện JS xong build native lỗi | Native module chưa hỗ trợ cấu hình/phiên bản RN hoặc đang có hai SDK native khác nhau. | Xem yêu cầu SDK, autolinking, Pods, Gradle và mã bridge/codegen. |
| Bản mới chạy nhưng mất dữ liệu offline | Schema/migration, serializer hoặc contract đồng bộ thay đổi. | Test migration từ phiên bản đã phát hành; bảo toàn bản ghi chờ sync. |

Đừng mặc định **xóa cache rồi cài lại** là giải quyết được xung đột. Xóa cache có thể giúp phân biệt artifact lỗi và cấu hình cũ, nhưng nếu cây dependency không hợp lệ, vấn đề sẽ tái diễn trên CI hoặc máy người dùng.

### 11.2. Bảo mật: cập nhật nhanh nhưng vẫn kiểm chứng

Khi một dependency có thông báo lỗ hổng, đánh giá:

- Phiên bản đang dùng có nằm trong phạm vi ảnh hưởng không?
- Thành phần gây lỗi có thật sự được đóng vào app, và đường khai thác có thể chạm tới chức năng của sản phẩm không?
- Có bản vá, workaround hoặc cách vô hiệu hóa tính năng liên quan không?
- Lỗ hổng có thể tác động dữ liệu ngoại tuyến, token phiên, quyền thiết bị hoặc nội dung người dùng không?
- Bản cập nhật có đòi thay đổi permission/SDK mà đội cần test thêm không?

**Không bỏ qua cập nhật bảo mật chỉ vì phiên bản mới cần kiểm thử**, nhưng cũng không cài một phiên bản không tương thích rồi phát hành vội. Cần giảm thiểu tác động, có kế hoạch sửa và phân bổ kiểm thử theo mức rủi ro.

## 12. Dependency tác động đến đặc thù Android/iOS như thế nào?

### 12.1. Vòng đời ứng dụng và tác vụ bất đồng bộ

Một thư viện networking hoặc state management có thể quản lý coroutine/task, callback và observer. Nếu nó giữ tham chiếu Activity/Fragment hoặc UIViewController quá lâu, có thể gây memory leak, kết quả trả về sau khi màn hình bị hủy hoặc lỗi khi UI được tạo lại. **Hợp đồng lifecycle** cần được kiểm tra khi nâng thư viện, không chỉ xem hàm gọi API còn biên dịch.

Trên Android, coroutine scope/Flow collection và lifecycle-aware APIs cần phù hợp với luồng UI. Trên iOS, task cancellation và vòng đời đối tượng phải được thiết kế rõ, đặc biệt khi gọi SDK qua callback. Plugin đa nền tảng không tự loại bỏ những ràng buộc này.

### 12.2. Lưu trữ ngoại tuyến và migration

Dependency database có thể thay đổi cách tạo schema, mapping, transaction hoặc xử lý tệp. Nếu ứng dụng đã có người dùng, test **cài mới** không đủ. Phải kiểm tra **nâng cấp từ phiên bản trước**, bao gồm:

- Ghi chú đã lưu và các ảnh đính kèm còn đọc được.
- Hàng đợi thao tác chưa đồng bộ không bị mất, gửi lặp hoặc đổi thứ tự sai.
- Cơ chế version/migration của database và serialization được tương thích.
- Backend hỗ trợ client cũ và mới trong khoảng thời gian chuyển tiếp phù hợp.

Một thư viện thay thế có thể tạo file format hoàn toàn khác; không nên đánh đổi dữ liệu người dùng chỉ để đổi package manager hoặc tối ưu vài MB binary.

### 12.3. Quyền truy cập, privacy và SDK gốc

SDK camera, Bluetooth, vị trí, ảnh, thông báo hoặc analytics có thể thêm khai báo manifest, entitlement, privacy metadata hay luồng xin quyền. Khi thêm hoặc nâng SDK, xem **quyền thực sự cần**, dữ liệu được thu thập và hành vi khi người dùng từ chối.

Trên Android, cần kiểm tra manifest đã merge từ cả thư viện bắc cầu. Trên iOS, kiểm tra Info.plist, entitlement, các tài liệu privacy và framework đóng gói theo chính sách áp dụng. Không xem việc một package build thành công là bằng chứng rằng quyền và quy định phát hành đã đúng.

### 12.4. Công việc nền không giống nhau giữa hai hệ điều hành

Một thư viện lập lịch không bảo đảm công việc tùy ý được thực hiện **đúng 02:00** khi OS đình chỉ ứng dụng. Android cung cấp các cơ chế như WorkManager cho công việc có thể trì hoãn, còn iOS có hệ API background task với điều kiện và giới hạn riêng. Khi xây dựng abstraction dùng chung, biểu diễn các **ràng buộc được hỗ trợ** (mạng, yêu cầu công việc, retry và trạng thái), không hứa một lịch chạy mà nền tảng không bảo đảm.

Một lần nâng dependency của background adapter phải được thử khi mạng mất/khôi phục, app bị đóng, thiết bị tiết kiệm pin và token hết hạn. **Kết quả được ghi vào nguồn dữ liệu bền vững**, không phụ thuộc một màn hình đang mở.

### 12.5. Kích thước gói, khởi động và năng lượng

Thêm một SDK analytics, video hoặc xử lý hình ảnh có thể kéo theo nhiều artifact native, tài nguyên hoặc kiến trúc CPU. Theo dõi kích thước APK/AAB/IPA, tốc độ khởi động, RAM, pin và tỷ lệ crash trên thiết bị mục tiêu. Một SDK có nhiều chức năng nhưng ứng dụng chỉ dùng một hàm có thể không đáng chi phí nếu có phương án nhẹ hơn và đủ an toàn.

## 13. Tình huống mẫu: chọn dependency cho ứng dụng Ghi chú ngoại tuyến

Đội phát triển xây ứng dụng trên **Android native và iOS native**, cùng sử dụng một backend. Người dùng viết ghi chú, đính kèm ảnh, lưu cục bộ và đồng bộ khi có mạng. Đội muốn **mã nghiệp vụ dễ kiểm thử** và không để lớp UI biết thư viện database cụ thể.

### 13.1. Sắp xếp ranh giới trách nhiệm

| Nhu cầu | Android | iOS | Hợp đồng nghiệp vụ giữ ổn định |
|---|---|---|---|
| UI và trạng thái màn hình | Android UI toolkit/Jetpack phù hợp. | SwiftUI/UIKit phù hợp. | `NoteUiState` và các action rõ ràng trong từng nền tảng. |
| Lưu ghi chú ngoại tuyến | Room/SQLite hoặc adapter lưu trữ phù hợp. | Core Data, SwiftData hoặc SQLite adapter phù hợp. | `NoteRepository.saveLocally`, `findById` theo quy tắc nghiệp vụ. |
| Gọi backend | HTTP client phù hợp hệ Android. | URLSession hoặc HTTP library phù hợp. | `SyncNotes` và API contract độc lập transport. |
| Chọn ảnh | API chọn ảnh/SDK Android phù hợp. | Photos Picker/API iOS phù hợp. | Yêu cầu “chọn ảnh đính kèm” và kết quả/điều kiện hủy. |
| Đồng bộ nền | Adapter WorkManager khi phù hợp. | Adapter dùng API background task được hỗ trợ. | Ý định “đồng bộ khi điều kiện cho phép”, không hứa giờ chạy tuyệt đối. |
| Unit test | JUnit và fake repository. | XCTest và fake repository. | Kiểm tra cùng **quy tắc nghiệp vụ**, không bắt hai framework test giống nhau. |

**Hai bên không bắt buộc dùng cùng tên thư viện** để có hành vi sản phẩm nhất quán. Quan trọng hơn là hợp đồng dữ liệu/API, quy tắc xử lý xung đột, trạng thái sync và kiểm thử tương đương.

### 13.2. Ghi nhận quyết định dependency

Đội tạo danh mục các dependency quan trọng:

| Thành phần giả định | Người sở hữu | Cần xem xét khi nâng cấp | Kiểm thử bắt buộc |
|---|---|---|---|
| Database adapter Android | Nhóm dữ liệu Android | Schema, mapper, transaction, minSdk, processor. | Migration với dữ liệu bản cũ; offline/online integration. |
| Database adapter iOS | Nhóm dữ liệu iOS | Schema/model version, kiểu dữ liệu, persistence. | Migration từ bản cũ và khôi phục sau khi app bị kết thúc. |
| HTTP/network adapter | Nhóm backend + mobile | TLS, auth, timeout, retry, serializer. | API contract, response lỗi, mạng chập chờn. |
| SDK/adapter ảnh | Nhóm mobile UI/platform | Quyền, metadata, orientation, lỗi từ chối, kích thước file. | Thiết bị thật, từ chối quyền, ảnh lớn và đóng/mở app. |
| Background scheduler | Nhóm platform | Quy định OS, task registration, điều kiện chạy, retry. | Offline, pin, app nền và token hết hạn. |

Sau đó, nếu nhà cung cấp SDK ảnh phát hành bản mới đòi iOS deployment target cao hơn mức đội đã cam kết, nhóm **không nâng ngay chỉ để được bản mới**. Họ đánh giá tập người dùng bị ảnh hưởng, lỗ hổng có cần vá khẩn cấp hay không, và có phương án bản hỗ trợ/SDK thay thế không. Đây là **quyết định sản phẩm và tương thích**, không chỉ là sửa version trong manifest.

### 13.3. Nếu chuyển sang Flutter hoặc React Native

Khi ứng dụng dùng framework đa nền tảng, có thể dùng một package quản lý cơ chế UI/lưu trữ dùng chung, nhưng phải kiểm tra kỹ:

1. Package có hỗ trợ đúng phiên bản Flutter/React Native và phiên bản OS tối thiểu không?
2. Nó kéo thêm dependency native nào trên Android và iOS?
3. Việc dùng camera/ảnh có cần permission/entitlement hoặc cấu hình privacy không?
4. Dữ liệu offline có chuyển được nếu thay package hoặc đổi kiến trúc không?
5. Công việc nền có được hệ điều hành cho phép trong những tình huống kinh doanh bắt buộc không?

Nếu plugin thiếu chức năng SDK gốc, có thể tạo adapter native riêng cho tính năng đó. **Chưa đủ căn cứ để viết lại toàn bộ ứng dụng** nếu chỉ một API đang thiếu và vấn đề có thể được xử lý trong ranh giới module rõ ràng.

## 14. Quy trình thực hành quản lý dependency cho một tính năng mới

**Đề bài:** bạn tham gia nhóm phát triển ứng dụng giao hàng, cần thêm chức năng quét mã bằng camera và lưu kết quả khi offline. Ứng dụng phải hoạt động trên Android/iOS. Hãy lập kế hoạch quản lý dependency trước khi viết tính năng.

### Đầu vào cần tự xác nhận

- Phiên bản OS tối thiểu và bộ thiết bị đại diện cho người dùng.
- Loại mã cần quét, thời gian nhận diện mục tiêu, có cần dùng máy quét chuyên dụng không.
- Điều kiện quyền camera, hành vi khi từ chối và trường hợp quay lại ứng dụng.
- Nguồn lưu dữ liệu offline, schema hiện tại, cách đồng bộ và xử lý quét lặp.
- Hệ công cụ build đang dùng: Android Gradle, iOS SwiftPM/CocoaPods, Flutter pub hay React Native package manager.
- Quy trình CI, kho artifact, khóa phiên bản, bảo mật và chính sách phân phối.

### Sản phẩm cần tạo trong buổi thiết kế

1. **Sơ đồ dependency** chỉ ra UI → use case → interface lưu trữ, adapter camera/native và data implementation.
2. **Bảng đánh giá ít nhất hai lựa chọn SDK** theo quyền, hỗ trợ thiết bị, tài nguyên, khả năng bảo trì, giấy phép và khả năng test.
3. **Đề xuất file khai báo** cần thay đổi cho từng platform/toolchain; tách dependency runtime và test-only.
4. **Kế hoạch kiểm thử:** từ chối quyền, camera bị gián đoạn, offline, quét lặp, migration và tác vụ nền.
5. **Kế hoạch nâng/phát hành:** cập nhật lockfile, CI build sạch, rollout theo nhóm nếu kênh hỗ trợ và theo dõi sự cố.

Không cần chọn một version library cụ thể trước khi biết **điều kiện tương thích của dự án**. Tên thư viện không thay thế được các bằng chứng trong bảng đánh giá.

### Gợi ý tự đối chiếu cho tình huống

Một đáp án hợp lý có thể đặt `ScanCode` ở domain, `CameraScanner` là hợp đồng dành cho platform adapter, `LocalScanRepository` ở data và màn hình chỉ quan sát state. Trên Android, khai báo dependency camera trong module platform/feature quét, không đưa nó vào mọi module; trên iOS, package/framework tương ứng chỉ nối với target liên quan. Nếu dùng Flutter/RN, kiểm tra thêm plugin native trong Gradle/Xcode và lockfile của package manager chính.

Các phép thử bắt buộc không dừng ở “quét được mã trong emulator”: cần thử camera thiết bị thật, quyền bị từ chối rồi được cấp lại, tắt/mở ứng dụng, quét cùng mã nhiều lần, mất mạng và đồng bộ khi kết nối trở lại. Điều kiện chấp nhận nên được xác định bằng số liệu và nhu cầu người dùng thực tế.

## 15. Checklist trước khi thêm hoặc cập nhật một dependency

- [ ] Đã xác định nhu cầu thật và khảo sát phương án dùng API nền tảng sẵn có trước khi thêm thư viện mới.
- [ ] Đã phân loại thư viện runtime, plugin build, processor, test dependency và module nội bộ.
- [ ] Dependency chỉ nằm trong module/target cần nó; không có phụ thuộc vòng và import ngược UI–data.
- [ ] Có chủ sở hữu, nguồn artifact đáng tin, phiên bản được duyệt và căn cứ chọn lựa.
- [ ] Đã xem dependency bắc cầu, trùng thư viện và khả năng tương thích toolchain/Android/iOS.
- [ ] Có lockfile hoặc cơ chế locking phù hợp với **toàn bộ** các lớp package/native trong ứng dụng.
- [ ] Đã kiểm tra giấy phép, bảo mật, dữ liệu thu thập, permission/entitlement và policy phát hành liên quan.
- [ ] Đã kiểm tra tác động tới kích thước app, tốc độ mở, pin, crash và hỗ trợ OS tối thiểu.
- [ ] Có test cho API contract, migration dữ liệu cũ, offline, đồng bộ, tác vụ nền và quyền truy cập khi phù hợp.
- [ ] Build/test ở CI sử dụng cấu hình nhất quán; không đưa secret vào manifest, lockfile hoặc gói client.
- [ ] Pull Request chỉ chứa thay đổi cần thiết, review release notes, lockfile và phương án khôi phục/hotfix.
- [ ] Đã ghi lý do chọn, hạn chế còn tồn tại và điều kiện xem xét nâng/thay SDK.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Sự khác nhau giữa dependency **trực tiếp**, **bắc cầu** và **test-only** là gì? Vì sao một lỗ hổng trong dependency bắc cầu vẫn liên quan đến ứng dụng?

**Câu 2.** Android project có `:feature:notes → :data:notes → :feature:notes`. Gradle version catalog có loại bỏ vòng này không? Hướng xử lý đúng là gì?

**Câu 3.** Khi đổi phiên bản một thư viện Android trong `libs.versions.toml`, nhóm cho rằng toàn bộ cây runtime đã được “khóa” vì phiên bản khai báo tập trung. Nhận định này thiếu điều gì?

**Câu 4.** Ứng dụng iOS dùng SwiftPM, một nhà phát triển thay đổi version requirement từ `from: 1.x` sang `from: 2.x`. Tại sao cần kiểm tra `Package.resolved` và test các target liên quan?

**Câu 5.** Một package Flutter dùng camera chạy tốt trên Android nhưng iOS build lỗi và yêu cầu thêm mô tả quyền. Lớp quản lý dependency nào đang bị bỏ sót?

**Câu 6.** Dự án React Native sử dụng npm, có `package-lock.json` nhưng luôn chạy `npm install` trên CI và bỏ qua phần iOS Pods. Cần thay đổi quy trình nào để kết quả đáng tin hơn?

**Câu 7.** Một library lưu trữ mới có API đẹp nhưng làm mất ghi chú khi nâng từ bản cũ. Nên đánh giá quyết định đổi dependency theo tiêu chí nào?

**Câu 8.** SDK nền hứa bảo đảm chạy đồng bộ đúng 02:00 hằng ngày trên Android và iOS ngay cả khi OS đình chỉ app. Vì sao cần kiểm chứng tài liệu OS và thử trên thiết bị, thay vì tin lời quảng cáo SDK?

### Gợi ý tự đối chiếu

1. Trực tiếp do dự án khai báo; bắc cầu do dependency khác kéo theo; test-only chỉ cần cho kiểm thử. Dependency bắc cầu vẫn có thể nằm trong binary hoặc ảnh hưởng resolution, vì vậy phải đánh giá rủi ro.
2. Không. Version catalog chỉ quản lý alias/phiên bản. Cần sửa hướng module dependency, đặt contract ở tầng trung lập/domain và để data không import màn hình.
3. Catalog không tự cố định toàn bộ kết quả bắc cầu hay bảo đảm artifact bất biến. Cần kiểm tra resolution, dependency locking/verification và CI theo chính sách dự án.
4. Requirement mới có thể chọn API lớn khác với breaking changes và phiên bản bắc cầu khác. Review kết quả resolve/lock, release notes, compile/test và điều kiện chạy iOS.
5. Lớp plugin **native iOS**: Xcode/SwiftPM/Pods, target, framework, Info.plist và permission. Pub chỉ giải quyết một phần của quá trình tích hợp.
6. Với npm, dùng `npm ci` theo lockfile đã review trong CI; kiểm soát cả `Podfile.lock` và cây dependency iOS/Gradle, build/test target thực.
7. **Tính toàn vẹn dữ liệu và migration** là điều kiện bắt buộc. Cần thử nâng cấp từ schema đã phát hành, phục hồi bản ghi chưa đồng bộ và có phương án chuyển đổi an toàn.
8. Các hệ điều hành có giới hạn lập lịch và chạy nền; SDK không thể tự vượt chính sách OS. Hợp đồng cần dùng điều kiện/cửa sổ thực thi được hỗ trợ, có chiến lược retry và trạng thái đồng bộ.

## 17. Nguồn tham khảo và đọc thêm

- [Android Developers — Add build dependencies](https://developer.android.com/build/dependencies)
- [Gradle User Manual — Dependency management](https://docs.gradle.org/current/userguide/dependency_management.html)
- [Gradle User Manual — Version catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html)
- [Gradle User Manual — Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
- [Gradle User Manual — Dependency verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
- [Apple Developer — Adding package dependencies to your app](https://developer.apple.com/documentation/xcode/adding-package-dependencies-to-your-app)
- [Swift Package Manager — Documentation](https://docs.swift.org/package-manager/)
- [CocoaPods — Using CocoaPods](https://guides.cocoapods.org/using/using-cocoapods.html)
- [Dart — Package dependencies](https://dart.dev/tools/pub/dependencies)
- [Flutter — Using packages and plugins](https://docs.flutter.dev/packages-and-plugins/using-packages)
- [React Native — Libraries](https://reactnative.dev/docs/libraries)
- [npm — npm ci](https://docs.npmjs.com/cli/v10/commands/npm-ci)

Các ví dụ đường dẫn, module, manifest và version trong bài được sử dụng để minh họa. **Không coi các con số phiên bản là danh sách phiên bản mới nhất**: trước khi thêm SDK, đối chiếu hướng dẫn của nhà cung cấp, điều kiện phiên bản Android/iOS, compiler/toolchain và chính sách phát hành hiện hành.

**Kết luận:** quản lý dependency tốt gồm ba tầng quyết định: **đặt đúng ranh giới module**, **dùng package manager và lockfile đúng với từng hệ điều hành/framework**, và **kiểm chứng tương thích, bảo mật, dữ liệu và vòng đời trên thiết bị thực**. Gradle, SwiftPM, pub và npm không thay thế nhau một cách máy móc; với ứng dụng đa nền tảng, chúng thường cùng xuất hiện. Mục tiêu cuối cùng không phải có ít file cấu hình nhất, mà là một cây phụ thuộc có thể giải thích, cập nhật, kiểm thử và phát hành một cách chủ động.
