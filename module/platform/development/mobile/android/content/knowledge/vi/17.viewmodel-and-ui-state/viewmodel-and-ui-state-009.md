# Kiểm tra ViewModel khi tải ban đầu thất bại rồi thử lại

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, màn hình **Danh sách ghi chú** thường cần tải dữ liệu trước khi người dùng có thể đọc hoặc chỉnh sửa. Nếu lần tải đầu tiên thất bại do mất mạng, lỗi máy chủ hoặc nguồn dữ liệu cục bộ chưa sẵn sàng, ứng dụng phải **hiển thị lỗi có nghĩa và cho người dùng thử lại**. Quan trọng hơn, thao tác Thử lại cần tạo một lần tải mới thật sự, không mắc kẹt ở trạng thái lỗi, không hiển thị nội dung cũ như thể đã tải thành công và không phát hàng loạt yêu cầu khi người dùng chạm liên tiếp.

Bài học thuộc chương **ViewModel và UI state** hướng dẫn cách kiểm tra hành vi này ở nhiều mức: mô hình `UiState`, luồng lệnh trong `ViewModel`, **fake repository** có thể sắp đặt kết quả tải, unit test điều khiển coroutine và Compose UI test cho màn hình lỗi. Ví dụ cũng chỉ rõ ranh giới với **Room**, trạng thái offline và **WorkManager** trong ứng dụng ghi chú có đồng bộ nền.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các trạng thái `Loading`, `Error`, `Empty`, `Content` và chuyển đổi đúng khi lần tải đầu thất bại.
2. Thiết kế `ViewModel` đưa ra `StateFlow<NotesUiState>` chỉ đọc, xử lý `retry()` và bảo vệ khỏi việc gửi nhiều lần tải chồng nhau.
3. Viết fake repository trả kết quả theo kịch bản: **lần đầu ném lỗi, lần hai trả dữ liệu**.
4. Dùng `MainDispatcherRule`, `runTest`, `runCurrent` và `CompletableDeferred` để kiểm tra trạng thái theo thời điểm mà không dựa vào `Thread.sleep()`.
5. Kiểm tra rằng màn hình Compose hiển thị thông báo lỗi, nút **Thử lại** và callback đúng; phân biệt unit test, UI test và integration test.
6. Nhận biết khi nào **tải lại màn hình** khác với **đồng bộ dữ liệu nền**, tránh nhầm lỗi mạng với việc mất dữ liệu đã lưu bằng Room.

**Tình huống xuyên suốt:** ứng dụng ghi chú có màn hình Danh sách. Repository nhận nhiệm vụ tải một danh sách `Note`. Lượt gọi đầu gặp lỗi giả lập; lượt gọi tiếp theo thành công với hai ghi chú. Bài tập dùng repository có hàm `suspend loadNotes()` để quan sát chính xác hai lần gọi. Trong sản phẩm offline-first, Room có thể cung cấp `Flow` cục bộ và việc làm mới mạng có state riêng; phần mở rộng được trình bày ở cuối bài.

## 2. Xác định hành vi mong đợi trước khi viết test

Luồng thử nghiệm cơ bản:

```text
Người dùng mở màn hình Danh sách ghi chú
            │
            ▼
ViewModel khởi tạo → Loading
            │ gọi repository.loadNotes() [lượt 1]
            ▼
Repository trả lỗi (ví dụ IOException)
            │
            ▼
Error("Không tải được ghi chú. Hãy thử lại.")
            │ UI hiện nút Thử lại
            │ người dùng bấm
            ▼
Loading (xóa thông báo lỗi cũ)
            │ gọi repository.loadNotes() [lượt 2]
            ▼
Repository trả về [Note(42), Note(43)]
            │
            ▼
Content(notes=[...]); UI hiện danh sách
```

Điều cần kiểm tra không chỉ là câu “sau retry thì có danh sách”, mà là **toàn bộ những bất biến quan trọng**:

| Thời điểm | UI state mong đợi | Số lần gọi repository | Điều không được xảy ra |
| --- | --- | ---: | --- |
| Vừa tạo ViewModel | `Loading` | 0 hoặc 1 tùy cách lập lịch coroutine; trong test chuẩn bị kiểm soát được | Hiện danh sách như đã tải xong khi chưa có dữ liệu. |
| Lượt tải đầu kết thúc bằng lỗi | `Error` | 1 | Ứng dụng crash; lộ stack trace cho người dùng; hiển thị nhầm `Empty`. |
| Người dùng bấm Thử lại | `Loading` ngay khi nhận lệnh | Lượt 2 được lên lịch | Giữ nguyên Error không đổi hoặc tạo nhiều lệnh trùng. |
| Lượt tải hai thành công | `Content` có đúng danh sách | 2 | Hiển thị lỗi cũ hoặc ghi chú trùng. |
| Nhấn Thử lại khi đã Content | Vẫn `Content` với API ví dụ chỉ cho retry từ Error | Không tăng | Gọi lại vì callback vô tình bị kích hoạt nhiều lần. |

