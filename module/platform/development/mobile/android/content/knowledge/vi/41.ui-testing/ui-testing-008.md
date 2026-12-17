# Kiểm tra TalkBack, cỡ chữ lớn, ngôn ngữ và bố cục thích ứng

## Mục tiêu học tập

Một màn hình **Jetpack Compose** có thể hoạt động bình thường khi người phát triển dùng tiếng Việt, font mặc định và điện thoại dạng đứng, nhưng lại không dùng được với **TalkBack**, mức chữ **200%**, bản dịch dài, bố cục **RTL** hoặc máy tính bảng. Đó là lỗi trải nghiệm thực, không phải chuyện trang trí.

Bài thuộc chương **Kiểm thử giao diện**, triển khai đúng chủ đề **“Kiểm tra TalkBack, cỡ chữ lớn, ngôn ngữ và bố cục thích ứng”** trong chương trình **ANDROID_APPLICATION_DEVELOPMENT**. Ngữ cảnh xuyên suốt là ứng dụng ghi chú Android dùng **Kotlin + Jetpack Compose**, có màn hình danh sách/biên tập ghi chú, **ViewModel + StateFlow**, dữ liệu **Room**, và trạng thái đồng bộ ngoại tuyến qua **WorkManager**. Bài tập trung vào kiểm thử UI và khả năng tiếp cận; các phần backend, phát hành Google Play được nhắc tới khi tác động đến hành vi người dùng nhưng không thay thế kiểm thử riêng.

Sau bài, bạn có thể:

1. Phân biệt **khả năng tiếp cận (accessibility)** với chỉ kiểm tra màu sắc và screenshot.
2. Dùng **TalkBack** để kiểm tên, vai trò, trạng thái, thứ tự duyệt, nhóm nội dung, thao tác và phản hồi sau một hành động.
3. Thiết kế **Compose semantics** đúng cho nút, hàng ghi chú, checkbox, trạng thái lưu/đồng bộ và phần tử tùy chỉnh.
4. Nhận biết sự khác nhau giữa **TalkBack accessibility focus**, **keyboard focus** và **input focus**, tránh tự ý chuyển focus gây rối.
5. Kiểm giao diện với cỡ chữ lớn, **font scaling phi tuyến trên Android 14+**, mật độ màn hình và vùng chạm tối thiểu.
6. Kiểm bản dịch **tiếng Việt, tiếng Anh, pseudolocale en-XA, ar-XB**, màn hình RTL, ngày tháng/số lượng và plural.
7. Kiểm bố cục **compact, medium, expanded**, thiết bị xoay, cửa sổ chia đôi và foldable, kể cả khi bàn phím mở.
8. Tách **local unit tests** của logic chọn layout/formatting khỏi **instrumented Compose UI tests** và **kiểm thử thủ công trên thiết bị**.
9. Tạo **ma trận kiểm thử có dữ kiện độc lập**, đưa lỗi accessibility vào tiêu chí nghiệm thu và CI.
10. Thực hành trên một màn hình ghi chú offline-first, tự đối chiếu kỳ vọng cụ thể.

> **Phạm vi ví dụ:** Các ví dụ Kotlin/Compose là đoạn minh họa để học một hợp đồng UI; khi ghép vào dự án cần imports và dependencies AndroidX tương thích, resource strings theo locale, DI/ViewModel/Room thật. Bài không giả định thiết bị hoặc tài khoản thật của người học, không thu thập vị trí hay dữ liệu cá nhân. Các ngưỡng cỡ chữ, chiều rộng và dữ liệu note trong bài thực hành là **giả định được ghi rõ**, không phải chứng nhận hỗ trợ mọi thiết bị.

## 1. Vì sao kiểm thử giao diện “bình thường” chưa đủ?

Ví dụ màn hình Notes có một danh sách ghi chú, nút dấu sao, trường nhập tiêu đề và trạng thái đồng bộ.

| Trong lúc phát triển | Tình huống người dùng khác | Lỗi dễ bị bỏ sót |
|---|---|---|
| Nhìn được icon dấu sao | TalkBack duyệt qua icon | Chỉ nghe “Button”, không biết thêm yêu thích hay bỏ yêu thích |
| Dùng font mặc định | Hệ thống đặt font 200% | Nút Lưu bị che dưới bàn phím, tiêu đề bị cắt |
| Tiếng Việt ngắn | Pseudolocale kéo dài chuỗi | Hai nút nằm chồng nhau, dialog tràn ngang |
| Điện thoại 390 dp rộng | Multi-window chỉ còn 280 dp | Form không cuộn được, nút dưới mất |
| Thiết bị LTR | RTL (ví dụ ar-XB) | Mũi tên Back sai chiều, icon và thứ tự đọc không hợp lý |
| Một Activity mới | Xoay máy/đổi kích thước cửa sổ | Focus/nháp mất hoặc mở sai ghi chú |
| Có Wi-Fi | Offline, WorkManager báo retry | Thông báo TalkBack liên tục từng lần retry |
| Bấm bằng ngón tay | Switch Access/bàn phím ngoài | Điều khiển không focus được hoặc vùng chạm quá nhỏ |

**Kiểm thử tốt không chỉ hỏi “hiển thị có đẹp không?”**, mà hỏi:

- Người dùng **nhận biết** được phần tử, trạng thái và kết quả?
- Họ có thể **thao tác** bằng những phương thức khác nhau?
- Nội dung có còn **đọc được** ở cỡ chữ và ngôn ngữ họ chọn?
- Dữ liệu, quyền và màn hình còn **đúng** khi kích thước cửa sổ thay đổi?
- Một người dùng offline có được thông báo trạng thái **hữu ích** thay vì hàng chục thông báo vô nghĩa?

### Bốn trục cần kiểm đồng thời

~~~mermaid
flowchart TD
    UI["Màn hình Notes"] --> A["TalkBack + semantics + focus"]
    UI --> B["Font scale + cỡ vùng chạm + scroll"]
    UI --> C["Localization + pseudolocale + RTL"]
    UI --> D["Window size + posture + keyboard"]
    A --> OUT["Truy cập được / hiểu được / thao tác được"]
    B --> OUT
    C --> OUT
    D --> OUT
    OUT --> TEST["Local logic + Compose instrumented + manual device"]
~~~

Một bài UI test đơn lẻ, chạy với một locale và font mặc định, **không thể chứng minh toàn bộ bốn trục**. Chúng ta kết hợp các bài test tự động có assertion rõ và buổi kiểm thử thủ công có quy trình nhất quán.

## 2. Ba lớp bằng chứng: unit, instrumented và thiết bị với TalkBack

| Bằng chứng cần có | Môi trường phù hợp | Không chứng minh được |
|---|---|---|
| Hàm chọn layout compact/expanded theo chiều rộng | **Local JUnit** | Các thành phần thật có bị tràn không |
| Hàm format ngày/số theo locale | **Local JUnit** | Android Settings tự đổi ngôn ngữ đúng không |
| Semantics của nút yêu thích có click/checked | **Compose UI test** thường ở androidTest | Giọng đọc TalkBack diễn đạt dễ hiểu với người thật |
| Nút Lưu xuất hiện và hoạt động trong screen state | **Instrumented Compose UI test** | Nút chắc chắn còn thấy với font 200% và IME mọi OEM |
| App chạy RTL trong cửa sổ nhỏ | **Instrumented screenshot/semantics + manual** | Tất cả hệ chữ và thiết bị ngoài ma trận đều đúng |
| Thứ tự swipe/focus/announcement khi TalkBack bật | **Kiểm thử TalkBack trên device/emulator** | Chính người dùng có nhu cầu tiếp cận đều thích một trải nghiệm |
| Hinge/foldable posture và multi-window | **Emulator foldable/thiết bị + resize** | Mọi thiết bị gập và mọi cấu hình phần cứng đều giống |

**Local test** chạy trên JVM host; **instrumented** chạy trong Android runtime trên emulator/thiết bị. **Robolectric** có thể hỗ trợ một số UI tests trên JVM nhưng không thay thế TalkBack và hệ điều hành thật. Bài cần cả ba mức, không gọi mọi UI test là end-to-end.

### Công cụ nên dùng

- **Compose testing APIs:** tìm node bằng text/testTag/semantics, assert enabled/disabled, click, nội dung.
- **AndroidX Test + ActivityScenario:** kiểm Activity recreate, lifecycle, config changes.
- **Accessibility Scanner:** kiểm tự động một phần nhãn, vùng chạm, contrast; không thay test người dùng.
- **TalkBack:** duyệt bằng swipe, khám phá bằng chạm, kiểm thứ tự, thông báo và thao tác.
- **UI Automator:** có thể hỗ trợ luồng ngoài ứng dụng như System Settings, nhưng dễ khác theo API/OEM.
- **Screenshot/golden tests:** bổ sung bằng chứng về bố cục, nhưng phụ thuộc cấu hình font, density, theme, locale.
- **Gradle Managed Devices:** chạy một ma trận emulator trong CI khi dự án hỗ trợ.

**Không tuyên bố một công cụ tự động có thể “chấm điểm accessibility đầy đủ”.** Một semantics tree đúng kỹ thuật vẫn có thể có nhãn khó hiểu, thứ tự sai với nội dung thực hoặc thông báo quá nhiều.

## 3. Quy trình kiểm TalkBack theo luồng người dùng thực

TalkBack là **screen reader** tích hợp trong bộ công cụ hỗ trợ tiếp cận Android trên nhiều thiết bị. Tùy máy và phiên bản Android, vị trí bật có thể nằm trong **Settings → Accessibility → TalkBack**; đường dẫn cụ thể có thể khác.

Thực hiện test trên **emulator/thiết bị thử nghiệm**, không chỉnh quyền và cài đặt thiết bị thật của người dùng khác.

### Chuẩn bị

1. Dùng tài khoản test A có ba ghi chú giả, không chứa nội dung cá nhân.
2. Mở màn hình danh sách Notes với TalkBack **tắt** để hiểu layout.
3. Bật TalkBack theo Settings của thiết bị hoặc shortcut được cấu hình.
4. Bắt đầu từ đầu màn hình, dùng thao tác **di chuyển focus từng phần tử** (thường swipe trái/phải) và **kích hoạt phần tử đang focus** (thường double tap); gesture có thể tùy cấu hình.
5. Ghi lại **đúng lời đọc**, **thứ tự focus**, **trạng thái được công bố**, **thao tác có thể thực hiện** và **kết quả sau thao tác**.
6. Kiểm lại khi một ghi chú được yêu thích, một ghi chú bị xóa, có lỗi mạng và khi từ danh sách chuyển sang editor.
7. Thử **khám phá bằng chạm** và kiểm vùng focus có tương ứng vùng có thể tương tác không.

Không chỉ “bật TalkBack, chạm thử một nút rồi tắt”. Các lỗi nghiêm trọng thường nằm ở **thứ tự điều hướng** và **phản hồi sau thay đổi trạng thái**.

### Kịch bản duyệt danh sách Notes

Dữ kiện giả:

~~~text
Màn hình: Ghi chú của tôi
note-42: "Ôn Kotlin", cập nhật hôm nay, chưa yêu thích.
note-43: "Room migration", đã yêu thích.
note-44: "WorkManager retry", đang chờ đồng bộ.
Các thao tác: Mở, Đánh dấu yêu thích, Tạo, Tìm kiếm.
~~~

Thứ tự nghe mong muốn (định hướng UX, không phải transcript bắt buộc của mọi TalkBack version):

