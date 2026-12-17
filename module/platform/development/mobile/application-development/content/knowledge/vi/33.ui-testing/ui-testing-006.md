# Kiểm thử thay đổi cỡ chữ, dark mode và nhiều kích thước màn hình

> **Chương:** Kiểm thử giao diện  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; làm việc với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng.  
> **Phạm vi:** Thử khả năng thích ứng của UI khi người dùng tăng cỡ chữ, đổi giao diện sáng/tối, xoay thiết bị, thay kích thước **cửa sổ thực tế**, mở bàn phím, dùng màn hình gập hoặc nhiều cửa sổ. Bao gồm kiểm thử bố cục, nội dung, tương phản, thao tác và **không mất trạng thái** trên Jetpack Compose, Android Views, SwiftUI và UIKit.  
> **Lưu ý:** Các mẫu code, ảnh chụp dự kiến và case test trong bài là thiết kế học tập, **không phải bằng chứng đã chạy** trên thiết bị hay test runner. Kết quả thực tế phụ thuộc phiên bản OS, SDK, font, theme, accessibility settings và app build.

Trong ứng dụng **FieldNotes**, kỹ thuật viên nhập biên bản ở công trường. Bình thường trên điện thoại 390 điểm rộng, biểu mẫu có dòng **“Vị trí thiết bị”**, ô nhập, trạng thái **“Chưa đồng bộ”** và nút **“Lưu bản nháp”**. Khi người dùng tăng cỡ chữ hệ thống lên mức trợ năng, nhãn bị cắt và nút Lưu biến mất bên dưới bàn phím. Trên máy tính bảng chạy chia đôi màn hình, app vẫn dùng layout hai cột thiết kế cho màn hình rộng nên form chỉ còn một cột hẹp. Trong dark mode, biểu tượng cảnh báo có thể biến thành màu đen trên nền tối; một trạng thái được truyền chỉ bằng màu xanh/đỏ sẽ không rõ cho người dùng cần hỗ trợ thị giác.

Các lỗi này không nhất thiết là lỗi logic repository: **state có thể đúng nhưng người dùng không nhìn thấy hoặc không thao tác được**. Kiểm thử UI thích ứng cần đồng thời kiểm tra **hình học bố cục, khả năng đọc, khả năng tương tác, ý nghĩa màu sắc và bảo toàn dữ liệu**. Một screenshot không có khác biệt rõ không đủ chứng minh TalkBack/VoiceOver đọc được; một widget test thấy nút trong cây semantics cũng không chứng minh nút nhìn thấy và chạm được trên màn hình nhỏ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **font scale, display size, dynamic type, window size, resolution, density, orientation và viewport còn khả dụng**; tránh lấy kích thước thiết bị thay kích thước cửa sổ.
2. Định nghĩa các **bất biến chấp nhận** cho màn hình khi văn bản phóng to, theme đổi, bàn phím mở hoặc cửa sổ hẹp.
3. Kiểm thử Android **Jetpack Compose** và **Views/XML** với `sp`, layout constraints, font scaling, Material theme/dark mode, semantics và window size classes.
4. Kiểm thử iOS **SwiftUI/UIKit** với **Dynamic Type**, scalable fonts, semantic colors, dark appearance, size classes và multiwindow.
5. Xây test matrix theo tổ hợp font size × light/dark × window width × orientation × keyboard/locale/OS; lựa chọn rút gọn có lý do thay vì thử bừa.
6. Kết hợp **previews, component tests, screenshot/golden tests, UI automation, accessibility audits và manual device tests**, nêu đúng khả năng/chưa chứng minh của mỗi tầng.
7. Phát hiện **clipping, ellipsis sai, overflow, inaccessible scroll targets, overlapping controls, hidden focus, thấp tương phản, hardcoded màu** và tác dụng phụ khi giao diện được tái tạo.
8. Thiết kế **test hooks và fixture** để kiểm soát theme, font size, dữ liệu và kích thước mà không thay đổi cấu hình global của thiết bị ngoài ý muốn.
9. Tái hiện những trường hợp **Android foldable, iPad Split View/Stage Manager, rotation, edge-to-edge, system bars và keyboard insets**.
10. Hoàn thành bài thực hành FieldNotes cùng ma trận ca kiểm thử và checklist có evidence rõ ràng.

## 1. Hiểu đúng những thứ thực sự thay đổi trên thiết bị

### 1.1. “Màn hình nhỏ” không chỉ là điện thoại nhỏ

Một điện thoại có màn hình vật lý lớn vẫn có thể tạo **window rất hẹp** khi chạy multiwindow hoặc một thiết bị gập chuyển posture. Một tablet ở chế độ chia đôi có vùng hiển thị ứng dụng nhỏ hơn tablet toàn màn hình. Ngược lại, thiết bị có độ phân giải pixel thấp hơn nhưng **density scale khác** vẫn có vùng layout tính bằng dp/points lớn hơn.

~~~text
Physical device pixels
        |
        +--> OS density / display scale
        |
        +--> Window bounds of THIS application
                 |
                 +--> Safe system insets / cutouts / bars
                 +--> Keyboard / IME available area
                 +--> Content padding, navigation rail
                           |
                           v
                  Actual available layout space
~~~

**Nơi render thật là cửa sổ ứng dụng sau insets và constraints**, không phải nhãn “iPhone Pro Max”, “Pixel Tablet” hay chiều rộng màn hình từ spec nhà sản xuất.

### 1.2. Thuật ngữ cần phân biệt

| Yếu tố | Android | iOS | Vì sao phải test riêng? |
| --- | --- | --- | --- |
| **Font size** | Font scale hệ thống; `sp` và hệ thống text scaling. | Dynamic Type preferred content size category. | Text to lên, có thể xuống dòng. |
| **Display size / zoom** | Display size hoặc display scaling. | Display Zoom / display scale khi khả dụng. | Thay vùng layout và mật độ, khác font size. |
| **Density** | `dp`, `sp`, density buckets. | Points và screen scale. | Pixel ảnh không tương đương layout units. |
| **Window size** | Window bounds, width/height size class. | Window geometry, horizontal/vertical size class. | Multiwindow/foldable/split view làm cửa sổ thay đổi. |
| **Theme** | Light/dark; Material color scheme; dynamic color nếu hỗ trợ. | Light/dark `colorScheme`, semantic/dynamic colors. | Có thể lộ chữ/icon/ảnh thiếu tương phản. |
| **Orientation** | Portrait/landscape theo device/window policy. | Supported interface orientations, scene layout. | Thay diện tích hữu dụng và bố cục. |
| **Insets** | Status/navigation bars, display cutout, IME. | Safe area, keyboard, home indicator. | Nút quan trọng bị che dù layout có đủ width. |
| **Locale** | String resources, directionality, number formatting. | Localized strings, RTL environment, formats. | Text dài có thể bộc lộ lỗi chỉ khi font to. |

### 1.3. Font scaling không giống zoom toàn màn hình

Tăng `fontScale` có thể phóng to chữ nhưng không nhất thiết tăng mọi icon, padding hoặc chiều cao row theo cùng tỉ lệ. Trên các phiên bản Android mới, **non-linear font scaling** có thể làm cỡ chữ lớn và nhỏ tăng không cùng tỉ lệ; không dùng phép nhân thủ công `fontScale * sp` để dự đoán pixel hoặc giả mọi giá trị là tuyến tính. Trên iOS, Dynamic Type gắn với **text styles**, custom fonts và scalable metrics theo typography guidance.

Một test “TextStyle 16sp render đúng ở fontScale=1” chưa nói gì về `fontScale=2`, đặc biệt khi container dùng `height(48.dp)` cố định.

### 1.4. Text có thể tăng, nhưng nội dung không được biến mất

Một rule cần chọn rõ:

~~~text
At supported large text settings:
  informative labels must remain readable;
  essential controls must remain reachable;
  content can wrap or scroll when necessary;
  no accidental overlap between separate actions;
  user input and unsaved data must remain intact.
~~~

**Không yêu cầu tất cả nội dung phải vừa trong một viewport**. Khi font lớn, scroll là hợp lý nếu vẫn đọc/chạm được. Trọng tâm là **không mất thông tin và không khóa thao tác**.

### 1.5. Kích thước chạm và kích thước chữ khác nhau

Nút có nhãn rõ nhưng vùng chạm quá nhỏ vẫn khó dùng. Android thường hướng tới vùng tương tác tối thiểu khoảng **48×48 dp**; Apple HIG thường dùng mục tiêu chạm khoảng **44×44 pt**. Đây là **hướng dẫn thiết kế nền tảng**, không phép đổi dp ↔ pt hoặc khẳng định tất cả control đều có cùng dimension tuyệt đối. Với component nhỏ về mặt thị giác, có thể mở rộng hit target độc lập nếu bố cục cho phép.

### 1.6. Hai câu hỏi trước mỗi test

1. **Có gì biến đổi?** Cỡ chữ, hệ màu, cửa sổ, orientation, keyboard, locale, density, OS theme schedule?
2. **Điều gì phải bất biến?** Người dùng vẫn thấy đủ nội dung, tới được nút, không chạm nhầm, không mất draft, không lộ dữ liệu, không chạy hai lần một mutation và accessibility semantics vẫn đúng.

Một test chỉ thay font nhưng không định nghĩa outcome muốn bảo vệ sẽ dễ trở thành “đã xem thấy ổn” chủ quan.

## 2. Xây tiêu chí chấp nhận và xác định oracle kiểm thử

### 2.1. Đặt bất biến cho FieldNotes

**U-I01 —** Nhãn có ý nghĩa (vị trí, người kiểm tra, trạng thái đồng bộ) **không mất nội dung quan trọng** khi font được phóng to.  
**U-I02 —** Người dùng có thể đến và kích hoạt **Lưu bản nháp** khi bàn phím mở, kể cả trên cửa sổ hẹp.  
**U-I03 —** Không có hai controls tương tác độc lập **chồng vùng chạm** hoặc che nhau khi text wrap.  
**U-I04 —** Khi system/app dark mode đổi, chữ/icon/status vẫn có đủ tương phản theo tiêu chí sản phẩm.  
**U-I05 —** Lỗi, thành công, pending không dựa **chỉ vào màu**; có text/icon/semantics khác biệt.  
**U-I06 —** Khi đổi kích thước window/rotation, draft chưa lưu và selection được giữ theo lifecycle policy.  
**U-I07 —** Responsive layout dựa vào **available width**, không suy tablet luôn >= một chiều rộng cố định.  
**U-I08 —** UI dưới TalkBack/VoiceOver có label, role, state và thứ tự đọc hợp lý ở cỡ chữ lớn.  
**U-I09 —** UI test không vô tình nhấn nút thanh toán/xóa gửi network thật; dùng fixture/test backend đúng mục đích.  
**U-I10 —** Keyboard, system bars và display cutouts không che controls bắt buộc; nếu cần, UI scroll đến control.  
**U-I11 —** Dark mode không làm ảnh/logo/trạng thái hệ thống bị đảo màu không chủ ý.  
**U-I12 —** Test reports có device/window/font/theme/locale/OS/build và evidence; screenshots đơn lẻ không chứng minh mọi accessibility requirement.

### 2.2. Tiêu chí pass nên đo hoặc quan sát được

| Lỗi | Oracle kiểm thử phù hợp | Vì sao |
| --- | --- | --- |
| Text bị cắt mất chữ quan trọng | Screenshot + accessibility tree + đọc nội dung thực | Semantics có full text **không đồng nghĩa mắt nhìn đủ**. |
| Nút ngoài viewport | UI automation scroll/tap + kiểm tra visible/hittable | Node tồn tại không có nghĩa bấm được. |
| Row tràn chiều ngang | Layout assertion/screenshot các width | Chỉ xét size window thực mới bắt overflow. |
| Text/icon quá tối | Contrast audit trên **màu render thực** + manual/visual review | Token color có thể đổi bởi overlay/opacity/dynamic color. |
| Thông tin chỉ bằng màu | Semantics/label + kiểm tra bằng mắt/assistive tech | Screenshot grayscale hỗ trợ nhưng không thay semantics. |
| Mất draft khi đổi theme/orientation | State/repository assertion sau configuration change | Screenshot không xác nhận persistence. |
| Theme color rò sang system bars | Real-device UI + screenshot areas | Preview không nhất thiết render system bars. |
| Focus bị che khi keyboard mở | IME/keyboard UI test, scroll-to-field | Mock viewport không thay IME thực. |

### 2.3. Vì sao không có một “screenshot PASS” đa năng?

Một ảnh chụp có thể **khác ảnh chuẩn** chỉ vì font rendering, OS version, antialiasing, động tác cursor blink hoặc nội dung thời gian. Ngược lại, nó có thể **trông giống ảnh chuẩn** khi accessibility label của nút đã mất. Cần phân tầng:

~~~text
Pure/component checks:  state + semantics + constraints
Screenshot/golden:       pixels/appearance for controlled environment
UI automation:           user reachability and interaction
Accessibility audit:     labels/roles/contrast/reading order
Real device review:      OS system UI, keyboard, foldables, TalkBack/VoiceOver
~~~

### 2.4. Tiêu chí không nên dùng làm bằng chứng duy nhất

- “Không crash” không chứng minh layout không cắt.
- “Nút tồn tại trong tree” không chứng minh người dùng chạm tới.
- “Ảnh màu sáng khác ảnh tối” không chứng minh text tương phản.
- “Preview width 320 chạy” không chứng minh split-screen/foldable thật.
- “Lưu draft local unit test xanh” không chứng minh data sống qua Activity/process restore.
- “Đã kiểm thử một điện thoại” không chứng minh mọi window width.

### 2.5. Đặt test ID, không trộn phạm vi

~~~text
Case: U-TXT-01
Layer: Android Compose component test
FontScale: large test override (exact value recorded)
Theme: Dark
Window: compact width fixture
Action: open report form, scroll, tap Save Draft
Expected: full label accessible, Save reachable, one save intent
Actual: ...
Evidence: semantics + screenshot + action trace
Result: PASS / FAIL / NOT RUN
~~~

**Actual phải đến từ công cụ đã chạy**. Các ví dụ trong bài chưa chạy nên không được đánh PASS chỉ vì expected đã được viết.

### 2.6. Kiểm soát fixture và quyền dữ liệu

Với UI tests, dùng **report giả, tài khoản giả và test backend có xác thực**; tránh vô tình chụp màn hình chứa tên/địa chỉ/vị trí thực. Test chế độ sáng/tối không nên gọi API để tạo thêm biên bản; lưu draft phải dùng ID idempotent và test cleanup. Fixtures ổn định giúp ảnh/screenshot có giá trị so sánh.

## 3. Android: typography và cỡ chữ trong Jetpack Compose

### 3.1. `sp` và dynamic Material typography

Trong Compose, `Text` và `MaterialTheme.typography` thường dùng đơn vị `sp` cho font size. Dùng style có ngữ nghĩa (body/title/label), tránh cố dùng `dp` làm đơn vị font và tránh tự nhân `fontScale` lần nữa khi hệ thống đã scale.

~~~kotlin
@Composable
fun ReportHeader(
    title: String,
    syncStatus: String
) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge
        )
        Text(
            text = syncStatus,
            style = MaterialTheme.typography.bodyMedium
        )
    }
}
~~~

Đoạn mã giả định imports Compose Material3 và layout primitives đã có. Để kiểm thử, thử tiêu đề dài, Unicode, font lớn, width hẹp và dark mode. **Đừng đặt `height(48.dp)` cố định quanh hai Text** rồi đòi mọi cỡ chữ vẫn hiện.

### 3.2. Fixed height có thể làm text bị cắt

Anti-pattern:

~~~kotlin
Row(
    modifier = Modifier
        .fillMaxWidth()
        .height(48.dp)
) {
    Text(
        text = "Vị trí thiết bị đang được kiểm tra",
        style = MaterialTheme.typography.bodyLarge
    )
}
~~~

Khi font lớn và chuỗi xuống dòng, chiều cao 48 dp có thể không đủ. Thay vào đó, dùng **content-driven height**, `heightIn(min = ...)` khi phù hợp và padding/scroll:

~~~kotlin
Row(
    modifier = Modifier
        .fillMaxWidth()
        .heightIn(min = 48.dp)
        .padding(vertical = 8.dp),
    verticalAlignment = Alignment.CenterVertically
) {
    Text(
        text = "Vị trí thiết bị đang được kiểm tra",
        style = MaterialTheme.typography.bodyLarge
    )
}
~~~

**`heightIn(min=...)` không tự giải quyết mọi constraint từ parent**; nếu parent cũng fixed height, text vẫn có thể cắt. Test toàn cây layout, không chỉ component.

### 3.3. `maxLines` và ellipsis phải có chủ đích

~~~kotlin
Text(
    text = reportTitle,
    maxLines = 1,
    overflow = TextOverflow.Ellipsis
)
~~~

Một tiêu đề trong danh sách có thể được rút gọn để giữ mật độ thông tin nếu **người dùng có đường xem đầy đủ** (trang detail, tooltip phù hợp, accessibility label). Nhưng mô tả lỗi, số tiền, tình trạng đồng bộ, hướng dẫn an toàn, điều khoản hoặc trường bắt buộc **không nên bị cắt mà không có cách xem toàn bộ**. Tăng cỡ chữ có thể khiến ellipsis xuất hiện sớm hơn dự đoán.

### 3.4. Text wrap cần đủ vùng theo chiều ngang

Trong `Row`, một `Text` dài có thể chiếm toàn bộ chiều ngang khiến `IconButton` mất chỗ. Với cấu trúc có hai vùng, thử `Modifier.weight(1f)` và thiết kế responsive:

~~~kotlin
Row(
    modifier = Modifier.fillMaxWidth(),
    verticalAlignment = Alignment.CenterVertically
) {
    Text(
        text = reportTitle,
        modifier = Modifier.weight(1f),
        style = MaterialTheme.typography.bodyLarge
    )
    IconButton(
        onClick = onOpenDetails,
        modifier = Modifier.semantics {
            contentDescription = "Mở chi tiết biên bản"
        }
    ) {
        Icon(
            imageVector = Icons.Default.ChevronRight,
            contentDescription = null
        )
    }
}
~~~

