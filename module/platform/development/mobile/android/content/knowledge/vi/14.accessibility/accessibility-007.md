# Kiểm tra tương phản và ý nghĩa của biểu tượng trong ứng dụng Android

Khi phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**, một biểu tượng màu xanh lá có thể được dùng để báo “Đã đồng bộ”, còn biểu tượng vàng để báo “Đang chờ đồng bộ”. Nhưng nếu người dùng **không phân biệt được màu**, bật **dark theme**, dùng màn hình có chất lượng hiển thị khác hoặc nghe giao diện bằng **TalkBack**, hai biểu tượng đó có thể không truyền tải được thông tin mong muốn.

Đây là vấn đề **khả năng tiếp cận (accessibility)**, không chỉ là chuyện chọn một bảng màu đẹp. Trong chương **Khả năng tiếp cận** của lộ trình **Android Application Development**, bài học này hướng dẫn cách kiểm tra **độ tương phản**, cách đặt **ý nghĩa và nhãn cho biểu tượng**, sử dụng **Material 3 color roles** và **Compose semantics**, rồi kiểm thử trên thiết bị.

Ví dụ xuyên suốt là ứng dụng ghi chú dùng **ViewModel, Flow, Room** và đồng bộ offline-first bằng **WorkManager**. Người học sẽ phân biệt rõ dữ liệu nghiệp vụ như “đã lưu cục bộ”, “chờ đồng bộ”, “đồng bộ thất bại” với các cách trình bày bằng màu, icon, văn bản và lời đọc trợ năng.

> **Nguyên tắc cốt lõi:** Thông tin quan trọng phải có thể **nhìn thấy, hiểu được và được công nghệ hỗ trợ đọc đúng**. Một icon đủ tương phản nhưng không có tên hành động vẫn có thể không tiếp cận được; một icon có `contentDescription` đúng nhưng quá mờ vẫn gây khó khăn cho người dùng nhìn màn hình.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **độ tương phản văn bản** với **độ tương phản của thành phần phi văn bản** như icon, viền ô nhập và dấu báo trạng thái.
2. Áp dụng các ngưỡng tham chiếu WCAG 2.2 cấp AA: **4,5:1** cho văn bản thông thường; **3:1** cho văn bản lớn và phần đồ họa/UI quan trọng trong các trường hợp được tiêu chí áp dụng.
3. Dùng các vai trò màu Material 3 như `surface`/`onSurface`, `primary`/`onPrimary` và `error`/`onError` đúng cặp.
4. Thiết kế icon chỉ trang trí, icon mang thông tin và icon tương tác với `contentDescription`, `semantics` phù hợp.
5. Không mã hóa trạng thái nghiệp vụ chỉ bằng màu hoặc hình dạng khó đoán.
6. Kiểm tra light/dark theme, dynamic color, text scaling, trạng thái disabled, focus và các biến thể offline/sync.
7. Tạo Compose UI test, thực hiện kiểm tra thủ công với TalkBack và đánh giá độ tương phản trên giao diện được render thực tế.

## 2. Vì sao chỉ “nhìn thấy biểu tượng” chưa đủ?

Ví dụ một danh sách ghi chú hiển thị:

| Ghi chú | Hiển thị ban đầu | Vấn đề có thể xảy ra |
| --- | --- | --- |
| A | Chấm tròn xanh | Màu xanh có nghĩa “đã đồng bộ” hay “được ghim”? |
| B | Chấm tròn vàng | Không đủ tương phản khi nền sáng hoặc khó phân biệt với màu khác. |
| C | Icon đám mây có dấu X | Người nghe TalkBack chỉ nghe “Nút” nếu icon không có nhãn. |
| D | Icon dấu kiểm xám nhạt | Trông như disabled, dù trạng thái thực tế là “đã lưu”. |

Những câu hỏi phải trả lời khi đánh giá một biểu tượng:

- **Có nhìn thấy đủ rõ không?** Kiểm tra tương phản với nền thực tế.
- **Người dùng có hiểu ý nghĩa không?** Hình dạng, vị trí, văn bản bên cạnh và tính nhất quán.
- **Nếu không thấy màu hoặc icon thì còn hiểu được không?** Dùng nhãn chữ hoặc mô tả trạng thái tương đương.
- **Nếu icon là nút, hành động được gọi tên rõ không?** TalkBack cần “Đồng bộ ngay” thay vì “Biểu tượng làm mới”.
- **Icon có phải thông tin duy nhất không?** Nếu văn bản cạnh nó đã nói đủ, icon có thể chỉ trang trí và không cần đọc thêm.

Một biểu tượng chỉ được xem là có ý nghĩa khi **người dùng hiểu đúng điều kiện hoặc hành động** mà nó đại diện; icon đẹp, quen thuộc hoặc có `contentDescription` không tự động đủ.

## 3. Độ tương phản là gì?

Độ tương phản (contrast ratio) trong WCAG so sánh **độ sáng tương đối** của hai màu. Một màu chữ có thể dễ đọc trên nền trắng nhưng khó thấy khi đặt trên ảnh, gradient hoặc một vùng nền đổi theo chủ đề.

Công thức tổng quát:

\[
\text{Contrast ratio} =
\frac{L_{\text{sáng}} + 0.05}
     {L_{\text{tối}} + 0.05}
\]

Trong đó `L` là **relative luminance** sau khi chuyển các thành phần sRGB sang thang tuyến tính; `L_{\text{sáng}}` là giá trị lớn hơn.

Tỷ lệ có giá trị từ **1:1** (hai màu có độ sáng tương đối bằng nhau) tới **21:1** (đen tuyệt đối trên trắng tuyệt đối). Tỷ lệ cao hơn thường cải thiện khả năng phân biệt hình hoặc chữ trong những trường hợp mà tiêu chí độ tương phản áp dụng.

### 3.1. Ngưỡng kiểm tra tham chiếu WCAG 2.2 AA

| Đối tượng | Ngưỡng thường áp dụng | Ý nghĩa thực hành |
| --- | --- | --- |
| Văn bản thông thường | **Ít nhất 4,5:1** | Nhãn ô nhập, nội dung ghi chú, thông báo đồng bộ. |
| Văn bản lớn | **Ít nhất 3:1** | Văn bản đủ lớn theo định nghĩa WCAG, không phải chỉ nhìn thấy “có vẻ lớn”. |
| Thành phần phi văn bản thiết yếu | **Ít nhất 3:1** so với màu tiếp giáp cần phân biệt | Ranh giới điều khiển, dấu kiểm, icon truyền tải trạng thái quan trọng. |
| Icon thuần trang trí | Không cần áp ngưỡng non-text nếu không mang thông tin hoặc không cần để hiểu UI | Ví dụ hoa văn không mang ý nghĩa nghiệp vụ. |
| Văn bản trên button | Áp ngưỡng tương phản văn bản tùy cỡ chữ và trường hợp được áp dụng | Không nhầm ngưỡng icon 3:1 với ngưỡng chữ 4,5:1. |

**Chi tiết quan trọng:**

