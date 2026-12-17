# Tạo dữ liệu đầu vào cho màn trống, danh sách dài và ghi chú dài

> **Chương:** Kiểm thử giao diện  
> **Bối cảnh:** Ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, dùng **ViewModel/StateFlow** cho màn hình, **Room** lưu ghi chú ngoại tuyến và **WorkManager** đồng bộ khi có mạng. Bài này tập trung vào cách **tạo fixture đầu vào cho UI test**: màn hình không có ghi chú, màn hình có danh sách dài và màn chi tiết/chỉnh sửa có ghi chú dài. Dữ liệu mẫu phải **xác định, tái lập, độc lập với tài khoản/ca thử** và đủ sức bộc lộ lỗi cuộn, bố cục, trạng thái rỗng, tràn chữ hoặc tải dữ liệu.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **fixture dữ liệu**, **trạng thái UI** và **kịch bản tương tác** trong kiểm thử Jetpack Compose.
2. Tạo ba nhóm dữ liệu độc lập: **màn trống thật**, **danh sách dài với ID duy nhất** và **ghi chú dài nhiều đoạn chứa Unicode, xuống dòng, từ rất dài**.
3. Tách trạng thái **Loading**, **Empty**, **Content** và **Error**, tránh test nhầm một màn đang tải thành màn rỗng.
4. Viết factory Kotlin tạo dữ liệu **deterministic**, với số lượng, ID, nội dung và marker có thể assert chính xác.
5. Thiết kế Composable có **semantics/testTag** ổn định, **LazyColumn keys**, và màn chi tiết cuộn được đến cuối nội dung.
6. Dùng **Compose UI Test** kiểm tra empty state, nút tạo ghi chú, item đầu/cuối danh sách, cuộn tới item chưa compose, mở đúng ghi chú và xem nội dung dài.
7. Sử dụng **FakeNotesRepository/StateFlow** để test trạng thái UI không cần mạng, đồng thời biết khi nào cần **Room in-memory** hoặc test trên thiết bị.
8. Kiểm thử **font scale, chiều ngang nhỏ, xoay màn, localization, accessibility, dữ liệu nhạy cảm và process recreation** mà không dùng screenshot “đẹp” làm bằng chứng duy nhất.
9. Giữ test độc lập, dọn collector/database sau chạy và tránh dữ liệu fixture rò giữa tài khoản hay giữa những ca chạy song song.

**Kết quả thực hành:** Một bộ fixture có ba kịch bản độc lập:

| Kịch bản | Dữ liệu đầu vào | Hành vi cần kiểm chứng |
| --- | --- | --- |
| **EMPTY** | 0 ghi chú, truy vấn đã hoàn tất | Hiện empty state và nút tạo, **không** giữ spinner hoặc hiển thị item giả. |
| **LONG_LIST** | 150 ghi chú, ID ổn định từ note-000 đến note-149 | Cuộn từ đầu đến cuối bằng LazyColumn; item cuối mở đúng ID; không cần compose 150 hàng cùng lúc. |
| **LONG_NOTE** | 1 ghi chú, 120 đoạn thân bài, Unicode và marker kết thúc | Detail/editor không cắt mất nội dung; cuộn đến cuối, hỗ trợ text scale và lưu nguyên nội dung theo hợp đồng. |

**Giả định của bài:** Các số **150** và **120** là bộ dữ liệu minh họa **được tạo trong bài**, không phải yêu cầu giới hạn sản phẩm hoặc dữ liệu của một trường hợp thực tế do người dùng cung cấp. Các ca độc lập; không cộng dồn 150 ghi chú ở LONG_LIST vào EMPTY hoặc LONG_NOTE.

## 2. Vì sao dữ liệu đầu vào quyết định giá trị của UI test?

Một UI test chỉ chạy với ba ghi chú ngắn như “A”, “B”, “C” rất dễ pass dù ứng dụng có các lỗi:

- Màn rỗng hiển thị nhầm “Không có ghi chú” trong lúc Room đang phát bản ghi đầu tiên.
- LazyColumn không có **key ổn định**, làm vị trí và state của item bị gán sang ghi chú khác khi danh sách thay đổi.
- Chỉ những hàng đầu được render; test tìm hàng cuối thất bại vì hàng đó **chưa được compose**, không phải vì thiếu dữ liệu.
- Tiêu đề dài làm nút overflow, chồng lên biểu tượng hoặc bị ellipsis trong màn chi tiết không đúng yêu cầu.
- Thân ghi chú nhiều đoạn làm màn hình không cuộn hoặc làm nút Lưu không thể tiếp cận.
- Emoji, dấu tiếng Việt, URL dài và xuống dòng bị mất khi chỉnh sửa/lưu.
- Test phụ thuộc dữ liệu Room còn từ lần chạy trước nên màn EMPTY không thật sự rỗng.

**Dữ liệu lớn không đồng nghĩa test tốt**. Một fixture tốt phải có **mục đích**, **quy tắc sinh**, **ID để tìm đúng item** và **assertions kiểm tra lỗi mong muốn**. Danh sách 5.000 phần tử chỉ hữu ích khi đo performance/phân trang; kiểm tra cuộn cơ bản có thể bắt đầu từ 150 phần tử.

### 2.1. Ba tầng cần phân biệt

~~~text
Fixture data
  emptyList / 150 UiNote / 1 UiNote thân rất dài
                 │
                 ▼
UI state (Loading / Empty / Content / Error)
                 │
                 ▼
Composable được render
                 │
                 ▼
UI test thao tác và assert semantics / tương tác
~~~

Ở tầng thấp hơn, Room/Repository phát dữ liệu; ViewModel chuyển dữ liệu thành state; Compose vẽ giao diện. Một UI test “màn trống” có thể cấp trực tiếp **Empty state** để kiểm tra rendering, trong khi một integration test cấp **repository rỗng đã tải xong** để kiểm tra ViewModel chuyển trạng thái. Hai test này có **mục tiêu khác nhau**.

### 2.2. Điều phải đo chứ không chỉ chụp ảnh

| Chỉ nhìn screenshot | Kiểm tra có ý nghĩa hơn |
| --- | --- |
| Không thấy ghi chú nào | Assert Empty có hiển thị, không còn Loading và click nút Tạo phát đúng event. |
| Thấy 8 hàng ở đầu danh sách | Cuộn bằng semantics tới note-149, assert ID/nội dung và click mở đúng note. |
| Thấy đầu một ghi chú dài | Cuộn xuống cuối, assert marker cuối cùng và nội dung đầy đủ qua model/semantics. |
| Không crash khi font lớn | Assert các nút thiết yếu có thể truy cập và không bị che khi font scale tăng. |
| UI hiển thị text đã nhập | Assert giá trị lưu được qua repository/Room đúng như dữ liệu đầu vào, kể cả xuống dòng. |

**Golden/screenshot test** có giá trị cho bố cục, nhưng không thay assertions hành vi. Màu sắc, rasterization, font, density và Android version có thể làm screenshot khác dù dữ liệu/luồng đúng; phải ổn định môi trường và dùng thêm semantics.

## 3. Hợp đồng dữ liệu màn sổ tay

Để UI test chạy độc lập, tạo **UI model không chứa Room Entity, Retrofit Response hay WorkInfo**. Kiểu dữ liệu này có thể nhận từ ViewModel hoặc được fixture cấp trực tiếp.

### 3.1. Model có ID và preview riêng

~~~kotlin
package com.example.notebook.uitestdata

data class UiNote(
    val id: String,
    val title: String,
    val body: String,
    val preview: String,
    val isPendingSync: Boolean = false
)
~~~

**ID là thứ để điều hướng và test**, không dùng vị trí trong danh sách làm ID. Khi chèn/sắp xếp/xóa ghi chú, hàng thứ 12 có thể đổi nhưng note-012 vẫn là chính ghi chú đó. Preview có thể được rút gọn theo policy nhưng **body** là nội dung nguồn cho màn chi tiết/chỉnh sửa.

### 3.2. Model trạng thái màn hình

~~~kotlin
package com.example.notebook.uitestdata

sealed interface NotesListUiState {
    data object Loading : NotesListUiState
    data object Empty : NotesListUiState
    data class Content(val notes: List<UiNote>) : NotesListUiState
    data class Error(val message: String) : NotesListUiState
}
~~~

**Loading không được tự động biến thành Empty** chỉ vì giá trị ban đầu của StateFlow là emptyList. Empty chỉ đúng khi một lần đọc dữ liệu hợp lệ đã hoàn tất và kết quả bằng 0.

Không lạm dụng Error(message) chứa stack trace hoặc lỗi server nhạy cảm trong UI. Với app thật, dùng mã lỗi/domain state rồi ánh xạ thành thông điệp đã dịch; string ở đây chỉ phục vụ demo kiểm thử hiển thị.

### 3.3. Bất biến dữ liệu trước khi render

Mọi fixture nên bảo đảm:

1. ID **không rỗng** và **không trùng** trong một danh sách.
2. Danh sách có **thứ tự xác định**, không phụ thuộc Map/HashSet hoặc thời gian thực.
3. Nội dung A/B không bị trộn nếu ứng dụng có nhiều tài khoản; test phải chọn account scope rõ.
4. Empty chỉ đúng khi **tập ghi chú bằng rỗng sau khi tải**, không phải lỗi hay loading.
5. Long note giữ nguyên ký tự xuống dòng/Unicode; không cắt body ở factory để tạo preview.
6. Bộ dữ liệu có **marker đầu và cuối** để test biết mình đang xem đúng phần tử/nội dung.
7. Mỗi test tạo danh sách/nguồn trạng thái mới; không sửa một MutableList global cho nhiều ca.

## 4. Factory Kotlin tạo ba fixture xác định

Một factory tốt giúp test diễn đạt **ý đồ** thay vì copy hàng nghìn ký tự vào từng @Test.

### 4.1. Empty, long list và long note

~~~kotlin
package com.example.notebook.uitestdata

object NotesUiFixtures {
    const val LIST_SIZE = 150
    const val LAST_NOTE_ID = "note-149"
    const val LONG_NOTE_ID = "long-note-001"
    const val END_MARKER = "KẾT THÚC NỘI DUNG MẪU"

    fun empty(): List<UiNote> = emptyList()

    fun longList(count: Int = LIST_SIZE): List<UiNote> {
        require(count in 1..5000) {
            "Fixture count phải nằm trong khoảng 1..5000."
        }
        return List(count) { index ->
            val number = (index + 1).toString()
                .padStart(3, '0')
            UiNote(
                id = "note-" + index.toString().padStart(3, '0'),
                title = "Ghi chú số " + number,
                body = "Nội dung chi tiết của ghi chú số " + number,
                preview = "Tóm tắt ngắn cho ghi chú " + number,
                isPendingSync = index % 7 == 0
            )
        }
    }

    fun longNote(): UiNote {
        val paragraphs = (1..120).map { paragraph ->
            val number = paragraph.toString().padStart(3, '0')
            "Đoạn " + number + ": Kiểm thử ghi chú dài với tiếng Việt " +
                "có dấu, xuống dòng, dấu câu và emoji 📝. " +
                "Nội dung phải giữ nguyên khi cuộn, chỉnh sửa " +
                "và lưu cục bộ trong ứng dụng Android."
        }
        val body = paragraphs.joinToString(
            separator = "\n\n"
        ) + "\n\n" + END_MARKER

        return UiNote(
            id = LONG_NOTE_ID,
            title = "Một ghi chú rất dài – kiểm tra cuộn và Unicode 📝",
            body = body,
            preview = "Đầu ghi chú dài; chỉ hiển thị ngắn trong danh sách.",
            isPendingSync = true
        )
    }
}
~~~

**Tính quyết định của dữ liệu:**

- **empty()** luôn tạo danh sách không có phần tử.
- **longList(150)** luôn có 150 note với ID từ **note-000** tới **note-149** và tiêu đề theo thứ tự. Sự kiện đồng bộ giả được đánh dấu theo quy tắc index % 7, không dùng random.
- **longNote()** có 120 đoạn đánh số và một **marker cuối** duy nhất, nhiều dấu tiếng Việt, Unicode emoji và dòng trống. Marker này dùng để kiểm tra tới cuối màn.

**Cẩn thận:** Giới hạn 1..5000 là **giới hạn factory test**, không phải giới hạn số ghi chú của ứng dụng. Nếu sản phẩm cho phép hơn 5.000 note, tạo test riêng cho Paging/performance thay vì cho rằng dữ liệu thật bị giới hạn bởi fixture.

### 4.2. Kiểm tra factory trước khi dùng trong UI test

