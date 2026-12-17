# Khôi phục đường dẫn NavigationStack theo từng scene và chỉ giữ trạng thái giao diện nhỏ trong SceneStorage

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **scene**, **cửa sổ**, **NavigationStack**, **navigation path** và **nguồn dữ liệu ghi chú**; giải thích vì sao hai cửa sổ iPad phải có đường điều hướng riêng dù cùng đọc một kho ghi chú.
2. Biểu diễn đường dẫn bằng **route có kiểu rõ ràng, Hashable và Codable**, chỉ chứa ID ổn định và tham số giao diện nhỏ, thay vì nhét toàn bộ model, văn bản ghi chú hay token vào đường dẫn.
3. Dùng **`@SceneStorage`** cho một snapshot nhỏ, có giới hạn kích thước và phiên bản; khôi phục vào `NavigationStack(path:)`, đồng bộ khi path đổi và fallback an toàn khi dữ liệu cũ không giải mã được.
4. Thiết kế thứ tự ưu tiên giữa **đường dẫn được khôi phục**, **deep link được người dùng mở**, **đăng nhập/đổi tài khoản** và **bản ghi đã bị xóa**, không để callback bất đồng bộ khôi phục nhầm màn hình.
5. Phân biệt `@State`, `@SceneStorage`, `@AppStorage`, repository/SwiftData/Core Data/SQLite và nơi lưu bản nháp offline; biết **SceneStorage không phải cơ sở dữ liệu hoặc bảo đảm khôi phục vĩnh viễn**.
6. Kiểm thử tình huống **hai scene đồng thời**, chuyển nền/quay lại foreground, process restart, route schema migration, ghi chú không tồn tại, thay đổi quyền và vòng đời tài nguyên.
7. Liên hệ mô hình này với Android (Navigation Compose, SavedStateHandle, dữ liệu lưu bền) mà **không đánh đồng quy tắc khôi phục trạng thái giữa hai hệ điều hành**.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng sổ tay native trên Android/iOS phải có UI phản hồi tốt, lưu dữ liệu offline, quản lý vòng đời và hoạt động ổn định khi hệ điều hành tạo lại màn hình. Bài này tập trung vào nhánh **iOS SwiftUI với NavigationStack và SceneStorage**, đồng thời đặt nó trong kiến trúc ứng dụng sổ tay trên cả hai nền tảng. Trọng tâm không phải làm một ứng dụng CRUD đầy đủ, mà là **khôi phục đúng nơi người dùng đang xem mà không dùng sai công cụ để lưu nội dung quan trọng**.

**Nguyên tắc cốt lõi:** *Một scene có quyền nhớ vị trí điều hướng của chính nó; repository có trách nhiệm giữ dữ liệu ghi chú bền vững; máy chủ (nếu có) xác định quyền và trạng thái đồng bộ.* Không nên gộp ba trách nhiệm này vào một biến `@AppStorage("lastOpenedNote")` hoặc một mảng đối tượng note được lưu trong SceneStorage.

## 1. Bài toán: hai cửa sổ cùng một sổ tay

### 1.1. Tình huống trên iPad

Giả sử ứng dụng **Sổ tay hiện trường** lưu các ghi chú qua SwiftData hoặc Core Data. Người dùng mở hai cửa sổ thuộc cùng ứng dụng:

- **Scene A**: Danh sách ghi chú → Ghi chú `NOTE-101` → Chỉnh sửa `NOTE-101`.
- **Scene B**: Danh sách ghi chú → Ghi chú `NOTE-205`.
- Cả hai cùng truy cập **một repository dữ liệu**, nhưng có **navigation path riêng**.
- Người dùng chuyển qua ứng dụng khác rồi quay lại; khi hệ thống tái tạo scene, mỗi cửa sổ nên khôi phục **đường dẫn của nó**, nếu trạng thái còn khả dụng.
- Nếu `NOTE-205` bị xóa ở một nơi khác, Scene B không được crash, không được hiện nội dung một ghi chú không có quyền truy cập.

```mermaid
flowchart TB
    Repo["NotebookRepository / Local Database"]
    A["Scene A / WindowGroup instance"] --> PA["NavigationStack A"]
    B["Scene B / WindowGroup instance"] --> PB["NavigationStack B"]
    PA --> SA["@SceneStorage A: route IDs"]
    PB --> SB["@SceneStorage B: route IDs"]
    PA --> Repo
    PB --> Repo
    Repo --> Sync["Optional REST sync / offline outbox"]
```

Mỗi `WindowGroup` có thể tạo **một hierarchy giao diện riêng**. Cùng một khóa SceneStorage trong hai scene không có nghĩa hai cửa sổ dùng chung một giá trị; framework quản lý dữ liệu theo ngữ cảnh scene của từng hierarchy. Tuy nhiên **đừng dựa vào SceneStorage làm ID toàn cục của cửa sổ hoặc như một cơ chế chia sẻ dữ liệu liên scene**.

### 1.2. Lỗi thường gặp

Nếu ứng dụng đặt đường dẫn trong một observable singleton:

```swift
// Phản mẫu: singleton navigation path dùng chung cho mọi cửa sổ.
final class GlobalNavigation: ObservableObject {
    @Published var path: [NotebookRoute] = []
}
```

thì người dùng mở `NOTE-101` ở Scene A có thể vô tình đẩy Scene B sang cùng ghi chú. Khi một cửa sổ đóng editor, cửa sổ khác cũng bị pop. Đây là **rò rỉ trạng thái điều hướng**, không phải cơ chế đồng bộ ghi chú.

### 1.3. Ba yêu cầu tách biệt

1. **Giao diện:** Scene A/B độc lập về path, tab, bộ lọc, lựa chọn tạm và focus.
2. **Dữ liệu:** nội dung NOTE-101/NOTE-205 do repository/DB sở hữu, lưu bền theo transaction và quan sát thay đổi.
3. **Quyền:** nếu đổi tài khoản/thu hồi quyền hoặc ghi chú bị xóa, path đã lưu không được bỏ qua kiểm tra chủ sở hữu.

## 2. Scene là gì và vì sao state phải có owner?

### 2.1. Application lifecycle, scene lifecycle và view lifecycle

| Phạm vi | Ví dụ | Cách nhìn khi thiết kế |
| --- | --- | --- |
| Application/process | Mã ứng dụng, auth manager, nền đồng bộ. | Có thể chứa nhiều scene; process có thể bị OS chấm dứt. |
| Scene/window | Một cửa sổ sổ tay trên iPad, một giao diện trên iPhone. | Có navigation path, selection, filter riêng. |
| View hierarchy | List, detail, editor, sheet. | Có state ngắn hạn; bị dựng lại nhiều lần. |
| Domain/repository | Note, attachment, revision, outbox. | Là nguồn dữ liệu bền, không bị mất chỉ vì view/scene bị hủy. |

SwiftUI có `ScenePhase` gồm `.active`, `.inactive`, `.background` để phản ứng với thay đổi ngữ cảnh. **Một view mất body hoặc scene chuyển inactive không đồng nghĩa app đã bị terminate.** Ngược lại, khi OS kill process, không được giả định luôn chạy đủ mọi cleanup callback trước khi đóng.

### 2.2. Vì sao không dùng một đường dẫn global?

Trên iPhone thường chỉ có một cửa sổ nhìn thấy, nên sai lầm này có thể khó lộ ra. Trên iPad đa cửa sổ, khi scene A/B có cùng navigation state singleton:

- A mở editor khiến B đổi trang.
- B pop làm A mất vị trí đang làm việc.
- Deep link được mở vào một scene nhưng làm thay đổi mọi scene.
- State restoration của A ghi đè đường dẫn của B.
- Bộ lọc/ô tìm kiếm của một cửa sổ “nhảy” sang cửa sổ khác.

**Giải pháp:** tạo `@State` path ngay trong root view của **mỗi scene instance**. Nếu muốn khôi phục, dùng `@SceneStorage` của chính root đó. Dữ liệu chung vẫn injected qua repository.

### 2.3. `WindowGroup` thể hiện đúng nơi đặt root

```swift
import SwiftUI

@main
struct NotebookApp: App {
    var body: some Scene {
        WindowGroup {
            // Mỗi cửa sổ có một NotebookSceneRoot riêng.
            NotebookSceneRoot()
        }
    }
}
```

Đây là **khung cấu trúc**; `NotebookSceneRoot` được định nghĩa ở ví dụ tiếp theo. Nếu repository dùng chung, tạo/inject từ composition root có vòng đời phù hợp; không tạo một SQLite database mới mỗi lần SwiftUI gọi `body`. Nhưng **đừng inject một global navigation path thay cho root state**.

## 3. Chọn kiểu đường dẫn: `[Route]` hay `NavigationPath`?

### 3.1. NavigationStack hoạt động theo giá trị

`NavigationStack(path:)` nhận một binding biểu diễn các destination nằm phía sau màn hình gốc. Khi người dùng push/pop, binding được cập nhật; khi app thay path, giao diện điều hướng được cập nhật theo.

Với một sổ tay có số loại màn hình xác định, cách dễ kiểm soát là **một enum route có kiểu**:

```swift
import Foundation

enum NotebookRoute: Hashable, Codable {
    case note(id: UUID)
    case edit(id: UUID)
    case attachments(noteID: UUID)
}

// Ví dụ một path chỉ lưu identity, không chứa nội dung:
let examplePath: [NotebookRoute] = [
    .note(id: UUID(uuidString: "00000000-0000-0000-0000-000000000101")!),
    .edit(id: UUID(uuidString: "00000000-0000-0000-0000-000000000101")!)
]
```

`UUID(...)!` ở trên chỉ dùng cho **fixture literal do bài học kiểm soát**. Với URL, input hoặc dữ liệu không tin cậy, không force unwrap. Trong app thật, ID được lấy từ persistence domain và không thay đổi qua mỗi lần tải danh sách.

### 3.2. So sánh typed path và NavigationPath

| Tiêu chí | `[NotebookRoute]` | `NavigationPath` |
| --- | --- | --- |
| Kiểu phần tử | Tất cả route là `NotebookRoute`. | Heterogeneous: nhiều loại `Hashable`. |
| Serialization | Dùng `Codable` của route và một envelope versioned. | Có `codable` representation **nếu mọi phần tử hỗ trợ Codable**. |
| Migration | Đổi/migrate schema của route do app kiểm soát rõ. | Phải chú ý loại phần tử/serialization representation và schema evolution. |
| Chẩn đoán | Dễ log loại route, ID, số phần tử. | Cần quản chặt những loại value được đưa vào path. |
| Phù hợp | Sổ tay có vài destination rõ ràng, muốn state nhỏ. | App có nhiều destination value types hoặc kiến trúc điều hướng linh hoạt. |

**Khuyến nghị cho bài này:** chọn `[NotebookRoute]` vì dễ đặt giới hạn, version hóa và kiểm thử restore. `NavigationPath` hoàn toàn hợp lệ khi ứng dụng cần nó, nhưng **không tự lưu bền** chỉ vì gọi `NavigationStack(path:)`.

