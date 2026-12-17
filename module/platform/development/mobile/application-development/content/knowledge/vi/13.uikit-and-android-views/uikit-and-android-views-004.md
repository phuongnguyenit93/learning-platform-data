# Thiết kế giao diện UIKit với view, view controller và Auto Layout

## Mục tiêu và bối cảnh

SwiftUI là lựa chọn phổ biến khi xây giao diện iOS mới, nhưng nhiều ứng dụng đang vận hành vẫn sử dụng **UIKit**: màn hình `UIViewController`, `UITableView`, `UICollectionView`, những biểu mẫu storyboard hoặc SDK đối tác trả về một controller có sẵn. Ngay cả ứng dụng SwiftUI cũng có lúc cần bọc một thành phần UIKit. Vì vậy, hiểu cách **view**, **view controller** và **Auto Layout** phối hợp là năng lực nền tảng của lập trình viên iOS, không chỉ là kỹ thuật bảo trì mã cũ.

Bài thuộc chương **UIKit và Android Views** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm trực tiếp là **thiết kế màn hình UIKit trên iOS**. Android View system có các khái niệm tương tự về cây giao diện và thích ứng kích thước, nhưng **không dùng `UIViewController` hay Auto Layout của Apple**.

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của `UIView`, `UIViewController`, `UIWindow`, navigation controller và scene.
- Xây dựng cây view bằng Swift hoặc Interface Builder, tổ chức code hiển thị và xử lý sự kiện hợp lý.
- Viết ràng buộc Auto Layout với anchors, safe area, layout margins, `UIStackView` và scroll view.
- Giải thích kích thước nội tại, content hugging, compression resistance, ưu tiên và hai lỗi **ambiguous** / **unsatisfiable** constraints.
- Thiết kế biểu mẫu hoạt động với Dynamic Type, nội dung dài, bản địa hóa, bàn phím, VoiceOver và các kích thước thiết bị.
- Quản lý vòng đời, tác vụ bất đồng bộ, quyền camera và tài nguyên UI mà không phụ thuộc vào một controller sống mãi.
- Tách giao diện khỏi use case và repository để đảm bảo phiếu lưu ngoại tuyến không bị mất khi màn hình đóng.
- Kiểm thử bố cục, tương tác, thay đổi cấu hình, giao diện đa cửa sổ và build phát hành.

## 1. Ba thành phần cốt lõi: view, controller và layout

### 1.1. `UIView`: biểu diễn và tương tác trực tiếp

`UIView` là nền tảng cho phần lớn giao diện UIKit. Một view có thể:

- Hiển thị nội dung qua các subclass như `UILabel`, `UIImageView`, `UITextField`, `UIButton`.
- Chứa view con trong cây `subviews` để cấu thành màn hình.
- Tham gia hệ thống layout, vẽ nội dung và nhận các tương tác phù hợp.
- Có `frame`, `bounds`, `center`, `transform`, các anchors và một tập constraints.
- Cung cấp thông tin accessibility để người dùng sử dụng VoiceOver hoặc công cụ hỗ trợ.

**View không phải dữ liệu nghiệp vụ.** Một `UILabel` đang hiện “Đã lưu” không chứng minh dữ liệu đã được ghi vào cơ sở dữ liệu; nó chỉ biểu diễn kết quả do tầng ứng dụng cung cấp.

### 1.2. `UIViewController`: điều phối một vùng giao diện

`UIViewController` quản lý một view gốc (`view`), các view con, trạng thái màn hình, hành động và điểm nối với vòng đời. Controller thường chịu trách nhiệm:

- Tạo/cấu hình view và constraints hoặc kết nối storyboard.
- Nhận sự kiện từ các control và chuyển thành ý định nghiệp vụ.
- Quan sát state, render loading/error/content và điều hướng thông qua hệ thống navigation.
- Điều phối tài nguyên chỉ cần khi màn hình được sử dụng.
- Quản lý keyboard, presentation và những thay đổi giao diện theo kích thước.

Controller **không nên** đồng thời là HTTP client, database, bộ kiểm tra mọi quy tắc nghiệp vụ và hệ thống lập lịch đồng bộ. Trong sản phẩm thực tế, có thể dùng ViewModel/presenter và use case để hạn chế trách nhiệm.

### 1.3. Auto Layout: quy tắc hình học thay vì tọa độ cứng

**Auto Layout** là hệ thống giải ràng buộc vị trí và kích thước view. Thay vì nói “nút Lưu luôn ở `y = 620`”, ta nói:

- Mép trái/phải của nút thẳng với vùng nội dung an toàn.
- Nút nằm dưới trường số lượng một khoảng cố định.
- Nút có chiều cao tối thiểu hợp lý.
- Nội dung có thể mở rộng và cuộn khi màn hình nhỏ hoặc chữ lớn.

Auto Layout tìm một bố cục thỏa các quan hệ đó trong không gian có sẵn. **Constraints không phải animation và không phải database schema**; chúng chỉ mô tả hình học giao diện.

### 1.4. Sơ đồ quan hệ

```mermaid
flowchart TD
    SCENE["UIWindowScene: một phiên cửa sổ"] --> WIN["UIWindow"]
    WIN --> ROOT["Root UIViewController"]
    ROOT --> NAV["UINavigationController nếu có"]
    NAV --> FORM["InventoryEditorViewController"]
    FORM --> VIEW["Root UIView"]
    VIEW --> SCROLL["UIScrollView"]
    SCROLL --> STACK["UIStackView"]
    STACK --> LABEL["UILabel"]
    STACK --> INPUT["UITextField / UITextField"]
    STACK --> BUTTON["UIButton"]
    VIEW -. "Auto Layout constraints" .-> STACK
    FORM --> VM["ViewModel / use case"]
    VM --> REPO["Repository và dữ liệu bền vững"]
```

Đây là một **cấu trúc minh họa**, không phải mọi dự án đều có đồng thời một root controller và navigation controller theo đúng vị trí đó. Nếu dùng navigation controller làm root, controller biểu mẫu là child của navigation stack. Một ứng dụng SwiftUI có thể nhúng UIViewController qua `UIViewControllerRepresentable` thay vì dùng một UIWindow root UIKit thuần.

## 2. Cây view và hệ tọa độ trong UIKit

### 2.1. Superview, subview, frame và bounds

Một `UIView` thường nằm trong một `superview`. Các view con được thêm qua `addSubview(_:)`; thứ tự có thể ảnh hưởng thứ tự vẽ và hit testing.

| Thuộc tính | Ý nghĩa thực tế | Điểm dễ nhầm |
|---|---|---|
| `frame` | Hình chữ nhật của view trong hệ tọa độ **superview**, trừ các trường hợp transform phức tạp | Không phải luôn là kích thước nội dung |
| `bounds` | Hệ tọa độ bên trong view, thường bắt đầu ở `(0,0)` | Có thể khác kích thước trực quan khi transform |
| `center` | Tâm view trong hệ tọa độ superview | Không có nghĩa nằm giữa toàn màn hình |
| `safeAreaInsets` | Khoảng inset giúp nội dung tránh những vùng bị che hoặc dành cho giao diện hệ thống | Có thể thay đổi theo container và lifecycle |
| `layoutMargins` | Khoảng lề nội dung của view | Không đồng nghĩa safe area; có thể kết hợp với safe area |
| `subviews` | Danh sách view con trực tiếp | View con chưa chắc tham gia Auto Layout nếu dùng frame thủ công |

Ví dụ một cấu trúc đơn giản:

```swift
import UIKit

let container = UIView()
let titleLabel = UILabel()
titleLabel.text = "Phiếu kiểm kê"

container.addSubview(titleLabel)
```

Đoạn này **chỉ tạo cây view**, chưa đủ constraints hoặc frame để xác định vị trí. `addSubview` không tự cho label một bố cục đúng theo ý định.

### 2.2. Hệ tọa độ cần hiểu khi định vị tương tác

Khi cần định vị popover, chuyển tọa độ chạm hoặc ghép view, UIKit cung cấp các API như `convert(_:to:)` và `convert(_:from:)`. Không so trực tiếp `frame.origin` của hai view ở **hai superview khác nhau** rồi nghĩ chúng thuộc cùng không gian.

Một view có `transform` cũng có thể làm `frame` trở thành hình chữ nhật bao quanh, không diễn tả chính xác local geometry để bố trí con. Khi dùng Auto Layout, thường ưu tiên ràng buộc anchors và `bounds` phù hợp với layout thay vì tự điều chỉnh frame sau mỗi render.

## 3. Xây dựng UIKit bằng mã hay Interface Builder?