~~~kotlin
package com.example.notebook.uitestdata

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NotesUiFixturesTest {
    @Test
    fun emptyIsTrulyEmpty() {
        assertTrue(NotesUiFixtures.empty().isEmpty())
    }

    @Test
    fun longListHasUniqueStableIds() {
        val notes = NotesUiFixtures.longList()
        assertEquals(150, notes.size)
        assertEquals("note-000", notes.first().id)
        assertEquals("note-149", notes.last().id)
        assertEquals(notes.size, notes.map { it.id }.distinct().size)
    }

    @Test
    fun longNoteContainsBeginningMiddleAndEnding() {
        val note = NotesUiFixtures.longNote()
        assertTrue(note.body.contains("Đoạn 001:"))
        assertTrue(note.body.contains("Đoạn 060:"))
        assertTrue(note.body.contains("Đoạn 120:"))
        assertTrue(note.body.endsWith(NotesUiFixtures.END_MARKER))
        assertTrue(note.body.length > 10000)
        assertTrue(note.body.contains("\n\n"))
    }
}
~~~

**Không hardcode độ dài UTF-16 chính xác của một emoji** nếu mục tiêu là test bố cục: độ dài chuỗi theo Kotlin String, số code point và số grapheme nhìn thấy là những đại lượng khác nhau. Nếu backend quy định giới hạn ký tự, phải xác định **đơn vị giới hạn** trước khi viết test.

### 4.3. Vì sao không dùng lorem ipsum lặp vô hạn?

Chỉ lặp ký tự “a” hoặc đoạn lorem ipsum khó phát hiện lỗi mất đầu/cuối, xuống dòng và Unicode. Fixture đánh số **Đoạn 001/060/120**, có dấu và marker cuối giúp test kiểm tra vùng đầu, giữa và cuối. Đối với bài test layout đặc biệt, hãy thêm **một từ không có khoảng trắng rất dài**, emoji nhiều code point, dấu kết hợp hoặc URL không ngắt, thay vì thay tất cả fixture bằng một chuỗi duy nhất.

## 5. Tách trạng thái màn trống khỏi trạng thái đang tải

Khi ứng dụng mở, Room/Repository có thể chưa phát dữ liệu. Nếu ViewModel khởi tạo danh sách rỗng rồi Compose luôn hiện “Bạn chưa có ghi chú”, người dùng có thể thấy empty state lóe lên trước khi 150 ghi chú xuất hiện.

### 5.1. State machine của màn danh sách

~~~text
          Khởi tạo màn
               │
               ▼
            Loading
               │
       ┌───────┴──────────┐
       ▼                  ▼
    Đọc thành công      Đọc thất bại
       │                  │
  ┌────┴─────┐            ▼
  ▼          ▼           Error
0 ghi chú   >=1 ghi chú
  │          │
  ▼          ▼
 Empty      Content
~~~

**Không suy ra Empty từ WorkManager đang đợi mạng**: sổ tay offline-first có thể có 150 ghi chú trong Room dù mạng không khả dụng. Một màn trống đúng là kết quả đọc local database rỗng (hoặc bộ lọc hiện tại không có kết quả, với wording khác).

### 5.2. Quy tắc cho thông báo trạng thái

| Trạng thái | Nội dung UI | Điều không nên xuất hiện |
| --- | --- | --- |
| Loading | “Đang tải ghi chú…” và progress phù hợp. | Câu “Bạn chưa có ghi chú” trước khi hoàn tất đọc. |
| Empty | “Chưa có ghi chú” và hành động “Tạo ghi chú”. | Hàng dữ liệu giả hoặc loading không kết thúc. |
| Content | Danh sách thật và tương tác mở từng ghi chú. | Empty state chồng lên danh sách. |
| Error | Thông báo lỗi có thể xử lý và nút Thử lại nếu thiết kế có. | Tự coi lỗi database là emptyList rồi che lỗi. |

**Empty do filter khác Empty của toàn bộ sổ tay.** Nếu user đang tìm “Jetpack” mà không có kết quả, nên hiện “Không có kết quả phù hợp” và nút xóa bộ lọc, không mặc định “Bạn chưa tạo ghi chú nào”.

### 5.3. Fixture cho kiểm thử loading/empty transition

~~~kotlin
val loading: NotesListUiState = NotesListUiState.Loading
val loadedEmpty: NotesListUiState = NotesListUiState.Empty
val loadedContent: NotesListUiState =
    NotesListUiState.Content(NotesUiFixtures.longList())
~~~

Một UI test riêng nên render **từng state độc lập**. Một test integration khác mới cần kiểm tra chuyển từ Loading → Empty thông qua fake repository hoặc Room Flow, tránh làm mọi bài test phụ thuộc timing bất đồng bộ.

## 6. Composable danh sách: semantics và LazyColumn

Composable nên nhận **state và callback** thay vì tự truy vấn Room hoặc tạo dữ liệu test bên trong. Như vậy cả màn thật và UI test có thể render cùng code với nguồn dữ liệu khác nhau.

### 6.1. Màn hình có tag có nghĩa

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.testTag

@Composable
fun NotesListScreen(
    state: NotesListUiState,
    onCreate: () -> Unit,
    onOpen: (String) -> Unit
) {
    when (state) {
        NotesListUiState.Loading -> {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .testTag("notes.loading"),
                contentAlignment = Alignment.Center
            ) {
                CircularProgressIndicator()
            }
        }

        NotesListUiState.Empty -> {
            NotesEmptyContent(onCreate = onCreate)
        }

        is NotesListUiState.Error -> {
            Box(
                modifier = Modifier
                    .fillMaxSize()
                    .testTag("notes.error"),
                contentAlignment = Alignment.Center
            ) {
                Text("Không tải được ghi chú.")
            }
        }

        is NotesListUiState.Content -> {
            if (state.notes.isEmpty()) {
                // Fallback phòng ngừa state không tuân contract.
                NotesEmptyContent(onCreate = onCreate)
            } else {
                val scrollState = rememberLazyListState()
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .testTag("notes.list"),
                    state = scrollState,
                    contentPadding = PaddingValues(8.dp),
                    verticalArrangement =
                        Arrangement.spacedBy(8.dp)
                ) {
                    items(
                        items = state.notes,
                        key = { note -> note.id }
                    ) { note ->
                        NoteListRow(
                            note = note,
                            onOpen = onOpen
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun NotesEmptyContent(
    onCreate: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .testTag("notes.empty")
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text("Chưa có ghi chú")
        Text("Tạo ghi chú đầu tiên để bắt đầu.")
        Button(
            onClick = onCreate,
            modifier = Modifier.testTag("notes.create")
        ) {
            Text("Tạo ghi chú")
        }
    }
}

@Composable
private fun NoteListRow(
    note: UiNote,
    onOpen: (String) -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clickable { onOpen(note.id) }
            .testTag("note.row." + note.id)
            .padding(12.dp)
    ) {
        Text(
            text = note.title,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
        Text(
            text = note.preview,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis
        )
        if (note.isPendingSync) {
            Text("Chờ đồng bộ")
        }
    }
}
~~~

### 6.2. Tại sao LazyColumn thay cho Column chứa 150 hàng?

**LazyColumn** chỉ compose/layout những item cần thiết quanh viewport, phù hợp danh sách dài. **Column + verticalScroll** sẽ tạo/đo nhiều item hơn khi dữ liệu lớn, gây chi phí không cần thiết cho danh sách hàng trăm/hàng nghìn phần tử.

Một UI test gọi:

~~~kotlin
rule.onNodeWithTag("note.row.note-149")
    .assertIsDisplayed()
~~~

**ngay khi màn vừa mở** thường thất bại, vì item cuối **chưa được compose**; không kết luận “fixture thiếu note-149”. Trước tiên hãy **scroll LazyColumn đến index cuối**, sau đó mới assert.

### 6.3. Key và testTag làm hai việc khác nhau

- **key = note.id** là danh tính của phần tử trong LazyColumn, giúp Compose giữ state đúng khi danh sách thay đổi.
- **testTag = note.row.<id>** là điểm định vị có nghĩa cho UI test.
- **onOpen(note.id)** là hành động nghiệp vụ; không truyền index hiện tại làm ID.

**Không dùng index làm key** khi danh sách có thể chèn/xóa/sắp xếp. Nếu hai note có ID trùng, LazyColumn có thể báo lỗi duplicate key; fixture cần assert ID duy nhất. Test tag cũng nên tránh phụ thuộc vị trí trong cây hoặc text bản địa hóa vốn thay đổi theo ngôn ngữ.

### 6.4. Không lạm dụng testTag

Tag phải đại diện cho **thành phần có ý nghĩa người dùng**, như danh sách, hàng ghi chú hoặc nút Tạo. Không cần đặt tag lên từng ký tự trong body. Test vẫn nên assert **text/role/action** để chứng minh đúng nội dung và khả năng thao tác, thay vì chỉ assert rằng tag tồn tại.

Trong app phát hành, semantics còn phục vụ **TalkBack và trợ năng**. Không dùng testTag để thay accessibility label; cung cấp nội dung nút, mô tả biểu tượng và focus order phù hợp. Tag là điểm định vị kỹ thuật, không tự biến một nút không có tên thành nút dễ hiểu với người dùng.

## 7. Composable chi tiết và chỉnh sửa ghi chú dài

Màn danh sách được phép rút gọn title/preview bằng ellipsis; màn chi tiết lại cần **hiển thị toàn bộ body** hoặc có một chính sách giới hạn được giải thích rõ. Không dùng cùng maxLines=2 cho cả hai.

### 7.1. Chi tiết có cuộn đến cuối

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun NoteDetailScreen(note: UiNote) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .testTag("note.detail.scroll")
            .padding(16.dp)
    ) {
        Text(
            text = note.title,
            modifier = Modifier.testTag("note.detail.title")
        )
        Text(
            text = note.body,
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 12.dp)
                .testTag("note.detail.body")
        )
        Text(
            text = "— Hết ghi chú —",
            modifier = Modifier
                .padding(top = 12.dp)
                .testTag("note.detail.end")
        )
    }
}
~~~

Vì ví dụ dành cho một **ghi chú đơn** và body vừa phải, Column có verticalScroll giúp minh họa kiểm thử đến cuối. Với tài liệu **cực lớn** (hàng trăm trang, ảnh/video xen kẽ), cần thiết kế trình hiển thị phân đoạn/lazy hoặc viewer chuyên biệt để tránh layout/memory cost, không mặc định Text chứa hàng triệu ký tự là lựa chọn production tối ưu.

### 7.2. Editor giữ nguyên nội dung mẫu

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorScreen(
    note: UiNote,
    onSave: (String) -> Unit
) {
    // Demo UI: state nhớ trong composition, không phải cơ chế
    // autosave/cứu draft khi process bị kill.
    var draft by remember(note.id) {
        mutableStateOf(note.body)
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(12.dp)
    ) {
        Text(note.title)
        OutlinedTextField(
            value = draft,
            onValueChange = { next -> draft = next },
            label = { Text("Nội dung ghi chú") },
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f)
                .testTag("note.editor.body"),
            singleLine = false
        )
        Button(
            onClick = { onSave(draft) },
            modifier = Modifier.testTag("note.editor.save")
        ) {
            Text("Lưu")
        }
    }
}
~~~

**Ranh giới quan trọng:** State dùng **remember(note.id)** có thể mất sau Activity recreation hoặc process death. Đây là ví dụ kiểm thử **render/edit/save callback**, không phải cam kết lưu draft bền vững. Ứng dụng thật nên đặt draft vào ViewModel và/hoặc thiết kế autosave Room theo yêu cầu, rồi kiểm thử khôi phục. **Không đưa một bản nháp hàng MB vào rememberSaveable/SavedStateHandle chỉ để sống qua cấu hình**: trạng thái được lưu vào Bundle có giới hạn dung lượng và có thể gây lỗi. Lưu draft lớn vào storage thích hợp, giữ SavedState chỉ với ID/trạng thái nhỏ.

### 7.3. Ghi chú dài kiểm tra những điểm nào?

