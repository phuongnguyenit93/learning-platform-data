# Kiểm tra thay đổi hành vi hệ thống khi tăng targetSdk

Khi nâng `targetSdk`, ứng dụng Android không chỉ “dùng API mới”: hệ thống có thể **áp dụng những quy tắc hành vi, quyền riêng tư và bảo mật mới** cho các ứng dụng khai báo nhắm tới phiên bản Android cao hơn. Một ứng dụng ghi chú đang chạy ổn có thể bắt đầu cần xin quyền thông báo khác đi, phải khai báo thành phần/foreground-service type rõ hơn, bị hạn chế mở tác vụ từ nền hoặc hiển thị sai khi edge-to-edge được hệ điều hành thực thi. Đồng thời, một số thay đổi ảnh hưởng **mọi ứng dụng trên OS mới**, bất kể `targetSdk`. Nếu đồng thời nâng Android Gradle Plugin, Kotlin, Compose, Room hoặc WorkManager, rất dễ quy lỗi cho sai nguyên nhân.

Bài **“Kiểm tra thay đổi hành vi hệ thống khi tăng targetSdk”** thuộc chương **Tối ưu và tương thích** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Bài áp dụng Kotlin, Jetpack Compose, ViewModel/Flow, Room, WorkManager, kiểm thử trên thiết bị và chuẩn bị phát hành Google Play. Mục tiêu là xây một **quy trình kiểm chứng có đối chứng**, không chỉ danh sách điều cần sửa.

> **Nguyên tắc cốt lõi:** Muốn xác nhận lỗi do tăng target, hãy so **APK target cũ với APK target mới trên cùng phiên bản Android**, giữ mã và điều kiện khác ổn định. Một lỗi xuất hiện sau ngày nâng target chưa đủ chứng minh target là nguyên nhân.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt `minSdk`, `compileSdk`, `targetSdk` và API level của OS khi chạy.
2. Tách **behavior changes for all apps** khỏi **changes affecting apps targeting API X trở lên**.
3. Xây ma trận `target cũ/mới × OS cũ/mới` cho cùng hành trình người dùng.
4. Thiết lập build đối chứng và tránh nhập nhằng do thay thư viện/manifest/code.
5. Đọc kết quả `applicationInfo.targetSdkVersion`, `Build.VERSION.SDK_INT` và merged manifest.
6. Kiểm Android 12 exported components, PendingIntent mutability, background foreground services.
7. Kiểm Android 13 runtime notification permission, ảnh/media picker và các quyền liên quan.
8. Kiểm Android 14 foreground-service types/permissions, runtime receiver flags và các giới hạn intent.
9. Kiểm Android 15 edge-to-edge với WindowInsets, IME, gesture navigation; các giới hạn background phù hợp.
10. Phân biệt lỗi do OS, target, permission state, tình trạng fresh install và in-place upgrade.
11. Xác minh Room offline/outbox và WorkManager không làm mất bản nháp hoặc báo ACK giả.
12. Kiểm URI grants, deep link, logout/chuyển account và quyền truy cập component.
13. Dùng compatibility-change toggles để điều tra, nhưng không thay thế APK target thật.
14. Thiết kế unit, integration, Compose UI, instrumentation và thiết bị thật cho regression.
15. Lập checklist go/no-go, evidence và kế hoạch kiểm tra chính sách Play tại thời điểm phát hành.

## 2. Ca xuyên suốt: ứng dụng StudyNotes

StudyNotes là ứng dụng giả định: người học soạn ghi chú offline bằng Compose, Room lưu dữ liệu, ViewModel phát StateFlow, WorkManager đồng bộ hàng đợi lệnh khi có mạng.

| Thành phần | Dữ liệu giả định |
|---|---|
| Package | `com.example.studynotes` |
| `minSdk` | API **26** |
| `compileSdk` | API **35** (mốc học tập, không khẳng định mức mới nhất) |
| `targetSdk` ban đầu | API **32** |
| Các chặng nâng | **33 → 34 → 35** |
| Thiết bị kiểm | Android API **32, 33, 34, 35**, thêm API mới hơn theo hỗ trợ thực tế |
| Tài khoản A | Sổ tay A/S12, ghi chú A/N42 |
| Dữ liệu offline | A/N42 local revision **6**, server đã ACK revision **5** |
| Outbox | `C6` đang `QUEUED`, chưa ACK |
| Tài khoản B | B/N42 có nội dung khác A để thử quyền |
| Tính năng cần regression | Notification, chọn ảnh, deep link, Room, sync nền, Compose editor |

Các mức API là **ví dụ kiểm thử**, không phải khuyến nghị dùng target32 cho bản phát hành hiện tại. Yêu cầu target API của Play và thay đổi cho Android mới hơn phải kiểm lại trên nguồn chính thức lúc phát hành.

### 2.1. Sáu hành trình người dùng

- **J1 – Offline note:** người học mở A/S12/N42, sửa bản nháp; Room commit revision6/C6, đóng mở lại vẫn thấy text và “Chưa đồng bộ”.
- **J2 – Background sync:** người học rời app; WorkManager có cơ hội gửi C6 theo constraints/permission, không bắt buộc Activity đang mở.
- **J3 – Notifications:** app đề nghị bật thông báo, tạo thông báo và tap notification mở đúng note.
- **J4 – Attachments:** chọn ảnh qua Photo Picker, đọc ảnh sau restart theo quyền URI hợp lệ.
- **J5 – Accounts:** đổi A → B; worker A không dùng token B, UI B không thấy ghi chú A.
- **J6 – UI/window:** Compose editor, nút Lưu và textfield không bị status bar/navigation bar/bàn phím che, Back hoạt động đúng.

### 2.2. Tình huống độc lập không cộng dồn

Các ca “từ chối notification”, “cho phép notification”, “chưa có quyền URI”, “đã ACK C6”, “vẫn pending C6” là **fixtures độc lập**. Chỉ cộng dồn khi test mô tả rõ thứ tự T0–Tn, tránh để dữ liệu/permission từ ca trước ảnh hưởng ca sau.

## 3. Bốn thông số thường bị nhầm

| Thông số | Được dùng khi nào? | Điều không thể suy |
|---|---|---|
| `minSdk` | Quyết định API level thấp nhất app hỗ trợ | Không tự áp dụng behavior target mới |
| `compileSdk` | SDK API dùng biên dịch | Không tự kích hoạt mọi thay đổi runtime |
| `targetSdk` | Tuyên bố mức Android app hướng tới; OS áp compatibility behavior liên quan | Không bảo đảm app đã xin đủ quyền hoặc chạy tốt |
| `Build.VERSION.SDK_INT` | API level của Android thực đang chạy | Không cho biết APK target bao nhiêu |

Ví dụ: `compileSdk=35, minSdk=26, targetSdk=33` có thể tạo app chạy trên API26–35 nếu API mới được guard đúng và chức năng có tương thích. Trên Android API35, nó chịu các behavior chung của API35 và các behavior target33 phù hợp, không tự trở thành app target35.

### 3.1. Điều kiện hành vi thường có hai chiều

~~~text
Một thay đổi target-specific điển hình có điều kiện:
  OS API >= X  VÀ  targetSdk >= X

Nhưng có thay đổi toàn OS:
  OS API >= X, bất kể targetSdk.
~~~

Có thể còn ngoại lệ theo permission, trạng thái app, OEM và loại tác vụ. Phải đọc điều kiện **của từng quy tắc**, không dùng một `if (targetSdk >= 35)` cho tất cả.

### 3.2. Tăng minSdk là quyết định khác

Tăng minSdk26 lên 28 khiến thiết bị API26–27 ngoài phạm vi update theo cấu hình mới. Đây là **thay đổi hỗ trợ thiết bị**, không phải hành vi do nâng target. Nếu làm đồng thời, cần báo là hai thay đổi riêng biệt.

### 3.3. CompileSdk mới chưa có nghĩa API chạy trên OS cũ

Thư viện/compile cho phép gọi tên một API mới, nhưng trên OS cũ nó có thể không tồn tại. Dùng runtime guards, AndroidX compatibility APIs và test OS thấp; không chỉ tin vào build xanh.

## 4. Behavior changes: hai nhóm phải kiểm riêng

Trong tài liệu từng Android release, thường có:

- **Thay đổi ảnh hưởng mọi ứng dụng:** OS mới thay đổi hành vi, bất kể target (theo điều kiện tài liệu).
- **Thay đổi cho app nhắm mục tiêu API X+:** OS kích hoạt quy tắc bổ sung khi `targetSdk` đạt ngưỡng.

### 4.1. Lỗi sau nâng OS chưa chắc do target

Nếu APK target32 chạy ổn trên API32 nhưng lỗi trên API35, có thể do **OS all-app changes**. Cần chạy **cùng APK target32 trên API35** để định vị, không vội sửa target setting.

### 4.2. Lỗi sau tăng target chưa chắc vì source code

Nếu target32 và target35 có lỗi khác trên cùng API35, đó là bằng chứng về **target/manifest/build variant**. Muốn khẳng định chính xác, so manifest, dependencies và từng chặng 33/34/35, tránh đồng thời đổi UI logic.

### 4.3. Bảng chính thức quyết định hành vi

Không có một danh sách viết một lần dùng mãi. Khi target release mới, xem `Behavior changes: all apps` và `Behavior changes: apps targeting...` của release đó trên Android Developers, kèm release notes SDK/thư viện. Không suy Android 16/17 hoạt động giống Android 15 chỉ vì tên API gần nhau.

## 5. Ma trận đối chứng trước khi sửa một dòng code

Cho một quy tắc được áp trên API35 khi target35+:

| OS \ APK | target32 | target35 |
|---|---|---|
| **API32** | A32: baseline OS cũ | B32: app target mới chạy trên OS cũ |
| **API35** | A35: behavior chung của OS mới, target cũ | B35: behavior OS mới và target35 |

**So A35 với B35** để cô lập ảnh hưởng target trên cùng OS. **So A32 với A35** để xem ảnh hưởng đổi OS khi target giữ nguyên. **So B32 với B35** để xem target35 trên hai OS. Các cặp không tự cô lập tất cả biến nếu permission/user data/build khác.

### 5.1. Nên nâng theo nấc

Chạy `32 → 33 → 34 → 35` trên API35 với cùng test fixture; nếu lỗi chỉ xuất hiện từ 34, tìm nhóm thay đổi target34; nếu từ 35, kiểm edge-to-edge và các quy tắc target35 trước. Lỗi vẫn có thể do kết hợp nhiều thay đổi.

### 5.2. Fresh install và in-place upgrade là hai bài test

- **Fresh install:** cài từ đầu, permissions/notification channels chưa có lịch sử.
- **In-place update:** nâng APK cùng package/signature, giữ Room, quyền và tài khoản theo điều kiện.
- **OS upgrade:** hệ thống nâng lên API mới trên thiết bị còn app.
- **Clear data:** chỉ cho test chủ đích trạng thái mới; **không** dùng để giả vờ kiểm dữ liệu sau upgrade.

Chính sách cấp quyền/thông báo có thể khác đáng kể giữa fresh install, OS upgrade và app update. Nếu script luôn `pm clear`, bạn sẽ che mất các ca tương thích thực tế.

### 5.3. Lưu metadata per run

Ghi OS API, target APK đã cài, app build SHA/versionCode, signature, permission grants, notification channel status, Room DB version, dữ liệu A/N42, kết nối mạng, hành trình, logcat và screenshot. Một báo cáo “Android 15 bị lỗi” mà không có target/build/permission state thường chưa đủ tái hiện.

## 6. Cấu hình Gradle chỉ là một phần bằng chứng

Ví dụ `build.gradle.kts`:

~~~kotlin
android {
    namespace = "com.example.studynotes"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.studynotes"
        minSdk = 26
        targetSdk = 35
        versionCode = 105
        versionName = "1.5.0"
    }
}
~~~

Mốc 35 là **giả định để học**, không phải chỉ dẫn mức mới nhất Play yêu cầu. Trong dự án thực, plugin Gradle/namespace/flavors có thể khác. Dùng biến thể build hoặc Gradle properties để tạo artifacts target32/33/34/35 có cùng commit code, và ghi SHA/artifact ID.

### 6.1. Xác minh APK đã cài

~~~kotlin
val osApi = Build.VERSION.SDK_INT
val installedTarget = applicationInfo.targetSdkVersion

