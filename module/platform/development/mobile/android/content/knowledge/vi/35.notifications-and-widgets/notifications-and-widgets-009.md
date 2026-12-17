# Kiểm tra widget khi dữ liệu đổi, tài khoản đổi hoặc tiến trình bị hủy

> **Học phần:** Thông báo và widget  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và luồng dữ liệu một chiều; Room lưu ghi chú; WorkManager đồng bộ offline và xử lý công việc nền; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài tập trung **kiểm thử tính nhất quán, quyền riêng tư và khả năng khôi phục của Android App Widget** qua ba thay đổi: **Room thay đổi, người dùng đổi tài khoản, tiến trình ứng dụng bị hủy**.

## 1. Tình huống xuyên suốt: hai widget, hai tài khoản, một launcher

Ứng dụng ghi chú có màn hình Compose, dữ liệu Room và widget trên màn hình chính:

- **Widget W101:** tóm tắt ghi chú được ghim; trước khi đổi tài khoản, đang thuộc **A**, ghi chú `N42`.
- **Widget W102:** đếm số ghi chú đang chờ đồng bộ; có cấu hình riêng và hiển thị số lượng theo tài khoản đang được xác thực.
- **Tài khoản A:** có ghi chú N42 tiêu đề “Kế hoạch A”, đang sửa offline thành “Kế hoạch A2”.
- **Tài khoản B:** có ghi chú mang cùng ID N42 nhưng nội dung “Báo cáo B”.
- Người dùng sửa A, đổi sang B rồi nhấn Home; sau đó Android có thể kết thúc tiến trình ứng dụng.
- Launcher vẫn có thể hiển thị **RemoteViews đã được gửi lần cuối** dù process ứng dụng không còn sống.

Ba câu hỏi để kiểm chứng:

1. **Dữ liệu đổi:** W101 có hiển thị đúng “Kế hoạch A2” theo chính sách, trong khi outbox vẫn pending? W102 có tính đúng số lệnh chưa ACK không?
2. **Tài khoản đổi:** Khi B hoạt động, widget cũ của A có lộ tiêu đề riêng tư, hay đọc nhầm B/N42 do trùng note ID?
3. **Tiến trình bị hủy:** Khi app được mở lại hoặc nhận update hợp lệ, widget có dựng lại trạng thái từ nguồn bền vững, không phụ thuộc ViewModel/coroutine cũ?

Các mã W101/W102, N42 và tên ghi chú là dữ liệu giả định dùng xuyên bài; **không phải ID hệ thống cố định**.

## 2. Kết quả cần đạt

Hoàn thành bài, bạn có thể:

- Giải thích tại sao **App Widget khác một màn hình Compose** và không có vòng đời ViewModel của Activity.
- Phân biệt dữ liệu gốc Room, phiên tài khoản, cấu hình của từng widget, trạng thái hiển thị và bản `RemoteViews` đang được launcher giữ.
- Kiểm tra đầy đủ các trigger cập nhật: **commit dữ liệu, sync ACK, đổi tài khoản, pin/xóa/resize widget, khởi tạo lại và restore**.
- Dùng `AppWidgetProvider`, `AppWidgetManager.updateAppWidget` hoặc Jetpack **Glance** `update/updateAll` đúng vai trò.
- Bảo vệ quyền riêng tư trong giai đoạn `Switching`, `SignedOut` và sau khi token/session hết hạn.
- Bảo đảm hai widget không dùng chung nhầm cấu hình hoặc `PendingIntent`.
- Đặt lịch refresh bằng WorkManager khi cần, nhưng không coi periodic work là tín hiệu dữ liệu luôn mới.
- Viết unit test cho state reducer, Room test cho account isolation và test thiết bị cho launcher/process death.
- Phân biệt **app bị kill bởi hệ thống** với **Force stop**, không kỳ vọng hai trường hợp có hành vi lập lịch giống nhau.
- Xây dựng checklist kiểm thử có bằng chứng: trạng thái DB, account, phiên, widget ID, ảnh chụp launcher và nhật ký đã lược bỏ dữ liệu nhạy cảm.

## 3. Android App Widget không chạy như một Composable của Activity

Widget được hiển thị bởi **host**, thường là launcher. Ứng dụng cung cấp nội dung qua `RemoteViews`; host có thể lưu và hiển thị bản nội dung cuối cùng được gửi. Nếu dùng Jetpack Glance, code trông giống Compose nhưng Glance **chuyển đổi thành RemoteViews** — nó không đơn giản là cùng cây Compose đang chạy trong Activity.

```mermaid
flowchart LR
    A["User sửa note trong Compose"] --> B["ViewModel / Repository"]
    B --> C["Room notes + outbox"]
    C --> D["Trigger cập nhật widget"]
    D --> E["AppWidgetProvider / Glance"]
    E --> F["RemoteViews"]
    F --> G["Launcher (host)"]
    B --> H["WorkManager sync"]
    H --> I["Backend ACK"]
    I --> C
    J["Session/Auth gate"] --> E
    K["Widget configuration (per ID)"] --> E
```

Ba lớp phải kiểm thử tách biệt:

| Lớp | Cần xác minh | Lỗi thường thấy |
|---|---|---|
| **Nguồn dữ liệu** | Room đã commit đúng note, pending, owner; session đúng. | DB đúng A nhưng query không lọc account. |
| **Bộ tạo giao diện widget** | State đúng được biến thành RemoteViews/Glance content. | Dùng StateFlow của màn A hoặc title cache cũ. |
| **Launcher/host** | Đã nhận và hiển thị bản update được yêu cầu. | DB mới nhưng launcher vẫn giữ RemoteViews cũ. |

**Quy tắc:** “Room đã đổi” **không** đồng nghĩa “widget tự đổi”. Nếu không có một đường phát cập nhật từ ứng dụng sang host, bản đã hiển thị có thể còn nguyên.

## 4. Khác biệt giữa notification và widget

Dù cùng nằm trong chương *Thông báo và widget*, hai tính năng có lifecycle và quyền khác nhau:

- **Notification** do ứng dụng gửi tới notification manager, thường được dùng cho thông tin sự kiện hoặc công việc đang tiến hành, tùy quyền thông báo và chính sách hệ điều hành.
- **App Widget** là một phần UI được host đặt trên launcher và cập nhật qua widget APIs.
- **Widget không tự cần quyền `POST_NOTIFICATIONS`** chỉ để cập nhật RemoteViews.
- Cho phép/không cho phép notification không phải điều kiện cho một widget phải đọc đúng dữ liệu Room.
- Không gửi notification mỗi khi widget cần cập nhật title; nó không thay thế `updateAppWidget` hay `Glance.update`.

Vì đây là dữ liệu ghi chú có thể nhạy cảm, hai bề mặt vẫn cần chính sách **ẩn nội dung trên màn hình khóa/launcher** riêng biệt. Widget nằm lâu trên màn hình chính; người cầm máy khác có thể nhìn thấy ngay cả khi ứng dụng không mở.

## 5. Xác định chính sách của từng widget trước khi viết test

Có hai lựa chọn sản phẩm thường gặp:

1. **FOLLOW_ACTIVE:** widget hiển thị thông tin của tài khoản đang đăng nhập; khi tài khoản đổi từ A sang B, nó chuyển sang dữ liệu B **chỉ sau khi phiên B hợp lệ**.
2. **PINNED_ACCOUNT:** widget được gắn vào A; khi B đăng nhập, widget **ẩn hoặc yêu cầu mở A** thay vì tự chuyển sang B.

Bài chọn:

- W101 dùng **PINNED_ACCOUNT(A)**, nhưng **chỉ hiển thị tiêu đề khi A là phiên active và người dùng đã cho phép xem trước nội dung trên launcher**.
- W102 dùng **FOLLOW_ACTIVE**, chỉ hiển thị số pending của account active; nếu `SignedOut` hoặc `Switching` thì hiển thị trạng thái trung tính.
- Mặc định **không hiện nội dung ghi chú nhạy cảm** nếu chưa có opt-in rõ ràng; tổng số pending cũng có thể là thông tin nhạy cảm trong một số sản phẩm.

| Tình huống | W101: ghim A | W102: theo active |
|---|---|---|
| Active A, cho phép preview | Tiêu đề note A/N42, có thể có nhãn “Chưa đồng bộ”. | Số pending của A. |
| Active B | “Mở tài khoản A để xem” / trạng thái khóa. | Pending count của B. |
| `Switching` | Ẩn mọi title; neutral. | “Đang chuyển tài khoản”. |
| `SignedOut` | “Đăng nhập để xem”. | “Đăng nhập để xem”. |
| Phiên A hết hạn | Không hiển thị title A cũ. | Không hiển thị số liệu A. |
| App process bị kill khi launcher còn view | Không được tự coi view đã bị xóa. | View cuối có thể tồn tại cho tới update tiếp theo. |

**Thực tế về bảo mật:** một bản preview riêng tư đã đưa sang launcher có thể còn hiển thị trong một khoảng thời gian sau khi user đổi account hoặc ứng dụng chết trước khi đẩy bản trung tính. Nếu yêu cầu **không bao giờ lộ**, đừng gửi dữ liệu nhạy cảm tới widget ngay từ đầu; chỉ hiển thị nội dung đã che, và mở Activity để xác thực.

## 6. Thiết kế nguồn sự thật: Room + Session + WidgetConfig

Không dùng Activity-scoped ViewModel làm nguồn duy nhất cho widget. AppWidgetProvider có thể được tạo khi Activity chưa mở; Android có thể kill process giữa hai lần cập nhật.

