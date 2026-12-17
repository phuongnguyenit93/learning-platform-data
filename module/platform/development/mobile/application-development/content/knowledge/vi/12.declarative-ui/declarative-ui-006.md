# Quản lý nguồn trạng thái và truyền dữ liệu trong SwiftUI

## Mục tiêu và bối cảnh

Trong SwiftUI, giao diện được mô tả như một hàm của **trạng thái hiện tại**. Khi dữ liệu thay đổi, SwiftUI tính toán và cập nhật những phần giao diện cần thiết. Cách viết này giúp giảm thao tác trực tiếp lên `UILabel`, `UITableView` hoặc từng view con, nhưng đặt ra một câu hỏi quan trọng hơn: **trạng thái nằm ở đâu, ai có quyền thay đổi nó và các view nhận dữ liệu bằng cách nào?**

Nếu hai màn hình cùng giữ bản sao khác nhau của số lượng hàng tồn, giao diện có thể hiển thị hai kết quả trái ngược. Nếu mọi view cùng thao tác một đối tượng toàn cục, việc khôi phục khi đổi scene, kiểm thử và xử lý đồng bộ ngoại tuyến trở nên khó kiểm soát. Nếu đưa toàn bộ dữ liệu nghiệp vụ vào `@State`, ứng dụng có thể mất dữ liệu khi view bị loại khỏi cây giao diện hoặc tiến trình bị hệ thống kết thúc.

Bài thuộc chương **Giao diện khai báo** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng khi phù hợp. Trọng tâm là **quản lý một nguồn chân lý duy nhất (*single source of truth*) và truyền dữ liệu qua hệ thống SwiftUI**, liên hệ với kiến trúc, vòng đời và nơi lưu dữ liệu bền vững.

Sau bài học, bạn có thể:

- Phân biệt **state thuộc một view**, **state thuộc màn hình/feature**, **state dùng chung** và **dữ liệu nghiệp vụ bền vững**.
- Chọn `@State`, `@Binding`, `@StateObject`, `@ObservedObject`, `@EnvironmentObject`, `@Environment`, `@Observable` và `@Bindable` theo đúng owner và phiên bản iOS.
- Tổ chức luồng dữ liệu một chiều, nâng state lên owner thích hợp (*state hoisting*) và không tạo hai nguồn chân lý cho cùng một giá trị.
- Phân biệt state gốc, state suy ra, sự kiện người dùng và tác dụng phụ bất đồng bộ.
- Lựa chọn `@SceneStorage`, `@AppStorage` hoặc repository/database khi cần khôi phục dữ liệu qua những vòng đời khác nhau.
- Tích hợp `async/await`, `MainActor`, quyền hệ điều hành và trạng thái đồng bộ mà không cập nhật view từ callback cũ.
- Viết kiểm thử cho binding, ownership, thay đổi identity, điều hướng, đa cửa sổ và dữ liệu ngoại tuyến.

## 1. SwiftUI render từ trạng thái, không chỉnh giao diện bằng tay

Trong mô hình UIKit cổ điển, lập trình viên có thể tự cập nhật `label.text` và `tableView.reloadData()`. SwiftUI chuyển trọng tâm sang mô tả:

```text
View = mô tả giao diện ứng với State hiện tại
Sự kiện người dùng -> thay đổi State -> SwiftUI cập nhật giao diện
```

Ví dụ nhỏ:

```swift
import SwiftUI

struct StockCounterView: View {
    @State private var count = 0

    var body: some View {
        VStack(spacing: 12) {
            Text("Số kiện: " + String(count))
            Button("Thêm một kiện") {
                count += 1
            }
        }
    }
}
```

`count` là **state gốc** mà view sở hữu. Khi người dùng bấm nút, `count` thay đổi và SwiftUI cập nhật mô tả giao diện phù hợp. Không cần tìm `Text` trong cây view để chỉnh trực tiếp nội dung.

Điều này **không** có nghĩa SwiftUI tự lưu `count` vào database hoặc khôi phục sau khi ứng dụng bị kết thúc. `@State` giữ dữ liệu cục bộ theo **identity** của view trong hệ thống quản lý state của SwiftUI; nguồn dữ liệu cần sống lâu hơn phải được đặt ở phạm vi phù hợp.

### 1.1. Ba khái niệm khác nhau: nguồn dữ liệu, bản hiển thị và hành động

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Nguồn chân lý** (*source of truth*) | Giá trị chuẩn nằm ở đâu? | `@State count`, draft của ViewModel, bản ghi trong database |
| **Dữ liệu quan sát/biểu diễn** | View đang đọc hoặc suy ra gì từ nguồn? | Text hiển thị số kiện, tổng tiền tính từ số lượng |
| **Hành động/sự kiện** | Ai được yêu cầu thay đổi giá trị? | `onTap`, `onValueChange`, `save()`, `refresh()` |

Một `Text` hiển thị `count` **không sở hữu thêm một bản sao của count**. Một `Binding` cho view con chỉnh `count` cũng **không tự tạo nguồn chân lý mới**: nó là cách đọc/ghi tới nguồn do owner giữ.

### 1.2. Luồng dữ liệu một chiều

```mermaid
flowchart TB
    USER["Người dùng"] --> EVENT["View phát sự kiện: thay đổi mã / bấm Lưu"]
    EVENT --> OWNER["Owner của state: View hoặc ViewModel"]
    OWNER --> UC["Use case / repository khi có nghiệp vụ"]
    UC --> SOURCE["Nguồn dữ liệu bền vững nếu cần"]
    SOURCE --> OWNER
    OWNER --> STATE["State hiện tại hoặc Binding"]
    STATE --> VIEW["SwiftUI render View"]
    VIEW --> USER
```

Mũi tên `View → event` thể hiện **ý định thay đổi**; chiều `owner → state → View` thể hiện **dữ liệu được render**. Với một nút cộng thuần UI, có thể không cần use case hay repository. Với thao tác lưu phiếu offline, repository mới là nơi bảo đảm commit dữ liệu; ViewModel không được tuyên bố “đã lưu” chỉ vì đã đổi `@Published` hay `@State`.

## 2. Chọn owner cho state trước khi chọn property wrapper

Những vấn đề rối rắm thường bắt đầu khi chọn `@State` hoặc `@EnvironmentObject` theo thói quen thay vì hỏi **giá trị này thuộc về ai?**

| Trạng thái | Owner hợp lý | Công cụ thường dùng | Thời gian sống cần thiết |
|---|---|---|---|
| Mở/đóng một popover | View cụ thể | `@State` | Chỉ khi identity của view còn |
| Đang chọn tab trong một cửa sổ | Scene hoặc view container | `@State`, `@SceneStorage` nếu cần restore | Trong scene, có thể khôi phục khi OS hỗ trợ |
| Giá trị `TextField` được view cha quản lý | View cha | `@State` và truyền `@Binding` xuống con | Theo owner của biểu mẫu |
| Biểu mẫu gồm nhiều bước/logic | Screen model hoặc feature owner | `@StateObject`/`ObservableObject`; hoặc `@State`/`@Observable` mới | Khi feature đang hoạt động |
| Phiên đăng nhập dùng ở nhiều màn hình | App-level dependency có kiểm soát | Environment hoặc injection, repository/token store | Theo tài khoản/ứng dụng; bí mật lưu riêng |
| Tùy chọn giao diện đơn giản | Preference store | `@AppStorage`/UserDefaults khi phù hợp | Qua các lần mở app |
| Danh sách phiếu đã lưu | Repository/database | SwiftData, Core Data, SQLite + observer thích hợp | Qua process death và lần mở app sau |
| Trạng thái đồng bộ của phiếu | Database/outbox | Repository phát state tới UI | Cho đến khi server xác nhận hoặc lỗi được xử lý |
| Quyền camera hiện tại | Hệ điều hành iOS | Adapter kiểm tra authorization status | Phải kiểm tra lại khi cần dùng |