**Minh họa, chưa build/test**. Content description nên đặt đúng ở semantic node tương tác, tránh tạo hai announcements trùng cho button và icon. `weight` giúp cấp constraint hợp lý cho text nhưng không tự đáp ứng mọi văn bản dài hoặc mọi phương thức nhập.

### 3.5. Thử mức font lớn thực tế

Nên phủ ít nhất:

1. Font size mặc định thiết bị/test profile.
2. Font lớn trung gian (ví dụ test override `1.3f` nếu công cụ dùng multiplier).
3. Font trợ năng lớn (ví dụ test override `2f`, nếu được nền tảng hỗ trợ).
4. Giá trị **lớn nhất có sẵn ở Settings của thiết bị/OS đang test**.

**Ví dụ multiplier không là lời hứa rằng mọi OS cung cấp các mốc 1.3 hoặc 2.0 giống nhau**, và non-linear Android scaling khiến pixel sizes không đơn giản tỷ lệ.

### 3.6. Font scaling và icon scaling

Icon có thể giữ kích thước dp trong khi text tăng; đôi khi cần nới khoảng cách hoặc icon theo `sp`/typography metrics. Đừng nhân tất cả icon theo fontScale không kiểm soát, vì có thể tạo overlap. Test **icon-to-text alignment, hit target, baseline, truncation**, nhất là khi có status dot/checkbox.

### 3.7. TextField, hint và validation message

Một trường có thể gồm label, placeholder, value, supporting text và error. Khi cỡ chữ lớn:

- Label không che ký tự user đang nhập.
- Error message không đè lên field kế tiếp.
- Placeholder không là nhãn duy nhất có thể biến mất.
- Focused field có thể scroll vào vùng thấy được khi bàn phím mở.
- Bàn phím không che nút cần dùng nếu không có scrolling.
- Trạng thái bắt buộc không được biểu diễn chỉ bằng dấu sao màu đỏ.

**Một preview đẹp khi keyboard đóng không chứng minh trường vẫn sửa được khi keyboard mở**.

### 3.8. CompositionLocal density chỉ là test hook cục bộ

Trong component test, có thể override `LocalDensity` để tạo layout/font scale có kiểm soát. Tuy nhiên override này **không mô phỏng đầy đủ hệ thống**: Android non-linear scaling, IME, system bars, app configuration changes và font settings của OS phải được test bằng thiết bị/instrumentation khi cần.

### 3.9. Thử ngôn ngữ và số dài

Với tiếng Việt: “Đã lưu trên thiết bị, đang chờ đồng bộ” dài hơn “Saved”. Tiếng Đức có compound words, tiếng Ả Rập/Do Thái có RTL, các locale dùng number/date formatting khác. **Một screen vừa với tiếng Anh không đảm bảo vừa khi font lớn và locale khác**. Test cả chuỗi dài/không có dấu cách và kí tự kết hợp.

### 3.10. Định nghĩa PASS cho typography Compose

Một case chỉ PASS khi **text quan trọng nhìn/đọc được hoặc có đường truy cập đầy đủ**, controls reachable, focus đúng, không chồng/chạm nhầm, semantics hợp lý, rows/draft không đổi sau layout resize; chỉ check `Text` composable tồn tại là chưa đủ.

## 4. Android Views/XML: sp, TextView và bố cục tương thích font lớn

### 4.1. Không chỉ Compose mới cần kiểm thử

Một ứng dụng có thể kết hợp **XML Views, RecyclerView, Fragments** và Compose. Lỗi cắt text thường đến từ view truyền thống: `TextView` cố định chiều cao, `ConstraintLayout` ràng buộc chưa đúng hoặc `RecyclerView.ViewHolder` tái sử dụng kích thước không hợp lệ. Bộ test phải phủ **màn hình thật đang sử dụng**, không bỏ qua Views vì nhóm đã chọn Compose cho feature mới.

### 4.2. TextView với sp và wrap_content

~~~xml
<TextView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/reportTitle"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:paddingVertical="8dp"
    android:textSize="18sp"
    android:text="@string/report_title_sample" />
~~~

`18sp` tôn trọng font scaling hơn một giá trị pixel cố định; `wrap_content` cho text thêm chiều cao. Tuy nhiên parent `ConstraintLayout`, `LinearLayout`, `RecyclerView` và window insets vẫn cần constraints đúng.

### 4.3. Không hardcode chiều cao của row có nhiều text

Anti-pattern:

~~~xml
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="52dp"
    android:orientation="vertical">
    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="20sp"
        android:text="@string/report_title_sample" />
    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:textSize="14sp"
        android:text="@string/sync_status_pending" />
</LinearLayout>
~~~

Hai text có thể vượt 52 dp tại accessibility font size. Dùng `wrap_content` và `minHeight` cho row khi UX cho phép, kết hợp scroll container. Chú ý **`minHeight` không ép parent tự scroll hoặc bỏ một constraint khác**.

### 4.4. `includeFontPadding`, lineSpacing và baseline

Android TextView có font metrics/ascent/descent/leading; việc cố loại font padding hoặc ép line height có thể làm dấu tiếng Việt (huyền/hỏi/ngã) trông bị sát/cắt khi font lớn. Test:

- Dấu tiếng Việt trên dòng đầu và cuối.
- Hai dòng khác font weight/size trong cùng row.
- Text style fallback khi thiếu glyph.
- Descenders, emoji và Unicode combining characters.
- Text baseline với icon, switch, checkbox.

Đừng sửa lỗi bằng cách `setTextSize(..., COMPLEX_UNIT_PX, ...)` để giữ chữ nhỏ hơn cài đặt hệ thống.

### 4.5. ConstraintLayout khi text dài

Trong `ConstraintLayout`, một label cần co giãn giữa icon và trailing action. Kiểm tra match constraints và min/max constraints phù hợp, không dùng width cố định và vị trí tuyệt đối từ design mockup. Nếu text vẫn dài quá, cho wrap nhiều dòng hoặc chuyển các actions xuống dưới theo breakpoint thay vì che label.

### 4.6. RecyclerView có thể chứa cell chiều cao biến đổi

Test:

1. Dữ liệu ngắn và dài trộn lẫn.
2. FontScale lớn với row tái sử dụng ở scroll positions khác nhau.
3. RecyclerView scroll tới row cuối.
4. Focus và accessibility traversal sau bind lại ViewHolder.
5. Item animations không làm text chồng và layout jumps khó đọc.
6. Row action vẫn có hit target hợp lý.

`notifyDataSetChanged` hoặc diffing có thể làm row height thay đổi; phải thử khi data updates trong lúc font scale lớn.

### 4.7. Màn hình XML có thể không tự nhận theme/font update đúng

Với AppCompat/Activity cấu hình day-night, thay đổi `uiMode` có thể dẫn tới recreation; fontScale/configuration changes có thể yêu cầu layout pass/recreation tùy implementation. Nếu app tự xử lý `configChanges`, cần đảm bảo resource/drawable/typography được nạp lại đúng — **không nên giữ toàn bộ configuration tự xử lý chỉ để tránh recreation**.

### 4.8. Espresso/UIAutomator làm được gì?

Espresso có thể check `withId`, `isDisplayed`, click/scroll trong View hierarchy; UIAutomator có thể tương tác với phần hệ thống. Tuy nhiên:

- `isDisplayed` chưa chứng minh toàn bộ nội dung TextView không bị ellipsize.
- Element có thể hiển thị nhưng bị keyboard hoặc overlay che trong thời điểm khác.
- Scroll reachability cần hành động thực.
- Test thay **system font settings** có thể ảnh hưởng cả device; restore trong teardown hoặc dùng dedicated profile.

Kết hợp screenshot/semantics/accessibility validation để có oracle đầy đủ.

### 4.9. So sánh Compose và Views không dùng chung giả thiết đo pixel

Compose preview/rendering và Android Views có semantics/layout pipeline khác nhau. Một snapshot Compose không tự chứng minh screen XML; typography có thể áp theme styles khác. Hãy test theo **component thực**, dù toàn app thống nhất design tokens.

### 4.10. Bài kiểm tra nhanh cho Views

Trong chế độ large text + dark + landscape, mở list, scroll đến row cuối, vào detail, sửa trường, mở bàn phím và nhấn Lưu. Kiểm tra không cắt label/error, không che nút, không trùng action và không mất draft khi Activity recreated; cần chạy trên app Views thực, không chỉ đọc layout XML.

## 5. Android: dark mode, semantic colors và dynamic color

### 5.1. Dark mode không phải đảo màu ảnh chụp

Material Design sử dụng **color roles** như surface, onSurface, primary, onPrimary, error, onError và outlines. Khi theme đổi, thành phần nên dùng role màu tương ứng thay vì tự chỉ định `Color.Black`/`Color.White` trên mọi nền.

~~~kotlin
@Composable
fun SyncStatus(
    message: String,
    isError: Boolean
) {
    val scheme = MaterialTheme.colorScheme
    Text(
        text = message,
        color = if (isError) scheme.error else scheme.onSurface,
        style = MaterialTheme.typography.bodyMedium
    )
}
~~~

`scheme.error` trên `scheme.surface` có thể có contrast khác với `scheme.onError` trên `scheme.error`; **màu nào đặt lên nền nào mới quyết định tương phản**. Test cả color pairs thực tế, text disabled/placeholder, translucent overlays và elevated surfaces.

### 5.2. Lấy theme hệ thống trong Compose

~~~kotlin
@Composable
fun FieldNotesTheme(
    forceDark: Boolean? = null,
    content: @Composable () -> Unit
) {
    val dark = forceDark ?: isSystemInDarkTheme()
    val colors = if (dark) darkColorScheme() else lightColorScheme()
    MaterialTheme(colorScheme = colors, content = content)
}
~~~

Đây là **test-friendly skeleton**; production dùng bộ color tokens thiết kế của ứng dụng, có thể dùng dynamic color trên Android 12+ nếu product chọn. `darkColorScheme()`/ `lightColorScheme()` không có custom palette ở ví dụ. `forceDark` là **override dành cho test/preview**, không tự biến nó thành cài đặt production toàn cục.

### 5.3. Light/dark từ OS, app setting và schedule

App có thể có ba chế độ **Follow System / Light / Dark**. Ma trận cần kiểm:

~~~text
App preference = FOLLOW_SYSTEM, OS Light -> Light UI
App preference = FOLLOW_SYSTEM, OS Dark  -> Dark UI
App preference = FORCE_LIGHT, OS Dark    -> Light UI if supported
App preference = FORCE_DARK, OS Light    -> Dark UI if supported
~~~

Nếu app không cung cấp override, chỉ test Follow System. Nếu có lịch tự đổi theme, thử **OS thay đổi khi form đang soạn**, không làm mất draft hoặc tạo request lưu hai lần.

### 5.4. Dynamic color và Monet palette có thể đổi sắc

Android 12 trở lên có dynamic color theo wallpaper/system khi app opt-in. Test:

- Các background/foreground role vẫn đủ tương phản trên hai/tối palette.
- Màu error không bị nhầm với action success.
- Chart/heatmap có pattern/label hỗ trợ màu.
- Logo/ảnh không mất đường nét vì foreground/background.
- Theme switch cùng dynamic color không tạo một frame màu sai khó đọc.

**Một golden screenshot với một wallpaper màu xanh không chứng minh mọi dynamic palette**. Có thể dùng fixed palette trong screenshot tests để ổn định, đồng thời test thiết bị với một vài palette thực.

### 5.5. Hardcoded màu và ảnh có nền trong suốt

Anti-pattern:

~~~kotlin
Text(text = "Chưa đồng bộ", color = Color.DarkGray)
~~~

Trong dark surface, chữ có thể khó đọc. Dùng semantic role; nếu trạng thái Pending phải phân biệt cả **text và icon**, không dùng một chấm vàng không label. Ảnh logo PNG nền trong suốt cũng có thể biến mất trên background tối; thử logo phiên bản light/dark hoặc asset thích nghi.

### 5.6. Disabled controls và placeholders

Text disabled có thể được tạo bằng alpha/opacity; ảnh kiểm tra cảm tính dễ bỏ sót contrast thấp. Đừng dùng trạng thái disabled như một cách duy nhất truyền nguyên nhân lỗi: người dùng vẫn cần biết **vì sao không bấm được** và làm sao khôi phục. Test semantic state/description và màu thực sau alpha compositing.

### 5.7. System bars và edge-to-edge

Android edge-to-edge có thể cho nội dung vẽ dưới status/navigation bars. Dark mode cần xử lý:

- Icon status bar dark/light phù hợp nền thực.
- Navigation bar background/scrim và contrast.
- Content tránh/áp insets theo layout policy.
- Dialog/bottom sheet không chồng gesture navigation area.
- Chuyển theme khi đang ở màn hình form không làm thay height/scroll bất ngờ.

**Screenshot chỉ trong Compose node không thấy hết system bars**, nên cần device screenshot.

### 5.8. Native dialogs, WebView và mixed themes

Một màn hình có Compose + `Dialog` + WebView có thể mỗi phần dùng theme khác:

- Android platform dialog có nền sáng khi app đang tối.
- Web content có CSS light-only, tạo chữ đen trên nền trắng sáng lóa.
- Custom toolbar action dùng màu foreground sai.
- System picker/permission dialog do OS quản lý, không được force-color tùy ý.

Test interaction xuyên ranh giới: mở dialog, chọn file, quay lại form và đổi theme; state không được reset nếu UX yêu cầu.

### 5.9. Kiểm thử theme change không tạo side effect nghiệp vụ

~~~text
Given draft D-17 has unsaved title "Máy bơm số 2".
When OS toggles Light -> Dark -> Light,
Then:
  title remains unchanged,
  no new SaveDraft command is emitted,
  color roles update,
  focus/scroll preserved according to app policy.
~~~

Compose recomposition do theme là bình thường; **repository mutation trong composable body** là lỗi cần bắt bằng fake/spies.

### 5.10. Android dark mode PASS là gì?

Không phải “ứng dụng có màu tối”; phải chứng minh mọi nội dung **đọc được, thao tác được, status có ý nghĩa độc lập màu, dialogs/system bars phù hợp**, và việc chuyển theme không làm mất hoặc nhân dữ liệu.

## 6. Android: responsive window size, foldables, orientation và insets

### 6.1. Thiết kế theo cửa sổ, không gắn nhãn thiết bị

Compose/Android adaptive layouts thường dùng **WindowSizeClass** hoặc width constraints để chuyển bố cục. Một ví dụ hướng thiết kế:

~~~text
Compact available width:
  single-column form, bottom navigation (when appropriate)

Medium width:
  form + contextual detail, or navigation rail

Expanded width:
  multi-pane list/detail with adequate minimum column widths
~~~

Đây là **gợi ý layout**, không là kích thước cố định. Nếu người dùng chọn Display size lớn, cửa sổ của tablet trong split-screen có thể trở thành compact. **Không tự tính breakpoint chỉ từ screenWidthDp toàn thiết bị** khi app có thể resize.

### 6.2. WindowSizeClass không đủ để suy chính xác mọi điều kiện

Window size class diễn tả **kích thước hiện thời của cửa sổ** theo các nhóm, nhưng đôi khi cần constraints cụ thể của component. Material guidance thường nhắc các nhóm compact/medium/expanded; hệ thống adaptive APIs có thể tiến triển theo phiên bản thư viện. Test phải **ghi width dp thực, layout branch và OS/toolkit version**, không mặc định mọi thiết bị “tablet” dùng expanded.

### 6.3. Responsive Compose với `BoxWithConstraints`

~~~kotlin
@Composable
fun AdaptiveReportPane(
    reportForm: @Composable () -> Unit,
    preview: @Composable () -> Unit
) {
    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        if (maxWidth < 600.dp) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
            ) {
                reportForm()
                preview()
            }
        } else {
            Row(modifier = Modifier.fillMaxSize()) {
                Box(modifier = Modifier.weight(1f)) { reportForm() }
                Box(modifier = Modifier.weight(1f)) { preview() }
            }
        }
    }
}
~~~

**Minh họa chưa chạy**, điểm gãy `600.dp` là quyết định UX giả định, không một quy định chung của hệ điều hành. Cần kiểm tra parent constraints/safe insets; khi height nhỏ trong expanded width, **hai panes cũng cần scroll riêng**. Nếu `reportForm()` vốn chứa `LazyColumn`/scrollable container, không lồng thêm verticalScroll tùy tiện vì có thể tạo nested-scroll hoặc unbounded constraints lỗi. Thiết kế cần một scroll owner rõ cho từng nhánh.

### 6.4. Thử ngay quanh breakpoint

Không chỉ 320dp và 840dp:

~~~text
Width 599dp -> compact branch
Width 600dp -> expanded branch (per example's condition)
Width 601dp -> expanded branch
~~~

Test tại **breakpoint − 1, breakpoint, breakpoint + 1** để phát hiện jump layout, mất selection hoặc crash khi constraints chuyển. Ví dụ numeric chỉ thuộc ví dụ `600.dp` trên; dự án thật có thể dùng WindowSizeClass API khác.

### 6.5. Nhiều size cùng font lớn

Một form ở 320dp/f=1 có thể hoạt động nhưng **320dp/f=2** bị cut; expanded width/f=2 có thể phát sinh overflow vì hai panes không đủ min width. Không chỉ test từng biến riêng, phải có một tập **pairwise/interaction** giữa font size, width, dark mode và keyboard.

### 6.6. Foldable posture và hinge

Thiết bị gập có thể cung cấp layout features như separating hinge/folding region, posture flat/half-open. Thiết kế:

- Không đặt nút quan trọng lên hinge không tương tác.
- Không dùng một pane liên tục cắt qua khu vực gập khi posture tách khu vực sử dụng.
- Khi fold/unfold, giữ user input, selection, scroll state theo policy.
- Layout thông tin không đè system bars/rounded corners/cutouts.
- Không kết luận từ preview tablet rằng foldable được hỗ trợ.

Có thể dùng Jetpack WindowManager/window layout information và emulator hỗ trợ folding states; **tên API và behavior cần khớp version thư viện**.

### 6.7. Orientation và chiều cao hữu dụng

Landscape có thể làm chiều cao nhỏ hơn nhiều dù chiều ngang rộng. Khi bàn phím mở, viewport càng hẹp theo trục dọc. Kiểm tra:

- Toàn bộ field và nút Save truy cập qua scroll.
- Sticky bottom action không bị IME/gesture bar che.
- Toolbar, banner và keyboard không chiếm hết khu vực form.
- Dialog/action sheet không bị đẩy ra ngoài cửa sổ.
- Trường hiện tại được scroll vào vùng thấy khi focus.

**Một breakpoint theo width không giải quyết mọi height constraints**.

### 6.8. `WindowInsets` và IME

Compose có các công cụ như `imePadding()`, `navigationBarsPadding()`, `safeDrawingPadding()` tùy kiến trúc edge-to-edge; cần chọn **một hệ phân bổ insets nhất quán**, tránh cộng padding đôi do Scaffold/parent đã consume insets. Test trên:

- Gesture navigation và 3-button navigation nếu ứng dụng hỗ trợ.
- Cutout/notch, system bar transparency.
- Keyboard mở/đóng và hardware keyboard.
- Bottom sheet, modal dialog và floating action button.
- Android OS versions có edge-to-edge policy khác nhau.

### 6.9. Multiwindow resize có thể không gây activity recreate giống rotation

Ứng dụng có thể nhận configuration/window changes theo cơ chế khác nhau tùy OS và manifest. Không dựa vào việc Activity “chắc chắn bị tạo lại” để update layout; **adaptive composables phải phản ứng với current constraints**. Test resize liên tục với draft đang nhập.

### 6.10. Không mất state khi đổi layout branch

~~~text
Given user edits D-17, cursor at end, no save yet.
When window changes compact -> expanded -> compact,
Then:
  draft text remains identical,
  no Save request triggered solely by resizing,
  focus/selection restoration follows documented UX,
  list/detail identity stays on D-17.
~~~

Với state holder scoped đúng và `rememberSaveable` khi phù hợp, UI có thể giữ transient state, nhưng **không coi nó là durable storage sau process death**. Test cả rotation/recreation và OS kill riêng.

## 7. Android: Compose Preview và UI automation cho cỡ chữ/theme/window

### 7.1. Preview là bản thử thiết kế, không phải test end-to-end

Compose `@Preview` có thể cung cấp `widthDp`, `heightDp`, `fontScale`, `uiMode` để quan sát component trong môi trường mô phỏng. Ví dụ:

~~~kotlin
import android.content.res.Configuration
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(
    name = "Compact large text dark",
    widthDp = 320,
    heightDp = 640,
    fontScale = 2f,
    uiMode = Configuration.UI_MODE_NIGHT_YES
)
@Composable
fun ReportHeaderCompactDarkPreview() {
    MaterialTheme {
        ReportHeader(
            title = "Kiểm tra trạm bơm có lịch bảo trì dài",
            syncStatus = "Chưa đồng bộ với máy chủ"
        )
    }
}
~~~

**Chú ý:** `MaterialTheme` mặc định trong preview chưa chắc dùng custom dark palette của app; nên bọc bằng `FieldNotesTheme(forceDark = true)` hoặc actual app theme để kiểm tra đúng colors. `fontScale`/width trong Preview không mô phỏng đầy đủ system IME, TalkBack, non-linear font scaling và device window transitions.

### 7.2. Tạo các preview có chủ đích

Không cần sinh mọi tổ hợp `fontScale × window × theme` vào hàng trăm previews. Ưu tiên:

- Compact, font thường, light: baseline.
- Compact, font trợ năng lớn, dark: nguy cơ overflow/contrast cao.
- Medium, font lớn, light: transition layout.
- Expanded, font lớn, dark: nhiều panes và card.
- Hướng ngang/viewport thấp: nút cố định dễ che.
- Locale dài/RTL: test với fixture riêng khi app hỗ trợ.

Sau đó chọn một số tổ hợp có rủi ro khác chạy instrumented/device.

### 7.3. UI automation dùng semantics test tags đúng chỗ

~~~kotlin
@Composable
fun SaveDraftAction(
    onSave: () -> Unit
) {
    Button(
        onClick = onSave,
        modifier = Modifier.testTag("save-draft")
    ) {
        Text("Lưu bản nháp")
    }
}
~~~

`Modifier.testTag` giúp UI test tìm node ổn định hơn so exact text khi thay locale. Tuy nhiên **test tags không thay accessibility label**, và việc `onNodeWithTag` tìm thấy node không chứng minh visually readable/onscreen/hittable.

### 7.4. Compose instrumentation test: nội dung và click

~~~kotlin
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class SaveDraftUiTest {
    @get:Rule val rule = createComposeRule()

    @Test
    fun saveButtonIsReachableAndActionRunsOnce() {
        var saves = 0
        rule.setContent {
            FieldNotesTheme(forceDark = true) {
                SaveDraftAction(onSave = { saves++ })
            }
        }
        rule.onNodeWithTag("save-draft")
            .assertIsDisplayed()
            .performClick()
        rule.runOnIdle { assertEquals(1, saves) }
    }
}
~~~

Test này chỉ cho thấy **một Button demo được hiển thị và click** trong Compose test environment. Nó **chưa** kiểm tra form hoàn chỉnh, fontScale lớn hay keyboard. Muốn chứng minh window/font combo, phải áp override thật trong `setContent`/thiết bị rồi assert tương ứng; không đặt tên test “2x font PASS” khi font vẫn mặc định.

### 7.5. Override LocalDensity cho component test

~~~kotlin
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density

@Test
fun largeFontCompositionStillAllowsSave() {
    var saves = 0
    rule.setContent {
        CompositionLocalProvider(
            LocalDensity provides Density(
                density = 1f,
                fontScale = 2f
            )
        ) {
            FieldNotesTheme(forceDark = true) {
                SaveDraftAction(onSave = { saves++ })
            }
        }
    }
    rule.onNodeWithTag("save-draft")
        .assertIsDisplayed()
        .performClick()
    rule.runOnIdle { assertEquals(1, saves) }
}
~~~

Đây là **method trong class có Compose test rule** ở trên, không phải file hoàn chỉnh tự chạy độc lập. Override `Density` cục bộ giúp tạo **một simulation có kiểm soát**, nhưng **không tương đương user tăng font trong Android Settings trên mọi OS**, nhất là non-linear scaling, resource configuration và system components. Không dùng test này thay device test.

### 7.6. Test width bằng container constraints

~~~kotlin
@Composable
fun WidthConstrainedForm(
    content: @Composable () -> Unit
) {
    Box(Modifier.width(320.dp)) {
        content()
    }
}
~~~

Tạo test render form dưới constraint 320 dp và font lớn; nếu parent thật từ Compose test rule cấp không đủ height, UI phải có scrolling. Một `Box.width(320.dp)` **chỉ thay constraint của component**, không thay Android WindowMetrics, gesture navigation area hoặc orientation.

### 7.7. Test khi phần tử nằm ngoài viewport

Đối với `LazyColumn`, dùng `performScrollToNode` hoặc scroll actions phù hợp với semantics của container; đối với `Column.verticalScroll`, bảo đảm scroll owner có semantics. Một test nên:

~~~text
At compact width and large font:
  screen opens with first field visible;
  user scrolls to Save Draft;
  Save Draft becomes displayed/hittable;
  user taps Save once;
  repository spy sees one SaveDraft intent.
~~~

**Nếu nút cần scroll để thấy, không coi đó là FAIL tự động**. FAIL khi không thể truy cập hoặc tương tác sau scrolling hợp lý.

### 7.8. Semantics assertions chưa kiểm tra pixel clipping

Compose test `assertTextEquals` hoặc `onNodeWithText` có thể tìm toàn bộ text **dù chữ bị cắt ở viewport** vì semantics chứa string đầy đủ. Vì vậy với chuỗi quan trọng:

1. Assert semantic content.
2. Inspect screenshot/render under requested constraints.
3. Scroll thực và thử tương tác.
4. Nếu cần, đo TextLayoutResult/layout bounds bằng test hooks phù hợp, không coi semantics-only là proof.

### 7.9. Thử theme switching trong test

~~~text
Given unsaved draft D-17 with text X.
Toggle test theme Light -> Dark (state parameter).
Assert:
  content remains X;
  SaveDraftAction exists and is reachable;
  no save command was emitted;
  foreground/background roles update.
~~~

Nếu app config dùng Android `uiMode` làm Activity recreation, có **thêm** instrumentation test thay configuration/theme thật. Toggle một Boolean trong Compose test chứng minh recomposition path, không chứng minh OS-wide day/night switch.

### 7.10. Tránh flakiness

Không dùng arbitrary `Thread.sleep` để chờ animation/nền. Compose testing có synchronization với idling resources đối với nhiều Compose tasks, nhưng network/DB/WorkManager thật vẫn cần fake, idling integration hoặc bounded wait. Ảnh chụp nên chờ UI ổn định: disable animations khi test cần, fix time/locale/data, tránh blinking cursor và random loading skeleton.

## 8. Android: screenshot/golden tests, contrast và giới hạn tự động hóa

### 8.1. Snapshot/golden là gì?

Một golden test render UI với fixture cụ thể, lưu ảnh chuẩn và so ảnh ở lần chạy sau:

~~~text
Fixture:
  Screen = ReportForm
  Window = 320dp x 640dp
  Font scale = large override
  Theme = dark
  Locale = vi-VN
  Data = stable R-101, draft D-17

Render -> image
Compare with approved baseline
Review differences / accessibility checks
~~~

Ảnh chuẩn phải gắn với **build/toolchain/font/rendering environment**. Không lấy baseline của một emulator rồi mặc định mọi máy thật có pixel giống hệt.

### 8.2. Các cách chụp ảnh trên Android

- **Compose UI test capture:** có thể lấy `SemanticsNodeInteraction.captureToImage()` cho node, phù hợp một số component screenshots.
- **Screenshot testing libraries** như Paparazzi hoặc Roborazzi (bên thứ ba) có thể render JVM/Robolectric snapshot; kiểm tra khả năng/version được dự án chọn.
- **Instrumentation screenshots** trên emulator/device giúp thấy system UI/IME/dialog nhưng dễ phụ thuộc OS/fonts/density.
- **Manual screenshot review** vẫn cần cho foldable, split-screen và hệ thống accessibility settings.

Không coi mọi screenshot tool tự hỗ trợ thay font scale/theme/window; cần tạo fixtures rõ rồi mới capture.

### 8.3. Chênh pixel không đồng nghĩa lỗi UX

Khác font antialiasing, emoji, OS version hoặc shadow có thể tạo diff dù UI vẫn đúng; ngược lại một warning có contrast rất thấp vẫn có thể “match” baseline sai. Áp quy trình:

1. Cố định môi trường test càng nhiều càng tốt.
2. Dùng tolerances hợp lý có giải thích, tránh bỏ qua toàn screen.
3. Review diff có context, đặc biệt text clipping và controls.
4. Chỉ cập nhật baseline sau khi xem xét **nguyên nhân**, không tự accept all.
5. Kết hợp semantics, UI actions, contrast tests.

### 8.4. Tương phản màu cần đo đúng cặp foreground/background

Trong WCAG 2.2, một mốc tham chiếu phổ biến là **4.5:1 cho text thông thường, 3:1 cho text lớn** ở mức AA; một số **non-text graphical components/UI boundaries** cần tương phản khoảng 3:1 khi thiết yếu để nhận diện. Các ngoại lệ và định nghĩa text lớn có quy tắc riêng; **không áp các số này như một chứng nhận tuân thủ tự động cho mọi native UI**.

Nếu component dùng text màu trắng với alpha trên surface màu tối, phải tính **màu sau compositing**, không chỉ so token `onSurface` trước opacity. Test cả trạng thái disabled, focus, highlighted, dialog overlay và dynamic color.

### 8.5. Quy trình kiểm tra contrast

~~~text
Determine actual text/icon foreground after alpha.
Determine actual background after overlay/surface elevation.
Compute relative luminance of rendered colors.
Compare required threshold per content role.
Check states: normal, focused, pressed, disabled, error.
Cross-check in screenshot and with assistive tech.
~~~

**Contrast ratio không chứng minh đủ khi nội dung chỉ có màu**: `Sync OK` và `Sync failed` cần labels/icons/state semantics độc lập.

### 8.6. Screenshot ở font rất lớn

Đặc biệt rà soát:

- Text dòng cuối bị khuất dưới bottom app bar.
- Icon-only button mất tooltip/description.
- Error chip tạo overlap với form field.
- Floating action button che đoạn hướng dẫn.
- Dialog không scroll được khi nội dung tăng cao.
- Keyboard che Save Draft trên landscape hẹp.
- Notification badge/status bar bị dark-on-dark.
- Hàng trong LazyColumn thay height làm scroll position nhảy.

### 8.7. Screenshot tests có thể thay đổi vì locale/RTL

Text dài, dấu tiếng Việt, RTL và number/date formatting khiến baseline đa ngôn ngữ khác nhau. Đặt locale trong fixture/test environment theo khả năng; **không dùng một golden tiếng Anh để xác nhận tiếng Việt**. RTL không chỉ là đảo ảnh ngang: các icon có ý nghĩa hướng và thứ tự focus/reading cần test riêng.

### 8.8. Test dark mode qua nhiều màu nền

Một màn hình có thể có:

~~~text
Surface base (dark)
Card elevated surface
Error banner
Disabled button
Bottom sheet
System status/navigation bars
Image/gradient overlay
~~~

Mỗi tổ hợp cần kiểm contrast. Test một root background tối rồi kết luận mọi component đều Dark PASS là sai.

### 8.9. Baseline update governance

Khi thay typography theme token hoặc breakpoint, cần cập nhật golden có review: trước/sau, test case ID, devices, mục đích đổi, tác động accessibility và regressions. Không để CI auto-overwrite golden mỗi khi test fail, vì có thể che clipping nghiêm trọng.

### 8.10. Điều screenshot test chưa chứng minh

Một image regression PASS **không** chứng minh keyboard input, TalkBack action, OS process recreation, window resizing liên tục, backend draft persistence hoặc frame rate. Cần UI automation/assistive technology/manual device test tương ứng.

## 9. iOS SwiftUI: Dynamic Type và nội dung không bị cắt

### 9.1. Dynamic Type là preference của người dùng

iOS cung cấp **preferred text size categories**, gồm các cỡ thông thường và nhiều **Accessibility** cỡ lớn. Trong SwiftUI, text dùng style như `.body`, `.headline`, `.title2` thường thích nghi với Dynamic Type. Nếu app đặt size cố định và khóa layout, có thể không tôn trọng preference này.

~~~swift
import SwiftUI

struct ReportHeaderView: View {
    let title: String
    let status: String

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(title)
                .font(.title2)
                .fixedSize(horizontal: false, vertical: true)
            Text(status)
                .font(.body)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
~~~

Đoạn này dùng **semantic text styles** và cho phép dòng phát triển theo chiều cao. `.fixedSize(horizontal:false,vertical:true)` có thể tránh text bị ép ngắn quá trong một số constraints, nhưng **không phải thuốc chữa mọi bố cục**; nếu parent có fixed height hoặc màn hình không scroll, nội dung vẫn có thể bị khuất.

### 9.2. Hạn chế `.lineLimit(1)` cho thông tin quan trọng

Một danh sách có thể ellipsize title khi có đường mở detail, nhưng màn hình nhập liệu cần hiện validation errors và field labels đầy đủ. Test:

- Tiêu đề tiếng Việt dài trên một dòng và nhiều dòng.
- Label trường bắt buộc, placeholder, supporting text.
- Trạng thái **“Đã lưu cục bộ, chưa đồng bộ”**.
- Các nút hành động **Lưu bản nháp**, **Gửi biên bản**.
- Dynamic Type Accessibility và localized strings.

Nếu thiết kế bắt buộc một dòng trong thanh điều hướng, cung cấp cách xem toàn bộ thông tin khi nó có ý nghĩa, và chứng minh VoiceOver description đúng.

### 9.3. `@ScaledMetric` cho metric đi cùng text

~~~swift
import SwiftUI

struct SyncIconLabel: View {
    @ScaledMetric(relativeTo: .body)
    private var symbolSize: CGFloat = 20

    let message: String

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: "arrow.triangle.2.circlepath")
                .font(.system(size: symbolSize))
                .accessibilityHidden(true)
            Text(message)
                .font(.body)
        }
        .accessibilityElement(children: .combine)
    }
}
~~~

`@ScaledMetric` cho icon/padding tùy text style; **không scale mọi metric vô điều kiện**. `.accessibilityHidden(true)` ở icon chỉ phù hợp khi text đã diễn đạt đầy đủ ý nghĩa biểu tượng. Hãy thử VoiceOver vì semantic grouping có thể thay đổi tùy SwiftUI version.

### 9.4. Tạo preview Dynamic Type có chủ đích

~~~swift
import SwiftUI

#Preview("Dark compact accessibility") {
    ReportHeaderView(
        title: "Kiểm tra trạm bơm theo kế hoạch bảo trì",
        status: "Đã lưu trên thiết bị, đang chờ đồng bộ"
    )
    .environment(\.dynamicTypeSize, .accessibility3)
    .preferredColorScheme(.dark)
    .frame(width: 320)
    .padding()
}
~~~

**Lưu ý:** Ví dụ thuộc Xcode dùng `#Preview` macro phù hợp toolchain; API preview có thể khác ở dự án/OS cũ. `.frame(width:320)` chỉ tạo constraint của view trong preview, **không thay iPhone screen/scene window thực**. Chạy trên simulator/thiết bị với Settings Dynamic Type ở cỡ lớn nhất được hỗ trợ để xác minh.

### 9.5. Dynamic Type Accessibility có thể thay bố cục

Tại cỡ chữ lớn:

~~~text
Normal size:
  [Title] [Status] [Action]

Accessibility size:
  [Title wraps to 2–3 lines]
  [Status on a separate line]
  [Action full-width below]
~~~

