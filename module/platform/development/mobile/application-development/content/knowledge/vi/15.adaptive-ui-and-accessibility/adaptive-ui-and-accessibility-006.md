# Thiết lập ngữ nghĩa, nhãn và thứ tự đọc cho TalkBack, VoiceOver

Một màn hình có thể trông rõ ràng với người nhìn thấy nhưng lại khó sử dụng với người dùng **TalkBack** trên Android hoặc **VoiceOver** trên iPhone, iPad. Chẳng hạn, giao diện hiển thị một thẻ “Phiếu F-204 — Chờ đồng bộ” kèm biểu tượng đám mây và nút ba chấm. Nếu cây accessibility chỉ đọc “Image, Button, Button”, người dùng không biết đây là phiếu nào, trạng thái ra sao hoặc mỗi nút làm gì. Một lỗi khác: giao diện chia thành hai cột nhưng trình đọc màn hình nhảy qua lại giữa các nhóm không liên quan, làm thứ tự thông tin trở nên vô nghĩa.

**Thiết lập ngữ nghĩa (semantics), nhãn (labels) và thứ tự đọc (reading/traversal order)** là việc biến một bố cục hình ảnh thành một chuỗi thông tin và hành động có thể hiểu, điều khiển được bằng trình đọc màn hình, bàn phím, Switch Access/Switch Control và các công cụ hỗ trợ khác.

Bài thuộc chương **Thích ứng và tiếp cận** trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành Android/iOS; làm việc với SDK gốc, vòng đời, quyền, lưu ngoại tuyến và tác vụ nền. Ví dụ sử dụng **Jetpack Compose + Android Views** và **SwiftUI + UIKit**, cùng tình huống ứng dụng `FieldNotes` có bản nháp, ảnh đính kèm và đồng bộ dữ liệu. Những nguyên tắc về accessible name/role/value cũng áp dụng khi sử dụng framework đa nền tảng có bridge tới accessibility API native.

> **Nguyên tắc cốt lõi:** Người dùng cần biết **“đây là gì, trạng thái hiện tại là gì, có thể làm gì, và tiếp theo nên đọc gì”** mà không cần nhìn màn hình. Cây UI, cây semantics và thứ tự focus không tự nhiên luôn giống nhau; hãy xác minh bằng TalkBack/VoiceOver thực tế.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **cây UI**, **semantics/accessibility tree**, **accessible name/label**, **role/traits**, **value/state**, **hint/action** và **accessibility focus**.
2. Biết khi nào để framework tự sinh semantics và khi nào cần viết nhãn cho biểu tượng, phần tử tùy biến hoặc nhóm thông tin.
3. Sử dụng Jetpack Compose `Modifier.semantics`, `contentDescription`, `stateDescription`, `heading()`, `mergeDescendants`, `clearAndSetSemantics` và điều chỉnh traversal group/index hợp lý.
4. Đặt label, value, hint, traits và cấu trúc nhóm trong SwiftUI; nhận biết `accessibilityElement(children:)` và `accessibilitySortPriority`.
5. Làm việc với Android Views và UIKit hiện có, không giả định mọi ứng dụng đều được viết bằng UI khai báo.
6. Thiết kế thứ tự đọc và thao tác cho danh sách, form, tab, bottom sheet, dialog, màn hình rộng hoặc nhiều cột.
7. Thông báo tiến độ/error trong luồng offline và background **không gây đọc lặp liên tục**.
8. Kiểm thử bằng TalkBack/VoiceOver, Accessibility Inspector, UI tests và thiết bị thực, bao gồm ngôn ngữ tiếng Việt, Dynamic Type/font scale và trạng thái quyền truy cập.

## 2. Mô hình tư duy: từ hình ảnh tới accessibility tree

Một màn hình tạo ra ít nhất hai cách biểu diễn cần quan tâm:

~~~mermaid
flowchart TD
    APP["State nghiệp vụ: draft, permission, sync"] --> UI["Compose/SwiftUI/Views: bố cục trực quan"]
    UI --> TREE["Semantics / Accessibility tree"]
    TREE --> AT["TalkBack, VoiceOver và công cụ hỗ trợ"]
    AT --> USER["Người dùng nghe/điều khiển"]
    USER --> ACTION["Click, chỉnh sửa, tăng/giảm, dismiss..."]
    ACTION --> APP
~~~

**Cây accessibility không nhất thiết có một node cho mỗi view.** Một biểu tượng trang trí có thể bị loại khỏi cây; một thẻ chứa ba `Text` có thể được gộp thành một phần tử điều khiển; một component canvas/custom draw có thể cần khai báo semantics thủ công.

| Thuộc tính | Câu hỏi người dùng cần được trả lời | Ví dụ phù hợp |
| --- | --- | --- |
| **Name / Label** | Đây là gì? | “Mở chi tiết phiếu F-204” |
| **Role / Trait** | Nó thuộc loại điều khiển gì? | Button, switch, checkbox, heading |
| **Value / State** | Giá trị/trạng thái hiện tại? | “Chờ đồng bộ”, “Bật”, “3 trên 5” |
| **Hint** | Hành động này sẽ làm gì khi chưa rõ? | “Nhấn đúp để xem chi tiết” thường đã được OS thông báo; hint có thể là “Mở trang cấu hình đồng bộ” |
| **Action** | Có thể tương tác bằng cách nào? | Kích hoạt, chỉnh giá trị, xóa ảnh, mở menu |
| **Grouping** | Những phần nào thuộc cùng một đối tượng? | ID phiếu, thời gian, trạng thái trong một thẻ |
| **Order** | Người dùng sẽ gặp chúng theo thứ tự nào? | Tiêu đề → nội dung → trạng thái → hành động |

Không nên nhồi mọi thứ vào một chuỗi dài `contentDescription`. Khi có role/state/action native, hãy để framework cung cấp chúng rồi **bổ sung thông tin bị thiếu**. Một switch đã được nền tảng thông báo bật/tắt không cần label “Switch bật, có thể bật hoặc tắt, double tap” được lặp lại.

### 2.1. Reading order, accessibility focus và keyboard focus khác nhau

- **Thứ tự đọc/duyệt:** trình đọc màn hình di chuyển đến phần tử tiếp theo bằng swipe/gesture hay điều hướng theo nhóm.
- **Accessibility focus:** node TalkBack/VoiceOver đang đọc hoặc thao tác. Nó không nhất thiết là ô đang nhận ký tự từ bàn phím.
- **Input focus:** TextField/keyboard hoặc controller đang nhận sự kiện nhập.
- **Visual focus/selection:** tab hoặc hàng đang chọn có thể khác phần tử đang được TalkBack đọc.

Việc gọi `FocusRequester.requestFocus()` trong Compose hoặc `@FocusState` trong SwiftUI **không phải một cách chắc chắn để đặt accessibility focus**. Hai cơ chế có mục đích riêng. Nếu phải chuyển điểm đọc sau khi mở modal hoặc hiển thị lỗi, hãy dùng API accessibility focus/notification phù hợp nền tảng và kiểm thử thực tế.

## 3. Đặt nhãn tốt: rõ đối tượng, ngắn gọn, không lặp

Một nhãn hữu ích giúp người dùng phân biệt các điều khiển giống nhau.

| Phần tử | Nhãn kém | Nhãn tốt hơn | Giải thích |
| --- | --- | --- | --- |
| Biểu tượng mũi tên trong thẻ F-204 | “Arrow” | Không cần node riêng nếu cả thẻ là nút | Mũi tên chỉ trang trí cho thao tác mở chi tiết |
| Nút icon ba chấm | “More” | “Tùy chọn cho phiếu F-204” | Có ngữ cảnh giữa nhiều thẻ |
| Nút tải lại | “Refresh icon” | “Tải lại danh sách phiếu” | Mô tả hành động, không phải hình dạng |
| Avatar chỉ mang tính trang trí cạnh tên đã có | “Image avatar” | Ẩn khỏi accessibility tree | Tránh đọc lặp thông tin |
| Ảnh hiện trường mang thông tin | “Image” | “Ảnh hiện trường, cửa kho đã đóng” | Cung cấp ý nghĩa nội dung, tránh suy đoán |
| Nút xóa trong từng hàng | “Delete” | “Xóa ảnh số 2 khỏi phiếu F-204” | Phân biệt đích thao tác |
| Nhãn “✓” xác nhận lưu | “Checkmark” | “Đã lưu ngoại tuyến” | Truyền trạng thái thật |
| Đồng hồ cập nhật liên tục | Toàn bộ timestamp lặp từng giây | “Cập nhật lúc 09:30” khi có ý nghĩa | Tránh đọc liên tục |
| Nút ở màn hình đăng nhập | “Button” | “Đăng nhập” | Nền tảng tự thêm role Button |

**Nguyên tắc cho icon-only button:** cần tên hành động dễ phân biệt; icon thuần trang trí phải bị loại khỏi cây. **Nguyên tắc cho ảnh:** nếu ảnh quan trọng cho việc hoàn thành nhiệm vụ, cung cấp mô tả đúng do dữ liệu nghiệp vụ hoặc người dùng nhập; không tự suy đoán nội dung có thể gây hiểu sai, đặc biệt ảnh nhạy cảm.

### 3.1. Label, value, hint không trùng nội dung

Với thẻ F-204:

~~~text
Label:  "Phiếu F-204"
Value:  "Chờ đồng bộ"
Role:   Button
Hint:   "Mở chi tiết phiếu"
~~~

Trên một số cấu trúc Compose, phần text có thể tự gộp; trên SwiftUI có thể khai báo nhãn/giá trị cụ thể. Người dùng không nên nghe ba lần “Phiếu F-204” vì cả parent, Text child và icon đều có cùng `contentDescription`.

### 3.2. Không biến nhãn thành chứng cứ bảo mật

Nhãn “Chỉ người quản trị mới được xóa” hoặc việc ẩn nút xóa **không thay authorization ở domain/backend**. UI chỉ mô tả quyền đã được owner tính; server vẫn kiểm tra quyền khi xử lý request. Trường hợp phiên đăng nhập đổi, nội dung accessibility cũng phải cập nhật để không vô tình đọc dữ liệu của tài khoản trước.

## 4. Android Compose: semantics được sinh tự động và khi nào bổ sung

Jetpack Compose cung cấp semantics cho nhiều thành phần chuẩn: `Button` có hành vi click/role, `Checkbox`/`Switch` có trạng thái checked, `TextField` có khả năng nhập/sửa, `Text` góp nội dung vào accessibility tree.

**Đừng thay tất cả semantics mặc định bằng mô tả viết tay.** Khi tùy biến, có thể vô tình làm mất hành vi editing, selection hoặc state mà framework đã cung cấp.

### 4.1. Nút có text và icon trang trí

~~~kotlin
@Composable
fun RefreshDraftButton(onRefresh: () -> Unit) {
    Button(onClick = onRefresh) {
        Icon(
            imageVector = Icons.Default.Refresh,
            contentDescription = null
        )
        Spacer(Modifier.width(8.dp))
        Text("Tải lại danh sách")
    }
}
~~~

Icon có `contentDescription = null` vì nút đã có **nhãn văn bản**. Trong nhiều trường hợp Compose có thể gộp text và role của button thành một accessibility node. Đừng gán “Icon refresh” cho icon và lại đặt nhãn “Tải lại danh sách” trên Button; người dùng có thể nghe mô tả trùng.

### 4.2. IconButton không có text phải có tên

~~~kotlin
@Composable
fun DraftOptionsButton(
    draftId: String,
    onOpenOptions: () -> Unit
) {
    IconButton(
        onClick = onOpenOptions,
        modifier = Modifier.semantics {
            contentDescription = "Tùy chọn phiếu $draftId"
        }
    ) {
        Icon(
            imageVector = Icons.Default.MoreVert,
            contentDescription = null
        )
    }
}
~~~

