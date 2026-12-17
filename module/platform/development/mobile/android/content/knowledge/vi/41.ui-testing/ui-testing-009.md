# Đánh giá ảnh chụp giao diện cùng giới hạn của so sánh ảnh

## 1. Bối cảnh: màn hình “Đã lưu” đẹp nhưng dữ liệu vẫn có thể sai

Trong ứng dụng học tập Android, người dùng mở một bài, nhập ghi chú và nhấn **Lưu**. Giao diện viết bằng **Kotlin và Jetpack Compose**, ViewModel cung cấp trạng thái qua StateFlow, Repository lưu bằng **Room** và WorkManager đồng bộ lên backend khi có mạng. UI có thể hiển thị ba thông điệp quan trọng:

- **Đã lưu trên thiết bị · Chờ đồng bộ:** Room đã commit nhưng server chưa xác nhận.
- **Đã đồng bộ:** mutation hiện tại đã nhận ACK hợp lệ và Room đánh dấu sạch.
- **Cần xử lý xung đột:** server từ chối một thay đổi do phiên bản từ thiết bị khác đã tiến lên.

Trong một pull request, lập trình viên sửa component `NoteSyncCard`. Chạy Compose Preview thấy giao diện vẫn giống trước. Một screenshot test cũng “xanh”. Nhưng một số người dùng thấy dòng “Chờ đồng bộ” bị cắt khi font lớn; ở máy khác, nút “Lưu” nằm sát cạnh dưới, khó chạm; một lỗi nghiệp vụ khác vẫn có thể khiến app hiển thị “Đã đồng bộ” khi mutation chưa được ACK.

Vậy **ảnh chụp giao diện chứng minh được gì, không chứng minh được gì, và nên đánh giá khác biệt giữa hai ảnh thế nào để tránh kết luận sai?**

Đó là trọng tâm của bài **“Đánh giá ảnh chụp giao diện cùng giới hạn của so sánh ảnh”**, thuộc chương **Kiểm thử giao diện**, mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Phạm vi mô-đun bao gồm Kotlin/Jetpack Compose, kiến trúc ViewModel và luồng dữ liệu, Room, đồng bộ offline bằng WorkManager, kiểm thử thiết bị, hiệu năng và phát hành Google Play.

**Mục tiêu bài:** thiết kế một bộ screenshot/golden tests hữu ích cho giao diện Android và quy trình review kết quả, không đánh đồng việc hai bitmap giống nhau với ứng dụng chạy đúng, có thể truy cập hoặc đã đồng bộ dữ liệu thật.

### 1.1. Sau bài này bạn có thể

1. Giải thích **golden/reference**, **actual**, **diff**, **pixel threshold**, image dimensions và screenshot approval.
2. Chọn đúng phạm vi capture: component Preview host-side, màn hình Compose trên emulator/device, hay UI đầy đủ của ứng dụng.
3. Tạo UI fixture deterministic tách khỏi network, Room, WorkManager, clock và session thật.
4. Thiết lập Compose Preview Screenshot Testing theo **cấu hình AGP tương thích**, không copy bừa DSL khác phiên bản.
5. Đánh giá ảnh bằng *reference – actual – diff – metadata*, không chỉ nhìn tỷ lệ phần trăm.
6. Phân biệt **false positive** do fonts/rendering/animation và **false negative** do threshold/masking/baseline sai.
7. Kiểm soát locale, font scale, density, screen bounds, color scheme, dynamic colors, animations, time, image loading, API level.
8. Biết khi nào cần **Compose semantics tests**, accessibility checks, device tests và data-layer tests bổ sung.
9. Lập ma trận screenshot có rủi ro cao nhưng tránh tích Descartes tất cả cấu hình.
10. Xử lý baseline update trong pull request mà không “accept all” để làm CI xanh.
11. Gắn screenshot test với release gate và nêu giới hạn về animation, scroll, TalkBack, window insets, tương tác.
12. Giải bài thực hành có phép tính diff và quyết định nên sửa UI, cập nhật baseline hay mở test khác.

### 1.2. Một dữ kiện xuyên suốt

Ví dụ trong bài dùng ứng dụng **Sổ tay khóa học** với ghi chú `N-42`, nội dung giả lập `"Ôn Kotlin Flow"` và trạng thái đồng bộ. Các hình minh họa được **mô tả bằng văn bản và kết quả giả lập**, không phải screenshot thật của một project đã build. Không có dữ liệu người học thật.

## 2. Screenshot testing là gì?

Theo Android Developers, **screenshot testing** là kiểm thử tạo ảnh mới từ UI đang render rồi so sánh với một **ảnh chuẩn đã được đánh giá và phê duyệt** (reference/golden). Khi khác biệt vượt quy tắc comparator, công cụ báo thất bại hoặc tạo báo cáo để con người xem xét.

~~~mermaid
flowchart LR
    A["UI code + fixture + renderer config"] --> B["Actual screenshot"]
    C["Approved reference/golden"] --> D["Image comparator"]
    B --> D
    D --> E["Difference metric + overlay"]
    E --> F{"Diff có chấp nhận được?"}
    F -->|"Regression"| G["Sửa UI/data fixture hoặc môi trường"]
    F -->|"Thay đổi có chủ đích"| H["Review & cập nhật golden"]
    F -->|"Nhiễu renderer"| I["Ổn định môi trường, rồi chạy lại"]
~~~

### 2.1. Ba ảnh quan trọng

| Ảnh | Ý nghĩa | Không được hiểu nhầm |
| --- | --- | --- |
| **Reference / golden** | Giao diện đã được duyệt với một **bộ điều kiện xác định** | Không mặc nhiên đúng về accessibility hay business logic |
| **Actual / new** | Kết quả render của code/fixture đang thử | Không nhất thiết là ảnh thực người dùng thấy trên mọi thiết bị |
| **Diff / heatmap / overlay** | Vùng sai khác màu hoặc vị trí giữa reference và actual | Không tự nói khác biệt đó là lỗi hay thay đổi được phép |

**Luồng review:** xác minh baseline gốc có đúng yêu cầu → xem actual/diff → tìm nguyên nhân → quyết định **sửa bug** hoặc **chấp nhận thay đổi có chủ đích và cập nhật golden**. Nếu hai ảnh khác nhau, screenshot test fail **chưa đồng nghĩa code sai**; nếu hai ảnh giống nhau, test pass **chưa đồng nghĩa app đúng**.

### 2.2. Screenshot test khác snapshot test dữ liệu

Trong Android UI, tên gọi rõ là **screenshot test** khi đầu vào là ảnh render. “Snapshot test” cũng có thể chỉ việc so sánh text/JSON/serialized tree, vì vậy nên ghi rõ **ảnh/golden** trong test plan.

Ví dụ:

~~~text
Screenshot:
  Golden PNG -> Actual PNG -> image differ.

Compose semantics:
  onNodeWithTag("note-status").assertTextEquals(
      "Đã lưu trên thiết bị · Chờ đồng bộ"
  )

Room data:
  note.pendingSync == true
  outbox chứa mutationId hiện tại.
~~~

Ba phép kiểm tra trả lời **ba câu hỏi khác nhau**: mắt người thấy gì, cây semantics nói gì, dữ liệu thực có đúng không.

### 2.3. Screenshot thích hợp để phát hiện điều gì?

- Màu sắc, typography, padding, border, shadow, icon size, bố cục.
- Text bị cắt hoặc wrap bất thường ở màn nhỏ/font scale lớn.
- Lỗi responsive khi đổi kích thước cửa sổ, chế độ landscape/tablet.
- Mất icon, sai trạng thái visual, background sai chủ đề sáng/tối.
- Sự thay đổi không chủ đích sau nâng cấp Compose/Material/theme/assets.
- Khoảng cách và hierarchy bị lệch giữa component phiên bản cũ/mới.

**Điều kiện:** ảnh reference phải đúng và có bao phủ **trạng thái cần quan tâm**. Một ảnh “pending” không thể phát hiện màu “conflict” sai nếu bộ test không bao giờ render conflict.

## 3. Những điều ảnh giống nhau không thể chứng minh

Một bitmap chỉ chứa **pixel ở thời điểm capture**, không chứa ý nghĩa đầy đủ của UI.

| Lỗi hoặc yêu cầu | Vì sao screenshot có thể không bắt? | Test bổ sung |
| --- | --- | --- |
| Nút `Lưu` không gọi Repository | Hình nút giống hệt | Compose click + fake callback/Repository |
| TalkBack đọc “Button” mà thiếu label | Semantics không hiển thị trong bitmap | Accessibility/semantics tests, manual TalkBack |
| Focus order bằng keyboard/switch sai | Ảnh không thể hiện thứ tự focus | Device focus traversal test |
| Vùng chạm quá nhỏ dù icon nhìn ổn | Touch target có thể khác diện tích pixel | Touch-target bounds/interaction |
| UI báo “Đã đồng bộ” sai so với Room | Golden có thể ghi đúng chính **trạng thái sai** | ViewModel/data-layer tests + domain invariants |
| HTTP gửi ghi chú lặp sau timeout | Ảnh có thể hoàn toàn không đổi | MockWebServer/backend idempotency test |
| Crash khi nhập Unicode đặc biệt | Fixture ảnh không có chuỗi đó | Input/locale/Unicode instrumentation |
| Ngắt mạng làm UI giữ loading mãi | Ảnh chụp ở state giả được dựng sẵn | Repository/WorkManager/Flow integration |
| Animation giật, jank, drop frames | Một frame tĩnh không cho biết cadence | Macrobenchmark/JankStats/trace |
| Scroll không tới nút cuối hoặc phần tử bị che | Screenshot chỉ capture viewport hiện tại | Compose scroll/interactions và device test |
| Màn khóa hoặc notification che nội dung | Host/OS overlays ngoài scope Preview | On-device E2E khi cần |
| Thay đổi font scaling của hệ thống | Golden ở `fontScale=1` chưa bao phủ | Chạy cấu hình font-scale khác và test accessibility |

**Quy tắc:** screenshot là một **loại bằng chứng về cách vẽ**, không phải bằng chứng duy nhất về chức năng, riêng tư, hiệu năng hay trải nghiệm người dùng.

### 3.1. Tránh một kết luận nguy hiểm

Giả sử ViewModel có bug:

~~~kotlin
// CỐ Ý SAI: Worker vừa gửi request đã kết luận synced,
// không chờ ACK/Room cập nhật đúng mutation.
val uiState = NoteUiState(
    text = "Đã đồng bộ",
    pending = false
)
~~~

Screenshot test dựng đúng `NoteUiState(pending=false)` và so sánh golden “Đã đồng bộ” sẽ **pass**. Nó chỉ chứng minh component render **đầu vào giả** như mong đợi. Để kiểm tra **đầu vào đó có đúng**, cần test ViewModel/Repository/Room/ACK.

### 3.2. Giao diện đẹp không thay truy cập được

Một nút chỉ có icon “Lưu” có thể hiển thị hoàn hảo nhưng thiếu contentDescription; screen reader không đọc được tên hành động. Golden so màu không kiểm tra semantics. Kiểm thử cần kiểm tra **nhãn, vai trò, click action, focus, dynamic font scale, contrast và cỡ touch target** bằng phương pháp phù hợp; một số yêu cầu còn cần đánh giá thủ công với TalkBack hoặc thiết bị hỗ trợ.

## 4. Ba phạm vi capture khác nhau

| Phạm vi | Nền tảng chạy | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Compose Preview screenshot** | Host JVM + Layoutlib renderer | Nhanh, dễ tạo nhiều state/size/theme; tốt cho component | Không phải pipeline render/OS thật của mọi thiết bị; Preview không thay Activity/permissions |
| **Robolectric/host-side screenshots** | JVM với Robolectric Native Graphics hoặc framework tương ứng | Mô phỏng được nhiều lớp Android hơn Preview | Một số rendering/native/OS features khác thiết bị thật |
| **Instrumented screenshot** | Android emulator/thiết bị | Capture gần điều kiện thực: font/device/insets/status bar/IME | Chậm hơn, nhạy OS, GPU, emulator image, locale, CI hardware |
| **Full E2E screenshot** | App đang tương tác với backend/test environment | Kiểm tra ảnh trong luồng ứng dụng | Nhiều nguồn flakiness, khó gán nguyên nhân, vẫn không thay semantics |

Android Developers phân biệt **Layoutlib** trong Compose Preview host-side với **Robolectric Native Graphics (RNG)** hoặc **instrumented** screenshot tests. Vì vậy cùng composable có thể cho ảnh không hoàn toàn đồng nhất giữa các công cụ/host. **Không** lấy golden của một renderer rồi tùy ý so pixel-perfect với actual từ renderer khác. 

### 4.1. Chọn phạm vi gần yêu cầu nhất

- **Kiểm tra padding/chữ/màu của `NoteSyncCard`:** Compose Preview screenshot.
- **Kiểm tra insets/nút bị che khi bàn phím xuất hiện:** instrumented/device test.
- **Kiểm tra button click/callback:** Compose UI test.
- **Kiểm tra “pending” lấy từ Room sau restart:** Repository/Room/Flow + UI instrumentation.
- **Kiểm tra typography trên API level/launcher cụ thể:** device matrix theo rủi ro.
- **Kiểm tra animation mượt:** benchmark/trace, không chỉ một frame.

### 4.2. Screenshot “toàn màn” phải xác định crop

Screenshot của một `Composable`, screenshot root Activity, screenshot window decor và ảnh `adb screencap` có thể có **kích thước và nội dung khác nhau**: system bars, notch/cutout, navigation bar, IME, overlays. Ngay từ tên golden phải định nghĩa vùng capture, ví dụ **“component only, 360dp width”** hoặc **“Activity content including edge-to-edge insets”**. Không so ảnh bao gồm status bar với ảnh không có status bar như hai biến thể của cùng test.

## 5. Nguyên tắc chọn trạng thái ảnh: một mẫu thật sự đại diện

Ứng dụng học tập dùng một UI state cho ghi chú:

~~~kotlin
sealed interface NoteSyncVisualState {
    data object LocalPending : NoteSyncVisualState
    data object Synced : NoteSyncVisualState
    data object Conflict : NoteSyncVisualState
    data object Error : NoteSyncVisualState
}
~~~

Mỗi state có một nguy cơ visual riêng:

| State | Điều ảnh cần thể hiện | Điểm rủi ro |
| --- | --- | --- |
| `LocalPending` | Nhãn “Đã lưu trên thiết bị · Chờ đồng bộ” rõ ràng | Text dài, wrap, badge quá nhỏ |
| `Synced` | “Đã đồng bộ” khác về thông điệp, không lạm dụng màu | Nhầm trạng thái khi người dùng vừa sửa |
| `Conflict` | Callout cần xử lý và CTA rõ ràng | Nhãn dài, hành động bị che |
| `Error` | Lý do và đường thử lại/đến màn chi tiết | Quá nhiều text dẫn đến clipping |

**Không** gộp cả bốn thành một golden “đại diện”, cũng không cần chụp 4 state × 3 themes × 5 sizes × 4 locales × 3 font scales = **720 ảnh** nếu nhiều tổ hợp chỉ cho kết quả trùng lặp. Thay vào đó, chọn một bộ **có lý do phát hiện lỗi khác nhau**.

### 5.1. Ví dụ tập 9 ảnh chọn lọc

| ID | State | Cấu hình | Mục tiêu kiểm tra |
| --- | --- | --- | --- |
| **VIS-01** | Pending | phone 360dp, light, vi, fontScale 1.0 | Baseline trạng thái phổ biến |
| **VIS-02** | Pending | phone 320dp, light, vi, fontScale 1.0 | Chữ dài tại màn nhỏ |
| **VIS-03** | Pending | phone 360dp, light, vi, fontScale 2.0 | Không cắt khi chữ lớn |
| **VIS-04** | Synced | phone 360dp, dark, vi, 1.0 | Màu/contrast với dark mode |
| **VIS-05** | Conflict | phone 360dp, light, vi, 1.3 | Dòng giải thích và CTA |
| **VIS-06** | Error | phone 360dp, light, en, 1.0 | Locale khác/line breaks |
| **VIS-07** | Pending | tablet 840dp, light, vi, 1.0 | Layout không bị kéo dài sai |
| **VIS-08** | Conflict | tablet 600dp, dark, vi, 1.0 | CTA trong bố cục rộng |
| **VIS-09** | Pending | landscape phone, light, vi, 1.0 | Viewport thấp, insets (device) |

Các số `320/360/600/840dp` là **cấu hình giả định của bộ test**, không phải nhãn phân loại thiết bị cứng áp dụng cho mọi màn. `fontScale=2.0` dùng để kiểm tra khả năng mở rộng; trên các API Android mới, scaling có thể **phi tuyến**, vì vậy host preview không thay việc kiểm tra font size thực trên thiết bị.

### 5.2. Nguyên tắc pairwise và rủi ro

Không chụp tất cả tổ hợp. Chọn:

1. Mỗi **UI state nguy hiểm** ít nhất một ảnh.
2. Mỗi **đặc tính có nguy cơ layout** một số ảnh: text dài, width nhỏ, font scale lớn, locale, dark mode.
3. Một vài **tổ hợp tương tác mạnh**: conflict + text lớn; pending + narrow width.
4. Một số **device E2E** nơi Preview không thể kiểm tra insets, keyboard hoặc accessibility.
5. Khi bug thực phát hiện ở một cấu hình, thêm regression golden cho **chính cấu hình đó** và xem có cần mở rộng gần đó.

**Chọn test theo khả năng phát hiện lỗi**, không theo số lượng PNG. Nếu sửa typography, VIS-02/VIS-03 quan trọng hơn 10 golden desktop cùng fontScale 1. Nếu sửa dark scheme, VIS-04/VIS-08 lên ưu tiên.


## 6. Thiết kế fixture deterministic trước khi nghĩ đến pixel diff

Ảnh được so sánh đáng tin khi **cùng UI state, renderer và cấu hình**. Nếu reference chứa tên người dùng lúc 10:03 còn actual chứa 10:04, comparator có thể báo lỗi dù code UI không hề thay đổi.

### 6.1. Những nguồn không xác định thường gặp

| Nguồn thay đổi | Tình huống dễ gây nhiễu | Chiến lược |
| --- | --- | --- |
| **Clock/time** | “Vừa xong” đổi thành “1 phút trước” | Inject fake clock + fixed `Instant` |
| **Random ID/counter** | Số lượt học khác khi test chạy lại | Dùng fixture/hard-coded ID giả |
| **Network/API** | Backend trả ghi chú mới hoặc error | UI Preview nhận immutable `UiState`, không gọi mạng |
| **Room/Flow** | Load bất đồng bộ, trạng thái screenshot khi chưa ổn định | Render pure state; integration test tách riêng |
| **WorkManager** | Job có thể chạy ngay giữa lúc capture | Không chạy Worker trong Preview |
| **Async image loading** | Placeholder, ảnh thật, lỗi ảnh ở các frame khác nhau | Dùng asset test ổn định, painter fake và chờ idle phù hợp |
| **Animation/transitions** | Screenshot đúng frame bắt đầu/kết thúc tùy timing | Disable/seek animations hoặc chụp trạng thái cố định |
| **System bars/IME** | Insets/bàn phím xuất hiện khác | Cố định viewport, trạng thái IME, thiết bị và capture scope |
| **Font version/fallback** | Glyph tiếng Việt đổi rasterization | Khóa font/config/runner; test thật theo locale |
| **Density/fontScale** | Chiều rộng pixel và xuống dòng đổi | Metadata rõ `density`, `fontScale` và bounds |
| **Color/dynamic theme** | Màu nền theo wallpaper khác | Theme explicit/fake palette khi so golden |
| **Dark mode** | Theme lấy từ hệ thống runner | Set `uiMode`/App theme trong fixture |
| **Locale/time zone** | `1.000`/`1,000`, ngày, nhãn đổi | Fixed `Locale`, `ZoneId`, strings thực |
| **API/OS/host** | Font anti-alias, shadow, clipping khác | Pin runner image/AGP/engine; review diff platform |
| **Scroll position** | Chụp viewport ở vị trí khác | Đặt initial scroll/size; semantic test scroll riêng |
| **Async coroutines** | UI đang loading rồi chuyển Ready bất chợt | Hoàn tất state preparation trước capture |
| **Accessibility settings** | Font weight, contrast, reduced animation | Cố định cấu hình hoặc cố ý tạo variant riêng |

Không nên khắc phục một test nhiễu bằng cách tăng threshold thật lớn rồi bỏ qua mọi khác biệt. Hãy **xác định nguồn thay đổi**, cố định trong test hoặc quyết định đó là cấu hình độc lập cần thêm golden.

### 6.2. Đầu vào UI độc lập ViewModel

Tách Composable thuần để có thể tạo screenshot từ trạng thái giả định:

~~~kotlin
enum class SyncVisualState {
    PENDING,
    SYNCED,
    CONFLICT,
    ERROR
}

data class NoteCardVisualData(
    val title: String,
    val content: String,
    val status: SyncVisualState,
    val statusDetail: String
)
~~~

Hàm component (minh họa Material3):

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun NoteSyncCard(
    data: NoteCardVisualData,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    Card(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement =
                Arrangement.spacedBy(8.dp)
        ) {
            Text(text = data.title)
            Text(text = data.content)
            Text(
                text = data.statusDetail,
                modifier = Modifier.testTag("sync-status")
            )

            Button(
                modifier = Modifier.testTag("save-note"),
                onClick = onSave
            ) {
                Text("Lưu")
            }
        }
    }
}
~~~

**Vì sao không đặt repository trong component?**

~~~kotlin
// CỐ TÌNH SAI về khả năng kiểm thử:
// @Composable
// fun NoteSyncCard() {
//     val vm = ...          // Tự tạo client/VM trong component
//     val body = vm.observeRemoteNote() // Có network/timing thật
//     Text(body)
// }
~~~

Khi đầu vào là `NoteCardVisualData`, screenshot test kiểm tra cách **trình bày trạng thái**, còn ViewModel/Repository có thể test riêng việc tạo **đúng trạng thái** từ Room, WorkManager và backend ACK. Đồng thời composable được tái sử dụng trên màn hình thực.

### 6.3. Fixture bất biến và có tên gợi nghĩa

~~~kotlin
object NotePreviewFixtures {

    val pending = NoteCardVisualData(
        title = "Ghi chú bài học Kotlin Flow",
        content = "Ôn lại StateFlow và retry khi mất mạng.",
        status = SyncVisualState.PENDING,
        statusDetail =
            "Đã lưu trên thiết bị · Chờ đồng bộ"
    )

    val synced = pending.copy(
        status = SyncVisualState.SYNCED,
        statusDetail = "Đã đồng bộ"
    )

    val conflict = pending.copy(
        status = SyncVisualState.CONFLICT,
        statusDetail =
            "Có phiên bản khác trên thiết bị khác. " +
                "Xem lại trước khi ghi đè."
    )

    val longContent = pending.copy(
        title =
            "Ghi chú về cách xử lý trạng thái bất đồng bộ " +
                "trong một bài học rất dài",
        content =
            "Trường hợp này có nhiều dòng mô tả để kiểm tra " +
                "giới hạn bố cục, wrap và vị trí nút Lưu."
    )
}
~~~

Fixture gồm **dữ liệu giả có chủ đích**, không copy snapshot production. Đừng gán `LocalDate.now()`, `UUID.randomUUID()` hay câu quảng cáo/feature flag lấy mạng vào fixture.

### 6.4. Trạng thái đang tải cũng nên có hợp đồng riêng

Một màn thật có thể trải qua `Loading → Pending → Synced`. Ảnh chụp ở `Loading` không được đem so với golden `Pending` rồi gọi là layout regression. Để kiểm tra **tốc độ/trình tự chuyển trạng thái**, cần instrumented UI/state test; screenshot chỉ đánh giá **một trạng thái được chọn**.

Nếu cần screenshot của loading skeleton: cố định animation ở một phase/tắt shimmer; nếu mục tiêu là đánh giá **độ mượt**, chụp một frame không đủ bằng chứng.

## 7. Compose Preview Screenshot Testing với AGP test suites

### 7.1. Lưu ý phiên bản (tính đến tháng 12/2026)

Tài liệu Android Developers đã chuyển hướng cấu hình **Compose Preview Screenshot Testing** sang **Android Gradle Plugin (AGP) test suites**. Từ hướng dẫn về **AGP 9.5.0-alpha03+** và **Compose Screenshot Engine `0.0.1-alpha16`**, test suites có DSL tích hợp. Plugin độc lập **`com.android.compose.screenshot`** ở các nhánh AGP thấp hơn được đánh dấu **không còn duy trì** trong hướng dẫn hiện hành.

- Đây là **tính năng experimental**, API/DSL và task names có thể thay đổi theo bản AGP/engine thực tế.
- **Không tự nâng AGP của dự án học tập chỉ vì bài này**: với dự án đang dùng AGP thấp hơn, dùng hướng dẫn tương thích hoặc chọn công cụ screenshot khác; quyết định upgrade là một thay đổi build độc lập có test.
- Cấu hình dưới đây **minh họa** cho nhánh AGP test suites. Trong thực tế phải đối chiếu cùng lúc AGP, JDK, Kotlin, Compose compiler, Screenshot Engine và Android Studio release đang dùng.
- Không copy một ví dụ cấu hình **plugin standalone** sang project **test suites** rồi kết luận lỗi do Kotlin.

### 7.2. Bật cờ experimental trong dự án phù hợp

Trong `gradle.properties` của dự án hỗ trợ test suites:

~~~properties
android.experimental.enableScreenshotTest=true
android.experimental.testSuiteSupport=true
~~~

Trong `build.gradle.kts` của module Android:

~~~kotlin
android {
    testOptions {
        screenshotTests.create("screenshotTest") {
            // Ví dụ từ nhánh hướng dẫn AGP test suites.
            engineVersion = "0.0.1-alpha16"

            // Thay bằng build variant thực sự tồn tại.
            targetVariants.add("demoDebug")

            dependencies {
                implementation(
                    libs.androidx.compose.ui.tooling
                )
                implementation(
                    "com.android.tools.screenshot:" +
                        "screenshot-validation-api:0.0.1-alpha16"
                )
            }
        }
    }
}
~~~

Đây là **fragment cấu hình**, không có nghĩa project hiện có sẵn `libs.androidx.compose.ui.tooling` hay variant `demoDebug`. Nếu app chỉ có `debug`, cần cấu hình đúng tên variant và task. Cần có Compose enabled và JDK phù hợp; xem **tài liệu theo phiên bản** trong phần tham khảo cuối bài.

### 7.3. Chọn Composable Preview để tạo golden

Ví dụ trong source set `app/src/screenshotTest/kotlin/...`:

~~~kotlin
import android.content.res.Configuration
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview
import com.android.tools.screenshot.PreviewTest

@PreviewTest
@Preview(
    name = "pending_vi_light_360",
    widthDp = 360,
    heightDp = 240,
    fontScale = 1.0f,
    locale = "vi",
    showBackground = true
)
@Composable
fun PendingNoteGolden() {
    MaterialTheme(colorScheme = lightColorScheme()) {
        Surface {
            NoteSyncCard(
                data = NotePreviewFixtures.pending,
                onSave = {}
            )
        }
    }
}

@PreviewTest
@Preview(
    name = "conflict_vi_largeFont_360",
    widthDp = 360,
    heightDp = 280,
    fontScale = 1.3f,
    locale = "vi",
    showBackground = true
)
@Composable
fun ConflictNoteGolden() {
    MaterialTheme(colorScheme = lightColorScheme()) {
        Surface {
            NoteSyncCard(
                data = NotePreviewFixtures.conflict,
                onSave = {}
            )
        }
    }
}

