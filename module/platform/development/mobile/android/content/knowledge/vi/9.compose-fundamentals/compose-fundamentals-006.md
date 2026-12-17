# Tái sử dụng thành phần qua tham số và slot trong Jetpack Compose

Khi xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, bạn thường thấy nhiều màn hình có cấu trúc giống nhau: thẻ thông tin có tiêu đề và nút thao tác, dòng ghi chú có nội dung khác nhau, khung trạng thái tải hoặc thông báo lỗi. Sao chép một Composable cho từng trường hợp làm giao diện nhanh chóng khó duy trì. Cách tốt hơn là **đặt cấu trúc chung trong một Composable**, rồi cho nơi sử dụng cung cấp dữ liệu, hành vi và phần giao diện linh hoạt.

Bài **“Tái sử dụng thành phần qua tham số và slot”** thuộc chương **Nền tảng Compose** của lộ trình **Android Application Development**. Bài sẽ đi từ **tham số thông thường**, **callback**, **slot dạng Composable lambda**, tới **slot có scope**, **state hoisting**, cách kết nối với ViewModel/Room và kiểm thử thành phần. Mục tiêu là thiết kế UI dễ tái sử dụng trong những ứng dụng Android có luồng dữ liệu, lưu trữ offline-first và tác vụ WorkManager, mà không để các thành phần giao diện phụ thuộc trực tiếp vào những công nghệ đó.

> **Ý tưởng chính:** **Tham số** mô tả dữ liệu hoặc hành vi có thể thay đổi; **slot** cho phép bên gọi cung cấp một phần *cây giao diện Compose* để đặt vào vị trí do thành phần cha quy định. Thành phần chung sở hữu cách bố trí, còn bên gọi quyết định nội dung và các sự kiện.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Tạo Composable tái sử dụng bằng các tham số như `title`, `enabled`, `modifier` và `onClick`.
2. Giải thích sự khác nhau giữa **callback thông thường** và **slot Composable**.
3. Thiết kế slot bắt buộc, tùy chọn và có mặc định theo các kiểu `@Composable () -> Unit`, `@Composable (T) -> Unit`.
4. Dùng slot có receiver như `@Composable RowScope.() -> Unit` khi nội dung con cần chức năng bố cục của cha.
5. **Hoist state** để thành phần không tự giữ dữ liệu nghiệp vụ và có thể dùng lại ở nhiều màn hình.
6. Dùng component chung cho trạng thái loading, empty, error và dữ liệu đến từ Room qua ViewModel/StateFlow.
7. Nhận diện các lỗi API như tham số quá nhiều, nội dung slot bị gọi sai chỗ, bỏ quên Modifier và side effect trong quá trình composition.

## 2. Từ sao chép giao diện đến thành phần dùng lại

Giả sử ứng dụng ghi chú có ba màn hình: **Ghi chú gần đây**, **Ghi chú đã ghim** và **Ghi chú chờ đồng bộ**. Cả ba đều có một thẻ với tiêu đề, nội dung và thao tác ở góc phải.

Nếu viết từng hàm riêng bằng cách sao chép:

```kotlin
@Composable
fun RecentNotesCard() {
    Card {
        Column(Modifier.padding(16.dp)) {
            Text("Gần đây")
            Text("Ba ghi chú vừa chỉnh sửa")
        }
    }
}

@Composable
fun PinnedNotesCard() {
    Card {
        Column(Modifier.padding(16.dp)) {
            Text("Đã ghim")
            Text("Các ghi chú quan trọng")
        }
    }
}
```

Nhìn qua, hai hàm ngắn và dễ hiểu, nhưng nếu cần đổi khoảng cách, màu sắc hay hình dạng, bạn phải sửa nhiều chỗ. Thành phần thứ ba còn có thể cần nút **Đồng bộ**, làm xuất hiện một biến thể mới.

Hướng giải quyết là tách **cấu trúc cố định** khỏi **phần có thể thay đổi**:

```mermaid
flowchart TD
    A[NotePanel: khung Card và khoảng cách] --> B[title: String]
    A --> C[action: slot tùy chọn]
    A --> D[content: slot bắt buộc]
    B --> E[Tiêu đề hiển thị]
    C --> F[Nút hoặc biểu tượng do màn hình cung cấp]
    D --> G[Nội dung do màn hình cung cấp]
```

Có ba mức thường gặp:

| Mức tái sử dụng | Công cụ | Ví dụ |
| --- | --- | --- |
| **Thay dữ liệu** | Tham số Kotlin thông thường | `title: String`, `isSynced: Boolean`, `count: Int` |
| **Thay hành vi** | Callback thông thường | `onClick: () -> Unit`, `onNoteSelected: (Long) -> Unit` |
| **Thay cấu trúc con** | Slot Composable | `content: @Composable () -> Unit`, `trailingAction`, `emptyContent` |

Không cần tạo slot khi chỉ khác một chuỗi; cũng không nên tạo hàng chục tham số để điều khiển từng chi tiết của một nội dung vốn có thể được chuyển thành một slot rõ nghĩa.

## 3. Tái sử dụng bằng tham số dữ liệu

