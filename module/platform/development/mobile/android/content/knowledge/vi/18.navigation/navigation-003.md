# Hiển thị đích điều hướng theo ngăn xếp của Navigation 3 bằng NavDisplay

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng thường đi qua nhiều màn hình: danh sách ghi chú, chi tiết ghi chú, rồi màn hình chỉnh sửa. Khi mở màn hình mới, ứng dụng phải ghi nhớ **đã đi từ đâu đến**, để thao tác Back đưa người dùng về đúng nội dung trước đó.

**Navigation 3** là thư viện điều hướng hướng tới Compose với cách tiếp cận rõ ràng: **ứng dụng sở hữu trạng thái ngăn xếp (back stack)**; mỗi phần tử của ngăn xếp là một **khóa điều hướng (key)**; `entryProvider` chuyển khóa thành `NavEntry` chứa nội dung composable; và **`NavDisplay` hiển thị đích từ trạng thái đó**. Thay vì yêu cầu một đối tượng điều hướng riêng “giữ hộ” mọi trạng thái, bạn có thể quan sát trực tiếp việc thêm/xóa khóa khỏi danh sách có khả năng kích hoạt recomposition.

Bài thuộc chương **Điều hướng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Tình huống xuyên suốt là ứng dụng sổ tay: **Danh sách → Chi tiết → quay lại Danh sách**, sau đó mở rộng sang chỉnh sửa, ViewModel/Flow, Room, phục hồi trạng thái và thiết bị nhiều kích thước. Trọng tâm của bài là **`NavDisplay`**, không phải toàn bộ các tính năng Navigation 3.

