# Hủy tác vụ không còn cần thiết khi người dùng rời màn hình

Trong ứng dụng iOS, một màn hình có thể đang **tìm kiếm dữ liệu qua mạng, tải ảnh preview, theo dõi vị trí, chạy timer hoặc mở camera**. Người dùng nhấn Back, chuyển tab hay đóng màn hình; nếu công việc cũ vẫn chạy, nó có thể tiêu tốn pin và dữ liệu mạng, giữ đối tượng giao diện không được giải phóng, hoặc ghi kết quả **lên một màn hình không còn hiển thị**. Ngược lại, hủy nhầm một thao tác **lưu bản nháp đã được người dùng xác nhận** có thể làm mất dữ liệu, còn hủy upload đã được đưa vào hàng đợi ngoại tuyến có thể khiến nghiệp vụ không hoàn tất.

Vì vậy, thiết kế đúng không phải “gọi `cancel()` cho mọi thứ trong `onDisappear`”, mà là xác định **chủ sở hữu (owner), thời hạn sống và hậu quả khi hủy** cho từng công việc.

Bài thuộc chương **Vòng đời iOS**, trong phạm vi phát triển ứng dụng di động Android/iOS: sử dụng SDK gốc, quản lý vòng đời, quyền camera/vị trí, lưu ngoại tuyến và tác vụ nền. Nội dung tập trung vào **Swift concurrency**, **SwiftUI**, **UIKit**, **URLSession**, **Combine**, các observer và thiết bị, cùng chiến lược kiểm thử. Nguyên lý phân quyền sở hữu công việc cũng hữu ích khi viết native module cho Flutter, React Native hoặc Kotlin Multiplatform.

## 1. Mục tiêu học tập và quy tắc nền tảng

Sau bài này, người học có thể:

1. Phân biệt **rời màn hình**, **scene chuyển background**, **app bị suspend** và **process bị kết thúc**.
2. Nhận diện tác vụ **thuộc màn hình**, **thuộc phiên sử dụng**, **thuộc nghiệp vụ**, hoặc **thuộc cơ chế nền của iOS**.
3. Hiểu rằng `Task.cancel()` là **yêu cầu hủy có tính hợp tác**, không cưỡng bức đóng mọi I/O hay tự rollback giao dịch.
4. Dùng SwiftUI `.task`/`.task(id:)` và UIKit để khởi tạo, hủy, ngăn kết quả cũ ghi đè trạng thái mới.
5. Dừng đúng cách timer, subscription Combine, observer, camera/location session và tác vụ mạng.
6. Không làm mất nội dung ngoại tuyến hoặc hủy nhầm việc đồng bộ quan trọng chỉ vì người dùng chuyển màn hình.
7. Thiết kế test về cancellation, race condition, retain cycle và lifecycle thực tế trên iPhone/iPad.

**Quy tắc cốt lõi:** *Tác vụ chỉ còn giá trị khi màn hình tồn tại → hủy khi màn hình rời đi. Tác vụ thực hiện một cam kết nghiệp vụ đã lưu → chuyển ownership cho thành phần bền vững hoặc hoàn tất theo contract; không phụ thuộc vào View.*

## 2. Thế nào là “người dùng rời màn hình” trên iOS?

Các thay đổi dưới đây **không tương đương nhau**:

| Sự kiện | Ý nghĩa | Quyết định thường phù hợp |
| --- | --- | --- |
| **SwiftUI view bị loại khỏi hierarchy** | View không còn nằm trong cấu trúc được trình bày theo cách SwiftUI quản lý | Tác vụ gắn bằng `.task` thường được SwiftUI yêu cầu hủy; cleanup resource gắn view khi cần |
| **`onDisappear`** | SwiftUI thông báo view không còn xuất hiện theo lifecycle rendering/navigation của nó | Hủy tác vụ UI-only do chính view quản lý; không coi là app đã background |
| **UIKit `viewWillDisappear`/`viewDidDisappear`** | Controller sắp/đã rời trạng thái hiển thị; có thể do push, pop, modal, đổi tab | Dừng camera/sensor, tác vụ preview theo chính sách; phân biệt tạm che với đóng hẳn |
| **Scene chuyển `inactive`** | Scene không hoạt động nhận tương tác trong một giai đoạn | Tạm dừng tương tác nhạy cảm; sự kiện này có thể rất ngắn, không nhất thiết màn hình đã biến mất |
| **Scene chuyển `background`** | Scene đã chuyển nền | Giải phóng tài nguyên UI, ghi dữ liệu cần bền vững đã cam kết, tuân thủ chính sách chạy nền |
| **App bị suspend** | Hệ điều hành tạm ngừng thực thi thông thường của app | Không thể dựa vào task UI tiếp tục chạy; cần cơ chế OS dành cho background work |
| **Process bị kết thúc** | Object, Swift `Task` và callback trong process mất | Đọc lại dữ liệu bền vững, phục hồi session/công việc theo contract |
| **Người dùng force-quit** | Một cách kết thúc ứng dụng chủ động có hậu quả khác các trường hợp OS thu hồi | Không hứa sẽ tiếp tục job nền như khi app chỉ bị suspend |

Đặc biệt, iPad có thể có **nhiều scene/cửa sổ** cho cùng một ứng dụng. Một scene ở background trong khi scene khác active là trạng thái có thể xảy ra. **Không áp một cờ toàn cục `isScreenVisible` cho tất cả cửa sổ** nếu tác vụ thực chất thuộc một màn hình ở một scene cụ thể.

### 2.1. Các callback lifecycle có mục đích khác nhau

~~~mermaid
flowchart TD
    A["View xuất hiện trong scene"] --> B["Bắt đầu tác vụ UI-scoped"]
    B --> C{"Thay đổi gì?"}
    C -->|"Query hoặc ID thay đổi"| D["Hủy request cũ; bắt đầu request mới"]
    C -->|"Rời view/tab/navigation"| E["Hủy UI-only task; dọn resource"]
    C -->|"Scene background"| F["Tạm dừng công việc cần foreground; ghi dữ liệu đã cam kết"]
    C -->|"Người dùng xác nhận lưu/đồng bộ"| G["Bàn giao công việc nghiệp vụ cho repository hoặc background mechanism"]
    E --> H["Kết quả cũ không cập nhật UI"]
    G --> I["Persistence + trạng thái công việc"]
    I --> J["UI khác có thể quan sát kết quả"]
~~~

**Không đặt mọi cơ chế cleanup vào một callback duy nhất.** `onDisappear` có thể xảy ra khi thay đổi cấu trúc UI, `scenePhase` có thể đổi mà view vẫn trong navigation stack, còn khi process chết có thể **không có callback dọn dẹp cuối cùng**. Công việc phải có owner phù hợp ngay từ lúc tạo.

## 3. Phân loại tác vụ theo chủ sở hữu và mức độ cần hoàn tất

| Tác vụ | Owner phù hợp | Khi rời màn hình | Lý do |
| --- | --- | --- | --- |
| Gợi ý tìm kiếm khi nhập chữ | View hoặc screen ViewModel | **Hủy request cũ/mới nếu không còn cần** | Kết quả gắn với query đang hiển thị |
| Tải thumbnail chỉ để preview | View/image loader có chính sách cache | Hủy hoặc giảm ưu tiên theo nhu cầu và cache policy | Không cần tốn mạng cho hình không hiển thị |
| Timer cập nhật đồng hồ trong màn hình | View/controller | Dừng/invalidates | Tiết kiệm pin và tránh callback lạc owner |
| Camera preview, quét mã QR | Screen/session owner | Dừng capture khi không còn được hiển thị/cho phép | Quyền riêng tư, pin và camera resource |
| Theo dõi GPS cho một màn hình | Feature owner giới hạn visibility | `stopUpdatingLocation` khi không cần; không tự chạy nền | Pin, quyền vị trí và phạm vi người dùng đã chấp thuận |
| Combine publisher chỉ cập nhật màn hình | View/controller hoặc ViewModel theo scope | Hủy subscription khi owner kết thúc | Ngăn callback tới UI cũ |
| Ghi bản nháp sau khi người dùng bấm “Lưu” | Repository/use case với cam kết commit rõ | **Không tùy tiện hủy khi navigation pop** | Dữ liệu phải được ghi thật trước khi báo thành công |
| Upload ảnh đã đưa vào hàng đợi | Business queue + mechanism nền thích hợp | Để tiếp tục hoặc xử lý theo chính sách hủy rõ ràng | Kết quả nghiệp vụ không phụ thuộc screen |
| Task xác thực và refresh token dùng chung | Auth/session service | Hủy khi logout/thu hồi session, không vì rời một view | Nhiều màn hình có thể phụ thuộc cùng session |
| Tải dữ liệu dùng chung qua cache | Repository và request coalescer | Giảm số người quan tâm; chỉ hủy fetch khi không còn consumer và policy cho phép | Tránh một view đóng làm hỏng request của view khác |
| Tác vụ đáp ứng BGTaskScheduler | Handler do hệ thống kích hoạt | Không gắn với `onDisappear` | Ràng buộc theo OS background task và expiration |

**Tiêu chí thực tiễn:** hỏi “Nếu màn hình đóng nhưng operation kết thúc thành công vào một phút sau, kết quả còn có ý nghĩa/được cam kết với người dùng không?” Nếu **không**, hủy. Nếu **có**, giao cho owner bền vững hơn và quan sát state từ UI khi màn hình mở lại.

