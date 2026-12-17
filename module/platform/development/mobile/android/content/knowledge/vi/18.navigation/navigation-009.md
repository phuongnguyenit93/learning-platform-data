# Xác minh Android App Links bằng liên kết tên miền

## 1. Tình huống: liên kết bài học phải mở đúng màn hình

Ứng dụng học tập Android viết bằng **Kotlin và Jetpack Compose** có trang web chia sẻ bài học. Một người dùng nhận được đường dẫn:

~~~text
https://learn.example.com/lesson/42
~~~

Khi nhấn liên kết, nếu ứng dụng đã cài và đã được Android xác minh là ứng dụng có quyền xử lý tên miền, người dùng mong đợi được đưa tới **Chi tiết bài học 42**, không phải màn hình chính. Nếu ứng dụng chưa cài, website vẫn nên có trang tương ứng để mở trong trình duyệt.

Đây là bài học thuộc chương **Điều hướng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Kotlin/Jetpack Compose, tổ chức màn hình với ViewModel và luồng dữ liệu, lưu dữ liệu Room, đồng bộ khi mất mạng qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

**Nhiệm vụ chính:** thiết lập, xác minh và kiểm thử **Android App Links** với bằng chứng từ **tên miền**, thay vì chỉ chứng minh rằng Activity có thể mở khi nhận một Intent.

**Mục tiêu học tập:**

1. Phân biệt URL web, deep link, custom URI scheme và **Android App Link đã xác minh**.
2. Cấu hình `android:autoVerify`, action/category/scheme/host/path trong manifest.
3. Tạo **Digital Asset Links** tại `https://host/.well-known/assetlinks.json`.
4. Đối chiếu **application ID** và **SHA-256 certificate fingerprint** của bản app thực sự được cài.
5. Dùng ADB kiểm tra trạng thái `verified`, ưu tiên mở liên kết và hành vi điều hướng.
6. Kết nối URL với màn Navigation Compose, ViewModel và nguồn bài học Room.
7. Phân tích debug/release/Play App Signing, Android 11/12+/15+ và các lỗi thường gặp.
8. Hoàn thành bài thực hành có ca lỗi, bước tái hiện và tiêu chí nghiệm thu.

> **Chú ý:** `learn.example.com` và `com.example.learning` là **domain và package minh họa**. Bài viết không sở hữu hay cấu hình domain này. Bạn chỉ có thể đạt kết quả xác minh thật sau khi thay chúng bằng **domain HTTPS do bạn kiểm soát**, application ID chính xác và fingerprint của chứng chỉ ký chính xác.

## 2. Android xác minh điều gì?

Một **deep link** đưa người dùng đến một màn hình hoặc nội dung cụ thể. Nhưng có nhiều cơ chế mở đường dẫn:

| Cơ chế | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Custom URI scheme | `learningapp://lesson/42` | Ứng dụng có thể đăng ký scheme riêng; không chứng minh quan hệ với website |
| HTTP(S) deep link thông thường | `https://learn.example.com/lesson/42` | Intent filter có thể nhận URL; hệ thống/trình duyệt vẫn có thể chọn ứng dụng khác |
| **Android App Link** | Cũng chính URL HTTPS ở trên | Android đã kiểm tra quan hệ **website ↔ app** bằng Digital Asset Links và chứng chỉ ký |
| Navigation Compose route | `lesson/42` | Là tuyến điều hướng **bên trong app**; không tự động xác minh domain |

App Links dựa trên một quan hệ tin cậy mà **website công bố**. Website cho phép một ứng dụng có **application ID** và **chứng chỉ ký** cụ thể mở URL thuộc tên miền của mình. Android tải tệp website, kiểm tra sự trùng khớp, rồi ghi kết quả domain verification.

**Cần tách ba kết quả:**

- **Intent filter khớp:** URL có scheme/host/path phù hợp, nên Activity có thể là ứng viên nhận Intent.
- **Domain verified:** Android đã xác minh thành công host với Digital Asset Links.
- **Mở đúng màn nội dung:** Android chuyển Intent vào app và Navigation Compose xử lý route/ID thành công.

Có thể xảy ra tình huống thứ nhất thành công nhưng hai bước sau thất bại. Vì vậy câu “bấm link mở được app” **chưa đủ để báo App Links verified**.

### Điều kiện phải cùng đúng

~~~mermaid
flowchart TD
    A["URL https://learn.example.com/lesson/42"] --> B{"Android có quyền mở bằng app?"}
    C["Manifest: VIEW + BROWSABLE + DEFAULT<br/>http/https + host/path + autoVerify"] --> B
    D["Website HTTPS:<br/>/.well-known/assetlinks.json"] --> B
    E["applicationId và SHA-256<br/>của app đã cài"] --> D
    B -->|"Đã verified và user policy cho phép"| F["MainActivity"]
    B -->|"Không chọn ứng dụng"| G["Trình duyệt / lựa chọn hệ thống"]
    F --> H["NavHost: lesson/{lessonId}"]
    H --> I["ViewModel: lessonId = 42"]
    I --> J["Room/Repository → UI bài học 42"]
~~~

Một App Link đã verified **không phải chứng cứ người dùng được quyền xem bài học**. Quyền đăng nhập, quyền truy cập nội dung và dữ liệu server vẫn phải được kiểm tra trong repository/tầng nghiệp vụ.

