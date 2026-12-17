# Thích ứng khi chia đôi màn hình hoặc thay đổi kích thước

## Mục tiêu học tập

Trong chương **Bố cục thích ứng** của lộ trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài học này tập trung vào một hành vi có thể quan sát và kiểm thử: **khi người dùng đưa ứng dụng vào chế độ chia đôi màn hình hoặc kéo thay đổi kích thước cửa sổ, giao diện phải bố trí lại mà không mất ngữ cảnh đang làm việc**.

Sau bài học, bạn có thể:

1. Phân biệt **kích thước màn hình thiết bị**, **kích thước cửa sổ ứng dụng** và **không gian thực có sẵn cho một Composable**.
2. Giải thích vì sao không dùng cố định “điện thoại = một cột, máy tính bảng = hai cột” hoặc chỉ kiểm tra hướng dọc/ngang.
3. Chọn quy tắc một khung/hai khung cho màn hình danh sách–chi tiết và cập nhật khi cửa sổ co, giãn liên tục.
4. Viết một ví dụ Compose dùng `BoxWithConstraints`, `Row`, `Column`, `LazyColumn` và tham số trạng thái để chuyển bố cục theo kích thước khả dụng.
5. Giữ ID ghi chú đang chọn qua resize, xoay thiết bị và Activity recreation bằng `ViewModel`/`SavedStateHandle`, đồng thời phân biệt dữ liệu nháp lưu bền vững trong Room.
6. Nhận diện nhu cầu xử lý `WindowInsets`, bàn phím, thiết bị gập và vùng bản lề, cùng giới hạn của một breakpoint đơn giản.
7. Kiểm tra thủ công và tự động ở kích thước hẹp/rộng, khi mở chế độ split-screen, freeform/desktop windowing hoặc gập/mở thiết bị.

**Bối cảnh xuyên suốt:** ứng dụng học Android có chức năng **Sổ tay học tập**. Ở cửa sổ hẹp, người học nhìn thấy danh sách ghi chú; chọn một ghi chú thì chuyển sang nội dung chi tiết. Ở cửa sổ đủ rộng, danh sách và nội dung chi tiết hiển thị **đồng thời trong hai khung**. Người dùng có thể kéo vạch chia màn hình để làm cửa sổ nhỏ lại hoặc rộng ra ngay trong khi sổ tay số `42` đang được chọn.

---

## 1. Ba khái niệm kích thước cần phân biệt

### 1.1. Kích thước vật lý của màn hình không quyết định bố cục

Một máy tính bảng có màn hình lớn nhưng khi chạy ứng dụng ở **một nửa màn hình** thì cửa sổ của app có thể rất hẹp. Ngược lại, điện thoại gập khi mở rộng có thể cung cấp không gian hiển thị lớn. Trên ChromeOS hoặc desktop windowing, người dùng có thể thay đổi kích thước cửa sổ độc lập với kích thước màn hình.

Vì vậy, thiết kế theo câu hỏi:

> **“Phần giao diện này đang thực sự có bao nhiêu không gian để hiển thị?”**

khác với câu hỏi:

> “Ứng dụng đang chạy trên loại thiết bị nào?”

Ví dụ:

| Trường hợp | Màn hình thiết bị | Cửa sổ ứng dụng | Phương án UI thường hợp lý |
|---|---|---|---|
| Điện thoại cầm dọc, app toàn màn hình | Hẹp | Hẹp | Một khung |
| Điện thoại cầm ngang | Chiều ngang lớn hơn | Có thể rộng nhưng chiều cao nhỏ | Cần xét cả chiều cao; không mặc định hai khung |
| Máy tính bảng toàn màn hình | Lớn | Rộng | Hai khung nếu đủ chỗ |
| Máy tính bảng chia đôi với app khác | Lớn | Có thể hẹp | Quay về một khung |
| Laptop/ChromeOS, cửa sổ kéo nhỏ | Lớn | Thay đổi liên tục | Đổi bố cục theo cửa sổ |
| Điện thoại gập mở/đóng | Hình dạng thay đổi | Có thể đổi nhiều kích thước | Phản ứng theo vùng hiển thị hiện tại |

**Chế độ chia đôi màn hình của hệ điều hành** (hai ứng dụng cạnh nhau hoặc xếp trên/dưới) khác với **giao diện hai khung trong một ứng dụng**. Mục tiêu của bài là khiến giao diện một ứng dụng thích ứng với không gian được cấp trong cả hai tình huống.

### 1.2. Dp không phải pixel vật lý

Jetpack Compose thường diễn tả kích thước bố cục bằng **dp** (density-independent pixels). Chẳng hạn, một cửa sổ rộng `900.dp` trong logic layout không có nghĩa là nó rộng đúng 900 pixel vật lý. Android ánh xạ dp sang pixel theo mật độ của thiết bị.

Đừng tính breakpoint bằng một số pixel cứng như `widthPixels > 1000` rồi kỳ vọng hành vi giống nhau trên mọi mật độ. Quy tắc adaptive cần được thiết kế theo kích thước trong đơn vị phù hợp và lấy từ **cửa sổ/constraints hiện tại**, không từ con số cố định của thiết bị.

### 1.3. Window size class và constraints của thành phần

Android cung cấp **window size classes** để phân nhóm không gian của **cửa sổ ứng dụng**. Trong khi đó, `BoxWithConstraints` cho phép một phần Compose xem constraints do **cha** truyền xuống: phù hợp khi thành phần chỉ chiếm một phần cửa sổ, ví dụ vùng nội dung bên dưới thanh điều hướng hoặc bên cạnh panel khác.

| Cấp độ | Dùng khi nào | Ví dụ |
|---|---|---|
| **Window size class** | Quyết định cấu trúc lớn của toàn màn hình: navigation rail, list–detail, số khung | “Cửa sổ app hiện đủ rộng cho hai vùng nội dung không?” |
| **Constraints của Composable** | Quyết định bố trí cục bộ theo không gian thật được cha cấp | “Vùng Sổ tay còn rộng bao nhiêu sau khi trừ thanh điều hướng và padding?” |
| **Kích thước thiết bị vật lý** | Chỉ dùng nếu yêu cầu thật sự gắn với đặc điểm phần cứng | Không thích hợp làm tiêu chí chính để chọn một/hai khung |

Không nên dùng `Resources.getSystem().displayMetrics` hoặc chỉ `LocalConfiguration.current.orientation` để quyết định một/hai khung. Chia đôi màn hình hoặc kéo cửa sổ có thể thay đổi chiều rộng mà không đổi hướng thiết bị.

---

## 2. Window size classes: breakpoint theo cửa sổ

Các nhóm theo chiều rộng trong tài liệu Android Adaptive Apps hiện hành:

| Nhóm chiều rộng | Khoảng chiều rộng cửa sổ |
|---|---|
| Compact | `width < 600dp` |
| Medium | `600dp ≤ width < 840dp` |
| Expanded | `840dp ≤ width < 1200dp` |
| Large | `1200dp ≤ width < 1600dp` |
| Extra-large | `width ≥ 1600dp` |

Theo chiều cao:

| Nhóm chiều cao | Khoảng chiều cao cửa sổ |
|---|---|
| Compact | `height < 480dp` |
| Medium | `480dp ≤ height < 900dp` |
| Expanded | `height ≥ 900dp` |

Đây là **nhóm kích thước của cửa sổ**, không phải phân loại “điện thoại/máy tính bảng”. Một thiết bị có thể chuyển giữa các nhóm khi xoay, gập/mở, chia màn hình hoặc kéo viền cửa sổ.

