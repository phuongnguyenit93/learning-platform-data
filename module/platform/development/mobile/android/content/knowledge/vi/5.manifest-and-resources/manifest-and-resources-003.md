# Chọn giá trị exported theo phạm vi truy cập component

## Mục tiêu học tập

Trong chương **Manifest và tài nguyên** của lộ trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài này tập trung vào một quyết định cụ thể: **khi nào đặt `android:exported="true"` hoặc `android:exported="false"`** cho thành phần khai báo trong `AndroidManifest.xml`.

Sau bài học, bạn có thể:

1. Giải thích `android:exported` kiểm soát phạm vi gọi từ ứng dụng khác, không quyết định màn hình có hiển thị hay một tác vụ có chạy nền hay không.
2. Chọn giá trị phù hợp cho `<activity>`, `<service>`, `<receiver>` và `<provider>` theo **người cần truy cập**.
3. Nhận diện yêu cầu khai báo tường minh `android:exported` khi ứng dụng nhắm Android 12 (API 31) trở lên.
4. Phân biệt việc **mở component** với việc **cấp quyền gọi component**, cũng như cấp quyền truy cập **một URI**.
5. Rà soát Merged Manifest và các luồng gọi thực tế để tránh vô tình công khai một điểm vào có dữ liệu nhạy cảm.

**Bối cảnh xuyên suốt:** ứng dụng học ngoại tuyến `com.example.learning` viết bằng Kotlin và Jetpack Compose. Ứng dụng có màn hình khởi động, màn hình chi tiết bài, liên kết mở bài từ trình duyệt, tác vụ đồng bộ tiến độ bằng WorkManager, receiver nội bộ và chức năng chia sẻ PDF với ứng dụng khác. Phần minh họa dùng các tên lớp giả định; để chạy được, dự án phải có lớp, tài nguyên, quyền và cấu hình tương ứng.

---

## 1. `android:exported` thực sự quyết định điều gì?

Android có bốn loại **app component** chính được khai báo trong Manifest: Activity, Service, BroadcastReceiver và ContentProvider. Mỗi component có thể được Android hoặc thành phần khác kích hoạt thông qua cơ chế phù hợp.

Thuộc tính `android:exported` cho biết **component có được công bố để ứng dụng khác truy cập hay không**, với một số ngoại lệ/điều kiện hệ thống và quyền cụ thể. Nó nằm trên thẻ khai báo component, ví dụ:

~~~xml
<activity
    android:name=".LessonDetailActivity"
    android:exported="false" />
~~~

Cách hiểu thực dụng:

- `true`: component **có thể** được ứng dụng khác gọi hoặc truy cập qua cơ chế tương ứng, nếu thỏa các điều kiện khác như quyền, intent matching hoặc chính sách hệ thống.
- `false`: component dành cho phạm vi ứng dụng sở hữu (và một số trường hợp UID/hệ thống được Android cho phép); ứng dụng thông thường có UID khác không thể chỉ dựa vào tên component để gọi nó.
- Giá trị này **không tự động** bật/tắt component. `android:enabled` là thuộc tính khác.
- Giá trị này **không tự động** cấp quyền truy cập nội dung bí mật. Component công khai vẫn cần kiểm soát đầu vào và quyền; component nội bộ vẫn có thể chứa lỗi logic.

Một `Activity` có thể `exported=false` nhưng vẫn được mở bình thường khi người dùng đi từ màn hình danh sách sang màn hình chi tiết bên **trong cùng app**. Ngược lại, một Activity có `exported=true` không nhất thiết tự xuất hiện trên launcher: để có biểu tượng mở ứng dụng cần cấu hình `MAIN`/`LAUNCHER` thích hợp.

### 1.1. Bảng phân biệt nhanh

| Thành phần | `true` cho phép điều gì từ bên ngoài? | Khi nào ưu tiên `false`? |
|---|---|---|
| `<activity>` | Ứng dụng khác có thể khởi chạy Activity nếu đáp ứng điều kiện | Màn hình điều hướng nội bộ, quản trị nội bộ, màn hình đòi hỏi phải đi qua luồng của ứng dụng |
| `<service>` | App khác có thể yêu cầu start/bind Service | Service chỉ phục vụ UI/repository của ứng dụng |
| `<receiver>` | Có thể nhận broadcast từ nguồn ngoài ứng dụng theo cơ chế phù hợp | Receiver xử lý broadcast do chính ứng dụng phát |
| `<provider>` | App khác có thể truy cập content URI, tùy quyền được đặt | Database/provider dùng riêng; chia sẻ tệp chọn lọc bằng `FileProvider` với URI grant |

**Không có `android:exported` dành cho Composable, ViewModel, DAO Room hoặc Worker của WorkManager.** Những lớp đó thuộc tầng giao diện, trạng thái, lưu trữ hoặc điều phối tác vụ; chúng không phải những component khai báo bằng một trong bốn thẻ trên.

---

## 2. Quy tắc lựa chọn: bắt đầu từ người cần gọi component

Đừng suy ra `exported=true` chỉ vì một component có `<intent-filter>`. Một intent-filter mô tả **loại intent mà component nhận**, còn `exported` mô tả **phạm vi bên gọi được phép tiếp cận**.

Để chọn giá trị, trả lời lần lượt:

1. **Ai khởi động hoặc truy cập component?** Chỉ code trong app, launcher, trình duyệt, ứng dụng đối tác, app gửi broadcast, hay ContentResolver của app khác?
2. **Có cần truy cập từ UID/app khác không?** Nếu **không**, đặt `false`. Nếu **có**, cân nhắc `true` cùng cơ chế bảo vệ.
3. **Có cách chia sẻ hẹp hơn không?** Ví dụ muốn gửi **một tệp PDF**, dùng provider riêng tư và cấp quyền đọc một URI tạm thời, thay vì công khai cả provider.
4. **Có quyền hoặc xác thực cần thiết không?** `exported=true` chỉ mở điểm tiếp nhận; không chứng minh bên gọi đáng tin.
5. **Là sự kiện do hệ thống phát hay do app bên ngoài phát?** Với receiver, một số broadcast hệ thống vẫn tới receiver `exported=false`; broadcast của ứng dụng ngoài thường cần `true` hoặc phương án giao tiếp khác.
6. **Có `intent-filter` và ứng dụng nhắm Android 12+ không?** Nếu có, Activity/Service/Receiver phải khai báo `exported` tường minh dù giá trị là `false`.

~~~mermaid
flowchart TD
    A[Chọn một Activity, Service, Receiver hoặc Provider] --> B{App khác có cần gọi hoặc đọc không?}
    B -->|Không| C[Đặt exported false]
    B -->|Có| D{Chỉ cần chia sẻ URI tệp cụ thể?}
    D -->|Có| E[Provider false + cấp quyền URI tạm thời]
    D -->|Không| F[Đặt exported true khi thật sự cần]
    F --> G[Giới hạn bằng permission, xác thực và kiểm tra đầu vào]
    C --> H[Kiểm tra các caller nội bộ và Manifest]
    E --> H
    G --> H
    H --> I[Kiểm tra Merged Manifest và hành vi thực tế]
~~~

Sơ đồ là nguyên tắc mặc định. Các ngoại lệ do hệ thống Android, UID chung, component đặc biệt hoặc yêu cầu tích hợp cụ thể cần được đối chiếu với tài liệu API đang sử dụng.

---

## 3. Android 12 trở lên: khi nào bắt buộc khai báo tường minh?

Đối với ứng dụng có **`targetSdkVersion >= 31`** chạy trên thiết bị **Android 12 (API 31) trở lên**, mọi **Activity, Service và BroadcastReceiver có ít nhất một `<intent-filter>`** phải khai báo rõ `android:exported="true"` hoặc `android:exported="false"`.

Nếu thiếu, dự án có thể báo lỗi khi xử lý Manifest, và ứng dụng không cài được trên thiết bị chạy Android 12+.

Ví dụ **không hợp lệ trong điều kiện trên**:

~~~xml
<activity android:name=".MainActivity">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

Ví dụ **hợp lệ**:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

**Vì sao phải là `true`?** Launcher là thành phần bên ngoài ứng dụng cần khởi chạy Activity này. Nếu đặt `false`, launcher thông thường không mở được điểm vào theo ý định.

### 3.1. Không chỉ riêng launcher

| Khai báo | Có intent-filter? | Trên target 31+ và thiết bị Android 12+: phải ghi exported? | Chọn giá trị theo nhu cầu |
|---|---|---|---|
| Activity launcher | Có | **Có** | `true` |
| Activity deep link được trình duyệt mở | Có | **Có** | `true` |
| Activity chỉ đi từ màn hình nội bộ | Không | Không bắt buộc bởi riêng quy tắc này | Nên ghi `false` |
| Service nhận action nội bộ từ app | Có | **Có** | Thường `false` |
| Receiver chỉ nhận một broadcast nội bộ | Có | **Có** | Thường `false` |
| Provider dữ liệu nội bộ | Không dùng quy tắc intent-filter của ba loại trên | Không thuộc yêu cầu Android 12 nói trên | Nên ghi `false` |

**Không dùng lỗi build để quyết định `true`:** thêm `true` vào tất cả component chỉ để hết lỗi có thể làm tăng bề mặt gọi từ bên ngoài. Phải chọn theo phạm vi truy cập thực.

### 3.2. Đừng dựa vào giá trị mặc định

Trên các phiên bản/hợp đồng API truyền thống:

- Activity, Service và Receiver: khi có intent-filter, giá trị mặc định từng có thể là `true`; không có filter thì thường mặc định `false`.
- Provider: trên thiết bị Android API 17+ với ứng dụng nhắm API 17+, giá trị mặc định là `false`; thiết bị API 16 trở xuống có hành vi lịch sử coi provider như được export.
- `<activity-alias>` cũng có thuộc tính `android:exported` riêng, cần xét nếu dự án dùng launcher alias hoặc alias deep link.

Ngay cả khi một khai báo chưa bị quy tắc Android 12 buộc ghi giá trị, **nên đặt tường minh** để reviewer hiểu ý định và tránh phụ thuộc mặc định/manifest merge.

Nguồn chính thức: [Thay đổi trên Android 12 khi export component](https://developer.android.com/about/versions/12/behavior-changes-12), [Intents và intent filters](https://developer.android.com/guide/components/intents-filters), [Provider manifest element](https://developer.android.com/guide/topics/manifest/provider-element).

---

## 4. Activity: launcher công khai, màn hình nội bộ riêng tư

### 4.1. Activity nhận điểm vào launcher — `true`

Giả sử Compose UI bắt đầu từ `MainActivity : ComponentActivity`:

~~~kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.Text

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { Text("Ứng dụng học ngoại tuyến") }
    }
}
~~~

Khai báo launcher:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

