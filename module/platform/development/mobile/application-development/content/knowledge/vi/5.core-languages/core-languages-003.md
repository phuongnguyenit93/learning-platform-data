# Swift với optional, struct, enum và protocol

## 1. Swift trong phát triển ứng dụng iOS

Swift là ngôn ngữ chủ đạo để xây dựng nhiều ứng dụng cho iOS bằng **SwiftUI**, **UIKit** và các SDK của Apple. Khi phát triển ứng dụng di động, người lập trình phải biểu diễn thông tin có thể thiếu, dữ liệu được trao đổi giữa các màn hình, trạng thái tải và đồng bộ, cũng như ranh giới giữa logic nghiệp vụ và API hệ điều hành. Bốn công cụ ngôn ngữ **optional**, **struct**, **enum** và **protocol** giúp giải quyết trực tiếp những vấn đề đó.

Trong chương **Ngôn ngữ nền tảng** thuộc module **MOBILE_APPLICATION_DEVELOPMENT**, mục tiêu không chỉ là học cú pháp Swift mà còn biết áp dụng chúng vào thiết kế, kiểm thử và phát hành ứng dụng Android/iOS: quản lý vòng đời, quyền truy cập, dữ liệu offline và tác vụ nền. Swift chủ yếu phục vụ phần iOS trong bối cảnh này; nếu ứng dụng có Android, nhóm còn phải lựa chọn Kotlin hoặc một giải pháp chia sẻ/đa nền tảng và xác định ranh giới tích hợp SDK riêng cho từng hệ điều hành.

Sau bài học, người học có thể:

- Đọc và xử lý `nil` an toàn với optional binding, `guard let`, optional chaining và nil-coalescing.
- Dùng `struct` để mô hình hóa dữ liệu có **value semantics**, kiểm soát việc thay đổi với `let`, `var` và `mutating`.
- Dùng `enum` cho tập trạng thái hữu hạn, nhận giá trị đi kèm từng trường hợp và xử lý `switch` đầy đủ.
- Định nghĩa `protocol` để tách hợp đồng nghiệp vụ khỏi API mạng, lưu trữ hoặc SDK iOS; biết khi nào dùng `any`, generic hay `some`.
- Kết hợp cả bốn khái niệm trong một luồng ứng dụng có tải dữ liệu, mất kết nối và xử lý kết quả bất đồng bộ.

### Bốn khái niệm nhìn qua một màn hình đơn hàng

| Nhu cầu trong ứng dụng | Tính năng Swift | Ví dụ |
| --- | --- | --- |
| Địa chỉ phụ có thể không tồn tại | **Optional** | `var apartment: String?` |
| Một đơn hàng có mã, tiêu đề, thời điểm | **Struct** | `struct Order` |
| Yêu cầu có thể đang tải, rỗng, thành công hoặc lỗi | **Enum** | `enum OrdersState` |
| Màn hình cần nguồn đơn hàng nhưng không phụ thuộc HTTP cụ thể | **Protocol** | `protocol OrdersRepository` |

Một cấu trúc tốt thường dùng **struct cho dữ liệu**, **enum cho tập trường hợp**, **optional cho sự có/không của giá trị** và **protocol cho hợp đồng thay thế được**. Đây là chỉ dẫn thiết kế, không phải quy tắc tuyệt đối.

## 2. Optional: biểu diễn giá trị có thể vắng mặt

### 2.1. Ý nghĩa của dấu hỏi `?`

Swift phân biệt rõ kiểu `String` với kiểu `String?`:

~~~swift
let orderCode: String = "DH-1024"
var deliveryNote: String? = nil

deliveryNote = "Giao ở quầy lễ tân"
// deliveryNote vẫn có kiểu String?, dù lúc này chứa chuỗi.
~~~

`String` phải có giá trị chuỗi hợp lệ; `String?` có thể chứa một `String` **hoặc** `nil`. Về mặt khái niệm, optional là một enum tổng quát:

~~~swift
// Hình thức khái niệm, không cần định nghĩa lại trong dự án:
enum Optional<Wrapped> {
    case none
    case some(Wrapped)
}
~~~

Swift hỗ trợ cả `Optional<String>` và cú pháp ngắn `String?`. `nil` không giống chuỗi rỗng `""`, số `0` hoặc danh sách `[]`. Ví dụ, vị trí không thu được (`Location? == nil`) không có nghĩa vị trí ở tọa độ (0, 0).

### 2.2. Vì sao API iOS trả về optional?

Có những phép toán vốn **có khả năng thất bại mà chưa cần coi là lỗi hệ thống**, chẳng hạn chuyển một chuỗi thành số, tìm phần tử, hoặc tạo URL từ chuỗi:

~~~swift
let quantity: Int? = Int("25")   // Optional(25)
let invalid: Int? = Int("hai")   // nil

let url = URL(string: "https://example.com/orders")
let first = ["A", "B"].first    // String?
~~~

Ngoài ra, trường dữ liệu từ API có thể vắng mặt, người dùng chưa chọn ảnh hoặc SDK chưa cung cấp vị trí. Optional buộc người gọi quyết định cách xử lý tình huống này trước khi sử dụng giá trị như một kiểu không optional.

### 2.3. Cần tránh force unwrap `!`

~~~swift
let text: String? = nil
// print(text!)  // Runtime trap nếu text là nil.
~~~

`!` sau một optional là **force unwrap**. Nó hợp lý ở một vài vị trí rất có kiểm soát khi đã chứng minh chắc chắn giá trị không nil, nhưng nguy hiểm với dữ liệu người dùng, API mạng, cảm biến và trạng thái quyền: các nguồn này có thể thay đổi ngoài dự đoán của giao diện. Trong ví dụ đào tạo, ưu tiên các cách an toàn ở phần sau.

Đừng nhầm dấu `!` khi *unwrap* với toán tử phủ định Bool (ví dụ `!isLoading`). Tên kiểu `String!` còn có thể gặp ở các API kết nối với Objective-C hoặc IBOutlet; đây là **implicitly unwrapped optional**, vẫn có thể gây lỗi runtime khi truy cập lúc chưa có giá trị và không nên dùng để tránh xử lý nil.