Imports giả định có Compose Material, UI semantics và Icons phù hợp. Trong dự án thật, dùng `stringResource` (với tham số `draftId`) để địa phương hóa nhãn. Lớp Button giữ action/role; icon con là hình trang trí. **Tránh đặt hai content descriptions khác nhau cho cùng một nút** nếu nó tạo mô tả gộp không mong muốn; xác minh bằng cây semantics và TalkBack.

### 4.3. Heading, stateDescription và role

~~~kotlin
@Composable
fun SyncSummary(
    pendingCount: Int,
    onOpenPending: () -> Unit
) {
    Column(Modifier.padding(16.dp)) {
        Text(
            text = "Trạng thái đồng bộ",
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics {
                heading()
            }
        )

        Text(
            text = "$pendingCount phiếu đang chờ"
        )

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clickable(
                    role = Role.Button,
                    onClick = onOpenPending
                )
                .semantics {
                    stateDescription =
                        "$pendingCount phiếu đang chờ đồng bộ"
                }
                .padding(12.dp)
        ) {
            Icon(
                Icons.Default.CloudUpload,
                contentDescription = null
            )
            Spacer(Modifier.width(8.dp))
            Text("Xem hàng chờ")
        }
    }
}
~~~

`heading()` giúp người dùng điều hướng theo tiêu đề khi TalkBack/khả năng công cụ hỗ trợ phù hợp. `Role.Button` truyền vai trò thay vì một Row chỉ có visual click. `stateDescription` bổ sung trạng thái; **không biến nó thành lời hứa “đã gửi server”** nếu repository vẫn báo PENDING.

Lưu ý: các phần tử `Text("$pendingCount phiếu đang chờ")` và `Row(stateDescription=...)` trong ví dụ có thông tin liên quan; tùy thiết kế, có thể quyết định gộp thành một phần tử để tránh việc người dùng nghe cùng số hai lần. **Đừng tối ưu thứ tự bằng cách giấu tất cả text** rồi mất khả năng hiểu màn hình.

### 4.4. Tương tác thay vì chỉ thêm Role.Button

Đoạn này **không đủ** để tạo nút:

~~~kotlin
Text(
    "Lưu",
    modifier = Modifier.semantics {
        role = Role.Button
    }
)
~~~

Role chỉ nói “đây là nút”, không tự làm nó click được. Dùng `Button`, `IconButton` hoặc `Modifier.clickable(role = Role.Button, ...)`. Nếu cần custom action, cung cấp semantic action đúng và tránh lặp với action mặc định.

## 5. Android Compose: gộp nhóm và ẩn phần trang trí

Một thẻ phiếu thường chứa tiêu đề, mô tả, trạng thái và mũi tên. Người dùng TalkBack có thể muốn **một điểm dừng** cho hành động mở thẻ, nhưng vẫn cần đọc đủ thông tin.

### 5.1. Mẫu thẻ là một hành động duy nhất

~~~kotlin
@Composable
fun DraftCard(
    draftId: String,
    noteSummary: String,
    isPending: Boolean,
    onOpen: () -> Unit
) {
    val status = if (isPending) {
        "Chờ đồng bộ"
    } else {
        "Đã đồng bộ"
    }

    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(
                role = Role.Button,
                onClick = onOpen
            )
            .padding(16.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(Modifier.weight(1f)) {
            Text("Phiếu $draftId")
            Text(noteSummary)
            Text(status)
        }

        Icon(
            imageVector = Icons.Default.ChevronRight,
            contentDescription = null
        )
    }
}
~~~

`Modifier.clickable` thường gộp semantics của các phần tử con không tương tác để thẻ là một action. Kết quả đọc mong muốn là **“Phiếu F-204, ghi chú ..., Chờ đồng bộ, nút”** (thứ tự phát âm cụ thể tùy phiên bản TalkBack, locale và semantics tree). Không cần ép toàn bộ một chuỗi `contentDescription` nếu default merge đã đủ.

### 5.2. mergeDescendants khi nhóm không có click ở parent

~~~kotlin
Column(
    modifier = Modifier.semantics(
        mergeDescendants = true
    ) {}
) {
    Text("Phiếu F-204")
    Text("Chờ đồng bộ")
}
~~~

`mergeDescendants` có thể giúp một nhóm thông tin được đọc cùng nhau. Tuy nhiên **các node có semantics tương tác riêng có thể giữ ranh giới riêng**, và merging behavior chịu quy tắc framework. Nếu trong thẻ có nút “Xóa” riêng, **đừng làm mất nút đó** chỉ vì muốn gộp mọi thứ thành một node; hãy chọn nhóm thông tin và nhóm action hợp lý.

### 5.3. clearAndSetSemantics: công cụ mạnh, dễ gây mất thông tin

~~~kotlin
// Chỉ thích hợp khi ta đã quyết định thay hoàn toàn
// cách biểu diễn accessibility của vùng trang trí này.
Box(
    modifier = Modifier.clearAndSetSemantics {
        contentDescription = "Tiến độ: 2 trên 5 bước"
    }
) {
    CustomProgressGraphic()
}
~~~

`clearAndSetSemantics` **xóa semantics của các descendant** và thay bằng nội dung được cung cấp. Điều này hữu ích cho hình vẽ/phần tử custom chỉ có một ý nghĩa tổng hợp, nhưng nguy hiểm nếu bên trong có nút click, input field hoặc hành động chưa được diễn đạt lại.

**Quy tắc review:** trước khi dùng `clearAndSetSemantics`, liệt kê tất cả child actions/values. Nếu chúng không còn được truy cập sau khi thay semantics, cách gộp đang sai. Đừng dùng phương pháp này chỉ để làm UI tests dễ tìm node.

### 5.4. Trang trí không có ý nghĩa cần loại khỏi cây

Một đường phân cách, bóng mờ, biểu tượng check đã được text “Đã lưu” diễn đạt hoặc logo lặp lại cạnh tên thương hiệu không nên là điểm dừng riêng khi swipe. Với Compose, `Icon(..., contentDescription = null)` thường đủ cho icon trang trí. Đối với custom draw, cần xem semantic node thực sự có được tạo hay không; không ngẫu nhiên gắn mô tả “decorative” vì TalkBack sẽ đọc chính từ đó.

## 6. Android Compose: thứ tự đọc và traversal group/index

**Thứ tự đọc mặc định** thường được suy từ thứ tự cấu trúc và bố cục của semantics tree. Đó nên là lựa chọn đầu tiên: tổ chức UI hierarchy **theo trình tự hiểu được**, rồi để TalkBack xử lý các node tương tác.

Ví dụ một phiếu:

~~~text
Mong muốn:
  1. Tiêu đề “Phiếu F-204”
  2. Trạng thái “Chờ đồng bộ”
  3. Ghi chú hoặc mô tả
  4. Nút “Mở chi tiết”
  5. Nút “Tùy chọn”
~~~

Nếu UI hai cột, các item được đặt bằng overlay hoặc bố cục không tương đồng với source order, screen reader có thể đọc theo thứ tự khó hiểu. **Không sửa bằng cách đặt một nhãn dài vào node root rồi ẩn toàn bộ thành phần**; điều đó khiến người dùng không thể thao tác từng nút.

### 6.1. isTraversalGroup và traversalIndex

Trong Compose, `isTraversalGroup` đánh dấu nhóm điều hướng semantics, và `traversalIndex` là ưu tiên đọc tương đối trong nhóm. Chúng chỉ hữu ích khi **cây semantics/nhóm thực tế** phù hợp; không nên xem index là số thứ tự tuyệt đối của toàn bộ màn hình.

~~~kotlin
@Composable
fun DraftHeaderAndActions(
    onOpen: () -> Unit,
    onOptions: () -> Unit
) {
    Column(
        modifier = Modifier.semantics {
            isTraversalGroup = true
        }
    ) {
        Text(
            "Phiếu F-204",
            modifier = Modifier.semantics {
                heading()
                traversalIndex = 0f
            }
        )

        Text(
            "Chờ đồng bộ",
            modifier = Modifier.semantics {
                traversalIndex = 1f
            }
        )

        Button(
            onClick = onOpen,
            modifier = Modifier.semantics {
                traversalIndex = 2f
            }
        ) {
            Text("Mở chi tiết")
        }

        IconButton(
            onClick = onOptions,
            modifier = Modifier.semantics {
                traversalIndex = 3f
                contentDescription = "Tùy chọn phiếu F-204"
            }
        ) {
            Icon(
                Icons.Default.MoreVert,
                contentDescription = null
            )
        }
    }
}
~~~

**Điều kiện:** cần phiên bản Compose hỗ trợ `traversalIndex`/`isTraversalGroup` và import semantics tương ứng. Một số phần tử tự merge semantics hoặc tạo accessibility group riêng, nên thay đổi index có thể không mang lại thứ tự mong muốn. **Sau khi đặt index, bắt buộc kiểm thử thực bằng TalkBack**, đặc biệt khi UI được tổ chức bằng Lazy list, layout nhiều cột hoặc component có merging riêng.

### 6.2. Dùng index có chọn lọc, không đánh số mọi node

| Cách tiếp cận | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Để thứ tự tự nhiên | UI dạng cột/list đơn giản | Hiếm khi sai nếu hierarchy tương ứng cách đọc |
| Tái cấu trúc hierarchy | Trình tự trực quan và source order đang lệch | Có thể cần thay bố cục |
| `isTraversalGroup` | Khu vực được nhận thức là một nhóm logic | Nhóm sai khiến TalkBack nhảy giữa vùng |
| `traversalIndex` | Một vài node cần ưu tiên khác mặc định | Index rời rạc/cứng nhắc dễ lỗi sau responsive layout |
| Gộp semantics | Một thẻ/cụm chỉ có một ý nghĩa | Nếu gộp nhầm sẽ mất nút/action con |

**Đừng dùng layout order để sửa một nghiệp vụ sai.** Nếu thông tin “Đã đồng bộ” là sai vì upload chưa hoàn thành, việc đưa nó lên đọc trước chỉ làm người dùng nhận thông tin sai sớm hơn.

### 6.3. LazyColumn và item có định danh

Trong một danh sách nhiều phiếu, mỗi hàng phải có label gắn ID/đối tượng. Nếu chỉ có 50 nút “Tùy chọn”, TalkBack có thể khó cho người dùng xác định nút hiện hành thuộc hàng nào.

~~~kotlin
LazyColumn {
    items(
        items = drafts,
        key = { it.id }
    ) { draft ->
        DraftCard(
            draftId = draft.id,
            noteSummary = draft.summary,
            isPending = draft.isPending,
            onOpen = { onOpenDraft(draft.id) }
        )
    }
}
~~~

`drafts` và `onOpenDraft` là dữ liệu/callback do màn hình cung cấp. Key ổn định giúp Compose quản lý identity của item; **key không tự tạo accessible label**. Với danh sách thay đổi do sync, cần tránh làm accessibility focus nhảy bất ngờ khi item sắp xếp lại; thiết kế cập nhật và test theo tình huống.

## 7. Android: state/role của Switch, Checkbox và control tùy biến

Một control như Switch vốn có semantics checked và role. Nếu bọc nó vào cả một Row để tăng vùng chạm, phải tránh tạo **hai điểm dừng có thể kích hoạt cùng một giá trị**.

~~~kotlin
@Composable
fun AutoSyncSetting(
    enabled: Boolean,
    onEnabledChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .toggleable(
                value = enabled,
                role = Role.Switch,
                onValueChange = onEnabledChange
            )
            .padding(16.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            "Tự động đồng bộ",
            modifier = Modifier.weight(1f)
        )

        Switch(
            checked = enabled,
            onCheckedChange = null
        )
    }
}
~~~

Ở đây Row là target thao tác, Switch con chỉ hiển thị trạng thái và không có callback click riêng. Compose có thể merge semantics theo component; cần kiểm tra **một hành động hợp lý, nhãn “Tự động đồng bộ”, role switch và trạng thái bật/tắt** bằng TalkBack.