Đừng cố giữ horizontal toolbar nhiều controls nếu mỗi nhãn dài tới mức bị ellipsize. Có thể chuyển layout sang vertical hoặc cho scroll. **Người dùng không phải tự giảm font để dùng app**.

### 9.6. `.minimumScaleFactor` không là lời giải chung

Giảm font tự động để “fit” có thể làm chữ nhỏ hơn preference Dynamic Type, đặc biệt bất lợi với người cần phóng to. Dùng nó có chủ đích cho decorative/limited content, không cho hướng dẫn an toàn, validation message, điều khoản hoặc labels hành động quan trọng. Tốt hơn là wrap, reflow, scroll và responsive action layout.

### 9.7. Form, keyboard và focus

~~~swift
import SwiftUI

struct ReportTitleForm: View {
    @State private var title = ""

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                TextField("Tên biên bản", text: $title)
                    .textFieldStyle(.roundedBorder)
                    .accessibilityIdentifier("report-title")
                Text("Đảm bảo tên phản ánh vị trí kiểm tra")
                    .font(.footnote)
                Button("Lưu bản nháp") {
                    // Call injected save intent in app architecture.
                }
                .accessibilityIdentifier("save-draft")
            }
            .padding()
        }
    }
}
~~~

Đoạn này minh họa **scrollable layout và accessibility IDs**; action Lưu chưa được triển khai nên không là production-ready form. Với bàn phím thật, cần test focus/scroll-to-field, safe area và nhấn nút thành công trên iPhone/iPad. Một Preview không render IME tương đương thiết bị.

### 9.8. iOS text size categories cần test mức cực đại

Không chỉ thử Large/ExtraLarge; các **Accessibility** categories có thể tạo layout khác hoàn toàn. Chọn cả baseline, cỡ trung gian và cỡ lớn nhất mà app tuyên bố hỗ trợ, trên window hẹp. Không cố chặn `.dynamicTypeSize(...)` trên toàn màn hình để tránh sửa bố cục; nếu một thành phần cần giới hạn vì lý do đặc biệt, giải thích và kiểm thử tác động accessibility.

### 9.9. Text selection, autocorrect và input content

Khi Dynamic Type lớn, thử:

- Cursor/caret có còn nhìn thấy khi nhiều dòng?
- Dấu tiếng Việt, emoji và composing text có bị cắt?
- Keyboard suggestion bar che label hoặc Save không?
- Voice dictation/VoiceOver có thể focus field đúng?
- Validation dưới field có được đọc và không chồng nội dung?
- Đổi theme/resize có giữ title đang soạn và selection theo policy?

### 9.10. Điều cần chứng minh bằng thiết bị

SwiftUI Preview có ích cho bố cục, nhưng **không đủ chứng minh** Dynamic Type system Settings, keyboard behavior, VoiceOver gestures, scene resize, App Store managed dialogs hay system bars. Chạy XCUITest/manual với đúng iOS version, thiết bị và Dynamic Type profile khi cần.

## 10. iOS UIKit: UILabel, UIFontMetrics, Auto Layout

### 10.1. UIKit truyền thống vẫn có Dynamic Type

Với UIKit, dùng `UIFont.preferredFont(forTextStyle:)` và `adjustsFontForContentSizeCategory` khi phù hợp:

~~~swift
import UIKit

func configureReportTitleLabel(_ label: UILabel) {
    label.font = UIFont.preferredFont(forTextStyle: .headline)
    label.adjustsFontForContentSizeCategory = true
    label.numberOfLines = 0
    label.lineBreakMode = .byWordWrapping
    label.textColor = .label
}
~~~

`numberOfLines=0` cho phép wraps, nhưng **không giải quyết parent constraints/stack view compression**. `label.textColor = .label` giúp dùng màu semantic tương thích dark/light.

### 10.2. Custom font cần scalable metrics

~~~swift
import UIKit

func configureCustomFont(_ label: UILabel) {
    guard let baseFont = UIFont(
        name: "ExampleCustomSans",
        size: 18
    ) else {
        label.font = .preferredFont(forTextStyle: .body)
        label.adjustsFontForContentSizeCategory = true
        return
    }
    label.font = UIFontMetrics(forTextStyle: .body)
        .scaledFont(for: baseFont)
    label.adjustsFontForContentSizeCategory = true
}
~~~

Tên font là **placeholder**, không chứng minh app có font đó. Custom font fallback và glyph Việt/emoji cần kiểm thử; không dùng force unwrap khi asset chưa chắc tồn tại. Trong app, có thể định nghĩa typography tokens và render cùng style theo semantic category.

### 10.3. Auto Layout thay fixed frame

Anti-pattern:

~~~swift
titleLabel.frame = CGRect(x: 16, y: 20, width: 200, height: 24)
~~~

Text lớn/multi-line có thể vượt 24pt. Dùng **Auto Layout constraints**, stack views, intrinsic content size, hugging/compression priorities có mục đích. Nếu label và trailing action cùng một hàng, cho label nhiều dòng và control có vùng chạm đủ; khi cửa sổ hẹp chuyển action xuống hàng mới theo layout policy.

### 10.4. `UIStackView` cũng có giới hạn

Trong một horizontal stack, các arrangedSubviews có thể bị compression/ellipsis vì không đủ width. Test:

- Font size Accessibility.
- Text dài có dấu.
- Content compression resistance của label và button.
- Spacing/priority khi parent thay width.
- Stack axis chuyển ngang → dọc khi UI layout yêu cầu.
- UIStackView ẩn/hiện error view không làm trường sau mất focus.

Không nghĩ `UIStackView` “tự responsive” đủ cho mọi cỡ chữ.

### 10.5. Trait collection và thay đổi appearance

UIKit có `traitCollection` như `userInterfaceStyle` và `preferredContentSizeCategory`. Khi trait changes, dynamic system colors/fonts có thể được resolve lại. Nếu app cache `UIColor.cgColor` thành `CALayer.borderColor`, màu đã resolve có thể không tự cập nhật; cần test đổi dark mode khi màn hình đang mở và cập nhật layer-dependent properties theo trait changes.

### 10.6. UITextField/UITextView và keyboard

`UITextView` với fixed height có thể cắt content khi font lớn. Test content resizing/scroll, cursor visibility, keyboard safe area, accessory toolbar, external keyboard. Auto Layout có thể đẩy nút Save khỏi màn hình; kiểm tra scroll view contentLayoutGuide/frameLayoutGuide constraints.

### 10.7. UICollectionView cells tự tăng chiều cao

Nếu list dùng UICollectionView compositional layout hoặc self-sizing cells, Dynamic Type có thể thay intrinsic height. Test reuse, scrolling, insert/delete, diffable data source và VoiceOver traversal; **fixed estimated size** có thể gây jump/overlap khi text dài.

### 10.8. UIKit dark colors là dynamic

Dùng `.systemBackground`, `.secondarySystemBackground`, `.label`, `.secondaryLabel`, semantic tint khi phù hợp. Nếu có custom `UIColor { traitCollection in ... }`, phải test cả light/dark/high contrast trait combinations theo app support, đồng thời kiểm tra image assets.

### 10.9. Điều UIKit UI test cần thấy

Không chỉ kiểm trait property: screenshot/real UI phải cho thấy text không cắt, button chạm được, hint/error readable, focus/keyboard ổn, và content vẫn giữ nguyên khi view controller/scene layout thay đổi.

### 10.10. Native UIKit và SwiftUI tích hợp

Ứng dụng hybrid UIKit host SwiftUI qua `UIHostingController` hoặc ngược lại có thể có **hai hệ typography/theme constraints**. Test toàn screen gồm navigation bars, toolbars, sheets và host transitions; một SwiftUI Preview không kiểm chứng UIKit navigation chrome.

## 11. iOS: dark appearance, semantic colors và accessibility contrast

### 11.1. Dark Mode là hệ thống appearance

SwiftUI có colorScheme Light/Dark, UIKit có dynamic system colors. Semantic foreground/background thích nghi khi appearance đổi. Dùng `.primary`, `.secondary`, `Color(uiColor: .systemBackground)` hoặc App Colors có variants Any/Dark, thay vì hardcode foreground đen cho mọi screen.

~~~swift
import SwiftUI

struct SyncBanner: View {
    let isPending: Bool

    var body: some View {
        Label(
            isPending ? "Chưa đồng bộ" : "Đã đồng bộ",
            systemImage: isPending
                ? "clock.arrow.circlepath"
                : "checkmark.circle"
        )
        .font(.body)
        .foregroundStyle(.primary)
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            Color(uiColor: .secondarySystemBackground),
            in: RoundedRectangle(cornerRadius: 12)
        )
    }
}
~~~

Trạng thái có **text và icon**, không chỉ dựa màu xanh/vàng. Nếu muốn màu cảnh báo nổi bật, tạo semantic tokens và đo contrast cho cả light/dark/alpha, không chỉ xem trên một thiết bị.

### 11.2. Custom colors và App Assets

Asset Catalog có thể cấu hình color variants cho Any/Dark. Kiểm thử:

- Foreground/background của custom brand color theo đúng nền được render.
- UIKit UIColor(named:) resolve theo trait collection tương ứng.
- Custom CALayer hoặc CGColor được cập nhật nếu màu resolved trước đó không tự thay.
- Chart có labels/patterns khi hai màu trạng thái khó phân biệt.
- Logo, ảnh chứng cứ, icon assets có phiên bản light/dark khi cần.

Không dùng một ảnh nền sáng làm chứng nhận dark mode của app.

### 11.3. System theme và app override

~~~text
System Light, app follows system -> Light.
System Dark, app follows system -> Dark.
Change theme while user edits D-17 -> colors update,
  draft/selection preserved, no save command triggered.
Optional app theme override -> consistent native navigation chrome.
~~~

SwiftUI Preview dùng `.preferredColorScheme(.dark)` chỉ kiểm thử preview subtree, chưa chứng minh real system appearance transition. Nếu app hỗ trợ Follow System, cần test chuyển đổi theme trong khi app đang foreground.

### 11.4. Focus, selection, keyboard và toolbar

Kiểm tra caret/selection highlight, focused text field outline, keyboard appearance, navigation toolbar, modal sheets và disabled button. Một input có text readable nhưng caret tối cùng background vẫn khó chỉnh. Trong UIKit, custom tintColor cần kiểm ở cả hai mode.

### 11.5. Semantic color có nhiều tầng

System background, secondary grouped surface, material/blur overlay và elevated card có thể tạo foreground/background pairs khác nhau. Đo contrast **sau compositing**, nhất là error text, disabled action, placeholder, separator, focused input, bottom sheet và system bars. Không dùng token contrast ở trạng thái opaque thay cho màu thực sau alpha.

### 11.6. High Contrast và Reduce Transparency

Người dùng có thể bật Increase Contrast hoặc Reduce Transparency; đây là biến **khác** Dark Mode. Nếu UI dựa vào blur và màu mờ để phân tách nội dung, cần test các cài đặt này khi ứng dụng hỗ trợ, đặc biệt toolbar overlay và trạng thái đồng bộ.

### 11.7. Dark mode không được đảo màu ảnh chứng cứ

FieldNotes có ảnh kiểm tra máy móc, biển cảnh báo và tài liệu. Không invert ảnh chụp chỉ vì theme đổi: đảo màu có thể sai ý nghĩa kỹ thuật. Chuyển theme của chrome, label và annotation controls, giữ dữ liệu ảnh nguyên vẹn theo product policy.

### 11.8. Trạng thái không dựa độc nhất vào màu

~~~text
Pending: "Chưa đồng bộ" + clock icon + semantic status.
Failed: "Đồng bộ thất bại" + warning icon + retry action.
Success: "Đã đồng bộ" + check icon + server receipt.
~~~

Nếu vàng/đỏ khó nhận biết, user vẫn hiểu từ text, icon và VoiceOver. Một dot màu không có mô tả là chưa đủ cho trạng thái nghiệp vụ quan trọng.

### 11.9. Mixed UIKit/SwiftUI host

UIHostingController chứa SwiftUI nhưng navigation bar có thể do UIKit quản lý. Test root, sheet, navigation chrome, status bar và keyboard trên host thật. Một SwiftUI Preview view nhỏ không bảo đảm UIKit navigation item có tint/contrast đúng.

### 11.10. Điều kiện Dark PASS

Người dùng đọc được mọi nội dung, thấy focus/error/status, chạm được controls, không mất ảnh/chữ do palette và theme switching **không làm mất draft hoặc tạo network mutation trùng**.

## 12. iOS: size classes, iPad multiwindow và safe areas

### 12.1. Size class mô tả môi trường layout, không là loại máy

SwiftUI có `horizontalSizeClass` và `verticalSizeClass` giúp chọn bố cục. Một iPad có thể hiển thị app ở **compact width** trong multiwindow; iPhone landscape có chiều cao hữu dụng thấp. Không suy layout từ tên iPhone hoặc iPad.

~~~swift
import SwiftUI

struct ReportWorkspace: View {
    @Environment(\.horizontalSizeClass)
    private var horizontalClass

    var body: some View {
        if horizontalClass == .compact {
            CompactReportForm()
        } else {
            MultiPaneReportWorkspace()
        }
    }
}
~~~

CompactReportForm và MultiPaneReportWorkspace là **component placeholders**, không có code đầy đủ ở đây. Size classes tương đối coarse; với component cần width cụ thể nên dùng layout constraints hoặc geometry **của cửa sổ hiện tại**, không dùng screen global width tính một lần.

### 12.2. `ViewThatFits` giúp thử layout ngang/dọc

~~~swift
import SwiftUI

struct ReportToolbar: View {
    let onSave: () -> Void
    let onSubmit: () -> Void

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack {
                Button("Lưu bản nháp", action: onSave)
                Button("Gửi biên bản", action: onSubmit)
            }
            VStack(alignment: .leading) {
                Button("Lưu bản nháp", action: onSave)
                Button("Gửi biên bản", action: onSubmit)
            }
        }
    }
}
~~~

`ViewThatFits` chọn view dựa layout measurement; nếu nội dung HStack có thể bị compress/ellipsis nhưng vẫn vừa constraints, nó có thể được chọn không như mong đợi. Test text truncation/hit targets thật, và dùng conditional layout rõ khi cần.

### 12.3. Chuyển layout branch không được tạo lại nội dung form

Nếu CompactReportForm và MultiPaneReportWorkspace tự giữ hai giá trị local title riêng, khi width đổi người dùng có thể **mất draft**. Đặt editing state trong state holder có owner ổn định rồi truyền binding vào nhánh layout:

~~~text
Current editor state scoped to document D-17 and scene S1
  -> compact form renders same draft
  -> multi-pane form renders same draft
  -> layout change alone emits no SaveDraft command
~~~

Test chuyển compact → regular → compact trong khi cursor đang ở cuối title. Không cần upload server chỉ vì layout reflow.

### 12.4. NavigationSplitView và collapse/expand

Kiểm:

- Selected reportId còn đúng khi iPad cửa sổ nhỏ.
- Back navigation vẫn hợp lệ sau collapse.
- Không mở report A dưới account B.
- Nút Save nằm trong pane phù hợp, không bị thanh công cụ che.
- Deep link đến report còn hợp lệ sau resize.
- VoiceOver focus/reading order đúng với một và nhiều cột.

Chỉ đưa **ID** vào route, fetch/authorize nội dung theo actor hiện tại; không mang full mutable Report qua navigation chỉ để tránh load.

### 12.5. Window geometry khác `UIScreen.main.bounds`

`GeometryReader` có thể cho available layout region do parent cấp, không nhất thiết toàn device. Khi iPad Stage Manager hoặc split view resize, app window có thể nhỏ lại và safe area lấy bớt height. Test **actual window width/height**, không chỉ kiểm initial device screen resolution.

### 12.6. Keyboard và safe areas

Với Dynamic Type lớn và keyboard mở:

- Dùng ScrollView/form scrolling.
- Thiết kế safe area inset/bottom action hợp lý.
- Không dùng `.ignoresSafeArea(.keyboard)` tùy tiện nếu nó làm Save bị che.
- Test external vs software keyboard.
- Focused text field phải scroll vào viewport.
- Bàn phím tiếng Việt/emoji có thể khác height.
- Kiểm tra iPad floating/split keyboard nếu app hỗ trợ.

Không giả keyboard iOS cao cố định; phụ thuộc device, orientation, locale và accessibility settings.

### 12.7. Resize khi đang soạn D-17

~~~text
Given unsaved D-17 title text X.
When iPad window full -> half -> narrow -> full,
Then:
  text stays exactly X;
  no duplicate save command;
  important controls remain reachable;
  selected report still D-17.
~~~

Nếu hai windows cùng chỉnh document, cần conflict/version policy riêng, **không gộp multi-editor collaboration với chỉ resize một cửa sổ**.

### 12.8. iPhone compact và landscape

Các điểm kiểm có thể gồm **320pt, 390pt, 430pt** theo simulator/test fixtures, không gán cứng cho mọi device model. Test:

- Title dài + accessibility Dynamic Type.
- Keyboard mở và landscape height thấp.
- Toolbar và bottom actions.
- Home indicator/notch/safe area.
- Interactive scrolling và dismiss gestures.

### 12.9. Per-scene state và shared repository

Mỗi scene có navigation/selection/scroll riêng, còn repository có thể chia sẻ data theo account. Resize scene S1 không làm navigate S2. Nếu user logout toàn app, các scenes phải cùng tuân owner revocation; test với iPad configurations được app hỗ trợ.

### 12.10. Kết luận đúng phạm vi

SwiftUI Preview 320pt hoặc XCUITest trên một simulator không chứng minh Stage Manager/real iPad multitasking. Báo **PREVIEW PASS, WINDOW RESIZE ON DEVICE NOT RUN** nếu chưa thực chạy trên thiết bị/configuration đó. Chỉ kết luận iPad split-screen PASS với actual evidence.

## 13. iOS: XCUITest, accessibility identifiers và cấu hình kiểm thử

### 13.1. UI automation phải thao tác như người dùng

