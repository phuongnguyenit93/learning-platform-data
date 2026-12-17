# Lựa chọn Core Data, SwiftData hoặc SQLite theo yêu cầu iOS

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Core Data**, **SwiftData** và **SQLite** về mức trừu tượng, mô hình dữ liệu, API, cách truy vấn, migration và trách nhiệm của lập trình viên; biết rằng chúng **không phải ba loại cơ sở dữ liệu ngang hàng**.
2. Thu thập yêu cầu iOS thực tế: **deployment target**, UIKit/SwiftUI, số lượng bản ghi, quan hệ, truy vấn phức tạp, import nền, dữ liệu offline, chia sẻ đa cửa sổ, bảo mật và khả năng bảo trì qua nhiều bản phát hành.
3. Chọn công nghệ theo **ràng buộc bắt buộc** trước khi chấm điểm các lợi ích phụ: SwiftData được giới thiệu từ **iOS 17**; Core Data hỗ trợ những hệ thống cũ hơn; SQLite cung cấp API SQL trực tiếp với nhiều công việc phải tự thiết kế.
4. Viết và đọc được ví dụ **SwiftData `@Model`/`ModelContainer`/`ModelContext`/`@Query`**, **Core Data `NSPersistentContainer`/`NSManagedObjectContext`**, và **SQLite `sqlite3_prepare_v2`/bind/step/finalize**.
5. Thiết kế một **Repository** che lựa chọn storage khỏi UI, hỗ trợ giao dịch, luồng dữ liệu ổn định, concurrency, thông báo lỗi và test bằng in-memory store.
6. Phân biệt **lưu trên thiết bị** với **đồng bộ CloudKit hoặc backend riêng**; dùng outbox/idempotency/revision để không mất bản nháp khi mạng chập chờn.
7. Lập kế hoạch **schema migration, backup/restore, file attachment, bảo vệ dữ liệu, performance và thử nghiệm trên thiết bị** trước khi chốt phương án.

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS thường nhận dữ liệu từ API, lưu phiếu offline, sử dụng camera và chạy đồng bộ nền. Trên iOS, việc chọn Core Data, SwiftData hay SQLite tác động trực tiếp đến giao diện SwiftUI/UIKit, cách giữ dữ liệu qua process death, quyền sở hữu context, mô hình migration và rủi ro mất dữ liệu người dùng. Bài này giới hạn ở **quyết định lưu trữ cục bộ trên iOS**; khi cần làm cùng Android, hãy giữ contract Repository và mô hình dữ liệu nghiệp vụ độc lập nền tảng thay vì cố tái sử dụng lớp `@Model` Swift trên Android.

**Nguyên tắc:** *Không chọn theo tên công nghệ mới, không chọn chỉ vì "bên dưới đều dùng SQLite".* Hãy chọn theo **yêu cầu hệ điều hành, mức kiểm soát SQL, công cụ quan sát thay đổi, quản lý quan hệ, migration, nhân lực và chính sách dữ liệu**. Một quyết định tốt phải có kế hoạch nâng cấp và kiểm thử, không chỉ chạy được bản demo CRUD.

## 1. Ba lựa chọn không nằm cùng một tầng trừu tượng

### 1.1. Core Data là framework quản lý object graph và persistence

**Core Data** của Apple mô hình hóa entity/attribute/relationship, quản lý vòng đời các **managed objects**, theo dõi thay đổi qua `NSManagedObjectContext`, hỗ trợ undo, fetch, migration, và nhiều kiểu persistent store. Cấu hình phổ biến dùng **SQLite-backed persistent store**, nhưng **tệp SQLite này không phải schema SQL do ứng dụng tự định nghĩa và nên tùy tiện truy vấn**.

Vì vậy, nói “Core Data = SQLite wrapper đơn giản” là thiếu chính xác: Core Data sở hữu **object graph, identity, faulting, validation, change tracking, merge policies và migration metadata**, không chỉ thực thi câu SQL.

### 1.2. SwiftData là framework persistence dùng cú pháp Swift hiện đại

**SwiftData** được Apple giới thiệu từ **iOS 17**. Nó cho phép khai báo model bằng macro `@Model`, cung cấp `ModelContainer`, `ModelContext`, truy vấn tích hợp SwiftUI bằng `@Query`, và migration theo schema. SwiftData dùng hạ tầng persistence của Apple; nó **không biến mọi tính năng Core Data thành cùng một API 1:1**.

Một dự án SwiftUI mới chỉ hỗ trợ iOS 17+ với mô hình quan hệ vừa phải có thể tận dụng cú pháp thuận tiện. Nhưng nếu app có nhiều năm dữ liệu Core Data, target iOS cũ hoặc cần tính năng/độ kiểm soát chưa được SwiftData đáp ứng trong phiên bản SDK đang hỗ trợ, **không nên chuyển chỉ để đổi cú pháp**.

### 1.3. SQLite là database engine quan hệ và API SQL

**SQLite** là động cơ SQL nhúng chạy trong tiến trình. Khi app dùng `SQLite3` trực tiếp hoặc thư viện như GRDB, lập trình viên chủ động thiết kế **tables, indexes, constraints, SQL queries, transactions, migration và cách quan sát thay đổi**.

SQLite cho phép truy vấn SQL cụ thể, nhiều dạng join, aggregate, full-text search nếu bản build hỗ trợ và truy vấn tối ưu bằng index. Đổi lại, app phải sở hữu mapping từ row sang model, quyền truy cập connection, lỗi SQL, cập nhật schema và sự liên kết với UI. Một thư viện SQLite cấp cao có thể giảm nhiều công việc nhưng không đổi bản chất ownership.

### 1.4. Sơ đồ tầng kiến trúc

```mermaid
flowchart TB
    UI["SwiftUI hoặc UIKit"] --> DOMAIN["Use case / Repository protocol"]
    DOMAIN --> CHOICE{"Storage implementation"}
    CHOICE --> SD["SwiftData: @Model, ModelContext"]
    CHOICE --> CD["Core Data: NSManagedObjectContext"]
    CHOICE --> SQL["SQLite: SQL + prepared statements"]
    SD --> P["Apple persistence stack / store"]
    CD --> P
    P --> DB["Thông thường: SQLite-backed store"]
    SQL --> APPDB["Schema SQLite do app sở hữu"]
    DOMAIN --> SYNC["Sync engine + outbox + API"]
    SYNC --> SERVER["Backend/Cloud theo hợp đồng"]
```

Sơ đồ chỉ **quan hệ khái niệm**, không hàm ý SwiftData và Core Data luôn dùng được chung một file hoặc đổi implementation mà không cần migration. **Không sửa trực tiếp các bảng SQLite nội bộ của Core Data/SwiftData** để thêm cột hoặc can thiệp giao dịch: framework sở hữu cấu trúc đó.

## 2. Những câu hỏi cần trả lời trước khi chọn

Một bảng tiêu chí nên phân biệt **bắt buộc** và **ưu tiên**. Nếu một lựa chọn không thỏa deployment target, nó bị loại, dù tổng điểm ưu tiên có cao.

| Câu hỏi | Vì sao quan trọng | Dấu hiệu nên xem xét |
| --- | --- | --- |
| **App hỗ trợ iOS bao nhiêu?** | Framework phải chạy được trên bản OS thấp nhất. | SwiftData bắt đầu từ iOS 17; target cũ cần phương án khác. |
| **Dự án đã có Core Data nhiều năm?** | Dữ liệu người dùng không thể bỏ vì đổi framework. | Giữ Core Data hoặc xây migration có kiểm chứng, không thay một lần theo phong trào. |
| **SwiftUI hay UIKit là UI chủ đạo?** | `@Query` tích hợp SwiftUI tốt; UIKit/Core Data có mô hình quan sát truyền thống. | SwiftUI greenfield thuận SwiftData; UIKit trưởng thành có thể thuận Core Data. |
| **Đồ thị dữ liệu và relationship phức tạp?** | Cần object identity, inverse relationship, delete rules, faulting, migration. | Core Data/SwiftData với mô hình framework, hoặc SQLite nếu domain thích SQL tường minh. |
| **Truy vấn SQL đặc thù?** | Cần join nhiều bảng, aggregate, FTS/CTE/window functions, optimizer. | SQLite/GRDB đáng cân nhắc nếu framework không diễn đạt/truy vết hiệu quả. |
| **Dữ liệu lớn, import nền thường xuyên?** | Memory, queue confinement, batch và số round-trip ảnh hưởng UI. | Benchmark Core Data background contexts, SwiftData model actors, SQLite prepared/batched SQL. |
| **Migration trải nhiều bản Release?** | Người dùng giữ store qua hàng năm; migration phải test trên bản thật. | Ưu tiên lựa chọn đội hiểu và kiểm soát được migration. |
| **Có CloudKit/iCloud?** | API Apple có tích hợp khác với REST doanh nghiệp. | Core Data + `NSPersistentCloudKitContainer`; SwiftData có tích hợp CloudKit khi đủ capability/schema. |
| **Đồng bộ server riêng?** | Không framework nào tự đảm bảo business sync với REST backend. | Cần outbox, versioning, conflict resolution, auth và idempotency ở mọi lựa chọn. |
| **Có extension/App Group?** | Nhiều tiến trình truy cập cùng tệp cần coordination, entitlements. | Đánh giá store location, locking, process safety và extension lifecycle. |
| **Dữ liệu nhạy cảm/ảnh lớn?** | Disk encryption, Keychain, file protection, backup. | Cần chính sách bảo mật và file storage độc lập framework. |
| **Đội ngũ biết công nghệ nào?** | Khả năng debug và nâng cấp quan trọng hơn vài dòng code tiết kiệm. | Xem độ tin cậy của tooling, documentation và kỹ năng vận hành. |

**Ví dụ:** sản phẩm bắt buộc chạy từ iOS 16 sẽ không thể chọn **SwiftData làm tầng persistence duy nhất chạy trực tiếp trên mọi thiết bị**. Có thể sử dụng Core Data/SQLite hoặc tách implementation theo OS bằng repository nếu đủ nguồn lực, nhưng duy trì hai cơ sở code cho cùng dữ liệu thường tăng đáng kể rủi ro migration.

## 3. Ma trận so sánh theo yêu cầu iOS

| Tiêu chí | SwiftData | Core Data | SQLite trực tiếp / qua thư viện |
| --- | --- | --- | --- |
| **Deployment target iOS** | iOS 17+ cho API SwiftData nền tảng. | Hỗ trợ các đời iOS trước iOS 17. | SQLite có sẵn lâu dài trên iOS, API/thư viện bọc phải kiểm tra availability riêng. |
| **Mô hình hóa** | Swift class `@Model`, macro/Swift-native. | `NSManagedObject` và model/schema `.xcdatamodeld` hoặc định nghĩa tương đương. | Rows/tables/SQL, app mapping sang DTO/domain model. |
| **UI integration** | `@Query`/`ModelContext` thuận SwiftUI. | `NSFetchedResultsController`, `@FetchRequest`, notifications/observers. | Chủ động quan sát query hoặc dùng thư viện cung cấp fetched observation. |
| **Kiểm soát SQL** | Framework định hướng model/query API; SQL nâng cao hạn chế so với SQL trực tiếp. | Framework xây fetch; có batch operations và SQL backing nhưng không sở hữu SQL store schema. | Cao: SQL và index/constraint do app kiểm soát. |
| **Quan hệ** | Relationship macro/model graph theo API hỗ trợ. | Đầy đủ managed relationships, faulting, inverse/delete rules. | Foreign keys, joins; app tự quản object graph và loading. |
| **Migration** | Lightweight/automatic khi hỗ trợ; `VersionedSchema`/`SchemaMigrationPlan` khi cần. | Lightweight migration, model versions/mapping/transform có kế hoạch. | Migration SQL do app/library quản lý, tường minh và kiểm thử từ schema cũ. |
| **Concurrency** | Context/actor isolation; `@ModelActor` có thể giúp thao tác ở actor riêng. | Main/private queue contexts, `perform`, object IDs để chuyển queue. | Connection/transaction locking; nên cô lập trong serial actor/queue, WAL cho read/write concurrency theo giới hạn. |
| **Undo/change tracking** | Framework track model changes; xem giới hạn API cụ thể. | Hỗ trợ undo manager/change tracking mạnh. | App/library tự cung cấp event/change observation, undo nếu cần. |
| **CloudKit** | Có tích hợp CloudKit với capabilities và schema hợp lệ. | `NSPersistentCloudKitContainer` cho mirroring CloudKit. | Không tự động CloudKit; tự xây sync hoặc chọn thư viện/protocol. |
| **Cross-platform SQL schema** | Không dùng chung `@Model` ở Android. | Không dùng chung `NSManagedObject` ở Android. | Có thể chia sẻ thiết kế SQL/contract với Android, **không có nghĩa chia sẻ binary DB an toàn hoặc code thực thi**. |
| **Công sức ban đầu** | Thường thấp cho app SwiftUI đơn giản. | Cao hơn do managed object stack/model setup. | Cao nếu raw C API; giảm nếu dùng thư viện đã đánh giá. |
| **Khả năng tùy biến** | Tốt trong phạm vi API, khó khi cần SQL đặc thù. | Nhiều cơ chế enterprise/mature, vẫn do framework kiểm soát store. | Rất cao nhưng trách nhiệm vận hành cũng lớn. |