### 3.3. Route chứa ID, không chứa cả bản ghi

**Nên:**

```swift
case note(id: UUID)
case edit(id: UUID)
```

**Không nên:**

```swift
// Phản mẫu minh họa: route giữ mutable model + toàn bộ nội dung.
struct GiantNoteRoute {
    let title: String
    let bodyText: String
    let imageBytes: Data
    let accessToken: String
}
```

Nhét cả nội dung vào route gây **phình snapshot**, dữ liệu cũ trở nên stale, có nguy cơ lộ dữ liệu trong nơi lưu state UI và khiến migration khó. Route ID giúp màn hình chi tiết **fetch lại note mới nhất** từ repository và kiểm quyền.

### 3.4. Destination phải đăng ký ở nơi ổn định

```swift
NavigationStack(path: $path) {
    List(notes) { note in
        NavigationLink(
            note.title,
            value: NotebookRoute.note(id: note.id)
        )
    }
    .navigationDestination(for: NotebookRoute.self) { route in
        // Phân giải route và dựng màn hình, không nhét cả model vào path.
        destination(for: route)
    }
}
```

`navigationDestination(for:)` nên được gắn vào phần ổn định của nội dung stack, **không đặt lặp trong từng row của một LazyVStack/List**. Đừng push bằng cả `NavigationLink(destination:)` và `path.append(...)` cho cùng một lần bấm: có thể mở hai màn hình hoặc tạo đường dẫn khó kiểm soát.

## 4. SceneStorage nên giữ loại dữ liệu nào?

### 4.1. Phạm vi của `@SceneStorage`

`@SceneStorage` là property wrapper cho **những giá trị trạng thái giao diện nhỏ** mà SwiftUI có thể khôi phục trong ngữ cảnh scene khi hệ thống hỗ trợ. Nó phù hợp cho:

- Tab được chọn, một mã filter hoặc chế độ hiển thị.
- Một vài ID đại diện cho navigation path hiện hành.
- ID ghi chú được chọn trong sidebar, nếu không nhạy cảm và có fallback.
- Text tìm kiếm ngắn, **chỉ khi chính sách riêng tư cho phép**.

Nó **không** là nơi lưu **bản nháp chưa đồng bộ, file ảnh, token, khóa riêng, dữ liệu cá nhân nhạy cảm hoặc một danh sách hàng ngàn ghi chú**. Tính bền của SceneStorage không nên được thiết kế như database transaction.

### 4.2. So sánh các dạng storage/state của SwiftUI

| Cơ chế | Phù hợp | Không nên dùng để |
| --- | --- | --- |
| `@State` | Path đang sống trong view root, sheet, UI interactions. | Giữ bản nháp qua process death mà chưa lưu DB. |
| `@SceneStorage` | Snapshot nhỏ phục hồi theo scene. | Dữ liệu nghiệp vụ quan trọng hoặc đồng bộ giữa scenes. |
| `@AppStorage` | Preference đơn giản **toàn ứng dụng**: theme/chế độ xem mặc định. | Navigation path riêng của từng scene, token hoặc nháp. |
| `@StateObject`/`@ObservedObject` | Owner hoặc quan sát reference model theo lifecycle view. | Thay database/transaction; tự lưu path đa scene bằng singleton. |
| SwiftData/Core Data/SQLite | Note, draft, attachment metadata, outbox, transaction. | UI focus/animation tạm không cần giữ bền. |
| Keychain | Secret, token hoặc material nhạy cảm theo chính sách. | Navigation path/ghi chú hay app preferences thường. |

Với `@Observable` và `@State` trên SDK mới hơn, nguyên tắc **phân tách phạm vi sở hữu** vẫn giữ nguyên; lựa chọn observation API không biến scene state thành domain store.

### 4.3. SceneStorage không có cam kết phục hồi vĩnh viễn

Hệ điều hành có thể hủy scene, thay đổi restoration context, không lưu lại một số state khi app bị force quit, crash, xóa/cài lại hoặc thiết bị thiếu tài nguyên. Apple khuyến cáo lưu **dữ liệu nghiệp vụ bằng cơ chế persistence phù hợp**, không dựa vào SceneStorage cho những thứ không thể mất.

**Mục tiêu đúng:** tăng khả năng **quay lại đúng trang** khi state được khôi phục; nếu không có snapshot hoặc snapshot không hợp lệ, **mở màn hình danh sách** và để người dùng lấy lại ghi chú từ DB. Không hứa mọi cửa sổ sẽ luôn trở lại từng ký tự đang gõ.

## 5. Định dạng snapshot nhỏ và có phiên bản

### 5.1. Vì sao không chỉ JSON encode một mảng route?

Ta có thể mã hóa thẳng `[NotebookRoute]` thành `Data`, nhưng khi ứng dụng đổi tên route, thêm destination hoặc thay cấu trúc enum, bản snapshot từ release cũ có thể không giải mã được. Định dạng có **version** giúp ứng dụng biết dữ liệu đang đọc thuộc contract nào, từ đó quyết định migrate hay quay về danh sách.

Vì SceneStorage chỉ chứa **UI convenience state**, việc từ chối snapshot không nhận diện được là hành vi hợp lý. Điều đó **không cho phép xóa note hay bản nháp** trong database.

### 5.2. Codec gọn, giới hạn số route và bytes

```swift
import Foundation

struct SceneRouteSnapshot: Codable {
    let formatVersion: Int
    let routes: [NotebookRoute]
}

enum SceneRouteCodec {
    static let currentVersion = 1
    static let maximumDepth = 12
    static let maximumBytes = 4_096

    static func encode(_ routes: [NotebookRoute]) -> Data? {
        guard routes.count <= maximumDepth else { return nil }

        let snapshot = SceneRouteSnapshot(
            formatVersion: currentVersion,
            routes: routes
        )
        guard let data = try? JSONEncoder().encode(snapshot),
              data.count <= maximumBytes else {
            return nil
        }
        return data
    }

    static func decode(_ data: Data?) -> [NotebookRoute] {
        guard let data, data.count <= maximumBytes,
              let snapshot = try? JSONDecoder().decode(
                SceneRouteSnapshot.self,
                from: data
              ),
              snapshot.formatVersion == currentVersion,
              snapshot.routes.count <= maximumDepth else {
            return []
        }
        return snapshot.routes
    }
}
```

Giới hạn **12 phần tử/4 KiB** chỉ là **policy minh họa**, không phải ngưỡng do Apple công bố. Với sổ tay, một đường dẫn dài bất thường thường chỉ ra UX hoặc routing bug; ứng dụng thật phải đo và chọn ngưỡng phù hợp. Khi `encode` trả `nil`, **đường dẫn đang chạy trong RAM vẫn hợp lệ**, nhưng ứng dụng chọn không lưu snapshot đó; khi khôi phục sẽ trở về root.

**Lưu ý về Codable enum:** Swift tự tổng hợp `Codable` cho enum có associated values, nhưng không nên coi cấu trúc JSON sinh ra là một giao thức dữ liệu có ổn định vô thời hạn nếu đổi tên case/label. Nếu migration nhiều năm là yêu cầu, dùng **DTO route có `kind`/version rõ ràng**, ánh xạ thủ công vào enum, viết test fixture từ các bản cũ.

### 5.3. Một định dạng DTO rõ ràng nếu cần giữ hợp đồng qua nhiều release

Đây là ví dụ **định dạng DTO riêng có thể thiết kế** khi muốn kiểm soát chính xác JSON qua nhiều phiên bản. **Nó không phải kết quả mặc định của `JSONEncoder` khi mã hóa `NotebookRoute` enum tự tổng hợp `Codable` ở mục 5.2.**

```json
{
  "formatVersion": 1,
  "routes": [
    {
      "kind": "note",
      "noteID": "00000000-0000-0000-0000-000000000101"
    },
    {
      "kind": "edit",
      "noteID": "00000000-0000-0000-0000-000000000101"
    }
  ]
}
```

Nếu chọn DTO này, hãy viết các kiểu `Codable` riêng chứa `kind/noteID`, rồi **ánh xạ tường minh** vào `NotebookRoute` và viết test migration. Nếu dùng codec tự tổng hợp ở mục 5.2, tạo test fixtures từ `JSONEncoder` thực tế; không lấy JSON minh họa ở mục này đưa thẳng vào codec đó và chờ decode thành công.

### 5.4. Khi dùng NavigationPath.CodableRepresentation

Nếu app thật sự cần `NavigationPath` hỗn hợp:

```swift
import Foundation
import SwiftUI

func encodeNavigationPath(_ path: NavigationPath) -> Data? {
    guard let representation = path.codable else {
        // Có phần tử Hashable nhưng không mã hóa được.
        return nil
    }
    return try? JSONEncoder().encode(representation)
}

func restoreNavigationPath(_ data: Data) -> NavigationPath? {
    guard let representation = try? JSONDecoder().decode(
        NavigationPath.CodableRepresentation.self,
        from: data
    ) else {
        return nil
    }
    return NavigationPath(representation)
}
```

`path.codable` là **optional**; nếu có một giá trị trong path không hỗ trợ mã hóa, không được ép force unwrap rồi crash. Với `NavigationPath`, cần quản các kiểu value đã được đăng ký cho `navigationDestination(for:)`; thay tên hoặc thay kiểu route giữa bản phát hành có thể gây khó khăn khi restore. Đối với sổ tay có bộ route cố định, enum typed dễ kiểm soát hơn.

## 6. Ví dụ SwiftUI: một NavigationStack cho từng scene

### 6.1. Một root view sở hữu path của chính mình

Ví dụ dưới đây tiếp nối `NotebookRoute` và `SceneRouteCodec`. Danh sách ghi chú là snapshot từ repository đã load để minh họa **điều hướng và lưu route**, không phải implementation persistence.