Launcher là bên khởi chạy từ ngoài tiến trình ứng dụng. `exported=true` là lựa chọn đúng cho điểm vào này.

### 4.2. Activity chỉ mở qua điều hướng trong app — `false`

Ứng dụng có màn hình chỉnh sửa tiến độ học, chỉ được mở sau khi người dùng đăng nhập và qua luồng nội bộ:

~~~xml
<activity
    android:name=".EditProgressActivity"
    android:exported="false" />
~~~

Kotlin trong cùng ứng dụng vẫn có thể tạo intent tường minh:

~~~kotlin
val intent = Intent(this, EditProgressActivity::class.java)
startActivity(intent)
~~~

`exported=false` **không ngăn** Activity khác trong cùng app mở màn hình này. Tuy nhiên, nó hạn chế app khác gọi thẳng component bằng tên lớp.

Với ứng dụng một Activity + Navigation Compose, các route như `lesson/{id}`, `progress` hoặc `profile` là đích điều hướng bên trong Compose. Chúng **không tự trở thành** Activity khai báo riêng, nên không có thuộc tính `exported` ở cấp Composable. Chỉ điểm vào Android đưa dữ liệu từ bên ngoài vào cây navigation mới cần quyết định export.

### 4.3. Activity nhận deep link / Android App Links — `true` và kiểm tra đầu vào

Nếu trình duyệt cần mở liên kết `https://learn.example.com/lesson/42` vào app, điểm nhận link cần cho phép app khác khởi chạy:

~~~xml
<activity
    android:name=".LessonLinkActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="learn.example.com"
            android:pathPrefix="/lesson/" />
    </intent-filter>
</activity>
~~~

Đây là mẫu minh họa: `android:autoVerify="true"` là yêu cầu kiểm chứng Android App Links, cần cấu hình liên kết website và chữ ký ứng dụng đúng; **không** tự bảo đảm domain đã được xác minh.

Khi Activity nhận Intent, phải kiểm tra các trường URI và quyền của người dùng:

~~~kotlin
import android.net.Uri

fun lessonIdFromLink(uri: Uri?): String? {
    if (uri?.scheme != "https") return null
    if (uri.host != "learn.example.com") return null

    val parts = uri.pathSegments
    if (parts.size != 2 || parts[0] != "lesson") return null

    return parts[1].takeIf { it.matches(Regex("[A-Za-z0-9_-]{1,64}")) }
}
~~~

Ví dụ trên chỉ kiểm tra **cú pháp/định dạng** ID. Ứng dụng vẫn phải xác minh quyền xem bài và trạng thái đăng nhập ở tầng dữ liệu trước khi hiển thị nội dung. Không lấy việc link có đúng host hay không làm bằng chứng người gọi đáng tin. Không tin các extra như `isAdmin=true`, `paid=true` hoặc `skipLogin=true` đến từ intent bên ngoài.

**Điểm cần nhớ:** component `exported=true` có thể bị gọi bằng **explicit intent** ngay cả khi app khác không dùng đúng đường implicit intent-filter thông thường; không dựa vào filter làm cơ chế xác thực/chống truy cập trái phép.

---

## 5. Service: chỉ công khai khi có đối tượng bên ngoài thực sự cần start/bind

Một `Service` không có giao diện riêng. Thuộc tính `exported` quyết định việc **app khác** có thể yêu cầu start hoặc bind Service hay không; nó **không** quyết định Service được chạy nền vô hạn hay có thể bỏ qua giới hạn foreground-service của Android.

### 5.1. Service nội bộ — `false`

Giả sử ứng dụng vẫn có một `LocalPlaybackService` phục vụ tính năng phát audio riêng trong app:

~~~xml
<service
    android:name=".LocalPlaybackService"
    android:exported="false" />
~~~

Activity của chính app có thể gọi bằng intent tường minh, tùy mô hình Service và giới hạn hệ thống:

~~~kotlin
val intent = Intent(this, LocalPlaybackService::class.java)
// Chỉ minh họa đích intent; cách khởi chạy tùy loại Service,
// Android version và chính sách chạy nền.
~~~

**Không dùng `true` chỉ vì Service phát media khi khóa màn hình.** Foreground/background là **thời gian và điều kiện thực thi**; exported là **phạm vi app khác được gọi**. Chỉ khi các bộ điều khiển bên ngoài cần truy cập một API media session cụ thể, bạn mới xem xét khả năng export và các quyền/kiểm soát truy cập tương ứng theo Media3.

Trong lộ trình có Room và WorkManager, việc đồng bộ tiến độ khi mạng trở lại thường được thiết kế bằng **WorkManager** với network constraints, không giữ một Service chạy liên tục để thăm dò kết nối. `CoroutineWorker` không được khai báo `<service android:exported=...>` trong Manifest của ứng dụng như một API trực tiếp cho bên ngoài.

### 5.2. Service do ứng dụng đối tác gọi — cân nhắc `true` + permission

Nếu một ứng dụng đối tác cần bind vào Service cung cấp số liệu học tập, có thể khai báo permission chuyên biệt:

~~~xml
<!-- Trực tiếp dưới <manifest>, không đặt trong <application> -->
<permission
    android:name="com.example.learning.permission.ACCESS_PARTNER_API"
    android:protectionLevel="signature" />

<!-- Bên trong <application> -->
<service
    android:name=".PartnerProgressService"
    android:exported="true"
    android:permission="com.example.learning.permission.ACCESS_PARTNER_API" />
~~~

