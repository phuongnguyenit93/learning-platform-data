# Bố trí giao diện theo hướng chữ từ phải sang trái

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ngôn ngữ (locale)**, **hướng bố cục (layout direction)** và **hướng chữ (text direction)** trong ứng dụng Android.
2. Bật hỗ trợ **right-to-left (RTL)** và cung cấp tài nguyên tiếng Ả Rập/Do Thái mà không nhân đôi màn hình.
3. Dùng `start/end`, `Row`, `Alignment.Start/End` và `LocalLayoutDirection` để giao diện Compose thích nghi cả LTR lẫn RTL.
4. Chọn biểu tượng cần tự đảo hướng; xử lý đúng chuỗi pha RTL/LTR như URL, email và mã ghi chú.
5. Kết nối màn hình với **ViewModel, Flow, Room**, giữ dữ liệu người dùng và logic đồng bộ WorkManager không phụ thuộc hướng chữ.
6. Kiểm tra RTL bằng Preview, emulator, pseudo-locale, kiểm thử giao diện và công cụ trợ năng.

## 1. Bài toán: cùng một sổ tay, hai hướng đọc

Một ứng dụng ghi chú viết bằng **Kotlin và Jetpack Compose** có thanh điều hướng, ô tìm kiếm, danh sách ghi chú `LazyColumn`, nút tạo mới và trạng thái đồng bộ. Người dùng tiếng Việt/Anh thường đọc từ trái sang phải (**LTR**), còn người dùng tiếng Ả Rập/Do Thái thường đọc từ phải sang trái (**RTL**).

Ví dụ một hàng gồm tiêu đề và nút hành động:

```text
LTR:
+-----------------------------------------------------+
| [Room ngoại tuyến]                   [Mở ghi chú >] |
+-----------------------------------------------------+

RTL:
+-----------------------------------------------------+
| [< فتح الملاحظة]                [ملاحظة عن Kotlin]   |
+-----------------------------------------------------+
```

**Start** thường là bên trái trong LTR nhưng bên phải trong RTL; **end** thì ngược lại. Mục tiêu không phải lật cả màn hình như ảnh gương: ảnh chụp, logo, mã QR và số liệu có quy tắc riêng.

Trong ứng dụng sổ tay, dữ liệu ghi chú vẫn được lưu bằng **Room**, ViewModel cung cấp state và WorkManager đồng bộ khi có mạng. Chuyển ngôn ngữ không được đổi ID ghi chú, thứ tự thời gian hay nội dung do người dùng tạo.

## 2. Locale, layout direction và text direction không đồng nghĩa

| Khái niệm | Chi phối điều gì? | Ví dụ |
| --- | --- | --- |
| **Locale** | Tài nguyên chuỗi, số lượng, ngày/giờ, ngôn ngữ giao diện | `vi`, `en`, `ar`, `he` |
| **Layout direction** | Vị trí cạnh bắt đầu/kết thúc, sắp xếp thành phần UI | `LayoutDirection.Ltr` hoặc `LayoutDirection.Rtl` |
| **Text direction** | Cách Unicode Bidi sắp các cụm chữ LTR và RTL trong cùng văn bản | Tiếng Ả Rập lẫn “Kotlin”, “Room”, URL |

**Một tiêu đề tiếng Ả Rập bên trong ứng dụng tiếng Việt** có thể hiển thị hướng chữ hợp lý mà toàn bộ thanh điều hướng vẫn LTR. Ngược lại, ép `LocalLayoutDirection` thành RTL **không tự dịch** nhãn “Tạo ghi chú”.

Vì thế phải giải quyết hai việc độc lập: **bản địa hóa nội dung giao diện** và **bố trí giao diện theo hướng logic**. Riêng dữ liệu pha nhiều hệ chữ cần kiểm tra thêm thuật toán Bidi.

## 3. Bật RTL trong Android và tạo tài nguyên dịch

Thêm vào **thẻ application hiện có** trong `AndroidManifest.xml`:

```xml
<application
    android:supportsRtl="true"
    ... >
    <!-- Các Activity hiện có. -->
</application>
```

Đây là đoạn minh họa thuộc tính, không phải một manifest hoàn chỉnh. **Không tạo thêm thẻ application thứ hai.** Thuộc tính `android:supportsRtl="true"` cho Android biết ứng dụng hỗ trợ RTL; môi trường và locale có thể cung cấp hướng bố cục tương ứng.

Nhưng chỉ khai báo thuộc tính **chưa đủ**: các tọa độ cứng, icon có hướng và chuỗi hardcode vẫn có thể sai.

### Chuỗi mặc định

```xml
<!-- app/src/main/res/values/strings.xml -->
<resources>
    <string name="notes_title">Ghi chú</string>
    <string name="create_note">Tạo ghi chú</string>
    <string name="open_note">Mở ghi chú</string>
    <string name="navigate_back">Quay lại</string>
    <string name="notes_empty">Chưa có ghi chú</string>
    <string name="sync_pending">Chờ đồng bộ</string>
    <string name="search_notes">Tìm ghi chú</string>
</resources>
```

