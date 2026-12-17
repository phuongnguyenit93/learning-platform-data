# Hỗ trợ tăng cỡ chữ mà không cắt nội dung quan trọng

> **Học phần:** Khả năng tiếp cận  
> **Phạm vi:** Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; kết nối giao diện với ViewModel và luồng dữ liệu, lưu ghi chú bằng Room, đồng bộ ngoại tuyến qua WorkManager, kiểm thử trên thiết bị và xem xét chất lượng trước khi phát hành Google Play. Bài tập trung vào **khả năng phóng to chữ và tái bố cục để người dùng vẫn đọc, nhập liệu và thao tác đầy đủ**.

## 1. Vấn đề thực tế: chữ lớn nhưng thông tin biến mất

Giả sử ứng dụng ghi chú có màn hình chi tiết gồm tiêu đề, nội dung dài, thời điểm cập nhật và nút **Lưu thay đổi**. Ở cỡ chữ mặc định, màn hình trông ổn. Khi người dùng vào **Cài đặt > Màn hình / Trợ năng > Cỡ chữ** (tên mục tùy thiết bị) và tăng cỡ chữ, tiêu đề có thể xuống ba dòng, nút chiếm hai dòng, phần nội dung dài hơn chiều cao màn hình.

Nếu giao diện dùng một hàng cao cố định, `maxLines = 1` và `TextOverflow.Ellipsis` cho tiêu đề, hoặc nút nằm dưới vùng không cuộn được, người dùng sẽ không còn nhìn thấy thông tin và hành động cần thiết. Đây là lỗi **bố cục**, không phải lý do để chặn người dùng tăng cỡ chữ.

Mục tiêu sau bài học:

1. Phân biệt đơn vị `sp` của chữ với `dp` của kích thước và hiểu font scaling của Android.
2. Viết Compose layout cho phép chữ **xuống dòng, tăng chiều cao và cuộn** khi cần.
3. Không làm mất nhãn, lỗi xác thực hoặc các nút quan trọng khi cỡ chữ tăng.
4. Thiết kế danh sách, biểu mẫu, hộp thoại và bố cục ngang có đường rơi về bố cục dọc.
5. Kiểm thử với cỡ chữ lớn, kích thước hiển thị lớn, cửa sổ hẹp và bàn phím mở.
6. Hiểu ranh giới với dữ liệu Room/ViewModel, công việc WorkManager và khôi phục trạng thái.

**Nguyên tắc trung tâm:** nội dung quan trọng phải **đọc được và đến được bằng thao tác cuộn/điều hướng**, không chỉ còn tồn tại trong dữ liệu phía dưới UI.

## 2. Chữ, điểm ảnh và không gian bố cục: sp khác dp thế nào?

Trong Android Compose:

| Đại lượng | Cách dùng | Ví dụ |
|---|---|---|
| `sp` (scale-independent pixel) | Kích thước chữ và khoảng cách dòng liên quan đến chữ. | `fontSize = 18.sp`; `lineHeight = 26.sp`. |
| `dp` (density-independent pixel) | Khoảng đệm, khoảng cách, chiều rộng, kích thước vùng thao tác. | `padding(16.dp)`; `heightIn(min = 48.dp)`. |
| `fontScale` và bộ chuyển đổi font của hệ thống | Thể hiện lựa chọn cỡ chữ của người dùng. | Người dùng chọn phóng to chữ trong Settings. |
| Không gian khả dụng | Kích thước thực tế Compose được cấp sau inset, cửa sổ, đa nhiệm. | Cùng thiết bị nhưng chia cửa sổ thì chiều rộng giảm. |

Ví dụ:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ScalableTitle(title: String) {
    Text(
        text = title,
        style = MaterialTheme.typography.headlineSmall
    )
}
```

Các kiểu chữ trong `MaterialTheme.typography` dùng cỡ chữ có thể phản hồi thiết lập font của hệ thống. Khi cần giá trị riêng, dùng `sp`:

```kotlin
import androidx.compose.ui.unit.sp

Text(
    text = "Nội dung ghi chú",
    fontSize = 18.sp,
    lineHeight = 26.sp
)
```

**Tránh những mẹo làm mất hỗ trợ phóng to chữ:**

- Không thay `sp` bằng kích thước chữ cố định tính từ `dp` hoặc pixel chỉ để giữ đúng hình thiết kế ở cỡ mặc định.
- Không cưỡng bức `fontScale = 1f` cho toàn giao diện nhằm ngăn chữ lớn.
- Không tự nhân `fontSize` với `fontScale` khi Compose đã dùng `sp`; có thể phóng to hai lần hoặc áp dụng sai quy tắc hệ thống.
- Không dùng một công thức tuyến tính đơn giản để dự đoán mọi chiều cao chữ. Trên các phiên bản Android hỗ trợ **non-linear font scaling** (ví dụ từ Android 14), các kích cỡ chữ có thể được điều chỉnh theo cách không tuyến tính. Hãy để Compose đo văn bản và kiểm thử bằng cài đặt thực tế.

Việc dùng `sp` là **điều kiện cần, chưa đủ**. Chữ có thể lớn đúng cài đặt nhưng vẫn bị cắt nếu bố cục đặt giới hạn chiều cao hoặc không cho người dùng cuộn.

## 3. Vì sao chữ bị cắt?

Phần lớn lỗi là tương tác của hai điều kiện: **văn bản cần thêm không gian** và **vùng chứa không cho nó mở rộng**.

```mermaid
flowchart TD
    A["Người dùng tăng cỡ chữ"] --> B["Text cần nhiều dòng / chiều cao hơn"]
    B --> C{"Layout có mở rộng và cuộn được?"}
    C -->|Có| D["Đo lại chiều cao, xuống dòng, cuộn đến nội dung"]
    C -->|Không| E["Nhãn bị cắt, nút ngoài màn hình, nội dung không đọc được"]
    E --> F["Sửa chiều cao cố định, maxLines và cấu trúc layout"]