```text
Room:
  notes(accountId, noteId, title, localRevision, pendingSync, ...)
  sync_outbox(accountId, commandId, sequence, ...)
  widget_config(appWidgetId, mode, pinnedAccountId, pinnedNoteId, previewOptIn)
  session_gate(activeAccountId, generation, authState)

Bộ tạo state:
  đọc config theo appWidgetId
  kiểm session hợp lệ
  đọc note/pending đúng owner
  tạo WidgetDisplayState bất biến

Cơ chế push:
  xây RemoteViews hoặc Glance state
  gửi tới host qua widget APIs
```

Những giá trị cần phân biệt:

- `accountId`: owner của dữ liệu, không lấy từ một biến UI mutable sau khi coroutine đã suspend.
- `sessionGeneration`: thế hệ phiên, dùng từ chối dữ liệu A của phiên cũ sau A→B→A.
- `appWidgetId`: ID **một instance trên host**, không phải ID note.
- `localRevision`: phiên bản note trên thiết bị, tăng khi sửa local.
- `lastAckedSequence`/ACK metadata: bằng chứng lệnh đã được server xác nhận; không tự suy từ việc Worker trả success.

## 7. Một thiết bị có thể có nhiều instance của cùng loại widget

User có thể ghim hai widget giống nhau trên màn Home và cấu hình mỗi widget khác nhau. `AppWidgetProvider.onUpdate` nhận **mảng `appWidgetIds`**, có thể chỉ gồm một phần các instance.

Ví dụ:

```text
appWidgetId = 101
  mode = PINNED_ACCOUNT
  pinnedAccountId = A
  pinnedNoteId = N42

appWidgetId = 102
  mode = FOLLOW_ACTIVE
  pinnedAccountId = null
  pinnedNoteId = null
```

**Anti-pattern:**

```kotlin
// SAI: một biến singleton cho mọi instance.
var currentWidgetNoteId: String = "N42"
```

W101 và W102 có thể ghi đè lựa chọn của nhau. Cấu hình phải gắn **theo instance ID** hoặc theo Glance state ID tương ứng. Khi widget bị xóa cần dọn đúng instance, không xóa tất cả widget khác.

## 8. Mô hình trạng thái widget có thể kiểm thử thuần Kotlin

Tách **quyết định được phép hiển thị gì** khỏi Android view APIs:

```kotlin
enum class WidgetMode {
    FOLLOW_ACTIVE,
    PINNED_ACCOUNT
}

data class WidgetConfig(
    val appWidgetId: Int,
    val mode: WidgetMode,
    val pinnedAccountId: String?,
    val pinnedNoteId: String?,
    val allowPrivatePreview: Boolean
)

data class ActiveAccount(
    val accountId: String,
    val sessionGeneration: Long
)

data class WidgetNote(
    val accountId: String,
    val noteId: String,
    val title: String,
    val localRevision: Long,
    val pendingSync: Boolean
)

sealed interface WidgetDisplay {
    data object Locked : WidgetDisplay
    data object Unconfigured : WidgetDisplay
    data object Empty : WidgetDisplay

    data class Preview(
        val title: String,
        val pending: Boolean,
        val accountId: String,
        val sessionGeneration: Long
    ) : WidgetDisplay
}
```

Quy tắc quyết định:

```kotlin
fun decidePinnedWidget(
    config: WidgetConfig?,
    active: ActiveAccount?,
    note: WidgetNote?
): WidgetDisplay {
    if (config == null) return WidgetDisplay.Unconfigured
    if (active == null) return WidgetDisplay.Locked
    if (config.mode != WidgetMode.PINNED_ACCOUNT) {
        return WidgetDisplay.Unconfigured
    }

    val owner = config.pinnedAccountId
        ?: return WidgetDisplay.Unconfigured
    val noteId = config.pinnedNoteId
        ?: return WidgetDisplay.Unconfigured

    if (owner != active.accountId) return WidgetDisplay.Locked
    if (!config.allowPrivatePreview) return WidgetDisplay.Locked
    if (note == null) return WidgetDisplay.Empty

    if (note.accountId != owner || note.noteId != noteId) {
        return WidgetDisplay.Locked
    }

    return WidgetDisplay.Preview(
        title = note.title,
        pending = note.pendingSync,
        accountId = owner,
        sessionGeneration = active.sessionGeneration
    )
}
```

**Điểm mạnh:** unit test có thể chứng minh account B không bao giờ được dùng để render note của A, kể cả cùng `noteId=N42`. **Điểm chưa đủ:** hàm chỉ xử lý một snapshot đầu vào; repository, concurrency và việc host đã nhận `RemoteViews` vẫn cần test ở tầng riêng.

## 9. Chụp trạng thái widget nhất quán từ Room

Các dữ liệu nên được đọc trong một transaction nhất quán khi liên quan đến nhau:

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "widget_config",
    primaryKeys = ["appWidgetId"],
    indices = [Index(value = ["pinnedAccountId"])]
)
data class WidgetConfigEntity(
    val appWidgetId: Int,
    val mode: String,
    val pinnedAccountId: String?,
    val pinnedNoteId: String?,
    val allowPrivatePreview: Boolean
)
```

DAO ví dụ:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface WidgetConfigDao {
    @Query(
        "SELECT * FROM widget_config " +
        "WHERE appWidgetId = :id LIMIT 1"
    )
    suspend fun get(id: Int): WidgetConfigEntity?

    @Upsert
    suspend fun upsert(config: WidgetConfigEntity)

    @Query(
        "DELETE FROM widget_config WHERE appWidgetId = :id"
    )
    suspend fun delete(id: Int): Int
}
```

Một hàm repository giả định `AppDatabase` có DAO session/notes:

```kotlin
import androidx.room.withTransaction

suspend fun loadPinnedWidgetState(
    db: AppDatabase,
    widgetId: Int
): WidgetDisplay = db.withTransaction {
    val configEntity = db.widgetConfigDao().get(widgetId)
    val config = configEntity?.toDomain() // Hàm mapping của app.
    val gate = db.sessionGateDao().activeAccount()

    val note = if (
        config != null &&
        gate != null &&
        config.pinnedAccountId == gate.accountId
    ) {
        config.pinnedNoteId?.let { noteId ->
            db.notesDao().findByOwnerAndId(
                accountId = gate.accountId,
                noteId = noteId
            )?.toWidgetNote()
        }
    } else {
        null
    }

    decidePinnedWidget(config, gate, note)
}
```

`AppDatabase`, `activeAccount`, `toDomain` và `findByOwnerAndId` là các **contract cần triển khai**; đây là fragment kiến trúc, không phải file Kotlin độc lập có thể chạy ngay khi chưa có Room/DI. Quan trọng là query note phải có `WHERE accountId = :owner AND noteId = :id`, không chỉ note ID.

### Tại sao cần transaction?

Nếu đọc config của A, rồi user chuyển sang B, rồi đọc note và phát widget, có thể ghép các giá trị từ hai thời điểm. Transaction giúp snapshot Room nhất quán, nhưng vẫn phải kiểm tra **thế hệ phiên trước khi gửi tới host** để ngăn kết quả cũ hoàn tất sau khi tài khoản đổi.

## 10. Ba loại tín hiệu dữ liệu đổi

Không phải mọi “thay đổi” có cùng tác động lên widget:

| Thay đổi | Room cập nhật gì? | Widget nên hiển thị |
|---|---|---|
| User sửa title của A/N42 offline | `title` và `localRevision` tăng, outbox pending. | Title mới, nhãn “Đã lưu trên máy · Chờ đồng bộ”. |
| Worker gửi lệnh R1, server ACK hợp lệ | ACK metadata/outbox thay đổi. | Bỏ nhãn pending **chỉ khi** không còn lệnh chưa ACK cho note. |
| Server pull về B/N42 | Row thuộc B được merge đúng version. | Widget của B đổi khi B có quyền; widget ghim A không được đổi. |
| User xóa note đang ghim | Tombstone/outbox hoặc row bị xóa theo policy. | “Ghi chú không còn khả dụng”/Empty, không hiện title cache cũ. |
| App đổi folder/filter | Config widget theo instance đổi. | Render lại chính instance ấy. |
| User đổi preference ẩn preview | `allowPrivatePreview=false`. | Cần yêu cầu **neutral update** sớm, không chờ sync mạng. |

**Một edit được commit trong Room là dữ liệu đã lưu local**, khác việc server đã ACK. Widget không nên hiển thị “Đã đồng bộ” chỉ vì màn hình đã đóng hoặc WorkManager được enqueue.

## 11. Các đường cập nhật từ Room tới widget

```mermaid
flowchart TD
    A["Room note/outbox/config commit"] --> B["Repository phát yêu cầu refresh"]
    C["WorkManager sync nhận ACK"] --> D["Room transaction ACK"]
    D --> B
    E["User switch/logout"] --> F["Widget neutralize + session gate"]
    F --> B
    G["AppWidgetProvider.onUpdate"] --> B
    H["App restored / app open"] --> I["Reconciliation"]
    I --> B
    B --> J["Tính WidgetDisplay từ DB"]
    J --> K{"Session + owner/generation còn hợp lệ?"}
    K -->|Không| L["RemoteViews trung tính"]
    K -->|Có| M["RemoteViews từ state"]
    L --> N["AppWidgetManager / Glance update"]
    M --> N
    N --> O["Launcher host"]
```

Có thể sử dụng cả hai:

1. **Sự kiện trực tiếp từ repository sau commit** để refresh nhanh khi process đang sống.
2. **Reconciliation** qua lifecycle widget, app startup hoặc WorkManager để bù các khoảng trống do crash/process death.

Một collector `Room Flow` trong ViewModel **không tồn tại khi process đã chết**. Nó hữu ích cho UI Activity, nhưng không phải đường kích hoạt duy nhất để cập nhật widget.

