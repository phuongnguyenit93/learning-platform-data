# Kiểm tra nhiều cửa sổ và nhiều phiên Activity cùng tồn tại

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, một người dùng có thể mở ứng dụng trong chế độ chia đôi màn hình, chuyển giữa các task trong màn hình gần đây (*Recents*), hoặc mở thêm một cửa sổ tài liệu khi thiết bị hỗ trợ. Khi đó, **hai phiên Activity của cùng một ứng dụng có thể cùng tồn tại**, đôi khi cùng hiển thị hoặc cùng thao tác trên **một ghi chú**. Mỗi phiên có vòng đời và trạng thái giao diện riêng, nhưng chúng có thể cùng dùng một cơ sở dữ liệu **Room**, repository và các công việc **WorkManager**.

Nếu chỉ thử một cửa sổ, lập trình viên có thể bỏ sót lỗi: bản nháp đang nhập ở cửa sổ A xuất hiện trong B, một Activity bị dừng làm Activity còn lại mất dữ liệu, hai cửa sổ cùng ghi một bản ghi khiến thay đổi cuối ghi đè thay đổi trước, hoặc nút Back đưa về sai task. Bài thuộc chương **Activity và task stack** này tập trung vào **cách tạo, quan sát và kiểm thử** những tình huống đó, không giả định “một ứng dụng chỉ có một Activity đang sống”.

## 1. Mục tiêu học tập và môi trường

Sau bài học, bạn có thể:

1. Phân biệt **cửa sổ**, **task**, **Activity instance**, **Navigation Compose back stack** và **process**; nhận ra chúng không phải cùng một khái niệm.
2. Mô tả các khác biệt vòng đời khi chạy **multi-window**, đặc biệt việc `onResume()` không luôn đồng nghĩa Activity là cửa sổ duy nhất đang tương tác.
3. Tạo có chủ đích một phiên Activity mới, thử chế độ chia đôi màn hình hoặc nhiều cửa sổ theo khả năng thiết bị, mà không nhầm việc gọi `startActivity()` với bảo đảm mở cửa sổ riêng.
4. Phân chia **trạng thái cục bộ từng cửa sổ** và **dữ liệu dùng chung**, dùng ViewModel/Compose/Room đúng phạm vi.
5. Kiểm tra hai Activity chỉnh sửa cùng một ghi chú bằng **version check** để tránh mất cập nhật (*lost update*).
6. Xây dựng ma trận thử nghiệm về lifecycle, Back, thay đổi kích thước, process death, nhiều tài khoản và công việc nền.

Để thực hành, cần dự án Android Kotlin/Jetpack Compose với Activity/AndroidX Lifecycle, và thiết bị hoặc emulator cho phép nhiều cửa sổ. Ví dụ minh họa cách lưu ghi chú bằng Room, quan sát state bằng `StateFlow` và xử lý đồng bộ qua WorkManager khi cần. **Khả năng mở hai cửa sổ đồng thời phụ thuộc phiên bản Android, loại màn hình, launcher và chính sách của thiết bị**, nên thử ít nhất một emulator/thiết bị thực tế đáp ứng điều kiện.

## 2. Năm khái niệm dễ bị nhầm lẫn

| Khái niệm | Bản chất | Ví dụ trong ứng dụng ghi chú |
| --- | --- | --- |
| **Window (cửa sổ)** | Vùng hiển thị và nhận tương tác do hệ thống cửa sổ quản lý. | Hai vùng ứng dụng cạnh nhau khi chia đôi màn hình. |
| **Task** | Chuỗi các Activity được quản lý như một đơn vị điều hướng và có thể xuất hiện trong Recents. | Task mở Danh sách → Chi tiết; một document task khác mở ghi chú riêng. |
| **Activity instance** | Một **đối tượng Activity cụ thể** với lifecycle, ViewModelStore và saved state của nó. | Hai đối tượng `NoteEditorActivity`, mỗi đối tượng mở một ghi chú hoặc cùng ghi chú. |
| **NavBackStackEntry** | Một destination/entry của Navigation bên trong Activity có `NavHost`. | `notes` → `note/42` trong **một** Activity. |
| **Process** | Tiến trình Android chạy code ứng dụng; có thể chứa nhiều Activity instance. | Hai Activity của cùng app thường cùng process nếu không cấu hình process khác. |

```text
Process ứng dụng (thường dùng chung)
├── Task A / Cửa sổ A
│   └── MainActivity instance #A
│       └── NavHost: Danh sách → Ghi chú 42
│           └── ViewModel theo NavBackStackEntry A
└── Task B / Cửa sổ B (nếu thiết bị hỗ trợ)
    └── MainActivity hoặc NoteEditorActivity instance #B
        └── Ghi chú 42
            └── ViewModel riêng của B

Hai nhánh có thể cùng quan sát một repository/Room database.
```

**Chú ý:** nhiều Activity instance **không nhất thiết** là nhiều cửa sổ đang nhìn thấy. Nếu gọi `startActivity()` theo cách thông thường, Android có thể đặt Activity mới lên **cùng task**, che Activity cũ. Ngược lại, hai cửa sổ của cùng ứng dụng có thể nằm ở những task/document khác nhau. Không dùng số Activity instance làm thước đo số cửa sổ mà không kiểm tra trạng thái task và màn hình thực tế.

### 2.1. Back stack của Navigation không phải task stack Android

Khi dùng kiến trúc **single-Activity + Navigation Compose**, `navigate("note/42")` thường đẩy một **destination** lên NavController back stack, **không tạo thêm đối tượng Activity**. `popBackStack()` làm quay lại destination trước trong cùng NavHost; nó không có nghĩa đóng một cửa sổ bên cạnh. Trong khi đó, khi một Activity mới được tạo trong task khác, nút Back của Android được xử lý theo task/Activity lifecycle và có thể ảnh hưởng tới cửa sổ/task chứa nó.

| Hành động | Thứ thay đổi thông thường | Điều cần kiểm thử |
| --- | --- | --- |
| `navController.navigate("note/42")` | Destination stack trong một NavHost. | Back có về đúng màn trước; ViewModel entry có đúng ID. |
| `startActivity(Intent(...))` | Activity instance/task tùy intent, launchMode và trạng thái task. | Có tạo instance mới không hay reuse Activity cũ? |
| Đưa app về nền bằng Home | Trạng thái foreground của task/cửa sổ. | Dữ liệu nháp và vòng đời khi quay lại. |
| Mở app trong chia đôi màn hình | Cấu hình hiển thị và lifecycle của các Activity liên quan. | Cả hai vùng có dùng được và cập nhật đúng không? |
| Xóa một task trong Recents | Task và các Activity thuộc task đó. | Task khác của cùng app có độc lập và còn dùng được không? |

## 3. Lifecycle trong multi-window: được nhìn thấy chưa chắc đã có focus

Trong chế độ nhiều cửa sổ, Activity có thể **vẫn đang hiển thị** nhưng không phải nơi người dùng đang tương tác. Không nên suy luận rằng cứ `onPause()` thì ứng dụng đã bị ẩn hoàn toàn, hoặc cứ `onResume()` thì chỉ có một Activity của app được nhìn thấy.

Từ **Android 10 (API 29)**, nền tảng hỗ trợ **multi-resume**, cho phép nhiều Activity trong chế độ multi-window cùng ở trạng thái Resumed trong những điều kiện phù hợp; chỉ một Activity giữ vai trò **top-resumed** tại một thời điểm trên một display, tức là đối tượng được ưu tiên cho các tài nguyên cần quyền tương tác độc quyền. Ở các thiết bị/phiên bản cũ hơn, một Activity vẫn nhìn thấy có thể ở trạng thái Paused. Hành vi thực tế còn phụ thuộc thiết bị, màn hình và chế độ nhiều cửa sổ.

