# Quản lý cấu hình manifest và các component được export

Trong phát triển ứng dụng Android, `AndroidManifest.xml` không chỉ là nơi khai báo tên ứng dụng hay biểu tượng. Nó là **bản mô tả để Android và công cụ build biết ứng dụng gồm những component nào, có khả năng gì và thành phần nào có thể được hệ thống hoặc ứng dụng khác khởi chạy**. Một khai báo sai có thể khiến màn hình không mở được từ launcher, deep link không hoạt động, dịch vụ bị gọi trái ý muốn hoặc dữ liệu bị lộ qua `ContentProvider`.

Đây là bài thuộc chương **Nền tảng Android** trong mô-đun `MOBILE_APPLICATION_DEVELOPMENT`: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Nội dung dưới đây tập trung vào **manifest và bề mặt giao tiếp của Android**. Khả năng export component, quyền truy cập và cách đóng gói khác với iOS; không sao chép trực tiếp cấu hình Android sang `Info.plist` của iOS.

**Nguyên tắc trung tâm:** chỉ công khai component khi thật sự cần giao tiếp từ bên ngoài, xác định chính xác ai được gọi và dữ liệu nào được phép truyền qua ranh giới đó. `android:exported="true"` là một **quyết định mở bề mặt tương tác**, không chỉ là cách sửa lỗi build.

## 1. Mục tiêu học tập và tình huống thực hành

Sau bài này, người học có thể:

1. Giải thích vai trò của `AndroidManifest.xml`, các loại component, intent filter, quyền và quá trình **manifest merging**.
2. Xác định khi nào `Activity`, `Service`, `BroadcastReceiver`, `ContentProvider` hoặc `activity-alias` cần `android:exported` là `true` hay `false`.
3. Hiểu yêu cầu khai báo tường minh `android:exported` với các component có intent filter khi ứng dụng nhắm Android 12 trở lên (`targetSdkVersion >= 31`).
4. Kiểm tra component được khai báo bởi **thư viện phụ thuộc**, flavor, build type và manifest của app; đọc bản manifest đã merge thay vì chỉ nhìn một file nguồn.
5. Thiết kế đường vào bên ngoài an toàn: launcher, Android App Links/deep links, nhận broadcast, chia sẻ tệp qua `FileProvider`.
6. Kiểm thử khả năng truy cập của ứng dụng khác, quyền, dữ liệu đầu vào, điều kiện offline và khác biệt giữa bản debug/release.

### Ứng dụng xuyên suốt: Nhật ký công việc

Nhóm phát triển ứng dụng **Nhật ký công việc** bằng Kotlin/Java. Người dùng xem, sửa, lưu công việc cục bộ; ứng dụng có thể mở một công việc từ liên kết do người dùng chọn và chia sẻ một tệp xuất báo cáo cho ứng dụng khác. Sau này có thể bổ sung nhắc việc và đồng bộ nền.

Các thành phần dự kiến:

| Component | Nhiệm vụ | Nhu cầu gọi từ bên ngoài |
|---|---|---|
| `MainActivity` | Màn hình khởi đầu trong launcher | **Có**, launcher cần mở |
| `TaskDetailActivity` | Màn hình chi tiết công việc, điều hướng nội bộ | **Không** |
| `TaskLinkActivity` | Nhận liên kết HTTPS đến công việc | **Có**, trình duyệt/hệ thống có thể gửi |
| `ReminderReceiver` | Nhận ý định nội bộ để cập nhật luồng nhắc việc | **Không** trong ví dụ này |
| `TaskSyncService` | Adapter dịch vụ nội bộ nếu kiến trúc thực sự cần | **Không** |
| `FileProvider` | Cung cấp URI tệp xuất báo cáo theo quyền tạm thời | **Không export toàn bộ provider**; cấp quyền URI được giới hạn |
| `TrustedImportReceiver` (tùy chọn) | Nhận thông điệp từ ứng dụng nội bộ cùng bên phát triển | **Có điều kiện**, bảo vệ bằng permission mức signature |

Không phải ứng dụng nào cũng cần tất cả các component. Với công việc đồng bộ bền vững, có thể dùng WorkManager thay vì tự xây `Service`; với ảnh có thể dùng photo picker thay vì viết `ContentProvider` riêng. Chỉ khai báo những thứ ứng dụng thật sự dùng.

## 2. Manifest chịu trách nhiệm gì?

Trong một dự án Android Gradle thông thường, manifest nguồn chính nằm ở `app/src/main/AndroidManifest.xml`. Tuy nhiên, **manifest nằm trong APK cuối cùng có thể khác file này**, vì công cụ build hợp nhất dữ liệu từ nhiều nguồn.

Các nhóm thông tin thường có:

- **Component:** `<activity>`, `<service>`, `<receiver>`, `<provider>`, `<activity-alias>`.
- **Metadata của app:** `<application>`, label, icon, theme, `meta-data` cho SDK/thư viện khi cần.
- **Quyền ứng dụng sử dụng:** `<uses-permission>`, ví dụ quyền thông báo, camera, mạng tùy tính năng.
- **Quyền ứng dụng định nghĩa hoặc yêu cầu người khác có:** `<permission>` và thuộc tính `android:permission`, `android:readPermission`, `android:writePermission` của component.
- **Khả năng phần cứng/khả năng cài đặt:** `<uses-feature>` khi phù hợp.
- **Intent filters:** mô tả những loại `Intent` mà component có thể nhận qua cơ chế phân giải ngầm.
- **Package visibility:** `<queries>` để khai báo một số ứng dụng/intent mà app cần truy vấn trong các trường hợp có giới hạn hiển thị package.

**Tách biệt quan trọng:**

