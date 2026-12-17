# Kiểm tra bố cục khi tiêu đề dài và nội dung không vừa màn hình

Một màn hình ghi chú có thể trông gọn gàng khi tiêu đề chỉ là “Mua sữa” và nội dung dài hai dòng. Nhưng khi người dùng nhập tiêu đề nhiều câu, tăng cỡ chữ hệ thống hoặc mở ứng dụng trên thiết bị nhỏ theo chiều ngang, giao diện **Jetpack Compose** có thể bị cắt chữ, đẩy nút thao tác ra ngoài màn hình hoặc tạo vùng cuộn khó sử dụng. Đây là vấn đề của **ràng buộc kích thước (layout constraints)**, cách bố trí thành phần và cách kiểm thử, không đơn thuần là chọn phông chữ nhỏ hơn.

Bài thuộc chương **Nền tảng Compose** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, tổ chức màn hình qua **ViewModel/luồng dữ liệu**, lưu ghi chú bằng **Room**, hỗ trợ đồng bộ ngoại tuyến và tác vụ nền qua **WorkManager**, kiểm thử trên thiết bị trước khi phát hành. Ở bài này, chúng ta tập trung vào **màn hình hiển thị và kiểm tra bố cục**; các công cụ lưu trữ và đồng bộ được nhắc đến để giải thích vì sao nội dung dài có thể đến từ nhiều nguồn.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Giải thích cách kích thước do phần tử cha cung cấp ảnh hưởng đến việc xuống dòng của `Text` trong Compose.
- Chọn khi nào cho phép tiêu đề **xuống dòng đầy đủ**, khi nào cần `maxLines` kết hợp `TextOverflow.Ellipsis`.
- Sắp xếp `Row` để tiêu đề dài không chiếm mất chỗ của nút thao tác, nhờ `Modifier.weight`.
- Sử dụng `Column.verticalScroll` hoặc `LazyColumn` để nội dung dài **cuộn được**, đồng thời giữ nút quan trọng có thể truy cập.
- Dùng `Scaffold` và `innerPadding` để tránh nội dung bị thanh trên, thanh dưới hoặc system bars che khuất.
- Kiểm tra bố cục bằng `@Preview`, máy ảo/thiết bị thật, cỡ chữ lớn, màn hình hẹp, chiều ngang và nội dung bất thường.
- Phân biệt việc **kiểm tra màn hình có thể sử dụng** với việc chỉ kiểm tra một composable có tồn tại trong cây UI.

## 2. Vì sao tiêu đề dài gây lỗi bố cục?

Compose đo và bố trí giao diện theo hướng cơ bản: **phần tử cha cung cấp ràng buộc → phần tử con đo trong ràng buộc → phần tử cha đặt các phần tử con**. Ràng buộc thường quy định độ rộng/chiều cao tối thiểu và tối đa mà thành phần có thể sử dụng.

Ví dụ:

```kotlin
@Composable
fun TitleExample(title: String) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = title,
            style = MaterialTheme.typography.headlineSmall
        )
    }
}
```

Vì `Column` chiếm chiều rộng khả dụng và `Text` được đo với giới hạn chiều rộng tương ứng, tiêu đề thường **tự xuống dòng** nếu có điểm ngắt phù hợp. Chiều cao của `Text` có thể tăng từ một dòng lên nhiều dòng. Giao diện phải dành chỗ cho chiều cao thực tế đó.

Những giả định dễ gây lỗi:

- “Tiêu đề luôn dài một dòng.”
- “Một `Card` có chiều cao cố định sẽ chứa vừa mọi tên ghi chú.”
- “Nút Lưu đặt cuối `Column` luôn hiện trên màn hình.”
- “Dùng `fillMaxWidth()` cho mọi phần tử trong `Row` sẽ giúp chúng chia không gian hợp lý.”
- “Xem Preview với dữ liệu ngắn là đủ để xác nhận màn hình chạy tốt.”

Ngoài độ dài chuỗi, cách văn bản xuống dòng còn chịu ảnh hưởng của **font scale**, ngôn ngữ, dấu câu, chuỗi không có khoảng trắng như URL/ID, kiểu chữ và chiều rộng khả dụng. Không nên lấy số ký tự làm quy tắc cố định để suy ra số dòng.

### Những trường hợp cần thử

| Dữ liệu/điều kiện | Rủi ro |
| --- | --- |
| Tiêu đề 5–10 từ | Thường vừa, nhưng chưa chứng minh gì về tình huống biên |
| Tiêu đề hơn 150 ký tự | Tăng chiều cao, đẩy nội dung và nút phía dưới |
| Chuỗi liền nhau hoặc URL dài | Cách ngắt từ có thể không như dự đoán; dễ lộ lỗi đo chiều rộng |
| Nội dung có nhiều đoạn, hàng trăm dòng | Vượt chiều cao màn hình nếu không có vùng cuộn |
| Màn hình hẹp, máy gập hoặc đa cửa sổ | Chiều rộng thay đổi, văn bản xuống nhiều dòng hơn |
| Cỡ chữ hệ thống 150–200% | Tiêu đề, nút, khoảng cách và vùng cuộn thay đổi đáng kể |
| Chuyển ngôn ngữ | Một bản dịch có thể dài hơn nhãn gốc |
| Bàn phím đang mở | Vùng hiển thị khả dụng nhỏ đi; ô nhập hoặc nút dễ bị che |