`signature` chỉ cho ứng dụng được cấp quyền tương ứng khi đáp ứng điều kiện chữ ký theo quy tắc Android. Ứng dụng đối tác cần khai báo yêu cầu permission và được hệ thống cấp quyền; **không** có nghĩa rằng mọi ứng dụng cài trên máy đều được phép bind. Nếu đối tác không cùng điều kiện chứng chỉ ký, phải thiết kế phương án ủy quyền/xác thực khác phù hợp với API công khai.

Ngay cả khi có `android:permission`, Service vẫn phải kiểm tra dữ liệu đầu vào và có thể phải kiểm tra danh tính/ủy quyền đối với từng thao tác đặc quyền. Đừng coi permission là giải pháp thay thế toàn bộ cho kiểm tra logic nghiệp vụ.

---

## 6. BroadcastReceiver: phân biệt nguồn gửi broadcast

Receiver xử lý `Intent` được phát từ ứng dụng hoặc hệ thống. Quy tắc export phụ thuộc **ai gửi**, không phụ thuộc tên class có chữ `Receiver` hay việc có `intent-filter`.

### 6.1. Receiver nhận broadcast nội bộ — `false`

Giả sử chính ứng dụng gửi action báo cập nhật bài học:

~~~xml
<receiver
    android:name=".InternalUpdateReceiver"
    android:exported="false">
    <intent-filter>
        <action android:name="com.example.learning.LESSON_UPDATED" />
    </intent-filter>
</receiver>
~~~

Gửi đến receiver tường minh trong cùng ứng dụng:

~~~kotlin
val intent = Intent(this, InternalUpdateReceiver::class.java).apply {
    action = "com.example.learning.LESSON_UPDATED"
}
sendBroadcast(intent)
~~~

Ví dụ có `<intent-filter>` và ghi `exported="false"` tường minh, phù hợp với yêu cầu Android 12+. Nếu chỉ cần thông báo thay đổi trạng thái giữa các lớp trong cùng tiến trình, bạn cũng nên cân nhắc luồng dữ liệu từ repository/Room/StateFlow để tránh dùng broadcast cho bài toán vốn là state management.

### 6.2. Receiver nhận từ một ứng dụng khác — `true`, thường kèm quyền

Khi một ứng dụng đối tác phải gửi broadcast đến receiver, `exported=true` có thể cần thiết. Đặt permission nếu action có tác dụng nhạy cảm:

~~~xml
<!-- Permission signature đã khai báo ở cấp <manifest> -->
<receiver
    android:name=".PartnerResultReceiver"
    android:exported="true"
    android:permission="com.example.learning.permission.ACCESS_PARTNER_API">
    <intent-filter>
        <action android:name="com.example.learning.PARTNER_RESULT" />
    </intent-filter>
</receiver>
~~~

Trong `onReceive()` cần tiếp tục kiểm tra action, cấu trúc payload và dữ liệu hợp lệ. Receiver không phải nơi xử lý công việc dài như tải toàn bộ khóa học hoặc đồng bộ mạng; hãy chuyển tác vụ có thể trì hoãn sang WorkManager nếu phù hợp.

**Đặc biệt:** với ứng dụng nhắm Android 8.0 (API 26)+, nhiều broadcast **implicit** không được đăng ký trong Manifest, trừ những loại được miễn. `exported=true` **không** vượt qua hạn chế đó. Cần chọn API nhận sự kiện phù hợp (đăng ký động, scheduling, WorkManager, v.v.).

### 6.3. Receiver nhận broadcast hệ thống

Một số broadcast do **hệ thống** gửi có thể được nhận ngay cả khi `exported=false`. Vì vậy, câu “receiver nghe sự kiện Android thì luôn phải true” là sai.

Tuy nhiên, không phải mọi nguồn mang tên “hệ thống” đều phát từ cùng UID: một số broadcast bắt nguồn từ ứng dụng đặc quyền (ví dụ các thành phần hệ thống của nhà sản xuất), nên tình huống cụ thể có thể cần khả năng nhận broadcast từ ngoài app và cơ chế permission tương ứng. Đừng sao chép cấu hình receiver cho `BOOT_COMPLETED`, Bluetooth, telephony hay broadcast từ hãng sản xuất mà không kiểm tra tài liệu chính thức của **action đó**.

Receiver đăng ký **động** bằng `ContextCompat.registerReceiver(...)` có cờ `RECEIVER_EXPORTED` / `RECEIVER_NOT_EXPORTED` riêng. Những cờ này áp dụng cho lần đăng ký **runtime**, không phải thuộc tính Manifest:

~~~kotlin
ContextCompat.registerReceiver(
    context,
    receiver,
    IntentFilter("com.example.learning.LESSON_UPDATED"),
    ContextCompat.RECEIVER_NOT_EXPORTED
)
~~~

Mẫu đăng ký động cần import `android.content.IntentFilter` và `androidx.core.content.ContextCompat`, đồng thời hủy đăng ký bằng `unregisterReceiver(receiver)` ở vòng đời thích hợp. Nếu receiver chỉ cần nghe từ nguồn trong app, `RECEIVER_NOT_EXPORTED` là lựa chọn tương ứng.

---

## 7. ContentProvider: phân biệt provider công khai và cấp quyền URI từng lần

`ContentProvider` cung cấp dữ liệu cho các thành phần khác thông qua `content://` URI và `ContentResolver`. `android:exported` ở provider kiểm soát **truy cập vào provider từ app khác**, nhưng Android còn hỗ trợ cấp quyền truy cập **một URI cụ thể** cho ứng dụng nhận.