- **Text read-only:** body đủ các đoạn, không bị maxLines/ellipsis không chủ ý, cuộn được tới footer.
- **Editor:** nội dung ban đầu còn đầy đủ, con trỏ/nhập/xóa/chèn xuống dòng hoạt động, callback Lưu nhận đúng chuỗi.
- **Room:** sau khi bấm Lưu và transaction commit, đọc lại note bằng ID đúng phải bằng chuỗi được lưu, kể cả Unicode và xuống dòng.
- **Rotation/recreation:** nếu sản phẩm hứa giữ draft chưa lưu, phải có test với ViewModel/autosave thực, không chỉ dựa vào sample remember.
- **Accessibility:** với font scale lớn, focus tới editor/nút Lưu vẫn khả thi; TalkBack không mất nhãn.
- **Performance:** nhập/xóa trong body rất dài không gây giật/ANR quá ngưỡng đo của sản phẩm; test chức năng không tự chứng minh hiệu năng.

## 8. Compose UI Test: màn trống và trạng thái tải

Các ví dụ đặt trong **src/androidTest** của module Android, dùng **createComposeRule()**, các dependency Compose UI Test/JUnit4 và thiết bị/emulator tương thích. Chúng minh họa **kiểm thử Composable bằng fixture trực tiếp**, không cần database hoặc network.

### 8.1. Empty state phải có hành động hợp lệ

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class EmptyNotesScreenTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun emptyStateShowsCreateActionAndNoList() {
        var createClicks = 0
        val emptyNotes = NotesUiFixtures.empty()
        require(emptyNotes.isEmpty())

        rule.setContent {
            MaterialTheme {
                NotesListScreen(
                    state = NotesListUiState.Empty,
                    onCreate = { createClicks++ },
                    onOpen = { error("Không có note để mở") }
                )
            }
        }

        rule.onNodeWithTag("notes.empty")
            .assertIsDisplayed()
        rule.onNodeWithText("Chưa có ghi chú")
            .assertIsDisplayed()
        rule.onNodeWithTag("notes.list")
            .assertDoesNotExist()
        rule.onNodeWithTag("notes.loading")
            .assertDoesNotExist()

        rule.onNodeWithTag("notes.create")
            .performClick()
        rule.runOnIdle {
            assertEquals(1, createClicks)
        }
    }
}
~~~

**Bất biến được chứng minh:** Empty state có CTA thực hiện callback đúng một lần, không có list hoặc loading, và bản thân fixture rỗng thật. Test **không** chứng minh nút Tạo đã điều hướng đúng màn hoặc lưu được Room; điều đó cần test navigation/repository tương ứng.

### 8.2. Loading không được lóe Empty

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import org.junit.Rule
import org.junit.Test

class LoadingNotesScreenTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun loadingIsNotMistakenForEmpty() {
        rule.setContent {
            MaterialTheme {
                NotesListScreen(
                    state = NotesListUiState.Loading,
                    onCreate = {},
                    onOpen = {}
                )
            }
        }

        rule.onNodeWithTag("notes.loading")
            .assertIsDisplayed()
        rule.onNodeWithTag("notes.empty")
            .assertDoesNotExist()
        rule.onNodeWithTag("notes.list")
            .assertDoesNotExist()
    }
}
~~~

Đối với một test cần kiểm tra **Loading → Empty**, dùng StateFlow điều khiển hoặc fake repository (mục 11), không dùng delay ngẫu nhiên. Test hiện tại chỉ chứng minh **render một snapshot Loading**.

### 8.3. Không gộp Error với Empty

Fixture không có note vì truy vấn thành công khác một lỗi Room/Repository. Thêm test render NotesListUiState.Error("...") và assert có **notes.error**, không có **notes.empty**. Không để implementation bắt mọi exception rồi trả emptyList, vì như vậy che lỗi dữ liệu thành “Bạn chưa có ghi chú”.

## 9. Compose UI Test: danh sách dài và item ngoài viewport

### 9.1. Cuộn đến hàng cuối của 150 ghi chú

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToIndex
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LongNotesListTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun canScrollToLastItemAndOpenCorrectId() {
        val notes = NotesUiFixtures.longList()
        var openedId: String? = null
        assertEquals(150, notes.size)

        rule.setContent {
            MaterialTheme {
                NotesListScreen(
                    state = NotesListUiState.Content(notes),
                    onCreate = {},
                    onOpen = { id -> openedId = id }
                )
            }
        }

        rule.onNodeWithTag("notes.list")
            .assertIsDisplayed()
        rule.onNodeWithTag("notes.empty")
            .assertDoesNotExist()

        // LazyColumn chỉ compose item trong/gần viewport.
        // Phải scroll trước khi tìm item cuối.
        rule.onNodeWithTag("notes.list")
            .performScrollToIndex(notes.lastIndex)

        rule.onNodeWithTag("note.row.note-149")
            .assertIsDisplayed()
        rule.onNodeWithText("Ghi chú số 150")
            .assertIsDisplayed()

        rule.onNodeWithTag("note.row.note-149")
            .performClick()
        rule.runOnIdle {
            assertEquals(NotesUiFixtures.LAST_NOTE_ID, openedId)
        }
    }
}
~~~

**Điểm cần nhớ:** **onAllNodes...fetchSemanticsNodes().size** không phải cách đếm 150 ghi chú của LazyColumn. Vì list lazy, chỉ một phần item được compose. Số lượng thật được xác nhận bằng **fixture/repository**, còn UI test kiểm tra khả năng cuộn và thao tác những phần tử ở các vị trí quan trọng.

### 9.2. Kiểm thử phần tử đầu, giữa và cuối

Nếu test luôn kiểm tra item cuối, bug ở vị trí giữa vẫn có thể lọt. Dùng một test dữ liệu độc lập hoặc thêm:

~~~kotlin
rule.onNodeWithTag("notes.list")
    .performScrollToIndex(75)

rule.onNodeWithTag("note.row.note-075")
    .assertIsDisplayed()
~~~

**Lưu ý index 75 tương ứng note-075**, vì list factory bắt đầu từ index 0; tiêu đề ở hàng đó là **“Ghi chú số 076”**. Sự phân biệt index và nhãn người dùng là nguồn lỗi off-by-one phổ biến.

### 9.3. Assert theo ID thay vì theo vị trí

Sau khi sort theo tiêu đề, filter hoặc chèn một ghi chú mới:

~~~text
Vị trí hàng note-149 có thể thay đổi.
ID note-149 không thay đổi.
~~~

Nếu bài test nhằm kiểm tra navigation, click hàng bằng **note.row.note-149** và assert ID mở. Nếu bài test nhằm kiểm tra thứ tự sắp xếp, test thêm vị trí/label dự kiến sau sort nhưng **không dùng index làm danh tính**.

### 9.4. Test cập nhật danh sách sau khi chèn/xóa

Một tình huống hữu ích:

1. Render 150 note.
2. Cuộn tới một note gần cuối, ví dụ note-120.
3. Cấp cho màn hình một list mới có thêm note-NEW ở đầu (không mutate List hiện tại).
4. Kiểm tra các hàng vẫn tương ứng với ID đúng và click mở đúng note.
5. Xóa một note ở giữa và kiểm tra không còn tag tương ứng khi scroll đến vùng đó.

**Không cần assert pixel scroll offset luôn giữ chính xác giữa mọi thay đổi dữ liệu** nếu sản phẩm không cam kết; hãy xác định contract ổn định của key/selection và hành động mở ghi chú.

## 10. Compose UI Test: ghi chú dài, Unicode và cuộn

### 10.1. Kiểm tra đầu, giữa, cuối và cuộn thật

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performScrollTo
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class LongNoteDetailTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun bodyRetainsEndingAndUserCanReachBottom() {
        val note = NotesUiFixtures.longNote()
        assertTrue(note.body.length > 10000)

        rule.setContent {
            MaterialTheme {
                NoteDetailScreen(note)
            }
        }

        rule.onNodeWithTag("note.detail.body")
            .assertTextContains("Đoạn 001:", substring = true)
        rule.onNodeWithTag("note.detail.body")
            .assertTextContains("Đoạn 060:", substring = true)
        rule.onNodeWithTag("note.detail.body")
            .assertTextContains("Đoạn 120:", substring = true)
        rule.onNodeWithTag("note.detail.body")
            .assertTextContains(
                NotesUiFixtures.END_MARKER,
                substring = true
            )

        // Khác với kiểm tra semantics text: lần này kiểm tra
        // footer nằm cuối nội dung thực sự có thể được cuộn tới.
        rule.onNodeWithTag("note.detail.end")
            .performScrollTo()
            .assertIsDisplayed()
    }
}
~~~

**Hai loại assertion bổ sung nhau:**

- **assertTextContains** xác minh nội dung ở semantics của Text, giúp phát hiện body bị thay bằng preview hoặc bị mất đoạn.
- **performScrollTo + assertIsDisplayed** kiểm tra người dùng có thể cuộn tới footer ở cuối; chỉ có text trong semantics chưa đủ chứng minh text đó nhìn thấy được.

**Giới hạn của test:** Nó không đo chính xác pixel clipping, kerning hoặc font rendering trên mọi máy. Với lỗi bố cục tinh vi, bổ sung screenshot/golden test trên cấu hình thiết bị cố định, cùng kiểm tra manual với font scale lớn và màn hình hẹp.

### 10.2. Editor: bấm Lưu gửi toàn bộ draft

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LongNoteEditorTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun savePreservesLongDraftWithoutTruncating() {
        val note = NotesUiFixtures.longNote()
        var savedBody: String? = null

        rule.setContent {
            MaterialTheme {
                NoteEditorScreen(
                    note = note,
                    onSave = { body -> savedBody = body }
                )
            }
        }

        rule.onNodeWithTag("note.editor.save")
            .performClick()

        rule.runOnIdle {
            assertEquals(note.body, savedBody)
        }
    }
}
~~~

**Đây là test callback của Composable**, không phải test database đã commit. Để chứng minh Room thực sự lưu đủ body, thêm integration test đọc lại ghi chú sau repository transaction; để chứng minh draft chưa lưu sống qua rotation/process death, phải test cơ chế ViewModel/autosave thật.

### 10.3. Edit và ký tự Unicode

Một test khác nên cấp **ghi chú ngắn vừa phải** chứa dấu và emoji, dùng **performTextReplacement** hoặc **performTextInput** trên node **note.editor.body**, sau đó nhấn Lưu và assert chuỗi đầu ra đúng. Lý do tách test:

- Test “render/lưu body dài sẵn có” không bị chi phí giả lập IME nhập hàng chục nghìn ký tự.
- Test “nhập/chỉnh sửa Unicode” tập trung vào cursor, xuống dòng, keyboard và dữ liệu sau chỉnh sửa.
- Test độ trễ nhập body hàng chục nghìn ký tự là **performance test riêng**.

Không biến test UI thành vòng lặp gõ từng ký tự 20.000 lần nếu mục tiêu là xác minh nội dung dài có thể hiển thị và không bị cắt.

## 11. Fake Repository: điều khiển thời điểm dữ liệu được phát

Một UI test trực tiếp truyền NotesListUiState.Empty sẽ test đúng Composable. Nhưng muốn kiểm tra **Loading → Empty → Content** qua ViewModel, cần một **nguồn dữ liệu giả có thể điều khiển** mà không phụ thuộc Room thật hoặc đồng bộ mạng.

### 11.1. Interface đọc ghi chú theo tài khoản

~~~kotlin
package com.example.notebook.uitestdata

import kotlinx.coroutines.flow.Flow

interface NotesReader {
    fun observeNotes(accountId: String): Flow<List<UiNote>>
}
~~~

ViewModel không nên gọi Room.databaseBuilder, Retrofit hoặc WorkManager ngay trong constructor để UI test có thể thay bằng fake. Những thành phần này được cấp ở lớp repository/DI phù hợp.

### 11.2. Fake không phát Empty trước khi test ra lệnh

~~~kotlin
package com.example.notebook.uitestdata

import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow

class ControlledNotesReader : NotesReader {
    private val streams =
        mutableMapOf<String, MutableSharedFlow<List<UiNote>>>()

    private fun stream(accountId: String) =
        streams.getOrPut(accountId) {
            MutableSharedFlow(extraBufferCapacity = 8)
        }

    override fun observeNotes(
        accountId: String
    ): Flow<List<UiNote>> = stream(accountId)

    suspend fun respond(
        accountId: String,
        notes: List<UiNote>
    ) {
        stream(accountId).emit(notes)
    }
}
~~~

**Vì sao không dùng MutableStateFlow(emptyList()) ngay từ đầu?** Nếu trạng thái ban đầu là emptyList, ViewModel có thể coi dữ liệu đã được tải dù repository chưa hoàn tất thao tác. SharedFlow không replay trong ví dụ khiến test **chủ động quyết định khi nào đọc xong** bằng respond. Bắt đầu collect trước khi gọi respond; sự kiện phát khi chưa có subscriber có thể bị bỏ.