```

Các nguyên nhân thường gặp:

- `Modifier.height(48.dp)` hoặc `requiredHeight(...)` bao quanh tiêu đề vốn có thể thành nhiều dòng.
- `maxLines = 1`, `softWrap = false` hoặc `overflow = TextOverflow.Ellipsis` đặt trên **nội dung bắt buộc phải đọc đủ**.
- Dùng `Row` quá nhiều thành phần rộng, mỗi thành phần bị ép vào một chiều ngang không đủ.
- Đặt nút ở dưới `Column` không cuộn, khiến nút nằm ngoài vùng hiển thị khi chữ cao lên.
- Thiếu xử lý insets hoặc bàn phím ảo làm phần nhập liệu/nút bị che.
- Giới hạn cứng kích thước dialog hoặc sheet làm văn bản không cuộn được.

Không phải mọi văn bản xuống dòng đều là lỗi. **Xuống dòng đúng là hành vi mong muốn** khi tăng cỡ chữ, miễn thông tin đầy đủ vẫn đọc được và không che nút điều khiển.

## 4. Anti-pattern: chiều cao cố định cộng với một dòng

Ví dụ dưới đây cố ý thể hiện mẫu dễ gây mất thông tin:

```kotlin
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
fun ProblematicNoteTitle(title: String) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(48.dp)
    ) {
        Text(
            text = title,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis
        )
    }
}
```

Khi title dài hoặc chữ lớn, người dùng chỉ thấy một đoạn kèm dấu ba chấm. Việc tăng chiều cao Box lên một con số khác, ví dụ `64.dp`, chỉ chuyển lỗi sang mức phóng to cao hơn hoặc sang ngôn ngữ có văn bản dài hơn.

**Sửa cho tiêu đề bắt buộc phải đọc:**

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun ReadableNoteTitle(title: String) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 12.dp)
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.headlineSmall,
            softWrap = true
            // Không giới hạn maxLines cho tiêu đề ở màn hình chi tiết.
        )
    }
}
```

`Column` được phép cao thêm khi văn bản xuống dòng. Cần bảo đảm **cha của Column** cũng không áp chiều cao cứng trái với nhu cầu. Nếu toàn bộ màn hình không đủ cao, thêm khả năng **cuộn** ở vùng nội dung phù hợp, thay vì cắt dòng chữ.

## 5. Xây dựng một màn hình chi tiết ghi chú có thể cuộn

Một giải pháp an toàn và dễ duy trì cho nội dung dài là đặt tiêu đề, nội dung, metadata và hành động trong `Column` có `verticalScroll`. Khi chữ lớn, phần nội dung có thể dài thêm, nhưng người dùng vẫn cuộn đến được các nút cuối màn hình.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class NoteDetailUi(
    val title: String,
    val body: String,
    val lastUpdatedLabel: String
)

