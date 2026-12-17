# Khai báo khóa màn hình Navigation 3 bằng NavKey và @Serializable để lưu ngăn xếp

**Chương:** Điều hướng  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, kết nối ViewModel, luồng dữ liệu, Room và tác vụ đồng bộ khi cần.  
**Trọng tâm:** Định nghĩa khóa màn hình có kiểu rõ ràng, cho phép tuần tự hóa (*serialization*) và dùng `rememberNavBackStack` của **Navigation 3** để lưu/khôi phục lịch sử điều hướng.

Ứng dụng học Android có thể bắt đầu ở màn hình **Danh sách bài**, mở **Chi tiết bài Compose** rồi chuyển sang **Ghi chú**. Khi người dùng xoay thiết bị, thay đổi kích thước cửa sổ hoặc hệ thống tái tạo Activity sau khi tiến trình bị kết thúc, họ thường mong trở về đúng bài đang xem thay vì quay về trang đầu.

Navigation 3 thiết kế theo hướng **ứng dụng sở hữu ngăn xếp điều hướng**. Mỗi màn hình hoặc lần mở màn hình được mô tả bằng một *key*; thêm key để đi tới, loại key để quay lui, còn `NavDisplay` chuyển các key thành giao diện. Muốn ngăn xếp đó có thể khôi phục, hãy khai báo key đúng bằng **`NavKey` + `@Serializable`**, sau đó dùng `rememberNavBackStack`.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt `NavKey`, `NavBackStack`, `NavEntry`, `NavDisplay` và `entryProvider` trong Navigation 3.
2. Khai báo màn hình không có tham số bằng `@Serializable data object` và màn hình có tham số bằng `@Serializable data class`.
3. Hiểu điều kiện để `rememberNavBackStack(...)` lưu và khôi phục các key sau thay đổi cấu hình và tái tạo tiến trình Android.
4. Viết một ứng dụng Compose điều hướng **Danh sách → Chi tiết → Ghi chú**, truyền ID bài học bằng key có kiểu.
5. Chỉ rõ phạm vi của trạng thái được lưu: **ngăn xếp**, **state riêng của màn hình**, **ViewModel**, và **dữ liệu bền vững** là các vấn đề khác nhau.
6. Tránh các lỗi thiếu `@Serializable`, sử dụng dữ liệu không thể serialize, tạo lại stack lúc recomposition và xóa nhầm màn hình gốc.
7. Kiểm thử serialize/deserialize key và xác minh màn hình hiện tại được khôi phục sau khi Activity được tạo lại.

**Điều kiện thực hành:** Biết Kotlin `data class`, interface, Compose `@Composable`, `Button` và khái niệm back stack. Dự án đã có Android Gradle Plugin, Kotlin và Jetpack Compose. Bài dùng **Navigation 3**, không dùng `NavHost`/`NavController` của Navigation 2.

## 2. Navigation 3 nhìn ngăn xếp như dữ liệu

### 2.1. Các thành phần chính

| Thành phần | Vai trò | Ví dụ trong bài |
| --- | --- | --- |
| `NavKey` | Interface marker mà một khóa màn hình triển khai. | `LessonList`, `LessonDetail("compose")` |
| `@Serializable` | Cho Kotlin Serialization sinh mã xử lý dữ liệu của key. | `@Serializable data class LessonDetail(...)` |
| `NavBackStack` | Danh sách trạng thái các key điều hướng mà ứng dụng sở hữu. | `[LessonList, LessonDetail("compose")]` |
| `rememberNavBackStack` | Tạo/nhớ back stack có thể được lưu và khôi phục trong Compose. | `rememberNavBackStack(LessonList)` |
| `NavEntry` | Một entry kết nối key với nội dung UI và metadata. | Entry hiển thị màn hình chi tiết. |
| `entryProvider` | Ánh xạ từng loại key sang nội dung entry, thường dùng DSL `entry<T>`. | `entry<LessonDetail> { key -> ... }` |
| `NavDisplay` | Nhận các entry/back stack và hiển thị UI, hỗ trợ quay lui/transition. | `NavDisplay(backStack = ..., ...)` |

Khác với cách nghĩ “gọi lệnh navigate vào một controller”, Navigation 3 khuyến khích xem lịch sử điều hướng như **trạng thái được ứng dụng quản lý**:

```text
Người dùng đang ở danh sách:
  [LessonList]

Bấm "Jetpack Compose":
  [LessonList, LessonDetail(lessonId="compose")]

Bấm "Ghi chú":
  [LessonList, LessonDetail("compose"), LessonNotes("compose")]

Nhấn Back:
  [LessonList, LessonDetail("compose")]

Nhấn Back:
  [LessonList]
```

`NavDisplay` có thể quan sát danh sách đó và hiển thị entry phù hợp. Khi khôi phục, các key phải được giải mã về **đúng kiểu và đúng tham số**, ví dụ `LessonDetail(lessonId = "compose")` chứ không chỉ là một nhãn `"detail"` chung chung.

### 2.2. Ngăn xếp và nội dung không phải cùng một dữ liệu

```text
NavKey                       Repository / Room / API
LessonDetail("compose")       Bài học id="compose" có tiêu đề, mô tả, tiến độ...
         |                             |
         +----> màn hình chi tiết <-----+
```

Key chỉ cần chứa thông tin tối thiểu để **xác định nơi cần mở**; dữ liệu bài học nên đến từ ViewModel và repository. Điều này giúp back stack nhẹ, dễ serialize và không bị lỗi thời khi bản ghi Room thay đổi.

## 3. Khai báo NavKey bằng @Serializable

Import đúng:

```kotlin
import androidx.navigation3.runtime.NavKey
import kotlinx.serialization.Serializable
```

Đừng nhầm `kotlinx.serialization.Serializable` với `java.io.Serializable`. Đây là hai cơ chế khác nhau; Navigation 3 dùng Kotlin Serialization cho giải pháp lưu back stack đang học.

### 3.1. Màn hình không cần tham số

```kotlin
@Serializable
data object LessonList : NavKey
```

`data object` là lựa chọn gọn cho destination có **một trạng thái định danh duy nhất** và không cần truyền tham số; ví dụ trang danh sách hoặc trang cài đặt.

Nếu dự án đang dùng phiên bản Kotlin hỗ trợ `data object`, cách này tạo semantics về equality/toString phù hợp. Không tạo `LessonList()`, vì `data object` không có constructor để gọi; sử dụng **`LessonList`** trực tiếp.

### 3.2. Màn hình có tham số

```kotlin
@Serializable
data class LessonDetail(
    val lessonId: String
) : NavKey
```