| Thành phần | Nội dung người dùng cần nhận biết |
|---|---|
| Tiêu đề màn hình | “Ghi chú của tôi”, có vai trò heading nếu phù hợp |
| Ghi chú “Ôn Kotlin” | Tên note và khả năng **mở ghi chú** |
| Yêu thích của note-42 | “Yêu thích”, trạng thái **Chưa chọn**, có thao tác chuyển trạng thái |
| “Room migration” | Có thể mở được, không chỉ nghe số thứ tự |
| Đồng bộ của note-44 | “Chờ đồng bộ” nếu có tác động hữu ích, không lặp cả khi không đổi |
| Nút tạo | “Tạo ghi chú”, vai trò nút |
| Tìm kiếm | “Tìm ghi chú”, đúng loại trường nhập |

**Không cố ép TalkBack đọc đúng một câu dài đến từng dấu phẩy**: câu nói do Android/TalkBack/language pack tạo thêm vai trò và trạng thái. Hãy kiểm **thông tin thiết yếu có mặt, không trùng, không sai và thao tác hợp lý**.

## 4. Compose semantics: thông tin dành cho dịch vụ trợ năng

Trong Compose, mỗi Composable có thể cung cấp **semantics** để các công cụ trợ năng và UI tests hiểu vai trò, nhãn và trạng thái. UI vẽ ra màn hình nhưng TalkBack duyệt **cây semantics**, không đơn giản đọc mọi pixel thành nội dung.

Các thuộc tính/thao tác thường quan trọng:

| Semantics | Tình huống |
|---|---|
| **contentDescription** | Icon không có nhãn chữ, ảnh mang thông tin cần diễn giải |
| **role** | Button, Checkbox, Switch, Tab... cho control tùy chỉnh |
| **stateDescription** | Trạng thái tùy chỉnh khi mặc định chưa đủ rõ |
| **heading()** | Đánh dấu tiêu đề để người dùng chuyển nhanh giữa các heading |
| **liveRegion** | Thông tin mới xuất hiện mà người dùng cần biết, sử dụng tiết chế |
| **onClick / toggleable / selectable** | Hành động, selected/checked và mô tả tương tác |
| **progressBarRangeInfo** | Tiến độ có phạm vi số học |
| **paneTitle** | Nhận diện một pane hay nội dung overlay khi thích hợp |
| **mergeDescendants / clearAndSetSemantics** | Chủ động tổ chức cây semantics, cần thận trọng |

**Nguyên tắc:** ưu tiên dùng **Button, IconButton, Checkbox, Switch, TextField, NavigationBarItem...** của Material3 khi phù hợp. Chúng thường cung cấp semantics/hit target cơ bản tốt hơn một Box vẽ icon và GestureDetector tự viết. Chỉ override semantics khi có lý do cụ thể.

### Ví dụ một nút icon có nhãn rõ

~~~kotlin
@Composable
fun CreateNoteAction(
    onCreate: () -> Unit
) {
    IconButton(onClick = onCreate) {
        Icon(
            imageVector = Icons.Default.Add,
            contentDescription =
                stringResource(
                    R.string.action_create_note
                )
        )
    }
}
~~~

**res/values/strings.xml**:

~~~xml
<resources>
    <string name="action_create_note">Tạo ghi chú</string>
    <string name="action_open_note">Mở ghi chú</string>
    <string name="action_favorite_note">Yêu thích</string>
    <string name="notes_screen_title">Ghi chú của tôi</string>
</resources>
~~~

Với icon nằm trong nút **đã có Text hiển thị đủ nhãn**, thường đặt **contentDescription = null** cho Icon trang trí, tránh đọc lặp “Lưu, Lưu”. Với IconButton chỉ có icon, phải cung cấp tên hành động ở một tầng semantics thích hợp và kiểm TalkBack không đọc trùng nhãn.

**Không dùng “Icon ngôi sao 5 cánh màu vàng” làm nhãn một nút toggle** nếu điều người dùng cần là “Đánh dấu yêu thích / Bỏ yêu thích”. Mô tả hành động/trạng thái hữu ích hơn mô tả hình.

### Ví dụ heading cho tiêu đề

~~~kotlin
@Composable
fun NotesPageTitle() {
    Text(
        text = stringResource(
            R.string.notes_screen_title
        ),
        style = MaterialTheme.typography.headlineMedium,
        modifier = Modifier.semantics {
            heading()
        }
    )
}
~~~

**heading()** giúp người dùng TalkBack điều hướng bằng các heading; không đánh dấu mọi dòng chữ in đậm thành heading vì sẽ làm danh sách duyệt bị nhiễu.

## 5. Nhãn, vai trò và trạng thái của phần tử tương tác

Một nút dấu sao tùy chỉnh nên để người dùng biết **đang chọn hay chưa**, và có thể đổi bằng TalkBack, bàn phím hoặc điều khiển hỗ trợ.

Ví dụ dùng toggleable để Compose tự cung cấp trạng thái bật/tắt:

~~~kotlin
@Composable
fun FavoriteToggle(
    favorite: Boolean,
    onFavoriteChange: (Boolean) -> Unit
) {
    Row(
        modifier = Modifier
            .testTag("favorite_toggle")
            .semantics(mergeDescendants = true) {}
            .toggleable(
                value = favorite,
                role = Role.Switch,
                onValueChange = onFavoriteChange
            )
            .defaultMinSize(minHeight = 48.dp)
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(
            imageVector = if (favorite) {
                Icons.Default.Star
            } else {
                Icons.Default.StarBorder
            },
            contentDescription = null
        )

        Spacer(Modifier.width(8.dp))

        Text(
            text = stringResource(
                R.string.action_favorite_note
            )
        )
    }
}
~~~

**Bổ sung cho ví dụ:** nếu cần kiểm chính xác phạm vi 48 × 48 dp, áp dụng cả **minWidth = 48.dp** hoặc có vùng ngang đủ lớn qua nội dung. Row trên có text và padding nên thường rộng hơn 48dp, nhưng khi tùy biến giao diện cần đo **vùng chạm thật**, không chỉ đo kích thước icon. **Role.Switch** là lựa chọn phù hợp với một toggle; nếu nghiệp vụ thực sự là checkbox, dùng Role.Checkbox/Checkbox đúng semantics.

Mặc định toggleable cung cấp trạng thái checked/on/off. **Đừng tự thêm stateDescription lặp lại cùng thông tin nếu TalkBack đã đọc đúng**. Khi dùng bản dịch, nhãn và thông tin trạng thái phải cùng ngôn ngữ.

### Vì sao không tạo Row.clickable và IconButton cùng một hành động?

Nếu cả Row và nút con đều bấm để đánh dấu yêu thích nhưng cả hai đều là focusable riêng, người dùng có thể nghe cùng hành động hai lần và không biết target nào là chính. Có thể dùng **một toggleable Row** (toàn vùng là một control) **hoặc** một IconButton riêng trong hàng mở ghi chú, với ranh giới focus rõ ràng.

Nếu hàng có hành động **mở ghi chú** và **đổi yêu thích** độc lập, cần hai phần tử tương tác có nhãn khác nhau. **Không gộp cả hai action vào một node rồi làm mất khả năng tìm nút yêu thích**.

## 6. Đúng vai trò cho phần tử tùy chỉnh

Một Box chỉ được vẽ như nút có thể không tự có semantics click:

~~~kotlin
// Anti-pattern: chỉ nhận tap pointer;
// TalkBack / keyboard có thể không thấy hành động.
Box(
    modifier = Modifier
        .size(40.dp)
        .pointerInput(Unit) {
            detectTapGestures {
                onOpen()
            }
        }
) {
    Icon(
        imageVector = Icons.Default.Edit,
        contentDescription = null
    )
}
~~~

Sửa bằng thành phần có semantics và vùng chạm phù hợp:

~~~kotlin
@Composable
fun EditNoteAction(
    onOpen: () -> Unit
) {
    Box(
        modifier = Modifier
            .sizeIn(
                minWidth = 48.dp,
                minHeight = 48.dp
            )
            .clickable(
                role = Role.Button,
                onClickLabel = stringResource(
                    R.string.action_edit_note
                ),
                onClick = onOpen
            )
            .semantics {
                contentDescription = stringResource(
                    R.string.action_edit_note
                )
            },
        contentAlignment = Alignment.Center
    ) {
        Icon(
            imageVector = Icons.Default.Edit,
            contentDescription = null
        )
    }
}
~~~

Nhãn **“Sửa ghi chú”** được lấy từ stringResource để theo locale. **onClickLabel** mô tả hành động, **contentDescription** mô tả node; nếu cả hai đọc lặp không hữu ích, chọn cách gắn nhãn đơn giản hơn (ví dụ dùng IconButton). Không bổ sung nhiều thuộc tính trùng nghĩa chỉ vì có API.

**Không dùng clearAndSetSemantics bừa bãi.** Nó có thể che semantics của con, gồm label và hành động quan trọng. Nếu một card chứa nút yêu thích và xóa riêng, dùng cấu trúc semantics giữ từng action, rồi kiểm thật với TalkBack.

## 7. Nhóm thông tin và thứ tự focus

Một note card có thể có tiêu đề, ngày sửa, trạng thái sync, nút mở và nút yêu thích. Nếu tất cả 10 Text/Icon được focus riêng, người dùng cần quá nhiều thao tác swipe.

Một cấu trúc thường hợp lý:

~~~text
Note card
├─ Nút Mở: "Ôn Kotlin", "Sửa hôm nay"    [1 focus stop]
├─ Nút Yêu thích: Chưa chọn              [1 focus stop]
└─ Nút Menu thao tác khác                [1 focus stop]
~~~

Nhóm phần **mang thông tin cho cùng một hành động** có thể có semantics merge. Tuy nhiên **không tự merge cả nút mở và nút yêu thích** nếu chúng là hai hành động khác nhau.

### Thứ tự focus phụ thuộc bố cục và semantics

Compose thường suy diễn thứ tự traversal từ cấu trúc UI/semantics. Với layout adaptive phức tạp, hai pane hoặc nội dung overlay, thứ tự có thể không giống thứ tự người dùng mong đợi.

Kiểm cả hai trường hợp:

1. **TalkBack accessibility focus**: swipe qua các node có nghĩa, heading, nội dung/điều khiển, chuyển pane hợp lý.
2. **Keyboard focus**: Tab/Shift+Tab/arrow keys và Enter/Space (tùy control) chuyển đúng, focus visible và không mắc kẹt.

**Đừng nhầm TalkBack focus với focus của TextField.** Một TextField nhận input focus làm hiện bàn phím không có nghĩa TalkBack đã thông báo đủ label, và chuyển focus input cưỡng bức mỗi lần recomposition có thể khiến screen reader bị kéo về một chỗ.

Có thể dùng **FocusRequester, focusProperties, focusGroup** khi thực sự cần quản lý keyboard focus. Đối với TalkBack traversal, ưu tiên cấu trúc semantics và pane/grouping tự nhiên, chỉ can thiệp thứ tự khi đo được vấn đề cụ thể. Không thêm focusRequester cho mọi node như một “bản sửa” mặc định.

## 8. Trạng thái đồng bộ và thông báo TalkBack không gây nhiễu

Trong app Notes offline-first, **Room** giữ nguồn dữ liệu ghi chú và outbox; **WorkManager** đồng bộ khi đủ điều kiện. ViewModel có thể phơi bày trạng thái:

~~~kotlin
sealed interface NoteSyncUiState {
    data object Idle : NoteSyncUiState
    data class Pending(val count: Int) : NoteSyncUiState
    data object Syncing : NoteSyncUiState
    data object Synced : NoteSyncUiState
    data object NeedsAttention : NoteSyncUiState
}
~~~

Một phần màn hình hiển thị trạng thái:

~~~kotlin
@Composable
fun SyncStatusText(state: NoteSyncUiState) {
    val message = when (state) {
        NoteSyncUiState.Idle ->
            stringResource(R.string.sync_idle)

        is NoteSyncUiState.Pending ->
            pluralStringResource(
                R.plurals.sync_pending_notes,
                state.count,
                state.count
            )

        NoteSyncUiState.Syncing ->
            stringResource(R.string.sync_running)

        NoteSyncUiState.Synced ->
            stringResource(R.string.sync_done)

        NoteSyncUiState.NeedsAttention ->
            stringResource(R.string.sync_attention)
    }

    val urgent = state is NoteSyncUiState.NeedsAttention

    Text(
        text = message,
        modifier = Modifier.semantics {
            if (urgent) {
                liveRegion = LiveRegionMode.Polite
            }
        }
    )
}
~~~

**Ý định:** với lỗi thật sự cần hành động, có thể dùng **LiveRegionMode.Polite**. Không dùng **Assertive** cho mọi ACK/retry; tiến độ thay đổi liên tục nên được hiển thị trong UI mà không bắt TalkBack đọc từng phần trăm. Cân nhắc chỉ thông báo tổng hợp khi thành công hoặc lỗi cần xử lý.

**Live region có thể announce lại khi màn hình tái tạo**; phải kiểm trên thiết bị thật. Không đặt tên ghi chú nhạy cảm hay thông tin tài khoản vào thông báo nếu không cần, không phát lại sự kiện một lần khi Compose recompose.

### Phản hồi Save phải đúng sự thật

~~~text
Người dùng bấm "Lưu ghi chú"
→ Nút đang lưu, không thể bấm liên tiếp
→ Room ghi xong: "Đã lưu trên thiết bị" (nếu offline)
→ WorkManager đang chờ: trạng thái "Chờ đồng bộ"
→ Server ACK: "Đã đồng bộ" nếu hợp đồng toàn bộ mục đã hoàn tất
~~~

Không nói **Đã đồng bộ** khi chỉ Room commit local. TalkBack không cần nghe mỗi lần Worker retry; hãy tránh biến trạng thái background thành luồng thông báo gây ngắt quãng.

**Account boundary:** nếu response của user-A về sau khi user-B đăng nhập, không phát announcement chứa ghi chú A dưới phiên B. Tầng repository/ViewModel phải kiểm owner/scope; UI test fake StateFlow chỉ là một lớp bằng chứng.

## 9. Quy trình TalkBack thủ công có thể tái hiện

| Bước | Thao tác | Tiêu chí kiểm |
|---|---|---|
| 1 | Mở màn hình Notes, TalkBack bật | Heading và context rõ, không popup tự phát |
| 2 | Swipe duyệt từ đầu màn hình | Không có node trống hoặc nhãn lặp vô nghĩa |
| 3 | Di chuyển đến card ghi chú | Nghe tên và hành động mở |
| 4 | Di chuyển đến nút yêu thích | Nghe nhãn, trạng thái đang chọn/chưa chọn |
| 5 | Bật/tắt yêu thích | Trạng thái mới được phản hồi, không lặp ồn |
| 6 | Mở editor | Focus/context hợp lý, không nhảy nút Xóa |
| 7 | Nhập title, bấm Lưu | TextField có label, có phản hồi đang lưu |
| 8 | Tắt mạng trên emulator, lưu | Thông báo lưu local đúng, không nhận nhầm sync |
| 9 | Worker retry | Không announce mỗi attempt |
| 10 | Hiện lỗi cần xử lý | Nội dung lỗi có nghĩa, có hành động phù hợp |
| 11 | Mở rồi đóng menu | Không kẹt focus trong overlay không còn |
| 12 | Quay lại danh sách | Đúng thứ tự và dữ liệu tài khoản hiện hành |

Ngoài thao tác swipe, thử **khám phá bằng chạm** và cuộn theo gesture của bản TalkBack đang dùng. Các gesture có thể tùy phiên bản/cấu hình, vì vậy test theo kết quả chức năng chứ không ép mọi thiết bị dùng đúng một tổ hợp cử chỉ.

### Ghi lỗi có dữ kiện tái hiện

~~~text
Mã: A11Y-07
Device: Emulator Android API 35, phone portrait
Locale: vi-VN
Font scale: 160%
TalkBack: bật, ghi phiên bản trong báo cáo
Màn hình: Danh sách Notes, note-42
Bước: Swipe đến icon sao, double tap
Thực tế: chỉ đọc "Button", không báo đang yêu thích
Mong đợi: label Yêu thích và trạng thái chọn rõ
Bằng chứng: screen recording + semantics tree
~~~

Không dùng nội dung note thật hoặc token tài khoản trong video/log test.

## 10. Cỡ chữ lớn và font scaling phi tuyến

Trong Compose, dùng **sp** cho typography để tôn trọng font setting; dùng **dp** cho vùng chạm/khoảng cách. **Android 14+ hỗ trợ font scaling phi tuyến**, với mức tối đa có thể đạt khoảng **200%** tùy thiết bị: không được giả định mọi cỡ chữ đều tăng đúng cùng một hệ số theo dp.

Quy tắc:

1. Dùng **sp** và MaterialTheme typography; không ép fontScale bằng 1.
2. Không nhân cỡ chữ với fontScale lần nữa: Compose đã áp dụng.
3. Không giả định công thức sp ↔ dp tuyến tính trên Android 14+.
4. Tránh chiều cao **cố định** quanh Text quan trọng; dùng heightIn(min=...) hoặc layout lớn lên.
5. Cho text dài xuống dòng, có cơ chế cuộn và xem đầy đủ nội dung quan trọng.
6. Không ép mọi tiêu đề thành một dòng với ellipsis mà không có đường xem đầy đủ.
7. Kiểm **font + display size + keyboard**, không chỉ fontScale riêng lẻ.

Ví dụ dễ lỗi:

~~~kotlin
// Anti-pattern: 56.dp cố định và chỉ một dòng,
// sẽ cắt text ở font lớn/locale dài.
Row(
    modifier = Modifier
        .fillMaxWidth()
        .height(56.dp)
) {
    Text(
        text = longLocalizedTitle,
        style = MaterialTheme.typography.titleLarge,
        maxLines = 1
    )
}
~~~

Ví dụ có thể lớn lên:

~~~kotlin
@Composable
fun ResponsiveNoteTitle(title: String) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .padding(
                horizontal = 16.dp,
                vertical = 12.dp
            ),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.weight(1f),
            softWrap = true
        )
    }
}
~~~

heightIn chỉ đặt **chiều cao tối thiểu**, không đặt trần. Text có thể tự mở rộng theo dữ liệu. Nếu phải giới hạn số dòng để tránh danh sách quá dài, cung cấp trang chi tiết xem đầy đủ và kiểm TalkBack có đọc đúng toàn văn theo contract.

### Các mức nên thử

| Font setting | Điều cần kiểm |
|---|---|
| Mặc định (~100%) | Baseline thiết bị |
| Tăng vừa (~130%) | Label 2 dòng, nút, spacing |
| Lớn (~160%) | Form, dialog, list, trạng thái sync |
| Rất lớn (đến 200% nếu có) | Không che action/nội dung bắt buộc |
| Font lớn + display size lớn | Hai thiết lập cộng hưởng, layout vẫn dùng được |

**Tên mức và khả năng đạt 200% khác nhau theo Android/OEM.** Ghi mức cài đặt thật và không báo đã test 200% khi OS chỉ cung cấp mức thấp hơn.

## 11. Compose form hỗ trợ chữ lớn, cuộn và bàn phím

Một form chỉnh sửa ghi chú có title, body và nút Save. Nếu dùng Column không cuộn cùng các height cố định, font 200% và IME có thể đẩy nút Save ra ngoài mà không thể tới.

~~~kotlin
@Composable
fun AccessibleNoteEditor(
    title: String,
    onTitleChange: (String) -> Unit,
    body: String,
    onBodyChange: (String) -> Unit,
    saving: Boolean,
    onSave: () -> Unit
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = stringResource(
                R.string.note_editor_heading
            ),
            style = MaterialTheme.typography.headlineSmall,
            modifier = Modifier.semantics { heading() }
        )

        OutlinedTextField(
            value = title,
            onValueChange = onTitleChange,
            label = {
                Text(stringResource(R.string.note_title))
            },
            modifier = Modifier.fillMaxWidth(),
            singleLine = false
        )

        OutlinedTextField(
            value = body,
            onValueChange = onBodyChange,
            label = {
                Text(stringResource(R.string.note_body))
            },
            modifier = Modifier.fillMaxWidth(),
            minLines = 3
        )

        Button(
            onClick = onSave,
            enabled = !saving,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text(
                if (saving) {
                    stringResource(R.string.note_saving)
                } else {
                    stringResource(R.string.note_save)
                }
            )
        }
    }
}
~~~

**Giới hạn:** imePadding tính IME insets nếu cửa sổ và edge-to-edge đã cấu hình phù hợp. Dự án có Scaffold/window insets cần tránh áp dụng IME padding trùng ở nhiều mức. Kiểm **font lớn + IME mở + split-screen**: user vẫn cuộn đến Save, không mất title/body.

### Vùng chạm tối thiểu

Một icon vẽ 24 dp không cần phải vẽ lớn 48 dp; **vùng nhận tương tác** nên khoảng **48 × 48 dp trở lên**. Kiểm kích thước target thật cho custom controls, các target đứng gần nhau, và khi font hoặc display size lớn. Material3 components thường giúp đảm bảo mức tối thiểu, nhưng không nên giả định mọi custom layout đều đúng.

- Không đo chỉ hình icon; đo **hit area**.
- Không dùng chỉ màu sắc để truyền trạng thái.
- Trên cửa sổ hẹp, cho các action xếp dọc thay vì ép trong Row.
- Kiểm TalkBack khám phá bằng chạm và keyboard focus.

## 12. Dịch ngôn ngữ: chuỗi, số lượng và định dạng theo locale

**Hard-code text trong Composable** khiến localization và kiểm thử khó đáng tin. Với sản phẩm hỗ trợ tiếng Việt/tiếng Anh, dùng resource strings.

**res/values/strings.xml** (ngôn ngữ mặc định, ví dụ tiếng Anh):

~~~xml
<resources>
    <string name="note_editor_heading">Edit note</string>
    <string name="note_title">Title</string>
    <string name="note_body">Content</string>
    <string name="note_save">Save note</string>
    <string name="note_saving">Saving…</string>
    <string name="sync_idle">Sync status</string>
    <string name="sync_running">Syncing…</string>
    <string name="sync_done">Synced</string>
    <string name="sync_attention">Sync needs attention</string>
    <string name="action_edit_note">Edit note</string>

    <plurals name="sync_pending_notes">
        <item quantity="one">%d note pending sync</item>
        <item quantity="other">%d notes pending sync</item>
    </plurals>
</resources>
~~~

**res/values-vi/strings.xml**:

~~~xml
<resources>
    <string name="note_editor_heading">Sửa ghi chú</string>
    <string name="note_title">Tiêu đề</string>
    <string name="note_body">Nội dung</string>
    <string name="note_save">Lưu ghi chú</string>
    <string name="note_saving">Đang lưu…</string>
    <string name="sync_idle">Trạng thái đồng bộ</string>
    <string name="sync_running">Đang đồng bộ…</string>
    <string name="sync_done">Đã đồng bộ</string>
    <string name="sync_attention">Đồng bộ cần bạn xử lý</string>
    <string name="action_edit_note">Sửa ghi chú</string>

    <plurals name="sync_pending_notes">
        <item quantity="other">%d ghi chú chờ đồng bộ</item>
    </plurals>