**Giới hạn:** Đây là fake trong một test process. Khi nhiều coroutine cùng gọi stream, nên bảo vệ việc tạo/đọc map hoặc chỉ truy cập qua test dispatcher nhất quán; không chia sẻ một instance fake MutableMap không đồng bộ qua nhiều test chạy song song.

### 11.3. ViewModel ánh xạ nguồn thành trạng thái UI

~~~kotlin
package com.example.notebook.uitestdata

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NotesListViewModel(
    private val accountId: String,
    private val reader: NotesReader
) : ViewModel() {

    val ui: StateFlow<NotesListUiState> =
        reader.observeNotes(accountId)
            .map { notes ->
                if (notes.isEmpty()) {
                    NotesListUiState.Empty
                } else {
                    NotesListUiState.Content(notes)
                }
            }
            .catch { error ->
                if (error is CancellationException) {
                    throw error
                }
                emit(
                    NotesListUiState.Error(
                        "Không thể đọc ghi chú."
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(0L),
                initialValue = NotesListUiState.Loading
            )
}
~~~

**ViewModel cần một accountId đáng tin cậy từ session/navigation scope** và nên được tạo lại hoặc chuyển nguồn khi account đổi. Không truyền accountId do một external Intent tự khai báo mà không đối chiếu phiên hiện tại.

**Tầng trách nhiệm:** Fake phát danh sách; ViewModel quyết định Empty/Content; Composable chỉ render state. Không có API nào trong ba tầng cần biết liệu danh sách được sinh bởi fixture, Room hay dữ liệu đồng bộ hợp lệ.

### 11.4. Unit test chuyển trạng thái bằng coroutines-test

~~~kotlin
package com.example.notebook.uitestdata

import androidx.lifecycle.ViewModelStore
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NotesListViewModelTest {
    @Test
    fun loadingThenEmptyThenLongList() = runTest {
        Dispatchers.setMain(
            UnconfinedTestDispatcher(testScheduler)
        )
        val viewModelStore = ViewModelStore()
        try {
            val reader = ControlledNotesReader()
            val vm = NotesListViewModel("test-account-A", reader)
            viewModelStore.put("list", vm)

            val collector = backgroundScope.launch(
                UnconfinedTestDispatcher(testScheduler)
            ) {
                vm.ui.collect { /* kích hoạt stateIn */ }
            }
            assertEquals(
                NotesListUiState.Loading,
                vm.ui.value
            )

            reader.respond(
                "test-account-A",
                NotesUiFixtures.empty()
            )
            runCurrent()
            assertEquals(
                NotesListUiState.Empty,
                vm.ui.value
            )

            reader.respond(
                "test-account-A",
                NotesUiFixtures.longList()
            )
            runCurrent()
            val content =
                vm.ui.value as NotesListUiState.Content
            assertEquals(150, content.notes.size)
            assertEquals("note-149", content.notes.last().id)

            collector.cancel()
        } finally {
            viewModelStore.clear()
            Dispatchers.resetMain()
        }
    }
}
~~~

**Test này chạy JVM** nếu đã thêm Lifecycle/ViewModel và kotlinx-coroutines-test phù hợp. Bởi ViewModel dùng viewModelScope trên Main, test phải setMain và resetMain. Đặt ViewModel vào ViewModelStore để clear trong finally, tránh giữ job sau test.

Đây **không** phải test Activity hoặc IME. Nó chứng minh mapping từ một nguồn giả có thời điểm xác định sang UI state; những assert khả năng hiển thị/click/scroll thuộc Compose UI test ở mục 8–10.

### 11.5. Chuyển tài khoản và không rò dữ liệu

Fake reader trên phân luồng theo accountId; khi chuyển từ A sang B, màn không được giữ danh sách riêng A như placeholder của B. Có thể:

1. Tạo ViewModel theo account-scoped navigation destination và dọn ViewModel cũ.
2. Hoặc dùng SessionStore/flatMapLatest để chuyển Flow, đồng thời phát Loading(B) hoặc state trống an toàn trước khi đọc dữ liệu B.
3. Assert nội dung A không xuất hiện ở UI B **trong khoảng chuyển**, không chỉ ở trạng thái cuối.

**Không cần biến mọi UI test màn dài thành test bảo mật nhiều tài khoản**. Nhưng các fixture phải không phụ thuộc session thật, và ít nhất một test riêng xác minh account scope trong repository/Room.

## 12. Room in-memory: tích hợp nguồn dữ liệu thật không giữ dữ liệu từ test trước

Sau khi đã test Composable với fixture trực tiếp, nên có một lớp kiểm thử khác chứng minh **Room → Repository → ViewModel** trả đúng dữ liệu rỗng, 150 ghi chú hoặc một ghi chú dài.

### 12.1. Entity và DAO tối thiểu cho test

~~~kotlin
package com.example.notebook.uitestdata

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.RoomDatabase
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "fixture_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val preview: String
)

@Dao
interface NoteFixtureDao {
    @Insert
    suspend fun insertAll(notes: List<NoteEntity>)

    @Query(
        "SELECT * FROM fixture_notes " +
            "WHERE accountId = :accountId ORDER BY noteId"
    )
    fun observeAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM fixture_notes " +
            "WHERE accountId = :accountId AND noteId = :noteId " +
            "LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?
}

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = false
)
abstract class NotesFixtureDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteFixtureDao
}
~~~

**Mục đích của khóa ghép:** Nếu tài khoản A và B có cùng noteId, vẫn không overwrite lẫn nhau. Dữ liệu fixture của bài có thể dùng accountId giả như **test-A**, không dùng credential thật. **Đây là Room schema dành cho bài học**, không phải migration khuyên áp dụng nguyên xi lên production.

### 12.2. Seed factory vào Room

~~~kotlin
package com.example.notebook.uitestdata

fun List<UiNote>.toEntities(
    accountId: String
): List<NoteEntity> =
    map { note ->
        NoteEntity(
            accountId = accountId,
            noteId = note.id,
            title = note.title,
            body = note.body,
            preview = note.preview
        )
    }
~~~

Không để helper **toEntities** gọi WorkManager.enqueue hoặc API mạng. Chức năng seed là tạo dữ liệu đầu vào cho test, không phải mô phỏng toàn bộ pipeline đồng bộ.

### 12.3. Instrumented test Room với database mới từng lần

~~~kotlin
package com.example.notebook.uitestdata

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesFixtureRoomTest {
    private lateinit var database: NotesFixtureDatabase

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        database = Room.inMemoryDatabaseBuilder(
            context,
            NotesFixtureDatabase::class.java
        ).build()
    }

    @After
    fun tearDown() {
        if (::database.isInitialized) database.close()
    }

    @Test
    fun emptyAccountReturnsEmptyAfterQuery() = runBlocking {
        val rows = database.noteDao()
            .observeAccount("test-A")
            .first()
        assertTrue(rows.isEmpty())
    }

    @Test
    fun longListKeepsAllIdsAndBodies() = runBlocking {
        val source = NotesUiFixtures.longList()
        database.noteDao().insertAll(
            source.toEntities("test-A")
        )

        val rows = database.noteDao()
            .observeAccount("test-A")
            .first()
        assertEquals(150, rows.size)
        assertEquals("note-000", rows.first().noteId)
        assertEquals("note-149", rows.last().noteId)

        assertTrue(
            database.noteDao()
                .observeAccount("test-B")
                .first()
                .isEmpty()
        )
    }

    @Test
    fun longNoteBodyRoundTripsExactly() = runBlocking {
        val source = NotesUiFixtures.longNote()
        database.noteDao().insertAll(
            listOf(source).toEntities("test-A")
        )

        val stored = database.noteDao().find(
            "test-A",
            NotesUiFixtures.LONG_NOTE_ID
        )
        assertEquals(source.body, stored?.body)
        assertNull(
            database.noteDao().find(
                "test-B",
                NotesUiFixtures.LONG_NOTE_ID
            )
        )
    }
}
~~~

**Vì sao tạo database mới ở @Before?** Test EMPTY phải chạy đúng kể cả sau test LONG_LIST; Room in-memory theo từng test không giữ 150 hàng từ lần trước. **@After đóng database**, nhưng nếu còn coroutine/Worker dùng database thì phải cancel/join chúng **trước khi** đóng. Test trên chỉ dùng query/suspend có điểm kết thúc nên cleanup đơn giản.

### 12.4. Khi nào không nên seed trực tiếp DAO?

Nếu mục tiêu là xác minh chính luồng tạo ghi chú (ViewModel → Repository → Room transaction → WorkManager outbox), test phải gọi API của Repository và assert transaction/outbox. Seed trực tiếp DAO **đúng cho UI-data fixture**, nhưng **không** chứng minh nút Lưu đã gọi đúng Repository hoặc server đồng bộ được.

**Đừng dùng một E2E test chậm để chứng minh mọi thứ**: UI render được test bằng Composable fixture, database roundtrip bằng Room test, Worker/outbox bằng integration test riêng; giữ một số E2E đại diện cho hành trình người dùng hoàn chỉnh.

## 13. Bộ dữ liệu biên cho ghi chú dài

LONG_NOTE 120 đoạn kiểm tra nội dung dài có cấu trúc. Để tìm lỗi layout và nhập văn bản, cần thêm **edge cases** có mục tiêu riêng: ký tự không ngắt, xuống dòng liên tiếp, emoji nhiều code point, dấu tiếng Việt và văn bản chứa cả chữ trái-sang-phải (LTR) lẫn phải-sang-trái (RTL).

### 13.1. Factory cho văn bản khó hiển thị

~~~kotlin
package com.example.notebook.uitestdata

object NoteTextEdgeFixtures {
    fun unusualText(): UiNote {
        val noSpace = "ChuỗiRấtDàiKhôngCóKhoảngTrắng".repeat(20)
        val combiningAccent = "e" + '\u0301'
        val body = listOf(
            "Dấu tiếng Việt: ă â đ ê ô ơ ư ắ ằ ẵ ặ ễ.",
            "Dấu kết hợp: " + combiningAccent,
            "Emoji: 📝 👨‍👩‍👧‍👦 🇻🇳",
            "Từ không ngắt: " + noSpace,
            "Nhiều dòng trống:",
            "",
            "",
            "Dòng sau hai dòng trống.",
            "Văn bản pha chiều: Android — مرحبا — ghi chú.",
            "URL dài: https://example.invalid/" +
                "duong-dan-kiem-thu/".repeat(10),
            "Kết thúc fixture biên."
        ).joinToString(separator = "\n")

        return UiNote(
            id = "edge-text-001",
            title = "Tiêu đề dài " + noSpace,
            body = body,
            preview = "Văn bản nhiều dạng ký tự."
        )
    }
}
~~~

**Tên miền example.invalid** là địa chỉ minh họa không dùng cho dịch vụ thật; UI test không mở URL này. Đây là dữ liệu **giả**, tránh lấy tên, email, địa chỉ hoặc ghi chú riêng tư của người dùng vào fixture.

### 13.2. Những giới hạn Unicode cần hiểu

Một emoji có thể gồm nhiều code point và nhiều đơn vị UTF-16 trong Kotlin String. Một chữ có dấu có thể được biểu diễn dạng ký tự tiền hợp thành hoặc **base character + combining mark**:

~~~text
Nhìn thấy: é

Cách 1: ký tự tiền hợp thành
Cách 2: 'e' + dấu kết hợp U+0301
~~~

Hai chuỗi có thể **trông giống nhau** nhưng khác biểu diễn code unit. Nếu ứng dụng có chức năng tìm kiếm, đếm ký tự, cắt preview hoặc so sánh văn bản, phải quyết định có chuẩn hóa Unicode hay không và test theo chính sách đó.

**Không tự lấy text.length làm “số ký tự người dùng nhìn thấy”** cho emoji nhiều code point hoặc dấu kết hợp. Nếu sản phẩm có giới hạn 10.000 ký tự, phải quy định cách đếm (UTF-16 code units, code points hay grapheme clusters), rồi mới viết test tại các biên giới hạn.

### 13.3. Các chiều dữ liệu cần thử