| Thiết lập | Trả lời câu hỏi gì? | Không có nghĩa là |
|---|---|---|
| `android:exported` | Component có cho phép bên ngoài ứng dụng truy cập qua cơ chế Android không? | Tự xác thực danh tính caller hoặc kiểm tra dữ liệu đầu vào |
| `<intent-filter>` | Intent ngầm nào có thể phân giải đến component? | Một hàng rào ngăn mọi lời gọi bằng explicit intent |
| `<uses-permission>` | Ứng dụng muốn sử dụng khả năng nào do hệ thống/bên khác bảo vệ? | Người dùng đã cấp runtime permission hoặc component đã an toàn |
| `android:permission` trên component | Caller phải có quyền cụ thể nào để tương tác? | Tự xử lý authorization nghiệp vụ cho từng bản ghi |
| `<queries>` | Ứng dụng có thể truy vấn những package/intent nào trong phạm vi hạn chế của hệ điều hành? | Mở một component để app khác gọi |
| `minSdk`/`targetSdk` trong cấu hình build | Phạm vi hệ điều hành hỗ trợ và hành vi tương thích theo target | Thay thế việc thiết kế/export đúng hoặc thử trên các API level thật |

Kể cả khi manifest khai báo đúng, runtime permission, ranh giới dữ liệu, quản lý `PendingIntent`, deep link và kiểm tra đầu vào vẫn cần được xử lý trong mã ứng dụng.

## 3. `android:exported`: xác định bề mặt giao tiếp

`android:exported` là thuộc tính dùng để chỉ định component có thể được khởi chạy hoặc tương tác bởi các ứng dụng khác qua cơ chế component của Android hay không. Với `false`, component thường chỉ dành cho chính ứng dụng, các tiến trình cùng UID hoặc các trường hợp được hệ thống cho phép; với `true`, component có thể tiếp nhận tương tác từ bên ngoài **nếu** caller vượt qua các điều kiện quyền và chính sách nền tảng tương ứng.

| Loại | Nếu chỉ dùng nội bộ | Khi có nhu cầu bên ngoài | Rủi ro cần kiểm soát |
|---|---|---|---|
| **Activity** | `android:exported="false"` | Launcher, deep link hoặc entry point được chọn: `true` | Intent injection, điều hướng ngoài ý muốn, dữ liệu từ `extras`/URI |
| **Service** | `false` | Chỉ `true` nếu thật sự cung cấp API cho app khác và có bảo vệ | Thực thi hành động nền, dùng tài nguyên, rò dữ liệu |
| **BroadcastReceiver** | `false` nếu chỉ nhận sự kiện trong app theo thiết kế | `true` khi cần nhận từ bên ngoài; bảo vệ nếu sự kiện nhạy cảm | Broadcast giả mạo, tạo sự kiện nghiệp vụ sai, gọi lặp |
| **ContentProvider** | Thường `false` nếu kho dữ liệu riêng | `true` khi thực sự là API dữ liệu chia sẻ có phân quyền | Truy vấn/sửa dữ liệu ngoài ý muốn, lộ URI/path |
| **activity-alias** | `false` nếu không là entry point | `true` cho alias launcher hoặc entry point cần công khai | Alias có thể mở đường vào một Activity qua cấu hình khác |

### 3.1. Khi nào phải ghi tường minh?

Với ứng dụng nhắm **Android 12 (API 31) trở lên**, `<activity>`, `<service>` và `<receiver>` có **ít nhất một `<intent-filter>`** phải khai báo `android:exported` tường minh. Nếu thiếu, bản build/cài đặt có thể bị từ chối tùy công cụ và thiết bị. Activity làm điểm vào launcher phải `exported="true"` để launcher có thể mở.

Đừng giải quyết lỗi trên bằng cách đặt **mọi component là `true`**. Hãy trả lời lần lượt: ai là caller, vì sao cần gọi, có quyền gì, dữ liệu được nhận là gì và có thể chọn `false` không.

Không chỉ những component có intent filter mới cần được xem xét. Đối với `ContentProvider`, hành vi mặc định lịch sử còn phụ thuộc phiên bản Android/target; đối với Activity/Service/Receiver, mặc định cũng có điều kiện theo khai báo filter. **Giải pháp dễ review nhất là khai báo rõ `android:exported` cho từng component quan trọng và kiểm tra manifest cuối cùng**, không dựa vào giá trị mặc định dễ thay đổi.

### 3.2. Intent filter không phải quyền truy cập

Intent filter là gợi ý cho **implicit intent resolution**. Nếu một Activity được export, một ứng dụng khác có thể thử gọi bằng **explicit intent** nêu thẳng tên component mà không cần thỏa intent filter giống như luồng implicit. Vì vậy:

- Không nghĩ “chỉ khai báo action riêng nên không ai khác mở được”.
- Không xử lý dữ liệu `intent.extras`, `intent.data`, MIME type hoặc URI như đầu vào luôn đáng tin.
- Không dùng một token có thể đoán được trong đường dẫn làm cơ chế cấp quyền cho dữ liệu riêng tư.
- Nếu không cần caller bên ngoài, dùng `android:exported="false"` thay vì cố dùng action khó đoán.

**Mô hình kiểm tra:** coi mỗi exported component là một API public của ứng dụng. Khi một caller khác gửi dữ liệu rỗng, sai kiểu, trùng lặp, quá lớn hoặc không có quyền, API đó phải từ chối hoặc xử lý an toàn chứ không được gây mất dữ liệu, vượt quyền hoặc crash.

## 4. Một manifest minh họa theo nguyên tắc “đóng mặc định”

Giả sử các class có package đúng theo tên tương đối trong manifest, app đã tích hợp AndroidX Core FileProvider và có resource `@xml/export_paths` được mô tả sau. Ví dụ sau tập trung vào **component và exported**, không phải tệp build đầy đủ cho mọi dự án.

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:label="@string/app_name"
        android:theme="@style/Theme.FieldNotes">

        <!-- Điểm vào launcher: phải được trình khởi chạy gọi từ bên ngoài. -->
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <!-- Chỉ điều hướng từ các màn hình trong ứng dụng. -->
        <activity
            android:name=".tasks.TaskDetailActivity"
            android:exported="false" />

        <!-- Điểm vào từ liên kết HTTPS đã được sản phẩm xác định. -->
        <activity
            android:name=".links.TaskLinkActivity"
            android:exported="true">
            <intent-filter android:autoVerify="true">
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data
                    android:scheme="https"
                    android:host="${taskLinkHost}"
                    android:pathPrefix="/tasks/" />
            </intent-filter>
        </activity>

        <!-- Không nhận lời gọi từ ứng dụng khác trong ví dụ này. -->
        <receiver
            android:name=".reminders.ReminderReceiver"
            android:exported="false" />

        <service
            android:name=".sync.TaskSyncService"
            android:exported="false" />

        <!-- Chia sẻ tệp bằng URI grant tạm thời, không export provider. -->
        <provider
            android:name="androidx.core.content.FileProvider"
            android:authorities="${applicationId}.exportfiles"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/export_paths" />
        </provider>
    </application>