> **Mốc phiên bản tham khảo, ngày 15/12/2026:** AndroidX Navigation 3 có bản ổn định **1.2.2** (18/11/2026), bên cạnh nhánh thử nghiệm **1.3.0-alpha06** (02/12/2026). Ví dụ dùng API của nhánh ổn định 1.2.x; trước khi đưa vào dự án thật, kiểm tra sự tương thích của Navigation 3, Compose, Kotlin Serialization và Lifecycle theo cấu hình hiện tại. Nguồn: [AndroidX Navigation 3 release notes](https://developer.android.com/jetpack/androidx/releases/navigation3).

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối liên hệ giữa **back stack**, **navigation key**, **NavEntry**, **entryProvider** và **NavDisplay**.
2. Tạo hai khóa `NotesListKey` và `NoteDetailsKey(noteId)`, đại diện cho danh sách và chi tiết.
3. Tạo một ngăn xếp có thể được quan sát và khôi phục bằng `rememberNavBackStack`.
4. Cấu hình `NavDisplay(backStack = ..., onBack = ..., entryProvider = ...)` để dựng đích tương ứng.
5. Thực hiện push/pop an toàn; không xóa khóa gốc một cách tùy tiện hoặc đẩy cùng đích liên tục vì bấm nhanh.
6. Truyền **ID ghi chú** qua key thay vì đưa cả đối tượng Room Entity hay bản nháp lớn vào ngăn xếp.
7. Phân biệt lưu **đường đi điều hướng** với lưu **dữ liệu ghi chú** và **state của từng đích**.
8. Biết vị trí tích hợp ViewModel/Flow, repository/Room và decorator cho ViewModel ở cấp `NavEntry`.
9. Viết kiểm thử cho chuỗi Danh sách → Chi tiết → Back, xoay màn hình, process death và tình huống đích không tồn tại.
10. Nêu được giới hạn của cách hiển thị mặc định một ngăn và vai trò của Scene/SceneStrategy trong bố cục thích ứng.

**Kiến thức trước bài:** Kotlin data class, `@Composable`, `remember`/state Compose, Material 3, coroutine/ViewModel cơ bản và khái niệm thao tác Back trên Android. Người học có thể chạy ví dụ tĩnh trước khi kết nối Room.

## 2. Từ màn hình đến ngăn xếp: mô hình tư duy

Giả sử người dùng vừa mở ứng dụng sổ tay. Lúc đầu chỉ có đích **Danh sách**:

```text
Back stack (đáy → đỉnh)
┌──────────────────┐
│ NotesListKey     │  ← đỉnh; NavDisplay hiển thị danh sách
└──────────────────┘
```

Người dùng chọn ghi chú `note-02`:

```text
┌────────────────────────────┐
│ NoteDetailsKey("note-02")  │  ← đỉnh; NavDisplay hiển thị chi tiết
├────────────────────────────┤
│ NotesListKey               │
└────────────────────────────┘
```

Người dùng nhấn Back:

```text
┌──────────────────┐
│ NotesListKey     │  ← trở về danh sách
└──────────────────┘
```

Mấu chốt là **back stack không chứa cả giao diện**. Nó chứa **key mô tả đích cần dựng**, ví dụ `NoteDetailsKey(noteId = "note-02")`.

| Khái niệm | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Navigation key | `NoteDetailsKey("note-02")` | Định danh loại đích và các tham số tối thiểu. |
| Back stack | `[NotesListKey, NoteDetailsKey("note-02")]` | Lưu thứ tự các đích người dùng đã đi qua. |
| Entry provider | `entry<NoteDetailsKey> { key -> ... }` | Ánh xạ mỗi key thành nội dung đích. |
| NavEntry | Một đối tượng gói key, nội dung composable và có thể có metadata. | Đại diện cho một đích có thể được hiển thị. |
| NavDisplay | `NavDisplay(backStack = ..., entryProvider = ...)` | Quan sát ngăn xếp, dựng các entry và phối hợp hiển thị/điều hướng Back. |
| Scene/SceneStrategy | Cách sắp xếp một hoặc nhiều entry. | Quyết định kiểu trình bày một ngăn, nhiều ngăn, overlay… khi được cấu hình. |

Trong cấu hình **mặc định một ngăn**, `NavDisplay` hiển thị entry ở **đỉnh** ngăn xếp. Bản ghi phía dưới vẫn là lịch sử điều hướng, nhưng không phải lúc nào cũng được vẽ đồng thời.

### 2.1. Sơ đồ luồng dữ liệu

```mermaid
flowchart TD
    A["Người dùng bấm Mở ghi chú"] --> B["backStack.add(NoteDetailsKey(id))"]
    B --> C["Back stack thay đổi (observable state)"]
    C --> D["NavDisplay quan sát danh sách key"]
    D --> E["entryProvider ánh xạ key → NavEntry"]
    E --> F["Dựng composable màn hình chi tiết"]
    F --> G["Người dùng Back"]
    G --> H["onBack: loại key đỉnh khi có thể"]
    H --> C
```

**Phân biệt trách nhiệm:** Trong Navigation 3, bạn **quyết định** thao tác push/pop và chính sách back stack; `NavDisplay` **phản ánh** trạng thái điều hướng thành giao diện. Không nên gọi hàm lưu Room chỉ vì `entryProvider` dựng lại composable.

## 3. Chuẩn bị dự án Navigation 3

Một dự án Compose có thể thêm hai artifact chính cho bài thực hành: **runtime** và **ui**.

Ví dụ Kotlin DSL ở module Android:

```kotlin
dependencies {
    implementation("androidx.navigation3:navigation3-runtime:1.2.2")
    implementation("androidx.navigation3:navigation3-ui:1.2.2")

    // Giữ các dependency Compose/Material 3,
    // Lifecycle và Kotlin Serialization phù hợp dự án.
}
```

Đây là **đoạn dependency minh họa**, không phải toàn bộ `build.gradle.kts`. Để dùng khóa `@Serializable` và `rememberNavBackStack`, dự án còn cần **Kotlin Serialization compiler plugin** và dependency serialization phù hợp cấu hình Kotlin/Gradle; bảo đảm repository Google Maven đã được thiết lập. Tránh trộn artifact `navigation3-runtime` ở nhánh ổn định với `navigation3-ui` ở nhánh alpha khác phiên bản.

Nếu đã dùng version catalog, có thể đặt phiên bản trong catalog và khai báo bằng alias; nội dung bài dùng tọa độ Maven trực tiếp để thấy rõ tên artifact.

### 3.1. Vì sao chọn 1.2.2?

Đây là bản ổn định được công bố tại mốc biên soạn, trong khi 1.3.0-alpha06 là bản thử nghiệm. Dùng nhánh ổn định làm bài thực hành giúp giảm khả năng API thay đổi giữa các bản alpha. Cấu hình còn phụ thuộc phiên bản Compose và compile SDK; luôn kiểm tra release notes nếu dự án chưa đáp ứng yêu cầu của thư viện.

**Không nhầm với Navigation Compose thế hệ trước:** `NavHost`, `NavController` và `NavGraph` thuộc mô hình Navigation 2. Bài này dùng các API `NavKey`, `rememberNavBackStack`, `entryProvider` và `NavDisplay` của **Navigation 3**. Không sao chép nguyên một hướng dẫn `NavHost` rồi đổi tên thành `NavDisplay`.

### 3.2. Những import cốt lõi

```kotlin
import androidx.navigation3.runtime.NavKey
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.ui.NavDisplay
import kotlinx.serialization.Serializable
```

Trong phần ví dụ danh sách còn dùng Compose runtime, Material 3 và foundation layout. Từng khối phía dưới ghi rõ các import quan trọng để bạn có thể ghép thành tệp Kotlin trong dự án Android đã cấu hình các dependency cần thiết.

## 4. Khai báo khóa điều hướng có kiểu dữ liệu

Với ứng dụng sổ tay, ta bắt đầu bằng hai đích:

- **`NotesListKey`**: không cần tham số, vì luôn là màn hình danh sách.
- **`NoteDetailsKey(noteId)`**: cần id ghi chú để tìm đúng bản ghi khi mở chi tiết.

```kotlin
import androidx.navigation3.runtime.NavKey
import kotlinx.serialization.Serializable

@Serializable
data object NotesListKey : NavKey

@Serializable
data class NoteDetailsKey(
    val noteId: String
) : NavKey
```

Hai điểm quan trọng:

1. `NavKey` là giao diện đánh dấu loại khóa điều hướng của Navigation 3.
2. `@Serializable` cho phép hệ thống serialization liên quan lưu/khôi phục khóa khi sử dụng `rememberNavBackStack`.

Không cần để key chứa `Context`, ViewModel, `NavController`, `Flow`, coroutine scope hoặc cả một đối tượng `NoteEntity`.

### 4.1. Vì sao truyền id thay vì nguyên ghi chú?

Giả sử một ghi chú có nội dung dài và tệp đính kèm. Nếu key giữ cả object ghi chú, bạn dễ gặp:

- Ngăn xếp lớn bất thường, gây tốn bộ nhớ hoặc làm khó việc lưu trạng thái.
- Object chứa kiểu không thể serialize.
- Dữ liệu trong key bị **cũ** khi Room thay đổi.
- Nguy cơ đưa thông tin nhạy cảm không cần thiết vào saved navigation state.
- Khó giải quyết khi ghi chú bị xóa/sửa ở màn hình khác.

Ngược lại, `NoteDetailsKey("note-02")` nhỏ, ổn định, dễ serialize và đủ để ViewModel/repository tải ghi chú tương ứng từ Room.

**Quy tắc thực hành:** Key mô tả **đích cần mở** và các tham số nhỏ, không đóng vai trò lưu trữ nội dung nghiệp vụ.

### 4.2. Key là dữ liệu, không phải tên lớp màn hình

Một key có thể tương ứng với một composable cụ thể, nhưng không bắt buộc tên key trùng tên hàm UI. Ví dụ, `NoteDetailsKey` có thể ánh xạ tới `NoteDetailsRoute` rồi `NoteDetailsContent`. Điều đó cho phép thay đổi UI mà không phải đổi hình dạng key đã dùng để điều hướng.

Khi thêm tham số mới vào key đã dùng trong saved state, cần cân nhắc tương thích serialization. Đối với key lưu qua process death, không nên thay đổi schema tùy tiện giữa các phiên bản ứng dụng.

## 5. Tạo ngăn xếp trạng thái có thể quan sát

Navigation 3 không bắt buộc bạn dùng một đối tượng controller đặc biệt cho trường hợp đơn giản. Cần một danh sách key có cơ chế state để `NavDisplay` nhận biết thay đổi.

Ví dụ tối thiểu không yêu cầu khôi phục tự động:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.remember

@Composable
fun BasicBackStackExample() {
    val backStack = remember {
        mutableStateListOf<Any>(NotesListKey)
    }

    // Chỉ minh họa danh sách key:
    // backStack.add(NoteDetailsKey("note-02"))
    // backStack.removeLastOrNull()
}
```

`mutableStateListOf` tạo một `SnapshotStateList`. Khi bạn thêm/xóa phần tử, Compose có thể quan sát thay đổi và cập nhật UI phụ thuộc danh sách.

**Một điểm dễ sai:** `remember { mutableListOf(...) }` chỉ nhớ danh sách thông thường; các thay đổi bên trong nó không có cơ chế snapshot state tương ứng để bảo đảm kích hoạt recomposition của `NavDisplay`. Hãy dùng một back stack có trạng thái quan sát được.

### 5.1. `rememberNavBackStack`: lựa chọn chính của bài

Với một ứng dụng cần khôi phục đường đi khi xoay màn hình và sau khi tiến trình bị hủy trong điều kiện saved state phù hợp, Navigation 3 cung cấp:

```kotlin
import androidx.navigation3.runtime.rememberNavBackStack

@Composable
fun RememberedStackExample() {
    val backStack = rememberNavBackStack(NotesListKey)

    // Kết quả là back stack chứa các NavKey,
    // ban đầu chỉ có NotesListKey.
}
```

`rememberNavBackStack` cung cấp back stack có khả năng lưu/khôi phục state theo cơ chế của Navigation 3 khi các khóa tuân thủ yêu cầu `NavKey` và `@Serializable`.

**Không đồng nhất “saved navigation state” với “database”:**

- Lưu back stack có thể khôi phục đích `NoteDetailsKey("note-02")`.
- Nội dung ghi chú đã lưu phải đến từ repository/Room.
- Bản nháp chưa lưu không tự trở thành dữ liệu bền vững chỉ vì key được serialize.
- Kết quả khôi phục còn phụ thuộc vòng đời, khả năng lưu saved state và điều kiện hệ thống; cần kiểm thử thay vì hứa mọi thao tác force-stop đều phục hồi giống nhau.

### 5.2. Ngăn xếp bắt đầu từ đâu?

Trong ví dụ, **khóa gốc** là `NotesListKey`. Ngăn xếp tối thiểu nên luôn chứa ít nhất một entry hợp lệ khi màn hình sổ tay còn hoạt động.

```text
Mới mở ứng dụng  : [NotesListKey]
Mở note-01       : [NotesListKey, NoteDetailsKey("note-01")]
Back             : [NotesListKey]
```

Đừng cho phép một callback Back xóa luôn key gốc rồi vẫn để `NavDisplay` xử lý danh sách rỗng nếu giao diện của bạn chưa có chính sách rõ cho trạng thái đó. Khi ở gốc, thường nên để điều hướng cấp Activity/hệ thống xử lý việc rời ứng dụng hoặc chuyển tới phần trước đó.

## 6. `entryProvider`: ánh xạ key thành `NavEntry`

`NavDisplay` không tự biết `NoteDetailsKey` nghĩa là màn hình nào. Nó cần một **entry provider**. Có hai dạng chính:

1. Hàm/lambda nhận một key và trả một `NavEntry`.
2. DSL `entryProvider { entry<RouteType> { ... } }`.

Bài dùng DSL để phân biệt từng đích rõ ràng.

```kotlin
entryProvider = entryProvider {
    entry<NotesListKey> {
        Text("Danh sách ghi chú")
    }

    entry<NoteDetailsKey> { key ->
        Text("Chi tiết ghi chú: " + key.noteId)
    }
}
```

Đây là **đoạn cấu hình cho tham số `entryProvider` của `NavDisplay`**, không phải một hàm Kotlin độc lập. Trong DSL:

- `entry<NotesListKey>` tương ứng key của danh sách.
- `entry<NoteDetailsKey>` nhận instance key, truy cập `key.noteId`.
- Mỗi nhánh cung cấp **nội dung composable** của một `NavEntry`.
- Nếu có một key không được provider xử lý, DSL mặc định có hành vi báo lỗi; nên khai báo đầy đủ các loại key thực sự có thể vào stack.

### 6.1. Dạng `when` cũng hợp lệ

```kotlin
import androidx.navigation3.runtime.NavEntry

entryProvider = { key ->
    when (key) {
        is NotesListKey -> NavEntry(key) {
            Text("Danh sách ghi chú")
        }

        is NoteDetailsKey -> NavEntry(key) {
            Text("Đang xem: " + key.noteId)
        }

        else -> error("Khóa điều hướng không hỗ trợ: " + key)
    }
}
```

Dạng `when` thể hiện trực tiếp thao tác **key → NavEntry**, dễ hiểu ở giai đoạn đầu; dạng DSL ngắn hơn và thuận tiện khi có nhiều loại route.

**Không nên** tự tạo một key thay thế không có trong stack để “che” lỗi mapping. Trong giai đoạn phát triển, lỗi key không xử lý cần được phát hiện rõ; trong sản phẩm, đặc biệt khi khôi phục saved state từ phiên bản cũ, phải có chiến lược migration/fallback được thiết kế có chủ ý.

### 6.2. `NavEntry` có thể mang metadata

Ngoài key và nội dung, `NavEntry` có thể mang metadata để `NavDisplay`/SceneStrategy sử dụng, ví dụ các yêu cầu hoạt ảnh hoặc cách trình bày.

Mẫu DSL minh họa:

```kotlin
entry<NoteDetailsKey>(
    metadata = mapOf("screenKind" to "note-detail")
) { key ->
    Text("Ghi chú: " + key.noteId)
}
```

Đây là metadata tùy chỉnh với key `screenKind` chỉ dùng để giải thích cấu trúc; nó **không tự kích hoạt hoạt ảnh hay chế độ hai ngăn**. Với animation hoặc SceneStrategy, cần sử dụng API/metadata contract mà Navigation 3 tương ứng nhận diện.

## 7. `NavDisplay`: thành phần hiển thị theo back stack

Phần quan trọng nhất:

```kotlin
NavDisplay(
    backStack = backStack,
    onBack = {
        if (backStack.size > 1) {
            backStack.removeLastOrNull()
        }
    },
    entryProvider = entryProvider {
        entry<NotesListKey> {
            Text("Danh sách")
        }

        entry<NoteDetailsKey> { key ->
            Text("Chi tiết " + key.noteId)
        }
    }
)
```

Tại đây:

1. `backStack` là danh sách key được nhớ/quan sát.
2. `NavDisplay` lấy key từ trạng thái để xác định nội dung.
3. `entryProvider` cung cấp `NavEntry` tương ứng.
4. `onBack` kết nối sự kiện Back tới **hành động cập nhật ngăn xếp**.
5. Với cấu hình mặc định một ngăn, entry trên đỉnh là màn hình chính đang hiển thị.

Chỉ truyền `backStack` mà không có provider hợp lệ sẽ không đủ thông tin để dựng màn hình. Chỉ khai báo `entryProvider` mà không cập nhật ngăn xếp thì nhấn nút mở chi tiết cũng không có tác dụng điều hướng.

### 7.1. `NavDisplay` có tự “push” key không?

Không. Trong mô hình cơ bản, bạn tự làm:

```kotlin
backStack.add(NoteDetailsKey(noteId = "note-02"))
```

Và khi cần quay lại:

```kotlin
if (backStack.size > 1) {
    backStack.removeLastOrNull()
}
```

Đây là điểm khác với cách tư duy chỉ gọi `navController.navigate(...)` trong Navigation 2: Navigation 3 làm việc trực tiếp với trạng thái điều hướng do ứng dụng quản lý.

### 7.2. `onBack` có cần thêm `BackHandler` riêng không?

Trong ví dụ một ngăn, `NavDisplay` đã có tham số `onBack` để phối hợp xử lý sự kiện Back. Không nên gắn thêm một `BackHandler` cạnh tranh cùng sự kiện mà không xác định phạm vi trách nhiệm, vì có thể gây pop hai lần hoặc khiến hành vi không nhất quán.

Nếu có hộp thoại xác nhận bản nháp chưa lưu hoặc hệ thống điều hướng lớn nhiều back stack, bạn cần tích hợp hành vi Back ở đúng tầng. Khi đó cần thiết kế rõ khi nào pop, khi nào chặn để hỏi xác nhận, và khi nào để hệ thống xử lý.

### 7.3. Back khi ở khóa gốc

Một callback an toàn cần tránh xóa phần tử duy nhất. Ví dụ đã kiểm tra `backStack.size > 1`. Khi ở gốc, xử lý Back thường thuộc điều hướng cấp cao hoặc Activity.

Không nên tuyên bố rằng callback `onBack` của `NavDisplay` sẽ tự động đóng ứng dụng theo đúng mọi tình huống; hành vi root Back phụ thuộc cách cấu hình điều hướng và hệ thống.

## 8. Ví dụ hoàn chỉnh: sổ tay có danh sách và chi tiết

Tạo dữ liệu nhỏ để học Navigation 3 trước khi nối Room:

```kotlin
data class NoteRow(
    val id: String,
    val title: String,
    val body: String
)

val sampleNotes = listOf(
    NoteRow(
        id = "note-01",
        title = "Kế hoạch học Compose",
        body = "Viết ứng dụng Android bằng Kotlin và Compose."
    ),
    NoteRow(
        id = "note-02",
        title = "Họp nhóm",
        body = "Kiểm tra danh sách, chi tiết và thao tác Back."
    ),
    NoteRow(
        id = "note-03",
        title = "Ghi chú ngoại tuyến",
        body = "Room giữ dữ liệu; WorkManager đồng bộ khi phù hợp."
    )
)
```

Những dữ liệu này chỉ để demo, không chứa thông tin riêng tư thật.

### 8.1. Màn hình danh sách

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesListContent(
    notes: List<NoteRow>,
    onOpenNote: (String) -> Unit
) {
    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Sổ tay",
            style = MaterialTheme.typography.headlineSmall
        )

        LazyColumn(
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(
                items = notes,
                key = { it.id }
            ) { note ->
                Card(
                    onClick = { onOpenNote(note.id) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = note.title,
                        modifier = Modifier.padding(16.dp)
                    )
                }
            }
        }
    }
}
```

`NotesListContent` không cần biết `NavDisplay` là gì. Nó chỉ phát sự kiện `onOpenNote(id)`. Vì vậy composable có thể được Preview hoặc test bằng callback giả.

### 8.2. Màn hình chi tiết

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteDetailsContent(
    note: NoteRow?,
    onBackToList: () -> Unit
) {
    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        TextButton(onClick = onBackToList) {
            Text("Quay lại danh sách")
        }

        if (note == null) {
            Text("Ghi chú không tồn tại hoặc đã bị xóa.")
        } else {
            Text(
                text = note.title,
                style = MaterialTheme.typography.headlineSmall
            )
            Text(note.body)
        }
    }
}
```

Hàm này chấp nhận `note: NoteRow?`. Khi một key hợp lệ trỏ tới id không có trong danh sách (ví dụ ghi chú bị xóa từ Room), UI có fallback rõ ràng thay vì dùng `!!` rồi crash.

### 8.3. Ghép thành màn hình điều hướng

Đây là đoạn **trung tâm** của bài:

```kotlin
import androidx.compose.runtime.Composable
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.ui.NavDisplay

