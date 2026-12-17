# Tách chuỗi dịch và biểu diễn số lượng bằng plural resource

Trong ứng dụng Android dành cho người học, cùng một màn hình có thể hiển thị “1 ghi chú”, “5 ghi chú”, “0 ghi chú đang chờ đồng bộ”, cùng các thông điệp tương đương khi giao diện chuyển sang tiếng Anh hoặc ngôn ngữ khác. Nếu lập trình viên viết cứng câu tiếng Việt trong Kotlin rồi ghép số đếm vào trước danh từ, kết quả có thể đúng ở một ngôn ngữ nhưng sai ngữ pháp hoặc sai trật tự câu ở ngôn ngữ khác.

Android cung cấp **string resources** để tách văn bản khỏi code và **plural resources** để hệ thống chọn dạng câu phù hợp với số lượng và locale. Trong **Jetpack Compose**, hai API thường dùng là `stringResource()` và `pluralStringResource()`.

Bài học thuộc chương **Bản địa hóa** của lộ trình **phát triển ứng dụng Android bằng Kotlin và Jetpack Compose**. Các ví dụ đặt trong bối cảnh màn ghi chú học tập, nơi ViewModel phát dữ liệu bằng StateFlow, Room giữ dữ liệu cục bộ, còn WorkManager đồng bộ khi có mạng. Mục tiêu là giữ **dữ liệu nghiệp vụ** độc lập với ngôn ngữ hiển thị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định văn bản cần đưa vào Android resources thay vì viết cứng trong Composable.
2. Tạo bộ mặc định tại `res/values/` và bản dịch tại `res/values-vi/` hoặc thư mục theo locale khác.
3. Hiển thị nhãn, mô tả, lỗi bằng `R.string` và `stringResource()`.
4. Khai báo `<plurals>` với những `quantity` thích hợp cho ngôn ngữ.
5. Giải thích hai nhiệm vụ riêng của count trong `pluralStringResource(id, count, count)`.
6. Sử dụng placeholder có vị trí `%1$d`, `%2$s` và kiểm tra sự tương thích giữa các bản dịch.
7. Phân biệt **chọn plural category** với **định dạng số** theo locale.
8. Tách ViewModel/repository khỏi thông điệp đã dịch để chuyển locale không làm thay đổi Room hoặc WorkManager.
9. Kiểm thử các số 0, 1, 2, 5, 11, 21, số lượng lớn, locale chưa hỗ trợ và giao diện RTL.

## 2. Vì sao không nên viết cứng chuỗi trong Kotlin?

Một cách triển khai dễ gặp:

~~~kotlin
@Composable
fun NotesHeadingIncorrect(count: Int) {
    Text("Bạn có " + count + " ghi chú")
}
~~~

Những hạn chế của mã này:

- Văn bản tiếng Việt nằm trong Kotlin, nên người dịch không thể chỉ sửa tệp resource.
- Chương trình giả định tất cả ngôn ngữ đều theo trật tự “Bạn có + số + ghi chú”.
- Danh từ được nối cố định, không xử lý các dạng số nhiều phức tạp.
- Các công cụ bản địa hóa khó phát hiện câu dịch nằm trong source.
- Khi ứng dụng đổi ngôn ngữ, chuỗi đã tạo và giữ sẵn có thể không tự đổi theo.

Một ví dụ khác:

~~~kotlin
fun noteCountMessage(count: Int): String {
    val noun = if (count == 1) "note" else "notes"
    return "$count $noun"
}
~~~

Quy tắc “1 là số ít, số khác là số nhiều” có thể phù hợp với câu tiếng Anh này nhưng không đại diện cho mọi ngôn ngữ. Trong tiếng Nga hoặc tiếng Ả Rập, hình thức ngữ pháp có thể phụ thuộc các quy tắc khác. Cách giải quyết không phải thêm rất nhiều `if/else` cho từng locale trong ViewModel, mà là để Android chọn câu từ plural resource.

**Nguyên tắc:** Kotlin quyết định **ý nghĩa, số lượng và trạng thái**; resource quyết định **câu diễn đạt** theo ngôn ngữ.

## 3. Cấu trúc thư mục resource và ngôn ngữ mặc định

Android quản lý string resources trong thư mục `res/`:

~~~text
app/
  src/main/
    res/
      values/
        strings.xml          # Giá trị mặc định, ví dụ tiếng Anh
      values-vi/
        strings.xml          # Bản tiếng Việt
      values-fr/
        strings.xml          # Bản tiếng Pháp nếu có
~~~

Ví dụ bộ mặc định:

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <string name="app_name">Learning Platform</string>
    <string name="notes_title">My notes</string>
    <string name="search_notes">Search notes</string>
    <string name="save_note">Save note</string>
    <string name="pending_sync">Waiting to sync</string>
</resources>
~~~

Bản tiếng Việt:

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <string name="app_name">Nền tảng học tập</string>
    <string name="notes_title">Ghi chú của tôi</string>
    <string name="search_notes">Tìm ghi chú</string>
    <string name="save_note">Lưu ghi chú</string>
    <string name="pending_sync">Đang chờ đồng bộ</string>
</resources>
~~~

`values/` là bộ tài nguyên **không có locale qualifier**; dự án có thể chọn nội dung mặc định là tiếng Anh, tiếng Việt hoặc ngôn ngữ khác. Trong bài này, ta dùng tiếng Anh làm giá trị mặc định và thêm tiếng Việt tại `values-vi/`. Sự lựa chọn phải thống nhất trong toàn dự án.

### 3.1. Resource ID không thay đổi theo ngôn ngữ

Cùng một mã Kotlin:

~~~kotlin
@Composable
fun NotesTitle() {
    Text(stringResource(R.string.notes_title))
}
~~~

có thể hiển thị **My notes** hoặc **Ghi chú của tôi** tùy locale đang áp dụng cho UI. Kotlin không cần kiểm tra:

~~~kotlin
if (language == "vi") ...
~~~

cho mỗi nhãn nhỏ. Android chọn biến thể resource từ các thư mục phù hợp.

### 3.2. Luôn chuẩn bị fallback hợp lệ

Nếu thiết bị dùng ngôn ngữ chưa có bản dịch, Android cần một giá trị dùng được ở `res/values/`. Một định danh chỉ tồn tại ở `values-vi/` có thể gây lỗi thiếu resource trên cấu hình khác.