Hàm `@Composable` là hàm Kotlin có thể nhận tham số. Một component nhỏ, chỉ có nội dung thay đổi theo dữ liệu, nên bắt đầu từ tham số cụ thể:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteSummary(
    title: String,
    subtitle: String,
    modifier: Modifier = Modifier
) {
    Column(modifier = modifier.padding(12.dp)) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium
        )
        Text(
            text = subtitle,
            style = MaterialTheme.typography.bodyMedium
        )
    }
}
```

Gọi lại với dữ liệu khác nhau:

```kotlin
@Composable
fun Dashboard() {
    Column {
        NoteSummary(
            title = "Gần đây",
            subtitle = "5 ghi chú vừa cập nhật"
        )
        NoteSummary(
            title = "Chờ đồng bộ",
            subtitle = "2 thay đổi sẽ được gửi khi có mạng"
        )
    }
}
```

Điểm cần hiểu:

- `title` và `subtitle` là dữ liệu **được đưa từ bên ngoài vào**, không được lưu kín trong `NoteSummary`.
- `modifier: Modifier = Modifier` cho phép caller điều chỉnh kích thước, vị trí, padding hoặc khả năng tương tác ở cấp ngoài.
- Việc thay dữ liệu có thể khiến Compose **recompose** phần cần cập nhật; viết Composable theo dữ liệu đầu vào làm kết quả dễ dự đoán.
- Component không cần biết nội dung đến từ Room, HTTP API, DataStore hay dữ liệu giả của Preview.

### 3.1. Quy ước tham số trong Compose

Một API dễ đọc thường có các đặc điểm:

1. Đặt tham số dữ liệu bắt buộc trước, tên rõ nghĩa.
2. Nhận `modifier: Modifier = Modifier` cho phần tử gốc có thể tùy chỉnh từ bên ngoài.
3. Dùng mặc định hợp lý cho hành vi tùy chọn.
4. Đặt slot nội dung chính **cuối danh sách tham số** để bên gọi dùng cú pháp trailing lambda.
5. Đặt tên callback theo hành vi, ví dụ `onOpenNote` thay vì `action1`.

Không có quy tắc tuyệt đối về thứ tự mọi tham số; điều quan trọng là API dễ đọc và caller không phải biết chi tiết nội bộ mới sử dụng được component.

### 3.2. Modifier cho phép mở rộng mà không sửa component

`Modifier` là chuỗi các phần tử mô tả layout, hiển thị, tương tác và semantics. Ví dụ:

```kotlin
NoteSummary(
    title = "Đã ghim",
    subtitle = "3 ghi chú",
    modifier = Modifier.fillMaxWidth()
)
```

Nếu `NoteSummary` dùng `modifier` trên container ngoài cùng như ví dụ trước, màn hình có thể kiểm soát độ rộng. Tránh viết:

```kotlin
@Composable
fun HardcodedSummary(title: String) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(24.dp)
    ) {
        Text(title)
    }
}
```

Hàm này không sai về cú pháp, nhưng caller không thể đặt `testTag`, thay đổi kích thước hoặc cấu hình cách tương tác ở cấp container thông qua tham số `Modifier`. Với component cần dùng lại, thường nên nhận và áp dụng Modifier ở nút gốc thích hợp.

**Thứ tự Modifier có ý nghĩa.** Ví dụ `padding(...).clickable(...)` và `clickable(...).padding(...)` có thể tạo vùng tương tác khác nhau. Component nên quản lý những Modifier cần cho hành vi nội bộ, còn các điều chỉnh do caller quyết định được nhận qua `modifier`.

## 4. Tái sử dụng hành vi bằng callback

Một dòng ghi chú có thể được dùng trong màn hình danh sách, kết quả tìm kiếm và mục đã ghim. Khi nhấn vào dòng, mỗi màn hình có thể điều hướng hoặc thực hiện thao tác khác nhau.

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class Note(
    val id: Long,
    val title: String,
    val subtitle: String,
    val isSynced: Boolean
)

@Composable
fun NoteRow(
    note: Note,
    onOpen: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clickable { onOpen(note.id) }
            .padding(16.dp)
    ) {
        Text(note.title)
        Text(note.subtitle)
        if (!note.isSynced) {
            Text("Chưa đồng bộ")
        }
    }
}
```

Nơi gọi quyết định làm gì khi click:

```kotlin
@Composable
fun NotesList(
    notes: List<Note>,
    onOpenNote: (Long) -> Unit
) {
    Column {
        notes.forEach { note ->
            NoteRow(
                note = note,
                onOpen = onOpenNote
            )
        }
    }
}
```

Với danh sách lớn, nên dùng `LazyColumn` thay `Column + forEach` để Compose chỉ cần dựng và bố trí phần tử liên quan đến vùng hiển thị.

### 4.1. Callback khác slot ở đâu?

Hai chữ ký sau trông đều là lambda, nhưng vai trò rất khác nhau:

```kotlin
onOpen: (Long) -> Unit
content: @Composable () -> Unit
```

- `onOpen` là **callback thông thường**: được gọi khi có sự kiện, thường không tạo UI.
- `content` là **Composable lambda**: Compose có thể gọi nó khi dựng cây giao diện tại vị trí của slot.

**Không đánh dấu `@Composable` cho callback chỉ để “giống Compose”.** Nếu callback cần điều hướng, gọi phương thức ViewModel hoặc gửi sự kiện lên màn hình, chữ ký `() -> Unit` hay `(T) -> Unit` là đủ. Ngược lại, nếu caller cần truyền `Text`, `Button`, `Icon` và nhiều Composable khác, nên dùng slot có `@Composable`.

### 4.2. Không nhúng logic điều hướng hoặc Room vào một dòng dùng chung

Đây là ý tưởng nên tránh:

```kotlin
@Composable
fun CoupledNoteRow(note: Note) {
    // Không nên để một component UI chung
    // tự lấy NavController hoặc DAO để xử lý sự kiện.
}
```

Nếu `NoteRow` chỉ cần `note` và `onOpen`, bạn có thể dùng nó trong Preview, test, màn hình tìm kiếm hay màn hình đã ghim. Nơi gọi có thể truyền `onOpen = { id -> ... }` để quyết định chuyển màn hình nào; ViewModel/repository xử lý dữ liệu.

## 5. Slot API: trao quyền dựng nội dung cho caller

Một **slot** là tham số nhận Composable lambda. Thành phần cha quyết định slot được đặt **ở đâu** trong layout, còn caller quyết định slot hiển thị **những Composable nào**.

Cấu trúc đơn giản nhất:

```kotlin
@Composable
fun ContentFrame(
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit
) {
    Column(modifier = modifier) {
        content()
    }
}
```

Sử dụng:

```kotlin
ContentFrame(modifier = Modifier.fillMaxWidth()) {
    Text("Dòng đầu")
    Text("Dòng thứ hai")
}
```

`content` là slot bắt buộc, được gọi **bên trong** `Column`. Cú pháp `ContentFrame { ... }` là trailing lambda của Kotlin: vì `content` là tham số cuối, caller không cần viết `content = { ... }`.

**Điểm khác tham số dữ liệu:** Một slot có thể chứa **nhiều Composable**, có điều kiện hoặc cấu trúc khác nhau. Thành phần cha không cần biết trước loại và số phần tử sẽ được đặt trong đó.

### 5.1. Vì sao slot giúp thiết kế API bền vững hơn?