@PreviewTest
@Preview(
    name = "synced_dark_360",
    uiMode = Configuration.UI_MODE_NIGHT_YES,
    widthDp = 360,
    heightDp = 240,
    locale = "vi",
    showBackground = true
)
@Composable
fun SyncedDarkNoteGolden() {
    MaterialTheme(colorScheme = darkColorScheme()) {
        Surface {
            NoteSyncCard(
                data = NotePreviewFixtures.synced,
                onSave = {}
            )
        }
    }
}
~~~

**Các giới hạn phải hiểu:**

1. `@PreviewTest` đánh dấu preview được đưa vào screenshot suite; `@Preview` xác định cấu hình.
2. `MaterialTheme` mặc định ở đây chỉ là minh họa; trong app thật dùng **theme sản phẩm** thống nhất để golden bắt lỗi màu/typography thật. Nếu theme dùng dynamic colors, đặt palette cố định cho golden hoặc tạo variant xác định.
3. `locale="vi"` cố định locale môi trường preview; chuỗi văn bản fixture đã viết tiếng Việt nhưng app production nên lấy từ `strings.xml`. Kiểm thử locale phải dùng **resource string thật** để phát hiện thiếu translation/line wrap.
4. `onSave = {}` là no-op chỉ để render. Nó **không kiểm thử click**; Compose interaction test phải dùng callback fake để assert click.
5. Nếu font/size thay đổi làm text vượt chiều cao `240dp`, screenshot có thể bị crop; nên chọn preview bounds có mục tiêu rõ. Với bài kiểm tra full screen, dùng layout thật và test cắt chữ trên device.
6. Nếu `AppTheme` của sản phẩm có phụ thuộc vào Android context/runtime resource chưa chạy trong Layoutlib, dùng preview parameter/fake phù hợp; không tắt toàn bộ tính năng rồi duyệt golden khác production.

### 7.4. Tạo và xác minh ảnh tham chiếu

Theo hướng dẫn **AGP test suites** cho variant `demoDebug` và suite `screenshotTest`, Gradle task ví dụ trên Windows:

~~~powershell
# Khi đã cấu hình đúng AGP test suites/variant.
gradlew updateScreenshotTestDefaultDemoDebugTestSuite

# So Actual và Reference; thất bại sẽ tạo báo cáo diff.
gradlew testScreenshotTestDefaultDemoDebugTestSuite
~~~

- Task **update** render và ghi/sửa **reference images**; **không** chạy bừa nó trong bước xác minh regression.
- Task **test** render actual và so với references; mismatch cần review.
- Reference path ví dụ: `app/src/screenshotTestDefaultDemoDebug/reference/`.
- Report path ví dụ: `app/build/reports/tests/testScreenshotTestDefaultDemoDebugTestSuite/index.html`.
- Nếu source set/variant/suite name khác, task và thư mục cũng khác. Xem tasks được sinh theo version thay vì copy path ví dụ như một chuẩn bất biến.
- Khi dự án dùng standalone plugin cũ, task thường có dạng `updateDebugScreenshotTest` và `validateDebugScreenshotTest`. **Không tráo** hai nhóm task.

**Trong phạm vi bài STEP 4 này không thực thi bất kỳ Gradle command nào.** Lệnh chỉ để người học nhận biết quy trình khi tạo dự án Android thực.

### 7.5. Không ghi đè baseline để “chạy xanh”

Quy trình đúng:

~~~text
(1) Có golden đã được duyệt.
(2) Chạy verify trên code mới.
(3) Nếu fail: mở report Reference/Actual/Diff.
(4) Tìm xem khác biệt là:
      - bug UI cần sửa,
      - thay đổi thiết kế có chủ đích,
      - nhiễu renderer/cấu hình,
      - baseline cũ vốn sai.
(5) Sửa root cause hoặc trình duyệt golden thay đổi.
(6) Review reference PNG diff trong PR.
(7) Verify lại trên môi trường runner ổn định.
~~~

Quy trình sai:

~~~text
CI báo 30 screenshot khác.
Lập trình viên: "Chắc tại thay Material3."
Chạy update toàn bộ goldens.
Commit PNG mới không mở report.
CI xanh.
=> Có thể vô tình hợp thức hóa lỗi bị cắt chữ hoặc nút biến mất.
~~~

**Reference approval là một quyết định review thiết kế**, không chỉ thao tác kỹ thuật. Với các màn quan trọng như xác nhận thanh toán, quyền riêng tư, cảnh báo xung đột hoặc mất dữ liệu, review phải có người hiểu yêu cầu nghiệp vụ.

## 8. Pixel differ: công thức đo khác biệt và giới hạn của ngưỡng

### 8.1. Một chỉ số đơn giản để học

Giả sử ảnh có kích thước cố định `W × H` pixel. Một comparator giản lược đếm pixel “khác” nếu độ lệch kênh màu vượt ngưỡng `ε`. Tỉ lệ pixel sai khác:

\[
D = \frac{N_{\text{different pixels}}}{W \times H} \times 100\%
\]

Trong đó:

- `W`, `H` là kích thước **actual và reference phải tương thích**.
- `N_different` là số pixel được công cụ xác định khác theo **quy tắc so màu đã định nghĩa**.
- `ε` là tolerance **cho mỗi pixel**, còn `D` là tỷ lệ pixel khác trên tổng; chúng là **hai tham số khác nhau**.
- Công cụ thực tế có thể tính **tổng cường độ sai khác**, structural similarity (SSIM), perceptual difference hoặc một hàm khác. **Không suy rằng mọi công cụ dùng đúng công thức D này**.

### 8.2. Ví dụ số liệu có thể kiểm tra bằng tay

Ảnh golden và actual cùng kích thước **360 × 800 pixels**:

\[
N = 360\times800 = 288{,}000\ \text{pixels}
\]

| Trường hợp | Pixel khác | Tỷ lệ D | Nếu cấu hình cho phép tối đa 0,5% |
| --- | ---: | ---: | --- |
| A — icon 24×24 mất hoàn toàn | 576 | **0,2%** | **PASS**, dù có thể là lỗi nghiêm trọng |
| B — nhiễu font anti-alias | 1.440 | **0,5%** | PASS nếu quy tắc là ≤0,5%; cần xác minh cause |
| C — nút bị dịch/đổi màu lớn | 4.320 | **1,5%** | **FAIL** |
| D — ảnh đổi kích thước 360×800 → 360×780 | Không dùng D trực tiếp | Dimension mismatch | **FAIL** trước pixel compare |

**Cảnh báo:** Các con số là **fixture giả định** theo phép đếm pixel khác. Một icon mất có thể tạo số pixel khác không đúng 24×24 vì viền trong suốt, anti-alias và background; ở bài tập dùng **576** là con số đầu vào cố định để tính.

### 8.3. Hai sai lầm ngược nhau

**False positive (báo lỗi khi UI vẫn chấp nhận được):**

- Font anti-alias khác vì golden tạo trên macOS, actual render trên Linux CI.
- Shadow thay đổi vài pixel vì renderer/driver khác.
- System font weight/emoji fallback khác nhưng layout/meaning không đổi.
- Đồng hồ, ảnh tải mạng, animations ở frame khác.
- Status bar hoặc keyboard xuất hiện trong actual nhưng không có ở reference.

**False negative (bỏ sót lỗi thật):**

- Comparator cho tolerance quá rộng nên icon nhỏ mất vẫn PASS.
- Vùng có lỗi bị **mask toàn bộ** vì test coi là dữ liệu động.
- Baseline được cập nhật sau bug, nên actual giống golden sai.
- Test chỉ capture state `Synced` nên không thấy trạng thái `Conflict` bị cắt.
- Golden kiểm tra component Preview, trong app thật insets/IME che nút.
- Cả reference lẫn actual đều chứa **text sai nghiệp vụ** vì fixture đã sai.
- Actual render một font thay thế trông giống nhưng semantics thiếu label vẫn không được phát hiện.

**Đặc biệt:** Một ảnh có `D=0%` chỉ nói bitmap khớp theo comparator, **không bảo đảm** nút có thể chạm, order focus đúng, server đã ACK hay dữ liệu riêng tư đã được bảo vệ.

### 8.4. Khi nào một threshold phù hợp?

Không có ngưỡng 0,5%, 1%, 5% dùng được cho tất cả dự án:

- Component chứa **icon trạng thái nhỏ nhưng quan trọng**: ngưỡng tổng vùng rộng có thể che bug; cần ROI/crop/semantics assertion riêng.
- Ảnh text nhiều: anti-alias gây nhiều khác biệt nhỏ; phải kiểm soát font/host trước khi tăng tolerance.
- UI ảnh/video/bản đồ: ảnh nền động làm pixel-perfect khó dùng; mock asset hoặc chọn test cấu trúc phù hợp.
- UI giao dịch/cảnh báo: ưu tiên fail khi có khác biệt nhỏ ở vùng critical, kết hợp semantic checks.

**Ngưỡng là một trade-off**, không phải thước đo trực tiếp “% chất lượng thiết kế”. Khi thêm threshold, test nên có **negative control**: cố tình bỏ một icon/nút/label quan trọng xem test có fail hay không.

### 8.5. Một chỉ số khác: mean absolute error (MAE)

Nếu comparator so RGB theo sai khác tuyệt đối trung bình:

\[
\operatorname{MAE}
= \frac{1}{3WH}
\sum_{x=1}^{W}\sum_{y=1}^{H}
\sum_{c\in\{R,G,B\}}
\left|I_{xyc}-G_{xyc}\right|
\]

`I` là actual, `G` là golden, mỗi channel có thể nằm trong 0–255. MAE thấp vẫn có thể bỏ qua một biểu tượng quan trọng nếu diện tích nhỏ so với cả ảnh. **Không** so `D=0,5%` trực tiếp với `MAE=0,5` như thể cùng đơn vị.

### 8.6. Dimension mismatch là một lỗi phân loại khác

Nếu reference `360×800` nhưng actual `360×780`, không được crop bừa 20 pixels hoặc resize để ép hai ảnh bằng nhau. Cần xác minh:

1. UI bounds có thực sự thay đổi do code và gây clipping?
2. Runner density/fontScale/API có khác?
3. Capture scope có khác (system bar/cutout)?
4. Có thay đổi chủ đích về kích thước preview?

**Chỉ chấp nhận đổi golden dimensions** khi yêu cầu thiết kế và capture configuration mới đã được xem xét; tránh normalize che một regression về layout.

## 9. Kiểm soát baseline theo cấu hình, không theo tên file ngẫu nhiên

### 9.1. Reference phải gắn với “hợp đồng môi trường”

Mỗi golden nên có metadata đủ truy vết:

~~~yaml
# Minh họa metadata trong test plan, không phải cấu hình
# mà screenshot engine bắt buộc đọc từ YAML này.
id: VIS-03
component: NoteSyncCard
state: pending
variant: demoDebug
capture: ComposePreview
renderer: Layoutlib
widthDp: 360
heightDp: 280
fontScale: 2.0
locale: vi
uiMode: light
density: fixed-by-renderer-config
theme: AppThemeNoDynamicColor
fixtureVersion: 3
engine: screenshot-test-suite-version-locked
reviewedDesignVersion: note-card-v5
~~~

**Không đặt định danh người dùng thật, token hay ghi chú nhạy cảm trong golden.** PNG/CI artifacts có thể được chia sẻ rộng trong nhóm. Fixture phải là dữ liệu giả không nhận dạng.

### 9.2. Giữ reference trong cùng hệ sinh thái version

Nếu team có hai đường chạy:

~~~text
Dev machine:
  Windows, JDK X, AGP A, renderer R1

CI:
  Linux, JDK Y, AGP B, renderer R2
~~~

thì pixel rendering có thể lệch dù Kotlin code giống. Cách quản trị:

- **Reference generation và validation trên môi trường thống nhất** (thường CI container/runner image được pin), hoặc dùng tolerance có căn cứ.
- Pin AGP, Kotlin, Compose, font resources, engine/test dependencies trong build config.
- Không trộn golden tạo bởi emulator API 35 với actual trên API 37 mà vẫn gọi “pixel-perfect cùng điều kiện”.
- Ghi ngày/commit/preview ID và cấu hình khi một baseline được review.
- Khi toolchain được upgrade, lập **đợt rebaseline riêng** để phân biệt rendering drift với thay đổi UI thật.

### 9.3. Đặt tên và lưu trữ

Thực tế screenshot engine tự quản lý tên/path reference. Trong **test plan** nên dùng ID dễ hiểu, chẳng hạn:

~~~text
VIS-01 note_pending_vi_360_light_1x
VIS-03 note_pending_vi_360_light_2x
VIS-04 note_synced_vi_360_dark_1x
VIS-05 note_conflict_vi_360_light_1.3x
~~~

Không đổi tên các `@PreviewTest` function hoặc preview configuration tùy tiện: tên/metadata có thể tham gia việc map tới golden. Trong tooling hiện hành, đổi tên preview test có thể khiến công cụ coi reference cũ bị thiếu và cần tạo reference mới. Review cả **xóa ảnh cũ** lẫn **tạo ảnh mới**, tránh vô tình mất coverage.

### 9.4. Quản lý số lượng ảnh và binary files

Golden PNG là binary; khi nhiều thay đổi nhỏ, repo Git tăng nhanh. Android Developers khuyên **tối giản bộ ảnh** với bao phủ hữu ích, ban đầu có thể commit PNG trong repo; khi số lượng lớn thì cân nhắc Git LFS hoặc artifact store đáng tin.

Mục tiêu không phải chụp mọi line code. Mục tiêu là một **bộ golden có chủ sở hữu, fixture ổn định, rủi ro rõ, diff review được** và chi phí update hợp lý.

### 9.5. Update golden có thể chứa thay đổi thiết kế hợp pháp

Ví dụ designer chủ động đổi badge Pending từ outline sang filled. Screenshot test fail như mong đợi. Quy trình đúng là:

1. Đối chiếu design spec/PR scope.
2. Xem diff có **chỉ** phản ánh badge chủ đích, không có nút biến mất.
3. Xem các biến thể dark/light/fontScale liên quan.
4. Duyệt golden mới trong PR, ghi rõ lý do.
5. Chạy lại validation với reference đã duyệt.