Một bố cục list–detail điển hình dùng hai khung ở vùng **expanded hoặc rộng hơn**; ở compact/medium thường dùng một khung. Nhưng chiều cao cũng quan trọng: cửa sổ nằm ngang có chiều rộng đủ lớn mà chiều cao quá thấp có thể không phù hợp cho hai panel.

**Cảnh báo:** các con số trên là breakpoint **window size class** trong hướng dẫn Android. Nếu áp dụng trực tiếp `840.dp` vào **một Box con** thay vì toàn cửa sổ, đó là **quy tắc cục bộ do ứng dụng lựa chọn**, không phải phép đo window size class chuẩn của hệ thống.

### 2.1. API Android cho window size class

Với Material 3 Adaptive, ứng dụng có thể truy cập `currentWindowAdaptiveInfo()` để nhận `windowSizeClass` và những thông tin phục vụ bố cục thích ứng. Các API và dependency tùy phiên bản AndroidX Adaptive:

~~~kotlin
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfo
import androidx.compose.runtime.Composable

// Cần dependency androidx.compose.material3.adaptive:adaptive
// tương thích phiên bản Compose của dự án.
@Composable
fun AppWindowInfoExample() {
    val windowSizeClass = currentWindowAdaptiveInfo().windowSizeClass
    // Dùng windowSizeClass để chọn bố cục tổng thể,
    // không phân nhánh theo "isTablet" hay hướng máy.
}
~~~

Đoạn trên cần import API `currentWindowAdaptiveInfo` tương ứng của `androidx.compose.material3.adaptive`. Để kiểm tra breakpoint bằng API window size class, dùng các phương thức so sánh kích thước/breakpoint được tài liệu phiên bản thư viện đang sử dụng cung cấp.

Bài thực hành bên dưới dùng `BoxWithConstraints` để không bắt buộc cài thư viện Adaptive riêng và để kiểm tra trực tiếp kích thước của **vùng nội dung sổ tay**. Trong ứng dụng lớn, có thể kết hợp window size class ở cấp màn hình với constraints cục bộ.

Tài liệu: [Use window size classes](https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes).

---

## 3. Hợp đồng hành vi của màn hình Sổ tay

Trước khi code, hãy chốt thiết kế ở từng kích thước. Giả sử đã có danh sách:

- Ghi chú `42`: `“Ôn Jetpack Compose”`.
- Ghi chú `43`: `“Room và dữ liệu offline”`.
- Ghi chú `44`: `“WorkManager và đồng bộ”`.

Người học đang chọn ghi chú `42`.

### 3.1. Cửa sổ hẹp: một khung

Ở cửa sổ hẹp, không nên cố nén danh sách và chi tiết vào hai cột khiến mỗi bên chỉ có vài ký tự. Cách dùng:

1. Ban đầu hiện **danh sách**.
2. Người dùng nhấn ghi chú `42` → hiện **chi tiết `42`** thay danh sách.
3. Bấm Back → trở về danh sách.
4. Nếu cửa sổ hẹp lại **trong khi ghi chú đang được chọn**, ưu tiên giữ chi tiết đang xem (để không làm gián đoạn việc đọc).

~~~text
CỬA SỔ HẸP
+---------------------------+
| Sổ tay                    |
|---------------------------|
| Ôn Jetpack Compose        |
| Room và dữ liệu offline   |
| WorkManager và đồng bộ    |
+---------------------------+

Chọn ghi chú 42
           |
           v
+---------------------------+
| [Về danh sách]            |
| Ôn Jetpack Compose        |
| Nội dung ghi chú...       |
| [Chỉnh sửa]               |
+---------------------------+
~~~

### 3.2. Cửa sổ rộng: hai khung cùng lúc

Khi đủ chiều rộng và chiều cao, cho người học xem danh sách và chi tiết cạnh nhau:

~~~text
CỬA SỔ RỘNG
+--------------------------+--------------------------------+
| Sổ tay                   | Ôn Jetpack Compose             |
|--------------------------|--------------------------------|
| [Ôn Jetpack Compose]     | Nội dung ghi chú...            |
| Room và dữ liệu offline  |                                |
| WorkManager và đồng bộ   | [Chỉnh sửa]                    |
+--------------------------+--------------------------------+
~~~

Chọn `43` trong danh sách sẽ cập nhật khung chi tiết sang `43`, **không cần mở thêm Activity hoặc reset toàn bộ màn hình**.

### 3.3. Hành vi chuyển đổi khi người dùng kéo cửa sổ

| Trước | Tác động | Sau | Trạng thái phải giữ |
|---|---|---|---|
| Rộng, hai khung, đang chọn 42 | Kéo cửa sổ hẹp | Một khung chi tiết 42 | `selectedNoteId = 42` |
| Hẹp, đang xem chi tiết 42 | Kéo rộng | Hai khung, 42 vẫn được chọn | `selectedNoteId = 42` |
| Hẹp, đang ở danh sách | Kéo rộng | Hai khung; chi tiết trống có lời nhắc | Không tự chọn ghi chú nếu chưa có ý định |
| Rộng, đang xem 43 | Xoay hoặc chia màn hình | Bố cục phù hợp mới, không đổi ghi chú đang chọn | `selectedNoteId = 43` |
| Hẹp, chi tiết 42 | Bấm Back | Danh sách | Xóa lựa chọn theo thao tác Back |
| Rộng, chi tiết 42 | Bấm Back | Hệ thống/app xử lý Back ở cấp route | Không tự xem Back là ẩn một khung |

**Điểm mấu chốt:** việc chuyển bố cục **không phải một hành động chọn ghi chú**. Nếu mã `onResize` tùy tiện đặt `selectedNoteId = null`, người dùng sẽ mất ngữ cảnh.

---

## 4. Tách dữ liệu, trạng thái chọn và bố cục

Một màn hình adaptive nên có **một nguồn dữ liệu** và **một trạng thái chọn**, còn layout chỉ quyết định cách thể hiện.

~~~mermaid
flowchart TD
    DB[(Room / Repository)] --> VM[ViewModel]
    VM --> A[Danh sách NoteSummaryUi]
    VM --> B[selectedNoteId]
    Size[Kích thước khả dụng] --> Layout[AdaptiveNotebookContent]
    A --> Layout
    B --> Layout
    Layout -->|Cửa sổ hẹp| One[Một khung: danh sách hoặc chi tiết]
    Layout -->|Cửa sổ rộng| Two[Hai khung: danh sách + chi tiết]
    One -->|Người dùng chọn| VM
    Two -->|Người dùng chọn| VM
~~~

Nếu dữ liệu từ Room được theo dõi bằng Flow, ViewModel có thể phát danh sách `NoteSummaryUi` bằng `StateFlow`. UI thu thập bằng `collectAsStateWithLifecycle()` ở tầng màn hình và truyền dữ liệu xuống Composable con.

Không nên bắt một Composable tự truy vấn Room lại mỗi khi cửa sổ từ hẹp thành rộng. **Thay đổi kích thước chỉ đổi cách hiển thị**, không phải lý do để thay đổi nội dung hoặc ghi dữ liệu.

### 4.1. Model hiển thị

~~~kotlin
data class NoteSummaryUi(
    val id: Long,
    val title: String,
    val preview: String
)
~~~

Dữ liệu thử:

~~~kotlin
val sampleNotes = listOf(
    NoteSummaryUi(
        id = 42L,
        title = "Ôn Jetpack Compose",
        preview = "Cấu trúc Row, Column, LazyColumn..."
    ),
    NoteSummaryUi(
        id = 43L,
        title = "Room và dữ liệu offline",
        preview = "Ghi chú lưu trên thiết bị trước khi đồng bộ."
    ),
    NoteSummaryUi(
        id = 44L,
        title = "WorkManager và đồng bộ",
        preview = "Công việc nền chạy khi đủ điều kiện mạng."
    )
)
~~~