## 3. Hai ý nghĩa khác nhau của “tiêu đề dài”

Không phải tiêu đề nào cũng nên xử lý giống nhau. Quyết định dựa trên **vai trò của văn bản trong giao diện**.

### 3.1. Tiêu đề trong danh sách: có thể rút gọn

Danh sách nhiều ghi chú cần mỗi mục có chiều cao tương đối ổn định để người dùng lướt nhanh:

```kotlin
Text(
    text = note.title,
    maxLines = 2,
    overflow = TextOverflow.Ellipsis,
    style = MaterialTheme.typography.titleMedium
)
```

- `maxLines = 2` giới hạn hiển thị nhiều nhất hai dòng.
- `overflow = TextOverflow.Ellipsis` chỉ ra cách báo cho người dùng biết văn bản bị rút gọn khi không vừa.
- Chuỗi gốc **không bị sửa hoặc cắt trong dữ liệu**; chỉ cách trình bày trên màn hình thay đổi.

Với tiêu đề quá dài, người dùng phải có đường đi đến màn hình chi tiết để xem nội dung đầy đủ. Nếu tiêu đề chứa thông tin quyết định (chẳng hạn mã định danh hoặc cảnh báo quan trọng), cần cân nhắc thêm khả năng đọc/copy toàn bộ thay vì chỉ dựa vào dấu ba chấm.

### 3.2. Tiêu đề trong màn hình chi tiết: ưu tiên hiển thị đầy đủ

```kotlin
Text(
    text = note.title,
    style = MaterialTheme.typography.headlineSmall,
    softWrap = true
)
```

Trong chi tiết ghi chú, không giới hạn `maxLines` nếu mục tiêu là đọc trọn tiêu đề. Khi số dòng nhiều lên, **vùng chứa phải có khả năng cuộn**. Cách giải quyết thường là thay cấu trúc màn hình, không ép văn bản nhỏ lại.

### So sánh

| Vị trí | Hành vi khuyến nghị | Điểm cần thử |
| --- | --- | --- |
| Thẻ ghi chú trong danh sách | `maxLines = 2` + `Ellipsis` | Nút “Mở” vẫn còn chỗ; cả mục có thể được chọn |
| Thanh tiêu đề ứng dụng | Thường 1 dòng hoặc quy tắc ngắn theo thiết kế | Có nút Quay lại, không đè lên hành động |
| Tiêu đề lớn trong màn hình chi tiết | Hiển thị đủ, tự xuống dòng | Có thể cuộn đến nội dung ở dưới |
| Nội dung ghi chú | Hiển thị đủ và cuộn | Không có phần văn bản bị mất khỏi khả năng truy cập |
| Văn bản bắt buộc phải đọc trước thao tác | Không dùng cắt dòng vô điều kiện | Đọc và tương tác được ở font scale lớn |

## 4. Vấn đề thực tế: một `Row` có tiêu đề dài và nút thao tác

Giả sử mỗi hàng danh sách ghi chú có tiêu đề bên trái và nút **Mở** bên phải. Một cách bố trí dễ gặp vấn đề:

```kotlin
// Ví dụ để nhận diện rủi ro.
Row {
    Text(
        text = note.title,
        modifier = Modifier.fillMaxWidth()
    )
    TextButton(onClick = onOpen) {
        Text("Mở")
    }
}
```

`Text` yêu cầu chiếm trọn chiều rộng, không để lại không gian hợp lý cho nút. Nút có thể bị đo với không gian không mong muốn hoặc bị đẩy khỏi vùng hiển thị.

Dùng `weight(1f)` trên vùng văn bản, để nút nhận không gian cần thiết:

```kotlin
@Composable
fun NoteListRow(
    title: String,
    onOpen: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = title,
            modifier = Modifier.weight(1f),
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
            style = MaterialTheme.typography.titleMedium
        )

        Spacer(Modifier.width(8.dp))

        TextButton(onClick = onOpen) {
            Text("Mở")
        }
    }
}
```

Cần có các import Compose tương ứng (`Row`, `Spacer`, `Alignment`, `Modifier`, `TextButton`, `Text`, `TextOverflow`, `dp`). `weight` dùng trong phạm vi `RowScope` và chỉ định phần chiều rộng còn lại cho `Text`. Nhờ vậy, hai phần tử không tranh nhau toàn bộ chiều rộng.