1. WCAG có ngoại lệ và phạm vi cụ thể, như thành phần **inactive/disabled** hoặc yếu tố **thuần trang trí**. Đừng biến bảng tóm tắt thành luật tuyệt đối cho mọi pixel.
2. Theo định nghĩa WCAG, văn bản lớn tương đương khoảng **18 pt** hoặc **14 pt đậm** trở lên (xấp xỉ 24 CSS px hoặc 18,7 CSS px đậm). Không quy đổi máy móc ngưỡng này thành một con số `sp` cố định cho mọi thiết bị Android.
3. Với **non-text contrast**, ngưỡng 3:1 áp dụng cho **thông tin thị giác cần thiết để nhận diện thành phần UI/trạng thái** hoặc những phần của hình ảnh đồ họa thiết yếu. Không có nghĩa mọi icon trang trí phải đạt 3:1.
4. Kiểm tra cả **màu chữ so với nền**, **viền so với nền tiếp giáp** và **icon so với nền** khi những phần đó cần thiết cho người dùng.
5. Nếu dùng độ trong suốt, gradient, ảnh nền hoặc lớp phủ, cần kiểm tra **màu cuối sau khi render và hòa trộn**, không chỉ màu token ban đầu.

### 3.2. Ví dụ tương phản dễ kiểm chứng

| Cặp màu (foreground trên background) | Tỷ lệ gần đúng | Nhận xét |
| --- | --- | --- |
| `#000000` trên `#FFFFFF` | **21:1** | Vượt xa mức tối thiểu của văn bản. |
| `#666666` trên `#FFFFFF` | **5,74:1** | Đạt 4,5:1 cho văn bản thông thường. |
| `#999999` trên `#FFFFFF` | **2,85:1** | Không đạt 4,5:1; cũng thấp hơn 3:1. |
| `#FFFFFF` trên `#FFFFFF` | **1:1** | Không thể phân biệt bằng độ sáng. |

Các giá trị trên là ví dụ cho màu đặc, nền đặc. Một chữ `#666666` phủ `alpha = 0.5` lên nền trắng **không giữ nguyên** tỷ lệ 5,74:1; cần tính lại sau khi hòa trộn alpha.

**Đừng chỉ chọn màu theo mắt.** Thử cặp màu bằng công cụ tính tương phản, rồi kiểm tra trên màn hình có kích thước, trạng thái và theme thực tế.

### 3.3. Độ tương phản và màu sắc là hai yêu cầu khác nhau

Ngay cả một icon đạt tỷ lệ tương phản cao cũng có thể không truyền đạt ý nghĩa nếu nó chỉ khác icon khác ở màu. Ví dụ hai chấm tròn xanh và đỏ đều đậm trên nền trắng; người dùng khó phân biệt màu vẫn không biết chấm nào là “Đã gửi”.

Do đó, ngoài độ tương phản, cần tuân thủ nguyên tắc **không sử dụng màu sắc làm phương tiện duy nhất để truyền đạt thông tin**. Trong ứng dụng ghi chú, hãy kết hợp:

- **Hình dạng/icon phù hợp**;
- **Văn bản rõ nghĩa** như “Đã đồng bộ”, “Chờ đồng bộ”, “Đồng bộ thất bại”;
- **Mô tả trợ năng** cho thành phần cần đọc;
- **Trạng thái và hành động** có quan hệ nhất quán.

## 4. Hiểu vai trò màu trong Material 3

Material 3 cung cấp `ColorScheme` với các **vai trò màu** dựa trên mục đích sử dụng, không phải chỉ là tập màu xanh/đỏ cố định.

Những cặp thường gặp:

| Vùng hiển thị | Màu nền | Màu nội dung đề xuất |
| --- | --- | --- |
| Nền màn hình | `background` | `onBackground` |
| Surface/Card | `surface` | `onSurface` |
| Chữ/biểu tượng thứ cấp trên surface | `surface` | `onSurfaceVariant`, sau khi kiểm tra độ tương phản theo vai trò |
| Nút hoặc vùng chính | `primary` | `onPrimary` |
| Vùng secondary | `secondary` | `onSecondary` |
| Vùng container chính | `primaryContainer` | `onPrimaryContainer` |
| Trạng thái lỗi trên nền màu error | `error` | `onError` |
| Error container | `errorContainer` | `onErrorContainer` |

Sử dụng cặp màu đúng vai trò giúp giao diện nhất quán và dễ thích ứng với theme:

```kotlin
@Composable
fun SaveButton(
    onSave: () -> Unit,
    enabled: Boolean
) {
    Button(
        onClick = onSave,
        enabled = enabled,
        colors = ButtonDefaults.buttonColors(
            containerColor = MaterialTheme.colorScheme.primary,
            contentColor = MaterialTheme.colorScheme.onPrimary
        )
    ) {
        Text("Lưu ghi chú")
    }
}
```

Ví dụ cần các import Compose Material 3 tương ứng. Material 3 `Button` đã có các màu mặc định theo theme; chỉ tùy chỉnh nếu thật sự cần. Việc đặt đúng cặp `primary`/`onPrimary` hữu ích, nhưng **không miễn trừ trách nhiệm đo độ tương phản** khi theme do ứng dụng hoặc người dùng tùy biến.

### 4.1. Tại sao không nên hardcode một màu cho cả light/dark theme?

Mã sau dễ có vấn đề:

```kotlin
// Phản ví dụ: luôn vẽ icon vàng nhạt, không xét theme.
Icon(
    imageVector = Icons.Default.Warning,
    contentDescription = "Chờ đồng bộ",
    tint = Color(0xFFFFE082)
)
```

Nếu nền hiện tại gần màu vàng nhạt, icon có thể rất khó thấy. Màu có thể nhìn được ở dark theme nhưng thất bại ở light theme.

Đối với icon mang ý nghĩa thiết yếu, hãy chọn màu theo vai trò có độ tương phản phù hợp với **nền thực tế**, đồng thời cung cấp nhãn văn bản hoặc cách biểu đạt bổ sung. Không dùng màu warning làm nguồn sự thật của trạng thái đồng bộ.

### 4.2. Dynamic color và dark theme

Trên các phiên bản Android hỗ trợ **dynamic color**, màu Material 3 có thể được tạo từ hệ màu của thiết bị, không nhất thiết giống bảng màu mặc định của ứng dụng.

Vì vậy phải thử:

1. Light theme với bộ màu ứng dụng.
2. Dark theme.
3. Dynamic color bật/tắt, khi môi trường hỗ trợ.
4. Màu người dùng tùy chỉnh nếu sản phẩm cung cấp.
5. Text scaling lớn và độ sáng màn hình khác nhau.

**Không giả định** rằng chỉ vì dùng `MaterialTheme.colorScheme` thì mọi cặp màu tùy chỉnh đều tự động đạt tiêu chí WCAG. Kiểm tra cả màu nền thực tế, alpha, overlay và trạng thái tương tác.

## 5. Phân loại biểu tượng trước khi đặt contentDescription

Mỗi icon trong Compose nên được phân loại theo **vai trò**, vì không phải icon nào cũng nên được TalkBack đọc như một nút.

| Loại icon | Ví dụ | Cách đặt semantics |
| --- | --- | --- |
| **Trang trí** | Dấu hình học nằm cạnh chữ “Đã đồng bộ” đã đủ nghĩa | `contentDescription = null` để tránh đọc lặp. |
| **Truyền đạt thông tin** | Dấu cảnh báo độc lập cho “Đồng bộ thất bại” | Cần mô tả trạng thái rõ hoặc gắn với text/semantics tương đương. |
| **Tương tác (icon button)** | Nút làm mới, tìm kiếm, xóa | Cần tên **hành động** như “Đồng bộ ngay”, “Xóa ghi chú”. |
| **Icon phụ thuộc ngữ cảnh** | Dấu ba chấm trên từng dòng ghi chú | Tên nên có đối tượng: “Tùy chọn cho ghi chú …”. |
| **Icon phản ánh trạng thái của control** | Icon tắt/bật, mở rộng/thu gọn | Cần name + state/role thích hợp; không chỉ mô tả hình vẽ. |