| Kích thước đầu vào | Fixture | Lỗi có thể phát hiện |
| --- | --- | --- |
| Body hoàn toàn rỗng | body = "" | Placeholder/validation và Save policy. |
| Chỉ khoảng trắng/xuống dòng | body chứa spaces/newlines | Trim ngoài ý muốn, coi ghi chú hợp lệ thành rỗng. |
| Một dòng rất dài không có space | noSpace lặp nhiều lần | Overflow ngang, clip ở mép màn. |
| 120 đoạn dài | LONG_NOTE | Không cuộn đến cuối, layout quá cao, mất marker. |
| Dấu tiếng Việt và combining marks | unusualText | Mất dấu hoặc so sánh text không như mong đợi. |
| Emoji ZWJ/flag | unusualText | Cắt giữa cụm emoji, cursor nhảy sai. |
| RTL/LTR hỗn hợp | unusualText | Đảo dấu câu, cursor/focus sai khi đổi layoutDirection. |
| Text gần giới hạn sản phẩm | max-1, max, max+1 theo contract | Sai validation và truncation. |

**Không đưa mọi edge case vào một UI test duy nhất** rồi chỉ assert không crash; hãy đặt mục tiêu rõ cho từng fixture. Ví dụ test “từ không ngắt không đẩy nút Lưu khỏi màn” khác test “emoji vẫn giữ nguyên sau Room roundtrip”.

### 13.4. Kiểm thử thao tác nhập ngắn nhưng có Unicode

~~~kotlin
package com.example.notebook.uitestdata

import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextReplacement
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteEditorUnicodeTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun replacementPreservesNewlinesAndEmoji() {
        val note = UiNote(
            id = "unicode-edit-001",
            title = "Ghi chú Unicode",
            body = "Bản nháp",
            preview = "Bản nháp"
        )
        val replacement = "Tiếng Việt có dấu 📝" +
            "\nDòng thứ hai" +
            "\nKẾT THÚC"
        var saved: String? = null

        rule.setContent {
            MaterialTheme {
                NoteEditorScreen(
                    note = note,
                    onSave = { saved = it }
                )
            }
        }

        rule.onNodeWithTag("note.editor.body")
            .performTextReplacement(replacement)
        rule.onNodeWithTag("note.editor.save")
            .performClick()

        rule.runOnIdle {
            assertEquals(replacement, saved)
        }
    }
}
~~~

Test này sử dụng API nhập của Compose Test, không kiểm tra tất cả IME/bàn phím thật. Khi phát hành, kiểm thử bổ sung trên các bàn phím Android phổ biến, cỡ font, chế độ split-screen và thao tác copy/paste với dữ liệu dài.

## 14. Accessibility và màn hình nhiều cấu hình

UI fixture có giá trị khi được chạy dưới **nhiều điều kiện hiển thị**, không chỉ một emulator 1080p và font scale mặc định.

### 14.1. Cỡ chữ lớn

Với font scale lớn (ví dụ **1,3×; 1,5×; 2,0×**, tùy cấu hình hệ thống hỗ trợ), kiểm tra:

- Empty state không chồng chữ lên nút “Tạo ghi chú”.
- Danh sách 150 note vẫn cuộn được; mỗi hàng có vùng click đủ rộng.
- Tiêu đề dài có thể xuống dòng hoặc ellipsis theo policy.
- Màn chi tiết không cắt đoạn cuối; màn editor vẫn có nút Lưu tiếp cận được.
- Không dùng một chiều cao **cố định bằng dp** để ép Text phải nằm trong một hàng khi người dùng tăng font.

**Đừng khẳng định test phát hiện mọi lỗi font scale chỉ bằng cách truyền fontSize lớn vào một Text**. Cần kiểm tra cả density/fontScale thực tế của thiết bị hoặc test harness; screenshot/golden theo một cấu hình chỉ là một phần.

### 14.2. Chiều ngang hẹp, xoay màn và bàn phím mềm

| Cấu hình | Kịch bản cần thử |
| --- | --- |
| Điện thoại hẹp/portrait | Chuỗi không có khoảng trắng không đẩy UI vượt mép. |
| Landscape | Danh sách còn cuộn/nhấn được; khi editor mở bàn phím, nút Lưu không bị che vĩnh viễn. |
| Split-screen/multi-window | Nội dung co lại hợp lý, state không bị mất chỉ vì resize. |
| IME đang mở | Long note có thể chỉnh sửa và người dùng tiếp cận nút Lưu. |
| Rotation | Nếu sản phẩm yêu cầu, vị trí đọc/draft được giữ theo lifecycle và storage policy. |

**Một test Compose tạo Composable mới chưa mô phỏng process death**. Muốn kiểm tra Activity recreation, dùng test Activity/Android lifecycle phù hợp; muốn kiểm tra dữ liệu còn sau process kill, phải có nguồn bền như Room, không chỉ test nhớ state ở composition.

### 14.3. Ngôn ngữ và chiều chữ

Fixture tiếng Việt giúp bộc lộ dấu Unicode và nhãn dài. Nhưng ứng dụng có thể phát hành thêm ngôn ngữ khác:

- Không viết test chỉ dựa vào text tiếng Việt **nếu test mục tiêu là click một nút ổn định qua mọi locale**; ưu tiên testTag/semantics action và assertions text theo resource locale.
- Khi test nội dung dịch, **phải** assert chuỗi/nguồn resource theo locale cụ thể.
- RTL nên được test bằng **LayoutDirection.Rtl** và các đoạn văn hỗn hợp, nhưng không giả định tất cả câu tiếng Việt sẽ đảo trật tự ký tự.
- Không hardcode đo chiều rộng text bằng px trên mọi device/density.

### 14.4. Semantics phục vụ người dùng thật

Một hàng note click được cần có **action semantics** và label được người dùng trợ năng hiểu:

~~~kotlin
// Trong Compose UI Test:
rule.onNodeWithTag("note.row.note-149")
    .assertHasClickAction()
~~~

Test tag định vị node cho test, nhưng TalkBack dựa vào **nội dung, role, action, state description** của semantics. Với icon chỉ có hình, thêm contentDescription thích hợp; không đọc dài body theo cách khiến người dùng phải nghe 120 đoạn khi chỉ cần tiêu đề trong danh sách.

### 14.5. Khi nào thêm screenshot/golden tests?

Golden test phù hợp để kiểm tra bố cục empty state, hàng list với title dài hoặc màn detail ở một cấu hình đã cố định. Để giảm nhiễu:

1. Cố định bộ fixture, fonts/device profile/density/fontScale/locale/theme.
2. Tắt animation hoặc đồng bộ animation theo framework phù hợp.
3. Chụp ở thời điểm UI idle và dữ liệu đã sẵn sàng.
4. So sánh với baseline được review, không tự động chấp nhận mọi hình mới.
5. Duy trì **semantic assertions** cho hành động, cuộn và body; screenshot không thay thế kiểm thử nội dung.

**Không đưa hình chụp dữ liệu người dùng thật vào baseline**; fixture giả có tên/văn bản không nhạy cảm giúp CI và code review an toàn hơn.

## 15. Danh sách lớn, LazyColumn và phân biệt kiểm thử hiệu năng

**150 item** thường đủ để kiểm tra cuộn vượt viewport, ID item đầu/cuối và hành động mở. Khi muốn đánh giá hành vi ở 1.000–5.000 item, mục tiêu kiểm thử phải cụ thể hơn:

- Tạo fixture nhanh và không dùng network/Room seed từng row một cách vô ích.
- LazyColumn không compose tất cả item ngay khi màn hình hiển thị.
- Scroll có thể đi tới phần tử cuối mà không lag quá tiêu chí đã đặt.
- Keys và UI state không bị trộn khi filter/sort/chèn/xóa.
- Nội dung text dài trong một row không khiến mọi row phải layout lại liên tục.
- Với dữ liệu lấy từ server, **Paging 3 + Room** có thể cần được thử riêng để không tải toàn bộ 5.000 item vào bộ nhớ.

### 15.1. Sinh dữ liệu mức stress có chủ đích

~~~kotlin
val normalCase = NotesUiFixtures.longList(count = 150)
val stressCase = NotesUiFixtures.longList(count = 5000)

check(normalCase.size == 150)
check(stressCase.size == 5000)
check(stressCase.last().id == "note-4999")
~~~

**Không đưa stressCase=5000 vào mọi test UI**. Test xác minh empty state, nút Tạo hoặc unicode trong editor không cần 5.000 item; chạy lại dữ liệu lớn thường làm bộ test chậm, tăng flakiness và không tăng độ bao phủ.

### 15.2. UI test không phải benchmark

Một Compose UI test kiểm tra scroll tới index 149 và không crash là **kiểm thử chức năng**. Nó chưa đo:

- Jank frame, dropped frames hoặc thời gian frame percentile.
- Thời gian từ Activity start tới lúc nội dung thực sự sẵn sàng.
- Lượng bộ nhớ/GC khi có hàng nghìn item.
- Thời gian mở editor chứa body 100 KB.
- Chi phí xử lý Room query + Mapping + Paging trên thiết bị chậm.

Khi mục tiêu là performance, dùng **Macrobenchmark/JankStats/Profiler và baseline profile** theo công cụ Android phù hợp, chạy trên thiết bị/điều kiện có kiểm soát. Mọi mốc thời gian/độ trễ phải được đo thực tế, không gán một ngưỡng tưởng tượng rồi nói bài test đạt.

### 15.3. Long text có giới hạn thiết kế

Ghi chú 120 đoạn minh họa một nội dung đủ dài để buộc scroll. Không có nghĩa mọi ghi chú 10 MB nên đặt vào một TextField hay một SavedStateHandle. Với nội dung cực lớn, cần thiết kế:

1. **Lưu trong Room/file** theo mục đích, không giữ bản copy dư thừa.
2. **Editor có xử lý input phù hợp**, tránh tái tính toán toàn body trên từng ký tự.
3. **Snapshot/autosave** khi người dùng yêu cầu, có cơ chế phục hồi draft.
4. **Kiểm thử thiết bị** ở những mốc kích thước thật do sản phẩm cam kết.
5. **Không cắt lặng lẽ** nội dung dài trước khi lưu nếu không có quy tắc sản phẩm rõ.

### 15.4. WorkManager chỉ là nền đồng bộ, không quyết định fixture hiển thị

Nếu 150 note có vài bản ghi **isPendingSync=true**, màn hình có thể hiển thị nhãn **“Chờ đồng bộ”** ngay khi offline. Không cần tạo một Worker cho từng note chỉ để UI test một nhãn:

~~~text
Fixture / Room outbox state
           │
           ▼
     ViewModel/UiNote
           │
           ▼
    LazyColumn displays "Chờ đồng bộ"
~~~

Để test WorkManager thực sự đồng bộ được, tạo test riêng với fake API/Room outbox và kiểm tra server ACK; không dùng state do UI fixture tự gán làm bằng chứng một HTTP request đã thành công.

## 16. Ma trận kiểm thử theo ba nhóm dữ liệu

Mỗi ca trong ma trận dưới đây **bắt đầu từ dữ liệu fixture được mô tả**, không tiếp tục trạng thái từ ca trước. Các ID/marker đều là dữ liệu học tập giả. Để giảm độ khó chẩn đoán, phân chia kiểm thử **dữ liệu thuần, Compose UI, Room/ViewModel integration và thiết bị thật**.

### 16.1. EMPTY: trạng thái rỗng, đang tải và lỗi

| Ca | Đầu vào | Assertion chính | Tầng kiểm thử |
| --- | --- | --- | --- |
| 01 | empty(), đã tải xong | Hiện notes.empty + nút Tạo; notes.list không tồn tại. | Compose UI. |
| 02 | Loading | Hiện progress; không lóe “Chưa có ghi chú”. | Compose UI. |
| 03 | Repository phát [] sau Loading | ViewModel chuyển chính xác Loading → Empty. | JVM fake. |
| 04 | Repository lỗi khi đọc | Error được phân biệt với Empty. | JVM/Compose. |
| 05 | Nhấn nút Tạo trên empty state | onCreate được gọi đúng một lần. | Compose UI. |
| 06 | Room test A không có bản ghi | DAO trả 0 row cho A dù B có thể có dữ liệu. | Room in-memory. |
| 07 | Search filter không có kết quả | Empty-filter wording/clear filter đúng contract. | UI integration. |
| 08 | Device offline nhưng Room có note | Không hiện empty do thiếu mạng; render local data. | Room/Compose integration. |
| 09 | Font scale 2× trên empty state | Nhãn, CTA không chồng/lấp hoặc mất khả năng click. | Device/screenshot + semantics. |
| 10 | Rotation khi ở empty state | Không sinh note mới hay duplicate click/navigation. | Instrumented lifecycle. |

### 16.2. LONG_LIST: ID, scroll, cập nhật và hiệu năng