## 4. Swift concurrency: cancellation là yêu cầu hợp tác

Trong Swift concurrency, `Task.cancel()` **đánh dấu task là đã bị hủy**. Swift không tự dừng tất cả đoạn tính toán hoặc bảo đảm rollback tài nguyên. Tác vụ phải kiểm tra cancellation hoặc dùng API có phản hồi đúng với cancellation.

Các API cơ bản:

- `task.cancel()`: yêu cầu hủy một task cụ thể.
- `Task.isCancelled`: đọc cờ cancellation của task hiện tại.
- `try Task.checkCancellation()`: ném `CancellationError` khi task đã bị cancel.
- `try await Task.sleep(nanoseconds:)`: giấc ngủ có thể kết thúc bằng `CancellationError` khi task bị cancel.
- `withTaskCancellationHandler(operation:onCancel:)`: đăng ký callback khi cancellation được yêu cầu; cần xử lý thread safety nếu bridge sang API callback bên ngoài.

~~~swift
func preparePreview() async throws -> Data {
    try Task.checkCancellation()

    let data = try await loadPreviewData()

    // Một SDK tùy chỉnh có thể trả kết quả dù task đã bị cancel.
    // Kiểm tra lại trước khi dùng kết quả để cập nhật state UI.
    try Task.checkCancellation()

    return data
}
~~~

`loadPreviewData()` là hàm do ứng dụng triển khai. Đoạn này minh họa **hai điểm kiểm tra**: trước khi làm việc và trước khi áp kết quả. Nếu API đang gọi không hỗ trợ hủy, `cancel()` có thể chỉ ngăn phần xử lý tiếp theo sau khi API trả về, chứ không dừng ngay công việc ở bên ngoài.

### 4.1. Ví dụ Task.sleep và CancellationError

~~~swift
let task = Task {
    do {
        try await Task.sleep(nanoseconds: 2_000_000_000)
        try Task.checkCancellation()
        print("Đủ thời gian: tiếp tục việc còn cần thiết")
    } catch is CancellationError {
        // Kết thúc êm, không hiển thị thông báo lỗi như lỗi mạng.
    } catch {
        // Xử lý các lỗi khác theo contract của tác vụ.
    }
}

// Khi người dùng rời màn hình:
task.cancel()
~~~

Lệnh `cancel()` là tín hiệu, không có nghĩa closure đã hoàn tất ngay tại dòng gọi. Nếu cần biết lúc nào task kết thúc để giải phóng tài nguyên, phải thiết kế việc **await kết quả/hoàn tất** trong owner phù hợp hoặc dùng cơ chế đồng bộ có kiểm soát. Không chặn main thread chờ một task mạng dừng.

### 4.2. Cancellation khác lỗi nghiệp vụ

| Kết quả | Diễn giải | UI nên phản ứng |
| --- | --- | --- |
| `CancellationError` do rời màn hình/thay query | Operation không còn cần, không phải backend bị lỗi | Không hiện toast “Không có mạng”; có thể reset spinner |
| Lỗi mạng/timeout khi request vẫn còn cần | Operation mong muốn thất bại | Hiện trạng thái lỗi, hỗ trợ retry |
| HTTP 401/403 | Session/ủy quyền không hợp lệ | Auth flow hoặc từ chối phù hợp |
| Request bị cancel sau khi server đã nhận | Client dừng chờ, nhưng server có thể đã xử lý | Đối soát theo operation ID; không tự coi server rollback |
| Thao tác lưu local đã commit, nhưng UI bị hủy | Dữ liệu vẫn có hiệu lực | UI sau đó đọc state từ repository |

Một số thư viện dùng `URLError.cancelled`, lỗi riêng của SDK hoặc callback mã lỗi, không nhất thiết ném chính xác `CancellationError`. Thiết kế tầng network cần **chuẩn hóa lỗi cancellation** và không báo là sự cố đến người dùng khi họ chủ động chuyển màn hình.

## 5. Structured concurrency và tác vụ không có quan hệ cha–con như ta tưởng

Đây là phần dễ gây lỗi lifecycle nhất.

### 5.1. Structured concurrency

Khi dùng `async let` hoặc `withTaskGroup`/`withThrowingTaskGroup` trong hàm async, các child task thuộc phạm vi của parent. Khi parent bị cancel, tín hiệu cancellation được chuyển tới child theo cơ chế structured concurrency; hàm phải quản lý kết quả trước khi rời phạm vi.

~~~swift
struct DashboardData {
    let profile: Profile
    let recentDrafts: [Draft]
}

func loadDashboard(api: DashboardAPI) async throws -> DashboardData {
    async let profile = api.loadProfile()
    async let drafts = api.loadRecentDrafts()

    let result = try await DashboardData(
        profile: profile,
        recentDrafts: drafts
    )

    try Task.checkCancellation()
    return result
}
~~~

Các type `Profile`, `Draft` và `DashboardAPI` là contract minh họa. Khi parent của `loadDashboard` bị cancel, cả hai thao tác con được báo cancellation; nhưng underlying network client vẫn phải xử lý nó đúng cách. **Structured concurrency giúp quản lý vòng đời**, không tự tạo bảo đảm về trạng thái server.

### 5.2. Task { } không tự là child gắn với màn hình

~~~swift
func viewAppeared() {
    Task {
        await downloadSomething()
    }
}
~~~

`Task { }` tạo **unstructured task**. Nó có thể thừa hưởng actor context, priority và task-local values ở nơi tạo, nhưng không tự trở thành structured child có vòng đời ràng buộc hoàn toàn với `viewAppeared` hoặc màn hình. Nếu không giữ handle và hủy đúng lúc, tác vụ có thể tiếp tục sau khi người dùng rời màn hình.

**Hướng ưu tiên trong SwiftUI:** dùng `.task`/`.task(id:)` khi thao tác gắn với vòng đời view. **Khi cần khởi tạo imperative:** lưu handle `Task<Void, Never>?` ở owner đúng scope và có phương thức cancel.

### 5.3. Task.detached còn ít ràng buộc hơn

`Task.detached` không thừa hưởng actor context và task-local values như unstructured task thường, cũng không tự có quan hệ cancellation theo parent/màn hình. Nó hữu ích cho một số tình huống đặc biệt, nhưng **không nên dùng để “giải quyết” việc task bị SwiftUI hủy**.

Nếu công việc thật sự cần tiếp tục khi UI biến mất, việc tạo detached task **vẫn không làm nó sống qua process death hoặc chạy nền theo ý muốn**. Hãy chuyển ownership cho service nghiệp vụ, storage và cơ chế nền iOS phù hợp.

## 6. SwiftUI .task: công việc gắn với vòng đời view

SwiftUI cung cấp modifier `.task` cho asynchronous work phụ thuộc sự hiện diện của view. SwiftUI có thể tạo task khi view xuất hiện và **gửi cancellation** khi view biến mất. Task vẫn phải **cooperative**.

~~~swift
import SwiftUI

struct DraftListScreen: View {
    let repository: DraftRepository

    @State private var drafts: [Draft] = []
    @State private var errorMessage: String?

    var body: some View {
        List(drafts) { draft in
            Text(draft.title)
        }
        .overlay {
            if let errorMessage {
                Text(errorMessage)
            }
        }
        .task {
            do {
                let loaded = try await repository.loadRecentDrafts()
                try Task.checkCancellation()
                drafts = loaded
            } catch is CancellationError {
                // Màn hình biến mất: không phát báo lỗi.
            } catch {
                guard !Task.isCancelled else { return }
                errorMessage = "Không thể tải danh sách"
            }
        }
    }
}
~~~

Mẫu giả định các kiểu `Draft` (Identifiable) và `DraftRepository` đã được dự án định nghĩa, thư viện hỗ trợ Swift concurrency/SwiftUI. Khi phát triển với strict concurrency, đặt logic cập nhật UI trong ngữ cảnh `MainActor` theo cấu trúc của dự án; trong SwiftUI hiện đại, task modifier có actor context tương ứng với việc cập nhật state UI. Với SDK/toolchain khác, có thể dùng một phương thức `@MainActor` để áp kết quả.

**Điều quan trọng:** một lần rời màn hình có thể làm task bị cancel; nếu nguồn repository **bỏ qua cancellation và trả kết quả muộn**, `Task.checkCancellation()` trước khi gán state ngăn cập nhật không còn hợp lệ. Không dùng `try?` để nuốt `CancellationError` rồi mặc định áp dữ liệu rỗng và cho rằng đó là kết quả thành công.

### 6.1. .task không thay thế persistence

Nếu `repository.loadRecentDrafts()` chỉ tải UI preview, cancellation là hợp lý. Nếu action là **“Lưu phiếu”**, không nên đặt toàn bộ commit database ở một `.task` chỉ sống theo view rồi pop màn hình trước khi lưu xong. Hãy đợi commit xác nhận hoặc chuyển sang một owner/ngữ cảnh nghiệp vụ có thể tiếp tục đúng contract.

## 7. .task(id:): hủy kết quả cũ khi tham số thay đổi

Một trường hợp thực tế: người dùng nhập từ khóa tìm kiếm trên màn hình. Mỗi lần query đổi, kết quả của query cũ **không còn thích hợp**.

~~~swift
import SwiftUI

struct SearchItem: Decodable, Identifiable {
    let id: String
    let title: String
}