UIKit hỗ trợ nhiều cách tạo giao diện. Hai cách thường gặp là **programmatic UI** và **storyboard/XIB**.

| Tiêu chí | Swift code + Auto Layout | Storyboard/XIB |
|---|---|---|
| Cấu trúc UI | View và constraints được viết rõ bằng Swift | View được cấu hình trong Interface Builder |
| Review thay đổi | Diff văn bản thường dễ đọc hơn | Có thể phát sinh diff XML khó đánh giá |
| Thiết kế trực quan | Cần chạy preview/simulator để quan sát | Có canvas để kéo-thả và chỉnh constraints |
| Tái sử dụng | Dễ trích xuất view/component bằng code | Dùng XIB, reusable view và embedded controllers |
| Lỗi kết nối | Sai constraints/logic trong code | Có thêm nguy cơ IBOutlet/IBAction hoặc identifier bị sai |
| Phù hợp | Nhóm muốn UI bằng code, cấu trúc modular | Dự án UIKit kế thừa và nhóm dùng Interface Builder |

**Không có lựa chọn luôn tốt hơn.** Một dự án cũ đang có storyboard ổn định không nhất thiết phải viết lại bằng code. Một dự án mới có yêu cầu review thay đổi UI chặt chẽ có thể ưu tiên code. Cả hai cùng sử dụng Auto Layout và cần kiểm thử trên thiết bị thực tế.

### 3.1. Kết nối storyboard vào controller

Trong storyboard, một `UIViewController` có thể chứa các control với constraint được tạo bằng Interface Builder. Controller truy cập view thông qua `IBOutlet` và nhận tương tác qua `IBAction`:

```swift
import UIKit

final class LegacyEntryViewController: UIViewController {
    @IBOutlet private weak var codeField: UITextField!
    @IBOutlet private weak var statusLabel: UILabel!

    @IBAction private func validateTapped(_ sender: UIButton) {
        let code = codeField.text?.trimmingCharacters(
            in: .whitespacesAndNewlines
        ) ?? ""
        statusLabel.text = code.isEmpty
            ? "Hãy nhập mã hàng"
            : "Mã đã nhập: " + code
    }
}
```

Ví dụ này **chỉ kiểm tra nội dung nhập**, chưa lưu dữ liệu. Cần kết nối đúng IBOutlet/IBAction trong storyboard và thiết lập class/controller tương ứng. Nếu xóa outlet/method trong code nhưng storyboard còn tham chiếu, app có thể gặp lỗi lúc tải interface. Không dùng `statusLabel.text` làm bằng chứng dữ liệu đã commit.

### 3.2. Khởi tạo view controller đúng nguồn

Với màn hình programmatic:

```swift
let editor = InventoryEditorViewController(saveUseCase: saveUseCase)
navigationController?.pushViewController(editor, animated: true)
```

Với storyboard, phải khởi tạo đúng storyboard identifier và class được gắn trong Interface Builder, hoặc dùng initial view controller theo cấu hình. Không trộn `init(nibName:bundle:)` và `instantiateViewController` tùy tiện nếu controller có outlets yêu cầu storyboard.

## 4. Auto Layout: constraints, anchors và cách giải

### 4.1. Một constraint diễn tả quan hệ

Ví dụ:

```swift
titleLabel.translatesAutoresizingMaskIntoConstraints = false

NSLayoutConstraint.activate([
    titleLabel.leadingAnchor.constraint(
        equalTo: view.safeAreaLayoutGuide.leadingAnchor,
        constant: 20
    ),
    titleLabel.trailingAnchor.constraint(
        equalTo: view.safeAreaLayoutGuide.trailingAnchor,
        constant: -20
    ),
    titleLabel.topAnchor.constraint(
        equalTo: view.safeAreaLayoutGuide.topAnchor,
        constant: 24
    )
])
```

Đoạn trên đặt **ba quan hệ vị trí** cho label; chiều cao có thể lấy từ intrinsic content size của `UILabel`. Giả định `titleLabel` đã được thêm vào `view`, cả hai tồn tại và constraint được kích hoạt trong controller. `translatesAutoresizingMaskIntoConstraints = false` ngăn autoresizing mask của view được tự dịch thành constraints gây xung đột khi layout được quản lý bằng anchors.

### 4.2. Các anchors thường dùng

| Anchor | Mục đích | Ví dụ |
|---|---|---|
| `leadingAnchor` / `trailingAnchor` | Căn theo hướng đọc; thuận với RTL | Khoảng lề của nội dung |
| `leftAnchor` / `rightAnchor` | Cạnh vật lý trái/phải | Chỉ dùng khi UI thật sự cần vị trí vật lý |
| `topAnchor` / `bottomAnchor` | Khoảng cách theo chiều dọc | Trường dưới tiêu đề |
| `centerXAnchor` / `centerYAnchor` | Căn giữa theo một container | Biểu tượng/trạng thái rỗng |
| `widthAnchor` / `heightAnchor` | Kích thước hoặc quan hệ kích thước | Nút tối thiểu 44pt, ảnh tỉ lệ khung |
| `firstBaselineAnchor` / `lastBaselineAnchor` | Căn theo đường cơ sở chữ | Nhãn và giá trị ở cùng một hàng |

Đừng coi `leading` luôn là mép trái: với giao diện ngôn ngữ viết từ phải sang trái, leading/trailing phản ánh hướng ngôn ngữ theo semantics của UIKit. Khi đưa icon hoặc số vào giao diện RTL, kiểm tra cả thứ tự biểu tượng và thứ tự đọc của VoiceOver.

### 4.3. Quan hệ bằng nhau, tối thiểu và tối đa

```swift
let minHeight = saveButton.heightAnchor.constraint(
    greaterThanOrEqualToConstant: 44
)
let maxWidth = contentView.widthAnchor.constraint(
    lessThanOrEqualToConstant: 680
)
let equalWidth = codeField.widthAnchor.constraint(
    equalTo: quantityField.widthAnchor
)
```

Ba constraint này chỉ là **ví dụ quan hệ riêng lẻ**, phải được đặt trong một cây view có bố cục đầy đủ và không mâu thuẫn. `greaterThanOrEqualTo` và `lessThanOrEqualTo` giúp layout thích ứng khi chữ lớn hoặc cửa sổ nhỏ; nếu đồng thời ép một giá trị cố định mâu thuẫn, Auto Layout sẽ không thỏa tất cả yêu cầu.

### 4.4. Required và optional priorities

Constraints có `priority`. Mức `.required` tương ứng 1000; priority thấp hơn có thể được engine nhường nếu không thể thỏa mọi mong muốn. Quy tắc:

- **Required** cho điều kiện thật sự bất biến và khả thi.
- **High/low** cho nguyện vọng có thể nhường, ví dụ giới hạn chiều rộng lý tưởng.
- Không đặt mọi constraint thành required để “chắc chắn”, vì một màn hình nhỏ hoặc Dynamic Type lớn có thể khiến chúng không thể đồng thời thỏa.
- Nếu có ràng buộc cả chiều ngang lẫn chiều dọc, cần đảm bảo mỗi view có đủ thông tin về vị trí và kích thước theo mục đích.

```swift
let preferredWidth = contentView.widthAnchor.constraint(
    equalToConstant: 560
)
preferredWidth.priority = UILayoutPriority(750)
preferredWidth.isActive = true
```

Đây là **kích thước ưu tiên**, không phải cam kết view luôn rộng 560pt. Nếu container không đủ chỗ, engine có thể nhường ràng buộc này theo tập các constraints còn lại. Với biểu mẫu thích ứng, thường tốt hơn là để chiều rộng bám container và giới hạn **tối đa** khi iPad rất rộng, thay vì ép preferredWidth khi không cần.

## 5. Intrinsic content size, hugging và compression resistance

### 5.1. Vì sao UILabel tự biết mình cao bao nhiêu?

Một số UIKit controls có **intrinsic content size**: kích thước nội tại được đề xuất dựa trên nội dung, font, ảnh hoặc trạng thái. Ví dụ `UILabel` có thể tính kích thước cho văn bản và font hiện tại. Điều này giúp không cần ghi cứng `height = 24` cho mọi nhãn.

Tuy nhiên, để label nhiều dòng tính chiều cao, cần ràng buộc chiều rộng hợp lý và cấu hình:

```swift
statusLabel.numberOfLines = 0
statusLabel.font = .preferredFont(forTextStyle: .body)
statusLabel.adjustsFontForContentSizeCategory = true
```

`numberOfLines = 0` cho phép xuống dòng không giới hạn trong không gian có sẵn; **không** tự đảm bảo view đã có chiều rộng hoặc được đặt đúng trong Auto Layout.

### 5.2. Hugging: ít muốn bị kéo giãn

