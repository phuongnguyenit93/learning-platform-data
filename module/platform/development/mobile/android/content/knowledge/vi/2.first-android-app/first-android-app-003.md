# Đọc cấu trúc dự án Android: tìm mã nguồn, tài nguyên và cấu hình

Khi Android Studio tạo một ứng dụng mới, màn hình đầu tiên có thể chỉ hiển thị vài tệp. Tuy nhiên, dự án Android gồm nhiều phần cùng phối hợp: mã Kotlin xử lý hành vi, thành phần Jetpack Compose dựng giao diện, tài nguyên được hệ thống Android quản lý, tệp khai báo ứng dụng và các cấu hình để Gradle biên dịch. Biết **mỗi phần nằm ở đâu và được nối với nhau như thế nào** giúp bạn đọc dự án lạ, sửa đúng tệp và chẩn đoán lỗi nhanh hơn.

Bài này thuộc chương **Dự án đầu tiên** của lộ trình **Android Application Development**. Ta bắt đầu từ một ứng dụng Kotlin dùng Jetpack Compose, rồi mở rộng cách định vị những thành phần thường xuất hiện trong dự án lớn hơn như ViewModel, Room và WorkManager. Những thư mục mở rộng này là ví dụ để nhận diện; một dự án vừa tạo có thể chưa có chúng.

## 1. Sau bài học, bạn làm được gì?

- Đọc được cây thư mục Android và phân biệt **dự án**, **module**, **source set**.
- Tìm được `MainActivity`, màn hình Compose, mã xử lý trạng thái và các lớp dữ liệu.
- Nhận biết nơi đặt chuỗi, hình ảnh, biểu tượng, tệp thô và tài nguyên theo ngôn ngữ.
- Xác định vai trò của `AndroidManifest.xml`, `build.gradle.kts`, `settings.gradle.kts` và `libs.versions.toml`.
- Lần theo một thay đổi từ giao diện về đúng mã nguồn/tài nguyên/cấu hình, sau đó kiểm tra bằng việc build và chạy ứng dụng.

## 2. Bản đồ một dự án Android

Ví dụ dưới đây mô tả một dự án chỉ có module ứng dụng `app`. Đây là **cây thư mục minh họa**, không phải danh sách bắt buộc của mọi mẫu dự án Android Studio:

```text
MyFirstApp/                         ← thư mục gốc của dự án
├── settings.gradle.kts             ← khai báo các module được đưa vào bản build
├── build.gradle.kts                ← cấu hình Gradle cấp dự án
├── gradle.properties               ← thuộc tính Gradle
├── gradle/
│   ├── libs.versions.toml          ← version catalog, nếu dự án sử dụng
│   └── wrapper/
│       └── gradle-wrapper.properties
├── gradlew                         ← chạy Gradle Wrapper trên macOS/Linux
├── gradlew.bat                     ← chạy Gradle Wrapper trên Windows
├── local.properties                ← đường dẫn SDK cục bộ; không commit
└── app/                            ← module ứng dụng Android
    ├── build.gradle.kts            ← cấu hình build riêng của module app
    ├── proguard-rules.pro           ← quy tắc R8, nếu được sử dụng
    └── src/
        ├── main/                   ← mã và tài nguyên dùng chung
        │   ├── AndroidManifest.xml
        │   ├── java/               ← Kotlin có thể nằm ở đây
        │   │   └── com/example/myfirstapp/
        │   │       ├── MainActivity.kt
        │   │       └── ui/
        │   │           └── theme/
        │   │               ├── Color.kt
        │   │               ├── Theme.kt
        │   │               └── Type.kt
        │   ├── res/
        │   │   ├── drawable/       ← hình/vector drawable
        │   │   ├── mipmap-*/       ← tài nguyên biểu tượng launcher
        │   │   ├── values/         ← chuỗi, màu, theme XML...
        │   │   └── xml/            ← cấu hình XML tùy dự án
        │   └── assets/             ← tệp giữ nguyên tên/đường dẫn, nếu có
        ├── test/                   ← unit test chạy trên JVM
        └── androidTest/            ← kiểm thử trên thiết bị/emulator
```