`id` phải ổn định và duy nhất. Nếu nguồn dữ liệu thay đổi thứ tự, key của list vẫn dựa vào `id` thay vì vị trí.

### 4.2. ViewModel giữ ghi chú đang chọn

Với lựa chọn `selectedNoteId` nhỏ gọn, `SavedStateHandle` có thể giúp giữ thông tin để khôi phục UI khi hệ thống tạo lại tiến trình theo cơ chế saved state thích hợp. ViewModel vẫn giữ state qua configuration change trong cùng phạm vi owner:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class NotebookSelectionViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    val selectedNoteId: StateFlow<Long?> =
        savedStateHandle.getStateFlow<Long?>(
            key = "selectedNoteId",
            initialValue = null
        )

    fun selectNote(noteId: Long) {
        savedStateHandle["selectedNoteId"] = noteId
    }

    fun showList() {
        savedStateHandle["selectedNoteId"] = null
    }
}
~~~

Lớp này **chỉ quản lý lựa chọn điều hướng**, không giữ toàn bộ nội dung bản nháp lớn. Dữ liệu ghi chú thật nên nằm trong Room/repository; một trình soạn thảo dùng ViewModel riêng hoặc state được hoist phù hợp, có cơ chế lưu rõ ràng.

**Phạm vi ViewModel quan trọng:** đặt nó ở màn hình/graph điều hướng phù hợp. Nếu rời hẳn graph và ViewModel bị hủy, đừng kỳ vọng selection tồn tại mãi. `SavedStateHandle` không thay thế Room và không bảo đảm lưu sau mọi dạng `force-stop`, xóa task hoặc người dùng xóa dữ liệu app.

---

## 5. Mẫu Compose: một khung khi hẹp, hai khung khi rộng

Ví dụ sau có ba lớp trách nhiệm:

1. **Route:** đọc state từ ViewModel và xác định không gian của vùng sổ tay.
2. **Adaptive content:** chọn một/hai khung nhưng **không sở hữu** trạng thái đang chọn.
3. **Pane:** vẽ danh sách và chi tiết, nhận callback.

Các đoạn mã minh họa dùng Compose Foundation, Material 3, `lifecycle-runtime-compose` và ViewModel. Cần các dependency AndroidX tương thích với dự án; không phải toàn bộ cấu hình Gradle được trình bày ở đây.

### 5.1. Route phản ứng theo constraints

~~~kotlin
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotebookRoute(
    notes: List<NoteSummaryUi>,
    selectionViewModel: NotebookSelectionViewModel,
    onEditNote: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    val selectedNoteId by
        selectionViewModel.selectedNoteId.collectAsStateWithLifecycle()

    BoxWithConstraints(
        modifier = modifier.fillMaxSize()
    ) {
        // Quy tắc minh họa của khu vực sổ tay:
        // đủ rộng và không quá thấp mới bật 2 khung.
        val showTwoPanes =
            maxWidth >= 840.dp && maxHeight >= 480.dp

        AdaptiveNotebookContent(
            notes = notes,
            selectedNoteId = selectedNoteId,
            showTwoPanes = showTwoPanes,
            onSelectNote = selectionViewModel::selectNote,
            onBackToList = selectionViewModel::showList,
            onEditNote = onEditNote,
            modifier = Modifier.fillMaxSize()
        )
    }
}
~~~

**Tại sao dùng `BoxWithConstraints`?** `maxWidth` và `maxHeight` là constraints của **khu vực sổ tay** đang được cha bố trí. Nếu cửa sổ đổi kích thước hoặc một thanh điều hướng chiếm thêm chỗ, giá trị có thể thay đổi và Compose sẽ chọn nhánh phù hợp.

**Giới hạn quan trọng:**

- Ngưỡng `840.dp` và `480.dp` là **quyết định minh họa của tính năng**, lấy cảm hứng từ các breakpoint window size class; không phải một API của hệ thống bắt mọi app dùng chính xác các số đó.
- `BoxWithConstraints` cần constraints hữu hạn và có ý nghĩa. Trong ví dụ, route được đặt vào khu vực nội dung có kích thước xác định; tránh đặt nó bên trong container cuộn không giới hạn theo trục đang dùng để tính chiều rộng/chiều cao.
- Nếu vùng sổ tay nằm cạnh sidebar hoặc chịu padding khác, `maxWidth` có thể nhỏ hơn chiều rộng cửa sổ. Điều này **có chủ ý**: ta đang kiểm tra mức rộng thật của nội dung.
- Với layout phức tạp, kích thước do IME/bàn phím làm thay đổi và vùng bản lề thiết bị gập có thể cần chính sách khác.

### 5.2. Chọn bố cục nhưng không reset selection

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.VerticalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun AdaptiveNotebookContent(
    notes: List<NoteSummaryUi>,
    selectedNoteId: Long?,
    showTwoPanes: Boolean,
    onSelectNote: (Long) -> Unit,
    onBackToList: () -> Unit,
    onEditNote: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    val selectedNote = notes.firstOrNull {
        it.id == selectedNoteId
    }

    BackHandler(
        enabled = !showTwoPanes && selectedNote != null,
        onBack = onBackToList
    )

    if (showTwoPanes) {
        Row(modifier = modifier.fillMaxSize()) {
            NotebookListPane(
                notes = notes,
                selectedNoteId = selectedNoteId,
                onSelectNote = onSelectNote,
                modifier = Modifier
                    .weight(0.38f)
                    .fillMaxHeight()
            )

            VerticalDivider(
                modifier = Modifier.fillMaxHeight()
            )

            NotebookDetailPane(
                note = selectedNote,
                onEditNote = onEditNote,
                onBackToList = null,
                modifier = Modifier
                    .weight(0.62f)
                    .fillMaxHeight()
            )
        }
    } else if (selectedNote != null) {
        NotebookDetailPane(
            note = selectedNote,
            onEditNote = onEditNote,
            onBackToList = onBackToList,
            modifier = modifier.fillMaxSize()
        )
    } else {
        NotebookListPane(
            notes = notes,
            selectedNoteId = selectedNoteId,
            onSelectNote = onSelectNote,
            modifier = modifier.fillMaxSize()
        )
    }
}
~~~

**Chi tiết kỹ thuật:**

- `selectedNoteId` chỉ được **đọc**, không thay đổi bên trong `AdaptiveNotebookContent`. Quyết định hiện một/hai khung là logic render thuần từ `showTwoPanes`.
- Khi hai khung: `Row` phân chia không gian với hai `Modifier.weight`; `VerticalDivider` tạo ranh giới thị giác.
- Khi một khung và có ghi chú hợp lệ được chọn: hiện detail, Back quay về danh sách bằng callback.
- Khi một khung mà chưa chọn gì: hiện list.
- Khi ID ghi chú đang chọn bị xóa khỏi dữ liệu, `selectedNote` sẽ là `null`; UI chuyển về danh sách ở cửa sổ hẹp hoặc hiện placeholder ở cửa sổ rộng. Ở sản phẩm thật có thể hiển thị thông báo “Ghi chú không còn tồn tại”.
- `BackHandler` chỉ được bật khi **đang ở detail của bố cục một khung**; ở hai khung, hệ thống điều hướng Back cấp màn hình vẫn được phép xử lý.