## 3. Chốt dữ liệu thử nghiệm: host, application ID, URL và certificate

Trước khi sửa code, viết ra một bộ dữ kiện cụ thể:

~~~text
Host website:          learn.example.com
URL bài học:           https://learn.example.com/lesson/42
URL tệp xác minh:      https://learn.example.com/.well-known/assetlinks.json
Application ID release: com.example.learning
Route Compose:         lesson/{lessonId}
ID bài học được chọn:  42
~~~

Ba giá trị cần phân biệt:

| Giá trị | Nơi xuất hiện | Ý nghĩa |
| --- | --- | --- |
| `learn.example.com` | URL, manifest, tên host của website | Domain được kiểm tra |
| `com.example.learning` | `applicationId` Gradle, `package_name` JSON, ADB package | Danh tính **bản ứng dụng được cài** |
| SHA-256 của **signing certificate** | `sha256_cert_fingerprints` JSON | Chứng minh app đã cài được ký bằng chứng chỉ được website chấp nhận |

**`namespace` của module Android không thay thế `applicationId`.** Hai giá trị có thể giống nhau trong một project đơn giản, nhưng App Links dùng **application ID thực** của APK được cài, bao gồm hậu tố debug/flavor nếu có.

Tên miền gốc và subdomain cũng không tự tương đương:

~~~text
learn.example.com       -- một host
www.learn.example.com   -- host khác
example.com             -- host khác
~~~

Nếu app xử lý URL của nhiều host độc lập, mỗi host phải có association hợp lệ tương ứng. Đừng tin rằng chuyển hướng trang web từ `www` về không `www` có thể thay thế bước xác minh từng hostname.

## 4. Khai báo App Links trong AndroidManifest.xml

Ví dụ một app single-Activity nhận đường dẫn `/lesson/`:

~~~xml
<!-- Trích đoạn nằm trong thẻ <application> của AndroidManifest.xml -->
<activity
    android:name=".MainActivity"
    android:exported="true">

    <!-- Có thể có intent filter MAIN/LAUNCHER riêng. -->

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />

        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />

        <data android:scheme="http" />
        <data android:scheme="https" />
        <data android:host="learn.example.com" />
        <data android:pathPrefix="/lesson/" />
    </intent-filter>
</activity>
~~~

Giải thích từng phần:

- `ACTION_VIEW`: yêu cầu xem tài nguyên theo URI.
- `DEFAULT` và `BROWSABLE`: các category cần thiết để link từ những ứng dụng bên ngoài được xử lý.
- `http` và `https`: các web scheme trong hướng dẫn Android App Links; tệp association **vẫn bắt buộc truy cập được qua HTTPS**.
- `host`: hostname mà Android sẽ xác minh.
- `pathPrefix="/lesson/"`: chỉ nhận URL có path bắt đầu bằng `/lesson/` theo quy tắc tĩnh.
- `autoVerify="true"`: yêu cầu Android thử xác minh website–app.
- `exported="true"`: cho phép Activity nhận Intent từ ngoài app; cần khai báo rõ trong các phiên bản Android target hiện đại.

Đây là **đoạn minh họa**, phải ghép vào manifest và application/activity có tên hợp lệ trong dự án. Tránh thêm bộ lọc web chồng chéo vào nhiều Activity trừ khi có quy tắc điều phối cụ thể, vì không nhất thiết có kết quả chọn Activity ổn định khi nhiều Activity match cùng URL.

### Cẩn thận với nhiều phần tử data

Các phần tử `<data>` trong cùng một `intent-filter` được Android kết hợp các thuộc tính để tạo phạm vi match, **không phải từng tuple tách biệt theo thứ tự dòng**. Nếu bạn cần hai nhóm scheme/host độc lập, hãy dùng **intent filter riêng** để tránh vô tình mở rộng tập URL app nhận.

Có thể khai báo nhiều host, nhưng trên thiết bị Android cũ, chỉ một host không xác minh được cũng có thể ảnh hưởng việc app được thiết lập làm mặc định. Đừng thêm host môi trường phát triển không thể truy cập công khai vào manifest production.

## 5. Website phải phục vụ Digital Asset Links

Bên sở hữu website cần tạo tệp đúng tên tại:

~~~text
https://learn.example.com/.well-known/assetlinks.json
~~~

Nội dung mẫu:

~~~json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.learning",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_REAL_SHA256_CERTIFICATE_FINGERPRINT"
      ]
    }
  }
]
~~~

**Không triển khai nguyên placeholder.** Giá trị `REPLACE_WITH_REAL_SHA256_CERTIFICATE_FINGERPRINT` là chuỗi chỉ dẫn, **không phải fingerprint xác minh được**. Phải thay bằng SHA-256 **của chứng chỉ ký thật**, thường có 32 cặp hex viết hoa phân cách bằng dấu hai chấm.

Các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `relation` | Quan hệ `delegate_permission/common.handle_all_urls` cho phép ứng dụng xử lý web link |
| `namespace` | `android_app` khi target là ứng dụng Android |
| `package_name` | Application ID cuối cùng của bản được cài |
| `sha256_cert_fingerprints` | Danh sách SHA-256 của các signing certificates được website chấp nhận |

Quan hệ `handle_all_urls` là tên quan hệ Digital Asset Links, **không có nghĩa app bắt buộc phải nhận tất cả path**. Phạm vi URL thực tế còn phụ thuộc manifest và các quy tắc bổ sung của Android 15+, nếu có.

