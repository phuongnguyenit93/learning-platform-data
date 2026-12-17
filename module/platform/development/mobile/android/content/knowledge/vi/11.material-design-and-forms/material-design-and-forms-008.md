# Thông báo kết quả bằng snackbar hoặc hộp thoại đúng ngữ cảnh

> **Chương:** Material và biểu mẫu  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức UI với ViewModel/Flow, lưu dữ liệu bằng Room, đồng bộ offline với WorkManager, kiểm thử và phát hành qua Google Play.

Một người dùng vừa thêm ghi chú, xóa ghi chú hoặc gửi biểu mẫu. Ứng dụng cần phản hồi rõ ràng, nhưng **không phải kết quả nào cũng đáng mở hộp thoại**. Sau khi lưu thành công, một thông điệp ngắn ở cạnh dưới màn hình thường là đủ; trước thao tác xóa khó phục hồi, người dùng có thể cần xác nhận; còn trường “Tiêu đề” bỏ trống thì nên báo lỗi ngay cạnh ô nhập, không che màn hình bằng dialog.

Trong Material Design 3 và Jetpack Compose, hai thành phần thường gặp là **Snackbar** và **AlertDialog**. Bài này chỉ ra cách chọn đúng theo mức độ quan trọng và khả năng hoàn tác, sau đó xây ví dụ Kotlin/Compose hoàn chỉnh. Những nguyên tắc này vẫn áp dụng khi kết quả thao tác đến từ Room, ViewModel/Flow hoặc WorkManager thay vì dữ liệu giả.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn Snackbar, AlertDialog hoặc lỗi inline theo mục đích, mức độ rủi ro và nhu cầu tương tác.
2. Tích hợp `SnackbarHost` và `SnackbarHostState` vào `Scaffold` của Material 3.
3. Gọi hàm suspend `showSnackbar()` từ coroutine và xử lý `SnackbarResult` khi có hành động như “Hoàn tác”.
4. Điều khiển `AlertDialog` bằng state, phân biệt **Hủy** với **Xác nhận**, tránh thực thi hành động phá hủy khi đóng dialog.
5. Hiển thị phản hồi **sau khi thao tác thực sự thành công**, không đánh đồng thành công của UI với lưu trữ bền vững.
6. Kiểm tra thông báo ở các trạng thái lỗi, thành công, hủy, xoay màn hình và hỗ trợ tiếp cận.

## 1. Chọn thông báo theo ngữ cảnh, không theo thói quen

Một quy tắc thực tế: **mức gián đoạn nên tương xứng với quyết định mà người dùng cần đưa ra**.

| Tình huống | Thành phần nên dùng | Lý do |
| --- | --- | --- |
| Lưu ghi chú thành công | **Snackbar** ngắn | Cung cấp phản hồi không chặn việc tiếp tục nhập liệu. |
| Xóa tạm thời một mục và có thể phục hồi | **Snackbar có “Hoàn tác”** | Người dùng được sửa lại mà không phải xác nhận trước nếu rủi ro thấp. |
| Xóa vĩnh viễn dữ liệu quan trọng, không có hoàn tác | **AlertDialog xác nhận trước** | Cần quyết định có chủ ý, hiển thị hậu quả và nút Hủy rõ ràng. |
| Trường “Tiêu đề” bắt buộc nhưng đang rỗng | **Lỗi inline** ngay dưới ô nhập | Người dùng biết chính xác trường nào cần sửa. |
| Mất mạng tạm thời khi đang ở màn hình và có thể thử lại | Snackbar có hành động **Thử lại** hoặc trạng thái lỗi trong UI | Cung cấp phản hồi kèm hành động phù hợp, không liên tục làm gián đoạn. |
| Đồng bộ nền tiếp tục sau khi người dùng rời màn hình | **Trạng thái bền vững trong UI**, hoặc thông báo hệ thống khi thực sự cần | Snackbar phụ thuộc màn hình đang hiển thị, không phải nơi lưu sự kiện bắt buộc phải đọc. |
| Biểu mẫu gửi thất bại với nhiều lỗi cần sửa | **Lỗi theo từng trường / thông báo lỗi trong màn hình** | Cần hiện các hướng dẫn sửa lỗi đủ lâu, không biến mất sau vài giây. |

**Snackbar** thường là phản hồi ngắn, không chặn tương tác chính. Nó có thể có **một hành động** ngắn như “Hoàn tác” hoặc “Thử lại”. Đừng dùng snackbar cho quyết định phức tạp với nhiều lựa chọn, điều khoản bắt buộc đọc hoặc lỗi cần thông tin dài.

**AlertDialog** là lớp hiển thị nổi, làm gián đoạn luồng tương tác để yêu cầu sự lựa chọn rõ ràng. Nó phù hợp khi rủi ro cao hoặc người dùng phải quyết định trước khi tiếp tục. Đừng lạm dụng dialog cho mọi thông báo “Thành công” vì người dùng phải bấm đóng liên tục.

**Lỗi inline** đặt cạnh trường nhập, với thông điệp có thể hành động như “Vui lòng nhập tiêu đề”. Nó không nên bị thay thế bằng một snackbar chung chung chỉ nói “Dữ liệu không hợp lệ”.

### Câu hỏi trước khi chọn