Không nhất thiết tất cả tệp đều có tên `strings.xml`. Bạn có thể chia nguồn thành `notes_strings.xml`, `auth_strings.xml` trong cùng thư mục `values/`. Android tập hợp resource theo định danh, nên cần tránh trùng tên trong cùng cấu hình.

### 3.3. Không bản địa hóa nội dung do người dùng viết bằng cách thay resource

Nhãn **Tiêu đề ghi chú** là chuỗi UI. Còn tiêu đề do người học tự viết là **dữ liệu từ Room**, không tự đổi khi người dùng đổi locale. Nếu sản phẩm có tính năng dịch ghi chú riêng, đó là một nghiệp vụ khác, không phải chức năng của `stringResource()`.

## 4. Dùng stringResource trong Jetpack Compose

Một biểu mẫu ghi chú cần nhãn nhập liệu và nút Lưu:

~~~kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource

@Composable
fun NoteTitleInput(
    title: String,
    onTitleChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = title,
        onValueChange = onTitleChange,
        label = { Text(stringResource(R.string.note_title_label)) },
        modifier = modifier
    )
}
~~~

Resource cần khai báo trong cả bộ mặc định và bản dịch:

~~~xml
<!-- values/strings.xml -->
<string name="note_title_label">Note title</string>
~~~

~~~xml
<!-- values-vi/strings.xml -->
<string name="note_title_label">Tiêu đề ghi chú</string>
~~~

Các mẩu XML phía trên là **nội dung bên trong thẻ `<resources>`** của tệp thực, không phải tệp XML đứng độc lập. Trong code cần import `R` của module ứng dụng và dependency Compose Material 3 phù hợp.

Nếu mã Android không chạy trong Composable, có thể dùng:

~~~kotlin
val label = context.getString(R.string.note_title_label)
~~~

Cần `Context` với cấu hình ngôn ngữ phù hợp. Không lưu một bản `label` đã được dịch trong singleton dài hạn rồi giả định nó vẫn đúng sau khi người dùng đổi ngôn ngữ riêng cho ứng dụng.

## 5. Số lượng đòi hỏi một resource riêng

Xem cách nói một số lượng trong hai ngôn ngữ:

| Số đếm | Tiếng Anh | Tiếng Việt |
|---:|---|---|
| 0 | 0 notes | 0 ghi chú |
| 1 | 1 note | 1 ghi chú |
| 2 | 2 notes | 2 ghi chú |
| 5 | 5 notes | 5 ghi chú |

Trong tiếng Anh, danh từ cần thay đổi giữa `note` và `notes`. Tiếng Việt trong ví dụ này không cần biến đổi danh từ. Các ngôn ngữ khác có thể có thêm dạng.

Android hỗ trợ **quantity strings**, còn gọi là plural resources. Chúng dùng các thẻ `<plurals>` và `<item quantity="...">`.

Bộ mặc định tiếng Anh:

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <plurals name="notes_count">
        <item quantity="one">%1$d note</item>
        <item quantity="other">%1$d notes</item>
    </plurals>
</resources>
~~~

Bản tiếng Việt:

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <plurals name="notes_count">
        <item quantity="other">%1$d ghi chú</item>
    </plurals>
</resources>
~~~

Với một tài nguyên có tên `notes_count`, Kotlin sử dụng `R.plurals.notes_count`, **không phải** `R.string.notes_count`.

### 5.1. Vì sao tiếng Việt chỉ có other?

Quy tắc plural trong tiếng Việt đối với số đếm thông thường không bắt buộc tách dạng `one` và `other` cho cách nói này. Vì vậy một nhánh `other` diễn đạt được “0 ghi chú”, “1 ghi chú”, “2 ghi chú”.

Đừng thêm nhánh `one` vào mọi ngôn ngữ một cách máy móc chỉ vì đã thấy `one` trong bản tiếng Anh. Khi bổ sung locale mới, cần dựa vào quy tắc plural của locale và kiểm thử bằng các số đại diện.

### 5.2. Resource theo locale, không phải hàm if/else tự viết

Điểm quan trọng của plural resources là hệ thống chọn nhánh dựa trên **locale hiện hành và giá trị quantity**. Không có nhu cầu viết nhiều bộ xử lý ngữ pháp riêng trong ViewModel.

Android chọn nhánh `one` khi quy tắc locale xác định như vậy, còn `other` phục vụ những giá trị còn lại hoặc làm nhánh dự phòng theo cơ chế tài nguyên.

## 6. Sáu nhóm quantity và ý nghĩa của chúng

Những nhãn Android hỗ trợ bao gồm:

| Quantity | Ý nghĩa khái quát | Ghi chú |
|---|---|---|
| `zero` | Dạng ngữ pháp dành cho một nhóm số lượng, thường liên quan số 0 | Không phải locale nào cũng dùng |
| `one` | Một nhóm ngữ pháp thường tương ứng dạng số ít | Không chỉ có thể suy từ `count == 1` cho mọi locale |
| `two` | Nhóm dạng hai ở một số ngôn ngữ | Không phải bắt buộc trong tiếng Việt |
| `few` | Một nhóm số theo quy tắc locale | Không đồng nghĩa “mọi số nhỏ hơn 5” |
| `many` | Một nhóm số theo quy tắc locale | Phụ thuộc ngữ pháp từng ngôn ngữ |
| `other` | Nhóm mặc định/bổ sung | Nên có trong mỗi plural resource |

Tên nhóm là **nhãn của quy tắc ngữ pháp**, không phải tập câu `if` cố định. Ví dụ trong quy tắc cardinal plural điển hình:

| Số lượng | Tiếng Anh | Tiếng Việt | Tiếng Nga |
|---:|---|---|---|
| 0 | `other` | `other` | `many` |
| 1 | `one` | `other` | `one` |
| 2 | `other` | `other` | `few` |
| 5 | `other` | `other` | `many` |
| 11 | `other` | `other` | `many` |
| 21 | `other` | `other` | `one` |

Bảng chỉ minh họa cách phân loại **số nguyên** theo ngôn ngữ, không phải bộ bản dịch cho một danh từ cụ thể. Tiếng Ả Rập có thể cần các nhóm `zero`, `one`, `two`, `few`, `many` và `other`.

Từ đó rút ra ba quy tắc:

1. Không tự tạo `quantity="three"` hoặc `quantity="ten"` vì Android không định nghĩa những tên này.
2. Không cần viết cả sáu nhóm cho tiếng Việt khi câu chỉ yêu cầu `other`.
3. Cần có `other` trong tài nguyên và các nhóm bổ sung được ngôn ngữ thực sự sử dụng.