### Chuỗi tiếng Ả Rập

```xml
<!-- app/src/main/res/values-ar/strings.xml -->
<resources>
    <string name="notes_title">ملاحظات</string>
    <string name="create_note">إنشاء ملاحظة</string>
    <string name="open_note">فتح الملاحظة</string>
    <string name="navigate_back">رجوع</string>
    <string name="notes_empty">لا توجد ملاحظات بعد</string>
    <string name="sync_pending">بانتظار المزامنة</string>
    <string name="search_notes">البحث في الملاحظات</string>
</resources>
```

Trong Compose, đọc bằng `stringResource(R.string.notes_title)`, không gắn cứng nhãn tiếng Việt vào mỗi composable. Nếu dự án cần tiếng Do Thái, có thể bổ sung resource `values-he` phù hợp.

**Không dịch hoặc thay đổi tiêu đề/nội dung ghi chú lưu trong Room khi đổi locale**: đó là dữ liệu người dùng, không phải nhãn hệ thống. Những chuỗi trạng thái ứng dụng như “Chờ đồng bộ”, “Đang tải” và “Lỗi, thử lại” mới cần resource dịch.

## 4. Căn theo start/end thay vì trái/phải

| Mục đích | Cách dùng với Compose | Lý do |
| --- | --- | --- |
| Lề đầu/cuối | `Modifier.padding(start = 16.dp, end = 12.dp)` | Đầu/cuối theo hướng logic |
| Căn đầu hàng | `Alignment.CenterStart` | Cạnh đầu thay đổi giữa LTR/RTL |
| Căn cuối hàng | `Alignment.CenterEnd` | Cạnh cuối thay đổi theo hướng |
| Sắp nội dung bắt đầu từ đầu hàng | `Arrangement.Start` | Không cần tự hoán đổi list |
| Phân phối hai phần tử ở hai đầu | `Arrangement.SpaceBetween` | Thành phần vẫn theo dòng bố trí |
| Padding danh sách | `PaddingValues(start = ..., end = ...)` | Giữ lề đúng ở cả hai hướng |

Ví dụ:

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteSectionHeader(title: String) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .padding(start = 16.dp, end = 24.dp),
        contentAlignment = Alignment.CenterStart
    ) {
        Text(title)
    }
}
```

Trong LTR, `start` nằm bên trái; trong RTL, nó ở bên phải. **Không dùng `left/right` tuyệt đối** khi ý nghĩa cần là đầu/cuối. Tọa độ vật lý chỉ hợp lý với nội dung có ngữ nghĩa cố định như bản đồ, ảnh hoặc bản vẽ trục X/Y.

### Row và Column

`Row` bố trí các phần tử theo layout direction, còn `Column` vẫn thường xếp theo chiều dọc từ trên xuống. RTL **không có nghĩa** đảo thứ tự ghi chú theo thời gian hoặc từ dưới lên trên.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier

@Composable
fun NoteActionRow(
    title: String,
    openLabel: String,
    onOpen: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(title)
        TextButton(onClick = onOpen) {
            Text(openLabel)
        }
    }
}
```

Cùng code được dùng cho cả hai hướng; khi bố cục là RTL, phần tử đầu tiên nằm ở cạnh start — thường là bên phải.

## 5. Lấy LayoutDirection và thử RTL trong Compose

`LocalLayoutDirection.current` cho biết hướng bố cục hiện tại:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection

@Composable
fun CurrentDirectionLabel() {
    val direction = LocalLayoutDirection.current
    Text(
        if (direction == LayoutDirection.Rtl) "RTL" else "LTR"
    )
}
```

Chuỗi `RTL/LTR` chỉ để quan sát trong demo; nhãn sản phẩm vẫn phải lấy từ resource.

Trong Preview hoặc một bài kiểm tra, có thể cung cấp hướng tạm cho một vùng:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection

@Composable
fun RtlDemo(content: @Composable () -> Unit) {
    CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Rtl
    ) {
        content()
    }
}
```

**Điều này chỉ đổi layout direction, không đổi locale hoặc dịch strings.** Trong bản phát hành, không ép mọi màn hình thành RTL nếu người dùng đang chọn tiếng Việt hoặc một locale LTR. Với phần nội dung bắt buộc hiển thị LTR, nên khoanh vùng đúng yêu cầu thay vì đổi cả ứng dụng.

## 6. Nút điều hướng và những hình ảnh không được phản chiếu

Mũi tên **Quay lại** là biểu tượng có hướng logic. Với Material Icons tương thích, dùng `AutoMirrored`:

```kotlin
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource

@Composable
fun BackIcon() {
    Icon(
        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
        contentDescription = stringResource(R.string.navigate_back)
    )
}
```

Hình ảnh của icon có thể đổi hướng theo layout, nhưng **ngữ nghĩa vẫn là quay lại**, không đổi thành “đi tới”.