Giả sử cần một khung có thể chứa văn bản, nút, hàng biểu tượng hoặc nội dung loading. Nếu chỉ dùng tham số dữ liệu, API có thể phình ra:

```kotlin
// Ví dụ API khó mở rộng:
fun InfoPanel(
    title: String,
    subtitle: String?,
    buttonText: String?,
    showIcon: Boolean,
    showProgress: Boolean,
    iconName: String?,
    ...
)
```

Mỗi biến thể mới lại đòi hỏi thêm một `Boolean` hoặc chuỗi đặc biệt. Slot đặt quyền quyết định phần bên trong về đúng nơi gọi:

```kotlin
@Composable
fun InfoPanel(
    title: String,
    content: @Composable () -> Unit
) {
    Column {
        Text(title)
        content()
    }
}
```

Một màn hình có thể truyền Text; màn hình khác truyền Button và ProgressIndicator. Cả hai giữ cùng cách bố trí tiêu đề.

## 6. Thiết kế component thực tế với nhiều slot

Ta xây `NotePanel` để các màn hình ghi chú dùng chung:

- `title` là chuỗi tiêu đề.
- `action` là slot tùy chọn ở góc phải.
- `content` là slot bắt buộc chứa nội dung chính.
- `modifier` cho phép bố trí container từ bên ngoài.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotePanel(
    title: String,
    modifier: Modifier = Modifier,
    action: @Composable (() -> Unit)? = null,
    content: @Composable () -> Unit
) {
    Card(modifier = modifier) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium
                )
                action?.invoke()
            }

            Spacer(modifier = Modifier.height(12.dp))
            content()
        }
    }
}
```

Với phần tử gốc là `Card`, caller có thể truyền Modifier như `fillMaxWidth()`, `padding()` hoặc `testTag()`. Phần padding bên trong là trách nhiệm thiết kế cố định của `NotePanel`.

### 6.1. Dùng cùng panel với nội dung khác nhau

Thẻ “Gần đây”:

```kotlin
NotePanel(title = "Gần đây") {
    Text("5 ghi chú vừa cập nhật")
}
```

Thẻ “Đã ghim” có thao tác:

```kotlin
NotePanel(
    title = "Đã ghim",
    modifier = Modifier.fillMaxWidth(),
    action = {
        TextButton(onClick = onShowAllPinned) {
            Text("Xem tất cả")
        }
    }
) {
    Text("3 ghi chú quan trọng")
}
```

Ví dụ giả định `onShowAllPinned: () -> Unit` do màn hình cung cấp và đã import `TextButton`. Không cần sửa `NotePanel` khi bổ sung thao tác ở slot. Caller chịu trách nhiệm hành vi nút, còn panel vẫn quản lý khung và khoảng cách.

Thẻ “Chờ đồng bộ” dùng cùng cấu trúc nhưng nội dung khác:

```kotlin
NotePanel(title = "Chờ đồng bộ") {
    Row(verticalAlignment = Alignment.CenterVertically) {
        CircularProgressIndicator(
            modifier = Modifier.size(20.dp)
        )
        Spacer(Modifier.width(8.dp))
        Text("Đang đồng bộ các thay đổi")
    }
}
```

Ví dụ cần các import `CircularProgressIndicator`, `size` và `width` tương ứng. `NotePanel` không biết dữ liệu đến từ WorkManager, không tự bắt đầu đồng bộ và không quyết định hiển thị trạng thái nào. Màn hình cung cấp nội dung dựa trên dữ liệu đã quan sát.

### 6.2. Slot tùy chọn: `null` hay `{}`?

Hai cách phổ biến:

```kotlin
action: @Composable (() -> Unit)? = null
```

và:

```kotlin
action: @Composable () -> Unit = {}
```

Cả hai đều có thể dùng. Chọn `null` khi component cần phân biệt rõ **không có slot** với **có slot**, chẳng hạn bỏ luôn hàng chứa thao tác hoặc thay đổi cách căn chỉnh. Chọn `{}` khi việc không hiển thị phần tử nào là mặc định tự nhiên. Đừng thêm một tham số `showAction: Boolean` riêng nếu sự có mặt của action slot đã thể hiện điều đó.

Với API nhiều slot, dùng tên theo vai trò như `header`, `leadingIcon`, `trailingAction`, `content`, `footer`; tên tốt giúp caller hiểu vị trí mà không cần đọc code nội bộ.

## 7. Slot có tham số và slot có receiver scope

### 7.1. Slot nhận dữ liệu từ component cha

Không phải slot nào cũng có dạng `@Composable () -> Unit`. Đôi lúc component cần đưa dữ liệu cụ thể vào slot:

```kotlin
@Composable
fun <T> ItemBadge(
    item: T,
    label: @Composable (T) -> Unit
) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text("Thông tin: ")
        label(item)
    }
}
```

Dùng với một ghi chú:

```kotlin
ItemBadge(
    item = Note(10L, "Kotlin", "Bài đầu", true),
    label = { note ->
        Text(note.title)
    }
)
```

Slot `label` cho phép caller quyết định cách hiển thị đối tượng `T`, còn `ItemBadge` quyết định vị trí. Cách này kết hợp **generic Kotlin** với **slot Compose**; chỉ nên dùng generic nếu nhiều kiểu dữ liệu thực sự chia sẻ cách bố trí.

### 7.2. Receiver scope giúp nội dung con dùng khả năng của cha

Một số Composable trong thư viện Compose có slot với receiver, chẳng hạn `RowScope` và `ColumnScope`. Chúng cho nội dung slot truy cập các Modifier hoặc API chỉ hợp lệ trong scope bố cục đó.

Ví dụ:

```kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope

@Composable
fun ActionStrip(
    modifier: Modifier = Modifier,
    content: @Composable RowScope.() -> Unit
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        content = content
    )
}
```

Nơi gọi có thể dùng `Modifier.weight` trong `RowScope`:

```kotlin
ActionStrip {
    Text(
        text = "Ghi chú cần xem",
        modifier = Modifier.weight(1f)
    )
    TextButton(onClick = onOpen) {
        Text("Mở")
    }
}
```

`onOpen` do caller cung cấp. Nếu thay chữ ký bằng `content: @Composable () -> Unit`, các API chỉ khả dụng trong `RowScope` (như `Modifier.weight` của Row) sẽ không được cung cấp tường minh cho lambda. **Scope receiver** là một phần hợp đồng: nó cho phép dùng năng lực layout nhưng cũng khiến slot gắn với một loại container cụ thể hơn.

Chỉ thêm `RowScope`, `ColumnScope` hoặc `BoxScope` khi caller thật sự cần quyền của scope đó. Nếu không, `@Composable () -> Unit` đơn giản hơn và ít ràng buộc.

### 7.3. Slot truyền xuống component khác

Bạn có thể chuyển tiếp một slot cho component con:

```kotlin
@Composable
fun CenteredContent(
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit
) {
    Box(
        modifier = modifier.fillMaxWidth(),
        contentAlignment = Alignment.Center
    ) {
        content()
    }
}
```

`content()` được gọi trong ngữ cảnh Composable. Caller vẫn kiểm soát nội dung của slot; `CenteredContent` kiểm soát căn giữa.

## 8. Nhận biết slot APIs có sẵn trong Material 3

Bạn không phải tự thiết kế mọi component từ đầu. Các thành phần Material trong Compose đã dùng slot API rộng rãi.

Ví dụ `Scaffold` có những vị trí như:

| Slot | Nội dung thường truyền vào |
| --- | --- |
| `topBar` | App bar với tiêu đề và thao tác |
| `bottomBar` | Thanh điều hướng hoặc thao tác dưới cùng |
| `floatingActionButton` | Nút hành động nổi |
| `snackbarHost` | Nơi hiển thị Snackbar |
| `content` | Nội dung chính của màn hình; nhận `PaddingValues` |

Ví dụ bố cục màn hình:

```kotlin
@Composable
fun NotesScaffold(
    notes: List<Note>,
    onOpenNote: (Long) -> Unit,
    onCreateNote: () -> Unit
) {
    Scaffold(
        topBar = {
            Text("Danh sách ghi chú")
        },
        floatingActionButton = {
            FloatingActionButton(onClick = onCreateNote) {
                Text("+")
            }
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier.padding(innerPadding)
        ) {
            items(notes, key = { it.id }) { note ->
                NoteRow(
                    note = note,
                    onOpen = onOpenNote
                )
            }
        }
    }
}
```

Đoạn ví dụ cần import `Scaffold`, `FloatingActionButton`, `LazyColumn`, `items` và `padding`; `Note` và `NoteRow` đã được định nghĩa trước đó. Ở ứng dụng thật, `topBar` thường chứa một Material app bar phù hợp để đảm bảo bố cục, system bars và accessibility.

**Chi tiết quan trọng:** `Scaffold` truyền `innerPadding: PaddingValues` cho content slot. Caller cần áp dụng padding lên nội dung, nếu không danh sách có thể nằm dưới app bar hoặc thanh điều hướng hệ thống.

Cách viết `Scaffold { innerPadding -> ... }` cho thấy slot không nhất thiết không có tham số: có thể truyền dữ liệu về bố cục từ component cha sang nội dung của caller.

## 9. State hoisting: dữ liệu xuống, sự kiện đi lên

Một component tái sử dụng nên tránh tự sở hữu trạng thái nghiệp vụ không cần thiết. Trong Compose, **state hoisting** là kỹ thuật chuyển quyền sở hữu state ra caller, để UI nhận giá trị và báo thay đổi qua callback.

### 9.1. Component chứa state nội bộ

```kotlin
@Composable
fun SearchBoxStateful() {
    var query by remember { mutableStateOf("") }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { Text("Tìm kiếm") }
    )
}
```

Hàm hoạt động cho demo đơn giản, nhưng một màn hình khác không thể điều khiển query từ ViewModel hoặc kết hợp nó với dữ liệu Room nếu state luôn nằm kín trong `SearchBoxStateful`.

### 9.2. Component stateless nhận `value` và `onValueChange`

```kotlin
@Composable
fun SearchBox(
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    placeholder: @Composable (() -> Unit)? = null
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier,
        label = { Text("Tìm kiếm") },
        placeholder = placeholder,
        singleLine = true
    )
}
```

Ở đây có hai kiểu đầu vào cùng lúc:

- `value` và `onValueChange` là hợp đồng **state hoisting**.
- `placeholder` là **slot tùy chọn** cho caller tự quyết định phần hiển thị bên trong ô nhập.

Khi bấm phím, `onValueChange` **đề nghị** caller cập nhật state; component không tự đảm bảo giá trị thay đổi nếu caller không gửi giá trị mới xuống. Đây là **luồng dữ liệu một chiều**: state đi xuống, sự kiện đi lên.

Ví dụ caller giữ state:

```kotlin
@Composable
fun SearchDemo() {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    SearchBox(
        value = query,
        onValueChange = { query = it },
        placeholder = { Text("Nhập từ khóa ghi chú") }
    )
}
```

`rememberSaveable` phù hợp cho một query ngắn cần khôi phục trong những trường hợp Android có saved state. Nếu query được dùng cho logic màn hình hoặc repository, hãy xem xét hoist nó lên ViewModel và dùng `SavedStateHandle` khi cần khôi phục sau process death.

### 9.3. Không phải state nào cũng phải đưa vào ViewModel

Trạng thái mở/đóng chi tiết một card, animation hoặc hover có thể được giữ gần component nhất nếu không có nơi khác cần đọc/đổi nó. Trạng thái tìm kiếm dùng để lọc dữ liệu, lựa chọn mục cần đồng bộ hay điều kiện nghiệp vụ thường thuộc màn hình hoặc ViewModel.

Nguyên tắc thực tế: **đặt state ở cấp tổ tiên thấp nhất cần đọc hoặc thay đổi nó**. Khi ViewModel sở hữu state, component con vẫn chỉ nhận giá trị cần thiết và callback, không nhất thiết nhận nguyên cả ViewModel.

## 10. Kết nối component dùng chung với ViewModel, Flow và Room

Tái sử dụng component không yêu cầu nó biết dữ liệu đến từ đâu. ViewModel có thể cung cấp `StateFlow`, Compose quan sát theo vòng đời, sau đó truyền các giá trị thuần vào slot và tham số.

### 10.1. Mô hình dữ liệu và repository

```kotlin
data class NoteItem(
    val id: Long,
    val title: String,
    val isSynced: Boolean
)

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteItem>>
}
```

Repository trong ứng dụng thật có thể ánh xạ dữ liệu `Room DAO` thành `NoteItem`, đồng thời tổ chức đồng bộ bằng WorkManager khi cần. Thành phần `NotePanel` không cần biết điều đó.

### 10.2. ViewModel cung cấp trạng thái màn hình

```kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState

    data class Content(
        val notes: List<NoteItem>
    ) : NotesUiState

    data class Error(
        val message: String
    ) : NotesUiState
}

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val uiState: StateFlow<NotesUiState> =
        repository.observeNotes()
            .map<List<NoteItem>, NotesUiState> { notes ->
                NotesUiState.Content(notes)
            }
            .catch { throwable ->
                emit(
                    NotesUiState.Error(
                        throwable.message ?: "Không thể tải ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState.Loading
            )
}
```

Đoạn mẫu cần import `ViewModel`, `viewModelScope`, `Flow`, `StateFlow` và các operator Kotlin Coroutines. Mục tiêu là trình bày đường đi state; khi triển khai thật, bổ sung cơ chế retry, trạng thái tải riêng và dependency injection phù hợp.

### 10.3. Route sở hữu ViewModel, component chỉ nhận dữ liệu

```kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (Long) -> Unit
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreenContent(
        uiState = uiState,
        onOpenNote = onOpenNote
    )
}
```

`NotesRoute` là điểm nối giữa lifecycle, ViewModel và Compose. `NotesScreenContent` nhận giá trị cụ thể:

```kotlin
@Composable
fun NotesScreenContent(
    uiState: NotesUiState,
    onOpenNote: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    NotePanel(
        title = "Ghi chú",
        modifier = modifier.fillMaxWidth()
    ) {
        when (uiState) {
            NotesUiState.Loading -> {
                CircularProgressIndicator()
            }

            is NotesUiState.Error -> {
                Text(uiState.message)
            }

            is NotesUiState.Content -> {
                if (uiState.notes.isEmpty()) {
                    Text("Chưa có ghi chú")
                } else {
                    Column {
                        uiState.notes.forEach { item ->
                            TextButton(
                                onClick = { onOpenNote(item.id) }
                            ) {
                                Text(item.title)
                            }
                        }
                    }
                }
            }
        }
    }
}
```

`NotesScreenContent` không gọi Room trực tiếp, không tự lấy ViewModel và không biết nội dung `NotePanel` được sử dụng ở những màn hình khác thế nào. Trong production, với danh sách dài, nên dùng một `LazyColumn` hoặc giải pháp phân trang phù hợp thay cho `Column + forEach`.

Ở ứng dụng offline-first, WorkManager có thể cập nhật Room khi đồng bộ hoàn tất. Repository Flow phát dữ liệu mới, ViewModel tạo state mới, Compose recompose nơi cần thiết; component tái sử dụng không phải sửa để “hỗ trợ WorkManager”.

```mermaid
flowchart TD
    RM[Room / repository Flow] --> VM[ViewModel StateFlow]
    WM[WorkManager: đồng bộ nền] --> RM
    VM --> R[NotesRoute: collectAsStateWithLifecycle]
    R --> S[NotesScreenContent: tham số state/callback]
    S --> P[NotePanel: layout cố định]
    P --> C[content slot: loading / empty / notes]