`contentHuggingPriority` mô tả mức một view **chống bị kéo lớn hơn** intrinsic content size. Một label có nội dung ngắn thường nên giữ chiều rộng theo nội dung, còn một text field cạnh nó nên mở rộng chiếm phần còn lại:

```swift
label.setContentHuggingPriority(.defaultHigh, for: .horizontal)
textField.setContentHuggingPriority(.defaultLow, for: .horizontal)
```

Đoạn này phải đi cùng constraints định nghĩa quan hệ giữa label, text field và container. Nếu không có constraints xác định trục ngang, chỉ chỉnh hugging không đủ để bố trí hoàn chỉnh.

### 5.3. Compression resistance: ít muốn bị ép nhỏ

`contentCompressionResistancePriority` biểu thị mức view **chống nhỏ hơn** intrinsic content size. Một nhãn mô tả có thể cần được ưu tiên không bị cắt, trong khi nội dung phụ có thể thu gọn. Nhưng nếu mọi control giữ priority quá cao trong không gian hẹp, layout có thể xung đột hoặc cắt nội dung ngoài ý muốn.

```swift
titleLabel.setContentCompressionResistancePriority(
    .defaultHigh,
    for: .vertical
)
```

Ưu tiên không thay thế việc thiết kế cho nội dung thực: đôi khi phải chuyển từ layout ngang sang dọc, cho phép cuộn hoặc đổi cấu trúc khi kích thước không đủ.

### 5.4. Một ví dụ về xung đột thực tế

Một hàng gồm `UILabel` “Mã phiếu kiểm kê” và `UITextField` có chiều rộng 240pt, cùng hai lề 24pt trên màn hình nhỏ. Nếu ép cả nhãn và field rộng cố định với priority 1000, có thể không đủ chỗ. Hướng xử lý:

1. Thử cho text field **co/mở theo không gian** còn lại.
2. Cho label xuống dòng nếu ngữ nghĩa cho phép.
3. Chuyển sang **layout dọc** khi cửa sổ hẹp hoặc Dynamic Type tăng.
4. Nếu có thể cuộn, để chiều cao nội dung tăng hợp lý.
5. Dùng ưu tiên để nhường **nguyện vọng**, không nhường yêu cầu về khả năng tương tác.

## 6. Safe area, layout margins và vùng hiển thị

### 6.1. Safe area tránh những gì?

Safe area của view phản ánh vùng có thể được che bởi thanh hệ thống, home indicator và một số yếu tố container. Trong UIKit hiện đại, đặt nội dung tương tác quan trọng tương đối với `view.safeAreaLayoutGuide` thay vì mặc định từ mép toàn màn hình.

```swift
NSLayoutConstraint.activate([
    saveButton.leadingAnchor.constraint(
        equalTo: view.safeAreaLayoutGuide.leadingAnchor,
        constant: 20
    ),
    saveButton.trailingAnchor.constraint(
        equalTo: view.safeAreaLayoutGuide.trailingAnchor,
        constant: -20
    ),
    saveButton.bottomAnchor.constraint(
        lessThanOrEqualTo: view.safeAreaLayoutGuide.bottomAnchor,
        constant: -16
    )
])
```

Các constraint này minh họa ý tưởng **không để nút vượt vùng an toàn**, chưa xác định vị trí dọc chính xác khi thiếu những quan hệ với nội dung phía trên. Dùng `bottomAnchor.constraint(equalTo:)` khi muốn ghim cố định, nhưng phải xét bàn phím và Dynamic Type để tránh che khuất hoặc xung đột.

### 6.2. Safe area khác layout margins

`safeAreaLayoutGuide` nói về **vùng có thể hiển thị hợp lý**. `layoutMarginsGuide` tạo **khoảng lề nội dung có chủ đích** bên trong một view. Có thể sử dụng cả hai: scroll view bám safe area; bên trong, stack của form bám layout margins để tạo khoảng trắng dễ đọc.

Trên iPad, nội dung quá rộng khó đọc. Có thể đặt một khung nội dung với `widthAnchor.lessThanOrEqualToConstant(680)` và căn giữa trong vùng scroll, đồng thời dùng `leading/trailing >=` để giữ lề khi màn hình hẹp.

### 6.3. Khi nào không bám hoàn toàn safe area?

Ảnh nền, nền màu hoặc nội dung immersive có thể kéo tới mép toàn màn hình, trong khi **control tương tác và thông tin quan trọng** vẫn cần vùng an toàn. Đừng cố thêm safe-area constraint cho mọi phần tử một cách cơ học; mục tiêu là **giao diện không bị che, vẫn dễ thao tác và nhất quán với hệ thống**.

## 7. UIStackView: dựng biểu mẫu theo nội dung

`UIStackView` giúp quản lý một hàng hoặc cột các `arrangedSubviews`. Nó thường giảm số constraint phải viết tay khi thiết kế form.

```swift
let formStack = UIStackView()
formStack.axis = .vertical
formStack.spacing = 16
formStack.alignment = .fill
formStack.distribution = .fill
formStack.addArrangedSubview(titleLabel)
formStack.addArrangedSubview(codeField)
formStack.addArrangedSubview(quantityField)
formStack.addArrangedSubview(saveButton)
```

Đoạn mã giả định các control đã được tạo và cấu hình. `UIStackView` **là một view container**, không phải bảng cuộn hay một cơ chế danh sách tái sử dụng hàng. Với dữ liệu có hàng nghìn phần tử, nên cân nhắc `UITableView` hoặc `UICollectionView` thay vì thêm hàng nghìn arranged subviews.

### 7.1. `axis`, `alignment`, `distribution` và `spacing`

| Thuộc tính | Vai trò | Tình huống |
|---|---|---|
| `axis` | Trục sắp xếp ngang/dọc | Biểu mẫu thường `.vertical` |
| `alignment` | Căn các view theo trục vuông góc | `.fill` cho trường nhập full-width |
| `distribution` | Cách chia không gian dọc trục | `.fill` tôn trọng kích thước nội tại; lựa chọn khác theo yêu cầu |
| `spacing` | Khoảng cách mặc định | 12–20pt thường dễ đọc tùy thiết kế |
| `setCustomSpacing(_:after:)` | Khoảng cách đặc biệt sau một view | Tách nhóm điều khiển |
| `isLayoutMarginsRelativeArrangement` | Sắp xếp theo margins của stack khi phù hợp | Cần hiểu bố cục cha để tránh cộng lề hai lần |

Khi ẩn `arrangedSubview` bằng `isHidden = true`, stack view có thể điều chỉnh layout theo thành phần đang hiển thị. Nhưng **không coi ẩn view là xóa đối tượng**; nếu view giữ timer, request, listener thì còn phải có chính sách hủy riêng.

### 7.2. Khi stack view chưa đủ

Một màn hình lớn có nhiều vùng phức tạp có thể cần kết hợp stack views với constraints trực tiếp. Nếu muốn một nút cố định cuối màn hình và nội dung trên cuộn độc lập, không nhét tất cả vào cùng stack rồi kỳ vọng nút luôn cố định. Tách **vùng cuộn** và **vùng hành động cố định**, sau đó ràng buộc đúng với safe area/keyboard.

## 8. Xây dựng màn hình UIKit thực tế bằng code

Ví dụ xuyên suốt: ứng dụng **Kiểm Kê Nhanh** có màn hình nhập mã hàng và số lượng, hiển thị trạng thái lưu trên thiết bị. Người dùng có thể mất mạng nhưng vẫn cần lưu phiếu cục bộ.

### 8.1. Hợp đồng nghiệp vụ độc lập UIKit

```swift
import Foundation

struct InventoryDraft: Sendable {
    let code: String
    let quantity: Int
}

enum InventorySaveFailure: Error {
    case storageUnavailable
    case unknown
}

protocol InventoryDraftSaving: Sendable {
    // Chỉ trả thành công sau khi DB đã commit phiếu và outbox.
    func saveLocally(_ draft: InventoryDraft) async throws -> UUID
}
```

`InventoryDraftSaving` là interface do ứng dụng sở hữu; implementation có thể ghi SwiftData/Core Data/SQLite theo transaction. `UUID` là ID của phiếu đã lưu, **không phải** xác nhận server đã đồng bộ. Phần kiểm tra trường nhập ở UI chỉ để phản hồi sớm; use case vẫn phải xác thực giá trị hợp lệ trước khi commit.

### 8.2. Toàn bộ controller programmatic

