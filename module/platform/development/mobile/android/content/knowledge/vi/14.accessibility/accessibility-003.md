# Giữ vùng chạm đủ dùng cho hành động ghi chú

Trong ứng dụng ghi chú Android xây dựng bằng **Kotlin và Jetpack Compose**, người dùng thường thao tác trên những nút nhỏ: mở ghi chú, chỉnh sửa, ghim, đánh dấu hoàn thành, xóa hoặc lưu bản nháp. Một biểu tượng hình bút chì rộng 24 dp có thể nhìn rất rõ, nhưng nếu ứng dụng chỉ cho phép chạm đúng vào 24 × 24 dp đó, thao tác sẽ khó hơn nhiều đối với người dùng có hạn chế vận động, đang sử dụng điện thoại bằng một tay hoặc cần tăng cỡ chữ.

**Vùng chạm (touch target)** là vùng màn hình chấp nhận thao tác, không nhất thiết trùng với **kích thước hình ảnh (visual size)**. Nguyên tắc thực hành phổ biến trong Android là cung cấp vùng chạm **ít nhất khoảng 48 × 48 dp** cho các điều khiển có thể tương tác. Biểu tượng bên trong vẫn có thể chỉ rộng 20–24 dp, miễn phần tử chứa nó có vùng chạm đủ lớn và không bị điều khiển bên cạnh tranh chấp.

Bài thuộc chương **Khả năng tiếp cận** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ví dụ dùng giao diện danh sách ghi chú với **Material 3, ViewModel và StateFlow**, nơi dữ liệu có thể được lưu bằng **Room**, đồng bộ ngoại tuyến qua **WorkManager**. Trọng tâm là **giữ thao tác ghi chú dễ chạm, dễ hiểu và kiểm thử được**, không thay thế các bài triển khai lưu trữ hay tác vụ nền.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **vùng hiển thị**, **vùng layout** và **vùng nhận chạm** của một điều khiển Compose.
2. Áp dụng mục tiêu **48 × 48 dp** cho nút sửa, ghim, xóa và các thao tác chính trong danh sách ghi chú.
3. Dùng `IconButton`, `IconToggleButton`, `Modifier.sizeIn`, `Modifier.clickable` và `minimumInteractiveComponentSize()` có chủ đích.
4. Giữ vùng chạm không chồng lên nhau khi nhiều hành động nằm trên một hàng, kể cả ở màn hình hẹp.
5. Cung cấp tên hành động đúng ngữ cảnh và trạng thái cho **TalkBack**, thay vì chỉ có một biểu tượng khó đoán.
6. Kiểm thử cả trung tâm **và mép vùng chạm**, kích thước thực tế của node, cỡ chữ lớn và công cụ kiểm tra accessibility.
7. Nhận biết những vấn đề ngoài phạm vi vùng chạm như hành động xóa nhầm, phản hồi khi đang lưu và vùng thao tác sát cử chỉ hệ thống.

## 2. Vùng chạm không đồng nghĩa kích thước biểu tượng

Một hành động “Chỉnh sửa ghi chú” có thể gồm ba lớp:

```text
┌─────────────────────────┐
│  Vùng chạm 48 × 48 dp   │
│                         │
│       ┌─────────┐       │
│       │  Icon   │       │
│       │24 × 24dp│       │
│       └─────────┘       │
│                         │
└─────────────────────────┘
```

- **Icon 24 × 24 dp:** kích thước hình nhìn thấy; nhỏ gọn và phù hợp phân cấp thị giác.
- **Bố cục 48 × 48 dp:** không gian dành cho điều khiển; có thể chứa khoảng trống trong suốt quanh icon.
- **Touch target:** vùng thực tế tiếp nhận pointer input. Nó cần đủ lớn và không bị phần tử khác che hoặc giành thao tác.

Trong Compose, một số thành phần Material 3 cung cấp vùng tương tác tối thiểu hoặc cơ chế hỗ trợ vùng chạm mở rộng theo cách triển khai của thư viện. Tuy nhiên, **không nên suy luận từ kích thước icon rằng vùng chạm chắc chắn đạt yêu cầu**; hãy kiểm tra đúng modifier và hành vi của thành phần trong phiên bản thư viện đang sử dụng.

### Vì sao dùng dp chứ không dùng px?

`dp` (density-independent pixel) là đơn vị kích thước bố cục giúp duy trì kích thước vật lý tương đối nhất quán giữa các màn hình có mật độ điểm ảnh khác nhau.

- `48.dp` không phải 48 pixel vật lý.
- `24.dp` phù hợp để minh họa một icon nhỏ.
- `sp` thường dùng cho chữ, vì liên quan đến cỡ chữ do người dùng cấu hình; không thay `48.dp` bằng `48.sp` cho vùng chạm.

Ở mức font scale lớn, kích thước nội dung và nhãn có thể tăng đáng kể. Vì thế **48 dp là mức mục tiêu tối thiểu để bắt đầu**, không phải chiều cao tối đa của nút. Một nút có nhãn nhiều dòng có thể cần lớn hơn.

### Khoảng cách giữa các vùng chạm

Hai nút 48 dp đặt sát nhau về hình học vẫn có ranh giới; tuy nhiên khi người dùng thao tác vội, chúng dễ bị nhấn nhầm. Khi có đủ chỗ, nên tạo khoảng cách trực quan, chẳng hạn **8 dp**, giữa các điều khiển cạnh nhau. Đây là giá trị thiết kế minh họa, không phải thay thế cho điều kiện mỗi vùng chạm có kích thước đủ lớn.