**Quan trọng:** `contentDescription` mô tả **ý nghĩa đối với người dùng**, không đơn thuần gọi tên hình dạng. Nếu nút sử dụng hình đám mây để bắt đầu đồng bộ, “Đám mây” không rõ bằng “Đồng bộ ngay”.

### 5.1. Icon trang trí: dùng contentDescription = null

Nếu chữ đứng cạnh icon đã cho biết đầy đủ thông tin, đọc lại icon sẽ khiến trải nghiệm TalkBack rườm rà.

```kotlin
@Composable
fun SyncStatusLabel(
    isPending: Boolean,
    modifier: Modifier = Modifier
) {
    val label = if (isPending) {
        "Chờ đồng bộ"
    } else {
        "Đã đồng bộ"
    }

    val icon = if (isPending) {
        Icons.Default.Warning
    } else {
        Icons.Default.CheckCircle
    }

    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant
        )

        Spacer(Modifier.width(8.dp))

        Text(
            text = label,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
```

Mã cần import `Row`, `Spacer`, `width`, `Alignment`, `Icon`, `Text`, `MaterialTheme` và các Material Icons được sử dụng. Một số icon có thể cần `material-icons-extended` tùy artifact. Trong production, đưa chuỗi tiếng Việt vào `strings.xml` để hỗ trợ đa ngôn ngữ.

**Tại sao icon không có mô tả ở đây?** Vì `Text(label)` đã nói rõ “Chờ đồng bộ” hoặc “Đã đồng bộ”. Khi đọc, TalkBack vẫn có nội dung có nghĩa mà không bị lặp “Cảnh báo, Chờ đồng bộ”. Icon bổ trợ cho người nhìn, nhưng không phải kênh thông tin duy nhất.

Cặp ví dụ này giữ tint từ `onSurfaceVariant`. Nếu icon có vai trò thiết yếu và không có nhãn cạnh bên, cần kiểm tra màu đó có độ tương phản phù hợp với nền thực tế; không coi màu token là bằng chứng đủ.

### 5.2. Icon-only button: mô tả hành động, không mô tả hình

```kotlin
@Composable
fun SyncNowButton(
    isSyncing: Boolean,
    onSync: () -> Unit,
    modifier: Modifier = Modifier
) {
    IconButton(
        onClick = onSync,
        enabled = !isSyncing,
        modifier = modifier
    ) {
        Icon(
            imageVector = Icons.Default.Refresh,
            contentDescription = if (isSyncing) {
                "Đang đồng bộ"
            } else {
                "Đồng bộ ngay"
            }
        )
    }
}
```

Với `IconButton`, Compose cung cấp ngữ nghĩa tương tác của nút; mô tả trên `Icon` có thể được gộp vào phần tử cha để TalkBack đọc tên. Không thêm một mô tả trùng lặp lên cả parent và icon mà chưa kiểm tra semantics thực tế.

Về nghiệp vụ:

- Khi `isSyncing = false`, người dùng có thể kích hoạt `onSync`.
- Khi `isSyncing = true`, nút disabled và nội dung mô tả chuyển thành “Đang đồng bộ”.
- Nếu trạng thái này cần được báo chủ động khi thay đổi, phải đánh giá thêm việc thông báo trạng thái, không chỉ thay mô tả của một nút không còn focus.

Một phương án rõ ràng hơn cho các trạng thái dài là dùng **văn bản trạng thái riêng** trong màn hình, thay vì đặt mọi thông tin vào tên của icon button.

### 5.3. Nút xóa phải có tên theo đối tượng

```kotlin
@Composable
fun DeleteNoteButton(
    noteTitle: String,
    onDelete: () -> Unit
) {
    IconButton(onClick = onDelete) {
        Icon(
            imageVector = Icons.Default.Delete,
            contentDescription = "Xóa ghi chú " + noteTitle
        )
    }
}
```

Nếu có nhiều icon xóa ở nhiều dòng, “Xóa” đơn độc khiến người dùng TalkBack không biết sẽ xóa bản ghi nào. Tên “Xóa ghi chú Báo cáo tuần” rõ hơn.

Tuy vậy, nội dung nhãn quá dài có thể làm thao tác duyệt khó khăn. Có thể kết hợp tên ngắn với context được đọc theo nhóm một cách hợp lý; cần nghe thử bằng TalkBack trên danh sách thật để quyết định.

**Thao tác phá hủy** cần cơ chế xác nhận hoặc Undo phù hợp. `contentDescription` đúng không thay thế được an toàn dữ liệu.

## 6. Semantics trong Compose: ý nghĩa dành cho công nghệ hỗ trợ

Compose tạo **semantics tree** để công nghệ hỗ trợ và hệ thống kiểm thử hiểu các phần tử UI. Semantics không phải bản sao một-một của cây Composable: các phần tử có thể được gộp, ẩn hoặc thay đổi cách biểu diễn.

Những thuộc tính thường gặp:

| Thuộc tính / API | Vai trò |
| --- | --- |
| `contentDescription` | Tên/mô tả của nội dung phi văn bản cần đọc. |
| `stateDescription` | Mô tả trạng thái hiện tại nếu trạng thái không đủ rõ qua API mặc định. |
| `role` | Vai trò của thành phần, ví dụ Button hoặc Switch, khi cần khai báo. |
| `semantics { ... }` | Bổ sung ngữ nghĩa cho node Compose. |
| `semantics(mergeDescendants = true)` | Gom ngữ nghĩa các phần tử con thành một đơn vị khi hợp lý. |
| `clearAndSetSemantics { ... }` | Thay thế semantics con; chỉ dùng có chủ đích vì có thể làm mất thông tin quan trọng. |
| `testTag` | Gắn nhãn phục vụ UI test; không phải nhãn cho TalkBack. |

### 6.1. Trạng thái của một control: không dùng contentDescription thay cho state nếu có API chuẩn

Ví dụ `Switch` có trạng thái `checked`; Compose/Material thường cung cấp semantics về trạng thái và role từ chính control.

```kotlin
@Composable
fun AutoSyncSetting(
    enabled: Boolean,
    onEnabledChange: (Boolean) -> Unit
) {
    Row(
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text("Tự động đồng bộ")

        Switch(
            checked = enabled,
            onCheckedChange = onEnabledChange
        )
    }
}
```

Trong ứng dụng thực tế, cần gắn label với Switch bằng cách tổ chức semantics/nhóm phù hợp; **không giả định** TalkBack sẽ tự liên kết Text bên cạnh thành tên của Switch trong mọi cây semantics. Một cách là đặt tên ở node tương tác và để icon con trang trí:

```kotlin
@Composable
fun LabeledAutoSyncSwitch(
    enabled: Boolean,
    onEnabledChange: (Boolean) -> Unit
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.toggleable(
            value = enabled,
            role = Role.Switch,
            onValueChange = onEnabledChange
        )
    ) {
        Text(
            text = "Tự động đồng bộ",
            modifier = Modifier.weight(1f)
        )

        Switch(
            checked = enabled,
            onCheckedChange = null
        )
    }
}
```

Đoạn này yêu cầu import `toggleable` và `Role` cùng các API Compose tương ứng. Khi `Switch` có `onCheckedChange = null`, state/tương tác được chuyển ra row; đảm bảo row có padding/vùng chạm đủ lớn. Khi kiểm thử bằng TalkBack, kỳ vọng tên là “Tự động đồng bộ” và trạng thái bật/tắt được thông báo, **không tạo hai điểm tương tác độc lập**.

