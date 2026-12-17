# Khai báo component và kiểm tra kết quả gộp manifest

Trong một ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, tệp `AndroidManifest.xml` cho hệ điều hành biết ứng dụng có những **component** nào, component nào có thể được gọi từ bên ngoài, ứng dụng cần quyền gì và một số thông tin để khởi chạy ứng dụng. Trước khi Android đóng gói APK hoặc Android App Bundle, hệ thống build còn **gộp nhiều tệp manifest** đến từ mã nguồn ứng dụng, build variant và các thư viện.

Vì vậy, nội dung trong `app/src/main/AndroidManifest.xml` chưa chắc là nội dung cuối cùng có trong ứng dụng. Một khai báo từ thư viện có thể được thêm vào; một khai báo ở `src/debug` có thể thay đổi giá trị của bản Debug; hoặc hai nguồn có thể gây xung đột. Hiểu và kiểm tra **merged manifest** giúp tránh lỗi không khởi chạy được màn hình, cấu hình sai `android:exported`, quyền không mong muốn hoặc provider có `authorities` trùng nhau.

Bài thuộc chương **Manifest và tài nguyên** của lộ trình **Android Application Development**. Ví dụ dùng ứng dụng ghi chú với Compose, ViewModel, Room và khả năng bổ sung đồng bộ nền bằng WorkManager. Trọng tâm của bài là **khai báo component và truy vết kết quả gộp manifest**, không triển khai nghiệp vụ lưu ghi chú.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Nêu vai trò của `AndroidManifest.xml` và phân biệt bốn loại component Android.
- Khai báo `activity`, `service`, `receiver`, `provider` đúng phạm vi sử dụng.
- Xác định lúc nào cần `android:exported="true"` và vì sao component nội bộ nên hạn chế xuất ra ngoài.
- Phân biệt khai báo quyền, tài nguyên và component với mã Kotlin/Compose không cần đăng ký trong manifest.
- Giải thích các nguồn manifest được gộp theo build variant và xử lý xung đột có chủ đích bằng `tools:`.
- Dùng tab **Merged Manifest**, báo cáo manifest merger và bản đóng gói cuối để xác minh kết quả.

## 2. Manifest nằm ở đâu và dùng để làm gì?

Trong mô-đun ứng dụng Android, tệp thông dụng là:

```text
app/
├── src/
│   ├── main/
│   │   └── AndroidManifest.xml
│   ├── debug/                 (nếu có manifest riêng)
│   │   └── AndroidManifest.xml
│   └── release/               (nếu có manifest riêng)
│       └── AndroidManifest.xml
└── build.gradle.kts
```

`app/src/main/AndroidManifest.xml` là nguồn manifest chính của ứng dụng. Nó mô tả cấu hình để hệ điều hành biết cách tìm và khởi chạy những điểm vào Android, chẳng hạn `Activity` làm màn hình khởi chạy. Nó cũng có thể nêu quyền cần dùng, yêu cầu tính năng thiết bị, cấu hình `application` và metadata dành cho framework/thư viện.

Một manifest cơ bản có cấu trúc:

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:label="@string/app_name"
        android:icon="@mipmap/ic_launcher">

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

Ý nghĩa:

| Thành phần | Vai trò |
| --- | --- |
| `<manifest>` | Nút gốc; chứa namespace XML cho các thuộc tính `android:` |
| `<application>` | Cấu hình cấp ứng dụng và chứa khai báo các component |
| `<activity>` | Công bố một lớp `Activity` để Android có thể tạo hoặc khởi chạy |
| `<intent-filter>` | Mô tả loại intent mà component sẵn sàng nhận |
| `MAIN` + `LAUNCHER` | Tạo điểm vào ứng dụng từ trình khởi chạy (launcher) |
| `@string/app_name` | Tham chiếu đến tài nguyên chuỗi, thường nằm trong `res/values/strings.xml` |
| `@mipmap/ic_launcher` | Tham chiếu biểu tượng ứng dụng từ bộ tài nguyên |

Ví dụ giả định dự án có `MainActivity`, tài nguyên `app_name` và biểu tượng `ic_launcher` được mẫu dự án tạo sẵn. Nếu tên lớp hoặc tài nguyên của bạn khác, cần dùng tên thực tế.