| Callback/trạng thái | Ý nghĩa cần nhớ | Sai lầm hay gặp |
| --- | --- | --- |
| `onCreate()` | Tạo một Activity instance mới hoặc khôi phục cấu trúc sau tái tạo. | Coi mỗi lần callback là một “ứng dụng” độc lập. |
| `onStart()` | Activity trở nên **visible**. | Khởi tạo repository riêng cho từng lần onStart mà không cần. |
| `onResume()` | Activity bước vào trạng thái resumed. | Giả định Activity này là cửa sổ duy nhất có thể hoạt động. |
| `onTopResumedActivityChanged(...)` (API 29+) | Thông báo vị thế top-resumed cho tác vụ cần quyền ưu tiên. | Dùng thay cho toàn bộ lifecycle hoặc cho kiểm tra quyền dữ liệu. |
| `onPause()` | Activity rời trạng thái resumed theo vòng đời. | Tự lưu/xóa mọi bản nháp vì cho rằng Activity đã biến mất. |
| `onStop()` | Activity không còn visible trong điều kiện thông thường. | Xem onStop là thời điểm bảo đảm sẽ được gọi trước khi process chết. |
| `onDestroy()` | Activity instance bị hủy theo vòng đời hoặc cấu hình. | Dựa vào callback này để bảo đảm commit dữ liệu. |

**Không có callback lifecycle nào tự bảo đảm dữ liệu đã lưu bền vững.** Nếu người dùng đang sửa một ghi chú, cần chính sách rõ: lưu bản nháp có chủ đích trong Room, dùng `SavedStateHandle`/`rememberSaveable` cho state nhỏ và dùng repository giao dịch để lưu nội dung thực tế. Không đợi `onStop()` hay `onDestroy()` mới ghi dữ liệu quan trọng vì callback có thể không đến trong các tình huống process bị thu hồi.

### 3.1. Tài nguyên độc quyền và top-resumed

Nếu một Activity giữ tài nguyên cần quyền ưu tiên (ví dụ camera hoặc một phần logic điều khiển input chuyên biệt), có thể theo dõi `onTopResumedActivityChanged(isTopResumedActivity)` trên API 29+ để biết thời điểm mất/nhận vị thế tương tác ưu tiên. **Không dùng** vị thế top-resumed để phân quyền truy cập ghi chú, khóa dữ liệu Room hay xác định bản ghi nào là mới nhất. Các cơ chế ấy cần chính sách dữ liệu và đồng bộ riêng.

### 3.2. Thay đổi kích thước cửa sổ khác với đổi Activity instance

Trong multi-window, người dùng có thể **kéo vách chia**, làm chiều rộng khả dụng thay đổi. Tùy cấu hình và chính sách hệ thống, Activity có thể trải qua một lần **configuration change và recreation**, hoặc nhận ràng buộc kích thước mới mà không cần tạo Activity mới. Do đó:

- Dùng layout Compose đáp ứng **constraints hiện có**, ví dụ `BoxWithConstraints`, `WindowSizeClass` hoặc bố cục adaptive thích hợp.
- Không cache mãi chiều rộng tính ở `onCreate()` rồi cho rằng nó không đổi.
- Xác minh `remember`, `rememberSaveable` và ViewModel khi Activity bị tái tạo; ViewModel có thể được giữ qua đổi cấu hình trong owner phù hợp, nhưng không sống qua process death.
- Tránh nhét cố định quá nhiều hành động lên một `Row` khi cửa sổ chuyển sang hẹp, đặc biệt với cỡ chữ lớn.

## 4. Chủ động mở một Activity như một document task

Để **kiểm tra hai phiên Activity riêng**, app cần một đường vào cho phép người dùng chủ động mở ghi chú ở cửa sổ/tác vụ mới. Android có khái niệm **document-centric tasks**; một intent có cờ `FLAG_ACTIVITY_NEW_DOCUMENT` kết hợp `FLAG_ACTIVITY_MULTIPLE_TASK` có thể yêu cầu tạo một document task mới cho Activity đích.

```kotlin
// Context extension dùng khi người dùng chọn "Mở ở cửa sổ mới".
package com.example.notes

import android.content.Context
import android.content.Intent

const val EXTRA_NOTE_ID = "extra_note_id"

fun Context.openNoteAsNewDocument(noteId: String) {
    val intent = Intent(this, NoteEditorActivity::class.java)
        .putExtra(EXTRA_NOTE_ID, noteId)
        .addFlags(
            Intent.FLAG_ACTIVITY_NEW_DOCUMENT or
                Intent.FLAG_ACTIVITY_MULTIPLE_TASK
        )
    startActivity(intent)
}
```

**Điều quan trọng:**

1. Chỉ thực hiện khi người dùng thực sự muốn **một phiên/cửa sổ mới**; không thêm `MULTIPLE_TASK` vào mọi lần mở ghi chú, vì có thể tạo nhiều task trùng không mong muốn.
2. Cờ document task giúp hệ thống quản lý instance như một tài liệu riêng, nhưng **không bảo đảm** Activity mới sẽ xuất hiện ngay ở một cửa sổ cạnh Activity cũ. Quyết định chia đôi, freeform hoặc vị trí task thuộc hệ thống/launcher và khả năng thiết bị.
3. Nếu cần gợi ý đặt cạnh nhau khi đang có multi-window, một số luồng sử dụng `FLAG_ACTIVITY_LAUNCH_ADJACENT` cùng cờ task phù hợp; đây vẫn chỉ là **yêu cầu/hint**, không phải cam kết cửa sổ thứ hai sẽ được mở cạnh nhau.
4. Launch mode như `singleTask`, `singleInstance` hoặc chính sách `documentLaunchMode` có thể khiến Android **tái sử dụng Activity**, ảnh hưởng phép thử. Nếu mục tiêu là tạo nhiều instance độc lập, hãy chọn cấu hình khởi chạy rõ ràng và không trộn các cờ mâu thuẫn.
5. Có thể dùng `android:resizeableActivity="true"` trong manifest để ứng dụng hỗ trợ thay đổi kích thước ở môi trường cho phép. Trên các thế hệ Android/màn hình lớn mới hơn, hệ thống có thể áp dụng chính sách riêng với hoạt động resize; **luôn thử trên thiết bị đích**.

### 4.1. Manifest cho Activity có thể có nhiều phiên

```xml
<activity
    android:name=".NoteEditorActivity"
    android:exported="false"
    android:resizeableActivity="true"
    android:launchMode="standard" />
```

Trong ví dụ này `exported="false"` phù hợp vì chỉ Activity bên trong app khởi chạy `NoteEditorActivity`; nếu sản phẩm mở trực tiếp Activity từ link bên ngoài thì cần một đường vào qua Activity/intent filter được kiểm soát. `standard` cho phép tạo nhiều instance trong những điều kiện phù hợp, khác với các launch mode ưu tiên reuse. Việc thêm `FLAG_ACTIVITY_NEW_DOCUMENT | FLAG_ACTIVITY_MULTIPLE_TASK` chỉ phục vụ lựa chọn “Mở ở cửa sổ mới”; còn mở thông thường có thể tiếp tục dùng Navigation Compose trong task hiện hành.

### 4.2. Phân biệt mở Activity mới và mở cùng ghi chú ở hai cửa sổ