### 6.2. Gộp nhóm chỉ khi hợp lý

Một `Card` chứa tiêu đề, ngày cập nhật, icon trạng thái và nút “Xóa” không nên bị gộp vô điều kiện thành một node duy nhất khiến nút xóa không còn độc lập. Ngược lại, một cặp icon trạng thái và chữ có thể được trình bày cùng một nhóm nếu điều đó giúp nghe nhanh hơn.

```kotlin
Row(
    modifier = Modifier.semantics(mergeDescendants = true) {},
    verticalAlignment = Alignment.CenterVertically
) {
    Icon(
        imageVector = Icons.Default.Warning,
        contentDescription = null
    )
    Text("Chờ đồng bộ")
}
```

Thao tác gộp semantics ở đây chỉ nhằm trình bày trạng thái như một đơn vị; trong ví dụ đơn giản, có thể không cần gọi `semantics` vì Text đã đủ nghĩa. Tránh áp `clearAndSetSemantics { }` lên cả card nếu card có các nút độc lập mà công nghệ hỗ trợ vẫn cần đọc.

### 6.3. Dùng stateDescription khi giá trị trạng thái cần nói rõ

Với một widget tùy chỉnh, thay đổi icon/màu không tự khiến TalkBack hiểu trạng thái. Bạn có thể thêm:

```kotlin
Modifier.semantics {
    stateDescription = if (isSynced) {
        "Đã đồng bộ"
    } else {
        "Chưa đồng bộ"
    }
}
```

Tuy nhiên, hãy kiểm tra xem component đã có semantics trạng thái chuẩn chưa. Đặt thêm `stateDescription` trùng với `Text` hoặc trạng thái built-in có thể khiến TalkBack đọc dài, lặp hoặc khó hiểu.

**Nguyên tắc:** Ưu tiên semantics mặc định từ Material component; tùy chỉnh khi nó chưa diễn đạt đúng ý nghĩa.

## 7. Không truyền đạt thông tin chỉ bằng màu

Trong một ứng dụng có WorkManager, trạng thái đồng bộ có thể gồm:

| Trạng thái nghiệp vụ | Nếu chỉ dùng màu | Cách trình bày tốt hơn |
| --- | --- | --- |
| Đã lưu cục bộ, chưa đồng bộ | Chấm vàng | Icon phù hợp + “Chờ đồng bộ”. |
| Đang đồng bộ | Chấm xanh lam nhấp nháy | Chữ “Đang đồng bộ” + tiến trình nếu cần. |
| Đồng bộ thành công | Chấm xanh lá | Dấu kiểm + “Đã đồng bộ”. |
| Đồng bộ thất bại | Chấm đỏ | Icon cảnh báo + “Đồng bộ thất bại” + thao tác thử lại. |
| Dữ liệu chưa được lưu | Viền đỏ | Trường nhập có thông báo lỗi cụ thể. |

Hãy tránh các thiết kế như:

```kotlin
// Không nên: chỉ đổi màu, không có chữ hoặc semantics.
Box(
    modifier = Modifier
        .size(10.dp)
        .background(
            if (isSynced) Color.Green else Color.Red,
            shape = CircleShape
        )
)
```

Nếu sử dụng một chấm màu làm tín hiệu bổ trợ, nó vẫn phải đủ tương phản **nếu là phần đồ họa thiết yếu**; nhưng quan trọng hơn, một phần tử khác cần cho biết ý nghĩa chính xác.

### 7.1. Trường nhập liệu có lỗi

Một `OutlinedTextField` báo lỗi không nên chỉ chuyển viền sang đỏ:

```kotlin
@Composable
fun NoteTitleField(
    value: String,
    error: String?,
    onValueChange: (String) -> Unit
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Tiêu đề") },
        isError = error != null,
        supportingText = {
            if (error != null) {
                Text(error)
            }
        },
        modifier = Modifier.fillMaxWidth()
    )
}
```

`isError` giúp Material 3 thay đổi hiển thị trạng thái lỗi, còn `supportingText` nói rõ vấn đề, ví dụ “Tiêu đề không được để trống”. Hệ thống trợ năng cần đọc được nội dung lỗi theo thứ tự hợp lý; nếu bạn cần thông báo động ngay khi lỗi thay đổi, hãy cân nhắc các API semantics/thông báo phù hợp thay vì chỉ đổi màu.

**Độ tương phản của viền** và **độ tương phản của supporting text** là hai điều cần đánh giá riêng. Chỉ tăng độ đậm của viền đỏ không tự khiến thông báo chữ đạt chuẩn.

### 7.2. Biểu đồ và dữ liệu trực quan

Nếu ứng dụng có biểu đồ thống kê ghi chú đã xử lý, các cột màu khác nhau không nên là đường duy nhất để phân biệt trạng thái. Có thể thêm:

- Nhãn văn bản trực tiếp trên biểu đồ;
- Chú giải với cả tên và ký hiệu/hình dạng;
- Bảng dữ liệu thay thế;
- Nội dung semantics mô tả điểm dữ liệu quan trọng.

Khi biểu đồ là thông tin nghiệp vụ, độ tương phản non-text và phương án không phụ thuộc màu đều quan trọng.

## 8. Kiểm tra độ tương phản ở màu **được render**, không chỉ trong mã nguồn

Cùng một token màu có thể xuất hiện khác đi vì alpha, overlay, border, elevation hoặc nền chứa ảnh.

Quy trình đánh giá:

1. Chọn **phần tử cần thiết**: nhãn ô nhập, văn bản trạng thái, icon-only button, viền control, trạng thái focus.
2. Xác định **màu foreground thực tế** sau khi áp tint/opacity/overlay.
3. Xác định **màu background thực tế** ngay phía sau hoặc màu tiếp giáp cần phân biệt.
4. Tính tỷ lệ tương phản bằng công cụ thích hợp.
5. So sánh với ngưỡng của **loại nội dung đó** (chữ thường, chữ lớn hoặc non-text thiết yếu).
6. Lặp lại ở light/dark theme, dynamic color, trạng thái enabled/disabled/focus và những trạng thái UI quan trọng.
7. Xác minh trực tiếp trên thiết bị vì screenshot hoặc snapshot có thể không phản ánh toàn bộ điều kiện xem thật.

### 8.1. Dùng AndroidX ColorUtils để kiểm tra cặp màu cụ thể

Nếu cần kiểm tra tự động một cặp màu cố định trong unit test, có thể dùng `androidx.core.graphics.ColorUtils.calculateContrast`.

```kotlin
import android.graphics.Color
import androidx.core.graphics.ColorUtils
import org.junit.Assert.assertTrue
import org.junit.Test

class ContrastTest {

    @Test
    fun darkTextOnWhiteHasSufficientContrast() {
        val foreground = Color.rgb(102, 102, 102) // #666666
        val background = Color.WHITE

        val ratio = ColorUtils.calculateContrast(
            foreground,
            background
        )

        assertTrue(
            "Văn bản thường cần tỷ lệ ít nhất 4.5:1",
            ratio >= 4.5
        )
    }
}
```

Ví dụ cần dependency `androidx.core:core` với `ColorUtils`, JUnit và môi trường chạy test có Android graphics API tương ứng (ví dụ instrumentation test hoặc Robolectric phù hợp). Đây không tự xác nhận các cặp màu khác, trạng thái disabled hoặc nền ảnh.

**Lưu ý kỹ thuật:** `ColorUtils.calculateContrast` yêu cầu **background opaque** theo hợp đồng API. Nếu màu nền đang có alpha, cần xác định nền thực tế và hòa trộn các lớp đúng thứ tự trước khi đo. Một test dùng hai hằng số không chứng minh ứng dụng thật đã render đúng hai hằng số đó.