### Kiểm tra hosting: các điều kiện bắt buộc

- **HTTPS** hợp lệ, chứng chỉ TLS được tin cậy.
- Chính xác đường dẫn `/.well-known/assetlinks.json` tại **host đã khai báo**.
- Tệp truy cập công khai, không cần đăng nhập, cookie hay token.
- Không có **HTTP 301/302 redirect**, kể cả chuyển sang `www` hoặc sang URL khác.
- Phản hồi hợp lệ, thông thường **HTTP 200** với `Content-Type: application/json`.
- JSON đúng cú pháp, đúng relation/package/certificate; không phải HTML do server lỗi trả về.
- Thiết bị Android kiểm thử có thể truy cập host qua mạng đang dùng.

Trong Windows PowerShell, có thể chạy:

~~~powershell
curl.exe -i --max-redirs 0 "https://learn.example.com/.well-known/assetlinks.json"
~~~

Thay domain minh họa bằng host có thật. Kiểm tra **mã HTTP, headers và body**, không chỉ nhìn việc trình duyệt tải được một trang. Không dùng `curl -L` để tự động đi theo redirect rồi kết luận rằng file gốc có thể xác minh.

Nếu có hai host `learn.example.com` và `www.learn.example.com`, hãy kiểm tra tệp tương ứng ở cả hai host. Một nội dung JSON đúng nhưng được đặt **sai hostname** vẫn không giải quyết được quan hệ của host trong manifest.

## 6. Xác định SHA-256 cho đúng bản app được cài

### 6.1. Debug và release có thể khác application ID

Ví dụ Gradle Kotlin DSL:

~~~kotlin
android {
    namespace = "com.example.learning"

    defaultConfig {
        applicationId = "com.example.learning"
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
        }
    }
}
~~~

| Build | Application ID trên máy | Website cần khai báo nếu muốn xác minh build này |
| --- | --- | --- |
| Release | `com.example.learning` | `package_name = com.example.learning` + release signing cert |
| Debug | `com.example.learning.debug` | `package_name = com.example.learning.debug` + debug signing cert |

**Hai giá trị khác nhau cả về package ID lẫn chứng chỉ ký** trong nhiều dự án. Nếu JSON chỉ có package release và chứng chỉ release, cài app debug rồi kiểm tra trạng thái domain không thể đạt đúng association cho debug.

### 6.2. Lấy fingerprint bằng công cụ dự án

Trong dự án Android có Gradle wrapper, dùng PowerShell:

~~~powershell
.\gradlew.bat signingReport
~~~

Tìm variant thực sự bạn cài, xem trường **SHA-256** và nguồn keystore. Có thể dùng `keytool` với một keystore mà bạn sở hữu:

~~~powershell
keytool -list -v -keystore "PATH_TO_SIGNING_KEYSTORE"
~~~

Đừng nhầm **fingerprint của certificate** với SHA-256 của tệp APK/AAB. Không đưa password keystore, khóa riêng, token Play Console hoặc secret CI vào tài liệu và log.

### 6.3. Google Play App Signing

Nếu phát hành qua **Google Play App Signing**, ứng dụng đến tay người dùng được Play ký bằng **app signing certificate**. Nó có thể **khác upload certificate** dùng khi bạn upload AAB.

Vì vậy, với bản cài từ Play (internal testing, closed testing hoặc production khi được Play ký), lấy fingerprint **App signing key certificate** trong Google Play Console. Không mặc định lấy fingerprint từ local upload keystore rồi gắn vào JSON production.

Trong cùng một dự án, bạn có thể phải kiểm tra:

1. APK debug do Android Studio ký.
2. APK release sideload do nhóm tự ký.
3. APK do Google Play phân phối/ký.

Chứng chỉ thực sự của mỗi bản cài mới quyết định fingerprint cần khớp.

### 6.4. Nhiều app hoặc nhiều cert

Digital Asset Links hỗ trợ nhiều statement cho những application ID khác nhau và nhiều fingerprints khi phù hợp. Với môi trường QA, có thể dùng domain staging riêng để tránh phải cấp quyền cho debug certificate trên domain production.

Không cho rằng một link đã verified với bản debug thì mặc nhiên verified với bản Google Play: hai bản có thể dùng certificate/application ID khác nhau.

## 7. Cấu hình Navigation Compose để nhận URL bài học

Một App Link verified chỉ đảm bảo đường URL có thể được giao cho ứng dụng. **Navigation Compose** còn phải map URL tới destination có ý nghĩa.

Ví dụ cho app single-Activity:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import androidx.navigation.navDeepLink

@Composable
fun LearningApp() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "lessons"
    ) {
        composable("lessons") {
            Text("Danh sách bài học")
        }

        composable(
            route = "lesson/{lessonId}",
            arguments = listOf(
                navArgument("lessonId") {
                    type = NavType.LongType
                }
            ),
            deepLinks = listOf(
                navDeepLink {
                    uriPattern =
                        "https://learn.example.com/lesson/{lessonId}"
                }
            )
        ) { entry ->
            val lessonId = entry.arguments?.getLong("lessonId")

            if (lessonId == null || lessonId <= 0L) {
                Text("Liên kết bài học không hợp lệ")
            } else {
                LessonDetailRoute(lessonId = lessonId)
            }
        }
    }
}