**Chỉ đếm số request không đủ:** một ViewModel có thể gọi đúng hai lần nhưng không phát `Error` hoặc không xóa trạng thái lỗi sau lần thành công. **Chỉ kiểm tra text cuối cũng không đủ:** UI có thể hiển thị dữ liệu giả trước khi repository trả kết quả. Bài kiểm thử nên quan sát **state cuối, những state trung gian cần thiết và số lượt gọi**.

## 3. Thiết kế UI state bằng kiểu bất biến

Với màn hình **chưa có dữ liệu đáng tin cậy trước lần tải đầu**, có thể dùng một kiểu `sealed interface` để biểu diễn các trạng thái loại trừ nhau:

```kotlin
// com/example/notes/ui/NotesUiState.kt
package com.example.notes.ui

import com.example.notes.domain.Note

sealed interface NotesUiState {
    data object Loading : NotesUiState
    data class Content(val notes: List<Note>) : NotesUiState
    data object Empty : NotesUiState
    data class Error(val message: String) : NotesUiState
}
```

Đây là Kotlin có hỗ trợ `data object` (Kotlin 1.9 trở lên); nếu dự án dùng phiên bản cũ, có thể khai báo `object Loading` và `object Empty`. `Content`, `Error` giữ dữ liệu bất biến của chính trạng thái đó. `Error` chỉ nên chứa **thông điệp an toàn cho người dùng**, không chép nguyên lỗi HTTP/database hoặc thông tin nhạy cảm ra giao diện.

| State | Ý nghĩa | Gợi ý UI |
| --- | --- | --- |
| `Loading` | Chưa xác định được kết quả tải hiện tại; đang chờ. | Progress indicator và lời “Đang tải ghi chú”. |
| `Error(message)` | Lần tải kết thúc không thành công; cần hành động tiếp. | Thông điệp, nút “Thử lại”. |
| `Empty` | Tải **thành công** nhưng danh sách rỗng. | Empty state “Chưa có ghi chú”. |
| `Content(notes)` | Tải thành công với dữ liệu. | Danh sách ghi chú có key ổn định. |

**Không đồng nhất “danh sách rỗng” với “tải thất bại”.** Người dùng chưa tạo ghi chú phải nhận `Empty`, còn không thể truy cập nguồn dữ liệu là `Error`. Nếu chỉ dùng `List<Note> = emptyList()` và một boolean `isLoading` mà không có phân biệt lỗi, màn hình có thể hiển thị sai “Chưa có ghi chú” khi mạng hỏng.

### 3.1. State liên tục khác sự kiện người dùng

`NotesUiState` là **state hiện tại**, phù hợp đưa ra bằng `StateFlow`. Lệnh `retry()` là **sự kiện do người dùng yêu cầu**; UI gọi qua callback. Đừng đặt lệnh tải trong body của Composable chỉ vì trạng thái đang là Error, vì recomposition có thể xảy ra nhiều lần.

```text
ViewModel.uiState: StateFlow<NotesUiState> ──► Compose NotesScreen
                                                   │
                                    người dùng nhấn "Thử lại"
                                                   │
                                                   ▼
                                            ViewModel.retry()
                                                   │
                                                   ▼
                                          Repository.loadNotes()
                                                   │
                                                   └──► StateFlow cập nhật
```

## 4. Đặt ranh giới repository để có thể thay nguồn thật bằng fake

Ví dụ dùng model và interface độc lập với Android UI:

```kotlin
// com/example/notes/domain/NotesRepository.kt
package com.example.notes.domain

data class Note(val id: Long, val title: String)

interface NotesRepository {
    suspend fun loadNotes(): List<Note>
}
```

Trong ứng dụng thực, implementation có thể gọi DAO Room, API từ xa hoặc kết hợp cache và mạng. Ở bài học này, `loadNotes()` **chỉ trả một kết quả cho một lần gọi**, giúp xác định chính xác lượt tải thứ nhất và lượt Thử lại. Fake có thể mô phỏng lỗi mà không yêu cầu kết nối mạng, không đụng tới dữ liệu Room của người dùng.

**Điểm thiết kế:** interface diễn tả hành vi mà màn hình cần. Nếu ViewModel tự tạo `Room.databaseBuilder(...)` hoặc Retrofit trong constructor, unit test sẽ phải khởi tạo cả hạ tầng ấy. Truyền `NotesRepository` vào ViewModel khiến cùng một mã xử lý lỗi/retry chạy được với implementation thật và fake.

## 5. ViewModel: tự tải ban đầu, chỉ Thử lại khi lỗi