**Đừng sửa UI quay lại kiểu cũ chỉ vì ảnh khác** khi yêu cầu thiết kế đã đổi. Screenshot test nên hỗ trợ quyết định, không khóa bất biến mọi thay đổi sản phẩm.


## 10. Quy trình đánh giá một screenshot diff có trách nhiệm

### 10.1. Đầu vào bắt buộc của reviewer

Trước khi quyết định “approve golden”, reviewer cần:

- **Reference:** ảnh đã được duyệt ở commit nào và ai review?
- **Actual:** code revision mới, fixture version và cấu hình render.
- **Diff:** heatmap/overlay đủ dễ thấy khác biệt nhỏ, không chỉ số tổng.
- **Metadata:** theme, locale, bounds, fontScale, density, renderer/toolchain/variant.
- **Scope PR:** thay đổi UI nào **được chủ đích**, UI nào **không được phép thay đổi**?
- **Accessibility/semantics:** có test bổ sung cho phần tử chức năng quan trọng?
- **Test run:** reference cùng môi trường hay bị tạo từ máy/OS khác?

Đừng chỉ nhìn một thumbnail nhỏ của actual: icon sai hoặc một ký tự bị cắt có thể khó nhận ra.

### 10.2. Cây quyết định

~~~mermaid
flowchart TD
    A["Screenshot validation báo khác biệt"] --> B{"Reference và Actual cùng môi trường/cấu hình?"}
    B -->|"Không"| C["Cố định runner/config, chạy lại"]
    B -->|"Có"| D["Mở reference/actual/diff + metadata"]
    D --> E{"Thay đổi có nằm trong scope thiết kế?"}
    E -->|"Không"| F["Điều tra và sửa UI regression"]
    E -->|"Có"| G{"Có lỗi clipping, accessibility, state, privacy khác?"}
    G -->|"Có"| H["Sửa lỗi và kiểm tra chức năng"]
    G -->|"Không"| I["Phê duyệt golden mới có review"]
    F --> J["Validate lại"]
    H --> J
    I --> J
    C --> J
~~~

### 10.3. Phân loại kết quả

| Loại kết quả | Bằng chứng | Hành động |
| --- | --- | --- |
| **Visual regression thật** | Icon/nút mất, bị tràn, text cắt, màu sai so design | Sửa UI; giữ golden cũ |
| **Design change hợp lệ** | Design spec/PR nêu rõ; actual đúng; các variants ổn | Review và cập nhật đúng goldens bị ảnh hưởng |
| **Nhiễu renderer** | Diff tập trung ở glyph anti-alias, không đổi geometry; môi trường khác | Đồng nhất renderer/runner; tolerance có giới hạn nếu cần |
| **Fixture drift** | Actual hiển thị tên/ngày/image khác do fake không cố định | Sửa fixture/test setup |
| **Golden đã sai từ trước** | Reference có vấn đề được xác nhận | Rebaseline có giải thích và thêm assertion nếu cần |
| **Coverage gap** | Test pass nhưng user thấy lỗi ở 320dp/fontScale2 | Thêm cấu hình rủi ro; không chỉ tăng threshold |
| **Logic bug ngoài screenshot** | Actual giống reference nhưng ViewModel tạo state sai | Viết semantics/repository/Room test |

### 10.4. Khi diff “nhỏ”, vẫn phải xem vùng bị thay đổi

Giả sử comparator báo **0,18%** pixel khác. Nó có thể là bóng đổ nhẹ, hoặc một icon cảnh báo bảo mật bị mất. Dưới threshold không phải giấy chứng nhận rằng mọi thứ ổn. Dùng overlay phóng to vùng đó hoặc một *region-of-interest assertion* ở vùng critical; khi công cụ hỗ trợ, tạo golden crop/component riêng. Kiểm tra thêm thông điệp/role qua semantics.

### 10.5. Một ví dụ review gồm ba ảnh được mô tả

~~~text
REF:
  [Ghi chú bài học]
  Ôn Kotlin Flow
  [biểu tượng đồng hồ] Đã lưu trên thiết bị · Chờ đồng bộ
  [ Lưu ]

ACTUAL:
  [Ghi chú bài học]
  Ôn Kotlin Flow
  Đã lưu trên thiết bị · Chờ đồng bộ
  [ Lưu ]

DIFF:
  Vùng biểu tượng đồng hồ 24×24 thay đổi.
  Text, padding và nút không thay đổi.
~~~

Nếu icon clock là dấu hiệu hỗ trợ nhận biết trạng thái Pending, việc mất icon có thể là **visual regression**; dù D=0,2% và cấu hình cho phép tối đa 0,5% thì comparator có thể PASS. Phải cân nhắc assertion icon riêng hoặc giảm threshold trên **component crop**. Nếu icon bị bỏ **theo thiết kế có review**, cập nhật golden đúng phạm vi và xác minh nhãn text vẫn đủ ý nghĩa.

### 10.6. Báo cáo một diff trong PR

Mẫu mô tả ngắn, có thể copy sang PR:

~~~text
VIS-03: NoteSyncCard Pending, vi, 360dp, fontScale=2.0
Reference: approved from UI theme v4
Actual: current PR commit
Difference: status label wraps from 2 to 3 lines;
            Save button moves down 20dp.
Cause: fontSize adjustment, intended in design change #DS-48.
Risk review: button remains visible and clickable;
             no text clipping at 320dp; contrast pass.
Semantics tests: note-status expected text PASS,
                 save-note click PASS.
Decision: Approve new golden after design review.
Owner: Mobile UI reviewer + QA
~~~

Với change khác không có design approval hoặc nút bị cắt, quyết định phải là **sửa UI**, không accept baseline.

## 11. Threshold, crop/mask và vùng quan trọng

### 11.1. Khi nào được mask?

Mask/crop được dùng để loại một vùng **thực sự biến thiên và không thuộc điều đang kiểm tra**, ví dụ avatar lấy từ server trong một test chỉ nhắm padding của card. Tuy nhiên:

- Ưu tiên **dữ liệu giả có ảnh tĩnh** thay vì mask nếu có thể.
- Một vùng mask quá lớn có thể che button, indicator hoặc text bug.
- Ghi rõ **tọa độ/vùng** nào bị mask và **lý do**.
- Không mask trạng thái lỗi/permission/auth, chỉ vì nó làm test fail.
- Không mask toàn bộ nội dung rồi chỉ còn khung nền: test trở nên vô nghĩa.
- Nếu một vùng critical luôn dynamic, hãy **test nó ở lớp khác**.

### 11.2. Một ví dụ mask che lỗi thật

Giả sử ảnh 360×800, test mask vùng góc phải 60×80 pixel vì “đôi khi có avatar”. Vùng đó cũng chứa icon “Chưa đồng bộ” rộng 24px. Icon biến mất nhưng comparator không đếm vùng mask: **D vẫn 0% trên phần được so**.

Giải pháp: dùng avatar fixture tĩnh, thu hẹp mask chỉ quanh avatar, hoặc tách icon trạng thái thành component golden riêng và semantics assertion. **Mask không nên trở thành ngoại lệ thường trực không có owner.**

### 11.3. Vùng quan trọng nên có assertions riêng

Màn note có ba yếu tố khác mức độ rủi ro:

| Vùng | Ảnh golden giúp gì? | Assertion bổ sung |
| --- | --- | --- |
| **Badge Pending/Conflict** | Màu/bố cục/icon | Semantics đúng text, không được lẫn trạng thái |
| **Button Lưu** | Vị trí, kích thước nhìn thấy | Click action/Touch target/Enabled |
| **Nội dung ghi chú** | Wrapping, ellipsis, overflow | Room source of truth, không leak account |
| **Thông báo lỗi** | Bố cục dài/contrast | Error/retry callback và focus accessibility |
| **Thanh navigation/IME** | Insets/crop trên màn thật | Device/instrumented UI kiểm tra hiển thị và thao tác |

Nếu icon quan trọng chỉ chiếm một phần rất nhỏ, **pixel threshold toàn ảnh** không phải cách duy nhất bảo vệ nó.

### 11.4. Đừng resize để hợp thức hóa dimensions sai

Khi actual `360×780` còn golden `360×800`, việc resize ảnh có thể làm nội dung không còn đúng vị trí thực. Nếu comparator cho resize/crop có chủ đích, phải đặt quy tắc rõ (ví dụ chỉ crop system bar khi cả hai cùng một viewport logic) và test riêng rằng **content bounds** vẫn không bị che.

### 11.5. Mức tolerance nên có negative control

Một phép thử hữu ích để hiệu chỉnh threshold:

1. Chạy VIS-01 bình thường → PASS.
2. Trên nhánh test, **cố ý** bỏ icon Pending → comparator nên FAIL **hoặc** assertion riêng phải FAIL.
3. Cố ý làm text status bị cắt → screenshot/font-scale test phải phát hiện.
4. Cố ý đổi padding 16dp → phải phát hiện nếu spacing là invariant.
5. Cố ý thêm nhiễu anti-alias nhỏ → không nên tạo hàng trăm false positives.
6. Sau thử nghiệm, **hoàn nguyên các thay đổi lỗi**; tuyệt đối không commit vào release.

Nếu chỉ item 1 pass còn các lỗi có chủ đích cũng pass, screenshot suite có khả năng false negative đáng lo.

## 12. Compose semantics: bổ sung bắt buộc cho screenshot tests

### 12.1. Kiểm thử nhãn trạng thái thay vì đo màu suy ra ý nghĩa

Ví dụ UI đã dùng `Modifier.testTag("sync-status")` và `Modifier.testTag("save-note")`. Test semantics:

~~~kotlin
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class NoteSyncCardSemanticsTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun pendingStateHasCorrectTextAndSaveIsClickable() {
        var saveCount = 0

        composeRule.setContent {
            NoteSyncCard(
                data = NotePreviewFixtures.pending,
                onSave = { saveCount += 1 }
            )
        }

        composeRule.onNodeWithTag("sync-status")
            .assertTextEquals(
                "Đã lưu trên thiết bị · Chờ đồng bộ"
            )

        composeRule.onNodeWithTag("save-note")
            .assertHasClickAction()
            .performClick()

        composeRule.runOnIdle {
            assertEquals(1, saveCount)
        }
    }
}
~~~

**Ý nghĩa:** Test xác nhận UI có nhãn đúng và callback được kích hoạt. Nó không xác nhận Repository lưu thật, WorkManager gửi hay server ACK; cần unit/integration tests tương ứng.

### 12.2. Thử một lỗi mà screenshot có thể không bắt

Giả sử designer giữ icon Save giống hệt nhưng code sửa:

~~~kotlin
// CỐ TÌNH SAI về chức năng:
Button(
    onClick = {},
    modifier = Modifier.testTag("save-note")
) {
    Text("Lưu")
}
~~~

Actual bitmap có thể **khớp 100%** golden. Semantics test phía trên phát hiện `saveCount` không tăng. Tuy nhiên `assertHasClickAction()` vẫn có thể pass vì button có action nhưng action rỗng; phải assert **kết quả tương tác**.

### 12.3. Trạng thái business phải kiểm thử ở ViewModel/Repository

ViewModel nhận Room Flow và đưa ra status Pending/Synced. Khi server trả ACK đúng mutation, Room CAS mới clear pending. Screenshot test chỉ xác nhận từng frame render.

Một integration test cần:

~~~text
Given:
  Note N-42, localRevision=8,
  pendingSync=true, mutationId=op-8.

When:
  UI quan sát ViewModel.
Then:
  status = "Đã lưu trên thiết bị · Chờ đồng bộ".

When:
  API ACK đúng op8/rev8, Repository commit.
Then:
  Room pending=false.
  ViewModel emit Synced.
  UI text = "Đã đồng bộ".

When:
  User sửa thành rev9/op9 trước ACK8.
Then:
  Room vẫn pending=true, UI không báo Synced
  khi ACK8 đến trễ.
~~~

Phép thử này cần **Room/Repository/Flow** và controlled fake gateway; screenshot không thể chứng minh các bất biến đó bằng cách chỉ chụp trạng thái giả.

### 12.4. Accessibility cần công cụ và người thử

- **Semantics node** có content description, role, enabled state và click action hợp lý.
- **TalkBack** đọc nhãn rõ ràng ở màn thật, không đọc các badge như ký tự trang trí vô nghĩa.
- **Touch target** của nút/biểu tượng đủ lớn theo hướng dẫn accessibility; đo hit bounds thực, không suy theo pixel icon.
- **Contrast** được đánh giá bằng tool/kiểm tra phù hợp, gồm trạng thái error/disabled; hai màu có vẻ đẹp không tự bảo đảm tỷ lệ tương phản.
- **Font scale** lớn và display size cao không làm mất thông tin quan trọng.
- **Focus order** sau modal/dialog/error hợp lý, đặc biệt khi mở keyboard.
- **Reduced motion**: nếu người dùng giảm/tắt hoạt ảnh, UI vẫn cho hiểu trạng thái; một ảnh tĩnh không mô tả trải nghiệm chuyển động.

Một màu xanh lá trong screenshot không thể thay thông điệp “Đã đồng bộ”; người dùng có suy giảm thị lực, thiết bị màu khác hoặc screen reader cần nhãn ngữ nghĩa.

## 13. Capture trên emulator/device: điều gì Preview không thay thế được?

### 13.1. Compose test có thể lấy ImageBitmap

Với một **instrumented Compose UI test**, API `captureToImage()` trả về ảnh của node trong cây Compose. Ví dụ kỹ thuật tạo PNG test artifact (không phải comparator tự động):

~~~kotlin
import android.graphics.Bitmap
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onRoot
import androidx.test.core.app.ApplicationProvider
import org.junit.Rule
import org.junit.Test
import java.io.File
import java.io.FileOutputStream

class NoteCaptureExampleTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun capturePendingComponentForInspection() {
        composeRule.setContent {
            NoteSyncCard(
                data = NotePreviewFixtures.pending,
                onSave = {}
            )
        }