Log.i(
    "CompatCheck",
    "osApi=$osApi targetSdk=$installedTarget"
)
~~~

Đây chỉ là log kỹ thuật với số phiên bản, **không** chứa thông tin người dùng. Giá trị APK đã cài quan trọng hơn dự đoán từ Gradle file: merged manifest/flavor có thể tạo khác biệt.

### 6.2. Merged manifest và thư viện

Một dependency có thể đưa thêm Activity/Receiver/Service qua manifest merge. Kiểm **manifest cuối cùng của APK** cho exported, permissions, foreground-service types, providers và intent filters. Khi sửa lỗi, xác định component thuộc app hay thư viện, cập nhật dependency đúng contract nếu cần.

### 6.3. Hành vi không luôn sửa bằng runtime if

OS có thể từ chối cài component thiếu exported, ném exception khi tạo PendingIntent không có mutability flag, hoặc ngăn khởi foreground service. Không có một nhánh `if (targetSdk >= 35)` trong ViewModel nào thay được manifest, permission flow hoặc kiến trúc tác vụ nền.

## 7. Inventory rủi ro StudyNotes trước khi nâng target

| Tính năng | Tương tác hệ thống | Điều cần kiểm |
|---|---|---|
| Compose editor | Insets, IME, Back, system bars | Text/nút lưu không bị che; không mất draft |
| Deep link note | Intent filters, exported Activity | Route đúng, không lộ account A cho B |
| Notifications | POST_NOTIFICATIONS, channel, PendingIntent | Không có quyền vẫn lưu/sync được; tap mở đúng |
| WorkManager sync C6 | JobScheduler, constraints, FGS nếu long-running | Pending bền; không nhầm Success với ACK |
| Chọn ảnh | Photo Picker, URI access, media permissions | Đính kèm mở được sau restart theo policy |
| Broadcast runtime | Receiver flags, protected broadcasts | Không crash, không mở component sai quyền |
| Foreground actions | FGS start conditions, types, permissions | Tác vụ có user-visible use case mới dùng FGS |
| Room cache | App lifecycle, update/migration | A/N42 rev6/ACK5/C6 còn sau upgrade |
| Session A/B | Activity launch, work ownership | B không thấy A và không dùng token B cho C6 |

### 7.1. Đánh giá severity

- **P0:** crash khi cài/mở, mất bản nháp, sync sai account, rò dữ liệu, giao diện không thể thao tác.
- **P1:** không nhận notification theo đúng quyền, đính kèm không dùng được, công việc nền không tiến triển hoặc Back/IME hỏng đáng kể.
- **P2:** padding/status bar/icon màu không tối ưu nhưng vẫn thao tác được.

Đây là ví dụ triage; mỗi dự án cần xác định mức chấp nhận rõ với đội sản phẩm/QA.

### 7.2. Đừng quên tình huống từ chối quyền

Một app chỉ test **Allow all** có thể pass nhưng thực tế user chọn Deny hoặc Only selected photos. Các quyết định từ chối phải được xem như trạng thái sản phẩm hợp lệ, không phải chỉ là exception để bỏ qua.

## 8. Lập bản đồ thay đổi theo mốc API thay vì nâng một bước lớn

Các mốc dưới đây là **điểm kiểm tra** chứ không thay thế tài liệu behavior changes của Android release tương ứng.

| Mốc | Nhóm hành vi cần kiểm khi nâng target |
|---|---|
| Android 11 / API30 | Scoped storage, khả năng truy vấn package, file access theo điều kiện target |
| Android 12 / API31 | `android:exported`, PendingIntent mutability, hạn chế foreground service từ nền |
| Android 13 / API33 | `POST_NOTIFICATIONS`, granular media permissions, tích hợp Photo Picker |
| Android 14 / API34 | Foreground-service types/permissions, runtime receiver flags, một số thay đổi implicit intents và media access |
| Android 15 / API35 | Edge-to-edge cho target35 trên OS35+, hạn chế bổ sung với một số foreground services |
| API mới hơn | Đọc lại toàn bộ **all-app** và **target-specific** changes chính thức rồi thêm test |

Cần phân biệt **tính năng mới có thể sử dụng** (chẳng hạn Photo Picker) với **behavior bị bật theo target**. Ví dụ Android 15 có thiết bị dùng **16 KB memory pages**; nếu app chứa native libraries, đây là một vấn đề tương thích hệ điều hành/ABI/native binaries, không thể giản lược thành “nâng target35 mới bị”. Muốn giải thích lỗi phải kiểm native dependencies, cấu hình thiết bị và yêu cầu chính thức.

### 8.1. Đừng áp checklist của bản release này cho bản khác

Một rule Android14 về permission khi target34 không đồng nghĩa rule có hiệu lực trên thiết bị API32. Một permission API33 cũng không được yêu cầu runtime trên API26 khi hệ điều hành không định nghĩa permission đó. Gắn mỗi test với **OS, target và feature state** cụ thể.

### 8.2. Các thư viện có thể đã xử lý compatibility

Phiên bản mới của AndroidX Activity/WorkManager/Compose có thể cung cấp abstraction xử lý khác biệt; dùng đúng API thư viện giúp giảm code điều kiện thủ công. Nhưng một thư viện có manifest/service configuration không phù hợp cũng có thể gây regression khi nâng target. Kiểm dependency release notes và merged manifest.

## 9. Android 12: components có intent filter phải khai báo exported

Đối với ứng dụng target Android 12/API31+ theo quy tắc áp dụng, Activity, Service hoặc Receiver có `intent-filter` cần khai báo rõ `android:exported`. Thiếu trường có thể dẫn tới lỗi build/installation tùy tooling và thiết bị; không chỉ crash khi feature được mở.

Ví dụ launcher Activity:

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

Nếu Activity có deep link mở ghi chú, nó có thể cần exported để bên ngoài gửi intent. Sau khi nhận intent, **vẫn kiểm quyền đọc note theo session**. Exported chỉ là điều kiện component có thể được gọi từ ngoài, không phải giấy phép đọc mọi dữ liệu.

### 9.1. Component nội bộ không exported bừa

~~~xml
<service
    android:name=".InternalMaintenanceService"
    android:exported="false" />
~~~

Đây là ví dụ service chỉ dùng nội bộ. Với system broadcasts, SDK integrations hoặc intent filters đặc biệt, cần xem contract trước khi đổi exported. Không tự biến toàn bộ receivers thành true để “sửa build đỏ”.

### 9.2. Kiểm merged manifest

WorkManager, analytics SDK và dependencies có thể đưa components vào manifest qua Gradle merge. Test phải inspect **manifest cuối**, định vị component thiếu hoặc sai exported, xác định quyền ownership và xử lý theo hướng dẫn của thư viện.

### 9.3. Test deep link với hai account

~~~text
Given:
  target35 trên Android API35, session B active.
  A/N42 chứa dữ liệu riêng của A.
When:
  Bên ngoài gửi deep link trỏ tới A/N42.
Then:
  Activity được launch theo contract.
  Không render body A.
  App yêu cầu phiên/quyền hợp lệ hoặc từ chối.
~~~

Test này kiểm **hành vi hệ thống và bảo mật ứng dụng**, không chỉ app không crash khi Activity được gọi.

## 10. Android 12: PendingIntent phải có mutability phù hợp

Từ các điều kiện Android 12/API31 với target31+, PendingIntent cần khai báo mutable/immutable theo rule của nền tảng. Ví dụ notification tap chỉ mở màn:

~~~kotlin
val intent = Intent(context, MainActivity::class.java)
    .apply {
        action = "com.example.studynotes.OPEN_FROM_NOTIFICATION"
        putExtra("note_id", "N42")
    }

val pending = PendingIntent.getActivity(
    context,
    42,
    intent,
    PendingIntent.FLAG_UPDATE_CURRENT or
        PendingIntent.FLAG_IMMUTABLE
)
~~~

Nếu bên khác không cần sửa PendingIntent, `FLAG_IMMUTABLE` là lựa chọn phù hợp hơn về bảo mật. Chỉ dùng `FLAG_MUTABLE` cho use case thực sự cần (ví dụ một số remote input/reply APIs), và cân nhắc API/restrictions có liên quan đến mutable implicit intents.

### 10.1. Không tin noteId truyền qua intent

A/N42 và B/N42 có cùng noteId. Khi nhận PendingIntent, xác minh account/session và quyền ở repository/backend; không lấy `"N42"` trong Intent extras làm bằng chứng user được xem A/N42. Không nhúng token, nội dung note riêng tư vào extras hoặc notification.

### 10.2. Test khi Activity đang mở và khi cold launch

Hai đường đến màn có thể tạo task/back stack khác nhau. Test nhấn notification từ background, từ khi app chưa chạy và khi Activity còn trên stack. Kiểm note đúng, Back hợp lý, không lộ A sau logout.

### 10.3. Crash do pending intent cần trace chính xác

Khi app crash khi tạo notification, tìm exception và call site của PendingIntent. Không tự giả định mọi `IllegalArgumentException` là thiếu mutability flag; API level và PendingIntent type/flags có thể có nhiều điều kiện khác.

## 11. Android 13: quyền thông báo là một luồng UX

Android 13/API33 bổ sung runtime permission `POST_NOTIFICATIONS` cho các trường hợp thông báo thuộc phạm vi. Với app target33+, ứng dụng kiểm soát thời điểm yêu cầu theo contract, phải xử lý lựa chọn Allow/Deny. App target thấp hơn có quy tắc prompt tương thích khác, nên không chỉ thử một target.

Manifest khi cần notification runtime permission:

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Một ví dụ Compose dùng Activity Result API:

~~~kotlin
@Composable
fun EnableNotificationButton(
    onPermissionResult: (Boolean) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
        onResult = onPermissionResult
    )

    Button(onClick = {
        if (Build.VERSION.SDK_INT >= 33) {
            launcher.launch(
                Manifest.permission.POST_NOTIFICATIONS
            )
        } else {
            // Không có runtime POST_NOTIFICATIONS trên OS này.
            onPermissionResult(true)
        }
    }) {
        Text("Bật thông báo cho sổ tay")
    }
}
~~~

Đây là đoạn **minh họa thao tác request**, không phải triển khai permission UX hoàn chỉnh: cần kiểm quyền hiện tại, rationale, notification channel settings, thứ tự giải thích trước prompt và đường bật lại qua Settings khi phù hợp. Trả `true` trên API cũ chỉ nói “không cần xin runtime permission này”, **không chứng minh** notification hiện có thể hiển thị vì user có thể tắt notifications/channel.

### 11.1. Test Deny là hành vi bình thường

~~~text
Given:
  Android API33+, target35, StudyNotes chưa được cấp permission.
When:
  User chọn Deny.
Then:
  UI báo tính năng nhắc thông báo bị tắt.
  Tạo/sửa ghi chú bằng Room vẫn bình thường.
  C6 vẫn pending, không tự coi là ACK.
  WorkManager không xóa outbox vì notification bị từ chối.
~~~

### 11.2. Fresh install vs update

OS/app upgrades có chính sách chuyển quyền và điều kiện pre-grant khác với cài mới. Cần thử hai trường hợp, ghi trạng thái notification channels và permission trước/sau. Không dùng mỗi một emulator đã từng cho phép quyền để kết luận prompt đúng cho user mới.

### 11.3. Foreground services có ngoại lệ hiển thị riêng

Việc user không cấp `POST_NOTIFICATIONS` có thể ảnh hưởng cách thông báo FGS xuất hiện, nhưng **không** có nghĩa mọi FGS bị cấm hoặc mọi background execution được miễn. Test notification UI và WorkManager/FGS restrictions riêng.

### 11.4. Test không chỉ đơn thuần “dialog có hiện”

Test cần assert app state khi Allow, Deny, từ chối nhiều lần, user đổi quyền trong Settings, notification channel tắt, và update từ app cũ. Với system UI có thể cần instrumentation/UIAutomator; unit test ViewModel chỉ giúp kiểm trạng thái sau kết quả được mock.

## 12. Android 13–14: quyền media, Photo Picker và URI access

Nếu StudyNotes cho phép đính kèm ảnh, nên cân nhắc **Android Photo Picker** phù hợp thay vì tự yêu cầu quyền đọc toàn bộ kho ảnh cho nhu cầu chỉ chọn một vài ảnh. Photo Picker cung cấp một luồng người dùng chọn media với cơ chế cấp quyền URI theo hệ thống.