```swift
import Foundation
import SwiftUI

struct NoteSummary: Identifiable, Hashable {
    let id: UUID
    let title: String
}

struct NotebookSceneRoot: View {
    // SwiftUI quản lý giá trị này theo scene, không dùng chung global.
    @SceneStorage("notebook.navigation.snapshot.v1")
    private var savedPathData: Data?

    // Từng window/scene có path riêng.
    @State private var path: [NotebookRoute] = []
    @State private var hasInitialized = false

    // Bài học minh họa route. Trong app thật, lấy từ Repository.
    private let notes: [NoteSummary] = [
        NoteSummary(
            id: UUID(uuidString:
                "00000000-0000-0000-0000-000000000101")!,
            title: "Kiểm kê kho"
        ),
        NoteSummary(
            id: UUID(uuidString:
                "00000000-0000-0000-0000-000000000205")!,
            title: "Bàn giao thiết bị"
        )
    ]

    var body: some View {
        NavigationStack(path: $path) {
            List(notes) { note in
                NavigationLink(
                    note.title,
                    value: NotebookRoute.note(id: note.id)
                )
            }
            .navigationTitle("Sổ tay")
            .navigationDestination(for: NotebookRoute.self) { route in
                destination(for: route)
            }
        }
        .onAppear {
            restoreOnce()
        }
        .onChange(of: path) { newValue in
            guard hasInitialized else { return }
            savedPathData = SceneRouteCodec.encode(newValue)
        }
        .onOpenURL { url in
            guard let target = Self.parseNoteLink(url) else { return }

            // Deep link rõ ràng có ưu tiên so với path đã lưu.
            hasInitialized = true
            path = [target]
        }
    }

    @ViewBuilder
    private func destination(for route: NotebookRoute) -> some View {
        switch route {
        case .note(let id):
            if let note = notes.first(where: { $0.id == id }) {
                VStack(spacing: 16) {
                    Text(note.title)
                        .font(.title2)

                    Button("Sửa ghi chú") {
                        path.append(.edit(id: id))
                    }
                }
                .navigationTitle("Chi tiết")
            } else {
                unavailableNoteView()
            }

        case .edit(let id):
            // Chỉ là placeholder UI, KHÔNG phải editor đã lưu bền.
            Text("Màn hình sửa ghi chú có ID: \(id.uuidString)")
                .navigationTitle("Chỉnh sửa")

        case .attachments(let noteID):
            Text("Tệp đính kèm của \(noteID.uuidString)")
                .navigationTitle("Tệp đính kèm")
        }
    }

    private func unavailableNoteView() -> some View {
        VStack(spacing: 12) {
            Text("Ghi chú này không còn khả dụng.")
            Button("Về danh sách") {
                path = []
            }
        }
    }

    private func restoreOnce() {
        guard !hasInitialized else { return }
        hasInitialized = true
        path = SceneRouteCodec.decode(savedPathData)
    }

    private static func parseNoteLink(_ url: URL) -> NotebookRoute? {
        guard url.scheme?.lowercased() == "notebook",
              url.host?.lowercased() == "note",
              url.query == nil,
              url.fragment == nil else {
            return nil
        }
        let segments = url.pathComponents.filter { $0 != "/" }
        guard segments.count == 1,
              let id = UUID(uuidString: segments[0]) else {
            return nil
        }
        return .note(id: id)
    }
}
```

### 6.2. Cách vận hành ví dụ

1. Mỗi lần `WindowGroup` tạo một scene, `NotebookSceneRoot` có `@State path` riêng.
2. `restoreOnce()` giải mã snapshot nhỏ từ `@SceneStorage` vào mảng route.
3. Khi người dùng nhấn `NavigationLink(value:)` hoặc quay lại, `path` thay đổi; `onChange` ghi snapshot mới.
4. Nếu người dùng mở URL như `notebook://note/00000000-0000-0000-0000-000000000205`, app chuyển sang route tương ứng.
5. Nếu ID không có trong danh sách, ví dụ hiển thị trạng thái không khả dụng và nút về root.

**Giới hạn có chủ ý:** ghi chú trong code được tạo bằng fixture ID ổn định, không phải dữ liệu thực của user; editor là placeholder. Trong sản phẩm thật, repository load từ disk/backend, trả **loading/not found/forbidden** rõ ràng và lưu nội dung ghi chú qua database. Đoạn này chỉ biểu diễn **cơ chế path và scene**, không phải một ứng dụng notebook hoàn chỉnh.

### 6.3. Tính tương thích iOS

`NavigationStack` có từ **iOS 16**, `@SceneStorage` có từ các bản iOS trước đó; cú pháp `.onChange(of:perform:)` với một tham số trong ví dụ có thể bị cảnh báo deprecated trên SDK mới, nhưng hữu ích để thể hiện khả năng chạy từ iOS 16. Trên mục tiêu iOS 17+, có thể chọn overload hai tham số `.onChange(of:initial:_:)` nếu dự án hỗ trợ.

Đừng trộn `NavigationView` cũ với `NavigationStack` trong cùng cây điều hướng mà không có lý do rõ. Nếu hỗ trợ iOS 15, **không thể copy nguyên ví dụ NavigationStack** mà không tạo compatibility layer riêng.

### 6.4. Vì sao không để danh sách route trong repository?

Repository có thể được chia sẻ giữa scenes để khi một nơi sửa ghi chú, nơi khác nhận thay đổi. Nhưng nếu repository sở hữu một biến `currentRoute` toàn cục, mỗi thay đổi điều hướng của scene A sẽ đè scene B. Hãy để root view/scene coordinator sở hữu `path`; repository chỉ nhận các câu hỏi kiểu `loadNote(id:)`, `saveDraft(...)` và phát domain snapshots.

## 7. Phục hồi đúng thời điểm, tránh ghi đè snapshot

### 7.1. Trình tự ưu tiên

Một thứ tự hợp lý khi scene được dựng:

1. Tạo root UI với path mặc định rỗng, chưa hiển thị dữ liệu nhạy cảm nếu auth chưa sẵn sàng.
2. Nếu có **explicit external navigation intent/deep link** cho scene này, coi nó là mục tiêu điều hướng ưu tiên.
3. Nếu không, thử restore `SceneRouteSnapshot` đã lưu và còn giải mã được.
4. Kiểm data/repository và quyền tương ứng; nếu note không tồn tại hay chưa có quyền thì hiển thị fallback.
5. Khi người dùng điều hướng tiếp, ghi path mới **chỉ sau khi hoàn tất khởi tạo**, tránh ghi đè dữ liệu cũ bằng mảng rỗng vừa tạo.

```mermaid
flowchart TD
    A["Scene mới/tái tạo"] --> B{"Có deep link cho scene này?"}
    B -->|Có| C["Parse, validate syntax, đặt intended route"]
    B -->|Không| D{"Có snapshot SceneStorage?"}
    D -->|Có| E["Decode + kiểm version/kích thước"]
    D -->|Không| F["Root danh sách"]
    E -->|Hợp lệ| G["Thiết lập path"]
    E -->|Hỏng/khác version| F
    C --> H["Auth/repository kiểm quyền và tồn tại"]
    G --> H
    H -->|Có dữ liệu| I["Destination"]
    H -->|Chưa tải| J["Loading/Offline state"]
    H -->|Mất quyền/đã xóa| K["Unavailable + back to list"]
```

### 7.2. Race giữa `onAppear` và `onOpenURL`

Giả sử snapshot cũ trỏ `NOTE-101` nhưng người dùng mở `notebook://note/00000000-0000-0000-0000-000000000205` (fixture tương ứng NOTE-205). Nếu restore chạy **sau** khi deep link đã được áp, rồi gán path từ SceneStorage, app có thể đưa người dùng về ghi chú cũ. Ở ví dụ, khi `onOpenURL` nhận route trước, nó đặt `hasInitialized=true`; `restoreOnce()` sẽ không ghi đè nữa. Nếu restore xảy ra trước, deep link đến sau vẫn đặt lại path theo ý định người dùng.

**Lưu ý:** handler của deep link trong app đa cửa sổ cần gắn với **scene nhận sự kiện phù hợp**, không được tự cập nhật tất cả scene. Trường hợp app có auth bootstrapping bất đồng bộ, cần lưu **pending deep-link intent theo owner** để áp sau khi auth sẵn sàng, thay vì đẩy route nhạy cảm lên UI trước khi kiểm quyền.

### 7.3. Race với load repository bất đồng bộ

Ví dụ:

```text
T0: Scene A restore NOTE-101, bắt đầu load từ DB/API.
T1: User nhấn về root và chọn NOTE-205.
T2: Request NOTE-101 trả kết quả trễ.
T3: Nếu callback T2 tự gán path = [.note(101)] -> SAI.
```

Loading data không nên sở hữu NavigationStack path. Destination nhận `noteID`, fetch dữ liệu của chính nó, hủy/ignore stale callbacks khi route bị thay đổi. Dù note 101 có thể được cập nhật trong cache dùng chung, **không được tự điều hướng trở lại 101** chỉ vì request cũ trả kết quả.

### 7.4. Không ép khôi phục nếu state đã có chủ mới

Những sự kiện có thể “vô hiệu hóa” intent phục hồi:

- Người dùng tự điều hướng tới một ghi chú mới.
- Scene đang được mở vì một deep link cụ thể.
- Người dùng đăng xuất hoặc chuyển tài khoản.
- Ghi chú cũ không còn quyền truy cập.
- App thay route schema và snapshot cũ không thể migrate an toàn.

Khôi phục là **ưu tiên UX thứ yếu**, không được thắng một lệnh mới có chủ ý hoặc kiểm tra quyền.

## 8. Deep link không đồng nghĩa quyền truy cập

### 8.1. Parse URL chỉ là bước đầu

Trong ví dụ, `parseNoteLink` chỉ nhận URL đúng scheme/host và UUID. Điều này ngăn route sai hình thức, nhưng **chưa chứng minh ghi chú thuộc tài khoản đăng nhập**.

App thật cần:

1. Xác minh URL thuộc scheme/host/universal link đã đăng ký phù hợp.
2. Parse và giới hạn ID/parameters; tránh text đầu vào không tin cậy trong path.
3. Nếu người dùng chưa đăng nhập, giữ intent ngắn hạn rồi chuyển tới auth flow.
4. Sau khi xác thực, repository/backend kiểm ghi chú thuộc account/tenant và còn tồn tại.
5. Chỉ hiện nội dung được cấp quyền, hoặc error screen rõ ràng.
6. Nếu opened from link, không để snapshot cũ ghi đè mục tiêu người dùng vừa chọn.

### 8.2. Nút “Mở lại ghi chú gần đây” khác restore scene

Một tính năng **Recent Notes** dùng chung trên nhiều thiết bị thuộc **domain preference hoặc backend**, không phải SceneStorage. Scene A và B có thể mở hai ghi chú khác nhau, nhưng danh sách các ghi chú gần đây được tính từ hoạt động chung theo chính sách sản phẩm.

**Đừng lưu một `lastOpenedNoteID` duy nhất trong `@AppStorage` rồi dùng để restore cả hai cửa sổ**: đó là một preference ứng dụng, không mang danh tính scene.

### 8.3. URL mở editor và bảo vệ ý định

Nếu ứng dụng hỗ trợ đường dẫn mở thẳng editor, cần kiểm khả năng sửa của tài khoản:

- Có quyền chỉ xem → mở read-only detail, không editor.
- Note đã bị xóa → màn hình unavailable với hành động về list.
- Offline chưa tải note → trạng thái đang tải/không khả dụng offline, không nhầm với “không có quyền”.
- App đang có bản nháp local chưa đồng bộ → không tự thay bằng bản server cũ do deep link.

Một route `.edit(id:)` trong SceneStorage **không phải một capability cấp quyền sửa**. Server/repository quyết định quyền; route chỉ mô tả nơi UI muốn đi tới.

## 9. Ghi chú đã bị xóa, đổi ID hoặc không tải được

### 9.1. Bốn kết quả cần tách

Khi restore `.note(id: ... )`, ứng dụng có thể gặp:

| Trạng thái | Ý nghĩa | Hành vi nên có |
| --- | --- | --- |
| `loading` | DB/cache đang mở hoặc query đang chạy. | Progress nhỏ, giữ mục tiêu ID; đừng báo 404 ngay. |
| `available` | Note đã tải và thuộc scope người dùng. | Hiển thị nội dung mới nhất, theo dõi thay đổi. |
| `notFound` | Note đã bị xóa/không có theo hợp đồng dữ liệu. | Thông báo, nút quay về danh sách; có thể prune path. |
| `forbidden` | Note tồn tại nhưng user không được phép xem. | Không tiết lộ nội dung/metadata nhạy cảm, cho đường đăng nhập/chuyển account nếu hợp lệ. |
| `temporarilyUnavailable` | Mất mạng/DB bị khóa, không có kết luận tồn tại. | Giữ intent để thử lại; không tự xóa note. |

**Đừng đổi mọi lỗi thành `notFound`**. Một lỗi mở database, 401/403 hoặc offline khác về hành động khôi phục. Ngược lại, không giữ người dùng trong vòng loading vô hạn nếu server xác nhận resource đã bị xóa.

### 9.2. Prune path thế nào?

Với path:

```text
[.note(NOTE-101), .edit(NOTE-101)]
```

Nếu NOTE-101 không còn tồn tại, việc khôi phục editor là vô nghĩa. Có hai chiến lược:

- **Hiển thị unavailable tại destination** và cho người dùng bấm về list. Ưu điểm: giải thích vì sao không còn nội dung; tránh auto pop gây khó hiểu.
- **Prune route segments không hợp lệ** sau khi store trả kết luận chắc chắn. Ưu điểm: path chỉ gồm destination khả dụng; cần giữ UX thông báo phù hợp.

**Không prune chỉ vì fetch offline chưa trả kết quả**. Và nếu path có nhiều segment, không giữ một `.edit(noteID)` khi `.note(noteID)` ở trước đã bị loại, trừ khi kiến trúc cho phép editor độc lập.

### 9.3. Stable ID là trách nhiệm của database

Ví dụ dùng UUID vì tiện biểu diễn và encode. App thật có thể dùng string ID server hoặc client-generated UUID; quan trọng là ID **ổn định qua restart, migrate và sync**. Không dùng:

- Index của `List` (vì sort/filter làm đổi vị trí).
- Title của ghi chú (có thể trùng và bị sửa).
- Một temporary identifier của object chưa được lưu bền.
- `NSManagedObjectID` hoặc SwiftData persistent ID gửi như business ID sang backend khi không có hợp đồng rõ.

Nếu local note được tạo offline rồi server cấp một resource ID khác, cần có **mapping client ID ↔ server ID** rõ và duy trì route identity ổn định; không để mỗi sync làm path trỏ sang một note khác.

## 10. iPad nhiều cửa sổ: mỗi scene có path, dữ liệu vẫn thống nhất

### 10.1. Cùng một WindowGroup không có nghĩa cùng một view instance

Trên iPad, người dùng có thể tạo nhiều cửa sổ sổ tay từ cùng `WindowGroup` nếu hệ điều hành và cấu hình ứng dụng hỗ trợ. Mỗi scene có:

- `@State` navigation path riêng.
- Giá trị `@SceneStorage` của chính scene.
- Màn hình/selection/focus và sheet đang mở riêng.
- Quyền hiển thị được xác định bởi tài khoản/chính sách của ứng dụng.

Nhưng dữ liệu vẫn có thể dùng chung một persistent store: scene A chỉnh nội dung NOTE-101, scene B cần quan sát bản ghi mới theo repository policy. **Đồng bộ dữ liệu không đồng nghĩa đồng bộ đường dẫn**.

### 10.2. Ma trận thay đổi giữa hai scene

| Sự kiện | Scene A | Scene B | Repository |
| --- | --- | --- | --- |
| A mở NOTE-101 | Path → NOTE-101. | Giữ nguyên path hiện tại. | Không cần thay đổi nội dung. |
| B mở NOTE-205 | Giữ nguyên path. | Path → NOTE-205. | Không cần thay đổi nội dung. |
| A sửa nội dung NOTE-101 và commit | Giữ editor hoặc detail. | Nếu đang xem NOTE-101, cập nhật dữ liệu theo observation. | Ghi bản mới, phát change event. |
| B xóa NOTE-101 | Nếu A còn ở NOTE-101, hiện trạng thái deleted/conflict. | Có thể quay về list sau thao tác xóa. | Áp delete/tombstone theo chính sách. |
| A đóng cửa sổ | B không được pop route. | Tiếp tục hoạt động. | Dữ liệu/operation đã commit vẫn tồn tại. |
| Server thu hồi quyền NOTE-101 | A phải che nội dung/đưa fallback. | Chỉ bị ảnh hưởng nếu đang có route tương ứng. | Cập nhật authorization và dữ liệu được phép xem. |

### 10.3. Selected note trong NavigationSplitView

Trên iPad, ứng dụng sổ tay có thể sử dụng `NavigationSplitView`: sidebar, content/detail, cộng thêm NavigationStack cho các màn hình sâu như editor. Khi đó, **selection trong sidebar cũng là UI state theo scene**.

Ví dụ rút gọn (dùng `NoteSummary` từ mục 6):

```swift
import Foundation
import SwiftUI

struct NotebookSplitScene: View {
    let notes: [NoteSummary]

    @SceneStorage("notebook.sidebar.selectedNote.v1")
    private var storedSelection: String = ""

    @State private var selectedNoteID: UUID?

    var body: some View {
        NavigationSplitView {
            List(notes, selection: $selectedNoteID) { note in
                Text(note.title)
                    .tag(note.id)
            }
            .navigationTitle("Ghi chú")
        } detail: {
            if let id = selectedNoteID,
               let note = notes.first(where: { $0.id == id }) {
                Text(note.title)
                    .navigationTitle("Chi tiết")
            } else {
                Text("Chọn một ghi chú")
            }
        }
        .onAppear {
            selectedNoteID = UUID(uuidString: storedSelection)
        }
        .onChange(of: selectedNoteID) { id in
            storedSelection = id?.uuidString ?? ""
        }
    }
}
```

`NavigationSplitView` có từ iOS 16. Đây là **demo selection** cho dữ liệu đã có, không bao gồm navigation path sâu hoặc xử lý loading. Với một app có cả **sidebar selection + detail stack**, lưu hai phần nhỏ độc lập theo scene, nhưng phải xác định thứ tự restore: selected note cũ có thể không còn, path editor có thể thuộc note khác, hoặc compact layout chuyển sang regular layout.

### 10.4. Chuyển từ compact sang regular và ngược lại

Trên iPhone/size class compact, `NavigationSplitView` có thể điều chỉnh thành layout giống stack; trên iPad regular, sidebar và detail xuất hiện đồng thời. Vì vậy:

1. **Không** chỉ dựa vào số cấp `path.count` để suy ra người dùng đang ở sidebar hay editor.
2. Định nghĩa một **selectedNoteID** và một **detailPath** riêng nếu UI kiến trúc cần.
3. Khi selection thay đổi, quyết định rõ **có reset detailPath hay không**; nếu có, đừng ghi đè path được restore trong lúc initialize.
4. Thử xoay màn hình, Stage Manager và nhiều scene; mỗi layout có thể chọn cách hiển thị khác nhưng dữ liệu/identity phải giữ đúng.

## 11. Dữ liệu ghi chú và bản nháp phải thuộc repository

### 11.1. Một ghi chú có nhiều loại trạng thái

| Dữ liệu | Nơi lưu nên dùng | Lý do |
| --- | --- | --- |
| `noteID` đang mở trong cửa sổ | Route trong `@State` + snapshot `@SceneStorage`. | UI restoration theo scene. |
| Tab “Tất cả/Đã ghim” | `@SceneStorage` nếu muốn giữ theo scene. | Nhỏ, mất cũng không ảnh hưởng nghiệp vụ. |
| Text query đang nhập | `@State`, cân nhắc SceneStorage nếu không nhạy cảm. | Chỉ là UI, không phải note content. |
| Nội dung ghi chú, tiêu đề, tags | SwiftData/Core Data/SQLite/Repository. | Dữ liệu nghiệp vụ, cần transaction/durability. |
| Bản sửa chưa server ACK | DB draft và outbox, ID ổn định. | Sống qua process death/network errors. |
| File ảnh/voice recording | File storage bảo vệ + metadata trong DB. | Không nhét binary lớn vào SceneStorage/path. |
| Access/refresh token | Keychain theo policy. | Bí mật, không phải UI restoration. |
| Tài khoản đang xác thực | Auth/session manager. | Phải được kiểm riêng trước khi mở note. |

### 11.2. Vì sao `.edit(noteID)` không lưu hộ nội dung đang gõ?

Nếu editor là:

```swift
@State private var text = ""
```

thì `@State` chỉ giúp view giữ text trong vòng đời thích hợp; khi app bị kill hoặc editor bị dựng lại trong một số điều kiện, **nội dung chưa commit có thể mất**. Ngay cả khi path `.edit(noteID)` được restore đúng, màn hình editor **vẫn cần load draft từ repository**.

Một luồng đúng:

```mermaid
flowchart TD
    A["Mở route .edit(noteID)"] --> B["Repository load note/draft"]
    B --> C["Editor state (UI buffer)"]
    C --> D["User sửa nội dung"]
    D --> E["Debounced autosave hoặc explicit Save"]
    E --> F["DB transaction: draft + metadata/outbox"]
    F --> G["UI: Đã lưu trên thiết bị"]
    G --> H["Optional sync engine"]
    H --> I["Server ACK / conflict / retry"]
```

**Chỉ hiển thị “Đã lưu” sau khi transaction local thành công** (hoặc có trạng thái lưu bền khác theo contract); không báo đã lưu chỉ vì người dùng nhập ký tự, SwiftUI cập nhật `@State` hoặc route đã được snapshot.

### 11.3. Phác thảo hợp đồng NoteRepository

```swift
import Foundation

struct NoteSnapshot: Sendable, Equatable, Identifiable {
    let id: UUID
    let title: String
    let content: String
    let localRevision: Int
    let lastAckedRevision: Int?
}

protocol NoteRepository: Sendable {
    func loadNote(id: UUID) async throws -> NoteSnapshot?

    func saveDraft(
        id: UUID,
        content: String,
        expectedLocalRevision: Int
    ) async throws -> NoteSnapshot
}
```

Repository thực thi validation, transaction, local version và, nếu có backend, outbox. Những object thuộc actor/context cụ thể phải được chuyển qua biên bằng immutable snapshots hoặc ID: đừng trả thẳng một `NSManagedObject`/`@Model` mutable rồi lưu nó trong navigation path.

### 11.4. Không trông chờ onDisappear là callback lưu cuối cùng

Một phản mẫu:

```swift
// Không đủ độ tin cậy cho dữ liệu quan trọng:
.onDisappear {
    // saveDraft() duy nhất ở đây
}
```

`onDisappear` không được bảo đảm là cơ hội cuối để ghi khi OS kill process. Nếu mất đoạn text đang gõ là không thể chấp nhận, thiết kế **autosave có debounce/điểm commit rõ**, thông báo trạng thái đang lưu, retry khi disk lỗi và lưu file/DB theo chính sách. Việc khôi phục navigation không thay thế chiến lược lưu bản nháp.