struct SearchService {
    func search(_ query: String) async throws -> [SearchItem] {
        var parts = URLComponents(
            string: "https://api.example.invalid/items"
        )!
        parts.queryItems = [
            URLQueryItem(name: "q", value: query)
        ]
        guard let url = parts.url else {
            throw URLError(.badURL)
        }

        let (data, response) = try await URLSession.shared.data(
            from: url
        )
        guard
            let http = response as? HTTPURLResponse,
            (200..<300).contains(http.statusCode)
        else {
            throw URLError(.badServerResponse)
        }

        try Task.checkCancellation()
        return try JSONDecoder().decode([SearchItem].self, from: data)
    }
}
~~~

Host `example.invalid` là placeholder minh họa, không phải server hoạt động thật. Tất cả request sản phẩm phải đi qua tầng API đã được xác thực đúng cách, dùng HTTPS và không đưa token/session vào query string.

SwiftUI dùng `.task(id:)` với ID là query hiện tại:

~~~swift
struct SearchScreen: View {
    @State private var query = ""
    @State private var matches: [SearchItem] = []
    @State private var isLoading = false
    @State private var errorMessage: String?

    private let service = SearchService()

    var body: some View {
        VStack {
            TextField("Tìm phiếu", text: $query)
            if isLoading {
                ProgressView()
            }
            if let errorMessage {
                Text(errorMessage)
            }
            List(matches) { item in
                Text(item.title)
            }
        }
        .task(id: query) {
            await performSearch(for: query)
        }
    }

    @MainActor
    private func performSearch(for term: String) async {
        let normalized = term.trimmingCharacters(
            in: .whitespacesAndNewlines
        )

        guard !normalized.isEmpty else {
            matches = []
            isLoading = false
            errorMessage = nil
            return
        }

        isLoading = true
        errorMessage = nil

        do {
            // Debounce đơn giản; cancel sẽ ngắt sleep.
            try await Task.sleep(nanoseconds: 350_000_000)
            let result = try await service.search(normalized)

            try Task.checkCancellation()
            matches = result
            isLoading = false
        } catch is CancellationError {
            // Task khác sẽ quản lý trạng thái query mới.
        } catch {
            guard !Task.isCancelled else { return }
            errorMessage = "Tìm kiếm thất bại"
            isLoading = false
        }
    }
}
~~~

**Cơ chế:** khi query đổi, SwiftUI yêu cầu hủy task gắn với ID cũ và tạo task mới. `Task.sleep` bị cancel thì nhánh cũ kết thúc. Nếu URLSession hoặc thư viện trả dữ liệu sau khi cancel, kiểm tra cancellation trước khi gán kết quả giúp ngăn dữ liệu cũ ghi đè.

Các điểm cần review:

- Nếu người dùng xóa hết query, ta chủ động xóa danh sách và spinner. Không để trạng thái “loading” của query cũ tồn tại mãi.
- Trong ví dụ, lỗi được hiển thị dưới dạng thông báo chung; sản phẩm thật nên tách offline, auth và server error.
- `.task(id:)` có thể chạy lại khi view được tạo lại hoặc ID đổi. API search là read-only nên lặp an toàn; **không dùng nó để tự động gửi giao dịch mỗi lần view render**.
- Nếu một SDK network **không hỗ trợ hủy**, ta vẫn phải kiểm tra `Task.isCancelled` sau await; có thể cần request generation ID nếu kết quả đến từ callback không có cancellation propagation.
- Kết quả đến theo thứ tự không bảo đảm khi nhiều request cùng chạy. Thiết kế phải ưu tiên **query hiện tại**.

### 7.1. Cancellation và stale-result guard bổ sung

Một cơ chế dự phòng là **request generation/UUID**:

~~~swift
@MainActor
final class SearchCoordinator {
    private(set) var items: [SearchItem] = []
    private var requestID: UUID?
    private var task: Task<Void, Never>?
    private let service = SearchService()

    func start(_ query: String) {
        task?.cancel()

        let id = UUID()
        requestID = id

        let service = self.service
        task = Task { [weak self] in
            do {
                let result = try await service.search(query)
                try Task.checkCancellation()

                guard self?.requestID == id else { return }
                self?.items = result
            } catch is CancellationError {
                // Kết quả cũ không áp vào UI.
            } catch {
                guard !Task.isCancelled else { return }
                guard self?.requestID == id else { return }
                // Chuyển lỗi thành state phù hợp nếu cần.
            }
        }
    }

    func cancelScreenWork() {
        requestID = nil
        task?.cancel()
        task = nil
    }
}
~~~

`SearchCoordinator` là sườn triển khai, không phải SwiftUI ViewModel đầy đủ với observation: để UI tự cập nhật cần gắn `ObservableObject`/`@Published` hoặc cơ chế observation phù hợp với minimum iOS. Cả **generation ID** và **cancellation** có vai trò khác nhau: cancellation tiết kiệm tài nguyên/cắt công việc, generation ID ngăn kết quả của yêu cầu cũ thay đổi state mới.

Chú ý closure capture `[weak self]` ở đây không giữ mạnh `self` trong suốt lời gọi `await service.search`, vì `self` chỉ được truy cập **sau await**. Tránh đặt `guard let self else { return }` ngay đầu closure rồi chờ network rất lâu nếu việc giữ ViewModel đến lúc network xong trái với chính sách ownership.

## 8. UIKit: giữ Task handle và dọn khi view rời đi

UIKit không tự hủy `Task { }` chỉ vì `UIViewController` không còn hiển thị. Controller nên sở hữu handle nếu request chỉ dùng cho chính màn hình.

~~~swift
import UIKit

@MainActor
final class DraftDetailViewController: UIViewController {
    private var previewTask: Task<Void, Never>?
    private let previewService: PreviewService

    init(previewService: PreviewService) {
        self.previewService = previewService
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Use init(previewService:)")
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        previewTask?.cancel()
        let service = previewService

        previewTask = Task { [weak self] in
            do {
                let preview = try await service.loadPreview()
                try Task.checkCancellation()
                self?.render(preview)
            } catch is CancellationError {
                // Chủ động hủy vì màn hình rời đi.
            } catch {
                guard !Task.isCancelled else { return }
                self?.showError()
            }
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        previewTask?.cancel()
        previewTask = nil
    }

    private func render(_ value: DraftPreview) {
        // Cập nhật UIKit trên MainActor.
    }

    private func showError() {
        // Cập nhật error state khi màn hình còn cần kết quả.
    }
}
~~~

`PreviewService` và `DraftPreview` là kiểu minh họa; thiết lập dependency, imports, navigation và UI thật thuộc dự án.

Lợi ích:

- Handle nằm ở đúng **screen owner**.
- Khi view không còn được trình bày, controller gửi cancellation.
- Closure không cần giữ mạnh controller trong suốt operation mạng.
- Kết quả chỉ được áp sau khi kiểm tra `Task.checkCancellation()`.
- Khi view xuất hiện trở lại, task có thể được tạo lại nếu dữ liệu vẫn cần.

**Cần cân nhắc `viewWillDisappear` có thể xảy ra vì một modal tạm thời.** Với camera preview, việc dừng ngay thường hợp lý. Với dữ liệu tải chậm dùng lại được, có thể chọn `viewDidDisappear`, cache hoặc một owner scope rộng hơn. Không áp một quy tắc giống nhau cho mọi view.

### 8.1. Khi nào cleanup trong deinit?

`deinit` hữu ích để phát hiện lifetime và dọn tài nguyên cuối khi object giải phóng. Nhưng:

- Một task closure capture mạnh `self` có thể khiến `deinit` **không chạy cho đến khi task hoàn tất**, tạo vòng giữ tham chiếu.
- `deinit` không thay thế `viewWillDisappear` khi tài nguyên cần dừng ngay nhưng controller vẫn nằm trong navigation stack.
- Khi process bị OS kết thúc, không hứa `deinit` hoặc callback cleanup cuối cùng sẽ chạy.
- Trong mã Swift Concurrency kiểm tra strict actor isolation, không tự ý truy cập state `@MainActor` từ destructor/callback nonisolated.

Dùng cleanup chủ động ở điểm kết thúc ownership; dùng `deinit` như lớp an toàn bổ sung, không làm điểm điều khiển duy nhất.

## 9. SwiftUI onDisappear, scenePhase và quản lý nhiều scene

### 9.1. onDisappear không phải sự kiện “app vào background”

Một SwiftUI view có thể biến mất do navigation, tab đổi, điều kiện `if` trong hierarchy hoặc parent thay đổi. `onDisappear` hữu ích để cleanup **resource gắn với view**, nhưng không nên là cơ chế duy nhất để lưu dữ liệu nghiệp vụ.

~~~swift
struct MapPreviewScreen: View {
    @StateObject private var model = MapPreviewModel()

    var body: some View {
        MapPreviewContent(model: model)
            .onAppear {
                model.startForegroundResources()
            }
            .onDisappear {
                model.stopForegroundResources()
            }
    }
}
~~~

`MapPreviewModel` và `MapPreviewContent` ở đây là placeholder kiến trúc. Controller/model tự quyết định hủy listener/location/camera; `onDisappear` có thể được gọi nhiều lần, nên `start` và `stop` cần **idempotent**.

Nếu chỉ chạy một async request, `.task` thường tốt hơn một `onAppear { Task { ... } }` không lưu handle. Sử dụng `onDisappear` trực tiếp cho những resource không do SwiftUI task modifier quản lý.

### 9.2. scenePhase phản ánh trạng thái scene

~~~swift
import SwiftUI

struct SensitiveScreen: View {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var controller = SensitiveController()