## 12. AppWidgetProvider và callback lifecycle

`AppWidgetProvider` là một `BroadcastReceiver` chuyên cho App Widget:

| Callback | Ý nghĩa/thời điểm | Kiểm thử gì? |
|---|---|---|
| `onUpdate(context, manager, ids)` | Hệ thống yêu cầu cập nhật một số instance. | Xử lý đúng từng ID, không chạy I/O dài trong receiver. |
| `onEnabled(context)` | Instance đầu tiên của provider được thêm. | Khởi tạo cấu trúc toàn cục nếu cần, không nhầm với mỗi instance. |
| `onDisabled(context)` | Instance cuối cùng của provider bị xóa. | Dọn theo phạm vi provider, không xóa ghi chú. |
| `onDeleted(context, ids)` | Một/vài instance bị gỡ. | Xóa config của đúng ID. |
| `onAppWidgetOptionsChanged(...)` | Host thay kích thước/options. | Layout theo kích thước, không làm lộ title khi resize. |
| `onRestored(context, oldIds, newIds)` | Host restore widget từ backup. | Remap config cũ sang ID mới, tránh gắn nhầm owner. |

Những callback này là **trigger**, không phải bằng chứng rằng auth hợp lệ hoặc dữ liệu Room không còn pending. Một widget có thể được host yêu cầu update khi Activity chưa từng mở.