- Mở **hai Activity instance** không tự động nghĩa là chúng hiển thị cùng một `noteId`.
- Mở hai Activity cho **cùng ID** mới tạo tình huống xung đột ghi dữ liệu cần kiểm thử.
- Một `NoteEditorActivity` được khởi chạy nhiều lần có thể cùng process, nhưng mỗi instance có **đối tượng Activity, saved state, lifecycle và ViewModelStore riêng**.
- Trong cùng một Activity có `NavHost`, mở hai destination khác nhau chỉ tạo hai entry; đây **không** phải hai cửa sổ. Cần viết bài kiểm thử phù hợp từng loại.

## 5. Gắn mã phiên để quan sát hai Activity khác nhau

Một ví dụ giúp kiểm thử là ghi log cả **ID instance** và **noteId**, không chỉ tên class. Trường `instanceTag` trong Activity được tạo mỗi lần có đối tượng Activity mới; nó không phải khóa lưu dữ liệu và **không được dùng** để phân biệt người dùng hay quyền đọc.

```kotlin
// com.example.notes.NoteEditorActivity.kt
package com.example.notes

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import com.example.notes.ui.NoteEditorRoute
import java.util.UUID

class NoteEditorActivity : ComponentActivity() {
    private val instanceTag = UUID.randomUUID().toString().take(8)
    private var noteId: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val requestedId = savedInstanceState?.getString("noteId")
            ?: intent?.getStringExtra(EXTRA_NOTE_ID)

        if (requestedId.isNullOrBlank()) {
            finish()
            return
        }
        noteId = requestedId
        log("onCreate")

        setContent {
            MaterialTheme {
                // Tham số noteId + owner của từng Activity; dùng Route thật ở mục 9.
                NoteEditorRoute(
                    noteId = noteId,
                    repository = (application as NotesApplication).notesRepository
                )
            }
        }
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("noteId", noteId)
        log("onSaveInstanceState")
        super.onSaveInstanceState(outState)
    }

    override fun onStart() { super.onStart(); log("onStart") }
    override fun onResume() { super.onResume(); log("onResume") }
    override fun onPause() { log("onPause"); super.onPause() }
    override fun onStop() { log("onStop"); super.onStop() }
    override fun onDestroy() { log("onDestroy"); super.onDestroy() }

    override fun onTopResumedActivityChanged(isTopResumedActivity: Boolean) {
        super.onTopResumedActivityChanged(isTopResumedActivity)
        log("topResumed=$isTopResumedActivity")
    }

    private fun log(event: String) {
        Log.d(
            "NoteActivity",
            "instance=$instanceTag note=$noteId event=$event"
        )
    }
}
```

`NoteEditorRoute` và `NotesApplication.notesRepository` sẽ được nối ở phần sau; đây là các lớp **minh họa cần có trong dự án**, không phải API sẵn có của Android. `onTopResumedActivityChanged` chỉ được hệ thống gọi khi hỗ trợ từ **API 29**; thử nghiệm trên Android cũ cần dựa vào các callback tương ứng thay vì đợi event này.

**Khi đọc log:** hai dòng có cùng `noteId` nhưng **khác `instanceTag`** là bằng chứng hai **đối tượng Activity** đã tồn tại ở những thời điểm tương ứng. Để kết luận chúng **cùng tồn tại**, cần đối chiếu thời gian lifecycle/dumpsys và trạng thái giao diện, không chỉ dựa vào hai dòng onCreate cách xa nhau.

### 5.1. Instance ID khác định danh bền vững của ghi chú

Khi Activity bị tái tạo sau đổi cấu hình, `UUID` của instance thay đổi; ghi chú vẫn có `noteId` cũ lấy từ `savedInstanceState`. ViewModel của Activity có thể được giữ qua đổi cấu hình trong những điều kiện thích hợp, nhưng khi process bị hủy, ViewModel sẽ được tạo lại. Bản ghi thật vẫn phải được đọc lại từ Room/repository, không dùng UUID của Activity để quyết định dữ liệu cần phục hồi.

## 6. Trạng thái nào là của cửa sổ, trạng thái nào phải dùng chung?

Giả sử cùng ghi chú ID `42` đang được mở trong cửa sổ A và B. Người dùng nhập “Kế hoạch A” trong A nhưng chưa nhấn Lưu; cửa sổ B vẫn đang xem tiêu đề được lưu là “Kế hoạch ban đầu”. Đây **không phải lỗi**: bản nháp chỉnh sửa chưa commit có thể riêng cho từng cửa sổ, còn dữ liệu đã lưu phải được chia sẻ có chủ đích.

| Dữ liệu/trạng thái | Phạm vi nên sở hữu | Tại sao |
| --- | --- | --- |
| ID ghi chú đang mở | Intent/route và ViewModel hoặc saved state của **từng** Activity/destination. | A có thể mở note 42, B mở note 57. |
| Focus, vị trí cuộn, tab đang chọn | Compose UI state trong **mỗi** cửa sổ. | Không muốn cuộn ở A làm B nhảy vị trí. |
| Tiêu đề đang gõ nhưng chưa lưu | ViewModel/draft state riêng của **mỗi** cửa sổ; có thể lưu nháp bền nếu sản phẩm cần. | Hai phiên chỉnh sửa không được vô tình dùng chung buffer nhập. |
| Tiêu đề, nội dung đã commit | Repository/Room làm **nguồn dữ liệu chung**. | Sau khi A lưu, B cần biết bản ghi có phiên bản mới. |
| Phiên bản bản ghi/điều kiện lưu | Repository/Room, thường kiểm tra nguyên tử ở database. | Ngăn ghi đè thay đổi A bằng bản nháp cũ của B. |
| Trạng thái đồng bộ qua WorkManager | Kho dữ liệu bền vững, có ID công việc và tài khoản phù hợp. | Không phải tạo worker độc lập cho mỗi Activity cùng một thao tác. |
| Session đăng nhập và quyền đọc | Tầng authentication/repository, có thay đổi theo tài khoản. | Mỗi cửa sổ không được tiếp tục dùng dữ liệu trái quyền sau đổi phiên. |

**Bẫy singleton:** đặt `MutableStateFlow<EditorDraft>` ở một singleton toàn app có thể khiến A và B sửa **cùng đối tượng draft**. Mỗi lần nhập trong A sẽ cập nhật text B dù B chưa yêu cầu. Ngược lại, giữ toàn bộ bản ghi nghiệp vụ chỉ trong một ViewModel của A khiến B không biết A đã lưu. Cần phân chia đúng:

```text
Activity A → ViewModel A → draft riêng A ─┐
                                          ├── NotesRepository (dùng chung)
Activity B → ViewModel B → draft riêng B ─┘          │
                                                  ▼
                                           Room: Note(42, version=7)
                                                  │ Flow
                                   ┌──────────────┴──────────────┐
                                   ▼                             ▼
                             ViewModel A                    ViewModel B
                              quan sát DB                   quan sát DB
```

### 6.1. `remember`, `rememberSaveable` và ViewModel không có phạm vi giống nhau

- `remember` tồn tại trong **composition hiện tại**; không dùng làm nơi duy nhất giữ dữ liệu quan trọng qua process death.
- `rememberSaveable` có thể khôi phục state nhỏ qua recreation/saved instance state phù hợp, nhưng không thay Room cho bản nháp lớn hoặc dữ liệu cần lưu bền.
- `ViewModel` gắn với `ViewModelStoreOwner`. Hai đối tượng Activity thường có **hai owner**, do đó có hai instance ViewModel riêng dù cùng class.
- Với Navigation Compose, một `NavBackStackEntry` có thể là owner của ViewModel theo destination; cần chọn phạm vi rõ ràng nếu nhiều entry mở cùng một note trong **một Activity**.
- `Room` cung cấp dữ liệu commit có thể quan sát qua `Flow`. Nếu cả A/B cùng quan sát note 42, thay đổi do A ghi có thể được cả hai nhận, nhưng **cách hòa giải với draft chưa lưu** phải do UI/ViewModel quyết định.