@Composable
fun LessonDetailRoute(lessonId: Long) {
    Text("Đang mở bài học " + lessonId)
}
~~~

Để gắn vào Activity, triển khai `setContent { LearningApp() }` trong một `ComponentActivity` hoặc host AndroidX tương thích đã được khai báo trong manifest.

Các bước khớp:

~~~text
https://learn.example.com/lesson/42
        |
        v
Android Intent filter: host learn.example.com, /lesson/
        |
        v
Navigation deepLink: /lesson/{lessonId}
        |
        v
NavType.LongType -> lessonId = 42
        |
        v
LessonDetailRoute(42)
        |
        v
ViewModel/Repository -> Room Flow -> Compose
~~~

**Cần cả hai nơi khai báo:** `deepLinks` trong `NavHost` không thay thế manifest; manifest verified cũng không tự sinh destination trong Compose Navigation.

### Cold start, warm start và onNewIntent

Kiểm tra riêng khi app **chưa chạy** và khi app **đang mở**. Navigation Compose có cơ chế xử lý deep link qua host/nav graph, nhưng app có launch mode đặc biệt hoặc tự xử lý `onNewIntent` cần đảm bảo intent mới được đưa đến `NavController.handleDeepLink(intent)` đúng một lần nếu framework không tự xử lý trường hợp đó.

Đừng gọi `navigate("lesson/42")` thủ công **và** `handleDeepLink(intent)` cho cùng một Intent, vì có thể tạo hai màn chi tiết trùng nhau. Với ứng dụng production, kiểm tra Back stack và behavior khi nhấn cùng URL hai lần.

### Không coi URL là dữ liệu đáng tin

Người dùng hoặc app khác có thể tạo URL sai như `/lesson/not-a-number`, `/lesson/-1` hay ID không tồn tại. Route phải validate ID và hiển thị lỗi phù hợp. Cần kiểm tra authentication/authorization trước khi hiển thị nội dung cần quyền. Một domain verified không cấp quyền truy cập dữ liệu riêng tư.

## 8. Dữ liệu màn bài học đi đâu sau khi mở liên kết?

Khi `lessonId=42` đã được trích xuất, **ViewModel** nên truy vấn dữ liệu từ repository thay vì dựa vào một object lớn được nhét vào URL.

Sơ đồ:

~~~mermaid
sequenceDiagram
    actor U as Người học
    participant R as Android Resolver
    participant N as NavHost
    participant VM as LessonViewModel
    participant DB as Repository + Room
    participant UI as Compose

    U->>R: Nhấn URL /lesson/42
    R->>N: App nhận ACTION_VIEW
    N->>VM: lessonId=42
    VM->>DB: observeLesson(42)
    DB-->>VM: Flow bài học và tiến độ
    VM-->>UI: StateFlow Loading/Content/Error
    UI-->>U: Chi tiết bài học 42
~~~

Mẫu ViewModel nhận ID từ argument:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

class LessonViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: LessonRepository
) : ViewModel() {

    val lessonId: Long =
        checkNotNull(savedStateHandle["lessonId"])

    // Có thể dùng lessonId để quan sát bài từ repository.
}
~~~

`LessonRepository` trong snippet là interface giả định của dự án, chưa phải class hoàn chỉnh. Cần ViewModel factory hoặc dependency injection gắn với đúng Navigation destination để `SavedStateHandle` nhận arguments tương ứng.

Các trạng thái đáng quan tâm:

| Tình huống | UI nên hiển thị |
| --- | --- |
| ID đúng, dữ liệu đang tải | Loading có nhãn dễ hiểu |
| Bài có trong Room | Nội dung đã lưu và tiến độ |
| Bài chưa có trong cache, có Internet | Tải mới với chính sách nghiệp vụ |
| Không có mạng, bài có cache | Nội dung cache với nhãn trạng thái rõ |
| Không có mạng, không có cache | Offline/thử lại, không hiện bài giả |
| ID không tồn tại hoặc lỗi format | Thông báo bài không hợp lệ/không tồn tại |
| Cần đăng nhập | Login, sau đó quay lại destination dự định khi hợp lệ |

**Room** lưu dữ liệu bền vững; **WorkManager** có thể đồng bộ tiến độ học khi mạng trở lại. Nhưng **WorkManager không tham gia xác minh domain**. Việc mở được App Link và việc đồng bộ dữ liệu là hai trách nhiệm khác nhau.

## 9. Phân biệt ba tầng kiểm thử

| Tầng | Công cụ | Bằng chứng đạt | Không chứng minh |
| --- | --- | --- | --- |
| **Hosting/association** | `curl.exe`, JSON validation | Tệp Digital Asset Links có mặt, đúng hostname, đúng relation/cert | Thiết bị Android đã ghi verified |
| **Domain verification** | `pm verify-app-links` + `pm get-app-links` | Android xác minh host thành công với app đã cài | Nội dung màn bài được xử lý đúng |
| **URL routing/UI** | Implicit ACTION_VIEW, nhấn link thực, Compose UI tests | URL dẫn tới đúng màn và bài 42 | Chỉ riêng màn mở được chưa bảo đảm host verified |

Điều cần tránh: mở Activity bằng **explicit intent** rồi coi đó là kết quả App Links.

Ví dụ:

~~~powershell
adb shell am start -n com.example.learning/.MainActivity
~~~

Tham số `-n` chỉ định component trực tiếp; nó có thể mở Activity **ngay cả khi không có bất kỳ file assetlinks.json nào**. Lệnh này chỉ kiểm tra khởi động Activity.

Ngược lại, kiểm thử URL bằng **implicit intent** nên để Android resolver tự quyết định app nào nhận link.

## 10. Các bước xác minh trên Android 12 trở lên bằng ADB

Những lệnh `pm set-app-links`, `pm verify-app-links` và `pm get-app-links` theo quy trình manual verification được hỗ trợ trên **Android 12 (API 31) trở lên**.

**Điều kiện ban đầu:** thiết bị QA có mạng và Google services/phương tiện xác minh phù hợp, app được cài, `adb devices` nhận thiết bị. Trong ví dụ, phải thay `com.example.learning` bằng **application ID đã cài thực tế**.

### Bước 1: kiểm tra ứng dụng có trên máy

~~~powershell
adb devices
adb shell getprop ro.build.version.release
adb shell pm path com.example.learning
~~~

Nếu `pm path` không cho đường dẫn APK, có thể bạn cài `com.example.learning.debug` nhưng đang kiểm tra release package.

### Bước 2: reset domain state trên thiết bị thử nghiệm

~~~powershell
adb shell pm set-app-links --package com.example.learning 0 all
~~~

Lệnh này đưa thiết bị về trạng thái phù hợp cho thử nghiệm xác minh lại. Chỉ chạy trên **máy QA**, vì nó có thể tác động tới association/lựa chọn hiện hành của app.

### Bước 3: yêu cầu Android verify lại

~~~powershell
adb shell pm verify-app-links --re-verify com.example.learning
~~~

Đây là **yêu cầu kiểm tra**, không có nghĩa domain trở thành verified tức thì. Android cần truy cập website qua mạng và xử lý bất đồng bộ. Hãy đợi vài phút nếu cần.

### Bước 4: đọc kết quả

~~~powershell
adb shell pm get-app-links com.example.learning
~~~

Ví dụ đầu ra **minh họa**, không phải kết quả đo thật:

~~~text
com.example.learning:
    ID: ...
    Signatures: [...]
    Domain verification state:
      learn.example.com: verified
~~~

`verified` là trạng thái mà người kiểm thử mong đợi khi xác minh domain bằng Digital Asset Links đã thành công.

| Trạng thái có thể xuất hiện | Diễn giải |
| --- | --- |
| `none` | Chưa ghi kết quả, có thể verifier chưa hoàn tất |
| `verified` | Domain đã được xác minh thành công |
| `approved` | Được phê duyệt cưỡng bức/thủ công, không chứng minh tự động verify thành công |
| `denied` | Bị từ chối cưỡng bức/thủ công |
| `migrated` / `restored` | Trạng thái di chuyển từ cơ chế cũ hoặc kết quả khôi phục |
| `legacy_failure` | Thất bại ở trình xác minh cũ; cần rà JSON/cert/host |
| Mã số từ `1024` trở lên | Mã lỗi theo verifier của thiết bị |

**Không tạo `approved` bằng một lệnh ép rồi báo verified PASS.** `approved` và `verified` có ý nghĩa khác nhau.

### Bước 5: kiểm tra ưu tiên của người dùng

~~~powershell
adb shell pm get-app-links --user cur com.example.learning
~~~

Kết quả bổ sung giúp kiểm tra app có đang **được phép mở supported links** cho người dùng hiện tại hay không. Nhiều thiết bị còn có trang **Settings → Apps → [app] → Open by default / Open supported links**; đường menu có thể khác theo ROM.

Một host có trạng thái verified không nhất thiết mở app ở **mọi** tình huống nếu người dùng đã tắt xử lý liên kết, có app khác đang được chọn hoặc hành vi trình duyệt không tạo implicit intent theo cách bạn tưởng.

### Bước 6: thử implicit URL

~~~powershell
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://learn.example.com/lesson/42"
~~~

Khác với `-n`, lệnh trên **không chỉ định component đích**, cho phép Android resolver quyết định ứng dụng phù hợp. Sau đó, quan sát màn và log để xác nhận route `lesson/42` được xử lý.

**Cần kiểm tra cả hai bằng chứng:** state `verified` trong ADB **và** hành vi URL đưa tới đúng màn hình. Một trong hai riêng lẻ chưa đủ để nghiệm thu end-to-end.

## 11. Kiểm thử nhấn liên kết thực và xử lý fallback

Ngoài ADB, nên tạo liên kết trong email, ứng dụng chat thử nghiệm hoặc trang QA do nhóm kiểm soát, rồi **nhấn thực tế**.

1. Mở một ứng dụng khác, nhấn `https://<domain-thật>/lesson/42`.
2. Nếu app đã cài và verified, kiểm tra màn Chi tiết bài 42 mở.
3. Nhấn Back, kiểm tra back stack hợp lý.
4. Thử khi app đang chạy nền và khi app chưa được khởi động.
5. Thử URL tới bài khác, chẳng hạn `/lesson/99`.
6. Thử khi chưa đăng nhập; người dùng cần được đưa tới login rồi trở lại bài định xem.
7. Thử khi mất mạng: bài đã lưu Room vẫn mở được theo chính sách offline-first.
8. Thử khi không cài app: URL phải có **trang web fallback** hợp lý.
9. Kiểm tra liên kết ngoài phạm vi `/lesson/` không bị đưa nhầm vào màn bài học.
10. Ghi **Android version, application ID, nguồn cài và trạng thái domain** vào báo cáo.