Đừng gắn `contentDescription = "Đồng bộ bật"` vào mọi child rồi lại set `stateDescription = "Bật"` trên Row nếu làm người dùng nghe trạng thái lặp. Có thể cần `stateDescription` tùy biến cho trạng thái không tiêu chuẩn, nhưng với Switch/Checkbox thông thường **ưu tiên semantics mặc định**.

### 7.1. Role mà không có action là lỗi

Một thẻ custom trông như nút nhưng được vẽ bằng `Canvas` và chỉ có `Text` không tự có click semantics. Nếu thật sự kích hoạt được, hãy cung cấp `clickable`/`toggleable` tương ứng, vùng chạm phù hợp và role. Nếu không có action, đừng gắn `Role.Button` chỉ để screen reader phát âm “nút”.

### 7.2. Custom actions cho tác vụ trong một item

Khi mỗi hàng có nhiều hành động phụ như “Đánh dấu quan trọng”, “Thử đồng bộ”, “Xóa”, có thể cân nhắc `CustomAccessibilityAction` để TalkBack đưa chúng vào menu hành động, thay vì tạo quá nhiều điểm dừng. Ví dụ:

~~~kotlin
@Composable
fun DraftAccessibleActions(
    draftId: String,
    onOpen: () -> Unit,
    onRetry: () -> Unit
) {
    Row(
        modifier = Modifier
            .semantics {
                customActions = listOf(
                    CustomAccessibilityAction(
                        label = "Thử đồng bộ phiếu $draftId",
                        action = {
                            onRetry()
                            true
                        }
                    )
                )
            }
            .clickable(
                role = Role.Button,
                onClick = onOpen
            )
            .padding(16.dp)
    ) {
        Text("Phiếu $draftId")
    }
}
~~~

`CustomAccessibilityAction` không thay validation, account permissions hoặc server authorization; handler chỉ phát sự kiện, còn use case xử lý quyền và retry. **Không giấu một hành động quan trọng chỉ trong menu accessibility**: người dùng thao tác chạm trực quan cũng phải có cách truy cập rõ, và cần test các hành động trên TalkBack thực tế.

## 8. Android Views/XML: cùng hợp đồng với Compose

Ứng dụng Android có thể dùng `TextView`, `ImageButton`, `EditText`, `RecyclerView` hoặc kết hợp Compose qua `ComposeView`. TalkBack dựa trên accessibility semantics dù UI được dựng bằng công nghệ nào.

### 8.1. Label cho ImageButton

~~~xml
<ImageButton
    android:id="@+id/retrySyncButton"
    android:layout_width="48dp"
    android:layout_height="48dp"
    android:src="@drawable/ic_refresh"
    android:contentDescription="@string/retry_sync_draft"
    android:background="?attr/selectableItemBackgroundBorderless" />
~~~

File string resources (ví dụ):

~~~xml
<string name="retry_sync_draft">Thử đồng bộ lại phiếu</string>
~~~

Đây là ví dụ phần tử XML, không phải full layout. Một nút chỉ có icon cần content description thể hiện **hành động**, không phải “hình mũi tên tròn”. Với phần tử trang trí không tương tác, `android:importantForAccessibility="no"` có thể phù hợp; không đặt no cho button thật.

### 8.2. Liên kết nhãn và ô nhập

~~~xml
<TextView
    android:id="@+id/labelNote"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="@string/note_label"
    android:labelFor="@id/noteInput" />

<EditText
    android:id="@+id/noteInput"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:inputType="textMultiLine"
    android:hint="@string/note_hint" />
~~~

`android:labelFor` liên kết nhãn với ô nhập trong Android Views. Hint cung cấp gợi ý nhập, không dùng như **nhãn duy nhất** nếu sẽ biến mất hoặc thiếu ngữ cảnh khi người dùng đã nhập. Trong Compose, dùng `TextField(label = {...})`/semantics tương đương thay vì sao chép `labelFor` XML.

### 8.3. Heading, traversal và custom View

Trong Android Views có các cơ chế như:

- `ViewCompat.setAccessibilityHeading(view, true)` qua AndroidX phù hợp.
- `android:accessibilityTraversalBefore`/`android:accessibilityTraversalAfter` trong các API Android hỗ trợ để thay đổi quan hệ duyệt ở view hierarchy.
- `ViewCompat.setAccessibilityDelegate` và `AccessibilityNodeInfoCompat` khi custom view cần role/action/value không được sinh tự động.
- `ViewGroup.setAccessibilityElements...` không phải API Android Views; đừng sao chép thuộc tính `accessibilityElements` của UIKit sang Android.

**Ưu tiên thứ tự view/layout tự nhiên trước khi dùng traversal overrides.** Với RecyclerView và layout thay đổi theo kích thước thiết bị, các ID before/after cố định có thể tạo thứ tự khó duy trì. Kiểm thử khi item insert/remove và khi có dialog.

## 9. iOS SwiftUI: label, value, hint và traits

SwiftUI tạo accessibility information cho `Button`, `Toggle`, `TextField`, `Text` và nhiều control chuẩn. Có thể bổ sung thông tin với các modifier:

- `.accessibilityLabel(...)`: tên mà VoiceOver đọc.
- `.accessibilityValue(...)`: giá trị/trạng thái.
- `.accessibilityHint(...)`: mô tả kết quả hành động khi chưa rõ.
- `.accessibilityAddTraits(.isHeader)`, `.isButton` trong trường hợp cần bổ sung traits.
- `.accessibilityHidden(true)`: loại phần tử khỏi accessibility tree khi **chỉ mang tính trang trí**.
- `.accessibilityElement(children: .combine/.contain/.ignore)`: quyết định cách nhóm phần tử con.
- `.accessibilitySortPriority(...)`: giúp điều chỉnh thứ tự trong một ngữ cảnh khi bố cục thực sự cần.

**Không dùng modifier để ép native control sai vai trò.** Một `Button` đã có trait button; một `Toggle` có state, và việc ghi “Nút, bấm đúp để kích hoạt” trong label có thể gây lặp hướng dẫn mà VoiceOver đã phát.

### 9.1. Button có icon trang trí và tên rõ

~~~swift
import SwiftUI

struct RetrySyncButton: View {
    let draftID: String
    let onRetry: () -> Void

    var body: some View {
        Button(action: onRetry) {
            Label(
                "Thử đồng bộ",
                systemImage: "arrow.clockwise"
            )
        }
        .accessibilityLabel(
            "Thử đồng bộ lại phiếu \(draftID)"
        )
    }
}
~~~

Nhãn giúp phân biệt nhiều nút Retry trong danh sách phiếu. Không phải thêm `.accessibilityAddTraits(.isButton)` vì `Button` đã có trait. Nếu UI có đủ text “Thử đồng bộ lại phiếu F-204”, có thể không cần override label. Trong app thật, lấy chuỗi qua cơ chế localization.

### 9.2. Tách label, value và hint cho thẻ phiếu

~~~swift
struct DraftCard: View {
    let draftID: String
    let noteSummary: String
    let isPending: Bool
    let onOpen: () -> Void

    private var syncValue: String {
        isPending ? "Chờ đồng bộ" : "Đã đồng bộ"
    }

    var body: some View {
        Button(action: onOpen) {
            HStack {
                VStack(alignment: .leading) {
                    Text("Phiếu \(draftID)")
                        .font(.headline)
                    Text(noteSummary)
                        .lineLimit(2)
                    Text(syncValue)
                        .font(.caption)
                }

                Spacer()

                Image(systemName: "chevron.right")
                    .accessibilityHidden(true)
            }
            .padding()
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(
            "Phiếu \(draftID), \(noteSummary)"
        )
        .accessibilityValue(syncValue)
        .accessibilityHint("Mở chi tiết phiếu")
    }
}
~~~

Vì đã chọn `children: .ignore`, **toàn bộ nội dung có ý nghĩa phải được diễn đạt lại** ở label/value. Ví dụ này phù hợp khi **cả thẻ là một hành động duy nhất**. Nếu trong thẻ có thêm nút Xóa, Share hoặc Checkbox, không được ẩn hết children như trên; cần tách grouping và actions.

Với UI thường, có thể dùng `children: .combine` để SwiftUI gộp những label con; điều đó thường giảm nhu cầu tự xây chuỗi text. Hãy kiểm tra cách VoiceOver thực tế phát âm trước khi override.

### 9.3. Heading và định vị vùng đọc

~~~swift
struct DraftSectionHeader: View {
    var body: some View {
        Text("Phiếu chờ đồng bộ")
            .font(.title2)
            .accessibilityAddTraits(.isHeader)
    }
}
~~~

Trait header giúp VoiceOver có thể điều hướng theo heading/rotor phù hợp. Chỉ đánh dấu **các tiêu đề có ý nghĩa cấu trúc**, không gắn `.isHeader` cho mọi text in đậm. Tiêu đề thị giác không tự là heading nếu nó chỉ là `Text` styling; thêm trait khi thích hợp.

## 10. SwiftUI: nhóm phần tử bằng accessibilityElement(children:)

Một thẻ tùy biến có thể cần một trong ba cách:

| Chế độ | Ý nghĩa khái quát | Nên dùng |
| --- | --- | --- |
| `.contain` | Nhóm các child thành một vùng nhưng **giữ truy cập các child** | Form/section có nhiều tương tác |
| `.combine` | Gộp thông tin con thành một phần tử accessibility khi phù hợp | Thẻ thông tin không có child actions riêng |
| `.ignore` | Không dùng semantics tự động của child, cung cấp nội dung thủ công | Custom representation cần thay hoàn toàn |

### 10.1. Nhóm có nhiều hành động riêng

~~~swift
struct DraftActionsGroup: View {
    let draftID: String
    let onOpen: () -> Void
    let onOptions: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Phiếu \(draftID)")
                .accessibilityAddTraits(.isHeader)

            Button("Mở chi tiết", action: onOpen)

            Button(
                "Tùy chọn phiếu \(draftID)",
                action: onOptions
            )
        }
        .accessibilityElement(children: .contain)
    }
}
~~~

Trong ví dụ này, **hai Button phải vẫn là hai action**. Không gộp tất cả thành một “Phiếu F-204” rồi khiến người dùng VoiceOver không biết có nút Tùy chọn riêng. Khi cần label cho container, có thể bổ sung trong một cấu trúc được test, nhưng tránh việc nó tạo thêm một điểm dừng vô ích chỉ đọc lại tiêu đề.

### 10.2. Ẩn phần trang trí đúng chỗ

~~~swift
HStack {
    Image(systemName: "checkmark.circle.fill")
        .accessibilityHidden(true)

    Text("Đã lưu ngoại tuyến")
}
~~~

Nếu icon mang ý nghĩa đã được Text mô tả, ẩn khỏi accessibility tree là đúng. Nếu chỉ có icon không có text, phải cung cấp label accessible ở phần tử đúng (ví dụ Button hoặc Image có nội dung thật).

### 10.3. Không thay nhãn của điều khiển chuẩn bằng một đoạn văn dài

Với `Toggle("Tự động đồng bộ", isOn: $autoSync)`, VoiceOver thường nhận biết label, loại điều khiển và bật/tắt. Không cần ghi một label dài “Tự động đồng bộ đã bật, công tắc, bật/tắt bằng cách nhấn đúp” nếu native trait/state đã phát đủ. Nếu có hậu quả nghiệp vụ đặc biệt như “Chỉ đồng bộ khi có Wi-Fi”, đưa thông tin đó vào mô tả hỗ trợ/hint ngắn hoặc phần text cạnh toggle theo UX.

## 11. SwiftUI: điều chỉnh thứ tự đọc khi bố cục phức tạp

**Thứ tự tự nhiên** từ cấu trúc View nên là lựa chọn đầu tiên. `HStack`/`VStack` có thể tạo các cấu trúc tương đối dễ hiểu, nhưng overlay, `ZStack`, nhiều cột, floating action button và layout adaptive có thể làm kết quả VoiceOver không như mong muốn.