**Nguyên tắc:** state nên được sở hữu bởi **owner gần nhất cần ghi và điều phối nó**, nhưng không gần đến mức mất state khi một view con bị thay thế, cũng không xa đến mức mọi tính năng phải phụ thuộc vào một global object.

### 2.1. Khi nào nên nâng state lên cha?

Giả sử `QuantityEditor` và `StockSummary` cùng hiển thị số lượng. Nếu mỗi view giữ `@State quantity` riêng, thay đổi ở một bên không buộc bên còn lại cập nhật đúng. Hãy đặt state tại **cha chung gần nhất** rồi truyền giá trị xuống:

```text
InventoryForm (sở hữu quantity)
  ├── QuantityEditor (nhận Binding<Int>, có thể sửa)
  └── StockSummary (nhận Int, chỉ đọc)
```

Đây là *state hoisting*. Nếu nhiều màn hình ở các nhánh khác nhau phải sửa một bản ghi đã lưu, owner chung hợp lý có thể là **repository**, không phải một view cha khổng lồ hoặc `EnvironmentObject` chứa mọi dữ liệu toàn app.

## 3. `@State`: nguồn chân lý cục bộ của một view

`@State` phù hợp cho các giá trị do view **sở hữu và được phép thay đổi**, chẳng hạn cờ mở sheet, tab tạm, lựa chọn trong một bộ điều khiển hoặc nội dung trường nhập chưa cần đưa vào domain.

```swift
import SwiftUI

struct SearchPanel: View {
    @State private var query = ""
    @State private var showFilters = false

    var body: some View {
        VStack {
            TextField("Tìm mã hàng", text: $query)
            Button("Bộ lọc") {
                showFilters.toggle()
            }
            if showFilters {
                Text("Từ khóa hiện tại: " + query)
            }
        }
    }
}
```

Ký hiệu `$query` lấy **Binding** được SwiftUI tạo từ nguồn `@State query`. Còn `query` không có dấu `$` là **giá trị hiện tại**. `TextField(text:)` yêu cầu binding vì nó phải vừa đọc để hiển thị vừa ghi khi người dùng nhập.

### 3.1. Không nhầm state với một biến thường trong view

```swift
struct WrongCounter: View {
    var count = 0

    var body: some View {
        // Sai về ý định: một View struct thông thường không sở hữu
        // vùng state được SwiftUI theo dõi như @State.
        Text(String(count))
    }
}
```

Một thuộc tính `var` thông thường của `struct View` không tự là observable state; đổi dữ liệu ở object khác không bảo đảm SwiftUI biết phải render lại. Nếu giá trị đến từ view cha và không do con sửa, hãy nhận nó qua **input `let`/property**; nếu do view sở hữu, dùng state wrapper thích hợp.

### 3.2. `@State` phụ thuộc identity, không phụ thuộc một lần gọi `init`

SwiftUI có thể tạo nhiều giá trị struct `View` nhưng vẫn giữ vùng `@State` cho **cùng identity**. Ngược lại, nếu identity thay đổi, state cục bộ có thể được tạo mới. Vì vậy:

- Không đặt thao tác network, đăng ký camera hoặc ghi file trực tiếp trong `body`.
- Không kỳ vọng truyền lại một giá trị khởi tạo mới sẽ **ghi đè** `@State` mà SwiftUI đã giữ cho identity hiện có.
- Không dùng `.id(UUID())` mỗi lần render để “ép làm mới”; ID không ổn định có thể reset state, phá focus và gây tạo lại tác vụ.
- Không dùng `@State` là nguồn duy nhất của dữ liệu đã xác nhận lưu.

`@State` có thể giữ một tham chiếu tới model sử dụng hệ thống **Observation** mới; khi đó SwiftUI theo dõi những thuộc tính được đọc trong quá trình render theo cơ chế tương thích. Với các object kiểu `ObservableObject` truyền thống, dùng đúng các wrapper object-observation ở mục sau.

## 4. `@Binding`: view con sửa giá trị do owner khác giữ

`Binding<Value>` mô tả khả năng **đọc và ghi** một giá trị do owner bên ngoài quản lý. View con không sở hữu thêm một bản sao; nó nhận đường truy cập tới giá trị chuẩn.

### 4.1. Ví dụ đầy đủ: số lượng do cha sở hữu

```swift
import SwiftUI

struct QuantityEditor: View {
    @Binding var quantity: Int

    var body: some View {
        HStack {
            Button("Giảm") {
                quantity = max(0, quantity - 1)
            }
            Text("Số lượng: " + String(quantity))
            Button("Tăng") {
                quantity += 1
            }
        }
    }
}

struct QuantityForm: View {
    @State private var quantity = 1

    var body: some View {
        VStack {
            QuantityEditor(quantity: $quantity)
            Text("Tổng kiện trong phiếu: " + String(quantity))
        }
    }
}
```

`QuantityForm` là **nguồn chân lý**. `QuantityEditor` nhận `@Binding` và được phép sửa; `Text` bên cha đọc cùng nguồn nên cập nhật nhất quán. Nếu View con **chỉ hiển thị**, dùng:

```swift
struct ReadOnlyQuantity: View {
    let quantity: Int

    var body: some View {
        Text("Số lượng: " + String(quantity))
    }
}
```

Không truyền Binding cho một component chỉ cần đọc: việc giới hạn quyền sửa giúp hợp đồng component rõ ràng hơn và tránh thay đổi state không mong muốn.

### 4.2. Binding không phải object hay cơ chế persistence

Khi view con ghi `quantity = 5`, Binding gọi vào nguồn lưu giá trị của owner; nó **không** tự ghi database, không tự gửi network và không tồn tại độc lập sau khi owner biến mất.

Nếu form cần được lưu thành nháp bền vững, owner phải gọi một use case/repository hoặc dùng cơ chế autosave riêng. Đừng cho `TextField` ghi trực tiếp tới server mỗi lần gõ chỉ vì có thể tạo `Binding(get:set:)`.

### 4.3. Binding tùy biến cần tránh side effect khó lường

Một số component nhận chuỗi nhưng domain cần giá trị số hợp lệ. Có thể tạo binding adapter:

```swift
@State private var quantityText = "1"

var normalizedQuantityText: Binding<String> {
    Binding(
        get: { quantityText },
        set: { newValue in
            // Chỉ lọc ký tự; validation nghiệp vụ vẫn cần thực hiện riêng.
            quantityText = String(newValue.filter { $0.isNumber })
        }
    )
}
```

Đây là **mảnh mã đặt bên trong một `View`**. Cần cân nhắc nhập liệu với bộ gõ, dấu phân cách và accessibility; lọc từng ký tự có thể không phù hợp mọi ngôn ngữ và nhu cầu. Không đưa HTTP request hoặc I/O nặng vào `set` của Binding vì setter có thể được gọi với tần suất cao và khó kiểm soát lỗi.

## 5. `ObservableObject`, `@Published`, `@StateObject` và `@ObservedObject`

Với các dự án hỗ trợ iOS trước thế hệ Observation mới hoặc đang sử dụng Combine, mẫu truyền thống là một class tuân theo `ObservableObject`, phát cập nhật qua `@Published`.

### 5.1. Ai tạo object thì thường là owner của object?