`ViewModel` dưới đây nhận repository qua constructor, bắt đầu tải trong `init`, đưa ra `StateFlow` chỉ đọc và không cho phép hai lần tải chạy đồng thời. Không gọi `loadNotes()` ở Composable.

```kotlin
// com/example/notes/ui/NotesViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.domain.NotesRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val _uiState =
        MutableStateFlow<NotesUiState>(NotesUiState.Loading)
    val uiState: StateFlow<NotesUiState> = _uiState.asStateFlow()

    private var loadJob: Job? = null

    init {
        load()
    }

    fun retry() {
        // Chỉ retry đúng từ lỗi trong mô hình của bài học.
        if (_uiState.value !is NotesUiState.Error) return
        load()
    }

    private fun load() {
        // Các sự kiện từ UI thông thường đến trên Main; không xử lý
        // nhiều luồng gọi hàm này đồng thời trong ví dụ.
        if (loadJob?.isActive == true) return

        _uiState.value = NotesUiState.Loading
        loadJob = viewModelScope.launch {
            try {
                val notes = repository.loadNotes()
                _uiState.value = if (notes.isEmpty()) {
                    NotesUiState.Empty
                } else {
                    NotesUiState.Content(notes)
                }
            } catch (cancelled: CancellationException) {
                // Coroutine bị hủy không đồng nghĩa với lỗi tải cần retry.
                throw cancelled
            } catch (error: Exception) {
                _uiState.value = NotesUiState.Error(
                    "Không tải được ghi chú. Hãy thử lại."
                )
            }
        }
    }
}
```

### 5.1. Vì sao xử lý như vậy?

1. `MutableStateFlow` có giá trị đầu là `Loading`; Compose không cần đoán “null nghĩa là đang tải”.
2. `viewModelScope.launch` quản lý coroutine trong vòng đời ViewModel. Nếu ViewModel được clear, scope bị hủy; không giữ công việc UI trong một `GlobalScope` không có chủ sở hữu.
3. `catch (CancellationException) { throw cancelled }` bảo toàn coroutine cancellation; không biến việc rời màn hình thành thông báo lỗi cần người dùng sửa.
4. Khi lỗi mạng hoặc nguồn dữ liệu ném `Exception` khác, ViewModel đưa ra thông điệp thân thiện và giữ khả năng retry.
5. `retry()` chỉ chấp nhận khi state là `Error`; sau khi bấm, state trở lại `Loading` trước khi coroutine thực sự chạy. Nút Thử lại vì vậy không tiếp tục khả dụng trong thời gian chờ.
6. `loadJob?.isActive` ngăn xếp nhiều lượt tải khi công việc trước đang chạy. Ví dụ giả định sự kiện UI được gọi theo tuần tự trên Main; nếu có nhiều nguồn gọi từ các thread, cần thêm cơ chế tuần tự hóa ở tầng sở hữu state.

**Lưu ý về quy tắc lỗi:** ví dụ bắt `Exception` để đưa ra Error chung; ứng dụng thật nên phân loại lỗi cần retry (mạng tạm thời) và lỗi không nên retry vô hạn (ví dụ xác thực bị từ chối). Trạng thái `Error` cũng có thể chứa `canRetry` và lời hướng dẫn riêng theo hợp đồng repository, nhưng không nên hiển thị raw stack trace.

### 5.2. Bảo vệ việc retry không phát yêu cầu trùng

Ngay khi bấm Thử lại, `_uiState.value` chuyển thành `Loading`. Nếu người dùng nhấn tiếp:

- Nếu callback chỉ gọi `retry()`, lần thứ hai thấy state không còn `Error` và **không làm gì**.
- Nếu còn một `loadJob` đang hoạt động, hàm `load()` cũng có hàng rào chống gửi chồng.
- Khi lượt retry thất bại, state lại thành `Error` và người dùng có thể chủ động thử thêm lần nữa.

Đây là bảo vệ ở ViewModel cho **một màn hình**. Nó không chứng minh repository/backend không có request khác, không tạo bảo đảm idempotency cho thao tác **ghi dữ liệu**. Bài này tải danh sách (đọc), nên retry tương đối an toàn; đối với lệnh tạo/đặt hàng, phải có chính sách chống gửi trùng và đối soát riêng.

## 6. Compose: hiển thị đúng Error, Loading và nút Thử lại

Phần Route thu thập `StateFlow` theo lifecycle rồi truyền giá trị và callback cho component thuần:

```kotlin
// com/example/notes/ui/NotesRoute.kt
package com.example.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    NotesScreen(state = state, onRetry = viewModel::retry)
}
```

`collectAsStateWithLifecycle()` thuộc thư viện `lifecycle-runtime-compose`; nó giúp việc thu thập state phù hợp với vòng đời màn hình. `NotesScreen` không biết repository là Room, HTTP hay fake:

```kotlin
// com/example/notes/ui/NotesScreen.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesScreen(
    state: NotesUiState,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    when (state) {
        NotesUiState.Loading -> {
            Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    CircularProgressIndicator()
                    Text("Đang tải ghi chú")
                }
            }
        }

        is NotesUiState.Error -> {
            Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text(
                        text = state.message,
                        style = MaterialTheme.typography.bodyLarge
                    )
                    Button(onClick = onRetry) {
                        Text("Thử lại")
                    }
                }
            }
        }

        NotesUiState.Empty -> {
            Box(modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text("Chưa có ghi chú")
            }
        }

        is NotesUiState.Content -> {
            LazyColumn(
                modifier = modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(state.notes, key = { it.id }) { note ->
                    Text(
                        text = note.title,
                        style = MaterialTheme.typography.titleMedium
                    )
                }
            }
        }
    }
}
```

Mọi nhánh đều dựa vào **state đã được ViewModel phát**, không dùng `remember` giữ một bản sao độc lập. Nút “Thử lại” chỉ có trong Error; khi `retry()` đổi state sang Loading, UI sẽ không còn nút đó và hiện tiến trình. Tên nút là text rõ nghĩa, hỗ trợ thao tác bằng TalkBack và UI test mà không cần mô tả icon.

**Không khởi chạy tải trong body Composable** bằng cách kiểm tra `if (state is Error) repository.loadNotes()`; recomposition không phải sự kiện người dùng và có thể xảy ra nhiều lần.

## 7. Fake repository có thể sắp xếp lỗi trước, thành công sau

Để kiểm thử tình huống cụ thể, fake trả các kết quả được định trước theo **thứ tự mỗi lần gọi**. Không cần internet, Room hoặc thiết bị. Ta định nghĩa ba loại phản hồi: thành công, thất bại và tạm chờ qua một cổng `CompletableDeferred` để mô phỏng request chưa hoàn tất.

```kotlin
// src/test/.../ScriptedNotesRepository.kt
package com.example.notes.fakes

import com.example.notes.domain.Note
import com.example.notes.domain.NotesRepository
import java.util.ArrayDeque
import kotlinx.coroutines.CompletableDeferred

sealed interface LoadReply {
    data class Data(val notes: List<Note>) : LoadReply
    data class Failure(val error: Exception) : LoadReply
    data class Wait(val result: CompletableDeferred<List<Note>>) : LoadReply
}

class ScriptedNotesRepository(
    vararg scripted: LoadReply
) : NotesRepository {
    private val replies = ArrayDeque<LoadReply>().apply {
        addAll(scripted.asList())
    }

    var callCount: Int = 0
        private set

    override suspend fun loadNotes(): List<Note> {
        callCount++
        check(replies.isNotEmpty()) {
            "Test chưa chuẩn bị kết quả cho lượt tải số " + callCount
        }

        return when (val reply = replies.removeFirst()) {
            is LoadReply.Data -> reply.notes
            is LoadReply.Failure -> throw reply.error
            is LoadReply.Wait -> reply.result.await()
        }
    }
}
```

Ví dụ tạo fake cho kịch bản đầu lỗi rồi retry thành công:

```kotlin
val fake = ScriptedNotesRepository(
    LoadReply.Failure(IOException("Mạng giả lập không khả dụng")),
    LoadReply.Data(
        listOf(
            Note(42L, "Kế hoạch offline"),
            Note(43L, "Kiểm tra bản dựng")
        )
    )
)
```

Đoạn ví dụ ngắn này cần import `java.io.IOException`, `Note` và các lớp fake theo package. Khi gọi lần thứ nhất, fake ném `IOException`. Lần thứ hai, fake trả đúng hai ghi chú. Biến `callCount` giúp xác nhận thật sự có **hai lượt tải**, không phải UI tự biến lỗi thành content.

**Giới hạn của fake:** nó mô phỏng những phản hồi bạn đã viết, không tự kiểm tra SQL query, xử lý Retrofit, kết nối mạng thực hay tiến trình Android bị thu hồi. Fake dùng `ArrayDeque` và biến đếm thông thường, nên ví dụ giả định các lời gọi tuần tự theo điều phối test; nếu test chủ động gọi repository đồng thời từ nhiều thread, cần đồng bộ hóa fake cho phù hợp.

## 8. Unit test chuẩn bị Main dispatcher để kiểm soát coroutine

`viewModelScope` chạy trên Main dispatcher. Khi unit test JVM không có Android Main Looper, cần **thay `Dispatchers.Main` bằng TestDispatcher**, rồi khôi phục sau mỗi test.

```kotlin
// src/test/.../MainDispatcherRule.kt
package com.example.notes.testing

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
    private val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
```