Với các phiên bản Android Gradle Plugin hiện đại, `namespace` và `applicationId` được cấu hình trong Gradle. Không nên tự thêm thuộc tính `package` vào manifest nguồn chỉ để thay đổi `namespace` hoặc định danh ứng dụng. Các bước build sẽ xử lý thông tin cần thiết trong manifest cuối.

## 3. Bốn loại component cần khai báo

Android có bốn loại component ứng dụng cơ bản. Không phải mọi lớp Kotlin đều là component.

| Component | Thẻ XML | Ví dụ trong ứng dụng ghi chú |
| --- | --- | --- |
| `Activity` | `<activity>` | `MainActivity` hiển thị giao diện Compose; `NoteEditorActivity` cho màn hình chỉnh sửa nếu ứng dụng sử dụng nhiều Activity |
| `Service` | `<service>` | Một dịch vụ Android chuyên biệt đang được triển khai phù hợp với hạn chế chạy nền |
| `BroadcastReceiver` | `<receiver>` | Nhận một broadcast có chủ đích gửi đến ứng dụng |
| `ContentProvider` | `<provider>` | Công bố dữ liệu qua URI khi ứng dụng có nhu cầu cung cấp dữ liệu bằng giao thức provider |

**Compose `@Composable`, `ViewModel`, repository, lớp `@Entity` và `@Dao` của Room không phải những component thuộc bốn loại này**, nên không khai báo chúng như `<activity>`, `<service>`, `<receiver>` hay `<provider>`. Một màn hình Compose có thể được hiển thị bên trong một Activity; điều hướng giữa các composable không bắt buộc tạo Activity cho từng màn hình.

### 3.1. Activity và intent-filter

Thêm một màn hình chỉnh sửa ghi chú được ứng dụng mở bằng **explicit intent**:

```xml
<activity
    android:name=".NoteEditorActivity"
    android:exported="false" />
```

`android:name` phải trỏ đúng đến lớp `Activity` tồn tại trong ứng dụng. Giá trị bắt đầu bằng dấu chấm được hiểu tương đối so với namespace ứng dụng khi xử lý manifest. `android:exported="false"` hạn chế việc ứng dụng khác trực tiếp khởi chạy Activity này.

Ngược lại, một Activity dùng làm điểm vào launcher cần được hệ thống launcher bên ngoài tiến trình ứng dụng mở; vì thế ví dụ dùng:

```xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
```

**Lưu ý Android 12 (API 31):** Khi ứng dụng có `targetSdkVersion` từ 31 trở lên, Activity, Service hoặc BroadcastReceiver có `<intent-filter>` phải được khai báo `android:exported` tường minh. Thiếu thuộc tính này có thể khiến quá trình build hoặc cài đặt thất bại. Đây là lý do cần kiểm tra khai báo cả trong manifest của **thư viện phụ thuộc**, không chỉ trong tệp chính của ứng dụng.

`android:exported="true"` mở khả năng component được gọi từ bên ngoài; nếu đó là điểm vào có thể nhận dữ liệu không đáng tin cậy, phải kiểm tra đầu vào, yêu cầu quyền phù hợp hoặc dùng cơ chế xác thực nếu cần. Không đặt `true` chỉ để làm thông báo lỗi biến mất.

### 3.2. Service

Nếu ứng dụng thực sự cung cấp lớp `SyncService : Service`, có thể khai báo:

```xml
<service
    android:name=".sync.SyncService"
    android:exported="false" />
```

Đây chỉ là **khai báo minh họa**: muốn chạy cần có lớp Service triển khai thực tế, vòng đời xử lý phù hợp và tuân thủ giới hạn chạy nền/foreground service của phiên bản Android mà ứng dụng nhắm tới.

Với tác vụ đồng bộ có thể trì hoãn, cần chạy đáng tin cậy và có điều kiện mạng, thường nên dùng **WorkManager**. Bạn **không khai báo mỗi `Worker` như một `<service>` riêng**; WorkManager có thể đưa các component hạ tầng của chính thư viện vào manifest thông qua quá trình gộp.

### 3.3. BroadcastReceiver