Khi người dùng chọn bài có ID `"compose"`, tạo khóa:

```kotlin
val destination: NavKey = LessonDetail(lessonId = "compose")
```

Tham số `lessonId` được giữ cùng key. Nếu back stack được khôi phục, Navigation 3 có thể phục hồi cả **kiểu màn hình** lẫn **ID bài** để nội dung tải lại đúng bản ghi.

Một key khác:

```kotlin
@Serializable
data class LessonNotes(
    val lessonId: String
) : NavKey
```

Ba key trên mô tả một luồng ba màn hình:

- `LessonList`: không có tham số.
- `LessonDetail("compose")`: hiển thị bài được chọn.
- `LessonNotes("compose")`: hiển thị trang ghi chú của bài đó.

### 3.3. Có nên đặt key trong một sealed hierarchy?

Có thể gom các key theo một kiểu chung:

```kotlin
@Serializable
sealed interface LearningDestination : NavKey

@Serializable
data object HomeKey : LearningDestination

@Serializable
data class DetailKey(val lessonId: String) : LearningDestination

@Serializable
data class NotesKey(val lessonId: String) : LearningDestination
```

Với **sealed hierarchy**, Kotlin Serialization biết các subtype đã khai báo và bạn có thể viết test serialize tập key qua kiểu `LearningDestination`. Khi dùng các key riêng implement trực tiếp `NavKey`, Android vẫn có overload `rememberNavBackStack` hỗ trợ việc lưu/khôi phục bằng cơ chế serializer của nền tảng.

**Hai nhóm key `LessonList/LessonDetail/LessonNotes` và `HomeKey/DetailKey/NotesKey` ở trên là hai **phương án minh họa**, không phải yêu cầu tạo sáu màn hình cùng lúc.** Trong ví dụ chạy hoàn chỉnh phía dưới, ta sẽ chọn **một** nhóm để tránh trùng lặp.

## 4. Chọn dữ liệu nào nên đặt trong khóa?

Một `NavKey` cần **ổn định, gọn, có thể serialize và đủ để xác định màn hình**.

| Nên dùng | Không nên dùng | Vì sao |
| --- | --- | --- |
| `lessonId: String` | Một entity Room lớn chứa hàng trăm trường | Có thể tải nội dung mới nhất theo ID sau khôi phục. |
| `page: Int`, `filter: String?` khi cần điều hướng | `CoroutineScope`, `Job`, callback/lambda | Các đối tượng runtime không phù hợp lưu/khôi phục. |
| `@Serializable enum` hoặc data class nhỏ nếu cần | `ViewModel`, DAO, database, Retrofit service | Dữ liệu vận hành không thuộc navigation key. |
| Mã loại nội dung ổn định, không nhạy cảm | Access token, mật khẩu, khóa bí mật | State điều hướng có thể được ghi vào saved state của Activity. |
| ID bản ghi đã tồn tại | Cả payload API vốn có thể đổi | Tránh sao chép dữ liệu và trạng thái lỗi thời. |

**Tách ba loại dữ liệu:**

1. **Navigation argument:** ID và chế độ màn hình cần khôi phục cùng back stack.
2. **UI state:** vị trí cuộn, lựa chọn tạm thời, dữ liệu form; có thể dùng `rememberSaveable`/`SavedStateHandle` nếu thích hợp.
3. **Domain data:** bản ghi bài học, tiến độ, ghi chú; nên nằm ở Room/DataStore/backend khi yêu cầu lưu bền vững.

Ví dụ không phù hợp:

```kotlin
// KHÔNG dùng kiểu này làm NavKey để lưu back stack:
data class BadDetailKey(
    val viewModel: LessonsViewModel, // chứa runtime dependency
    val callback: () -> Unit,        // không thể serialize theo cách thông thường
    val fullLesson: VeryLargeLesson  // dễ khiến saved state quá lớn
) : NavKey
```

`LessonsViewModel` và `VeryLargeLesson` là kiểu minh họa. Lỗi ở đây thuộc **thiết kế dữ liệu navigation**, không phải thiếu một annotation có thể chữa mọi thứ. `@Serializable` không biến các object bất kỳ thành dữ liệu nên lưu vào bundle.

## 5. Thiết lập Navigation 3 và Kotlin Serialization

Theo trang phát hành AndroidX Navigation 3 tính đến **15/12/2026**, bản ổn định là **1.2.2**; nhánh thử nghiệm **1.3.0-alpha06** có API có thể thay đổi. Bài dùng **1.2.2** để ví dụ nhất quán.

### 5.1. Dependencies

Trong `app/build.gradle.kts`:

```kotlin
plugins {
    // Dự án đã có plugin Android và Kotlin tương ứng.
    id("org.jetbrains.kotlin.plugin.serialization")
}

dependencies {
    implementation("androidx.navigation3:navigation3-runtime:1.2.2")
    implementation("androidx.navigation3:navigation3-ui:1.2.2")

    // Khai báo alias này trong version catalog của dự án.
    implementation(libs.kotlinx.serialization.core)
}
```

Plugin `org.jetbrains.kotlin.plugin.serialization` cần được cấp phiên bản **tương thích với Kotlin plugin của dự án** trong root Gradle, `pluginManagement` hoặc version catalog. Nếu dùng `plugins { alias(libs.plugins.kotlin.serialization) }`, alias đó cũng phải tồn tại trước. Mã ví dụ không cung cấp cấu hình root toàn bộ project.

Kotlin Serialization gồm **plugin biên dịch** và **thư viện runtime**. Chỉ thêm annotation `@Serializable` mà chưa có plugin có thể khiến project thiếu serializer được sinh. Có plugin nhưng thiếu thư viện runtime cũng dẫn đến lỗi dependency.

Nếu dự án sử dụng version catalog, một phần cấu hình tương ứng là:

```toml
[versions]
nav3 = "1.2.2"

[libraries]
androidx-navigation3-runtime = { module = "androidx.navigation3:navigation3-runtime", version.ref = "nav3" }
androidx-navigation3-ui = { module = "androidx.navigation3:navigation3-ui", version.ref = "nav3" }
```

Tạo thêm alias serialization theo phiên bản Kotlin đang dùng; đừng chép một số phiên bản Kotlin mới vào project cũ nếu không xét tương thích. Tài liệu khởi đầu Navigation 3 hiện hướng dẫn `compileSdk` **36 trở lên**; hãy kiểm tra phiên bản AGP, Kotlin, Compose của dự án. Dự án được tạo từ bản Navigation 2 cũ có thể cần nâng các giá trị cấu hình.