@Composable
fun NotebookNavigation(
    notes: List<NoteRow> = sampleNotes
) {
    val backStack = rememberNavBackStack(NotesListKey)

    val goBack = {
        if (backStack.size > 1) {
            backStack.removeLastOrNull()
        }
    }

    NavDisplay(
        backStack = backStack,
        onBack = goBack,
        entryProvider = entryProvider {
            entry<NotesListKey> {
                NotesListContent(
                    notes = notes,
                    onOpenNote = { id ->
                        backStack.add(
                            NoteDetailsKey(noteId = id)
                        )
                    }
                )
            }

            entry<NoteDetailsKey> { key ->
                val note = notes.firstOrNull {
                    it.id == key.noteId
                }

                NoteDetailsContent(
                    note = note,
                    onBackToList = goBack
                )
            }
        }
    )
}
```

Kết hợp `NotesListKey`/`NoteDetailsKey` từ mục 4, `NoteRow`/`sampleNotes` và hai composable ở trên, bạn có một ví dụ Navigation 3 nhỏ với push/pop và ánh xạ đúng đích, sau khi dự án có đủ các dependency/configuration đã nêu.

### 8.4. Diễn biến thực tế

| Thời điểm | Thao tác | Back stack | `NavDisplay` hiển thị |
| --- | --- | --- | --- |
| T0 | Mở ứng dụng | `[NotesListKey]` | `NotesListContent` |
| T1 | Chọn `note-02` | `[NotesListKey, NoteDetailsKey("note-02")]` | `NoteDetailsContent` của note-02 |
| T2 | Nhấn nút quay lại | `[NotesListKey]` | `NotesListContent` |
| T3 | Chọn `note-01` | `[NotesListKey, NoteDetailsKey("note-01")]` | `NoteDetailsContent` của note-01 |
| T4 | Back hệ thống | `[NotesListKey]` | Danh sách ghi chú |

Trong ví dụ, cùng danh sách `notes` được truyền cho hai đích. Khi chuyển sang Room, danh sách có thể cập nhật từ Flow, nhưng **quy tắc biến đổi key thành màn hình không cần thay đổi**.

## 9. Đọc `NavDisplay` theo từng tham số

Hãy xem lại lời gọi:

```kotlin
NavDisplay(
    backStack = backStack,
    onBack = goBack,
    entryProvider = entryProvider {
        entry<NotesListKey> { /* nội dung danh sách */ }
        entry<NoteDetailsKey> { key ->
            /* nội dung chi tiết theo key.noteId */
        }
    }
)
```

### 9.1. `backStack`: nguồn sự thật điều hướng

Đây là dữ liệu quyết định người dùng đang ở đích nào và có thể quay lại đâu. Nếu bạn đưa ra màn hình chi tiết bằng một Boolean `showDetails` riêng, nhưng back stack vẫn là `[NotesListKey]`, bạn sẽ có **hai nguồn sự thật không đồng bộ**.

Với mô hình này, tránh:

```kotlin
var showDetails by remember { mutableStateOf(false) }
// Đồng thời dùng backStack chứa NoteDetailsKey nhưng
// lại render chi tiết theo showDetails: dễ mâu thuẫn.
```

Hãy để `NavDisplay` quyết định đích dựa trên key và provider.

### 9.2. `entryProvider`: nơi nối key và composable

Provider không nên thực hiện logic nặng:

- Không khởi tạo Room database ở mỗi lần dựng entry.
- Không gửi network request trực tiếp trong thân mapping chỉ vì recomposition.
- Không sinh ngẫu nhiên id ghi chú mỗi khi composable được vẽ.
- Không giấu tác dụng phụ như lưu dữ liệu hoặc gửi analytics mà không kiểm soát lifecycle.

Provider là nơi **cung cấp nội dung đích** và truyền dependency/callback phù hợp. Logic tải/lưu dữ liệu thuộc ViewModel/repository với scope rõ ràng.

### 9.3. `onBack`: cập nhật stack thay vì vẽ màn hình thủ công

Hàm Back không cần “gọi lại màn hình trước”. Nó chỉ cập nhật state:

```kotlin
val goBack = {
    if (backStack.size > 1) {
        backStack.removeLastOrNull()
    }
}
```

Sau khi pop, `NavDisplay` tự dựng entry mới ở đỉnh. Nếu màn hình danh sách có state được lưu theo entry, cơ chế decorator/scoping phù hợp có thể giúp khôi phục state của nó. Không nên tự viết `setContent { NotesListContent(...) }` trong callback Back.

### 9.4. `NavDisplay` không phải `NavHost`

| Navigation Compose thế hệ trước | Navigation 3 |
| --- | --- |
| `NavController` thường điều phối back stack và các lệnh `navigate/popBackStack`. | Ứng dụng tự quản lý back stack key bằng state. |
| `NavHost` render các destinations được khai báo trong graph. | `NavDisplay` render các `NavEntry` do `entryProvider` cung cấp. |
| Route có thể được khai báo theo graph/typed destinations tùy API. | Key là dữ liệu thuần, thường `NavKey` có `@Serializable`. |
| Back stack và lifecycle được điều phối qua Navigation controller. | Bạn cần thiết kế cách push/pop, scoping và persistence phù hợp với Navigation 3. |

Đây là khác biệt về **mô hình lập trình**, không phải kết luận một thư viện hoàn toàn thay thế mọi ứng dụng dùng Navigation 2 mà không cần migration.

## 10. Mở rộng thêm màn hình chỉnh sửa

Khi sổ tay có ba đích, mở ghi chú rồi nhấn “Sửa” tạo lịch sử:

```text
[NotesListKey,
 NoteDetailsKey("note-02"),
 NoteEditKey("note-02")]