**Đừng chọn theo một cột đơn lẻ.** “Nhanh hơn” không phải thuộc tính tuyệt đối của SQLite, Core Data hay SwiftData: với cùng data và UI, thiết kế index, faulting, batch size, query và cách dùng thread quan trọng hơn nhãn framework. Luôn benchmark trên **cùng thiết bị, cùng tập dữ liệu, cùng thao tác**.

## 4. Một quy trình chọn có thể giải thích với đội ngũ

### 4.1. Bước 1 — lọc những ràng buộc không thương lượng

- Nếu phải hỗ trợ **iOS 16 hoặc cũ hơn**, loại phương án SwiftData-only ở runtime đó.
- Nếu app đã có dữ liệu Core Data của người dùng, không thay framework trước khi **đọc/migrate một bản store thực** thành công.
- Nếu phải chạy **SQL tùy biến, query optimizer và FTS** nằm ngoài khả năng abstractions, đánh giá SQLite/GRDB với proof-of-concept.
- Nếu phải dùng một API sync của Apple, kiểm tra **khả năng cấu hình và các ràng buộc schema CloudKit thực** chứ không mặc định “framework nào cũng auto sync với server doanh nghiệp”.

### 4.2. Bước 2 — đánh giá các ưu tiên có thể bù trừ

Nhóm chấm các mức **Thấp / Trung bình / Cao** cho tính phù hợp, không cố tạo công thức điểm giả chính xác:

| Tiêu chí ưu tiên | SwiftData | Core Data | SQLite |
| --- | --- | --- | --- |
| Tốc độ tạo CRUD SwiftUI mới | Cao | Trung bình | Thấp nếu tự bọc SQL. |
| Khả năng giữ hệ thống Core Data đang hoạt động | Trung bình, cần đánh giá migration | Cao | Thấp, yêu cầu chuyển schema. |
| Kiểm soát truy vấn SQL doanh nghiệp cụ thể | Thấp–Trung bình | Trung bình | Cao. |
| Công cụ quản lý object graph và undo | Trung bình–Cao theo API | Cao | Tùy code/thư viện của app. |
| Rủi ro maintain khi team có 8 năm Core Data | Trung bình | Thấp hơn do năng lực sẵn có | Cao nếu team ít SQL. |

Đây là **mức đánh giá giả định** để dạy ra quyết định, không phải benchmark của Apple. Mỗi đội phải thay mức phù hợp theo phiên bản, người phát triển, thử nghiệm và ràng buộc pháp lý.

### 4.3. Bước 3 — làm PoC có thể đo và rollback

Thay vì viết 3 bản ứng dụng hoàn chỉnh, chọn một **vertical slice** đại diện:

1. Lưu một phiếu với **20 dòng hàng, 2 ảnh** (ảnh là file riêng).
2. Hiển thị list 10.000 phiếu có sort/filter trên các trường hay dùng.
3. Import 5.000 bản ghi từ API ở background, giữ UI cuộn được.
4. Thêm operation vào outbox cùng transaction với phiếu.
5. Thử migration từ store schema v1 → v2 mà không mất phiếu.
6. Đo launch/read/write memory/time và thử app bị kill giữa commit/migration.

Các con số là **dữ liệu bài thử giả định**. Chọn giá trị phù hợp dự đoán tăng trưởng sản phẩm, không biến chúng thành yêu cầu mặc định cho mọi app.

### 4.4. Bước 4 — ghi ADR (Architecture Decision Record)

ADR tối thiểu gồm: **bối cảnh**, **ràng buộc**, **các lựa chọn đã so**, **quyết định**, **tại sao**, **rủi ro**, **kế hoạch migration/backup**, **khi nào đánh giá lại**. Ví dụ:

> Quyết định: giữ Core Data cho phiên bản kế tiếp vì hỗ trợ iOS 16, dữ liệu hiện hữu và nhóm có sẵn migration test. Đánh giá SwiftData khi giảm minimum OS và có kế hoạch thử chuyển model an toàn. Outbox REST tiếp tục thuộc Repository, không tự dùng CloudKit.

Đây là một **quyết định minh họa**, không phải khuyến nghị bắt buộc cho mọi sản phẩm.

## 5. Thiết kế domain và Repository trước khi chọn persistence

### 5.1. Đừng gắn cả app vào một `@Model` hoặc `NSManagedObject`

Trong một ứng dụng kiểm kê, UI/use case có thể làm việc với immutable DTO/domain snapshots:

```swift
import Foundation

struct InventoryDocumentSnapshot: Sendable, Equatable, Identifiable {
    let id: UUID
    let warehouseID: String
    let status: String
    let revision: Int
    let updatedAt: Date
}

struct PendingOperationSnapshot: Sendable, Equatable {
    let operationID: UUID
    let documentID: UUID
    let expectedRevision: Int
    let kind: String
}

protocol InventoryStore: Sendable {
    func loadRecent(limit: Int) async throws
        -> [InventoryDocumentSnapshot]

    func saveDraftAndQueueOperation(
        document: InventoryDocumentSnapshot,
        operation: PendingOperationSnapshot
    ) async throws
}
```

Mã trên chỉ định nghĩa **hợp đồng logic**. Implementation Core Data/SwiftData/SQLite phải thực hiện **một giao dịch** (hoặc quy trình bền tương đương) bảo đảm bản nháp và outbox không bị lệch. `Sendable` thuận lợi để chuyển giá trị immutable qua actor/queue; **không** trả thẳng một `NSManagedObject` hoặc `@Model` mutable từ actor nền qua UI rồi dùng tùy ý.

### 5.2. Vì sao tách domain giúp chọn công nghệ?

```mermaid
flowchart TD
    UI["SwiftUI / UIKit"] --> USE["Use cases"]
    USE --> REPO["InventoryStore protocol"]
    REPO --> SD["SwiftData adapter"]
    REPO --> CD["Core Data adapter"]
    REPO --> SQ["SQLite adapter"]
    REPO --> SYNC["Outbox + Sync engine"]
    SYNC --> API["REST backend / auth"]
    CD --> FILE["Protected attachment files"]
    SD --> FILE
    SQ --> FILE
```

Đây là **các lựa chọn adapter**, không có nghĩa app cần duy trì đồng thời ba loại store cho cùng một tập dữ liệu. Lợi ích của tách Repository là có thể **test nghiệp vụ độc lập persistence**, mock lỗi disk/transaction, tránh leak model identity tới màn hình và lập kế hoạch migration giữa công nghệ nếu thật sự cần.

### 5.3. Không lạm dụng Repository trừu tượng

Nếu app chỉ là một danh sách ghi chú SwiftUI không có API hay workflow phức tạp, dùng `@Query` và `ModelContext` trực tiếp trong view ở phạm vi nhỏ có thể hợp lý. Repository có giá trị khi có:

- Dữ liệu cần kiểm tra và đồng bộ đa màn hình/scene.
- Nhiều bước nghiệp vụ phải transaction.
- Khả năng đổi implementation/storage, chạy unit test độc lập.
- Quyền truy cập, offline outbox hoặc background tasks.

Không cần tạo một lớp generic CRUD gồm hàng chục protocol nếu bài toán chỉ có một model vài trường. **Tăng trừu tượng khi nó làm rõ ownership và bảo đảm dữ liệu**, không vì mô hình kiến trúc trang trí.

## 6. SwiftData: model, container, context và query

### 6.1. SwiftData thích hợp với kiểu ứng dụng nào?

SwiftData hấp dẫn khi ứng dụng:

- Được triển khai trên **iOS 17+**.
- Sử dụng SwiftUI chủ đạo, màn hình cần tự cập nhật khi model thay đổi.
- Dữ liệu quan hệ và query đáp ứng được phạm vi API đã kiểm thử.
- Đội muốn viết model theo Swift code/macro và chấp nhận học migration/schema rules.
- Có điều kiện chạy test trên đúng minimum OS/SDK và dữ liệu lâu dài.

**Không** vì có `@Model` mà miễn khỏi migration, transaction và kiểm thử lưu trữ. SwiftData vẫn có lỗi load store, disk full, schema mismatch, lifecycle và concurrency.

### 6.2. Ví dụ khai báo một persistent model

```swift
import Foundation
import SwiftData

@Model
final class InventoryDocument {
    var documentID: UUID
    var warehouseID: String
    var status: String
    var revision: Int
    var updatedAt: Date

    init(
        documentID: UUID = UUID(),
        warehouseID: String,
        status: String = "LOCAL_DRAFT",
        revision: Int = 0,
        updatedAt: Date = .now
    ) {
        self.documentID = documentID
        self.warehouseID = warehouseID
        self.status = status
        self.revision = revision
        self.updatedAt = updatedAt
    }
}
```

Mẫu này cố tình dùng `documentID` là **business identity** thay vì đồng nhất nó với internal persistent identifier. Nếu backend dùng UUID/string khác hoặc dữ liệu đến từ tài khoản khác, hãy định nghĩa ID và tenant key theo domain; **không** coi `UUID()` trong init là operation ID của mọi lần retry.

`status` ở đây là `String` cho dễ đọc; trong sản phẩm cần valid states/enum conversion có kiểm thử và forward compatibility. Nếu dùng `@Attribute(.unique)`, cần thử kỹ behavior migration, các xung đột và khả năng tương thích CloudKit; **không lấy uniqueness của local store thay thế server idempotency**.

### 6.3. Gắn model container vào SwiftUI

```swift
import SwiftUI
import SwiftData

@main
struct InventoryExampleApp: App {
    var body: some Scene {
        WindowGroup {
            DocumentsScreen()
        }
        .modelContainer(for: InventoryDocument.self)
    }
}

struct DocumentsScreen: View {
    @Environment(\.modelContext) private var modelContext
    @Query(sort: \InventoryDocument.updatedAt, order: .reverse)
    private var documents: [InventoryDocument]

    var body: some View {
        NavigationStack {
            List(documents) { document in
                VStack(alignment: .leading) {
                    Text(document.warehouseID)
                    Text(document.status)
                }
            }
            .toolbar {
                Button("Thêm bản nháp") {
                    let doc = InventoryDocument(
                        warehouseID: "WH-01"
                    )
                    modelContext.insert(doc)
                    do {
                        try modelContext.save()
                    } catch {
                        // Production: đưa lỗi vào view state/alert,
                        // giữ ý định lưu và không báo "đã lưu".
                    }
                }
            }
        }
    }
}
```

**Các đoạn code trong bài là ví dụ độc lập**, không ghép tất cả `@main` hoặc tên model trùng vào một target. Đoạn trên cố ý minh họa đường ngắn nhất của SwiftUI:

- `.modelContainer(for:)` cung cấp `ModelContainer` và `ModelContext` cho nhánh view; `@Query` dùng context tương ứng.
- `modelContext.insert` đưa model vào context; `save()` yêu cầu lưu thay đổi và có thể ném lỗi.
- ModelContext từ SwiftUI environment gắn với main actor; **không** chạy import/parse 50.000 bản ghi trên đường UI chỉ vì cú pháp ngắn.
- Một ví dụ UI đơn giản chưa giải quyết outbox, khả năng multi-window và lỗi lưu bền; những phần đó thuộc Repository/use case của app thực.

### 6.4. Tìm kiếm có filter/sort và giới hạn

Khi không ở View hoặc cần lấy một snapshot có giới hạn:

```swift
import SwiftData

func fetchLimitedDrafts(
    context: ModelContext,
    warehouseID: String
) throws -> [InventoryDocument] {
    let predicate = #Predicate<InventoryDocument> {
        $0.warehouseID == warehouseID
    }
    var request = FetchDescriptor<InventoryDocument>(
        predicate: predicate,
        sortBy: [SortDescriptor(\.updatedAt, order: .reverse)]
    )
    request.fetchLimit = 100
    return try context.fetch(request)
}
```

Đoạn này **phải chạy trong isolation đúng của ModelContext**. Không gán `context` của SwiftUI vào một detached task rồi gọi fetch bên ngoài context owner. Bộ lọc phải phù hợp semantics predicate của phiên bản SDK; query phức tạp với các closure/runtime functions không phải lúc nào cũng có thể translate thành store query.

### 6.5. Autosave và thời điểm cam kết

SwiftData có cơ chế tự lưu thay đổi trong một số context mặc định, nhưng **không được xem “đã thay property” là “đã commit bền qua kill/process death”**. Với nút **Lưu phiếu**, cần xử lý lỗi lưu tường minh theo transaction và chỉ báo đã lưu khi có bằng chứng commit tương ứng. Tương tự, cần định nghĩa atomicity của một document và outbox operation.

## 7. SwiftData: concurrency, quan hệ và migration

### 7.1. ModelContext có owner, không phải object tự do qua thread

`ModelContext` quản lý model instances và persistence operations. Model context mà SwiftUI cung cấp qua environment gắn với **main actor**. Do đó:

- UI có thể đọc model do `@Query` quản lý trong ngữ cảnh thích hợp.
- Không truyền cùng một `ModelContext` hoặc model mutable qua nhiều `Task.detached` rồi truy cập song song.
- Tác vụ import lớn nên được thiết kế ở **context/actor riêng**, chuyển dữ liệu qua biên bằng ID hoặc immutable `Sendable` DTO.
- Dùng `save()`, bắt lỗi, xác định owner và tránh tạo một ModelContainer mới cho mỗi lần view render.

### 7.2. Ví dụ ModelActor thực hiện ghi có isolation

```swift
import Foundation
import SwiftData

@ModelActor
actor DraftImporter {
    func insertDraft(
        id: UUID,
        warehouseID: String
    ) throws {
        let document = InventoryDocument(
            documentID: id,
            warehouseID: warehouseID
        )
        modelContext.insert(document)
        try modelContext.save()
    }
}

// Một composition root đã tạo, giữ và quản lý ModelContainer.
// let importer = DraftImporter(modelContainer: container)
// try await importer.insertDraft(id: UUID(), warehouseID: "WH-01")
```

`@ModelActor` tạo cấu trúc actor với model executor/context theo cơ chế SwiftData. Ví dụ này cho thấy **isolation của công việc lưu**, không phải bằng chứng rằng mọi lời gọi đương nhiên chạy trên thread nền. Để xử lý khối lượng lớn, cần xem xét **vị trí khởi tạo actor, scheduling và concurrency context**, phân trang/batching và đo thực tế. Đừng trả nguyên `InventoryDocument` từ actor này sang UI nếu model không thỏa ranh giới isolation: trả `InventoryDocumentSnapshot` hoặc định danh bền phù hợp.

### 7.3. Quan hệ không miễn khỏi thiết kế xóa

Khi phiếu có các dòng hàng và ảnh:

- Mô tả quan hệ một-nhiều và inverse nếu API/schema yêu cầu.
- Quy định xóa cha sẽ **cascade**, **nullify**, **deny** hay giữ bản ghi để audit theo nghiệp vụ.
- Nếu ảnh lưu ở filesystem, delete rule trong SwiftData **không tự xóa file** ở đường dẫn ngoài store; cần cleanup có kế hoạch và khả năng phục hồi khi crash.
- Tránh để một bản nháp bị xóa cascade khiến **outbox chưa ACK** cũng biến mất ngoài ý muốn.
- Khi làm CloudKit sync, kiểm lại ràng buộc schema và delete rules, không giả định mọi constraint local đều mirror nguyên xi.

### 7.4. VersionedSchema và SchemaMigrationPlan

SwiftData hỗ trợ migration tự động cho những thay đổi schema nằm trong khả năng của framework. Với thay đổi phức tạp, có thể khai báo các phiên bản qua `VersionedSchema` và mô tả stages bằng `SchemaMigrationPlan`.

Ví dụ lộ trình:

```text
v1:
  InventoryDocument:
    documentID: UUID
    warehouseID: String
    status: String

v2:
  thêm revision: Int và updatedAt: Date
  chuyển trạng thái cũ sang enum/code mới nếu cần

v3:
  tách attachment metadata khỏi document
  thêm outbox operation có idempotency key
```

Không mặc định mọi thay đổi là *lightweight*: đổi kiểu dữ liệu, tách entity, đổi ý nghĩa field, thêm constraint bắt buộc hoặc sửa relationship cần kiểm tra cơ chế migration ở bản SDK và store thực tế. Phải **có dữ liệu cũ để thử nâng cấp**, mở lại sau kill và có kế hoạch fallback khi migration thất bại. `SchemaMigrationPlan` không tự giải quyết việc xóa file ảnh, đổi API backend hoặc điều chỉnh token.

### 7.5. Khi nào SwiftData không phải lựa chọn mặc định?

- Dự án bắt buộc hỗ trợ iOS 16.
- Core Data store hiện hữu có migrations/relationships dài năm và chưa có kế hoạch chuyển đổi rủi ro thấp.
- Khối lượng query đặc thù cần SQL window functions/FTS hoặc giải thích query plan trực tiếp.
- Một module cũ UIKit/Objective-C phụ thuộc sâu `NSManagedObjectContext`, fetched results controller hoặc persistent history.
- Những yêu cầu về batch import, custom migration hay CloudKit schema vượt khả năng API mà phiên bản SwiftData của dự án đã chứng minh qua test.

Trường hợp này không có nghĩa SwiftData “không tốt”; chỉ là **chi phí và rủi ro phù hợp với yêu cầu** phải được xem trước tính mới.

## 8. Core Data: persistent stack, managed object và context

### 8.1. Thành phần quan trọng

| Thành phần | Nhiệm vụ | Bẫy thường gặp |
| --- | --- | --- |
| `NSManagedObjectModel` | Định nghĩa entities, attributes, relationships và phiên bản schema. | Sửa model đã phát hành mà không migration. |
| `NSPersistentContainer` | Đóng gói model/coordinator/contexts và load persistent stores. | Coi init là đã load thành công store. |
| `NSManagedObjectContext` | Thao tác/fetch/save thay đổi với queue confinement. | Dùng một managed object trên queue sai. |
| `NSManagedObject` | Đối tượng persistent thuộc context. | Truyền object trực tiếp qua actor/thread. |
| `NSFetchRequest` | Fetch với predicate, sort, batch, limits. | Fetch toàn bộ bảng khi UI chỉ cần một trang. |
| `NSFetchedResultsController` | Theo dõi thay đổi fetched objects, thường trong UIKit. | Vòng đời delegate và update UI không đồng bộ. |
| `NSPersistentCloudKitContainer` | Core Data store mirroring lên CloudKit theo cấu hình. | Nhầm với sync REST server của doanh nghiệp. |

### 8.2. Khởi tạo Core Data stack an toàn

Giả sử dự án có model file **`InventoryModel.xcdatamodeld`** và generated entity tên `InventoryEntity`.

```swift
import CoreData

final class InventoryCoreDataStack {
    let container: NSPersistentContainer

    init() {
        container = NSPersistentContainer(name: "InventoryModel")
    }

    func load(
        completion: @escaping (Result<Void, Error>) -> Void
    ) {
        container.loadPersistentStores { _, error in
            if let error {
                completion(.failure(error))
                return
            }
            self.container.viewContext.automaticallyMergesChangesFromParent =
                true
            completion(.success(()))
        }
    }
}
```

**Lưu ý:**

- `loadPersistentStores` là bước riêng cần kiểm tra lỗi: disk full, store inaccessible, migration failed, damaged store, quyền file…
- Ứng dụng production nên trình bày lỗi và đường recovery phù hợp; không `fatalError` hay xóa toàn bộ DB của người dùng khi load thất bại.
- `automaticallyMergesChangesFromParent` giúp context UI nhận thay đổi từ các context phù hợp, nhưng **không** tự giải quyết optimistic concurrency/version của backend.
- Đoạn code chỉ là một phần stack; cần khởi tạo/giữ owner cho suốt đời ứng dụng, cấu hình store URL/model version và dependency injection.

### 8.3. Background import vào private queue

```swift
import CoreData
import Foundation

func insertDraftInBackground(
    using container: NSPersistentContainer,
    documentID: UUID,
    warehouseID: String,
    completion: @escaping (Result<NSManagedObjectID, Error>) -> Void
) {
    container.performBackgroundTask { context in
        do {
            // InventoryEntity: NSManagedObject được sinh từ model của app.
            let document = InventoryEntity(context: context)
            document.documentID = documentID
            document.warehouseID = warehouseID
            document.status = "LOCAL_DRAFT"
            document.updatedAt = Date()

            try context.obtainPermanentIDs(for: [document])
            try context.save()
            completion(.success(document.objectID))
        } catch {
            context.rollback()
            completion(.failure(error))
        }
    }
}
```

**Chỉ chạy khi model đã khai báo đúng field/types.** `performBackgroundTask` tạo một **private queue context** và thực thi công việc ở queue phù hợp. `InventoryEntity` không nên bị bắt giữ rồi chuyển sang main thread; đối với phối hợp hai contexts, dùng `NSManagedObjectID` để fetch object ở đúng context hoặc chuyển một immutable DTO. Callback `completion` trong ví dụ có thể xảy ra ở background; caller cần dispatch về main actor khi cập nhật UI.

### 8.4. Dùng perform và NSManagedObjectID

```swift
import CoreData

func lookupOnViewContext(
    id: NSManagedObjectID,
    context: NSManagedObjectContext
) {
    context.perform {
        do {
            let object = try context.existingObject(with: id)
            // Dùng object bên trong queue đúng của context.
            print("Loaded managed object:", object.objectID)
        } catch {
            // Object có thể đã bị xóa hoặc không còn tồn tại.
        }
    }
}
```

Không truyền `NSManagedObject` giữa hai queues để tránh data race và corruption. `NSManagedObjectID` phù hợp hơn để tham chiếu object giữa contexts của cùng store/coordinator, nhưng **không được đồng nhất với business ID cho REST API** hoặc dùng như ID ổn định xuyên mọi lần migrate/export/import.

### 8.5. Undo và relationship: thế mạnh có điều kiện

Core Data hỗ trợ undo/change tracking thông qua context/undo manager và relationship semantics. Điều này hữu ích ở:

- Màn hình chỉnh sửa phức tạp có nút Hoàn tác.
- Dữ liệu quan hệ nhiều cấp, thay đổi cùng một context.
- UIKit forms và fetched results controller đang hoạt động ổn định.

Tuy nhiên, **undo của context không phải rollback một POST đã commit trên server**. Nếu một thao tác bị đồng bộ ra backend, muốn “undo” cần một **operation bù trừ** được backend cho phép và có kiểm tra quyền/revision.

## 9. Core Data: migration, batch và history

### 9.1. Lightweight migration và mapping

Core Data có cơ chế **versioning model** và những migration tương đối đơn giản có thể được thực hiện tự động khi hệ thống xác định được mapping. Khi thay đổi phức tạp, có thể cần mapping model và/hoặc custom migration.