</resources>
~~~

Với số đếm, dùng **pluralStringResource** theo locale, không tự nối một từ đơn/số nhiều theo quy tắc tiếng Anh. Quy tắc plurals tiếng Việt khác tiếng Anh. Dùng **NumberFormat/DateTimeFormatter phù hợp locale** cho số, ngày, giờ; chú ý khác biệt lịch, giờ 12/24 và time zone theo hợp đồng sản phẩm.

### Kiểm những trường hợp dễ vỡ

| Rủi ro | Ví dụ sai | Cần chứng minh |
|---|---|---|
| Chuỗi dịch dài | Một label dài gấp đôi | Nút mở rộng/stack, không chồng |
| Chuỗi hard-coded | Nút vẫn là “Save” ở vi-VN | Đúng resource/ngôn ngữ |
| Placeholder | %1$s thiếu trong bản dịch | Không crash khi format |
| Plural | “1 notes” | Đúng ngữ pháp locale |
| Ngày tháng | 12/11/2026 không rõ ngày/tháng | Format nhất quán với ngữ cảnh |
| Số | Dấu thập phân/hàng nghìn | Locale-aware |
| BiDi | Note chứa tiếng Ả Rập và số | Không đảo nội dung người dùng |
| TalkBack label | Nút tiếng Việt nhưng contentDescription tiếng Anh | Nhãn cùng ngôn ngữ |
| Thông báo lỗi | Chỉ phát reasonCode từ API | User hiểu nguyên nhân và hành động |
| Hỗ trợ per-app language | Đổi locale lúc app đang mở | UI/StateFlow/nháp vẫn đúng |

**Không dịch user-generated data** như note title/body, email, URL hoặc account ID. Chuỗi nội dung người dùng có thể hỗn hợp nhiều ngôn ngữ, cần xử lý direction mà không sửa ký tự gốc.

## 13. Pseudolocale en-XA và ar-XB

Android có **pseudolocales** cho kiểm thử bản địa hóa:

- **en-XA**: biến đổi và thường kéo dài chuỗi resources, dễ phát hiện vùng chứa quá hẹp và text chưa được đưa vào resources.
- **ar-XB**: giúp kiểm các vấn đề **RTL/bidirectional**, tương tác với bố cục vốn giả định LTR.

### Quy trình thử trên emulator

1. Bật Developer options và pseudolocale (nếu image/phiên bản cho phép).
2. Đặt app ở **en-XA**, mở list, editor, dialog xác nhận xóa, trạng thái lỗi/lưu và thông báo.
3. Ghi nội dung bị cắt/overlap, nút hết chỗ hoặc chữ không biến đổi như những resource khác.
4. Chuyển **ar-XB**, kiểm padding start/end, icon hướng, thứ tự đọc và font-size.
5. Lặp lại một tổ hợp **font lớn + cửa sổ hẹp** thay vì chỉ locale mặc định.
6. Trở lại vi-VN hoặc en-US, kiểm draft/selection/account không bị thay đổi ngoài ý định.

Không bắt buộc pseudolocale biến đổi **title do người dùng nhập**; nguồn đầu vào ấy không phải Android string resource. **Pseudolocale không thay thế người bản ngữ kiểm nội dung dịch** hoặc accessibility screen reader ở một ngôn ngữ thật.

### Chuyển ngôn ngữ ngay trong khi app đang chạy

Trên Android 13+ có hỗ trợ per-app language ở hệ thống, tùy app đã khai báo ngôn ngữ và thiết lập phù hợp. Ứng dụng dùng AppCompat có API **AppCompatDelegate.setApplicationLocales** để quản lý ngôn ngữ theo hướng dẫn tương thích. Không ép đổi Locale toàn cục chỉ vì người dùng đổi ngôn ngữ của một app.

Khi test chuyển locale:

- Editor đang có một nháp ghi chú; không được mất hoặc tự lưu nháp chỉ vì Activity recreate.
- Title/body do user nhập giữ nguyên nội dung.
- Nhãn, contentDescription, số lượng/định dạng thay đổi theo locale.
- Trạng thái ViewModel/Room và quyền account không tự thay đổi.
- Focus TalkBack/keyboard sau recreate còn hợp lý, không nhảy vào nút xóa.

## 14. RTL: thứ tự đọc, hướng icon, padding và dữ liệu hỗn hợp

Một giao diện trông như đã RTL vì căn text phải vẫn có thể có lỗi: nút Back hướng sai, thứ tự TalkBack lộn xộn hoặc nội dung Arabic + số bị đảo.

Nếu sản phẩm hỗ trợ RTL, cân nhắc:

- Khai báo **android:supportsRtl="true"** trong Manifest khi đã thiết kế/test hỗ trợ.
- Dùng **start/end** khi ý nghĩa là leading/trailing thay vì đặt paddingLeft/Right cố định.
- Mirror icon hướng như Back/Forward nếu ngữ nghĩa phù hợp; **không lật hình ảnh ghi chú, logo hay nội dung ảnh**.
- Không tự đảo ngược ký tự user text để giả RTL; dùng khả năng bidirectional của text engine.
- Kiểm TalkBack đọc heading/list/detail theo thứ tự chức năng.
- Kiểm TextField hỗn hợp tiếng Việt/Arabic, số, URL, dấu câu và selection.
- Dùng định dạng số, ngày giờ theo locale, nhưng không sửa ID hoặc mã tài khoản.

Một local/instrumented Compose layout test có thể ép hướng:

~~~kotlin
rule.setContent {
    CompositionLocalProvider(
        LocalLayoutDirection provides LayoutDirection.Rtl
    ) {
        AccessibleNoteEditor(
            title = "Kotlin و Android",
            onTitleChange = {},
            body = "Ghi chú thử",
            onBodyChange = {},
            saving = false,
            onSave = {}
        )
    }
}
~~~

**Giới hạn:** thay LocalLayoutDirection chỉ mô phỏng hướng Compose, **không** tự thay ngôn ngữ toàn hệ thống, TalkBack voice, IME, formatter và lựa chọn per-app language. Đây là test một phần bố cục; cần bổ sung device test thực với locale nếu dự án cam kết hỗ trợ.

## 15. Bố cục thích ứng không chỉ là phân biệt phone/tablet

Diện tích cửa sổ app có thể thay đổi do:

- Xoay portrait ↔ landscape.
- **Split-screen/multi-window** làm cửa sổ còn một phần chiều rộng.
- Tablet chạy trong cửa sổ có thể resize.
- Chromebook/desktop windowing.
- Foldable mở/đóng, thay posture, xuất hiện vùng **hinge**.
- Bàn phím/IME, thanh điều hướng, cutout và system insets.
- Font và display size lớn khiến hai pane cùng hiển thị nhưng khó dùng.

**Chọn layout theo kích thước cửa sổ/không gian hữu dụng**, không dựa duy nhất vào model thiết bị hoặc orientation. Có thể dùng **WindowSizeClass**, **BoxWithConstraints** cho container thực tế và **Jetpack WindowManager** để nhận folding features/posture.

| Không gian giả định | Bố cục tham khảo | Điều cần thử |
|---|---|---|
| 280–320 dp (split-screen hẹp) | Một pane, action stack | Cuộn và không mất Save |
| 360–430 dp (phone) | Một pane, navigation gọn | TalkBack + font lớn |
| Khoảng 600 dp (medium) | Phụ thuộc nội dung/khả năng dùng | Dialog, keyboard, form |
| ≥840 dp (expanded) | Có thể hai pane list/detail | Hành vi focus khi đổi pane |
| Foldable có hinge | Pane đặt tránh vùng gập | Không che text/action trên hinge |

**Các mốc chỉ là ví dụ**, không phải cam kết mọi thiết bị trên 840 dp phải có hai pane. Một cửa sổ rộng nhưng font 200% hoặc pane có menu dài vẫn có thể cần nhiều chỗ hơn dự kiến.

### Model local quyết định một/two pane

~~~kotlin
enum class NotesLayoutMode {
    SINGLE_PANE,
    TWO_PANE
}

fun chooseNotesLayoutMode(
    availableWidthDp: Int
): NotesLayoutMode =
    if (availableWidthDp >= 840) {
        NotesLayoutMode.TWO_PANE
    } else {
        NotesLayoutMode.SINGLE_PANE
    }
~~~

Hàm này chỉ quyết định **số pane cho ví dụ**; nó **không** phân tích bản lề, mỗi vùng có bao nhiêu diện tích, hay font scale. Test local của nó không thay test thiết bị. Khi triển khai foldable thật, phải xét WindowManager hinge và khả năng phân bố content trong các vùng khả dụng.

## 16. Mẫu Compose thay đổi layout theo khoảng trống thực tế

Ví dụ một màn hình đơn giản, trên viewport hẹp hiển thị danh sách và trên viewport rộng cho hai khối nội dung:

~~~kotlin
@Composable
fun NotesAdaptivePreview(
    selectedTitle: String?
) {
    BoxWithConstraints(
        modifier = Modifier.fillMaxSize()
    ) {
        val twoPane = maxWidth >= 840.dp

        if (twoPane) {
            Row(
                modifier = Modifier.fillMaxSize(),
                horizontalArrangement =
                    Arrangement.spacedBy(16.dp)
            ) {
                Column(
                    modifier = Modifier
                        .weight(0.42f)
                        .fillMaxHeight()
                        .verticalScroll(rememberScrollState())
                ) {
                    Text(
                        "Danh sách ghi chú",
                        style =
                            MaterialTheme.typography.titleLarge,
                        modifier = Modifier.semantics {
                            heading()
                        }
                    )
                    // NotesList content goes here.
                }

                Column(
                    modifier = Modifier
                        .weight(0.58f)
                        .fillMaxHeight()
                        .verticalScroll(rememberScrollState())
                ) {
                    Text(
                        "Chi tiết ghi chú",
                        style =
                            MaterialTheme.typography.titleLarge,
                        modifier = Modifier.semantics {
                            heading()
                        }
                    )
                    Text(
                        selectedTitle ?: "Chưa chọn ghi chú"
                    )
                }
            }
        } else {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
            ) {
                Text(
                    "Danh sách ghi chú",
                    style =
                        MaterialTheme.typography.titleLarge,
                    modifier = Modifier.semantics {
                        heading()
                    }
                )
                // Chuyển sang editor riêng khi chọn note.
            }
        }
    }
}
~~~

**Mẫu cho cơ chế adaptive, không phải UI hoàn chỉnh:** text trong snippet đang hard-code để nhìn rõ cấu trúc; chuyển sang stringResource trong production. Với danh sách dài, dùng **LazyColumn**, không dùng Column + verticalScroll cho hàng nghìn notes. Với máy gập, **BoxWithConstraints chỉ biết vùng tổng**, cần dùng WindowManager hoặc adaptive layout library để tránh hinge. Cửa sổ lớn cũng phải xét khoảng trống IME và font.

### Đổi layout không được đổi quyền hoặc dữ liệu

Khi chuyển từ một pane sang hai pane, note đã chọn vẫn đúng account; không được vì resize mà hiển thị note A dưới session B. ViewModel/StateFlow giữ **selectedNoteId** theo scope, UI chỉ thay cách đặt component. Hành động Save trong một pane không được nhân đôi vì hai cây UI vô tình cùng subscribe side effects.

## 17. Foldable, hinge, hai pane và focus traversal

Một thiết bị gập ở tư thế bàn có thể có hai vùng hiển thị hữu ích. Không phải mọi hinge đều là đường gập tách biệt hai vùng; WindowManager mô tả **FoldingFeature** và trạng thái theo API, một số thiết bị có separating hinge, một số không.

Các câu hỏi kiểm thử:

1. Với hinge tách hai khu vực, nút Save/Note title có nằm **trên vùng gập không thể tương tác** không?
2. Nếu danh sách ở pane trái và chi tiết ở pane phải, TalkBack swipe có chuyển qua pane theo thứ tự dễ hiểu không?
3. Khi chọn note trong danh sách, phần chi tiết có được thông báo context một cách vừa phải không?
4. Khi fold/unfold, đã chọn note-42 có giữ đúng không, và editor draft có mất không?
5. Khi chuyển sang multi-window hẹp, hai pane có gộp lại mà người dùng vẫn tới Save không?
6. Khi bàn phím che nửa dưới, pane đang sửa có cuộn được không?
7. Khi focus nằm trong pane bị loại khỏi UI vì resize, focus có trở về phần tử hợp lệ không?
8. Back navigation có hành xử hợp lý trong một-pane và hai-pane không?

**Không ép TalkBack focus bằng side effect mỗi lần recomposition.** Sau thay đổi pane, ưu tiên cấu trúc heading/semantics hợp lý; nếu thực sự cần announcement hoặc focus management, triển khai theo sự kiện chuyển màn hình có kiểm soát và test không bị lặp.

### Pane title và overlays

Compose semantics có **paneTitle** cho nội dung pane/overlay khi phù hợp. Sử dụng đúng mức: dialog/modal là một ngữ cảnh mới đáng được thông báo; mọi Row hoặc Card không nên được đánh dấu pane. Với hai-pane list/detail, có thể dùng heading và nội dung nhóm rõ; tránh một loạt “pane changed” khi từng item cập nhật.

## 18. Giao điểm giữa chữ lớn, dịch dài và cửa sổ hẹp

Lỗi thường không xuất hiện khi chỉ tăng một tham số. Ví dụ:

~~~text
Locale: en-XA (chuỗi mở rộng)
Font:   200%
Window: 320 dp do split-screen
IME:    đang mở
TalkBack: bật

→ Nút Save phải tới được bằng cuộn và TalkBack.
→ Title/body không bị che bởi toolbar cố định.
→ Label có thể xuống dòng; không bị chồng với icon.
→ Nhấn Save đúng một lần, không nhân đôi do recomposition.
~~~

### Tại sao không test tích Descartes mọi tổ hợp?

Nếu có 4 mức font × 5 kích thước cửa sổ × 4 locale × 2 trạng thái TalkBack × 2 trạng thái IME = **320 cấu hình**. Nhiều tổ hợp trùng kiểu lỗi, khó duy trì trong mọi PR. Nên kết hợp:

- Một bộ **unit tests** cho layout policy/formatter.
- Một bộ **instrumented tests** cho semantics/form.
- Một **ma trận đại diện/pairwise** và vài **tổ hợp xấu nhất** (font 200% + en-XA + hẹp; RTL + hai pane; TalkBack + dialog + IME).
- Kiểm **thiết bị thật/emulator** cho các hợp đồng Android và vấn đề người dùng thực.

Đừng chỉ dùng screenshot baseline ở 100% để kết luận 200% đúng. Một screenshot có thể nhìn đẹp nhưng TalkBack không đọc được nút hoặc thứ tự focus sai.

### Contrast và không chỉ dựa vào màu

Bốn trục bài này liên quan trực tiếp đến khả năng đọc. Dùng màu theo theme có contrast đủ cho text/control, test ở **light/dark theme** và khi bật high contrast nếu sản phẩm hỗ trợ. Trạng thái **“Chờ đồng bộ”** không nên chỉ có chấm vàng; phải có text/semantics. Chỉ dựa vào màu và animation có thể khiến TalkBack hoặc người dùng có độ nhạy màu khó hiểu.

## 19. Chuẩn bị Compose UI instrumented tests

**Compose UI testing APIs** cho phép setContent, truy vấn cây semantics, assert trạng thái và mô phỏng click. Chúng kiểm được các hợp đồng như “nút có click” và “favorite toggle phản ánh trạng thái”, nhưng không mô phỏng toàn bộ trải nghiệm nghe TalkBack.

Gradle Kotlin DSL minh họa, với các alias do dự án khai báo:

~~~kotlin
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
}

dependencies {
    androidTestImplementation(
        libs.androidx.test.ext.junit
    )
    androidTestImplementation(
        libs.androidx.compose.ui.test.junit4
    )
    androidTestImplementation(
        libs.androidx.test.core
    )

    debugImplementation(
        libs.androidx.compose.ui.test.manifest
    )

    testImplementation(libs.junit)
}
~~~

**Tất cả libs.xxx là alias giả định**, không phải dependency tự tồn tại. Dự án phải khai báo chúng trong Gradle version catalog hoặc dùng tọa độ cụ thể với versions Kotlin/Compose/AndroidX tương thích. Test UI dưới **src/androidTest** cần emulator/device và runner phù hợp.

### Test favorite toggle

FavoriteToggle ở mục 5 có Modifier.testTag("favorite_toggle"), do đó có thể kiểm trạng thái:

~~~kotlin
@RunWith(AndroidJUnit4::class)
class FavoriteToggleUiTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun togglingFavoriteUpdatesState() {
        rule.setContent {
            var favorite by remember {
                mutableStateOf(false)
            }
            FavoriteToggle(
                favorite = favorite,
                onFavoriteChange = { favorite = it }
            )
        }

        rule.onNodeWithTag("favorite_toggle")
            .assertIsOff()
            .assertHasClickAction()
            .performClick()

        rule.onNodeWithTag("favorite_toggle")
            .assertIsOn()
    }
}
~~~

**Imports:** JUnit/AndroidJUnit4, createComposeRule, onNodeWithTag, assertIsOff/assertIsOn, Compose remember/mutableStateOf (và property delegation). Có thể kiểm Role.Switch thêm bằng SemanticsMatcher nếu UI contract yêu cầu. Test trên chứng minh semantics/callback, **chưa chứng minh** giọng đọc TalkBack ở locale thật dễ hiểu.

### Test Save bị disabled khi đang lưu

~~~kotlin
@RunWith(AndroidJUnit4::class)
class EditorSavingUiTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun savingStateDisablesSave() {
        var saves = 0

        rule.setContent {
            AccessibleNoteEditor(
                title = "Kotlin",
                onTitleChange = {},
                body = "Nội dung",
                onBodyChange = {},
                saving = true,
                onSave = { saves++ }
            )
        }

        val savingLabel =
            InstrumentationRegistry
                .getInstrumentation()
                .targetContext
                .getString(R.string.note_saving)

        rule.onNodeWithText(savingLabel)
            .assertIsNotEnabled()

        rule.runOnIdle {
            assertEquals(0, saves)
        }
    }
}
~~~

Lấy expected label từ targetContext giúp tránh gắn cứng một bản dịch khi test locale hiện tại thay đổi. Test **disabled semantics** không cần cố click một nút disabled để chứng minh callback không chạy; một test riêng của ViewModel/state nên xác nhận việc Save không bị gọi lặp khi request đang pending.

## 20. Local test cho policy chọn layout

Hàm chooseNotesLayoutMode ở mục 15 không phụ thuộc Android runtime, nên dùng **local JUnit**:

~~~kotlin
class NotesLayoutPolicyTest {

    @Test
    fun narrowWindowUsesOnePane() {
        assertEquals(
            NotesLayoutMode.SINGLE_PANE,
            chooseNotesLayoutMode(320)
        )
    }

    @Test
    fun wideWindowUsesTwoPanes() {
        assertEquals(
            NotesLayoutMode.TWO_PANE,
            chooseNotesLayoutMode(840)
        )
    }

    @Test
    fun belowBoundaryIsStillSinglePane() {
        assertEquals(
            NotesLayoutMode.SINGLE_PANE,
            chooseNotesLayoutMode(839)
        )
    }
}
~~~

Bài này chỉ chứng minh threshold ví dụ. **Không** chứng minh hai pane ở 840 dp không bị chữ 200% làm tràn, hoặc bản lề không che nút. Cần kiểm layout thật trên Android.

Một hàm thuần ánh xạ NoteSyncUiState sang một key thông điệp cũng có thể test local:

~~~kotlin
fun syncLabelKey(state: NoteSyncUiState): String =
    when (state) {
        NoteSyncUiState.Idle -> "sync_idle"
        is NoteSyncUiState.Pending -> "sync_pending"
        NoteSyncUiState.Syncing -> "sync_running"
        NoteSyncUiState.Synced -> "sync_done"
        NoteSyncUiState.NeedsAttention -> "sync_attention"
    }
~~~

Test key không chứng minh resource/plural thực tồn tại và diễn đạt đúng. Với production, có thể dùng mô hình UiText hoặc resource IDs thay vì key string; đó là quyết định kiến trúc riêng.

## 21. Instrumented layout assertions: kiểm đúng điều mình cần

| Assertion | Chứng minh được | Chưa chứng minh được |
|---|---|---|
| **assertExists** | Node có trong semantics tree | Node nằm trong viewport |
| **assertIsDisplayed** | Compose test thấy node được hiển thị | Vùng chạm 48dp ở mọi device |
| **assertHasClickAction** | Có action click semantics | TalkBack nhãn/giọng đọc rõ |
| **assertIsEnabled/NotEnabled** | Enable/disable state đúng | Room/backend đã lưu |
| **assertContentDescriptionEquals** | Chuỗi description trong tree | Câu nói TalkBack dễ hiểu |
| **performClick** | Handler được kích hoạt | Touch exploration/keyboard đúng |
| **assertIsOn/Off** | Checked state semantics đúng | Label trạng thái dịch đúng |

**LazyColumn** có thể chưa compose các item ngoài viewport; assertExists không thành công cho item chưa được render không chứng minh item không nằm trong Room. Hãy **scroll bằng Compose semantics actions** đến phần tử, rồi assert điều cần kiểm.

Với font lớn/cửa sổ hẹp, nút Save không nhất thiết phải hiện sẵn khi IME mở; nhưng **phải cuộn tới được và thao tác được**. Khi test visual thì cần metadata font/locale/size/density/theme để kết quả reproducible.

### Thử nhiều màn hình

- **Phone compact**: một pane, font lớn + IME.
- **Tablet expanded**: list/detail hai pane và thứ tự focus qua pane.
- **Multi-window hẹp**: resize và không mất Save.
- **Foldable**: separating hinge không che nội dung tương tác.
- **RTL**: semantics/order và hướng icon phù hợp.
- **Landscape**: chiều cao thấp, dialog/form vẫn truy cập.

Một Box chứa nội dung rộng 840.dp trên **emulator phone nhỏ** không thay thế bài test **tablet 840dp thật**, vì có thể bị clip ngoài viewport và tạo bằng chứng sai.

## 22. TalkBack, trợ năng và những gì UI automation không thay thế được

Automation nên bắt semantics thiếu nhãn, role sai, trạng thái toggle không cập nhật và nút không có click. **Vẫn phải nghe TalkBack** khi đánh giá nội dung/luồng thực.

Một vòng manual QA:

1. Bật TalkBack trên emulator/thiết bị test; duyệt đầu-cuối màn hình list và editor.
2. Kiểm **heading, labels, roles, checked/selected, error và action**.
3. Dùng cả swipe navigation lẫn touch exploration; kiểm vùng tương tác.
4. Mở dialog, chuyển pane, đóng overlay; focus không mắc kẹt và trở về nơi hợp lý.
5. Nhập với IME, nhấn Lưu, xem phản hồi Room offline và sync state.
6. Giả lập mạng yếu: thông báo không lặp mỗi WorkManager attempt.
7. Kết hợp font lớn, locale thật, RTL, màn hình hẹp và cỡ display.
8. Ghi giọng đọc/ngữ cảnh/Android API/TalkBack version để bug tái hiện được.