</manifest>
```

Các placeholder `${taskLinkHost}` và `${applicationId}` được Android Gradle Plugin thay bằng giá trị tương ứng khi build. `${applicationId}` giúp authority khác nhau giữa app dev/staging/prod nếu `applicationId` của variant khác nhau. `taskLinkHost` phải được khai báo trong cấu hình Gradle của từng variant và trỏ đến domain thực được tổ chức kiểm soát khi dùng ngoài bài học.

**Các lưu ý cần đọc trước khi sao chép:**

- `Theme.FieldNotes`, `@string/app_name`, `TaskLinkActivity`, `TaskSyncService` và các class khác là **tên minh họa**; dự án phải có implementation/resource tương ứng.
- Một Service khai báo trong manifest **không tự chạy nền và không vượt giới hạn background execution**. Nếu cần đồng bộ bền vững, xem xét WorkManager và các yêu cầu vận hành của hệ điều hành.
- `ReminderReceiver` trong ví dụ không nhận broadcast hệ thống/ứng dụng ngoài. Nếu cần nhận sự kiện từ hệ thống, thiết kế lại intent filter, exported và quyền theo loại sự kiện thật.
- `TaskLinkActivity` **không được tin URI chỉ vì URL trông đúng định dạng**; code phải kiểm tra task ID, quyền xem dữ liệu và điều kiện đăng nhập khi cần.
- `FileProvider` cần `android:grantUriPermissions="true"` và phạm vi đường dẫn hẹp; chỉ đặt provider `false` **không** tự biến đường dẫn tệp thành an toàn nếu code chia sẻ URI bừa bãi.

## 5. Launcher, deep link và Android App Links

### 5.1. Launcher Activity

Activity mang cặp `MAIN` + `LAUNCHER` là điểm mở từ launcher. Nó cần được export để ứng dụng launcher có thể khởi chạy, nhưng **trạng thái đăng nhập và điều hướng nội bộ vẫn phải được kiểm tra khi Activity bắt đầu**. Không coi việc vào từ icon là bằng chứng người dùng có quyền truy cập công việc riêng tư.

Với launcher được tổ chức qua `<activity-alias>`, hãy kiểm tra **thuộc tính exported của alias** cùng `targetActivity`. Alias có thể trở thành entry point khác với Activity đích; không giả định export của Activity đích đủ để giải thích mọi đường vào.

### 5.2. Deep link từ trình duyệt và ứng dụng khác

Với luồng `https://app.example.invalid/tasks/T-101`, Activity công khai cần:

1. Intent filter `ACTION_VIEW`, `CATEGORY_DEFAULT`, `CATEGORY_BROWSABLE` và pattern URI được cho phép.
2. `android:exported="true"` vì trình duyệt/hệ thống/ứng dụng khác có thể gửi.
3. Kiểm tra ở runtime rằng scheme, host, đường dẫn và định dạng ID là hợp lệ. Có thể đọc URI bằng `Uri` API thay vì tự cắt chuỗi bất cẩn.
4. Kiểm tra user session và quyền xem `T-101` **ở nơi sở hữu dữ liệu**, không coi `taskId` là quyền truy cập.
5. Xử lý dữ liệu không tồn tại, app chưa đăng nhập, mạng offline, URL quá dài hoặc giá trị URI bất thường mà không crash.

```kotlin
// Rút gọn logic ở Activity, chưa bao gồm lifecycle và điều hướng thật.
fun parseTaskId(uri: android.net.Uri?): String? {
    if (uri?.scheme != "https") return null
    if (uri.host != "app.example.invalid") return null

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "tasks") return null

    val taskId = segments[1]
    return taskId.takeIf {
        it.isNotBlank() &&
            it.length <= 64 &&
            it.all { c -> c.isLetterOrDigit() || c == '-' || c == '_' }
    }
}
```

Đoạn này là **bộ lọc định dạng ID** cho môi trường có host cố định. Với flavor dev/staging/prod, host dùng khi phân tích URL phải được lấy từ **cấu hình tin cậy của bản build**, nhất quán với manifest; không hardcode host production cho mọi variant. Việc ID hợp lệ **chưa chứng minh người dùng có quyền xem nội dung**.

`android:autoVerify="true"` yêu cầu Android thử xác minh **Android App Links** cho host đã khai báo. Để có liên kết đã xác minh ngoài đời thực, website tương ứng cần cấu hình Digital Asset Links phù hợp với `applicationId`/package name và chứng chỉ ký của bản ứng dụng. URL `example.invalid` trong bài không xác minh được trên Internet, nên kết quả verified-link **chỉ đánh giá khi dùng domain do dự án thật kiểm soát**. Hành vi chọn app mở link còn phụ thuộc thiết lập người dùng và phiên bản Android; không hứa mọi link HTTPS tự động mở app.

### 5.3. Đừng để exported Activity làm “cửa hậu” cho màn hình nội bộ

Giữ `TaskDetailActivity` là `false` có thể ngăn phần lớn app ngoài gọi trực tiếp Activity đó. Tuy nhiên, nếu `TaskLinkActivity` nhận một `taskId` rồi mở chi tiết không kiểm tra quyền, **đường vào công khai vẫn làm lộ dữ liệu**. Ranh giới bảo mật phải được áp dụng ở **API dữ liệu và use case**, không chỉ ở lớp giao diện đích.

## 6. BroadcastReceiver: ai được phép gửi sự kiện?

`BroadcastReceiver` có thể nhận broadcast từ chính app, từ hệ thống hoặc từ app khác. Mức công khai phụ thuộc cả khai báo manifest, quy tắc quyền và cách đăng ký receiver.

### 6.1. Receiver chỉ dùng nội bộ