| Property wrapper | Ý nghĩa chính | Mẫu sử dụng |
|---|---|---|
| `@StateObject` | SwiftUI tạo/giữ **object được view sở hữu** theo identity của view | View màn hình tạo ViewModel khi cần |
| `@ObservedObject` | View **quan sát object do nơi khác sở hữu** | View con nhận model từ cha hoặc DI |
| `@EnvironmentObject` | View đọc một object `ObservableObject` đã được đặt vào môi trường của tổ tiên | Session/theme model dùng tại nhiều nhánh |
| `@Published` | Công bố thay đổi thuộc tính trong `ObservableObject` để subscriber có thể quan sát | Các field của model truyền thống |

Ví dụ:

```swift
import SwiftUI
import Combine

@MainActor
final class CounterModel: ObservableObject {
    @Published private(set) var count = 0

    func increment() {
        count += 1
    }
}

@MainActor
struct CounterScreen: View {
    @StateObject private var model = CounterModel()

    var body: some View {
        VStack {
            CounterSummary(model: model)
            Button("Thêm") {
                model.increment()
            }
        }
    }
}

struct CounterSummary: View {
    @ObservedObject var model: CounterModel

    var body: some View {
        Text("Đã đếm: " + String(model.count))
    }
}
```

`CounterScreen` **sở hữu** `CounterModel`; `CounterSummary` **chỉ quan sát**. Khi màn hình cha render lại nhưng giữ identity, `@StateObject` giúp duy trì model thay vì tạo object mới một cách không chủ đích. Trong thực tế, model còn có thể được tạo tại composition root và truyền qua initializer; khi đó màn hình không nên nhận quyền sở hữu mới chỉ vì muốn quan sát.

### 5.2. Vì sao `@ObservedObject` không nên được dùng như một factory tùy tiện?

Kiểu viết rủi ro:

```swift
struct WrongScreen: View {
    @ObservedObject var model = CounterModel()

    var body: some View {
        Text(String(model.count))
    }
}
```

Ở đây view **tự tạo** một đối tượng nhưng chỉ dùng wrapper dành cho observation, không thể hiện ownership đúng. Khi SwiftUI tạo lại giá trị view, object có thể bị tạo mới, mất state hoặc kích hoạt lại I/O. Nếu view sở hữu model truyền thống, dùng `@StateObject`; nếu object do parent/container sở hữu, đưa vào qua initializer rồi quan sát bằng `@ObservedObject`.

**Ngoại lệ cần lưu ý:** việc tạo object ban đầu từ dependency injection/initializer không chỉ là chuyện cú pháp wrapper. Với model có tham số khởi tạo phụ thuộc ID, SwiftUI có thể giữ `@StateObject` cũ khi identity chưa đổi; cần xác định rõ màn hình đổi ID có phải tạo scope mới hay model phải cung cấp method cập nhật dữ liệu.

### 5.3. `@EnvironmentObject` và phạm vi chia sẻ

```swift
import SwiftUI
import Combine

@MainActor
final class UserSession: ObservableObject {
    @Published var isSignedIn = false
}

@MainActor
struct ApplicationRoot: View {
    @StateObject private var session = UserSession()

    var body: some View {
        AccountStatus()
            .environmentObject(session)
    }
}

struct AccountStatus: View {
    @EnvironmentObject var session: UserSession

    var body: some View {
        Text(session.isSignedIn ? "Đã đăng nhập" : "Chưa đăng nhập")
    }
}
```

`AccountStatus` dựa vào object được **inject từ tổ tiên**; nếu thiếu object đúng kiểu ở môi trường, truy cập `@EnvironmentObject` có thể gây lỗi runtime. Cần cung cấp dependency ở app root/navigation root **và trong SwiftUI Preview/test**.

Đừng dùng một `@EnvironmentObject` khổng lồ chứa cả token, trạng thái tất cả màn hình và dữ liệu nghiệp vụ. Environment giúp giảm truyền tham số qua nhiều tầng, nhưng cũng có thể tạo **phụ thuộc ẩn**, khó tìm nguồn thay đổi và khó tái sử dụng component. Thông tin xác thực nhạy cảm nên được bảo vệ tại lớp thích hợp, không đưa token vào một public state object để mọi view có thể đọc.

## 6. Observation hiện đại: `@Observable`, `@State`, `@Bindable`

Từ thế hệ **Observation** (được giới thiệu cùng iOS 17 và công cụ Swift tương ứng), SwiftUI có thể quan sát trực tiếp những thuộc tính model mà giao diện thực sự đọc. Đây là một hướng tiếp cận khác với `ObservableObject` + `@Published`, **không phải** lý do bắt buộc phải thay toàn bộ code cũ ngay.

### 6.1. Một model `@Observable` và view sở hữu

```swift
import SwiftUI
import Observation

@MainActor
@Observable
final class InventoryDraftModel {
    var code = ""
    var quantityText = "1"
    var showAdvanced = false

    var validQuantity: Int? {
        guard let quantity = Int(quantityText), quantity > 0 else {
            return nil
        }
        return quantity
    }
}

@MainActor
struct InventoryDraftScreen: View {
    @State private var model = InventoryDraftModel()

    var body: some View {
        VStack {
            InventoryCodeField(model: model)
            TextField("Số lượng", text: $model.quantityText)
                .keyboardType(.numberPad)
            Text(model.validQuantity == nil
                 ? "Số lượng chưa hợp lệ"
                 : "Có thể tiếp tục")
        }
    }
}

@MainActor
struct InventoryCodeField: View {
    @Bindable var model: InventoryDraftModel

    var body: some View {
        TextField("Mã hàng", text: $model.code)
    }
}
```

Trong ví dụ, `InventoryDraftScreen` sở hữu model tham chiếu qua `@State`; view con **nhận model** và dùng `@Bindable` để tạo `Binding` tới thuộc tính như `code`. `validQuantity` là **giá trị suy ra** từ `quantityText`, không cần thêm một biến mutable độc lập dễ bị lệch.

**Điều kiện:** mẫu `@Observable`/`@Bindable` áp dụng cho công cụ và deployment target hỗ trợ Observation/SwiftUI mới. Với ứng dụng phải hỗ trợ iOS cũ, sử dụng `ObservableObject` và các wrapper phù hợp, hoặc tổ chức mô-đun có nhánh tương thích được kiểm thử. Việc đưa macro vào mã nguồn không có nghĩa mọi hệ điều hành mục tiêu đều hỗ trợ cơ chế quan sát tương đương.

### 6.2. Chọn wrapper trong hệ Observation

| Nhu cầu | Lựa chọn thường gặp | Giải thích |
|---|---|---|
| View **sở hữu** một model `@Observable` | `@State` | Giữ model theo identity của view |
| View con **đọc** model `@Observable` do parent truyền | Property `let`/`var` thông thường | Observation theo dõi thuộc tính được đọc trong render |
| View con cần tạo `Binding` sửa thuộc tính model | `@Bindable` | Cho phép `$model.someProperty` |
| View đọc dependency `@Observable` dùng chung | `@Environment(Model.self)` với object đã inject | Tránh truyền qua nhiều cấp không cần biết dependency |
| Cần hỗ trợ mô hình `ObservableObject` truyền thống | `@StateObject`, `@ObservedObject`, `@EnvironmentObject` | Duy trì semantics và tối thiểu OS đã hỗ trợ |

`@Bindable` **không tự tạo hoặc sở hữu model**; nó chỉ tạo đường binding tới model đã có. `@State` gắn với nguồn model ở owner. Đừng đổi một `@ObservedObject` sang `@State` mà chưa xem kỹ model có phải `@Observable` và ai sở hữu lifetime của nó.

### 6.3. Môi trường với Observation