Một số mẫu dùng `src/main/kotlin/` thay cho `src/main/java/`; **cả hai có thể chứa tệp `.kt`**. Thư mục `res`, `assets`, `test`, `androidTest`, `proguard-rules.pro` hoặc `libs.versions.toml` có thể chưa xuất hiện nếu mẫu dự án không cần chúng. Nếu Gradle dùng Groovy DSL, bạn sẽ gặp `build.gradle` hoặc `settings.gradle` thay vì các tệp `.kts`.

Ba cấp cần phân biệt:

| Cấp | Ví dụ | Vai trò |
| --- | --- | --- |
| **Project** | `MyFirstApp/` | Toàn bộ mã, module và thiết lập để build ứng dụng. |
| **Module** | `app/`, hoặc thêm `core/`, `feature/home/` | Đơn vị build riêng; module `app` thường tạo APK/AAB, module thư viện cung cấp mã để tái sử dụng. |
| **Source set** | `app/src/main/`, `app/src/test/`, `app/src/debug/` | Nhóm mã/tài nguyên được chọn theo mục đích build hoặc loại kiểm thử. |

Trong Android Studio, chế độ xem **Android** nhóm và đơn giản hóa các thư mục theo vai trò; chế độ **Project** cho thấy cấu trúc trên đĩa gần thực tế hơn. Nếu không tìm thấy một tệp qua Android view, hãy đổi sang Project view trước khi kết luận tệp bị thiếu.

## 3. Tìm điểm bắt đầu của ứng dụng

Khi bấm **Run**, Android cài ứng dụng và khởi chạy Activity được khai báo là màn hình mở đầu trong manifest. Với mẫu Compose tối giản, đó thường là `MainActivity`.

### 3.1. `AndroidManifest.xml` chỉ đường đến Activity

Mở `app/src/main/AndroidManifest.xml` và tìm Activity có `MAIN` cùng `LAUNCHER`:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:label="@string/app_name">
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
```

Đoạn XML trên chỉ minh họa những thành phần cần nhận ra. Một manifest thực tế có thể còn có theme, icon, nhãn ứng dụng, thành phần khác hoặc thuộc tính được Gradle/thư viện bổ sung. `android:name=".MainActivity"` là tên lớp rút gọn được giải quyết theo package của ứng dụng khi xử lý manifest. Với Activity chứa intent filter để khởi chạy từ launcher, cần khai báo rõ `android:exported="true"` trên các phiên bản Android hiện hành.

Manifest còn là nơi khai báo các thành phần Android như Activity, Service, BroadcastReceiver, ContentProvider và một số quyền truy cập. Chẳng hạn, ứng dụng có chức năng gọi mạng có thể cần:

```xml
<uses-permission android:name="android.permission.INTERNET" />
```

Chỉ thêm quyền khi có nhu cầu thực tế. Manifest không phải chỗ viết code giao diện hay đặt mật khẩu API.

### 3.2. `MainActivity.kt` nối vòng đời Android với Compose

Từ tên Activity trong manifest, mở `MainActivity.kt`. Bạn sẽ gặp cấu trúc tương tự:

```kotlin
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            MyFirstAppTheme {
                GreetingScreen()
            }
        }
    }
}

