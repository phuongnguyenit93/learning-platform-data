# Thiết kế giao diện chịu được chuỗi dài và cỡ chữ lớn

## 1. Vì sao màn hình đẹp ở một ngôn ngữ vẫn có thể không dùng được?

Một màn hình ghi chú được thiết kế trên thiết bị cao cấp với tiếng Anh và font mặc định có thể trông rất gọn: hai nút **Save** và **Delete** nằm cạnh nhau, dòng trạng thái **Sync complete** nằm gọn trong một hàng, còn tiêu đề ghi chú vừa đúng một dòng. Nhưng khi chuyển sang **tiếng Đức**, nút Delete có thể thành **„Notiz endgültig löschen“**; với **cỡ chữ trợ năng lớn** trên iPhone, hai nút có thể đè nhau; với **tiếng Ả Rập**, icon và trình tự đọc cần tôn trọng bố cục RTL. Trường hợp nghiêm trọng là người dùng **không tìm hoặc không kích hoạt được nút Lưu**, thậm chí vô tình nhấn nhầm hành động xóa.

Vì vậy, **thiết kế giao diện chịu được chuỗi dài và cỡ chữ lớn** không phải là tìm mẹo làm chữ nhỏ cho vừa khung. Đó là thiết kế để **nội dung được phép chiếm không gian cần thiết**, giao diện có thể **chuyển cấu trúc thích ứng**, người dùng **đọc, hiểu và thao tác được**, trong khi dữ liệu nghiệp vụ vẫn an toàn khi thay đổi locale, font scale, xoay thiết bị hoặc khôi phục từ nền.

Bài nằm trong chương **Quốc tế hóa** của dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền, đồng thời đánh giá phương án đa nền tảng khi thích hợp. Ví dụ dùng ứng dụng ghi chú offline-first **FieldNotes** trên **Kotlin/Jetpack Compose và Swift/SwiftUI**, với nhánh Android Views/UIKit khi duy trì mã cũ. **SPECIAL_NOTE của Prime rỗng, không có PRACTICE_CONTEXT**; số đo, thiết bị và kết quả kiểm thử trong các tình huống phía dưới đều là **fixture tổng hợp để học**, chưa phải dữ liệu đo từ máy thật.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **text expansion do dịch**, **font scaling do cài đặt hệ thống**, **Dynamic Type/accessibility sizes**, **mật độ pixel**, **chữ dài không có điểm ngắt** và **RTL/bidi**.
2. Xác định **bố cục bị clipping, truncation, overlap, off-screen, mất focus, không cuộn tới được** hoặc đạt về mặt kỹ thuật nhưng không thể hoàn thành tác vụ.
3. Thiết kế **text-first layout** để ô chữ đo theo nội dung, có thể wrap/reflow/scroll, không phụ thuộc độ dài chuỗi nguồn.
4. Viết giao diện **Android Compose** với **sp, Material typography, modifier layout, Column/FlowRow, weight, scroll** và xử lý font scale đúng.
5. Sửa **Android XML Views/ConstraintLayout** bằng wrap_content, multiline, start/end constraints, AutoSize một cách thận trọng, không ép maxLines=1 vô điều kiện.
6. Viết giao diện **SwiftUI** hỗ trợ Dynamic Type với **semantic fonts, ViewThatFits/AnyLayout, ScrollView, multiline labels, @ScaledMetric** và cập nhật đúng safe area.
7. Sửa **UIKit UILabel/UIButton** với **preferredFont, UIFontMetrics, adjustsFontForContentSizeCategory, numberOfLines và Auto Layout**.
8. Thiết kế **dialog, nút nguy hiểm, form, list item, empty state, notification, share UI** thích ứng với locale và chữ lớn.
9. Kiểm **en-XA/ar-XB, Xcode pseudolanguages, RTL, VoiceOver/TalkBack, Dynamic Type, display size và process restoration**.
10. Tính các budget bố cục từ fixture, áp dụng **release gate**, viết acceptance tests/Gherkin và phản biện những cách “sửa” làm suy giảm accessibility.

## 2. Hai tác nhân khác nhau: ngôn ngữ dài và cỡ chữ lớn

### 2.1. Chuỗi dịch dài hơn không theo một hệ số cố định

Một câu tiếng Anh ngắn có thể thành câu tiếng Đức dài hơn, nhưng cũng có trường hợp tiếng Trung gọn hơn hoặc chữ Ả Rập có shaping và khoảng chiếm khác. **Không tồn tại hệ số nhân 1,3 hoặc 1,5 có thể đảm bảo mọi bản dịch vừa khung**. Một đơn vị Unicode cũng không tương đương một glyph hoặc một độ rộng hiển thị: tiếng Việt có dấu, emoji dùng grapheme clusters, tiếng Đức có từ ghép dài, tiếng Nhật có quy tắc ngắt dòng khác, Arabic/Hebrew có hướng viết phải sang trái.

### 2.2. Cỡ chữ lớn không phải chỉ tăng số ký tự

Người dùng có thể chọn **font scale 1,3; 1,6; 2,0** trên Android hoặc các cỡ **Accessibility Dynamic Type** trên iOS. Khi font lớn, text không chỉ cần chiều rộng mà còn cần **chiều cao dòng, khoảng cách giữa các vùng, vị trí focus/scroll và vùng chạm**. Android 14+ có cơ chế **nonlinear font scaling**; đừng tính width từ 1x bằng cách nhân thẳng fontScale=2 và giả chính xác. iOS Dynamic Type cũng phụ thuộc **text style và category**, không có một hệ số chung cho mọi kiểu chữ.

### 2.3. Màn hình hẹp làm hai vấn đề cộng hưởng

Một nhãn có thể vừa trên tablet ở font lớn và vừa trên điện thoại ở font mặc định, nhưng **không vừa trên điện thoại hẹp với font lớn**. Kiểm thử phải kết hợp **locale × kích thước màn × text scale × hướng bố cục**, không tách các trục rồi suy đã đủ coverage.

### 2.4. “Có thể nhìn thấy một phần” chưa phải PASS

Nút có label rút thành **“Notiz endgültig…”** vẫn có thể bấm được, nhưng người dùng không biết là **xóa vĩnh viễn** hay **di chuyển vào thùng rác**. Với hành động nguy hiểm, bỏ phần phân biệt nghĩa là lỗi nghiêm trọng. Tương tự, một TextView bị cắt dòng sau chữ **“Không thể”** có thể đảo hoàn toàn ý nghĩa thông báo.

## 3. Định nghĩa thiết kế chịu giãn nở nội dung

Một màn hình được coi là **chịu chuỗi dài/cỡ chữ lớn** khi, trên tập cấu hình đã đăng ký trước, các tác vụ cốt lõi đáp ứng:

| Thuộc tính | Điều cần kiểm | Không thể thay thế bằng |
|---|---|---|
| **Đủ nghĩa** | Nội dung quyết định hành động không bị cắt, sai hoặc ẩn | Một dấu ba chấm trên nút nguy hiểm. |
| **Đọc được** | Font theo preference, contrast/line spacing hợp lý | Thu nhỏ text xuống 9sp/9pt để vừa một hàng. |
| **Thao tác được** | Save/Cancel/Delete vẫn nhấn được; vùng chạm không đè | Text chỉ xuất hiện trong accessibility tree nhưng control ngoài viewport. |
| **Reflow** | Hàng có thể xuống dòng/xếp dọc, list item cao lên | Chiều cao cố định gây chồng text. |
| **Reachability** | Tất cả các vùng quan trọng cuộn tới/focus tới được | Ẩn phần dưới màn hình, cắt tràn. |
| **RTL/bidi** | Layout direction và mixed-script được xử lý hợp lý | Đảo mọi ký tự hoặc mirror mọi ảnh. |
| **State safety** | Đổi locale/font không mất draft, không đổi account owner | Khởi động lại app kèm xóa database. |
| **Test evidence** | Có device/OS/locale/font size và actual observation | Screenshot ở một kích thước mặc định. |

### 3.1. Nội dung chính trước đồ trang trí

Trong editor, các hành động **Save** và **Cancel** phải còn khả dụng; icon trang trí, subtitle và secondary badges có thể được thay bố cục, chuyển vùng hoặc ẩn theo policy nếu không làm mất thông tin quan trọng. Không dành nửa chiều ngang cho icon không thiết yếu rồi buộc label Save bị cắt.

### 3.2. Tách ưu tiên thông tin khỏi chiều dài UI

Một danh sách có thể hiển thị **title tối đa ba dòng** rồi cho mở details nếu title dài, nhưng nút **Xóa vĩnh viễn** có thể bắt buộc đọc đủ. Quy tắc truncation phải theo **loại nội dung và khả năng khám phá phần đầy đủ**, không áp “maxLines=1 cho mọi Text” để tạo giao diện thẳng hàng.

## 4. Các kiểu lỗi thường gặp

| Loại lỗi | Biểu hiện | Oracle để phát hiện |
|---|---|---|
| **CLIP** | Chữ bị cắt mất glyph/dấu | Screenshot/pixel review + bounds và full semantics text. |
| **ELLIPSIS_UNSAFE** | “Xóa vĩnh…” trên destructive button | Full meaning visible hoặc alternative accessible/confirmation được kiểm. |
| **OVERLAP** | Text đè icon hoặc nút bên cạnh | UI bounds không giao nhau ngoài thiết kế, tap target còn nhận. |
| **FIXED_HEIGHT** | Row cao 48dp nhưng title ba dòng | Height thích ứng hoặc layout đổi cấu trúc. |
| **HORIZONTAL_SCROLL_REQUIRED** | Màn hình form phải kéo ngang để đọc/nộp | Nội dung reflow trong viewport được hỗ trợ. |
| **KEYBOARD_OBSCURED** | Bàn phím che nút Save khi font lớn | Inset/scroll/IME navigation đúng. |
| **FOCUS_TRAP** | VoiceOver/TalkBack không di chuyển đến control cuối | Focus traversal và cuộn tự động tới được. |
| **RTL_ORDER** | Nhãn/chevron/back behavior sai trong RTL | Directional assets và thứ tự tương tác được kiểm. |
| **STALE_LAYOUT** | Đổi cỡ chữ nhưng màn vẫn giữ cached height | Layout invalidated/recomposed khi configuration đổi. |
| **STATE_LOSS** | Recreate Activity/lifecycle làm mất note đang soạn | Persist draft/session, restore và tiếp tục thao tác. |

## 5. Kiến trúc: dữ liệu có ý nghĩa, layout được phép thay đổi

~~~mermaid
flowchart TD
    STATE["Domain state: note, sync status, owner"] --> MESSAGE["Localized resource + typed arguments"]
    LOCALE["Locale / region / text direction"] --> MESSAGE
    SIZE["Font scaling / Dynamic Type / viewport"] --> LAYOUT["Adaptive measurement and layout"]
    MESSAGE --> LAYOUT
    LAYOUT --> UI["Visible text, controls and semantics"]
    UI --> QA["Screenshot, interaction and assistive tests"]
    STATE --> STORE["Persist note and owner; never cached layout pixels"]
    STORE --> STATE
~~~

### 5.1. Không lưu kích thước text cũ như dữ liệu ứng dụng

Nếu item note có chiều cao được đo ở fontScale=1,0 và cache cứng **height=56dp** trong database, khi fontScale=2,0 chiều cao đó trở nên sai. Layout phải đo lại theo **text, font, locale, width constraints**. Có thể tối ưu caching với **cache key gồm config** và invalidation, nhưng không biến layout của một locale thành sự thật toàn cục.

### 5.2. Business state không gắn với dòng chữ đã dịch

Với app offline-first, giữ **SyncStatus.PENDING** và **count: Int**; presentation mới hiển thị **“3 ghi chú đang chờ đồng bộ”** hay câu tương đương theo locale. Khi text wrap thành ba dòng, logic sync và owner của note **không thay đổi**.

### 5.3. Chọn layout theo ràng buộc và nội dung

Một strategy tốt là **horizontal khi còn đủ chỗ cho nội dung quan trọng**, chuyển sang **vertical khi không đủ**, và cho màn hình **scroll tự nhiên**. Đừng chuyển layout chỉ theo tên thiết bị “iPhone vs iPad” khi chính font category và bản dịch có thể khiến một tablet cũng thiếu chỗ.

## 6. Đơn vị đo: dp, sp, pt và font scale

### 6.1. Android dp và sp phục vụ hai vai trò

**dp** dùng cho khoảng cách, padding, vùng chạm, kích thước layout tương đối mật độ; **sp** dùng cho cỡ chữ và chịu ảnh hưởng cài đặt font scale. Material typography của Compose được thiết kế với text styles phù hợp, nhưng **không tự đảm bảo** mọi container đặt chiều cao cứng hoặc một dòng sẽ chứa hết nội dung.

| Phần tử | Đơn vị gợi ý | Vì sao |
|---|---|---|
| Text size | **sp** / Material typography | Tôn trọng font preference; cần kiểm scale cao. |
| Padding/gap | **dp** | Bố cục nhất quán theo mật độ màn hình. |
| Button minimum touch target | **dp**, thường 48×48dp theo Android guidance | Đảm bảo thao tác, không chỉ kích thước chữ. |
| Content width | **constraints dp** | Phải co giãn với viewport/IME/insets. |
| Font expansion | Hệ đo chữ của Android | Không tự giả width tăng tuyến tính theo fontScale. |

### 6.2. Android 14 trở lên có nonlinear scaling