### 5.2. Các import quan trọng

```kotlin
import androidx.navigation3.runtime.NavKey
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.runtime.rememberSaveableStateHolderNavEntryDecorator
import androidx.navigation3.ui.NavDisplay
import kotlinx.serialization.Serializable
```

`entryProvider` thuộc `navigation3-runtime`, còn `NavDisplay` thuộc `navigation3-ui`. Không dùng import của `androidx.navigation.compose.NavHost` để thay thế `NavDisplay`.

## 6. Ứng dụng mẫu hoàn chỉnh: ba màn hình và back stack có thể lưu

Ví dụ sau dùng các key `LessonList`, `LessonDetail` và `LessonNotes` đã khai báo ở mục 3. Bạn có thể đặt chúng cùng màn hình vào file `LessonNavigationApp.kt` trong package `com.example.learning`.

### 6.1. Khai báo dữ liệu mẫu

```kotlin
package com.example.learning

import androidx.navigation3.runtime.NavKey
import kotlinx.serialization.Serializable

@Serializable
data object LessonList : NavKey

@Serializable
data class LessonDetail(val lessonId: String) : NavKey

@Serializable
data class LessonNotes(val lessonId: String) : NavKey

data class LessonSummary(
    val id: String,
    val title: String
)

val exampleLessons = listOf(
    LessonSummary("kotlin", "Kotlin thực hành"),
    LessonSummary("compose", "Jetpack Compose"),
    LessonSummary("room", "Room"),
    LessonSummary("workmanager", "WorkManager")
)
```

`exampleLessons` là dữ liệu mẫu cục bộ để chạy UI không cần mạng. Trong ứng dụng thật, ViewModel có thể lấy danh sách từ Room, `StateFlow` hoặc repository.

### 6.2. Composable điều khiển Navigation 3

Đặt đoạn tiếp theo **cùng package và các khai báo ở mục 6.1** (gộp import ở đầu tệp):

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.navigation3.runtime.entryProvider
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.runtime.rememberSaveableStateHolderNavEntryDecorator
import androidx.navigation3.ui.NavDisplay

@Composable
fun LessonNavigationApp(
    modifier: Modifier = Modifier,
    onSaveNote: (lessonId: String, text: String) -> Unit = { _, _ -> }
) {
    // Chỉ khởi tạo start key khi chưa có trạng thái đã lưu để khôi phục.
    val backStack = rememberNavBackStack(LessonList)

    NavDisplay(
        backStack = backStack,
        modifier = modifier.fillMaxSize(),
        entryDecorators = listOf(
            rememberSaveableStateHolderNavEntryDecorator()
        ),
        onBack = {
            // Không tự loại phần tử gốc khi đã ở màn hình danh sách.
            if (backStack.size > 1) backStack.removeAt(backStack.lastIndex)
        },
        entryProvider = entryProvider {
            entry<LessonList> {
                LessonListScreen(
                    onLessonSelected = { id ->
                        backStack.add(LessonDetail(lessonId = id))
                    }
                )
            }

            entry<LessonDetail> { key ->
                LessonDetailScreen(
                    lessonId = key.lessonId,
                    onOpenNotes = {
                        backStack.add(LessonNotes(key.lessonId))
                    },
                    onBack = {
                        if (backStack.size > 1) {
                            backStack.removeAt(backStack.lastIndex)
                        }
                    }
                )
            }

            entry<LessonNotes> { key ->
                LessonNotesScreen(
                    lessonId = key.lessonId,
                    onSave = { text ->
                        onSaveNote(key.lessonId, text)
                    },
                    onBack = {
                        if (backStack.size > 1) {
                            backStack.removeAt(backStack.lastIndex)
                        }
                    }
                )
            }
        }
    )
}

@Composable
private fun LessonListScreen(
    onLessonSelected: (String) -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Danh sách bài học",
            style = MaterialTheme.typography.titleLarge
        )
        exampleLessons.forEach { lesson ->
            Button(onClick = { onLessonSelected(lesson.id) }) {
                Text(lesson.title)
            }
        }
    }
}

@Composable
private fun LessonDetailScreen(
    lessonId: String,
    onOpenNotes: () -> Unit,
    onBack: () -> Unit
) {
    val title = exampleLessons
        .firstOrNull { it.id == lessonId }
        ?.title

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        TextButton(onClick = onBack) { Text("Quay lại") }
        Text(
            text = if (title == null) "Không tìm thấy bài học"
                   else "Bài học: " + title,
            style = MaterialTheme.typography.titleLarge
        )
        Text("Mã bài: " + lessonId)
        Button(
            onClick = onOpenNotes,
            enabled = title != null
        ) {
            Text("Mở ghi chú")
        }
    }
}

@Composable
private fun LessonNotesScreen(
    lessonId: String,
    onSave: (String) -> Unit,
    onBack: () -> Unit
) {
    // State nhỏ của entry; chưa phải dữ liệu đã được lưu vào Room.
    var draft by rememberSaveable(lessonId) { mutableStateOf("") }

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        TextButton(onClick = onBack) { Text("Quay lại") }
        Text(
            text = "Ghi chú cho bài: " + lessonId,
            style = MaterialTheme.typography.titleLarge
        )
        OutlinedTextField(
            value = draft,
            onValueChange = { draft = it },
            label = { Text("Nội dung ghi chú") }
        )
        Button(
            onClick = { onSave(draft) },
            enabled = draft.isNotBlank()
        ) {
            Text("Lưu ghi chú")
        }
    }
}
```

`rememberSaveable(lessonId)` giúp giữ bản nháp UI theo **khả năng lưu state của Compose**, khi entry được bọc bởi `rememberSaveableStateHolderNavEntryDecorator()`. Nó **không** tự ghi ghi chú vào Room; đó là việc của callback `onSaveNote` do tầng ngoài cung cấp. Khi người dùng bấm nút Lưu, callback được gọi **một lần cho một event**, không tự gọi do recomposition hoặc do khôi phục back stack.

Nên cung cấp event handler thật:

```kotlin
LessonNavigationApp(
    onSaveNote = { id, text ->
        // Ở ứng dụng thật: chuyển vào ViewModel -> repository để lưu Room.
        println("Yêu cầu lưu cho " + id + ": " + text)
    }
)
```

Đoạn trên chỉ minh họa callback và **không thực sự lưu bền vững**. Không gửi API mạng hoặc tạo bản ghi ở trong thân composable ngoài event như ví dụ.

### 6.3. Đưa ứng dụng vào Activity

```kotlin
package com.example.learning

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                LessonNavigationApp()
            }
        }
    }
}
```

Để chạy ví dụ, dự án phải có plugin Kotlin Serialization và hai artifact Navigation 3 ở mục 5, cùng các dependency Compose/Material 3 đang dùng. Đặt `MainActivity` trong Android Manifest theo cấu hình dự án.

Trong ví dụ hoàn chỉnh, key **không chứa nguyên đối tượng LessonSummary**. Màn hình chi tiết tìm lại nội dung bằng `lessonId`. Khi thay dữ liệu mẫu bằng Room, thay phép `firstOrNull` bằng ViewModel truy vấn bài tương ứng.

## 7. Lưu và khôi phục: rememberNavBackStack thực sự làm gì?

### 7.1. Các thao tác trên stack

```kotlin
// Trong @Composable:
val backStack = rememberNavBackStack(LessonList)