Ở **font scale rất lớn**, nút “Mở” cũng có thể rộng hoặc cao hơn. Hãy kiểm tra cả kích thước vùng chạm và số dòng của nút; `weight` giải quyết phân chia không gian, không tự đảm bảo mọi mức phóng đại đều đẹp.

## 5. Vì sao `Column` thường không đủ khi nội dung dài?

Một ví dụ chỉ phù hợp với nội dung ngắn:

```kotlin
@Composable
fun BadNoteScreen(title: String, body: String) {
    Column(
        modifier = Modifier.fillMaxSize()
    ) {
        Text(title, style = MaterialTheme.typography.headlineSmall)
        Text(body)
        Button(onClick = {}) {
            Text("Lưu ghi chú")
        }
    }
}
```

Khi tiêu đề và nội dung tăng chiều cao, tổng kích thước các con có thể vượt vùng hiển thị. Giao diện không mặc nhiên cuộn được chỉ vì `Column` có `fillMaxSize()`.

### Trường hợp ít phần tử cố định: `verticalScroll`

```kotlin
@Composable
fun ScrollableNoteContent(
    title: String,
    body: String
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(title, style = MaterialTheme.typography.headlineSmall)
        Text(body, style = MaterialTheme.typography.bodyLarge)
    }
}
```

Cần import `androidx.compose.foundation.verticalScroll` và `androidx.compose.foundation.rememberScrollState`. Khi nội dung vượt chiều cao, người dùng có thể vuốt để đọc tiếp.

`verticalScroll` phù hợp khi màn hình có **ít phần tử hoặc một khối nội dung**. Nó đo/compose các phần tử trong cấu trúc bình thường; với danh sách rất nhiều mục độc lập, cách này có thể kém hiệu quả hơn bố cục lazy.

### Trường hợp có nhiều mục: `LazyColumn`

```kotlin
@Composable
fun NotesList(
    notes: List<NoteSummary>,
    onOpen: (Long) -> Unit
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            NoteListRow(
                title = note.title,
                onOpen = { onOpen(note.id) }
            )
        }
    }
}

data class NoteSummary(
    val id: Long,
    val title: String
)
```

`LazyColumn` chỉ tạo và đo những phần tử cần thiết cho vùng hiển thị cùng phần đệm, phù hợp với danh sách có nhiều ghi chú. `key = { note.id }` giúp Compose nhận diện mục ổn định khi danh sách chèn, xóa hoặc sắp xếp lại.

**Tránh** đặt một `LazyColumn` cuộn dọc không bị ràng buộc chiều cao vào bên trong `Column.verticalScroll` cuộn dọc. Việc lồng hai bộ cuộn cùng chiều với ràng buộc chiều cao vô hạn có thể gây lỗi đo kích thước hoặc trải nghiệm cuộn khó đoán. Hãy chọn **một vùng cuộn chính**; nếu cần header + danh sách, cho header thành một `item` của `LazyColumn`.

## 6. Ví dụ hoàn chỉnh: màn hình chi tiết ghi chú có tiêu đề dài

Mục tiêu của mẫu dưới đây:

1. Thanh trên có nút **Quay lại** và tiêu đề màn hình ngắn.
2. Tiêu đề ghi chú và nội dung được hiển thị đầy đủ trong **vùng cuộn**.
3. Nút **Lưu ghi chú** nằm ở thanh dưới, có thể truy cập khi nội dung dài.
4. Nội dung tôn trọng vùng dành cho thanh trên/thanh dưới và system bars qua `Scaffold`.
5. Màn hình nhận trạng thái làm tham số, phù hợp với mô hình **ViewModel + StateFlow** khi tích hợp vào ứng dụng thật.

### 6.1. Dữ liệu UI

```kotlin
data class NoteDetailUiState(
    val title: String,
    val body: String,
    val updatedAt: String
)
```

Dùng dữ liệu tách khỏi composable giúp kiểm tra bằng Preview và test dễ dàng. Trong app thật, `NoteDetailUiState` có thể được ánh xạ từ `Room`/repository thông qua ViewModel.