- Người dùng có **phải quyết định ngay** thì thao tác mới an toàn không? Nếu có, dùng dialog hoặc giao diện xác nhận chuyên biệt.
- Thao tác đã hoàn tất, chỉ cần xác nhận ngắn gọn? Dùng snackbar.
- Có hành động **Hoàn tác** thực sự khả dụng không? Snackbar có action có thể thay thế dialog trong trường hợp có thể phục hồi.
- Lỗi gắn trực tiếp với trường biểu mẫu nào? Đặt thông điệp tại trường đó.
- Thông tin cần **tồn tại lâu** hoặc phải được xem dù màn hình đã đóng? Lưu trạng thái/đơn vị công việc và dùng kênh phù hợp hơn snackbar.

## 2. Vị trí của Snackbar trong Scaffold

Trong Material 3, một `Scaffold` có slot `snackbarHost`. Tạo `SnackbarHostState` bằng `remember` rồi cung cấp cho `SnackbarHost`:

```kotlin
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember

@Composable
fun FeedbackScaffold() {
    val snackbarHostState = remember { SnackbarHostState() }

    Scaffold(
        snackbarHost = {
            SnackbarHost(hostState = snackbarHostState)
        }
    ) { innerPadding ->
        // Nội dung màn hình nhớ sử dụng innerPadding.
    }
}
```

Lưu ý: chỉ tạo `SnackbarHostState` chưa đủ để màn hình hiện snackbar; phải gắn nó vào host đang được hiển thị. `Scaffold` dành vùng cho những thành phần UI phổ biến và cung cấp `innerPadding` để nội dung không chồng lên thanh trên, thanh dưới hoặc khu vực hệ thống.

`showSnackbar()` là **hàm suspend**. Nếu gọi từ `onClick` của Compose (callback không phải hàm suspend), cần một coroutine:

```kotlin
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch

// Trong một @Composable đã tạo snackbarHostState:
val scope = rememberCoroutineScope()

Button(
    onClick = {
        scope.launch {
            snackbarHostState.showSnackbar(
                message = "Đã lưu thay đổi"
            )
        }
    }
) {
    Text("Lưu")
}
```

Đoạn code này minh họa **kỹ thuật hiển thị**, không phải logic lưu. Trong ứng dụng thật, **đừng** chỉ hiện “Đã lưu” vì người dùng vừa chạm nút; phải đợi việc lưu thực sự thành công.

### showSnackbar() chờ đến khi thông báo kết thúc

`SnackbarHostState.showSnackbar()` tạm treo coroutine cho đến khi snackbar biến mất hoặc người dùng nhấn action. Một host chỉ hiển thị tối đa **một snackbar tại một thời điểm**; các lần gọi mới có thể xếp hàng. Do đó:

- Không dùng vòng lặp phát snackbar liên tục, khiến người dùng phải đọc nhiều thông báo cũ.
- Không dùng `Thread.sleep()` để “đợi snackbar”; coroutine có cơ chế treo riêng.
- Nếu coroutine gọi `showSnackbar` bị hủy, snackbar tương ứng có thể được gỡ khỏi màn hình hoặc hàng đợi.
- Nếu màn hình bị bỏ khỏi composition, `rememberCoroutineScope` gắn với màn hình đó bị hủy; đừng dùng snackbar làm bằng chứng duy nhất cho kết quả quan trọng.

## 3. Snackbar có hành động: Hoàn tác hoặc Thử lại

Khi cung cấp `actionLabel`, `showSnackbar` trả về `SnackbarResult.ActionPerformed` nếu người dùng bấm action, hoặc `SnackbarResult.Dismissed` khi thông báo kết thúc theo cách khác.

Ví dụ minh họa một thao tác xóa **có thể khôi phục**. Giả sử repository đã hỗ trợ `delete` và `restore`, đồng thời `note` là bản ghi cần xóa:

```kotlin
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarResult
import kotlinx.coroutines.launch

scope.launch {
    try {
        repository.delete(note)

        val result = snackbarHostState.showSnackbar(
            message = "Đã chuyển ghi chú vào thùng rác",
            actionLabel = "Hoàn tác",
            withDismissAction = true,
            duration = SnackbarDuration.Long
        )

        if (result == SnackbarResult.ActionPerformed) {
            repository.restore(note)
        }
    } catch (e: java.io.IOException) {
        snackbarHostState.showSnackbar("Không thể thay đổi ghi chú")
    }
}
```

Đây là **đoạn tích hợp minh họa**, chưa phải lớp hoàn chỉnh: cần repository có hoạt động xóa mềm/khôi phục an toàn. Thực tế, nên phân biệt rõ lỗi repository, lỗi khôi phục và sự kiện hủy coroutine (xem mục 7). Đừng biến thao tác xóa **không thể phục hồi** thành nút “Hoàn tác” giả.

Các tùy chọn quan trọng:

| Tham số / Kết quả | Vai trò |
| --- | --- |
| `message` | Nội dung ngắn, cụ thể, nói về kết quả đã xảy ra. |
| `actionLabel` | Nhãn hành động, ví dụ “Hoàn tác”, “Thử lại”; nên ngắn, rõ ý. |
| `withDismissAction = true` | Hiện nút đóng riêng khi phù hợp; đặc biệt hữu ích về accessibility cho snackbar hiển thị vô thời hạn. |
| `SnackbarDuration.Short` | Phản hồi không có action, ít cần thời gian đọc. |
| `SnackbarDuration.Long` | Cho người dùng thêm thời gian nhận biết và chọn action. |
| `SnackbarDuration.Indefinite` | Chỉ dùng khi có lý do rõ ràng; nên cấp cách đóng và đảm bảo người dùng không mắc kẹt. |
| `ActionPerformed` / `Dismissed` | Phân biệt bấm action với hết thời gian hoặc đóng thông báo. |