```swift
import UIKit

@MainActor
final class InventoryEditorViewController: UIViewController {
    private let saveUseCase: any InventoryDraftSaving

    private let scrollView = UIScrollView()
    private let contentView = UIView()
    private let formStack = UIStackView()
    private let headingLabel = UILabel()
    private let codeField = UITextField()
    private let quantityField = UITextField()
    private let saveButton = UIButton(type: .system)
    private let statusLabel = UILabel()

    init(saveUseCase: any InventoryDraftSaving) {
        self.saveUseCase = saveUseCase
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Sử dụng init(saveUseCase:) cho màn hình này")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Tạo phiếu"
        view.backgroundColor = .systemBackground
        configureControls()
        installHierarchy()
        installConstraints()
        saveButton.addTarget(
            self,
            action: #selector(saveTapped),
            for: .touchUpInside
        )
    }

    private func configureControls() {
        headingLabel.text = "Phiếu kiểm kê"
        headingLabel.font = .preferredFont(forTextStyle: .title2)
        headingLabel.adjustsFontForContentSizeCategory = true
        headingLabel.numberOfLines = 0

        codeField.placeholder = "Mã hàng"
        codeField.borderStyle = .roundedRect
        codeField.autocorrectionType = .no
        codeField.accessibilityLabel = "Mã hàng"

        quantityField.placeholder = "Số lượng"
        quantityField.borderStyle = .roundedRect
        quantityField.keyboardType = .numberPad
        quantityField.accessibilityLabel = "Số lượng"

        saveButton.setTitle("Lưu phiếu", for: .normal)
        saveButton.accessibilityIdentifier = "saveInventoryButton"
        statusLabel.font = .preferredFont(forTextStyle: .body)
        statusLabel.adjustsFontForContentSizeCategory = true
        statusLabel.numberOfLines = 0
        statusLabel.accessibilityIdentifier = "saveStatusLabel"

        formStack.axis = .vertical
        formStack.spacing = 16
        formStack.alignment = .fill
        formStack.distribution = .fill
        scrollView.keyboardDismissMode = .interactive
        contentView.directionalLayoutMargins = .init(
            top: 24, leading: 20, bottom: 24, trailing: 20
        )
    }

    private func installHierarchy() {
        view.addSubview(scrollView)
        scrollView.addSubview(contentView)
        contentView.addSubview(formStack)

        [headingLabel, codeField, quantityField,
         saveButton, statusLabel].forEach {
            formStack.addArrangedSubview($0)
        }

        [scrollView, contentView, formStack].forEach {
            $0.translatesAutoresizingMaskIntoConstraints = false
        }
    }

    private func installConstraints() {
        NSLayoutConstraint.activate([
            scrollView.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor
            ),
            scrollView.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor
            ),
            scrollView.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor
            ),
            scrollView.bottomAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.bottomAnchor
            ),

            contentView.topAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.topAnchor
            ),
            contentView.leadingAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.leadingAnchor
            ),
            contentView.trailingAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.trailingAnchor
            ),
            contentView.bottomAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.bottomAnchor
            ),
            contentView.widthAnchor.constraint(
                equalTo: scrollView.frameLayoutGuide.widthAnchor
            ),

            formStack.topAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.topAnchor
            ),
            formStack.leadingAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.leadingAnchor
            ),
            formStack.trailingAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.trailingAnchor
            ),
            formStack.bottomAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.bottomAnchor
            ),
            saveButton.heightAnchor.constraint(
                greaterThanOrEqualToConstant: 44
            )
        ])
    }

    @objc private func saveTapped() {
        let code = (codeField.text ?? "").trimmingCharacters(
            in: .whitespacesAndNewlines
        )
        let quantity = Int(quantityField.text ?? "")
        guard !code.isEmpty, let quantity, quantity > 0 else {
            statusLabel.text = "Nhập mã hàng và số lượng hợp lệ"
            return
        }

        saveButton.isEnabled = false
        statusLabel.text = "Đang lưu trên thiết bị"
        let useCase = saveUseCase
        let draft = InventoryDraft(code: code, quantity: quantity)

        Task { [weak self] in
            do {
                _ = try await useCase.saveLocally(draft)
                guard let self else { return }
                self.saveButton.isEnabled = true
                if self.isViewLoaded && self.view.window != nil {
                    self.statusLabel.text =
                        "Đã lưu trên thiết bị — Chờ đồng bộ"
                }
            } catch {
                guard let self else { return }
                self.saveButton.isEnabled = true
                if self.isViewLoaded && self.view.window != nil {
                    self.statusLabel.text =
                        "Chưa lưu được trên thiết bị"
                }
            }
        }
    }
}
```

Ví dụ cho thấy **cấu trúc controller, constraints và đường gọi use case**. `InventoryDraftSaving` phải có implementation/DI, và ứng dụng thật cần tách thông điệp ra tài nguyên `Localizable.strings`. `Task` được tạo thủ công sau nút Lưu **không phải cơ chế chạy bền vững sau process death**. Thiết kế đúng yêu cầu `saveLocally` commit database/outbox; nếu tiến trình bị chấm dứt giữa thao tác, phải đọc lại trạng thái và xử lý giao dịch chưa hoàn tất theo hợp đồng storage.

**Một số giới hạn chủ đích của ví dụ:**

- Controller thực hành chưa có `UIActivityIndicatorView`, focus/error riêng từng field, thông báo accessibility đầy đủ hay keyboard avoidance; các mục sau giải quyết các vấn đề này.
- `Task` cập nhật UI trên main actor do ngữ cảnh tạo từ controller UIKit; implementation lưu trữ phải thực hiện I/O không chặn main và tuân thủ concurrency. Nếu dùng SDK callback từ background queue, chuyển kết quả vào main actor trước khi sửa UIKit.
- `weak self` ngăn một Task giữ controller lâu không cần thiết, nhưng không tự hủy I/O hoặc giải quyết việc bấm Lưu lặp sau khi màn hình đóng và mở mới. **Idempotency theo thao tác** phải được thiết kế ở use case/repository khi có nguy cơ gửi lặp.
- Không dùng raw `error.localizedDescription` làm nội dung lỗi cho người dùng, vì có thể có thông tin kỹ thuật hoặc nhạy cảm.

### 8.3. Vì sao scroll view có hai layout guides?

Hai guides của `UIScrollView` rất quan trọng:

- `contentLayoutGuide`: mô tả vùng nội dung có thể cuộn.
- `frameLayoutGuide`: mô tả kích thước viewport của scroll view.

Trong code, `contentView` được ghim bốn cạnh vào **contentLayoutGuide** và đặt chiều rộng bằng **frameLayoutGuide.width**. `formStack` được ràng buộc từ mép trên tới mép dưới của content view qua margins, nên Auto Layout xác định được **chiều cao nội dung**. Khi văn bản dài hoặc Dynamic Type lớn, content có thể cao hơn viewport và cuộn dọc.

**Lỗi phổ biến:** chỉ ghim top/leading/trailing của stack mà quên bottom; hệ thống không xác định được chiều cao toàn bộ nội dung. Hoặc ghim contentView bằng chiều cao bằng frameLayoutGuide với priority required trong khi nội dung cần dài hơn, khiến scroll không hoạt động đúng.

### 8.4. Tại sao không ghi cứng frame của các trường?

Với bố cục programmatic trên, chiều rộng của text field phụ thuộc scroll viewport, lề của content view và intrinsic layout của controls. Khi iPhone xoay, iPad chia cửa sổ, cỡ chữ lớn hoặc tên dịch dài, hệ thống tính layout mới mà không cần code `if screenWidth < 375` cho mọi thiết bị.

Auto Layout không tự đảm bảo kết quả đẹp trong mọi trường hợp: phải chọn **constraints có khả năng nhường, scroll hợp lý và giao diện phản ánh content**.

## 9. Bàn phím, focus và vùng cuộn của biểu mẫu

### 9.1. Một form đúng constraints vẫn có thể bị bàn phím che

Trong code trước, scroll view bám đáy safe area. Khi bàn phím hiện, một số trường hoặc nút ở thấp vẫn có thể bị che bởi bàn phím tùy cấu hình và hệ điều hành. Cần thiết kế keyboard avoidance.

Với iOS hỗ trợ `UIKeyboardLayoutGuide`, có thể thay **constraint đáy** của scroll view bằng quan hệ với keyboard layout guide:

```swift
// Dùng như phương án THAY THẾ constraint đáy đã cài,
// không kích hoạt đồng thời hai constraint đáy required mâu thuẫn.
let keyboardBottom = scrollView.bottomAnchor.constraint(
    equalTo: view.keyboardLayoutGuide.topAnchor
)
keyboardBottom.isActive = true
```

