# Xây dựng ứng dụng iOS native với cùng yêu cầu nghiệp vụ

Một ứng dụng đa nền tảng có thể chia sẻ nghiệp vụ, dữ liệu và quy tắc đồng bộ, nhưng bản iOS vẫn cần được thiết kế và triển khai theo các API, lifecycle, quyền riêng tư, giao diện và công cụ phát hành của Apple. Dự án thực hành này xây dựng một ứng dụng iOS native từ đầu theo một bộ yêu cầu nghiệp vụ cố định. Mục tiêu là tạo ra hành vi sản phẩm nhất quán với phiên bản trên nền tảng khác, đồng thời sử dụng Swift, SwiftUI và các framework iOS phù hợp với từng capability.

Bài thuộc chương **Dự án thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Xây dựng ứng dụng iOS native với cùng yêu cầu nghiệp vụ”**.

> **Nguyên tắc dự án:** giữ nguyên yêu cầu nghiệp vụ và tiêu chí chấp nhận giữa các nền tảng; triển khai UI, persistence, permissions, lifecycle, background work và native integrations theo cách tự nhiên của iOS; mọi khác biệt do OS phải được ghi rõ và kiểm thử.

Đây là project brief tự chứa. Tên ứng dụng, account, IDs, endpoint, dữ liệu và thời hạn trong bài là **fixture tổng hợp**. Code Swift và cấu trúc Xcode chỉ minh họa thiết kế, chưa được build hoặc chạy trong repository này. Không có SPECIAL_NOTE bổ sung được cung cấp.

## 1. Mục tiêu học tập

Sau dự án, người học có thể:

1. Chuyển yêu cầu nghiệp vụ thành user stories, acceptance criteria và domain model cho iOS.
2. Tạo project iOS native bằng Swift và SwiftUI, tổ chức feature/module boundaries.
3. Thiết kế navigation, state management, forms và accessibility theo iOS conventions.
4. Xây dựng local-first persistence với SwiftData hoặc lựa chọn tương đương phù hợp deployment target.
5. Lưu ảnh/attachment an toàn trong app sandbox và quản lý file lifecycle.
6. Tích hợp PhotosPicker/camera với permission và cancellation đúng semantics.
7. Thiết kế repository, API client, outbox và sync engine có idempotency/conflict handling.
8. Quản lý auth/session, Keychain và cô lập dữ liệu giữa accounts.
9. Dùng Swift concurrency, actors, cancellation và MainActor đúng boundary.
10. Thiết kế background work theo scheduling guarantees thực tế của iOS.
11. Kiểm thử domain, persistence, networking, native adapters, UI và lifecycle.
12. Chuẩn bị signing, TestFlight, App Store release và post-release monitoring.

## 2. Project brief: FieldLog iOS

### 2.1. Bối cảnh nghiệp vụ

FieldLog là ứng dụng ghi nhận công việc hiện trường cho nhân viên khảo sát, kỹ thuật viên và quản lý. Người dùng tạo ghi chú tại nơi làm việc, chụp ảnh minh chứng, gắn trạng thái và đồng bộ dữ liệu với hệ thống trung tâm. Mạng có thể yếu hoặc mất kết nối; người dùng vẫn phải xem và chỉnh sửa dữ liệu đã lưu trên thiết bị.

Phiên bản iOS trong bài là ứng dụng native độc lập. Cùng bộ yêu cầu nghiệp vụ có thể được triển khai trên Android hoặc một client khác; hai client phải tương thích về domain behavior và API contract, nhưng không bắt buộc có cùng UI framework hoặc cấu trúc source code.

### 2.2. Vai trò người dùng

| Vai trò | Nhu cầu |
|---|---|
| Nhân viên hiện trường | Tạo/sửa ghi chú, chụp ảnh, làm việc offline |
| Giám sát | Xem ghi chú được phân quyền, kiểm tra trạng thái sync |
| Quản trị tài khoản | Quản lý đăng nhập, session và quyền truy cập |

Trong MVP, có thể dùng một account role chuẩn để đơn giản hóa authorization. Phân quyền chi tiết theo nhóm/team là phần mở rộng, không được tự giả định trong client.

### 2.3. Mục tiêu sản phẩm

- Ghi nhận thông tin nhanh trên iPhone.
- Không mất ghi chú khi app bị đóng hoặc mất mạng.
- Hiển thị rõ dữ liệu nào đã đồng bộ và dữ liệu nào còn pending.
- Upload ảnh có thể retry và không tạo attachment trùng.
- Không trộn dữ liệu giữa các account.
- Giao diện dùng được với Dynamic Type, VoiceOver và thao tác một tay.
- Có thể phát hành và theo dõi chất lượng qua TestFlight/App Store.

### 2.4. Ngoài phạm vi MVP

- Bản đồ/GPS tracking liên tục.
- Chat realtime.
- Chỉnh sửa ảnh chuyên sâu.
- Chia sẻ file công khai.
- Quản trị tổ chức nhiều cấp.
- Web dashboard.
- Video capture và microphone.

Không mở rộng MVP bằng các tính năng này nếu chưa hoàn thành acceptance criteria cốt lõi.

## 3. Bộ yêu cầu nghiệp vụ dùng chung

### 3.1. Tài khoản và session

- Người dùng đăng nhập bằng tài khoản được cấp.
- App hiển thị trạng thái session và hỗ trợ logout.
- Token/credential được lưu trong Keychain theo policy.
- Logout phải dừng hoặc fence các tác vụ thuộc account cũ.
- Dữ liệu local của account A không được hiển thị cho account B.

MVP có thể dùng test authentication service/mock server. Không lưu password dạng plaintext hoặc hardcode token trong app.

### 3.2. Ghi chú hiện trường

Mỗi note có:

- ID ổn định.
- Tiêu đề bắt buộc.
- Nội dung mô tả tùy chọn.
- Trạng thái: OPEN, IN_PROGRESS, DONE.
- Thời điểm tạo/cập nhật UTC.
- Account/owner ID.
- Server revision nếu đã sync.
- Sync state local.
- Danh sách attachment.

Người dùng có thể tạo, xem, sửa, tìm kiếm, lọc và xóa note. Xóa offline phải tạo tombstone để server nhận được delete khi có mạng; không xóa record local ngay nếu operation chưa được xác nhận.

### 3.3. Ảnh đính kèm

- Người dùng chọn ảnh từ thư viện hoặc chụp bằng camera.
- Ảnh gắn với đúng note/account.
- App giữ file trong sandbox với identifier ổn định.
- Upload có progress/state và retry.
- Hủy thao tác không để lại file tạm mồ côi.
- Không yêu cầu quyền truy cập toàn bộ thư viện nếu picker được chọn có thể cấp quyền cho asset do người dùng chọn.

### 3.4. Offline-first

- Có thể mở và xem note đã lưu khi offline.
- Tạo/sửa/xóa note offline được persist local.
- UI hiển thị pending sync.
- Khi có mạng, app enqueue/retry sync.
- Conflict không được âm thầm ghi đè dữ liệu local.
- Sau process restart, pending operations vẫn có thể được phục hồi.

### 3.5. Đồng bộ và consistency

- Local database là source of truth cho UI.
- Mỗi mutation tạo operation có ID/idempotency key.
- Server revision dùng để phát hiện stale update.
- Response ACK chỉ đánh dấu synced sau khi server xác nhận.
- Retry không tạo duplicate side effect.
- Conflict giữ cả bản local và thông tin remote để xử lý.

### 3.6. Cùng nghiệp vụ, khác cách triển khai native

| Nghiệp vụ/contract chung | iOS native implementation |
|---|---|
| Local source of truth | SwiftData/Core Data/SQLite repository |
| Secure session | Keychain |
| Chọn ảnh | PhotosPicker |
| Chụp ảnh | AVFoundation camera flow |
| HTTP transport | URLSession |
| Background upload | Background URLSession khi phù hợp |
| Deferred processing | BackgroundTasks theo OS policy |
| UI/navigation | SwiftUI và NavigationStack |
| State isolation | @MainActor view models / actors |
| Integration tests | XCTest trên simulator/device |

Không đưa SwiftUI, Keychain hoặc URLSession vào domain model. Domain contract cần giữ portable để các client khác có thể triển khai cùng semantics.

## 4. User stories và acceptance criteria

### 4.1. Đăng nhập

**Story:** Là nhân viên, tôi muốn đăng nhập để xem dữ liệu được cấp cho mình.

Acceptance:

- Login thành công tạo session có owner/account ID.
- Token được lưu trong Keychain theo policy.
- Login fail hiển thị thông báo có thể hành động, không lộ raw server response.
- App relaunch khôi phục session hợp lệ theo policy.
- Logout clear session/token và fence callback của account cũ.

### 4.2. Tạo và sửa note