### 8.2. Một phép thử có chủ đích thất bại

Đổi màu foreground thành:

```kotlin
val foreground = Color.rgb(153, 153, 153) // #999999
val background = Color.WHITE
```

Tỷ lệ chỉ khoảng **2,85:1**, dưới ngưỡng 4,5:1 của chữ thường. Nếu đoạn chữ là tiêu đề phụ hoặc trạng thái quan trọng, tăng tương phản hoặc dùng vai trò màu phù hợp thay vì bỏ bài kiểm tra.

### 8.3. Không tự giả định alpha làm đúng màu cuối

Khi sử dụng:

```kotlin
Text(
    text = "Đang chờ đồng bộ",
    color = MaterialTheme.colorScheme.onSurface.copy(alpha = 0.5f)
)
```

cần đo màu **sau khi** trộn với `surface` hoặc màu nền thực. “Giảm opacity để nhìn nhẹ hơn” có thể khiến chữ dưới ngưỡng. Với thông tin thiết yếu, ưu tiên vai trò màu đã được thiết kế và kiểm thử đầy đủ thay vì tùy ý giảm alpha.

## 9. Kiểm tra icon theo **mục đích** và **vùng nhấn**

Độ tương phản không phải điều kiện duy nhất cho icon tương tác. Một nút có icon rõ nét nhưng vùng nhấn rất nhỏ vẫn khó dùng.

Các câu hỏi quan trọng:

1. Icon có tên hành động rõ không?
2. Icon có dễ thấy trên nền hiện tại không?
3. Vùng nhấn có đủ lớn với ngón tay và người có khó khăn vận động không?
4. Có trạng thái focus/pressed/disabled rõ ràng không?
5. Có cách dùng bằng bàn phím hoặc công nghệ hỗ trợ không?
6. Người dùng có cần hiểu icon trước khi chọn, hay cần nhãn văn bản?

### 9.1. Kích thước biểu tượng khác kích thước vùng chạm

Trong Android/Material, vùng chạm thường được khuyến nghị **ít nhất khoảng 48 × 48 dp**. Icon vẽ ở kích thước 24 dp vẫn có thể nằm trong `IconButton` có hit target lớn hơn.

```kotlin
IconButton(
    onClick = onDelete
) {
    Icon(
        imageVector = Icons.Default.Delete,
        contentDescription = "Xóa ghi chú"
    )
}
```

Không suy ra vùng nhấn từ kích thước pixel của vector icon. Kiểm tra hit target thật trên thiết bị và các bố cục tùy biến; tùy parent constraints, việc tự tạo nút bằng `Modifier.clickable` và `size(24.dp)` có thể làm vùng tương tác quá nhỏ.

### 9.2. Icon-only hay icon + text?

Một số icon phổ biến như Search hoặc Close khá dễ hiểu trong ngữ cảnh quen thuộc. Nhưng icon cho thao tác chuyên môn như “Gửi thay đổi cục bộ lên máy chủ” thường không tự giải thích.

Nếu có không gian, cân nhắc:

```kotlin
TextButton(onClick = onSync) {
    Icon(
        imageVector = Icons.Default.Refresh,
        contentDescription = null
    )

    Spacer(Modifier.width(8.dp))
    Text("Đồng bộ")
}
```

Văn bản “Đồng bộ” là nhãn hành động; icon trang trí nên để `contentDescription = null` để không bị đọc lặp. Nếu cần phân biệt “Đồng bộ ngay” với “Kiểm tra đồng bộ”, dùng nhãn tương ứng.

## 10. Biểu tượng trong danh sách ghi chú với Room và WorkManager

Trong một ứng dụng offline-first:

- **Room** lưu ghi chú và trạng thái đồng bộ cục bộ.
- **WorkManager** thực hiện công việc nền khi điều kiện mạng được đáp ứng.
- **Repository** thống nhất nguồn dữ liệu và trạng thái đồng bộ.
- **ViewModel** nhận `Flow` và xây `UiState`.
- **Compose** hiển thị trạng thái bằng icon, text, semantics và các thao tác phù hợp.

```mermaid
flowchart TD
    A[Room: Note + syncStatus] --> B[Repository Flow]
    C[WorkManager: SyncWorker] --> A
    C --> D[API từ xa]
    B --> E[ViewModel StateFlow UiState]
    E --> F[Compose: icon + nhãn + thao tác]
    F --> G[TalkBack và người dùng nhìn màn hình]
```

### 10.1. Dùng kiểu trạng thái thay vì suy trạng thái từ màu

```kotlin
enum class NoteSyncStatus {
    LOCAL_ONLY,
    SYNCING,
    SYNCED,
    FAILED
}

data class NoteRowUiState(
    val id: Long,
    val title: String,
    val syncStatus: NoteSyncStatus
)
```

Không lưu “`Color.Green` nghĩa là SYNCED” trong domain model. Màu là cách trình bày; trạng thái nghiệp vụ phải được thể hiện bằng kiểu dữ liệu có nghĩa, để có thể thay đổi thiết kế mà không thay đổi Room schema hay logic đồng bộ.

### 10.2. Ánh xạ trạng thái sang nhãn và icon

```kotlin
@Composable
fun NoteSyncIndicator(
    status: NoteSyncStatus,
    modifier: Modifier = Modifier
) {
    val label = when (status) {
        NoteSyncStatus.LOCAL_ONLY ->
            "Đã lưu trên thiết bị, chờ đồng bộ"

        NoteSyncStatus.SYNCING ->
            "Đang đồng bộ"

        NoteSyncStatus.SYNCED ->
            "Đã đồng bộ"

        NoteSyncStatus.FAILED ->
            "Đồng bộ thất bại"
    }

    val icon = when (status) {
        NoteSyncStatus.LOCAL_ONLY -> Icons.Default.Schedule
        NoteSyncStatus.SYNCING -> Icons.Default.Refresh
        NoteSyncStatus.SYNCED -> Icons.Default.CheckCircle
        NoteSyncStatus.FAILED -> Icons.Default.Warning
    }

    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            imageVector = icon,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant
        )

        Spacer(Modifier.width(8.dp))

        Text(
            text = label,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
```

Một số vector Material Icons nêu trên có thể cần `material-icons-extended` tùy cấu hình dự án; sử dụng resource vector của chính ứng dụng cũng được. Đưa nhãn vào `strings.xml` ở production.

**Tại sao code không đổi màu theo trạng thái?** Để minh họa rằng **ý nghĩa phải còn nguyên khi không nhìn thấy màu**. Khi bổ sung các màu nhấn, hãy đảm bảo icon và chữ đạt độ tương phản phù hợp trên nền thật, đồng thời không thay thế nhãn văn bản.

### 10.3. Tạo nguồn ViewModel quan sát được

```kotlin
interface NotesRepository {
    fun observeNotes(): Flow<List<NoteRowUiState>>
}

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val notes: StateFlow<List<NoteRowUiState>> =
        repository.observeNotes()
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )
}
```

Ở đây cần các import `Flow`, `StateFlow`, `ViewModel`, `viewModelScope`, `SharingStarted` và `stateIn`. Trong triển khai thật, repository thường ánh xạ Room entity thành UI model hoặc domain model rồi ViewModel chuyển sang UI model; ví dụ giản lược đường đi để tập trung vào accessibility.

### 10.4. Compose hiển thị danh sách có ý nghĩa

