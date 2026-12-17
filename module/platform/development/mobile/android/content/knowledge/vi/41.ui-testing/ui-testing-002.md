# Kiểm tra biểu mẫu nhập, lưu, báo lỗi và hoàn tác

Một ứng dụng sổ tay Android có màn **Chỉnh sửa ghi chú** gồm ô **Tiêu đề**, ô **Nội dung** và nút **Lưu**. Người dùng sửa một ghi chú đã có trong **Room** rồi nhấn Lưu khi thiết bị đang **offline**. Ứng dụng cần kiểm dữ liệu nhập, cho biết khi nào đang lưu, chỉ báo **“Đã lưu cục bộ”** sau khi giao dịch Room thành công, hiển thị lỗi rõ ràng khi lưu thất bại và cho người dùng **Hoàn tác** một lần lưu thành công mà không làm mất các thay đổi khác.

Kiểm thử giao diện không chỉ là tìm nút rồi nhấn. Nó phải xác minh **người dùng nhìn thấy gì**, **sự kiện nào được gửi đi**, **dữ liệu nào thực sự được lưu** và **trạng thái nào không được xuất hiện**. Nếu màn Compose tự hiện “Đã lưu” ngay sau click mà Repository vừa rollback, test chỉ nhìn UI có thể bỏ qua một lỗi nghiêm trọng. Ngược lại, nếu Snackbar “Hoàn tác” chỉ đặt lại text mà không ghi một thao tác bù hợp lệ vào Room, người dùng sẽ thấy nội dung cũ trong vài giây nhưng sau khi mở lại vẫn là phiên bản mới.

Bài thuộc chương **Kiểm thử giao diện** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng **Kotlin và Jetpack Compose**, tổ chức **ViewModel/StateFlow**, dùng **Room** cho dữ liệu cục bộ và **WorkManager** để đồng bộ khi mất mạng, kiểm thử trên emulator/thiết bị và phát hành qua **Google Play**. Chúng ta tách **Compose UI test**, **ViewModel test** và **Room integration test**, thay vì kỳ vọng một loại test chứng minh toàn bộ hệ thống.

> **Bất biến xuyên suốt:** Khi Save lỗi, **draft vẫn còn để sửa/thử lại**, bản ghi Room và outbox không bị thay đổi. Khi Save thành công, **note v5 + lệnh R5 cùng commit**. Nếu người dùng chọn Hoàn tác sau khi Save thành công, ứng dụng tạo **note v6 khôi phục nội dung cũ + lệnh R6**; không chỉ đổi text trên UI và không tự xóa R5 khi R5 có thể đã được đồng bộ.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Thiết kế các trạng thái form: **EDITING**, **INVALID**, **SAVING**, **SAVED_LOCAL**, **SAVE_FAILED**, **UNDOING** và **UNDO_DONE**.
2. Viết validation cho tiêu đề/nội dung, hiển thị lỗi gần trường nhập và thể hiện lỗi qua **semantics** để trợ năng có thể nhận biết.
3. Dùng **Compose testing APIs** như `createComposeRule`, `onNodeWithTag`, `performTextInput`, `performTextClearance`, `performClick` và các assertion.
4. Phân biệt **lỗi validation** (không gọi Repository) với **lỗi I/O/Room** (Repository được gọi nhưng transaction rollback).
5. Test nút Lưu không gửi nhiều lần khi đang `isSaving=true` và không bị gọi do recomposition.
6. Hiển thị thông báo thành công/lỗi bằng `SnackbarHostState.showSnackbar`, xử lý `SnackbarResult.ActionPerformed` khi bấm **Hoàn tác**.
7. Làm rõ **Hoàn tác bản nháp chưa lưu** và **Hoàn tác một lần Save đã commit** là hai nghiệp vụ khác nhau.
8. Dùng **ViewModel + StateFlow** làm nơi giữ input và điều phối Save/Undo; giữ account scope và note ID ổn định.
9. Hiểu **Room transaction + outbox**: Save tạo R5, Undo tạo R6 có điều kiện phiên bản, tránh xóa R5 khi server có thể đã xử lý.
10. Viết **Compose instrumentation test** cho nhập, lỗi, Save success, failure/retry và Undo bằng fake operations có thể điều khiển.
11. Viết **ViewModel unit test** cho validation, retry/cancellation và kiểm tra số lần gọi Repository.
12. Thiết kế test tích hợp thật với Room, kiểm **state sau UI action**, undo khi revision mới đã xuất hiện và WorkManager offline.
13. Tránh test chờ bằng `Thread.sleep`, định vị theo vị trí pixel, tìm mọi nút bằng text trùng nhau hoặc dựa vào Snackbar duration thực.
14. Kiểm rotation/process death, account switch, keyboard, font scale, TalkBack và thông báo không tiết lộ dữ liệu ghi chú.
15. Giải bài thực hành có timeline và test cases độc lập, không gộp các nhánh lỗi vào kết quả ca cơ sở.

## 2. Dữ kiện thực hành thống nhất

Các ID, nội dung và thời điểm dưới đây là **fixture giả lập**, không phải log của ứng dụng thật:

| Dữ kiện | Giá trị |
| --- | --- |
| App | `com.example.studynotes` |
| Account đang mở | `scope-A`; người dùng đã mở khóa được note |
| Ghi chú | `note-17` |
| Bản đã lưu ở Room | **v4**; title **“Room cơ bản”**; content **“Ghi chú phiên bản 4.”** |
| `localRevision` trước Save | **4** |
| `syncedLocalRevision` trước Save | **4** (v4 đã được server ACK) |
| Server revision trước Save | **12** |
| Bản nháp người dùng nhập | Title **“Room và Flow”**; content **“Ghi chú phiên bản 5.”** |
| Operation khi Save thành công | `R5` = UPSERT note-17, snapshot **v5**, `PENDING` |
| Bản trả về khi Undo | Title/content **v4**, lưu thành local **v6** |
| Operation khi Undo thành công | `R6` = UPSERT note-17, snapshot **v6**, `PENDING`, phụ thuộc đúng thứ tự note |
| Outbox lúc đầu | Không có R5/R6 của note-17 |
| Mạng | **OFFLINE**, không có ACK server cho R5/R6 trong timeline |
| Tài khoản B | `scope-B` có `note-17` riêng, không được thay đổi |
| Validation | Title không được toàn khoảng trắng, tối đa **80** đơn vị UTF-16; content tối đa **5.000** đơn vị UTF-16 |
| Lỗi lưu được test riêng | Fake Repository ném `IOException`, hoặc transaction Room rollback |
| Undo | Chỉ hiện sau Save thành công, chỉ áp dụng đúng receipt/expected revision |

### Timeline ca thành công và Hoàn tác

~~~text
09:00  Room A.note-17 v4: "Room cơ bản".
       Editor hiển thị v4, không có Snackbar.

09:01  Người dùng nhập:
       title = "Room và Flow"
       content = "Ghi chú phiên bản 5."

09:02  Nhấn Lưu:
       UI chuyển SAVING.
       Repository commit Room: note v5 + R5 PENDING.
       UI hiện Snackbar "Đã lưu cục bộ" [Hoàn tác].

09:03  Người dùng bấm "Hoàn tác" trên Snackbar:
       UI chuyển UNDOING.
       Repository kiểm note vẫn ở v5.
       Room transaction: note v6 khôi phục title/content v4
       + thêm R6 PENDING, phụ thuộc R5.
       UI hiện "Đã hoàn tác".

09:04  Room A.note-17 = v6, title/content giống v4.
       Outbox A = R5 PENDING, R6 PENDING.
       B.note-17 không đổi. Server chưa ACK R5 hay R6.
~~~

**Quan trọng:** v6 chứa **nội dung giống v4**, nhưng **không phải revision 4**. Thao tác Hoàn tác sau Save là một **sự kiện sửa đổi mới**. Nếu R5 đã tới server, R6 vẫn phải được gửi đúng thứ tự/được rebase theo giao thức server. Không tự xóa R5 chỉ vì người dùng muốn đảo ngược hiển thị.

### Timeline ca Save lỗi độc lập

~~~text
09:02  Người dùng nhấn Lưu.
       UI → SAVING.
       Repository ném IOException trước khi Room commit
       (hoặc Room rollback cả note+outbox).

09:02+ UI → SAVE_FAILED.
       Draft vẫn là "Room và Flow" / "Ghi chú phiên bản 5."
       Room vẫn là note v4, không R5/R6.
       Snackbar: "Không thể lưu. Hãy thử lại".
       Không hiện action [Hoàn tác] của một Save chưa thành công.
~~~

**Hai timeline không được cộng dồn:** Ca Save lỗi không có R5 để hoàn tác. Nếu người dùng thử lại và Save thành công sau đó, mới xuất hiện quyền Undo tương ứng với **lần commit thực tế**.

## 3. Mô hình hành vi form: người dùng và dữ liệu phải nhất quán

| Sự kiện | State trước | State sau | Tác dụng đối với Room/outbox |
| --- | --- | --- | --- |
| Nhập title/content | EDITING | EDITING/đã sửa | Chỉ draft, chưa ghi Room |
| Nhấn Save, title toàn khoảng trắng | EDITING | INVALID, hiện lỗi cạnh title | **Không gọi** Repository |
| Nhấn Save, content quá 5.000 | EDITING | INVALID, hiện lỗi content | **Không gọi** Repository |
| Nhấn Save, input hợp lệ | EDITING | SAVING, khóa nút/ô nhập | Bắt đầu một yêu cầu |
| Save/Room transaction thất bại | SAVING | SAVE_FAILED, giữ draft | Không có R5 do giao dịch này |
| Save/Room transaction thành công | SAVING | SAVED_LOCAL | Note v5 và R5 PENDING cùng commit |
| Snackbar Save success hiện action | SAVED_LOCAL | Vẫn SAVED_LOCAL | Chưa thay đổi dữ liệu |
| Bấm Hoàn tác hợp lệ | SAVED_LOCAL | UNDOING | Kiểm version/receipt rồi tạo v6 + R6 |
| Undo commit thành công | UNDOING | UNDO_DONE | Note v6, giữ R5 và thêm R6 |
| Undo lỗi do stale revision | UNDOING | UNDO_FAILED/CONFLICT | Không ghi đè bản sửa mới; thông báo |
| Snackbar tự biến mất | SAVED_LOCAL | SAVED_LOCAL | Không tự hoàn tác |
| App chuyển account A→B | Bất kỳ | Màn B mới | Không render draft/receipt A trong B |

**Lưu thất bại không đồng nghĩa hoàn tác:** Với form chưa commit, giữ **draft** để retry. “Undo” đúng nghĩa của ca cơ sở chỉ tồn tại sau một **Save đã commit**. Có thể bổ sung nút “Khôi phục bản đã lưu” để reset **draft chưa lưu**; đó là thao tác UI khác, không sinh R6.

### Sơ đồ hai dòng sự kiện

~~~mermaid
flowchart TD
    A["Nhập title và content"] --> B{"Validation hợp lệ?"}
    B -->|Không| C["Lỗi gần field; không gọi Repository"]
    B -->|Có| D["SAVING: khóa form, gọi Save"]
    D --> E{"Room commit note + outbox?"}
    E -->|Không| F["SAVE_FAILED: draft còn nguyên"]
    F --> G["Người dùng thử lại"]
    G --> B
    E -->|Có| H["SAVED_LOCAL: note v5 + R5"]
    H --> I["Snackbar Đã lưu cục bộ / Hoàn tác"]
    I -->|Hết hạn/bỏ qua| J["Giữ note v5 + R5"]
    I -->|Bấm Hoàn tác| K{"Vẫn đúng revision/owner?"}
    K -->|Không| L["Báo conflict, không ghi đè"]
    K -->|Có| M["Transaction note v6 + R6"]
    M --> N["UNDO_DONE: nội dung giống v4, revision v6"]
~~~

## 4. Ranh giới các lớp kiểm thử

| Loại test | Trách nhiệm chứng minh | Không chứng minh được một mình |
| --- | --- | --- |
| **Validator unit test** | Dữ liệu trống/quá dài/Unicode, thông báo lỗi chính xác | TextField có semantics và hiển thị đúng |
| **ViewModel unit test** | Trạng thái Saving/Failed/Saved, gọi Repo đúng một lần, không swallow cancellation | Pixel/semantics thật trên thiết bị |
| **Compose UI instrumentation** | Nhập text, nhấn nút, Snackbar, Undo action, state rendering | SQLite rollback hay server ACK nếu dùng fake |
| **Room integration** | Save/Undo atomic transaction, expected revision, R5/R6 theo scope | Accessibility/tương tác bàn phím |
| **WorkManager integration** | R5/R6 được chọn khi đủ điều kiện, account/ordering/retry | Snackbar/Compose tự hiện đúng |
| **End-to-end trên thiết bị** | UI + Room + Worker + lifecycle trong môi trường gần thật | Mọi lỗi mạng/crash nếu thiếu fault injection |

Một test `assertExists("Đã lưu cục bộ")` **chỉ** nói UI từng render thông điệp. Để chứng minh dữ liệu thực sự đã lưu, phải nối với Repository có contract rõ hoặc kiểm database sau hành động trong integration test.

Các ví dụ dùng **Kotlin, Jetpack Compose Material 3, AndroidX Compose Testing, ViewModel/StateFlow, Room** và WorkManager ở tầng tương ứng. Chúng minh họa cách ghép thành một ứng dụng; nếu project dùng Hilt, version catalog hoặc custom navigation, cần thêm wiring DI/host.