    var body: some View {
        SensitiveContent(controller: controller)
            .onChange(of: scenePhase) { phase in
                switch phase {
                case .active:
                    controller.resumeIfNeeded()
                case .inactive:
                    controller.pauseSensitiveInteraction()
                case .background:
                    controller.stopForegroundResources()
                @unknown default:
                    controller.stopForegroundResources()
                }
            }
    }
}
~~~

Đoạn ví dụ dùng dạng `onChange(of:perform:)` tương thích các bản iOS hỗ trợ SwiftUI trước iOS 17; trong SDK mới có overload `onChange` khác và có thể có cảnh báo deprecation, nên chọn phiên bản API theo deployment target. `SensitiveController`/`SensitiveContent` là contract ứng dụng phải tự triển khai.

**Lưu ý:** scene phase có tính chất scene và môi trường. Không suy từ `background` của một scene rằng toàn bộ app đã bị kill, và không suy từ `inactive` rằng tất cả tác vụ mạng phải hủy. Trạng thái có thể thay đổi ngắn khi notification, cuộc gọi hoặc chuyển quyền tương tác.

### 9.3. Khi nào dùng AppDelegate/SceneDelegate?

- `UIApplicationDelegate` xử lý các điểm vào/quản lý ở phạm vi ứng dụng khi app sử dụng architecture tương ứng.
- `UISceneDelegate` cho phép quản lý lifecycle của từng scene trong ứng dụng UIKit nhiều cửa sổ.
- `@Environment(\.scenePhase)` là cách SwiftUI quan sát pha của scene theo context phù hợp.

Nếu có một phiên upload nghiệp vụ được nhiều scene cùng sử dụng, **không** gắn hủy upload vào một view của scene A khi scene B vẫn cần. Dùng service actor/repository có reference/consumer policy hoặc business queue; scene chỉ đăng ký quan sát trạng thái.

## 10. URLSession: hủy request, nhưng không mặc định rollback phía server

Các API async của `URLSession` có thể tham gia cơ chế Swift task cancellation. Ví dụ request đọc-only dành cho màn hình:

~~~swift
struct PreviewAPI {
    func fetchPreview(id: String) async throws -> Data {
        guard let safeID = id.addingPercentEncoding(
            withAllowedCharacters: .urlPathAllowed
        ) else {
            throw URLError(.badURL)
        }

        let url = URL(
            string: "https://api.example.invalid/preview/" + safeID
        )!

        let (data, response) = try await URLSession.shared.data(
            from: url
        )
        try Task.checkCancellation()

        guard
            let http = response as? HTTPURLResponse,
            (200..<300).contains(http.statusCode)
        else {
            throw URLError(.badServerResponse)
        }
        return data
    }
}
~~~

Đây là đoạn mẫu học tập; với sản phẩm thật, nên xây URL bằng `URLComponents`/path component an toàn, validate ID theo domain contract và không đưa credential vào URL. Khi task UI bị hủy, URLSession async API thường phối hợp để cancel underlying URLSessionTask; nhưng **không hứa server chưa nhận request hoặc chưa xử lý**.

### 10.1. Cancel request có tác dụng gì và không có tác dụng gì?

| Trường hợp | Client khi cancel | Server |
| --- | --- | --- |
| GET search/preview | Có thể dừng nhận data và không cập nhật UI | Có thể vẫn xử lý request một thời gian |
| POST tạo bản ghi | Client ngừng chờ response | Bản ghi **có thể đã được tạo** |
| Upload multipart khi network gián đoạn | Phía client có thể ngắt phiên upload | Server có thể đã nhận một phần/toàn bộ |
| Background URLSession transfer | Có lifecycle ngoài view/process theo contract | Cần quản lý task ID, completion và cancellation riêng |
| Request tới service có cache/shared consumer | Hủy một view không nhất thiết hủy request chung | Ownership thuộc shared service; quyết định theo consumer policy |

Nếu một request **có side effect**, cần operation ID/idempotency key và trạng thái được lưu; nếu người dùng đóng màn hình giữa chừng, không thể suy ra “giao dịch chắc chắn chưa xảy ra” chỉ vì `cancel()` đã được gọi.

### 10.2. Khi dùng background URLSession?

Với một số upload/download cần hệ thống xử lý sau khi app rời foreground, `URLSessionConfiguration.background(withIdentifier:)` và delegate/cơ chế nhận hoàn tất là phương án phù hợp. Nó có **quy tắc riêng** so với `URLSession.shared` và không thay bằng `Task.detached`. Cần thiết kế:

- Background session identifier ổn định, delegate và cách nối lại với task khi app được hệ thống khởi chạy lại.
- Mapping task identifier tới dữ liệu nghiệp vụ trong persistent store.
- Tệp nguồn/destination và quyền truy cập phải còn.
- Xử lý hoàn tất, lỗi, retry và idempotency khi backend đã xử lý trước lúc mất kết nối.
- Các trường hợp người dùng force-quit, entitlement/network policy và giới hạn hệ thống theo tài liệu SDK.

**Đừng hủy background transfer vì `onDisappear` của màn hình chi tiết** nếu sản phẩm đã hứa upload tiếp sau khi người dùng chuyển tab. Người dùng cần một hành động “Hủy upload” riêng và trạng thái UI nói rõ tác động của lệnh hủy đó.

## 11. Combine: quản lý subscription và tránh retain cycle

Một subscription Combine có thể giữ callback sống lâu hơn màn hình nếu bị lưu trong owner sống lâu hoặc không hủy khi phạm vi kết thúc.

Ví dụ trong UIKit:

~~~swift
import UIKit
import Combine

final class StatusViewController: UIViewController {
    private var statusSubscription: AnyCancellable?
    var statusPublisher: AnyPublisher<String, Never>!

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        statusSubscription?.cancel()

        statusSubscription = statusPublisher
            .receive(on: DispatchQueue.main)
            .sink { [weak self] status in
                self?.render(status)
            }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        statusSubscription?.cancel()
        statusSubscription = nil
    }

    private func render(_ status: String) {
        // Hiển thị trạng thái khi view đang hoạt động.
    }
}
~~~

`statusPublisher` ở đây là dependency mẫu; production nên inject dependency qua initializer thay vì dùng implicit unwrapped optional nếu có thể. Phần lớn publisher Combine cancel khi `AnyCancellable` bị giải phóng, nhưng **điều đó không giúp** nếu subscription đã bị giữ ở singleton/service lâu hơn owner màn hình.

### 11.1. Vòng tham chiếu với closure

Một pattern cần tránh:

~~~swift
// Có nguy cơ nếu owner giữ cancellable còn sink giữ owner mạnh.
subscription = publisher.sink { value in
    self.updateUI(value)
}
~~~

Nếu `self` giữ `subscription` và closure `sink` giữ mạnh `self`, có thể hình thành vòng tham chiếu. Dùng `[weak self]` khi ngữ cảnh phù hợp và hủy subscription theo lifecycle. **Chỉ weak không thay thế hủy**: publisher có thể tiếp tục chạy, dùng mạng/timer hoặc ghi log dù màn hình đã đóng.

### 11.2. Subscription dùng chung không thuộc riêng view

Không hủy một subscription thuộc repository khi một view unmount, nếu các màn hình khác vẫn dùng nó. Repository nên công bố một publisher/async sequence state mà từng UI owner tự subscribe và hủy phần quan tâm của mình. Nếu repository bắt đầu công việc network dùng chung, cần chính sách reference count/cache/lifetime rõ ràng.

## 12. NotificationCenter, Timer và callback API cũ

Không phải tài nguyên nào cũng xuất hiện dưới dạng Swift `Task`. Closure callback/timer/observer có vòng đời riêng và cần cách cleanup đúng.

### 12.1. Block-based NotificationCenter observer

~~~swift
import UIKit

final class DraftStatusViewController: UIViewController {
    private var observerToken: NSObjectProtocol?

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        if let old = observerToken {
            NotificationCenter.default.removeObserver(old)
        }

        observerToken = NotificationCenter.default.addObserver(
            forName: UIApplication.didBecomeActiveNotification,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            self?.reloadVisibleState()
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)

        if let token = observerToken {
            NotificationCenter.default.removeObserver(token)
            observerToken = nil
        }
    }

    private func reloadVisibleState() {
        // Đọc lại trạng thái; không giả định callback duy trì mãi.
    }
}
~~~

Block-based observer trả về token phải được quản lý; không nên chỉ giữ token trong một biến toàn cục khi notification chỉ phục vụ UI đang hiển thị. Với app nhiều scene, notification ứng dụng active không luôn thay thế quan sát scene cụ thể.

### 12.2. Timer và CADisplayLink

~~~swift
final class CountdownController: UIViewController {
    private var timer: Timer?

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        timer?.invalidate()
        timer = Timer.scheduledTimer(
            withTimeInterval: 1,
            repeats: true
        ) { [weak self] _ in
            self?.updateCountdown()
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        timer?.invalidate()
        timer = nil
    }

    private func updateCountdown() {
        // Tính lại thời gian từ một mốc thời gian thực đã lưu,
        // không lấy số lần timer tick làm thời gian chính xác.
    }
}
~~~

Timer có thể không tick khi app bị suspend; **không dùng số tick để xác định thời gian nghiệp vụ đã trôi**. Hãy lưu `deadline` hoặc mốc thời gian và tính lại khi view xuất hiện. `CADisplayLink` cũng cần `invalidate()` khi không còn dùng, phù hợp với animation/rendering screen-scoped.