Theo tài liệu [Android — Font size scaling](https://developer.android.com/about/versions/14/features#non-linear-font-scaling), từ Android 14 hỗ trợ font scale tới **200%** với thuật toán phi tuyến: cỡ chữ lớn và nhỏ có thể được scale khác nhau để cải thiện khả năng đọc. Do đó:

- Không tính **sp = dp / fontScale** hoặc lấy **Text width ở 1,0 ×2** làm phép đo chính xác.
- Không hardcode text height vì nghĩ **2,0** có nghĩa tăng chính xác gấp hai.
- Dùng API density/font resolver/text layout để đo khi cần; kiểm thực tế ở **nhiều mức scaling**.
- Không đưa các thông số đo đã giả định vào app như một bảng pixel chuẩn cho mọi OS/fonts.

### 6.3. iOS point và Dynamic Type

SwiftUI **.font(.body), .font(.headline), .font(.caption)** dùng semantic text styles chịu **Dynamic Type**; UIKit có **UIFont.preferredFont(forTextStyle:)**. Trong iOS, **point** không phải pixel vật lý; rendering phải tính safe areas, device scale và accessibility categories. Một cỡ **Accessibility 3** là một mức cài đặt, **không phải hệ số 3 nhân với font**.

### 6.4. Mục tiêu truy cập không chỉ là kích thước font

Vùng chạm, contrast, hướng đọc, focus order, tên action và vị trí scroll đều ảnh hưởng. Android thường khuyến nghị vùng chạm khoảng **48dp**, Apple thường hướng đến **44×44pt**; đây là các mốc thực hành/guidance cần kiểm theo control và nền tảng, **không thay thế kiểm thử thao tác và accessiblity thực tế**.

## 7. Tư duy “text-first” để bố cục tự giãn

### 7.1. Để text quyết định chiều cao

Một item note nên có title/badge/meta được phép wrap thành nhiều dòng khi cần. Chiều cao item lấy từ **intrinsic content size / measured layout** thay vì **height=48dp** cố định. Nếu cần giới hạn title để giữ list dễ quét, phải có **cách mở xem đầy đủ** và label accessibility; không áp giới hạn đó lên thông báo lỗi làm người dùng không biết cách sửa.

### 7.2. Cho hành động chuyển từ ngang sang dọc

Ở font mặc định, hai hành động cùng hàng có thể tiết kiệm chỗ; khi không đủ chiều ngang, chuyển **Column/VStack**, mỗi button chiếm đủ chiều ngang và chiều cao lớn theo text. Với **Save/Cancel** hoặc **Delete/Cancel**, nếu còn mơ hồ, **xếp dọc mặc định trên màn hình nhỏ** là một lựa chọn đơn giản, ít rủi ro.

### 7.3. Dùng available width thật, không suy từ “thiết bị 360dp”

Viewport 360dp còn bị trừ **safe insets, padding, navigation rail, modal margins, keyboard, app bar**. Một row có thể chỉ còn 320dp cho hai nút. **Chỉ đo theo chiều rộng dành cho content**; đừng đo từ width màn hình rồi bỏ qua padding.

### 7.4. Tránh fix có vẻ đẹp nhưng làm mất khả năng đọc

**Giảm textSize khi overflow**, **minimumScaleFactor(0.4)**, **maxLines=1**, **TextOverflow.Ellipsis** và **horizontalScroll cho toàn form** có thể che vấn đề thay vì sửa. Chúng có mục đích hợp lệ trong secondary labels hoặc một thành phần nhất định; không dùng mặc định cho core actions/destructive text.

### 7.5. Duy trì thứ bậc typography

Khi chữ lớn, mọi vùng không nhất thiết giữ cùng tỷ lệ như thiết kế ở 1x. Có thể thay hierarchy: tiêu đề thành nhiều dòng, metadata chuyển xuống dưới, icon nằm cạnh thay vì chiếm hàng đầu. Nhưng **độ nổi bật của primary action và thông tin lỗi** phải còn rõ, không đẩy phần quan trọng ra khỏi vùng có thể cuộn đến.

## 8. Android Jetpack Compose: bố cục thích ứng an toàn

### 8.1. Một anti-pattern cần tránh

~~~kotlin
// Ví dụ không nên dùng cho button có bản dịch và font scale biến thiên.
Row(Modifier.height(48.dp)) {
    Button(onClick = onSave, modifier = Modifier.width(120.dp)) {
        Text("Save", maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
    Button(onClick = onDelete, modifier = Modifier.width(120.dp)) {
        Text("Delete forever", maxLines = 1)
    }
}
~~~

Lỗi ở đây không phải bản thân **Row** hay **48dp**, mà là sự kết hợp **hai width cứng, height cứng, text literal và maxLines=1** với nội dung bắt buộc đọc đầy đủ. Khi font/locale đổi, button có thể clip, overlap hoặc bị khóa focus.

### 8.2. Phương án đơn giản: xếp dọc trên màn hình compact

~~~kotlin
@Composable
fun NoteActions(
    onSave: () -> Unit,
    onDelete: () -> Unit
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Button(
            onClick = onSave,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text(
                text = stringResource(R.string.notes_editor_save),
                softWrap = true
            )
        }
        OutlinedButton(
            onClick = onDelete,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp)
        ) {
            Text(
                text = stringResource(R.string.notes_editor_delete_forever),
                softWrap = true
            )
        }
    }
}
~~~

**Snippet minh họa** giả định có resource IDs **notes_editor_save** và **notes_editor_delete_forever**, imports Compose Material3/Foundation/Layout, theme và callbacks phù hợp. **heightIn(min=48.dp)** đặt **chiều cao tối thiểu, không giới hạn tối đa**, khác với **height(48.dp)**; nội dung có thể làm button cao lên. Cần test **Actual Material Button internal content constraints** khi chữ cực lớn, không tự suy bằng screenshot giả.

### 8.3. Nội dung dài phải có chỗ cuộn và tránh IME

~~~kotlin
@Composable
fun NoteEditorScreen(
    title: String,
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
        Text(
            text = title,
            style = MaterialTheme.typography.headlineSmall
        )
        // Ví dụ: Editor fields cần hỗ trợ state và IME riêng.
        Button(
            onClick = onSave,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(stringResource(R.string.notes_editor_save))
        }
    }
}
~~~

**imePadding** giúp nội dung tránh IME khi edge-to-edge được cấu hình đúng; không đảm bảo hoàn hảo với mọi keyboard/insets nên cần thực nghiệm. Không đặt **LazyColumn** bên trong **Column.verticalScroll** theo cách gây infinite constraints; với danh sách dài dùng **LazyColumn** hoặc cấu trúc scroll thích hợp.

### 8.4. Không cắt description của cảnh báo

Nếu người dùng có nhiều dòng error, cho **Text** tự giãn trong vùng cuộn. Với **AlertDialog**, nếu default action row không đủ ở font lớn, cân nhắc một dialog custom **có content scrollable, actions accessible và kích thước an toàn**, hoặc mở một màn hình xác nhận riêng. Đừng chỉ đưa **.height(150.dp)** rồi cắt lỗi, đặc biệt với permission và xóa dữ liệu.

### 8.5. Khi nào dùng Row hoặc FlowRow?

**Row** phù hợp khi hai actions có kích thước đo được và còn khoảng trống; **FlowRow** có thể cho children xuống hàng khi không đủ chỗ. Nhưng FlowRow không tự sửa một button có text **không thể wrap bên trong** hoặc constraints sai. Trên compact screens, **Column** thường dễ kiểm và bảo vệ thứ tự action hơn. Trên tablet, có thể bố trí **Row** nhưng cần test bản dịch dài và font accessibility.

## 9. Compose typography, line breaks và đo layout

### 9.1. Tôn trọng Material typography

~~~kotlin
@Composable
fun NoteCard(title: String, subtitle: String) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            softWrap = true
        )
        Text(
            text = subtitle,
            style = MaterialTheme.typography.bodyMedium,
            softWrap = true
        )
    }
}
~~~

Không áp **maxLines=1** lên mọi title. Nếu product yêu cầu truncated preview cho list, hiển thị title đầy đủ ở **details** và cấp đúng semantics; không dùng truncated preview làm nơi duy nhất người dùng xem được note name.

### 9.2. Long unbroken tokens có thể không wrap như câu bình thường

Test một title chứa **mã tham chiếu 80 ký tự, URL rất dài, emoji, German compound**. Cơ chế line breaking/hyphenation/bidi phụ thuộc API, locale và font; đôi khi một token không có break opportunities làm Text overflow dù softWrap=true. Có thể chọn **break strategy/hyphenation**, cung cấp **word-break opportunities** trong display-only representation hoặc bố trí vùng có scroll riêng; **không biến đổi underlying note title** để chữa layout.

### 9.3. TextMeasurer dùng cho vấn đề đo đặc thù

Compose có **rememberTextMeasurer / TextMeasurer** để đo layout theo constraints, text style, density, font resolver. Dùng khi thật sự cần chọn layout theo width của content, nhưng tránh hardcode một width từ lần đo rồi quên invalidation khi **locale, fontScale, font family, text hoặc viewport** đổi.

### 9.4. Nonlinear font scaling làm công thức width thủ công không đáng tin

Không lấy **Text size 16sp tại 1x ⇒ width 160dp**, rồi nhân fontScale=2 để kết luận width 320dp. Trên Android 14+ các text styles có scale phi tuyến; font shaping và line breaks còn ảnh hưởng. Dùng **đo thực trên cấu hình đích** hoặc phương pháp layout adaptive bảo thủ.

### 9.5. Icon và text không cần luôn cùng một hàng

Nếu nút **Share / Import from Files** có icon, khi font lớn có thể chuyển **icon lên trên text**, giữ label nhiều dòng; hoặc ẩn icon trang trí nếu text đủ nghĩa. Đối với icon button, **contentDescription** vẫn phải là localized full meaning.

## 10. Android Views/ConstraintLayout cho dự án kế thừa

### 10.1. Tránh height cố định của TextView

~~~xml
<!-- Đoạn con trong ConstraintLayout; chỉ minh họa -->
<TextView
    android:id="@+id/noteTitle"
    android:layout_width="0dp"
    android:layout_height="wrap_content"
    android:text="@string/notes_title"
    android:textSize="18sp"
    app:layout_constraintStart_toStartOf="parent"
    app:layout_constraintEnd_toEndOf="parent"
    app:layout_constraintTop_toTopOf="parent" />
~~~

**0dp width trong ConstraintLayout** có nghĩa **match constraints**, để view được ràng buộc bởi start/end; **wrap_content height** cho phép xuống dòng. XML yêu cầu namespace **android/app** đặt ở root layout; đoạn trên không phải file XML tự đứng. Một **LinearLayout** với layout_width="0dp" ngoài ConstraintLayout lại có semantics khác, nên không sao chép máy móc.

### 10.2. Dùng start/end, tránh left/right khi cần RTL

Trong UI hướng đa ngôn ngữ, dùng **layout_marginStart/End**, **constraintStart/End** và **gravity START/END** phù hợp hơn hardcode left/right. Cần thử UI **ar-XB hoặc locale RTL thật** trên thiết bị, không chỉ tin layout direction tự sửa mọi icon và text.

### 10.3. Android AutoSize TextView không là giải pháp mặc định

Auto-sizing text có thể hữu ích cho **giá trị hiển thị phụ hoặc một nhãn rất giới hạn**, nhưng nếu giải pháp chỉ **thu nhỏ text để vừa container**, người dùng chọn cỡ chữ lớn sẽ mất ý định accessibility. Ưu tiên **wrap/reflow/scroll** cho nội dung bắt buộc đọc, chỉ dùng auto-size với giới hạn và thử nghiệm đã được product/accessibility review.

### 10.4. Scroll và keyboard

Một form dùng **ScrollView + ConstraintLayout hoặc LinearLayout** cần đảm bảo keyboard mở không che submit, focus chuyển tới field và action đúng, không đặt content chiều cao cứng khiến scroll không hoạt động. Khi user tăng Display size ngoài Font size, navigation bars/system insets cũng làm viewport hữu dụng thay đổi.

## 11. SwiftUI: Dynamic Type theo text style

### 11.1. Font semantic có thể mở rộng theo cỡ chữ hệ thống

~~~swift
import SwiftUI

struct NoteCard: View {
    let title: String
    let details: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.headline)
                .fixedSize(horizontal: false, vertical: true)

            Text(details)
                .font(.body)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
    }
}
~~~

**.font(.headline)/.body** dùng semantic text styles. **.fixedSize(horizontal: false, vertical: true)** có thể giúp text được dùng **chiều cao phù hợp với nội dung** trong một số layout nén; tuy nhiên không phải mẹo chữa mọi constraints: parent vẫn cần đủ chiều cao/scroll. Đừng dùng **.frame(height: 48)** bao quanh title dài.

### 11.2. Cỡ Accessibility thuộc Dynamic Type, không là hệ số

**DynamicTypeSize** có các mức như xSmall/large/xxxLarge và **accessibility1…accessibility5** (theo SwiftUI SDK). **@Environment** với **dynamicTypeSize** cho biết cỡ hiệu lực. **isAccessibilitySize** giúp chọn layout ở cỡ trợ năng; không được coi chuyển layout một lần là đảm bảo mọi chuỗi vừa.

### 11.3. @ScaledMetric cho thành phần đi kèm text

~~~swift
struct NoteStatusRow: View {
    @ScaledMetric(relativeTo: .body) private var symbolSize: CGFloat = 18

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: "checkmark.circle")
                .font(.system(size: symbolSize))
            Text("Đã lưu trên thiết bị")
                .font(.body)
        }
    }
}
~~~

**@ScaledMetric** dùng cho scalar đi kèm typography, không dùng để giữ content width cứng. **Text literal trong snippet là minh họa bố cục**; bản production cần nguồn **String Catalog**. SF Symbols thường cũng có thể nhận **.font(.body)** để icon scale theo text style.

## 12. SwiftUI: hành động được phép reflow

### 12.1. AnyLayout chuyển ngang sang dọc

~~~swift
import SwiftUI

struct NoteActionArea: View {
    let onSave: () -> Void
    let onDelete: () -> Void

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @Environment(\.horizontalSizeClass) private var widthClass

    private var useVertical: Bool {
        dynamicTypeSize.isAccessibilitySize || widthClass == .compact
    }

    var body: some View {
        let layout = useVertical
            ? AnyLayout(VStackLayout(spacing: 12))
            : AnyLayout(HStackLayout(spacing: 12))

        layout {
            Button(action: onSave) {
                Text(
                    String(
                        localized: "notes.editor.action.save",
                        defaultValue: "Lưu ghi chú",
                        comment: "Saves current note."
                    )
                )
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)

            Button(role: .destructive, action: onDelete) {
                Text(
                    String(
                        localized: "notes.editor.action.delete",
                        defaultValue: "Xóa ghi chú vĩnh viễn",
                        comment: "Permanently deletes current note."
                    )
                )
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity)
            }
            .buttonStyle(.bordered)
        }
    }
}
~~~

**AnyLayout** thay đổi layout trong khi giữ children. Ví dụ này **xếp dọc khi widthClass compact hoặc cỡ accessibility**, là lựa chọn bảo thủ, không phải tối ưu mọi thiết bị. Trên iPad với bản dịch German rất dài nhưng font mặc định, HStack vẫn có thể thiếu chỗ; cần test thực và chuyển dọc khi **available width** không phù hợp. Không giới hạn Dynamic Type xuống cỡ mặc định để tránh sửa layout.

### 12.2. ViewThatFits hỗ trợ, nhưng không thay kiểm tra nội dung

**ViewThatFits(in: .horizontal)** chọn một trong hai bố cục HStack/VStack theo proposed size. Nếu HStack **tự compress/truncate text** nó vẫn có thể bị chọn dù chữ mất nghĩa; nên tránh truncation trong candidates và kiểm **full semantics, clipping, ảnh chụp, thao tác**. Với nút nguy hiểm, xếp dọc ngay trên màn compact thường đơn giản và đáng tin cậy.

### 12.3. ScrollView và safe area

~~~swift
struct NoteEditorPage: View {
    let onSave: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Chỉnh sửa ghi chú")
                    .font(.title2)
                // Các field, validation messages và actions.
                Button("Lưu ghi chú", action: onSave)
                    .frame(maxWidth: .infinity)
            }
            .padding()
        }
    }
}
~~~

Đây là outline layout; literals cần được trích xuất trong bản production. ScrollView giúp nội dung dài cuộn được nhưng không bảo đảm tự động **keyboard avoidance, focus và bottom safe area**. Test khi iPhone hẹp mở keyboard, xoay ngang, Dynamic Type lớn và VoiceOver chọn nút cuối.

## 13. UIKit: intrinsic content size và Auto Layout

### 13.1. UILabel multiline với font theo Dynamic Type

~~~swift
import UIKit

let titleLabel = UILabel()
titleLabel.font = UIFont.preferredFont(forTextStyle: .headline)
titleLabel.adjustsFontForContentSizeCategory = true
titleLabel.numberOfLines = 0
titleLabel.lineBreakMode = .byWordWrapping
titleLabel.text = NSLocalizedString(
    "notes.editor.long_title",
    comment: "Title above the note editor"
)
~~~

Đặt label trong **Auto Layout** có constraints leading/trailing và chiều cao phù hợp nội dung. **numberOfLines=0** cho phép nhiều dòng, nhưng nếu parent áp **heightAnchor=44pt** thì vẫn clip. Khi đặt gần icon/control, xem xét **content hugging/compression resistance priorities** và thứ tự focus.

### 13.2. Custom fonts dùng UIFontMetrics

~~~swift
if let base = UIFont(name: "ExampleReadableFont", size: 17) {
    titleLabel.font = UIFontMetrics(forTextStyle: .body)
        .scaledFont(for: base)
    titleLabel.adjustsFontForContentSizeCategory = true
} else {
    titleLabel.font = UIFont.preferredFont(forTextStyle: .body)
}
~~~

**ExampleReadableFont** là tên font giả định, không có file font được cung cấp. Font thật phải đủ **dấu tiếng Việt, shaping Ả Rập, glyph CJK hoặc font fallback** theo locales hỗ trợ. Không gửi kèm font từ hệ thống hoặc third-party thiếu quyền.

### 13.3. UIButton và UIStackView

**UIStackView** cho phép đổi **axis=.vertical** ở những cỡ chữ/khổ màn cần thiết; control cần tự tăng chiều cao theo title nếu hỗ trợ. Cẩn trọng với **contentInsets, multiline title label, compression priorities** và focus. Một button có touch target 44pt tối thiểu thường không nên bị khóa **height=44pt** khi nhãn ba dòng cần cao hơn.

### 13.4. Font category thay đổi khi view đang mở

Khi dùng **preferredFont + adjustsFontForContentSizeCategory**, UIKit hỗ trợ cập nhật fonts theo setting. Tuy nhiên các giá trị cache tự tính như **heightForRowAt=56** hay fixed text frames vẫn cần được invalidated. Kiểm thay đổi cỡ chữ khi app đang background rồi resume, không chỉ chụp một màn lúc app khởi chạy.

## 14. List, forms, dialog và navigation

### 14.1. List item: để metadata xuống dưới

Một item mặc định dạng **icon — title — time** trên cùng hàng có thể thất bại khi title dài. Chuyển sang **title multiline + timestamp ở hàng tiếp theo**, icon chỉ chiếm phần cần thiết, item height tự theo nội dung. Nếu dùng truncate preview, phải có nơi đọc full title hoặc accessibility text đủ nghĩa.