Một owner có thể inject object `@Observable`:

```swift
@MainActor
@Observable
final class DisplaySettings {
    var compactCards = false
}

@MainActor
struct SettingsRoot: View {
    @State private var settings = DisplaySettings()

    var body: some View {
        SettingsChild()
            .environment(settings)
    }
}

struct SettingsChild: View {
    @Environment(DisplaySettings.self) private var settings

    var body: some View {
        Text(settings.compactCards ? "Dạng gọn" : "Dạng đầy đủ")
    }
}
```

Mẫu này yêu cầu Observation và các import SwiftUI/Observation tương ứng, dùng API môi trường dành cho `@Observable` trên hệ điều hành hỗ trợ. Nếu không inject dependency bắt buộc, việc truy cập môi trường có thể không nhận được object và dẫn tới lỗi; preview/test phải cung cấp cùng dependency. Có thể thiết kế môi trường tùy chọn và UI fallback khi tính năng thực sự cho phép không có object đó.

## 7. `@Environment`, `@SceneStorage` và `@AppStorage`: không phải một loại dữ liệu

Không phải mọi dữ liệu đi qua environment đều là mutable model của ứng dụng. SwiftUI có **environment values** mô tả cấu hình/hành vi xung quanh view, bên cạnh các object được inject.

### 7.1. Đọc thông tin môi trường

```swift
import SwiftUI

struct AccessibleItemCard: View {
    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        VStack(alignment: .leading) {
            Text("Phiếu kiểm kê")
            Text(colorScheme == .dark ? "Chế độ tối" : "Chế độ sáng")
            Text("Kích thước chữ được hệ thống quản lý")
        }
        .padding(dynamicTypeSize.isAccessibilitySize ? 18 : 12)
    }
}
```

`@Environment` cho view truy cập giá trị hệ thống hoặc giá trị do tổ tiên thiết lập. Đây là **đầu vào từ môi trường**, không phải lý do view được tự sửa mọi cấu hình toàn ứng dụng. Với các giá trị theme/locale/dynamic type, hãy để UI phản ánh thay đổi phù hợp.

### 7.2. Lưu trạng thái theo scene hay theo app

```swift
import SwiftUI

struct InventoryPreferencesView: View {
    @SceneStorage("inventory.selectedTab")
    private var selectedTab = "forms"

    @AppStorage("inventory.compactCards")
    private var compactCards = false

    var body: some View {
        VStack {
            Text("Tab hiện tại: " + selectedTab)
            Toggle("Thẻ gọn", isOn: $compactCards)
            Button("Đến báo cáo") {
                selectedTab = "reports"
            }
        }
    }
}
```

| Cơ chế | Phạm vi/đặc điểm | Không nên lưu |
|---|---|---|
| `@State` | State thuộc identity của view | Dữ liệu nghiệp vụ đã lưu |
| `@SceneStorage` | Giá trị UI nhỏ theo scene, hệ thống có thể khôi phục khi thích hợp | Ảnh lớn, nháp bắt buộc còn sau mọi loại thoát, dữ liệu nhạy cảm |
| `@AppStorage` | Giá trị preferences qua `UserDefaults`/store phù hợp, nhiều view/scene có thể dùng chung | Token, khóa bí mật, dữ liệu cần transaction |
| Database/Repository | Dữ liệu có hợp đồng bền vững độc lập view/scene | Điều khiển trực tiếp focus/dialog một lần |

Ứng dụng iPad có hai cửa sổ có thể có **tab đang chọn khác nhau** nhưng cùng dùng **tùy chọn thẻ gọn**. `@SceneStorage` phù hợp thuộc tính mỗi scene, `@AppStorage` phù hợp cấu hình chung. Tuy nhiên, SwiftUI scene restoration **không bảo đảm trong mọi đường đóng ứng dụng**; dữ liệu nghiệp vụ quan trọng phải lưu riêng.

### 7.3. Không dùng `@AppStorage` như kho bí mật

`@AppStorage` thường dựa trên `UserDefaults`, thích hợp với cờ tùy chọn và giá trị nhỏ không nhạy cảm. Access token/refresh token, khóa bảo mật và dữ liệu khách hàng cần chính sách lưu trữ bảo vệ phù hợp, chẳng hạn Keychain cho bí mật theo yêu cầu. Một biến `isLoggedIn = true` trong preferences **không chứng minh** token còn hiệu lực hay người dùng đã xác thực thành công.

## 8. Một nguồn chân lý duy nhất: chọn mức sở hữu theo nghiệp vụ

**Single source of truth** không có nghĩa mọi field trên toàn app phải ở một đối tượng khổng lồ. Nó có nghĩa **mỗi sự thật có một nơi có thẩm quyền**, các view khác nhận dữ liệu từ nơi đó hoặc phép biến đổi có kiểm soát.

### 8.1. Sai lầm: sao chép state hai lần

```swift
struct ConflictingCodeField: View {
    @Binding var codeFromParent: String
    @State private var localCode = ""

    var body: some View {
        TextField("Mã hàng", text: $localCode)
        // Nếu cha thay codeFromParent, localCode có thể không đổi.
    }
}
```

Code trên không tự động đồng bộ `localCode` với `codeFromParent`. Nếu ý định là sửa trực tiếp mã do cha sở hữu, dùng `TextField("Mã hàng", text: $codeFromParent)`. Nếu ý định là **bản nháp chỉnh sửa chưa được chấp nhận**, giữ local draft có chủ đích, xác định khi nào copy từ source, khi nào commit, khi nào discard và cách xử lý xung đột.

### 8.2. Bản nháp và dữ liệu đã lưu là hai sự thật khác nhau

Ví dụ:

```text
Repository:
    phiếu đã lưu = { code: "SP-001", quantity: 10 }

Editor đang mở:
    draft = { code: "SP-001", quantityText: "12" }

Người dùng bấm Hủy:
    bỏ draft; repository vẫn là quantity 10

Người dùng bấm Lưu:
    validate draft -> transaction -> repository trở thành quantity 12
```

Ở đây `draft` và bản ghi trong repository **không phải hai bản sao cạnh tranh của cùng một trạng thái**; chúng là hai trạng thái có **ý nghĩa và chu kỳ commit khác nhau**. Đừng để một thay đổi mỗi ký tự trong draft âm thầm sửa bản ghi production nếu sản phẩm cần nút Hủy/Lưu.

### 8.3. State suy ra không nên được lưu thêm khi không cần

Sai về ý định:

```swift
@State private var quantity = 2
@State private var unitPrice = 50
@State private var totalPrice = 100 // Dễ quên cập nhật khi giá thay đổi.
```

Thay bằng giá trị tính:

```swift
@State private var quantity = 2
@State private var unitPrice = 50

private var totalPrice: Int {
    quantity * unitPrice
}
```

**Nguồn chân lý:** số lượng và đơn giá; **dữ liệu suy ra:** thành tiền. Với phép tính tiền thực tế, cần xét đơn vị tiền tệ, kiểu Decimal, làm tròn và tràn số thay vì mặc định dùng `Int` cho mọi bài toán.

## 9. Truyền dữ liệu giữa cha–con, anh em và các màn hình

### 9.1. Quy tắc phân cấp