### 6.2. Code màn hình

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NoteDetailScreen(
    uiState: NoteDetailUiState,
    onBack: () -> Unit,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    Scaffold(
        modifier = modifier.fillMaxSize(),
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        text = "Chi tiết ghi chú",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                },
                navigationIcon = {
                    TextButton(onClick = onBack) {
                        Text("Quay lại")
                    }
                }
            )
        },
        bottomBar = {
            Surface(tonalElevation = 3.dp) {
                Button(
                    onClick = onSave,
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 16.dp, vertical = 12.dp)
                ) {
                    Text("Lưu ghi chú")
                }
            }
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
            contentPadding = PaddingValues(
                horizontal = 16.dp,
                vertical = 12.dp
            ),
            verticalArrangement = Arrangement.spacedBy(16.dp)
        ) {
            item(key = "title") {
                Text(
                    text = uiState.title,
                    style = MaterialTheme.typography.headlineSmall,
                    softWrap = true
                )
            }

            item(key = "metadata") {
                Text(
                    text = "Cập nhật: ${uiState.updatedAt}",
                    style = MaterialTheme.typography.bodySmall
                )
            }

            item(key = "body") {
                Text(
                    text = uiState.body,
                    style = MaterialTheme.typography.bodyLarge,
                    softWrap = true
                )
            }
        }
    }
}
```

**Giải thích các quyết định:**

- `TopAppBar` chỉ hiện tên màn hình ngắn; không nhồi toàn bộ tiêu đề ghi chú lên thanh công cụ. `maxLines = 1` ở thanh trên là lựa chọn riêng cho không gian hạn chế.
- `LazyColumn` cho tiêu đề ghi chú **xuống dòng tự nhiên**; không giới hạn hai dòng ở màn hình chi tiết.
- `innerPadding` của `Scaffold` được áp dụng cho vùng nội dung, dành chỗ cho thanh trên và thanh dưới. Nếu bỏ dòng `.padding(innerPadding)`, phần đầu hoặc cuối nội dung có thể nằm dưới những thanh này.
- `contentPadding` thêm khoảng cách trong vùng cuộn, để dòng cuối không sát mép.
- `bottomBar` giữ nút Lưu tách khỏi nội dung dài. Người dùng không cần cuộn hàng trăm dòng mới tìm thấy nút.
- `Surface` và `MaterialTheme.typography` dùng hệ thống Material 3 để giữ cảm giác thị giác nhất quán. Mẫu này không ép chiều cao cố định cho tiêu đề hoặc phần thân.

Nút trong `bottomBar` cũng phải được kiểm tra khi tăng font scale. Trên thiết bị rất nhỏ, chính bottom bar có thể cần điều chỉnh cấu trúc; bố cục trên là **điểm xuất phát có thể kiểm thử**, không phải bảo đảm thích ứng với mọi màn hình.

### 6.3. Xem trước với dữ liệu dài

```kotlin
import androidx.compose.ui.tooling.preview.Preview

private val previewTitle =
    "Kế hoạch chuẩn bị bản phát hành ứng dụng ghi chú " +
    "với kiểm thử trên thiết bị, đồng bộ khi mất mạng và " +
    "rà soát những thay đổi cần xác nhận trước khi gửi lên Google Play"

private val previewBody =
    (
        "Đây là nội dung dài để kiểm tra vùng cuộn. " +
        "Mỗi đoạn cần được hiển thị và có thể đọc đầy đủ.\n\n"
    ).repeat(18)

@Preview(
    name = "Màn hình nhỏ, chữ 200%",
    widthDp = 320,
    heightDp = 480,
    fontScale = 2f,
    showBackground = true
)
@Preview(
    name = "Màn hình ngang",
    widthDp = 700,
    heightDp = 360,
    showBackground = true
)
@Composable
private fun NoteDetailPreview() {
    MaterialTheme {
        NoteDetailScreen(
            uiState = NoteDetailUiState(
                title = previewTitle,
                body = previewBody,
                updatedAt = "Hôm nay"
            ),
            onBack = {},
            onSave = {}
        )
    }
}
```

Hai Preview sử dụng **cùng dữ liệu** nhưng kích thước cửa sổ và tỷ lệ chữ khác nhau. Quan sát xem:

- Tiêu đề ghi chú có bị cắt hoặc đè lên phần metadata không.
- Nút Lưu còn hiển thị ở cạnh dưới hay không.
- Ở dạng ngang, vùng nội dung còn có thể cuộn không.
- Thanh trên có đủ chỗ cho thao tác Quay lại và tiêu đề màn hình không.

Preview giúp phát hiện sớm bố cục bất thường, nhưng không thay thế kiểm thử với **IME/bàn phím**, system bars, trình đọc màn hình hay các hạn chế thực tế của thiết bị.

## 7. Cần kiểm tra cả vùng cuộn và vùng thao tác cố định

Màn hình có thể nhìn “đẹp” lúc mở nhưng vẫn lỗi khi cuộn đến cuối. Hãy thử cả hai chiều:

1. Cuộn đến đầu: xem tiêu đề, metadata, khoảng cách dưới thanh công cụ.
2. Cuộn đến cuối: xem dòng cuối của phần thân, khoảng cách cuối và nút Lưu.
3. Đổi chiều màn hình khi đang ở giữa tài liệu: nội dung không được che hoặc mất.
4. Tăng cỡ chữ rồi cuộn lại: xác nhận mọi đoạn vẫn đọc được.

`LazyColumn` cung cấp vùng cuộn, nhưng không tự giải quyết mọi vấn đề. Ví dụ, với nội dung dài như **một chuỗi hàng nghìn dòng duy nhất** trong một `Text`, bạn đang đặt toàn bộ đoạn đó vào **một item**; Compose vẫn phải đo và bố trí item lớn. Với dữ liệu dài được chia thành nhiều đoạn độc lập, có thể đưa mỗi đoạn thành một `item` để việc bố trí lazy có ích hơn.

Nếu chuyển sang nhiều đoạn, có thể biểu diễn:

```kotlin
data class NoteParagraph(
    val id: Long,
    val content: String
)

