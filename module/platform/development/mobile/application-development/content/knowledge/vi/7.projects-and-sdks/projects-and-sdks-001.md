# Cấu trúc dự án Android với module, manifest, resource và mã nguồn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của **Android Studio, Android SDK, Gradle, Android Gradle Plugin (AGP)** và những thư mục chính trong một dự án Android.
- Phân biệt **project**, **module**, **source set**, **build variant**, **package**, **namespace** và **applicationId**.
- Đọc và sửa **AndroidManifest.xml** để khai báo thành phần ứng dụng, quyền, khả năng phần cứng và metadata cần thiết.
- Tổ chức **Kotlin/Java source code**, tài nguyên trong **res/** và dữ liệu tĩnh trong **assets/** theo quy ước Android.
- Hiểu quá trình Gradle, manifest merger và resource merger phối hợp để tạo APK hoặc Android App Bundle.
- Chọn vị trí thích hợp cho logic nghiệp vụ, UI, lưu trữ ngoại tuyến, quyền và tác vụ nền; kiểm tra dự án bằng build, lint và test.

## 1. Một dự án Android gồm những gì?

Trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT**, phát triển ứng dụng di động không chỉ là viết màn hình. Ứng dụng Android còn cần cấu hình SDK, khai báo quyền, tổ chức mã nguồn, quản lý tài nguyên, xử lý vòng đời, lưu trữ ngoại tuyến, tác vụ nền, kiểm thử và đóng gói để phát hành.

Android Studio là **môi trường phát triển** (IDE); Android SDK cung cấp API và công cụ dành cho Android; Gradle là hệ thống tự động hóa bản build; còn Android Gradle Plugin (AGP) bổ sung các tác vụ đặc thù Android như xử lý manifest, biên dịch resource, xây dựng biến thể và đóng gói. Không nên đánh đồng bốn thành phần này.

Sơ đồ đơn giản:

~~~mermaid
flowchart TD
    A["Dự án Gradle"] --> B["Module :app"]
    A --> C["Module :core:domain"]
    A --> D["Module :feature:inspection (tùy chọn)"]
    B --> M["AndroidManifest.xml"]
    B --> R["res/ và assets/"]
    B --> K["Kotlin/Java code"]
    C --> L["Quy tắc nghiệp vụ"]
    D --> F["UI và chức năng phiếu kiểm tra"]
    M --> G["AGP + SDK + Gradle"]
    R --> G
    K --> G
    L --> G
    F --> G
    G --> O["APK/AAB và báo cáo kiểm thử"]
~~~

Sơ đồ mang tính khái niệm: một dự án nhỏ có thể chỉ có **:app**; không bắt buộc tạo nhiều module. Dự án nhiều module có thể tạo module thư viện Android, Kotlin/JVM, Kotlin Multiplatform hoặc dynamic feature tùy kiến trúc và công cụ được cấu hình.

**Phân biệt hai tầng quan trọng:**

- **Project** là tập hợp cấu hình Gradle và các module liên quan đến một sản phẩm hoặc workspace.
- **Module** là đơn vị có cấu hình build và nguồn riêng, có thể tạo ứng dụng, thư viện hoặc sản phẩm build khác.

Một module không tương đương một màn hình. Module nên được chia theo chức năng, trách nhiệm hoặc nhu cầu build/kiểm thử, không phải mỗi file Kotlin một module.

## 2. Cấu trúc thư mục thường gặp

Ví dụ dự án Android viết bằng Kotlin, dùng Gradle Kotlin DSL và có một module ứng dụng:

~~~text
FieldInspection/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   └── gradle-wrapper.properties
│   └── libs.versions.toml          # nếu dùng version catalog
├── local.properties                 # cấu hình riêng của máy
└── app/
    ├── build.gradle.kts
    ├── proguard-rules.pro
    └── src/
        ├── main/
        │   ├── AndroidManifest.xml
        │   ├── java/
        │   │   └── com/example/fieldinspection/
        │   │       ├── MainActivity.kt
        │   │       ├── data/
        │   │       ├── domain/
        │   │       └── ui/
        │   ├── res/
        │   │   ├── drawable/
        │   │   ├── mipmap-hdpi/
        │   │   ├── mipmap-mdpi/
        │   │   ├── values/
        │   │   │   ├── strings.xml
        │   │   │   └── themes.xml
        │   │   ├── values-vi/
        │   │   └── xml/
        │   └── assets/
        ├── test/
        │   └── java/
        └── androidTest/
            └── java/
~~~

Đây là **cấu trúc minh họa**. Một dự án dùng Jetpack Compose có thể không cần thư mục **res/layout/**; dự án XML View thường có **res/layout/**. Source Kotlin có thể đặt trong **src/main/java/** theo mặc định của nhiều mẫu Android Studio, hoặc trong **src/main/kotlin/** khi cấu hình nguồn phù hợp. Tên thư mục **java** không bắt buộc bên trong chỉ có file Java.

| Đường dẫn | Vai trò | Thường có trong Git? |
| --- | --- | --- |
| **settings.gradle.kts** | Đặt tên project, cấu hình quản lý plugin/repository, khai báo module | Có |
| **build.gradle.kts** tại project | Cấu hình plugin hoặc quy tắc chung của bản build | Có |
| **gradle/libs.versions.toml** | Version catalog quản lý tên và phiên bản dependency/plugin nếu sử dụng | Có |
| **gradle/wrapper/** và **gradlew[.bat]** | Chốt cách chạy Gradle qua wrapper, giúp nhóm dùng đúng Gradle distribution | Có |
| **gradle.properties** | Thuộc tính Gradle/Android phù hợp để chia sẻ trong dự án | Có, nhưng không lưu bí mật |
| **local.properties** | Đường dẫn SDK và cấu hình riêng máy; thường không chia sẻ | Thường không |
| **app/build.gradle.kts** | Plugin, namespace, SDK, applicationId, dependency và build type của module ứng dụng | Có |
| **app/src/main/AndroidManifest.xml** | Khai báo component, quyền và thuộc tính cấp ứng dụng | Có |
| **app/src/main/java/** hoặc **kotlin/** | Kotlin/Java source code | Có |
| **app/src/main/res/** | Resource biên dịch thành ID trong bảng resource Android | Có |
| **app/src/main/assets/** | File tài nguyên đóng gói theo đường dẫn gốc, không được sinh ID kiểu R | Có |
| **app/src/test/** | Unit test chạy trên JVM cục bộ theo cấu hình | Có |
| **app/src/androidTest/** | Test cần thiết bị Android/emulator hoặc cơ chế instrumentation | Có |
| **app/build/**, **.gradle/** | Đầu ra build, cache và dữ liệu trung gian | Không nên commit |

Trên Windows, dùng **gradlew.bat**; trên macOS/Linux thường dùng **./gradlew** sau khi file wrapper có quyền thực thi phù hợp.

## 3. Gradle ghép các module như thế nào?

### 3.1. settings.gradle.kts: điểm bắt đầu của project

Ví dụ cơ bản với module ứng dụng và module Android library:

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

rootProject.name = "FieldInspection"

include(":app")
include(":core:storage")
~~~

Các dòng **include** yêu cầu Gradle tìm cấu hình build tương ứng. Nếu khai báo **:core:storage**, dự án cần thực sự có module và file build ở vị trí phù hợp; chỉ thêm dòng include không tự tạo module hoàn chỉnh.

**Plugin repository** phục vụ tìm plugin build; **dependency repository** phục vụ thư viện dự án. Không nên thêm repository ngẫu nhiên không cần thiết, đặc biệt khi quản trị bảo mật và tính tái tạo của build.

### 3.2. app/build.gradle.kts: cấu hình module ứng dụng

Một mẫu minh họa dùng Gradle Kotlin DSL:

~~~kotlin
plugins {
    // Những plugin ID này cần được cung cấp phiên bản tương thích
    // từ cấu hình plugin ở project hoặc settings.
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.fieldinspection"

    // Các API level dưới đây chỉ là giá trị ví dụ để học cấu trúc.
    // Dự án thật phải dùng mức API được SDK/AGP hỗ trợ
    // và đáp ứng yêu cầu hiện hành của kênh phát hành.
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.fieldinspection"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1.0.0"
    }

    buildTypes {
        debug {
            // Các cấu hình debug phù hợp môi trường kiểm thử
        }
        release {
            isMinifyEnabled = false // ví dụ; cần quyết định theo dự án
        }
    }
}

dependencies {
    implementation(project(":core:storage"))
}
~~~

**Đây là đoạn minh họa cấu trúc, không phải bộ file có thể build độc lập.** Cần khai báo phiên bản tương thích cho AGP/Kotlin plugin và tạo module :core:storage; dự án thật có thể cần compile options, Kotlin/Compose configuration, signing, test dependencies và các thiết lập khác. Số 35 và 26 chỉ là API level để đọc ví dụ, không hàm ý đó là yêu cầu phát hành mới nhất.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| **namespace** | Không gian tên dùng cho mã và các lớp được sinh như R của module |
| **applicationId** | ID ứng dụng được hệ thống Android và kênh phân phối dùng để nhận diện gói cài đặt |
| **compileSdk** | API Android dùng tại thời điểm biên dịch |
| **minSdk** | Phiên bản API thấp nhất ứng dụng tuyên bố hỗ trợ |
| **targetSdk** | Mức API mà ứng dụng nhắm tới, ảnh hưởng tới các quy tắc tương thích/hành vi |
| **versionCode** | Số phiên bản dạng số nguyên phục vụ quản lý thứ tự cập nhật |
| **versionName** | Phiên bản hiển thị cho người dùng |
| **buildTypes** | Cấu hình debug/release và những loại build khác do dự án tạo |
| **dependencies** | Phụ thuộc vào module hoặc thư viện bên ngoài |

Khi gọi API chỉ tồn tại ở phiên bản Android mới, code phải kiểm tra khả dụng hoặc cung cấp nhánh tương thích. **compileSdk cao không biến API mới thành có sẵn trên thiết bị chạy minSdk thấp hơn**.

### 3.3. namespace, package và applicationId không đồng nghĩa

Ba khái niệm dễ bị nhầm:

1. **Package trong Kotlin/Java:** dòng package ở đầu file xác định không gian tên của lớp mã nguồn, ví dụ **com.example.fieldinspection.ui**.
2. **namespace của module:** khai báo trong cấu hình Android Gradle, ảnh hưởng tới các lớp sinh như **R** và BuildConfig khi được bật.
3. **applicationId:** danh tính của bản ứng dụng cài đặt; thường giữ ổn định qua các bản phát hành để hệ thống hiểu đây là bản cập nhật của cùng ứng dụng.

Ví dụ một file ở nhánh **ui/**:

~~~kotlin
package com.example.fieldinspection.ui

import com.example.fieldinspection.R

class InspectionText {
    fun titleResourceId(): Int = R.string.inspection_title
}
~~~

Nếu namespace là **com.example.fieldinspection**, R có thể được tham chiếu theo namespace ấy dù file mã nằm ở package con **.ui**. Với Android Gradle Plugin hiện đại, nên khai báo namespace trong Gradle và không dựa vào thuộc tính package của source manifest để xác định namespace.

**Không tùy tiện đổi applicationId sau khi sản phẩm đã phát hành.** Hệ thống có thể coi nó là một ứng dụng khác, ảnh hưởng cập nhật và dữ liệu người dùng. Ngược lại, di chuyển package Kotlin trong quá trình tái cấu trúc mã nguồn không nhất thiết đòi đổi applicationId.

### 3.4. Android application, Android library và module Kotlin thuần

| Loại module | Plugin thường dùng | Sản phẩm và mục đích |
| --- | --- | --- |
| Application | **com.android.application** | Xây dựng ứng dụng có thể cài hoặc đóng gói để phân phối |
| Android library | **com.android.library** | Chia sẻ mã Android, resource và manifest có thể được ghép vào ứng dụng sử dụng |
| Kotlin/JVM library | Plugin Kotlin JVM thích hợp | Logic không phụ thuộc Android; thuận tiện cho unit test, nhưng phải quản lý tương thích môi trường |
| Dynamic feature | Plugin và cấu hình phân phối tương ứng | Phân tách tính năng được phân phối theo cơ chế được nền tảng hỗ trợ |
| Kotlin Multiplatform module | Plugin KMP và target tương ứng | Có thể chia sẻ phần logic giữa Android/iOS và các target khác |

Module **:app** phụ thuộc module library bằng **implementation(project(...))** khi cần sử dụng các lớp/tài nguyên của library. Một Android library có thể có manifest và resource riêng. Khi build app, hệ thống ghép các khai báo theo quy tắc merger. Một Kotlin/JVM module thuần không tự mang AndroidManifest.xml hoặc tài nguyên Android.

**Đừng chia module chỉ vì dự án tăng số màn hình.** Cân nhắc chia khi cần ranh giới trách nhiệm, nhóm sở hữu, test độc lập, tái sử dụng hoặc khả năng tăng tốc và quản trị build. Module quá nhỏ có thể làm cấu hình và xử lý dependency phức tạp không cần thiết.

## 4. AndroidManifest.xml là gì?

**AndroidManifest.xml** mô tả những thuộc tính và thành phần của ứng dụng mà Android và công cụ build cần biết. File nguồn thường nằm tại **app/src/main/AndroidManifest.xml**.

Một manifest tối giản cho ứng dụng có Activity khởi chạy:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:allowBackup="false"
        android:label="@string/app_name"
        android:theme="@style/Theme.FieldInspection">

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
~~~

Trong ví dụ:

- **manifest** là phần tử gốc, khai báo namespace XML **android**.
- **application** chứa thiết lập phạm vi ứng dụng, chẳng hạn tên hiển thị và theme.
- **activity** khai báo một thành phần giao diện Android.
- **intent-filter** mô tả loại intent mà thành phần có thể nhận; bộ lọc **MAIN + LAUNCHER** giúp Activity được nhận diện là điểm mở ứng dụng.
- **android:exported** chỉ ra thành phần có thể được gọi từ ngoài ứng dụng hay không theo cơ chế Android. Với một Activity làm launcher, cần cho phép hệ thống khởi chạy bằng intent phù hợp.

**android:allowBackup="false" trong ví dụ chỉ là một lựa chọn minh họa**, không phải chính sách áp dụng cho mọi dự án hoặc một công tắc đủ để giải quyết mọi vấn đề sao lưu. Chính sách sao lưu/khôi phục còn phụ thuộc phiên bản Android, cấu hình backup và yêu cầu dữ liệu; cần thiết kế và kiểm thử riêng cho sản phẩm thực.

### 4.1. Những thành phần có thể khai báo

| Thẻ | Vai trò |
| --- | --- |
| **activity** | Điểm tương tác giao diện hoặc màn hình được hệ thống khởi chạy |
| **service** | Thành phần cung cấp công việc/dịch vụ trong các điều kiện cho phép; không tự đảm bảo chạy nền vô hạn |
| **receiver** | Nhận broadcast phù hợp điều kiện hệ thống và chính sách đăng ký |
| **provider** | Cung cấp quyền truy cập dữ liệu qua hợp đồng ContentProvider |
| **uses-permission** | Khai báo quyền mà ứng dụng yêu cầu trong phạm vi phù hợp |
| **uses-feature** | Công bố phụ thuộc vào tính năng phần cứng/phần mềm; có thể ảnh hưởng khả năng phân phối |
| **meta-data** | Cung cấp cấu hình bổ sung cho thành phần hoặc SDK |
| **queries** | Khai báo phạm vi tương tác/truy vấn ứng dụng khác theo chính sách package visibility khi cần |

Không có nghĩa ứng dụng nào cũng cần đủ bốn loại component. Với dự án dùng Jetpack Compose, ứng dụng có thể có một Activity chứa nhiều màn hình điều hướng, thay vì khai báo một Activity cho từng màn hình.

### 4.2. Quyền truy cập trong manifest và lúc chạy

Khai báo quyền trong manifest **không luôn đồng nghĩa quyền đã được cấp**. Nhiều quyền nhạy cảm cần yêu cầu khi chạy, phải giải thích rõ mục đích và xử lý trường hợp từ chối hoặc thu hồi.

Ví dụ nếu ứng dụng thực sự dùng camera trực tiếp:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application>
        <!-- Các thành phần ứng dụng được cấu hình tại đây -->
    </application>
</manifest>
~~~

**required="false"** thể hiện ứng dụng không bắt buộc phải có phần cứng camera trong tình huống giả định, ví dụ vẫn cho nhập phiếu không có ảnh hoặc chọn ảnh từ nguồn khác. Nếu camera thật sự là điều kiện cốt lõi, lựa chọn required và hành vi khi không có camera phải thống nhất với yêu cầu sản phẩm.

Không nên yêu cầu quyền toàn bộ thư viện chỉ để người dùng chọn một ảnh nếu bộ chọn ảnh hệ thống có thể đáp ứng bằng cơ chế quyền hẹp hơn. Thiết kế quyền phụ thuộc **API thực sự dùng và phiên bản Android**, không chỉ tên tính năng hiển thị trên màn hình.

### 4.3. exported, intent filter và bề mặt bảo mật

Với các thành phần có intent filter, nhiều phiên bản Android mới yêu cầu khai báo **android:exported** rõ ràng; đó cũng là quyết định an toàn quan trọng:

- Thành phần dùng nội bộ thường không nên bị ứng dụng khác gọi nếu không có nhu cầu.
- Activity launcher cần cho phép launcher hệ thống mở qua intent tương ứng.
- Provider, Service và Receiver có thể đòi kiểm soát thêm bằng permission, authority và kiểm tra dữ liệu đầu vào.

Không mở exported một cách máy móc để “build khỏi lỗi”. Phải xác nhận ứng dụng khác có thật sự cần gọi thành phần hay không, và kiểm tra đầu vào do bên ngoài gửi.

### 4.4. Quyền notification và công việc nền

Ứng dụng có thể cần khai báo notification permission theo phiên bản Android và xin quyền ở thời điểm thích hợp; chi tiết phụ thuộc Android API mà ứng dụng chạy. Công việc nền có thể sử dụng WorkManager hoặc cơ chế nền tảng khác theo loại công việc, chịu ràng buộc về pin và quyền.

**Khai báo Service trong manifest không khiến ứng dụng có quyền chạy vô hạn ở nền.** Những cơ chế đặc biệt như foreground service có loại, quyền, thông báo và điều kiện kích hoạt tương ứng với phiên bản Android; cần chọn đúng theo mục đích thực tế.

## 5. Manifest merger: bản build không chỉ đọc một manifest

Khi ứng dụng có nhiều module, dependency hoặc source set, bản manifest cuối cùng thường được **ghép từ nhiều nguồn**. Ví dụ:

~~~text
app/src/main/AndroidManifest.xml
app/src/debug/AndroidManifest.xml
core/storage/src/main/AndroidManifest.xml
manifest của SDK/thư viện phụ thuộc
                 |
                 v
             Manifest Merger
                 |
                 v
        Merged Manifest của build variant
~~~

Thứ tự ưu tiên và quy tắc ghép phụ thuộc source set, build type, product flavor và loại thư viện. Không nên giả định mọi khai báo trong thư viện sẽ ghi đè khai báo của ứng dụng; Android Gradle Plugin có cơ chế ưu tiên và các quy tắc hợp nhất cụ thể.

**Ví dụ lỗi:** một thư viện tự khai báo quyền không phù hợp hoặc một Activity bị trùng attribute. Để xử lý:

1. Mở công cụ **Merged Manifest** trong Android Studio ở đúng build variant.
2. Xác định nguồn khai báo và quy tắc nào tạo kết quả cuối.
3. Kiểm tra lại mục đích nghiệp vụ trước khi loại bỏ hoặc thay đổi thuộc tính.
4. Chỉ dùng namespace **tools** và các marker như **tools:node** hoặc **tools:replace** khi đã hiểu sự khác biệt và tác động.
5. Build và kiểm thử lại biến thể liên quan; đừng sửa manifest library của bên thứ ba trong thư mục cache một cách thủ công.

Ví dụ về marker trong manifest của module có ưu tiên phù hợp:

~~~xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <application
        android:allowBackup="false"
        tools:replace="android:allowBackup" />
</manifest>
~~~

**Đoạn này chỉ minh họa cú pháp một quy tắc giải quyết xung đột.** Việc ép thay thế allowBackup không nhất thiết phù hợp; chỉ làm khi hiểu chính sách backup, nguồn manifest đang xung đột và quy tắc ưu tiên áp dụng cho bản build.

Điểm quan trọng: **source manifest không phải lúc nào cũng giống merged manifest được đóng gói**. Khi kiểm tra quyền, exported, provider hoặc SDK bên thứ ba, phải xem kết quả cuối của đúng biến thể.

## 6. res/: tài nguyên được biên dịch và truy cập qua R

Android phân loại tài nguyên theo thư mục con dưới **src/main/res/**. Hệ thống build tạo bảng định danh để mã truy cập thông qua lớp **R**.

| Thư mục tài nguyên | Chứa gì? | Cách sử dụng |
| --- | --- | --- |
| **values/strings.xml** | Chuỗi giao diện | **R.string...**, gọi getString hoặc API resource của Compose |
| **values/colors.xml** | Giá trị màu | **R.color...** hoặc cơ chế theme phù hợp |
| **values/themes.xml** | Style/theme XML | Áp dụng theme giao diện hoặc cấp ứng dụng |
| **drawable/** | Vector drawable, XML drawable, ảnh phù hợp | **R.drawable...** |
| **mipmap-.../** | Thường dùng cho biểu tượng launcher theo mật độ | **R.mipmap...** |
| **layout/** | File layout XML cho hệ thống View | **R.layout...**, inflate bằng View API |
| **menu/** | Cấu trúc menu XML | **R.menu...** |
| **xml/** | XML cấu hình như file paths hoặc network security config | **R.xml...** |
| **raw/** | File thô cần ID tài nguyên | **R.raw...**, mở qua Resources |
| **font/** | Phông chữ đóng gói dưới dạng resource | **R.font...** hoặc API tương ứng |

Một ứng dụng **Jetpack Compose** xây dựng phần lớn UI bằng Kotlin nên có thể không dùng layout XML, nhưng vẫn thường sử dụng strings, hình ảnh, icon, màu, XML cấu hình và tài nguyên đa ngôn ngữ. Không loại bỏ res chỉ vì dùng Compose.

### 6.1. Ví dụ strings.xml và Kotlin

File **app/src/main/res/values/strings.xml**:

~~~xml
<resources>
    <string name="app_name">Field Inspection</string>
    <string name="inspection_title">Phiếu kiểm tra thiết bị</string>
    <string name="pending_sync">Chờ đồng bộ</string>
    <string name="saved_locally">Đã lưu trên thiết bị</string>
    <string name="photo_count">Đã thêm %1$d ảnh</string>
</resources>
~~~

Sử dụng trong Activity:

~~~kotlin
val title = getString(R.string.inspection_title)
val countLabel = getString(R.string.photo_count, 2)
~~~

Với Jetpack Compose:

~~~kotlin
@Composable
fun PendingSyncLabel() {
    Text(text = stringResource(id = R.string.pending_sync))
}
~~~

Ví dụ Compose giả định project đã thêm Compose runtime/UI/material và import cần thiết. Đối với localization, **không nối cứng các mảnh câu** theo thứ tự ngôn ngữ; nên dùng resource có placeholder đúng kiểu để trình dịch thay đổi trật tự từ khi cần.

### 6.2. Qualifier: resource theo điều kiện thiết bị

Android có thể chọn biến thể resource theo những đặc điểm như ngôn ngữ, chế độ tối, độ rộng màn hình và mật độ:

~~~text
res/
  values/
    strings.xml
  values-vi/
    strings.xml
  values-night/
    colors.xml
  values-sw600dp/
    dimens.xml
  drawable/
    illustration.xml
  drawable-hdpi/
    logo.png
  drawable-xhdpi/
    logo.png
~~~

Ví dụ:

- **values/**: tài nguyên mặc định; phải đầy đủ cho các cấu hình không có bản chuyên biệt.
- **values-vi/**: chuỗi tiếng Việt; cần cùng tên resource cho những giá trị được dịch.
- **values-night/**: cấu hình phù hợp chế độ tối nếu app dùng.
- **values-sw600dp/**: tài nguyên theo chiều rộng nhỏ nhất phù hợp nhóm màn hình lớn.
- **drawable-hdpi/** và **drawable-xhdpi/**: ảnh raster cho các mật độ khác nhau.

Android lựa chọn resource theo thứ tự các qualifier được hỗ trợ. Tên và cấu trúc thư mục phải tuân quy ước Android; tùy tiện tạo folder **res/images/** không tự biến nó thành loại resource hợp lệ.

**Ví dụ bản tiếng Việt**:

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <string name="app_name">Kiểm tra hiện trường</string>
    <string name="pending_sync">Chờ đồng bộ</string>
</resources>
~~~

Với những resource chưa khai báo trong **values-vi/**, Android có thể dùng bản fallback thích hợp từ **values/**. Cần kiểm thử nhiều ngôn ngữ và cỡ chữ, tránh lỗi tràn giao diện hoặc chuỗi bị bỏ sót.

### 6.3. Tên resource, ID và phạm vi module

Resource thường được truy cập bằng tên biên dịch:

~~~kotlin
R.string.app_name
R.drawable.illustration
R.xml.network_security_config
~~~

Nếu một file đặt sai tên hoặc resource tham chiếu không tồn tại, build có thể thất bại. Android có quy tắc tên tài nguyên chặt chẽ; nên dùng chữ thường, số và dấu gạch dưới theo quy ước loại resource.

Trong dự án nhiều module, namespace của từng module ảnh hưởng lớp R tương ứng. Không nên tự giả định resource của thư viện lúc nào cũng truy cập qua R của module app trong mọi cấu hình AGP. Tổ chức public API của thư viện hoặc import R thích hợp để phụ thuộc được thể hiện rõ.

## 7. assets/ và res/raw/: khi nào chọn?

Cả hai có thể dùng để đóng gói dữ liệu không phải mã nguồn, nhưng cách truy cập khác nhau.

| Thuộc tính | **res/raw/** | **assets/** |
| --- | --- | --- |
| Cách gọi | Qua resource ID, ví dụ **R.raw.sample_data** | Qua đường dẫn tương đối trong AssetManager |
| Cấu trúc thư mục | Tuân quy định resource, thường dùng tên đơn giản | Có thể chứa cây thư mục theo nhu cầu |
| Lựa chọn theo qualifier | Có thể dùng cơ chế resource phù hợp khi tổ chức theo quy tắc | Không được chọn tự động bằng resource qualifier |
| Phù hợp với | Tệp dữ liệu nhỏ, cần tham chiếu bằng resource ID | Tập tài liệu, HTML tĩnh, JSON, mô hình/dữ liệu theo đường dẫn |

Ví dụ truy cập:

~~~kotlin
// Tệp: res/raw/sample_catalog.json
val rawInput = resources.openRawResource(R.raw.sample_catalog)
rawInput.use { input ->
    // Đọc input theo định dạng tài liệu
}

// Tệp: assets/help/usage.html
val assetInput = assets.open("help/usage.html")
assetInput.use { input ->
    // Đọc dữ liệu từ AssetManager
}
~~~

**Tài nguyên đóng gói không phải nơi lưu dữ liệu người dùng có thể sửa.** Nếu nhân viên điền phiếu khi mất mạng, không được ghi trực tiếp ngược vào **res/** hoặc **assets/** trong APK rồi nghĩ rằng dữ liệu sẽ được giữ. Dữ liệu thay đổi cần kho lưu runtime như database hoặc thư mục tệp riêng của ứng dụng.

Như vậy, các tệp catalog có thể được đóng gói trong assets/raw để khởi tạo; bản nháp phiếu phải được lưu trong kho ứng dụng có cơ chế ghi/đọc và migration rõ ràng.

## 8. Mã nguồn Kotlin/Java: bố trí theo trách nhiệm

Một dự án Kotlin có thể tách package theo lớp kiến trúc hoặc theo tính năng. Ví dụ theo tính năng kết hợp một lớp nghiệp vụ:

~~~text
app/src/main/java/com/example/fieldinspection/
  MainActivity.kt
  InspectionApplication.kt
  feature/
    inspection/
      InspectionScreen.kt
      InspectionViewModel.kt
      InspectionUiState.kt
  domain/
    Inspection.kt
    ValidateInspection.kt
  data/
    InspectionRepository.kt
    local/
      InspectionDao.kt
      InspectionDatabase.kt
    remote/
      InspectionApi.kt
    sync/
      SyncCoordinator.kt
      InspectionWorker.kt
  platform/
    camera/
      CameraAdapter.kt
    permissions/
      PermissionController.kt
~~~

Các tên trên chỉ là **sơ đồ định hướng**. Dự án thực không bắt buộc có class Application riêng; có thể dùng interface repository trong domain thay vì data; hoặc chia các package thành module Gradle khi quy mô/ràng buộc yêu cầu.

### 8.1. Tách UI, nghiệp vụ và truy cập hệ thống

Một hướng xử lý:

~~~mermaid
flowchart TD
    A["Người dùng bấm Hoàn tất"] --> B["InspectionScreen / ViewModel"]
    B --> C["ValidateInspection use case"]
    C --> D{"Phiếu hợp lệ?"}
    D -->|Không| E["UI hiển thị trường cần sửa"]
    D -->|Có| F["Repository lưu bản nháp + outbox"]
    F --> G["Yêu cầu SyncCoordinator thử đồng bộ"]
    G --> H["WorkManager / cơ chế Android phù hợp"]
    H --> I["Gọi backend, nhận xác nhận"]
    I --> J["Cập nhật trạng thái trong DB"]
    J --> B
~~~

Không nên nhét toàn bộ kiểm tra dữ liệu, ghi database và gọi mạng vào một Activity. Activity/ViewModel chủ yếu giữ trách nhiệm liên quan đến trạng thái màn hình và phối hợp use case. Các quy tắc nghiệp vụ có thể được kiểm thử độc lập mà không khởi chạy giao diện.

### 8.2. File Kotlin thuộc package nào?

Ví dụ một lớp trong thư mục **domain/**:

~~~kotlin
package com.example.fieldinspection.domain

data class Inspection(
    val deviceId: String,
    val notes: String,
    val photoIds: List<String>
)

fun validateInspection(value: Inspection): List<String> {
    val errors = mutableListOf<String>()

    if (value.deviceId.isBlank()) {
        errors += "Thiếu mã thiết bị"
    }
    if (value.photoIds.size > 3) {
        errors += "Một phiếu chỉ cho phép tối đa 3 ảnh"
    }
    return errors
}
~~~

Đoạn code này không dùng Android SDK nên unit test có thể chạy trên JVM hoặc phần mã dùng chung phù hợp. Trái lại, code gọi **android.content.Context**, camera hoặc WorkManager cần được đặt trong phần ứng dụng/adapter dành cho Android.

### 8.3. Android Application khác với Application layer

Lớp **android.app.Application** (nếu khai báo) là một component ứng dụng do Android quản lý, có vòng đời cụ thể. Từ **application layer** trong kiến trúc phần mềm lại nói về các use case phối hợp nghiệp vụ. Hai khái niệm có tên gần giống nhưng **khác vai trò**.

Không mặc định lưu mọi trạng thái nghiệp vụ trong đối tượng Application vì tiến trình Android vẫn có thể bị hệ thống kết thúc. Bản nháp, hàng đợi gửi và thông tin cần khôi phục phải được ghi vào nguồn bền vững phù hợp.

## 9. Source set: main, test, androidTest và debug

Một module Android có thể có nhiều **source set**. Mỗi source set tổ chức code, resource và manifest cho một loại build hoặc kiểm thử.

~~~text
app/src/
  main/
    AndroidManifest.xml
    java/
    res/
  test/
    java/
  androidTest/
    java/
  debug/
    AndroidManifest.xml
    java/
    res/
  release/
    res/
~~~

| Source set | Công dụng |
| --- | --- |
| **main** | Mã và resource dùng chung cho các bản build |
| **test** | Local unit test, thường chạy trên JVM máy phát triển |
| **androidTest** | Instrumented test cần môi trường Android |
| **debug** | Thành phần chỉ dành cho build type debug, ví dụ cấu hình log thử nghiệm |
| **release** | Thành phần dành cho build type release |
| **product flavor** | Source set cho từng biến thể nghiệp vụ/kênh, nếu dự án cấu hình flavor |

Tên đường dẫn **src/debug/** chỉ có ý nghĩa khi build type debug tồn tại, tương tự source set theo flavor đòi cấu hình flavor phù hợp. Khi có cùng resource hoặc lớp ở nhiều source set, Gradle/AGP có quy tắc ưu tiên và hợp nhất; trường hợp trùng lớp có thể gây lỗi biên dịch thay vì tự động ghi đè.

### 9.1. Unit test và instrumented test khác nhau

**Local unit test** chạy tương đối nhanh, thích hợp cho tính toán và quy tắc nghiệp vụ không phụ thuộc Android runtime. **Instrumented test** có thể truy cập môi trường Android, phù hợp kiểm tra Activity, SQLite/Room, UI hoặc tích hợp hệ thống.

Ví dụ các tệp:

~~~text
app/src/test/java/com/example/fieldinspection/
  InspectionValidationTest.kt

app/src/androidTest/java/com/example/fieldinspection/
  InspectionScreenTest.kt
~~~

Với lỗi về lifecycle, camera, quyền, tác vụ nền và lưu dữ liệu sau khi hệ thống kết thúc tiến trình, unit test thuần không đủ. Cần bổ sung kiểm thử tích hợp/emulator và thiết bị thật khi hành vi phần cứng/OS quyết định kết quả.

## 10. Build type, product flavor và build variant

**Build type** thường phân biệt cách build như debug/release. **Product flavor** (nếu khai báo) biểu diễn những dòng sản phẩm hoặc môi trường ứng dụng khác nhau. **Build variant** là tổ hợp hợp lệ của build type với flavor (và các flavor dimension nếu có).

Ví dụ dự án có hai flavor **demo** và **production**, cùng hai build type **debug** và **release**:

| Flavor | Build type | Variant thường thấy | Mục đích |
| --- | --- | --- | --- |
| demo | debug | demoDebug | Kiểm thử luồng mẫu |
| demo | release | demoRelease | Bản demo đóng gói phát hành thử khi phù hợp |
| production | debug | productionDebug | Debug logic sản phẩm với cấu hình an toàn |
| production | release | productionRelease | Ứng dụng phân phối chính thức |

Ví dụ source set có thể mở rộng thành **src/demo/** hoặc **src/demoDebug/** theo quy ước AGP. Khi có nhiều flavor dimension, tên và tổ hợp variant phụ thuộc cấu hình thực tế.

**Không đưa token, mật khẩu hay khóa bí mật thật vào build config, source set hoặc resource** chỉ vì đó là bản release. Dữ liệu đóng gói trong APK/AAB có thể bị phân tích. Cấu hình endpoint có thể khác theo môi trường, còn bí mật máy chủ phải được giữ ở phía máy chủ hoặc hệ thống cấp phát bí mật phù hợp.

### 10.1. Vì sao cần kiểm tra đúng variant?

Một lỗi chỉ xuất hiện ở release có thể đến từ:

- Quy tắc shrink/obfuscation và resource shrinking nếu bật.
- Khác biệt cấu hình endpoint hoặc tính năng.
- Manifest hợp nhất khác với debug.
- Chữ ký, cấu hình phân phối và quyền.
- SDK bên thứ ba được bật hoặc tắt theo variant.

Do đó, build debug chạy ổn chưa đủ chứng minh release hoạt động. Phải kiểm tra chính **merged manifest, resource, log và binary của variant cần phát hành**.

## 11. Quá trình biên dịch từ source đến APK/AAB

Có thể hình dung pipeline:

~~~mermaid
flowchart TB
    A["settings.gradle.kts + build.gradle.kts"] --> B["Gradle xác định module, dependency và variant"]
    C["Kotlin/Java source"] --> D["Compiler và D8/R8 theo cấu hình"]
    E["res/ + manifest + assets/"] --> F["Resource processing + Manifest merger"]
    B --> D
    B --> F
    D --> G["Đóng gói và ký theo build configuration"]
    F --> G
    G --> H["APK dùng để cài đặt"]
    G --> I["AAB cho luồng phân phối hỗ trợ App Bundle"]
~~~

Các công cụ và bước chi tiết có thể thay đổi theo phiên bản AGP, Gradle và loại build. Bản chất vẫn là giải quyết phụ thuộc, xử lý source/resource/manifest, tạo mã thực thi và đóng gói theo cấu hình.

**APK** là một loại gói có thể cài lên thiết bị Android tương thích. **Android App Bundle (AAB)** là định dạng xuất bản để kênh phân phối phù hợp tạo các gói cài đặt tối ưu; không nên coi một file AAB giống hệt APK trực tiếp cài trên mọi thiết bị.

### 11.1. Chạy build và kiểm thử

Các lệnh ví dụ khi đứng tại thư mục root dự án Android:

~~~bash
# macOS/Linux
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest
./gradlew :app:lintDebug

# Khi thiết bị Android/emulator phù hợp đã sẵn sàng:
./gradlew :app:connectedDebugAndroidTest

# Tạo App Bundle release (cấu hình signing/phát hành phải hợp lệ):
./gradlew :app:bundleRelease
~~~

Trên Windows PowerShell, dùng wrapper tương ứng:

~~~powershell
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:testDebugUnitTest
.\gradlew.bat :app:lintDebug
~~~

Các tác vụ có thể thay đổi tên khi module, variant hoặc plugin được cấu hình khác. Nếu dự án nhiều module, phải chỉ rõ đường dẫn task và variant cần chạy. Thực hiện theo output của Gradle và Android Studio, không giả định mọi lệnh đều có trong mọi loại module.

### 11.2. Đọc lỗi build theo lớp

| Thông báo lỗi điển hình | Lớp nguyên nhân cần kiểm tra |
| --- | --- |
| Không resolve được plugin | Plugin repository, version, mạng và Gradle tương thích |
| Không resolve được dependency | Repository, tọa độ thư viện, version, mạng |
| Namespace chưa khai báo | Cấu hình module Android và phiên bản AGP |
| Manifest merger failed | Khai báo trùng/xung đột giữa main, variant và library |
| Resource linking failed | XML, tên resource, qualifier hoặc tham chiếu thiếu |
| Unresolved reference: R | Lỗi resource, namespace/import hoặc cấu hình source set |
| Class/metadata version mismatch | Phiên bản Kotlin/AGP/dependency không tương thích |
| Duplicate class | Hai dependency/module kéo cùng lớp hoặc cấu hình sai |
| App cài lên máy nhưng crash | Lỗi runtime, quyền, khởi tạo, component hoặc API không tương thích |

Khi lỗi resource gây không sinh được R, việc đổi import R mà không sửa XML thường chỉ làm mất thời gian. Hãy đọc **lỗi gốc đầu tiên có ý nghĩa** trong output build, kiểm tra source và Gradle configuration liên quan trước khi thử dọn cache.

## 12. Tích hợp SDK và thư viện bên thứ ba

Dự án có thể sử dụng **Android SDK gốc** để làm việc với Activity, permission, notification, file, camera và networking; **Android Jetpack** cho architecture, Compose, Room, WorkManager; và SDK của bên thứ ba như dịch vụ phân tích hoặc push.

Một dependency thường được khai báo trong Gradle:

~~~kotlin
dependencies {
    // Mã ví dụ về ý định phụ thuộc, cần thay bằng tọa độ
    // và phiên bản tương thích từ version catalog/dự án:
    implementation(libs.androidx.core.ktx)
    implementation(project(":core:storage"))
}
~~~

Các alias như **libs.androidx.core.ktx** chỉ có hiệu lực nếu catalog định nghĩa chúng. Tệp **libs.versions.toml** hoặc cơ chế quản lý version tương đương giúp nhóm chốt phiên bản và đánh giá cập nhật có kiểm soát. Không copy một dependency từ ví dụ mà không kiểm tra quyền sở hữu, phiên bản, giấy phép và khả năng tương thích.

### 12.1. Một thư viện có thể thêm gì vào app?

Android library có thể đóng góp:

- Các lớp Kotlin/Java và native binaries tương thích.
- Resource như icon, string, XML cấu hình.
- Khai báo trong manifest, ví dụ provider, service, permission hoặc metadata.
- Plugin, code generation và những tác vụ build liên quan.

Vì vậy, thêm một SDK không chỉ làm tăng số dòng dependencies. Nó có thể thay đổi **merged manifest, quyền, dung lượng gói, chính sách bảo mật, khả năng kiểm thử và hành vi khi phát hành**.

Khi thêm thư viện camera, quảng cáo, analytics hoặc push, cần kiểm tra quyền được ghép, dữ liệu thu thập, cấu hình SDK, thành phần exported và chính sách phân phối áp dụng.

### 12.2. implementation và api

Trong module library, hai cấu hình dependency hay gặp:

- **implementation:** dependency dùng trong nội bộ module, thông thường không có ý định công bố như một phần API biên dịch của module cho bên sử dụng.
- **api:** công bố dependency cần thiết cho những module phụ thuộc ở cấp API biên dịch.

Chọn **api** khi public API của module thực sự phơi bày kiểu từ dependency đó và cần module sử dụng nhìn thấy. Không chuyển tất cả dependency sang api chỉ để “hết lỗi”, vì làm rộng bề mặt phụ thuộc, có thể tăng thời gian biên dịch và ràng buộc kiến trúc.

## 13. AndroidManifest, source set và resource trong luồng một tính năng

Giả sử nhóm làm ứng dụng kiểm tra thiết bị có các chức năng: xem danh sách máy, chụp ảnh lỗi, ghi phiếu khi offline và tự thử đồng bộ khi điều kiện cho phép.

| Thành phần công việc | Tệp hoặc khu vực thường phụ trách |
| --- | --- |
| Mở màn hình ứng dụng | MainActivity.kt, UI Compose/View và Activity trong manifest |
| Tên ứng dụng, chuỗi trạng thái | res/values/strings.xml và locale resources |
| Icon, hình ảnh tĩnh | res/drawable hoặc mipmap theo mục đích |
| Xử lý quy tắc phiếu | Kotlin domain/use case |
| Truy cập camera | Adapter camera kết hợp SDK và xin quyền |
| Khai báo quyền camera nếu API sử dụng cần | AndroidManifest.xml và nhánh xin quyền khi chạy |
| Lưu phiếu cục bộ | Repository, Room/SQLite hoặc cơ chế tương đương |
| Lưu ảnh nhân viên chụp | Thư mục tệp runtime thuộc quyền ứng dụng, không ghi vào res |
| Hàng đợi đồng bộ | Database/outbox và coordinator |
| Yêu cầu công việc nền | WorkManager hoặc API Android phù hợp |
| Kiểm tra UI và quyền | androidTest trên emulator/thiết bị thật |
| Kiểm tra quy tắc phiếu | test unit trên JVM |

### 13.1. Luồng từ yêu cầu đến mã và resource

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant UI as MainActivity / UI
    participant D as Use case
    participant C as Camera adapter
    participant DB as Local DB
    participant W as WorkManager
    participant S as Backend
    U->>UI: Chọn chụp ảnh
    UI->>C: Yêu cầu chụp/chọn ảnh hợp lệ
    C-->>UI: ID ảnh cục bộ hoặc lý do thất bại
    U->>UI: Hoàn tất phiếu khi offline
    UI->>D: Lưu phiếu
    D->>DB: Ghi phiếu + outbox
    DB-->>UI: Đã lưu cục bộ
    UI-->>U: Chờ đồng bộ
    UI->>W: Yêu cầu thử đồng bộ
    Note over W: Hệ điều hành có thể trì hoãn
    W->>S: Gửi với ID thao tác ổn định
    S-->>W: Xác nhận hoặc lỗi
    W->>DB: Ghi kết quả thực tế
    DB-->>UI: Trạng thái thay đổi
~~~

Đường đi minh họa này cho thấy **Gradle project structure không tự quyết định kiến trúc nghiệp vụ**, nhưng các ranh giới mã, tài nguyên, manifest và SDK được đặt đúng vị trí sẽ giúp chức năng có thể kiểm thử và bảo trì.

### 13.2. Đừng suy ra “đã đồng bộ” từ WorkManager

Khi **WorkManager** nhận yêu cầu làm việc, điều đó không có nghĩa máy chủ đã xác nhận phiếu. Trạng thái cần phân biệt:

1. Đã lưu trên thiết bị.
2. Đang chờ cơ hội gửi.
3. Đang gửi hoặc xác minh.
4. Đã đồng bộ sau xác nhận phù hợp từ máy chủ.
5. Lỗi cần thử lại, lỗi xác thực hoặc xung đột cần xử lý.

Hàng đợi và dữ liệu phải có nơi lưu bền vững, vì Android có thể kết thúc tiến trình hoặc thay đổi lịch chạy nền theo điều kiện thiết bị. Không giữ các trạng thái quan trọng chỉ trong một biến của Activity.

## 14. Quy tắc tổ chức dự án để dễ bảo trì

### 14.1. Tách ranh giới module có ý nghĩa

Một dự án đang phát triển có thể cân nhắc:

~~~text
:app                 # khởi tạo, điều hướng và ghép các module
:core:domain         # quy tắc nghiệp vụ ít phụ thuộc nền tảng
:core:data           # repository, nguồn dữ liệu và đồng bộ
:core:designsystem   # UI components/resource dùng chung trong Android
:feature:inspection  # màn hình và luồng kiểm tra thiết bị
:feature:history     # lịch sử phiếu
~~~

Chỉ thêm module khi tính tái sử dụng, thời gian build, quyền sở hữu mã hoặc nhu cầu kiểm thử cho thấy lợi ích đủ lớn. Một app nhỏ có thể để các phần trong package của :app rồi tách sau; tránh đa module hóa chỉ theo thói quen.

### 14.2. Không đặt dữ liệu nhạy cảm trong resource và mã nguồn

**res/**, **assets/** và các hằng số được đóng vào APK/AAB có thể bị phân tích. Không lưu khóa bí mật máy chủ, mật khẩu, token hay dữ liệu khách hàng thật trong những vị trí ấy. Địa chỉ endpoint test và cờ tính năng cũng phải được phân biệt rõ với production; secrets phía máy chủ nên được giữ ở hạ tầng và cấp phát theo hợp đồng an toàn.

Khi ứng dụng cần lưu phiên hoặc bí mật trên thiết bị, sử dụng cơ chế bảo vệ thích hợp như giải pháp dùng Android Keystore để bảo vệ khóa, kết hợp kho dữ liệu theo thiết kế bảo mật. Lưu ý **Keystore là nơi quản lý khóa**, không phải nơi thay thế mọi loại cơ sở dữ liệu ứng dụng.

### 14.3. Dọn build và cache có chủ đích

Nếu Gradle báo lỗi, tìm nguyên nhân ở source, manifest, dependency, API level hoặc cấu hình plugin trước. Không nên xóa mọi thư mục build/cache hoặc sửa wrapper tùy tiện, vì có thể làm mất dấu nguyên nhân lỗi và kéo dài thời gian build.

Khi cần làm sạch để xác nhận lỗi trạng thái build, lệnh như **:app:clean** có thể hữu ích, nhưng chỉ sau khi đã ghi nhận log lỗi và hiểu ảnh hưởng của thao tác. Không sửa trực tiếp output trong **app/build/** vì thay đổi sẽ bị mất ở lần build tiếp theo.

## 15. Quy trình làm việc khi thêm một màn hình hoặc tính năng

Ví dụ muốn bổ sung màn hình “Lịch sử phiếu kiểm tra”:

1. **Xác định yêu cầu:** hiển thị danh sách phiếu, phân biệt phiếu chờ đồng bộ và đã xác nhận.
2. **Chọn vị trí mã:** package UI của tính năng hoặc module feature nếu kiến trúc cần.
3. **Bổ sung dữ liệu:** repository/use case truy vấn danh sách; bảo đảm dữ liệu offline được hiểu đúng.
4. **Tạo resource:** chuỗi tên màn hình, trạng thái rỗng, lỗi, icon; dùng strings.xml để hỗ trợ dịch.
5. **Kiểm tra manifest:** nếu chỉ là destination trong một Activity/Compose navigation, thường không cần Activity mới; nếu tạo component mới phải xem khai báo phù hợp.
6. **Bổ sung dependency có kiểm soát:** ưu tiên thư viện đã có; tránh thêm SDK lớn cho yêu cầu nhỏ.
7. **Viết kiểm thử:** unit cho lọc/sắp xếp, UI test cho danh sách và nhãn trạng thái, device test cho khôi phục dữ liệu.
8. **Kiểm tra các variant:** debug, release hoặc flavor có liên quan; đặc biệt resource và merged manifest.
9. **Kiểm tra trước phát hành:** lỗi runtime, quyền, resource bản địa hóa, truy cập dữ liệu, cấu hình signing và phiên bản SDK mục tiêu.

### Checklist trước khi đưa thay đổi vào nhánh chính

- [ ] File được đặt trong đúng module và package.
- [ ] Không thêm phụ thuộc SDK từ mã nghiệp vụ thuần.
- [ ] Manifest không khai báo component hoặc permission dư thừa.
- [ ] Resource có bản mặc định và bản dịch cần thiết; không hardcode câu hiển thị.
- [ ] Dữ liệu người dùng được lưu runtime, không ghi vào resource đóng gói.
- [ ] Các source set và variant liên quan được build/test.
- [ ] Bản debug và release không chứa secret.
- [ ] Kiểm tra tình huống không mạng, quyền bị từ chối, ứng dụng bị gián đoạn nếu tính năng liên quan.

## 16. Những nhầm lẫn phổ biến

**“Dự án Android chỉ có thư mục app.”** Nhiều dự án có một module ứng dụng, nhưng Gradle cho phép có thư viện, feature và module dùng chung nếu cần.

**“Manifest là nơi lập trình mọi màn hình.”** Manifest khai báo Android component; điều hướng Compose hoặc XML fragment không nhất thiết cần một Activity trong manifest cho mỗi màn hình.

**“Đã khai báo quyền camera thì người dùng tự động cho phép.”** Các quyền nhạy cảm có quy trình runtime và điều kiện khác nhau theo API. Phải có luồng xin quyền và xử lý từ chối.

**“namespace và applicationId là một.”** Chúng có thể trùng trong dự án mới nhưng phục vụ mục đích khác nhau. Đổi applicationId sau phát hành có thể tạo danh tính ứng dụng mới.

**“Tệp trong res có thể sửa để lưu phiếu.”** Resource là dữ liệu đóng gói tại build; dữ liệu người dùng phải lưu ở kho runtime.

**“Mỗi Kotlin file trong thư mục java là code Java.”** Android Studio thường tạo thư mục java cho source set, nhưng file Kotlin vẫn có thể nằm trong đó.

**“Thêm dependency chỉ ảnh hưởng code import.”** Thư viện Android có thể thêm manifest/resource, quyền, component và thay đổi bản build.

**“Build debug thành công thì release chắc chắn đúng.”** Các build type có thể khác manifest, obfuscation, signing, resource và chính sách.

**“Có WorkManager là app được chạy nền vô hạn.”** Android quản lý thời điểm/các điều kiện thực thi. Chấp nhận yêu cầu lập lịch không phải xác nhận dữ liệu đã gửi thành công.

**“Android Studio và Android SDK là một.”** IDE hỗ trợ workflow, SDK cung cấp các API và công cụ nền tảng; Gradle/AGP phối hợp quá trình build.

## 17. Bài tập thực hành

### Bài tập 1 — Đọc cấu trúc thư mục

Cho tình huống một ứng dụng Kotlin có Activity, dữ liệu danh sách thiết bị tĩnh dạng JSON, biểu mẫu kiểm tra và bản nháp ngoại tuyến. Hãy xác định vị trí hợp lý cho:

1. MainActivity và UI của phiếu.
2. File tên ứng dụng tiếng Việt.
3. File JSON dùng khởi tạo danh mục.
4. Phiếu do người dùng tự tạo khi không có mạng.
5. AndroidManifest và cấu hình quyền camera.
6. Unit test kiểm tra số ảnh hợp lệ.

### Bài tập 2 — Giải thích cấu hình Gradle

Một project có **compileSdk = 35**, **minSdk = 26**, **targetSdk = 35**, **namespace = com.example.inspection** và **applicationId = com.company.inspection**. Hãy giải thích năm giá trị này. Nếu lập trình viên thêm lời gọi chỉ có từ API mới hơn minSdk, cần làm gì? Nếu đổi applicationId thành com.company.newinspection trước khi phát hành bản cập nhật, có rủi ro gì?

Các API level ở đây là **giả định của bài tập**, không đại diện yêu cầu phát hành hiện hành.

### Bài tập 3 — Tìm nguồn quyền trong merged manifest

Ứng dụng không khai báo một quyền trong manifest của :app, nhưng file merged manifest cuối cùng lại chứa quyền ấy. Hãy mô tả quy trình kiểm tra nguồn, đánh giá quyền có cần thiết không và cách xử lý có kiểm soát. Vì sao không nên chỉ sửa file trong cache của thư viện?

### Bài tập 4 — Thiết kế module

Một dự án đã có 20 màn hình, hai nhóm phụ trách phần phiếu kiểm tra và quản lý tài sản, cùng một module dùng chung dữ liệu ngoại tuyến. Đề xuất cách chia module vừa đủ; đánh đổi giữa dependency, tốc độ build, test và khả năng chia sẻ UI/resource. So sánh với giữ một module :app cho dự án nhỏ.

### Bài tập 5 — Kiểm thử nguồn dữ liệu

Người dùng chụp ảnh, điền phiếu rồi đóng ứng dụng khi không có mạng. Hãy liệt kê những phần cần lưu runtime, những chuỗi/hình ảnh có thể đóng gói trong res, những component cần manifest, và những test phải chạy trên thiết bị Android.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** MainActivity và UI trong src/main/java hoặc kotlin theo package phù hợp; tên ứng dụng trong res/values-vi/strings.xml và có bản mặc định res/values; JSON khởi tạo có thể để assets hoặc res/raw; phiếu phát sinh phải ở database/tệp runtime; manifest ở src/main; test quy tắc ở src/test.

**Bài 2.** compileSdk quyết định API biên dịch; minSdk là API tối thiểu; targetSdk ảnh hưởng hành vi tương thích; namespace gắn với lớp sinh và tên module; applicationId là danh tính app. API mới cần kiểm tra phiên bản/cách thay thế; đổi applicationId có thể khiến hệ thống xem đó là ứng dụng khác.

**Bài 3.** Kiểm tra Merged Manifest của đúng variant, xem nguồn library và quy tắc merger; đánh giá tính cần thiết/bảo mật, sau đó thay đổi phụ thuộc hoặc dùng công cụ merger có kiểm soát. Sửa cache không bền và sẽ mất ở lần tải/build tiếp theo.

**Bài 4.** Có thể cân nhắc :app, :feature:inspection, :feature:assets, :core:data, :core:domain và :core:ui nếu những phần có ranh giới, nhu cầu test và nhóm sở hữu rõ. Số module không phải KPI; dự án nhỏ chỉ cần các package trong :app vẫn hợp lý.

**Bài 5.** Ảnh người dùng, phiếu, hàng đợi đồng bộ và trạng thái xác nhận cần kho runtime; strings, icon tĩnh vào res. Manifest chỉ khai báo quyền/component cần thiết. Kiểm thử quyền camera, lưu qua restart, mạng gián đoạn, gửi trùng, background scheduling và dữ liệu trên máy chủ.

</details>

## Tổng kết

Một dự án Android được tổ chức quanh **Gradle project, module, source set, AndroidManifest.xml, resource và mã nguồn Kotlin/Java**. Gradle/AGP kết hợp những thành phần này theo variant để tạo bản build có thể kiểm thử và phát hành. Hiểu sự khác nhau giữa **namespace, applicationId, SDK level**, giữa **res và dữ liệu lưu runtime**, cũng như cơ chế **manifest/resource merging** giúp bạn tìm đúng nơi để thay đổi và chẩn đoán lỗi. Cách tổ chức có trách nhiệm còn tạo nền tảng để ứng dụng xử lý quyền, vòng đời, lưu trữ ngoại tuyến và tác vụ nền một cách ổn định trước khi mở rộng sang nhiều module hoặc đánh giá giải pháp đa nền tảng cho Android/iOS.