Tài liệu API chính thức: [AppWidgetProvider](https://developer.android.com/reference/android/appwidget/AppWidgetProvider).

## 13. Metadata widget, manifest và initial layout trung tính

Ví dụ dùng **RemoteViews classic** với provider riêng. Trong `AndroidManifest.xml`:

```xml
<application ...>
    <receiver
        android:name=".widgets.NotesWidgetProvider"
        android:exported="false">
        <intent-filter>
            <action
                android:name="android.appwidget.action.APPWIDGET_UPDATE" />
        </intent-filter>
        <meta-data
            android:name="android.appwidget.provider"
            android:resource="@xml/notes_widget_info" />
    </receiver>
</application>
```

Đây là cấu hình minh họa cho receiver chuyên widget nhận hệ thống gửi. Cần kiểm **merged manifest và hành vi launcher trên phiên bản Android của dự án**; tài liệu và sample widget có thể dùng cài đặt exported khác nhau theo contract. Không thêm custom action nhận từ bên ngoài vào receiver này mà không có mô hình quyền và xác thực.

`res/xml/notes_widget_info.xml`:

```xml
<appwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="90dp"
    android:updatePeriodMillis="0"
    android:initialLayout="@layout/widget_note"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
```

`res/layout/widget_note.xml` có thể dùng các view RemoteViews hỗ trợ:

```xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/widget_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="12dp">

    <TextView
        android:id="@+id/widget_title"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Mở ứng dụng để xem ghi chú"
        android:maxLines="2" />

    <TextView
        android:id="@+id/widget_status"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="Chưa tải dữ liệu" />
</LinearLayout>
```

**Tại sao neutral initial layout?** Khi host tạo widget nhưng app chưa render dữ liệu, hoặc quá trình khởi tạo thất bại, nó không nên có chuỗi hardcode chứa nội dung riêng tư của A. `updatePeriodMillis="0"` tắt lịch periodic nền tảng trong ví dụ; ứng dụng sẽ refresh theo sự kiện và WorkManager khi cần.

## 14. Provider không được tự chạy mạng nặng trong onUpdate

Một skeleton hợp lý:

```kotlin
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.Context
import android.widget.RemoteViews

class NotesWidgetProvider : AppWidgetProvider() {

    override fun onUpdate(
        context: Context,
        manager: AppWidgetManager,
        appWidgetIds: IntArray
    ) {
        // Cho mỗi instance một giao diện trung tính nhanh.
        appWidgetIds.forEach { id ->
            val neutral = RemoteViews(
                context.packageName,
                R.layout.widget_note
            ).apply {
                setTextViewText(
                    R.id.widget_title,
                    "Mở ứng dụng để xem ghi chú"
                )
                setTextViewText(
                    R.id.widget_status,
                    "Đang cập nhật"
                )
            }
            manager.updateAppWidget(id, neutral)
        }

        // Bàn giao công việc I/O và xác thực state cho Worker.
        WidgetRefreshJobs.enqueue(context)
    }
}
```

`WidgetRefreshJobs` là helper của ứng dụng, được xây ở phần dưới. Với ứng dụng cần riêng tư, tạo neutral view nhanh ngay trong receiver tránh phơi bày bản cũ trong khi chờ I/O. Dù vậy:

- Đẩy trung tính vào launcher **không có độ trễ bằng 0**; không thể bảo đảm xóa một khung hình đã thấy.
- `onUpdate` không nhất thiết được gọi ngay khi user logout; **logout phải chủ động gửi update trung tính**.
- Nên phân biệt callback do host yêu cầu với sự kiện người dùng sửa note, để không flicker quá thường xuyên.
- Không gọi network hoặc một transaction Room lớn ngay trong `onUpdate`; các callback receiver phải hoàn tất nhanh.

## 15. Xây RemoteViews từ state, không trực tiếp từ token hoặc DB entity

Tách bộ tạo view, tránh để lớp provider tự truy vấn mọi bảng:

```kotlin
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.RemoteViews

fun renderNoteWidget(
    context: Context,
    widgetId: Int,
    display: WidgetDisplay
): RemoteViews {
    val views = RemoteViews(
        context.packageName,
        R.layout.widget_note
    )

    when (display) {
        WidgetDisplay.Locked -> {
            views.setTextViewText(
                R.id.widget_title,
                "Đăng nhập để xem"
            )
            views.setTextViewText(R.id.widget_status, "")
        }
        WidgetDisplay.Unconfigured -> {
            views.setTextViewText(
                R.id.widget_title,
                "Thiết lập widget"
            )
            views.setTextViewText(R.id.widget_status, "")
        }
        WidgetDisplay.Empty -> {
            views.setTextViewText(
                R.id.widget_title,
                "Ghi chú không còn khả dụng"
            )
            views.setTextViewText(R.id.widget_status, "")
        }
        is WidgetDisplay.Preview -> {
            views.setTextViewText(
                R.id.widget_title,
                display.title.take(80)
            )
            views.setTextViewText(
                R.id.widget_status,
                if (display.pending) {
                    "Đã lưu trên máy · Chờ đồng bộ"
                } else {
                    "Không còn thay đổi chờ gửi"
                }
            )
        }
    }

    val open = Intent(
        context,
        MainActivity::class.java
    ).apply {
        action = Intent.ACTION_VIEW
        data = Uri.parse(
            "notes-widget://open/" + widgetId
        )
        putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, widgetId)
    }

    val pendingIntent = PendingIntent.getActivity(
        context,
        widgetId,
        open,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
    views.setOnClickPendingIntent(
        R.id.widget_root,
        pendingIntent
    )

    return views
}
```

`MainActivity` và tài nguyên layout/ID là các lớp, resource của project minh họa. Không đưa access token, raw note content không cần thiết, hoặc bearer credential vào `Intent`/`PendingIntent`. Khi mở Activity từ widget, **kiểm tra lại phiên và quyền đọc** trước khi điều hướng đến note.

Lý do dùng `widgetId` cả trong request code và URI data: hai PendingIntent có extras khác nhau **vẫn có thể được coi là cùng identity** nếu các trường dùng để so khớp của Intent giống nhau. Không chỉ thay `putExtra` để phân biệt hai widget.

## 16. Đừng trộn dữ liệu A và B khi xây RemoteViews

Hãy giả sử callback lấy response từ Room như sau:

```kotlin
// SAI: chỉ dựa vào noteId, hoặc lấy current account sau suspend.
val note = notesDao.getById("N42")
val account = sessionController.currentAccountId
val title = note.title
```

Khi A/N42 và B/N42 cùng tồn tại, query đầu có thể trả sai owner. Nếu session đổi trong lúc suspending, dữ liệu có thể từ A nhưng được xử lý như B.

**Cách đúng:**

1. Đọc `widget_config` theo `appWidgetId`.
2. Đọc session gate đã xác minh (account + generation).
3. Chọn owner theo policy widget: ghim A hoặc theo active.
4. Query `WHERE accountId=:owner AND noteId=:noteId`.
5. Tạo `WidgetDisplay` **không có private data** nếu owner/generation không hợp lệ.
6. Trước lúc gửi RemoteViews, kiểm tra lại generation/owner và điều phối các thao tác publish theo thứ tự.

Nếu không còn tin cậy khả năng xóa preview kịp thời trên launcher, dùng cấu hình **không hiển thị private title** mặc định. Đây là phòng vệ mạnh hơn bất kỳ lời hứa cập nhật nhanh nào.

## 17. Chặn worker cũ phát nội dung A sau logout

Một race:

```mermaid
sequenceDiagram
    participant W as WidgetRefreshWorker
    participant DB as Room/session gate
    participant S as SessionController
    participant HOST as Launcher
    W->>DB: Đọc title A, generation 41
    S->>DB: Chuyển sang B, generation 42
    S->>HOST: Đẩy view trung tính
    W->>HOST: Đẩy view A cũ (NGUY HIỂM)
```

**Tầng phòng vệ nên có:**

- Mỗi snapshot private mang `ownerAccountId` và `sessionGeneration`.
- Worker **recheck gate ngay trước publish**.
- Mọi đường publish (UI event, Worker, provider) đi qua **một coordinator** trong process, có trình tự/đồng bộ và quy tắc epoch.
- Khi switch, tăng thế hệ phiên bền vững và yêu cầu hiển thị trung tính; không chỉ cancel coroutine.
- Nếu có nhiều process/host update tác động chéo, cần thiết kế phối hợp chặt hơn; Mutex trong một process **không** bảo đảm khóa giữa các process.
- Kiểm thử cả thứ tự Worker trước switch và Worker sau switch.
- Trong trường hợp đòi mức riêng tư rất cao, **không render private title lên widget** để tránh rủi ro các pixel đã được phát trước revoke.

Đừng suy rằng một lệnh `cancelWorkById` tự “thu hồi” RemoteViews A đã được gửi trước đó. Launcher giữ bản view đã nhận cho tới khi có update mới.

## 18. Publisher điều phối update theo widget ID

Một skeleton mô tả đường publish tập trung:

```kotlin
import android.appwidget.AppWidgetManager
import android.content.ComponentName
import android.content.Context
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

interface WidgetSnapshotRepository {
    suspend fun loadFor(widgetId: Int): WidgetDisplay
    suspend fun stillAllowed(display: WidgetDisplay): Boolean
}

class WidgetPublisher(
    private val manager: AppWidgetManager,
    private val repository: WidgetSnapshotRepository
) {
    private val publishLock = Mutex()

    suspend fun publishOne(context: Context, id: Int) {
        publishLock.withLock {
            val original = repository.loadFor(id)
            val safe = if (
                repository.stillAllowed(original)
            ) {
                original
            } else {
                WidgetDisplay.Locked
            }
            manager.updateAppWidget(
                id,
                renderNoteWidget(context, id, safe)
            )
        }
    }

    suspend fun publishAll(context: Context) {
        val ids = manager.getAppWidgetIds(
            ComponentName(
                context,
                NotesWidgetProvider::class.java
            )
        )
        ids.forEach { publishOne(context, it) }
    }
}
```

**Giới hạn quan trọng:** `stillAllowed` phải đối chiếu account, generation, permission preview và phiên thực, không chỉ trả `true` cho mọi trạng thái. Một `Mutex` như trên chỉ serialize các lệnh **qua cùng một instance/process**. Để bảo vệ chuỗi **logout → invalidate gate → neutralize** khỏi race với publish, transition và publish phải dùng **chung cơ chế điều phối**, không được cho một đường update khác bỏ qua coordinator.

Vì AppWidgetManager là API hệ thống và launcher là host khác process, **không có transaction nguyên tử giữa Room và pixels launcher**. Test cần quan sát những race thực tế; với dữ liệu nhạy cảm không thể chấp nhận cửa sổ lộ, hãy dùng placeholder riêng tư thay vì preview.

## 19. Cập nhật khi note thay đổi: sau commit chứ không trước

Một repository lưu note offline:

```kotlin
suspend fun saveNoteAndRequestWidgetUpdate(
    draft: NoteDraft,
    db: AppDatabase,
    widgets: WidgetRefreshRequester
) {
    db.withTransaction {
        db.notesDao().saveLocalEdit(draft)
        db.outboxDao().enqueueFrozenCommand(draft)
    }

    // Đến đây state local đã commit.
    widgets.requestRefresh()
}
```

`NoteDraft`, `saveLocalEdit`, `enqueueFrozenCommand` và `WidgetRefreshRequester` là contract của ứng dụng. Đừng xem đây là Kotlin file hoàn chỉnh khi chưa định nghĩa DB/DAO và inject dependencies.

**Vì sao phải gọi sau transaction?** Nếu phát refresh trước commit, worker/publisher có thể đọc title cũ. Trình tự đúng: commit → request refresh → widget đọc lại nguồn sự thật.

**Một lỗ hổng khác:** process có thể chết **sau Room commit nhưng trước request refresh**. Vì vậy cần đường bù: widget `onUpdate`, app startup, WorkManager reconciliation hoặc các điểm nhận sự kiện phù hợp. Việc gọi refresh sau commit giúp nhanh nhưng không tạo được transaction phân tán với host.

## 20. WorkManager làm lớp bù — không phải cách cập nhật UI mỗi lần gõ

Ví dụ coalesce các yêu cầu refresh vào một work:

```kotlin
import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

object WidgetRefreshJobs {
    fun enqueue(context: Context) {
        val work =
            OneTimeWorkRequestBuilder<WidgetRefreshWorker>()
                .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "refresh_notes_widgets",
            ExistingWorkPolicy.REPLACE,
            work
        )
    }
}
```

**Cố ý không đặt `NetworkType.CONNECTED`**: render dữ liệu Room local không cần Internet. Khi đang offline, widget vẫn phải phản ánh note đã lưu local và `pendingSync`. WorkManager chỉ lấy title từ Room, không cần tự fetch server để vẽ.

Ví dụ Worker:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

interface WidgetServices {
    val widgetPublisher: WidgetPublisher
    val widgetPublisherStateReader: WidgetStateReader
}

interface WidgetStateReader {
    suspend fun loadSafeFor(appWidgetId: Int): WidgetDisplay
}

class WidgetRefreshWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val services =
            applicationContext as WidgetServices

        return try {
            services.widgetPublisher.publishAll(
                applicationContext
            )
            Result.success()
        } catch (e: java.io.IOException) {
            Result.retry()
        }
    }
}
```

Đây là một **skeleton có giả định Application implements WidgetServices**. Trong dự án thực, các lỗi Room/host cần được phân loại; không retry vô hạn mọi `SecurityException`/`IllegalArgumentException`. Có thể đưa dependency qua DI/WorkerFactory. Không làm network dài chỉ để widget kịp cập nhật.

### Lựa chọn REPLACE có đánh đổi

`REPLACE` hủy yêu cầu refresh cũ chưa xong rồi thay bằng request mới. Cách này hữu ích để **cập nhật từ state Room mới nhất** nhưng nếu có hàng chục edit liên tục, worker có thể bị hủy/lên lịch quá nhiều. Cần **debounce/coalesce** và kiểm xem current snapshot còn hợp lệ trước publish. Nếu dùng `KEEP`, chú ý khoảng đua khi work cũ sắp kết thúc mà request mới bị bỏ qua; phải có reconciliation.

Không cho một request refresh bị hủy đánh dấu dữ liệu ghi chú đã sync: đó là hai công việc khác nhau.

## 21. Không dùng periodic work làm bảo đảm cập nhật tức thời

Các con số quan trọng:

- `AppWidgetProviderInfo.updatePeriodMillis` của cơ chế widget có giới hạn định kỳ tối thiểu **30 phút**; đặt `0` để vô hiệu periodic của provider.
- `PeriodicWorkRequest` của WorkManager có khoảng lặp tối thiểu **15 phút**, nhưng không bảo đảm chạy đúng mỗi 15 phút.
- Doze, pin, standby buckets và chính sách hệ điều hành có thể trì hoãn cả hai cách.

**Bài toán local edit:** người dùng sửa title và muốn launcher phản ánh sớm. Trigger trực tiếp sau commit kết hợp refresh có kiểm soát là hợp lý hơn chỉ đợi chu kỳ.

**Bài toán reconciliation:** khi tiến trình chết trước trigger refresh hoặc host cần tái tạo, periodic work **best effort** có thể là lớp dự phòng, không là chứng cứ dữ liệu đã cập nhật chính xác theo SLA từng giây.

Tham khảo: [Android — Advanced widget updates](https://developer.android.com/develop/ui/views/appwidgets/advanced).

## 22. Jetpack Glance: Compose-like nhưng không phải Compose màn hình

Nếu dự án đã dùng Jetpack Compose, **Glance** giúp viết App Widget bằng Kotlin theo cú pháp Compose-like, nhưng nó có tập component/semantics riêng và vẫn tạo RemoteViews cho launcher.

Ví dụ Glance tối giản:

```kotlin
import android.content.Context
import androidx.glance.GlanceId
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.provideContent
import androidx.glance.layout.Column
import androidx.glance.text.Text
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class NotesGlanceWidget : GlanceAppWidget() {

    override suspend fun provideGlance(
        context: Context,
        id: GlanceId
    ) {
        val appWidgetId =
            GlanceAppWidgetManager(context).getAppWidgetId(id)

        val services =
            context.applicationContext as WidgetServices

        val state = withContext(Dispatchers.IO) {
            services.widgetPublisherStateReader
                .loadSafeFor(appWidgetId)
        }

        provideContent {
            Column {
                when (state) {
                    is WidgetDisplay.Preview ->
                        Text(state.title)
                    WidgetDisplay.Locked ->
                        Text("Đăng nhập để xem")
                    WidgetDisplay.Unconfigured ->
                        Text("Thiết lập widget")
                    WidgetDisplay.Empty ->
                        Text("Không có ghi chú")
                }
            }
        }
    }
}

class NotesGlanceReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget =
        NotesGlanceWidget()
}
```

**Đây là fragment thiết kế:** ứng dụng phải triển khai và inject `WidgetStateReader`, có kiểm tra owner/generation trước khi trả state. Ví dụ Glance và RemoteViews classic là **hai nhánh triển khai tùy chọn**: chọn một làm cơ sở cho widget thực tế, không để cả hai receivers quản lý cùng một instance.

Các điểm quan trọng:

- `provideGlance` có thể được gọi khi Activity chưa tạo; không lấy Activity-scoped ViewModel ở đây.
- Đọc Room/định danh owner trên dispatcher thích hợp; không làm blocking I/O nặng trong code vẽ.
- Glance `Text` không phải `androidx.compose.material3.Text`.
- Nếu session thay đổi trong lúc Glance tạo UI, cần chính sách refresh/guard như classic widget.
- Nếu user không cho phép preview private title, render dạng neutral ngay từ state reader, không dựa vào việc Glance tự ẩn.

Tham khảo: [Create an app widget with Glance](https://developer.android.com/develop/ui/compose/glance/create-app-widget).

## 23. Glance update/updateAll và state persistence

Có hai thứ khác nhau:

1. **Lưu state Glance/Preferences DataStore** dùng cho một widget.
2. **Yêu cầu Glance tái tạo RemoteViews** và gửi lên host.

Sau khi thay state bằng `updateAppWidgetState`, Glance **không mặc nhiên push nội dung mới chỉ vì state được ghi**. Cần `update(context, glanceId)` hoặc `updateAll(context)` theo trường hợp.

```kotlin
import android.content.Context
import androidx.glance.appwidget.updateAll