```

Thêm key:

```kotlin
@Serializable
data class NoteEditKey(
    val noteId: String
) : NavKey
```

Trong `entryProvider` của `NavDisplay`, bổ sung nhánh:

```kotlin
entry<NoteEditKey> { key ->
    NoteEditorRoute(
        noteId = key.noteId,
        onFinished = {
            if (backStack.size > 1) {
                backStack.removeLastOrNull()
            }
        }
    )
}
```

**Đây là đoạn mở rộng mang tính tích hợp**, giả định dự án đã có `NoteEditorRoute`. Không nên hiểu `onFinished` mặc nhiên tương đương “đã lưu”. Nếu người dùng nhấn Lưu trong Editor:

1. ViewModel kiểm tra tiêu đề và nội dung.
2. Repository ghi Room thành công.
3. UI nhận trạng thái hoàn tất hoặc sự kiện điều hướng thích hợp.
4. Sau đó mới gọi callback pop để trở về chi tiết.

Nếu Room save thất bại, **giữ màn hình chỉnh sửa** và nội dung bản nháp, hiển thị lỗi; không tự pop chỉ vì nút Lưu được bấm.

### 10.1. Back từ màn hình chỉnh sửa

Với ba key, Back loại `NoteEditKey` và trở về `NoteDetailsKey`. Back tiếp theo loại `NoteDetailsKey` và về `NotesListKey`.

| Trước Back | Sau Back |
| --- | --- |
| `[List, Details, Edit]` | `[List, Details]` |
| `[List, Details]` | `[List]` |
| `[List]` | Không tự pop thêm trong màn hình sổ tay. |

Với dữ liệu chưa lưu, Back có thể cần hộp thoại xác nhận. Đừng để một `BackHandler` ở Editor và callback `onBack` của `NavDisplay` cùng loại key hai lần. Cần một điểm điều phối rõ ràng để chặn hoặc tiếp tục pop sau khi người dùng xác nhận.

### 10.2. Đừng đẩy trùng vì nhấn nhanh

Người dùng có thể bấm nút hai lần trong lúc chuyển cảnh. Nếu gọi `backStack.add(NoteDetailsKey(id))` hai lần, bạn có thể nhận:

```text
[List, Details("note-02"), Details("note-02")]
```

Lúc này Back lần đầu có thể vẫn hiển thị cùng một ghi chú, khiến người dùng tưởng nút Back bị hỏng. Một cách đơn giản là chỉ push khi thao tác xuất phát từ màn hình đang ở đỉnh phù hợp:

```kotlin
onOpenNote = { id ->
    if (backStack.lastOrNull() == NotesListKey) {
        backStack.add(NoteDetailsKey(id))
    }
}
```

Với animation/lifecycle phức tạp, tài liệu Navigation 3 còn minh họa dùng `dropUnlessResumed { ... }` để bỏ qua thao tác điều hướng nếu đích phát sự kiện chưa ở trạng thái `RESUMED`. Cơ chế này hỗ trợ giảm lệnh điều hướng được bấm trong giai đoạn chuyển cảnh, nhưng **không thay thế** việc quản lý trạng thái nghiệp vụ và chính sách trùng đích.

## 11. Khôi phục ngăn xếp, giữ state và process death

Ba loại trạng thái liên quan nhưng khác nhau:

| Loại state | Ví dụ | Cách quản lý thích hợp |
| --- | --- | --- |
| **Điều hướng** | `[List, Details("note-02")]` | `rememberNavBackStack` hoặc cơ chế save/restore back stack do app thiết kế. |
| **UI của từng đích** | Vị trí cuộn danh sách, tab đã chọn, trạng thái UI nhỏ. | `rememberSaveable`/state holder/decorator, ViewModel có scope phù hợp. |
| **Dữ liệu nghiệp vụ** | Nội dung ghi chú, bản nháp cần bảo toàn, trạng thái đồng bộ. | Repository/Room; cơ chế lưu bản nháp và đồng bộ riêng. |

`rememberNavBackStack` hỗ trợ lưu và phục hồi **đường đi** qua cấu hình và process death theo cơ chế saved state, khi các key serialize được. Nó **không tự lưu** toàn bộ dữ liệu của mỗi màn hình và không thay thế Room.

Ví dụ khi người dùng đang ở chi tiết `note-02`:

1. Back stack chứa `NoteDetailsKey("note-02")`.
2. Tiến trình bị hệ thống hủy sau khi có saved state phù hợp.
3. Khi Activity được tạo lại, hệ thống có thể khôi phục stack để `NavDisplay` dựng lại đích chi tiết.
4. ViewModel/repository tải lại ghi chú theo `noteId` từ Room.
5. Nếu ghi chú đã bị xóa, UI hiển thị fallback thay vì crash.

### 11.1. `rememberNavBackStack` khác `remember { mutableStateListOf }`

```kotlin
// Back stack observable, nhưng không tự có cơ chế
// khôi phục saveable tương đương rememberNavBackStack:
val temporaryStack = remember {
    mutableStateListOf<Any>(NotesListKey)
}