## 3. Xử lý optional an toàn theo ngữ cảnh

### 3.1. `if let`: xử lý khi có giá trị

~~~swift
let rawCode: String? = "123"

if let rawCode {
    print("Mã đơn:", rawCode)
} else {
    print("Chưa có mã đơn")
}
~~~

Cú pháp binding rút gọn dùng từ Swift 5.7. Với phong cách tường minh, có thể viết `if let code = rawCode { ... }`. Binding tạo giá trị không optional trong phạm vi nhánh `if`; bên ngoài, biến gốc vẫn là optional.

Có thể kết hợp nhiều điều kiện:

~~~swift
let input: String? = "12"

if let input, let count = Int(input), count > 0 {
    print("Số lượng hợp lệ:", count)
} else {
    print("Số lượng phải là số nguyên dương")
}
~~~

Dùng `if let` khi **nhánh có giá trị và nhánh không có giá trị đều đáng xử lý** ngay tại vị trí hiện tại.

### 3.2. `guard let`: loại trường hợp không hợp lệ từ sớm

~~~swift
func formattedPhone(_ input: String?) -> String {
    guard let input, !input.isEmpty else {
        return "Chưa có số điện thoại"
    }
    return "Liên hệ: " + input
}
~~~

`guard` yêu cầu nhánh `else` rời khỏi phạm vi hiện tại bằng `return`, `throw`, `break` hoặc `continue` theo hoàn cảnh. Nhờ vậy phần xử lý chính không bị lồng sâu trong nhiều khối `if`. Đây là mẫu rất hữu ích khi kiểm tra dữ liệu đầu vào trước khi gọi API.

### 3.3. Nil-coalescing `??`: giá trị dự phòng

~~~swift
let recipientName: String? = nil
let displayName = recipientName ?? "Người nhận chưa xác định"

let retryLimit: Int? = 3
let limit = retryLimit ?? 1
~~~

`??` chỉ dùng giá trị bên phải khi bên trái là `nil`. Giá trị dự phòng cần **đúng ý nghĩa nghiệp vụ**: đặt tọa độ mặc định (0, 0), giá đơn hàng bằng 0 hay trạng thái “Đã giao” chỉ để loại bỏ nil có thể tạo dữ liệu sai.

### 3.4. Optional chaining `?.`: truy cập nhiều cấp

~~~swift
struct Address {
    let street: String
    let apartment: String?
}

struct Customer {
    let name: String
    let address: Address?
}

let customer = Customer(name: "Linh", address: nil)
let street: String? = customer.address?.street
let apartmentText = customer.address?.apartment ?? "Không ghi căn hộ"
~~~

Chuỗi `customer.address?.street` trả về optional dù `street` trong `Address` là một `String` không optional, bởi vì `address` có thể là nil. Nếu nhiều cấp đều optional, Swift truyền kết quả nil qua chuỗi; không cần ép truy cập thủ công từng cấp.

### 3.5. `map` và `flatMap` của Optional

~~~swift
let raw: String? = "  DH-1024  "
let normalized: String? = raw.map {
    $0.trimmingCharacters(in: .whitespacesAndNewlines)
}

let countText: String? = "42"
let count: Int? = countText.flatMap { Int($0) }
~~~

`map` biến đổi giá trị bên trong optional nếu có, nếu không giữ nil. `flatMap` hữu ích khi hàm biến đổi **cũng trả về optional**, như `Int(String)`, vì tránh tạo optional lồng nhau không cần thiết. Dùng cách này cho biến đổi đơn giản; đừng nhồi toàn bộ logic xác thực vào một chuỗi gọi khó đọc.

## 4. Optional không thay thế trạng thái lỗi

Một trong những lỗi thiết kế thường gặp là gộp tất cả trường hợp “không có kết quả” thành `nil`.

~~~swift
struct LookupOrder {
    let id: String
}

protocol OrderLookup {
    // Có kết quả: tìm thấy đơn; nil: truy vấn thành công nhưng không tìm thấy.
    // throw: mất kết nối, lỗi xác thực, dịch vụ không đáp ứng...
    func findOrder(id: String) async throws -> LookupOrder?
}
~~~

Ở ví dụ này, `LookupOrder?` diễn đạt **có/không tìm thấy đơn**, còn `throws` diễn đạt **thao tác có thể thất bại**. `OrderLookup` mô tả hợp đồng để implementation thực hiện cách tra cứu phù hợp. Không dùng `try?` ở những chỗ cần phân biệt lỗi mạng, quyền truy cập và dữ liệu không tồn tại:

~~~swift
// try? chuyển lỗi thrown thành nil; chỉ hợp lý nếu chấp nhận bỏ thông tin lỗi.
// let order = try? await repository.findOrder(id: "DH-1024")
~~~

Với JSON, một trường optional có thể được giải mã thành nil nếu trường vắng mặt hoặc có giá trị `null`:

~~~swift
import Foundation

struct CustomerResponse: Decodable {
    let id: String
    let phone: String?
}