Một receiver nội bộ được gọi bằng explicit broadcast có thể được khai báo:

```xml
<receiver
    android:name=".reminders.ReminderReceiver"
    android:enabled="true"
    android:exported="false" />
```

Lớp `ReminderReceiver` phải kế thừa `BroadcastReceiver` và thực hiện `onReceive()`. Khai báo trong manifest không có nghĩa mọi broadcast đều được gửi đến receiver: cách gửi intent, hạn chế **implicit broadcast** và chính sách chạy nền vẫn áp dụng.

Nếu receiver cần nhận tín hiệu từ ứng dụng khác, phải cân nhắc thay đổi `exported`, khai báo intent-filter đúng mục đích và kiểm tra quyền/trust boundary tương ứng.

### 3.4. ContentProvider

Room cho phép ứng dụng lưu dữ liệu cục bộ mà **không cần tự tạo ContentProvider**. Chỉ dùng provider khi thực sự cần giao diện truy cập dữ liệu thông qua URI hoặc một API khác yêu cầu nó.

Ví dụ minh họa một provider nội bộ:

```xml
<provider
    android:name=".data.NotesProvider"
    android:authorities="${applicationId}.notes"
    android:exported="false"
    android:grantUriPermissions="false" />
```

Các thuộc tính đáng chú ý:

- `android:name`: tên lớp `ContentProvider` đã triển khai.
- `android:authorities`: chuỗi định danh authority mà URI của provider sử dụng; cần duy nhất trên thiết bị đối với các provider được cài đặt.
- `${applicationId}`: placeholder do Android Gradle Plugin thay bằng application ID của **build variant**; giúp giảm nguy cơ authority trùng giữa các variant có `applicationIdSuffix`.
- `android:exported="false"`: giới hạn việc ứng dụng khác truy cập provider qua giao diện công khai.
- `android:grantUriPermissions="false"`: ví dụ nội bộ không thiết lập cấp quyền URI tạm thời; ứng dụng chia sẻ dữ liệu thật cần thiết kế cơ chế quyền riêng.

Các đoạn trong mục 3 là **các khai báo lựa chọn theo nhu cầu**, không phải một tập các thẻ phải sao chép hết vào mọi ứng dụng. Nếu bạn chưa tạo `SyncService`, `ReminderReceiver` hoặc `NotesProvider`, đừng thêm chúng chỉ để đủ bốn thẻ.

## 4. Khai báo quyền và tham chiếu tài nguyên

### Quyền là khai báo riêng, không nằm trong `<application>`

Nếu ứng dụng đồng bộ ghi chú với máy chủ, nó thường cần quyền mạng:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />

    <application ... >
        <!-- Các component -->
    </application>
</manifest>
```

`<uses-permission>` là con trực tiếp của `<manifest>`. Quyền `INTERNET` là quyền thông thường, không phải quyền nguy hiểm phải xin ở runtime. Ngược lại, một số quyền khác có cơ chế xin ở runtime hoặc có giới hạn tùy phiên bản Android. Ví dụ, ứng dụng muốn gửi thông báo trên Android 13+ cần hiểu yêu cầu của `POST_NOTIFICATIONS`, bao gồm việc yêu cầu quyền runtime trong các trường hợp áp dụng; thêm tên quyền vào manifest không tự động cấp quyền.

Việc sử dụng Room để ghi vào database riêng của ứng dụng **không cần `READ_EXTERNAL_STORAGE` hoặc `WRITE_EXTERNAL_STORAGE`**.

### Tham chiếu tài nguyên và gộp tài nguyên

Trong manifest, giá trị như `@string/app_name`, `@mipmap/ic_launcher`, `@style/Theme.Notes` là **tham chiếu** đến tài nguyên đã được xử lý trong build.

```xml
<application
    android:label="@string/app_name"
    android:icon="@mipmap/ic_launcher"
    android:theme="@style/Theme.Notes">
    ...