**Story:** Là nhân viên, tôi muốn tạo và cập nhật note ngay cả khi không có mạng.

Acceptance:

- Tiêu đề không được rỗng sau trim.
- Save thành công khi local transaction commit.
- Note xuất hiện trong danh sách mà không cần đợi server.
- Note được gắn account ID hiện tại.
- Sửa note tạo revision/local mutation mới.
- App kill/relaunch không làm mất dữ liệu đã commit.

### 4.3. Tìm kiếm và lọc

**Story:** Là nhân viên, tôi muốn tìm note theo tiêu đề/nội dung và lọc theo trạng thái.

Acceptance:

- Search không phân biệt chữ hoa/thường theo quy tắc đã chọn.
- Kết quả phản ánh local database.
- Filter có trạng thái rỗng và clear action.
- Query lớn không block main thread.

### 4.4. Đính kèm ảnh

**Story:** Là nhân viên, tôi muốn thêm ảnh làm bằng chứng cho note.

Acceptance:

- Có thể chọn ảnh qua PhotosPicker.
- Camera flow chỉ được mở sau user action và permission hợp lệ.
- Ảnh được copy/retain vào sandbox theo policy.
- Thumbnail hiển thị và file tồn tại sau app restart.
- Cancel không tạo attachment giả.
- Upload retry không tạo attachment trùng.

### 4.5. Đồng bộ

**Story:** Là nhân viên, tôi muốn dữ liệu tự đồng bộ khi mạng và OS cho phép.

Acceptance:

- UI phân biệt LOCAL_ONLY, PENDING, SYNCED, CONFLICT, FAILED.
- Offline mutation được lưu trong outbox.
- Sync dùng idempotency key và revision.
- Retry có backoff và giới hạn phù hợp.
- Conflict giữ local content và cho người dùng xem/chọn hướng giải quyết.
- App không hứa background job chạy đúng thời điểm cố định.

## 5. Non-functional requirements và ràng buộc

### 5.1. Reliability

- Không mất dữ liệu đã commit local.
- Sync có thể resume/reconcile sau process restart.
- Retry idempotent.
- Error state có recovery path.

### 5.2. Security/privacy

- Token chỉ nằm trong Keychain hoặc secure credential provider.
- Local database/file được bảo vệ theo data sensitivity.
- Account scope được kiểm tra ở repository và API.
- Logs không chứa password, access token, note body hoặc private file path.
- Camera/photo permission được xin đúng lúc, giải thích rõ purpose.

### 5.3. Performance

- UI không thực hiện disk/network/image processing nặng trên main actor.
- List dùng lazy rendering/pagination khi dữ liệu lớn.
- Thumbnail được cache có giới hạn.
- Upload ảnh có giới hạn concurrency và kích thước theo product policy.

### 5.4. Accessibility/usability

- Dynamic Type không cắt nội dung quan trọng.
- VoiceOver đọc label, hint, value và trạng thái sync.
- Controls có hit target hợp lý.
- Color không phải tín hiệu duy nhất cho status.
- Keyboard focus và form navigation có thứ tự logic.

### 5.5. Baseline kỹ thuật cho bài thực hành

Để có một baseline nhất quán, project giả định iOS 17 trở lên, Swift 5.9 trở lên, SwiftUI cho app shell/UI, SwiftData cho local persistence ban đầu, URLSession cho network/transfer và XCTest cho unit/integration/UI automation.

Nếu cần hỗ trợ iOS thấp hơn, thay SwiftData bằng Core Data hoặc SQLite-backed repository mà vẫn giữ cùng NoteRepository/OutboxStore contract. Đây là lựa chọn kiến trúc, không thay đổi yêu cầu nghiệp vụ.

## 6. Kiến trúc ứng dụng iOS

### 6.1. Layering

```mermaid
flowchart TB
  UI["SwiftUI Views"]
  VM["@MainActor View Models"]
  USECASE["Domain Use Cases"]
  REPO["Repository Protocols"]
  LOCAL["SwiftData / File Store"]
  SYNC["Sync Engine / Outbox"]
  API["URLSession API Client"]
  KEY["Keychain Session Store"]
  OS["PhotosPicker / AVFoundation / BackgroundTasks"]
  UI --> VM
  VM --> USECASE
  USECASE --> REPO
  REPO --> LOCAL
  REPO --> SYNC
  SYNC --> API
  VM --> KEY
  VM --> OS
```

View không gọi trực tiếp URLSession, SwiftData context hoặc Keychain. View model điều phối UI state; use case chứa nghiệp vụ; repository quản lý persistence/sync; platform services bọc OS capabilities.

### 6.2. Feature boundaries

Gợi ý feature modules:

- Authentication.
- Notes list/detail/editor.
- Attachments/media.
- Sync status/conflict resolution.
- Settings/session.

Nếu project nhỏ, có thể bắt đầu trong một Xcode target với folder/module boundaries. Chỉ tách Swift Package/module khi dependency graph, build time hoặc ownership thực sự cần.

### 6.3. MVVM có kiểm soát

SwiftUI view nên declarative và nhẹ. ViewModel giữ presentation state và gọi use cases. Domain model không phụ thuộc SwiftUI. Repository không phụ thuộc ViewModel. Không tạo singleton service chứa mọi business logic.

### 6.4. Composition root

Khởi tạo concrete services tại app composition root: persistent container, Keychain session store, API client, note repository, outbox/sync coordinator, permission/media services và background scheduler.

Inject protocol vào feature factories. Test có thể thay concrete service bằng fake/in-memory implementations.

### 6.5. Project folder gợi ý

```text
FieldLog/
  App/
    FieldLogApp.swift
    AppDependencies.swift
    AppLifecycleCoordinator.swift
  Domain/
    Models/
    Repositories/
    UseCases/
    Policies/
  Data/
    Persistence/
    Network/
    Repositories/
    Sync/
    Migrations/
  Platform/
    Authentication/
    Media/
    Permissions/
    Background/
    Security/
  Features/
    Login/
    NotesList/
    NoteEditor/
    NoteDetail/
    SyncCenter/
    Settings/
  Resources/
  Tests/
    DomainTests/
    DataTests/
    PlatformTests/
    UITests/
```

Đây là cấu trúc tham khảo. Giữ target membership, test host, resource bundles và package dependencies rõ ràng.

## 7. Domain model và dữ liệu

### 7.1. Note entity

Domain model nên phản ánh nghiệp vụ, không mang persistence annotations:

```swift
struct FieldNote: Identifiable, Equatable, Sendable {
    let id: UUID
    let accountID: String
    var title: String
    var body: String
    var status: NoteStatus
    let createdAt: Date
    var updatedAt: Date
    var serverID: String?
    var serverRevision: Int?
    var syncState: SyncState
    var attachments: [Attachment]
}

enum NoteStatus: String, Codable, Sendable {
    case open
    case inProgress
    case done
}

enum SyncState: String, Codable, Sendable {
    case localOnly
    case pending
    case syncing
    case synced
    case conflict
    case failed
}
```

Đoạn code là bản phác thảo; Date/UUID/enum serialization cần được kiểm tra theo schema API thực tế. Không dùng UI color hoặc localized label làm giá trị lưu trữ.

### 7.2. Attachment metadata

Attachment record tối thiểu gồm:

- Attachment ID.
- Note ID và account ID.
- Local relative file key.
- Remote attachment ID nếu đã upload.
- MIME type và byte size.
- Width/height nếu là image.
- Checksum/content hash nếu server contract hỗ trợ.
- Upload state và retry metadata.
- Created timestamp.

Lưu metadata trong database; lưu bytes trong file storage. Không nhét ảnh lớn trực tiếp vào SwiftData model nếu không có lý do và profile chứng minh phù hợp.

### 7.3. Outbox operation

Mỗi mutation cần record bền vững:

```swift
struct OutboxOperation: Identifiable, Sendable {
    let id: UUID
    let accountID: String
    let aggregateID: UUID
    let kind: OperationKind
    let idempotencyKey: String
    let baseRevision: Int?
    let createdAt: Date
    var attemptCount: Int
    var nextAttemptAt: Date?
    var state: OperationState
}
```

Payload nên được version hóa và có schema rõ. Attachment upload có thể có operation riêng để note mutation không phải mang toàn bộ file bytes.

### 7.4. Tombstone

Xóa note offline cần giữ tombstone với note ID, account ID, base revision, deleted timestamp và operation ID. Chỉ purge theo policy sau server acknowledgement/retention. Nếu xóa record ngay, app sẽ không còn dữ kiện để đồng bộ delete.

### 7.5. Domain invariants