suspend fun refreshAllGlanceWidgets(context: Context) {
    NotesGlanceWidget().updateAll(context)
}
```

Nếu cần chỉ W101:

```kotlin
import androidx.glance.appwidget.GlanceAppWidgetManager

suspend fun refreshOneGlanceWidget(
    context: Context,
    appWidgetId: Int
) {
    val glanceId =
        GlanceAppWidgetManager(context)
            .getGlanceIdBy(appWidgetId)

    NotesGlanceWidget().update(context, glanceId)
}
```

Khi app đang sống, có thể cập nhật sau commit Room hoặc sự kiện user. Khi đang chạy một `CoroutineWorker`, có thể gọi suspend `updateAll` sau khi transaction sync/refresh hợp lệ. **Không giả định một Flow được observe trong Activity còn hoạt động sau process death** để tự gọi Glance.

Một lưu ý về ID: Glance có `GlanceId` quản lý theo widget framework. `appWidgetId` được dùng khi cần liên kết với AppWidgetManager/legacy configuration; nếu ứng dụng lưu data theo Glance state, nên thiết kế key identity bền vững và xử lý restore/remap thay vì phụ thuộc tùy tiện vào một số nguyên xuyên mọi lần khôi phục.

Tham khảo: [Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget).

## 24. Test W101 và W102 khi Room đổi

Giả định DB ban đầu:

| Widget | Session | Dữ liệu | Kỳ vọng |
|---|---|---|---|
| W101 | Active A/gen41 | A/N42 = “Kế hoạch A”, pending=false | Nếu opt-in preview: title A và không có pending. |
| W102 | Active A/gen41 | A có 0 command pending | “0 đang chờ” theo policy. |

Các bước:

1. Mở app A, pin W101/W102, kiểm tra và ghi nhận ảnh launcher baseline.
2. Mở editor, sửa A/N42 thành “Kế hoạch A2”; Room transaction lưu note và outbox command R1.
3. Trước khi mạng kết nối, kiểm `notes` và `sync_outbox`: `localRevision` tăng, R1 pending.
4. Đợi đường request widget refresh chạy theo app architecture; launcher W101 phải hiển thị **A2** nếu cho phép preview; W102 phản ánh số pending A.
5. Cho fake API ACK R1; Room cập nhật metadata và xóa/đánh dấu lệnh đúng phiên.
6. Widget refresh lại; W101 giữ A2 nhưng không còn nhãn pending, W102 giảm số lệnh đang chờ.
7. Thử dữ liệu B/N42 thay đổi: W101 ghim A **không** bị đổi thành B/N42.

**Chú ý:** dữ liệu “Đã lưu trên máy” có thể khác “Đã đồng bộ”; widget phải đọc outbox/ACK, không dựa vào NetworkType.CONNECTED hoặc WorkInfo.SUCCEEDED để suy trạng thái server.

## 25. Test đổi tài khoản: A → B → A

Đây là nhóm test dễ phát hiện rò dữ liệu:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Session/Auth
    participant DB as Room
    participant P as Widget Publisher
    participant H as Launcher
    U->>S: Active A/gen41
    P->>H: W101 preview A (nếu opt-in)
    U->>S: Chuyển sang B
    S->>S: Switching: khóa UI private
    S->>DB: Invalidate A/gen41, tăng generation
    S->>P: Yêu cầu neutralize mọi widget có private data
    P->>H: W101 Locked, W102 Neutral
    S->>DB: Active B/gen43
    P->>DB: Đọc snapshot B đúng owner
    P->>H: W101 vẫn Locked, W102 dùng B
    U->>S: Đăng nhập lại A/gen44
    P->>DB: Đọc lại state A/gen44
    P->>H: Cho phép preview mới nếu policy hợp lệ
```

Assertions:

- Trong `Switching`, app không giữ private title A trên widget do **đường update mới** phát ra.
- W101 ghim A không tự hiển thị nội dung B/N42.
- W102 theo active không giữ count A sau khi refresh cho B.
- Response từ worker A/gen41 đến muộn không thể tạo preview A trên phiên B hoặc A/gen44.
- Quay lại A không dùng “generation 41” của cache cũ.
- Không gắn credential A vào PendingIntent hoặc `AppWidgetManager` extras.
- Nếu B chưa từng đăng nhập hợp lệ, không lấy Room A như dữ liệu fallback.
- Kiểm ảnh launcher thực, không chỉ unit state.

**Hạn chế về thời điểm:** launcher có thể đang giữ view cũ trước khi update trung tính được xử lý. Một test không được kết luận **bảo mật tuyệt đối** chỉ vì sau 2 giây widget đã khóa. Nếu nội dung không được phép thoáng hiện, giải pháp kiến trúc là **luôn che** nội dung nhạy cảm trên widget.

## 26. Test khi process bị Android kết thúc

Một test thực tế phân biệt các bước:

1. Pin W101/W102, tạo dữ liệu Room và ghi trạng thái config theo widget ID.
2. Đưa app về Home để process có thể thành background; chụp launcher đang hiển thị.
3. Trong môi trường test, cho Android kết thúc process ứng dụng hoặc mô phỏng bằng công cụ thích hợp.
4. Quan sát launcher: bản view cuối **có thể tiếp tục hiển thị**; không xem đó là bằng chứng app đang chạy.
5. Khởi chạy lại app hoặc gây một update hợp lệ qua widget host, kiểm provider/repository có thể đọc config từ Room mà không cần Activity đã khởi tạo.
6. Xác minh note, owner, outbox vẫn còn; widget rebuild đúng state và không đòi tạo lại một singleton ViewModel cũ.
7. Gây một sự kiện ACK/đổi account sau restart, kiểm widget nhận update mới.

**Không dùng “Force stop” để thay thế mọi test process death**: app bị force-stop có trạng thái stopped và nhiều broadcast/job không được phép đánh thức nó cho tới khi được khởi chạy lại theo điều kiện hệ thống. Điều này khác việc Android kill process do thiếu bộ nhớ.

### Ví dụ công cụ Android Debug Bridge (ADB)

```bash
# Chạy trên thiết bị/emulator test do bạn kiểm soát.
# Đưa app về nền trước khi thử:
adb shell input keyevent KEYCODE_HOME

# Yêu cầu hệ thống kill process app đang ở nền, nếu có:
adb shell am kill com.example.notes

# Kiểm tra lại package/process theo môi trường kiểm thử.
adb shell pidof com.example.notes

# KHÁC với kill process:
# adb shell am force-stop com.example.notes
```

`am kill` không phải lúc nào cũng giết được process khi nó đang ở trạng thái foreground/được bảo vệ. Cần xác nhận PID thay đổi hoặc process thực sự không còn trước khi kết luận test process death. `force-stop` được thử như **ca riêng** và không đòi widget update nền ngay sau đó.

## 27. Launcher có thể giữ RemoteViews cũ: kiểm tra quyền riêng tư thực tế

Giả sử A đã bật “Hiển thị tiêu đề” và W101 đang hiển thị “Kế hoạch A2”. Sau đó người dùng đăng xuất:

- Activity có thể bị đóng.
- Token có thể đã bị xóa.
- Room có thể đã bị dọn.
- **Launcher vẫn có thể đang giữ bản RemoteViews cuối**.

Việc xóa hàng Room **không** tự làm mất các pixel đã gửi sang host.

### Chính sách bảo vệ hợp lý

- Mặc định chỉ hiển thị “Mở ứng dụng để xem” hoặc dữ liệu không nhạy cảm.
- Cho preview title bằng opt-in rõ, giải thích launcher có thể hiện nội dung ngay cả khi app khóa.
- Khi logout/switch, gửi **neutral RemoteViews** qua đường trực tiếp ngắn nhất mà app có thể dùng.
- Thay auth/session gate trước khi bất kỳ request mới nào được phép render private data.
- Sau restart/reconciliation, không trả dữ liệu của tài khoản đã logout.
- Không log title hoặc token vào debug widget state, crash analytics hoặc telemetry.
- Nếu sản phẩm có yêu cầu bí mật nghiêm ngặt, **cấm preview riêng tư trên widget**, không trông chờ việc xóa host cache luôn kịp thời.

**Mấu chốt:** widget là một bề mặt hiển thị **ngoài Activity**; auth gate ở app phải đi kèm chính sách **dữ liệu nào từng được đưa sang launcher**.

## 28. Widget bị xóa, thay ID hoặc được restore từ backup

`appWidgetId` được cấp cho một instance trên host và **không phải định danh vĩnh viễn xuyên restore**.

Khi người dùng xóa W101:

- `onDeleted(context, intArrayOf(101))` có thể được gọi.
- App dọn `widget_config(101)` và state tương ứng; không xóa `notes(A,N42)` hoặc outbox.
- W102 vẫn phải hoạt động.

Khi widget được restore:

- `onRestored(context, oldWidgetIds, newWidgetIds)` cho biết cặp ID cũ/mới.
- Nếu cấu hình thuộc backup được giữ, cần **remap 101 cũ sang ID mới đúng cặp**.
- Nếu không thể xác minh owner/session/permission preview trên thiết bị phục hồi, hiển thị **Unconfigured/Locked**, không dùng token/cấu hình auth cũ để hiển thị private title.
- `onUpdate` có thể tiếp theo; state/DI phải sẵn sàng từ một process vừa được tạo.