// Bên trong LazyColumn, khi đã có danh sách paragraphs:
items(
    items = paragraphs,
    key = { paragraph -> paragraph.id }
) { paragraph ->
    Text(
        text = paragraph.content,
        style = MaterialTheme.typography.bodyLarge
    )
}
```

Đây là biến thể minh họa; `paragraphs` là dữ liệu được truyền vào màn hình thực tế. Chỉ dùng `key` duy nhất và ổn định khi ID đoạn văn thật sự có sẵn. Không tách đoạn tùy tiện nếu ghi chú cần bảo toàn định dạng, markdown hay vị trí con trỏ soạn thảo.

## 8. Trường hợp nội dung là ô nhập dài

Màn hình chỉnh sửa ghi chú khác màn hình chỉ đọc: khi bàn phím mở, không gian khả dụng thay đổi và con trỏ phải được đưa vào vùng nhìn thấy.

Một mẫu đơn giản:

```kotlin
@Composable
fun NoteEditorFields() {
    var title by rememberSaveable { mutableStateOf("") }
    var body by rememberSaveable { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = body,
            onValueChange = { body = it },
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 5
        )
    }
}
```

Ví dụ chỉ dùng để kiểm tra **hành vi bố cục và bàn phím**. Trong ứng dụng thật, bản nháp có thể thuộc `ViewModel` và cần chính sách lưu bền vững nếu không được phép mất sau process death hoặc Force stop. `rememberSaveable` phù hợp trạng thái UI nhỏ, không phải nơi lưu một tài liệu rất dài.

### IME và system bars

Khi người dùng tập trung vào ô nhập ở gần cuối:

- Kiểm tra Activity/Compose được điều chỉnh vùng hiển thị thế nào khi bàn phím xuất hiện. Với cấu hình window insets phù hợp, có thể cần `Modifier.imePadding()` trên vùng cần tránh bàn phím.
- Nếu đã dùng `Scaffold`, cân nhắc chính xác nơi áp dụng `innerPadding` và IME insets để tránh **cộng padding hai lần**.
- Nếu phần tử nhận focus vẫn nằm dưới bàn phím, cần kiểm tra cấu trúc cuộn và cơ chế đưa phần tử vào vùng nhìn thấy (chẳng hạn `BringIntoViewRequester` trong những trường hợp cần điều khiển rõ ràng).
- Không mặc định thiết bị, phiên bản Android và cấu hình **edge-to-edge** có cùng hành vi. Xác minh trên bản app thực tế.

Ví dụ bố cục sử dụng `verticalScroll` để cho phép di chuyển đến ô ở thấp, nhưng tự nó không chứng minh bàn phím không che ô nhập trên mọi cấu hình. Phải thử với **bàn phím thật** và với nhiều cỡ chữ.

## 9. Từ ViewModel/Room đến màn hình Compose: kiểm tra dữ liệu thay đổi

Một lỗi bố cục thường chỉ xuất hiện **sau khi dữ liệu tải xong**. Ban đầu Compose hiển thị loading ngắn; Room phát ghi chú có tiêu đề rất dài; màn hình recompose và chiều cao thay đổi.

Trong ứng dụng dùng `ViewModel + StateFlow`, có thể tổ chức:

```kotlin
data class NoteDetailState(
    val isLoading: Boolean = true,
    val note: NoteDetailUiState? = null,
    val error: String? = null
)