</application>
```

Tài nguyên có thể đến từ `src/main/res`, `src/debug/res`, flavor hoặc thư viện. Hệ thống build **gộp tài nguyên** theo quy tắc ưu tiên riêng. Do đó:

- **Manifest merger** quyết định thẻ/thuộc tính XML nào xuất hiện ở manifest cuối.
- **Resource merge** quyết định tài nguyên cụ thể nào đứng sau một tham chiếu như `@string/app_name`.

Khi tên ứng dụng trên bản Debug khác bản Release, cần kiểm tra **cả manifest cuối lẫn bộ tài nguyên của variant**, vì manifest vẫn có thể giữ nguyên `@string/app_name` nhưng giá trị tài nguyên đã được overlay.

## 5. Vì sao có merged manifest?

Một ứng dụng thường sử dụng nhiều nguồn khai báo:

```mermaid
flowchart TD
    A["src/main/AndroidManifest.xml"] --> M["Manifest merger cho từng build variant"]
    B["src/debug/AndroidManifest.xml<br/>hoặc src/release/..."] --> M
    C["Manifest của product flavor / variant"] --> M
    D["Manifest của dependency / thư viện"] --> M
    M --> E["Merged AndroidManifest.xml"]
    E --> F["Đóng gói APK / AAB"]
```

Ví dụ, thư viện WorkManager và các thư viện AndroidX liên quan có thể đưa vào các khai báo service, receiver hoặc provider cần cho cơ chế nội bộ. Ứng dụng của bạn không nhất thiết nhìn thấy chúng trong `src/main/AndroidManifest.xml`, nhưng chúng có thể xuất hiện ở **Merged Manifest**.

Một dự án cũng có thể khai báo tên hoặc nhãn khác cho bản Debug để phân biệt với bản phát hành. Khi đó, việc xem tệp `src/main` riêng lẻ không cho biết giá trị sau cùng.

### Thứ tự ưu tiên theo nguồn

Mỗi lần build, Android Gradle Plugin chọn các manifest áp dụng cho **variant** đang xét. Thứ tự tổng quát từ ưu tiên **cao hơn xuống thấp hơn** là:

1. Manifest dành riêng cho **build variant** (nếu có, ví dụ `src/freeDebug/AndroidManifest.xml`).
2. Manifest của **build type** (ví dụ `src/debug/AndroidManifest.xml`).
3. Manifest của **product flavor** (ví dụ `src/free/AndroidManifest.xml`; khi có nhiều flavor dimensions, thứ tự ưu tiên phụ thuộc cấu hình `flavorDimensions`).
4. Manifest chính `src/main/AndroidManifest.xml`.
5. Manifest từ các thư viện phụ thuộc, theo thứ tự phụ thuộc do build xác định.

Quy tắc này là cách nhìn ở mức nguồn; phép gộp còn phụ thuộc **quy tắc đối sánh và xử lý từng loại thẻ/thuộc tính**. Không được suy luận rằng một tệp ưu tiên cao sẽ tự động thay thế toàn bộ nội dung của tệp có ưu tiên thấp.

### Gộp là kết hợp có điều kiện

Ví dụ, manifest chính khai báo Activity launcher, một thư viện khai báo provider phục vụ khởi tạo thư viện. Kết quả có thể chứa **cả hai**, vì đó là các node khác nhau.

Nếu hai nguồn cùng khai báo một `<activity android:name="com.example.notes.MainActivity">`, merger nhận diện chúng là cùng component (qua khóa đối sánh `android:name`) và xét từng thuộc tính. Một số thuộc tính có thể kết hợp; nếu giá trị xung đột và không có quy tắc xử lý phù hợp, build sẽ **báo lỗi** để yêu cầu bạn quyết định.

Các node `<intent-filter>` có hành vi gộp riêng và không nên mặc định rằng hai intent-filter giống nhau sẽ được khử trùng lặp như component có cùng `android:name`. Vì vậy cần xem danh sách intent-filter ở đầu ra thực tế.

## 6. Thực hành: khai báo hai Activity

Giả sử ứng dụng ghi chú có một `MainActivity` làm launcher và một `NoteEditorActivity` chỉ dùng nội bộ. Các lớp này phải tồn tại trong mã Kotlin trước khi mở chạy ứng dụng.

Trong `app/src/main/AndroidManifest.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:label="@string/app_name"
        android:icon="@mipmap/ic_launcher">

        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <activity
            android:name=".NoteEditorActivity"
            android:exported="false" />

    </application>