### 12.3. Bridge callback sang async cancellation

Một API callback cũ có thể cung cấp token:

~~~swift
protocol CancellableRequest {
    func cancel()
}

protocol LegacyImageClient {
    @discardableResult
    func fetchImage(
        id: String,
        completion: @escaping (Result<Data, Error>) -> Void
    ) -> CancellableRequest
}
~~~

Khi bọc nó bằng `withCheckedThrowingContinuation` và `withTaskCancellationHandler`, phải giải quyết **race cancellation**: có thể `cancel` xảy ra **trước khi** token request được tạo/lưu. Wrapper cần một state machine/lock/actor hoặc API tương đương để:

1. Đảm bảo continuation được resume **đúng một lần**.
2. Nếu task đã hủy trước khi request khởi động, không khởi động hoặc hủy ngay khi token được cấp.
3. Nếu cancellation xảy ra giữa callback và cập nhật UI, vẫn kiểm tra lại cờ/task generation.
4. Dọn token và callback khi kết thúc/hủy.

**Không viết callback `onCancel` tự ý thay đổi `@MainActor` state hoặc resume continuation không đồng bộ** nếu chưa quản lý synchronization. `onCancel` có thể chạy đồng thời với operation, không nhất thiết trong actor context của UI.

## 13. Camera, vị trí, cảm biến: “hủy” là dừng resource đúng API

Một camera session hoặc location manager **không tự dừng chỉ vì Swift Task hiển thị view bị cancel**. Nó là resource hệ thống có API dừng riêng.

### 13.1. Camera preview với AVFoundation

Khi camera chỉ dùng để quét mã trên một màn hình:

- Xin quyền camera phù hợp và khai báo `NSCameraUsageDescription` trong Info.plist.
- Tạo/configure `AVCaptureSession` theo ownership của camera feature.
- Bắt đầu khi view đã sẵn sàng; dừng khi không còn cần camera hoặc scene vào background theo policy.
- Không chạy `startRunning()`/`stopRunning()` đồng bộ trên main thread nếu có thể block UI; cấu hình/điều khiển session bằng serial queue/actor được thiết kế phù hợp.
- Không tự bật camera lại chỉ vì task khác kết thúc; kiểm tra scene visibility và permission trước.

Sườn UIKit:

~~~swift
import UIKit
import AVFoundation

final class QRScannerViewController: UIViewController {
    private let captureQueue = DispatchQueue(
        label: "com.example.fieldnotes.camera.session"
    )
    private let session = AVCaptureSession()

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        // Giả định permission đã cấp và session đã cấu hình an toàn.
        captureQueue.async { [weak self] in
            guard let self else { return }
            if !self.session.isRunning {
                self.session.startRunning()
            }
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)

        captureQueue.async { [weak self] in
            guard let self else { return }
            if self.session.isRunning {
                self.session.stopRunning()
            }
        }
    }
}
~~~

Đây là **sườn minh họa**, chưa có cấu hình input/output, preview layer và handling ứng dụng background/scene. Vì closure trên serial queue sử dụng `[weak self]` rồi giữ mạnh self trong thời gian start/stop, việc giữ tạm thời đó cần được chấp nhận theo lifecycle session; xây một session controller riêng nếu resource sống dài hơn view. Với strict Swift 6 concurrency, việc chuyển object AVFoundation và closure qua queue cần quản lý actor/Sendable phù hợp, không chỉ copy nguyên sườn này mà bỏ qua cảnh báo isolation.

### 13.2. CoreLocation

~~~swift
final class NearbyPlacesViewController: UIViewController {
    private let locationManager = CLLocationManager()

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)

        // Chỉ bắt đầu khi permission và feature policy cho phép.
        locationManager.startUpdatingLocation()
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        locationManager.stopUpdatingLocation()
    }
}
~~~

Sườn này giả định ứng dụng đã cấu hình delegate, authorization flow và usage description đúng. Nếu mục đích chỉ cần một lần lấy vị trí, xem API request location một lần và contract phù hợp thay vì bắt đầu cập nhật liên tục. Không mở background location chỉ để “tránh bị hủy” nếu sản phẩm không có use case, permission và entitlement hợp lệ.

**Quyền truy cập có thể thay đổi khi app ở nền.** Khi màn hình xuất hiện lại, kiểm tra trạng thái quyền thay vì tin boolean trong RAM, kể cả trên các bản iOS khác nhau.

### 13.3. Các resource khác

| Resource | Bắt đầu | Kết thúc khi màn hình rời đi |
| --- | --- | --- |
| `AVCaptureSession` | Start sau permission và cấu hình | `stopRunning()` theo session controller |
| `CLLocationManager` liên tục | `startUpdatingLocation()` | `stopUpdatingLocation()`, xử lý delegate |
| `CMMotionManager` | Bắt đầu sensor updates | Stop motion/device motion updates theo API đã dùng |
| Bluetooth scanning | Bắt đầu scan qua CoreBluetooth | Dừng scan khi không cần; cân nhắc state restoration nếu là use case nền hợp lệ |
| Audio playback/recording | Tạo session/engine/task | Stop/pause theo sản phẩm; không dừng audio chỉ vì UI che nếu playback nền được mong đợi |
| `CADisplayLink`/timer | Schedule/update | `invalidate()`/cancel theo owner |
| WebSocket/AsyncStream | Mở connection và consume | Gửi cancellation/close, tháo observer theo contract |
| File observation hoặc delegate | Đăng ký callback | Unregister, close descriptors và tránh retain cycle |

**Không phải resource nào cũng cần dừng khi chuyển tab**. Ví dụ âm nhạc được người dùng chủ động phát có thể thuộc application-level player. Hãy quyết định dựa vào chủ sở hữu và cam kết sản phẩm.

## 14. Race condition: task cũ thắng sau khi màn hình mới xuất hiện

Tình huống:

1. Người dùng mở phiếu **F-204**, app bắt đầu tải preview A.
2. Người dùng nhanh chóng mở phiếu **F-205**, app bắt đầu tải preview B.
3. Preview B trả về trước và hiển thị đúng.
4. Preview A trả về muộn, ghi đè UI hiện tại thành nội dung F-204.

Đây là **stale result race**. Ngoài việc cancel A, cần kiểm tra identity/ID của request trước khi áp state. `Task.checkCancellation()` giúp nếu API A tôn trọng cờ hủy; request generation ID ở mục 7.1 giúp bổ sung an toàn khi kết quả đi qua callback/caching không có cancellation propagation.

### 14.1. Bảo đảm dữ liệu không bị viết sai

- Dữ liệu màn hình cần gắn **draft ID** hoặc navigation route rõ ràng, không dùng một biến global “currentDraft” không có ownership.
- Repository không trả dữ liệu cho tài khoản khác chỉ vì ID cũ vẫn còn trong cache.
- Khi user logout, cancel công việc UI và ngắt subscription tương ứng; **không lộ state của tài khoản cũ** lên view sau đăng nhập mới.
- Khi request tạo side effect nghiệp vụ, dùng **idempotency key** và trạng thái persist để biết server đã xử lý tới đâu; cancellation phía client không phải biện pháp bảo vệ dữ liệu server.

### 14.2. Phân biệt ba điều kiện kết thúc

| Điều kiện | Cần thao tác gì? | Ví dụ |
| --- | --- | --- |
| **Task đã hủy** | Trả về, không cập nhật UI | Người dùng pop màn hình |
| **Task vẫn chạy nhưng route không còn khớp** | Không áp kết quả; cancel/đối soát theo owner | Người dùng mở phiếu khác |
| **Task đã hoàn tất nhưng business data đã có revision mới** | Chỉ ghi kết quả nếu version/revision phù hợp | Upload revision 4, người dùng sửa lên revision 5 |

Dùng riêng cancellation flag **không đủ** để xử lý mọi race. Có thể cần kiểm tra generation, account, revision và transaction trong storage.

## 15. Kết thúc một tác vụ đúng cách: thiết kế state machine

Đối với một thao tác tải dữ liệu gắn màn hình, trạng thái có thể là:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: start
    Loading --> Success: response hợp lệ và chưa hủy
    Loading --> Error: lỗi thực sự
    Loading --> Cancelled: view rời / ID đổi
    Cancelled --> Idle: cleanup
    Error --> Loading: retry
    Success --> Loading: refresh
~~~

Cần thống nhất:

- **Cancellation có hiển thị lỗi không?** Thường không, nếu do UI chuyển màn hình.
- **Có xóa spinner không?** Owner mới phải thiết lập loading phù hợp, hoặc view đã biến mất thì không cần cập nhật.
- **Có nên giữ cache?** Có thể, nếu dữ liệu public và policy cache cho phép, nhưng không được gắn nhầm với tài khoản/phiếu khác.
- **Tác vụ kết thúc có dọn timer/observer/network handle không?** Dọn theo contract của API.
- **Nếu request bị hủy trong lúc callback đang chờ?** Kiểm tra token/generation và completion once.
- **Nếu người dùng quay lại?** Recreate task UI và lấy dữ liệu từ repository/cache, không cố hồi sinh task cũ.

Với thao tác nghiệp vụ như gửi phiếu hoặc đồng bộ offline, state machine thường khác: `PENDING → RUNNING → CONFIRMED/RETRY/WAITING_FOR_AUTH/CANCELLED_BY_USER`. Những trạng thái này cần lưu bền vững và được quản lý ngoài view.