- Note luôn thuộc một account.
- Title sau trim không rỗng.
- Status chỉ nhận enum hợp lệ.
- Attachment phải tham chiếu note tồn tại hoặc một create operation đang pending.
- Mọi local mutation tạo revision/operation identity.
- Synced chỉ khi server ACK phù hợp.
- Conflict giữ đủ thông tin để người dùng xử lý.

## 8. Local persistence với SwiftData

### 8.1. Chọn persistence phù hợp

Baseline của bài dùng SwiftData trên iOS 17+. SwiftData tích hợp tốt với SwiftUI và hỗ trợ model/container/query. Tuy nhiên, không để domain phụ thuộc SwiftData. Nếu deployment target thấp hơn hoặc cần SQL/migration control sâu, dùng Core Data/SQLite adapter sau cùng repository contract.

### 8.2. Persistence model tách khỏi domain

```swift
import SwiftData

@Model
final class NoteRecord {
    @Attribute(.unique) var localID: UUID
    var accountID: String
    var title: String
    var bodyText: String
    var statusRaw: String
    var createdAt: Date
    var updatedAt: Date
    var serverID: String?
    var serverRevision: Int?
    var syncStateRaw: String
    var deletedAt: Date?

    init(
        localID: UUID,
        accountID: String,
        title: String,
        bodyText: String,
        statusRaw: String,
        createdAt: Date,
        updatedAt: Date
    ) {
        self.localID = localID
        self.accountID = accountID
        self.title = title
        self.bodyText = bodyText
        self.statusRaw = statusRaw
        self.createdAt = createdAt
        self.updatedAt = updatedAt
        self.syncStateRaw = "localOnly"
    }
}
```

Model chỉ minh họa trường dữ liệu; cần thêm migration/versioning, validation, relationships/index strategy và mapping sang domain model. Không cho View sửa trực tiếp model persistence nếu cần transaction/business rules.

### 8.3. Repository contract

```swift
protocol NoteRepository: Sendable {
    func observeNotes(
        accountID: String,
        query: NoteQuery
    ) async throws -> AsyncStream<[FieldNote]>

    func save(_ note: FieldNote) async throws
    func delete(noteID: UUID, accountID: String) async throws
    func find(noteID: UUID, accountID: String) async throws -> FieldNote?
}
```

Đây là contract gợi ý; cần chọn stream semantics rõ (snapshot, updates, termination). Repository kiểm account scope ở mọi query/mutation.

### 8.4. Transaction boundaries

Khi lưu note và tạo outbox operation, cần transaction nguyên tử hoặc cơ chế recovery tương đương:

```text
BEGIN TRANSACTION
  validate account scope
  upsert note
  set sync state = PENDING
  insert outbox operation
COMMIT
```

Nếu app crash sau khi note lưu nhưng trước khi outbox được ghi, note có thể không bao giờ sync. Nếu hai record cùng database, ghi trong một transaction. Nếu attachment file và DB không cùng transaction, dùng staging/commit protocol và orphan cleanup.

### 8.5. Query và performance

- Query theo account ID và deletedAt nil.
- Sort theo updatedAt/createdAt có tie-breaker ổn định.
- Pagination khi dataset lớn.
- Search index hoặc normalized search field nếu cần.
- Không load toàn bộ ảnh bytes khi render list.
- Dùng thumbnail cache bounded.
- Tránh SwiftData context được chia sẻ tùy tiện qua actor/thread.

### 8.6. Migration

Schema change cần:

1. Versioned model/schema.
2. Migration plan.
3. Fixture database của version cũ.
4. Tests cho field defaults/relationships/indices.
5. Rollback/recovery strategy nếu migration fail.
6. Kiểm outbox và attachment references sau migration.

Không xóa field hoặc đổi semantics chỉ vì code compile.

## 9. Repository, outbox và offline-first workflow

### 9.1. Local-first read path

UI subscribe vào local repository. Khi server response về, sync engine cập nhật local database; UI nhận snapshot mới qua observation. Không để mỗi màn hình tự gọi API và tự ghép local/remote arrays.

### 9.2. Mutation workflow

```mermaid
sequenceDiagram
  actor User
  participant UI as SwiftUI
  participant UC as SaveNoteUseCase
  participant DB as Local Database
  participant OB as Outbox
  participant SY as Sync Engine
  participant API as Server API
  User->>UI: Save note
  UI->>UC: execute(command)
  UC->>DB: validate and persist note
  UC->>OB: enqueue operation in transaction
  DB-->>UI: local snapshot updated
  SY->>OB: claim pending operation
  SY->>API: send idempotent mutation
  API-->>SY: ACK with server revision
  SY->>DB: mark synced and persist revision
  DB-->>UI: synced state
```

Đây là sequence logic. Transaction boundary giữa note và outbox phải được triển khai trong storage layer; server call không nằm trong local database transaction.

### 9.3. Outbox state machine

```text
PENDING -> CLAIMED -> SENT -> ACKNOWLEDGED
   |          |        |
   |          |        +-> RETRY_WAIT
   |          +-> PENDING (lease expired)
   +-> CANCELLED (only if operation is safe to discard)

SENT -> CONFLICT
SENT -> FAILED_PERMANENT
RETRY_WAIT -> PENDING when nextAttemptAt reached
```

State names có thể điều chỉnh, nhưng cần phân biệt retryable, permanent failure, conflict và operation đang được worker xử lý. Nếu process chết khi CLAIMED, lease/claim timeout giúp operation có thể được nhận lại.

### 9.4. Claim và concurrency

Chỉ một worker được claim cùng operation tại một thời điểm. Dùng transaction/lease/unique constraint phù hợp storage. Không dựa vào một biến in-memory vì process restart sẽ mất trạng thái.

### 9.5. Retry policy

- Retry network timeout, transient server errors và rate limiting theo policy.
- Respect Retry-After khi API cung cấp.
- Exponential backoff có jitter.
- Giới hạn attempt hoặc chuyển sang manual retry.
- Không retry lỗi validation/authorization vô hạn.
- Idempotency key giữ ổn định qua retry của cùng operation.

### 9.6. Idempotency

Operation ID/idempotency key phải được tạo trước lần gửi đầu tiên và persist. Nếu server đã commit nhưng response bị mất, lần retry dùng cùng key để server trả lại kết quả tương ứng thay vì tạo duplicate note/attachment.

### 9.7. Tombstone và ordering

Nếu create/update/delete cùng note pending, có thể coalesce operations theo rules rõ ràng. Không xóa create operation nếu server đã nhận và sau đó cần delete. Duy trì causal ordering theo aggregate hoặc dùng server revision/operation sequence. Test các thứ tự create → update → delete và retry.

## 10. API contract và sync protocol

### 10.1. Endpoint minh họa

| Method | Path minh họa | Ý nghĩa |
|---|---|---|
| POST | /v1/notes | Tạo note |
| GET | /v1/notes?cursor=... | Lấy delta |
| PATCH | /v1/notes/{id} | Cập nhật theo revision |
| DELETE | /v1/notes/{id} | Xóa/tombstone |
| POST | /v1/attachments | Upload attachment |
| GET | /v1/sync/changes?cursor=... | Đồng bộ thay đổi |

Paths là ví dụ, không phải backend API đã tồn tại. Backend contract phải định nghĩa auth, schema, status codes, idempotency, cursor semantics, pagination và conflict response.

### 10.2. Request metadata

Mutation có thể mang:

- Operation ID.
- Idempotency key.
- Account/session scope (token-derived server identity; không tin client-supplied owner).
- Client timestamp để audit, không dùng làm server ordering duy nhất.
- Base server revision.
- Payload schema version.
- Attachment checksum/size.

Server phải xác thực account từ credential và kiểm quyền trên resource.

### 10.3. Response metadata

Response ACK nên có server ID, server revision, canonical updated timestamp và operation correlation ID. Client chỉ đánh dấu operation synced khi response tương ứng operation đang xử lý và scope còn hợp lệ.

### 10.4. Cursor sync

Delta sync cần cursor opaque do server cấp. Persist cursor sau khi page được áp dụng local thành công. Nếu app crash giữa page:

- Nếu transaction local và cursor atomic, page được apply một lần.
- Nếu không atomic, operation apply phải idempotent và cursor chỉ advance sau commit.
- Không bỏ qua page khi response parse fail.

### 10.5. Network reachability

NWPathMonitor có thể gợi ý network path thay đổi, nhưng không chứng minh endpoint reachable hoặc request sẽ thành công. Gửi request thật, handle timeout/error, và retry theo policy. Không chặn sync vĩnh viễn chỉ vì monitor báo offline nếu request cần được thử theo user action.

### 10.6. Error mapping

