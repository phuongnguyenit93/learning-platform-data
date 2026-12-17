# Phân biệt namespace, applicationId, versionCode và versionName

## 1. Vì sao phải phân biệt bốn thuộc tính?

Trong dự án Android viết bằng **Kotlin và Jetpack Compose**, bạn có thể bắt gặp bốn thuộc tính này nằm gần nhau trong tệp `app/build.gradle.kts`: **`namespace`**, **`applicationId`**, **`versionCode`** và **`versionName`**. Chúng không cùng một mục đích:

| Thuộc tính | Câu hỏi nó trả lời | Ví dụ | Vai trò |
| --- | --- | --- | --- |
| `namespace` | Lớp `R` và những lớp do Android Gradle Plugin sinh ra nằm trong package nào? | `com.example.learning` | Tổ chức mã và tên của lớp được sinh khi build. |
| `applicationId` | Android và Google Play nhận diện **ứng dụng được cài** bằng ID nào? | `com.example.learning` | Danh tính ứng dụng, cập nhật và cài đặt song song. |
| `versionCode` | Phiên bản nào **mới hơn** theo thứ tự nội bộ? | `18` | Thứ tự bản phát hành, chống hạ cấp và quản lý upload. |
| `versionName` | Người dùng hoặc người kiểm thử đọc nhãn phiên bản nào? | `"1.4.2"` | Nhãn phiên bản mang ý nghĩa với con người. |

Một câu dễ nhớ: **namespace cho mã; applicationId cho app đã cài; versionCode cho thứ tự cập nhật; versionName cho nhãn hiển thị**.

Đây là kiến thức nền của chương **Cấu hình bản dựng** thuộc module **ANDROID_APPLICATION_DEVELOPMENT**. Khi phát triển màn hình bằng Jetpack Compose, điều phối trạng thái ViewModel và luồng dữ liệu, lưu tiến độ trong Room, đồng bộ offline qua WorkManager, kiểm thử trên thiết bị và phát hành Google Play, bạn cần chắc chắn mã nào đang chạy, ứng dụng nào được cài và phiên bản nào được cập nhật.

**Kết quả học tập:** sau bài này, bạn có thể giải thích sự khác nhau giữa bốn thuộc tính; dự đoán application ID/version thực của từng build variant; xác minh artifact trên thiết bị; và tránh lỗi thay đổi danh tính ứng dụng sau khi phát hành.

## 2. Đọc cấu hình Gradle Kotlin DSL

Giả sử ứng dụng học tập có module `app`, đã có plugin Android/Kotlin và các cấu hình SDK cần thiết. Phần trích từ **`app/build.gradle.kts`**:

~~~kotlin
android {
    namespace = "com.example.learning"

    defaultConfig {
        applicationId = "com.example.learning"
        versionCode = 18
        versionName = "1.4.2"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
        getByName("release") {
            // Dùng applicationId và versionName cơ sở.
        }
    }
}
~~~

Đây là **phần trích cấu hình**, chưa phải một build script có thể sử dụng độc lập. Dự án thực còn chứa `compileSdk`, `minSdk`, `targetSdk`, plugin, dependency, cấu hình ký... Cú pháp `build.gradle.kts` (Kotlin DSL) khác với `build.gradle` (Groovy DSL).

Từ cấu hình trên, Android Gradle Plugin tạo các giá trị có hiệu lực như sau:

| Thuộc tính | Variant `debug` | Variant `release` |
| --- | --- | --- |
| Namespace | `com.example.learning` | `com.example.learning` |
| Application ID cuối cùng | `com.example.learning.debug` | `com.example.learning` |
| Version code | `18` | `18` |
| Version name cuối cùng | `1.4.2-debug` | `1.4.2` |

**`applicationIdSuffix`** nối hậu tố vào định danh của app cho variant tương ứng; **`versionNameSuffix`** chỉ nối hậu tố vào nhãn phiên bản. Cả hai **không tự thay đổi `namespace` hoặc tăng `versionCode`**.