### 14.2. Form với validation

**Label, input, helper, error** có thể chiếm nhiều dòng ở font lớn. Error nên liên kết field, có semantics và không nằm ngoài viewport khi keyboard mở. **Submit/Save** phải đến được bằng scroll hoặc focus tự động. Đừng hi sinh thông điệp “Không thể lưu vì…” để giữ một hàng nhập gọn.

### 14.3. Dialog nguy hiểm

Khi thông báo xóa dữ liệu quá dài, thay alert box cứng bằng **dialog/sheet/full-screen confirmation có scroll** và hành động rõ. Hành động **Delete permanently** phải đọc đủ ý, không đổi thành “OK”. Test cancellation, back, VoiceOver order và nhấn nhầm khi text expansion.

### 14.4. Tab bar, navigation drawer và rail

System tab bars có constraints riêng, không phải lúc nào label đều mở rộng. Cân nhắc **bản dịch ngắn đã được review, accessibility labels đầy đủ**, hoặc navigation list/rail trong layout thích ứng; không áp **minimumScaleFactor thấp** cho tất cả labels để duy trì năm tab trong một hàng.

### 14.5. Badge và số đếm

Badge **99+** có thể là biểu diễn rút gọn hợp lệ nếu người dùng có cách đọc exact count ở nơi phù hợp. Nhưng khi badge là thông báo **số ghi chú chưa đồng bộ**, accessibility cần giải thích số đó là gì; **counter** phải được format theo locale khi tạo full label.

## 15. RTL, bidi và token dài

### 15.1. Layout direction không giống dịch câu

Arabic/Hebrew yêu cầu leading/trailing edges, logical navigation order và directional icon behavior; không phải mirror toàn bộ ảnh. Logo, QR code, ảnh người dùng và text data/URL thường không được lật như một mũi tên back. Cần review biểu tượng có hướng riêng.

### 15.2. Từ ghép German và chuỗi không có điểm ngắt

Một token như **Wiederherstellungseinstellungen** hoặc URL dài có thể không wrap dù **softWrap** được bật. Line-breaking/hyphenation tùy ngôn ngữ, font và platform. Có thể dùng break strategy phù hợp, overflow policy an toàn hoặc display-only formatting cho mã dài; **không sửa note body thực hoặc mã API gốc** chỉ để vừa UI.

### 15.3. Unicode length không là pixel width

Số code points, UTF-16 code units, grapheme clusters và glyph widths là các khái niệm khác nhau. Tiếng Việt có dấu cần đủ line metrics; emoji và Arabic ligatures có cách render riêng. Không dùng **substring(0,20)** trên bytes để quyết định truncation, cũng không suy một chuỗi 20 ký tự luôn vừa một nút 140pt.

### 15.4. Bidi isolation

Email **test@example.invalid**, UUID, số điện thoại và note title Latin có thể xuất hiện trong câu RTL. Dùng text direction/bidi support thích hợp, giữ nguyên underlying bytes trong DB/API. Không đảo ngược String data để “sửa” thứ tự nhìn.

### 15.5. Font fallback và glyph clipping

Chữ tiếng Việt có dấu, Arabic shaping, CJK và script-specific metrics có thể đẩy glyph lên/vượt bounding box dù source English vừa. Cần test **real fonts/OS/locales**; pseudo RTL không thay thế language QA cho Arabic.

## 16. Android pseudo-locales và iOS pseudolanguages

### 16.1. Android en-XA và ar-XB

Android cung cấp **en-XA** mô phỏng accented text/text expansion và **ar-XB** mô phỏng bidi/RTL. Theo [Android — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales), đây là **công cụ phát hiện lỗi layout/hardcoded text**, không phải bản dịch English/Arabic thật.

| Chế độ | Lỗi dự kiến tìm | Hạn chế |
|---|---|---|
| **en-XA** | Save/Cancel vượt width, title clip, literal không được localize | Không bảo đảm mọi bản dịch German/Japanese sẽ vừa. |
| **ar-XB** | Back chevron, leading/trailing, thứ tự text và list | Không kiểm chính xác ngữ pháp Arabic. |
| **fontScale 2,0** | Row cứng, dialog không cuộn, nút không bấm | Không mô phỏng riêng nội dung chữ dịch dài. |
| **Display size lớn** | Viewport hữu dụng nhỏ, controls chồng | Không cùng một biến với font scale. |

### 16.2. Xcode pseudolanguages

Xcode có **Double-Length, Right-to-Left, Bounded String** và các chế độ thử localization thông qua **Scheme/Application Language**. Double-Length giúp lộ clipping, Right-to-Left tìm lỗi direction, Bounded String giúp phát hiện text không được trích xuất. Tên/cách bật có thể đổi theo phiên bản Xcode; cần đối chiếu toolchain thực.

### 16.3. Pseudo là bước đầu, không phải kết quả phát hành

Một nút đã chịu en-XA không chứng minh German Compound/Arabic grammar/VoiceOver trên bản dịch chính thức đều PASS. Lộ trình hợp lý: **static scan → pseudo tests → real translations → actual device/assistive tests → beta feedback**.

### 16.4. Screenshot tests phải tránh biến động giả

Chụp cùng **device dimensions, OS/font, app build, locale, theme, dynamic size và seed data**. Font rasterization có thể thay theo OS nên pixel diff thô tạo false positives; dùng cả **bounds/semantics/tap assertions và human review**. Snapshot bị thay đồng loạt sau update SDK chưa phải bằng chứng UI còn tốt nếu không kiểm nội dung.

## 17. Accessibility: văn bản nhìn được và điều khiển được

### 17.1. Không chỉ kiểm screenshot

Text bị truncate có thể vẫn được screen reader đọc đủ, nhưng người dùng nhìn thấy không biết hành động gì; ngược lại label nhìn đủ nhưng TalkBack đọc **“button, button”** cũng FAIL. Mọi critical action cần **visual full meaning, accessibility label/traits, focus and hit target**.

### 17.2. TalkBack và VoiceOver

Với nút Save, screen reader phải đọc được ý nghĩa và khi activate phải **lưu đúng note đang soạn**. Với Delete, mô tả destructive phải rõ, confirmation không bị bỏ qua, focus order từ nội dung đến actions hợp lý. Nếu action cuộn ngoài màn, focus phải có thể tới bằng gesture/keyboard/assistive navigation.

### 17.3. Không cố cap cỡ chữ trợ năng

Tránh giới hạn **DynamicTypeSize chỉ tới .large** hoặc nhân ngược fontScale để giữ layout. Nếu một trường có giới hạn kích thước đặc biệt được chứng minh hợp lệ, cần **accessibility/product review và alternative accessible presentation**. Bản chất bài là **điều chỉnh layout theo người dùng**, không điều chỉnh người dùng theo layout.

### 17.4. Tối thiểu vùng chạm

Android thường hướng đến vùng chạm **48×48dp**, Apple thường nêu mốc **44×44pt**. Nhưng khi nhãn tăng thành ba dòng, button có thể **cao hơn** và cần khoảng cách giữa hai actions. Test bằng tap/hit test và real device, không chỉ so rectangle với một mốc lý thuyết.

### 17.5. Lỗi mất focus là blocker nếu ngăn task chính

Nếu trên iPhone compact ở Accessibility5, người dùng VoiceOver không di chuyển tới Save hoặc UI tự nhảy focus về title mỗi khi state update, đây là **task blocker**, dù nhãn Save không bị cắt. Cần kiểm focus stability sau locale/font change, validation và background resume.

## 18. Fixture FieldNotes: phạm vi bài đo và giả định

Các mục **18–28** dùng **một fixture duy nhất** để người học tính layout budget, đọc phản hồi và quyết định release. Tất cả kích thước text, kết quả QA và người tham gia là **giả định tổng hợp**, không lấy từ benchmark Android/iOS thật. Không cộng dữ liệu của tình huống này vào các bài thực hành độc lập ở mục sau nếu đề không yêu cầu.

### 18.1. Bốn nhóm thiết bị giả định

| Mã | Thiết bị/viewport giả định | Cấu hình test chính | Mục tiêu |
|---|---|---|---|
| **A-360** | Android, 360dp usable width | 1,0 /1,3 /1,6 /2,0 fontScale; vi/en/de/ar | Android compact, button overlap. |
| **A-320** | Android, 320dp usable width | en-XA/de, font 1,0/2,0 | Thiết bị hẹp, text expansion + scale. |
| **A-600** | Android, 600dp usable width | de/ar, font 1,6/2,0 | Layout nhiều chỗ nhưng phải giữ RTL. |
| **I-320** | iPhone content width 320pt | vi/en/de/ar, default và Accessibility3/5 | SwiftUI/ UIKit adaptive actions. |
| **I-768** | iPad content width 768pt | de/ar Accessibility3 | Tablet, không tự mặc định row luôn fit. |

**“Usable width”** chỉ định vùng đang xét **trước các outer padding của layout minh họa** nhưng đã bỏ các insets hệ thống nếu có. Các số không phải thông số của mẫu điện thoại cụ thể, cũng không phải giới hạn OS. Device OS/build/font assets cần ghi khi triển khai thật; ở đây chỉ thực hành phép tính có kiểm soát.

### 18.2. Các locale và pseudo modes

| Mã | Locale/mode | Vai trò |
|---|---|---|
| **vi-VN** | Vietnamese | Nguồn/nội dung app mặc định giả định. |
| **en-US** | English | Bản dịch English thật trong fixture. |
| **de-DE** | German | Chuỗi hành động dài, kiểm từ ghép. |
| **ar-EG** | Arabic | Ngôn ngữ RTL, cần kiểm nghĩa và bidi. |
| **en-XA** | Android pseudo locale | Text expansion/accents. |
| **ar-XB** | Android pseudo locale | Mô phỏng RTL, không là bản dịch Arabic thật. |
| **Xcode Double-Length / RTL** | iOS pseudo modes | Layout và extraction diagnosis. |

### 18.3. Tám nhóm tác vụ cần giữ nguyên chức năng

**F01** Editor Save/Cancel; **F02** Delete confirmation; **F03** nhập ảnh qua Share; **F04** hàng chờ offline sync; **F05** chuyển USER-A→USER-B; **F06** Language settings; **F07** Note list empty/long title; **F08** Notification và error banner. Text có thể giãn nhưng không được **đổi owner, mất draft, ghi hai operation sau retry, xóa note ngoài ý muốn**.

### 18.4. Các nhãn cụ thể trong fixture

| Key minh họa | vi-VN | en-US | de-DE | ar-EG |
|---|---|---|---|---|
| **notes.editor.action.save** | Lưu ghi chú | Save note | Notiz speichern | حفظ الملاحظة |
| **notes.delete.confirm.action** | Xóa ghi chú vĩnh viễn | Delete note permanently | Notiz endgültig löschen | حذف الملاحظة نهائيًا |
| **notes.sync.state.pending** | Đang chờ đồng bộ | Waiting to sync | Wartet auf Synchronisierung | في انتظار المزامنة |
| **notes.list.empty.title** | Chưa có ghi chú | No notes yet | Noch keine Notizen | لا توجد ملاحظات بعد |

Các bản dịch được dùng **để kiểm layout**, chưa có linguistic approval và không khẳng định copy production phải viết y hệt. Một bản dịch ngắn hơn có thể được translator đề xuất nếu **đúng nghĩa**, nhưng **không được cắt nghĩa xóa vĩnh viễn** chỉ để tránh sửa layout.

## 19. Bài toán đo width Android A-360

### 19.1. Định nghĩa hàng hai nút

Giả định có **viewport width 360dp**, outer padding **16dp bên trái và 16dp bên phải**, khoảng cách giữa hai button **8dp**, hai buttons chia đều chiều ngang. **Kết quả hoàn toàn từ số liệu giả định**, không là phép đo Compose thực.

\[
W_{\text{content}} = 360 - 16 - 16 = 328\ \mathrm{dp}
\]

\[
W_{\text{button}} = \frac{328-8}{2}=160\ \mathrm{dp}
\]

Mỗi button có **inner horizontal padding 12dp mỗi bên**. Không gian tối đa cho **single-line text** trong một button:

\[
W_{\text{label}} = 160-12-12=136\ \mathrm{dp}.
\]

### 19.2. Độ rộng label được cung cấp, không tính từ ký tự

| Nhãn | Cấu hình | Text width giả định do layout engine đo |
|---|---|---:|
| **Delete / Notiz endgültig löschen** | de-DE, Android 1,0 | **188dp** |
| **Delete / Notiz endgültig löschen** | de-DE, Android 2,0 | **252dp** |
| **Save / Notiz speichern** | de-DE, Android 1,0 | **116dp** |
| **Save / Notiz speichern** | de-DE, Android 2,0 | **178dp** |

Đây là **fixture measurement values**, không suy từ fontScale theo phép nhân. Chúng giúp giải thích **vì sao UI có thể fail ngay cả khi mới ở 1,0**.

### 19.3. Xác định lỗi của row cứng

- **Delete de 1,0:** cần **188dp**, có **136dp** → thiếu **52dp** nếu bắt một dòng.
- **Delete de 2,0:** cần **252dp**, có **136dp** → thiếu **116dp**.
- **Save de 1,0:** cần **116dp**, có **136dp** → còn **20dp**.
- **Save de 2,0:** cần **178dp**, có **136dp** → thiếu **42dp**.

Một Row có thể **wrap text thành nhiều dòng** nếu chiều cao và button implementation cho phép; nhưng nếu đang khóa **maxLines=1/height=48**, đó là layout FAIL. Không tuyên bố UI bắt buộc fail chỉ vì measured one-line width vượt 136 nếu component **đã wrap đúng**, có đủ height và vẫn đọc/tap được.

### 19.4. Chuyển sang hai nút xếp dọc

Mỗi nút được phép chiếm **328dp total width**. Trừ inner padding **24dp**, text có **304dp**. Cả Delete **252dp** và Save **178dp** ở fontScale2,0 đều **nằm trong 304dp một dòng** theo fixture. Tuy nhiên với locale khác hoặc font >2,0, text vẫn có thể cần wrap; **heightIn(min)** và scroll là phòng ngừa tiếp theo.

### 19.5. Chiều cao cũng có thể gây lỗi

Giả sử ở Android 2,0, trong một layout khác text cần **hai dòng tổng 58dp**, top/bottom content padding **12dp mỗi bên** → chiều cao mong muốn **58+24=82dp**. Container khóa **height=48dp** thiếu **34dp**. Dùng chiều cao tự nhiên + minimum touch height, không chốt **82dp** cho mọi phiên bản.

## 20. Bài toán iPhone I-320 ở Dynamic Type lớn

### 20.1. Chiều ngang theo point

Fixture có content width **320pt**, outer paddings **16pt mỗi bên** ⇒ vùng action **288pt**. HStack có gap **8pt**, hai nút chia đều ⇒ **(288−8)/2=140pt/button**. Inner horizontal padding **12pt mỗi bên** ⇒ vùng single-line text **116pt/button**.

### 20.2. Giả định width của nhãn German

| Cấu hình | „Notiz endgültig löschen“ measured width |
|---|---:|
| I-320, default | **166pt** |
| I-320, Accessibility3 | **226pt** |
| I-320, Accessibility5 | **280pt** |

**Ở HStack single-line**, default thiếu **166−116=50pt**; AX3 thiếu **226−116=110pt**; AX5 thiếu **280−116=164pt**. Đây là lỗi **điều kiện một dòng**; nếu hàng đã wrap và tăng height đúng, phải kiểm actual outcome.

### 20.3. VStack cải thiện nhưng không bảo đảm một dòng mãi

Khi xếp dọc, button có thể rộng **288pt**, text usable **288−24=264pt**. Ở AX3, **226pt ≤264pt**, có thể một dòng. Ở AX5, **280pt >264pt**, cần **wrap thành nhiều dòng** để giữ nghĩa. Bản thân VStack chỉ giải quyết tranh chấp **chiều ngang giữa hai actions**; vẫn cần **multiline height/scroll/focus**.

### 20.4. Chiều cao iOS

Giả định text hai dòng ở AX5 cao **66pt**, với top/bottom padding **10pt mỗi bên** cần **86pt**. Button bị khóa **height=44pt** thiếu **42pt**, có thể clip hoặc làm hit area mâu thuẫn. Button có minimum target **44pt**, nhưng không giới hạn max height ở 44pt khi nội dung cần lớn.