Trong Material 3, **khi có `actionLabel` mà không đặt `duration`, thời lượng mặc định có thể là `Indefinite`**. Vì vậy ví dụ cố ý đặt `SnackbarDuration.Long`. Với yêu cầu người dùng có quyền thao tác dù cần thêm thời gian (TalkBack, hỗ trợ tiếp cận), cân nhắc thiết kế phù hợp và `withDismissAction`.

**Không lạm dụng kết quả Dismissed:** đóng snackbar không đồng nghĩa người dùng “đồng ý” hoặc đã đọc thông báo. Những quyết định buộc xác nhận phải được thực hiện bằng một cơ chế lựa chọn tường minh.

## 4. AlertDialog: hỏi trước hành động rủi ro

Trong Compose Material 3, `AlertDialog` cung cấp các slot `title`, `text`, `confirmButton`, `dismissButton` và `onDismissRequest`. Hộp thoại chỉ hiển thị khi state do màn hình sở hữu yêu cầu.

```kotlin
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@Composable
fun DeleteConfirmation(
    onDeleteConfirmed: () -> Unit
) {
    var showDialog by remember { mutableStateOf(false) }

    TextButton(onClick = { showDialog = true }) {
        Text("Xóa dữ liệu")
    }

    if (showDialog) {
        AlertDialog(
            onDismissRequest = { showDialog = false },
            title = { Text("Xóa dữ liệu?") },
            text = {
                Text("Dữ liệu sẽ bị xóa và không thể hoàn tác.")
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        showDialog = false
                        onDeleteConfirmed()
                    }
                ) {
                    Text("Xóa")
                }
            },
            dismissButton = {
                TextButton(onClick = { showDialog = false }) {
                    Text("Hủy")
                }
            }
        )
    }
}
```

Phân biệt rõ các callback:

- `onDismissRequest`: đóng dialog nếu người dùng bấm ngoài vùng dialog, nhấn Back hoặc hệ thống yêu cầu đóng (theo cấu hình). **Không thực hiện xóa** ở đây.
- `dismissButton`: đóng mà không thực hiện thao tác.
- `confirmButton`: gọi hành động chỉ sau khi người dùng chọn nút xác nhận.
- `showDialog`: state xác định hộp thoại có xuất hiện hay không. Không gọi mở dialog trực tiếp từ phần thân composable trên mỗi lần recomposition.

Dòng xác nhận nên cho biết **thứ bị tác động** và **hậu quả**. Nút “Xóa” rõ ràng hơn “OK”, “Đồng ý” không có ngữ cảnh. Hãy thiết kế dialog ngắn, có đường thoát, không đòi người dùng xác nhận nhiều lần cho cùng một thao tác nhỏ.

Nếu xác nhận khởi tạo một tác vụ bất đồng bộ, việc **đóng dialog** và **thành công của tác vụ** là hai chuyện khác nhau: có thể đóng dialog khi xác nhận, hiển thị trạng thái đang thực hiện, và chỉ báo thành công sau khi repository hoàn tất. Nếu thao tác thất bại, hiển thị lỗi phù hợp để người dùng tiếp tục xử lý; không báo thành công quá sớm.

## 5. Mã Compose hoàn chỉnh: lưu bằng snackbar, xóa bằng dialog

Ví dụ sau xây màn hình ghi chú sử dụng **dữ liệu trong bộ nhớ** để tập trung học phản hồi giao diện:

- Nhập tiêu đề hợp lệ và nhấn **Thêm ghi chú**: danh sách được cập nhật rồi hiện snackbar “Đã thêm vào danh sách mẫu”.
- Để trống tiêu đề: ô nhập chuyển sang trạng thái lỗi, kèm lời nhắc ngay dưới ô.
- Nhấn **Xóa** một ghi chú: hiện dialog xác nhận. Nhấn **Hủy** không thay đổi danh sách; nhấn **Xóa** sẽ loại ghi chú khỏi danh sách mẫu.

> Đây là ví dụ UI chạy tại chỗ, **không ghi Room hoặc server**. Chuỗi “Đã thêm vào danh sách mẫu” vì vậy không khẳng định dữ liệu đã được lưu bền vững. Khi Activity bị tạo lại, danh sách tạo bằng `remember` có thể quay về dữ liệu ban đầu; phần chuyển sang ViewModel/Room được bàn ở mục 7.

Đặt mã sau trong `MainActivity.kt` của dự án Compose Material 3. Thay `package` theo package của bạn. Giả định project đã có plugin Compose, các dependency `activity-compose`, Material 3 và Foundation cần thiết.

