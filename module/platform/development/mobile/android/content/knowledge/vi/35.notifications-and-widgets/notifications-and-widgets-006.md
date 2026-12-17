# Tạo widget ghi chú bằng Glance từ dữ liệu cục bộ

Một người dùng đã lưu ghi chú trong ứng dụng Android khi **không có Internet**. Sau đó, họ thêm một widget lên màn hình chính để nhìn nhanh ba ghi chú gần đây và chạm vào một ghi chú để mở ứng dụng. Widget phải hiển thị được nội dung **đã lưu cục bộ trong Room**, kể cả khi máy chủ không truy cập được. Khi người dùng tạo, sửa, xóa hoặc ghim một ghi chú trong ứng dụng, widget cần được cập nhật vào thời điểm phù hợp, nhưng không được liên tục đánh thức máy hoặc rò rỉ nội dung của tài khoản đã đăng xuất.

**Jetpack Glance** cho phép khai báo giao diện App Widget bằng cú pháp gần với Jetpack Compose. Tuy nhiên, widget **không phải một màn hình Compose thông thường**: Glance chuyển cây giao diện thành `RemoteViews` để launcher (widget host) hiển thị. Glance có bộ composable và các action riêng; giao diện widget chịu giới hạn kích thước, tương tác, vòng đời và tài nguyên nền.

Bài thuộc chương **Thông báo và widget** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng Kotlin/Jetpack Compose, tổ chức dữ liệu với ViewModel và Flow, lưu bền vững bằng Room, đồng bộ ngoại tuyến nhờ WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm trực tiếp của bài là **tạo widget ghi chú bằng Glance từ dữ liệu cục bộ**, không phải xây lại toàn bộ ứng dụng sổ tay hoặc đồng bộ server.

> **Hợp đồng minh họa:** Một tài khoản được xác thực trên thiết bị, tối đa **3 ghi chú gần đây** có thể xuất hiện trên widget màn hình chính khi người dùng đã bật chế độ xem trước. Mỗi dòng chỉ hiển thị **tiêu đề đã giới hạn độ dài**, không đưa body, token hoặc attachment vào `RemoteViews`. Khi không có quyền/đã đăng xuất, widget hiển thị thông báo chung thay vì dữ liệu cũ. Chạm một dòng mở đúng `noteId` trong ứng dụng và **kiểm tra quyền lại** trước khi đọc Room. Những ID, bảng và tên class trong ví dụ là giả định thực hành.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt Android App Widget, widget host/launcher, `RemoteViews`, Glance và Compose Activity.
2. Biết `GlanceAppWidget` / `GlanceAppWidgetReceiver` giữ vai trò gì.
3. Cấu hình Gradle, manifest và `appwidget-provider` XML cho một widget.
4. Tạo nguồn dữ liệu widget từ Room, định nghĩa `Entity`, `DAO`, repository và `Flow`.
5. Thiết kế trạng thái `Locked`, `Empty`, `Ready` và `Error` khi widget truy vấn dữ liệu.
6. Thực hiện load ban đầu trong `provideGlance`, sau đó quan sát `Flow` trong `provideContent` bằng `collectAsState` khi session còn hoạt động.
7. Hiểu vì sao không thể dựa vào `remember`/biến singleton hoặc một collector chạy mãi trong Activity để giữ nội dung widget.
8. Sử dụng `NotesGlanceWidget().update(context, glanceId)` và `updateAll(context)` để yêu cầu launcher nhận dữ liệu mới.
9. Thực hiện refresh **sau khi Room commit**, không chỉ sau khi nhấn nút Lưu trên UI.
10. Tránh gọi `updateAll()` liên tục theo mỗi ký tự gõ/recomposition.
11. Dùng action Glance để mở Activity theo `noteId` và `ActionCallback` để yêu cầu làm mới.
12. Phân biệt dữ liệu nghiệp vụ Room và **Glance state** chỉ dành cho một instance widget.
13. Thiết kế nhiều widget instance, nhận đúng phiên/account và không trộn ghi chú.
14. Cân đối chế độ kích thước, preview, placeholder và empty state.
15. Hiểu hệ thống giới hạn thời điểm cập nhật widget khi app ở background và trường hợp dùng WorkManager.
16. Kiểm thử trạng thái offline, refresh, cold start, process restart, đổi tài khoản, xóa ghi chú và gỡ widget.
17. Biết giới hạn của mã mẫu, giả lập test và kết quả nghiệm thu thực trên launcher.

## 2. Sơ đồ kiến trúc

```mermaid
flowchart TD
    A["Compose editor/list"] -->|"save/update/delete"| R["NotesRepository"]
    R --> DB[("Room: notes + widget_access")]
    DB --> F["Room Flow"]
    F --> W["GlanceAppWidget provideGlance/provideContent"]
    W --> RV["RemoteViews snapshot"]
    RV --> H["Launcher / widget host"]
    R -->|"sau commit"| U["NotesWidgetRefresher"]
    U -->|"updateAll(context)"| W
    H -->|"chạm ghi chú"| I["Glance actionStartActivity"]
    I --> ACT["NotebookActivity"]
    ACT --> AUTH{"Session + account + noteId hợp lệ?"}
    AUTH -- Có --> DB
    AUTH -- Không --> DENY["Đăng nhập / không có quyền"]
    BG["WorkManager sync/reconcile"] -->|"cập nhật Room"| DB
    BG -->|"request refresh sau thay đổi"| U
```

Ba điểm quan trọng:

- **Room là nguồn sự thật** của ghi chú. Widget chỉ là bản **trình bày** dữ liệu cục bộ đã được phép hiển thị.
- **Glance chịu trách nhiệm dựng widget**, rồi Android launcher hiển thị `RemoteViews`. Nó không liên tục chạy như một Activity đang mở.
- **Cập nhật UI widget là một tín hiệu riêng**: khi Room thay đổi, ứng dụng gọi phương thức cập nhật ở thời điểm hợp lý để host nhận snapshot mới. Chỉ có `Flow` là chưa đủ để bảo đảm launcher luôn mới khi phiên Glance đã dừng.

## 3. Glance khác màn hình Compose bình thường

| Khía cạnh | Compose trong Activity | Glance App Widget |
| --- | --- | --- |
| Nơi hiển thị | Cửa sổ ứng dụng. | Launcher/host khác tiến trình UI app. |
| Kết quả dựng UI | UI Compose runtime trên cửa sổ app. | Cây hỗ trợ được chuyển thành `RemoteViews`. |
| Component | `androidx.compose.material3.*`, `androidx.compose.foundation.*`. | `androidx.glance.*`, `androidx.glance.appwidget.*`. |
| Vòng đời | Theo Activity/NavBackStack/lifecycle. | Được yêu cầu cập nhật theo host, session có thể kết thúc. |
| Nguồn dữ liệu | ViewModel/Flow/Room. | Repository/Room; widget không giữ nguồn duy nhất trong RAM. |
| Tương tác | Callback của Button/TextField và các gesture Compose. | `GlanceModifier.clickable`, `actionStartActivity`, `actionRunCallback`, v.v. |
| Nhập văn bản | TextField thường dùng trực tiếp. | Widget không phải form editor đầy đủ; mở app cho nhập dài. |
| Cập nhật | Recomposition khi state thay đổi trong cây còn sống. | Cần phát lại RemoteViews bằng update khi session không còn sống. |
| Thiết bị offline | Room tiếp tục hoạt động. | Có thể hiển thị snapshot từ Room không cần gọi mạng. |

**Không copy** một composable Material 3 như `Scaffold`, `LazyColumn` hoặc `OutlinedTextField` từ Compose Activity sang Glance và kỳ vọng chạy như cũ. Dù trùng tên, các composable Glance là **API riêng** và có giới hạn bởi widget host.

### 3.1. Mô hình cập nhật thay vì “Activity luôn sống”

Đường đi đúng:

```text
Người dùng lưu note
 → Repository ghi Room, commit thành công
 → Tín hiệu NotesGlanceWidget.updateAll()
 → Glance dựng/điều chỉnh snapshot từ Room
 → Launcher hiển thị RemoteViews mới
```

Một `Flow<List<Note>>` trong Activity không tự làm widget cập nhật vì UI app có thể đã bị hủy và host không phải màn hình Compose của Activity.

### 3.2. Dữ liệu hiển thị có thể tạm thời cũ

Widget host có thể giữ snapshot cũ cho tới khi bản cập nhật hoàn thành. Không hứa “cập nhật trong 0 ms” hoặc “mỗi thay đổi Room xuất hiện ngay khi app đóng” nếu chưa đo. Khi nội dung có yếu tố riêng tư, **chính sách hiển thị phải tính đến cửa sổ thời gian snapshot cũ tồn tại**.

## 4. Chuẩn bị dự án và phiên bản thư viện

Với dự án Android dùng Kotlin và Compose Compiler theo cấu hình hiện tại, thêm Glance App Widget:

```kotlin
dependencies {
    // Ví dụ chọn dòng stable được ghi nhận vào 15/12/2026.
    implementation("androidx.glance:glance:1.2.0")
    implementation("androidx.glance:glance-appwidget:1.2.0")

    // Những thành phần khác của ứng dụng, chọn phiên bản
    // tương thích với project và plugin Kotlin/AGP:
    // implementation(libs.androidx.room.runtime)
    // implementation(libs.androidx.room.ktx)
    // ksp(libs.androidx.room.compiler)
    // implementation(libs.androidx.work.runtime.ktx)
}
```

Theo trang phát hành AndroidX Glance, **1.2.0** là bản stable công bố **26/08/2026**. Các dự án có thể dùng version catalog/BOM riêng và phiên bản cập nhật sau này; hãy chọn **một phiên bản tương thích trong toàn module**, không chép một số version mà bỏ qua dependency resolution thực tế. Glance 1.2 đòi mức `minSdk` phù hợp với thư viện; nếu ứng dụng hỗ trợ thiết bị quá cũ, cần đọc release notes và chọn phương án tương thích.

### 4.1. Không cần tạo một Activity chỉ để chứa widget

Một App Widget được công bố qua `BroadcastReceiver` và XML metadata. Glance dựng RemoteViews; Activity chỉ được dùng khi người dùng nhấn dòng “Mở ghi chú” hoặc cần cấu hình. Không mở Activity ẩn chỉ để giữ collector sống.

### 4.2. Kiểm tra môi trường Android

- Android SDK/AGP/Kotlin plugin và Google Maven repository đã cấu hình đúng.
- Room DB có thể mở từ `Application`, không phụ thuộc Activity đang hiển thị.
- App hỗ trợ tạo widget trong launcher/host được chọn.
- Manifest và `appwidget-provider` XML đặt đúng package/đường dẫn.
- Dùng tài khoản **test** và ghi chú tổng hợp, không hiển thị dữ liệu người thật khi thử widget trên màn hình chính.

## 5. Khai báo widget trong manifest

Định nghĩa một receiver kế thừa `GlanceAppWidgetReceiver`. Ví dụ **cấu hình trong project thật**:

```xml
<receiver
    android:name=".widget.NotesGlanceWidgetReceiver"
    android:exported="false">
    <intent-filter>
        <action android:name="android.appwidget.action.APPWIDGET_UPDATE" />
    </intent-filter>
    <meta-data
        android:name="android.appwidget.provider"
        android:resource="@xml/notes_glance_widget_info" />
</receiver>
```

Đây là cấu hình minh họa nằm trong AndroidManifest.xml của ứng dụng thật; **trong nhiệm vụ bài học này không tạo thêm file project**. Tùy yêu cầu hệ thống/launcher và chính sách export, kiểm tra manifest merger; tài liệu Glance chính thức dùng `android:exported="false"` trong ví dụ receiver nội bộ. Không biến receiver thành exported tùy tiện chỉ để thử một broadcast không phù hợp.

### 5.1. Vì sao không tự implement `AppWidgetProvider` từ đầu?

`GlanceAppWidgetReceiver` kế thừa `AppWidgetProvider` và phối hợp với Glance để nhận sự kiện host:

- Widget được thêm.
- Widget được yêu cầu cập nhật.
- Widget thay đổi kích thước.
- Widget được gỡ.
- Widget provider được bật/tắt.

Các callback như `onUpdate` đã có phần xử lý của Glance. Nếu override, phải gọi `super.onUpdate(...)` đúng cách để không chặn composition. Không tự gọi `goAsync()` trong `onReceive` của GlanceAppWidgetReceiver rồi giữ broadcast vô thời hạn.

## 6. Định nghĩa `appwidget-provider` metadata

File giả định: `res/xml/notes_glance_widget_info.xml`.

```xml
<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="110dp"
    android:minResizeWidth="140dp"
    android:minResizeHeight="90dp"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen"
    android:initialLayout="@layout/glance_default_loading_layout"
    android:description="@string/notes_widget_description"
    android:updatePeriodMillis="0" />
```

`@string/notes_widget_description` phải được định nghĩa trong resources thật. Dòng `initialLayout` chỉ là **giao diện tải ban đầu** trước khi Glance dựng nội dung; nó không phải nguồn dữ liệu widget.

### 6.1. Vì sao `updatePeriodMillis="0"`?

Bài ưu tiên cập nhật khi Room thay đổi và khi hệ thống yêu cầu. Dùng `0` để **không yêu cầu hệ thống tự đánh thức định kỳ bằng metadata này**. Tín hiệu chủ động `updateAll`/`update` và WorkManager (nếu thật cần) được thiết kế riêng.

Nếu muốn dùng `updatePeriodMillis`, Android chỉ hỗ trợ chu kỳ định kỳ tương đối thưa (mốc cập nhật không ngắn hơn khoảng 30 phút). Không dựa vào nó để cập nhật mỗi lần người dùng bấm Lưu. Đối với sổ tay offline, cách đúng là **cập nhật theo thay đổi dữ liệu trước**, không poll API liên tục.

### 6.2. Kích thước và host khác nhau

Launcher của hãng khác nhau có thể cung cấp ô lưới, padding và kích thước widget khác nhau. `minWidth/minHeight` trong XML không hứa widget luôn có đúng pixel đó; cần thử widget nhỏ, vừa, lớn, font scale và chế độ tối. Không vẽ UI chật cứng mà không có empty/truncation state.

### 6.3. Preview widget

Có thể định nghĩa preview image/previewLayout hoặc dùng API preview mới theo Android/Glance hỗ trợ. Không dùng ảnh preview tĩnh chứa note riêng tư; dữ liệu demo phải rõ ràng không thuộc tài khoản thật.

## 7. `GlanceAppWidgetReceiver` kết nối widget với Glance

```kotlin
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver

class NotesGlanceWidgetReceiver :
    GlanceAppWidgetReceiver() {

    override val glanceAppWidget: GlanceAppWidget =
        NotesGlanceWidget()
}
```

Đây là receiver tối thiểu. `NotesGlanceWidget` sẽ được định nghĩa ở phần sau. Không cần giữ danh sách note trong receiver hoặc tải Room từ `onReceive` bằng I/O dài; hệ thống có giới hạn thời gian cho broadcast.

### 7.1. Widget receiver chỉ là điểm vào

```text
AppWidgetManager / Launcher
    → NotesGlanceWidgetReceiver
    → NotesGlanceWidget.provideGlance()
    → Repo / Room snapshot
    → Glance provideContent
    → RemoteViews đến Launcher
```

Nếu widget trên launcher hiện khung trống, kiểm tra cả receiver, XML metadata, Room state, lỗi render, launcher, chứ không kết luận chỉ cần gọi receiver là nội dung sẽ xuất hiện.

## 8. Room làm nguồn dữ liệu bền vững

Tạo bảng ghi chú có scope theo tài khoản. Hợp đồng của bài:

- `id`: ID ổn định của note.
- `accountId`: owner trên thiết bị.
- `title`, `body`: dữ liệu đã lưu cục bộ.
- `updatedAtMillis`: thời điểm sửa (chỉ phục vụ sắp xếp).
- `pendingSync`: đã có thay đổi local chưa được máy chủ xác nhận.
- `isArchived`: ghi chú bị lưu trữ, không hiển thị trong widget gần đây.

### 8.1. Entity minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"],
    indices = [
        Index(
            value = ["accountId", "isArchived", "updatedAtMillis"],
            name = "idx_notes_widget_recent"
        )
    ]
)
data class NoteEntity(
    val accountId: String,
    val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean,
    val isArchived: Boolean = false
)
```

**Không lưu Room database “ở bên trong widget”.** Widget đọc database chung (hoặc cache đã phân quyền) của ứng dụng. `pendingSync` chỉ là metadata cục bộ; không cần có mạng để render.

### 8.2. Model hiển thị nhỏ, không chứa body

```kotlin
data class WidgetNoteRow(
    val id: String,
    val title: String,
    val pendingSync: Boolean
)
```

DAO trả **projection** thay vì tải full body/attachment và chỉ chọn tối đa ba ghi chú:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface WidgetNotesDao {

    @Query(
        """
        SELECT id, title, pendingSync
        FROM notes
        WHERE accountId = :accountId
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC, id DESC
        LIMIT 3
        """
    )
    fun observeLatest(
        accountId: String
    ): Flow<List<WidgetNoteRow>>
}
```

Đây là **dữ liệu tối thiểu cần thiết cho widget**. Truy vấn theo account giúp không trộn A/B; giới hạn ba note tránh yêu cầu launcher hiển thị hàng nghìn dòng và giảm I/O.

### 8.3. Không tự load note body rồi cắt ở UI

Có thể tải full `NoteEntity` rồi `take(40)` ở widget, nhưng không cần thiết nếu widget chỉ hiển thị title. Projection nhỏ hơn giảm memory, tránh đưa body riêng tư vào bước dựng RemoteViews, dễ kiểm toán hơn.

## 9. Lưu quyền hiển thị widget theo phiên

App widget có thể nằm ngoài cửa sổ app và còn hiển thị nội dung ngay cả khi người dùng đã đăng xuất. Vì vậy cần một **state bền vững** về quyền hiển thị.

Ví dụ bảng singleton:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "widget_access")
data class WidgetAccessEntity(
    @PrimaryKey val id: Int = 0,
    val activeAccountId: String?,
    val allowPreview: Boolean
)
```

`allowPreview` chỉ là **chọn lựa UX/policy**, không phải lớp phân quyền bảo mật duy nhất. Khi đăng xuất, chuyển sang trạng thái không có tài khoản hoặc không cho phép preview và **yêu cầu widget cập nhật nhanh**. Repository/Activity vẫn phải kiểm tra quyền thực khi mở note.

### 9.1. DAO quan sát quyền

```kotlin
@Dao
interface WidgetAccessDao {
    @Query(
        """
        SELECT * FROM widget_access
        WHERE id = 0
        LIMIT 1
        """
    )
    fun observeAccess(): Flow<WidgetAccessEntity?>

    @Query(
        """
        UPDATE widget_access
        SET activeAccountId = NULL,
            allowPreview = 0
        WHERE id = 0
        """
    )
    suspend fun lockPreviewOnLogout()
}
```

**Giả định:** Hàng `id=0` được ứng dụng khởi tạo khi database mới. Nếu chưa có hàng, repository coi widget là **Locked** theo nguyên tắc fail-closed.

### 9.2. Chuyển tài khoản cần reset snapshot

Khi A logout và B login:

1. Đóng quyền A trong nguồn session/data.
2. Cập nhật `widget_access` tương ứng và ghi Room thành công.
3. Gọi refresh widget để thay snapshot A bằng trạng thái khóa.
4. Khi B xác thực hợp lệ, cho phép widget đọc B theo policy và refresh lần nữa.
5. Khi chạm widget, Activity vẫn kiểm tra quyền theo account hiện tại.

Đừng chỉ ẩn một Composable trong Activity: launcher có thể đang giữ `RemoteViews` cũ. Nếu sản phẩm xử lý dữ liệu cực nhạy cảm, cân nhắc **không hiện tiêu đề trên widget theo mặc định**, vì không thể bảo đảm snapshot cũ được thu hồi tức thời trên mọi launcher khi app bị force-stop hoặc đang lỗi.

## 10. Mô hình trạng thái UI cho widget

Đừng dùng một danh sách rỗng cho cả “không có note”, “đã logout” và “truy vấn Room thất bại”. Ba tình huống đó có ý nghĩa khác nhau.

```kotlin
sealed interface NotesWidgetUiState {
    data object Locked : NotesWidgetUiState
    data object Empty : NotesWidgetUiState
    data class Ready(
        val notes: List<WidgetNoteRow>
    ) : NotesWidgetUiState
    data object Error : NotesWidgetUiState
}
```

| State | Ý nghĩa | Thông báo phù hợp |
| --- | --- | --- |
| `Locked` | Chưa login/không cho preview/thiếu quyền. | “Mở sổ tay để đăng nhập hoặc bật xem nhanh.” |
| `Empty` | Được phép xem nhưng không có note hợp lệ. | “Chưa có ghi chú trên thiết bị.” |
| `Ready(notes)` | Có dữ liệu local. | Danh sách tiêu đề gần đây, số dòng nhỏ. |
| `Error` | Không đọc được Room/Flow. | “Không thể tải ghi chú. Mở ứng dụng để thử lại.” |

Nếu người dùng tắt mạng nhưng Room hoạt động bình thường, **không** chuyển sang Error chỉ vì API server không truy cập được. Hãy render notes local và có thể hiển thị biểu tượng pending nếu chính sách hiển thị cần.

## 11. Repository kết hợp `Flow` quyền và ghi chú

`WidgetNotesRepository` kết hợp Flow từ Room. Khi thay account hoặc khóa preview, `flatMapLatest` hủy collector trước và chỉ phát dữ liệu của account hợp lệ.

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map

class WidgetNotesRepository(
    private val accessDao: WidgetAccessDao,
    private val notesDao: WidgetNotesDao
) {
    fun observeUiState(): Flow<NotesWidgetUiState> =
        accessDao.observeAccess().flatMapLatest { access ->
            if (access == null ||
                access.activeAccountId == null ||
                !access.allowPreview
            ) {
                flowOf(NotesWidgetUiState.Locked)
            } else {
                notesDao.observeLatest(
                    access.activeAccountId
                ).map { rows ->
                    if (rows.isEmpty()) {
                        NotesWidgetUiState.Empty
                    } else {
                        NotesWidgetUiState.Ready(rows)
                    }
                }
            }
        }
}
```

**Ý nghĩa của `flatMapLatest`:** Khi account A đổi sang B, luồng notes của A không tiếp tục được dùng để dựng nội dung mới; luồng mới theo account B sẽ được collect. Tuy nhiên, nó **không tự thu hồi các RemoteViews snapshot cũ đã giao cho launcher**; cần refresh và chính sách riêng tư.

### 11.1. Cách xử lý exception từ Flow

`Flow` có thể phát lỗi SQL/IO. Khi dùng trong widget, không che mọi lỗi thành Empty:

```kotlin
import kotlinx.coroutines.flow.catch

val widgetFlow: Flow<NotesWidgetUiState> =
    widgetRepo.observeUiState()
        .catch {
            emit(NotesWidgetUiState.Error)
        }
```

`catch` của Flow được thiết kế để không nuốt cancellation thông thường. Đừng bọc `provideGlance` bằng `catch(Exception) { ... }` rồi tiếp tục render nội dung cũ sau khi coroutine bị hủy. Lỗi dữ liệu cục bộ cần được ghi telemetry an toàn (không log body/token) và hiển thị state trung thực.

### 11.2. Không sao chép dữ liệu sang một “cache widget” nếu không cần

Có thể có cache/materialized view riêng cho widget khi dataset lớn hoặc dữ liệu cần chuẩn hóa, nhưng nó phải có đường cập nhật transaction/reconciliation rõ. Trong ví dụ tối thiểu, truy vấn Room theo index `accountId + updatedAtMillis` đủ để lấy ba note.