## 21. Ưu tiên đúng: hành động nguy hiểm, nội dung user, metadata

### 21.1. “Mọi text phải luôn đầy đủ” có ngoại lệ có kiểm soát

**Note titles trong list** có thể được rút gọn nếu người dùng **mở details để đọc toàn bộ** và accessibility label có full title. **File path/URL** có thể có horizontal scroll trong một field riêng vì bản chất một chuỗi không thể ngắt an toàn. Nhưng **Delete permanently, error instructions, validation và legal/consent text** thường không thể cắt mà không làm mất nghĩa.

### 21.2. Khi cần bố cục lại, không thay đổi ý nghĩa nút

Đổi row sang column không có nghĩa đổi **Save** thành **Cancel**, cũng không làm **Delete** thành hành động mặc định của Enter. Giữ **button role, order, labels, click targets và confirmation**; nếu thứ tự layout đổi với RTL, phải kiểm thứ tự focus/logical navigation.

### 21.3. Lựa chọn layout cho long note title

Với title không có break points, có thể hiện **preview giới hạn dòng** và **chi tiết không giới hạn/scroll riêng**. Nhưng **underlying note title** phải giữ nguyên khi chuyển locale/font; không ghi title đã thêm zero-width spaces vào DB một cách vô kiểm soát để chữa rendering.

## 22. User study giả định: before/after layout

Fixture nghiên cứu trải nghiệm có **16 người được mời, 12 người hoàn thành đủ cả hai bố cục**; **4 người bỏ giữa chừng**. Trong 12 người hoàn thành, **6 người thử row cố định H trước rồi adaptive A**, **6 người thử A trước rồi H**, cùng tập tác vụ và dữ liệu giả lập, có reset giữa các lượt.

| Metric synthetic | Fixed-row H | Adaptive A |
|---|---:|---:|
| Hoàn thành tác vụ **Save note** ở long text/large font | **7/12** | **11/12** |
| Completion rate trong 12 người hoàn thành | **58,33%** | **91,67%** |
| Median task duration (thăm dò) | **42 giây** | **31 giây** |
| Lỗi nhấn nhầm Delete | **2 lượt** | **0 lượt** |

**Chênh completion =11/12−7/12=4/12=33,33 điểm phần trăm**. Số liệu là **synthetic pilot**, không chứng minh mọi thiết bị/người dùng sẽ cải thiện 33,33pp. Attrition **4/16=25%** tính trên số mời, không được ẩn để trình bày “12/12 đã tham gia đầy đủ” như tỷ lệ tuyển thành công.

### 22.1. Phản hồi định tính giả lập

- **FB-A:** “Nút xóa bị cắt nên tôi không biết có xóa vĩnh viễn không.” → kiểm full text destructive.
- **FB-B:** “Ở cỡ chữ lớn, nút Lưu nằm ngoài màn hình.” → scroll reachability/focus.
- **FB-C:** “Bản nút xếp dọc dễ bấm hơn nhưng phải cuộn một chút.” → trade-off không gian theo chiều dọc vs task safety.
- **FB-D:** “Bản tiếng Đức có từ không thể ngắt.” → language-specific line breaking.

Đây là **quotes do bài học tạo**, không trích người thật; khi thu phản hồi thật, phải có consent/ẩn danh và không đăng screenshot chứa note riêng tư.

### 22.2. Không dùng user preference thay kiểm thử

Ngay cả khi 11/12 hoàn thành trên adaptive A, các **RTL/VoiceOver/large text cases** chưa chạy vẫn có thể là release blocker. Trải nghiệm thăm dò giúp ưu tiên sửa nhưng **không biến một bộ đo nhỏ thành QA certificate**.

## 23. Thiết kế test matrix trước khi chạy

### 23.1. Các trục phải được ghép theo rủi ro

| Trục | Giá trị fixture | Vì sao |
|---|---|---|
| **Nền tảng** | Android/iOS | Typography, layout engines, lifecycle khác. |
| **Viewport** | A-320/A-360/A-600, I-320/I-768 | Không gian hữu dụng thực khác. |
| **Ngôn ngữ** | vi/en/de/ar | Độ dài, script, hướng đọc. |
| **Pseudo** | en-XA/ar-XB, Xcode Double-Length/RTL | Kiểm thiếu text và reflow sớm. |
| **Text size** | Android 1,0/1,3/1,6/2,0; iOS default/AX3/AX5 | Normal & accessibility cases. |
| **Display state** | Portrait/landscape, keyboard open, app resume | Insets và available height thay đổi. |
| **Assistive technology** | TalkBack, VoiceOver | Full labels, focus và khả năng bấm. |
| **Content** | Normal, German long, unbroken token, Arabic mixed Latin, user note title | Rendered text khác label constant. |

**Không nhất thiết chạy tích Descartes mọi giá trị**, vì sẽ thành hàng nghìn tổ hợp. Ưu tiên **boundary/risk pairs** và các tác vụ P0, có traceability từ yêu cầu đến tổ hợp đã chạy. Khi một lỗi xảy ra ở A-360 de 2,0, thêm regression cases gần biên cho Android/iOS phù hợp.

### 23.2. Oracle cần bao gồm hành vi

Một screenshot không clipping chưa đủ. Với một Save button, kiểm: **nhãn đọc đủ ý, bấm được, semantic label đúng, không đè control khác, action lưu đúng note, không mất draft sau config change**. Dùng actual human/manual assessment ở các điểm automation không chứng minh được ý nghĩa ngôn ngữ.

### 23.3. Phân biệt PASS/FAIL/BLOCKED/NOT_RUN

**PASS** nghĩa đã thực thi và đúng oracle trên một **artifact/device/locale cụ thể**. **FAIL** nghĩa đã thực thi và kết quả sai. **BLOCKED** nghĩa có kế hoạch nhưng không thực thi vì thiếu test environment/prerequisite. **NOT_RUN** nghĩa chưa được chạy theo kế hoạch. Không gắn PASS từ “đã viết code”.

## 24. Định nghĩa release gate cho text expansion

### 24.1. Các hard requirements trước weighted UX score

| Gate | Điều kiện | Cách xác minh |
|---|---|---|
| **G01 — Critical meaning** | Save/Delete/Cancel và lỗi chặn thao tác không clip/ellipsis gây hiểu sai | Actual screenshot + task action review. |
| **G02 — Scale support** | Text tương ứng cỡ chữ đã chọn, không cố cap về default | Android/iOS settings + layout bounds. |
| **G03 — Reachability** | Primary actions/fields truy cập được khi keyboard/scroll/focus | Manual automation + AT checks. |
| **G04 — No collisions** | Không overlap buttons hoặc che content quan trọng ở target matrix | Bounds, screenshots và tap tests. |
| **G05 — RTL** | Directional navigation và mixed-script đúng; không mutate user data | Arabic/pseudo modes + state diff. |
| **G06 — Accessibility** | TalkBack/VoiceOver core tasks, labels/focus/full meaning PASS | Real assistive tests. |
| **G07 — State integrity** | Thay locale/text scale/rotation không làm mất draft hoặc rò owner | Offline/process death/account switch tests. |
| **G08 — Coverage** | Planned smoke **≥95% executed và ≥95% PASS among executed** | Tính từ outcome table đúng mẫu số. |
| **G09 — Evidence** | Có artifact/version/OS/device/locale/font size và reviewer | Reproducible manifest/approval. |

Đây là **policy giả định của FieldNotes**, không phải tiêu chuẩn bắt buộc do Apple/Google đặt cho mọi ứng dụng. **G01/G03/G06/G07** có thể tự chặn release dù weighted score cao. Ngưỡng 95% phải được quyết định **trước khi xem test results**, không thay denominator để đạt KPI.

### 24.2. Chấp nhận trade-off chiều cao

Layout dọc có thể làm form dài và cần cuộn nhiều hơn, nhưng nếu **tất cả nội dung và nút điều khiển reachable**, đó thường tốt hơn một màn chỉ đủ chiều ngang nhờ chữ bị cắt. Khi nội dung vượt chiều cao, thiết kế đúng **scroll/keyboard/focus/safe-area** chứ không ép về fixed-height.

### 24.3. Waiver phải có giới hạn

Một screenshot test trên một tablet hiếm bị BLOCKED có thể xin waiver theo policy với **owner, severity, affected cohort, expiry và compensating evidence**, nhưng **không được gọi PASS**. Không dùng waiver để bỏ qua **nút Delete gây hiểu nhầm, Save unreachable hoặc mất draft**.

## 25. Bộ smoke kiểm thử giả định T01–T48

Tất cả outcomes ở đây là **HYPOTHETICAL_RESULT** để luyện tính release gate, **không phải test đã chạy trên thiết bị**. Kịch bản cố ý chứa **5 FAIL, 4 BLOCKED, 3 NOT_RUN**; chúng phản ánh **release candidate RC-01 layout ngang cứng** trong fixture, không phải lỗi cố hữu của Android/iOS.

| Case | Cấu hình và hành vi được kiểm | RC-01 outcome |
|---|---|---|
| **T01** | A-360 vi-VN default Save/Cancel | **PASS** |
| **T02** | A-360 en-US default Save/Cancel | **PASS** |
| **T03** | A-360 de-DE default Delete label | **FAIL**: label clipped |
| **T04** | A-360 ar-EG default actions | **PASS** |
| **T05** | A-360 en-XA default text expansion | **PASS** |
| **T06** | A-360 ar-XB default RTL navigation | **PASS** |
| **T07** | A-360 vi fontScale1,3 Save reachable | **PASS** |
| **T08** | A-360 de fontScale1,6 buttons | **FAIL**: overlap |
| **T09** | A-360 de fontScale2,0 Delete button | **FAIL**: fixed height clips |
| **T10** | A-360 vi fontScale2,0 editor scrolling | **PASS** |
| **T11** | A-360 ar fontScale2,0 real device | **BLOCKED**: thiếu thiết bị |
| **T12** | A-360 en fontScale2,0 note title | **PASS** |
| **T13** | A-320 en-XA default validation | **PASS** |
| **T14** | A-320 de fontScale2,0 action buttons | **BLOCKED**: thiếu lab slot |
| **T15** | A-600 de fontScale2,0 reflow | **PASS** |
| **T16** | A-600 ar fontScale1,6 RTL focus | **PASS** |
| **T17** | I-320 vi default note editor | **PASS** |
| **T18** | I-320 de default Delete action | **FAIL**: label clipped |
| **T19** | I-320 de Accessibility3 action group | **FAIL**: overlapped actions |
| **T20** | I-320 en Accessibility3 Save reachable | **PASS** |
| **T21** | I-320 vi Accessibility3 note title | **PASS** |
| **T22** | I-320 ar default direction | **PASS** |
| **T23** | I-320 ar Accessibility3 VoiceOver | **BLOCKED**: thiếu session |
| **T24** | I-768 de Accessibility3 editor | **PASS** |
| **T25** | I-768 ar Accessibility3 navigation | **PASS** |
| **T26** | Dirty editor draft survives font change | **PASS** |
| **T27** | Rotation preserves note and selection | **PASS** |
| **T28** | Locale change after zoom preserves state | **PASS** |
| **T29** | Unbroken 80-char title preserved | **PASS** |
| **T30** | Core form needs no horizontal pan | **PASS** |
| **T31** | Alternate stacked Save/Cancel layout | **PASS** |
| **T32** | Separate destructive confirmation de AX3 | **PASS** |
| **T33** | Keyboard does not hide Submit on supported screen | **PASS** |
| **T34** | TalkBack announces Save action | **PASS** |
| **T35** | TalkBack announces Delete with confirmation | **PASS** |
| **T36** | VoiceOver announces Save action | **PASS** |
| **T37** | VoiceOver announces Delete with confirmation | **PASS** |
| **T38** | TalkBack long hint fontScale2,0 on target device | **BLOCKED**: thiết bị không sẵn |
| **T39** | VoiceOver long validation hint AX3 | **PASS** |
| **T40** | Android mixed-script RTL formatting | **PASS** |
| **T41** | iOS mixed-script RTL formatting | **PASS** |
| **T42** | Pseudo-locale screenshot regression | **PASS** |
| **T43** | Arabic sentence with Latin email unchanged | **PASS** |
| **T44** | Minimum touch targets on target controls | **PASS** |
| **T45** | App update preserves font preference/draft | **PASS** |
| **T46** | I-320 de Accessibility5 on device | **NOT_RUN** |
| **T47** | In-app banner very long translated error | **NOT_RUN** |
| **T48** | German long push preview on lock screen | **NOT_RUN** |

### 25.1. Đếm độc lập từ bảng

**T03/T08/T09/T18/T19 = 5 FAIL**. **T11/T14/T23/T38 = 4 BLOCKED**. **T46/T47/T48 = 3 NOT_RUN**. Những ca còn lại là **36 PASS**. Tổng **36+5+4+3=48 planned**, không có test trùng hoặc nằm ngoài denominator.

### 25.2. Các PASS có thể ở màn khác

**T31** (stacked action layout) PASS không có nghĩa những màn RC-01 dùng row cứng ở T03/T08/T09/T18/T19 đều đã sửa. **T32** (separate confirmation) PASS không xoá lỗi label Delete của action group. Khi thực thi thật, phải gắn **screen/component/build ID**, không lấy một PASS của component thay toàn bộ app.

### 25.3. Kết quả PASS trong fixture không xác nhận test thực

Mỗi hàng cần **actual run logs** khi chạy trên device: locale, system text scaling, layout bounds, screenshot, task action, user data assertions. Tại STEP 4, mọi kết quả chỉ là **giả định minh họa**, không có CI, app binary hoặc tester session đã chạy.

## 26. Phép tính và kết luận RC-01

\[
\mathrm{Executed}=\mathrm{PASS}+\mathrm{FAIL}=36+5=41.
\]

\[
\mathrm{ExecutionCoverage}=\frac{41}{48}\times100\%\approx85{,}42\%.
\]

\[
\mathrm{PassAmongExecuted}=\frac{36}{41}\times100\%\approx87{,}80\%.
\]

\[
\mathrm{PassAmongPlanned}=\frac{36}{48}\times100\%=75{,}00\%.
\]

| Chỉ số | Công thức | Kết quả |
|---|---|---:|
| Planned | T01–T48 | **48** |
| PASS | Tất cả PASS | **36** |
| FAIL | T03/T08/T09/T18/T19 | **5** |
| BLOCKED | T11/T14/T23/T38 | **4** |
| NOT_RUN | T46/T47/T48 | **3** |
| Executed | PASS+FAIL | **41** |
| Coverage | 41/48 | **85,42%** |
| Pass among executed | 36/41 | **87,80%** |
| Pass among planned | 36/48 | **75,00%** |
| **Sai khi tính BLOCKED executed** | 45/48 | **93,75%** |

**RC-01 = NO-GO** vì **critical destructive text clipped (T03/T18)**, buttons overlap/cắt ở font lớn **T08/T09/T19**, G08 coverage **85,42%<95%**, pass rate **87,80%<95%**, các kiểm RTL/AT/chữ cực lớn **BLOCKED/NOT_RUN**. Kể cả nếu team đạt 95% tổng điểm UX, **G01/G03/G06** vẫn phải được sửa/verify.

### 26.1. Vì sao không đưa BLOCKED vào executed?

Không có actual result để xác định PASS hay FAIL. Nếu cố tính **(36+5+4)/48=93,75%** là execution coverage sẽ báo sai rằng bốn ca đã chạy. Không thể chuyển test BLOCKED thành **NOT_APPLICABLE** khi locale/device nằm trong release scope mà chưa có change approval.

### 26.2. Nhánh RC-02 độc lập

Giả định nhóm sửa các row action, đạt **48/48 executed, 48/48 PASS** trên đúng artifact/OS/locale/device, tất cả G01–G09 được verify và có owner approvals. Khi đó **execution=100%, pass=100%**, có thể **đề xuất GO** cho release owner. **Không được sửa lịch sử T03/T08/T09/T18/T19 của RC-01 thành PASS**; ghi **RC02 riêng**.

## 27. Evidence manifest và kiểm tra tính lặp lại

Một layout PASS chỉ có ý nghĩa khi biết **build nào, locale nào, cỡ chữ nào, màn hình nào và tác vụ nào**. Screenshot không chứa UI bounds/semantics có thể bỏ sót text bị cắt một vài pixel, focus trap hoặc việc bấm nhầm. Mẫu manifest dưới đây là **schema giả định**, không có logs/biên bản Xcode/Android thật.