Với một `ReminderReceiver` nhận một `PendingIntent` do app tạo để kích hoạt logic nhắc việc theo thiết kế, thường không có lý do export rộng. Khai báo `android:exported="false"` và dùng Intent explicit khi có thể, tránh action toàn cục mang dữ liệu nghiệp vụ nhạy cảm. `PendingIntent` cần được tạo với mutability flag phù hợp (thường ưu tiên immutable nếu caller không cần sửa nội dung) và kiểm tra xem caller bên ngoài được cấp khả năng gì thông qua PendingIntent.

**Không nên suy ra rằng chỉ cần receiver là lịch nhắc sẽ hoạt động chính xác theo giây.** Alarm, notification và công việc nền trên Android chịu quyền, tình trạng pin, Doze và các giới hạn của hệ điều hành; khai báo receiver là một phần cấu hình, không phải bảo đảm thực thi.

### 6.2. Receiver có mục đích nhận từ ứng dụng đáng tin

Giả sử ứng dụng khác của cùng tổ chức cần gửi sự kiện import công việc. Một lựa chọn bảo vệ là **custom permission mức signature**: chỉ ứng dụng được ký theo điều kiện chữ ký tương ứng mới được cấp quyền. Ví dụ nằm trong manifest của app nhận:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <permission
        android:name="com.example.fieldnotes.permission.TRUSTED_IMPORT"
        android:protectionLevel="signature" />

    <application>
        <receiver
            android:name=".importing.TrustedImportReceiver"
            android:exported="true"
            android:permission="com.example.fieldnotes.permission.TRUSTED_IMPORT">
            <intent-filter>
                <action android:name="com.example.fieldnotes.action.IMPORT_TASK" />
            </intent-filter>
        </receiver>
    </application>
</manifest>
```

Đây là **ví dụ riêng để minh họa permission**, không ghép nguyên văn với manifest ở mục 4. Đối tác gửi phải khai báo/sở hữu quyền phù hợp và được hệ thống cấp quyền theo chính sách chữ ký. Dù quyền đã chặn caller không đáng tin, receiver vẫn cần validate dữ liệu, giới hạn khối lượng công việc, tránh xử lý lặp và tôn trọng các giới hạn chạy nền.

Với receiver **đăng ký động bằng code** thay vì manifest, còn có các quy tắc riêng về `RECEIVER_EXPORTED` và `RECEIVER_NOT_EXPORTED` ở các phiên bản Android/target SDK nhất định. Ví dụ AndroidX:

```kotlin
// Trong thành phần có vòng đời rõ; receiver và filter đã được tạo.
androidx.core.content.ContextCompat.registerReceiver(
    context,
    receiver,
    android.content.IntentFilter("com.example.fieldnotes.LOCAL_REFRESH"),
    androidx.core.content.ContextCompat.RECEIVER_NOT_EXPORTED
)
// Hủy đăng ký receiver đúng thời điểm: context.unregisterReceiver(receiver)
```

Ví dụ này chỉ diễn tả **receiver đăng ký lúc chạy để nhận từ app theo chính sách đã chọn**. Không đăng ký trong mỗi `onResume` mà quên `unregisterReceiver`; không tự suy rằng `RECEIVER_NOT_EXPORTED` thích hợp cho mọi broadcast từ hệ thống hoặc ứng dụng có UID đặc biệt. Các cờ đăng ký động **không thay thế** thuộc tính exported của receiver khai báo trong manifest.

## 7. ContentProvider và FileProvider: chia sẻ URI đúng phạm vi

`ContentProvider` là một giao diện dữ liệu giữa các tiến trình. Nếu một provider chứa công việc riêng tư và được export công khai mà không có kiểm soát quyền phù hợp, ứng dụng khác có thể cố đọc/sửa dữ liệu thông qua các URI mà provider cung cấp. Khi không có nhu cầu xuất dữ liệu dạng API, dùng `android:exported="false"`.

### 7.1. Vì sao FileProvider thường dùng `exported="false"`?

Trường hợp gửi một tệp báo cáo cho ứng dụng nhận, ta có thể cung cấp **một content URI cụ thể** và **cấp quyền tạm thời** cho Intent chia sẻ, thay vì mở toàn bộ provider. AndroidX `FileProvider` được thiết kế cho mô hình này:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.exportfiles"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/export_paths" />
</provider>
```

Ví dụ resource `res/xml/export_paths.xml`, giả định ứng dụng ghi tệp xuất vào thư mục con `shared_exports` của vùng files riêng:

```xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="exports"
        path="shared_exports/" />
</paths>
```

Không khai báo đường dẫn quá rộng như toàn bộ vùng lưu private chỉ vì muốn chia sẻ một báo cáo. Chỉ tạo content URI cho tệp thuộc phạm vi đã định; khi chia sẻ, ví dụ:

```kotlin
val uri = androidx.core.content.FileProvider.getUriForFile(
    context,
    context.packageName + ".exportfiles",
    exportFile
)

val sendIntent = android.content.Intent(android.content.Intent.ACTION_SEND).apply {
    type = "text/plain"
    putExtra(android.content.Intent.EXTRA_STREAM, uri)
    addFlags(android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION)
}
context.startActivity(android.content.Intent.createChooser(sendIntent, "Chia sẻ báo cáo"))
```

Trong dự án thật, `exportFile` phải là tệp được tạo hợp lệ **bên trong đường dẫn cho phép**, `context` phải phù hợp để mở Activity (nếu dùng application context, cần thêm xử lý task flag), và MIME type cần khớp định dạng thực. Tùy đích chia sẻ, có thể cần đặt URI trong `ClipData` để cấp quyền nhất quán trên các đường chuyển tiếp; cần kiểm chứng trên thiết bị và phiên bản Android được hỗ trợ.

**Tự kiểm tra quyền chia sẻ:** app ngoài không được đọc tùy ý một URI khác trong vùng lưu private; nó chỉ truy cập được nội dung URI được cấp quyền theo cơ chế Android. Không gửi đường dẫn file tuyệt đối của app riêng tư, không đặt ảnh/tệp nhạy cảm ở vị trí công khai không cần thiết và không coi `FLAG_GRANT_READ_URI_PERMISSION` là cho phép mọi tệp.

### 7.2. Khi thật sự cần export ContentProvider riêng