XCUITest có thể tìm các accessibility elements, nhập text, scroll, tap, chờ state observable và kiểm tra các thao tác trên simulator/thiết bị. Nó khác **XCTest pure reducer test**: XCUITest mở app build và kiểm tra cây UI/platform interaction. Không gọi một unit test ViewModel là UI test chỉ vì nó kiểm tra Boolean `isDark`.

### 13.2. Gắn identifier có chủ đích

~~~swift
import SwiftUI

struct SaveDraftButton: View {
    let save: () -> Void

    var body: some View {
        Button("Lưu bản nháp", action: save)
            .accessibilityIdentifier("save-draft")
            .frame(minWidth: 44, minHeight: 44)
    }
}
~~~

Identifier ổn định giúp XCUITest tìm control dù text đổi locale; nhưng **không thay accessibility label/hint và không bảo đảm vùng chạm thực** nếu parent clip/overlay ngăn chạm. `frame(minWidth:minHeight:)` là một bước design, còn hit testing phải được thử trên UI thật.

### 13.3. XCUITest: tìm, scroll, tap Save

~~~swift
import XCTest

final class ReportFormUITests: XCTestCase {
    func testSaveReachableInConstrainedLayout() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-testFontAccessibilityLarge",
            "-testThemeDark"
        ]
        app.launch()

        let save = app.buttons["save-draft"]
        XCTAssertTrue(save.exists)

        for _ in 0..<5 {
            if save.isHittable { break }
            let list = app.scrollViews.firstMatch
            if list.exists {
                list.swipeUp()
            } else {
                app.swipeUp()
            }
        }

        XCTAssertTrue(save.isHittable)
        save.tap()
        XCTAssertTrue(
            app.staticTexts["draft-saved"]
                .waitForExistence(timeout: 5)
        )
    }
}
~~~

**Ví dụ chưa build/chạy**. Các launch arguments chỉ là strings; **chúng KHÔNG tự đổi Dynamic Type hay theme**. App test build phải chủ động đọc các arguments và áp override dưới một test-only gate, đồng thời seed dữ liệu và cung cấp marker `draft-saved` đúng. Nếu không có hooks đó, test vẫn chạy font/theme mặc định; **không được báo AX Large Dark PASS**.

### 13.4. Test-only override khác system setting thật

Một hướng cấu hình:

~~~text
UI test sets launchArguments:
  uiTesting=true
  typographyOverride=accessibilityLarge
  themeOverride=dark
  backendMode=fake/isolated staging

App test configuration:
  rejects overrides outside a dedicated testing build;
  injects deterministic data and environment into view tree;
  records effective overrides for test evidence.

Separate device test:
  change actual iOS Settings Text Size / Appearance;
  verify app updates through real trait/system environment.
~~~

**Không để một public deep link/query parameter tùy ý ép “test mode” hoặc fake authorization trong bản production.** Test hooks nên được kiểm soát bởi target/build configuration, không thay server ACL.

### 13.5. Kiểm soát test data và network

XCUITest cần tránh tạo/đăng báo cáo thật trong lần chạy. Dùng fake repository/test API, seed report R-101 và draft D-17, account tester A. Save assertion nên đi đến **view model/domain receipt** hoặc test backend có kiểm soát, không chỉ check một toast được hardcode sau `tap()`.

### 13.6. XCUITest với keyboard

~~~swift
func testTitleEditableWithKeyboard() {
    let app = XCUIApplication()
    app.launchArguments += ["-uiTesting"]
    app.launch()

    let field = app.textFields["report-title"]
    XCTAssertTrue(field.waitForExistence(timeout: 5))
    field.tap()
    field.typeText(" Kiểm tra máy bơm")

    let save = app.buttons["save-draft"]
    if !save.isHittable {
        let scroll = app.scrollViews.firstMatch
        if scroll.exists { scroll.swipeUp() }
    }
    XCTAssertTrue(save.isHittable)
}
~~~

Đây là **method minh họa trong class XCTest phù hợp**, phụ thuộc test fixture có `report-title` và keyboard trong simulator. Field có thể là `textViews` thay vì `textFields` trong app thật; test dùng đúng loại UI component. Không giả keyboard automation kiểm đủ VoiceOver/dictation/physical keyboard.

### 13.7. Theme change trong khi app đang mở

XCUITest có thể kiểm test override/theme toggle **nằm trong app** nếu product cung cấp; nhưng đổi Settings appearance của toàn OS có thể cần điều khiển ngoài app hoặc manual/automation phụ trợ tùy iOS/Xcode version. Báo riêng:

~~~text
APP_THEME_OVERRIDE_PASS
SYSTEM_APPEARANCE_CHANGE_NOT_RUN
~~~

Không gắn chữ “system dark mode tested” cho chỉ một `.preferredColorScheme(.dark)` trong preview.

### 13.8. Dynamic Type: XCUITest chưa chắc có API hệ thống ổn định cho mọi mục tiêu

Trong XCUITest, các bước tương tác Settings có thể bị ảnh hưởng bởi phiên bản iOS, ngôn ngữ UI và quyền automation. Dùng **test-only SwiftUI environment override** để kiểm giao diện ổn định và **manual/managed device profiles** để xác minh real Settings Dynamic Type. Nếu dùng app launch hook, log effective category đã áp vào view.

### 13.9. Screenshot attachment và privacy

XCTest có thể thu screenshots/attachments phục vụ debug; chọn **dữ liệu giả**, không chụp email/token/ảnh hiện trường thật. Với regression, ghi simulator model, OS, preferred appearance, test override, locale, window geometry và build. Không upload raw customer screenshots vào CI artifacts công khai.

### 13.10. Kết luận chứng cứ XCUITest

Test `save.isHittable` và `save.tap()` chứng minh một hành động trong môi trường đã cấu hình; nó **không** đo contrast pixel, TalkBack/VoiceOver reading order, real iPad Stage Manager, mọi keyboard variants hoặc process death trừ khi chính test thao tác các yếu tố ấy.

## 14. Trợ năng: screen readers, contrast, zoom, hit targets và semantic order

### 14.1. Trợ năng là hành vi tương tác, không chỉ màu/chữ

Khi tăng cỡ chữ, người dùng có thể dùng đồng thời **TalkBack (Android), VoiceOver (iOS), display zoom, screen magnification, high contrast, reduce motion/transparency** hoặc điều khiển bằng bàn phím. Chỉ test một biến không thay tất cả những nhu cầu này.

### 14.2. Kiểm thử nhãn và trạng thái

Ví dụ nút lưu có thể cần:

~~~text
Role: button
Label: "Lưu bản nháp"
State: enabled / disabled
Hint if needed: "Lưu các thay đổi trên thiết bị"
Action: activate -> exactly one SaveDraft intent
~~~

Với trạng thái đồng bộ:

~~~text
Label: "Trạng thái đồng bộ"
Value: "Chưa đồng bộ"
Meaning: pending local data
~~~

**Không chỉ nói “chấm tròn vàng”**. Test screen reader **thực sự đọc đúng** sau khi font/layout/theme đổi, không chỉ assert `contentDescription` tồn tại trong mã nguồn.

### 14.3. Thứ tự đọc khi layout ngang → dọc

Hai-pane trên tablet có thể có list trái/detail phải, nhưng khi chuyển xuống một cột, hierarchy có thể thay. Cần kiểm:

- Heading được đọc trước nội dung form.
- Label/field/error được nhóm hợp lý.
- Nút Save/Gửi được tìm thấy sau các trường có liên quan.
- Không focus vào pane đang ẩn.
- Không bị trap focus ở modal/bottom sheet.
- Khi dynamic text wrap, screen reader không “nhảy” qua action.

### 14.4. Hỗ trợ bàn phím và switch control

Khi user dùng external keyboard, D-pad, Switch Control hoặc accessibility actions:

- Focus indicator có tương phản và không bị clip.
- Tab order hợp logic.
- Enter/Space kích hoạt đúng control.
- Scroll container không chiếm focus mãi.
- Dialog close/action buttons reachable.
- Font tăng làm layout đổi nhưng không phá focus traversal.

### 14.5. Hit target khác visible icon size

Icon 20dp/pt có thể có target 48dp hoặc 44pt. Test **hit region thực**, khoảng cách giữa các controls cạnh nhau và scroll gestures. Một button có background 48dp nhưng bị parent overlay che có thể không thực sự hit được. Test `performClick()`/XCUITest tap và manual touch ở góc target khi có nguy cơ.

### 14.6. Tương phản và trạng thái phụ thuộc màu

WCAG contrast ratios là tham chiếu hữu ích, nhưng native platform accessibility cần xem:

- Foreground/background thực sau alpha/material.
- Body text, large text, icons cần thiết.
- Focus ring/selection/disabled/error.
- Dynamic palettes/dark mode variants.
- Không dùng duy nhất đỏ/xanh để phân biệt status.

Nếu dùng ảnh chứng cứ với text overlay, màu nền ảnh thay đổi; cần overlay/scrim/panel đủ giúp chữ đọc trong nhiều ảnh, không chỉ ảnh mẫu sáng.

### 14.7. Kiểm thử cỡ chữ lớn cùng screen reader

Một Accessibility category lớn có thể làm visual rows cao hơn, nhưng VoiceOver/TalkBack cần **khả năng tiếp cận mọi trường**. Thử scroll và traverse từng control, xác nhận không có element “offscreen” được đọc nhưng không thể kích hoạt theo layout. Khi modal quá cao, nội dung phải scroll hợp lý.

### 14.8. Accessibility Scanner và Inspector chỉ là trợ giúp

Android Accessibility Scanner và Apple Accessibility Inspector/audits có thể phát hiện labels/hit sizes/contrast trong phạm vi công cụ. Kết quả tự động không thay manual screen reader testing; công cụ có thể bỏ qua contextual semantics, state change announcements hoặc dynamic content.

### 14.9. Không sử dụng thông báo động quá mức

Khi theme đổi/resize, ứng dụng không nên phát lại hàng loạt live region/status announcements nếu domain state không đổi. Test notification:

~~~text
Draft is pending sync.
User changes font size or dark mode.
Expected:
  no new network operation,
  no repeated "Lưu thành công" announcements,
  current status remains discoverable on focus.
~~~

### 14.10. Quy tắc kết luận accessibility

**Semantics PASS** chỉ là một phần; **screen-reader PASS** cần kiểm trên assistive tech thực. **Contrast PASS** cần màu render và thresholds đúng vai trò. **Touch PASS** cần action reachable. Report nên tách rõ các tầng và ca chưa thử.

## 15. Đối chiếu đa nền tảng, WebView và rủi ro visual regression

### 15.1. Các nguyên tắc không phụ thuộc framework

Android native, iOS native, Flutter, React Native, KMP hoặc hybrid đều cần:

- Typography tôn trọng scaling của người dùng.
- Responsive layout theo **window constraints**.
- Semantic colors/theme roles và trạng thái không phụ thuộc duy nhất màu.
- Form action vẫn reachable khi bàn phím mở.
- Layout switch không làm mất draft/account scope.
- Screenshot và automation được chạy đúng platform hiện tại.

**Không có framework nào tự bảo đảm đủ điều kiện chỉ bằng một theme token**.

### 15.2. Flutter và TextScaler

Flutter có các API cho text scaling như **TextScaler** và thông tin từ MediaQuery. Các phiên bản Flutter mới đã dịch chuyển từ mô hình linear textScaleFactor sang text scaling linh hoạt hơn; test nên sử dụng API/version chính thức của Flutter được dự án chọn.

~~~text
Flutter widget test:
  inject MediaQuery with a test text scaler;
  provide bounded layout constraints;
  use ThemeData.light/dark fixtures;
  pump widget and inspect overflow/layout;
  tap/scroll to essential action.

Flutter integration/device test:
  real OS font/display settings, keyboard, resize,
  native plugin and platform view behavior.
~~~

Đừng dùng `TextScaler.noScaling` toàn app để tránh overflow: nó làm giảm khả năng tiếp cận cho người cần font lớn. Kết quả widget test cũng không thay iOS/Android accessibility service tests.

### 15.3. React Native và font scaling

React Native `Text` có hành vi font scaling theo platform/settings; cần kiểm `allowFontScaling`, các giới hạn `maxFontSizeMultiplier`, Flexbox wrapping và scrolling. Không đặt `allowFontScaling={false}` cho mọi Label chỉ để giữ layout chặt.

Test ở các mức font lớn trên **cả Android và iOS**, vì native text metrics/font fallback có thể khác nhau dù JavaScript component dùng chung.

### 15.4. Kotlin Multiplatform và giao diện native

KMP có thể dùng shared business state nhưng UI Android/iOS vẫn có typography/theme/window mechanics riêng nếu sử dụng Compose và SwiftUI native hoặc Compose Multiplatform. **Shared reducer tests không chứng minh Android window inset hoặc iPad Dynamic Type đúng**; cần platform UI tests riêng cho các presentation layers.

### 15.5. Hybrid WebView cần thêm tầng CSS

Nếu một màn hình form là HTML trong Android WebView hoặc WKWebView:

- CSS dùng responsive units và media queries hợp lý.
- `prefers-color-scheme` có thể áp light/dark theo web environment.
- Font sizing, text zoom và native system settings có hành vi khác nhau giữa WebView/OS/version.
- Viewport meta tags/width và keyboard resize behavior cần kiểm thực.
- Web content contrast có thể khác native navigation chrome.
- Focus/scroll và cross-boundary accessibility cần test.

**Không giả CSS dark media query sẽ luôn đồng bộ với app theme override**; khi app có theme riêng, cần contract truyền theme cho web content và test cả hai hướng.

### 15.6. Image assets và responsive density

Android drawable variants/vector graphics và iOS asset catalogs có cách scale khác nhau. Kiểm tra:

- Icon không mờ trên high-density device.
- Logo đúng biến thể trên dark background.
- Ảnh không stretch mất tỷ lệ khi window rộng.
- Text overlay lên ảnh vẫn đủ contrast.
- Lottie/animated graphics không che controls khi font to.
- SVG/template vector có foreground semantic color đúng.

### 15.7. Platform UI screenshot không đồng nhất pixel

Một component dùng React Native/Flutter có thể render khác về font metrics, antialiasing và native controls trên Android/iOS. Không dùng một golden chung để kiểm pixel-exact cross-platform. Có thể chia sẻ **semantic contract** và expected labels/hit regions, trong khi mỗi platform giữ baselines riêng.

### 15.8. Visual diff và brand design

Brand colors/typography có thể khác chuẩn semantic system tokens, nhưng phải kiểm contrast/focus/disabled states đủ. Khi design sửa một icon hoặc padding, screenshot diff được review dựa **mục tiêu UI**, không tự accept vì “design changed”.

### 15.9. Performance khi reflow

Font size/theme/window resize có thể gây đo lại layout, composable recomposition, SwiftUI view updates và ảnh lớn re-render. Test:

- Không có frame drop nặng trên thiết bị mục tiêu khi đổi orientation/window.
- Không tạo network request hoặc DB mutation mỗi lần recomposition/rebuild.
- Scroll position được xử lý có chủ đích khi row height thay đổi.
- Không memory leak các view cũ khi chuyển layout branch.
- Animations/reduce-motion settings được tôn trọng.

**Một screenshot diff không đo hiệu năng**; cần profiling/frame timing hoặc device tests phù hợp.

### 15.10. Hệ quả cho lựa chọn công nghệ

Đa nền tảng có thể chia sẻ UI/test harness, nhưng **các đặc điểm OS và accessibility** vẫn cần kiểm riêng. Khi đánh giá Flutter, React Native, KMP hay native, tính đến năng lực team để test dark mode, Dynamic Type, foldables, multiwindow và keyboard trên hai hệ, không chỉ tốc độ triển khai một mockup.

## 16. Thiết kế ma trận tổ hợp và chọn mức bao phủ rủi ro

### 16.1. Số tổ hợp tăng nhanh

Giả sử một màn hình có:

| Biến | Giá trị kiểm thử ví dụ |
| --- | --- |
| Font size | Default, large, accessibility large, OS maximum (4). |
| Theme | Light, dark (2). |
| Window width | Narrow, compact, medium, expanded (4). |
| Orientation | Portrait, landscape (2). |
| Keyboard | Closed, open (2). |
| Locale | vi-VN, một ngôn ngữ/RTL dài khác (2). |

Toàn bộ tích Descartes là **4 × 2 × 4 × 2 × 2 × 2 = 256 tổ hợp** *cho một nền tảng và một màn hình*. Nếu thêm iOS/Android, wallpaper dynamic color, foldable posture hoặc accessibility services, con số tăng nhiều hơn. Không nhất thiết phải chạy toàn bộ; cần **risk-based selection** và ghi lý do.

### 16.2. Risk-based không phải chỉ kiểm happy path

Ưu tiên các tương tác có khả năng gây lỗi:

1. **Max font + narrow window** → text overflow.
2. **Max font + keyboard open + landscape** → Save bị che.
3. **Dark + disabled/error/transparent surface** → contrast thấp.
4. **Window resize + unsaved form** → mất draft.
5. **Tablet split + expanded layout branch** → two-pane bị ép quá hẹp.
6. **RTL + dynamic type large** → hướng đọc/focus lỗi.
7. **Theme toggle + background sync** → duplicated effects.
8. **Screen reader + modal + large text** → focus trap.

### 16.3. Pairwise và boundary coverage

Pairwise giúp nhiều cặp giá trị gặp nhau mà không chạy 256 combos. Tuy nhiên các lỗi **tương tác ba biến** như max font + keyboard + landscape có thể không được phủ bởi một ma trận pairwise nhỏ; phải thêm **targeted high-risk triples**.

Với breakpoint width, chạy **below/exact/above**:

~~~text
Example local breakpoint = 600dp
  width 599dp -> compact branch
  width 600dp -> expanded branch
  width 601dp -> expanded branch
~~~

Các giá trị chỉ là **fixture cho code ví dụ**, không là chuẩn mọi thiết bị/OS.

### 16.4. Chọn profile theo môi trường thay vì một số duy nhất

