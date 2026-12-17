# Swift concurrency với async-await, Task và cancellation

## Mục tiêu và bối cảnh

Một ứng dụng iOS cần làm nhiều việc trong khi người dùng vẫn tương tác: tải danh sách sản phẩm, kiểm tra mã phiếu, quét camera, đọc database, tải ảnh, ghi bản nháp và đồng bộ dữ liệu khi có mạng. Một số thao tác tốn thời gian, có thể lỗi hoặc đến muộn. Nếu đưa chúng lên main thread một cách đồng bộ, giao diện có thể giật hoặc không nhận thao tác; nếu khởi tạo các tác vụ không có chủ sở hữu, kết quả cũ có thể ghi đè màn hình mới, tài nguyên bị giữ lâu hoặc dữ liệu bị mất khi người dùng rời trang.

**Swift concurrency** cung cấp `async/await`, `Task`, `async let`, task groups, actors và các cơ chế cancellation để mô hình hóa công việc bất đồng bộ theo cấu trúc rõ ràng. Tuy nhiên, `async` **không tự tạo transaction database**, `Task.cancel()` **không cưỡng bức dừng mọi hoạt động**, còn `Task { ... }` **không biến tác vụ thành công việc nền bền vững** sau khi tiến trình bị kết thúc.

Bài thuộc chương **Đồng thời và bất đồng bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**, với phạm vi thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá lúc nào cần giải pháp đa nền tảng. Trọng tâm là **Swift concurrency trên iOS**. Kotlin coroutines trên Android chia sẻ một số nguyên lý về structured concurrency, nhưng API, mô hình actor, hủy task và scheduler nền **không đồng nhất**.

Sau khi học, bạn có thể:

- Phân biệt **bất đồng bộ**, **đồng thời**, **song song**, **task**, **actor** và **suspension point**.
- Viết hàm `async throws`, gọi bằng `try await`, giải thích cách lan truyền kết quả và lỗi.
- Chọn `async let`, `withTaskGroup`, `Task { ... }` hoặc `Task.detached` theo quyền sở hữu và cấu trúc vòng đời.
- Giải thích **cooperative cancellation**, phân biệt “đã yêu cầu hủy” với “đã dừng thực sự”.
- Dùng `@MainActor` cho UI, actor cho shared mutable state và `Sendable` khi chuyển dữ liệu giữa các miền đồng thời.
- Xử lý kết quả đến muộn, yêu cầu tải chồng nhau, actor reentrancy và lỗi không được báo sai thành cancellation.
- Gắn tải dữ liệu vào SwiftUI `.task(id:)`, giữ/hủy `Task` có chủ đích ở UIKit, và thiết kế phần lưu cục bộ độc lập với view.
- Viết kiểm thử bất đồng bộ có kiểm soát thứ tự completion, cancellation, retry, offline và dữ liệu đã commit.

## 1. Đồng thời khác bất đồng bộ và song song

Ba khái niệm thường bị dùng thay nhau nhưng có ý nghĩa khác:

| Khái niệm | Ý nghĩa | Ví dụ trên iOS |
|---|---|---|
| **Bất đồng bộ (asynchronous)** | Một thao tác có thể tạm dừng, trả quyền điều khiển, rồi tiếp tục khi kết quả sẵn sàng | Chờ `URLSession.data(for:)` |
| **Đồng thời (concurrent)** | Nhiều công việc đang có tiến độ xen kẽ hoặc độc lập | Tải thông tin sản phẩm trong khi xử lý sự kiện màn hình |
| **Song song (parallel)** | Nhiều phép tính thực thi đồng thời trên các tài nguyên xử lý | Phân tích nhiều khối dữ liệu trên các lõi CPU |
| **Task** | Đơn vị công việc bất đồng bộ do Swift concurrency quản lý | Task tải chi tiết phiếu |
| **Suspension point** | Vị trí một task có thể tạm dừng, thường thấy qua `await` | `await repository.load(id:)` |
| **Executor/actor** | Cơ chế thực thi và miền cô lập state | `MainActor` cho trạng thái UI |

**`await` không có nghĩa “tạo thread mới”.** Nó đánh dấu nơi hàm có thể tạm ngừng, cho phép executor thực hiện công việc khác. Một hàm `async` vẫn có thể khóa main actor nếu nó thực hiện vòng lặp CPU nặng **không có suspension point**.

### 1.1. Vì sao cần tránh công việc đồng bộ dài trên main thread?

Giả sử khi bấm tìm kiếm, controller làm đồng bộ:

```swift
// Minh họa hành vi KHÔNG NÊN làm trong UI handler.
func blockingExample() {
    Thread.sleep(forTimeInterval: 3)
    // Trong 3 giây, thread này bị chặn.
}
```

Nếu chạy trên main thread, event xử lý UI, vẽ giao diện và phản hồi thao tác có thể bị trì hoãn. Thay vào đó, thao tác I/O được thiết kế thành hàm `async` để task **chờ mà không chiếm main thread theo cách block đồng bộ**.

### 1.2. Điều bất đồng bộ không tự giải quyết

Một call network trở nên `async` chưa xử lý các câu hỏi:

- Ai được phép tải và ai hủy khi màn hình rời đi?
- Nếu truy vấn A về sau truy vấn B, kết quả nào được hiển thị?
- Nếu backend trả 401/403 hoặc hết phiên, UI biểu diễn lỗi nào?
- Nếu người dùng bấm Lưu rồi app bị hệ thống kết thúc, dữ liệu nào chắc chắn còn?
- Khi nhận callback từ SDK cũ, cập nhật UI tại actor nào?
- Retry có thể gửi trùng lệnh tạo phiếu hay không?

Những yêu cầu này liên quan **ownership, state machine, data consistency và persistence**, cần thiết kế riêng.

## 2. Cú pháp nền tảng: async, await, throws và try

Một hàm bất đồng bộ được khai báo với `async`; nếu có thể ném lỗi, thêm `throws`. Bên gọi phải dùng `await` tại suspension point và `try` để cho phép lỗi được truyền ra ngoài.

```swift
import Foundation

struct InventoryForm: Sendable, Equatable {
    let id: UUID
    let code: String
    let quantity: Int
}

protocol InventoryReading: Sendable {
    func loadForm(id: UUID) async throws -> InventoryForm
}

func showFormCode(
    id: UUID,
    reader: any InventoryReading
) async throws -> String {
    let form = try await reader.loadForm(id: id)
    return form.code
}
```

Ví dụ giả định có implementation của `InventoryReading`; protocol chỉ thể hiện **hợp đồng**, không tự tạo request. Dữ liệu `InventoryForm` có các thuộc tính bất biến và phù hợp để truyền qua ranh giới đồng thời nên được khai báo `Sendable`.

### 2.1. Các cách xử lý lỗi

```swift
func printCode(id: UUID, reader: any InventoryReading) async {
    do {
        let code = try await showFormCode(id: id, reader: reader)
        print("Đã tải được mã phiếu") // Không ghi dữ liệu nhạy cảm vào log.
        _ = code
    } catch is CancellationError {
        // Tác vụ bị yêu cầu hủy và đường thực thi đã báo cancellation.
    } catch {
        // Chuyển lỗi kỹ thuật sang trạng thái UI phù hợp ở tầng presentation.
    }
}
```

`try await` có thể được viết theo thứ tự này cho một lời gọi vừa throwing vừa asynchronous. `do/catch` không bắt buộc nếu caller tiếp tục khai báo `throws`.

**Không dùng `try?` khắp nơi để biến mọi lỗi thành `nil`.** Với ứng dụng nghiệp vụ, cần phân biệt dữ liệu không tồn tại, không có quyền, hết phiên, mất mạng, lỗi storage và cancellation. Nếu nuốt lỗi, UI dễ hiển thị “không có dữ liệu” trong khi sự thật là **chưa tải được**.

### 2.2. Ví dụ tải mạng thực với URLSession

```swift
import Foundation

struct FormDTO: Decodable, Sendable {
    let id: UUID
    let code: String
    let quantity: Int
}

enum FormNetworkError: Error {
    case unexpectedResponse
    case httpStatus(Int)
}

struct HTTPInventoryReader: InventoryReading {
    let baseURL: URL
    let session: URLSession

    func loadForm(id: UUID) async throws -> InventoryForm {
        let url = baseURL
            .appendingPathComponent("forms")
            .appendingPathComponent(id.uuidString)

        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.timeoutInterval = 20

        let (data, response) = try await session.data(for: request)
        try Task.checkCancellation()

        guard let http = response as? HTTPURLResponse else {
            throw FormNetworkError.unexpectedResponse
        }
        guard (200..<300).contains(http.statusCode) else {
            throw FormNetworkError.httpStatus(http.statusCode)
        }

        let dto = try JSONDecoder().decode(FormDTO.self, from: data)
        return InventoryForm(
            id: dto.id,
            code: dto.code,
            quantity: dto.quantity
        )
    }
}
```

Trong dự án thực, `baseURL` và `session` phải được inject từ composition root và cấu hình TLS, authentication, request policy phù hợp. Ví dụ bỏ qua header/token, HTTP cache và chiến lược retry để tập trung vào `async/await`. Với Swift strict concurrency, phải dùng phiên bản Foundation và kiểu dữ liệu có conformance `Sendable` tương thích với deployment/toolchain của dự án.