`keyboardLayoutGuide` có từ iOS 15; kiểm tra deployment target và hành vi với bàn phím rời/floating keyboard trên iPad. Nếu hỗ trợ iOS cũ hơn, có thể quan sát thông báo keyboard và điều chỉnh `contentInset`/`scrollIndicatorInsets` dựa trên giao nhau của keyboard frame sau khi chuyển hệ tọa độ; phải gỡ observer và không cộng dồn inset sai.

**Không bật thêm một constraint đáy required khi scroll view đã ghim vào safe area với required.** Thay hoặc điều chỉnh constraint hiện có để Auto Layout không phải phá ràng buộc.

### 9.2. Focus, Return và nhập số lượng

`UITextField` có `delegate` để điều phối Return, validation mềm và điều hướng giữa các trường. Khi số lượng dùng `.numberPad`, bàn phím số có thể **không có nút Done/Return**; cần nút hoàn thành riêng hoặc accessory toolbar khi thích hợp.

```swift
private func configureKeyboard() {
    codeField.returnKeyType = .next
    codeField.delegate = self

    quantityField.keyboardType = .numberPad
    quantityField.inputAccessoryView = makeDoneToolbar()
}
```

Đây là mảnh mã cần đặt trong controller có implement `UITextFieldDelegate` và helper `makeDoneToolbar()`; ví dụ không là file chạy độc lập. Một toolbar Done có thể gọi `view.endEditing(true)` và cần khả năng truy cập được. Không xem `keyboardType = .numberPad` là validation đáng tin cậy: dữ liệu paste, bàn phím phần cứng và nguồn ngoài vẫn có thể chứa ký tự không hợp lệ; use case phải kiểm tra kiểu và miền giá trị.

### 9.3. Tránh làm mất văn bản khi đổi layout

Khi cần đổi UI từ hai cột sang một cột, ưu tiên **cập nhật constraints** và giữ instance text field cùng state, thay vì xóa toàn bộ view rồi khởi tạo trường mới mỗi lần kích thước đổi. Nếu buộc rebuild view, phải định nghĩa cách giữ giá trị, focus, selection và trạng thái lỗi.

## 10. Adaptive layout: iPhone, iPad, xoay và nhiều cửa sổ

### 10.1. Không thiết kế theo một độ phân giải cố định

Một app UIKit có thể chạy trên nhiều cỡ iPhone, iPad, chế độ Split View/Stage Manager hoặc cửa sổ với kích thước thay đổi. Kích thước màn hình vật lý không phải lúc nào tương đương **kích thước thực có sẵn của view/controller**.

Nên xét:

- **Safe area** và thanh điều hướng của container.
- **Trait collections** như horizontal/vertical size class, content size category, display scale.
- Kích thước thực của vùng chứa, không chỉ `UIScreen.main.bounds`.
- Hướng đọc, số dòng văn bản, nội dung bản địa hóa.
- Bàn phím và các view hệ thống xuất hiện trong ứng dụng.

### 10.2. Thay cấu trúc layout theo kích thước thật

Ví dụ một hàng gồm nhãn và text field có thể hợp lý trên iPad rộng, nhưng nên chuyển dọc khi cửa sổ hẹp. `UIStackView.axis` có thể được thay đổi khi kích thước container thay đổi:

```swift
override func viewWillLayoutSubviews() {
    super.viewWillLayoutSubviews()
    let desiredAxis: NSLayoutConstraint.Axis =
        view.bounds.width < 520 ? .vertical : .horizontal

    if detailsStack.axis != desiredAxis {
        detailsStack.axis = desiredAxis
    }
}
```

Đây là **mảnh code** trong controller có `detailsStack` được tạo từ trước. `viewWillLayoutSubviews` có thể được gọi nhiều lần; chỉ thay cấu hình khi giá trị khác để tránh layout loop. Ngưỡng 520pt là **giả định thiết kế cần kiểm thử**, không phải quy tắc Apple. Trong ứng dụng thật, xem xét safe area, available width, Dynamic Type và nội dung cụ thể; đôi khi kết hợp size class với độ rộng thật tốt hơn một ngưỡng cố định.

### 10.3. Đừng khóa giao diện theo portrait khi không cần

Nếu nghiệp vụ hỗ trợ iPad, hãy kiểm tra màn hình ở cả dạng hẹp và rộng, cả các tình huống đa cửa sổ. Việc khóa orientation có thể giải quyết tạm một layout lỗi nhưng hạn chế sử dụng thực tế; không nên dùng như cách thay thế Auto Layout.

## 11. Dynamic Type, localization và accessibility

### 11.1. Dynamic Type là đầu vào thiết kế, không phải tùy chọn phụ

Người dùng có thể đặt cỡ chữ rất lớn trong Settings. Sử dụng:

```swift
titleLabel.font = .preferredFont(forTextStyle: .title2)
titleLabel.adjustsFontForContentSizeCategory = true
titleLabel.numberOfLines = 0

statusLabel.font = .preferredFont(forTextStyle: .body)
statusLabel.adjustsFontForContentSizeCategory = true
statusLabel.numberOfLines = 0
```

Tránh đặt chiều cao cố định cho nhãn chứa nhiều dòng. Với custom font, có thể cần `UIFontMetrics` và `adjustsFontForContentSizeCategory` theo cách tương thích để font thay đổi theo cỡ chữ hệ thống. Các nút và vùng bấm phải vẫn sử dụng được khi chữ lớn; **giao diện có thể cần cuộn** thay vì ép mọi phần vừa đúng một màn hình.

### 11.2. Chuỗi bản địa hóa và nội dung biến thiên

Đừng ghép các từ như “Đã lưu” + “phiếu” + “trong máy” theo trật tự cố định nếu dịch sang ngôn ngữ khác có cấu trúc khác. Nên dùng localized string keys, định dạng tham số và tài nguyên phù hợp:

```swift
// Minh họa đọc chuỗi từ Localizable.strings trong app bundle.
let saveTitle = NSLocalizedString(
    "inventory.save_button",
    comment: "Nút lưu phiếu kiểm kê"
)
saveButton.setTitle(saveTitle, for: .normal)
```

Tệp strings của từng ngôn ngữ cần định nghĩa khóa tương ứng. Không dùng việc kiểm tra chữ hiển thị để quyết định trạng thái nghiệp vụ vì UI locale có thể thay đổi.

### 11.3. VoiceOver và accessibility identifiers

Một màn hình form cần label và trạng thái có thể hiểu được qua trợ năng:

```swift
codeField.accessibilityLabel = "Mã hàng"
quantityField.accessibilityLabel = "Số lượng"
saveButton.accessibilityLabel = "Lưu phiếu"
saveButton.accessibilityIdentifier = "saveInventoryButton"
statusLabel.accessibilityIdentifier = "saveStatusLabel"
```

**`accessibilityLabel`** là tên được công cụ trợ năng đọc; cần bản địa hóa. **`accessibilityIdentifier`** chủ yếu phục vụ nhận diện trong kiểm thử và không nên coi là nội dung UX. Khi trạng thái “Đã lưu trên thiết bị” hoặc lỗi quan trọng thay đổi, cần quyết định xem có thông báo accessibility phù hợp hay không; tránh spam công cụ đọc màn hình với mọi cập nhật nhỏ.

Một số nguyên tắc:

- Vùng chạm nên đủ lớn và tách biệt; mức khoảng **44 × 44pt** là tham chiếu thiết kế phổ biến cho mục tiêu chạm, không phải lý do bỏ qua kiểm thử thực tế.
- Không truyền đạt lỗi chỉ bằng màu đỏ; có văn bản và ngữ cảnh.
- Kiểm tra trật tự focus/đọc trên các giao diện phức tạp.
- Tính đến `Reduce Motion`, cỡ chữ accessibility và độ tương phản.
- Hỗ trợ RTL bằng leading/trailing và kiểm thử bố cục thực.

## 12. UITableView, UICollectionView và màn hình danh sách

Biểu mẫu vài trường hợp lý với `UIStackView`. Nhưng danh sách hàng trăm/hàng nghìn phiếu kiểm kê cần cơ chế tái sử dụng view để quản lý bộ nhớ và hiệu năng.

| Thành phần | Phù hợp khi | Điểm cần chú ý |
|---|---|---|
| `UIStackView` | Form/tập control ít phần tử | Không phải danh sách ảo hóa |
| `UITableView` | Danh sách dạng hàng, nhiều phần tử | Cell reuse, chiều cao động, data source |
| `UICollectionView` | Grid, list và các layout phức tạp | Layout, supplementary views, cell registration |
| Diffable data source | Cần cập nhật danh sách theo identity ổn định | Snapshot dùng ID ổn định, không dùng index tùy tiện |

### 12.1. Cell reuse và state thuộc hàng