## 5. Dependencies và vị trí đặt test

Một cấu hình Gradle Kotlin DSL minh họa khi project đã bật Compose và dùng Compose BOM:

~~~kotlin
dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)

    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(
        "androidx.compose.ui:ui-test-junit4"
    )
    debugImplementation(
        "androidx.compose.ui:ui-test-manifest"
    )

    androidTestImplementation(
        "androidx.test.ext:junit:1.3.0"
    )
    androidTestImplementation(
        "androidx.test:core:1.7.0"
    )

    testImplementation("junit:junit:4.13.2")
    testImplementation(
        "org.jetbrains.kotlinx:kotlinx-coroutines-test:1.10.2"
    )

    // Room, WorkManager, AndroidX Test runner và các thư viện
    // thực tế khác theo version catalog của project.
}
~~~

**Các phiên bản số chỉ là minh họa cần đối chiếu trước khi build**, không là cam kết rằng tất cả artifact trên đều phù hợp với AGP/Kotlin/Compose phiên bản của project. Nếu dùng Compose BOM, các dependency Compose Testing không phải ghi phiên bản riêng, nhưng cần giữ BOM test đồng nhất. Với `createComposeRule()` cần test manifest dependency như tài liệu Android; `createAndroidComposeRule<YourActivity>()` dùng Activity thật cho navigation/rotation test.

Các thư mục phổ biến:

~~~text
app/src/main/java/.../note/NoteEditorScreen.kt
app/src/main/java/.../note/NoteEditorViewModel.kt
app/src/main/java/.../data/NoteEditorOperations.kt

app/src/test/java/.../note/NoteEditorValidationTest.kt
app/src/test/java/.../note/NoteEditorViewModelTest.kt

app/src/androidTest/java/.../note/NoteEditorComposeTest.kt
app/src/androidTest/java/.../note/NoteEditorRoomIntegrationTest.kt
~~~

**Không đặt UI instrumentation test vào `src/test` rồi kỳ vọng Android framework/IME/semantics hoạt động như emulator.** Những unit test validation/ViewModel có thể chạy JVM nhờ fake repo và coroutine test dispatcher; kiểm Compose thực với `createComposeRule` thường nằm ở `androidTest`.

## 6. State và validation thuần Kotlin

Định nghĩa UI state rõ, không đồng nhất thông báo Snackbar với dữ liệu Room:

~~~kotlin
data class NoteIdentity(
    val accountScopeKey: String,
    val noteId: String
)

data class NoteDraft(
    val title: String,
    val content: String
)

data class EditorNotice(
    val id: Long,
    val message: String,
    val actionLabel: String? = null,
    val undoToken: String? = null
)

data class NoteEditorUiState(
    val identity: NoteIdentity,
    val title: String,
    val content: String,
    val persistedRevision: Long,
    val isSaving: Boolean = false,
    val isUndoing: Boolean = false,
    val titleError: String? = null,
    val contentError: String? = null,
    val notice: EditorNotice? = null
)

data class EditorValidation(
    val titleError: String? = null,
    val contentError: String? = null
) {
    val valid: Boolean
        get() = titleError == null && contentError == null
}

fun validateNoteInput(
    title: String,
    content: String
): EditorValidation {
    val titleError = when {
        title.isBlank() -> "Tiêu đề không được để trống"
        title.length > 80 -> "Tiêu đề tối đa 80 ký tự"
        else -> null
    }
    val contentError = when {
        content.length > 5_000 -> "Nội dung tối đa 5000 ký tự"
        else -> null
    }
    return EditorValidation(titleError, contentError)
}
~~~

**Lưu ý Unicode:** `String.length` đếm đơn vị UTF-16, không hẳn số grapheme người dùng thấy; trong sản phẩm thật, nếu yêu cầu tối đa **80 ký tự hiển thị**, cần chính sách đếm Unicode phù hợp. Trong fixture/test bài này, giới hạn được định nghĩa cụ thể bằng `String.length` để các assertion không mơ hồ. Không dùng validation client thay cho validation backend nếu có API server.

**Trường hợp lỗi validation:** Vì title toàn khoảng trắng không hợp lệ, người dùng nhập `"   "` rồi nhấn Lưu phải thấy lỗi cạnh ô Title. Không mở Snackbar “Đã lưu” và không gọi Room. Nội dung có thể rỗng theo policy của bài; không tự thêm điều kiện bắt buộc content khác rỗng.

### Một source of truth cho draft

Có thể giữ `title/content` trong ViewModel `StateFlow` (đặc biệt vì validation/save cần chúng), dùng Compose `value = state.title`/`onValueChange`. Đừng duy trì **một bản mutableStateOf title trong Composable và một bản title khác trong ViewModel** rồi đôi lúc lưu bản cũ. Khi `SavedStateHandle` dùng để bảo tồn draft qua process recreation, chỉ lưu dữ liệu nhỏ, có scope key rõ, không lưu database entity/Flow/token trong SavedStateHandle.

## 7. Compose Screen: input, lỗi và Snackbar có action Hoàn tác

Screen được tách thành **stateless UI theo state đầu vào**. Nút Lưu chỉ phát sự kiện; Repository/transaction nằm trong ViewModel. Snackbar có ID riêng để một thông báo mới không bị “đánh dấu đã xử lý” nhầm bởi tác vụ của thông báo cũ.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.error
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorScreen(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onContentChange: (String) -> Unit,
    onSave: () -> Unit,
    onUndo: (String) -> Unit,
    onNoticeHandled: (Long) -> Unit,
    snackbarDuration: SnackbarDuration = SnackbarDuration.Long
) {
    val snackbarHostState = remember(state.identity) {
        SnackbarHostState()
    }

    // Có key identity: Snackbar của A bị hủy khi màn đổi sang B.
    LaunchedEffect(state.identity, state.notice?.id) {
        val notice = state.notice ?: return@LaunchedEffect
        val result = snackbarHostState.showSnackbar(
            message = notice.message,
            actionLabel = notice.actionLabel,
            withDismissAction = notice.actionLabel == null,
            duration = snackbarDuration
        )
        if (
            result == SnackbarResult.ActionPerformed &&
            notice.undoToken != null
        ) {
            onUndo(notice.undoToken)
        }
        onNoticeHandled(notice.id)
    }

    Scaffold(
        snackbarHost = {
            SnackbarHost(hostState = snackbarHostState)
        }
    ) { padding ->
        Column(Modifier.padding(padding).padding(16.dp)) {
            OutlinedTextField(
                value = state.title,
                onValueChange = onTitleChange,
                label = { Text("Tiêu đề") },
                singleLine = true,
                enabled = !state.isSaving && !state.isUndoing,
                isError = state.titleError != null,
                supportingText = {
                    state.titleError?.let { Text(it) }
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("note-title")
                    .semantics {
                        state.titleError?.let { error(it) }
                    }
            )

            OutlinedTextField(
                value = state.content,
                onValueChange = onContentChange,
                label = { Text("Nội dung") },
                enabled = !state.isSaving && !state.isUndoing,
                isError = state.contentError != null,
                supportingText = {
                    state.contentError?.let { Text(it) }
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("note-content")
                    .semantics {
                        state.contentError?.let { error(it) }
                    }
            )

            Button(
                onClick = onSave,
                enabled = !state.isSaving && !state.isUndoing,
                modifier = Modifier.testTag("note-save")
            ) {
                Text(
                    when {
                        state.isUndoing -> "Đang hoàn tác"
                        state.isSaving -> "Đang lưu"
                        else -> "Lưu"
                    }
                )
            }

            Text("Phiên bản đã lưu: v${state.persistedRevision}")
        }
    }
}
~~~

**Đọc kỹ hành vi:** Khi Save chạy, nút và ô nhập bị khóa để tránh double submit; khi validation không hợp lệ thì nút **vẫn có thể nhấn** để hiện lỗi gần trường; lỗi được truyền vào `semantics.error`, không chỉ đổi viền đỏ. `LaunchedEffect` gọi `showSnackbar` khi `notice.id` xuất hiện, và chỉ gọi `onUndo` khi thực sự nhận `SnackbarResult.ActionPerformed`.

`SnackbarHostState.showSnackbar` là **suspending API**: nó đợi tới lúc người dùng thao tác hoặc Snackbar hết thời gian. Do đó không gọi từ thân Composable mà không qua effect/scope. Trong UI tests sẽ truyền `SnackbarDuration.Indefinite` để action không biến mất do clock thật trước khi test nhấn, còn production có thể dùng `Long` theo policy.

**Không biến `testTag` thành tên hiển thị duy nhất.** Tags giúp test định vị ổn định, còn label “Tiêu đề”, “Nội dung”, lỗi văn bản và button text là nội dung thực cho người dùng/TalkBack. Test phải kiểm cả sự tồn tại của UI node lẫn feedback hiển thị được.

**Caveat UI one-off notice:** Nếu host Activity/route bị recreate khi Snackbar đang hiển thị, một `notice` còn trong ViewModel có thể xuất hiện lại cho đến khi được đánh dấu handled. Đây là chính sách cần quyết định/test: một undo offer chỉ hợp lệ trong thời hạn và đúng revision, ViewModel/Repository vẫn phải validate; không dựa vào việc Snackbar hiện lên một hay hai lần để bảo đảm Undo chỉ thực thi một lần.

## 8. Repository contract: Save/Undo trả receipt chứ không trả Boolean mơ hồ

Để UI test được mà không phụ thuộc SQLite, tạo một cổng nghiệp vụ có thể thay bằng fake:

~~~kotlin
data class SaveReceipt(
    val identity: NoteIdentity,
    val committedRevision: Long,
    val savedOperationId: String,
    val undoToken: String
)

data class UndoReceipt(
    val identity: NoteIdentity,
    val committedRevision: Long,
    val restoredDraft: NoteDraft,
    val compensationOperationId: String
)

interface NoteEditorOperations {
    suspend fun save(
        identity: NoteIdentity,
        expectedRevision: Long,
        draft: NoteDraft
    ): SaveReceipt

    suspend fun undo(
        identity: NoteIdentity,
        undoToken: String
    ): UndoReceipt
}
~~~

`SaveReceipt` chỉ có sau khi **Room commit thành công**. Nếu `save()` ném lỗi, **không có SaveReceipt** và UI không phát Undo offer. `UndoReceipt` chỉ có sau khi **Room commit v6 + R6**.

`undoToken` là **opaque receipt reference** của app để chỉ đúng lần Save đã commit, không phải purchase token, access token hoặc URI. Backend/Repository vẫn phải xác minh owner, note, revision và quyền được Undo; client UI không thể quyết định bằng việc so chuỗi token đơn thuần.

### Vì sao không trả một Boolean?

~~~kotlin
// Thiết kế yếu: không biết phiên bản nào đã commit,
// không có cách Undo có kiểm soát.
suspend fun save(title: String, content: String): Boolean
~~~

Một Boolean không gắn kết với `noteId`, `accountScopeKey`, revision hoặc operation. Nếu callback của một Save cũ đến sau khi UI đã đổi sang note khác, UI có thể hiện “Đã lưu” sai màn. Receipt gắn identity và revision giúp ViewModel kiểm đối tượng trả về.

### Contract phải rõ về lỗi

| Kết quả Repository | ViewModel nên làm |
| --- | --- |
| `SaveReceipt`, đúng account/note, Room commit thành công | Cập nhật `persistedRevision`, hiện thành công + Undo |
| `IOException`/lỗi I/O tạm | Giữ draft, hiện lỗi có thể Retry |
| `RevisionConflictException` | Giữ draft, hướng người dùng xử lý phiên bản cũ |
| Validation server/domain không hợp lệ | Hiện lỗi phù hợp, không báo đã lưu |
| `CancellationException` | Truyền hủy; không tự suy đã rollback nếu thời điểm commit không rõ |
| Undo receipt hợp lệ | Render draft đã khôi phục từ note v6 |
| Undo stale/used/expired/wrong owner | Không ghi đè note mới, hiện thông báo Undo thất bại |

**Đặc biệt:** Một coroutine bị hủy *sau* transaction Save đã commit nhưng *trước* khi ViewModel nhận receipt là khả năng phải xử lý bằng **đọc lại Room** hoặc request ID idempotent. Không dùng logic “callback không tới = Save chắc chắn rollback” để quyết định xóa lệnh.

## 9. ViewModel điều phối validation, Save, báo lỗi và Undo

ViewModel quản lý input và trạng thái bất đồng bộ; Composable không được tự truy cập DAO hoặc biết cách rollback SQL. Ví dụ dưới đây tạo **một ViewModel cho một route/scope/note**; phần wiring DI/`SavedStateHandle` do ứng dụng tích hợp.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val operations: NoteEditorOperations,
    initial: NoteEditorUiState
) : ViewModel() {

    private val _state = MutableStateFlow(initial)
    val state: StateFlow<NoteEditorUiState> = _state.asStateFlow()

    private var noticeSequence = 0L
    private var activeUndoToken: String? = null

    private fun notice(
        message: String,
        actionLabel: String? = null,
        undoToken: String? = null
    ) = EditorNotice(
        id = ++noticeSequence,
        message = message,
        actionLabel = actionLabel,
        undoToken = undoToken
    )

    fun onTitleChange(value: String) {
        if (_state.value.isSaving || _state.value.isUndoing) return
        activeUndoToken = null // Draft mới: offer cũ hết hiệu lực UI.
        _state.update {
            it.copy(
                title = value,
                titleError = null,
                notice = null
            )
        }
    }

    fun onContentChange(value: String) {
        if (_state.value.isSaving || _state.value.isUndoing) return
        activeUndoToken = null
        _state.update {
            it.copy(
                content = value,
                contentError = null,
                notice = null
            )
        }
    }

    fun onSave() {
        val before = _state.value
        if (before.isSaving || before.isUndoing) return

        val checked = validateNoteInput(
            title = before.title,
            content = before.content
        )
        if (!checked.valid) {
            activeUndoToken = null
            _state.update {
                it.copy(
                    titleError = checked.titleError,
                    contentError = checked.contentError,
                    notice = null
                )
            }
            return
        }

        val requestedDraft = NoteDraft(
            title = before.title.trim(),
            content = before.content
        )

        activeUndoToken = null
        _state.update {
            it.copy(
                isSaving = true,
                titleError = null,
                contentError = null,
                notice = null
            )
        }

        viewModelScope.launch {
            try {
                val receipt = operations.save(
                    identity = before.identity,
                    expectedRevision = before.persistedRevision,
                    draft = requestedDraft
                )
                if (receipt.identity != before.identity) {
                    error("Receipt không đúng ghi chú")
                }

                if (_state.value.identity == before.identity) {
                    activeUndoToken = receipt.undoToken
                    _state.update {
                        it.copy(
                            isSaving = false,
                            persistedRevision =
                                receipt.committedRevision,
                            notice = notice(
                                message = "Đã lưu cục bộ",
                                actionLabel = "Hoàn tác",
                                undoToken = receipt.undoToken
                            )
                        )
                    }
                }
            } catch (cancelled: CancellationException) {
                _state.update {
                    if (it.identity == before.identity) {
                        it.copy(isSaving = false)
                    } else it
                }
                throw cancelled
            } catch (_: Exception) {
                activeUndoToken = null
                _state.update {
                    if (it.identity == before.identity) {
                        it.copy(
                            isSaving = false,
                            notice = notice(
                                "Không thể lưu. Hãy thử lại"
                            )
                        )
                    } else it
                }
            }
        }
    }

    fun onUndo(undoToken: String) {
        val before = _state.value
        if (before.isSaving || before.isUndoing) return
        if (activeUndoToken != undoToken) return

        activeUndoToken = null
        _state.update {
            it.copy(isUndoing = true, notice = null)
        }

        viewModelScope.launch {
            try {
                val receipt = operations.undo(
                    identity = before.identity,
                    undoToken = undoToken
                )
                if (receipt.identity != before.identity) {
                    error("Undo receipt không đúng ghi chú")
                }

                _state.update {
                    if (it.identity == before.identity) {
                        it.copy(
                            isUndoing = false,
                            title = receipt.restoredDraft.title,
                            content = receipt.restoredDraft.content,
                            persistedRevision =
                                receipt.committedRevision,
                            titleError = null,
                            contentError = null,
                            notice = notice("Đã hoàn tác")
                        )
                    } else it
                }
            } catch (cancelled: CancellationException) {
                _state.update {
                    if (it.identity == before.identity) {
                        it.copy(isUndoing = false)
                    } else it
                }
                throw cancelled
            } catch (_: Exception) {
                _state.update {
                    if (it.identity == before.identity) {
                        it.copy(
                            isUndoing = false,
                            notice = notice(
                                "Không thể hoàn tác; dữ liệu có thể đã đổi"
                            )
                        )
                    } else it
                }
            }
        }
    }

    fun onNoticeHandled(id: Long) {
        if (_state.value.notice?.id != id) return
        if (_state.value.notice?.undoToken == activeUndoToken) {
            activeUndoToken = null
        }
        _state.update {
            if (it.notice?.id == id) it.copy(notice = null) else it
        }
    }
}
~~~

**Các lựa chọn thiết kế đáng kiểm thử:**

- `onSave()` chụp **request snapshot** trước coroutine; không đọc lại `state.title` giữa chừng rồi vô tình gửi body của một lần nhập mới.
- `isSaving` được đặt thành true **trước** khi launch; lần click thứ hai trong cùng frame gặp state bận và không gọi `save()` lần nữa.
- Form không tự điều hướng rời màn ngay sau Save; nó báo **đã lưu cục bộ**, không tự cho rằng WorkManager đã đồng bộ server.
- `Undo` chỉ được nhận từ **action label của Snackbar thành công**, kèm opaque receipt. Nếu user bắt đầu gõ draft khác, ViewModel bỏ offer cũ ở UI; Repository vẫn có hàng rào revision.
- `onNoticeHandled` chỉ xóa đúng thông báo ID tương ứng, tránh một Snackbar cũ đóng làm mất thông báo mới.
- Các callback Repo xảy ra bất đồng bộ. Vì vậy cần kiểm identity và UI lifecycle; một kết quả của `scope-A` không được vẽ lên màn `scope-B`.
- `CancellationException` phải được rethrow; không chuyển tất cả cancellation thành “lỗi lưu” rồi tự retry.
- Đối với lỗi khi Save đã commit nhưng callback bị mất, ViewModel này chỉ báo một thông điệp chung. **Sản phẩm thật cần đọc Room để xác định commit và idempotency của request**, không suy chắc chắn dữ liệu vẫn v4 chỉ từ UI error.
- `activeUndoToken` chỉ sống cùng ViewModel. Khi process death, offer có thể hết hiệu lực theo chính sách; nếu muốn Undo tồn tại qua recreate cần lưu offer được ràng buộc owner/revision trong Repository, không chỉ trong RAM.
- Khi nhiều thao tác Undo chạy đồng thời giữa hai màn, **chỉ constraint/transaction của Repository** mới bảo đảm đúng; cờ busy trong một ViewModel không thay thế unique/expected revision trong DB.

### Route Compose nhận StateFlow một cách lifecycle-aware

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    NoteEditorScreen(
        state = state,
        onTitleChange = viewModel::onTitleChange,
        onContentChange = viewModel::onContentChange,
        onSave = viewModel::onSave,
        onUndo = viewModel::onUndo,
        onNoticeHandled = viewModel::onNoticeHandled
    )
}
~~~