Các test dùng `runTest` sau khi rule đã thay Main, nên có thể dùng cùng `TestCoroutineScheduler` của TestDispatcher. Với `StandardTestDispatcher`, coroutine do `launch` tạo ra **được xếp lịch chứ không chạy ngay**; `runCurrent()` chạy các công việc đã sẵn sàng tại thời điểm ảo hiện tại, giúp kiểm tra chính xác từng bước:

```text
Tạo ViewModel (init lên lịch load)
    │ assert Loading
    ▼
runCurrent()      → fake lượt 1 ném IOException → assert Error
    │
    ├── retry()   → assert Loading, lên lịch lượt 2
    ▼
runCurrent()      → fake lượt 2 trả danh sách → assert Content
```

Không dùng `Thread.sleep(1000)` hoặc thời gian thực để “chờ đủ lâu”: test sẽ chậm và dễ sai khi máy CI bận. `advanceUntilIdle()` hữu ích để chạy toàn bộ công việc đang được lập lịch khi không cần dừng tại trạng thái trung gian.

## 9. Unit test trọng tâm: ban đầu lỗi, Thử lại thành công

Mã test dưới đây dùng JUnit4 và `kotlinx-coroutines-test`. Nó kiểm tra đủ **trạng thái đầu, lỗi, retry/loading, thành công và số lượt gọi**:

```kotlin
// src/test/.../NotesViewModelTest.kt
package com.example.notes.ui

import com.example.notes.domain.Note
import com.example.notes.fakes.LoadReply
import com.example.notes.fakes.ScriptedNotesRepository
import com.example.notes.testing.MainDispatcherRule
import java.io.IOException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModelTest {
    @get:Rule val mainRule = MainDispatcherRule()

    @Test
    fun initialFailure_thenRetry_returnsContent() = runTest {
        val expectedNotes = listOf(
            Note(42L, "Kế hoạch offline"),
            Note(43L, "Kiểm tra bản dựng")
        )
        val fake = ScriptedNotesRepository(
            LoadReply.Failure(IOException("Mất kết nối thử nghiệm")),
            LoadReply.Data(expectedNotes)
        )
        val viewModel = NotesViewModel(fake)

        // Coroutine khởi tạo chưa được thực thi với StandardTestDispatcher.
        assertEquals(NotesUiState.Loading, viewModel.uiState.value)
        runCurrent()
        assertEquals(1, fake.callCount)
        assertEquals(
            NotesUiState.Error("Không tải được ghi chú. Hãy thử lại."),
            viewModel.uiState.value
        )

        viewModel.retry()
        assertEquals(NotesUiState.Loading, viewModel.uiState.value)
        runCurrent()

        assertEquals(2, fake.callCount)
        assertEquals(
            NotesUiState.Content(expectedNotes),
            viewModel.uiState.value
        )

        // Ở Content, retry() không làm tăng lượt gọi.
        viewModel.retry()
        runCurrent()
        assertEquals(2, fake.callCount)
    }
}
```

Kết quả đúng nghĩa là:

- **Lượt đầu có xảy ra** (`callCount == 1`), nhưng lỗi không làm test crash; ViewModel chuyển sang Error.
- **Nhấn Thử lại** làm ViewModel quay về Loading, không giữ text lỗi cũ.
- **Lượt thứ hai có xảy ra** (`callCount == 2`) và Content chứa đúng danh sách mà fake cung cấp.
- **Không tự tải thêm** khi màn hình đã Content vì API `retry()` chỉ cho phép thử lại từ Error.

**Lưu ý về StateFlow:** StateFlow có thể gộp các giá trị đến quá nhanh nếu một collector chậm. Ở test trên ta đọc `uiState.value` tại các điểm được kiểm soát bởi scheduler, nên xác nhận được state tại những thời điểm đó. Điều này **không có nghĩa** mọi collector UI chắc chắn sẽ quan sát từng state trung gian khi công việc thực tế hoàn thành gần như tức thời.

## 10. Kiểm tra những trường hợp dễ bị bỏ sót

### 10.1. Người dùng nhấn Thử lại liên tiếp khi request thứ hai còn chạy

Nếu mock/fake trả kết quả tức thời, rất khó quan sát trạng thái **đang retry**. `CompletableDeferred` cho phép giữ request thứ hai ở trạng thái chưa hoàn tất:

```kotlin
// Đặt thêm phương thức này trong NotesViewModelTest (đã có mainRule/import).
@Test
fun repeatedRetryWhileLoading_startsOnlyOneNewRequest() = runTest {
    val gate = CompletableDeferred<List<Note>>()
    val fake = ScriptedNotesRepository(
        LoadReply.Failure(IOException("Lượt đầu lỗi")),
        LoadReply.Wait(gate)
    )
    val viewModel = NotesViewModel(fake)
    runCurrent()
    assertEquals(NotesUiState.Error("Không tải được ghi chú. Hãy thử lại."),
        viewModel.uiState.value)

    viewModel.retry() // bắt đầu retry
    viewModel.retry() // bị bỏ qua vì state đã Loading
    runCurrent()      // fake lượt hai bắt đầu chờ gate
    viewModel.retry() // vẫn không tạo lượt thứ ba

    assertEquals(2, fake.callCount)
    assertEquals(NotesUiState.Loading, viewModel.uiState.value)

    val resultNotes = listOf(Note(42L, "Ghi chú phục hồi"))
    gate.complete(resultNotes)
    runCurrent()

    assertEquals(NotesUiState.Content(resultNotes), viewModel.uiState.value)
    assertEquals(2, fake.callCount)
}
```

**Vì sao test quan trọng?** Nếu nút Thử lại hiển thị nhầm hoặc một sự kiện bị gửi lặp, ViewModel vẫn cần bảo vệ số lượt tải. Test xác nhận hàng rào ở **logic xử lý sự kiện**, không chỉ việc nút trong Compose có `enabled = false`.

### 10.2. Retry lần hai vẫn lỗi

Một test khác có thể cho fake trả: `Failure → Failure → Data`. Kỳ vọng sau lượt hai vẫn là Error, nút Thử lại tiếp tục khả dụng và lần thứ ba thành công. Không dùng `retry()` để tạo vòng lặp tự động vô hạn; nếu sản phẩm có auto-retry với exponential backoff, phải thiết kế chính sách riêng và kiểm tra số lượt/timing.

### 10.3. Retry thành công nhưng danh sách rỗng

Cho fake trả: `Failure → Data(emptyList())`. Kết quả đúng là `NotesUiState.Empty`, **không phải Error** và cũng không phải Content với thông báo “tải thất bại”. Test này bảo vệ ý nghĩa Empty khi nguồn trả kết quả rỗng hợp lệ.

### 10.4. Cancellation không phải lỗi tải

Nếu `viewModelScope` bị hủy do màn hình/owner bị clear, lời gọi suspend hỗ trợ cancellation sẽ dừng; `CancellationException` phải được ném lại. Không hiển thị “Không tải được” chỉ vì người dùng chủ động rời màn hình. Trong các tình huống tải thật, HTTP client có thể dừng chờ nhưng tác động ở server (nếu có) không được suy ra từ cancellation.

### 10.5. Thời điểm lỗi, trạng thái UI và phản hồi accessibility

Đừng để màn hình kẹt ở spinner nếu repository lỗi, và đừng chỉ đổi màu để biểu thị lỗi. Thông điệp cần ngắn, dễ hiểu, có nút Thử lại đủ vùng chạm. Test logic có thể xác nhận Error, UI test có thể xác nhận text/action, còn TalkBack và thao tác thật xác nhận người dùng có tiếp cận được phản hồi.

## 11. Compose UI test: nút Thử lại thực sự gửi yêu cầu

Do `NotesScreen` nhận `NotesUiState` và callback thuần, có thể kiểm tra nó mà không cần tạo ViewModel:

```kotlin
// src/androidTest/.../NotesScreenTest.kt
package com.example.notes.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NotesScreenTest {
    @get:Rule val composeRule = createComposeRule()

    @Test
    fun errorScreenShowsRetryButtonAndSendsEvent() {
        var retryCount = 0
        composeRule.setContent {
            MaterialTheme {
                NotesScreen(
                    state = NotesUiState.Error(
                        "Không tải được ghi chú. Hãy thử lại."
                    ),
                    onRetry = { retryCount++ }
                )
            }
        }

        composeRule.onNodeWithText("Không tải được ghi chú. Hãy thử lại.")
            .assertIsDisplayed()
        composeRule.onNodeWithText("Thử lại")
            .assertIsDisplayed()
            .assertHasClickAction()
            .performClick()

        composeRule.runOnIdle { assertEquals(1, retryCount) }
    }
}
```

Kiểm thử này chứng minh **UI hiển thị đúng thông điệp và phát một callback khi click**, chứ chưa chứng minh ViewModel sẽ gọi repository. Bài unit test ở mục 9 kiểm chứng phần ViewModel. Nếu muốn một kiểm thử tích hợp từ UI đến ViewModel, có thể tạo ViewModel với fake trong test instrumented, đưa vào Route và xác nhận danh sách sau khi nhấn nút; hãy phân biệt rõ mục tiêu và chi phí của từng lớp test.

### 11.1. Một ma trận kiểm thử ngắn