@Composable
fun GreetingScreen() {
    Text(text = stringResource(R.string.home_title))
}
```

Đây là đoạn trích minh họa; các `import`, kiểu theme và tên màn hình tùy dự án. Hãy đọc theo thứ tự:

1. `MainActivity` là lớp Android nhận sự kiện vòng đời như `onCreate`.
2. `setContent { ... }` cung cấp cây giao diện Jetpack Compose cho Activity.
3. `MyFirstAppTheme` áp dụng màu sắc, kiểu chữ và thiết lập giao diện Compose.
4. `GreetingScreen()` là một hàm có `@Composable`, mô tả phần giao diện được hiển thị.
5. `stringResource(R.string.home_title)` lấy chuỗi từ tài nguyên Android; `Text` hiển thị chuỗi đó.

Không có một tệp XML layout cho mỗi màn hình Compose như cách xây dựng giao diện Android View truyền thống. Những dự án cũ hoặc dự án kết hợp View và Compose có thể vẫn có `res/layout/*.xml` và `setContentView(...)` hoặc `AndroidView`.

### 3.3. Theo dấu màn hình khi dự án lớn hơn

Khi ứng dụng tăng số màn hình, `MainActivity` thường chỉ gắn theme và thiết lập điều hướng. Hàm Compose hiển thị nội dung có thể nằm trong `ui/home/HomeScreen.kt`; sự kiện giao diện chuyển vào `HomeViewModel.kt`, rồi tới tầng lưu trữ hoặc mạng.

```mermaid
flowchart TD
    A[AndroidManifest.xml] --> B[MainActivity.onCreate]
    B --> C[setContent / AppTheme]
    C --> D[HomeScreen - Compose]
    D --> E[HomeViewModel]
    E --> F[Repository]
    F --> G[(Room / nguồn dữ liệu)]
    H[WorkManager Worker] --> F
```

Sơ đồ là **kiến trúc tham khảo**, không ngụ ý ứng dụng đầu tiên đã có Room hoặc WorkManager. Trong dự án theo hướng offline-first, `Room` có thể lưu dữ liệu cục bộ, còn `WorkManager` chạy tác vụ đồng bộ phù hợp ở nền khi điều kiện cho phép. Vị trí thực tế của các lớp do nhóm phát triển tổ chức và không bị Android Studio bắt buộc theo tên thư mục.

## 4. Phân biệt mã nguồn, tài nguyên và tệp cấu hình

### 4.1. Mã Kotlin ở `src/main/java` hoặc `src/main/kotlin`

Tệp Kotlin `.kt` có thể chứa Activity, hàm `@Composable`, ViewModel, lớp Repository, đối tượng Room hoặc Worker. Ví dụ phân chia trong ứng dụng có nhiều tính năng:

```text
app/src/main/java/com/example/myfirstapp/
├── MainActivity.kt
├── ui/
│   ├── home/HomeScreen.kt
│   ├── home/HomeViewModel.kt
│   └── theme/Theme.kt
├── data/
│   ├── local/AppDatabase.kt
│   ├── local/TaskDao.kt
│   └── TaskRepository.kt
└── worker/SyncWorker.kt
```

Nếu muốn tìm một chức năng:

| Dấu hiệu trong mã | Tệp/lớp bạn thường tìm | Câu hỏi cần trả lời |
| --- | --- | --- |
| `@Composable` | `*Screen.kt`, `*Content.kt` | Giao diện được vẽ ở đâu? |
| `: ViewModel()` hoặc `viewModel()` | `*ViewModel.kt`, chỗ lấy ViewModel | Trạng thái và hành động giao diện đến từ đâu? |
| `StateFlow`, `collectAsStateWithLifecycle()` | ViewModel, hàm Compose | Dữ liệu thay đổi được quan sát thế nào? |
| `@Entity`, `@Dao`, `RoomDatabase` | Tầng `data/local` | Dữ liệu lưu ở các bảng và được truy vấn ra sao? |
| `CoroutineWorker`, `doWork()` | Lớp Worker | Công việc nền được thực hiện tại đâu? |
| `WorkManager.getInstance(...)`, `enqueue(...)` | Chỗ lập lịch Worker | Ai yêu cầu chạy công việc nền và trong điều kiện nào? |

Tên gói (`package com.example.myfirstapp`) trên đầu tệp xác định namespace mã Kotlin/Java. Đường dẫn thư mục thường được bố trí tương ứng để dễ đọc, nhưng đừng xác định package chỉ bằng tên thư mục hay cho rằng mọi dự án đều dùng đúng cấu trúc `ui/data/worker`.

### 4.2. Tài nguyên Android trong `res/`

Thư mục `res` chứa những tài nguyên mà hệ thống xử lý và cấp định danh để mã nguồn truy cập qua lớp `R` được sinh tự động.

| Nơi đặt | Nội dung thường gặp | Cách dùng thông dụng |
| --- | --- | --- |
| `res/values/strings.xml` | Chuỗi, tên ứng dụng | `R.string.app_name`, `stringResource(...)` |
| `res/values/colors.xml` | Giá trị màu XML | `R.color.*`; giao diện Compose có thể dùng màu trong Kotlin |
| `res/values/themes.xml` | Theme Android ở mức ứng dụng/Activity | Gắn bằng `android:theme` trong manifest |
| `res/drawable/` | Hình ảnh, vector drawable, shape | `R.drawable.*`, `painterResource(...)` khi phù hợp |
| `res/mipmap-*/` | Các biến thể biểu tượng launcher | `@mipmap/ic_launcher` trong manifest |
| `res/font/` | Phông chữ đóng gói dưới dạng tài nguyên | `R.font.*` |
| `res/raw/` | Tệp nhị phân/âm thanh/dữ liệu thô | `R.raw.*`, `resources.openRawResource(...)` |
| `res/xml/` | Tệp XML cấu hình như backup/file provider | Được tham chiếu bởi cấu hình tương ứng |

Ví dụ khai báo trong `app/src/main/res/values/strings.xml`:

```xml
<resources>
    <string name="app_name">Ứng dụng đầu tiên</string>
    <string name="home_title">Xin chào Android!</string>