| Nhu cầu | Cách truyền | Đặc điểm |
|---|---|---|
| Cha hiển thị dữ liệu cho con, con không sửa | `let value` / argument | Rõ ràng, dễ preview/test |
| Cha sở hữu dữ liệu, con được sửa | `@Binding` | Một nguồn chân lý |
| Cha sở hữu model đối tượng, con đọc | `@ObservedObject` hoặc property model `@Observable` | Con không tạo model mới |
| Con cần binding vào `@Observable` model | `@Bindable` | Chỉ đường ghi, không tự sở hữu model |
| Nhiều nhánh cần dependency chung | Environment/injection phù hợp | Giảm truyền tham số nhưng tăng phụ thuộc ngầm |
| Hai màn hình cùng quan sát dữ liệu đã lưu | Repository và luồng dữ liệu | Database là nguồn chân lý, không giữ hai list độc lập |
| Màn hình chi tiết cần biết đối tượng nào | Truyền ID qua navigation | Chi tiết tải/quan sát dữ liệu theo ID từ repository |

### 9.2. Sibling views cần dữ liệu chung

```swift
import SwiftUI

struct InventoryFilterPanel: View {
    @State private var search = ""

    var body: some View {
        VStack {
            SearchInput(text: $search)
            CurrentFilterLabel(text: search)
        }
    }
}

struct SearchInput: View {
    @Binding var text: String

    var body: some View {
        TextField("Tìm kiếm", text: $text)
    }
}

struct CurrentFilterLabel: View {
    let text: String

    var body: some View {
        Text(text.isEmpty ? "Đang xem tất cả" : "Lọc: " + text)
    }
}
```

Hai component **anh em** không tự gọi trực tiếp vào nhau. Cha giữ dữ liệu chung, con A ghi Binding, con B nhận giá trị. Đây là mô hình đơn giản, phù hợp trước khi cân nhắc một environment model rộng hơn.

### 9.3. Điều hướng bằng ID thay vì cả object sống trong RAM

Khi mở phiếu chi tiết, truyền `formID` qua navigation và để màn hình chi tiết truy vấn repository. Lợi ích:

- Bản ghi được sửa hoặc xóa ở scene khác vẫn được quan sát qua nguồn chung.
- Restore navigation chỉ cần một giá trị nhỏ, không serial hóa cả object.
- View không giữ một snapshot đã cũ và tự tuyên bố đó là dữ liệu thật.
- Test có thể thay repository bằng fake và kiểm tra đường tải theo ID.

Không phải mọi view đều cần database: những dữ liệu chỉ dùng để trình bày ngắn hạn có thể truyền trực tiếp dưới dạng value. Quyết định theo **yêu cầu nhất quán và vòng đời** của dữ liệu.

## 10. Identity, danh sách và nguy cơ gán nhầm state cho hàng

SwiftUI dựa vào **identity** để phân biệt các view khi danh sách thêm, xóa, di chuyển. Nếu dùng index như ID không ổn định hoặc tạo UUID mới mỗi lần render, state cục bộ của hàng có thể gắn nhầm bản ghi.

### 10.1. Dùng ID ổn định từ domain

```swift
import SwiftUI

struct StockRow: Identifiable, Equatable {
    let id: UUID
    let code: String
    var quantity: Int
}

struct StockListView: View {
    let rows: [StockRow]

    var body: some View {
        List(rows) { row in
            HStack {
                Text(row.code)
                Spacer()
                Text(String(row.quantity))
            }
        }
    }
}
```

`id` nên ổn định cho cùng một bản ghi, ví dụ do repository tạo khi ghi cục bộ. **Không** làm `var id: UUID { UUID() }` vì mỗi lần truy cập tạo ID khác, dẫn tới SwiftUI nghĩ hàng bị thay mới. Việc xóa/di chuyển dùng index để làm định danh có thể làm ô nhập, focus hoặc animation chạy ở sai hàng khi thứ tự thay đổi.

### 10.2. `.id(...)` có thể reset state có chủ đích

Khi chuyển editor từ phiếu A sang phiếu B, đôi khi cần tạo scope state mới theo `formID`. Có thể tổ chức hai destination riêng hoặc sử dụng identity đúng để SwiftUI khởi tạo state tương ứng. Nhưng không dùng `.id` ngẫu nhiên như “bản vá” cho lỗi đồng bộ; cần xác định khi nào data của editor được load, khi nào draft cũ phải discard/commit và khi nào yêu cầu bất đồng bộ trước đó phải hủy.

## 11. State bất đồng bộ: loading, lỗi, cancellation và MainActor

SwiftUI chỉ render **kết quả hiện tại**; việc gọi API, database và SDK cần được tổ chức thành tác dụng phụ có quản lý. Một tình huống điển hình: người dùng nhập từ khóa mới khi yêu cầu tìm kiếm cũ chưa trả về.

### 11.1. Model màn hình có hợp đồng rõ

```swift
import Foundation
import SwiftUI
import Observation

struct Product: Identifiable, Sendable {
    let id: String
    let name: String
}

protocol ProductSearching: Sendable {
    func search(query: String) async throws -> [Product]
}

enum SearchPhase {
    case idle
    case loading
    case content([Product])
    case failed
}

@MainActor
@Observable
final class ProductSearchModel {
    var query = ""
    private(set) var phase: SearchPhase = .idle

    private let searcher: any ProductSearching
    private var requestID = UUID()

    init(searcher: any ProductSearching) {
        self.searcher = searcher
    }

    func refresh() async {
        let currentID = UUID()
        requestID = currentID
        phase = .loading

        do {
            let products = try await searcher.search(query: query)
            try Task.checkCancellation()
            guard requestID == currentID else { return }
            phase = .content(products)
        } catch is CancellationError {
            if requestID == currentID {
                phase = .idle
            }
        } catch {
            guard !Task.isCancelled, requestID == currentID else { return }
            phase = .failed
        }
    }
}
```

`ProductSearchModel` là **nguồn chân lý của screen UI state** trong ví dụ, không phải nơi giữ danh sách hàng tồn đã commit. `@MainActor` bảo đảm các thao tác cập nhật state quan sát được diễn ra trên actor phù hợp với UI; repository có thể thực hiện mạng/I/O bằng cơ chế bất đồng bộ riêng.

**Hai tầng bảo vệ:** cancellation giúp dừng yêu cầu không cần nữa; `requestID` ngăn yêu cầu cũ (đã không còn là yêu cầu hiện tại) ghi đè nội dung mới nếu thao tác nguồn không dừng ngay. Khi một request cũ bị hủy sau request mới, không cho nó đặt phase của request mới về `.idle`.

### 11.2. View sở hữu model và gắn task với từ khóa

```swift
@MainActor
struct ProductSearchScreen: View {
    @State private var model: ProductSearchModel

    init(searcher: any ProductSearching) {
        _model = State(
            initialValue: ProductSearchModel(searcher: searcher)
        )
    }

    var body: some View {
        VStack {
            TextField("Tìm mặt hàng", text: $model.query)
            Group {
                switch model.phase {
                case .idle:
                    Text("Nhập tên mặt hàng")
                case .loading:
                    ProgressView()
                case .content(let products):
                    List(products) { product in
                        Text(product.name)
                    }
                case .failed:
                    Text("Chưa tải được danh sách. Hãy thử lại.")
                }
            }
        }
        .task(id: model.query) {
            await model.refresh()
        }
    }
}
```

Đây là mẫu dùng **Observation trên iOS hỗ trợ công cụ tương ứng**, với dependency `ProductSearching` do composition root truyền vào. `.task(id:)` khởi động lại yêu cầu khi `query` đổi và quản lý hủy task theo vòng đời view; các ký tự gõ liên tục có thể gây rất nhiều yêu cầu mạng. Trong sản phẩm, nên **debounce/throttle** ở một ranh giới được kiểm thử, giới hạn độ dài, và tránh gọi API với query rỗng nếu không có mục đích.