Phần ứng dụng thật cần lấy ViewModel theo **route key** gồm `accountScopeKey` và `noteId`, hoặc một cơ chế reset/hủy pending callback khi đổi. Không dùng một singleton ViewModel không scoped để mở cùng `note-17` ở A/B mà không đổi identity.

## 10. Undo sau Save cần một transaction bù, không chỉ đổi StateFlow

Trong ca cơ sở, Save commit R5 và note v5. Người dùng bấm Undo sau đó, nhưng **R5 có thể đã được WorkManager gửi**; vì vậy không tự xóa command R5 rồi nói chưa từng có thay đổi.

### Hợp đồng nghiệp vụ Save và Undo

~~~mermaid
sequenceDiagram
    participant U as Compose UI
    participant V as ViewModel
    participant R as Repository
    participant DB as Room
    participant W as WorkManager
    participant API as Server

    U->>V: Nhập v5, bấm Save
    V->>R: save(scope-A,note-17,expected=v4)
    R->>DB: Transaction note v5 + R5 PENDING + undo offer
    DB-->>R: COMMIT
    R-->>V: SaveReceipt(v5,undoToken)
    V-->>U: Snackbar Đã lưu cục bộ [Hoàn tác]
    U->>V: Bấm Hoàn tác
    V->>R: undo(scope-A,undoToken)
    R->>DB: Check revision v5, offer chưa dùng
    R->>DB: Transaction note v6 (nội dung cũ) + R6 PENDING
    DB-->>R: COMMIT
    R-->>V: UndoReceipt(v6)
    V-->>U: Đã hoàn tác; nội dung trở lại bản v4
    W->>DB: Đọc R5 rồi R6 theo dependency
    W->>API: Gửi theo thứ tự hợp lệ, ACK từng command
~~~

`Undo` bù không “quay thời gian về revision 4”. Một lịch sử có thể là:

| Revision | Title/content | Operation | Trạng thái |
| --- | --- | --- | --- |
| **v4** | “Room cơ bản” / “Ghi chú phiên bản 4.” | Đã xác nhận trước bài | `syncedLocalRevision=4` |
| **v5** | “Room và Flow” / “Ghi chú phiên bản 5.” | R5 UPSERT | PENDING |
| **v6** | “Room cơ bản” / “Ghi chú phiên bản 4.” | R6 UPSERT | PENDING |

**Ngay sau Undo offline:** `localRevision=6`, `syncedLocalRevision=4`, outbox có **R5 và R6**, cả hai **chưa ACK**. Nếu server yêu cầu optimistic revision, Worker phải **gửi R5 trước R6** hoặc sử dụng một phép coalesce có chứng minh an toàn khi R5 chắc chắn chưa gửi và không có phụ thuộc. Với bài này **giữ cả R5/R6** để thể hiện rõ lịch sử.

### Transaction bù trong Room: thuật toán cần kiểm

~~~text
BEGIN Room transaction
  offer = loadUndoOffer(scope-A, undoToken)
  REQUIRE offer hợp lệ, chưa dùng, thuộc note-17
  current = loadNote(scope-A, note-17)
  REQUIRE current.localRevision == offer.savedRevision (=5)
  REQUIRE policy cho phép Undo ở thời điểm này

  UPDATE note-17:
      title = offer.previousTitle ("Room cơ bản")
      content = offer.previousContent ("Ghi chú phiên bản 4.")
      localRevision = 6

  INSERT outbox R6:
      owner=scope-A
      noteId=note-17
      targetLocalRevision=6
      payload=snapshot v6
      dependsOn=R5 (policy per-note order)
  MARK offer used
COMMIT
RETURN UndoReceipt(revision=6, restoredDraft)
~~~

Nếu bất kỳ bước nào thất bại, rollback **cả note v6 + R6 + mark offer used**. Không được để note hiển thị nội dung đã hoàn tác v6 nhưng thiếu lệnh sync hoặc đánh dấu undo token đã dùng khi transaction thất bại.

### Những case khiến Undo phải từ chối

- Người dùng đã lưu **v6 khác** trước khi bấm Undo của v5: không ghi đè bản mới.
- Token của **scope-A** được gửi từ UI đang hiển thị **scope-B**.
- Undo token đã được sử dụng bởi một màn khác.
- Offer hết hạn hoặc không còn quyền đọc/sửa ghi chú.
- Ghi chú bị xóa sau Save hoặc bị thay owner.
- Lỗi Room transaction khi insert R6 (unique/constraint/disk full).

**Không trao quyền Undo chỉ dựa trên `isSaving=false`.** Repo phải xác minh receipt và version; ViewModel chỉ là người điều phối.

### Undo bản nháp chưa lưu là nghiệp vụ khác

Một nút “Khôi phục bản đã lưu” trước khi Save có thể đặt draft UI trở lại `Room.note v4`, **không tạo R5/R6** vì chưa có commit mới. Test này chỉ kiểm state input/dirty flag và không có side effect Repository Save. Đừng trộn nó với Snackbar “Hoàn tác” sau khi đã lưu thành công.

## 11. Fake Repository dùng trong Compose UI test

Để kiểm click/feedback mà không cần chờ SQLite hay backend, dùng fake có thể chủ động trả success/failure và ghi nhận request. Fake này **không chứng minh atomicity của Room**; ta sẽ test Room thật riêng.

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import java.io.IOException

class FakeNoteEditorOperations : NoteEditorOperations {
    var saveCalls = 0
        private set
    var undoCalls = 0
        private set

    var failNextSave = false
    var failNextUndo = false

    // Test có thể giữ Save để quan sát nút bị disable.
    var pauseSaveUntil: CompletableDeferred<Unit>? = null

    val receivedDrafts = mutableListOf<NoteDraft>()
    val receivedIdentities = mutableListOf<NoteIdentity>()

    override suspend fun save(
        identity: NoteIdentity,
        expectedRevision: Long,
        draft: NoteDraft
    ): SaveReceipt {
        saveCalls++
        receivedDrafts += draft
        receivedIdentities += identity
        pauseSaveUntil?.await()

        if (failNextSave) {
            failNextSave = false
            throw IOException("Injected fake save failure")
        }

        check(identity == NoteIdentity("scope-A", "note-17"))
        check(expectedRevision == 4L)

        return SaveReceipt(
            identity = identity,
            committedRevision = 5L,
            savedOperationId = "R5",
            undoToken = "undo-offer-R5"
        )
    }

    override suspend fun undo(
        identity: NoteIdentity,
        undoToken: String
    ): UndoReceipt {
        undoCalls++
        if (failNextUndo) {
            failNextUndo = false
            throw IOException("Injected fake undo failure")
        }

        check(identity == NoteIdentity("scope-A", "note-17"))
        check(undoToken == "undo-offer-R5")
        return UndoReceipt(
            identity = identity,
            committedRevision = 6L,
            restoredDraft = NoteDraft(
                title = "Room cơ bản",
                content = "Ghi chú phiên bản 4."
            ),
            compensationOperationId = "R6"
        )
    }
}
~~~

**Giới hạn của fake:** Nó trả `v5`/`v6` cố định cho một fixture duy nhất, không có database, không lưu R5/R6, không xử lý concurrency hoặc linked revision. Nó chỉ để Compose UI test assert **sự kiện và state**; dùng fake này mà khẳng định server đã đồng bộ hoặc Room đã rollback là sai.

### Fixture ViewModel dùng lại