~~~mermaid
flowchart TD
    A["Gradle android block"] --> B["namespace<br/>com.example.learning"]
    A --> C["defaultConfig<br/>applicationId com.example.learning"]
    A --> D["versionCode 18<br/>versionName 1.4.2"]
    B --> E["Lớp R trong<br/>com.example.learning"]
    C --> F{"Build type"}
    F -->|"release"| G["App ID<br/>com.example.learning"]
    F -->|"debug + suffix"| H["App ID<br/>com.example.learning.debug"]
    D --> I["Nhãn release: 1.4.2<br/>Nhãn debug: 1.4.2-debug"]
~~~

Lưu ý: build thành công mới chứng minh artifact được tạo theo cấu hình; **chưa chứng minh** app đã cài đúng, chạy đúng, hoặc có thể phát hành qua Google Play.

## 3. `namespace`: tên package cho lớp sinh ra

`namespace` do Android Gradle Plugin (AGP) sử dụng để đặt package cho lớp **`R`** được sinh ra, giúp mã nguồn truy cập các tài nguyên của module.

~~~kotlin
android {
    namespace = "com.example.learning"
}
~~~

Ví dụ, một lớp ở package khác có thể dùng tài nguyên:

~~~kotlin
package com.example.learning.ui

import com.example.learning.R

fun logoId(): Int = R.drawable.ic_launcher_foreground
~~~

Khi tính năng tạo **`BuildConfig`** được bật, lớp `BuildConfig` của module cũng dùng namespace này. Tuy nhiên, không nên mặc định module nào cũng sinh `BuildConfig`: điều đó tùy cấu hình và phiên bản AGP.

### `namespace` khác với khai báo `package` trong Kotlin

Trong cùng module, bạn có thể có:

~~~kotlin
package com.example.learning.presentation

import androidx.lifecycle.ViewModel

class LessonViewModel : ViewModel()
~~~

Ở đây:

- `com.example.learning.presentation` là **package thật của lớp `LessonViewModel`**.
- `com.example.learning` trong `namespace` là package của **`R`** và các lớp sinh ra tương ứng.
- Hai chuỗi có thể khác nhau; `namespace` không tự đổi mọi dòng `package` trong mã Kotlin.

Android Developers khuyến nghị namespace gần với **package gốc của dự án**, còn các lớp triển khai có thể nằm trong package con như `.ui`, `.data`, `.domain`.

### Module thư viện cũng có `namespace`

Một module dùng `com.android.library` cần namespace cho mã và tài nguyên của thư viện. Thư viện Android thông thường **không có `applicationId` như module ứng dụng được cài độc lập**. Điều này cho thấy hai thuộc tính không thể thay thế nhau.

### Đổi `namespace` cần kiểm tra gì?

Giả sử đổi:

~~~kotlin
android {
    namespace = "com.example.learning.core"
}
~~~

Khi đó, những import `com.example.learning.R` phải điều chỉnh sang `com.example.learning.core.R`; các tham chiếu khác tới mã sinh ra cũng cần kiểm tra. Nếu đồng thời tổ chức lại source, cần rà soát tên component trong Manifest và đường dẫn class tương ứng.

**Đổi namespace không mặc nhiên làm app đã phát hành trở thành một app khác**, miễn là `applicationId` được khai báo rõ ràng, giữ nguyên và các điều kiện cập nhật khác vẫn đáp ứng.

## 4. `applicationId`: danh tính app trên thiết bị và Google Play

Khi cài ứng dụng, Android dùng **application ID cuối cùng** để xác định gói ứng dụng. Google Play cũng dùng ID này làm danh tính cho một app cụ thể.

~~~kotlin
android {
    defaultConfig {
        applicationId = "com.example.learning"
    }
}
~~~