## 12. Application container cung cấp repository

Widget có thể được host yêu cầu render khi không có Activity. Vì vậy không lấy repository từ một `Activity ViewModel` hoặc singleton chỉ được khởi tạo sau `onCreate` của màn hình.

### 12.1. Room database mẫu

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        WidgetAccessEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun widgetNotesDao(): WidgetNotesDao
    abstract fun widgetAccessDao(): WidgetAccessDao
}
```

`version = 1` chỉ phù hợp **database mới trong bài mẫu**. Ứng dụng đã phát hành phải giữ database version thực, thiết kế migration, xuất schema và kiểm thử nâng cấp. Đừng vô tình dùng destructive migration làm mất ghi chú của người dùng chỉ để widget xuất hiện.

### 12.2. Repository qua `Application`

```kotlin
import android.app.Application
import androidx.room.Room

class NotebookApplication : Application() {

    private val database: NotebookDatabase by lazy {
        Room.databaseBuilder(
            applicationContext,
            NotebookDatabase::class.java,
            "notebook.db"
        ).build()
    }

    val widgetRepository: WidgetNotesRepository by lazy {
        WidgetNotesRepository(
            accessDao = database.widgetAccessDao(),
            notesDao = database.widgetNotesDao()
        )
    }
}
```

Cần khai báo `android:name=".NotebookApplication"` trong `<application>` của manifest thực. Room database name là **ví dụ**; không tạo hai database khác tên cho Activity và Widget rồi thắc mắc widget không thấy ghi chú.

Ứng dụng có thể dùng Hilt hoặc DI khác thay vì cast `Application`; điều bắt buộc là dependencies sống được **ngoài Activity** và được cấu hình đúng trong tiến trình render widget.

## 13. Tạo `NotesGlanceWidget` và đọc dữ liệu trước khi render

Ví dụ đưa dữ liệu Room vào widget:

```kotlin
import android.content.Context
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.glance.GlanceId
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.provideContent
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.first

class NotesGlanceWidget : GlanceAppWidget() {

    override suspend fun provideGlance(
        context: Context,
        id: GlanceId
    ) {
        val app =
            context.applicationContext as NotebookApplication

        val repository = app.widgetRepository

        // Tồn tại cùng phiên provideGlance: Room là nguồn chính.
        val stream = repository.observeUiState()
            .catch { emit(NotesWidgetUiState.Error) }

        // Lấy snapshot đầu khi Glance chuẩn bị content.
        val initial = stream.first()

        provideContent {
            // Trong phiên composition còn chạy, cập nhật
            // khi Room Flow phát dữ liệu.
            val state by stream.collectAsState(
                initial = initial
            )

            NotesWidgetContent(state)
        }
    }
}
```

**Điểm kỹ thuật quan trọng theo API Glance:** `provideGlance` có thể chạy như một phần của phiên worker nền do Glance quản lý; trước `provideContent` có thể làm I/O cần thiết (không chặn main thread bằng truy vấn sync). Sau `provideContent`, composition tồn tại trong một **cửa sổ thời gian hữu hạn**; nó có thể collect Flow và recompose khi còn sống. Không được giả định Flow sẽ luôn được collect 24/7.

### 13.1. Vì sao phải có dữ liệu `initial`?

Glance có thể cần dựng UI ngay từ một giá trị đã có. `stream.first()` nhận Room snapshot ban đầu rồi `collectAsState(initial)` cho composition tiếp tục nhận các thay đổi trong phiên.

Nếu chỉ tải `val notes = ...first()` một lần trước `provideContent` mà **không quan sát Flow trong composition**, một cuộc gọi `updateAll` khi session cũ còn hoạt động có thể không khởi động lại `provideGlance` ngay theo cách bạn kỳ vọng, dẫn tới ảnh cũ trên host. Mẫu quan sát Flow là giải pháp chính thức cho phiên đang còn hoạt động.

### 13.2. Khi không có ghi chú

DAO emit `emptyList()`, repository chuyển sang `Empty`; widget hiển thị lời nhắc “Chưa có ghi chú”. Không cần Internet hoặc gọi API search.

### 13.3. Khi người dùng logout

`widget_access.allowPreview=false` làm Flow emit `Locked` khi session còn sống; đồng thời ứng dụng gọi updateAll ở điểm logout để launcher được cấp snapshot mới ngay khi có thể. Không render dữ liệu body nhạy cảm trong host để giảm tác động nếu launcher hiển thị snapshot cũ trước khi refresh.

### 13.4. Đừng tạo database trong mỗi lần recompose

Không đặt `Room.databaseBuilder(...).build()` vào `@Composable`. Nó mở thêm nhiều DB instances, tốn tài nguyên và khó quản lý. Repository cung cấp qua `Application`/DI, còn widget content chỉ nhận **model nhỏ** đã phân quyền.

## 14. Glance content: hiển thị ba ghi chú và các trạng thái

Widget cần ngắn, dễ nhìn, kích hoạt được bằng chạm. Mẫu dưới đây dùng **composable Glance**, không phải Material 3:

```kotlin
import androidx.compose.runtime.Composable
import androidx.glance.GlanceModifier
import androidx.glance.layout.Column
import androidx.glance.layout.fillMaxSize
import androidx.glance.layout.padding
import androidx.glance.text.Text
import androidx.glance.unit.ColorProvider
import androidx.glance.layout.Spacer
import androidx.glance.layout.height
import androidx.glance.text.TextStyle
import androidx.glance.text.FontWeight
import androidx.compose.ui.unit.dp

@Composable
fun NotesWidgetContent(
    state: NotesWidgetUiState
) {
    Column(
        modifier = GlanceModifier
            .fillMaxSize()
            .padding(12.dp)
    ) {
        Text(
            text = "Sổ tay trên thiết bị",
            style = TextStyle(
                fontWeight = FontWeight.Bold
            )
        )

        Spacer(GlanceModifier.height(8.dp))

        when (state) {
            NotesWidgetUiState.Locked ->
                Text("Mở ứng dụng để đăng nhập " +
                    "hoặc bật xem nhanh.")

            NotesWidgetUiState.Empty ->
                Text("Chưa có ghi chú trên thiết bị.")

            NotesWidgetUiState.Error ->
                Text("Không thể đọc ghi chú cục bộ.")

            is NotesWidgetUiState.Ready -> {
                state.notes.forEach { note ->
                    NoteWidgetRow(note)
                }
            }
        }
    }
}
```

`ColorProvider` trong imports không cần cho ví dụ tối giản; có thể bỏ import đó khi đưa vào dự án. `FontWeight` và `TextStyle` của Glance/Compose cần kiểm tra IDE auto-import tương ứng theo phiên bản; đừng trộn `androidx.compose.material3.Text` vào content Glance.

### 14.1. Chỉ hiển thị tiêu đề có giới hạn

Dữ liệu Room có thể có title rất dài; widget nhỏ không nên hiển thị toàn bộ:

```kotlin
fun shortWidgetTitle(title: String): String {
    val normalized = title.trim()
    return when {
        normalized.isEmpty() -> "Ghi chú không có tiêu đề"
        normalized.length <= 36 -> normalized
        else -> normalized.take(35) + "…"
    }
}
```

Đây là cách cắt **theo Kotlin UTF-16 code units**, không phải thuật toán cắt theo grapheme đầy đủ. Với emoji phức tạp, app sản phẩm có thể dùng ellipsize/layout phù hợp để tránh cắt giữa cụm ký tự; bài này nhấn mạnh giới hạn nội dung, không coi hàm đơn giản là bộ xử lý Unicode hoàn chỉnh.

### 14.2. Không render HTML hoặc body

Widget chỉ cần tiêu đề/điều hướng. Không nhét rich text, Markdown engine hoặc một note body lớn vào `RemoteViews`. Nội dung nên được rút gọn và tránh tiết lộ trên màn hình khóa/launcher ngoài chính sách người dùng.

## 15. Điều hướng từ widget đến Activity bằng note ID

Khi chạm dòng, mở `NotebookActivity` hoặc `NoteDetailActivity` có quyền truy cập Room. Glance cung cấp action để tạo PendingIntent được host kích hoạt.

### 15.1. Action với `ActionParameters`

```kotlin
import androidx.glance.action.ActionParameters
import androidx.glance.action.actionParametersOf
import androidx.glance.action.clickable
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.GlanceModifier
import androidx.glance.text.Text
import androidx.compose.runtime.Composable

private val WidgetNoteIdKey =
    ActionParameters.Key<String>(
        "widget_note_id"
    )

@Composable
fun NoteWidgetRow(note: WidgetNoteRow) {
    Text(
        text = shortWidgetTitle(note.title),
        modifier = GlanceModifier.clickable(
            onClick = actionStartActivity<NotebookActivity>(
                actionParametersOf(
                    WidgetNoteIdKey to note.id
                )
            )
        )
    )
}
```

`NotebookActivity` cần tồn tại trong dự án, được khai báo manifest đúng, và nhận extra `"widget_note_id"` ở thời điểm khởi động. Nếu Glance version đánh dấu overload này là experimental, dùng `@OptIn(ExperimentalGlanceApi::class)` trên hàm khi cần. **Không tự coi noteId có trong Intent là quyền đọc ghi chú**.

### 15.2. Xác minh account tại Activity

```text
Widget row N-A được chạm
  → NotebookActivity nhận widget_note_id = N-A
  → SessionRepository tìm account hiện tại
  → NotesRepository.findById(activeAccount, N-A)
  → Có quyền: mở chi tiết và đọc Room
  → Không có quyền/đã logout: yêu cầu đăng nhập
    hoặc hiển thị thông báo không thể truy cập
```

Không mang nguyên `NoteEntity`/body trong PendingIntent. Nếu A logout rồi B login, launcher có thể vẫn hiển thị dòng A cũ trước khi update, nhưng chạm vào **không được phép** đọc nội dung A bằng session B.

### 15.3. Cẩn thận trùng PendingIntent identity

Các Glance action được chuyển thành PendingIntent. Với nhiều dòng cùng mở Activity, phải bảo đảm mỗi action giữ đúng ID. API `actionStartActivity` hỗ trợ tham số; Glance có cơ chế tạo action PendingIntent, nhưng khi tự tạo Intent với overload dạng Intent, các Intent khác nhau **chỉ ở extras** có thể bị `Intent.filterEquals` xem như cùng identity, gây mở nhầm.

Trong phương án Intent explicit (nếu dùng overload hỗ trợ), cần phân biệt bằng `data` URI ổn định, ví dụ `notebook://widget/open/<note-id>` và component được đặt tường minh; không dùng body/title làm URI. Kiểm thử nhấn hai dòng theo thứ tự khác nhau để phát hiện token bị gộp.

### 15.4. Không dùng action callback làm notification trampoline

Nếu muốn mở Activity, dùng `actionStartActivity` trực tiếp. Không dùng `ActionCallback` rồi tự gọi `startActivity` từ worker/broadcast chỉ để lách hạn chế Android đối với background activity launch/trampoline.


## 16. Cập nhật widget sau khi Room đã commit

Room `Flow` có thể gây recompose **khi phiên Glance còn sống**, nhưng launcher có thể đang giữ `RemoteViews` cuối sau khi phiên đó kết thúc. Khi ứng dụng biết ghi chú đã thay đổi, hãy chủ động gọi `updateAll` để Glance gửi bản trình bày mới.

### 16.1. Helper refresh

```kotlin
import android.content.Context
import androidx.glance.appwidget.updateAll

class NotesWidgetRefresher(
    private val appContext: Context
) {
    suspend fun refreshAll() {
        NotesGlanceWidget().updateAll(
            appContext.applicationContext
        )
    }
}
```

Đây là `suspend` API: gọi từ coroutine ngoài bước render, không dùng `runBlocking` trong main/UI thread. `updateAll` yêu cầu cập nhật **mọi instance của provider**; nó không lưu note, không upload server và không hứa launcher sẽ vẽ ngay trong thời gian cố định.