@Composable
fun NoteDetailRoute(
    viewModel: NoteDetailViewModel,
    onBack: () -> Unit,
    onSave: () -> Unit
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    when {
        state.isLoading -> {
            Text("Đang tải ghi chú...")
        }

        state.error != null -> {
            Text(state.error.orEmpty())
        }

        state.note != null -> {
            NoteDetailScreen(
                uiState = requireNotNull(state.note),
                onBack = onBack,
                onSave = onSave
            )
        }

        else -> {
            Text("Không tìm thấy ghi chú")
        }
    }
}
```

Đoạn này minh họa cách **Route** đọc trạng thái và gọi composable trình bày; `NoteDetailViewModel` là lớp được cung cấp từ kiến trúc ứng dụng và có `state: StateFlow<NoteDetailState>`. Dự án cần import `collectAsStateWithLifecycle` từ `lifecycle-runtime-compose` cùng các API Compose tương ứng.

Ở ứng dụng thực tế:

- Repository/Room phát dữ liệu; ViewModel chuyển thành UI state.
- Compose vẽ theo trạng thái; không nên đo kích thước bằng dữ liệu mẫu trong một lần build rồi coi đó là cố định.
- Nội dung được đồng bộ bằng WorkManager có thể thay đổi title/body sau khi người dùng quay lại màn hình; bố cục phải tiếp tục hoạt động với dữ liệu mới.
- Khi dùng `LazyColumn`, tránh tự đặt chiều cao item dựa trên **độ dài ký tự** thay vì chiều cao thực tế mà Compose đo.

Nếu chuyển sang một ghi chú khác nhưng dùng lại cùng màn hình, cân nhắc chính sách vị trí cuộn: nên giữ vị trí trong ghi chú hiện tại hay trở về đầu ghi chú mới? Có thể điều khiển với `LazyListState` và `LaunchedEffect(noteId)` khi nghiệp vụ yêu cầu. Không tự động `scrollToItem(0)` sau **mọi recomposition**, vì như vậy người dùng không thể đọc tiếp một ghi chú dài.

## 10. Accessibility: bố cục còn dùng được khi phóng to chữ

Kiểm tra trên thiết bị có font scale 200% hoặc mức được hệ thống hỗ trợ là một thử nghiệm quan trọng. Một màn hình không được xem là dùng tốt chỉ vì văn bản **không crash**.

Cần xác minh:

- Văn bản chính vẫn có thể đọc đầy đủ; đoạn quan trọng không bị cắt do `height(48.dp)` hoặc `maxLines = 1` vô tình.
- Nút thao tác vẫn có vùng chạm đủ lớn và nhãn dễ hiểu.
- Thứ tự di chuyển focus/TalkBack tương ứng với thứ tự đọc nội dung.
- Các trường hợp tiêu đề trong danh sách bị rút gọn vẫn có cách mở chi tiết để đọc đầy đủ.
- Văn bản được hỗ trợ bởi **Material typography** và cơ chế scaling của hệ thống; không áp đặt `fontSize` quá nhỏ để “sửa” tràn.

### Tránh kích thước cố định không cần thiết

Mẫu dễ bị cắt khi tăng cỡ chữ:

```kotlin
Box(modifier = Modifier.height(56.dp)) {
    Text(title, maxLines = 3)
}
```

Nếu ba dòng ở font scale lớn cần chiều cao hơn 56 dp, nội dung có thể bị cắt, chồng hoặc không thể đọc đúng.

Ưu tiên để nội dung quyết định chiều cao khi có thể:

```kotlin
Box(
    modifier = Modifier
        .fillMaxWidth()
        .padding(vertical = 12.dp)
) {
    Text(
        text = title,
        maxLines = 3,
        overflow = TextOverflow.Ellipsis
    )
}
```

Trong ví dụ thay thế, giới hạn ba dòng là **quyết định của thành phần tóm tắt**, không phải màn hình chi tiết. Nếu cần kích thước tối thiểu để giữ vùng chạm, có thể dùng `defaultMinSize`/`heightIn(min = ...)` theo thiết kế; tránh ép `height` cứng khi nội dung cần lớn lên.

## 11. Kiểm tra trên thiết bị: ma trận thử nghiệm

Một lần Preview là điểm bắt đầu. Hãy kiểm tra màn hình **với dữ liệu đại diện cho tình huống xấu nhất mà sản phẩm cần hỗ trợ**.

| Tình huống | Dữ liệu/thiết lập | Điều cần xác minh |
| --- | --- | --- |
| Cơ bản | Tiêu đề “Mua sữa”, body 2 dòng | Đúng thứ bậc chữ, khoảng cách và hành động |
| Tiêu đề dài | Tiêu đề hơn 150 ký tự, có nhiều dấu cách | Xuống dòng đầy đủ ở chi tiết, rút gọn hợp lý trong danh sách |
| Chuỗi liền | URL/ID dài không có khoảng trắng | Không tràn ngang hoặc làm mất nút quan trọng |
| Nội dung rất dài | 30–50 đoạn văn | Cuộn đến đầu/cuối, không bị thanh dưới che |
| Màn hình hẹp | Khoảng 320 dp bề rộng | Row giữ được nút, nội dung có thể đọc |
| Chiều ngang | Chiều cao chỉ khoảng 320–360 dp | Thanh trên/dưới và vùng cuộn vẫn hoạt động |
| Chữ lớn | Font scale 1.5×–2× theo thiết bị | Nhãn, nút, nội dung không cắt không chủ đích |
| Ngôn ngữ khác | Nhãn dài hơn hoặc có ký tự đặc biệt | Không giả định độ rộng bản dịch bằng tiếng Việt |
| Bàn phím mở | Đang sửa nội dung ở cuối màn hình | Ô nhập/caret và thao tác liên quan không bị IME che |
| Dữ liệu cập nhật | Room phát lại ghi chú dài hơn trong lúc xem | UI recompose hợp lệ, không giật về đầu vô lý |

### Quy trình kiểm thử thủ công

1. Dùng `@Preview` để thử **màn hình nhỏ + chữ lớn** trước khi chạy ứng dụng.
2. Chạy trên máy ảo hoặc thiết bị có kích thước phù hợp. Nhập hoặc nạp ghi chú đủ dài, không dùng mỗi dữ liệu ví dụ ngắn.
3. Kiểm tra ở đầu màn hình, cuộn giữa và **cuộn đến cuối**; chụp lại nếu thấy nội dung hoặc nút bị che.
4. Xoay thiết bị/đổi kích thước cửa sổ; kiểm tra lại vị trí cuộn và khả năng thao tác.
5. Tăng cỡ chữ trong cài đặt hệ thống; kiểm tra TalkBack nếu sản phẩm hỗ trợ đọc màn hình.
6. Nếu có màn hình chỉnh sửa, bật bàn phím và đưa con trỏ xuống cuối nội dung.
7. Ghi rõ **dữ liệu thử, độ rộng/chiều cao, font scale, orientation, phiên bản Android** và kết quả, để lỗi có thể tái hiện.

Khi kiểm thử trên một thiết bị cụ thể, tránh tuyên bố “đã hỗ trợ mọi màn hình Android” chỉ dựa trên một cỡ máy. Ứng dụng có thể chạy ở cửa sổ tự do, chế độ đa cửa sổ hoặc thiết bị gập với chiều rộng khả dụng thay đổi.

## 12. Kiểm thử Compose UI: kiểm tra nội dung và hành động

Đối với regression test, bạn có thể kiểm tra có nút Lưu và dữ liệu tiêu đề trong cây semantics. Ví dụ JUnit/Compose UI Test:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NoteDetailScreenTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun longTitleIsPresentAndSaveButtonIsVisible() {
        val title = "Kế hoạch kiểm thử màn hình ghi chú " +
            "khi tiêu đề quá dài và nội dung vượt khỏi màn hình"

        composeRule.setContent {
            MaterialTheme {
                NoteDetailScreen(
                    uiState = NoteDetailUiState(
                        title = title,
                        body = "Đoạn nội dung.\n".repeat(40),
                        updatedAt = "Hôm nay"
                    ),
                    onBack = {},
                    onSave = {}
                )
            }
        }

        composeRule.onNodeWithText(title).assertExists()
        composeRule.onNodeWithText("Lưu ghi chú").assertIsDisplayed()
    }
}
```