~~~text
Profile A: Android compact, default font, light, keyboard closed.
Profile B: Android compact, max system text, dark, keyboard open.
Profile C: Android tablet in split-screen, large text, light.
Profile D: Android foldable half-open, dark, large text.
Profile E: iOS iPhone narrow, Accessibility Dynamic Type, dark.
Profile F: iOS iPad split window, Accessibility, keyboard open.
Profile G: iOS/Android RTL or long locale, dark, large text.
~~~

Ghi OS version, application window measured width/height, system typography settings và actual product fixture; tên profile một mình không đủ.

### 16.5. Tầng tự động và tầng thủ công

| Ca | Test nhanh | Test nền tảng |
| --- | --- | --- |
| Text wrap trong component | Compose Preview/golden, SwiftUI Preview. | Real font scaling profile, scrolling. |
| Theme tokens/contrast | Snapshot + contrast computation. | Device dark mode, custom wallpaper, system bars. |
| Window breakpoint | Constraint fixtures, screenshot. | Split-screen/foldable/iPad resize. |
| Text field focus/keyboard | UI automation với test data. | Real IME/keyboard variations. |
| Screen reader order | Semantics/a11y audit. | TalkBack/VoiceOver manual/device audit. |
| Draft retention | State holder/repository test. | Rotation/scene resize/process restoration. |

### 16.6. Baseline phải có điều kiện mô tả

Một ảnh chuẩn cần ít nhất:

~~~text
Platform, OS, toolchain, app build:
Component/screen and test data:
Window dimensions in dp/pt and/or physical pixels:
Device/simulator model and density/scale:
Font scale / Dynamic Type category:
Light/Dark app mode and system mode:
Dynamic color palette if used:
Locale and text direction:
Keyboard open/closed:
Accessibility services and settings:
Screenshot reference / review outcome:
~~~

Không lấy filename `dark.png` làm toàn bộ metadata.

### 16.7. Data fixture cũng là trục biến đổi

Một form cần thử:

- Title 8 ký tự, 80 ký tự, chuỗi không có dấu cách.
- Thông báo lỗi 2 dòng hoặc 5 dòng.
- Trạng thái Pending/Failed/Success với text/icon.
- List 0, 1, 30 rows.
- Ảnh 1:1, 16:9 và portrait.
- User chưa chọn vị trí và user có tọa độ/mô tả dài.

Nếu chỉ dùng một title ngắn, test font scale có thể xanh dù title thực sẽ cắt. **Không nhúng dữ liệu khách hàng vào screenshot baseline**.

### 16.8. Triệt tiêu biến nondeterministic

Fix fake clock, server responses, random IDs, date formatting, locale, image placeholders và animation frame. Khi test keyboard, đợi UI ổn định đúng cơ chế idling/expectation. Đừng dùng sleep đoán cho mọi render; tránh update screenshot baseline khi load spinner chưa kết thúc.

### 16.9. Thiếu test environment thì báo NOT RUN

Nếu không có foldable emulator hoặc iPad thật, chạy constraints tests vẫn hữu ích nhưng ghi:

~~~text
Foldable posture on device: NOT RUN
Compact width component: PASS or FAIL based on actual run
Device edge-to-edge/hinge: NOT VERIFIED
~~~

Không báo “đã test foldable” chỉ vì render hai panes trong preview.

### 16.10. Phân loại severity

- **Blocker:** nút Save không tới được; nội dung quan trọng bị che/không đọc; form mất dữ liệu; account leak; không thể thao tác bằng accessibility service cần hỗ trợ.
- **High:** trạng thái đồng bộ chỉ có màu; contrast thấp ở text bắt buộc; focus order nghiêm trọng.
- **Medium:** spacing/lệch dòng, icon kém cân đối nhưng vẫn dùng được.
- **Low:** sai khác visual rất nhỏ do antialiasing không ảnh hưởng đọc/chạm.

Severity phải theo tác động người dùng và rủi ro nghiệp vụ, **không chỉ số pixel diff**.

## 17. Test architecture: cấu hình, fixture và khôi phục môi trường sạch

### 17.1. Một screen, nhiều tầng test

~~~mermaid
flowchart TD
    FX["Stable FieldNotes UI fixture"] --> PRE["Compose/SwiftUI Previews"]
    FX --> COM["Component/semantics tests"]
    FX --> GOLD["Screenshot/golden tests"]
    FX --> E2E["UI interaction tests"]
    E2E --> DEV["Real OS keyboard/window/theme/a11y"]
    E2E --> REP["Fake or staging Repository"]
    REP --> LED["Durable draft/operation ledger tests"]
~~~

**Tất cả dùng chung ý nghĩa dữ liệu**, nhưng mỗi tầng có oracle khác nhau. Test-only repository nên tách khỏi production credentials/PII.

### 17.2. Fixture FieldNotes có ngữ nghĩa

~~~text
Report ID: R-101
Draft ID: D-17
Title: "Kiểm tra trạm bơm theo kế hoạch bảo trì"
Location label: "Vị trí thiết bị đang được kiểm tra"
Sync status: "Đã lưu trên thiết bị, đang chờ đồng bộ"
Validation: "Vui lòng nhập mô tả trước khi gửi biên bản"
Action 1: "Lưu bản nháp"
Action 2: "Gửi biên bản"
Owner: app test account A
Save operation: OP-17
~~~

Không dùng customer report thật; title và status đều cố ý dài để tạo pressure lên layout.

### 17.3. Test configuration nên rõ và giới hạn

~~~text
TestConfig:
  preferredTheme = LIGHT | DARK | FOLLOW_SYSTEM
  typographyOverride = DEFAULT | LARGE | ACCESSIBILITY
  constrainedWindow = width/height fixture (component only)
  locale = vi-VN or selected test locale
  backend = fake deterministic or isolated staging
  animations = disabled only in screenshot profile if needed
~~~

Các trường là **mô hình cấu hình**, không API built-in. Không để production build lắng nghe public arguments để cấp bypass server authorization hoặc tải dữ liệu nhạy cảm giả.

### 17.4. Reset và teardown

Nếu test thay settings toàn hệ thống trên device/emulator:

- Ghi lại original font/display size, appearance và accessibility settings.
- Áp test setting có kiểm chứng, xác nhận UI effective value.
- Chạy case, thu evidence.
- **Restore original settings** trong teardown hoặc dùng dedicated test profile.
- Nếu restore thất bại, báo blocker/contamination cho ca sau.

Không để một test font lớn ảnh hưởng hàng loạt tests khác rồi chẩn đoán sai nguyên nhân.

### 17.5. Không test dark mode bằng thay trạng thái backend

Theme toggle **không được sinh** network mutations hoặc database save. Spy ViewModel/repository:

~~~text
Given draft D-17 dirty, saveCount=0.
When app theme changes Light -> Dark -> Light.
Expected:
  title unchanged;
  saveCount remains 0;
  layout adapts and foreground/background update.
~~~

Nếu app có auto-save theo text input, test ở lúc **không có edit event mới** để phân biệt mutation không chủ đích do theme.

### 17.6. State holder phải độc lập với layout branch

Khi UI chuyển từ một cột sang hai cột, form state nên được giữ bởi owner phù hợp (ViewModel/ObservableObject/repository). Đừng nhúng mutation vào constructor của một pane hoặc network fetch trong Composable/SwiftUI body. Test event count và draft text trước/sau resize.

### 17.7. Screenshot và semantics có data minimization

Ảnh chụp có thể chứa report title, vị trí hoặc preview hình ảnh; cần fake asset và redaction. Trong CI, lưu screenshots theo quyền hạn, retention và debug purpose. Không dán payload chứa token, email hay tọa độ thật vào ticket công khai.

### 17.8. Test OS configuration là hành động có tác động môi trường

Thay font scale/appearance trên thiết bị có thể kích hoạt activity/scene updates hoặc restart. Không giả mọi OEM và iOS version xử lý hoàn toàn giống nhau. Dùng môi trường có thể reset và ghi **thời điểm, setting, OS, app state**. Test-only UI injection cung cấp kiểm tra logic nhanh nhưng **không thay real OS test**.

### 17.9. CI split test groups

~~~text
Fast PR checks:
  semantic contracts + component previews/goldens
  compact/large font + light/dark test fixtures

Nightly/integration:
  Android Compose/Views UI tests, iOS XCUITest
  keyboard, locale, orientation, selected OS versions

Release/manual device:
  max system font / display zoom, TalkBack/VoiceOver
  foldable/iPad multitasking, dynamic color, system bars
  draft preservation and real appearance transitions
~~~

Phân tầng giúp CI khả thi nhưng phải có đường đưa release blockers vào test runner phù hợp; không bỏ mãi ca khó vì “manual”.

### 17.10. Báo cáo cần ghi dấu vết thực

~~~text
Case ID:
Platform, app build, OS, SDK/test framework version:
Font scaling setting and how it was applied:
Theme mode and how it was applied:
Actual window width/height and insets:
Locale, keyboard, assistive tech:
Initial state / user action:
Expected visual, accessibility, and domain outcome:
Actual screenshots/semantics/action traces:
PASS / FAIL / NOT RUN:
Known limitations:
~~~

Điều kiện rõ giúp người khác tái hiện một lỗi chỉ xuất hiện khi **font lớn + dark mode + cửa sổ hẹp + keyboard mở**.

## 18. Ma trận 72 ca UI01–UI72: typography, theme, kích thước và accessibility

**Đây là danh sách ca kiểm thử cần thực hiện, không phải kết quả đã chạy.** Mỗi case cần environment, effective font/category, theme, window width/height, fixture, action và Expected/Actual/evidence. Các ca có before-state riêng, không cộng dồn kết quả hay giả trạng thái ca trước đã chạy.

### 18.1. UI01–UI08: Android font scaling và nội dung

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI01** | Android Compose form, font default, width compact. | Label, title, status và Save readable/reachable; baseline metadata đầy đủ. |
| **UI02** | Android Compose font large tại width hẹp. | Text wrap/scroll, không clip nhãn và validation quan trọng. |
| **UI03** | Android font size lớn nhất Settings cho device test. | Save và toàn bộ trường vẫn truy cập được, không yêu cầu giảm font. |
| **UI04** | Android display size phóng to, font default. | Layout theo effective window dp, không giả display size = font scale. |
| **UI05** | Compose `Row` title rất dài + trailing icon. | Label có space/wrap, icon không bị đẩy ra ngoài hoặc chồng. |
| **UI06** | TextField error dài, font trợ năng. | Error message không đè trường kế hoặc mất nội dung. |
| **UI07** | RecyclerView Views/XML với `sp` lớn, row dài. | Item height thích nghi, scroll tới cuối, không clipping/reuse artifacts. |
| **UI08** | Font tăng + title tiếng Việt nhiều dấu/emoji. | Glyph/dấu đầy đủ, line spacing không cắt. |

### 18.2. UI09–UI16: Android dark mode và màu

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI09** | System Light, app Follow System. | Foreground/background semantic light palette hợp lệ. |
| **UI10** | System Dark, app Follow System. | Text/icons/status/surface đủ tương phản, không dark-on-dark. |
| **UI11** | Light → Dark khi D-17 chưa lưu. | Draft không đổi, không tạo SaveDraft command mới. |
| **UI12** | Dark → Light khi sheet/error dialog mở. | Dialog/native bars theo theme, action vẫn chạm được. |
| **UI13** | Android 12+ dynamic color với palette khác nhau. | Color roles/contrast/status hợp lệ; không phụ thuộc một wallpaper. |
| **UI14** | Disabled/placeholder/error text trên dark/elevated surface. | Contrast phù hợp vai trò, error không truyền chỉ bằng màu. |
| **UI15** | Dark mode với ảnh chứng cứ/PNG logo transparent. | Ảnh không bị invert sai; logo/icons không biến mất. |
| **UI16** | Edge-to-edge dark mode, system bars/gesture navigation. | System icon contrast phù hợp, content/action không bị insets che. |

### 18.3. UI17–UI24: Android window size, orientation và keyboard

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI17** | Responsive layout tại width dưới breakpoint 1dp. | Compact branch, content và Save reachable. |
| **UI18** | Window width đúng breakpoint. | Branch theo contract, không crash/nhảy mất state. |
| **UI19** | Window width trên breakpoint 1dp. | Expanded branch, panes có đủ chiều rộng/scroll. |
| **UI20** | Tablet chia đôi cửa sổ còn compact. | Không ép expanded/two-pane chỉ vì device là tablet. |
| **UI21** | Foldable hinge tách khu vực UI. | Không đặt action lên hinge; layout theo posture/window. |
| **UI22** | Portrait → landscape ở font lớn. | Draft/selection giữ đúng, không chồng controls. |
| **UI23** | Compact landscape + IME mở + font lớn. | Focused field/Save có thể scroll và nhấn. |
| **UI24** | Gesture nav/3-button nav + bottom sheet. | Insets không padding trùng hoặc che bottom actions. |

### 18.4. UI25–UI32: Android automation, screenshots và lifecycle

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI25** | Compose `@Preview` width hẹp + fontScale test. | Preview render đúng fixture, chưa gọi device PASS. |
| **UI26** | Compose rule override LocalDensity large font. | Node Save tồn tại, click đúng một lần; nêu giới hạn system scaling. |
| **UI27** | UI test scroll đến Save trên màn hình có nhiều field. | Save thực sự displayed/actionable sau scroll. |
| **UI28** | Screenshot light/dark với fixture R-101 ổn định. | Diff đúng expected; baseline được review, không auto-accept. |
| **UI29** | Screenshot font lớn, locale vi-VN. | Không clip status/validation, contrast/semantics được test bổ sung. |
| **UI30** | Activity recreation khi theme/font config đổi. | State/draft giữ theo policy, không duplicate save/fetch do UI rebuild. |
| **UI31** | Real Android system font setting thay khi app active. | Effective text scaling/OS config đúng; không suy từ component-only test. |
| **UI32** | Accessibility Scanner/TalkBack ở font lớn. | Labels, roles, traversal và controls đúng trên thiết bị thử. |

### 18.5. UI33–UI40: iOS SwiftUI/UIKit Dynamic Type

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI33** | SwiftUI `.body`/`.title2` at default Dynamic Type. | Layout baseline và semantic text style đúng. |
| **UI34** | SwiftUI Accessibility Dynamic Type trong narrow window. | Title/status wraps, Save không bị cắt/che. |
| **UI35** | Dynamic Type largest available setting on iOS device. | Mọi field/action quan trọng reachable, scroll hợp lệ. |
| **UI36** | `@ScaledMetric` icon + body text. | Alignment/hit target ổn ở cỡ nhỏ/lớn; không icon overlap. |
| **UI37** | UIKit UILabel preferredFont + adjustsFontForContentSizeCategory. | Font thay theo category, không fixed-height clipping. |
| **UI38** | UIKit custom UIFontMetrics fallback, glyph Việt/emoji. | Scaling/fallback phù hợp, dấu không mất. |
| **UI39** | UIKit stack horizontal với label dài. | Reflow/constraints không nén mất action. |
| **UI40** | UITextView nhiều dòng, keyboard, Accessibility size. | Cursor, text, validation và Save usable. |

### 18.6. UI41–UI48: iOS dark mode, iPad và window resize

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI41** | iOS Light appearance và semantic colors. | On-background text/readability đúng. |
| **UI42** | iOS Dark appearance, card/sheet/toolbar. | Không low-contrast hoặc mixed-host theme mismatch. |
| **UI43** | Theme change khi đang sửa D-17. | Không mất text/caret theo UX, không emit Save. |
| **UI44** | Increase Contrast/Reduce Transparency profile. | Content/controls remain legible in supported settings. |
| **UI45** | iPad regular → compact Split View. | Layout thay, selected report/draft giữ đúng. |
| **UI46** | iPad Stage Manager window resize liên tục. | Controls reachable, không memory/data leak hoặc nav sai. |
| **UI47** | iPhone narrow landscape + Dynamic Type lớn + keyboard. | Save và focused field reachable, safe area đúng. |
| **UI48** | Two iPad scenes, resize S1 trong khi S2 đang mở detail. | S2 không bị tự navigate/focus vì effects của S1. |

### 18.7. UI49–UI56: XCUITest, accessibility và keyboard

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI49** | XCUITest test-only launch arguments for dark/large typography. | App xác nhận effective override; không giả đã thay OS Settings. |
| **UI50** | XCUITest scroll tới `save-draft` rồi tap. | Nút hittable, đúng một save intent/receipt trong test environment. |
| **UI51** | XCUITest text entry khi keyboard mở. | Field nhận ký tự, Save accessible sau scroll. |
| **UI52** | XCUITest với direct system appearance change. | Chỉ PASS nếu real setting thực sự đổi và được quan sát; khác app-only toggle. |
| **UI53** | VoiceOver trên iPhone, Dynamic Type Accessibility. | Label/role/state đúng, focus order hợp lý. |
| **UI54** | VoiceOver trong modal/bottom sheet dài. | Không focus trap; nội dung và action scroll tới được. |
| **UI55** | External keyboard/switch control ở form. | Focus visible, traversal và Activate hoạt động. |
| **UI56** | XCUITest screenshots/attachments từ fake data. | Evidence không chứa token, tài khoản thật hoặc ảnh nhạy cảm. |

### 18.8. UI57–UI64: visual correctness và cross-platform

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI57** | Body text foreground/background normal/dark. | Tương phản được đo theo pair render thực, đáp ứng ngưỡng đã chọn. |
| **UI58** | Error/disabled/placeholder với alpha/blur. | Contrast audit trên màu sau compositing, không chỉ design token. |
| **UI59** | Pending/Failed/Success status giảm phân biệt màu. | Text/icon/semantics vẫn đủ xác định trạng thái. |
| **UI60** | Golden baseline khác vì font raster/OS. | Review diff trước update; không auto-accept noise hay cắt text. |
| **UI61** | Flutter widget MediaQuery TextScaler large + dark. | Không overflow, actions reachable; test OS riêng. |
| **UI62** | React Native allowFontScaling/Flexbox long text. | Không tắt scaling toàn app, data/action đúng trên hai OS. |
| **UI63** | KMP shared state pass nhưng UI native chưa test. | Report tách SHARED PASS và PLATFORM UI NOT RUN. |
| **UI64** | WebView dark CSS + native toolbar, font scaling. | Theme/viewport/focus đồng bộ theo contract, không mixed contrasts. |