| Kết quả | Domain meaning | UI/action |
|---|---|---|
| 2xx + valid ACK | Synced | Hiển thị trạng thái synced |
| 401 | Session expired/invalid | Re-auth theo policy |
| 403 | Không có quyền | Dừng retry, thông báo |
| 409/412 | Revision conflict | Giữ local và remote |
| 422 | Validation rejected | Hiển thị lỗi field/domain |
| 429 | Rate limited | Tôn trọng Retry-After |
| 5xx/timeout | Transient/uncertain | Retry idempotent |
| Decode/schema error | Contract mismatch | Ghi diagnostic, không đánh synced |

Không map mọi lỗi thành “Không có mạng”.

## 11. Conflict resolution và data consistency

### 11.1. Optimistic concurrency

Client gửi base revision đã đọc. Server chỉ accept update nếu revision hiện tại vẫn khớp. Nếu khác, trả conflict và dữ liệu/version cần thiết. Cơ chế này ngăn một thiết bị ghi đè update mới từ thiết bị khác mà không biết.

### 11.2. Conflict state

Lưu:

- Local draft/pending payload.
- Latest remote snapshot.
- Base revision của local edit.
- Server revision mới.
- Operation ID.
- Conflict timestamp/reason.

Không overwrite local draft khi nhận remote delta nếu note đang dirty.

### 11.3. Resolution policy

MVP có thể yêu cầu người dùng:

- Giữ bản của tôi và tạo update mới dựa trên revision mới.
- Dùng bản server.
- Mở màn hình so sánh/chỉnh sửa rồi lưu phiên bản hợp nhất.

Không dùng last-write-wins theo device clock nếu nghiệp vụ không chấp nhận mất dữ liệu.

### 11.4. Field-level merge

Có thể tự merge trường không xung đột, ví dụ một thiết bị đổi status còn thiết bị khác đổi title, nhưng chỉ khi server/domain định nghĩa field independence. Body text thường cần review hoặc merge strategy chuyên biệt.

### 11.5. Multi-device test

Test hai clients cùng edit một note từ revision N:

1. Client A cập nhật title.
2. Client B cập nhật body từ snapshot cũ.
3. Server nhận A và tăng revision.
4. Server từ chối B với conflict.
5. B giữ local draft, tải remote và trình bày resolution.

### 11.6. Account isolation

Mọi repository query/outbox claim phải filter account ID. Khi logout:

- Stop sync worker của session.
- Fence callback theo session generation.
- Xóa hoặc khóa dữ liệu local theo retention policy.
- Không xóa operation của account cũ một cách tùy tiện nếu cần logout recovery; dữ liệu đó phải inaccessible cho account mới.
- Khi login account khác, không hiển thị records/attachments của account cũ.

## 12. Authentication, Keychain và session safety

### 12.1. Authentication boundary

Auth service chịu trách nhiệm bắt đầu login flow, nhận/refresh token theo server protocol, lưu credential an toàn, trả Session model đã xác thực, logout/revoke nếu backend hỗ trợ và phát session generation khi identity đổi. Không để ViewModel giữ raw password/token lâu hơn cần thiết. Không log request headers.

### 12.2. Keychain

Keychain phù hợp lưu secret như refresh token hoặc credential cần bảo vệ. Chọn accessibility class theo use case và background access policy. Nếu token cần đọc khi device locked để xử lý background transfer, phải cân nhắc security requirement và Keychain accessibility; không tự hạ bảo vệ chỉ để job chạy.

```swift
protocol SecureTokenStore: Sendable {
    func readRefreshToken() async throws -> Data?
    func saveRefreshToken(_ data: Data) async throws
    func deleteRefreshToken() async throws
}
```

Implementation thật dùng Security framework; unit tests inject fake. Keychain errors cần map sang domain error ổn định.

### 12.3. Session generation

Mỗi lần login/logout hoặc identity đổi, tăng session generation. Operation gắn generation tại thời điểm tạo. Callback chỉ được áp dụng nếu generation vẫn khớp và account scope hợp lệ. Generation là guard phía client, không thay server authorization.

### 12.4. Logout workflow

1. Chặn tạo operation mới.
2. Tăng session generation để fence callback cũ.
3. Cancel in-flight requests theo policy.
4. Stop session-scoped sync/background coordination.
5. Xóa token khỏi Keychain theo contract.
6. Khóa/xóa local data theo retention policy.
7. Clear UI state/navigation.
8. Reconcile operations đã commit server nhưng response chưa về nếu user đăng nhập lại.

Logout không được chỉ xóa màn hình login trong khi upload worker cũ vẫn gửi dữ liệu.

### 12.5. Authentication flow

Nếu dùng OAuth/OIDC, ưu tiên system browser/authentication session theo provider requirement thay vì tự nhúng password form trong WebView. Redirect URI, PKCE, state/nonce và token validation cần tuân provider protocol. Bài thực hành có thể dùng test auth service nhưng không được hardcode production secret.

## 13. PhotosPicker, camera và attachment storage

### 13.1. Chọn ảnh từ thư viện

SwiftUI PhotosPicker phù hợp cho user-selected media và có thể tránh yêu cầu quyền đọc toàn bộ photo library trong nhiều use cases. App chỉ nên xử lý asset mà người dùng chọn; không xin quyền rộng nếu không cần. Kiểm tra cancellation, unsupported format, large image và decoding failure.

### 13.2. Camera capture

Nếu cần camera custom, AVFoundation quản lý capture session/device/input/output. Cần NSCameraUsageDescription trong Info.plist, kiểm authorization trước khi cấu hình capture, mở camera sau user intent, configure/start/stop session trên queue/actor phù hợp, không block main thread, stop/release session khi owner kết thúc và handle camera unavailable/interruption.

Không yêu cầu microphone permission nếu MVP chỉ chụp ảnh tĩnh.

### 13.3. Photo selection flow

```mermaid
sequenceDiagram
  actor User
  participant UI as SwiftUI
  participant Picker as PhotosPicker
  participant Store as AttachmentStore
  participant DB as Local Database
  User->>UI: Select photo
  UI->>Picker: Present picker
  Picker-->>UI: Selected transferable item
  UI->>Store: Import/copy to sandbox
  Store-->>UI: Stable local asset ID
  UI->>DB: Attach metadata to note
  DB-->>UI: Local note updated
```

Nếu import file thành công nhưng DB transaction fail, cần xóa orphan file hoặc ghi staging record để cleanup/recovery.

### 13.4. AttachmentStore contract

```swift
struct LocalAsset: Sendable {
    let id: UUID
    let relativePath: String
    let contentType: String
    let byteCount: Int64
}

protocol AttachmentStore: Sendable {
    func importImage(data: Data, accountID: String) async throws -> LocalAsset
    func read(assetID: UUID, accountID: String) async throws -> Data
    func delete(assetID: UUID, accountID: String) async throws
}
```

Trong production, cân nhắc streaming/file URL thay vì load toàn bộ Data vào memory. API cần ownership và size limits rõ ràng.

### 13.5. File layout

```text
Application Support/
  FieldLog/
    Accounts/
      <opaque-account-key>/
        Attachments/
          <asset-id>.jpg
        Thumbnails/
          <asset-id>.jpg
        Staging/
```

Đây là layout logic. Không dùng raw email/user name trong đường dẫn. Store relative path/opaque ID trong database; resolve dưới app sandbox và validate path.

### 13.6. File protection và backup

Chọn Data Protection class phù hợp mức nhạy cảm và background access requirement. Quyết định file có được backup lên iCloud hay không theo product/privacy policy. Không đặt sensitive temporary data vào Caches nếu cần durability. Caches có thể bị OS xóa; Application Support/Documents có semantics khác nhau.

### 13.7. Image processing

Resize/compress trước upload theo quality policy. Xóa EXIF/location metadata nếu product không cần. Tạo thumbnail để list không decode full-size image. Chạy decode/resize trên background execution context; giới hạn concurrent processing và memory.

### 13.8. Cleanup orphan files

Có thể xảy ra file đã copy nhưng DB insert fail, hoặc DB record tồn tại nhưng file bị mất. Có reconciliation job: tìm staging files quá hạn, so asset records với file existence, xóa orphan theo retention policy, mark missing asset thành recoverable error và không xóa file đang được upload/borrow bởi operation active.

## 14. Permission, privacy và user consent

### 14.1. Xin quyền đúng thời điểm

Chỉ xin camera khi user chọn chụp ảnh. Nếu chỉ dùng PhotosPicker cho ảnh được chọn, không tự động xin full photo library access. Purpose string phải giải thích cụ thể giá trị cho người dùng.

### 14.2. Usage descriptions

Nếu dùng camera, khai báo NSCameraUsageDescription. Nếu feature sau này dùng microphone/location/photo library API có yêu cầu authorization, khai báo purpose string tương ứng. Không khai báo quyền không dùng; không dùng purpose text chung chung.

### 14.3. Authorization states

Không mô hình hóa mọi permission thành boolean. Phân biệt not determined, authorized, denied, restricted và limited nếu API cung cấp. Khi user quay lại từ Settings, đọc lại state; không tin snapshot cũ.