// Phù hợp hơn khi muốn khôi phục key sau recreation:
val savedStack = rememberNavBackStack(NotesListKey)
```

Đây là sự khác biệt giữa **khả năng quan sát thay đổi** và **khả năng lưu/khôi phục qua lifecycle**.

### 11.2. `@Serializable` không làm Room tự lưu nội dung

Một `NoteDetailsKey(noteId)` serialize được không đồng nghĩa `NoteEntity` được ghi xuống database. Việc lưu ghi chú phải xảy ra qua DAO/repository một cách tường minh.

Ngược lại, dữ liệu đã commit vào Room có thể tồn tại ngay cả khi back stack khởi động lại từ màn hình gốc; người dùng vẫn có thể mở lại ghi chú.

### 11.3. Đừng xem force-stop là cùng một test với process death

Trong Android, thao tác `force-stop` bằng hệ thống/ADB có hậu quả khác việc tiến trình bị thu hồi ở nền và được tái tạo từ saved state. Không dùng một ca force-stop đơn lẻ để kết luận `rememberNavBackStack` có hoặc không hỗ trợ phục hồi theo mọi vòng đời.

Nên kiểm thử xoay màn hình, đưa ứng dụng vào nền rồi mô phỏng system process death bằng công cụ phù hợp, khởi động lại qua đường đi thực tế, và phân biệt **back stack** với **dữ liệu Room**.

## 12. Giữ state theo từng `NavEntry`: decorator và ViewModel

Trong ứng dụng đơn giản, nội dung màn hình có thể được dựng từ các tham số. Với màn hình thực tế có ViewModel, bạn cần quyết định **ViewModel sống trong phạm vi nào**:

- Phạm vi Activity: tồn tại khi màn hình đích bị pop nếu Activity vẫn sống, trừ khi bạn quản lý riêng.
- Phạm vi `NavEntry`: gắn vòng đời ViewModel với một entry trong back stack; khi entry bị loại, tài nguyên có thể được dọn đúng scope.

Navigation 3 có cơ chế **`NavEntryDecorator`** để bọc nội dung mỗi entry và cung cấp dependency/state holder tương ứng.

Theo tài liệu Android, nếu muốn ViewModel theo từng entry, có thể dùng thư viện tích hợp:

```kotlin
// Dependency bổ sung ở module Android:
// implementation("androidx.lifecycle:lifecycle-viewmodel-navigation3:<compatible-version>")
```

Phiên bản Lifecycle phải tương thích với dự án; ở đây giữ placeholder nhằm tránh khẳng định sai một số phiên bản cụ thể của artifact Lifecycle.

Cấu hình minh họa trong `NavDisplay`:

```kotlin
import androidx.navigation3.runtime.rememberSaveableStateHolderNavEntryDecorator
import androidx.lifecycle.viewmodel.navigation3.rememberViewModelStoreNavEntryDecorator

NavDisplay(
    backStack = backStack,
    onBack = goBack,
    entryDecorators = listOf(
        rememberSaveableStateHolderNavEntryDecorator(),
        rememberViewModelStoreNavEntryDecorator()
    ),
    entryProvider = entryProvider {
        // Các entry của sổ tay...
    }
)
```

Trong ví dụ này, khi bạn dùng `viewModel()` **bên trong nội dung entry**, decorator giúp cấp `ViewModelStoreOwner` theo entry. Khi entry bị pop khỏi back stack, ViewModel có thể được clear theo lifecycle thích hợp.

**Nếu bạn tự khai báo `entryDecorators`, hãy giữ decorator hỗ trợ `SaveableStateHolder` ở đầu danh sách**, trừ khi một decorator khác cung cấp `SaveableStateProvider` tương ứng. Điều này giúp `rememberSaveable` trong nội dung entry hoạt động đúng với cơ chế lưu trạng thái dự kiến.

### 12.1. Có phải mọi ViewModel đều nên theo entry?

Không nhất thiết. Có dữ liệu dùng chung nhiều đích, ví dụ tài khoản đăng nhập, danh sách ghi chú hoặc state đồng bộ, thuộc scope rộng hơn. Một Editor ViewModel có thể nên theo entry, còn repository là singleton app-scoped.

Cần xác định:

- Dữ liệu thuộc một đích hay toàn ứng dụng?
- Khi pop đích, state nào nên bị loại?
- Nếu vào lại cùng route, có nên dùng ViewModel cũ không?
- Có nhiều entry cùng loại nhưng với id khác nhau không?
- Khi xảy ra process death, phần nào phục hồi từ SavedStateHandle, phần nào tải lại Room?

Tránh tự động tạo một ViewModel Activity-scoped duy nhất cho mọi ghi chú mà không cân nhắc nội dung bị trộn giữa `note-01` và `note-02`.

### 12.2. Đừng giữ Activity hoặc NavDisplay trong ViewModel

Navigation state nằm ở lớp điều hướng thích hợp; ViewModel không cần giữ `Activity` hoặc tham chiếu composable `NavDisplay`.

Một route thường có dạng:

```kotlin
@Composable
fun NoteDetailsRoute(
    noteId: String,
    onEdit: () -> Unit,
    onBack: () -> Unit,
    viewModel: NoteDetailsViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteDetailsContent(
        note = state.note,
        onBackToList = onBack
    )

    // Khi cần, một nút "Sửa" có thể gọi onEdit.
}
```

Đây là **đoạn tích hợp giả định** đã có `NoteDetailsViewModel`, `uiState` và dữ liệu tương thích. `NavDisplay`/entryProvider truyền `noteId` và callback; ViewModel nhận id theo factory/SavedStateHandle phù hợp. Tránh để ViewModel trực tiếp điều khiển toàn bộ cây composable.

## 13. Kết nối Navigation 3 với Room và Flow

Khi dữ liệu còn trong danh sách mẫu, `NoteDetailsContent` có thể tra cứu bằng `notes.firstOrNull`. Ứng dụng thật nên lấy ghi chú từ repository.

### 13.1. Repository hợp đồng không chứa Navigation

```kotlin
data class Note(
    val id: String,
    val title: String,
    val body: String
)

interface NotesRepository {
    fun observeNote(id: String): Flow<Note?>
    fun observeAll(): Flow<List<Note>>
    suspend fun upsert(note: Note)
}
```

Cần import `kotlinx.coroutines.flow.Flow`. Domain/repository không cần import `NavDisplay`, `NavKey`, `NavEntry` hay biết back stack đang có mấy phần tử.

### 13.2. ViewModel tải dữ liệu theo `noteId`

Một ViewModel có thể nhận `noteId` từ factory hoặc SavedStateHandle, gọi `repository.observeNote(noteId)` và đưa dữ liệu ra `StateFlow`. UI thu thập bằng `collectAsStateWithLifecycle`.

```mermaid
flowchart LR
    K["NoteDetailsKey(noteId)"] --> E["entry<NoteDetailsKey>"]
    E --> V["NoteDetailsRoute / ViewModel"]
    V --> R["NotesRepository.observeNote(id)"]
    R --> DB[("Room")]
    DB --> R
    R --> V
    V --> UI["NoteDetailsContent"]
```

Nếu Room phát `null` vì ghi chú đã bị xóa, UI hiển thị “Ghi chú không còn tồn tại”; tránh crash hoặc tự sinh ghi chú rỗng làm người dùng tưởng dữ liệu đã bị mất.

### 13.3. Đi từ Navigation tới lưu dữ liệu

Khi mở Editor:

1. Push `NoteEditKey(noteId)` vào stack.
2. Editor ViewModel nhận id và tải dữ liệu từ Room.
3. Người dùng chỉnh sửa; state của form nằm ở ViewModel/draft state.
4. Khi bấm Lưu, ViewModel validate rồi gọi repository.
5. Chỉ sau khi Room ghi thành công, app có thể báo “Đã lưu trên thiết bị” và điều hướng về Details theo UX đã chọn.
6. Nếu ứng dụng đồng bộ lên server, quy trình WorkManager là trách nhiệm khác.

**Không truyền một `RoomDatabase` trong navigation key** và không gửi công việc WorkManager từ thân `entryProvider` mỗi lần tái dựng.

### 13.4. Lưu cục bộ không phải đồng bộ máy chủ

Sổ tay offline-first có thể ghi Room khi mất mạng. Đích đang mở không thay đổi ý nghĩa của hành động Lưu:

- `Room upsert` hoàn tất: dữ liệu lưu cục bộ.
- Chưa có mạng hoặc worker chưa chạy: đồng bộ chờ.
- Server xác nhận phiên bản dữ liệu: mới có thể kết luận đã đồng bộ.

Việc pop một `NavEntry` hoặc mở đích khác **không tự hủy hay hoàn tất** một công việc đồng bộ bền vững đã được lên lịch hợp lệ. Ngược lại, không dùng `NavDisplay` để thay thế quản lý công việc nền.

## 14. Bố cục thích ứng: từ một ngăn đến nhiều ngăn

Mặc định, `NavDisplay` hoạt động như **single-pane**: entry trên đỉnh back stack được hiển thị. Đây là mô hình đơn giản nhất cho điện thoại.

Với tablet hoặc cửa sổ rộng, sản phẩm có thể muốn hiển thị:

- Danh sách ghi chú ở ngăn trái.
- Chi tiết ghi chú ở ngăn phải.
- Có thể thêm lớp phủ thoại/đăng nhập tùy tình huống.

Navigation 3 hỗ trợ **Scene** và **SceneStrategy** để chọn cách trình bày entry. `NavDisplay` có thể sử dụng các chiến lược được cấu hình; nếu không có scene phù hợp, nó quay về chiến lược một ngăn mặc định theo cơ chế thư viện.

```mermaid
flowchart TD
    B["Back stack chứa NavEntry"] --> N["NavDisplay"]
    N --> S["SceneStrategy được cấu hình"]
    S --> C{"Có chiến lược áp dụng?"}
    C -- "Có" --> M["Scene tương ứng: nhiều ngăn / overlay"]
    C -- "Không" --> O["SinglePaneSceneStrategy mặc định"]