| Lớp kiểm thử | Đầu vào | Assertion quan trọng |
| --- | --- | --- |
| Unit ViewModel | `Failure → Data(notes)` | Loading → Error → Loading → Content; đúng 2 lần gọi. |
| Unit ViewModel | `Failure → Wait(gate)` | Khi retry đang chờ, nhấn lặp không tăng số request. |
| Unit ViewModel | `Failure → Data(emptyList())` | State Empty, không nhầm Error. |
| Unit ViewModel | `Failure → Failure` | Vẫn là Error, có thể retry tiếp theo chính sách. |
| Compose UI | `Error(message)` | Thông báo và nút Thử lại hiện; click gọi callback. |
| Compose UI | `Loading` | Text loading và progress; không còn nút Thử lại. |
| Integration (nếu có) | Repository thật + Room/API thử nghiệm | Mapping, lỗi I/O, trạng thái cache và kết quả refresh đúng. |

## 12. Khi ứng dụng có Room, offline-first và WorkManager

Ví dụ ở trên cố tình xem tải như **một lời gọi trả về kết quả**. Với sản phẩm Android thực tế, nên phân biệt hai loại công việc:

- **Đọc từ Room:** DAO thường cung cấp `Flow<List<NoteEntity>>`. Khi có cache hợp lệ, UI có thể hiển thị danh sách ngay cả khi mạng mất. Lỗi mạng **không nhất thiết** có nghĩa danh sách cục bộ biến mất.
- **Refresh từ server:** repository có thể lấy dữ liệu mới rồi cập nhật Room; khi mạng lỗi, nên mô tả chính xác “Không thể làm mới; đang hiển thị dữ liệu trên thiết bị” nếu cache vẫn sử dụng được.
- **Đồng bộ nền qua WorkManager:** công việc gửi thay đổi khi có mạng là một tiến trình có vòng đời khác với tải màn hình. Việc `WorkManager.enqueue(...)` thành công không chứng minh server đã xử lý; UI cần state như chờ đồng bộ/đang đồng bộ/đã xác nhận hoặc lỗi theo dữ liệu thật.

### 12.1. State có nội dung cũ cần mô hình khác

Khi đã có ghi chú cache, không nên chuyển sang một màn hình Error toàn bộ rồi che hết nội dung nếu chỉ có **refresh mạng** bị lỗi. Khi đó có thể thiết kế UI state như:

```kotlin
data class CachedNotesUiState(
    val notes: List<Note> = emptyList(),
    val isRefreshing: Boolean = false,
    val refreshError: String? = null
)
```

Ở mô hình này, `notes` vẫn được hiển thị trong lúc làm mới; `refreshError` có thể hiện như thông báo phụ kèm hành động Thử lại. **Đừng trộn mô hình cached-refresh này với `NotesUiState` sealed đơn giản mà không xác định chính sách**, vì hai cách biểu diễn phục vụ hai tình huống khác nhau.

### 12.2. Khi process bị hủy hoặc màn hình được tạo lại

ViewModel sống qua thay đổi cấu hình trong phạm vi owner phù hợp, nhưng **không sống qua process death**. Sau khi process được tạo lại, phải lấy dữ liệu từ nguồn bền vững như Room hoặc tải lại theo chính sách. `SavedStateHandle` phù hợp lưu những tham số nhỏ để dựng lại màn hình (ví dụ bộ lọc hoặc ID ghi chú), **không thay thế Room để lưu toàn bộ danh sách**.

Trong bài học này, khi tạo một ViewModel mới, `init { load() }` sẽ khởi chạy tải lại; unit test không giả định state Error trước đó tự tồn tại qua một instance mới. Nếu sản phẩm cần khôi phục trạng thái, phải có yêu cầu nghiệp vụ rõ và cơ chế bền vững/saved state tương ứng.

## 13. Những lỗi kiểm thử thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ assert “có danh sách sau retry”. | Không biết lỗi ban đầu có xuất hiện hay lượt tải thứ hai có diễn ra không. | Assert Error, Loading, Content và `callCount == 2`. |
| Dùng `Thread.sleep()` để đợi load. | Test chậm, phụ thuộc tốc độ CI, dễ chập chờn. | `runTest`, `runCurrent()` và cổng chờ giả. |
| Dùng fake luôn trả thành công. | Không thử được đường lỗi ban đầu. | Script `Failure → Data` hoặc `Failure → Failure`. |
| Bắt mọi `Exception` kể cả cancellation rồi hiện Error. | Người dùng rời màn hình bị xem là tải thất bại. | Bắt/ném lại `CancellationException` trước. |
| Gọi `retry()` từ body Composable khi state Error. | Recomposition có thể kích hoạt tải lặp. | Gọi qua `onClick = onRetry`. |
| Không bảo vệ nhiều lần nhấn Thử lại. | Tạo request trùng, kết quả đến lệch thứ tự. | State machine và guard load đang chạy; test bằng gate. |
| Biến thất bại tải thành Empty. | Người dùng tưởng không có ghi chú. | Phân biệt lỗi I/O với danh sách rỗng hợp lệ. |
| Lưu thẳng exception.message lên UI. | Có thể lộ endpoint, nội dung kỹ thuật hoặc thông tin nhạy cảm. | Chuẩn hóa thông điệp an toàn, log chẩn đoán có kiểm soát. |
| Cho ViewModel tự tạo Room/Retrofit. | Test bắt buộc có hạ tầng thật, khó mô phỏng lỗi. | Constructor injection với repository interface. |
| Test Compose chỉ kiểm tra nút mà không test ViewModel. | Biết UI phát callback nhưng không biết retry có tải lại. | Kết hợp UI test và unit ViewModel. |
| Khi offline xóa cache khỏi màn hình mặc dù Room còn dữ liệu. | Sai ngữ nghĩa offline-first. | Tách cached content và trạng thái refresh. |
| Test chạy với fake rồi kết luận Room/WorkManager production đúng. | Fake không kiểm tra SQL, migration hay scheduling thực. | Thêm integration test đúng ranh giới. |