| Hình ảnh | Có nên mirror? | Ghi chú |
| --- | --- | --- |
| Mũi tên Quay lại/Tiếp theo | **Thường có** | Dùng AutoMirrored phù hợp |
| Mũi tên tiến theo dòng đọc | Cân nhắc theo ngữ nghĩa | RTL có thể cần đảo |
| Logo thương hiệu | **Không** | Sai nhận diện nếu lật |
| Ảnh ghi chú, ảnh chụp | **Không** | Nội dung ảnh có tính nguyên bản |
| QR code, barcode | **Không** | Lật có thể ảnh hưởng khả năng quét |
| Bản đồ, biểu đồ tọa độ | Không tự động | Chiều trục có ý nghĩa dữ liệu |
| Play/Pause hoặc icon chức năng khác | Xem quy ước nền tảng | Không có quy tắc lật mọi icon |

Không lật cả bố cục bằng `graphicsLayer { scaleX = -1f }`: cách này có thể làm chữ, ảnh và vùng tương tác sai. Chỉ tác động đến thành phần thực sự có ý nghĩa hướng.

## 7. Ví dụ màn hình sổ tay Compose thích nghi RTL

Dữ liệu UI:

```kotlin
data class NoteRowUi(
    val id: Long,
    val title: String,
    val preview: String,
    val dateLabel: String
)
```

Màn hình dùng **Material 3**, resource theo locale, nút quay lại AutoMirrored và LazyColumn có key ổn định:

```kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotesListScreen(
    notes: List<NoteRowUi>,
    onBack: () -> Unit,
    onOpen: (Long) -> Unit,
    onCreate: () -> Unit
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(stringResource(R.string.notes_title)) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription =
                                stringResource(R.string.navigate_back)
                        )
                    }
                },
                actions = {
                    TextButton(onClick = onCreate) {
                        Text(stringResource(R.string.create_note))
                    }
                }
            )
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
            contentPadding = PaddingValues(
                start = 16.dp,
                end = 16.dp,
                top = 8.dp,
                bottom = 8.dp
            ),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            if (notes.isEmpty()) {
                item(key = "empty") {
                    Text(stringResource(R.string.notes_empty))
                }
            }

            items(
                items = notes,
                key = { note -> note.id }
            ) { note ->
                ListItem(
                    headlineContent = { Text(note.title) },
                    supportingContent = { Text(note.preview) },
                    trailingContent = { Text(note.dateLabel) },
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable { onOpen(note.id) }
                )
            }
        }
    }
}
```

Những điểm cần kiểm tra:

- Thanh công cụ và các thành phần Material 3 nhận hướng từ môi trường bố cục.
- `PaddingValues(start/end)` thích nghi với hai hướng mà không cần `if (rtl)`.
- Nút Quay lại dùng icon được hỗ trợ AutoMirrored; `contentDescription` lấy từ bản dịch.
- `ListItem` dùng vị trí đầu/cuối theo ý nghĩa layout.
- `LazyColumn` **không đảo thứ tự ghi chú** chỉ vì locale; thứ tự phải theo yêu cầu nghiệp vụ.
- `key = { note.id }` giữ danh tính khi Room/Flow phát bản ghi mới.
- `note.title` và `note.preview` là dữ liệu do người dùng tạo; không tự viết lại nội dung vì RTL.

**Để dùng ví dụ:** ứng dụng phải có các `R.string` ở mục 3 và dependency Compose Material 3/Material Icons tương ứng. Đoạn mã không tự tạo Repository hay ViewModel, chỉ mô tả tầng hiển thị.

## 8. Bidi: văn bản pha tiếng Ả Rập, mã và URL

Một ghi chú có thể có tiêu đề tiếng Ả Rập chứa từ LTR:

```text
ملاحظة عن Kotlin و Room
Mã ghi chú: NOTE-042
Email: support@example.com
Link: https://example.com/notes/42
```

Thuật toán **Unicode Bidirectional (Bidi)** sắp chữ hai hướng trong một dòng. Tuy nhiên các ký tự trung tính như dấu hai chấm, ngoặc và dấu gạch ngang có thể đứng ở vị trí bất ngờ khi bạn ghép chuỗi bằng tay.

### Cách xử lý theo thứ tự ưu tiên

1. Dịch cả câu bằng tài nguyên, không ghép nhiều nhãn hardcode.
2. Dùng placeholder có thứ tự trong resource để người dịch sắp câu phù hợp.
3. Giữ URL, email và ID **nguyên vẹn trong dữ liệu gốc**; điều chỉnh chỉ khi hiển thị.
4. Với đoạn động chèn vào câu ở hướng đối lập, dùng công cụ Bidi nếu cần.
5. Thử với dữ liệu thực có dấu ngoặc, số, mã và tên Kotlin/Room.

Ví dụ placeholder:

```xml
<!-- res/values/strings.xml -->
<string name="note_saved_message">Đã lưu ghi chú %1$s</string>

<!-- res/values-ar/strings.xml -->
<string name="note_saved_message">تم حفظ الملاحظة %1$s</string>
```