</resources>
```

Và lấy chuỗi trong Compose:

```kotlin
@Composable
fun HomeTitle() {
    Text(text = stringResource(R.string.home_title))
}
```

`R.string.home_title` trỏ tới tài nguyên đã định nghĩa, giúp tách nội dung hiển thị khỏi code. Để hỗ trợ nhiều ngôn ngữ, thêm cùng tên khóa ở các thư mục có qualifier như `res/values-vi/strings.xml`, `res/values-en/strings.xml`; `res/values/` đóng vai trò giá trị mặc định. Đừng tự sửa tệp `R` trong thư mục build vì nó được công cụ sinh lại.

**Compose theme và XML theme giải quyết những việc khác nhau.** `ui/theme/Theme.kt`, `Color.kt`, `Type.kt` thường chứa chủ đề Material cho các composable. `res/values/themes.xml` có thể cấu hình theme ở mức Activity, system bars, màn hình khởi động hoặc các thành phần Android View. Không phải dự án nào cũng có cả hai.

**`assets/` khác `res/raw/`:** `assets/` giữ cấu trúc thư mục và tên tệp gốc, được đọc qua `assets.open(...)`; `res/raw/` được truy cập qua ID `R.raw.*` và tuân theo quy tắc đặt tên tài nguyên Android. Chọn nơi đặt theo cách ứng dụng cần truy xuất, không theo phần mở rộng tệp.

### 4.3. Tài nguyên có nhiều biến thể

Android có thể chọn tài nguyên dựa trên cấu hình thiết bị. Ví dụ `drawable-night/` dùng cho chế độ tối, `values-vi/` cho tiếng Việt và các thư mục mật độ màn hình như `mipmap-hdpi/`, `mipmap-xxhdpi/` chứa biến thể kích cỡ icon.

Vì vậy, khi hình hoặc câu chữ trong ứng dụng khác với tệp bạn vừa mở, hãy kiểm tra **các thư mục có qualifier** chứ không chỉ `drawable/` hoặc `values/` mặc định. Tên tài nguyên thông thường dùng chữ thường, chữ số và dấu gạch dưới, chẳng hạn `home_title` hay `ic_profile`.

## 5. Tìm cấu hình build ở đúng cấp

Ứng dụng được build bởi **Gradle** cùng Android Gradle Plugin và các plugin Kotlin/Compose liên quan. Có nhiều tệp cấu hình vì chúng phục vụ những phạm vi khác nhau.

| Tệp | Phạm vi | Thường tìm gì ở đây? |
| --- | --- | --- |
| `settings.gradle.kts` | Toàn dự án | Tên dự án, danh sách module `include(":app")`, quản lý repository/plugin. |
| `build.gradle.kts` ở gốc | Toàn dự án | Khai báo plugin dùng chung, quy ước build cấp cao. |
| `app/build.gradle.kts` | Module `app` | Plugin ứng dụng, `namespace`, SDK, `applicationId`, phiên bản app, build types, dependencies, cấu hình Compose. |
| `gradle/libs.versions.toml` | Dự án dùng version catalog | Tên alias và phiên bản thư viện/plugin được tham chiếu từ Gradle. |
| `gradle.properties` | Gradle | Thuộc tính build như tùy chọn JVM hoặc AndroidX. |
| `gradle/wrapper/gradle-wrapper.properties` | Gradle Wrapper | Phiên bản Gradle được wrapper tải và sử dụng. |
| `local.properties` | Máy người phát triển | Thường là `sdk.dir`; tránh commit hay dùng để phân phối bí mật. |

Ví dụ một phần của `app/build.gradle.kts`:

```kotlin
android {
    namespace = "com.example.myfirstapp"

    defaultConfig {
        applicationId = "com.example.myfirstapp"
        minSdk = 24
    }
}
```

Đây là mẫu rút gọn, **không đủ để build độc lập**; dự án thật còn cần plugin, cấu hình SDK và dependencies phù hợp với phiên bản công cụ đang dùng. Các dự án sử dụng convention plugin có thể chuyển một số thiết lập ra module build logic. Đọc cấu hình hiện có trước khi sửa.

Ba khái niệm dễ nhầm:

- **`namespace`**: không gian tên dùng cho lớp `R` và các mã được công cụ tạo ra của module.
- **`applicationId`**: định danh ứng dụng khi cài đặt/phân phối; đây là ID mà nền tảng và Google Play dùng để nhận diện ứng dụng.
- **`package` trong tệp `.kt`**: gói của lớp/hàm Kotlin; có thể khác các giá trị phía trên.

Trong dự án đơn giản, ba giá trị thường giống nhau, nhưng chúng không đồng nghĩa. Thay đổi `applicationId` có thể khiến Android xem đó là ứng dụng khác; đổi package mã nguồn cần cập nhật các tham chiếu liên quan. Nếu thấy dependencies như `implementation(libs.androidx.core.ktx)` hoặc plugin alias `alias(libs.plugins.android.application)`, hãy mở `libs.versions.toml` để tìm alias. Nếu thấy chuỗi dependency viết trực tiếp, phiên bản có thể được khai báo ngay trong Gradle hoặc một cơ chế quản lý khác.

`AndroidManifest.xml` và Gradle cũng không thay thế nhau. Chẳng hạn, **nhãn ứng dụng** có thể được khai báo trong manifest bằng `@string/app_name`; **ID cài đặt** ở Gradle; **hàm vẽ màn hình** ở Kotlin. Manifest cuối cùng còn có thể được *merge* từ manifest của ứng dụng, thư viện và source set; Android Studio có chế độ xem **Merged Manifest** để biết nguồn gốc thuộc tính khi có xung đột.

## 6. Hiểu các source set và kiểu build

`app/src/main/` là phần dùng chung. Một dự án có thể bổ sung các source set:

```text
app/src/
├── main/           ← mã và tài nguyên chung
├── debug/          ← bổ sung/ghi đè khi build debug
├── release/        ← bổ sung/ghi đè khi build release
├── test/           ← unit test chạy trên máy phát triển (JVM)
└── androidTest/    ← kiểm thử dùng thiết bị hoặc emulator
```

Nếu module khai báo **product flavors**, có thể có thêm `src/demo/`, `src/full/` hoặc source set phối hợp flavor với build type. Chỉ những biến thể thực sự được cấu hình mới có mặt. Khi một file cấu hình chỉ thay đổi ở bản debug hoặc một flavor, hãy kiểm tra source set tương ứng và **Build Variants** trong Android Studio.

Phân biệt kiểm thử:

| Vị trí | Chạy ở đâu? | Kiểm tra thường gặp |
| --- | --- | --- |
| `src/test/` | JVM trên máy phát triển | Hàm thuần Kotlin, logic ViewModel được tách phụ thuộc phù hợp, xử lý dữ liệu. |
| `src/androidTest/` | Thiết bị Android hoặc emulator | Tương tác UI Compose, thao tác với API Android hoặc cơ sở dữ liệu thực trên thiết bị. |

Kiểm thử nào chạy được còn tùy dependencies và cách nhóm thiết lập môi trường; sự hiện diện của thư mục không có nghĩa mọi test sẽ tự chạy.

Các thư mục `build/`, `.gradle/`, nhiều tệp trong `.idea/` và lớp được sinh trong quá trình build thường **không phải nơi sửa logic nghiệp vụ**. Nếu không tìm thấy phần tử `R`, trước tiên kiểm tra tên resource, file XML có lỗi hay không, package/import và kết quả Gradle Sync trước khi tìm cách chỉnh mã sinh tự động.

## 7. Quy trình thực hành: từ dấu hiệu đến tệp cần sửa

Giả sử bạn nhận nhiệm vụ: **thay dòng chữ trên màn hình đầu tiên từ “Xin chào Android!” thành “Chào mừng đến ứng dụng đầu tiên”**.

**Bước 1 — Tìm đường đi của màn hình.** Mở manifest, xác định Activity có bộ lọc `MAIN`/`LAUNCHER`, chuyển đến `MainActivity` rồi đi theo lời gọi trong `setContent` đến hàm `GreetingScreen` hoặc màn hình thực tế.

**Bước 2 — Xác định nguồn của văn bản.** Nếu thấy `Text("Xin chào Android!")`, chuỗi đang được viết trực tiếp trong Kotlin; với văn bản hiển thị cho người dùng, hãy cân nhắc đưa vào `strings.xml`. Nếu thấy `Text(stringResource(R.string.home_title))`, mở tài nguyên `home_title` trong `res/values/strings.xml` và kiểm tra những bản dịch có qualifier tương ứng.

**Bước 3 — Sửa đúng nguồn.** Trong trường hợp dùng tài nguyên, đổi giá trị chuỗi:

```xml
<string name="home_title">Chào mừng đến ứng dụng đầu tiên</string>
```

**Bước 4 — Chạy và xác nhận.** Build, chạy lại ứng dụng, quan sát màn hình và kiểm tra trên ngôn ngữ thiết bị phù hợp. Nếu chữ không đổi, kiểm tra màn hình nào thật sự đang hiển thị, các biến thể resource và build variant.

Đừng nhầm **tên dưới biểu tượng ứng dụng** với **dòng tiêu đề bên trong ứng dụng**. Tên dưới biểu tượng thường đến từ `android:label` trong manifest, có thể tham chiếu `@string/app_name`; tiêu đề trên màn hình do UI Compose quyết định.

### 7.1. Bảng tra cứu nhanh theo yêu cầu thay đổi

| Bạn cần làm gì? | Nơi nên mở đầu tiên | Nơi cần kiểm tra tiếp |
| --- | --- | --- |
| Đổi giao diện, nút hoặc nội dung một màn hình | `@Composable`, `*Screen.kt` | ViewModel; tài nguyên `R.string`, `R.drawable`. |
| Đổi tên hiển thị dưới icon launcher | `AndroidManifest.xml` và `android:label` | `res/values*/strings.xml`. |
| Đổi biểu tượng ứng dụng | `AndroidManifest.xml` (`android:icon`, `android:roundIcon`) | `res/mipmap-*`, cấu hình adaptive icon nếu có. |
| Đổi minSdk hoặc thêm thư viện | `app/build.gradle.kts` | `libs.versions.toml`, convention plugin nếu dự án có. |
| Đổi ID gói để phân phối | `applicationId` trong Gradle | Build variants/flavors và cấu hình dịch vụ liên quan. |
| Tìm nơi lưu dữ liệu offline | Repository, `@Dao`, `RoomDatabase` | Các `@Entity`, migration và đường gọi từ ViewModel. |
| Tìm nơi đồng bộ trong nền | `CoroutineWorker`, `doWork()` | Nơi gọi `enqueue`, constraints và repository. |
| Điều tra quyền truy cập hệ thống | `AndroidManifest.xml` | Merged Manifest và code yêu cầu quyền lúc chạy, nếu có. |

### 7.2. Tìm bằng công cụ Android Studio

- **Search Everywhere**: nhấn `Shift` hai lần để tìm nhanh tên lớp, file và thao tác.
- **Find in Files**: `Ctrl + Shift + F` trên Windows/Linux để tìm `setContent`, `@Composable`, `home_title`, `enqueue` hoặc chuỗi lỗi trong dự án.
- **Go to Declaration**: dùng `Ctrl + B` hoặc `Ctrl` + nhấp vào hàm/biểu tượng (tùy keymap) để lần theo nơi được khai báo.
- **Project view**: hiển thị đúng đường dẫn để xác nhận code nằm trong module và source set nào.
- **Build Variants / Merged Manifest**: kiểm tra biến thể build và nội dung manifest cuối khi thông tin giữa các tệp khác nhau.

Khi tìm bằng văn bản, ưu tiên ký hiệu gắn với tính năng (`R.string.home_title`, tên màn hình, tên ViewModel) thay vì tìm những từ quá chung chung như `Text` hay `android`.

### 7.3. Kiểm tra bằng Gradle và trên thiết bị

Với dự án có Gradle Wrapper, từ thư mục gốc trên **Windows/PowerShell** có thể dùng:

```powershell
.\gradlew.bat :app:assembleDebug
.\gradlew.bat :app:testDebugUnitTest
```

Lệnh đầu build bản debug của module `app`; lệnh sau chạy unit test cho biến thể debug nếu tác vụ tương ứng có trong cấu hình. Trên macOS/Linux dùng `./gradlew` thay cho `.\gradlew.bat`. Để kiểm tra tương tác thực tế hoặc instrumented test, cần thiết bị/emulator và môi trường phù hợp; bạn có thể dùng nút **Run** hoặc nhiệm vụ test tương ứng trong Android Studio. Dự án có flavor hay module tên khác sẽ có tên task khác.

## 8. Các nhầm lẫn thường gặp

1. **“Không có `layout/activity_main.xml` là dự án lỗi.”** Với Compose, `setContent` tạo giao diện bằng Kotlin; mẫu mới có thể không có layout XML.
2. **“Đặt file Kotlin ở đâu cũng được vì IDE tìm thấy.”** Mã phải thuộc đúng module và source set để được biên dịch vào biến thể cần chạy. Cũng cần thống nhất khai báo package/import.
3. **“Tất cả thứ liên quan giao diện đều trong `res/`.”** Với Compose, bố cục và nhiều định nghĩa Material theme nằm trong `.kt`; `res/` vẫn dùng cho strings, ảnh và một số theme/cấu hình Android.
4. **“`namespace` và `applicationId` là một.”** Chúng có mục đích riêng, dù thường cùng giá trị ở dự án đầu tiên.
5. **“Sửa thư mục `build/` sẽ sửa được ứng dụng.”** Nội dung được sinh ra có thể bị ghi đè trong lần build sau; sửa file nguồn hoặc cấu hình tạo ra nó.
6. **“Một `AndroidManifest.xml` luôn là manifest cuối.”** Các manifest có thể được merge; hãy xem Merged Manifest khi cần tìm nguồn thuộc tính.
7. **“Phải có Room, ViewModel và WorkManager mới là dự án Android đúng chuẩn.”** Đây là các thư viện/cách tổ chức phục vụ nhu cầu cụ thể. Mẫu Compose đầu tiên chỉ cần các thành phần tối thiểu; bổ sung chúng khi có bài toán phù hợp.

## 9. Tự luyện tập trên dự án đầu tiên

Mở dự án Kotlin/Jetpack Compose bạn vừa tạo. Không cần bổ sung thư viện; hãy ghi lại đường dẫn và câu trả lời cho từng nhiệm vụ sau:

1. **Điểm vào ứng dụng:** Tìm Activity mang `MAIN` và `LAUNCHER` trong manifest. Lớp Kotlin tương ứng nằm ở tệp nào?
2. **Giao diện:** Trong `onCreate`, lệnh nào bắt đầu cây Compose? Hàm có `@Composable` nào hiển thị nội dung màn hình đầu tiên?
3. **Chuỗi:** Tìm nhãn ứng dụng (`android:label`) và kiểm tra nó trỏ đến tài nguyên hay chuỗi viết trực tiếp. Nếu tham chiếu resource, chỉ ra tệp khai báo.
4. **Cấu hình:** Tìm module ứng dụng trong `settings.gradle.kts`; mở cấu hình module để xác định `namespace`, `applicationId`, `minSdk` (nếu có).
5. **Kiểm thử:** Chỉ ra nơi đặt một unit test trên JVM và một instrumented test trên thiết bị. Nếu chưa có thư mục, nêu đúng đường dẫn dự kiến.
6. **Mở rộng:** Nếu sau này ứng dụng cần lưu ghi chú bằng Room và đồng bộ bằng WorkManager, bạn sẽ tìm ba loại lớp nào để lần theo dữ liệu từ UI đến tác vụ nền?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Manifest thường ở `app/src/main/AndroidManifest.xml`; nó dẫn tới `MainActivity.kt` hoặc Activity khởi chạy khác do dự án khai báo.
- Trong mẫu Compose, `setContent` là điểm nối từ Activity vào giao diện; tên hàm composable bên trong tùy mẫu.
- Nhãn ứng dụng thường là `@string/app_name` và được định nghĩa tại `res/values/strings.xml` hoặc biến thể ngôn ngữ thích hợp.
- `settings.gradle.kts` thường có `include(":app")`; các thuộc tính Android thường ở `app/build.gradle.kts` hoặc cấu hình được module áp dụng.
- Unit test: `app/src/test/`; instrumented test: `app/src/androidTest/`.
- Lần theo `HomeViewModel`/màn hình → Repository → `@Dao`/`RoomDatabase`, đồng thời tìm `CoroutineWorker` và nơi enqueue WorkManager. Đây là mẫu kiến trúc gợi ý, không phải thư mục bắt buộc.

</details>

**Điểm cần nắm vững:** Khi đọc một dự án mới, bắt đầu từ **manifest → Activity → composable → trạng thái/dữ liệu**, sau đó lần theo `R.*` đến **tài nguyên** và Gradle đến **cấu hình build**. Biết phân biệt các đường đi này giúp bạn xác định chính xác tệp cần sửa trước khi viết thêm bất kỳ dòng Kotlin nào.