```

**Quan trọng:** Chỉ tăng chiều rộng cửa sổ **không tự biến** một `NavDisplay` chỉ cấu hình mặc định thành màn hình hai ngăn. Bạn cần chiến lược Scene phù hợp hoặc tổ chức layout/điều hướng thích ứng theo hướng dẫn Material 3 Adaptive cho phiên bản thư viện đang dùng.

### 14.1. Vì sao không gắn `isTablet` trực tiếp vào key?

Một tablet bị thu nhỏ cửa sổ trong multi-window có thể không còn đủ chỗ hiển thị hai ngăn. Key nên mô tả **đích logic**, không cố định bố cục vật lý. Scene/layout quyết định số ngăn theo diện tích khả dụng, bao gồm cả trường hợp foldable và bàn phím.

`NoteDetailsKey("note-02")` nên được giữ khi cửa sổ chuyển rộng/hẹp; chỉ cách hiển thị thay đổi.

### 14.2. Back trong multi-pane cần chính sách cụ thể

Khi hai entry hiển thị đồng thời, người dùng có thể đã có danh sách và chi tiết trước mắt. Back không nhất thiết tương đương với việc “đóng hẳn màn hình” theo cách nhìn một ngăn. Scene/navigator phù hợp cần quyết định phản hồi để nhất quán với trạng thái lựa chọn.

Trong bài, code vẫn dùng **single-pane mặc định** để hiểu cơ chế `NavDisplay`. Không tự thêm hai `NavDisplay` mỗi cái giữ một back stack khác nhau chỉ để giả lập hai ngăn mà không có thiết kế rõ về navigation state.

## 15. Chuyển cảnh và predictive Back: vai trò của `NavDisplay`

`NavDisplay` cũng điều phối các chuyển cảnh giữa entry theo cấu hình. Navigation 3 có các tham số định hướng:

| Tham số | Vai trò |
| --- | --- |
| `transitionSpec` | Chuyển tiếp khi đi tới đích mới, ví dụ push entry. |
| `popTransitionSpec` | Chuyển tiếp khi quay lại, ví dụ pop entry. |
| `predictivePopTransitionSpec` | Chuyển tiếp cho thao tác predictive Back khi được hỗ trợ. |

Tài liệu chính thức có các recipe về animation và scene metadata. Bài không ép mọi dự án dùng một hoạt ảnh cụ thể vì còn phải cân nhắc khả năng tiếp cận, giảm chuyển động và các API/phiên bản đang sử dụng.

### 15.1. Vì sao phải để `NavDisplay` quyết định scene/transition?

Nếu bạn tự dựng một `AnimatedContent` lớn bên ngoài `NavDisplay` nhưng cũng để `NavDisplay` chạy animation riêng, có thể tạo chuyển động chồng nhau hoặc sai hướng. Thư viện cung cấp chỗ cấu hình chuyển tiếp theo trạng thái điều hướng để quản lý nhất quán.

### 15.2. Lifecycle của entry khi chuyển cảnh

Một entry có thể còn được vẽ **trong thời gian animation thoát** ngay sau khi key bị pop. Điều đó không có nghĩa entry vẫn là màn hình đang hoạt động theo lifecycle; Navigation 3 quản lý lifecycle của entry/scene để hạn chế hoạt động khi chúng không còn ở vị trí phù hợp.

Vì vậy:

- Không dựa vào việc composable còn hiển thị một khung hình để khởi động công việc mới.
- Thu thập Flow bằng API có nhận biết lifecycle.
- Không khởi chạy ghi database trực tiếp trong quá trình render.
- Tránh click lặp trong lúc chuyển cảnh.

### 15.3. Back bị hủy giữa chừng

Với predictive Back, người dùng có thể bắt đầu cử chỉ rồi hủy. Trong tình huống đó, không nên tự pop key **ngay khi chạm mép màn hình**. Việc hoàn tất pop phải gắn với sự kiện Back thực sự hoàn tất theo API tương ứng của Navigation 3.

Với ví dụ cơ bản, sử dụng `onBack` của `NavDisplay` như tài liệu hướng dẫn, không tự xử lý touch gesture để remove key.

## 16. Deep link và kết quả trả về: phạm vi mở rộng

Khi ứng dụng lớn hơn, có hai tình huống:

1. Một liên kết mở trực tiếp `NoteDetailsKey("note-02")`.
2. Một màn hình chọn tệp/nhãn trả dữ liệu về màn hình trước.

Navigation 3 có các API deep link và result ở các bản mới, nhưng chúng **không tự được cấu hình chỉ vì bạn dùng `NavDisplay`**.

### 16.1. Với deep link

Ứng dụng phải xác định:

- URI có hợp lệ và có thuộc phạm vi app xử lý không?
- ID ghi chú có tồn tại hoặc người dùng có quyền truy cập không?
- Khi mở trực tiếp vào detail, back stack cần có dạng nào để Back hợp lý?
- Nếu không thể tải note, cần màn hình lỗi/fallback ra sao?

Một lựa chọn minh họa cho đường đi là xây stack:

```text
[NotesListKey, NoteDetailsKey("note-02")]
```

thay vì chỉ có `[NoteDetailsKey("note-02")]` nếu trải nghiệm muốn người dùng Back về danh sách. Đây là **quyết định sản phẩm**, không phải quy tắc áp dụng cho mọi deep link. Các API deep-link matcher và back-stack matching trong Navigation 3 có thể hỗ trợ thiết kế nâng cao; kiểm tra tài liệu cho phiên bản bạn đang dùng.

### 16.2. Với kết quả trả về

Từ Navigation 3 1.2, thư viện có các thành phần hướng tới việc gửi kết quả giữa entries như `ResultEventBus` và decorator đi kèm. Tuy nhiên, **event bus trong bộ nhớ không tự là bộ lưu bền vững qua process death**.

Nếu kết quả ảnh hưởng dữ liệu cần giữ (ví dụ tệp đính kèm đã chọn hoặc nội dung ghi chú), hãy đưa nó vào ViewModel/SavedStateHandle/Room phù hợp; không mặc định nó còn sau khi tiến trình bị hủy.

Mục tiêu của bài vẫn là hiểu `NavDisplay` và back stack. Hãy chỉ thêm deep link/result sau khi đã kiểm thử chính xác các thao tác push/pop cơ bản.

## 17. Kiểm thử hành vi Navigation 3

Một màn hình có thể đẹp trong Preview nhưng đường Back sai. Cần kiểm tra **cả UI lẫn trạng thái ngăn xếp**.

| Ca | Thao tác | Back stack mong đợi | Giao diện mong đợi |
| --- | --- | --- | --- |
| N1 | Mở ứng dụng lần đầu. | `[List]` | Danh sách ghi chú. |
| N2 | Chọn `note-02`. | `[List, Details("note-02")]` | Chi tiết note-02. |
| N3 | Nhấn Back từ note-02. | `[List]` | Danh sách. |
| N4 | Chọn note-01 sau khi quay lại. | `[List, Details("note-01")]` | Chi tiết note-01. |
| N5 | Nhấn Back khi đang ở root. | Giữ `[List]` trong ví dụ. | Không lỗi vì stack rỗng; cấp cao xử lý Back. |
| N6 | Nhấn mở note-02 rất nhanh nhiều lần. | Không push trùng ngoài ý muốn. | Back không dừng ở cùng chi tiết lặp lại. |
| N7 | Gửi key có id không tồn tại. | `[List, Details("missing")]` nếu đã push. | Thông báo không tìm thấy, không crash. |
| N8 | Xoay màn hình khi đang ở detail. | Khôi phục route tương ứng khi saved state hợp lệ. | Chi tiết đúng id. |
| N9 | Hủy tiến trình ở nền rồi khôi phục. | Stack được restore theo khả năng hệ thống. | UI tải lại dữ liệu từ repository/Room. |
| N10 | Mở Editor, lưu thất bại. | Giữ key Editor. | Hiển thị lỗi và dữ liệu chưa lưu. |
| N11 | Editor lưu Room thành công. | Theo UX, có thể pop về Details. | Detail đọc nội dung mới. |
| N12 | Resize tablet → cửa sổ hẹp. | Key logic vẫn đúng. | Layout chuyển thích ứng nếu đã cấu hình Scene/layout. |
| N13 | Giao diện chỉ có `NavDisplay` mặc định. | Stack hợp lệ. | Không tự giả định có hai pane trên tablet. |
| N14 | Gửi một key chưa map trong DSL. | Phát hiện lỗi mapping. | Không im lặng hiển thị đích khác. |

### 17.1. Tách kiểm thử logic push/pop

Có thể viết một hàm Kotlin thuần mô phỏng quy tắc “không pop root” để kiểm tra quyết định điều hướng độc lập với UI.

```kotlin
fun <T> popWhenPossible(
    stack: MutableList<T>
): Boolean {
    if (stack.size <= 1) return false

    stack.removeAt(stack.lastIndex)
    return true
}
```

Ví dụ JUnit:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class StackPolicyTest {

    @Test
    fun popFromDetailReturnsToList() {
        val stack = mutableListOf(
            NotesListKey,
            NoteDetailsKey("note-02")
        )

        assertTrue(popWhenPossible(stack))
        assertEquals(listOf(NotesListKey), stack)
    }

    @Test
    fun rootCannotBePopped() {
        val stack = mutableListOf(NotesListKey)

        assertFalse(popWhenPossible(stack))
        assertEquals(listOf(NotesListKey), stack)
    }
}
```