**`Task.checkCancellation()` sau `await` có mục đích:** có implementation không dừng ngay khi yêu cầu hủy. Kiểm tra lại trước khi dùng kết quả giúp tránh tiếp tục giải mã hoặc phát state không cần thiết. Tuy nhiên, **cancellation không tự là cơ chế chống mọi response cũ**; các yêu cầu tải chồng nhau còn cần định danh request ở mục sau.

## 3. Suspension point và quyền sở hữu trạng thái

Khi một hàm gặp `await`, task có thể tạm dừng và công việc khác có thể chạy. **Những giả định về shared mutable state trước `await` không luôn còn đúng sau `await`**.

```text
Task A:
    đọc formID = X
    await repository.load(X)     <- tạm dừng

Task B:
    người dùng mở formID = Y
    UI hiển thị loading Y

Task A:
    kết quả X trả về
    nếu không kiểm tra: UI có thể bị ghi đè thành X
```

Đây không nhất thiết là **data race** ở mức truy cập bộ nhớ; ngay cả khi mọi cập nhật UI diễn ra an toàn trên MainActor, ứng dụng vẫn có thể bị **logical race**: một kết quả hợp lệ nhưng **không còn phù hợp với yêu cầu hiện tại** được áp dụng sai thời điểm.

### 3.1. Ba câu hỏi quanh mỗi await

1. **Trước await:** đối tượng hoặc bản ghi nào đang là mục tiêu? Có cần snapshot ID không?
2. **Trong lúc chờ:** người dùng có thể chuyển màn, đổi query, hủy request, đăng xuất hoặc đổi scene không?
3. **Sau await:** task còn được phép cập nhật state không? Có cần `Task.checkCancellation()`, request token, revalidate quyền hoặc revision không?

Một `await` không tự chuyển lời gọi sang một “background thread” riêng biệt. Nếu đang ở `@MainActor`, các phần cô lập với MainActor vẫn chạy theo cơ chế của actor; dùng I/O bất đồng bộ để không block UI, và đưa tính toán CPU nặng ra ngoài actor bằng một boundary đúng.

### 3.2. Không che lỗi bằng cách khóa toàn UI

Ví dụ mỗi khi tải dữ liệu, khóa tất cả nút và màn hình trong vài giây có thể giảm một số tương tác chồng nhau nhưng không sửa tận gốc race. Người dùng vẫn có thể điều hướng qua notification hoặc gesture; hệ điều hành vẫn có thể chuyển scene. Giải pháp là **quy định state transition và hủy request có chủ đích**, không xem UI lock là cơ chế đồng bộ dữ liệu.

## 4. Structured concurrency: async let và task groups

**Structured concurrency** tổ chức công việc bất đồng bộ theo **cấu trúc lexical scope**. Những child tasks do `async let` hoặc task group tạo ra thuộc phạm vi của parent; scope phải xử lý kết quả/hoàn tất của chúng trước khi thoát. Điều này khác với việc tạo một `Task { ... }` rời rồi bỏ handle.

```mermaid
flowchart TD
    P["Parent task: mở trang chi tiết"] --> A["async let: tải phiếu"]
    P --> B["async let: tải trạng thái đồng bộ"]
    A --> JOIN["Chờ kết quả trong cùng scope"]
    B --> JOIN
    JOIN --> UI["Kết hợp dữ liệu, render trạng thái"]
```

### 4.1. Dùng async let cho số công việc đã biết

```swift
struct FormOverview: Sendable {
    let form: InventoryForm
    let pendingOperations: Int
}

protocol OverviewReading: Sendable {
    func loadForm(id: UUID) async throws -> InventoryForm
    func pendingCount(formID: UUID) async throws -> Int
}

func loadOverview(
    id: UUID,
    reader: any OverviewReading
) async throws -> FormOverview {
    async let form = reader.loadForm(id: id)
    async let pending = reader.pendingCount(formID: id)
    let (loadedForm, pendingCount) = try await (form, pending)

    return FormOverview(
        form: loadedForm,
        pendingOperations: pendingCount
    )
}
```

Hai công việc có thể tiến triển đồng thời vì **không phụ thuộc dữ liệu của nhau**. `async let` thích hợp khi biết trước số nhánh và cần **kết hợp kết quả** trước khi trả. Nếu thao tác B cần ID do A vừa tạo, không nên chạy song song chỉ để “có concurrency”:

```swift
// Ví dụ công việc phụ thuộc: B phải chờ A.
let form = try await reader.loadForm(id: id)
let count = try await reader.pendingCount(formID: form.id)
```

### 4.2. Task group cho số công việc biến động

Ví dụ tải nhiều phiếu độc lập:

```swift
func loadForms(
    ids: [UUID],
    reader: any InventoryReading
) async throws -> [InventoryForm] {
    try await withThrowingTaskGroup(
        of: InventoryForm.self,
        returning: [InventoryForm].self
    ) { group in
        for id in ids {
            group.addTask {
                try Task.checkCancellation()
                return try await reader.loadForm(id: id)
            }
        }

        var result: [InventoryForm] = []
        for try await form in group {
            result.append(form)
        }
        return result
    }
}
```

**Điều kiện:** `reader` có thể chia sẻ an toàn giữa child tasks (`InventoryReading: Sendable`) và `InventoryForm` là `Sendable`. Task group tạo được nhiều nhánh, nhưng **thứ tự completion không bảo đảm trùng thứ tự IDs đầu vào**. Nếu UI cần thứ tự chính xác, gắn index/ID vào kết quả rồi sắp lại.

Không tạo hàng nghìn network tasks cùng lúc mà không giới hạn đồng thời; đây là ví dụ về semantics. Trong sản phẩm, nên đặt **concurrency limit**, chính sách rate limit, timeout/retry và backpressure phù hợp với backend và tài nguyên thiết bị.

### 4.3. Cancellation trong structured concurrency

Khi parent task bị cancel, trạng thái hủy được truyền tới những child tasks trong cấu trúc theo quy tắc của Swift concurrency. Nhưng:

- **Child tasks cũng phải hợp tác**; một child làm vòng CPU không kiểm tra cancellation có thể tiếp tục.
- Khi thoát scope task group, runtime phải đợi những child còn lại hoàn tất; một child không hợp tác có thể khiến việc thoát scope chậm.
- Lỗi của một child trong throwing task group cần được quan sát và xử lý; không phải mọi lỗi tự biến thành `CancellationError`.
- Một `async let` đã khởi động vẫn thuộc scope dù nhánh logic phía sau không dùng tới giá trị; đừng tạo công việc chỉ để bỏ quên.

**Structured concurrency giúp xác định quyền sở hữu**, không phải cam kết chấm dứt tức thời mọi I/O hoặc callback bên ngoài runtime.

## 5. Task { ... } và Task.detached: công việc không có child scope trực tiếp

`Task { ... }` tạo một tác vụ bất đồng bộ có thể quản lý bằng **handle**. Nó hữu ích để bắt đầu từ một callback đồng bộ như nút bấm UIKit; nhưng nó là **unstructured task**, không tự thành child task có phạm vi lexical như `async let`.

```swift
func startLoading(
    id: UUID,
    reader: any InventoryReading
) -> Task<InventoryForm, Error> {
    Task {
        try await reader.loadForm(id: id)
    }
}

func cancelExample(id: UUID, reader: any InventoryReading) {
    let handle = startLoading(id: id, reader: reader)
    handle.cancel()
    // cancel() chỉ yêu cầu hủy. Nếu cần biết kết cục, await handle.value.
}
```

Nếu `Task` không được giữ hoặc quản lý, nó có thể tiếp tục dù màn hình đã đóng. Không giả định một `Task { ... }` tạo từ một `.task` hay từ một ViewController **tự nhận hủy theo cùng vòng đời**; cần thiết kế ownership và hủy rõ.

### 5.1. So sánh bốn cách tạo concurrency

| Cách dùng | Tính chất | Khi dùng | Cảnh báo |
|---|---|---|---|
| `await function()` | Gọi bất đồng bộ trong task hiện tại | Công việc phụ thuộc/tuần tự | Không song song chỉ vì có `await` |
| `async let` | Child tasks theo lexical scope | Ít nhánh, biết trước | Phải tiêu thụ/đợi kết quả đúng scope |
| `withTaskGroup` | Child tasks có cấu trúc, số nhánh động | Nhiều tải độc lập | Giới hạn đồng thời, quản lý lỗi và thứ tự |
| `Task { ... }` | Tác vụ không cấu trúc, có thể lưu handle | Bắt đầu từ sync callback/UI event | Không tự có lifecycle bền vững; hủy rõ |
| `Task.detached { ... }` | Unstructured và không thừa hưởng actor context theo cách `Task` thường làm | Công việc độc lập thật sự, dữ liệu an toàn qua boundary | Không mặc định dùng để “chạy background” |

Một `Task { ... }` được tạo trong context có actor isolation thường **kế thừa actor context** và một số ngữ cảnh task liên quan; `Task.detached` cố ý tách khỏi những liên hệ đó. Detached task cần được đánh giá chặt về **Sendable**, dữ liệu capture và chính sách hủy. Nó **không phải** lựa chọn mặc định chỉ vì muốn tác vụ chạy ngoài main actor.

### 5.2. Priority không phải scheduler nền bền vững

```swift
let task = Task(priority: .utility) {
    try await reader.loadForm(id: id)
}
```