Ví dụ: bản v1 có `quantity: Int32`; bản v2 chuyển nghiệp vụ sang đơn vị `minorUnits: Int64`. Không nên chỉ đổi tên/type trong model rồi mong mọi dữ liệu tự mang đúng **ý nghĩa đơn vị mới**. Migration phải quy đổi từng bản ghi, kiểm overflow và chạy thử với DB cũ thật.

### 9.2. Batch insert/delete và lỗi nghẽn UI

Với 100.000 phiếu, chèn từng managed object vào `viewContext` trong một vòng for trên main thread có thể làm UI giật và tốn RAM. Core Data có background contexts, batching/faulting và APIs batch theo phiên bản OS; phải cân nhắc:

- Kích thước batch và thời gian mỗi transaction.
- Tự động gộp thay đổi vào viewContext và cập nhật UI.
- Các đối tượng đang được giữ tham chiếu khi xóa/batch update.
- Persistence history/merge semantics nếu nhiều writers/extension/cloud.
- Tính toàn vẹn data relationship và outbox.

**Không** coi batch delete trực tiếp như một hành động có tất cả callbacks lifecycle của từng managed object. Một số thao tác batch chạy ở persistent store level và cần xử lý merge/invalidation của object IDs và contexts theo API tương ứng.

### 9.3. Persistent history và nhiều writer

Trong các app có background sync, widget/extension hoặc CloudKit changes, có thể cần persistent history/change tokens để theo dõi thay đổi từ writers khác, đồng bộ lại UI và tránh bỏ sót event. Nhưng **persistent history của Core Data không phải REST outbox**; server doanh nghiệp vẫn cần operation IDs, schema dữ liệu và lịch retry riêng.

### 9.4. Khi nên giữ Core Data

- Có app lâu năm, model/migration/QA hiện hữu đã được kiểm chứng.
- Cần hỗ trợ iOS trước iOS 17.
- UIKit/Objective-C hoặc framework cũ tương tác trực tiếp NSManagedObject.
- Đồ thị dữ liệu có quan hệ/undo phức tạp, cần control của managed context.
- Đội cần CloudKit mirroring qua `NSPersistentCloudKitContainer`, đáp ứng quy tắc schema.

Không nên đổi một hệ thống hoạt động tốt sang SwiftData chỉ để bỏ file `.xcdatamodeld`. Chi phí **chuyển đổi dữ liệu thật** thường lớn hơn khác biệt số dòng code demo.

## 10. SQLite: kiểm soát schema, SQL và transaction

### 10.1. Khi nào SQLite có lợi thế?

SQLite thích hợp nếu cần:

- Bảng và constraints tường minh theo nghiệp vụ.
- Query có JOIN/CTE/aggregate, full-text search, indexes tùy chỉnh.
- Phân tích `EXPLAIN QUERY PLAN` để kiểm chi phí truy vấn.
- Migration SQL được kiểm soát bằng script/transaction.
- Tái sử dụng **ngữ nghĩa database** giữa Android và iOS ở tầng thiết kế, dù code SQLite client không nhất thiết dùng chung.
- Tích hợp một SQLite file/bộ dữ liệu được cung cấp theo hợp đồng rõ ràng, không phải file nội bộ Core Data.

Nếu dùng raw `SQLite3`, phải quản connection, prepared statements, binding, step, finalize, transactions, lỗi, thread safety và UI observation. Một thư viện như **GRDB** có thể giúp Swift code dễ bảo trì hơn, nhưng vẫn cần kiểm phiên bản hỗ trợ, giấy phép, migration và dữ liệu.

### 10.2. Ví dụ schema SQL có ràng buộc

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT NOT NULL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('LOCAL_DRAFT', 'PENDING', 'SYNCED', 'NEEDS_CORRECTION')
    ),
    revision INTEGER NOT NULL CHECK (revision >= 0),
    updated_at_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS outbox (
    operation_id TEXT NOT NULL PRIMARY KEY,
    document_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    expected_revision INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    retry_after_ms INTEGER,
    FOREIGN KEY (document_id) REFERENCES documents(document_id)
);

CREATE INDEX IF NOT EXISTS idx_documents_tenant_time
    ON documents(tenant_id, updated_at_ms DESC);
CREATE INDEX IF NOT EXISTS idx_outbox_status_retry
    ON outbox(status, retry_after_ms);
```

**Lưu ý về mô hình:** tên cột và statuses chỉ là dữ liệu mẫu. `PRAGMA foreign_keys = ON` cần được cấu hình trên mỗi connection thích hợp; không mặc định mọi connection đã bật. Khi app đa tài khoản, khóa `document_id` và access scope cần đảm bảo không trùng/rò giữa tenant; có thể dùng composite key hoặc ID toàn cục theo hợp đồng. Không đưa raw bearer token hay ảnh base64 lớn vào `payload_json`.

### 10.3. Giao dịch atomic lưu phiếu + outbox

```sql
BEGIN IMMEDIATE;

INSERT INTO documents (
    document_id, tenant_id, warehouse_id,
    status, revision, updated_at_ms
) VALUES (?, ?, ?, 'PENDING', ?, ?);

INSERT INTO outbox (
    operation_id, document_id, kind,
    expected_revision, payload_json, status
) VALUES (?, ?, 'CREATE_DOCUMENT', ?, ?, 'PENDING');

COMMIT;
-- Nếu lỗi ở bất cứ bước nào: ROLLBACK thay vì COMMIT.
```

Đây là **pseudocode SQL có placeholders**: ứng dụng phải bind parameters, kiểm `sqlite3_step` cho mỗi statement và chỉ `COMMIT` khi mọi bước hợp lệ. `BEGIN IMMEDIATE` lấy quyền ghi sớm để tránh race khi chọn/claim outbox, nhưng vẫn phải thiết kế concurrency/timeout cẩn thận. Giao dịch SQLite **chỉ bao trùm dữ liệu trong DB**, không tự biến thao tác ghi ảnh vào filesystem thành một transaction chung.

### 10.4. Swift SQLite3: prepared statement với số nguyên

```swift
import Foundation
import SQLite3

enum SQLiteExampleError: Error {
    case open(Int32)
    case prepare(Int32)
    case execute(Int32)
    case schema(Int32)
}

// Chỉ minh họa một connection; production cô lập trong
// actor hoặc serial executor/queue và có lifecycle rõ.
final class SQLiteReceiptExample {
    private var db: OpaquePointer?

    init(path: String) throws {
        var handle: OpaquePointer?
        let code = sqlite3_open_v2(
            path, &handle,
            SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_FULLMUTEX,
            nil
        )
        guard code == SQLITE_OK else {
            if let handle { sqlite3_close(handle) }
            throw SQLiteExampleError.open(code)
        }
        db = handle

        let schema = """
        CREATE TABLE IF NOT EXISTS receipts (
          id INTEGER PRIMARY KEY,
          quantity INTEGER NOT NULL CHECK(quantity >= 0)
        );
        """
        let result = sqlite3_exec(handle, schema, nil, nil, nil)
        guard result == SQLITE_OK else {
            let errorCode = sqlite3_errcode(handle)
            sqlite3_close(handle)
            db = nil
            throw SQLiteExampleError.schema(errorCode)
        }
    }

    func insert(id: Int64, quantity: Int64) throws {
        guard let db else {
            throw SQLiteExampleError.open(SQLITE_MISUSE)
        }
        var statement: OpaquePointer?
        let sql = "INSERT INTO receipts(id, quantity) VALUES (?, ?)"
        let prepared = sqlite3_prepare_v2(db, sql, -1, &statement, nil)
        guard prepared == SQLITE_OK else {
            throw SQLiteExampleError.prepare(prepared)
        }
        defer { sqlite3_finalize(statement) }

        sqlite3_bind_int64(statement, 1, id)
        sqlite3_bind_int64(statement, 2, quantity)
        let step = sqlite3_step(statement)
        guard step == SQLITE_DONE else {
            throw SQLiteExampleError.execute(step)
        }
    }

    deinit {
        if let db { sqlite3_close(db) }
    }
}
```

Đoạn code dùng **chỉ tham số số nguyên**, nên chưa có những vấn đề quản lifetime khi bind C strings hoặc blobs. Trong ứng dụng thật, phải kiểm return codes của mỗi `sqlite3_bind_*`, chọn `SQLITE_TRANSIENT` hoặc lifetime tương đương khi bind text/blob, quản prepared statement và close failure, xử lý `SQLITE_BUSY`/`SQLITE_FULL`/`SQLITE_CONSTRAINT`. Không tự ghép dữ liệu người dùng vào SQL: **luôn dùng placeholders và binding**.

`SQLITE_OPEN_FULLMUTEX` có thể bảo vệ thao tác API SQLite trên connection theo cấu hình, nhưng **không tự biến nhiều bước business read-modify-write thành transaction** và không bảo đảm UI tự theo dõi bảng thay đổi. Với Swift strict concurrency, không gửi class/SQLite pointer mutable qua nhiều actors: giữ connection trong **một owner được tuần tự hóa**.

### 10.5. SQLite là raw engine, không phải hệ thống đồng bộ

SQLite không tự có SwiftUI `@Query` hoặc CloudKit sync. Nếu cần UI cập nhật khi DB thay đổi, tự phát domain change events/observable state, hoặc dùng thư viện có database observation đúng transaction. Nếu cần đồng bộ REST, vẫn phải có Repository/outbox/retry/permissions, như với Core Data và SwiftData.

## 11. SQLite WAL, index, FTS và chi phí thực tế

### 11.1. Write-Ahead Logging (WAL)

SQLite có chế độ **WAL**:

```sql
PRAGMA journal_mode = WAL;
```

WAL cho phép nhiều readers và một writer cùng tiến độ hiệu quả hơn trong nhiều tình huống, nhưng **SQLite vẫn chỉ có một writer tại một thời điểm đối với một WAL database**. Log cần được checkpoint; transaction đọc kéo dài có thể ngăn checkpoint hoàn tất, khiến WAL tăng kích thước. Không nói “bật WAL là hết `database is locked`”.

Khi dùng WAL, database có thể gồm `.sqlite`, `-wal` và `-shm` trong lúc hoạt động. **Không sao chép chỉ file DB khi kết nối đang mở để tạo backup**, vì có thể bỏ sót những thay đổi còn trong WAL. Dùng SQLite backup API hoặc quy trình snapshot/coordinated backup được hỗ trợ.

### 11.2. Index chỉ giúp khi phù hợp query

Giả sử màn hình hay truy vấn:

```sql
SELECT document_id, warehouse_id, status
FROM documents
WHERE tenant_id = ? AND status = 'PENDING'
ORDER BY updated_at_ms DESC
LIMIT 50;
```

Một index hữu ích có thể là `(tenant_id, status, updated_at_ms DESC)` nếu dữ liệu và query phù hợp. Tuy vậy, mỗi index làm chậm ghi và tăng disk footprint. Đánh giá trên dữ liệu đại diện bằng `EXPLAIN QUERY PLAN`; không đặt index trên mọi cột rồi mong tất cả đều nhanh hơn.

### 11.3. Full-text search và query chuyên sâu

Nếu phiếu cần tìm kiếm văn bản dài, SQLite **FTS** (nếu được build/hỗ trợ ở môi trường mục tiêu) có thể hiệu quả hơn `LIKE '%từ khóa%'` trên lượng dữ liệu lớn. Nhưng FTS cần index lifecycle và đồng bộ dữ liệu theo schema. SQL window functions, CTE và custom collation cũng yêu cầu thử với SQLite version của OS/thư viện. Đừng giả định mọi tính năng SQLite upstream đang có đúng phiên bản/hành vi trên minimum iOS mục tiêu.

### 11.4. Những chi phí bị quên khi chọn raw SQLite

- Tạo và duy trì migration SQL với `PRAGMA user_version` hoặc bảng migration.
- Quản connection ownership, busy timeout, retry và transaction.
- Tạo mapping row → domain DTO, validation, enum/Date conversions.
- Thông báo UI khi dữ liệu thay đổi, snapshot consistency và pagination.
- Kiểm quyền file, App Group coordination, backup/mã hóa và cleanup.
- Test SQL injection, bad input, corruption/disk full, DB mở trong nhiều contexts/processes.

Nếu toàn bộ thứ bạn cần là một danh sách ghi chú vài trăm bản ghi, chi phí này có thể lớn hơn lợi ích SQL trực tiếp.

## 12. Migration: điều bắt buộc phải nghĩ từ bản phát hành đầu

### 12.1. Chọn framework không thay thế chiến lược tiến hóa schema

Ứng dụng mobile có thể được nâng cấp trực tiếp từ **v1 lên v5**, không nhất thiết người dùng đi qua v2, v3, v4. Những trạng thái cần cân nhắc:

- Bản cũ lưu `quantity: Int32`, bản mới cần `quantityMinorUnits: Int64`.
- Bản cũ lưu đường dẫn ảnh tuyệt đối, bản mới lưu relative path và metadata.
- Bản cũ không có outbox; bản mới cần operation IDs và `expectedRevision`.
- Bản cũ cho `status="DONE"`, bản mới chia `SYNCED` và `NEEDS_CORRECTION`.
- Cần tách dữ liệu tài khoản A và B để tránh lộ dữ liệu offline sau logout.

Migration phải **bảo toàn dữ liệu có ý nghĩa nghiệp vụ**, không chỉ làm cho lệnh mở DB không lỗi.

### 12.2. Cách làm theo từng công nghệ

| Công nghệ | Công cụ/cơ chế | Công việc vẫn phải tự đảm bảo |
| --- | --- | --- |
| SwiftData | Automatic/lightweight khi được hỗ trợ; `VersionedSchema`, `SchemaMigrationPlan`. | Chuỗi version, transform semantics, quan hệ, migration failures và test dữ liệu cũ. |
| Core Data | Model versions, lightweight migration, mapping/custom migration. | Tương thích old persistent stores, mapping data, lỗi/memory/time, mô hình backup và rollback. |
| SQLite | `PRAGMA user_version`, SQL migrations trong transaction hoặc migration library. | Migrations v1→vN, SQL constraints/index, dữ liệu xấu, hiệu lực foreign keys và crash midway. |

### 12.3. Ví dụ migration SQL v1 → v2

```sql
-- Giả sử schema v1 có bảng documents và CHƯA có source.
-- App phải đọc user_version và chỉ chạy khi đúng phiên bản.
BEGIN IMMEDIATE;