Nếu dự án hỗ trợ một locale có nhiều dạng, phối hợp với người dịch để viết câu đúng, không chỉ sao chép tiếng Anh vào mọi `item`.

## 7. Gọi pluralStringResource đúng trong Compose

Ví dụ:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.res.pluralStringResource

@Composable
fun NotesCounter(count: Int) {
    Text(
        pluralStringResource(
            R.plurals.notes_count,
            count,
            count
        )
    )
}
~~~

Hai lần truyền `count` có **hai vai trò khác nhau**:

~~~text
pluralStringResource(
    R.plurals.notes_count,
    count,  # Số lượng để chọn one/other/few/... theo locale
    count   # Đối số định dạng điền vào %1$d
)
~~~

Đây là sơ đồ giải thích tham số, **không phải đoạn Kotlin hợp lệ** vì sử dụng chú thích `#` để nhấn mạnh; lời gọi Kotlin đầy đủ nằm ngay phía trên.

Lần `count` đầu là quantity để Android chọn nhánh. Nếu resource có placeholder `%1$d`, lần thứ hai mới được dùng để chèn số vào câu.

### 7.1. Nếu bỏ đối số định dạng?

Ví dụ thiếu:

~~~kotlin
val wrongText = pluralStringResource(
    R.plurals.notes_count,
    count
)
~~~

Đoạn này không cấp đối số cho `%1$d`, nên không tạo thông điệp đã chèn số như mong muốn. Khi resource có placeholder, luôn truyền đối số định dạng đúng số lượng và kiểu.

### 7.2. API tương đương trong mã Android thường

Khi có `Context`:

~~~kotlin
val message: String = context.resources.getQuantityString(
    R.plurals.notes_count,
    count,
    count
)
~~~

`Resources.getQuantityString()` và `pluralStringResource()` đều thực hiện nhiệm vụ chọn câu theo số lượng. Với Compose, ưu tiên API Compose trong phần hiển thị để gắn việc đọc resource với cấu hình UI.

### 7.3. Đừng gọi R.string cho plurals

`R.string.notes_count` và `R.plurals.notes_count` là các loại resource khác nhau. Khi đã khai báo `<plurals name="notes_count">`, phải dùng API lấy quantity string. Không nên sao chép nhiều câu riêng như `notes_count_one`, `notes_count_many` rồi tự chọn trong Kotlin.

## 8. Số 0: ngữ pháp và trạng thái không dữ liệu là hai chuyện khác nhau

Một ứng dụng có thể hiển thị:

~~~text
0 ghi chú
~~~

hoặc thông báo giàu ngữ cảnh hơn:

~~~text
Bạn chưa có ghi chú nào
~~~

Cả hai có thể phù hợp, nhưng phục vụ **hai mục đích UX** khác nhau.

Nếu màn hình đếm số lượng, `pluralStringResource(R.plurals.notes_count, 0, 0)` có thể là đủ. Nếu đây là trạng thái rỗng, dùng một string resource riêng:

~~~xml
<!-- res/values/strings.xml -->
<string name="empty_notes">You have no notes yet</string>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<string name="empty_notes">Bạn chưa có ghi chú nào</string>
~~~

Composable:

~~~kotlin
@Composable
fun NotesCountOrEmpty(count: Int) {
    val message = if (count == 0) {
        stringResource(R.string.empty_notes)
    } else {
        pluralStringResource(
            R.plurals.notes_count,
            count,
            count
        )
    }
    Text(message)
}
~~~

Đây là **quyết định trạng thái sản phẩm**: nếu không có ghi chú, UI muốn một câu hướng dẫn. Nó không phải một cách thay thế thuật toán plural category.

Cần phân biệt thêm **đang tải dữ liệu** với **đã tải và số lượng bằng 0**. Nếu ViewModel có giá trị khởi tạo `count = 0` nhưng Room chưa trả kết quả, UI không nên lập tức kết luận “Bạn chưa có ghi chú”. Hãy mô hình hóa trạng thái loading/loaded rõ ràng khi nghiệp vụ cần.

## 9. Placeholder có vị trí cho phép đổi thứ tự câu

Một câu có thể chứa cả số lượng và tên người dùng:

~~~text
Minh has 3 notes waiting to sync
Có 3 ghi chú của Minh đang chờ đồng bộ
~~~

Nếu nối chuỗi theo thứ tự cố định, bản dịch không thể tự do đổi vị trí tên và số. Dùng placeholder có vị trí:

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <plurals name="pending_notes_by_user">
        <item quantity="one">%2$s has %1$d note waiting to sync</item>
        <item quantity="other">%2$s has %1$d notes waiting to sync</item>
    </plurals>
</resources>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <plurals name="pending_notes_by_user">
        <item quantity="other">Có %1$d ghi chú của %2$s đang chờ đồng bộ</item>
    </plurals>
</resources>
~~~

Compose:

~~~kotlin
@Composable
fun PendingNotesByUser(
    displayName: String,
    pendingCount: Int
) {
    Text(
        pluralStringResource(
            R.plurals.pending_notes_by_user,
            pendingCount,
            pendingCount,
            displayName
        )
    )
}
~~~

Ý nghĩa:

- `%1$d` lấy **đối số định dạng thứ nhất**, số ghi chú.
- `%2$s` lấy **đối số định dạng thứ hai**, tên hiển thị.
- Người dịch có thể đảo thứ tự placeholder mà không cần đổi danh sách tham số trong Kotlin.

### 9.1. Những format specifier thường gặp

| Placeholder | Mô tả | Loại đối số phù hợp |
|---|---|---|
| `%1$s` | Đối số thứ nhất dưới dạng chuỗi | `String` |
| `%2$d` | Đối số thứ hai dưới dạng số nguyên | `Int` hoặc kiểu số nguyên phù hợp |
| `%1$.1f` | Số thực với một chữ số sau dấu thập phân | `Double`/`Float` phù hợp |
| `%%` | Một ký tự phần trăm | Không cần thêm đối số |

Ví dụ phần trăm:

~~~xml
<string name="download_percent">Downloaded %1$d%%</string>
~~~

Tại Compose:

~~~kotlin
Text(stringResource(R.string.download_percent, 75))
~~~

Kết quả bản mặc định: `Downloaded 75%`.

### 9.2. Phải giữ kiểu đối số tương thích giữa bản dịch