~~~yaml
isSynthetic: true
project: FieldNotes
module: MOBILE_APPLICATION_DEVELOPMENT
evaluation: TEXT_EXPANSION_RC01
date: "2026-12-15"
candidateBuild:
  androidCommit: TO_BE_CAPTURED
  androidVariant: RELEASE_TEST
  androidApkSha256: TO_BE_COMPUTED
  iosCommit: TO_BE_CAPTURED
  iosArchiveSha256: TO_BE_COMPUTED
  xcodeVersion: TO_BE_CAPTURED
testPolicy:
  requiredLocales: [vi-VN, en-US, de-DE, ar-EG]
  androidPseudo: [en-XA, ar-XB]
  androidFontScales: [1.0, 1.3, 1.6, 2.0]
  iosDynamicType: [default, accessibility3, accessibility5]
  fixtures: [A-320, A-360, A-600, I-320, I-768]
  criticalActions: [save, delete, cancel, offline-draft]
  thresholdExecutionPercent: 95
  thresholdPassAmongExecutedPercent: 95
results:
  planned: 48
  passed: 36
  failed: 5
  blocked: 4
  notRun: 3
  executed: 41
  releaseDecision: NO_GO
  actualDeviceExecution: NOT_RUN_IN_THIS_LESSON
evidence:
  screenshots: SYNTHETIC_DESCRIPTION_ONLY
  layoutBounds: NOT_AVAILABLE
  accessibilityTree: NOT_AVAILABLE
  interactionTraces: NOT_AVAILABLE
  rawTextMeasurements: SYNTHETIC_VALUES
review:
  productOwner: NOT_ASSIGNED
  accessibilityReviewer: NOT_ASSIGNED
  translationReviewer: NOT_ASSIGNED
~~~

### 27.1. Không bịa screenshot/hash/CI status

**TO_BE_CAPTURED**, **NOT_AVAILABLE** và **NOT_RUN_IN_THIS_LESSON** phải giữ nguyên cho đến khi dự án thật tạo ra kết quả; không ghi chuỗi hash giả rồi nói đã verify. Hai bản build Android/iOS có **artifact identity** riêng, không dùng một source commit để tự suy các phân phối nhị phân giống hệt nhau.

### 27.2. Một ảnh không đủ cho tương tác

Một snapshot có thể nhìn thấy Save nhưng không biết control có **pointer hit target**, VoiceOver có tới được hay keyboard có che nó khi nhấn. Bổ sung **semantics tree, test action result, focus traversal và task state assertion**. Với Delete, lưu evidence từ **confirmation before/after** trên synthetic note, không dùng user data thật.

### 27.3. Kết quả phải gắn đúng language resources

Trong release i18n, Android **res/values-de** và iOS **String Catalog** có thể khác nguồn hoặc trạng thái dịch. Khi test, lưu **effective locale**, resource bundle/version, fontScale hoặc DynamicTypeSize category, OS và screen class. Không ghi “German PASS” nếu chỉ test en-XA pseudo.

### 27.4. Dữ liệu cá nhân trong ảnh

Nếu screenshot có email/user note thật, phải **redact phiên bản chia sẻ**, hạn chế quyền với bản gốc và tuân retention policy. Không lưu **session tokens, private note bodies, account identifiers thật** vào public bug tracker chỉ vì ảnh text expansion cần minh họa.

## 28. Công cụ kiểm thử và giới hạn của chúng

### 28.1. Android: UI tests + accessibility + screenshot

**Compose UI Testing** có thể xác minh một node xuất hiện/nhận click, text semantics và state sau thao tác. **Espresso** hỗ trợ Views. **Accessibility Scanner/TalkBack** giúp phát hiện issues ngoài screenshot. Các test này không bảo đảm bản dịch có nghĩa đúng; chuyên gia ngôn ngữ và reviewer sản phẩm vẫn cần đọc nội dung quan trọng.

~~~kotlin
// Sketch cho Compose UI Test; cần app/test rules và imports thật.
composeTestRule.onNodeWithTag("save_note")
    .assertExists()
    .assertIsDisplayed()
    .performClick()

composeTestRule.onNodeWithTag("saved_status")
    .assertExists()
~~~

**assertIsDisplayed** không tự chứng minh nhãn đã hiện **đủ toàn bộ glyph** hoặc text không bị truncation; còn cần screenshot/bounds/text layout/behavior checks. **Tag save_note/saved_status** là giả định của fixture, phải được đặt trên node phù hợp khi triển khai.

### 28.2. XCTest/XCUITest và SwiftUI previews

XCUITest có thể tìm **buttons theo accessibility identifier**, tap và assert result; SwiftUI Previews có thể ép **dynamicTypeSize** để quan sát trước. Test trên thiết bị/simulator với **Application Language, Dynamic Type categories** phù hợp. Mục tiêu không phải chỉ đo Text chứa substring, mà xác minh **Save thực hiện đúng hành vi và Delete không nhầm action**.

~~~swift
// XCUITest outline: identifiers phải được gán trong app.
func testSaveAtLargeDynamicType() {
    let app = XCUIApplication()
    app.launch()
    let save = app.buttons["save_note"]
    XCTAssertTrue(save.waitForExistence(timeout: 5))
    XCTAssertTrue(save.isHittable)
    save.tap()
    XCTAssertTrue(app.staticTexts["saved_status"].exists)
}
~~~

**isHittable** không đảm bảo mọi người dùng VoiceOver đọc được text đủ nghĩa. Chạy **VoiceOver thực** và review localization. XCTest setup cần scheme/app/test target + OS language text-size configuration bên ngoài snippet; không giả code đã chạy.

### 28.3. Screenshot snapshots

Ghi **viewport/OS/build/locale/font scale/theme/contrast/keyboard** trong baseline. Pixel-perfect diff có thể phát hiện thay đổi, nhưng font rasterization khác giữa OS khiến false positives; dùng **semantic/bounds and manual review**. Không tự approve baseline mới chỉ vì test thất bại ở 100 ảnh sau một commit.

### 28.4. Layout Inspector và Instruments

Android Layout Inspector/Compose inspection giúp xem constraints/semantics, Xcode View Debugger giúp hiểu hierarchy/Auto Layout conflicts. **Instruments** có thể dùng nếu font/layout update dẫn tới jank, nhưng performance là **một trục riêng**; không đổi quyền đọc text thành animation mượt bằng cách cap font.

### 28.5. Kết nối dữ liệu và lifecycle

Đổi font/app language có thể làm Android Activity recreate hoặc iOS scene resume. Test cần **note ID, owner ID, unsynced draft content, cursor/selection khi phù hợp**, không chỉ visual assertion. Số lượng crash/CPU chưa đo không được đưa vào báo cáo để biện hộ quyết định UI.

## 29. Ma trận 60 ca nghiệm thu thiết kế E01–E60

**E01–E60 là acceptance/test designs**, chưa được chạy và **khác hoàn toàn** bộ kết quả smoke T01–T48 ở mục 25. Một negative test có thể PASS khi hệ thống **từ chối một layout/mẫu số không hợp lệ**; điều đó không tự làm app đạt release gate. Mỗi ca thật cần **platform/build/locale/OS/text scale/viewport/expected/actual/evidence** và phân biệt method check với product check.

| ID | Điều kiện hoặc thao tác | Oracle/expected |
|---|---|---|
| **E01** | App có nút Save hardcoded English | Trích resource ID; test vi/de thực, không hiển thị literal sai. |
| **E02** | Text German dài hơn English | Cho wrap/reflow, không cắt nghĩa hành động. |
| **E03** | Chuỗi 40 ký tự Arabic và emoji | UI đo theo glyph/layout engine, không suy width từ char count. |
| **E04** | Title có dấu tiếng Việt | Không cắt ascent/descender/diacritics. |
| **E05** | Một title user dài không có khoảng trắng | Nội dung gốc giữ nguyên; preview/details có giải pháp hiển thị. |
| **E06** | Metadata ít quan trọng cạnh title dài | Metadata chuyển hàng hoặc giảm ưu tiên, title quan trọng đọc được. |
| **E07** | Save và Delete phải hiển thị đủ nghĩa | Không dùng Ellipsis unsafe. |
| **E08** | Delete permanently đổi thành “OK” vì không đủ width | Reject sai ngữ nghĩa; điều chỉnh layout/dịch tương đương. |
| **E09** | A-360 width360, outer padding16 mỗi bên | Content width **328dp**. |
| **E10** | A-360 two buttons, gap8 | Button width **160dp** mỗi nút. |
| **E11** | A-360 inner pad12 mỗi bên | Single-line text width **136dp**. |
| **E12** | German Delete width188dp ở 1,0 | Thiếu **52dp** nếu button 136dp một dòng. |
| **E13** | German Delete width252dp ở 2,0 | Thiếu **116dp** nếu button 136dp một dòng. |
| **E14** | German Save width116dp ở 1,0 | Còn **20dp** trong button 136dp. |
| **E15** | German Save width178dp ở 2,0 | Thiếu **42dp** trong button 136dp. |
| **E16** | A-360 hai nút thành Column | Text budget **304dp/button** sau padding. |
| **E17** | German Delete 252dp trong Column304dp | Width đạt, nhưng vẫn kiểm height/focus. |
| **E18** | Nội dung hai dòng height58dp + 24dp padding | Desired height **82dp**. |
| **E19** | Button height cứng48dp thay vì82dp | Thiếu **34dp**, cần flexible height. |
| **E20** | Compose Button chỉ có min height48dp | Có thể cao thêm theo text; vẫn test actual Material layout. |
| **E21** | Android dùng dp cho textSize thay sp | Reject policy không tôn trọng font preference. |
| **E22** | Android14+ fontScale2,0 giả width×2 tuyến tính | Không giả tuyến tính; đo bằng text layout. |
| **E23** | Compose Column.height(48.dp) chứa text nhiều dòng | Phát hiện clipping/scroll constraint. |
| **E24** | Compose Editor dùng verticalScroll và imePadding | Save reachability với IME, không nested infinite constraints. |
| **E25** | Compose list dài dùng LazyColumn | Không bọc LazyColumn trong unbounded verticalScroll sai cách. |
| **E26** | Compose Text title có softWrap nhưng unbroken URL | Kiểm line-break policy, không mutate data gốc. |
| **E27** | Android XML TextView fixed height | Chuyển wrap_content height và Auto Layout tương đương. |
| **E28** | ConstraintLayout text width0dp start/end constrained | Width theo available constraints, height wrap. |
| **E29** | XML dùng marginLeft/marginRight trong RTL | Ưu tiên logical start/end khi có direction. |
| **E30** | AutoSize giảm text quá nhỏ để vừa button | Reject cho critical action, ưu tiên wrap/reflow. |
| **E31** | I-320 content320pt, outer pad16 mỗi bên | Content width **288pt**. |
| **E32** | I-320 two buttons gap8 | Button width **140pt** mỗi nút. |
| **E33** | I-320 inner pad12 mỗi bên | Single-line text budget **116pt**. |
| **E34** | German Delete width166pt default | Thiếu **50pt** nếu single-line HStack. |
| **E35** | German Delete width226pt Accessibility3 | Thiếu **110pt** nếu single-line HStack. |
| **E36** | German Delete width280pt Accessibility5 | Thiếu **164pt** nếu single-line HStack. |
| **E37** | I-320 VStack text budget | **264pt**, AX3 label226pt có thể fit một dòng. |
| **E38** | I-320 VStack AX5 label280pt | Cần wrap vì **280>264**. |
| **E39** | AX5 two-line text66pt + padding20 | Height cần **86pt**, không khóa44pt. |
| **E40** | SwiftUI .font(.body) và accessibility size | Semantic font scale, không cap về default. |
| **E41** | SwiftUI AnyLayout HStack→VStack | Có thể đổi theo DynamicTypeSize/available width. |
| **E42** | ViewThatFits chọn compressed HStack | Kiểm clipping/semantics, không suy auto PASS. |
| **E43** | UIKit UILabel numberOfLines0 nhưng parent height44 | Reject fixed parent constraint. |
| **E44** | UIKit custom font khi cỡ chữ đổi | UIFontMetrics + adjustsFontForContentSizeCategory. |
| **E45** | iOS ScrollView và keyboard | Submit/action reachable, focus ổn. |
| **E46** | Android en-XA text expansion | Không clipping core actions hoặc hardcoded label. |
| **E47** | Android ar-XB RTL | Logical navigation và directional icons đúng. |
| **E48** | Xcode Double-Length/RTL | Text reflow, safe area và VoiceOver focus. |
| **E49** | Email Latin trong câu Arabic | Bidi isolation, dữ liệu email không bị đảo byte. |
| **E50** | TalkBack Save/Delete, text lớn | Label đầy đủ, control bấm được, confirmation đúng. |
| **E51** | VoiceOver Save/Delete ở AX3 | Không focus trap, destructive semantics đúng. |
| **E52** | User đổi font/locale khi edit offline N01 | Draft và owner không mất, UI reflow. |
| **E53** | Fixed H bố cục pilot 7/12 completed | **58,33%**, không suy market rate. |
| **E54** | Adaptive A bố cục pilot 11/12 completed | **91,67%**, chênh **33,33pp** so H. |
| **E55** | Pilot 16 invited,12 completed | Attrition **4/16=25%**. |
| **E56** | T01–T48 planned48, 36PASS/5FAIL/4BLOCKED/3NOT_RUN | Executed **41**, không cộng BLOCKED. |
| **E57** | RC-01 execution coverage | **41/48≈85,42%**. |
| **E58** | RC-01 pass among executed | **36/41≈87,80%**. |
| **E59** | RC-01 critical German actions clipped | **NO-GO** kể cả nếu weighted UX score cao. |
| **E60** | RC-02 fix text reflow | New build/measure/test evidence; giữ lịch sử FAIL RC-01. |

### 29.1. Ma trận không phải là 60 lần chạy

Các E-cases là **design oracles**. Nhóm **E09–E19** tập trung budget Android, **E31–E39** budget iOS; số liệu đo là **fixture**, không phải benchmark tool output. Các ca **E46–E52** cần actual device/assistive coverage; E53–E60 là bài kiểm diễn giải/gate. Không lấy expected ở bảng rồi điền 60 PASS vào dashboard.

### 29.2. Một negative test có thể PASS, nhưng sản phẩm vẫn FAIL

Nếu E30 kiểm static review **phát hiện đúng việc AutoSize làm nút Delete quá bé** và reject patch, **test của rule có thể PASS** vì đã chặn sai; tuy nhiên **layout cũ vẫn cần sửa**, chưa phải release-ready. Kết quả checker và kết quả product là hai lớp.

### 29.3. Test nào có thể automation?

Các phép tính E09–E19/E31–E39 kiểm bằng unit/table-driven tests; E46–E51 cần screenshots, text semantics, actual device/font/locales và tester/human review. E52 cần lifecycle/data-state tests. Không thể chỉ đo pixel và coi **nghĩa câu German/Arabic đã được duyệt**.

### 29.4. Không thay dữ liệu fixture sau khi biết kết quả

Nếu Developer thấy German Delete không fit, họ có thể đổi copy ngắn hơn sau **translator/product review**, hoặc sửa layout để fit. Nhưng bài tính 188/252dp và gate đã chốt vẫn phải **lưu trong RC-01 history**; không xóa rows vì chúng bất lợi.

## 30. Hai mươi kịch bản Gherkin cho text expansion

Những scenarios là **acceptance specifications**, chưa có step definitions, device sessions hoặc test runner đã chạy. Các Given về width và measured text lấy từ fixture, không phải công cụ đo thật; khi chạy cần **actual device metrics/locale/font** và artifact identity.