</manifest>
```

Kết quả mong đợi:

| Component | Khả năng được mở từ ứng dụng khác | Lý do |
| --- | --- | --- |
| `MainActivity` | Có, qua launcher | Có bộ lọc `MAIN`/`LAUNCHER` và `exported=true` |
| `NoteEditorActivity` | Không dành cho lời gọi ngoài ứng dụng | `exported=false`; ứng dụng vẫn có thể khởi chạy Activity nội bộ theo cách thích hợp |

Nếu ứng dụng Compose sử dụng **một Activity và điều hướng giữa các composable** bằng Navigation, bạn có thể bỏ `NoteEditorActivity`. Tên composable như `NoteEditorScreen` **không khai báo** bằng `<activity>`.

### Thử một overlay chỉ dành cho Debug

Trong dự án có tạo `app/src/debug/AndroidManifest.xml`, nội dung ví dụ:

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:label="Ghi chú (Debug)" />
</manifest>
```

Khi chọn variant **Debug**, khai báo `label` này có mức ưu tiên cao hơn `@string/app_name` trong `src/main`. Mục tiêu của ví dụ là **quan sát kết quả gộp**; dự án thật nên sử dụng tài nguyên chuỗi để hỗ trợ bản địa hóa.

Hãy so sánh Debug với Release. Nếu không có overlay label tương ứng ở Release và không bị nguồn khác can thiệp, bản Release sẽ dùng giá trị từ `src/main`. Đừng phán đoán từ tên thư mục: hãy kiểm tra manifest đã gộp cho **đúng variant**.

## 7. Kiểm tra merged manifest trong Android Studio

### Bước 1 — Chọn đúng module và variant

Mở dự án trong Android Studio. Ở cửa sổ **Build Variants**, chọn variant cần kiểm tra cho module `app`, chẳng hạn `debug`. Nếu có flavor, tên variant có thể là `freeDebug` hoặc một tên khác do dự án cấu hình.

### Bước 2 — Mở giao diện Merged Manifest

Mở `app/src/main/AndroidManifest.xml`. Trong các phiên bản Android Studio hỗ trợ, chọn tab hoặc chế độ xem **Merged Manifest** trong trình biên tập manifest. Vị trí hiển thị có thể thay đổi theo phiên bản IDE.

Giao diện này cho phép:

- Xem cây thẻ và thuộc tính đã gộp cho variant hiện tại.
- Kiểm tra một khai báo đến từ nguồn nào (app, overlay variant hay dependency).
- Xem lời giải thích khi có khai báo bị thêm, bị thay thế hoặc bị xóa.
- Tìm những quyền và component do thư viện đưa vào.

Nếu giao diện không hiện hoặc IDE chưa tính toán được kết quả, hãy chạy một lượt build để sinh kết quả gộp.

### Bước 3 — Tìm component và kiểm tra thuộc tính quan trọng

Trong cây merged manifest, tìm:

1. `MainActivity`: có `android:exported="true"` và intent-filter launcher không?
2. `NoteEditorActivity`: có `android:exported="false"` không?
3. `<uses-permission>`: có quyền nào xuất hiện từ thư viện nhưng bạn chưa nhận biết không?
4. `<provider>`, `<service>`, `<receiver>`: component nào đến từ thư viện? Có phù hợp chức năng app không?
5. `<application>`: `label`, `icon`, `theme` và các thuộc tính cấu hình có đúng variant không?

Chú ý đến **nguồn gốc của từng khai báo** và các xung đột được báo. Một component xuất hiện không đồng nghĩa ứng dụng trực tiếp gọi nó; thư viện có thể cần component đó để tự hoạt động.

### Bước 4 — Đọc báo cáo manifest merger khi cần

Sau khi build variant, Android Gradle Plugin thường tạo báo cáo dưới thư mục kiểu:

```text
app/build/outputs/logs/manifest-merger-debug-report.txt
```

Tên hoặc vị trí báo cáo có thể thay đổi tùy phiên bản Android Gradle Plugin và variant. Báo cáo giải thích thao tác thêm/gộp node, nguồn khai báo và lý do giải quyết xung đột. Đây là nơi hữu ích khi giao diện IDE không làm rõ nguyên nhân.