### 11.5. Đồng bộ offline không được phá route identity

Nếu user tạo note offline bằng `clientNoteID`, sau đó server cấp `serverNoteID`, repository phải duy trì mapping rõ. UI nên giữ một **stable app-facing ID** để không nhảy trang vì đồng bộ. Tác vụ đồng bộ có thể chạy nền theo OS, nhưng route vẫn là UI state; note content và outbox phải được lưu bền trong DB.

## 12. ScenePhase: phản ứng với vòng đời nhưng không phụ thuộc callback cuối

### 12.1. Quan sát phase ở root scene

```swift
import SwiftUI

struct SceneLifecycleObserver: View {
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        Text("Vòng đời scene")
            .onChange(of: scenePhase) { phase in
                switch phase {
                case .active:
                    // Có thể refresh dữ liệu cần thiết.
                    break
                case .inactive:
                    // Cân nhắc che thông tin nhạy cảm theo policy.
                    break
                case .background:
                    // Không giả định còn đủ thời gian để save DB lớn.
                    break
                @unknown default:
                    break
                }
            }
    }
}
```

**Chọn owner hợp lý:** `scenePhase` đọc trong view theo scene/hierarchy. Một scene inactive không nhất thiết toàn bộ application đã background; nhiều cửa sổ có thể ở phase khác nhau. Trên iOS, có những API/lifecycle khác nhau cho app process và scene; đừng gộp chúng vào một boolean “app đang mở”.

### 12.2. Snapshot path nên được ghi khi nào?

Nếu muốn restore path, **ghi khi path thay đổi** như ví dụ ở mục 6. Đừng chờ tới `scenePhase == .background` mới serialize: callback có thể đến khi user/OS chuyển trạng thái đột ngột, và không có cam kết thời gian chạy nền đủ lâu.

Việc cập nhật `@SceneStorage` liên tục cho một mảng vài ID nhỏ là chấp nhận được trong mô hình bài học, nhưng nên giữ snapshot gọn và tránh serialize toàn bộ data. Nếu UI có navigation hoạt động cực nhanh/đường dẫn lớn bất thường, đo thực tế và chọn policy phù hợp.

### 12.3. Phần nào thuộc background task?

Việc **save draft** và **sync outbox** là tác vụ dữ liệu; chúng có thể dùng SwiftData/Core Data/SQLite và cơ chế nền phù hợp, khác với lưu SceneStorage. Không được dựa vào việc người dùng rời scene mới khởi động ghi toàn bộ nội dung note vào DB.

Khi scene quay lại foreground, repository có thể refresh dữ liệu theo policy (đặc biệt nếu note bị xóa bởi scene khác), nhưng **không tự đổi path** trừ khi có quy tắc điều hướng rõ và guard chống callback cũ.

### 12.4. Che dữ liệu trong app switcher

Nếu nội dung sổ tay có dữ liệu kinh doanh nhạy cảm, có thể cần privacy overlay/snapshot handling theo quy định nền tảng khi scene inactive/background. **SceneStorage không cung cấp bảo mật hiển thị**, và việc restore route không cấp quyền truy cập note. Auth layer phải xác minh local/server session theo policy trước khi render nội dung.

## 13. Search, filter, tab và scroll position: giữ đến đâu?

### 13.1. Một vài state nhỏ hợp lý

Ví dụ:

```swift
import SwiftUI

struct NotebookFilters: View {
    @SceneStorage("notebook.selectedTab.v1")
    private var selectedTab: String = "all"

    @SceneStorage("notebook.showPinnedOnly.v1")
    private var showPinnedOnly = false

    var body: some View {
        Picker("Danh sách", selection: $selectedTab) {
            Text("Tất cả").tag("all")
            Text("Ghim").tag("pinned")
        }
        .pickerStyle(.segmented)

        Toggle("Chỉ hiển thị ghi chú được ghim",
               isOn: $showPinnedOnly)
    }
}
```

**Cú pháp minh họa cần cấu trúc root view hợp lệ:** trong ví dụ SwiftUI, nhiều view có thể được trả về thông qua `ViewBuilder` của `body` theo cách trình bày chuẩn. Nếu muốn rõ hơn, đặt chúng trong một `VStack`. Nội dung các giá trị `"all"`/`"pinned"` là state nhỏ có fallback mặc định.

### 13.2. Search query có thể nhạy cảm

Với sổ tay cá nhân, chuỗi tìm kiếm như “mật khẩu ngân hàng” hoặc tên khách hàng có thể là dữ liệu riêng tư. Khi đó **không lưu search query vào SceneStorage theo mặc định**; giữ bằng `@State` trong scene, hoặc đưa vào cơ chế được đánh giá bảo mật nếu thực sự cần restore.

### 13.3. Scroll position và loại UI framework

Khôi phục vị trí scroll là một nhu cầu UX khác với navigation path. Với list có dữ liệu thay đổi, index của row **không ổn định**; nếu cần khôi phục vị trí, thường dùng **ID của item đầu/đang chọn** theo API phù hợp và validate nó còn tồn tại. Không serialize toàn bộ layout geometry hay pixel offset dài vào SceneStorage.

### 13.4. Pop path và clear path

Khi user back từ editor:

```swift
if !path.isEmpty {
    path.removeLast()
}
```

Khi user chọn về root:

```swift
path = []
```

Vì path là binding của NavigationStack, UI và snapshot SceneStorage được cập nhật qua `onChange`. Tránh thao tác vào một mảng path toàn cục hoặc mutate savedData trực tiếp mà không cập nhật path đang hiển thị.

## 14. Route schema tiến hóa cùng ứng dụng

### 14.1. Trường hợp v1 và v2 khác nhau

Phiên bản 1:

```text
Route = note(id) | edit(id)
```

Phiên bản 2 thêm workspace:

```text
Route = notebook(workspaceID) | note(workspaceID, noteID)
        | edit(workspaceID, noteID)
```

Nếu app v2 decode trực tiếp một snapshot enum v1 với format mới mà không migrate, có thể lỗi hoặc thiếu thông tin workspace. Với **SceneStorage**, cách an toàn nhất đôi khi là **xóa/không dùng path cũ và về root**. Nội dung ghi chú trong database **phải được migrate độc lập**; không vì invalid route snapshot mà xóa dữ liệu nghiệp vụ.

### 14.2. Versioned DTO và migration có kiểm thử

Mẫu kiến trúc:

```text
Scene snapshot v1:
  version: 1
  routes: [note(id), edit(id)]

Scene snapshot v2:
  version: 2
  workspaceID: (opaque scope token)
  routes: [note(id), edit(id)]

Decode:
  if v2 -> validate account/workspace scope -> restore
  if v1 -> try map note ID -> workspace safely -> migrate
  otherwise -> root without deleting repository data
```

Nếu không có mapping tin cậy, **không đoán workspace từ tên ghi chú** hoặc mở note thuộc tài khoản trước. Dùng service/repository để resolve, kiểm quyền và cập nhật UI khi an toàn.

### 14.3. Đổi scene storage key cũng là đổi contract

Nếu key cũ là `"notebook.navigation.snapshot.v1"` và app v2 đổi thành `"notebook.navigation.snapshot.v2"`, dữ liệu cũ có thể không được đọc nữa. Điều này **có thể chấp nhận** với navigation state khi không quan trọng. Nếu muốn giữ trải nghiệm, cần một đường chuyển đổi rõ, nhưng tránh lưu cùng trạng thái ở nhiều keys quá lâu gây lệch.

### 14.4. Test fixtures từ bản đã phát hành

Nên giữ fixtures đại diện cho snapshot đã được app version cũ tạo ra (hoặc một định dạng DTO ổn định do app định nghĩa), rồi thử:

- Giải mã v1 bằng v1, v2 bằng v2.
- v2 đọc v1: migrate nếu có mapping, nếu không về root.
- Dữ liệu truncate/malformed và unknown route.
- Quá nhiều segments hoặc blob quá lớn.
- Account/workspace không khớp.
- Ghi chú đã bị xóa hoặc đổi quyền.

**Đừng chỉ round-trip bằng cùng một encoder/decoder mới** rồi kết luận có backward compatibility.

## 15. Phiên đăng nhập, tenant và quyền truy cập

### 15.1. Snapshot không là bằng chứng quyền

Giả sử scene A từng mở ghi chú mật `NOTE-101` của tài khoản A. Sau logout, user login tài khoản B. Nếu app restore path cũ mà **không kiểm quyền**, có thể hiển thị dữ liệu sai account dù route là một UUID hợp lệ.

Nguyên tắc:

1. **Auth/session gating** trước khi render nội dung nhạy cảm.
2. Phân tách data store/cache theo account/tenant; không dùng repo singleton chỉ giữ “current notes” không rõ scope.
3. Khi logout/account switch, **reset/invalidate route snapshot** theo policy hoặc kiểm account scope trước khi restore.
4. Khi nhận server 401/403 hoặc quyền bị thu hồi, không tiếp tục hiển thị cache cũ trái policy.
5. Không lưu bearer token hay Keychain data trong `@SceneStorage`.

### 15.2. Guard callback cũ theo generation

Ví dụ:

```swift
import Foundation

struct NavigationLoadContext: Equatable {
    let sceneID: UUID
    let accountID: String
    let sessionEpoch: UInt64
    let targetNoteID: UUID
}

func mayApplyResult(
    from attempt: NavigationLoadContext,
    current: NavigationLoadContext
) -> Bool {
    attempt == current
}
```

Đây là **pure guard** cho callback UI: scene/account/epoch/note ID phải khớp. Nó **không thay server authorization**. Trong production, owner của `sessionEpoch` phải tăng khi logout/login lại, owner của scene ID phải ổn định trong vòng đời scene và không lấy tài khoản từ input deep link chưa kiểm.

### 15.3. Scene ID khác navigation ID

Một `UUID` dùng trong `@State` để nhận diện scene ở runtime là **identity tạm**, không tự sống qua scene recreation. Nếu cần liên kết restoration state bền với một **persistent scene identifier**, phải dùng cơ chế scene/session của OS hoặc định nghĩa storage policy có kiểm chứng. Trong nhiều ứng dụng, `@SceneStorage` đã giúp khôi phục local UI state mà **không cần tự làm scene-ID database**.

### 15.4. Sinh trắc học mở khóa local không mở quyền server

Nếu ứng dụng sổ tay có Face ID/BiometricPrompt để mở lại nội dung local, đó là **local gate**. NavigationStack phục hồi NOTE-101 không có nghĩa token server còn hợp lệ, không chứng minh user có quyền chia sẻ/xóa note. Mọi API cần server kiểm phiên và quyền. Khi offline, có thể cho xem bản nháp đã lưu theo policy, nhưng không được suy ra remote authorization chưa bị thay đổi.

## 16. Khi dự án có UIKit hoặc UI được nhúng qua UIHostingController

### 16.1. Đừng dùng hai navigation owner cùng lúc