**Lưu ý về import `weight`:** `Modifier.weight(...)` trong ví dụ là extension được cung cấp trong `RowScope`; nó dùng trực tiếp bên trong content lambda của `Row`. Không cần một import top-level `androidx.compose.foundation.layout.weight` nếu IDE không cung cấp symbol import đó. Chỉ import các hàm bố cục công khai tương ứng khác.

### 5.3. Pane danh sách

~~~kotlin
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
fun NotebookListPane(
    notes: List<NoteSummaryUi>,
    selectedNoteId: Long?,
    onSelectNote: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.testTag("list-pane")
    ) {
        Text(
            text = "Sổ tay",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.padding(16.dp)
        )

        if (notes.isEmpty()) {
            Text(
                "Chưa có ghi chú",
                modifier = Modifier.padding(16.dp)
            )
        } else {
            LazyColumn(modifier = Modifier.fillMaxSize()) {
                items(
                    items = notes,
                    key = { it.id }
                ) { note ->
                    val isSelected = note.id == selectedNoteId

                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("note-row-${note.id}")
                            .background(
                                if (isSelected) {
                                    MaterialTheme.colorScheme
                                        .secondaryContainer
                                } else {
                                    MaterialTheme.colorScheme.surface
                                }
                            )
                            .clickable(
                                onClickLabel = "Xem ghi chú ${note.title}"
                            ) {
                                onSelectNote(note.id)
                            }
                            .padding(16.dp),
                        verticalArrangement =
                            Arrangement.spacedBy(4.dp)
                    ) {
                        Text(
                            text = note.title,
                            style = MaterialTheme.typography.titleMedium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )

                        Text(
                            text = note.preview,
                            style = MaterialTheme.typography.bodyMedium,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }

                    HorizontalDivider()
                }
            }
        }
    }
}
~~~

`LazyColumn` dùng khóa ổn định `note.id`. Khi danh sách Room phát cập nhật, không dùng vị trí phần tử làm danh tính vì ghi chú có thể được ghim, sắp xếp hoặc lọc lại. Màu nền nhấn mạnh hàng đang chọn ở bố cục hai khung; trong sản phẩm thực cần kiểm tra độ tương phản, semantics “được chọn” và khả năng truy cập khi dùng TalkBack.

### 5.4. Pane chi tiết

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun NotebookDetailPane(
    note: NoteSummaryUi?,
    onEditNote: (Long) -> Unit,
    onBackToList: (() -> Unit)?,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .testTag("detail-pane")
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (onBackToList != null) {
            TextButton(
                onClick = onBackToList,
                modifier = Modifier.testTag("back-to-list")
            ) {
                Text("Về danh sách")
            }
        }

        if (note == null) {
            Text("Chọn một ghi chú từ danh sách")
        } else {
            Text(
                text = note.title,
                style = MaterialTheme.typography.headlineSmall
            )

            Text(
                text = note.preview,
                style = MaterialTheme.typography.bodyLarge
            )

            Button(
                onClick = { onEditNote(note.id) },
                modifier = Modifier.testTag("edit-note")
            ) {
                Text("Chỉnh sửa")
            }
        }
    }
}
~~~

Ví dụ dùng `preview` thay vì toàn bộ body để tập trung vào chuyển bố cục. Màn hình thật có thể quan sát nội dung chi tiết bằng một ViewModel gắn với `note.id`, tải từ repository/Room và đặt editor vào pane tương ứng.

**Không giữ text bản nháp chỉ trong một Composable của pane chi tiết** nếu việc chuyển một/hai khung làm composable bị loại khỏi composition. Khi đó `remember` cục bộ có thể mất. Đặt state soạn thảo ở ViewModel phù hợp và lưu nội dung cần tồn tại sau khi đóng ứng dụng vào Room.

---

## 6. Thứ tự thực thi khi kéo thay đổi kích thước

Giả sử người học đang chọn `42` ở cửa sổ rộng:

~~~mermaid
flowchart TD
    A[Window rộng: maxWidth >= ngưỡng] --> B[2 pane, detail 42]
    B --> C[Người dùng kéo vạch chia, cửa sổ hẹp]
    C --> D[BoxWithConstraints nhận constraints mới]
    D --> E[showTwoPanes = false]
    E --> F[1 pane detail 42]
    F --> G[Người dùng kéo cửa sổ rộng trở lại]
    G --> H[showTwoPanes = true]
    H --> I[2 pane, hàng 42 vẫn được chọn]
~~~

Điều **không xảy ra** trong logic đúng:

- Không gọi `selectionViewModel.showList()` chỉ vì chiều rộng đổi.
- Không tự thay `selectedNoteId` thành ghi chú đầu tiên.
- Không tạo lại Room database theo kích thước cửa sổ.
- Không bắt đầu đồng bộ WorkManager mỗi khi layout chuyển nhánh.
- Không ép Activity ở một orientation cố định để tránh phải xử lý resize.

### 6.1. Activity có thể được tạo lại

Thay đổi kích thước cửa sổ, xoay thiết bị hoặc chuyển chế độ multi-window có thể kích hoạt **configuration change**. Tùy cấu hình và hành vi Android, Activity có thể được hệ thống hủy/tạo lại hoặc app tự nhận `onConfigurationChanged()` nếu đã chọn tự xử lý.

Trong thiết kế thông thường với Compose:

1. Để hệ thống xử lý configuration change và dựng lại UI.
2. ViewModel được giữ qua Activity recreation do cấu hình thay đổi, nếu scope đúng.
3. `SavedStateHandle` hỗ trợ khôi phục state nhỏ trong những tình huống hệ thống tái tạo phù hợp.
4. Room giữ dữ liệu thực sự phải tồn tại sau khi đóng/mở lại app.

**Không dùng `android:configChanges` chỉ để “ngăn mất state”.** Khi tự nhận quản lý configuration change, app có thêm trách nhiệm cập nhật tài nguyên và UI đúng theo cấu hình mới. Sửa quản lý state và layout thích ứng thường là hướng an toàn hơn.

### 6.2. Chia màn hình không đồng nghĩa mất focus hoặc kết thúc phiên

Trong multi-window, nhiều ứng dụng cùng hiển thị. Trạng thái `RESUMED`, focus và việc ứng dụng có bị che khuất không phụ thuộc phiên bản Android và cách hệ thống quản lý nhiều cửa sổ. Đặc biệt Android 10+ hỗ trợ multi-resume trên các cấu hình phù hợp.

Đừng tự động hủy mọi dữ liệu UI khi `onPause()` chỉ vì người dùng chuyển focus sang app kế bên. Nếu ứng dụng có media playback hay tài nguyên cảm biến, dùng quy tắc vòng đời thích hợp cho từng tài nguyên. Bài này tập trung **bố cục và giữ lựa chọn**; tác vụ nền/sync thuộc tầng khác.

---

## 7. Kết hợp Scaffold, system bars và bàn phím

### 7.1. Không vẽ nội dung dưới thanh hệ thống

`Scaffold` thường truyền `innerPadding` cho vùng nội dung. Đặt route vào vùng đó để adaptive layout đo đúng phần hiển thị thực tế:

~~~kotlin
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun NotebookScaffold(
    notes: List<NoteSummaryUi>,
    selectionViewModel: NotebookSelectionViewModel,
    onEditNote: (Long) -> Unit
) {
    Scaffold { innerPadding ->
        NotebookRoute(
            notes = notes,
            selectionViewModel = selectionViewModel,
            onEditNote = onEditNote,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
        )
    }
}
~~~