Ví dụ Compose:

~~~kotlin
@Composable
fun PickNoteAttachment(
    onPicked: (Uri) -> Unit
) {
    val launcher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.PickVisualMedia()
        ) { uri: Uri? ->
            if (uri != null) onPicked(uri)
        }

    Button(onClick = {
        launcher.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia.ImageOnly
            )
        )
    }) {
        Text("Chọn ảnh cho ghi chú")
    }
}
~~~

Đây là minh họa API AndroidX Activity; cần dependencies/imports tương ứng và xử lý lựa chọn null, file quá lớn, lỗi đọc, MIME validation và fallback thích hợp. **Không** mặc định mọi URI được chọn sẽ còn đọc được mãi sau process death nếu app chưa có cơ chế quyền truy cập/persist/copy.

### 12.1. Quyền đọc media rộng khác Photo Picker

Khi thật sự cần đọc kho media rộng qua MediaStore, Android 13 thay một số permission đọc storage bằng các quyền granular như `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO`/`READ_MEDIA_AUDIO` theo use case. Android 14 có đường partial visual media access và các trạng thái người dùng chỉ cấp **ảnh đã chọn**, với điều kiện target/permission riêng. Không dùng một nhánh `READ_EXTERNAL_STORAGE` cho mọi API level và kết luận đã đúng.

### 12.2. Test sau process restart khi attachment vẫn pending

~~~text
Given:
  A/N42 đang có ảnh từ Photo Picker.
  Draft và upload command đã commit trong Room.
When:
  App process bị kết thúc; mở lại khi offline.
Then:
  Nếu app hứa ảnh vẫn đọc được, phải lưu copy app-private
  hoặc có persisted URI permission hợp lệ theo contract.
  Không hiển thị một attachment “đã lưu” nhưng URI không đọc được.
~~~

Tùy picker/provider, có những giới hạn về `takePersistableUriPermission`; không gọi nó mù quáng trên URI không hỗ trợ. Một cách đáng tin cho bản nháp dài hạn là **copy nội dung cần thiết vào storage app quản lý** với chính sách kích thước/bảo mật, ghi Room metadata sau khi copy thành công.

### 12.3. Test permissions đủ trạng thái

| Trạng thái | Kỳ vọng |
|---|---|
| User cancel Picker | Không ghi attachment rỗng, editor vẫn hoạt động |
| User chọn một ảnh | Chỉ URI/asset đó được xử lý, không truy cập các ảnh khác |
| User từ chối quyền media rộng | Luồng Photo Picker còn hợp lệ nếu API/provider cho phép |
| App restart | Ảnh đã cam kết trong draft vẫn đọc theo contract |
| User xóa media ngoài app | Hiển thị trạng thái missing/retry, không crash |
| Session chuyển A → B | Attachment A không hiển thị trong editor B |

### 12.4. Không đánh đồng 16 KB page support với media permission

Khi Android trên thiết bị 16 KB memory page size và app có native shared libraries, khả năng tương thích là một nhánh kiểm thử **ABI/native alignment** riêng, không phải lý do xin `READ_MEDIA_IMAGES`. Tách rủi ro theo nguồn để phân loại nguyên nhân chính xác.

## 13. Android 12+: giới hạn bắt đầu foreground service từ nền

Trên Android 12/API31+, đối với ứng dụng target tương ứng, hệ thống hạn chế nhiều trường hợp gọi `startForegroundService()` khi app ở nền, có các ngoại lệ được định nghĩa. Bắt đầu FGS không hợp lệ có thể ném `ForegroundServiceStartNotAllowedException` hoặc gây lỗi tương ứng theo OS/API/context.

### 13.1. Tại sao StudyNotes dễ gặp?

Một implement cũ có thể khi user vừa lưu ghi chú thì tự gọi một Service dài hạn để sync, kể cả khi người dùng bấm Home, dù sync không cần ngay lập tức. Khi nâng target, service có thể không được start từ nền như trước.

**Hướng phù hợp hơn** cho đồng bộ có thể trì hoãn, cần constraints/retry là dùng WorkManager với outbox bền vững; không biến mọi sync thành FGS chỉ để tránh scheduling delay.

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<SyncNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()

WorkManager.getInstance(context)
    .enqueueUniqueWork(
        "sync_notes_account_A",
        ExistingWorkPolicy.KEEP,
        request
    )
~~~

Đây là khung minh họa. Trong ứng dụng thật, unique work name cần **scope owner** không lộ thông tin nhạy cảm, có policy enqueue/reschedule tương thích và không làm mất command mới khi work trước đã xong. Đặc biệt, WorkManager job có thể hoàn tất mà một số outbox commands vẫn đòi auth/conflict; `Result.success()` **không** tự nói tất cả đã được server ACK.

### 13.2. Kiểm foreground vs background

Một test chạy lúc Activity visible có thể pass, nhưng lỗi chỉ xuất hiện khi app đã xuống nền. Phải test `foreground → Home → enqueue work` và tương tác khi hệ thống ràng buộc background. Không giả định việc gọi `onStop()` chính là thời điểm OS công nhận app ở background trong mọi API.

### 13.3. Long-running WorkManager workers cũng cần hiểu FGS

Một WorkManager long-running worker có thể sử dụng cơ chế foreground service bên dưới và phải tuân các quy tắc foreground service type/permissions khi applicable. Không dùng WorkManager như một cách mặc định miễn mọi hạn chế FGS.

## 14. Android 14: foreground-service type và permission

Với app target Android 14/API34+, những trường hợp sử dụng FGS chịu yêu cầu khai báo **loại FGS** và quyền tương ứng theo loại, bên cạnh các điều kiện khi khởi động và quyền runtime liên quan.

Ví dụ một service thực sự cần xử lý dữ liệu theo foreground service use case:

~~~xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />

<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />

<application>
    <service
        android:name=".LongRunningSyncService"
        android:exported="false"
        android:foregroundServiceType="dataSync" />
</application>
~~~

Đây là minh họa **declaration**, không phải đề nghị đưa mọi sync task vào FGS. Có các yêu cầu về user-visible justification, khởi động đúng thời điểm, notification, runtime prerequisites và giới hạn theo type. Nếu một service không cần FGS, sử dụng WorkManager/JobScheduler phù hợp hơn.

### 14.1. Những lỗi cần phân loại

- Thiếu type khai báo/không có type phù hợp khi gọi `startForeground()`.
- Thiếu permission type theo quy định.
- Khởi chạy từ background không thuộc ngoại lệ.
- Type phụ thuộc permission kiểu while-in-use (camera/microphone/location) nhưng app không đang được phép ở thời điểm tạo FGS.
- Dùng một type không phản ánh mục đích thực của công việc.

Các trường hợp có thể tạo exception khác nhau; cần đọc stack trace/OS/target và API docs, không gom tất cả thành “WorkManager không chạy”.

### 14.2. WorkManager foreground workers và manifest merge

Nếu dùng `setForeground()`/long-running worker, kiểm service type khai báo cho service do WorkManager quản lý, các permissions cần thiết và hướng dẫn AndroidX WorkManager cho phiên bản thư viện đang dùng. Manifest merge có thể cần override service declaration tương thích; không tạo một service trùng class tùy ý.

### 14.3. Android 15 bổ sung giới hạn theo loại/duration

Android 15 có các quy tắc target35 liên quan những foreground service types nhất định (ví dụ data sync/media processing và một số điểm khởi từ BOOT_COMPLETED), bao gồm giới hạn thời gian trong nền theo tài liệu. Khi test target35, **không** giả định một dataSync FGS có thể chạy vô hạn. Thời lượng/điều kiện cụ thể và ngoại lệ phải đối chiếu tài liệu Android 15 được dùng cho build thiết bị.

### 14.4. Đừng dùng permission thông báo làm cờ bật/tắt sync

User chọn Deny POST_NOTIFICATIONS không được làm local draft biến mất hoặc Worker lập tức đánh dấu C6 ACK. Tình trạng permission UI/FGS/WorkManager là các state khác nhau; kết quả server được xác nhận theo command/generation của outbox.

## 15. Android 14: runtime broadcast receiver flags

Với target Android 14/API34+ trên OS liên quan, khi đăng ký **context-registered receiver** cho broadcasts không chỉ thuộc nhóm system broadcasts, Android yêu cầu chỉ định receiver được exported hay không theo quy tắc. Các thư viện AndroidX cung cấp API trợ giúp.

~~~kotlin
val receiver = object : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action ==
            "com.example.studynotes.SYNC_STATUS_CHANGED"
        ) {
            // Validate payload; không đọc account khác.
        }
    }
}

val filter = IntentFilter(
    "com.example.studynotes.SYNC_STATUS_CHANGED"
)

ContextCompat.registerReceiver(
    context,
    receiver,
    filter,
    ContextCompat.RECEIVER_NOT_EXPORTED
)
~~~

Chỉ dùng `RECEIVER_NOT_EXPORTED` khi phù hợp với nguồn gửi dự kiến. Nếu receiver thực sự nhận broadcast từ app khác hoặc một số system senders, cần kiểm `RECEIVER_EXPORTED`, permission protection và authenticity. Với receiver chỉ đăng ký cho system broadcasts được phép, có ngoại lệ theo tài liệu; không gán cờ tùy tiện mà không kiểm.

### 15.1. Test đăng ký, phát và hủy

- Đăng ký receiver ở scope đúng lifecycle/owner; hủy đăng ký khi cần, tránh memory leak.
- Dùng broadcast đúng action/permissions theo contract.
- Test trên API32 (OS cũ), API34/35 với target32 và target34/35.
- Nếu app dùng internal events, ưu tiên repository Flow/WorkManager state thay vì broadcast toàn hệ thống nếu không cần thiết.

### 15.2. Thay đổi implicit intents

Android 14 cũng có những thay đổi bảo mật liên quan implicit intents và component visibility dành cho target tương ứng. Nếu StudyNotes định gọi Activity nội bộ, sử dụng explicit intent khi phù hợp; nếu xử lý deep link từ ngoài, duy trì exported/authorization đúng. Không thay tất cả implicit intents thành explicit một cách máy móc nếu chức năng cần system chooser.

### 15.3. Kiểm định payload nhận từ ngoài

Dù receiver exported vì use case, không tin `accountId`, noteId hoặc commandId từ broadcast là quyền thao tác. Check session/owner và domain constraints trước khi dùng; thiếu permission/validation là security bug, không chỉ compatibility regression.

## 16. Android 15: edge-to-edge và WindowInsets

Khi ứng dụng **target35+ chạy trên Android 15/API35+**, hệ thống thực thi edge-to-edge theo các quy định của release. Nội dung app có thể được bố trí tới mép màn hình dưới status/navigation bars; nếu layout không xử lý `WindowInsets` đúng, thanh công cụ, danh sách, TextField hoặc nút Lưu có thể bị che.

### 16.1. Triệu chứng StudyNotes

- Tiêu đề sổ tay sát hoặc nằm dưới status bar.
- Dòng cuối editor/CTA bị navigation gesture bar che.
- Khi bàn phím mở, nút Lưu bị che hoặc scroll không tới.
- Dialog/bottom sheet có khoảng đệm sai khi màn nhỏ.
- Navigation bar contrast/scrim không như kỳ vọng.
- Screenshot nhìn ổn trên máy 3-button nhưng hỏng trên gesture navigation.

### 16.2. Ví dụ cấu hình Compose

~~~kotlin
class MainActivity : ComponentActivity() {
    override fun onCreate(
        savedInstanceState: Bundle?
    ) {
        super.onCreate(savedInstanceState)

        enableEdgeToEdge()

        setContent {
            MaterialTheme {
                Scaffold { innerPadding ->
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(innerPadding)
                            .consumeWindowInsets(innerPadding)
                    ) {
                        Text("Sổ tay")
                        // Editor/list thực tế có scroll và xử lý IME.
                    }
                }
            }
        }
    }
}
~~~

Đoạn code dùng AndroidX Activity `enableEdgeToEdge()` và Compose Material3 APIs theo phiên bản tương thích, là **khung minh họa**, không phải bảo đảm xử lý đủ mọi insets của editor. `Scaffold` cung cấp `innerPadding` tùy bố cục; `consumeWindowInsets` giúp tránh áp trùng ở descendants trong những tình huống phù hợp. Ở màn thực, đo layout với thanh trên/dưới, IME, scroll container, dialogs và keyboard focus.

