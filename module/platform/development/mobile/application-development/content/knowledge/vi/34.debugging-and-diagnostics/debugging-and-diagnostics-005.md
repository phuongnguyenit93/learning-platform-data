# Kiểm tra view hierarchy và vấn đề layout

## 1. Khi giao diện sai, đừng bắt đầu bằng việc tăng padding

Một màn hình ứng dụng di động có thể nhìn bình thường trên máy phát triển nhưng **mất nút Lưu khi bàn phím mở**, cắt mất thông báo lỗi khi tăng cỡ chữ, cho phép nhìn thấy một nút mà không thể chạm, hoặc đặt một thành phần đúng kích thước nhưng sai vùng safe area. Các lỗi này thường không được sửa bền vững bằng cách thay một con số padding cho đến khi screenshot đẹp.

**Chẩn đoán view hierarchy và layout** là quá trình tìm ra **node nào đang tồn tại, node nào được đo/đặt ở đâu, ai áp giới hạn kích thước, lớp nào vẽ hoặc nhận chạm trước, và vì sao kết quả đó thay đổi theo thiết bị hay trạng thái**. Bài học nằm trong chương **Gỡ lỗi và chẩn đoán** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS native, hiểu SDK, vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền; cũng có thể áp dụng cách phân tích này cho UI đa nền tảng. SPECIAL_NOTE rỗng nên không có ràng buộc học thuật bổ sung.

Ta dùng một ứng dụng **FieldNotes giả định** để phân tích lỗi trên hai hệ sinh thái, từ quan sát screenshot cho đến bằng chứng **geometry, insets, constraints, accessibility tree, layout passes và kiểm thử hồi quy**. Các hình dung, kích thước và kết quả dưới đây là **fixture học tập**, không phải dữ liệu chẩn đoán ứng dụng thật.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **view tree, layout tree, drawing/layer order, semantics/accessibility tree và hit-test tree**.
2. Thu đủ dữ kiện tái hiện lỗi: **build, OS, kích thước, density/scale, font scale, locale, insets, keyboard, orientation, lifecycle và trạng thái dữ liệu**.
3. Dùng **Android Studio Layout Inspector** để tìm view/composable, kiểm tra bounds, thuộc tính, trật tự chồng lấn, semantics và recomposition counts.
4. Dùng **Xcode Debug View Hierarchy** và công cụ Auto Layout để điều tra UIKit/SwiftUI.
5. Phân tích **measure → layout → draw**, constraints, modifiers, priorities, safe areas, keyboard và hit testing.
6. Phát hiện trường hợp **node có tồn tại nhưng không hiển thị, có hiển thị nhưng không nhận chạm, bị cắt, nằm ngoài viewport hoặc bị che**.
7. Sửa lỗi theo **nguyên nhân gốc** thay vì hardcode theo một thiết bị.
8. Đo bằng chứng trước/sau, viết assertions/negative tests và phân biệt **layout bug** với **state/data bug**.
9. Làm bộ thực hành với số liệu tự tính, sơ đồ cây và đáp án nhất quán.

## 2. Năm “cây” dễ bị nhầm là một

| Góc nhìn | Cho thấy | Không tự chứng minh |
|---|---|---|
| **Logical UI tree** | View/composable do code tạo, quan hệ cha/con | Đã có pixel trên màn hoặc chạm được. |
| **Layout tree** | Constraints truyền xuống, kích thước đo và vị trí sau layout | Pixel cuối cùng hoặc event dispatch. |
| **Render/layer tree** | Nội dung được vẽ, clip, alpha, z-order/elevation | Có semantics/accessibility đúng. |
| **Accessibility/semantics tree** | Phần tử mà screen reader hoặc test framework có thể tìm/đọc | Element không bị che bởi overlay hoặc tappable. |
| **Hit-test/event tree** | Vùng và thứ tự nhận pointer/touch, gesture/interaction handlers | Trùng với vùng mà mắt người nhìn thấy. |

**View hierarchy là manh mối, không phải toàn bộ sự thật của pixel cuối cùng.** Một phần tử có thể nằm trong hierarchy mà **visibility=GONE / hidden**, có kích thước **0**, bị parent clip, bị che bởi overlay, nằm ngoài viewport của scroll container hoặc không có accessibility node tương ứng. Ngược lại, một nút vẽ đẹp có thể bị phần tử khác nhận chạm trước.

### 2.1. Android View XML và Compose không tạo cây giống nhau

Android View truyền thống dùng **View/ViewGroup**, thuộc tính **measuredWidth/Height, layoutParams, visibility, elevation, scrollX/Y** và cơ chế dispatch touch. **Jetpack Compose** dùng composition/layout/semantics nodes và các **Modifier** thay đổi measurement, placement, drawing và pointer input. Một composable function không nhất thiết tương ứng một Android View object.

### 2.2. UIKit và SwiftUI cũng khác nhau

**UIKit** có **UIWindow/UIView**, Auto Layout constraints hoặc frame-based layout, CALayer, hitTest/point(inside:with:). **SwiftUI** có mô tả View là value, **layout containers, proposed sizes, modifiers và render hosts**; không thể suy mỗi lệnh Text/VStack đều trở thành đúng một UIView trong runtime debugger.

### 2.3. Cây accessibility không phải bản sao tuyệt đối của cây vẽ

Trong Compose, **semantics merging** có thể gom nhiều node thành một phần tử được đọc. Trong SwiftUI/UIKit, một control có thể là **accessibility element** gộp nhãn và giá trị. Vì vậy, khi test không tìm thấy một label, cần kiểm semantics/accessibility grouping, không kết luận ngay label bị xóa khỏi màn.

## 3. Vòng đời một frame và vị trí cần đặt câu hỏi

~~~mermaid
flowchart LR
    S["State / View input"] --> C["Build / compose tree"]
    C --> M["Measure: constraints → desired size"]
    M --> L["Layout: position / bounds"]
    L --> D["Draw: paint / clip / transform"]
    D --> P["Pixels on screen"]
    L --> H["Hit-test / interaction regions"]
    C --> A["Accessibility / semantics"]
    P --> E["Người dùng nhìn"]
    H --> I["Người dùng chạm"]
    A --> R["Screen reader / test"]
~~~

**Android View:** framework thực hiện các pha **measure, layout, draw**; một thay đổi layout request có thể khiến view tree được đo/đặt lại. **Compose:** composition, layout, draw là những pha có cơ chế skip/invalidation khác nhau; thay đổi state không phải lúc nào cũng phải recompose toàn bộ. **UIKit:** Auto Layout tính frames dựa constraints trước khi view được render; **SwiftUI:** parent đề xuất kích thước, child chọn kích thước, parent bố trí.

### 3.1. Cách đọc triệu chứng

- Không có node: xem **conditional rendering, navigation, lifecycle, data state**.
- Có node, **0×0**: xem **measurement/constraints/intrinsic size**.
- Có kích thước nhưng **ngoài viewport**: xem **placement, coordinate space, scroll, safe area**.
- Có bounds hợp lý nhưng **không thấy pixel**: xem **alpha/visibility, clipping, parent bounds, z-order, background/foreground**.
- Có pixel nhưng **không tap được**: xem **hit testing, pointer intercept, disabled state, overlay, gesture handlers**.
- Hiển thị nhưng **không đọc được bằng screen reader**: xem **semantics/accessibility labels/merging**.

### 3.2. Một số lỗi không nằm ở layout

Nếu UI hiện bản ghi cũ do **API response về muộn**, sửa margin không giải quyết. Nếu không có nội dung vì **local DB chưa commit** hoặc account filter sai, inspector chỉ giúp xác nhận tree hiện tại không có node; phải kiểm repository/state authority. Chẩn đoán phải so sánh **expected state và state thực** trước khi tập trung vào geometry.

## 4. Fixture FieldNotes: nút Lưu bị che khi bàn phím mở

Màn **Chỉnh sửa biên bản** có **AppBar** ở trên, ô **Tiêu đề**, vùng **Nội dung** cuộn và một thanh hành động cố định dưới cùng với nút **Lưu**. Một lỗi xuất hiện khi bàn phím mở: người dùng không thể chạm Lưu dù text đã được nhập.

Hai phiên bản độc lập của cùng màn:

- **Android** native Android View/Compose, build giả **AND-2.4.0-24060**, Android API 35, window viewport **360×800 dp**.
- **iOS** native UIKit/SwiftUI, build giả **IOS-2.4.0-142**, iOS 18, window viewport **390×844 pt**.

**Tất cả số đo hệ thống là fixture cố định**, không phải kích thước mặc định của mọi điện thoại; trong production phải đọc insets bằng API tại thời điểm đo.

### 4.1. Thông số Android (dp)

| Giá trị | Keyboard ẩn | IME hiện |
|---|---:|---:|
| Chiều cao window viewport | 800 | 800 |
| Top/status inset | 24 | 24 |
| Bottom effective inset | 24 (navigation) | **280 (IME)** |
| AppBar trong content | 56 | 56 |
| Thanh hành động Lưu | 56 | 56 |
| Scrollable content còn lại | **640** | **384** |

**Giả định quan trọng:** IME inset **280dp đã bao gồm vùng system navigation ở đáy**; khi IME hiện dùng **effectiveBottomInset = max(navigationInset, imeInset)**, **không cộng 24+280**. Kích thước scrollable được tính ở hệ tọa độ window giả lập và giả sử AppBar/action bar **không chồng lên nhau**.

\[
H_{Android,hidden}=800-(24+56+56+24)=640\ dp
\]

\[
H_{Android,IME}=800-(24+56+56+280)=384\ dp
\]

Chênh lệch không gian content là **256dp**. Nếu màn Android đã trừ bottom nav ở parent rồi lại áp IME padding ở child như thể hai insets tách biệt, layout có thể bị **double-inset** hoặc nút bị đặt sai.

### 4.2. Thông số iOS (pt)

| Giá trị | Keyboard ẩn | Keyboard hiện |
|---|---:|---:|
| Window viewport | 844 | 844 |
| Top safe inset | 59 | 59 |
| Bottom effective inset | 34 (home indicator) | **336 (keyboard)** |
| Navigation bar (giả định) | 44 | 44 |
| Action bar | 50 | 50 |
| Scrollable content còn lại | **657** | **355** |

Trong fixture, keyboard bottom inset **336pt thay thế vùng 34pt**, không cộng hai giá trị:

\[
H_{iOS,hidden}=844-(59+44+50+34)=657\ pt
\]

\[
H_{iOS,keyboard}=844-(59+44+50+336)=355\ pt
\]

Chênh lệch **302pt**. **SwiftUI/UIKit có thể tự điều chỉnh keyboard/safe area tùy container**; bảng chỉ là mô hình minh họa phép tính, không phải chỉ thị lấy các số cố định này trừ thủ công trong app.

### 4.3. Ba giả thuyết cạnh tranh

1. **H1 – Inset bug:** thanh Lưu được neo theo cạnh đáy cũ, không dịch lên khi keyboard chiếm vùng.
2. **H2 – Overlay bug:** nút vẫn ở vùng nhìn thấy nhưng một overlay trong suốt nhận hit tests trước.
3. **H3 – Layout constraints bug:** parent đo vùng content sai dẫn đến action bar nằm ngoài bounds hoặc bị clipping.

**Không chọn H1 chỉ vì ảnh screenshot trông giống keyboard che.** Cần chụp hierarchy, đo frames, xem safe/IME insets và kiểm hit testing để phân biệt.

### 4.4. Dữ liệu test

| Trường | Giá trị |
|---|---|
| User | **USER-A** (tổng hợp) |
| Biên bản | **REPORT-101** |
| Tiêu đề | **Kiểm tra van A** |
| Nội dung | **Van hoạt động bình thường** |
| Tình huống | Keyboard ẩn/hiện, portrait, font scale 1.0 rồi 1.5 |
| Rủi ro | Người dùng không thể Lưu hoặc mất nội dung sau khi quay màn |
| Expected | Nút Lưu **hiển thị, tappable, nội dung vẫn giữ**, không cắt lỗi validation |

Các test Android và iOS là **hai nhánh độc lập**, không cộng số dp của Android với pt iOS hay dùng giá trị insets của nền tảng này thay nền tảng kia.

## 5. Quy trình chẩn đoán tám bước

| Bước | Câu hỏi | Bằng chứng |
|---|---|---|
| **D1 – Reproduce** | Tái hiện bằng input, thiết bị, font, keyboard, phiên bản nào? | Ghi steps, build, OS, viewport, screenshot/video. |
| **D2 – Freeze state** | App đang ở state nào? Keyboard mở chưa? Network/cache có đổi không? | Event timeline, UI/repository state phù hợp. |
| **D3 – Inspect hierarchy** | Nút Lưu có trong tree? Nằm dưới parent nào? | Layout Inspector/Xcode Debug View Hierarchy snapshot. |
| **D4 – Measure** | Bounds, constraints, insets và coordinate spaces ra sao? | Bảng geometry và thuộc tính selected node. |
| **D5 – Explain** | Lỗi do measurement, placement, draw hay hit test? | Một giả thuyết có thể bác bỏ. |
| **D6 – Change minimally** | Chỉnh constraint/insets/modifier nào, tại sao? | Diff có lý do, không random padding. |
| **D7 – Verify** | Có sửa trên keyboard + device/font khác không? | Re-run và before/after evidence. |
| **D8 – Prevent regression** | Assertion nào sẽ fail nếu bug quay lại? | Unit/UI/device tests, case IDs và run metadata. |

**Mỗi bước có thể lặp** sau khi thấy một giả thuyết sai. Ví dụ inspector cho thấy nút Lưu có frame nằm trên keyboard nhưng tap không được; chuyển hướng từ H1 sang H2, không tiếp tục tăng bottom padding.

### 5.1. Trước khi mở inspector, ghi lại trạng thái

Không chỉ ghi “iPhone nhỏ lỗi”. Ghi **iOS/Android version, emulator/device profile, orientation, display density/scale, font scale, locale, system bar/keyboard visibility, navigation destination, account/state, build SHA nếu có**, thời điểm UTC để đối chiếu log. Với Android API 35 edge-to-edge, ghi **targetSdk** nữa; với iOS, ghi **container/scene và Dynamic Type size**.

### 5.2. Dữ liệu cần “đóng băng” ở đúng thời điểm

Nếu inspector chụp sau khi keyboard vừa đóng hoặc sau animation xong, nó **không tái hiện được lỗi khi bàn phím mở**. Giữ màn ở trạng thái đang lỗi, ghi screenshot trước rồi chụp hierarchy ngay lúc đó. Nếu phải tạm dừng app, nhớ rằng **breakpoint làm thay đổi timing** nên cần xác nhận lại khi không dừng debugger.

### 5.3. Gỡ lỗi là so sánh expected và observed

Một số đo **384dp** tự thân không nói bố cục tốt/xấu; nó chỉ là không gian scrollable có thể dùng theo fixture. Chỉ khi **observed actual < requirement** (ví dụ action button nằm dưới IME, hit region bị che) mới xác định defect. Giữ riêng số **expected được tính** và số **actual đọc từ inspector**.

## 6. Android Studio Layout Inspector: nhìn cây đang chạy