Nếu sản phẩm cung cấp API dữ liệu cho app khác, cần thiết kế rõ:

- `android:exported="true"` chỉ khi có consumer ngoài đã xác định.
- Các permission đọc/ghi (`android:readPermission`, `android:writePermission` hoặc cơ chế URI grants theo thiết kế) và quyền theo từng bản ghi.
- Giới hạn các đường URI, loại dữ liệu và thao tác `query`, `insert`, `update`, `delete`, `openFile`; kiểm tra input, identity của caller và tránh SQL injection/đọc đường dẫn ngoài vùng cho phép.
- Cơ chế phiên bản hóa hợp đồng và test bằng ứng dụng caller **khác UID**.

Thuộc tính `android:grantUriPermissions` **không có nghĩa mọi ứng dụng đều được phép đọc tất cả URI**. Quyền chỉ có hiệu lực với đối tượng URI/caller được hệ thống cấp phù hợp. Tương tự, exported `false` không thay thế kiểm tra dữ liệu nội bộ khi chính ứng dụng cấp một URI nhạy cảm cho bên ngoài.

## 8. Manifest merging: cấu hình thực tế đến từ đâu?

Một Android variant có thể có manifest từ:

```text
app/src/main/AndroidManifest.xml
app/src/dev/AndroidManifest.xml          # product flavor (ví dụ)
app/src/debug/AndroidManifest.xml        # build type (ví dụ)
app/src/devDebug/AndroidManifest.xml     # variant cụ thể nếu có
manifest từ các module thư viện/dependency
                 |
                 v
         Manifest Merger
                 |
                 v
      Manifest cuối trong APK/AAB
```

Công cụ Gradle hợp nhất các manifest theo **mức ưu tiên của source set và quy tắc merge**. Manifest của variant/build type/flavor/main và library có thứ tự ưu tiên; khi có nhiều flavor dimensions, thứ tự cũng phụ thuộc cấu hình của dự án. Không suy từ tên file rằng hai bản build có cùng exported. Phải xem **Merged Manifest** của variant được kiểm tra.

### 8.1. Thiết lập placeholder theo flavor

Ví dụ Kotlin DSL, phần minh họa nằm trong `android { ... }` của app module dùng Android Gradle Plugin:

```kotlin
flavorDimensions += "environment"

productFlavors {
    create("dev") {
        dimension = "environment"
        applicationIdSuffix = ".dev"
        manifestPlaceholders["taskLinkHost"] = "dev.example.invalid"
    }
    create("staging") {
        dimension = "environment"
        applicationIdSuffix = ".staging"
        manifestPlaceholders["taskLinkHost"] = "staging.example.invalid"
    }
    create("prod") {
        dimension = "environment"
        manifestPlaceholders["taskLinkHost"] = "app.example.invalid"
    }
}
```

Trong manifest nguồn, `android:host="${taskLinkHost}"` nhận giá trị theo variant. `${applicationId}` là placeholder đặc biệt hữu ích cho provider authority khi app có suffix khác nhau. Những host `example.invalid` này không tồn tại để được verify; thay bằng domain thật khi có sở hữu và cấu hình App Links phù hợp.

Các giá trị trong manifest và placeholder **được đóng vào ứng dụng và có thể kiểm tra từ APK**. Không đặt private key, mật khẩu, token backend hoặc bí mật ký phát hành trong manifest, `meta-data` hay Gradle `manifestPlaceholders`.

### 8.2. Thư viện có thể thêm component không nằm trong file của app

SDK quảng cáo, analytics, notification hoặc thư viện khác có thể khai báo receiver, service hoặc provider trong manifest của chính nó. Khi app thêm một dependency, **manifest sau merge có thể thay đổi dù app/src/main/AndroidManifest.xml không đổi**.

Quy trình review khi cập nhật SDK:

1. So sánh dependency mới và phiên bản trước.
2. Mở **Merged Manifest** của variant release thực tế.
3. Liệt kê mọi Activity, Service, Receiver, Provider và alias có `exported="true"`, xem từng `intent-filter`, permission, authority.
4. Hỏi thư viện dùng component để làm gì, có thể tắt hoặc giới hạn không, và điều kiện nào cần giữ để SDK hoạt động.
5. Chạy test chức năng liên quan và test caller bên ngoài sau khi thay đổi.

### 8.3. Dùng `tools` merge rules có mục đích

Khi cần loại một component không dùng do thư viện đóng góp, manifest ưu tiên cao có thể dùng namespace `tools` và quy tắc `tools:node="remove"`, ví dụ:

```xml
<manifest
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:tools="http://schemas.android.com/tools">
    <application>
        <!-- Chỉ dùng nếu đã xác minh component này thực sự không cần. -->
        <receiver
            android:name="com.vendor.sample.UnusedReceiver"
            tools:node="remove" />
    </application>
</manifest>
```

Đây là **minh họa quy tắc merge**, không phải lời khuyên xóa receiver của mọi SDK. `tools:node="remove"` có thể làm hỏng push notification, job scheduling hoặc chức năng SDK. `tools:replace="android:exported"` có thể được dùng khi cố ý thay thuộc tính và hiểu đúng hậu quả, nhưng **không được dùng để che lỗi bảo mật/thiếu kiến trúc**. Mỗi quy tắc override nên có lý do, owner và kiểm thử regression.

### 8.4. Kiểm tra bản merge và gói phát hành

Trong Android Studio, mở `AndroidManifest.xml` và xem **Merged Manifest** (cách hiển thị có thể khác theo phiên bản IDE). Chọn đúng build variant trước khi xem. Khi build qua Gradle, xem manifest merger report hoặc artifact manifest đã merge của variant; đường dẫn trong `build/intermediates` có thể thay đổi theo phiên bản Android Gradle Plugin.

Nếu đã có APK, Android SDK cung cấp các công cụ kiểm tra manifest đóng gói, ví dụ `apkanalyzer` (nếu Command-Line Tools đã cài và có trong PATH):

```bash
apkanalyzer manifest print /path/to/app-variant.apk
```