### 18.9. UI65–UI72: state preservation, performance và release

| ID | Điều kiện/thao tác | Expected |
| --- | --- | --- |
| **UI65** | Theme toggles Light → Dark → Light với D-17 dirty. | Text giữ nguyên, saveCount không tăng. |
| **UI66** | Compact ↔ expanded layout branch với draft D-17. | Selection/form state vẫn đúng, không constructor fetch/save trùng. |
| **UI67** | Font tăng làm list rows đổi chiều cao khi scroll. | Scroll/item focus không nhảy tới record khác ngoài policy. |
| **UI68** | Form mở keyboard khi cửa sổ hẹp và text dài. | Save và validation accessible, no hidden mandatory control. |
| **UI69** | App account A → B trong khi layout resize/theme đổi. | Không thấy R-101 của A dưới B; repository/backend scopes riêng. |
| **UI70** | Theme/window resizing liên tục trên device mục tiêu. | Không có performance regression nghiêm trọng, không leak ViewModel/Scene. |
| **UI71** | Component/golden PASS nhưng TalkBack/real font chưa chạy. | Báo chính xác các tầng NOT RUN, không claim full accessibility PASS. |
| **UI72** | Release readiness với critical cases và evidence. | Chỉ release khi blocker rõ và có coverage thực cho font/theme/window rủi ro cao. |

### 18.10. Mẫu evidence riêng cho UI47

~~~text
Case: UI47
Platform: iOS, device/simulator and iOS build recorded
Window: compact landscape, measured bounds recorded
Dynamic Type: Accessibility category recorded
Theme: Dark
Keyboard: open, Vietnamese
Fixture: FieldNotes D-17, long title and error label
Action:
  focus title field;
  type text;
  scroll to Save Draft;
  tap Save once.
Expected:
  field focused/visible;
  no clipped mandatory validation;
  Save hittable;
  no draft lost and one save intent.
Actual: ...
Evidence: XCUITest trace + screenshot + state receipt
Result: PASS / FAIL / NOT RUN
Unverified: real VoiceOver if not tested separately
~~~

**Một case chứa nhiều điều kiện cần ghi tất cả hiệu lực thật**; nếu chỉ có SwiftUI preview thì không được báo XCUITest keyboard PASS.

### 18.11. Chọn ca phát hành có rủi ro cao

Khi thời gian hoặc thiết bị hạn chế, ưu tiên **UI02–UI04, UI10–UI16, UI20–UI24, UI31–UI32, UI34–UI35, UI42–UI48, UI50–UI55, UI57–UI59, UI65–UI72**. Các ca chỉ áp dụng khi sản phẩm hỗ trợ (như foldable, Stage Manager hoặc WebView) được ghi **N/A có lý do**, không tráo N/A với PASS.

### 18.12. Ma trận không phải checklist kết luận sẵn

Nếu chưa chạy UI01–UI72, tất cả đều là **planned**. Không điền Actual bằng Expected hoặc dùng ảnh minh họa của tài liệu thay device evidence. Từng ca **PASS/FAIL/NOT RUN/N/A** có tiêu chí phân biệt; blocker thật phải được ưu tiên giải quyết trước khi phát hành.

## 19. Bài thực hành FieldNotes: UI vẫn dùng được khi điều kiện hiển thị thay đổi

### 19.1. Mục tiêu và bộ fixture độc lập

Xây **màn hình biên bản hiện trường** với form nhập tiêu đề, vị trí, mô tả lỗi, trạng thái đồng bộ, một ảnh minh họa và hai actions **Lưu bản nháp** / **Gửi biên bản**. Màn hình phải hỗ trợ responsive, light/dark và font scaling. Mỗi nhánh bài tập bắt đầu lại với fixture riêng; **không cộng dồn thao tác lưu của kịch bản này vào kịch bản khác**.

| Thuộc tính | Giá trị giả định | Ý nghĩa |
| --- | --- | --- |
| Account | Test user A | Không chứa thông tin nhận dạng thật. |
| Report ID | `R-101` | Chỉ là ID fixture. |
| Draft ID | `D-17` | Form đang sửa, chưa ghi lên server. |
| Title ban đầu | “Kiểm tra trạm bơm theo kế hoạch bảo trì” | Cố ý dài. |
| Location label | “Vị trí thiết bị đang được kiểm tra” | Test text wrap. |
| Sync status | “Đã lưu trên thiết bị, đang chờ đồng bộ” | Test thông điệp nhiều dòng. |
| Validation error | “Vui lòng nhập mô tả trước khi gửi biên bản” | Test error dài. |
| Action save | “Lưu bản nháp” | Phải chạm được ở mọi profile đã hỗ trợ. |
| Action submit | “Gửi biên bản” | Không được vô tình kích hoạt khi test Save. |
| Operation ID | `OP-17` | Chỉ được tạo khi user thật sự gọi Save. |
| Save spy count | 0 trước mỗi nhánh | Chứng minh theme/resize không tự save. |
| Media | Placeholder ảnh công trường 16:9 | Không chứa ảnh thực. |

Mọi trạng thái mạng trong bài dùng fake repository hoặc isolated staging API. **Không sử dụng tài khoản/prod backend hay ảnh nhạy cảm** chỉ để tạo screenshot.

### 19.2. Phần A — Thiết kế screen cho font lớn

Đầu vào:

~~~text
Android fixture:
  window content width = 320dp
  fontScale test override = 2f
  theme = light
  keyboard = closed

iOS fixture:
  content width = 320pt
  Dynamic Type = accessibility3 (test override)
  appearance = light
  keyboard = closed
~~~

**Android 2f và iOS accessibility3 không là cùng một kích thước font**, đây là hai profile nền tảng độc lập. Tạo UI sao cho các label/validation/status có thể wrap, form scroll được và Save reachable. Viết test assert text semantic, screenshot layout và thao tác scroll/tap.

**Bài nộp A:** ảnh render từ mỗi nền tảng, đoạn mô tả những controls cần scroll, và Actual liệu có clipping/overlap hay không. Nếu chỉ làm Preview, ghi **PREVIEW**, không ghi **DEVICE**.

### 19.3. Phần B — So sánh dark/light với cùng dữ liệu

~~~text
Before:
  D-17 title unchanged, saveCount=0, no network call.
Action:
  render Light;
  render Dark;
  render Light again.
Expected:
  title/status/validation unchanged;
  saveCount still 0;
  semantic colors adapt;
  text, icons and active/disabled controls readable.
~~~

Kiểm tra contrast trên **màu thực sau alpha**, khác biệt foreground/background và trạng thái Pending/Failed/Success có **label + icon**, không chỉ color dot.

**Bài nộp B:** before/after screenshots, contrast observations, event trace và giải thích vì sao screenshot giống baseline chưa đủ chứng minh screen reader order.

### 19.4. Phần C — Android breakpoint

Cho ví dụ layout có điều kiện width dưới 600dp dùng một cột, từ 600dp dùng nhiều panes. Chạy các fixture riêng:

~~~text
C1: width 599dp, font large, dark.
C2: width 600dp, font large, dark.
C3: width 601dp, font large, dark.
~~~

**Expected:** branch đúng theo code, Save nằm trong vùng truy cập được, không có content overlap, title D-17 giữ nguyên qua resize. Bắt bug **width=600 vừa đúng breakpoint** mà preview ít khi thử.

### 19.5. Phần D — Keyboard và landscape

~~~text
Before:
  D-17 editing, title has long text.
Action:
  rotate to landscape or use constrained low-height window;
  focus title field and open software keyboard;
  scroll to validation error and Save;
  tap Save.
Expected:
  caret/field visible;
  Save reachable and receives exactly one tap;
  keyboard does not cause wrong "Gửi" action;
  draft text remains intact.
~~~

Khi keyboard đóng, chụp lại layout; khi keyboard mở, chụp bằng device automation nếu môi trường cho phép. **Đừng giả Preview có keyboard tương đương IME thực**.

### 19.6. Phần E — iPad / tablet split-screen

Hai nhánh độc lập:

**E1 — Android tablet split:** Window compact dù device là tablet, responsive layout chuyển một cột; không che report title và Save.

**E2 — iPad Split View/Stage Manager:** App scene từ regular sang compact; selected R-101 và draft D-17 giữ nguyên; không navigate sang report khác. Nếu không có thiết bị/hỗ trợ phù hợp, ghi N/A hoặc NOT RUN tùy mục tiêu thay vì giả pass bằng Xcode Preview.

### 19.7. Phần F — Cỡ chữ cực đại với TalkBack/VoiceOver

~~~text
Before:
  app installed, form D-17 and error message visible.
Action:
  enable largest text size available on target OS;
  enable TalkBack or VoiceOver;
  traverse form from title -> location -> error -> Save -> Submit.
Expected:
  labels/roles/status fully announced;
  focus order makes sense;
  action not skipped;
  no inaccessible offscreen field;
  no reliance on status color alone.
~~~

**Bài nộp F:** test environment (OS, device, exact size), issues, screenshots/recording khi chính sách bảo mật cho phép. Semantics tests riêng không đủ để ghi SCREEN_READER PASS.

### 19.8. Phần G — Thay appearance khi đang sửa và giữ draft

~~~text
Before:
  D-17 title = "Kiểm tra trạm bơm - bản sửa",
  saveCount=0,
  cursor near end.
Action:
  OS/app theme Light -> Dark;
  window narrow -> wide -> narrow.
Expected:
  draft text identical;
  no new save/submit command;
  cursor/focus restored according to documented policy;
  status and validation still readable.
~~~

Sự kiện theme/resize **không là user intent Save**. Nếu app có auto-save, test cần phân biệt save do **edit event** đã diễn ra trước đó với save phát sinh chỉ vì layout change.

### 19.9. Phần H — Hai cửa sổ/tài khoản và privacy

User A đang xem R-101; app đổi sang user B trong khi chuyển cửa sổ/theme. Expected không còn nội dung R-101 của A trong màn hình B dù chỉ một frame; background save của A không chạy bằng credential B. Bài này cần **ViewModel/state holder guard + Room/cache owner scope + backend authenticated ACL tests**. Một UI screenshot đã ẩn R-101 không tự chứng minh DB/API an toàn.

### 19.10. Phần I — Visual regression

Tạo **ít nhất sáu baselines độc lập**:

| Baseline | Nền tảng | Font/theme/width |
| --- | --- | --- |
| A1 | Android component | Default/light/compact. |
| A2 | Android component | Large/dark/narrow. |
| A3 | Android component | Large/light/expanded. |
| I1 | SwiftUI preview/test | Default/light/compact. |
| I2 | SwiftUI preview/test | Accessibility3/dark/narrow. |
| I3 | SwiftUI preview/test | Accessibility large/light/regular. |

Mỗi baseline phải có fixture/time/locale/version; khi golden diff, **review clipping và semantic expectations**, không auto-accept. Thêm một iOS/Android device screenshot nếu có để đối chiếu system bars và keyboard.

### 19.11. Phần J — Viết report phân tầng

~~~text
Profile: Android compact large-text dark.
Component Preview:
  Expected: label wraps, Save visible after scroll.
  Actual: ...
  Result: PASS / FAIL / NOT RUN.

Compose UI:
  Expected: Save tapped once, semantics correct.
  Actual: ...
  Result: PASS / FAIL / NOT RUN.

Android real OS font Settings:
  Expected: whole app scales, keyboard/IME valid.
  Actual: ...
  Result: PASS / FAIL / NOT RUN.

TalkBack:
  Expected: labels/role/reading order correct.
  Actual: ...
  Result: PASS / FAIL / NOT RUN.
~~~

Không dùng một cờ **“Font large tested = true”** che đi các tầng chưa chạy.

### 19.12. Worksheet tự làm

~~~text
1. Why is 320dp Android not necessarily equal to 320pt iOS?
2. What remains visible/reachable at largest text?
3. What changes when width crosses 600dp in this fixture?
4. Why might max font + keyboard + landscape fail?
5. Can a screenshot prove VoiceOver reading order?
6. How do you detect text clipped without losing semantics?
7. Should theme switching create SaveDraft operation OP-17?
8. Does iPad device imply expanded window layout?
9. How to test status without only red/green colors?
10. What can you claim if only previews/goldens ran?
11. How to preserve D-17 on compact/expanded transition?
12. Which platform/device tests remain NOT RUN?
~~~

### 19.13. Tự đối chiếu kết quả mong đợi

- **A:** Hai profile riêng, text wrap/scroll đủ, Save reachable; không đồng nhất multiplier Android với Dynamic Type iOS.
- **B:** Palette đổi nhưng title/operation count không đổi, contrast/semantics được đánh giá riêng.
- **C:** 599dp vào compact, 600/601dp vào expanded theo **fixture condition**, không mất draft hoặc overlap.
- **D:** Focused text, Save reachable khi keyboard mở và landscape thấp; đúng một Save intent.
- **E:** Window size thực quyết định layout; iPad/tablet có thể compact; draft và route giữ đúng.
- **F:** Screen reader đọc đủ label/role/status, traversal hợp lý; phải chạy thực mới kết luận PASS.
- **G:** Theme/resize không tự gửi Save; state holder giữ D-17.
- **H:** Không lộ report account A dưới B; UI test không thay backend ACL.
- **I:** Goldens được review có metadata và diff; khác font raster không tự là bug, clipping thì phải sửa.
- **J:** Chỉ tầng có Actual/evidence mới PASS, phần chưa chạy NOT RUN.

**Đây là expected cho tình huống giả**, không phải xác nhận bài thực hành đã chạy. Người học tự điền Actual, lỗi phát hiện và kế hoạch sửa từ test runner/thiết bị của mình.

## 20. Checklist nghiệm thu, runbook chẩn đoán và tiêu chí release

### 20.1. Typography và khả năng đọc

- [ ] Font size/Dynamic Type thật được thử ở default, large và mức accessibility lớn nhất trong phạm vi hỗ trợ.
- [ ] Android dùng `sp`/typography roles và không tự double-scale font.
- [ ] iOS dùng Dynamic Type text styles, `UIFontMetrics`/scalable custom fonts khi phù hợp.
- [ ] Label, value, error, trạng thái đồng bộ và action text có thể wrap/scroll.
- [ ] Màn hình không phụ thuộc fixed-height rows cắt chữ khi font lớn.
- [ ] Tiếng Việt nhiều dấu, emoji và chuỗi dài không bị cắt glyph.
- [ ] Nội dung quan trọng không ellipsize mà không có đường xem đầy đủ.
- [ ] Buttons/trailing icons không chồng text khi font lớn.
- [ ] Disabled, empty, error states vẫn có lời giải thích đọc được.
- [ ] Placeholder không là nhãn duy nhất của trường nhập.
- [ ] Dynamic Type/iOS categories không bị giới hạn tùy tiện chỉ để giữ layout.
- [ ] Tests phân biệt actual OS Settings với component override.

### 20.2. Light/dark appearance và tương phản

- [ ] Từng màn hình hỗ trợ Light/Dark đúng policy Follow System/app override.
- [ ] Android Material roles như onSurface/onPrimary/error dùng đúng foreground/background.
- [ ] iOS system semantic colors và Asset Catalog Any/Dark variants được áp đúng.
- [ ] Contrast audit dựa màu thực sau opacity, overlay, blur và elevation.
- [ ] Normal/large text và non-text status controls có threshold theo role/standard đã chọn.
- [ ] Loading, pending, failed, success không được truyền chỉ bằng màu.
- [ ] Focus/caret/selection, disabled controls, hints và error banners readable.
- [ ] System status/navigation bars, dialogs, bottom sheets dùng foreground phù hợp.
- [ ] Logo/ảnh chứng cứ không bị dark-mode invert làm biến dạng nội dung.
- [ ] Android dynamic color palettes được kiểm trên nhiều biến thể nếu app opt-in.
- [ ] iOS Increase Contrast/Reduce Transparency được kiểm nếu thuộc supported accessibility profile.
- [ ] Theme toggle không tự phát network mutation/SaveDraft.

### 20.3. Window size, orientation và insets

- [ ] Layout dựa **available window size**, không chỉ device label hoặc full-screen dimensions.
- [ ] Có compact/medium/expanded hoặc breakpoint policy cụ thể.
- [ ] Thử width **below/exactly/above** breakpoint.
- [ ] Thử tablet split-screen hoặc iPad multitasking nếu sản phẩm hỗ trợ.
- [ ] Foldable hinge/posture không che nút hay chia nội dung sai khi hỗ trợ.
- [ ] Landscape và viewport thấp được thử cùng font lớn.
- [ ] Keyboard/IME mở, focused field vẫn visible và scroll được.
- [ ] Save/Submit action hit targets không bị overlay/inset che.
- [ ] Safe area/system bars/edge-to-edge padding không double-inset.
- [ ] Navigation rail/sidebar/bottom bar không chồng content.
- [ ] Chuyển một cột ↔ nhiều cột giữ draft/selected report/scroll theo UX policy.
- [ ] Multi-scene windows có navigation/focus riêng, không cross-scene side effects.

### 20.4. Android UI testing

- [ ] Compose Previews có fontScale/widthDp/uiMode test fixtures đúng.
- [ ] Preview dùng **actual app theme**, không vô tình dùng MaterialTheme default sai palette.
- [ ] Compose UI tests có semantics tags/labels phù hợp.
- [ ] Text semantics được kết hợp visual clipping inspection, không chỉ assert tồn tại.
- [ ] LocalDensity override được phân biệt với real Android font settings.
- [ ] UI test thực hiện scroll để tìm Save khi font lớn.
- [ ] Views/XML TextView/RecyclerView được test nếu app còn sử dụng.
- [ ] Rotation/Activity recreation không làm duplicate jobs hoặc mất draft.
- [ ] Real process death test riêng, không tráo ActivityScenario.recreate.
- [ ] TalkBack/Accessibility Scanner tests có evidence khi được yêu cầu.
- [ ] Screenshots/goldens có stable fixture, review diffs và OS metadata.
- [ ] Gesture navigation và navigation bar variants được thử khi cần.