## 16. Không hủy nhầm thao tác lưu offline và đồng bộ nền

Đây là điểm quyết định chất lượng ứng dụng mobile thực tế.

Giả sử người dùng đang ở màn hình phiếu khảo sát **F-204**, nhập ghi chú và nhấn **Lưu ngoại tuyến**, rồi chuyển ngay sang màn hình khác.

**Thiết kế nguy hiểm:**

~~~swift
// Minh họa thiết kế SAI:
// Một Task gắn view vừa bắt đầu ghi dữ liệu, nhưng view đóng ngay sau đó.
Button("Lưu") {
    Task {
        try? await repository.saveDraft(draft)
    }
    dismiss()
}
~~~

Rủi ro: task không có ownership rõ và thao tác chưa được xác nhận; người dùng đã nhận tín hiệu rời màn hình nhưng không biết commit thành công hay thất bại. `Task { }` không nhất thiết tự bị cancel bởi view và cũng không bảo đảm hoàn tất sau process death.

### 16.1. Chỉ rời màn hình khi đã xác nhận commit

Một hướng đơn giản cho thao tác lưu ngắn:

~~~swift
struct DraftEditor: View {
    let repository: DraftRepository
    let draft: DraftInput

    @Environment(\.dismiss) private var dismiss
    @State private var isSaving = false
    @State private var saveError: String?

    var body: some View {
        VStack {
            if let saveError {
                Text(saveError)
            }
            Button("Lưu ngoại tuyến") {
                guard !isSaving else { return }
                isSaving = true

                Task {
                    do {
                        try await repository.saveDraft(draft)
                        // Chỉ báo thành công và điều hướng sau commit.
                        await MainActor.run {
                            isSaving = false
                            dismiss()
                        }
                    } catch {
                        await MainActor.run {
                            isSaving = false
                            saveError = "Lưu thất bại, hãy thử lại"
                        }
                    }
                }
            }
            .disabled(isSaving)
        }
    }
}
~~~

`DraftRepository`/`DraftInput` là contract minh họa; trong dự án thực nên đưa save operation vào **screen ViewModel/use case có ownership rõ** và đảm bảo cập nhật `@State` ở MainActor theo toolchain/concurrency checks. Ví dụ trên chủ ý **không** gắn commit vào `.task(id:)` hay `onDisappear`. Cần thêm handling khi người dùng có thể rời view bằng Back/gesture hoặc app bị OS kết thúc **trước commit**: UI phải báo trung thực phần nào đã lưu; nếu sản phẩm cần lưu trong lúc thoát, đưa dữ liệu vào persistent draft/outbox trước khi chấp nhận navigation.

### 16.2. Đồng bộ khi có mạng là việc của business owner

~~~mermaid
flowchart TD
    UI["Màn hình soạn phiếu F-204"] --> SAVE["Lưu Room/Core Data/SQLite/file bền vững"]
    SAVE --> OUTBOX["Ghi trạng thái PENDING + revision"]
    OUTBOX --> SCHED["Background work request phù hợp iOS"]
    UI -->|"Rời màn hình"| CANCEL["Hủy tìm kiếm/preview/camera UI-only"]
    OUTBOX --> JOB["Service đồng bộ đọc bản ghi PENDING"]
    JOB --> API["HTTPS + authentication + idempotency"]
    API --> RESULT["Lưu kết quả đồng bộ và revision"]
    RESULT --> OTHER["Màn hình mới đọc lại trạng thái"]
~~~

Đường `CANCEL` **không** trỏ tới công việc upload đã được cam kết ở `OUTBOX`. Với iOS, lựa chọn background mechanism (ví dụ background URLSession cho truyền tệp phù hợp, BGTaskScheduler cho công việc có thể hoãn) phải dựa trên API và các giới hạn của hệ thống; không có cơ chế nào bảo đảm chạy đúng giây hoặc bất chấp force-quit.

Nếu người dùng có nút “Hủy đồng bộ”, đó là **một hành động nghiệp vụ riêng**: cập nhật trạng thái yêu cầu, hủy request/token nếu được hỗ trợ, đối soát với server và giải thích rằng request đã xử lý có thể không đảo ngược được.

### 16.3. Scene disappear không phải process death

`onDisappear` có thể xảy ra trong lúc process vẫn sống và tác vụ nền khác tiếp tục. Khi process bị hệ thống kết thúc, object trong RAM mất và **không được bảo đảm có `onDisappear`/`deinit` để commit phần chưa lưu**. Tương tự, gọi `Task.detached` không làm request sống sau process death. Dữ liệu nghiệp vụ cần được lưu trước vào storage, và công việc nền phải dùng lifecycle được OS hỗ trợ.

## 17. SwiftUI, Observation và ViewModel ownership

### 17.1. @StateObject, @ObservedObject và scope

Ở ứng dụng SwiftUI dùng `ObservableObject`:

- `@StateObject` phù hợp cho view **tạo/sở hữu** object trong phạm vi identity của view.
- `@ObservedObject` phù hợp khi view **nhận object đã có owner khác** và quan sát nó.
- `@EnvironmentObject` có phạm vi được inject từ phía trên; đừng vô tình gắn một operation thuộc màn hình vào application-wide singleton.
- Với `Observation` mới, vẫn phải xác định owner/lifetime của model; việc dùng macro mới không tự hủy mọi `Task`.

Nếu một ViewModel được giữ bởi coordinator/tab/root view lâu hơn màn hình con, `deinit` của ViewModel **không** xảy ra khi người dùng rời màn hình con. Vì vậy tác vụ chỉ thuộc màn hình cần có `cancelScreenWork()` hoặc được tạo qua `.task` đúng scope.

### 17.2. Retain cycle và async task

Trong Swift, một unstructured task có thể giữ tham chiếu mạnh tới các object captured cho tới khi task kết thúc. Mẫu:

~~~swift
final class PreviewModel {
    private var task: Task<Void, Never>?

    func start() {
        task = Task {
            await self.longRunningOperation()
        }
    }

    func longRunningOperation() async {
        // Có thể chờ mạng/stream rất lâu.
    }
}
~~~

Nếu task giữ mạnh `self` và `self` giữ handle task, object có thể bị giữ sống lâu hơn dự kiến. Thay vì chỉ thêm `weak self` một cách máy móc:

1. Xác định owner đúng và lúc nào cần cancel.
2. Dùng SwiftUI `.task` khi có thể.
3. Với imperative task, lưu handle trong screen owner và cancel khi rời.
4. Chỉ giữ mạnh `self` tại đoạn ngắn cần cập nhật UI, không giữ xuyên toàn bộ operation dài nếu không cần.
5. Kiểm tra retain path trong **Xcode Debug Memory Graph/Instruments** sau khi mở/đóng view nhiều lần.

**Không dựa vào `deinit` để tự phá một vòng giữ tham chiếu khiến `deinit` không bao giờ được gọi.**

## 18. Kiểm thử cancellation: không chỉ nhìn spinner biến mất

Một test tốt phải quan sát **operation và side effect**, không chỉ quan sát UI.

### 18.1. Test tối thiểu cho cancellation của Task

~~~swift
import XCTest

final class CancellationTests: XCTestCase {
    func testCancelInterruptsSleep() async {
        let task = Task {
            try await Task.sleep(nanoseconds: 2_000_000_000)
            try Task.checkCancellation()
            return "done"
        }

        task.cancel()

        do {
            _ = try await task.value
            XCTFail("Task phải kết thúc do cancellation")
        } catch is CancellationError {
            // PASS: đây là kết quả mong đợi.
        } catch {
            XCTFail("Lỗi khác CancellationError: \(error)")
        }
    }
}
~~~

Đây là unit test cho **cơ chế cancellation**; nó chưa chứng minh một màn hình thực sự hủy request đúng lifecycle. Test UI/integration cần tạo đúng view, rời màn hình, xác nhận request hủy và không ghi state cũ.

### 18.2. Fake service không phụ thuộc thời gian ngủ tùy tiện

Khi test “request A trả về sau request B”, không nên dựa vào `Task.sleep` rất ngắn rồi hy vọng thứ tự scheduler giống nhau ở mọi CI. Dùng fake service có **cổng điều khiển hoàn tất** bằng continuation/expectation, hoặc một mock URLProtocol phù hợp:

1. Start search A, fake ghi nhận request A.
2. Đổi query sang B, xác nhận A nhận cancellation hoặc request generation hết hiệu lực.
3. Cho B hoàn tất trước, xác nhận UI hiển thị B.
4. Cho A hoàn tất muộn (giả lập client không hỗ trợ cancellation).
5. Xác nhận UI vẫn hiển thị B, không còn spinner/lỗi sai.
6. Rời màn hình, hoàn tất thêm một callback muộn, xác nhận không cập nhật UI và không giữ owner ngoài ý muốn.

Nếu wrapper callback dùng continuation, fake cũng phải đảm bảo **resume đúng một lần** để tránh test treo/lỗi logic.

### 18.3. Ma trận tình huống cần kiểm tra