Kiểm thử này xác nhận **nút Lưu hiện diện/được hiển thị** và tiêu đề có trong semantics, nhưng **không đủ** để chứng minh từng pixel văn bản không bị cắt hoặc có thể cuộn tới toàn bộ phần thân. Hãy bổ sung kiểm tra cuộn, screenshot test khi phù hợp và chạy trên thiết bị/font scale đại diện.

Đối với thiết kế nhận dữ liệu qua `StateFlow`, có thể test màn hình trình bày `NoteDetailScreen` độc lập với Room/WorkManager, rồi test riêng việc ViewModel phát đúng trạng thái từ repository. Điều này giúp định vị lỗi là **dữ liệu sai** hay **bố cục không chứa được dữ liệu đúng**.

## 13. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân cần tìm | Cách xử lý |
| --- | --- | --- |
| Tiêu đề tràn qua nút Mở trong Row | Text được đo quá rộng hoặc dùng `fillMaxWidth()` không phù hợp | Chia vùng bằng `weight(1f)`, kiểm tra cỡ nút |
| Mất dòng cuối của nội dung | Không có cuộn hoặc bị thanh dưới/Insets che | `LazyColumn`/`verticalScroll`, dùng đúng `Scaffold.innerPadding` |
| Tiêu đề chi tiết chỉ hiện “…” | Dùng `maxLines` của danh sách cho màn hình chi tiết | Cho xuống dòng đầy đủ ở chi tiết |
| Không cuộn được | Đặt toàn bộ nội dung trong `Column` thường | Thêm vùng cuộn phù hợp |
| Lỗi đo chiều cao vô hạn | Lồng các vùng cuộn cùng chiều không có giới hạn | Dùng một `LazyColumn` chứa header và items |
| Nút biến mất khi phóng to chữ | Kích thước cố định hoặc vùng chứa quá nhỏ | Để nội dung tự tăng chiều cao, thử font scale lớn |
| Ô nhập bị bàn phím che | Cấu hình window insets/focus/scroll chưa đúng | Kiểm tra IME, `imePadding` ở đúng nơi, khả năng đưa ô vào vùng nhìn thấy |
| Sau khi tải dữ liệu, bố cục mới lỗi | Dữ liệu thật dài hơn placeholder | Preview/test với trạng thái Loaded, không chỉ Loading |
| Dữ liệu dài gây giật khi cuộn | Quá nhiều phần tử trong `Column` hoặc một item quá nặng | Dùng lazy cho nhiều mục, cân nhắc chia nội dung hợp lý |
| Cuộn tự nhảy về đầu | Khởi tạo lại `LazyListState` hoặc gọi cuộn mỗi lần recompose | Dùng state ổn định, chỉ reset khi điều hướng sang tài liệu khác nếu cần |