## 7. Chống mất cập nhật khi hai cửa sổ cùng sửa một ghi chú

Tình huống lỗi điển hình là **lost update**:

```text
Room: Note 42, title = "Kế hoạch", version = 7
             │
     ┌───────┴────────┐
     ▼                ▼
Cửa sổ A           Cửa sổ B
đọc version 7      đọc version 7
sửa thành "A"      sửa thành "B"
     │                │
     ▼                │
A lưu version 8       │
                      ▼
                B lưu bản nháp
                dựa trên version 7
                      │
                      └── Nếu UPDATE không kiểm tra version,
                          B ghi đè A mà không biết.
```

Một cách đơn giản với ghi chú là **optimistic concurrency control**: mỗi bản ghi có `version`, mỗi thao tác lưu gửi `expectedVersion` (phiên bản đã đọc khi bắt đầu sửa). DAO chỉ cập nhật nếu phiên bản trong Room vẫn khớp, đồng thời tăng version trong **cùng câu SQL UPDATE**.

### 7.1. Entity, DAO và điều kiện update nguyên tử

```kotlin
// com.example.notes.data.local.NoteEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val version: Long = 1L
)
```

```kotlin
// com.example.notes.data.local.NoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    fun observeNote(id: String): Flow<NoteEntity?>

    @Query("""
        UPDATE notes
        SET title = :newTitle, version = version + 1
        WHERE id = :id AND version = :expectedVersion
    """)
    suspend fun updateTitleIfVersion(
        id: String,
        expectedVersion: Long,
        newTitle: String
    ): Int
}
```

Một `UPDATE ... WHERE version = :expectedVersion` là phép kiểm tra và sửa **nguyên tử** trong SQLite cho một bản ghi. Nếu phương thức trả `1`, thao tác cập nhật đã khớp phiên bản. Nếu trả `0`, bản ghi có thể **đã bị thay đổi hoặc không còn tồn tại**; không suy diễn một nguyên nhân duy nhất khi chưa đọc lại dữ liệu. Khi cần cập nhật nhiều bảng (ví dụ note và outbox đồng bộ), các thay đổi liên quan phải nằm trong **transaction** phù hợp.

### 7.2. Repository tách điều kiện lưu khỏi Activity

```kotlin
// com.example.notes.domain.NotesRepository.kt
package com.example.notes.domain

import kotlinx.coroutines.flow.Flow

data class NoteRecord(
    val id: String,
    val title: String,
    val version: Long
)

sealed interface SaveOutcome {
    data class Saved(val newVersion: Long) : SaveOutcome
    data object StaleOrMissing : SaveOutcome
}

interface NotesRepository {
    fun observeNote(id: String): Flow<NoteRecord?>
    suspend fun saveTitle(
        id: String,
        expectedVersion: Long,
        title: String
    ): SaveOutcome
}
```

```kotlin
// com.example.notes.data.RoomNotesRepository.kt
package com.example.notes.data

import com.example.notes.data.local.NoteDao
import com.example.notes.domain.NoteRecord
import com.example.notes.domain.NotesRepository
import com.example.notes.domain.SaveOutcome
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {
    override fun observeNote(id: String): Flow<NoteRecord?> =
        dao.observeNote(id).map { entity ->
            entity?.let {
                NoteRecord(it.id, it.title, it.version)
            }
        }

    override suspend fun saveTitle(
        id: String,
        expectedVersion: Long,
        title: String
    ): SaveOutcome {
        val count = dao.updateTitleIfVersion(
            id = id,
            expectedVersion = expectedVersion,
            newTitle = title
        )
        return if (count == 1) {
            SaveOutcome.Saved(expectedVersion + 1)
        } else {
            SaveOutcome.StaleOrMissing
        }
    }
}
```

Khi `StaleOrMissing`, ứng dụng nên báo **“Ghi chú đã được thay đổi ở nơi khác hoặc không còn tồn tại”** và cho người dùng lựa chọn **tải bản mới**, **so sánh thay đổi** hoặc một chính sách hợp nhất rõ ràng. Không âm thầm retry bằng `expectedVersion` mới rồi ghi đè nội dung A: cách đó đánh mất mục đích phát hiện xung đột.

**Giới hạn của ví dụ:** `version` chỉ quản lý bản ghi trong cùng nguồn Room. Nếu đồng bộ với backend qua WorkManager, xung đột **giữa thiết bị** cần cơ chế version/ETag/idempotency và chính sách giải quyết ở phía server; version cục bộ không thay thế backend concurrency control. Cũng cần xử lý tràn phiên bản và migration khi thay schema trong dự án thực.

## 8. ViewModel cho mỗi phiên Activity: giữ draft riêng, biết dữ liệu đã đổi

Một ViewModel editor có thể sở hữu **draft của cửa sổ đó**, trong khi quan sát bản ghi commit từ Room. Để tránh ghi đè, nó ghi nhớ phiên bản dữ liệu lúc người dùng bắt đầu sửa. Khi bản ghi Room đổi từ cửa sổ khác trong lúc draft đang bẩn (*dirty*), ViewModel đánh dấu `conflict` thay vì tự thay nội dung đang gõ.

```kotlin
// com.example.notes.ui.NoteEditorViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.domain.NoteRecord
import com.example.notes.domain.NotesRepository
import com.example.notes.domain.SaveOutcome
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class EditorUiState(
    val loaded: Boolean = false,
    val note: NoteRecord? = null,
    val draftTitle: String = "",
    val baseVersion: Long? = null,
    val dirty: Boolean = false,
    val conflict: Boolean = false,
    val saving: Boolean = false,
    val message: String? = null
)

class NoteEditorViewModel(
    private val noteId: String,
    private val repository: NotesRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(EditorUiState())
    val uiState: StateFlow<EditorUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            repository.observeNote(noteId).collect { latest ->
                _uiState.update { old ->
                    when {
                        latest == null -> EditorUiState(
                            loaded = true,
                            message = "Ghi chú không còn tồn tại"
                        )
                        !old.dirty -> old.copy(
                            loaded = true,
                            note = latest,
                            draftTitle = latest.title,
                            baseVersion = latest.version,
                            conflict = false
                        )
                        else -> old.copy(
                            loaded = true,
                            note = latest,
                            // Không ghi đè draft đang nhập.
                            conflict = if (old.saving) old.conflict
                                else latest.version != old.baseVersion
                        )
                    }
                }
            }
        }
    }

    fun onTitleChange(requested: String) {
        _uiState.update { old ->
            if (!old.loaded || old.note == null || old.saving) old
            else old.copy(
                draftTitle = requested,
                dirty = true,
                message = null
            )
        }
    }

    fun save() {
        // Callback UI chạy tuần tự trên Main trong ví dụ này.
        val snapshot = _uiState.value
        val version = snapshot.baseVersion ?: return
        if (snapshot.note == null || !snapshot.dirty ||
            snapshot.saving || snapshot.conflict
        ) return

        _uiState.update { it.copy(saving = true, message = null) }
        viewModelScope.launch {
            try {
                val result = repository.saveTitle(
                    noteId, version, snapshot.draftTitle
                )
                _uiState.update { current ->
                    when (result) {
                        is SaveOutcome.Saved -> current.copy(
                            saving = false,
                            dirty = false,
                            baseVersion = result.newVersion,
                            conflict = false,
                            message = "Đã lưu trên thiết bị"
                        )
                        SaveOutcome.StaleOrMissing -> current.copy(
                            saving = false,
                            conflict = true,
                            message = "Ghi chú đã đổi ở cửa sổ khác"
                        )
                    }
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        saving = false,
                        message = "Không lưu được ghi chú"
                    )
                }
            }
        }
    }

    fun discardDraftAndReload() {
        _uiState.update { old ->
            val latest = old.note ?: return@update old
            if (old.saving) old else old.copy(
                draftTitle = latest.title,
                baseVersion = latest.version,
                dirty = false,
                conflict = false,
                message = null
            )
        }
    }
}
```