// Trong callback mở chi tiết:
backStack.add(LessonDetail("compose"))

// Trong callback mở ghi chú:
backStack.add(LessonNotes("compose"))

// Trong callback Back:
if (backStack.size > 1) {
    backStack.removeAt(backStack.lastIndex)
}
```

`rememberNavBackStack` cung cấp một `NavBackStack<NavKey>` có thể quan sát thay đổi; nó dùng cơ chế `rememberSerializable` và serializer của Navigation 3 để lưu/khôi phục khi Android hỗ trợ khôi phục **saved instance state**. Khi UI recomposition bình thường, lời gọi `rememberNavBackStack(LessonList)` không đặt lại stack về danh sách ban đầu.

### 7.2. Khi nào stack được khôi phục?

| Tình huống | Kỳ vọng đối với `rememberNavBackStack` | Lưu ý |
| --- | --- | --- |
| Compose recompose vì state đổi | Giữ nguyên back stack hiện tại. | Không tự tạo `mutableStateListOf` trong thân composable mà không `remember`. |
| Xoay màn hình làm Activity recreate | Khôi phục danh sách key qua saved state. | Vẫn phải có đủ serializer tương thích cho tất cả key đã lưu. |
| Hệ thống kết thúc tiến trình khi Activity có saved state và sau đó phục hồi task | Có thể khôi phục stack theo hợp đồng saved-state. | Không phải cơ chế lưu lịch sử vĩnh viễn; dữ liệu nghiệp vụ phải lưu riêng. |
| Người dùng **force stop**, xóa dữ liệu, xóa task hoặc mở ứng dụng như phiên hoàn toàn mới | Không được giả định stack cũ vẫn còn. | Tùy hệ thống và đường khởi chạy, không phải mọi tình huống đều có saved state để restore. |
| App được nâng cấp, tên/key/serializer thay đổi không tương thích | Việc khôi phục có thể lỗi nếu dữ liệu cũ không giải mã được. | Cần quản lý khả năng tương thích khi đổi cấu trúc key. |

**Phân biệt “khôi phục sau process death” với “lưu bền vững vĩnh viễn”.** Saved instance state của Android phục vụ việc khôi phục giao diện khi hệ thống quản lý vòng đời. Nó không thay thế Room/DataStore/backend hoặc nhật ký điều hướng mà sản phẩm chủ đích lưu lâu dài.

### 7.3. Phải khai báo mọi key có thể có trong stack

```kotlin
@Serializable
data object LessonList : NavKey

@Serializable
data class LessonDetail(val lessonId: String) : NavKey

@Serializable
data class LessonNotes(val lessonId: String) : NavKey
```

Nếu chỉ đánh dấu `@Serializable` cho `LessonList` mà quên `LessonNotes`, việc điều hướng **có thể** chạy được trong phiên hiện tại vì stack vẫn chứa object. Nhưng khi hệ thống cần serialize ngăn xếp, nó có thể thất bại do không tìm được serializer của key còn lại.

**Đừng chỉ kiểm tra app vừa mở rồi bấm Back.** Hãy kiểm tra cả **restore sau Activity recreation** để thực sự phát hiện lỗi serialization.

### 7.4. Android và đa nền tảng khác nhau ở serializer

Overload `rememberNavBackStack(LessonList)` **không có đối số cấu hình** sử dụng serializer mặc định của nền tảng Android, có khả năng giải quyết đa hình của `NavKey` bằng reflection. Với code dùng chung Kotlin Multiplatform ở nơi **không phải Android**, bạn cần overload nhận `SavedStateConfiguration` và đăng ký tất cả subtype trong `SerializersModule` theo tài liệu API; nếu không, có thể lỗi khi lưu/khôi phục.

Một cách quản lý kiểu chặt hơn là dùng `@Serializable sealed interface AppDestination : NavKey` rồi lưu một `NavBackStack<AppDestination>` qua `rememberSerializable(serializer = serializer()) { ... }` như tài liệu Navigation 3 hướng dẫn. Nhưng **không cần tự viết serializer riêng** cho ví dụ Android nhỏ đang dùng các key `@Serializable` trực tiếp.

## 8. Back stack được lưu không đồng nghĩa toàn bộ UI state được lưu

Hãy chia nhỏ một màn hình Ghi chú:

```text
Điều hướng:
  LessonNotes(lessonId="compose")
      -> cần NavKey + @Serializable + rememberNavBackStack

State UI tạm thời:
  text đang gõ, vị trí cuộn, tab chọn
      -> rememberSaveable / SavedStateHandle khi phù hợp

State nghiệp vụ:
  ghi chú đã bấm Lưu, lịch sử cập nhật, trạng thái đồng bộ
      -> ViewModel + Room/DataStore/backend
```

### 8.1. Vai trò của SaveableStateHolderNavEntryDecorator

`rememberSaveableStateHolderNavEntryDecorator()` bọc nội dung từng `NavEntry` bằng một `SaveableStateProvider` có key phù hợp. Nó giúp `rememberSaveable` **của từng entry** được giữ/khôi phục khi entry vẫn còn trong back stack, kể cả khi UI không hiển thị nội dung entry đó trong một thời điểm.

Trong mẫu chính:

```kotlin
NavDisplay(
    backStack = backStack,
    entryDecorators = listOf(
        rememberSaveableStateHolderNavEntryDecorator()
    ),
    entryProvider = entryProvider {
        // entry<LessonList> { ... }
        // entry<LessonDetail> { ... }
        // entry<LessonNotes> { ... }
    }
)
```

**Chú ý:** Đoạn này minh họa phần thiết lập decorator, đã lược bỏ `onBack` và nội dung thực của entry để tập trung vào khái niệm. Dùng code ở mục 6 để chạy.

`rememberSaveableStateHolderNavEntryDecorator` không tự biết “đã lưu ghi chú lên server hay chưa”. Nó chỉ quản lý state **có thể saveable** trong các entry; không thể tuần tự hóa tùy tiện mọi object ở ViewModel.

### 8.2. ViewModel theo từng entry cần cấu hình riêng

`NavKey` xác định destination nhưng **không tự quyết định ViewModelStoreOwner** cho mọi màn hình. Nếu một ViewModel phải sống cùng `NavEntry` và được clear khi entry bị pop, Navigation 3 cung cấp add-on:

```text
androidx.lifecycle:lifecycle-viewmodel-navigation3
```

Sau khi thêm dependency tương thích với Lifecycle hiện tại, cấu hình:

```kotlin
import androidx.lifecycle.viewmodel.navigation3.rememberViewModelStoreNavEntryDecorator