```kotlin
@Composable
fun AccessibleNotesList(
    notes: List<NoteRowUiState>
) {
    LazyColumn {
        items(
            items = notes,
            key = { it.id }
        ) { note ->
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(16.dp)
            ) {
                Text(
                    text = note.title,
                    style = MaterialTheme.typography.titleMedium
                )

                NoteSyncIndicator(note.syncStatus)
            }
        }
    }
}
```

Khi TalkBack đọc dòng, nội dung chữ cho biết tiêu đề và trạng thái. Khi nhìn màn hình, icon và text cùng truyền thông tin; người không phân biệt màu vẫn đọc được trạng thái.

Nếu cả dòng có thao tác mở ghi chú, có thể cung cấp `onClick` cho dòng, đồng thời kiểm tra thứ tự đọc và tên node khi semantics được gộp. Đừng áp `clearAndSetSemantics` tùy tiện khiến text hoặc nút con biến mất khỏi cây trợ năng.

### 10.5. Phân biệt “đã lưu” và “đã đồng bộ”

WorkManager có thể đang chờ mạng. Trạng thái `LOCAL_ONLY` không nên bị hiển thị như `SYNCED` chỉ vì thao tác ghi Room thành công. Giao diện phải truyền đạt đúng:

- **Đã lưu trên thiết bị**: dữ liệu đã được commit cục bộ.
- **Chờ đồng bộ**: có thay đổi chưa gửi hoặc chưa xác nhận.
- **Đang đồng bộ**: công việc thực sự đang xử lý theo nguồn trạng thái liên quan.
- **Đồng bộ thất bại**: có lỗi và có thể cần thử lại.
- **Đã đồng bộ**: đã có tín hiệu xác nhận phù hợp theo nghiệp vụ.

Một icon “tick” xanh nhìn đẹp nhưng gán sai trạng thái có thể đánh lừa người dùng, dù độ tương phản và nhãn TalkBack đều đúng. **Accessibility cũng phụ thuộc vào tính đúng đắn của nội dung.**

## 11. Lỗi trạng thái, thông báo động và thao tác xác nhận

Một tác vụ đồng bộ có thể đổi trạng thái trong khi người dùng đang ở màn hình. Không phải cứ thay Text là phải buộc TalkBack đọc ngay mọi cập nhật; thông báo liên tục có thể làm gián đoạn điều khiển.

Nguyên tắc:

1. Nếu trạng thái chỉ là thông tin phụ trợ, người dùng có thể truy cập khi tới node tương ứng.
2. Nếu cần cảnh báo người dùng về lỗi quan trọng, dùng thông báo/phần tử phù hợp, có ngữ nghĩa rõ và không lạm dụng live region.
3. Nếu sự kiện cần xác nhận, cần một hành động và trạng thái xác nhận rõ ràng, không chỉ một Snackbar dễ mất.
4. Nếu công việc đang chạy liên tục, tránh spam nhiều lần “Đang đồng bộ…” cho TalkBack.

Compose hỗ trợ semantics như `liveRegion` với các chế độ phù hợp ở những trường hợp cần thông báo cập nhật; hãy dùng có chọn lọc và kiểm thử với công nghệ hỗ trợ thật. Không dựa vào màu đổi từ vàng sang đỏ để báo lỗi mà không có văn bản hoặc thông báo tương ứng.

### 11.1. Lỗi và thử lại

Một khu vực lỗi đơn giản có thể là:

```kotlin
@Composable
fun SyncError(
    message: String,
    onRetry: () -> Unit
) {
    Column {
        Text(
            text = "Đồng bộ thất bại: " + message,
            color = MaterialTheme.colorScheme.onSurface
        )

        TextButton(onClick = onRetry) {
            Text("Thử lại")
        }
    }
}
```

Mã trên vừa thông báo bằng chữ, vừa có thao tác rõ, không phụ thuộc màu đỏ. Khi thêm icon cảnh báo, có thể để `contentDescription = null` nếu chữ đã nói đủ; nếu chỉ dùng icon, phải đặt mô tả có nghĩa.

**Không dùng `Color.Red` như nguồn quyết định có cho phép thử lại hay không**; ViewModel/repository phải dựa trên trạng thái nghiệp vụ.

## 12. Quy trình kiểm tra thủ công trên Android

Để đánh giá một màn hình ghi chú, thực hiện cả **kiểm tra hình ảnh** và **kiểm tra trợ năng**.

### Bước 1 — Liệt kê các thông tin và hành động bắt buộc

Ví dụ:

| Node | Thông tin/hành động bắt buộc | Kết quả cần kiểm tra |
| --- | --- | --- |
| Nút quay lại | Trở về màn hình trước | TalkBack nói “Quay lại”, có thể kích hoạt. |
| Nút đồng bộ | Bắt đầu đồng bộ ngay | Tên hành động rõ, có trạng thái disabled khi đang xử lý. |
| Dòng ghi chú | Tiêu đề và trạng thái | Có thể hiểu “Chờ đồng bộ” mà không nhìn màu. |
| Nút xóa | Xóa đúng ghi chú | Mô tả đúng đối tượng, không gây mất dữ liệu ngoài ý muốn. |
| Trường tiêu đề | Nhập nội dung | Có nhãn, lỗi được mô tả bằng chữ. |
| Viền focus | Vị trí đang focus | Nhìn thấy ở light/dark theme, không chỉ phụ thuộc màu mơ hồ. |

### Bước 2 — Kiểm tra cặp màu

Dùng công cụ tính contrast ratio, Accessibility Scanner và/hoặc công cụ phân tích giao diện để phát hiện cặp màu dưới chuẩn. Đo màu text và icon **trên nền thực tế**. Những vùng quan trọng có ảnh/gradient/opacity cần được lấy mẫu ở vị trí khó đọc nhất, không chỉ điểm dễ đạt nhất.

### Bước 3 — Thử các cấu hình hình ảnh

- Light theme và dark theme.
- Dynamic color bật/tắt khi thiết bị hỗ trợ.
- Văn bản dài và cỡ chữ lớn.
- Màn hình nhỏ, landscape, split-screen nếu sản phẩm hỗ trợ.
- Trạng thái bình thường, loading, lỗi, disabled và focus.

### Bước 4 — Bật TalkBack

Trên thiết bị Android, kích hoạt TalkBack qua phần Accessibility trong Settings (tên mục có thể khác theo phiên bản/hãng). Sau đó:

1. Di chuyển lần lượt tới từng node tương tác.
2. Nghe tên hành động thay vì chỉ nhìn icon.
3. Kiểm tra icon trang trí có gây đọc trùng không.
4. Kiểm tra trạng thái bật/tắt/đang xử lý được đọc đúng.
5. Thử kích hoạt nút và xác nhận đúng hành động.
6. Kiểm tra thứ tự đọc khi màn hình có nhiều card và nút con.

### Bước 5 — Thử hành vi khi đồng bộ thay đổi

Tạo dữ liệu giả hoặc trạng thái kiểm thử để thể hiện:

- Một ghi chú mới lưu cục bộ;
- Công việc đang đồng bộ;
- Đồng bộ thất bại;
- Thử lại;
- Đồng bộ thành công.

Ở mỗi bước, người dùng phải phân biệt được trạng thái **bằng nội dung có nghĩa**, không chỉ màu hoặc animation. Thử TalkBack để phát hiện nhãn đọc sai hoặc thông báo lặp.

## 13. Kiểm thử tự động bằng Compose UI Test

Compose UI test có thể kiểm tra semantics và hành vi. **Lưu ý:** test semantics không thể đo chính xác mọi trường hợp tương phản trên ảnh đã render; cần bổ sung kiểm tra màu/screenshot/thủ công.

