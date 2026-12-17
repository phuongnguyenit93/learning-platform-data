# Đánh giá tính nhất quán giữa giao diện thích ứng và trải nghiệm native

Một ứng dụng kiểm kê được triển khai trên Android và iOS. Ở điện thoại hẹp, người dùng mở danh sách rồi xem từng phiếu; trên tablet, danh sách và chi tiết xuất hiện song song. Nhóm phát triển có thể gọi cả hai phiên bản là “responsive” vì không có thành phần nào bị tràn. Tuy nhiên, người dùng iOS không thể dùng thao tác quay lại quen thuộc; người dùng Android nhấn Back làm mất bản nháp; font lớn đẩy nút Lưu ra ngoài vùng chạm; TalkBack và VoiceOver đọc hai panel theo thứ tự sai. **Bố cục đã co giãn nhưng trải nghiệm chưa nhất quán và chưa phù hợp nền tảng.**

Bài học phân biệt **tính nhất quán của trải nghiệm** với **tính đồng nhất hình ảnh**. Một ứng dụng Android và iOS không cần có thanh điều hướng, hộp thoại hay animation giống hệt nhau. Chúng cần giúp người dùng thực hiện **cùng mục tiêu với ý nghĩa, trạng thái, kết quả, bảo mật và khả năng tiếp cận nhất quán**, đồng thời tôn trọng quy ước giao diện của từng hệ điều hành.

Nội dung thuộc chương **Thích ứng và tiếp cận** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, vận dụng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc khi nào nên chọn giải pháp đa nền tảng. Trọng tâm là **đánh giá có bằng chứng** mức độ nhất quán giữa adaptive UI và trải nghiệm native, không chỉ học cách tạo các layout.

> **Lưu ý phiên bản:** SwiftUI/UIKit, Jetpack Compose/Android Views và hướng dẫn giao diện Android/iOS thay đổi qua thời gian. Các đoạn code là ví dụ nguyên lý, cần kiểm tra SDK/deployment target, dependencies và hướng dẫn nền tảng hiện hành trước khi dùng trong sản phẩm. Các ngưỡng, trọng số hoặc tiêu chí được đặt ra cho bài thực hành là **giả định đánh giá**, không phải quy chuẩn bắt buộc áp dụng cho mọi ứng dụng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **adaptive UI**, **native experience**, **cross-platform consistency** và **accessibility**.
2. Xác định điểm **phải giữ giống về ý nghĩa** và điểm **được phép khác để phù hợp Android/iOS**.
3. Xây audit theo **hành trình người dùng, biến thể cửa sổ, trạng thái OS và bằng chứng thực nghiệm**.
4. Kiểm tra điều hướng, Back/dismiss, safe area, window insets, bàn phím, gesture và quyền hệ thống.
5. Kiểm tra Dynamic Type/font scaling, VoiceOver/TalkBack, focus order, màu sắc, trạng thái và điều khiển thay thế.
6. Đánh giá iPhone/iPad, Android phone/tablet/foldable, multi-window và cửa sổ thu nhỏ bằng không gian thực có thể sử dụng.
7. Thiết kế rubric, mức độ lỗi, điều kiện chặn phát hành và ma trận kiểm thử có tiêu chí chấp nhận.
8. Đánh giá native so với Flutter/React Native theo trải nghiệm thực tế thay vì chỉ theo độ giống pixel.
9. Thực hiện đánh giá một ứng dụng phiếu hiện trường và đưa ra phương án khắc phục có ưu tiên.

## 2. Adaptive, consistent và native: ba trục khác nhau

### 2.1. Adaptive UI là điều chỉnh theo điều kiện sử dụng

Giao diện thích ứng thay đổi cách **phân bổ không gian, mật độ thông tin, hướng điều hướng và thao tác** theo:

- Chiều rộng/chiều cao của **cửa sổ đang hiển thị nội dung**, không chỉ kích thước màn hình vật lý.
- Portrait/landscape, split view, tablet, foldable, bản lề và posture của thiết bị.
- Cỡ chữ hệ thống, tăng tương phản, ngôn ngữ, hướng viết RTL và chuỗi có độ dài khác nhau.
- Keyboard/IME, status bar, navigation bar, home indicator, safe area và gesture insets.
- Phương thức nhập: chạm, bàn phím vật lý, chuột/trackpad, screen reader, điều khiển bằng giọng nói hoặc công tắc.

**Responsive** thường nhấn mạnh layout co giãn; **adaptive** còn bao gồm quyết định đổi cấu trúc có chủ đích, chẳng hạn một cột thành danh sách–chi tiết hoặc thanh điều hướng dưới thành sidebar.

### 2.2. Experience consistency là giữ cùng một hợp đồng

| Cần nhất quán | Ví dụ với phiếu kiểm kê |
|---|---|
| Ý nghĩa hành động | Lưu trên thiết bị là ghi bền vững, không phải chỉ đổi màu nút |
| Trạng thái nghiệp vụ | Chờ đồng bộ / Đã đồng bộ phản ánh nguồn dữ liệu giống nhau |
| Tính liên tục | Đổi kích thước hoặc posture không xóa nội dung đang nhập |
| Điều hướng | Quay lại một bước phải trả người dùng về ngữ cảnh hợp lý |
| Bảo mật | Không layout hay deep link nào vượt qua kiểm tra quyền |
| Khả năng tiếp cận | Tác vụ thiết yếu hoàn thành được bằng trợ năng |
| Khôi phục | Phiếu đã báo lưu còn sau khi app process bị thu hồi |
| Feedback | Lỗi offline, hết dung lượng, từ chối quyền có thông điệp nhất quán |

### 2.3. Native experience là phù hợp với kỳ vọng của OS

Trải nghiệm native là tổng hợp của **hành vi điều hướng, hệ thống gesture, mẫu nhập liệu, permission flow, system share, modal, typography và accessibility**. Ví dụ Android có cơ chế Back hệ thống, còn iOS có navigation stack/gesture quay lại theo ngữ cảnh. Hai nền tảng có thể biểu diễn mục tiêu tương đương bằng thành phần khác nhau.

**Cố gắng ép hai nền tảng giống hệt hình ảnh có thể làm trải nghiệm kém native.** Ngược lại, lấy lý do “native” để chấp nhận dữ liệu bị mất trên một OS là sai: đó là lỗi chức năng, không phải khác biệt phong cách.

### 2.4. Khung đánh giá bốn trục

~~~mermaid
flowchart TD
    A["Hành trình: tìm, mở, sửa và lưu phiếu"] --> B["Adaptive: không gian và bố cục"]
    A --> C["Consistency: ý nghĩa và trạng thái"]
    A --> D["Native: tương tác và quy ước OS"]
    B --> E["Accessibility xuyên mọi biến thể"]
    C --> E
    D --> E
    E --> F["Bằng chứng test, mức độ lỗi và quyết định release"]
~~~

Một màn hình có thể đạt điểm thẩm mỹ cao nhưng vẫn không đủ điều kiện phát hành nếu nút Lưu không thể tiếp cận bằng screen reader hoặc vùng chạm bị che bởi bàn phím.

## 3. Điều gì phải giống và điều gì nên khác giữa Android/iOS?

| Tác vụ | Hợp đồng chung | Hướng native Android | Hướng native iOS |
|---|---|---|---|
| List → Detail | Mở đúng ID, Back quay về ngữ cảnh hợp lý | NavController, system Back, top app bar | NavigationStack/UINavigationController |
| Chuyển mục chính | Mục được chọn và state rõ | Navigation bar/rail/drawer theo không gian | Tab bar/sidebar/split navigation theo ngữ cảnh |
| Chỉnh form | Input, validation, dirty state và Save có cùng nghĩa | Text fields, IME actions, Back phù hợp | Text fields, keyboard toolbar, sheet/dismiss phù hợp |
| Thông báo kết quả | Feedback kịp, có Retry nếu cần | Snackbar/banner/inline theo hệ thống thiết kế | Alert/banner/inline feedback theo ngữ cảnh |
| Chia sẻ tệp | Sử dụng luồng chia sẻ tin cậy của OS | Sharesheet/intent | Share sheet / UIActivityViewController |
| Quyền ảnh/camera | Xin khi cần và có fallback | Android permissions/picker phù hợp | PhotosPicker/permission APIs thích hợp |
| Thiết bị lớn | Dùng được vùng rộng và đa cửa sổ | Window size classes/large-screen layout | iPad sidebar/split/window patterns |
| Trợ năng | Hoàn thành tác vụ bằng công cụ trợ năng | TalkBack/Accessibility services | VoiceOver/Voice Control/Switch Control |

Đây là **hướng thiết kế thường phù hợp**, không phải ràng buộc phải dùng duy nhất một widget trong mọi bản OS. Quyết định phải qua test ngữ nghĩa, thói quen người dùng và khả năng thực thi SDK của sản phẩm.

### 3.1. Khác biệt có chủ đích không phải inconsistency