**Ý nghĩa của ví dụ:**

1. A và B có **hai `NoteEditorViewModel`** nếu mỗi Activity có owner riêng. `draftTitle` và `baseVersion` không dùng chung.
2. Repository/Room phát bản ghi mới tới cả hai. Nếu B **chưa sửa**, nó nhận tiêu đề/version mới ngay. Nếu B đã sửa, draft được giữ và `conflict` báo nội dung nền đã khác.
3. Khi A lưu, Room thực hiện `UPDATE` có điều kiện. Nếu B vẫn dùng version cũ, thao tác save của B bị từ chối thay vì ghi đè A.
4. Nút **Tải bản mới** trong UI có thể gọi `discardDraftAndReload()`, nhưng **phải cảnh báo việc này bỏ thay đổi chưa lưu** nếu bản nháp quan trọng.
5. Đây là mẫu **chỉnh sửa một trường** để thấy rõ cơ chế. Với ghi chú có nhiều trường, file đính kèm, autosave hoặc đồng bộ server, cần model dirty field, transaction và chính sách hợp nhất thích hợp.

**Rủi ro cần đánh giá khi triển khai thật:** cập nhật dữ liệu và callback lưu có thể về theo những thứ tự khác nhau. Vì vậy cần test khi một cửa sổ lưu ngay sau cửa sổ còn lại, khi Room phát nhanh nhiều state và khi process bị hủy giữa chừng. Ngoài ra, `ViewModel` không được coi “đã được hủy” là “lệnh ghi đã rollback”: việc hủy coroutine không tự hoàn tác một transaction Room đã commit.

## 9. Ghép Activity với Compose và ViewModel riêng từng cửa sổ

`NoteEditorActivity` ở mục 5 truyền `noteId` và repository cho route Compose. Khi route gọi `viewModel()` với **ViewModelStoreOwner của Activity hiện tại**, hai Activity instance có hai ViewModel khác nhau. Mỗi editor vừa quan sát bản ghi chung, vừa giữ draft riêng:

```kotlin
// com.example.notes.ui.NoteEditorRoute.kt
package com.example.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.example.notes.domain.NotesRepository

class NoteEditorFactory(
    private val noteId: String,
    private val repository: NotesRepository
) : ViewModelProvider.Factory {
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        require(modelClass == NoteEditorViewModel::class.java)
        @Suppress("UNCHECKED_CAST")
        return NoteEditorViewModel(noteId, repository) as T
    }
}

@Composable
fun NoteEditorRoute(
    noteId: String,
    repository: NotesRepository
) {
    val factory = remember(noteId, repository) {
        NoteEditorFactory(noteId, repository)
    }
    val vm: NoteEditorViewModel = viewModel(
        key = "editor:$noteId",
        factory = factory
    )
    val state by vm.uiState.collectAsStateWithLifecycle()

    NoteEditorScreen(
        state = state,
        onTitleChange = vm::onTitleChange,
        onSave = vm::save,
        onDiscardDraft = vm::discardDraftAndReload
    )
}
```

`viewModel()` ở đây dùng owner từ Activity chứa `setContent`. Nếu đặt route vào `NavHost` bên trong một Activity, cần chọn owner của **`NavBackStackEntry`** cho từng destination. Chỉ thay factory không khiến ViewModel đang được ViewModelStore giữ tự động thay instance; nếu note ID có thể thay trong một owner, cần key/scope phù hợp.

### 9.1. Màn hình editor hiển thị được xung đột

```kotlin
// com.example.notes.ui.NoteEditorScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorScreen(
    state: EditorUiState,
    onTitleChange: (String) -> Unit,
    onSave: () -> Unit,
    onDiscardDraft: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        when {
            !state.loaded -> Text("Đang tải ghi chú")
            state.note == null -> Text("Không tìm thấy ghi chú")
            else -> {
                Text(
                    "Ghi chú " + state.note.id,
                    style = MaterialTheme.typography.titleLarge
                )
                Text("Phiên bản trên thiết bị: " + state.note.version)
                OutlinedTextField(
                    value = state.draftTitle,
                    onValueChange = onTitleChange,
                    enabled = !state.saving,
                    label = { Text("Tiêu đề đang chỉnh sửa") },
                    modifier = Modifier.fillMaxWidth()
                )
                if (state.conflict) {
                    Text(
                        "Ghi chú đã thay đổi ở cửa sổ khác. " +
                            "Hãy kiểm tra trước khi thay bản nháp.",
                        color = MaterialTheme.colorScheme.error
                    )
                    Button(
                        onClick = onDiscardDraft,
                        enabled = !state.saving
                    ) {
                        Text("Bỏ nháp và tải bản mới")
                    }
                }
                Button(
                    onClick = onSave,
                    enabled = state.dirty && !state.saving &&
                        !state.conflict
                ) {
                    Text(if (state.saving) "Đang lưu..." else "Lưu")
                }
                state.message?.let { Text(it) }
            }
        }
    }
}
```

Ở cửa sổ hẹp, `Column` cuộn dọc để không che hành động khi font lớn. Một bố cục adaptive có thể dùng `BoxWithConstraints` hoặc window size classes khi cửa sổ rộng, **không thay đổi chủ sở hữu dữ liệu**. Nếu người dùng có bản nháp dài, hãy thêm lựa chọn **lưu nháp/so sánh** thay vì chỉ có nút bỏ nháp.

### 9.2. Repository được ghép ở phạm vi ứng dụng

```kotlin
// com.example.notes.data.local.NotesDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(entities = [NoteEntity::class], version = 1)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

```kotlin
// com.example.notes.NotesApplication.kt
package com.example.notes

import android.app.Application
import androidx.room.Room
import com.example.notes.data.RoomNotesRepository
import com.example.notes.data.local.NotesDatabase
import com.example.notes.domain.NotesRepository