ALTER TABLE documents
    ADD COLUMN source TEXT NOT NULL DEFAULT 'LOCAL';

CREATE INDEX IF NOT EXISTS idx_documents_source
    ON documents(source);

PRAGMA user_version = 2;
COMMIT;
-- Nếu có lỗi: ROLLBACK toàn bộ transaction.
```

Chỉ dùng SQL này trên **schema tiền đề phù hợp**: nếu cột `source` đã tồn tại, `ALTER TABLE` sẽ lỗi; trong production migration driver phải đọc version, kiểm điều kiện và xử lý error paths. Đối với thay đổi phức tạp cần dựng bảng mới/copy dữ liệu/kiểm constraints rồi đổi tên; mỗi migration phải được test với **file v1 thật** và dữ liệu khuyết/ngoại lệ.

### 12.4. Thời điểm migration và UX

Không mở nhiều contexts/extension cùng ghi khi store đang được nâng cấp mà chưa có quy trình coordination. Một luồng có thể là:

```text
App launch
  -> kiểm store path, version và dung lượng trống
  -> khóa luồng ghi theo thiết kế / hiển thị "Đang chuẩn bị dữ liệu"
  -> tạo backup/snapshot an toàn nếu policy yêu cầu
  -> mở store hoặc thực hiện migration được hỗ trợ
  -> kiểm invariant: counts, foreign keys, outbox IDs
  -> cho phép màn hình vào dữ liệu
  -> nếu lỗi: giữ bản dữ liệu cũ, cho recovery hoặc báo hỗ trợ
```

Không hiển thị “Không có phiếu” khi thực chất store mở thất bại do migration; nếu xóa DB rồi tải lại server có thể làm mất **phiếu offline chưa đồng bộ**.

### 12.5. Chuyển từ Core Data sang SwiftData không phải đổi import

Apple có tài liệu hướng dẫn chuyển/adopt SwiftData cho ứng dụng Core Data, nhưng **khả năng tái sử dụng store, model, mapping và migration cần được thử theo cấu hình thực tế**. Không đổi `NSManagedObject` thành `@Model` rồi trỏ bừa vào file SQLite backing của Core Data.

Một phương án migration kiểm soát được:

1. Đọc dữ liệu cũ **qua API Core Data** với phiên bản model cũ/đã migrate hợp lệ.
2. Chuyển sang domain snapshots được validation, giữ **business ID, tenant, revision và outbox operation IDs**.
3. Ghi qua adapter SwiftData vào store mới trong các transaction/batch có kiểm soát.
4. Đối chiếu số lượng, checksum logic, foreign keys/relationships và dữ liệu ngoại tuyến.
5. Chỉ chuyển đường đọc chính sau khi migration thành công; giữ phương án khôi phục phù hợp.
6. Không tự động xóa old store cho tới khi chắc chắn không còn dữ liệu chưa chuyển/không có requirement rollback.

Cách này có chi phí dung lượng/thời gian, nhưng giúp **không sửa nội bộ backing store ngoài hợp đồng framework**. Với ứng dụng có dữ liệu quan trọng, chạy thử migration trên nhiều bản Release trước đó, không chỉ trên database mới tạo.

## 13. Offline-first: transaction, outbox và file attachment

### 13.1. Lưu offline là hợp đồng nghiệp vụ, không phải một checkbox database

Một ứng dụng kiểm kê có thể thực hiện:

1. Nhân viên sửa phiếu và chụp hai ảnh qua camera SDK.
2. App validate dữ liệu và viết file ảnh vào vùng app được bảo vệ.
3. Repository lưu bản nháp, file metadata và **outbox operation** có ID cố định.
4. UI báo **“Đã lưu trên thiết bị · Chờ đồng bộ”** khi đã đạt điều kiện commit local.
5. OS cho phép sync worker chạy khi mạng phù hợp; server xác thực token/quyền và nhận operation.
6. Chỉ khi server ACK đúng operation/revision, Repository mới cập nhật `SYNCED`.

Chọn SwiftData/Core Data/SQLite là chọn **cơ chế triển khai local transaction**, không phải chọn cách server đối soát.

### 13.2. Outbox có những trường tối thiểu nào?

| Trường | Vai trò | Lỗi nếu thiếu |
| --- | --- | --- |
| `operationID` | Định danh ổn định cho retry/idempotency. | Timeout sau commit có thể tạo trùng. |
| `accountID/tenantID` | Scope người dùng và quyền. | Đồng bộ nhầm dữ liệu giữa tài khoản. |
| `documentID` | Aggregate bị tác động. | Không liên kết được trạng thái. |
| `kind` | CREATE/UPDATE/ATTACH/COMPLETE… | Khó xác định handler và dependency. |
| `expectedRevision` | Điều kiện chống lost update. | Ghi đè dữ liệu mới bằng bản cũ. |
| `payloadVersion` | Định dạng operation theo schema. | Nâng cấp app không đọc được hàng đợi cũ. |
| `status/retryAt` | Scheduler và lỗi/giới hạn retry. | Lặp vô hạn hoặc mất operation. |
| `dependsOn` | Lệnh sau phải đợi lệnh trước. | ATTACH/COMPLETE gửi trước CREATE. |

Một `Task`/`DispatchQueue` chỉ giữ operation trong RAM **không** đảm bảo tiến trình bị kill rồi có thể đồng bộ tiếp. Outbox phải được lưu trong store bền vững, riêng file ảnh tồn tại theo một chính sách thu hồi rõ.

### 13.3. Transaction DB và file không là một

DB transaction không tự động bao trùm **tệp ảnh ngoài database**. Ví dụ:

```mermaid
flowchart TD
    A["Camera tạo ảnh"] --> B["Ghi tệp tạm + xác minh file"]
    B --> C["Chuyển tệp tới vùng bền"]
    C --> D["Transaction DB: document + metadata + outbox"]
    D -->|Commit| E["UI: đã lưu trên thiết bị"]
    D -->|Lỗi| F["Giữ/recover tệp, không báo thành công"]
    E --> G["Sync upload theo operationID"]
    G -->|ACK| H["Transaction: mark ACK"]
    G -->|Lỗi mạng| I["PENDING để retry"]