`TaskPriority` giúp biểu đạt mức ưu tiên tương đối; nó **không bảo đảm thread riêng**, độ trễ cố định hay app tiếp tục thực thi khi iOS suspend hoặc kết thúc tiến trình. Đừng dùng `.background` priority như thay thế cho các API background execution của iOS.

## 6. Cancellation hợp tác: yêu cầu hủy khác kết thúc công việc

**Cancellation trong Swift concurrency là cooperative.** Gọi `task.cancel()` đánh dấu task bị hủy và kích hoạt các cơ chế liên quan; mã đang chạy phải kiểm tra trạng thái hoặc gọi những API biết phản ứng với cancellation để dừng đúng chỗ.

```mermaid
stateDiagram-v2
    [*] --> Running
    Running --> CancellationRequested: task.cancel()
    CancellationRequested --> Cleanup: Check / API throws cancellation
    Cleanup --> Finished: Release resources / return / throw
    Running --> Finished: Thành công hoặc lỗi khác
    CancellationRequested --> Finished: Công việc tự hoàn tất trước khi dừng
```

Hành vi “đã bị cancel nhưng vẫn hoàn tất bình thường” **có thể xảy ra** nếu tác vụ không kiểm tra cancellation hoặc đã hoàn thành trước khi nhận yêu cầu. Vì thế, ở UI cần kiểm tra cả **task bị hủy chưa** và **request này có còn là request hiện tại không**.

### 6.1. Ba công cụ thường dùng

```swift
// 1. Truy vấn trạng thái, không ném lỗi.
if Task.isCancelled {
    return
}

// 2. Ném CancellationError khi đã bị yêu cầu hủy.
try Task.checkCancellation()

// 3. API suspension có cancellation support.
try await Task.sleep(nanoseconds: 500_000_000)
```

Những đoạn này cần nằm trong một **async/task context** phù hợp. `Task.sleep(nanoseconds:)` ném `CancellationError` nếu đang sleep và task bị hủy theo semantics API; nó không có nhiệm vụ hủy một request network không liên quan.

### 6.2. Vòng lặp CPU phải tự hợp tác

```swift
struct Sample: Sendable {
    let value: Int
}

func calculateSummary(_ samples: [Sample]) throws -> Int {
    var total = 0
    for (index, sample) in samples.enumerated() {
        if index.isMultiple(of: 256) {
            try Task.checkCancellation()
        }
        total += sample.value
    }
    return total
}
```

Đây là ví dụ **đơn giản hóa** cho tác vụ tính toán; mã sản phẩm cần xét tràn số, dữ liệu đầu vào rất lớn và tần suất kiểm tra hủy. Nếu gọi `calculateSummary` đồng bộ **trên MainActor**, vòng lặp vẫn có thể block UI dù có `checkCancellation()`. Cancellation giúp **dừng công việc**, còn chọn executor/kiến trúc tính toán phù hợp giúp **không chặn UI**.

### 6.3. Phân biệt cancellation với lỗi nghiệp vụ

| Kết quả | Ý nghĩa | UI thường nên làm |
|---|---|---|
| `CancellationError` | Tác vụ ngừng do yêu cầu hủy được quan sát | Thường không hiện banner “Lỗi tải” |
| Lỗi mạng tạm thời | Không tải được/timeout/đứt kết nối | Giữ trạng thái phù hợp, retry có kiểm soát |
| 401 hoặc hết phiên | Cần làm mới phiên hoặc đăng nhập lại | Điều phối auth đúng quyền |
| 403 | Không có quyền | Không hiển thị dữ liệu protected |
| 404 / bản ghi đã xóa | Dữ liệu không còn | NotFound, đường quay lại rõ |
| Lỗi ghi local DB | Phiếu chưa được commit | Không báo đã lưu |
| Server ACK mất sau khi đã commit | Không biết kết quả từ góc nhìn client | Retry qua outbox cùng operation ID |

**Không bắt mọi lỗi rồi coi là hủy.** Ngược lại, đừng bắt `CancellationError` và hiện alert “Có lỗi mạng” mỗi khi người dùng chuyển màn.

### 6.4. defer và dọn dẹp khi hủy

```swift
@MainActor
final class SingleFlightLoader {
    private(set) var isLoading = false

    func load(
        id: UUID,
        reader: any InventoryReading
    ) async throws -> InventoryForm? {
        guard !isLoading else { return nil }
        isLoading = true
        defer { isLoading = false }

        let form = try await reader.loadForm(id: id)
        try Task.checkCancellation()
        return form
    }
}
```

Ở đây, `defer` bảo đảm `isLoading` được reset khi hàm kết thúc bình thường hoặc ném lỗi, kể cả `CancellationError`. `guard !isLoading` tạo **chính sách chỉ cho một lần tải đang chạy**, phù hợp khi màn hình muốn bỏ qua yêu cầu trùng. Giá trị `nil` có nghĩa lần gọi bị từ chối vì đang tải, **không phải phiếu không tồn tại**. Nếu người dùng đổi từ phiếu A sang B và cần tải B ngay, chính sách single-flight này **không phù hợp**: phải hủy/thay request và dùng **request ID/generation guard**, như ví dụ SwiftUI ở mục sau. Không tạo một `Task` mới trong `defer` chỉ để tắt loading indicator: công việc dọn sẽ rời structured scope và có thể chạy sau yêu cầu mới. Với cleanup bất đồng bộ, cần thiết kế owner và cancellation policy riêng.

## 7. Cancellation handler và API callback kế thừa

`withTaskCancellationHandler(operation:onCancel:)` hỗ trợ phản ứng với yêu cầu hủy để báo cho tài nguyên bên ngoài, chẳng hạn một SDK callback-based cần lệnh `cancel()`. Nhưng handler **không tự tạo CancellationError**, **không tự resume continuation** và có thể chạy đồng thời với phần operation.

### 7.1. Những trách nhiệm của một adapter đúng

Giả sử SDK cũ có:

```swift
protocol LegacyDownload: AnyObject {
    func begin(
        completion: @escaping (Result<Data, Error>) -> Void
    )
    func cancel()
}
```

Nếu bọc bằng `withCheckedThrowingContinuation`, cần bảo đảm:

1. **Continuation được resume đúng một lần** trong mọi nhánh thành công, lỗi và cancel.
2. Không có race khi `cancel` đến **trước lúc SDK đăng ký callback**.
3. Gọi cancel lên operation thực theo đúng thread/actor requirement của SDK.
4. Không giữ cycle giữa callback, adapter và controller.
5. Callback đến **sau cancel** không resume lần thứ hai hoặc ghi UI đã đóng.
6. Kết quả được chuyển qua boundary an toàn và chính sách cancellation đã định nghĩa.

Ví dụ minh họa ý tưởng cho **SDK chỉ callback một lần**:

```swift
func legacyReadOnce(
    register: (@escaping (Result<String, Error>) -> Void) -> Void
) async throws -> String {
    try await withCheckedThrowingContinuation { continuation in
        register { result in
            continuation.resume(with: result)
        }
    }
}
```

**Đây chỉ là adapter tối giản, không cancellation-aware**, chỉ an toàn khi `register` có hợp đồng luôn gọi completion **đúng một lần**. Nếu SDK đôi khi không callback khi hủy, task có thể bị treo. Không mang nguyên mẫu này vào production cho camera, location, Bluetooth hoặc network callback phức tạp mà chưa thiết kế một **completion gate/lock hoặc actor quản lý trạng thái nhất quán** và lệnh cancel tài nguyên.

### 7.2. onCancel không được cập nhật UIKit trực tiếp tùy ý

`onCancel` cần được xem như một callback đồng bộ, có thể chạy trên executor khác và đua với completion. Không truy cập trực tiếp state cô lập `@MainActor` từ handler rồi hy vọng Swift concurrency “tự chuyển main”:

```text
withTaskCancellationHandler:
    operation:
        await SDK operation / continuation
    onCancel:
        signal underlying operation to cancel safely
        signal completion gate if SDK cannot callback

UI:
    await result or catch CancellationError
    verify request token and MainActor
    render only if destination is still current
```

Với `URLSession.data(for:)`, hãy **ưu tiên API async chuẩn** thay vì tự bọc callback khi không có lý do cụ thể. Nó đã tích hợp với Swift concurrency và nhiều trường hợp cancellation. Tuy nhiên, hủy client request **không phải rollback** nếu server đã xử lý một lệnh ghi.

## 8. Retry, timeout và giới hạn của cancellation

Một chiến lược retry đúng phải xét **loại lỗi**, **số lần thử**, **backoff**, **idempotency**, **lifecycle** và **tình trạng mạng**; không chỉ đặt một vòng `while true`.

### 8.1. Retry chỉ khi lỗi tạm thời

| Tình huống | Retry tự động? | Điều kiện |
|---|---|---|
| Hủy vì màn hình không còn cần dữ liệu | Thường không | Không biến cancellation thành yêu cầu mới |
| Timeout tải GET idempotent | Có thể | Giới hạn số lần, backoff, user feedback |
| Lỗi 403 | Không tự retry vô hạn | Quyền truy cập phải được xử lý |
| Phiếu offline đã commit, upload mất ACK | Có thể | Cùng operation ID và backend idempotent |
| Lỗi validation | Không | Người dùng phải sửa input |
| Storage full | Không retry liên tục trong UI | Thông điệp rõ và cơ chế khắc phục |