class NotesApplication : Application() {
    val notesRepository: NotesRepository by lazy {
        val db = Room.databaseBuilder(
            applicationContext,
            NotesDatabase::class.java,
            "notes.db"
        ).build()
        RoomNotesRepository(db.noteDao())
    }
}
```

Đăng ký `NotesApplication` trong `android:name` ở phần tử `<application>` của manifest. Database/repository được tạo theo phạm vi app trong **một process**, không tạo lại mỗi lần Compose recompose. Nếu app cấu hình `android:process` để có nhiều process, singleton trong RAM **không chung** giữa các process; phải dựa vào dữ liệu bền vững và cơ chế đồng bộ thích hợp.

**Giới hạn:** ví dụ minh họa cơ chế version/scope, không thay toàn bộ cấu hình production (migration Room, thiết lập DI, quản lý bản nháp lớn, phân quyền dữ liệu và đồng bộ server). Khi thay đổi schema thật, cần migration hoặc chiến lược dữ liệu kiểm thử được quyết định rõ.

## 10. Cùng lưu một ghi chú: kỳ vọng và chính sách giải quyết xung đột

| Hành động của hai cửa sổ | Kết quả cần thấy | Lỗi cần tránh |
| --- | --- | --- |
| A nhập chữ nhưng chưa lưu. | A có draft riêng, B vẫn xem bản commit. | Draft B tự đổi theo từng phím từ A. |
| A lưu version 8, B không sửa. | B nhận Flow mới và hiển thị title/version 8. | B giữ dữ liệu cũ vô hạn. |
| A lưu trong khi B đang sửa dựa trên version 7. | B giữ draft và xuất hiện cảnh báo conflict. | Draft B mất mà không báo. |
| B cố lưu version 7 sau khi A lưu version 8. | UPDATE không ghi; kết quả stale/conflict. | B ghi đè A âm thầm. |
| B bỏ draft rồi tải bản mới. | B nhận title/version 8 sau khi chấp nhận mất draft. | B mất nội dung chưa lưu không được giải thích. |
| A xóa ghi chú khi B đang mở. | B nhận null từ Room, không được tạo lại bản ghi chỉ do Lưu. | Cửa sổ B “hồi sinh” bản ghi đã xóa. |
| A đổi tài khoản, B còn mở. | Mọi cửa sổ kiểm tra lại quyền/trạng thái theo tài khoản. | B tiếp tục xem nội dung riêng tư của phiên cũ. |

Có thể chọn chính sách **chỉ một cửa sổ được sửa**, **optimistic concurrency với version**, hoặc **hợp nhất thay đổi**. Không nên áp “last write wins” một cách vô thức nếu ghi chú quan trọng. Với văn bản lớn có thể cần lịch sử chỉnh sửa và nút “Giữ bản nháp” khi có conflict.

### 10.1. Hai Activity và WorkManager vẫn chia sẻ một loại công việc

Nếu A và B cùng lưu/thay đổi ghi chú rồi yêu cầu đồng bộ, đừng tạo hai luồng worker độc lập không có quy tắc chống trùng. Một thiết kế offline-first phù hợp có thể dùng **outbox trong Room**, chứa operation ID, note ID/version và trạng thái pending. WorkManager xử lý các operation đã được ghi bền, theo chính sách unique work/idempotency.

Việc enqueue một Worker **không chứng minh server đã nhận thay đổi**. Nếu `ExistingWorkPolicy.KEEP` khiến yêu cầu mới bị bỏ khi việc cũ đang chạy, cần bảo đảm worker cuối vẫn đọc outbox mới nhất hoặc có cơ chế enqueue bổ sung; đừng chọn chính sách chỉ để giảm số worker mà làm mất dữ liệu. WorkManager không nên giữ tham chiếu Activity/ViewModel vì task/cửa sổ có thể đóng trước khi worker chạy.

## 11. Test quy tắc phiên bản bằng fake trước khi mở hai cửa sổ thật

Unit test có thể chứng minh **hai editor giữ version ban đầu giống nhau sẽ không cùng ghi đè**. Fake sau mô phỏng Flow và cập nhật có điều kiện trong cùng một instance, với `Mutex` bảo vệ các bước kiểm tra–cập nhật.

```kotlin
// src/test/.../FakeVersionedNotesRepository.kt
package com.example.notes.fakes

import com.example.notes.domain.NoteRecord
import com.example.notes.domain.NotesRepository
import com.example.notes.domain.SaveOutcome
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class FakeVersionedNotesRepository(
    initial: NoteRecord
) : NotesRepository {
    private val mutex = Mutex()
    private val record = MutableStateFlow<NoteRecord?>(initial)

    override fun observeNote(id: String): Flow<NoteRecord?> =
        record.map { current -> current?.takeIf { it.id == id } }

    override suspend fun saveTitle(
        id: String,
        expectedVersion: Long,
        title: String
    ): SaveOutcome = mutex.withLock {
        val old = record.value
        if (old == null || old.id != id ||
            old.version != expectedVersion
        ) {
            SaveOutcome.StaleOrMissing
        } else {
            val next = old.copy(
                title = title,
                version = old.version + 1
            )
            record.value = next
            SaveOutcome.Saved(next.version)
        }
    }
}
```

```kotlin
// src/test/.../VersionedNotesTest.kt
package com.example.notes