### 13.1. Kiểm tra icon-only button có tên hành động

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class SyncAccessibilityTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun syncButtonHasActionDescription() {
        var syncClicks = 0

        rule.setContent {
            MaterialTheme {
                SyncNowButton(
                    isSyncing = false,
                    onSync = { syncClicks++ }
                )
            }
        }

        rule.onNodeWithContentDescription(
            "Đồng bộ ngay"
        ).assertExists().performClick()

        assertEquals(1, syncClicks)
    }
}
```

Bài test cần `androidx.compose.ui:ui-test-junit4`, cấu hình instrumented test và các import Material 3. Nó kiểm tra tên node và thao tác, không tự đo màu icon.

### 13.2. Kiểm tra trạng thái có văn bản

```kotlin
@Test
fun pendingSyncDoesNotDependOnColorAlone() {
    rule.setContent {
        MaterialTheme {
            SyncStatusLabel(isPending = true)
        }
    }

    rule.onNodeWithText("Chờ đồng bộ")
        .assertExists()
}
```

Đoạn này dùng cùng `rule` trong class test và cần import `onNodeWithText`. Kết quả xác nhận có nhãn trạng thái mà người dùng có thể đọc, không khẳng định toàn bộ accessibility đã đạt.

### 13.3. Kiểm tra nút disabled đúng trạng thái

```kotlin
@Test
fun syncingDisablesSyncAction() {
    rule.setContent {
        MaterialTheme {
            SyncNowButton(
                isSyncing = true,
                onSync = {
                    error("Không được gọi khi đang đồng bộ")
                }
            )
        }
    }

    rule.onNodeWithContentDescription("Đang đồng bộ")
        .assertIsNotEnabled()
}
```

Cần import `assertIsNotEnabled`. Với từng phiên bản thư viện, cách gom semantics có thể ảnh hưởng node trả về; nếu test không tìm được mô tả của `Icon` khi gộp, nên kiểm tra merged/unmerged tree và chọn hợp đồng semantics rõ ràng ở node click. Đừng thay ngẫu nhiên mô tả để “cho test xanh” mà làm trải nghiệm TalkBack tệ đi.

### 13.4. Tách bài test độ tương phản khỏi test semantics

Một hệ thống kiểm thử nên có ít nhất hai lớp:

- **Semantics/UI test:** nhãn icon, hành động, trạng thái, vị trí node, khả năng bấm.
- **Contrast test / kiểm tra giao diện render:** tỷ lệ màu chữ/nền, icon/nền, viền/nền theo từng theme/trạng thái.

Nếu ứng dụng dùng dynamic color, ảnh nền hoặc elevation overlay, test chỉ so sánh hai hằng số màu sẽ bỏ qua tình huống màu thực tế khác. Bổ sung screenshot/regression test và thử trên thiết bị có hỗ trợ dynamic color.

## 14. Ma trận nghiệm thu accessibility cho biểu tượng và màu

Một ma trận kiểm thử khả thi:

| Tình huống | Theme | Trạng thái | Điều kiện đạt |
| --- | --- | --- | --- |
| Danh sách ghi chú | Light | Chờ đồng bộ | Chữ trạng thái đọc được; icon bổ trợ, không chỉ dùng màu. |
| Danh sách ghi chú | Dark | Đã đồng bộ | Icon/văn bản đủ tương phản trên surface thực tế. |
| Danh sách ghi chú | Dynamic color | Đồng bộ lỗi | Không mất tương phản do palette hệ thống. |
| Trang chỉnh sửa | Light/dark | Form invalid | Viền, nhãn và supporting text diễn đạt lỗi rõ. |
| Thanh công cụ | Light/dark | Icon-only refresh | TalkBack nói “Đồng bộ ngay”; bấm gọi đúng callback. |
| Thanh công cụ | Light/dark | Đang đồng bộ | Nút không gửi lệnh lặp; trạng thái có thể hiểu. |
| Danh sách dài | Light/dark | Nhiều icon xóa | Tên hành động xác định được đúng ghi chú. |
| Thiết bị nhỏ | Font lớn | Nút có icon + text | Không bị cắt thông tin quan trọng, vùng chạm còn dùng được. |
| TalkBack | Mọi theme | Trạng thái thay đổi | Không đọc trùng icon trang trí, không mất nút con. |
| Không phân biệt màu | Mọi theme | Thành công/thất bại | Người dùng vẫn phân biệt qua chữ/hình dạng. |

**PASS** khi thông tin và hành động quan trọng đều có ý nghĩa rõ, cặp màu thuộc phạm vi kiểm tra đạt ngưỡng phù hợp, TalkBack đọc đúng và thao tác tương tác được. **FAIL** nếu một trạng thái chỉ phân biệt bằng màu, icon-only button không có tên, hoặc phần tử thiết yếu không đủ tương phản trong theme đang kiểm tra.

Đừng đánh dấu PASS cho cả tính năng chỉ vì một cặp `Color.Black/Color.White` đã qua unit test.

## 15. Bài thực hành: sửa màn hình trạng thái đồng bộ không tiếp cận được

### 15.1. Bối cảnh

Bạn xây ứng dụng ghi chú bằng Kotlin/Jetpack Compose, lưu dữ liệu bằng Room. WorkManager gửi thay đổi khi có mạng. Trên mỗi dòng ghi chú, developer thiết kế:

- **Chấm tròn xanh lá**: đã đồng bộ.
- **Chấm tròn vàng nhạt**: chờ đồng bộ.
- **Chấm tròn đỏ**: đồng bộ lỗi.
- Một **nút icon làm mới** để thử đồng bộ.
- Nút **xóa** có biểu tượng thùng rác.
- Không có nhãn trạng thái bằng chữ.
- Icon chỉ có màu, không có `contentDescription`.
- Một đoạn mô tả màu xám `#999999` trên nền trắng.

Giả sử màn hình có ba ghi chú:

| ID | Tiêu đề | Trạng thái |
| --- | --- | --- |
| `101L` | “Lập kế hoạch Compose” | `SYNCED` |
| `102L` | “Room và Flow” | `LOCAL_ONLY` |
| `103L` | “WorkManager offline” | `FAILED` |

### 15.2. Nhiệm vụ

1. Liệt kê ít nhất **năm vấn đề accessibility** trong thiết kế ban đầu.
2. So sánh màu xám `#999999` trên trắng với ngưỡng tương phản văn bản thường.
3. Đề xuất cách thể hiện ba trạng thái để người dùng không phân biệt màu vẫn hiểu.
4. Viết một Composable cho nhãn trạng thái, có icon trang trí và `Text` đọc được.
5. Đặt `contentDescription` cho nút làm mới và nút xóa gắn với từng ghi chú.
6. Phân biệt icon trang trí với icon tương tác khi TalkBack đọc.
7. Lập ma trận kiểm thử light/dark/dynamic color, lỗi, disabled, TalkBack và cỡ chữ lớn.
8. Mô tả cách kiểm thử tự động nhãn icon và cách kiểm tra tương phản thực tế.
9. Giải thích vì sao việc đổi màu icon **không được thay đổi trạng thái nghiệp vụ** đã lưu trong Room.
10. Xem xét chuyện WorkManager có thể báo đồng bộ thất bại: màn hình phải hiển thị và cho thử lại thế nào?

### 15.3. Gợi ý tự đối chiếu

<details>
<summary>Đáp án tham khảo và giải thích</summary>