Trên Windows, để build bản Debug của module `app` có thể chạy:

```powershell
.\gradlew.bat :app:assembleDebug
```

Lệnh trên được trình bày để người học tự thực hành trong dự án, không phải bước bắt buộc chạy cho bài tài liệu này. Với dự án có tên module khác, hãy thay `:app` bằng tên tương ứng.

Thư mục trung gian chứa XML đã gộp cũng được sinh trong `app/build/intermediates`; cấu trúc con phụ thuộc plugin và variant nên không nên ghi cố định đường dẫn vào script kiểm tra. Ưu tiên tab Merged Manifest và báo cáo merger để lần theo nguồn gốc.

### Bước 5 — Đối chiếu với APK/AAB

Merged Manifest trong IDE là kết quả quá trình gộp của variant đang chọn. Để kiểm tra bản **đã đóng gói**, mở APK tương ứng bằng **Build > Analyze APK** trong Android Studio rồi xem manifest và các thành phần của nó.

Chẳng hạn, để xác minh build Release có đúng cấu hình xuất bản, hãy phân tích **gói Release thực tế**. Đừng dùng kết quả Debug để kết luận về cấu hình bản phát hành lên Google Play. Nếu phát hành qua AAB, cần kiểm tra artifact/variant Release và cấu hình mà quá trình tạo gói ứng dụng sử dụng.

## 8. Khắc phục xung đột bằng `tools:`

Khi các nguồn manifest có xung đột, Android Manifest Merger hỗ trợ các chỉ thị thuộc namespace:

```xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">
    ...
</manifest>
```

Một số chỉ thị thường dùng:

| Chỉ thị | Ý nghĩa | Trường hợp minh họa |
| --- | --- | --- |
| `tools:replace="android:label"` | Dùng giá trị thuộc tính từ node ưu tiên cao khi cần giải quyết xung đột | Một thư viện hoặc manifest khác khai báo `label` không mong muốn |
| `tools:remove="android:someAttribute"` | Loại bỏ thuộc tính được chỉ định khi gộp node | Loại thuộc tính phát sinh từ nguồn ưu tiên thấp sau khi xác minh ảnh hưởng |
| `tools:node="remove"` | Loại bỏ một node phù hợp từ nguồn ưu tiên thấp | Gỡ component thư viện khi ứng dụng đã thay cơ chế đó và chắc chắn không còn dùng |
| `tools:node="replace"` | Thay node phù hợp bằng khai báo của nguồn ưu tiên cao | Trường hợp cần thay toàn bộ cấu hình node và đã đánh giá các thuộc tính bị mất |
| `tools:selector="..."` | Giới hạn chỉ thị merge áp dụng với nguồn thư viện được chỉ định | Tránh áp dụng cùng một thao tác gỡ/sửa cho nhiều dependency |

**Chỉ dùng marker khi đã đọc thông báo lỗi và biết chính xác khai báo nào cần xử lý.** Một chỉ thị quá rộng có thể xóa cả các thuộc tính hoặc intent-filter mà thư viện cần.

### Ví dụ: giải quyết xung đột thuộc tính

Giả sử báo cáo merger cho thấy thuộc tính `android:label` từ một nguồn khác xung đột với cấu hình ứng dụng và bạn muốn giữ nhãn của app:

```xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <application
        android:label="@string/app_name"
        tools:replace="android:label">
        ...
    </application>
</manifest>
```

Hãy build lại, mở Merged Manifest và kiểm tra `android:label` cuối cùng. Nếu không có xung đột thật, thường **không cần** marker `tools:replace`.

### Ví dụ: loại một component của thư viện sau khi xác minh

Giả sử dependency cũ khai báo một service đã không còn phù hợp và báo cáo merger xác nhận tên lớp của nó. Sau khi chắc chắn thư viện và app không cần service đó, manifest có mức ưu tiên cao có thể dùng:

```xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">

    <application>
        <service
            android:name="com.example.legacy.LegacySyncService"
            tools:node="remove" />
    </application>
</manifest>
```

`com.example.legacy.LegacySyncService` là **tên minh họa**, phải thay bằng tên component thực có trong merged manifest và chỉ sử dụng sau khi đánh giá phụ thuộc.