**Accessibility Scanner** có thể gợi ý thiếu nhãn, touch target hoặc contrast nhưng có thể bỏ sót lỗi UX hoặc báo false positive. Kết quả “0 issues” không phải chứng nhận accessibility đầy đủ.

### Chỗ chuyển giữa app và system UI

Một Composable Photo Picker button có thể PASS nhưng Android system picker chưa cấp URI hợp lệ; tương tự một nút xin quyền location không chứng minh permission dialog hay process recreation. Với những đường này, cần **device integration** hoặc manual test/UI Automator phù hợp. Không nhất thiết phải gọi system dialogs thật trong mọi local test.

### Test announcement không làm mất ngữ cảnh

Một lỗi khó phát hiện: WorkManager retry liên tục khiến liveRegion announce “Đang đồng bộ” nhiều lần, ngắt TalkBack khi user đang đọc note. Kiểm với fake StateFlow theo trình tự Idle → Syncing → Pending → Syncing → NeedsAttention; tiêu chí là **cập nhật UI chính xác và announcement hợp lý**, không đọc từng attempt.

## 23. Kế hoạch CI và ma trận thiết bị thực tế

| Nhóm test | Cấu hình ví dụ | Nhịp phù hợp |
|---|---|---|
| Local logic | JUnit layout policy, formatting, UI message mapping | Mỗi commit/PR |
| Compose semantics | Emulator phone Android API được hỗ trợ | Mỗi PR |
| Editor/Room smoke | Note Save, list update, restore | Mỗi PR hoặc nightly |
| Font scale | Font 160%/200% nếu hỗ trợ | Nightly/manual trước release |
| Localization | vi/en + en-XA | Mỗi sprint hoặc khi đổi resources |
| RTL | ar-XB, hỗn hợp Arabic/Latin | Trước release, khi đổi layout |
| Expanded | Tablet emulator / landscape | Nightly hoặc UI milestone |
| Multi-window | Resize về 280–320 dp | QA thủ công |
| Foldable | Foldable emulator hoặc thiết bị | Theo thay đổi adaptive |
| TalkBack journey | Screen reader đang bật, ghi version | Manual theo sprint và regression |
| Benchmark | Dedicated Android benchmark device | Theo performance milestone |

**Ví dụ Gradle tasks**, nếu module tên app và variant debug:

~~~bash
./gradlew :app:testDebugUnitTest
./gradlew :app:connectedDebugAndroidTest
~~~

Trên Windows dùng **gradlew.bat**. Đừng coi task name là cố định với mọi product flavors hoặc Android Gradle Plugin. **Gradle Managed Devices** có thể tạo task theo device/variant đã cấu hình; dùng setup thật của dự án.

### Flaky tests và cách phòng tránh

| Hiện tượng | Nguyên nhân có thể | Xử lý |
|---|---|---|
| Save đôi lúc không thấy | IME/scroll/async/animation | Scroll tới action, Compose synchronization |
| Toggle semantics pass nhưng TalkBack nói khác | Version/ngôn ngữ/cách merge | Ghi device/version, kiểm manual |
| Screenshot khác CI | Font/density/locale/theme | Cố định fixture và metadata |
| ar-XB sai icon | Chỉ ép direction, chưa test locale | System app locale + icon semantics |
| Không bật được 200% | Android image/OEM giới hạn | Ghi mức thực, thêm device khác |
| Note list update làm UI test rung | WorkManager thật chen vào | Fake state, cô lập background |
| Sau xoay mất nội dung | SaveableState/VM chưa phục hồi | Activity recreate test |
| Note A xuất hiện trong B | Shared DB/session test data | Mỗi ca fixture/teardown riêng |

**Không dùng Thread.sleep ngẫu nhiên hoặc rerun đến khi xanh như “cách sửa”**. Dùng Compose synchronization, fake StateFlow, test scheduler, cleanup và log đủ môi trường.

## 24. Ma trận 48 tình huống độc lập

Ma trận là các **ca độc lập**. Mỗi ca khởi tạo lại locale, font setting, screen size, TalkBack, account và note fixtures, trừ chuỗi hành động được ghi ngay trong hàng đó. Không lấy quyền hoặc state từ ca trước để tự mở rộng đầu vào.

| Mã | Điều kiện của ca | Kết quả kỳ vọng |
|---|---|---|
| UI01 | List Notes, TalkBack bật | Heading đọc có nghĩa |
| UI02 | Icon Create chỉ có hình | Có tên “Tạo ghi chú”, vai trò nút |
| UI03 | Favorite=false | Đọc trạng thái chưa chọn |
| UI04 | Favorite=true rồi user tắt | Trạng thái được cập nhật rõ |
| UI05 | Note card có hai action Open/Favorite | Duyệt được hai action riêng |
| UI06 | Row có icon trang trí | Không focus icon trống vô nghĩa |
| UI07 | TalkBack mở/đóng modal | Focus không kẹt ở overlay đã đóng |
| UI08 | Editor label TextField | TalkBack nhận biết Title/Content |
| UI09 | Sync retry 5 lần không có lỗi cần user xử lý | Không announce cả 5 lần |
| UI10 | Sync NeedsAttention | Lỗi và action cần xử lý có nghĩa |
| UI11 | Keyboard ngoài, Tab/Enter | Focus order/activation đúng |
| UI12 | Touch exploration icon yêu thích | Hit area dễ nhận biết, không bấm nhầm |
| UI13 | Font default + title ngắn | Baseline không cắt |
| UI14 | Font ~130% + title dài | Text xuống dòng, không chồng |
| UI15 | Font ~160% + dialog Xóa | Các lựa chọn tới được |
| UI16 | Font 200% nếu OS hỗ trợ | Nút Save còn reachable |
| UI17 | Font lớn + IME mở | Có thể cuộn tới Save |
| UI18 | Font lớn + error message dài | Lỗi đọc được toàn bộ |
| UI19 | Font lớn + note title nhiều dòng | Không cắt text bắt buộc |
| UI20 | Font lớn + custom icon 24dp | Touch target vẫn đủ khoảng 48dp |
| UI21 | Display size tăng + font lớn | Các action không bị che |
| UI22 | Font lớn + thay orientation | Draft không mất, focus hợp lý |
| UI23 | vi-VN + 1 note pending | Plural tiếng Việt đúng |
| UI24 | en-US + 1 note pending | “1 note”, không “1 notes” |
| UI25 | en-US + 2 notes pending | “2 notes” đúng |
| UI26 | en-XA + button long | Không chồng/tràn, label localizable |
| UI27 | ar-XB + navigation | Hướng/đọc RTL hợp lý |
| UI28 | ar-XB + Arabic/Latin/numbers | Dữ liệu giữ trật tự/biDi |
| UI29 | vi → en khi editor có draft | Draft giữ, UI label đổi đúng |
| UI30 | Lỗi mạng khi locale vi | Thông điệp lỗi tiếng Việt có ý nghĩa |
| UI31 | Locale khác + formatted date | Format theo locale/time zone contract |
| UI32 | Locale khác + TalkBack label | Không trộn ngôn ngữ ngoài ý muốn |
| UI33 | Window 300dp | Single pane, Save không mất |
| UI34 | Window 390dp portrait | List/editor usable |
| UI35 | Window 600dp medium | Không ép hai-pane thiếu chỗ |
| UI36 | Window 840dp expanded | Hai pane không tràn |
| UI37 | 840dp + font 200% | Không mất action dù hai pane chật |
| UI38 | Tablet split-screen 300dp | Trở về một pane |
| UI39 | Foldable có hinge separating | Không đặt nút/text trên hinge |
| UI40 | Fold/unfold khi chọn note-42 | Chọn note đúng, draft giữ |
| UI41 | Chọn note rồi resize | Không reset user selection |
| UI42 | Hai pane + TalkBack | Thứ tự list/detail hợp lý |
| UI43 | en-XA + 200% + 320dp + IME | Save tới được bằng cuộn |
| UI44 | ar-XB + hai pane + TalkBack | Trật tự traversal đúng |
| UI45 | TalkBack + font lớn + dialog | Focus, nút hủy/xóa truy cập |
| UI46 | Account A logout/login B khi sync A về muộn | Không announce nội dung A dưới B |
| UI47 | Room offline save + UI status | “Đã lưu trên thiết bị”, không giả “đã sync” |
| UI48 | UI test trên API 33 PASS | Không tự kết luận API khác/OEM đều PASS |

### Nhóm theo mục đích

- **UI01–UI12:** TalkBack, semantics, focus và touch/keyboard.
- **UI13–UI22:** font scaling, IME, vùng chạm, tràn chữ.
- **UI23–UI32:** locale, pseudolocale, RTL, định dạng.
- **UI33–UI42:** adaptive, multi-window, foldable.
- **UI43–UI48:** tổ hợp khó và tính đúng dữ liệu/asynchronous state.

**UI43 là tình huống stress**, không phải điều kiện bắt buộc mọi PR đều chạy. Tuy nhiên phải có bài manual hoặc nightly/regression trước khi cam kết accessibility theo phạm vi sản phẩm. UI48 nhắc rằng một test pass chỉ chứng minh hành vi đã được kiểm trên môi trường đã chạy.

### Bằng chứng cần ghi

- Cấu hình thiết bị: Android API, phone/tablet/foldable, kích thước cửa sổ, orientation.
- Locale hoặc pseudolocale, font/display size mức thực tế, theme/contrast.
- TalkBack đang bật hay tắt, phiên bản/giọng đọc nếu liên quan.
- Tên note/account fixtures giả và trạng thái WorkManager/Room.
- Steps, expected vs actual, screenshot/video hoặc log semantics khi thích hợp.
- Nếu lỗi chỉ xuất hiện khi kết hợp điều kiện, ghi **toàn bộ điều kiện** thay vì chỉ viết “nút Save không hiện”.

## 25. Bài thực hành: kiểm thử màn hình ghi chú cho nhiều người dùng

### Dữ kiện bắt buộc của bài tập

Ứng dụng Notes có màn hình **Danh sách ghi chú** và **Trình soạn thảo**, xây bằng Compose, nhận state từ ViewModel và Room. Hai tài khoản độc lập:

| Tài khoản | Note ID | Title | Yêu thích | Pending sync |
|---|---|---|---|---|
| **A** | **note-42** | **Ôn Kotlin** | Chưa chọn | **2** |
| **B** | **note-42** | **Room migration** | Đã chọn | **0** |

- Người dùng có các nút **Tạo ghi chú**, **Mở ghi chú**, **Yêu thích**, **Lưu**, **Xóa**.
- ViewModel có các trạng thái **Idle, Saving, SavedLocal, PendingSync, Synced, NeedsAttention**.
- WorkManager có thể retry khi offline; **Saving local khác Synced server**.
- Ngưỡng bố cục minh họa: **dưới 840dp là một pane**, từ **840dp có thể hai pane**, nhưng vẫn phải tính font, hinge và không gian thực tế.
- Thiết bị test có thể mô phỏng **320dp, 390dp, 840dp** và các font settings **100%, 160%, 200% nếu OS hỗ trợ**.
- Ngôn ngữ cần kiểm: **vi-VN, en-US, en-XA, ar-XB**. Phiên bản Android/TalkBack cần được ghi theo môi trường chạy, không mặc định mọi thiết bị giống nhau.
- Tài khoản, note và server responses dùng fixture giả; **không dùng dữ liệu cá nhân/production**.