NavDisplay(
    backStack = backStack,
    entryDecorators = listOf(
        rememberSaveableStateHolderNavEntryDecorator(),
        rememberViewModelStoreNavEntryDecorator()
    ),
    // onBack và entryProvider giống mẫu ở mục 6.
    entryProvider = entryProvider { }
)
```

Ở ví dụ này, `entryProvider = entryProvider { }` chỉ là **placeholder giải thích cấu hình**, không phải code UI hoàn chỉnh; sử dụng entry provider thật của mẫu ứng dụng.

Khi lấy ViewModel từ bên trong content của entry, decorator tạo owner phù hợp để ViewModel đó sống theo entry. Nếu không có decorator hoặc lấy ViewModel từ owner Activity chung, bạn có thể vô tình **chia sẻ cùng ViewModel giữa nhiều màn hình** hoặc giữ nó lâu hơn mong muốn.

### 8.3. Có tự đưa tham số NavKey vào SavedStateHandle không?

Đừng mặc định theo cách Navigation 2. Trong Navigation 3, cách đơn giản và rõ ràng là **truyền trực tiếp key từ `entry<T>` vào route/UI**:

```kotlin
entry<LessonDetail> { key ->
    LessonDetailRoute(lessonId = key.lessonId)
}
```

Nếu `LessonDetailViewModel` cần `lessonId` ngay trong constructor, có thể truyền key qua một `ViewModelProvider.Factory` được tạo phù hợp trong entry hoặc dùng một chiến lược DI hỗ trợ rõ ràng. Navigation 3 có ví dụ chính thức về **Passing Arguments to ViewModels**. Không giả định key tự xuất hiện trong `SavedStateHandle["lessonId"]` nếu bạn chưa thiết lập cơ chế truyền đó.

## 9. Tránh tác dụng phụ khi khôi phục và recomposition

Khi stack được restore, Navigation 3 dựng lại content của key đã lưu. Nếu màn hình thực hiện **lưu dữ liệu ngay trong thân composable**, việc tái tạo UI có thể vô tình gửi lại thao tác.

Ví dụ sai:

```kotlin
@Composable
fun BadDetail(key: LessonDetail, repository: LessonRepository) {
    repository.markVisited(key.lessonId) // Không đặt tác vụ ghi ở thân UI.
    Text("Bài học " + key.lessonId)
}
```

`LessonRepository.markVisited` ở đây là hàm minh họa; tác dụng phụ ngoài UI không nên phát theo số lần composition.

Cách đúng cho thao tác người dùng:

```kotlin
@Composable
fun DetailActions(
    lessonId: String,
    onMarkCompleted: (String) -> Unit
) {
    Button(onClick = { onMarkCompleted(lessonId) }) {
        Text("Đánh dấu đã học")
    }
}
```

Màn hình có thể hiển thị nhiều lần nhưng chỉ **event nhấn** mới phát `onMarkCompleted`. ViewModel sử dụng `viewModelScope` để thực thi logic, Room để lưu cục bộ và WorkManager để đồng bộ khi mất mạng nếu yêu cầu nghiệp vụ.

### 9.1. LaunchedEffect không phải nút Lưu

```kotlin
// Không phù hợp cho thao tác "Lưu khi người dùng bấm":
LaunchedEffect(key) {
    viewModel.saveNotes()
}
```

`LaunchedEffect` với cùng key không chạy lại bởi mọi recomposition, nhưng sẽ chạy khi effect **vào Composition**, khi key thay đổi hoặc sau khi nó đã rời rồi trở lại Composition. Nếu màn hình ghi chú được restore vào Composition mới, side effect có thể được phát lại. Hãy dùng callback event và xử lý tính lặp ở tầng nghiệp vụ khi cần.

Đối với thao tác **tải dữ liệu từ repository** theo ID, một `LaunchedEffect(lessonId)` có thể phù hợp nếu không đồng thời khởi động cùng thao tác từ ViewModel. Quan trọng là định nghĩa rõ **tải dữ liệu có thể lặp** khác với **ghi dữ liệu không được gửi lặp**.

## 10. Thiết kế key ổn định và khả năng tương thích khi nâng cấp

`@Serializable` là nền tảng cho khôi phục, nhưng một ứng dụng được phát hành lên Google Play còn phải suy nghĩ về thay đổi schema.

### 10.1. Thêm tham số có giá trị mặc định

Ban đầu:

```kotlin
@Serializable
data class LessonDetail(val lessonId: String) : NavKey
```

Sau đó muốn thêm tab:

```kotlin
@Serializable
data class LessonDetail(
    val lessonId: String,
    val initialTab: String = "overview"
) : NavKey
```

Giá trị mặc định giúp cách tạo key trong code giữ tương thích, đồng thời thường hỗ trợ serializer khi dữ liệu cũ không có field mới. Tuy nhiên, với **polymorphic serialization**, đổi tên package, subtype hoặc tên serial của key có thể làm giải mã state cũ thất bại. Phải kiểm thử upgrade/restore và xem xét `@SerialName` hoặc migration logic nếu hệ thống có yêu cầu duy trì state qua những phiên bản khác nhau.

### 10.2. Không lưu model lớn trong NavKey

```kotlin
// Nên:
@Serializable
data class LessonDetail(
    val lessonId: String
) : NavKey