```kotlin
package com.example.feedbackdemo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

data class Note(val id: Long, val title: String)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    NotesFeedbackDemo()
                }
            }
        }
    }
}

@Composable
fun NotesFeedbackDemo() {
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    val notes = remember {
        mutableStateListOf(
            Note(id = 1L, title = "Kế hoạch học Compose"),
            Note(id = 2L, title = "Ghi chú mua sắm")
        )
    }
    var nextId by remember { mutableStateOf(3L) }
    var title by rememberSaveable { mutableStateOf("") }
    var titleHasError by rememberSaveable { mutableStateOf(false) }
    var noteToDelete by remember { mutableStateOf<Note?>(null) }

    Scaffold(
        snackbarHost = {
            SnackbarHost(hostState = snackbarHostState)
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(16.dp)
        ) {
            Text(
                text = "Ghi chú",
                style = MaterialTheme.typography.headlineSmall
            )
            Spacer(modifier = Modifier.height(12.dp))

            OutlinedTextField(
                value = title,
                onValueChange = { newValue ->
                    title = newValue
                    if (newValue.isNotBlank()) titleHasError = false
                },
                label = { Text("Tiêu đề") },
                isError = titleHasError,
                supportingText = {
                    if (titleHasError) {
                        Text("Vui lòng nhập tiêu đề ghi chú")
                    }
                },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )

            Button(
                onClick = {
                    val trimmedTitle = title.trim()
                    if (trimmedTitle.isEmpty()) {
                        titleHasError = true
                    } else {
                        notes.add(Note(id = nextId, title = trimmedTitle))
                        nextId += 1L
                        title = ""
                        titleHasError = false

                        scope.launch {
                            snackbarHostState.showSnackbar(
                                message = "Đã thêm vào danh sách mẫu"
                            )
                        }
                    }
                }
            ) {
                Text("Thêm ghi chú")
            }

            Spacer(modifier = Modifier.height(12.dp))

            if (notes.isEmpty()) {
                Text("Danh sách đang trống")
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    items(notes, key = { it.id }) { note ->
                        Card(modifier = Modifier.fillMaxWidth()) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(12.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = note.title,
                                    modifier = Modifier.weight(1f)
                                )
                                TextButton(onClick = {
                                    noteToDelete = note
                                }) {
                                    Text("Xóa")
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    noteToDelete?.let { selected ->
        AlertDialog(
            onDismissRequest = { noteToDelete = null },
            title = { Text("Xóa ghi chú?") },
            text = {
                Text(
                    "Xóa “${selected.title}” khỏi danh sách mẫu? " +
                        "Ví dụ này không có nút hoàn tác."
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        notes.removeAll { it.id == selected.id }
                        noteToDelete = null
                    }
                ) {
                    Text("Xóa")
                }
            },
            dismissButton = {
                TextButton(onClick = { noteToDelete = null }) {
                    Text("Hủy")
                }
            }
        )
    }
}
```

Trong ví dụ, mỗi bản ghi có ID cố định hoặc được tăng dần, dùng làm `key` của danh sách. `mutableStateListOf` là một danh sách Compose theo dõi thay đổi nên thêm/xóa phần tử cập nhật giao diện. Tuy nhiên danh sách này **không tự lưu bền vững**: ứng dụng thực cần ViewModel/repository/Room.

`rememberSaveable` chỉ dùng cho chuỗi nhập và cờ lỗi đơn giản. `noteToDelete` là state tạm của dialog; nếu cấu hình đổi khi dialog đang mở, ví dụ này có thể đóng dialog thay vì khôi phục lựa chọn. Khi cần giữ sự kiện/xác nhận qua tái tạo màn hình hoặc tiến trình, thiết kế state holder phù hợp và dùng ID có thể lưu, không cố lưu nguyên đối tượng phức tạp tùy ý.

**Vì sao mẫu không hiển thị snackbar sau khi nhấn “Hủy”?** Vì người dùng không thực hiện thay đổi nào; việc đóng dialog đã là phản hồi đủ rõ. Sau khi xác nhận “Xóa”, danh sách thay đổi ngay và dialog đóng; có thể bổ sung snackbar xác nhận nếu nhu cầu sản phẩm đòi hỏi, nhưng tránh lặp thông báo không cần thiết.

## 6. Khi biểu mẫu có lỗi: ưu tiên thông báo tại ô nhập

Ở ví dụ trên, nếu `title.trim().isEmpty()`, ứng dụng **không** mở dialog và cũng **không** phát snackbar “Lỗi”. Nó đặt:

```kotlin
OutlinedTextField(
    value = title,
    onValueChange = {
        title = it
        if (it.isNotBlank()) titleHasError = false
    },
    label = { Text("Tiêu đề") },
    isError = titleHasError,
    supportingText = {
        if (titleHasError) {
            Text("Vui lòng nhập tiêu đề ghi chú")
        }
    }
)
```

Cách này cho biết **đúng trường cần sửa** và tránh làm mất ngữ cảnh nhập. Với biểu mẫu nhiều trường, nên lưu trạng thái lỗi theo từng trường (ví dụ `titleError`, `emailError`, `dateError`), chỉ chuyển sang trạng thái hợp lệ sau khi kiểm tra dữ liệu tương ứng.

Phân biệt một số loại phản hồi biểu mẫu:

| Trường hợp | Phản hồi phù hợp |
| --- | --- |
| Tiêu đề rỗng trước khi lưu | Đánh dấu ô và đưa thông điệp ngắn ngay tại chỗ. |
| Địa chỉ email sai định dạng | Giải thích ràng buộc gần trường email, không chỉ nói “Đã xảy ra lỗi”. |
| Dữ liệu hợp lệ nhưng lưu database thất bại | Giữ dữ liệu người dùng đã nhập; hiển thị thông báo lỗi khả dụng và cách thử lại. |
| Lưu vào Room đã hoàn tất | Cập nhật trạng thái UI, hiện snackbar thành công nếu hữu ích. |
| Công việc nền đang xử lý và sẽ xong sau | Hiển thị trạng thái “Đang đồng bộ”/“Đã xếp hàng”, không nói “Đã đồng bộ” trước khi Worker thực sự hoàn tất. |