Một bản dịch đổi `%1$d` thành `%1$s` mà không thống nhất với mã gọi có thể khiến phần định dạng không như mong muốn. Nguy hiểm hơn là yêu cầu định dạng nguyên `%d` nhưng Kotlin truyền `String`: có thể gặp exception định dạng khi chạy.

Trong quy trình dịch:

1. Giữ số thứ tự `1$`, `2$` ứng với ý nghĩa của đối số.
2. Chỉ đổi vị trí placeholder trong câu khi cần.
3. Không xóa hoặc nhân đôi placeholder ngoài chủ ý.
4. Kiểm tra tất cả nhánh `one`/`other`/... có cùng hợp đồng định dạng.
5. Tạo test các chuỗi có nhiều placeholder.

### 9.3. Dịch trọn câu, đừng dịch từng fragment

Tránh:

~~~kotlin
Text(
    stringResource(R.string.you_have) +
        " " + count + " " +
        stringResource(R.string.note_noun)
)
~~~

Với nhiều ngôn ngữ, vị trí số, danh từ, giới từ và sở hữu có thể thay đổi. Một plural resource chứa **cả câu** phù hợp hơn.

## 10. Định dạng số theo locale là bước khác pluralization

`1234` có thể được biểu diễn như `1,234` hoặc `1.234` tùy locale và ngữ cảnh. Số dùng để **chọn nhánh plural** vẫn là số nguyên thực, còn văn bản số có thể được định dạng trước để phù hợp ngôn ngữ.

Nếu muốn định dạng số có dấu phân cách nhóm chữ số rõ ràng, khai báo placeholder chuỗi:

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <plurals name="formatted_note_count">
        <item quantity="one">%1$s note</item>
        <item quantity="other">%1$s notes</item>
    </plurals>
</resources>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <plurals name="formatted_note_count">
        <item quantity="other">%1$s ghi chú</item>
    </plurals>
</resources>
~~~

Trong Compose, lấy locale từ cấu hình hiện hành:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.pluralStringResource
import androidx.core.os.ConfigurationCompat
import java.text.NumberFormat
import java.util.Locale

@Composable
fun LocalizedNoteCount(count: Int) {
    val configuration = LocalConfiguration.current
    val locale = ConfigurationCompat
        .getLocales(configuration)
        .get(0) ?: Locale.getDefault()

    val formattedCount = remember(locale, count) {
        NumberFormat.getIntegerInstance(locale).format(count)
    }

    Text(
        pluralStringResource(
            R.plurals.formatted_note_count,
            count,
            formattedCount
        )
    )
}
~~~

Chú ý hai đầu vào khác nhau:

- `count` chọn plural category.
- `formattedCount` đi vào `%1$s`.

Đoạn ví dụ giả định dự án có AndroidX Core và các dependency Compose cần thiết. Khi ứng dụng có **ngôn ngữ riêng** khác ngôn ngữ hệ thống, cần dùng configuration locale mà UI thực sự đang áp dụng, không gán cứng `Locale.US` cho mọi người dùng.

### 10.1. Vì sao không định dạng ngay trong ViewModel?

Một ViewModel phát `"1,234 notes"` có thể giữ chuỗi tiếng Anh dù người dùng vừa đổi sang tiếng Việt, nếu dòng trạng thái nghiệp vụ không phát thêm giá trị.

Nên phát các số:

~~~kotlin
data class NotesSummaryUiState(
    val noteCount: Int = 0,
    val pendingSyncCount: Int = 0
)
~~~

và để Composable tạo văn bản theo locale. Điều này giữ logic nghiệp vụ độc lập với cấu hình UI.

### 10.2. Không dùng định dạng để sửa dữ liệu sai

Nếu pending count là số âm do một lỗi tính toán, `NumberFormat` vẫn có thể hiển thị số đó. Repository/ViewModel phải xác định miền hợp lệ của số lượng và xử lý lỗi dữ liệu. Plural resource chỉ quyết định **cách diễn đạt** một số đã được nghiệp vụ xác nhận.

## 11. Ví dụ tổng hợp: Room, ViewModel, StateFlow và Compose

Giả sử màn hình **Ghi chú học tập** hiển thị tổng số ghi chú cục bộ và số ghi chú đang chờ đồng bộ. Room giữ dữ liệu, còn WorkManager gửi lên máy chủ khi có điều kiện mạng.

Repository cung cấp hai luồng đếm:

~~~kotlin
interface NotesCountRepository {
    fun observeLocalNoteCount(): Flow<Int>
    fun observePendingSyncCount(): Flow<Int>
}
~~~

Trong một ứng dụng nhiều tài khoản, repository phải giới hạn dữ liệu theo **ownerId** và phiên đăng nhập hiện hành. Mã sau lược bỏ logic phân quyền để tập trung vào bản địa hóa.

ViewModel:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn

data class NotesSummaryUiState(
    val totalCount: Int = 0,
    val pendingCount: Int = 0
)