`UITableViewCell`/collection cell có thể được **tái sử dụng** khi người dùng cuộn. Nếu cell giữ bộ đếm timer hoặc ảnh tải không gắn với ID bản ghi, nội dung có thể hiển thị sai khi một cell được dùng cho item khác.

Quy tắc:

1. Dữ liệu thật thuộc repository/row model có ID ổn định, không thuộc cell.
2. Khi cấu hình cell, áp dụng đầy đủ trạng thái của item hiện tại.
3. Hủy/reset công việc cell-specific trong `prepareForReuse()` hoặc owner phù hợp.
4. Không dùng `indexPath.row` làm định danh lâu dài khi danh sách có thể sắp xếp, chèn, xóa.
5. Không tạo constraints mới lặp lại mỗi lần `cellForRowAt`/configure mà quên quản lý.

### 12.2. Self-sizing cells và text dài

Cell có thể sử dụng Auto Layout để tính chiều cao theo nội dung. Nhãn nhiều dòng và constraints đầy đủ từ top tới bottom của content view giúp engine suy ra kích thước. Đừng cố giữ mọi row cao 44pt khi nội dung phải xuống nhiều dòng với Dynamic Type lớn.

Nếu danh sách thay đổi từ nguồn bất đồng bộ, cập nhật data source trên ngữ cảnh UI phù hợp. Với diffable data source, dùng **stable IDs** từ dữ liệu để tránh thay nhầm item hoặc reset trạng thái khi danh sách cập nhật.

## 13. UIViewController lifecycle và tài nguyên gắn với màn hình

### 13.1. Các callback thường dùng

| Callback | Mục đích hợp lý | Điều không được giả định |
|---|---|---|
| `loadView` | Tạo root view bằng code khi tự override | Không phải nơi mặc định cần thiết lập mọi state |
| `viewDidLoad` | Cấu hình một lần cho view đã load, kết nối action/constraints | View đã xuất hiện trên cửa sổ |
| `viewWillAppear` | Chuẩn bị dữ liệu/animation khi màn sắp hiện | View luôn giữ foreground ngay sau callback |
| `viewDidAppear` | Tác vụ cần màn/window đã hiện | App không thể chuyển nền ngay sau đó |
| `viewWillDisappear` | Pause hoạt động gắn với màn khi phù hợp | Dữ liệu nghiệp vụ đã lưu xong |
| `viewDidDisappear` | Dừng tài nguyên chỉ cần lúc hiển thị | Chắc chắn được gọi khi OS kill process |
| `viewDidLayoutSubviews` | Xem layout thực tế sau Auto Layout, thao tác phụ thuộc geometry khi cần | Được gọi đúng một lần hoặc an toàn để tạo constraints vô hạn |
| `deinit` | Kiểm tra object đã được giải phóng | Luôn chạy trước khi ứng dụng bị kết thúc |

### 13.2. Không tạo constraints mới trong mỗi lần layout

Một lỗi phổ biến:

```swift
override func viewDidLayoutSubviews() {
    super.viewDidLayoutSubviews()
    // Sai: kích hoạt thêm cùng một bộ constraints mọi lần layout.
    NSLayoutConstraint.activate(makeNewConstraints())
}
```

`makeNewConstraints()` là helper giả định. Lúc thay đổi layout, nên **giữ tham chiếu** tới constraint cần cập nhật, hoặc chia bộ constraints theo trạng thái và chỉ activate/deactivate khi cấu hình thay đổi. Tạo thêm constraint không giới hạn khiến log xung đột, tốn thời gian và khó chẩn đoán.

### 13.3. Trạng thái scene cũng quan trọng

Một controller có thể vẫn nằm trong navigation stack khi scene chuyển `inactive` hoặc `background`. Với camera, location updates hoặc player foreground-only, chỉ theo dõi `viewDidDisappear` là chưa đủ.

Nên kết hợp điều kiện:

```text
Tài nguyên preview được phép chạy khi:
    view thực sự hiện
    AND scene chứa view đang active
    AND người dùng đã cấp quyền cần thiết
    AND thiết bị/session có thể sử dụng
```

Những nghiệp vụ cần duy trì sau khi UI biến mất phải có owner rộng hơn view controller và tuân theo giới hạn chạy nền của iOS; **không giữ UIViewController để cố bảo đảm tác vụ tiếp tục**.

## 14. Điều hướng, modal và mối quan hệ controller

### 14.1. Navigation controller

`UINavigationController` quản lý một stack các controller. Khi push một màn hình:

```swift
let detail = InventoryDetailViewController(formID: formID)
navigationController?.pushViewController(detail, animated: true)
```

Đây là mảnh mã giả định có `InventoryDetailViewController.init(formID:)`. Truyền **ID ổn định** thường tốt hơn truyền cả object nghiệp vụ chứa snapshot có thể cũ; màn hình chi tiết đọc dữ liệu hiện tại qua repository. Khi pop, view controller có thể được giải phóng nếu không bị giữ bởi observer/closure.

### 14.2. Modal/presentation và delegate

UIKit có thể present một controller dạng sheet hoặc full screen. Khi dùng một SDK cũ trả về controller riêng, hãy xác định:

- Ai present và ai dismiss?
- SDK gọi delegate/completion khi hoàn thành, hủy hay lỗi?
- Callback có thể tới sau khi modal đã đóng không?
- Ai giữ delegate, mạnh hay yếu, và khi nào gỡ?
- Cần cập nhật trạng thái màn hình ở main actor không?

Một controller được dismiss **không tự loại bỏ** mọi retain cycle. Nếu SDK giữ completion và completion capture mạnh presenter, cả hai có thể tồn tại lâu hơn dự kiến.

### 14.3. Không điều hướng trong repository

Repository nên trả kết quả có nghĩa như `SavedLocally`, `PermissionDenied`, `Conflict` hoặc lỗi lưu trữ. Controller/ViewModel quyết định hiển thị banner, hướng dẫn cấp quyền, mở màn giải quyết xung đột. Nếu repository tự present alert hoặc gọi navigation, logic nghiệp vụ trở nên khó kiểm thử và có thể cố mở UI khi không còn controller hợp lệ.

## 15. Kiến trúc UI, lưu trữ ngoại tuyến và tác vụ nền

Ứng dụng kiểm kê không được coi mỗi lần người dùng bấm Lưu là một HTTP request trực tiếp từ `UIViewController`. Khi mất mạng hoặc app chuyển nền, dữ liệu quan trọng phải được giữ.

### 15.1. Tách Data–Domain–Presentation

```mermaid
flowchart LR
    UI["UIKit UIViewController: form + Auto Layout"] --> VM["ViewModel/Presenter: UiState"]
    VM --> USE["Use case: SaveInventory"]
    USE --> PORT["InventoryRepository protocol"]
    ADAPTER["Repository implementation"] -. "implements" .-> PORT
    ADAPTER --> DB["Local DB: forms + outbox"]
    SYNC["Sync service / scheduler"] --> DB
    SYNC --> API["Backend API"]
    VM --> UI
```

Trong sơ đồ, UIKit chỉ chịu trách nhiệm **hiển thị và thu nhận sự kiện**. Use case kiểm tra mã/số lượng, repository bảo đảm transaction; sync service xử lý thao tác pending theo khả năng nền tảng và điều kiện mạng.

### 15.2. Các trạng thái không được gộp

| Sự kiện thực tế | Trạng thái hiển thị đúng | Hậu điều kiện |
|---|---|---|
| Mã trống hoặc số lượng không hợp lệ | “Hãy nhập mã và số lượng hợp lệ” | Chưa gọi lưu |
| Database không ghi được | “Chưa lưu được trên thiết bị” | Không báo thành công |
| Phiếu và outbox đã commit | “Đã lưu trên thiết bị — Chờ đồng bộ” | Có dữ liệu bền vững |
| Server đã xác nhận | “Đã đồng bộ” | Outbox được đánh dấu đã xử lý |
| Server báo hết phiên | “Đăng nhập lại để đồng bộ” | Không xóa dữ liệu chờ |
| Server báo xung đột | “Cần giải quyết xung đột” | Không âm thầm ghi đè |

### 15.3. Vì sao `viewDidDisappear` không được là nơi duy nhất ghi?

Khi iOS kết thúc tiến trình, controller không được bảo đảm chạy đầy đủ callback. Nếu chỉ gom các mã hàng trong một mảng RAM rồi ghi trong `viewDidDisappear`, người dùng có thể mất phiếu. Khi người dùng **bấm Lưu**, use case phải đưa dữ liệu vào giao dịch bền vững trước khi UI xác nhận; nếu cần auto-save nháp, lập quy tắc riêng và không dựa vào một callback cuối vòng đời.