Các test này kiểm tra **quy tắc thao tác danh sách**, không chứng minh `NavDisplay` đã render đúng, animation đúng hoặc Android Back hoạt động đúng. Chúng hữu ích vì giúp bạn tách lỗi policy khỏi lỗi UI.

### 17.2. Compose UI test

Ở tầng UI, kiểm tra:

1. Có mục ghi chú `note-02` trong danh sách.
2. Nhấn mục đó.
3. Tiêu đề chi tiết “Họp nhóm” xuất hiện.
4. Bấm “Quay lại danh sách”.
5. Danh sách xuất hiện lại.
6. Khi quay lại từ detail, item trước đó có thể tiếp tục được chọn/tìm thấy theo UX đã chọn.

Nếu dùng test tags cho các màn hình và nút quan trọng, test có thể ổn định hơn. Cần tạo Activity/Compose Test Rule có cấu hình phù hợp thư viện; đừng dựa hoàn toàn vào tọa độ pixel.

### 17.3. Kiểm tra process death và Room

Một bài thử đầy đủ nên có hai phần riêng:

- **Navigation restoration:** sau khi hệ thống phục hồi Activity, xem key được khôi phục có phải `NoteDetailsKey("note-02")` không.
- **Data persistence:** sau khi đóng rồi mở lại app, bản ghi `note-02` đã commit vào Room còn đọc được không.

Nếu back stack quay về danh sách nhưng ghi chú Room vẫn còn, đó là lỗi/khác biệt ở điều hướng, **không phải mất dữ liệu**. Nếu stack khôi phục detail nhưng ghi chú đã bị xóa ở nguồn, UI cần fallback.

### 17.4. Đừng chỉ dựa vào Preview

Preview có thể dựng `NotesListContent` hoặc `NoteDetailsContent` với dữ liệu mẫu, nhưng không thay thế việc chạy luồng push/pop trên runtime, thay đổi cấu hình, gesture Back, bàn phím hoặc accessibility. Những thao tác này cần chạy trên emulator/thiết bị.

## 18. Lỗi thường gặp với `NavDisplay`

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Nhấn vào ghi chú nhưng vẫn ở danh sách. | Thay đổi một `MutableList` không quan sát được hoặc chưa thêm key. | Dùng `SnapshotStateList`/`rememberNavBackStack` và `backStack.add(...)`. |
| `NavDisplay` báo không biết đích. | `entryProvider` thiếu loại key. | Khai báo nhánh `entry<...>` tương ứng, xem lại kiểu dữ liệu. |
| Giao diện luôn hiện đích gốc. | Back stack bị tạo lại hoặc không được nhớ đúng scope. | Gọi `rememberNavBackStack` trong composable có phạm vi sống phù hợp. |
| Back làm crash hoặc không còn đích. | Pop phần tử cuối cùng. | Kiểm tra `size > 1`, thiết kế root Back ở cấp cao. |
| Back hai lần mới về danh sách. | Bấm nhanh tạo hai `NoteDetailsKey` giống nhau. | Chặn push trùng, xem xét `dropUnlessResumed` hoặc policy điều hướng. |
| Đi tới note khác mà thấy nội dung note cũ. | Dùng cùng ViewModel scope và giữ id cũ hoặc cache sai khóa. | Truyền id qua key, scope ViewModel đúng entry, tải theo id hiện hành. |
| Xoay màn hình mất vị trí đang ở. | Chỉ dùng `remember { mutableStateListOf }`, không có saveable back stack. | Dùng `rememberNavBackStack` và key serializable. |
| Đã dùng `@Serializable` mà bản nháp vẫn mất. | Nhầm khóa điều hướng với dữ liệu nghiệp vụ. | Lưu bản nháp xuống Room/nguồn bền vững. |
| Item bị xóa khiến detail crash. | `notes.first { ... }` hoặc `!!` trên id không còn. | Trả `null` và hiển thị lỗi/fallback. |
| Editor đóng dù lưu thất bại. | Pop ngay trong nút Lưu, không đợi repository. | Pop sau khi thao tác thành công; giữ editor khi có lỗi. |
| ViewModel tồn tại lâu sau khi pop. | ViewModel đang ở scope Activity, chưa có entry decorator. | Cân nhắc `rememberViewModelStoreNavEntryDecorator` và scope phù hợp. |
| `rememberSaveable` không giữ như mong đợi khi tự cấp decorators. | Bỏ `SaveableStateHolderNavEntryDecorator`. | Thêm decorator lưu state theo hướng dẫn thư viện. |
| Tablet chỉ thấy một màn hình. | `NavDisplay` mặc định single-pane. | Dùng SceneStrategy/Material 3 Adaptive theo yêu cầu. |
| Gọi Room nhiều lần khi điều hướng. | I/O chạy trực tiếp trong entry mapping/render. | Chuyển vào ViewModel/repository, dùng Flow theo lifecycle. |
| Kết quả picker mất sau process death. | Dựa vào event bus trong bộ nhớ. | Lưu kết quả quan trọng bằng cơ chế bền vững. |
| Mix hai nhánh thư viện gây lỗi API. | `runtime` và `ui` khác version hoặc thiếu serialization plugin. | Đồng bộ phiên bản; kiểm tra Gradle/Compose/Kotlin compatibility. |

### 18.1. Trình tự chẩn đoán

Khi một màn hình không hiển thị đúng:

1. Key nào đang ở **đỉnh** back stack?
2. Back stack có thật là state được Compose quan sát không?
3. Key đó có loại đúng với `entry<RouteType>` hay không?
4. Provider có trả nội dung composable cho key đó không?
5. Có lỗi khởi tạo ViewModel/DI/Room trong nội dung entry không?
6. Sau một cú click, app thêm bao nhiêu key?
7. Với Back, có pop đúng một key và không xóa root?
8. Khi restore, key có serialize được, schema key có thay đổi không?
9. Khi đích được hiển thị, dữ liệu theo id có tồn tại không?
10. Với tablet/overlay, SceneStrategy có cấu hình đúng không?

Tách theo thứ tự này giúp không nhầm lỗi **navigation state**, **entry mapping**, **dữ liệu** và **bố cục**.

## 19. Bài thực hành: dựng Navigation 3 cho sổ tay

**Bối cảnh:** Nhóm phát triển ứng dụng sổ tay Android. Hiện đã có màn hình danh sách và chi tiết viết bằng Jetpack Compose. Yêu cầu là chuyển điều hướng sang Navigation 3, dùng `NavDisplay` dựng đích từ back stack và truyền id ghi chú thay vì object.

**Dữ liệu thực hành:**

| ID | Tiêu đề | Nội dung |
| --- | --- | --- |
| `note-01` | Kế hoạch học Compose | Viết ứng dụng Android bằng Kotlin và Compose. |
| `note-02` | Họp nhóm | Kiểm tra danh sách, chi tiết và thao tác Back. |
| `note-03` | Ghi chú ngoại tuyến | Room giữ dữ liệu; WorkManager đồng bộ khi phù hợp. |