Một ứng dụng iOS trưởng thành có thể có `UIKit` với `UIWindowSceneDelegate`, `UINavigationController` và các màn hình SwiftUI nhúng bằng `UIHostingController`. Quy tắc vẫn là: **mỗi ngữ cảnh điều hướng phải có owner rõ**.

Hai kiến trúc hợp lệ:

- **SwiftUI sở hữu navigation:** `UIHostingController` chứa một `NavigationStack` và quản path; UIKit chỉ tạo window/host. Tránh `UINavigationController.pushViewController` đồng thời với `path.append` cho cùng route.
- **UIKit sở hữu navigation:** `UINavigationController` quản view controller stack; SwiftUI views nhúng là màn hình con và gửi intent lên coordinator. Không âm thầm duy trì một NavigationStack thứ hai như nguồn sự thật.

### 16.2. SceneDelegate với nhiều window

Trong UIKit multi-scene, `UISceneSession` và `UIWindowScene` đại diện cho kết nối scene; `UISceneDelegate` nhận lifecycle events. Khi dùng SwiftUI `WindowGroup`, framework quản nhiều chi tiết đó. **Không xây một global path dựa trên `UIApplication.shared.keyWindow`**: app có thể có nhiều windows, còn cách tìm key window tùy scene.

Nếu cần restore state ở tầng UIKit, có thể dùng **scene restoration/user activity APIs** của UIKit theo yêu cầu; khi host SwiftUI, tránh vừa lưu ở UIKit vừa lưu trùng trong SceneStorage mà không có một hợp đồng ưu tiên. Một ứng dụng đa framework phải quyết định **ai phục hồi path**, tránh hai cơ chế overwrite nhau.

### 16.3. UIKit view controllers không tự mang sang route

Không serialize `UIViewController`, `UIHostingController`, closure hoặc pointer vào scene snapshot. Chuyển chúng thành **route data nhỏ** (loại màn hình + ID), rồi để coordinator dựng màn hình mới theo đời view controller/scene. Điều này giống cách sử dụng typed `NotebookRoute` ở SwiftUI.

## 17. Liên hệ Android: Navigation Compose và SavedStateHandle

### 17.1. Tương đồng về ý tưởng, khác API

Trong dự án sổ tay có cả Android và iOS, một nguyên tắc chia sẻ được là **chỉ giữ navigation identity/UI state nhỏ trong saved state; ghi chú nằm trong Room/DataStore/file/database theo loại dữ liệu**. Tuy nhiên **SceneStorage không phải SavedStateHandle**, và hai hệ điều hành khác nhau về back stack ownership, multi-window, lifecycle, process death và giới hạn lưu state.

| Khía cạnh | iOS SwiftUI | Android native |
| --- | --- | --- |
| Điều hướng dạng stack | `NavigationStack(path:)`. | Navigation Compose `NavHost`/`NavController` hoặc Navigation framework theo phiên bản. |
| UI state đơn giản | `@State`, `@SceneStorage`. | `remember`, `rememberSaveable`, `SavedStateHandle` theo owner. |
| Phạm vi scene/window | Một `WindowGroup` instance/scene. | Activity/task/window/back-stack entry theo kiến trúc Android. |
| Persistent note content | SwiftData/Core Data/SQLite/files. | Room/SQLite/files hoặc storage thích hợp. |
| Secret/session | Keychain và auth manager. | Android Keystore-backed storage và auth manager. |
| Background sync | BGTaskScheduler/background URLSession theo constraints. | WorkManager theo constraints, không thay outbox. |
| Bảo đảm sau force quit/process kill | Phụ thuộc API/lifecycle; saved UI state không là nguồn dữ liệu bền. | SavedStateHandle/Bundle không thay database, không hứa qua mọi kiểu termination. |

### 17.2. Kotlin: đường dẫn truyền ID, màn hình tự load note

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

@Composable
fun NotebookNavHostExample() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable("notes") {
            Button(
                onClick = { navController.navigate("note/NOTE-101") }
            ) {
                Text("Mở NOTE-101")
            }
        }

        composable("note/{noteId}") { entry ->
            val id = entry.arguments?.getString("noteId")
            if (id == null) {
                Text("Đường dẫn không hợp lệ")
            } else {
                // Trong app thật: ViewModel/repository load theo id.
                Text("Ghi chú $id")
            }
        }
    }
}
```

Ví dụ minh họa Android dùng **string route nhỏ và business ID**, không chuyền toàn bộ nội dung note trong arguments. Trong production, encode/validate route parameters theo navigation library/version đang dùng, ưu tiên **type-safe routes** khi thư viện hỗ trợ và bảo đảm tránh injection/URL encoding lỗi. ID trong route không phải permission.

### 17.3. SavedStateHandle chỉ giữ UI state nhỏ

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class NotebookFilterViewModel(
    private val state: SavedStateHandle
) : ViewModel() {
    private val _filter = MutableStateFlow(
        state["filter"] ?: "all"
    )
    val filter: StateFlow<String> = _filter.asStateFlow()

    fun chooseFilter(value: String) {
        _filter.value = value
        state["filter"] = value
    }
}
```

`SavedStateHandle` gắn với owner và saved-state machinery của Android; không đảm bảo là database hoặc khôi phục được qua mọi kiểu người dùng force-stop/remove task. `Bundle`/saved state có giới hạn tài nguyên; không nhét toàn bộ note text, bitmap hoặc token vào đó. Thay vì giữ hàng nghìn ký tự bản nháp trong SavedStateHandle, lưu vào Room/draft repository theo contract và route chỉ chứa `noteId`.

### 17.4. So sánh khi mở hai cửa sổ

Android đa cửa sổ có thể tạo nhiều Activity instances/tasks theo cách launch/configuration của app; iOS có nhiều scene trong cùng WindowGroup. **Đừng giả định hai cửa sổ Android/iOS chia chung một ViewModel path**. Mỗi UI owner cần back stack riêng; repository/persistence có thể chia sẻ dữ liệu với concurrency/transaction hợp lệ.

## 18. Kiểm thử codec và cơ chế khôi phục

### 18.1. Unit test mã hóa đường dẫn

Vì `SceneRouteCodec` là pure code, có thể kiểm tra bằng XCTest không cần hệ điều hành tạo hai scene:

```swift
import Foundation
import XCTest

final class SceneRouteCodecTests: XCTestCase {
    func testRoundTripSmallRoute() throws {
        let id = UUID()
        let routes: [NotebookRoute] = [
            .note(id: id),
            .edit(id: id)
        ]
        let encoded = try XCTUnwrap(SceneRouteCodec.encode(routes))
        XCTAssertEqual(SceneRouteCodec.decode(encoded), routes)
    }

    func testMalformedDataFallsBackToRoot() {
        let malformed = Data([0xFF, 0x00, 0x01])
        XCTAssertEqual(SceneRouteCodec.decode(malformed), [])
    }

    func testOversizedPathIsNotStored() {
        let routes = (0..<13).map { _ in
            NotebookRoute.note(id: UUID())
        }
        XCTAssertNil(SceneRouteCodec.encode(routes))
    }

    func testMissingSnapshotOpensRoot() {
        XCTAssertEqual(SceneRouteCodec.decode(nil), [])
    }
}
```

Trong bài, policy `maximumDepth=12`, nên test **13 phần tử** phải từ chối encode. Unit test này xác minh codec, **không chứng minh SceneStorage OS sẽ restore state sau mỗi lần force quit**.

### 18.2. Test version mismatch

Nếu snapshot từ một bản mới hơn/khác version:

```swift
let future = SceneRouteSnapshot(
    formatVersion: 99,
    routes: [.note(id: UUID())]
)
let bytes = try JSONEncoder().encode(future)
let restored = SceneRouteCodec.decode(bytes)
XCTAssertTrue(restored.isEmpty)
```

Đây là **đoạn code đặt bên trong một XCTest function có `throws`**. Không cắt thành một top-level snippet rồi mong `XCTAssertTrue` dùng được ngoài test runner. Trong production, có thể ghi diagnostic ẩn thông tin nhạy cảm khi gặp version mismatch, nhưng vẫn giữ nguyên dữ liệu ghi chú.

### 18.3. Test deep link precedence

Một fake/coordinator test có thể thiết lập:

```text
SceneStorage: [.note(NOTE-101)]
External intent: notebook://note/00000000-0000-0000-0000-000000000205

Case A:
  onOpenURL đến trước onAppear
  -> route cuối cùng = NOTE-205

Case B:
  onAppear restore trước, onOpenURL đến sau
  -> route cuối cùng = NOTE-205
```

Đừng chỉ test một thứ tự. Trong code ví dụ, `hasInitialized` bảo vệ cả hai, nhưng khi bổ sung **auth async + data validation** cần test những callback tới muộn và account switch để tránh restore lại path cũ.

### 18.4. Test bằng fake repository

Cho repository lần lượt trả:

- Note khả dụng.
- Note bị xóa.
- Không có quyền.
- DB đang mở/đang load.
- Offline chưa xác minh được server.

Kiểm UI khác nhau, không để `nil` của một request đang load bị hiểu là “đã xóa”. Khi note bị xóa, path có thể được giữ ở unavailable destination hoặc prune theo policy, **nhưng không được crash**.

### 18.5. Test dữ liệu editor riêng với đường dẫn

Một test rất quan trọng:

1. Mở editor NOTE-101.
2. Nhập văn bản mới, kích hoạt lưu draft theo policy.
3. Xác nhận repository/DB đã commit.
4. Hủy/tái tạo scene theo test harness.
5. Restore path tới `.edit(NOTE-101)`.
6. Editor load bản draft đúng từ DB.

Nếu bước 3 thất bại, thì **restore path thành công không chứng minh dữ liệu đã an toàn**. Test lỗi lưu DB, disk full và process death riêng; không coi SceneStorage là giải pháp “autosave nội dung”.

## 19. Ma trận kiểm thử NavigationStack theo scene

### 19.1. Tách ba loại bảo đảm

1. **Unit test thuần:** mã hóa route, kiểm version, giới hạn size, state reducer và deep-link precedence. Test nhanh, deterministic.
2. **SwiftUI/UI integration:** người dùng push/pop, quay lại, chọn tab, multi-window, scene foreground/background và unavailable destination. Cần test runner, cấu hình scene và dữ liệu mock phù hợp.
3. **Device/end-to-end:** app bị OS terminate, dữ liệu DB offline, security khi đổi tài khoản, background task, chuyển orientation/window; không được coi mọi trường hợp OS restoration là bắt buộc.

Khi test, ghi rõ **sự kiện khôi phục có thực sự được hệ thống cấp hay không**. Một scene bị người dùng đóng hẳn và một scene bị OS tạm đình chỉ có thể có lifecycle khác; mong đợi không nên là “SceneStorage phải luôn còn sau mọi kiểu thoát”.

### 19.2. Bảng test cases