| Thành phần | Kích thước nhìn thấy | Mục tiêu vùng chạm | Ghi chú |
| --- | --- | --- | --- |
| Biểu tượng sửa ghi chú | Khoảng 24 × 24 dp | Ít nhất khoảng 48 × 48 dp | Bọc trong `IconButton` hoặc container tương tác phù hợp |
| Biểu tượng ghim | Khoảng 20–24 dp | Ít nhất khoảng 48 × 48 dp | Trạng thái ghim/bỏ ghim phải được diễn đạt rõ |
| Biểu tượng xóa | Khoảng 24 × 24 dp | Ít nhất khoảng 48 × 48 dp | Nên có xác nhận hoặc hoàn tác |
| Nút `Lưu ghi chú` có chữ | Do nội dung và padding quyết định | Không nhỏ hơn mục tiêu tương tác | Nút có thể cao hơn 48 dp ở font scale lớn |
| Toàn bộ hàng ghi chú có thể mở | Rộng theo hàng | Cao ít nhất khoảng 48 dp | Tránh chồng chức năng với nút phụ trên cùng hàng |

## 3. Nhận diện lỗi: chỉ làm icon nhỏ thành vùng chạm

Ví dụ sau có nguy cơ gây khó thao tác vì kích thước được gắn trực tiếp vào phần tử nhận click:

```kotlin
// Ví dụ để nhận diện lỗi, không nên dùng làm thiết kế cuối.
Icon(
    imageVector = Icons.Default.Edit,
    contentDescription = "Sửa ghi chú",
    modifier = Modifier
        .size(24.dp)
        .clickable { onEdit() }
)
```

Về mặt bố cục, phần tử chỉ được cấp 24 × 24 dp. Tùy cơ chế của Compose và môi trường, vùng chạm của điều khiển nhỏ có thể được **mở rộng ngoài layout bounds** để hỗ trợ accessibility, nhưng sự mở rộng đó **không tạo khoảng cách layout thật** và có thể cạnh tranh với các phần tử chạm gần nó.

Vì vậy, dù kiểm thử thấy bấm được ở vài điểm ngoài icon, **không nên thiết kế dựa vào vùng mở rộng ngầm**. Thay bằng một điều khiển được bố trí đủ không gian.

### Cách phù hợp với Material 3: `IconButton`

```kotlin
@Composable
fun EditNoteAction(onEdit: () -> Unit) {
    IconButton(
        onClick = onEdit,
        modifier = Modifier.size(48.dp)
    ) {
        Icon(
            imageVector = Icons.Default.Edit,
            contentDescription = "Chỉnh sửa ghi chú",
            modifier = Modifier.size(24.dp)
        )
    }
}
```

**Tách vai trò:**

- `IconButton` nhận thao tác chạm.
- `Modifier.size(48.dp)` chủ động dành chỗ cho nút trong bố cục.
- `Icon` hiển thị biểu tượng nhỏ nằm giữa nút.
- `contentDescription` giúp công nghệ hỗ trợ biết nút có ý nghĩa gì.

Ví dụ dùng các import Compose tương ứng:

```kotlin
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
```

Một số icon Material như `Edit` có thể đòi hỏi dependency bộ biểu tượng Material trong cấu hình Compose của dự án; với dự án không dùng bộ icon này, có thể thay bằng vector drawable được cung cấp sẵn. Điều quan trọng là **cấu trúc vùng chạm**, không phải tên bộ icon.

### Có cần luôn đặt `size(48.dp)` lên mọi `IconButton`?

Không nhất thiết. Material 3 đã có các quy tắc kích thước và vùng tương tác cho thành phần tiêu chuẩn. Việc thêm `size(48.dp)` trong ví dụ nhằm làm rõ không gian mục tiêu và tránh dựa vào vùng hit-test được mở rộng ngầm.

Trong giao diện thật, có thể dùng:

```kotlin
IconButton(
    onClick = onEdit,
    modifier = Modifier.sizeIn(
        minWidth = 48.dp,
        minHeight = 48.dp
    )
) {
    Icon(
        imageVector = Icons.Default.Edit,
        contentDescription = "Chỉnh sửa ghi chú"
    )
}
```

`sizeIn` đặt **giới hạn tối thiểu** mà vẫn cho phép phần tử lớn hơn khi cần. Nếu phần tử cha áp đặt ràng buộc không đủ chỗ, cần sửa bố cục cha, không thể bảo đảm mọi modifier con được đáp ứng vô điều kiện.

## 4. `minimumInteractiveComponentSize()` và giới hạn sử dụng

Material 3 cung cấp modifier `minimumInteractiveComponentSize()` để hỗ trợ bố trí khoảng không gian tối thiểu cho thành phần tương tác, thường hướng đến kích thước 48 × 48 dp.

Ý tưởng:

```kotlin
import androidx.compose.material3.minimumInteractiveComponentSize

Box(
    modifier = Modifier
        .minimumInteractiveComponentSize()
        .clickable(onClick = onClick)
) {
    Text("⋯")
}
```

Đây là ví dụ **minh họa một modifier**, không phải nút hoàn chỉnh để đưa vào sản phẩm: `Text("⋯")` không có nhãn hành động có ý nghĩa và chưa có thiết kế focus/semantics đầy đủ. Với hành động biểu tượng thông thường, `IconButton` vẫn dễ dùng và ít sai hơn.

### Những điểm cần phân biệt

1. Modifier `minimumInteractiveComponentSize()` góp phần **dành không gian layout** cho điều khiển phù hợp, không phải lệnh tự động mở rộng mọi vùng click tùy ý.
2. Compose UI cũng có cơ chế hỗ trợ kích thước touch target tối thiểu đối với một số node có pointer input; **layout bounds** và **hit-test bounds** có thể không trùng nhau.
3. Không nên áp dụng đồng thời hàng loạt `size(48.dp)`, `minimumInteractiveComponentSize()` và padding tùy tiện mà không đo kết quả. Mục tiêu là một điều khiển đủ chạm, không phải tích lũy thêm khoảng trắng vô hạn.
4. Đừng ép `Modifier.size(48.dp)` lên một nút có nhãn dài cần nhiều dòng. Với nút chữ, ưu tiên giới hạn tối thiểu (`heightIn` hoặc `sizeIn`) và cho phép nội dung nở.

**Nguyên tắc lựa chọn:** ưu tiên thành phần Material 3 có sẵn; chỉ bổ sung modifier bảo đảm kích thước hoặc semantics khi yêu cầu bố cục thực tế chưa được đáp ứng.

## 5. Hàng ghi chú có nhiều hành động: chia không gian trước khi làm đẹp