Chú ý: `@State` giữ model theo **identity của màn hình**. Nếu parent truyền một `searcher` mới trong khi SwiftUI giữ nguyên identity, model đã tạo có thể tiếp tục giữ dependency cũ. Nếu cần thay nguồn dữ liệu, xác định rõ chính sách cập nhật model hoặc thay identity theo feature; không suy rằng initializer được chạy lại là model sẽ bị thay.

### 11.3. Đừng làm việc nặng trong `body` hoặc setter Binding

`body` có thể được SwiftUI đánh giá lại nhiều lần; nó cần chủ yếu mô tả giao diện từ state. Không khởi chạy HTTP, ghi database hay khởi tạo camera ngay trong `body`.

| Công việc | Vị trí phù hợp | Lý do |
|---|---|---|
| Render trường nhập hoặc danh sách | `body` | Thuần mô tả UI |
| Tăng số lượng tạm | Handler `Button` thay `@State`/`@Binding` | Sự kiện người dùng |
| Tải dữ liệu theo ID màn hình | `.task(id:)` hoặc model có owner/cancellation | Gắn với nhu cầu của view |
| Ghi phiếu đã xác nhận | Use case/repository, transaction | Bảo vệ dữ liệu bền vững |
| Nhận callback camera | Adapter và cập nhật model trên main actor | Phân tách OS SDK với presentation |
| Đồng bộ sau khi rời màn hình | Outbox + cơ chế nền hợp lệ | Không phụ thuộc view còn mở |

`Task { ... }` được tạo trong `Button` là **task do ứng dụng tạo**, không tự nhận cùng ownership với `.task`. Nếu cần lưu dữ liệu quan trọng khi người dùng bấm Lưu, phải xác định rõ hậu điều kiện commit, cơ chế xử lý cancellation và phương án phục hồi sau process death; không hy vọng một task đang chạy trong RAM là đủ.

## 12. Dữ liệu lâu dài: nguồn chân lý nên là repository, không phải view

Trong ứng dụng **Kiểm Kê Nhanh**, dữ liệu phiếu có thể đọc/sửa từ nhiều màn hình, dùng khi mất mạng và đồng bộ khi hệ điều hành cho phép. Nếu chỉ viết:

```swift
@State private var savedForms: [InventoryForm] = []
```

rồi thêm một phần tử khi nhấn Lưu, đây mới là **thay đổi state trong RAM**. Nó không chứng minh dữ liệu được commit vào storage, không bảo đảm còn sau khi process kết thúc, và không giúp hai scene nhất quán.

### 12.1. Tách nguồn dữ liệu theo trách nhiệm

```mermaid
flowchart TB
    S1["Scene A: FormEditor / SwiftUI"] --> M1["EditorModel: draft + UI state"]
    S2["Scene B: InventoryList / SwiftUI"] --> M2["ListModel: filters + UI state"]
    M1 --> U["Use case: SaveInventory"]
    U --> R["InventoryRepository protocol"]
    M2 --> R
    IMPL["Repository implementation"] -. "implements" .-> R
    IMPL --> DB["Local DB: phiếu + outbox"]
    SYNC["Sync coordinator"] --> DB
    SYNC --> API["Backend API"]
    DB --> IMPL
```

**Hai loại state khác nhau:**

- `EditorModel` giữ `code`, `quantityText`, lỗi validation và trạng thái nút Lưu. Đây là state phiên chỉnh sửa.
- `InventoryRepository` giữ **bản ghi đã commit** và trạng thái đồng bộ; model UI đọc/quan sát nó. Đây là nguồn chân lý của dữ liệu nghiệp vụ.

Khi ghi thành công, repository phát thay đổi hoặc UI đọc lại dữ liệu đã commit; không cần mỗi scene tự chép danh sách vào singleton riêng. Với SwiftData, Core Data hoặc SQLite, cơ chế observation có thể khác nhau; mục tiêu vẫn là data layer bảo đảm tính nhất quán.

### 12.2. Hợp đồng kết quả lưu cục bộ

```swift
struct InventoryDraft: Sendable {
    let code: String
    let quantity: Int
}

enum SaveInventoryResult: Sendable {
    case savedLocally(formID: UUID)
    case invalidInput
    case storageUnavailable
}

protocol InventorySaving: Sendable {
    // Sau thành công, phiếu và outbox đã được commit cùng transaction.
    func save(_ draft: InventoryDraft) async -> SaveInventoryResult
}
```

Trong một implementation thực, cần quyết định có ném lỗi kỹ thuật hoặc trả enum lỗi đã chuẩn hóa, không trộn hai cơ chế thiếu nhất quán. Đoạn code nêu **hợp đồng nghiệp vụ**: `.savedLocally` chỉ xuất hiện sau commit bền vững. Lỗi mạng khi chưa đồng bộ không được biến thành `storageUnavailable` nếu phiếu đã lưu tốt trên thiết bị.

### 12.3. Outbox và trạng thái đồng bộ

```text
Người dùng bấm Lưu:
    validate draft
    transaction {
        insert form(id, code, quantity, status = PENDING)
        insert outbox(operationId, formId, action = CREATE)
    }
    UI: "Đã lưu trên thiết bị — Chờ đồng bộ"

Khi ứng dụng được phép thực thi và có điều kiện:
    đọc outbox
    gửi thao tác bằng operationId ổn định
    nếu server xác nhận: đánh dấu SYNCED
    nếu lỗi tạm thời: giữ PENDING và thử lại có kiểm soát
    nếu hết phiên/xung đột: ghi NEEDS_ATTENTION
```

Đây là **giả mã kiến trúc**. Tính idempotent phía server cần được thiết kế để gửi lại không tạo phiếu trùng khi server đã xử lý nhưng phản hồi bị mất. Với iOS, `BGTaskScheduler` hoặc API nền thích hợp **không hứa** được chạy đúng vào một mốc thời gian tùy ý; state UI phải mô tả sự thật đang chờ.

### 12.4. SwiftData và Core Data trong luồng khai báo

SwiftUI có thể kết nối với cơ chế observation của dữ liệu, ví dụ dùng `@Query` khi sử dụng SwiftData trên hệ điều hành hỗ trợ, hoặc `@FetchRequest` với Core Data trong dự án phù hợp. Các công cụ đó giúp **quan sát dữ liệu để render**, nhưng không thay thế hợp đồng lưu, migration, transaction và sync.

Ví dụ khái niệm:

```swift
// Minh họa hướng sử dụng SwiftData, yêu cầu iOS/SDK hỗ trợ:
// @Query(sort: \InventoryForm.createdAt) private var forms: [InventoryForm]
//
// InventoryForm phải là @Model được định nghĩa trong ứng dụng,
// modelContainer/context và lược đồ phải được cấu hình đúng.
```

Không đưa nguyên `ModelContext` vào mọi subview khi chúng chỉ cần `String` hoặc một ID; giữ trách nhiệm persistence trong ranh giới rõ và test độc lập. Với code cần hỗ trợ iOS cũ không có SwiftData, lựa chọn Core Data hoặc database khác theo yêu cầu thực tế.

## 13. Camera, quyền truy cập và trạng thái không do ứng dụng sở hữu

Quyền camera là **state do iOS quản lý**, không phải một boolean do SwiftUI tự quyết định. Lưu `@AppStorage("cameraGranted") = true` rồi tin giá trị đó sau khi người dùng đổi quyền trong Settings là sai.

Luồng đúng:

1. Khi người dùng chọn quét mã, adapter kiểm tra trạng thái quyền hiện tại qua AVFoundation.
2. Nếu chưa quyết định và điều kiện phù hợp, ứng dụng xin quyền qua API iOS; có `NSCameraUsageDescription` đúng.
3. Nếu được cấp, bắt đầu session theo vòng đời view/scene và queue phù hợp.
4. Nếu bị từ chối/hạn chế, ViewModel chuyển trạng thái có ý nghĩa; UI cho **nhập mã thủ công** nếu nghiệp vụ cho phép.
5. Khi scene trở lại active từ Settings, kiểm tra lại permission/hardware trước khi hiển thị nút Quét khả dụng.

```text
System authorization status --> Camera adapter --> CameraUiState --> SwiftUI
                                      |
                                      +--> View nhận sự kiện "thử quét"
```

Kết quả quét được chuyển thành **giá trị mã hàng**, sau đó use case kiểm tra nghiệp vụ; không đưa `AVCaptureSession`, `UIViewController` hay `NSError` trực tiếp vào domain model. Camera session không nên mở trong `body`; dùng owner có lifecycle, dừng khi view ẩn/scene inactive nếu không có lý do hợp lệ để tiếp tục.

## 14. Kiểm thử truyền dữ liệu và source of truth

### 14.1. Ma trận kiểm thử theo ranh giới

| Mức | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Unit – pure state** | Tăng/giảm số lượng, validation | Giá trị và kết quả đúng, không cần SwiftUI runtime |
| **Unit – ViewModel** | Fake repository trả save success/failure | UI state chính xác; không báo saved trước commit |
| **Unit – async** | Response tìm kiếm cũ đến sau response mới | Kết quả cũ không ghi đè state mới |
| **Component – Binding** | TextField con thay `@Binding` | Cha và sibling đọc cùng giá trị, không tạo bản sao |
| **Component – read-only input** | Con chỉ nhận `let` | Con không có đường sửa state ngoài hợp đồng |
| **View identity** | Đổi `id` bản ghi, reorder list | Focus/edit state gắn đúng record, không mất tùy tiện |
| **Environment/Preview** | Render view thiếu dependency | Preview/test có injection hoặc fallback rõ, không crash không mong muốn |
| **Integration – persistence** | Save form rồi khởi tạo lại repository | Database có phiếu và outbox bền vững |
| **Integration – conflict** | Hai scene cùng sửa một form | Có version/merge hoặc UI yêu cầu giải quyết |
| **Integration – network** | Backend đã ghi nhưng ACK bị mất | Retry cùng operation ID, không duplicate |
| **Device – lifecycle** | Đổi tab, đóng sheet, scene inactive | Hủy/pause tài nguyên UI đúng, giữ dữ liệu bền vững |
| **Device – permission** | Thu hồi camera trong Settings | UI phản ánh quyền thực và có fallback |
| **Device – restore** | Background, hệ thống kill, mở lại | Phiếu đã commit còn; scene state chỉ khôi phục khi OS có dữ liệu |
| **Release** | Bản production trên iPhone/iPad | Không leak SDK, đúng target, đúng nguồn backend và permission |

### 14.2. Unit test bằng fake repository

Với model nhận dependency qua initializer, có thể cấp một fake để kiểm thử mà không gọi network hay camera:

```swift
struct FakeProductSearcher: ProductSearching {
    let items: [Product]

    func search(query: String) async throws -> [Product] {
        items.filter { $0.name.localizedCaseInsensitiveContains(query) }
    }
}

@MainActor
func exampleModelTest() async {
    let fake = FakeProductSearcher(items: [
        Product(id: "1", name: "Mã SP-001"),
        Product(id: "2", name: "Phiếu SP-002")
    ])
    let model = ProductSearchModel(searcher: fake)
    model.query = "SP-001"

    await model.refresh()

    // Trong XCTest thật, dùng XCTAssert và pattern matching phase.
    if case .content(let products) = model.phase {
        assert(products.count == 1)
        assert(products[0].id == "1")
    } else {
        assertionFailure("Kỳ vọng dữ liệu sau khi tìm kiếm")
    }
}
```

Đây là **hàm kiểm chứng minh họa** đặt cùng module/test target với các kiểu từ mục 11; không phải một test suite XCTest đầy đủ. Để thử race/cancellation, fake nên dùng continuation/điều khiển thời gian có kiểm soát thay vì ngủ ngẫu nhiên; kích hoạt hai request và trả phản hồi theo thứ tự ngược.

### 14.3. Đừng chỉ chụp snapshot UI

Snapshot test giúp phát hiện thay đổi thị giác, nhưng không chứng minh dữ liệu chỉ có một nguồn chân lý. Cần thêm test **luồng sự kiện** (con sửa → cha cập nhật → sibling phản ánh), **state khi đổi identity**, **save thất bại không báo thành công**, **restore từ database**, và **thực thi task/callback sau khi view đóng**.

Kiểm thử bản địa hóa và accessibility: TextField có label rõ, lỗi validation hiển thị gần trường, VoiceOver đọc được tình trạng lưu/đồng bộ, dynamic type không che nút Lưu và thông điệp không chỉ truyền bằng màu.

## 15. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi view con có `@State` riêng cho cùng giá trị | Hai số liệu khác nhau | Nâng state lên owner chung, truyền `@Binding` hoặc input |
| Dùng `@Binding` cho mọi thuộc tính chỉ đọc | Component có quyền sửa không cần thiết | Dùng `let` cho read-only input |
| Tự khởi tạo `ObservableObject` trong `@ObservedObject` | Object bị tạo lại ngoài ý muốn | Owner dùng `@StateObject`, con dùng `@ObservedObject` |
| Dùng `@StateObject` cho model do nơi khác sở hữu mà không xét identity | Giữ model cũ khi dependency/ID đổi | Xác định owner và vòng đời model rõ |
| Trộn wrapper Observation mới và Combine cũ tùy tiện | Update không theo dõi như dự kiến, khó tương thích OS | Chọn cơ chế observation nhất quán theo deployment target |
| Đẩy mọi dữ liệu vào `@EnvironmentObject` | Dependency ẩn, khó preview/test | Inject theo feature, dùng init/binding khi hợp lý |
| Có cả `@State draft` và `@Binding source` nhưng không định nghĩa commit | Người dùng nhập một giá trị, dữ liệu thật khác | Phân biệt draft với bản đã lưu và điểm commit |
| Lưu total/màu/lỗi suy ra như state riêng | Quên cập nhật dẫn đến dữ liệu lệch | Tính giá trị suy ra từ nguồn chuẩn |
| Dùng `UUID()` mới làm row ID mỗi lần render | State/focus hàng bị reset | ID ổn định từ domain/repository |
| Khởi chạy HTTP/camera trong `body` | Lặp tác dụng phụ theo render | Đưa sang task/adapter có owner và cancellation |
| Không kiểm tra kết quả network đến muộn | Kết quả cũ ghi đè trạng thái mới | Cancellation + request identity nếu cần |
| Ghi phiếu vào `@State` rồi báo “đã lưu” | Mất dữ liệu khi view/process biến mất | Transaction database trước khi báo thành công |
| Dùng `@SceneStorage` làm nguồn nháp quan trọng duy nhất | Không đảm bảo khôi phục trong mọi tình huống | Autosave nháp vào storage bền vững |
| Lưu token trong `@AppStorage` | Không đáp ứng bảo vệ bí mật mong muốn | Keychain/chính sách bảo mật phù hợp |
| Coi quyền camera là bool của view | UI sai sau thay đổi Settings | Kiểm tra authorization status hiện tại |
| Gắn đồng bộ với view đang mở | Không đồng bộ được khi đóng view hoặc app bị suspend | Outbox và cơ chế background hợp lệ |

## 16. Bài tập tình huống: thiết kế lại màn hình kiểm kê SwiftUI