Trong công cụ **Layout Inspector** của Android Studio, bạn có thể quan sát cây Compose và thuộc tính bố cục khi ứng dụng chạy. Nếu một phần tử bị che, hãy kiểm tra kích thước và vị trí của chính nó cùng phần tử cha; sửa ràng buộc gốc thường đáng tin cậy hơn việc thêm nhiều `padding` ngẫu nhiên.

## 14. Bài thực hành

### Bài 1 — Sửa hàng danh sách

Một `Row` gồm tiêu đề `Text` và nút “Mở”. Khi tiêu đề dài 200 ký tự, nút biến mất trên màn hình hẹp. Hãy viết lại thành phần để nút còn chỗ, tiêu đề hiển thị nhiều nhất hai dòng và người dùng có cách xem toàn bộ tiêu đề.

### Bài 2 — Sửa màn hình chi tiết không cuộn được

Màn hình có `Column(fillMaxSize())` chứa tiêu đề, nội dung dài 40 đoạn và nút Lưu đặt cuối. Trên máy nhỏ, không thể truy cập nút. Hãy đề xuất cấu trúc dùng `Scaffold` và `LazyColumn`, chỉ rõ chỗ đặt `innerPadding` và lý do đặt nút trong `bottomBar`.

### Bài 3 — Tạo Preview gây lỗi

Tạo hai Preview cho cùng dữ liệu: một màn hình 320 × 480 dp với `fontScale = 2f`, một màn hình 700 × 360 dp. Đề xuất **ba dấu hiệu lỗi** cần tìm ở cả hai bản xem trước.

### Bài 4 — Đọc kết quả kiểm thử

UI test kiểm tra `onNodeWithText(title).assertExists()` và `onNodeWithText("Lưu ghi chú").assertIsDisplayed()` đều pass. Nhưng người dùng nói không đọc được dòng cuối của ghi chú trên máy thật.

Hãy nêu vì sao test chưa đủ, và những phép kiểm tra cần bổ sung để tìm được nguyên nhân.

### Tự đối chiếu

- **Bài 1:** Dùng `Row(fillMaxWidth())` với `Text(modifier = Modifier.weight(1f), maxLines = 2, overflow = TextOverflow.Ellipsis)`, thêm khoảng cách và nút Mở. Màn hình chi tiết phải hiển thị tiêu đề đầy đủ.
- **Bài 2:** `Scaffold(topBar = ..., bottomBar = ...) { innerPadding -> LazyColumn(Modifier.padding(innerPadding), ...) { item { Text(title) }; item { Text(body) } } }`. Thanh dưới giữ nút có thể truy cập; vùng cuộn giúp đọc phần vượt chiều cao.
- **Bài 3:** Ví dụ: tiêu đề chồng lên thành phần khác, thanh trên không đủ chỗ cho Quay lại, nút Lưu bị che/mất hoặc dòng cuối không cuộn đến được. Cần thử tương tác thực tế ngoài Preview.
- **Bài 4:** `assertExists` chỉ cho biết node có trong cây semantics; `assertIsDisplayed` cho nút Lưu không chứng minh nội dung cuối cùng đọc được. Cần thử cuộn đến cuối, kiểm tra insets/bottomBar, chạy trên đúng kích thước/font scale và cân nhắc screenshot/layout assertion có ý nghĩa.

## 15. Ghi nhớ

Khi tiêu đề dài hoặc nội dung vượt màn hình, hãy giải quyết vấn đề từ **bố cục**: cho văn bản đủ ràng buộc chiều rộng để xuống dòng, giới hạn dòng chỉ ở thành phần tóm tắt, dùng `weight` khi chia không gian trong `Row` và đặt nội dung dài trong vùng cuộn. `Scaffold` giúp tổ chức thanh điều hướng, hành động cố định và nội dung với `innerPadding` hợp lý.

Trong ứng dụng Android bằng Kotlin và Jetpack Compose, dữ liệu từ **ViewModel/Room** có thể khiến màn hình thay đổi kích thước bất kỳ lúc nào; ứng dụng đồng bộ bằng **WorkManager** còn có thể làm nội dung cập nhật sau khi người dùng mở lại. Vì vậy, kiểm thử phải bao gồm **dữ liệu thật dài, màn hình nhỏ, font scale lớn, chiều ngang, bàn phím và khả năng cuộn đến cuối** trước khi kết luận giao diện sẵn sàng phát hành.