Một hàng ghi chú thường gồm:

- Tiêu đề/nội dung tóm tắt có thể nhấn để mở chi tiết.
- Nút **Chỉnh sửa**.
- Nút **Xóa**.
- Có thể thêm nút **Ghim** hoặc menu “Tùy chọn”.

Trên màn hình 320 dp, nếu mỗi nút phụ cần ít nhất 48 dp, ba nút đã chiếm 144 dp, chưa tính khoảng cách và padding. Nếu tất cả được đặt ngang không tính toán, vùng tiêu đề sẽ quá hẹp hoặc các nút bị ép nhỏ.

### Mẫu hàng với hai hành động phụ

```kotlin
data class NoteRowModel(
    val id: Long,
    val title: String,
    val summary: String
)

@Composable
fun AccessibleNoteRow(
    note: NoteRowModel,
    onOpen: (Long) -> Unit,
    onEdit: (Long) -> Unit,
    onDelete: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 8.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier
                .weight(1f)
                .heightIn(min = 48.dp)
                .clickable(
                    role = Role.Button,
                    onClickLabel = "Mở ghi chú",
                    onClick = { onOpen(note.id) }
                )
                .padding(vertical = 8.dp),
            verticalArrangement = Arrangement.Center
        ) {
            Text(
                text = note.title,
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = note.summary,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
        }

        Spacer(modifier = Modifier.width(8.dp))

        IconButton(
            onClick = { onEdit(note.id) },
            modifier = Modifier
                .size(48.dp)
                .semantics {
                    contentDescription = "Chỉnh sửa ghi chú"
                }
        ) {
            Icon(
                imageVector = Icons.Default.Edit,
                contentDescription = null,
                modifier = Modifier.size(24.dp)
            )
        }

        IconButton(
            onClick = { onDelete(note.id) },
            modifier = Modifier
                .size(48.dp)
                .semantics {
                    contentDescription = "Xóa ghi chú"
                }
        ) {
            Icon(
                imageVector = Icons.Default.Delete,
                contentDescription = null,
                modifier = Modifier.size(24.dp)
            )
        }
    }
}
```

Các import được dùng trong ví dụ gồm `Row`, `Column`, `Spacer`, `Alignment`, `Arrangement`, `fillMaxWidth`, `heightIn`, `padding`, `size`, `weight`, `clickable`, `Role`, `semantics`, `contentDescription`, `TextOverflow`, `MaterialTheme`, `IconButton`, `Icon` và bộ biểu tượng `Edit`/`Delete`.

**Lưu ý về `contentDescription`:** ở mẫu này, mô tả hành động được đặt trên `IconButton` và icon trang trí bên trong dùng `contentDescription = null` để tránh lặp nội dung. Đó là một chiến lược; bạn cũng có thể đặt mô tả phù hợp trực tiếp trên `Icon` trong những thành phần Material chuẩn. Điều quan trọng là **cây semantics cuối cùng có một tên hành động rõ ràng**, không phải cả hai cách mô tả cùng lúc gây đọc trùng.

Với màn hình có nhiều ghi chú, nên cân nhắc đưa **tên ghi chú** vào nhãn nút khi cần phân biệt, ví dụ “Xóa ghi chú Mua sữa”. Nếu tên quá dài, có thể dùng nhãn có cấu trúc hoặc thông tin ngữ cảnh mà TalkBack vẫn hiểu; không đặt nguyên một chuỗi hàng trăm ký tự cho mọi nút mà không kiểm thử trải nghiệm đọc.

### Vì sao không dùng `fillMaxWidth()` cho tiêu đề?

Nếu `Column` chứa tiêu đề cố chiếm hết bề ngang trong `Row`, hai `IconButton` còn lại có thể không được cấp không gian mong muốn. `weight(1f)` cho khu vực văn bản sử dụng **phần không gian còn lại** sau khi nút và khoảng cách đã được phân bổ.

### Vì sao khu vực tiêu đề có `heightIn(min = 48.dp)`?

Tiêu đề ngắn vẫn có một vùng nhấn đủ cao. Nếu tiêu đề dài làm `Column` lớn hơn 48 dp, nó **được phép nở**. Kích thước tối thiểu là mục tiêu chạm, không phải chiều cao cố định.

Với một hàng có nhiều điều khiển, hãy chọn **tránh chồng vùng click**. Trong ví dụ, vùng mở ghi chú và hai vùng nút có bố cục tách riêng; không đặt `clickable` lên toàn `Row` rồi dựa vào sự lan truyền pointer để phân biệt với hai nút con.

## 6. Tránh `clickable` lồng nhau khi hành động khác nhau

Một mẫu thường gặp:

```kotlin
// Cần cân nhắc: hàng có click, bên trong lại có nút click.
Row(
    modifier = Modifier.clickable { onOpen() }
) {
    Text("Ghi chú")
    IconButton(onClick = onDelete) {
        Icon(
            imageVector = Icons.Default.Delete,
            contentDescription = "Xóa ghi chú"
        )
    }
}
```

Compose có cơ chế xử lý pointer input cho những thành phần tương tác lồng nhau, nhưng về thiết kế, cấu trúc này có thể tạo **semantics phân cấp khó hiểu** hoặc thao tác chạm mép giữa nút và hàng không dễ đoán, nhất là khi một phần tử không có khoảng chạm rõ ràng.

Giải pháp trong ví dụ ở mục 5 là tạo các **vùng tương tác anh em**:

```text
Row
├── Vùng mở chi tiết (clickable, min 48 dp chiều cao)
├── Khoảng cách
├── IconButton Chỉnh sửa (48 × 48 dp)
└── IconButton Xóa (48 × 48 dp)
```

Như vậy mỗi hành động có một vùng riêng, dễ kiểm thử và dễ điều hướng bằng công nghệ hỗ trợ.

Nếu muốn **toàn bộ thẻ** là một vùng click duy nhất, có thể dùng `Card(onClick = ...)` mà không đặt thêm các nút phụ bên trong cùng vùng, hoặc thiết kế nút phụ ở một phần tách rời rõ ràng. Không có quy tắc cứng rằng nested clickables luôn sai, nhưng bạn phải kiểm tra kỹ ranh giới thao tác, thứ tự focus và semantics.