### 16.2. Đúng điểm kích hoạt: sau thao tác ghi

```kotlin
import androidx.room.Dao
import androidx.room.Upsert

@Dao
interface NotesWriteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

Ứng dụng mẫu cần thêm `abstract fun notesWriteDao(): NotesWriteDao` vào `NotebookDatabase` đã khai báo ở phần trước, hoặc tích hợp phương thức này vào DAO thực tế. Đây là ví dụ bổ sung, **không phải file trọn vẹn đã tự biên dịch**.

```kotlin
import kotlinx.coroutines.CancellationException

class SaveNoteAndRefreshWidget(
    private val writer: NotesWriteDao,
    private val widgetRefresh: NotesWidgetRefresher
) {
    suspend fun save(note: NoteEntity) {
        // Commit dữ liệu local trước.
        writer.upsert(note)

        // Widget chỉ là bản hiển thị lại dữ liệu đã lưu.
        try {
            widgetRefresh.refreshAll()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            // Log mã lỗi an toàn trong hệ thống thật.
            // Note vẫn ĐÃ lưu vào Room. Có thể refresh sau.
        }
    }
}
```

**Không báo “Lưu thất bại” chỉ vì widget không refresh:** nếu Room insert đã hoàn tất, ghi chú đã lưu trên thiết bị. Ngược lại, nếu Room ghi lỗi thì không được dựng một bản hiển thị giả rồi báo “Đã lưu”.

### 16.3. UI ViewModel gọi use case

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

sealed interface SaveUiState {
    data object Idle : SaveUiState
    data object Saving : SaveUiState
    data object SavedLocally : SaveUiState
    data class Failed(val code: String) : SaveUiState
}

class EditorViewModel(
    private val saveAndRefresh: SaveNoteAndRefreshWidget
) : ViewModel() {
    private val _state =
        MutableStateFlow<SaveUiState>(
            SaveUiState.Idle
        )
    val state = _state.asStateFlow()

    fun save(note: NoteEntity) {
        if (_state.value == SaveUiState.Saving) return

        _state.value = SaveUiState.Saving
        viewModelScope.launch {
            try {
                saveAndRefresh.save(note)
                _state.value = SaveUiState.SavedLocally
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _state.value =
                    SaveUiState.Failed("LOCAL_SAVE_ERROR")
            }
        }
    }
}
```

**Giới hạn snippet:** Chưa có validation, note ID generation, auth, Hilt factory, revision/update conflict policy hoặc repository đầy đủ. Bài này chỉ chứng minh **vị trí đặt tín hiệu cập nhật widget**.

### 16.4. Những thao tác khác cũng cần refresh

| Room thay đổi | Widget phải phản ánh gì? |
| --- | --- |
| Tạo note mới | Note có thể lên đầu ba dòng gần đây. |
| Sửa title | Title mới xuất hiện đúng note ID. |
| Xóa note | Không tiếp tục hiển thị item bị xóa. |
| Archive note | Item archive bị loại theo truy vấn. |
| Ghim/đổi thứ tự (nếu sản phẩm dùng) | Thứ tự theo hợp đồng widget. |
| WorkManager ACK sync và đổi pendingSync | Badge pending (nếu có) cập nhật. |
| Logout / đổi tài khoản | Khóa preview hoặc chỉ hiển thị account mới. |
| User tắt cho phép preview | Không còn nội dung riêng tư trong bản dựng mới. |

**Đừng gọi updateAll sau mỗi lần `TextField.onValueChange`** nếu chỉ là bản nháp RAM. Với autosave thường xuyên, coalesce/debounce dựa trên commit thật và đo chi phí.

### 16.5. Khoảng trống giữa commit và refresh

Room commit và gọi updateAll không nằm trong **một giao dịch nguyên tử**. Nếu process chết giữa hai bước, widget có thể giữ snapshot trước đó. Một sản phẩm có yêu cầu nghiêm ngặt nên có đường refresh hòa giải khi app được mở lại, host yêu cầu update hoặc một công việc nền phù hợp.

## 17. ActionCallback cho nút “Làm mới”

Người dùng có thể bấm nút cập nhật widget từ dữ liệu **đang có trong Room**. Không phải lệnh bắt buộc tải cloud.

```kotlin
import android.content.Context
import androidx.glance.GlanceId
import androidx.glance.action.ActionParameters
import androidx.glance.appwidget.action.ActionCallback

class RefreshNotesWidgetAction : ActionCallback {
    override suspend fun onAction(
        context: Context,
        glanceId: GlanceId,
        parameters: ActionParameters
    ) {
        NotesGlanceWidget().update(context, glanceId)
    }
}
```

`ActionCallback` được Glance tạo khi click; class cần constructor không tham số phù hợp. Nếu hành động nặng hoặc cần network, chuyển sang WorkManager; không thực hiện upload kéo dài trong callback.

Nút Glance cơ bản:

```kotlin
import androidx.compose.runtime.Composable
import androidx.glance.Button
import androidx.glance.appwidget.action.actionRunCallback

@Composable
fun WidgetRefreshButton() {
    Button(
        text = "Làm mới",
        onClick = actionRunCallback<
            RefreshNotesWidgetAction
        >()
    )
}
```

Để hiện nút, thêm `WidgetRefreshButton()` ở cuối `Column` trong `NotesWidgetContent` (mục 14) khi layout còn đủ chỗ. Không nhầm `androidx.glance.Button` với nút Material 3 của Compose Activity.

### 17.1. Đúng ngữ nghĩa nút

- **Làm mới**: đọc lại Room và gửi widget UI mới.
- **Đồng bộ**: cần backend/auth/WorkManager và có thể thất bại khi offline.
- **Mở ghi chú**: `actionStartActivity` đến Activity.

Nếu widget có nút “Đồng bộ”, không thể triển khai bằng cách chỉ gọi `update()` rồi báo “Đã đồng bộ”. Một UI minh bạch nên hiển thị riêng trạng thái đang chờ đồng bộ.

## 18. WorkManager khi cần refresh nền bền vững

Có thể dùng WorkManager để gom các yêu cầu cập nhật từ nhiều sự kiện hoặc hòa giải sau khi app không hoạt động. Nhưng việc dựng widget **không nên phụ thuộc mạng**.

### 18.1. Worker chỉ làm mới từ Room

```kotlin
import android.content.Context
import androidx.glance.appwidget.updateAll
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

class WidgetRefreshWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result =
        try {
            NotesGlanceWidget().updateAll(
                applicationContext
            )
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            if (runAttemptCount < 3) {
                Result.retry()
            } else {
                Result.failure()
            }
        }
}
```

Work này **không đòi `NetworkType.CONNECTED`** vì nó chỉ đọc dữ liệu cục bộ. Nếu bạn buộc phải chờ Wi-Fi trước khi refresh, người dùng sẽ không nhận được nội dung mới trong lúc offline, trái mục tiêu bài.

### 18.2. Gom các yêu cầu bằng unique work

```kotlin
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

fun scheduleWidgetRefresh(
    manager: WorkManager
) {
    val request =
        OneTimeWorkRequestBuilder<WidgetRefreshWorker>()
            .setInitialDelay(5, TimeUnit.SECONDS)
            .build()

    manager.enqueueUniqueWork(
        "notebook-widget-refresh",
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`KEEP` tránh trùng work unfinished, nhưng cũng có thể **bỏ qua enqueue mới** khi work cũ còn chạy. Nếu dữ liệu đổi sau lần đọc snapshot của work cũ, cần đường cập nhật tiếp hoặc reconciliation; đây không phải phép bảo đảm UI “luôn mới tuyệt đối”.

### 18.3. Worker đồng bộ ghi chú và widget

```text
WorkManager sync pending Room notes
    → server ACK (theo API + auth)
    → Room update pendingSync/revision
    → yêu cầu widget refresh từ Room
    → Glance dựng lại khi có lịch
```

Nếu widget refresh lỗi, **đừng retry upload server mù quáng** rồi tạo duplicate side effect. Tách thành bước refresh riêng hoặc ghi lỗi refresh để làm lại sau. Worker sync phải giữ idempotency và không đánh dấu note synced trước ACK.

### 18.4. Có nên cập nhật định kỳ?

| Cơ chế | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `updateAll` khi Room commit | Phát yêu cầu cập nhật theo thay đổi. | Có thể thất bại, cần xử lý ngoại lệ/hòa giải. |
| `ActionCallback` | Người dùng chủ động yêu cầu cập nhật. | Không phải mạng, không kéo dài vô hạn. |
| `updatePeriodMillis` | Hệ thống định kỳ gọi cập nhật provider. | Không dùng cho chu kỳ ngắn hơn khoảng 30 phút. |
| `PeriodicWorkRequest` | Lịch nền định kỳ theo WorkManager. | Khoảng lặp tối thiểu thường 15 phút, có thể trễ. |
| App start/reconcile | Có dịp so khớp Room với widget. | Chỉ khi app được kích hoạt đúng quy trình. |

Đừng lập periodic work mỗi lần widget vẽ lại hoặc mỗi lần user bấm Save. Android có giới hạn Doze, quota, pin và lịch; chạy “mỗi phút” là không phù hợp với widget sổ tay có dữ liệu local.

## 19. Nhiều widget instance trên cùng màn hình

Có thể có hai widget của cùng app:

- **Widget X:** hiển thị ba ghi chú gần nhất.
- **Widget Y:** hiển thị ghi chú thuộc một sổ tay đã chọn.

Phải phân biệt:

| ID | Đại diện |
| --- | --- |
| `GlanceId` | Một instance widget trên launcher. |
| `appWidgetId` | ID do Android AppWidgetManager cấp. |
| `noteId` | ID một ghi chú trong Room. |
| `accountId` | Phân vùng tài khoản trong ứng dụng. |
| `notebookId` | Sổ tay/filter nếu sản phẩm hỗ trợ. |

Không dùng `appWidgetId` như `noteId`. Một note có thể nằm trong hai widget; một widget có thể hiển thị ba note.

### 19.1. Khi nào gọi `updateAll`?

Nếu cả X và Y cùng phụ thuộc Room notes, `NotesGlanceWidget().updateAll(context)` có thể phù hợp và dễ bảo trì. Nếu chỉ một instance cần refresh:

```kotlin
import android.content.Context
import androidx.glance.appwidget.GlanceAppWidgetManager

suspend fun refreshWidgetInstances(
    context: Context
) {
    val widget = NotesGlanceWidget()
    val ids = GlanceAppWidgetManager(context)
        .getGlanceIds(widget.javaClass)

    ids.forEach { glanceId ->
        widget.update(context, glanceId)
    }
}
```

Với nhiều instance, không nên gọi vòng lặp trên **mọi** ID rồi lại gọi updateAll cho cùng một sự kiện, vì tăng số lần dựng RemoteViews vô ích.

### 19.2. State của widget khác state nghiệp vụ

Glance có `GlanceStateDefinition`/`PreferencesGlanceStateDefinition` để lưu cấu hình **per-instance** như “chọn sổ tay nào”, “dạng compact hay expanded”. Room là nguồn sự thật của title/body/owner.

```text
Widget X: GlanceId X → selectedNotebookId = "work"
Widget Y: GlanceId Y → selectedNotebookId = "personal"

Room:
  notes(accountId, noteId, notebookId, title,...)