@Composable
fun AccessibleNoteDetail(
    note: NoteDetailUi,
    onEdit: () -> Unit,
    onBackToList: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = note.title,
            style = MaterialTheme.typography.headlineSmall
        )
        Text(
            text = note.body,
            style = MaterialTheme.typography.bodyLarge
        )
        Text(
            text = note.lastUpdatedLabel,
            style = MaterialTheme.typography.bodyMedium
        )

        Button(
            onClick = onEdit,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text("Chỉnh sửa ghi chú")
        }

        OutlinedButton(
            onClick = onBackToList,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text("Quay lại danh sách")
        }
    }
}
```

Tại đây:

1. `Text` sử dụng kiểu chữ theo Material theme; mặc định có thể xuống dòng khi không bị ép bởi `maxLines`.
2. Chiều cao của phần văn bản **không bị khóa** ở một giá trị `dp`.
3. `verticalScroll` cho phép tiếp cận metadata và hai nút khi tổng chiều cao vượt viewport.
4. Hai nút sử dụng toàn bộ chiều rộng khả dụng nên nhãn dài có chỗ để xuống dòng. `heightIn(min = 48.dp)` đặt chiều cao **tối thiểu**, không cấm nút cao hơn.
5. Không giả định nút luôn nằm trong màn hình đầu tiên. Nếu không đủ chỗ, người dùng phải **cuộn được** tới nút.

`Arrangement.spacedBy(12.dp)` tạo khoảng cách nhất quán giữa các thành phần mà không cần chèn nhiều `Spacer` chỉ để đẩy nội dung xuống dưới.

**Khi nào dùng `LazyColumn` thay cho `Column(...verticalScroll())`?** Với danh sách nhiều ghi chú, dùng `LazyColumn` để chỉ dựng item cần thiết. Với một tài liệu chi tiết có số thành phần vừa phải, `Column` cuộn đơn giản và hợp lý. Tránh lồng một `LazyColumn` cuộn dọc vào `Column.verticalScroll` cùng chiều khi không có ràng buộc kích thước rõ ràng.

## 6. Bố cục ngang: chữ không thể tự co mãi

Một thẻ ghi chú có tiêu đề dài và nút thao tác bên cạnh. Một hàng ngang không ràng buộc có thể ép nhãn và nút ra khỏi màn hình.

**Mẫu cho một đoạn chữ và một nút biểu tượng:**

```kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteRowHeader(
    title: String,
    onOpenMore: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.Top
    ) {
        Text(
            text = title,
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.titleMedium
        )
        IconButton(
            onClick = onOpenMore,
            modifier = Modifier.sizeIn(
                minWidth = 48.dp,
                minHeight = 48.dp
            )
        ) {
            Icon(
                imageVector = Icons.Default.MoreVert,
                contentDescription = "Tùy chọn ghi chú"
            )
        }
    }
}
```

Trong `Row`, `Modifier.weight(1f)` dành phần chiều rộng còn lại cho Text **sau khi đã dành chỗ cho nút**. Text có thể xuống nhiều dòng và làm hàng cao lên; IconButton vẫn có vùng thao tác tối thiểu.

Đây chỉ là một trường hợp tương đối đơn giản. Nếu hàng có **hai hoặc ba nút mang nhãn chữ dài**, riêng việc dùng `weight` không nhất thiết đủ: mỗi nút có thể quá hẹp để đọc thoải mái. Khi đó, cân nhắc chuyển cụm nút sang `Column` hoặc một layout có khả năng tự xuống hàng theo không gian.

### Hai hành động quan trọng: ưu tiên xếp dọc khi không chắc đủ rộng

```kotlin
@Composable
fun NoteActions(
    onSave: () -> Unit,
    onCancel: () -> Unit
) {
    Column(
        verticalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.fillMaxWidth()
    ) {
        Button(
            onClick = onSave,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text("Lưu thay đổi")
        }

        OutlinedButton(
            onClick = onCancel,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text("Hủy và quay lại")
        }
    }
}
```

Cách này dùng thêm chiều cao nhưng tránh đặt hai nhãn dài cạnh nhau. Trong UI sản xuất, có thể chọn layout hàng ngang khi đủ chỗ, nhưng phải **kiểm thử ở font size lớn** chứ không chỉ dựa vào chiều rộng thiết bị.

## 7. Tái bố cục theo không gian khả dụng

Không nên suy ra “máy tính bảng thì chắc đủ chỗ”, vì ứng dụng có thể chạy trong multi-window. `BoxWithConstraints` cung cấp `maxWidth` của vùng composable đang được bố trí:

```kotlin
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AdaptiveActions(
    onSave: () -> Unit,
    onShare: () -> Unit
) {
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        if (maxWidth < 480.dp) {
            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                ActionSave(onSave, Modifier.fillMaxWidth())
                ActionShare(onShare, Modifier.fillMaxWidth())
            }
        } else {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                ActionSave(onSave, Modifier.weight(1f))
                ActionShare(onShare, Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun ActionSave(
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Button(onClick, modifier.heightIn(min = 48.dp)) {
        Text("Lưu ghi chú")
    }
}

@Composable
private fun ActionShare(
    onClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedButton(onClick, modifier.heightIn(min = 48.dp)) {
        Text("Chia sẻ ghi chú")
    }
}
```

`480.dp` chỉ là **giả định thiết kế minh họa**. Ngay cả khi `maxWidth` lớn hơn ngưỡng, chữ ở mức phóng to cao hoặc bản dịch dài vẫn có thể khiến bố cục hàng ngang thiếu chỗ; khi kiểm thử phát hiện điều đó, ưu tiên xếp dọc, hoặc dùng layout đo nội dung và điều chỉnh theo kích thước thực.

**Không dựa duy nhất vào `fontScale >= 1.5f` để quyết định chuyển layout:** kích thước chữ hiển thị còn bị chi phối bởi kiểu chữ, thay đổi theo phiên bản hệ điều hành, font và nội dung. Layout có khả năng tự mở rộng và kiểm thử trên cấu hình thật thường tin cậy hơn một phép tính chiều cao bằng hệ số thô.

Khi app có màn hình danh sách + chi tiết trên màn hình lớn, hãy để cả hai pane có **độ rộng đủ đọc và khả năng cuộn**. Bố cục thích ứng không chỉ là thêm pane, mà phải tránh việc cỡ chữ lớn khiến mỗi pane quá hẹp hoặc mất thao tác.

## 8. Biểu mẫu nhập liệu: label, lỗi và bàn phím cũng phải đọc được

Màn hình chỉnh sửa ghi chú thường có ô tiêu đề, ô nội dung, thông báo lỗi và nút lưu. Chữ lớn ảnh hưởng tới nhãn, nội dung đang gõ, đoạn hướng dẫn và khoảng trống còn lại khi bàn phím ảo xuất hiện.

Ví dụ đơn giản:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun AccessibleEditForm(
    title: String,
    body: String,
    errorMessage: String?,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề ghi chú") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = false,
            minLines = 2
        )

        OutlinedTextField(
            value = body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung ghi chú") },
            modifier = Modifier.fillMaxWidth(),
            minLines = 4
        )

        if (errorMessage != null) {
            Text(
                text = errorMessage,
                color = androidx.compose.material3.MaterialTheme.colorScheme.error
            )
        }

        Button(
            onClick = onSave,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text("Lưu ghi chú")
        }
    }
}
```

Điểm cần quan sát khi kiểm thử:

1. Nhãn và giá trị hiện tại không bị cắt khi chữ lớn.
2. Thông báo lỗi có thể xuống dòng đầy đủ. Không dùng `maxLines = 1` cho lỗi như “Không thể đồng bộ vì thiết bị chưa kết nối Internet”.
3. Khi bàn phím mở, người dùng **cuộn đến được nút lưu** hoặc nút luôn nằm trong vùng có thể chạm; hệ thống inset và chế độ điều chỉnh cửa sổ phải hoạt động đúng.
4. Trường văn bản dài cho phép người dùng xem/chỉnh sửa nội dung, không đặt vùng nhập vào container cố định quá thấp.
5. Trạng thái dữ liệu của ô nhập không được mất chỉ vì recomposition hoặc bố cục thay đổi. Với bản nháp quan trọng, ViewModel và cơ chế lưu trữ thích hợp phải đảm nhận.

`imePadding()` giúp phản ứng với IME inset trong nhiều cấu hình Compose, nhưng nó **không tự sửa mọi vấn đề bàn phím che nội dung**: còn phải xét cách Activity xử lý resize/insets và thành phần cha đã tiêu thụ inset hay chưa. Luôn thử trên thiết bị hoặc emulator.

## 9. Nút bấm, mục danh sách và vùng chạm

Chữ lớn không tự làm vùng chạm đủ lớn; ngược lại, một nút có chiều cao cố định đôi khi **không chứa nổi nhãn**.

- Dùng các thành phần Material phù hợp vì chúng có quy tắc mặc định về bố cục, trạng thái và vùng thao tác, nhưng vẫn kiểm thử thay đổi font.
- Dành **khoảng chạm tối thiểu hợp lý**, thường nhắm tới ít nhất khoảng 48 dp theo thực hành thiết kế Android; với nhu cầu cụ thể có thể cần lớn hơn.
- Ưu tiên `heightIn(min = 48.dp)` hoặc padding phù hợp thay cho `height(48.dp)` đối với nút có nhãn chữ có thể xuống dòng.
- Nút biểu tượng phải có nhãn ý nghĩa cho công nghệ hỗ trợ, ví dụ `contentDescription = "Xóa ghi chú"`; vùng chạm không nên chỉ nhỏ bằng nét biểu tượng.
- Một mục trong `LazyColumn` có tiêu đề, mô tả và trạng thái đồng bộ có thể cao lên khi chữ lớn. Không ép tất cả item về cùng một chiều cao cố định để giữ số lượng item trên màn hình.

**Vấn đề cụ thể với ListItem:** một thành phần thư viện có thể có bố cục, padding và giới hạn hiển thị riêng. Nếu tiêu đề hoặc mô tả thực sự quan trọng nhưng bị giới hạn số dòng, cân nhắc tự xây dựng item linh hoạt hoặc cung cấp màn hình chi tiết để đọc đầy đủ, đồng thời bảo đảm nút mở chi tiết hoạt động ở mọi cỡ chữ.

## 10. Truncation: chỗ nào được dùng dấu ba chấm?

Không phải lúc nào `TextOverflow.Ellipsis` cũng bị cấm. Quan trọng là **văn bản đó có cần đọc toàn bộ để hoàn thành tác vụ không** và **có cách xem đầy đủ hay không**.

| Nội dung | Có thể dùng ellipsis? | Thiết kế khuyến nghị |
|---|---|---|
| Tiêu đề đầy đủ ở màn hình chi tiết | Thường không. | Cho xuống dòng, cuộn nếu cần. |
| Mô tả lỗi thao tác hoặc điều kiện bảo mật | Không nên. | Hiển thị đủ, cho cuộn, liên kết hành động giải quyết. |
| Nhãn nút “Lưu và đồng bộ ghi chú” | Không nên cắt làm mất nghĩa. | Nút cao linh hoạt hoặc chuyển bố cục dọc. |
| Trích đoạn xem trước trong danh sách | Có thể, **nếu** toàn văn có thể mở ở màn hình chi tiết. | Hiển thị số dòng giới hạn hợp lý và hành động mở rõ ràng. |
| Thời điểm cập nhật hoặc trạng thái “Chưa đồng bộ” | Nên cố gắng hiển thị đầy đủ. | Tách sang dòng mới khi thiếu chiều ngang. |
| Văn bản pháp lý, quyền riêng tư hoặc xác nhận xóa | Không được giấu ý quan trọng sau dấu ba chấm. | Nội dung đọc đủ và nút xác nhận đến được. |

Ví dụ dùng ellipsis **chỉ** cho phần xem trước:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.ui.text.style.TextOverflow

Text(
    text = preview,
    maxLines = 2,
    overflow = TextOverflow.Ellipsis
)
// Người dùng vẫn có thể mở màn hình chi tiết đọc toàn văn.
```

**Đừng “chữa cháy” chỉ bằng contentDescription.** Nếu chữ hiển thị bị cắt nhưng Screen Reader có thể đọc toàn bộ, người dùng phóng to chữ mà không bật trình đọc màn hình vẫn mất thông tin. Cần cho nội dung đọc được bằng mắt, không chỉ có bản mô tả ẩn.

## 11. Dialog, bottom sheet, thông báo và những vùng nhỏ

Hộp thoại xác nhận xóa ghi chú thường có nhan đề, mô tả hậu quả và hai nút. Khi chữ phóng lớn, nhiều thành phần hơn có thể vượt chiều cao khả dụng.

Nguyên tắc:

1. Nội dung quan trọng của dialog phải **cuộn được** nếu dài, không bị cắt do chiều cao cố định.
2. Nút hủy/xác nhận phải luôn **đến được** và dễ phân biệt, ngay cả khi chữ xuống dòng.
3. Không dùng một hàng nút quá chật nếu hai nhãn dài; cân nhắc xếp dọc.
4. Khi dùng `AlertDialog` hoặc thành phần Material, vẫn cần kiểm thử với nội dung dài, nhiều ngôn ngữ, font lớn và cửa sổ thấp.
5. Với lựa chọn phức tạp hoặc điều khoản dài, cân nhắc một màn hình riêng có khả năng cuộn thay vì ép mọi nội dung vào popup nhỏ.

Ví dụ một màn hình xác nhận đầy đủ thay thế cho dialog quá hẹp:

```kotlin
@Composable
fun DeleteConfirmationContent(
    noteTitle: String,
    onConfirm: () -> Unit,
    onCancel: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Xóa ghi chú?",
            style = MaterialTheme.typography.headlineSmall
        )
        Text(
            text = "Bạn sắp xóa ghi chú: " + noteTitle +
                ". Hành động này có thể không hoàn tác được.",
            style = MaterialTheme.typography.bodyLarge
        )
        Button(
            onClick = onConfirm,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
        ) {
            Text("Xác nhận xóa")
        }
        OutlinedButton(
            onClick = onCancel,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
        ) {
            Text("Giữ ghi chú")
        }
    }
}
```

Mã trên là **nội dung có thể đặt trong một vùng được cấp chiều cao hữu hạn và có thể cuộn** hoặc trong màn hình toàn phần; không phải một dialog hoàn chỉnh. Nếu nhúng vào hộp thoại, cần bảo đảm container cha cho phép cuộn và bố cục nút phù hợp.

## 12. Không dùng chuyển đổi fontScale thủ công để ép vừa một dòng

Một kỹ thuật dễ bị lạm dụng là đo kích thước rồi giảm chữ đến khi vừa:

```kotlin
// Anti-pattern: không nên làm với văn bản quan trọng.
Text(
    text = title,
    fontSize = 12.sp,
    maxLines = 1,
    overflow = TextOverflow.Ellipsis
)
```

Ngay cả khi `12.sp` được hệ thống phóng to, tác giả đã **ép chữ nhỏ** so với kiểu chữ phù hợp và chỉ cho hiển thị một dòng. Việc giảm thêm `fontSize` theo chiều rộng màn hình có thể chống lại lựa chọn accessibility của người dùng.

Cần phân biệt:

- **Text tự đo và xuống dòng**: nên ưu tiên cho văn bản quan trọng.
- **Auto-size để lấp đầy khoảng trống trong giới hạn hợp lý**: có thể phù hợp với một thành phần đặc biệt, nhưng không được coi là cách thay thế chính cho layout linh hoạt.
- **Font scaling phi tuyến**: không tự quy đổi qua phép nhân/chia đơn giản giữa `sp` và `dp`, nhất là khi so sánh trên nhiều phiên bản Android.

Khi không thể chứa cả tiêu đề lẫn hành động trong một hàng, **thay đổi bố cục** trước khi nghĩ đến giảm cỡ chữ.

## 13. Liên hệ với ViewModel, StateFlow và dữ liệu Room

Cỡ chữ và bố cục là **đầu vào trình bày**, không phải thuộc tính phải sửa trong Room. Repository vẫn lưu đủ nội dung ghi chú; ViewModel vẫn phát dữ liệu dưới dạng state; Compose quyết định xuống dòng/cuộn theo cấu hình hiện hành.

Một mô hình đơn giản:

```kotlin
sealed interface NoteUiState {
    data object Loading : NoteUiState
    data object NotFound : NoteUiState
    data class Ready(val note: NoteDetailUi) : NoteUiState
    data class Error(val message: String) : NoteUiState
}
```

Trong màn hình:

```kotlin
@Composable
fun NoteDetailScreen(
    uiState: NoteUiState,
    onEdit: () -> Unit,
    onBack: () -> Unit
) {
    when (val state = uiState) {
        NoteUiState.Loading -> CircularProgressIndicator()
        NoteUiState.NotFound -> Text("Không tìm thấy ghi chú")
        is NoteUiState.Error -> Text(state.message)
        is NoteUiState.Ready -> AccessibleNoteDetail(
            note = state.note,
            onEdit = onEdit,
            onBackToList = onBack
        )
    }
}
```

Trong một ứng dụng thật, `uiState` thường đến từ `ViewModel` qua `StateFlow` và `collectAsStateWithLifecycle()`; dữ liệu ghi chú đến từ Room hoặc repository. Cả **Loading**, **NotFound** và **Error** đều phải có nội dung đọc được ở cỡ chữ lớn, không chỉ trường hợp Ready.

**Không lưu biến “đang phóng to chữ” vào ViewModel chỉ để vẽ lại Text** khi ứng dụng sử dụng thiết lập font hệ thống: Compose đo lại UI theo cấu hình. Nếu sản phẩm có tùy chọn tăng chữ **riêng trong ứng dụng**, quy định rõ tương tác với cỡ chữ hệ thống; không vô hiệu hóa thiết lập trợ năng chung.

Nếu Room cập nhật nội dung sau đồng bộ, tiêu đề hoặc đoạn mô tả có thể dài hơn trước. Vì vậy, bài kiểm thử phải dùng **dữ liệu dài bất thường**, không chỉ dữ liệu mẫu ngắn. Với WorkManager, việc đồng bộ vẫn chạy theo chính sách nền độc lập với font scaling; UI cần hiển thị đầy đủ trạng thái “Đang đồng bộ”, “Đồng bộ thất bại” và hành động thử lại.

## 14. Font lớn và bố cục thích ứng trên điện thoại, tablet, máy gập

Hai thiết bị cùng có chiều rộng `600.dp` không nhất thiết hiển thị giống nhau khi cỡ chữ hoặc font khác nhau. Việc chọn bố cục một cột hay hai cột cần xét **nội dung có sử dụng được** chứ không chỉ số cột muốn đạt.

| Điều kiện | Rủi ro | Phương án |
|---|---|---|
| Điện thoại hẹp, font lớn | Tiêu đề nhiều dòng, nút ở dưới màn hình. | Một cột, cuộn dọc, nút linh hoạt. |
| Tablet rộng, font lớn | Hai pane mỗi bên quá hẹp để đọc. | Điều chỉnh tỉ lệ pane hoặc về một pane khi cần. |
| Cửa sổ split-screen | Không gian thấp và hẹp bất ngờ. | Dựa vào constraints thực tế, không dựa vào loại thiết bị. |
| Máy gập ở tư thế có bản lề | Nội dung bị che ở vùng bản lề. | Dùng API adaptive/window layout để tránh vùng phân cách. |
| Người dùng tăng cỡ chữ và kích thước hiển thị | Mật độ nội dung giảm mạnh. | Kiểm thử tổ hợp, cho nội dung cuộn/reflow. |
| Bàn phím ảo mở | Nút lưu hoặc lỗi bị IME che. | Xử lý insets, scroll và focus phù hợp. |

Một layout tốt không nhất thiết giữ nguyên vị trí mọi thành phần. Nút có thể chuyển xuống dòng khác, metadata có thể nằm dưới tiêu đề, pane phụ có thể bị ẩn để tập trung vào nội dung chính. **Không mất thông tin và chức năng** quan trọng hơn việc giữ pixel-perfect so với thiết kế ban đầu.

## 15. Kiểm thử thủ công: ma trận kịch bản

Trước khi phát hành trên Google Play, thử ít nhất trên một điện thoại, một cấu hình cửa sổ hẹp và một cấu hình rộng; bổ sung thiết bị gập hoặc emulator tương ứng nếu sản phẩm hỗ trợ. Thử cỡ chữ ở mặc định, lớn và **rất lớn** (ví dụ mức phóng to khoảng 200% khi thiết bị hỗ trợ). Đây là mục tiêu kiểm thử hữu ích, không phải khẳng định mọi thiết bị có cùng các mốc chọn trong Settings.

| Kịch bản | Thao tác | Điều cần xác nhận |
|---|---|---|
| Tiêu đề dài | Mở ghi chú với tiêu đề 100–150 ký tự. | Tiêu đề đầy đủ có thể đọc, xuống dòng nhưng không bị cắt. |
| Nội dung dài | Mở ghi chú nhiều đoạn. | Cuộn tới cuối nội dung và tới nút hành động. |
| Lỗi đồng bộ dài | Tắt mạng, tạo lỗi đồng bộ giả lập. | Lý do và hướng xử lý hiển thị đầy đủ. |
| Form nhập liệu | Mở bàn phím, tăng chữ, nhập tiêu đề dài. | Trường đang nhập, lỗi và nút lưu vẫn tới được. |
| Xoay màn hình | Chuyển dọc/ngang với font lớn. | Không mất nội dung, focus và bản nháp không bị xóa ngoài ý muốn. |
| Multi-window | Thu nhỏ cửa sổ khi chữ đang lớn. | Bố cục reflow, không có hàng nút bị che. |
| Hai pane trên tablet | Mở danh sách + chi tiết. | Cả hai pane đủ đọc hoặc có cách tập trung vào từng pane. |
| Bottom sheet/dialog | Mở xác nhận xóa ghi chú có tiêu đề dài. | Hậu quả và cả hai hành động vẫn hiện/đến được. |
| TalkBack | Bật trình đọc màn hình, thao tác nút và đọc chi tiết. | Nhãn và thứ tự đọc rõ nghĩa, không mất hành động. |
| Dữ liệu mới sau sync | WorkManager cập nhật tiêu đề dài hơn. | Layout tự đo lại, không cắt text mới. |

Trong thử nghiệm, cần **cuộn đến tận cuối** và thử thật các nút. Chỉ nhìn ảnh chụp màn hình đầu tiên không chứng minh toàn bộ nội dung có thể tiếp cận.

### Những công cụ hữu ích

- **Android Emulator/Settings:** điều chỉnh Font size và Display size rồi thử thao tác trực tiếp.
- **Compose Preview:** xem nhanh nhiều kích thước màn hình và giá trị `fontScale` trong bản Preview; phải kiểm chứng lại trên thiết bị, đặc biệt với font scaling phi tuyến và bàn phím.
- **Android Studio Layout Inspector:** tìm vùng chứa áp kích thước bất hợp lý hoặc bị clip.
- **Accessibility Scanner / công cụ kiểm tra accessibility:** phát hiện một số vấn đề về nhãn, kích thước vùng chạm, độ tương phản; không thay thế thử văn bản dài và phóng to.
- **Logcat và Android Studio Profiler:** theo dõi crash, thay đổi cấu hình và tác động hiệu năng khi giao diện đo lại. Việc remeasure thêm ở font lớn là bình thường; chỉ tối ưu sau khi có số đo thực tế.

Nếu ứng dụng dùng nhiều ngôn ngữ, thử bản dịch dài (bao gồm ngôn ngữ có từ ghép dài). Thử cả chuỗi không có khoảng trắng hoặc ID dài: trong những trường hợp này, bạn có thể cần chiến lược xuống dòng/giới hạn nội dung có chủ đích và đường xem toàn văn.

## 16. Kiểm thử Compose: điều gì có thể tự động hóa?

Kiểm thử UI có thể xác nhận composable không mất nút quan trọng và người dùng cuộn tới được nút ở cỡ chữ lớn.

Ví dụ **ý tưởng test** với Compose UI Test và nguồn dữ liệu tĩnh:

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performScrollTo
import org.junit.Rule
import org.junit.Test

class LargeTextLayoutTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun saveActionRemainsReachable() {
        rule.setContent {
            AccessibleNoteDetail(
                note = NoteDetailUi(
                    title = "Tiêu đề ghi chú rất dài cần đọc trọn vẹn",
                    body = "Nội dung nhiều đoạn ...",
                    lastUpdatedLabel = "Cập nhật gần đây"
                ),
                onEdit = {},
                onBackToList = {}
            )
        }
        rule.onNodeWithText("Chỉnh sửa ghi chú")
            .performScrollTo()
            .assertExists()
    }
}
```