## 7. Khi màn hình quá hẹp: đừng thu nhỏ vùng chạm để cố đủ hàng

Giả sử thẻ ghi chú còn chỗ cho vùng tiêu đề rộng 130 dp nhưng thiết kế yêu cầu thêm các nút **Mở**, **Sửa**, **Ghim**, **Xóa**. Bốn nút 48 dp cần ít nhất 192 dp, chưa tính padding.

Những phương án an toàn hơn việc ép tất cả xuống 24 × 24 dp:

1. Giữ **một hoặc hai hành động chính** trực tiếp trên thẻ, đưa phần còn lại vào menu **Tùy chọn** với vùng chạm đủ lớn.
2. Chuyển các hành động sang **dòng thứ hai** khi không gian hẹp.
3. Đưa hành động phụ sang màn hình chi tiết, nơi có nhiều không gian hơn.
4. Dùng hành động toàn thẻ cho **Mở**, còn nút **Tùy chọn** cho các thao tác hiếm dùng.
5. Khi nội dung hoặc font scale tăng, cho phép bố cục chuyển từ hàng ngang sang các khu vực xếp dọc.

### Ví dụ nút Tùy chọn với menu

```kotlin
@Composable
fun NoteMoreMenu(
    onEdit: () -> Unit,
    onDelete: () -> Unit
) {
    var expanded by remember { mutableStateOf(false) }

    Box {
        IconButton(
            onClick = { expanded = true },
            modifier = Modifier
                .size(48.dp)
                .semantics {
                    contentDescription = "Tùy chọn ghi chú"
                }
        ) {
            Icon(
                imageVector = Icons.Default.MoreVert,
                contentDescription = null
            )
        }

        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false }
        ) {
            DropdownMenuItem(
                text = { Text("Chỉnh sửa ghi chú") },
                onClick = {
                    expanded = false
                    onEdit()
                }
            )

            DropdownMenuItem(
                text = { Text("Xóa ghi chú") },
                onClick = {
                    expanded = false
                    onDelete()
                }
            )
        }
    }
}
```

`DropdownMenuItem` và `IconButton` của Material 3 cung cấp thiết kế và semantics cho điều khiển tương tác phổ biến. Tùy phiên bản Material 3, hãy xác minh kích thước thực tế trong test/thiết bị. `MoreVert` là biểu tượng dọc ba chấm trong bộ Material icons.

**Lợi ích:** trên hàng chính chỉ cần một nút 48 dp để mở menu, thay vì dành chỗ cho nhiều nút chạm nhỏ nằm sát nhau. **Đổi lại:** các hành động phụ cần thêm một lần thao tác, nên phải cân nhắc mức độ thường dùng.

## 8. Hành động hai trạng thái: ghim và bỏ ghim

Ghim ghi chú không chỉ là một nút thực hiện một lệnh; nó còn biểu đạt **trạng thái hiện tại**. Người dùng sử dụng TalkBack cần biết ghi chú đang ghim hay chưa.

`IconToggleButton` là một lựa chọn phù hợp:

```kotlin
@Composable
fun PinNoteAction(
    pinned: Boolean,
    onPinnedChange: (Boolean) -> Unit
) {
    IconToggleButton(
        checked = pinned,
        onCheckedChange = onPinnedChange,
        modifier = Modifier
            .sizeIn(minWidth = 48.dp, minHeight = 48.dp)
    ) {
        Icon(
            imageVector = Icons.Default.PushPin,
            contentDescription = "Ghim ghi chú"
        )
    }
}
```

`IconToggleButton` có semantics trạng thái checked mà công nghệ hỗ trợ có thể sử dụng. Nếu bạn chọn một `IconButton` thông thường rồi tự đổi hình ảnh, hãy bổ sung mô tả/trạng thái có ý nghĩa; người dùng cần biết **điều khiển đang ở trạng thái nào và sẽ làm gì**.

Một cách biểu đạt khác là thay `contentDescription` theo hành động tiếp theo:

```kotlin
val actionLabel =
    if (pinned) "Bỏ ghim ghi chú" else "Ghim ghi chú"
```

Tuy nhiên, không nên ghép tùy tiện `stateDescription` và `contentDescription` khiến TalkBack đọc lặp hoặc mâu thuẫn với trạng thái checked mặc định của `IconToggleButton`. Hãy kiểm tra cây semantics và đọc thật bằng TalkBack để chọn cách diễn đạt nhất quán.

### Trạng thái lưu từ ViewModel

Một màn hình Compose có thể đọc `uiState` qua `collectAsStateWithLifecycle()` và truyền `pinned` xuống `PinNoteAction`. Khi người dùng đổi trạng thái, callback gửi sự kiện lên ViewModel để cập nhật Room. **Vùng chạm được quyết định bởi composable**, còn thành công/thất bại của lưu dữ liệu do ViewModel/repository xử lý.

Nếu cập nhật ghim cần đồng bộ với máy chủ qua WorkManager, người dùng vẫn cần nhận phản hồi rõ: “Đã ghim trên thiết bị” hoặc “Đang chờ đồng bộ” khi thích hợp, thay vì chỉ nhìn một thay đổi màu sắc.

## 9. Nút Lưu có chữ: đừng ép chiều cao cố định quá nhỏ

Một biểu mẫu ghi chú thường có nút:

```kotlin
Button(
    onClick = onSave,
    modifier = Modifier
        .fillMaxWidth()
        .heightIn(min = 48.dp)
) {
    Text("Lưu ghi chú")
}
```

`Button` của Material 3 đã có cách xử lý kích thước, màu sắc và semantics theo thiết kế. `heightIn(min = 48.dp)` trong ví dụ giúp nhấn mạnh **mục tiêu chiều cao tối thiểu**. Chiều cao thực tế có thể tăng nếu nhãn dài, cỡ chữ lớn hoặc thiết kế yêu cầu.

Tránh:

```kotlin
// Không nên: ép vùng nhấn quá thấp chỉ để tiết kiệm chỗ.
Button(
    onClick = onSave,
    modifier = Modifier.height(24.dp)
) {
    Text("Lưu")
}
```

Một nút có nhãn không nhất thiết phải rộng ít nhất 48 dp nếu nội dung đã làm nó rộng hơn nhiều; điều cần kiểm tra là **hai chiều vùng chạm hợp lý**, cùng mức dễ dùng.

### Nút vô hiệu hóa khi đang lưu

```kotlin
Button(
    onClick = onSave,
    enabled = !isSaving && title.isNotBlank(),
    modifier = Modifier
        .fillMaxWidth()
        .heightIn(min = 48.dp)
) {
    Text(if (isSaving) "Đang lưu..." else "Lưu ghi chú")
}
```

Vô hiệu hóa nút khi đang lưu có thể hạn chế thao tác trùng, nhưng **không phải bảo đảm chống ghi trùng ở tầng dữ liệu**. Khi nhiều coroutine hoặc WorkManager retry, repository/Room/API vẫn cần tính nhất quán tương ứng.

Thông báo trạng thái cần rõ và có thể tiếp cận, đặc biệt khi người dùng chỉ nghe qua TalkBack. Màu nhạt của nút disabled không nên là thông tin duy nhất về lý do nút chưa dùng được.

## 10. Vùng chạm cạnh system bars và các vùng cử chỉ

Edge-to-edge cho phép nội dung vẽ đến mép màn hình, nhưng nút thao tác không nên nằm dưới thanh điều hướng hoặc quá sát cạnh ưu tiên cử chỉ hệ thống.

Trong Material 3, `Scaffold` và `innerPadding` giúp vùng nội dung chừa chỗ cho top/bottom bar và insets liên quan:

```kotlin
Scaffold(
    topBar = {
        TopAppBar(
            title = { Text("Ghi chú") }
        )
    }
) { innerPadding ->
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(innerPadding)
            .consumeWindowInsets(innerPadding),
        contentPadding = PaddingValues(8.dp)
    ) {
        items(
            items = notes,
            key = { it.id }
        ) { note ->
            AccessibleNoteRow(
                note = note,
                onOpen = onOpen,
                onEdit = onEdit,
                onDelete = onDelete
            )
        }
    }
}
```

`notes` và các callback trong ví dụ là tham số của màn hình thực tế. `Scaffold` dùng `innerPadding` để xác định vùng nội dung không bị thành phần cố định che, còn `consumeWindowInsets` giúp các phần tử con phối hợp với inset đã chừa.

**Lưu ý:** nội dung được đặt đúng vùng safe drawing không tự bảo đảm toàn bộ cử chỉ chạm sát mép hoạt động hoàn hảo. Khi có chức năng vuốt hàng ghi chú sang trái/phải để xóa, bạn còn cần kiểm tra xung đột với **Back gesture** của Android.

Đừng sửa vùng chạm nhỏ bằng cách đặt nút vào sát mép màn hình để tiết kiệm không gian. Tăng không gian hợp lý và thay đổi cách bố trí hành động thường là giải pháp dễ dùng hơn.

## 11. Không làm vùng chạm chồng nhau

Một tình huống khó phát hiện: hai biểu tượng nhìn thấy có khoảng cách nhỏ, nhưng vùng chạm được mở rộng ngầm vượt ra ngoài khung layout. Người dùng chạm giữa hai icon và hành động nhận được phụ thuộc vào hit-testing hoặc phần tử gần nhất.

Đây là lý do quan trọng để **cấp đủ vùng layout thực** cho mỗi nút.

```text
Dễ nhầm lẫn:
[icon 24]  [icon 24]
   └── hit target có thể mở rộng và giao nhau ──┘

Dễ dự đoán:
┌───────────┐  ┌───────────┐
│  Icon 24  │  │  Icon 24  │
│ Target 48 │  │ Target 48 │
└───────────┘  └───────────┘
```

Một bố cục có thể dùng:

```kotlin
Row(
    horizontalArrangement = Arrangement.spacedBy(8.dp),
    verticalAlignment = Alignment.CenterVertically
) {
    IconButton(
        modifier = Modifier.size(48.dp),
        onClick = onEdit
    ) {
        Icon(
            imageVector = Icons.Default.Edit,
            contentDescription = "Sửa ghi chú"
        )
    }

    IconButton(
        modifier = Modifier.size(48.dp),
        onClick = onDelete
    ) {
        Icon(
            imageVector = Icons.Default.Delete,
            contentDescription = "Xóa ghi chú"
        )
    }
}
```

Những ô 48 dp đã chiếm đủ layout space; `Arrangement.spacedBy(8.dp)` tạo thêm khoảng cách giữa chúng. Không vì thiếu chiều rộng mà chuyển về `Modifier.size(24.dp)` trên hai nút.

### Nhận diện vùng chạm bị che bởi phần tử khác

Nếu một `Box` phủ lên nút và cũng có pointer input, nút có thể xuất hiện bình thường nhưng không nhận click. Đây là lỗi về **thứ tự vẽ, hit-test và phân phối pointer**, không phải chỉ thiếu `size(48.dp)`. Khi người dùng báo “tôi chạm đúng mà không có tác dụng”, hãy kiểm tra cả các lớp phủ như snackbar tự tạo, loading overlay, drawer và vùng trong suốt có nhận sự kiện.

## 12. Semantics: tên hành động quan trọng như kích thước chạm

Touch target đủ lớn mới giải quyết được một nửa bài toán. Với TalkBack hoặc dịch vụ hỗ trợ, ứng dụng cần cung cấp **ý nghĩa của điều khiển**.

| Phần tử | Mô tả không đủ tốt | Mô tả có ích hơn |
| --- | --- | --- |
| Icon hình bút chì | “Bút chì” | “Chỉnh sửa ghi chú” |
| Icon thùng rác | “Thùng rác” | “Xóa ghi chú” |
| Icon ghim | “Ghim” bất kể trạng thái | “Ghim ghi chú” hoặc “Bỏ ghim ghi chú”, hay semantic trạng thái checked nhất quán |
| Icon ba chấm | “Ba chấm” | “Tùy chọn ghi chú” |
| Nút chờ đồng bộ | Chỉ icon xoay, không có nhãn | Trạng thái “Đang đồng bộ” cùng hành động liên quan nếu có |
| Hàng ghi chú | Chỉ “Nhấn” | Có tên ghi chú và khả năng “Mở ghi chú” |