### 16.3. Không cộng padding hai lần

Nếu `Scaffold` đã tính safe insets mà child còn áp `statusBarsPadding()`/`navigationBarsPadding()` không phù hợp, sẽ tạo vùng trống thừa. Ngược lại, nếu không áp bất kỳ safe/IME inset nào, nội dung có thể bị che. Kiểm semantics và screenshot trên device thay vì suy “càng nhiều padding càng an toàn”.

### 16.4. Keyboard/IME là một nhánh riêng

Khi người học sửa A/N42, mở bàn phím rồi scroll xuống nút “Lưu”, test phải assert nút có thể tương tác và không bị che. Kiểm `imePadding()`/insets architecture phù hợp; chế độ adjustResize và edge-to-edge behavior tùy OS/framework. Không chỉ test editor khi bàn phím đóng.

### 16.5. Đừng dùng opt-out tạm thời làm lời giải dài hạn

Một release có thể cung cấp compatibility flag/opt-out chuyển tiếp, nhưng không nên dựa vào đó như chiến lược lâu dài nếu hệ điều hành/chính sách thay đổi. Thiết kế UI theo WindowInsets và kiểm các chế độ navigation là hướng bền vững hơn.

## 17. Back gesture và điều hướng: kiểm cả bản nháp chưa lưu

Tăng target đi cùng thay đổi hành vi Back/predictive back qua các Android releases và các thư viện Activity/Navigation. Dù app không viết mã `OnBackInvokedDispatcher` trực tiếp, hành vi Back từ hệ thống/gesture phải tiếp tục bảo vệ bản nháp chưa commit.

### 17.1. Hợp đồng StudyNotes

~~~text
Given:
  User đang sửa A/N42, text mới chỉ ở editor buffer.
When:
  User vuốt Back từ mép màn hoặc nhấn Back hệ thống.
Then:
  App tuân chính sách Save-before-leave:
    - chưa commit thì flush hoặc chặn rời màn có giải thích,
    - commit thành công mới cho điều hướng,
    - commit lỗi thì không xóa buffer, có Retry/Copy.
  Không báo SYNCED chỉ vì màn đã đóng.
~~~

### 17.2. Compose BackHandler ở đúng mức

~~~kotlin
@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel,
    onLeaveAfterSave: () -> Unit
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    BackHandler(
        enabled = state.hasUnsavedChanges ||
            state.isSaving
    ) {
        viewModel.requestSaveAndLeave()
    }

    LaunchedEffect(viewModel) {
        viewModel.leaveEvents.collect {
            onLeaveAfterSave()
        }
    }

    // Editor UI...
}
~~~

**Đây là skeleton**, `NoteEditorViewModel`, `hasUnsavedChanges`, `isSaving`, `leaveEvents` là interfaces/state do app triển khai. Trong code thật, cần chống duplicate Back requests và one-shot event mất/lặp khi lifecycle đổi. Khi không intercept, Navigation/Activity handling mặc định vẫn áp dụng. Không dùng `BackHandler` để chặn người dùng thoát vô thời hạn.

### 17.3. Predictive back không chỉ có nút

Test physical/software Back, vuốt từ mép ở gesture navigation, Back từ IME/keyboard state, và các đường Up trong top app bar. Nếu có API predictive back/animation phù hợp, kiểm preview animation/cleanup và trạng thái hủy gesture; một gesture **bị hủy giữa chừng** không được làm mất bản nháp hoặc thực hiện navigation commit trước ý định cuối.

### 17.4. Hành vi Back có thể không chỉ do target

Một phần phụ thuộc OS, phiên bản AndroidX Activity/Navigation và cách app đăng ký callback. Cần kiểm **trên cùng OS với hai APK target khác nhau**, đồng thời ghi dependency versions. Không quy mọi bug Back trên Android mới cho target35.

## 18. Android Compatibility Framework: điều tra một change theo ID

Android có các cơ chế **app compatibility changes** phục vụ thử nghiệm (tùy Android/API/device/debug settings), bao gồm màn **App Compatibility Changes** trong Developer Options hoặc công cụ dòng lệnh `am compat` trên các bản hỗ trợ. Mục tiêu là kiểm riêng một change được hệ thống quản lý.

Ví dụ lệnh **minh họa** (đọc ID từ tài liệu/thiết bị, không bịa số ID):

~~~bash
adb shell am compat enable CHANGE_ID com.example.studynotes
adb shell am compat disable CHANGE_ID com.example.studynotes
adb shell am compat reset CHANGE_ID com.example.studynotes
~~~

`CHANGE_ID` là placeholder; không chạy nguyên văn. Tính khả dụng, quyền và effect của override phụ thuộc phiên bản OS, loại change và app debuggable/profileable. Có changes không thể override hoặc không thể mô phỏng đầy đủ chỉ bằng flag.

### 18.1. Quy trình điều tra một change

1. Chạy APK target32 trên Android API35, ghi lỗi/không lỗi.
2. Chạy APK target35 trên cùng OS, giữ data/permissions hợp lệ tương đương.
3. Đọc change list Android35 và chọn **change ID có căn cứ**.
4. Nếu framework cho phép, thử override một change ở môi trường test.
5. Reproduce hành trình, lưu logcat và state.
6. Reset override để thiết bị không ảnh hưởng các case sau.
7. **Xác nhận cuối bằng APK target thực**, không chỉ trạng thái compatibility override.

### 18.2. Vì sao override không là bằng chứng phát hành?

Một change có thể kèm policy/system UI/permission/manifest semantics khác mà override không tái hiện hoàn toàn. Hơn nữa, thiết bị test có override còn app Play phát hành không có. Override là dụng cụ **khoanh vùng lỗi**, không là “cách tắt luật” ở production.

### 18.3. Không random disable tất cả changes

Tắt hàng loạt đến khi app pass sẽ che bug và khiến kết quả khó giải thích. Mỗi override cần một giả thuyết, ID, phiên OS, trước/sau và cleanup; không giữ override tồn tại giữa các runs.

## 19. Lệnh quan sát để không chẩn đoán mù

Trên thiết bị ADB được cấp quyền và đúng package:

~~~bash
adb devices
adb shell dumpsys package com.example.studynotes
adb shell dumpsys notification
adb shell dumpsys activity processes
adb logcat -c
adb logcat
~~~

Đây là **các lệnh minh họa để quan sát**; `dumpsys` có thể rất dài và chứa dữ liệu nhạy cảm, nên dùng máy test/fixture, lọc và bảo vệ logs. `adb logcat -c` xóa buffer log trên môi trường test, chỉ thực hiện có chủ đích để tái hiện sau đó; không chạy trên thiết bị người dùng thật nếu không có quyền.

### 19.1. Kiểm version thực khi test

Ngoài Gradle, `dumpsys package`/APK inspection có thể giúp xem target SDK, permissions và trạng thái package. Lưu thông tin này cạnh kết quả test, tránh test nhầm APK.

### 19.2. Kiểm quyền thông báo và channel

Quan sát `NotificationManagerCompat.areNotificationsEnabled()` cùng permission runtime và channel configuration. Mỗi API có ý nghĩa khác nhau: app-level notifications có thể tắt dù runtime request không còn cần thiết trên OS cũ; một channel riêng có thể bị user tắt. Không viết `if (permissionGranted) showNotification(); else dropOutbox()`.

### 19.3. Đọc exception theo hoàn cảnh

| Tín hiệu | Nhánh điều tra |
|---|---|
| Build/install yêu cầu exported | Merged manifest, intent filters, target31 |
| Exception PendingIntent | Flags immutable/mutable, explicit intent, OS/target |
| Notification không thấy | Permission, channel, user settings, app state |
| FGS start bị từ chối | Background state, target, type, permission, exemption |
| Runtime receiver registration crash | Register flags, nguồn broadcasts, target34 |
| Nút editor bị che | Edge-to-edge/insets/IME, target35 + OS35 |
| URI attachment không đọc sau restart | Picker grant/copy/persist, user action |
| WorkManager ENQUEUED lâu | Constraints, scheduler, OS policy, background state |
| Note A hiển thị ở B | Owner/DAO/session/navigation bug, ưu tiên bảo mật P0 |

### 19.4. Logcat không thay kiểm thử UI và DB

Log “sync completed” có thể được ghi trước khi Room commit ACK hoặc WorkManager kết thúc một lượt chưa hết outbox. Test phải assert Room revision/command và UI badge. Log là evidence bổ trợ để tìm thời điểm lỗi, không là nguồn xác nhận nghiệp vụ.

## 20. Room persistence khi nâng target: giữ dữ liệu quan trọng

Bản nháp offline A/N42 có `localRevision=6` và `lastAckedLocalRevision=5`. Sau in-place APK update target32→35, ứng dụng phải tiếp tục hiển thị nội dung rev6 và nhãn “Chưa đồng bộ”; chưa có căn cứ biến nó thành SYNCED.

### 20.1. Target tăng không tự migration Room

Thay `targetSdk` **không trực tiếp yêu cầu** tăng Room schema version. Tuy nhiên, trong thực tế người làm thường nâng AGP/Kotlin/Room/dependencies kèm theo, có thể thêm schema migration hoặc thay cách mã hóa. Đó là **biến độc lập** phải kiểm và báo rõ.

### 20.2. Không dùng fallback destructive migration để “sửa crash”

Nếu Room migration thiếu và người lập trình bật destructive migration tùy tiện, người dùng có thể mất note/offline outbox. Đây là lỗi nghiêm trọng hơn một layout padding; test in-place update từ DB file schema cũ trước khi cho phát hành.

### 20.3. Fixture kiểm bền vững

~~~text
Before app update:
  Account A, note A/S12/N42.
  Body: "Kotlin Flow\n- Ôn lại StateFlow".
  localRevision=6, lastAckedLocalRevision=5.
  Outbox C6 QUEUED, không có server ACK.

Action:
  Cài bản target35 cùng package/signature lên app cũ,
  không xóa app data, không đổi account.
  Giữ backend offline.

After:
  A/N42 body không đổi.
  localRevision=6, ACK floor=5.
  Outbox C6 còn đúng commandId/payload.
  UI vẫn "Chưa đồng bộ".
~~~

### 20.4. Trường hợp OS/permission thay đổi trước sync

Nếu notification permission bị từ chối sau update, đồng bộ qua WorkManager không được tự xóa C6. Nếu FGS bị hạn chế, có thể phải thay cơ chế lên lịch, nhưng **nghiệp vụ bền vững là Room/outbox**: lưu trước khi enqueue, retry đúng owner, tránh ACK giả.

## 21. WorkManager và thay đổi hệ thống: đo nghiệp vụ thay vì lịch chạy

WorkManager quản lý các work requests có constraints/retry và tương tác JobScheduler/OS. Nâng target có thể thay điều kiện foreground services, execution quotas và trạng thái background, nhưng không nên test bằng một mốc tuyệt đối “sau đúng 3 giây Worker phải chạy”.

### 21.1. Cấu trúc outbox bền

~~~kotlin
@Entity(
    tableName = "outbox",
    indices = [Index(value = ["accountId", "noteId"])]
)
data class OutboxCommand(
    @PrimaryKey val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val payloadBody: String,
    val status: String
)

enum class SyncStatus {
    QUEUED,
    SENDING,
    RETRY_PENDING,
    WAITING_AUTH,
    CONFLICT,
    ACKNOWLEDGED
}
~~~

Ví dụ schema học tập: phiên bản production có index, nullable columns, migration, tombstones, idempotency và server validator phù hợp.

### 21.2. Một Worker trả Success có thể vẫn còn pending

Worker có thể xử lý hết các command đang đủ điều kiện và trả `Result.success()`, trong khi một command `WAITING_AUTH/CONFLICT` còn tồn tại. UI phải đọc **outbox ACK summary/Room** chứ không đọc một Boolean “WorkManager thành công” để báo đã sync.

### 21.3. Test hai OS × hai target