Khi thay đổi kích thước, `BoxWithConstraints` của route nhận constraints sau khi áp dụng `innerPadding`. Trong ứng dụng có navigation rail, thanh công cụ hoặc nhiều lớp `Scaffold`, cần quản lý insets có chủ đích để không trừ hai lần.

**Quy tắc thực hành:** không hardcode khoảng trống phía trên/dưới bằng một số dp chỉ phù hợp với một thiết bị; dùng hệ thống `WindowInsets` và padding theo container thực tế.

### 7.2. Bàn phím làm thay đổi không gian hữu ích

Ở chế độ chia đôi màn hình, cửa sổ ứng dụng có thể vừa hẹp vừa thấp. Khi bàn phím hiện lên, vùng dành cho ô nhập còn nhỏ hơn. Những điều cần kiểm tra:

- TextField đang focus có được nhìn thấy hay bị che bởi bàn phím?
- Người học có thể cuộn tới nút Lưu?
- Bố cục có liên tục nhảy giữa một/hai khung khi chiều cao thay đổi, làm khó nhập liệu không?
- Có phần nội dung quan trọng bị cắt vì đặt `height` cố định hay không?

Có thể dùng `Modifier.imePadding()` ở container thích hợp khi cấu hình edge-to-edge/IME của ứng dụng yêu cầu. Không thêm `imePadding` và các inset padding khác một cách máy móc vào nhiều tầng, dẫn đến khoảng trống bị tính nhiều lần.

Trong ví dụ `showTwoPanes = maxWidth >= 840.dp && maxHeight >= 480.dp`, nếu bàn phím làm vùng nội dung quá thấp, UI có thể chuyển về một khung. Đó là **lựa chọn thiết kế để kiểm tra**, không phải hành vi bắt buộc của Compose. Với trình soạn thảo thực, đôi khi nên giữ cấu trúc và chỉ điều chỉnh kích thước/scroll để tránh đổi khung giữa lúc nhập. Cần quyết định dựa trên trải nghiệm và test thực tế.

### 7.3. Text dài và cỡ chữ lớn

Một cửa sổ có chiều rộng 900 dp không có nghĩa phần nội dung luôn “rộng rãi” với:

- Font scale lớn.
- Tiếng Việt có nội dung dài, hoặc bản địa hóa sang ngôn ngữ có từ dài.
- Một panel điều hướng chiếm thêm khoảng rộng.
- Bộ lọc, nút, chip được thêm trong tương lai.

Trong `NotebookListPane`, `maxLines` và `TextOverflow.Ellipsis` bảo vệ hàng danh sách; nội dung đầy đủ phải có chỗ xem ở pane chi tiết hoặc editor. Luôn kiểm tra màn hình ở cỡ chữ hệ thống lớn và chế độ TalkBack, không chỉ ảnh chụp mặc định.

---

## 8. Thiết bị gập: kích thước chưa phải toàn bộ bài toán

Trên foldable, một cửa sổ có thể đi qua **bản lề/vùng gập**. Một layout tính toán thuần `maxWidth` có thể đặt nội dung quan trọng ngay đúng vùng không thuận tiện hoặc bị che nếu thiết bị có bản lề cản trở.

Khi ứng dụng hỗ trợ foldables:

1. Dùng WindowManager hoặc thông tin adaptive của Jetpack để biết đặc tính vùng gập/hinge và hậu cảnh thiết bị khi phù hợp.
2. Nếu có vùng bản lề ngăn cách vật lý, tránh đặt TextField, nút chính hoặc đoạn văn bản phải đọc liên tục băng qua vùng đó.
3. Tận dụng bố cục hai khung để đặt danh sách một bên, chi tiết một bên khi tư thế và không gian phù hợp.
4. Kiểm tra lúc gập/mở trong khi đang chọn ghi chú hoặc nhập bản nháp; ID, nội dung nhập và vị trí cuộn cần được giữ theo hợp đồng.

Tài liệu Android hiện có thư viện **Material 3 Adaptive** với các thành phần như `ListDetailPaneScaffold` và navigator dành cho bố cục list–detail. Với ứng dụng sản phẩm, chúng có thể giảm nhiều công việc tự xử lý vùng gập, thay đổi kích thước và chuyển pane. API có thể cần dependency và `@OptIn` tùy phiên bản; trước khi dùng, kiểm tra tài liệu thư viện và cấu hình hiện tại.

**Mẫu tự viết trong bài này** phù hợp để học nguyên tắc dữ liệu–state–layout và minh họa resize. Nó **không tự động** xử lý mọi tư thế foldable, bản lề và chiến lược điều hướng phức tạp như một adaptive scaffold chuyên dụng.

---

## 9. Kiểm thử được phần nào bằng Compose UI Test?

Nên tách **logic chọn một/hai khung** khỏi phép đo kích thước để test không cần kéo cửa sổ bằng robot. `AdaptiveNotebookContent` đã nhận `showTwoPanes` rõ ràng, nên ta kiểm tra hai nhánh với dữ liệu và selection giống nhau.

Các ví dụ sau là test minh họa trong `androidTest`; dự án cần dependency Compose Test, runner và namespace thích hợp. Test này kiểm tra **render và callback**, không chứng minh `BoxWithConstraints` phân loại đúng cửa sổ thật; phần đó cần kiểm thử tích hợp và thủ công.

### 9.1. Test cửa sổ hẹp: list → detail → Back

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test

class AdaptiveNotebookContentTest {
    @get:Rule
    val rule = createComposeRule()

    private val notes = listOf(
        NoteSummaryUi(42L, "Ôn Compose", "Bố cục thích ứng"),
        NoteSummaryUi(43L, "Ôn Room", "Dữ liệu ngoại tuyến")
    )

    @Test
    fun narrowMode_opensDetailAndReturnsToList() {
        rule.setContent {
            var selected by remember {
                mutableStateOf<Long?>(null)
            }

            MaterialTheme {
                AdaptiveNotebookContent(
                    notes = notes,
                    selectedNoteId = selected,
                    showTwoPanes = false,
                    onSelectNote = { selected = it },
                    onBackToList = { selected = null },
                    onEditNote = {}
                )
            }
        }

        rule.onNodeWithTag("list-pane").assertExists()
        rule.onNodeWithTag("detail-pane").assertDoesNotExist()

        rule.onNodeWithTag("note-row-42").performClick()

        rule.onNodeWithTag("detail-pane").assertExists()
        rule.onNodeWithTag("list-pane").assertDoesNotExist()

        rule.onNodeWithTag("back-to-list").performClick()

        rule.onNodeWithTag("list-pane").assertExists()
        rule.onNodeWithTag("detail-pane").assertDoesNotExist()
    }
}
~~~

Test khẳng định **một khung** thực sự thay thế danh sách bằng chi tiết và có đường quay lại. Không cần giả lập độ rộng vật lý trong bài test logic này.

### 9.2. Test cửa sổ rộng: hai khung cùng tồn tại

Đặt method sau trong **cùng lớp** `AdaptiveNotebookContentTest`:

~~~kotlin
@Test
fun wideMode_keepsListAndDetailVisible() {
    rule.setContent {
        MaterialTheme {
            AdaptiveNotebookContent(
                notes = notes,
                selectedNoteId = 42L,
                showTwoPanes = true,
                onSelectNote = {},
                onBackToList = {},
                onEditNote = {}
            )
        }
    }

    rule.onNodeWithTag("list-pane").assertExists()
    rule.onNodeWithTag("detail-pane").assertExists()
    rule.onNodeWithTag("note-row-42").assertExists()
}
~~~