Đường dẫn là placeholder cần thay bằng APK thật; câu lệnh trên giúp kiểm tra manifest trong artifact, **không chứng minh tất cả runtime permission hoặc kiểm soát quyền đều đúng**. Với Android App Bundle, quy trình phân tích gói có thể cần bundletool hoặc công cụ tương đương; không tự lấy manifest của một APK debug làm bằng chứng cho AAB release.

## 9. Kiểm soát exposure bằng quy tắc review

Mỗi exported component cần có một **hồ sơ ngắn**; nếu không trả lời được các câu hỏi, chưa nên xuất công khai:

| Câu hỏi | Nội dung cần ghi |
|---|---|
| **Ai gọi?** | Launcher, browser/app links, ứng dụng được ký tin cậy, hệ thống hay caller bất kỳ |
| **Vì sao cần export?** | Một hành vi người dùng hoặc API tích hợp cụ thể |
| **Intent/URI hợp lệ?** | Action, scheme/host/path, MIME type, extras, giới hạn độ dài/kiểu |
| **Quyền và xác thực?** | Permission, user session, authorization theo tài nguyên |
| **Phản hồi khi input lỗi?** | Từ chối an toàn, không crash, không làm mất dữ liệu |
| **Ảnh hưởng đến offline?** | Có đọc dữ liệu local không, ứng xử thế nào khi thiếu mạng |
| **Ngăn spam hoặc lạm dụng?** | Idempotency, rate limiting, kiểm tra caller/hệ thống nếu phù hợp |
| **Ai sở hữu?** | Nhóm review, test, thời điểm rà soát sau nâng cấp thư viện |

### 9.1. Phân biệt ba lớp bảo vệ

```text
Lớp 1: Có đường vào không?
    android:exported; khai báo intent filter; cơ chế IPC

Lớp 2: Caller có được phép tương tác không?
    android:permission / permission signature / URI grant / platform rules

Lớp 3: Hành động trên dữ liệu cụ thể có hợp lệ không?
    login/session, kiểm tra quyền theo taskId, validate input,
    chính sách nghiệp vụ, lưu trữ/đồng bộ đúng trạng thái
```

Chỉ lớp 1 không giải quyết được lớp 2 và 3. Ngược lại, một API hợp lệ ở lớp 3 cũng không phải lý do export một Service không có consumer bên ngoài.

### 9.2. Những thay đổi SDK hoặc build type dễ làm sai chính sách

- Một thư viện mới thêm exported receiver; bản app không có file khai báo receiver đó nhưng APK có.
- Manifest `src/debug` thêm Activity nội bộ để kiểm thử, sau đó bị sao chép nhầm vào `main`.
- Flavor staging dùng host production vì thiếu placeholder hoặc giá trị override.
- Intent filter cho deep link có scheme/host quá rộng, khiến app nhận URL không thuộc nghiệp vụ.
- Developer đặt `exported=true` cho mọi component có intent filter chỉ để vượt lỗi build target API 31+.
- Provider được export theo giá trị mặc định, hoặc authority trùng giữa variant dev/prod.
- Giao diện tin tham số `taskId` của Intent mà không kiểm tra người dùng đang có quyền xem công việc đó.

## 10. Điều gì thay đổi khi chạy trên các phiên bản Android?

### 10.1. Target SDK và khai báo exported

Yêu cầu khai báo rõ exported cho Activity/Service/Receiver có intent filter là một thay đổi đáng chú ý khi target API 31+. Tuy nhiên, **chỉ đặt `targetSdk` thấp không làm thiết kế an toàn**, và các chính sách Google Play hoặc hệ điều hành về target API có thể thay đổi theo thời điểm phát hành. Kiểm tra các bản build thực tế với `compileSdk`, `minSdk`, `targetSdk` đã chọn và phiên bản Android đang hỗ trợ.

### 10.2. Quyền và component là hai câu chuyện khác nhau

Khai báo `<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />` (khi phù hợp với tính năng) không đồng nghĩa người dùng đã cấp quyền hoặc thông báo có thể hiển thị. Tương tự, nếu ứng dụng cần chụp ảnh, quyền camera/photo picker có hành vi riêng theo API level; exported của Activity tiếp nhận deep link **không cấp quyền** đọc ảnh hay dữ liệu công việc.

### 10.3. Background execution và vòng đời

Service được khai báo `exported=false` vẫn chịu hạn chế chạy nền; receiver có thể có thời gian xử lý ngắn và không nên thực hiện I/O nặng đồng bộ trong `onReceive`. Khi cần công việc có thể bị trì hoãn, cần network hoặc phải tiếp tục sau khi app không còn foreground, chọn cơ chế do Android khuyến nghị như WorkManager theo yêu cầu công việc. Việc process bị thu hồi, quyền bị từ chối hoặc thiết bị offline cần có test riêng.

### 10.4. PendingIntent, mutability và implicit intents

`PendingIntent` là năng lực để hệ thống hoặc bên nhận được phép thực thi một intent **với danh tính của app tạo**, nên lựa chọn component đích và mutability có tác động bảo mật. Ưu tiên explicit intent và `FLAG_IMMUTABLE` khi không cần người nhận chỉnh sửa dữ liệu; dùng `FLAG_MUTABLE` chỉ khi tính năng thực sự đòi hỏi, kiểm tra thêm giới hạn hệ điều hành theo target SDK. `android:exported=false` không phải lý do bỏ qua kiểm tra `PendingIntent` vì app có thể chủ động cấp năng lực gọi cho bên khác.

## 11. Quy trình audit một ứng dụng Android đang tồn tại

**Bước 1 — Xác định bản build cần xem.** Ghi rõ app ID, build variant, `targetSdk`, phiên bản thư viện quan trọng và APK/AAB sẽ phát hành. Nếu có `devDebug`, `stagingRelease`, `prodRelease`, phải phân biệt từng artifact.

**Bước 2 — Kiểm kê component.** Đọc manifest nguồn, Merged Manifest và manifest trong gói. Lập bảng cho từng Activity/Service/Receiver/Provider/alias gồm `name`, `exported`, `intent-filter`, quyền và nguồn đóng góp manifest (app, flavor, library).

**Bước 3 — Vẽ luồng caller.** Với các component export, ghi ai khởi chạy và input nào được phép. Không có caller ngoài hợp lệ thì đóng exported nếu không phá chức năng được yêu cầu.