```

## 11. Tái sử dụng danh sách với slot dành cho item

Khi nhiều màn hình dùng cùng cách tạo danh sách nhưng mỗi phần tử khác nhau, có thể thiết kế một component generic với slot:

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items

@Composable
fun <T : Any> ReusableList(
    entries: List<T>,
    key: (T) -> Any,
    modifier: Modifier = Modifier,
    itemContent: @Composable (T) -> Unit
) {
    LazyColumn(modifier = modifier) {
        items(
            items = entries,
            key = key
        ) { entry ->
            itemContent(entry)
        }
    }
}
```

Sử dụng với dữ liệu ghi chú:

```kotlin
ReusableList(
    entries = notes,
    key = { it.id },
    modifier = Modifier.fillMaxWidth()
) { note ->
    NoteRow(
        note = note,
        onOpen = onOpenNote
    )
}
```

Ở đây `notes` là `List<Note>` và `onOpenNote` là callback từ màn hình. Slot `itemContent` nhận từng item kiểu `T`, cho phép caller quyết định nội dung của item mà `ReusableList` vẫn sở hữu `LazyColumn`.

**Vì sao cần `key`?** Với danh sách có phần tử thêm/xóa/đổi vị trí, khóa **duy nhất và ổn định** giúp Compose liên kết trạng thái của item với đúng bản ghi. Không dùng index làm key nếu dữ liệu thường đổi vị trí và mỗi item có state. Nếu item không có ID bền vững, phải chọn phương án key phản ánh danh tính thích hợp.

Không nhất thiết tạo `ReusableList` trong mọi dự án: `LazyColumn` đã là một component slot-based rất linh hoạt. Chỉ tạo wrapper khi bạn có **quy ước chung thực sự** như padding, separator, skeleton hoặc xử lý mục rỗng; bọc thêm một lớp không mang giá trị dễ khiến API khó hiểu.

## 12. Thiết kế API: tham số hay slot?

Đây là phần quan trọng nhất khi duyệt một component mới.

| Nhu cầu thay đổi | Ưu tiên | Ví dụ |
| --- | --- | --- |
| Chỉ đổi một nhãn | Tham số dữ liệu | `title: String` |
| Cần bật/tắt trạng thái của nút | Tham số dữ liệu | `enabled: Boolean` |
| Nơi gọi quyết định hành vi khi nhấn | Callback thường | `onClick: () -> Unit` |
| Nơi gọi cần cung cấp phần UI tùy ý | Slot | `content: @Composable () -> Unit` |
| Vị trí góc phải có thể là icon, nút hoặc nhiều thao tác | Slot có tên | `trailingAction` |
| Cần thành phần con dùng `Modifier.weight` trong hàng | Scoped slot | `@Composable RowScope.() -> Unit` |
| Từng item khác nhau nhưng danh sách cùng quy ước | Slot nhận item | `itemContent: @Composable (T) -> Unit` |
| Component dùng dữ liệu server/Room | Tham số model UI, state và callback | Không đưa DAO vào component chung. |
| Trạng thái UI nhỏ chỉ thành phần sử dụng | `remember` hoặc `rememberSaveable` nội bộ khi hợp lý | Mở rộng/thu gọn chi tiết một lần. |
| Trạng thái nghiệp vụ dùng ở nhiều nơi | Hoist tới màn hình/ViewModel | Từ khóa lọc ghi chú, kết quả đồng bộ. |