```

Cần phân tích **crash windows**:

- File đã lưu nhưng DB transaction chưa commit → có thể còn **orphan file**; cleanup an toàn sau khi chắc không có record tham chiếu.
- DB đã commit nhưng file chưa sẵn sàng → có **dangling reference** và không thể upload; tránh bằng staging/rename có tính nguyên tử trong cùng filesystem khi phù hợp, hoặc state machine có bước `FILE_PENDING` để phục hồi.
- Server upload xong nhưng client không nhận ACK → retry với ID bền, không xóa file trước khi biết kết quả theo policy.

**Không tự xóa file "không được tham chiếu" ngay khi scan** nếu worker khác còn đang staging/upload. Dùng IDs, trạng thái và thời điểm hợp lệ để phục hồi sau crash.

### 13.4. Đồng bộ theo CloudKit khác API doanh nghiệp

SwiftData và Core Data có khả năng **CloudKit mirroring** khi cấu hình capabilities và schema phù hợp. Tuy nhiên backend **REST riêng của doanh nghiệp** thường yêu cầu:

- Authentication/authorization theo IdP/tenant riêng.
- Validation và transaction server.
- Quy tắc conflict/revision/idempotency.
- Đính kèm ảnh với URL upload/retention policy.
- Lịch retry và trạng thái `NEEDS_CORRECTION`.

Không framework nào tự cung cấp toàn bộ các hợp đồng REST này. Tránh đồng thời cấu hình auto CloudKit sync và custom REST sync trên **cùng tập dữ liệu có cùng authority** mà không có mô hình ownership/merge rõ: có thể gây vòng lặp cập nhật và xung đột khó chẩn đoán.

### 13.5. Hạn chế của background execution

**SwiftData/Core Data/SQLite không quyết định ứng dụng được phép chạy nền bao lâu.** Đó là trách nhiệm của OS và loại tác vụ, ví dụ:

- `BGTaskScheduler` cho một số công việc nền theo lịch/hạn chế.
- Background `URLSession` cho những luồng truyền tải file phù hợp.
- App foreground có thể thực hiện sync ngay với session được bảo vệ.

Đừng hứa “save DB sẽ tự đồng bộ ngay khi app bị tắt”. Worker cần đọc outbox bền, quản lý expiration/cancellation, authorization và retry chính xác, kể cả khi hệ thống chỉ cho thời gian thực thi ngắn.

## 14. CloudKit: có thể tự đồng bộ, nhưng không phải luôn đúng mô hình

### 14.1. Core Data và CloudKit

`NSPersistentCloudKitContainer` tích hợp local Core Data store với CloudKit khi cấu hình iCloud capability, container và schema tương thích. Core Data vẫn là nơi app đọc/ghi, còn hệ thống quyết định thời điểm import/export. **Không có bảo đảm mỗi lần `context.save()` là CloudKit đã nhận thay đổi ngay**.

Một app có thể dùng một số store sync CloudKit và store khác chỉ local, tùy model/configuration. Nhưng cần xét giới hạn CloudKit schema, entitlements, tài khoản iCloud, bảo mật và conflict semantics trước khi chọn.

### 14.2. SwiftData và CloudKit

SwiftData cung cấp khả năng đồng bộ model data qua CloudKit khi ứng dụng có **capabilities** và schema phù hợp. Bên dưới, cơ chế này dựa trên hạ tầng Core Data/CloudKit. Nó không phải một "REST sync engine" có thể trỏ vào server bất kỳ. Nếu app cần dữ liệu doanh nghiệp theo tenant và access control riêng, cần đánh giá kỹ thay vì mặc định iCloud là nguồn dữ liệu được phép.

### 14.3. SQLite và CloudKit

SQLite trực tiếp không tự có CloudKit mirroring. Muốn đồng bộ:

- Viết adapter CloudKit/CKSyncEngine theo hợp đồng nếu sử dụng dịch vụ Apple.
- Hoặc dùng backend REST với outbox/operation IDs riêng.
- Chọn một phía làm nguồn sự thật cho từng entity và giải quyết conflict.

Không đánh giá thấp công sức xử lý **tài khoản iCloud đổi, offline lâu, xóa dữ liệu, chia sẻ đa thiết bị và remote schema migration**. Lựa chọn này thường lớn hơn quyết định thư viện local persistence.

### 14.4. Bảng chọn theo nguồn sự thật

| Nguồn sự thật | Lựa chọn có thể hợp lý | Cần kiểm chứng |
| --- | --- | --- |
| Chỉ dữ liệu trong một thiết bị | Cả ba, tùy requirements/UI/SQL. | Backup/restore, file protection, storage failures. |
| iCloud cá nhân | Core Data + CloudKit hoặc SwiftData CloudKit nếu phù hợp. | Capabilities/schema/latency/conflicts/account changes. |
| Server REST doanh nghiệp | Cả ba làm local cache/outbox. | Auth, tenant, revision, idempotency, background retry. |
| SQLite database chia sẻ với extension | SQLite/adapter khác cũng có thể; Core Data/SwiftData tùy cơ chế share. | App Group, locking/coordinator, context refresh và file protection. |

**Điểm mấu chốt:** **"có cơ chế sync" khác "có đúng authority"**. Dữ liệu kho doanh nghiệp có thể không được phép đưa lên iCloud cá nhân dù SDK hỗ trợ.

## 15. Bảo vệ dữ liệu, Keychain, backup và file system

### 15.1. SQLite-backed không đồng nghĩa dữ liệu tự mã hóa toàn bộ

Core Data, SwiftData và SQLite đều là giải pháp lưu trữ; **đừng coi một file SQLite được mã hóa ở mức database chỉ vì dùng framework Apple**. iOS có Data Protection/file encryption dựa trên thiết bị và lớp bảo vệ file, nhưng yêu cầu bảo mật cụ thể còn tùy container, thuộc tính file, trạng thái thiết bị và chính sách backup.

- Dùng **Keychain** cho token, secret, encryption key material phù hợp, **không đặt refresh token trong một bảng DB bình thường**.
- Với dữ liệu phiếu/ảnh nhạy cảm, áp dụng file protection policy phù hợp và phân tách tài khoản.
- Nếu cần encrypted database ở tầng ứng dụng, đánh giá giải pháp được hỗ trợ/kiểm thử; SQLite chuẩn **không tự cung cấp mã hóa database tùy chỉnh**.
- Không cho rằng xóa một row sẽ xóa ngay mọi byte cũ khỏi storage vật lý; cần chính sách retention/erasure/backup.
- Không log SQL parameters chứa thông tin cá nhân hoặc ảnh/phiếu nhạy cảm.

### 15.2. Data Protection và background worker

Một file được bảo vệ bằng chính sách chỉ truy cập **khi thiết bị mở khóa** có thể không sẵn có khi background task chạy lúc thiết bị đang khóa. Khi chọn policy, phải cân bằng:

- Mức bảo mật của dữ liệu.
- Khả năng đồng bộ ảnh/file trong background.
- Nguy cơ app gặp lỗi mở DB/attachment sau lock/unlock.
- Cách báo trạng thái và retry khi file tạm thời không thể truy cập.

Không lặng lẽ hạ cấp file protection của mọi dữ liệu chỉ để background sync không lỗi. Có thể thiết kế tách tập dữ liệu hoặc chỉ thực hiện thao tác nhạy cảm khi user đang ở foreground, theo threat model.

### 15.3. Backup phải nhất quán với WAL và file ảnh

Nếu dùng SQLite WAL, **không sao chép chỉ tệp `.sqlite` khi connection đang hoạt động**. Đối với Core Data/SwiftData, không sửa/copy backing store đang hoạt động mà bỏ qua khuyến nghị API. Một bản backup hợp lệ phải gồm:

- Snapshot database nhất quán (SQLite backup API hoặc phương pháp được framework hỗ trợ).
- File attachment được tham chiếu bởi snapshot DB.
- Metadata/schema version và dữ liệu cần để restore.
- Quy tắc không xuất token/Keychain secrets nếu policy không cho phép.
- Kiểm tra restore trên một máy hoặc container sạch.

**Backup thành công không chỉ là tạo tệp zip.** Phải có test khôi phục và kiểm integrity, kiểm outbox vẫn có thể đồng bộ sau khi restore mà không tạo trùng operation.

### 15.4. App Group và extension

Nếu widget/Share Extension/App Intent phải truy cập cùng dữ liệu:

- Cấu hình **App Group entitlement** và đúng đường dẫn shared container.
- Mô hình chỉ đọc hay ghi của từng process; tránh cho extension chỉnh outbox tùy ý.
- Có coordination khi nhiều process mở store, xử lý WAL/locks và change notifications.
- Nếu Core Data/SwiftData, dùng API/framework đúng để phối hợp contexts, không share một instance trong RAM giữa tiến trình.
- Test extension launch khi app chính không chạy hoặc thiết bị bị khóa.

**Không** chọn SQLite chỉ vì “extension đọc file sẽ đơn giản”: permission, lock, schema migration và data protection vẫn là vấn đề xuyên process.

## 16. Concurrency, nhiều cửa sổ và consistency trên iOS

### 16.1. Tách UI state khỏi persisted state

Ứng dụng iPad có scene A mở danh sách phiếu, scene B đang sửa chi tiết. Scene A đóng **không** được hủy một operation đã được commit vào outbox chung; scene B nhận notification dữ liệu thay đổi **không** được ghi đè bản đang sửa mà bỏ qua revision.

| Tầng | State | Owner |
| --- | --- | --- |
| SwiftUI/UIKit scene | Focus, navigation, selected ID, loading UI. | View/presentation model theo scene. |
| Persistence context | Đối tượng đang được track, các thay đổi chưa lưu. | SwiftData ModelContext/Core Data context/SQLite unit of work. |
| Repository | Snapshot domain, transaction và cache policy. | Data layer theo account. |
| Outbox | Operation chưa được server ACK. | Database/repository, độc lập scene. |
| Backend | Identity/permissions/revision/idempotency. | Server. |

### 16.2. Mỗi công nghệ có quy tắc isolation khác nhau

- **SwiftData:** cô lập quyền truy cập `ModelContext`/models theo actor/context, dùng ID hoặc immutable DTO khi vượt actor.
- **Core Data:** quản context theo main/private queue; thực hiện fetch/mutation qua `perform` và chuyển bằng `NSManagedObjectID`.
- **SQLite:** cô lập connection hoặc pool theo transaction/queue; raw C pointers không tự `Sendable`, full mutex không thay workflow transaction.

**Sai lầm chung:** dùng `Task.detached` để truy vấn "chạy nhanh hơn" và chạm vào UI model/context cùng lúc. Không nhất thiết có nhiều thread mới tăng hiệu suất; contention, deadlock và memory pressure có thể làm mọi thứ chậm hơn.

### 16.3. Hai thay đổi đồng thời phải có chính sách xung đột

Ví dụ:

```text
Scene A: mở DOC-101 revision 7, sửa quantity=5
Scene B: mở DOC-101 revision 7, sửa quantity=9
Scene B: lưu -> revision local 8
Scene A: lưu -> vẫn tin revision 7
```

Một context/actor queue giúp ngăn data race in-memory, nhưng **không tự xác định** đâu là bản sửa được phép thắng. Cần một trong các policy:

- **Optimistic concurrency:** kiểm expected revision khi commit, từ chối hoặc yêu cầu merge nếu lệch.
- **Field-level merge:** nếu hai thay đổi trên trường độc lập, merge có quy tắc và được test.
- **Last writer wins:** chỉ dùng khi mất thay đổi là chấp nhận được, có metadata audit.
- **Conflict UI:** người dùng chọn giữ bản nào cho tác vụ quan trọng.

Core Data merge policy không thay thế điều kiện `If-Match` với backend; SwiftData model actor cũng không bảo đảm phiên bản trên server; SQLite transaction local không khoá DB của máy khác.

### 16.4. Mã định danh là hợp đồng xuyên tầng

Một phiếu nên có **business document ID** ổn định; một lần gửi nên có **operation ID** ổn định; lưu trữ có thể có **internal object/persistent ID** của riêng framework. Không đánh đồng chúng:

| ID | Vai trò | Có phù hợp gửi cho backend? |
| --- | --- | --- |
| `documentID` | Danh tính phiếu nghiệp vụ. | Có, nếu được thiết kế trong API. |
| `operationID` | Retry/idempotency, audit. | Có, theo protocol. |
| `NSManagedObjectID` | Tham chiếu Core Data object giữa contexts. | Không mặc định; framework nội bộ. |
| SwiftData `persistentModelID` | Danh tính persistent model do framework quản lý. | Không mặc định; framework nội bộ. |
| SQLite `rowid` | Định danh row nếu table schema dùng rowid. | Không mặc định; có thể thay/không tồn tại. |

Giữ domain ID độc lập sẽ giảm rủi ro khi thay storage engine, import dữ liệu, đa tài khoản và sync offline.

## 17. Hiệu năng: benchmark bằng công việc thực, không bằng khẩu hiệu

### 17.1. Những chỉ số cần đo

| Chỉ số | Cách lấy dữ liệu | Lỗi thường lộ |
| --- | --- | --- |
| Launch/open store time | Đo từ khởi động tới truy vấn đầu tiên. | Migration chậm, mở database lỗi. |
| P50/P95 query latency | Đo danh sách/filter/sort/trang. | Thiếu index, fetch cả bảng, faulting lặp. |
| Batch import throughput | Số phiếu/giây với JSON và DB thật. | UI freeze, context quá lớn, save quá nhiều lần. |
| Peak memory | Instruments/Allocations/Memory Graph. | Giữ nhiều model/ảnh và fault materialization. |
| Write latency và disk growth | Đo transaction/outbox, file store. | WAL phình, quá nhiều indexes. |
| UI frame drops/hangs | Instruments/Hangs và animation metrics. | Query/parse/encode chạy trên main. |
| Background retry correctness | Dùng fake network + device lifecycle. | Outbox mất, worker trùng, token hết hạn. |
| Migration success rate | Nâng cấp từ snapshots schema cũ. | Data missing, constraint violation, lâu/cạn disk. |

### 17.2. Phép benchmark công bằng

1. Dùng **cùng dataset**, ví dụ 50.000 phiếu, trung bình 10 dòng hàng/phiếu, 2 attachment metadata/phiếu.
2. Dùng cùng thao tác: tìm 50 phiếu mới nhất của một kho, tìm theo status, import 5.000 bản ghi, save một phiếu với outbox.
3. Thử cold/warm launch, cache rỗng/có dữ liệu, thiết bị RAM thấp/cao, Debug và Release.
4. Giữ cùng policy pagination, index, thread/actor và transaction batch hợp lý.
5. Thu thập cả **latency và correctness**: DB nhanh nhưng thiếu outbox atomicity là kết quả không đạt.

### 17.3. Chẩn đoán trước khi đổi framework

Nếu một màn hình SwiftData chậm, có thể do:

- Fetch quá nhiều model objects hoặc quan hệ không cần dùng.
- Thực hiện transform lớn trên main actor.
- Không giới hạn fetch hay dùng `@Query` không phù hợp pattern.
- Gửi nhiều write transactions nhỏ hoặc khởi tạo ModelContainer lặp.

Tương tự, Core Data có thể chậm vì misuse faulting/context, SQLite chậm vì thiếu index hoặc N+1 queries. **Tối ưu truy vấn và ownership trước** khi quyết định rewrite toàn bộ persistence.

## 18. Kiểm thử persistence trên iOS theo lớp rủi ro

### 18.1. Ba tầng test cần tách

| Tầng | Mục tiêu | Tính chất |
| --- | --- | --- |
| **Pure domain unit test** | Validation, mapping, trạng thái pending/synced, revision/idempotency. | Fake `InventoryStore`, không cần disk hoặc iOS database. |
| **Persistence integration test** | Queries, transaction, constraints, migration, file/DB consistency. | In-memory cho test nhanh; file-backed cho migration/crash/backup. |
| **Device E2E** | iOS lifecycle, Data Protection, low storage, App Group, CloudKit/background. | Thiết bị thật và môi trường có quyền/config thật, không chỉ simulator. |

### 18.2. SwiftData: ModelContainer in-memory cho test

```swift
import Foundation
import SwiftData
import XCTest