**Bước 4 — Rà soát code phía nhận.** Ở mỗi entry point, kiểm tra input, quyền truy cập dữ liệu, xử lý trạng thái đăng nhập, khả năng gọi lặp, dữ liệu offline và lỗi mạng.

**Bước 5 — Tạo thử nghiệm liên ứng dụng.** Dùng **một ứng dụng thử khác applicationId và UID**, không có permission đặc biệt, để thử gọi các entry point. Thêm một app thử **đủ permission/chữ ký** nếu sản phẩm có tích hợp được bảo vệ. Việc `adb shell am start` có thể sử dụng danh tính `shell` với quyền đặc biệt, nên **không dùng riêng lệnh ADB để chứng minh** app ngoài thông thường được/không được gọi component.

**Bước 6 — Kiểm tra trạng thái không bình thường.** Thử URI thiếu task ID, ID quá dài, extras sai kiểu, app chưa đăng nhập, nhiệm vụ không tồn tại, mạng tắt, app process bị thu hồi. Xác nhận không có rò dữ liệu hoặc xóa/sửa trái phép.

**Bước 7 — Test lại sau cập nhật dependency.** Manifest của thư viện có thể thêm/bớt component; việc nâng SDK cần qua review như thay đổi mã có tác động bảo mật.

**Bước 8 — Ghi quyết định và kết quả.** Chỉ đánh dấu PASS nếu đã thử trên artifact và môi trường xác định. Không khẳng định secure tuyệt đối chỉ vì kiểm tra XML thành công.

## 12. Ma trận kiểm thử manifest và component được export

Chuẩn bị một bản `devDebug`, một bản `prodRelease` (hoặc variant đại diện đúng cấu hình phát hành) và một **ứng dụng kiểm thử bên ngoài** không có quyền đặc biệt. Nếu tính năng App Links dùng domain chưa cấu hình xác minh, ghi test verification là `BLOCKED`; vẫn có thể kiểm tra parser và exported bằng kịch bản được kiểm soát.

| Mã | Thao tác và điều kiện | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| **MAN-01** | Xem Merged Manifest của dev và prod | Kiểm kê đủ component, nguồn khai báo, intent filters và exported của từng variant | Bảng component + ảnh/report merger |
| **MAN-02** | Mở app từ launcher | `MainActivity` mở đúng, đã khai báo launcher exported `true` | Ảnh thiết bị + manifest artifact |
| **MAN-03** | App khác gọi explicit intent đến `TaskDetailActivity` | Bị từ chối theo chính sách Android, không mở màn hình private | Kết quả ứng dụng caller thường, không chỉ shell |
| **MAN-04** | App khác gửi HTTPS link đúng pattern | `TaskLinkActivity` được phân giải khi cấu hình phù hợp; quyền xem task vẫn được kiểm tra | Intent/URI, ảnh kết quả, trạng thái login |
| **MAN-05** | Gửi URI sai host, sai path, ID không hợp lệ hoặc quá dài | Không mở dữ liệu trái phép; báo lỗi/điều hướng an toàn | Danh sách URI thử và kết quả |
| **MAN-06** | Mở link tới task không có quyền truy cập | Không lộ tiêu đề/nội dung task, không bypass xác thực | Kết quả và kiểm tra dữ liệu |
| **MAN-07** | App khác gửi broadcast vào `ReminderReceiver` không export | Không thể kích hoạt receiver bằng lời gọi ngoài thông thường | Kết quả app caller |
| **MAN-08** | App không cùng chữ ký gọi `TrustedImportReceiver` (nếu có) | Bị từ chối theo permission signature; app hợp lệ được phép trong phạm vi hợp đồng | Báo cáo hai loại caller; `N/A` nếu không có |
| **MAN-09** | Chia sẻ một báo cáo qua `FileProvider` | App nhận chỉ đọc được URI được cấp quyền; không đọc file private khác | URI thử, kết quả đọc/deny |
| **MAN-10** | Build khi target API 31+ có component có intent filter | Có khai báo `android:exported` tường minh, không có lỗi cài/build tương ứng | Merged Manifest, log build |
| **MAN-11** | Thêm/cập nhật SDK có khai báo manifest | Không phát sinh component export ngoài chủ đích, hoặc có giải trình/test | Diff report, review |
| **MAN-12** | Kiểm tra host/authority dev và prod | Host/app ID/provider authority khác nhau đúng thiết kế, không trỏ nhầm môi trường | Manifest của hai artifact |
| **MAN-13** | Mở từ deep link khi offline/chưa đăng nhập | Không crash; cho phép truy cập dữ liệu local chỉ khi có quyền, hoặc hướng dẫn phù hợp | Video/ảnh/log đã làm sạch |
| **MAN-14** | Thử xoay màn hình, chuyển nền, khởi động lại và gọi lại | Không xử lý lặp nguy hiểm, mất dữ liệu hay rò Activity/Receiver | Quan sát lifecycle, log cần thiết |
| **MAN-15** | Kiểm tra bản release trên máy Android thật | Các entry point chính hoạt động theo điều kiện quyền và target SDK | Build ID, OS/API, kết quả thực tế |

Với mỗi ca, ghi `PASS`, `FAIL`, `BLOCKED` hoặc `N/A`, kèm lý do. Đặc biệt, không thử truy cập trái phép vào ứng dụng của người khác; chỉ dùng ứng dụng và tài khoản/thiết bị mà nhóm có quyền kiểm thử.

### Mẫu biên bản một component

```text
Component: .links.TaskLinkActivity
Artifact: prodRelease / [app version thực tế]
Target SDK: [giá trị từ build]
Source manifest: app/src/main + [source khác nếu có]
Merged exported: true
Intent filter: ACTION_VIEW, HTTPS, host/path đã xét
Caller hợp lệ: browser / verified link hoặc app theo thiết kế
Quyền nghiệp vụ: phải đăng nhập và được xem taskId
Input thử: [URI hợp lệ, URI sai host, thiếu ID, ID chưa được phép]
Offline: [kết quả đã thử]
Result: PASS / FAIL / BLOCKED
Owner / ngày review: [thực tế]
Evidence: [log/ảnh đã ẩn dữ liệu cá nhân]
```