~~~kotlin
fun fixtureEditorState() = NoteEditorUiState(
    identity = NoteIdentity("scope-A", "note-17"),
    title = "Room cơ bản",
    content = "Ghi chú phiên bản 4.",
    persistedRevision = 4L
)
~~~

### Vì sao phải tách fake vào test?

Nếu đặt fake trong app production, các kiểm thử có thể vô tình chạy một chế độ “save thành công” không ghi DB. Nên đặt `FakeNoteEditorOperations` trong `src/androidTest` hoặc source set test chung được kiểm soát. Khi test tích hợp thật, thay fake bằng Repository Room có transaction; test không được âm thầm chuyển từ fake sang real qua global ServiceLocator không xác định.

## 12. Compose instrumentation test: dựng màn và thao tác bằng semantics

Với `createComposeRule()`, test render Composable thật và tương tác qua semantics tree. Đặt `NoteEditorViewModel`/`FakeNoteEditorOperations` ở test harness; ta không cần Activity ứng dụng thực cho những test độc lập này.

~~~kotlin
import androidx.compose.material3.SnackbarDuration
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextClearance
import androidx.compose.ui.test.performTextInput
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteEditorComposeTest {

    @get:Rule val rule = createComposeRule()

    private lateinit var vm: NoteEditorViewModel

    private fun mount(fake: FakeNoteEditorOperations) {
        vm = NoteEditorViewModel(fake, fixtureEditorState())

        rule.setContent {
            // Trong production dùng collectAsStateWithLifecycle.
            // Ở harness này composition luôn ở trạng thái active.
            val state by vm.state.collectAsState()

            NoteEditorScreen(
                state = state,
                onTitleChange = vm::onTitleChange,
                onContentChange = vm::onContentChange,
                onSave = vm::onSave,
                onUndo = vm::onUndo,
                onNoticeHandled = vm::onNoticeHandled,
                snackbarDuration = SnackbarDuration.Indefinite
            )
        }
    }

    private fun typeDraftV5() {
        rule.onNodeWithTag("note-title").performTextClearance()
        rule.onNodeWithTag("note-title")
            .performTextInput("Room và Flow")

        rule.onNodeWithTag("note-content")
            .performTextClearance()
        rule.onNodeWithTag("note-content")
            .performTextInput("Ghi chú phiên bản 5.")
    }

    @Test
    fun enteringTextUpdatesFormButDoesNotSaveYet() {
        val fake = FakeNoteEditorOperations()
        mount(fake)

        typeDraftV5()

        rule.onNodeWithTag("note-title")
            .assertTextContains("Room và Flow")
        rule.onNodeWithTag("note-content")
            .assertTextContains("Ghi chú phiên bản 5.")

        assertEquals(0, fake.saveCalls)
        assertEquals(4L, vm.state.value.persistedRevision)
    }

    @Test
    fun blankTitleShowsInlineErrorAndDoesNotCallSave() {
        val fake = FakeNoteEditorOperations()
        mount(fake)

        rule.onNodeWithTag("note-title").performTextClearance()
        rule.onNodeWithTag("note-title").performTextInput("   ")
        rule.onNodeWithTag("note-save").performClick()

        rule.onNodeWithText("Tiêu đề không được để trống")
            .assertIsDisplayed()
        assertEquals(0, fake.saveCalls)
        rule.onNodeWithText("Đã lưu cục bộ")
            .assertDoesNotExist()
        assertEquals(4L, vm.state.value.persistedRevision)
    }

    @Test
    fun successfulSaveShowsNoticeAndOffersUndo() {
        val fake = FakeNoteEditorOperations()
        mount(fake)
        typeDraftV5()

        rule.onNodeWithTag("note-save").performClick()
        rule.waitForIdle()

        rule.onNodeWithText("Đã lưu cục bộ")
            .assertIsDisplayed()
        rule.onNodeWithText("Hoàn tác")
            .assertIsDisplayed()

        assertEquals(1, fake.saveCalls)
        assertEquals(
            NoteDraft("Room và Flow", "Ghi chú phiên bản 5."),
            fake.receivedDrafts.single()
        )
        assertEquals(
            NoteIdentity("scope-A", "note-17"),
            fake.receivedIdentities.single()
        )
        assertEquals(5L, vm.state.value.persistedRevision)
        assertEquals(0, fake.undoCalls)
    }

    @Test
    fun saveFailurePreservesDraftAndAllowsRetry() {
        val fake = FakeNoteEditorOperations().apply {
            failNextSave = true
        }
        mount(fake)
        typeDraftV5()

        rule.onNodeWithTag("note-save").performClick()
        rule.waitForIdle()

        rule.onNodeWithText("Không thể lưu. Hãy thử lại")
            .assertIsDisplayed()
        rule.onNodeWithTag("note-title")
            .assertTextContains("Room và Flow")
        rule.onNodeWithTag("note-content")
            .assertTextContains("Ghi chú phiên bản 5.")

        assertEquals(1, fake.saveCalls)
        assertEquals(4L, vm.state.value.persistedRevision)
        rule.onNodeWithText("Hoàn tác")
            .assertDoesNotExist()

        // User chủ động thử lại: fake lần này thành công.
        rule.onNodeWithTag("note-save").performClick()
        rule.waitForIdle()

        assertEquals(2, fake.saveCalls)
        rule.onNodeWithText("Đã lưu cục bộ")
            .assertIsDisplayed()
        assertEquals(5L, vm.state.value.persistedRevision)
    }

    @Test
    fun undoActionInvokesRepositoryAndRestoresVisibleText() {
        val fake = FakeNoteEditorOperations()
        mount(fake)
        typeDraftV5()
        rule.onNodeWithTag("note-save").performClick()

        rule.onNodeWithText("Hoàn tác").assertIsDisplayed()
        rule.onNodeWithText("Hoàn tác").performClick()
        rule.waitForIdle()

        assertEquals(1, fake.saveCalls)
        assertEquals(1, fake.undoCalls)
        assertEquals(6L, vm.state.value.persistedRevision)
        rule.onNodeWithTag("note-title")
            .assertTextContains("Room cơ bản")
        rule.onNodeWithTag("note-content")
            .assertTextContains("Ghi chú phiên bản 4.")
        rule.onNodeWithText("Đã hoàn tác")
            .assertIsDisplayed()
    }
}
~~~

**Điểm cần đọc trong test:** `performTextInput` và `performClick` mô phỏng hành động người dùng thông qua Compose semantics. `assertTextContains` kiểm ô nhập đang có draft thật; `assertIsDisplayed` kiểm thông báo xuất hiện trong UI. `fake.saveCalls` chứng minh hành động Save có được gọi hay không; **không** chứng minh SQLite đã commit vì fake không có Room.

**Đối với test failure:** Sau `IOException`, UI vẫn chứa draft v5, còn `persistedRevision` vẫn 4. Test chỉ Retry sau khi người dùng click lần hai; không có timer tự lưu lại liên tục.

**Đối với test Undo:** Fake trả revision 6 + nội dung giống v4. Test chỉ kiểm **UI xử lý action/receipt**. Cần test Room thật để chứng minh R5/R6 xuất hiện và note v6 tồn tại trên đĩa.

### Hai điểm cần kiểm riêng trong production harness

- Nếu dùng `Hilt` hoặc custom ViewModel factory, dùng `createAndroidComposeRule<YourActivity>()` và inject fake theo cấu hình test của app để kiểm cả navigation/DI. Không dùng `createComposeRule` rồi tuyên bố đã kiểm màn Activity thật.
- Một TextField có thể có nhiều semantics nodes trong cây merged/unmerged. Nếu tag không trỏ đến node có `SetText` action, hãy in semantics tree (`printToLog`) và đặt tag đúng node; **không thêm vòng chờ ngẫu nhiên hoặc dùng tọa độ pixel** để lách một lỗi selector.

## 13. Kiểm thử validation chi tiết hơn

Kiểm một số input độc lập, tránh chỉ test duy nhất chuỗi rỗng:

| Input | Validation mong đợi | Số lần gọi Save |
| --- | --- | --- |
| Title `""` | “Tiêu đề không được để trống” | 0 |
| Title `"   "` | Cùng lỗi; `isBlank()` trả true | 0 |
| Title 80 đơn vị UTF-16 | Hợp lệ nếu content hợp lệ | 1 |
| Title 81 đơn vị UTF-16 | “Tiêu đề tối đa 80 ký tự” | 0 |
| Content 5.000 đơn vị UTF-16 | Hợp lệ | 1 |
| Content 5.001 đơn vị UTF-16 | “Nội dung tối đa 5000 ký tự” | 0 |
| Title `" Room và Flow "` | Hợp lệ; Save nhận `"Room và Flow"` sau trim | 1 |
| Content rỗng | Hợp lệ theo policy bài | 1 |
| Title chứa dấu/Unicode | Không vỡ dấu, form giữ dữ liệu | Theo độ dài/khác blank |
| Title đã từng lỗi, user gõ sửa | Inline title error được xóa khi sửa | Chưa Save |
| Content lỗi, user sửa đúng | Inline content error được xóa | Chưa Save |

Đối với field quá dài, không tự cắt silent một đoạn đã nhập rồi lưu; test phải quan sát policy rõ: **báo lỗi và không gọi Repository**, hoặc có hạn chế input chủ động được mô tả cho người dùng.

Một test unit không cần UI:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteEditorValidationTest {

    @Test
    fun whitespaceTitleIsInvalid() {
        val v = validateNoteInput("   ", "Nội dung")
        assertFalse(v.valid)
        assertEquals(
            "Tiêu đề không được để trống",
            v.titleError
        )
    }

    @Test
    fun titleAtLimitIsValid() {
        assertTrue(validateNoteInput("a".repeat(80), "").valid)
    }

    @Test
    fun titleOverLimitIsInvalid() {
        val v = validateNoteInput("a".repeat(81), "")
        assertFalse(v.valid)
        assertEquals("Tiêu đề tối đa 80 ký tự", v.titleError)
    }

    @Test
    fun contentOverLimitIsInvalid() {
        val v = validateNoteInput("OK", "b".repeat(5_001))
        assertFalse(v.valid)
        assertEquals(
            "Nội dung tối đa 5000 ký tự",
            v.contentError
        )
    }
}
~~~

**Không nhầm test unit với accessibility:** `validateNoteInput` trả lỗi đúng không chứng minh TalkBack đọc được lỗi. Cần Compose semantics test ở mục 19.

## 14. Đang Save: khóa input và chống gửi hai lần

Trong thực tế, thao tác Room/Repository có thể mất vài trăm mili giây; người dùng có thể nhấn Lưu liên tục, xoay màn hoặc rời route. Không được để mỗi click tạo một `R5` khác nhau chỉ vì UI chưa render trạng thái busy.

### Test với CompletableDeferred để giữ Save

Bổ sung vào `NoteEditorComposeTest` ở mục 12:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import androidx.compose.ui.test.assertIsNotEnabled
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun whileSavingInputAndButtonAreDisabledAndNoDuplicateSubmit() {
    val fake = FakeNoteEditorOperations().apply {
        pauseSaveUntil = CompletableDeferred()
    }
    mount(fake)
    typeDraftV5()

    rule.onNodeWithTag("note-save").performClick()
    rule.onNodeWithTag("note-save").assertIsNotEnabled()
    rule.onNodeWithTag("note-title").assertIsNotEnabled()
    rule.onNodeWithTag("note-content").assertIsNotEnabled()

    // Gọi trực tiếp để mô phỏng một event trùng
    // ngay khi UI đang bận, không cố click nút đã disabled.
    rule.runOnIdle { vm.onSave() }
    assertEquals(1, fake.saveCalls)
    assertEquals(4L, vm.state.value.persistedRevision)

    rule.runOnIdle {
        fake.pauseSaveUntil?.complete(Unit)
    }
    rule.waitForIdle()
    assertEquals(1, fake.saveCalls)
    assertEquals(5L, vm.state.value.persistedRevision)
}
~~~

**Test này chứng minh hai lớp guard:** Nút và TextField bị disable qua UI semantics; cả gọi `vm.onSave()` từ hai nơi cũng bị từ chối khi `isSaving=true`. Tuy nhiên, cờ trong ViewModel **không thay thế** khóa duy nhất/expected revision của Room hoặc idempotency nếu cùng note mở từ hai cửa sổ/thiết bị.

### Vì sao không đo bằng sleep?

`CompletableDeferred` biến một trạng thái đang Save thành điều kiện có thể điều khiển: fake không hoàn tất cho tới khi test chủ động `complete(Unit)`. `Thread.sleep(500)` không bảo đảm main dispatcher, thiết bị chậm hoặc animation đã đi đến đúng state; test có thể PASS ở máy phát triển nhưng flaky trên CI.

### Những điều còn phải test

- Click Save **một lần**, không có lần gọi thứ hai sau recomposition.
- Spinner/progress/label “Đang lưu” có accessibility announcement phù hợp; ví dụ tối thiểu có label nhưng sản phẩm có thể bổ sung indicator.
- Nhấn Back khi Save chạy: policy giữ draft hoặc cho Save tiếp tục ở Repository, không báo đã rollback nếu transaction đã commit.
- Khi Save kết thúc và màn vẫn hiển thị, nút bật lại; nếu người dùng đổi account, thông báo từ A không hiện trong B.
- Nếu Save trả lỗi, trường nhập phải được bật lại để sửa và Retry.
- Không dùng một timer để tự gọi Save lần hai chỉ vì Snackbar chưa hiện.

## 15. Undo thất bại phải giữ bản đã lưu và báo lỗi