Đây là phép thử **cấu trúc và khả năng tìm thấy hành động**; test chưa chủ động tăng font size. Khi triển khai test thực tế, cần chạy với cấu hình phóng to chữ của emulator/thiết bị hoặc cung cấp môi trường `LocalDensity` kiểm thử thích hợp và xác nhận kích thước chữ thực. Trên các Android phiên bản mới, mô phỏng fontScale tuyến tính đơn giản chưa chắc phản ánh hoàn toàn non-linear font scaling.

Cũng lưu ý: `assertExists()` chỉ nói node có trong semantics tree; nó **không chứng minh** văn bản của mọi node không bị clip. Kết hợp kiểm tra vị trí/hình ảnh, thử cuộn và kiểm thử thủ công trên thiết bị. Nếu thay `assertExists()` bằng `assertIsDisplayed()`, một phần node hiện trên màn hình cũng chưa bảo đảm toàn bộ các dòng chữ đọc được.

### Test các trường hợp nguy hiểm

1. Có nội dung dài nhưng **không có dấu cách**.
2. Tiêu đề + metadata + hai nút ở mức chữ lớn.
3. Hộp thoại có cảnh báo dài và 2 hành động bắt buộc.
4. Bản nháp nhiều dòng khi mở bàn phím.
5. Thay đổi cỡ chữ hoặc xoay máy khi đang ở giữa luồng nhập dữ liệu.
6. Màn hình lỗi kết nối dài do WorkManager/repository phát trạng thái mới.