Một ứng dụng có thể dùng navigation rail trên Android tablet và sidebar trên iPad; màu thương hiệu, thuật ngữ, kết quả nghiệp vụ vẫn giống nhau. Đây có thể là **tính nhất quán tốt với hiện thực khác nhau**.

### 3.2. Khác biệt do lỗi không được biện minh bằng native

Android hiển thị “Đã lưu” sau commit database nhưng iOS hiển thị “Đã lưu” ngay khi Button được nhấn; iPad giữ được bản nháp khi đổi layout, iPhone lại mất. Đó là các **lỗi product semantics**, cần sửa trước release.

## 4. Đánh giá theo user journey, không chỉ screenshot

Bắt đầu bằng câu hỏi: **người dùng nào, trong điều kiện nào, làm gì và kỳ vọng kết quả nào?**

~~~text
Persona: kỹ thuật viên hiện trường
Bối cảnh: có thể offline, đôi khi chỉ dùng một tay
Journey:
  Tìm phiếu A -> Mở A -> Sửa ghi chú -> Thêm ảnh ->
  Lưu trên thiết bị -> Chuyển sang bản đồ -> Quay lại ->
  Xem trạng thái đồng bộ

Outcome:
  ID phiếu không đổi
  thay đổi đã báo lưu còn trong persistent store
  UI phân biệt lưu cục bộ và server xác nhận
  Back/dismiss không làm mất nháp bất ngờ
  thao tác được trên phone/tablet và qua screen reader
~~~

Screenshot danh sách lúc online có thể đẹp mà vẫn bỏ qua các lỗi: keyboard che Save, modal đóng khi dirty, push mở sai tài khoản, focus không chuyển sau thay panel hoặc spinner đồng bộ không có nhãn trợ năng.

### 4.1. Hồ sơ đánh giá có thể tái hiện

| Field | Giá trị cần ghi |
|---|---|
| Journey ID | INSPECTION-SAVE-01 |
| Phiên bản app | Build/commit hoặc release identifier |
| Nền tảng | OS version, device/emulator, SDK target |
| Viewport | Kích thước vùng app đang dùng, tư thế/cửa sổ |
| Cấu hình | Locale, theme, text size, keyboard, quyền, mạng |
| Entry point | Tab, deep link, notification, restored scene |
| Expected | State, dữ liệu, navigation, kết quả người dùng |
| Observed | Điều thực tế xảy ra |
| Evidence | Video/ảnh, trace route và state đã ẩn thông tin nhạy cảm |
| Severity | Blocker/Critical/Major/Minor theo quy tắc dự án |
| Owner/retetst | Người sửa, hướng sửa, ca regression |

### 4.2. Hai lớp review

**Lớp product semantics:** xem dữ liệu, quyền, Save, lỗi, task completion có nhất quán không.

**Lớp platform idioms:** xem Back, modal, keyboard, system share, notification, trợ năng có tự nhiên với OS không.

Một ứng dụng có thể đạt lớp đầu nhưng sai lớp sau. Nếu lớp đầu sai và làm mất dữ liệu hoặc lộ thông tin, lỗi nghiêm trọng hơn hẳn sự khác biệt về hiệu ứng chuyển trang.

## 5. Ma trận thiết bị, viewport và cấu hình

### 5.1. Nhóm biến thể cần có

1. Android phone hẹp, portrait, font mặc định.
2. Android phone font lớn, landscape hoặc multi-window.
3. Android tablet với cửa sổ rộng và cửa sổ thu nhỏ.
4. Android foldable ở tư thế gập/mở hoặc có vùng hinge ảnh hưởng layout.
5. iPhone hẹp với Dynamic Type lớn và bàn phím mở.
6. iPhone lớn và landscape nếu sản phẩm hỗ trợ.
7. iPad rộng, Split View/Stage Manager hoặc window resize khi hệ thống hỗ trợ.
8. Điều khiển bằng bàn phím, chuột/trackpad và công nghệ trợ năng khi phù hợp.

Không cần mua thiết bị cho mọi tổ hợp; có thể nhóm theo viewport/OS/input mode rồi chọn **thiết bị đại diện**, dùng simulator/emulator bổ sung. Tuy nhiên các vấn đề về gesture, performance, bàn phím, foldable và screen reader phải có kiểm thử thật theo mức rủi ro.

### 5.2. Một cột sang hai cột phải giữ phiên

~~~text
Điện thoại / cửa sổ hẹp:
  [Danh sách phiếu] -> [Chi tiết phiếu A]

Tablet / cửa sổ rộng:
  [Danh sách] | [Chi tiết A]
~~~

Khi đổi một cột sang hai cột rồi trở lại:

- Phiếu A vẫn được chọn và vẫn là A.
- Nội dung biểu mẫu chưa lưu không tự mất vì View được tạo lại.
- Không có hai instance độc lập cùng ghi chồng nháp A mà không có chính sách.
- Không tự upload hoặc Save lần nữa chỉ vì màn hình xuất hiện.
- Back/dismiss đưa người dùng về đúng ngữ cảnh.
- Trạng thái đồng bộ và quyền truy cập phản ánh nguồn dữ liệu thật.

Cách làm là **giữ item identity và state ownership độc lập với layout**, không cố giữ mọi View instance sống mãi.

### 5.3. Foldable: chiều rộng tổng chưa chắc là vùng dùng được

Trên một số foldable, bản lề hoặc vùng gập chia nội dung thành những phần có đặc điểm khác nhau. Chỉ dựa vào width tổng để chia hai cột có thể khiến nút Save nằm ngay vùng khó thao tác. Cần lấy thông tin window layout/feature từ API phù hợp, kiểm bố trí quanh hinge và xác minh **route + draft state** khi posture đổi.

### 5.4. Size class là tín hiệu, không phải tên thiết bị

Android thường dùng các nhóm window size để chọn pattern; SwiftUI/UIKit có size class và thông tin kích thước, nhưng các hệ phân loại không giống nhau hoàn toàn. **Đừng hardcode “tablet = hai cột”**: tablet đang chạy cửa sổ hẹp có thể cần một cột. Breakpoint phải được thử với nội dung thật, locale và font lớn.

## 6. Information architecture và tính nhất quán khi đổi bố cục

**Cấu trúc thông tin** quyết định người dùng tìm chức năng ở đâu và hiểu quan hệ giữa các vùng nội dung ra sao.

Các câu hỏi audit:

1. Người dùng tìm được **Tạo phiếu**, **Lưu**, **Retry sync**, **Cài đặt** ở mọi biến thể không?
2. Khi bottom navigation thành rail/sidebar, thứ tự và ý nghĩa mục có thay đổi vô lý không?
3. Có hành động thiết yếu bị giấu trong overflow menu mà người dùng mới không phát hiện không?
4. Khi chọn A ở panel trái, panel phải có tiêu đề rõ là A, thay vì vô tình hiện B?
5. Có hai nút “Lưu” cùng tên nhưng một nút lưu cục bộ, một nút upload lên server không?
6. Khi chuyển layout, focus order và keyboard tab order có theo cấu trúc đọc không?

### 6.1. Một lỗi thường gặp trên tablet

Panel trái vẫn highlight **Phiếu A** nhưng panel phải đã chuyển sang **Tạo phiếu mới**, tiêu đề không đổi và screen reader không thông báo có nội dung mới. Người dùng tưởng đang sửa A dù thực tế tạo B. Khắc phục gồm selection state đúng, header/mode rõ, focus/announcement tương ứng và back behavior hợp ngữ cảnh.

### 6.2. Presentation khác nhau nhưng hành vi nhất quán

Full-screen editor trên phone và side panel editor trên tablet được phép có hiệu ứng khác. Tuy nhiên người dùng vẫn phải biết **đang sửa mục nào**, **đã lưu hay chưa** và **làm sao thoát mà không mất dữ liệu**.

## 7. Navigation, Back và dismiss theo quy ước nền tảng

### 7.1. Back không phải luôn là đóng màn hình

| Bối cảnh | Invariant | Android cần kiểm | iOS cần kiểm |
|---|---|---|---|
| List → Details(A) | Back về nơi hợp lý, không có entry trùng | System Back, toolbar Up, gesture | Navigation back/gesture khi hỗ trợ |
| Form có dirty state | Không mất nháp ngoài ý muốn | Back handler phù hợp lifecycle | Navigation pop hoặc dismiss policy |
| Sheet/modal | Đóng đúng presentation | Back, scrim, drag/dismiss khi có | Sheet swipe/dismiss và chặn dismiss khi cần |
| Keyboard đang mở | Đóng bàn phím/tiếp tục input dự đoán được | IME Back + app navigation | Keyboard dismiss/toolbar/scroll |
| Chuyển tab | Chọn lại tab và Back có logic | Multi back stack/Navigation | Tab và navigation stack theo tab |
| Deep link | Đúng destination và account | Intent/task/back stack | Scene/path navigation |