### 14.4. Permission denial UX

- Giải thích feature bị ảnh hưởng.
- Cho phép dùng PhotosPicker nếu camera bị denied và picker vẫn khả dụng.
- Cung cấp nút mở Settings khi phù hợp.
- Không lặp permission prompt sau denial nếu OS không hiển thị prompt nữa.
- Không chặn các phần app không cần capability đó.

### 14.5. Data minimization

Chỉ thu thập note/ảnh cần cho nghiệp vụ. Không tự thêm location tracking. Không ghi ảnh/nội dung note/token vào analytics hoặc crash breadcrumbs. Diagnostic events chỉ chứa stable error code, operation ID đã redacted và app version.

### 14.6. Privacy review

Kiểm purpose strings, privacy manifest/required reason API declarations nếu SDK/app dùng API thuộc diện yêu cầu, third-party SDK data collection và App Store privacy disclosures theo policy hiện hành. Không tự tuyên bố privacy label chỉ từ code; đối chiếu SDK và data flows thực tế.

## 15. Swift concurrency, actors và lifecycle

### 15.1. MainActor

SwiftUI presentation state nên được cập nhật trên MainActor. Network, database, image processing không nên block main thread. Có thể đánh dấu ViewModel @MainActor và inject actor-isolated services phù hợp.

```swift
@MainActor
final class NotesViewModel: ObservableObject {
    @Published private(set) var notes: [FieldNote] = []
    @Published private(set) var isLoading = false

    private let repository: NoteRepository

    init(repository: NoteRepository) {
        self.repository = repository
    }

    func refresh(accountID: String) async {
        isLoading = true
        defer { isLoading = false }
        do {
            notes = try await repository.loadSnapshot(accountID: accountID)
        } catch {
            // Map to a user-safe presentation error.
        }
    }
}
```

Ví dụ yêu cầu NoteRepository có loadSnapshot và model Sendable phù hợp. Không catch rồi bỏ qua error mà không cập nhật UI state/diagnostics trong implementation thật.

### 15.2. Actor cho mutable shared state

Sync engine, token refresh coordinator hoặc upload scheduler có thể dùng actor để tuần tự hóa mutable state. Actor isolation không tự làm operation idempotent; vẫn cần persisted operation ID, revision và transaction.

### 15.3. Cancellation

Swift Task cancellation là cooperative. Khi view biến mất hoặc user logout, cancel task phù hợp; service phải check cancellation và map xuống URLSession/underlying operation khi hỗ trợ. Callback-based native APIs cần continuation lifecycle và late callback fencing.

### 15.4. View lifetime không phải operation lifetime

Task gắn với SwiftUI view có thể bị cancel khi view lifecycle thay đổi theo API. Upload cần tiếp tục sau khi editor đóng thì phải thuộc upload coordinator/session scope, không thuộc view task. Ngược lại, search suggestion task có thể cancel khi query thay đổi.

### 15.5. App/scene lifecycle

Scene phase có thể báo active/inactive/background cho UI policy, nhưng không đảm bảo app có thời gian chạy mọi cleanup. Persist state trước khi cần; background execution do OS cấp có giới hạn. Không dựa một callback cuối để ghi toàn bộ dữ liệu.

### 15.6. Avoid retain cycles

Closures/delegates/subscriptions có thể giữ ViewModel hoặc controller. Unsubscribe khi owner kết thúc, dùng capture semantics phù hợp và kiểm object graph khi nghi leak. Weak reference không thay stop camera/close file/cancel task.

## 16. Background sync và upload trên iOS

### 16.1. Background work không có exact schedule guarantee

iOS quyết định khi nào cấp thời gian chạy cho background tasks dựa trên system policy, battery, usage và conditions. App không được hứa “sync đúng mỗi 15 phút”. Thiết kế theo eventual progress, idempotency, retry và foreground reconciliation.

### 16.2. Chọn API theo loại công việc

| Nhu cầu | API/hướng tiếp cận | Lưu ý |
|---|---|---|
| Upload/download file dài | Background URLSession | Transfer có thể tiếp tục khi app suspended/terminated theo configuration/system rules |
| Deferred refresh | BGAppRefreshTask | Best effort, thời điểm do OS |
| Processing dài hơn khi được schedule | BGProcessingTask | Cần đăng ký identifier/entitlement/config phù hợp |
| Work khi app foreground | Task/actor + URLSession | Owner/cancellation rõ |
| User-triggered short action | Foreground request | Không cần background scheduler nếu hoàn tất nhanh |

Chọn API theo actual transfer/processing requirements. BGTaskScheduler không thay background URLSession cho file transfer dài.

### 16.3. Background URLSession

Với file upload/download cần background transfer: dùng background configuration/identifier ổn định, persist mapping giữa task identifier và outbox operation, reattach delegate/events khi app được khởi chạy lại, handle authentication/session expiry, temporary file lifecycle và file protection; chỉ ACK operation khi server xác nhận; reconcile nếu task complete nhưng app chưa persist result.

Không giả transfer luôn tiếp tục trong mọi trạng thái network/power/OS.

### 16.4. BGTaskScheduler

Đăng ký permitted task identifiers và configure capabilities đúng. Task handler cần check expiration/cancellation, persist progress và complete task đúng contract. Scheduling request chỉ là yêu cầu; OS có thể trì hoãn hoặc không cấp thời gian như mong muốn.

### 16.5. Foreground sync

Khi app active, có thể ưu tiên drain outbox theo batch/concurrency limit. Khi app chuyển background, persist state và để OS-managed transfer tiếp tục nếu phù hợp. Khi app active lại, reconcile pending/claimed/in-flight operations.

### 16.6. Network changes

NWPathMonitor giúp quan sát path changes, nhưng không bảo đảm endpoint reachable. Retry theo kết quả request thực tế. Không tạo nhiều concurrent sync workers khi Wi-Fi/cellular state thay đổi liên tục.

### 16.7. Battery/data policy

Batch requests, giới hạn concurrency, compress media và respect user settings. Có thể hoãn upload lớn khi Low Data Mode hoặc power constraints nếu product policy quy định; không tự giả OS sẽ chạy job ngay khi điều kiện đổi.

## 17. Navigation, forms và giao diện SwiftUI

### 17.1. App navigation

MVP có các flow:

1. Launch → kiểm session → Login hoặc Notes List.
2. Notes List → Note Detail.
3. Notes List → Create Note.
4. Note Detail → Edit Note.
5. Note Editor → Add Attachment.
6. Sync Center → xem pending/conflict/failed operations.
7. Settings → session/logout.

NavigationStack và typed routes có thể dùng để quản lý navigation state. Không truyền toàn bộ model persistence giữa screens; truyền stable ID và load qua repository để tránh stale object.

### 17.2. SwiftUI state ownership

- View giữ state ngắn hạn cho presentation control.
- ViewModel/observable model giữ feature state.
- Repository sở hữu persisted state.
- Session manager sở hữu auth state.
- Sync coordinator sở hữu background sync state.

Không dùng @State để giữ token hoặc toàn bộ database. Không để ViewModel tồn tại vô hạn nếu state gắn account/session.

### 17.3. Form validation

Note editor:

- Title required sau trim.
- Body optional.
- Status picker có label rõ.
- Save disabled khi validation fail hoặc operation đang commit.
- Validation error gắn với field cụ thể.
- Unsaved changes có discard confirmation.

Validation domain cần ở use case; UI validation chỉ hỗ trợ phản hồi tức thời. Server vẫn validate độc lập.

### 17.4. Search và filter

Search nên debounce hợp lý, cancel query cũ khi text thay đổi và tránh update UI từ stale result. Filter status phải có empty state và clear action. Search local database trước; không gửi query note content lên analytics.

### 17.5. Loading/empty/error/sync states

Mỗi screen cần định nghĩa:

- Initial loading.
- Empty first-use.
- Empty search result.
- Content with pending sync.
- Partial failure (ví dụ ảnh upload fail nhưng note đã lưu).
- Conflict requiring user action.
- Offline but usable.
- Session expired.

Không dùng một spinner vô hạn cho mọi lỗi.

### 17.6. Accessibility

- Dùng native controls khi phù hợp.
- Gán accessibilityLabel/hint/value cho custom controls.
- Status có text label, icon và accessibility value; không chỉ màu.
- Dynamic Type hỗ trợ cỡ chữ lớn.
- VoiceOver focus không nhảy bất ngờ khi sync state đổi.
- Hình ảnh có mô tả nếu mang ý nghĩa nghiệp vụ.
- Test Reduce Motion/contrast và keyboard navigation nếu thuộc target.

### 17.7. Localization