Undo là một thao tác ghi mới: nó cũng có thể lỗi, hoặc mất hiệu lực khi người dùng/thiết bị khác đã tạo revision mới.

### Test UI Undo failure

Thêm vào `NoteEditorComposeTest`:

~~~kotlin
@Test
fun undoFailureDoesNotPretendContentWasRestored() {
    val fake = FakeNoteEditorOperations().apply {
        failNextUndo = true
    }
    mount(fake)
    typeDraftV5()
    rule.onNodeWithTag("note-save").performClick()
    rule.onNodeWithText("Hoàn tác").performClick()

    rule.waitForIdle()

    assertEquals(1, fake.saveCalls)
    assertEquals(1, fake.undoCalls)
    assertEquals(5L, vm.state.value.persistedRevision)
    rule.onNodeWithTag("note-title")
        .assertTextContains("Room và Flow")
    rule.onNodeWithTag("note-content")
        .assertTextContains("Ghi chú phiên bản 5.")
    rule.onNodeWithText(
        "Không thể hoàn tác; dữ liệu có thể đã đổi"
    ).assertIsDisplayed()
}
~~~

**Tại sao không tự restore text khi Undo lỗi?** Vì Room vẫn ở v5; nếu UI đặt text cũ mà không có commit bù, màn sẽ nói dối người dùng. Lỗi Undo không được xóa `R5` hoặc che khuất phiên bản đã lưu.

### Kiểm ID notice và thao tác bị lặp

| Tình huống | Kỳ vọng |
| --- | --- |
| Nhấn Undo một lần | Một lệnh Undo hợp lệ, receipt v6 |
| Nhấn liên tiếp trước phản hồi | `isUndoing`/token guard chặn lần 2 |
| Snackbar hết thời gian | Không tự gọi Undo |
| Notification success cũ đóng sau notification mới | Chỉ clear đúng `notice.id` |
| User nhập title mới trong lúc Snackbar Undo đang hiện | Offer cũ bị hủy ở UI; không ghi đè draft mới |
| App chuyển từ scope-A sang scope-B | Snackbar của A không kích hoạt Undo trên B |
| Undo token bị replay | Repository từ chối hoặc trả idempotent result đúng owner; không tạo R7 vô ý |
| Room đã có revision v6 do thao tác khác | Undo của v5 phải conflict, không overwrite v6 |

**Quan trọng:** Khi Snackbar timeout, việc không còn hiển thị Undo là quyết định UI. Nếu sản phẩm có menu **Lịch sử chỉnh sửa** cho Undo sau nhiều giờ, cần một contract riêng, không lấy lifetime của Snackbar làm thời hạn dữ liệu hoặc bảo mật.

## 16. ViewModel unit test với coroutine dispatcher được điều khiển

Compose test xác minh TextField và Snackbar, nhưng logic validation/concurrency vẫn nên có JVM unit test nhanh để chạy nhiều case. Với `viewModelScope`, cần dùng `kotlinx-coroutines-test` và thay `Dispatchers.Main` trong môi trường test; không phụ thuộc main looper trên JVM.

Một JUnit Rule tối thiểu:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

Một nhóm test với `runTest` và `runCurrent`:

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NoteEditorViewModelTest {

    @get:Rule
    val main = MainDispatcherRule()

    @Test
    fun validationStopsBeforeRepositoryCall() = runTest {
        val fake = FakeNoteEditorOperations()
        val vm = NoteEditorViewModel(
            fake,
            fixtureEditorState()
        )

        vm.onTitleChange(" ")
        vm.onSave()
        runCurrent()

        assertEquals(0, fake.saveCalls)
        assertEquals(
            "Tiêu đề không được để trống",
            vm.state.value.titleError
        )
        assertEquals(4L, vm.state.value.persistedRevision)
    }

    @Test
    fun successfulSaveMakesUndoOffer() = runTest {
        val fake = FakeNoteEditorOperations()
        val vm = NoteEditorViewModel(
            fake,
            fixtureEditorState()
        )
        vm.onTitleChange("Room và Flow")
        vm.onContentChange("Ghi chú phiên bản 5.")

        vm.onSave()
        assertTrue(vm.state.value.isSaving)
        runCurrent()

        assertEquals(1, fake.saveCalls)
        assertEquals(5L, vm.state.value.persistedRevision)
        assertEquals("Hoàn tác", vm.state.value.notice?.actionLabel)
        assertEquals("undo-offer-R5", vm.state.value.notice?.undoToken)
    }

    @Test
    fun failedSaveKeepsDraftAndOldRevision() = runTest {
        val fake = FakeNoteEditorOperations().apply {
            failNextSave = true
        }
        val vm = NoteEditorViewModel(
            fake,
            fixtureEditorState()
        )
        vm.onTitleChange("Room và Flow")
        vm.onContentChange("Ghi chú phiên bản 5.")
        vm.onSave()
        runCurrent()

        assertEquals(1, fake.saveCalls)
        assertEquals(4L, vm.state.value.persistedRevision)
        assertEquals("Room và Flow", vm.state.value.title)
        assertEquals(
            "Không thể lưu. Hãy thử lại",
            vm.state.value.notice?.message
        )
        assertNull(vm.state.value.notice?.undoToken)
    }

    @Test
    fun noticeFromOldIdCannotDismissNewNotice() = runTest {
        val fake = FakeNoteEditorOperations().apply {
            failNextSave = true
        }
        val vm = NoteEditorViewModel(
            fake,
            fixtureEditorState()
        )
        vm.onSave()
        runCurrent()
        val firstId = requireNotNull(vm.state.value.notice).id

        vm.onSave() // retry thành công
        runCurrent()
        val newId = requireNotNull(vm.state.value.notice).id

        vm.onNoticeHandled(firstId)
        assertEquals(newId, vm.state.value.notice?.id)
    }
}
~~~

**Lưu ý test scheduler:** Khi `Dispatchers.Main` được thay bởi `StandardTestDispatcher` dùng cùng scheduler với `runTest`, `runCurrent()` thực thi các coroutine đã được lên lịch tại thời điểm hiện tại. Dùng `advanceUntilIdle()` khi code có nhiều bước delay được kiểm soát; không trộn `Thread.sleep` với virtual time rồi chẩn đoán sai test.

Đoạn mã là ví dụ nhóm test; khi app thật có custom `ViewModelProvider.Factory`, nhớ inject fake và Main dispatcher đúng môi trường. Không tạo ViewModel bằng constructor trong production UI nếu cần DI/`SavedStateHandle`; test tạo trực tiếp để dễ điều khiển.

### Cần test riêng cancellation và kết quả không chắc chắn

- Nếu coroutine bị `CancellationException` trước commit, Repository phải rollback; ViewModel không được tự show `Đã lưu`.
- Nếu coroutine bị hủy sau DB commit nhưng trước callback UI, đọc lại Room/request identity để xác định trạng thái; test phải không giả định “UI nhận lỗi = DB chưa commit”.
- Khi đổi scope, callback A đến muộn phải không thay state B; hiện tại ViewModel tạo theo route, nhưng nếu tái sử dụng instance cần test đổi identity và bỏ response cũ.
- Nếu lỗi là **revision conflict**, nên có state riêng thay vì tất cả lỗi thành “Hãy thử lại”; không tự retry ghi đè dữ liệu mới.

## 17. Room integration: chứng minh Save v5 và Undo v6 thật sự bền vững

Trong ca thực tế, `NoteEditorOperations.save()` không được trả receipt trước khi lưu **note + outbox** trong `RoomDatabase.withTransaction`. `undo()` cũng phải có transaction bù bao gồm **note v6 + command R6 + mark offer used**.

### Schema logic và các bất biến

~~~text
notes:
  PK(accountScopeKey,noteId)
  title, content
  localRevision, syncedLocalRevision, serverRevision

note_outbox:
  PK(accountScopeKey,operationId)
  noteId, targetLocalRevision, payloadJson
  state=PENDING|NEEDS_USER_ACTION|...
  dependsOnOperationId?

undo_offer:
  PK(accountScopeKey,undoToken)
  noteId, savedRevision, savedOperationId
  previousTitle, previousContent
  usedAt?, expiresAt?
~~~

**Tối thiểu với fixture:** Trước Save, A.note-17 v4 và `syncedLocalRevision=4`; sau Save có A.note-17 v5 + R5 PENDING + undo offer R5; sau Undo có A.note-17 v6 với nội dung v4, **R5 và R6** PENDING, undo offer đã dùng. Ghi chú của B vẫn phải giữ nguyên.

### Logic Room trong hai transaction

~~~kotlin
// PSEUDOCODE có tên DAO do ứng dụng tự định nghĩa.
// Không phải implementation đầy đủ copy/paste.
suspend fun saveInRoom(
    identity: NoteIdentity,
    expectedRevision: Long,
    draft: NoteDraft
): SaveReceipt = db.withTransaction {
    val old = dao.findNote(identity)
        ?: error("Note không tồn tại")
    check(old.localRevision == expectedRevision)

    val next = expectedRevision + 1L
    val operationId = operationIds.newId()
    val undoToken = undoIds.newId()

    check(dao.updateNoteIfVersion(
        identity, expectedRevision, next, draft
    ) == 1)

    dao.insertOutbox(
        commandForSnapshot(
            identity, operationId, next, draft
        )
    )
    dao.insertUndoOffer(
        offerFor(
            identity, undoToken, operationId, next, old
        )
    )

    SaveReceipt(identity, next, operationId, undoToken)
}

suspend fun undoInRoom(
    identity: NoteIdentity,
    token: String
): UndoReceipt = db.withTransaction {
    val offer = dao.getUndoOffer(identity, token)
        ?: error("Undo offer không tồn tại")
    check(!offer.used && offer.isNotExpired())
    val current = dao.findNote(identity)
        ?: error("Note không tồn tại")
    check(current.localRevision == offer.savedRevision)

    val next = current.localRevision + 1L
    val original = NoteDraft(
        offer.previousTitle,
        offer.previousContent
    )
    val opId = operationIds.newId()

    check(dao.updateNoteIfVersion(
        identity,
        current.localRevision,
        next,
        original
    ) == 1)

    dao.insertOutbox(
        commandForSnapshot(
            identity, opId, next, original,
            dependsOn = offer.savedOperationId
        )
    )
    dao.markUndoOfferUsed(identity, token)

    UndoReceipt(identity, next, original, opId)
}
~~~

**Caveat:** Các phương thức `findNote(identity)`, `insertUndoOffer`, `commandForSnapshot`, `operationIds`, `isNotExpired` ở trên là **pseudocode**, không phải API Room/Android mặc định. Cần thêm Entities, DAO, indexes, serialization, DI và migration theo dự án. Đừng dùng `@Transaction` ở một DAO khác rồi để `undo` gọi hai DAO methods ngoài ranh giới.

### Test instrumentation với Room thật

Test dùng một file database có dữ liệu A/B và không cần network:

~~~text
Setup:
  A.note-17 = v4, title "Room cơ bản",
              content "Ghi chú phiên bản 4.",
              syncedLocalRevision=4, serverRevision=12.
  B.note-17 = v2 (khác owner, giữ nguyên).
  Không có R5/R6.
  Fake WorkManager = chưa chạy.

Step 1 — Save:
  Gọi Repository.save(scope-A,note-17,expectedRev=4,draft v5).
  Assert SaveReceipt.committedRevision == 5.
  Assert Room A.note-17 v5, title/content v5.
  Assert R5 PENDING và snapshot v5.
  Assert syncedLocalRevision vẫn 4.
  Assert undo offer đúng scope/note/rev 5.

Step 2 — Undo:
  Gọi Repository.undo(scope-A,receipt.undoToken).
  Assert UndoReceipt.committedRevision == 6.
  Assert Room A.note-17 v6 với nội dung/title v4.
  Assert outbox có R5 PENDING và R6 PENDING;
         R6.dependsOn == R5.
  Assert undo offer đã used.
  Assert B.note-17 giữ nguyên.

Step 3 — Reopen:
  Đóng DB, mở lại file DB cùng tên.
  Assert A.note-17 v6, R5 và R6 vẫn còn.
  Assert syncedLocalRevision vẫn 4.
  Không cần chạy WorkManager để đọc đúng local state.
~~~

**Hai negative tests bắt buộc:**

1. Sau Save v5, một sửa đổi khác đã commit **v6 khác**, rồi Undo của v5 đến muộn. Repository phải từ chối stale offer; giữ v6 mới, không tạo thêm R6 giả.
2. Chèn exception sau UPDATE note v6 nhưng trước INSERT R6, hoặc sau INSERT R6 trước mark offer used/commit. Room phải **rollback toàn bộ Undo**: note còn v5, R5 giữ nguyên, R6 vắng, offer chưa dùng để có thể retry hợp lệ.

**Không lấy UI fake test làm bằng chứng của các assert này.** Compose test chứng minh action/screen; Room instrumentation chứng minh DB transaction và dữ liệu thực.

## 18. Đồng bộ test đúng cách: không dùng Thread.sleep để đoán UI đã xong

Compose UI test có bộ đồng bộ với **recomposition, layout/draw và idling** của Compose. Tuy vậy **không phải mọi coroutine/network/database bên ngoài đều tự động trở nên idle** theo một quy tắc duy nhất. Test phải biết chờ vào điều kiện nào.

### Ba lớp thời gian