### 8.2. Ví dụ backoff có hỗ trợ hủy

```swift
func loadWithLimitedRetry(
    id: UUID,
    reader: any InventoryReading,
    isTransient: (Error) -> Bool
) async throws -> InventoryForm {
    let delays: [UInt64] = [
        0,
        250_000_000,
        750_000_000
    ]

    for (attempt, delay) in delays.enumerated() {
        try Task.checkCancellation()
        if delay > 0 {
            try await Task.sleep(nanoseconds: delay)
        }
        do {
            return try await reader.loadForm(id: id)
        } catch {
            try Task.checkCancellation()
            if !isTransient(error) || attempt == delays.count - 1 {
                throw error
            }
        }
    }
    // Mọi vòng lặp chỉ trả hoặc throw; nhánh này bảo vệ cấu trúc.
    throw CancellationError()
}
```

Đây là ví dụ logic retry **giới hạn ba lần**, chưa có jitter hay phân loại lỗi cụ thể. Hàm `isTransient` phải được xây từ lỗi/network policy của dự án. Đừng retry `POST` tạo phiếu như thể nó luôn idempotent; với write operation, phải lưu operation ID ổn định, transaction/outbox và hỗ trợ chống trùng phía server.

### 8.3. Timeout không bảo đảm dừng tức thì mọi tài nguyên

Một timeout có thể được thực hiện bằng cấu hình request (`URLRequest.timeoutInterval`, `URLSessionConfiguration`) hoặc cơ chế race giữa operation và timer trong structured concurrency. Nhưng **timeout thường kết thúc quyền chờ của caller, không cam kết backend chưa xử lý**. Với task group, `cancelAll()` vẫn chỉ là yêu cầu hủy; child không hợp tác có thể khiến scope phải đợi nó hoàn tất.

Vì vậy:

- GET/read: có thể retry theo giới hạn nếu phù hợp.
- POST/create: cần idempotency key/operation ID khi có retry.
- Ghi database cục bộ: transaction phải có hậu điều kiện rõ; không mặc định hủy một UI task sẽ rollback mọi dữ liệu đã commit.
- Scanner/SDK camera: cancellation yêu cầu dừng session/stream qua API thật, không chỉ đặt cờ UI.

## 9. MainActor và cập nhật UI đúng nơi

**UIKit và SwiftUI có những yêu cầu về actor isolation khi tương tác với giao diện.** Swift concurrency dùng `@MainActor` để diễn đạt vùng code cần tuần tự hóa trên main actor. Với model giao diện, gắn `@MainActor` giúp giảm những cập nhật ngoài ngữ cảnh UI và làm compiler hỗ trợ phát hiện cách truy cập sai.

```swift
import SwiftUI

@MainActor
final class SimpleInventoryModel: ObservableObject {
    @Published private(set) var title = "Chưa tải"

    func setLoadedTitle(_ value: String) {
        title = value
    }
}
```

`@Published` cho SwiftUI quan sát state trong mô hình `ObservableObject` (đặc biệt hữu ích cho dự án hỗ trợ các phiên bản iOS cũ). Với Observation `@Observable` trên nền tảng hỗ trợ, nguyên tắc actor isolation vẫn quan trọng; thay cơ chế observation **không làm shared mutable state tự trở nên an toàn**.

### 9.1. MainActor không có nghĩa mọi công việc được chạy nhanh

Nếu một method `@MainActor` chạy vòng CPU nặng hàng giây mà không nhường executor, UI vẫn bị chặn:

```swift
@MainActor
func badMainActorWork() {
    // KHÔNG nên thực hiện tính toán CPU tốn thời gian ở đây.
    var sum = 0
    for number in 0..<2_000_000 {
        sum &+= number
    }
    _ = sum
}
```

Đây là **một ví dụ anti-pattern**, không phải benchmark. Để giữ UI mượt, đưa tính toán và I/O phù hợp xuống data/service layer với boundary concurrency rõ ràng, rồi **trở về MainActor** khi cần cập nhật UI. `Task { @MainActor in ... }` cũng không biến phần tính toán đồng bộ bên trong thành công việc chạy nền.

### 9.2. `MainActor.run` và actor-isolated methods

Trong các ngữ cảnh không cô lập main actor, khi cần cập nhật một giá trị UI và dữ liệu được chuyển qua boundary đúng:

```swift
func publishLoadedTitle(
    _ title: String,
    to model: SimpleInventoryModel
) async {
    await MainActor.run {
        model.setLoadedTitle(title)
    }
}
```

Code trên giả định `model` có owner hợp lệ trong lúc gọi. Không chạy `MainActor.run` cho toàn bộ network request chỉ vì cuối cùng muốn chỉnh một label. Mỗi bước nên có **actor boundary** tự nhiên: service đọc dữ liệu, domain xử lý và UI nhận kết quả.

## 10. SwiftUI: gắn công việc vào view bằng `.task(id:)`

SwiftUI hỗ trợ `.task { ... }` và `.task(id: ...) { ... }` (từ iOS 15) để tạo công việc bất đồng bộ **do view quản lý theo lifecycle**. SwiftUI có thể hủy task khi view không còn cần nó hoặc khi giá trị `id` đổi. Đây là công cụ phù hợp cho **tải dữ liệu phục vụ UI đang hiển thị**.

### 10.1. Tránh stale results bằng cả cancellation và request identity

Một model `@MainActor` có thể giữ generation token để bảo đảm **chỉ request mới nhất** được sửa state khi nhiều lần load đang chồng lên nhau.

```swift
import Foundation
import SwiftUI

enum InventoryDetailPhase {
    case idle
    case loading
    case loaded(InventoryForm)
    case failed(String)
}

@MainActor
final class InventoryDetailModel: ObservableObject {
    @Published private(set) var phase: InventoryDetailPhase = .idle

    private let reader: any InventoryReading
    private var latestRequestID = UUID()

    init(reader: any InventoryReading) {
        self.reader = reader
    }

    func load(id: UUID) async {
        guard !Task.isCancelled else { return }

        let requestID = UUID()
        latestRequestID = requestID
        phase = .loading

        do {
            let form = try await reader.loadForm(id: id)
            try Task.checkCancellation()
            guard requestID == latestRequestID else { return }
            phase = .loaded(form)
        } catch is CancellationError {
            // Hủy task không phải lỗi mạng.
            guard requestID == latestRequestID else { return }
            phase = .idle
        } catch {
            guard !Task.isCancelled,
                  requestID == latestRequestID else { return }
            phase = .failed("Chưa tải được phiếu. Hãy thử lại.")
        }
    }
}
```

**Hai lớp bảo vệ:**

- `Task.checkCancellation()` ngăn dùng kết quả sau khi task đã bị yêu cầu hủy.
- `latestRequestID` ngăn một task cũ cập nhật state khi một request mới đã bắt đầu, kể cả khi implementation cũ không hợp tác với cancellation.

Ở nhánh lỗi, request cũ không được đặt lại `loading` hoặc `phase` của request mới. Việc `catch is CancellationError` đưa trạng thái hiện tại về `.idle` chỉ áp dụng nếu **đúng request đó vẫn là request cuối**; ứng dụng thật có thể chọn giữ dữ liệu cũ khi màn bị ẩn hoặc hiện skeleton theo chính sách sản phẩm.

**Không hiển thị `error.localizedDescription` từ SDK cho người dùng** khi chưa phân loại: nó có thể có chi tiết kỹ thuật hoặc dữ liệu nhạy cảm. Hãy chuyển lỗi qua một mapping có nghĩa như NotFound, AccessDenied, RetryableError và SessionExpired.

### 10.2. SwiftUI View sở hữu model theo identity của màn

```swift
@MainActor
struct InventoryDetailScreen: View {
    let formID: UUID
    @StateObject private var model: InventoryDetailModel

    init(formID: UUID, reader: any InventoryReading) {
        self.formID = formID
        _model = StateObject(
            wrappedValue: InventoryDetailModel(reader: reader)
        )
    }

    var body: some View {
        Group {
            switch model.phase {
            case .idle:
                Text("Chưa tải dữ liệu")
            case .loading:
                ProgressView("Đang tải phiếu")
            case .loaded(let form):
                VStack(alignment: .leading, spacing: 12) {
                    Text("Mã hàng: " + form.code)
                    Text("Số lượng: " + String(form.quantity))
                }
            case .failed(let message):
                Text(message)
            }
        }
        .task(id: formID) {
            await model.load(id: formID)
        }
    }
}
```

`InventoryDetailModel` là `ObservableObject` do screen **sở hữu** qua `@StateObject`; `reader` được inject từ ngoài. Trong dự án sử dụng Observation từ iOS 17, có thể dùng `@Observable` và `@State` cho model với ownership tương ứng; đừng trộn các property wrappers mà không xét deployment target.

Chú ý:

- `.task(id: formID)` quản lý task trực tiếp gọi `model.load(id:)`; khi ID đổi, SwiftUI hủy task cũ và bắt đầu task mới theo lifecycle.
- Model giữ `latestRequestID` để chống **lỗi logic do kết quả đến muộn** khi nhiều lời gọi cùng tồn tại.
- Nếu cần refresh bằng nút bấm, phải quy định cách gọi thêm `load` và quản lý cạnh tranh với `.task(id:)`, hoặc đưa refresh vào một trigger/version của cùng owner.
- Nếu dependency `reader` đổi nhưng screen **giữ identity**, `@StateObject` có thể tiếp tục giữ model cũ. Điều này cần được tính trong cấu trúc dependency injection, không cố sửa bằng tạo UUID mới mọi lần render.
- Khi app chỉ hiển thị một màn `FormDetail` lúc ngoại tuyến, `reader` có thể ưu tiên local repository; màn hình không cần phụ thuộc kết nối mạng để hiển thị phiếu đã commit.