## 14. Bài thực hành và tự đối chiếu

**Đề bài.** Ứng dụng ghi chú có `NotesViewModel` hiển thị danh sách trong Jetpack Compose. Lần tải đầu tiên ném `IOException`, ứng dụng phải báo “Không tải được ghi chú. Hãy thử lại.”. Khi người dùng nhấn **Thử lại**, lần tải thứ hai trả về:

```text
[
  Note(id=42, title="Kế hoạch offline"),
  Note(id=43, title="Kiểm tra bản dựng")
]
```

**Nhiệm vụ:**

1. Vẽ sơ đồ các trạng thái từ khi tạo ViewModel đến khi hiện đủ hai ghi chú. Giải thích vì sao lỗi lần đầu không phải Empty.
2. Định nghĩa interface `NotesRepository` và fake trả `Failure → Data` theo đúng thứ tự. Không dùng Room/Retrofit thật trong unit test.
3. Viết ViewModel sử dụng `StateFlow<NotesUiState>`, tự tải ban đầu và có `retry()` chỉ hoạt động khi state Error. Bảo vệ khỏi yêu cầu tải trùng trong lúc Loading.
4. Dùng `MainDispatcherRule` và `runTest`, viết assertion trước/sau `runCurrent()`. Kiểm tra **đúng hai lần gọi repository** và Content có đúng hai ghi chú.
5. Thêm test người dùng nhấn Thử lại ba lần trong khi lượt tải thứ hai còn chờ. Fake dùng `CompletableDeferred`; giải thích tại sao chỉ có một request retry thực sự.
6. Kiểm tra UI Compose: ở Error có text/nút Thử lại; sau callback chuyển Loading rồi Content; không gọi lại repository từ body Composable.
7. Giả sử app lưu dữ liệu trong Room và làm mới qua mạng: nếu offline nhưng Room còn ghi chú, đề xuất cách hiển thị **cache + lỗi refresh** thay vì che toàn bộ nội dung.

### Gợi ý tự đối chiếu

| Phần cần đạt | Kết quả mong đợi |
| --- | --- |
| Trạng thái ban đầu | `Loading` được phát từ lúc tạo ViewModel. |
| Lượt 1 lỗi | Fake ném `IOException`, ViewModel phát `Error` có thông điệp thân thiện. |
| Nhấn Thử lại | `retry()` từ Error đưa state về `Loading`, lên lịch lượt gọi thứ hai. |
| Lượt 2 thành công | `Content` chứa đúng 2 ghi chú có ID 42 và 43; `callCount == 2`. |
| Nhấn lặp khi Loading | Không có request thứ ba; gate hoàn tất thì Content được phát. |
| Unit test có kiểm soát | Không dùng sleep/mạng thật; dùng TestDispatcher, runTest/runCurrent và fake. |
| UI test | Nút Thử lại hiển thị và gọi callback; ViewModel được kiểm tra riêng. |
| Offline-first | Dữ liệu đã lưu Room có thể tiếp tục hiển thị trong lúc lỗi làm mới được báo riêng. |

**Điều cần nhớ:** bài kiểm tra tốt không dừng ở việc “bấm Thử lại rồi thấy dữ liệu”. Nó chứng minh **ViewModel chuyển state chính xác khi lỗi, thực sự gọi lại repository, chặn yêu cầu trùng và hiển thị nội dung đúng sau thành công**. Khi kết hợp fake repository, coroutine test scheduler và một UI component chỉ nhận state/callback, bạn có thể kiểm chứng luồng thất bại–phục hồi nhanh và ổn định mà không cần lệ thuộc vào mạng hoặc database thật; sau đó dùng integration test để xác nhận phần Room, API và WorkManager của ứng dụng Android.