**Gõ URL vào thanh địa chỉ trình duyệt không phải lúc nào cũng giống nhấn một link từ ứng dụng khác.** Trình duyệt có thể giữ navigation trong tab. Vì vậy, khi báo lỗi, ghi chính xác thao tác tạo Intent, thay vì nói chung chung “mở link”.

## 12. Sự khác biệt theo phiên bản Android

### Android 11 trở xuống

Cơ chế App Links cũ có thể yêu cầu **tất cả các host** trong manifest liên quan đều xác minh được trước khi app trở thành handler mặc định. Một host demo hay host staging không còn hoạt động có thể ảnh hưởng toàn bộ kết quả. Vì thế không trộn host thử nghiệm với host production nếu không có chiến lược rõ ràng.

### Android 12 trở lên

Hệ thống có quy trình domain verification mới; **mỗi host có thể được xác minh độc lập**. Đây cũng là nhóm API level hỗ trợ lệnh manual verification trình bày ở mục 10.

Kết quả `none` có thể chỉ là verifier chưa làm xong. Hãy kiểm tra Internet, đợi kết quả, rồi mới kết luận nguyên nhân. Không suy ra rằng mọi hệ điều hành và OEM phản hồi trong một khoảng thời gian cố định.

### Android 15 trở lên: Dynamic App Links

Android 15 (API 35) bổ sung **Dynamic App Links**: có thể mô tả quy tắc match **path, query, fragment và exclusion** trong `assetlinks.json`. Trên thiết bị Android 15+ có **Google services** phù hợp, hệ thống có thể làm mới rule từ website theo lịch.

Điều cần nhớ:

- Đây là **tính năng tùy chọn**, không cần có để hiểu App Links cơ bản.
- **Dynamic rule không thể mở rộng ngoài phạm vi được manifest cho phép.** Nếu manifest chỉ nhận `/lesson/`, một rule server không thể tự làm app nhận `/course/`.
- Để thêm đường dẫn linh hoạt, nhóm có thể thiết kế manifest đủ rộng rồi dùng server rules thu hẹp phạm vi; nhưng phải kiểm tra tương thích với **Android 14 trở xuống**, nơi dynamic rules không được áp dụng đầy đủ.
- Một manifest quá rộng trên Android cũ có thể khiến app nhận nhiều URL hơn dự định; cần chính sách xử lý/điều hướng fallback đúng.
- Thay đổi file web có thể chưa được mọi thiết bị áp dụng ngay do cache/lịch verify; dùng quy trình re-verify trên QA khi thích hợp.

Trong phiên bản Android mới hơn, có thể có công cụ debug URL resolution bổ sung như `--debug-link` (khi OS/ADB hỗ trợ). Công cụ này hỗ trợ phân tích match nhưng **không thay thế việc đọc trạng thái domain verification**.

## 13. Bảng lỗi thường gặp và cách tìm nguyên nhân

| Triệu chứng | Điều nghi ngờ | Bước kiểm tra |
| --- | --- | --- |
| `get-app-links` trả `none` | Verifier chưa chạy xong, thiết bị không có Internet | Chờ, kiểm tra mạng và chạy re-verify |
| `legacy_failure` hoặc mã lỗi | JSON thiếu/sai, host sai, TLS/redirect, cert không khớp | Kiểm tra website trực tiếp và signing identity |
| URL vẫn mở browser | Host chưa verified hoặc người dùng chọn browser | `get-app-links` + `--user cur` |
| Browser báo website có JSON nhưng Android fail | Tệp nằm sau redirect hoặc yêu cầu login | `curl.exe -i --max-redirs 0` |
| App debug không verified | Dùng sai package/certificate | `signingReport` đúng variant; sửa staging JSON |
| Bản cài từ Play khác với bản sideload | Play app signing certificate khác key local | Xem fingerprint trong Google Play Console |
| Host `www` đã verified, host không `www` chưa | Mỗi hostname có quan hệ riêng | Kiểm tra cả hai đường tệp `assetlinks.json` |
| ADB `am start -n` mở app bình thường | Chỉ kiểm tra explicit component, không kiểm tra resolver | Dùng implicit `ACTION_VIEW` và domain state |
| Host verified nhưng hiện màn Home | Route Compose/argument không khớp, intent chưa được chuyển | Kiểm tra `navDeepLink`, `onNewIntent` và NavHost |
| Màn đúng nhưng bài trống | Repository/offline/auth/ID sai | Test ViewModel, Room cache và thông báo lỗi |
| Android 11 fail khi có nhiều host | Có host không có association hợp lệ | Rà từng host manifest |
| Android 15 dynamic path không hoạt động | Rule ngoài phạm vi manifest hoặc chưa được refresh | Kiểm tra manifest + JSON và phiên bản OS |
| URL có token bảo mật | Thiết kế link làm lộ secret qua chia sẻ/log/history | Không dùng URL verified để thay thế bảo mật nghiệp vụ |

### Quy trình chẩn đoán ngắn