Trong Compose:

```kotlin
val message = stringResource(
    R.string.note_saved_message,
    noteCode
)
Text(message)
```

Đối với mã có hướng LTR chèn trong câu RTL, có thể cân nhắc dùng `androidx.core.text.BidiFormatter`:

```kotlin
import androidx.core.text.BidiFormatter

val contextIsRtl = true
val wrappedCode = BidiFormatter
    .getInstance(contextIsRtl)
    .unicodeWrap("NOTE-042")
```

`unicodeWrap` có thể thêm dấu định hướng phục vụ trình bày. **Không ghi giá trị đã wrap vào Room thay cho ID gốc**, vì có thể chứa ký tự điều khiển vô hình.

### TextField cho URL và email

Không ép toàn bộ biểu mẫu phải viết text theo RTL nếu một ô đang nhập URL. Có thể đặt hướng text LTR **chỉ cho nội dung trường phù hợp**:

```kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.runtime.Composable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextDirection

@Composable
fun UrlField(value: String, onValueChange: (String) -> Unit) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        textStyle = TextStyle(textDirection = TextDirection.Ltr),
        label = { Text("URL") }
    )
}
```

Một trường ghi chú hỗn hợp ngôn ngữ nên được thử với hướng chữ dựa theo nội dung, thay vì cố định `TextDirection.Rtl` hoặc LTR cho mọi trường.


## 9. Bản địa hóa số, thời gian và số lượng

RTL không chỉ là việc đổi vị trí nút. Danh sách ghi chú có thể hiển thị:

- Thời gian cập nhật, ví dụ “15/12/2026”.
- Số ghi chú chưa đồng bộ.
- Số ký tự trong biểu mẫu.
- Giá trị số hoặc tiền tệ của một loại ghi chú nghiệp vụ.

Không hardcode `"12 notes"` rồi chỉ căn phải. Tiếng Ả Rập có những quy tắc số lượng phức tạp hơn “một/nhiều”; Android cung cấp **plural resources**:

```xml
<!-- res/values/plurals.xml -->
<resources>
    <plurals name="notes_count">
        <item quantity="one">%1$d ghi chú</item>
        <item quantity="other">%1$d ghi chú</item>
    </plurals>
</resources>
```

Một bản tiếng Ả Rập đầy đủ cần được người biết ngôn ngữ rà soát:

```xml
<!-- res/values-ar/plurals.xml: minh họa các category -->
<resources>
    <plurals name="notes_count">
        <item quantity="zero">لا توجد ملاحظات</item>
        <item quantity="one">ملاحظة واحدة</item>
        <item quantity="two">ملاحظتان</item>
        <item quantity="few">%1$d ملاحظات</item>
        <item quantity="many">%1$d ملاحظة</item>
        <item quantity="other">%1$d ملاحظة</item>
    </plurals>
</resources>
```

Dùng trong Compose:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.pluralStringResource

@Composable
fun NotesCount(count: Int) {
    Text(
        pluralStringResource(
            R.plurals.notes_count,
            count,
            count
        )
    )
}
```

Tham số `count` thứ nhất **chọn category**, tham số thứ hai **điền vào `%1$d`** khi resource có chỗ định dạng. Đừng cho rằng mọi ngôn ngữ chỉ có `one` và `other`.

Nếu cần định dạng số tùy locale thay vì chỉ nội suy số nguyên, có thể dùng `java.text.NumberFormat` với locale đang cấu hình:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalConfiguration
import java.text.NumberFormat

@Composable
fun LocalizedNumber(count: Int): String {
    val locale = LocalConfiguration.current.locales[0]
    return NumberFormat.getIntegerInstance(locale).format(count)
}
```

Tương tự, ngày và giờ cần API định dạng theo locale/khu vực thời gian phù hợp thay vì chuỗi `"MM/dd/yyyy"` cố định. **Không thay đổi timestamp gốc trong Room** chỉ để phục vụ cách hiển thị của ngôn ngữ mới.

## 10. Biểu mẫu trong RTL: label, con trỏ và thông báo lỗi

Một màn hình tạo ghi chú có hai trường **Tiêu đề** và **Nội dung**. Material 3 `OutlinedTextField` tham gia bố cục theo hướng hiện hành, nhưng vẫn cần kiểm tra riêng:

- Label, supporting text và thông báo lỗi đã được dịch.
- Trường nhập URL/email có thể cần text direction LTR dù bố cục màn hình là RTL.
- Nội dung trộn tiếng Ả Rập với Kotlin hoặc URL có dấu câu dễ đọc.
- Khi bàn phím xuất hiện, không che nút Lưu và không làm lệch vị trí con trỏ.
- Trạng thái lưu `Saving`, `SavedLocal` hoặc `Error` dựa vào kết quả ViewModel/Repository, không dựa vào layout direction.