Đưa UI strings vào String Catalog/localization resources. Không hardcode text tiếng Việt trong domain/error enum. Lưu enum raw values ổn định; localize tại presentation layer. Test long strings, date/time, number formatting và layout expansion.

### 17.8. Platform consistency

Giữ cùng task completion, validation, sync/conflict semantics và error meaning với client khác. Cho phép iOS dùng navigation gestures, sheet, context menu, picker và native form controls phù hợp. Consistency là consistency nghiệp vụ, không phải pixel-identical UI.

## 18. Error handling, observability và diagnostics

### 18.1. Error taxonomy

Phân biệt:

- Validation error.
- Authentication/session error.
- Authorization error.
- Network/transient error.
- Server conflict.
- Storage/disk error.
- Permission denied/restricted.
- Unsupported capability.
- Cancellation.
- Unexpected/internal error.

Mỗi loại có retryability và recovery action riêng.

### 18.2. User-facing message

Message cần nói người dùng có thể làm gì: thử lại, đăng nhập lại, mở Settings, giải quyết conflict hoặc giải phóng dung lượng. Không hiển thị raw exception, HTTP body, file path hoặc token.

### 18.3. Structured diagnostics

Event có thể gồm app version, OS version, feature, operation ID đã redacted, sync state, error code và provider. Không đưa note title/body, ảnh, email, auth token hoặc precise location vào log mặc định.

### 18.4. Sync observability

Theo dõi:

- Pending operation count.
- Oldest pending age.
- Retry attempts.
- Conflict count.
- Upload failure rate.
- Background transfer completion/failure.
- Queue drain duration.
- Orphan/missing attachment count.

Metrics cần denominator/cohort để hiểu đúng; không chỉ ghi tổng lỗi.

### 18.5. Crash and hang diagnostics

Bật crash reporting theo privacy policy; scrub sensitive data. Theo dõi launch time, main-thread hangs, memory pressure và termination reason nếu có. Không ghi nội dung note để tái hiện crash; dùng synthetic fixture hoặc redacted operation metadata.

### 18.6. Recovery actions

Với lỗi storage, không tự xóa database. Với auth expired, dừng sync và yêu cầu re-auth. Với conflict, giữ cả hai phiên bản. Với attachment missing, hiển thị recoverable state và cho phép chọn lại file nếu policy cho phép.

## 19. Chiến lược kiểm thử cho project

### 19.1. Test pyramid

| Lớp | Phạm vi | Ví dụ |
|---|---|---|
| Unit | Domain/value/policy | Validation, reducer, retry |
| Repository | Persistence/outbox | Transaction, account filter |
| Integration | URLSession/SwiftData/Keychain/AVFoundation adapters | Request mapping, database reopen |
| Lifecycle | App/scene/background/resource | Resume, logout, permission revoke |
| UI automation | User journeys | Login, create note, attach photo |
| Device | Hardware/OS behavior | Camera, background upload, VoiceOver |

Đặt nhiều test ở unit/contract layer để nhanh; giữ integration/device tests cho behavior chỉ native runtime mới chứng minh được.

### 19.2. Unit tests

Test:

- Title validation.
- Note state transitions.
- Account scope policy.
- Sync status mapping.
- Conflict resolver.
- Retry/backoff calculation.
- Idempotency key reuse.
- Session generation fencing.
- Attachment metadata validation.

Inject Clock/UUID/random/backoff policy để test deterministic.

### 19.3. Persistence tests

- SwiftData in-memory container cho logic nhanh.
- Disk-backed container cho reopen/durability.
- Migration fixtures cho schema cũ.
- Transaction atomicity cho note + outbox.
- Account filtering.
- Tombstone retention.
- File/database consistency.

In-memory test không thay disk-backed integration test.

### 19.4. Networking tests

Dùng URLProtocol stub hoặc mock transport abstraction để kiểm request/response, headers, error mapping, retry, cancellation và decoding. Test server integration riêng cho auth/idempotency/conflict. Không gọi production endpoint trong automated tests.

### 19.5. Keychain tests

Test read/write/delete, access control, item not found, locked device/error mapping và logout cleanup. Dùng isolated test service/account và dọn item sau test. Không dùng production keychain namespace.

### 19.6. Media tests

Test picker cancellation, invalid format, large image, file copy failure, thumbnail generation, metadata cleanup, orphan file reconciliation và permission denial. Camera capture cần simulator/device test phù hợp.

### 19.7. UI tests

XCUITest critical journeys:

- Login success/failure.
- Create/edit/delete note.
- Search/filter.
- Add photo.
- Offline pending state.
- Sync success/failure.
- Conflict resolution.
- Logout/account isolation.

Dùng launch arguments/environment để seed test state; không phụ thuộc backend production.

### 19.8. Lifecycle tests

Test app background/foreground, scene transition, force quit/relaunch, permission revoke, network change, memory pressure và background URLSession reattachment. Phân biệt simulator limitations với physical device requirements.

### 19.9. Accessibility tests

Kiểm VoiceOver labels/focus, Dynamic Type, contrast, Reduce Motion và keyboard flow. Automated accessibility audit hỗ trợ nhưng không thay user task testing với assistive technology.

### 19.10. Test evidence

Mỗi test report ghi build, commit, iOS version, device/simulator, Xcode, test plan, expected/observed, status, logs/screenshot/video đã scrub và limitation. Test chưa chạy phải ghi NOT_RUN/BLOCKED.

## 20. Ma trận 80 ca kiểm thử FieldLog iOS

Các mã **IOSP-01…IOSP-80** là test designs cho project, chưa được thực thi. Trạng thái mặc định là **NOT_RUN**. Mỗi ca cần ghi target, OS/device, app build, expected/observed và evidence. Chỉ đánh PASS khi test đã chạy trên môi trường phù hợp.

### 20.1. Domain, account và note workflow (IOSP-01…IOSP-16)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **IOSP-01** | Title chỉ có whitespace | Validation từ chối |
| **IOSP-02** | Title có leading/trailing spaces | Normalize theo contract |
| **IOSP-03** | Body rỗng | Cho phép lưu |
| **IOSP-04** | Unicode/emoji trong title/body | Không mất ký tự |
| **IOSP-05** | Status chuyển OPEN → DONE | State hợp lệ |
| **IOSP-06** | Status raw value không hợp lệ | Decode/migration xử lý an toàn |
| **IOSP-07** | Tạo note offline | Local commit thành công |
| **IOSP-08** | Sửa note offline | Mutation mới được enqueue |
| **IOSP-09** | Xóa note offline | Tombstone được tạo |
| **IOSP-10** | App relaunch sau local save | Note vẫn tồn tại |
| **IOSP-11** | Search không có kết quả | Empty state rõ ràng |
| **IOSP-12** | Search/filter đồng thời | Kết quả nhất quán |
| **IOSP-13** | Account A truy vấn dữ liệu B | Không trả record B |
| **IOSP-14** | Logout trong lúc query | Callback cũ bị fence |
| **IOSP-15** | Login account khác | Không hiển thị dữ liệu account trước |
| **IOSP-16** | Session expired | Sync dừng và yêu cầu re-auth |

### 20.2. Persistence, outbox và migration (IOSP-17…IOSP-32)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **IOSP-17** | Note và outbox save | Cùng transaction/atomic recovery |
| **IOSP-18** | Crash giữa save | Không mất note hoặc orphan mutation |
| **IOSP-19** | Duplicate outbox operation ID | Constraint/invariant ngăn duplicate |
| **IOSP-20** | Claim cùng operation đồng thời | Chỉ một worker sở hữu lease |
| **IOSP-21** | Worker chết khi CLAIMED | Lease expiry cho phép retry |
| **IOSP-22** | Tombstone chưa ACK | Không purge sớm |
| **IOSP-23** | Create → update → delete pending | Ordering/coalescing đúng |
| **IOSP-24** | Database reopen | Data đã commit còn nguyên |
| **IOSP-25** | Disk full khi save | Error rõ, không báo success |
| **IOSP-26** | Migration schema cũ | Field/default/relationship đúng |
| **IOSP-27** | Migration fail | Recovery không để state nửa cập nhật |
| **IOSP-28** | Account A/B cùng database | Query luôn filter account |
| **IOSP-29** | Corrupt record | App không crash toàn bộ; diagnostic rõ |
| **IOSP-30** | Sort cùng timestamp | Tie-breaker ổn định |
| **IOSP-31** | Large note list | Query/pagination không block UI |
| **IOSP-32** | Delete account data theo policy | Records/files được xử lý đúng scope |