| Hoạt động | Cách test thích hợp | Không nên |
| --- | --- | --- |
| Compose frame/recomposition | `rule.waitForIdle()`, assertion node | `Thread.sleep(500)` |
| Delay/animation Compose clock | `rule.mainClock`, `advanceTimeBy` nếu cần và phù hợp | Đoán FPS/clock trên máy CI |
| Repository async/WorkManager HTTP/DB | Fake controllable, `CompletableDeferred`, `waitUntil`, test dispatcher, test driver | Cho mạng thật rồi hy vọng response kịp |

Nếu fake operation kết thúc ngay trên Main, `waitForIdle()` thường đủ cho ví dụ ở mục 12. Nhưng khi có việc chạy trên executor/IO riêng, Compose idle không nhất thiết chứng minh backend đã trả response. Hãy đợi trạng thái **có thể quan sát** (ViewModel state, DB record, WorkInfo) bằng deadline ngắn hợp lý, thay vì ngủ một khoảng cố định.

### Chờ điều kiện có ý nghĩa

~~~kotlin
// Trong Compose UI instrumentation test.
rule.onNodeWithTag("note-save").performClick()

rule.waitUntil(timeoutMillis = 5_000L) {
    vm.state.value.persistedRevision == 5L &&
        !vm.state.value.isSaving
}
rule.onNodeWithText("Đã lưu cục bộ")
    .assertIsDisplayed()
~~~

Giá trị **5.000 ms** là **timeout tối đa của test harness**, không là thời gian bắt buộc ứng dụng phải Save xong trong 5 giây. Trong sản phẩm thực, SLO/latency performance cần đo bằng bài test riêng và tập thiết bị thực; test UI nên ưu tiên xác minh **chuyển trạng thái đúng**.

### SnackbarDuration.Indefinite trong test

`SnackbarHostState.showSnackbar` có thời lượng Short/Long/Indefinite; với test nhấn action Hoàn tác, dùng `Indefinite` giúp button không biến mất vì độ trễ emulator. Trong production có thể dùng `Long` hoặc một thiết kế UX khác, nhưng **thời gian offer nghiệp vụ** phải được Repository kiểm riêng, không chỉ dựa vào timeout visual.

Đối với một Snackbar không có action, test nên kiểm thông báo xuất hiện rồi có thể bị dismiss; không khẳng định exact millisecond mà Material3 phải biến mất vì accessibility services và môi trường hệ thống có thể điều chỉnh timeout.

### Semantics tree và selector ổn định

Nếu `onNodeWithText("Lưu")` tìm thấy nhiều nút trong một màn phức tạp, test có thể nhấn sai. Dùng `Modifier.testTag("note-save")` cho thao tác được kiểm, nhưng đồng thời assert nhãn đúng. Khi selector không tìm thấy node editable, xem cây semantics merged và unmerged:

~~~kotlin
// Debug tại test; không dùng log này cho nội dung ghi chú thật.
rule.onRoot().printToLog("NOTE_EDITOR_SEMANTICS")
~~~

Ở test dữ liệu giả, log tree không chứa thông tin cá nhân. Với app thực có ghi chú nhạy cảm, hạn chế in toàn semantics tree vì TextField nội dung có thể bị đưa vào CI log.

**Tránh selector “phần tử thứ hai trong danh sách”** nếu vị trí không là contract UX. Định vị theo tag ổn định, text label, role/semantics, và scope theo cây con khi cần.

## 19. Kiểm thử lỗi có ngữ nghĩa và khả năng tiếp cận

Một viền đỏ là tín hiệu thị giác, nhưng người dùng sử dụng **TalkBack** hoặc độ tương phản kém cần được thông báo lỗi. Compose `OutlinedTextField` có `isError` và `supportingText`; thêm `Modifier.semantics { error(message) }` để bộc lộ error semantics.

### Assert error semantics không chỉ so text

~~~kotlin
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.onNodeWithTag

@Test
fun invalidTitleHasAccessibilityErrorSemantics() {
    val fake = FakeNoteEditorOperations()
    mount(fake)

    rule.onNodeWithTag("note-title").performTextClearance()
    rule.onNodeWithTag("note-save").performClick()

    rule.onNodeWithTag("note-title").assert(
        SemanticsMatcher.expectValue(
            SemanticsProperties.Error,
            "Tiêu đề không được để trống"
        )
    )
}
~~~

**Nếu test tìm sai node:** trong một TextField phức tạp, properties có thể nằm ở node merged/unmerged khác. Sử dụng `printToLog` trong môi trường fixture an toàn, rồi đặt testTag/semantics đúng vị trí thay vì bỏ assertion. Cây semantics là **API phục vụ trợ năng và test**, không phải một proxy cho mọi trải nghiệm TalkBack thực tế.

### Accessibility checklist cho form

| Hạng mục | Điều cần kiểm |
| --- | --- |
| Label của title | “Tiêu đề”, không chỉ hint biến mất khi đã nhập |
| Label của content | “Nội dung”, không chỉ một ô text không tên |
| Validation error | Text rõ + `SemanticsProperties.Error` |
| Nút Save | Nhãn “Lưu”; khi busy có trạng thái/nhãn phù hợp |
| Nút Undo | “Hoàn tác” trong Snackbar, đủ kích thước tương tác |
| Snackbar Save | Có thông điệp “Đã lưu cục bộ”; không ghi nhầm “Đã đồng bộ” |
| Snackbar failure | Báo “Không thể lưu. Hãy thử lại”, giữ draft |
| Focus | Sau lỗi, người dùng có thể tới field cần sửa bằng bàn phím/TalkBack |
| IME | Không có thao tác tự gửi/lưu ngoài ý định |
| Font scale 200% | Form còn cuộn/tương tác được, không bị che nút |
| Contrast | Trạng thái lỗi không dựa duy nhất vào màu đỏ |
| Ngôn ngữ | Text/số phiên bản phù hợp bản địa hóa |
| RTL | Bố cục/scaffold/action không bị che với locale RTL khi sản phẩm hỗ trợ |
| Keyboard | Enter/tab/Back không làm mất draft hoặc kích hoạt Save lặp |

Một `SemanticsMatcher` PASS không thay thế **thử TalkBack thực trên thiết bị**. Test tự động kiểm contract của UI; người kiểm thử cần xác nhận thứ tự focus, cách đọc lỗi và thao tác với bàn phím/thiết bị hỗ trợ.

## 20. Rotation, process death và account switch trong test

### Rotation không được xóa draft

Nếu người dùng đã gõ “Room và Flow” nhưng chưa Save, sau rotation UI cần giữ draft theo chính sách. Với ViewModel được scoped đúng route, state thường còn qua configuration change. Tuy nhiên khi Android **kill process**, ViewModel instance biến mất; muốn khôi phục draft phải dùng `SavedStateHandle`/`rememberSaveable` thích hợp hoặc một bản nháp bền vững trong Room.

**Không hứa SavedStateHandle luôn cứu được mọi dữ liệu:** saved state theo vòng đời/task và không bảo đảm sau mọi tình huống như force-stop/reboot hoặc process death trước khi state được lưu. Nội dung nhạy cảm/khối text lớn không nên nhồi vào Bundle vô hạn; cân nhắc lưu bản nháp cục bộ vào Room theo chính sách dữ liệu người dùng.

Kiểm:

~~~text
1. Mở A.note-17 v4.
2. Nhập draft v5, chưa Save.
3. ActivityScenario.recreate() / xoay thiết bị.
4. Assert title/content draft vẫn hiển thị.
5. Assert persistedRevision vẫn 4, Room chưa có R5.
6. Nhấn Save một lần.
7. Assert note v5+R5 chỉ được commit một lần.
~~~

`createComposeRule()` dựng UI độc lập nhưng **không đủ để chứng minh Activity navigation/rotation thật**; dùng `createAndroidComposeRule<YourActivity>()` kết hợp `ActivityScenario` khi cần. `StateRestorationTester` có thể kiểm `rememberSaveable` ở một Composable, nhưng không tự kiểm ViewModel/Room/OS process death.

### Đổi tài khoản A sang B

A và B có thể cùng `noteId=note-17`. Cần test **selected scope** và nguồn state:

~~~text
UI scope-A hiển thị note A v4.
User nhập draft A v5, không Save.
User chuyển scope-B.
UI B query đúng note-17(B), không hiển thị draft A.
Một callback Save A cũ đến muộn (nếu đã gửi trước switch).
UI B không hiển thị Snackbar "Đã lưu" của A.
Action "Hoàn tác" của A không được gọi cho B.
Trở lại A, draft/commit A theo policy; B không đổi.
~~~

Nếu sử dụng một ViewModel chung, cần `flatMapLatest` khi đổi owner và guard async response; tốt hơn là scoping ViewModel theo route identity. Khi WorkManager sync note, `accountScopeKey` gắn với outbox command, không đọc tài khoản hiện tại ở UI để đổi owner.

### Khi Save và navigation cạnh tranh

| Thời điểm | Kết quả đúng cần kiểm |
| --- | --- |
| Rời màn **trước khi nhấn Save** | Draft chưa commit; policy khôi phục/huỷ rõ |
| Nhấn Save rồi rời màn **trước commit** | Repository transaction còn/chấm dứt theo lifecycle/owner, không trả success giả |
| Save commit xong rồi callback UI bị hủy | Room có v5+R5, màn mới đọc lại DB để biết kết quả |
| Undo receipt đến sau khi đổi A→B | Không cập nhật UI B từ receipt A |
| Network bất ngờ có trở lại | Không tự đổi trạng thái UI thành Synced trước server ACK |

**Đọc Room khi kết quả không chắc chắn:** Bên ngoài transaction, cancellation hay navigation có thể khiến UI bỏ lỡ callback, nhưng **dữ liệu đã commit vẫn tồn tại**. Test phải đọc note/outbox thay vì suy từ Snackbar không hiển thị.

## 21. WorkManager/Room: Save, Undo và server ACK là ba mốc khác nhau

Khi đang offline, **nút Lưu vẫn có thể thành công cục bộ** nếu Room hoạt động. WorkManager đẩy các operation khi điều kiện mạng cho phép; UI “Đã đồng bộ” chỉ hiện sau khi backend ACK được ghi nhận đúng.

~~~mermaid
sequenceDiagram
    participant UI as Compose Form
    participant VM as ViewModel
    participant DB as Room note/outbox
    participant W as WorkManager
    participant API as Backend

    UI->>VM: Lưu draft v5
    VM->>DB: Transaction note v5 + R5
    DB-->>VM: COMMIT
    VM-->>UI: Đã lưu cục bộ [Hoàn tác]
    UI->>VM: Hoàn tác
    VM->>DB: Transaction note v6 + R6
    DB-->>VM: COMMIT
    VM-->>UI: Đã hoàn tác
    Note over DB: syncedLocalRevision vẫn 4
    Note over W: Khi có mạng, chọn R5 rồi R6 đúng dependency
    W->>API: R5(snapshot v5, operationId R5)
    API-->>W: ACK R5
    W->>DB: ACK revision v5, không xoá R6
    W->>API: R6(snapshot v6, operationId R6)
    API-->>W: ACK R6
    W->>DB: ACK revision v6
    DB-->>UI: Flow syncedLocalRevision=6
~~~

**Mốc ca cơ sở 09:04:** Chưa có bước WorkManager/ACK trong timeline, nên `syncedLocalRevision` vẫn **4**, `R5` và `R6` đều PENDING. Sơ đồ phía trên chỉ mô tả **diễn biến sau đó nếu có mạng**; không cộng kết quả ACK tương lai vào snapshot offline tại 09:04.

### Vì sao không xóa R5 khi Undo?

- R5 có thể đã được gửi nhưng response/receipt chưa về.
- Worker khác có thể đang giữ R5 in-flight.
- Server có thể đã áp dụng R5; nếu xóa local và chỉ giữ R6, backend optimistic revision/ordering có thể không nhất quán.
- Cần giữ idempotency key/receipt cho một operation đã phát sinh.

**Có thể coalesce không?** Có nếu ứng dụng thiết kế một cơ chế atomically biết chắc R5 **chưa từng gửi, chưa có dependency**, giữ audit và tính toàn vẹn; đó là một optimization riêng có test. Trong bài, giữ R5 và R6 để mọi hành vi đều quan sát được.

### Test WorkManager sau khi Save/Undo

1. Setup Room đúng fixture và app offline; Save/Undo thực hiện hai transaction thành công.
2. Assert **hai operation PENDING**, UI không báo synced.
3. Enqueue Worker với `NetworkType.CONNECTED`.
4. Fake server nhận R5 trước R6 cho cùng note, kiểm payload đúng revision.
5. Fake server ACK R5; Room vẫn còn R6 PENDING, `syncedLocalRevision` không tự nhảy tới 6.
6. Fake server ACK R6; Room cập nhật revision đã xác nhận phù hợp, hàng pending hết.
7. Restart Worker, assert không gửi lại các operation đã ACK; với response loss retry phải giữ operation ID và server idempotency.
8. Test account B có note trùng ID nhưng không bị gửi bằng credential A.

**Không bắt Compose UI test chờ Internet thật** để kiểm một nút Lưu. Test form với fake; test Room transaction với DB; test Worker/backend với fake server. Chỉ E2E có điều kiện mới kiểm tất cả cùng nhau.

## 22. Ma trận kiểm thử biểu mẫu, trạng thái và hoàn tác

Các ca dưới đây **độc lập** trừ khi đã ghi rõ là một chuỗi. Test phải có fixture A/B tách biệt, reset database/fake trước mỗi ca để tránh phụ thuộc thứ tự thực thi.