~~~mermaid
flowchart TD
    A["Link mở browser hoặc sai màn"] --> B{"HTTP 200, HTTPS, JSON<br/>không redirect?"}
    B -->|"Không"| C["Sửa website/hosting"]
    B -->|"Có"| D{"Package + SHA-256<br/>khớp bản đã cài?"}
    D -->|"Không"| E["Sửa assetlinks / signing"]
    D -->|"Có"| F["Re-verify và get-app-links"]
    F --> G{"Host verified?"}
    G -->|"Không"| H["Rà manifest, kết nối, logs, host"]
    G -->|"Có"| I["Kiểm tra user policy<br/>và implicit URL"]
    I --> J{"Mở đúng bài?"}
    J -->|"Không"| K["Debug NavHost / route / ViewModel"]
    J -->|"Có"| L["PASS với bằng chứng end-to-end"]
~~~

## 14. Ma trận test end-to-end

| Ca | Môi trường | Hành động | Kết quả mong đợi |
| --- | --- | --- | --- |
| A1 | Android 12+, host verified | `pm get-app-links` | `verified` cho host đã khai báo |
| A2 | App installed, verified | Nhấn URL bài 42 từ app khác | App mở đúng Chi tiết bài 42 |
| A3 | App installed, verified | Nhấn URL bài 99 | App mở đúng Chi tiết bài 99 |
| A4 | App chưa cài | Nhấn URL | Website mở được qua browser |
| A5 | Host không verified | Nhấn implicit URL | Hành vi browser/system hợp lý, không giả định app mở |
| A6 | Host verified, user tắt Open supported links | Nhấn URL | Tuân theo lựa chọn của người dùng |
| A7 | App đang chạy | Nhấn cùng link hai lần | Không tạo hai màn không mong muốn |
| A8 | App chưa chạy | Nhấn URL | Cold start tới đúng bài |
| A9 | URL ngoài `/lesson/` | Nhấn URL khác | Không mở nhầm bài học |
| A10 | URL có ID sai/không tồn tại | Nhấn URL | Có thông báo lỗi, không crash |
| A11 | Chưa đăng nhập | Nhấn URL cần quyền | Login rồi tới đúng bài nếu được phép |
| A12 | Offline, Room có bài | Nhấn URL đã được verify trước đó | Hiển thị cache và trạng thái rõ |
| A13 | Offline, Room không có bài | Nhấn URL | Hiển thị Offline/Thử lại |
| A14 | Build debug suffix | Test host staging | JSON khớp application ID/cert debug |
| A15 | Bản Play ký | Test domain production | JSON khớp app signing certificate |
| A16 | Android 11 còn hỗ trợ | Test nhiều host | Không bị host phụ sai làm fail |
| A17 | Android 15+ dynamic | Test path included/excluded | Rule áp dụng đúng trong phạm vi manifest |
| A18 | Đổi locale, xoay, resize | Mở link rồi đổi cấu hình | ID và màn còn đúng; dữ liệu từ repository |

Ghi thông tin:

~~~text
Test case:
Ngày thử:
Android / API level:
Thiết bị và build variant:
Application ID thực:
Nguồn cài: Studio / APK / Play
Host, URL, SHA-256 source:
HTTP response của assetlinks.json:
pm get-app-links:
pm get-app-links --user cur:
Cách mở link: click / implicit ADB:
Destination + lessonId quan sát được:
PASS/FAIL, log và ảnh minh chứng phù hợp:
~~~

**Không công bố secret** trong log, ảnh chụp, URL hoặc báo cáo. Signing certificate fingerprint là dữ liệu nhận diện chứng chỉ công khai; **keystore private key** và mật khẩu là bí mật, không nên tiết lộ.

## 15. Thực hành: xác minh link và giải thích ca lỗi

### Đề bài

Bạn có môi trường minh họa:

~~~text
Website:         https://learn.example.com
URL bài học:     https://learn.example.com/lesson/42
Release ID:      com.example.learning
Debug ID:        com.example.learning.debug
Manifest path:   /lesson/
Navigation route: lesson/{lessonId}
Lesson ID:       42
~~~

**Ca 1 — Sai danh tính app:** máy QA cài debug app nhưng assetlinks chỉ khai báo release ID và fingerprint release. `get-app-links` của debug không báo `verified`. Hãy nêu nguyên nhân và cách sửa có kiểm soát.

**Ca 2 — Website redirect:** URL tệp trên `learn.example.com` trả 301 sang `www.learn.example.com`. Một công cụ có chế độ tự theo redirect vẫn nhận JSON hợp lệ. Điều đó có đủ để chứng minh App Links verification không?

**Ca 3 — Verified nhưng browser vẫn mở:** `get-app-links` hiển thị host `verified`, nhưng khi nhấn URL từ một app khác, trình duyệt được mở. Nêu hai bước tiếp theo trước khi sửa Navigation Compose.

**Ca 4 — Domain verified, sai màn:** implicit link đã vào app nhưng hiển thị màn danh sách, không phải bài 42. Chỉ ra những ranh giới cần kiểm tra, gồm cold/warm start.

**Ca 5 — Android 15 dynamic:** backend bổ sung rule `/course/7`, trong khi manifest chỉ nhận `/lesson/`. Vì sao chỉ sửa file web chưa đủ? Cần cân nhắc gì trên Android 14?