**Đặc biệt với WorkManager/AndroidX Startup:** không tự gỡ provider, receiver hoặc service do thư viện khai báo chỉ vì thấy chúng không có trong mã ứng dụng. Một component có thể phục vụ khởi tạo hoặc lên lịch tác vụ nền; gỡ không đúng cách có thể làm WorkManager hoạt động sai. Nếu cần điều chỉnh khởi tạo, hãy dùng cơ chế cấu hình mà phiên bản thư viện thực tế hỗ trợ.

## 9. Những lỗi thường gặp khi build hoặc chạy

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Build báo thiếu `android:exported` | Activity/service/receiver có intent-filter nhưng thiếu khai báo tường minh khi nhắm API 31+ | Khai báo `exported` dựa trên nhu cầu truy cập thật; với lỗi từ dependency, xem phiên bản và merged manifest |
| `Manifest merger failed` và báo xung đột thuộc tính | Nhiều nguồn cùng khai báo node/thuộc tính với giá trị không thể tự hợp nhất | Đọc nguồn trong Merged Manifest/báo cáo; sửa ở manifest ưu tiên cao hoặc dùng chỉ thị `tools:` có chọn lọc |
| Nhấn biểu tượng ứng dụng nhưng Activity không mở | Launcher intent-filter hoặc tên lớp sai, Activity thiếu hoặc không phù hợp cấu hình | Kiểm tra `MAIN`/`LAUNCHER`, `MainActivity` và manifest cuối |
| `ActivityNotFoundException` | Intent trỏ tới component không tồn tại hoặc không thể phân giải | Kiểm tra lớp, manifest và kiểu intent |
| `SecurityException` khi gọi component | Component không cho phép bên ngoài truy cập hoặc yêu cầu quyền không có | Kiểm tra `exported`, quyền, đối tượng gọi; không mở công khai chỉ để vượt lỗi |
| Không cài được vì authority provider trùng | Hai ứng dụng hoặc biến thể cùng khai báo một `android:authorities` | Dùng authority duy nhất, cân nhắc `${applicationId}` và application ID suffix |
| Quyền xuất hiện bất ngờ trong bản build | Thư viện phụ thuộc thêm `<uses-permission>` | Truy nguồn trong Merged Manifest; xác minh nhu cầu trước khi quyết định loại bỏ |
| Ghi chú lưu bằng Room nhưng không đồng bộ | Có thể là lỗi repository, network, WorkManager hoặc cấu hình runtime, không nhất thiết là manifest | Kiểm tra luồng dữ liệu, log, constraints/cấu hình worker; xem manifest để xác minh component hạ tầng cần thiết |
| Bản Debug và Release hiển thị khác nhau | Overlay manifest hoặc tài nguyên khác theo variant | So sánh đúng merged manifest và resource của từng variant |

**Một lỗi gộp manifest không nhất thiết là lỗi trong mã Kotlin.** Xác định **nguồn khai báo** trước khi sửa code, xóa component hoặc cập nhật thư viện.

## 10. Kiểm tra an toàn trước khi phát hành

Với một ứng dụng có dữ liệu người dùng, hãy rà soát manifest của **Release**:

1. **Điểm vào:** chỉ các component thực sự cần gọi từ bên ngoài mới có `android:exported="true"`.
2. **Quyền:** `<uses-permission>` phù hợp tính năng đang cung cấp; không có quyền còn sót lại từ thử nghiệm hoặc dependency không cần thiết.
3. **Provider:** authority đúng và không trùng; không vô tình công khai dữ liệu ghi chú nội bộ.
4. **Lớp và tài nguyên:** Activity, receiver, service, tên ứng dụng, icon, theme khớp với bản Release.
5. **Thư viện nền:** các component cần thiết cho Room-related app startup hoặc WorkManager không bị xóa nhầm.
6. **Build variant:** manifest, application ID, resource và metadata của gói Release đã được kiểm tra từ artifact Release thực tế.

Đối với ứng dụng đồng bộ khi mất mạng, manifest không thể tự đảm bảo retry, dữ liệu nhất quán hay quyền riêng tư. Những đặc tính đó còn phụ thuộc repository, Room, chính sách WorkManager, kiểm thử trên thiết bị và cấu hình ứng dụng.