        composeRule.waitForIdle()

        val androidBitmap =
            composeRule.onRoot()
                .captureToImage()
                .asAndroidBitmap()

        val context =
            ApplicationProvider.getApplicationContext<
                android.content.Context
            >()

        val file = File(
            context.cacheDir,
            "note_pending_test.png"
        )

        FileOutputStream(file).use { stream ->
            androidBitmap.compress(
                Bitmap.CompressFormat.PNG,
                100,
                stream
            )
        }

        // Một comparator/golden library hoặc runner
        // phải xử lý bước so sánh và report riêng.
    }
}
~~~

**Đây không phải screenshot assertion hoàn chỉnh:** code trên chỉ **capture và lưu** ảnh vào app test cache, có thể không được tự động đính kèm CI artifact. Một tool screenshot testing cần bước **reference compare + report + cleanup**. Không lưu dữ liệu người học thật vào PNG nếu CI artifacts được upload.

### 13.2. Vì sao chụp trên thiết bị thật vẫn quan trọng?

Host Layoutlib có thể render component giống Preview, nhưng một device thật có thêm:

- **Status/navigation bars**, edge-to-edge, cutout/notch, window insets.
- IME bàn phím, system font service và font scaling thực.
- Thao tác chạm, focus và accessibility services.
- Các cách render shadow, vector, GPU/driver, emoji khác host.
- Camera/permissions/system dialogs và launcher surfaces.
- Foldable posture/multi-window/resizable bounds nếu app hỗ trợ.
- Hành vi Activity lifecycle/rotate/process recreation.

Vì vậy một vài **instrumentation tests trên emulator/thiết bị đích** cần đi kèm screenshot Preview khi kiểm tra các vùng liên quan hệ thống. Không nhất thiết tạo golden riêng cho mọi brand/OEM; chọn matrix theo rủi ro, mức phổ biến và bug thực.

### 13.3. Device screenshots cũng có nhiễu riêng

Hai emulator images khác API version, OS patch hoặc font version có thể rasterize khác. Một điện thoại thật có wallpaper/dynamic theme, DPI và system overlays không giống golden. Pin device profile/image/locale/fontScale/time zone trong CI khi muốn so pixel; tách **device exploratory screenshots** khỏi golden strict nếu điều kiện không kiểm soát được.

Nếu app dùng camera preview/video hoặc Maps, content có thể thay frame và dữ liệu. Không chụp ảnh mạng live làm golden ổn định; dùng fake surface/placeholder và test chức năng hệ thống riêng.

### 13.4. Animation và clock trong Compose tests

Compose test rule cung cấp một **main test clock** có thể được điều khiển để tiến các frame thuộc Compose animation/testing. Ví dụ ý tưởng:

~~~kotlin
// PSEUDOCODE dùng trong một Compose UI test:
// composeRule.mainClock.autoAdvance = false
// composeRule.mainClock.advanceTimeBy(500L)
// composeRule.waitForIdle()
// capture screenshot của trạng thái mong muốn
~~~

Đây là cách tiếp cận **khi animation được điều khiển bởi test clock**; không phải mọi nguồn chuyển động/side effect ngoài Compose đều tuân clock đó (ví dụ video decoder, network, GIF loader hoặc system animation). Không đưa một timestamp tùy tiện vào fixture rồi tin rằng snapshot chắc chắn đại diện cùng transition trên mọi runner.

### 13.5. Biến thể font và locale trên thiết bị

- Font scale lớn cần test **wrap, clipping, touch target và scroll**; Android các phiên bản gần đây có non-linear font scaling, nên đơn giản nhân `sp × scale` có thể không dự đoán chính xác.
- Locale tiếng Việt có dấu và các chuỗi dài; locale RTL có layout mirroring khác nếu app hỗ trợ.
- Ngày/giờ/số thập phân cần locale/timezone cụ thể; đừng hard-code kết quả `DateFormat` phụ thuộc máy test.
- Emoji có thể đổi hình giữa các OS/fonts; dùng vector/icon asset cố định trong golden nơi điều đó là mục tiêu.
- Nếu text size tăng làm nút trượt khỏi viewport, screenshot chỉ chứng minh nó không được nhìn thấy trong frame; hãy kết hợp **scroll/reachability test** để xác minh người dùng vẫn đến được hành động đó.

## 14. Chọn đúng công cụ kiểm thử bên cạnh screenshot

| Mục tiêu | Công cụ/chiến lược phù hợp | Vì sao screenshot không đủ |
| --- | --- | --- |
| Typography/padding/theme | Compose screenshot goldens | Đây là điểm mạnh của ảnh |
| Click, scroll, focus, semantics | Compose Testing APIs, UI Automator khi qua app/system | Pixel không có hành động |
| Touch target/accessibility | Accessibility checks, test bounds, TalkBack/manual | Khó suy hit area/role từ bitmap |
| StateFlow đúng sau save/ACK | ViewModel test, fake Repository, Room integration | Golden có thể dùng fake state sai |
| Offline queue/WorkManager retry | Room, WorkManagerTestInitHelper, MockWebServer | Ảnh không kiểm tra queue |
| Database migration | Room MigrationTestHelper | Ảnh không cho biết data mất |
| Jank/chuyển động | Macrobenchmark, JankStats, Perfetto | Một frame không đo FPS/timing |
| Responsive/insets trên OS | Instrumented screen/device tests | Preview khác OS |
| Ảnh tĩnh/icon thiếu | Golden crop/ROI, pixel diff | Có thể là visual invariant |
| Permission/system UI | Instrumentation UI Automator/actual device | Preview không chạy system dialogs thật |
| Bảo vệ thông tin riêng tư trên màn | Test account/session và device screenshot khi cần | Diff có thể giống nhưng hiển thị sai dữ liệu |

### 14.1. Tập hợp bằng chứng nên đi theo mục tiêu

Ví dụ PR thay đổi badge “Chờ đồng bộ”:

~~~text
Visual:
  VIS-01 Pending light/vi 360.
  VIS-03 Pending fontScale 2.
  VIS-04 Synced dark.

Semantics:
  "Đã lưu trên thiết bị · Chờ đồng bộ" text đúng.
  Button "Lưu" có action và callback đúng.

Domain:
  Room pending=true sau offline save.
  ACK rev8 không clear pending của rev9.
  UI chỉ chuyển Synced sau ACK đúng mutation.

Device:
  320dp width/fontScale lớn không che nút.
  Keyboard/insets không làm mất lối thoát.
~~~

Chỉ ba golden không chứng minh app không mất dữ liệu. Một test Room và một test UI semantics có thể bắt lỗi quan trọng hơn 20 ảnh lặp không có oracle domain.

### 14.2. Một “composite regression suite” không nhất thiết là một E2E test duy nhất

Để tránh flaky và chi phí cao, chia:

1. **Fast screenshot suite** kiểm tra các visual fixtures.
2. **Fast semantics suite** kiểm tra role/label/click.
3. **Room/repository tests** kiểm tra sync state.
4. **Device/E2E focused checks** cho các lối đi quan trọng.

Dùng CI tổng hợp kết quả của các suite; không ép mọi kiểm thử vào một Activity E2E có network thật và 20 ảnh cần so trong một lần chạy.

### 14.3. Khi nào không nên dùng golden?

- Dữ liệu hình ảnh quá động không có cách tạo fixture tin cậy.
- UI được kiểm tra chủ yếu ở **hành động** hoặc **thời gian**, không phải hình thức.
- Golden gần như toàn mask và không còn vùng ý nghĩa.
- Chi phí cập nhật reference cao hơn khả năng bắt một rủi ro cụ thể.
- Một semantic/assertion đơn giản mạnh và ổn định hơn nhiều.
- Việc capture có nguy cơ lưu dữ liệu thật nhạy cảm vào artifact.

Không có screenshot test cũng không đồng nghĩa app thiếu chất lượng nếu một màn **không phù hợp loại oracle này**. Điều quan trọng là test đúng rủi ro.


## 15. Đánh giá rủi ro để ưu tiên ảnh và UI test

Không phải mọi pixel đều có cùng hậu quả. Một đổi màu viền trang chủ có thể ít nghiêm trọng hơn một cảnh báo **“Ghi chú chưa được đồng bộ”** bị biến mất.

### 15.1. Các cấp độ ảnh hưởng có thể dùng để triage

| Mức | Dạng lỗi | Ví dụ trong app học tập | Gate đề xuất |
| --- | --- | --- | --- |
| **P0 — dữ liệu/quyền hoặc hành động quan trọng** | Nội dung nhạy cảm lộ, nút không thể dùng, trạng thái synced sai gây mất dữ liệu | User tin đã đồng bộ dù chỉ lưu local; UI A hiện note B | **Chặn release**; thường cần domain/interaction tests, không chỉ golden |
| **P1 — visual nghiêm trọng** | Label bị cắt, CTA biến mất, tương phản kém, layout không đọc được | Pending text không nhìn thấy trên fontScale2 | Sửa trước release hoặc review exception có owner/rationale |
| **P2 — visual nhẹ** | Spacing vài pixel, shadow/anti-alias nhẹ | Bóng card hơi khác giữa platform | Review; có thể chấp nhận nếu phù hợp design và accessibility |
| **P3 — nợ kiểm thử/độ phủ** | Chưa có golden cho biến thể ít dùng, không có bug được biết | Tablet landscape đặc biệt | Lên kế hoạch bổ sung theo telemetry/rủi ro |

**Lưu ý:** “P0” ở đây **không có nghĩa mọi sai màu là chặn release**; nó mô tả hậu quả nghiêm trọng và cần một chuỗi assertions mạnh hơn screenshot. Một semantic bug nguy hiểm có thể tồn tại khi golden hoàn toàn khớp.

### 15.2. Ma trận thay đổi code → loại test

| Thay đổi trong PR | Visual candidates | Complement bắt buộc khi liên quan |
| --- | --- | --- |
| Thay `padding` của card | VIS-01, VIS-02, VIS-07 | Compose bounds/interaction nếu có overflow |
| Đổi font size/typography | VIS-02, VIS-03, VIS-05 | Text semantics; real-device scaling |
| Đổi màu badge Pending | VIS-01, VIS-04 | Contrast + text status; không dựa vào màu duy nhất |
| Đổi dark palette | VIS-04, VIS-08 | Contrast/disabled state |
| Đổi tên trạng thái từ Pending sang Synced | VIS-01, VIS-04 | ViewModel/Room/ACK state assertions |
| Thay API backend sync | Có thể không cần screenshot mới | Repository/MockWebServer/Room tests là trọng tâm |
| Đổi navigation/insets/edge-to-edge | VIS-09 + instrumented device capture | Clickability, keyboard, system bars |
| Thay animation/loading shimmer | Có một stable-phase golden nếu cần | Motion/performance tests |
| Đổi dịch tiếng Việt | VIS-02, VIS-03, VIS-05 | Resource completeness, semantics, RTL nếu hỗ trợ |
| Đổi layout adaptive tablet | VIS-07, VIS-08 | Window size/device and interaction |
| Đổi icon và accessibility text | Golden component icon | TalkBack label/role/click |
| Nâng AGP/Compose/screenshot engine | Chạy toàn bộ affected visual suite | Review renderer drift, không tự accept all |
| Xóa/mask vùng dynamic | Visual suite & mask review | Test vùng bị loại bằng semantic/interaction |

### 15.3. Một bảng rủi ro có chủ sở hữu

| Risk ID | Khả năng lỗi | Tình huống/ảnh phù hợp | Test bảo vệ thêm |
| --- | --- | --- | --- |
| **UI-R01** | Text Pending bị tràn ở 320dp | VIS-02 | Bounds/scroll text |
| **UI-R02** | Font 200% che nút Lưu | VIS-03 | Device font-scale + reachability |
| **UI-R03** | Dark mode che nhãn | VIS-04/VIS-08 | Contrast |
| **UI-R04** | Conflict CTA bị mất | VIS-05 | Click/semantics |
| **UI-R05** | Missing badge icon nhỏ dưới pixel threshold | VIS-01 crop | Icon semantics/ROI |
| **UI-R06** | UI báo Synced sai do ACK rev8/rev9 | VIS-01 không đủ | Room/Repository integration |
| **UI-R07** | Nút Lưu vẽ đúng nhưng onClick rỗng | VIS-01 không đủ | Compose click |
| **UI-R08** | Thay đổi edge-to-edge làm nút bị IME che | VIS-09/device | Insets/keyboard instrumentation |
| **UI-R09** | Screenshot chứa dữ liệu thật trong artifact | Fixture/CI report review | Test data/privacy policy |
| **UI-R10** | Golden bị accept cùng bug | Baseline approval | PR/design approval checks |

Không nên nhân mọi biến thể để “cover” R06/R07, vì lỗi này **không nằm trong so pixel**. Hãy đặt test vào lớp có khả năng phát hiện nó.

### 15.4. Thay đổi theme có thể tạo nhiều diff hợp lệ

Khi nâng Material3 hoặc thay design tokens, hàng trăm goldens có thể fail. Cách xử lý:

1. Chạy subset một số màn trọng yếu trên CI runner chuẩn.
2. Kiểm tra **diff pattern**: có thật chỉ thay token, hay có component lỗi?
3. Review dark/light và fontScale trước.
4. Nếu đã xác nhận thay đổi global hợp lệ, thực hiện rebaseline theo batch có **số liệu/ảnh đại diện** và owner phê duyệt.
5. Chạy semantics/accessibility và device sanity checks; không coi visual rebaseline là kết thúc toàn bộ regression.
6. Không dùng “giảm độ nhạy comparator cho cả repo” để che một đợt change chưa phân tích.

## 16. Tổ chức CI, review golden và lưu artifact

### 16.1. Một pipeline gợi ý