## 13. Bài thực hành: audit và sửa một manifest chưa an toàn

### Đề bài

Một bản ứng dụng Android mẫu có:

- `MainActivity` có `MAIN` + `LAUNCHER`, chưa khai báo exported.
- `TaskDetailActivity` chỉ dùng nội bộ nhưng hiện có `android:exported="true"`.
- `TaskLinkActivity` nhận `https://app.example.invalid/tasks/<id>`, chưa kiểm tra quyền xem dữ liệu.
- `ReminderReceiver` là receiver nội bộ nhưng đang `exported="true"`.
- `FileProvider` dùng để chia sẻ báo cáo, đang đặt `exported="true"` vì tưởng như vậy mới chia sẻ được.
- Một thư viện thêm receiver mới vào manifest sau merge; chưa ai biết receiver này có export hay không.

Ứng dụng dự kiến hỗ trợ Android có target API 31+ và có hai bản dev/prod. Yêu cầu nghiệp vụ: **người dùng vẫn mở app từ launcher, có thể mở công việc từ link nếu được phép, chia sẻ đúng tệp được chọn và lưu công việc ngoại tuyến**.

Thực hiện:

1. Liệt kê các component, xác định exported mong muốn và giải thích **caller nào cần quyền truy cập**.
2. Sửa launcher để có `android:exported="true"`, đặt hai component nội bộ về `false`.
3. Đề xuất kiểm tra `scheme`, `host`, đường dẫn, `taskId`, trạng thái đăng nhập và quyền xem công việc trước khi điều hướng từ deep link.
4. Sửa `FileProvider` theo mô hình `exported="false"`, `grantUriPermissions="true"`, một thư mục export được giới hạn; mô tả cách gửi URI cho app nhận.
5. Đọc Merged Manifest của hai variant; ghi những component đến từ thư viện, kiểm tra exported và permission; chỉ dùng `tools:node`/override nếu có giải thích và test.
6. Thiết kế tối thiểu năm test thực thi, trong đó có **một ứng dụng caller khác**, một ca URI sai quyền, một ca offline và một ca so sánh dev/prod.
7. Ghi rõ phần nào đã chạy trên emulator, phần nào đã chạy trên máy thật, phần nào chưa kiểm chứng; không tự đánh dấu PASS khi chưa thực hiện.

### Bảng đáp án tự định hướng

| Thành phần | Hướng cấu hình đề xuất | Lý do |
|---|---|---|
| Launcher `MainActivity` | `true` | Launcher là caller bên ngoài |
| `TaskDetailActivity` | `false` | Chỉ cần điều hướng nội bộ |
| `TaskLinkActivity` | `true`, intent filter hẹp, validate/authorize | Là entry point từ link; input không đáng tin |
| `ReminderReceiver` nội bộ | `false` | Không có yêu cầu app ngoài gửi |
| `FileProvider` | `false`, cho phép URI grant có giới hạn | Chia sẻ một tệp không có nghĩa export cả provider |
| Receiver của thư viện | **Chưa quyết định trước khi audit** | Phải biết consumer, quyền và hành vi SDK |

Đây là **định hướng**, không thay thế kiểm thử. Ví dụ, nếu `ReminderReceiver` thật sự cần nhận một broadcast từ ứng dụng khác, yêu cầu nghiệp vụ đã thay đổi và cần xem lại export/permission thay vì máy móc giữ `false`.

### Tiêu chí hoàn thành

- [ ] Có bảng kiểm kê component từ **manifest đã merge** của đúng variant, không chỉ từ manifest nguồn.
- [ ] Mỗi component được export có mục đích, caller và cơ chế kiểm tra dữ liệu/quyền rõ ràng.
- [ ] Launcher vẫn hoạt động; component nội bộ không bị public ngoài ý muốn.
- [ ] Deep link có xử lý input sai, quyền người dùng và tình trạng không mạng.
- [ ] FileProvider chỉ cấp quyền đọc tạm thời cho URI được chọn, không chia sẻ toàn bộ vùng dữ liệu riêng tư.
- [ ] Có đánh giá component do thư viện phụ thuộc thêm và sự khác nhau giữa dev/prod.
- [ ] Có test bằng ứng dụng caller không có quyền đặc biệt, không chỉ dựa vào `adb shell`.
- [ ] Không đưa token, tệp dữ liệu thật, đường dẫn bí mật hoặc thông tin riêng tư vào bằng chứng kiểm thử.

### Câu hỏi tự kiểm tra

1. Vì sao sửa lỗi Android 12 bằng cách đặt `android:exported="true"` cho tất cả component là nguy hiểm?
2. Nếu một Activity có `exported=true` và intent filter chỉ nhận `ACTION_VIEW`, app ngoài còn có thể thử gọi nó bằng explicit intent không? Cần bảo vệ gì?
3. Vì sao `<uses-permission>` không thay thế `android:permission` của component và cũng không thay thế kiểm tra quyền truy cập một công việc?
4. Tại sao `FileProvider` chia sẻ được tệp dù `android:exported="false"`? Cần đảm bảo điều kiện cấp URI nào?
5. Vì sao xem duy nhất `app/src/main/AndroidManifest.xml` chưa đủ để biết bản `prodRelease` có receiver nào được export?
6. Khi kiểm thử một component private, vì sao chỉ chạy `adb shell am start` chưa đủ để kết luận app bên ngoài thông thường có gọi được hay không?
7. Việc chuyển `TaskSyncService` sang Kotlin hoặc khai báo `exported=false` có làm tác vụ nền tự vượt giới hạn của Android không?

**Kết luận:** quản lý manifest là quản lý **cấu hình, khả năng tích hợp và bề mặt tấn công** của ứng dụng. Chọn `android:exported` theo caller thực sự cần thiết, đặt quyền và kiểm tra dữ liệu ở đúng lớp, xem manifest cuối cùng sau merge, rồi kiểm chứng trên artifact và thiết bị thật. Cách làm đó bảo vệ ứng dụng Android khi dự án mở rộng thư viện, tăng số feature, thêm deep link, lưu trữ ngoại tuyến và tác vụ nền.