### 20.5. iOS UI testing

- [ ] SwiftUI Dynamic Type previews có Accessibility categories, không chỉ default.
- [ ] UIKit labels dùng preferredFont/adjustsFontForContentSizeCategory khi phù hợp.
- [ ] Custom fonts có fallback/scaled metrics và glyph support.
- [ ] XCUITest có accessibility identifiers và thao tác scroll/tap.
- [ ] Test launch arguments **thực sự được app áp trong test build** trước khi báo test theme/font PASS.
- [ ] Real Settings Dynamic Type/Appearance tests được tách khỏi app-only override.
- [ ] Safe areas, keyboard focus, input scrolling hoạt động trên device/simulator phù hợp.
- [ ] iPad Split View/Stage Manager được thử trên môi trường thực sự hỗ trợ nếu feature cần.
- [ ] Multiwindow scene-specific state/navigation không leak.
- [ ] VoiceOver labels, roles, reading order và actions được kiểm.
- [ ] UIKit/SwiftUI mixed-host bars/dialogs consistent khi dark/light.
- [ ] Screenshot attachments không có user secrets/ảnh nhạy cảm.

### 20.6. Test infrastructure và reporting

- [ ] Có test-only fixture report dài, status/error dài và ảnh placeholder.
- [ ] System Settings changes được restore sau test; test account/environment tách production.
- [ ] Report ghi OS, app build, font category, theme, window, locale, keyboard và accessibility service.
- [ ] Unit/component/golden/UI/device/assistive-tech kết luận riêng.
- [ ] Visual diff được review, không auto-accept all.
- [ ] Pairwise coverage có high-risk triple cases bổ sung.
- [ ] N/A chỉ dùng cho feature không áp dụng và có lý do; NOT RUN cho test cần nhưng chưa chạy.
- [ ] Không có expected được điền giả làm actual.
- [ ] Tests UI01–UI72 được ưu tiên theo risk/feature thực tế.
- [ ] State preservation được assert cả data và số side effects.
- [ ] CI screenshot/video retention không làm lộ account hoặc dữ liệu nhạy cảm.

### 20.7. Runbook: nhãn bị cắt khi font lớn

~~~text
1. Record actual OS font category/scale, window bounds and locale.
2. Identify if clipping is caused by Text maxLines, fixed height,
   parent constraints, row weight/compression or unscrollable page.
3. Reproduce with a stable long-string fixture.
4. Inspect actual layout screenshot and accessibility tree.
5. Allow wrap/content-driven height or responsive reflow.
6. Check sibling button hit targets and keyboard viewport.
7. Add component/golden test + device test.
8. Verify unchanged form data and event count after resize.
~~~

Không chữa bằng cách **tắt font scaling** trên cả màn hình. Một chỗ cắt thường là tín hiệu parent constraint/scroll ownership sai, cần sửa ở layout chứ không chỉ giảm `fontSize`.

### 20.8. Runbook: dark mode làm icon hoặc lỗi biến mất

~~~text
1. Record actual light/dark mode, dynamic palette, OS and screen.
2. Inspect rendered foreground/background after alpha/surface.
3. Check hardcoded Color.Black/Gray/White or CGColor caching.
4. Check disabled/placeholder/pressed/focus states separately.
5. Verify status has semantic text/icon, not only color.
6. Inspect dialogs, navigation bars and system icons.
7. Fix semantic color tokens or appearance asset variants.
8. Add light/dark screenshot + contrast and semantics tests.
~~~

Một ảnh thấy icon đã sáng trở lại **không chứng minh** trạng thái error được VoiceOver/TalkBack mô tả đúng; cần kiểm hai tầng.

### 20.9. Runbook: nút Save bị bàn phím che

~~~text
1. Record window width/height after IME and safe insets.
2. Reproduce at large font and landscape/compact window.
3. Identify scroll owner and whether bottom action respects IME.
4. Check nested scroll, constrained parents and keyboard resizing.
5. Focus field and attempt realistic user scroll/tap.
6. Move or inset action appropriately without double-padding.
7. Assert one SaveDraft intent and no wrong Submit action.
8. Retest with alternate navigation mode/keyboard when relevant.
~~~

Không đặt một fixed global bottom padding bằng chiều cao keyboard đo từ một thiết bị, vì IME height thay đổi theo ngôn ngữ/OS và kiểu bàn phím.

### 20.10. Runbook: mất draft khi xoay máy hoặc resize iPad

~~~text
1. Identify state owner and whether it changes with layout branch.
2. Check ViewModel/ObservableObject lifetime and view identity.
3. Record text before and after compact/expanded transition.
4. Check whether screen constructor/onAppear causes re-fetch.
5. Check whether theme/config change re-issues Save by mistake.
6. Separate in-memory recreation from process death.
7. Persist durable draft through repository if product requires.
8. Add UI state + repository tests, including account switch.
~~~

**Layout state không nên sở hữu business draft duy nhất**, nhất là khi hai responsive branches được thay thế.

### 20.11. Runbook: screenshot tests flaky

~~~text
1. Verify stable build, OS, font renderer and density.
2. Fix locale, date, random IDs, images and backend responses.
3. Wait for intended stable frame; disable test-only animations.
4. Check baseline device/toolchain metadata.
5. Separate expected typography change from rendering noise.
6. Review any clipping/contrast/semantics regressions.
7. Approve new baseline with reviewer and reason.
8. Never silently auto-accept all screenshot changes.
~~~

### 20.12. Các câu hỏi chặn phát hành

1. Người dùng tăng font tới mức trợ năng có còn đọc được nội dung quan trọng và tới nút Lưu không?
2. Dark theme có làm error/disabled/placeholder mất tương phản hay không?
3. Người dùng có hiểu pending/success/failed khi không phân biệt được màu không?
4. Một tablet ở split-screen compact có bị ép layout hai cột không?
5. Keyboard mở ở landscape có che Save mà không scroll đến được không?
6. Theme switching hay screen resizing có tự tạo Save/Submit command không?
7. Có test View/XML nếu app vẫn còn màn hình legacy không?
8. Có kết quả **VoiceOver/TalkBack thực** nếu ứng dụng tuyên bố hỗ trợ không?
9. Screenshot golden được review hay CI đã tự chấp nhận mọi thay đổi?
10. Test trên OS/device thật có được phân biệt với Preview và test injection không?
11. iPad/foldable đa cửa sổ có làm mất draft, selection hoặc lộ dữ liệu account khác không?
12. Ca chưa chạy được báo NOT RUN và được đánh giá rủi ro trước release chưa?

Nếu câu trả lời chưa có evidence cho những thao tác thiết yếu, đừng đánh dấu **UI testing production-ready** chỉ vì một ảnh chuẩn mặc định vẫn giống mockup.

## 21. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 21.1. Android UI, text, theme và adaptive layouts

- [Android Developers — Text in Compose](https://developer.android.com/develop/ui/compose/text): typography, text layout, text fields.
- [Android Developers — Material Design 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3): color roles, typography, theming.
- [Android Developers — Compose Preview](https://developer.android.com/develop/ui/compose/tooling/previews): preview parameters, environment và toolchain.
- [Android Developers — Testing in Jetpack Compose](https://developer.android.com/develop/ui/compose/testing): Compose test rule, semantics và interaction.
- [Android Developers — Adaptive layouts in Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive): thích nghi theo window sizes/adaptive layouts.
- [Android Developers — Window insets in Compose](https://developer.android.com/develop/ui/compose/system/insets): IME, system bars, safe drawing, edge-to-edge.
- [Android Developers — Dark theme](https://developer.android.com/develop/ui/views/theming/darktheme): Android day/night behavior và theming.
- [Android Developers — Support different screen sizes](https://developer.android.com/guide/topics/large-screens): window sizes, large screens và adaptive testing.
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): accessibility labels, interactive targets và services.
- [Android Developers — Test your app](https://developer.android.com/training/testing): local tests, instrumentation, UI automation, test strategy.
- [Android Developers — RecyclerView](https://developer.android.com/develop/ui/views/layout/recyclerview): list item behavior và reusable views.

**Lưu ý Android:** Android font scaling (gồm non-linear scaling trên các OS mới), Compose/Material/WindowManager APIs, edge-to-edge policies và test tooling có thể thay đổi theo phiên bản. Kiểm tra tài liệu đúng với **Android API level, Compose BOM, Material3/AndroidX versions và thiết bị** đang phát triển; không giả một multiplier hoặc WindowSizeClass branch cố định cho mọi máy.

### 21.2. Apple SwiftUI/UIKit, Dynamic Type, appearance và testing

- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui): view layout, environment, adaptive UI.
- [Apple Developer — DynamicTypeSize](https://developer.apple.com/documentation/swiftui/dynamictypesize): Dynamic Type categories trong SwiftUI.
- [Apple Developer — ScaledMetric](https://developer.apple.com/documentation/swiftui/scaledmetric): metrics tăng cùng Dynamic Type.
- [Apple Developer — ViewThatFits](https://developer.apple.com/documentation/swiftui/viewthatfits): layout phù hợp constraints.
- [Apple Developer — ColorScheme](https://developer.apple.com/documentation/swiftui/colorscheme): light/dark appearance trong SwiftUI.
- [Apple Developer — Size classes](https://developer.apple.com/documentation/swiftui/usersinterfacesizeclass): giao diện theo size class.
- [Apple Developer — UIFont](https://developer.apple.com/documentation/uikit/uifont): preferred fonts và text styles.
- [Apple Developer — UIFontMetrics](https://developer.apple.com/documentation/uikit/uifontmetrics): scaling custom type theo Dynamic Type.
- [Apple Developer — UIColor](https://developer.apple.com/documentation/uikit/uicolor): dynamic system colors/appearance.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): XCUITest, assertions, expectations, screenshots.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): thiết kế và kiểm thử accessibility trên các nền tảng Apple.
- [Apple Human Interface Guidelines — Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility): Dynamic Type, hit targets, color contrast và assistive tech guidance.
- [Apple Human Interface Guidelines — Typography](https://developer.apple.com/design/human-interface-guidelines/typography): text hierarchy, readable/scalable type.

**Lưu ý Apple:** Xcode `#Preview`, SwiftUI Dynamic Type/Observation, UIKit trait handling, scene layout, XCUITest và iPad multitasking behavior phụ thuộc OS/toolchain. Test-only `.environment(\.dynamicTypeSize, ...)` không bằng thay hệ thống Settings; phải báo đúng nguồn evidence.

### 21.3. Accessibility và contrast

- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): tham chiếu các success criteria về contrast, resize text, reflow và use of color.
- [W3C — Understanding Contrast (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html): ngưỡng tham chiếu normal/large text và ngoại lệ.
- [W3C — Understanding Non-text Contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html): graphical objects và UI component boundaries cần nhận diện.
- [W3C — Understanding Resize Text](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html): khả năng tăng cỡ chữ trong nội dung web; đọc cùng yêu cầu native platform.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, traversal, accessibility support.

**Không tự tuyên bố chứng nhận WCAG trên native Android/iOS chỉ vì dùng một vài ngưỡng contrast của nội dung web.** Cần kiểm yêu cầu pháp lý/sản phẩm tương ứng và kết hợp thử thao tác trên TalkBack/VoiceOver, keyboard, focus, colors thực.

### 21.4. Đa nền tảng và visual testing

- [Flutter — Accessibility](https://docs.flutter.dev/ui/accessibility-and-internationalization/accessibility): accessibility trên Flutter, kiểm thử theo OS.
- [Flutter — Testing overview](https://docs.flutter.dev/testing/overview): unit, widget, integration tests.
- [Flutter API — TextScaler](https://api.flutter.dev/flutter/painting/TextScaler-class.html): chính sách text scaling.
- [React Native — Text](https://reactnative.dev/docs/text): font scaling và text behavior.
- [React Native — PixelRatio](https://reactnative.dev/docs/pixelratio): density/font scale utilities.
- [Kotlin Multiplatform — Documentation](https://kotlinlang.org/docs/multiplatform.html): shared vs platform-specific testing.

Screenshot testing tools như Paparazzi/Roborazzi là **công cụ bổ sung**, không là một phần bắt buộc của API platform. Chọn theo build system/version và policy test hiện có; **đừng đưa framework mới vào chỉ để tạo ảnh** khi chưa có tiêu chí về semantics, contrast và interactions.

### 21.5. Giới hạn và tính thời điểm của ví dụ

Bài học này:

1. **Chưa chạy** Android instrumentation, Compose Preview, screenshot/golden, XCTest/XCUITest, Flutter widget, React Native integration hoặc tests trên thiết bị.
2. Các đoạn code là skeleton minh họa, có nơi bỏ imports, dependency, component placeholders và app setup.
3. Không chứng minh URL docs đều có nội dung/API signature bất biến ở mọi phiên bản; cần đối chiếu tài liệu SDK hiện hành khi triển khai thật.
4. Không thay **professional content QA ở STEP 6**, cũng không là chứng nhận accessibility hoặc compliance.
5. Không giả mọi OS cho thay font scale lên multiplier bằng nhau; không coi window width dp và iOS points là đại lượng có thể so trực tiếp theo một tỷ lệ đơn giản.
6. Test-only overrides khác thay đổi real device Settings; kết luận phải ghi môi trường và phương thức thực hiện.

### 21.6. Mười hai câu hỏi tự kiểm tra

1. **Vì sao tăng cỡ chữ không giống tăng Display size?**  
   Font scaling ưu tiên typography, display size thay bố cục/density; hai biến có thể tác động khác nhau và cần test riêng.

2. **Một tablet luôn có window expanded không?**  
   Không. Split-screen/multiwindow/foldable có thể tạo compact application window.

3. **Text tồn tại trong Compose semantics có chứng minh không bị cắt?**  
   Không. Semantics có thể chứa full string khi layout/pixel đang ellipsize hoặc bị clip.

4. **Tại sao không hardcode chiều cao row có hai labels?**  
   Font lớn làm text wrap và tăng intrinsic height; fixed height có thể cắt nhãn/status.

5. **Dark mode có phải đảo màu ảnh?**  
   Không. Sử dụng semantic foreground/background, asset variants; tránh invert ảnh chứng cứ làm sai ý nghĩa.

6. **Có thể dùng một golden screenshot để chứng minh contrast và VoiceOver không?**  
   Không. Cần contrast của màu render và screen-reader interaction riêng.

7. **`LocalDensity` override 2f có chứng minh Android system font size lớn nhất không?**  
   Không. Đây là component simulation, còn OS font scaling/non-linear behavior phải test trên environment thật.

8. **SwiftUI `#Preview` accessibility3 có chứng minh iPhone Settings Dynamic Type thay đúng không?**  
   Không. Nó là một environment override cho preview; Settings trên thiết bị cần test khác.

9. **Tại sao keyboard + landscape + font lớn nguy hiểm?**  
   Cả ba làm height hữu dụng giảm và fields/actions tăng chiều cao, có thể khiến Save bị che hoặc không scroll tới.

10. **Nếu chỉ đổi theme mà app gửi SaveDraft một lần thì lỗi thuộc đâu?**  
    Có side effect không chủ đích do recomposition/recreation/state holder; test operation count và state preservation.

11. **Vì sao Pairwise chưa đủ?**  
    Một bug có thể chỉ xuất hiện khi ba biến tương tác, như max font + keyboard + window thấp; cần high-risk triples.

12. **Preview PASS có đồng nghĩa foldable/iPad split-screen PASS không?**  
    Không. Cần real window posture/geometry evidence hoặc ghi DEVICE TEST NOT RUN.

### 21.7. Các quy tắc thiết kế dễ áp dụng nhất

~~~text
DO:
  Let important text wrap/reflow/scroll.
  Prefer semantic typography and color roles.
  Test the available WINDOW, not the device marketing size.
  Use stable long-content fixtures and test identifiers.
  Check hit targets, focus, keyboard, labels and contrast.
  Keep draft state outside replaceable layout branches.
  Capture evidence at the actual test layer.

DO NOT:
  Disable font scaling globally to preserve mockup.
  Use only red/green color for status.
  Assume width of tablet always means two-pane.
  Put Save beneath keyboard without scroll/inset support.
  Treat Preview or screenshot as a full accessibility audit.
  Auto-accept all golden changes.
  Claim system Settings tested from an app-only override.
  Trigger network mutation just because theme/size changed.
~~~

### 21.8. Kết luận

**Kiểm thử thay đổi cỡ chữ, dark mode và nhiều kích thước màn hình** là kiểm tra khả năng **thực sự đọc, hiểu và thao tác** với ứng dụng khi người dùng hoặc hệ điều hành thay đổi môi trường hiển thị. Typography có thể lớn hơn, cửa sổ có thể nhỏ lại dù thiết bị lớn, bàn phím có thể chiếm nửa viewport, và một màu từng rõ trên nền sáng có thể trở nên khó đọc trong dark mode. Giao diện cần **wrap/reflow/scroll**, giữ nút quan trọng reachable, dùng semantic colors và bổ sung text/labels cho trạng thái.

Trên Android, hãy kết hợp **Compose Preview, Compose UI tests, Views/XML tests, dark theme/dynamic color checks và window/IME instrumentation**. Trên iOS, kết hợp **SwiftUI Dynamic Type previews, UIKit scalable typography, XCUITest, semantic colors, iPad adaptive window tests và VoiceOver**. Những giải pháp Flutter, React Native hoặc KMP vẫn phải kiểm tra các đặc điểm OS tương ứng; shared UI code không miễn thử platform behavior.

Bài thực hành FieldNotes và ma trận **UI01–UI72** giúp ưu tiên các tình huống dễ lỗi: **font tối đa + cửa sổ hẹp; dark mode + status/error; keyboard + landscape; iPad/foldable resize + draft chưa lưu; screen reader + modal; theme switching + side effect**. Chỉ khi có **Expected, Actual và evidence theo đúng tầng**, nhóm phát triển mới biết điều gì đã được chứng minh và điều gì còn thiếu. Giao diện tốt không buộc người dùng **giảm cỡ chữ, bật theme khác hoặc đổi thiết bị** chỉ để hoàn thành công việc.