| Mã | Tình huống | Kết quả cần kiểm |
| --- | --- | --- |
| T01 | Mở A.note-17 v4 | Title/content v4 đúng, nút Save hiện |
| T02 | Gõ title v5 | TextField giữ đúng “Room và Flow”, chưa gọi Save |
| T03 | Gõ content v5 | TextField giữ “Ghi chú phiên bản 5.” |
| T04 | Nhấn Save với title rỗng | Inline error, repo call count = 0 |
| T05 | Title chỉ có khoảng trắng | Bị `isBlank` từ chối, không ghi DB |
| T06 | Title đúng 80 đơn vị UTF-16 | Hợp lệ |
| T07 | Title 81 đơn vị UTF-16 | Báo quá dài, không Save |
| T08 | Content đúng 5.000 đơn vị UTF-16 | Hợp lệ |
| T09 | Content 5.001 đơn vị UTF-16 | Báo quá dài |
| T10 | Content trống, title hợp lệ | Được phép theo policy bài |
| T11 | Title chứa Unicode/dấu tiếng Việt | Không mất ký tự khi nhập/lưu |
| T12 | Title có khoảng trắng đầu/cuối | Dữ liệu gửi Save được trim theo policy |
| T13 | User sửa field sau lỗi validation | Lỗi field được xóa khi sửa |
| T14 | Error semantics của title | `SemanticsProperties.Error` chứa thông điệp |
| T15 | Field bị lỗi nhưng chỉ đổi màu viền | Test semantics phải phát hiện thiếu thông báo |
| T16 | Nhấn Save hợp lệ | State chuyển `isSaving=true`, repo nhận 1 request |
| T17 | Trong lúc Saving, nhấn Lưu lần 2 | Nút disabled, không gọi Repo lần 2 |
| T18 | Trong lúc Saving, sửa input | TextField disabled, request snapshot không đổi |
| T19 | Recomposition khi Saving | Không tự gọi Save |
| T20 | Repo trả SaveReceipt v5 | UI báo “Đã lưu cục bộ”, revision v5 |
| T21 | Save success ở Room thật | Note v5 + R5 PENDING cùng commit |
| T22 | Save success offline | `syncedLocalRevision` vẫn 4 |
| T23 | Fake ném IOException khi Save | UI báo lỗi, giữ title/content draft v5 |
| T24 | Room rollback trước commit | Không có R5, note còn v4 |
| T25 | Save failure | **Không** có action Undo của Save chưa thành công |
| T26 | User nhấn Lưu lại sau lỗi tạm | Repo được gọi thêm đúng 1 lần |
| T27 | Retry thành công | UI báo SavedLocal, không báo Synced |
| T28 | Save callback của A đến muộn trên UI B | Không render notice/receipt A ở B |
| T29 | Snackbar success có “Hoàn tác” | Action hiển thị, accessible |
| T30 | Không nhấn Undo, Snackbar tự dismiss | Không tạo R6 |
| T31 | Nhấn Undo đúng receipt | Gọi repo.undo đúng một lần |
| T32 | Undo thành công với fake | UI trở lại text v4, persistedRevision=6 |
| T33 | Undo thành công với Room thật | Note v6, R5 và R6 PENDING |
| T34 | R6 là lệnh bù sau R5 | Thứ tự/dependency trên cùng note được giữ |
| T35 | Undo không làm server ACK tự động | `syncedLocalRevision` vẫn 4 khi offline |
| T36 | Undo ném IOException | UI báo lỗi, không giả vờ đã khôi phục |
| T37 | Undo token sai scope | Repository từ chối; không sửa note B |
| T38 | Undo token đã dùng | Không tạo R7 do double action |
| T39 | Undo offer đã hết hạn | Không ghi đè data; hiển thị thông báo |
| T40 | Sau Save v5 có một Save v6 khác | Undo của v5 bị conflict, không ghi đè v6 |
| T41 | User gõ sau khi Save notice đang mở | UI hủy offer cũ hoặc xử lý theo policy rõ |
| T42 | User xoay màn với draft chưa Save | Draft còn theo saved state policy, Room không có R5 |
| T43 | User xoay màn khi Undo notice đang mở | Không thực thi Undo hai lần do restore |
| T44 | Process bị kill trước Save commit | Đọc Room/rollback, không báo SavedLocal giả |
| T45 | Process bị kill sau Save commit trước callback | Room có v5+R5, reconciliation đúng |
| T46 | A/B có cùng note-17 | Input/receipt/outbox lọc theo account scope |
| T47 | WorkManager đã enqueue nhưng offline | UI vẫn là SavedLocal, không là Synced |
| T48 | WorkManager ACK R5 rồi R6 | Note synced tới v6 theo server receipt |
| T49 | Server response của R5 bị mất | Retry R5 cùng operationId, không skip R5 |
| T50 | Font scale lớn 200% | Các field và action vẫn dùng được/scroll |
| T51 | TalkBack đọc title/content/error | Label và error semantics rõ |
| T52 | Snackbar action bằng bàn phím | Tập trung và kích hoạt Hoàn tác được |
| T53 | Bàn phím đang mở, nhấn Save | Save thực thi một lần, không mất input |
| T54 | Test chạy với giao diện ngôn ngữ khác | Tag ổn định, text được đối chiếu resource đúng |
| T55 | UI test chạy chậm trên CI | Không dùng `Thread.sleep`/duration thật để đoán state |
| T56 | Compose fake test pass, Room integration fail | Đánh dấu lỗi data; không kết luận hệ thống hoàn chỉnh |
| T57 | WorkManager success nhưng R6 pending | Không báo Synced chỉ từ WorkInfo |
| T58 | Raw title/content trong Logcat/test screenshot | Kiểm privacy policy, dùng fixture giả |
| T59 | R4 từ note khác đang PENDING | Save/Undo R5/R6 không tự xóa R4 |
| T60 | DB migration giữa hai bản app | Không xóa pending outbox và undo offer hợp lệ |

### Bài test tối thiểu phải có trước khi qua STEP QA

- **T04/T14:** validation sai và error semantics đúng.
- **T16/T17:** một lần click Save, disable khi đang lưu.
- **T20/T21:** hiển thị success và Room commit note + outbox.
- **T23/T24/T25:** Save failure giữ draft, Room rollback, không show Undo.
- **T29/T31/T33:** Snackbar action gọi Undo, note v6 + R6 commit.
- **T36/T40:** Undo lỗi/stale không xóa hoặc ghi đè dữ liệu mới.
- **T42/T46:** draft qua rotation và không trộn scope A/B.
- **T47/T57:** trạng thái SavedLocal không bị nhầm với server Synced.

### Các phản ví dụ trong code review

| Phản ví dụ | Vì sao test phải bắt? | Hướng sửa |
| --- | --- | --- |
| `if (clicked) isSaved=true` trước khi Repository xong | Báo thành công giả khi DB rollback | Chỉ hiển thị SavedLocal sau receipt commit |
| `onClick { onSave(); onSave() }` | Tạo hai thao tác từ một click | Tách event, guard busy/idempotency |
| Gọi `save()` trong thân Composable | Recomposition có thể lưu nhiều lần | Chỉ từ event người dùng |
| `catch(Exception) { snackbar("Đã lưu") }` | Che lỗi với thông báo sai | Mapping failure riêng, không nuốt cancellation |
| Sau Save lỗi, reset draft từ Room | Người dùng mất bản sửa chưa lưu | Giữ draft, cho Retry |
| Snackbar Undo xuất hiện ngay cả khi Save lỗi | Không có operation hợp lệ để hoàn tác | Chỉ tạo offer khi commit |
| `onUndo { state.title = oldTitle }` | UI về cũ nhưng DB/outbox còn v5 | Transaction v6 + R6 |
| Xóa R5 khi Undo mặc định | R5 có thể in-flight/đã ACK | Giữ R5, tạo R6 hoặc coalesce an toàn |
| Undo v5 trong khi note đã v6 khác | Ghi đè sửa đổi mới | Check expected localRevision trong Room |
| Dùng `currentAccount` ở callback cũ | A callback tác động UI B | Route identity + repository owner check |
| Dùng fake DAO test để tuyên bố atomicity SQLite | Fake không có rollback thật | Room instrumented integration test |
| Dùng `Thread.sleep` đợi Snackbar | Test flaky theo thiết bị/CPU | Indefinite Snackbar + condition-driven wait |
| Chỉ dùng testTag, không có label/error semantics | Người dùng TalkBack khó sử dụng | Label + semantic error + manual accessibility |
| Coi WorkInfo.SUCCEEDED là Synced | Worker có thể hết lượt dù conflict còn | Đọc Room receipts, outbox và server state |
| Ghi raw note vào debug logs CI | Lộ dữ liệu ghi chú | Fixture giả, privacy/redaction trong test |

**Cách chẩn đoán sai đúng lớp:** Nếu test không tìm thấy field, xem semantics tree; nếu thấy Snackbar sai, kiểm ViewModel; nếu fake UI pass nhưng note/outbox lệch, kiểm Room transaction; nếu Room đúng nhưng server chưa cập nhật, kiểm WorkManager/outbox. Không dùng thêm delay để che một lỗi domain hoặc transaction.

## 23. Bài thực hành: nhập, lưu, báo lỗi và Hoàn tác note-17

**Dữ kiện ca cơ sở**, không được gộp với các biến thể độc lập cuối mục:

| Trường | Giá trị |
| --- | --- |
| Tài khoản | `scope-A`; note đích `note-17` |
| Note Room lúc 09:00 | v4, title **“Room cơ bản”**, content **“Ghi chú phiên bản 4.”** |
| Local/server revision | `localRevision=4`, `syncedLocalRevision=4`, `serverRevision=12` |
| Draft v5 | Title **“Room và Flow”**, content **“Ghi chú phiên bản 5.”** |
| Form | Title bắt buộc, tối đa 80 UTF-16; content tối đa 5.000 UTF-16 |
| Nút | “Lưu”; khi Save chạy thì disabled |
| Lần Save thành công | Note lên **v5** + outbox `R5 PENDING` cùng Room transaction |
| Snackbar success | **“Đã lưu cục bộ”** với action **“Hoàn tác”** |
| Undo hợp lệ | Note lên **v6** với title/content của v4 + `R6 PENDING`, có dependency theo note |
| WorkManager/network | **OFFLINE**, không có HTTP ACK trong timeline |
| Outbox ban đầu của note | R5/R6 chưa tồn tại |
| Scope B | Có note-17 riêng; không được thay đổi |
| Tên receipt Undo | `undo-offer-R5` (opaque fixture, không là credential) |
| Lỗi độc lập để thử sau | Fake `IOException` từ Save/Undo; không xảy ra trong ca success |

### Timeline yêu cầu test ca thành công

~~~text
09:00  UI: title="Room cơ bản", content="Ghi chú phiên bản 4."
       Room: A.note-17 v4; không R5/R6.

09:01  User nhập "Room và Flow" và
       "Ghi chú phiên bản 5."
       UI có draft v5, Room vẫn v4.

09:02  User nhấn Lưu.
       UI chuyển SAVING; disable textfields và Save.
       Room transaction commit A.note-17 v5 + R5 PENDING.
       Snackbar "Đã lưu cục bộ" [Hoàn tác].

09:03  User nhấn "Hoàn tác".
       Repository kiểm đúng receipt và note vẫn v5.
       Room transaction commit A.note-17 v6
       có nội dung/title cũ + R6 PENDING.
       Snackbar "Đã hoàn tác".

09:04  UI: title="Room cơ bản",
       content="Ghi chú phiên bản 4.",
       persistedRevision=6.
       Room: note v6; outbox=[R5,R6] PENDING.
       syncedLocalRevision vẫn 4 (offline).
       Note scope-B không đổi.
~~~

### Nhiệm vụ

1. Xác định **lúc nào draft đã đổi, lúc nào Room được ghi và lúc nào server được ACK** trong timeline. Vì sao `SAVED_LOCAL` khác `SYNCED`?
2. Viết `EditorValidation` cho title blank, title quá 80 đơn vị UTF-16 và content quá 5.000 đơn vị.
3. Viết Compose `OutlinedTextField` với label, giá trị controlled, inline error và error semantics. Cần những `testTag` nào?
4. Viết nút “Lưu” gửi `onSave`, bị disable trong lúc Save/Undo, nhưng vẫn cho nhấn để thấy lỗi validation khi input không hợp lệ.
5. Viết test nhập title/content v5, assert TextField hiển thị đúng và `saveCalls=0` trước click.
6. Viết test title `"   "` rồi click Save; assert lỗi xuất hiện và Repository không được gọi.
7. Sau click Save thành công, test phải assert những **ba tầng kết quả** nào: UI, ViewModel, Room?
8. Vì sao không thể nói “Đã đồng bộ” ngay khi Room tạo R5 PENDING, dù thiết bị có Wi-Fi?
9. Viết test giữ Save bằng `CompletableDeferred`, assert disabled và không gửi trùng khi gọi `onSave` lần hai.
10. Viết `LaunchedEffect` hiển thị `SnackbarHostState.showSnackbar` rồi chỉ gọi Undo khi `SnackbarResult.ActionPerformed`.
11. Khi bấm Undo thành công ở 09:03, nên sửa note về **revision 4** hay tạo **revision 6**? Vì sao?
12. Sau Undo thành công và vẫn offline, có **bao nhiêu operation** của note-17 trong outbox? Chúng là gì?
13. Tại sao không xóa R5 ngay khi người dùng Undo nếu R5 có thể đã gửi tới server?
14. Định nghĩa expected revision guard để Undo của v5 không ghi đè một Save v6 khác.
15. Viết UI test cho Undo thành công: assert `undoCalls=1`, title/content khôi phục, persistedRevision=6.
16. Viết UI test cho Undo failure: assert text vẫn v5 và thông báo lỗi, không báo Đã hoàn tác.
17. Tại sao test UI với fake không chứng minh transaction Room thật đã commit? Cần thêm test nào?
18. Nếu Activity xoay trước Save, bản nháp phải được quản lý bằng ViewModel/`SavedStateHandle` như thế nào?
19. Khi A và B cùng có `note-17`, những check nào ngăn Snackbar Undo của A ảnh hưởng UI B?
20. Vì sao `Thread.sleep(500)` không phải cách tốt để đợi Snackbar hoặc response?
21. Kiểm accessibility error semantics của trường title bằng cách nào ngoài assert text?
22. Nêu hai việc WorkManager phải bảo đảm khi xử lý R5 rồi R6 và hai việc WorkManager **không** thể bảo đảm thay cho Room/Backend.