// Tránh:
// data class LessonDetail(val fullLesson: LessonWithThousandsOfRows) : NavKey
```

Saved instance state có giới hạn kích thước do hệ thống Android quản lý. Một back stack chứa danh sách payload lớn, file ảnh, binary blob hoặc chuỗi dài có thể làm tăng nguy cơ lỗi lưu state. Giữ **ID nhỏ**, lấy dữ liệu từ repository sau khi khôi phục.

### 10.3. Trùng key và danh tính entry

Hai lần mở một route có cùng tham số có thể tạo các **đối tượng bằng nhau theo `equals`**, ví dụ `LessonDetail("compose")` và `LessonDetail("compose")`. Nếu ứng dụng đẩy hai key bằng nhau vào cùng back stack, một số cơ chế lưu state hoặc owner theo content key có thể khó phân biệt **hai entry độc lập**.

Ví dụ đơn giản có thể ngăn thao tác mở cùng một detail đang ở trên cùng:

```kotlin
val target = LessonDetail("compose")
if (backStack.lastOrNull() != target) {
    backStack.add(target)
}
```

Đây là **một chính sách điều hướng mẫu**, không phải luật chung. Nếu sản phẩm thật sự cho phép mở **hai phiên độc lập của cùng một màn hình**, hãy thiết kế một identity riêng ổn định/serializable cho từng phiên hoặc sử dụng cơ chế key/contentKey theo tài liệu Navigation 3; kiểm tra cả restore và owner của state.

### 10.4. Không tự xóa màn hình gốc

```kotlin
// Có thể vô tình làm stack rỗng nếu không guard:
backStack.removeAt(backStack.lastIndex)

// Cách thận trọng cho điều hướng trong app:
if (backStack.size > 1) {
    backStack.removeAt(backStack.lastIndex)
}
```

Tùy sản phẩm, hành vi Back tại màn hình gốc có thể là **đóng Activity**, **chuyển tab** hoặc **hiển thị xác nhận**. Đừng mặc định “pop được mọi nơi” nếu UX yêu cầu giữ màn hình gốc.

## 11. Kiểm thử serialization thuần Kotlin

Trước khi chạy UI, có thể xác nhận các kiểu key do bạn định nghĩa thật sự serialize/deserialize được. Dùng một **sealed interface riêng** để Kotlin Serialization xác định subtype khi test trên JVM, không phụ thuộc cơ chế phản chiếu của Android.

### 11.1. Các key dùng trong test

```kotlin
import androidx.navigation3.runtime.NavKey
import kotlinx.serialization.Serializable

@Serializable
sealed interface TestDestination : NavKey

@Serializable
data object TestHome : TestDestination

@Serializable
data class TestDetail(val id: String) : TestDestination

@Serializable
data class TestNotes(val id: String) : TestDestination
```

Các tên `TestHome/TestDetail/TestNotes` chỉ để phân biệt với mẫu chính `LessonList/LessonDetail/LessonNotes`; mục đích là kiểm thử **hợp đồng tuần tự hóa key**.

### 11.2. JUnit kiểm tra round-trip

```kotlin
import kotlinx.serialization.encodeToString
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Test

class NavigationKeysSerializationTest {
    private val json = Json

    @Test
    fun detailKeyRoundTrips() {
        val input: TestDestination = TestDetail("compose")
        val encoded = json.encodeToString<TestDestination>(input)
        val decoded = json.decodeFromString<TestDestination>(encoded)

        assertEquals(input, decoded)
    }

    @Test
    fun listOfDifferentKeysRoundTrips() {
        val input: List<TestDestination> = listOf(
            TestHome,
            TestDetail("compose"),
            TestNotes("compose")
        )

        val encoded = json.encodeToString(input)
        val decoded =
            json.decodeFromString<List<TestDestination>>(encoded)

        assertEquals(input, decoded)
    }
}
```

Đặt test ở `src/test`, thêm dependency `kotlinx-serialization-json` và JUnit phù hợp. **Kết quả mong muốn:** cả hai test pass; sau giải mã, `TestDetail("compose")` vẫn là `TestDetail` có ID chính xác, không biến thành chuỗi route thô.

**Giới hạn:** Test JSON này kiểm tra **schema serialization của kiểu key**, không kiểm tra `rememberNavBackStack` thực sự được hệ thống Android saved state khôi phục. Để kiểm tra điều đó, cần bài kiểm thử với Activity/emulator.

## 12. Kiểm thử UI: back stack tồn tại sau Activity recreation

### 12.1. Test thủ công trên emulator

Chạy ví dụ `MainActivity` ở mục 6:

1. Khởi động → màn hình **Danh sách bài học**.
2. Bấm **Jetpack Compose** → tiêu đề **Bài học: Jetpack Compose**.
3. Bấm **Mở ghi chú**, nhập `"Phân biệt NavKey và NavEntry"`.
4. Xoay thiết bị khiến Activity recreate → vẫn ở màn hình Ghi chú của bài **compose**, nội dung nháp được lưu/khôi phục nếu nằm trong giới hạn `rememberSaveable`.
5. Nhấn Back → Chi tiết; nhấn Back → Danh sách.
6. Lặp lại với bài `Room` để chắc chắn key có tham số `lessonId` được phục hồi đúng.

Để kiểm thử **process recreation** trên emulator, dùng công cụ Android Studio hỗ trợ mô phỏng process death / tùy chọn Developer options **Don't keep activities** để kiểm tra tái tạo Activity, đồng thời hiểu rằng “Don't keep activities” chủ yếu kích thích việc destroy Activity khi rời foreground, **không giống hệt mọi trường hợp kill process**. Một lần **force-stop** không phải phép thử tương đương của saved state restoration.

### 12.2. Ví dụ instrumented Compose test

Khi `MainActivity` dùng `LessonNavigationApp()`, có thể đặt test trong `src/androidTest`:

```kotlin
package com.example.learning

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test

class NavigationBackStackRestorationTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun selectedLessonSurvivesActivityRecreation() {
        rule.onNodeWithText("Jetpack Compose").performClick()
        rule.onNodeWithText("Bài học: Jetpack Compose")
            .assertIsDisplayed()

        // ActivityScenario tạo lại Activity trong test.
        rule.activityRule.scenario.recreate()