Nếu vẽ lại header và nút mũi tên để hai OS giống pixel, bạn có thể làm mất gesture navigation, system Back hoặc tính năng trợ năng. Hãy kiểm cả **đường thao tác hệ thống**, không chỉ nút trên màn hình.

### 7.2. Android: top app bar và system Back

~~~kotlin
@Composable
fun InspectionDetailScreen(
    title: String,
    onNavigateUp: () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(title) },
                navigationIcon = {
                    IconButton(onClick = onNavigateUp) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "Quay lại",
                        )
                    }
                },
            )
        },
    ) { innerPadding ->
        Text(
            "Chi tiết phiếu",
            modifier = Modifier.padding(innerPadding),
        )
    }
}
~~~

Mã yêu cầu imports Material 3/Icons và text resources tương ứng. **onNavigateUp** phải được nối đến navigation owner; **system Back** cũng phải hoạt động nhất quán theo NavHost/back stack. Không lắp BackHandler vô điều kiện chỉ để tránh một thao tác hệ thống ngoài ý muốn rồi phá gesture của OS.

### 7.3. iOS: tận dụng NavigationStack

~~~swift
import SwiftUI

struct InspectionDetailView: View {
    let inspectionID: String

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("Chi tiết phiếu").font(.title2)
                Text("Mã: \(inspectionID)")
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding()
        }
        .navigationTitle("Chi tiết")
        .navigationBarTitleDisplayMode(.inline)
    }
}
~~~

Khi được đặt trong **NavigationStack** phù hợp, View tận dụng nhiều hành vi native sẵn có. Đừng ẩn navigation bar chỉ để thay bằng thanh tự vẽ theo Android nếu chưa chứng minh rằng back gesture, focus và large title/VoiceOver vẫn dùng được.

### 7.4. Split navigation có ngữ nghĩa Back riêng

Trên tablet, chọn item có thể cập nhật panel detail mà không push một màn hình mới. Khi thu nhỏ thành một cột, ứng dụng cần quyết định route/top màn hình nào xuất hiện và Back đi tới đâu. Test cả trình tự **wide → select A → compact → Back → wide**, không chỉ hai ảnh tĩnh wide/compact.

## 8. Safe area, window insets và keyboard/IME

Màn hình không phải vùng tự do đặt control: system bars, camera cutout, home indicator, gesture insets và keyboard ảnh hưởng vùng nội dung.

### 8.1. Các lỗi cần săn tìm

- Nút Save nằm dưới navigation bar hoặc home indicator.
- Bottom bar che text field cuối khi keyboard xuất hiện.
- Header bị đặt dưới status bar/camera cutout.
- ScrollView không thể đưa ô input đang focus vào vùng nhìn thấy.
- Android edge-to-edge bỏ qua insets hoặc áp padding trùng hai lần.
- Overlay dùng chiều rộng toàn màn hình thay vì window/scene hiện tại.
- Dialog không có đường dismiss bằng công nghệ trợ năng.

### 8.2. Android: Scaffold inner padding

~~~kotlin
@Composable
fun InspectionListScreen() {
    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = { Text("Phiếu") },
            )
        },
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            items(10) { index ->
                Text(
                    text = "Phiếu số " + (index + 1),
                    modifier = Modifier.padding(16.dp),
                )
            }
        }
    }
}
~~~

Đây là ví dụ nhận **innerPadding** từ Scaffold; trong ứng dụng thật, cân nhắc cách Scaffold, lazy list và hệ điều hành xử lý content/window insets theo phiên bản Material/Compose đang dùng. Nếu thêm một lần padding hệ thống mà không hiểu nguyên nhân, có thể tạo khoảng trắng gấp đôi; nếu bỏ qua, nội dung có thể bị che.

### 8.3. SwiftUI: safeAreaInset cho thanh lưu

~~~swift
import SwiftUI

struct SaveDraftScreen: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Chỉnh sửa phiếu").font(.title2)
                Text("Nội dung biểu mẫu dài...")
            }
            .padding()
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .safeAreaInset(edge: .bottom) {
            Button("Lưu trên thiết bị") {
                // Action gọi repository, không báo thành công sớm.
            }
            .buttonStyle(.borderedProminent)
            .frame(maxWidth: .infinity)
            .padding()
            .background(.regularMaterial)
        }
    }
}
~~~

**safeAreaInset** giúp nội dung cuộn có thể dành không gian cho thanh thao tác. Phải kiểm thêm keyboard, Dynamic Type và kích thước cửa sổ; không suy từ một screenshot lúc bàn phím đóng là nút luôn chạm được.

### 8.4. Một kịch bản test IME

~~~text
1. Mở phiếu A, cuộn tới ghi chú cuối màn hình.
2. Chọn input, keyboard mở.
3. Nhập 10 dòng, có gợi ý/bộ gõ đang hoạt động.
4. Nhấn Save khi keyboard vẫn mở.
5. Dismiss hoặc Back về danh sách.
~~~

Kỳ vọng: ô focus và lỗi validation không bị che; có cách đóng keyboard; Save khả dụng; không reset form khi layout đổi; Back không tự xóa dữ liệu đã cam kết lưu.

## 9. Typography, Dynamic Type và text reflow

Một màn hình đúng ở cỡ chữ mặc định **chưa đủ để gọi là adaptive**. Người dùng có thể tăng font system, chuỗi dịch dài hơn hoặc mở một cửa sổ hẹp.

### 9.1. Kịch bản cần kiểm

- Text body, headline và trạng thái ở cỡ chữ mặc định và cỡ lớn.
- Tên phiếu, địa chỉ, lỗi có nội dung dài.
- Các button Save/Cancel/Retry ở form và modal.
- Danh sách có row tự điều chỉnh chiều cao.
- Text lớn **đồng thời** với window hẹp và keyboard.
- RTL và ký tự số/đơn vị kết hợp chữ hai chiều.

### 9.2. Typography semantic theo nền tảng

Android Views dùng sp/styles và cho TextView wrap. Compose dùng MaterialTheme.typography và policy đo text phù hợp. SwiftUI dùng semantic fonts như .body/.headline/.title2, UIKit dùng preferredFont(forTextStyle:) và Dynamic Type support. Tránh ép chiều cao control cố định khiến chữ bị cắt khi tăng cỡ.

~~~swift
import SwiftUI

struct InspectionSummaryRow: View {
    let title: String
    let status: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.headline)
                .fixedSize(horizontal: false, vertical: true)

            Text(status)
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
    }
}
~~~

Mẫu này tránh ép height cứng; **fixedSize** vẫn phải test trong container vì có thể ảnh hưởng chiều cao/dòng. Với cửa sổ rất hẹp, có thể chuyển các hành động từ HStack sang VStack hoặc overflow được thiết kế; không yêu cầu người dùng giảm font để dùng ứng dụng.

## 10. Accessibility xuyên tất cả biến thể UI

**Accessibility là thuộc tính của cả tác vụ**, không chỉ một danh sách contentDescription. Khi chuyển một sang hai cột, cây semantics, thứ tự focus và thông báo trạng thái có thể thay đổi.

### 10.1. Test theo hành trình bằng screen reader

~~~text
1. Bật VoiceOver hoặc TalkBack.
2. Tìm nút Tạo phiếu.
3. Mở form, duyệt các trường theo thứ tự hợp lý.
4. Nhập dữ liệu, đọc và sửa lỗi validation.
5. Lưu trên thiết bị.
6. Nhận biết trạng thái đã lưu/chờ đồng bộ.
7. Quay lại danh sách và mở đúng phiếu.
~~~

Một control có label đúng nhưng không thể được focus, nằm sau overlay hoặc không có cách kích hoạt vẫn là lỗi accessibility.

### 10.2. Các thuộc tính cần đánh giá

| Thành phần | Yêu cầu |
|---|---|
| Nút icon camera | Accessible name là hành động “Chụp ảnh phiếu”, không chỉ “camera” |
| Checkbox/chọn phiếu | Role và trạng thái checked/selected chính xác |
| Nhãn pending/synced | Có chữ/icon/semantics, không chỉ màu |
| Text field | Label gắn đúng trường, lỗi đọc và sửa được |
| Loading | Trạng thái đang xử lý và kết quả có thể được nhận biết |
| List–detail | Tiêu đề, nhóm nội dung và focus order đúng quan hệ |
| Dialog | Focus vào nội dung modal, nút rõ, restore focus sau đóng |
| Lưu thành công | Phản hồi tiếp cận được mà không bị đọc lại vô hạn khi render |

### 10.3. Thứ tự đọc đổi theo cấu trúc

~~~text
Phone:
  Header -> Search -> List A/B/C -> Create

Tablet:
  Header -> List -> Selected Detail -> Detail Actions
~~~

Khi chọn item B trong panel trái, screen reader cần có đường nhận biết panel phải đổi sang B. Không nhất thiết tự động nhảy focus trong mọi tình huống, nhưng không được làm mất ngữ cảnh hoặc khiến người dùng duyệt mãi nội dung cũ mà không biết có thay đổi.

### 10.4. Contrast và thông tin không chỉ bằng màu