**Bài thực hành trên môi trường thật:** khi có domain staging do nhóm kiểm soát, chuẩn bị manifest và JSON với package/certificate chính xác; dùng `curl.exe` kiểm tra hosting; cài app; reset domain state trên máy QA Android 12+; re-verify; đọc `get-app-links` và nhấn liên kết thực; nộp bảng kết quả cùng bằng chứng.

### Tự đối chiếu

1. **Debug ID và debug signing certificate khác release.** Phải khai báo đúng application ID/fingerprint cho build debug trên host QA thích hợp hoặc cài đúng build release; không sửa Compose chỉ để chữa association sai.
2. **Không đủ.** Tệp cần được phục vụ trực tiếp qua HTTPS, không redirect, ở hostname mà manifest khai báo. Việc `curl -L` cuối cùng nhận JSON không chứng minh URL gốc đủ điều kiện.
3. Kiểm tra `pm get-app-links --user cur` và Settings **Open supported links**; sau đó dùng implicit `ACTION_VIEW` để phân biệt user policy/trình duyệt. Không dùng explicit `-n` làm chứng cứ verified.
4. Manifest/association đã qua; kiểm tra `navDeepLink`, route `lesson/{lessonId}`, argument `LongType`, xử lý Intent cold/warm và UI Loading/Error/Auth. Tránh reset NavHost hoặc xử lý Intent trùng.
5. Rule server không được **mở rộng ngoài phạm vi tĩnh trong manifest**. Cần điều chỉnh manifest hoặc chiến lược tương thích và kiểm thử Android 14 trở xuống, nơi dynamic rules chưa được áp dụng đầy đủ.

### Tự tính bảng chứng chỉ

| Bản được cài | Application ID | SHA-256 cần lấy từ đâu? |
| --- | --- | --- |
| Debug từ Android Studio | Có thể có `.debug` | Debug signing certificate của variant |
| APK release sideload | Release application ID | Certificate dùng ký APK đó |
| Bản từ Google Play | Release application ID | **Play App Signing certificate** |

**Kết luận:** Cùng một source code không chứng minh mọi bản cài sẽ verified. Cần khớp **tên miền + application ID + signing certificate** của từng bản cụ thể.

## 16. Tổng kết và tài liệu tham khảo

~~~text
URL https://learn.example.com/lesson/42
   |
   +-- AndroidManifest.xml
   |     autoVerify + VIEW/DEFAULT/BROWSABLE
   |     http/https + learn.example.com + /lesson/
   |
   +-- Website https://learn.example.com/.well-known/assetlinks.json
   |     relation: delegate_permission/common.handle_all_urls
   |     package_name: applicationId của app đã cài
   |     sha256_cert_fingerprints: signing certificate thực
   |
   +-- Android domain verifier: get-app-links = verified
   |
   +-- User policy và implicit web intent
   |
   +-- MainActivity / Navigation Compose
   |     lesson/{lessonId} -> lessonId=42
   |
   +-- ViewModel -> Room/Repository/Flow -> UI bài 42
~~~

**Bốn câu hỏi quyết định kết quả xác minh:**

1. **Manifest** có nhận đúng scheme, host, path và yêu cầu autoVerify không?
2. **Website** có phục vụ đúng `assetlinks.json` công khai bằng HTTPS, không redirect không?
3. **Package + certificate** trong JSON có khớp bản app thật đang cài không?
4. **Thiết bị** đã ghi `verified` chưa, người dùng có cho phép app mở supported links và UI có đi tới đúng nội dung không?

Đừng gộp **domain verification**, **intent resolution** và **navigation trong ứng dụng** thành một phép thử duy nhất.

Tài liệu tham khảo chính thức:

1. [About Android App Links](https://developer.android.com/training/app-links/about) — khái niệm và dynamic rules.
2. [Add Intent filters for App Links](https://developer.android.com/training/app-links/add-applinks) — scheme, host, path, `autoVerify` và tương thích phiên bản.
3. [Configure website associations and dynamic rules](https://developer.android.com/training/app-links/configure-assetlinks) — `assetlinks.json`, package và SHA-256.
4. [Verify App Links](https://developer.android.com/training/app-links/verify-applinks) — ADB reset, re-verify, `get-app-links` và trạng thái.
5. [Troubleshoot App Links](https://developer.android.com/training/app-links/troubleshoot) — redirect, chứng chỉ, lỗi domain.
6. [Android App Links codelab](https://developer.android.com/codelabs/android-app-links-introduction) — bài thực hành xác minh trên thiết bị.
7. [Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation) — deep link route và state điều hướng.
8. [Digital Asset Links](https://developers.google.com/digital-asset-links) — mô hình website–app association.
9. [Google Play App Signing](https://support.google.com/googleplay/android-developer/answer/9842756) — chứng chỉ ký phân phối qua Play.
10. [Android app architecture](https://developer.android.com/topic/architecture) — ViewModel, repository, Room, UI state.

*Ghi chú tích hợp:* Các snippet ở đây là mẫu học tập, không phải dự án Android standalone. Domain, application ID và fingerprint ở ví dụ là placeholder, không có phép xác minh thực tế nào được thực hiện trên `learn.example.com`. Khi ứng dụng phát hành, phải dùng domain do nhóm kiểm soát, JSON thật và signing certificate của đúng bản phân phối; kiểm thử các API level mục tiêu. Việc Content QA học thuật riêng của quy trình chưa được thực hiện ở bước viết này.