### 10.3. `.task(id:)` có phải công việc nền không?

Không. `.task` phục vụ **vòng đời một view** và bị hủy theo yêu cầu giao diện. Nó **không phải scheduler bảo đảm hoàn thành khi app chuyển nền hoặc bị hệ thống kết thúc**. Thích hợp để tải dữ liệu, tìm kiếm hoặc quan sát luồng trạng thái trong lúc UI cần; **không phải owner duy nhất** của lệnh tạo phiếu phải lưu bền vững.

### 10.4. Debounce tìm kiếm đúng hướng

```swift
struct SearchExample: View {
    @State private var query = ""
    @State private var results: [InventoryForm] = []
    let reader: any InventorySearching

    var body: some View {
        VStack {
            TextField("Tìm mã phiếu", text: $query)
            List(results, id: \.id) { form in
                Text(form.code)
            }
        }
        .task(id: query) {
            do {
                try await Task.sleep(nanoseconds: 350_000_000)
                try Task.checkCancellation()
                let loaded = try await reader.search(query: query)
                try Task.checkCancellation()
                results = loaded
            } catch is CancellationError {
                // Thay đổi query hoặc rời view: không báo lỗi.
            } catch {
                // UI thật cần error state/retry và request generation.
            }
        }
    }
}

protocol InventorySearching: Sendable {
    func search(query: String) async throws -> [InventoryForm]
}
```

Mẫu này minh họa `Task.sleep` bị hủy khi query đổi, giảm request cho từng phím gõ. **Không coi là hoàn thiện để dùng ngay trong production:** nếu user đổi A → B → A nhanh hoặc service không hợp tác với cancellation, chỉ dùng `Task.checkCancellation` có thể chưa thể hiện toàn bộ chính sách **generation** cho nhiều request cùng giá trị; model ở mục 10.1 xử lý rõ hơn. Cần quy định query rỗng, kết quả stale, thông điệp loading/error và privacy với từ khóa tìm kiếm.

### 10.5. Khi screen đang bị dismiss

SwiftUI có thể hủy view task khi destination bị pop hoặc sheet bị đóng, nhưng việc đặt một tác vụ mới vào `Task { ... }` từ bên trong `.task` **tách nó ra khỏi child scope**, nên nó không tự nhận chính sách hủy giống task `.task`. Đừng dùng cách đó để âm thầm “giữ công việc sống lâu hơn” mà không có owner phù hợp.

## 11. UIKit: giữ Task handle và hủy theo vòng đời controller

UIKit không có modifier `.task` giống SwiftUI. Một controller thường bắt đầu tác vụ từ `viewDidAppear`, `viewDidLoad` hoặc nút bấm; nếu cần hủy, nó phải giữ `Task` handle và xác định **callback nào đánh dấu công việc UI không còn cần thiết**.

### 11.1. Ví dụ tránh giữ controller mạnh suốt thời gian I/O

```swift
import UIKit

@MainActor
final class InventoryDetailViewController: UIViewController {
    private let formID: UUID
    private let reader: any InventoryReading
    private let codeLabel = UILabel()
    private var loadTask: Task<Void, Never>?
    private var currentRequestID = UUID()

    init(formID: UUID, reader: any InventoryReading) {
        self.formID = formID
        self.reader = reader
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Sử dụng init(formID:reader:)")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        codeLabel.numberOfLines = 0
        codeLabel.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(codeLabel)
        NSLayoutConstraint.activate([
            codeLabel.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor,
                constant: 20
            ),
            codeLabel.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor,
                constant: -20
            ),
            codeLabel.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor,
                constant: 24
            )
        ])
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        refresh()
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        cancelVisibleRequest()
    }

    private func refresh() {
        loadTask?.cancel()
        let id = UUID()
        currentRequestID = id
        let formID = self.formID
        let reader = self.reader
        codeLabel.text = "Đang tải…"

        loadTask = Task { [weak self] in
            do {
                let form = try await reader.loadForm(id: formID)
                try Task.checkCancellation()
                guard let self,
                      self.currentRequestID == id,
                      self.view.window != nil else { return }
                self.codeLabel.text = form.code
            } catch is CancellationError {
                // Đóng controller hoặc đổi request: không hiện lỗi.
            } catch {
                guard let self,
                      self.currentRequestID == id,
                      self.view.window != nil,
                      !Task.isCancelled else { return }
                self.codeLabel.text = "Chưa tải được phiếu"
            }
        }
    }

    private func cancelVisibleRequest() {
        loadTask?.cancel()
        loadTask = nil
        currentRequestID = UUID()
    }
}
```

**Ý nghĩa ownership:**

- `refresh()` tạo request mới, hủy request trước và gán token mới.
- `[weak self]` không giữ controller mạnh trong lúc `await reader.loadForm`; chỉ lấy `self` mạnh **sau khi dữ liệu trả về và đã qua cancellation check**.
- `currentRequestID` ngăn callback của request cũ ghi UI sau lần refresh mới.
- `viewDidDisappear` trong ví dụ hủy tải **chỉ phục vụ màn hình đang thấy**. Một số sản phẩm có màn bị che tạm thời mà muốn giữ data prefetch; khi đó owner và chính sách khác có thể phù hợp hơn.
- UI cần map lỗi rõ, hiển thị loading/error/empty và cập nhật typography/accessibility; ví dụ chỉ minh họa task ownership.

**Caveat:** `[weak self]` không tự làm task dừng: cancellation vẫn phải có đường gọi. Không dùng `deinit` làm điểm duy nhất để hủy nếu task đang capture mạnh `self`, vì cycle có thể khiến `deinit` không được gọi khi mong đợi.

### 11.2. Những việc không nên dừng chỉ vì `viewDidDisappear`

Tải dữ liệu chỉ để render màn hình có thể hủy khi không còn visible. Nhưng một transaction lưu phiếu đã được người dùng xác nhận có thể cần owner rộng hơn controller:

```text
UI tap Save
    -> SaveInventoryUseCase
    -> durable DB transaction (form + outbox)
    -> SavedLocally

View disappears:
    -> stop visible loading / camera preview / UI observation
    -> do not erase already committed form
```

Hủy `Task` UI không thay thế chính sách xử lý transaction đang commit dở; data layer phải dùng transaction/atomicity, xử lý các trường hợp cancellation phù hợp và cho phép app kiểm tra trạng thái dữ liệu khi mở lại.

## 12. Actor isolation và mutable state an toàn

Một `actor` trong Swift giúp cô lập **mutable state** trong một miền truy cập được điều phối. Actor không tự là thread riêng; nó quản lý quyền truy cập tới state. Các lời gọi xuyên actor thường cần `await`, và dữ liệu đi qua ranh giới cần phù hợp yêu cầu `Sendable` của compiler/toolchain.

### 12.1. Actor quản lý một sequence number

```swift
actor OperationSequence {
    private var nextValue = 1

    func allocate() -> Int {
        let result = nextValue
        nextValue += 1
        return result
    }
}

func allocateNumbers(_ sequence: OperationSequence) async -> (Int, Int) {
    let first = await sequence.allocate()
    let second = await sequence.allocate()
    return (first, second)
}
```

Các lời gọi vào cùng actor được điều phối để `nextValue` không bị hai executor tự ý ghi đồng thời. Tuy nhiên, **không giả định thứ tự gọi từ nhiều tasks khác nhau được bảo đảm**; thứ tự thực thi giữa các task đồng thời là vấn đề khác với quyền truy cập bộ nhớ an toàn.

### 12.2. Actor không chặn mọi logical race khi có await

**Actor reentrancy** nghĩa là trong lúc một actor-isolated async method đang tạm dừng tại `await`, một lời gọi khác tới cùng actor có thể được chạy. Ví dụ cache chọn kết quả mới nhất:

```swift
actor InventoryCache {
    private var latestLoadID = UUID()
    private var cachedForm: InventoryForm?

    func refresh(
        id: UUID,
        reader: any InventoryReading
    ) async throws {
        let requestID = UUID()
        latestLoadID = requestID

        let form = try await reader.loadForm(id: id)
        try Task.checkCancellation()

        // Actor có thể đã nhận request khác trong lúc await.
        guard requestID == latestLoadID else { return }
        cachedForm = form
    }

    func currentForm() -> InventoryForm? {
        cachedForm
    }
}
```

Nếu gọi `refresh(X)` rồi `refresh(Y)`, completion X đến muộn sẽ **không** ghi `cachedForm` lên Y sau khi Y đã đánh dấu request mới. Mặc dù actor bảo vệ shared state, **cần guard logic** để giữ invariant. Nếu use case cần consistency giữa nhiều bản ghi hoặc một transaction, chỉ actor isolation chưa đủ để thay database transaction.

### 12.3. Sendable là hợp đồng chuyển dữ liệu

```swift
struct SyncOperation: Sendable, Identifiable {
    let id: UUID
    let formID: UUID
    let kind: String
}
```