Các mốc WCAG thường được dùng tham khảo trong thiết kế/kiểm thử như **4,5:1 cho text thường**, **3:1 cho text lớn** và **3:1 cho một số thành phần UI thiết yếu** ở mức AA theo điều kiện áp dụng. Đây là các ngưỡng tham chiếu; từng tiêu chí có phạm vi/ngoại lệ riêng, không thay thế HIG/Material hay test thực tế.

Kiểm các màu trong bản render thật ở light/dark, tăng tương phản, nền ảnh/material và các trạng thái warning/disabled. Một badge “Chờ đồng bộ” không nên chỉ màu cam: phải có nhãn hoặc biểu tượng có semantics phù hợp.

## 11. Kiểm semantics và khả năng tương tác bằng native components

Để đánh giá UI, cần hiểu app **công bố ngữ nghĩa gì cho hệ thống trợ năng**, chứ không chỉ nhìn giao diện trong screenshot.

### 11.1. Compose: accessible name của nút icon

~~~kotlin
@Composable
fun AddPhotoAction(
    onAddPhoto: () -> Unit,
) {
    IconButton(onClick = onAddPhoto) {
        Icon(
            imageVector = Icons.Default.AddAPhoto,
            contentDescription = "Thêm ảnh vào phiếu",
        )
    }
}
~~~

Mã minh họa cần imports Material Icons và string resources khi triển khai. Nội dung accessibility phải diễn đạt **hành động** chứ không chỉ gọi tên biểu tượng. IconButton/Material có các hành vi hit target và semantics, nhưng vẫn phải test bằng TalkBack trên UI thực. Một Image có click listener tự tạo mà không có button role có thể không đạt trải nghiệm tương đương.

### 11.2. Compose: heading và trạng thái