        rule.onNodeWithText("Bài học: Jetpack Compose")
            .assertIsDisplayed()
    }
}
```

Test yêu cầu `androidx.compose.ui:ui-test-junit4`, Android test runner và AndroidX test phù hợp với cấu hình dự án. `scenario.recreate()` kiểm tra **recreation và saved state** trong test; nó không xác nhận toàn bộ tình huống process death hoặc migration giữa các phiên bản app.

Có thể mở rộng test cho Ghi chú:

- `onNodeWithText("Mở ghi chú").performClick()` sau khi mở Chi tiết;
- nhập văn bản vào ô nhãn **Nội dung ghi chú**;
- recreate;
- xác minh trường nhập vẫn chứa dữ liệu;
- Back trở về đúng Chi tiết và Danh sách.

**Điểm cần nhớ khi test:** kiểm tra cả **màn hình hiện tại** và **tham số được phục hồi**, không chỉ việc app không crash.

## 13. Lỗi thường gặp và hướng xử lý

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Quay lại app sau xoay bị đưa về trang đầu. | Dùng danh sách thường tạo lại thay cho `rememberNavBackStack`, hoặc Compose owner bị tạo theo cách không lưu state. | Dùng `rememberNavBackStack(startKey)` tại vị trí ổn định, kiểm tra saved state recreation. |
| Stack chạy lúc đầu nhưng restore lỗi serializer. | Một key thiếu `@Serializable` hoặc chứa kiểu không có serializer. | Đánh dấu mọi subtype, chỉ lưu tham số serializable, bật Kotlin Serialization plugin. |
| Lỗi `Serializer for class ... is not found` | Thiếu plugin Kotlin serialization hoặc import nhầm annotation. | Dùng `kotlinx.serialization.Serializable` và cấu hình compiler plugin tương thích. |
| Compiler không tìm thấy `NavKey`/`NavDisplay`. | Thiếu `navigation3-runtime` hoặc `navigation3-ui` hoặc import sai. | Thêm đúng artifact cùng phiên bản Navigation 3. |
| Khóa được decode nhưng màn hình hiển thị sai bài. | Chỉ lưu tên route, bỏ `lessonId` hoặc tự dùng ID mặc định. | Định nghĩa `data class LessonDetail(val lessonId: String)` và truyền ID vào UI. |
| Form ghi chú mất nội dung khi chuyển sang detail rồi quay lại. | State chỉ dùng `remember` và entry không có state holder phù hợp. | `rememberSaveable` cùng `rememberSaveableStateHolderNavEntryDecorator`; dữ liệu đã lưu phải ở repository. |
| ViewModel của màn hình không bị clear sau pop. | Dùng ViewModel owner Activity hoặc thiếu decorator theo entry. | Thêm `lifecycle-viewmodel-navigation3` và entry ViewModelStore decorator đúng owner. |
| Key lớn, khôi phục chậm hoặc lỗi saved state. | Đặt cả model/list/bitmap vào key. | Chỉ truyền ID và tham số nhỏ; tải data từ Room/API sau restore. |
| Mở một bài liên tục tạo nhiều entry giống hệt nhau. | Không có quy tắc chống double tap/duplicate push. | Guard theo top key, chặn click khi điều hướng hoặc dùng identity riêng nếu cần nhiều phiên. |
| Màn hình gốc biến mất sau Back. | Pop không kiểm tra kích thước stack. | Dùng guard root hoặc chính sách Back được thiết kế rõ. |
| Restore sau nâng cấp app thất bại. | Đổi tên subtype/package/field không tương thích. | Quản lý schema, default value, `@SerialName` và test upgrade/restore. |
| Khôi phục màn hình Ghi chú lại gửi yêu cầu Lưu. | Side effect ghi dữ liệu đặt trong composition/effect khởi động sai. | Chỉ gửi lưu khi có event người dùng, đưa nghiệp vụ vào ViewModel/repository. |
| Test JSON pass nhưng app vẫn restore lỗi. | Chỉ kiểm tra serializer Kotlin, chưa kiểm tra saved-state runtime. | Thêm instrumented test recreate và kiểm tra bằng emulator. |

## 14. Bài thực hành: khóa điều hướng cho ứng dụng học Android

**Tình huống:** Bạn xây dựng app có ba màn hình: **Danh sách khóa học**, **Chi tiết khóa học** và **Ghi chú**. Ứng dụng sử dụng Compose; dữ liệu khóa học có thể đọc từ Room và ghi chú được lưu khi người dùng nhấn Lưu. Người dùng cần quay về đúng màn hình sau khi xoay máy.

**Dữ liệu ban đầu:**

- Khóa học `"kotlin"` — tên “Kotlin thực hành”.
- Khóa học `"compose"` — tên “Jetpack Compose”.
- Khóa học `"room"` — tên “Room và lưu trữ”.
- Trình tự thử nghiệm: Danh sách → Chi tiết `"compose"` → Ghi chú `"compose"`.
- Nội dung nháp trước khi xoay: `"Ôn tập NavKey"`.

### Yêu cầu triển khai

1. Tạo ba `NavKey` có `@Serializable`: một `data object` cho danh sách và hai `data class` có ID cho Chi tiết/Ghi chú.
2. Tạo `rememberNavBackStack(...)` ở gốc UI, khởi tạo bằng màn hình Danh sách.
3. Dùng `NavDisplay` và `entryProvider { entry<T> { ... } }` để chuyển các key thành ba màn hình Compose.
4. Chuyển màn hình bằng `backStack.add(...)` trong callback click, dùng `onBack` có guard để không pop màn hình gốc.
5. Dùng `rememberSaveable` cho nháp Ghi chú và `rememberSaveableStateHolderNavEntryDecorator()` cho mỗi entry.
6. Khi bấm **Lưu ghi chú**, gọi callback ViewModel/repository; **không** lưu trong thân composable hoặc do hoạt động restore.
7. Xoay thiết bị khi đang mở Ghi chú; kiểm tra screen type, `lessonId == "compose"` và nội dung nháp được giữ.
8. Quay lui hai lần, xác nhận màn hình Chi tiết đúng ID rồi về Danh sách.
9. Viết unit test serialize/deserialize từng key; thêm một instrumented test cho Activity recreation.
10. Giải thích tại sao `@Serializable` của key **không** làm tiến độ học hoặc nội dung đã lưu tự tồn tại trong Room.

### Tiêu chí tự đối chiếu

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Key | Mọi destination đều là `NavKey` có `@Serializable`, ID có kiểu rõ. |
| Stack | Lịch sử điều hướng là danh sách state, không bị tạo lại khi recomposition. |
| Hiển thị | `NavDisplay` ánh xạ đúng mỗi key sang content. |
| Restore | Màn hình và `lessonId` giữ đúng sau khi Activity recreate. |
| UI state | Nháp ghi chú được lưu theo entry khi phù hợp, không nhầm với dữ liệu đã commit. |
| Back | Quay lui đúng thứ tự, không làm stack rỗng ngoài ý muốn. |
| Kiểm thử | Có test serializer thuần Kotlin và một test Compose trên emulator. |
| Kiến trúc | UI gửi event; ViewModel/repository thực hiện lưu bền vững. |

### Gợi ý sau khi tự làm

Trọng tâm là **khóa có dữ liệu tối thiểu**:

```kotlin
@Serializable data object CourseListKey : NavKey
@Serializable data class CourseDetailKey(val courseId: String) : NavKey
@Serializable data class CourseNotesKey(val courseId: String) : NavKey