| Ca | Đầu vào | Assertion chính | Tầng kiểm thử |
| --- | --- | --- | --- |
| 11 | 150 notes | Factory size=150, ID duy nhất note-000…149. | JVM unit. |
| 12 | 150 notes, màn vừa mở | notes.list hiển thị, notes.empty vắng mặt. | Compose UI. |
| 13 | Cuộn tới index 75 | note-075 hiển thị và có tiêu đề số 076. | Compose UI. |
| 14 | Cuộn tới index 149 | note-149 hiển thị; click mở đúng ID. | Compose UI. |
| 15 | Assert note-149 trước scroll | Test phải hiểu node có thể chưa compose, không kết luận sai dữ liệu. | Test design review. |
| 16 | Có 2 note cùng key | Fixture validation từ chối; không dùng index che lỗi. | JVM/Compose. |
| 17 | Chèn note-NEW ở đầu | Click note-075 vẫn mở note-075. | Compose UI. |
| 18 | Xóa một note ở giữa | Không còn item bị xóa, những ID khác vẫn đúng. | Compose UI. |
| 19 | Sort đảo thứ tự | ID không đổi, vị trí thay theo sort policy. | JVM/Compose. |
| 20 | Mỗi item có pending sync theo quy tắc | Nhãn đúng item, không tự báo ACK. | JVM/Compose. |
| 21 | 150 note được seed Room A | Trả 150 note đúng thứ tự, B không nhìn thấy. | Room instrumented. |
| 22 | 5.000 note, stress fixture | Scroll/render theo mục tiêu stress, không assert tất cả 5.000 nodes đang compose. | UI stress/benchmark. |
| 23 | Landscape hoặc narrow width | List còn tương tác, tiêu đề dài không đẩy icon/nút. | Device/UI. |
| 24 | Danh sách nhanh chóng thay dữ liệu | Không crash duplicate-key, không mở sai note khi click. | UI integration. |

### 16.3. LONG_NOTE: xem, sửa và lưu text dài

| Ca | Đầu vào | Assertion chính | Tầng kiểm thử |
| --- | --- | --- | --- |
| 25 | 120 đoạn + END_MARKER | Có đoạn 001/060/120, body dài và marker cuối. | JVM factory. |
| 26 | Detail của longNote | Semantics Text chứa đầu/giữa/cuối, không thay bằng preview. | Compose UI. |
| 27 | Detail scroll tới footer | note.detail.end có thể cuộn vào viewport. | Compose UI. |
| 28 | Editor ban đầu chứa longNote | onSave trả toàn bộ body không cắt. | Compose UI. |
| 29 | Thay body bằng text Unicode nhiều dòng | onSave giữ đúng newline, dấu và emoji. | Compose UI. |
| 30 | Long note seed và đọc lại Room | stored.body = original.body. | Room instrumented. |
| 31 | Body chỉ toàn khoảng trắng | Save/validation theo policy, không auto trim trái hợp đồng. | JVM/Compose. |
| 32 | Body có chuỗi không có space | Không overflow mép màn/ngăn nút Lưu. | Device/golden. |
| 33 | Emoji ZWJ/combining marks | Không hỏng dữ liệu khi edit/Room roundtrip. | JVM/Room/Compose. |
| 34 | RTL/LTR hỗn hợp | Cursor/bố cục phù hợp khi đổi LayoutDirection. | Device/Compose. |
| 35 | Font scale 2× | Có thể cuộn đến cuối/nút Lưu. | Instrumented/device. |
| 36 | Editor mở IME trên màn hẹp | Nút Lưu còn tiếp cận được theo UX. | Device/IME test. |
| 37 | Rotate khi chưa bấm Lưu | Draft được giữ nếu sản phẩm cam kết; demo remember không tự bảo đảm. | Lifecycle integration. |
| 38 | Process death giữa edit và save | Dữ liệu khôi phục theo autosave/draft policy, không giả định SavedState giữ mọi byte. | Device/integration. |
| 39 | Lưu long note khi offline | Room commit và UI báo “Đã lưu trên thiết bị”; sync chờ. | Room/WorkManager integration. |
| 40 | WorkManager sync long note lỗi tạm thời | Giữ operation ID, không xóa nội dung đã commit. | Worker/API test. |

### 16.4. Cách ly và khả năng tái lập

| Ca | Điều kiện | Assertion |
| --- | --- | --- |
| 41 | Chạy EMPTY sau LONG_LIST | EMPTY vẫn có 0 ghi chú nhờ fixture/DB độc lập. |
| 42 | Chạy LONG_NOTE sau EMPTY | Long note vẫn chứa 120 đoạn; không phụ thuộc state trước. |
| 43 | Hai tests chạy song song | Fake repo, test DB, clock, account ID không bị chia sẻ ngầm. |
| 44 | Fake repository phát trước khi subscribe | Test nhận biết SharedFlow replay=0 có thể bỏ event. |
| 45 | Hủy UI collector sau test | Không còn coroutine dùng DB hoặc fake của test đã kết thúc. |
| 46 | Locale thay đổi | TestTag/semantics ổn định; text assertion lấy theo locale được kiểm thử. |
| 47 | Không cấp POST_NOTIFICATIONS | Kiểm thử danh sách/ghi chú vẫn chạy; notification không phải nguồn sự thật của Room. |
| 48 | CI dùng máy khác density/font | Semantic assertions không phụ thuộc tọa độ pixel; golden test cấu hình riêng. |

**Không cộng dồn 48 ca thành một mega-test**. Mỗi ca nên có **mục tiêu, setup, assertion và cleanup** rõ. Khi một test fail, báo cáo cần giúp xác định lỗi nằm ở fixture factory, ViewModel mapping, Compose semantics, Room hay thiết bị.

## 17. Lỗi thường gặp khi chuẩn bị dữ liệu UI test

### Lỗi 1 — Dùng dữ liệu ghi chú thật của người dùng

Fixture không tái lập, có nguy cơ lộ nội dung riêng tư qua CI/screenshot. **Sửa:** sinh ghi chú giả xác định, không dùng token, địa chỉ hoặc ảnh cá nhân thật.

### Lỗi 2 — Dùng dữ liệu khác nhau mỗi lần bằng random không seed

Test fail khó reproduce, ID/nội dung thay đổi khi chạy lại. **Sửa:** factory cố định hoặc random có seed được ghi lại trong log test không nhạy cảm.

### Lỗi 3 — Một MutableList global dùng chung cho mọi test

Test LONG_LIST thêm 150 note; test EMPTY vẫn thấy danh sách cũ. **Sửa:** tạo List/Repository/DB mới cho từng test, không mutate singleton fixture.

### Lỗi 4 — Coi emptyList ban đầu là đã tải xong

UI nhấp nháy “Chưa có ghi chú” khi Flow Room chưa phát. **Sửa:** trạng thái Loading rõ, chỉ Empty sau kết quả đọc thành công.

### Lỗi 5 — Coi query thất bại là Empty

App che lỗi database/network thành “Chưa có ghi chú”. **Sửa:** Error state độc lập, test fake ném exception và assert đúng.

### Lỗi 6 — Test màn trống mà vẫn seed một ghi chú mặc định

Test thực tế không kiểm tra empty. **Sửa:** fixture EMPTY có 0 row; assert count bằng 0 trước khi render.

### Lỗi 7 — Dùng cùng một noteId cho 150 item trong LazyColumn

Duplicate key, state item có thể sai hoặc Compose báo lỗi. **Sửa:** ID ổn định, duy nhất trong list; assert distinct IDs.

### Lỗi 8 — Dùng index làm key và làm ID khi điều hướng

Sau sort/chèn/xóa, click mở sai ghi chú. **Sửa:** key/testTag/onOpen lấy từ note.id, index chỉ dùng cho thao tác scroll.

### Lỗi 9 — Gọi assertIsDisplayed cho item cuối trước khi scroll

LazyColumn chưa compose item ngoài viewport. **Sửa:** performScrollToIndex/performScrollToNode trước, rồi assert/click.

### Lỗi 10 — Đếm onAllNodes để kết luận có đúng 150 ghi chú

Lazy UI chỉ có một phần semantics nodes đang tồn tại. **Sửa:** assert factory/repository count riêng, UI test scroll đầu/giữa/cuối.

### Lỗi 11 — Viết assertion dựa hoàn toàn vào chuỗi title đã dịch

Locale khác khiến test fail dù action đúng. **Sửa:** dùng testTag/semantics action cho điều hướng; assert text riêng theo locale mục tiêu.

### Lỗi 12 — Chụp screenshot đầu danh sách và coi danh sách dài đã được test

Item cuối, lazy scroll và navigation chưa được kiểm tra. **Sửa:** cuộn tới index 149, click và assert đúng noteId.

### Lỗi 13 — Chỉ dùng body "AAAA..." khi kiểm tra long note

Không phát hiện mất xuống dòng, Unicode và middle/end paragraphs. **Sửa:** sinh 120 đoạn đánh số, emoji và marker cuối.

### Lỗi 14 — Rút gọn body trong fixture thay vì chỉ rút gọn preview

Detail nhận body đã cắt nên không thể test full text. **Sửa:** giữ body nguyên; preview là field hoặc phép biến đổi riêng có contract.

### Lỗi 15 — Dùng maxLines=2 cho màn chi tiết

Nội dung cuối bị cắt dù list preview đẹp. **Sửa:** detail cuộn được, test marker cuối.

### Lỗi 16 — Assert body có END_MARKER nhưng không thử cuộn

Semantics có thể chứa text dù phần nhìn thấy không tới cuối. **Sửa:** performScrollTo footer và assertIsDisplayed, thêm golden test khi cần.

### Lỗi 17 — Chỉ test Save callback mà khẳng định Room đã lưu

Callback có thể chạy trong khi Repository transaction thất bại. **Sửa:** Room/integration test đọc lại body sau commit, UI xác nhận trạng thái phù hợp.

### Lỗi 18 — Dùng rememberSaveable cho body hàng MB

SavedState Bundle có giới hạn; app có thể gặp lỗi quá lớn khi recreation. **Sửa:** giữ ID/trạng thái nhỏ, draft lớn được persist theo lifecycle/storage policy.

### Lỗi 19 — Test nhập 20.000 ký tự bằng hàng chục nghìn key events

Test UI chậm và dễ flaky dù mục tiêu chỉ là render long body. **Sửa:** inject body dài như initial state, test nhập Unicode bằng chuỗi ngắn riêng.

### Lỗi 20 — Dùng Thread.sleep để đợi Room/Compose

Test pass ở máy nhanh, fail ở CI chậm. **Sửa:** Compose test synchronization, runOnIdle/waitUntil theo trạng thái, coroutine test dispatcher và fake event có điều khiển.

### Lỗi 21 — Không cleanup Room/collector khi test kết thúc

Test tiếp theo có thể bị callback cũ hoặc database bị khóa. **Sửa:** cancel/join coroutine trước, đóng DB và resources fixture sau.

### Lỗi 22 — Dữ liệu fake không phân vùng theo tài khoản

UI B có thể thấy note A sau logout/switch. **Sửa:** account-scoped reader/Room query, test A/B riêng và đối chiếu quyền khi điều hướng.

### Lỗi 23 — Long word/RTL/emoji không có trong bất kỳ fixture nào

Các lỗi overflow và text shaping chỉ xuất hiện sau phát hành. **Sửa:** thêm fixture biên riêng, chạy trên locale/density/font scale cần hỗ trợ.

### Lỗi 24 — Dùng một kích thước màn và font scale mặc định

Không phát hiện nút Lưu bị bàn phím che hoặc empty CTA overflow. **Sửa:** chạy ma trận hẹp/landscape/font scale/IME phù hợp, dùng semantic + visual tests.

### Lỗi 25 — Đánh giá hiệu năng bằng một UI test không crash

Không crash không chứng minh frame time, memory hoặc jank đạt yêu cầu. **Sửa:** benchmark/Profiler/JankStats riêng với dữ liệu cố định và thiết bị đo phù hợp.

### Lỗi 26 — Trộn đồng bộ mạng vào fixture UI

Mỗi lần mở màn fixture lại enqueue Worker hoặc gọi server, test bất ổn và chậm. **Sửa:** fixture UI chỉ cấp state; kiểm thử WorkManager/Room outbox riêng.

## 18. Bài tập thực hành

**Hướng dẫn:** Các bài tập **độc lập**. Nếu không ghi khác, sử dụng factory của bài: **EMPTY = 0 note**, **LONG_LIST = 150 note** với ID note-000 đến note-149, **LONG_NOTE = 120 đoạn** có END_MARKER. Mọi dữ kiện là giả lập và không cộng dồn giữa bài. Khi một kết quả yêu cầu điều kiện thiết bị/SDK, nêu rõ điều đó trong bài giải.