Test này xác nhận hai pane cùng tồn tại về mặt semantics. Nó chưa chứng minh pane **không chồng lấn**, cỡ chữ không bị cắt hoặc bản lề thiết bị gập được xử lý. Các yêu cầu hình học cần chụp screenshot, kiểm tra bounds hoặc test trực tiếp trên thiết bị.

### 9.3. Test resize khi đã chọn ghi chú

Có thể đưa cờ `showTwoPanes` vào `mutableStateOf` trong một test để mô phỏng quyết định layout thay đổi, trong khi giữ nguyên `selectedNoteId`.

Ví dụ diễn biến mong đợi:

~~~text
selectedNoteId = 42
showTwoPanes = true   -> list + detail 42

showTwoPanes = false  -> chỉ detail 42
                       (không gọi showList)

showTwoPanes = true   -> list + detail 42
~~~

**Đừng test bằng cách xóa rồi chọn lại ID** sau resize, vì cách đó che đi lỗi mất trạng thái. Test phải xác nhận cùng ID được giữ qua cả ba hình thức hiển thị.

### 9.4. Preview để kiểm tra bố cục

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(
    name = "Một khung",
    widthDp = 380,
    heightDp = 700,
    showBackground = true
)
@Composable
private fun NarrowNotebookPreview() {
    MaterialTheme {
        AdaptiveNotebookContent(
            notes = sampleNotes,
            selectedNoteId = 42L,
            showTwoPanes = false,
            onSelectNote = {},
            onBackToList = {},
            onEditNote = {}
        )
    }
}

@Preview(
    name = "Hai khung",
    widthDp = 1000,
    heightDp = 700,
    showBackground = true
)
@Composable
private fun WideNotebookPreview() {
    MaterialTheme {
        AdaptiveNotebookContent(
            notes = sampleNotes,
            selectedNoteId = 42L,
            showTwoPanes = true,
            onSelectNote = {},
            onBackToList = {},
            onEditNote = {}
        )
    }
}
~~~

`@Preview` giúp quan sát nhanh nhưng không giả lập toàn bộ lifecycle, kích thước vách chia, IME hoặc WindowManager folding features. Trong sản phẩm thật, cần test trực tiếp trên các window mode.

---

## 10. Kiểm tra thực tế khi chia đôi màn hình hoặc resize

### 10.1. Chuẩn bị môi trường

Trước khi thử, ghi nhận:

- Phiên bản Android và `targetSdk`/version app.
- Thiết bị/emulator: điện thoại, tablet, thiết bị gập hoặc ChromeOS.
- Màn hình đang dùng, ghi chú đang chọn, hướng thiết bị, trạng thái kết nối mạng.
- Cỡ chữ và display size hiện tại.
- Dữ liệu ghi chú thử: `42`, `43`, `44`; tránh dùng dữ liệu cá nhân.

Để vào split-screen trên thiết bị hỗ trợ, người dùng thường dùng màn hình ứng dụng gần đây (Recents), chọn hành động chia đôi màn hình và mở ứng dụng thứ hai. Cách thao tác cụ thể có thể khác theo phiên bản Android và nhà sản xuất. Trên desktop windowing, kéo cạnh cửa sổ để thay đổi kích thước.

### 10.2. Ca AT-01 — Từ toàn màn hình sang split-screen

1. Mở Sổ tay ở cửa sổ đủ rộng, chọn ghi chú `42`.
2. Đưa app vào split-screen với một ứng dụng khác.
3. Kéo vách chia để phần dành cho app Sổ tay hẹp dần.
4. **Mong đợi:** khi không đủ chỗ cho hai pane, UI trở thành **một pane chi tiết `42`**; không reset về danh sách hoặc ghi chú `43`.
5. Kéo vách chia để app rộng ra.
6. **Mong đợi:** hai pane xuất hiện, hàng `42` vẫn được chọn và detail vẫn hiển thị `42`.

**Dấu hiệu lỗi:** chuyển sang pane list khi đang đọc detail, mất lựa chọn, nhảy giữa hai bố cục liên tục tại một ngưỡng, hoặc app crash do resource bị tạo lại.

### 10.3. Ca AT-02 — Không có ghi chú được chọn

1. Mở danh sách chưa chọn ghi chú nào.
2. Kéo cửa sổ từ hẹp sang rộng.
3. **Mong đợi:** list hiển thị bên trái, detail hiển thị lời nhắc `Chọn một ghi chú từ danh sách`.
4. Kéo về hẹp.
5. **Mong đợi:** chỉ list; app không tự chọn ghi chú đầu tiên.

### 10.4. Ca AT-03 — Kiểm tra sát các breakpoint

Với quy tắc **cục bộ** trong ví dụ (chiều cao khả dụng từ `480.dp` trở lên):

| Rộng khả dụng | Cao khả dụng | Bố cục mong đợi |
|---:|---:|---|
| 380 dp | 700 dp | Một khung |
| 599 dp | 700 dp | Một khung |
| 600 dp | 700 dp | Một khung (theo ngưỡng ví dụ 840 dp) |
| 839 dp | 700 dp | Một khung |
| 840 dp | 700 dp | Hai khung |
| 1000 dp | 700 dp | Hai khung |
| 1000 dp | 479 dp | Một khung |
| 1000 dp | 480 dp | Hai khung |

**Đây là giá trị kiểm thử đã kiểm soát**, không khẳng định mọi thiết bị thật đều cấp đúng mức dp đó cho phần sổ tay. Dùng test cho logic với kích thước giả lập, rồi kiểm tra tương đương trên cửa sổ thật để xem insets, thanh công cụ và mật độ ảnh hưởng ra sao.

### 10.5. Ca AT-04 — Xoay và Activity recreation

1. Chọn ghi chú `43`.
2. Xoay dọc → ngang.
3. Xác minh note `43` vẫn được chọn sau khi bố cục thay đổi.
4. Xoay ngược, xác minh lựa chọn không mất.
5. Nếu giao diện có editor, nhập một đoạn chưa lưu, xoay và kiểm tra state nhập theo hợp đồng của editor.

Khi Activity bị tạo lại, ViewModel trong cùng scope cần giữ selection. Nếu app tái tạo task sau system-initiated process death và hệ thống có saved state phù hợp, `SavedStateHandle` có thể khôi phục ID nhỏ; **bản nháp dài** vẫn cần lưu Room để bền vững.

### 10.6. Ca AT-05 — Bàn phím, cuộn và chế độ thấp

1. Chọn `42`, mở editor và focus TextField để bàn phím xuất hiện.
2. Thu hẹp chiều cao cửa sổ.
3. Thử cuộn tới cuối ghi chú và nút Lưu.
4. **Mong đợi:** vùng đang nhập vẫn truy cập được; người dùng không mất nội dung do chuyển pane; phím Back và thao tác thoát editor không làm mất bản nháp.

Nếu layout liên tục chuyển từ một sang hai khung theo trạng thái bàn phím gây gián đoạn nhập, xem lại quy tắc `maxHeight` và cách áp dụng IME insets; có thể cần chính sách UX riêng cho editor.

### 10.7. Ca AT-06 — Mở rộng trên foldable

1. Mở ghi chú `42` trên màn hình ngoài của thiết bị gập (nếu có).
2. Mở thiết bị để dùng màn hình trong.
3. Kiểm tra layout thích ứng theo vùng hiển thị mới.
4. Nếu có bản lề cản trở, xác minh không đặt nút Lưu hoặc vùng text nhập xuyên qua vị trí bất tiện.
5. Gập lại; nội dung đang xem/đang nhập theo hợp đồng phải được giữ.

### 10.8. Ca AT-07 — Hai app cùng hoạt động, chuyển focus