import com.example.notes.domain.NoteRecord
import com.example.notes.domain.SaveOutcome
import com.example.notes.fakes.FakeVersionedNotesRepository
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class VersionedNotesTest {
    @Test
    fun secondEditorCannotOverwriteNewerVersion() = runTest {
        val repo = FakeVersionedNotesRepository(
            NoteRecord(id = "42", title = "Kế hoạch", version = 7)
        )
        val baselineA = repo.observeNote("42").first()!!
        val baselineB = repo.observeNote("42").first()!!

        val saveA = repo.saveTitle(
            id = "42",
            expectedVersion = baselineA.version,
            title = "Kế hoạch A"
        )
        assertEquals(SaveOutcome.Saved(8), saveA)

        val saveB = repo.saveTitle(
            id = "42",
            expectedVersion = baselineB.version, // Vẫn là 7.
            title = "Kế hoạch B"
        )
        assertEquals(SaveOutcome.StaleOrMissing, saveB)

        val latest = repo.observeNote("42").first()!!
        assertEquals("Kế hoạch A", latest.title)
        assertEquals(8L, latest.version)
    }
}
```

Unit test này **không tạo hai Activity**, mà xác minh thuật toán cập nhật không mất dữ liệu. Cần thêm **integration test** Room thật kiểm tra `updateTitleIfVersion()` trả số hàng cập nhật đúng và Flow phát bản ghi mới. Để kiểm tra hai window có owner riêng, vòng đời, Back và focus, phải thực hiện trên Activity thật.

### 11.1. Thử hai ViewModel cùng quan sát một fake

Khi dùng `MainDispatcherRule` và `runTest`, tạo hai `NoteEditorViewModel("42", fake)`. Cho chạy scheduler để cả hai nhận version 7; sửa draft B, sửa và lưu ở A. Sau khi `Flow` phát version 8, B **giữ draft** nhưng `conflict = true`. B không được gửi lưu bằng version 7; sau khi bỏ nháp/tải bản mới, baseline B thành 8. Test này chứng minh state isolation ở ViewModel, không chứng minh việc Android thực sự có hai cửa sổ đang hiển thị.

## 12. Thao tác thực tế: mở hai cửa sổ và đối chiếu lifecycle

Kiểm thử này phải thực hiện trên **thiết bị/emulator có hỗ trợ** multi-window/document tasks. Trước khi bắt đầu, thêm trong ứng dụng một hành động người dùng **“Mở ở cửa sổ mới”** gọi `openNoteAsNewDocument(noteId)` ở mục 4. Cần kiểm tra Activity mới có xuất hiện trong Recents hoặc vùng cửa sổ mới; hệ thống **không cam kết** tự đặt hai cửa sổ cạnh nhau chỉ vì đã yêu cầu task mới.

### 12.1. Thiết lập dữ liệu và trạng thái đầu

1. Bật chế độ cho phép resize/multi-window trong môi trường thử nghiệm. Dùng thiết bị màn hình lớn hoặc emulator có bố trí phù hợp; thao tác từ Overview/Recents, chế độ chia đôi hoặc giao diện đa cửa sổ của thiết bị.
2. Cài bản debug, khởi chạy app và bảo đảm Room có ghi chú `id = "42"`, tiêu đề “Kế hoạch”, `version = 7`. Nếu dùng mã mẫu trong bài, cần seed dữ liệu thử nghiệm có kiểm soát trước khi mở Activity.
3. Mở ghi chú 42 trong cửa sổ A. Ghi lại `instanceTag` và `noteId` trong Logcat, tên task nếu có thể quan sát.
4. Chọn **Mở ở cửa sổ mới** để tạo phiên B cũng mở ghi chú 42. Đưa hai task vào chế độ chia đôi/freeform theo khả năng thiết bị.
5. Xác nhận trên màn hình đồng thời có hai thẻ editor **cùng note ID** nhưng mang **hai instanceTag khác nhau**; không coi việc nhìn thấy hai card trong cùng một `Column` của một Activity là đạt.

Nếu thiết bị **không hỗ trợ nhiều cửa sổ cùng ứng dụng**, vẫn có thể kiểm tra việc tạo nhiều Activity instance/task và quan sát lifecycle từ Recents, nhưng phải báo rõ **không xác minh được hiển thị đồng thời** trên cấu hình đó. Không tự giả định tính năng đã hoạt động.

### 12.2. Bài kiểm thử màn hình A/B

| Bước | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| 1 | Mở A và B với cùng ghi chú 42. | Hai Activity instance/owner khác nhau; bản ghi Room chung version 7. |
| 2 | Trong A nhập “Bản nháp A” nhưng chưa Lưu. | B không đổi text theo từng phím gõ; draft A độc lập. |
| 3 | Trong B nhập “Bản nháp B” nhưng chưa Lưu. | A vẫn giữ draft A; hai TextField không đồng bộ nhầm state local. |
| 4 | Trong A bấm Lưu. | Room lên version 8; A báo đã lưu; B giữ draft B và thấy thông báo thay đổi từ cửa sổ khác. |
| 5 | Trong B thử bấm Lưu khi đang conflict. | Không ghi đè version 8; nút bị khóa hoặc repository từ chối qua guard. |
| 6 | Trong B chọn tải bản mới sau khi chấp nhận bỏ nháp. | B hiện “Bản nháp A” từ Room và baseline version 8. |
| 7 | Thu hẹp A, mở rộng B bằng vách chia. | Layout Compose thích ứng; trạng thái noteId/Room không thay đổi do resize. |
| 8 | Chuyển focus từ A sang B rồi về A. | Log lifecycle/top-resumed theo nền tảng; cả hai không mất dữ liệu vì đổi focus. |
| 9 | Đóng task/cửa sổ B, giữ A. | A tiếp tục hoạt động; Room, scheduler và ViewModel A không phụ thuộc ViewModel B. |
| 10 | Mở lại B như một instance mới. | B tải bản ghi commit hiện hành từ Room; không tự phục hồi draft B cũ nếu không có chính sách nháp bền vững. |

**Không dự đoán callback tuyệt đối.** Trên Android/thiết bị khác nhau, quá trình đổi focus giữa hai cửa sổ có thể phát `onPause/onResume` hoặc chỉ thay đổi vị thế top-resumed. Hãy ghi **diễn biến thực tế** và đối chiếu với API level, không coi một thứ tự callback duy nhất là điều kiện bắt buộc cho mọi thiết bị.

### 12.3. Mỗi cửa sổ có Back stack riêng

Thử thêm trường hợp A ở màn Danh sách còn B ở màn Chi tiết. Ở cửa sổ B, nhấn Back; ghi lại việc destination trong B pop, Activity B đóng hoặc task B chuyển nền tùy cấu hình và phiên bản Android. A **không được tự pop navigation** chỉ vì B nhận Back. Với chế độ document task hoặc root task, hành vi Back có thể khác với back stack nội bộ; trên **Android 12+**, thao tác Back ở root của một task launcher có trường hợp đưa task về nền thay vì hủy Activity. **Không dùng `onDestroy()` làm dấu hiệu duy nhất để kết luận đã thoát màn hình.**

Thử Home, mở Recents, quay lại A/B, rồi nhấn Back theo thứ tự khác nhau. Để người dùng không lạc trong tác vụ, mỗi editor nên có hành động rõ như “Về danh sách” hoặc “Đóng cửa sổ”, với ngữ nghĩa phù hợp task mà nó đang nằm trong.

## 13. Quan sát bằng ADB, Logcat và kiểm thử kích thước

Trên Windows PowerShell, khi thiết bị đã kết nối và dự án được cài đặt, có thể dùng các lệnh **tham khảo** sau:

```powershell
# Xác nhận thiết bị/emulator.
adb devices -l

# Khởi chạy entry Activity đã export trong launcher của app demo.
adb shell am start -n com.example.notes/.MainActivity