~~~kotlin
@Composable
fun InspectionStatusSection(
    title: String,
    pending: Boolean,
) {
    Column {
        Text(
            text = title,
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.semantics { heading() },
        )
        Text(
            text = if (pending) "Chờ đồng bộ" else "Đã đồng bộ",
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}
~~~

Mã yêu cầu imports/strings tương ứng. Font lớn không tự chứng minh có **heading semantics**; khi trạng thái đổi, cần phương thức thông báo không gây đọc lặp vô hạn. Tùy tình huống có thể dùng live region/announcement phù hợp, nhưng phải test TalkBack vì thông báo quá nhiều cũng ảnh hưởng người dùng.

### 11.3. SwiftUI: accessible action và heading

~~~swift
import SwiftUI

struct AddPhotoButton: View {
    let onAddPhoto: () -> Void

    var body: some View {
        Button(action: onAddPhoto) {
            Image(systemName: "camera").font(.title2)
        }
        .accessibilityLabel("Thêm ảnh vào phiếu")
        .accessibilityHint("Mở trình chọn ảnh hoặc máy ảnh")
    }
}

struct InspectionSectionTitle: View {
    let title: String

    var body: some View {
        Text(title)
            .font(.title2)
            .accessibilityAddTraits(.isHeader)
    }
}
~~~

Hint chỉ bổ sung khi có ích; không để thông tin cốt lõi chỉ nằm trong hint vì người dùng có thể tắt gợi ý. Với card chứa nhiều hành động, không mặc định gộp mọi phần tử bằng accessibilityElement(children: .combine) nếu điều đó làm mất khả năng focus tới từng nút.

### 11.4. UIKit và Android Views cũng phải cập nhật semantics khi dữ liệu đổi

Với **UIKit**, custom UIView/UIControl có thể cần accessibilityLabel, accessibilityValue, accessibilityTraits, accessibilityHint và grouping theo ý nghĩa. Với **Android Views**, TextView/Button/Switch và accessibilityDelegate có các thuộc tính để TalkBack nhận biết trạng thái, nhãn và action.

Khi cell/ViewHolder được tái sử dụng từ phiếu A sang phiếu B, phải bind lại cả label, trạng thái checkbox, nút Retry và nội dung miêu tả. Nếu screenshot hiển thị B nhưng VoiceOver/TalkBack vẫn đọc A, đây là một lỗi nghiêm trọng của **consistency giữa visual tree và accessibility tree**.

### 11.5. Target size và không gian thao tác

Các hướng dẫn thiết kế thường dùng mốc tham khảo **khoảng 44 × 44 pt với iOS** và **48 × 48 dp với Android** cho nhiều vùng chạm. Đây là những mốc thực dụng, không phải phép đo duy nhất cho mọi ngữ cảnh. Cần kiểm **vùng chạm thật**, không chỉ kích thước icon. Hai nút Save/Delete nằm sát nhau dù từng target đủ rộng vẫn dễ nhấn nhầm.

Đối với hành động nguy hiểm, kiểm thêm confirmation/undo theo chính sách sản phẩm. Với người dùng có khó khăn vận động, hãy test thao tác một tay, bàn phím, switch control và voice control, không chỉ cảm ứng bằng một ngón tay chính xác.

### 11.6. Trình tự focus cần phản ánh tác vụ

~~~text
Phone:
  Header -> Search -> Danh sách -> Chi tiết -> Lưu

Tablet:
  Header -> Danh sách A/B -> Chi tiết B -> Hành động B
~~~

Khi người dùng chọn B ở panel trái, focus/announcement phải cho họ biết panel phải hiện B. Không có quy tắc cứng rằng focus luôn nhảy, nhưng người dùng không được mất context hoặc phải duyệt nhiều control cũ không còn liên quan.

## 12. Localization, RTL và nội dung được trình bày theo locale

Một thiết kế chỉ được thử bằng một chuỗi ngắn tiếng Anh có thể không còn dùng được khi dịch sang tiếng Việt, tiếng Đức hoặc ngôn ngữ RTL.

### 12.1. Các lỗi thường gặp

- Nút Save bị cắt sau khi dịch; text dài chỉ còn “Đã đồng...”.
- Dùng text nối chuỗi khiến ngữ pháp/đảo thứ tự sai.
- Hardcode ngày tháng, dấu phân cách thập phân, phần trăm hoặc đơn vị.
- Dùng left/right cố định thay vì leading/trailing ở nơi có ngữ nghĩa phương hướng.
- Mũi tên back không tự phản chiếu trong ngôn ngữ RTL.
- Lật nhầm logo, ảnh hiện trường hoặc dữ liệu kỹ thuật vốn không nên lật.
- Có hai thuật ngữ “Lưu” và “Đồng bộ” bị dịch lẫn làm người dùng hiểu sai.

### 12.2. Quy tắc xử lý bản địa hóa

**Android Views/Compose:** ưu tiên string resources, plural rules, layout start/end, direction và icon auto-mirrored khi phù hợp.

**UIKit/SwiftUI:** dùng tài nguyên localization, leading/trailing, locale và layoutDirection phù hợp. Đối với chuỗi kết hợp số serial/email/URL có hướng LTR trong giao diện RTL, phải test rendering BiDi thực.

Đừng nối chuỗi cố định để đưa vào localization khi câu có phụ thuộc thứ tự từ. Sử dụng định dạng ngày/số/đơn vị theo locale, không chỉ dịch nhãn.

### 12.3. Bảng trường hợp test

| Điều kiện | Điều cần kiểm |
|---|---|
| Tiếng Việt và chuỗi dài | Text xuống dòng, hành động không bị cắt |
| Tiếng Anh và bản dịch dài hơn | Không dựa vào một chiều rộng mockup |
| Locale RTL mà app hỗ trợ | Đúng hướng, icon/gesture/reading order phù hợp |
| Số, ngày, giờ và đơn vị | Kết quả phù hợp locale, không sai dữ liệu |
| Font lớn + cửa sổ hẹp + bản dịch dài | Tất cả thông tin/hành động cốt lõi vẫn dùng được |
| Trình đọc màn hình bằng locale đích | Nhãn có nghĩa, không đọc lặp hoặc đọc sai ngôn ngữ |

Nếu ứng dụng không tuyên bố hỗ trợ một locale, vẫn có thể dùng pseudolocalization/forced RTL trong môi trường thử nghiệm để tìm lỗi hardcode; không nên đánh đồng kiểm thử bố cục với sản phẩm đã được dịch chất lượng cao.

## 13. Feedback, modal, animation và native controls

### 13.1. Trạng thái công việc phải đúng trên cả hai nền tảng

~~~mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> Saving: Nhấn Lưu
    Saving --> SavedLocally: Commit cục bộ thành công
    Saving --> SaveFailed: Ghi thất bại
    SaveFailed --> Saving: Retry
    SavedLocally --> PendingSync: Còn outbox pending
    PendingSync --> Syncing: OS cho phép chạy
    Syncing --> Synced: Server xác nhận
    Syncing --> PendingSync: Lỗi tạm thời
~~~

**Đã lưu trên thiết bị** khác **Đã đồng bộ lên máy chủ**. Trên Android, app có thể dùng Snackbar; trên iOS, app có thể dùng inline confirmation hoặc banner phù hợp. Đây không nhất thiết là inconsistency. Hai giao diện cùng báo “Đã đồng bộ” trước khi server xác nhận mới là lỗi chức năng nghiêm trọng.

### 13.2. Native controls giảm chi phí tái tạo hành vi

System controls thường có sẵn semantics, focus, gesture, disabled state, typography/dark mode và behavior tương tác. Khi tự tạo một picker/hộp thoại giống hệt trên hai nền tảng, nhóm phát triển phải chịu trách nhiệm tái tạo những chi tiết đó.

Khi audit custom UI, hỏi:

1. Có thể dùng thành phần hệ thống đạt cùng mục tiêu không?
2. Custom UI có thật sự mang lợi ích về nội dung hoặc workflow?
3. Mỗi trạng thái có role, label, keyboard và screen reader action đúng không?
4. Dynamic Type/font scaling có làm layout mất chức năng?
5. Khi OS đổi gesture/lifecycle, thành phần có fallback không?
6. Có test hồi quy ở cả Android/iOS không?

### 13.3. Motion và haptic feedback

Animation có thể giúp người dùng hiểu panel nào vừa được chọn, modal mở/đóng và một tác vụ hoàn thành. Nhưng animation không nên là nguồn duy nhất báo thành công. Tôn trọng cài đặt **Reduce Motion** và nhu cầu giảm chuyển động khi phù hợp; nếu tắt animation, focus, thông tin và trạng thái cuối vẫn phải đúng.

Haptic chỉ bổ sung feedback: thiết bị có thể không rung, người dùng có thể tắt rung, và các nền tảng có pattern khác nhau. Đừng bắt người dùng nhận ra một hành động Save đã thành công bằng rung mà không có tín hiệu khác.

### 13.4. Modal có thể chạm, đóng và phục hồi focus

Khi mở một sheet xác nhận xóa:

- Tiêu đề và hệ quả phải rõ.
- Có cách Hủy và xác nhận với semantics thích hợp.
- Dismiss gesture/hành vi Back không bỏ qua dirty state theo ý định sản phẩm.
- Focus được chuyển vào modal và phục hồi hợp lý khi đóng.
- Không mở hai modal cùng lúc do event được nhận hai lần.
- Trên tablet, presentation anchor/size phù hợp, không cho phép người dùng nhấn nút nằm ngoài modal vô tình.

## 14. Lifecycle, offline và quyền: nhất quán vượt quá một screenshot

### 14.1. Phân loại state và nơi chịu trách nhiệm

| State | Ví dụ | Nơi quản lý phù hợp |
|---|---|---|
| View-local | Menu mở, animation | View/Composable trong vòng đời tương ứng |
| Screen state | selectedItemID, filter, route | State holder, navigation owner, restore hợp lý |
| Nháp nghiệp vụ | Tiêu đề và ảnh chưa commit | Repository/autosave theo cam kết sản phẩm |
| Persistent data | Phiếu đã báo lưu, outbox | Database/file bền vững |
| Auth/permission | Quyền camera và quyền xem phiếu | Tầng quản lý quyền, kiểm lại khi dùng |
| Background work | Đồng bộ/tải ảnh lớn | Cơ chế nền OS + outbox, không phụ thuộc View |

Thay đổi orientation, window size hoặc scene lifecycle không được biến thành lệnh Save/Create/Upload mới chỉ vì UI được render lại.

### 14.2. Quyền và lựa chọn hệ thống

Luồng “Thêm ảnh” có thể dùng system photo picker hoặc camera permission đúng nhu cầu. Kiểm:

1. Xin quyền khi có ngữ cảnh, không hỏi mọi lần màn hình xuất hiện.
2. Giải thích mục đích và có fallback phù hợp nếu bị từ chối.
3. Khi vào Settings đổi quyền rồi quay lại, UI phản ánh quyền mới.
4. Không dùng dialog giả bắt chước hệ thống để lừa thao tác cho phép.
5. Không mất nháp khi picker/camera làm app tạm chuyển vòng đời.
6. Không cho phép một deep link bỏ qua quyền của tài khoản hiện tại.

### 14.3. Offline và background

**WorkManager** ở Android hay **BGTaskScheduler/background URLSession** trên iOS chỉ thực hiện tác vụ trong điều kiện cho phép; không bảo đảm một lịch chính xác hoặc chạy sau mọi trường hợp force-quit. Product outcome cần thống nhất: outbox pending vẫn có thể đọc lại, không báo synced nếu chưa có xác nhận server, và khi app được khởi động lại thì màn hình tái dựng từ nguồn dữ liệu thật.

### 14.4. Deep link, notification và khôi phục

Một thông báo đẩy có thể mở Details(A) từ cold start hoặc khi app đang chạy. Dù Android dùng Intent/NavController còn iOS dùng onOpenURL/scene routing, cần:

- Kiểm ID/URI, xác thực và quyền.
- Không push cùng Details(A) hai lần do event bị giao lặp.
- Back/dismiss trở về ngữ cảnh hợp lý.
- Sau process death, dữ liệu đã lưu vẫn còn.
- Thay đổi layout không tạo hai phiên chỉnh sửa độc lập của A.

## 15. Chia sẻ design contract nhưng tôn trọng platform adapters

### 15.1. Những gì nên chia sẻ

- Từ vựng và ý nghĩa: Save, Retry, Discard, Submit, Synced.
- State machine: empty, loading, editing, pending, error, unauthorized, conflict.
- Luồng validation, quyền và bảo mật nghiệp vụ.
- Định danh item/route, dữ liệu bền vững và outbox.
- Mức ưu tiên hành động, thông điệp feedback.
- Tiêu chí accessibility và task completion.
- Design tokens theo nghĩa: surface, primaryAction, danger, warning.

### 15.2. Những gì nên ánh xạ theo nền tảng

- Cấu trúc navigation/tab/sidebar/rail.
- Back/dismiss, system gestures, modal presentation.
- Native pickers/share/permission flows.
- Typography, spacing, motion và haptics.
- Keyboard, safe area/insets, pointer/focus.
- Thành phần accessibility và screen reader semantics.

### 15.3. Một token semantic, hai cách hiện thực

~~~text
Hợp đồng chung:
  status.pending = "đang chờ đồng bộ"

Android:
  style theo Material theme,
  text + icon + accessibility state phù hợp

iOS:
  style theo iOS design language,
  text + icon + accessible name phù hợp

Acceptance:
  người dùng hai OS hiểu cùng trạng thái,
  thực hiện Retry được, không nhầm pending với synced.
~~~

Không nhất thiết ép RGB, font size hay corner radius giống nhau. Nếu màu trùng RGB nhưng tương phản trên light/dark khác nhau, kiểm pixel parity còn khiến thiết kế sai hơn.

### 15.4. Native và cross-platform đều cần bằng chứng

| Câu hỏi | Native Android/iOS | Flutter/React Native |
|---|---|---|
| Có tận dụng quy ước OS? | Thuận lợi khi dùng framework chính thức, custom UI vẫn có thể sai | Cần kiểm widget và native integration của từng OS |
| Layout trên tablet/foldable? | Có API nền tảng, vẫn cần thiết kế và test | Phụ thuộc framework/plugin và viewport handling |
| Screen reader semantics? | Compose/Views, SwiftUI/UIKit có API tương ứng | Phải kiểm mapping tới accessibility tree thực |
| Keyboard, Back, safe area? | Có cơ chế native nhưng dễ sai nếu tự vẽ | Có layer framework và tích hợp native cần test |
| Permission, background, offline? | Tuân theo API OS và vòng đời riêng | Native/plugin layer vẫn tuân theo chính sách OS |
| Đổi style theo OS? | Dễ tùy biến riêng nếu có hai code paths | Có thể dùng adaptive widgets/platform branches |
| Chi phí | Hai codebase/đường UI có thể tốn công | Chia sẻ code giúp giảm lặp, vẫn cần test từng OS |

Không thể kết luận “native luôn tốt hơn” hay “đa nền tảng tự nhất quán hơn” nếu chưa xem số liệu task completion, lỗi navigation/accessibility, chi phí bảo trì và mức độ tích hợp hệ thống. **Quyết định công nghệ phải dựa trên nhu cầu và bằng chứng**.

## 16. Rubric đánh giá: chấm điểm và điều kiện chặn phát hành

Một báo cáo chỉ ghi “UI đẹp và dùng được trên tablet” không đủ để kết luận. Một rubric tốt có **hạng mục, trọng số, thang điểm, bằng chứng, severity, owner** và các điều kiện release gate.

### 16.1. Rubric minh họa cho FieldNotes

| Hạng mục | Trọng số | Câu hỏi đánh giá |
|---|---:|---|
| **Tính nhất quán nghiệp vụ** | 20% | Save/sync, validation, kết quả lỗi và quyền có cùng nghĩa không? |
| **Bố cục thích ứng** | 15% | Compact/expanded/multi-window/foldable, không tràn, giữ selection? |
| **Điều hướng native** | 15% | Back/dismiss/tab/split/gesture đúng ý nghĩa và OS? |
| **Accessibility** | 20% | TalkBack/VoiceOver, focus, hit target, font scaling, roles? |
| **System UI và input** | 10% | Safe area/insets, keyboard, pointer, hệ thống gesture? |
| **Localization và visual semantics** | 10% | Bản dịch, RTL, màu, contrast và nhãn trạng thái? |
| **Lifecycle/offline/resilience** | 10% | Restore, process death, permission, outbox, không mất nháp? |
| **Tổng** | **100%** | |

Trọng số trên là **giả định phục vụ bài tập**, không phải quy tắc universal. Ứng dụng y tế, tài chính hoặc hỗ trợ người dùng đặc thù có thể phải đặt trọng số khác và release gates chặt hơn.

### 16.2. Thang 0–4

| Điểm | Diễn giải có bằng chứng |
|---:|---|
| **0** | Không hỗ trợ hoặc tác vụ không hoàn thành; thiếu minh chứng |
| **1** | Lỗi nghiêm trọng, chỉ hoạt động ở vài cấu hình hẹp |
| **2** | Có thể hoàn thành nhưng có lỗi đáng kể/workaround |
| **3** | Đạt phần lớn cấu hình thuộc phạm vi hỗ trợ; lỗi nhỏ đã ghi nhận |
| **4** | Đạt các acceptance criteria đã định và có regression evidence |

### 16.3. Tính điểm tổng

~~~text
OverallScore = SUM(Weight_i * Score_i / 4)

Ví dụ một bản build:
  Tính nhất quán nghiệp vụ    4/4 * 20 = 20.00
  Bố cục thích ứng            3/4 * 15 = 11.25
  Điều hướng native           3/4 * 15 = 11.25
  Accessibility               2/4 * 20 = 10.00
  System UI và input          3/4 * 10 =  7.50
  Localization/visual         4/4 * 10 = 10.00
  Lifecycle/offline           3/4 * 10 =  7.50
  -------------------------------------------
  Tổng                                 77.50 / 100
~~~

Điểm 77,50 không tự kết luận “được phát hành”. Nếu mục accessibility 2/4 là vì người dùng TalkBack **không thể kích hoạt nút Lưu**, thì đây có thể là blocker dù điểm tổng cao. Không được lấy điểm đẹp của branding bù cho việc mất dữ liệu hoặc lộ thông tin riêng tư.

### 16.4. Các điều kiện chặn phát hành mẫu

Đối với sản phẩm FieldNotes trong bài thực hành, xem là **blocker** nếu:

1. Có biến thể màn hình khiến dữ liệu đã được báo “Lưu thành công” biến mất.
2. Có đường Save/Delete/Submit thực thi trùng thao tác nghiệp vụ ngoài ý muốn.
3. Người dùng trong nhóm hỗ trợ không thể hoàn thành tác vụ cốt lõi bằng trợ năng bắt buộc.
4. Một route/layout/scene hiển thị dữ liệu khi tài khoản hiện tại không có quyền.
5. Nút lưu hoặc hành động chính bị che hoàn toàn trong cấu hình được tuyên bố hỗ trợ mà không có giải pháp thay thế.
6. App crash/điều hướng vòng lặp khi xoay, đổi cửa sổ hoặc khôi phục phiên.
7. UI báo synced trong khi server chưa xác nhận theo hợp đồng dữ liệu.

Các cổng này phải được thống nhất **trước** khi nhìn kết quả test; không được giảm severity chỉ để vượt release gate.

### 16.5. Mức độ lỗi nên dựa vào hậu quả

| Severity | Ví dụ | Xử lý đề xuất |
|---|---|---|
| **Blocker** | Lộ phiếu tài khoản khác, mất dữ liệu đã commit, không thể Save bằng đường hỗ trợ thiết yếu | Chặn release, sửa và retest |
| **Critical** | Back không thể thoát modal, form mất dữ liệu chưa lưu thường xuyên, crash layout ở thiết bị mục tiêu | Ưu tiên cao, có quyết định release rõ |
| **Major** | Font lớn cắt nội dung quan trọng, focus order rất khó dùng, hai cột chọn sai item | Sửa trong chu kỳ phù hợp, test hồi quy |
| **Minor** | Khoảng cách icon lệch nhẹ nhưng vẫn dễ hiểu và dùng được | Theo dõi, không đánh đồng với lỗi chức năng |

Severity thực tế còn phụ thuộc phạm vi ảnh hưởng, tần suất, khả năng khắc phục tạm, tính bảo mật và ràng buộc pháp lý. Đừng áp nhãn một cách máy móc chỉ từ số lượng pixel lệch.

## 17. Ma trận kiểm thử xuyên bố cục và native UX

Ma trận nên được tạo từ **tác vụ × viewport × nền tảng × trạng thái**. Không phải mọi tổ hợp đều phải thử thủ công, nhưng các tương tác rủi ro cao cần ít nhất một bộ đại diện có giá trị.

| ID | Kịch bản | Điều cần xác nhận |
|---|---|---|
| A01 | Android phone compact, font mặc định | Navigation, list, detail và Save không bị che |
| A02 | Android phone, font lớn, keyboard mở | Input focus, form cuộn, Save/Done dùng được |
| A03 | Android tablet rộng, hai panel | Item chọn ở list đúng với detail |
| A04 | Android tablet ở multi-window hẹp | Co về layout phù hợp, không mất draft/selection |
| A05 | Android foldable thay posture | Không đặt control trong vùng hinge; route còn đúng |
| A06 | Android system Back/gesture | Back đúng ngữ nghĩa, không mất nháp không cảnh báo |
| A07 | Android TalkBack | Tạo phiếu, nhập, sửa lỗi, Save, Back hoàn thành được |
| I01 | iPhone compact, Dynamic Type lớn | Form không cắt text, button không ra khỏi màn hình |
| I02 | iPhone keyboard + safe area | Nội dung focus nhìn được, thanh Save không che |
| I03 | iPad wide list/detail | Split navigation và selection hoạt động đúng |
| I04 | iPad cửa sổ thu nhỏ | Chuyển 2→1 cột và trở lại giữ đúng phiếu |
| I05 | iOS back navigation và sheet | Dismiss/back không phá dirty-state policy |
| I06 | iOS VoiceOver | Focus order, labels, status, Save được đọc và kích hoạt |
| C01 | Tiếng Việt và bản dịch dài | Chuỗi không bị cắt mất ý nghĩa |
| C02 | Locale RTL được hỗ trợ | Reading order, icon và BiDi đúng |
| C03 | Light/dark và contrast | Text, trạng thái, icon luôn dễ phân biệt |
| C04 | Không có mạng | Lưu cục bộ được, pending không bị nhầm synced |
| C05 | Permission bị từ chối | Có thông tin, đường thoát/fallback hợp lệ |
| C06 | App background → active | Không tạo phiếu/điều hướng trùng |
| C07 | Process bị hệ thống kết thúc | Phiếu đã commit tồn tại, route fallback an toàn |
| C08 | Deep link/notification | Mở đúng ID, đúng account, back stack hợp lý |
| C09 | Chuyển tài khoản | Không lộ bản nháp/dữ liệu của tài khoản cũ |
| C10 | Dùng bàn phím/trackpad | Focus và action có thể dùng, không bẫy focus |
| C11 | Reduced Motion và tăng tương phản | Trạng thái cuối chính xác, không phụ thuộc animation |
| C12 | Ảnh thumbnail lớn/danh sách dài | Không lag nặng hoặc phình memory khi cuộn |

### 17.1. Chọn ma trận tối thiểu có căn cứ

Với một ứng dụng nhỏ, có thể chọn:

- Mỗi nền tảng: **compact mặc định**, **compact với font lớn + keyboard**, **expanded**.
- Mỗi nền tảng: **screen reader trên luồng lưu**, **offline**, **background/restore**.
- Ít nhất một trường hợp **locale dài/RTL** khi phạm vi hỗ trợ liên quan.
- Một ca **resize hai chiều** và **permission denied**.
- Một ca **deep link/push** và **bảo mật tài khoản**.

Đây là gợi ý phân tầng kiểm thử. Nếu sản phẩm quảng bá hỗ trợ foldable hoặc iPad multiwindow nâng cao, ma trận cần bổ sung test trên các điều kiện đó, không được lược bỏ vì thiếu thiết bị trong đội phát triển.

### 17.2. Mẫu test case đầy đủ

~~~text
Test ID       : ADAPT-INSPECTION-07
Build         : [Phiên bản thực tế cần điền]
OS/device     : [Phiên bản OS, thiết bị, viewport]
Locale        : vi-VN
Text scale    : Lớn theo cài đặt hệ thống
Assistive tech: TalkBack hoặc VoiceOver
Network       : Offline
Initial state : Danh sách có phiếu A đã lưu
Steps         : Mở A -> Sửa ghi chú -> Lưu cục bộ ->
                Thu nhỏ cửa sổ hoặc chuyển app -> Quay lại
Expected      : Đúng A, nội dung đã lưu còn,
                trạng thái Chờ đồng bộ được đọc,
                Back/dismiss không tạo entry trùng,
                nút Lưu tiếp cận được
Observed      : [Chỉ ghi sau khi chạy thật]
Evidence      : [Video, ảnh, trace route/data đã ẩn bí mật]
Severity      : [Theo rubric]
Owner         : [Người xử lý lỗi]
~~~

Không ghi kết quả PASS khi mới đọc checklist. Bằng chứng tốt có **điều kiện tái hiện và dữ liệu đối chiếu**, không chỉ ảnh chụp ở trạng thái đẹp nhất.

### 17.3. Kiểm chuyển đổi nhiều chiều

Một lỗi thường chỉ xuất hiện khi có nhiều điều kiện đồng thời:

~~~text
iPhone / Android phone:
  viewport hẹp + font rất lớn + locale dài + keyboard mở

Tablet:
  hai panel + TalkBack/VoiceOver + item được chọn đổi +
  background rồi active

Foldable:
  posture đổi + form dirty + image picker quay lại
~~~

Dùng pairwise testing hoặc risk-based sampling để giảm số tổ hợp, nhưng không bỏ qua những cặp điều kiện liên quan trực tiếp đến sự cố đã từng xảy ra.

## 18. Phương pháp thực hiện audit và lưu bằng chứng

### 18.1. Quy trình bảy bước

1. **Chốt phạm vi:** các OS, viewport, input mode và nhóm người dùng cam kết hỗ trợ.
2. **Chốt product invariants:** Save, Sync, Back, account, data protection, accessibility outcomes.
3. **Lập ma trận journey:** các tác vụ cốt lõi và cấu hình có rủi ro.
4. **Review thiết kế:** design tokens, layout variants, semantic components, navigation policy.
5. **Chạy kiểm thử thực:** thủ công, screen reader, instrumentation/UI tests và lifecycle.
6. **Chấm rubric & triage:** severity, release gates, owner và phương án sửa.
7. **Retest & regression:** chạy lại cùng bước, so bằng chứng cũ/mới, cập nhật kết luận phát hành.

### 18.2. Công cụ theo nền tảng

| Mục tiêu | Android | iOS |
|---|---|---|
| Khảo sát giao diện | Android Studio Layout Inspector/Compose tooling | Xcode Previews, View Debugger, simulator |
| Khả năng tiếp cận | Accessibility Scanner/Accessibility Test Framework khi phù hợp, TalkBack | Accessibility Inspector, VoiceOver |
| Kiểm thao tác | Espresso, Compose UI tests, UI Automator theo phạm vi | XCTest/XCUITest và test UI thực |
| Hiệu năng | Profiler, tracing, frame timing, memory tools | Instruments, Time Profiler, Memory Graph |
| Thay đổi thiết bị | Emulator và thiết bị thật, window/posture test | Simulator, iPhone/iPad thật, window resize |
| Bằng chứng | Screenshot, screen recording, log route/state | Screenshot, screen recording, OSLog/trace phù hợp |

Công cụ tự động không thay thao tác thật bằng TalkBack/VoiceOver. Một accessibility scanner có thể tìm label bị thiếu hoặc kích thước vùng chạm có rủi ro, nhưng không thể tự hiểu toàn bộ **ngữ nghĩa của công việc**, chính sách dirty state hoặc tính hợp lệ của phản hồi server.

### 18.3. Trace state cần ngắn và có tính riêng tư

Khi kiểm lỗi resize hoặc Back, log có thể dùng:

~~~text
timestamp
platform / OS build
windowClass / dimensions
sceneID hoặc screenID đã giả danh
routeType + itemID đã ẩn danh
uiState: loading/pending/synced/error
eventID / requestID không nhạy cảm
action: Open / Save / Back / Restore
result: success/failure và error category
~~~

Không ghi token, mật khẩu, ảnh riêng tư, tọa độ nhạy cảm hoặc nội dung biên bản vào log chỉ để phân tích layout. Nếu cần record màn hình, dùng dữ liệu giả lập hoặc che nội dung riêng tư.

### 18.4. Báo cáo sau audit

Một báo cáo gọn nhưng có thể hành động:

~~~text
Phạm vi:
  Android compact/expanded và iPhone/iPad theo build kiểm thử

Blockers:
  B01 — Keyboard che nút Lưu trên compact, font lớn
  B02 — VoiceOver không thể kích hoạt nút Thêm ảnh trên iOS

Major:
  M01 — Thu nhỏ iPad làm selection chuyển từ A sang B
  M02 — Android tablet Back pop sai route sau split view

Điểm rubric:
  77,50 / 100 (ví dụ minh họa)

Quyết định:
  CHƯA PHÁT HÀNH do B01/B02, không phụ thuộc điểm trung bình

Retest:
  Owner, fix commit, test case và evidence cần cập nhật
~~~

## 19. Tình huống phân tích: FieldNotes thích ứng nhưng không native

### 19.1. Dữ kiện

Nhóm phát triển có một app kiểm kê với bốn màn hình: **Danh sách**, **Chi tiết**, **Tạo/Sửa phiếu**, **Đồng bộ**. Cùng một model/repository được dùng bởi hai giao diện native. Sản phẩm hỗ trợ offline, ảnh, push mở phiếu và người dùng có thể tăng font.

Các vấn đề được quan sát trong **tình huống giả định**:

| ID | Hiện tượng | Vùng ảnh hưởng |
|---|---|---|
| F1 | Ở iPhone font lớn, sheet chỉnh sửa che nút Save | Safe area / Dynamic Type |
| F2 | Ở Android tablet, dùng Back thoát app thay vì từ detail về list | Navigation native |
| F3 | Thu nhỏ iPad làm panel phải chuyển từ A sang B | State ownership / adaptive |
| F4 | Android TalkBack đọc “Nút” thay vì “Thêm ảnh” | Semantics |
| F5 | iOS VoiceOver không thể focus tới nút Retry sync | Focus/navigation |
| F6 | Cả hai OS báo synced ngay khi nhấn Upload dù đang offline | Consistency nghiệp vụ |
| F7 | Khi đổi màu tối, badge pending chỉ còn một chấm cam thiếu nhãn | Visual/accessibility |
| F8 | Khi app quay lại từ background, cùng notification mở Details(A) hai lần | Lifecycle/navigation |

Đây là dữ liệu **bài tập học thuật**, không phải kết quả đã đo trên sản phẩm thật.

### 19.2. Phân loại và ưu tiên

- **F6** là blocker theo tiêu chí của bài: trạng thái nghiệp vụ sai nghiêm trọng, có thể dẫn người dùng tin dữ liệu đã được gửi.
- **F4/F5** có thể là blocker vì tác vụ cốt lõi không sử dụng được bằng trợ năng trong phạm vi sản phẩm hỗ trợ.
- **F1** có thể là blocker nếu không có đường Save nào dùng được trong cấu hình được hỗ trợ.
- **F3** là lỗi nghiêm trọng về state, có nguy cơ người dùng chỉnh nhầm phiếu.
- **F2/F8** là lỗi điều hướng cần phân tích back stack và event dedupe, có thể critical/major tùy tác động.
- **F7** là lỗi semantics/contrast, cần kiểm cụ thể xem có thông tin khác bù lại hay không.

Không sửa bằng cách tắt font lớn, tắt TalkBack hoặc cấm người dùng dùng split window. Khắc phục phải giữ các điều kiện hỗ trợ đã cam kết.

### 19.3. Đề xuất sửa theo nguyên nhân

| Lỗi | Hướng sửa gợi ý | Regression test |
|---|---|---|
| F1 | Scrollable form, safeAreaInset/keyboard-aware layout, không ép height | iPhone compact + cỡ chữ lớn + keyboard |
| F2 | Sửa navigation owner/back stack, không dùng BackHandler vô điều kiện | Android expanded → selected A → Back |
| F3 | Lưu selectedItemID ở screen state, derive detail theo ID | iPad wide → A → compact → wide |
| F4 | Accessible label/role và target cho nút icon | TalkBack thao tác thêm ảnh |
| F5 | Sửa thứ tự focus, semantic action và modal/content grouping | VoiceOver tìm và kích hoạt Retry |
| F6 | UI đọc status từ repository/outbox; chỉ synced sau server ack | Offline upload, timeout và retry |
| F7 | Thêm text/icon, kiểm contrast dark mode | Light/dark, Increase Contrast, screen reader |
| F8 | Router idempotent theo route/eventID, một consumer rõ | Push same ID hai lần và Back |

### 19.4. Học cách phân biệt lỗi layout với lỗi hành vi

F1 có vẻ là vấn đề layout nhưng thực chất cũng là lỗi **task completion**. F3 xuất hiện khi resize nhưng nguyên nhân sâu có thể là **state được sở hữu bên trong panel bị dựng lại**. F8 xuất hiện sau background nhưng không phải do layout — nó là lỗi effect được tiêu thụ nhiều lần.

Đánh giá tốt không dừng ở “fix cho vừa màn hình”, mà truy nguyên cơ chế để tránh lỗi quay lại ở kích thước khác.

## 20. Bài tập thực hành: kiểm định nhất quán Android/iOS

### 20.1. Đề bài

Hãy đóng vai nhóm đánh giá chất lượng app **FieldNotes**. Dùng tình huống F1–F8 ở mục 19 và rubric ở mục 16. Không cần có thiết bị thật để lập kế hoạch; nếu thực sự chạy app, hãy điền observed/evidence thay vì coi triệu chứng giả định là kết quả thực nghiệm.

Yêu cầu:

1. Viết **ba product invariants** của luồng Tạo/Sửa/Lưu phiếu không thay đổi giữa Android/iOS.
2. Nêu **ba hành vi native được phép khác nhau** và lý do.
3. Chọn một thiết bị/viewport compact và một expanded cho mỗi OS; bổ sung font lớn và screen reader.
4. Phân loại F1–F8 theo nhóm lỗi, severity và release gate.
5. Với F3, thiết kế state ownership và route ID để layout wide/compact không làm mất selection.
6. Với F6, mô tả state machine từ lưu cục bộ tới server confirmation.
7. Với F4/F5, thiết kế chuỗi thao tác TalkBack và VoiceOver có kỳ vọng cụ thể.
8. Lập **ít nhất tám test cases**, trong đó bắt buộc có keyboard, Back, resize, permission, offline, accessibility, locale và khôi phục sau background.
9. Dùng điểm giả định mục 16 tính điểm tổng và giải thích vì sao kết quả **không đủ để kết luận release**.
10. Viết báo cáo triage ngắn: blocker, owner, cách sửa và retest.

### 20.2. Gợi ý tự đối chiếu

**Ba invariants ví dụ:**

~~~text
Invariant 1:
  Khi UI báo "Đã lưu trên thiết bị",
  dữ liệu phải đã được commit bền vững.

Invariant 2:
  Khi UI báo "Đã đồng bộ",
  server đã xác nhận và repository đã ghi nhận kết quả.

Invariant 3:
  Mọi bố cục đều phải mở/điều hướng theo đúng phiếu ID
  và không làm mất nháp ngoài chính sách đã công bố.
~~~

**Ba khác biệt native hợp lệ ví dụ:** Android dùng system Back/Navigation graph, iOS dùng NavigationStack/back gesture; Android dùng Snackbar còn iOS dùng inline/banner feedback thích hợp; Android tablet dùng rail còn iPad dùng sidebar. Những khác biệt này chỉ được chấp nhận khi người dùng vẫn hiểu hành động và hoàn thành cùng mục tiêu.

**Phân nhóm F1–F8:**

~~~text
F1: Adaptive layout + keyboard + accessibility, có thể blocker.
F2: Native navigation/back, major hoặc critical theo hậu quả.
F3: State ownership khi resize, major/critical nếu sửa nhầm phiếu.
F4: TalkBack semantics, có thể blocker ở tác vụ thiết yếu.
F5: VoiceOver focus/action, có thể blocker.
F6: Business consistency, blocker.
F7: Color/semantics/dark mode, cần kiểm ngữ nghĩa và contrast.
F8: Lifecycle/navigation event duplicate, major/critical.
~~~

**State ownership của F3:** selectedItemID nằm ở state holder/route owner, không nằm duy nhất trong một panel con có thể bị thay thế. Khi cửa sổ co lại, UI đọc lại selectedItemID và dựng detail theo ID. Dữ liệu nháp được quản lý bởi repository/autosave, không dựa vào instance View còn sống.

**Sửa F6:** giao diện chỉ hiển thị synced khi nhận xác nhận đáng tin cậy từ server. Khi offline, trạng thái là savedLocally/pending; retry dựa trên operationID/idempotency key, không tạo thao tác nghiệp vụ trùng.

**Tính điểm:** 20 + 11,25 + 11,25 + 10 + 7,5 + 10 + 7,5 = **77,5/100**. Nhưng có F6 và có thể F1/F4/F5 là blockers nên vẫn **CHƯA PHÁT HÀNH** cho tới khi sửa, retest và có bằng chứng.

**Tám test tối thiểu:** compact + keyboard; system Back; wide→compact→wide; permission denied; offline save + pending sync; TalkBack; VoiceOver; background→active notification; có thể thêm RTL, locale dài và dark mode.

### 20.3. Tiêu chí nộp bài

Một bài làm đạt nếu có:

- Invariants tách biệt với phong cách nền tảng.
- Ma trận đủ Android/iOS, compact/expanded và accessibility.
- Severity có lý do dựa trên hậu quả, không dựa chỉ vào mức độ đẹp.
- Tối thiểu tám test có **steps, expected, observed dự kiến và loại bằng chứng**.
- Rubric tính đúng và biết áp dụng release gates.
- Khuyến nghị sửa gắn với **nguyên nhân thật**, không đề nghị tắt tính năng người dùng cần.
- Xử lý đúng lời hứa lưu cục bộ, outbox và server confirmation.
- Phương án retest minh bạch, không tự tuyên bố PASS khi chưa chạy.

## 21. Checklist đánh giá trước khi phát hành

### 21.1. Consistency và adaptive behavior

- [ ] Mọi màn hình cốt lõi giữ cùng tên gọi, dữ liệu và ý nghĩa hành động giữa OS.
- [ ] Giao diện compact/expanded dùng được theo không gian cửa sổ hiện tại.
- [ ] Thay đổi window size/posture không mất selectedItemID hoặc nháp đã lưu.
- [ ] Màn hình tablet không đơn giản kéo giãn UI điện thoại khi luồng tác vụ cần bố cục tốt hơn.
- [ ] Các hành động quan trọng có thể khám phá được ở một và hai cột.
- [ ] Không có state UI/route trùng do thay đổi layout hoặc lifecycle.

### 21.2. Native interaction và system integration

- [ ] Back, Up, dismiss, modal, tab và deep link theo ngữ nghĩa từng OS.
- [ ] Gesture/navigation hệ thống hoạt động, không bị custom UI chặn vô lý.
- [ ] Safe area/insets/keyboard không che nội dung hoặc nút thiết yếu.
- [ ] Permission và system pickers có fallback đúng khi bị từ chối.
- [ ] Đã kiểm phone/tablet/multi-window/foldable nếu thuộc phạm vi hỗ trợ.
- [ ] Bàn phím vật lý/trackpad có đường focus và thao tác phù hợp.
- [ ] Motion và haptics không phải nguồn duy nhất báo kết quả.

### 21.3. Accessibility và localization

- [ ] TalkBack và VoiceOver hoàn thành được luồng tạo/sửa/lưu phiếu.
- [ ] Button icon có accessible name, role và action.
- [ ] Focus order/heading/nhóm nội dung đúng ở một và hai cột.
- [ ] Dynamic Type/font scaling lớn không làm mất thông tin hoặc vùng chạm.
- [ ] Trạng thái được diễn đạt bằng text/semantics, không chỉ bằng màu.
- [ ] Dark mode và tăng tương phản được kiểm trên màn hình thực.
- [ ] Chuỗi dài, ngày/số, RTL và direction được xử lý theo locale hỗ trợ.
- [ ] Lỗi validation và kết quả Save có thể được assistive tech nhận biết.

### 21.4. Dữ liệu, reliability và báo cáo

- [ ] UI chỉ báo SavedLocally sau commit, Synced sau server confirmation.
- [ ] Nháp/outbox không phụ thuộc View đang hiển thị hoặc process sống mãi.
- [ ] App phục hồi an toàn sau background/process death và quyền thay đổi.
- [ ] Account/route/deep link không làm lộ dữ liệu không được phép.
- [ ] Có rubric, severity, release gates, test matrix và owner từng lỗi.
- [ ] Mọi kết luận PASS có evidence thực tế và ghi phiên bản thiết bị/OS/build.
- [ ] Lỗi blocker được sửa và retest trước khi ra quyết định release.
- [ ] Không lạm dụng dữ liệu cá nhân trong logs, screenshot hoặc bản ghi test.

**Kết luận:** đánh giá tính nhất quán giữa **giao diện thích ứng và trải nghiệm native** không phải cuộc thi xem hai screenshot Android/iOS giống nhau đến đâu. Đó là quá trình chứng minh rằng **cùng một tác vụ vẫn đúng về ý nghĩa, dữ liệu, bảo mật và khả năng tiếp cận khi điều kiện màn hình, input và vòng đời thay đổi**, đồng thời giao diện tương tác phù hợp với mỗi hệ điều hành. Khi có ma trận test, rubric, release gates và bằng chứng tái hiện, nhóm có thể phân biệt **khác biệt native có chủ đích** với **lỗi sản phẩm** và phát hành một trải nghiệm thực sự đáng tin cậy.