Ví dụ khai báo hai trường bằng resource:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorFields(
    title: String,
    body: String,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier.padding(start = 16.dp, end = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = { Text(stringResource(R.string.note_title)) },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = body,
            onValueChange = onBodyChange,
            label = { Text(stringResource(R.string.note_body)) },
            minLines = 3,
            modifier = Modifier.fillMaxWidth()
        )

        Button(onClick = onSave) {
            Text(stringResource(R.string.save_note))
        }
    }
}
```

Các key `note_title`, `note_body` và `save_note` là **resource bổ sung** cần có trong cả bản mặc định và bản tiếng Ả Rập. Ví dụ các giá trị:

| Key | Tiếng Việt | Tiếng Ả Rập |
| --- | --- | --- |
| `note_title` | Tiêu đề | العنوان |
| `note_body` | Nội dung | المحتوى |
| `save_note` | Lưu ghi chú | حفظ الملاحظة |

Khi một trường bị lỗi nhập liệu, dùng thông báo từ resource, chẳng hạn “Hãy nhập tiêu đề”, và để thông báo xuất hiện cùng trường đó. **Không dùng màu đỏ làm dấu hiệu duy nhất**; hỗ trợ phóng to chữ, TalkBack và vùng chạm hợp lý.

Nếu người dùng sửa nội dung khi đang ngoại tuyến, form phải giữ bản nháp theo yêu cầu nghiệp vụ. RTL không thay đổi chiến lược phục hồi `rememberSaveable`/ViewModel/Room: trường hợp cần giữ qua nhiều phiên phải lưu ở storage bền vững.

## 11. Room, Flow, ViewModel và WorkManager không phụ thuộc hướng chữ

Một kiến trúc ứng dụng sổ tay ưu tiên offline có thể có luồng:

```mermaid
flowchart LR
    DB["Room / SQLite"] --> DAO["DAO Flow"]
    DAO --> REPO["Repository"]
    REPO --> VM["ViewModel StateFlow"]
    VM --> UI["Compose LazyColumn"]
    RTL["LocalLayoutDirection<br/>LTR / RTL"] --> UI
    STR["string resources<br/>values / values-ar"] --> UI
    WM["WorkManager<br/>đồng bộ khi có mạng"] --> REPO
```

Trong kiến trúc này:

1. **Room** lưu dữ liệu ghi chú, ID, thời gian cập nhật và cờ `pendingSync`.
2. **Repository** đọc và ghi dữ liệu theo hợp đồng nghiệp vụ, không nhân đôi vì locale.
3. **ViewModel** cung cấp `StateFlow` danh sách đang hiển thị.
4. **Compose** chọn nhãn theo resource và dùng layout direction để bố trí.
5. **WorkManager** điều phối đồng bộ nền khi có mạng; trạng thái “Chờ đồng bộ” và “Đã đồng bộ” được dịch, còn giá trị cờ nghiệp vụ giữ nguyên.

Ví dụ Repository giao diện tối giản:

```kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteRowUi>>
}
```

ViewModel chuyển sang StateFlow:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {
    val notes: StateFlow<List<NoteRowUi>> =
        repository.observeNotes().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
```

`NoteRowUi` trong ví dụ màn hình có trường `dateLabel` đã format thành chuỗi. **Lưu ý khi chuyển locale:** nếu Repository chỉ phát một lần và lưu chuỗi dateLabel theo ngôn ngữ cũ, UI có thể tiếp tục hiển thị ngày sai locale. Nên lưu timestamp chuẩn trong nguồn dữ liệu và định dạng lại theo locale hiện tại, hoặc làm cho phần định dạng được tính lại khi cấu hình ngôn ngữ thay đổi.

**Không gọi `notes.reversed()` chỉ vì RTL.** Nếu danh sách sắp theo `updatedAt DESC`, thứ tự mới nhất trước phải là quyết định nghiệp vụ, không phải chiều đọc.

## 12. Gesture: “sang trái” không phải lúc nào cũng là “về cuối”

Với giao diện có thao tác vuốt một ghi chú để ghim hoặc lưu trữ, cần phân biệt:

- **Hướng vật lý:** delta X dương = di chuyển sang phải, âm = sang trái.
- **Hướng logic:** start → end phụ thuộc layout direction.

Trong LTR, **start → end** thường là sang phải. Trong RTL, **start → end** là sang trái.

Có thể viết một hàm thuần để kiểm tra hướng:

```kotlin
import androidx.compose.ui.unit.LayoutDirection

fun isMovingTowardEnd(
    deltaX: Float,
    direction: LayoutDirection
): Boolean = when (direction) {
    LayoutDirection.Ltr -> deltaX > 0f
    LayoutDirection.Rtl -> deltaX < 0f
}
```

| Độ dịch chuyển | LTR: về end? | RTL: về end? |
| --- | --- | --- |
| `deltaX = +30f` | Có | Không |
| `deltaX = -30f` | Không | Có |