## 17. Lỗi phổ biến và hướng sửa

| Triệu chứng | Nguyên nhân hay gặp | Hướng khắc phục |
|---|---|---|
| Tiêu đề chỉ còn dấu “…” | `maxLines = 1` và `TextOverflow.Ellipsis` áp cho nội dung quan trọng. | Cho xuống dòng; dùng scroll nếu cần. |
| Chữ bị cắt ở đáy thẻ | `height(...)` / `requiredHeight(...)` giới hạn chiều cao. | Dùng nội dung tự đo; `heightIn(min = ...)` khi cần tối thiểu. |
| Nút lưu biến mất ở cỡ chữ lớn | `Column` không cuộn hoặc hàng nút bị ép. | `verticalScroll`, xếp dọc các nút, xử lý IME. |
| Nút có chữ nhưng vùng chạm rất thấp | Cố giữ kích thước pixel-perfect. | Dùng thành phần Material, min touch target và chiều cao linh hoạt. |
| Chữ lớn nhưng hai pane chật | Chọn hai pane chỉ dựa vào hướng máy. | Dựa vào constraints/window size và khả năng dùng thực tế. |
| Form bị bàn phím che | Thiếu xử lý insets/resize hoặc cha khóa chiều cao. | `imePadding`, cuộn, cấu hình IME phù hợp, thử trên thiết bị. |
| Chữ không thay đổi theo Settings | Chọn đơn vị hoặc cấu hình can thiệp vào font scaling. | Dùng kiểu chữ `sp`, không ép `fontScale = 1f`. |
| Tự nhân fontScale khiến chữ quá lớn | Nhân kích thước vốn đã được Android scaling. | Để Compose chuyển đổi `sp`; không tự nhân. |
| Có contentDescription nhưng chữ vẫn bị cắt | Chỉ bổ sung semantics, không sửa bố cục hiển thị. | Sửa khả năng đọc bằng mắt, đồng thời giữ hỗ trợ TalkBack. |
| Danh sách dài giật khi đổi cỡ chữ | Item bị remeasure nhiều hoặc làm việc nặng trong composition. | Dùng LazyColumn, giảm tác vụ đồng bộ, đo bằng Profiler. |