Các ca thử nghiệm ở bên dưới **độc lập**, không cộng dồn ngăn xếp của ca này sang ca khác khi ghi kết quả.

### 19.1. Nhiệm vụ bắt buộc

1. Khai báo `NotesListKey` và `NoteDetailsKey(noteId)` có `NavKey`, `@Serializable`.
2. Tạo `val backStack = rememberNavBackStack(NotesListKey)`.
3. Cung cấp `backStack` cho `NavDisplay`.
4. Dùng DSL `entryProvider` ánh xạ đúng hai loại key thành `NotesListContent` và `NoteDetailsContent`.
5. Khi chọn một ghi chú trong danh sách, push `NoteDetailsKey(id)`.
6. Khi Back từ chi tiết, pop **chỉ một** key.
7. Giữ phần tử gốc, không xóa stack khi Back ở danh sách.
8. Nếu id không có trong dữ liệu, hiển thị fallback dễ hiểu.
9. Kiểm tra xoay màn hình; so sánh `rememberNavBackStack` với `remember { mutableStateListOf(...) }`.
10. Thêm một kiểm tra tránh push trùng khi nhấn nhanh.
11. Thử một đích Editor tùy chọn bằng `NoteEditKey(noteId)`; chỉ pop sau khi save thật thành công nếu đã nối repository.
12. Ghi kết quả runtime và giải thích vì sao `NavDisplay` mặc định chỉ dùng một ngăn.

### 19.2. Bảng ghi kết quả

| Bài thử | Back stack mong đợi | Màn hình mong đợi | Quan sát | PASS/FAIL |
| --- | --- | --- | --- | --- |
| Mở ứng dụng | `[List]` | Danh sách | [Điền] | [Điền] |
| Chọn note-02 | `[List, Details(note-02)]` | Chi tiết note-02 | [Điền] | [Điền] |
| Back | `[List]` | Danh sách | [Điền] | [Điền] |
| Chọn note-01 | `[List, Details(note-01)]` | Chi tiết note-01 | [Điền] | [Điền] |
| Back tại root | Không mất `List` | Giao diện xử lý root hợp lý | [Điền] | [Điền] |
| Nhấn item nhanh hai lần | Không có Details trùng ngoài ý muốn | Back một lần về danh sách | [Điền] | [Điền] |
| Id không có | `[List, Details(missing)]` nếu đã push | Có thông báo fallback | [Điền] | [Điền] |
| Xoay khi đang ở detail | Phục hồi key nếu saved state hợp lệ | Đúng chi tiết | [Điền] | [Điền] |
| Process death rồi restore | Kiểm tra khôi phục có điều kiện | Dữ liệu được tải lại từ Room | [Điền] | [Điền] |
| Tablet/cửa sổ rộng | Stack không đổi | Một pane nếu chưa có strategy khác | [Điền] | [Điền] |

### 19.3. Tiêu chí hoàn thành

- Back stack là **nguồn sự thật** cho đích điều hướng.
- `NavDisplay` nhận đúng `backStack`, `onBack`, `entryProvider`.
- Danh sách/chi tiết được hiển thị đúng theo key ở đỉnh.
- Push/pop không cần điều khiển thủ công một composable khác.
- Khóa chi tiết chỉ mang id nhỏ; dữ liệu được tra cứu theo id.
- Back không pop root; các loại key đều được map.
- Có đối chiếu restoration và dữ liệu Room nếu đã tích hợp.
- Không nhầm Navigation 3 với `NavHost` của Navigation 2.

### 19.4. Câu hỏi tự kiểm tra

1. Trong Navigation 3, ai sở hữu back stack?
2. Back stack chứa giao diện hay chứa key đại diện cho đích?
3. `NavDisplay` biết key nào tương ứng với màn hình nào nhờ tham số gì?
4. Vì sao `MutableList` thông thường không phải lựa chọn tốt nếu muốn Compose nhận biết push/pop?
5. `rememberNavBackStack` giải quyết thêm vấn đề gì so với `remember { mutableStateListOf(...) }`?
6. Vì sao key nên mang `noteId` thay vì cả `NoteEntity`?
7. Back từ `[List, Details, Edit]` cần tạo stack nào?
8. Nếu chỉ có `[List]`, tại sao không nên tự `removeLastOrNull()` rồi tiếp tục dùng stack rỗng?
9. Nếu một ghi chú bị xóa khỏi Room nhưng key vẫn có id, UI nên làm gì?
10. Khi lưu ghi chú thất bại, có nên pop `NoteEditKey` ngay không?
11. Tại sao tablet rộng vẫn chỉ hiện một đích khi chưa cấu hình SceneStrategy khác?
12. Nếu thêm decorator ViewModel theo entry, tại sao cần để ý SaveableStateHolder?
13. ResultEventBus có tự bảo đảm dữ liệu trả về tồn tại sau process death không?
14. Nếu `@Serializable` đã có trên key, nội dung ghi chú chưa lưu có tự tồn tại trong Room không?
15. Vì sao một UI test click thành công không đồng nghĩa process death restoration đã được kiểm chứng?

### 19.5. Gợi ý tự đối chiếu

1. Ứng dụng; Navigation 3 quan sát và hiển thị từ state đó.
2. Key, không phải toàn bộ composable.
3. `entryProvider` tạo `NavEntry` cho key.
4. Thay đổi nội bộ của nó không tự phát tín hiệu snapshot state cho Compose.
5. Lưu/khôi phục back stack qua vòng đời khi key đáp ứng điều kiện.
6. Id nhỏ, serialize dễ và không giữ dữ liệu cũ/đối tượng nền tảng.
7. `[List, Details]`.
8. Không còn đích gốc hợp lệ; cần chính sách Back cấp cao.
9. Hiển thị không tồn tại hoặc fallback, không crash.
10. Không. Giữ Editor để người dùng thử lại hoặc sửa lỗi.
11. Mặc định `NavDisplay` hiển thị một entry; cần SceneStrategy/layout thích ứng.
12. Để state saveable của entry được giữ/khôi phục phù hợp khi tự cung cấp decorators.
13. Không. Event bus không tự là bộ lưu bền vững.
14. Không. Room và back stack là hai nguồn dữ liệu khác nhau.
15. Cần thử lifecycle/restore và tải lại dữ liệu riêng.

## 20. Ghi nhớ

- **Navigation 3 đặt back stack dưới quyền sở hữu của ứng dụng.** Push/pop là thay đổi dữ liệu key trong state.
- **`NavDisplay` quan sát ngăn xếp**, dùng `entryProvider` để chuyển key thành `NavEntry`, và hiển thị đích phù hợp.
- Trong chế độ mặc định, **entry đỉnh** hiển thị trong **một ngăn**.
- `rememberNavBackStack` kết hợp `NavKey` và `@Serializable` hỗ trợ khôi phục đường đi; không thay thế việc lưu bản nháp vào Room.
- Key nên chứa **tham số nhỏ, ổn định** như id, không chứa `Context`, ViewModel hoặc toàn bộ Entity.
- `onBack` phải cập nhật stack an toàn: pop một key khi có thể, không làm rỗng root tùy tiện.
- Khi thêm ViewModel hoặc state theo entry, cân nhắc **NavEntryDecorator**, đặc biệt SaveableStateHolder và ViewModelStore.
- Để hiển thị nhiều pane, overlay hoặc animation phức tạp, cần **Scene/SceneStrategy** hay cấu hình tương ứng; thay đổi chiều rộng không đủ để tự sinh hai pane.
- **Room/Flow/WorkManager** giải quyết dữ liệu và đồng bộ; **Navigation 3** giải quyết đường đi và cách hiển thị đích. Giữ ranh giới này giúp dễ kiểm thử, phục hồi và phát hành.

### Tài liệu tham khảo chính thức

- [Android Developers — Navigation 3: Understand and implement the basics](https://developer.android.com/guide/navigation/navigation-3/basics).
- [Android Developers — Basic DSL recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/basicdsl).
- [Android Developers — Save and manage navigation state](https://developer.android.com/guide/navigation/navigation-3/save-state).
- [Android Developers — Apply logic or wrappers to destinations](https://developer.android.com/guide/navigation/navigation-3/naventrydecorators).
- [Android Developers — Create custom layouts using Scenes](https://developer.android.com/guide/navigation/navigation-3/scenes).
- [Android Developers — Animate between destinations](https://developer.android.com/guide/navigation/navigation-3/animate-destinations).
- [Android Developers — Migrate from Navigation 2 to Navigation 3](https://developer.android.com/guide/navigation/navigation-3/migration-guide).
- [AndroidX Navigation 3 release notes](https://developer.android.com/jetpack/androidx/releases/navigation3).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