### 12.1. Tránh tham số quá rộng

API không nên trở thành một danh sách cờ:

```kotlin
// Khó dùng nếu biến thể tiếp tục tăng.
@Composable
fun ProblemCard(
    showIcon: Boolean,
    showButton: Boolean,
    isLoading: Boolean,
    useSecondaryButton: Boolean,
    title: String,
    subtitle: String?,
    ...
)
```

Một số giá trị Boolean thật sự thuộc hợp đồng thì không sao; vấn đề là dùng quá nhiều Boolean để mô tả **các cấu trúc giao diện khác nhau**. Khi UI có biến thể rõ rệt, cân nhắc slot hoặc các component chuyên biệt chia sẻ phần bố cục chung.

### 12.2. Tránh slot quá tổng quát

Ngược lại, API có quá nhiều slot cũng làm caller phải dựng lại toàn bộ component:

```kotlin
@Composable
fun OverFlexibleCard(
    topLeft: @Composable () -> Unit,
    topRight: @Composable () -> Unit,
    centerTop: @Composable () -> Unit,
    centerBottom: @Composable () -> Unit,
    bottomLeft: @Composable () -> Unit,
    bottomRight: @Composable () -> Unit
) { /* ... */ }
```

Nếu mọi caller luôn truyền cùng tiêu đề/nhãn, nên đóng gói phần đó thành tham số. Mục đích của tái sử dụng là **giữ chỗ nhất quán ở một nơi**, không buộc người gọi mô tả lại tất cả layout.

### 12.3. Đặt tên phản ánh vai trò

Một chữ ký rõ nghĩa:

```kotlin
@Composable
fun SearchPanel(
    query: String,
    onQueryChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    emptyContent: @Composable () -> Unit,
    content: @Composable () -> Unit
)
```

cho biết hai slot khác nhau: `emptyContent` dành cho trạng thái rỗng, `content` cho kết quả bình thường. Tên `onQueryChange` cũng rõ nghĩa hơn `callback`.

Đoạn trên chỉ minh họa **hợp đồng API**, chưa phải phần thân triển khai. Khi triển khai, bạn cần điều kiện rõ ràng để quyết định hiển thị slot nào, không nên gọi cả `emptyContent()` và `content()` trong mọi trường hợp.

## 13. Quy tắc composition, recomposition và side effect

### 13.1. Slot không phải hàm callback chạy đúng một lần

Compose có thể gọi Composable hoặc slot nhiều lần qua các lần recomposition, hoặc bỏ qua một số lần gọi nếu tối ưu được. Vì vậy, **không đặt side effect trực tiếp trong slot**:

```kotlin
NotePanel(title = "Danh sách") {
    // Không nên gọi API, ghi database hoặc
    // tự khởi chạy coroutine ở thân composition.
    // repository.refresh()
    Text("Nội dung")
}
```

Nếu cần thực hiện công việc gắn với vòng đời một Composable, dùng API hiệu ứng của Compose như `LaunchedEffect` ở vị trí phù hợp, có key và điều kiện rõ ràng; việc tải dữ liệu nghiệp vụ thường được quản lý ở ViewModel/repository.

```kotlin
@Composable
fun DetailContent(
    noteId: Long,
    onLoad: (Long) -> Unit
) {
    LaunchedEffect(noteId) {
        onLoad(noteId)
    }

    Text("Chi tiết ghi chú")
}
```

Ví dụ chỉ minh họa cách dùng key của `LaunchedEffect` khi yêu cầu có hiệu ứng gắn với `noteId`. Với dữ liệu Room/Flow, nhiều trường hợp tốt hơn là cho ViewModel quan sát nguồn dữ liệu theo ID và Compose chỉ hiển thị state.

### 13.2. Không tạo state nội bộ khó kiểm soát

Component nhận `selected` mà lại tự lưu một `selectedInternal` riêng sẽ có hai nguồn sự thật:

```kotlin
@Composable
fun ConfusingSelection(selected: Boolean) {
    var selectedInternal by remember {
        mutableStateOf(selected)
    }
    // selected và selectedInternal có thể lệch nhau
    // sau khi caller cập nhật giá trị mới.
}
```

Nếu quyền chọn nằm ở caller, nhận `selected` và `onSelectedChange`. Nếu quyền chọn chỉ là UI nội bộ, giữ một state nội bộ duy nhất. Nếu cần cả stateful/stateless API, có thể cung cấp hai wrapper rõ ràng.

### 13.3. Dùng Modifier có chủ đích

Với component nhận `modifier`, áp dụng nó vào thành phần gốc **một lần**. Tránh âm thầm đưa cùng Modifier vào nhiều con, vì `padding`, `clickable` hay `testTag` có thể bị áp dụng nhiều lần không mong muốn.

`Modifier` có thứ tự ảnh hưởng kết quả; nên thiết kế vùng bấm đủ lớn và dùng semantics phù hợp. Một slot có thể có chính hành vi `clickable` riêng, nên cân nhắc tránh các vùng chạm lồng nhau tạo tương tác khó dự đoán.

### 13.4. Hiệu năng không đến từ việc “làm mọi thứ thành slot”

Component dùng slot là một công cụ thiết kế API, không tự bảo đảm tăng hiệu năng. Các yếu tố đáng quan tâm hơn gồm:

- Tránh tính toán nặng trực tiếp trong composition.
- Dùng state bất biến và luồng dữ liệu rõ ràng.
- Cung cấp key ổn định cho item trong Lazy list.
- Hạn chế đọc state rộng hơn nơi cần thiết.
- Đo bằng công cụ profiling khi phát hiện vấn đề thực tế.

