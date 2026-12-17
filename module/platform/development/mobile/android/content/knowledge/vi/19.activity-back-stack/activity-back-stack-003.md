# Chọn launch mode và intent flag theo hành vi quay lại

> **Chương:** Activity và task stack  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình qua ViewModel/Flow, lưu bằng Room, đồng bộ nền với WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.

Bạn đang làm một ứng dụng ghi chú có ba Activity: **Trang chủ → Danh sách → Chi tiết**. Từ màn Chi tiết, người dùng bấm “Trở về danh sách”. Nếu ứng dụng gọi `startActivity(Intent(..., NotesListActivity::class.java))` một cách máy móc, hệ thống có thể **tạo thêm một instance danh sách mới**. Nhấn Back sau đó lại trở về Chi tiết, dù người dùng tưởng mình đã rời Chi tiết. Đó là một lỗi điều hướng gây khó hiểu.

Để sửa đúng, cần phân biệt **task**, **Activity back stack**, **instance Activity**, **hành vi Back/Up**, rồi mới chọn `android:launchMode` trong manifest hoặc các flag của `Intent`. Bài này giải thích các trường hợp thực tế, gồm `standard`, `singleTop`, `singleTask`, `singleInstance`, `singleInstancePerTask`, `FLAG_ACTIVITY_CLEAR_TOP`, `FLAG_ACTIVITY_SINGLE_TOP`, `FLAG_ACTIVITY_NEW_TASK` và `FLAG_ACTIVITY_CLEAR_TASK`. Các ví dụ sử dụng Activity hiển thị Compose để gần với ứng dụng Android hiện đại; cuối bài phân biệt rõ stack Activity với **navigation back stack** trong ứng dụng một Activity.

> **Nguyên tắc:** Với luồng đi lại bình thường, hãy **ưu tiên hành vi mặc định và cơ chế Navigation**. Chỉ thay launch mode/Intent flag khi đã xác định chính xác thứ tự màn hình mong muốn, vì thay đổi task stack có thể làm Back hành xử trái kỳ vọng của người dùng.

## Mục tiêu học tập

Sau bài, bạn có thể:

1. Vẽ được task và Activity stack theo thứ tự **đáy → đỉnh** trước và sau khi mở Activity.
2. Phân biệt khi nào tạo instance mới và khi nào Activity hiện có nhận `onNewIntent()`.
3. Chọn `standard`, `singleTop` hoặc chế độ đặc biệt khi có yêu cầu cụ thể; không dùng `singleTask` để chữa mọi trường hợp điều hướng trùng.
4. Giải thích chính xác sự khác nhau giữa `CLEAR_TOP`, `SINGLE_TOP`, `NEW_TASK`, `CLEAR_TASK` và `REORDER_TO_FRONT`.
5. Dự đoán hành vi Back/Up sau khi tác vụ được tái sử dụng, dọn stack hoặc khởi chạy từ thông báo.
6. Dùng Kotlin/Compose và Logcat để kiểm tra số instance, `taskId`, `onCreate()`, `onNewIntent()` và các tình huống nhấn Back.
7. Phân biệt việc điều khiển **Activity stack** với `NavController.navigate()`/`popBackStack()` trong ứng dụng single-Activity.

## 1. Hiểu task, Activity và back stack trước khi cấu hình

Một **Activity instance** là một đối tượng Activity được tạo ở thời điểm chạy. Một class Activity như `NotesListActivity` có thể xuất hiện **nhiều instance** trong cùng một task, nếu launch mode và cách khởi chạy cho phép.

Một **task** là nhóm Activity được Android quản lý như một đơn vị công việc mà người dùng có thể đưa ra nền, quay lại từ Recents và tiếp tục. Trong mỗi task, các Activity được sắp theo **back stack kiểu LIFO** (*last in, first out*): Activity mới thường nằm trên cùng; Back thường gỡ Activity trên cùng để hiển thị Activity bên dưới.

Sơ đồ ba màn hình:

```text
Task T1 (đáy → đỉnh):
[HomeActivity#1] → [NotesListActivity#2] → [NoteDetailActivity#3]
                                         Back từ #3 ↵
Sau Back:
[HomeActivity#1] → [NotesListActivity#2]
```

Dấu `#1`/`#2`/`#3` là nhãn minh họa cho **instance**, không phải ID nội bộ của Android. Có thể dùng `System.identityHashCode(activity)` trong log để phân biệt đối tượng khi thử nghiệm.

| Khái niệm | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| **Task** | Một luồng công việc, có ID task và Activity stack. | Một process; một app có thể có nhiều task. |
| **Activity instance** | Đối tượng cụ thể của một Activity class. | Destination Compose hoặc ViewModel. |
| **Activity back stack** | Thứ tự các Activity trong task. | Danh sách state trong Room; navigation stack nội bộ Compose. |
| **Foreground/background** | Task đang tương tác hoặc được đưa ra nền. | Đã bị xóa khỏi stack. |
| **Back** | Thường quay về nơi người dùng vừa ở theo lịch sử thực tế. | Luôn đi về màn Trang chủ của app. |
| **Up** | Điều hướng tới màn hình cha hợp lý trong cấu trúc app. | Luôn giống Back khi mở từ deep link/thông báo. |

### Hành vi mặc định

Giả sử ba Activity đều dùng `standard`:

```text
Mở app       [Home]
Mở danh sách [Home, List]
Mở chi tiết  [Home, List, Detail]
Back         [Home, List]
Back         [Home]
```

Nếu từ Detail **khởi chạy thêm List** thay vì quay lại, kết quả là:

```text
Trước: [Home, List, Detail]
startActivity(Intent(this, List::class.java))
Sau:   [Home, List, Detail, List mới]
Back:  [Home, List, Detail]          ← Chi tiết hiện lại
```

Đây chính là lý do **không nên dùng `startActivity()` như một thay thế mặc định cho Back**. Nếu chỉ cần quay lại Activity đã mở ra màn hiện tại, thông thường để hệ thống xử lý Back hoặc gọi `finish()` theo ngữ cảnh là đủ.

### Home, Recents và Back là ba thao tác khác nhau

- **Home**: đưa task ra nền; các Activity thường còn trong stack nếu hệ thống không loại bỏ task/process.
- **Recents**: cho phép quay lại task hiện có; không có nghĩa nhất thiết phải tạo Activity root mới.
- **Back từ Activity không phải root**: thường gỡ Activity hiện tại và hiển thị Activity trước đó.
- **Back từ root launcher Activity**: trên **Android 12 (API 31) trở lên**, hệ thống mặc định đưa root launcher Activity cùng task ra nền thay vì kết thúc Activity như các phiên bản cũ hơn. Hành vi thực tế còn phụ thuộc việc app có tự can thiệp Back hay không.

Không đưa kết luận “Back luôn đóng app” vào yêu cầu thiết kế. Hãy kiểm tra trên phiên bản Android mục tiêu và để hệ thống giữ hành vi điều hướng quen thuộc.

## 2. Năm launch mode trong AndroidManifest

`android:launchMode` nằm ở thẻ `<activity>` trong `AndroidManifest.xml`. Nó xác định quy tắc Android dùng để tạo/tái sử dụng Activity khi có Intent mới.