## 18. Bài tập thực hành

### Bài 1 — Phát hiện lỗi trong UI

Cho một màn hình có `Column(Modifier.height(500.dp))`, hai đoạn `Text(maxLines = 1, overflow = Ellipsis)`, và một `Button` ở dưới cùng. Ở font lớn, người dùng không thấy nút và không đọc được mô tả. Hãy nêu tối thiểu **ba nguyên nhân cụ thể** và đề xuất cách sửa không làm chữ nhỏ đi.

### Bài 2 — Thiết kế thẻ ghi chú

Một item danh sách có: tiêu đề dài, trạng thái “Chưa đồng bộ”, thời điểm sửa và nút “Xóa”. Hãy tổ chức nó thành các hàng/cột sao cho ở font rất lớn vẫn đọc đủ trạng thái và bấm được Xóa. Nếu chỉ giữ bản xem trước nội dung hai dòng, bạn phải bảo đảm điều gì?

### Bài 3 — Form và IME

Biểu mẫu gồm tiêu đề, nội dung ghi chú, lỗi “Không thể lưu vì tiêu đề trống” và nút “Lưu”. Người dùng mở bàn phím khi font đang tăng cao. Hãy mô tả thứ tự kiểm thử, cách đặt `verticalScroll` / `imePadding` và phương án khi nút bị che.