| ID | Điều kiện và hành động | Tiêu chí đạt | Tầng |
| --- | --- | --- | --- |
| NAV-01 | Mở scene mới, chưa có snapshot. | Root danh sách; path rỗng. | Unit/UI. |
| NAV-02 | Path gồm note→edit; codec encode/decode. | Giữ đúng thứ tự và note ID. | Unit. |
| NAV-03 | Snapshot chỉ có root (mảng rỗng). | Mở danh sách, không tự push. | Unit/UI. |
| NAV-04 | Blob không phải JSON/route sai kiểu. | Fallback root, không crash/không xóa DB. | Unit. |
| NAV-05 | Snapshot formatVersion tương lai. | Không restore mù; root hoặc migration rõ. | Unit. |
| NAV-06 | Snapshot vượt giới hạn 4 KiB. | Không lưu/không decode, route đang mở vẫn dùng được. | Unit. |
| NAV-07 | Path vượt giới hạn 12 segment. | Không cố serialize; có fallback khi tạo lại scene. | Unit. |
| NAV-08 | SwiftUI push bằng NavigationLink(value:). | Path tăng một segment, không double push. | UI. |
| NAV-09 | User back từ editor. | Path giảm một; saved path phản ánh trạng thái mới. | UI. |
| NAV-10 | User bấm về danh sách. | Path rỗng; không tự restore editor cũ cùng scene. | UI. |
| NAV-11 | Tạo Scene A mở NOTE-101; Scene B mở NOTE-205. | Mỗi scene có path riêng, không đè nhau. | Multi-window. |
| NAV-12 | Đóng/tắt scene A trong khi B đang xem NOTE-205. | B giữ route và dữ liệu; không bị pop. | Multi-window. |
| NAV-13 | Cùng một note thay đổi từ scene khác. | UI nhận dữ liệu mới theo repository, path không tự đổi. | Repository/UI. |
| NAV-14 | NOTE-101 bị xóa khi A đang ở editor. | Fallback/conflict có giải thích, không crash. | Integration. |
| NAV-15 | Restore path note ID không có. | Unavailable hoặc prune theo policy, không hiển thị note khác. | UI. |
| NAV-16 | DB đang mở/chưa có mạng khi restore. | Loading/offline state, không kết luận 404 sớm. | Integration. |
| NAV-17 | Deep link đến trước onAppear. | Mục tiêu deep link thắng snapshot cũ. | Unit/UI. |
| NAV-18 | Deep link đến sau onAppear. | Mục tiêu deep link vẫn thắng snapshot cũ. | Unit/UI. |
| NAV-19 | Deep link URL có UUID sai hoặc host lạ. | Từ chối cú pháp, giữ UI an toàn. | Unit/security. |
| NAV-20 | Deep link tới note không có quyền. | Không tiết lộ nội dung; hiển thị auth/forbidden phù hợp. | Security integration. |
| NAV-21 | Logout A, login B khi scene A lưu NOTE-101. | Path cũ bị invalidate/kiểm lại, không lộ dữ liệu A. | Security. |
| NAV-22 | Response fetch NOTE-101 về sau khi user chuyển NOTE-205. | Callback cũ không tự set path về 101. | Race/UI. |
| NAV-23 | iPad NavigationSplitView thay selection. | Detail tương ứng selection; scene khác không đổi. | Multi-window/UI. |
| NAV-24 | Xoay iPad hoặc đổi compact/regular layout. | Path/selection nhất quán, không nhảy tới note sai. | Device/UI. |
| NAV-25 | User thay text editor, DB save thành công, scene tái tạo. | Path phục hồi nếu có snapshot; text load từ DB. | Persistence. |
| NAV-26 | User thay text, DB save thất bại. | Không báo đã lưu; không nhầm route snapshot với text commit. | Fault injection. |
| NAV-27 | Server ACK dữ liệu offline tới sau khi scene đóng. | Repository cập nhật đúng; không điều hướng scene khác. | Sync/lifecycle. |
| NAV-28 | App background/foreground. | Không ghi đè path bằng root do lifecycle callback. | Device. |
| NAV-29 | OS không cung cấp saved scene state sau termination. | App mở root an toàn; ghi chú không mất. | Device. |
| NAV-30 | UI Dynamic Type lớn, VoiceOver. | Các nút back, retry, unavailable và title dễ thao tác. | Accessibility. |
| NAV-31 | SwiftUI NavigationStack thay đổi route schema v1→v2. | Decode/migrate đúng hoặc root, không xóa dữ liệu. | Upgrade. |
| NAV-32 | Android Activity recreate/process restored theo API. | Back stack/UI small state hợp lý; note body từ Room. | Android/device. |
| NAV-33 | App chứa tài khoản nhạy cảm, recent-app snapshot. | Không hiện dữ liệu đã khóa theo policy. | Privacy/device. |
| NAV-34 | Build Release iPhone/iPad, có/không hỗ trợ multi-window. | Route/scene/app entitlements & lifecycle đúng bản phân phối. | Release. |

### 19.3. Những assertion không nên viết

**Không nên:** “Sau khi người dùng force quit, mọi scene luôn phải quay lại đúng editor.” Khả năng restore phụ thuộc hệ điều hành và sự kiện lifecycle; test này có thể yêu cầu một điều Apple không bảo đảm.

**Nên:** “Khi có snapshot hợp lệ và hệ thống tạo lại scene với state đó, app khôi phục đúng route; khi không có snapshot, app về root mà không mất dữ liệu ghi chú.”

**Không nên:** “Chỉ cần test `SceneRouteCodec.encode/decode` là xong state restoration.” Codec pass chưa thử owner scene, deep links, quyền và lifecycle thật.

**Nên:** kết hợp pure unit tests, UI tests, multiple windows, repository tests và thiết bị thật theo rủi ro sản phẩm.

### 19.4. Quan sát lỗi trên thiết bị

Khi chẩn đoán app quay sai màn hình, log ở mức an toàn:

```text
sceneCorrelationID (runtime) | routeKind | routeDepth
event=restoreAttempt | result=valid/invalid/versionMismatch
event=externalLink | result=accepted/rejected
event=accountSwitch | sessionEpoch changed
event=routeChange | source=user/deepLink/restoration
event=noteLoad | result=available/notFound/offline/forbidden
```

Đừng log title, bodyText, raw token, search query nhạy cảm hoặc toàn bộ `@SceneStorage` blob. `sceneCorrelationID` chỉ dùng chẩn đoán trong phạm vi phù hợp, không là danh tính người dùng. Thứ tự event nên được ghi cùng timestamp/request generation để phân biệt **restore → deep link** với **deep link → stale restore**.

## 20. Tình huống tích hợp: phục hồi hai scene mà không mất bản nháp

### 20.1. Dữ kiện thực hành giả định

Một đội triển khai ứng dụng Sổ tay hiện trường cho iPhone/iPad bằng SwiftUI, dùng Core Data hoặc SwiftData theo minimum iOS của sản phẩm:

- **Scene A:** danh sách → `NOTE-101` → editor; trong DB đã có draft **revision 4**.
- **Scene B:** danh sách → `NOTE-205`; đang lọc danh sách theo “Đã ghim”.
- Snapshot SceneStorage của A có hai routes; snapshot của B có một route và `selectedTab="pinned"`.
- Một deep link tới `NOTE-300` được mở vào Scene B sau khi B được tạo lại.
- Trong lúc A ở background, backend đánh dấu NOTE-101 **đã bị xóa**; repository nhận kết luận sau khi đồng bộ.
- Người dùng đổi từ account `TEAM-A` sang `TEAM-B`; TEAM-B không có quyền xem NOTE-205.
- Hệ điều hành có thể khôi phục scene state hoặc tạo scene với state rỗng; ứng dụng phải xử lý cả hai.

Đây là **dữ kiện minh họa**. Tên note, revisions và account labels chỉ dùng trong bài, không đại diện dữ liệu người thật hoặc một API cố định.

### 20.2. Diễn tiến mong đợi

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Scene A
    participant B as Scene B
    participant DB as NoteRepository / DB
    participant S as Backend
    U->>A: Mở NOTE-101 và chỉnh sửa
    A->>DB: Save draft revision 4
    DB-->>A: Local commit OK
    A->>A: Path [note 101, edit 101] -> SceneStorage A
    U->>B: Mở NOTE-205, filter pinned
    B->>B: SceneStorage B [note 205] + filter
    U->>B: Mở deep link NOTE-300 khi scene tái tạo
    B->>B: Ưu tiên deep link -> [note 300]
    S-->>DB: NOTE-101 bị xóa/không còn quyền
    DB-->>A: Note không còn khả dụng
    A-->>U: Fallback, không hiển thị nội dung sai
    U->>B: Chuyển account TEAM-A -> TEAM-B
    B->>DB: Revalidate note/account scope
    DB-->>B: Không có quyền dữ liệu tài khoản cũ
    B-->>U: Không hiện NOTE-205 của TEAM-A
```

**Bốn bất biến:**

1. **Scene A và B không có cùng path** chỉ vì chúng chung ứng dụng.
2. **Deep link có chủ ý thắng snapshot cũ** của scene nhận link.
3. **Nội dung editor đã commit trong DB** không phụ thuộc vào SceneStorage; khi route invalid, draft vẫn theo retention policy.
4. **Quyền hiện hành thắng path đã lưu**, không tái hiển thị note của tài khoản trước.

### 20.3. Thiết kế state tối thiểu

```text
Per scene:
  navigationPath: [NotebookRoute]
  selectedTab: all | pinned
  selectedNoteID: UUID?  (nếu dùng NavigationSplitView)
  pendingExternalRoute: NotebookRoute? (ngắn hạn)
  restorationInitialized: Bool

App/repository:
  activeAccount + sessionEpoch
  Note(id, title, body, localRevision)
  Draft(id, content, savedAt)
  Outbox(operationID, noteID, status)
  NotePermission / tombstone