Một `struct` chứa dữ liệu giá trị bất biến thường dễ đáp ứng `Sendable`. Ngược lại, một class có `var` mutable được nhiều tasks cùng dùng không tự an toàn. Khi compiler cảnh báo capture non-Sendable data qua concurrency boundary, hãy xem lại ownership và đồng bộ thật, thay vì thêm `@unchecked Sendable` chỉ để tắt cảnh báo.

`@unchecked Sendable` chuyển trách nhiệm chứng minh thread safety sang lập trình viên; chỉ dùng khi có lock/actor/immutable contract rõ và test đầy đủ. Với Swift 6 strict concurrency, các diagnostic có thể trở thành lỗi build thay vì chỉ là cảnh báo theo thiết lập dự án.

### 12.4. Actor không tự giải quyết deadlock/livelock logic

Swift actors giúp tránh một lớp data race, nhưng code vẫn có thể:

- Chờ lẫn nhau qua những dependency không có tiến độ.
- Viết logic sai sau `await` vì invariant đã đổi.
- Chạy I/O quá lâu hoặc bỏ qua cancellation.
- Tạo unbounded tasks làm cạn tài nguyên.
- Gọi SDK callback không theo đúng actor/thread contract.

Giữ API actor ngắn, làm rõ điểm `await` và kiểm tra state lại sau khi trở về.

## 13. AsyncSequence và dòng sự kiện liên tục

Không phải tác vụ nào cũng có **một kết quả** rồi kết thúc. Dữ liệu sync status, vị trí, BLE state, tiến độ download hoặc thay đổi database có thể tạo **chuỗi sự kiện bất đồng bộ**.

### 13.1. Quan sát trạng thái đồng bộ qua AsyncStream

```swift
enum SyncStatus: Sendable {
    case pending
    case synced
    case needsAttention
}

struct SyncUpdate: Sendable {
    let formID: UUID
    let status: SyncStatus
}

protocol SyncObserving: Sendable {
    func updates() async -> AsyncStream<SyncUpdate>
}

@MainActor
final class SyncStatusModel: ObservableObject {
    @Published private(set) var status: SyncStatus = .pending

    func observe(
        formID: UUID,
        source: any SyncObserving
    ) async {
        let stream = await source.updates()
        for await update in stream {
            if Task.isCancelled { break }
            guard update.formID == formID else { continue }
            status = update.status
        }
    }
}
```

Đây là **consumer**, không phải đầy đủ implementation `AsyncStream`. Producer phải định nghĩa:

- Khi nào stream bắt đầu và kết thúc.
- Ai giữ continuation và **finish** nó khi không còn dữ liệu.
- Cách xử lý cancellation/termination để gỡ delegate/listener.
- Buffering/backpressure khi producer phát nhanh hơn consumer.
- Trạng thái đầu tiên lấy từ database hay chỉ nhận những event phát sau lúc subscribe.

Nếu dùng `SwiftUI .task(id: formID)` để chạy `observe`, view task có thể bị cancel khi rời màn. Nhưng **producer vẫn phải cleanup**; việc consumer ngừng không bảo đảm callback của SDK tự ngừng phát.

### 13.2. Không bỏ qua cập nhật cuối cùng quan trọng

Một kênh event UI chỉ hoạt động khi màn đang mở **không phải nguồn chân lý** cho `Synced` hoặc `Conflict`. Status đã commit phải nằm trong repository/database; UI mở lại đọc snapshot hiện tại rồi mới quan sát các update tiếp theo. Nếu chỉ nghe notification đang bay qua, người dùng có thể mất sự thật đồng bộ khi app không foreground.

## 14. Khi nào dùng async-await, actor, operation queue hoặc SDK callback?

| Nhu cầu | Hướng tiếp cận | Lưu ý |
|---|---|---|
| Một HTTP request | `URLSession` async APIs | Lỗi, HTTP status, auth, cancel |
| Hai request độc lập | `async let` | Không bắt buộc theo thứ tự |
| Nhiều request số lượng động | Task group hoặc service giới hạn đồng thời | Backpressure và thứ tự kết quả |
| UI nhấn nút UIKit | `Task` handle có owner | Hủy hoặc tiếp nhận kết quả đúng lifecycle |
| UI SwiftUI tải theo ID | `.task(id:)` | Task hủy khi ID/lifecycle đổi |
| Shared mutable state | Actor hoặc synchronization thích hợp | Reentrancy sau await |
| Luồng event liên tục | AsyncSequence/AsyncStream hoặc API stream thích hợp | Cleanup, buffering và ownership |
| SDK callback cũ | Adapter với continuation + cancellation gate | Resume đúng một lần, thread safety |
| Truy cập database | Repository/transaction phù hợp với persistence library | Actor không thay transaction |
| Công việc sync phải sống qua đóng màn/process death | Durable outbox + API nền iOS theo điều kiện | Không phải `Task.detached` |
| Tính toán CPU dài | Service/executor phù hợp với actor boundary | Không chạy đồng bộ nặng trên MainActor |

### 14.1. `Task.detached` không phải bản tương đương Android WorkManager

Trên Android, `WorkManager` lưu yêu cầu công việc để hệ thống chạy theo điều kiện. Trên iOS, `Task.detached` vẫn chỉ là **task trong tiến trình hiện tại**, không thể bảo đảm sống qua termination, reboot hoặc force-quit.

Khi cần đồng bộ phiếu sau này, phải lưu **dữ liệu và operation ID** trong một kho bền vững, rồi nhờ các cơ chế chạy nền iOS phù hợp loại tác vụ khi hệ thống cho phép. Một detached task không thể tự biến thành một lịch trình đáng tin cậy.

## 15. Tác vụ nền iOS và offline-first

Ứng dụng **Kiểm Kê Nhanh** cần cho phép người dùng tạo phiếu khi mất mạng. Flow đúng:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as SwiftUI / UIKit
    participant VM as EditorModel
    participant UC as Save use case
    participant DB as Local DB + Outbox
    participant WORK as Sync service
    participant API as Backend
    U->>UI: Nhập phiếu và bấm Lưu
    UI->>VM: Save(draft snapshot)
    VM->>UC: Validate + save locally
    UC->>DB: Transaction(form + operationID)
    DB-->>UC: Commit thành công
    UC-->>VM: SavedLocally(formID)
    VM-->>UI: Hiện "Đã lưu trên thiết bị"
    Note over UI,DB: View/scene có thể biến mất sau commit
    WORK->>DB: Đọc outbox khi iOS cho phép chạy
    WORK->>API: Gửi operationID ổn định
    alt ACK
        API-->>WORK: Success
        WORK->>DB: Mark Synced
    else Lỗi tạm thời
        API-->>WORK: Retryable failure
        WORK->>DB: Giữ Pending
    end
```

**Nguồn chân lý của phiếu đã lưu là database**, không phải một `@Published saved = true` đang nằm trong ViewModel. Nếu màn hình bị đóng trong lúc upload, phiếu vẫn có thể được đồng bộ sau khi app có cơ hội chạy, dựa trên outbox.

### 15.1. Hợp đồng lưu cục bộ và sync

```swift
struct InventoryDraft: Sendable {
    let code: String
    let quantity: Int
}

enum SaveOutcome: Sendable {
    case savedLocally(formID: UUID)
    case invalidInput
    case storageUnavailable
}

protocol InventorySaving: Sendable {
    func save(_ draft: InventoryDraft) async -> SaveOutcome
}
```

Hợp đồng `.savedLocally` chỉ trả **sau khi cả phiếu và outbox đã commit cùng transaction** trong implementation. Không gộp `savedLocally` với `synced`: mất mạng không biến phiếu đã commit thành “chưa lưu”, và backend ACK mới xác nhận đồng bộ.

### 15.2. Điểm cancellation khó: hủy UI khi transaction đang chạy

Giả sử người dùng bấm Lưu, app tạo một task, rồi người dùng đóng sheet ngay. Khi UI task bị hủy, ba tình huống có thể xảy ra:

1. **Chưa bắt đầu transaction:** data layer có thể nhận cancellation và không tạo phiếu.
2. **Transaction đang chạy:** implementation phải bảo đảm atomicity; hoặc rollback toàn bộ, hoặc commit toàn bộ theo hợp đồng storage.
3. **Transaction đã commit:** cancellation đến muộn **không được xóa phiếu đã lưu**. Khi màn mở lại, repository phải phản ánh đúng dữ liệu hiện có.

UI **không được kết luận “chưa lưu” chỉ từ việc task bị cancel** nếu transaction có thể đã commit. Cần xem hậu điều kiện tại repository, ID/operation ID hoặc lần đọc lại sau khi mở app.

Một số sản phẩm cần đảm bảo lệnh Save được giao cho một app-scoped owner hoặc durable queue trước khi dismiss UI; một số chọn yêu cầu người dùng ở lại cho tới khi commit local xong. Đây là **quyết định UX/consistency**, không giải quyết bằng một `Task { ... }` tự do.

### 15.3. Đồng bộ khi app nền

iOS có các cơ chế như `BGTaskScheduler`, background `URLSession` cho loại transfer được hỗ trợ, và những background modes chuyên biệt tùy nhu cầu/entitlements. Những API đó:

- Có **điều kiện và chính sách của hệ điều hành**.
- Không hứa chạy đúng sau 5 phút hoặc bất kể người dùng force-quit.
- Có thể bị giới hạn bởi pin, mạng, cấu hình thiết bị, quyền hệ thống hoặc chính sách App Store.
- Cần recovery từ kho bền vững nếu công việc bị gián đoạn.

Vì thế, **Task priority** và `Task.detached` không phải cách “giữ app chạy mãi”. Cách đúng là thiết kế thao tác **có thể tiếp tục từ dữ liệu đã commit**, chứ không phụ thuộc một `Task` object trong RAM.

## 16. Quyền truy cập, camera và luồng SDK

Một màn hình có nút quét mã có thể tạo task để kiểm tra quyền camera, request authorization hoặc khởi tạo session. Tuy nhiên, **quyền camera thuộc iOS**, không thuộc một biến `@State cameraGranted` được lưu vĩnh viễn.

### 16.1. Luồng theo owner

```text
User nhấn Quét:
    -> UI/CameraCoordinator kiểm tra AVAuthorizationStatus
    -> nếu chưa quyết định, xin quyền qua API iOS phù hợp
    -> nếu được phép, bắt đầu scanner có lifecycle rõ
    -> nếu từ chối, hiển thị nhập mã thủ công
    -> nếu view/scene không còn active, dừng preview/stream