Theo [Android Developers: Layout Inspector](https://developer.android.com/studio/debug/layout-inspector), công cụ cho phép chọn process đang chạy, xem **Component Tree, Layout Display, Attributes**, lọc/isolate subtree và lưu **hierarchy snapshot**. Hãy chạy app trên emulator/thiết bị phát triển, tái hiện lỗi, mở **Layout Inspector** trong Android Studio và chọn đúng process/window.

### 6.1. Trình tự thực hành trong công cụ

1. Chọn ứng dụng FieldNotes **đúng build** và màn editor.
2. Mở keyboard để **nút Lưu biến mất hoặc không tap được**.
3. Trong **Component Tree**, tìm node **SaveButton/Android Button** và cha **BottomActionBar/Scaffold**.
4. Chọn node, xem **measured bounds, x/y, width/height, visibility, clip, padding, margins/insets** nếu công cụ hiển thị.
5. Kiểm tra **overlay/sibling z-order** ở cùng vị trí và parent clipping.
6. Nếu có Compose, xem **Composable tree và semantics**, không cố quy mọi composable thành View object.
7. Lưu snapshot và screenshot của trạng thái lỗi, ghi URL/run ID chỉ khi artifact đã tồn tại.

### 6.2. Layout Inspector không tự viết lời giải

Một node SaveButton được vẽ ở **y=710** với keyboard che phần đáy có thể là bằng chứng H1. Nhưng tool không biết **nút có bắt buộc được chạm khi keyboard hiện không**; yêu cầu sản phẩm và test oracle quyết định. Tương tự, một composable recompose nhiều lần có thể bình thường khi animation/scroll thay đổi state; cần trace trước khi kết luận bug hiệu năng.

### 6.3. Deep Inspect, isolate và snapshot

Khi nhiều node chồng nhau, dùng **Deep Inspect** hoặc chọn node qua Component Tree để thấy phần tử không nằm trên cùng. Có thể **Show Only Subtree/Parents** để tránh nhiễu. **Export Snapshot** để so sánh giữa keyboard ẩn và hiện; snapshot chứa rendering, tree và thuộc tính tương ứng, nhưng phải kiểm **privacy** vì text trong UI có thể là dữ liệu thật.

### 6.4. Lưu ý công cụ có thể thay đổi môi trường

Theo [Android Layout Inspector Views](https://developer.android.com/studio/views/layout-inspector-views), chế độ view attribute inspection có thể bật global setting **debug_view_attributes** và khiến foreground Activity **restart khi bắt đầu inspect**. Ghi nhận lần restart, đừng nhầm đó là bug lifecycle của app. Không chỉnh global setting nếu không hiểu phạm vi thiết bị; hoàn nguyên trên thiết bị thử khi cần.

## 7. Android View hierarchy: đọc từ root tới chỗ lỗi

Ví dụ một layout Android View truyền thống:

~~~text
DecorView
  └── ContentRoot (FrameLayout)
      └── EditorRoot (ConstraintLayout)
          ├── AppBar (height 56dp)
          ├── ContentScroll (NestedScrollView)
          │   ├── TitleField (EditText)
          │   └── BodyField (EditText)
          └── BottomActionBar (height 56dp)
              └── SaveButton (Button)
~~~

### 7.1. Trước khi đo con, kiểm tra cha

Nếu BottomActionBar bị đặt theo **parent đáy window** mà parent **không áp bottom inset**, SaveButton có thể vẫn tồn tại và đủ kích thước nhưng bị **IME che**. Đừng thay layout_marginBottom trực tiếp của SaveButton khi lỗi thực là parent container không xử lý WindowInsets.

### 7.2. View.visibility và kích thước

| Thuộc tính/quan sát | Cách diễn giải đúng |
|---|---|
| **View.GONE** | View không chiếm chỗ layout thông thường; có thể do state code. |
| **View.INVISIBLE** | Chiếm chỗ layout nhưng không vẽ/không nhận tương tác theo cơ chế View thông thường. |
| **View.VISIBLE** | Có thể vẽ nhưng chưa chắc nằm trong viewport/hittable. |
| **measured width/height = 0** | Xem MeasureSpec, layoutParams, constraints hoặc parent. |
| **translationX/Y** | Visual position có thể khác vị trí layout gốc; đọc cả transform. |
| **elevation/translationZ** | Ảnh hưởng thứ tự vẽ/hit theo container; không thể chỉ nhìn child index. |

### 7.3. Clip và scroll

Một nút có bounds nằm ngoài **ScrollView viewport** có thể **không hiện vì clipping** cho đến khi scroll. Nếu toolbar được đặt trong vùng cuộn thay vì neo ngoài vùng cuộn, nút Save có thể biến mất khi text dài. Giải pháp là sửa **cấu trúc container** theo UX mong muốn, không thêm một khoảng trống 300dp vào cuối scroll content để “đẩy nút lên”.

## 8. Compose: Layout Inspector, semantics và recomposition

Với Jetpack Compose, Android Studio Layout Inspector hiển thị **composable nodes** và có thể cung cấp **recomposition/skips counts** cùng thông tin semantics. Theo [Debug your Compose UI](https://developer.android.com/develop/ui/compose/tooling/debug), counter hữu ích để tìm bất thường; **không phải benchmark hiệu năng hay bằng chứng layout sai**.

### 8.1. Một composition không bằng một View

~~~kotlin
@Composable
fun EditorScreen(
    state: EditorUiState,
    onSave: () -> Unit
) {
    Scaffold(
        topBar = { EditorTopBar() },
        bottomBar = {
            Button(
                onClick = onSave,
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("editor.save")
            ) {
                Text("Lưu")
            }
        }
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
        ) {
            TextField(
                value = state.title,
                onValueChange = {},
                label = { Text("Tiêu đề") }
            )
            Text(state.body)
        }
    }
}
~~~

**Scaffold demo có điều kiện:** EditorUiState, EditorTopBar và action handlers là thành phần app cần cung cấp; onValueChange rỗng trong ví dụ **không cho nhập thật** vì chỉ minh họa hierarchy/layout. Trong sản phẩm, nối callback cho state owner, dùng imePadding hoặc Scaffold/window insets policy **đúng một lần** để tránh keyboard che thanh Lưu, và kiểm integration/UI. **Không suy rằng chỉ thêm Scaffold là đã giải quyết mọi IME trên mọi Compose/target SDK.**

### 8.2. Khi xem recomposition counts

Làm một thao tác **định nghĩa trước** như gõ một ký tự. Có thể reset counters, thực hiện thao tác, ghi nodes recompose/skip; so với kỳ vọng state ownership. **Recomposition tự nó không xấu**; nhiều recompositions nhỏ có thể ít chi phí hơn một layout/draw nặng. Nếu màn giật, xác nhận bằng **system trace/Compose tracing/Macrobenchmark**, không tối ưu chỉ dựa số counter.

### 8.3. Semantics và testTag

Trong Compose, **Modifier.testTag("editor.save")** hỗ trợ Compose UI tests, nhưng người dùng TalkBack cần **contentDescription/role/label phù hợp**. Semantics có thể merge hoặc clear child semantics; khi test không tìm thấy Text “Lưu”, kiểm **unmerged vs merged semantics tree** trong test và Layout Inspector, không tự thay testTag bằng tọa độ tap.

## 9. Android View: MeasureSpec, layout params và ConstraintLayout

Android ViewGroup gửi **MeasureSpec** cho từng View: EXACTLY, AT_MOST hoặc UNSPECIFIED tùy parent/layout. Child trả **measuredWidth/Height**, sau đó parent đặt **left/top/right/bottom**. Không thể chẩn đoán một node 0×0 chỉ từ giá trị layout_width: cần xem parent đã cho nó những ràng buộc gì.

### 9.1. Một số layout params dễ nhầm

| Container | Thuộc tính | Cách hiểu |
|---|---|---|
| LinearLayout | **wrap_content** | Đo theo nội dung trong giới hạn cha. |
| LinearLayout | **0dp + layout_weight** | Chia không gian còn lại theo weight; chỉ hợp theo đúng axis của container. |
| ConstraintLayout | **0dp** theo axis có constraints | **MATCH_CONSTRAINT**, cố gắng chiếm không gian giữa anchors, không phải chiều cao bằng 0 theo nghĩa cuối cùng. |
| ConstraintLayout | Thiếu constraint ngang/dọc | Element có thể nằm sai vị trí ở runtime. |
| FrameLayout | MATCH_PARENT | Theo kích thước cha đo được, không tự biết safe area/IME. |
| RecyclerView | wrap_content/match constraints | Kiểm nested scrolling và kích thước viewport, không suy item ẩn là không được tạo. |

### 9.2. Ví dụ XML có ý tưởng sai

~~~xml
<androidx.constraintlayout.widget.ConstraintLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="match_parent">

    <Button
        android:id="@+id/saveButton"
        android:layout_width="match_parent"
        android:layout_height="56dp"
        android:text="Lưu"
        app:layout_constraintBottom_toBottomOf="parent" />
</androidx.constraintlayout.widget.ConstraintLayout>
~~~

**Đoạn rút gọn để thấy vấn đề**, không phải layout hoàn chỉnh: chưa có ràng buộc ngang theo cách ConstraintLayout mong đợi, và parent nếu trải full window nhưng không xử lý IME insets sẽ neo nút ở **cạnh đáy bị keyboard che**. Không thêm marginBottom=280dp cố định; sửa ở parent/window inset policy, bổ sung constraints ngang hợp lệ và cấu trúc scroll/action bar đúng.

### 9.3. ConstraintLayout không xác định vị trí chỉ bằng preview

Theo [Android ConstraintLayout](https://developer.android.com/develop/ui/views/layout/constraint-layout), phần tử có thể được đặt trong editor mà **thiếu vertical constraint**; ở runtime nó có thể hiện ở **tọa độ góc trên**. Nên kiểm mỗi axis có đủ anchors và hiểu **bias, wrap_content, match constraints, guideline và chain**. Hình nhìn đúng trong layout editor tại một kích thước không bảo đảm runtime đúng mọi width/font.

### 9.4. Tại sao View width=0 không luôn là lỗi

Trong ConstraintLayout, XML width="0dp" cộng **start/end constraints đúng** là cách hợp lệ để lấy chiều rộng giữa anchors. Nếu inspector báo **measuredWidth=0 ở runtime**, mới điều tra tại sao không gian sẵn có bằng 0 hoặc constraints có vấn đề; **đừng thay mọi 0dp thành match_parent**.

## 10. Compose: constraints và thứ tự Modifier

Theo [Android: Constraints and modifier order](https://developer.android.com/develop/ui/compose/layouts/constraints-modifiers), parent truyền constraints xuống, child chọn size rồi parent đặt vị trí. Một **Modifier** bên ngoài có thể **thay constraints** nhận bởi node bên trong, tạo thành các wrapper khác nhau. Vì thế, thứ tự **padding, background, size, offset, clip, clickable** có thể ảnh hưởng đến measurement, vùng vẽ và vùng chạm.

### 10.1. Background trước hay sau padding?

~~~kotlin
@Composable
fun CompareModifierOrder() {
    Column {
        Box(
            Modifier
                .background(Color.Yellow)
                .padding(16.dp)
                .size(80.dp)
        )
        Box(
            Modifier
                .padding(16.dp)
                .background(Color.Cyan)
                .size(80.dp)
        )
    }
}
~~~

Box đầu có **background bao cả vùng padding** của wrapper ngoài; Box sau tô background cho **phần bên trong padding**. Nếu layout display cho thấy màu phủ sát mép nhưng kích thước content đã đúng, lỗi có thể nằm ở thứ tự modifier **drawing**, không phải constraints.

### 10.2. size và requiredSize

~~~kotlin
// Chọn kích thước mong muốn nhưng tôn trọng constraints cha:
Modifier.size(100.dp)

// Buộc size ở node bên trong ngay cả khi khác constraints cha:
Modifier.requiredSize(100.dp)
~~~

**requiredSize** có thể vẽ content vượt vùng cha khi cha không đủ chỗ; framework có thể báo size phù hợp constraints lên parent trong khi content thực lớn hơn. Đừng dùng requiredSize làm “sửa nhanh” cho text bị cắt; kiểm tại sao cha gửi constraints quá chặt và nội dung cần wrap/scroll.

### 10.3. offset khác padding

**Modifier.offset(x=...,y=...)** thay **placement** sau khi measurement; không tự cấp thêm không gian layout cho hàng xóm. Một nút được offset lên có thể **đè lên item khác** hoặc đi khỏi vùng clip/touch mong muốn. **Padding** ảnh hưởng wrapper đo bố cục theo thứ tự modifier; để giải quyết keyboard, ưu tiên insets và container arrangement thay vì offset đúng số đo của một thiết bị.

### 10.4. TestTag và Layout Inspector có thể khác pixel

Một Box có testTag được tìm thấy trong Compose semantics nhưng click bị một **top-level overlay có pointer input** tiêu thụ trước. Cần xem modifier chain của cả **overlay và button**, container drawing order và hit region, không chỉ **assertExists** trong UI test. **assertIsDisplayed** có ích cho visibility nhưng không tự chứng minh không có lớp che/hit interception.

## 11. Android: WindowInsets, edge-to-edge, keyboard và system bars

Ở các cấu hình Android hiện đại, ứng dụng có thể vẽ edge-to-edge hoặc bị hệ thống yêu cầu xử lý vùng system bars theo target SDK. **WindowInsets** cung cấp thông tin **status bar, navigation bar, IME, display cutout**. Với keyboard, xem **insets đang hiện** thay vì cộng một khoảng trống 280dp không đổi.

### 11.1. Đọc IME và system bar insets bằng Views

~~~kotlin
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.updatePadding
import kotlin.math.max

fun applyEditorInsets(root: View) {
    // Gọi một lần cho root edge-to-edge; chỉ một owner xử lý
    // top và bottom insets trong container này.
    ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
        val bars = insets.getInsets(
            WindowInsetsCompat.Type.systemBars()
        )
        val ime = insets.getInsets(
            WindowInsetsCompat.Type.ime()
        )
        val bottomPx = max(bars.bottom, ime.bottom)

        view.updatePadding(
            top = bars.top,
            bottom = bottomPx
        )
        insets
    }
    ViewCompat.requestApplyInsets(root)
}
~~~

**Điều kiện sử dụng:** root là **editor content container được phép nhận insets**, app đang dùng window edge-to-edge policy, và **không có parent/Scaffold nào đã consume các insets tương tự**. Đây là skeleton minh họa, không phải drop-in fix; trong code production phải bảo toàn padding thiết kế (left/right/base padding), xử lý cutouts/gesture policy, animation IME khi cần và xem hướng dẫn phiên bản AndroidX. **WindowInsets trả về pixel vật lý**, không phải dp; khi so với fixture dp phải đổi theo density.

### 11.2. Vì sao max mà không cộng?

Với fixture **navigation.bottom=24dp**, **IME.bottom=280dp** đã tính từ đáy window, **effective=280dp**. Cộng thành **304dp** gây lỗi **24dp double inset**. Nếu một parent đã áp 280dp, child không được áp thêm 280dp trừ khi UI được thiết kế có vùng riêng và biết cách consume/cấp phát.

### 11.3. adjustResize, edge-to-edge và Compose Scaffold

**windowSoftInputMode=adjustResize** là một cơ chế lịch sử giúp resize vùng app khi keyboard hiện ở nhiều cấu hình, nhưng **đừng mặc định nó giải quyết mọi layout edge-to-edge trên target SDK mới**. Compose có thể có **Scaffold contentWindowInsets, innerPadding, imePadding, navigationBarsPadding**; cần quyết định **ai sở hữu inset ở mỗi cạnh**. Nếu Scaffold đã đưa top/bottom padding vào content, áp thêm padding tương đương gây double-inset.

### 11.4. IME animation: snapshot khác nhau theo thời điểm

Keyboard đang trượt lên, **IME inset thay đổi theo frame**. Nếu chụp khi animation mới 50%, button có thể ở vị trí trung gian. Ghi thời điểm/animation state, đo sau ổn định rồi test lại tương tác trong animation nếu rủi ro thực sự có. Để đồng bộ chuyển động, Android có API **WindowInsetsAnimationCompat** và Compose insets behavior theo phiên bản; không tự gọi nhiều requestLayout liên tục mỗi frame không cần thiết.

## 12. Android: z-order, clipping và sự kiện chạm

Nếu SaveButton **đủ kích thước, nằm trên keyboard và visible** nhưng không nhận chạm, nghi **overlay** hoặc **pointer interception**. Trong Android View, kiểm **parent dispatchTouchEvent/onInterceptTouchEvent**, child clickability, touch listeners, elevation/z và visibility. Trong Compose, kiểm **zIndex, pointerInput, clickable, graphicsLayer/clip** và bounds.

### 12.1. Tình huống minh họa

~~~text
RootBox
  ├── EditorContent
  │     └── SaveButton  bounds [16, 580, 344, 636]
  └── Overlay         bounds [0, 0, 360, 800]
                       clear background, intercepts touch
~~~

Button có bounds hợp lệ nhưng Overlay đứng trên và nhận touch. **Màu nền trong suốt không bảo đảm một view không nhận hit test.** Ở UIKit, alpha cực thấp/hidden/userInteractionEnabled có quy tắc riêng; ở Compose, một overlay có pointerInput/clickable có thể chặn thao tác. Cần kiểm **thực tế event handler** của lớp phủ, không suy chỉ từ pixel.

### 12.2. Overlay dành cho Loading

Khi đang Saving, overlay chặn thao tác có thể **đúng mục đích** để tránh double-submit. Khi Saving kết thúc, overlay phải biến mất hoặc bỏ hit interception; nếu state bị kẹt, đó có thể là **bug state lifecycle**, không phải constraints. Test phải phân biệt **đang lưu có chủ ý** với **đã lưu nhưng lớp phủ tồn tại**.

### 12.3. Clip thường xuất phát từ parent

Nếu view có translation để vượt khỏi parent nhưng parent bật clipping, pixel ngoài bounds bị cắt. Đừng tự tắt clipChildren/clipToPadding trên toàn bộ root như chữa mọi lỗi; điều đó có thể cho phép nội dung vẽ đè status bar/hàng khác và làm hit-test không tương ứng. Sửa vị trí/kích thước trước, tắt clipping chỉ khi thiết kế cần.

### 12.4. Accessibility tree không thay hit testing

Nút có **contentDescription** đúng và TalkBack nhìn thấy chưa chắc nhận physical tap khi overlay che. Test cần cả **semantic accessibility assertions** và **pointer interaction**. Với icon nhỏ, kiểm kích thước mục tiêu chạm theo quy chuẩn thiết kế của platform, nhưng không suy touch target từ icon pixel.

## 13. Android: snapshot khác screenshot và UI test

| Bằng chứng | Giúp trả lời | Giới hạn |
|---|---|---|
| Screenshot/video | Người dùng nhìn thấy gì | Không nói rõ node/constraints/hit region. |
| Layout Inspector snapshot | Tree, bounds, selected attributes, một thời điểm | Không chứng minh operation đã commit hoặc mọi touch. |
| Compose semantics test tree | Node nào test/accessibility thấy | Có thể merge semantics và không biểu thị mọi pixel. |
| Espresso/Compose UI test | Hành vi tap, assert viewport/state | Không tự giải thích nguyên nhân geometry nếu fail. |
| Hierarchy dump bằng UI Automator | Accessibility nodes, bounds, text/IDs | Không là full render/layout tree, có thể bỏ nodes. |
| System trace/Macrobenchmark | Thời gian layout/draw/jank trên workload đo | Không thay screenshot để xác định vị trí nút. |

### 13.1. Ví dụ Compose UI test cảnh báo regression

~~~kotlin
@get:Rule val composeRule = createAndroidComposeRule<MainActivity>()

@Test
fun saveIsOperableWithKeyboardOpen() {
    // Fixture test đã tạo editor USER-A và cho focus vào title.
    composeRule.onNodeWithTag("editor.title").performClick()
    composeRule.onNodeWithTag("editor.save")
        .assertIsDisplayed()
        .assertIsEnabled()
        .performClick()
    // Assertion thêm về state đã saved / kết quả repository.
}
~~~

**Đây là phần thân test minh họa, không phải dự án build được độc lập**: cần test target, imports, MainActivity, fixture và editor.title testTag. Nếu click thất bại do IME che, đó là tín hiệu cần snapshot; nếu click thành công nhưng bản ghi chưa lưu, cần repository/DB oracle khác. Không coi assertIsDisplayed là bằng chứng hoàn chỉnh của hit testing.

### 13.2. Test trên thiết bị giả lập và thật

Emulator giúp lặp deterministic, đổi orientation, font scale và keyboard. Thiết bị thật cần thiết khi có khác biệt **system bars/IME, gesture navigation, display cutout, vendor keyboard, accessibility hoặc refresh-rate/jank**. Một PASS trên một emulator không đại diện toàn bộ Android ecosystem.

## 14. Xcode Debug View Hierarchy: tìm lớp và geometry runtime

Theo [Apple: Diagnosing issues in the appearance of a running app](https://developer.apple.com/documentation/xcode/diagnosing-issues-in-the-appearance-of-your-running-app/), Xcode có **Debug View Hierarchy** với biểu diễn 3D layer stack, view tree và inspector cho **frame, constraints, properties**. Có thể dùng với **UIKit và SwiftUI** trên môi trường được hỗ trợ; nội dung SwiftUI được trình bày theo các view hosts/runtime representation, không chắc 1:1 với cấu trúc View value trong source.

### 14.1. Quy trình tái hiện với FieldNotes iOS

1. Run **IOS-2.4.0-142** trên simulator/thiết bị thử với Xcode debugger.
2. Nhập title/body, mở keyboard, giữ màn đang bị che Save.
3. Bấm **Debug View Hierarchy** trong debug bar khi lỗi đang hiện; nếu cần đặt breakpoint sau khi view appear.
4. Trong 3D rendering, xoay layers và chọn **SaveButton, ActionBar, parent scroll container và keyboard-adjacent content**.
5. Xem **Size inspector** cho frame và constraints; trong UIKit xem constraint được highlight; trong SwiftUI xem kích thước/placement đã resolve.
6. So sánh view frame/bounds **trước và sau keyboard**, đặc biệt bottom của action bar và safe region.
7. Chụp evidence đủ context, sau đó sửa và tái kiểm trên **Dynamic Type lớn**.

### 14.2. Khi view có size đúng nhưng nằm sai

Xcode có thể cho thấy một UILabel/Button **frame hợp lý** nhưng origin nằm ngoài safe area; kiểm **trực tiếp frame cùng hệ tọa độ parent** trước khi so với window. Nếu parent transform/scroll offset hoặc multi-scene, frame ở local coordinate space **không trực tiếp bằng tọa độ màn hình**.

### 14.3. View Debugger dùng để giả thuyết, không sửa tức thời

Xoay 3D giúp thấy lớp che/layer order; **view có mặt trong 3D stack không bảo đảm XCUITest.isHittable**. Kiểm hit testing và event route ở runtime sau khi quay lại app. Một snapshot sau breakpoint có thể không phản ánh frame trong animation; đừng kết luận từ một frame trung gian.

## 15. UIKit: frame, bounds, center và coordinate conversion

Trong UIKit, **frame** là bounding rectangle trong hệ tọa độ **superview** (bị ảnh hưởng transform), **bounds** là kích thước/hệ tọa độ nội bộ của view, và **center** là điểm tâm trong superview. Khi debug 2 view ở hai branches khác nhau, **không so frame.origin trực tiếp** mà convert sang cùng coordinate space.

~~~swift
import UIKit

func debugSaveGeometry(
    saveButton: UIButton,
    container: UIView
) -> CGRect {
    // Không thay đổi layout; chỉ convert để log/diagnose.
    let rect = saveButton.convert(
        saveButton.bounds,
        to: container
    )
    print(
        "Save rect in container: origin=",
        rect.origin, "size=", rect.size
    )
    return rect
}
~~~

**Chỉ gọi trong code debug với view hierarchy hợp lệ**, ở main thread và sau layout pass phù hợp; không log nội dung form/tokens. Hàm convert hữu ích khi button ở trong nhiều container có scroll/transform; nếu không cùng hierarchy hoặc container chưa gắn window, kết quả không đại diện runtime screen như bạn mong đợi.

### 15.1. layoutIfNeeded và breakpoint

UIKit có thể chưa cập nhật frames ngay sau khi vừa sửa constraints; **layoutIfNeeded()** thực hiện layout pending trong subtree khi phù hợp, thường dùng trong animation hoặc test. Không gọi layoutIfNeeded khắp nơi để “đảm bảo có frame” rồi che nguyên nhân requestLayout/constraint cycle. Trong debugger, đặt breakpoint **sau viewDidLayoutSubviews** hoặc khi màn ổn định để đọc frames đáng tin.

### 15.2. Một frame x/y không cho biết safe area

Nếu Button frame y=730–780pt trong window **844pt** và keyboard chiếm bottom **336pt**, vùng trên keyboard kết thúc ở **508pt**. Button **bị keyboard che** dù frame vẫn nằm trong window. Muốn kiểm, so **intersection của frame cùng coordinate space với keyboard occlusion rect**, không chỉ so với window bottom.

## 16. UIKit Auto Layout: ba nhóm lỗi cần phân biệt

Theo [Apple Auto Layout Guide: Types of Errors](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/TypesofErrors.html):

| Nhóm | Định nghĩa | Dấu hiệu |
|---|---|---|
| **Unsatisfiable** | Không có nghiệm thỏa tất cả required constraints | Runtime log “Unable to simultaneously satisfy constraints”, hệ thống break một constraint. |
| **Ambiguous** | Có nhiều nghiệm vị trí/kích thước hợp lệ | View có thể đổi vị trí tùy timing/content dù không log conflict. |
| **Logical error** | Constraints có nghiệm duy nhất nhưng không phản ánh ý định UX | Button đúng theo constraints sai, ví dụ neo dưới keyboard. |

### 16.1. Lỗi có lời cảnh báo khác layout sai

Không thấy Auto Layout warnings **không bảo đảm layout đúng**: bạn có thể buộc SaveButton.bottom == view.bottom một cách nhất quán nhưng người dùng vẫn không chạm được khi IME xuất hiện. Mặt khác, warning có thể không làm screenshot lỗi ngay, nhưng cần sửa vì iOS có thể chọn constraint khác để break ở kích thước/font khác.

### 16.2. Một ví dụ toán học của unsatisfiable

Giả định container UIKit **rộng 320pt**, label có leading/trailing **16pt** và required **width >= 400pt**. Phần rộng tối đa là:

\[
W_{available}=320-16-16=288\ pt
\]

Nhưng lại yêu cầu **width ≥ 400pt**, mâu thuẫn **400 - 288 = 112pt**. Không giải bằng đặt priority của tất cả constraints bằng 1000 hoặc “để hệ thống tự break”. Chọn **wrap/truncate phù hợp, giảm minimum width sai hoặc nới constraints** dựa UX.

### 16.3. Lưu constraint identifiers cho dễ đọc log

~~~swift
import UIKit

func installLabelConstraints(
    label: UILabel,
    container: UIView
) {
    label.translatesAutoresizingMaskIntoConstraints = false
    container.addSubview(label)

    let leading = label.leadingAnchor.constraint(
        equalTo: container.leadingAnchor, constant: 16
    )
    leading.identifier = "editor.label.leading"
    let trailing = label.trailingAnchor.constraint(
        equalTo: container.trailingAnchor, constant: -16
    )
    trailing.identifier = "editor.label.trailing"

    NSLayoutConstraint.activate([leading, trailing])
    // Không tạo min-width=400 required trong container 320pt.
}
~~~

**Snippet không tạo vertical constraints**, vì chỉ minh họa hai ràng buộc ngang và identifiers; production phải bố trí top/bottom hoặc intrinsic height hợp lệ. Trước khi thêm programmatic constraints cần đặt **translatesAutoresizingMaskIntoConstraints=false**; nếu không, autoresizing-mask constraints có thể xung đột.

## 17. UIKit: bắt unsatisfiable constraints bằng debugger

Theo [Apple Xcode: Setting breakpoints to pause your running app](https://developer.apple.com/documentation/xcode/setting-breakpoints-to-pause-your-running-app), có thể tạo **Symbolic Breakpoint** cho **UIViewAlertForUnsatisfiableConstraints**. Khi hệ thống báo unsatisfiable, debugger dừng để bạn xem stack và console, thay vì tìm log trong hàng trăm dòng sau khi UI đã đổi màn.

### 17.1. Workflow đề xuất

1. Reproduce trên kích thước/locale/font scale gây lỗi.
2. Bật symbolic breakpoint **UIViewAlertForUnsatisfiableConstraints**.
3. Xem **constraint list và identifier** trong console, tìm required rules không thể đồng thời đúng.
4. Xem **stack** để truy code đã thêm constraints; với cell/UIView encapsulated layout, kiểm parent do UIKit quản lý.
5. Sửa constraints theo design: loại rule thừa, đổi ưu tiên khi có failure point hợp lý, cho label wrap hoặc stack scroll.
6. Run lại **không warning**, thử locale/dynamic type/keyboard và đo actual frames.

### 17.2. Debugging methods và private console traces

Apple có mô tả phương pháp như **constraintsAffectingLayout(for:)**, **hasAmbiguousLayout**, và Auto Layout trace dùng trong debugger. Tài liệu cũ đưa ví dụ **_autolayoutTrace** (private debugging selector); **không ship lời gọi API private trong mã production**. Ưu tiên View Debugger, logs có identifiers và API công khai cho phân tích.

### 17.3. Hugging và compression resistance

**Content hugging** ảnh hưởng mức view muốn không giãn quá intrinsic size; **compression resistance** ảnh hưởng mức không muốn bị ép nhỏ hơn intrinsic size. Trường hợp label dài và text field cùng ngang, sai priorities có thể ép text field gần bằng 0. Sửa theo UX: label có thể wrap/thu hẹp, text field giữ vùng nhập đủ dùng; test Dynamic Type và localization, không đặt mọi priority required.

## 18. UIKit: xử lý keyboard bằng safe area và keyboardLayoutGuide

Với màn editor dùng UIKit, **nút Save không nên được neo cứng ở window.bottom** nếu keyboard có thể che. Tùy cấu trúc, sử dụng **keyboardLayoutGuide** (trên iOS hỗ trợ API này), **safeAreaLayoutGuide**, hoặc điều phối scroll view/keyboard notifications theo yêu cầu platform. Đừng tự đặt bottom constant=-336pt dựa vào kích thước của một máy.

### 18.1. Skeleton UIKit với keyboardLayoutGuide

~~~swift
import UIKit

func attachSaveBarAboveKeyboard(
    saveBar: UIView,
    in controller: UIViewController
) {
    let root = controller.view!
    saveBar.translatesAutoresizingMaskIntoConstraints = false
    root.addSubview(saveBar)

    let leading = saveBar.leadingAnchor.constraint(
        equalTo: root.safeAreaLayoutGuide.leadingAnchor
    )
    let trailing = saveBar.trailingAnchor.constraint(
        equalTo: root.safeAreaLayoutGuide.trailingAnchor
    )
    let bottom = saveBar.bottomAnchor.constraint(
        equalTo: root.keyboardLayoutGuide.topAnchor
    )
    bottom.identifier = "editor.saveBar.keyboardBottom"
    let height = saveBar.heightAnchor.constraint(
        equalToConstant: 50
    )
    height.identifier = "editor.saveBar.height"

    NSLayoutConstraint.activate([
        leading, trailing, bottom, height
    ])
}
~~~

**Điều kiện:** đây là hàm minh họa đặt bar **trong view hierarchy của controller**, không làm tự động cho toàn bộ màn. App production cần đảm bảo **target iOS hỗ trợ keyboardLayoutGuide**, tránh trùng constraints, xử lý content scroll nằm trên saveBar và keyboard floating/split trên iPad (có thể cần constraints theo tracking behavior của layout guide). Dùng root.keyboardLayoutGuide khi keyboard biến mất sẽ neo gần bottom safe area theo behavior framework, nhưng vẫn phải đo trên cấu hình thật.

### 18.2. Không quên scrollable content

Đưa SaveBar lên trên keyboard mà **ContentScroll vẫn dài tới đáy window** có thể khiến ô cuối bị khuất dưới bar. Cần neo **content.bottomAnchor** tới **saveBar.topAnchor** hoặc điều chỉnh scroll contentInset theo cấu trúc. Hai trách nhiệm **đặt thanh hành động** và **làm vùng nhập cuộn được** phải được kiểm riêng.

### 18.3. Keyboard notifications dễ bị sai coordinate space

Nếu code dùng keyboardWillChangeFrameNotification, frame keyboard trong notification thường liên quan **screen coordinate space**. Khi tính overlap với một UIView trong window/scene, phải **convert sang coordinate space phù hợp** và xét keyboard floating/undocked, multiwindow và orientation. Không dùng nguyên keyboardHeight làm padding mọi trường hợp.

### 18.4. Một rủi ro thường bị bỏ quên

Khi bàn phím iPad **floating**, keyboard có thể không chiếm toàn chiều ngang. Một toolbar cố neo trên top của keyboard floating có thể di chuyển không mong muốn. Cần xác định UX: toolbar nên theo **safe area/footer** hay theo vị trí keyboard; test iPad nếu sản phẩm hỗ trợ.

## 19. SwiftUI: parent đề xuất, child chọn và modifier ảnh hưởng layout

SwiftUI không dùng Auto Layout constraints cho mọi View value. Theo [Apple: Layout adjustments](https://developer.apple.com/documentation/swiftui/layout-adjustments), stacks, grids, frames, padding và safe areas phối hợp để sắp view. Cần hiểu **parent proposal → child size → parent placement** và **modifier order**, không tìm một constraint “Bottom to Bottom” giống UIKit trong mọi trường hợp.

### 19.1. Một màn editor với safeAreaInset

~~~swift
import SwiftUI

struct FieldNotesEditor: View {
    @State private var title = ""
    @State private var body = ""
    var onSave: (String, String) -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                TextField("Tiêu đề", text: $title)
                    .accessibilityIdentifier("editor.title")

                TextEditor(text: $body)
                    .frame(minHeight: 180)
                    .accessibilityIdentifier("editor.body")
            }
            .padding(16)
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            Button("Lưu") {
                onSave(title, body)
            }
            .frame(maxWidth: .infinity)
            .padding(12)
            .background(.regularMaterial)
            .accessibilityIdentifier("editor.save")
        }
    }
}
~~~

**Đây là layout demo, không có repository, validation hay save result**. safeAreaInset giúp vùng scroll biết có nội dung chiếm cạnh dưới theo SwiftUI layout behavior, nhưng **keyboard avoidance còn phụ thuộc scene/container, ignoreSafeArea và môi trường**. Đừng dùng một lời giải trừu tượng để kết luận mọi iOS version đều tránh IME; chạy UI test với keyboard thật, iPhone nhỏ, iPad và Dynamic Type.

### 19.2. offset trong SwiftUI không cấp thêm không gian

~~~swift
Text("Lưu")
    .offset(y: -100)
~~~

**offset** di chuyển hình vẽ/placement mà không thay đổi footprint dành cho view trong layout parent. Nhìn có vẻ lên trên keyboard nhưng view khác có thể vẫn nằm/đè theo vị trí cũ; test tap/focus cần kiểm. Sửa container/insets thay vì offset -100/-336pt theo một screenshot.

### 19.3. GeometryReader không phải nguyên nhân giải quyết mọi kích thước

**GeometryReader** cung cấp geometry của vùng được cấp, đồng thời là **một layout container linh hoạt**; đặt nó ở trên cùng có thể khiến child nhận nhiều không gian hơn mong đợi. Dùng nó để **quan sát geometry có scope** hoặc tạo layout custom thật sự cần, không bọc mọi View để đọc chiều cao màn hình rồi trừ các constant.

## 20. SwiftUI: kiểm biên bằng temporary border và GeometryReader

Apple khuyên dùng **Previews** và **temporary borders** để thấy giới hạn từng View. Trong debug mode có thể thêm màu viền phân biệt **parent Stack, content và action bar**, rồi bỏ khi đã tìm nguyên nhân.

~~~swift
import SwiftUI

struct DiagnosticBoundsView: View {
    var body: some View {
        GeometryReader { proxy in
            VStack(spacing: 12) {
                Text("Kích thước container")
                Text(
                    "\(Int(proxy.size.width)) × " +
                    "\(Int(proxy.size.height)) pt"
                )
                Button("Lưu") {}
                    .padding(12)
                    .border(.red, width: 1)
            }
            .frame(
                maxWidth: .infinity,
                maxHeight: .infinity,
                alignment: .top
            )
            .border(.blue, width: 1)
        }
    }
}
~~~

**Không dùng mã debug này trong màn production** trừ khi đã thay bằng giải pháp UI hợp lệ; đây là minh họa giúp quan sát kích thước GeometryReader. proxy.size là **kích thước vùng container nhận được**, không nhất thiết là toàn bộ screen; nó có thể đã trừ safe area/keyboard. Nếu đã trừ ở ancestor, **không tiếp tục tự trừ các con số cố định**.

### 20.1. GeometryProxy.frame(in:)

Để so vị trí hai views, đo trong **cùng coordinate space** như .local, .global hoặc **named coordinateSpace**. Nếu dùng .global trong multiwindow/scroll, cần hiểu phạm vi global thuộc scene/root context, không mặc định là tọa độ toàn màn hình vật lý. Khi scroll offset thay đổi, frames global/local có thể thay đổi khác nhau.

### 20.2. layoutPriority và fixedSize

**layoutPriority** giúp phân phối không gian khi nhiều child cạnh tranh, **fixedSize** có thể cho content chọn kích thước lý tưởng theo một trục, có nguy cơ tràn nếu parent hạn chế. Với text lớn, ưu tiên **wrap, flexible layout và scroll** hơn hardcode chiều cao label. Dùng debug border để xem View nào nhận space sai trước khi điều chỉnh priority.

### 20.3. Conditional View identity và thay đổi hierarchy

Khi state đổi, **if/else branch** có thể làm một View biến mất/thay bằng node khác; focus/scroll state có thể reset. Nếu button “biến mất khi keyboard mở”, kiểm **view condition phụ thuộc focus/keyboard state** trước khi phân tích geometry. Đừng luôn quy việc thiếu node cho clipping.

## 21. SwiftUI: safeAreaInset khác ignoresSafeArea

**safeAreaInset(edge:.bottom)** thêm nội dung inset và điều chỉnh available region cho nội dung phía trên theo layout semantics. **ignoresSafeArea** cho phép View vẽ vào vùng ngoài safe area, phù hợp một số background nhưng có thể che controls nếu áp cho interactive content.

### 21.1. Một anti-pattern

~~~swift
VStack {
    ScrollView { /* editor */ }
    Button("Lưu") {}
}
.ignoresSafeArea(edges: .bottom)
~~~

Nếu ứng dụng bỏ qua safe area dưới cho **toàn bộ interactive VStack**, nút có thể nằm gần/ở dưới system gestures hoặc keyboard. **Background** có thể ignore safe area một cách có chủ đích, còn **nội dung tương tác** phải được bố trí có nhận thức insets. Nên thử safeAreaInset/footer placement và đo bằng Xcode debugger.

### 21.2. Tránh double keyboard avoidance

Nếu **SwiftUI container đã tự thu nhỏ vùng content theo keyboard safe area** nhưng bạn lại thêm **padding bottom=keyboardHeight** riêng, UI có thể nhảy lên quá xa. Dấu hiệu là **vùng trống 336pt** hoặc scroll end bị đẩy sai khi keyboard hiện. Kiểm parent geometry trước/sau: nếu height đã giảm từ **657 → 355pt** trong fixture, padding thủ công thêm 336pt có nguy cơ trừ hai lần.

### 21.3. Đừng lấy keyboard frame như hằng số

Keyboard height thay theo **loại bàn phím, ngôn ngữ, hardware keyboard, emoji, prediction bar, iPad split/floating, orientation và accessibility**. Mọi con số trong fixture chỉ dùng để học cách tính. Trong production dựa platform layout/insets API và kiểm các trạng thái người dùng thực sự có thể tạo.

## 22. Chồng lớp, zIndex và hit testing trên iOS

Một nút có thể thấy nhưng không nhận tap nếu **một sibling đứng trên**, gesture phủ vùng đó hoặc view bị disabled. Với **UIKit**, kiểm các thuộc tính **isHidden, alpha, isUserInteractionEnabled, point(inside:with:), hitTest(_:with:)**, CALayer zPosition và views order. Với **SwiftUI**, kiểm **ZStack, overlay, zIndex, allowsHitTesting, contentShape và gesture modifiers**.

### 22.1. Một overlay trong suốt vẫn có thể nhận hit tests

**UIKit** ví dụ:

~~~swift
let blockingView = UIView()
blockingView.backgroundColor = .clear
blockingView.isUserInteractionEnabled = true
// Nếu được đặt trên Button và có frame phủ nút,
// blockingView vẫn có thể là hit-test target.
~~~

**Không nhầm background clear với alpha=0**. UIKit có xử lý không nhận hit test với view ẩn hoặc alpha rất nhỏ theo quy tắc framework; một UIView có **alpha=1, backgroundColor=.clear** vẫn là một view trong hit testing khi userInteractionEnabled=true. Kiểm thực tế ở runtime thay vì suy từ màu pixel.

### 22.2. SwiftUI: lớp phủ dành cho hiệu ứng không nhận chạm

~~~swift
Button("Lưu") { /* save */ }
    .overlay {
        Rectangle()
            .stroke(.blue, lineWidth: 2)
            .allowsHitTesting(false)
    }
~~~

Đây là overlay **chỉ để vẽ viền** nên không nên tranh tương tác với Button; **allowsHitTesting(false)** làm ý định rõ ràng. Với overlay modal Loading muốn chặn thao tác có chủ ý, có thể để nhận chạm, nhưng phải đảm bảo state Loading được reset đúng lúc. Không áp allowsHitTesting(false) bừa vào UI thực sự cần nhận thao tác.

### 22.3. Visual position khác vùng hit-test

Transforms/offset và clipping có thể khiến hình vẽ khác vùng layout bạn đo. Với UIKit có thể log target qua **hitTest(point,with:)** ở container để xem view nào nhận touch; với SwiftUI, kiểm gesture modifiers, contentShape và UI test tap thực. Không tự sửa bằng tăng zIndex cho mọi nút; điều đó có thể làm nút vẽ đè modal quan trọng.

## 23. Dynamic Type, đa ngôn ngữ và các kích thước khó

Lỗi layout thường chỉ xuất hiện khi text lớn hoặc bản dịch dài:

| Thay đổi | Triệu chứng | Điều cần kiểm |
|---|---|---|
| Android fontScale 1.5 | Label/Button text cắt | sp, wrap, min constraints, parent height, scroll. |
| iOS Dynamic Type Accessibility sizes | Text lấn nút Lưu | intrinsic content size, stack priority, scroll. |
| vi-VN → de-DE | Chuỗi dịch dài hơn | Buttons không dựa width fixed và text truncation hợp lý. |
| LTR → RTL | Start/end/leading/trailing sai | Android layoutDirection; iOS semanticContentAttribute/SwiftUI environment. |
| Portrait → landscape | Keyboard chiếm phần lớn chiều cao | Vùng scroll và CTA còn truy cập. |
| iPad Stage Manager/multiwindow | Window có thể hẹp bất ngờ | Theo **window size**, không theo screen size cứng. |
| Display cutout/gesture navigation | CTA bị hệ thống che | Safe area/system bar insets. |

### 23.1. dp, sp, px và pt khác nhau

- **Android dp**: đơn vị layout điều chỉnh theo density; **px** là pixel vật lý, giá trị WindowInsets thường trả px.
- **Android sp**: kích thước chữ tính theo font scale; không dùng dp cố định để ép chữ khi user tăng cỡ chữ.
- **iOS pt**: tọa độ logic UIKit/SwiftUI; **pixels = points × display scale** trong điều kiện tương ứng; text có thể thay kích thước với Dynamic Type.

Nếu density Android **3 px/dp**, IME inset **840px** tương ứng **280dp** trong fixture. **Không so 840px với y=580dp rồi kết luận nút nằm dưới keyboard**; đổi cùng hệ đơn vị trước.

### 23.2. Chú ý rounding và boundaries

Khi convert dp↔px, có thể có rounding một vài px. Đừng assert một pixel tuyệt đối trên mọi density; test nên đo **không chồng lên keyboard occlusion**, **visible/tappable** và **không cắt nội dung quan trọng** với tolerance có lý do. Không dùng tolerance lớn để bỏ qua clip thực.

### 23.3. Trải nghiệm accessibility cần hơn screenshot

Layout có thể không clip nhưng **TalkBack/VoiceOver focus order sai**, nút có accessibility label trống hoặc người dùng không cuộn tới hành động chính bằng assistive technology. Dùng **Compose semantics/XCUITest accessibility hierarchy** cùng **device/manual walkthrough**; một ảnh chụp không chứng minh screen reader usable.

## 24. Danh sách dài: virtualized cells và “node mất tích”

Trong **RecyclerView, Compose LazyColumn, SwiftUI List/LazyVStack hoặc UICollectionView/UITableView**, các items thường được **tạo/hiển thị theo viewport**. Không thấy item thứ 200 trong hierarchy khi đang đứng ở đầu danh sách là **bình thường**, không phải data loss.

### 24.1. Chẩn đoán ba lớp

1. **Repository/data** có item 200 không?
2. **Adapter/lazy list state** có key, item count và filter đúng không?
3. **Viewport/scroll layout** có load/render item khi scroll tới không?

Nếu dữ liệu có nhưng key trùng, UI có thể tái sử dụng state sai; nếu parent scroll cao 0, danh sách không hiển thị dù data có. Dùng inspector lúc item nằm trong viewport, không trích một snapshot ở đầu list để kết luận dữ liệu không tồn tại.

### 24.2. Stable keys và identity

Compose **LazyColumn(items, key=...)**, RecyclerView stable IDs khi dùng đúng, SwiftUI **ForEach id** và UITableView/UICollectionView diffable data sources cần identity ổn định để tái sử dụng state. Một item nhìn bị thay thế khi cuộn có thể là lỗi **identity**, không phải constraint. Test với IDs như REPORT-101/REPORT-102, không lấy index/position làm khóa khi data sort/filter.

### 24.3. Tránh tìm view chưa inflate

UI test cần **scroll tới phần tử**, chờ layout/recycler load và assert nội dung theo identity. Nếu automation trực tiếp query một node chưa nằm trong viewport rồi báo FAIL, điều đó chỉ có thể cho thấy test chưa điều khiển scroll, không chứng minh item bị xóa khỏi repository.

## 25. Phân biệt bug layout với bug render/performance

Lỗi “nút xuất hiện muộn” có thể do:

- **State** về muộn hoặc renderer chưa nhận dữ liệu.
- **Measurement/layout** thực hiện lại quá nhiều lần do requestLayout/invalidation.
- **Composition** tốn thời gian ở Compose/SwiftUI.
- **Drawing/GPU** tốn thời gian do clip/blur/shadows/overdraw.
- **Main thread blocking** vì I/O, JSON parsing, DB query hoặc image decode.

**Không dùng screenshot trễ để suy trực tiếp một nguyên nhân**. Android có **System Trace/Perfetto/Compose tracing/Macrobenchmark**; iOS có **Instruments Time Profiler, Core Animation/hitches và os_signpost** tùy Xcode version. Layout Inspector và Xcode View Debugger giúp định vị view, nhưng **không phải công cụ đo benchmark đại diện người dùng**.

### 25.1. Recomposition count không bằng số frame rớt

Theo [Android Compose Performance Tooling](https://developer.android.com/develop/ui/compose/performance/tooling), recomposition counts là tín hiệu, không thay **tracing/benchmarking**. Một composable recompose 10 lần không nhất thiết tệ hơn một layout có remeasure nặng một lần. Đo **frame times/jank** trên profile phù hợp trước khi tối ưu.

### 25.2. Một layout screenshot đẹp nhưng scrolling giật

Nếu mỗi item render blur + shadow + nested layout phức tạp, ảnh tĩnh có thể đẹp nhưng GPU/layout quá tải khi scroll. Nên đo performance scenario lặp được, giảm work trong đo/placement/draw và giữ cùng build/device/thermal profile khi so trước/sau. Không coi tăng zIndex/disable clipping là phương án cải thiện performance không cần đo.

### 25.3. Đừng trace với dữ liệu thật không kiểm soát

Performance traces và hierarchy snapshot có thể chứa resource names, labels, text của người dùng. Sử dụng synthetic fixtures, giới hạn quyền truy cập, retention và redaction phù hợp trước khi gắn artifact vào issue.

## 26. Cây quyết định khi người dùng nói “nút Lưu biến mất”

~~~mermaid
flowchart TD
    A["Tái hiện lỗi, chụp đúng trạng thái"] --> B{"Có Save node trong hierarchy?"}
    B -- "Không" --> C["Kiểm conditional render, route, UI state, account"]
    B -- "Có" --> D{"Measured size > 0?"}
    D -- "Không" --> E["Kiểm constraints, parent measure, intrinsic size"]
    D -- "Có" --> F{"Bounds ở trong vùng nhìn/keyboard-safe?"}
    F -- "Không" --> G["Kiểm insets, placement, scroll, coordinate space"]
    F -- "Có" --> H{"Pixel của Save có nhìn thấy?"}
    H -- "Không" --> I["Kiểm clip, alpha, hidden, occlusion, z-order"]
    H -- "Có" --> J{"Tap thực sự tới Save?"}
    J -- "Không" --> K["Kiểm overlay, hit-test, disabled, pointer intercept"]
    J -- "Có" --> L{"Action đạt kết quả mong đợi?"}
    L -- "Không" --> M["Kiểm state machine, validation, repository, DB"]
    L -- "Có" --> N["Bổ sung regression theo thiết bị/font/keyboard"]
~~~

### 26.1. Đừng bỏ qua câu hỏi đầu tiên

Nếu node không có trong tree vì app đang ở **Saving** hoặc tài khoản không được sửa báo cáo, đó có thể là **UI state đúng**. Kiểm chức năng và quyền trước khi thay layout. Ngược lại, nếu node có nhưng nằm dưới keyboard, đừng sửa ViewModel vì data state không phải nguyên nhân.

### 26.2. Một button có hai vùng quan trọng

**Visual bounds** là nơi button được render; **interaction bounds** là nơi event được nhận, có thể khác do padding, contentShape, min touch target hoặc overlay. Chẩn đoán theo cả **pixel/hierarchy** và **tap behavior**, đặc biệt khi icon nhỏ và gesture handlers tùy biến.

### 26.3. Tìm nguyên nhân bằng phép thử phản chứng

Nếu nghi H1 insets, **tắt keyboard** phải làm nút xuất hiện (giữ state khác không đổi). Nếu nút vẫn không nhận tap khi keyboard ẩn nhưng overlay Loading còn, nghi H2. Nếu tăng font scale làm button bị đẩy ngoài bounds dù keyboard không hiện, nghi H3 hoặc nội dung không scroll; cần thêm testcase tương ứng.

## 27. Tính geometry đúng hệ tọa độ cho fixture

Giả định **window origin ở (0,0)**, content layout không chồng vùng hệ thống, các thanh AppBar/action bar cố định theo policy của fixture.

### 27.1. Android keyboard ẩn

| Vùng | Top y (dp) | Bottom y (dp) | Chiều cao |
|---|---:|---:|---:|
| Status inset | 0 | 24 | 24 |
| AppBar | 24 | 80 | 56 |
| Scrollable content | 80 | 720 | **640** |
| Action bar + Save | 720 | 776 | 56 |
| Navigation inset | 776 | 800 | 24 |

### 27.2. Android keyboard hiện (IME bottom 280)

| Vùng | Top y (dp) | Bottom y (dp) | Chiều cao |
|---|---:|---:|---:|
| Status inset | 0 | 24 | 24 |
| AppBar | 24 | 80 | 56 |
| Scrollable content | 80 | 464 | **384** |
| Action bar + Save | 464 | 520 | 56 |
| Keyboard occlusion | 520 | 800 | 280 |

**Điểm kiểm:** nếu inspector vẫn báo ActionBar top=720/bottom=776 khi keyboard mở và keyboard occlusion bắt đầu ở **y=520**, action bar bị keyboard che hoàn toàn theo mô hình. Sửa hợp lệ phải đưa action bar vào vùng **y=464..520** hoặc có UX thay thế đảm bảo user có thể Save.

### 27.3. iOS keyboard ẩn

| Vùng | Top y (pt) | Bottom y (pt) | Chiều cao |
|---|---:|---:|---:|
| Top safe inset | 0 | 59 | 59 |
| Navigation bar | 59 | 103 | 44 |
| Scrollable content | 103 | 760 | **657** |
| Save action bar | 760 | 810 | 50 |
| Bottom safe inset | 810 | 844 | 34 |

### 27.4. iOS keyboard hiện (bottom inset 336)

| Vùng | Top y (pt) | Bottom y (pt) | Chiều cao |
|---|---:|---:|---:|
| Top safe inset | 0 | 59 | 59 |
| Navigation bar | 59 | 103 | 44 |
| Scrollable content | 103 | 458 | **355** |
| Save action bar | 458 | 508 | 50 |
| Keyboard occlusion | 508 | 844 | 336 |

**Điểm kiểm:** nếu SaveBar vẫn y=760..810 khi keyboard hiện, nó nằm **hoàn toàn trong vùng occlusion y=508..844**. Nếu action bar đúng y=458..508 nhưng không tap được, chuyển sang xem overlay/hit testing, không tiếp tục chỉnh keyboard offset.

### 27.5. Chỉ so khi geometry cùng hệ tọa độ

Các bảng dùng **dp** cho Android và **pt** cho iOS, cùng window-local y bắt đầu 0 trong từng nhánh. Inspector có thể hiển thị **px**, View.frame trong **superview coordinate space**, hoặc layout node bounds đã áp parent transform. Quy đổi và convert cho cùng space trước khi so với những vị trí lý thuyết.

## 28. Ba tình huống quan sát thực nghiệm giả định

Các bảng dưới đây là **mẫu số đo tự tạo** để người học chẩn đoán. **A1/I1, A2/I2, A3/I3 là các testcase độc lập**, không cộng dồn lỗi.

| ID | Platform/trạng thái | Save bounds theo window | Keyboard occlusion | Observation |
|---|---|---|---|---|
| **A1** | Android IME hiện, lỗi inset | y=720..776 dp | y=520..800 dp | Có node 56dp nhưng bị che toàn bộ. |
| **A2** | Android IME hiện, inset đúng | y=464..520 dp | y=520..800 dp | Nhìn thấy, nhưng overlay đang chặn tap. |
| **A3** | Android keyboard ẩn, fontScale1.5 | measuredHeight=0 | Không có | Parent constraints/visibility cần kiểm. |
| **I1** | iOS keyboard hiện, lỗi safe area | y=760..810 pt | y=508..844 pt | SaveBar nằm dưới keyboard. |
| **I2** | iOS keyboard hiện, layout đúng | y=458..508 pt | y=508..844 pt | Bị sibling overlay intercept touch. |
| **I3** | iOS keyboard ẩn, text lớn | UILabel minWidth400 trong container320 | Không có | Unsatisfiable, deficit112pt. |

### 28.1. Đáp án định hướng ban đầu

- **A1/I1:** ưu tiên **insets/keyboard container anchoring**.
- **A2/I2:** ưu tiên **hit-test/overlay state/z-order**, dù geometry đã đúng.
- **A3:** ưu tiên **measurement/constraints/conditional render** trước khi chỉnh keyboard.
- **I3:** xung đột **required constraints**; giải bằng thiết kế flexible/wrap, không ép kích thước container.

### 28.2. Khi nào snapshot chưa đủ?

Đối với **A2/I2**, snapshot có thể thấy overlay nhưng vẫn cần **tap attempt + event/gesture instrumentation** để chứng minh overlay nhận event. Với A3, nếu node thực tế **GONE** chứ không chỉ width/height 0, hướng điều tra là state visibility. Với I3, warning Auto Layout và constraint identifiers củng cố bằng chứng chứ screenshot alone không đủ.

## 29. Bằng chứng chẩn đoán có thể đối chiếu sau sửa

Một hồ sơ tối thiểu cho **A1 Android**:

~~~yaml
caseId: A1
isExample: true
platform: Android
appBuild: AND-2.4.0-24060
os: API-35
viewportDp: { width: 360, height: 800 }
fontScale: 1.0
locale: vi-VN
keyboard: visible
insetsDp: { topStatus: 24, navBottom: 24, imeBottom: 280 }
expectedSaveYDp: [464, 520]
observedSaveYDp: [720, 776]
symptom: "Save button is entirely behind IME"
hypothesis: "Parent did not apply effective IME bottom inset"
evidence:
  screenshot: "PLACEHOLDER_NOT_UPLOADED"
  hierarchySnapshot: "PLACEHOLDER_NOT_UPLOADED"
  traceId: "CASE-A1-FIXTURE"
privacyClass: SYNTHETIC_TEST_DATA
~~~

**Không coi placeholder thành artifact thật.** Trong dự án, thêm **device/profile, target SDK, test account, animation state, timezone/UTC timestamp, source-code commit, actual artifact URI và checksum**. Nếu muốn lưu evidence trước/sau, tạo IDs riêng cho baseline và fixed build; không ghi đè snapshot lỗi cũ.

### 29.1. Mỗi artifact trả lời một câu hỏi

| Artifact | Câu hỏi được hỗ trợ |
|---|---|
| Screenshot trước/sau | Pixel bị che/cắt đã biến mất chưa? |
| View hierarchy snapshot | Node cha/con, geometry và thuộc tính đổi thế nào? |
| Console warning/stack | Constraint nào bị break, code nào tạo? |
| Event/touch trace | Lớp nào nhận tap; button action có chạy? |
| UI test result | User có thể thực hiện lưu trên build này? |
| DB/repository assertion | Việc lưu thành công thật, không chỉ marker UI? |
| Performance trace | Layout work/frame pacing có cải thiện không? |

### 29.2. Không log nội dung người dùng thật khi đo geometry

Log frames/insets cần **vị trí/kích thước, view ID và fixture data**. Đừng dump toàn bộ label text/tokens/photo vào issue. Nếu công cụ hierarchy tự thu text nhạy cảm, chạy với tài khoản/test data tổng hợp, áp retention/access policies và redact trước chia sẻ.

### 29.3. Evidence link cần checksum đúng file

Một file ảnh đã redact phải có **SHA-256 tính trên bytes của file sau redact**. Một identifier **EVD-A1-BEFORE** trong báo cáo không chứng minh file tồn tại; phải kiểm artifact storage path và retrieval thực. Nếu chưa có đường dẫn thật, trạng thái là **EVIDENCE_PENDING**, không ghi VERIFIED.

## 30. Kotlin unit: kiểm phép tính inset bằng dữ liệu fixture

Trong ứng dụng, **kích thước thực phải đến từ WindowInsets/layout pass**, nhưng có thể unit test helper tính khả năng dùng nội dung để ngăn double-inset:

~~~kotlin
data class EditorViewport(
    val height: Int,
    val topInset: Int,
    val navigationBottom: Int,
    val imeBottom: Int,
    val appBar: Int,
    val actionBar: Int
)

fun effectiveBottomInset(
    navigationBottom: Int,
    imeBottom: Int
): Int = maxOf(navigationBottom, imeBottom)

fun scrollAreaHeight(input: EditorViewport): Int {
    val bottom = effectiveBottomInset(
        input.navigationBottom, input.imeBottom
    )
    return (input.height -
        input.topInset -
        input.appBar -
        input.actionBar -
        bottom).coerceAtLeast(0)
}
~~~

Unit tests:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EditorViewportTest {
    private val hidden = EditorViewport(
        height = 800,
        topInset = 24,
        navigationBottom = 24,
        imeBottom = 0,
        appBar = 56,
        actionBar = 56
    )

    @Test
    fun hiddenKeyboardLeaves640Dp() {
        assertEquals(640, scrollAreaHeight(hidden))
    }

    @Test
    fun visibleKeyboardLeaves384Dp() {
        assertEquals(
            384,
            scrollAreaHeight(hidden.copy(imeBottom = 280))
        )
    }

    @Test
    fun doesNotCountNavigationBottomTwice() {
        val visible = hidden.copy(imeBottom = 280)
        assertEquals(
            280,
            effectiveBottomInset(
                visible.navigationBottom,
                visible.imeBottom
            )
        )
        assertEquals(384, scrollAreaHeight(visible))
    }
}
~~~

**Giới hạn test:** Int đang dùng **cùng đơn vị dp giả lập**; WindowInsetsCompat trả **px**, phải quy đổi hoặc giữ thống nhất ở production. Không lấy **640/384** làm UI pixel assertion trên mọi thiết bị; unit test chỉ bảo vệ **công thức fixture**. UI integration cần đọc insets thật và chứng minh SaveButton còn tappable.

## 31. Swift XCTest: kiểm phép tính geometry cho fixture iOS

Tương tự, một helper test thuần Swift có thể tính vùng layout hợp lệ, không thao tác UIKit runtime:

~~~swift
import Foundation

struct EditorWindowGeometry {
    let height: CGFloat
    let topSafe: CGFloat
    let bottomSafe: CGFloat
    let keyboardBottom: CGFloat
    let navigationBar: CGFloat
    let actionBar: CGFloat

    var effectiveBottom: CGFloat {
        max(bottomSafe, keyboardBottom)
    }

    var scrollableHeight: CGFloat {
        max(
            0,
            height - topSafe - navigationBar -
                actionBar - effectiveBottom
        )
    }
}
~~~

~~~swift
import XCTest

final class EditorGeometryTests: XCTestCase {
    let hidden = EditorWindowGeometry(
        height: 844,
        topSafe: 59,
        bottomSafe: 34,
        keyboardBottom: 0,
        navigationBar: 44,
        actionBar: 50
    )

    func testKeyboardHiddenHas657Points() {
        XCTAssertEqual(hidden.scrollableHeight, 657)
    }

    func testKeyboardVisibleHas355Points() {
        let visible = EditorWindowGeometry(
            height: 844,
            topSafe: 59,
            bottomSafe: 34,
            keyboardBottom: 336,
            navigationBar: 44,
            actionBar: 50
        )
        XCTAssertEqual(visible.effectiveBottom, 336)
        XCTAssertEqual(visible.scrollableHeight, 355)
    }
}
~~~

**Đây là unit test thuật toán minh họa**, không phải test thực của UIKeyboardLayoutGuide hay SwiftUI safe area. Một XCUITest phải kiểm Save **hittable và user hoàn thành hành động** khi keyboard mở; test thiết bị thêm iPad floating keyboard nếu scope cần.

## 32. Kiểm UI thực trên Android và iOS

Khi sửa geometry, cần bảo vệ **kết quả người dùng thực hiện được**, không chỉ giá trị tính toán của một helper. Các test dưới đây là **skeleton có yêu cầu fixture**, không khẳng định đã được build/chạy trong bài soạn Markdown.

### 32.1. Compose UI test: mở keyboard rồi nhấn Lưu

~~~kotlin
class EditorKeyboardUiTest {
    @get:Rule
    val composeRule = createAndroidComposeRule<MainActivity>()

    @Test
    fun saveCanBePressedAfterEnteringText() {
        val title = composeRule.onNodeWithTag("editor.title")
        title.assertExists()
        title.performTextInput("Kiểm tra van A")

        // Dùng fixture điều khiển keyboard/IME trên test device;
        // thực tế phải xác nhận keyboard đã mở.
        val save = composeRule.onNodeWithTag("editor.save")
        save.assertIsDisplayed()
        save.assertIsEnabled()
        save.performClick()

        composeRule.onNodeWithTag("editor.saved")
            .assertExists()
        // Cần thêm repository/DB assertion nếu tiêu chí là COMMIT.
    }
}
~~~

**Điều kiện:** imports/JUnit Rule, MainActivity, tags và fixture sẵn có; **performTextInput** có thể tự thay focus nhưng không phải bằng chứng IME đã hiển thị ở mọi emulator. Với mục tiêu keyboard-specific, test harness phải **xác minh WindowInsetsCompat.Type.ime đang visible** trước khi kiểm nút, hoặc ghi screenshot/system UI state. Nếu Save bị phủ overlay và framework vẫn tìm được node, **performClick thất bại** mới là tín hiệu cần điều tra hit testing; không làm giả kết quả bằng gọi ViewModel.save trực tiếp.

### 32.2. XCUITest: khi keyboard mở, button phải hittable

~~~swift
import XCTest

final class FieldNotesKeyboardUITests: XCTestCase {
    @MainActor
    func testSaveIsOperableWithKeyboardOpen() {
        let app = XCUIApplication()
        app.launchArguments = ["-ui-testing", "-editor-fixture"]
        app.launch()

        let title = app.textFields["editor.title"]
        let save = app.buttons["editor.save"]
        XCTAssertTrue(title.waitForExistence(timeout: 8))

        title.tap()
        title.typeText("Kiểm tra van A")
        XCTAssertTrue(app.keyboards.firstMatch.exists)
        XCTAssertTrue(save.exists)
        XCTAssertTrue(
            save.isHittable,
            "Save phải có hit target khi keyboard mở"
        )
        save.tap()
        XCTAssertTrue(
            app.staticTexts["editor.saved"]
                .waitForExistence(timeout: 8)
        )
    }
}
~~~

**Cảnh báo fixture:** app phải hỗ trợ các launch arguments trên **debug/test binary**; test target cần thiết bị/simulator và keyboard configuration phù hợp. **XCUITest.isHittable** là tín hiệu mạnh nhưng không phải chứng minh backend/local DB COMMIT; cần assert kết quả save thật. Với hardware keyboard, app.keyboards có thể không hiện dù text input vẫn hoạt động, nên test này cố ý nhắm **software keyboard on-screen**.

### 32.3. Một test regression cần ghi đúng build

Nếu test trên **AND-2.4.0-24061** hoặc **IOS-2.4.0-143** sau fix, tạo **RUN-FIX** mới và so với evidence của build cũ; không sửa run A1/I1 bị lỗi thành PASS. Test trên iOS không bảo vệ Android WindowInsets; phải chạy hai platform theo scope.

### 32.4. Unit math PASS chưa chứng minh UI PASS

Một hàm trả 384dp đúng nhưng **View hierarchy không hề dùng hàm đó**; unit vẫn xanh trong khi Save ở y=720–776. Vì vậy **gating phải xem UI/device test** trên đúng OS/window config, không tính helper unit test thay cho thao tác thực.

## 33. Ma trận 60 ca kiểm thử lỗi hierarchy/layout

**E01–E60 là các kịch bản thiết kế, không phải 60 kết quả PASS.** Mỗi ca là **fixture độc lập** trừ khi mô tả một chuỗi thao tác nội bộ; nếu muốn ghi run vào CI, tạo testcase/run/evidence với build và device profile xác định.

| Mã | Đầu vào / triệu chứng | Quan sát bắt buộc | Kết luận hoặc expected |
|---|---|---|---|
| **E01** | Android keyboard ẩn, viewport 360×800dp | Insets top24/nav24, AppBar56/action56 | Scrollable 640dp. |
| **E02** | Android keyboard hiện, IME280dp | Effective bottom=max(24,280) | Scrollable **384dp**. |
| **E03** | Android nhầm cộng nav24+IME280 | Effective bottom=304 | Bắt lỗi **double-inset 24dp**. |
| **E04** | Android Save y=720..776, IME bắt đầu y520 | Hierarchy node tồn tại | Button **hoàn toàn bị che**. |
| **E05** | Android Save y=464..520, keyboard hiện | Geometry đúng | Không có overlap với keyboard. |
| **E06** | Android Save đúng vị trí nhưng tap không chạy | Xem overlay/pointer event | Không tự tăng padding. |
| **E07** | Android Save measuredHeight=0 | MeasureSpec/parent constraints | Phân loại measurement trước. |
| **E08** | Android Save GONE do state | Visibility và condition | Không gán lỗi Auto Layout. |
| **E09** | Android View in FrameLayout không clip | Parent child bounds/draw | Kiểm hit target và overlap. |
| **E10** | ConstraintLayout width=0dp có start/end anchors | Measured width thực | Có thể là MATCH_CONSTRAINT hợp lệ. |
| **E11** | ConstraintLayout thiếu vertical anchor | Layout Inspector/View preview | Runtime vị trí sai, bổ sung anchors. |
| **E12** | Compose padding trước background | Modifier wrapper/bounds | Background phủ cả padding. |
| **E13** | Compose background sau padding | Modifier wrapper/bounds | Background chỉ phủ nội dung bên trong. |
| **E14** | Compose requiredSize lớn hơn parent | Layout/render/bounds | Có nguy cơ tràn/clip. |
| **E15** | Compose offset Save lên 100dp | Placement nhưng footprint không đổi | Không coi là fix keyboard bền vững. |
| **E16** | Compose recompose count tăng khi nhập | Component Tree counter | Tín hiệu; không tự kết luận jank. |
| **E17** | Compose testTag có, tap fail | Hit testing, overlay | Kiểm pointer intercept. |
| **E18** | Compose semantics merge làm text node khó tìm | Merged/unmerged semantics | Không suy view biến mất. |
| **E19** | Android API35 target35 edge-to-edge | Status/nav insets ownership | Không để CTA dưới system bar. |
| **E20** | Android Layout Inspector bật attribute inspection | Foreground Activity restart | Không nhầm restart do tool với bug. |
| **E21** | iOS viewport 390×844pt, keyboard ẩn | Safe top59/bottom34, bars44/50 | Scrollable **657pt**. |
| **E22** | iOS keyboard bottom336pt | Effective max(34,336) | Scrollable **355pt**. |
| **E23** | iOS cộng bottom34+keyboard336 | Double avoidance | Bắt sai padding **34pt**. |
| **E24** | iOS Save y=760..810, keyboard bắt đầu y508 | Xcode View Debugger | Button bị che hoàn toàn. |
| **E25** | iOS Save y=458..508, keyboard hiện | Geometry đúng | Có thể tap nếu không overlay. |
| **E26** | iOS Save có bounds đúng nhưng tap fail | UI hitTest/overlay | Phân loại event interception. |
| **E27** | UIView alpha=1 background clear | Hit testing behavior | View vẫn có thể chặn tap. |
| **E28** | UIView isHidden=true | View debugger/hit test | Không xem là tappable. |
| **E29** | SwiftUI overlay chỉ vẽ viền | allowsHitTesting(false) | Không chặn Button. |
| **E30** | SwiftUI offset Save -100pt | Layout footprint không đổi | Chưa chứng minh UX đúng. |
| **E31** | SwiftUI GeometryReader đo proxy.size | Container size và coordinate space | Không đồng nhất với full screen. |
| **E32** | SwiftUI safeAreaInset.bottom cho CTA | Content region và button position | Scroll/CTA cùng xử lý inset. |
| **E33** | SwiftUI ignoresSafeArea cho toàn form | CTA có thể xuống system area | Chỉ áp cho background khi phù hợp. |
| **E34** | UIKit minWidth400 trong container320 margin16 | Available288 | Required deficit **112pt**. |
| **E35** | UIKit unsatisfiable warning | Symbolic breakpoint/constraint IDs | Điều tra rule xung đột. |
| **E36** | UIKit ambiguous constraints | Kiểm hasAmbiguousLayout/layout tree | Thêm missing constraint hợp lý. |
| **E37** | UIKit logical error không warning | Frame/safe area/hierarchy | Sửa policy, không chờ log. |
| **E38** | UIKit translatesAutoresizingMaskIntoConstraints=true khi tự add | Constraint logs | Tắt trước programmatic constraints phù hợp. |
| **E39** | UIKit keyboardLayoutGuide với docked keyboard | Inspect guide top anchor | SaveBar theo guide. |
| **E40** | iPad floating keyboard | followsUndockedKeyboard/tracking policy | Không áp docked assumptions. |
| **E41** | Android fontScale1.5 | Label measured dimensions và wrap | Không clip text/button. |
| **E42** | iOS Dynamic Type rất lớn | Stack/hugging/compression/scroll | Text/nút thao tác được. |
| **E43** | RTL layout | Leading/trailing/start/end | Không dùng left/right bừa. |
| **E44** | Landscape + keyboard | Content available nhỏ | Form vẫn scroll tới Save. |
| **E45** | RecyclerView item200 chưa trong tree | Viewport virtualization | Scroll tới trước khi kết luận. |
| **E46** | SwiftUI List item200 chưa render | Lazy list/identity | Không kết luận data mất. |
| **E47** | Compose LazyColumn key trùng | State identity/reuse | Không trộn dữ liệu hai rows. |
| **E48** | UILabel có constraint logic đúng nhưng text bị cắt | Intrinsic content/lineBreak | Xem line count/priority. |
| **E49** | Android insets trả 840px, density3 px/dp | Quy đổi units | **280dp**, không phải 840dp. |
| **E50** | iOS frame ở superview A so với keyboard window | Coordinate conversion | So đúng cùng space. |
| **E51** | Xcode breakpoint dừng giữa keyboard animation | Timeline | Chụp ổn định và thử lại không debugger. |
| **E52** | Android screenshot đẹp nhưng Save không nhận click | Event dispatch test | UI vẫn FAIL. |
| **E53** | Android node có testTag nhưng invisible | Semantics + layout | Không xem assertExists là đủ. |
| **E54** | iOS VoiceOver không đọc Save label | Accessibility hierarchy | Sửa label/focus, không chỉ frame. |
| **E55** | iOS/Android layout có jank khi scroll | System trace/Instruments | Đo frame times, không chỉ counter. |
| **E56** | Offline response trễ làm mất Save | State/repository event trace | Có thể không phải layout bug. |
| **E57** | Inspector snapshot chứa tên khách thật | Evidence privacy review | Dùng dữ liệu tổng hợp/redact. |
| **E58** | Artifact URI không có file thật | Evidence validator | MISSING, không đánh dấu VERIFIED. |
| **E59** | Test fix Android PASS nhưng iOS chưa chạy | Platform coverage | iOS vẫn NOT_VERIFIED. |
| **E60** | RC mới fix hierarchy | New build/run/evidence | Giữ history lỗi trên RC cũ. |

### 33.1. Các ca quan trọng cần làm đầu tiên

Ưu tiên **E01–E08, E19–E27, E32–E40, E41–E44, E49–E54 và E57–E60**. Đây là những ca có thể khiến user **không hoàn thành tác vụ, chạm sai, mất nội dung hoặc không thể kiểm chứng fix**. Những ca hiệu năng nâng cao nên đo khi có symptom và risk; không lấy số lượng 60 làm thước đo coverage thật.

### 33.2. Không gộp các ca nền tảng

**E02 Android 384dp** và **E22 iOS 355pt** đều kiểm keyboard avoidance nhưng **không dùng chung số/insets API**. Có thể chia sẻ ý tưởng assertion “Save tappable when keyboard open”, còn phần tính geometry và tool phải tách theo platform.

### 33.3. Một testcase có thể cần nhiều tầng

**E04/E24** cần hierarchy + screenshot để thấy button bị che. **E06/E26** cần gesture/touch event. **E16/E55** cần performance traces. Một snapshot có thể giúp triage nhiều ca, nhưng không vì có snapshot mà khẳng định cả ba loại lỗi đều được chứng minh.

## 34. Hai mươi kịch bản Gherkin để chống lỗi layout tái diễn

Các Scenario là **tiêu chí có thể tự động hóa**, không phải kết quả đã chạy. Khi thực thi trên build thật, cần device setup, test fixtures, screenshot/hierarchy snapshot và log đúng phạm vi.

~~~gherkin
Feature: Phân tích và bảo vệ bố cục FieldNotes Android/iOS

  Scenario: Android keyboard ẩn có vùng nhập đúng
    Given viewport Android là 360 x 800 dp
    And top inset là 24 dp và navigation inset là 24 dp
    And AppBar và SaveBar đều 56 dp
    When keyboard không hiện
    Then vùng cuộn còn 640 dp
    And SaveBar không nằm dưới navigation area

  Scenario: Android IME hiện không cộng navigation hai lần
    Given Android IME bottom inset là 280 dp
    And navigation bottom inset là 24 dp
    When editor tính vùng cuộn
    Then effective bottom inset là 280 dp
    And scrollable content còn 384 dp

  Scenario: Android button bị keyboard che phải được phát hiện
    Given IME bắt đầu tại y 520 dp
    And SaveButton có bounds y 720 đến 776 dp
    When người dùng thử nhấn Lưu
    Then test không được báo button tappable
    And evidence phải ghi lỗi placement hoặc insets

  Scenario: Android Save đặt đúng nhưng overlay chặn chạm
    Given SaveButton có bounds y 464 đến 520 dp
    And một overlay có handler phủ button
    When người dùng thử nhấn Lưu
    Then overlay có thể chặn button action
    And chẩn đoán chuyển từ insets sang hit testing

  Scenario: Android ConstraintLayout width 0dp không phải lỗi tự động
    Given view có width 0dp trong ConstraintLayout
    And view có start và end constraints hợp lệ
    When layout được đo
    Then actual measured width có thể lớn hơn 0
    And test không gọi mọi 0dp là zero-size bug

  Scenario: Compose modifier order thay đổi vùng background
    Given Box có padding và background modifiers
    When đảo thứ tự hai modifiers
    Then phạm vi background có thể thay đổi
    And không suy layout tree chỉ từ màu pixel

  Scenario: Compose recompose counter không chứng minh jank
    Given composable recompose nhiều lần khi nhập
    When reviewer điều tra lag
    Then phải đo tracing hoặc benchmark theo workload
    And không tự phân loại bug chỉ từ counter

  Scenario: Android fontScale lớn vẫn thao tác được Save
    Given fontScale Android là 1.5
    And keyboard mở
    When user cuộn và nhấn Lưu
    Then không có clip chặn thao tác chính
    And title/body vẫn giữ nguyên

  Scenario: iOS keyboard ẩn có safe area đúng
    Given window iOS cao 844 pt
    And top safe 59 pt, bottom safe 34 pt
    And nav bar 44 pt và SaveBar 50 pt
    When keyboard ẩn
    Then scrollable content cao 657 pt

  Scenario: iOS keyboard hiện dùng effective bottom đúng
    Given bottom safe là 34 pt và keyboard inset là 336 pt
    When keyboard hiện trên fixture iOS
    Then scrollable content còn 355 pt
    And không cộng 34 pt lần nữa

  Scenario: iOS SaveBar bị keyboard che
    Given keyboard occlusion bắt đầu tại y 508 pt
    And SaveBar vẫn ở y 760 đến 810 pt
    When user mở bàn phím rồi cố Lưu
    Then SaveBar bị che hoàn toàn
    And fix phải xử lý keyboard layout chứ không cố đổi màu

  Scenario: iOS SaveBar đúng geometry vẫn có thể không tap
    Given SaveBar ở y 458 đến 508 pt
    And một UIView background clear phủ toàn màn có interaction enabled
    When user nhấn Save
    Then hit testing có thể chọn overlay
    And cần kiểm UIView hierarchy và event route

  Scenario: UIKit required constraints không có nghiệm
    Given container width 320 pt và leading trailing mỗi bên 16 pt
    And label required minimum width là 400 pt
    When Auto Layout giải constraints
    Then available width chỉ là 288 pt
    And conflict deficit là 112 pt

  Scenario: Xcode symbolic breakpoint bắt lỗi constraint
    Given UIKit phát sinh unsatisfiable constraints
    And debugger có symbolic breakpoint UIViewAlertForUnsatisfiableConstraints
    When runtime phát cảnh báo
    Then debugger có thể dừng để xem stack và constraint IDs
    And lỗi phải được sửa thay vì bỏ qua warning

  Scenario: SwiftUI offset không sửa measurement của parent
    Given Button được offset âm để tránh keyboard
    When layout tính chỗ dành cho các siblings
    Then footprint gốc của Button không tự thay đổi
    And phải kiểm overlap/hit testing trước khi coi fix thành công

  Scenario: SwiftUI safeAreaInset giữ không gian cho SaveBar
    Given màn editor có ScrollView và SaveBar
    When keyboard hiện
    Then người dùng có thể cuộn tới nội dung cần chỉnh
    And SaveBar vẫn nằm trong vùng tương tác hợp lệ

  Scenario: Lazy list item chưa xuất hiện trong hierarchy
    Given REPORT-200 có trong repository
    And list đang đứng ở đầu viewport
    When inspector không thấy item 200
    Then test cần scroll tới vị trí item trước khi kết luận
    And không tự coi đó là data loss

  Scenario: Screenshot không chứng minh touch được
    Given SaveButton nhìn thấy trên ảnh
    And một overlay nhận event trước button
    When user nhấn Lưu
    Then UI test phải FAIL nếu save action không chạy
    And screenshot đẹp không được thay tap assertion

  Scenario: Trước và sau sửa giữ evidence khác nhau
    Given bug A1 được quan sát trên build AND-2.4.0-24060
    When nhóm sửa insets trên build mới
    Then tạo run và snapshot mới cho build mới
    And evidence lỗi của build cũ vẫn được lưu

  Scenario: Hai platform phải được xác minh riêng
    Given Android editor đã PASS keyboard interaction
    And iOS editor chưa chạy test
    When nhóm đánh giá release
    Then không kết luận iOS đã được xác minh
    And quyết định phụ thuộc scope và release gate
~~~

### 34.1. Bốn loại Then khác nhau

Trong các kịch bản trên, **Then** có thể nói về **phép tính**, **layout/hit behavior**, **nguyên tắc triage**, hoặc **quy trình evidence**. Không phải mọi Then đều có thể viết thành một assert element.exists. Với cảnh báo performance hoặc policy, cần trace reviewer/manual validation phù hợp.

### 34.2. Gherkin không phải giấy chứng nhận PASS

Để chạy được các kịch bản cần step bindings, fixture, build, toolchain và runner; phải thu **actual output** và gắn vào run. Một dòng Gherkin chưa chạy mang trạng thái **DESIGNED/NOT_RUN**, không được tính vào 20 PASS.

## 35. Bài thực hành tổng hợp P1–P9

### 35.1. Quy ước

Sử dụng **các fixture của mục 4, 27, 28 và 33**. Nếu một đề ghi “nhánh độc lập”, phải **reset trạng thái**; không áp sửa từ P3 sang P4 mà không được đề yêu cầu. Không tự chạy build hay dùng dữ liệu sản xuất; người học có thể thiết kế test/giải các phép tính trên giấy, rồi thử trên Android Studio/Xcode nếu có môi trường.

### 35.2. P1 — Tính vùng scroll và action bar trên Android

**Đề:** Android viewport cao **800dp**, status top=24dp, navigation bottom=24dp, AppBar=56dp, SaveBar=56dp; keyboard IME bottom=280dp khi mở. Inset IME đã **bao gồm** vùng navigation, không cộng riêng.

1. Tính scrollable height khi keyboard ẩn và khi keyboard hiện.
2. Tính vị trí **top/bottom của AppBar, content, SaveBar và keyboard** trong cả hai trạng thái.
3. Một developer cộng nav24+IME280; tính độ lệch và mô tả triệu chứng.
4. Nếu Layout Inspector báo SaveBar y=720..776 lúc keyboard mở, phân loại lỗi và bằng chứng cần lấy.
5. Một phép đo WindowInsets trả **840px**, density=3 px/dp. Đổi sang dp và giải thích vì sao không so với vị trí dp trước quy đổi.

**Nộp:** hai bảng y-coordinates, công thức và một bug report ngắn.

### 35.3. P2 — Tính safe area và keyboard trên iOS

**Đề:** Window cao **844pt**, top safe=59pt, bottom safe=34pt, NavigationBar=44pt, SaveBar=50pt, keyboard inset=336pt. Keyboard thay thế vùng bottom safe trong phép tính.

1. Tính scrollable heights keyboard ẩn/hiện.
2. Tính y-range của SaveBar ở cả hai trạng thái.
3. Nếu View Debugger cho thấy SaveBar vẫn y=760..810 khi keyboard hiện, điều gì sai?
4. Nếu code đã trừ keyboard 336pt ở SwiftUI safe area và còn thêm padding.bottom=336pt, chỉ ra nguy cơ double avoidance.
5. Phân biệt nội dung **keyboardLayoutGuide** và **một hằng số offset -336pt** về khả năng thích ứng iPad/hardware keyboard.

### 35.4. P3 — Hai lỗi Android trông giống nhau nhưng khác nguyên nhân

**Hai ca độc lập:**

- **P3-A:** IME mở, Save y=720..776dp, keyboard y=520..800dp. Save trong hierarchy và measuredHeight=56dp.
- **P3-B:** IME mở, Save y=464..520dp, thấy rõ pixel của nút nhưng tap không gọi action. Có Overlay full-screen với pointerInput handler.

**Yêu cầu:** phân loại nguyên nhân cho từng ca, nêu **Layout Inspector properties** cần kiểm, bằng chứng touch cần đo, thay đổi code phù hợp, **negative control** và cách xác nhận fix. Giải thích vì sao không nên thêm 300dp marginBottom cho cả hai ca.

### 35.5. P4 — UIKit xung đột constraints và lỗi logic không warning

**Hai nhánh độc lập:**

- **P4-A:** UILabel required width≥400pt, container 320pt, leading/trailing 16pt; Auto Layout log “Unable to simultaneously satisfy constraints”.
- **P4-B:** SaveBar có constraints nhất quán neo vào **root.bottom** nên không log warning, nhưng keyboard làm nó bị che.

**Yêu cầu:**

1. Tính available width và deficit của P4-A.
2. Phân biệt **unsatisfiable** P4-A với **logical error** P4-B.
3. Mô tả tạo symbolic breakpoint, constraint identifiers và bước tìm root cause.
4. Nêu cách sửa phù hợp cho cả hai (không ép width=400 trong container320, không neo root.bottom nếu UX cần keyboard avoidance).
5. Lý giải khi nào cần kiểm **hasAmbiguousLayout** hoặc missing constraints.

### 35.6. P5 — Compose modifier order và container clipping

**Hai nhánh độc lập:**

- **P5-A:** Box có Modifier.background(Yellow).padding(16dp).size(80dp); một Box khác dùng Modifier.padding(16dp).background(Cyan).size(80dp).
- **P5-B:** SaveButton bị Modifier.offset(y=-100dp) để “né keyboard”, nhưng các sibling vẫn layout theo footprint gốc.

**Yêu cầu:** giải thích nơi background được vẽ, offset khác padding và requiredSize, tại sao snapshot nhìn đẹp chưa đủ, cách tìm node qua Compose Layout Inspector và cách sửa P5-B bằng layout/insets policy thay vì offset cứng.

### 35.7. P6 — SwiftUI và UIKit hit testing

**Hai nhánh độc lập** đều có SaveBar ở y=458..508pt đúng vùng trên keyboard:

- **P6-A:** UIKit UIView phủ full-screen, backgroundColor.clear, alpha=1, isUserInteractionEnabled=true.
- **P6-B:** SwiftUI Button có overlay dùng để vẽ viền nhưng overlay nhận gesture không cần thiết.

**Yêu cầu:** nêu phép kiểm để chứng minh **lớp nào nhận tap**, tại sao pixel thấy nút không đủ, cách cấu hình overlay decorative không chặn hit, vai trò **zIndex/point(inside:with:)/hitTest** và test nào phải fail khi button không nhận hành động.

### 35.8. P7 — Thử font lớn, list ảo hóa và đa nền tảng

**Ba nhánh độc lập:**

1. Android fontScale=1.5 khiến label của SaveBar bị cắt, trong khi width/height hardcode ở parent.
2. iOS Dynamic Type rất lớn và bản dịch tiếng Đức khiến label dài, UIKit tự break constraint.
3. Người kiểm thử tìm REPORT-200 trong hierarchy của LazyColumn/List khi đang ở đầu danh sách và kết luận “mất dữ liệu”.

**Yêu cầu:** mô tả root investigation, các test/reports nên có, cách sửa theo flexible layout/scroll và tại sao **list virtualization** không phải data loss. Đề xuất device/locale/accessibility matrix tối thiểu cho một lần release.

### 35.9. P8 — Bằng chứng và lỗi “sửa nhưng không chứng minh”

**Fixture riêng:** một developer đính screenshot sau fix Android, không có layout snapshot trước/sau, không ghi build, screenshot có tên khách hàng thật và được upload vào kho công khai. Họ ghi “mọi Android/iOS đã PASS”.

**Yêu cầu:**

1. Nêu ít nhất **sáu điểm thiếu/sai** của báo cáo.
2. Đề xuất **evidence manifest** có build, OS, viewport, keyboard, insets, expected/actual bounds, screenshot, hierarchy snapshot, test outcome, privacy policy và checksum.
3. Mô tả xử lý ảnh chứa dữ liệu cá nhân thật theo policy, không chia sẻ tiếp.
4. Vì sao Android PASS không chứng minh iOS?
5. Khi snapshot được xuất ra nhưng artifact URI không tồn tại, báo trạng thái nào?

### 35.10. P9 — Release gate cho tám ca smoke của hai platform

Một **release smoke fixture riêng** dùng tám test cases sau; **không cộng vào 60 design cases như số PASS**:

| ID | Test | Kết quả RC-03 |
|---|---|---|
| **S01** | Android keyboard hidden layout | **PASS** |
| **S02** | Android keyboard visible Save tappable | **FAIL** |
| **S03** | Android overlay state không chặn Save khi idle | **FAIL** |
| **S04** | Android fontScale1.5 usable | **PASS** |
| **S05** | iOS keyboard hidden layout | **PASS** |
| **S06** | iOS keyboard visible Save tappable | **FAIL** |
| **S07** | iOS overlay hit-test proof | **BLOCKED** (lab chưa cấp screenshot/hit trace) |
| **S08** | iOS Dynamic Type/VoiceOver Save flow | **NOT_RUN** (chưa có người/test device) |

**Release policy giả định**: tất cả test **Save-with-keyboard** S02/S06 phải PASS; không còn P1 layout defect; execution coverage ≥95%; pass rate trên executed ≥95%; không còn essential BLOCKED/NOT_RUN nếu không có risk acceptance rõ; evidence phải đủ cho các ca quan trọng.

1. Tính số planned/executed/pass/fail/blocked/not-run, coverage và pass rate.
2. Quyết định **GO/NO-GO RC-03** và giải thích.
3. Nếu team cộng BLOCKED vào executed, tỷ lệ sai là bao nhiêu?
4. Đề xuất thứ tự xử lý fix, lab blocker, scheduling và retest.
5. Trong một **RC-04 giả định độc lập**, S01–S08 đều được chạy trên build mới và **8 PASS**, không có P1 và evidence hợp lệ. Có thể đề xuất GO không? Có sửa kết quả RC-03 không?

### 35.11. Sản phẩm bài làm

Mỗi nhóm nộp **bảng geometry có đơn vị, hai snapshot giả lập có before/after, classification/root-cause hypothesis, code fix outline, UI/backend test oracle, test matrix theo platform và release decision**. Nếu chưa có toolchain, mô tả **expected evidence và giới hạn**, không tự tạo báo cáo PASS.

## 36. Đáp án tự đối chiếu P1–P9

### 36.1. P1 — Android geometry

| Trạng thái | Scroll | AppBar | Content | SaveBar | Bottom blocked |
|---|---:|---|---|---|---|
| Keyboard ẩn | **640dp** | 24..80 | 80..720 | 720..776 | Nav 776..800 |
| IME hiện | **384dp** | 24..80 | 80..464 | 464..520 | IME 520..800 |

**Chênh 256dp**. Không cộng 24+280; cộng sai khiến effective bottom=304dp, scroll height=360dp và **double gap 24dp** theo fixture. SaveBar y=720..776 khi IME y=520..800 là **H1 placement/inset bug**, snapshot cần root/action bar bounds và IME insets. **840px / (3px/dp) = 280dp**; so px với dp là lỗi đơn vị.

### 36.2. P2 — iOS geometry

| Trạng thái | Scroll | Navigation | Content | SaveBar | Bottom blocked |
|---|---:|---|---|---|---|
| Keyboard ẩn | **657pt** | 59..103 | 103..760 | 760..810 | Safe 810..844 |
| Keyboard hiện | **355pt** | 59..103 | 103..458 | 458..508 | IME 508..844 |

**Chênh 302pt**. SaveBar y=760..810 khi keyboard hiện bị che hoàn toàn; **H1**. Nếu SwiftUI container đã co theo keyboard nhưng còn padding thêm 336pt thì **double avoidance**, gây khoảng trống/CTA nhảy quá cao. **keyboardLayoutGuide** theo layout hệ thống khi keyboard docked và có tracking tùy cấu hình khi undocked; offset -336 chỉ phù hợp một fixture và không thích nghi keyboard khác.

### 36.3. P3 — Hai Android bugs khác nhau

- **P3-A:** Save tồn tại, size 56, nhưng **đáy keyboard che**; sửa root/Scaffold **IME inset ownership** hoặc anchoring, kiểm y chuyển từ 720..776 sang 464..520 khi IME mở.
- **P3-B:** Save **đã ở 464..520**; overlay nhận pointer trước. Kiểm Component Tree/Draw Order, overlay bounds/visibility/click handler và event trace; khi idle, bỏ overlay hoặc disable hit interception. Không áp marginBottom.
- **Negative control:** giữ overlay intercept hoặc bỏ IME inset fix trong test branch; UI tap/visibility test **phải FAIL** theo tương ứng.

### 36.4. P4 — Auto Layout

**P4-A:** available width **320-16-16=288pt**, min required400, **deficit=112pt** → unsatisfiable. Tạo symbolic breakpoint **UIViewAlertForUnsatisfiableConstraints**, xem console/stack/constraint IDs, sửa minWidth hoặc cho label wrap/compression theo UX. **P4-B:** constraints có nghiệm hợp lệ nhưng neo bottom sai với keyboard, là **logical error**; dùng keyboardLayoutGuide/safe area theo platform. **Ambiguous** khi thiếu constraints tạo nhiều nghiệm, cần thêm ràng buộc xác định chứ không chỉ giảm priority tùy tiện.

### 36.5. P5 — Compose modifiers

Box **background → padding → size** tô màu ở vùng bên ngoài bao padding; Box **padding → background → size** tô phần phía trong padding. **offset** thay placement/render nhưng không cấp thêm layout space cho sibling; **requiredSize** có thể ép size bên trong ngoài constraints và gây tràn. Sửa P5-B bằng **Scaffold/insets/scroll region** với quyền sở hữu padding rõ; Layout Inspector kiểm bounds trước/sau và UI test phải chứng minh Save tappable.

### 36.6. P6 — Hit test

**UIKit:** UIView background clear nhưng alpha=1/userInteractionEnabled=true và nằm trên Save có thể nhận touch; dùng debugger view stack và **hitTest/point(inside)** ở cùng coordinate space, hoặc gesture trace. Với **SwiftUI** overlay chỉ vẽ viền, dùng **allowsHitTesting(false)** nếu đúng mục đích. Không tăng zIndex bất cứ lúc nào; nó có thể che alert khác. UI test phải **tap thật và xác nhận action/save state**, không chỉ assert button.exists.

### 36.7. P7 — Font, localization và list

1. Android: kiểm parent height, measured text, sp/fontScale, scroll và layout constraints; không cố ấn height=56dp nếu chuỗi cần hai dòng. Test small screen/fontScale1.5/keyboard hiện.
2. iOS: kiểm Auto Layout warning, **intrinsic content size, hugging/compression, numberOfLines, Dynamic Type**, cải thiện wrap/vertical stack/scroll và test de-DE; không bỏ warning vì bản tiếng Việt có vẻ ổn.
3. Lazy list: repository có REPORT-200 không, stable key có đúng không, scroll tới item rồi inspect; item chưa render ngoài viewport **không phải bằng chứng data loss**.

### 36.8. P8 — Evidence và privacy

Thiếu **build ID, OS/device, viewport, keyboard/insets, before snapshot, expected/actual bounds, tap assertion, cross-platform runs, checksum và artifact provenance**; đồng thời **lộ PII**. Phải chặn chia sẻ, xử lý/quarantine artifact và incident theo chính sách; tạo bản test synthetic/redacted, hash sau redaction, hạn chế truy cập. Evidence manifest ở mục 29 là điểm khởi đầu nhưng cần URI và checksum thật. Không có file URI → **EVIDENCE_MISSING**, không ghi VERIFIED. Android PASS không thay iOS UI test.

### 36.9. P9 — RC-03 vs RC-04

| Chỉ số RC-03 | Công thức | Kết quả |
|---|---|---:|
| Planned | S01..S08 | **8** |
| Executed | 3 PASS + 3 FAIL | **6** |
| Execution coverage | 6/8 | **75%** |
| Pass rate among executed | 3/6 | **50%** |
| Pass of all planned | 3/8 | **37,5%** |
| Blocked | S07 | **1** |
| Not run | S08 | **1** |
| Sai khi đếm BLOCKED vào executed | 7/8 | **87,5%** |

**RC-03 NO-GO**: cả S02/S06 keyboard cases FAIL, S03 overlay FAIL, execution/pass rates dưới 95%, S07 blocked và S08 not run. Sửa insets/hit event trước, sửa lab và xếp lịch VoiceOver, tạo **new run IDs trên new builds** và xác minh evidence. **RC-04 giả định 8/8 executed, 8/8 PASS=100%, no P1, đủ evidence** có thể được đề xuất GO theo gate giả định, nhưng còn cần release owner kiểm signing/config/device/risks. **Không sửa RC-03 historical FAIL/BLOCKED/NOT_RUN.**

### 36.10. Rubric bài tập gợi ý

| Trọng số | Tiêu chí |
|---:|---|
| **25%** | Geometry Android/iOS có đơn vị và tránh double inset. |
| **20%** | Phân loại node/measure/layout/draw/hit test và Auto Layout. |
| **15%** | Code fix có lý do, không offset/padding cố định. |
| **15%** | Unit/UI/device tests phù hợp và negative controls. |
| **10%** | Evidence/privacy/provenance before/after. |
| **10%** | Coverage/release gate tính đúng. |
| **5%** | Tài liệu tái hiện có build/OS/locale/font/keyboard. |

Rubric là gợi ý học tập, không phải cấu hình chấm tự động của nền tảng.

## 37. Mẫu báo cáo chẩn đoán một lỗi layout

Một issue hữu ích không chỉ có screenshot “bị lệch”. Với FieldNotes, có thể dùng form sau:

~~~text
Issue ID: LAYOUT-ANDROID-IME-01
Title: Save button fully occluded by IME on Android
Status: OBSERVED (fixture; chưa có run thật)
Platform: Android
App build: AND-2.4.0-24060
OS / target SDK: Android API 35 / target 35
Window: 360 x 800 dp, portrait
Font scale / locale: 1.0 / vi-VN
Account/data: USER-A / REPORT-101 (synthetic)

Reproduce:
  1. Open Editor
  2. Enter title "Kiểm tra van A"
  3. Focus Body so keyboard appears
  4. Try to tap Save

Expected: SaveBar y 464..520 dp; user can tap Save
Observed: SaveBar y 720..776 dp
Keyboard occlusion: y 520..800 dp
Impact: Save is fully obscured

Hypothesis: editor root did not apply IME bottom inset
Verification planned:
  - Inspect parent WindowInsets handling
  - Record Layout Inspector node bounds
  - Fix inset ownership at container
  - Run UI tap regression on new build

Evidence:
  screenshot: NOT_CREATED
  layout snapshot: NOT_CREATED
  touch trace: NOT_CREATED
  checksum: NOT_CREATED
~~~

### 37.1. Expected/actual rõ hơn “UI không đúng”

**Expected y=464..520**, **observed y=720..776** và **keyboard occlusion y=520..800** đủ để hình thành một giả thuyết có thể kiểm. Nếu fix tạo ra SaveBar y=464..520 và UI tap PASS, ghi **actual after** trên build mới, không ghi đè observation cũ.

### 37.2. Mức độ nghiêm trọng dựa ảnh hưởng người dùng

Một nút Save không thể chạm khi keyboard mở có thể làm người dùng **không hoàn thành nhiệm vụ** và tăng nguy cơ mất dữ liệu, thường cần ưu tiên sửa trước phát hành. Một viền lệch 1px trên màn phụ ít tác động hơn. Severity/priority do nhóm quyết định theo user impact và phạm vi thiết bị, không chỉ độ lệch số px.

### 37.3. Tách lỗi môi trường khỏi lỗi sản phẩm

Nếu Layout Inspector làm Activity restart, ghi đó là **tool effect**; nếu Xcode View Debugger không attach được vì signing/debug entitlement, đó là **diagnostic infrastructure blocker**. Đừng tự ghi feature PASS/FAIL từ việc chưa mở được inspector. Có thể dùng screenshot, hierarchy dump hoặc logging tạm thời để tiếp tục, nhưng nêu rõ giới hạn bằng chứng.

## 38. Các lỗi tư duy phổ biến khi debug view hierarchy

| Cách xử lý sai | Hậu quả | Cách đúng |
|---|---|---|
| Thấy nút bị che liền tăng bottom margin 300dp | Chỉ đúng một keyboard | Đọc insets và sửa container owner. |
| Cộng nav bar inset và IME bottom inset chồng nhau | Double avoidance | Hiểu overlap, dùng effective inset policy. |
| So px Android với dp layout | Sai vị trí gấp density | Quy đổi cùng đơn vị. |
| So iOS pt với Android dp trực tiếp | Suy sai geometry | Mỗi platform tính độc lập. |
| So UIView.frame trong superview A với window keyboard rect | Sai coordinate space | Convert về cùng container/window. |
| Lấy toàn màn hình làm kích thước content | Quên safe areas/bars | Đo window content và insets thực. |
| Xem node trong tree là chắc nhìn thấy | Có thể GONE/hidden/zero/clip | Kiểm measure/layout/draw. |
| Xem pixel thấy là chắc chạm được | Overlay có thể nhận event | Kiểm hit testing và gesture. |
| Xem semantics node tồn tại là đủ | Node có thể bị che ngoài viewport | UI interaction + rendered bounds. |
| Dùng alpha=0 tương đương background clear | Sai hit-test semantics | Kiểm alpha/hidden/userInteractionEnabled cụ thể. |
| Coi offset là cấp thêm vùng layout | Sibling vẫn dùng footprint cũ | Sửa parent arrangement/insets. |
| Dùng requiredSize để chống clipping | Content có thể tràn bounds | Sửa constraints/size policy hợp lệ. |
| Đảo modifier order tùy tiện | Background/click area đổi | Hiểu wrapper measurement/draw/gesture. |
| Coi recomposition count lớn là jank | Tối ưu nhầm chỗ | Tracing, frame-time benchmarking. |
| Bỏ Auto Layout warning vì screenshot đẹp | Behavior có thể đổi theo device/font | Sửa unsatisfiable constraints. |
| Thêm mọi constraint required priority 1000 | Tăng xung đột | Dùng failure points/priorities hợp lý. |
| Giữ translatesAutoresizingMaskIntoConstraints=true khi add anchors | Có thể tạo conflict | Tắt cho views bố trí bằng programmatic constraints. |
| Ép label width400 trong container320 | Unsatisfiable | Wrap/truncate/đổi min-size theo UX. |
| Không đặt identifier cho constraints UIKit | Console khó đọc | Gắn identifier có nghĩa. |
| Chỉ tin editor preview | Runtime font/size khác | Chụp View Debugger khi chạy thật. |
| Đặt GeometryReader trên mọi View | Layout bị mở rộng ngoài ý định | Dùng có scope/thu thập geometry tạm. |
| Dùng ignoresSafeArea cho toàn form | CTA dưới system bars | Tách background và interactive content. |
| Thêm imePadding ở mọi ancestor | Insets bị đếm nhiều lần | Xác định edge owner, consume hợp lý. |
| Quên iPad floating keyboard | Toolbar di chuyển sai | KeyboardLayoutGuide tracking policy. |
| Quên scroll content khi dịch SaveBar lên | Trường cuối vẫn bị che | Neo scroll bottom theo action bar. |
| Dùng layoutIfNeeded khắp mọi hàm | Che timing bug, tốn layout | Gọi có chủ ý và đo layout pass. |
| So screenshot khi debugger dừng giữa animation | False diagnosis | Chụp trạng thái ổn định, thử không breakpoint. |
| Nút biến mất do conditional rendering nhưng sửa padding | Không xử lý state bug | Kiểm có node trước. |
| View 0dp ConstraintLayout bị coi là width0 bug | Sửa sai MATCH_CONSTRAINT | Kiểm measured runtime width. |
| Item200 không trong lazy list tree nên báo mất data | Nhầm virtualization | Scroll/query repo và stable IDs. |
| Bỏ qua layoutDirection RTL | Start/end sai | Test RTL và leading/trailing. |
| Chỉ test fontScale1.0 | Không bắt clipping khi text lớn | Test Dynamic Type/accessibility font sizes. |
| Coi screenshot đẹp là VoiceOver usable | Focus/label có thể sai | Accessibility tree + manual test. |
| Dùng UI test tag làm nội dung label | TalkBack đọc tên kỹ thuật | Tách test ID khỏi label thân thiện. |
| Chỉ kiểm helper số học, không chạy UI | Code có thể không dùng helper | Integration + user-interaction test. |
| Chỉ test Android rồi báo iOS pass | Khác SDK/layout engine | Run platform riêng. |
| Không phân biệt fake vs OS keyboard | Evidence quá rộng | Ghi test level và OS state. |
| Xuất hierarchy chứa PII lên ticket công khai | Rò dữ liệu người dùng | Synthetic fixture, redact, access control. |
| Hash raw screenshot nhưng upload bản redacted | Sai integrity | Hash bytes artifact cuối. |
| Có tên evidence file nhưng chưa upload | Không truy nguyên | Verify path/retrieval/checksum. |
| Xóa FAIL cũ khi fix PASS | Mất lịch sử | New run/new build, giữ regression trail. |
| Quarantine UI test quan trọng vô hạn | Release gate không còn bảo vệ | Owner/expiry/mitigation. |
| Phân loại BLOCKED là product FAIL | Root cause sai | Ghi infrastructure blocker riêng. |
| Đếm số snapshot thành test coverage | Thổi phồng chất lượng | Đếm test runs có oracle phù hợp. |

### 38.1. Thay đổi nhỏ có thể cần test nhiều trạng thái

Sửa bottom inset ở một editor có thể tác động **keyboard ẩn, keyboard hiện, orientation, gesture navigation, floating keyboard, text scale, modal sheets và nested scroll**. Test regression nên tập trung những state có liên quan, không chỉ một screenshot đã được sửa.

### 38.2. Không nhầm diagnosis với remediation

**Diagnosis:** xác định layout parent bỏ qua IME inset. **Remediation:** sửa insets owner, điều chỉnh scroll/toolbar arrangement, đảm bảo hit testing và accessibility. **Verification:** screenshot/hierarchy/UI action trên new build và nhiều thiết bị. Một thay đổi code có vẻ hợp lý chưa phải verification.

## 39. Checklist trước khi đóng lỗi layout

### 39.1. Reproduction và phạm vi

- [ ] Có **bước tái hiện rõ**, fixture/tài khoản test tổng hợp.
- [ ] Ghi app build, target SDK/deployment target, OS, device/simulator, orientation.
- [ ] Có viewport/window size, density/scale, font scale/Dynamic Type và locale.
- [ ] Ghi keyboard hidden/visible, navigation mode, system bar/safe area insets.
- [ ] Có screenshot/video lỗi ở **đúng thời điểm** và điều kiện không lỗi đối chứng.
- [ ] Xác định lỗi có phải do state/navigation/data thay vì geometry hay không.

### 39.2. Tree, layout và input

- [ ] Node cần kiểm **có trong hierarchy** hay đã conditional removed.
- [ ] Đọc measured size, bounds và parent/container hierarchy.
- [ ] Tất cả geometry đem so đã được đổi về **cùng đơn vị và coordinate space**.
- [ ] Kiểm visibility/hidden/alpha/clip/scroll và stacking order.
- [ ] Kiểm hit test/gesture interception khi node nhìn thấy nhưng tap fail.
- [ ] Android View: kiểm layoutParams/MeasureSpec/ConstraintLayout anchors phù hợp.
- [ ] Android Compose: kiểm modifier order, parent constraints, semantics và zIndex.
- [ ] Android WindowInsets: có **owner rõ** và không double-inset.
- [ ] UIKit: phân loại unsatisfiable/ambiguous/logical, xử lý warnings và constraint IDs.
- [ ] SwiftUI: kiểm parent proposal, safeAreaInset, GeometryReader, offset và keyboard behavior.
- [ ] iPad floating keyboard và multiwindow được xem xét nếu hỗ trợ.

### 39.3. Fix và kiểm thử

- [ ] Fix giải thích **root cause**, không phụ thuộc số đo một screenshot.
- [ ] Test keyboard hidden và visible, font bình thường và lớn.
- [ ] Test hướng dọc/ngang và thiết bị nhỏ/lớn theo risk.
- [ ] Có assertion **Save nhìn thấy/tappable** và action thực thi.
- [ ] Có test phủ **overlay không chặn khi idle**.
- [ ] Lưu local/remote thật được kiểm ở repository/DB layer nếu requirement cần.
- [ ] Semantics/accessibility label/focus được kiểm riêng với pixel.
- [ ] Performance được đo bằng trace nếu có jank symptom, không chỉ counter.
- [ ] Negative control làm test FAIL khi vô hiệu hóa fix trong môi trường test.

### 39.4. Evidence và release

- [ ] Snapshot trước/sau đúng build, scene và trạng thái.
- [ ] Actual frame/insets/hit behavior được ghi cạnh expected.
- [ ] Log/snapshot dùng synthetic data, không lộ tokens/PII.
- [ ] Artifact đã redact, có URI thật, checksum đúng và quyền truy cập.
- [ ] Run PASS mới **không xóa historical FAIL** của build cũ.
- [ ] Android/iOS platform scopes được xác minh riêng.
- [ ] Test chưa chạy/BLOCKED không được tính PASS hoặc executed.
- [ ] Release gate/waiver và người phê duyệt được ghi trước khi công bố GO.

## 40. Tài liệu chính thức và tham khảo theo từng vấn đề

Những nguồn sau giúp người học xác minh **khả năng của công cụ, API layout/insets và quy trình debug**. Khi triển khai thật, kiểm lại **phiên bản Android Studio/Xcode, Compose/AndroidX, target SDK, SwiftUI/iOS deployment target** vì tên menu và API behavior có thể thay đổi.

### 40.1. Android Studio, View và Compose

- [Android Developers — Layout Inspector](https://developer.android.com/studio/debug/layout-inspector): live view/component tree, attributes, Deep Inspect, snapshot export/import và overlay mockup.
- [Android Developers — Layout Inspector for Views](https://developer.android.com/studio/views/layout-inspector-views): View hierarchy, debug attributes, hành vi restart foreground Activity khi bật inspection.
- [Android Developers — Debug your Compose UI](https://developer.android.com/develop/ui/compose/tooling/debug): Compose tree, semantics và recomposition/skip counts.
- [Android Developers — Constraints and modifier order](https://developer.android.com/develop/ui/compose/layouts/constraints-modifiers): đo/đặt node, Modifier wrappers, size/requiredSize và order.
- [Android Developers — Compose performance tooling](https://developer.android.com/develop/ui/compose/performance/tooling): Layout Inspector counters, composition tracing và Macrobenchmark.
- [Android Developers — Build a responsive UI with ConstraintLayout](https://developer.android.com/develop/ui/views/layout/constraint-layout): anchors, horizontal/vertical constraints, match constraints, guideline, bias và wrap.
- [Android Developers — Edge-to-edge in Views](https://developer.android.com/develop/ui/views/layout/edge-to-edge): xử lý system bars/insets; **Android 15 target SDK35** trở lên có edge-to-edge enforcement theo trường hợp tài liệu nêu.
- [Android Developers — Set up edge-to-edge in Compose](https://developer.android.com/develop/ui/compose/system/setup-e2e): thiết lập và điều chỉnh Compose theo system bars/IME.
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing): semantics/testTag, queries và UI assertions cho regression.

### 40.2. UIKit, Auto Layout và Xcode

- [Apple — Diagnosing issues in the appearance of a running app](https://developer.apple.com/documentation/xcode/diagnosing-issues-in-the-appearance-of-your-running-app/): Xcode Debug View Hierarchy, 3D view stack, UIKit constraints và SwiftUI resolved geometry.
- [Apple — Setting breakpoints to pause your running app](https://developer.apple.com/documentation/xcode/setting-breakpoints-to-pause-your-running-app): symbolic breakpoint **UIViewAlertForUnsatisfiableConstraints** và điều tra stack.
- [Apple Auto Layout Guide — Types of Errors](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/TypesofErrors.html): unsatisfiable/ambiguous/logical errors.
- [Apple Auto Layout Guide — Unsatisfiable Layouts](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/ConflictingLayouts.html): hệ thống break constraints và cách sửa required/priority conflicts.
- [Apple Auto Layout Guide — Debugging Tricks and Tips](https://developer.apple.com/library/archive/documentation/UserExperience/Conceptual/AutolayoutPG/DebuggingTricksandTips.html): đọc console warnings, constraints identifiers và debugging aids.
- [Apple — Adjusting your layout with keyboard layout guide](https://developer.apple.com/documentation/uikit/adjusting-your-layout-with-keyboard-layout-guide): keyboardLayoutGuide, floating/undocked keyboard và tracking constraints.
- [Apple — UIView.keyboardLayoutGuide](https://developer.apple.com/documentation/uikit/uiview/keyboardlayoutguide): layout guide cho vị trí keyboard trong UIKit.

### 40.3. SwiftUI, accessibility và kiểm thử

- [Apple SwiftUI — Layout adjustments](https://developer.apple.com/documentation/swiftui/layout-adjustments): padding, frames, alignment, layout containers và safe areas.
- [Apple SwiftUI — Inspecting view layout](https://developer.apple.com/documentation/swiftui/inspecting-view-layout): Xcode previews và temporary borders.
- [Apple SwiftUI — GeometryReader](https://developer.apple.com/documentation/swiftui/geometryreader): size/coordinate space của layout container.
- [Apple SwiftUI — GeometryProxy.safeAreaInsets](https://developer.apple.com/documentation/swiftui/geometryproxy/safeareainsets): insets trong container context.
- [Apple — XCTest](https://developer.apple.com/documentation/xctest): assertions và test results.
- [Apple — Accessibility](https://developer.apple.com/documentation/accessibility): hỗ trợ VoiceOver, labels, controls và test accessibility.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): bảo vệ dữ liệu nhạy cảm khi thu diagnostics/evidence trong ứng dụng mobile.

### 40.4. Giới hạn của bài và hướng dùng tài liệu

Bài biên soạn ngày **15/12/2026**. Mã Kotlin/Swift/XML là **mẫu hướng dẫn chẩn đoán**, không phải project hoàn chỉnh đã qua Gradle/Xcode compile. Các số đo dp/pt/insets là **fixture giả lập**; không áp trực tiếp vào sản phẩm bằng constant. Để coi fix thành công, phải đo **runtime thực** trên build/OS/scope mục tiêu, chạy UI tests/thiết bị, và lưu evidence kiểm được. **STEP 4 chỉ ghi Markdown**, không thay Content QA STEP 6 hay test tích hợp.

## 41. Mười lăm câu hỏi tự kiểm

| Câu hỏi | Câu trả lời cần đạt |
|---|---|
| **1.** Node có trong hierarchy có chắc nhìn thấy không? | Không: kiểm size, visibility, clip và occlusion. |
| **2.** Node nhìn thấy có chắc nhận tap không? | Không: kiểm overlay, hit test, disabled/gesture. |
| **3.** Cây Compose có tương ứng 1:1 Android View objects không? | Không, Compose có layout/semantics nodes. |
| **4.** Android khi IME280/nav24 dùng effective bottom nào? | **280dp**, không phải 304dp. |
| **5.** Android scrollable khi IME hiện theo fixture? | **384dp**. |
| **6.** Android 840px tại density3 tương đương bao nhiêu? | **280dp**. |
| **7.** iOS keyboard hidden và visible scrollable? | **657pt**, **355pt**. |
| **8.** iOS SaveBar y=760..810, IME top508 có nhìn thấy không? | Bị keyboard che hoàn toàn trong mô hình. |
| **9.** Min UILabel400, available288 tạo thiếu bao nhiêu? | **112pt**. |
| **10.** UIKit không log constraint conflict có nghĩa UI đúng không? | Không; có logical layout errors. |
| **11.** Offset Compose/SwiftUI có thay footprint parent không? | Không theo hành vi offset thông thường. |
| **12.** Xcode symbolic breakpoint bắt unsatisfiable gọi gì? | **UIViewAlertForUnsatisfiableConstraints**. |
| **13.** Item ngoài viewport không có trong LazyColumn tree có lỗi không? | Không tự kết luận; cần scroll và kiểm data. |
| **14.** Recomposition counter cao có bằng chứng jank không? | Chưa; cần performance tracing/benchmark. |
| **15.** Android PASS có tự chứng minh iOS PASS không? | Không, platform tests độc lập. |

### 41.1. Tự xây một cây chẩn đoán từ dự án thật

Chọn một màn hình Android/iOS có vấn đề như **bottom CTA bị che**, **text truncation**, **dialog chặn thao tác** hoặc **list không cuộn**. Tạo issue theo mẫu mục 37, lưu **bằng chứng một thời điểm lỗi**, phân loại **tree/measure/layout/draw/hit**, đề xuất **một thay đổi tối thiểu** và **một test fail nếu lỗi quay lại**. Nếu chưa có toolchain native, nộp mô hình/hypothesis và ghi rõ **NOT_VERIFIED** thay vì tự khẳng định fix đã được chạy.

### 41.2. Khi hai giả thuyết đều có vẻ đúng

Có thể màn vừa **double inset** vừa có **overlay intercept**. Sửa một vấn đề, giữ các điều kiện khác không đổi, đo lại, rồi xử lý vấn đề còn lại; **đừng gộp nhiều thay đổi layout vào một patch không có before/after measurements**. Nếu điều kiện thực tế gây đồng thời hai lỗi, tạo các test riêng để ngăn từng lỗi tái phát.

## 42. Kết luận

**Kiểm tra view hierarchy là đặt câu hỏi có thứ tự, không phải tìm một con số margin để chỉnh.** Trước hết xác định state, rồi tìm node, đo kích thước và vị trí trong cùng coordinate space, kiểm clipping/z-order/hit testing và chẩn đoán nguyên nhân. Android Studio Layout Inspector cùng View/Compose tooling và Xcode Debug View Hierarchy cùng UIKit/SwiftUI debugging giúp quan sát các tầng khác nhau của UI; **không công cụ nào một mình chứng minh toàn bộ trải nghiệm hay kết quả nghiệp vụ**.

Trong fixture, Android có **640dp** vùng cuộn khi keyboard ẩn, **384dp** khi IME hiện; iOS tương ứng **657pt** và **355pt**. Nút Lưu còn ở **y=720..776dp** trên Android hoặc **y=760..810pt** trên iOS khi keyboard mở là **lỗi placement/insets**; nút đã ở vị trí hợp lệ nhưng không tap được lại chỉ tới **overlay/hit-test**. UIKit minWidth400pt trong container chỉ cho 288pt là **unsatisfiable constraint với deficit112pt**. Các phép tính này có giá trị vì được gắn với **các giả định và hệ đơn vị cụ thể**, không vì chúng là “kích thước chuẩn” của điện thoại.

Sau sửa lỗi, kiểm **keyboard hiện/ẩn, font lớn, locale, orientation, iPad/window resize, accessibility, scroll, overlay và thao tác Save thực** trên build mới; lưu before/after hierarchy, expected/actual, test run, privacy và history rõ ràng. Mục tiêu là có thể trả lời: **vì sao UI sai, thay đổi nào đã sửa đúng gốc, bằng chứng nào chứng minh user đã thao tác được, và test nào sẽ bắt lỗi nếu nó quay lại**.