`remember`, `derivedStateOf` hay `key` hữu ích theo tình huống nhưng không nên thêm chỉ vì tưởng chúng luôn giảm recomposition. Với ứng dụng chuẩn bị phát hành Google Play, đo hiệu năng trên thiết bị thực tế quan trọng hơn suy đoán từ cấu trúc Composable.

## 14. Kiểm thử component và slot

Một component tốt cần dễ kiểm thử **đầu vào dẫn tới nội dung gì**, và **sự kiện được chuyển lên caller ra sao**.

### 14.1. Test nội dung slot tùy chỉnh

Ví dụ dùng Compose UI test với `createComposeRule`:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NotePanelTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun rendersTitleActionAndContentSlots() {
        rule.setContent {
            MaterialTheme {
                NotePanel(
                    title = "Đã ghim",
                    action = { Text("Xem tất cả") }
                ) {
                    Text("Ba ghi chú")
                }
            }
        }

        rule.onNodeWithText("Đã ghim").assertIsDisplayed()
        rule.onNodeWithText("Xem tất cả").assertIsDisplayed()
        rule.onNodeWithText("Ba ghi chú").assertIsDisplayed()
    }
}
```

Test này cần thư viện `androidx.compose.ui:ui-test-junit4` cùng cấu hình test phù hợp. Thông thường Compose UI test sẽ chạy dưới `androidTest` trên thiết bị hoặc emulator. Không cần tạo Room thật chỉ để xác minh `NotePanel` đặt đúng ba phần giao diện.

### 14.2. Test callback được chuyển lên caller

```kotlin
@Test
fun noteRowCallsOpenWithCorrectId() {
    var openedId: Long? = null

    rule.setContent {
        NoteRow(
            note = Note(
                id = 42L,
                title = "Compose",
                subtitle = "Slot và tham số",
                isSynced = true
            ),
            onOpen = { openedId = it }
        )
    }

    rule.onNodeWithText("Compose").performClick()
    assertEquals(42L, openedId)
}
```

Đoạn trên giả định được đặt trong cùng test class có `rule` và import `performClick`, `assertEquals`. Kiểm tra sự kiện cho thấy `NoteRow` truyền **đúng ID** mà không cần NavController hay database.

Nếu Semantics của node chưa thể click theo cấu trúc thực tế, test nên tìm node có hành vi click bằng tag hoặc semantics rõ ràng. Chỉ dựa vào text có thể gây nhầm nếu nhiều node hiển thị cùng nội dung.

### 14.3. Preview là cách rà soát bố cục, không thay thế test

```kotlin
@Preview(showBackground = true)
@Composable
private fun NotePanelPreview() {
    MaterialTheme {
        NotePanel(
            title = "Ghi chú",
            action = {
                TextButton(onClick = {}) {
                    Text("Xem tất cả")
                }
            }
        ) {
            Text("Dữ liệu mẫu trong Preview")
        }
    }
}
```

Preview cho phép kiểm tra diện mạo với dữ liệu mẫu. Nó không tự xác nhận callback đúng, navigation đúng hoặc tác vụ Room/WorkManager hoạt động. Những phần đó cần kiểm thử ở tầng tương ứng.

## 15. Bài thực hành: xây thẻ trạng thái đồng bộ có thể tái sử dụng

### Bối cảnh

Bạn phát triển ứng dụng ghi chú có Room để lưu offline và WorkManager xử lý đồng bộ khi có mạng. Ba màn hình cần hiển thị trạng thái:

| Màn hình | Tiêu đề | Nội dung | Hành động |
| --- | --- | --- | --- |
| Trang chủ | `"Chờ đồng bộ"` | `"Có 3 ghi chú chưa gửi"` | Nút `"Xem"` |
| Chi tiết ghi chú | `"Đã lưu trên thiết bị"` | `"Sẽ gửi khi có mạng"` | Không có nút |
| Lịch sử | `"Đồng bộ hoàn tất"` | `"Dữ liệu đã được cập nhật"` | Nút `"Chi tiết"` |

**Yêu cầu thực hiện:**

1. Viết một Composable `SyncStatusPanel` với `title: String`, `modifier: Modifier` có mặc định, slot `action` tùy chọn và slot `content` bắt buộc.
2. Dùng cùng `SyncStatusPanel` cho **cả ba màn hình** mà không nhân bản layout `Card`, `Column` hoặc `Row`.
3. Tạo callback `onShowPending: () -> Unit` và `onShowHistory: () -> Unit` ở màn hình sở hữu navigation; truyền chúng cho các nút phù hợp.
4. Đảm bảo component không gọi trực tiếp Room DAO hoặc WorkManager. Dữ liệu trạng thái đồng bộ phải do caller đưa vào.
5. Thêm `modifier = Modifier.fillMaxWidth()` ở nơi sử dụng.
6. Với màn hình Chi tiết, không truyền `action` và xác minh vẫn hiển thị đúng.
7. Dùng Preview để hiển thị ba trường hợp và Compose UI test kiểm tra tiêu đề, content slot, action slot.

### Gợi ý tự đối chiếu

<details>
<summary>Xem cách tổ chức một lời giải</summary>

```kotlin
@Composable
fun SyncStatusPanel(
    title: String,
    modifier: Modifier = Modifier,
    action: @Composable (() -> Unit)? = null,
    content: @Composable () -> Unit
) {
    NotePanel(
        title = title,
        modifier = modifier,
        action = action,
        content = content
    )
}
```

`SyncStatusPanel` trong lời giải này tái sử dụng trực tiếp `NotePanel` đã xây ở phần 6, tránh tạo khung Card lần nữa. Nếu thiết kế thực tế có quy ước riêng cho trạng thái đồng bộ (màu, icon, accessibility), bạn có thể mở rộng phần chung có mục đích rõ ràng.

Một caller:

```kotlin
SyncStatusPanel(
    title = "Chờ đồng bộ",
    modifier = Modifier.fillMaxWidth(),
    action = {
        TextButton(onClick = onShowPending) {
            Text("Xem")
        }
    }
) {
    Text("Có 3 ghi chú chưa gửi")
}
```

Trường hợp không có action:

```kotlin
SyncStatusPanel(
    title = "Đã lưu trên thiết bị",
    modifier = Modifier.fillMaxWidth()
) {
    Text("Sẽ gửi khi có mạng")
}
```

Với màn hình Lịch sử, chỉ thay tiêu đề, nội dung và lambda `onShowHistory`. Cả ba màn hình không phụ thuộc vào một bộ xử lý đồng bộ cụ thể. Khi WorkManager hoặc repository báo trạng thái mới qua ViewModel, caller cung cấp dữ liệu mới và Compose cập nhật component tương ứng.

</details>

### Câu hỏi mở rộng

1. Nếu nút action có thể là một biểu tượng, một TextButton hoặc hai nút khác nhau, tại sao slot `action` linh hoạt hơn tham số `buttonText`?
2. Nếu mọi thẻ luôn có một TextButton giống hệt nhau, có nên thay slot bằng tham số nhãn và callback để API đơn giản hơn không?
3. Nếu bạn phải hiển thị 200 mục đang chờ đồng bộ, có nên đặt mọi item vào một `Column` trong slot hay nên dùng `LazyColumn`? Giải thích theo chi phí bố cục và số phần tử hiển thị.
4. Nếu một slot tự gọi `WorkManager.enqueue(...)` trong lúc composition, lỗi hành vi nào có thể xảy ra khi recompose? Bạn sẽ chuyển hành động đó ra đâu?

## 16. Lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Sao chép ba Composable có cùng cấu trúc | Sửa spacing/màu phải đổi nhiều nơi | Tách khung chung thành component nhận tham số và slot |
| Dùng quá nhiều cờ `showX` để điều khiển layout | API khó đọc và khó mở rộng | Dùng slot khi cấu trúc con cần tùy chỉnh |
| Dùng `@Composable` cho callback `onClick` | Trộn trách nhiệm xử lý sự kiện và dựng UI | Giữ callback thường `() -> Unit` |
| Không cung cấp `Modifier` | Caller khó điều chỉnh kích thước, padding, test tag | Nhận `modifier: Modifier = Modifier` và áp dụng ở root |
| Truyền nguyên ViewModel vào component dùng chung | Preview/test khó cô lập; component phụ thuộc màn hình | Truyền dữ liệu nhỏ và callback |
| Tự lưu state nội bộ dù caller đã sở hữu state | Hai nguồn sự thật lệch nhau | Hoist `value` và `onValueChange` |
| Slot chứa side effect như gọi API trực tiếp | Có thể chạy nhiều lần theo recomposition | Đưa nghiệp vụ sang ViewModel/repository hoặc effect đúng vòng đời |
| Dùng `Column` cho danh sách dài | Dựng nhiều item không cần thiết | Dùng `LazyColumn` với khóa ổn định |
| Quên `innerPadding` của `Scaffold` | Nội dung có thể bị app bar che | Áp dụng padding được truyền vào content slot |
| Mặc định mọi slot là `RowScope` | Tăng ràng buộc API không cần thiết | Dùng scope receiver chỉ khi con cần API của cha |
| Slot có `replay` hoặc async state riêng mà caller không biết | UI khó dự đoán và mất tính dùng lại | Giữ luồng dữ liệu/trạng thái ở tầng sở hữu, chỉ đưa giá trị vào component |

## 17. Checklist khi thiết kế Composable dùng chung

- [ ] Đã xác định rõ phần bố cục **giống nhau** giữa các nơi sử dụng.
- [ ] Chọn tham số cho dữ liệu đơn giản, callback cho sự kiện và slot cho nội dung Compose thay đổi.
- [ ] Tham số và slot có tên phản ánh đúng ý nghĩa.
- [ ] Nhận `modifier: Modifier = Modifier` và áp dụng hợp lý trên phần tử gốc.
- [ ] Nội dung chính là tham số cuối để sử dụng trailing lambda.
- [ ] Slot tùy chọn có mặc định rõ ràng (`null` hoặc `{}`).
- [ ] Không ép caller truyền slot phức tạp khi chỉ cần một chuỗi.
- [ ] Chỉ dùng slot có `RowScope`/`ColumnScope` khi thật sự cần.
- [ ] State có một nơi sở hữu rõ ràng; UI chung không tự gọi DAO/WorkManager.
- [ ] Callback mô tả sự kiện, không được gọi trực tiếp mỗi lần composition.
- [ ] Side effect đặt trong ViewModel/repository hoặc effect phù hợp.
- [ ] Lazy list có key ổn định khi dữ liệu thay đổi vị trí.
- [ ] Kiểm tra cách hiển thị khi dữ liệu rỗng, loading và error.
- [ ] Có Preview và kiểm thử UI cho slot/callback quan trọng.
- [ ] Đánh giá accessibility và bố cục khi nội dung slot dài hoặc ngôn ngữ thay đổi.

## 18. Tài liệu chính thức để đọc thêm

- [Compose layout basics — Slot-based layouts](https://developer.android.com/develop/ui/compose/layouts/basics): pattern slot và ví dụ bố cục có nội dung do caller cung cấp.
- [State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quản lý state và state hoisting.
- [Where to hoist state](https://developer.android.com/develop/ui/compose/state-hoisting): xác định nơi sở hữu state phù hợp.
- [Modifiers in Compose](https://developer.android.com/develop/ui/compose/modifiers): xây dựng và áp dụng Modifier.
- [Scaffold in Compose](https://developer.android.com/develop/ui/compose/components/scaffold): các slot của Scaffold và `innerPadding`.
- [Lists in Compose](https://developer.android.com/develop/ui/compose/lists): `LazyColumn`, item key và trình bày danh sách.
- [Testing in Jetpack Compose](https://developer.android.com/develop/ui/compose/testing): kiểm thử Semantics, nội dung và tương tác.
- [Architecture in Compose](https://developer.android.com/develop/ui/compose/architecture): luồng dữ liệu một chiều và phân chia trách nhiệm UI.

**Ghi nhớ:** Tái sử dụng Compose hiệu quả bắt đầu bằng việc phân biệt **dữ liệu cần truyền qua tham số**, **sự kiện cần gửi qua callback** và **nội dung UI cần mở bằng slot**. Một component có API rõ ràng, Modifier hợp lý và state được sở hữu đúng nơi sẽ dễ kiểm thử, dễ tái sử dụng trên nhiều màn hình, đồng thời vẫn kết hợp tốt với ViewModel, Flow, Room và WorkManager mà không gắn chặt layout vào logic nghiệp vụ.