Scanner callback:
    -> trả Scanned(code) hoặc Cancelled / PermissionDenied
    -> cập nhật draft qua MainActor/owner phù hợp
    -> không tự ghi phiếu khi chỉ vừa quét được mã
```

Với API callback cũ, bảo vệ continuation khỏi resume hai lần khi scanner phát nhiều mã và user dismiss cùng lúc. Trạng thái `AVCaptureSession` phải được quản lý trên queue/actor phù hợp theo hợp đồng SDK; **không đặt khởi tạo hoặc stop session nặng trong `body` SwiftUI** và không giữ controller chỉ để task sống lâu.

### 16.2. Callback đến sau khi modal đóng

Khi scanner modal bị đóng:

- Hủy hoặc dừng luồng camera theo API thực.
- Đánh dấu operation session/token không còn hiện hành.
- Bỏ qua callback cũ hoặc chuyển nó vào pipeline nghiệp vụ đã được thiết kế rõ.
- Không tự `present` alert hoặc thay text trên controller không còn trong window.
- Nếu có thao tác bền vững đã commit trước đó, **không rollback nhầm** do UI lifecycle.

## 17. Kiểm thử Swift concurrency không dựa vào sleep ngẫu nhiên

Lỗi concurrency thường chỉ xảy ra trong một thứ tự hiếm: response A về sau B, cancellation khi response vừa tới, notification mở một screen khác hoặc background task tiếp tục sau khi view đóng. Test dựa vào `Task.sleep(0.2s)` để “hy vọng task đã bắt đầu” dễ chập chờn trên CI.

### 17.1. XCTest async/await

```swift
import XCTest

final class CancellationTests: XCTestCase {
    func testSleepThrowsWhenTaskIsCancelled() async {
        let task = Task {
            try await Task.sleep(nanoseconds: 10_000_000_000)
        }
        task.cancel()

        do {
            try await task.value
            XCTFail("Kỳ vọng sleep bị hủy")
        } catch is CancellationError {
            // PASS: cancellation được API sleep quan sát.
        } catch {
            XCTFail("Loại lỗi không mong đợi")
        }
    }
}
```

Test trên kiểm tra **một API cancellation-aware** chứ không kiểm tra network hay việc một SDK cũ thực sự dừng. Sử dụng `XCTest` asynchronous methods theo toolchain/test target của dự án.

### 17.2. Fake điều khiển thứ tự completion

Một actor fake có thể giữ các continuations và cho phép test quyết định **yêu cầu nào trả về trước** mà không phụ thuộc timing của network thật.

```swift
actor ControlledInventoryReader: InventoryReading {
    private var waiting:
        [UUID: CheckedContinuation<InventoryForm, Error>] = [:]
    private var registered:
        [UUID: [CheckedContinuation<Void, Never>]] = [:]

    func loadForm(id: UUID) async throws -> InventoryForm {
        try await withCheckedThrowingContinuation { continuation in
            waiting[id] = continuation
            let observers = registered.removeValue(forKey: id) ?? []
            for observer in observers {
                observer.resume()
            }
        }
    }

    func waitUntilRegistered(id: UUID) async {
        if waiting[id] != nil { return }
        await withCheckedContinuation { continuation in
            registered[id, default: []].append(continuation)
        }
    }

    func finish(
        id: UUID,
        with result: Result<InventoryForm, Error>
    ) {
        waiting.removeValue(forKey: id)?.resume(with: result)
    }
}
```

**Giới hạn:** fake này giả định **mỗi ID có tối đa một request đang đợi** trong test và chỉ minh họa một harness điều khiển thứ tự. Nó **cố ý không tự hợp tác với cancellation** để có thể kiểm thử phòng thủ của ViewModel trước một nguồn dữ liệu không dừng đúng lúc. Với test nhiều request cùng ID, cần đánh dấu riêng từng request ID thay vì dùng form ID làm khóa.

### 17.3. Kiểm tra kết quả mới nhất thắng

```swift
@MainActor
func testLatestRequestWins() async {
    let fake = ControlledInventoryReader()
    let model = InventoryDetailModel(reader: fake)
    let oldID = UUID()
    let newID = UUID()

    let oldTask = Task { await model.load(id: oldID) }
    await fake.waitUntilRegistered(id: oldID)

    let newTask = Task { await model.load(id: newID) }
    await fake.waitUntilRegistered(id: newID)

    await fake.finish(
        id: newID,
        with: .success(
            InventoryForm(id: newID, code: "NEW", quantity: 2)
        )
    )
    await newTask.value

    await fake.finish(
        id: oldID,
        with: .success(
            InventoryForm(id: oldID, code: "OLD", quantity: 1)
        )
    )
    await oldTask.value

    if case .loaded(let form) = model.phase {
        XCTAssertEqual(form.id, newID)
    } else {
        XCTFail("Kỳ vọng dữ liệu request mới nhất")
    }
}
```

Đây là **hàm kiểm chứng minh họa** trong XCTest target, sử dụng các kiểu từ mục 2, 10 và fake vừa định nghĩa. Vì `waitUntilRegistered` đồng bộ hóa thời điểm fake nhận request, test không cần chèn sleep tùy ý. Trong test suite thật, đặt hàm thành method của `XCTestCase` với cấu hình MainActor phù hợp toolchain. Nên thêm test **cancel oldTask** trước khi fake trả về và xác nhận không báo lỗi mạng, không ghi đè request mới.

### 17.4. Kiểm thử cancellation handler và continuation

Với adapter SDK callback, phải test ít nhất:

1. Callback thành công đúng một lần.
2. Callback lỗi đúng một lần.
3. Callback đến hai lần dù SDK không đúng hợp đồng.
4. User cancel **trước** khi resource operation được đăng ký.
5. User cancel **trong** lúc resource đang chạy.
6. Completion đến cùng thời điểm cancellation.
7. Callback đến **sau** khi view đã dismiss.
8. Không giữ retain cycle và không rò continuation đang chờ.

Test phải bảo đảm **continuation luôn được resume đúng một lần**, kể cả nhánh hủy. Có thể dùng fake SDK và synchronization rõ thay vì gọi phần cứng trong unit test. Những kiểm thử camera thật, permission và scene inactive vẫn cần chạy trên thiết bị.

## 18. Ma trận kiểm thử chức năng

| Mã | Kịch bản | Kết quả cần chứng minh |
|---|---|---|
| CON-01 | Tải một phiếu bằng `async throws` | Trả đúng dữ liệu hoặc lỗi, UI không bị block |
| CON-02 | Hai request độc lập qua `async let` | Kết quả được kết hợp theo hợp đồng |
| CON-03 | Task group tải nhiều IDs | Đủ phần tử, không dựa vào thứ tự completion |
| CON-04 | Group gặp một lỗi | Lỗi không bị nuốt, nhánh còn lại được xử lý theo semantics |
| CON-05 | `Task.sleep` bị cancel | Ném `CancellationError`, không báo lỗi mạng |
| CON-06 | Vòng CPU nhận hủy | Kiểm tra cờ và kết thúc theo chính sách |
| CON-07 | Request A đến muộn sau B | Model chỉ hiện kết quả B |
| CON-08 | SwiftUI đổi `formID` | View task cũ bị yêu cầu hủy, tải ID mới |
| CON-09 | SwiftUI rời màn giữa request | Không còn cập nhật UI rời màn |
| CON-10 | UIKit `viewDidDisappear` | Tải visible-only bị cancel, không giữ controller |
| CON-11 | Service không hợp tác với cancel | Request token chặn dữ liệu cũ |
| CON-12 | Cancel task đang dùng SDK callback | Resource cancel đúng, continuation không treo |
| CON-13 | Callback hoàn tất hai lần | Không double-resume, không crash |
| CON-14 | Actor có hai refresh chồng nhau | Reentrancy guard giữ invariant |
| CON-15 | Strict concurrency checking | Captures/sendable/actor isolation hợp lệ |
| CON-16 | Retry GET gặp lỗi tạm | Giới hạn lần, backoff, dừng được khi cancel |
| CON-17 | Retry gặp 403 | Không thử vô hạn, không lộ protected data |
| CON-18 | Lưu phiếu offline | Commit form và outbox trước SavedLocally |
| CON-19 | Cancel UI lúc transaction đang thực hiện | Không có bản ghi nửa chừng, đọc lại đúng |
| CON-20 | Server commit nhưng ACK bị mất | Gửi lại cùng operation ID, không tạo phiếu trùng |
| CON-21 | App bị hệ thống kill sau commit | Phiếu/outbox còn khi mở lại |
| CON-22 | Force-quit app | Không hứa background task đang chạy sẽ hoàn thành |
| CON-23 | Camera denied rồi modal dismiss | Không có session/callback leak, có nhập tay |
| CON-24 | Camera permission đổi trong Settings | Kiểm tra lại trạng thái OS khi cần |
| CON-25 | Hai scene cùng quan sát status | Data chung đúng, task UI có owner theo scene |
| CON-26 | Dynamic Type và loading/error | Trạng thái dễ đọc, không khóa toàn UI không cần thiết |
| CON-27 | CI chạy race test nhiều lần | Không dựa vào sleep ngẫu nhiên |
| CON-28 | Kết thúc AsyncStream observation | Gỡ listener và tài nguyên producer |
| CON-29 | Token hết hạn trong khi request chờ | Auth/error mapping đúng, không áp state của tài khoản cũ |
| CON-30 | Thay mạng từ offline sang online | Outbox sync theo điều kiện, không cần màn đang mở |

### 18.1. Cấp kiểm thử

- **Unit:** validation, request generation, retry classification, actor invariants, mapping lỗi.
- **Concurrency/async tests:** fake continuations/clock kiểm soát thứ tự, cancellation và cleanup.
- **Integration:** `URLSession` với stub server/URLProtocol phù hợp, DB transaction, outbox và ACK mất.
- **UI/Device:** SwiftUI `.task(id:)`, UIKit lifecycle, camera permission và luồng login/notification.
- **Release/performance:** chạy iPhone/iPad thật, Instruments, memory graph, stress kiểm tra không bị giữ controller/task lâu.

Một snapshot UI đúng màu **không chứng minh** cancellation đúng, không có retain cycle hoặc đã commit DB. Cần kiểm tra cả **trạng thái cuối và số tác vụ thực sự được tạo/hủy**.

## 19. Bài thực hành: kiểm soát tìm kiếm và lưu phiếu khi mạng không ổn định

### Đề bài

Ứng dụng iOS **Kiểm Kê Nhanh** có màn hình tìm mã hàng, mở chi tiết và lưu phiếu. Nhân viên có thể dùng iPhone/iPad, chuyển qua notification, mất mạng hoặc đóng màn hình ngay sau khi bấm Lưu.

Mã hiện tại của nhóm:

```swift
import SwiftUI