```

Không sao chép toàn bộ note vào preferences của Glance rồi coi hai bản sao đều là source of truth.

### 19.3. Lưu cấu hình rồi cần gọi update

Ví dụ khái niệm:

```kotlin
// Khi đã có glanceId được cấu hình và stateDefinition:
// updateAppWidgetState(
//     context,
//     PreferencesGlanceStateDefinition,
//     glanceId
// ) { preferences ->
//     preferences[selectedNotebookKey] = notebookId
// }
// NotesGlanceWidget().update(context, glanceId)
```

Lời gọi `updateAppWidgetState` ghi preferences, **không tự push `RemoteViews`** tới host. Phải cập nhật widget sau đó. Để triển khai hoàn chỉnh cần đọc state theo đúng GlanceId trong `provideContent`, lọc Room theo account + notebookId và dọn config khi widget bị gỡ. Đây là hướng mở rộng **khác với bản mẫu chung chưa có notebookId**.

### 19.4. Đừng tạo state per-instance nếu tất cả giống nhau

Trong bài cơ bản, mọi widget đều hiển thị ba note gần nhất của account đã cho phép preview. **Không cần thêm cấu hình phức tạp** cho từng instance khi chưa có nhu cầu; giữ nguồn Room, updateAll và một giao diện nhỏ là đủ.

## 20. Giao diện thích ứng với kích thước widget

Một ô 2×1 và một ô 4×3 không nên hiển thị cùng số dòng y hệt. Glance hỗ trợ `SizeMode.Single`, `SizeMode.Exact` và `SizeMode.Responsive`.

| Chế độ | Dùng khi |
| --- | --- |
| `Single` | UI không thay đổi đáng kể theo kích thước. |
| `Exact` | Muốn dựng theo kích thước chính xác của host. |
| `Responsive` | Định nghĩa một tập kích thước mẫu; Glance/host chọn layout gần phù hợp. |

### 20.1. Responsive skeleton

```kotlin
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp
import androidx.glance.appwidget.SizeMode

// Thêm vào chính class NotesGlanceWidget nếu thiết kế cần:
override val sizeMode: SizeMode =
    SizeMode.Responsive(
        setOf(
            DpSize(160.dp, 110.dp),
            DpSize(280.dp, 180.dp)
        )
    )
```

Đoạn là **property cần đặt bên trong `GlanceAppWidget`**, không phải một khai báo top-level hoàn chỉnh. Khi dùng Responsive, test cả hai size buckets và kích thước thực trên launcher.

### 20.2. Giới hạn số dòng theo `LocalSize`

```kotlin
import androidx.glance.LocalSize

@Composable
fun NotesWidgetRowsForSize(
    allRows: List<WidgetNoteRow>
) {
    val width = LocalSize.current.width
    val limit = if (width < 220.dp) 1 else 3

    allRows.take(limit).forEach { note ->
        NoteWidgetRow(note)
    }
}
```

Khi dùng hàm này, thay đoạn `state.notes.forEach { ... }` trong `NotesWidgetContent` thành `NotesWidgetRowsForSize(state.notes)`. Không đặt cả hai để hiển thị trùng dòng.

### 20.3. Lựa chọn bố cục

- Widget nhỏ: tên “Sổ tay”, một title và biểu tượng mở.
- Widget vừa: 2–3 title và trạng thái pending dạng chữ nếu đủ chỗ.
- Widget lớn: có thể có nút làm mới, thời gian cập nhật (nếu có nguồn timestamp chính xác).
- Tránh tải cả body/ảnh lớn vào RemoteViews, gây tràn bộ nhớ/hiệu năng.
- Test font scale lớn, theme tối, screen reader và launcher khác nhau.
- Không chỉ dùng dấu chấm màu để nói ghi chú “chưa đồng bộ”.

## 21. Preview, placeholder, trạng thái lỗi

`android:initialLayout` trong XML giúp host có placeholder khi Glance chưa render. **Không** dùng nó để chứa dữ liệu thật. Nếu Room chưa có ghi chú, hiển thị `Empty`; nếu chưa xác thực, hiển thị `Locked`; nếu database lỗi, hiển thị `Error`.

### 21.1. Preview cho widget picker

Các phiên bản Glance mới có API preview (ví dụ `providePreview` ở Glance 1.2). Preview dùng dữ liệu tổng hợp, không được chứa dữ liệu cá nhân thật và không được chạm/ghi note sản xuất.

```kotlin
val demoState = NotesWidgetUiState.Ready(
    listOf(
        WidgetNoteRow(
            id = "preview-example",
            title = "Ghi chú minh họa",
            pendingSync = false
        )
    )
)
```

Đây là **fixture hiển thị**, không phải source of truth. Ảnh preview trông đẹp không chứng minh widget đã query Room thành công.

### 21.2. Nếu database tạm không đọc được

Không đánh đồng lỗi DB với không có note. `NotesWidgetUiState.Error` nên có thông báo ngắn, nút mở app hoặc refresh theo chính sách; không hiển thị toàn bộ exception/SQL path hay nội dung nhạy cảm lên launcher.

### 21.3. Khi app đang offline

Nếu Room vẫn có note, widget render được `Ready`. Không tự chuyển `Error` vì API server trả timeout: Glance không cần network để đọc `notes`. Đây là điểm phân biệt offline-first với widget chỉ gọi server.

## 22. Thiết kế riêng tư cho dữ liệu trên màn hình chính

Widget có nguy cơ lộ dữ liệu hơn một màn hình Activity cần đăng nhập vì nội dung nằm trên **launcher do một host khác quản lý**. Không hiển thị body, mật khẩu, khóa truy cập hoặc đoạn trích note nhạy cảm theo mặc định.

### 22.1. Các trạng thái cần hỗ trợ

| Trạng thái hệ thống | Widget nên làm gì? |
| --- | --- |
| A đăng nhập, bật preview | Hiển thị title được cho phép của A. |
| A tắt preview | Hiển thị nội dung chung, không title. |
| A logout | Đóng gate bền vững và yêu cầu refresh; host nhận Locked khi có thể. |
| B đăng nhập sau A | Chỉ hiển thị dữ liệu B khi được phép. |
| Token/session hết hạn | Không bỏ qua quyền để lấy note A trong widget. |
| Launcher snapshot cũ chưa cập nhật | Activity click vẫn kiểm tra account, không lộ body. |
| App force-stop | Không hứa refresh tức thì; ưu tiên giảm nội dung nhạy cảm ngay từ thiết kế. |
| User xóa note | Render lại; click cũ phải xử lý Missing an toàn. |

### 22.2. Một trade-off không thể bỏ qua

Dù ứng dụng đóng access gate ngay khi logout, launcher **có thể còn giữ RemoteViews cũ** trước khi quá trình cập nhật được thực hiện. Với dữ liệu rất nhạy cảm, widget nên chỉ hiển thị icon/số ghi chú hoặc thông báo tổng quát, không công bố tiêu đề thật trên launcher. Một cờ `allowPreview` không đủ để bảo đảm mọi byte của snapshot trước đó biến mất ngay khỏi mọi host.

### 22.3. Không lấy note ID làm quyền

Chạm widget mang theo `noteId`. Nếu user B nhấn vào dòng A còn sót, Activity phải dùng session hiện tại để truy vấn `findById(activeAccountId, noteId)`. Nếu không có note/không có quyền, hiển thị state phù hợp. Không dùng ownerId lấy từ Intent làm bằng chứng authorization.

## 23. Trải nghiệm offline trọn luồng

Một widget thực sự dùng **dữ liệu cục bộ** cần vượt qua chuỗi:

```text
Tắt Wi-Fi + mobile data
 → tạo note trong Compose editor
 → Room commit thành công
 → app gọi updateAll
 → widget hiện title từ DAO
 → chạm item
 → Activity xác minh phiên
 → Room trả đúng note ID/body
 → đóng/mở app khi vẫn offline
 → dữ liệu giữ nguyên
```

Nếu widget chỉ xuất hiện nội dung khi Retrofit GET thành công hoặc người dùng bật mạng, bài toán chưa được giải đúng.

### 23.1. Không nhầm “đang chờ đồng bộ” với “chưa lưu”

Khi `pendingSync=true`, note đã lưu Room và vẫn có thể xem trên widget. “Chờ đồng bộ lên server” là trạng thái riêng, không phải lý do ẩn ghi chú cho tới khi online.

### 23.2. Bản nháp RAM chưa commit chưa xuất hiện

Nếu user mới gõ title vào TextField nhưng chưa bấm Lưu và không có autosave, Room chưa có record, nên widget **không bắt buộc** hiện bản nháp. Hợp đồng bài yêu cầu hiển thị **dữ liệu cục bộ đã lưu**, không phải mọi state chưa commit trong UI.

### 23.3. Force-stop khác process death bình thường

Khi test mở lại app, phân biệt:

- Activity bị hủy do rotate/resize.
- Process bị Android kết thúc vì tài nguyên.
- Người dùng force-stop app (Android áp hạn chế stopped state).
- App bị xóa dữ liệu qua `pm clear` hoặc uninstall.

Không dùng `pm clear` để kiểm tra ghi chú Room còn bền vững; thao tác đó **xóa dữ liệu app theo thiết kế**. Force-stop cũng có thể ngăn công việc nền/refresh cho đến khi app được mở lại.


## 24. Unit test chính sách hiển thị mà không cần launcher

Tách hàm xử lý dữ liệu và composable Glance để có thể test nhanh những trường hợp cơ bản.

### 24.1. Test cắt title

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class WidgetTitleTest {

    @Test
    fun blankTitleGetsSafeFallback() {
        assertEquals(
            "Ghi chú không có tiêu đề",
            shortWidgetTitle("   ")
        )
    }

    @Test
    fun shortTitleIsKept() {
        assertEquals(
            "Lịch công tác",
            shortWidgetTitle("Lịch công tác")
        )
    }

    @Test
    fun longTitleIsBounded() {
        val result = shortWidgetTitle("N".repeat(200))
        assertTrue(result.length <= 36)
        assertTrue(result.endsWith("…"))
    }
}
```

Đây là test logic thuần Kotlin, không chứng minh text đã fit trong ô widget thực với fontScale lớn. Khi UI cần hỗ trợ các cụm emoji phức tạp, cần test render trên launcher ngoài test cắt chuỗi.

### 24.2. Tách quyền hiển thị khỏi nghiệp vụ

Một widget không nên hiển thị title nếu `activeAccountId` trống hoặc `allowPreview=false`. Repository đã làm điều đó, nhưng unit test có thể dùng fake DAO/Flow để kiểm tra state `Locked`.

Test này bổ trợ cho test Room thật, không thay thế account authorization: **widget display gate không phải quyền đọc duy nhất của ứng dụng**.

## 25. Glance unit test: kiểm tra UI mà không inflate view

Glance có thư viện **`glance-testing`** và **`glance-appwidget-testing`**. Các thư viện này cho phép kiểm tra cây composable Glance qua matcher, không cần launcher và **không thực hiện thao tác chạm thật lên widget host**.

### 25.1. Dependencies cho test

```kotlin
dependencies {
    testImplementation(
        "androidx.glance:glance-testing:1.2.0"
    )
    testImplementation(
        "androidx.glance:glance-appwidget-testing:1.2.0"
    )

    // JUnit theo dependencies hiện có của module.
    // testImplementation(libs.junit)
}
```

Dùng version đồng bộ với Glance runtime của app; không mặc định alias `libs.junit` đã tồn tại. Nếu composable cần `Context` Android thật, có thể dùng Robolectric hoặc đưa test tương ứng sang instrumented test.

### 25.2. Test trạng thái Locked

```kotlin
import androidx.glance.appwidget.testing.unit.runGlanceAppWidgetUnitTest
import androidx.glance.testing.unit.hasText
import org.junit.Test

class NotesWidgetContentTest {

    @Test
    fun lockedDoesNotRenderUserNotes() =
        runGlanceAppWidgetUnitTest {
            provideComposable {
                NotesWidgetContent(
                    NotesWidgetUiState.Locked
                )
            }

            onNode(
                hasText(
                    "Mở ứng dụng để đăng nhập " +
                    "hoặc bật xem nhanh."
                )
            ).assertExists()

            onNode(
                hasText("Lịch công tác ngoại tuyến")
            ).assertDoesNotExist()
        }
}
```

Test tạo một **state tĩnh** và xem các node Glance tương ứng. Nó **chưa chứng minh** repo sẽ phát Locked khi logout; phải thêm test Room/session data layer.

### 25.3. Test Empty và Ready