```

Những giá trị per-scene có thể được giữ trong `@State`/`@SceneStorage` nếu nhỏ; các bản ghi repository cần persistence thật. `pendingExternalRoute` có thể giữ trong RAM cho một event, không cần biến thành app preference bền.

### 20.4. Những bug dễ lọt qua code review

| Bug | Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm |
| --- | --- | --- | --- |
| Cả hai scene cùng mở NOTE-101 sau khi A điều hướng. | Scene B tự nhảy màn hình. | Global path singleton. | Hai window UI test. |
| Deep link NOTE-300 bị replace thành NOTE-205. | Mở link xong lại hiện ghi chú cũ. | Async restore chạy muộn. | Test hai thứ tự onAppear/onOpenURL. |
| Scene A mở editor nhưng text mới mất. | Path đúng, nội dung quay về bản cũ. | Chỉ lưu UI state, không commit draft. | DB save/restart test. |
| Note bị xóa nhưng editor crash. | Force unwrap model không còn. | Route không validate ID/tồn tại. | Fake repository notFound. |
| TEAM-B thấy NOTE-205 của TEAM-A. | Rò dữ liệu sau account switch. | Khôi phục path mà bỏ auth scope. | Security/account test. |
| Pop ở scene B làm A mất màn hình. | Back stack đồng bộ sai. | Shared navigation coordinator. | Multi-scene test. |
| Không restore sau force quit thì app xoá draft. | Mất dữ liệu nghiệp vụ. | Dùng SceneStorage thay local DB. | Device/process tests. |

### 20.5. Tiêu chí nghiệm thu

| ID | Kết quả cần đạt | Bằng chứng |
| --- | --- | --- |
| SCN-01 | Mỗi scene độc lập về route và filter. | Thử mở hai cửa sổ cạnh nhau. |
| SCN-02 | Restore route nhỏ bằng codec v1. | XCTest encode/decode và bounds. |
| SCN-03 | Invalid snapshot → root, không mất note. | Fault injection + DB read. |
| SCN-04 | Deep link đúng scene thắng route đã lưu. | Test event ordering. |
| SCN-05 | Note deleted/forbidden có fallback an toàn. | Repository fake + integration. |
| SCN-06 | Draft revision 4 vẫn nằm trong DB sau restart. | File-backed persistence test. |
| SCN-07 | Account switch không rò NOTE-205. | Auth scope/UI test. |
| SCN-08 | UI vẫn dùng được nếu OS không restore scene. | Fresh launch fallback. |
| SCN-09 | iPad compact/regular giữ selection/path nhất quán. | Rotate/Stage Manager tests. |
| SCN-10 | Android bản sổ tay dùng saved state nhỏ và Room cho note. | Android parity test theo framework. |
| SCN-11 | Accessibility đủ nhãn/đường quay lại. | VoiceOver/TalkBack. |
| SCN-12 | Bản Release không khác sai về scene/lifecycle và privacy. | Device E2E. |

## 21. Bài tập thực hành

**Đề bài:** Tạo một nguyên mẫu sổ tay SwiftUI chạy trên **iOS 16+** với `NavigationStack` và khả năng mở nhiều window trên iPad theo cấu hình thiết bị. Dữ liệu note phải có storage/repository riêng; route chỉ chứa ID. Có thể làm phiên bản Android đối chiếu bằng Navigation Compose nhưng không dùng API iOS bên Android.

### 21.1. Yêu cầu chức năng

- Danh sách 30 ghi chú mẫu, mỗi ghi chú có **UUID ổn định** và title/body khác nhau.
- Route gồm `.note(id:)`, `.edit(id:)`, `.attachments(noteID:)`.
- Một scene A có thể mở note 1 → edit; scene B mở note 2 mà không làm thay đổi A.
- App cố gắng lưu một snapshot path theo scene bằng `@SceneStorage`; giới hạn **tối đa 12 route và 4.096 bytes** theo policy bài tập.
- Có sidebar filter `all/pinned` độc lập cho mỗi scene.
- Người dùng có thể mở URL custom scheme dạng `notebook://note/<UUID>`; deep link phải ưu tiên so với saved path.
- Editor lưu draft qua repository/DB, không lưu nguyên body vào SceneStorage.
- Khi ghi chú bị xóa hoặc user không có quyền, hiển thị fallback có thể sử dụng.

### 21.2. Nhiệm vụ triển khai

1. Vẽ sơ đồ phạm vi sở hữu: App, WindowGroup scene, NotebookSceneRoot, NavigationStack, NoteRepository và SyncEngine.
2. Tạo `NotebookRoute: Hashable, Codable`; giải thích tại sao chỉ giữ ID và route kind.
3. Viết `SceneRouteSnapshot(formatVersion:routes:)` và codec có giới hạn depth/bytes, fallback root cho dữ liệu hỏng.
4. Viết root `NavigationStack(path: $path)`, gắn `@SceneStorage` trong root và dùng `onChange` để lưu path mới.
5. Dùng cờ `hasInitialized` hoặc coordinator tương đương để không ghi đè snapshot khi root lần đầu được dựng.
6. Hỗ trợ `onOpenURL`; parse URL an toàn, test hai thứ tự deep link đến trước/sau restore.
7. Định nghĩa loading/notFound/forbidden/offline cho màn hình detail; không force unwrap note từ DB.
8. Tạo editor autosave vào repository và xác minh bản draft sống sau process restart; đừng chỉ lưu ở `@State`.
9. Thử hai scene trên iPad. Ghi rõ một lỗi sẽ xảy ra nếu thay `@State path` bằng singleton dùng chung.
10. Nếu có `NavigationSplitView`, lưu selected note/filter riêng với detail path và thử chuyển compact/regular.
11. Viết ít nhất **12 unit/UI tests**: empty path, malformed blob, version mismatch, oversized path, deep-link precedence, deleted note, account switch, stale callback, multi-scene và data durability.
12. Viết một **ADR ngắn** giải thích khi nào dùng typed `[Route]` và khi nào chọn `NavigationPath`.

### 21.3. Câu hỏi tự kiểm tra

1. Tại sao `@AppStorage("currentNote")` không phù hợp để khôi phục hai cửa sổ iPad?
2. Nếu `@SceneStorage` giải mã lỗi, có được xóa database ghi chú cho “đồng bộ lại” không?
3. Có thể lưu một `NSManagedObject` hoặc cả `UIImage` vào route không, và vì sao?
4. Khi NOTE-101 bị xóa trong lúc scene A đang ở editor, UI nên làm gì?
5. Khi deep link NOTE-205 đến sau khi restore NOTE-101, path nào nên thắng?
6. Nếu người dùng chỉnh body rồi OS kill process trước khi Repository save, restore path có cứu được body không?
7. Khi account A logout, account B login, có thể tin route cũ vì UUID vẫn hợp lệ không?
8. Bài toán Android tương đương SceneStorage ở mức mục đích là gì, và giới hạn của SavedStateHandle?

### 21.4. Gợi ý tự đối chiếu

- Mỗi scene có own root view, `@State path` và `@SceneStorage`; repository dùng chung dữ liệu theo transaction.
- Typed enum route + small versioned snapshot giúp migration có kiểm soát; `NavigationPath` có thể serialize qua `codable` **chỉ khi các phần tử phù hợp**.
- SceneStorage là **best effort UI restoration**, không phải database, auth storage hoặc nơi lưu bản nháp.
- Deep link mới có chủ ý và quyền hiện hành luôn thắng snapshot cũ.
- Khi note không tồn tại, có fallback; khi chưa tải được/offline, không coi là chắc chắn deleted.
- UI navigation ID phải ổn định qua sort, local edits và sync. Không dùng index/title làm ID.
- Editor phải autosave/explicit save với DB commit; route restore không chứng minh dữ liệu đã lưu.
- Test codec bằng XCTest, test đa scene bằng UI/device và test dữ liệu bằng file-backed database.

## 22. Checklist trước khi phát hành

### 22.1. Checklist triển khai

- [ ] Dự án xác định minimum iOS; chỉ dùng `NavigationStack` trực tiếp khi hỗ trợ iOS 16+.
- [ ] Root mỗi `WindowGroup` instance sở hữu riêng `@State` navigation path.
- [ ] Không có singleton global `path` khiến các scene điều hướng cùng nhau ngoài ý muốn.
- [ ] Route biểu diễn **kind + stable business ID**, không chứa `NSManagedObject`/`@Model` mutable, body text hoặc file ảnh.
- [ ] `NavigationStack(path:)` và `navigationDestination(for:)` dùng đúng kiểu, không double-push.
- [ ] Đã lựa chọn typed `[NotebookRoute]` hoặc `NavigationPath` dựa trên nhu cầu, có kế hoạch serialization phù hợp.
- [ ] Codec chỉ lưu snapshot nhỏ, có version, giới hạn bytes/depth và fallback cho dữ liệu sai.
- [ ] `@SceneStorage` chỉ giữ path/filter/tab/selection nhỏ; không có token, note body hoặc ảnh.
- [ ] `restoreOnce`/khởi tạo bảo vệ không ghi đè saved path bằng mảng rỗng mới tạo.
- [ ] Deep link parser có scheme/host/ID validation; external intent thắng restore cũ.
- [ ] Đường dẫn được phục hồi không bỏ qua authentication, tenant permission hoặc note availability.
- [ ] Note deleted/notFound/forbidden/loading/offline được phân biệt; không crash do force unwrap.
- [ ] Đổi tài khoản/logout làm invalid hoặc revalidate snapshot; không hiển thị note của account khác.
- [ ] Kết quả load bất đồng bộ của route cũ không tự gán path sau khi user đã chuyển route.
- [ ] iPad `NavigationSplitView` có selection/detailPath riêng, thử compact/regular và nhiều cửa sổ.
- [ ] UIKit/SwiftUI integration có đúng một navigation owner, không push ở cả UINavigationController và NavigationStack.
- [ ] Ghi chú, draft và outbox lưu bằng SwiftData/Core Data/SQLite/files với transaction và account scoping rõ.
- [ ] UI chỉ báo **đã lưu** sau local commit; không phụ thuộc `onDisappear` duy nhất.
- [ ] Khi không có SceneStorage snapshot, app mở root an toàn và dữ liệu đã lưu vẫn còn.
- [ ] Không hứa khôi phục mọi scene sau mọi kiểu force quit/termination của OS.
- [ ] App switcher/snapshot không làm lộ nội dung nhạy cảm theo policy.
- [ ] Test route encode/decode, version mismatch, corrupt blob, limit và empty-state bằng XCTest.
- [ ] Có UI test hai scene độc lập, deep link precedence, note đã xóa, callback muộn và account switch.
- [ ] Đã thử database save failure, process restart, offline pending edits và sync ACK độc lập UI.
- [ ] Android dùng Navigation Compose/SavedStateHandle/rememberSaveable cho UI nhỏ; Room hoặc storage khác cho note data.
- [ ] Bản Release đã được kiểm thử trên iPhone và iPad phù hợp với cấu hình đa cửa sổ.
- [ ] Có VoiceOver/TalkBack, Dynamic Type và thông báo fallback/back navigation rõ ràng.

### 22.2. Tài liệu kỹ thuật để đối chiếu với SDK đang dùng

Đường dẫn tài liệu tham khảo chính thức; API signatures và hành vi theo bản hệ điều hành/toolchain có thể thay đổi, nên kiểm tài liệu đúng deployment target của dự án:

- [Apple Developer — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack)
- [Apple Developer — NavigationPath](https://developer.apple.com/documentation/swiftui/navigationpath)
- [Apple Developer — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage)
- [Apple Developer — NavigationSplitView](https://developer.apple.com/documentation/swiftui/navigationsplitview)
- [Apple Developer — ScenePhase](https://developer.apple.com/documentation/swiftui/scenephase)
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata)
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate)

**Ghi nhớ:** **NavigationStack path là vị trí điều hướng của một scene, không phải nội dung sổ tay**. Hãy lưu route ID nhỏ với `@SceneStorage` như một phương án phục hồi UX có điều kiện; giữ note, bản nháp và đồng bộ offline trong repository/database; bảo đảm deep link và quyền truy cập thắng snapshot cũ; kiểm kỹ iPad nhiều cửa sổ, lifecycle, route migration và callback bất đồng bộ. **Khi scene không khôi phục được, điều hướng có thể trở về danh sách — nhưng dữ liệu ghi chú đã được lưu bền thì không được mất.**