Trong ví dụ ở mục 2, bản release có ID `com.example.learning`, còn bản debug có ID `com.example.learning.debug`. Hai ID này khác nhau nên **có thể cài song song** trên cùng thiết bị nếu các điều kiện cài đặt đều hợp lệ. Chúng được hệ thống coi là **hai ứng dụng**.

Ở runtime, Android API `context.packageName` cung cấp application ID có hiệu lực của variant đang chạy. Ví dụ màn hình Compose:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun AppIdLabel() {
    val appId = LocalContext.current.packageName
    Text(text = "Installed application ID: " + appId)
}
~~~

Nếu đang chạy bản debug trên, dòng hiển thị là:

~~~text
Installed application ID: com.example.learning.debug
~~~

Tên phương thức Android API có thể gọi giá trị này là **package name**, dù nó mô tả danh tính ứng dụng chứ không phải package của lớp Kotlin đang thực thi.

### Quy tắc đặt application ID

Application ID có dạng như tên package, nhưng bị ràng buộc chặt chẽ hơn: gồm **ít nhất hai thành phần cách nhau bởi dấu chấm**; mỗi thành phần bắt đầu bằng chữ cái; các ký tự tiếp theo hợp lệ thuộc chữ cái, chữ số hoặc dấu gạch dưới. Ví dụ `com.example.study` hợp lệ; `my-app` không phù hợp.

Không chọn ID tạm bợ cho app định đưa lên Google Play, vì thay đổi sau khi phát hành có hậu quả lớn.

### Vì sao phải giữ nguyên `applicationId` khi cập nhật?

Giả sử người học đã cài bản release `com.example.learning`. Nếu bạn tạo bản mới có ID `com.example.learning.v2`, Android và Google Play thường coi đó là **một ứng dụng khác**, không phải bản cập nhật đè lên app cũ.

Để cập nhật cùng một app thông thường cần:

1. Giữ **application ID cuối cùng** như bản đã phát hành.
2. Đáp ứng yêu cầu **danh tính ký** của bản cập nhật. Với Google Play App Signing, tuân thủ quy trình ký và quản lý khóa do Play quy định.
3. Sử dụng **`versionCode` tiến lên** theo quy tắc phân phối, cùng các điều kiện tương thích thiết bị và chính sách liên quan.

Hai APK cùng `applicationId` nhưng ký không tương thích có thể gây **`INSTALL_FAILED_UPDATE_INCOMPATIBLE`**. Một APK có version code thấp hơn bản đang cài thường bị ngăn hạ cấp. Vì vậy chỉ trùng ID chưa đủ để cập nhật thành công.

### Khác biệt với Manifest `package`

Trong AGP hiện đại, khai báo namespace ở **Gradle**. Khi Android build công cụ tạo final/merged manifest cho APK, thuộc tính **`package`** cuối cùng được đặt theo **application ID của variant**.

Vì vậy, khi bạn mở manifest **đã đóng gói** và nhìn thấy `package="com.example.learning.debug"`, đó là ID của ứng dụng debug, dù lớp `R` vẫn ở namespace `com.example.learning`.

### Tại sao nên khai báo `applicationId` rõ ràng?

Nếu không khai báo application ID riêng trong module ứng dụng, công cụ có thể lấy giá trị mặc định từ **`namespace`**. Khi đó, một thay đổi namespace trong lúc refactor có thể làm ID của app vô tình thay đổi. Với sản phẩm đã phát hành, hãy giữ **`applicationId` tường minh và ổn định**.

## 5. `versionCode`: số thứ tự phiên bản để cập nhật

`versionCode` là **số nguyên dương** dành cho so sánh phiên bản nội bộ. Ví dụ:

~~~kotlin
android {
    defaultConfig {
        versionCode = 18
    }
}
~~~

Khi phát hành bản mới, thông thường tăng lên `19`:

~~~kotlin
android {
    defaultConfig {
        versionCode = 19
        versionName = "1.5.0"
    }
}
~~~

Những nguyên tắc cần nhớ:

- Với cùng app, bản cập nhật mới thường phải có **`versionCode` cao hơn** bản đã cài/phân phối.
- Hệ thống Android sử dụng version code để giúp ngăn **hạ cấp** khi cài một APK có mã thấp hơn bản hiện tại.
- **Google Play không chấp nhận dùng lại một `versionCode` đã dùng cho một upload trước đó của app**. Quản lý các code đã sử dụng trên mọi track phát hành.
- Code không cần giống chuỗi người dùng nhìn thấy: `versionCode = 19` hoàn toàn có thể đi cùng `versionName = "2.0.0"`.
- Theo tài liệu Android Developers, Google Play đặt giới hạn tối đa cho `versionCode` là **2.100.000.000**.

Ví dụ thứ tự:

| Lần phát hành | `versionCode` | `versionName` | Ý nghĩa |
| --- | ---: | --- | --- |
| Bản 1 | 17 | `"1.4.1"` | Mã cơ sở |
| Bản 2 | 18 | `"1.4.2"` | 18 lớn hơn 17 |
| Bản 3 | 19 | `"1.5.0"` | 19 lớn hơn 18 |
| Bản thử lỗi | 18 | `"2.0.0"` | Nhãn trông mới nhưng code thấp hơn 19 |

Một quy trình CI/CD nghiêm túc cần quản lý version code theo cách tránh đụng độ giữa các nhánh hoặc các track. Không nên tự tăng bừa trong nhiều nơi rồi sử dụng lại code của một artifact đã upload.

### `versionCode` có phải Semantic Versioning?

Không. Đây là số nguyên nội bộ cho thứ tự phân phối; nó **không buộc** phải mã hóa ba thành phần major/minor/patch. Bạn có thể xây dựng quy ước chuyển từ version semantic sang số nguyên, nhưng phải kiểm tra tính **tăng đơn điệu, không trùng nhau và không vượt giới hạn Play**.

## 6. `versionName`: nhãn phiên bản dễ hiểu

`versionName` là **chuỗi**, thường dùng để hiển thị cho người dùng hoặc tester:

~~~kotlin
android {
    defaultConfig {
        versionName = "1.4.2"
    }
}
~~~

Một nhóm có thể sử dụng quy ước `major.minor.patch`, như `1.4.2` hoặc `2.0.0`, nhưng Android **không yêu cầu** `versionName` tuân thủ Semantic Versioning. Giá trị như `"2.0.0-beta1"` cũng có thể là nhãn hợp lệ theo quy trình nội bộ.

Điểm quan trọng: **`versionName` không quyết định thứ tự cập nhật**. Chỉ đổi nhãn từ `"1.4.2"` thành `"9.0.0"` mà không tăng version code không biến bản đó thành một bản phát hành mới hơn theo mã số.

Bạn có thể đặt hậu tố riêng cho debug:

~~~kotlin
buildTypes {
    getByName("debug") {
        versionNameSuffix = "-debug"
    }
}
~~~

Khi đó bản debug hiện `1.4.2-debug`, giúp người kiểm thử nhận ra phiên bản tương ứng qua ảnh chụp màn hình hoặc hộp thoại thông tin ứng dụng.

**Không nên so sánh chuỗi version name theo thứ tự chữ cái** để quyết định cập nhật: ví dụ `"1.10"` và `"1.9"` có thể bị sắp xếp sai khi so sánh như chuỗi.

## 7. Khi `namespace` và `applicationId` khác nhau

Mặc định, Android Studio thường đặt hai giá trị giống nhau; đây cũng là lựa chọn dễ quản lý nhất. Nhưng một ứng dụng đã phát hành có thể cần đổi tổ chức mã mà **không được thay đổi danh tính app**.

Ví dụ:

~~~kotlin
android {
    // Package chứa R và các lớp được build tools sinh ra.
    namespace = "com.example.academy"

    defaultConfig {
        // ID của app đã phát hành được giữ nguyên.
        applicationId = "com.example.learning"
        versionCode = 19
        versionName = "1.5.0"
    }
}
~~~