```kotlin
@Test
fun emptyShowsNoNotesMessage() =
    runGlanceAppWidgetUnitTest {
        provideComposable {
            NotesWidgetContent(
                NotesWidgetUiState.Empty
            )
        }

        onNode(
            hasText("Chưa có ghi chú trên thiết bị.")
        ).assertExists()
    }

@Test
fun readyShowsLocalTitle() =
    runGlanceAppWidgetUnitTest {
        provideComposable {
            NotesWidgetContent(
                NotesWidgetUiState.Ready(
                    listOf(
                        WidgetNoteRow(
                            id = "note-local-01",
                            title = "Lịch công tác ngoại tuyến",
                            pendingSync = true
                        )
                    )
                )
            )
        }

        onNode(
            hasText("Lịch công tác ngoại tuyến")
        ).assertExists()
    }
```

Đây là hai test **đặt trong class có import/cấu hình tương ứng**, không phải source top-level chạy độc lập nếu thiếu `@Test`/import. Việc truyền `Ready` bằng tay chỉ chứng minh **render**, không chứng minh Room cung cấp dữ liệu thật.

### 25.4. Test action có đúng đích

Glance testing API còn cho phép assert click action mở Activity:

```kotlin
// Ý tưởng trong Glance test scope và sau provideComposable:
// onNode(hasText("Lịch công tác ngoại tuyến"))
//     .assertHasStartActivityClickAction<NotebookActivity>(
//         actionParametersOf(
//             WidgetNoteIdKey to "note-local-01"
//         )
//     )
```

Vì `WidgetNoteIdKey` đang được khai báo `private` trong ví dụ action, test cần đặt trong cùng module/file hoặc mở API nội bộ thích hợp. Dùng đúng overload/import theo version; nếu chỉ test text, **chưa xác minh** click action mang đúng note ID.

### 25.5. Test kích thước nhỏ/lớn

`runGlanceAppWidgetUnitTest` hỗ trợ `setAppWidgetSize(DpSize(...))` trong phiên bản API phù hợp. Test Responsive khi có logic `LocalSize.current`:

```kotlin
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp

@Test
fun smallWidgetShowsFirstNoteOnly() =
    runGlanceAppWidgetUnitTest {
        setAppWidgetSize(
            DpSize(160.dp, 110.dp)
        )

        val notes = listOf(
            WidgetNoteRow("a", "Ghi chú A", false),
            WidgetNoteRow("b", "Ghi chú B", false)
        )

        provideComposable {
            NotesWidgetRowsForSize(notes)
        }

        onNode(hasText("Ghi chú A")).assertExists()
        onNode(hasText("Ghi chú B")).assertDoesNotExist()
    }
```

**Lưu ý:** Ví dụ trên giả định hàm `NotesWidgetRowsForSize` ở mục 20 đã được đặt vào code project. Unit test này không render actual RemoteViews như launcher, nên vẫn cần đo giao diện thực.

## 26. Instrumented test Room: widget đọc đúng dữ liệu của tài khoản

Để chứng minh widget **lấy từ dữ liệu cục bộ**, không chỉ từ fixture tĩnh, kiểm thử DAO/repository với Room test database. Có thể dùng in-memory Room để test query; với persistence qua process death, cần test file database ở phần sau.

### 26.1. DAO tạo fixture

```kotlin
import androidx.room.Dao
import androidx.room.Upsert

@Dao
interface WidgetTestSeedDao {
    @Upsert
    suspend fun seedNote(note: NoteEntity)

    @Upsert
    suspend fun seedAccess(access: WidgetAccessEntity)
}
```

Test database độc lập:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        WidgetAccessEntity::class
    ],
    version = 1,
    exportSchema = false
)
abstract class WidgetTestDatabase : RoomDatabase() {
    abstract fun notesDao(): WidgetNotesDao
    abstract fun accessDao(): WidgetAccessDao
    abstract fun seedDao(): WidgetTestSeedDao
}
```

**Không đem `exportSchema=false` và version 1 của test DB thay cấu hình production.** Bản phát hành phải có schema/migrations đúng.

### 26.2. Test tài khoản A offline có note

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class WidgetRoomRepositoryTest {

    @Test
    fun readyComesFromRoomAndUsesActiveAccount() =
        runBlocking {
            val context =
                ApplicationProvider
                    .getApplicationContext<Context>()

            val db = Room.inMemoryDatabaseBuilder(
                context,
                WidgetTestDatabase::class.java
            ).build()

            try {
                db.seedDao().seedAccess(
                    WidgetAccessEntity(
                        id = 0,
                        activeAccountId = "user-a",
                        allowPreview = true
                    )
                )

                db.seedDao().seedNote(
                    NoteEntity(
                        accountId = "user-a",
                        id = "note-local-01",
                        title = "Lịch công tác ngoại tuyến",
                        body = "Body chỉ lưu trong Room.",
                        updatedAtMillis = 300,
                        pendingSync = true
                    )
                )

                db.seedDao().seedNote(
                    NoteEntity(
                        accountId = "user-b",
                        id = "note-private-b",
                        title = "Riêng tư B",
                        body = "Không được hiển thị cho A.",
                        updatedAtMillis = 400,
                        pendingSync = false
                    )
                )

                val repo = WidgetNotesRepository(
                    accessDao = db.accessDao(),
                    notesDao = db.notesDao()
                )

                val state = repo.observeUiState().first()
                assertTrue(
                    state is NotesWidgetUiState.Ready
                )

                val notes =
                    (state as NotesWidgetUiState.Ready).notes

                assertEquals(1, notes.size)
                assertEquals("note-local-01", notes[0].id)
                assertEquals(
                    "Lịch công tác ngoại tuyến",
                    notes[0].title
                )
            } finally {
                db.close()
            }
        }
}
```

Test dùng **Room thật trong bộ nhớ** chứ không mock list. Nó xác minh DAO đúng owner và trả dữ liệu địa phương, không gọi mạng. Tuy nhiên, bản thân test in-memory **chưa chứng minh** dữ liệu còn sau khi ứng dụng bị kill hoặc launcher dựng lại.

### 26.3. Test chuyển từ Ready sang Locked

Trong một test với cùng Room/repo:

```kotlin
db.seedDao().seedAccess(
    WidgetAccessEntity(
        id = 0,
        activeAccountId = null,
        allowPreview = false
    )
)

val stateAfterLogout = repo.observeUiState().first()

assertTrue(
    stateAfterLogout is NotesWidgetUiState.Locked
)
```

Đoạn này giả định các biến `db`/`repo` đang có trong fixture test. Để kiểm tra **cùng Flow đang collect** chuyển trạng thái A→Locked, dùng test coroutine/Turbine hoặc Flow collector có đồng bộ thay vì liên tục gọi `first` trong những test khó tái hiện race.

### 26.4. Test giới hạn ba ghi chú

Seed 5 note của A với timestamp khác nhau. `observeLatest("user-a").first()` phải trả **tối đa 3**, có đúng thứ tự timestamp giảm dần và tie-break theo ID. Chọn các timestamp cố định của fixture, không phụ thuộc đồng hồ thực để tránh test flaky.

## 27. Test dữ liệu tồn tại sau khi đóng và mở database

Room in-memory không đủ để kiểm tra **nguồn dữ liệu cục bộ bền vững**. Với mục tiêu widget còn hiển thị sau app restart, cần một database file trên thiết bị.

### 27.1. Quy trình file-backed test

1. Tạo file DB có tên `"notes-widget-test.db"` dành riêng cho test.
2. Khởi tạo Room test DB, seed access A và note `note-local-01`.
3. Đóng DB instance đầu tiên.
4. Tạo Room instance thứ hai từ **cùng file**.
5. Query `WidgetNotesRepository.observeUiState().first()`.
6. Xác nhận A có note đúng ID/title, pendingSync vẫn true khi chưa sync.
7. Cuối test đóng DB và xóa **chỉ database test**.
8. Không gọi `context.deleteDatabase("notebook.db")` nếu đó là dữ liệu thật.

### 27.2. Vì sao nên tách ba loại bằng chứng?

| Bài test | Chứng minh | Không chứng minh |
| --- | --- | --- |
| Glance UI unit test | Từ Ready/Locked/Empty dựng đúng text/action. | Room có dữ liệu thật, launcher cập nhật. |
| Room DAO in-memory | Query/filter/account đúng, Flow phát dữ liệu. | Dữ liệu nằm trên đĩa sau restart. |
| Room file-backed | Local note còn qua đóng/mở DB. | Host widget đã render hay user click đúng note. |
| Widget E2E trên launcher | Host hiển thị và click theo dữ liệu thật. | Mọi launcher/OS có cùng thời gian update. |

**Không kết luận E2E PASS chỉ vì một test Glance UI với state tĩnh thành công.**

## 28. Test widget trên launcher và khi offline

Để chạy E2E, sử dụng thiết bị/emulator QA có launcher hỗ trợ widget, build app đã khai báo receiver/provider XML và tài khoản test.

### 28.1. Kịch bản WIDGET-OFF-CORE

1. Xác nhận app có Room DB và tài khoản `user-a` hợp lệ.
2. Bật `allowPreview=true` theo lựa chọn người dùng test.
3. Tắt Wi-Fi, dữ liệu di động và các đường Internet khác; xác nhận backend không truy cập được.
4. Tạo note `note-local-01` với title `Lịch công tác ngoại tuyến`, `pendingSync=true`.
5. Bấm **Lưu** trong Compose editor; kiểm tra Room commit thật.
6. Thêm `NotesGlanceWidget` vào launcher nếu chưa có.
7. Chờ host hoàn tất update theo lịch thực tế; không giả định ngay sau một số mili-giây.
8. Kiểm tra widget hiển thị `Lịch công tác ngoại tuyến`.
9. Chạm dòng note; kiểm tra Activity mở đúng ID và body từ Room.
10. Đóng Activity, sửa title thành `Lịch công tác đã đổi` rồi Lưu khi vẫn offline.
11. Kiểm tra launcher được cập nhật title mới sau refresh, không giữ title cũ mãi.
12. Archive hoặc xóa note; widget chuyển Empty hoặc hiện note tiếp theo theo DAO.
13. Đóng/mở ứng dụng khi vẫn offline; note đã commit vẫn ở Room.
14. Bấm nút “Làm mới” trên widget nếu có; xác minh dữ liệu local được dùng, không tự đòi server.
15. Ghi PASS/FAIL/NOT RUN từng điểm.

### 28.2. Các ca an toàn bổ sung

**Tài khoản:** A có note, B đăng nhập sau khi A logout. Widget phải không cập nhật mới bằng dữ liệu A, và Activity không mở được A bằng click cũ. Nếu host còn hiển thị snapshot A trong khoảng chuyển đổi, ghi nhận đó là **rủi ro privacy thực tế** và cải thiện chính sách preview mặc định.

**Không có note:** Account A đã được phép preview nhưng DB trống → `Empty`, không phải Locked hay Error.

**Room lỗi:** Trong fixture kiểm soát lỗi, repository phát Error → widget có thông báo lỗi, không giả vờ chưa có ghi chú.

**Thay đổi kích thước:** Kiểm tra widget nhỏ/vừa/lớn và chữ Unicode (ví dụ “Đà Lạt 🌿”) hiển thị không vỡ.

**Gỡ widget:** Gỡ instance X; không xóa note Room. Nếu còn instance Y, Y vẫn có thể cập nhật bình thường.

### 28.3. Vấn đề thời gian và scheduler

Không hứa `updateAll` sẽ render trên màn hình trong thời gian cố định. Nếu widget không đổi sau thời gian hợp lý, điều tra log Glance, Room data, status WorkManager/host, app stopped state. Báo rõ “đã gửi yêu cầu cập nhật” khác “đã thấy widget cập nhật trên launcher”.


## 29. Ma trận nghiệm thu widget ghi chú

Fixture cơ sở khi không chỉ định khác:

| Mục | Giá trị |
| --- | --- |
| Account A | `user-a` đang đăng nhập, `allowPreview=true`. |
| Account B | `user-b` không phải phiên đang hoạt động. |
| Ghi chú A1 | `note-a-01`: `Lịch công tác ngoại tuyến`, timestamp 300, pending=true. |
| Ghi chú A2 | `note-a-02`: `Danh sách kiểm tra`, timestamp 200, pending=false. |
| Ghi chú A3 | `note-a-03`: `Ghi chú họp`, timestamp 100, pending=false. |
| Ghi chú B1 | `note-b-01`: `Riêng tư B`, timestamp 400, pending=false. |
| Widget X | Đã thêm vào launcher Android, trừ khi ca kiểm tra bước thêm. |

**Các ca là độc lập**, không cộng dồn việc sửa/xóa/chuyển tài khoản của ca trước sang ca sau.

| Mã | Tiền điều kiện và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **GW-01** | A active, offline, thêm widget X. | Widget hiện ghi chú Room, không cần API. |
| **GW-02** | A có A1/A2/A3, B có B1. | Hiện A1/A2/A3, không có B1. |
| **GW-03** | A có năm note hợp lệ. | Chỉ hiển thị tối đa ba note gần nhất. |
| **GW-04** | A đã login, Room không có note A. | `Empty` đúng. |
| **GW-05** | A logout hoặc tắt preview. | `Locked`, không có title A trong bản dựng mới. |
| **GW-06** | DAO phát lỗi có kiểm soát. | `Error`, không báo Empty. |
| **GW-07** | A lưu note A4 khi offline. | Room commit rồi refresh, A4 hiện nếu thuộc top 3. |
| **GW-08** | A sửa title A1. | Widget dùng title đã commit. |
| **GW-09** | A xóa A1. | A1 không còn ở snapshot mới. |
| **GW-10** | A archive A2. | A2 bị loại vì isArchived. |
| **GW-11** | A chỉ gõ bản nháp RAM chưa save. | Không bắt buộc xuất hiện trên widget. |
| **GW-12** | A1 pendingSync=true, không có mạng. | Vẫn hiển thị note đã lưu local. |
| **GW-13** | Server trả HTTP 503, Room có A1. | Widget không bị khóa do lỗi API. |
| **GW-14** | Bấm nút Làm mới. | ActionCallback yêu cầu update từ Room. |
| **GW-15** | Có widget X và Y cùng provider. | updateAll yêu cầu refresh cả hai. |
| **GW-16** | X/Y có notebook selection khác. | Mỗi instance giữ config nếu tính năng đã triển khai. |
| **GW-17** | Gỡ X, giữ Y. | Y còn hoạt động; Room notes không bị xóa. |
| **GW-18** | Thu widget về ô nhỏ. | UI gọn, không cắt mất toàn bộ nội dung. |
| **GW-19** | FontScale lớn/TalkBack. | Đọc được nhãn và action. |
| **GW-20** | A logout trong khi widget còn. | Snapshot mới Locked; click cũ không đọc A. |
| **GW-21** | B login rồi chạm dòng A cũ. | Không mở body A bằng session B. |
| **GW-22** | Note A1 đã bị xóa, click cũ còn. | Activity xử lý Missing, không crash. |
| **GW-23** | Process app bị kill thông thường. | Widget có thể load Room sau khi app được khởi tạo lại. |
| **GW-24** | Đóng/mở Room file database. | A1 vẫn tồn tại nguyên ID/title. |
| **GW-25** | Widget refresh worker khi offline. | Không đòi `NetworkType.CONNECTED` để đọc Room. |
| **GW-26** | Server ACK rồi WorkManager cập nhật Room pending. | Badge widget (nếu có) phản ánh Room. |
| **GW-27** | Hai note trùng title, ID khác nhau. | Chạm mở đúng noteId từng dòng. |
| **GW-28** | Title `Đà Lạt 🌿`. | Unicode được hiển thị không lỗi. |
| **GW-29** | Chạm Refresh liên tiếp. | Không enqueue vô hạn work/network. |
| **GW-30** | Launcher trì hoãn update. | Báo đúng đã yêu cầu cập nhật; không hứa ETA. |
| **GW-31** | Host không hỗ trợ widget. | Ghi hạn chế/NOT RUN, không quy lỗi Room. |
| **GW-32** | App bị force-stop. | Đánh giá theo stopped-state, không hứa background refresh. |

### 29.1. Chọn đúng công cụ kiểm tra

- **Glance unit test:** Text, Empty/Locked/Error, số dòng theo size.
- **Room instrumented test:** DAO theo account, archived filter, sort và persistence.
- **WorkManager integration test:** lịch refresh, retry, coalescing và constraints.
- **Widget E2E trên launcher:** từ create/edit/delete đến host render/click đúng note.
- **Security E2E:** A logout, B login, host còn snapshot A nhưng Activity chặn truy cập.

**Không đánh PASS cho GW-07/GW-20 chỉ vì một Glance UI unit test dựng được đúng chuỗi text.**

## 30. Hiệu năng và năng lượng

Widget có thể ở màn hình chính nhiều ngày. Không chạy code/worker liên tục chỉ để giữ ba ghi chú hiện lên.

| Chỉ số | Cần đo để biết gì? |
| --- | --- |
| Thời gian DAO top 3 theo account | Query/index có nhanh với nhiều note không? |
| Độ trễ từ Room commit đến host hiển thị | Có refresh bị bỏ sót hoặc scheduler trì hoãn không? |
| Số lần updateAll trong một phút | Có spam vì autosave hoặc lifecycle không? |
| Số widget instance | Mỗi update có tốn bao nhiêu tài nguyên? |
| CPU/RAM và kích thước RemoteViews | Có nhét full note/ảnh lớn không? |
| Số widget refresh workers | Có enqueue lặp không cần thiết không? |
| Cold start khi Activity chưa mở | Application/DI/Room có khởi tạo đúng không? |
| Số lỗi Locked/Error | Có nhầm permission với lỗi database không? |
| Widget A sau logout | Có còn title riêng tư trong snapshot cũ không? |

Không bịa ra SLA “widget hiện sau 100 ms” nếu chưa đo trên launcher thật. Glance chỉ là một phần, còn Android host, scheduler, thiết bị và pin/quota.

### 30.1. Tối ưu không phá chức năng offline

- Query chỉ `id/title/pendingSync` và `LIMIT 3`.
- Không gọi mạng trong `provideGlance` để lấy nội dung cần render.
- Không đưa body/attachment Bitmap vào mỗi row nếu không bắt buộc.
- Tạo index theo owner/archive/sort.
- Refresh theo sự kiện commit và coalesce khi cần.
- Dữ liệu lớn được xử lý ở Room/Paging của Activity; widget chỉ xem trước.
- Đừng đặt network constraint cho công việc chỉ đọc Room.

## 31. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không tìm thấy widget trong picker. | Manifest receiver/provider XML sai; host không hỗ trợ. | Kiểm tra manifest merger và widget host. |
| Widget xuất hiện nhưng trắng. | initialLayout/render error. | Xem log Glance/provider info. |
| App có note nhưng widget Empty. | Query sai account/DB khác tên/archived filter. | So sánh Room DAO và phiên active. |
| Chỉ online mới có dữ liệu. | Widget gọi API thay vì Room. | Dùng local-first DAO. |
| Process chết rồi widget mất nội dung. | Ghi chú chỉ ở RAM/ViewModel. | Lưu Room file, khởi tạo repo từ Application. |
| Widget không cập nhật sau Save. | Không gọi updateAll hoặc gọi trước commit. | Refresh sau transaction. |
| Đã gọi updateAll nhưng host cũ. | Session đang sống không collect Flow hoặc host trì hoãn. | Dùng initial + collectAsState và đo host. |
| Title mới không hiện. | Mapping/cache cũ; Flow không invalidate. | Kiểm tra DAO và refresh. |
| B đăng nhập vẫn thấy note A. | Source không account-scoped, snapshot cũ. | Gate/Room scope + refresh, giảm title nhạy cảm. |
| Click A mở note B. | ID action trùng/collision hoặc route sai. | Truyền noteId ổn định, test hai dòng. |
| Click A sau logout vẫn mở body A. | Activity không xác minh quyền. | Data-layer auth guard. |
| Click note đã xóa gây crash. | Không xử lý record Missing. | Null-safe query và UI not-found. |
| Glance UI không compile. | Import Material3 composable vào Glance. | Dùng namespace androidx.glance.*. |
| Application cast crash. | Chưa khai báo NotebookApplication. | Đăng ký Application/DI đúng. |
| Receiver onUpdate không hoạt động. | Override mà không gọi super. | Giữ cơ chế Glance mặc định. |
| RemoteViews quá lớn. | Tải toàn bộ body/ảnh lớn. | Projection + ít dòng. |
| Nhấn Refresh lại gọi Retrofit. | Nhầm refresh widget và sync server. | Tách hành động. |
| WorkManager refresh không chạy offline. | Thêm CONNECTED không cần thiết. | Không đặt network constraint. |
| updatePeriodMillis rất nhỏ vẫn không chạy. | OS giới hạn tần suất update. | Update theo sự kiện. |
| Widget X/Y mất selection. | Dùng state RAM chung. | Glance state riêng theo GlanceId. |
| updateAppWidgetState xong không đổi UI. | Chưa gọi widget.update. | Gọi update(context, glanceId). |
| Gỡ widget làm mất note. | Cleanup nhầm dữ liệu Room. | Chỉ dọn state widget. |
| Preview lộ ghi chú. | Preview lấy data thật. | Dùng fixture demo. |
| FontScale lớn cắt title. | Layout không adaptive. | Test size/ellipsize. |
| Unicode emoji bị cắt giữa cụm. | take() theo UTF-16. | Xử lý grapheme/line-breaking phù hợp. |
| Room lỗi nhưng hiển thị Empty. | Catch exception trả empty list. | State Error riêng. |
| Logout không xóa ngay snapshot cũ. | Host update không tức thời. | Privacy-first widget, access check tại Activity. |
| Force-stop làm refresh không đến. | OS stopped-state. | Phân biệt với Room persistence. |

### 31.1. Quy trình chẩn đoán

1. Provider receiver và metadata XML có đúng chưa?
2. Launcher có hỗ trợ thêm widget không?
3. Application/Room có khởi tạo khi Activity chưa mở không?
4. Widget đang Locked, Empty, Ready hay Error?
5. Account/preview gate có hợp lệ không?
6. DAO đang đọc đúng database file không?
7. Note đã commit hay chỉ nằm trong editor RAM?
8. `provideGlance` load initial và `provideContent` collect Flow đúng chưa?
9. Có gọi updateAll sau Room commit không?
10. Launcher có nhận bản cập nhật hay đang trì hoãn?
11. Có nhiều instance và ID nào được update không?
12. Action mang noteId đúng không?
13. Activity có kiểm tra session/owner không?
14. Có vấn đề background worker/force-stop/Doze không?
15. Đã test trên host thực hay chỉ test UI Glance?
16. Có log nào chứa body ghi chú nhạy cảm cần loại bỏ không?

## 32. Bài thực hành: widget ba ghi chú khi mất mạng

**Đề bài:** Trong ứng dụng sổ tay Kotlin/Compose/Room, xây dựng widget `NotesGlanceWidget` hiển thị ba tiêu đề ghi chú cục bộ gần nhất của tài khoản đã bật xem nhanh. Không dùng API server để dựng UI. Sau khi lưu/sửa/xóa, widget được yêu cầu cập nhật. Click mở đúng ghi chú bằng Room và kiểm tra quyền.

### 32.1. Fixture

| ID | Account | Title | updatedAtMillis | pendingSync | isArchived |
| --- | --- | --- | ---: | --- | --- |
| `a-101` | A | `Lịch công tác ngoại tuyến` | 400 | true | false |
| `a-102` | A | `Danh sách kiểm tra` | 300 | false | false |
| `a-103` | A | `Ghi chú họp` | 200 | false | false |
| `a-104` | A | `Lưu trữ cũ` | 500 | false | **true** |
| `b-101` | B | `Riêng tư B` | 600 | false | false |