### Bài 4 — Tổ hợp điều kiện

Với một tablet đang chạy app trong cửa sổ hẹp, font lớn và cỡ chữ có tính phi tuyến, tại sao điều kiện “tablet => dùng Row với hai nút” là chưa đủ? Cách quyết định layout nào tốt hơn, và vì sao không nên tính chiều cao text đơn giản từ `fontSize.value * fontScale`?

### Bài 5 — Phân tầng dữ liệu

Room phát một ghi chú có body dài sau đồng bộ; ViewModel phát `NoteUiState.Ready`, Compose đang hiển thị màn hình chi tiết. Chỉ ra phần nào phụ trách giữ nội dung đầy đủ, phần nào phụ trách hiển thị có cuộn và vì sao WorkManager không nên biết fontScale của UI.

### Gợi ý tự đối chiếu

**Bài 1.** `height(500.dp)` giới hạn chiều cao, không cho cuộn; `maxLines = 1` cắt nội dung; các nút nằm sau đoạn văn không còn tới được. Sửa bằng layout tự đo, `verticalScroll`, cho text xuống dòng, nút có min height thay vì fixed height. Kiểm tra cả chiều cao cha.

**Bài 2.** Đặt tiêu đề và trạng thái vào `Column` có thể mở rộng; dùng một hàng riêng cho hành động có vùng chạm đủ, hoặc xếp hành động dưới metadata. Chỉ ellipsis phần xem trước khi người dùng có đường mở nội dung toàn văn. Không cắt trạng thái đồng bộ hay nhãn xóa quan trọng.