### 7.1. Provider chứa dữ liệu nội bộ — `false`

Giả sử ứng dụng có một provider riêng để các thành phần trong app đọc tiến độ:

~~~xml
<provider
    android:name=".InternalProgressProvider"
    android:authorities="com.example.learning.internalprogress"
    android:exported="false" />
~~~

`exported=false` phù hợp nếu không có yêu cầu đưa toàn bộ API provider cho app khác. Đừng chuyển Room database thành provider công khai chỉ vì ứng dụng đang dùng Room: **Room DAO** và **ContentProvider** là hai cơ chế khác nhau.

### 7.2. Chia sẻ một PDF: `FileProvider` vẫn `false`

Giả sử người học nhấn **Chia sẻ tài liệu PDF** trong màn hình Compose. Mục tiêu là cấp cho ứng dụng email quyền đọc **một tài liệu được chọn**, không cho phép bên ngoài tra cứu toàn bộ file nội bộ.

Bước 1 — khai báo `FileProvider`:

~~~xml
<provider
    android:name=".LessonFileProvider"
    android:authorities="com.example.learning.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/shared_file_paths" />
</provider>
~~~

Lớp Kotlin tương ứng:

~~~kotlin
import androidx.core.content.FileProvider

class LessonFileProvider : FileProvider()
~~~

Bước 2 — tạo `res/xml/shared_file_paths.xml` để giới hạn vùng được phép chia sẻ:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="lesson_pdfs"
        path="exports/" />
</paths>
~~~

Bước 3 — lấy `content://` URI và cấp quyền đọc khi người học chia sẻ:

~~~kotlin
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareLessonPdf(activity: Activity) {
    // Giả sử file đã tồn tại và nằm trong filesDir/exports/.
    val file = File(activity.filesDir, "exports/lesson-42.pdf")
    val uri = FileProvider.getUriForFile(
        activity,
        "com.example.learning.fileprovider",
        file
    )

    val shareIntent = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            activity.contentResolver,
            "lesson-42.pdf",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    activity.startActivity(
        Intent.createChooser(shareIntent, "Chia sẻ tài liệu")
    )
}
~~~

Ở đây:

- `exported="false"` không cho app ngoài truy cập provider một cách rộng rãi.
- `grantUriPermissions="true"` và `FLAG_GRANT_READ_URI_PERMISSION` cho phép hệ thống cấp quyền **tạm thời** cho URI được chia sẻ.
- `shared_file_paths.xml` giới hạn những đường dẫn có thể tạo URI. Không nên sử dụng cấu hình chia sẻ toàn bộ thư mục root nếu không cần.
- Chuỗi `authority` trong Manifest và lời gọi `getUriForFile()` phải khớp, duy nhất theo ứng dụng thực tế.
- Không dùng `file://` thay cho cơ chế `content://` và quyền đọc URI.

Đây là ví dụ quan trọng nhất cho thấy **“cần chia sẻ dữ liệu ra ngoài” không đồng nghĩa “đặt provider exported=true”**.

### 7.3. Provider là API dữ liệu công khai — chỉ `true` khi thật sự cần

Khi ứng dụng đối tác cần truy vấn danh mục được cho phép qua `ContentResolver.query()`, bạn có thể phải export provider:

~~~xml
<provider
    android:name=".PublicCatalogProvider"
    android:authorities="com.example.learning.catalog"
    android:exported="true"
    android:readPermission="com.example.learning.permission.READ_CATALOG" />
~~~

Đây mới là **phác thảo khai báo**. Phải khai báo permission `READ_CATALOG` với protection level thích hợp, xác định app nào được cấp quyền và thực hiện phương thức provider đúng hợp đồng. Đối với dữ liệu có thể bị chỉnh sửa, kiểm soát thêm `writePermission` và kiểm tra quyền/tham số tương ứng. Nếu không có nhu cầu chia sẻ danh mục, hãy giữ provider riêng tư.

Một provider `exported=true` mà không có permission/kiểm tra dữ liệu phù hợp có thể tạo lỗ hổng đọc, thêm, sửa hoặc xóa dữ liệu.

---

## 8. Manifest minh họa đầy đủ cho ứng dụng học ngoại tuyến

Ví dụ sau gom các lựa chọn xuất hiện trong phần trên vào một cấu trúc Manifest. Các lớp `MainActivity`, `EditProgressActivity`, `LessonLinkActivity`, `LocalPlaybackService`, `InternalUpdateReceiver` và `LessonFileProvider` là **tên giả định** và phải tồn tại trong dự án tương ứng. FileProvider còn cần tài nguyên `@xml/shared_file_paths` như đã trình bày.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:label="@string/app_name"
        android:theme="@style/Theme.Learning">

        <!-- Launcher: phải được thành phần bên ngoài khởi chạy -->
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <!-- Màn hình nội bộ: chỉ app tự điều hướng tới -->
        <activity
            android:name=".EditProgressActivity"
            android:exported="false" />

        <!-- Trình duyệt / Android App Links gọi vào -->
        <activity
            android:name=".LessonLinkActivity"
            android:exported="true">
            <intent-filter android:autoVerify="true">
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data
                    android:scheme="https"
                    android:host="learn.example.com"
                    android:pathPrefix="/lesson/" />
            </intent-filter>
        </activity>

        <!-- Service chỉ có caller trong ứng dụng -->
        <service
            android:name=".LocalPlaybackService"
            android:exported="false" />

        <!-- Receiver dùng nội bộ dù có intent-filter -->
        <receiver
            android:name=".InternalUpdateReceiver"
            android:exported="false">
            <intent-filter>
                <action android:name="com.example.learning.LESSON_UPDATED" />
            </intent-filter>
        </receiver>

        <!-- Chỉ cấp quyền đọc từng URI khi gửi PDF -->
        <provider
            android:name=".LessonFileProvider"
            android:authorities="com.example.learning.fileprovider"
            android:exported="false"
            android:grantUriPermissions="true">
            <meta-data
                android:name="android.support.FILE_PROVIDER_PATHS"
                android:resource="@xml/shared_file_paths" />
        </provider>

    </application>