### `contentDescription` và `onClickLabel`

`contentDescription` mô tả ý nghĩa của hình ảnh/nút cho công nghệ hỗ trợ. `onClickLabel` trên `Modifier.clickable` là nhãn hành động, ví dụ:

```kotlin
Text(
    text = "Mua sữa",
    modifier = Modifier
        .heightIn(min = 48.dp)
        .clickable(
            role = Role.Button,
            onClickLabel = "Mở ghi chú",
            onClick = onOpen
        )
        .padding(12.dp)
)
```

Tùy cách Compose kết hợp semantics, TalkBack có thể đọc tên ghi chú kèm hành động mở. Hãy thử đọc thực tế; không cố nhồi nguyên một câu mô tả giống nhau vào cả node cha và con.

### Icon chỉ trang trí

Nếu một icon chỉ dùng minh họa bên cạnh văn bản đã có đủ nội dung, thường đặt `contentDescription = null` để tránh đọc lặp. Nếu icon là **nội dung duy nhất biểu đạt hành động**, phải bảo đảm nút có tên phù hợp.

### `clearAndSetSemantics` cần dùng cẩn thận

`Modifier.clearAndSetSemantics { ... }` có thể thay thế semantics của phần tử và các con. Nó hữu ích trong một số giao diện custom, nhưng cũng có thể làm mất thông tin quan trọng như nội dung, vai trò hoặc trạng thái nếu dùng quá rộng. Với `Button`, `IconButton` và `IconToggleButton` chuẩn, ưu tiên tận dụng semantics sẵn có thay vì xóa toàn bộ rồi dựng lại thủ công.

## 13. Xóa ghi chú: vùng chạm lớn nhưng tránh thao tác nhầm

Tăng kích thước nút xóa giúp người dùng chạm **đúng nút**, nhưng một thao tác phá hủy dữ liệu vẫn cần cách xử lý an toàn.

Ví dụ khi người dùng nhấn Xóa:

```kotlin
IconButton(
    onClick = { showDeleteConfirmation = true },
    modifier = Modifier.size(48.dp)
) {
    Icon(
        imageVector = Icons.Default.Delete,
        contentDescription = "Xóa ghi chú"
    )
}
```

`showDeleteConfirmation` là trạng thái trong composable/ViewModel của màn hình thực, không phải biến tự động được khai báo bởi API trên. Sau khi nút được nhấn, có thể hiện `AlertDialog`:

```kotlin
if (showDeleteConfirmation) {
    AlertDialog(
        onDismissRequest = { showDeleteConfirmation = false },
        title = { Text("Xóa ghi chú?") },
        text = { Text("Bạn có thể mất nội dung ghi chú này.") },
        confirmButton = {
            TextButton(
                onClick = {
                    showDeleteConfirmation = false
                    onDeleteConfirmed()
                }
            ) {
                Text("Xóa")
            }
        },
        dismissButton = {
            TextButton(
                onClick = { showDeleteConfirmation = false }
            ) {
                Text("Hủy")
            }
        }
    )
}
```

Tùy thiết kế, ứng dụng có thể chọn thông báo hoàn tác (**Undo**) thay cho dialog nếu việc xóa có thể đảo ngược đáng tin cậy. Cả hai phương án đều cần bảo đảm **vùng chạm và semantics** của thao tác Xóa/Hủy/Hoàn tác.

Nếu xóa trong Room rồi công việc WorkManager đang đồng bộ, hãy bảo đảm quy tắc đồng bộ không làm khôi phục nhầm ghi chú vừa xóa. Đó là yêu cầu nghiệp vụ độc lập với kích thước nút, nhưng có ảnh hưởng lớn đến trải nghiệm người dùng.

## 14. Kiểm thử thủ công: chạm giữa và gần bốn mép

Một lần chạm thành công tại **giữa icon** chưa đủ để chứng minh vùng chạm dễ dùng. Hãy thử trên thiết bị:

1. Chạm vào trung tâm của nút Sửa.
2. Chạm gần **góc trên trái** nhưng vẫn ở trong vùng mục tiêu.
3. Lặp lại với góc trên phải, dưới trái và dưới phải.
4. Chạm **khoảng trống giữa** Sửa và Xóa; không được kích hoạt nhầm hành động nguy hiểm.
5. Thử khi thiết bị ở chế độ một tay, ngón tay che một phần nội dung.
6. Thử font scale lớn và màn hình 320 dp.
7. Thử bật TalkBack, di chuyển focus qua từng hành động và kích hoạt bằng cử chỉ hỗ trợ.

Đối với các biểu tượng 24 dp đặt trong `IconButton(48.dp)`, thao tác tại khu vực **trong nút nhưng ngoài hình icon** vẫn phải được nhận. Nếu nút chỉ kích hoạt ở đúng nét vẽ của icon, vùng click đã được áp dụng sai chỗ.

### Ma trận thử nghiệm đề xuất

| Màn hình | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| Điện thoại 320 dp | Hàng có Sửa + Xóa | Hai vùng chạm không chồng nhau; tiêu đề vẫn đọc được hoặc có cách mở |
| Điện thoại thông thường | Chạm bốn góc nút Sửa | Mọi điểm nằm trong target đều kích hoạt Sửa |
| Điện thoại thông thường | Chạm giữa nút Sửa và Xóa | Không kích hoạt nhầm Xóa |
| Font scale 200% | Nút chữ Lưu và hàng ghi chú | Nhãn không bị cắt; vùng chạm không bị ép dưới tối thiểu |
| Chế độ ngang | Hàng có menu Tùy chọn | Có thể truy cập đủ hành động mà không thu nhỏ vùng chạm |
| Gesture navigation | Nút ở đáy màn hình | Không nằm dưới thanh điều hướng hoặc sát vùng cử chỉ không cần thiết |
| TalkBack | Duyệt từng hành động | Đọc đúng tên và trạng thái; kích hoạt được |
| Ghi chú đang đồng bộ | Nút được vô hiệu hóa/đổi trạng thái | Có thông báo dễ hiểu, không chỉ thay màu |