### 11.1. accessibilitySortPriority

SwiftUI có `.accessibilitySortPriority(Double)`, giúp ưu tiên thứ tự của các phần tử trong những ngữ cảnh phù hợp. **Giá trị cao hơn được ưu tiên trước** trong cùng phạm vi sắp xếp liên quan; không xem giá trị là một vị trí tuyệt đối toàn ứng dụng.

~~~swift
struct StatusAndAction: View {
    let onRetry: () -> Void

    var body: some View {
        VStack(alignment: .leading) {
            Text("Phiếu F-204")
                .accessibilityAddTraits(.isHeader)
                .accessibilitySortPriority(3)

            Text("Chờ đồng bộ")
                .accessibilitySortPriority(2)

            Button("Thử đồng bộ", action: onRetry)
                .accessibilitySortPriority(1)
        }
        .accessibilityElement(children: .contain)
    }
}
~~~

Điểm đáng nhớ:

1. **Thiết kế cấu trúc trước.** Nếu hierarchy có thể viết theo thứ tự tự nhiên, không cần ưu tiên thủ công.
2. **Xác định container.** Một `.accessibilitySortPriority` nằm trong một nhóm có thể không vượt ranh giới group theo cách mong muốn.
3. **Kiểm tra bằng VoiceOver/Accessibility Inspector.** Kết quả phụ thuộc View tree, platform behavior, phiên bản OS và cấu trúc grouping.
4. **Thử cả ngôn ngữ tiếng Việt và layout adaptive.** Một order hợp lý khi một cột có thể khác khi chia hai cột.
5. **Không dùng priority để điều khiển flow nghiệp vụ.** Sắp xếp đọc không thay state hoặc tab/navigation logic.

### 11.2. Thứ tự đọc một màn hình form

Mong muốn:

~~~text
1. Heading: “Thêm phiếu”
2. Label/Field: “Tên phiếu”
3. Label/Field: “Ghi chú”
4. Trạng thái: “Chưa lưu”
5. Button: “Lưu”
6. Button: “Hủy”
~~~

Đặt nhãn sát control, nhóm section theo logic và bảo đảm **chữ lỗi xuất hiện sau field liên quan** hoặc có cách điều hướng tới lỗi. Nếu form được chia thành hai cột trên iPad, người dùng VoiceOver vẫn cần đọc một field rồi đến hướng dẫn/lỗi của nó, không bị nhảy sang cột khác chỉ vì hình học.

### 11.3. accessibility focus sau modal hoặc navigation

Sau khi sheet/dialog mở, VoiceOver thường sẽ chuyển phạm vi tương tác vào presentation theo hành vi hệ thống. Với custom overlay, **đừng dựa vào màu nền mờ là đủ ngăn accessibility truy cập nội dung bên dưới**. Dùng modal presentation chuẩn khi có thể. Nếu phải điều khiển focus thủ công, có `@AccessibilityFocusState` ở SwiftUI (với OS/toolchain hỗ trợ) và các API thông báo UIKit; đặt focus **đúng thời điểm**, không ép lại mỗi lần state thay đổi rồi giành quyền điều khiển của người dùng.

## 12. UIKit: accessibilityLabel, Value, Hint, Traits, Elements

UIKit cung cấp những property và API tương ứng cho `UIView`/`UIAccessibility`, hữu ích với app native cũ hoặc khi tích hợp SwiftUI qua `UIHostingController`.

### 12.1. Label và value trong một thẻ UIKit

~~~swift
import UIKit

final class DraftCardView: UIView {
    let openButton = UIButton(type: .system)
    let statusLabel = UILabel()

    func configure(
        draftID: String,
        isPending: Bool
    ) {
        openButton.setTitle(
            "Mở phiếu \(draftID)",
            for: .normal
        )

        openButton.accessibilityLabel =
            "Mở chi tiết phiếu \(draftID)"

        statusLabel.text = isPending
            ? "Chờ đồng bộ"
            : "Đã đồng bộ"

        statusLabel.isAccessibilityElement = true
        statusLabel.accessibilityLabel = "Đồng bộ"
        statusLabel.accessibilityValue = statusLabel.text
    }
}
~~~

Mã chỉ minh họa **cấu hình accessibility**, chưa có constraints, hierarchy, action target hoặc state binding. Một `UIButton` chuẩn đã có trait button; không cần tự gán lại. Với label trạng thái, dùng value giúp phân biệt **tên thuộc tính** và **trạng thái hiện hành**.

### 12.2. Thứ tự accessibilityElements trong UIKit

~~~swift
func configureReadingOrder(
    container: UIView,
    title: UILabel,
    status: UILabel,
    action: UIButton
) {
    title.isAccessibilityElement = true
    status.isAccessibilityElement = true
    action.isAccessibilityElement = true

    container.accessibilityElements = [
        title,
        status,
        action
    ]
}
~~~

Thứ tự mảng `accessibilityElements` trên container có thể giúp chủ động xác định thứ tự duyệt của các accessibility element trong phạm vi đó. **Các phần tử phải thực sự thuộc hierarchy phù hợp** và được cấu hình semantics đúng; không đưa một view không còn trong container vào mảng. Với UI thay đổi động, cần cập nhật danh sách theo trạng thái mới để không giữ node cũ.

### 12.3. Traits, grouping và modal

- `accessibilityTraits` diễn đạt loại phần tử như button/header/selected trong ngữ cảnh phù hợp.
- `shouldGroupAccessibilityChildren` và `accessibilityElements` hỗ trợ cấu trúc nhóm cho custom UIKit views.
- `accessibilityElementsHidden` có thể ẩn accessibility của descendants trong các tình huống cần thiết, nhưng **không được dùng để giấu các action quan trọng**.
- `accessibilityViewIsModal` giúp báo hiệu một vùng trình bày là modal cho accessibility navigation trong các trường hợp custom view phù hợp.
- Khi present `UIAlertController`/sheet chuẩn, ưu tiên hành vi hệ thống trước khi tự xây accessibility focus trap.

**Không sao chép trực tiếp `android:accessibilityTraversalAfter` vào UIKit**: mỗi hệ sinh thái có cách tổ chức tree, element order và accessibility focus khác nhau.

## 13. Trạng thái động và thông báo khi nội dung thay đổi

Một màn hình đồng bộ có thể cập nhật nhiều lần:

~~~text
Đã lưu ngoại tuyến
  → Chờ kết nối mạng
  → Đang đồng bộ: 1/5
  → Đang đồng bộ: 2/5
  → ...
  → Đã đồng bộ 5/5
~~~

Nếu mọi cập nhật đều được thông báo lớn tiếng, người dùng TalkBack/VoiceOver có thể bị cắt lời liên tục và không đọc được phần còn lại của màn hình. Nhưng nếu kết quả “Lưu thất bại” hoàn toàn không được báo, họ có thể tưởng đã lưu thành công.

### 13.1. Phân loại mức quan trọng của thay đổi

| Sự kiện | Cách phản hồi nên cân nhắc | Không nên |
| --- | --- | --- |
| Người dùng nhấn Lưu | Nút có trạng thái Saving, tiến độ được biểu diễn | Báo “Đã lưu” trước khi database commit |
| Lưu offline thành công | Thông báo ngắn “Đã lưu ngoại tuyến, chờ đồng bộ” nếu cần | Báo “Đã đồng bộ server” khi đang PENDING |
| Tiến độ upload mỗi 1% | Value/status có thể truy cập khi user focus, hạn chế announcements | Đọc 100 thông báo liên tục |
| Đồng bộ hoàn tất | Có thể có một announcement quan trọng, tùy ngữ cảnh đang mở | Chuyển accessibility focus về đầu màn hình vô cớ |
| Lỗi permission camera | Trình bày lỗi và hành động “Mở cài đặt/Thử lại” | Chỉ đổi màu icon sang đỏ |
| Session hết hạn | Cập nhật UI AuthRequired, điều hướng đúng policy | Giữ nguyên label phiếu account cũ |
| Item mới được thêm vào danh sách | Đảm bảo item có nhãn và có thể tìm; chỉ announce khi có ý nghĩa | Tự giành focus dù user đang đọc item khác |

**Announcement không thay accessibility semantics của nội dung.** Nếu người dùng không nghe thông báo vì đang ở màn hình khác, khi quay lại họ vẫn phải đọc được trạng thái cuối từ UI/repository.

### 13.2. Android Compose: liveRegion có chừng mực

~~~kotlin
@Composable
fun SyncStatusMessage(
    message: String,
    isImportantChange: Boolean
) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            if (isImportantChange) {
                liveRegion = LiveRegionMode.Polite
            }
        }
    )
}
~~~

`LiveRegionMode.Polite` báo với accessibility service rằng **thay đổi trong vùng này đáng được cân nhắc thông báo**; không có cam kết chính xác về thời điểm/cách TalkBack đọc trên mọi thiết bị. Với nội dung cập nhật liên tục, áp live region có thể gây nhiễu. `LiveRegionMode.Assertive` cần đặc biệt thận trọng vì có thể ngắt lời người dùng; chỉ dành cho tình huống thực sự quan trọng và được kiểm thử.

Giải pháp thực tế: **throttle/debounce thông tin hiển thị cần đọc**, ví dụ chỉ phát thông báo khi đã lưu, khi upload hoàn tất hoặc khi gặp lỗi có hành động. Trạng thái thật ở repository vẫn có thể cập nhật thường xuyên hơn nhưng UI không cần announce từng thay đổi nhỏ.

### 13.3. SwiftUI/UIKit: announcement như một effect được kiểm soát

Trong UIKit có `UIAccessibility.post(notification:argument:)`. Ví dụ một lớp điều phối phản hồi khi **use case xác nhận lưu thành công**:

~~~swift
import UIKit

@MainActor
func announceSavedOfflineIfAppropriate() {
    guard UIAccessibility.isVoiceOverRunning else {
        return
    }

    UIAccessibility.post(
        notification: .announcement,
        argument: "Đã lưu ngoại tuyến, chờ đồng bộ"
    )
}
~~~

Mẫu này minh họa announcement **sau khi nghiệp vụ hoàn tất**; không gọi từ SwiftUI `body` mỗi lần render. Nếu UX cần hỗ trợ cả các dịch vụ trợ năng khác, không nên thiết kế toàn bộ trạng thái ứng dụng chỉ dựa vào việc kiểm tra `isVoiceOverRunning`. View vẫn phải cung cấp accessible label/value cố định để mọi người dùng đọc lại được.

Khi cần thông báo thay đổi cấu trúc hoặc chuyển màn hình, UIKit còn có các notification như `.layoutChanged` và `.screenChanged`, đôi khi nhận argument là một accessibility element cụ thể để giúp đặt điểm đọc. Chọn đúng loại và test trên VoiceOver, thay vì dùng một announcement chung cho mọi điều hướng.

### 13.4. Tránh phát lại thông báo khi re-render hoặc restore

Nếu code phát announcement ngay trong `Composable`/`View.body` mà không có owner, mỗi recomposition/body evaluation có thể báo lại. Khi app được khôi phục sau process death, màn hình có thể đọc state “Đã lưu” nhưng **không nên tự phát lại một sự kiện cũ** như thể vừa mới xảy ra.

Một event announcement có thể mang một event ID và được screen owner tiêu thụ theo lifecycle, nhưng **trạng thái đã lưu** vẫn phải ở repository; đừng đặt dữ liệu nghiệp vụ chỉ trong hàng đợi announcement một lần.

## 14. Chuyển focus khi mở màn hình, sheet và dialog

Accessibility focus là tài nguyên tương tác của người dùng. Màn hình mới phải thông báo được ngữ cảnh, nhưng việc **giật focus** liên tục khiến người dùng mất vị trí đang đọc.

### 14.1. Tình huống mở modal “Thêm ảnh”