### Tự đối chiếu: đáp án timeline cơ sở

| Thời điểm | UI | Room A.note-17 | Outbox của note-17 | Synced rev |
| --- | --- | --- | --- | --- |
| 09:00 | Form v4 | **v4**, nội dung cũ | R5/R6 vắng | **4** |
| 09:01 | **Draft v5**, chưa Save | Vẫn **v4** | R5/R6 vắng | **4** |
| 09:02 trong lúc Saving | Form khóa, chờ | Đang transaction | Chưa được coi là đã commit | **4** |
| **09:02 sau commit** | “Đã lưu cục bộ” + Undo | **v5**, nội dung mới | **R5 PENDING** | **4** |
| 09:03 lúc Undo | “Đang hoàn tác” | Transaction bù | R5 vẫn còn | **4** |
| **09:03 sau commit** | “Đã hoàn tác” | **v6**, nội dung giống v4 | **R5, R6 PENDING** | **4** |
| **09:04** | Form hiển thị text cũ | **v6**, không phải v4 | **Hai command** | **4** |

**Đáp án theo nhóm câu hỏi:**

- **Câu 1–4:** Validation chặn input sai trước Repository. Form controlled nhận state ViewModel; lỗi xuất hiện gần field với semantics, không chỉ viền đỏ. Room chỉ thay sau transaction commit; server chưa ACK trong bài.
- **Câu 5–7:** `performTextInput` và `performClick` kiểm tương tác; `saveCalls`/`StateFlow` kiểm event/state; Room integration kiểm note v5+R5 đã commit. Không dùng một assert duy nhất “Có Snackbar” để suy toàn hệ thống.
- **Câu 8–9:** `SAVED_LOCAL` là trạng thái local; Wi-Fi không phải receipt. `isSaving` disable form và chặn click trùng; test fake `CompletableDeferred` điều khiển rõ điểm hoàn tất.
- **Câu 10:** Chỉ khi Snackbar return `ActionPerformed` với receipt hợp lệ, gọi `onUndo(undoToken)`. Snackbar dismiss không tạo R6.
- **Câu 11–14:** Undo sau Save đã commit tạo **revision 6** với snapshot của v4 và một operation **R6 phụ thuộc R5**. Giữ R5 vì có thể đang in-flight/đã ACK. Transaction Undo kiểm `currentRevision==5`, receipt đúng owner và chưa dùng.
- **Câu 15–16:** Fake UI tests kiểm callback và rendering, còn Repository Undo cần test exception/rollback và stale-version với Room thật.
- **Câu 17:** Fake trả v5/v6 cố định, không có SQLite. Room integration kiểm withTransaction, unique constraints, outbox R5/R6 và close/reopen.
- **Câu 18–19:** ViewModel scoped theo account/note giữ draft qua rotation; `SavedStateHandle`/Room cho process death theo policy. Không dùng callback A hoặc undo offer A trong route B.
- **Câu 20–21:** `waitForIdle`, fake deferred, `waitUntil` và semantics assertion cho phép test ổn định/accessible. Sleep không chứng minh trạng thái.
- **Câu 22:** Worker cần giữ thứ tự per-note/dependency và idempotency khi retry; không thay transaction Room note+outbox và không được báo server ACK khi chưa nhận receipt hợp lệ.

### Biến thể độc lập A — Save ném IOException và transaction rollback

**Thay một dữ kiện:** Tại 09:02, Save lỗi trước Room commit. Không có Snackbar success hoặc R5.

**Đáp án:** UI giữ draft “Room và Flow”/“Ghi chú phiên bản 5.”, báo “Không thể lưu. Hãy thử lại”; `persistedRevision=4`, Room note v4, R5/R6 không có. Không được cho action Undo vì chưa có Save thành công. Sau người dùng thử lại, nếu transaction commit mới chuyển sang nhánh thành công.

### Biến thể độc lập B — title toàn khoảng trắng

**Thay input:** Người dùng nhập title `"   "`, content hợp lệ rồi nhấn Lưu.

**Đáp án:** `validateNoteInput` trả `"Tiêu đề không được để trống"`; UI hiện inline error và error semantics, `saveCalls=0`. Room vẫn v4, không R5/R6. Không phát hiện lỗi bằng việc chỉ nhìn viền đỏ.

### Biến thể độc lập C — Undo sau khi có bản sửa mới v6

**Thay lịch sử:** R5 đã commit v5; trước khi người dùng nhấn Undo của R5, một thao tác khác đã tạo **v6 khác**, có command hợp lệ khác.

**Đáp án:** Repository kiểm `current.localRevision=6` khác `offer.savedRevision=5` nên **từ chối Undo cũ**. Không ghi đè nội dung v6 mới và không tạo một R6 khác dưới receipt v5. UI báo cần xem lại dữ liệu.

### Biến thể độc lập D — Snackbar hết thời gian, không nhấn Undo

**Thay thao tác:** Sau Save thành công, Snackbar tự hết thời gian và người dùng không chọn action.

**Đáp án:** Không gọi `undo()`; Room giữ **note v5 + R5 PENDING**, `syncedLocalRevision=4`. Snackbar biến mất không đồng nghĩa rollback Save.

### Biến thể độc lập E — Đổi từ A sang B khi Save A đang chạy

**Thay lifecycle:** Người dùng bấm Save A, sau đó chuyển sang scope-B trước khi Repo trả receipt v5.

**Đáp án:** Lệnh Save được thực hiện/hoàn tác theo **scope-A** đã ghi trong request, tùy transaction/lifecycle; callback A không được hiện Snackbar hoặc Undo trên màn B. UI B chỉ đọc note B; không dùng token Undo A cho B. Khi mở lại A, đọc Room để xác định Save A đã commit hay chưa.

### Biến thể độc lập F — R5 đã ACK trước khi Undo

**Thay trạng thái mạng:** Tại 09:03, WorkManager đã gửi và được server ACK **R5** trước khi người dùng bấm Undo.

**Đáp án:** Undo vẫn là **một lần chỉnh sửa bù** nếu policy/receipt còn hợp lệ: tạo v6 + R6 để đưa server về nội dung cũ. R5 đã ACK không được tự “un-ACK” hoặc xóa receipt; R6 phải được gửi/ACK riêng. Server revision/expected revision được tính theo receipt mới của R5, không dùng cứng số revision trong ca offline.

### Biến thể độc lập G — Hoàn tác bản nháp chưa lưu

**Thay yêu cầu:** Người dùng gõ draft v5 nhưng **chưa nhấn Lưu**, sau đó bấm nút “Khôi phục bản đã lưu”.

**Đáp án:** Chỉ reset draft UI trở về nội dung `Room.note v4`; không tạo R5 hay R6 vì không có Save commit. Đây là thao tác khác với Snackbar Undo sau lưu, nên cần nhãn và test riêng.

## 24. Checklist trước khi phát hành, tài liệu chính thức và tổng kết

### Checklist cho một màn chỉnh sửa ghi chú đáng tin cậy

| Nhóm | Điều kiện cần đạt |
| --- | --- |
| **Dữ liệu nhập** | Title/content controlled từ một source of truth, không bị đổi nhầm qua recomposition |
| **Validation** | Input rỗng/giới hạn chiều dài được kiểm, không ghi Room khi invalid |
| **Thông báo lỗi** | Inline text + semantics error; không chỉ đổi màu viền |
| **Lưu** | Save thực hiện một lần, chặn click trùng khi busy |
| **Trạng thái busy** | Nút/fields disabled có chủ ý; có nhãn phù hợp |
| **Kết quả success** | Chỉ hiện SavedLocal sau khi transaction Room commit |
| **Kết quả failure** | Draft còn nguyên; không có Snackbar Undo từ lần Save chưa commit |
| **Snackbar** | Thông báo gắn ID, action được xử lý một lần, test không dựa vào timeout thật |
| **Hoàn tác** | Kiểm receipt/owner/revision; không sửa bản mới hơn |
| **Rollback Undo** | Nếu insert R6 lỗi, cả v6/R6/offer used phải rollback |
| **Outbox** | R5/R6 mang đúng snapshot, không tự xóa R5 khi có thể in-flight |
| **Offline** | Save/Undo local hoạt động, không tự báo synced |
| **ACK server** | Chỉ cập nhật syncedRevision khi có receipt hợp lệ theo operation |
| **Account** | A/B cùng note ID không trộn draft, callback, Undo offer hay WorkManager |
| **Rotation** | Draft chưa lưu giữ theo chính sách; không duplicate Save/Undo |
| **Process death** | Đọc Room để xác định commit; saved UI state chỉ hỗ trợ draft nhẹ |
| **Accessibility** | TalkBack đọc label/error, keyboard focus và large fonts dùng được |
| **Compose test** | Có validation, Save success/failure, Undo success/failure, busy và semantics |
| **ViewModel test** | Có fake operations, test dispatcher, retry và cancellation |
| **Room test** | Có transaction success/rollback, stale revision, close/reopen |
| **WorkManager test** | Có order/idempotency với R5/R6 và network constraint |
| **CI** | Test cô lập fixture, không `sleep` tùy ý, có diagnostics khi fail |
| **Privacy** | Không log nội dung ghi chú, token, raw URI hay ảnh chụp dữ liệu thật |
| **Release** | Không nhầm test fake PASS với hệ thống thực đã đủ coverage |

### Tài liệu Android/Kotlin nên đối chiếu

- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): test rules, `createComposeRule`, tương tác/assertions và thiết lập dependencies.
- [Android Developers — Compose testing APIs](https://developer.android.com/develop/ui/compose/testing/apis): tìm node, `performTextInput`, `performClick`, kiểm node.
- [Android Developers — Compose testing synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization): test clock, idling và đồng bộ UI.
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/semantics): semantics phục vụ accessibility và testing.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): labels, errors, traversal, thử với dịch vụ trợ năng.
- [Android Developers — Create a notification with Snackbar](https://developer.android.com/develop/ui/compose/quick-guides/content/create-snackbar-notification): `SnackbarHostState.showSnackbar`, action và thời lượng.
- [Material3 SnackbarHostState API](https://developer.android.com/reference/kotlin/androidx/compose/material3/SnackbarHostState): `SnackbarResult.ActionPerformed` và `Dismissed`.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): controlled inputs, state hoisting và recomposition.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): `rememberSaveable` và dữ liệu UI nhỏ.
- [Android Developers — SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): khôi phục state liên quan ViewModel khi được hệ thống hỗ trợ.
- [Android Developers — Coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): `viewModelScope` và `collectAsStateWithLifecycle`.
- [Android Developers — Room overview](https://developer.android.com/training/data-storage/room): Entity, DAO, database và nguồn dữ liệu cục bộ.
- [Android Developers — Test and debug Room databases](https://developer.android.com/training/data-storage/room/testing-db): kiểm SQLite transaction bằng database thật.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc đồng bộ bền vững, constraints và retry.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): test workers/constraints, không thay thế UI test.
- [Kotlinx Coroutines Test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, `StandardTestDispatcher`, virtual time và các hạn chế cần hiểu.

### Tóm tắt kiến thức quan trọng

Một màn nhập ghi chú có thể “trông đúng” nhưng vẫn **lưu sai hoặc làm mất dữ liệu** nếu test chỉ nhấn nút rồi tìm thông báo thành công. Với Jetpack Compose, cần kiểm từ **TextField và validation**, qua **trạng thái ViewModel**, đến **Room commit**. Khi Save lỗi, **giữ nguyên draft và không tạo Undo offer**. Khi Save thành công, **note v5 + R5 cùng commit**, UI báo **“Đã lưu cục bộ”** và mới có thể đề xuất **Hoàn tác**. Khi người dùng thật sự bấm action, Repository phải kiểm scope/revision/receipt rồi commit **note v6 với nội dung cũ + R6**, thay vì chỉ thay chữ trong TextField hoặc xóa R5 có thể đã gửi server.

UI test với fake giúp xác minh nhấn, nhập, Snackbar, busy và accessibility **một cách ổn định**; ViewModel unit test kiểm logic, Room integration kiểm dữ liệu bền vững và WorkManager test kiểm đồng bộ sau khi có mạng. Giữ các ranh giới này rõ ràng giúp bài kiểm thử vừa nhanh, dễ chẩn đoán vừa bảo vệ được dữ liệu ghi chú khi người dùng nhập sai, lưu lỗi, hoàn tác, xoay màn hoặc chuyển tài khoản.