| Ca | Điều kiện | Kỳ vọng |
|---|---|---|
| W1 | API32 target32, background offline | C6 còn QUEUED/RETRY_PENDING, không mất draft |
| W2 | API35 target32, background offline | C6 còn bền; behavior all-app được ghi nhận |
| W3 | API35 target35, background offline | Không crash FGS, C6 còn bền |
| W4 | API35 target35, mạng có lại | Worker gửi với credential A, có ACK đúng mới clear pending |
| W5 | API35 target35, session B active | Không dùng token B cho C6 của A |
| W6 | API35 target35, version conflict | C6 CONFLICT, không retry mãi rồi tự overwrite |
| W7 | API35 target35, user từ chối POST_NOTIFICATIONS | Room/outbox vẫn hoạt động; UI có thông báo trạng thái phù hợp |

### 21.4. Worker khởi động trước session hợp lệ

Sau reboot/app update, Worker có thể được schedule khi user chưa xác thực A. Nó phải chuyển `WAITING_AUTH` hoặc chờ credential hợp lệ, **không gửi C6 với token B** hoặc mở protected screen A từ background.

### 21.5. Không tự kích hoạt việc cấp quyền từ Worker

Permission prompts dành cho UI flow đúng lifecycle; background Worker không nên tự mở một Activity để xin quyền không phù hợp. Nếu tính năng cần người dùng, ghi state vào Room rồi hướng người dùng khi họ mở app.

## 22. Back/IME/insets: kiểm kết quả nhìn thấy được

Compose test không chỉ cần assert node tồn tại: trên API35 target35, một nút “Lưu” dưới navigation bar có thể tồn tại trong semantics nhưng người dùng không chạm được.

### 22.1. Test màn hình nhỏ và bàn phím

~~~text
Given:
  API35, target35, gesture navigation, fontScale=1.5.
  Editor A/N42 có text nhiều dòng.
When:
  Focus TextField làm IME xuất hiện,
  scroll xuống cuối và tìm nút Lưu.
Then:
  Có thể đưa nút vào vùng nhìn thấy và bấm.
  Keyboard/nav bars không che vùng thao tác.
  Sau Lưu, Room có text mới và badge pending đúng.
~~~

### 22.2. Test landscape, split screen và navigation mode

Kiểm ít nhất một máy gesture navigation và một chế độ 3-button nếu sản phẩm hỗ trợ. Chạy portrait/landscape, font scale lớn, trạng thái IME mở/đóng, dialog/bottom sheet, accessibility. Không cố hardcode top padding 24dp để sửa trên một model rồi làm hỏng máy có status bar khác.

### 22.3. Back gesture có tính huỷ

Người dùng có thể kéo predictive back rồi **hủy** gesture. Một implementation gửi `saveAndClose()` ngay khi gesture bắt đầu là sai nếu navigation chưa được xác nhận. Test chuỗi completed Back và canceled Back độc lập; đảm bảo dữ liệu không mất.

### 22.4. UI test và screenshot cần bổ sung nhau

Compose semantics có thể xác minh text/nút tồn tại và click được qua test framework; screenshot/visual review giúp thấy vùng che/cutout/bar contrast. Dù screenshot đẹp, vẫn cần test thực hành động lưu và chính xác dữ liệu Room.

## 23. Permissions: kiểm theo trạng thái chứ không chỉ API

Một bộ test permission phải có cả **được cấp**, **từ chối**, **đã cấp rồi thu hồi**, **fresh install**, **in-place update**.

| Quyền/nguồn | State cần test | Hành vi kỳ vọng |
|---|---|---|
| POST_NOTIFICATIONS (API33+) | Allow / Deny / channel tắt | Editor/sync không bị hỏng; notification theo quyền |
| Media/Photo Picker | chọn 1 ảnh / cancel / URI revoked | Không đọc ngoài phạm vi, attachment fallback |
| Location nếu app có use case | precise/approximate/deny | Không suy có precise khi user chỉ chọn approximate |
| Camera/mic nếu app dùng | while-in-use, deny, background | Không lén khởi FGS trái điều kiện |
| Exported components | internal vs external | Không lộ note khi intent từ app khác |
| Background FGS | allowed/exemption/not allowed | Không crash, dùng work phù hợp |
| Files/URI | access persists hoặc copy nội bộ | Offline draft không mất attachment đã cam kết |

### 23.1. Không xin mọi quyền ngay lúc app mở

Yêu cầu quyền nên gắn với thao tác người dùng và mục đích rõ; nếu từ chối, chức năng không cần quyền vẫn hoạt động. Khi nâng target, không tự “giải quyết” bằng cách thêm hàng loạt permission trong manifest mà không kiểm nhu cầu thực.

### 23.2. Test revoke permission trong khi app đang chạy

Khi user đổi quyền ở Settings, lifecycle/process có thể thay đổi. App nên đọc lại capability khi trở lại foreground và xử lý lỗi API bằng đường dự phòng, không giữ một `isGranted=true` trong singleton tới vô hạn.

### 23.3. Không kiểm quyền một lần rồi dùng mãi

URI permission, runtime permission, account session và app-op state có thể đổi. Mỗi thao tác nhạy cảm phải xử lý khả năng quyền không còn, kể cả sau process restart.

## 24. Kiểm data, security và account isolation khi nâng target

Một bản phát hành được xem là “tương thích” không thể chỉ không crash. Nó còn phải giữ **đúng quyền dữ liệu** trong các đường mới mà OS mở hoặc hạn chế.

### 24.1. Deep link và PendingIntent cùng chịu authorization

~~~text
Given:
  Session B đang active.
  Notification/deep link cũ tham chiếu A/N42.
When:
  App mở từ intent trên Android API35 target35.
Then:
  Không render body A cho B.
  Không gửi C6 của A bằng token B.
  UI chuyển sang đăng nhập/phù hợp quyền.
~~~

### 24.2. Quyền hệ thống và quyền nghiệp vụ khác nhau

System có thể cho phép mở Activity exported, nhưng backend vẫn phải kiểm access token/owner. Conversely, user đăng nhập A không tự cho phép app đọc mọi ảnh trên thiết bị nếu media permission không được cấp. Không dùng một cờ `authenticated` thay quyền Android.

### 24.3. Không bỏ qua xử lý lỗi để giảm jank

Trong quá trình tối ưu layout cho edge-to-edge hoặc chuyển work từ Service sang WorkManager, không được gỡ Room transaction/ACK guards để app “đỡ chậm”. Bất kỳ thay đổi kiến trúc nào phải có regression test draft pending và account isolation.

### 24.4. Data migration độc lập nhưng nằm trong release gate

Ngay cả khi schema Room không đổi vì target, nếu ứng dụng đổi dependency, serializer, URI storage hoặc cách encryption thì test migration vẫn bắt buộc. Không thể gọi một APK target35 “an toàn” khi note revision6 biến mất sau cài lên.

## 25. Kiểm trên emulator và thiết bị thật

| Môi trường | Phù hợp | Giới hạn |
|---|---|---|
| Unit JVM | Logic phân loại OS/target, reducer permissions và outbox state | Không chứng minh OS thật áp behavior |
| Robolectric | Nhiều API/framework behaviors, nhanh, deterministic | Không thay mọi OEM/system UI restriction |
| Emulator API32–35 | Permission flows, Compose, installer, background state | Scheduler/CPU/OEM khác thiết bị thật |
| Thiết bị thật API đại diện | Insets, gesture, camera/picker, notification, background work | Mất thời gian, cần kiểm test fixtures |
| Manual exploratory QA | Các luồng system dialogs/Settings phức tạp | Phải lưu test script/evidence để tái hiện |
| Backend test environment | Authorization và ACK idempotency | Không thay Android runtime restrictions |

### 25.1. Kiểm nhiều navigation modes

Gesture navigation, 3-button navigation, bàn phím phần cứng/IME, các màn có cutout, density/font scale khác nhau. Edge-to-edge có thể lộ lỗi chỉ ở một tổ hợp, vì vậy cần ít nhất một thiết bị đại diện và screenshot/interaction check.

### 25.2. Kiểm WorkManager trong môi trường có scheduler thật

WorkManager Testing có thể điều khiển constraints/trạng thái để kiểm logic Worker, nhưng không thể thay toàn bộ behavior JobScheduler/Doze/OEM trên thiết bị thật. Dùng integration tests cho logic, device tests cho tính tương thích thực tế và kỳ vọng timing phù hợp.

### 25.3. Tránh giả định bản emulator chạy tốt là đủ

Một app có native dependencies, media codecs, file providers, notification settings hoặc memory page size khác có thể lỗi trên một nhóm thiết bị thật. Ghi hardware/ABI/API trong crash reports và phân loại theo thiết bị.

## 26. Thiết kế test harness có khả năng tái hiện

Một bộ kiểm thử target SDK đáng tin cần kiểm soát **APK**, **OS**, **app data**, **quyền**, **mạng**, **tài khoản** và **công việc nền**. Không thể thay OS thật bằng một Boolean `targetSdk=35` trong fake ViewModel rồi tuyên bố compatibility PASS.

### 26.1. Test fixture chung

~~~kotlin
data class CompatibilityFixture(
    val osApi: Int,
    val targetSdk: Int,
    val accountId: String,
    val notebookId: String,
    val noteId: String,
    val localRevision: Long,
    val lastAckedLocalRevision: Long,
    val networkAvailable: Boolean,
    val notificationAllowed: Boolean
)
~~~

`osApi` và `targetSdk` chỉ là **metadata mong đợi của thiết bị và APK test**, không phải các biến có thể thay rồi hệ thống tự đổi behavior. Test harness phải xác minh giá trị thật từ OS/package trước khi chạy case.

### 26.2. Bộ dữ liệu kiểm thử Room

~~~text
Fixture OFFLINE_A:
  Account A active; notebook S12.
  A/N42 body="Kotlin Flow\n- Ôn lại StateFlow".
  localRevision=6; ackedLocalRevision=5.
  Command C6 QUEUED.
  Backend fake offline; chưa có server ACK.

Fixture ACCOUNT_B:
  B/N42 body="Không phải ghi chú của A".
  Session B active.
  A/N42, C6 vẫn lưu theo privacy policy.
  B không có quyền xem A/N42.

Fixture SYNC_ACK_A:
  A/N42 localRevision=6; ackedLocalRevision=6.
  C6 ACKNOWLEDGED; không có pending command khác.
  Backend đã xác nhận đúng C6.
~~~

Các fixture độc lập; không đặt `OFFLINE_A` rồi chèn `SYNC_ACK_A` giữa một test kiểm pending trừ khi đó chính là timeline cần kiểm.

### 26.3. Ba tầng assertions

| Tầng | Điều cần kiểm |
|---|---|
| **Hệ thống** | OS API, target thực, permission state, exported/FGS/receiver behavior |
| **Ứng dụng/UI** | User có hoàn thành thao tác, text/status/badge/Back/Insets đúng |
| **Dữ liệu nghiệp vụ** | Room revision/outbox đúng, không lộ A/B, ACK chỉ khi server xác nhận |

Một ca chỉ kiểm “không crash” là chưa đủ, nhất là permission Deny và Worker constraints có thể làm feature âm thầm không chạy.

### 26.4. Điều kiện pass sau app update

In-place update cần giữ app data và session/owner khi policy cho phép, bảo đảm migration, WorkManager persisted jobs, notification channels và PendingIntent không làm lộ dữ liệu. Không dùng `uninstall` hoặc `pm clear` trong ca này, vì xóa dữ liệu khiến phép thử mất ý nghĩa.

## 27. Instrumented tests cho permission, intents và receiver

Các test Kotlin JVM có thể xác minh hàm reducer, nhưng chỉ Android device/emulator mới thể hiện đầy đủ system permission dialogs và compatibility behavior.

### 27.1. Kiểm precondition trong instrumented test

~~~kotlin
@Test
fun installedApkMatchesMatrixCell() {
    val context =
        InstrumentationRegistry
            .getInstrumentation()
            .targetContext

    val expectedOs = 35
    val expectedTarget = 35

    assertEquals(
        expectedOs, Build.VERSION.SDK_INT
    )
    assertEquals(
        expectedTarget,
        context.applicationInfo.targetSdkVersion
    )
}
~~~

Đây là test cho **ô API35/target35**, không dùng nguyên xi trên API32. Có thể truyền expected values qua instrumentation arguments hoặc build config có kiểm soát; đọc target thật từ `applicationInfo` để phát hiện cài nhầm artifact.

### 27.2. Test notification permission

~~~text
Given:
  Android API33+; app target33+; fresh install
  với trạng thái notifications chưa cấp theo fixture.