Thứ tự mong muốn:

~~~text
Màn hình chi tiết phiếu F-204
    → Người dùng chọn “Thêm ảnh”
        → Modal: Heading “Chọn nguồn ảnh”
        → Button “Chụp ảnh”
        → Button “Chọn từ thư viện”
        → Button “Hủy”
    → Modal đóng
        → Quay lại điểm phù hợp ở chi tiết phiếu
~~~

Khi dùng modal hệ thống/`Dialog`/`AlertDialog` hoặc SwiftUI `sheet`/`alert`, **ưu tiên cơ chế focus/trap của nền tảng** trước khi tự dựng overlay tùy biến. Overlay vẽ bằng một `Box`/`ZStack` chưa chắc tự ngăn TalkBack/VoiceOver di chuyển tới nội dung bên dưới. Nếu đó là một modal thực sự, không để action phía dưới vẫn khả dụng một cách ngoài ý muốn.

### 14.2. Android TalkBack và dialog

Kiểm tra thực tế:

1. Khi dialog xuất hiện, TalkBack có nhận biết tiêu đề và các nút không?
2. Swipe Next/Previous có bị lọt tới nút của màn hình bên dưới không?
3. Thứ tự có phù hợp: heading/nội dung → action hủy/xác nhận?
4. Android system Back/dismiss có tương ứng với policy dữ liệu chưa lưu không?
5. Sau đóng, điểm đọc có trở lại nút đã mở modal hoặc nơi hợp lý không?

Compose `AlertDialog` và Material components thường hỗ trợ semantics/dialog role của hệ thống, nhưng component tùy biến phải được kiểm thử. **Đừng ẩn nội dung bên dưới bằng `clearAndSetSemantics` một cách tùy tiện** nếu nó làm mất semantics sau khi modal đóng.

### 14.3. SwiftUI/ UIKit focus sau điều hướng

SwiftUI có `@AccessibilityFocusState` khi môi trường/iOS deployment target hỗ trợ. UIKit có thể dùng `UIAccessibility.post(notification: .screenChanged, argument: element)` sau khi view hierarchy/transition ổn định.

~~~swift
import UIKit

@MainActor
func moveReadingFocusToTitle(_ titleLabel: UILabel) {
    UIAccessibility.post(
        notification: .screenChanged,
        argument: titleLabel
    )
}
~~~

Chỉ gọi khi **thật sự có chuyển ngữ cảnh cần đổi accessibility focus** và view đã sẵn sàng; không đặt trong `viewDidLayoutSubviews` mỗi lần layout nếu có thể liên tục kéo VoiceOver về heading. Với navigation container chuẩn, hệ thống có thể đã làm việc này; cần kiểm tra trước khi thêm mã.

### 14.4. Focus sau lỗi form

Khi form có nhiều field, lỗi “Thiếu ghi chú” phải có:

- thông báo văn bản dễ hiểu ở gần field liên quan;
- nhãn/mô tả giúp người dùng biết **field nào** cần sửa;
- đường focus hoặc lựa chọn điều hướng tới field lỗi nếu form dài;
- không reset text đã nhập hoặc mở lại modal vô cớ;
- hướng dẫn cụ thể, không chỉ “Error 400”.

Dùng đúng API focus/accessibility của nền tảng; **input focus và accessibility focus không phải một**. Trong một số flow, chuyển input focus đến field lỗi có ích nhưng vẫn cần đảm bảo TalkBack/VoiceOver thông báo rõ nguyên nhân.

## 15. Form, lỗi validation và thứ tự label–field–help–error

Một form minh họa tạo phiếu:

~~~text
Heading: Tạo phiếu
Label:   Tên phiếu
Field:   [Nhập tên phiếu]
Help:    Tối đa 80 ký tự
Label:   Ghi chú
Field:   [Nội dung ghi chú]
Error:   Ghi chú là bắt buộc
Action:  Lưu ngoại tuyến
Action:  Hủy
~~~

### 15.1. Label khác placeholder

Placeholder/hint chỉ hỗ trợ mô tả đầu vào; nó có thể biến mất khi text đã nhập, hoặc được công cụ đọc theo cách không cung cấp ngữ cảnh đầy đủ. **Không dùng placeholder làm nhãn duy nhất** cho một form phức tạp.

Trên Android Compose, dùng `OutlinedTextField(label = { Text("Ghi chú") }, supportingText = { ... })` khi thư viện hỗ trợ, và cung cấp error state tương ứng. Trên SwiftUI, cần label rõ cho `TextField`/`TextEditor` và thông tin trợ giúp/validation ở gần, có thể dùng accessibility label/hint phù hợp.

### 15.2. Android Compose: TextField có lỗi

~~~kotlin
@Composable
fun NoteInput(
    text: String,
    error: String?,
    onTextChange: (String) -> Unit
) {
    OutlinedTextField(
        value = text,
        onValueChange = onTextChange,
        label = { Text("Ghi chú") },
        isError = error != null,
        supportingText = {
            if (error != null) {
                Text(error)
            } else {
                Text("Nhập mô tả ngắn cho phiếu")
            }
        },
        modifier = Modifier.fillMaxWidth()
    )
}
~~~

Thư viện Material có thể cung cấp semantics nhất định cho `isError`, nhưng **không giả định TalkBack tự nối chính xác mọi lỗi supportingText tới field** trong mọi phiên bản. Kiểm tra bằng thực tế: người dùng có nghe tên field, nội dung, lỗi và hướng sửa khi focus không? Nếu cần bổ sung `error(...)` semantics hoặc `stateDescription`, làm có chọn lọc và không gây duplicate speech.

**Quy tắc validation:** field có thể được đánh dấu lỗi ở UI, nhưng domain/backend vẫn phải xác minh dữ liệu trước khi lưu/gửi; accessible error không thay business validation.

### 15.3. SwiftUI: TextField và nhãn lỗi riêng

~~~swift
import SwiftUI

struct NoteInput: View {
    @Binding var note: String
    let error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            TextField("Ghi chú", text: $note, axis: .vertical)
                .textFieldStyle(.roundedBorder)
                .accessibilityIdentifier("draft.note")

            if let error {
                Text(error)
                    .foregroundStyle(.red)
                    .accessibilityLabel(
                        "Lỗi ghi chú: \(error)"
                    )
            } else {
                Text("Nhập mô tả ngắn cho phiếu")
                    .font(.footnote)
            }
        }
        .accessibilityElement(children: .contain)
    }
}
~~~

Đoạn này cần SwiftUI phiên bản hỗ trợ `TextField(..., axis:)` theo deployment target và toolchain của dự án; nếu app hỗ trợ iOS cũ, chọn UI input API tương thích. Chúng ta giữ field và error **riêng biệt**, không gộp chúng thành một node khiến người dùng không thể chỉnh text. Test bằng VoiceOver xem field và lỗi có được đọc theo trình tự phù hợp hay không.

### 15.4. Lỗi không chỉ là màu

Không chỉ đổi viền TextField sang đỏ hoặc hiển thị dấu chấm than. Người dùng mù màu, screen reader hoặc đang dùng chế độ contrast cao phải có thông điệp rõ. Trạng thái “Chưa lưu” và “Đã lưu ngoại tuyến” phải có nhãn, không chỉ phân biệt bằng màu xanh/đỏ.

## 16. Thứ tự đọc với responsive layout, tablet và đa cửa sổ

Một form trên điện thoại thường là một cột, nhưng có thể chuyển thành hai cột trên tablet/iPad. Giao diện trực quan có thể hiển thị:

~~~text
+----------------------+----------------------+
| Danh sách phiếu       | Chi tiết phiếu        |
| F-204                 | Tiêu đề: F-204       |
| F-205                 | Trạng thái: Pending  |
| F-206                 | Nút Lưu              |
+----------------------+----------------------+
~~~

Với trình đọc màn hình, cần quyết định:

- Có nên đọc hết danh sách rồi chuyển sang chi tiết?
- Khi người dùng chọn F-205, điểm đọc có nên chuyển sang tiêu đề chi tiết F-205?
- Nếu danh sách thay đổi vì sync, có giữ focus của item hiện tại không?
- Khi cửa sổ bị thu nhỏ về một cột, việc chuyển layout có phá thứ tự đọc không?

**Chọn thứ tự theo cấu trúc thông tin và tác vụ**, không theo vị trí pixel cứng.

### 16.1. Android

Có thể dùng `isTraversalGroup` cho vùng danh sách/chi tiết, `heading()` ở tiêu đề pane và, khi thật sự cần, `traversalIndex` cho một vài phần tử. Với Navigation Rail/Drawer hoặc list-detail adaptive layout, giữ semantics của top-level navigation và detail actions rõ.

Tránh tạo hàng trăm traversalIndex tĩnh cho LazyColumn; khi scroll/reorder, index cố định khó duy trì và có thể tạo thứ tự không mong muốn. **Test TalkBack khi chuyển từ điện thoại sang màn hình rộng và khi đổi kích thước cửa sổ**.

### 16.2. iOS

Dùng `.accessibilityElement(children: .contain)` cho các pane có nhiều controls, traits heading cho các section. `.accessibilitySortPriority` là công cụ hỗ trợ có giới hạn, không phải cơ chế global; nếu UIKit cần thứ tự tường minh trong container, xem `accessibilityElements`.

Trong iPad multiwindow, mỗi scene có thể có route và focus khác nhau. Một event đổi phiếu trong cửa sổ A **không nên tự giành accessibility focus** của người dùng đang thao tác ở cửa sổ B.

### 16.3. Hướng viết RTL và ngôn ngữ

Khi giao diện có hỗ trợ ngôn ngữ viết phải-sang-trái, thứ tự đọc và vị trí icon có thể thay đổi. **Không hardcode “cột trái luôn đọc trước cột phải”** như một quy luật cho mọi locale. Tiếng Việt có dấu và nhiều nhãn dài cũng cần test, đặc biệt trong bottom navigation, toolbar và sheet nhỏ.

## 17. Tab, danh sách, badge và modal trong app thực

### 17.1. Tab phải có tên, trạng thái chọn và ngữ cảnh

Với ba tab Bản nháp, Đồng bộ, Tài khoản:

- Mỗi tab cần accessible name phân biệt.
- Trạng thái selected phải được framework cung cấp hoặc bổ sung chính xác.
- Nếu có badge `3` ở tab Đồng bộ, người dùng cần hiểu **3 gì**: “3 phiếu đang chờ đồng bộ”, không chỉ “3”.
- Nếu tab bị disable do thiếu quyền, diễn giải nguyên nhân qua UI state; không dùng màu nhạt làm tín hiệu duy nhất.
- Khi chuyển tab, tránh tự reset accessibility focus của tab còn lại nếu user chưa rời context.

Android `NavigationBarItem` và iOS `TabView`/`UITabBarItem` thường cung cấp role/selected semantics. **Ưu tiên control chuẩn trước khi tự vẽ tab bằng Row/HStack có icon**. Với custom tab bar, cần tự đáp ứng action, state, keyboard/switch navigation và layout.

### 17.2. List item có nhiều nút

Một thẻ có menu “Tùy chọn”, checkbox chọn nhiều và click mở chi tiết **không được gộp thành một nút duy nhất** nếu người dùng cần thao tác độc lập.

Hai phương án:

1. **Các control riêng, nhãn theo đối tượng:** “Chọn phiếu F-204”, “Mở chi tiết phiếu F-204”, “Tùy chọn phiếu F-204”. Thứ tự đọc có thể dài hơn nhưng rõ.
2. **Primary action + custom accessibility actions:** thẻ mở chi tiết và các hành động phụ xuất hiện trong menu hành động có nhãn; cần có cách thao tác tương đương cho người dùng không dùng screen reader.

Đừng dùng custom actions như cách giấu chức năng khỏi mọi người và chỉ vô tình hiển thị cho một nhóm người dùng.

### 17.3. Badge và progress

Một progress indicator tùy biến phải cho biết:

- tác vụ đang diễn ra là gì;
- phần trăm/số lượng nếu có ý nghĩa;
- trạng thái chờ (offline, waiting for auth) khác trạng thái đang upload;
- thời điểm hoàn thành và kết quả lỗi, không chỉ animation kết thúc.

Trên Android, `ProgressIndicator` chuẩn cung cấp semantics về progress trong nhiều trường hợp; với canvas tùy biến phải cung cấp value/`ProgressBarRangeInfo` khi cần. Trên iOS, `ProgressView` chuẩn có accessible value; nếu render bằng custom shapes, cung cấp label/value và đừng announce mỗi thay đổi 1%.

## 18. Ảnh, camera, quyền truy cập và dữ liệu nhạy cảm

### 18.1. Ảnh trang trí và ảnh mang ý nghĩa

| Ảnh | Cách mô tả |
| --- | --- |
| Icon check cạnh chữ “Đã lưu” | Ẩn icon khỏi cây; Text giữ ý nghĩa |
| Avatar lặp bên cạnh tên người đã có | Thường có thể ẩn nếu không có ý nghĩa thêm |
| Ảnh nhà kho phục vụ khảo sát | Alt text/mô tả ngắn đúng nội dung hoặc nhãn do user cung cấp |
| QR code chứa một hành động | Mô tả mục đích và đường thực hiện tương đương; không chỉ “QR code” |
| Ảnh lỗi tải không thành công | Trạng thái “Không tải được ảnh” và cách thử lại nếu có |
| Video hướng dẫn | Nhãn cho play/pause; phụ đề/transcript theo nội dung |

Không suy diễn dữ liệu nhạy cảm từ ảnh rồi đưa vào semantics nếu không được xác nhận. **Accessibility label cũng có thể xuất hiện trong log, cây debug và công cụ hỗ trợ**, nên tuân thủ chính sách dữ liệu của ứng dụng.

### 18.2. Camera/Location permission

Một nút “Mở camera” cần nhãn rõ. Khi người dùng bị từ chối quyền:

~~~text
Heading: Không thể mở camera
Message: Ứng dụng cần quyền camera để chụp ảnh hiện trường.
Action 1: Mở Cài đặt
Action 2: Chọn ảnh có sẵn
Action 3: Hủy
~~~

- Adapter native kiểm tra permission thật, không tin trạng thái Boolean cached từ Preview.
- Không dùng một dialog tự tạo để giả “đã cấp quyền”.
- Khi trở lại từ Settings, cập nhật UI state và accessible label/value.
- Không giữ camera session/observer chạy khi modal bị dismiss hoặc scene/background không còn đủ điều kiện.
- Không ép user cấp quyền nếu có fallback phù hợp; hướng dẫn trong UI phải mô tả đúng chức năng.

### 18.3. Background sync và accessibility

Đồng bộ nền có thể hoàn tất khi người dùng đang ở màn hình khác. Không được tự giành focus trên toàn app chỉ vì một job kết thúc. Có thể cập nhật badge và trạng thái trong repository; khi người dùng mở tab Đồng bộ, TalkBack/VoiceOver có thể đọc “Đã đồng bộ 5 phiếu”. Một announcement ngắn có thể hợp lý nếu kết quả rất quan trọng và app đang foreground, nhưng nên có policy tránh spam.

**Phân biệt “đã lưu ngoại tuyến” với “đã gửi server”** trong mọi trạng thái accessible. Đây là vấn đề tính đúng nghiệp vụ, không chỉ ngữ nghĩa UI.

## 19. Quy trình kiểm thử thủ công với TalkBack trên Android

Không chỉ dựa vào ảnh Preview hoặc một accessibility test report. Người học cần **bật TalkBack thật** trên emulator/thiết bị thử nghiệm và đi qua luồng chính.

### 19.1. Chuẩn bị

1. Dùng thiết bị hoặc emulator có TalkBack tương ứng; có thể bật trong **Settings → Accessibility → TalkBack** (tên menu thay đổi tùy nhà sản xuất/OS).
2. Chọn ngôn ngữ đọc phù hợp khi có giọng tiếng Việt; nếu thiếu voice/language support, ghi nhận điều kiện test thay vì suy đoán.
3. Mở bản build thử trong môi trường không chứa dữ liệu sản xuất thật.
4. Chuẩn bị các state: bản nháp Pending, Synced, permission denied, một danh sách dài và modal xác nhận.
5. Ghi nhận OS, phiên bản TalkBack, kích thước màn hình, font scale và cấu hình accessibility.

### 19.2. Kịch bản kiểm tra đọc từng phần tử

Bắt đầu từ màn hình Bản nháp:

- Swipe tới từng focusable element và ghi lại **thứ tự TalkBack thực tế đọc**.
- Kiểm tra heading “Bản nháp” có thể truy cập qua navigation controls phù hợp.
- Với thẻ F-204, nghe được ID/ngữ cảnh và trạng thái Pending.
- Nút icon-only “Tùy chọn” có label đủ phân biệt so với các thẻ khác.
- Một icon trang trí không trở thành một lần dừng vô ích.
- Chạm kích hoạt node có thể click thật, không chỉ có role Button giả.
- Mở modal, kiểm tra điểm đọc nằm trong dialog và Back/dismiss hoạt động.
- Đóng modal, kiểm tra có trở lại ngữ cảnh trước hợp lý.
- Chuyển tab, đảm bảo TalkBack đọc tên tab và trạng thái đã chọn.

### 19.3. Kiểm tra tree qua công cụ

Có thể dùng **Android Accessibility Scanner** hoặc công cụ kiểm tra accessibility trong Android Studio khi phiên bản có hỗ trợ, kết hợp Compose semantics tree từ UI testing. Những công cụ này giúp chỉ ra label thiếu, target quá nhỏ hoặc cấu trúc vấn đề; **không chứng minh thứ tự đọc đúng về mặt ngữ nghĩa**. Tốt nhất ghi lại danh sách focus theo swipe và kết quả speech của một thiết bị thật.

**Không test chỉ với touch bình thường** rồi đánh dấu “TalkBack PASS”; screen reader dùng focus và gesture khác nhau.

## 20. Quy trình kiểm thử với VoiceOver trên iOS

VoiceOver có cách đọc và rotor riêng; không áp nguyên tên thuộc tính Android vào SwiftUI.

### 20.1. Chuẩn bị

1. Trên iPhone/iPad thử nghiệm, bật VoiceOver trong **Settings → Accessibility → VoiceOver** (tên menu theo locale/OS).
2. Mở màn hình chứa F-204, tab Đồng bộ và modal chỉnh sửa.
3. Ghi nhận phiên bản iOS/iPadOS, thiết bị, giọng đọc/locale, Dynamic Type và chế độ bố cục.
4. Mở **Accessibility Inspector** trong bộ công cụ Xcode/macOS khi cần kiểm tra cây, label, value, traits và thứ tự/hit targets.

### 20.2. Kịch bản đọc

- Swipe Next/Previous để xác minh trình tự các phần tử.
- Dùng rotor để điều hướng theo heading khi có; tiêu đề thật mới có header traits.
- Kiểm tra Button đọc label/trait, Toggle đọc giá trị bật/tắt; không có mô tả lặp.
- Ảnh trang trí không bị đọc; ảnh quan trọng có alt/label hữu ích.
- Trong sheet, các action Save/Cancel dễ tìm và form error được đọc.
- Sau dismiss/đổi tab, điểm đọc hợp lý, không tự nhảy về đầu mọi lần state thay đổi.
- Trạng thái sync chỉ thông báo khi có ý nghĩa; không đọc từng phần trăm liên tục.
- Trên iPad, thử Split View/multiwindow: VoiceOver không bị chuyển focus giữa hai scene vì state update không liên quan.

**Accessibility Inspector là công cụ kiểm tra**, còn việc người dùng thật nghe, duyệt và kích hoạt element vẫn cần test trên VoiceOver.


### 20.3. Accessibility và keyboard không thay thế nhau

Một app có thể có VoiceOver label tốt nhưng không điều khiển được bằng bàn phím hoặc Switch Control. Kiểm thử bổ sung điều hướng focus/keyboard, kích thước hit target và phương thức activate khác khi có người dùng mục tiêu. Việc đạt một test chỉ cho TalkBack/VoiceOver **không đồng nghĩa toàn bộ accessibility đã hoàn chỉnh**.

## 21. Unit/UI test semantics trên Android Compose

Với semantics, test tự động giúp phát hiện label bị mất hoặc role/action bị thay đổi trong refactor. Tuy nhiên, không nên coi một assertion trên cây Compose là bằng chứng thứ tự speech thực tế.

### 21.1. Assert label và click action

Ví dụ test cho `DraftOptionsButton` ở mục 4:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class DraftAccessibilityTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun optionsButtonHasMeaningfulLabelAndAction() {
        composeRule.setContent {
            DraftOptionsButton(
                draftId = "F-204",
                onOpenOptions = {}
            )
        }

        composeRule
            .onNodeWithContentDescription(
                "Tùy chọn phiếu F-204"
            )
            .assertExists()
            .assertHasClickAction()
    }

    @Test
    fun iconOnlyButtonCanBeActivated() {
        var clicked = 0

        composeRule.setContent {
            DraftOptionsButton(
                draftId = "F-204",
                onOpenOptions = { clicked += 1 }
            )
        }

        composeRule
            .onNodeWithContentDescription(
                "Tùy chọn phiếu F-204"
            )
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, clicked)
        }
    }
}
~~~

Cần AndroidJUnit4, Compose UI Testing và các imports phù hợp. Test giả định `DraftOptionsButton` được xây như ví dụ trước; nếu cách merge semantics khiến node có accessible name khác, hãy xem cây thực tế và sửa **thiết kế semantics hoặc matcher có chủ đích**, không chỉ dùng `useUnmergedTree` để che lỗi label.

### 21.2. Inspect merged/unmerged tree

~~~kotlin
@Test
fun inspectSemanticsTree() {
    composeRule.setContent {
        DraftCard(
            draftId = "F-204",
            noteSummary = "Ghi chú thử",
            isPending = true,
            onOpen = {}
        )
    }

    composeRule
        .onRoot(useUnmergedTree = true)
        .printToLog("DraftSemantics")
}
~~~

Đoạn này là test **chẩn đoán** khi đang phát triển, không có assertion về pass/fail. Merged tree có thể mô tả trải nghiệm node tương tác mà TalkBack tiếp cận; unmerged tree giúp thấy child có text/semantics nào. Cách render cuối của accessibility service vẫn có thể khác, nên **kết hợp chạy TalkBack**.

### 21.3. Test thứ tự và state

Có thể viết instrumentation test để assert những semantics properties như `StateDescription`, heading và hierarchy, nhưng nên tránh test quá chặt vào vị trí index tùy phiên bản Compose. Một thay đổi hợp lệ trong grouping có thể thay node tree nhưng vẫn cải thiện trải nghiệm.

Với màn hình nhiều cột, tạo **bản ghi thứ tự điều hướng bằng TalkBack thủ công**, rồi chạy test regression trên thiết bị/emulator đại diện. Test tự động nên kiểm tra:

- Không có 10 nút “Tùy chọn” không phân biệt.
- Những nút chính có click action và tên đúng.
- Trạng thái bật/tắt hoặc pending/synced không bị thiếu.
- Heading có semantics hợp lệ.
- Nội dung ẩn trang trí không trở thành focus stop.
- Modal không để child actions ngoài modal hoạt động ngoài ý muốn.

### 21.4. Kiểm tra chuỗi bản địa hóa

Thay literal tiếng Việt bằng `stringResource` và `pluralStringResource` khi triển khai thực tế. Số lượng `1 phiếu` và `5 phiếu` phải được diễn đạt có ngữ pháp, không đơn giản ghép text sai khi đổi locale. Test thêm chuỗi dài, tên phiếu có dấu/emoji và trường hợp giá trị trống.