class NotesSummaryViewModel(
    repository: NotesCountRepository
) : ViewModel() {

    val uiState: StateFlow<NotesSummaryUiState> =
        combine(
            repository.observeLocalNoteCount(),
            repository.observePendingSyncCount()
        ) { total, pending ->
            NotesSummaryUiState(
                totalCount = total,
                pendingCount = pending
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesSummaryUiState()
        )
}
~~~

Ví dụ `initialValue` bằng 0 chỉ để đơn giản; ứng dụng thực nên có trạng thái `Loading` hoặc `Ready` để không nhầm “chưa tải số liệu” với “đã xác nhận không có ghi chú”.

### 11.1. Resources cho số ghi chú đã lưu và đang chờ

~~~xml
<!-- res/values/strings.xml -->
<resources>
    <string name="notes_summary_title">Your notes</string>
    <string name="sync_complete">All notes are synced</string>

    <plurals name="saved_notes_count">
        <item quantity="one">%1$d note saved on this device</item>
        <item quantity="other">%1$d notes saved on this device</item>
    </plurals>

    <plurals name="pending_notes_count">
        <item quantity="one">%1$d note waiting to sync</item>
        <item quantity="other">%1$d notes waiting to sync</item>
    </plurals>
</resources>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<resources>
    <string name="notes_summary_title">Ghi chú của bạn</string>
    <string name="sync_complete">Tất cả ghi chú đã được đồng bộ</string>

    <plurals name="saved_notes_count">
        <item quantity="other">Đã lưu %1$d ghi chú trên thiết bị</item>
    </plurals>

    <plurals name="pending_notes_count">
        <item quantity="other">Có %1$d ghi chú đang chờ đồng bộ</item>
    </plurals>
</resources>
~~~

### 11.2. Compose nhận số và tự dịch

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp

@Composable
fun NotesSummaryContent(state: NotesSummaryUiState) {
    Column(modifier = Modifier.padding(16.dp)) {
        Text(stringResource(R.string.notes_summary_title))

        Text(
            pluralStringResource(
                R.plurals.saved_notes_count,
                state.totalCount,
                state.totalCount
            )
        )

        val pendingMessage =
            if (state.pendingCount == 0) {
                stringResource(R.string.sync_complete)
            } else {
                pluralStringResource(
                    R.plurals.pending_notes_count,
                    state.pendingCount,
                    state.pendingCount
                )
            }

        Text(pendingMessage)
    }
}
~~~

Một route thu thập StateFlow theo vòng đời:

~~~kotlin
@Composable
fun NotesSummaryRoute(
    viewModel: NotesSummaryViewModel
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesSummaryContent(state)
}
~~~

Cần import `getValue` và `collectAsStateWithLifecycle` từ Compose runtime/AndroidX lifecycle-compose. ViewModel được cung cấp qua cơ chế DI/factory phù hợp, không khởi tạo lại khi recomposition.

### 11.3. Mất mạng không có nghĩa lưu cục bộ thất bại

Người dùng có thể có:

- 7 ghi chú đã lưu trong Room.
- 3 ghi chú đang chờ đồng bộ.
- Không có kết nối Internet.

UI tiếng Việt có thể hiển thị:

~~~text
Đã lưu 7 ghi chú trên thiết bị
Có 3 ghi chú đang chờ đồng bộ
~~~

Cả hai câu đều đúng. Không dùng `pendingCount > 0` để đổi nhãn thành “Không lưu được ghi chú” nếu Room đã lưu thành công. Trạng thái đồng bộ với server tách biệt trạng thái lưu cục bộ.

## 12. WorkManager cập nhật số lượng, không định dạng câu

Một trình tự ngoại tuyến:

~~~mermaid
sequenceDiagram
    participant User as Người học
    participant DB as Room
    participant W as WorkManager
    participant API as Máy chủ
    participant UI as Compose
    User->>DB: Lưu ghi chú pendingSync=true
    DB-->>UI: Flow phát total/pending mới
    UI-->>User: Hiển thị plural resource đúng locale
    W->>DB: Đọc bản ghi chờ gửi
    W->>API: Đồng bộ
    API-->>W: Xác nhận
    W->>DB: Cập nhật pendingSync=false
    DB-->>UI: Flow phát pendingCount mới
    UI-->>User: Hiển thị thông điệp đã đồng bộ
~~~

WorkManager không cần biết có bao nhiêu dạng ngữ pháp ở tiếng Anh, tiếng Việt hoặc tiếng Nga. Worker phải làm đúng nghiệp vụ: gửi thay đổi, xử lý retry/idempotency và ghi kết quả về Room **sau xác nhận từ server**.

Từ Room, ViewModel nhận số lượng mới; Compose quyết định văn bản thông qua resource. Cơ chế này tránh hai lỗi:

1. Worker phát chuỗi tiếng Việt cứng, làm giao diện khác locale có thông điệp sai.
2. Composable trực tiếp gọi Worker mỗi lần recomposition để “cập nhật số lượng”.

### 12.1. Tính nhất quán của hai bộ đếm

Nếu tổng số ghi chú và số pending được đọc bằng **hai truy vấn Flow độc lập**, một thay đổi Room có thể làm hai nguồn phát ở những thời điểm hơi khác nhau. UI có thể thoáng thấy tổ hợp trung gian, ví dụ `totalCount=7` và `pendingCount=8`.

Nếu sản phẩm cần snapshot nguyên tử, cân nhắc một query tổng hợp hoặc giao dịch phù hợp để cung cấp cả hai giá trị trong cùng bản ghi kết quả. Đây là vấn đề thiết kế dữ liệu, không phải lỗi của pluralization.

## 13. Bản địa hóa trạng thái nghiệp vụ, lỗi và khả năng tiếp cận

Ngoài số lượng, các trạng thái như `Loading`, `Offline`, `Unauthorized` và `SaveFailed` cũng cần văn bản đã dịch.

Ví dụ:

~~~kotlin
sealed interface NotesUiState {
    object Loading : NotesUiState
    data class Ready(val notes: List<Note>) : NotesUiState
    object Offline : NotesUiState
    object SignInRequired : NotesUiState
}
~~~

Composable:

~~~kotlin
@Composable
fun NotesStatusText(state: NotesUiState) {
    when (state) {
        NotesUiState.Loading ->
            Text(stringResource(R.string.loading_notes))

        is NotesUiState.Ready ->
            Text(
                pluralStringResource(
                    R.plurals.notes_count,
                    state.notes.size,
                    state.notes.size
                )
            )

        NotesUiState.Offline ->
            Text(stringResource(R.string.offline_message))

        NotesUiState.SignInRequired ->
            Text(stringResource(R.string.sign_in_required))
    }
}
~~~

`Note` và các string keys trong ví dụ phải được định nghĩa trong dự án. Mỗi trường hợp nghiệp vụ có resource tương ứng, nhưng không phải mọi trường hợp đều là plural. Chỉ những câu phụ thuộc số lượng mới cần `<plurals>`.

### 13.1. Tách nhãn khỏi dữ liệu nhập

Với form sửa ghi chú:

~~~kotlin
OutlinedTextField(
    value = state.draftTitle,
    onValueChange = onTitleChanged,
    label = {
        Text(stringResource(R.string.note_title_label))
    }
)
~~~

Nhãn được dịch. `state.draftTitle` là nội dung người dùng gõ nên **không bị thay đổi** khi locale đổi. Nếu người học đang nhập bản nháp quan trọng, cần lưu theo chính sách ứng dụng (Room/SavedStateHandle với vai trò thích hợp), không dùng quá trình bản địa hóa để ghi đè.

### 13.2. Content description với số lượng cũng cần plural

Một biểu tượng thông báo có badge số chưa đọc có thể sử dụng:

~~~xml
<!-- res/values/strings.xml -->
<plurals name="unread_notification_description">
    <item quantity="one">%1$d unread notification</item>
    <item quantity="other">%1$d unread notifications</item>
</plurals>
~~~

~~~xml
<!-- res/values-vi/strings.xml -->
<plurals name="unread_notification_description">
    <item quantity="other">%1$d thông báo chưa đọc</item>
</plurals>
~~~

Trong Composable:

~~~kotlin
val description = pluralStringResource(
    R.plurals.unread_notification_description,
    unreadCount,
    unreadCount
)
Icon(
    imageVector = Icons.Default.Notifications,
    contentDescription = description
)
~~~

Đoạn mã cần đặt trong Composable và import icon/material tương ứng. Với TalkBack, cần kiểm tra không có hai node cùng đọc lặp số lượng vô ích. Không để icon có ý nghĩa mà `contentDescription` chỉ chứa một chuỗi hard-code.

## 14. Thay đổi locale khi ứng dụng đang chạy

Android có thể sử dụng ngôn ngữ hệ thống; trên các phiên bản và cấu hình thích hợp còn có cơ chế **ngôn ngữ riêng cho ứng dụng**. AndroidX AppCompat hỗ trợ thêm các cách quản lý app locales trên những cấu hình được hỗ trợ.

Đối với resource, nguyên tắc chung:

- Khi locale UI thay đổi, Android chọn lại biến thể của `R.string` và `R.plurals`.
- Activity có thể được tái tạo hoặc UI được cập nhật theo cơ chế ứng dụng, tùy cấu hình.
- Dữ liệu nghiệp vụ ở Room **không được xóa** chỉ vì đổi ngôn ngữ.
- WorkManager **không phải gửi lại** bản ghi chỉ vì lời mô tả đổi từ tiếng Việt sang tiếng Anh.

Một thiết kế không nên dùng:

~~~kotlin
class NotesViewModel : ViewModel() {
    var currentLabel = "Bạn có 5 ghi chú"
}
~~~

Nếu câu này được giữ trong ViewModel, nó không tự biết cần đổi thành bản tiếng Anh. Nên giữ `noteCount = 5` và để Composable chọn plural ở thời điểm vẽ.

### 14.1. Không lạm dụng Locale.getDefault

Khi ứng dụng có app-specific language, locale hiển thị của UI có thể khác một số giá trị mặc định toàn hệ thống trong các tình huống nhất định. Với định dạng số tùy chỉnh, dùng locale từ **cấu hình của UI/context hiện hành** thay vì gán cứng một `Locale`.

Với nhãn và plural trong Compose, API `stringResource()`/`pluralStringResource()` thường là lựa chọn đơn giản và đúng ngữ cảnh hơn việc lấy và cache chuỗi một lần trong singleton.

## 15. Cách đặt tên và cung cấp ngữ cảnh cho người dịch

Một resource rõ nghĩa giúp cả lập trình viên lẫn người dịch làm việc chính xác.

Nên đặt tên theo mục đích:

~~~xml
<string name="notes_save_button">Save note</string>
<string name="notes_empty_message">You have no notes yet</string>
<plurals name="notes_pending_sync_count">
    <item quantity="one">%1$d note waiting to sync</item>
    <item quantity="other">%1$d notes waiting to sync</item>
</plurals>
~~~

Tránh:

~~~xml
<string name="text1">Save</string>
<plurals name="count">
    <item quantity="other">%1$d items</item>
</plurals>
~~~

“Item” có thể là ghi chú, bài học, tải xuống hoặc thông báo. Một người dịch không thể chọn đúng danh từ nếu thiếu ngữ cảnh.

### 15.1. Comment trong XML

Có thể thêm comment:

~~~xml
<!-- Count of study notes saved locally on the device. -->
<plurals name="notes_saved_on_device">
    <item quantity="one">%1$d note saved on this device</item>
    <item quantity="other">%1$d notes saved on this device</item>
</plurals>
~~~

Comment này không hiển thị với người dùng, nhưng hỗ trợ nhóm dịch hiểu mốc nghiệp vụ **đã lưu cục bộ**, tránh dịch nhầm thành **đã đồng bộ lên máy chủ**.

### 15.2. Chuỗi không cần dịch

Với định danh kỹ thuật hoặc tên sản phẩm cố định, có thể dùng `translatable="false"` khi phù hợp:

~~~xml
<string name="product_code" translatable="false">LP-ANDROID</string>
~~~

Không dùng `translatable="false"` để che việc thiếu bản dịch của các thông báo UI thông thường.

### 15.3. Placeholder là một phần của hợp đồng

Trong tài liệu giao cho người dịch, ghi rõ:

- `%1$d` là số lượng.
- `%2$s` là tên hiển thị.
- Có thể thay đổi trật tự placeholder trong câu.
- Không được thay kiểu đối số tùy ý.
- Mỗi plural category cần được thử với một hoặc nhiều số đại diện.
- Những câu diễn đạt trạng thái mạng/lưu phải đúng mốc nghiệp vụ.

Người dịch có thể thay câu hoàn chỉnh; họ không cần bảo toàn thứ tự từng từ như bản tiếng Anh.

## 16. Lỗi thường gặp và cách khắc phục

### 16.1. Hard-code tiếng Việt trong Composable

~~~kotlin
Text("Đang tải ghi chú")
~~~

Với ứng dụng hỗ trợ bản địa hóa, chuyển sang `Text(stringResource(R.string.loading_notes))` và tạo bản dịch.

### 16.2. Dùng if count == 1 cho mọi ngôn ngữ

Quy tắc số nhiều không giống nhau giữa tiếng Anh, tiếng Việt, tiếng Nga, tiếng Ả Rập. Dùng plural resources và để Android chọn quantity.

### 16.3. Chỉ cung cấp resource ở values-vi

Một locale khác có thể không giải quyết được resource. Bảo đảm bộ mặc định `values/` cung cấp giá trị nền, đồng thời theo dõi độ phủ bản dịch.

### 16.4. Quên format arguments

`%1$d` cần đối số số nguyên. Trong lời gọi `pluralStringResource(id, count, count)`, hai lần `count` phục vụ hai mục đích.

### 16.5. Dùng count để chọn nhánh nhưng dùng số khác để hiển thị

Nếu quantity là 1 mà format argument được truyền 2 do lỗi trạng thái, Android có thể chọn câu số ít nhưng hiển thị số 2. Với ví dụ đơn giản, dùng **cùng một biến đếm** để chọn và chèn văn bản.

### 16.6. Bỏ qua ngôn ngữ có nhiều quantity

Chỉ có `one` và `other` phù hợp với bản tiếng Anh trong ví dụ, nhưng không đủ chất lượng cho mọi locale. Thêm các nhánh theo quy tắc ngôn ngữ đích.

### 16.7. Lẫn lộn giá trị 0 với Loading

Một StateFlow khởi tạo count bằng 0 không có nghĩa truy vấn Room đã hoàn tất. Dùng trạng thái tải/đã tải để hiển thị empty state đúng.

### 16.8. Lỗi mạng được diễn giải thành “không có ghi chú”

Người học vẫn có thể có ghi chú offline trong Room. Không coi mất mạng là dữ liệu cục bộ rỗng. Hiển thị trạng thái đồng bộ riêng.

### 16.9. Ghép các mảnh câu ở nhiều string resources

Những mảnh “Bạn có”, “ghi chú” không bảo đảm trật tự ở ngôn ngữ khác. Dịch nguyên câu với placeholder.

### 16.10. Không kiểm tra văn bản dài hoặc hướng RTL

Một câu dịch có thể dài hơn tiếng Anh nhiều lần. Bố cục Compose cần thích ứng với font scale, vùng màn hình và khả năng từ phải sang trái, không chỉ hiển thị đúng trên emulator mặc định.

## 17. Kiểm thử bản địa hóa và plural resources

### 17.1. Ma trận kiểm thử

| Tình huống | Đầu vào | Kỳ vọng |
|---|---|---|
| English, zero | `count=0` | Nhánh `other` hoặc empty state riêng |
| English, one | `count=1` | “1 note” |
| English, two | `count=2` | “2 notes” |
| Vietnamese, 0/1/2 | `count=0,1,2` | “ghi chú” đúng, không xen tiếng Anh |
| Ngôn ngữ nhiều dạng | `1,2,5,11,21` | Chọn category phù hợp locale |
| Số lượng lớn | `1234` | Câu đúng, định dạng số theo chính sách |
| Locale không hỗ trợ | Chọn locale khác | Fallback mặc định không lỗi |
| Đổi locale tại UI | Việt → Anh khi đang hiển thị | Nhãn và plural thay đổi; Room không bị ghi lại |
| Placeholder đảo thứ tự | Tên và số | Không đổi ý nghĩa đối số |
| Font scale lớn | Tăng font trong Settings | Văn bản không bị cắt |
| RTL | Dùng locale/pseudolocale RTL | Hướng bố cục, icon, focus hợp lý |
| WorkManager đồng bộ | pending từ 2 xuống 1 rồi 0 | Thông điệp cập nhật đúng |
| TalkBack | Đọc badge số thông báo | Ngữ pháp và ngữ cảnh rõ |

### 17.2. Pseudolocale

Android có các pseudo-locales thường dùng cho kiểm thử như `en-XA` (giúp thấy chuỗi dài và văn bản chưa bản địa hóa) và `ar-XB` (giúp phát hiện vấn đề bố cục RTL). Khả năng bật tùy cấu hình thiết bị/emulator và công cụ phát triển.

Pseudolocale giúp phát hiện:

- Chuỗi hard-code không thay đổi.
- Thành phần bị cắt do văn bản dài.
- Thứ tự hiển thị không tương thích RTL.
- Thiếu không gian cho thông điệp số lượng.
- Những vị trí mà placeholder và dấu câu bị đặt khó đọc.

Chúng **không thay thế** kiểm tra ngôn ngữ thật với người dịch hoặc người bản ngữ.

### 17.3. Test getQuantityString với context đã chọn locale

Ví dụ trong instrumentation test:

~~~kotlin
val result = localizedContext.resources.getQuantityString(
    R.plurals.notes_count,
    2,
    2
)

assertEquals("2 notes", result)
~~~

`localizedContext` là biến do test fixture tạo với locale tiếng Anh; không phải biến có sẵn. Khi triển khai test, phải tạo configuration context phù hợp và xác nhận môi trường Android đang giải quyết resource theo locale mong muốn.

Đừng viết một test kỳ vọng chuỗi tiếng Anh rồi chạy nó dưới mọi locale. Với nhiều ngôn ngữ, hoặc cố định locale của từng test, hoặc so sánh với resource tương ứng.

### 17.4. Compose UI test

Có thể dùng test rule tạo Composable với count 1 rồi count 2, kiểm tra văn bản. Việc thay đổi count phải khiến Composable đọc lại `pluralStringResource()` và phản ánh dữ liệu mới.

Test cũng cần kiểm tra sự khác nhau giữa:

- Đang tải số liệu.
- Đã tải, số lượng bằng 0.
- Đã tải, một hoặc nhiều ghi chú.
- Chờ đồng bộ nhưng đã lưu trên thiết bị.
- Đã đồng bộ và pending bằng 0.

Điểm quan trọng là **nội dung dịch phải phản ánh trạng thái thật**, không chỉ đúng cú pháp XML.

## 18. Bài thực hành: Thư viện học tập đa ngôn ngữ

**Bối cảnh giả định.** Ứng dụng Android bằng Kotlin và Jetpack Compose có màn **Thư viện của tôi**. Người học tải bài học, ghi chú và có thể làm việc ngoại tuyến. Room giữ dữ liệu; WorkManager đồng bộ những ghi chú chưa gửi khi có kết nối. Ứng dụng hỗ trợ mặc định tiếng Anh và bản tiếng Việt.

Màn hình cần hiển thị:

- Tiêu đề “Thư viện của tôi”.
- Số bài học đã tải.
- Số ghi chú lưu trên thiết bị.
- Số ghi chú chờ đồng bộ.
- Nút “Tạo ghi chú”, “Đồng bộ lại”.
- Thông điệp riêng khi chưa có ghi chú.

**Yêu cầu:**

1. Tạo `res/values/strings.xml` với các nhãn tiếng Anh và plural tương ứng.
2. Tạo `res/values-vi/strings.xml` với các bản dịch tiếng Việt.
3. Khai báo `downloaded_lessons_count`, `saved_notes_count` và `pending_notes_count`.
4. Với tiếng Anh, dùng nhánh `one` và `other`; với tiếng Việt, dùng nhánh `other` khi phù hợp.
5. Viết Composable nhận ba số lượng, hiển thị bằng `pluralStringResource()`.
6. Phân biệt count bằng 0 do **đã tải kết quả rỗng** với chưa có dữ liệu vì **đang tải**.
7. Viết một câu chứa cả tên người học và số lượng bằng `%1$d`, `%2$s` để có thể đổi vị trí trong bản dịch.
8. Giải thích vì sao Worker không cần biết ngôn ngữ của UI, và vì sao ViewModel chỉ nên giữ số lượng.
9. Đề xuất ít nhất sáu ca kiểm thử bao gồm các số 0, 1, 2, số lớn, locale đổi, thiếu bản dịch và cập nhật pending sau đồng bộ.

### Gợi ý tự đối chiếu

Một phần bộ mặc định tiếng Anh:

~~~xml
<resources>
    <string name="library_title">My library</string>
    <string name="create_note">Create note</string>
    <string name="sync_again">Sync again</string>
    <string name="empty_notes">You have no notes yet</string>

    <plurals name="downloaded_lessons_count">
        <item quantity="one">%1$d downloaded lesson</item>
        <item quantity="other">%1$d downloaded lessons</item>
    </plurals>

    <plurals name="saved_notes_count">
        <item quantity="one">%1$d note saved on this device</item>
        <item quantity="other">%1$d notes saved on this device</item>
    </plurals>

    <plurals name="pending_notes_count">
        <item quantity="one">%1$d note waiting to sync</item>
        <item quantity="other">%1$d notes waiting to sync</item>
    </plurals>
</resources>
~~~

Bản tiếng Việt:

~~~xml
<resources>
    <string name="library_title">Thư viện của tôi</string>
    <string name="create_note">Tạo ghi chú</string>
    <string name="sync_again">Đồng bộ lại</string>
    <string name="empty_notes">Bạn chưa có ghi chú nào</string>

    <plurals name="downloaded_lessons_count">
        <item quantity="other">Đã tải %1$d bài học</item>
    </plurals>

    <plurals name="saved_notes_count">
        <item quantity="other">Đã lưu %1$d ghi chú trên thiết bị</item>
    </plurals>

    <plurals name="pending_notes_count">
        <item quantity="other">Có %1$d ghi chú đang chờ đồng bộ</item>
    </plurals>
</resources>
~~~

Composable:

~~~kotlin
@Composable
fun LibraryCounters(
    downloadedCount: Int,
    noteCount: Int,
    pendingCount: Int
) {
    Column {
        Text(
            pluralStringResource(
                R.plurals.downloaded_lessons_count,
                downloadedCount,
                downloadedCount
            )
        )
        Text(
            pluralStringResource(
                R.plurals.saved_notes_count,
                noteCount,
                noteCount
            )
        )
        Text(
            pluralStringResource(
                R.plurals.pending_notes_count,
                pendingCount,
                pendingCount
            )
        )
    }
}
~~~

Cần các import Compose tương ứng. Khi `pendingCount == 0` và nguồn dữ liệu đã tải, sản phẩm có thể hiển thị `stringResource(R.string.sync_complete)` thay vì dòng “0 ghi chú đang chờ đồng bộ”. Đó là quyết định UX không thay đổi quy tắc plural.

### Câu hỏi mở rộng

Nếu sản phẩm mở rộng sang tiếng Nga và tiếng Ả Rập, vì sao bản dịch chỉ có `one` và `other` từ tiếng Anh có thể chưa đủ? Bạn sẽ dùng các số 1, 2, 5, 11, 21 cùng những trường hợp khác để kiểm thử và làm việc với người dịch thế nào? Nếu người dùng đổi ngôn ngữ sau khi WorkManager đã lưu dữ liệu vào Room, tại sao nội dung ghi chú và trạng thái đồng bộ không được reset?

## 19. Checklist áp dụng vào dự án

- [ ] Các câu do ứng dụng kiểm soát được tách khỏi Kotlin và đặt vào resource.
- [ ] Có bộ mặc định `values/` để mọi locale hỗ trợ có đường lui.
- [ ] Các bản dịch dùng chung tên định danh, có ngữ cảnh rõ ràng.
- [ ] Câu theo số lượng dùng `<plurals>`, không ghép danh từ thủ công.
- [ ] `other` được khai báo; những nhánh khác theo quy tắc ngôn ngữ.
- [ ] `pluralStringResource()` có quantity và format arguments tương ứng.
- [ ] Placeholder có vị trí và kiểu đúng với Kotlin trong mọi bản dịch.
- [ ] Trường hợp count = 0 được xử lý đúng UX và không nhầm với loading.
- [ ] Không nhầm lưu cục bộ trong Room với đồng bộ server.
- [ ] ViewModel giữ số và trạng thái, không giữ chuỗi dịch cố định lâu dài.
- [ ] Đổi locale không làm thay đổi ghi chú đã lưu hoặc kích hoạt tác vụ đồng bộ ngoài ý muốn.
- [ ] Đã kiểm thử 0, 1, 2, số nhiều, số lớn, locale chưa dịch, font scale và RTL.
- [ ] Accessibility và content description có thông điệp phù hợp số lượng.
- [ ] WorkManager cập nhật dữ liệu, còn Compose quyết định văn bản bản địa hóa.

## 20. Tài liệu tham khảo

- [Android Developers — String resources](https://developer.android.com/guide/topics/resources/string-resource): string, plurals, quantity và format strings.
- [Android Developers — Localize your app](https://developer.android.com/guide/topics/resources/localization): cấu trúc dịch và fallback.
- [Android Developers — Providing resources](https://developer.android.com/guide/topics/resources/providing-resources): resource qualifier và thuật toán chọn resource.
- [Android Developers — Resources in Compose](https://developer.android.com/develop/ui/compose/resources): `stringResource()`, `pluralStringResource()`.
- [Android Developers — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages): ngôn ngữ riêng cho ứng dụng.
- [Unicode CLDR — Plural Rules](https://cldr.unicode.org/index/cldr-spec/plural-rules): quy tắc nhóm số nhiều theo ngôn ngữ.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): nguồn dữ liệu cục bộ và Flow.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): luồng trạng thái.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ nền và retry.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics và mô tả dành cho công cụ hỗ trợ.

**Ghi nhớ:** tách các câu dịch khỏi mã bằng **string resources**. Với câu phụ thuộc số lượng, dùng **plural resources** để Android chọn đúng dạng theo locale. Trong `pluralStringResource(id, count, count)`, `count` thứ nhất chọn nhóm ngữ pháp còn `count` thứ hai điền vào `%1$d`. ViewModel, Room và WorkManager quản lý **dữ liệu thực**; Compose chọn văn bản bản địa hóa theo cấu hình đang được áp dụng.