// Trong Compose:
val backStack = rememberNavBackStack(CourseListKey)

// Bấm vào khóa học:
backStack.add(CourseDetailKey("compose"))

// Bấm mở ghi chú:
backStack.add(CourseNotesKey("compose"))
```

Lời giải đầy đủ phải có `NavDisplay`, `entryProvider`, UI và kiểm thử ở các bước 3–10; khung trên chỉ gợi ý cách khai báo key. Đừng triển khai `CourseDetailKey(fullCourse)` với cả đối tượng Room lớn nếu ID là đủ để nạp lại.

## 15. Câu hỏi tự kiểm tra

**1. Tại sao `@Serializable` thôi chưa đủ với `rememberNavBackStack`?**  
Vì mỗi destination key còn phải **implement `NavKey`**. `@Serializable` cung cấp cơ chế tạo serializer, còn `NavKey` đánh dấu kiểu được quản lý như khóa Navigation 3.

**2. Màn hình không có tham số nên dùng kiểu gì?**  
Thường dùng `@Serializable data object Home : NavKey`. Màn hình cần ID thì dùng `@Serializable data class Detail(val id: String) : NavKey`.

**3. Khi Compose recompose, `rememberNavBackStack(Home)` có reset stack về Home không?**  
Không, khi call site còn được giữ và state không bị thay thế; nó dùng cơ chế remember và saved state để giữ stack.

**4. Nếu ứng dụng bị force-stop, có chắc khôi phục được stack trước đó không?**  
Không. Saved instance state không phải kho lưu trữ vĩnh viễn. Việc khôi phục chỉ áp dụng khi Android có trạng thái đã lưu phù hợp.

**5. Vì sao truyền `lessonId` thay vì cả entity Room vào key?**  
Key cần nhẹ, có thể serialize và ổn định; entity có thể lớn, đổi schema và lỗi thời. Room/repository là nguồn dữ liệu nghiệp vụ.

**6. `NavDisplay` có nhiệm vụ tự tải dữ liệu bài học từ Room không?**  
Không. Nó kết nối key/entry với content UI; ViewModel và repository chịu trách nhiệm lấy dữ liệu.

**7. `rememberSaveableStateHolderNavEntryDecorator` có làm `NavKey` trở thành `@Serializable` không?**  
Không. Nó quản lý state saveable bên trong entry; key tự nó vẫn phải đáp ứng yêu cầu serializer.

**8. Khi nào thêm `rememberViewModelStoreNavEntryDecorator`?**  
Khi ViewModel cần được scope theo từng `NavEntry` trên back stack, và cần bị clear khi entry tương ứng được pop.

**9. Trong Navigation 3, có mặc định đọc `lessonId` từ `SavedStateHandle` như Navigation 2 không?**  
Không nên giả định. Truyền key trực tiếp hoặc cấu hình factory/DI phù hợp để ViewModel nhận tham số.

**10. Có thể có hai entry cùng `LessonDetail("compose")` không?**  
Có thể thêm hai key bằng nhau vào danh sách, nhưng phải cân nhắc danh tính entry, state holder và UX. Nếu muốn nhiều phiên độc lập, thiết kế identity riêng và kiểm thử restore.

**11. Vì sao phải kiểm tra restore ngoài một unit test serialize JSON?**  
Vì UI runtime còn có owner, saved state registry và entry decorator. Serializer đúng là điều kiện cần, chưa đảm bảo toàn bộ cơ chế Android recreation đã hoạt động.

**12. Cách ngăn việc lưu ghi chú lần nữa chỉ do màn hình được dựng lại?**  
Đưa hành động lưu vào callback event; không gọi repository save trong thân composable hoặc effect chỉ phụ thuộc việc màn hình xuất hiện.

## 16. Tài liệu tham khảo chính thức

- [Android Developers — Get started with Navigation 3](https://developer.android.com/guide/navigation/navigation-3/get-started): artifact `navigation3-runtime`, `navigation3-ui`, Kotlin Serialization và yêu cầu xây dựng dự án.
- [Android Developers — Basic DSL Recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/basicdsl): ví dụ `@Serializable NavKey`, `rememberNavBackStack`, `NavDisplay` và `entryProvider`.
- [Android Developers — Basic Saveable Recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/basicsaveable): lưu back stack bằng các key có serializer.
- [Android Developers — Save and manage navigation state](https://developer.android.com/guide/navigation/navigation-3/save-state): yêu cầu `NavKey` + `@Serializable`, khôi phục sau configuration change/process death, viewmodel decorators.
- [Android Developers — rememberNavBackStack API](https://developer.android.com/reference/kotlin/androidx/navigation3/runtime/rememberNavBackStack.composable): Android overload, `SavedStateConfiguration` và hỗ trợ polymorphic serializer.
- [Android Developers — NavEntry decorators](https://developer.android.com/guide/navigation/navigation-3/naventrydecorators): `SaveableStateHolderNavEntryDecorator`, owner ViewModel, quản lý state khi pop.
- [Android Developers — Passing arguments to ViewModels](https://developer.android.com/guide/navigation/navigation-3/recipes/passingarguments): cách chuyển key sang ViewModel factory khi màn hình cần tham số.
- [Android Developers — Navigation 2 to Navigation 3 migration guide](https://developer.android.com/guide/navigation/navigation-3/migration-guide): khác biệt về mô hình điều hướng, lưu state và `NavDisplay`.
- [AndroidX Navigation 3 release notes](https://developer.android.com/jetpack/androidx/releases/navigation3): phiên bản ổn định và thay đổi API.
- [Kotlin — Serialization](https://kotlinlang.org/docs/serialization.html): plugin, `@Serializable` và serialization của sealed hierarchy.
- [Android Developers — Save UI state](https://developer.android.com/topic/libraries/architecture/saving-states): phân biệt state khôi phục của màn hình với dữ liệu bền vững.

**Điều cần ghi nhớ:** Trong Navigation 3, **khóa màn hình là dữ liệu**. Dùng `@Serializable data object` cho màn hình không có tham số và `@Serializable data class` cho màn hình cần ID; **mọi key trong back stack phải implement `NavKey`**. `rememberNavBackStack` giúp lưu/khôi phục lịch sử điều hướng; `NavDisplay` hiển thị nội dung tương ứng; `rememberSaveable`/decorator và ViewModel/Room quản lý **những loại state khác nhau**. Kiểm tra cả back stack, tham số và nội dung màn hình sau recreation thay vì chỉ kiểm tra điều hướng trong một phiên chạy.