### 20.3. Networking, sync và conflict (IOSP-33…IOSP-48)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **IOSP-33** | HTTP create success | Server ID/revision được persist |
| **IOSP-34** | Timeout trước response | Operation giữ idempotency key |
| **IOSP-35** | Server commit, response lost | Retry không tạo duplicate |
| **IOSP-36** | HTTP 401 | Session/auth recovery |
| **IOSP-37** | HTTP 403 | Không retry vô hạn |
| **IOSP-38** | HTTP 409/412 | Conflict state được tạo |
| **IOSP-39** | HTTP 422 | Validation error map đúng |
| **IOSP-40** | HTTP 429 | Tôn trọng Retry-After |
| **IOSP-41** | HTTP 5xx | Retry/backoff policy |
| **IOSP-42** | Malformed JSON | Không đánh synced |
| **IOSP-43** | Delta cursor page | Cursor chỉ advance sau local apply |
| **IOSP-44** | Crash khi apply page | Reapply idempotent/transaction safe |
| **IOSP-45** | Concurrent edit trên hai devices | Stale revision bị reject |
| **IOSP-46** | Conflict resolution giữ local | Không mất draft |
| **IOSP-47** | Remote delete trong khi local dirty | Conflict/deletion policy rõ |
| **IOSP-48** | Network path báo online nhưng endpoint fail | Request error vẫn được xử lý |

### 20.4. Media, permissions và security (IOSP-49…IOSP-60)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **IOSP-49** | PhotosPicker chọn ảnh | Asset import thành công |
| **IOSP-50** | User cancel picker | Không tạo attachment |
| **IOSP-51** | Unsupported image type | Error có thể hành động |
| **IOSP-52** | Large image | Memory bounded, resize policy |
| **IOSP-53** | Copy file success, DB fail | Orphan cleanup/recovery |
| **IOSP-54** | DB record có file missing | Recoverable missing asset state |
| **IOSP-55** | Camera permission denied | Không mở capture session |
| **IOSP-56** | Camera permission revoked | Session dừng/recheck state |
| **IOSP-57** | Camera interruption/unavailable | UI/error state rõ |
| **IOSP-58** | EXIF chứa location | Metadata scrub theo policy |
| **IOSP-59** | Token trong diagnostics | Không xuất hiện trong logs |
| **IOSP-60** | Account A truy cập asset B | Access bị từ chối |

### 20.5. Lifecycle, background và concurrency (IOSP-61…IOSP-72)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **IOSP-61** | App background khi note dirty | State persist theo policy |
| **IOSP-62** | App force quit | Không giả có cleanup callback |
| **IOSP-63** | Relaunch với pending outbox | Operation được reconcile |
| **IOSP-64** | Background URLSession completes | Task được map về operation |
| **IOSP-65** | Transfer callback đến sau logout | Callback bị fence/account isolation |
| **IOSP-66** | BGTask expiration | Progress persist/cancel an toàn |
| **IOSP-67** | App foreground lại | Outbox reconcile |
| **IOSP-68** | Hai sync triggers cùng lúc | Chỉ một claim/worker theo policy |
| **IOSP-69** | Cancel upload | Native transfer cancel hoặc state rõ |
| **IOSP-70** | SwiftUI view disappears | View-scoped task cancel |
| **IOSP-71** | Search query đổi liên tục | Stale result không ghi đè query mới |
| **IOSP-72** | Actor concurrency stress | Không corrupt shared state |

### 20.6. UI, accessibility, release và observability (IOSP-73…IOSP-80)

| Mã | Tình huống | Kỳ vọng | Lớp |
|---|---|---|---|
| **IOSP-73** | Dynamic Type lớn | Nội dung và controls usable |
| **IOSP-74** | VoiceOver notes list/editor | Labels/focus order đúng |
| **IOSP-75** | Status color disabled/low contrast | Text/icon vẫn truyền đạt |
| **IOSP-76** | Empty/loading/error states | Không spinner vô hạn |
| **IOSP-77** | TestFlight install/update | Signing/build/version đúng |
| **IOSP-78** | App launch sau upgrade | Migration và session ổn |
| **IOSP-79** | Crash/sync diagnostics | Không lộ PII/secrets |
| **IOSP-80** | Release candidate gate | Critical tests/evidence đầy đủ |

### 20.7. Mẫu ghi kết quả

```text
TEST ID: IOSP-xx
COMMIT / BUILD: [...]
DEVICE / SIMULATOR / iOS: [...]
XCODE / SWIFT: [...]
FEATURE / OPERATION ID: [...]
EXPECTED: [...]
OBSERVED: [...]
STATUS: PASS / FAIL / NOT_RUN / BLOCKED / N/A
EVIDENCE: XCTest report, xcresult, sanitized logs, screenshot/video
LIMITATION / OWNER: [...]
```

Không đánh PASS cho test design chưa chạy. Test simulator không thay physical device evidence cho camera, background scheduling, power hoặc hardware-specific behavior.

## 21. Các giai đoạn triển khai dự án

### 21.1. Milestone 0 — Scope và architecture decision

Deliverables:

- Project brief và user stories.
- Domain glossary.
- API contract draft.
- Deployment target/toolchain baseline.
- Architecture Decision Record (ADR).
- Risk register.

Exit criteria: team hiểu MVP, data ownership, offline behavior và native capabilities cần dùng.

### 21.2. Milestone 1 — App shell và session

Thực hiện:

- Tạo Xcode project, bundle ID và build configurations.
- SwiftUI app entry/navigation shell.
- Dependency composition root.
- Login/session abstraction.
- Keychain adapter và logout fencing.

Exit criteria: login/logout/relaunch flow chạy trên simulator; secrets không nằm trong logs.

### 21.3. Milestone 2 — Notes và local persistence

Thực hiện:

- Domain model/use cases.
- SwiftData models/repository.
- Notes list/detail/editor.
- Validation/search/filter.
- Transactional outbox insertion.

Exit criteria: CRUD hoạt động offline và dữ liệu tồn tại sau app relaunch.

### 21.4. Milestone 3 — Media attachments

Thực hiện:

- PhotosPicker import.
- Camera flow nếu MVP cần chụp trực tiếp.
- AttachmentStore/file protection.
- Thumbnail generation.
- Orphan file cleanup.

Exit criteria: ảnh gắn đúng note/account, hiển thị sau relaunch và cancel không để file rác.

### 21.5. Milestone 4 — Sync engine

Thực hiện:

- URLSession API client.
- Outbox claim/lease/retry.
- Idempotency keys.
- Cursor sync.
- Conflict state/resolution.
- Session/account fencing.

Exit criteria: offline mutation sync được; retry không tạo duplicate; conflict giữ local draft.

### 21.6. Milestone 5 — Background/lifecycle

Thực hiện:

- Background URLSession nếu cần transfer.
- BGTaskScheduler cho deferred processing phù hợp.
- App/scene lifecycle integration.
- Relaunch/reconciliation.
- Permission revoke/interruption handling.

Exit criteria: background behavior được kiểm theo OS guarantees; process death không làm mất durable operations.

### 21.7. Milestone 6 — Quality and accessibility

Thực hiện:

- Unit/contract/integration/UI tests.
- VoiceOver/Dynamic Type.
- Performance/memory profiling.
- Crash/error diagnostics.
- Security/privacy review.

Exit criteria: critical acceptance criteria pass trên simulator và device targets phù hợp.

### 21.8. Milestone 7 — Release

Thực hiện:

- Signing, capabilities, entitlements.
- Archive/release build.
- TestFlight internal/external testing.
- App Store metadata/privacy disclosures.
- Monitoring/rollback/support runbook.

Exit criteria: release candidate được kiểm, owner và post-release monitoring được phân công.

## 22. Definition of Done và acceptance checklist

### 22.1. Product behavior

- [ ] User login/logout theo contract.
- [ ] CRUD notes hoạt động.
- [ ] Search/filter hoạt động.
- [ ] Attach photo/camera flow hoạt động theo scope.
- [ ] Offline read/create/update/delete hoạt động.
- [ ] Sync state rõ ràng.
- [ ] Conflict không silent overwrite.
- [ ] Account isolation được kiểm.

### 22.2. Engineering

- [ ] Domain không phụ thuộc SwiftUI/SwiftData/URLSession.
- [ ] Persistence/outbox transaction/recovery được kiểm.
- [ ] API errors và retry semantics được định nghĩa.
- [ ] Cancellation và lifecycle ownership rõ.
- [ ] Keychain/file protection phù hợp.
- [ ] Background work tôn trọng OS scheduling.
- [ ] No secrets/PII trong logs.

### 22.3. Quality

- [ ] Unit/contract tests pass.
- [ ] Persistence/network/platform integration tests pass.
- [ ] Critical UI tests pass.
- [ ] VoiceOver/Dynamic Type review hoàn tất.
- [ ] Performance/memory profile trong budget đã định.
- [ ] Device-specific tests có evidence hoặc limitation được duyệt.

### 22.4. Release