**Đây chỉ là một phép phân loại delta**, chưa phải gesture hoàn chỉnh. Một thao tác vuốt thật cần tích lũy khoảng kéo, ngưỡng kích hoạt, xử lý huỷ và xung đột với cuộn. Không gọi thao tác xóa ở mỗi lần nhận `deltaX` nhỏ. Chỉ xác nhận nghiệp vụ khi người dùng hoàn tất gesture hợp lệ.

Nếu sản phẩm tuyên bố “vuốt từ đầu sang cuối để lưu trữ”, việc gắn cứng “vuốt sang phải” là sai với RTL. Nhưng nếu yêu cầu nghiệp vụ thực sự nói “vuốt về mép phải vật lý”, hãy giữ ý nghĩa vật lý và ghi rõ trong tài liệu UX.

## 13. Canvas, hiệu ứng, hệ thống insets và accessibility

Không phải mọi thứ tự đổi hướng:

- **Custom Canvas:** `x = 0` là tọa độ vật lý. Nếu vẽ một mũi tên có hướng logic, cần chuyển dựa trên `LayoutDirection`.
- **`absoluteOffset` và vị trí X cứng:** không phù hợp nếu bạn đang muốn phụ thuộc start/end. Dùng `Modifier.padding(start/end)`, các thành phần layout theo hướng hoặc tự tính tọa độ có giải thích.
- **Insets:** dùng `Scaffold` và `WindowInsets` phù hợp để tránh status/navigation bar; đừng tự thêm khoảng trống cố định ở “mép trái” rồi cho rằng đúng cho mọi ngôn ngữ.
- **Hình ảnh:** không mirror bản đồ, mã QR, logo, ảnh đính kèm, biểu đồ có trục dữ liệu mà chưa hiểu ý nghĩa.
- **Hiệu ứng chạm:** phản hồi nhấn và kết quả lưu vẫn phải phản ánh trạng thái nghiệp vụ thực tế. Chuyển RTL không thay đổi thời điểm ViewModel báo đã lưu.
- **Focus/accessibility:** điều hướng bằng bàn phím và TalkBack cần trật tự đọc có ý nghĩa. Nếu giao diện đã đổi hướng, hãy kiểm tra thứ tự focus và nhãn `contentDescription` của các nút có icon.

Một lỗi khó phát hiện là **hình hiển thị đã bị lật nhưng vùng chạm không theo đúng vị trí**. Khi tự dựng icon/vùng tương tác, kiểm thử cả hình ảnh, click và gesture trên emulator.

## 14. Compose Preview và kiểm thử trên thiết bị

### Preview RTL

Compose Preview hỗ trợ chọn locale; để nhìn rõ sự khác biệt trong một vùng độc lập, có thể ép hướng tương ứng:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.LayoutDirection