Sau khi build release:

| Kiểm tra | Giá trị |
| --- | --- |
| Package của lớp `R` | `com.example.academy.R` |
| Application ID cuối cùng | `com.example.learning` |
| Thuộc tính `package` trong manifest đã đóng gói | `com.example.learning` |
| Version code | 19 |
| Version name | `1.5.0` |

Mã Compose có thể nằm trong `package com.example.learning.ui` nhưng import `com.example.academy.R` nếu cần. Hai khái niệm hoàn toàn độc lập về mặt đặt tên.

**Cần kiểm tra khi đổi namespace:** import `R` và `BuildConfig` nếu có, các class được sinh ra, tên component trong manifest nếu đồng thời đổi package nguồn, và kết quả build. Không tự suy luận rằng mọi file Kotlin đã được di chuyển sang namespace mới.

Ứng dụng vẫn được Play nhận diện bằng **`com.example.learning`**, giả sử application ID cuối cùng giữ nguyên và các yêu cầu cập nhật khác đáp ứng.

## 8. Build variants và cài song song debug/release

Một dự án thường có hai **build type**: `debug` và `release`. Bạn cũng có thể bổ sung **product flavor** như `demo` và `full` để tạo nhiều variant từ cùng mã nguồn.

~~~kotlin
android {
    namespace = "com.example.learning"

    defaultConfig {
        applicationId = "com.example.learning"
        versionCode = 30
        versionName = "2.0.0"
    }

    flavorDimensions += "edition"

    productFlavors {
        create("demo") {
            dimension = "edition"
            applicationIdSuffix = ".demo"
            versionNameSuffix = "-demo"
        }
        create("full") {
            dimension = "edition"
        }
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
    }
}
~~~

**Các giá trị dự đoán:**

| Variant | Application ID cuối cùng | Version name | Version code |
| --- | --- | --- | ---: |
| `demoDebug` | `com.example.learning.demo.debug` | `2.0.0-demo-debug` | 30 |
| `demoRelease` | `com.example.learning.demo` | `2.0.0-demo` | 30 |
| `fullDebug` | `com.example.learning.debug` | `2.0.0-debug` | 30 |
| `fullRelease` | `com.example.learning` | `2.0.0` | 30 |

**Tất cả dùng cùng namespace** `com.example.learning`. Định danh khác nhau khiến chúng là các ứng dụng độc lập khi cài đặt trên thiết bị. Nếu hai variant dùng cùng ID, chúng không xuất hiện thành hai app riêng; bản cài có thể bị cập nhật hoặc bị chặn tùy chữ ký và version code.

Mỗi ứng dụng có application ID khác nhau trên Google Play phải được quản lý như một app riêng, với quy trình phát hành tương ứng. Đừng gắn suffix vào release đang có người dùng chỉ để “đặt tên cho đẹp”.

### Có nên tăng version code của mỗi bản debug?

Mã version code debug không nhất thiết tăng sau mọi lần build. Tuy nhiên, nếu tester đã cài phiên bản debug cùng ID với code cao hơn, cài bản code thấp hơn có thể bị từ chối. Đội cần quy ước quản lý code phù hợp cho debug, CI và release; tránh dùng version code quá cao tùy tiện rồi làm phức tạp chiến lược phát hành.

### Liên hệ với Room và WorkManager

Một app release và app `.debug` có ID khác nhau thường có **vùng dữ liệu riêng**, nên tiến độ đã lưu trong Room không tự xuất hiện ở bản debug. WorkManager cũng điều phối công việc thuộc từng ứng dụng riêng. Nếu bản thử nghiệm cần đồng bộ offline, hãy cấu hình dịch vụ môi trường và dữ liệu thử nghiệm riêng để tránh nhầm với production.