~~~gherkin
Feature: FieldNotes layouts handle long translations and large text

  Scenario: Save stays understandable in Vietnamese and English
    Given the user opens the Note editor on a compact phone
    When the app language changes between Vietnamese and English
    Then the Save action remains fully understandable
    And tapping it persists the current note

  Scenario: German Delete label is not dangerously truncated
    Given the German destructive label is longer than its single-line slot
    When the Delete action is rendered in a fixed-width row
    Then clipping or unsafe ellipsis is treated as a failure
    And a multiline or stacked layout is required

  Scenario: Android two-button width is calculated from content constraints
    Given an Android viewport is 360 dp wide
    And outer margins are 16 dp each with an 8 dp action gap
    When two equal-width buttons are measured
    Then each button receives 160 dp
    And 12 dp inner padding on each side leaves 136 dp for text

  Scenario: German Delete at default text size exceeds the row budget
    Given the German Delete label requires 188 dp at font scale 1
    And the available single-line label space is 136 dp
    When the layout must show the full wording
    Then the row is short by 52 dp
    And the UI must reflow or expand rather than silently abbreviate

  Scenario: German Delete with a large font exceeds the row more
    Given the German Delete label requires 252 dp at font scale 2
    When the single-line slot allows 136 dp
    Then the deficit is 116 dp
    And the layout must not make the user font smaller

  Scenario: Stacking Android buttons increases usable label width
    Given the content width is 328 dp
    And each stacked button has 12 dp horizontal padding per side
    When the German Delete label at scale 2 needs 252 dp
    Then usable label width is 304 dp
    And the width requirement is satisfied in this fixture

  Scenario: Two lines must increase control height
    Given content text needs 58 dp height
    And vertical internal padding totals 24 dp
    When a button is measured
    Then the desired content height is 82 dp
    And a fixed 48 dp container is not accepted

  Scenario: iPhone compact layout must not compress destructive wording
    Given an iPhone content viewport is 320 pt
    And two buttons share the row after 16 pt outer margins and an 8 pt gap
    When inner horizontal padding is 12 pt on each side
    Then single-line label width is 116 pt
    And a German label requiring 166 pt cannot be forced into one line

  Scenario: SwiftUI accessibility text leads to a vertical layout
    Given the user has selected an accessibility Dynamic Type size
    When the Note editor action area is laid out
    Then actions can be arranged vertically without losing their state
    And Save and Delete remain separately reachable

  Scenario: ViewThatFits is checked for compressed labels
    Given a horizontal candidate can compress a long label
    When ViewThatFits picks that candidate
    Then the test still checks full text and semantics
    And any lost destructive meaning fails acceptance

  Scenario: Dynamic Type is not capped to hide layout defects
    Given a user selects a large accessibility text category
    When a compact screen shows actions
    Then typography follows the requested category
    And the UI reflows rather than forcing default text size

  Scenario: A long note title does not mutate its saved content
    Given a user writes an eighty-character title without spaces
    When the Note list displays it at a large font size
    Then the display may wrap or offer a full-detail view
    And the stored title bytes remain unchanged

  Scenario: Android pseudolocalization reveals clipping
    Given the app runs using pseudo-locale en-XA
    When the Note editor renders translated actions
    Then expanded strings remain readable or the test reports a failure
    And unchanged hardcoded labels are investigated

  Scenario: RTL navigation remains logical
    Given the app runs under ar-XB or a supported Arabic locale
    When back navigation and action labels are displayed
    Then directional controls follow the expected layout direction
    And logos and note text are not blindly mirrored

  Scenario: The keyboard does not hide the Save action
    Given the editor is open with a large font and the keyboard visible
    When the user navigates to the end of the form
    Then Save remains reachable through scroll or focus
    And the unsynced draft is not lost

  Scenario: Changing font and locale preserves offline data
    Given USER-A has a pending offline note N01
    When app language and font size change and the activity is recreated
    Then N01 is preserved with the same owner and operation identity
    And the UI is laid out again using the effective settings

  Scenario: A screen reader can activate the destructive action safely
    Given a person uses VoiceOver or TalkBack at a large text size
    When they navigate to the Delete confirmation
    Then the full destructive meaning is announced
    And the confirmation action cannot be mistaken for Save

  Scenario: Pilot completion has its own denominator
    Given twelve testers complete both the fixed and adaptive layouts
    And seven finish the task on fixed layout and eleven on adaptive
    When completion rates are reported
    Then rates are 58.33 and 91.67 percent respectively
    And the increase is 33.33 percentage points in this pilot

  Scenario: Blocked and unrun tests are not counted executed
    Given forty-eight smoke checks are planned
    And thirty-six pass five fail four are blocked and three are not run
    When execution coverage is computed
    Then executed count is forty-one
    And coverage is approximately 85.42 percent

  Scenario: A fixed build preserves evidence from the failed release candidate
    Given RC01 has clipped German labels and incomplete test coverage
    And RC02 contains changes to adaptive layouts
    When release gate is evaluated for RC02
    Then actual results are captured under a distinct artifact and run
    And the RC01 failures remain unchanged in the history
~~~

### 30.1. Unit tests khác device assertions

Phép tính **(328−8)/2=160** có thể kiểm bằng unit test, nhưng việc **German button text thực sự wrap mà không clip** cần actual Compose/SwiftUI rendering và screenshots. VoiceOver/TalkBack task tests cần môi trường accessibility phù hợp; không dùng việc Gherkin hợp lệ để suy đã chạy hết.

### 30.2. Dấu chấm số trong Gherkin khác cách viết số tiếng Việt

Gherkin viết **58.33 percent** với dấu thập phân tiếng Anh; trong báo cáo tiếng Việt là **58,33%**. Đây là **cùng một giá trị**, không phải khác số đo. Khi kiểm parser máy, lưu giá trị numeric **7/12**, không lưu chuỗi đã format rồi so theo locale khác.

### 30.3. Kịch bản “dự kiến FAIL” có hai mức outcome

Nếu methodology test phát hiện row thiếu **52dp** và ghi nhận đúng, test của **detector** có thể PASS; nhưng **RC-01 UI vẫn FAIL** cho tới khi đã sửa/retest. Nêu rõ loại test trong dashboard để không dùng pass của inspector che tình trạng sản phẩm.

## 31. Bài thực hành độc lập P1–P9

### 31.1. Quy ước làm bài

Các bài **P1–P9 độc lập**, chỉ dùng dữ kiện từ mục 18–26 khi đề dẫn cụ thể. Không cộng số người, device test, timer hay width giữa những bài không chung mẫu số. Dữ liệu **giả định để học**, chưa là phép đo thật. Với câu cần thiết bị để khẳng định, đáp án hợp lệ là **cần actual device evidence**. Làm đề trước khi xem **đáp án mục 32**.

### 31.2. P1 — Audit giao diện có chuỗi dài

**Tình huống độc lập:** Một ứng dụng FieldNotes có màn hình editor với **Save và Delete** cùng hàng, row cao 48dp, hai nút rộng120dp, textSize14sp. Error snackbar dài được cắt sau một dòng, note title trong list cắt theo 20 ký tự, và icon-only Save không có TalkBack label. Đội nói “đã localize vì có de-DE resource file”.

**Yêu cầu:**

1. Chỉ ra **ít nhất sáu lỗi/risks** về text expansion, font scaling, accessibility và Unicode.
2. Xác định phần nào có thể **truncate có điều kiện** và phần nào không được mất nghĩa.
3. Thiết kế lại bố cục Save/Delete cho màn compact, kể cả trường hợp user fontScale2,0.
4. Nêu **oracles** cần có ngoài screenshot để xác minh Save không bị chặn.
5. Giải thích vì sao **có resource file** không đồng nghĩa mọi bản dịch đã fit màn.

### 31.3. P2 — Tính width/height cho Android

Dùng **A-360**: width360dp, outer padding16dp mỗi bên, gap8dp giữa hai equal buttons, inner horizontal padding12dp mỗi bên. Measured single-line German Delete **188dp ở 1,0**, **252dp ở 2,0**; Save **116dp ở 1,0** và **178dp ở 2,0**. Một button ở scale2 có **text hai dòng cao58dp + padding top/bottom12dp mỗi bên**, trong khi layout cũ cố định height48dp.

**Yêu cầu:**

1. Tính **available content width**, each button width và text budget trong Row.
2. Tính thiếu/thừa width cho Delete/Save ở 1,0/2,0.
3. Nếu đổi thành Column hai full-width buttons, tính text budget mới và kiểm Delete có fit ở scale2 không.
4. Tính height desired và deficit nếu giữ48dp.
5. Tại sao không lấy 188dp×2 để suy width ở fontScale2 thay cho dữ kiện 252dp?
6. Viết 3 kiểm thử bắt buộc sau khi sửa, kể cả action correctness.

### 31.4. P3 — Tính width/height cho iOS

Dùng **I-320**: content width320pt, padding ngoài16pt bên trái/phải, gap8pt, two equal buttons, inner padding12pt mỗi bên. German Delete width **166pt default,226pt Accessibility3,280pt Accessibility5**. Nếu text hai dòng AX5 cao66pt, vertical padding10pt mỗi bên; layout cũ height44pt.

**Yêu cầu:**

1. Tính available action width, equal button width và single-line text budget.
2. Tính deficit của German Delete ở default/AX3/AX5 trong HStack.
3. Chuyển thành VStack: text budget; ở AX3 có fit một dòng không? AX5 có cần wrap không?
4. Tính required height AX5 và fixed-height deficit.
5. Giải thích **DynamicTypeSize accessibility3 không phải hệ số nhân 3**, và nêu cách SwiftUI/UIkit hỗ trợ.

### 31.5. P4 — Sửa Jetpack Compose

**Tình huống độc lập:** Composable cũ có **Row(Modifier.height(48.dp))**, hai Button width120dp, mỗi Text dùng **maxLines=1, TextOverflow.Ellipsis**, còn parent screen không scroll. Trên Android14, fontScale2,0 và German text làm Delete bị cắt; IME khi nhập note cũng che Save.

**Yêu cầu:**

1. Viết hoặc mô tả **đoạn Compose** dùng Column/FlowRow hợp lý, resource lookup, Button fill width và min height.
2. Bổ sung scroll/IME/insets cho editor và cách tránh nested scroll sai.
3. Nêu cách dùng **TextMeasurer/actual layout** thay vì tự nhân fontScale.
4. Đề xuất test vi/en/de/en-XA/ar-XB và TalkBack, không chỉ một screenshot.
5. Giải thích trường hợp nào **ellipsize** có thể còn hợp lệ.

### 31.6. P5 — Sửa SwiftUI/UIKit

**Tình huống độc lập:** SwiftUI HStack có Save/Delete trên iPhone compact; delete label German thành **„Notiz endgültig löschen“**, user chọn Accessibility5. Một screen dùng **.minimumScaleFactor(0.5)** cho mọi label; UIKit extension dùng UILabel **numberOfLines=1** và custom font17pt không scale.

**Yêu cầu:**

1. Đề xuất **AnyLayout, VStack, ScrollView và .font(.body)** phù hợp.
2. Nêu vì sao **ViewThatFits** không bảo đảm full text nếu HStack tự truncate.
3. Nêu thay đổi UIKit về **UIFontMetrics/adjustsFontForContentSizeCategory/numberOfLines/constraints**.
4. Giải thích lý do không giới hạn Dynamic Type ở default.
5. Thiết kế test VoiceOver, safe area, keyboard, state preservation và destructive semantics.

### 31.7. P6 — RTL, tiếng Đức và Unicode

**Tình huống độc lập:** Bản de-DE có một nút chứa từ ghép không ngắt; Arabic view có email **test@example.invalid**, một tên note Hebrew; app dùng custom code đảo ngược text để giả RTL. Một tester gửi screenshot có tên/email thật. Developer muốn thêm dấu gạch nối vào note title đã lưu trên backend cho UI vừa.

**Yêu cầu:**

1. Phân biệt **line breaking/hyphenation**, **bidi rendering** và **translation meaning**.
2. Vì sao không đảo underlying String hoặc thay note title ở DB?
3. Hướng giải quyết trên Android/iOS, có thể dùng display-only formatting khi nào?
4. Phân biệt kết quả **en-XA/ar-XB** với kiểm bản dịch de/ar thật.
5. Xử lý screenshot/PII và lựa chọn fonts hỗ trợ Vietnamese/Arabic/Hebrew.

### 31.8. P7 — Khả năng dùng được và tính toàn vẹn dữ liệu

**Tình huống độc lập:** USER-A có note N01 đang soạn offline. Khi đổi app language vi→en, Android Activity recreate; ngay sau đó user đổi fontScale1,0→2,0, nền nhận callback sync đã cũ. UI cũ cache một layout **height=56dp** và String status tiếng Việt. Sau khi USER-A logout, USER-B login, callback từ A lại xuất hiện.

**Yêu cầu:**

1. Phân biệt **layout/font/locale bug** và **security/owner bug**.
2. Nêu state cần persist và state cần re-resolve/invalidate.
3. Thiết kế test với process death, IME, rotation và TalkBack.
4. Nếu callback A chèn N01 vào UI B, severity và release gate?
5. Vì sao “xóa app/reinstall để có layout mới” là lời khuyên nguy hiểm?

### 31.9. P8 — Tính release gate RC-01

Dùng **T01–T48 ở mục 25**. **Threshold ≥95% executed, ≥95% pass among executed**, các nút destructive/Save và accessibility core phải PASS.

**Yêu cầu:**

1. Đếm planned/PASS/FAIL/BLOCKED/NOT_RUN và executed.
2. Tính execution coverage, pass rate among executed, pass among planned.
3. Nếu một reviewer tính BLOCKED như executed, coverage sai là bao nhiêu?
4. RC-01 GO hay NO-GO? Nêu ít nhất năm lý do bằng mã case/gate.
5. Nhánh độc lập **RC-02 48/48 executed và 48/48 PASS**, đủ actual evidence/owner approvals, có thể đề xuất GO không? Có được sửa lịch sử RC-01?

### 31.10. P9 — Pilot và quyết định thiết kế

Dùng fixture mục 22: **16 invited, 12 complete both**, 6 theo H→A và 6 theo A→H; H **7/12 completed**, A **11/12 completed**; median duration **42s vs31s**, wrong Delete taps **2 vs0**.

**Yêu cầu:**

1. Tính attrition và hai completion rates; chênh percentage points.
2. Có thể nói adaptive layout làm **mọi người dùng nhanh hơn 11 giây** và thành công hơn 33,33pp không?
3. Nêu ít nhất bốn bias/unknowns và cách tổ chức vòng thử lại.
4. Viết **ADR nhỏ**: context, decision, rationale, drawbacks, risk, test plan, revisit triggers.
5. Đề xuất một **checklist tối thiểu** trước khi quyết định bật adaptive action layout cho toàn bộ locale; không được tự tuyên bố app đã qua QA thật.

### 31.11. Hồ sơ thực hành cần nộp

Một bài hoàn chỉnh có **design before/after, constraint math, code snippets native, locale/scale/RTL test matrix, Gherkin oracles, screenshot/semantics evidence plan, outcome table, pilot arithmetic, accessibility/data integrity decision và ADR**. Nếu làm trên dự án thật, thay số fixture bằng **actual tool output, source commit, build hashes, device/OS, locale/font size, tester consent**, không bịa results.

## 32. Đáp án tự đối chiếu P1–P9

### 32.1. P1 — Audit lỗi và ưu tiên

Các vấn đề gồm: **(1)** Save/Delete width cố định không chịu text expansion, **(2)** row height48dp cứng, **(3)** textSize14sp chưa được kiểm fontScale, **(4)** snackbar error bị cắt mất instructions, **(5)** note title cắt theo số ký tự làm hỏng grapheme và không bảo đảm width, **(6)** icon-only Save thiếu TalkBack label, **(7)** không có reflow/scroll, **(8)** German destructive meaning mất khi ellipsis, **(9)** thiếu VoiceOver/focus tests, **(10)** file de-DE tồn tại nhưng không chứng minh resource render fit màn.

**Title preview** có thể truncate nếu có **full-detail view và accessible full name**; **destructive action/error/cancel confirmation** không được cắt nghĩa. Trên compact screen, dùng **Column** với full-width buttons/minimum height48dp, text tự wrap, editor scroll + imePadding. Oracles: **Save click persist đúng note, Delete không kích hoạt nhầm, label đầy đủ visually/semantically, focus traversal và hit area trên device thật**. Resource extraction và rendered usability phải được kiểm riêng.

### 32.2. P2 — Android width/height

\[
W_{\text{content}}=360-2\cdot16=328\mathrm{dp};
\quad
W_{\text{button}}=(328-8)/2=160\mathrm{dp};
\quad
W_{\text{text}}=160-2\cdot12=136\mathrm{dp}.
\]

| German text | 1,0 width vs136 | 2,0 width vs136 |
|---|---:|---:|
| **Delete** | 188−136 = **52dp thiếu** | 252−136 = **116dp thiếu** |
| **Save** | 136−116 = **20dp còn** | 178−136 = **42dp thiếu** |