~~~mermaid
flowchart LR
    PR["Pull request"] --> Build["Compile screenshot test sources"]
    Build --> Render["Render fixture/config trên runner chuẩn"]
    Render --> Compare["Compare với approved golden"]
    Compare --> Status{"Match theo rule?"}
    Status -->|"Có"| Sem["Chạy semantics/unit suite"]
    Status -->|"Không"| Art["Xuất reference / actual / diff / metadata"]
    Art --> Review["Design + QA review"]
    Review --> Decision{"Bug hay change có chủ đích?"}
    Decision -->|"Bug"| Fix["Sửa UI, giữ golden"]
    Decision -->|"Đã duyệt"| Base["Cập nhật golden trong PR"]
    Fix --> Render
    Base --> Render
    Sem --> Gate["Tổng hợp release checks"]
~~~

**Không tự chạy update-reference trong bước CI validation** để làm mọi mismatch biến mất. CI có thể cung cấp artifact “proposed reference” cho reviewer nhưng nó **không được âm thầm thay approved golden của nhánh chính**.

### 16.2. Phân biệt ba loại pipeline job

| Job | Mục đích | Có được thay golden? |
| --- | --- | --- |
| **Validate screenshots** | So actual với approved reference, tạo report/diff | **Không** |
| **Generate proposed references** | Tạo ảnh ứng viên khi design thật đổi | **Có tạo ứng viên**, nhưng không tự duyệt |
| **Baseline review/merge** | Con người kiểm tra và phê duyệt thay đổi PNG | Chỉ sau approval và CI validation |

Nếu một đội dùng bot tự commit PNG dự kiến, PR vẫn cần hiển thị **diff và approval** trước merge. “Bot tạo ảnh” không có nghĩa “bot xác nhận UI tốt”.

### 16.3. Báo cáo kết quả nên có cả độ lớn lẫn vị trí

Mỗi test failure cần ít nhất:

~~~text
Test ID: VIS-03
Component: NoteSyncCard
Fixture: Pending
Variant: demoDebug
Reference size: 360x280 (rendered)
Actual size: 360x280 (rendered)
FontScale/locale: 2.0 / vi
Difference: 1.5% (theo thuật toán comparator)
Affected region: status text + Save button
Reference origin: commit abc123 (approved)
Actual origin: pull request revision
Reviewer decision: investigate clipping
Related tests: pending semantics, click, device fontScale
Artifacts: reference.png, actual.png, diff.png, report.html
~~~

Số “1,5%” trong mẫu là **giả định**, không suy từ một screenshot file thật. Comparator thực có thể báo match score hoặc metric khác; ghi đúng **metric và đơn vị** của công cụ.

### 16.4. Quản lý bảo mật artifact

Screenshot có thể chứa tên ghi chú, ảnh đại diện, email, vị trí hoặc thông tin sức khỏe nếu test sử dụng dữ liệu thật. Giảm rủi ro bằng:

- Tạo fake data không nhận dạng.
- Không để token, mật khẩu, session ID, QR cá nhân hoặc thông tin người dùng thật trong reference/actual/diff.
- Kiểm tra cấu hình artifact retention, ai được quyền tải/report.
- Không upload toàn bộ screenshots của màn nội bộ nhạy cảm sang dịch vụ bên thứ ba mà chưa có phê duyệt.
- Xóa artifacts không cần thiết theo chính sách.
- Nếu user/test account thật được dùng cho E2E, tách khỏi screenshot fixtures và xử lý che thông tin bằng một chiến lược được đánh giá rõ.

Tệp PNG **không an toàn chỉ vì được sinh ra bởi test**. Nó có thể được tải xuống từ CI lâu sau khi app đã logout.

### 16.5. Thời gian chạy và flakiness

Giả định một bộ có:

~~~text
50 screenshot host-side × 1,2s render/compare
= 60s phần render thuần (chưa gồm Gradle startup).

10 instrumented screenshots × 15s setup/capture
= 150s phần instrumented thuần.

Kết quả thực tế còn có overhead boot emulator,
cache, compilation, report generation, CPU/IO.
~~~

Các thời gian **giả lập** để minh họa trade-off; không đo trên dự án thực. Nếu bộ screenshot host-side tăng tới hàng nghìn PNG, chi phí render, lưu trữ và review có thể vượt giá trị; ưu tiên testcase đặc trưng và chạy nightly những cấu hình ít liên quan thay vì nhân vô hạn.

### 16.6. Chiến lược các tầng CI

- **PR fast visual gate:** một bộ đại diện cho những components bị đổi, khớp baseline và môi trường.
- **PR functional gate:** Compose semantics, unit/Room/Repository tests liên quan.
- **Nightly visual matrix:** thêm màn rộng, font lớn, locale, dark mode, versions được support.
- **Release device matrix:** chạy trên thiết bị/emulator representative, kiểm tra insets, IME, TalkBack, navigation và những lỗi Preview không tái tạo.
- **Baseline migration batch:** khi đổi toolchain/theme toàn cục, review có kiểm soát.
- **Exploratory/manual:** đánh giá chất lượng thiết kế thực tế, ảnh so sánh không phải người quyết định cuối cùng.

**Không** tuyên bố “visual test pass = ready to publish Google Play”. Accessibility, data loss, privacy, behavior và những test thiết bị cần thiết là gate độc lập.

## 17. Chẩn đoán các lỗi screenshot test thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng điều tra |
| --- | --- | --- |
| Diff chỉ nằm ở viền chữ | OS/font rasterization/host khác | So JDK/AGP/Layoutlib/fonts/CI runner |
| Cả ảnh khác màu | Dark mode/dynamic color/theme không cố định | Khóa palette/theme fixture, xem uiMode |
| Ảnh dimension mismatch | Preview width/height, density, crop hoặc insets khác | So config, không resize mù |
| Tên người học thay đổi mỗi lần | Fixture lấy dữ liệu live | Mock immutable data, không gọi backend |
| Loading/Ready xuất hiện xen kẽ | Capture trước khi data/animation idle | Tạo state tĩnh, waitForIdle có điều kiện |
| Skeleton shimmer khác mỗi lần | Animation frame không cố định | Disable/take fixed frame hoặc test motion riêng |
| Nhiều screenshots fail sau AGP upgrade | Renderer/toolchain change | Đợt rebaseline có review, không accept all |
| Icon Pending mất nhưng test pass | Threshold tổng quá rộng | ROI/component golden/semantics |
| Ảnh giống nhưng nút không bấm | Callback không nối, hit area sai | Compose interaction + device test |
| Font scale lớn nhưng ảnh vẫn pass | Chỉ có fixture 1.0 hoặc golden đã bị cắt | Thêm 2.0 + clipping/reachability test |
| Locale tiếng Việt bị cắt | Strings dài, width hẹp | VIS-02, resource/semantics |
| Screenshot target khác môi trường CI | Golden tạo từ Mac, actual Linux | Runner chuẩn hoặc tolerance có căn cứ |
| Một PNG mới không có reference | Preview name/variant đổi hoặc chưa tạo golden | Xem metadata, review path/ref mapping |
| Hàng chục golden bị xóa khi rename test | Tên function/source set đổi | Review xóa/tạo ảnh, bảo toàn coverage |
| Test chỉ pass khi chạy một mình | Shared fixture/clock/cache hoặc resource race | Isolation, deterministic state, cleanup |
| Ảnh bị cắt dưới nút | Preview bounds thấp hoặc layout overflow | Định nghĩa viewport, instrumented scroll |
| Banner bị che do IME | Chưa test system insets | Device/IME interaction |
| Error message trong ảnh biến mất | Golden auto-update theo bug | Baseline review + semantic error-state assertion |
| Golden có dữ liệu riêng tư | Test dùng account thực | Thay fake data, lọc CI artifacts và retention |
| CI luôn “xanh” dù UI đổi nhiều | CI update reference tự động | Tách validate và propose/approve jobs |
| Screenshot khớp nhưng app vẫn gửi note trùng | Domain logic ngoài pixel | Room/WorkManager/backend idempotency tests |
| Screenshot fail vì status bar giờ khác | Capture include OS bars live | Crop scope hợp lệ hoặc fake system UI đúng mục tiêu |
| Con số match khác giữa hai tools | Comparator metric/tolerance không đồng nhất | Đọc thuật toán và đơn vị từng công cụ |
| So ảnh 320dp với 320px | Nhầm dp/px/density | Metadata widthDp/heightDp/density |
| Golden outdated trong branch lâu ngày | Baseline đã đổi trên main | Rebase có review; không overwrite hàng loạt |

### 17.1. Chẩn đoán theo thứ tự ít tốn chi phí

1. **Test có đúng fixture và UI state không?** Nếu sai, sửa test setup.
2. **Cùng phiên bản tool và môi trường render không?** Nếu không, ổn định runner.
3. **Cùng kích thước/crop/font/locale/theme không?** Nếu không, phân loại dimension/config drift.
4. **Diff nằm ở đâu?** Text/icon/CTA hay chỉ shadow?
5. **Có thay đổi thiết kế được duyệt?** Nếu có, review golden cập nhật.
6. **Test semantics/interaction có phát hiện hành vi sai không?** Nếu có, sửa logic dù ảnh khớp.
7. **Có test trên thiết bị cần thiết không?** Nếu liên quan IME/insets/TalkBack, thêm device test.
8. **Sau sửa, chạy lại đúng test và regression lân cận**, không chỉ “test vừa đổi”.

### 17.2. Tín hiệu của một bộ test ít giá trị

- Có hàng nghìn golden nhưng rất ít review diff thực tế.
- Không ai biết reference được phê duyệt khi nào.
- Baseline update tự động sau mọi PR.
- Mask nhiều vùng đến mức không còn nội dung.
- Threshold rất rộng, không có negative controls.
- Chỉ một cấu hình fontScale=1 và một theme nhưng tuyên bố “responsive/accessibility verified”.
- Thêm screenshot mỗi lần bug business nhưng không có test Repository/Room.
- Tỷ lệ flakiness cao; mọi fail đều bị retry CI tới khi xanh.
- Không có owner chịu trách nhiệm khi golden thay đổi.

Đo chất lượng bộ test bằng **khả năng phát hiện regression có chủ đích và mức chi phí hợp lý**, không chỉ số ảnh hoặc tỷ lệ pass.


## 18. Bài thực hành: đánh giá golden và giới hạn của so sánh ảnh

### Dữ kiện chung

Nhóm Android đang review màn `NoteSyncCard` trong app Sổ tay khóa học, dùng Compose/ViewModel, Room và WorkManager. Tính năng có ba trạng thái:

~~~text
PENDING:
  "Đã lưu trên thiết bị · Chờ đồng bộ"

SYNCED:
  "Đã đồng bộ"

CONFLICT:
  "Có phiên bản khác. Xem lại trước khi ghi đè."

Nút:
  "Lưu" -> gọi onSave callback.

Mọi dữ liệu là giả lập; không có backend thật.
Screenshot golden được review trên CI host runner đã pin.
~~~

**Các phần A–G độc lập**, trừ những dòng bên trong từng phần có timeline xác định. Không cộng các trường hợp cùng một thời điểm hoặc giả định UI state được mang từ phần A sang B.

### Phần A — tính pixel diff

Cho ảnh reference và actual cùng kích thước **360×800 pixel**. Comparator giả lập xác định mỗi pixel khác theo một phép thử màu cố định; threshold **tối đa 0,5%** diện tích ảnh, dùng quy tắc `D ≤ 0,5% ⇒ PASS` khi **dimensions khớp**.

Mỗi ca sau **độc lập**:

| Ca | Thay đổi giả lập | Pixel khác |
| --- | --- | ---: |
| **A1** | Icon Pending 24×24 mất hoàn toàn | **576** |
| **A2** | Antialias/font rasterization thay đổi nhẹ | **1.440** |
| **A3** | Label đổi vị trí vài px | **2.160** |
| **A4** | Nút Lưu bị thay/ẩn một vùng lớn | **4.320** |
| **A5** | Actual có chiều cao 780px thay vì 800px | Không tính D |
| **A6** | Tương tác `onClick` trở thành no-op, bitmap y hệt | **0** |

Yêu cầu:

1. Tính tổng số pixel của ảnh reference.
2. Tính D cho A1–A4, **làm tròn tối đa hai chữ số thập phân** khi cần.
3. Theo **quy tắc đơn giản đã cho**, ca nào PASS/FAIL? A5 phải xử lý ra sao?
4. Ca nào có thể là **false negative** dù comparator PASS?
5. Nếu giảm threshold từ 0,5% xuống **0,1%** thì A1 đổi kết quả không? Việc hạ ngưỡng có tự giải quyết các lỗi hành vi A6 không?
6. Nếu ngưỡng tăng lên **1%**, A3 đổi kết quả như thế nào? Có nên tăng ngưỡng để hết fail mà không xem diff?

### Phần B — chọn screenshot matrix tiết kiệm

Giả sử Product có:

~~~text
UI states: 4  (Pending, Synced, Conflict, Error)
Themes:    3  (Light, Dark, High contrast)
Widths:    5  (320, 360, 600, 840, 1024dp)
Locales:   4  (vi, en, ja, ar)
FontScale: 3  (1.0, 1.3, 2.0)
~~~

1. Nếu chụp **tất cả** tổ hợp, cần bao nhiêu ảnh?
2. Bộ `VIS-01`–`VIS-09` ở mục 5 chỉ có 9 ảnh, giảm bao nhiêu ảnh và bao nhiêu **% số ảnh** so với full Cartesian product?
3. Việc giảm số lượng ảnh có chứng minh “coverage 98,75%” không? Vì sao?
4. Đề xuất tối thiểu **sáu golden** cho đợt PR chỉ thay typography và status badge, với lý do từng ảnh.
5. Có cần một golden cho mọi locale trên mọi kích thước không? Khi nào cần bổ sung một tổ hợp đặc biệt?

### Phần C — đánh giá diff bằng bằng chứng

Mỗi tình huống là một PR độc lập:

- **C1:** Designer đã phê duyệt thay badge Pending từ outline sang filled. Diff chỉ ở badge và padding quanh nó; tests semantics/click pass.
- **C2:** Icon cảnh báo Conflict biến mất, diff nhỏ hơn ngưỡng cho phép; PM chưa yêu cầu bỏ icon.
- **C3:** Golden tạo trên macOS, actual được render trên Linux, diff chỉ tập trung ở glyph anti-alias và không có thay đổi UI code.
- **C4:** Golden và actual khớp tuyệt đối; nút Lưu bị sửa thành `onClick = {}`.
- **C5:** Actual 360×780 trong khi reference 360×800; nguyên nhân có thể là preview bounds thay đổi.
- **C6:** Ảnh có tên và avatar của người học thật trong CI artifact.
- **C7:** Một commit thay `AppTheme` làm 150 goldens khác màu; reviewer chưa xác nhận phạm vi ảnh hưởng.

Với mỗi ca, chọn một trong các phản ứng: **sửa UI**, **duyệt/cập nhật golden có review**, **ổn định test environment**, **bổ sung test không dùng ảnh**, **điều tra dimension**, **xử lý privacy artifact**, hoặc **chưa duyệt cần triage**. Có thể có **hơn một hành động** cho cùng ca.

### Phần D — ghép loại kiểm thử với rủi ro

Chọn **screenshot**, **Compose semantics/interaction**, **Room/Repository integration**, **device/instrumented**, hoặc **benchmark/trace** cho mỗi lỗi:

1. D1: Chữ dài Pending bị cắt ở width320dp/fontScale2.0.
2. D2: Click nút Lưu không gọi callback.
3. D3: ViewModel báo Synced sau khi HTTP gửi request, chưa có ACK.
4. D4: WorkManager retry làm server áp dụng mutation hai lần.
5. D5: Nút Lưu bị IME che sau khi nhập liệu trên thiết bị có cutout.
6. D6: Dark theme làm icon Error gần như không phân biệt với background.
7. D7: Animation của progress indicator giật 10 frames/giây.
8. D8: App hiển thị ảnh đúng nhưng TalkBack không có contentDescription cho icon-only button.

Nêu tối thiểu một **oracle cụ thể** cho từng ca. Không trả lời chung “chạy screenshot test và kiểm tra”.

### Phần E — kiểm tra fixture và baseline process

Đội phát hiện:

~~~text
Reference:
  Pending UI, 360dp width, fontScale=1, vi
  tạo trên Windows với engine R1.

Actual:
  Pending UI, 360dp width, fontScale=1, vi
  tạo trên Linux CI với engine R2.

CI:
  Nếu có mismatch thì tự chạy "updateScreenshot..."
  rồi chạy validation lại và báo PASS.
~~~

1. Vì sao CI PASS hiện tại không chứng minh không có regression?
2. Hãy sửa **thứ tự công việc** và ai được quyền approve reference.
3. Với engine/host khác, phải làm gì trước khi kết luận code UI sai?
4. Nếu nội dung lấy từ backend thay đổi liên tục, giải pháp tốt nhất để screenshot deterministic là gì?
5. Có được mask toàn bộ card ghi chú chỉ để test không fail không?
6. Khi `@PreviewTest` bị rename, nên review điều gì trong golden changes?

### Phần F — lựa chọn fast gate theo ngân sách

Giả sử một PR chỉ sửa typography của `NoteSyncCard` nhưng không đổi Room/WorkManager. Nhóm có **15 phút** dành cho fast feedback:

| Test | Mục tiêu | Chi phí giả lập |
| --- | --- | ---: |
| **T1** | VIS-01 Pending base | 2 phút |
| **T2** | VIS-03 Pending fontScale2.0 | 3 phút |
| **T3** | VIS-05 Conflict 1.3 | 3 phút |
| **T4** | Compose semantics text + Save click | 2 phút |
| **T5** | Room/Repository “ACK cũ không clear rev mới” | 4 phút |
| **T6** | Device IME/insets | 7 phút |
| **T7** | Nightly dark + tablet visual batch | 6 phút |

Câu hỏi:

1. Chọn **T1+T2+T3+T4+T5** có nằm trong ngân sách không? Tính thời gian còn lại.
2. Nếu chỉ thay typography, tại sao vẫn có thể chọn T5 trong suite chung? Nếu thật sự bị giới hạn thời gian, T5 có nên được bỏ khỏi **release gate** không?
3. Vì sao T6 có thể chuyển sang device CI/nightly, nhưng nếu PR sửa edge-to-edge thì cần đổi quyết định?
4. Nếu T2 fail vì nút bị cắt, có được update golden rồi merge không?
5. Nếu tất cả T1–T3 pass nhưng T4 fail, có được phát hành chỉ vì visual tests xanh không?

### Phần G — tự lập test plan

Thiết kế **ít nhất 12 test cases** theo mẫu:

~~~text
Test ID:
Risk:
Fixture / viewport / environment:
Trigger:
Visual oracle:
Non-visual oracle (nếu cần):
Expected decision on mismatch:
Layer / priority:
~~~

Phải bao gồm các trường hợp:

- Pending ở phone nhỏ.
- Pending với fontScale 2.0.
- Conflict với text dài.
- Dark theme contrast.
- Golden với locale tiếng Việt và dịch RTL nếu app hỗ trợ.
- Một dimension mismatch.
- Một lỗi callback mà screenshot pass.
- Một false negative do icon nhỏ.
- Một false positive do khác host/font.
- Một trường hợp state nghiệp vụ sai dù ảnh đúng.
- Một baseline update có chủ đích và review.
- Một CI artifact có dữ liệu nhạy cảm.

Với mỗi ca, chỉ ra **vì sao chính screenshot là/không là test phù hợp**. Không dùng “đẹp/không đẹp” làm oracle duy nhất.

## 19. Đáp án và tự đối chiếu

### Đáp án A — phép tính pixel và quyết định

**A1.** Tổng pixel:

\[
360 \times 800 = 288{,}000
\]

**A2.** Từng tỷ lệ:

| Ca | Phép tính | D | Kết quả với ngưỡng ≤0,5% |
| --- | --- | ---: | --- |
| A1 | 576 / 288.000 × 100% | **0,20%** | **PASS** |
| A2 | 1.440 / 288.000 × 100% | **0,50%** | **PASS** tại biên |
| A3 | 2.160 / 288.000 × 100% | **0,75%** | **FAIL** |
| A4 | 4.320 / 288.000 × 100% | **1,50%** | **FAIL** |
| A5 | Kích thước khác | N/A | **FAIL** dimension mismatch |
| A6 | Không có pixel nào khác | **0,00%** | **PASS** về ảnh, nhưng callback sai |

**A3.** A1 có thể là **false negative** vì icon Pending mất mà vẫn ≤0,5%. A6 **chắc chắn không được phát hiện bằng bitmap** vì handler rỗng tạo ra cùng ảnh; phải có interaction assertion.

**A4.** Hạ threshold xuống 0,1% thì A1 **FAIL** vì 0,20% > 0,10%. Điều này **không** phát hiện A6: 0 pixel khác vẫn pass mọi ngưỡng không âm.

**A5.** Tăng lên 1% thì A3 **PASS** (0,75% ≤ 1%) dù label có thể lệch không chủ đích. Không tăng threshold mà không kiểm tra diff và negative control.

**Giới hạn phép tính:** Bài đã giả định quy tắc đếm pixel khác, không mô tả mọi thuật toán thật. Pixel anti-alias thường có độ lệch từng channel; ảnh thực cần kiểm tra đúng thuật toán/tolerance của library.

### Đáp án B — số golden

**B1.** Full Cartesian product:

\[
4 \times 3 \times 5 \times 4 \times 3 = 720
\]

**B2.** Chỉ 9 ảnh: giảm `720−9=711` ảnh. Tỷ lệ giảm số lượng:

\[
\frac{711}{720}\times100\% = 98.75\%
\]

**B3.** Không. **98,75% là tỷ lệ giảm số file**, không phải test coverage. Có thể còn thiếu một kết hợp rủi ro; cũng có thể phần lớn 711 ảnh không bổ sung phát hiện lỗi mới. Đo coverage bằng **rủi ro/biến thể quan trọng và bug detection**, không chỉ số tổ hợp.

**B4.** Sáu golden gợi ý:

1. Pending vi 360dp/light/1.0 — baseline.
2. Pending vi 320dp/light/1.0 — chữ dài ở width nhỏ.
3. Pending vi 360dp/light/2.0 — font lớn.
4. Synced vi 360dp/dark/1.0 — badge color variant.
5. Conflict vi 360dp/light/1.3 — text và CTA.
6. Pending vi 840dp/light/1.0 — adaptive/wide layout.

Tùy PR có sửa dark palette hay không, có thể đổi (4) sang Error/dark hoặc (6) sang conflict/600dp; lựa chọn phải **nêu rủi ro**. Thêm semantic tests cho nhãn/click vì sáu golden không thể bảo vệ callback.

**B5.** Không cần toàn bộ locale×width. Ưu tiên ngôn ngữ dài, chữ RTL và tổ hợp hẹp/font lớn có khả năng lộ lỗi. Khi bug từ locale `ar`/RTL hoặc `ja` glyph xảy ra, thêm một golden/device test ở đúng tổ hợp và giữ nó như regression. Phải dùng **string resources thật** để test translation, không chỉ hard-coded preview text.

### Đáp án C — hành động khi thấy diff

| Ca | Quyết định chính | Lý do/bước bổ sung |
| --- | --- | --- |
| **C1** | **Review + cập nhật golden** | Thay đổi thiết kế đã duyệt, xác minh mọi biến thể có liên quan |
| **C2** | **Sửa UI hoặc xác minh spec**, thêm ROI/assertion | Icon mất là bug có thể bị threshold bỏ qua |
| **C3** | **Ổn định môi trường** | Font host/renderer khác trước khi kết luận regression |
| **C4** | **Bổ sung Compose interaction test** và sửa callback | Ảnh khớp không có nghĩa hành động đúng |
| **C5** | **Điều tra dimension/config** | Không resize/crop mù để pass |
| **C6** | **Xử lý privacy artifacts** | Thay fixture giả, hạn chế/loại artifact không được phép |
| **C7** | **Chưa duyệt, cần triage** | Xem pattern diff, design token change, không accept all 150 ảnh |

Trong C1, nếu review phát hiện một bug khác không thuộc design scope, vẫn phải **sửa bug** trước khi approve golden. Trong C3, nếu một phần diff vẫn còn sau cố định runner, xét phần còn lại riêng.

### Đáp án D — chọn oracle đúng lớp

| Ca | Test chính | Oracle cần có |
| --- | --- | --- |
| **D1** | Screenshot VIS-02/VIS-03 + device | Chữ đủ đọc, nút reachable, không overflow |
| **D2** | Compose interaction | Click tăng fake save count/Repository call đúng một lần |
| **D3** | ViewModel/Room integration | Pending giữ cho tới ACK đúng revision/mutation ID |
| **D4** | WorkManager/MockWebServer/backend idempotency | Retry same key, server business effect một lần |
| **D5** | Device/instrumented IME/insets | Sau mở keyboard vẫn nhìn/chạm được Save, scroll nếu cần |
| **D6** | Dark screenshot + contrast check | Icon vẫn thấy và đạt yêu cầu tương phản |
| **D7** | Macrobenchmark/JankStats/trace | Frame timing/jank theo mục tiêu performance |
| **D8** | Accessibility semantics/TalkBack | Button có label/role/focus đúng; người dùng nghe được |

**D3/D4** có thể có screenshot để xác nhận text cuối cùng được vẽ, nhưng screenshot **không chứng minh logic** ACK hoặc ledger. **D7** cần công cụ đo thời gian, một frame tĩnh không xác nhận animation 10 FPS.

### Đáp án E — quy trình baseline

**E1.** CI tự update reference rồi validate làm mismatch biến mất mà không có review; có thể ghi nhận một bug thành golden mới. “PASS” lúc này chỉ nói actual vừa được lưu khớp với chính nó.

**E2.** Chạy **validate** trên runner/config chuẩn → xuất Reference/Actual/Diff/metadata → reviewer phân loại → nếu change có chủ đích thì generate **proposed** goldens → design/QA approve trong PR → merge baseline → validate lại. CI validation **không tự duyệt**.

**E3.** Đồng nhất host/renderer/JDK/AGP/fonts hoặc dùng tolerance có căn cứ sau điều tra. Nếu engine upgrade là chủ đích, review renderer drift như một đợt baseline migration; không quy mọi sai pixel cho UI code.

**E4.** Truyền **immutable fake UiState**, asset ảnh tĩnh, clock/locale ổn định; không gọi backend live từ Preview. Unit/integration tests sẽ kiểm tra remote data riêng.

**E5.** **Không.** Mask cả card làm test mất oracle. Dùng fake asset hoặc mask vùng thật sự dynamic nhỏ, có lý do và test khác bảo vệ vùng quan trọng.

**E6.** Tên preview thường tham gia mapping reference. Khi rename, kiểm tra **file golden cũ bị xóa**, **golden mới được thêm**, metadata/coverage có được giữ hay không; không coi “missing reference” là lý do auto-approve.

### Đáp án F — chọn smoke gate

**F1.** `2 + 3 + 3 + 2 + 4 = 14 phút`. Còn **1 phút** của ngân sách 15 phút, theo giả định không tính startup overhead.

**F2.** T5 bảo vệ **data integrity** trước việc screenshot fixture render đúng nhưng domain sai. Nếu pipeline toàn hệ thống có một P0 release suite, không bỏ nó khỏi release gate vì giới hạn fast feedback; có thể sắp lịch job riêng, chạy song song hoặc nightly tùy policy, nhưng **phải đủ bằng chứng trước phát hành**.

**F3.** Khi chỉ đổi typography, T6 IME/insets có thể được kiểm tra trong device/nightly hoặc release matrix nếu không có rủi ro trực tiếp. Nếu PR đổi edge-to-edge/insets/keyboard, T6 có thể trở thành **required PR gate** vì nguy cơ nút bị che đã trực tiếp tăng.

**F4.** Không. Nếu nút bị cắt là regression thật, phải sửa layout/scroll/insets và chạy lại; **không** duyệt golden sai để lấy xanh.