Nếu một thiết bị không đáp ứng kiểm thử, ghi rõ phiên bản Android, cách điều hướng, mật độ màn hình, font scale và dữ liệu ghi chú thử nghiệm.

## 15. Kiểm thử Compose UI: kiểm tra vùng layout và sự kiện

Compose UI Test có thể xác nhận node có kích thước phù hợp và thao tác click gọi đúng callback. Ví dụ sau kiểm thử một nút Sửa 48 dp:

```kotlin
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.foundation.layout.size
import androidx.compose.ui.test.fetchSemanticsNode
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.click
import androidx.compose.ui.unit.dp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class EditTouchTargetTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun editButtonHasSpaceAndReceivesClick() {
        var editCalls = 0

        composeRule.setContent {
            IconButton(
                modifier = Modifier
                    .size(48.dp)
                    .testTag("edit-note"),
                onClick = { editCalls++ }
            ) {
                Icon(
                    imageVector = Icons.Default.Edit,
                    contentDescription = "Sửa ghi chú"
                )
            }
        }

        val button = composeRule.onNodeWithTag("edit-note")
        val bounds = button.fetchSemanticsNode().boundsInRoot

        // bounds có đơn vị px; chuyển sang dp theo mật độ test.
        val widthDp = bounds.width / composeRule.density.density
        val heightDp = bounds.height / composeRule.density.density
        assertTrue(widthDp >= 47.5f)
        assertTrue(heightDp >= 47.5f)

        button.performClick()
        assertEquals(1, editCalls)
    }
}
```

Ở đây, ngưỡng `47.5f` là **sai số nhỏ cho phép** khi chuyển đổi giữa pixel và dp trong kiểm thử; mục tiêu thiết kế thực tế vẫn là `48.dp`. Các API test cần các dependency `androidx.compose.ui:ui-test-junit4` và cấu hình Android instrumentation test phù hợp.

**Giới hạn:** `fetchSemanticsNode().boundsInRoot` cho biết kích thước vùng semantics/layout được báo. Nó không tự chứng minh mọi điểm trong hình chữ nhật đều nhận chạm, nhất là khi có phần tử phủ. `performClick()` thực hiện hành động qua semantics, nên cũng **không thay thế** kiểm thử pointer ở các điểm gần mép.

### Kiểm tra chạm thực tại một điểm trong nút

Có thể bổ sung:

```kotlin
button.performTouchInput {
    // Tọa độ theo vùng node, đơn vị px.
    click(androidx.compose.ui.geometry.Offset(2f, 2f))
}
assertEquals(2, editCalls)
```

Điểm `(2, 2)` nằm gần góc trên trái **bên trong vùng node 48 dp**, nhờ đó kiểm tra sự kiện pointer ngoài phần hình icon. Khi kiểm thử cùng hai nút sát nhau, hãy thực hiện thêm chạm gần ranh giới, đo xem **đúng callback** được gọi. Đối với kích thước cực nhỏ hoặc các vùng chồng nhau, nên dùng tọa độ tính từ bounds của node để bảo đảm điểm thử đúng theo ý định.

### Kiểm thử tên semantics

```kotlin
composeRule
    .onNodeWithContentDescription("Sửa ghi chú")
    .assertExists()
```

Kiểm thử này giúp phát hiện việc vô tình xóa tên hành động, nhưng vẫn cần thử TalkBack thật để đánh giá **thứ tự focus, câu đọc và thao tác bằng cử chỉ**.

## 16. Công cụ kiểm tra accessibility

Một số công cụ hỗ trợ điều tra:

| Công cụ | Giúp kiểm tra | Giới hạn |
| --- | --- | --- |
| **Accessibility Scanner** trên thiết bị Android | Gợi ý các vấn đề như vùng chạm nhỏ, nhãn thiếu và độ tương phản | Có thể có cảnh báo sai hoặc bỏ sót vấn đề; cần tự xác minh |
| **TalkBack** | Nghe tên hành động, trạng thái, thứ tự và khả năng kích hoạt | Không đo tự động mọi tọa độ chạm bằng ngón tay |
| **Compose UI Test** | Kiểm tra semantics, kích thước node, click và pointer input | Không thay thế toàn bộ kiểm thử trên phần cứng/IME |
| **Layout Inspector** | Quan sát cây composable, vùng bố cục và modifier liên quan | Không khẳng định chất lượng trải nghiệm chỉ từ hình ảnh |
| **Preview** ở màn hình hẹp/font lớn | Phát hiện bố cục ép nút, tràn chữ | Không mô phỏng đầy đủ thao tác chạm và công nghệ hỗ trợ |

Một quy trình hợp lý là: **kiểm tra bố cục → chạy tự động → quét accessibility → thử TalkBack → thử chạm bằng ngón tay thật**. Mỗi công cụ cung cấp một góc nhìn khác nhau.