let json = Data(#"{"id":"C-01","phone":null}"#.utf8)
let customer = try JSONDecoder().decode(CustomerResponse.self, from: json)
print(customer.phone as Any)  // nil
~~~

Nếu API yêu cầu phân biệt rõ trường **không được gửi** với trường **được gửi là null** (ví dụ PATCH), một `String?` đơn giản chưa đủ diễn đạt ba trạng thái *absent / null / value*. Khi đó cần mô hình hoặc logic giải mã riêng theo hợp đồng backend.

Cũng cần phân biệt `nil` với **quyền bị từ chối**. Nếu Core Location chưa trả tọa độ, nguyên nhân có thể là thiếu quyền, dịch vụ vị trí bị tắt, chưa có fix GPS hoặc yêu cầu bị hủy. Chỉ lưu `CLLocation?` sẽ không nói được nguyên nhân nào đã xảy ra; nên có một kiểu kết quả/trạng thái rõ ràng.

## 5. Struct: mô hình dữ liệu với value semantics

### 5.1. Khai báo dữ liệu có ý nghĩa

~~~swift
import Foundation

struct Order: Identifiable, Codable, Equatable {
    let id: UUID
    let code: String
    var note: String?
    let createdAt: Date
}

let order = Order(
    id: UUID(),
    code: "DH-1024",
    note: nil,
    createdAt: Date()
)
~~~

Một `struct` định nghĩa kiểu dữ liệu có các thuộc tính và phương thức. Trong ví dụ:

- `Identifiable` cung cấp định danh `id` hữu ích khi hiển thị danh sách SwiftUI.
- `Codable` kết hợp `Encodable` và `Decodable` để hỗ trợ mã hóa/giải mã; Swift có thể tự tổng hợp khi các thuộc tính phù hợp.
- `Equatable` cho phép so sánh bằng `==`; trường hợp này cũng có thể được tổng hợp tự động.

Khả năng tổng hợp không giải quyết việc **hợp đồng JSON có tên trường khác** hoặc kiểu ngày tháng không khớp. Khi đó cần `CodingKeys`, cấu hình decoder hoặc mã chuyển đổi riêng.

### 5.2. `let`, `var` và `mutating`

~~~swift
struct Counter {
    private(set) var count: Int = 0

    mutating func increment() {
        count += 1
    }

    func description() -> String {
        "Đã đếm \(count) lần"
    }
}

var first = Counter()
first.increment()

let fixed = Counter()
// fixed.increment()  // Không thể thay đổi struct lưu trong let.
~~~

Với struct, phương thức làm thay đổi `self` hoặc thuộc tính được khai báo `mutating`. Biến khai báo `let` giữ một giá trị struct bất biến ở cấp đối tượng: kể cả thuộc tính bên trong khai báo `var`, không thể gọi phương thức `mutating` trên giá trị `let` đó.

`private(set)` cho phép đọc từ bên ngoài nhưng chỉ thay đổi trong phạm vi setter được phép. Trong thực tế, dùng nó để giới hạn nơi cập nhật state hoặc dữ liệu.

### 5.3. Sao chép giá trị khác chia sẻ tham chiếu

~~~swift
struct Draft {
    var note: String
}

var original = Draft(note: "Giao trước 17 giờ")
var copy = original
copy.note = "Giao tại quầy"

// original.note vẫn là "Giao trước 17 giờ".
~~~

Đây là **value semantics**: thay đổi bản sao không thay đổi bản gốc. `struct` khác với `class`, nơi biến có thể cùng trỏ đến một instance và thấy thay đổi từ nhau.

Swift dùng các tối ưu như **copy-on-write** cho một số kiểu chuẩn (`Array`, `Dictionary`, `String`), vì vậy “sao chép giá trị” không có nghĩa mọi byte bộ nhớ luôn được sao chép ngay lập tức. Điều quan trọng là hành vi quan sát được giữa các giá trị độc lập.

**Lưu ý:** nếu struct chứa một tham chiếu đến đối tượng class có thể thay đổi, hai bản sao struct có thể vẫn chia sẻ đối tượng đó. Vì vậy “struct luôn sao chép sâu mọi dữ liệu” là kết luận sai.

### 5.4. Khi nào chọn struct, khi nào chọn class?

| Tiêu chí | Struct | Class |
| --- | --- | --- |
| Ngữ nghĩa chính | Giá trị | Định danh đối tượng và tham chiếu |
| Kế thừa | Không kế thừa class | Hỗ trợ kế thừa |
| Cập nhật giá trị | `mutating` và `var` | Có thể thay đổi thuộc tính trên instance dùng chung |
| Mục đích điển hình | DTO, request, state, tọa độ, bản nháp | Đối tượng có identity/vòng đời, ViewModel hoặc adapter nhất định |
| Rủi ro cần quản lý | Struct chứa reference mutable, sao chép dữ liệu lớn | Shared mutable state, vòng tham chiếu mạnh, luồng chạy |

Trong SwiftUI, các `View` thường là struct; giao diện được mô tả từ dữ liệu và hệ thống có thể dựng lại view khi state đổi. Đừng lưu side effect lâu dài trong một `View` chỉ vì nó đang hiển thị: view có thể được tạo lại theo vòng đời giao diện.

## 6. Enum: mô hình tập trường hợp hữu hạn

### 6.1. Enum với raw value

~~~swift
enum OrderStatus: String, CaseIterable {
    case new = "NEW"
    case delivering = "DELIVERING"
    case delivered = "DELIVERED"
}

let status = OrderStatus(rawValue: "DELIVERING")
print(status as Any)               // Optional(OrderStatus.delivering)
print(OrderStatus.allCases.count)  // 3
~~~

`rawValue` hữu ích khi map giá trị đơn giản từ dữ liệu bên ngoài. Khởi tạo từ raw value luôn trả optional vì chuỗi nhận được có thể không thuộc tập case được khai báo. Đừng ép `OrderStatus(rawValue: raw)!` với dữ liệu từ backend: server có thể thêm trạng thái mới.

`CaseIterable` có thể tự tổng hợp `allCases` cho enum có các trường hợp phù hợp và **không có associated value**; enum có associated value thường phải cung cấp danh sách thủ công nếu thật sự cần liệt kê.

### 6.2. Enum với associated value

Raw value là một giá trị cố định gắn với case; **associated value** mang dữ liệu cụ thể của mỗi lần xảy ra case.

~~~swift
struct OrderSummary: Equatable {
    let code: String
    let title: String
}

enum OrdersState: Equatable {
    case idle
    case loading
    case empty
    case loaded([OrderSummary])
    case failed(message: String)
}
~~~

`OrdersState.loaded([OrderSummary])` nói rõ màn hình đã tải được dữ liệu cụ thể; `failed(message:)` mang nội dung lỗi để hiển thị. Điều này tránh những tổ hợp cờ `isLoading = true`, `isError = true`, `isSuccess = true` không có ý nghĩa rõ.

### 6.3. `switch` kiểm tra đầy đủ trường hợp

~~~swift
func statusText(for state: OrdersState) -> String {
    switch state {
    case .idle:
        return "Chưa tải đơn hàng"
    case .loading:
        return "Đang tải"
    case .empty:
        return "Chưa có đơn hàng"
    case .loaded(let orders):
        return "Có \(orders.count) đơn hàng"
    case .failed(let message):
        return message
    }
}
~~~

Swift yêu cầu `switch` bao phủ đầy đủ các trường hợp. Khi thêm case mới, trình biên dịch có thể giúp phát hiện nơi xử lý chưa hoàn tất. Không nên dùng `default` một cách máy móc với enum thuộc quyền kiểm soát của mình, vì nó có thể che việc quên thiết kế hành vi cho case mới.

### 6.4. Enum cho trạng thái nghiệp vụ

~~~swift
enum SyncStatus: Equatable {
    case pending
    case uploading(progress: Double?)
    case confirmed(receiptID: String)
    case failed(retryable: Bool, reason: String)
}
~~~

Ví dụ, `uploading(progress: nil)` có nghĩa là đang gửi nhưng chưa có tỷ lệ tiến độ đáng tin; `confirmed(receiptID:)` chỉ xuất hiện sau khi có xác nhận thực từ hệ thống. Enum giúp UI diễn đạt rõ **đã lưu cục bộ** và **đã xác nhận trên máy chủ** là hai mốc khác nhau.

Nếu một màn hình **đã có dữ liệu cũ và đang refresh**, thay vì ép mọi tình huống vào một enum đơn, có thể kết hợp kiểu nội dung với thuộc tính cập nhật:

~~~swift
struct OrdersScreenState {
    var content: OrdersState = .idle
    var isRefreshing = false
    var lastUpdatedAt: Date?
}
~~~

Tập hợp nhiều giá trị cần có **bất biến** rõ: ví dụ `isRefreshing` chỉ có ý nghĩa nếu đang tải cập nhật; khi refresh lỗi vẫn giữ dữ liệu cũ và hiển thị cảnh báo. Enum không tự loại bỏ mọi trạng thái vô lý nếu ta kết hợp các field tùy tiện.

## 7. Protocol: định nghĩa hợp đồng thay vì phụ thuộc triển khai

### 7.1. Protocol mô tả yêu cầu

~~~swift
import Foundation

struct DeliveryProof: Codable, Identifiable {
    let id: UUID
    let orderCode: String
    let note: String?
}

protocol ProofRepository {
    func saveLocally(_ proof: DeliveryProof) async throws
    func loadPending() async throws -> [DeliveryProof]
}
~~~

`ProofRepository` cho biết **lớp sử dụng có thể yêu cầu điều gì**, không quyết định dữ liệu được lưu bằng SQLite, SwiftData, Core Data, tệp hay một cơ chế khác. Một implementation thực thi protocol:

~~~swift
actor DemoProofRepository: ProofRepository {
    private var pending: [UUID: DeliveryProof] = [:]

    func saveLocally(_ proof: DeliveryProof) async throws {
        pending[proof.id] = proof
    }

    func loadPending() async throws -> [DeliveryProof] {
        Array(pending.values)
    }
}
~~~

Actor ở đây giúp cô lập trạng thái `pending` khi nhiều tác vụ bất đồng bộ truy cập. **Đây là kho nhớ minh họa, không lưu bền vững:** dữ liệu mất khi process kết thúc. Ứng dụng yêu cầu offline thật phải thay bằng repository dùng cơ chế lưu trữ bền vững, transaction và hàng đợi đồng bộ thích hợp.

### 7.2. Protocol có property và yêu cầu `mutating`

~~~swift
protocol Resettable {
    var isEmpty: Bool { get }
    mutating func reset()
}

struct SearchFilter: Resettable {
    var keyword: String = ""

    var isEmpty: Bool { keyword.isEmpty }

    mutating func reset() {
        keyword = ""
    }
}
~~~

Trong protocol, `{ get }` yêu cầu khả năng đọc, còn `{ get set }` yêu cầu cả đọc/ghi. Nếu phương thức cần thay đổi một kiểu giá trị conform protocol, yêu cầu đó phải được khai báo `mutating` trong protocol. Class conform protocol có thể triển khai phương thức tương ứng mà không dùng từ khóa `mutating`.

### 7.3. Dependency injection qua protocol

Một màn hình đơn hàng nên biết nó cần **lấy danh sách đơn**, nhưng không nên biết HTTP client cụ thể hoặc cách đọc cache:

~~~swift
struct OrderInfo: Equatable {
    let code: String
}

protocol OrderSource {
    func fetch() async throws -> [OrderInfo]
}

struct OrdersUseCase {
    let source: any OrderSource

    func execute() async throws -> [OrderInfo] {
        try await source.fetch()
    }
}
~~~

`any OrderSource` chỉ một giá trị **existential** có thể chứa implementation conform protocol. Khi kiểm thử, truyền một fake repository trả dữ liệu cố định; khi chạy thật, truyền implementation gọi API hoặc đọc database. Nhờ đó, thuật toán của use case không bị buộc vào một SDK.

### 7.4. `any`, `some` và generic khác nhau thế nào?

| Cách viết | Ý nghĩa chính | Khi phù hợp |
| --- | --- | --- |
| `any SomeProtocol` | Hộp giá trị có kiểu triển khai cụ thể được che sau protocol | Lưu một dependency có thể chọn runtime, protocol không gây khó khăn lớn do associated type |
| `some SomeProtocol` | Kiểu cụ thể cố định do bên định nghĩa cung cấp nhưng không lộ chi tiết | Trả về một implementation xác định; thường gặp ở SwiftUI |
| `T: SomeProtocol` | Generic, giữ liên hệ kiểu cụ thể ở thời điểm biên dịch | Thuật toán dùng nhiều giá trị liên quan cùng kiểu hoặc yêu cầu tối ưu theo kiểu |

Ví dụ generic:

~~~swift
func loadOrders<S: OrderSource>(from source: S) async throws -> [OrderInfo] {
    try await source.fetch()
}
~~~

Protocol có `associatedtype` có thể cần generic hoặc thiết kế type erasure phù hợp:

~~~swift
protocol CacheStore {
    associatedtype Item
    func save(_ item: Item)
}

func write<C: CacheStore>(_ item: C.Item, to store: C) {
    store.save(item)
}
~~~

Không phải protocol nào có `associatedtype` cũng không thể dùng với `any`; Swift hỗ trợ existential cho nhiều trường hợp. Tuy nhiên, truy cập các API có kiểu liên quan có thể bị giới hạn, và generic là cách rõ khi cần giữ quan hệ giữa `C.Item` và `C`.

### 7.5. Protocol extension và giới hạn dispatch

~~~swift
protocol NamedResource {
    var name: String { get }
}

extension NamedResource {
    var displayName: String { name.uppercased() }
}
~~~

Protocol extension giúp chia sẻ hành vi mặc định. Cần phân biệt **thành viên khai báo là yêu cầu trong protocol** và **thành viên chỉ được thêm trong extension**: cách Swift chọn implementation có thể khác khi dùng giá trị qua protocol/generic. Đừng giả định mọi phương thức đặt trong extension sẽ được dispatch động như phương thức override ở class.

## 8. Kết hợp bốn công cụ thành mô hình ứng dụng

Xét tình huống: nhân viên giao nhận mở màn hình đơn hàng trên iOS. Họ xem danh sách, thêm ghi chú tùy chọn và gửi xác nhận. Ứng dụng phải xử lý mạng chậm, lưu cục bộ và đồng bộ lại khi hệ điều hành cho phép.

~~~mermaid
flowchart LR
    A["Struct: Order, Draft"] --> B["Enum: Loading, Empty, Loaded, Failed"]
    B --> C["View: render từ state"]
    C --> D["User event: mở màn hình, lưu ghi chú"]
    D --> E["Use case phụ thuộc Protocol"]
    E --> F["Adapter: network, storage, SDK"]
    F --> B
    G["Optional: ghi chú, địa chỉ, progress có thể thiếu"] --> A
~~~

Bốn tính năng đóng vai trò khác nhau:

1. **Struct `Order`, `ProofDraft`:** mang thông tin cần hiển thị và lưu. Giá trị có thể được sao chép, biến đổi theo từng bước với thay đổi có kiểm soát.
2. **Optional `note`, `apartment`, `progress`:** chỉ ra thông tin nào hợp lệ khi chưa có.
3. **Enum `ListState`, `SyncStatus`:** biểu diễn trạng thái tải, lỗi và mốc xác nhận mà giao diện phải phân biệt.
4. **Protocol `OrdersRepository`, `OutboxRepository`:** đặt ranh giới giữa phần logic/UI và mã gọi API, lưu trữ, dịch vụ nền.

Đừng để UI tự quyết định “Gửi thành công” chỉ vì một hàm bắt đầu chạy mà không ném lỗi ngay. Hệ thống cần mốc xác nhận tương ứng từ repository/backend; trạng thái **chờ đồng bộ** cần tồn tại bền vững khi ứng dụng đóng.

## 9. Ví dụ có thể chạy: tải danh sách đơn theo mô hình state

Ví dụ dưới đây kết hợp optional trong mô hình dữ liệu, struct cho đơn hàng, enum cho UI state và protocol cho nguồn dữ liệu. `DemoOrdersRepository` dùng actor và danh sách trong bộ nhớ để minh họa độc lập với server; thay bằng repository thực khi xây ứng dụng.

~~~swift
import Foundation
import Combine

struct OrderItem: Identifiable, Codable, Equatable, Sendable {
    let id: UUID
    let code: String
    let recipientNote: String?
}

enum OrderListState: Equatable {
    case idle
    case loading
    case empty
    case loaded([OrderItem])
    case failed(message: String)
}

protocol OrdersRepository: Sendable {
    func fetchOrders() async throws -> [OrderItem]
}

actor DemoOrdersRepository: OrdersRepository {
    private let items: [OrderItem]

    init(items: [OrderItem]) {
        self.items = items
    }

    func fetchOrders() async throws -> [OrderItem] {
        items
    }
}

@MainActor
final class OrdersViewModel: ObservableObject {
    @Published private(set) var state: OrderListState = .idle

    private let repository: any OrdersRepository

    init(repository: any OrdersRepository) {
        self.repository = repository
    }

    func load() async {
        state = .loading

        do {
            let items = try await repository.fetchOrders()
            state = items.isEmpty ? .empty : .loaded(items)
        } catch is CancellationError {
            state = .idle
        } catch {
            state = .failed(message: "Chưa tải được danh sách. Hãy thử lại.")
        }
    }
}

// Tạo dependency minh họa:
let repository = DemoOrdersRepository(
    items: [
        OrderItem(id: UUID(), code: "DH-1024", recipientNote: nil),
        OrderItem(id: UUID(), code: "DH-1025",
                  recipientNote: "Giao tại lễ tân")
    ]
)
~~~

**Điểm cần đọc trong mã:**

- `recipientNote: String?` cho phép không có ghi chú, không cần tạo một chuỗi giả.
- `OrderItem` là `struct` và conform `Sendable` vì các trường cấu thành hỗ trợ chuyển an toàn giữa các miền concurrency.
- `OrderListState` dùng associated value `loaded([OrderItem])` để kết quả gắn với trạng thái.
- `OrdersRepository` định nghĩa hợp đồng `async throws`; implementation có thể gọi API thật, trả cache hoặc ném lỗi.
- `@MainActor` giới hạn việc cập nhật ViewModel trên main actor, phù hợp với state dùng để cập nhật UI; việc await repository không có nghĩa khóa luồng giao diện.
- `catch is CancellationError` tránh gán nhãn “Lỗi mạng” cho yêu cầu bị hủy hợp lệ. Quy tắc trở về `idle` chỉ minh họa luồng tải lần đầu; màn hình có cache nên giữ dữ liệu cũ thay vì xoá.
- `@Published` phát thay đổi state để giao diện quan sát. Ví dụ dùng Combine; SwiftUI có các cơ chế quan sát khác tùy phiên bản và kiến trúc ứng dụng.

Có thể dùng `switch viewModel.state` để hiển thị skeleton khi loading, empty view khi rỗng, danh sách khi loaded và retry khi failed. Trong sản phẩm thực, cần bổ sung **request ID hoặc cơ chế hủy** để tránh kết quả tải cũ ghi đè bộ lọc mới, và không kích hoạt lại `load()` từ một lần render tùy ý.

## 10. Một ví dụ khác: quyền camera không chỉ là `Bool?`

Giả sử màn hình cần quét QR bằng camera. Một field `var cameraAllowed: Bool?` biểu diễn được “chưa biết / cho phép / không cho phép”, nhưng không phân biệt thiết bị không có camera, quyền bị hạn chế, đang chờ hệ điều hành phản hồi, hay người dùng đã thu hồi quyền.

Enum phản ánh nghiệp vụ rõ hơn:

~~~swift
enum CameraAccessState {
    case notChecked
    case checking
    case authorized
    case denied
    case restricted
    case unavailable
    case failed(message: String)
}
~~~

SDK camera/permission ở adapter native nhận event người dùng, kiểm tra tình trạng thiết bị và quyền hiện tại, rồi cập nhật state. Khi mở lại app hoặc từ cài đặt quay lại, phải **kiểm tra quyền thật**, không tin trạng thái “authorized” lưu từ phiên trước.

Giao diện nên:

- Khi `checking`, chỉ hiển thị tiến độ vừa đủ.
- Khi `denied`, giải thích lý do dùng camera và đưa tới hướng dẫn phù hợp.
- Khi `restricted` hoặc `unavailable`, cung cấp phương án thay thế nếu nghiệp vụ cho phép, ví dụ nhập mã thủ công.
- Khi `authorized`, mới bắt đầu phiên quét theo vòng đời và quyền truy cập thực tế.
- Khi thất bại, không gộp “Không có camera” với “Không có mã QR trong khung hình”; đây là hai điều kiện khác nhau.

Mô hình này có thể dùng trên Android với Kotlin theo cách tương tự, nhưng quyền, API và hành vi nền trên Android/iOS **không tương đương hoàn toàn**. Nếu dùng Flutter/React Native/KMP, các adapter native vẫn cần chuyển kết quả về mô hình trạng thái nhất quán.

## 11. Optional, struct, enum và protocol trong bài toán offline

Một ứng dụng giao nhận có thể lưu biên bản cục bộ trước khi đồng bộ. Điều quan trọng là phân biệt **đã ghi vào thiết bị** với **đã được máy chủ xác nhận**.

~~~swift
import Foundation

struct ProofDraft: Codable, Identifiable, Equatable {
    let id: UUID
    let orderCode: String
    var note: String?
    let createdAt: Date
}

enum ProofSyncState: Equatable {
    case editing
    case savingLocally
    case pendingSync
    case uploading(progress: Double?)
    case confirmed(serverReference: String)
    case failedLocally(reason: String)
    case failedSync(reason: String)
}

protocol ProofOutbox {
    func persist(_ draft: ProofDraft) async throws
    func pendingDrafts() async throws -> [ProofDraft]
    func markConfirmed(id: UUID, serverReference: String) async throws
}
~~~

**Luồng đúng về mặt nghiệp vụ:**

| Sự kiện | State biểu diễn | Dữ liệu bền vững cần có |
| --- | --- | --- |
| Người dùng nhấn Lưu | `savingLocally` | Chưa được phép nói “Đã lưu” |
| Local DB commit thành công | `pendingSync` | Bản nháp + outbox record chứa `draft.id` |
| Worker thực sự bắt đầu gửi | `uploading(progress:)` | ID gửi ổn định, trạng thái đồng bộ |
| Máy chủ phản hồi chưa chắc chắn | Vẫn pending hoặc lỗi đồng bộ có thể khôi phục | Tra cứu kết quả hoặc retry bằng ID cũ |
| Server xác nhận đúng bản ghi | `confirmed(serverReference:)` | Lưu ACK/reference trong repository |
| Lưu local thất bại | `failedLocally` | Không giả định dữ liệu đã tồn tại |

`ProofDraft.id` nên ổn định khi retry cùng một biên bản. Nếu mất phản hồi, tạo `UUID()` mới mỗi lần thử có thể làm server xử lý trùng, ngay cả khi client hiển thị cùng nội dung. Phía server cần hỗ trợ idempotency hoặc quy tắc chống trùng tương đương.

Ở Android có thể dùng WorkManager cho một số tác vụ nền; ở iOS có thể dùng cơ chế nền phù hợp theo chính sách hệ điều hành. **Không có giải pháp nào bảo đảm một job bất kỳ luôn chạy đúng giờ**. Vì vậy repository/outbox bền vững mới là nơi giữ dữ kiện cho việc khôi phục state sau khi app bị kết thúc.

## 12. Protocol và kiểm thử: thay dependency bằng fake

Một lợi ích trực tiếp của protocol là kiểm tra logic mà không cần mạng thật. Với `OrdersRepository` ở phần 9, dùng fake định trước kết quả:

~~~swift
struct FakeOrdersRepository: OrdersRepository {
    let result: Result<[OrderItem], TestFailure>

    func fetchOrders() async throws -> [OrderItem] {
        try result.get()
    }
}

enum TestFailure: Error {
    case offline
}

// Ví dụ tạo source cho nhánh empty:
let emptySource = FakeOrdersRepository(result: .success([]))

// Ví dụ tạo source cho nhánh error:
let offlineSource = FakeOrdersRepository(result: .failure(.offline))
~~~

Trong unit test, tiêm fake vào `OrdersViewModel`, gọi `await model.load()` rồi kiểm tra state là `.empty` hoặc `.failed(message:)`. Kiểm thử như vậy không phụ thuộc độ ổn định của server, giúp chứng minh cách chuyển state.

Nếu dùng XCTest và chạy test bất đồng bộ, lưu ý test truy cập ViewModel gắn `@MainActor` phải thực hiện trong ngữ cảnh actor phù hợp. Với lỗi quyền, camera hoặc background task, fake là hữu ích để kiểm thử logic, nhưng vẫn phải **kiểm thử tích hợp trên thiết bị iOS thật** để phát hiện hành vi SDK/vòng đời mà fake không tái hiện.

Một bài kiểm thử có ý nghĩa nên xác minh **hành vi cụ thể**, ví dụ:
1. Repo trả `[]` → state là `empty`.
2. Repo trả hai đơn → state là `loaded` với hai phần tử giữ nguyên ID.
3. Repo ném lỗi → state là `failed`; không ngầm chuyển thành empty.
4. Ghi biên bản thất bại → không hiển thị `confirmed`.
5. Khởi động lại khi còn outbox → state khôi phục từ bản ghi bền vững; không dựa vào biến trong bộ nhớ.

## 13. Cạm bẫy về hiệu năng, bộ nhớ và concurrency

### 13.1. Value semantics không có nghĩa hết lỗi đồng thời

Struct giúp cách nhìn dữ liệu dự đoán được hơn; nó không tự làm cho việc nhiều task đọc/ghi cùng một tài nguyên trở nên an toàn. Nếu hai tác vụ cùng cập nhật database, cache hoặc object chia sẻ, vẫn cần đồng bộ qua actor, serial executor, transaction hoặc cơ chế quản lý concurrency thích hợp.

Swift Concurrency có `async/await` và actor để quản lý những công việc này, nhưng thiết kế đúng còn phụ thuộc **ai sở hữu dữ liệu**. Một protocol không tự bảo đảm implementation thread-safe; nếu protocol yêu cầu `Sendable`, implementation vẫn phải tuân thủ contract về an toàn concurrency.

### 13.2. Cẩn thận khi struct chứa reference

~~~swift
final class MutableBox {
    var value: Int = 0
}

struct Holder {
    var box: MutableBox
}

let shared = MutableBox()
var left = Holder(box: shared)
var right = left
right.box.value = 5

print(left.box.value)  // 5: cùng tham chiếu MutableBox.
~~~

Ở đây hai biến `Holder` là các giá trị struct riêng, nhưng `box` trỏ cùng một instance class. Vì vậy nếu cần một mô hình state thực sự độc lập, tránh chôn shared mutable reference bên trong struct mà không quản lý chủ sở hữu.

### 13.3. Đừng dùng optional để bỏ qua lỗi quan trọng

`try? await service.send()` biến lỗi thành nil, khiến màn hình có thể lẫn “server chưa trả kết quả” với “server không còn bản ghi”. Với thao tác quan trọng như gửi biên bản, thanh toán hoặc lưu hồ sơ, hãy phân biệt ít nhất **thành công, thất bại, đang chờ và kết quả chưa xác định**, rồi thiết kế retry an toàn.

### 13.4. Kiểm tra dữ liệu ở ranh giới

- Chuỗi từ server có thể rỗng dù kiểu là `String` không optional.
- `Int(rawValue)` và enum raw-value initializer có thể trả nil.
- Decode JSON có thể `throw` vì cấu trúc sai, không chỉ do trường thiếu.
- Optional vị trí/camera không thay được trạng thái quyền truy cập hệ điều hành.
- Các trường hợp enum mới của backend cần quy tắc tương thích; không force unwrap raw value.
- Dữ liệu từ callback cũ phải được đối chiếu request ID hoặc đối tượng nghiệp vụ, tránh ghi đè state của thao tác mới.

## 14. Bảng quyết định sử dụng tính năng Swift

| Bài toán | Khuyến nghị | Tránh |
| --- | --- | --- |
| Giá trị thực sự có thể không tồn tại | `T?` + binding/chaining | Biến “không có dữ liệu” thành giá trị giả không có ý nghĩa |
| Hàm có thể thất bại vì mạng/hệ thống | `async throws` hoặc `Result` theo hợp đồng | Gộp mọi lỗi vào `nil` rồi hiển thị empty |
| Mô hình dữ liệu/DTO/UI state | `struct` với thuộc tính hợp lý | Giữ các giá trị mutable chia sẻ không kiểm soát |
| Một trong nhiều trạng thái loại trừ nhau | `enum` + associated values | Nhiều cờ Bool mâu thuẫn |
| Có danh sách trạng thái có raw code cố định | Raw-value enum với xử lý mã lạ | `Enum(rawValue: code)!` từ API |
| Cần thay DB/API/SDK để kiểm thử | `protocol` + dependency injection | Gọi API trực tiếp từ SwiftUI View |
| Một hành động có mốc local và server khác nhau | Enum trạng thái đồng bộ + repository bền vững | Hiện “Đã gửi” ngay khi vừa nhấn Lưu |
| Lớp nghiệp vụ có kiểu cụ thể chưa muốn lộ | Generic hoặc `some Protocol` khi phù hợp | Dùng `any` cho mọi nơi mà không xét ràng buộc associated type |
| Việc chạy phải tiếp tục sau khi đóng app | Outbox/DB + API nền phù hợp OS | Chỉ giữ công việc trong `Task` của View |

## 15. Bài tập vận dụng: đơn hàng offline trên iOS

### Bối cảnh

Giả sử nhóm xây dựng ứng dụng nhận và xác nhận đơn giao hàng trên iOS, với Android được triển khai riêng. Người giao nhận xem danh sách đã lưu khi không có mạng, có thể ghi chú, yêu cầu dùng camera để chụp ảnh và gửi biên bản. Ứng dụng phải nói chính xác bản ghi **chỉ lưu trên thiết bị** hay **đã được server xác nhận**. Các dữ kiện dưới đây là **giả định của bài tập**, không phải đặc tả của một hệ thống thực tế.

Cho dữ liệu:

- Đơn `DH-1024` có ghi chú người nhận `nil`; đơn `DH-1025` có ghi chú “Giao tại lễ tân”.
- Trạng thái tải danh sách lần đầu: yêu cầu đang chạy; sau đó server trả về **2 đơn**.
- Nhân viên thêm ghi chú “Đã giao ở quầy” vào biên bản đơn `DH-1024`.
- Khi bấm Lưu, mạng bị ngắt nhưng việc ghi biên bản vào outbox cục bộ **thành công**. Mã operation ID là `op-17`.
- Sau đó mạng có lại, worker gửi cùng `op-17`; server xác nhận mã biên nhận `BB-204`.
- Xét **trường hợp độc lập**: quyền camera bị từ chối trước khi chụp ảnh, ứng dụng phải có cách xử lý rõ ràng. Không gộp ca này vào quá trình đã đồng bộ ở trên.

### Yêu cầu thực hiện

1. Định nghĩa `struct Order`, `struct ProofDraft` với kiểu `optional` cho trường có thể thiếu; xác định field nào không được nil.
2. Định nghĩa `enum ListState` cho tải lần đầu và `enum SyncState` cho “đang lưu / chờ đồng bộ / đang gửi / đã xác nhận / lỗi”. Dùng associated value nếu trạng thái cần mang dữ liệu.
3. Viết `protocol ProofRepository` với phương thức lưu cục bộ và đọc các bản ghi pending; chỉ rõ nơi lưu operation ID.
4. Viết hàm dùng `switch` sinh tiêu đề UI từ `SyncState`, không dùng force unwrap.
5. Mô tả kết quả màn hình ở từng mốc; phân biệt điều gì do Swift xử lý ở ViewModel và điều gì phải xác nhận qua repository/backend.
6. Viết ít nhất ba unit test với fake repository và hai ca kiểm thử trên thiết bị thật về permission, khởi động lại và đồng bộ.

### Gợi ý tự đối chiếu

- `Order.note` nên là `String?` nếu ghi chú thực sự tùy chọn, không cần tạo chuỗi rỗng giả; `id` và `code` phải được mô hình hóa theo ràng buộc dữ liệu thực.
- Sau khi server trả hai đơn, list state là `loaded([order1, order2])`, không phải empty.
- Khi ghi local xong, đồng bộ phải ở `pendingSync(operationID: "op-17")` hoặc mô hình tương đương; chưa được hiện “Đã gửi thành công”.
- Chỉ sau ACK của server mới chuyển `confirmed(receiptID: "BB-204")`; retry sau timeout phải giữ operation ID cũ và có chống trùng.
- Quyền camera bị từ chối nên được mô hình hóa rõ như `denied`, kèm hướng dẫn và phương án thay thế nếu nghiệp vụ cho phép; không gọi một optional ảnh nil là “camera lỗi” mà không kiểm tra nguyên nhân.
- Kiểm thử repository giả đủ để kiểm tra chuyển state, nhưng không chứng minh được SDK camera, quyền và lịch chạy nền hoạt động giống nhau trên mọi bản iOS.

## 16. Câu hỏi tự kiểm tra

1. Vì sao `String?` không tương đương với một `String` rỗng?
2. Khi nào `guard let` rõ ràng hơn `if let`?
3. Một bản sao `struct` có luôn không chia sẻ bất kỳ dữ liệu nào với bản gốc không?
4. Sự khác nhau giữa enum raw value và associated value là gì?
5. Vì sao nên dùng `switch` đầy đủ với enum có tập trường hợp rõ?
6. Protocol giúp điều gì khi thay một API HTTP thật bằng fake trong unit test?
7. Có thể dùng `try?` cho một thao tác thanh toán rồi coi nil là “không có giao dịch” không?
8. Với ứng dụng offline, tại sao `.pendingSync` và `.confirmed` phải là hai trạng thái riêng?

**Đáp án định hướng:** (1) nil biểu diễn vắng mặt, chuỗi rỗng vẫn là một giá trị; (2) khi dữ liệu thiếu thì phải dừng sớm và phần còn lại cần giá trị không optional; (3) không, một struct có thể chứa tham chiếu đến object mutable được chia sẻ; (4) raw value cố định theo case, associated value mang dữ liệu ở từng lần tạo; (5) compiler giúp phát hiện case chưa xử lý; (6) tách hợp đồng khỏi triển khai giúp kiểm thử logic không cần mạng; (7) không nên bỏ lỗi quan trọng hoặc làm mất phân biệt trạng thái, cần đối chiếu kết quả; (8) lưu local chưa có nghĩa server đã xử lý, đồng bộ nền có thể bị hoãn hoặc thất bại.

## 17. Checklist khi đưa Swift vào ứng dụng di động

- [ ] Optional phản ánh dữ liệu **thực sự có thể thiếu**; không force unwrap ở ranh giới nhận dữ liệu từ server, người dùng hoặc thiết bị.
- [ ] Xử lý lỗi I/O tách biệt khỏi “không tìm thấy dữ liệu”; không dùng `try?` để vô tình nuốt lỗi nghiệp vụ.
- [ ] Struct có ranh giới sở hữu rõ; nơi cần đổi trạng thái dùng `mutating` và `var` có kiểm soát.
- [ ] Enum thể hiện những mốc nghiệp vụ thật; `switch` không bỏ sót trường hợp quan trọng.
- [ ] Protocol đặt đúng ranh giới thay thế cho networking, lưu trữ và SDK; fake được tiêm vào nơi kiểm thử.
- [ ] UI chỉ hiển thị success sau khi có bằng chứng phù hợp; pending offline được phân biệt với server ACK.
- [ ] Xử lý bất đồng bộ có quy tắc hủy và chặn kết quả cũ, cập nhật UI theo actor phù hợp.
- [ ] Quyền thiết bị và trạng thái chạy nền được xác minh trên iOS thật; nếu triển khai Android, kiểm tra riêng API/hành vi của nền tảng đó.
- [ ] Dữ liệu cần sống qua restart được ghi vào lưu trữ bền vững; không dựa vào struct/state trong bộ nhớ.
- [ ] Bài kiểm thử bao phủ nil, enum case, fake repository, offline và các lỗi/giới hạn hệ điều hành.

**Điểm cần nhớ:** `Optional` trả lời “có giá trị hay không?”, `struct` trả lời “dữ liệu gồm gì và mang ngữ nghĩa giá trị nào?”, `enum` trả lời “hệ thống đang thuộc trường hợp nào?”, còn `protocol` trả lời “một thành phần phải làm được gì mà không cần biết cách triển khai?”. Dùng đúng bốn khái niệm này giúp mã Swift biểu đạt rõ dữ liệu, trạng thái và phụ thuộc trong ứng dụng iOS, đồng thời tạo nền tảng để kiểm thử và mở rộng hệ thống trên nhiều thiết bị.