</manifest>
~~~

Trong dự án thật, phần `android:theme`, permission, cách sử dụng Media3/foreground service và lớp Java/Kotlin phải khớp các dependency và nhu cầu tương ứng. Manifest này dùng để **quan sát quyết định exported**, không phải một APK hoàn chỉnh có thể chạy chỉ với riêng XML.

### 8.1. Vì sao Activity nội bộ và provider không cần `true`?

Trong luồng ứng dụng:

~~~mermaid
flowchart LR
    Launcher[Launcher / app khác] -->|exported true| Main[MainActivity]
    Main -->|Trong cùng app| Edit[EditProgressActivity: false]
    Browser[Trình duyệt] -->|exported true| Link[LessonLinkActivity]
    Main -->|Lệnh nội bộ| Service[LocalPlaybackService: false]
    Main -->|Tạo URI và Intent share| Provider[LessonFileProvider: false]
    Provider -->|Chỉ URI được cấp quyền| Email[App nhận PDF]
    Partner[App bên ngoài] -. Không mở trực tiếp .-> Edit
~~~

Sơ đồ mô tả **ranh giới truy cập**. Nét “không mở trực tiếp” là hành vi kỳ vọng đối với ứng dụng ngoài UID bình thường, không thay cho các ngoại lệ hệ thống được nêu trong tài liệu Android.

---

## 9. Những hiểu lầm cần tránh

| Nhận định dễ sai | Điều đúng | Hệ quả nếu chọn sai |
|---|---|---|
| “Component có intent-filter thì luôn đặt true.” | Filter chọn loại intent; `exported` chọn phạm vi truy cập. | Công khai receiver/service vốn chỉ dùng nội bộ. |
| “`exported=false` thì app không tự mở Activity được.” | Các component trong cùng app vẫn có thể gọi Activity nội bộ. | Đặt true vô ích cho màn hình riêng tư. |
| “`exported=true` thì app ngoài phải đi qua filter.” | App ngoài có thể thử explicit intent nếu biết tên component; còn có kiểm tra permission/chính sách nền tảng. | Tin filter là một lớp xác thực. |
| “`exported=true` làm foreground service chạy nền được.” | Quy tắc foreground-service là cơ chế độc lập. | Tạo bề mặt IPC mà không giải quyết bài toán background. |
| “Provider gửi một PDF phải export true.” | FileProvider thường export false, cấp quyền URI tạm thời. | Mở rộng quyền truy cập dữ liệu không cần thiết. |
| “Receiver hệ thống luôn cần exported true.” | Nhiều broadcast từ chính hệ thống tới receiver non-exported; cần xem nguồn/action cụ thể. | Công khai receiver hoặc bỏ lỡ sự kiện từ nguồn đặc quyền nếu hiểu sai. |
| “Đặt exported=false là đủ bảo mật.” | Vẫn cần kiểm soát dữ liệu, quyền truy cập nội bộ, injection và các URI grant. | Bỏ sót kiểm tra đầu vào và xác thực nghiệp vụ. |
| “Không khai exported sẽ tự có default đúng.” | Mặc định có lịch sử khác nhau; Android 12+ yêu cầu explicit trong nhiều trường hợp. | Lỗi cài đặt hoặc sai phạm vi truy cập sau merge. |
| “Compose/Room/WorkManager có exported riêng.” | Export áp dụng cho app components trong Manifest. | Tìm cấu hình sai cấp độ kiến trúc. |

### 9.1. Phân biệt `exported`, `enabled` và `permission`

- `android:exported`: **ai có thể tiếp cận** component từ ngoài app.
- `android:enabled`: component **có được kích hoạt** hay không (còn chịu ảnh hưởng `enabled` của `<application>`).
- `android:permission`: bên gọi phải có **quyền** thích hợp; với provider còn có `readPermission`/`writePermission`.
- `android:grantUriPermissions`: provider có thể cấp **quyền tạm thời theo URI** trong các điều kiện phù hợp.
- `<intent-filter>`: công bố **các loại intent** tương thích cho cơ chế intent resolution. Filter không thay thế việc xác thực khi nhận dữ liệu.

Một component có `exported=true` nhưng `enabled=false` vẫn không được hệ thống khởi tạo bình thường. Một component `exported=true` có permission hạn chế cũng không nhất thiết được mọi app truy cập.

---

## 10. Cách rà soát exported trong dự án thực tế

### Bước 1 — Liệt kê các component Manifest

Mở `AndroidManifest.xml` và tìm tất cả:

- `<activity>` và `<activity-alias>`;
- `<service>`;
- `<receiver>`;
- `<provider>`.

Với từng component, ghi **tên lớp, exported, intent-filter, permission, bên gọi dự kiến**. Đừng chỉ xem ba thành phần có intent-filter; provider không có filter vẫn cần được rà soát.