| Launch mode | Khi mở Activity | Hành vi đáng chú ý | Mức độ nên dùng |
| --- | --- | --- | --- |
| `standard` (mặc định) | Thường tạo **instance mới** mỗi khi được khởi chạy. | Có thể có nhiều instance cùng class trong task. | **Lựa chọn mặc định** cho phần lớn màn hình. |
| `singleTop` | Nếu instance tương ứng **đang ở đỉnh** task, chuyển Intent tới nó bằng `onNewIntent()`; nếu không ở đỉnh, vẫn có thể tạo mới. | Tránh bản sao liên tiếp của Activity đang trên cùng. | Có ích cho Activity nhận Intent lặp khi đang hiển thị. |
| `singleTask` | Tạo/lựa chọn root của một task phù hợp; nếu instance đang tồn tại, tái sử dụng và đưa task liên quan lên trước. | Các Activity nằm **trên** instance đó trong task bị kết thúc, Intent tới `onNewIntent()`. | Chỉ cho trường hợp task entry đặc biệt; không phải mặc định cho màn chi tiết. |
| `singleInstance` | Giống nhóm `singleTask` nhưng Activity là thành viên **duy nhất** của task. | Activity khác được khởi chạy từ nó thường phải ở task khác. | Hiếm, có hành vi rất khác thông thường. |
| `singleInstancePerTask` | Mỗi task chỉ có một instance loại này ở **root**; nhiều task có thể chứa các instance khác nhau nếu dùng flag phù hợp. | Có thể nhiều task độc lập khi dùng `NEW_DOCUMENT` hoặc `MULTIPLE_TASK`. | Chuyên biệt, cần hiểu rõ cách Recents/task hoạt động. |

Hai chế độ đầu tiên là nhóm thường sử dụng; ba chế độ cuối có thể làm thay đổi cách Android chọn task, thứ tự Back và Recents. **Không dùng `singleTask` chỉ vì muốn màn List “không bị trùng” trong một luồng điều hướng thông thường.** Một ứng dụng nhiều màn hình thông thường có thể giữ `standard` ở manifest và điều khiển đúng luồng bằng Navigation hoặc flag cụ thể cho một lần mở.

### singleTop chỉ có tác dụng ở đỉnh

```text
Đang có:       [A, B, C]      (C trên cùng)
Mở C standard: [A, B, C, C']  (instance mới)
Mở C singleTop:[A, B, C]      (C.onNewIntent)
Mở B singleTop:[A, B, C, B']  (B cũ không ở đỉnh → tạo B mới)
```

Vì vậy `singleTop` **không phải** “chỉ một instance Activity trong toàn ứng dụng”. Nếu Activity ở dưới các màn khác, mở lại nó không tự tìm về đúng instance bên dưới.

### singleTask và một task đang ở nền

Giả sử task ứng dụng T1 có `[Home, List, Detail]`. Nếu một Intent mở Activity root `Home` được cấu hình `singleTask` và hệ thống chọn instance root hiện có, các Activity phía trên có thể bị kết thúc, làm task trở về `[Home]`. Trong khi đó, nếu target nằm trong task khác, cả task có thể được đưa ra trước. Người dùng đang ở màn soạn ghi chú có thể mất vị trí điều hướng. Đó là lý do cần kiểm tra các trường hợp vào app từ launcher, Recents, notification và liên kết ngoài thay vì đổi launch mode theo cảm tính.

## 3. Intent flags: thay đổi riêng cho một lần khởi chạy

Manifest đặt một **chính sách cho Activity**, còn flag đặt ở **Intent của lần mở cụ thể**. Đây là lựa chọn linh hoạt hơn khi chỉ một nút/luồng cần dọn stack.

| Flag | Ý nghĩa chính | Cần nhớ |
| --- | --- | --- |
| `Intent.FLAG_ACTIVITY_SINGLE_TOP` | Nếu Activity đích đang ở đỉnh, dùng lại instance và gọi `onNewIntent()`. | Không tìm Activity đang ở giữa stack. |
| `Intent.FLAG_ACTIVITY_CLEAR_TOP` | Nếu đã có Activity đích trong task đang xét, loại bỏ những Activity phía trên. | Với Activity đích `standard`, **một mình `CLEAR_TOP` có thể hủy rồi tạo lại chính Activity đích**. |
| `Intent.FLAG_ACTIVITY_NEW_TASK` | Khởi chạy/liên kết với task thích hợp, hoặc đưa task có sẵn ra trước. | **Không bảo đảm luôn tạo task mới**; Android có thể tái sử dụng task phù hợp. |
| `Intent.FLAG_ACTIVITY_CLEAR_TASK` | Xóa các Activity trong task đích trước khi mở Activity mới. | **Phải đi cùng `NEW_TASK`**; dùng rất có chủ đích. |
| `Intent.FLAG_ACTIVITY_REORDER_TO_FRONT` | Đưa instance đang tồn tại trong lịch sử task ra đỉnh thay vì tạo mới. | Không xóa những Activity phía trên; bị bỏ qua khi kết hợp `CLEAR_TOP`. |
| `Intent.FLAG_ACTIVITY_NEW_DOCUMENT` | Cho phép biểu diễn một “tài liệu” bằng task/document trong Recents theo quy tắc Android. | Dùng cho mô hình nhiều tài liệu, không phải nút “Back về trang chủ”. |
| `Intent.FLAG_ACTIVITY_MULTIPLE_TASK` | Yêu cầu không tái sử dụng task theo quy tắc thông thường khi kết hợp flag phù hợp. | Có thể tạo nhiều task giống nhau; hiếm khi cần và dễ làm Recents rối. |

Một số flag khác tồn tại trong SDK, nhưng những flag trên đủ cho phần lớn câu hỏi về tạo mới/tái sử dụng Activity. Không thêm `NEW_TASK` cho mọi Intent nội bộ: điều này có thể vô tình chuyển người dùng sang một task khác.

### Ưu tiên và tương tác giữa manifest và flag

Nếu manifest và Intent cùng quy định hành vi, **yêu cầu của Intent cho lần mở đó có thể ghi đè chính sách manifest**. Tuy nhiên không phải mọi launch mode có flag tương đương. `CLEAR_TOP` là một thao tác dọn lịch sử, không phải một `android:launchMode` có tên tương ứng.

Trong Kotlin:

```kotlin
val intent = Intent(this, NotesListActivity::class.java).apply {
    addFlags(
        Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    )
}
startActivity(intent)
```

Thực hành tốt: mỗi khi thêm flag, viết rõ **stack trước → stack mong muốn sau**, sau đó kiểm tra trên thiết bị bằng Logcat. Nếu không thể nêu được người dùng nhìn thấy gì khi bấm Back sau đó, chưa nên áp dụng flag.

## 4. CLEAR_TOP và SINGLE_TOP: khác biệt dễ mắc nhất

Giả sử stack ban đầu là:

```text
[A, B, C, D]    (A ở đáy, D trên cùng)
```

Từ D, app mở lại class B với các cấu hình khác nhau:

| Cách mở B | Stack sau (đáy → đỉnh) | B cũ còn sống? | Callback B |
| --- | --- | --- | --- |
| `standard`, không flag | `[A, B, C, D, B']` | Có, nhưng ở dưới | `B'.onCreate()` |
| Chỉ `SINGLE_TOP` | `[A, B, C, D, B']` | Có, nhưng không ở đỉnh | `B'.onCreate()` |
| Chỉ `CLEAR_TOP`, B có mode `standard` | `[A, B']` | **Không** | `B'` mới nhận `onCreate()` |
| `CLEAR_TOP \| SINGLE_TOP` | `[A, B]` | **Có**, tái sử dụng | `B.onNewIntent()` |
| `CLEAR_TOP`, B được khai báo `singleTop` | `[A, B]` | **Có**, tái sử dụng | `B.onNewIntent()` |
| `REORDER_TO_FRONT` | `[A, C, D, B]` | **Có**, di chuyển | Tái sử dụng instance; hành vi nhận Intent theo quy tắc hệ thống |

Dấu `B'` có nghĩa một instance mới của class B.

**Bẫy trọng tâm:** Tài liệu Intent mô tả `CLEAR_TOP` là cách quay lại Activity có sẵn, nhưng với `standard`, nó **kết thúc cả instance B cũ và tạo B mới** nếu không có `SINGLE_TOP`. Nếu B giữ trạng thái tạm chưa lưu trong member variable, trạng thái đó có thể biến mất. Nếu cần **giữ nguyên B** và nhận Intent mới, kết hợp `CLEAR_TOP | SINGLE_TOP`.

`REORDER_TO_FRONT` khác `CLEAR_TOP`: nó chỉ đưa B lên trên, không loại C/D. Khi Back từ B, người dùng có thể về D rồi C; do vậy nó hiếm khi đúng nếu mục tiêu là “quay lại màn trước trong hệ phân cấp”. Nếu ghép `REORDER_TO_FRONT` với `CLEAR_TOP`, phần reorder bị bỏ qua.

### Trường hợp đích không tồn tại trong task

`CLEAR_TOP` **không thể tìm một instance chưa từng có** trong stack đang xét. Nếu trước đó `[A, C, D]` không có B, Intent tới B tạo instance phù hợp với các quy tắc còn lại. **Không được giả định** `CLEAR_TOP` luôn đưa người dùng về B có sẵn.

### CLEAR_TASK không giống CLEAR_TOP

- `CLEAR_TOP`: nhắm một Activity **đã tồn tại** và loại các Activity phía trên nó; thường giữ phần dưới.
- `CLEAR_TASK | NEW_TASK`: làm sạch **toàn bộ task được chọn** rồi mở Activity mới làm root. Thường dùng khi kết thúc phiên đăng nhập hoặc reset luồng nghiệp vụ một cách có chủ đích.

Ví dụ sau khi đăng xuất, app quyết định **không cho Back trở về màn ghi chú cũ**:

```kotlin
val intent = Intent(this, SignInActivity::class.java).apply {
    flags = Intent.FLAG_ACTIVITY_NEW_TASK or
        Intent.FLAG_ACTIVITY_CLEAR_TASK
}
startActivity(intent)
```

Đây là mẫu minh họa trong app có `SignInActivity` phù hợp. Xóa stack **không thay thế việc vô hiệu hóa session/token và bảo vệ API/dữ liệu**; phải hoàn tất yêu cầu bảo mật theo chính sách của ứng dụng. Nếu app dùng một Activity với Navigation Compose, còn cần **reset navigation graph/back stack bên trong Activity** cho luồng đăng xuất, thay vì coi flag Intent là công cụ xóa các destination.

## 5. Ví dụ Kotlin/Compose hoàn chỉnh với ba Activity

Ví dụ dưới đây dùng ba class để **thấy rõ Activity back stack**, không phải khuyến nghị phải chia mọi màn Compose thành Activity. Ở một ứng dụng Compose dùng `NavHost` trong một Activity, cách điều hướng thích hợp sẽ được trình bày ở mục 9.

Giả sử project được tạo bằng mẫu **Empty Activity + Jetpack Compose**, đã có các dependency `activity-compose`, Compose Foundation và Material 3 tương thích. Tạo một file Kotlin chứa `HomeActivity`, `NotesListActivity`, `NoteDetailActivity` và khai báo cả ba trong manifest.

### 5.1. Manifest giữ launch mode mặc định

Ví dụ `app/src/main/AndroidManifest.xml` (đưa ba thẻ Activity vào `<application>` hiện có nếu project đã có cấu hình khác):

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:allowBackup="true"
        android:label="Back Stack Demo"
        android:supportsRtl="true">

        <activity
            android:name=".NoteDetailActivity"
            android:exported="false"
            android:launchMode="standard" />

        <activity
            android:name=".NotesListActivity"
            android:exported="false"
            android:launchMode="standard" />

        <activity
            android:name=".HomeActivity"
            android:exported="true"
            android:launchMode="standard">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
```

Nếu project có icon, theme, backup policy hoặc cấu hình Application riêng, **giữ lại các thuộc tính phù hợp** chứ không xóa khi chép ví dụ. `android:exported="true"` cho Activity có LAUNCHER filter là bắt buộc khai báo rõ khi target Android 12+; hai Activity nội bộ trong ví dụ không nhận Intent ngoài nên dùng `exported="false"`.

Tất cả Activity vẫn là `standard` để minh họa việc dùng flag **theo từng lần mở**; không cần đổi tất cả thành `singleTask` hoặc `singleTop`.

### 5.2. Mã Kotlin của ba Activity

Đặt đoạn dưới trong một file, ví dụ `BackStackDemoActivities.kt`, thay tên package `com.example.backstackdemo` theo project. Code chỉ hiển thị ID ghi chú giả để tập trung vào Activity stack; ứng dụng thật nên dùng ID để tải nội dung từ ViewModel/repository/Room.

```kotlin
package com.example.backstackdemo

import android.app.Activity
import android.content.Intent
import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

private const val EXTRA_NOTE_ID = "extra_note_id"
private const val EXTRA_LIST_FILTER = "extra_list_filter"

private fun report(activity: Activity, event: String) {
    Log.d(
        "BackStackDemo",
        "${activity.javaClass.simpleName} $event; " +
            "instance=${System.identityHashCode(activity)}, " +
            "taskId=${activity.taskId}, " +
            "isTaskRoot=${activity.isTaskRoot}"
    )
}

class HomeActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        report(this, "onCreate")

        setContent {
            MaterialTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(24.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text("Trang chủ")
                    Button(
                        onClick = {
                            startActivity(
                                Intent(
                                    this@HomeActivity,
                                    NotesListActivity::class.java
                                )
                            )
                        }
                    ) {
                        Text("Mở danh sách")
                    }
                }
            }
        }
    }

    override fun onDestroy() {
        report(this, "onDestroy")
        super.onDestroy()
    }
}

class NotesListActivity : ComponentActivity() {
    private var currentFilter by mutableStateOf("ALL")