## 22. UI test và kiểm tra accessibility trên iOS

XCUITest giúp xác minh accessible identifier, label và hành động, nhưng không trực tiếp chứng minh VoiceOver sẽ đọc toàn bộ flow theo thứ tự phù hợp.

### 22.1. Assert label và enabled state

~~~swift
import XCTest

final class DraftAccessibilityUITests: XCTestCase {
    func testOptionsButtonIsLabeled() {
        let app = XCUIApplication()

        app.launchArguments = [
            "-ui-testing",
            "-fixture",
            "draft-F204-pending"
        ]
        app.launch()

        let options = app.buttons["draft.options"]
        XCTAssertTrue(
            options.waitForExistence(timeout: 5)
        )
        XCTAssertEqual(
            options.label,
            "Tùy chọn phiếu F-204"
        )
    }

    func testSaveDisabledWhileSaving() {
        let app = XCUIApplication()

        app.launchArguments = [
            "-ui-testing",
            "-fixture",
            "draft-F204-saving"
        ]
        app.launch()

        let save = app.buttons["draft.save"]
        XCTAssertTrue(
            save.waitForExistence(timeout: 5)
        )
        XCTAssertFalse(save.isEnabled)
    }
}
~~~

**Các launch arguments và identifiers trên là hợp đồng test của ứng dụng**, không phải thứ Xcode tự tạo. Production code/test target phải inject state fixture một cách an toàn; đừng đưa bypass authentication hay dữ liệu người dùng thật vào binary phát hành.

Các `accessibilityIdentifier` cần ổn định để UI test tìm element, nhưng **không được biến thành label mà VoiceOver đọc**. Với thẻ nhiều phiếu, identifier có thể dùng token thử ngắn ổn định; tránh lộ ID nhạy cảm hoặc thông tin tài khoản qua log/screenshot test.

### 22.2. Kiểm tra cây trong Accessibility Inspector

Trong Xcode Accessibility Inspector, xem:

- Accessible label, value, hint và traits của các phần tử quan trọng.
- Các node trang trí có bị lặp không.
- Heading có được đánh dấu đúng không.
- Các button trong card có thể truy cập riêng nếu UX yêu cầu.
- Modal có cấu trúc/phạm vi focus phù hợp.
- Các cập nhật động có tạo trạng thái hợp lệ và không spam.
- Thứ tự đọc theo màn hình/OS đang dùng.

**Cảnh báo:** snapshot của tree không thay hành trình VoiceOver. Nếu có lỗi thứ tự đọc, có thể cần thay hierarchy, container hoặc sort priority, rồi chạy lại bằng cử chỉ VoiceOver.

### 22.3. Test trên nhiều phiên bản OS và kiểu bố cục

iOS SDK, SwiftUI và VoiceOver có thể thay đổi cách tạo accessibility tree theo bản hệ điều hành. Nên thử ít nhất bản iOS thấp nhất mà app cam kết hỗ trợ, các bản có thay đổi UI quan trọng và bản OS/thiết bị đại diện tại thời điểm phát hành. Với iPad, thử cả giao diện nhiều cột và một cột khi thu nhỏ cửa sổ.

## 23. Tình huống xuyên suốt: phiếu F-204, camera và đồng bộ ngoại tuyến

**Bối cảnh:** ứng dụng khảo sát `FieldNotes` có màn hình danh sách Bản nháp. Nhân viên dùng TalkBack hoặc VoiceOver muốn mở **F-204**, thêm ảnh, lưu và theo dõi đồng bộ. Đây là **dữ liệu giả dùng cho học tập**, không phải nghiệp vụ thực hoặc dữ liệu từ người dùng.

### 23.1. Yêu cầu UI và ngữ nghĩa

Trạng thái ban đầu:

~~~text
Tab: Bản nháp (đã chọn)
Heading: Phiếu hiện trường
Card:
  ID: F-204
  Note: "Ảnh vị trí đầu ca"
  Sync: Chờ đồng bộ
  Main action: Mở chi tiết
  Secondary action: Tùy chọn phiếu F-204
Badge:
  3 phiếu chờ đồng bộ
~~~

Một lời đọc mong muốn theo thứ tự hợp lý:

~~~text
1. “Bản nháp, tab đã chọn”
2. “Phiếu hiện trường, tiêu đề”
3. “Phiếu F-204, Ảnh vị trí đầu ca, Chờ đồng bộ, nút”
4. “Tùy chọn phiếu F-204, nút”
5. “Phiếu F-205, ...”
6. “Đồng bộ, 3 phiếu chờ, tab”
7. “Tài khoản, tab”
~~~

Thứ tự/giọng đọc cụ thể là **mục tiêu trải nghiệm**, không phải câu khẳng định nguyên văn TalkBack/VoiceOver luôn đọc như vậy. Thực tế có thể tự thêm role, trait, hướng dẫn kích hoạt và trạng thái selected theo platform.

### 23.2. Luồng mở chi tiết và thêm ảnh

1. Người dùng focus thẻ F-204 và kích hoạt.
2. Router push chi tiết; điểm đọc tiếp cận heading “Chi tiết phiếu F-204”.
3. Người dùng tới nút “Thêm ảnh”.
4. System picker hoặc modal nguồn ảnh mở; nội dung dưới modal không bị thao tác ngoài ý muốn.
5. Nếu permission bị từ chối, màn hình có message rõ và hành động hợp lệ, không chỉ icon màu đỏ.
6. Sau chọn ảnh, app lưu tệp/bản sao phù hợp quyền và cập nhật UI state.
7. Ảnh đã lưu có nhãn “Ảnh hiện trường 1, ...”, nút “Xóa ảnh 1” có tên phân biệt.
8. Khi đóng modal, focus trở lại vùng hợp lý, không phát lại toàn bộ màn hình.

**Ranh giới quan trọng:** label một ảnh trong UI không xác nhận file đã tồn tại bền vững. Repository phải bảo đảm tệp có thể đọc lại sau process death, còn UI state chỉ phản ánh kết quả đã được commit.

### 23.3. Luồng lưu ngoại tuyến

- Người dùng nhấn Lưu.
- UI chuyển “Đang lưu”; button không cho gửi nhiều lần.
- Repository commit phiếu và đánh dấu `PENDING`.
- UI trả thông báo đúng: **“Đã lưu ngoại tuyến, chờ đồng bộ”**.
- Khi server xác nhận, `SYNCED` được lưu rồi UI cập nhật; nếu màn hình đang phù hợp, cân nhắc một announcement ngắn không ngắt lời.
- Nếu user chuyển tab hoặc app process bị thu hồi, trạng thái nghiệp vụ vẫn phải đọc lại từ storage, không dựa vào label được lưu trong RAM.

### 23.4. Logout và quyền

Nếu user A đã mở F-204 rồi logout và B login:

1. Dọn/sanitize route và accessibility state chứa dữ liệu A.
2. Không để UI cũ tiếp tục phát nội dung của A trong background announcements.
3. Truy vấn theo account hiện hành và backend authorize.
4. Nếu B không có quyền với F-204, hiển thị AuthRequired/NotFound theo chính sách thay vì đọc nội dung cache A.
5. Không cho thẻ dù có label “Mở F-204” trở thành đường bypass authorization.

### 23.5. Ma trận chấp nhận

| Trường hợp | Bằng chứng |
| --- | --- |
| Màn hình danh sách | Heading, card, nút secondary và tab có nhãn đúng |
| F-204 Pending | Nghe “Chờ đồng bộ”, không nói “Đã đồng bộ” |
| Nút icon-only | Có tên hành động/đối tượng, có action thật |
| Icon trang trí | Không trở thành điểm dừng thừa |
| Mở modal | Focus và phạm vi duyệt phù hợp, có Hủy/Lưu |
| Permission denied | Có label lỗi và lựa chọn khắc phục |
| Lưu offline | Thông báo sau commit, không báo quá sớm |
| Background sync | Không giành focus khi người dùng đang ở tab khác |
| Process death | Khôi phục nội dung từ persistent store và accessible state đúng |
| Account switch | Không có lời đọc/preview dữ liệu account A cho B |
| Font lớn/màn hình rộng | Thứ tự và vùng kích hoạt vẫn dễ dùng |
| Test automation | Assert semantics/labels + kiểm thử thực tế bằng screen reader |

## 24. Lỗi phổ biến và cách sửa

| Sai lầm | Tác động tới người dùng | Cách sửa |
| --- | --- | --- |
| `Icon(contentDescription = "icon")` cho mọi icon | TalkBack đọc nhiều điểm dừng vô nghĩa | Icon trang trí đặt `null`; icon-only button có label hành động |
| Nút ba chấm chỉ tên “More” ở 50 hàng | Không biết nút thuộc phiếu nào | “Tùy chọn phiếu F-204” |
| UI chỉ đổi màu xanh/đỏ khi sync | Người dùng không biết trạng thái | Text/stateDescription/accessibilityValue rõ |
| Nhãn parent và child lặp nhau | Nghe cùng thông tin nhiều lần | Kiểm tra merge, bỏ mô tả trùng |
| Dùng `clearAndSetSemantics` trên form | TextField và button con biến mất khỏi tree | Chỉ thay semantics cho graphic không có action, hoặc cấu trúc lại nhóm |
| Đánh dấu mọi Text in đậm là heading | Navigation theo heading vô nghĩa | Heading chỉ cho cấu trúc thực |
| Modifier `role = Button` mà không có click | Người dùng nghe “nút” nhưng không kích hoạt được | Dùng control/click semantics thật |
| Thứ tự dựa trên index toàn màn hình | Reflow thành hai cột làm order sai | Ưu tiên hierarchy, traversal groups có chủ đích |
| VoiceOver `.ignore` che Button con | Mất action quan trọng | Dùng `.contain` hoặc tách control |
| `accessibilitySortPriority` đặt khắp app | Hành vi khó dự đoán khi container đổi | Sắp xếp tự nhiên, priority chỉ nơi thật cần |
| Modal custom chỉ vẽ lớp nền mờ | Screen reader vẫn chạm control phía dưới | Modal semantics/focus theo platform; test thực tế |
| Focus reset mỗi recomposition | Người dùng không đọc tiếp được | Chỉ chuyển focus ở sự kiện điều hướng có chủ đích |
| Live region báo mỗi 1% | Ngắt lời liên tục | Throttle, báo milestone hoặc kết quả cuối |
| Error chỉ là dấu chấm than | Người dùng không biết lỗi gì | Error text và hành động rõ |
| Placeholder là nhãn duy nhất của field | Khó nhớ mục đích sau khi nhập | Label cố định và liên kết với input |
| Badge “3” không có bối cảnh | Không biết số 3 có nghĩa gì | “3 phiếu chờ đồng bộ” |
| App dùng role/label của state cũ sau logout | Có thể đọc dữ liệu account trước | Clear/sanitize state; session-aware repository |
| Screenshot test đẹp là coi accessibility PASS | Không phát hiện order/action/focus sai | Manual TalkBack/VoiceOver + UI semantics tests |
| Chỉ test một phiên bản OS | Semantics khác ở OS/device khác có thể bị bỏ sót | Test minimum OS và các cấu hình đại diện |
| Identifier test chứa email/token | Có thể rò thông tin qua logs | ID không nhạy cảm, fixture giả |
| Nhãn “Đã lưu” khi DB đang ghi | Tạo cam kết sai cho người dùng | Chỉ cập nhật sau commit |
| Ảnh preview không có mô tả | Người dùng không hiểu thông tin khảo sát | Alt text phù hợp hoặc mô tả nhập bởi user |

## 25. Bài tập thực hành

### Bài A — Phân loại name, role, value, hint

Có một thẻ `F-204` với dòng “Chờ đồng bộ” và một nút mở chi tiết. Hãy thiết kế accessible name, role, value và hint sao cho không lặp mô tả “nút”. Nêu cách khác nếu toàn bộ thẻ có thêm nút Xóa riêng.