## 17. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Chỉ chạm đúng vào nét icon mới hoạt động | `clickable` đặt trực tiếp trên icon 24 dp | Đưa click lên `IconButton` hoặc container đủ 48 dp |
| Nút Sửa và Xóa bị nhấn nhầm | Vùng chạm quá sát/chồng nhau hoặc dùng hit-test mở rộng ngầm | Cấp chỗ layout 48 dp cho từng nút và chừa khoảng cách |
| Tiêu đề chiếm hết chỗ làm nút co nhỏ | `Row` không chia kích thước hợp lý | Dùng `weight(1f)` cho vùng văn bản, để nút giữ kích thước |
| Giao diện quá chật trên màn hình hẹp | Quá nhiều icon hành động cùng hàng | Dùng menu Tùy chọn hoặc chuyển hành động sang hàng thứ hai |
| Nút Lưu quá thấp ở font scale lớn | `height(24.dp)` hoặc chiều cao cố định | Dùng `heightIn(min = 48.dp)` và cho phép nở |
| TalkBack đọc “Bút chì”, “Thùng rác” | Mô tả hình ảnh thay vì hành động | Sửa `contentDescription`/`onClickLabel` |
| TalkBack đọc trùng mô tả | Cả nút cha và icon con có nội dung giống nhau | Chọn một chiến lược semantics; thử trên thiết bị |
| Nút Ghim không cho biết đã ghim | Chỉ đổi màu icon, không có trạng thái | Dùng `IconToggleButton` hoặc semantics mô tả trạng thái |
| Nút có kích thước đúng nhưng không nhận click | Overlay hoặc phần tử khác che pointer | Kiểm tra thứ tự lớp và pointer input |
| Nút ở cạnh đáy khó chạm | Edge-to-edge/insets không đúng hoặc nằm sát vùng gesture | Dùng `Scaffold.innerPadding`/safe area phù hợp |
| Xóa nhầm khó khôi phục | Thiếu xác nhận/Undo | Thiết kế hành động phá hủy có cơ chế giảm sai sót |
| Test `performClick()` pass nhưng ngón tay chạm mép thất bại | Test semantics chưa kiểm tra pointer thật | Thêm `performTouchInput` ở nhiều điểm và thử thiết bị |

## 18. Bài thực hành

### Bài 1 — Sửa nút chạm quá nhỏ

Cho đoạn mã:

```kotlin
Icon(
    imageVector = Icons.Default.Delete,
    contentDescription = "Xóa",
    modifier = Modifier
        .size(24.dp)
        .clickable { onDelete() }
)
```

Hãy viết lại bằng Material 3 để icon giữ kích thước 24 dp nhưng vùng chạm mục tiêu đạt 48 × 48 dp. Giải thích vì sao không cần phóng to nét icon lên 48 dp.

### Bài 2 — Cân đối hàng ghi chú hẹp

Một thẻ rộng 320 dp (chưa trừ padding) đang chứa tiêu đề dài và ba nút Sửa, Ghim, Xóa. Nếu ba nút đều cần ít nhất 48 dp và cách nhau 8 dp, hãy tính chiều rộng tối thiểu cho **riêng nhóm ba nút** (không tính padding ngoài) rồi đề xuất cách bố trí tốt hơn nếu vùng tiêu đề còn quá hẹp.

### Bài 3 — Kiểm tra semantics

Giao diện có một nút biểu tượng “ghim”, nhưng TalkBack chỉ đọc “Đinh ghim” và không nói ghi chú đang ghim hay chưa. Hãy đề xuất một API Compose phù hợp và những thông tin TalkBack cần đọc được.

### Bài 4 — Phân biệt hai loại test

Một test `onNodeWithContentDescription("Sửa ghi chú").performClick()` chạy thành công. Người dùng thật lại báo bấm gần góc nút không tác dụng.

Vì sao hai sự kiện này có thể cùng đúng? Hãy đề xuất cách kiểm tra node bounds và pointer ở mép vùng chạm.

### Bài 5 — Thiết kế hành động Xóa an toàn

Một ứng dụng ghi chú có nút Xóa lớn 48 dp và không có xác nhận hoặc Undo. Người dùng thường xóa nhầm khi cầm máy một tay. Hãy nêu hai thay đổi độc lập: một thay đổi về **bố cục/vùng chạm**, một thay đổi về **luồng nghiệp vụ**.

### Tự đối chiếu

- **Bài 1:** Dùng `IconButton(modifier = Modifier.size(48.dp), onClick = onDelete) { Icon(..., modifier = Modifier.size(24.dp), contentDescription = "Xóa ghi chú") }`. Icon có thể nhỏ hơn vùng tương tác; tăng icon đến 48 dp không phải giải pháp.
- **Bài 2:** Ba nút rộng `3 × 48 = 144 dp`, hai khoảng cách `2 × 8 = 16 dp`; tổng **160 dp**. Nếu tiêu đề thiếu chỗ, nên giữ một nút “Tùy chọn” 48 dp và đưa các hành động khác vào menu, hoặc chuyển nhóm nút sang hàng riêng.
- **Bài 3:** Dùng `IconToggleButton(checked = pinned, onCheckedChange = ...)` để có semantics của trạng thái checked, cùng nhãn hành động/ngữ cảnh thích hợp; kiểm tra lại trên TalkBack thay vì chỉ đổi màu icon.
- **Bài 4:** `performClick()` dùng hành động semantics, không kiểm tra toàn bộ diện tích chạm bằng pointer. Đo node bounds theo dp, dùng `performTouchInput` tại nhiều góc trong vùng node và thử ngón tay thật; kiểm tra overlay/overlap.
- **Bài 5:** Bố trí đủ chỗ và khoảng cách giữa Xóa và các nút khác để giảm chạm nhầm; đồng thời bổ sung xác nhận hoặc Undo đáng tin cậy trước/sau thao tác xóa Room.

## 19. Ghi nhớ

**Một nút biểu tượng 24 dp vẫn nên có vùng chạm khoảng 48 × 48 dp.** Trong Jetpack Compose, hãy ưu tiên `IconButton` và các thành phần Material 3, dành đủ **không gian layout thật**, phân chia hàng bằng `weight` và cân nhắc menu khi quá nhiều hành động. Tránh dựa vào cơ chế mở rộng hit-test ngầm, không chồng vùng tương tác và không đặt nút quan trọng vào vùng cử chỉ hệ thống.

Khả năng tiếp cận còn phụ thuộc **tên hành động, trạng thái, thứ tự focus, phản hồi khi lưu và cách tránh xóa nhầm**. Khi ứng dụng ghi chú dùng **ViewModel, Room và WorkManager**, các trạng thái nghiệp vụ có thể thay đổi nhưng mọi hành động phải tiếp tục dễ chạm và dễ hiểu. Hãy kiểm tra trên thiết bị thật, với TalkBack và nhiều điểm chạm ở mép, thay vì chỉ xác nhận rằng icon hiển thị đẹp trong Preview.