### Đề bài

Ứng dụng **Kiểm Kê Nhanh** viết bằng SwiftUI, chạy trên iPhone và iPad. Nhân viên nhập mã hàng, số lượng, xem danh sách phiếu đã lưu, quét bằng camera nếu có quyền và đồng bộ khi có mạng. Nhân viên có thể mở hai cửa sổ trên iPad: cửa sổ A nhập phiếu, cửa sổ B xem danh sách.

Nhóm hiện triển khai:

```swift
struct InventoryScreen: View {
    @State private var code = ""
    @State private var quantity = 1
    @State private var savedForms: [String] = []

    var body: some View {
        VStack {
            CodeField() // CodeField có @State code riêng.
            Button("Lưu") {
                savedForms.append(code)
                Task {
                    await upload(code, quantity)
                }
            }
            Text("Đã lưu " + String(savedForms.count) + " phiếu")
        }
    }
}
```

Tình huống thực tế:

- Khi nhân viên nhập mã trong `CodeField`, giá trị `code` ở cha vẫn rỗng.
- Đóng màn hình rồi mở lại làm danh sách phiếu trống.
- Server có thể đã ghi nhưng phản hồi bị mất, gây phiếu trùng khi gửi lại.
- Sau khi chuyển sang Settings và thu hồi quyền camera, màn hình vẫn cho quét vì đã lưu `cameraGranted = true`.
- Hai cửa sổ iPad hiển thị số phiếu khác nhau; người dùng tưởng một cửa sổ làm mất dữ liệu của cửa sổ kia.
- Khi tìm kiếm, response của truy vấn cũ đôi khi tới muộn và ghi đè dữ liệu mới.

Hãy:

1. **Phân loại state:** giá trị mã/số lượng đang nhập, lỗi validation, phiếu đã lưu, trạng thái đồng bộ, tab đang chọn, quyền camera và danh sách tìm kiếm.
2. **Chỉ định owner:** view, màn hình/ViewModel, scene, app preferences, repository/database hay OS.
3. **Sửa luồng cha–con:** cho `CodeField` nhận `@Binding String` hoặc một `@Bindable` model có owner rõ.
4. **Chọn mô hình quan sát:** đề xuất cách triển khai hỗ trợ iOS 16 với `ObservableObject`, và cách triển khai dùng Observation trên iOS 17+; nêu trách nhiệm của `@StateObject`, `@ObservedObject`, `@State`, `@Bindable`.
5. **Thiết kế kết quả lưu:** `InvalidInput`, `SavedLocally`, `StorageFailed`, `PendingSync`, `Synced`, `Conflict`; nêu khi nào UI được hiện mỗi thông điệp.
6. **Tách persistence:** repository commit form + outbox cùng transaction; sync dùng operation ID bền vững và idempotency phía server.
7. **Thiết kế đa cửa sổ:** tab mỗi scene có thể riêng, nhưng danh sách phiếu là dữ liệu chung có một nguồn chân lý.
8. **Xử lý quyền và async:** kiểm tra lại quyền camera, hủy/đánh dấu request tìm kiếm theo ID, không cập nhật view đã rời.
9. Đề xuất **hai unit test, hai integration test và bốn thử nghiệm thiết bị/đa cửa sổ**.

### Gợi ý tự đối chiếu

**Chẩn đoán:** `CodeField` đang giữ bản sao `@State` thay vì binding; `savedForms` chỉ ở RAM; `Task` trong Button không bảo đảm đồng bộ nền; upload có thể gửi lại thành thao tác mới; quyền camera bị cache sai; hai scene tự giữ danh sách khác nhau; response tìm kiếm không kiểm tra phiên yêu cầu.

**Sơ đồ đề xuất:**

```text
SwiftUI CodeField:
    @Binding code hoặc @Bindable draftModel

InventoryEditorModel:
    code, quantityText, validation, saveUiState
    nhận sự kiện và gọi SaveInventoryUseCase

SaveInventoryUseCase:
    validate -> InventoryRepository.saveLocally

InventoryRepository (nguồn chân lý):
    transaction { insert form; enqueue outbox(operationId) }
    stream danh sách/trạng thái cho mọi scene

InventoryListModel:
    filter, load state; quan sát repository

SyncCoordinator:
    đọc outbox, gửi với operationId cố định
    xác nhận -> synced; lỗi tạm -> pending; xung đột -> xử lý
```

**Mô hình wrapper:** iOS 16 có thể dùng `@StateObject` tại owner và `@ObservedObject` tại con; iOS 17+ có thể dùng `@State` sở hữu model `@Observable`, `@Bindable` tại con khi cần binding. Các lựa chọn phải phù hợp deployment target, vòng đời và cách inject model.

**Kiểm thử:** unit test `CodeField` thay đổi mã đúng nguồn ở cha; unit test model không nhận response tìm kiếm cũ; integration test commit form+outbox và gửi lặp sau mất ACK; thiết bị kiểm tra mất mạng rồi mở lại, thu hồi quyền camera, hai scene thay đổi dữ liệu và thay ID khi đang tải.

## 17. Checklist và kết luận

Trước khi dùng một property wrapper hoặc truyền model vào SwiftUI view, hãy tự hỏi:

1. **Nguồn chân lý là gì?** Một field có một owner chuẩn hay đang có hai bản sao không đồng bộ?
2. **Ai cần sửa?** Component chỉ đọc nhận giá trị; component được sửa nhận Binding hoặc API hành động có kiểm soát.
3. **Ai tạo và giữ object?** Dùng `@StateObject`/`@ObservedObject` hoặc `@State`/`@Bindable` theo mô hình observation và deployment target.
4. **Environment có cần thiết?** Chỉ chia sẻ phụ thuộc đủ rộng, cung cấp đầy đủ trong preview/test, tránh global state khó theo dõi.
5. **Có đang lưu dữ liệu suy ra làm state riêng?** Nếu có, kiểm tra nguy cơ lệch và ưu tiên tính lại.
6. **Identity có ổn định?** `ForEach` có ID thật, điều hướng theo record ID, không tạo UUID mới mỗi render.
7. **Tác dụng phụ được đặt đúng chỗ?** Không network/camera/DB trong `body` hoặc Binding setter.
8. **Async có cancellation và chống stale result?** Đúng main actor, trạng thái lỗi và loading không bị request cũ sửa.
9. **State sống qua vòng đời nào?** View/scene chỉ giữ UI nhỏ; dữ liệu đã lưu và nháp quan trọng có persistence riêng.
10. **Các scene có chia sẻ dữ liệu đúng không?** Cùng repository nhưng không buộc tab/navigation của hai cửa sổ giống nhau.
11. **Quyền và đồng bộ phản ánh hệ thống thật?** Không tin cờ permission cũ, không nói “đã đồng bộ” trước ACK.
12. **Đã kiểm thử từ logic tới thiết bị chưa?** Binding, identity, lifecycle, offline, camera, đa cửa sổ và phát hành.

**Điểm cần nhớ:** Trong SwiftUI, câu hỏi quyết định không phải “nên dùng wrapper nào ở mọi nơi?” mà là **ai sở hữu dữ liệu, ai được sửa, cần tồn tại trong bao lâu và điều gì là nguồn chân lý**. `@State` cho state cục bộ, `@Binding` truyền khả năng sửa, các cơ chế Observation/ObservableObject giúp view theo dõi model, còn repository/database giữ dữ liệu nghiệp vụ cần bền vững. Khi các ranh giới rõ ràng, SwiftUI có thể render lại, view có thể bị tạo lại và người dùng có thể mở nhiều scene mà không làm sai lệch công việc đã lưu.