**Các nhóm A–E là tình huống độc lập.** Không cộng dồn permission, font, locale hoặc trạng thái account giữa các nhóm. Trong mỗi câu, chỉ dùng các dữ kiện được nêu trong chính câu và dữ kiện chung; nếu một câu mô tả trình tự T0/T1, chỉ trình tự đó có hiệu lực.

### Phần A — TalkBack và semantics (6 câu)

**A1.** User-A mở danh sách; icon dấu cộng chỉ vẽ dấu “+”, không có tên action. TalkBack phải nhận biết điều gì? Nên sửa ở Composable nào?

**A2.** Nút Yêu thích của note-42 A chưa chọn; user kích hoạt một lần. Hãy nêu role/state cần kiểm trước và sau.

**A3.** Card note có một click mở note, bên trong còn một IconButton yêu thích. Nếu TalkBack chỉ focus một node “Ôn Kotlin”, rủi ro là gì và sửa thế nào?

**A4.** Worker retry đồng bộ 5 lần. UI dùng liveRegion assertive cho mọi retry. Người dùng TalkBack đang nhập title bị ngắt lời liên tục. Nên điều chỉnh policy announcement thế nào?

**A5.** Sau khi user mở dialog Xóa rồi bấm Hủy, focus còn ở node bên trong dialog đã đóng. Đây là lỗi gì và test bằng cách nào?

**A6.** Một custom Box có pointerInput detectTapGestures nhưng không clickable semantics. Màn hình vẫn bấm bằng tay được. Vì sao UI test pointer/pass chưa đủ?

### Phần B — Font lớn và vùng chạm (6 câu)

**B1.** Màn hình 390dp, font 200%, toolbar bị khóa height=56.dp với title maxLines=1. Người dùng không thấy đủ title. Nêu hai hướng cải thiện.

**B2.** Icon yêu thích vẽ 24dp và Box nhận touch cũng chỉ 24dp. Target cần được kiểm theo hướng dẫn Android khoảng bao nhiêu?

**B3.** Trên 320dp, font 200%, IME đang mở; Save nằm ngoài viewport. Có đủ nếu test assertExists(save_note) PASS không?

**B4.** Android 14+ có font scaling phi tuyến. Vì sao không nên lấy fontScale rồi tự nhân mọi Text size thêm một lần hoặc giả định sp→dp luôn tuyến tính?

**B5.** Sau khi tăng font, label “Đồng bộ cần bạn xử lý” xuống ba dòng. Điều gì cần đúng với bố cục và TalkBack?

**B6.** Ghi chú title gồm 120 ký tự và app dùng maxLines=1 ở list. Khi nào có thể chấp nhận truncation và cần đảm bảo người dùng xem đầy đủ ở đâu?

### Phần C — Ngôn ngữ, pseudolocale và RTL (6 câu)

**C1.** App ở vi-VN, label Save vẫn là tiếng Anh. Lỗi thuộc đâu và phát hiện thế nào bằng en-XA?

**C2.** App hiển thị “1 notes pending”. Nên dùng công cụ resource nào, và test các count nào trước?

**C3.** Với en-XA, bản dịch dài khiến nút Save và Cancel chồng nhau. Nêu hai cách sửa không phải giảm fontScale.

**C4.** ar-XB cho thấy Back chevron sai hướng và padding luôn dùng left. Cần xem lại những thuộc tính/hệ thống nào?

**C5.** User đang nhập note title ở vi-VN, đổi ngôn ngữ app sang en-US. Data và UI nào phải giữ nguyên, UI nào phải cập nhật?

**C6.** Một note title chứa “Kotlin و Android 2026”. Vì sao không được tự reverse toàn bộ chuỗi để hỗ trợ RTL?

### Phần D — Bố cục thích ứng (6 câu)

**D1.** Cửa sổ 320dp sau split-screen: policy layout mẫu chọn một hay hai pane?

**D2.** Cửa sổ 840dp nhưng font 200% và vùng editor hẹp: tại sao chỉ kiểm threshold 840dp bằng JUnit chưa đủ?

**D3.** Foldable có separating hinge giữa hai pane. Nếu nút Save nằm chính giữa vùng gập, bug thuộc lớp nào và cần test môi trường nào?

**D4.** User-A chọn note-42, chuyển từ tablet expanded sang multi-window compact. Điều gì phải giữ đúng trong ViewModel và UI?

**D5.** Hai pane list/detail hiển thị; TalkBack đi từ note list sang detail. Hãy nêu một điều cần kiểm về context/focus.

**D6.** Bàn phím mở khi editor ở hai pane; thay posture khiến layout thành một pane. Cần kiểm khả năng cuộn và focus ra sao?

### Phần E — Tổ hợp, dữ liệu và chiến lược test (6 câu)

**E1.** Tình huống en-XA + 200% + 320dp + IME. Những tiêu chí tối thiểu để nói “Save vẫn dùng được” là gì?

**E2.** User-A lưu note offline, Room commit thành công nhưng Worker chưa ACK. TalkBack nên nhận trạng thái nào, không được nghe trạng thái nào?

**E3.** A logout rồi B login khi sync callback của A về muộn. Điều gì **không được** xuất hiện ở màn hình B hay TalkBack?

**E4.** Muốn kiểm FavoriteToggle tự chuyển checked khi click, nên dùng local JUnit, Compose UI test hay manual TalkBack? Chọn bằng chứng tối thiểu và phần kiểm còn thiếu.

**E5.** Một screenshot golden ở vi-VN/100%/390dp PASS. Có thể kết luận en-XA/200%/320dp, ar-XB/two-pane và TalkBack đều PASS không?

**E6.** Đội có một emulator API 33. Hãy đề xuất cách chia local unit tests, Compose instrumented tests và manual device QA để không chạy mọi tổ hợp ở mỗi PR mà vẫn bảo vệ rủi ro cao.

### Yêu cầu bài làm

Với mỗi câu nêu **điều kiện**, **hành động/test environment**, **assertion hoặc tiêu chí nghe/nhìn**, và **đường sửa khi FAIL**. Đừng trả lời “test TalkBack” nếu không nêu người dùng cần nghe điều gì; đừng trả lời “bật font lớn” mà không kiểm nút Save còn reachable.

## 26. Đáp án tự đối chiếu

### Phần A — TalkBack

| Câu | Đáp án |
|---|---|
| **A1** | Dùng nhãn action **“Tạo ghi chú”** và vai trò button. Sửa IconButton/Icon semantics ở nút Create; kiểm không chỉ đọc “Button”. |
| **A2** | Role toggle phù hợp (Switch/Checkbox theo UI); trước **Off/Chưa chọn**, sau **On/Đã chọn**, callback cập nhật. |
| **A3** | Nút Favorite bị ẩn trong merged node; phải giữ Open và Favorite là **hai focusable actions** có nhãn rõ. |
| **A4** | Không assertive cho mỗi retry. Dùng thông báo ngắn, Polite khi thật sự cần user xử lý; trạng thái thường chỉ cập nhật UI. |
| **A5** | Lỗi focus/lifecycle overlay. Test đóng dialog bằng TalkBack và kiểm focus trở về control còn tồn tại/hợp lý. |
| **A6** | pointerInput có tap nhưng không chắc có semantics role/click/keyboard focus. Dùng Button/clickable/toggleable và test semantics + device. |

### Phần B — Font

| Câu | Đáp án |
|---|---|
| **B1** | Dùng heightIn(min=...) thay height cố định; cho title wrap/scroll hoặc xem đầy đủ ở detail; kiểm lại UI 200%. |
| **B2** | **Vùng tương tác khoảng 48 × 48 dp tối thiểu**, không nhất thiết icon hình vẽ cũng lớn vậy. |
| **B3** | Không. assertExists chỉ chứng minh có node; cần scroll để reach Save và **performClick thành công** với IME mở. |
| **B4** | Compose đã áp dụng fontScale; Android 14+ phi tuyến; nhân thêm làm quá lớn và tính dp từ sp kiểu tuyến tính sai. |
| **B5** | Text không bị cắt/chồng; vùng touch vẫn dùng được; TalkBack đọc đủ ý lỗi và action phù hợp. |
| **B6** | Có thể truncate summary ở list khi có **detail/full content** rõ và TalkBack không bị mất thông tin thiết yếu. |

### Phần C — Locale/RTL

| Câu | Đáp án |
|---|---|
| **C1** | Hard-coded/translation missing; chuyển sang stringResource và resources theo locale; en-XA giúp lộ string không biến đổi. |
| **C2** | Android **plurals + pluralStringResource**, test 0, 1, 2 và trường hợp lớn theo grammar locale. |
| **C3** | Cho button wrap/stack dọc, tăng minHeight/scroll; không ép fontScale=1. |
| **C4** | supportsRtl, padding start/end, icon auto-mirroring theo hướng, thứ tự focus, locale/layout direction. |
| **C5** | Draft title/body, selectedNote, account/Room state giữ nguyên; resource labels/format/semantics cập nhật theo ngôn ngữ. |
| **C6** | BiDi text engine xử lý văn bản hỗn hợp; reverse ký tự phá số, từ, URL và dữ liệu người dùng. |

### Phần D — Adaptive

| Câu | Đáp án |
|---|---|
| **D1** | **SINGLE_PANE** theo policy ví dụ (<840dp). |
| **D2** | JUnit chỉ xác nhận nhánh if; cần UI/device test bố cục thực, text/IME/scroll/semantics. |
| **D3** | Lỗi placement/posture/insets; test foldable emulator/device và WindowManager hinge data. |
| **D4** | selectedNote vẫn là note-42 của A, draft không mất, không lộ data B, UI chuyển sang một-pane đúng. |
| **D5** | Focus/traversal từ list sang detail hợp lý, heading/context được nhận biết, không nhảy vào action nguy hiểm. |
| **D6** | Editor có scroll tới Save với IME, focus nằm ở control hợp lệ sau resize và không tự lưu. |

### Phần E — Tổ hợp và dữ liệu

| Câu | Đáp án |
|---|---|
| **E1** | Save có label đọc được, reach bằng scroll/TalkBack, không overlap/clip, enabled đúng và kích hoạt đúng một lần. |
| **E2** | **Đã lưu trên thiết bị / Chờ đồng bộ**; không nói **Đã đồng bộ** khi server chưa ACK. |
| **E3** | Không hiển thị/announce note title A, ACK A, hoặc bất kỳ dữ liệu A dưới phiên B. |
| **E4** | **Compose UI test** đủ kiểm checked state/click; **manual TalkBack** bổ sung lời đọc/focus, local test policy nếu nghiệp vụ phức tạp. |
| **E5** | Không. Một screenshot chỉ chứng minh một cấu hình/khía cạnh visual; phải test các môi trường còn lại. |
| **E6** | Local policy/formatter mỗi PR; instrumented semantics/editor smoke mỗi PR; nightly/manual font/RTL/tablet/TalkBack/API matrix theo rủi ro, ưu tiên tổ hợp khó. |

**Không cộng dồn các ca độc lập.** Đáp án E2 nói về một lần lưu offline của A, không suy từ E3 rằng B cũng có note đó; bài test E3 có setup tài khoản riêng.

### Mẫu ghi nhận kết quả thực hành

~~~text
Case: UI43 / E1
Config: API 35, en-XA, font 200%, 320dp, IME mở
Action: TalkBack swipe đến Save, kích hoạt một lần
Expected: Save reachable; no overlap; one callback
Actual: ...
Evidence: ...
Status: PASS / FAIL / NOT_RUN
~~~

**NOT_RUN phải được báo là chưa kiểm**, không được tự chuyển thành PASS vì một ca tương tự đã chạy. Khi thiết bị test không hỗ trợ font 200%, ghi mức thực tế và thiết bị thay thế cần kiểm.