**Thời điểm hiển thị lỗi:** Bạn có thể kiểm tra khi người dùng rời trường hoặc khi bấm nút gửi; tránh hiển thị hàng loạt lỗi ngay khi vừa mở biểu mẫu chưa thao tác. Với lỗi từ server, có thể phải giữ thông báo rõ hơn một snackbar ngắn, đặc biệt nếu nó yêu cầu sửa nhiều dữ liệu.

Một nguyên tắc thực tiễn: **đừng xóa văn bản vừa nhập chỉ vì thao tác lưu thất bại**. Trong ví dụ dữ liệu giả, ô nhập được xóa sau khi thêm thành công vào danh sách. Khi làm việc thật với repository, chỉ xóa khi nhận kết quả thành công, hoặc giữ bản nháp để người dùng sửa và thử lại.

## 7. Kết nối ViewModel, Room và Flow: khi nào được báo “Đã lưu”?

Trong ứng dụng thật, sự kiện chạm nút và kết quả nghiệp vụ không phải cùng một thời điểm:

```mermaid
flowchart LR
    A["Người dùng nhấn Lưu"] --> B["Kiểm tra dữ liệu"]
    B --> C{"Hợp lệ?"}
    C -->|Không| D["Lỗi inline tại ô nhập"]
    C -->|Có| E["ViewModel gọi Repository/Room"]
    E --> F{"Kết quả"}
    F -->|Thành công| G["Cập nhật UI; Snackbar ngắn"]
    F -->|Lỗi cần sửa| H["Giữ dữ liệu; hiển thị lỗi"]
    F -->|Đang đồng bộ nền| I["Trạng thái Pending/Syncing; WorkManager"]
```

Cách tiếp cận có trách nhiệm rõ ràng:

1. **Composable** nhận sự kiện, hiển thị trạng thái từ ViewModel và hiển thị snackbar/dialog theo yêu cầu.
2. **ViewModel** kiểm tra dữ liệu thuộc nghiệp vụ, gọi repository, cập nhật `UiState` để phản ánh Loading/Success/Error.
3. **Repository/Room** thực hiện thao tác ghi và báo kết quả. Thành công của việc ghi cục bộ **không chứng minh** dữ liệu đã được tải lên server.
4. **WorkManager**, khi có yêu cầu đồng bộ cần bền vững, quản lý công việc độc lập với vòng đời màn hình; UI theo dõi trạng thái công việc chứ không dùng snackbar như một hàng đợi tin nhắn đáng tin cậy.

Ví dụ luồng ý tưởng:

```kotlin
sealed interface SaveState {
    data object Idle : SaveState
    data object Saving : SaveState
    data object SavedLocally : SaveState
    data class Failed(val message: String) : SaveState
}
```

Đối với ứng dụng offline-first, `SavedLocally` và `SyncedToServer` nên là **hai ý nghĩa riêng**. Một snackbar nói “Đã lưu trên thiết bị” là đúng nếu Room đã ghi thành công, trong khi “Đã đồng bộ lên đám mây” chỉ đúng sau khi có kết quả đồng bộ thực sự.

### Không nuốt hủy coroutine

Khi gọi repository từ `viewModelScope`, hãy giữ nguyên `CancellationException`. Ví dụ phương thức trong ViewModel, giả sử `repository.insert(title)` là một hàm suspend:

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import java.io.IOException