Pseudocode an toàn:

```kotlin
fun remapRestoredWidgetIds(
    oldIds: IntArray,
    newIds: IntArray
): List<Pair<Int, Int>> {
    require(oldIds.size == newIds.size)
    return oldIds.indices.map { i ->
        oldIds[i] to newIds[i]
    }
}
```

Việc di chuyển record trong Room phải dùng **transaction**, giải quyết va chạm ID mới và revalidate session. Đừng copy token user/credential sang widget restored chỉ vì `oldId` khớp.

## 29. Click widget và PendingIntent cũng phải qua account gate

Người dùng nhấn W101 ghim A khi account B active. Hành vi mong đợi là mở app ở màn **chọn tài khoản/xác thực**, không mở thẳng editor B/N42.

```mermaid
flowchart TD
    A["Tap W101"] --> B["PendingIntent explicit MainActivity"]
    B --> C["Đọc appWidgetId từ intent"]
    C --> D["Đọc config 101 trong Room"]
    D --> E{"Phiên đã xác thực có quyền với owner?"}
    E -->|Không| F["Màn đăng nhập / chọn tài khoản"]
    E -->|Có| G["Mở đúng note theo accountId + noteId"]
```

Không tin `accountId`/`noteId` từ Intent extras do nguồn ngoài cung cấp là bằng chứng quyền. Navigation guard phải đọc session thật và xác minh owner. Với notification/widget cũ còn lưu trên hệ thống, user có thể nhấn sau logout nên quyền luôn được kiểm lại tại **thời điểm action**.

Khi update PendingIntent:

- Dùng component explicit.
- Dùng `FLAG_IMMUTABLE` khi sender không cần thay đổi intent.
- Tránh identity collision giữa nhiều widget bằng request code/data khác nhau.
- Không đưa token/secret vào URI hoặc extras.
- Thử trường hợp W101 và W102 bị tap liên tiếp sau switch A→B.

## 30. Bộ đếm pending cần đọc đúng nguồn

W102 là widget “Số ghi chú cần đồng bộ”. Đừng tính số từ cache danh sách màn hình A hoặc số lần enqueue WorkManager.

Ví dụ DAO:

```kotlin
@Dao
interface PendingCountDao {
    @Query(
        "SELECT COUNT(*) FROM sync_outbox " +
        "WHERE accountId = :accountId " +
        "AND state IN ('PENDING', 'RETRYABLE')"
    )
    suspend fun pendingCommandCount(accountId: String): Int
}
```

**Giải thích:** ví dụ đếm số **command chưa ACK**, không phải số note distinct. Nếu một note có hai lệnh R1/R2 pending, result bằng 2; nếu sản phẩm muốn “số ghi chú chưa đồng bộ”, phải đếm `DISTINCT noteId` theo account và trạng thái thực. Tên hiển thị phải nói rõ cái gì được đếm.

Khi Worker gọi HTTP, mất response sau server commit:

- Không đánh dấu outbox ACK giả.
- W102 vẫn có pending tới khi đối soát thành công.
- Khi account đổi B, dùng đúng count B, không lộ count A.
- Khi offline, không hiển thị “Lỗi dữ liệu” chỉ vì không có mạng; Room pending là trạng thái hợp lệ.

## 31. Unit test cho state reducer

Ví dụ JUnit kiểm các bất biến quan trọng:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class WidgetDisplayTest {
    private val aWidget = WidgetConfig(
        appWidgetId = 101,
        mode = WidgetMode.PINNED_ACCOUNT,
        pinnedAccountId = "A",
        pinnedNoteId = "N42",
        allowPrivatePreview = true
    )

    private val noteA = WidgetNote(
        accountId = "A",
        noteId = "N42",
        title = "Kế hoạch A2",
        localRevision = 2L,
        pendingSync = true
    )

    @Test
    fun sameOwnerActiveShowsPendingLocalTitle() {
        val state = decidePinnedWidget(
            aWidget,
            ActiveAccount("A", 41L),
            noteA
        )
        assertTrue(state is WidgetDisplay.Preview)
        val preview = state as WidgetDisplay.Preview
        assertEquals(
            "Kế hoạch A2",
            preview.title
        )
        assertTrue(preview.pending)
    }

    @Test
    fun changingToBMustLockWidgetPinnedToA() {
        val state = decidePinnedWidget(
            aWidget,
            ActiveAccount("B", 42L),
            noteA
        )
        assertEquals(WidgetDisplay.Locked, state)
    }

    @Test
    fun noPermissionToPreviewMustLockEvenForA() {
        val noPreview = aWidget.copy(
            allowPrivatePreview = false
        )
        assertEquals(
            WidgetDisplay.Locked,
            decidePinnedWidget(
                noPreview,
                ActiveAccount("A", 41L),
                noteA
            )
        )
    }

    @Test
    fun duplicateNoteIdFromBMustNeverAppearAsA() {
        val noteB = noteA.copy(
            accountId = "B",
            title = "Báo cáo B"
        )
        assertEquals(
            WidgetDisplay.Locked,
            decidePinnedWidget(
                aWidget,
                ActiveAccount("A", 41L),
                noteB
            )
        )
    }
}
```

Các test này kiểm **logic dữ liệu**, không chứng minh launcher thực đã cập nhật. Một unit test pass không bảo đảm một `RemoteViews` cũ không còn trên màn hình sau logout.

## 32. Room integration test: hai account cùng noteId

Dùng Room in-memory test với hai row cùng `noteId=N42`:

```text
GIVEN notes:
  A / N42 / "Kế hoạch A2" / pending=true
  B / N42 / "Báo cáo B" / pending=false

AND widget_config:
  101 / PINNED_ACCOUNT / A / N42 / preview=true
  102 / FOLLOW_ACTIVE

AND session_gate = Active(A,41)

WHEN loadPinnedWidgetState(db, 101)
THEN preview title="Kế hoạch A2", pending=true

WHEN session_gate chuyển Active(B,42)
THEN loadPinnedWidgetState(db, 101)=Locked

WHEN update title của B/N42
THEN kết quả widget 101 vẫn Locked

WHEN chuyển SignedOut
THEN mọi widget có private data trở về neutral
```

Test thêm:

- `notesDao.findByOwnerAndId("A","N42")` không trả B.
- Delete/config cleanup 101 không xóa config 102.
- WorkManager ACK của A sau switch không tạo preview A dưới B.
- Transaction gate và widget snapshot phản ánh một trạng thái logic nhất quán.
- File-backed DB khởi tạo lại vẫn đọc đúng `widget_config` và outbox sau process death.

**Không chỉ dùng fake list filter để chứng minh SQL**. Test DAO trên SQLite/Room thật giúp phát hiện query thiếu `WHERE accountId`.

## 33. Test publisher và Glance bằng fake host

Tách `WidgetSnapshotRepository` khỏi `AppWidgetManager` để test:

- `loadFor(101)` trả Preview A/gen41.
- Đổi gate sang B/gen42 trước `stillAllowed`.
- Publisher phải gửi **Locked**, không gửi A.
- `loadFor(102)` trả B count mà không làm W101 thay đổi.
- Nhiều request refresh liên tiếp được coalesce hoặc publish theo thứ tự phù hợp.
- Với `updateAll` của Glance, kiểm rằng repository không đọc tài khoản mutable khác sau suspending.
- Đổi preference privacy thành false phải tạo một push neutral, không chỉ sửa state trong DataStore.

Có thể dùng một wrapper:

```kotlin
interface WidgetHostPort {
    fun publish(id: Int, state: WidgetDisplay)
}

class FakeWidgetHost : WidgetHostPort {
    val published =
        mutableListOf<Pair<Int, WidgetDisplay>>()