### Bài 1 — Thiết kế fixture màn rỗng đúng nghĩa

Ứng dụng mở màn danh sách, Repository chưa đọc xong Room và StateFlow hiện chứa emptyList làm giá trị khởi tạo. Một test thấy “Chưa có ghi chú” và kết luận empty state đúng.

Hãy giải thích vì sao kết luận sai. Thiết kế **Loading**, **Empty** và **Content** để chỉ hiện Empty khi đã đọc xong và thực sự có 0 row.

### Bài 2 — Test nút Tạo ghi chú

Với EMPTY, viết các assertion trong Compose UI Test để chứng minh:

1. notes.empty hiển thị.
2. notes.list và notes.loading không tồn tại.
3. Nút notes.create click được.
4. Callback onCreate được gọi đúng **một lần**.

Nếu test này pass, đã chứng minh ghi chú được lưu trong Room chưa? Vì sao?

### Bài 3 — Factory 150 ghi chú

Tạo một List có 150 UiNote mà ID bắt đầu **note-000** và kết thúc **note-149**, không ID nào trùng. Tiêu đề nhãn người dùng bắt đầu **Ghi chú số 001**.

Hãy viết assertion count, first ID, last ID và distinct count. Vì sao ID không nên tạo từ System.currentTimeMillis() trong fixture?

### Bài 4 — Cuộn tới note cuối

Một test chạy:

~~~kotlin
rule.onNodeWithTag("note.row.note-149")
    .assertIsDisplayed()
~~~

ngay sau setContent với LONG_LIST. Test fail.

Điều gì có thể là nguyên nhân dù dữ liệu đủ 150 item? Viết hai bước test đúng với LazyColumn. Nếu sau scroll item cuối vẫn không tìm được, bạn cần kiểm tra các nguyên nhân nào?

### Bài 5 — Sai lệch index và title

Factory tạo:

~~~text
index = 75
id    = note-075
title = Ghi chú số 076
~~~

Tại sao title là 076 chứ không phải 075? Nêu một cách viết assertion để test **đúng ID và đúng tiêu đề** mà không nhầm thứ tự zero-based/one-based.

### Bài 6 — Chèn một ghi chú vào đầu list

Người dùng đang chọn note-075. Ứng dụng chèn note-NEW vào đầu danh sách rồi recompose.

Một implementation dùng **key = index** và **onOpen(index)**. Hãy phân tích lỗi có thể xảy ra, và sửa bằng stable key/ID trong LazyColumn và navigation callback.

### Bài 7 — Có nên assert 150 semantic nodes?

Một test viết:

~~~kotlin
val count = rule.onAllNodesWithTag("note.row")
    .fetchSemanticsNodes().size
assertEquals(150, count)
~~~

Hãy tìm **hai vấn đề**. Thiết kế thay thế gồm một unit test count dữ liệu và một Compose UI test scroll.

### Bài 8 — Ghi chú 120 đoạn

LONG_NOTE có 120 đoạn đánh số và marker “KẾT THÚC NỘI DUNG MẪU”.

Đề xuất assertion để kiểm tra đoạn **001, 060, 120**, marker cuối và khả năng cuộn thực tế đến footer. Vì sao assert body chứa marker chưa đủ chứng minh người dùng có thể đọc tới cuối?

### Bài 9 — Save callback không được cắt body

NoteEditorScreen nhận longNote, người dùng không thay đổi gì rồi bấm Lưu.

Hãy viết một assertion **so sánh toàn bộ chuỗi** từ onSave với note.body. Nếu callback bằng nhau, đã chứng minh Room và backend đều lưu thành công chưa?

### Bài 10 — Test Unicode và xuống dòng

Một ghi chú chứa:

~~~text
Tiếng Việt có dấu 📝
Dòng thứ hai
KẾT THÚC
~~~

Đề xuất test dùng performTextReplacement, bấm Lưu và assert chuỗi chính xác. Vì sao không cần giả lập người dùng gõ 20.000 ký tự cho test này?

### Bài 11 — Ký tự không ngắt và cỡ chữ lớn

Một title chứa **ChuỗiRấtDàiKhôngCóKhoảngTrắng** lặp 20 lần; thiết bị màn hẹp, font scale 2×.

Thiết kế mục tiêu kiểm thử: phần nào trong list được phép ellipsis, phần nào ở detail phải cuộn/hiển thị đầy đủ, nút nào vẫn phải click được? Có nên dùng hardcoded pixel width trong assertion?

### Bài 12 — Đơn vị độ dài Unicode

Kotlin String.length trả một số cho chuỗi emoji chứa flag hoặc chuỗi ZWJ. Người dùng nhìn thấy ít biểu tượng hơn số code unit.

Nếu sản phẩm giới hạn **10.000 ký tự**, cần quyết định gì trước khi viết test max-1/max/max+1? Vì sao test tính “số ký tự nhìn thấy” bằng String.length có thể sai?

### Bài 13 — Loading → Empty → Content

ControlledNotesReader lần lượt:

~~~text
T0: chưa phát dữ liệu
T1: respond(account A, emptyList)
T2: respond(account A, 150 notes)
~~~

Hãy ghi UI state kỳ vọng tại từng mốc, trình tự subscribe/emit đúng với MutableSharedFlow(replay=0) và các assertions quan trọng.

### Bài 14 — Room test rò dữ liệu giữa ca

Test LONG_LIST insert 150 row vào Room. Test EMPTY chạy sau nó và vẫn thấy 150 note.

Hãy nêu nguồn rò có thể có và cách tổ chức **@Before/@After** để tạo in-memory DB mới, cancel collector và đóng DB đúng thứ tự. Vì sao việc buộc test chạy theo thứ tự EMPTY trước LONG_LIST không phải giải pháp?

### Bài 15 — Hai tài khoản cùng noteId

Account A có noteId=note-000 với body “A riêng tư”, account B có cùng noteId với body “B riêng tư”.

Đề xuất Room primary key/query và fixture assertions để đảm bảo khi B đăng nhập, UI không hiển thị nội dung A. Nên lọc ở Compose hay DAO/Repository? Vì sao?

### Bài 16 — Offline và trạng thái đồng bộ

Trong LONG_LIST, một số note có isPendingSync=true. Thiết bị mất mạng, Room vẫn chứa 150 note.

UI nào phải hiện? Có được chuyển toàn bộ danh sách thành Empty hoặc tự báo “Đã đồng bộ” sau khi WorkManager được enqueue không? Nêu test phù hợp cho phần giao diện và phần Worker.

### Bài 17 — Screenshot/golden test thay cho semantics?

Một nhóm chỉ chụp screenshot đầu danh sách 150 note, so pixel và gọi đó là “đã test toàn bộ LazyColumn”.

Hãy chỉ ra ít nhất bốn hành vi chưa được chứng minh. Đề xuất kết hợp semantic UI test, dữ liệu fixture và screenshot test trong điều kiện được cố định.

### Bài 18 — Rotation và draft chưa lưu

NoteEditorScreen trong ví dụ giữ draft bằng remember(note.id). Người dùng sửa một ghi chú dài nhưng chưa bấm Lưu, sau đó xoay màn hoặc process chết.

Đoạn code ví dụ có cam kết giữ draft không? Hãy thiết kế cơ chế ViewModel/Room autosave nếu sản phẩm yêu cầu và test nào kiểm tra recreation/process death thật.

### Bài 19 — Test hiệu năng của danh sách dài

Một test Compose UI với 5.000 item chạy xong và không crash. Nhóm kết luận list “đạt 60 FPS trên mọi thiết bị”.

Kết luận đó có hợp lý không? Hãy nêu các chỉ số cần đo, thiết bị/điều kiện phải cố định và công cụ phù hợp để benchmark.

### Bài 20 — Thiết kế test plan hoàn chỉnh

Lập ma trận ít nhất **12 ca**, bắt buộc có:

1. EMPTY thật sự 0 row.
2. Loading không nhầm Empty.
3. Nút Tạo hoạt động.
4. LONG_LIST 150 ID duy nhất.
5. Scroll tới item giữa và cuối.
6. Click cuối mở đúng note ID.
7. Chèn/xóa/sort không trộn state item.
8. LONG_NOTE còn đoạn cuối và cuộn được.
9. Unicode + newline không mất khi Save/Room roundtrip.
10. Font scale lớn và IME.
11. Test isolation giữa EMPTY/LONG_LIST.
12. Offline/Room và account scope.

Với mỗi ca, ghi **fixture đầu vào, hành động, kết quả kỳ vọng, tầng test** và **tài nguyên cần cleanup**. Không dùng tiêu chí duy nhất “PASS nếu không crash”.

## 19. Gợi ý tự đối chiếu

- **Bài 1:** Loading là trạng thái chưa có kết quả đọc; emptyList được dùng làm **giá trị khởi tạo** không chứng minh database thật rỗng. Chỉ phát Empty sau truy vấn đã hoàn tất thành công với 0 row. Nếu có note thì Content, nếu đọc lỗi thì Error.

- **Bài 2:** Render NotesListUiState.Empty, assert notes.empty displayed, notes.list/notes.loading doNotExist, click notes.create và assert callback counter = 1 qua runOnIdle. Test chỉ chứng minh **UI phát event**, chưa chứng minh navigation, Room commit hoặc server.

- **Bài 3:** Dùng List(150) với index 0..149 và ID theo index.padStart(3,'0'); assert size=150, first ID note-000, last ID note-149 và distinct().size=150. Clock/random ID khiến kết quả thay đổi theo thời điểm, khó reproduce khi CI fail và không giúp phát hiện lỗi key.

- **Bài 4:** LazyColumn không compose các item chưa vào viewport. Gọi **onNodeWithTag("notes.list").performScrollToIndex(149)** trước rồi **onNodeWithTag("note.row.note-149").assertIsDisplayed()**; có thể click và assert onOpen("note-149"). Nếu vẫn fail, kiểm tra fixture count, unique keys, state Content, tag của row, thứ tự sort/filter, scroll semantics và khả năng list chiếm kích thước phù hợp.

- **Bài 5:** Index bắt đầu bằng 0 còn số ghi chú hiển thị bắt đầu bằng 1. Scroll tới index 75; assert note.row.note-075 displayed và title **“Ghi chú số 076”**. Không dùng title làm ID.

- **Bài 6:** Khi chèn note vào đầu, index cũ đổi. Nếu key = index, state/selection có thể gắn sai item; onOpen(index) cũng có thể mở nhầm. Dùng **items(notes, key = { it.id })** và callback **onOpen(note.id)**; test click note-075 sau khi cập nhật list và assert vẫn mở đúng ID.

- **Bài 7:** Tag ví dụ chỉ gắn ở **note.row.<id>**, nên tìm exact tag "note.row" có thể trả 0; đồng thời LazyColumn không compose toàn bộ 150 item. Assert count từ factory/repository, rồi Compose test scroll và tương tác note đầu/giữa/cuối. Đừng suy số lượng dữ liệu từ số semantic nodes hiện tại.

- **Bài 8:** Assert body chứa đoạn 001/060/120 và END_MARKER ở semantics; gọi **performScrollTo()** trên **note.detail.end** rồi assertIsDisplayed. Một chuỗi có marker trong semantics vẫn có thể không thể cuộn tới cuối nếu container hoặc layout sai.

- **Bài 9:** Capture onSave body và dùng **assertEquals(note.body, savedBody)**, không chỉ endsWith(marker). Điều đó chứng minh callback nhận đủ text. Cần test Repository/Room và backend riêng để chứng minh local commit/ACK.

- **Bài 10:** Render editor với body ngắn, dùng performTextReplacement("Tiếng Việt có dấu 📝\nDòng thứ hai\nKẾT THÚC"), click note.editor.save rồi assert chuỗi trả về bằng input. Test long body hiển thị bằng fixture inject sẵn; không cần tạo 20.000 IME events cho kiểm tra rendering.

- **Bài 11:** Preview/title của list có thể ellipsis tối đa hai dòng theo policy; detail không được cắt mất body. Với font scale lớn, vẫn phải cuộn và click Save/Create, không bị overflow ngang. Không hardcode pixel coordinates/width cho mọi màn hình; dùng semantics và golden device config cố định để kiểm tra thị giác.

- **Bài 12:** Cần xác định “ký tự” nghĩa là **UTF-16 code unit, Unicode code point hay grapheme người dùng nhìn thấy**. Emoji flag/ZWJ và dấu kết hợp thường nhiều code unit cho một biểu tượng, nên String.length không nhất thiết là số ký tự nhìn thấy. Sau khi thống nhất contract mới test max-1/max/max+1 và kiểu cắt preview.