1. Đưa Sổ tay vào split-screen với ứng dụng khác.
2. Chuyển focus qua lại, cuộn danh sách/chi tiết trong app học.
3. Kiểm tra không reset selection chỉ vì `onPause()` hoặc mất focus.
4. Nếu người dùng chỉnh sửa ghi chú trong app, dữ liệu vẫn được lưu theo chính sách Room đã thiết kế.

### 10.9. Ca AT-08 — Ngoại tuyến và đồng bộ

1. Tắt mạng, mở Sổ tay và chọn `42`.
2. Thay đổi kích thước cửa sổ nhiều lần.
3. Mở lại ghi chú và xác minh dữ liệu local từ Room.
4. Bật mạng sau đó; WorkManager đồng bộ theo điều kiện được thiết kế, **không** vì resize mà phát tác vụ lặp.

Điều kiện offline là đặc tính của tầng dữ liệu; thiết kế bố cục không được làm nó phụ thuộc vào mạng.

---

## 11. Manifest và thay đổi trên các phiên bản Android

Android hỗ trợ multi-window từ Android 7.0 (API 24), với hành vi cụ thể phụ thuộc bản Android, loại thiết bị và chế độ cửa sổ. `android:resizeableActivity` có thể nằm ở khai báo `<activity>` hoặc `<application>` để thể hiện khả năng resize ở các phiên bản hỗ trợ.

Ví dụ khai báo cho Activity mẫu:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true"
    android:resizeableActivity="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

**Lưu ý:**

- `android:exported="true"` ở ví dụ trên là vì Activity có **launcher intent-filter**, không phải do tính năng resize.
- `android:resizeableActivity="true"` là một cách biểu thị app có thể resize; với ứng dụng target API 24+ mà không đặt giá trị, mặc định lịch sử thường là true.
- Trên các màn hình lớn của Android mới, hệ thống có thể cho ứng dụng chạy multi-window bất kể cấu hình hạn chế. Đặc biệt Android 16 (API 36) có chính sách bỏ qua nhiều hạn chế hướng/mức co giãn trên màn hình có smallest width từ 600 dp theo điều kiện nền tảng; đừng xây kiến trúc dựa trên việc `resizeableActivity="false"` sẽ luôn khóa app toàn màn hình.
- **Không đặt `android:configChanges` bừa bãi** chỉ để tránh Activity recreation. Tốt hơn là để Android xử lý cấu hình và đảm bảo state được giữ đúng.

Khi test trên các thiết bị/OS khác nhau, ưu tiên quan sát **kích thước thực tế app nhận được**. Không suy ra từ riêng một cờ Manifest rằng hành vi cửa sổ sẽ giống trên mọi thiết bị.