### Bước 2 — Xem Merged Manifest

Android Gradle Plugin có thể hợp nhất khai báo từ app, biến thể build và thư viện. Một thư viện SDK có thể thêm Service, Receiver hoặc Provider. Trong Android Studio, dùng chế độ **Merged Manifest** và kiểm tra provenance/nguồn của mỗi component, thay vì chỉ tin tệp Manifest gốc.

Ví dụ sơ đồ dòng kiểm tra:

~~~text
app/src/main/AndroidManifest.xml
         +
Manifest của thư viện / biến thể
         |
         v
    Merged Manifest
         |
         v
Component thực tế trong APK
         |
         v
Kiểm tra exported / permissions / filters
~~~

Khi sửa một khai báo do thư viện cung cấp, phải hiểu cách manifest merge và tài liệu thư viện; không xóa component thư viện hoặc đổi exported một cách máy móc chỉ để hết cảnh báo.

### Bước 3 — Lần ngược các lời gọi

Với một Activity/Service/Receiver/Provider:

- Ai tạo `Intent`? `Intent` tường minh trỏ đến class hay intent ẩn dùng action?
- Có gọi từ launcher, trình duyệt, notification, ứng dụng đối tác hoặc hệ thống không?
- Có permission nào chặn bên gọi ngoài không?
- Provider mở toàn bộ endpoint hay chỉ URI đã được cấp quyền?
- Dữ liệu từ bên ngoài có được kiểm tra hợp lệ, có xác minh người dùng/quyền đối với tài nguyên không?

**Lưu ý:** notification/PendingIntent có thể tạo đường khởi chạy gián tiếp. Cần phân tích ai là bên thực thi và quyền của PendingIntent trong trường hợp thực tế; `android:exported` không phải thuộc tính duy nhất quyết định an toàn của luồng này.

### Bước 4 — Kiểm tra hành vi trên thiết bị/emulator

Một kế hoạch kiểm tra có ý nghĩa gồm:

1. **Launcher:** app mở qua biểu tượng.
2. **Điều hướng nội bộ:** Activity `exported=false` vẫn mở từ app.
3. **Deep link:** đường link hợp lệ mở đúng bài; đường link sai, thiếu đăng nhập hoặc không có quyền bị từ chối an toàn.
4. **Bên gọi ngoài:** dùng ứng dụng kiểm thử có **UID khác** để thử explicit intent tới component nội bộ; kiểm tra bị chặn.
5. **Receiver:** app ngoài không gửi được tới receiver nội bộ; bên gửi được phép gửi được tới receiver partner theo permission dự kiến.
6. **FileProvider:** app nhận chỉ mở URI PDF đã được cấp quyền; không suy ra quyền đọc các URI khác.
7. **Manifest merge:** build thực tế có đúng exported và permission đã định không; không có component SDK bị mở ngoài dự kiến.
8. **Các biến thể phiên bản:** thử trên phiên bản Android/`targetSdk` phù hợp, nhất là quy tắc Android 12+.

Không nên chỉ dùng một lệnh `adb shell am start` như bằng chứng cuối cùng cho việc app ngoài truy cập được/không được, vì shell có quyền đặc biệt khác một ứng dụng thông thường. Thử nghiệm bằng một app riêng với UID khác phản ánh tốt hơn ranh giới ứng dụng.

### Bước 5 — Ghi quyết định để review

Một bảng review ngắn có thể dùng ngay trong PR:

| Component | Caller dự kiến | exported | Bảo vệ/kiểm tra |
|---|---|---|---|
| `MainActivity` | Launcher | `true` | UI không chấp nhận extra đặc quyền từ bên ngoài |
| `EditProgressActivity` | Chỉ app | `false` | Quyền sửa tiến độ được kiểm tra ở ViewModel/repository |
| `LessonLinkActivity` | Browser / App Links | `true` | Validate URI, đăng nhập và quyền với lesson ID |
| `LocalPlaybackService` | Chỉ app | `false` | Lưu ý ràng buộc service/foreground riêng |
| `InternalUpdateReceiver` | Chỉ app | `false` | Kiểm tra action, payload nếu có |
| `LessonFileProvider` | Cấp URI PDF cho app nhận | `false` | `grantUriPermissions` và path giới hạn |

Mỗi hàng cần phản ánh code và hành vi **thực** của dự án, không giữ nguyên ví dụ nếu dự án có yêu cầu khác.

---

## 11. Bài thực hành lựa chọn exported

### 11.1. Tình huống

Nhóm làm ứng dụng `com.example.learning` với các yêu cầu sau:

- **A.** Màn hình mở qua biểu tượng launcher.
- **B.** Màn hình cài đặt chỉ mở từ menu Compose trong app.
- **C.** Màn hình chi tiết khóa học có thể mở khi người dùng bấm link `https://learn.example.com/lesson/42` trong trình duyệt.
- **D.** Receiver được chính app gửi intent tường minh sau khi người học đánh dấu hoàn thành bài.
- **E.** Receiver nhận dữ liệu từ một ứng dụng đối tác do cùng công ty ký và yêu cầu signature permission.
- **F.** Service chỉ để các component nội bộ điều khiển chức năng phát âm thanh; không cần bộ điều khiển bên ngoài.
- **G.** Một PDF được gửi sang ứng dụng email bằng `FileProvider` với quyền đọc tạm thời.
- **H.** Provider là API thực sự dành cho ứng dụng đối tác đọc danh mục bài, với quyền đọc được kiểm soát.