### 15.4. Đồng bộ không sống nhờ một controller

Với iOS, `BGTaskScheduler` hoặc background transfer thích hợp có thể được dùng theo loại tác vụ, nhưng **không bảo đảm chạy vào một thời điểm chính xác** hay tiếp tục bất chấp người dùng force-quit. Outbox phải được lưu để có thể đọc lại khi app có cơ hội chạy.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant VC as InventoryEditor VC
    participant UC as Save use case
    participant DB as DB + Outbox
    participant W as Sync service
    participant S as Server
    U->>VC: Nhập mã, bấm Lưu
    VC->>UC: Save(draft)
    UC->>DB: Transaction form + operationId
    DB-->>UC: Commit thành công
    UC-->>VC: SavedLocally
    VC-->>U: Đã lưu trên thiết bị
    Note over VC,DB: View controller có thể đóng sau đó
    W->>DB: Đọc operation pending khi được chạy
    W->>S: Gửi cùng operationId
    S-->>W: ACK hoặc lỗi
    W->>DB: Mark synced / giữ pending
```

Nếu server đã commit nhưng ACK bị mất, sync phải gửi lại **cùng operation ID**, với hỗ trợ idempotency phía server. Một spinner của UIKit hoặc trạng thái `isSaving` trong ViewModel không thay thế được hợp đồng này.

## 16. Chẩn đoán Auto Layout và các lỗi thường gặp

### 16.1. Ambiguous constraints khác unsatisfiable constraints

**Ambiguous layout:** tập constraints cho phép **nhiều nghiệm hợp lệ**, nên engine không biết view phải ở vị trí/kích thước nào theo ý định. Ví dụ một label được ràng buộc top và leading nhưng không có thông tin chiều rộng hoặc kích thước nội tại đáng tin cậy trong bố cục phức tạp.

**Unsatisfiable constraints:** tập constraints **mâu thuẫn**, không tồn tại nghiệm thỏa tất cả ràng buộc required. UIKit thường ghi cảnh báo và phải phá một số constraint để tiếp tục layout; kết quả có thể khác giữa thiết bị.

Hai lỗi này cần cách xử lý khác nhau:

| Vấn đề | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Thiếu constraints (ambiguous) | View nhảy vị trí/kích thước, hành vi không ổn định | Bổ sung quan hệ cần thiết hoặc intrinsic content size thích hợp |
| Mâu thuẫn constraints (unsatisfiable) | Console cảnh báo không thể đồng thời thỏa constraints | Xác định required constraints xung đột; sửa quan hệ/priority |
| UI bị cắt dù không có log | Content vượt vùng hiển thị, không có scroll/label nhiều dòng | Thiết kế cho Dynamic Type và nội dung dài |
| View sai vị trí khi keyboard hiện | Safe area/keyboard avoidance chưa đúng | Dùng keyboard layout guide hoặc content inset phù hợp |
| Stack không cuộn | Thiếu chain top→bottom trong scroll content | Ghim contentLayoutGuide đầy đủ, chiều rộng với frameLayoutGuide |
| Label che field trong hàng ngang | Không gian ngang không đủ, hugging/compression bất hợp lý | Chuyển dọc hoặc chỉnh ưu tiên |
| UI sai sau xoay/iPad Split View | Dùng kích thước màn hình cứng | Dựa vào kích thước container và constraints |
| Càng mở màn càng nhiều log constraints | Tạo lại constraints trong layout callback | Tạo một lần, chỉ activate/deactivate khi trạng thái đổi |

### 16.2. Các công cụ hữu ích trong Xcode

- **Debug View Hierarchy**: xem cây view và bố cục thực tế.
- **Auto Layout warnings trong console**: đọc danh sách các constraints xung đột; chọn giải quyết nguyên nhân, không chỉ ẩn log.
- **Symbolic breakpoint tại `UIViewAlertForUnsatisfiableConstraints`**: hỗ trợ dừng ở thời điểm hệ thống báo mâu thuẫn để xác định vị trí trong mã khi phù hợp.
- **Accessibility Inspector**: kiểm tra label, thứ tự focus và điều hướng VoiceOver.
- **Instruments/Memory Graph**: kiểm tra retention của controller, timer, delegate và tác vụ.
- **XCTest UI testing**: chạy luồng nhập, lưu và error trên các cấu hình thiết bị.

Các công cụ và giao diện Xcode có thể đổi theo phiên bản; tên chức năng là điểm định hướng khi điều tra, không nên dựa vào vị trí menu cố định qua mọi bản Xcode.

### 16.3. Mẹo debug có hệ thống

1. Xác định **controller/view** cụ thể và trường hợp kích hoạt: thiết bị, cỡ chữ, locale, orientation, keyboard.
2. Kiểm tra cây view thực: control có được thêm đúng superview và có tắt `translatesAutoresizingMaskIntoConstraints` không?
3. Đọc constraints theo **trục ngang/dọc riêng biệt** và tìm đường dẫn từ view đến container.
4. Nếu có xung đột, bắt đầu từ các constraint priority 1000 và kích thước cố định.
5. Nếu scroll không hoạt động, kiểm tra contentLayoutGuide và frameLayoutGuide.
6. Kiểm tra intrinsic content size, `numberOfLines`, hugging/compression.
7. Chạy lại với nội dung dài và Dynamic Type lớn; tránh sửa theo chỉ một model iPhone.
8. Lưu kết quả kiểm thử để không tái xuất hiện sau refactor hoặc nâng SDK.

## 17. Kiểm thử giao diện UIKit từ unit đến thiết bị thật

### 17.1. Ma trận kiểm thử

| Cấp | Tình huống | Kỳ vọng |
|---|---|---|
| Unit – validation | Mã trống, số lượng âm, số lượng hợp lệ | Trả lỗi/giá trị đúng mà không cần dựng UIKit |
| Unit – use case | Fake repository thành công/thất bại | Không báo đã lưu trước commit |
| UI – khởi tạo | Controller được tạo bằng initializer hoặc storyboard đúng | View load không crash, actions/outlets đủ |
| UI – constraints | iPhone nhỏ, iPad rộng, chế độ split | Không ambiguous/unsatisfiable trong các cấu hình được hỗ trợ |
| UI – Dynamic Type | Tăng cỡ chữ qua Accessibility | Label xuống dòng, nút còn thao tác được, có thể cuộn |
| UI – localization/RTL | Tiếng Việt, tiếng Anh, ngôn ngữ RTL nếu hỗ trợ | Không cắt chữ hoặc đảo vị trí sai |
| UI – bàn phím | Focus mã, nhập số lượng, bàn phím nổi trên iPad | Trường active/nút không bị che trái thiết kế, có đường dismiss |
| UI – error state | Lưu thất bại | Hiển thị thông điệp an toàn, người dùng sửa/thử lại được |
| UI – accessibility | VoiceOver và UI automation | Label, hint, focus và identifier rõ |
| Lifecycle | Mở/đóng màn, xoay, background rồi trở lại | Không giữ controller cũ và không cập nhật view đã đóng |
| Integration – database | Lưu phiếu khi offline, khởi động lại | Phiếu/outbox còn, UI báo đúng trạng thái |
| Integration – mạng | Server ghi rồi mất ACK, worker retry | Không nhân bản thao tác, xử lý xung đột/phiên |
| Device – camera | Cấp/từ chối quyền và quay lại từ Settings | Quét đúng điều kiện, có nhập mã thủ công |
| Device – performance | Danh sách nhiều phiếu và cuộn nhanh | Không giật kéo dài, cell reuse và memory phù hợp |
| Release | Build ký phân phối, nhiều thiết bị iOS | Không thiếu resources/SDK, giao diện và dịch vụ vận hành đúng |

### 17.2. XCTest UI test tối giản

```swift
import XCTest