@Preview(
    name = "Arabic RTL",
    locale = "ar",
    showBackground = true
)
@Composable
fun ArabicNotesPreview() {
    CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Rtl
    ) {
        MaterialTheme {
            NotesListScreen(
                notes = listOf(
                    NoteRowUi(
                        id = 42L,
                        title = "ملاحظة عن Kotlin",
                        preview = "Room و Compose",
                        dateLabel = "15/12/2026"
                    )
                ),
                onBack = {},
                onOpen = {},
                onCreate = {}
            )
        }
    }
}
```

Trong Preview này:

- `locale = "ar"` cho môi trường tài nguyên tiếng Ả Rập.
- `LocalLayoutDirection.Rtl` bảo đảm vùng preview thực sự bố trí theo RTL.
- Chuỗi pha Arabic và Latin cho phép quan sát dấu câu/hướng chữ.
- Ngày `"15/12/2026"` chỉ là dữ liệu mẫu; bản thật phải định dạng theo locale.

**Preview không xác nhận manifest hoặc ngôn ngữ hệ thống hoạt động đúng**. Cần thử cả app trên thiết bị.

### Kiểm thử emulator

1. Xác minh `android:supportsRtl="true"`.
2. Chuyển ngôn ngữ thiết bị hoặc ngôn ngữ ứng dụng sang Arabic/Hebrew trong môi trường hỗ trợ.
3. Mở danh sách ghi chú, kiểm tra lề, thanh điều hướng, các icon và thứ tự hàng.
4. Nếu có Developer Options, thử **Force RTL layout direction** để tìm thành phần đang gắn cứng LTR. Đây chỉ là bài kiểm tra bố cục, không thay thế locale thật.
5. Xem dữ liệu hỗn hợp Arabic/Kotlin, URL, email và số; kiểm tra copy/paste, con trỏ và dấu câu.
6. Tăng cỡ chữ, xoay màn hình, thử bàn phím và TalkBack.
7. Tắt mạng; kiểm tra ghi chú trong Room vẫn hiển thị và trạng thái đồng bộ được dịch chính xác.

### Pseudo-locale

Một số môi trường Android hỗ trợ **pseudo-locale** để kiểm tra bản địa hóa. `en-XA` giúp lộ lỗi chuỗi quá dài; `ar-XB` hỗ trợ kiểm thử RTL với nội dung giả lập. Cách bật tùy phiên bản và cấu hình build.

**Không xem pseudo-locale là thay thế hoàn toàn cho bản dịch thật**: vấn đề Bidi, quy tắc số, font và thuật ngữ vẫn phải kiểm tra bằng dữ liệu thực.

## 15. UI test: xác nhận vị trí theo RTL thay vì chỉ xem ảnh

Với một `Row` gồm tiêu đề trước, nút hành động sau, ở RTL tiêu đề phải được đặt bên phải nút. Có thể kiểm thử tọa độ tương đối:

```kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.LayoutDirection
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class RtlRowTest {
    @get:Rule val rule = createComposeRule()

    @Test
    fun titleIsRightOfActionInRtl() {
        rule.setContent {
            CompositionLocalProvider(
                LocalLayoutDirection provides LayoutDirection.Rtl
            ) {
                Row {
                    Text(
                        "Note",
                        modifier = Modifier.testTag("title")
                    )
                    TextButton(
                        onClick = {},
                        modifier = Modifier.testTag("action")
                    ) {
                        Text("Open")
                    }
                }
            }
        }

        val titleBounds = rule
            .onNodeWithTag("title")
            .getUnclippedBoundsInRoot()

        val actionBounds = rule
            .onNodeWithTag("action")
            .getUnclippedBoundsInRoot()

        assertTrue(titleBounds.left > actionBounds.left)
    }
}
```

Bài test này chạy như **Compose instrumentation UI test** trong môi trường Android phù hợp. Nó chỉ xác nhận một điều kiện hình học. Cần thêm test nhãn dịch, accessibility, kích thước chữ lớn và gesture; không suy ra toàn bộ RTL đúng chỉ từ một assertion.

### Ma trận kiểm tra đề xuất

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Locale tiếng Việt/Anh | Giao diện LTR, nhãn mặc định đúng |
| Locale tiếng Ả Rập/Do Thái | Start ở phải, nhãn đúng, icon điều hướng hợp lý |
| Chữ Arabic pha Kotlin/Room | Từ LTR không đảo ký tự; dấu câu dễ đọc |
| URL/email/mã ghi chú | Nội dung được giữ nguyên, copy chính xác |
| Danh sách rỗng | Nhãn empty và CTA nằm đúng hướng |
| Danh sách thay đổi từ Room/Flow | ID và thứ tự nghiệp vụ không đổi khi RTL |
| WorkManager đồng bộ | Trạng thái dịch đúng nhưng điều kiện sync không đổi |
| Màn hình nhỏ/cỡ chữ lớn | Không tràn lề, còn thao tác được |
| Icon, logo, ảnh/QR | Chỉ icon có hướng được mirror |
| Vuốt start→end | Hành động theo ngữ nghĩa đúng ở LTR và RTL |

## 16. Lỗi phổ biến và hướng xử lý

| Lỗi | Tác hại | Cách xử lý |
| --- | --- | --- |
| Chỉ dịch strings mà quên hỗ trợ RTL | Nhãn Arabic trong bố cục LTR | Kiểm tra manifest, start/end và locale trên emulator |
| Ép layout RTL nhưng không dịch nhãn | Vị trí đúng, ngôn ngữ sai | Cung cấp tài nguyên `values-ar` |
| Dùng lề left/right cố định | Căn đầu/cuối sai trong RTL | Dùng `padding(start/end)` |
| Đảo danh sách khi gặp RTL | Thứ tự thời gian/ưu tiên bị phá | Giữ thứ tự nghiệp vụ |
| Lật cả view bằng `scaleX=-1f` | Chữ, ảnh và icon bị lật sai | Chỉ mirror icon có hướng |
| Dùng mũi tên Back cố định | Chiều điều hướng khó hiểu | Dùng AutoMirrored khi phù hợp |
| Buộc mọi trường text sang RTL | URL/email khó đọc hoặc con trỏ sai | Điều chỉnh hướng text theo loại nội dung |
| Ghép ID vào câu hardcode | Dấu câu lộn xộn trong Bidi | Resource tham số và BidiFormatter khi cần |
| Thay đổi bản ghi Room theo locale | Làm hỏng dữ liệu người dùng | Chỉ thay phần format/hiển thị |
| Bắt gesture “sang phải” thành start→end | Sai trong RTL | Phân biệt hướng logic và vật lý |
| Chỉ dùng Preview | Bỏ sót lỗi manifest, bàn phím và gesture | Thử thiết bị với locale thực |

## 17. Bài thực hành: màn hình ghi chú RTL-friendly

Giả sử màn hình sổ tay có ba bản ghi độc lập:

- Ghi chú **101** có tiêu đề `ملاحظة عن Kotlin`.
- Ghi chú **102** chứa URL `https://example.com/notes/102`.
- Ghi chú **103** có mã `NOTE-103` và trạng thái **chờ đồng bộ**.
- Danh sách đã được sắp theo `updatedAt DESC` thành `[101, 102, 103]`.
- Thanh công cụ có nút **Quay lại**, tiêu đề và nút **Tạo ghi chú**.
- Người dùng có thể vuốt **start → end** để đánh dấu ghi chú đã xem.