| Tình huống | Bằng chứng cần thấy |
| --- | --- |
| Pop khỏi màn hình tìm kiếm | Request bị yêu cầu cancel; không áp result muộn |
| Đổi query liên tục | Kết quả cuối chỉ thuộc query hiện tại; không tăng request vô hạn |
| Đổi tab rồi quay lại | Task UI được tạo lại nếu cần; không xuất hiện nhiều timer/observer chồng nhau |
| Mở modal che camera | Capture session được dừng/tạm theo policy; không chạy camera vô ý |
| App scene chuyển `inactive` rồi active rất nhanh | Không hủy business work sai hoặc lỗi khởi động resource liên tục |
| App vào background | Resource cần foreground dừng; dữ liệu người dùng đã cam kết vẫn còn |
| Cancel request POST có side effect | Không coi server đã rollback; đối soát bằng operation ID |
| Dismiss sau khi nhấn Lưu | Dữ liệu được commit hoặc UI có trạng thái lỗi rõ, không nói “đã lưu” sai |
| Logout khi tác vụ đang chạy | Không áp kết quả của tài khoản cũ vào tài khoản mới |
| Process bị OS thu hồi | Task RAM không được giả định sống; state nghiệp vụ khôi phục từ storage |
| App nhiều scene trên iPad | Hủy consumer của scene A không làm gián đoạn nghiệp vụ scene B |
| Repeated open/close 20 lần | Không nhân đôi observers/timers; số object và memory footprint ổn định theo kỳ vọng |

### 18.4. Công cụ Xcode

- **Debug Navigator:** quan sát CPU/memory khi mở/đóng màn hình nhiều lần.
- **Memory Graph Debugger:** tìm ViewController/ViewModel, `AnyCancellable`, observer, closure hoặc Task vẫn bị giữ mạnh.
- **Instruments – Time Profiler:** tìm việc tiếp tục tiêu tốn CPU dù màn hình đã biến mất.
- **Instruments – Allocations/Leaks:** quan sát chuỗi tăng object/resource; lưu ý chưa GC/ARC giải phóng ngay không tự là leak.
- **Xcode Console/OSLog:** log event `task_started`, `task_cancel_requested`, `task_cancel_observed`, `result_applied` có trace ID không chứa PII.
- **Network debugging:** xem request có bị ngắt hay vẫn chạy; lưu ý cancel client không đồng nghĩa server chưa xử lý.

Cần thử trên **thiết bị thật** cho camera, GPS, pin, background scheduling và memory pressure; simulator tiện cho UI nhưng không thay thế hành vi phần cứng.

## 19. Tình huống tổng hợp: phiếu F-204 và màn hình ảnh

Giả sử `FieldNotes` là app khảo sát hiện trường. Nhân viên mở phiếu **F-204** (dữ liệu giả), xem preview ảnh và bật máy quét QR. Sau đó họ nhấn **Lưu ngoại tuyến** rồi rời màn hình; thiết bị đang offline và công việc đồng bộ được đặt vào hàng chờ.

### 19.1. Phân loại tác vụ

| Tác vụ tại thời điểm rời màn hình | Hủy hay giữ? | Điều kiện |
| --- | --- | --- |
| Tìm ảnh gợi ý theo từ khóa | **Hủy** | Không còn màn hình tiêu thụ kết quả |
| Tải preview của ảnh chưa chọn | **Hủy hoặc giảm ưu tiên** | Cache policy có thể cho phép hoàn tất nếu dùng chung |
| QR camera session | **Dừng** | Quyền riêng tư, pin, tránh giữ camera |
| Timer hiển thị thời gian đã nhập | **Invalidate** | Khi quay lại tính từ mốc thời gian thật |
| Observer chỉ cập nhật label trên view | **Hủy subscription** | Không giữ view và callback |
| Ghi F-204 đã được người dùng xác nhận | **Phải commit rõ** | Chỉ báo “Đã lưu” sau storage xác nhận |
| Trạng thái sync PENDING của F-204 | **Giữ trong persistent store** | Có cơ chế đối soát khi app chạy lại |
| Background upload đã được lên lịch | **Giữ theo chính sách nghiệp vụ** | UI disappear không mặc nhiên là yêu cầu hủy upload |
| Session/credential | **Thuộc account owner** | Chỉ đổi/hủy theo logout/expiry/revocation |

### 19.2. Kịch bản lỗi: ảnh preview cũ ghi đè màn hình mới

- Màn hình F-204 bắt đầu load ảnh `preview-204`.
- Người dùng mở F-205 trước khi `preview-204` trả về.
- Callback của F-204 về muộn và ghi state `currentPreview` vào singleton dùng chung.
- Màn hình F-205 hiển thị ảnh F-204, có thể tạo rủi ro lộ thông tin giữa phiếu.

**Sửa:** request được gắn với screen owner, cancel khi ID đổi; repository/cache phân vùng theo draft ID/account; kiểm tra generation/ID trước khi áp kết quả. Test fake service trả A sau B.

### 19.3. Kịch bản lỗi: người dùng nhấn Lưu rồi pop quá nhanh

- App tạo `Task { saveDraft() }` mà không đợi commit và không lưu operation ID.
- View pop; developer nghĩ `onDisappear` phải cancel mọi task nên gọi cancel.
- Phiếu chưa được lưu đầy đủ và UI trước đó đã hiện “Đã lưu”.

**Sửa:** repository persist theo transaction, UI chờ commit hoặc dùng một outbox bền vững; không báo thành công sớm. Hành động “Hủy” của người dùng nếu có phải tách khỏi điều hướng và có quy tắc rõ.

### 19.4. Kịch bản lỗi: location/camera vẫn chạy khi chuyển tab

- Một ViewModel nằm ở root giữ `CLLocationManager` hoặc `AVCaptureSession`.
- User chuyển tab, view con disappear nhưng ViewModel root không deinit.
- Session tiếp tục dùng camera/GPS.

**Sửa:** root owner có method `stopScreenResources()` được gọi khi view không còn cần tài nguyên; camera/location API được dừng trực tiếp, không chỉ cancel một Swift Task không sở hữu chúng. Kiểm thử App Privacy indicator, pin và callbacks khi đổi tab/scene.

### 19.5. Acceptance criteria

1. Khi rời màn hình, chỉ UI-scoped work bị dừng; không còn cập nhật state bằng kết quả cũ.
2. Không có observer/timer/camera session thừa sau khi rời màn hình.
3. Dữ liệu phiếu F-204 được báo lưu chỉ khi đã commit; mở lại vẫn đọc được.
4. Trạng thái PENDING không mất sau process death; có chiến lược xử lý background theo contract iOS.
5. Logout/chuyển account không hiển thị hoặc gửi dữ liệu của tài khoản trước.
6. Request lặp và cancellation không gây trùng giao dịch server.
7. Xcode Memory Graph và fake service test không chỉ ra vòng giữ tham chiếu hoặc stale update ở flow đã kiểm tra.

## 20. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi `Task { }` trong `onAppear` nhưng không giữ handle | Task tiếp tục sau khi view rời đi | Dùng `.task` hoặc lưu Task handle và cancel |
| Tin `cancel()` sẽ cưỡng bức dừng mọi API | Callback/result vẫn đến, resource vẫn hoạt động | Cooperative check, API-specific cancel/stop |
| Dùng `Task.detached` để tránh bị hủy khi view mất | Task không gắn lifecycle, không sống qua process death | Đặt owner nghiệp vụ và background mechanism phù hợp |
| Hủy tất cả task ở `onDisappear` | Lưu bản nháp/đồng bộ nghiệp vụ có thể bị gián đoạn | Phân loại UI-only và committed business work |
| Trả cancellation như lỗi server | Hiển thị toast lỗi khi user chủ động rời màn hình | Bắt `CancellationError`, không báo lỗi không cần thiết |
| Không kiểm tra sau `await` | Result muộn ghi đè query/phiếu mới | `Task.checkCancellation()` + request generation |
| Gọi `guard let self` ngay trước network await dài trong task giữ bởi self | Giữ model/controller lâu hơn nhu cầu | Weak capture và chỉ dùng self sau await; cancel theo owner |
| Chỉ dùng `[weak self]` mà không hủy publisher | Observer/network/timer vẫn tiêu thụ tài nguyên | Cancel subscription/stop resource khi không cần |
| Đợi `deinit` dừng camera | Controller có thể còn trong navigation stack hoặc bị retain | Stop khi view rời và scene background theo policy |
| Dùng timer tick để đo thời gian nghiệp vụ | App suspend → timer không tick đúng | Lưu deadline/timestamp và tính lại |
| Đóng view A làm hủy request dùng chung cho view B | Phá trải nghiệm nhiều consumer/scene | Tách request shared ownership và consumer lifecycle |
| Hủy POST là chắc chắn rollback ở backend | Có thể tạo trùng khi retry | Idempotency key và reconciliation |
| Không kiểm tra permission khi trở lại màn hình | Camera/location bị thu hồi vẫn được gọi sai | Kiểm tra quyền hiện tại và xử lý denied/restricted |
| Dùng onDisappear như callback trước process death | OS có thể kill không gọi callback | Persistence và background contract độc lập |
| Dùng `Task.sleep` cực ngắn để test race | Test chập chờn trên CI | Fake scheduler/continuation kiểm soát thứ tự hoàn tất |

## 21. Bài tập và tự đối chiếu

### Bài A — Phân loại owner

Một màn hình hồ sơ có (1) ảnh avatar preview, (2) ô tìm kiếm địa chỉ, (3) timer đếm ngược mã OTP, (4) request lưu thay đổi thông tin vừa được người dùng nhấn xác nhận, (5) hàng đợi upload ảnh ngoại tuyến, (6) token đăng nhập. Hãy xác định owner và hành vi khi người dùng nhấn Back.