When:
  User chọn "Bật thông báo" rồi Deny.
Then:
  UI giải thích thông báo đang tắt.
  Màn tạo/sửa note vẫn sử dụng được.
  A/N42 revision6/C6 pending được giữ.
  Không có crash hay vòng request permission vô hạn.
~~~

**Biến thể độc lập:** Allow, đổi quyền trong Settings khi app đang nền, channel bị disable, in-place update từ bản target cũ có channel. Với notification prompt thực, dùng Android instrumentation/UIAutomator có khả năng thao tác system UI hoặc test permissions ở boundary thích hợp. Không chỉ fake callback `onPermissionResult(false)` rồi nói đã test Android13.

### 27.3. Kiểm manifest và PendingIntent

~~~text
Case I1:
  target35, launcher Activity có exported cần thiết.
  App cài/launch được; component internal không lộ ngoài.

Case I2:
  notification PendingIntent có immutable/mutable đúng use case.
  User bấm notification từ background.
  Mở Activity đúng, không crash.

Case I3:
  session B active, notification cũ trỏ A/N42.
  Activity không render dữ liệu A.
~~~

### 27.4. Runtime receiver

Chạy cùng code receiver trên API32 và API34/35 với target32/target34/35. Kiểm đăng ký với cờ phù hợp, nhận action dự kiến, unregister lifecycle và không nhận dữ liệu không tin cậy từ sender khác khi receiver được internal-only. Nếu test gửi custom broadcast, phải mô phỏng đúng permission/exported behavior của môi trường thực.

### 27.5. Permission được cấp rồi thu hồi

System có thể thay đổi process/lifecycle khi user vào Settings và revoke permission. Test mở lại app, đánh giá lại quyền và cho user cách tiếp tục. Không dùng giá trị `isGranted` cũ trong ViewModel như chân lý bất biến.

## 28. Compose UI tests cho edge-to-edge và Back

Khi target35 trên OS API35, UI phải tiếp tục thao tác được trong các chế độ thanh điều hướng và bàn phím khác nhau.

### 28.1. Rendering test đơn giản

~~~kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun noteEditorRendersPendingDraft() {
    composeRule.setContent {
        NoteEditorContent(
            state = NoteUiState(
                body = "Kotlin Flow\n- Ôn lại StateFlow",
                locallySaved = true,
                pendingSync = true
            ),
            onSave = {},
            onBack = {}
        )
    }

    composeRule.onNodeWithTag("note.editor")
        .assertTextContains("Ôn lại StateFlow")
    composeRule.onNodeWithTag("note.sync")
        .assertTextEquals("Chưa đồng bộ")
    composeRule.onNodeWithTag("note.save")
        .assertExists()
}
~~~

`NoteEditorContent` và `NoteUiState` là **test fixture do dự án viết**, không phải AndroidX APIs có sẵn. Test này chứng minh **rendering từ một state đã cho**, chưa chứng minh hệ thống thực thi edge-to-edge hoặc bản nháp tồn tại trong Room.

### 28.2. Hành trình instrumented trên API35

~~~text
Arrange:
  APK target35 thật, Android API35 thật.
  Gesture navigation, portrait, IME ban đầu đóng.
  App dữ liệu A/S12/N42 rev6/ACK5.

Act:
  Mở note; focus TextField; mở IME.
  Scroll nội dung dài tới nút Lưu.
  Bấm Lưu, đóng IME; dùng Back.
  Mở lại note.

Assert:
  Nút Lưu thao tác được không bị bars/IME che.
  Room còn draft đúng revision.
  Không có crash/giữ focus sai.
  Nhãn Chưa đồng bộ vẫn đúng vì C6 chưa ACK.
~~~

Không chỉ assert `assertExists()`, vì node có thể ở semantics tree nhưng nằm ngoài màn hoặc bị layer khác che. Kết hợp click thực, `assertIsDisplayed()` khi phù hợp, screenshot/visual QA trên device và kiểm postcondition Room.

### 28.3. Back intercept khi chưa lưu

~~~text
Given:
  User gõ thêm văn bản nhưng autosave chưa commit.
When:
  User vuốt Back ngay.
Then:
  App flush trước khi rời hoặc giữ màn nếu save lỗi.
  Không mất chữ khi reopen.
~~~

Đây là một **test nghiệp vụ quan trọng**, vì nâng AndroidX/target/gesture behavior không được làm mất dữ liệu dù animation Back có thay đổi.

### 28.4. Test screenshot có giới hạn

Screenshot bắt được thanh trạng thái, navigation bar, màu sắc và clipping; nhưng nó không tự chứng minh nút bấm được, không chứng minh Room commit hay TalkBack semantics. Cần phân tầng test và lưu ảnh fixture, không chụp note thật.

## 29. Unit/integration tests cho WorkManager và Room

### 29.1. Kiểm ACK đúng revision, không suy từ Worker state

~~~text
Given:
  localRevision=6, ACK=5, C6 QUEUED.
  WorkInfo.State=SUCCEEDED do lượt work xử lý xong nhưng C6 chưa ACK.
Expected:
  Note N42 vẫn "Chưa đồng bộ".
~~~

Test ViewModel reducer ở JVM có thể dùng fake `SyncSummary`; Room integration phải xác minh command row. WorkManager Testing kiểm constraints/worker behavior, không thay thế server ACK.

### 29.2. ACK cũ đến sau chỉnh sửa mới

~~~text
T0 Worker gửi C6 (payload rev6).
T1 User sửa tiếp; Room localRevision=7, C7 QUEUED.
T2 Server ACK C6.
Expected:
  C6 được ACK; ACK floor có thể lên 6.
  Body rev7 không bị ghi đè.
  C7 vẫn chưa ACK.
  UI vẫn "Chưa đồng bộ" trên mọi API/target.
~~~

Bất biến này **độc lập** với behavior change nhưng bắt buộc giữ khi thay scheduler/FGS design. Không sửa bằng `UPDATE notes SET pendingSync=0 WHERE noteId=:id`.

### 29.3. Test giới hạn background có quan sát

Test này không đòi Worker bắt đầu trong vài giây cố định. Nó kiểm:

- Work được enqueue hợp lệ.
- Constraints/initial state hợp lý.
- Khi môi trường điều khiển cho phép và Worker được thực thi, command C6 được gửi đúng owner, một lần hoặc idempotent retry.
- Khi bị trì hoãn, local draft vẫn còn và UI nêu pending.
- Khi lỗi vĩnh viễn/permission cần người dùng, command chuyển WAITING_AUTH/CONFLICT thay vì retry vô hạn.

### 29.4. Test process death sau Room commit trước enqueue

~~~text
Given:
  Room đã commit note rev6 + outbox C6.
  App process chết trước WorkManager.enqueue.
When:
  App cold launch lại với account A hợp lệ.
Then:
  Repository/scheduler thấy C6 unresolved,
  re-enqueue theo policy không trùng command,
  UI tiếp tục thấy bản nháp và pending.
~~~

Room transaction không tự đảm bảo WorkManager enqueue trong cùng một transaction; cần reconciliation/scheduling khi bootstrap và idempotency. Test in-memory DB không chứng minh dữ liệu còn qua process death, cần file DB/harness tương ứng.

### 29.5. Test account isolation và authorization

C6 của A tồn tại khi user đang ở session B. Worker không được dùng token B để gửi dữ liệu của A, và UI không được đưa badge C6 lên B/N42. Domain/security tests vẫn bắt buộc dù app target cao hơn đã giúp chặn một số OS intents.

## 30. Ma trận hồi quy khi nâng target: 80 ca trọng điểm

Bảng sau là **danh mục những hành vi cần chọn kiểm theo tính năng thực có**. Không phải mọi ứng dụng đều dùng FGS, Photo Picker, camera hay broadcast. Nếu tính năng không có, đánh dấu **N/A có lý do** thay vì viết test giả.

| # | Cấu hình/hành động | Kết quả cần chứng minh |
|---:|---|---|
| 1 | target32 trên API32 | Baseline đã được ghi rõ |
| 2 | target32 trên API35 | Tách OS all-app changes |
| 3 | target35 trên API32 | Không dùng API35 không guard |
| 4 | target35 trên API35 | Target-specific regression |
| 5 | target33 trên API35 | Khoanh vùng thay đổi target33 |
| 6 | target34 trên API35 | Khoanh vùng target34 |
| 7 | Kiểm Gradle target vs APK installed | Không test nhầm variant |
| 8 | Target đổi nhưng dependency đồng thời đổi | Báo rõ biến thứ hai |
| 9 | Fresh install | Permission/channels theo trạng thái mới |
| 10 | In-place update | Giữ app data/quyền theo policy |
| 11 | OS upgrade với app giữ target | Phân biệt OS effects |
| 12 | Room schema cũ có dữ liệu | Migration không xóa draft |
| 13 | Room migration thiếu | Không dùng destructive fallback để che |
| 14 | Manifest Activity MAIN/LAUNCHER | Exported đúng, cài/launch được |
| 15 | Deep link Activity external | Intent contract hoạt động |
| 16 | Deep link A/N42 khi session B | Không lộ A |
| 17 | Internal Service exported | Không mở trái phép |
| 18 | Receiver từ dependency merge | Merged manifest hợp lệ |
| 19 | PendingIntent không có mutability trong bản lỗi | Test/lint phát hiện |
| 20 | PendingIntent Immutable cho notification tap | Hoạt động đúng |
| 21 | Mutable PendingIntent có lý do | Không cho sửa extras tùy ý |
| 22 | Notification tap khi app đã mở | Route/Back đúng |
| 23 | Notification tap cold start | Route và session gate đúng |
| 24 | Notification target33 fresh install Deny | App vẫn tạo note được |
| 25 | Notification Allow | Channel/notification hiển thị theo setting |
| 26 | Permission được cấp rồi revoke | UI cập nhật, không crash |
| 27 | App update từ target32 lên target35 | Trạng thái permission migration hợp lý |
| 28 | Channel bị user tắt | Không tuyên bố notification đang bật |
| 29 | POST_NOTIFICATIONS bị từ chối | Outbox C6 vẫn pending |
| 30 | FGS notification và user Deny | Tuân theo FGS contract |
| 31 | Photo Picker user cancel | Không tạo attachment hỏng |
| 32 | Picker chọn một ảnh | App đọc đúng URI được cấp |
| 33 | App restart sau chọn ảnh | Attachment bền theo policy |
| 34 | URI bị thu hồi/provider không còn file | Graceful error |
| 35 | READ_MEDIA permission Deny | Đường không cần media permission vẫn chạy |
| 36 | Android14 partial photo access | Không truy cập ảnh ngoài lựa chọn |
| 37 | Thumbnail/avatar không phải media rộng | Không xin quyền quá mức |
| 38 | Background startForegroundService không hợp lệ | Không crash/vòng retry |
| 39 | WorkManager delayed theo OS constraints | Room draft vẫn còn |
| 40 | Worker API35/target35 chạy với internet | C6 gửi/ACK đúng |
| 41 | Worker offline | Không xóa C6 |
| 42 | Worker waiting auth | Không gửi token B |
| 43 | FGS type thiếu trong cấu hình lỗi | Test phát hiện đúng failure |
| 44 | FGS type + permissions đúng | Chạy trong use case được phép |
| 45 | Long-running Worker dùng foreground | Manifest/FGS config đúng |
| 46 | FGS bị time limit/khởi từ boot hạn chế | Graceful stop/queue |
| 47 | Runtime receiver non-system | Register flags đúng |
| 48 | Receiver chỉ system broadcasts | Xử lý ngoại lệ đúng tài liệu |
| 49 | Receiver external | Permission/validation không lộ dữ liệu |
| 50 | Runtime receiver unregister | Không leak/crash sau lifecycle |
| 51 | Explicit intent tới internal component | Không dựa implicit intent bị hạn chế |
| 52 | Deep link payload giả mạo | Session/authorization kiểm lại |
| 53 | Edge-to-edge API35 target35 | Status bar không che header |
| 54 | Navigation bar gesture | Nút Lưu không bị che |
| 55 | 3-button navigation | Insets không nhân đôi |
| 56 | Keyboard mở/đóng | TextField, CTA scroll/click được |
| 57 | Landscape/split screen | Editor không crop |
| 58 | Font scale lớn | Text & CTA có thể truy cập |
| 59 | Predictive Back hoàn tất | Save-before-leave đúng |
| 60 | Predictive Back bị hủy | Không rời màn/mất draft |
| 61 | Top app bar Up | Hành vi tương thích Back |
| 62 | Activity recreation | Không tạo outbox duplicate |
| 63 | Process death sau Room commit | Draft/C6 vẫn có |
| 64 | App update khi C6 pending | C6 chưa được báo ACK giả |
| 65 | Server ACK6 khi local đã rev7 | Rev7 vẫn pending |
| 66 | WorkInfo SUCCEEDED nhưng C6 unresolved | UI vẫn Chưa đồng bộ |
| 67 | 409/412 conflict sau upgrade | Không auto-overwrite local |
| 68 | App A logout, B login khi worker A pending | Không gửi sai owner |
| 69 | Compatibility override một change | Có protocol/cleanup |
| 70 | Không reset compat override | Test harness phải phát hiện nhiễm |
| 71 | API mới hơn baseline | Thêm all-app/target rules mới |
| 72 | Thiết bị OEM có notification policy khác | App vẫn xử lý capability đúng |
| 73 | Có native .so trên thiết bị 16 KB pages | Kiểm native compatibility riêng |
| 74 | Mã Kotlin gọi API mới trên OS26 | Runtime guard/AndroidX hoạt động |
| 75 | App không dùng feature trong checklist | N/A có lý do, không test giả |
| 76 | Crash log không chứa info cá nhân | Bảo vệ dữ liệu |
| 77 | Cold launch từ launcher | Không crash startup components |
| 78 | Permission denied sau OS upgrade | Không bị vòng request vô hạn |
| 79 | Performance regression sau edge-to-edge | Đo thêm jank/insets có đối chứng |
| 80 | Build định phát hành theo Play deadline hiện hành | Kiểm policy mới nhất và evidence |