### Đề bài

**A.** Nêu thuộc tính manifest cần có và hai thư mục resource cơ bản để hiển thị tiếng Ả Rập.

**B.** Viết một `Row` có tiêu đề ở logical start và nút “Mở” ở logical end. Không dùng `if (rtl)` để tự hoán đổi vị trí.

**C.** Khi chuyển RTL, có phải đảo thứ tự ghi chú thành `[103, 102, 101]` không? Key của ghi chú 102 có đổi không?

**D.** Khi hiển thị URL/email, mã ID và tiêu đề Arabic pha từ “Kotlin”, cần phân biệt quyết định nào giữa layout direction và text direction?

**E.** Trong RTL, kéo sang phải (`deltaX > 0f`) có phải start → end không? Hướng vật lý nào mới tương ứng?

**F.** Chỉ ra ba cách kiểm thử RTL và một điểm mà Preview không thể xác nhận.

### Đáp án tự đối chiếu

**A.** `android:supportsRtl="true"` trong application; `res/values/strings.xml` cho nhãn mặc định và `res/values-ar/strings.xml` cho tiếng Ả Rập. Dùng `stringResource` và bố cục theo start/end.

**B.** Có thể viết:

```kotlin
Row(
    modifier = Modifier.fillMaxWidth(),
    horizontalArrangement = Arrangement.SpaceBetween
) {
    Text(note.title)
    TextButton(onClick = { onOpen(note.id) }) {
        Text(stringResource(R.string.open_note))
    }
}
```

**C.** **Không**. Thứ tự thời gian do `updatedAt DESC` quyết định, không phải locale. Key `note.id` của ghi chú 102 luôn là **102**.

**D.** Layout RTL quyết định bố cục hàng, lề và nút. Text direction quyết định chuỗi URL/mã LTR hoặc tiêu đề trộn nhiều hệ chữ được đọc thế nào. Giữ dữ liệu gốc; dùng resource placeholder và BidiFormatter nếu cần xử lý chuỗi chèn trong câu.

**E.** **Không**. Trong RTL, logical start nằm bên phải, end nằm bên trái. Do đó **sang trái** (`deltaX < 0f`) mới là start → end.

**F.** Preview với `locale="ar"`, chuyển ngôn ngữ emulator sang Arabic/Hebrew, dùng Force RTL trong Developer Options, và kiểm tra vị trí bằng Compose UI test đều hữu ích. Preview không thay thế kiểm tra manifest, bàn phím, trợ năng và gesture trên thiết bị.

### Bài tập mở rộng

Thêm nhãn `sync_pending` cho ghi chú 103, dùng tài nguyên dịch tương ứng. Khi WorkManager cập nhật cờ `pendingSync` trong Room, giao diện đổi nhãn đúng locale **nhưng không thay ID hoặc nội dung ghi chú**. Sau đó thử đổi locale, xoay màn hình, bật chữ lớn và tìm kiếm theo tiêu đề Arabic pha Latin.

## 18. Tổng kết

- **RTL là hướng bố trí logic**, không phải một phép lật toàn màn hình.
- **Locale, layout direction và text direction khác nhau**; cần dịch resource và bố trí giao diện đúng.
- Bật `android:supportsRtl="true"` và ưu tiên `start/end`, `Alignment.Start/End`, `Row` cùng các thành phần Material 3 hỗ trợ hướng.
- Sử dụng **AutoMirrored** cho icon có ý nghĩa hướng; không lật logo, ảnh, QR hay trục dữ liệu.
- Với URL, email và chuỗi trộn Arabic/Latin, kiểm tra Unicode Bidi và điều chỉnh text direction cục bộ khi cần.
- **Room, Flow, ViewModel và WorkManager** vẫn dùng cùng dữ liệu, ID và hợp đồng đồng bộ. Locale chỉ thay cách trình bày, nhãn và định dạng.
- Kết hợp **Preview, pseudo-locale, emulator với ngôn ngữ RTL thực, UI test và trợ năng** trước khi phát hành ứng dụng.

### Tài liệu tham khảo

- [Android Developers — Localization](https://developer.android.com/guide/topics/resources/localization): tài nguyên và ngôn ngữ.
- [Android Developers — Support RTL layouts](https://developer.android.com/training/basics/supporting-devices/languages#SupportRtl): quy tắc RTL trong Android.
- [Android Developers — Compose layouts](https://developer.android.com/develop/ui/compose/layouts/basics): Row, Column và các bố cục.
- [Android Developers — Compose lists](https://developer.android.com/develop/ui/compose/lists): danh sách và item key.
- [Android Developers — Compose resources](https://developer.android.com/develop/ui/compose/resources): stringResource và pluralStringResource.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, focus và khả năng tiếp cận.
- [Unicode Consortium — Bidirectional Algorithm](https://www.unicode.org/reports/tr9/): chữ hai chiều và quy tắc hiển thị.