## 27. Những lỗi thiết kế và kiểm thử phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ dùng screenshot 100% ở vi-VN | Bỏ lỗi TalkBack/font/RTL | Test nhiều trục |
| Icon chỉ có hình, không có label | TalkBack đọc “Button” | Nhãn action rõ |
| Icon trang trí vẫn có contentDescription | Đọc nhiễu, lặp | Với icon trang trí, dùng null |
| Card có nhiều nút nhưng merge tất cả semantics | Mất action độc lập | Giữ từng action focusable |
| Vẽ Box nhận pointerInput nhưng không có click semantics | Bàn phím/TalkBack khó thao tác | Button/clickable/toggleable |
| Mọi text in đậm đánh dấu heading | Heading navigation quá nhiều điểm | Chỉ heading có cấu trúc thực |
| Ép TalkBack focus mỗi recomposition | Focus nhảy, người dùng mất ngữ cảnh | Focus theo sự kiện có lý do |
| Không kiểm keyboard focus | Tab/Enter hoặc Switch Access không dùng được | Keyboard/device test |
| Dùng assertive liveRegion cho mọi WorkManager retry | Ngắt screen reader liên tục | Chỉ announce event cần thiết |
| Sau Save offline nói “Đã đồng bộ” | Thông tin sai | Phân biệt Room commit và server ACK |
| Trạng thái chỉ có chấm màu | Người dùng không nhận biết nghĩa | Text + semantics, contrast |
| Text size hard-code không tôn trọng sp/fontScale | Chữ nhỏ/không theo Settings | Material typography/sp |
| Tự nhân fontScale lần nữa | Chữ phóng đại quá mức | Để Compose áp dụng scaling |
| Giả định sp→dp luôn tuyến tính | Sai trên font scaling phi tuyến | Layout theo constraints thực |
| height(56.dp) với label dài | Cắt chữ hoặc action | heightIn(min)/wrap/scroll |
| Mọi Text maxLines=1 | Mất nội dung quan trọng | Cho xem đủ/chi tiết |
| Icon 24dp cũng chỉ có vùng chạm 24dp | Khó chạm, không đạt mục tiêu | Hit target ~48×48dp |
| Thay vì scroll, ẩn nút Save khi IME mở | Không hoàn thành tác vụ | Scroll/imePadding/insets đúng |
| Hard-code nhãn trong Composable | Không dịch được | stringResource/plurals |
| Chỉ test string tiếng Việt ngắn | Bản dịch dài tràn UI | en-XA, long labels |
| Bỏ plurals/formatter locale | Sai ngữ pháp/số/ngày | pluralStringResource/locale-aware |
| Tự reverse text để xử lý RTL | Phá Arabic/Latin/URL/số | Bidi engine/layout direction |
| Padding left/right cố định | Lỗi leading/trailing RTL | start/end |
| Lật logo/ảnh nội dung với RTL | Sai nội dung hình ảnh | Mirror chỉ icon hướng phù hợp |
| Ép LocalLayoutDirection rồi tuyên bố locale RTL đã hoàn tất | Chưa test TalkBack/IME/system locale | Device/pseudolocale test |
| Dùng model “tablet” quyết định luôn hai-pane | Multi-window hẹp làm tràn | WindowSizeClass/constraints |
| Chỉ kiểm ngưỡng width trên JVM | Không bắt overflow/hinge | Instrumented/device layout |
| Đặt nút trên separating hinge | Không thao tác được | WindowManager folding features |
| Resize làm mất selectedNote | Tác vụ bị gián đoạn | State ViewModel/SaveableState |
| Sau logout A, UI B phát announcement A | Rò dữ liệu cá nhân | Account scope và callbacks |
| Compose assertExists rồi coi action dùng được | Node có thể ngoài viewport | Scroll, assert displayed/action |
| Test mọi tổ hợp trên mỗi PR | CI chậm, khó ổn định | Pairwise + stress + nightly/manual |
| Không ghi font/TalkBack/locale/version | Không tái hiện bug | Evidence theo cấu hình |
| Accessibility Scanner không báo lỗi nên coi đạt | Bỏ UX/giọng đọc/focus | Manual TalkBack + semantics |

### Khi phát hiện lỗi, đặt đúng tầng sửa

Nếu một icon không có label, sửa **semantics của Composable** và thêm UI test. Nếu font 200% cắt title, sửa **layout constraints** rồi kiểm cùng locale. Nếu TalkBack announce cả 5 retry, sửa **UI event policy** và test fake StateFlow. Nếu note A xuất hiện dưới tài khoản B, phải sửa **account scoping ở repository/ViewModel/backend**; không chỉ giấu text trong UI.

## 28. Checklist nghiệm thu

### TalkBack và thao tác

- [ ] Screen title, headings, textfield labels được nhận biết.
- [ ] Icon-only button có tên hành động rõ, không chỉ “Button”.
- [ ] Icon trang trí không tạo node focus trống.
- [ ] Favorite/checkbox/switch có role và checked state phù hợp.
- [ ] Các hành động Open/Favorite/Delete tách được, không bị merge mất.
- [ ] TalkBack traversal có thứ tự dễ hiểu ở list/editor/dialog/two-pane.
- [ ] Focus không bị kẹt sau khi dialog đóng hoặc pane biến mất.
- [ ] Keyboard và công cụ hỗ trợ thao tác được trên controls tùy chỉnh.
- [ ] Touch targets custom đạt kích thước tối thiểu phù hợp khoảng 48dp.
- [ ] Announcement/save/sync không lặp hoặc đọc sai trạng thái.
- [ ] Dữ liệu của tài khoản trước không hiển thị/announce ở tài khoản mới.
- [ ] Đã có buổi kiểm TalkBack thật, không chỉ assertions tự động.

### Font, IME, bố cục

- [ ] Typography dùng sp/MaterialTheme và tôn trọng setting hệ thống.
- [ ] Không ép fontScale=1 hoặc nhân fontScale lần nữa.
- [ ] Layout không giả định sp→dp tuyến tính với scaling lớn.
- [ ] Có test các mức font thường, 160% và 200% khi OS hỗ trợ.
- [ ] Text quan trọng không bị cắt bởi maxLines hoặc height cố định.
- [ ] Nút Save/Xóa/Hủy vẫn reachable với font lớn + keyboard.
- [ ] Scroll, WindowInsets và imePadding được áp dụng nhất quán.
- [ ] Display size + font size lớn vẫn thao tác được.
- [ ] Light/dark/contrast giữ text và trạng thái có thể phân biệt.
- [ ] Touch area đo bằng vùng nhận input, không chỉ kích thước icon.

### Localization và RTL

- [ ] Text/semantics labels lấy từ resources, không hard-code ngoài ý muốn.
- [ ] vi/en resources, plurals, placeholders và formatter đã được kiểm.
- [ ] en-XA phát hiện được chuỗi dài và text chưa dịch.
- [ ] ar-XB/RTL được kiểm direction, start/end, icon và thứ tự đọc.
- [ ] Nội dung người dùng gồm Arabic/Latin/numbers không bị tự đảo ký tự.
- [ ] Chuyển app language không làm mất draft/selected note.
- [ ] Không chỉ ép LayoutDirection rồi tuyên bố toàn bộ RTL đã đạt.
- [ ] TalkBack labels/announcement cùng ngôn ngữ và dễ hiểu.
- [ ] Resource thiếu hoặc fallback được xác định rõ.

### Adaptive, test coverage và CI

- [ ] Compact/multi-window hẹp có một-pane hoặc bố cục phù hợp.
- [ ] Expanded/two-pane có focus traversal và context rõ.
- [ ] Foldable hinge không che text/control; posture change giữ data.
- [ ] Resize không làm mất ViewModel state, draft hoặc quyền truy cập note.
- [ ] Có local unit tests cho layout policy và mapping state.
- [ ] Có Compose tests cho semantics, checked state, disabled/click.
- [ ] Có device/emulator tests cho locale, font lớn, RTL và layout.
- [ ] Có ma trận 48 ca với fixtures độc lập, actual/expected rõ.
- [ ] Các tổ hợp stress được chạy theo kế hoạch, không tự đánh PASS khi NOT_RUN.
- [ ] CI giữ config/fixture ổn định, không dùng sleep tùy tiện.
- [ ] Bug report ghi Android API, TalkBack version, font/locale/window.
- [ ] Không dùng tài khoản thật, note cá nhân hoặc token production để test.
- [ ] Accessibility Scanner chỉ hỗ trợ phát hiện, không thay kiểm người dùng.

## 29. Tổng kết

Một UI Android có thể trông đúng khi chạy mặc định nhưng không sử dụng được khi **TalkBack bật**, **font 200%**, **chuỗi bản dịch dài**, **RTL**, hoặc **cửa sổ split-screen/foldable**. Vì vậy kiểm thử giao diện phải xác minh **ý nghĩa của control và trình tự thao tác**, **nội dung còn đọc được**, và **người dùng vẫn hoàn thành tác vụ** trong những cấu hình đã cam kết hỗ trợ.

Trong **Jetpack Compose**, Material3 và semantics cung cấp nền tảng cho nhãn, role, checked state, heading và accessibility actions. Không dùng custom pointer gesture thay clickable/toggleable mà quên semantics. TalkBack phải đọc được dữ liệu có nghĩa và không bị WorkManager/StateFlow announce liên tục; trạng thái “lưu local” không được đánh tráo thành “đã sync server”.

Với **font scaling phi tuyến trên Android 14+**, tránh fixed height quanh text và không tự ép fontScale. Với **localization**, thử vi-VN/en-US, pseudolocales **en-XA/ar-XB**, plural, placeholder và nội dung bidi. Với **adaptive**, dùng thông tin kích thước cửa sổ/hinge và kiểm cả tablet, split-screen, font lớn, bàn phím; resize không được xóa draft hoặc làm sai note scope.

**Local unit tests** xác minh policy/layout/format nhanh, **instrumented Compose tests** xác minh semantics và UI actions, còn **manual TalkBack/device tests** mới cho bằng chứng về lời đọc, focus và tương tác thực. Không đánh giá đạt chỉ từ một screenshot đẹp hoặc một con số coverage. Hãy hỏi cuối cùng: **“Người dùng ở cấu hình này có hiểu mình đang ở đâu, thực hiện được tác vụ và biết kết quả thật sự hay không?”**

## 30. Tài liệu tham khảo chính thức

- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility)
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics)
- [Android Developers — Accessibility services](https://developer.android.com/guide/topics/ui/accessibility)
- [Android Developers — Test your app's accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing)
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Compose testing APIs](https://developer.android.com/develop/ui/compose/testing/apis)
- [Android Developers — Compose testing cheatsheet](https://developer.android.com/develop/ui/compose/testing/cheatsheet)
- [Android Developers — Touch target size](https://developer.android.com/guide/topics/ui/accessibility/apps)
- [Android Developers — Android 14 nonlinear font scaling](https://developer.android.com/about/versions/14/features#non-linear-font-scaling)
- [Android Developers — Supporting different languages and cultures](https://developer.android.com/guide/topics/resources/localization)
- [Android Developers — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales)
- [Android Developers — Per-app language preferences](https://developer.android.com/guide/topics/resources/app-languages)
- [Android Developers — Adaptive layouts with Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive)
- [Android Developers — Window size classes](https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes)
- [Android Developers — Large screens and foldables](https://developer.android.com/guide/topics/large-screens/learn-about-foldables)
- [Android Developers — WindowManager](https://developer.android.com/jetpack/androidx/releases/window)
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Lifecycle-aware coroutines and Flow](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Gradle Managed Devices](https://developer.android.com/studio/test/gradle-managed-devices)