# Xem lifecycle log của ví dụ NoteEditorActivity.
adb logcat -s NoteActivity:D
```

Để quan sát thông tin task/Activity do hệ thống quản lý:

```powershell
adb shell dumpsys activity activities
adb shell dumpsys activity recents
```

`dumpsys` thường trả rất nhiều thông tin và định dạng có thể khác theo bản Android. Chỉ cần ghi **số Activity instance của app, task tương ứng và trạng thái cửa sổ** tại thời điểm test, không dựa vào chuỗi output cụ thể ở mọi OS. Phải ưu tiên bằng chứng trực tiếp từ thiết bị/Logcat khi hệ thống không cung cấp chi tiết như mong đợi.

**Lưu ý bảo mật:** `NoteEditorActivity` trong ví dụ được khai báo `android:exported="false"`. Vì vậy **không dùng** `adb shell am start -n .../.NoteEditorActivity` từ bên ngoài như một lối mở luôn thành công; hệ thống có thể chặn truy cập tới Activity không export. Hãy mở editor từ hành động UI trong app hoặc từ luồng kiểm thử instrumented hợp lệ. `MainActivity` chỉ khởi chạy trực tiếp như trên khi đó là entry đã được export đúng trong manifest thật.

### 13.1. Thử thay đổi cấu hình/viewport

Khi hai cửa sổ ở chế độ chia đôi:

- Kéo vách chia về hai phía và quan sát các mức chiều rộng **hẹp, trung bình, rộng**.
- Thử font scale lớn, bàn phím ngoài/phần mềm, xoay màn hình và nếu thiết bị cho phép thì chuyển giữa freeform và toàn màn hình.
- Kiểm tra văn bản được xuống dòng thay vì chồng lên nút Lưu, con trỏ ô nhập không nhảy về đầu, vùng cuộn vẫn tới được hành động quan trọng.
- Quan sát xem Activity có tái tạo không qua `instanceTag` và callback `onCreate`. Việc một instance mới xuất hiện do recreation **không** có nghĩa có thêm một task.
- Bảo đảm dữ liệu chưa lưu không biến mất sau resize nếu sản phẩm hứa giữ bản nháp; nếu muốn giữ qua process death, cần thiết kế lưu bền, không chỉ trông chờ ViewModel.

### 13.2. Process death khác với đóng cửa sổ

Để kiểm tra phục hồi, có thể đưa app xuống nền và dùng công cụ dành cho nhà phát triển để mô phỏng thu hồi tiến trình khi thiết bị hỗ trợ. `adb shell am force-stop com.example.notes` là thao tác **force-stop** có tính chất riêng, có thể ngăn công việc nền cho tới khi người dùng khởi chạy lại, nên **không tương đương** hoàn toàn với việc Android tự thu hồi process khi thiếu bộ nhớ. Báo cáo phải ghi rõ cách mô phỏng được dùng.

Sau khi app được tạo lại, cần xác minh:

1. Mỗi task/document còn được hệ thống giữ lại theo chính sách có thể mở về đúng `noteId`.
2. Bản commit ở Room không mất.
3. Bản nháp chỉ được phục hồi nếu có cơ chế saved state hoặc lưu nháp bền vững phù hợp.
4. WorkManager không phụ thuộc Activity đã bị dừng để tiếp tục công việc được lưu bền vững; phải kiểm tra kết quả worker/đồng bộ theo đúng điều kiện hệ thống.
5. Không hiển thị lại dữ liệu của tài khoản cũ nếu người dùng đã đăng xuất/đổi phiên.

## 14. Những lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách sửa/kiểm chứng |
| --- | --- | --- |
| Coi hai destination trong cùng NavHost là hai Activity/cửa sổ. | Kiểm thử không bao phủ vòng đời độc lập. | Quan sát Activity instance, task và cửa sổ thực. |
| Cho mọi nút Mở ghi chú dùng `MULTIPLE_TASK`. | Tạo nhiều document task trùng, Back/Recents khó hiểu. | Chỉ dùng cho hành động người dùng chọn mở phiên mới. |
| Dùng `singleTask` rồi kỳ vọng luôn có hai Activity cùng class. | Android có thể reuse instance cũ. | Kiểm tra launchMode/flags; chọn cấu hình phù hợp. |
| Mọi draft lưu trong một singleton `MutableStateFlow`. | Nhập ở A khiến B đổi chữ. | Draft theo ViewModel/owner riêng, Room chỉ lưu bản commit. |
| Lưu từ cả hai cửa sổ bằng UPDATE không có version guard. | Cửa sổ lưu sau âm thầm ghi đè cửa sổ trước. | Cập nhật nguyên tử có điều kiện version; UI báo conflict. |
| Khi Room phát dữ liệu mới, tự thay draft đang nhập. | Người dùng mất chữ chưa lưu. | Giữ draft dirty và cho người dùng chọn cách hòa giải. |
| Mọi Activity tự tạo Room DB/repository trong Composable. | Tốn tài nguyên, khó quản lý phạm vi sống và test. | Ghép dependency tại Application/composition root. |
| Giữ ViewModel của Activity B trong biến static. | Bị chia sẻ state sai vòng đời, rò tham chiếu Activity. | Dùng ViewModelStoreOwner theo Activity/entry. |
| Xem `onPause()` là đồng nghĩa cửa sổ không nhìn thấy. | Dừng cập nhật cần thiết ở cửa sổ vẫn hiển thị. | Kiểm tra multi-resume/lifecycle theo phiên bản; dùng Flow và lifecycle-aware collection. |
| Dựa vào `onDestroy()` để bảo đảm lưu nháp. | Process có thể chết trước khi callback được gọi. | Lưu dữ liệu quan trọng bằng cơ chế bền vững có chủ đích. |
| Chỉ nhìn Logcat thấy hai `onCreate()` rồi kết luận hai cửa sổ đang hiển thị. | Có thể là recreation hoặc hai Activity trong cùng task. | Đối chiếu instance tag, thời gian, task và UI trên thiết bị. |
| Hai cửa sổ enqueue nhiều worker cho cùng nội dung. | Công việc trùng, kết quả đến lệch thứ tự. | Outbox, unique work và idempotency theo operation. |
| Đổi tài khoản mà cache Room/worker còn dữ liệu cũ. | Rò dữ liệu riêng tư hoặc đồng bộ sai user. | Phân vùng cache, quản lý session và revalidate quyền. |

## 15. Bài thực hành: chứng minh hai phiên Activity cùng tồn tại

**Bối cảnh:** ứng dụng ghi chú Kotlin/Jetpack Compose có `NoteEditorActivity` hỗ trợ “Mở ở cửa sổ mới”, dùng `NotesRepository`/Room và ViewModel riêng mỗi Activity. Một ghi chú thử nghiệm có:

| Dữ liệu ban đầu | Giá trị |
| --- | --- |
| `noteId` | `"42"` |
| `title` | “Kế hoạch” |
| `version` | `7` |
| Cửa sổ A | Chưa sửa, baseline version 7 |
| Cửa sổ B | Chưa sửa, baseline version 7 |

**Nhiệm vụ:**

1. Phân biệt **window/task/Activity instance/NavBackStackEntry/process** bằng sơ đồ ứng dụng ghi chú. Giải thích vì sao mở hai destination trong cùng `NavHost` không đủ để kiểm thử hai cửa sổ.
2. Bổ sung hành động **Mở ở cửa sổ mới** và cấu hình Activity phù hợp. Thử thiết bị hỗ trợ multi-window; ghi lại cách xác minh có hai instance sống **đồng thời** thay vì chỉ có hai lần tạo Activity.
3. Thêm log `instanceTag` và các callback lifecycle, chuyển focus A ↔ B, resize và nhấn Back. Ghi **sự kiện thực tế**, không viết sẵn một chuỗi lifecycle cố định cho mọi OS.
4. Trong A nhập “Nội dung A”, trong B nhập “Nội dung B”. Kiểm tra draft hai cửa sổ độc lập; nêu nơi nên giữ state UI và nơi lưu dữ liệu đã commit.
5. Cho A lưu version 7 thành version 8, rồi B lưu với `expectedVersion = 7`. Dự đoán số hàng UPDATE của Room và nội dung còn lại. Đề xuất cách UI thông báo xung đột.
6. Viết unit test với fake hoặc integration test DAO cho hai lần save cạnh tranh. Giải thích vì sao test fake **chưa chứng minh** được việc màn hình chia đôi và lifecycle thật hoạt động.
7. Đóng cửa sổ B, giữ A; mô phỏng process death khi có thể; kiểm tra dữ liệu Room, saved state và WorkManager theo chính sách ứng dụng.
8. Giả sử ứng dụng có nhiều tài khoản và đồng bộ qua mạng: mô tả cách ngăn đọc cache trái quyền và tránh hai worker đồng bộ trùng cùng một thao tác.

### Gợi ý tự đối chiếu

| Câu hỏi | Kết quả mong đợi |
| --- | --- |
| Hai Activity có cùng process? | Có thể, trong cấu hình app thông thường; nhưng owner/lifecycle/ViewModel của từng Activity riêng. |
| Hai Activity luôn là hai cửa sổ? | Không. Cần task và multi-window phù hợp để chúng đồng thời hiển thị. |
| Hai ViewModel có dùng chung draft? | Không, trừ khi cố ý thiết kế chung; draft từng editor nên tách biệt. |
| Room dùng chung dữ liệu gì? | Bản ghi đã commit và version, thông qua repository/Flow. |
| Sau A lưu version 8 | B nếu dirty giữ draft riêng và nhận thông báo version thay đổi. |
| B lưu expectedVersion 7 | UPDATE có điều kiện thay đổi **0 hàng**; không ghi đè A. |
| Resize/chia đôi màn hình | Giao diện thích ứng, không mất nội dung, lifecycle được ghi nhận theo thiết bị. |
| Back ở B | Xử lý trong task/destination B, không tự pop navigation của A. |
| Process bị hủy | Room còn dữ liệu; ViewModel được tạo lại; nháp chỉ còn nếu có saved state/lưu bền theo chính sách. |
| Đồng bộ WorkManager | Không phụ thuộc cửa sổ còn sống; có chống trùng và kiểm tra tài khoản. |

**Kết luận:** kiểm thử nhiều cửa sổ không chỉ là xem hai giao diện nằm cạnh nhau. Cần kiểm tra **hai Activity instance và task thực**, vòng đời khi chuyển focus/resize, Back stack riêng và ranh giới state. Trong ứng dụng ghi chú Compose, hãy giữ bản nháp theo từng ViewModel, dữ liệu commit ở Room, dùng cập nhật có điều kiện version để tránh ghi đè và để WorkManager xử lý các việc nền bền vững. Khi kết hợp kiểm tra trên thiết bị với unit/integration test, bạn có thể xác nhận rằng nhiều cửa sổ cùng tồn tại **mà không làm mất dữ liệu hoặc nhầm lẫn trạng thái người dùng**.