Các dịch vụ có cấu hình phụ thuộc application ID (ví dụ một số dịch vụ đăng nhập, push notification, deep link, FileProvider hoặc hệ thống backend) có thể cần đăng ký/config riêng cho `.debug`. Điều này phải kiểm tra theo dịch vụ thực tế đang dùng.

## 9. Xác minh artifact và bản đang chạy

Bốn thuộc tính có thể bị ảnh hưởng bởi build types, flavors hoặc logic cấu hình khác. Vì vậy, **xem `defaultConfig` thôi chưa đủ**: cần kiểm tra giá trị hiệu lực của variant đã build.

### Bước 1 — Chọn đúng variant

Trong Android Studio, mở công cụ **Build Variants**, chọn bản debug/release cần kiểm tra, rồi build. Trên Windows, từ thư mục gốc dự án:

~~~powershell
.\gradlew.bat :app:assembleDebug
~~~

Với release APK nếu dự án cấu hình được tác vụ build tương ứng:

~~~powershell
.\gradlew.bat :app:assembleRelease
~~~

Nếu dùng flavor, có thể dùng `:app:assembleDemoDebug`. Bản phát hành bằng **AAB** có thể được tạo bằng task `:app:bundleRelease` khi cấu hình phù hợp.

**Build thành công chưa đồng nghĩa đã cài app hoặc đã phát hành.**

### Bước 2 — Mở APK Analyzer

Trong Android Studio, mở **Build → Analyze APK** hoặc công cụ **APK Analyzer** và chọn APK tại đường dẫn thường gặp dưới `app/build/outputs/apk/`.

Quan sát:

1. **Application ID/package cuối cùng** trong manifest đã đóng gói;
2. **Version code** và **version name** thật của artifact;
3. Các package hoặc lớp được sinh nếu công cụ hiển thị và cần đối chiếu namespace.

Đừng chỉ dựa vào tên file APK hoặc tên thư mục variant; luôn kiểm tra **metadata bên trong artifact**.

### Bước 3 — Kiểm tra gói đang cài

Nếu máy đã có ADB và một thiết bị/emulator kết nối, có thể chạy:

~~~powershell
adb shell pm list packages com.example.learning
~~~

Ví dụ khi cài song song debug và release:

~~~text
package:com.example.learning
package:com.example.learning.debug
~~~

Xem thông tin chi tiết của bản debug:

~~~powershell
adb shell dumpsys package com.example.learning.debug
~~~

Định dạng output tùy phiên bản Android; tìm phần package và thông tin version. Nếu cần đối chiếu, đảm bảo thiết bị đang cài artifact **mới build**, tránh vô tình kiểm tra bản cũ.

### Bước 4 — Xác minh một lần cập nhật

Giả sử trên thiết bị đã có:

~~~text
applicationId = com.example.learning
versionCode   = 18
versionName   = 1.4.2
~~~

Bản release mới:

~~~text
applicationId = com.example.learning
versionCode   = 19
versionName   = 1.5.0
~~~

Bản mới có **cùng danh tính ứng dụng** và **version code cao hơn**. Nó có thể cập nhật bản cũ nếu chữ ký, yêu cầu thiết bị và các điều kiện triển khai hợp lệ.

Ngược lại:

- Chuyển `applicationId` thành `com.example.learning.next` → **app khác**;
- Giữ ID nhưng giảm code xuống `17` → **hạ cấp** trong trường hợp thông thường;
- Giữ code `18` nhưng đổi name thành `"9.0.0"` → **không tạo version code mới**; Google Play không cho dùng lại code đã upload.

## 10. Những nhầm lẫn thường gặp