    override fun publish(id: Int, state: WidgetDisplay) {
        published += id to state
    }
}
```

Wrapper này cho phép assertion ở tầng logic và đo **state được yêu cầu push**. Sau đó cần **instrumentation test launcher/host** để xác nhận RemoteViews thực có thể được gửi, xử lý và hiển thị.

Nếu dùng `GlanceAppWidget.compose` để test content, lưu ý Compose-like Glance có constraints riêng; phần render thuần Kotlin vẫn nên được test độc lập với framework.

## 34. Test trên launcher thật: điều gì cần quan sát?

Một test UI thông thường mở Activity và kiểm `composeTestRule` **không tự kiểm launcher widget**, vì widget nằm ngoài cây Compose của ứng dụng.

Thử nghiệm ngoài thực tế:

1. Cài app bản debug có dữ liệu test không nhạy cảm.
2. Thêm widget từ widget picker trên ít nhất một launcher phổ biến và một launcher/OEM khác khi có thể.
3. Kiểm tạo W101/W102, config ban đầu, layout nhỏ/lớn, chuyển chiều màn hình.
4. Dùng test action edit note/offline/sync ACK và xác minh văn bản/badge widget thực.
5. Chuyển account, logout, xóa/restore widget, quay về Home nhiều lần.
6. Đưa app về nền và kill process, xác minh launcher không bị crash/mất widget.
7. Kiểm tap widget bằng PendingIntent đúng instance và đúng account.
8. Ghi timestamp của commit, lần yêu cầu update và thời điểm host đổi để phân biệt lỗi *data pipeline* với *scheduler/launcher*.
9. Không lưu ảnh screenshot chứa ghi chú thật vào log công khai.
10. Chỉ kết luận sự kiện đã tới host khi có bằng chứng quan sát được, không suy từ `enqueueUniqueWork`.

**Khác biệt OEM:** launcher có thể delay/update throttling, cache ảnh, hỗ trợ resize/collection khác nhau. Một test trên emulator không khẳng định mọi launcher xử lý giống nhau.

## 35. Ma trận kiểm thử theo sự kiện

| ID | Điều kiện | Sự kiện | Bất biến cần kiểm |
|---|---|---|---|
| T01 | A active, W101 preview bật | Sửa A/N42 offline | W101 hiển thị title local mới sau refresh; pending đúng. |
| T02 | A active, W102 | Tạo 2 command pending | Count A theo định nghĩa sản phẩm, không lấy B. |
| T03 | A active | Worker HTTP timeout | Pending còn, widget không báo đã sync. |
| T04 | A active | Server ACK hợp lệ | Pending giảm sau Room commit, widget được refresh. |
| T05 | A active, preview off | Sửa note | W101 vẫn neutral, không lộ title. |
| T06 | A→B | B có N42 cùng ID | W101 không hiển thị “Báo cáo B”. |
| T07 | A→B | Worker A/gen41 trả muộn | W101 không bị đẩy lại preview A sau trung tính. |
| T08 | A→B→A | Gen41 cũ trả khi A/gen44 mới active | Từ chối state cũ theo generation. |
| T09 | SignedOut | Home còn widget | Chỉ neutral trên các update mới; kiểm residual view thực. |
| T10 | B active, W102 follow | B có 3 pending, A có 9 | W102 sau refresh hiển thị số của B, không của A. |
| T11 | Hai widget cùng provider | Xóa W101 | Cấu hình W102 còn, note/outbox không bị xóa. |
| T12 | App background | Kill process | DB/config còn, host có thể giữ RemoteViews cũ. |
| T13 | App force-stop | Chưa mở lại app | Không đòi background work/broadcast tự phục hồi ngay. |
| T14 | Reboot | Host request update hợp lệ | Provider đọc state từ nguồn bền vững. |
| T15 | Restore backup | AppWidgetId đổi | Remap hoặc neutral/reconfigure, không ghép nhầm config. |
| T16 | Resize widget | Options changed | Layout phù hợp và không hiện dữ liệu private ngoài policy. |
| T17 | Widget tap | Active B nhưng W101 ghim A | Mở auth/account gate, không mở note B/N42. |
| T18 | Mạng offline | User sửa note | Widget vẫn có thể refresh từ Room, không cần CONNECTED. |
| T19 | Room commit rồi process chết trước refresh | Startup/onUpdate/reconciliation | Dữ liệu đúng sau eventual refresh, không mất outbox. |
| T20 | Glance state đổi | Chưa gọi `update` | Không giả định host tự redraw; test explicit update. |
| T21 | Widget host khác nhau | Repeat update | Không crash/ANR/ảnh quá lớn; layout được kiểm thực. |
| T22 | Notification permission bị từ chối | Widget vẫn tồn tại | Widget update độc lập với POST_NOTIFICATIONS. |
| T23 | Logout sau khi gửi preview | Host đã có snapshot A | Đánh giá residual exposure; không cam kết revoke pixel. |
| T24 | Privacy preference đổi off | Publisher refresh | Gửi neutral view và không còn title từ các push mới. |

Ma trận phân biệt **hành vi kỳ vọng về dữ liệu/quyền** với **thời điểm launcher nhận update**. Công việc nền là best effort; nếu UI đưa ra SLA cụ thể, cần đo và thiết kế theo nền tảng thực tế.

## 36. Những lỗi thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Room có title mới nhưng widget cũ | Không gọi `updateAppWidget`/Glance `update` sau commit. | Tạo đường refresh sau commit và reconciliation. |
| Sửa offline nhưng widget đợi có mạng | Đặt network constraint vào refresh local. | Refresh từ Room không cần mạng; sync HTTP là Worker khác. |
| W101 và W102 cùng nội dung | Dùng config singleton thay vì appWidgetId. | Lưu per-instance config và test nhiều IDs. |
| W101 hiển thị B/N42 | Query chỉ theo noteId. | Composite account+note key, session gate. |
| B đã active nhưng title A xuất hiện lại | Worker A cũ publish sau logout. | Generation guard/serialized coordinator, neutral policy. |
| Logout vẫn thấy title A trên launcher | Host giữ RemoteViews cuối. | Chủ động push neutral và mặc định không preview private data. |
| Process bị kill làm crash widget update | Provider phụ thuộc ViewModel/Activity singleton. | Application/DI và Room/DataStore bền vững. |
| App force-stop không tự refresh | Nhầm force-stop với kill process. | Test riêng, không hứa tự đánh thức ở stopped state. |
| Periodic đặt 1 phút nhưng không chạy | Không hiểu update interval minimum/OS throttling. | Trigger theo data, periodic best effort. |
| Glance DataStore đã đổi nhưng launcher không đổi | Quên `update/updateAll`. | Gọi explicit update sau state write. |
| Work `KEEP` bỏ qua refresh mới ở cạnh kết thúc | Race unique work. | Coalesce/reconciliation hoặc policy khác có guard. |
| Work `REPLACE` liên tục bị cancel | Quá nhiều request theo từng ký tự. | Debounce, cập nhật theo commit, không mỗi keystroke. |
| Nhấn widget A mở note B | PendingIntent identity collision hoặc navigation không validate owner. | ID/data riêng, auth gate ở Activity. |
| Widget bị restore đọc sai config | Coi appWidgetId ổn định vĩnh viễn. | onRestored remap, xác minh owner, neutral khi mơ hồ. |
| Xóa widget làm mất note | Cleanup xóa bảng notes thay vì widget_config. | Chỉ dọn config widget instance. |
| Đếm pending sai | Nhầm số command với số note hoặc ACK giả. | Định nghĩa metric và SQL theo account. |
| Test Compose pass nhưng launcher sai | Không kiểm app widget host. | Test device/launcher và nhận RemoteViews thực. |
| Mỗi lần refresh gửi ảnh lớn gây lỗi | Vượt bộ nhớ/chi phí RemoteViews, ảnh không tối ưu. | Giới hạn bitmap và cache/key hợp lý; kiểm launcher. |
| Widget update gây ANR | I/O dài trong AppWidgetProvider receiver. | Render neutral nhanh, chuyển việc sang Worker/repository. |
| Xóa token nhưng còn private title | Nhầm auth storage với display cache ở host. | Privacy-first preview, neutral push, không hứa xóa tức thì. |

## 37. Bài tập thực hành

### Bài 1 — Ba nguồn dữ liệu

Giải thích sự khác nhau giữa Room notes, widget_config và RemoteViews trên launcher. Nếu app bị kill, dữ liệu nào có thể còn? Điều gì phải tạo lại khi process mới mở?

### Bài 2 — Dữ liệu đổi offline

A sửa N42 từ “Kế hoạch A” thành “Kế hoạch A2” khi mất mạng. Hãy vẽ luồng Room transaction → request refresh → widget, và mô tả lúc nào hiện “Chờ đồng bộ”.

### Bài 3 — Hai instance

W101 ghim A/N42, W102 theo tài khoản active. Vì sao không được lưu một biến global `currentWidgetNoteId`? Cấu hình cần khóa theo trường nào?

### Bài 4 — Same ID, different account

A/N42 và B/N42 có nội dung khác nhau. Sau A→B, W101 phải hiển thị gì theo chính sách bài? Viết predicate SQL để query note đúng owner.

### Bài 5 — Race sau logout

Worker A/gen41 đọc title A, user logout và widget được neutralize, sau đó Worker A gửi lại view cũ. Những kiểm soát nào giúp chặn? Vì sao Mutex một process và cancel work không phải bảo đảm tuyệt đối?

### Bài 6 — Process death

Phân biệt kill process, force-stop, reboot và restore widget. Những callback/trạng thái nào có thể xảy ra, đâu là nguồn sự thật để dựng lại widget?

### Bài 7 — Glance update

Một action cập nhật DataStore của Glance nhưng không gọi `update`. Vì sao widget không nhất thiết thay đổi? Viết lệnh cập nhật một `GlanceId` và tất cả instance.

### Bài 8 — Đếm số lượng pending

A có hai lệnh R1 và R2 cho cùng N42, đều pending; B có một lệnh. W102 hiện “Số ghi chú cần đồng bộ”. Nên hiển thị bao nhiêu cho A theo **số command** và theo **số note distinct**?

### Bài 9 — PendingIntent

Hai widget tạo `PendingIntent.getActivity` với cùng action/component/requestCode, chỉ khác extra noteId. Có thể xảy ra điều gì? Thiết kế identity và kiểm tra quyền khi tap.

### Bài 10 — Notification permission

User tắt notification trên Android 13+. Widget có cần ngừng cập nhật không? Giải thích hai loại API/permission.

### Bài 11 — Lỗ hổng giữa commit và enqueue

Room đã commit title A2, process chết trước khi gọi `WidgetRefreshJobs.enqueue()`. Đề xuất ít nhất ba điểm reconciliation không làm mất dữ liệu.

### Bài 12 — Xóa widget

User xóa W101 nhưng W102 vẫn tồn tại. Những record nào cần dọn và callback nào phù hợp? Có nên xóa note A/N42 hay outbox không?

### Bài 13 — Restore ID

Một bản backup lưu widget ID 101, thiết bị mới cấp ID 205. Hãy thiết kế mapping và giải thích tại sao vẫn phải revalidate auth/private preview.

### Bài 14 — Test launcher

Tại sao unit test reducer và Compose UI test đều pass vẫn chưa chứng minh launcher đang hiển thị trạng thái đúng? Hãy chọn ít nhất tám ca từ ma trận T01–T24 để kiểm chứng trên device.

### Bài 15 — Chính sách riêng tư

Sản phẩm yêu cầu “Không được lộ tiêu đề riêng tư của A sau logout dù người dùng nhìn vào launcher ngay khoảnh khắc logout.” Có thể hứa điều đó với widget đang hiển thị private title và một lệnh neutral update bất đồng bộ không? Thiết kế chính sách an toàn hơn.

## 38. Lời giải gợi ý và tự đối chiếu

**Bài 1.** Room giữ dữ liệu note/outbox, widget_config giữ chọn lựa theo instance, RemoteViews là bản UI đã gửi sang host. Process chết có thể làm mất ViewModel/coroutine nhưng DB còn, host có thể giữ view cuối. Khi khởi tạo lại, provider/repository đọc DB/session và push lại state hợp lệ.

**Bài 2.** Transaction Room lưu title A2 + command R1 → commit → request refresh → đọc Room/config/gate → render Preview A2 và pending. “Chờ đồng bộ” tồn tại tới khi command được server ACK/đối soát; mất mạng không cản refresh từ local DB.

**Bài 3.** Hai widget có owner/mode khác nhau; global variable gây collision. Dùng `appWidgetId` (hoặc Glance identity) làm khóa config, và account+note ID làm khóa dữ liệu.

**Bài 4.** W101 ghim A nên phải Locked khi B active, không hiển thị B/N42. Query: `SELECT ... FROM notes WHERE accountId=:owner AND noteId=:noteId`; còn cần session gate và opt-in preview.

**Bài 5.** Bắt generation vào state; recheck trước publish; serialize các đường publish/transition; logout invalidate gate rồi neutralize; xử lý race và test. Mutex trong RAM không chia sẻ giữa processes và host update không phải một transaction với Room. Với yêu cầu nghiêm ngặt, không hiển thị private title trên widget.

**Bài 6.** Kill process xóa RAM nhưng không mặc nhiên dừng host widget; force-stop tạo stopped state hạn chế nền; reboot có thể khiến host yêu cầu update; restore có thể đổi widget ID. Room/session/config bền vững giúp dựng lại, không tin ViewModel cũ.

**Bài 7.** Lưu state Glance không tự bảo đảm host nhận RemoteViews mới. Gọi `NotesGlanceWidget().update(context,glanceId)` hoặc `NotesGlanceWidget().updateAll(context)` sau state change.

**Bài 8.** Với A, số command pending là **2**, số note distinct là **1**; B có 1 command nhưng W102 theo Active(A) không được cộng B. Label phải đúng đối tượng được đếm.

**Bài 9.** PendingIntent có thể bị coi trùng dù extras khác; dẫn tới tap W101 mở dữ liệu/route W102. Dùng requestCode/data khác nhau, component explicit, FLAG_IMMUTABLE và auth/owner validation khi Activity nhận intent.

**Bài 10.** Không. Widget do AppWidgetManager/Glance quản lý; quyền notification chỉ ảnh hưởng hành vi notification theo policy, không phải điều kiện để render App Widget.

**Bài 11.** Có thể dùng `onUpdate` khi host yêu cầu, app startup/session revalidation, WorkManager reconciliation best effort và đường refresh sau Worker ACK. Room đã lưu dữ liệu, không cần broadcast giữ title trong RAM.

**Bài 12.** `AppWidgetProvider.onDeleted` nhận ID đã xóa; cleanup `widget_config(101)` và cache widget tương ứng. W102/note/outbox không bị xóa.

**Bài 13.** Dùng cặp oldIds/newIds từ `onRestored`; migrate config bằng transaction, tránh va chạm và xác minh quyền phiên mới. Nếu mơ hồ, hiển thị Locked/Unconfigured thay vì preview.

**Bài 14.** Unit test kiểm state logic, Compose test kiểm Activity tree; launcher nằm ở host/process khác. Cần thử ví dụ T01, T03, T06, T07, T09, T12, T15, T17, T20, T23 trên thiết bị/emulator, thu timestamp và ảnh theo dữ liệu giả.

**Bài 15.** Không thể hứa xóa pixel đã gửi ngay tức thì bằng update bất đồng bộ; host có thể giữ view cũ hoặc có race. Thiết kế an toàn hơn là **không gửi tiêu đề nhạy cảm vào widget**; chỉ hiển thị placeholder/redacted summary, mở Activity để xác thực.

## 39. Checklist triển khai và kiểm thử

- [ ] Xác định rõ widget là RemoteViews ở host, không cùng lifecycle Activity Compose.
- [ ] Có chính sách FOLLOW_ACTIVE/PINNED_ACCOUNT và preview riêng tư mặc định an toàn.
- [ ] Lưu widget config **theo instance ID**, không giữ singleton selection cho mọi widget.
- [ ] Room notes/outbox dùng account-scoped keys; không query chỉ bằng noteId.
- [ ] Đọc snapshot widget cùng gate/auth/preview preference nhất quán.
- [ ] State reducer có Locked/Unconfigured/Empty/Preview rõ ràng và test được.
- [ ] Sau Room commit, trigger widget refresh; offline local refresh **không đòi mạng**.
- [ ] Sync Worker chỉ báo ACK sau response hợp lệ; UI pending từ Room/outbox.
- [ ] Có reconciliation cho khoảng crash giữa Room commit và request refresh.
- [ ] Provider `onUpdate` xử lý từng ID và không thực hiện network/block main lâu.
- [ ] Initial widget layout hiển thị neutral; không hardcode private note trong XML.
- [ ] Host nhận `updateAppWidget`/Glance `update` rõ ràng sau state change.
- [ ] Nếu dùng Glance, state write và update/updateAll là hai hành động khác nhau.
- [ ] Không trộn Compose Material3 widgets vào Glance content.
- [ ] Logout/switch chủ động neutralize các widget cần ẩn private content.
- [ ] State private mang generation và được revalidate trước publish.
- [ ] Các đường publish dùng coordinator/serialization, không phát state cũ sau logout.
- [ ] Không hứa launcher xóa pixel đã nhận tức thì; đánh giá yêu cầu privacy nghiêm ngặt.
- [ ] PendingIntent mỗi instance có identity riêng, explicit component/immutable phù hợp.
- [ ] Khi tap widget, Activity kiểm session/owner trước điều hướng.
- [ ] `onDeleted` dọn đúng widget config; không xóa Room notes/outbox.
- [ ] `onRestored` remap ID và revalidate session; neutral khi restore mơ hồ.
- [ ] App có thể dựng widget khi Activity chưa được tạo.
- [ ] Phân biệt kill process/force-stop/reboot/restore trong test.
- [ ] Kiểm test dữ liệu đổi, sync ACK, A→B→A, response cũ, quyền preview, hai widget IDs.
- [ ] Kiểm launcher thực, nhiều kích thước và ít nhất một thiết bị/launcher ngoài môi trường chính.
- [ ] Không log note title/token; đo latency update bằng dữ liệu giả hoặc metadata đã redact.
- [ ] Không tự tạo chu kỳ update một phút trong nền; xem xét chi phí pin và hạn chế OS.
- [ ] Release QA kiểm merged manifest, receiver, AppWidgetProviderInfo và đường dependency từ process lạnh.

## 40. Tài liệu chính thức để đối chiếu khi nâng Android/Glance

Các API và giới hạn nền tảng có thể thay đổi khi nâng `compileSdk`, `targetSdk` hoặc phiên bản Glance; dùng tài liệu Android gốc để đối chiếu:

1. [Android Developers — AppWidgetProvider API](https://developer.android.com/reference/android/appwidget/AppWidgetProvider): `onUpdate`, `onDeleted`, `onRestored` và lifecycle.
2. [Android Developers — AppWidgetManager API](https://developer.android.com/reference/android/appwidget/AppWidgetManager): cập nhật RemoteViews, widget IDs và broadcast của host.
3. [Android Developers — Advanced widget updates](https://developer.android.com/develop/ui/views/appwidgets/advanced): full/partial update, cập nhật theo sự kiện, chu kỳ và hiệu năng.
4. [Android Developers — Create an app widget with Glance](https://developer.android.com/develop/ui/compose/glance/create-app-widget): `GlanceAppWidgetReceiver`, metadata, lifecycle.
5. [Android Developers — Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget): `update`, `updateAll` và state.
6. [Android Developers — GlanceAppWidgetManager API](https://developer.android.com/reference/kotlin/androidx/glance/appwidget/GlanceAppWidgetManager): ánh xạ `GlanceId` với platform widget ID.

**Không có đoạn code ví dụ nào tự thay thế kiểm thử trên target SDK, phiên bản Glance và launcher thực tế.** Những lớp repository/DAO/DI được ghi rõ là fragment cần triển khai trong dự án, không phải trọn ứng dụng copy-paste sẽ tự chạy.

## 41. Tổng kết

**Kiểm tra widget khi dữ liệu đổi, tài khoản đổi hoặc tiến trình bị hủy** là kiểm tra **đường truyền trạng thái từ nguồn bền vững đến một UI nằm ngoài process ứng dụng**. Một note được lưu trong Room không khiến launcher tự nhận title mới; một lần logout không tự xóa bản RemoteViews cũ; và process death không đồng nghĩa widget biến mất.

Thiết kế đáng tin cần: **Room và account/session gate làm nguồn sự thật**, cấu hình **riêng cho từng appWidgetId**, reducer quyết định trạng thái được phép hiển thị, cập nhật `AppWidgetManager`/Glance có chủ đích, WorkManager cho refresh/reconciliation khi phù hợp, và kiểm thử race A→B→A cùng process death/restore. Với dữ liệu nhạy cảm, cách bảo vệ chắc chắn nhất không phải cập nhật thật nhanh, mà là **không đưa nội dung riêng tư lên widget nếu không thể chấp nhận rủi ro launcher giữ lại bản hiển thị cũ**.