final class InventoryUITests: XCTestCase {
    func testSaveButtonExistsAndIsAccessible() {
        let app = XCUIApplication()
        app.launch()

        let saveButton = app.buttons["saveInventoryButton"]
        XCTAssertTrue(saveButton.waitForExistence(timeout: 5))
        XCTAssertTrue(saveButton.isHittable)
    }
}
```

Ví dụ giả định test scheme đã chạy ứng dụng và đi tới màn hình nhập phiếu; trong dự án thật cần điều hướng xác định tới đúng màn hình hoặc cấu hình launch arguments để mở trạng thái thử. `accessibilityIdentifier` trong code UIKit là cách tạo điểm bám ổn định, tránh tìm nút bằng chuỗi hiển thị có thể đổi khi bản địa hóa.

### 17.3. Snapshot test chưa đủ

Snapshot chỉ xác minh hình ảnh tại một thời điểm. Một màn hình có thể nhìn đúng nhưng:

- Nút nằm ngoài vùng chạm khi bàn phím hiện.
- VoiceOver đọc thiếu label hoặc đọc sai thứ tự.
- Bấm Lưu không thực sự commit database.
- Controller cũ vẫn bị giữ do timer hoặc delegate.
- Mở lại từ nền hiển thị một trạng thái đã hết hiệu lực.

Kết hợp **unit test nghiệp vụ**, **UI tests**, **integration tests**, kiểm thử trên **thiết bị thật** và quan sát vòng đời/performance mới bao phủ các rủi ro quan trọng.

## 18. Bài thực hành: sửa một màn hình UIKit dễ vỡ

### Đề bài

Nhóm phát triển ứng dụng **Kiểm Kê Nhanh** có màn hình tạo phiếu trên iOS. Yêu cầu:

- Gồm tiêu đề, ô mã hàng, ô số lượng, nút Lưu và dòng trạng thái.
- Hoạt động trên iPhone nhỏ, iPhone lớn, iPad có thể thay đổi độ rộng cửa sổ.
- Hỗ trợ Dynamic Type, VoiceOver, tiếng Việt và tiếng Anh.
- Khi bàn phím hiện, nhân viên vẫn thấy hoặc cuộn tới nút Lưu.
- Khi offline, phiếu phải được ghi vào database trước khi UI hiển thị “Đã lưu trên thiết bị”.
- Khi app chuyển nền hoặc controller bị đóng, dữ liệu đã commit không mất.
- Có thể mở màn quét mã bằng camera, và có cách nhập tay nếu quyền bị từ chối.

Mã cũ của nhóm:

```swift
final class OldInventoryViewController: UIViewController {
    let codeField = UITextField()
    let saveButton = UIButton(type: .system)
    var pendingCodes: [String] = []

    override func viewDidLoad() {
        super.viewDidLoad()
        codeField.frame = CGRect(x: 20, y: 100, width: 300, height: 40)
        saveButton.frame = CGRect(x: 20, y: 630, width: 300, height: 40)
        view.addSubview(codeField)
        view.addSubview(saveButton)
    }

    @objc func saveTapped() {
        pendingCodes.append(codeField.text ?? "")
        showAlert("Đã lưu")
        Task {
            await uploadToServer()
        }
    }
}
```

`showAlert` và `uploadToServer` là helper giả định. Nhóm báo cáo:

- Nút Lưu bị che trên một số iPhone và khi bàn phím mở.
- Khi cỡ chữ lớn, nhãn trạng thái bị cắt.
- Thay ngôn ngữ khiến label dài bị tràn.
- Nhân viên bấm Lưu lúc offline, thoát app rồi mất phiếu.
- Sau khi server nhận mà phản hồi bị mất, thử lại có thể tạo phiếu trùng.
- Một callback từ scanner đôi khi tiếp tục hiển thị alert sau khi controller đã đóng.

Hãy thực hiện:

1. Chỉ ra **ít nhất tám vấn đề** trong cách thiết kế view, controller, layout, sự kiện và dữ liệu.
2. Thiết kế lại cây view với `UIScrollView` và `UIStackView`; mô tả constraints cho safe area, contentLayoutGuide và frameLayoutGuide.
3. Giải thích vai trò của intrinsic content size, `numberOfLines = 0`, hugging và compression resistance khi Dynamic Type tăng.
4. Đề xuất cách tránh bàn phím che trường/nút trên deployment target phù hợp.
5. Tách dữ liệu nhập tạm, validation, phiếu đã lưu, trạng thái pending/synced và quyền camera thành các owner thích hợp.
6. Thiết kế `InventoryDraftSaving` và transaction ghi phiếu + outbox; nêu điều kiện được công bố `SavedLocally`.
7. Mô tả việc hủy observer, callback và task khi màn hình rời đi; tách các tác vụ cần tiếp tục khỏi lifecycle controller.
8. Đề xuất **hai unit tests, hai integration tests, bốn UI/device tests**.
9. Nêu ba lỗi Auto Layout phổ biến và cách đọc log/Debug View Hierarchy để điều tra.

### Gợi ý tự đối chiếu

**Lỗi trong mã cũ:**

- Dùng frame cố định, không thích ứng chiều rộng/cỡ chữ/keyboard.
- Không có container cuộn nên nội dung dễ bị che.
- Không khai báo layout margins, safe area hoặc constraints.
- Không có label/trạng thái hỗ trợ Dynamic Type.
- `saveTapped` chưa được nối vào `addTarget` trong đoạn ví dụ.
- Không validation giá trị mã/số lượng ở use case.
- `pendingCodes` ở RAM, không phải nơi lưu bền vững.
- Thông báo “Đã lưu” hiển thị trước commit.
- Task upload buộc vào luồng UI và không bảo đảm tiếp tục khi process death.
- Không có outbox/operation ID idempotent và phân loại lỗi.
- Controller có thể nhận callback đến muộn khi đã đóng; không quản lý ownership.
- Thiếu xử lý permission/fallback cho camera.

**Hướng tổ chức:**

```text
UIWindowScene / Navigation Controller
    InventoryEditorViewController
        UIScrollView
            contentView + margins
                vertical UIStackView
                    title, code field, quantity field, save button, status

Controller:
    nhận tương tác, render UiState, điều phối focus/navigation

ViewModel / UseCase:
    validation, quản lý Saving / SavedLocally / Error

Repository:
    transaction { insert form; insert outbox(operationId) }
    trả thành công chỉ sau commit

Sync Service:
    gửi pending theo điều kiện hệ thống
    retry cùng operationId, server idempotent
```

**Kiểm thử mẫu:** unit test mã trống và số lượng không hợp lệ; unit test mapping kết quả lưu; integration test transaction nguyên tử và ACK bị mất; UI tests trên iPhone nhỏ với Dynamic Type lớn, iPad Split View, bàn phím số, VoiceOver; device test mất mạng và khởi động lại. Nếu label bị cắt, kiểm tra chiều rộng và `numberOfLines`; nếu constraints mâu thuẫn, đọc các quan hệ required; nếu scroll không hoạt động, xem đường nối top–bottom của contentLayoutGuide.

## 19. Checklist và kết luận

Trước khi xem một màn hình UIKit là hoàn chỉnh, hãy kiểm tra:

1. **Cấu trúc đúng:** `UIView` chịu trách nhiệm hiển thị; controller điều phối sự kiện/lifecycle; use case/repository xử lý nghiệp vụ.
2. **Cây view đúng:** mỗi view nằm ở superview dự định, không giữ view cũ sau khi màn hình kết thúc.
3. **Auto Layout đầy đủ:** không ambiguous/unsatisfiable trong các kích thước và locale được hỗ trợ.
4. **Không dùng frame cứng tùy tiện:** dùng anchors, safe area, margins và stack/scroll phù hợp.
5. **Scroll đúng:** contentLayoutGuide mô tả nội dung, frameLayoutGuide mô tả viewport; nội dung có chuỗi constraints top tới bottom.
6. **Text có thể mở rộng:** Dynamic Type, xuống dòng, localization và RTL không làm mất hành động quan trọng.
7. **Bàn phím được xử lý:** trường active có thể nhìn thấy và có đường dismiss.
8. **Accessibility tốt:** label, identifier, thông báo trạng thái và vùng bấm hợp lý.
9. **Lifecycle sạch:** không tạo constraints/timer/observer lặp, không cập nhật controller đã đóng, quản lý camera theo scene.
10. **Dữ liệu bền vững:** không báo “đã lưu” trước database commit; outbox không phụ thuộc controller.
11. **Không nhầm hủy với lỗi nghiệp vụ:** một request UI bị cancel không có nghĩa phiếu đã commit bị mất.
12. **Đã kiểm thử:** iPhone/iPad, chữ lớn, bàn phím, ngôn ngữ, xoay cửa sổ, offline, quyền camera và bản Release.

**Điểm cần nhớ:** `UIView` tạo nên cây giao diện; `UIViewController` điều phối màn hình và vòng đời; **Auto Layout** mô tả các quan hệ kích thước, vị trí để giao diện thích ứng với thiết bị và nội dung. Một màn hình UIKit tốt không chỉ là “mọi phần tử nằm đúng chỗ” mà còn **không che khuất thao tác, có thể truy cập được, không rò rỉ tài nguyên và phản ánh trung thực dữ liệu đã lưu**. Khi ranh giới giữa giao diện, nghiệp vụ và lưu trữ rõ ràng, ứng dụng iOS dễ mở rộng, kiểm thử và tích hợp với SwiftUI hoặc SDK kế thừa hơn.