final class SwiftDataStorageTests: XCTestCase {
    @MainActor
    func testInsertAndFetch() throws {
        let configuration = ModelConfiguration(
            isStoredInMemoryOnly: true
        )
        let container = try ModelContainer(
            for: InventoryDocument.self,
            configurations: configuration
        )
        let context = ModelContext(container)

        let id = UUID()
        context.insert(
            InventoryDocument(
                documentID: id,
                warehouseID: "WH-01"
            )
        )
        try context.save()

        let predicate = #Predicate<InventoryDocument> {
            $0.documentID == id
        }
        let rows = try context.fetch(
            FetchDescriptor<InventoryDocument>(predicate: predicate)
        )
        XCTAssertEqual(rows.count, 1)
        XCTAssertEqual(rows[0].warehouseID, "WH-01")
    }
}
```

Test này phù hợp khi chạy trên môi trường hỗ trợ SwiftData (iOS 17+ hoặc nền tảng tương ứng). `isStoredInMemoryOnly` giúp test nhanh và dễ cô lập, nhưng **không chứng minh dữ liệu sống qua app termination, migration hoặc backup**. Những mục tiêu này cần test với **file-backed store** trên thiết bị/simulator và phiên bản app thật.

### 18.3. Core Data: in-memory store và giao dịch

```swift
import CoreData

func makeInMemoryCoreDataContainer() async throws
    -> NSPersistentContainer {
    let container = NSPersistentContainer(name: "InventoryModel")
    let description = NSPersistentStoreDescription()
    description.type = NSInMemoryStoreType
    container.persistentStoreDescriptions = [description]

    try await withCheckedThrowingContinuation { continuation in
        container.loadPersistentStores { _, error in
            if let error {
                continuation.resume(throwing: error)
            } else {
                continuation.resume(returning: ())
            }
        }
    }
    return container
}
```

Đây là **phác thảo cho test setup với một persistent store**; `withCheckedThrowingContinuation` chờ callback load thành công hoặc báo lỗi rồi mới cho phép insert/fetch. Nếu dự án có **nhiều persistent stores**, `loadPersistentStores` có thể gọi completion cho từng store, nên cần một coordinator theo dõi đủ kết quả trước khi resume continuation **đúng một lần**. Test riêng background contexts và xác minh `viewContext` nhận thay đổi phù hợp.

### 18.4. SQLite: :memory: và file thật

```swift
let inMemory = try SQLiteReceiptExample(path: ":memory:")
try inMemory.insert(id: 101, quantity: 12)

// Để test reopen/process restart, dùng đường dẫn file tạm:
// let url = temporaryDirectory.appendingPathComponent("inventory.sqlite")
// let store = try SQLiteReceiptExample(path: url.path)
// Ghi, đóng connection, mở lại, kiểm dữ liệu còn đúng.
```

`:memory:` hữu ích để thử SQL constraints và prepared statements nhanh, nhưng không mô phỏng disk full, WAL, file protection, backup, process death hoặc migration. Với database thực, **đường dẫn và quyền file** phải đúng thư mục ứng dụng; không dùng một tệp test chung giữa nhiều testcase chạy song song.

### 18.5. Test migration bằng snapshots phiên bản cũ

Bộ test migration nên có:

1. Một store **v1** thực tế, bao gồm phiếu thường, phiếu pending, quan hệ và ảnh.
2. Một store **v2/v3** với những trạng thái dữ liệu đã phát hành.
3. Trường optional thiếu/null, record lỗi legacy và dữ liệu Unicode tiếng Việt.
4. App mở/migrate tới schema hiện hành; kiểm counts, IDs, relationships và operation IDs.
5. Thử kill ứng dụng giữa quá trình nâng cấp khi có thể tạo điều kiện test an toàn.
6. Kiểm không tự xóa store khi migration fail và người dùng có đường khôi phục.
7. Kiểm backup/restore và khả năng app mới mở được store đã restore.

**Đừng tạo snapshot từ phiên bản code mới rồi gắn nhãn v1.** Nếu model/DB ban đầu khác bản phát hành thật, test có thể bỏ sót vấn đề người dùng gặp.

### 18.6. Unit test transaction/revision không phụ thuộc UI

Kịch bản:

```text
Given: DOC-101 revision 7, chưa có operation tạo bản nháp mới
When: lưu bản nháp quantity=12 với operationId=OP-101
Then: document mới và OP-101 cùng commit

Given: DB transaction bị ép lỗi ở bước chèn outbox
When: lưu lại DOC-101
Then: không có document mới đã được commit nửa chừng

Given: server đã ACK OP-101 nhưng client mất response
When: app retry với OP-101
Then: không tạo document server thứ hai, local đối soát đúng
```

Cần test cả **thành công** lẫn **rollback/failure injection**; chỉ assert `save()` không ném lỗi là chưa đủ.

## 19. Ma trận kiểm thử trước khi chốt công nghệ

| ID | Tình huống | Expected behavior | Tầng |
| --- | --- | --- | --- |
| STO-01 | App cần chạy iOS 16. | SwiftData-only bị loại; Core Data/SQLite có phương án hỗ trợ. | Architecture/CI. |
| STO-02 | Mở app iOS 17+ với SwiftData schema hợp lệ. | Container load thành công; `@Query` hiển thị. | Integration/UI. |
| STO-03 | SwiftData `ModelContext.save()` thất bại. | Không báo đã lưu; có error state/recovery. | Fault injection. |
| STO-04 | Core Data store load lỗi migration. | Không xóa DB; có xử lý lỗi. | Migration. |
| STO-05 | Core Data managed object đi qua queue sai. | Kiến trúc dùng context.perform/NSManagedObjectID, bật concurrency diagnostics. | Integration/static review. |
| STO-06 | SQLite bind giá trị chứa ký tự đặc biệt. | Prepared statement không SQL injection, lưu/đọc đúng UTF-8. | DB integration. |
| STO-07 | SQLite constraint/foreign key violation. | Transaction rollback, không có row nửa chừng. | DB integration. |
| STO-08 | 10.000 phiếu được lọc theo kho. | Có fetch limit/index phù hợp; UI không freeze. | Performance. |
| STO-09 | Import 5.000 phiếu trong lúc UI cuộn. | Không chặn main, memory/latency chấp nhận. | Device/performance. |
| STO-10 | Hai scenes sửa cùng DOC-101 revision 7. | Conflict/revision policy; không lost update âm thầm. | Multiwindow. |
| STO-11 | Data layer nhận response server revision cũ. | Không ghi đè local mới hơn trái contract. | Repository. |
| STO-12 | Lưu document thành công, outbox insert lỗi. | Atomic rollback hoặc state khôi phục có kiểm chứng. | Transaction. |
| STO-13 | File ảnh được ghi xong nhưng DB commit thất bại. | Orphan cleanup/recovery, không báo đã lưu. | File + DB. |
| STO-14 | DB commit xong, app bị kill trước upload. | Draft và outbox vẫn còn sau restart. | Persistence/device. |
| STO-15 | Upload server commit nhưng ACK bị mất. | Retry cùng operationId, không nhân đôi. | Sync/backend. |
| STO-16 | Dữ liệu từ v1 nâng lên v3 bỏ qua v2 app. | Migration thành công, IDs/outbox/attachments còn. | Migration. |
| STO-17 | Store không đủ dung lượng. | Xử lý lỗi, không xóa nhầm nháp, UX có hướng dẫn. | Device/fault. |
| STO-18 | File protected khi thiết bị bị khóa. | Background worker xử lý unavailable/retry, không hạ bảo mật. | OS/device. |
| STO-19 | SQLite WAL đang có writes, cần backup. | Backup theo API đúng, restore nhất quán. | Backup. |
| STO-20 | Core Data CloudKit sync bị hệ thống trì hoãn. | UI không báo Cloud ACK giả; có state đúng. | Cloud/device. |
| STO-21 | REST backend doanh nghiệp offline lâu. | Outbox retry/authorization/revision đúng. | Sync integration. |
| STO-22 | User logout tài khoản A, login B. | Data/token/file tách tenant; không hiển thị A cho B. | Security/device. |
| STO-23 | Extension ghi vào App Group khi app chính không mở. | Không hỏng DB/lock; app nhận thay đổi theo contract. | App Group/device. |
| STO-24 | Dữ liệu nhạy cảm được đưa vào backup/log. | Tuân thủ protection/redaction/retention policy. | Privacy/security. |
| STO-25 | Xóa document có ảnh nhưng operation pending. | Không mất file/operation cần retry; delete policy rõ. | Repository integration. |
| STO-26 | Release bật optimization/CloudKit entitlement. | Không khác biệt bất ngờ so Debug; ký/capabilities đúng. | Release E2E. |
| STO-27 | Thử Time Profiler/Memory Graph trên máy RAM thấp. | Không giật/giữ objects vô hạn. | Performance. |
| STO-28 | Upgrade schema thất bại giữa chừng. | Có recovery/backup; không silently reset store. | Migration/failure. |

### 19.1. Ưu tiên kiểm thử theo tác hại

Nếu thời gian có hạn, nên ưu tiên **không mất dữ liệu** (migration/transaction/process death), **không rò tài khoản** (account scope/file protection), **không nhân đôi thao tác** (outbox/idempotency), rồi **UI không đứng** và **tính tương thích OS**. Đó là thứ tự hợp lý cho một ứng dụng nghiệp vụ offline; nếu dùng dữ liệu y tế/tài chính, phải bổ sung yêu cầu pháp lý/chứng nhận theo sản phẩm.

## 20. Tình huống chọn công nghệ: ứng dụng kiểm kê iOS

### 20.1. Bối cảnh giả định

Nhóm triển khai ứng dụng kiểm kê cho iPhone và iPad:

- App **bắt buộc chạy từ iOS 16** vì còn thiết bị chưa thể nâng cấp.
- Có **12.000 phiếu hiện hữu** và tăng khoảng **1.500 phiếu/tháng**.
- Mỗi phiếu có trung bình **8 dòng hàng**, tối đa 4 ảnh hiện trường lưu bằng file riêng.
- Cần **lọc theo kho/trạng thái và sắp xếp theo ngày**; nhân viên vẫn làm việc khi không có mạng.
- Có REST backend doanh nghiệp với `documentId`, `revision`, `operationId` và server-side quyền kho.
- Khi offline phải lưu bản nháp + operation/outbox; khi mạng có, sync theo lịch OS cho phép.
- iPad có thể mở **hai cửa sổ** xem/sửa hai phiếu khác nhau.
- Dự án **chưa có database legacy** và đội có kinh nghiệm với Core Data nhưng ít kinh nghiệm SQL cấp thấp.

Các số liệu là **dữ kiện minh họa** cho bài, không phải ước tính năng lực của Core Data, SwiftData hoặc SQLite.

### 20.2. Bước lọc phương án

| Giải pháp | Đạt ràng buộc iOS 16? | Lợi thế chính | Rủi ro |
| --- | --- | --- | --- |
| SwiftData-only | **Không.** | SwiftUI code ngắn và trực quan nếu iOS 17+. | Không thể dùng làm store duy nhất trên minimum iOS 16. |
| Core Data | **Có.** | Phù hợp team hiện tại, mô hình object graph và migration đầy đủ. | Quản context/queue/fetch/merge phức tạp hơn demo SwiftData. |
| SQLite (+ wrapper đã được đánh giá) | **Có.** | Kiểm soát SQL/index/transaction rõ. | Đội phải sở hữu SQL schema/migrations/observation và nâng kỹ năng. |

Với dữ kiện đã cho, **Core Data là ứng viên hợp lý nhất để làm PoC đầu tiên**: hỗ trợ iOS 16, đội có kinh nghiệm, nhu cầu fetch/relationship/transaction nằm trong phạm vi giải pháp. Tuy nhiên, **không nên quyết định vĩnh viễn chỉ từ bảng**: nếu PoC lọc/phân tích phức tạp không đáp ứng SLA và phần SQL dễ triển khai hơn đáng kể, SQLite qua thư viện có thể thắng sau benchmark.

### 20.3. Kiến trúc đề xuất cho tình huống

```mermaid
flowchart TD
    A["SwiftUI iOS 16+"] --> B["Document ViewModel"]
    B --> C["InventoryStore protocol"]
    C --> D["Core Data NSPersistentContainer"]
    D --> E["Documents + Lines + Outbox"]
    C --> F["Protected image files"]
    E --> G["Sync dispatcher / BGTaskScheduler"]
    G --> H["REST API auth + revision + idempotency"]
    H -->|ACK/Conflict| E
    E --> I["Observed UI state per scene"]
    I --> A