### Bài B — Task cancellation là gì?

Phân tích:

~~~swift
let task = Task {
    let value = await legacyService.fetchSlowly()
    label.text = value
}
task.cancel()
~~~

Nếu `legacyService.fetchSlowly()` không hỗ trợ cancellation, lệnh trên có chắc ngăn `label.text` bị sửa sau khi user rời màn hình không? Đề xuất sửa bằng kiểm tra `Task.isCancelled`/`Task.checkCancellation()`, owner và actor context.

### Bài C — .task(id:) chống ghi đè kết quả

Người dùng gõ “ca”, rồi “cam”; request “cam” hoàn tất trước “ca”. Thiết kế view SwiftUI với `.task(id: query)`, debounce, cancellation check và request generation nếu client có callback không hủy được.

### Bài D — Combine và retain cycle

Controller giữ `AnyCancellable`; `sink` capture mạnh controller; publisher chưa kết thúc. Sau 10 lần push/pop, memory graph cho thấy 10 controller còn sống. Vẽ đường tham chiếu và giải thích tại sao chỉ thêm `weak self` vẫn cần xem lại subscription ownership.

### Bài E — Camera và scenePhase

QR scanner đang mở thì người dùng chuyển tab, sau đó app đi background. Chỉ hủy Swift Task đọc QR có đủ chưa? Hãy liệt kê API/resource cần dừng, sự kiện lifecycle cần nghe và test quyền camera.

### Bài F — Save vs UI cancellation

Người dùng nhấn “Lưu offline” và ngay lập tức đóng màn hình. App cancel mọi Task trong `onDisappear`. Dữ liệu có nguy cơ mất ở bước nào? Đề xuất giao ước trạng thái UI và giải pháp lưu bền vững.

### Bài G — Test race có kiểm soát

Viết kịch bản test sử dụng fake service cho phép trả kết quả A sau B: bắt đầu A, bắt đầu B, cho B hoàn tất, rồi cho A hoàn tất. Những assertion nào chứng minh việc cancellation/stale result handling đúng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** (1) và (2) screen owner, có thể cancel; (3) UI timer dừng, nhưng deadline/OTP validity phải do nguồn thời gian/server phù hợp quản lý; (4) lưu nghiệp vụ cần hoàn tất/được xác nhận hoặc chuyển owner đúng; (5) queue bền vững không bị cancel vì Back; (6) thuộc auth session, đổi theo logout/expiry.
- **B:** Không chắc; cancellation chỉ là tín hiệu. Đặt Task handle ở controller/view, kiểm tra `Task.isCancelled` sau await, cập nhật label trên MainActor, không để task cũ ghi khi ID/route đã đổi.
- **C:** `.task(id: query)` cho SwiftUI cancel task cũ khi query đổi, debounce bằng `Task.sleep` có thể hủy, check trước gán, thêm request ID nếu thư viện không phản hồi cancellation.
- **D:** Controller → cancellable → sink closure → controller, có thể hình thành vòng tham chiếu; weak self phá đường giữ mạnh nhưng publisher vẫn có thể hoạt động, nên cancel theo scope.
- **E:** Không đủ. Dừng `AVCaptureSession`/delegate/timer/sensor trên queue phù hợp, quan sát view visibility và scenePhase theo policy, kiểm tra camera permission khi resume và đo tài nguyên.
- **F:** Lệnh save có thể chưa commit hoặc bị dừng giữa chừng; cần xác nhận lưu trước khi báo thành công hoặc persistent outbox và owner nghiệp vụ. Không gắn commit vào cancellation của view.
- **G:** B vẫn là kết quả hiển thị; A không ghi đè, không còn spinner và không xuất hiện lỗi giả do cancellation; sau dismiss callback muộn không update; test không phụ thuộc scheduler ngủ ngẫu nhiên.

</details>

## 22. Checklist triển khai thực tế

**Owner và cancellation**

- [ ] Mỗi async operation xác định owner: view, scene, session, repository hay background handler.
- [ ] `Task { }` imperative có handle/đường hủy rõ; ưu tiên `.task`/`.task(id:)` cho async UI-work trong SwiftUI.
- [ ] Có điểm kiểm tra cancellation trước và sau các `await` quan trọng.
- [ ] Result cũ không thể ghi đè query, route, account hoặc revision mới.
- [ ] Cancellation không được hiển thị như một lỗi mạng/authorization nếu nguyên nhân là rời màn hình.
- [ ] `onDisappear`/`viewWillDisappear`/`scenePhase` được dùng đúng phạm vi, không đánh đồng với process termination.

**Tài nguyên SDK và bộ nhớ**

- [ ] Combine subscription/NotificationCenter observer được hủy đúng owner.
- [ ] Timer/CADisplayLink được invalidate; thời gian nghiệp vụ tính từ deadline thật.
- [ ] Camera/location/other sensors có stop API cụ thể, không trông cậy Task.cancel duy nhất.
- [ ] Xcode Memory Graph không cho thấy controller/view model bị giữ bởi closure/publisher không mong muốn.
- [ ] Không dùng `Task.detached` để vượt giới hạn chạy nền iOS.

**Dữ liệu nghiệp vụ và quyền**

- [ ] Ghi bản nháp/phiếu được xác nhận commit trước khi UI báo “Đã lưu”.
- [ ] Upload/đồng bộ có trạng thái persisted, idempotency và owner tách khỏi view khi sản phẩm yêu cầu.
- [ ] Canceled HTTP POST không được hiểu là server đã rollback.
- [ ] Quyền camera/vị trí và session auth được kiểm tra lại khi tiếp tục sử dụng.
- [ ] Không có PII/token/ảnh riêng tư trong log hoặc request URL.
- [ ] Logout/đổi tài khoản ngăn task cũ ghi state hoặc gửi dữ liệu sai scope.

**Kiểm thử**

- [ ] Test query A/B trả kết quả đảo thứ tự và cancellation khi rời màn hình.
- [ ] Test chuyển tab, pop, modal, scene inactive/background và multiwindow iPad khi hỗ trợ.
- [ ] Test resource cleanup trên thiết bị thật; không nhân đôi timer/observer sau các lần mở/đóng.
- [ ] Test save offline rồi pop ngay, process death, retry/background transfer theo contract OS.
- [ ] Unit test fake service điều khiển completion, không dựa vào ngủ ngẫu nhiên.
- [ ] Release build được kiểm tra; debugger attach không bị coi là mô phỏng chính xác tác vụ nền.

## 23. Kết luận

- **Hủy đúng** là một quyết định về **chủ sở hữu công việc**, không phải thêm `cancel()` ở mọi callback lifecycle.
- Trong SwiftUI, `.task` và `.task(id:)` phù hợp cho công việc gắn với view; trong UIKit, cần quản lý Task handle và cleanup theo controller.
- `Task.cancel()` chỉ yêu cầu hủy. Công việc phải kiểm tra cancellation, xử lý lỗi hủy riêng và bảo vệ khỏi stale-result race.
- Timer, Combine, NotificationCenter, camera và location cần **API dừng/huỷ cụ thể**, ngoài Swift task cancellation.
- Một **nghiệp vụ đã được cam kết** như lưu ngoại tuyến hoặc đồng bộ nền không nên mất chỉ vì màn hình biến mất. Hãy lưu trạng thái bền vững, giao cho owner phù hợp và tuân theo giới hạn background execution của iOS.
- Kiểm thử phải bao gồm đổi query, rời màn hình, multi-scene, background, process death và race muộn, đồng thời quan sát cả memory lẫn side effects.

**Một ứng dụng iOS có vòng đời lành mạnh** biết dừng những việc không còn giá trị với người dùng, không tiêu tốn tài nguyên sau khi màn hình rời đi, nhưng vẫn giữ lời hứa với những dữ liệu và thao tác đã được người dùng xác nhận.

## Tài liệu tham khảo chính thức

- Apple Developer — [Task](https://developer.apple.com/documentation/swift/task).
- Apple Developer — [Task cancellation](https://developer.apple.com/documentation/swift/task/cancel()).
- Apple Developer — [Task cancellation handler](https://developer.apple.com/documentation/swift/withtaskcancellationhandler(operation:oncancel:isolation:)).
- The Swift Programming Language — [Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).
- Apple Developer — [View.task(priority:_:)](https://developer.apple.com/documentation/swiftui/view/task(priority:_:)).
- Apple Developer — [View.task(id:priority:_:)](https://developer.apple.com/documentation/swiftui/view/task(id:priority:_:)).
- Apple Developer — [ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase).
- Apple Developer — [onDisappear(perform:)](https://developer.apple.com/documentation/swiftui/view/ondisappear(perform:)).
- Apple Developer — [UIViewController lifecycle](https://developer.apple.com/documentation/uikit/uiviewcontroller).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [AnyCancellable](https://developer.apple.com/documentation/combine/anycancellable).
- Apple Developer — [NotificationCenter](https://developer.apple.com/documentation/foundation/notificationcenter).
- Apple Developer — [Timer](https://developer.apple.com/documentation/foundation/timer).
- Apple Developer — [AVCaptureSession](https://developer.apple.com/documentation/avfoundation/avcapturesession).
- Apple Developer — [CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager).
- Apple Developer — [Diagnosing memory, thread, and crash issues with Xcode](https://developer.apple.com/documentation/xcode/diagnosing-and-resolving-bugs-in-your-running-app).