Với Column, **328−24=304dp** usable width; Delete at2,0 **252≤304**, còn **52dp**. Height **58+12+12=82dp**; fixed48 thiếu **34dp**. Không lấy **188×2=376dp** để suy fontScale2,0: Android font scaling phi tuyến và font shaping, nên dùng **measured fixture252dp** hoặc actual layout engine. Regression cần **(a) de scale2 screenshot full text, (b) TalkBack/full semantics/tap target, (c) Save persist N01 và Delete confirm đúng**.

### 32.3. P3 — iOS width/height

\[
W_{\text{actions}}=320-2\cdot16=288\mathrm{pt};
\quad
W_{\text{button}}=(288-8)/2=140\mathrm{pt};
\quad
W_{\text{text}}=140-24=116\mathrm{pt}.
\]

Deficits trong HStack single-line: default **166−116=50pt**, AX3 **226−116=110pt**, AX5 **280−116=164pt**. VStack text budget **288−24=264pt**; AX3 **226≤264**, có thể một dòng; AX5 **280>264**, cần wrap. Height desired **66+20=86pt**; fixed44 thiếu **42pt**. AX3 là category, không phải x3: SwiftUI dùng **.font(.body), @Environment dynamicTypeSize, AnyLayout/VStack**, UIKit dùng **UIFont.preferredFont/UIFontMetrics, adjustsFontForContentSizeCategory, numberOfLines=0 và Auto Layout**. Đảm bảo ScrollView/safe area/focus.

### 32.4. P4 — Compose refactor

~~~kotlin
@Composable
fun AdaptiveNoteActions(onSave: () -> Unit, onDelete: () -> Unit) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Button(
            onClick = onSave,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
        ) {
            Text(stringResource(R.string.notes_editor_save), softWrap = true)
        }
        OutlinedButton(
            onClick = onDelete,
            modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
        ) {
            Text(
                stringResource(R.string.notes_editor_delete_forever),
                softWrap = true
            )
        }
    }
}
~~~

Đặt editor trong **scrollable content** và IME insets đúng; không lồng **LazyColumn** trong ScrollView có vô hạn constraints. Dùng **TextMeasurer/actual measured layout** nếu phải quyết định giữa Row/Column theo content, invalidation khi locale/font/width đổi. Test vi/en/de/en-XA/ar-XB ×1/1,3/1,6/2,0, IME/rotation/TalkBack. **Ellipsis** hợp lý cho secondary preview có nơi đọc toàn bộ, không cho nút destructive hoặc validation instruction.

### 32.5. P5 — SwiftUI/UIKit

SwiftUI dùng **AnyLayout(VStackLayout/HStackLayout)** theo **DynamicTypeSize, size class và available width**, **.font(.body)**, **.fixedSize(horizontal: false, vertical: true)** khi cần, và **ScrollView**. Không cap Dynamic Type; tiếng Đức dài cần layout dọc hoặc wrap. **ViewThatFits** có thể chọn HStack đã tự compress/truncate nên phải test content và full semantics. UIKit thay **UILabel.numberOfLines=1 thành 0**, thêm **UIFontMetrics/adjustsFontForContentSizeCategory** với custom fonts, loại bỏ height cứng, kiểm UIStackView vertical và compression priorities. Test **VoiceOver label/traits/action, AX3/AX5, keyboard, safe areas, rotation, owner-state và destructive confirmation**.

### 32.6. P6 — Unicode và privacy

**German compound** cần hyphenation/line-break hoặc alternate layout, **Arabic/Hebrew** cần bidi-aware rendering, **translation meaning** cần translator/product review. Không đảo underlying String hoặc chèn gạch nối vào note đã lưu: sẽ thay user data, phá copy/search/sync và có thể sai nghĩa. Nếu hiển thị mã kỹ thuật dài, có thể dùng **display-only wrapping hoặc scroll riêng** với full text accessible/copyable. en-XA/ar-XB chỉ phát hiện **layout/direction issues**, không thay **de-DE/ar-EG linguistic QA**. Screenshot có email thật phải **restrict original, redact copy**. Fonts cần glyphs/diacritics/shaping cho locales hỗ trợ.

### 32.7. P7 — Layout state và owner isolation

Layout bug: cache **height56dp** và String tiếng Việt qua locale/font update. Persist **note N01, draft, ownerId, operationId, sync status enum, sessionGeneration**; invalidate **measured width/height và localized UI text** theo config. Locale vi→en phải render labels en và giữ note content. Callback USER-A phải kiểm **owner + generation** trước cập nhật USER-B; leak sang B là **Critical security/data isolation, NO-GO**, không chỉ typography bug. Tests gồm **process death, Activity recreation, rotation, IME open, font2,0, TalkBack, account switch with delayed response**. Uninstall/clear storage có thể làm mất N01 chưa đồng bộ và che lỗi.

### 32.8. P8 — Release gate RC-01

| Metric | Formula | Result |
|---|---|---:|
| Planned | T01–T48 | **48** |
| PASS | All pass | **36** |
| FAIL | T03/T08/T09/T18/T19 | **5** |
| BLOCKED | T11/T14/T23/T38 | **4** |
| NOT_RUN | T46/T47/T48 | **3** |
| Executed | 36+5 | **41** |
| Coverage | 41/48 | **85,42%** |
| Pass among executed | 36/41 | **87,80%** |
| Pass among planned | 36/48 | **75,00%** |
| Incorrect blocked-as-executed | 45/48 | **93,75%** |

**NO-GO**: T03/T18 chữ Delete cắt nghĩa, T08/T19 buttons overlap, T09 height cứng cắt text, coverage/pass rate dưới 95%, T11/T14/T23/T38 blocked, T46–T48 chưa chạy. G01/G03/G06/G08/G09 chưa đạt. **RC02 48/48 PASS giả định** có thể đề xuất GO nếu gắn đúng artifacts/owner/test evidence, không chứng minh app đã qua App Review và **không sửa RC01 history**.

### 32.9. P9 — Pilot và ADR mẫu

Attrition **4/16=25%**. Fixed H completed **7/12=58,33%**, adaptive A **11/12=91,67%**, delta **4/12≈33,33 percentage points**. Median 42s vs31s chênh 11s chỉ trong fixture; không chứng minh mọi người dùng nhanh hơn 11s. Crossover 12 người có **selection bias, fatigue, order/carryover effects, hardware/locale imbalance, dropout bias** và chưa có raw timing logs. Vòng thử kế nên **counterbalance order, thêm testers đa dạng, representative devices, actual translations, VoiceOver/TalkBack và observed task completion**.

**ADR ngắn:**

- **Context:** Save/Delete ở compact Android/iPhone và long German/Arabic, Dynamic Type cao; row cứng gây clipped/overlap.
- **Decision (tạm):** Dùng **adaptive vertical actions** trên compact/large text; với tablet chỉ dùng row khi đủ constraints và thực tế PASS.
- **Rationale:** Android row text budget136dp vs Delete188/252dp; iOS116pt vs166/226/280pt; adaptive 11/12 pilot task completions vs7/12 fixed.
- **Trade-off:** Chiếm chiều cao và cần scroll/keyboard/focus tests; màn hình có thể dài hơn.
- **Risks:** RTL, unbroken tokens, Accessibility5 chưa chạy, extension/widget layout.
- **Validation:** T01–T48 trên actual builds, locale/font scale, screenshot+semantics+state, human linguistic review.
- **Revisit trigger:** Thêm locale/action mới, font max/viewport mới gây overflow hoặc task completion giảm.

Trước rollout cần **actual design/code review, P0 action semantics, locale and text-scale matrix, screen-reader verification, draft preservation, release gate và owner approvals**; không dùng synthetic result làm chứng cứ đã chạy.

### 32.10. Rubric tự chấm

| Trọng số | Tiêu chí |
|---:|---|
| **20%** | Phân biệt text expansion/font scaling, phản biện kích thước cứng. |
| **20%** | Tính đúng Android/iOS width/height budget và đơn vị dp/pt. |
| **15%** | Compose/Views/SwiftUI/UIKit có wrap/reflow/scroll. |
| **15%** | RTL/Unicode/AT, không biến đổi data và hành vi an toàn. |
| **10%** | Locale/font change, offline draft và owner isolation. |
| **10%** | Outcome math, PASS/FAIL/BLOCKED/NOT_RUN và release gate. |
| **10%** | ADR, bias/uncertainty và evidence/approval. |

Tổng **100%**. Điểm rubric dùng cho học tập, không là chứng nhận accessibility/release.

## 33. Runbook: khi lỗi chuỗi dài xuất hiện trong beta hoặc production

Một lỗi bố cục có thể là **UX issue nhỏ** hoặc **sự cố gây mất dữ liệu** nếu nút Save bị chặn, người dùng nhấn nhầm Delete, hoặc thay font/locale làm mất draft. Đội phản ứng theo **ảnh hưởng đến tác vụ**, không theo số pixel bị cắt.

~~~mermaid
flowchart TD
    REPORT["Screenshot / user report / accessibility finding"] --> IDENTIFY["Record build, platform, locale, font size and viewport"]
    IDENTIFY --> SCOPE["Determine affected task and semantic meaning"]
    SCOPE --> GATE{"Critical action or state loss?"}
    GATE -- "Yes" --> STOP["Pause affected rollout or feature as appropriate"]
    GATE -- "No" --> PRIORITY["Triage severity and assign owner"]
    STOP --> REPRO["Reproduce with synthetic notes and exact configuration"]
    PRIORITY --> REPRO
    REPRO --> ROOT["Inspect resource, text layout, constraints, focus and insets"]
    ROOT --> FIX["Wrap / reflow / stack / scroll / review translation"]
    FIX --> TEST["Test locales, sizes, TalkBack/VoiceOver and state"]
    TEST --> DECIDE{"All required gates pass?"}
    DECIDE -- "No" --> FIX
    DECIDE -- "Yes" --> REVIEW["Review artifacts and stage the corrected release"]
~~~

### 33.1. Nhánh label Delete bị cắt

**Ưu tiên:** kiểm xem người dùng có thể hiểu nhầm **Delete permanently** thành **Move to Trash** hay không. Nếu có rủi ro thực về mất dữ liệu, **chặn rollout** theo incident policy. Đọc **full source translation**, kiểm constraints, sửa layout hoặc yêu cầu translator đưa bản dịch ngắn **tương đương nghĩa** (không bỏ từ “vĩnh viễn”). Tạo new build và regression trên de-DE font1,0/2,0, iOS AX3/AX5.

### 33.2. Nhánh Save không thể chạm tới

Xác định Save bị **keyboard/IME che**, **ngoài viewport không scroll**, **focus trap**, hay **tap target bị phủ bởi view khác**. Cần vừa test **visual reachability** vừa test **tap → save local draft commit**, không chỉ kiểm button tồn tại trong semantics tree.

### 33.3. Nhánh font/locale change gây mất draft

Nếu Android Activity recreation hoặc iOS scene reload làm N01 biến mất, nâng thành **data-integrity incident**. Đừng bảo user xóa app/reinstall trước khi xác minh local pending data. Kiểm **ViewModel/SavedStateHandle/Room** hoặc iOS persistence theo design, session owner và async callback. Sửa logic state và UI layout riêng, tạo fault-injection test.

### 33.4. Nhánh Arabic RTL bị lỗi

Kiểm **logical start/end**, icon directional vs nondirectional, text shaping, bidi of mixed Latin tokens, focus order. Không đảo String raw trong server/database. Nếu chỉ **ar-XB** bị lỗi mà Arabic thật chưa được review, giữ trạng thái **needs-real-language-QA**; pseudo test không tự chuyển thành Arabic PASS.

### 33.5. Nhánh custom font thiếu ký tự

Nếu font hiển thị sai dấu Vietnamese/Arabic, xem fallback/glyph coverage và license. Đừng đưa người dùng về font nhỏ hơn để tránh missing glyph; cần font fallback theo platform hoặc chọn family hỗ trợ scripts phù hợp, kiểm line metrics sau đổi font.

### 33.6. Bằng chứng sau sửa là phiên mới

**RC-01 T03 FAIL** vẫn là FAIL lịch sử. Khi code đã thay sang Column nhưng chưa chạy test, trạng thái là **FIX_READY_FOR_VERIFY**. Chỉ sau **RC-02 device/locale/font runs** mới có PASS mới; không sửa outcome của build trước để báo 100%.

## 34. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Hành động phù hợp |
|---|---|---|
| Cho mọi Text **maxLines=1** | Cắt thông điệp quan trọng | Cho wrap; giới hạn chỉ content preview có full-detail. |
| Gắn fixed width cho nút dịch | German/Arabic không fit | Full-width/stacked/actions reflow. |
| Gắn fixed height48dp cho button nhiều dòng | Text clip, hit area sai | Minimum height + dynamic content height. |
| Cắt German “Delete permanently” thành “Delete…” | Mất tính nguy hiểm của action | Dịch đủ nghĩa, bố cục khác. |
| Auto-size xuống 8sp | Vô hiệu hóa font preference | Reflow thay vì shrink mặc định. |
| Set Dynamic Type max=.large cho mọi View | Người dùng accessibility không chọn size mong muốn | Hỗ trợ categories lớn, layout thích ứng. |
| Giả Android fontScale2 nghĩa width chính xác ×2 | Sai với nonlinear font scaling/shaping | Đo thật, đừng suy tuyến tính. |
| So Android dp với iOS pt như cùng physical pixel | Kết luận sai khi so platform | Tính độc lập trong từng device/OS. |
| Chỉ nhìn screen width, bỏ safe-area/padding | Sai available text width | Dùng content constraints thực. |
| Dùng ViewThatFits rồi mặc định PASS | HStack có thể compress/truncate | Kiểm full text và hit semantics. |
| Dùng FlowRow nhưng Button width cứng | Không reflow được thực | Loại width constraint, test wrapping. |
| Đặt LazyColumn bên trong Column.verticalScroll sai | Infinite height/inset issues | Dùng một scroll owner hợp lý. |
| Keyboard mở che Save | Không hoàn thành core task | IME/safe area inset, scroll/focus. |
| Text dài vượt chiều cao Dialog | Không đọc được warning | Dialog/sheet scroll và buttons reachable. |
| Giới hạn title theo số byte UTF-16 | Cắt grapheme/emoji | Grapheme/text engine và full-detail access. |
| Thêm line breaks vào note gốc để vừa UI | Đổi dữ liệu người dùng | Display-only formatting, preserve storage. |
| Dùng marginLeft/marginRight ở RTL | Layout direction sai | Logical start/end, test pseudo/real RTL. |
| Mirror mọi ảnh ở Arabic | Logo/QR/ảnh user sai | Chỉ mirror directional assets. |
| Đảo dữ liệu email Hebrew/Latin | Dữ liệu hỏng khi copy/sync | Bidi isolation/rendering, giữ bytes gốc. |
| Chỉ test en-XA, không test German thật | Bỏ lỗi compound words/grammar | Test locales được hỗ trợ. |
| Chỉ test cỡ chữ default | Accessibility layouts bị vỡ | AX3/AX5, fontScale1,6/2,0. |
| Chỉ test font size, không test Display size | Viewport thực hẹp hơn | Kết hợp axes theo risk. |
| Screenshot PASS là đủ | Không biết focus/hit/action | Semantics, tap task và screen readers. |
| TalkBack đọc đủ nên cho phép chữ visual bị cắt | Người dùng nhìn không hiểu | Kiểm cả visual lẫn AT. |
| VoiceOver label có chữ nhưng focus không tới được | Task vẫn bị chặn | Focus traversal/reachability test. |
| Thay locale làm mất draft, chữa bằng reinstall | Mất unsynced notes | Persist/restore state, không xóa data. |
| Nhầm pilot 11/12 là mọi người dùng | Generalization sai | Report pilot và uncertainty. |
| Đếm BLOCKED vào executed | Coverage bị thổi phồng | Executed=PASS+FAIL. |
| Sửa outcome RC01 sau RC02 | Mất lịch sử/khả năng audit | New artifact/run, immutable evidence. |
| Chụp user note thật cho bug tracker công khai | Lộ dữ liệu | Synthetic notes/redaction/access control. |

### 34.1. Tránh phản ứng “cắt gọn để đẹp”

Hầu hết các lỗi này có nguyên nhân **container không thích ứng**. Dù một bản dịch ngắn hơn được chấp thuận, người dùng vẫn có thể chọn font lớn hơn hoặc một bản dịch locale khác dài hơn. Cần sửa **phương thức bố cục/scroll/focus** thay vì chỉ chữa một câu cụ thể.