fun saveNote(title: String) {
    viewModelScope.launch {
        _saveState.value = SaveState.Saving
        try {
            repository.insert(title)
            _saveState.value = SaveState.SavedLocally
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (e: IOException) {
            _saveState.value = SaveState.Failed(
                "Không thể lưu ghi chú. Hãy thử lại."
            )
        }
    }
}
```

Đoạn trên là **một phần của ViewModel**, giả sử các trường `repository`, `_saveState` và import `viewModelScope` đã được khai báo. Trong sản phẩm thật cần xử lý những loại lỗi DB phù hợp (không mặc định mọi lỗi Room đều là `IOException`), phân biệt trạng thái theo mỗi yêu cầu để tránh tác vụ cũ ghi đè tác vụ mới, và định nghĩa giao thức thông báo rõ ràng.

Thông báo ngắn phát ra từ ViewModel cũng cần được thiết kế theo vòng đời UI. Nếu sử dụng `SharedFlow` với `replay = 0` cho sự kiện snackbar, khi không có collector, sự kiện **có thể bị bỏ lỡ**. Nếu người dùng **bắt buộc phải biết** kết quả (chẳng hạn dữ liệu đồng bộ thất bại vĩnh viễn), hãy lưu kết quả trong `StateFlow`/database và cho UI đánh dấu đã xem hoặc xử lý bằng cơ chế đáng tin cậy khác.

### Thu thập sự kiện snackbar theo vòng đời

Mẫu tích hợp có thể trông như sau khi ViewModel cung cấp `transientMessages: Flow<String>` cho các thông điệp **không quan trọng nếu người dùng không thấy lúc màn hình ở nền**:

```kotlin
@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val snackbarHostState = remember { SnackbarHostState() }
    val owner = LocalLifecycleOwner.current

    LaunchedEffect(owner, viewModel, snackbarHostState) {
        owner.lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            viewModel.transientMessages.collect { message ->
                snackbarHostState.showSnackbar(message)
            }
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { innerPadding ->
        // Hiển thị nội dung NotesScreen bằng UiState và innerPadding.
    }
}
```

Đoạn này là khung minh họa, **chưa biên dịch độc lập**: cần lớp `NotesViewModel`, các import `LocalLifecycleOwner`, `LaunchedEffect`, `Lifecycle`, `repeatOnLifecycle` và Flow. `repeatOnLifecycle` hủy collector khi Lifecycle xuống dưới STARTED và tạo lại khi trở về STARTED. Nếu sự kiện chỉ phát trong lúc dừng thu thập, `SharedFlow(replay = 0)` không có nghĩa vụ phát lại nó. **Không phát lại snackbar thành công mỗi khi màn hình được tạo lại chỉ vì `UiState` vẫn mang giá trị Saved**; dùng dấu trạng thái đã xử lý hoặc thiết kế riêng cho thông điệp ngắn.

### Tránh các thông báo cạnh tranh nhau

`SnackbarHostState` tuần tự hóa hiển thị, nhưng không tự quyết định thông điệp nào còn hữu ích. Khi người dùng thực hiện nhanh nhiều thao tác, thông báo “Đã lưu bản cũ” có thể xuất hiện sau khi trạng thái đã thay đổi. Cân nhắc gộp các thông báo giống nhau, không xếp hàng vô hạn, hoặc dùng một trạng thái đang hiển thị có thể cập nhật. Với thao tác thay thế nhau (như tìm kiếm), chỉ hiển thị kết quả thuộc yêu cầu còn hiệu lực.

## 8. Khả năng tiếp cận và ngôn ngữ thông báo

Snackbar và dialog phải dễ hiểu khi người dùng sử dụng TalkBack, kích thước chữ lớn, màn hình nhỏ hoặc cần thêm thời gian đọc.

- **Dùng thông điệp cụ thể:** “Đã lưu ghi chú trên thiết bị” tốt hơn “Thành công”. “Không thể kết nối; thử lại” hữu ích hơn “Lỗi!”.
- **Không chỉ dựa vào màu:** biểu mẫu cần cả `isError` lẫn nội dung `supportingText`, không chỉ đổi viền thành đỏ.
- **Nút phải mô tả hành động:** “Xóa”, “Hủy”, “Hoàn tác”, “Thử lại”; tránh chỉ dùng “Có/Không” khi hậu quả chưa rõ.
- **Không nhồi nhiều hành động vào snackbar:** nếu người dùng phải đọc lời giải thích dài hoặc chọn nhiều phương án, hãy dùng nội dung màn hình hoặc dialog thích hợp.
- **Cho phép người dùng có đủ thời gian:** thiết kế thời lượng snackbar tương xứng với nội dung/action; nếu dùng `Indefinite`, nên có nút đóng dễ truy cập.
- **Tôn trọng ngôn ngữ ứng dụng:** chuỗi nên chuyển vào tài nguyên `strings.xml` để có thể dịch và thống nhất, thay vì hard-code khi phát hành.
- **Giữ thao tác quan trọng có thể truy cập lại:** trạng thái lỗi hoặc hành động quan trọng không nên chỉ tồn tại trong một snackbar dễ bỏ lỡ.
- **Kiểm tra tương tác với bàn phím:** khi keyboard đang mở, snackbar không được che khuất thông tin mà người dùng buộc phải đọc hoặc hành động chính.

Khi dùng dialog xác nhận xóa, đừng tự động loại bỏ đường thoát. Nếu có thao tác thật sự không thể hủy trong quá trình thực thi, UI nên nói rõ trạng thái và lý do thay vì chỉ vô hiệu hóa mọi điều khiển mà không giải thích.

## 9. Các sai lầm thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Bấm nút nhưng snackbar không hiện | Có `SnackbarHostState` nhưng quên gắn `SnackbarHost` vào `Scaffold`, hoặc gọi từ scope bị hủy. | Kiểm tra host và scope đang hoạt động. |
| Không gọi được `showSnackbar` trong `onClick` | `showSnackbar` là suspend, `onClick` không phải. | Gọi trong `rememberCoroutineScope().launch` hoặc coroutine có chủ sở hữu thích hợp. |
| Snackbar có action hiển thị mãi | Material 3 có thể dùng thời lượng mặc định `Indefinite` khi có `actionLabel`. | Đặt `duration` rõ ràng và cung cấp nút đóng khi cần. |
| Nhấn Hủy mà ghi chú vẫn bị xóa | Gọi xóa ở `onDismissRequest` hoặc trước khi dialog được xác nhận. | Chỉ xóa trong callback của nút xác nhận. |
| Dialog cứ mở lại sau khi đã đóng | Điều kiện hiển thị tính trực tiếp từ một state/sự kiện chưa được xóa. | Sở hữu state hiển thị và đóng nó rõ ràng; không phát dialog trong phần thân composable. |
| Báo “Đã lưu” nhưng Room thất bại | Hiển thị snackbar ngay khi click, không chờ kết quả ghi. | Chỉ phát xác nhận sau khi repository thành công. |
| Lỗi nhập tiêu đề chỉ xuất hiện vài giây rồi mất | Dùng snackbar thay cho lỗi inline ở ô nhập. | Hiện `isError` và `supportingText` cho trường liên quan. |
| Snackbar cũ che kết quả mới | Gửi nhiều thông điệp vào hàng đợi mà không quản lý mức độ mới. | Giới hạn thông báo, gộp sự kiện hoặc dùng state phù hợp. |
| Xoay màn hình lại hiện “Đã lưu” | Dùng `UiState.Success` lâu dài như trigger một lần mà không quản lý tiêu thụ. | Tách trạng thái bền vững và sự kiện thông báo ngắn. |
| Chạm “Hoàn tác” nhưng dữ liệu không trở lại | Chỉ xử lý UI, repository không có cơ chế khôi phục thật. | Thiết kế thao tác xóa mềm/khôi phục giao dịch đúng trước khi hứa hoàn tác. |
| App hiện lỗi đỏ khi hủy ViewModelScope | Bắt rộng `Exception` và coi `CancellationException` là lỗi nghiệp vụ. | Truyền tiếp `CancellationException`, chỉ hiển thị lỗi thực sự cần xử lý. |

**Không dùng dialog cho thông báo thành công có tần suất cao.** Người dùng cần tiếp tục công việc mà không phải đóng một lớp UI sau mỗi thao tác. Ngược lại, đừng dùng snackbar để “xin xác nhận” một việc xóa không thể cứu vãn; snackbar xuất hiện **sau** thao tác và có thể biến mất, nên không thay thế đồng ý chủ động.

## 10. Thử nghiệm trên thiết bị và trong Compose UI Test

Với ví dụ `NotesFeedbackDemo`, kiểm thử thủ công theo thứ tự:

1. **Bấm Thêm ghi chú khi tiêu đề rỗng:** không thêm mục mới; viền ô nhập chuyển trạng thái lỗi và thông điệp “Vui lòng nhập tiêu đề ghi chú” xuất hiện ngay dưới ô.
2. **Nhập “Ghi chú thử” rồi bấm Thêm ghi chú:** danh sách thêm đúng một mục, ô nhập được xóa và snackbar “Đã thêm vào danh sách mẫu” xuất hiện ở cạnh dưới.
3. **Nhấn Xóa rồi chọn Hủy:** dialog đóng; danh sách không thay đổi.
4. **Nhấn Xóa rồi xác nhận Xóa:** dialog đóng; đúng mục đã chọn biến mất, không vô tình xóa mục khác.
5. **Bấm Back hoặc chạm ngoài dialog:** nếu dialog cho phép đóng theo cấu hình mặc định, kết quả giống Hủy, không xóa dữ liệu.
6. **Nhập nhiều lần, xoay màn hình, đổi Dark Theme/tăng cỡ chữ:** kiểm tra không che mất nút chính; đồng thời xác nhận giới hạn của dữ liệu in-memory và `rememberSaveable` như đã giải thích.
7. **Bật TalkBack:** nghe nhãn của trường, nội dung lỗi và các nút Xóa/Hủy; kiểm tra snackbar đọc được và không buộc phải bấm quá nhanh.

Một số kiểm tra có thể được tự động hóa bằng Compose UI test nếu dự án đã cấu hình thư viện và test runner phù hợp:

```kotlin
// Phần thân minh họa của một instrumentation test có Compose test rule.
@get:Rule
val composeRule = createAndroidComposeRule<MainActivity>()

@Test
fun emptyTitleShowsInlineError() {
    composeRule.onNodeWithText("Thêm ghi chú").performClick()
    composeRule.onNodeWithText("Vui lòng nhập tiêu đề ghi chú")
        .assertIsDisplayed()
}

@Test
fun cancelDeleteKeepsNote() {
    composeRule.onAllNodesWithText("Xóa")[0].performClick()
    composeRule.onNodeWithText("Xóa ghi chú?").assertIsDisplayed()
    composeRule.onNodeWithText("Hủy").performClick()
    composeRule.onNodeWithText("Kế hoạch học Compose").assertIsDisplayed()
}
```

Đây là **đoạn minh họa**, chưa phải lớp test độc lập; cần đặt trong `androidTest`, thêm imports như `Rule`, `Test`, `createAndroidComposeRule`, `onNodeWithText`, `onAllNodesWithText`, `performClick` và `assertIsDisplayed`. Khi kiểm thử xóa, test cần xác định rõ đúng nút “Xóa” được chọn; thay vì dựa vào vị trí `[0]` trong dự án thật, nên gắn semantics/test tag mô tả từng ghi chú để thao tác ổn định hơn. Không chạy Gradle đồng nghĩa các ví dụ đang được kiểm tra theo cấu trúc và tài liệu API, **chưa được xác minh bằng build thực tế**.

## 11. Bài thực hành: chọn đúng hình thức phản hồi

**Tình huống:** Một màn hình “Ghi chú cá nhân” có ô tiêu đề, nút lưu vào Room, nút xóa ghi chú và trạng thái đồng bộ nền qua WorkManager. Dữ liệu có thể được lưu cục bộ trước khi đồng bộ server; kết nối mạng có thể gián đoạn. Nhóm muốn giao diện rõ ràng nhưng tránh những hộp thoại gây phiền.

**Yêu cầu:**

1. Với mỗi tình huống sau, chọn **Snackbar**, **AlertDialog**, **lỗi inline** hoặc **trạng thái bền vững trên màn hình** và giải thích ngắn: tiêu đề rỗng; Room lưu thành công; mất mạng khi đang đồng bộ; xóa không thể hoàn tác; xóa có thể khôi phục; xác thực bắt buộc trước hành động nhạy cảm.
2. Viết một `Scaffold` chứa `SnackbarHost` và nút `Lưu`; chỉ hiện snackbar sau khi hàm lưu suspend thực sự thành công.
3. Thêm `AlertDialog` cho thao tác xóa không hoàn tác, bảo đảm `onDismissRequest` và nút Hủy **không xóa dữ liệu**.
4. Giả sử có thao tác xóa mềm `deleteSoft(note)` và `restore(note)`, thay dialog bằng snackbar có action `Hoàn tác`. Nêu cách xử lý hai giá trị `SnackbarResult`.
5. Phân biệt thông điệp “Đã lưu trên thiết bị” và “Đã đồng bộ lên server”. Với công việc WorkManager hoàn tất trong khi màn hình đã đóng, làm thế nào để người dùng xem kết quả khi trở lại?
6. Viết ít nhất ba ca kiểm thử cho các trường hợp lỗi, hủy dialog và snackbar có action.

### Tự đối chiếu sau khi làm

| Tình huống | Lựa chọn và lý do |
| --- | --- |
| Tiêu đề trống | **Lỗi inline** ở ô tiêu đề: chỉ rõ chỗ cần sửa. |
| Room ghi thành công | **Snackbar ngắn** hoặc thay đổi trạng thái UI: kết quả đã xảy ra, không cần người dùng quyết định thêm. |
| Mất mạng trong lúc đồng bộ | **Trạng thái Pending/Offline** trong UI; có thể thêm snackbar khi đang ở màn hình và có hành động phù hợp. |
| Xóa thật sự không thể hoàn tác | **AlertDialog trước khi xóa** để xác nhận hậu quả. |
| Xóa mềm có thể phục hồi | **Snackbar với Hoàn tác** sau khi xóa mềm thành công; không nhất thiết bắt xác nhận trước. |
| Xác thực lại trước thao tác nhạy cảm | **Luồng xác thực chuyên biệt hoặc hệ thống**, không dùng snackbar như một cách xin đồng ý. |

Một phần lời giải về snackbar sau lưu:

```kotlin
scope.launch {
    try {
        repository.save(title) // suspend: chỉ thành công khi lưu cục bộ hoàn tất.
        snackbarHostState.showSnackbar("Đã lưu trên thiết bị")
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (e: IOException) {
        snackbarHostState.showSnackbar("Lưu thất bại, hãy thử lại")
    }
}
```

Đoạn minh họa giả định đã khai báo `scope`, `repository`, `title`, `snackbarHostState` và các import cần thiết. Repository thực tế có thể ném loại lỗi khác `IOException`; phải xử lý theo hợp đồng API, không bắt bừa mọi exception rồi che lỗi. Khi request có thể mất lâu, nên hiển thị `Saving` và ngăn nhấn gửi trùng theo yêu cầu nghiệp vụ.

Một phần lời giải về nút Hoàn tác:

```kotlin
val result = snackbarHostState.showSnackbar(
    message = "Đã chuyển vào thùng rác",
    actionLabel = "Hoàn tác",
    duration = SnackbarDuration.Long,
    withDismissAction = true
)
when (result) {
    SnackbarResult.ActionPerformed -> repository.restore(note)
    SnackbarResult.Dismissed -> Unit
}
```

Chỉ dùng mẫu này khi `deleteSoft` đã thành công và `restore` thật sự có thể phục hồi đúng dữ liệu. Với `Dismissed`, hành động xóa mềm được giữ; việc đóng snackbar không đồng nghĩa người dùng đã xác nhận xóa vĩnh viễn. Khi người dùng trở lại sau khi màn hình đóng, nên đọc lại trạng thái công việc từ Room/WorkManager hoặc trạng thái lưu bền vững, **không chờ một snackbar cũ được phát lại**.

## Ghi nhớ

**Snackbar xác nhận kết quả ngắn, không chặn công việc; AlertDialog yêu cầu quyết định rõ ràng trước thao tác quan trọng; lỗi inline hướng người dùng sửa đúng trường biểu mẫu.** Trong Compose Material 3, sử dụng `Scaffold` + `SnackbarHostState` + `showSnackbar()` cho thông báo ngắn, và dùng state cùng `AlertDialog` cho xác nhận. Chỉ hiển thị thông báo “thành công” khi tác vụ thật đã hoàn tất; phân biệt lưu Room với đồng bộ server. Tôn trọng vòng đời, khả năng tiếp cận và tránh biến snackbar thành nơi lưu các kết quả bắt buộc phải đọc.

### Tài liệu tham khảo chính thức

- [Android Developers — Snackbar trong Jetpack Compose](https://developer.android.com/develop/ui/compose/components/snackbar): `SnackbarHostState`, `showSnackbar`, action và thời lượng.
- [Android Developers — SnackbarHostState Material 3 API](https://developer.android.com/reference/kotlin/androidx/compose/material3/SnackbarHostState): xử lý hàng đợi, `SnackbarResult`, hủy coroutine và `withDismissAction`.
- [Android Developers — Dialog trong Jetpack Compose](https://developer.android.com/develop/ui/compose/components/dialog): `AlertDialog`, các nút và xử lý đóng dialog.
- [Android Developers — Text fields trong Compose](https://developer.android.com/develop/ui/compose/text/user-input): biểu mẫu và xử lý nhập văn bản.
- [Android Developers — OutlinedTextField Material 3 API](https://developer.android.com/reference/kotlin/androidx/compose/material3/OutlinedTextField.composable): `isError` và `supportingText`.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state, recomposition, state hoisting và lưu trạng thái UI.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): kiểm tra thành phần giao diện và tương tác.