### 30.1. Không thể khẳng định 80 ca đã PASS chỉ bằng test chạy xanh

Bảng là **phạm vi lựa chọn**; mỗi kết luận cần log/trace/screenshot/database assertion phù hợp. Trên app chỉ dùng Room và Compose không có camera, nhiều hàng là N/A. Những hàng về permission/FGS phải được kiểm trên Android thật, không chỉ unit test.

### 30.2. Ưu tiên P0 trước

Nếu app không thể cài vì exported, mất draft vì migration, mở sai account hoặc Worker gửi command của A bằng token B, dừng release và xử lý ngay. Một ảnh padding hơi lệch ở P2 cũng nên sửa nhưng không được đánh đồng với rò dữ liệu P0.

### 30.3. Cùng hành trình, khác điều kiện cài

Một case notification có thể phải lặp theo fresh install và update. Một case Room cần file DB được seed từ build cũ; một case Back cần gesture navigation/IME mở. Ghi rõ preconditions, tránh test chỉ bấm cùng nút trên một máy đã được cấp mọi quyền.

## 31. Những thay đổi cũ vẫn có thể ảnh hưởng: storage và package visibility

Dù ca StudyNotes đang nâng target32→35, kỹ sư vẫn phải kiểm những quy tắc từ các API thấp hơn khi có code legacy, dependency mới hoặc tính năng hiếm dùng.

### 31.1. Scoped storage không phải chỉ API35 mới bật

Android 10–11 thay đổi cách ứng dụng truy cập shared storage theo OS/target. Ghi chú Room lưu trong app-private storage thường **không** cần quyền đọc toàn bộ external storage. Nếu người học chọn ảnh, dùng Photo Picker, Storage Access Framework hoặc MediaStore theo use case; đừng xây ứng dụng quanh đường dẫn file tuyệt đối.

~~~text
Cách dễ lỗi:
  Lưu "/sdcard/DCIM/photo.jpg" vào Room.
  Mặc định mọi OS/target đều đọc được sau restart.

Hướng phù hợp:
  User chọn media qua picker.
  App xử lý URI grant/copy bền đúng contract.
  Room lưu attachment metadata theo account/note.
  Khi provider không còn quyền, app báo lỗi có thể xử lý.
~~~

Vì target32 baseline đã chịu nhiều scoped-storage rules, nếu target35 bị lỗi mở ảnh thì phải phân tích **URI/permissions, OS và library changes** trước khi kết luận một luật mới chỉ do target35.

### 31.2. Package visibility

Từ Android 11/API30, khả năng truy vấn danh sách ứng dụng khác bị giới hạn theo quy tắc OS/target. Nếu StudyNotes cần chia sẻ note sang ứng dụng khác, nên dùng system chooser/intent resolver phù hợp hoặc khai báo `<queries>` đúng nhu cầu. Tránh tự xin quyền truy vấn quá rộng chỉ để xem “có bao nhiêu app đã cài”.

### 31.3. FileProvider và share intents

Nếu chia sẻ một file ảnh/markdown từ app-private storage, dùng `content://` từ FileProvider với URI grant và MIME type thích hợp; không dùng `file://` công khai hoặc exported provider thiếu bảo vệ. Test khi không có app xử lý, user hủy chooser, recipient không có quyền URI và account B không được nhận tài liệu của A.

## 32. Bài thực hành: nâng targetSdk 32 → 35 theo từng nấc

**Bối cảnh giả định:** StudyNotes là ứng dụng Kotlin/Compose dùng Room cho offline notes, WorkManager cho sync và notification nhắc nhở. Nhóm muốn kiểm target32 → 33 → 34 → 35 trước khi phát hành, nhưng **chưa thay nghiệp vụ hoặc xóa dữ liệu**.

### 32.1. Dữ kiện cố định

| Trường | Giá trị |
|---|---|
| `minSdk` | 26 |
| `compileSdk` | 35 trong bài, không khẳng định mới nhất |
| Source | Commit `BASE`, cố gắng giữ dependency versions |
| Target variants | 32, 33, 34, 35 |
| Thiết bị | Android API32, 33, 34, 35 |
| Tài khoản A | A/S12/N42 |
| Nội dung A/N42 | `Kotlin Flow\n- Ôn lại StateFlow` |
| Local / ACK | 6 / 5 |
| Outbox | C6 QUEUED, backend fake offline |
| Tài khoản B | B/N42 = `Không phải ghi chú A` |
| Các chức năng | Notification, Photo Picker, deep link, editor, Worker |

Mỗi ca sau bắt đầu từ một fixture được reset; chỉ các mốc T0–Tn **trong cùng ca** mới liên tiếp. Không trộn tình huống notification Allow với Deny hay ACK với pending.

### Ca A — So sánh cùng OS, khác target

~~~text
T0: Cài APK target32 trên Android API35.
T1: Mở A/S12/N42, ghi UI và Room/outbox.
T2: Cài target35 trên cùng OS, điều kiện dữ liệu/permission
    tương đương theo protocol.
T3: Mở lại note và thực hiện cùng hành động.
Expected:
  Body local đúng, C6 chưa ACK nên badge PENDING.
  Những khác biệt có logcat, screenshot, target/OS.
  Không kết luận nguyên nhân nếu build/deps/data khác.
~~~

**Yêu cầu:** lập ma trận 2×2 (OS32/35 × target32/35), giải thích vì sao so target32/API32 với target35/API35 không cô lập target-specific behavior.

### Ca B — Deny notification

~~~text
T0: Fresh install target35/API35, notifications chưa cấp.
T1: User yêu cầu bật nhắc nhở, system permission prompt.
T2: User chọn Deny.
Expected:
  UI giải thích thông báo chưa bật.
  Room A/N42, C6 không bị xóa hoặc ACK giả.
  Tạo/sửa ghi chú vẫn được.
~~~

**Biến thể độc lập:** user Allow; **biến thể khác:** app target32 có notification channel, nâng target35 bằng in-place update và kiểm trạng thái quyền được chuyển theo chính sách OS.

### Ca C — WorkManager ở nền

~~~text
T0: A/N42 rev6/ACK5, C6 QUEUED.
T1: User bấm Home, app ở nền.
T2: Network có lại; OS cho WorkManager cơ hội chạy
    theo constraints và scheduling.
Expected:
  Không crash do FGS start/type/permission.
  Nếu chưa được chạy, C6 vẫn bền.
  Nếu gửi được, chỉ dùng credential A.
  UI SYNCED chỉ khi server ACK đúng C6.
~~~

**Yêu cầu:** giải thích vì sao `Thread.sleep(3000)` rồi assert Worker đã SUCCEEDED không phải kiểm thử đáng tin.

### Ca D — Edge-to-edge và Back

~~~text
T0: Target35/API35, gesture navigation, fontScale1.5.
T1: Focus editor, IME hiện, scroll tới nút Lưu.
T2: Lưu và kiểm Room transaction.
T3: Nhập chữ mới chưa commit, thử Back hoàn tất.
T4: Lặp lại bằng gesture Back bị hủy giữa chừng.
Expected:
  Editor/nút Lưu không bị che bởi insets/IME.
  Back hoàn tất tuân Save-before-leave.
  Back bị hủy không mất nội dung.
~~~

**Yêu cầu:** đề xuất screenshot/semantics assertions và một Room assertion để chứng minh thực sự lưu chứ không chỉ render.

### Ca E — Photo Picker offline

~~~text
T0: Target35/API35, user chọn ảnh qua system picker.
T1: App commit attachment metadata và nội dung/cấp quyền
    bền phù hợp với use case.
T2: Process kết thúc; app mở lại khi offline.
Expected:
  Attachment đã hứa lưu còn đọc được.
  App không truy cập ảnh ngoài phạm vi được cấp.
  Local draft vẫn pending nếu chưa upload/ACK.
~~~

**Yêu cầu:** giải thích vì sao lưu `content://...` dạng String không đủ bảo đảm truy cập sau restart.

### Ca F — Intent từ tài khoản cũ

~~~text
T0: Notification cũ trỏ A/N42.
T1: User logout A rồi login B.
T2: Tap notification từ system UI.
Expected:
  Component xử lý theo exported/PendingIntent contract.
  Không render dữ liệu A cho B.
  Không gửi C6 bằng token B.
~~~

**Yêu cầu:** phân biệt permission hệ thống cho phép mở Activity với authorization domain cho phép đọc ghi chú.

### Ca G — In-place upgrade

~~~text
T0: Target32 đã cài, Room có A/N42 rev6/ACK5,
    command C6 QUEUED, server offline.
T1: Cài APK target35 cùng package/signature hợp lệ,
    không xóa app data.
T2: Launch app, mở A/S12/N42.
Expected:
  Không crash start/migration.
  Body local không đổi; C6 cùng ID/owner/payload.
  Badge vẫn Chưa đồng bộ.
~~~

**Yêu cầu:** giải thích vì sao `pm clear` trước T1 sẽ hủy giá trị của bài test upgrade.

### 32.2. Phần thực hiện

1. Xây artifacts target32/33/34/35 và xác minh manifest trong APK đã cài.
2. Chuẩn bị API32/33/34/35 emulator hoặc thiết bị test, giữ tài khoản/fixture nhất quán.
3. Seed Room C6 pending bằng data giả định; không lấy ghi chú thật.
4. Chạy A–G, ghi từng precondition, outcome, logcat, permission state, screenshot.
5. Khi fail, xem release behavior changes chính thức và dùng compatibility override nếu thiết bị cho phép, rồi reset.
6. Sửa một nhóm issue, kiểm lại trên cùng OS với target cũ/mới.
7. Viết báo cáo PASS/FAIL/N/A kèm bằng chứng, không tự xem N/A là PASS.

### 32.3. Hướng tự đối chiếu

| Ca | Đáp án chính |
|---|---|
| A | Cùng OS khác target là so sánh quan trọng nhất để cô lập behavior |
| B | Deny notification không làm mất Room/outbox hay suy SYNCED |
| C | OS scheduling không có deadline vài giây cố định; chỉ ACK thật mới clear pending |
| D | Insets/IME/Back vẫn thao tác được, hủy gesture không commit nhầm |
| E | URI cần grant/copy bền theo contract; String URI không là permission |
| F | Exported/PendingIntent không thay account authorization |
| G | In-place upgrade phải giữ data và migration, không xóa app storage |

**Tiêu chí đạt:** không chỉ “APK target35 mở được”, mà J1–J6 vẫn đúng trong các trạng thái OS/permission và dữ liệu offline không mất hay rò tài khoản.