```

**Các quyết định tách biệt:**

- Core Data sở hữu **local records/outbox**, nhưng ảnh lớn lưu thành files; DB giữ đường dẫn tương đối và metadata.
- Repository sở hữu thao tác **document + outbox** theo transaction; không cho UI trực tiếp xóa operation pending.
- Sync worker dùng **operationID** ổn định, đối chiếu server revision/permissions và đánh dấu ACK qua DB.
- ViewModel theo scene giữ navigation/loading riêng; không share một `NSManagedObject` mutable xuyên queues/scenes.
- Không bật CloudKit cho dữ liệu doanh nghiệp nếu policy/backend không sử dụng iCloud; REST server là authority.

### 20.4. Quy trình proof-of-concept

1. Tạo model Core Data cho Document, LineItem, OutboxOperation; định nghĩa relationship/delete rule rõ.
2. Seed **12.000 phiếu**, trung bình 8 dòng; chọn tập dữ liệu representative về số lần sửa, trạng thái và kích thước field.
3. Đo query danh sách 50 phiếu mới nhất theo kho/trạng thái, có index thích hợp và fetch batching.
4. Simulate 2 scenes sửa cùng một phiếu: expected revision chống ghi đè mù.
5. Offline: chụp ảnh, staging file, commit document+outbox, force-kill/restart và đọc lại.
6. Mất response sau server commit: retry idempotent, không tạo bản ghi đôi.
7. V1→V2: đổi model có field mới và migration test trên dữ liệu đã seed.
8. Kiểm Data Protection khi khóa thiết bị, App Group nếu có extension, và release builds.

### 20.5. Nếu ràng buộc thay đổi?

**Biến thể A:** minimum iOS nâng lên 17+, dự án greenfield SwiftUI đơn giản, không SQL phức tạp → **SwiftData** là lựa chọn thử nghiệm đầu tiên hợp lý; vẫn làm PoC migration và offline outbox.

**Biến thể B:** bắt buộc nhiều báo cáo JOIN/FTS/aggregate nặng, cần kiểm soát chính xác query plan và đội có kỹ năng SQL → **SQLite/GRDB** có lợi thế; phải tự bảo đảm migration, thread ownership và UI observation.

**Biến thể C:** app Core Data đã có hàng triệu records/migrations nhiều năm → ưu tiên **giữ Core Data** và sửa query/index trước, trừ khi có bằng chứng/reason rõ cho một cuộc chuyển đổi kiểm soát được.

**Kết luận của tình huống:** công nghệ được chọn vì **phù hợp yêu cầu và rủi ro**, không vì một framework được giới thiệu ở WWDC mới hơn.

## 21. Bài tập thực hành và gợi ý tự đối chiếu

### 21.1. Đề bài

Hãy đóng vai kiến trúc sư iOS cho ứng dụng giao nhận có:

- iOS **17+** là minimum.
- Ở bản đầu có 500 phiếu; dự kiến 80.000 phiếu sau 3 năm.
- Mỗi phiếu có một-nhiều dòng hàng và 0–10 ảnh (tệp có thể lớn).
- Dùng SwiftUI, có cửa sổ iPad thứ hai, đồng bộ REST backend riêng và offline outbox.
- Cần lọc theo trạng thái/kho/ngày, truy vấn full-text trên ghi chú dài, và xuất báo cáo tổng hợp hàng quý.
- Đội có 2 lập trình viên quen SwiftUI/SwiftData, 1 người quen SQL và Core Data.
- Có yêu cầu **nâng cấp schema từ v1 qua v5**, tránh mất draft/operation IDs và bảo vệ dữ liệu doanh nghiệp.

### 21.2. Nhiệm vụ

1. Xếp các yêu cầu thành **bắt buộc / ưu tiên / rủi ro chưa biết**.
2. Lập bảng so sánh SwiftData, Core Data và SQLite theo **7 tiêu chí có trọng số rõ lý do**, không chỉ liệt kê ưu điểm.
3. Chọn **hai phương án để PoC**. Nếu chọn SwiftData, kiểm cách làm FTS và báo cáo; nếu chọn SQLite, kiểm cách quan sát thay đổi trong SwiftUI; nếu chọn Core Data, kiểm batch/import/fetch và migration.
4. Thiết kế ít nhất **ba entity/table**: Document, LineItem, OutboxOperation; ghi rõ khóa, quan hệ, status, index và quy tắc xóa.
5. Đề xuất cách lưu file ảnh và giải quyết crash ở các thời điểm **file trước DB, DB trước file, sau server ACK**.
6. Thiết kế quy trình nâng cấp schema v1→v5 và cách thử trực tiếp từ v1 sang v5 mà không đi qua các bản app.
7. Viết skeleton SwiftData `@Model`+`ModelContainer`, hoặc Core Data stack, hoặc SQLite prepared statement, giải thích thread/actor owner.
8. Mô tả cách đồng bộ REST với `operationID`, `expectedRevision`, retry và server authorization; giải thích vì sao CloudKit tự động không thay REST này.
9. Lập **15 test cases** bao gồm low disk space, schema migration failure, cancel/kill khi lưu, đa scene, logout/account switch, offline và ảnh lớn.
10. Ghi một **ADR 1 trang** kết luận lựa chọn, rủi ro, benchmark cần đạt và điều kiện đánh giá lại.

### 21.3. Gợi ý tự đối chiếu

- iOS 17+ mở đường cho SwiftData, **không** tự chứng minh SwiftData có FTS/query phù hợp yêu cầu báo cáo. Thử bằng PoC với dữ liệu tăng trưởng.
- Nếu SQL FTS, JOIN/aggregate và query plan là trọng tâm, SQLite/GRDB có thể phù hợp hơn, nhưng cần tự làm observation/migration.
- Nếu mô hình đối tượng phức tạp và đội đã quen Core Data, Core Data vẫn là giải pháp hợp lệ; không có yêu cầu “phải chuyển SwiftData”.
- Phải dùng **business IDs ổn định** trong domain/outbox, không gửi internal persistent object IDs lên server.
- Dữ liệu document/outbox cần transaction; file ảnh ngoài DB cần staging/cleanup/recovery.
- Luồng REST sync có status **LOCAL_PENDING/SYNCED/NEEDS_CORRECTION** theo ACK thực; không coi local save là server ACK.
- Migration v1→v5 phải thử trên **old store thực** và có kế hoạch lỗi/backup; in-memory test không chứng minh durability.
- Phần dữ liệu nhạy cảm cần Keychain cho secrets, file protection phù hợp và kiểm cả background access.
- ADR phải nêu **vì sao không chọn** hai phương án còn lại, không chỉ giải thích phương án được chọn.

## 22. Checklist quyết định và tài liệu tham khảo

### 22.1. Checklist trước khi khóa kiến trúc

- [ ] Đã xác định **minimum deployment target** và loại SwiftData-only nếu cần iOS trước 17.
- [ ] Đã ghi lại tỷ lệ UIKit/SwiftUI, model relationships, query và báo cáo thực sự cần.
- [ ] Có benchmark với dataset, thiết bị, index, transaction và query tương đương giữa phương án.
- [ ] Biết mình cần object graph/faulting/undo hay SQL/FTS/aggregate trực tiếp.
- [ ] Có Repository/domain model phù hợp, không dùng managed object làm business ID từ API.
- [ ] SwiftData model có container/context owner, `@Query`/fetch đúng phạm vi và kế hoạch ModelActor/background.
- [ ] Core Data có model version, store load error handling, context queue confinement và object ID handoff.
- [ ] SQLite dùng prepared statements/binding, transaction, foreign keys, WAL/checkpoint và connection isolation đúng.
- [ ] Không sửa trực tiếp SQLite backing store do Core Data/SwiftData quản lý.
- [ ] Có kế hoạch migration qua nhiều phiên bản, thử trên store đã phát hành và backup/recovery khi lỗi.
- [ ] Document + outbox commit theo atomic policy; file attachment có staging và crash recovery.
- [ ] Dữ liệu local/offline không bị đánh đồng với đã đồng bộ server.
- [ ] Có idempotency, revision/conflict, auth/permissions và lịch retry phù hợp cho REST backend.
- [ ] Nếu CloudKit, đã xác nhận business authority, capabilities, schema và giới hạn sync.
- [ ] Nếu App Group/extension, đã thử multi-process access, file permission và store changes.
- [ ] Token/keys ở Keychain; dữ liệu phiếu/ảnh có file protection và backup/retention policy.
- [ ] Đã thử low disk space, corrupt/missing store, process death, background sync và account switch.
- [ ] Đã đo query latency, peak memory, app hangs, import throughput và migration duration.
- [ ] Test in-memory chỉ dùng cho logic; test file-backed/device thật dành cho durability, protection và Release.
- [ ] Có ADR với quyết định, phương án bị loại, rủi ro, chủ sở hữu và ngày xem xét lại.

### 22.2. Tài liệu chính thức để kiểm tra API theo SDK đang dùng

Các đường dẫn dưới đây là nguồn tra cứu; **khả năng API thay đổi theo phiên bản Xcode, Swift và hệ điều hành**. Luôn kiểm minimum deployment target thực tế, tài liệu phiên bản thư viện và Release notes trước khi phát hành.

- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata)
- [Apple Developer — ModelContainer](https://developer.apple.com/documentation/swiftdata/modelcontainer)
- [Apple Developer — ModelContext](https://developer.apple.com/documentation/swiftdata/modelcontext)
- [Apple Developer — ModelActor](https://developer.apple.com/documentation/swiftdata/modelactor)
- [Apple Developer — SchemaMigrationPlan](https://developer.apple.com/documentation/swiftdata/schemamigrationplan)
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata)
- [Apple Developer — Using Core Data in the background](https://developer.apple.com/documentation/coredata/using-core-data-in-the-background)
- [Apple Developer — Setting Up Core Data with CloudKit](https://developer.apple.com/documentation/coredata/setting-up-core-data-with-cloudkit)
- [Apple Developer — Syncing SwiftData models across devices](https://developer.apple.com/documentation/swiftdata/syncing-model-data-across-a-persons-devices)
- [SQLite Documentation — Write-Ahead Logging](https://www.sqlite.org/wal.html)

**Ghi nhớ:** **SwiftData** giúp diễn đạt persistence bằng Swift hiện đại và phù hợp nhiều ứng dụng SwiftUI chạy iOS 17+; **Core Data** có hệ sinh thái object graph/context/migration trưởng thành và hỗ trợ deployment target cũ; **SQLite** cung cấp quyền kiểm soát schema, SQL và transaction, đổi lại nhiều trách nhiệm ở tầng ứng dụng. Lựa chọn cuối cùng phải giải thích được **minimum OS, loại truy vấn, vòng đời và concurrency, cách nâng cấp dữ liệu, độ tin cậy offline/outbox, bảo mật, khả năng test và năng lực đội ngũ**. Nếu không có chiến lược bảo vệ dữ liệu qua crash và qua các bản cập nhật, một demo CRUD chạy nhanh vẫn chưa phải kiến trúc lưu trữ sẵn sàng phát hành.