struct BrokenSearchScreen: View {
    @State private var query = ""
    @State private var results: [InventoryForm] = []
    let api: any InventorySearching

    var body: some View {
        VStack {
            TextField("Tìm phiếu", text: $query)
            List(results, id: \.id) { form in
                Text(form.code)
            }
        }
        .onChange(of: query) { newQuery in
            Task {
                results = (try? await api.search(query: newQuery)) ?? []
            }
        }
    }
}
```

Đây là đoạn minh họa hướng triển khai lỗi, không nhằm tương thích mọi overload `.onChange` trên các phiên bản iOS. Nhóm đang gặp:

- Gõ nhanh 5 ký tự tạo 5 request; kết quả truy vấn cũ đôi khi ghi đè truy vấn mới.
- Khi điều hướng sang chi tiết, request cũ vẫn có thể cập nhật view.
- Khi backend trả 403, UI hiển thị danh sách rỗng vì `try?` nuốt lỗi.
- Camera SDK callback về sau khi sheet quét đã đóng.
- Một `Task.detached` được dùng để upload sau khi Save và nhóm tin nó sẽ chạy sau process death.
- Phiếu vừa bấm Lưu đã hiện “Đã đồng bộ”, dù thiết bị không có mạng.
- Server có thể đã tạo phiếu nhưng ACK mất; retry lần sau tạo bản ghi trùng.
- Trong actor cache, một refresh trước `await` ghi đè trạng thái được request mới cập nhật.

Hãy giải quyết:

1. **Phân loại công việc**: request tải theo query, quét camera, ghi local DB, upload outbox, quan sát sync status.
2. Chỉ định **owner/lifecycle** cho từng loại: SwiftUI `.task(id:)`, UIKit Task handle, actor/service, repository và scheduler nền.
3. Chuyển màn tìm kiếm sang `.task(id: query)` hoặc ViewModel có task handle, debounce, cancellation và request token.
4. Phân biệt `CancellationError`, lỗi 403, lỗi mạng tạm và NotFound trong presentation.
5. Viết một hàm `async let` tải hai dữ liệu độc lập; giải thích khi nào phải tải tuần tự.
6. Viết một task group giới hạn đồng thời theo chính sách của sản phẩm, nêu thứ tự kết quả.
7. Thiết kế actor cache tránh logical race sau `await`, có ID của request và invariant.
8. Mô tả adapter callback scanner bảo đảm **continuation resume đúng một lần** và dừng session khi cancel.
9. Sửa đường Save thành **transaction form + outbox**, chờ commit rồi mới trả `SavedLocally`; không gán `Synced` khi server chưa ACK.
10. Giải thích vì sao `Task.detached` và task priority không thay thế API nền iOS; đề xuất recovery khi app mở lại.
11. Đề xuất **ba unit tests, ba integration tests và sáu UI/device tests**, gồm mất ACK, hủy khi dismiss, request đến sai thứ tự, callback đúp và process death.

### Gợi ý tự đối chiếu

**Phân loại owner:**

```text
SearchScreen:
    UI query
    .task(id: query) / SearchModel.latestRequestID
    cancellation + debounced request

FormDetail:
    formID -> repository.load
    Loading / Content / NotFound / Forbidden / Failed

Scanner:
    session token + cancellation-aware SDK adapter
    stop camera on dismiss/scene inactive
    return Scanned(code) to editor, not Save automatically

Save use case:
    validate draft
    transaction { insert form; insert outbox(operationID) }
    return SavedLocally after DB commit

Sync service:
    read durable outbox when OS permits
    retry SAME operationID
    update SyncStatus in database only after ACK
```

**Các lỗi cần phát hiện:** `Task` tạo không có owner, `try?` làm mất phân loại lỗi, quên cancellation và request generation, actor reentrancy chưa được guard, continuation không có completion gate, `Task.detached` bị hiểu sai là công việc bền vững, và UI nhận `Synced` khi chưa có backend acknowledgment.

**Kiểm thử gợi ý:** unit test `latestRequestID` thắng khi fake trả old sau new; test `Task.sleep` trả `CancellationError`; test actor state sau hai refresh; integration test local transaction rollback/commit và retry với ACK mất; device test SwiftUI đổi ID, UIKit pop, scanner dismiss, mất mạng, hai scene iPad và system kill. Không dùng những khoảng sleep tùy ý làm bằng chứng request đã tới server.

## 20. Checklist và kết luận

Trước khi đưa một flow bất đồng bộ lên production, hãy kiểm tra:

1. **Tác vụ có owner?** Biết ai bắt đầu, ai quan sát kết quả, ai được yêu cầu hủy?
2. **Chọn đúng cấu trúc?** `await` tuần tự, `async let`/group cho child tasks, hay `Task` có handle khi cần gọi từ sync handler?
3. **Có sự phân biệt cancel và lỗi?** UI không báo “mạng hỏng” khi người dùng chỉ chuyển màn.
4. **Có chặn stale result?** Kiểm tra cancellation và request identity/revision sau suspension point quan trọng.
5. **MainActor đúng chỗ?** Cập nhật UI được cô lập, I/O/CPU nặng không block main actor.
6. **Actor invariant còn đúng sau await?** Shared mutable state an toàn nhưng phải revalidate điều kiện.
7. **Sendable được kiểm soát?** Không tắt compiler warning bằng `@unchecked Sendable` thiếu bằng chứng.
8. **SDK adapter hoàn tất đúng?** Checked continuation được resume đúng một lần, cleanup khi cancel và callback đến muộn.
9. **Retry hữu hạn và có idempotency?** Không nhân bản phiếu khi server xử lý xong nhưng ACK bị mất.
10. **UI task khác durable work?** `.task`, `Task` và detached tasks không bảo đảm chạy sau khi tiến trình dừng.
11. **Dữ liệu được commit thật?** Local form + outbox ghi atomic trước `SavedLocally`, backend ACK mới thành `Synced`.
12. **Đã test thứ tự hiếm?** Old-after-new, cancellation trong await, concurrent refresh, modal dismiss, scene background, offline, process death.
13. **Ghi log an toàn?** Không để token, nội dung nhạy cảm, raw query hoặc dữ liệu người dùng trong error/debug telemetry.

**Điểm cần nhớ:** `async/await` giúp mô tả thao tác chờ không block theo cách đồng bộ; `Task` cung cấp đơn vị công việc, **structured concurrency** làm rõ phạm vi, **actors/MainActor** điều phối quyền truy cập state, còn **cancellation là yêu cầu hợp tác** chứ không phải lệnh cưỡng bức. Một ứng dụng iOS đúng không chỉ tránh data race mà còn tránh **kết quả đến muộn**, không làm mất dữ liệu đã lưu, và không nhầm task phục vụ màn hình với công việc đồng bộ bền vững.