**Các vấn đề:** (1) chỉ dùng màu để phân biệt ba trạng thái; (2) nút icon-only không có tên hành động; (3) nút xóa không nói rõ đối tượng; (4) màu `#999999` trên nền trắng chỉ khoảng **2,85:1**, không đạt 4,5:1 cho chữ thường; (5) không kiểm tra dark theme/dynamic color; (6) người dùng TalkBack không biết các trạng thái; (7) không rõ vùng chạm và tiêu chí enabled/disabled.

**Cách sửa:** dùng model trạng thái như `NoteSyncStatus`, rồi ánh xạ sang các nhãn “Đã đồng bộ”, “Đã lưu trên thiết bị, chờ đồng bộ” và “Đồng bộ thất bại”. Icon bổ sung hình dạng dễ hiểu, nhưng có thể `contentDescription = null` vì chữ đã nói đủ. Với các nút, dùng tên “Đồng bộ ngay” và “Xóa ghi chú Room và Flow”, không dùng “Hình mũi tên” hoặc “Thùng rác”.

**Tương phản:** dùng công cụ tính tỷ lệ để đo màu thực tế; đổi xám quá nhạt thành vai trò màu phù hợp hoặc màu đã được kiểm chứng. Kiểm tra lại trên cả light và dark theme, trạng thái enabled/disabled và khi có opacity.

**Dòng dữ liệu:** Room và repository giữ trạng thái nghiệp vụ; ViewModel phát UiState; Compose chọn nhãn/icon. WorkManager cập nhật đồng bộ, không được sửa state chỉ vì người dùng đổi theme.

**Kiểm thử:** Compose UI test kiểm tra node có mô tả và callback, TalkBack kiểm tra lời đọc thực tế, Accessibility Scanner hỗ trợ phát hiện lỗi, test độ tương phản so sánh foreground/background sau khi render. Nếu đồng bộ thất bại, hiển thị lý do rõ và thao tác “Thử lại” khi hợp lệ.

</details>

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ đo tương phản văn bản, bỏ qua icon thiết yếu | Icon có thể không nhìn thấy trên nền. | Kiểm tra non-text contrast phù hợp. |
| Lấy ngưỡng 3:1 cho mọi loại chữ | Văn bản thường dưới chuẩn AA. | Đối chiếu đúng 4,5:1 hoặc 3:1 cho chữ lớn. |
| Dùng token Material rồi không đo lại | Theme tùy biến hoặc alpha có thể làm tương phản thấp. | Kiểm tra màu được render trên nền thực tế. |
| Giảm opacity để biểu thị “ít quan trọng” | Văn bản trạng thái có thể quá mờ. | Dùng typography/spacing và màu đã kiểm chứng. |
| Icon trạng thái chỉ khác màu | Người không phân biệt màu khó hiểu. | Kết hợp hình dạng với chữ và semantics. |
| Icon-only button không có mô tả | TalkBack không nêu được hành động. | Gắn tên hành động đúng ngữ cảnh. |
| Gọi tên hình ảnh thay vì hành động | “Mũi tên xoay” không rõ bằng “Đồng bộ ngay”. | Viết nhãn theo ý định người dùng. |
| Cả icon lẫn chữ đều đọc cùng nội dung | Thông báo lặp, nghe chậm. | Đặt `contentDescription = null` cho icon trang trí. |
| Gộp semantics của cả card chứa nhiều nút | Một số nút có thể khó tìm hoặc mất thứ tự. | Gộp có chủ đích; test merged/unmerged tree. |
| Dùng `clearAndSetSemantics` quá rộng | Mất semantics quan trọng của node con. | Giữ semantics mặc định khi có thể. |
| Tin rằng test semantics đo được tương phản | Bỏ sót màu chữ/icon không đủ nhìn. | Tách test semantics và test màu/render. |
| Coi mọi trạng thái màu xanh là đã đồng bộ | Hiển thị sai dữ liệu nghiệp vụ. | Lấy trạng thái xác nhận từ repository/WorkManager. |
| Cố nhồi mọi nội dung vào tooltip | Người dùng phải tìm tooltip mới hiểu nút. | Dùng tên hành động/ngữ cảnh rõ ngay từ đầu. |
| Bỏ qua TalkBack và cỡ chữ lớn | Lỗi đọc hoặc cắt chữ khi dùng trợ năng. | Kiểm tra thực trên thiết bị. |

## 17. Checklist trước khi hoàn tất màn hình

- [ ] Xác định icon nào **trang trí**, **truyền thông tin** hoặc **tương tác**.
- [ ] Mọi icon tương tác đều có tên hành động rõ nghĩa.
- [ ] Tên các nút lặp lại phân biệt được đối tượng chịu tác động khi cần.
- [ ] Icon trang trí cạnh chữ không tạo thông báo đọc lặp.
- [ ] Text thông thường quan trọng đạt ngưỡng tương phản phù hợp, thường **4,5:1**.
- [ ] Text lớn và non-text thiết yếu được kiểm tra theo tiêu chí tương ứng, thường **3:1**.
- [ ] Cặp màu được đo trên **nền render thực tế**, kể cả alpha/overlay.
- [ ] Đã thử light, dark, dynamic color nếu môi trường hỗ trợ.
- [ ] Không chỉ dùng màu để biểu diễn thành công, chờ hoặc thất bại.
- [ ] Thông báo lỗi có nội dung chữ và hướng xử lý.
- [ ] Viền/focus/disabled state có thể hiểu và nhìn thấy phù hợp.
- [ ] Vùng chạm của icon button đủ lớn và điều khiển được bằng trợ năng.
- [ ] Đã kiểm tra state và role với TalkBack, tránh semantics trùng hoặc bị xóa.
- [ ] Đã thử font lớn, màn hình nhỏ và chuỗi đa ngôn ngữ.
- [ ] Compose UI test xác nhận các nhãn và callback quan trọng.
- [ ] Công cụ tương phản/screenshot và thử thực tế xác nhận theme, trạng thái.
- [ ] Trạng thái nghiệp vụ lấy từ ViewModel/Room/WorkManager, không suy từ màu icon.

## 18. Tài liệu tham khảo chính thức

- [WCAG 2.2 — Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): cách phân biệt mức tương phản của văn bản.
- [WCAG 2.2 — Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html): phần đồ họa và thành phần giao diện thiết yếu.
- [WCAG 2.2 — Use of Color](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html): không dùng màu làm cách duy nhất truyền đạt thông tin.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): các nguyên tắc và APIs hỗ trợ tiếp cận.
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics): cấu trúc semantics tree.
- [Android Developers — Semantics merging and clearing](https://developer.android.com/develop/ui/compose/accessibility/merging-clearing): khi nào nên gộp hoặc thay semantics.
- [Android Developers — Accessibility testing](https://developer.android.com/guide/topics/ui/accessibility/testing): kiểm tra và công cụ hỗ trợ Android.
- [Android Developers — Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3): color schemes, theme và components.
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing): kiểm tra semantics và tương tác.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền và trạng thái xử lý.

**Ghi nhớ:** **Độ tương phản** giúp nhìn thấy thông tin; **ý nghĩa của biểu tượng** giúp hiểu thông tin; **semantics** giúp công nghệ hỗ trợ chuyển tải thông tin. Một ứng dụng Android dễ tiếp cận cần cả ba. Hãy kiểm tra màu trên nền thật, không dùng màu làm tín hiệu duy nhất, đặt tên rõ cho nút icon-only, và để ViewModel/Room/WorkManager cung cấp trạng thái nghiệp vụ chuẩn xác cho Compose hiển thị.