Tài liệu: [Support multi-window mode](https://developer.android.com/develop/ui/views/layout/support-multi-window-mode), [Handle configuration changes](https://developer.android.com/guide/topics/resources/runtime-changes).

---

## 12. Các lỗi thường gặp và cách xử lý

| Dấu hiệu lỗi | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| Máy tính bảng chia màn hình nhưng vẫn ép hai cột quá hẹp | Kiểm tra `isTablet` hoặc kích thước màn hình vật lý | Quyết định theo cửa sổ/constraints thực |
| Điện thoại xoay ngang là ép hai khung, chữ bị cắt | Chỉ kiểm tra orientation, bỏ qua chiều cao | Xét width và height; test cửa sổ thấp |
| Kéo cửa sổ qua breakpoint làm mất ghi chú đang chọn | State chọn nằm trong nhánh Composable bị thay | Hoist selection lên ViewModel/SavedStateHandle |
| Gõ bản nháp rồi resize bị mất nội dung | Dữ liệu nhập chỉ ở `remember` của pane bị hủy | ViewModel giữ state soạn thảo; Room lưu bền vững |
| Chuyển kích thước làm gọi lại truy vấn mạng liên tục | Tác vụ được đặt trực tiếp trong thân Composable | Đưa truy vấn, sync và side effect về ViewModel/repository/WorkManager |
| Màn hình có khoảng trống to bất thường | Áp dụng insets/IME padding trùng lặp | Rà lại `Scaffold.innerPadding` và `WindowInsets` |
| Bàn phím che nút Lưu | Container không cuộn, chiều cao cố định, IME chưa xử lý | Dùng scroll và chính sách IME/insets phù hợp |
| Hai pane vắt ngang bản lề thiết bị gập | Chỉ dựa vào maxWidth | Dùng thông tin fold/hinge và Adaptive pane scaffold khi cần |
| Ghi chú 43 bị hiển thị khi chọn 42 | State selection gắn sai scope hoặc khóa ID sai | Giữ một selected ID ổn định, truy vấn theo đúng ID |
| Trong split-screen, app reset khi mất focus | Xóa state ở `onPause()` | Chọn xử lý lifecycle theo tài nguyên, không xóa state chỉ vì mất focus |
| Preview đẹp nhưng chạy thật bị cắt chữ | Chỉ thử một cỡ chữ, một insets và một kích thước | Kiểm tra font scale, hệ thống, cửa sổ thấp/hẹp |
| UI test pass nhưng kéo cửa sổ thật bị lỗi | Test chỉ truyền cờ `showTwoPanes`, chưa kiểm tra phép đo constraints/lifecycle | Bổ sung test trên emulator/thiết bị thật và kiểm chứng breakpoint |

### 12.1. Responsive không chỉ là co giãn

**Responsive** thường nhấn mạnh việc thành phần co giãn, đổi padding hoặc wrap khi không gian đổi. **Adaptive** thường bao gồm thay đổi **cấu trúc trải nghiệm**, ví dụ từ một khung sang hai khung hoặc thay navigation bar bằng navigation rail.

Màn hình Sổ tay trong bài dùng cả hai:

- Responsive: `Row` dùng `weight` để chia rộng hai pane; text giới hạn dòng và có thể cuộn.
- Adaptive: `showTwoPanes` đổi từ list *hoặc* detail sang list *và* detail.

Một app chất lượng trên tablet/ChromeOS/foldable cần cả hai cách nhìn, không chỉ phóng to bố cục điện thoại.

### 12.2. Không hardcode “đúng 50% cho mỗi pane”

Trong ví dụ, hai pane dùng tỷ lệ `0.38f` cho danh sách và `0.62f` cho chi tiết. Đây chỉ là tỷ lệ học tập; ứng dụng thực có thể cần:

- Chiều rộng tối thiểu cho danh sách để tiêu đề dễ đọc.
- Chiều rộng tối thiểu cho editor ở bên phải.
- Giới hạn cực đại của một pane trên desktop rất rộng.
- Hỗ trợ panel điều hướng hoặc công cụ chú thích.
- Thiết kế khác cho cửa sổ cao nhưng không rộng hoặc ngược lại.

Khi nhu cầu tăng, cân nhắc `ListDetailPaneScaffold` và adaptive navigator thay cho logic phân chia tự viết. Tối ưu theo **không gian và nhiệm vụ**, không theo một tỷ lệ cố định dùng trong mọi trường hợp.

---

## 13. Bài thực hành tự làm

### 13.1. Đề bài

Ứng dụng sổ tay đang có ba ghi chú:

| ID | Tiêu đề | Trích đoạn |
|---|---|---|
| `42` | `Ôn Compose` | `Giao diện khai báo` |
| `43` | `Room và dữ liệu` | `Lưu offline` |
| `44` | `WorkManager` | `Đồng bộ đáng tin cậy` |

Màn hình dùng quy tắc minh họa:

~~~kotlin
val showTwoPanes =
    availableWidth >= 840.dp && availableHeight >= 480.dp
~~~

Người học thực hiện:

1. Ở kích thước `1024 × 700 dp`, chọn ghi chú `43`.
2. Kéo cửa sổ xuống `700 × 700 dp`.
3. Kéo tiếp xuống `500 × 700 dp` rồi kéo lên `900 × 700 dp`.
4. Thu chiều cao xuống `900 × 450 dp`.
5. Quay về `900 × 700 dp`, chọn ghi chú `42`.
6. Bấm nút `Chỉnh sửa`, gõ thêm một câu trong editor, rồi đổi kích thước lần nữa.

**Yêu cầu:**

- Dự đoán một/hai pane ở từng bước.
- Nêu rõ ghi chú nào phải còn được chọn sau từng lần kéo.
- Giải thích vì sao editor không nên giữ bản nháp dài chỉ trong `remember` của pane.
- Viết điều kiện `BackHandler` để ở một pane detail thì Back về danh sách, nhưng ở hai pane không chặn Back cấp màn hình.
- Thiết kế tối thiểu **4 ca kiểm thử** bao gồm một trường hợp cửa sổ rất hẹp và một trường hợp bàn phím xuất hiện.

### 13.2. Lời giải và tự đối chiếu

| Bước | Không gian khả dụng | Bố cục | Ghi chú được chọn |
|---|---|---|---|
| 1 | `1024 × 700 dp` | Hai khung | `43` |
| 2 | `700 × 700 dp` | Một khung chi tiết | `43` |
| 3a | `500 × 700 dp` | Một khung chi tiết | `43` |
| 3b | `900 × 700 dp` | Hai khung | `43` |
| 4 | `900 × 450 dp` | Một khung chi tiết | `43` |
| 5 | `900 × 700 dp` | Hai khung | `42` sau thao tác chọn |
| 6 | Phụ thuộc kích thước mới | Bố cục thay đổi theo quy tắc | `42` và bản nháp đang gõ theo state editor |

Điều kiện Back mẫu:

~~~kotlin
BackHandler(
    enabled = !showTwoPanes && selectedNote != null
) {
    onBackToList()
}
~~~

Vì `selectedNoteId` được giữ ngoài các nhánh bố cục, đổi kích thước không tự xóa lựa chọn. `ViewModel` quản lý state nhập đang diễn ra; nếu muốn giữ cả sau khi rời hẳn editor hoặc đóng app, cần ghi bản nháp vào Room theo chính sách rõ ràng.

Bốn ca kiểm tra tối thiểu có thể là: (1) rộng → hẹp khi đang chọn `43`; (2) hẹp → rộng khi đang chọn `43`; (3) 900 × 450 dp chuyển về một khung; (4) hiển thị bàn phím rồi resize khi đang nhập ghi chú `42`. Một bộ kiểm tra đầy đủ cần thêm Back, font scale lớn, offline, bản lề và Activity recreation.

### 13.3. Câu hỏi đào sâu

1. Vì sao `LocalConfiguration.current.orientation` không đủ để biết UI cần một hay hai pane?
2. Một máy tính bảng màn hình 1200 dp nhưng cửa sổ app còn 520 dp cần dùng layout nào theo ví dụ?
3. `BoxWithConstraints.maxWidth` có luôn bằng chiều rộng toàn cửa sổ không?
4. Nếu detail đang hiển thị ghi chú `42` và cửa sổ nhỏ lại, có nên đặt `selectedNoteId = null` không?
5. Vì sao UI Test với `showTwoPanes=true` chưa chứng minh split-screen mode hoạt động?
6. Khi editor đang mở, nguồn nào nên giữ nội dung bản nháp, nguồn nào nên giữ ID ghi chú đang chọn?
7. Vì sao `android:resizeableActivity="false"` không phải chiến lược đáng tin để khỏi hỗ trợ resize trên Android mới?

**Đáp án ngắn:** (1) split-screen có thể đổi width khi orientation không đổi; (2) một pane; (3) không, nó nhận constraints từ cha; (4) không; (5) test không tác động WindowManager/Activity recreation; (6) ViewModel và Room cho nội dung, ViewModel/SavedStateHandle cho ID nhỏ; (7) hành vi phụ thuộc OS/thiết bị, Android 16 còn có chính sách bỏ qua một số hạn chế trên màn hình lớn.

---

## 14. Checklist hoàn thành và tiêu chí nghiệm thu

- [ ] Bố cục chọn theo **không gian cửa sổ/vùng nội dung** đang có, không dựa vào `isTablet`.
- [ ] Hiểu được vì sao split-screen có thể làm tablet hiển thị UI một pane.
- [ ] Có một pane ở cửa sổ hẹp và hai pane ở cửa sổ phù hợp, không bị ép chữ quá nhỏ.
- [ ] Có trạng thái selected note duy nhất, không reset khi cửa sổ đổi kích thước.
- [ ] Từ hai pane co về một pane vẫn thấy **detail của ghi chú đang chọn**.
- [ ] Từ một pane mở rộng về hai pane vẫn giữ lựa chọn và đánh dấu hàng tương ứng.
- [ ] Khi không chọn gì, detail rộng có placeholder; hẹp chỉ hiển thị list.
- [ ] Back ở chế độ một pane detail quay về list; không chặn Back sai ở hai pane.
- [ ] Bản nháp đang nhập không phụ thuộc vào composition của một pane dễ bị thay.
- [ ] Room/repository giữ dữ liệu cần tồn tại sau khi đóng/mở lại app, WorkManager chỉ đồng bộ theo nhu cầu.
- [ ] Đã kiểm tra breakpoint gần ngưỡng, cửa sổ thấp/hẹp, bàn phím, insets và font scale lớn.
- [ ] Đã kiểm tra Activity recreation khi xoay/chia màn hình và thay đổi focus.
- [ ] Với foldables, đã xem xét bản lề/tư thế thiết bị và API adaptive phù hợp.
- [ ] Có bằng chứng kiểm thử trên thiết bị/emulator, không chỉ Preview và unit test.

**Kết luận:** một giao diện Compose thích ứng không nên mang hai bộ dữ liệu độc lập cho “chế độ điện thoại” và “chế độ máy tính bảng”. Hãy giữ **cùng danh sách ghi chú và cùng trạng thái lựa chọn**, quan sát không gian cửa sổ thay đổi, rồi chỉ đổi cách sắp xếp thành phần. Nhờ vậy người học có thể vừa chia màn hình, vừa kéo cửa sổ, vừa tiếp tục đọc hoặc soạn ghi chú mà không mất ngữ cảnh.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Get started with adaptive apps](https://developer.android.com/develop/adaptive-apps/guides/get-started-with-adaptive-apps)
- [Android Developers — Use window size classes](https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes)
- [Android Developers — Canonical layouts (list–detail)](https://developer.android.com/develop/adaptive-apps/guides/canonical-layouts)
- [Android Developers — Build a list–detail layout](https://developer.android.com/develop/adaptive-apps/guides/list-detail)
- [Android Developers — Support different display sizes in Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive/support-different-display-sizes)
- [Android Developers — Support multi-window mode](https://developer.android.com/develop/ui/views/layout/support-multi-window-mode)
- [Android Developers — Handle configuration changes](https://developer.android.com/guide/topics/resources/runtime-changes)
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states)
- [Android Developers — Material 3 Adaptive](https://developer.android.com/develop/ui/compose/layouts/adaptive)
- [Android Developers — Window insets in Compose](https://developer.android.com/develop/ui/compose/system/insets)
- [Android Developers — Testing Compose](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