## 11. Thực hành và tự đối chiếu

### Bài 1 — Đọc component từ manifest

Xét khai báo:

```xml
<application>
    <activity
        android:name=".MainActivity"
        android:exported="true">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>
    <activity
        android:name=".SettingsActivity"
        android:exported="false" />
</application>
```

Hãy cho biết Activity nào có thể là điểm vào từ launcher, Activity nào chỉ nên sử dụng nội bộ, và cần kiểm tra điều gì nếu một ứng dụng khác không thể mở `SettingsActivity`.

### Bài 2 — Dự đoán kết quả gộp

Giả sử `src/main/AndroidManifest.xml` có:

```xml
<application android:label="@string/app_name" />
```

Còn `src/debug/AndroidManifest.xml` có:

```xml
<application android:label="Ghi chú (Debug)" />
```

Hãy dự đoán nhãn trên variant Debug và Release (giả sử không có nguồn khác ghi đè); sau đó mở **Merged Manifest** của từng variant để xác minh. Giải thích vì sao chỉ nhìn tệp `src/main` là chưa đủ.

### Bài 3 — Chẩn đoán xung đột

Trong báo cáo manifest merger, bạn thấy một dependency đóng góp provider có `android:authorities="com.example.notes.provider"`. App Debug và Release dùng cùng chuỗi authorities, trong khi cả hai biến thể được cài trên một thiết bị với application ID khác nhau.

Hãy xác định rủi ro và đề xuất cách đặt authorities giúp phân biệt hai biến thể. Nêu bước kiểm tra để xác nhận placeholder đã được thay bằng giá trị cuối cùng.

### Bài 4 — Đánh giá khai báo của thư viện

Merged Manifest có thêm một receiver của WorkManager mà `src/main/AndroidManifest.xml` không chứa. Một đồng đội muốn dùng `tools:node="remove"` ngay vì không tìm thấy lớp receiver trong mã ứng dụng.

Hãy giải thích vì sao đề xuất này chưa đủ căn cứ và các bước xác minh cần thực hiện trước khi chỉnh manifest.

### Tự đối chiếu

- **Bài 1:** `MainActivity` có intent-filter `MAIN`/`LAUNCHER` và `exported=true` nên là điểm vào launcher; `SettingsActivity` là component nội bộ do `exported=false`. Ứng dụng khác không thể tùy ý mở nó; cần xem mục tiêu truy cập hợp pháp và thiết kế lại ranh giới, không đổi thành `true` vô điều kiện.
- **Bài 2:** Debug thường nhận nhãn `"Ghi chú (Debug)"` do overlay ưu tiên cao hơn; Release dùng `@string/app_name` của main nếu không có nguồn khác thay đổi. Cần kiểm tra manifest và tài nguyên của đúng variant.
- **Bài 3:** Authorities trùng có thể gây xung đột khi cùng cài đặt. Thường dùng `android:authorities="${applicationId}.provider"` rồi đọc manifest đã gộp/đóng gói của từng variant để xác nhận giá trị thật.
- **Bài 4:** Receiver có thể là thành phần hạ tầng được dependency thêm hợp lệ. Cần xác định tên, nguồn, vai trò, phiên bản thư viện, cơ chế khởi tạo và tác động nếu loại bỏ; chỉ sửa khi có phương án thay thế đã kiểm chứng.

## 12. Ghi nhớ

`AndroidManifest.xml` là bản khai báo **điểm vào và cấu hình Android**; nó không phải danh sách mọi lớp Kotlin. Trong ứng dụng Jetpack Compose, cần khai báo Activity thật, còn composable, ViewModel và các lớp Room thông thường được tổ chức trong code.

Mọi build variant có thể có manifest cuối khác nhau vì **main, build type, flavor và thư viện** được gộp. Khi gặp sự cố, hãy **chọn đúng variant → mở Merged Manifest → tìm nguồn khai báo → đọc báo cáo nếu có xung đột → sửa có chủ đích → kiểm tra artifact đóng gói**. Đây là quy trình đáng tin cậy để giữ cấu hình component chính xác trước khi kiểm thử trên thiết bị và phát hành ứng dụng Android.