### Bài B — Compose semantics

Một Row gồm `Icon(check)`, `Text("Đã lưu offline")` và `Button("Mở")`; developer đặt `clearAndSetSemantics { contentDescription = "Đã lưu" }` lên Row. Vì sao không hợp lý? Sửa grouping và action bằng API Compose.

### Bài C — Thứ tự đọc hai cột

Trên tablet, form có hai cột; TalkBack đọc nhãn của cột trái, nhảy sang cột phải rồi mới quay lại ô nhập bên trái. Đề xuất cách sửa hierarchy/grouping trước khi dùng `traversalIndex`. Cần test những kích thước/locale nào?

### Bài D — SwiftUI grouping

Một VStack có nút “Mở chi tiết”, nút “Tùy chọn” và dòng “Chờ đồng bộ”. Developer đặt `.accessibilityElement(children: .ignore)` lên toàn VStack nhưng chỉ khai báo một label “Phiếu F-204”. Người dùng VoiceOver mất gì? Khi nào `.contain` hoặc `.combine` thích hợp hơn?

### Bài E — Dynamic announcement

Một sync job cập nhật tiến độ mỗi giây từ 1 đến 100%. Khi nào nên thông báo TalkBack/VoiceOver? Vì sao không đặt `UIAccessibility.post(.announcement, ...)` trong SwiftUI `body` hay Compose live region trên text cập nhật từng phần trăm?

### Bài F — Form và lỗi

Một form tạo phiếu có TextField ghi chú, message “Bắt buộc nhập ghi chú” chỉ được tô đỏ, và nút Lưu. Hãy thiết kế trình tự đọc từ label tới input, help/error, action; đề xuất cách focus khi user submit lỗi.

### Bài G — Modal Camera

Khi mở sheet chọn nguồn ảnh, VoiceOver vẫn duyệt được nút “Xóa phiếu” phía dưới. Hãy nêu rủi ro, cách dùng modal native hoặc nhóm accessibility đúng, cùng cách test focus sau dismiss. Nếu permission bị từ chối thì UI cần phát nội dung gì?

### Bài H — Kiểm thử và nghiệp vụ

Preview/TalkBack đọc “Đã đồng bộ F-204”, nhưng backend chưa xác nhận, database còn `PENDING`. Đây là lỗi accessibility hay nghiệp vụ? Nêu các test ở từng tầng để tránh lỗi tái diễn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Name “Phiếu F-204”, value “Chờ đồng bộ”, role Button, hint “Mở chi tiết” nếu cần. Nếu có nút Xóa riêng, không gộp làm mất action; cung cấp label “Xóa phiếu F-204”.
- **B:** `clearAndSetSemantics` xóa action/role con, làm mất nút Mở. Icon check trang trí `contentDescription=null`, Text giữ “Đã lưu offline”, Button giữ hành động; group thông tin nhưng không ẩn child actions.
- **C:** Tổ chức label–field thành nhóm/cột logic, source order có ý nghĩa. Chỉ dùng `isTraversalGroup`/`traversalIndex` khi hierarchy vẫn chưa đáp ứng. Test phone/tablet, portrait/landscape, font scale lớn và locale có RTL nếu hỗ trợ.
- **D:** Hai button bị ẩn khỏi accessibility tree. `.contain` giữ nhiều action riêng; `.combine` phù hợp với nhóm chỉ cần đọc thông tin như một node, không có child actions độc lập.
- **E:** Thông báo khi lưu thành công, khi hoàn tất hoặc lỗi quan trọng, hạn chế thông báo phần trăm. State hiển thị phải vẫn đúng để có thể đọc lại. Render/body có thể chạy lặp nên announcement phải là effect được quản lý.
- **F:** Label rõ, ô nhập có giá trị, help/error đặt gần và accessible, nút Save. Sau submit, thông báo lỗi và giúp user tới field thích hợp, không chỉ đổi màu đỏ.
- **G:** Modal custom chưa cô lập phạm vi focus; có nguy cơ kích hoạt hành động phía dưới. Dùng presentation chuẩn hoặc cấu hình modal accessibility/focus đúng; sau dismiss quay lại nơi hợp lý, permission denied có text và fallback.
- **H:** Cả hai tầng cần được kiểm tra: business state sai hoặc mapping UI/semantics đã gán nhãn sai. Unit test mapper, integration test repository ack/revision, UI semantics test Pending, và device test TalkBack/VoiceOver.

</details>

## 26. Checklist review và phát hành

### 26.1. Ngữ nghĩa và hành động

- [ ] Mỗi control quan trọng có accessible name phân biệt, role/trait và action thật.
- [ ] Icon-only buttons có nhãn theo hành động và đối tượng; icon trang trí không trở thành focus stop.
- [ ] State như selected, checked, disabled, loading, pending, success/error được diễn đạt không phụ thuộc màu.
- [ ] Không bị lặp nội dung giữa parent/child, label/value/hint và OS speech.
- [ ] Gộp nhóm đúng ý nghĩa; không dùng `clearAndSetSemantics`/`.ignore` làm mất các nút con.
- [ ] Heading biểu thị cấu trúc thực, không chỉ là chữ lớn/in đậm.
- [ ] Custom control có semantic action, hit target và keyboard/switch operation phù hợp.

### 26.2. Thứ tự, focus và modal

- [ ] Swipe Next/Previous đọc theo trình tự hiểu được; ưu tiên source order trước traversal overrides.
- [ ] Compose `isTraversalGroup`/`traversalIndex` được kiểm thử thực tế trên nhiều layout.
- [ ] SwiftUI `accessibilityElement(children:)`/`accessibilitySortPriority` được dùng đúng container.
- [ ] UIKit `accessibilityElements` được cập nhật khi hierarchy thay đổi.
- [ ] Khi mở modal, nội dung nền không còn action ngoài ý muốn; focus phục hồi hợp lý sau đóng.
- [ ] Focus không bị kéo về đầu màn hình sau mỗi recomposition/state update.
- [ ] Tab/Badge/list actions được đọc với ngữ cảnh, không có hàng loạt nút “More” trùng.
- [ ] Layout phone/tablet/iPad multiwindow và font scale lớn có thứ tự đọc đúng.

### 26.3. Dữ liệu, quyền và thông báo động

- [ ] Form errors có văn bản, không chỉ màu; label luôn xác định field.
- [ ] Trạng thái “Đã lưu offline” chỉ xuất hiện sau commit; “Đã đồng bộ” chỉ sau server xác nhận.
- [ ] Announcements không spam tiến độ từng giây và không giành focus không cần thiết.
- [ ] Camera/location permission denied có message và action phục hồi hợp lệ.
- [ ] Logout/account switch không để lại accessible content của tài khoản trước.
- [ ] Không có token, email thực, GPS hoặc PII trong fixture, screenshot và log.
- [ ] Khi app/process được khôi phục, semantics được dựng lại từ state hiện hành, không phát lại event cũ.

### 26.4. Kiểm thử

- [ ] Test TalkBack trên Android và VoiceOver trên iPhone/iPad thật hoặc môi trường thử đại diện.
- [ ] Dùng Accessibility Inspector/Scanner để phát hiện vấn đề, nhưng **không chỉ dựa vào kết quả tự động**.
- [ ] Compose UI test assert semantics label và action, kết hợp kiểm tra merged/unmerged tree.
- [ ] XCUITest assert label/identifier/enable state; test VoiceOver order thủ công.
- [ ] Có kịch bản dialog, tab, form lỗi, sync động, deep link và permission revoked.
- [ ] Test locale tiếng Việt, font lớn, dark mode, màn hình nhỏ/lớn và multiwindow nếu hỗ trợ.
- [ ] Kiểm tra build Release/TestFlight hoặc cấu hình phát hành đại diện, không chỉ Preview.

## 27. Tổng kết

- **Cây UI và cây accessibility không giống nhau**: framework có thể gộp, ẩn hoặc tách node. Hãy thiết kế trải nghiệm dựa trên những gì trình đọc màn hình thực sự tiếp cận.
- **Label trả lời “đây là gì”, role/trait trả lời “nó là loại điều khiển nào”, value/state trả lời “hiện đang ra sao”, action/hint trả lời “có thể làm gì”.** Không nhồi mọi thông tin vào một `contentDescription` dài.
- **Compose** cung cấp `Modifier.semantics`, `heading()`, `stateDescription`, grouping và traversal group/index. **SwiftUI** cung cấp accessibility label/value/hint/traits, `accessibilityElement(children:)` và `accessibilitySortPriority`; Android Views/UIKit có cơ chế tương ứng.
- **Thứ tự đọc tự nhiên là ưu tiên đầu tiên**. Chỉ dùng traversal override khi cấu trúc vẫn chưa đạt, và xác minh với TalkBack/VoiceOver trên thiết bị.
- **Modal, form và thay đổi trạng thái** cần focus và thông báo vừa đủ: lỗi phải đọc được, UI không spam tiến độ, không kéo focus khỏi người dùng vô cớ.
- **Semantics phải phản ánh dữ liệu nghiệp vụ đúng**: phân biệt Pending/Synced, quyền camera, login và dữ liệu account; không được dùng accessible label để che lỗi persistence hoặc authorization.
- **Preview và UI tests là cần thiết nhưng chưa đủ**. Thành công nghĩa là người dùng có thể nghe, hiểu, duyệt và kích hoạt toàn bộ luồng chính bằng công cụ hỗ trợ thực sự.

Một giao diện mobile có accessibility tốt không chỉ “có contentDescription”. Nó trình bày **đúng đối tượng, đúng trạng thái, đúng hành động và đúng trình tự**, trên Android và iOS, kể cả khi thiết bị đổi kích thước, mạng mất, quyền bị thu hồi hay ứng dụng được tạo lại sau process death.

## Tài liệu tham khảo chính thức

- Android Developers — [Accessibility in Jetpack Compose](https://developer.android.com/develop/ui/compose/accessibility).
- Android Developers — [Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics).
- Android Developers — [Merge and clear semantics](https://developer.android.com/develop/ui/compose/accessibility/merging-clearing).
- Android Developers — [Accessibility traversal order](https://developer.android.com/develop/ui/compose/accessibility/traversal).
- Android Developers — [Testing Compose](https://developer.android.com/develop/ui/compose/testing).
- Android Developers — [Make apps more accessible](https://developer.android.com/guide/topics/ui/accessibility).
- Android Developers — [Test your app's accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing).
- Android Developers — [Label UI elements](https://developer.android.com/guide/topics/ui/accessibility/principles).
- Android Developers — [Android accessibility service](https://developer.android.com/guide/topics/ui/accessibility/service).
- Apple Developer — [Accessibility fundamentals](https://developer.apple.com/accessibility/).
- Apple Developer — [Accessibility for SwiftUI](https://developer.apple.com/documentation/swiftui/accessibility).
- Apple Developer — [Accessibility label](https://developer.apple.com/documentation/swiftui/view/accessibilitylabel(_:)).
- Apple Developer — [Accessibility value](https://developer.apple.com/documentation/swiftui/view/accessibilityvalue(_:)).
- Apple Developer — [Accessibility hint](https://developer.apple.com/documentation/swiftui/view/accessibilityhint(_:)).
- Apple Developer — [Accessibility element](https://developer.apple.com/documentation/swiftui/view/accessibilityelement(children:)).
- Apple Developer — [Accessibility sort priority](https://developer.apple.com/documentation/swiftui/view/accessibilitysortpriority(_:)).
- Apple Developer — [Accessibility focus state](https://developer.apple.com/documentation/swiftui/accessibilityfocusstate).
- Apple Developer — [UIAccessibility](https://developer.apple.com/documentation/uikit/uiaccessibility).
- Apple Developer — [Accessibility Inspector](https://developer.apple.com/documentation/accessibility/performing-accessibility-testing-for-your-app).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Human Interface Guidelines — [Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility).