| Nhận định hoặc triệu chứng | Diễn giải đúng / hướng xử lý |
| --- | --- |
| “Đổi namespace sẽ đổi tên app trên máy.” | Namespace quyết định package của mã `R`; tên hiển thị trên launcher thường do resource/label, ID đã cài do applicationId. |
| “Đổi package trong Kotlin đã đổi applicationId.” | Chưa chắc; kiểm tra ID trong `build.gradle.kts` và suffix của variant. |
| Compiler báo không tìm thấy `R` sau khi đổi namespace | Xem lại package/import `R`, tài nguyên và mã sinh ra; Gradle sync rồi build lại. |
| “Bản `2.0.0` luôn mới hơn bản `1.9.0`.” | Phân phối dựa vào version code, không dựa vào cách so sánh version name. |
| “Chỉ cần tăng versionName để update app.” | Cần version code tăng phù hợp, ID và chữ ký tương thích. |
| Bản debug cài đè release | Nếu cùng applicationId thì hệ thống xem là cùng app; thêm `applicationIdSuffix` khi thật sự muốn cài song song. |
| Báo `INSTALL_FAILED_VERSION_DOWNGRADE` | APK có version code thấp hơn bản đã cài; kiểm tra đúng artifact/variant và chiến lược tăng code. |
| Báo `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Có thể do chữ ký không tương thích với bản đang cài cùng ID; kiểm tra cấu hình ký trước khi cân nhắc gỡ app. |
| Play báo version code đã dùng | Chọn code mới theo quy trình phát hành; tránh dùng lại code từ track khác. |
| Build debug kết nối nhầm hệ thống production | Kiểm tra ID cuối cùng và các cấu hình dịch vụ/phụ thuộc môi trường. |

**Không gỡ ứng dụng chỉ để vượt lỗi cài đặt** nếu chưa kiểm tra dữ liệu quan trọng: gỡ app thường làm mất dữ liệu riêng của ứng dụng trên thiết bị, gồm cơ sở dữ liệu Room được lưu nội bộ.

## 11. Thực hành: tự tính giá trị và kiểm tra trên thiết bị

### Đề bài

Cho phần cấu hình Kotlin DSL sau (các phần plugin và SDK khác đã hợp lệ):

~~~kotlin
android {
    namespace = "com.example.study.core"

    defaultConfig {
        applicationId = "com.example.study"
        versionCode = 40
        versionName = "2.4.0"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".dev"
            versionNameSuffix = "-dev"
        }
    }
}
~~~

Hãy tự trả lời trước khi đọc phần đáp án:

1. Lớp `R` được sinh ra trong namespace nào?
2. Application ID và version name cuối cùng của `debug` là gì?
3. Application ID và version name cuối cùng của `release` là gì?
4. Một thiết bị đang cài bản release `com.example.study` với code `39`; bản release hiện tại có version code mới hơn không?
5. Một thiết bị khác đang cài bản release cùng ID với code `41`; bản code `40` là cập nhật tiến lên hay hạ cấp?
6. Đổi `namespace` thành `com.example.study.ui` nhưng **giữ nguyên `applicationId`** có làm đổi danh tính app cuối cùng không?
7. Chỉ đổi `versionName` thành `"3.0.0"` nhưng giữ code `40` có khiến Play xem như một code mới chưa từng upload không?

Dự đoán kết quả theo bảng:

| Thuộc tính | Debug (bạn tự điền) | Release (bạn tự điền) |
| --- | --- | --- |
| Namespace của `R` | ... | ... |
| Application ID | ... | ... |
| Version code | ... | ... |
| Version name | ... | ... |

Nếu có dự án thực tế, hãy tạo một bản cấu hình thử và build variant debug. Mở APK Analyzer, đối chiếu ID/version trong manifest đã đóng gói với những gì bạn dự đoán. Chỉ dùng dự án/bản thử nghiệm thích hợp để tránh đổi application ID của sản phẩm đã phát hành.

### Tự đối chiếu

1. Lớp `R` nằm trong **`com.example.study.core`**.
2. Debug: ID **`com.example.study.dev`**, name **`2.4.0-dev`**.
3. Release: ID **`com.example.study`**, name **`2.4.0`**.
4. **Có**, vì code **40 > 39**; việc cập nhật thực tế vẫn yêu cầu chữ ký và các điều kiện khác phù hợp.
5. **Hạ cấp**, vì **40 < 41**.
6. **Không**, nếu application ID cuối cùng vẫn `com.example.study`. Cần kiểm tra import `R`, mã sinh ra và các tham chiếu khác trong nguồn/manifest.
7. **Không**; version code vẫn là **40** và không thể dùng lại code đã upload lên Google Play cho cùng app.

Bảng đáp án:

| Thuộc tính | Debug | Release |
| --- | --- | --- |
| Namespace của `R` | `com.example.study.core` | `com.example.study.core` |
| Application ID | `com.example.study.dev` | `com.example.study` |
| Version code | `40` | `40` |
| Version name | `2.4.0-dev` | `2.4.0` |

## 12. Liên hệ kiểm thử, dữ liệu và phát hành

Khi dự án mở rộng, bốn thuộc tính giúp quản lý vòng đời ứng dụng:

- **Compose/ViewModel:** namespace gắn với những lớp Android được sinh; package của từng ViewModel hoặc màn hình có thể được tổ chức theo kiến trúc mà không cần đổi app ID đã phát hành.
- **Room:** một phiên bản cập nhật **cùng application ID** thường kế thừa vùng dữ liệu của ứng dụng qua quá trình cập nhật hợp lệ. Dù vậy, nếu schema database thay đổi, vẫn cần migration Room thích hợp. Bản debug dùng ID khác không tự dùng chung database với release.
- **WorkManager và offline:** công việc nền và dữ liệu đồng bộ thuộc phạm vi từng app được cài. Không giả định Worker ở bản `.debug` sẽ dùng chung hàng đợi với bản release.
- **Kiểm thử hiệu năng:** cần ghi lại variant, ID, version và cấu hình tối ưu khi so sánh kết quả; hiệu năng debug không tự đại diện cho release.
- **Google Play:** phải duy trì ID của app đã phát hành, đáp ứng cơ chế ký và sử dụng version code mới hợp lệ; version name giúp người dùng/đội QA nhận biết bản phát hành.

Một sản phẩm có thể **build thành công nhưng không thể phát hành như bản cập nhật** vì thay application ID hoặc tái sử dụng version code. Do đó cần kiểm tra metadata của artifact trước khi upload, bên cạnh việc chạy test trên thiết bị.

## 13. Ghi nhớ và tham khảo

~~~kotlin
android {
    namespace = "com.example.learning"

    defaultConfig {
        applicationId = "com.example.learning"
        versionCode = 19
        versionName = "1.5.0"
    }
}
~~~

- **`namespace`**: package của các lớp Android build tools sinh, nhất là `R`.
- **`applicationId`**: danh tính app trên thiết bị/Google Play; giữ nguyên khi cần cập nhật app đã phát hành.
- **`versionCode`**: số nguyên dùng cho thứ tự phát hành; tăng hợp lệ ở mỗi bản mới.
- **`versionName`**: nhãn dễ hiểu, không quyết định thứ tự cập nhật.

Tài liệu Android Developers chính thức:

1. [Configure the app module](https://developer.android.com/build/configure-app-module) — định nghĩa namespace, application ID và manifest cuối cùng.
2. [Version your app](https://developer.android.com/studio/publish/versioning) — version code, version name và quy tắc phát hành.
3. [Configure build variants](https://developer.android.com/build/build-variants) — build type, product flavor, hậu tố ID và nhãn version.
4. [Build your app from the command line](https://developer.android.com/studio/build/building-cmdline) — cách build các variant bằng Gradle Wrapper.
5. [Analyze your build with the APK Analyzer](https://developer.android.com/studio/debug/apk-analyzer) — xem artifact và manifest.

*Ghi chú:* tên menu, cách hiển thị và một số cấu hình AGP thay đổi theo phiên bản Android Studio. Khi dự án dùng version catalog hoặc convention plugin, nơi khai báo có thể khác, nhưng nguyên tắc quan trọng vẫn là **xác minh giá trị có hiệu lực của variant được build**.