    private fun acceptIntent(value: Intent) {
        currentFilter = value.getStringExtra(EXTRA_LIST_FILTER) ?: "ALL"
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        acceptIntent(intent)
        report(this, "onCreate")

        setContent {
            MaterialTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(24.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text("Danh sách ghi chú")
                    Text("Bộ lọc nhận từ Intent: $currentFilter")

                    Button(
                        onClick = {
                            startActivity(
                                Intent(
                                    this@NotesListActivity,
                                    NoteDetailActivity::class.java
                                ).putExtra(EXTRA_NOTE_ID, 102L)
                            )
                        }
                    ) {
                        Text("Mở ghi chú 102")
                    }

                    Button(onClick = { finish() }) {
                        Text("Đóng danh sách (finish)")
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptIntent(intent)
        report(this, "onNewIntent")
    }

    override fun onDestroy() {
        report(this, "onDestroy")
        super.onDestroy()
    }
}

class NoteDetailActivity : ComponentActivity() {
    private var shownNoteId by mutableLongStateOf(-1L)

    private fun acceptIntent(value: Intent) {
        shownNoteId = value.getLongExtra(EXTRA_NOTE_ID, -1L)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        acceptIntent(intent)
        report(this, "onCreate")

        setContent {
            MaterialTheme {
                Column(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(24.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text("Chi tiết ghi chú")
                    Text("ID hiện tại: $shownNoteId")

                    Button(
                        onClick = {
                            val nextId =
                                if (shownNoteId == 102L) 103L else 102L

                            startActivity(
                                Intent(
                                    this@NoteDetailActivity,
                                    NoteDetailActivity::class.java
                                )
                                    .putExtra(EXTRA_NOTE_ID, nextId)
                                    .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
                            )
                        }
                    ) {
                        Text("Mở ID còn lại bằng SINGLE_TOP")
                    }

                    Button(
                        onClick = {
                            val backToList = Intent(
                                this@NoteDetailActivity,
                                NotesListActivity::class.java
                            ).apply {
                                putExtra(EXTRA_LIST_FILTER, "PINNED")
                                addFlags(
                                    Intent.FLAG_ACTIVITY_CLEAR_TOP or
                                        Intent.FLAG_ACTIVITY_SINGLE_TOP
                                )
                            }
                            startActivity(backToList)
                        }
                    ) {
                        Text("Tìm danh sách cũ bằng CLEAR_TOP")
                    }

                    Button(onClick = { finish() }) {
                        Text("Đóng chi tiết (finish)")
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptIntent(intent)
        report(this, "onNewIntent")
    }

    override fun onDestroy() {
        report(this, "onDestroy")
        super.onDestroy()
    }
}
```

Trong code mẫu:

- `HomeActivity` khởi chạy List bình thường, List khởi chạy Detail bình thường, tạo `[Home, List, Detail]`.
- Nút **“Mở ID còn lại bằng SINGLE_TOP”** trong Detail gửi Intent mới tới **chính class Activity đang ở đỉnh**. Instance Detail cũ nhận `onNewIntent()` và ID hiển thị đổi từ 102 sang 103 (hoặc ngược lại), **không** tạo thêm Detail trên stack.
- Nút **“Tìm danh sách cũ bằng CLEAR_TOP”** tìm List đang ở dưới trong cùng task, loại Detail rồi dùng lại instance List vì đã kết hợp `SINGLE_TOP`. Trường `currentFilter` đổi thành `PINNED` nhờ `onNewIntent()`.
- Nút **“Đóng chi tiết (finish)”** chỉ kết thúc Detail hiện tại, giống ý nghĩa trở về màn bên dưới khi đúng stack và không cần truyền thêm Intent.
- Hàm `report` ghi class, callback, danh tính instance và `taskId` để so sánh qua Logcat. `System.identityHashCode` chỉ là công cụ chẩn đoán instance trong một lần chạy, **không phải ID bền vững cho Activity**.

### 5.3. Vì sao phải cập nhật UI trong onNewIntent?

Khi Activity được tái sử dụng, Android có thể gọi `onNewIntent()` **mà không tạo instance mới**, nên `onCreate()` không chạy lại cho Intent đó. Nếu code chỉ đọc extras trong `onCreate()`, giao diện có thể hiển thị **ID ghi chú cũ** dù Intent mới mang ID khác.

Mẫu tối thiểu:

```kotlin
override fun onNewIntent(intent: Intent) {
    super.onNewIntent(intent)
    setIntent(intent)                  // Activity.intent trỏ tới Intent mới.
    shownNoteId = intent.getLongExtra(EXTRA_NOTE_ID, -1L)
}
```

`shownNoteId` trong ví dụ là một `mutableLongStateOf` được Compose quan sát, nên việc gán lại làm nội dung hiển thị cập nhật. `setIntent(intent)` giúp lần truy cập `activity.intent` sau đó phản ánh Intent mới nhất trong instance hiện tại.

Nếu Activity chứa ViewModel quản lý màn chi tiết bằng `StateFlow` và Room, **không chỉ gọi `setIntent` rồi hy vọng ViewModel tự đổi ID**. Cần chuyển ID mới vào ViewModel theo một phương thức rõ ràng, và khi ID thay đổi, chuyển truy vấn bằng `flatMapLatest` hoặc cấu trúc tương đương để tránh kết quả cũ ghi đè kết quả mới. Với Navigation Compose, quản lý ID theo destination/back stack entry lại là một vấn đề khác.

### 5.4. Vòng đời và trạng thái bị mất

Trong trường hợp List dùng `standard` + chỉ `CLEAR_TOP`, instance List cũ bị kết thúc và List mới được tạo; state chỉ nằm trong thuộc tính đối tượng mất. Khi dùng `CLEAR_TOP | SINGLE_TOP`, instance List được giữ nên state hiện có có thể tiếp tục, nhưng **không có nghĩa** dữ liệu đã được lưu bền vững hoặc được phục hồi sau system process death.

Các giá trị nhỏ như ID ghi chú/bộ lọc cần phục hồi qua hệ thống tái tạo có thể được quản lý bằng `SavedStateHandle` trong ViewModel đúng owner hoặc `rememberSaveable` cho UI state phù hợp. Dữ liệu ghi chú cần Room/repository, không nên nhét nguyên note vào Intent/saved state.

## 6. Chọn giải pháp từ yêu cầu người dùng

Trước khi dùng flag, hãy trả lời hai câu: **“Sau thao tác, người dùng đứng ở đâu?”** và **“Nếu bấm Back ngay, họ cần quay về đâu?”**

| Yêu cầu | Giải pháp thường phù hợp | Lý do |
| --- | --- | --- |
| Từ List mở Detail rồi Back về List | `startActivity` bình thường; để Back mặc định hoặc `finish()` khi người dùng đóng Detail. | Giữ lịch sử tự nhiên, không cần flag đặc biệt. |
| Mở lại chính Activity **đang trên cùng** với dữ liệu mới | `FLAG_ACTIVITY_SINGLE_TOP` hoặc manifest `singleTop` nếu yêu cầu áp dụng rộng. | Tái sử dụng instance đỉnh, nhận `onNewIntent`. |
| Từ Detail mở lại List **đã nằm trong stack** và xóa các màn ở trên | `CLEAR_TOP | SINGLE_TOP` nếu muốn tái sử dụng instance List `standard`. | Stack về đúng List, không quay lại Detail bị đóng. |
| Mở List mới, cho phép Back quay lại Detail trước đó | `standard`, không `CLEAR_TOP`. | Lưu lịch sử theo đúng mong muốn, dù có thể có List hai lần. |
| Di chuyển Activity cũ tới trên cùng **mà giữ các Activity khác** | `REORDER_TO_FRONT` nếu chính xác cần lịch sử này. | Back từ Activity được đưa lên có thể về Activity đứng dưới trước đó. |
| Đổi hẳn luồng sau khi đăng xuất | Reset trạng thái đăng nhập; khi dùng nhiều Activity/task, có thể `NEW_TASK | CLEAR_TASK` với Activity đăng nhập. | Back không quay lại màn riêng tư cũ trong task đã dọn. |
| Mở từ `Application` context không có Activity | Cân nhắc `NEW_TASK` và quy tắc Android cho context/Task. | Không có Activity hiện tại để dùng làm điểm thêm stack thông thường. |
| Ứng dụng nhiều màn Compose nhưng chỉ một Activity | `NavController.navigate`, `popBackStack`, `popUpTo`, `launchSingleTop`. | Đây là **navigation stack bên trong Activity**, không cần tạo Activity mới. |

Nếu chỉ cần **trở về đúng màn đã mở ra màn hiện tại**, giải pháp thường đơn giản nhất là **Back/finish hoặc popBackStack**, không phải chuỗi flag phức tạp.

## 7. Back, Up và predictive Back: hành vi người dùng nhìn thấy

**System Back** (phím Back hoặc cử chỉ vuốt cạnh) thể hiện **lịch sử người dùng thực sự đã đi qua**, không nhất thiết phản ánh cây màn hình lý tưởng do app thiết kế. Nếu họ được đưa từ ứng dụng khác sang màn chi tiết, Back có thể trả về ứng dụng trước đó.

**Up** (mũi tên trên thanh công cụ) thường biểu diễn **đi lên trong cấu trúc phân cấp** của ứng dụng. Trong một luồng đơn giản `Home → List → Detail`, Back và Up từ Detail có thể cùng về List. Nhưng nếu Detail được mở trực tiếp từ notification/deep link, **Back** có thể trở về nguồn mở, còn **Up** có thể cần mở List theo cây cha của app.

| Tình huống | Back mong đợi | Up mong đợi |
| --- | --- | --- |
| App mở `Home → List → Detail` | Về List đã mở trước đó. | Về List là màn cha của Detail. |
| Detail mở trực tiếp từ một notification | Tùy back stack do PendingIntent tạo; có thể cần back stack cha. | Thường đưa về List là màn cha hợp lý. |
| Một app khác mở màn Detail theo deep link | Có thể trả về app gọi sau khi đóng Detail. | Đi về ngữ cảnh bên trong app nếu thiết kế yêu cầu. |
| Đang ở màn gốc của app | Android xử lý Back theo hành vi root/task tương ứng. | Thường không có nút Up. |

**Tránh:** gắn mọi system Back với `startActivity(Intent(this, HomeActivity::class.java))`. Cách này tạo thêm Home hoặc dọn stack trái mong đợi; còn có thể vô tình làm mất khả năng quay lại ứng dụng đã mở app của bạn.

### Predictive Back

Trên các phiên bản Android hiện đại, cử chỉ Back có thể hiển thị **bản xem trước chuyển tiếp** (predictive back) trước khi người dùng hoàn tất vuốt. Đây là một lý do nữa để ưu tiên AndroidX Navigation và hệ thống thay vì override Back theo cách cũ.

Nếu cần xử lý Back riêng cho UI, ví dụ form chưa lưu cần xác nhận, có thể dùng `BackHandler` trong Compose hoặc `OnBackPressedDispatcher` trong Activity. Cần xác định callback được kích hoạt theo **UI state**, tránh đăng ký callback chặn Back vô điều kiện và làm mất hoạt ảnh/điều hướng mặc định.

Ví dụ Compose chỉ chặn Back **khi có thay đổi chưa lưu**:

```kotlin
@Composable
fun EditNoteScreen(
    hasUnsavedChanges: Boolean,
    onAskDiscard: () -> Unit
) {
    BackHandler(
        enabled = hasUnsavedChanges,
        onBack = onAskDiscard
    )

    // Nội dung UI chỉnh sửa ghi chú...
}
```

Mã này là khung minh họa, cần import `androidx.activity.compose.BackHandler` và `androidx.compose.runtime.Composable`. Khi `hasUnsavedChanges == false`, callback bị vô hiệu hóa và Back được xử lý bởi Navigation/hệ thống theo thông thường. Khi người dùng đồng ý bỏ thay đổi, code điều phối có thể thực hiện `navController.popBackStack()` hoặc đóng Activity phù hợp. Đừng đặt xử lý nghiệp vụ nặng hay ghi log phân tích bằng cách chặn mọi gesture Back.

Từ **Android 15** trở lên, các hoạt ảnh predictive back hệ thống được triển khai với những yêu cầu opt-in/phiên bản và hỗ trợ thư viện phù hợp. Với một ứng dụng phát hành thực tế, hãy kiểm thử cả điều hướng bằng phím và gesture, ứng dụng dùng dark theme, trạng thái dialog/keyboard và tình huống chuyển giữa task.

## 8. Mở Activity từ notification hoặc deep link

Một thông báo “Có ghi chú cần xem” có thể đưa người dùng trực tiếp đến `NoteDetailActivity`. Nếu tạo `PendingIntent` chỉ mở Detail mà không xây lịch sử cha theo mong muốn, người dùng bấm Back có thể thoát khỏi app ngay, trong khi họ kỳ vọng đi tới danh sách ghi chú.

Với **một Activity thuộc luồng điều hướng bình thường** (regular activity), Android khuyến nghị tạo một **back stack cha hợp lý** bằng `TaskStackBuilder`. Ví dụ phân cấp `Home → List → Detail`:

### 8.1. Khai báo quan hệ cha

Bổ sung `android:parentActivityName` vào các thẻ Activity tương ứng trong manifest (ví dụ này thay đổi hai thẻ từ đoạn manifest ở mục 5):

```xml
<activity
    android:name=".NotesListActivity"
    android:exported="false"
    android:parentActivityName=".HomeActivity" />

<activity
    android:name=".NoteDetailActivity"
    android:exported="false"
    android:parentActivityName=".NotesListActivity" />
```

Trong project có yêu cầu tương thích hoặc cấu hình Up navigation đặc biệt, có thể cần các metadata liên quan theo tài liệu AndroidX; luôn kiểm tra cây cha bạn đã khai báo, không tự suy dựa vào tên class.

### 8.2. Tạo PendingIntent với parent stack

Ví dụ Kotlin trong đoạn mã tạo thông báo, giả sử `context` và notification ID phù hợp đã được cung cấp:

```kotlin
import android.app.PendingIntent
import android.content.Intent
import androidx.core.app.TaskStackBuilder

val detailIntent = Intent(
    context,
    NoteDetailActivity::class.java
).putExtra("extra_note_id", 102L)

val pendingIntent = TaskStackBuilder.create(context)
    .addNextIntentWithParentStack(detailIntent)
    .getPendingIntent(
        102,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
```

`TaskStackBuilder` thêm các Activity cha dựa trên `parentActivityName` để người dùng có đường quay lại phù hợp khi mở Activity thông thường từ notification. Phần này **chưa tạo Notification hoàn chỉnh**: cần xây notification channel cho phiên bản Android phù hợp, cấu hình icon, quyền thông báo khi áp dụng và truyền `pendingIntent` tới builder. AndroidX Core hỗ trợ `TaskStackBuilder`.

Nếu một Activity được thiết kế là **special activity** độc lập (ví dụ trang kết quả ngắn không phải một bước trong phân cấp app), có thể không cần lịch sử cha; tài liệu Android mô tả cách cấu hình task affinity/exclude from Recents và PendingIntent riêng. **Đừng dùng cùng một chiến lược back stack cho cả regular và special activity** mà không xét nhu cầu người dùng.

### 8.3. Deep link và bảo mật

Khi mở từ nguồn ngoài bằng deep link, activity được khai báo `exported`/intent filter phù hợp có thể nhận dữ liệu không đáng tin cậy. Vì vậy:

- Kiểm tra `noteId`, kiểu dữ liệu và quyền truy cập trước khi đọc Room/API chứa dữ liệu nhạy cảm.
- Không truyền khóa bí mật/token đăng nhập vào extras chỉ để phục hồi màn hình.
- Không kết luận launch mode giúp bảo vệ màn chi tiết: `singleTop`/`CLEAR_TOP` **không phải cơ chế xác thực hoặc phân quyền**.
- Nếu đang mở Detail ID 102 và Intent mới mang ID 103, xử lý ở `onNewIntent()` và cập nhật UI/ViewModel theo ID mới, tránh vẫn hiển thị nội dung 102.

Một notification có thể mở lại task đã tồn tại hoặc xây stack mới tùy thiết kế PendingIntent. Kiểm thử **cả khi app đang chạy và khi app chưa có task**, không chỉ thử một trường hợp.

## 9. Đừng nhầm Activity back stack với Navigation Compose back stack

Nhiều ứng dụng Compose hiện đại sử dụng **một `MainActivity`** và `NavHost` để hiển thị nhiều destination. Trong mô hình này:

```text
Android Activity stack:
[MainActivity]  ← chỉ một Activity

NavController back stack *bên trong MainActivity*:
[notes] → [note/102] → [edit/102]
```

Khi đang ở `edit/102` và gọi `navController.popBackStack()`, destination Edit bị pop về Detail; **MainActivity không được tạo lại hoặc đóng**. Vì thế, dùng `FLAG_ACTIVITY_CLEAR_TOP` để “về danh sách” là sai tầng điều khiển.

### 9.1. Ví dụ Navigation Compose

Giả sử có `navController` đã tạo bằng `rememberNavController()` trong một hàm `@Composable`; hai destination minh họa sau dùng route chuỗi:

```kotlin
NavHost(
    navController = navController,
    startDestination = "notes"
) {
    composable("notes") {
        NotesScreen(
            onOpenNote = { id ->
                navController.navigate("note/$id")
            }
        )
    }

    composable("note/{noteId}") { entry ->
        val noteId = entry.arguments
            ?.getString("noteId")
            ?.toLongOrNull()

        NoteDetailScreen(
            noteId = noteId,
            onBack = { navController.popBackStack() }
        )
    }
}
```

Đây là khung minh họa, cần các composable `NotesScreen`, `NoteDetailScreen` và import từ `navigation-compose`. Trong ứng dụng thật, hãy ưu tiên **type-safe routes** khi dự án đã cấu hình Navigation/Kotlin Serialization và truyền dữ liệu nhỏ như ID thay vì nguyên đối tượng ghi chú.

`NavController` quản lý history **của destination**, không phải Android task stack. Back thông thường do `NavHost`/AndroidX xử lý; nên tránh gắn `BackHandler` tùy tiện trên mọi màn nếu không có yêu cầu UI cụ thể.

### 9.2. “Về danh sách mà không tạo bản sao” với Navigation

Khi `notes` là destination gốc hiện có trong graph, có thể:

```kotlin
navController.navigate("notes") {
    popUpTo("notes") {
        inclusive = false
    }
    launchSingleTop = true
}
```

Tác dụng trong stack `[notes, note/102, edit/102]`:

1. `popUpTo("notes")` loại destination trên `notes`, giữ lại `notes` vì `inclusive = false`.
2. `launchSingleTop = true` tránh đẩy thêm một bản sao `notes` lên đỉnh.
3. Kết quả `[notes]`; Back tiếp theo do graph và hệ thống quyết định.

Nếu chỉ muốn Back về màn ngay trước, `popBackStack()` thường là lựa chọn đơn giản hơn. Nếu muốn chuyển tab và giữ state của từng tab, các tùy chọn `saveState`/`restoreState` cần được thiết kế riêng, **không suy luận rằng `CLEAR_TOP` của Activity tương đương hoàn toàn với `popUpTo` của Navigation**.

### 9.3. Hai tầng state, hai tầng Back

| Thành phần | API điều khiển | Đối tượng bị tác động |
| --- | --- | --- |
| Activity stack | `startActivity()`, `finish()`, launch mode, Intent flags | Activity instance và task của Android. |
| Fragment back stack | `FragmentManager` hoặc Navigation | Fragment/destination trong Activity. |
| Navigation Compose back stack | `NavController.navigate()`, `popBackStack()`, `popUpTo()`, `launchSingleTop` | Destination, `NavBackStackEntry` và ViewModel scope theo owner. |
| UI overlay | Dialog, bottom sheet, `BackHandler` có điều kiện | Lớp UI đang mở, trước khi Back tiếp tục tới navigation. |

Nếu màn hình ghi chú dùng ViewModel với `SavedStateHandle`, phạm vi của ViewModel phải phù hợp **NavBackStackEntry** khi dùng Navigation, hoặc Activity owner khi dùng nhiều Activity theo thiết kế. Launch mode của Activity không tự giải quyết vấn đề giữ trạng thái Navigation destination hay tránh tạo lại Room database.

## 10. Theo dõi bằng Logcat và kiểm tra stack thực tế

Tuy sơ đồ stack dễ học, nên xác nhận trên emulator hoặc thiết bị thật. Mỗi Activity trong ví dụ mục 5 ghi các trường:

```text
BackStackDemo: HomeActivity onCreate; instance=..., taskId=..., isTaskRoot=true
BackStackDemo: NotesListActivity onCreate; instance=..., taskId=..., isTaskRoot=false
BackStackDemo: NoteDetailActivity onCreate; instance=..., taskId=..., isTaskRoot=false
```

Các số cụ thể sẽ khác theo thiết bị/lần chạy. **Không đặt giá trị giả cố định cho `taskId` hoặc identity hash trong bài** vì chúng là dữ liệu runtime.

### Những gì cần đối chiếu

- `onCreate()`: thường được gọi khi Android tạo một instance mới; không có nghĩa Activity sẽ luôn mới ở mọi lần mở.
- `onNewIntent()`: dấu hiệu Activity hiện có được giao Intent mới thay vì tạo instance khác.
- `onDestroy()`: quan sát vòng đời khi Activity bị kết thúc hoặc tái tạo. **Hệ thống không bảo đảm callback này được gọi khi process bị kill**, vì vậy không dùng sự vắng mặt của log để khẳng định instance còn sống.
- `System.identityHashCode(this)`: phân biệt đối tượng trong một process đang chạy, không phải ID có tính bền vững.
- `taskId` và `isTaskRoot`: giúp xác minh các Activity có cùng task và Activity nào đang là root theo hệ thống.

Có thể xem log với Logcat của Android Studio, lọc tag `BackStackDemo`. Trong môi trường có Android Debug Bridge:

```bash
adb logcat -s BackStackDemo:D *:S
```

Tùy shell, dấu `*` có thể cần được đặt trong dấu nháy để tránh mở rộng wildcard. Một cách khác là dùng ô lọc của Android Studio. Lệnh `adb shell dumpsys activity activities` có thể hỗ trợ chẩn đoán task/Activity, nhưng định dạng đầu ra của `dumpsys` thay đổi theo phiên bản Android; **không dựa vào một chuỗi text cố định** làm kiểm thử sản phẩm lâu dài.

### Bảng kiểm thử hành vi

| Bước thử | Stack/instance kỳ vọng | Dấu hiệu trong log |
| --- | --- | --- |
| Mở Home từ launcher, chọn List, mở Detail | `[Home, List, Detail]` cùng task. | Mỗi class có một `onCreate` cho lần mở bình thường. |
| Từ Detail chạm **Đóng chi tiết** | `[Home, List]`. | Detail kết thúc; List không cần `onCreate` mới. |
| Từ Detail chạm **Mở ID còn lại bằng SINGLE_TOP** | Vẫn `[Home, List, Detail]`. | Detail cũ `onNewIntent`; instance id không đổi; UI hiển thị ID mới. |
| Từ Detail chạm **Tìm danh sách cũ bằng CLEAR_TOP** | `[Home, List]`; filter `PINNED`. | Detail kết thúc; List cũ nhận `onNewIntent`; không tạo List mới. |
| Thay `CLEAR_TOP | SINGLE_TOP` bằng chỉ `CLEAR_TOP` khi List vẫn `standard` | `[Home, List']`. | List cũ bị kết thúc và List mới `onCreate`. |
| Bỏ flag, từ Detail `startActivity(List)` | `[Home, List, Detail, List']`. | List mới `onCreate`; Back từ List' quay lại Detail. |
| Bấm Home rồi chọn task từ Recents | Task được đưa ra trước theo trạng thái còn giữ. | Không mặc nhiên xuất hiện instance root mới. |
| Bấm Back ở root launcher Home trên Android 12+ | Task thường chuyển ra nền. | Không nên mặc định kỳ vọng Home bị finish. |
| Khởi chạy bằng notification khi task chưa có | Hành vi theo PendingIntent/TaskStackBuilder. | Kiểm tra Back/Up và stack cha đã cấu hình. |

**Kiểm tra hai đường quay lại:** (1) nhấn Back bằng cử chỉ hoặc phím; (2) nếu màn hình có nút Up trên app bar, nhấn Up. Sau mỗi thao tác, hãy ghi **màn hình đang hiển thị** và **màn hình hiện ra nếu nhấn Back thêm lần nữa**. Chỉ kiểm tra màn đích ngay sau launch có thể bỏ qua lỗi duplicate Activity ẩn ở dưới.

## 11. Những lỗi launch mode/Intent flag thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| “Về danh sách” rồi Back lại mở chi tiết | Từ Detail gọi `startActivity(List)`, tạo instance List mới. | Dùng Back/`finish()` nếu chỉ quay lại; hoặc `CLEAR_TOP | SINGLE_TOP` khi cần định vị List cũ. |
| `singleTop` vẫn tạo hai instance List | List cũ không ở đỉnh khi nhận Intent. | Đừng hiểu `singleTop` là singleton; chọn điều hướng/flag phù hợp. |
| `CLEAR_TOP` khiến List mất trạng thái | List `standard` bị kết thúc và tạo lại nếu không có `SINGLE_TOP`. | Kết hợp `CLEAR_TOP | SINGLE_TOP` khi cần giữ instance và xử lý `onNewIntent`. |
| `onNewIntent` có chạy nhưng dữ liệu cũ vẫn hiện | Activity chỉ đọc extras ở `onCreate` hoặc ViewModel không nhận ID mới. | `setIntent(intent)`, cập nhật observable state và làm mới truy vấn từ ID mới. |
| App mở ra task lạ khi nhấn notification | Dùng `NEW_TASK`/task affinity/PendingIntent chưa đúng yêu cầu. | Xác định regular/special activity; cấu hình parent stack, TaskStackBuilder và task affinity. |
| Back từ detail do notification mở thoát khỏi app ngay | Không có parent history cho regular activity. | Xây parent stack hợp lý hoặc thiết kế Up xử lý về màn cha. |
| Back từ Home luôn đóng/khởi động lại app | App can thiệp root Back hoặc test theo giả định Android cũ. | Kiểm tra default behavior Android 12+; ưu tiên hệ thống. |
| Dùng `NEW_TASK` cho mọi Activity | Có thể tái sử dụng/đưa task khác ra trước, phá lịch sử tự nhiên. | Chỉ dùng khi có yêu cầu task rõ ràng, không mặc định cho điều hướng nội bộ. |
| Dùng `CLEAR_TASK` mà thiếu `NEW_TASK` | Kết hợp flag không hợp lệ theo hợp đồng Intent. | Ghép `NEW_TASK | CLEAR_TASK` khi thật sự muốn reset task. |
| Logout dùng `CLEAR_TASK` nhưng vẫn có thể đọc dữ liệu riêng tư | Chỉ dọn UI stack, chưa xử lý authentication/cache/permission. | Vô hiệu hóa phiên, bảo vệ nguồn dữ liệu và reset cả navigation state cần thiết. |
| `REORDER_TO_FRONT` có Back bất ngờ | Đưa Activity cũ lên trên nhưng giữ Activity nằm phía dưới. | Chỉ dùng khi đúng lịch sử mong muốn; nếu cần loại stack phía trên thì dùng giải pháp khác. |
| Compose gọi `NavController.navigate("notes")` rồi có hai màn Notes | Không dùng `launchSingleTop`/`popUpTo` đúng tầng Navigation. | Quản lý Navigation destination stack, không sửa Activity launch mode. |
| Predictive Back không còn hoạt ảnh | Chặn Back toàn cục bằng callback dù không cần. | Đăng ký `BackHandler` có điều kiện, để NavHost/hệ thống xử lý lúc không có overlay. |
| Dùng `onDestroy` log để kết luận process chưa từng chết | Process death không đảm bảo `onDestroy`. | Kiểm tra tái tạo state và lifecycle thực, không suy luận từ thiếu log. |

## 12. Thực hành: chọn flag từ stack trước và hành vi Back mong muốn

**Dữ kiện:** Một ứng dụng ghi chú Android/Kotlin có ba Activity `Home` (A), `NotesList` (B) và `NoteDetail` (C). Mỗi class ban đầu dùng `launchMode="standard"` và có cùng task T1. Ứng dụng được mở từ launcher, người dùng đi lần lượt Home → List → Detail, nên stack là:

```text
T1: [A, B, C]    (đáy → đỉnh)
```

Giả sử nút mở lại List từ C gọi `startActivity()` tới B, không tự gọi `finish()` sau đó trừ khi được yêu cầu. Các trường hợp dưới đây là **các bài toán độc lập**: bắt đầu từ stack ban đầu `[A, B, C]` cho từng câu, không cộng dồn kết quả câu trước vào câu sau.

### Đề bài

1. C từ màn chi tiết chỉ muốn quay lại **B đã mở sẵn**, giữ nguyên trạng thái UI của B. Cách đơn giản nhất nếu **không** cần truyền Intent mới là gì? Khi nào dùng `CLEAR_TOP | SINGLE_TOP`?
2. Từ C gọi `startActivity(B)` **không flag**. Vẽ stack sau đó; khi bấm Back một lần từ B mới, màn nào xuất hiện?
3. Từ C gọi `startActivity(B)` chỉ với `FLAG_ACTIVITY_SINGLE_TOP`. B có được tái sử dụng không? Vì sao?
4. Từ C gọi `startActivity(B)` chỉ với `FLAG_ACTIVITY_CLEAR_TOP`, B có launch mode `standard`. Vẽ stack; B cũ có nhận `onNewIntent()` không?
5. Từ C gọi `startActivity(B)` với `CLEAR_TOP | SINGLE_TOP`. Vẽ stack, nêu callback vào B và dự đoán Back tiếp theo.
6. Giả sử `C` đang ở đỉnh, nhận một Intent mới mở **chính C** kèm `SINGLE_TOP` và `noteId=103` (trước đó C hiển thị 102). Có thêm instance C không? Cần làm gì để UI cập nhật?
7. Từ C dùng `REORDER_TO_FRONT` mở B. Vẽ thứ tự stack; vì sao Back từ B có thể gây ngạc nhiên?
8. Sau logout, yêu cầu Back **không thể quay về những Activity chứa ghi chú cũ** trong task đang sử dụng. Có thể dùng cặp flag nào khi mở Activity đăng nhập? Còn việc bảo vệ dữ liệu cần làm gì?
9. Nếu cả Home/List/Detail chỉ là **Compose destinations trong cùng một MainActivity**, phải thay thế các Intent flag ở câu 5 bằng API Navigation nào?
10. Màn Detail mở từ notification khi app chưa có task: nêu sự khác biệt giữa regular activity cần lịch sử cha và special activity không cần lịch sử cha; chọn cách tạo PendingIntent phù hợp.
11. Trên Android 12+, nhấn Back tại root launcher Activity có nhất thiết hủy Activity đó không? Tại sao phải kiểm tra riêng trường hợp này?

### Tự đối chiếu

**1. Quay lại B cũ:** chỉ cần Back mặc định hoặc `finish()` tại C khi mục tiêu chỉ là trở về màn ngay trước. Nếu còn các Activity trung gian và cần đưa B có sẵn lên trên **đồng thời truyền Intent mới**, `CLEAR_TOP | SINGLE_TOP` là lựa chọn phù hợp cho B `standard`.

**2. Không flag:** `[A, B, C, B']`; Back từ B' trở về C. Đây là lỗi thường gặp nếu nút có nhãn “Quay lại danh sách”.

**3. Chỉ SINGLE_TOP:** vẫn `[A, B, C, B']` vì B cũ không ở đỉnh. `singleTop` chỉ tái sử dụng instance đích khi nó **đang là Activity trên cùng**.

**4. Chỉ CLEAR_TOP:** `[A, B']`. C và B cũ bị kết thúc; B mới nhận `onCreate()`, không phải B cũ nhận `onNewIntent()`.

**5. CLEAR_TOP | SINGLE_TOP:** `[A, B]` với **B cũ được tái sử dụng** và nhận `onNewIntent()`. Back từ B về A (với hành vi default của stack).

**6. Mở lại C ở đỉnh:** không có thêm instance; C hiện tại nhận `onNewIntent()`. Code cần đọc `noteId=103`, cập nhật state/`ViewModel` và tải nội dung ghi chú 103 qua repository. Không chỉ gọi `setIntent` rồi giữ màn hình 102.

**7. REORDER_TO_FRONT:** `[A, C, B]`; C vẫn còn ngay dưới B, nên Back từ B có thể quay về C. Đây **không** phải lệnh xóa các màn ở trên B.

**8. Logout:** nếu thiết kế đa Activity/task phù hợp, có thể mở Login bằng `NEW_TASK | CLEAR_TASK`. Nhưng phải **vô hiệu hóa session**, kiểm tra quyền truy cập và dữ liệu cache/đồng bộ; xóa stack đơn thuần không đảm bảo bảo mật. Với single-Activity Navigation còn phải dọn navigation graph.

**9. Navigation Compose:** dùng `navController.navigate("notes") { popUpTo("notes") { inclusive = false }; launchSingleTop = true }` khi mục tiêu là trở về destination Notes đã có trong graph mà không tạo duplicate; đơn giản hơn là `popBackStack()` nếu chỉ về destination trước.

**10. Notification:** regular Detail nên có `parentActivityName` phù hợp, dùng `TaskStackBuilder.addNextIntentWithParentStack` để tạo lịch sử cha trong PendingIntent. Special activity có thể dùng PendingIntent trực tiếp và task options theo tài liệu, không cần giả lập toàn bộ luồng app.

**11. Back tại root trên Android 12+:** hệ thống mặc định **đưa task ra nền thay vì finish** root launcher Activity. Không giả định Back luôn đóng app; cần xét phiên bản Android và logic custom Back nếu có.

## Ghi nhớ

**Muốn chọn đúng launch mode/Intent flag, phải xuất phát từ lịch sử quay lại mà người dùng mong đợi.** `standard` là mặc định tốt cho đa số Activity. `singleTop` chỉ tái sử dụng Activity khi nó ở đỉnh. `CLEAR_TOP` dọn các Activity phía trên đích, nhưng với đích `standard` có thể tạo lại đích; ghép `CLEAR_TOP | SINGLE_TOP` nếu muốn giữ instance cũ và nhận `onNewIntent()`. `NEW_TASK` điều khiển task, không luôn tạo task mới; `CLEAR_TASK` cần đi cùng `NEW_TASK` và chỉ dùng khi thật sự muốn reset. `REORDER_TO_FRONT` di chuyển Activity lên trên nhưng giữ các Activity khác.

Cuối cùng, **Activity task stack khác Navigation Compose back stack**. Với một Activity chứa nhiều màn Compose, hãy dùng `NavController` cho các destination và để hệ thống/AndroidX xử lý Back theo khả năng predictive back. Kiểm chứng từng quyết định bằng stack trước/sau, Logcat `onCreate/onNewIntent` và hành vi khi người dùng nhấn Back thêm lần nữa.

### Tài liệu tham khảo chính thức

- [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack): cấu trúc task, Back, năm launch mode và các flag cơ bản.
- [Android Developers — Intent reference](https://developer.android.com/reference/android/content/Intent): `FLAG_ACTIVITY_CLEAR_TOP`, `SINGLE_TOP`, `NEW_TASK`, `CLEAR_TASK`, `REORDER_TO_FRONT`.
- [Android Developers — Activity manifest element](https://developer.android.com/guide/topics/manifest/activity-element): khai báo `android:launchMode`, `taskAffinity` và `parentActivityName`.
- [Android Developers — Start an Activity from a Notification](https://developer.android.com/develop/ui/views/notifications/navigation): regular/special Activity, `TaskStackBuilder` và PendingIntent.
- [Android Developers — Predictive back gesture](https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture): callback Back và cách kiểm thử predictive back.
- [Android Developers — Provide custom back navigation](https://developer.android.com/guide/navigation/custom-back): `OnBackPressedDispatcher` và `BackHandler`.
- [Android Developers — Navigation and the back stack](https://developer.android.com/guide/navigation/backstack): `NavController`, `popBackStack`, `popUpTo`, `launchSingleTop` và quản lý destination.