**Có năm bản ghi tổng cộng**. Với account A và `allowPreview=true`, DAO hiển thị **a-101, a-102, a-103**. Không hiển thị a-104 vì archived; không hiển thị b-101 vì khác owner. Các ca test độc lập không cộng dồn xóa/sửa từ ca trước.

### 32.2. Nhiệm vụ

1. Thêm đúng Glance dependencies, receiver và provider XML.
2. Tạo Room entity/projection/DAO theo account, archived và LIMIT 3.
3. Dùng repository `Flow` với trạng thái Locked/Empty/Ready/Error.
4. `provideGlance` đọc snapshot ban đầu và `provideContent` collect Flow.
5. Glance content hiển thị title giới hạn, không body.
6. Glance action mở Activity bằng noteId.
7. Activity đọc Room qua session/owner gate, không tin ID là quyền.
8. Khi save/edit/delete, gọi updateAll sau commit.
9. Nút Làm mới dùng ActionCallback, không bắt API server hoạt động.
10. Thử hai widget instance; nếu có cấu hình riêng thì dùng GlanceId/state riêng.
11. Xử lý widget nhỏ/large font.
12. Test trạng thái offline, process restart, account logout và Missing.
13. Dùng unit tests Glance/Room và E2E trên launcher.
14. Ghi rõ kết quả PASS/FAIL/NOT RUN.

### 32.3. Phiếu nghiệm thu

| Mã | Kỳ vọng | Quan sát thực | Kết quả |
| --- | --- | --- | --- |
| F01 | Thấy a-101/a-102/a-103. | [Điền] | [Điền] |
| F02 | Không thấy a-104 archived. | [Điền] | [Điền] |
| F03 | Không thấy b-101 thuộc B. | [Điền] | [Điền] |
| F04 | Click a-102 mở đúng ID. | [Điền] | [Điền] |
| F05 | Tắt mọi mạng widget vẫn đọc Room. | [Điền] | [Điền] |
| F06 | Sửa title rồi updateAll hiện title mới. | [Điền] | [Điền] |
| F07 | Xóa một note widget không còn hiển thị. | [Điền] | [Điền] |
| F08 | Không có note hợp lệ → Empty. | [Điền] | [Điền] |
| F09 | Logout → Locked và không mở được A. | [Điền] | [Điền] |
| F10 | B login không xem được A từ click cũ. | [Điền] | [Điền] |
| F11 | Hai widget instance cập nhật phù hợp. | [Điền] | [Điền] |
| F12 | Đóng/mở app Room vẫn giữ dữ liệu. | [Điền] | [Điền] |
| F13 | Nhấn Làm mới không tự báo synced. | [Điền] | [Điền] |
| F14 | Glance UI test cho state đạt. | [Điền] | [Điền] |
| F15 | Room DAO/instrumented test đạt. | [Điền] | [Điền] |

**Chỉ ghi PASS khi đã chạy và quan sát đúng.** Nếu mới có code mẫu, các dòng E2E phải là NOT RUN, không tự bịa kết quả.

### 32.4. Tiêu chí hoàn thành

- Glance widget nhận diện đúng trong launcher.
- Room là nguồn local đã commit, không phụ thuộc mạng.
- Đúng account, top 3 và archived filter.
- Hiển thị đúng Ready/Empty/Locked/Error.
- Click đúng ID và không vượt quyền sau logout.
- updateAll được gọi đúng thời điểm, không spam.
- Không xóa ghi chú chỉ vì gỡ widget.
- Có test Glance, Room và E2E ngoài việc nhìn preview.
- Có giải thích giới hạn host/lifecycle và privacy.
- Báo cáo trung thực những ca chưa thực hiện.

## 33. Gợi ý tự đối chiếu

**Top 3 của A:** a-101, a-102, a-103. B-101 không được hiển thị, a-104 đã archived.

**Khi offline:** a-101 vẫn Ready vì đã commit Room; pendingSync=true chỉ có nghĩa chờ server ACK.

**Khi xóa/sửa:** DAO phát state mới, application yêu cầu widget refresh sau commit; ID dùng cho click không thay đổi do title đổi.

**Khi logout:** Room gate cho preview đóng, widget refresh về Locked khi host cập nhật. Snapshot cũ có thể còn tạm thời ở launcher; Activity phải chặn note A khi B active.

**Khi hai instance:** Cùng nội dung → updateAll; cấu hình khác → state per GlanceId và query Room theo account/selection.

**Khi chưa chạy test:** Source code đúng hướng vẫn chưa đủ chứng minh launcher render tốt; ghi NOT RUN cho phần chưa kiểm tra.

## 34. Câu hỏi tự kiểm tra

1. Glance tạo UI widget bằng cơ chế nào?
2. Glance composable có giống Material 3 Compose không?
3. AppWidget host là thành phần nào?
4. Vai trò `GlanceAppWidgetReceiver` là gì?
5. `initialLayout` có phải dữ liệu Room không?
6. Vì sao `Room` là source of truth cho note offline?
7. Vì sao `Flow` trong Glance không nên được coi chạy vĩnh viễn?
8. Khi nào phải gọi updateAll?
9. `updateAll` có thay dữ liệu Room không?
10. `update(context, glanceId)` khác updateAll thế nào?
11. Vì sao refresh phải sau commit?
12. Room lỗi có đồng nghĩa Empty không?
13. Logout nên chuyển widget sang state gì?
14. Vì sao có thể còn snapshot cũ sau logout?
15. Click note ID có tự cấp quyền đọc note không?
16. Vì sao query phải có accountId?
17. Thêm widget có đòi network không?
18. `pendingSync=true` có ngăn widget hiển thị note không?
19. Nên nhét body note vào `RemoteViews` không?
20. `GlanceId` có phải noteId không?
21. Khi nào cần Glance state riêng cho mỗi widget?
22. Vì sao updateAppWidgetState không tự hiển thị thay đổi?
23. Khi nhỏ hơn 220dp, có nên hiển thị cả ba dòng không?
24. `ActionCallback` của nút refresh có cần gọi server không?
25. Có nên tạo periodic work mỗi lần widget render không?
26. WorkManager có hứa chạy đúng mỗi 15 phút không?
27. Widget có nên đòi CONNECTED chỉ để đọc Room không?
28. Vì sao Glance UI test tĩnh chưa chứng minh Room persistence?
29. Room in-memory test có chứng minh restart không?
30. Nên dùng file-backed test khi nào?
31. Nếu note đã xóa nhưng widget chưa refresh, click nên làm gì?
32. Vì sao không nên dùng `pm clear` để test reopen?
33. Nếu user B click token/snapshot A, app cần làm gì?
34. Widget preview có nên lấy note thật không?
35. Làm sao phát hiện updateAll bị gọi quá nhiều?
36. Với 100.000 notes, widget có phải tải toàn bộ không?
37. Một widget bị gỡ có xóa Room notes không?
38. Nếu host không hỗ trợ widget, báo QA thế nào?
39. Khi người dùng chưa bấm Lưu, widget có bắt buộc hiện draft không?
40. Bằng chứng nào cần để khẳng định widget hoạt động offline?

### 34.1. Đáp án gợi ý

1. Glance chuyển composable được hỗ trợ thành RemoteViews cho host.
2. Không, dùng API riêng của androidx.glance.
3. Launcher/ứng dụng chứa AppWidget.
4. Nhận sự kiện provider và phối hợp Glance dựng UI.
5. Không, chỉ placeholder.
6. DB lưu cục bộ trên đĩa, tồn tại ngoài RAM/Activity.
7. Phiên Glance có vòng đời hữu hạn.
8. Khi dữ liệu Room đã commit và host cần snapshot mới.
9. Không; nó chỉ yêu cầu cập nhật widget.
10. Một instance so với mọi instance của provider.
11. Không báo dữ liệu chưa lưu thành dữ liệu thật.
12. Không, Error riêng.
13. Locked (theo chính sách preview).
14. Launcher giữ RemoteViews cũ tới lúc nhận update.
15. Không, Activity/repository phải xác minh owner/session.
16. Tránh dữ liệu của tài khoản khác.
17. Không nếu đọc Room local.
18. Không; đó là trạng thái đồng bộ server riêng.
19. Nên tránh, chỉ title/ID tối thiểu.
20. Không; GlanceId là widget instance.
21. Khi instance chọn filter/kiểu hiển thị khác.
22. Cần widget.update/updateAll để đẩy RemoteViews.
23. Không nếu layout không đủ; giảm số dòng.
24. Không, chỉ yêu cầu đọc local.
25. Không; spam scheduler/pin.
26. Không, OS có thể trì hoãn.
27. Không.
28. Chỉ kiểm tra cây composable với state giả.
29. Không; database tồn tại trong RAM.
30. Khi cần chứng minh dữ liệu lưu qua đóng/mở database.
31. Render Missing, không crash/lộ dữ liệu.
32. Nó xóa dữ liệu app theo thiết kế.
33. Từ chối truy cập A bằng session B.
34. Không, dùng fixture minh họa.
35. Đếm event refresh, benchmark/tần suất.
36. Không; DAO projection + LIMIT 3.
37. Không, chỉ dọn state widget.
38. UNSUPPORTED/NOT RUN kèm nguyên nhân.
39. Không, trừ khi app có autosave Room.
40. Room commit, widget render/click khi mọi mạng tắt và mở lại vẫn đúng.

## 35. Ghi nhớ

- **Glance tạo AppWidget bằng Compose-style APIs**, nhưng giao diện được đưa tới launcher dưới dạng RemoteViews.
- **Room là nguồn sự thật cho widget offline**, không phải Activity ViewModel hoặc API server.
- **Receiver + provider XML + GlanceAppWidget** là cấu trúc nền tảng để launcher thấy widget.
- **provideGlance đọc initial; provideContent có thể collect Room Flow** khi phiên còn sống; sau commit cần yêu cầu update/updateAll.
- **Chỉ hiển thị dữ liệu tối thiểu** theo account và chính sách preview, không mang body/token/attachment vào RemoteViews.
- **Locked/Empty/Ready/Error khác nhau**; mất mạng không khiến notes local biến thành Empty.
- **Refresh widget khác đồng bộ server**. WorkManager sync theo policy và cập nhật Room; widget đọc lại Room.
- **Không spam widget updates**, không phụ thuộc lịch periodic chính xác.
- **GlanceId khác noteId**; mỗi instance có thể có cấu hình riêng.
- **Click phải xác minh session/owner và xử lý Missing**; widget snapshot cũ sau logout không được mở dữ liệu A bằng B.
- **Kiểm thử đa tầng:** Glance tree, Room DAO, database file, WorkManager (khi có) và launcher E2E.
- **Không ghi PASS cho các bài test chưa chạy**, và phải nói rõ giới hạn của host/OS, quyền và privacy.

### Tài liệu tham khảo chính thức

- [Android Developers — Jetpack Glance overview](https://developer.android.com/develop/ui/compose/glance).
- [Android Developers — Create an app widget with Glance](https://developer.android.com/develop/ui/compose/glance/create-app-widget).
- [Android Developers — Manage and update GlanceAppWidget](https://developer.android.com/develop/ui/compose/glance/glance-app-widget).
- [Android Developers — Build UI with Glance](https://developer.android.com/develop/ui/compose/glance/build-ui).
- [Android Developers — Handle user interactions in Glance](https://developer.android.com/develop/ui/compose/glance/user-interaction).
- [Android Developers — Glance unit testing](https://developer.android.com/develop/ui/compose/glance/testing).
- [Android Developers — Glance release notes](https://developer.android.com/jetpack/androidx/releases/glance).
- [Android Developers — GlanceAppWidget Kotlin API](https://developer.android.com/reference/kotlin/androidx/glance/appwidget/GlanceAppWidget).
- [Android Developers — AppWidgetProviderInfo](https://developer.android.com/reference/android/appwidget/AppWidgetProviderInfo).
- [Android Developers — AppWidget updates](https://developer.android.com/develop/ui/views/appwidgets/advanced).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — Room DAO](https://developer.android.com/training/data-storage/room/accessing-data).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Android testing](https://developer.android.com/training/testing).