**F5.** Không. T4 fail chứng minh interaction không đúng dù bitmap khớp. Phải sửa chức năng trước phát hành.

### Đáp án G — một test plan mẫu

| Test | Fixture/trigger | Oracle và layer | Priority |
| --- | --- | --- | --- |
| **G01** | Pending vi 320dp | Golden + text không cắt, device scroll | P1 |
| **G02** | Pending fontScale2.0 | Golden + Save reachable | P1 |
| **G03** | Conflict text dài vi 360dp | Golden + CTA có click action | P1 |
| **G04** | Synced dark mode | Golden + contrast test | P1 |
| **G05** | Locale ar RTL (nếu hỗ trợ) | Golden/layout direction + navigation semantics | P1 |
| **G06** | Actual 360×780 vs golden 360×800 | Fail dimensions, kiểm tra viewport config | P1 |
| **G07** | Button onClick={} nhưng ảnh giống | Interaction test fail; bitmap pass | **P0** nếu lưu dữ liệu bị hỏng |
| **G08** | Icon Pending 24×24 mất dưới threshold | Component crop/ROI hoặc semantics fail | P1 |
| **G09** | Host khác gây glyph anti-alias | Re-run normalized runner; phân loại noise | P2 |
| **G10** | Room chưa ACK, UI báo synced | Repository/Room/ViewModel fail; image-only không đủ | **P0** |
| **G11** | Designer đổi badge có approval | Golden diff được review rồi update | P2 nếu chỉ thay hình thức |
| **G12** | Ảnh CI chứa email/note thật | Privacy/fixture review block release artifact | **P0** nếu lộ dữ liệu |

Điểm cần tự kiểm: Mỗi test phải nêu **fixture + trigger + oracle** và phân biệt **điều screenshot kiểm chứng** với **điều bắt buộc dựa vào semantics/data/device**. P0/P1 có thể thay đổi theo độ nhạy dữ liệu và hợp đồng sản phẩm; không gán priority chỉ dựa vào tỷ lệ pixel khác.


## 20. Checklist nghiệm thu screenshot testing

### 20.1. Trước khi tạo golden

- [ ] Đã xác định **mục đích kiểm thử visual** và một số rủi ro cụ thể.
- [ ] Component có thể render từ **immutable UiState**, không phụ thuộc backend/Room/WorkManager thật khi Preview.
- [ ] Fixture dùng dữ liệu giả, clock/IDs/assets cố định, không nhận dạng người dùng.
- [ ] Mỗi golden có UI state cụ thể: Pending/Synced/Conflict/Error.
- [ ] Cấu hình width/height/locale/fontScale/theme/capture scope được xác định.
- [ ] Đã lựa chọn test matrix theo rủi ro; không tự nhân mọi tổ hợp vô hạn.
- [ ] Có layout chịu được 320dp/fontScale lớn hoặc có test riêng cho các trường hợp đó.
- [ ] Tên preview/golden ổn định và có thể truy vết yêu cầu thiết kế.
- [ ] Toolchain tương thích: AGP, Compose, Kotlin, JDK, screenshot engine.
- [ ] Đã thống nhất renderer/runner host-side hay device, không so giữa hai engine tùy tiện.

### 20.2. Khi chạy validation

- [ ] Validation **không** tự update reference.
- [ ] Kết quả gồm **reference, actual, diff và metadata**, có đường xem trong CI.
- [ ] Dimension mismatch được phân loại riêng; không resize/crop im lặng.
- [ ] Threshold/tolerance/algorithm được mô tả bằng đúng đơn vị và version tool.
- [ ] Nếu có mask, có lý do, tọa độ và owner; vùng quan trọng không bị che.
- [ ] Có negative control chứng minh icon/label/CTA quan trọng bị xóa sẽ gây fail ở ít nhất một assertion.
- [ ] Không dùng `Thread.sleep` để “chờ UI ổn định”; dùng fixture và đồng bộ test phù hợp.
- [ ] Không chụp animation ở frame ngẫu nhiên rồi coi diff là regression.
- [ ] Không trộn cache/network dữ liệu thật vào golden.
- [ ] Mọi khác biệt ảnh có phê duyệt hoặc được điều tra; không chỉ theo match %.
- [ ] Không xem `0% pixel diff` là chứng minh app có hành vi đúng.

### 20.3. Khi review và thay golden

- [ ] Đã so với design spec/PR scope.
- [ ] Người review kiểm tra **vị trí lỗi trong diff**, không chỉ tổng số pixel.
- [ ] Nếu là bug, đã sửa UI và giữ reference đúng trước đó.
- [ ] Nếu là change hợp lệ, đã có design/QA approval và mô tả trong PR.
- [ ] Nếu là renderer drift, đã xử lý runner/version hoặc rebaseline theo đợt có kiểm soát.
- [ ] Khi đổi tên `@PreviewTest`, đã review old/new reference mapping.
- [ ] Đã kiểm tra dark/light, fontScale, screen sizes và locale liên quan.
- [ ] Có kiểm thử behavior/semantics song hành cho vùng chức năng.
- [ ] Không đưa screenshot có dữ liệu cá nhân nhạy cảm lên PR/CI artifact.
- [ ] Đã chạy lại validation sau khi golden được duyệt.

### 20.4. Khi kết hợp với release gate

- [ ] Compose semantics xác minh text/role/click behavior.
- [ ] Accessibility checks và TalkBack/manual được thực hiện nơi cần.
- [ ] Touch target, contrast, font-size lớn và scrollability có bằng chứng.
- [ ] Room/Repository kiểm tra state Pending/Synced phản ánh ACK đúng.
- [ ] WorkManager/network/backend idempotency có test độc lập nếu rủi ro liên quan.
- [ ] Device/instrumented tests bao phủ IME/insets/system bars khi ảnh Preview không đủ.
- [ ] Performance/motion được đo bằng công cụ timing/benchmark khi có yêu cầu.
- [ ] Khi screenshot test fail, release gate không bị bypass chỉ bằng update-all reference.
- [ ] Các visual regressions nghiêm trọng P1 và data/privacy/accessibility P0 được xử lý đúng policy.
- [ ] Bộ test không quá lớn đến mức đội không còn review được goldens.
- [ ] Đã có người chịu trách nhiệm quản lý golden, CI runner và test flakiness.

### 20.5. Mẫu biên bản đánh giá ảnh

~~~text
Test ID:            VIS-03
Risk:               UI-R02 / fontScale2.0 che nút
Fixture:            Pending, vi, note giả
Capture:            Compose Preview / Layoutlib
Reference:          360dp × 280dp, AppTheme explicit
Actual:             360dp × 280dp, cùng runner
Comparison:         Pixel mismatch theo engine hiện tại
Diff location:      Status label + vùng Save button
Design change:      Không nằm trong scope PR
Semantics evidence: Save callback PASS
Device evidence:    Save button CLIPPED at large font
Decision:           FIX UI, KEEP old reference
Owner:              Android UI / QA
Next step:          Sửa layout & rerun VIS-03 + device test
Private data:       NONE
~~~

Nếu một biên bản chỉ ghi **“diff=0,4%; PASS”** mà không biết icon warning đã bị xóa hay không, đó **chưa phải** một đánh giá đạt chất lượng.

## 21. Tổng kết và nguồn đọc thêm

### 21.1. Sơ đồ quyết định cuối bài

~~~mermaid
flowchart TD
    A["Cần bảo vệ UI Android sau thay đổi"] --> B{"Rủi ro chủ yếu thuộc loại gì?"}
    B -->|"Color/layout/typography"| C["Golden + deterministic UI state"]
    B -->|"Callback/interaction"| D["Compose semantics & actions"]
    B -->|"Room/WorkManager/ACK"| E["Repository/DB/network integration"]
    B -->|"Insets/IME/real-device"| F["Instrumented/device tests"]
    B -->|"Motion/performance"| G["Benchmark/trace"]
    C --> H["Compare reference/actual/diff"]
    H --> I{"Environment/config khớp?"}
    I -->|"Không"| J["Normalize/khóa môi trường"]
    I -->|"Có"| K{"Diff là change được duyệt?"}
    K -->|"Không, bug"| L["Sửa UI, giữ golden"]
    K -->|"Có"| M["Approve golden trong PR"]
    D --> N["Tổng hợp bằng chứng nhiều lớp"]
    E --> N
    F --> N
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Đánh giá release gate theo rủi ro"]
~~~

### 21.2. Mười nguyên tắc cốt lõi

1. **Screenshot test đo khác biệt thị giác**, không đo tất cả hành vi, khả năng truy cập hay dữ liệu.
2. **Reference/golden là ảnh đã được duyệt**, không tự đồng nghĩa với thiết kế đúng; actual khác golden cần review nguyên nhân.
3. **Giữ fixture deterministic**: state, clock, assets, font, locale, theme, size và renderer.
4. **Chọn một số golden đại diện có rủi ro cao**, không nhân mọi UI states, themes, widths, locales và scales.
5. **Pixel threshold có thể tạo cả false positive và false negative**. Ảnh 360×800 thiếu icon 24×24 chỉ chiếm 0,2%.
6. **Dimension mismatch khác pixel mismatch**; không resize/crop tùy tiện để pass.
7. **Host-side Preview khác emulator/device**; phải kiểm tra insets, IME, accessibility và rendering đặc thù ở nơi phù hợp.
8. **Compose semantics/interaction tests là đồng đội của golden**: một nút có thể trông đúng nhưng onClick rỗng.
9. **CI validation phải tách khỏi golden approval**; không tự chấp nhận mọi reference mới sau mismatch.
10. **Release gate dùng nhiều bằng chứng**: screenshot cho visual, Compose test cho hành động, Room/WorkManager/backend cho trạng thái, thiết bị và benchmark cho trải nghiệm thật.

### 21.3. Các nguồn chính thức và tham khảo chuyên sâu

1. [Android Developers — Screenshot testing](https://developer.android.com/training/testing/ui-tests/screenshot) — định nghĩa reference/actual/diff, khi nào nên dùng, giới hạn cross-platform và chiến lược chọn số ảnh.
2. [Android Developers — Compose Preview Screenshot Testing](https://developer.android.com/studio/preview/compose-screenshot-testing) — `@PreviewTest`, legacy standalone plugin, reference/validation/report và lưu ý phiên bản.
3. [Android Developers — Screenshot testing with AGP test suites](https://developer.android.com/studio/preview/compose-screenshot-testing-with-testsuites) — DSL test suites, flags, engine, Gradle tasks và report.
4. [Android Developers — Compose screenshot testing release notes](https://developer.android.com/studio/preview/compose-screenshot-testing-release-notes) — tình trạng experimental, API changes và các phiên bản.
5. [Android Developers — Test Jetpack Compose UIs](https://developer.android.com/develop/ui/compose/testing) — `createComposeRule`, test tags, semantics, actions và assertions.
6. [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics) — mô hình semantics, nội dung TalkBack và vai trò node.
7. [Android Developers — Compose UI testing cheat sheet](https://developer.android.com/develop/ui/compose/testing/testing-cheatsheet) — nhanh chóng tra các APIs phổ biến.
8. [Android Developers — Composable previews](https://developer.android.com/develop/ui/compose/tooling/previews) — preview parameters, thiết bị, uiMode và cấu hình kích thước.
9. [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility) — semantics, accessibility services, kiểm thử và hiệu chỉnh UI.
10. [Android Developers — Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing) — hành vi screen reader, touch target, tools và manual testing.
11. [Android Developers — App architecture](https://developer.android.com/topic/architecture) — phân lớp UI/Domain/Data và source of truth.
12. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room, pending sync và trạng thái dữ liệu.
13. [Android Developers — Test persistent work](https://developer.android.com/develop/background-work/background-tasks/testing/persistent) — WorkManager testing, scheduler/worker implementation.
14. [Android Developers — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator) — kiểm thử xuyên ứng dụng/system UI.
15. [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — đo hiệu năng/chuyển động thay vì chỉ so một frame.
16. [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats) — frame timing/jank.
17. [Android Developers — App resources/localization](https://developer.android.com/guide/topics/resources/localization) — localized strings và biến thể layout.
18. [Android API — Compose SemanticsNodeInteraction.captureToImage](https://developer.android.com/reference/kotlin/androidx/compose/ui/test/SemanticsNodeInteraction#captureToImage) — capture một node để kiểm tra; comparator/approval là bước riêng.
19. [Android Developers — Adaptive layouts](https://developer.android.com/develop/ui/compose/layouts/adaptive) — bố cục theo không gian cửa sổ.
20. [Android Developers — Android testing overview](https://developer.android.com/training/testing) — test architecture từ local đến instrumentation.

**Lưu ý về tính cập nhật:** Các ví dụ AGP test suites phản ánh hướng dẫn Android Developers được đối chiếu trong tháng 12/2026; vì tooling screenshot đang trong giai đoạn experimental, **phiên bản alpha, Gradle DSL, tên task và đường dẫn report có thể thay đổi**. Khi chạy một dự án thật, đọc hướng dẫn tương thích đúng phiên bản AGP/Compose Screenshot Engine của dự án, không tự coi ví dụ là chuẩn vĩnh viễn.

### 21.4. Ghi chú triển khai STEP 4

Các snippet Kotlin, Gradle, Compose Preview và instrumentation là **ví dụ giáo dục** dành cho một ứng dụng Android được lắp ghép đúng package/theme/dependency. Không phải tất cả snippet nằm cùng một source set, không tự tạo backend/Room/WorkerFactory. Phải cấu hình đúng Android Gradle Plugin, Kotlin, Compose Compiler, AndroidX Compose Test, test runner, screenshot engine và các test dependencies trước khi chạy. Không dùng ảnh hoặc thông tin người dùng thật trong golden.

Bài này chỉ viết nội dung cho **STEP 4**. **Chưa chạy Gradle, thiết bị/emulator, screenshot validation thực tế hoặc Content QA chuyên môn ở STEP 6.** Sau khi đọc lại Markdown đầy đủ và xác nhận đúng nội dung, mới cập nhật field `status` trong YAML được giao.