- [ ] Bundle ID/version/build number đúng.
- [ ] Signing/provisioning/entitlements đúng.
- [ ] Usage descriptions khớp capability thực tế.
- [ ] Privacy review và App Store disclosures được kiểm.
- [ ] TestFlight smoke/regression pass.
- [ ] Crash/sync telemetry và support runbook sẵn sàng.
- [ ] Rollback/disable strategy cho risky sync behavior.

## 23. Deliverables của người học

Nộp:

1. Xcode project/source code.
2. README cách build/run/test.
3. Architecture diagram và ADR.
4. Domain/API contract và sample fixtures.
5. Local schema/migration notes.
6. Test plan và XCTest reports.
7. Screenshots/video của critical user journeys đã scrub.
8. Accessibility review.
9. CI workflow và build evidence.
10. TestFlight/release checklist hoặc release simulation.
11. Risk register và known limitations.
12. Demo script giải thích trade-offs native iOS so với shared implementation.

Không nộp credentials, production data, signing private keys hoặc user media.

## 24. Rubric đánh giá

| Tiêu chí | Trọng số | Bằng chứng |
|---|---:|---|
| Đúng nghiệp vụ và acceptance criteria | 20% | User journeys, offline behavior, conflict |
| Kiến trúc và separation of concerns | 15% | Domain/repository/platform boundaries |
| Persistence và sync correctness | 20% | Transaction, outbox, idempotency, revision |
| Native iOS integration | 15% | SwiftUI, Keychain, PhotosPicker/camera, lifecycle |
| Testing và diagnostics | 15% | Unit/integration/UI reports, test quality |
| Accessibility/security/reliability | 10% | Review evidence và remediation |
| Documentation/demo | 5% | README, ADR, trade-off explanation |

Hard gates: account isolation, no credential leakage, no data loss đã biết, no silent conflict overwrite và no release với critical permission/security defect. Điểm số không bù hard gate fail.

## 25. Mở rộng sau MVP

- Push notification báo server changes (không coi push là source of truth).
- Conflict UI có field-level comparison.
- Search indexing nâng cao.
- Attachment upload resume/chunking.
- Biometric unlock cho local app access theo policy.
- Widgets/App Intents nếu có use case.
- iPad adaptive layout/multi-window.
- Localization/RTL mở rộng.
- Export/share có authorization và privacy review.

Mỗi extension phải có requirement, permission/data flow, lifecycle owner, test plan và release impact riêng.

## 26. Risk register gợi ý

| Rủi ro | Tác động | Biện pháp |
|---|---|---|
| Background task không được schedule đúng lúc | Sync trễ | Foreground retry, idempotent outbox, không hứa exact timing |
| Server ACK mất sau commit | Duplicate note/attachment | Stable idempotency key |
| Conflict ghi đè local | Mất dữ liệu | Revision check, preserve draft |
| Logout nhưng upload vẫn chạy | Cross-account data leak | Session generation, cancel/fence |
| Keychain inaccessible khi device locked | Background auth fail | Chọn accessibility policy và test |
| File copy/DB transaction lệch | Orphan/missing attachment | Staging/reconciliation |
| Permission bị revoke | Feature fail/crash | Re-check authorization and recover |
| SwiftData migration lỗi | App không mở được data | Versioned migration fixtures/recovery |
| Plugin/SDK/toolchain update | Build/runtime regression | Pin versions, CI matrix, upgrade PR |
| UI không accessible | Người dùng không hoàn thành task | VoiceOver/Dynamic Type tests |
| Native memory/resource leak | Battery/crash | Explicit cleanup, profiling, stress tests |
| API schema drift | Sync failure | Contract fixtures/versioning/telemetry |

Risk register cần có likelihood, impact, owner, mitigation status và trigger; bảng trên chỉ là seed list.

## 27. Câu hỏi tự kiểm tra

1. Vì sao cùng yêu cầu nghiệp vụ không đồng nghĩa phải dùng cùng UI implementation?
2. Những use cases nào được chọn cho MVP FieldLog?
3. Local database là source of truth có ý nghĩa gì?
4. Vì sao note và outbox mutation cần transaction?
5. Tombstone giúp đồng bộ delete offline như thế nào?
6. Idempotency key phải được tạo và persist khi nào?
7. Server revision giúp phát hiện conflict ra sao?
8. Vì sao last-write-wins theo device clock có thể mất dữ liệu?
9. Domain model khác SwiftData model ở điểm nào?
10. Khi nào SwiftData phù hợp và khi nào cân nhắc Core Data/SQLite?
11. Vì sao không lưu ảnh lớn trực tiếp trong database mặc định?
12. Attachment file và DB record có thể lệch nhau thế nào?
13. PhotosPicker khác full photo library authorization ra sao?
14. Khi nào cần AVFoundation camera flow?
15. Vì sao phải có NSCameraUsageDescription?
16. File protection ảnh hưởng background access thế nào?
17. Vì sao token nên lưu trong Keychain?
18. Session generation giúp ngăn callback account cũ ra sao?
19. Logout cần xử lý in-flight uploads thế nào?
20. MainActor chịu trách nhiệm bảo vệ state nào?
21. Actor có tự bảo đảm idempotency không?
22. Swift Task cancellation có tự hủy mọi native API không?
23. Vì sao view lifetime khác upload lifetime?
24. NWPathMonitor có chứng minh endpoint reachable không?
25. BGAppRefreshTask khác Background URLSession ở mục tiêu nào?
26. iOS có đảm bảo background task chạy đúng thời điểm không?
27. Làm sao phục hồi operation khi process bị kill?
28. Conflict state cần giữ dữ liệu nào?
29. Khi nào có thể merge field tự động?
30. Repository query phải filter account ID ở đâu?
31. Làm sao tránh duplicate upload khi response bị mất?
32. Cursor sync chỉ được advance khi nào?
33. Error 401, 403, 409, 422 và 429 cần xử lý khác nhau ra sao?
34. Vì sao không map mọi lỗi thành network unavailable?
35. Unit tests khác persistence integration tests thế nào?
36. In-memory SwiftData test không chứng minh được điều gì?
37. URLProtocol/mock transport dùng để kiểm tra gì?
38. Keychain integration test cần cô lập như thế nào?
39. XCUITest nên bao phủ những user journeys nào?
40. VoiceOver/Dynamic Type cần được kiểm ra sao?
41. Vì sao simulator không thay physical device cho camera/background?
42. Những artifacts nào nên lưu từ CI/TestFlight?
43. Signing, entitlements và usage descriptions liên quan thế nào?
44. App Store privacy disclosure cần đối chiếu với những data flows nào?
45. Khi nào nên dùng background URLSession thay BGTaskScheduler?
46. Orphan attachment cleanup cần tránh xóa file nào?
47. Làm sao chứng minh account A không nhìn thấy data account B?
48. Release gate nào là hard gate không thể bù bằng điểm rubric?
49. Những metric nào giúp theo dõi sync quality sau release?
50. Evidence nào đủ để kết luận bản iOS đáp ứng cùng yêu cầu nghiệp vụ?

## 28. Kết luận: giữ nghiệp vụ nhất quán, triển khai native đúng nền tảng

FieldLog iOS là dự án thực hành để biến cùng một bộ yêu cầu nghiệp vụ thành ứng dụng native có thể sử dụng offline, lưu note và ảnh an toàn, đồng bộ có kiểm soát, cô lập account và phát hành theo quy trình iOS. Phần domain/API contract tạo điểm chung giữa các client; SwiftUI, SwiftData, Keychain, PhotosPicker, AVFoundation, URLSession, BackgroundTasks và XCTest giải quyết những yêu cầu cụ thể của iOS.

Chất lượng dự án phụ thuộc vào các boundary được thiết kế rõ: domain không phụ thuộc UI/persistence framework; note và outbox được lưu nhất quán; retry có idempotency; conflict không mất draft; session generation chặn callback cũ; file có owner và cleanup; background work tôn trọng OS scheduling; UI đáp ứng accessibility; CI và release gate giữ evidence cho từng platform.

Ma trận **80 ca IOSP-01…IOSP-80**, **milestones 0–7**, **acceptance checklist**, **rubric** và **50 câu hỏi tự kiểm tra** là kế hoạch thực hành/kiểm thử, chưa được thực thi. Code snippets và project layout chưa được build. Người học cần hoàn thiện project trên Xcode, chạy tests trên simulator/device và lưu reports trước khi tuyên bố release-ready. Content QA/refactor chuyên môn thuộc các bước tiếp theo của quy trình.

**Nguyên tắc cuối:** cùng nghiệp vụ, cùng semantics và cùng acceptance criteria; triển khai native theo iOS; kiểm thử persistence, permissions, lifecycle, background và accessibility trên môi trường thích hợp; chỉ phát hành khi evidence và rủi ro đã được đánh giá.