**Yêu cầu:** Với mỗi trường hợp, chọn `true` hoặc `false`; giải thích **ai là caller**, **cơ chế truy cập**, và **cần bảo vệ gì ngoài exported**. Trường hợp có filter nhưng chỉ được gọi nội bộ thì vẫn phải ghi rõ exported khi nhắm Android 12+.

### 11.2. Tự đối chiếu

| Mã | Component | exported nên chọn | Lý do và kiểm soát bổ sung |
|---|---|---|---|
| A | Launcher Activity | **`true`** | Launcher ngoài app phải mở được; filter `MAIN`/`LAUNCHER`. |
| B | Settings Activity | **`false`** | Chỉ luồng nội bộ cần gọi; vẫn kiểm tra quyền dữ liệu cài đặt. |
| C | Deep-link Activity | **`true`** | Trình duyệt/App Links khởi chạy; kiểm tra URI, đăng nhập, quyền xem bài. |
| D | Internal BroadcastReceiver | **`false`** | Chỉ app gửi; explicit intent; kiểm tra action nếu xử lý payload. |
| E | Partner BroadcastReceiver | **`true`** | Bên gửi khác UID cần gọi; dùng signature permission và validate payload. |
| F | Internal Service | **`false`** | Không cần app khác start/bind; quy tắc chạy nền là vấn đề riêng. |
| G | FileProvider | **`false`** | Cấp quyền đọc URI cụ thể tạm thời; giới hạn path và kiểm tra file cần chia sẻ. |
| H | Partner ContentProvider | **`true`** | Cần app ngoài dùng ContentResolver; cấu hình `readPermission` và kiểm tra truy vấn. |

### 11.3. Sửa một Manifest có lỗi chọn exported

Manifest sau không đáp ứng đúng yêu cầu sản phẩm:

~~~xml
<application>
    <!-- Sai: launcher bị chặn -->
    <activity
        android:name=".MainActivity"
        android:exported="false">
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>
    </activity>

    <!-- Sai: màn hình chỉnh sửa chỉ dùng nội bộ nhưng export -->
    <activity
        android:name=".EditProgressActivity"
        android:exported="true" />

    <!-- Sai: chia sẻ PDF bằng FileProvider nhưng mở toàn provider -->
    <provider
        android:name=".LessonFileProvider"
        android:authorities="com.example.learning.fileprovider"
        android:exported="true"
        android:grantUriPermissions="true" />
</application>
~~~

**Nhiệm vụ:** xác định ba dòng `exported` cần sửa, nêu một biện pháp bảo vệ còn thiếu cho provider và giải thích vì sao có `grantUriPermissions` chưa phải lý do để export provider.

**Đáp án:** `MainActivity → true`, `EditProgressActivity → false`, `LessonFileProvider → false`. Provider cần `<meta-data android:name="android.support.FILE_PROVIDER_PATHS" ... />` cùng tài nguyên `<paths>` chỉ định vùng tệp được chia sẻ; mã gửi Intent phải gắn cờ cấp quyền đọc URI. `grantUriPermissions` phục vụ cơ chế cấp quyền hẹp, không yêu cầu mở toàn provider.

---

## 12. Câu hỏi tự kiểm tra

1. Một Activity có `android:exported="false"` có mở được từ Activity khác trong cùng app bằng `Intent(this, DetailActivity::class.java)` không?
2. Với target SDK 31+ chạy Android 12+, receiver có `<intent-filter>` và `exported` bị bỏ trống sẽ gặp vấn đề gì?
3. Vì sao `exported=true` không tự cho phép gọi một Service có `android:permission` bảo vệ?
4. Vì sao chia sẻ tệp từ thư mục riêng với FileProvider không yêu cầu `exported=true`?
5. Có phải mọi broadcast hệ thống đều đòi receiver `exported=true` không?
6. Một lớp `CoroutineWorker` có cần thẻ `<service android:exported="false">` riêng không?
7. Vì sao review phải kiểm tra **Merged Manifest** thay vì chỉ `src/main/AndroidManifest.xml`?
8. Tại sao Activity nhận deep link vẫn phải xác minh quyền xem bài học dù Android đã xác minh App Links cho domain?

**Tiêu chí hoàn thành:** với một component cụ thể, bạn xác định được **nguồn gọi**, **mức truy cập mong muốn**, **cách bảo vệ bổ sung**, và chứng minh lựa chọn `exported` trong Manifest thực tế. Hãy xem `exported` là **quyết định ranh giới tiếp cận component**, không phải một cờ chung để bật tính năng.

---

## Tài liệu tham khảo chính thức

- [Android Developers — App manifest overview](https://developer.android.com/guide/topics/manifest/manifest-intro)
- [Android Developers — `<activity>` element](https://developer.android.com/guide/topics/manifest/activity-element)
- [Android Developers — `<service>` element](https://developer.android.com/guide/topics/manifest/service-element)
- [Android Developers — `<receiver>` element](https://developer.android.com/guide/topics/manifest/receiver-element)
- [Android Developers — `<provider>` element](https://developer.android.com/guide/topics/manifest/provider-element)
- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters)
- [Android Developers — Android 12 behavior changes: safer component exporting](https://developer.android.com/about/versions/12/behavior-changes-12)
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider)
- [Android Developers — Setting up file sharing](https://developer.android.com/training/secure-file-sharing/setup-sharing)
- [Android Developers — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts)
- [Android Developers — Security tips](https://developer.android.com/privacy-and-security/security-tips)