## 33. Quy trình xử lý một hồi quy cụ thể

**Bug giả định:** sau nâng target35, nút Lưu bị che khi mở bàn phím trên màn hình nhỏ.

### 33.1. Thu điều kiện tái hiện

~~~text
OS API: 35
APK target: 35
Navigation: gesture
Font scale: 1.5
State: editor mở, IME đang hiện
Expected: nút Lưu cuộn tới và bấm được
Actual: nút nằm dưới navigation/IME area
~~~

### 33.2. So sánh có đối chứng

Chạy target32 và target35 **trên cùng API35**, giữ font scale/dữ liệu/keyboard/nav mode. Nếu target35 lỗi còn target32 không, ưu tiên kiểm edge-to-edge và `WindowInsets`. Nếu cả hai lỗi, xem OS common behavior/Compose layout đã có sẵn.

### 33.3. Thu bằng chứng đúng loại

Lưu screenshot, Compose semantics, khả năng click thực, layout/insets debugging và Room state sau hành động lưu. Nếu là jank/độ trễ thay vì clipping, bổ sung Frame Timeline/trace. Không log nội dung ghi chú thật.

### 33.4. Sửa một điều và xác minh

Sửa áp `Scaffold(innerPadding)`/`imePadding()`/scroll container theo architecture hợp lý, không đồng thời thay Room migration. Chạy lại target32/API35, target35/API35, target35/API32; kiểm không có double padding và note vẫn commit.

### 33.5. Mẫu báo cáo issue (chưa phải kết quả đo thực)

~~~text
Issue: Save CTA occluded by IME on target35/API35.
Repro conditions: device X, gesture nav, fontScale1.5.
Hypothesis: Missing or duplicated insets on editor bottom.
Change: Correct insets ownership + scroll handling.
Validation required:
  target32/API35 = PASS after replay
  target35/API35 = PASS after replay
  target35/API32 = PASS after replay
  Room draft saved = PASS
Remaining: test landscape and device Y.
~~~

Các ô PASS trên là **mục tiêu cần đạt**, không phải kết quả kiểm thử đã được chạy trong bài. Không ghi tỷ lệ tái hiện khi chưa có run logs.

## 34. Tiêu chí Go/No-Go và kế hoạch phát hành

### 34.1. Xác minh chính sách Google Play tại thời điểm upload

Google Play có các yêu cầu target API và thời hạn áp dụng có thể thay đổi theo năm, loại app và nhóm thiết bị. Trước khi phát hành, kiểm **tài liệu chính sách đang có hiệu lực**, mức target phải đáp ứng cho new app/update và mọi ngoại lệ chính thức. **Không** sử dụng API35 trong ví dụ như lời khẳng định mức tối thiểu hiện hành vào năm người học đang làm bài.

### 34.2. Các trường hợp No-Go

- Không cài/khởi chạy được vì manifest/exported/permission.
- Mất bản nháp local hoặc command outbox khi nâng APK.
- Mở deep link/notification làm lộ note của account A cho B.
- Background service crash hoặc sync bị kẹt không có đường retry/giải quyết.
- Deny POST_NOTIFICATIONS khiến chức năng không cần quyền cũng hỏng.
- Người học không bấm được nút Lưu khi IME/system bars hiện.
- Attachment được báo đã lưu nhưng URI/content mất sau restart.
- Destructive Room migration được dùng vô điều kiện.
- Bộ kiểm thử thiếu bằng chứng cho OS/target/permission có rủi ro cao.
- Chưa xác minh target policy Play phù hợp lúc phát hành.

### 34.3. Phát hành theo giai đoạn

Sau khi QA đạt, có thể thử internal testing, closed testing, staged rollout tùy quy trình sản phẩm. Theo dõi crash/ANR, Play Console Android vitals, lỗi foreground service, lượng ghi chú pending sync lâu và phản hồi người dùng. Phân tích theo OS/target/device, nhưng **không gửi raw note body, token hay URI riêng tư** vào log/analytics.

### 34.4. Rollback không luôn là hạ target

Khi đã migrate Room schema hoặc Google Play yêu cầu target mới, phát hành lại APK cũ/target thấp hơn có thể bị giới hạn hoặc phá dữ liệu. Cần chuẩn bị **forward fix** trên target hợp lệ, dùng feature flag cho các luồng không thiết yếu khi thích hợp, không xóa draft/outbox để “giảm crash”. Nếu sync bị lỗi, ứng dụng vẫn phải cho người học đọc và sửa ghi chú offline theo chính sách.

### 34.5. Tiêu chí chấp nhận nên là hành trình, không chỉ API

Một phiên bản đạt yêu cầu khi user có thể mở, sửa, lưu offline, mở lại ghi chú, nhận notification theo quyền, chọn attachment, sử dụng Back/IME, đồng bộ khi điều kiện cho phép và chuyển tài khoản mà không lộ dữ liệu. Những hành trình đó mới kết nối quy tắc OS với chất lượng sản phẩm.

## 35. Checklist trước khi chấp nhận việc tăng targetSdk

### 35.1. Cấu hình và phạm vi

- [ ] Đã đọc all-app và target-specific changes cho từng release nằm trong phạm vi.
- [ ] Ghi rõ `minSdk`, `compileSdk`, `targetSdk` và OS API.
- [ ] Có artifacts target32/33/34/35 theo cùng commit hoặc có ghi chênh lệch.
- [ ] Manifest trong APK đã cài được xác nhận, không chỉ đọc Gradle.
- [ ] Có so sánh target cũ/mới **trên cùng OS**.
- [ ] Đã test OS cũ khi target tăng để kiểm runtime guards.
- [ ] Fresh install và in-place update là hai kịch bản độc lập.
- [ ] Không tự `pm clear` trong test giữ dữ liệu sau update.
- [ ] Những tính năng không có được đánh dấu N/A có lý do.

### 35.2. System components, permission và media

- [ ] Launcher/deep link exported đúng, Activity launch được.
- [ ] Merged manifest của third-party libraries đã được rà soát.
- [ ] Internal components không exported rộng không cần thiết.
- [ ] PendingIntent có mutability theo đúng use case.
- [ ] Intent/notification không bypass session và quyền account.
- [ ] POST_NOTIFICATIONS được xử lý đúng API/target, Allow và Deny.
- [ ] Notification channels, app settings và upgrade state đã kiểm.
- [ ] Deny notification không làm hỏng Room/WorkManager.
- [ ] Photo Picker xử lý Select/Cancel/null/URI unavailable.
- [ ] Attachment đã cam kết có grant/copy bền theo contract.
- [ ] Granular/partial media access được kiểm nếu app có use case.
- [ ] Không xin quyền toàn bộ kho ảnh chỉ để chọn một ảnh.
- [ ] Runtime receivers dùng flags, lifecycle và permission hợp lý.
- [ ] Broadcast/deep-link payload không được tin như authorization.

### 35.3. Background work và dữ liệu bền

- [ ] Các hạn chế foreground service từ nền đã được kiểm theo OS/target.
- [ ] FGS type và permissions được khai báo đúng khi app thật sự dùng.
- [ ] Long-running WorkManager foreground config tương thích.
- [ ] Có kiểm các quy tắc thời lượng/khởi động FGS của Android 15 nếu liên quan.
- [ ] Work không bắt buộc chạy ở mốc giây cứng trong test.
- [ ] Room draft/outbox còn sau in-place update.
- [ ] Room migration dùng dữ liệu file DB từ phiên bản cũ.
- [ ] Không dùng destructive migration để che thiếu schema migration.
- [ ] Worker offline giữ C6 và cho retry/reconciliation.
- [ ] WorkInfo Success không được coi là tất cả command đã ACK.
- [ ] ACK rev6 không đánh dấu local rev7 thành SYNCED.
- [ ] Worker của account A không dùng token B.
- [ ] UI account B không lộ note A qua Activity/PendingIntent.
- [ ] Có test lỗi network/permission/vòng đời cùng pending work.

### 35.4. Compose UI, thiết bị và phát hành

- [ ] Edge-to-edge target35/API35 được kiểm với WindowInsets.
- [ ] Status bar, navigation bar, display cutout không che CTA.
- [ ] IME mở/đóng và editor dài vẫn cuộn tới nút Lưu.
- [ ] Gesture navigation và 3-button navigation đều có coverage phù hợp.
- [ ] Back/Up và predictive Back không làm mất edit buffer.
- [ ] Font scale lớn, landscape/split-screen được thử.
- [ ] UI test có cả semantics/actions và visual checks khi cần.
- [ ] Compatibility overrides được ghi chép và reset.
- [ ] Test cuối chạy bằng **APK target thật**, không chỉ override.
- [ ] Đã thử emulator và thiết bị thật đại diện.
- [ ] Không tuyên bố API mới chạy đúng chỉ vì build xanh.
- [ ] Crash/ANR/permission metrics có thể giám sát sau rollout.
- [ ] Chính sách Google Play target API hiện hành đã được xác minh.
- [ ] Có báo cáo PASS/FAIL/N/A kèm bằng chứng và owner xử lý.
- [ ] Có kế hoạch forward fix nếu downgrade target bị hạn chế.
- [ ] Không đưa dữ liệu người dùng thật vào logs/screenshot/telemetry.

## 36. Tài liệu tham khảo chính thức

Đây là các điểm tra cứu theo chủ đề. Khi phát hành lên API cao hơn, **ưu tiên phiên bản tài liệu phù hợp OS/target đang dùng**, vì các quy tắc và deadline có thể thay đổi.

- [Android Developers — Android versions](https://developer.android.com/about/versions): điểm vào các tài liệu thay đổi hành vi qua từng release.
- [Android 12 — Behavior changes for apps targeting Android 12](https://developer.android.com/about/versions/12/behavior-changes-12): exported, PendingIntent và background restrictions.
- [Android 13 — Behavior changes for apps targeting Android 13](https://developer.android.com/about/versions/13/behavior-changes-13): nhóm thay đổi target33.
- [Android 13 — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): request, Deny, upgrade/pre-grant.
- [Android 14 — Behavior changes for apps targeting Android 14](https://developer.android.com/about/versions/14/behavior-changes-14): FGS types, implicit intents và receiver registration.
- [Android 15 — Behavior changes for apps targeting Android 15](https://developer.android.com/about/versions/15/behavior-changes-15): edge-to-edge và giới hạn target35.
- [Android Developers — Test and debug compatibility](https://developer.android.com/guide/app-compatibility/test-debug): compatibility changes framework và debugging.
- [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs): type, permission và ràng buộc khởi động.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background scheduling, constraints, retry.
- [Android Developers — WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent-testing): kiểm WorkManager trong môi trường test.
- [Android Developers — Request app permissions](https://developer.android.com/training/permissions/requesting): runtime permission UX và Deny.
- [Android Developers — Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh, quyền URI và tích hợp.
- [Android Developers — Data and file storage overview](https://developer.android.com/training/data-storage): app storage và shared storage.
- [Android Developers — Package visibility](https://developer.android.com/training/package-visibility): giới hạn truy vấn các app khác.
- [Android Developers — Edge-to-edge](https://developer.android.com/develop/ui/views/layout/edge-to-edge): xử lý system bars, insets và layout.
- [Android Developers — WindowInsets in Compose](https://developer.android.com/develop/ui/compose/system/insets): Compose padding/insets.
- [Android Developers — Predictive Back](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture): gesture, lifecycle và ứng dụng.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): routing từ IDs và back stack.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): schema migrations và test.
- [Android Developers — Test Room](https://developer.android.com/training/data-storage/room/testing-db): database integration tests.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo hiệu năng các hành trình thực trên thiết bị.
- [Google Play — Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878): xem chính sách đang hiệu lực trước khi upload.

**Ghi nhớ:** nâng `targetSdk` là thay đổi **hợp đồng tương thích với Android**, không phải sửa một con số rồi build lại. Hãy so APK target cũ/mới **trên cùng OS**, phân biệt all-app với target-specific changes, kiểm component/permission/FGS/Photo Picker/edge-to-edge, và bảo vệ Room/outbox trong mọi đường cập nhật. Một bản phát hành đạt chất lượng khi người học trên các thiết bị mục tiêu vẫn **mở, sửa, lưu và đồng bộ ghi chú đúng**, không mất bản nháp, không lộ dữ liệu tài khoản và không hiểu nhầm trạng thái đồng bộ.