**Bài 3.** Thử font mặc định rồi lớn, mở/đóng IME, cuộn đến cuối, nhập nội dung dài và tạo lỗi. Dùng `Column` cuộn với insets hợp lý; nếu nút bị che, kiểm tra parent constraints, IME resize và chỗ đặt hành động. Không khắc phục bằng cách giảm font về mặc định.

**Bài 4.** Tablet có thể chạy multi-window, cỡ chữ lớn còn làm nhãn chiếm nhiều chiều rộng; dùng constraints thực tế và cân nhắc layout cột ở vùng hẹp, kiểm chứng với nội dung dài. Android có thể dùng non-linear font scaling; Compose đo chữ là cách đáng tin cậy hơn nhân hệ số tuyến tính.

**Bài 5.** Room lưu dữ liệu ghi chú đầy đủ; ViewModel đưa nội dung và trạng thái vào Flow/StateFlow; Compose dùng kiểu chữ hỗ trợ scaling và bố cục tự mở rộng/cuộn. WorkManager xử lý đồng bộ, retry và cập nhật Room, không điều khiển kích cỡ chữ hay cắt nội dung UI.

## 19. Checklist trước khi kết thúc bài

- [ ] Toàn bộ chữ quan trọng dùng kiểu chữ hỗ trợ font scaling; không ép cỡ chữ về mặc định.
- [ ] Tiêu đề, lỗi, cảnh báo và nhãn hành động không bị cắt do `maxLines = 1` hoặc chiều cao cố định.
- [ ] Nội dung dài có thể cuộn và người dùng tới được **mọi hành động thiết yếu**.
- [ ] Các hàng ngang có giải pháp khi text cần nhiều dòng; bố cục tự chuyển sang cột nếu cần.
- [ ] Form không mất nội dung khi bàn phím mở; nhãn/lỗi/nút lưu vẫn dùng được.
- [ ] Dialog, bottom sheet và các panel nhỏ đã được thử với văn bản dài.
- [ ] Vùng chạm và semantics cho nút biểu tượng rõ nghĩa.
- [ ] Đã thử chữ lớn, rất lớn, kích thước hiển thị lớn và multi-window.
- [ ] Đã thử dữ liệu thật hoặc dữ liệu giả dài bất thường, cả trạng thái loading/error/sync.
- [ ] Đã quan sát hoạt động trên thiết bị/emulator; không chỉ dựa vào Preview hoặc một assertion UI.

## 20. Tổng kết

Hỗ trợ tăng cỡ chữ trong Android **không chỉ là chọn `sp`**. Cần cho bố cục **đo lại, xuống dòng, tăng chiều cao, cuộn và tái sắp xếp** trong không gian thật. Chữ dài hơn không phải tình trạng cần che đi; điều quan trọng là người dùng vẫn đọc được nội dung, hiểu thông báo lỗi và chạm được vào các hành động cần thiết.

Trong ứng dụng Kotlin/Jetpack Compose, hãy để **Room** giữ dữ liệu đầy đủ, **ViewModel/StateFlow** cung cấp trạng thái màn hình và **WorkManager** xử lý đồng bộ nền; phần **Compose** chịu trách nhiệm hiển thị theo cỡ chữ và cửa sổ hiện hành. Cách tách tầng này giúp ứng dụng dễ đọc, vận hành tốt hơn trên nhiều thiết bị và tôn trọng thiết lập trợ năng của người dùng.