- **Bài 13:** T0 = Loading; T1 sau respond(emptyList) = Empty; T2 sau respond(longList(150)) = Content(150). Bật collector trước khi fake.respond do MutableSharedFlow replay=0; dùng kotlinx-coroutines-test để đồng bộ scheduler, không ngủ theo thời gian ngẫu nhiên.

- **Bài 14:** Có thể dùng lại singleton database, repository cache hoặc test seed chung. Tạo Room.inMemoryDatabaseBuilder mới ở @Before mỗi test, cancel/join collectors và workers do fixture sở hữu trước khi db.close ở @After. Ép thứ tự chỉ che lỗi, không giúp tests chạy song song/độc lập.

- **Bài 15:** Room Entity dùng composite primary key **(accountId, noteId)**; DAO SELECT/UPDATE luôn có điều kiện accountId + noteId. Fake reader/Repository cũng theo account scope. Test B không thấy body A và UI không giữ Ready(A) trong lúc B đang tải. Lọc sau ở Compose không thay thế việc bảo vệ tầng dữ liệu.

- **Bài 16:** Vì Room có 150 note, UI vẫn hiển thị Content(150) khi offline; những item pending có thể ghi “Chờ đồng bộ”. Enqueue WorkManager không phải server ACK. UI test kiểm tra nhãn và danh sách; Worker test kiểm tra outbox, retry/backoff, idempotency và trạng thái ACK thật.

- **Bài 17:** Screenshot đầu màn không chứng minh có đủ 150 note, item cuối cuộn được, click mở đúng ID, key ổn định sau chèn/xóa, body long note không bị cắt hoặc CTA hoạt động. Kết hợp fixture unit assertions, Compose semantics/action/scroll tests và screenshot trên density/fontScale/locale được cố định.

- **Bài 18:** **remember(note.id)** chỉ giữ state trong composition hiện tại; không hứa giữ draft qua Activity recreation/process death. Nếu sản phẩm yêu cầu, dùng ViewModel quản lý draft và Room autosave/checkpoint theo policy; test recreation thật và process-kill recovery, tránh đưa body cực lớn vào SavedState.

- **Bài 19:** Không crash không chứng minh 60 FPS. Cần đo frame times/jank, startup-to-content, memory/GC, scroll latency trên thiết bị/OS/profile nhất quán; dùng Macrobenchmark/JankStats/Profiler và so sánh với ngưỡng sản phẩm đã đặt. Không suy rộng “mọi thiết bị” từ một môi trường test.

- **Bài 20:** Dùng ít nhất 12 ca từ ma trận mục 16, chọn đúng tầng: factory JVM test cho count/ID/body, Compose UI test cho empty/button/scroll/render, Room integration cho roundtrip, lifecycle test cho rotation/IME và Worker test cho offline sync. Mọi test cần setup riêng và cleanup tài nguyên nó tạo; đừng gộp tất cả thành một kịch bản dài phụ thuộc thứ tự.

**Tự đánh giá lời giải:** Một bài làm tốt nêu **dữ liệu đầu vào được tạo thế nào**, **điều đang test nằm ở tầng nào**, **assertion nào phát hiện bug** và **những điều test chưa chứng minh**. Các fixture lớn chỉ có giá trị khi giúp phát hiện đúng lỗi mà dữ liệu ngắn không làm lộ.

## 20. Checklist triển khai và bảo trì fixture UI test

### Chất lượng dữ liệu mẫu

- [ ] EMPTY có chính xác **0 ghi chú** sau khi truy vấn hoàn tất, không phải placeholder khi Loading.
- [ ] LONG_LIST có **150 ID duy nhất**, đầu note-000, cuối note-149 và thứ tự xác định.
- [ ] LONG_NOTE có **120 đoạn**, marker đầu/giữa/cuối và xuống dòng/Unicode đủ để test.
- [ ] Dữ liệu không chứa PII, credential, địa chỉ/email/tài liệu thật của người dùng.
- [ ] Factory không phụ thuộc thời gian thực, network, UUID ngẫu nhiên không seed hoặc tài khoản đang đăng nhập.
- [ ] Fixture cho từ không ngắt, dấu kết hợp, emoji và RTL được tách thành ca có mục tiêu.
- [ ] Các giới hạn đếm ký tự, số note/tệp hoặc độ dài ghi chú được lấy từ contract sản phẩm, không suy từ fixture.
- [ ] Không dùng một MutableList/SharedFlow/Room singleton cho nhiều test mà thiếu isolation.

### State và ViewModel

- [ ] Loading, Empty, Content và Error là trạng thái độc lập có semantics rõ.
- [ ] Empty chỉ xuất hiện sau kết quả đọc thành công bằng 0; lỗi Room không biến thành emptyList.
- [ ] ViewModel nhận NotesReader/Repository qua constructor/DI, không tự khởi chạy HTTP hoặc seed fixture.
- [ ] Fake repository có thể kiểm soát thời điểm trả dữ liệu, test subscribe trước khi emit nếu replay=0.
- [ ] StateFlow được collect với lifecycle đúng, tránh job còn chạy sau test/đổi account.
- [ ] Session/account scope được kiểm tra ở tầng repository/DAO và navigation, không chỉ Compose.
- [ ] WorkManager pending/ACK không bị suy từ fixture giả hoặc từ một nhãn đang hiển thị.

### Compose list

- [ ] LazyColumn dùng stable **key = note.id**, không dùng index khi list thay đổi.
- [ ] TestTag có nghĩa cho notes.empty, notes.list, notes.loading, notes.create và note.row.<id>.
- [ ] Test danh sách dài có thao tác scroll tới item giữa/cuối **trước khi assertIsDisplayed**.
- [ ] Không đếm semantic nodes đang compose để suy ra toàn bộ row count.
- [ ] Có test click một item ngoài viewport rồi kiểm tra ID được mở.
- [ ] Có test chèn/xóa/sort không gắn nhầm state hoặc navigation vào item khác.
- [ ] Preview được phép ellipsis theo policy, còn detail không tự mất body.
- [ ] Không dùng offset pixel/đường dẫn cây semantics dễ vỡ khi chỉ cần tag và action.

### Ghi chú dài và editor

- [ ] Body trong fixture là nội dung thật của detail, không phải preview rút gọn.
- [ ] Có assert đoạn đầu, giữa, cuối và END_MARKER.
- [ ] Có kiểm tra **scroll tới footer** ngoài việc kiểm tra chuỗi trong semantics.
- [ ] Có test onSave trả **toàn bộ** body dài, không chỉ một substring.
- [ ] Có test Unicode/newline bằng thao tác edit nhỏ, tách khỏi bài test render body lớn.
- [ ] Có Room roundtrip test body chính xác sau khi commit.
- [ ] Có UX/dữ liệu khôi phục draft nếu sản phẩm yêu cầu sống qua Activity recreation/process death.
- [ ] Không nhét bản nháp cực lớn vào Bundle/SavedState chỉ để tránh viết cơ chế lưu bền.
- [ ] Có kịch bản font scale, màn hẹp, landscape và IME che nút.

### Kiểm thử và đo lường

- [ ] Unit test xác minh factory count, ID uniqueness và text marker trước UI test.
- [ ] Compose UI test dùng createComposeRule, các assertion/action có mục đích rõ.
- [ ] Test Room dùng database mới từng ca, đóng đúng và không xóa dữ liệu production.
- [ ] Coroutine/ViewModel test dùng test dispatcher; không dùng Thread.sleep dựa vào thời gian ngẫu nhiên.
- [ ] Collector, ViewModelStore, Worker test, fake server và DB đều có owner/cleanup rõ.
- [ ] Chạy EMPTY sau LONG_LIST hoặc ngược lại không làm đổi expected result.
- [ ] Golden test chỉ so sánh trong môi trường fonts, locale, density, theme và animation đã cố định.
- [ ] Semantic tests kiểm tra khả năng click, scroll, label, không chỉ pixel.
- [ ] Performance/jank được đo bằng benchmark hoặc profiler khi cần, không suy từ một UI test pass.
- [ ] Test kết quả A/B nhiều tài khoản ở repository/Room riêng khi sản phẩm có account switching.
- [ ] WorkManager/Room/Compose E2E được giới hạn vào hành trình cần kiểm chứng; không biến mọi fixture thành test tích hợp nặng.

## 21. Tài liệu tham khảo

Khi áp dụng các snippet, cần đối chiếu phiên bản **Kotlin, Compose BOM, AndroidX Lifecycle, Room và bộ test** của project. Các trang tài liệu chính thức dưới đây là điểm bắt đầu phù hợp:

- **Android Developers — Test your Compose layout:** https://developer.android.com/develop/ui/compose/testing
- **Android Developers — Find elements in Compose tests:** https://developer.android.com/develop/ui/compose/testing/finders
- **Android Developers — Perform actions in Compose tests:** https://developer.android.com/develop/ui/compose/testing/actions
- **Android Developers — Compose semantics:** https://developer.android.com/develop/ui/compose/accessibility/semantics
- **Android Developers — Compose lists and grids:** https://developer.android.com/develop/ui/compose/lists
- **Android Developers — State in Compose:** https://developer.android.com/develop/ui/compose/state
- **Android Developers — Testing fundamentals:** https://developer.android.com/training/testing/fundamentals
- **Android Developers — Testing Room databases:** https://developer.android.com/training/data-storage/room/testing-db
- **Android Developers — Room persistence library:** https://developer.android.com/training/data-storage/room
- **Android Developers — Test Kotlin coroutines:** https://developer.android.com/kotlin/coroutines/test
- **Android Developers — ViewModel:** https://developer.android.com/topic/libraries/architecture/viewmodel
- **Android Developers — WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers — Macrobenchmark:** https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview
- **Android Developers — Accessibility in Compose:** https://developer.android.com/develop/ui/compose/accessibility

**Phạm vi ví dụ:** Các class Kotlin được chia theo trách nhiệm để người học dễ dựng một module demo; không phải toàn bộ project Gradle sẵn chạy. Khi tích hợp, cần source sets **src/main**, **src/test**, **src/androidTest**, các dependencies JUnit4/Compose UI Test/Lifecycle/Room compiler/coroutines-test, Activity test runner và Manifest phù hợp. Những test dùng Compose phải chạy trong môi trường Android tương thích; fixture factory và logic ViewModel có thể được kiểm tra ở JVM khi cấu hình Main dispatcher thích hợp.

**Không tuyên bố đã build/benchmark:** Bài cung cấp thiết kế, dữ liệu và code mẫu để người học thực hành. Việc xác minh compile, kết quả UI thực tế trên thiết bị, kiểm thử font/IME và đánh giá hiệu năng cần được thực hiện theo workflow kiểm thử của dự án.

## 22. Ghi nhớ

**Đầu vào UI test tốt phải bộc lộ những lỗi mà dữ liệu bình thường không làm lộ.** Một fixture **EMPTY** xác minh trạng thái thực sự không có ghi chú sau khi tải; một fixture **LONG_LIST** với 150 ID duy nhất xác minh LazyColumn, scroll và navigation tới item ngoài viewport; một fixture **LONG_NOTE** với 120 đoạn và marker cuối xác minh nội dung đầy đủ, Unicode, thao tác edit/lưu và khả năng cuộn.

**Tách dữ liệu khỏi giao diện:** Factory Kotlin tạo UiNote giả có thể tái lập; fake repository điều khiển thời điểm phát dữ liệu; ViewModel chuyển sang Loading/Empty/Content/Error; Compose vẽ từ state và phát callback. Test Composable xác minh semantics/action, Room test chứng minh dữ liệu roundtrip, WorkManager test chứng minh công việc đồng bộ, còn benchmark đo hiệu năng trên thiết bị. **Không dùng một test UI pass để tuyên bố tất cả những tầng này đều đúng.**

Với ứng dụng sổ tay **Kotlin, Jetpack Compose, ViewModel, Room và WorkManager**, hãy kiểm tra cả **dữ liệu đầu, giữa và cuối**, giữ ID ổn định qua sort/chèn/xóa, không mất body khi lưu, không rò dữ liệu giữa tài khoản hoặc ca thử và không để callback bất đồng bộ sống lâu hơn fixture. Các bài test có dữ liệu xác định, state rõ và cleanup đầy đủ tạo nền tảng đáng tin cậy cho kiểm thử trên thiết bị, đo hiệu năng và phát hành ứng dụng Android qua Google Play.