### 34.2. Đối với nút nguy hiểm, semantics là hard gate

Một Save/Cancel/Delete được đặt hợp lý mà **mất thông tin nguy hiểm** vẫn FAIL. Điều này đặc biệt quan trọng trong ứng dụng offline-first, nơi một thao tác xóa có thể không khôi phục được nếu chưa có backup. Chọn UI đảm bảo **đọc đủ, nhấn đúng và confirm đúng**, kể cả phải dành thêm chiều cao.

## 35. Checklist trước khi chấp nhận layout cho bản phát hành

### 35.1. Chốt scope và nội dung cần đọc đủ

- [ ] Có danh sách locale thực được hỗ trợ, **source text/translated copy** được reviewer xác nhận.
- [ ] Các action **Save, Delete permanently, Cancel, permission, validation, error** có quy tắc full meaning.
- [ ] Có glossary/translator comments cho từ mơ hồ và nội dung dài.
- [ ] User note title/body không bị tự đổi hoặc thêm ký tự khi UI reflow.
- [ ] Các nguồn UI gồm app chính, share extension, notifications, widgets, forms, dialogs, empty states đều được inventory.
- [ ] Có target audience/device/OS/font size/region/RTL matrix, bao gồm máy hẹp và trợ năng.

### 35.2. Android Compose và Views

- [ ] Dùng **Material typography/sp** thay vì hardcode dp cho text.
- [ ] Không tính text width bằng nhân tuyến tính fontScale; có thử **Android14+ fontScale2,0**.
- [ ] Content-dependent views có **wrap_content/heightIn**, không bị fixed height chặn nhiều dòng.
- [ ] Action rows tự **stack/reflow** khi nội dung không đủ width.
- [ ] Compose editor có **scroll/imePadding/insets** đúng; không có nested infinite scroll constraints.
- [ ] ConstraintLayout Views có **start/end**, width đúng constraints và height wrap.
- [ ] String resources có actual localized long text, không chỉ English placeholder.
- [ ] en-XA/ar-XB, TalkBack, Display size và real device cases được kiểm.
- [ ] Button hit targets đủ, không đè/nhảy location bất ngờ sau text scale update.

### 35.3. iOS SwiftUI và UIKit

- [ ] SwiftUI semantic **.font(.body/.headline)** và DynamicTypeSize được sử dụng phù hợp.
- [ ] Không cap Accessibility categories chỉ để không sửa UI.
- [ ] VStack/AnyLayout/ViewThatFits được kiểm với **German/Arabic** và compact width.
- [ ] Text quan trọng nhiều dòng không dùng ellipsis/minimumScaleFactor quá thấp để che lỗi.
- [ ] ScrollView, safe area, keyboard, rotation, focus/VoiceOver vẫn tới được nút cuối.
- [ ] UIKit labels dùng **preferredFont/UIFontMetrics**, adjustsFontForContentSizeCategory và numberOfLines phù hợp.
- [ ] UIKit constraints/hugging/compression không cắt content khi cỡ chữ thay.
- [ ] Xcode Double-Length/RTL, real localization, Dynamic Type AX3/AX5, iPhone/iPad đều được ghi evidence.
- [ ] iOS extension/widget có bundle/localization và layout kiểm riêng.

### 35.4. Correctness, AT và privacy

- [ ] Save/Cancel/Delete có **label nhìn đầy đủ và semantics đủ nghĩa**, role đúng.
- [ ] VoiceOver/TalkBack có thể focus và activate các action ngay cả khi UI cần cuộn.
- [ ] Tap targets đủ kích thước và khoảng cách với action nguy hiểm.
- [ ] Long title/URL/email/Arabic mixed Latin không làm đổi underlying user data.
- [ ] Thay locale/font hoặc recreation không mất **offline draft, selected note, owner/session state**.
- [ ] Screenshot/feedback dùng **synthetic data/redaction**; không đưa user note/email thật ra public tracker.
- [ ] Không cần horizontal pan cho form chính ở các target widths; các field mã dài có policy riêng.

### 35.5. Quyết định phát hành có thể kiểm toán

- [ ] Có artifact IDs, OS/device, locale, scale, theme, viewport, screenshots và interactive test results.
- [ ] Chứng cứ không chỉ có bitmap mà còn **state assertions, focus/semantics và tap behavior**.
- [ ] Planned/PASS/FAIL/BLOCKED/NOT_RUN và thresholds được chốt rõ, không sửa mẫu số.
- [ ] Tất cả critical issues đã **fixed and verified** trên new candidate.
- [ ] Reviewers UX/accessibility/localization/product owner ký duyệt theo policy.
- [ ] RC01 FAIL history được giữ, RC02 có test run riêng.
- [ ] Có post-release monitoring, rollback và ticket owner nếu locale mới làm vỡ UI.

## 36. Nếu app dùng Flutter, React Native hoặc KMP thì sao?

**Nguyên tắc sản phẩm không thay đổi**: text phải đọc đủ, action phải chạm tới được, locale/font update không làm mất state. Nhưng **runtime/layout APIs khác**, nên không sao chép code Compose/SwiftUI làm chứng chỉ cross-platform.

### 36.1. Flutter

Flutter dùng **Text widgets, MediaQuery textScaler, LayoutBuilder, Wrap/Flex, IntrinsicWidth và ScrollView** theo nhu cầu; giải pháp tương tự là **để text wrap, chuyển Row→Column/Wrap khi không đủ constraints, không dùng fontSize cố định/ellipsis cho critical labels**. Phiên bản Flutter mới có cơ chế text scaling tương thích nền tảng, nên không suy luôn tuyến tính từ **textScaleFactor** cũ. App vẫn phải test **iOS Share Extension/Android platform screens và native dialogs** nếu dùng.

### 36.2. React Native

React Native có **Text allowFontScaling**, **maxFontSizeMultiplier**, Flexbox layout và Accessibility APIs. Không tắt **allowFontScaling** cho toàn app chỉ vì layout hẹp; ưu tiên flexWrap/adaptive rows/ScrollView và verify accessibility. Hệ thống iOS/Android render font/platform text khác nhau, nên test trên cả hai OS ngay cả khi business/UI code dùng chung.

### 36.3. Kotlin Multiplatform

**KMP** có thể chỉ chia domain/repositories trong khi Android Compose và iOS SwiftUI vẫn có UI riêng; vậy bài toán layout được giải **bằng native UI** ở từng platform. Nếu dùng **Compose Multiplatform** chia UI, vẫn cần kiểm text shaping/OS scaling/per-app language/accessibility trên Android/iOS thực. Không gán mọi framework đa nền tảng một mức hỗ trợ mặc định.

### 36.4. Đánh giá lựa chọn công nghệ theo evidence

Nếu prototype Flutter/RN/KMP có long German labels và font accessibility bị clipped, đó là **implementation/layout failure**, chưa chứng minh framework không thể giải. Cần **fix+retest với cùng test matrix** như Native; đo effort làm adaptive layouts, plugin/OS integration và bảo trì riêng. Đừng làm một candidate chỉ có mock labels và candidate kia có translations/semantics thật rồi kết luận candidate kia “chậm/khó UI”.

## 37. Tài liệu nền tảng và tiêu chuẩn liên quan

**Ngày tham chiếu của bài: 15/12/2026.** AndroidX Compose, Xcode/SwiftUI và các SDK được cập nhật theo thời gian. Các snippets của bài là **thiết kế để học**, chưa chạy trên máy, nên khi áp dụng thật cần mở tài liệu tương ứng phiên bản toolchain, thêm imports/dependencies, build và kiểm bằng thiết bị. Các liên kết sau mô tả API/concept; **không chứng nhận fixture FieldNotes có kết quả đúng trên hardware**.

### 37.1. Android

- [Android — Nonlinear font scaling in Android 14](https://developer.android.com/about/versions/14/features#non-linear-font-scaling): cỡ chữ tới 200%, không giả các text styles scale tuyến tính.
- [Android — Compose accessibility: Scalable content](https://developer.android.com/develop/ui/compose/accessibility/scalable-content): khác biệt giữa font scaling và scaling toàn bộ nội dung; text reflow.
- [Android — Jetpack Compose layout basics](https://developer.android.com/develop/ui/compose/layouts/basics): Row, Column, alignment, constraints, modifier hierarchy.
- [Android — Compose modifiers](https://developer.android.com/develop/ui/compose/modifiers): layout modifiers, order/size/weight và constraints.
- [Android — Compose text](https://developer.android.com/develop/ui/compose/text): text styling, line behavior, layout metrics.
- [Android — Accessible touch target sizes](https://developer.android.com/develop/ui/compose/accessibility/api-defaults): Material/Compose accessibility defaults và minimum touch target.
- [Android — Accessibility for apps](https://developer.android.com/guide/topics/ui/accessibility/apps): semantics, control sizes, TalkBack practices.
- [Android — Pseudolocales](https://developer.android.com/guide/topics/resources/pseudolocales): en-XA và ar-XB.
- [Android — Test your app's accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing): automated, manual/assistive testing.
- [Android — Compose UI tests](https://developer.android.com/develop/ui/compose/testing): semantics/assertions/interactions.
- [Android — Localize your app](https://developer.android.com/guide/topics/resources/localization): localized string resources, layout direction và fallback.

### 37.2. Apple

- [Apple — DynamicTypeSize](https://developer.apple.com/documentation/swiftui/dynamictypesize): categories và isAccessibilitySize, đọc từ environment.
- [Apple — AnyLayout](https://developer.apple.com/documentation/swiftui/anylayout): chuyển layout giữa HStackLayout/VStackLayout mà giữ subview identity.
- [Apple — ViewThatFits](https://developer.apple.com/documentation/swiftui/viewthatfits): chọn child layout đáp ứng proposed size; cần test truncation thực.
- [Apple — ScaledMetric](https://developer.apple.com/documentation/swiftui/scaledmetric): scalar thích ứng Dynamic Type.
- [Apple — Typography in Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/typography): text styles, Dynamic Type và readability.
- [Apple — Adopting Dynamic Type](https://developer.apple.com/documentation/uikit/uifontmetrics): UIFontMetrics/preferredFont và scaling custom fonts.
- [Apple — UILabel](https://developer.apple.com/documentation/uikit/uilabel): numberOfLines, font, layout và content sizing.
- [Apple — Testing localizations](https://developer.apple.com/documentation/xcode/testing-localizations-when-running-your-app): Xcode scheme language/region choices và UI review.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, larger text, assistive experiences.
- [Apple — SwiftUI ScrollView](https://developer.apple.com/documentation/swiftui/scrollview): nội dung có thể cuộn, cần phối hợp focus/keyboard.

### 37.3. Chuẩn/nguồn nghiên cứu bổ trợ

- [W3C WCAG 2.2 — Resize Text (1.4.4)](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html): nội dung có thể phóng to tới 200% mà không mất nội dung/chức năng trong phạm vi success criterion. Đây là chuẩn accessibility web được dùng tham khảo tư duy, không đồng nghĩa một bài test mobile tự động thỏa WCAG.
- [W3C WCAG 2.2 — Reflow (1.4.10)](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html): tránh yêu cầu cuộn ngang với nội dung thường theo điều kiện chuẩn, có ngoại lệ cho nội dung cần bố cục hai chiều.
- [Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/): text bidirectional và mixed scripts.
- [Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme clusters và ranh giới ký tự/từ.
- [Flutter — Adaptive and responsive design](https://docs.flutter.dev/ui/adaptive-responsive): layouts theo không gian thay vì tên thiết bị.
- [React Native — Text](https://reactnative.dev/docs/text): text layout và font-scaling options.
- [Kotlin Multiplatform — Overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html): shared logic vs platform-specific UI.

### 37.4. Không suy lời bảo đảm sản phẩm từ tài liệu API

Apple có API **AnyLayout** không có nghĩa một màn chứa **German long Delete** đã thích ứng. Android có **heightIn(min=48.dp)** cũng không chứng minh text layout không clip khi parent fixed-height. Cần **đo/truy vết từ app binary và device thật** cùng lời đánh giá của người dùng/QA.

## 38. Mười lăm câu hỏi tự kiểm nhanh

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** Text expansion là gì? | Bản dịch có bề rộng/chiều cao khác source do ngôn ngữ/script. |
| **2.** Android14 fontScale2,0 đảm bảo text width×2? | **Không**, có nonlinear scaling và font metrics. |
| **3.** Android text size nên theo gì? | **sp/Material typography**, không ép dp để chống scaling. |
| **4.** A-360 content width sau padding16×2? | **328dp**. |
| **5.** Two-button width gap8? | **160dp/button**. |
| **6.** Inner label width sau padding12×2? | **136dp**. |
| **7.** German Delete width188dp cần thêm bao nhiêu? | **52dp** nếu single-line button 136dp. |
| **8.** Android stacked label width? | **304dp**, đủ cho fixture 252dp. |
| **9.** Text two-line 58dp + pad24dp cần height? | **82dp**, fixed48 thiếu34dp. |
| **10.** I-320 two-button label budget? | **116pt**; VStack label budget **264pt**. |
| **11.** I-320 AX5 German Delete width280pt có fit VStack một dòng? | **Không**, cần wrap (280>264). |
| **12.** SwiftUI chọn layout theo accessibility size dùng gì? | **DynamicTypeSize/isAccessibilitySize, AnyLayout** với review width. |
| **13.** 16 invited/12 completed attrition? | **4/16=25%**. |
| **14.** RC01 execution coverage/pass rate? | **41/48=85,42%**; **36/41=87,80%**. |
| **15.** RC02 fixes có được xóa RC01 FAIL history? | **Không**, ghi actual new build/run evidence. |

### 38.1. Khi nào trả lời “chưa đủ bằng chứng”?

Khi chỉ có **screenshot default locale**, **xem simulator chưa có VoiceOver**, **có source code nhưng chưa build**, hoặc **số measured width không gắn font/OS**, hãy nói rõ chưa đủ chứng cứ và đề xuất phép đo có cấu hình cụ thể. Không dùng **“có framework hỗ trợ”** đồng nghĩa **app hiện tại đã hỗ trợ đúng**.

## 39. Kết luận

**Thiết kế giao diện chịu chuỗi dài và cỡ chữ lớn là một yêu cầu về khả năng hoàn thành tác vụ, không chỉ là cân chỉnh pixel.** Bản dịch tiếng Đức/Ả Rập có thể làm tăng độ rộng hoặc đổi hướng bố cục; Android font scaling và iOS Dynamic Type có thể làm text chiếm nhiều dòng và thay available space. Màn hình cần **đo theo constraints thật, cho text wrap, chuyển actions sang dọc, tăng chiều cao khi cần và cuộn tới mọi vùng quan trọng**, chứ không ép người dùng đọc chữ nhỏ hơn mong muốn.

Với fixture FieldNotes, hàng Android 360dp chỉ cho **136dp label space** trên mỗi nút, trong khi German Delete cần **188dp mặc định** hoặc **252dp khi font lớn**; chuyển hai buttons sang **Column** cho **304dp text space**. Trên iPhone 320pt, row chỉ cho **116pt**, trong khi German Delete ở Accessibility3 cần **226pt**; **VStack** tăng text space lên **264pt**, còn Accessibility5 cần **wrap** và chiều cao tự nhiên. Đây là **bài tính có giả định**, không phải tuyên bố đo từ điện thoại thực.

Phép tính chỉ là bước đầu. **Tác vụ Save/Delete phải đọc đủ, bấm được và làm đúng**, VoiceOver/TalkBack phải đưa focus tới hành động, thay locale/font không làm mất note offline hoặc trộn dữ liệu giữa tài khoản. Trong RC-01 giả định, **36 PASS, 5 FAIL, 4 BLOCKED, 3 NOT_RUN** nghĩa là **41/48 đã chạy và 36/41 PASS**, vẫn **NO-GO** vì critical actions bị clip/overlap và kiểm thử chưa đủ. RC-02 chỉ có thể được xem xét khi **có artifact mới và actual retest**.

Nguyên tắc xuyên suốt: **nội dung quan trọng được ưu tiên trước hình thức gọn gàng; người dùng chọn cỡ chữ, layout phải đáp ứng; dữ liệu nghiệp vụ không bị thay để sửa giao diện; và mọi quyết định phát hành phải dựa trên bằng chứng có thể kiểm lại**.














