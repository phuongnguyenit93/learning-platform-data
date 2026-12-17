# Xác định phần logic, model và quy tắc có thể dùng chung

Một ứng dụng Android và một ứng dụng iOS cùng quản lý ghi chú khảo sát ngoại tuyến. Android dùng Kotlin/Jetpack Compose, iOS dùng Swift/SwiftUI. Cả hai phải kiểm cùng giới hạn độ dài ghi chú, cùng trạng thái đồng bộ và cùng quy tắc không gửi dữ liệu của tài khoản A sang tài khoản B; tuy nhiên quyền camera, cách khôi phục màn hình, lịch chạy nền và xử lý file lại khác nhau. Nếu “dùng chung càng nhiều càng tốt”, ta có thể tạo một lõi phụ thuộc sâu vào hệ điều hành, khó kiểm thử và dễ làm sai vòng đời. Nếu không chia sẻ gì, hai nhóm có thể triển khai lệch một quy tắc quan trọng dù API server là một.

Bài **“Xác định phần logic, model và quy tắc có thể dùng chung”** thuộc chương **Chia sẻ mã và tích hợp**, trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, làm việc với lifecycle, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Trọng tâm là **nhận diện ranh giới tái sử dụng có giá trị**, không phải lời kêu gọi chuyển mọi app sang một framework. Không có yêu cầu bổ sung trong `SPECIAL_NOTE`.

Tình huống xuyên suốt là **FieldNotes**, một ứng dụng khảo sát giả định: người dùng tạo ghi chú, gắn ảnh/tọa độ, lưu offline, đồng bộ lại với server và đổi tài khoản. Các mã `FN-204`, `A-01`, `B-02`, `OP-204`, `device-android-1` và các con số trong bài đều là **fixture học tập**, không phải dữ liệu dự án có thật. Không có `PRACTICE_CONTEXT` thực tế được giao. Các kịch bản có dữ kiện độc lập trừ khi nói rõ đang tiếp tục cùng một nhánh.

> **Nguyên tắc nền tảng:** Chia sẻ **quy tắc và ý nghĩa ổn định**, không nhất thiết chia sẻ **cơ chế thi hành trên từng hệ điều hành**. Một hàm tính trạng thái thuần túy có thể chỉ cần một định nghĩa; việc xin quyền, chọn ảnh, ghi database, lịch background task và trình bày accessibility vẫn cần adapter cùng kiểm thử riêng của nền tảng.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **shared requirements**, **shared specification**, **shared source code**, **generated contracts** và **platform-specific implementation**.
2. Xác định ứng viên chia sẻ dựa trên invariant nghiệp vụ, độ ổn định, side effects, quyền OS, khả năng kiểm thử và tổng chi phí sở hữu.
3. Phân loại model thành **domain model**, **API DTO**, **database entity**, **UI state**, **OS/platform type** và không nhầm các lớp đó.
4. Vẽ ranh giới **pure decision core → ports/interfaces → Android/iOS adapters** có hướng phụ thuộc rõ.
5. Thiết kế các hàm dùng chung cho validation, normalization, status transition, policy/eligibility và conflict decision, với input/output được giới hạn.
6. Nhận biết phần không nên chia sẻ trực tiếp: navigation/lifecycle, OS permissions, camera/location, Keychain/Keystore, app background scheduling, UI accessibility.
7. Kiểm soát thời gian (UTC/epoch/clock injection), locale, số tiền/đơn vị đo và nullability để tránh hai nền tảng diễn giải khác nhau.
8. Phân biệt **client UX validation** với **server-side authorization**, không xem shared policy là rào chắn an ninh duy nhất.
9. Thiết kế giao thức, lỗi, version migration, cancellation và account boundary cho thư viện dùng chung.
10. Viết Kotlin `commonMain`/`commonTest` mẫu, interface adapter, factory/DI và ví dụ Swift tương đương với giới hạn rõ.
11. Nêu khi nào Kotlin Multiplatform, Flutter, React Native hay chỉ shared OpenAPI/JSON Schema là đủ; tránh nhầm chia sẻ UI với chia sẻ domain.
12. Ước lượng lợi ích chia sẻ bằng ma trận có trọng số và so tổng chi phí thay vì chỉ đếm số dòng code.
13. Lập ma trận hồi quy Android/iOS, thiết kế test cho nền tảng, phiên bản và các thay đổi schema/logic.
14. Giải một case study FieldNotes, bài tập và checklist quyết định trước khi đưa logic vào shared module.

## 2. Năm khái niệm “dùng chung” không giống nhau

| Hình thức | Chia sẻ cái gì? | Ví dụ | Không đảm bảo |
| --- | --- | --- | --- |
| **Cùng yêu cầu** | Mô tả kết quả cần đạt | Ghi chú có giới hạn 2.000 ký tự | Hai đội code giống |
| **Cùng specification** | Invariant, test vectors, schemas | Mỗi note chỉ thuộc một account | Bytecode/source giống |
| **Cùng model/schema** | Định dạng trao đổi ổn định | `NoteDtoV2`/OpenAPI | DB/UI cùng type |
| **Cùng source/library** | Mã biên dịch/thi hành trên nhiều target | KMP `commonMain` validation | Native permissions tự đồng nhất |
| **Cùng UI runtime** | Widget/tree/state có thể tái dùng | Flutter/Dart hoặc Compose Multiplatform | Không cần OS-specific adapters |

**Đừng dùng % shared lines như chỉ số chất lượng duy nhất.** Có thể chia sẻ 20% code chứa 90% quy tắc quan trọng, còn 80% là UI/platform glue; điều đó vẫn là lựa chọn tốt. Ngược lại, ép chia sẻ 90% code có thể tăng rủi ro vì các ngoại lệ nền tảng phải đi qua quá nhiều `if (isIOS)`.

### 2.1. Các chiều quyết định độc lập

Một tính năng có thể có **đặc tả chung** nhưng **triển khai riêng**. Ví dụ cả Android/iOS phải yêu cầu user xác nhận trước khi đính ảnh; đặc tả UX/privacy giống nhau, nhưng Android Photo Picker/Activity Result và iOS PhotosPicker/SwiftUI khác về API, quyền và lifecycle. Có thể dùng chung một state machine “pending → selected → validated” nhưng không dùng chung đối tượng `Uri` hoặc `PhotosPickerItem` làm domain model.

## 3. Vì sao câu hỏi “cái gì có thể chia sẻ” nên đi trước câu hỏi “chọn framework nào”?

Nói “Kotlin Multiplatform hỗ trợ `commonMain`” là mô tả khả năng kỹ thuật; **không có nghĩa tất cả logic đều đáng đưa vào đó**. Chia sẻ tạo lợi ích khi quy tắc thực sự giống nhau và chi phí duy trì hai phiên bản cao; nhưng có thêm chi phí build, compiler/interop, versioning, ownership và QA nhiều target.

Các câu hỏi hữu ích trước khi viết module:

1. **Ý nghĩa có giống nhau không?** Hai nền tảng có cùng invariant/cách xử lý lỗi?
2. **Tính toán có thuần không?** Có thể chạy từ input → output mà không chạm OS, mạng, DB, đồng hồ?
3. **Có phụ thuộc UI/lifecycle không?** Nếu có, tách thành input events và output decisions được không?
4. **Có thay đổi riêng theo OS không?** Quyền sensor và background APIs thường thay nhanh, khó chia sẻ implementation.
5. **Có hợp đồng cross-platform ổn định không?** Kiểu dữ liệu, nullability, timezone, serialization và error code có rõ?
6. **Ai sở hữu thay đổi?** Một nhóm domain có quyền sửa, hai platform teams có review được không?
7. **Chi phí tích hợp bao nhiêu?** Có phải build iOS framework mới, cập nhật Xcode hay tạo plugin bridge cho mỗi API?
8. **Test có chạy trên cả hai target không?** Unit test chạy JVM không chứng minh iOS native memory/concurrency/interop.
9. **Cần offline-first không?** Quy tắc conflict/state có thể chung, storage/worker scheduling khác.
10. **Nếu không dùng chung source, có thể chia sẻ contract/tests không?** Đôi khi đây là giải pháp đủ mạnh và rẻ hơn.

Theo [Android architecture guide](https://developer.android.com/topic/architecture), data layer có repositories và business logic, domain layer tùy chọn khi logic đủ phức tạp hoặc tái dùng; không phải mọi app bắt buộc thêm domain layer. Kotlin Multiplatform cho phép chia sẻ business logic mà vẫn giữ UI native theo [KMP share code](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html).

## 4. Sơ đồ phụ thuộc: chia sẻ chính sách, giữ cơ chế ngoài biên

~~~mermaid
flowchart TB
    ANDUI["Android UI: Compose / ViewModel"] --> APORT["Android adapter"]
    IOSUI["iOS UI: SwiftUI / state holder"] --> IPORT["iOS adapter"]
    APORT --> CORE["Shared domain core: values, invariants, decisions"]
    IPORT --> CORE
    CORE --> CONTRACT["Port interfaces: Clock, DraftStore, Transport"]
    APORT --> AOS["Android: Room, WorkManager, Camera, Keystore"]
    IPORT --> IOSOS["iOS: SwiftData/Core Data, BGTask, Photos, Keychain"]
    AOS -.-> CONTRACT
    IOSOS -.-> CONTRACT
    CORE --> SCHEMA["Versioned DTO & shared test vectors"]
    SCHEMA --> SERVER["Backend: auth, sync, conflict contract"]
~~~

Các mũi tên là **quan hệ sử dụng trong mô hình logic**, không có ý core được phép gọi Android/iOS API trực tiếp. Core định nghĩa `port` khi thực sự cần side effect; adapter do platform quản lý được inject lúc khởi tạo. Khi ứng dụng iOS **không dùng KMP**, hình vẫn hữu ích: core có thể là hai implementation độc lập cùng tuân test vectors/schemas.

### 4.1. Hướng phụ thuộc ngăn rò platform type

Không để domain core import `android.content.Context`, `android.net.Uri`, `android.location.Location`, `SwiftUI.View`, `UIImage` hay `NSManagedObject`. Thay vào đó, truyền model ổn định như `ImageRef`/`GeoPoint`/`EpochMillis`, rồi platform adapter giữ bản đồ từ OS type sang domain type. Việc bọc loại dữ liệu không làm mất yêu cầu OS permissions; adapter vẫn phải kiểm quyền và user intent.

## 5. Ma trận phân loại nhanh ứng viên FieldNotes

| Thành phần | Chia sẻ **quy tắc** | Chia sẻ **mã** | Cần platform adapter? | Lý do |
| --- | --- | --- | --- | --- |
| Giới hạn độ dài ghi chú | Có | Rất phù hợp | Không | Pure validation |
| Normalize nhãn/tag | Có | Phù hợp nếu Unicode spec rõ | Không | Input → output |
| Trạng thái bản nháp | Có | Rất phù hợp | Không cho reducer | State transitions |
| Quy tắc retry idempotent | Có | Có thể chung decision | Có | OS scheduler khác |
| Conflict resolution metadata | Có | Có thể chung nếu contract chung | Có | DB/transport khác |
| API DTO và error codes | Có | Có thể chung/generate | Có ở boundary | Wire version/serialization |
| DB schema/migration | Có ở contract | Tùy chọn | Có | Room/SwiftData khác |
| Local file durability | Có ở invariant | Không cho OS paths | Có | File APIs khác |
| Camera permission prompt | Có ở user requirement | Thường không | Có | Lifecycle/OS UX |
| Photo picker | Có ở result contract | Thường không | Có | Provider/Photos picker |
| Geolocation sensor reads | Có ở đơn vị/precision policy | Không hardware access | Có | OS APIs và consent |
| Navigation/tab/modal | Có ở UX goals | Tùy UI stack | Có | Back stack vs presentation |
| Push notification scheduling | Có ở business eligibility | Không cho registration OS | Có | Android/iOS delivery khác |
| Background upload | Có ở queue/eligibility | Scheduler thường riêng | Có | WorkManager vs BGTask |
| Token refresh coalescing | Có | Có thể chung logic | Có | Secure storage/token transport khác |
| Authorization | Có ở biểu thức UX | **Server vẫn authoritative** | Có | Client không giữ đủ trust |
| Accessibility labels/order | Có ở semantics spec | UI code tùy stack | Có | TalkBack vs VoiceOver |
| Analytics event schema | Có | Có thể chung DTO | Có | SDK/consent khác |
| Build signing | Không cần domain sharing | Không | Có | Keystore/certs/profiles |

**Kết luận tạm:** Ưu tiên **pure domain decisions + model value objects + protocol schemas**, sau đó mới cân nhắc chia sẻ orchestration. Tránh bắt đầu bằng camera, UI tree, Keychain/Keystore hoặc background scheduler chỉ vì đây là “phần mã nhiều nhất”.

## 6. Bộ phân loại 4 ô: ổn định / thay đổi và thuần / có tác động phụ

| | **Pure / kiểm soát input** | **I/O, OS hoặc framework state** |
| --- | --- | --- |
| **Quy tắc ổn định** | **Ứng viên đầu tiên để dùng chung:** validation, value objects, transitions | Có thể chia sẻ interface/orchestration; adapter riêng |
| **Quy tắc thay nhanh theo platform** | Chia sẻ specification/tests, cân nhắc code nếu policy hội tụ | **Thường giữ riêng:** lifecycle/permission/UI/background hardware |

Ví dụ “cho phép người dùng lưu draft offline tối đa 2.000 ký tự” nằm ô trên trái. “Khi iOS app sang background, có nên bắt đầu upload ngay?” nằm ô dưới phải vì BGTask, thời điểm cấp tài nguyên và policy hệ thống thay đổi. “Khi retry HTTP 429, có cần giữ cùng operation ID?” là phần **nghĩa nghiệp vụ chung**, nhưng lịch chạy retry và network monitor vẫn nằm adapter.

### 6.1. Chia sẻ specification là một kết quả hợp lệ

Nếu hai team không dùng chung ngôn ngữ/runtime, vẫn có thể duy trì:

- OpenAPI/JSON Schema mô tả wire model và error codes.
- Một bảng golden fixtures dùng cho unit tests Kotlin và XCTest Swift.
- Các invariants được duyệt chung: owner, retry, timestamp, idempotency, conflict.
- Contract tests backend và Android/iOS, cùng release compatibility matrix.

Như vậy **độ lệch quy tắc giảm** mà không cần ngay một artifact shared framework.

## 7. Bounded context của FieldNotes và quyền sở hữu dữ liệu

~~~text
FieldNotes (fictional)
  Field entry
    - Draft content / tags / attachments
    - Validation / local save state
  Offline synchronization
    - Outbox operation id / retry / conflict
    - Cursor & acknowledgment
  Identity
    - Account/session ownership
    - Token lifecycle (platform storage + server)
  Device capabilities
    - Camera / photo picker / location
    - OS permission and background scheduling
  Presentation
    - Android Compose + state holders
    - iOS SwiftUI + state holders
~~~

Một `Note` trong UI, một `NoteEntity` trong database và một `NoteDto` trên HTTP có thể cùng chứa `id`/`title` nhưng **không cùng lý do tồn tại**. Cách tốt là định nghĩa **ngữ nghĩa domain** (ví dụ `noteId`, `ownerAccountId`, `text`, `syncStatus`) rồi tạo các mapper ở boundary.

### 7.1. Invariants cần luôn đúng trên Android/iOS

1. Note có `noteId` ổn định và một `ownerAccountId` rõ ràng; không gộp chỉ theo note ID khi nhiều account.
2. Thao tác local save thành công **không tương đương** server đã ACK.
3. Mỗi mutation có `operationId` bền và giữ qua retry nếu backend yêu cầu idempotency.
4. Ngắt mạng không được xóa draft đã durable-save.
5. Logout A/login B không được ghi hoặc hiển thị draft của A trong scope B.
6. Tọa độ/ảnh chỉ được gắn sau user intent và OS permission phù hợp; DTO không tự cấp quyền.
7. Đồng hồ máy có thể sai; server revision/cursor là authority theo API contract, không dựa mọi thứ vào client wall clock.
8. Bất kỳ state transition không được phép đều trả **result rõ**, không âm thầm dịch sang state khác chỉ để UI xanh.

### 7.2. Phân biệt invariant và lựa chọn kỹ thuật

“Có thể lưu offline” là invariant sản phẩm; “Android dùng Room” hoặc “iOS dùng SwiftData” chỉ là implementation. “Mỗi upload có operation ID idempotent” là contract nghiệp vụ; “Android dùng WorkManager/ForegroundService” và “iOS dùng BGTask/URLSession” là cơ chế. Hai team cần đồng thuận trước vào **nghĩa**, không phải lớp/framework tên giống nhau.

## 8. Nhận diện quy tắc nghiệp vụ thuần: input → decision → output

Một ứng viên chia sẻ tốt thường có tính chất:

- **Deterministic với input đã khai báo:** cùng input, cùng result; đồng hồ/randomness nếu cần được truyền vào.
- **Không I/O ẩn:** không tự gọi camera, DB, network, OS permission hay lấy current time khi tính.
- **Không giữ UI instance:** không chứa Activity, UIViewController, View, Context, StateObject.
- **Có invariant rõ:** điều kiện chấp nhận/từ chối, thứ tự ưu tiên lỗi và trạng thái hợp lệ.
- **Có contract ở biên:** null, Unicode, precision, units, overflow, API version và cancellation.
- **Được kiểm bằng test vectors:** kết quả expected có thể quan sát bằng input/output mà không cần sensor.

| Input | Shared decision function | Output |
| --- | --- | --- |
| `DraftCandidate` | `validateDraft` | `Accepted`/`Rejected(code)` |
| `SyncState + SyncEvent` | `reduceSyncState` | Next state/Illegal transition |
| `LocalRevision + ServerRevision` | `classifyConflict` | NoConflict/Conflict/NeedsFetch |
| `RetryCount + NetworkErrorClass` | `decideRetry` | Retryable/Terminal |
| `AttachmentMeta` | `validateAttachmentMeta` | MIME/byte/count decision |
| `SessionOwner + OperationOwner` | `mayCommit` | Allowed/OwnerMismatch (backend vẫn kiểm) |
| `Instant + TimeZoneID` | Calendar policy | Timestamp/eligibility theo contract |
| `PermissionState` do OS cung cấp | UI eligibility | NeedRequest/Denied/Available |

### 8.1. “Pure” không có nghĩa “đúng nghiệp vụ”

Một pure function vẫn có thể triển khai sai invariant, thậm chí sai đồng thời cả Android và iOS nếu dùng chung. Cần review business semantics, golden fixtures, property-based tests và server contract, không chỉ thấy code không phụ thuộc platform rồi cho vào module chung.

### 8.2. Các bước chuyển đổi dữ liệu

~~~mermaid
flowchart LR
    OS["Device/Android/iOS input"] --> ADP["Platform adapter: normalize + check rights"]
    ADP --> DOM["Shared domain values"]
    DOM --> DEC["Pure policy/reducer"]
    DEC --> RESULT["Typed decision/result"]
    RESULT --> ADP
    ADP --> UI["Native UI/storage/network"]
    WIRE["Versioned HTTP DTO"] --> MAP["Parse/schema/validation"]
    MAP --> DOM
~~~

Ở mapper phải test dữ liệu thiếu, sai kiểu, null/absent, phiên bản, timezone và account ownership. Không chuyển platform types đi qua shared module chỉ vì “ít types hơn”.

## 9. Sáu loại model: cùng dữ liệu nhưng khác hợp đồng

| Model | Để làm gì? | Ví dụ | Nguy cơ nếu trộn |
| --- | --- | --- | --- |
| **Domain model** | Invariant và quyết định | `Draft`, `OperationId` | Bị phụ thuộc database/HTTP |
| **API DTO** | JSON/wire versioning | `DraftRequestV2` | Backend đổi field làm UI vỡ |
| **Local entity** | Schema/index/migration | `DraftEntityV5` | Migration ảnh hưởng domain |
| **UI model/state** | Render và interaction | `DraftScreenState` | Loading bị nhầm thành sync state |
| **OS/platform model** | Device handle/capability | `Uri`, `PHAsset`, `CLLocation` | Không portable, lifetime khác |
| **Analytics event** | Telemetry/consent | `draft.saved.local` | Rò dữ liệu nếu serialize domain |

~~~text
API v2 response
  note_id, owner_id, body, server_revision, updated_at
             ↓ validate & map
Domain Draft
  noteId, accountId, body, revision, syncStatus
             ↓ map
Room DraftEntity / SwiftData or SQLite Record
  localPk, ownerIndex, outboxState, schemaVersion
             ↓ map
Compose/SwiftUI ScreenState
  editorText, saving, errorMessage, saveEnabled
~~~

Nếu dùng Room `@Entity` làm domain core, iOS import không được; nếu đưa SwiftUI `@Observable` vào wire DTO thì contract gắn lifecycle UI; nếu dùng một `GodModel` chứa mọi field, thay đổi schema/migration ảnh hưởng nhiều lớp. **Mapper có chủ đích thường rẻ hơn coupling dài hạn**.

### 9.1. Identity có scope

`noteId="FN-204"` không chắc duy nhất giữa nhiều tài khoản hoặc local temporary IDs. Identity trong domain có thể là `(accountId, noteId)`. Không lấy owner từ JSON UI/JavaScript tự khai làm authorization; adapter lấy current authenticated context và repository/backend kiểm quyền.

### 9.2. Có nên chia sẻ toàn bộ DTO?

**Có thể**, nếu cùng API contract và serialization tooling hợp lý. Nếu hai app dùng ngôn ngữ khác, dùng **OpenAPI/JSON Schema + generated models + shared conformance fixtures** cũng đạt parity mà không phải thêm shared language runtime. DTO source chung vẫn cần versioning vì Android/iOS không được update đồng thời mọi người dùng.

## 10. Validation: “2.000 ký tự” là chưa đủ rõ

**Ký tự** có thể là UTF-16 code unit (Kotlin `String.length`), Unicode scalar, grapheme cluster người dùng nhìn thấy (Swift `String.count`) hoặc UTF-8 bytes trên network. Emoji ghép/tiếng Việt có thể được đếm khác nhau.

| Requirement | Cần định nghĩa | Rủi ro |
| --- | --- | --- |
| UI counter 2.000 | Grapheme segmentation/version hoặc rule UI cụ thể | Emoji gia đình có nhiều scalars |
| Server/DB body limit | Bytes sau encoding/serialization | UTF-8 khác UTF-16 |
| Attachment limit | Số logical attachments | Một picker URI không luôn là một image |
| Image size | Byte length của content thật | Filename/MIME do caller khai |
| Tag normalization | Unicode NFC/case fold/locale | `I`/`i`/dấu tiếng Việt |
| Date window | UTC instant/timezone/calendar | DST và múi giờ thay |

### 10.1. Quy tắc minh họa FieldNotes

Để tránh mơ hồ, bài chọn:

1. UI hướng tới tối đa 2.000 **ký tự nhìn thấy**; nếu enforcing thật phải pin Unicode segmentation spec/tests.
2. **Domain/API hard limit:** `body` không được blank; **không quá 4.096 UTF-8 bytes**; **0 đến 5 attachments**.

**2.000 graphemes không bảo đảm nằm dưới 4.096 bytes** với emoji/combining marks. Nếu business yêu cầu chính xác 2.000 grapheme clusters, phải dùng algorithm/version chung hoặc shared test fixtures; không so Kotlin `String.length` và Swift `String.count` như hai đại lượng giống nhau.

### 10.2. Normalize hay giữ nguyên user text?

Nếu product cắt khoảng trắng đầu/cuối, xác định rõ bước normalize và contract. Unicode `NFC/NFKC`, case folding, whitespace và diacritics có khác biệt theo locale/OS/version. Đừng tự bỏ dấu hay canonicalize dữ liệu pháp lý chỉ để “chia sẻ một hàm”. Ví dụ bên dưới **giữ nguyên body**, dùng check blankness và byte count. Nếu muốn parity tuyệt đối về blankness, cần định nghĩa Unicode whitespace set chính xác.

## 11. Kotlin `commonMain`: hàm validation thuần

Code sử dụng Kotlin standard APIs trong shared source; không phụ thuộc `android.*`, Foundation, HTTP hay DB. Limits là fixture học tập.

~~~kotlin
// shared/src/commonMain/kotlin/domain/DraftPolicy.kt
package fieldnotes.domain

data class DraftCandidate(
    val noteId: String,
    val ownerAccountId: String,
    val body: String,
    val attachmentCount: Int
)

enum class DraftErrorCode {
    MISSING_NOTE_ID,
    MISSING_OWNER,
    BLANK_BODY,
    BODY_TOO_LARGE,
    INVALID_ATTACHMENT_COUNT
}

sealed interface DraftDecision {
    data object Accepted : DraftDecision
    data class Rejected(
        val code: DraftErrorCode
    ) : DraftDecision
}

object DraftPolicy {
    const val MAX_UTF8_BYTES = 4_096
    const val MAX_ATTACHMENTS = 5

    fun validate(input: DraftCandidate): DraftDecision {
        if (input.noteId.isBlank()) {
            return DraftDecision.Rejected(
                DraftErrorCode.MISSING_NOTE_ID
            )
        }
        if (input.ownerAccountId.isBlank()) {
            return DraftDecision.Rejected(
                DraftErrorCode.MISSING_OWNER
            )
        }
        if (input.body.isBlank()) {
            return DraftDecision.Rejected(
                DraftErrorCode.BLANK_BODY
            )
        }
        if (input.body.encodeToByteArray().size >
            MAX_UTF8_BYTES
        ) {
            return DraftDecision.Rejected(
                DraftErrorCode.BODY_TOO_LARGE
            )
        }
        if (input.attachmentCount !in 0..MAX_ATTACHMENTS) {
            return DraftDecision.Rejected(
                DraftErrorCode.INVALID_ATTACHMENT_COUNT
            )
        }
        return DraftDecision.Accepted
    }
}
~~~

### 11.1. Hợp đồng của ví dụ

- Thứ tự lỗi: missing ID → owner → blank body → bytes → attachments. Nếu UX cần mọi lỗi, return list thay vì lỗi đầu.
- `encodeToByteArray().size` đo UTF-8 bytes của **raw string**, không đo JSON wire bytes sau escaping/keys; backend có limit riêng.
- `isBlank()` dùng semantics của Kotlin; nếu Swift độc lập muốn 100% parity, phải bổ sung Unicode whitespace spec/golden vectors.
- `attachmentCount` chưa xác nhận file MIME/size/permission/sandbox; platform adapter phải làm.
- `Accepted` **không** là authorization; repository/backend kiểm owner/current session.

## 12. `commonTest`: golden cases chạy trên cả target

Test trên JVM chưa chứng minh framework Kotlin/Native iOS compile/hoạt động đúng. Với KMP, nên chạy các target tests được cấu hình `commonTest` (ví dụ Android/JVM cùng iOS simulator target trên macOS runner) và interop tests khi Swift gọi framework.

~~~kotlin
// shared/src/commonTest/kotlin/domain/DraftPolicyTest.kt
package fieldnotes.domain

import kotlin.test.Test
import kotlin.test.assertEquals

class DraftPolicyTest {
    private fun candidate(
        body: String = "Ghi chú hiện trường",
        attachments: Int = 0
    ) = DraftCandidate(
        noteId = "FN-204",
        ownerAccountId = "A-01",
        body = body,
        attachmentCount = attachments
    )

    @Test fun validDraftIsAccepted() {
        assertEquals(
            DraftDecision.Accepted,
            DraftPolicy.validate(candidate())
        )
    }

    @Test fun whitespaceOnlyIsRejected() {
        assertEquals(
            DraftDecision.Rejected(
                DraftErrorCode.BLANK_BODY
            ),
            DraftPolicy.validate(candidate(body = "   "))
        )
    }

    @Test fun utf8BoundaryIsExact() {
        assertEquals(
            DraftDecision.Accepted,
            DraftPolicy.validate(
                candidate(body = "a".repeat(4_096))
            )
        )
        assertEquals(
            DraftDecision.Rejected(
                DraftErrorCode.BODY_TOO_LARGE
            ),
            DraftPolicy.validate(
                candidate(body = "a".repeat(4_097))
            )
        )
        assertEquals(
            DraftDecision.Rejected(
                DraftErrorCode.BODY_TOO_LARGE
            ),
            DraftPolicy.validate(
                candidate(body = "😀".repeat(1_025))
            )
        )
    }

    @Test fun attachmentBoundsAreExplicit() {
        assertEquals(
            DraftDecision.Accepted,
            DraftPolicy.validate(
                candidate(attachments = 5)
            )
        )
        assertEquals(
            DraftDecision.Rejected(
                DraftErrorCode.INVALID_ATTACHMENT_COUNT
            ),
            DraftPolicy.validate(
                candidate(attachments = -1)
            )
        )
        assertEquals(
            DraftDecision.Rejected(
                DraftErrorCode.INVALID_ATTACHMENT_COUNT
            ),
            DraftPolicy.validate(
                candidate(attachments = 6)
            )
        )
    }
}
~~~

### 12.1. Tính tay để bảo đảm test fixture có ý nghĩa

- `"a"` có 1 UTF-8 byte: 4.096 ký tự = **4.096 bytes**, accepted nếu các điều kiện khác hợp lệ.
- 4.097 `"a"` = **4.097 bytes**, rejected.
- `"😀"` thông thường chiếm 4 UTF-8 bytes: 1.025 emoji = **4.100 bytes**, rejected.
- 5 attachments → accepted; −1 và 6 → rejected.
- Chuỗi chỉ gồm ba dấu cách ASCII → rejected vì blankness.

Kết quả này chỉ chứng minh **hàm mẫu** cho các input đã nêu; không chứng minh bytes của JSON request (escapes có thể làm payload lớn hơn), độ hợp lệ của file ảnh hoặc server authorization.

## 13. Swift thuần tương đương khi **không dùng chung source**

Nếu tổ chức chọn hai native apps và chia sẻ specification/tests chứ không chia sẻ binary, Swift có thể triển khai cùng byte/count rules. **Giới hạn:** `trimmingCharacters(in:)` của Foundation không bảo đảm cùng Unicode whitespace set với Kotlin `isBlank()` ở mọi OS/compiler version.

~~~swift
// ios/Domain/DraftPolicy.swift
import Foundation

struct DraftCandidate {
    let noteId: String
    let ownerAccountId: String
    let body: String
    let attachmentCount: Int
}

enum DraftErrorCode: String, Equatable {
    case missingNoteId = "MISSING_NOTE_ID"
    case missingOwner = "MISSING_OWNER"
    case blankBody = "BLANK_BODY"
    case bodyTooLarge = "BODY_TOO_LARGE"
    case invalidAttachmentCount = "INVALID_ATTACHMENT_COUNT"
}

enum DraftDecision: Equatable {
    case accepted
    case rejected(DraftErrorCode)
}

func validateDraft(
    _ draft: DraftCandidate
) -> DraftDecision {
    if draft.noteId.trimmingCharacters(
        in: .whitespacesAndNewlines
    ).isEmpty {
        return .rejected(.missingNoteId)
    }
    if draft.ownerAccountId.trimmingCharacters(
        in: .whitespacesAndNewlines
    ).isEmpty {
        return .rejected(.missingOwner)
    }
    if draft.body.trimmingCharacters(
        in: .whitespacesAndNewlines
    ).isEmpty {
        return .rejected(.blankBody)
    }
    if draft.body.utf8.count > 4_096 {
        return .rejected(.bodyTooLarge)
    }
    if !(0...5).contains(draft.attachmentCount) {
        return .rejected(.invalidAttachmentCount)
    }
    return .accepted
}
~~~

### 13.1. XCTest xác nhận common ASCII/emoji boundaries

~~~swift
import XCTest

final class DraftPolicyParityTests: XCTestCase {
    func candidate(
        body: String,
        attachments: Int = 0
    ) -> DraftCandidate {
        DraftCandidate(
            noteId: "FN-204",
            ownerAccountId: "A-01",
            body: body,
            attachmentCount: attachments
        )
    }

    func testByteAndAttachmentLimits() {
        XCTAssertEqual(
            validateDraft(
                candidate(
                    body: String(repeating: "a", count: 4_096)
                )
            ),
            .accepted
        )
        XCTAssertEqual(
            validateDraft(
                candidate(
                    body: String(repeating: "a", count: 4_097)
                )
            ),
            .rejected(.bodyTooLarge)
        )
        XCTAssertEqual(
            validateDraft(
                candidate(
                    body: String(repeating: "😀", count: 1_025)
                )
            ),
            .rejected(.bodyTooLarge)
        )
        XCTAssertEqual(
            validateDraft(
                candidate(body: "ok", attachments: 6)
            ),
            .rejected(.invalidAttachmentCount)
        )
    }
}
~~~

### 13.2. Hai hàm trông giống nhau chưa đồng nghĩa mọi input giống nhau

Cần thêm test inputs chứa NBSP, combining mark, ZWJ, CR/LF, RTL text và byte sequences không hợp lệ ở transport boundary. Nếu specification nghiêm về Unicode, chuẩn hóa bằng thuật toán/version đã chốt hoặc **chọn một shared compiled implementation**, không chỉ dựa vào unit tests ASCII. Không chạy Swift/Xcode hay Gradle trong nhiệm vụ viết STEP 4 này.

## 14. Versioned DTO: chia sẻ contract khác chia sẻ database schema

Payload học tập:

~~~json
{
  "schemaVersion": 2,
  "noteId": "FN-204",
  "ownerAccountId": "A-01",
  "body": "Ghi chú mẫu",
  "attachments": [],
  "serverRevision": 8,
  "updatedAt": "2026-12-15T09:30:00Z"
}
~~~

`updatedAt` là thời điểm ví dụ ISO 8601 UTC, không phải server thực. JSON field names phải được chốt qua OpenAPI/JSON Schema/serializer, **không** giả Kotlin/Swift property names luôn match wire protocol.

### 14.1. Versioning checklist

- `schemaVersion` là version contract hay migration của local database? Không dùng một field cho cả hai nếu timeline khác.
- Field thiếu khác `null` hoặc empty string không? Tất cả cần semantics riêng.
- `ownerAccountId` do server xác thực; client không quyết định quyền chỉ từ field.
- `serverRevision` có tăng theo resource không, hay dùng opaque ETag/cursor?
- Timestamp là UTC instant hay local wall time, có precision micro/milliseconds không?
- Unknown enum case có thể xuất hiện từ server mới không? Client cũ fail closed hay dùng fallback?
- Backward compatibility với app offline nhiều tháng chưa update như thế nào?
- Migrations có bảo toàn draft/user attachments/outbox idempotency không?

### 14.2. Những chuyển đổi bắt buộc có test

~~~text
JSON/HTTP (untrusted wire)
  ↓ parse, schema-check, size-limit
Validated NoteDtoV2
  ↓ authorization/mapping
Domain Draft
  ↓ local repository transaction
Room DraftEntity / SwiftData or SQLite record
  ↓ map to ScreenState
Compose UI / SwiftUI
~~~

Không tự đặt `serverRevision=0` khi server thiếu field bắt buộc; không thay `updatedAt` bằng current device time một cách im lặng. Dùng typed parse/migration error và giữ draft đã lưu.

## 15. Thời gian: dùng chung nghĩa, không dùng chung đồng hồ giả

Thời gian là một nguồn lệch hệ điều hành đặc biệt nguy hiểm:

| Giá trị | Có nên dùng chung nghĩa? | Rủi ro |
| --- | --- | --- |
| Server revision/cursor | Có, theo API contract | Nhầm revision với wall time |
| Unix epoch milliseconds | Có nếu range/precision rõ | Swift `Date.timeIntervalSince1970` là seconds |
| Local calendar date | Có nếu timezone/calendar/locale rõ | DST và midnight boundary |
| Client wall-clock now | Chỉ khi inject/read từ port | User đổi giờ hệ thống |
| Monotonic elapsed time | Có ở policy như `elapsedMillis` | Wall time không monotonic |
| UI localized date label | Có guideline | Android/iOS locale formatting khác |
| Background deadline | Có business policy | Android/iOS scheduling khác |

### 15.1. Rule mẫu: chặn dữ liệu hết hạn phải dựa vào nguồn nào?

Để tính “chưa quá 15 phút từ sự kiện”, nếu dùng local wall clock từ device có thể bị thay, UI có thể hiển thị sai. Với auth/security, backend xác thực expiry; client có thể dùng injected clock và leeway cho UX. Nếu service yêu cầu TTL chính xác, định nghĩa server-issued expiry/clock skew handling và không tin client một mình.

### 15.2. Clock là port thay vì global call

~~~kotlin
// commonMain: pure time decision
interface Clock {
    fun nowEpochMillis(): Long
}

fun isWithinWindow(
    createdAtMillis: Long,
    nowMillis: Long,
    windowMillis: Long
): Boolean {
    if (windowMillis < 0L) return false
    if (nowMillis < createdAtMillis) return false
    return nowMillis - createdAtMillis <= windowMillis
}
~~~

**Chú ý:** phép trừ `Long` có thể overflow ở dữ liệu cực trị; production guard/range-bound timestamps hoặc dùng overflow-safe duration logic. Với device monotonic time, không lưu cùng instant như UTC epoch; tách types và mục đích.

### 15.3. iOS Foundation và Android timezone

Swift `Date` lưu instant, format ra UI theo locale/timezone; Android `java.time.Instant`/`ZonedDateTime` có semantics riêng. Đồng nhất **contract UTC/time-zone ID và calendar policy**, không chuyển nguyên `Date`/`Calendar`/`NSDate`/`ZonedDateTime` qua domain boundary khi không có lý do. Apple khuyến nghị `ISO8601DateFormatter` cho ISO 8601 và formatter có locale/timezone rõ nếu dùng format cố định.

Nguồn: [Apple DateFormatter](https://developer.apple.com/documentation/foundation/dateformatter), [Android Java Time Guidance](https://developer.android.com/reference/java/time/Instant).

## 16. Số, tiền, tọa độ và file metadata: không để UI format thành business rule

| Loại dữ liệu | Shared representation | Adapter responsibility | Bẫy |
| --- | --- | --- | --- |
| Tiền | Minor units + currency code hoặc decimal exact | Locale formatter, gateway | `Double` rounding |
| Kích thước file | Bytes kiểu `Long` nonnegative | Đo từ file/content provider | MB vs MiB |
| Vị trí | Latitude/longitude + accuracy + timestamp | OS permission/sensor/precision | Không có phép đo chính xác tuyệt đối |
| Khoảng cách | Metres finite/nonnegative | Sensor/map APIs | ° vs radians/metres |
| Phần trăm | Basis points/int với range | UI localization | Floating 0.1 + 0.2 |
| ID | Opaque string scoped to account/tenant | UUID generation/persistence | Thay ID sau retry |
| MIME type | Canonical advertised type + inspect content | File picker/content resolver | Tin extension quá mức |

### 16.1. Ví dụ tính theo minor units

Một khoản phí giả định `12.300 VND` với phụ phí `2.700 VND`:

\[
12\,300 + 2\,700 = 15\,000\ \text{VND}
\]

Trong code domain có thể lưu `feeMinor: Long` và `surchargeMinor: Long`, nhưng **VND có số chữ số thập phân theo chuẩn tiền tệ cần được kiểm từ nguồn đáng tin**; business contract phải định nghĩa minor unit rõ (không tự giả mọi loại tiền đều chia 100). Tính cộng bằng integer có range/overflow check; UI format theo locale của Android/iOS.

### 16.2. Vị trí không nên được chuẩn hóa thiếu nguồn gốc

`GeoPoint(lat, lon)` chung có thể có hai số `Double` nhưng thiếu accuracy và timestamp khiến policy “chỉ attach vị trí chính xác khi user đồng ý” không thể được chứng minh. Cho domain input có accuracy/metres, capture-time, consent reference theo product contract. Adapter Android/iOS lấy OS location, xác minh finite/range và user permission; core chỉ quyết định đủ điều kiện.

## 17. State machine dùng chung: logic khác tác vụ thực thi

Tránh để `SyncState` vừa biểu thị “UI spinner” vừa biểu thị “server đã ACK”. Một state machine thuần của outbox có thể:

~~~mermaid
flowchart LR
    LOCAL["LOCAL_SAVED"] --> QUEUED["QUEUED"]
    QUEUED --> SENDING["SENDING"]
    SENDING --> ACKED["ACKED"]
    SENDING --> RETRY["RETRY_WAIT"]
    RETRY --> QUEUED
    SENDING --> CONFLICT["CONFLICT"]
    CONFLICT --> QUEUED
~~~

**Cạnh `CONFLICT → QUEUED` chỉ có sau khi đã giải xung đột theo business rule**, không tự chạy khi retry. `ACKED` là bằng chứng server đã nhận/thực thi operation theo API contract; nhận HTTP response không hợp lệ hoặc “request sent” không đủ. Kết nối mạng, work scheduler và database transactions nằm ở platform repository/transport adapter.

### 17.1. Kotlin reducer minh họa

~~~kotlin
enum class SyncStatus {
    LOCAL_SAVED,
    QUEUED,
    SENDING,
    RETRY_WAIT,
    ACKED,
    CONFLICT
}

enum class SyncEvent {
    ENQUEUE,
    BEGIN_SEND,
    RETRYABLE_FAILURE,
    SERVER_ACK,
    SERVER_CONFLICT,
    RETRY_TIMER_FIRED,
    CONFLICT_RESOLVED
}

sealed interface SyncTransition {
    data class Changed(
        val next: SyncStatus
    ) : SyncTransition

    data object Illegal : SyncTransition
}

fun reduceSync(
    current: SyncStatus,
    event: SyncEvent
): SyncTransition {
    val next = when (current to event) {
        SyncStatus.LOCAL_SAVED to
            SyncEvent.ENQUEUE -> SyncStatus.QUEUED

        SyncStatus.QUEUED to
            SyncEvent.BEGIN_SEND -> SyncStatus.SENDING

        SyncStatus.SENDING to
            SyncEvent.RETRYABLE_FAILURE -> SyncStatus.RETRY_WAIT

        SyncStatus.SENDING to
            SyncEvent.SERVER_ACK -> SyncStatus.ACKED

        SyncStatus.SENDING to
            SyncEvent.SERVER_CONFLICT -> SyncStatus.CONFLICT

        SyncStatus.RETRY_WAIT to
            SyncEvent.RETRY_TIMER_FIRED -> SyncStatus.QUEUED

        SyncStatus.CONFLICT to
            SyncEvent.CONFLICT_RESOLVED -> SyncStatus.QUEUED

        else -> null
    }
    return next?.let {
        SyncTransition.Changed(it)
    } ?: SyncTransition.Illegal
}
~~~

### 17.2. Những gì reducer không biết

- Không biết network reachability, Android WorkManager, iOS BGTask hay URLSession.
- Không xác thực HTTP ACK signature/session/resource identity.
- Không ghi `SyncStatus` bền vào DB; repository phải commit state cùng outbox operation transaction.
- Không tự giải conflict; chỉ chấp nhận event `CONFLICT_RESOLVED` từ luồng đã được xác minh.
- Không tự đảm bảo exactly-once delivery: retry có thể gửi lại, server phải hỗ trợ idempotency nếu cần.

### 17.3. Một transition test đáng viết

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals

class SyncReducerTest {
    @Test fun ackOnlyAfterSending() {
        assertEquals(
            SyncTransition.Illegal,
            reduceSync(
                SyncStatus.LOCAL_SAVED,
                SyncEvent.SERVER_ACK
            )
        )
        assertEquals(
            SyncTransition.Changed(SyncStatus.ACKED),
            reduceSync(
                SyncStatus.SENDING,
                SyncEvent.SERVER_ACK
            )
        )
    }
}
~~~

Một UI text `“Đã đồng bộ”` phải render từ durable/reconciled server state, **không** từ việc người dùng bấm Send.

## 18. Offline-first, conflict và retry: chia sẻ decision, không chia sẻ OS scheduler

### 18.1. Ba thứ cần tách

1. **Queuing policy:** Khi nào một local mutation hợp lệ đi vào outbox, operation ID nào, retry state nào. Có thể dùng chung source/contract.
2. **Scheduling mechanism:** Android WorkManager, constraints, foreground service; iOS BGTaskScheduler/URLSession background transfer và hệ thống cấp thời gian. Thường platform-specific.
3. **Backend sync semantics:** Idempotency, revision/cursor, conflict response và auth. Phải đồng nhất qua cả hai client và server.

### 18.2. Conflict không thể giải chỉ bằng “timestamp mới hơn thắng”

Nếu Android A sửa draft offline và iOS B sửa cùng note trên server, so hai client timestamps có thể sai vì clock skew, timezone và precision. Nên dựa server revision, ETag/If-Match, operation history hoặc domain merge rule theo API contract. Với nội dung text không có CRDT, **không** tự nối text hay overwrite xung đột nếu người dùng có thể mất dữ liệu.

| Trường hợp | Decision chung | Platform action riêng |
| --- | --- | --- |
| Server revision = base revision | Cho phép normal update | HTTP request + DB transaction |
| Server revision đã tăng | Conflict/fetch latest | Android/iOS sync worker |
| Offline/mạng lỗi tạm | Retry với same operationId | Scheduling OS khác |
| HTTP 401 bị thu hồi phiên | Stop retry, require re-auth | Keychain/Keystore + native login |
| User logout A rồi login B | Reject pending commit vào B | Cancel/clear scope theo OS |
| Server ACK valid | Mark ACKED, prune outbox theo policy | Repository atomic write |

### 18.3. Không có “một shared worker” tự giải quyết mọi platform rule

Có thể dùng chung **UploadEligibilityPolicy** nhận battery/network/account snapshots và trả reason, nhưng trạng thái network/battery phải được OS adapter đọc và scheduler được đăng ký đúng API/lifecycle. Android có thể có periodic WorkManager constraints, iOS background task không đảm bảo chạy ngay theo mong muốn; kết quả nghiệp vụ phải chịu được delay/process death ở cả hai.

Nguồn: [Android offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first), [Apple BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks), [Android WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).

## 19. Authentication, authorization và session: chia sẻ quy tắc không tạo quyền

Một shared domain library có thể trả `OwnerMismatch` khi mutation được gắn với tài khoản khác phiên hiện tại. Nhưng đó là **client-side guard**, không thay backend kiểm auth token, tenant ownership, server-side resource permissions.

| Quy tắc | Nên dùng chung? | Nơi thực thi có thẩm quyền |
| --- | --- | --- |
| “Không lưu draft A vào scope B” | Có, guard và test | Native repository transaction + backend |
| Operation ID không đổi khi retry | Có | Native outbox + server idempotency |
| Token hết hạn cần re-auth | Có, error state semantics | Identity server/secure session manager |
| Token đặt ở đâu? | Không dùng chung OS implementation | Android Keystore, iOS Keychain |
| Refresh token concurrent dedup | Có thể chung decision/single-flight logic | Adapter storage/network/session |
| User đã cấp camera permission? | Không từ domain type tự suy | OS permission manager |
| Logout hủy pending mutation | Có contract | Native operation scope + transaction owner check |
| Backend cho phép đọc note? | Có client UX rule nhưng **không authority** | Backend authorization |

### 19.1. “Cùng model Account” không được làm lộ session token

Định nghĩa `AccountId`/`SessionGeneration` có thể chung, nhưng không serialize refresh token vào shared `User` model rồi đưa qua SwiftUI/Compose/analytics. API bên ngoài core nên trả **opaque session context tối thiểu**; secure credential storage thực hiện tại platform adapter.

### 19.2. Session race cần check lại ở commit

~~~text
t0: Android A session generation 12
t1: SaveDraft FN-204 begins for account A-01
t2: Await local I/O/network response
t3: User logs out A; logs into B-02 generation 13
t4: Old completion arrives
Expected:
  Old SaveDraft does NOT commit in B-02 repository scope.
  Old result does NOT update B screen.
  Any server mutation must still pass backend auth.
~~~

Pure function `mayCommit(op.ownerAccountId, session.accountId, generation)` là một phần chính sách; nhưng nếu chỉ gọi lúc `t1` thì còn TOCTOU. Adapter phải kiểm lại **trong transaction boundary**, cancel/ignore obsolete callbacks và có account-scoped storage.

## 20. Quyền, cảm biến, file và tác vụ nền: chia sẻ kết quả tối giản

Đừng xuất `Context`/`CLLocationManager`/`UIImage`/`PHAsset`/`Uri` qua shared API. Domain có thể cần giá trị:

~~~kotlin
data class LocationEvidence(
    val latitudeDegrees: Double,
    val longitudeDegrees: Double,
    val horizontalAccuracyMetres: Double?,
    val capturedAtEpochMillis: Long
)

fun acceptableLocation(e: LocationEvidence): Boolean {
    if (!e.latitudeDegrees.isFinite() ||
        e.latitudeDegrees !in -90.0..90.0
    ) return false
    if (!e.longitudeDegrees.isFinite() ||
        e.longitudeDegrees !in -180.0..180.0
    ) return false
    val accuracy = e.horizontalAccuracyMetres
    if (accuracy != null &&
        (!accuracy.isFinite() || accuracy < 0.0)
    ) return false
    return e.capturedAtEpochMillis > 0L
}
~~~

**Giới hạn nghiêm trọng:** ví dụ không xác thực consent, fake location, nguồn timestamp, địa điểm nhạy cảm hay mức precision cần thiết. Accuracy có thể unknown/null; business phải quyết định có cho phép unknown không — hàm trên cho qua null và **không tự chứng minh tọa độ đáng tin**. Domain chỉ kiểm input well-formed; Android/iOS adapter mới biết OS permission, sensor/provider và user intent.

### 20.1. Phân loại thiết bị theo data vs behavior

| Device feature | Chuẩn hóa ở core | Giữ riêng theo OS |
| --- | --- | --- |
| Camera | Attachment metadata, size/type policy | CameraX/AVFoundation, orientation, OS permission |
| Photos | Chosen media reference/consent policy | Android Photo Picker/iOS PhotosPicker |
| Location | GeoPoint + accuracy/time policy | LocationManager/Core Location |
| Biometric auth | Authenticated yes/no kết quả ngắn hạn | BiometricPrompt/LocalAuthentication |
| Notification | Eligibility/schedule intent | NotificationManager/UNUserNotificationCenter |
| Background upload | Retry state/priority/idempotency | WorkManager/URLSession/BGTask |
| Secure storage | “Keep token secret” requirement | Keystore/Keychain + platform semantics |
| Persistent DB | Repository port + migration invariants | Room/SQLite/SwiftData/Core Data |
| Navigation | Destination IDs theo nghiệp vụ nếu thật cần | Android back stack/iOS NavigationStack |

### 20.2. UI accessibility không chỉ là “cùng label”

Cả TalkBack và VoiceOver cần semantic labels/hints/order nhưng `Modifier.semantics` và `accessibilityLabel` có API khác. Có thể giữ **shared content descriptions/translation keys** cho cùng nghĩa, nhưng focus traversal, dynamic type và system gestures phải test trên từng OS. Ép chia sẻ UI mà quên native accessibility là chi phí thực, không phải free reuse.

## 21. Port-and-adapter: interface là ranh giới chia sẻ

Định nghĩa port ở shared domain khi nó biểu diễn **nhu cầu nghiệp vụ**, không phải tên API hệ điều hành. Ví dụ:

~~~kotlin
// shared/src/commonMain/kotlin/domain/Ports.kt
package fieldnotes.domain

interface TimeSource {
    fun nowEpochMillis(): Long
}

interface DraftStore {
    suspend fun saveLocally(
        draft: DraftCandidate,
        createdAtMillis: Long,
        operationId: String
    ): LocalSaveReceipt
}

data class LocalSaveReceipt(
    val accountId: String,
    val noteId: String,
    val operationId: String,
    val durable: Boolean
)
~~~

**Hợp đồng port:** một `LocalSaveReceipt(durable=true)` chỉ được adapter trả sau một transaction/atomic durable write thành công, không phải sau khi cập nhật in-memory list. `operationId` phải được giữ ổn định qua retry; store đảm bảo dedup/idempotency local theo policy. Nếu lưu thất bại, port phải báo typed error/exception được quy hoạch, không báo durable=true.

### 21.1. Inject implementation từ platform

~~~mermaid
flowchart TD
    CORE["commonMain SaveDraftUseCase"] --> STORE["DraftStore interface"]
    CORE --> CLOCK["TimeSource interface"]
    AND["Android composition root"] --> ROOM["RoomDraftStore"]
    AND --> ACLOCK["AndroidTimeSource"]
    IOS["iOS composition root"] --> SQL["SQLite/SwiftData Adapter"]
    IOS --> ICLOCK["iOSTimeSource"]
    ROOM --> STORE
    SQL --> STORE
    ACLOCK --> CLOCK
    ICLOCK --> CLOCK
~~~

Một iOS app Swift dùng KMP có thể truyền wrapper/adapters qua exported protocol/factory tùy interop mechanism; không mặc định Swift implement mọi Kotlin interface dễ như một native Swift protocol. Có thể giữ storage ở Kotlin shared nếu thư viện multiplatform đáp ứng security/offline requirements và build support, nhưng platform file/keychain/scheduler APIs vẫn phải được kiểm ở adapter.

### 21.2. Khi nào interface khiến dự án phức tạp hơn?

Nếu một hàm `formatBuildLabel` thuần không có I/O, tạo interface/DI container riêng chỉ để “hỗ trợ iOS” là overengineering. **Port phù hợp ở nơi boundary có side effects hoặc khả năng thay implementation/test**, không phải bắt mọi data class phải đi qua interface.

## 22. Use case chung: orchestration có thể dùng chung nhưng commit phải bảo toàn owner

Một use case có thể phối hợp các pure decisions và `DraftStore`. Vấn đề là đoạn `suspend` có thể chờ I/O rồi tài khoản đổi. Vì vậy, use case **không được giữ reference tới active UI** và storage adapter phải kiểm account ở boundary/transaction. Mã dưới đây cho thấy logic **được chia sẻ**, không thay thế quy tắc session thực tế.

~~~kotlin
// commonMain — simplified educational orchestration
sealed interface SaveDraftResult {
    data class ValidationError(
        val code: DraftErrorCode
    ) : SaveDraftResult

    data object OwnerMismatch : SaveDraftResult
    data class LocallySaved(
        val receipt: LocalSaveReceipt
    ) : SaveDraftResult
}

class SaveDraftUseCase(
    private val store: DraftStore,
    private val clock: TimeSource
) {
    suspend fun run(
        candidate: DraftCandidate,
        authenticatedAccountId: String,
        operationId: String
    ): SaveDraftResult {
        if (candidate.ownerAccountId !=
            authenticatedAccountId
        ) return SaveDraftResult.OwnerMismatch

        val validation = DraftPolicy.validate(candidate)
        if (validation is DraftDecision.Rejected) {
            return SaveDraftResult.ValidationError(
                validation.code
            )
        }

        val receipt = store.saveLocally(
            draft = candidate,
            createdAtMillis = clock.nowEpochMillis(),
            operationId = operationId
        )
        if (receipt.accountId !=
            authenticatedAccountId
        ) return SaveDraftResult.OwnerMismatch

        return SaveDraftResult.LocallySaved(receipt)
    }
}
~~~

### 22.1. Những gì mẫu này **chưa** bảo đảm

- Nếu adapter `store.saveLocally` đã **ghi nhầm** vào B nhưng trả receipt A, check sau khi viết không rollback được: **store phải kiểm owner/current-session generation trước và trong transaction**, không chỉ use case nhìn receipt.
- `operationId` do caller tạo/persist, phải validate nonblank/unique scope. Sample chưa làm, để minh họa separation; production bổ sung typed `OperationId` và idempotency checks.
- `TimeSource` trả wall clock có thể sai, không được dùng làm server revision authority.
- `suspend` có cancellation semantics phụ thuộc coroutine scope; cancellation không tự hoàn tác DB/server side effects đã commit.
- Nếu store ném exception, ví dụ chưa map thành typed errors; cần policy error mapping trong production và có tests.
- Return `LocallySaved` không được hiển thị thành `“Đã đồng bộ”`; chỉ ACK server mới là sync success.

### 22.2. Điều kiện để thật sự dùng chung orchestration

Nếu cả hai platform có cùng thứ tự logical operations, error policy, transaction boundary và test coverage, module này có giá trị. Nếu một platform cần OS-specific flow hoàn toàn khác, có thể chỉ chia sẻ `DraftPolicy.validate` và `SyncReducer`, để orchestration riêng.

## 23. Dependency inversion không đồng nghĩa mọi implementation phải nằm trong shared library

Ba phương án đều hợp lệ:

1. **Shared pure core + native repositories:** KMP core quyết định, Android/iOS viết adapters theo API/DB hiện có.
2. **Shared core + shared data implementation:** Dùng KMP-capable Ktor, SQLDelight, kotlinx.serialization hoặc thư viện tương thích và tách driver/transport per target. Phải kiểm migration, background behavior, schema và lifecycle.
3. **Shared specification + riêng native code:** Không dùng shared binary nhưng unit tests/fixtures và OpenAPI contract giữ parity.

### 23.1. Đánh đổi I/O sharing

| Câu hỏi | Khi chia sẻ data layer | Khi giữ native data layer |
| --- | --- | --- |
| HTTP client | Ít duplicate API logic | Giữ URLSession/Retrofit behavior riêng |
| Serialization | Một schema/mapper code | Generated DTO/tests có thể đủ |
| DB schema | Có thể migration chung | Hợp với Room/SwiftData cụ thể |
| Offline policy | Shared queue/concurrency decisions | Dễ tận dụng native OS scheduling |
| Secrets | Vẫn cần platform secure storage | Native Keychain/Keystore sẵn |
| Debug | Trace Kotlin/Native + Swift bridge | Team quen platform tools hơn |
| Performance | Có thể giảm duplicate business logic | Ít interop/cross-runtime overhead |
| Build | Gradle + Xcode coordination | Hai pipelines độc lập hơn |

Không giả SwiftData/Room có migration semantics, WAL, encryption, transactions giống nhau. Nếu dùng shared DB library, các adapter drivers vẫn cần integration tests trên thiết bị và test data retention/migration.

## 24. Model không nên mang OS resource handles qua biên

Một đối tượng ảnh trong Android có thể là `content://...` URI có grants tạm thời; iOS PhotosPicker trả `PhotosPickerItem`/representation cần load với lifetime/permission riêng. Lưu các handles này thẳng trong shared `Draft` rồi mong có thể serialize/restore sau process death sẽ gây lỗi.

Thay vào đó:

~~~text
Picker result (platform type)
    ↓ copy/validate/permission/ownership
App-controlled durable file or uploaded media id
    ↓ record metadata with account scope
Shared AttachmentRecord
    - attachmentId
    - ownerAccountId
    - mimeType
    - sizeBytes
    - checksum?
    - localLogicalRef
    - uploadStatus
    ↓ adapter resolves localLogicalRef
Platform app-private storage / upload transport
~~~

### 24.1. Logical reference không phải path tùy ý

`localLogicalRef` là opaque key trong app-owned repository, không phải absolute filesystem path do web/API/user input cung cấp. Adapter kiểm reference thuộc current account, file tồn tại/đã được cấp quyền, MIME/size/content và bảo vệ khỏi path traversal. Shared code chỉ cầm token/id đã validate và không quyết định OS sandbox path.

### 24.2. Điều gì chia sẻ được của camera/orientation?

Có thể chia sẻ **quy tắc metadata**: ảnh đã chuẩn hóa orientation, max pixel dimensions/bytes, gắn capture-time/camera-facing nếu cần; nhưng CameraX/AVFoundation photo capture, EXIF normalization, iOS image picker, process lifecycle đều cần platform-specific implementations. Chia sẻ một hàm “mirror X-axis?” thuần có thể đúng, nhưng chỉ sau khi tọa độ và rotation conventions được định nghĩa rõ và test cả hai thiết bị.

## 25. UI state, navigation và lifecycle thường giữ riêng khi dùng UI native

Android dùng Activity/Fragment/Compose với lifecycle, `SavedStateHandle` và system back; iOS dùng SwiftUI NavigationStack/scene lifecycle, scene restoration và app background policies. Hai screens có cùng business event **SubmitDraft** không có cùng view tree và UI state serialization.

| Business event/decision chung | Android UI action | iOS UI action |
| --- | --- | --- |
| `RequestSubmit` | ViewModel gửi use case | Observable state model gửi use case |
| `ValidationError(BODY_TOO_LARGE)` | Compose error semantics | SwiftUI localized validation |
| `LocallySaved` | Toast/snackbar/message theo UX | Confirmation/banner theo UX |
| `ConflictDetected` | Mở conflict resolution UI | Sheet/push destination theo UX |
| `NeedsPermission(Camera)` | Activity Result/OS permission | System privacy prompt/PhotosPicker |
| `BackgroundRetryScheduled` | WorkManager state/observer | BGTask/URLSession state |
| `AccessibilityAnnouncement` | TalkBack semantics | VoiceOver accessibility |

**Định nghĩa cùng state enum không làm lifecycle giống nhau.** Cần điều tra những state nào phải sống qua rotation, process death hoặc scene discard, và ai bảo đảm durability. Domain state (draft/outbox) nên ở repository; ephemeral focus/scroll/text selection thuộc UI.

### 25.1. Shared UI không phải luôn sai

Flutter, React Native và Compose Multiplatform có thể giúp chia sẻ UI khi sản phẩm/team phù hợp. Nhưng đây là **lựa chọn ở tầng khác**: cùng framework UI vẫn cần platform adapters và OS-specific tests; không được dùng tiêu chí “UI share được” để suy authorization, permissions và background tasks cũng share được.

## 26. Kotlin Multiplatform: `commonMain`, `androidMain` và `iosMain`

Kotlin Multiplatform (KMP) cho phép common Kotlin source biên dịch cho Android và iOS targets. Có thể **giữ UI Jetpack Compose/View trên Android và SwiftUI trên iOS**, chỉ chia sẻ domain logic. KMP không tự đòi dùng Compose Multiplatform UI.

~~~text
shared/
  src/
    commonMain/kotlin/
      domain/DraftPolicy.kt
      domain/SyncReducer.kt
      domain/DraftStore.kt
    commonTest/kotlin/
      domain/DraftPolicyTest.kt
      domain/SyncReducerTest.kt
    androidMain/kotlin/
      AndroidTimeSource.kt
      AndroidDataAdapter.kt
    iosMain/kotlin/
      IosTimeSource.kt
      IosDataAdapter.kt

androidApp/
  Compose UI, permissions, WorkManager

iosApp/
  SwiftUI, PhotosPicker, BGTask, Keychain
~~~

Sơ đồ source sets này là **minh họa**, không phải project Gradle/IDE đã được tạo. `iosMain` thường dùng làm shared iOS source set theo default hierarchy; project thực còn cần target configuration, framework integration và CI tương ứng.

### 26.1. `expect/actual` hợp với platform primitives có contract nhỏ

~~~kotlin
// commonMain
package fieldnotes.platform

interface TimeSource {
    fun nowEpochMillis(): Long
}

expect fun platformTimeSource(): TimeSource
~~~

~~~kotlin
// androidMain
package fieldnotes.platform

actual fun platformTimeSource(): TimeSource =
    object : TimeSource {
        override fun nowEpochMillis(): Long =
            System.currentTimeMillis()
    }
~~~

~~~kotlin
// iosMain
package fieldnotes.platform

import platform.Foundation.NSDate

actual fun platformTimeSource(): TimeSource =
    object : TimeSource {
        override fun nowEpochMillis(): Long =
            (NSDate().timeIntervalSince1970 * 1_000.0).toLong()
    }
~~~

**Chú ý:** `NSDate.timeIntervalSince1970` tính bằng **giây**, nên nhân 1.000 thành milliseconds; Android System.currentTimeMillis() đã là milliseconds. Đây là wall-clock adapter, không phải monotonic clock, không là nguồn authority cho server revision. Khi áp dụng thật, ba blocks là ba files/source sets và phải kiểm Kotlin Native/Gradle version.

### 26.2. Interface/DI hay `expect/actual`?

Nên ưu tiên interface/DI khi cần nhiều implementations (prod/test), thay đổi theo session, muốn inject Clock/DB/network vào use case, cần quản lý lifecycle hoặc mock behavior. `expect/actual` phù hợp với platform primitive nhỏ khi các source sets bắt buộc cung cấp implementation tương ứng. KMP docs đưa ra **multiplatform libraries, expect/actual, interface và entry point injection** như các lựa chọn, không bắt mọi I/O phải dùng expect/actual.

Nguồn: [KMP source sets](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html), [Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html).

## 27. Kotlin/Swift interoperability: public API là hợp đồng riêng

Một domain model Kotlin gọn chưa chắc Swift API của exported framework cũng gọn. Với Objective-C-compatible Kotlin/Native framework:

| Kotlin | Qua Swift/Obj-C bridge thường gặp | Điều phải test |
| --- | --- | --- |
| `String`/`Int`/`Boolean` | Bridged types/boxing | Nullability, width, overflow |
| `data class` | Class-like API, không là Swift `struct` | Equality, copying, ownership |
| `enum class` | Class-like Obj-C mapping | Exhaustiveness/future cases |
| `sealed` hierarchy | Interfaces/classes | Không tự thành Swift associated-value enum |
| `suspend fun` | Completion handler, một số Swift async interop | Cancellation/errors/version |
| `Flow` | Cần adapter cho stream/observer | Lifecycle, backpressure, thread |
| Exception | `@Throws`/NSError mapping tùy route | Avoid unhandled termination |
| Collections/generics | Bridged collections/types | Runtime casts, type erasure |
| Value/inline class | Support phụ thuộc export route | Public wrapper DTO |
| Callback closure | Cross-runtime references | Retain cycle, actor/thread |

### 27.1. Không đánh đồng Objective-C framework export và Swift export

- **Objective-C-compatible Kotlin/Native export** có quy tắc header/bridging, `@Throws`, `suspend` và enum khác Swift native syntax.
- **Swift export** trong các Kotlin toolchains mới có mapping riêng cho types, `async`, cancellation, Flow. Feature availability/production readiness phụ thuộc **exact Kotlin version và export mode**. Không copy ví dụ Swift export rồi kỳ vọng API tương tự khi đang dùng Objective-C framework.

Nguồn: [Kotlin/Native Swift/Objective-C interop](https://kotlinlang.org/docs/native-objc-interop.html), [Kotlin Swift export mappings](https://kotlinlang.org/docs/native-swift-export-mappings.html).

### 27.2. Errors, concurrency và cancellation qua biên

Theo tài liệu Kotlin/Native Obj-C interop, một số exception không khai báo đúng `@Throws` có thể dẫn đến termination khi vượt biên. Swift Task cancellation không tự động đảm bảo mọi coroutine/DB operation đã hủy trên mọi export mechanism. Cần kiểm release version, lifecycle, cancellable observers và **không commit sau khi account/session thay đổi**.

### 27.3. Public facade nên nhỏ

~~~text
SwiftUI ViewModel
    ↓ explicit input DTO
KMP SharedFacade
    - validateDraft(...)
    - decideRetry(...)
    - observeDraftState(...) [via supported adapter]
    ↓ bounded result/error code
SwiftUI ViewModel
    ↓ native localized UI
~~~

Public ABI/API cần versioning, Xcode integration tests, Swift concurrency checks và framework binary delivery policy. Không xuất toàn bộ internal coroutine dispatcher/Android UI/native resource handles chỉ để tiết kiệm mapper.

## 28. Chỉ chia sẻ contract và golden tests: phương án hợp lệ

Nếu Android Kotlin/iOS Swift đang chạy production và chỉ có vài hàm giống nhau, thêm Gradle/Kotlin Native/Xcode integration có thể tốn hơn lợi ích. Một phương án khác:

1. Chốt invariant bằng tài liệu và event/state table.
2. Dùng OpenAPI/JSON Schema/Protobuf (nếu phù hợp) mô tả DTO.
3. Generate Kotlin/Swift models hoặc viết riêng với conformance tests.
4. Dùng cùng các JSON golden cases/error codes.
5. Chạy JVM/JUnit và XCTest theo CI của từng platform.
6. Đặt contract owner; mỗi change phải có test vector mới.
7. Backend tests xác nhận server hiểu contract.
8. Đo logic drift/maintenance thực trước khi chuyển sang shared runtime.

~~~json
{
  "caseId": "FN-VAL-UTF8-001",
  "contractVersion": 1,
  "input": {
    "noteId": "FN-204",
    "ownerAccountId": "A-01",
    "body": "ghi chú",
    "attachmentCount": 0
  },
  "expected": {
    "status": "ACCEPTED"
  }
}
~~~

JSON này là fixture ví dụ, **không được tự ghi thành file mới trong nhiệm vụ bài học**. Generated DTO giữ schema consistency nhưng không tự bảo đảm business invariant, DB migration hay UI state correctness; vẫn cần mapper ở boundary.

## 29. Flutter: chia sẻ Dart logic/UI nhưng vẫn có platform boundary

Flutter có thể dùng chung Dart business logic và widgets; khi phải gọi platform-specific APIs, Flutter dùng packages/plugins hoặc **platform channels**. Theo [Flutter architecture](https://docs.flutter.dev/resources/architectural-overview), `MethodChannel` truyền messages tới host Kotlin/Swift với codec; **mặc định không tự type-safe** ở boundary.

| Tầng | Có thể dùng chung Flutter | Vẫn riêng Android/iOS |
| --- | --- | --- |
| Domain validators/reducers | Dart functions/classes | OS security/auth enforcement |
| API DTO/serialization | Dart clients/repository | Native session/secure storage |
| UI widgets | Flutter widget tree | Embedding, OS semantics/accessibility |
| Camera/location | Dart plugin API | Native provider, permissions |
| Background work | Shared policy/state | OS scheduler, task lifetime |
| Key store | Plugin abstraction | Keystore/Keychain internals |
| Navigation/deep links | Flutter route contract | Android intents/iOS universal links |
| Crash/lifecycle | Shared event semantics | Native app/engine lifecycle |

### 29.1. Platform channel là một protocol cần version

~~~dart
// Dart: conceptual example; native handler is not provided.
import 'package:flutter/services.dart';

const nativeMedia = MethodChannel(
  'fieldnotes.example/media',
);

Future<String?> requestOneImage() async {
  return nativeMedia.invokeMethod<String>(
    'pickOneImage',
    <String, Object?>{'schemaVersion': 1},
  );
}
~~~

**Ví dụ không chạy** nếu app chưa đăng ký host plugin/MethodChannel tương ứng. Channel/method names, arguments và responses phải được typed/versioned/validated; native handler vẫn phải xác minh user intent, OS picker permissions và giới hạn file. `fieldnotes.example` là tên giả.

Flutter có thể dùng Pigeon để generate typed platform messaging; typed schema giúp giảm mismatch nhưng **không thay OS authorization, lifecycle và data retention tests**. Nguồn: [Flutter platform channels](https://docs.flutter.dev/platform-integration/platform-channels), [Flutter app architecture](https://docs.flutter.dev/app-architecture/guide).

## 30. React Native: JS/TS core và Turbo Native Modules

React Native có thể share TypeScript/JavaScript domain rules và UI. Với New Architecture, **Turbo Native Modules** dùng typed specs (Flow/TypeScript) và Codegen sinh native interfaces để đội Android/iOS implement. Typed modules không làm permission/hardware calls trở thành pure shared source.

| Thành phần | Có thể share | Cần kiểm riêng |
| --- | --- | --- |
| Validation/reducer | TS functions | Unicode/time/money parity |
| API data contract | Typed clients, generated schemas | Runtime response validation |
| UI/navigation | React Native components | Native lifecycle/back gestures |
| Secure storage | JS-facing facade | Keychain/Keystore |
| Camera/location | TurboModule/plugin interface | Native OS APIs/permissions |
| Background upload | Queue/eligibility policy | OS scheduling, headless runtime |
| Native feature | Typed module spec | Android/iOS implementation + ABI |

### 30.1. Type safety không thay trust boundary

Một typed TurboModule vẫn có thể nhận arbitrary file URI/account ID từ JavaScript. Native handler phải kiểm source, owner, consent, allowed operations, file handle lifetime và OS authorization. Nếu JavaScript bundle hoặc third-party package bị nhiễm, type definition không ngăn được hành vi xấu ở runtime.

Nguồn: [React Native Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction).

## 31. So sánh phương án theo nhu cầu sử dụng lại

| Hướng | Logic code reuse | UI | Interop | Chi phí/rủi ro |
| --- | --- | --- | --- | --- |
| Native Kotlin + Swift | Test/schema reuse, code riêng | Native | HTTP/API contract | Parity drift |
| KMP shared core | Kotlin commonMain cho cả hai | Có thể native | Kotlin/Swift framework | Build, ABI, version/interop |
| Flutter | Dart logic và widgets | Flutter | Platform channels/plugins | Engine, plugin/native lifecycle |
| React Native | JS/TS logic và UI | RN components | Turbo modules/codegen | JS/native runtime, OS bridge |
| Shared backend/spec | Backend authoritative + client rules | Native tùy ý | API schemas | Offline/client versioning |
| Portable C/C++ library | Core algorithms | Native | JNI/C/Swift C bridging | ABI, memory, FFI, symbols |

**Không có phương án tốt tuyệt đối.** Một nhóm mạnh Kotlin và chỉ muốn chia sẻ validation/sync policy có thể chọn KMP core. Một nhóm ưu tiên UI đồng nhất có thể đánh giá Flutter/React Native/Compose Multiplatform. Ứng dụng native đã có camera/background/offline phức tạp có thể chọn **shared specs/tests trước** để tránh migration lớn.

### 31.1. Các câu hỏi tránh chọn theo trào lưu

- Cùng invariant nào đang drift và tốn effort sửa?
- Android/iOS team có đủ kỹ năng debug runtime/interop của lựa chọn đó không?
- Có tăng CI build/Xcode integration complexity đáng kể không?
- Có làm app size, cold start, memory, accessibility hoặc battery tệ hơn không?
- Có được test trên simulator/physical devices và iOS min OS không?
- Server/backend auth vẫn authoritative chứ?
- Có thể triển khai dần từng module, rollback và giữ native UX không?

## 32. Ma trận điểm số ứng viên chia sẻ

Chọn 5 tiêu chí chấm **0–5**, càng cao càng phù hợp theo dự án. Trọng số tổng 100%.

| Tiêu chí | Trọng số | Điểm 5 | Điểm 0 |
| --- | ---: | --- | --- |
| **S** — rule ổn định | 25% | Ý nghĩa ít thay | Thay riêng từng OS |
| **P** — parity Android/iOS | 25% | Cùng logic/inputs | Hành vi khác bản chất |
| **I** — pure/isolation | 20% | Không side effects | OS/lifecycle coupling lớn |
| **M** — giảm bảo trì trùng | 15% | Có drift/bug lặp nhiều | Ít lợi ích |
| **C** — low interop cost | 15% | Types/API dễ tích hợp | FFI/runtime/build phức tạp |
| **Tổng** | **100%** | | |

\[
\text{Điểm phù hợp}=\frac{25S+25P+20I+15M+15C}{5}
\]

`0–100` là một **heuristic nội bộ**, không phải chuẩn công nghiệp. Nếu ứng viên vi phạm các hard constraints về data loss, privacy, authorization, platform availability hoặc testability, **không chọn chỉ vì có điểm cao**.

### 32.1. FieldNotes scoring minh họa

| Thành phần | S | P | I | M | C | Điểm/100 | Quyết định gợi ý |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `DraftPolicy.validate` | 5 | 5 | 5 | 4 | 5 | **97** | Core |
| `SyncReducer` | 5 | 5 | 5 | 4 | 4 | **94** | Core |
| Account-bound commit policy | 5 | 5 | 4 | 5 | 4 | **93** | Rule core, transaction guard OS |
| API DTO mapper | 4 | 5 | 4 | 4 | 3 | **82** | Core/generate khi hợp |
| Time-window policy | 3 | 4 | 4 | 3 | 3 | **69** | Core khi spec đủ |
| UI theme component | 3 | 3 | 2 | 3 | 2 | **53** | Tùy UI framework |
| Background scheduler | 2 | 3 | 2 | 2 | 1 | **42** | Adapter OS |
| Navigation implementation | 2 | 2 | 1 | 2 | 1 | **33** | Native nếu UI native |
| Camera permission prompt | 1 | 2 | 1 | 2 | 1 | **28** | Adapter OS |
| Photo picker implementation | 1 | 2 | 1 | 1 | 1 | **25** | Adapter OS |

### 32.2. Kiểm phép tính bằng tay

- Validation: `(25×5+25×5+20×5+15×4+15×5)/5 = 485/5 = 97`.
- Sync reducer: `(125+125+100+60+60)/5 = 470/5 = 94`.
- Camera permission: `(25+50+20+30+15)/5 = 140/5 = 28`.
- Background scheduler: `(50+75+40+30+15)/5 = 210/5 = 42`.

**Account guard 93 điểm không cho phép bỏ backend auth/transaction check.** Điểm chỉ ước lượng khả năng chia sẻ của *quy tắc*.

## 33. Tính chi phí sở hữu, không chỉ số dòng code

Dữ liệu effort **giả định**, đơn vị **ngày kỹ sư**, cho một module business logic FieldNotes:

| Thành phần effort | Hai native implementations | Shared KMP core |
| --- | ---: | ---: |
| Android implementation ban đầu | 24 | 7 adapter |
| iOS implementation ban đầu | 24 | 7 adapter |
| Shared core development ban đầu | 0 | 26 |
| CI đa target initial setup | 0 incremental | 6 |
| Swift interop initial work | 0 incremental | 4 |
| **Initial effort** | **48** | **50** |
| Bảo trì + drift fix mỗi năm | 14 | 8 |

Giả sử các dòng effort **không chồng lặp**, cùng lương/khả năng team và công việc khác giống nhau.

**Sau một năm:**

- Hai native implementations = `48 + 14 = 62 ngày`.
- Shared KMP = `50 + 8 = 58 ngày`.
- Chênh lệch = `4 ngày`, bằng `4/62 ≈ 6,45%` chi phí native.

**Sau hai năm:**

- Native = `48 + 2×14 = 76 ngày`.
- Shared = `50 + 2×8 = 66 ngày`.
- Chênh lệch = `10 ngày`, bằng `10/76 ≈ 13,16%` chi phí native.

**Không coi các số là forecast hay kết quả benchmark thực tế.** Với team ít kinh nghiệm Kotlin Native/iOS, interop/CI có thể tốn cao hơn; framework bug hoặc model migration có thể làm shared option tệ hơn. So thêm phương án **shared specs/golden tests** trước khi chốt.

### 33.1. Đo cả chất lượng, không chỉ effort

- Logic drift incidents giữa Android và iOS mỗi quý.
- Thời gian sửa một invariant trên hai apps.
- Shared module build/test time và CI target failures.
- Breaking Swift interop changes/Swift errors.
- Platform permission/lifecycle/data-loss regressions.
- Startup/memory/battery/size changes trên máy thật.
- Team ownership, debugger support, rollback lead time.
- App version compatibility khi users update không đồng thời.

## 34. Quy trình ra quyết định theo từng lát cắt, không di chuyển tất cả cùng lúc

1. **Tập hợp invariants:** Thu thập validation, state transitions, conflict/retry/authorization từ Android, iOS, backend và support incidents. Không lấy tên class hiện có làm danh sách “logic chung”.
2. **Chốt source of truth:** Có rule nào server đã định nghĩa? Platform nào được phép khác? Đặt owner của contract.
3. **Chỉ rõ input/output:** UTF-8/Unicode/timezone/units/error codes/null/version/cancellation. Tách pure decisions khỏi camera/network/DB.
4. **Xếp loại:** Shared source, shared specification-only, platform-specific implementation hoặc không cần abstraction.
5. **Viết golden fixtures:** Happy path, boundary, invalid input, session race, offline/version mismatch và platform quirks.
6. **Thử một vertical slice:** Chỉ đưa `DraftPolicy.validate` vào shared module, giữ native UI/DB; đo build, performance, Swift interop và QA.
7. **Chạy hai pipelines:** Android/JVM + iOS Native/Swift integration tests đúng targets/OS profiles.
8. **Version, rollout, rollback:** Chỉ mở rộng khi hai apps dùng contract được review và có đường revert nếu có regression.

### 34.1. Không biến “chia sẻ” thành ép buộc release cùng lúc

Android version A và iOS version B có thể tồn tại hàng tháng, trong khi backend tiếp tục triển khai. Shared library dùng chung mã nguồn **không làm các app đã phát hành được cập nhật tự động**. Cần compatibility matrix:

| Backend schema | Android client | iOS client | Kỳ vọng |
| --- | --- | --- | --- |
| v2 | v1 | v1 | Old fields vẫn hoạt động theo support policy |
| v2 | v2 | v1 | iOS v1 được fallback/unknown field behavior |
| v3 | v2 | v2 | Migration/feature flag có phối hợp |
| v3 | v1 (hết support) | v3 | Explicit upgrade UX/unsupported contract |

Versions là ký hiệu minh họa, không suy iOS và Android releases luôn đồng bộ. Compatibility là **hợp đồng runtime** giữa app đang cài và backend, không phải một điểm số từ build green.

### 34.2. Chia sẻ từng module để giữ khả năng rollback

Nếu validation core phát sinh bug trên iOS, không nên buộc toàn app di chuyển UI/database. Có thể revert thư viện, giữ protocol compatible hoặc tắt route mới bằng feature gating phù hợp. Module boundaries nhỏ, adapter contract versioned, test owners rõ cho phép đánh giá lợi ích thật và cách khắc phục.

## 35. FieldNotes case study: tám nhánh độc lập chọn mức chia sẻ

### 35.1. Fixture gốc

~~~yaml
# Synthetic educational fixture; no real user data.
scenario_id: "FN-SHARE-204"
android_client: "Android native Kotlin"
ios_client: "iOS native Swift"
accounts:
  A: "A-01"
  B: "B-02"
draft:
  id: "FN-204"
  owner: "A-01"
  body: "Ghi chú hiện trường"
  attachment_count: 2
  local_revision: 5
  server_revision: 8
sync_operation_id: "OP-204"
hard_limits:
  utf8_body_bytes: 4096
  max_attachments: 5
supported_api_schema: 2
sync_state: "QUEUED"
camera_permission: "not_requested"
network: "offline"
~~~

**Mỗi nhánh A–H reset lại fixture gốc**, trừ khi trong chính nhánh đó có nói thay đổi. Không cộng state/time từ nhánh trước. Ở fixture, local revision `5` và server revision `8` **không tự chứng minh conflict** nếu không có định nghĩa base revision; ta cần contract biết client đã sửa dựa trên revision nào.

### 35.2. Nhánh A — Validation bytes và Unicode

- **Đầu vào biến thể:** body là 1.025 `😀`, các trường khác hợp lệ.
- **Decision dùng chung:** reject `BODY_TOO_LARGE` vì `1.025×4 = 4.100 UTF-8 bytes`.
- **Cơ chế riêng:** Compose/SwiftUI hiển thị localized error và accessible announcement; không tự cắt text làm mất input.
- **Bằng chứng:** `commonTest` và Swift XCTest golden vector, backend request-size contract test.
- **Không suy:** UI 2.000 grapheme limit luôn trùng API byte limit.

### 35.3. Nhánh B — Server schema v2 trên client cũ

- **Setup:** Android v2 có `NoteDtoV2`, iOS v1 đang offline nhiều tuần, backend v2 thêm `serverRevision`.
- **Shared contract:** ý nghĩa của revision, unknown field handling, field optionality và fallback.
- **Phần không chia sẻ:** Room/SwiftData schema migration code, Xcode/Gradle generated DTO binaries.
- **Bằng chứng:** decode/migration tests trên Android v1/v2 và iOS v1/v2, không mất draft/outbox.
- **Expected:** clients theo support matrix hoặc migrate/fail với UX rõ, không gán revision giả.

### 35.4. Nhánh C — Retry sau timeout nhưng operation ID phải giữ

- **Setup:** `OP-204` được gửi, network timeout trước khi nhận ACK; không biết server đã ghi chưa.
- **Shared rule:** retry **cùng `OP-204`** khi API contract hỗ trợ idempotency; không sinh operation ID mới cho cùng logical mutation.
- **Platform implementation:** Android WorkManager và iOS BGTask/URLSession có scheduling riêng.
- **Bằng chứng:** fake transport + persisted outbox + controlled server duplicate request test.
- **Không suy:** “retry success” tự chứng minh exactly-once effects nếu server không hỗ trợ.

### 35.5. Nhánh D — Camera permission khác platform

- **Setup:** người dùng nhấn “Chọn ảnh” nhưng OS camera/photo permission không có hoặc user Cancel.
- **Shared contract:** attachment được thêm chỉ khi **user thực sự chọn** và metadata/file validation đạt.
- **Platform implementation:** Android Photo Picker và iOS PhotosPicker; permission UX/lifetimes khác.
- **Expected:** Cancel → 0 new attachments, draft còn nguyên; không tự gọi camera.
- **Bằng chứng:** Android instrumentation và iOS UI/XCTest + file/URI ownership assertion.

### 35.6. Nhánh E — Logout A/login B khi lưu local

- **Setup:** A tạo draft FN-204, write đang pending; logout A và login B trước khi I/O hoàn tất.
- **Shared rule:** account owner + session generation mismatch → reject commit/reply.
- **Platform implementation:** Repository DB transaction kiểm owner/current generation; OS lifecycle/coroutine/Task cancellation.
- **Bằng chứng:** B local database và UI không có note A; backend authorization độc lập.
- **Release blocker:** chỉ UI ẩn note A nhưng B database bị ghi là data isolation failure.

### 35.7. Nhánh F — Concurrent conflict giữa hai thiết bị

- **Setup:** A sửa note dựa trên server revision 5; server hiện revision 8 do thiết bị khác update.
- **Shared decision:** `baseRevision=5` khác server `8` → conflict; **không** tự ghi đè với device timestamp.
- **Platform implementation:** tải revision/preview, đưa user tới conflict UI native, giữ local draft durable.
- **Bằng chứng:** cùng conflict code và content preserved trên Android/iOS.
- **Không làm:** lấy `max(updatedAt)` từ hai client clocks làm authority.

### 35.8. Nhánh G — Swift interop có error/cancellation

- **Setup:** iOS gọi shared `suspend saveDraft`, người dùng rời màn hình trước khi lời gọi hoàn tất.
- **Shared contract:** operation cancellation được định nghĩa (may cancel waiting; durable write không đảo ngược), typed error/status.
- **Platform implementation:** Swift Task/interop adapter, lifecycle owner và repository scope.
- **Bằng chứng:** framework/Xcode build với đúng export mode, cancel test, không hiện kết quả cũ trên scene/tài khoản mới.
- **Không suy:** Kotlin JVM test pass nghĩa Swift concurrency/cancellation đã đúng.

### 35.9. Nhánh H — Chi phí tích hợp lớn hơn lợi ích

- **Setup:** chỉ có hai pure validators, mỗi nền tảng đã có tests; Swift iOS team không sẵn sàng bảo trì KMP framework.
- **Decision:** shared **schema + golden fixtures**, giữ Kotlin/Swift source riêng trước.
- **Bằng chứng:** conformance tests cùng fixtures, đo drift/maintenance sau vài releases.
- **Kết luận:** không dùng chung binary vẫn có thể là kiến trúc **đúng theo tiêu chí sản phẩm**.

### 35.10. Tóm tắt tám nhánh

| Nhánh | Chia sẻ phần nào? | Giữ riêng phần nào? | Oracle chính |
| --- | --- | --- | --- |
| A | UTF-8 validation | Native error UI | Same result code |
| B | API schema/revision semantics | DB migrations | No lost draft |
| C | Retry/idempotency rule | OS scheduling | Same logical operation |
| D | Attachment eligibility | OS picker/permissions | No unauthorized media |
| E | Owner/session guard | DB transaction/lifecycle | No A data in B |
| F | Conflict classification | Native conflict resolution UI | No lost update |
| G | Error/cancellation contract | Swift/Kotlin bridge | No stale callback |
| H | Shared spec/tests only | Two native implementations | Parity without KMP |

## 36. Ma trận hồi quy 60 ca cho phần dùng chung và nền tảng

Quy ước: **D** = domain/pure tests, **C** = cross-platform contract, **A** = Android integration, **I** = iOS integration, **B** = backend/security. Đây là **thiết kế test**, không phải kết quả đã chạy.

| ID | Test case | Tầng | Oracle/expected |
| --- | --- | --- | --- |
| TC01 | Valid draft Unicode tiếng Việt | D+C | Accepted same semantics |
| TC02 | Empty body | D+C | BLANK_BODY |
| TC03 | ASCII body 4.096 bytes | D+C | Accept boundary |
| TC04 | ASCII body 4.097 bytes | D+C | BODY_TOO_LARGE |
| TC05 | 1.025 emoji 4 UTF-8 bytes | D+C | BODY_TOO_LARGE |
| TC06 | Attachment count 5 | D+C | Accepted |
| TC07 | Attachment count 6 | D+C | Reject |
| TC08 | Attachment count negative | D+C | Reject |
| TC09 | Missing noteId | D+C | Missing ID |
| TC10 | Missing account owner | D+C | Missing owner |
| TC11 | Unicode NFC vs NFD tag | D+C | Explicit normalization policy |
| TC12 | NBSP/ZWJ whitespace differences | D+C | Parity vectors or documented mismatch |
| TC13 | DTO v1 missing v2 field | C+A+I | Compatible fallback or explicit error |
| TC14 | DTO v2 unknown enum case | C+A+I | Safe unknown handling |
| TC15 | Null vs absent API body | C+B | Distinct contract behavior |
| TC16 | Timestamp seconds vs milliseconds | D+C | No 1000× conversion bug |
| TC17 | Timezone midnight/DST crossing | D+C+A+I | Same calendar policy |
| TC18 | Client wall clock adjusted | D+C | Server revision not overwritten |
| TC19 | Monetary minor-unit rounding | D+C | Exact integer rule |
| TC20 | Location latitude >90 degrees | D+C | Reject invalid range |
| TC21 | Location accuracy negative | D+C | Reject invalid |
| TC22 | OS camera/photo permission denied | A+I | No media action |
| TC23 | Photo picker user Cancel | A+I | No new attachment |
| TC24 | Temp content URI expires | A+I | Durable copy/permission policy |
| TC25 | File MIME mismatch | A+I+B | Reject or safe process |
| TC26 | Image orientation different | A+I | Metadata and visual correctness |
| TC27 | Sync QUEUED → SENDING | D+C | Allowed transition |
| TC28 | LOCAL_SAVED → ACKED direct | D+C | Illegal transition |
| TC29 | SENDING → RETRY_WAIT | D+C | Allowed on retryable error |
| TC30 | SENDING → CONFLICT | D+C | Conflict state |
| TC31 | Conflict without resolution event | D+C | No automatic requeue |
| TC32 | Retry after lost ACK | D+C+B | Same operation ID |
| TC33 | Server returns idempotent duplicate ACK | C+B | One logical effect |
| TC34 | HTTP 401/revoked session | D+C+B | Stop/re-auth, not unlimited retry |
| TC35 | Server revision changed from base | D+C+B | Conflict, no blind overwrite |
| TC36 | Server cursor opaque string | C+B | Not parsed as timestamp |
| TC37 | Offline write then process death | A+I | Draft remains durable |
| TC38 | Outbox and note commit atomic | A+I | No orphan operation |
| TC39 | Android WorkManager delay | A | UI still shows local saved |
| TC40 | iOS BGTask deferred by OS | I | No false sync success |
| TC41 | Logout A while commit pending | D+A+I+B | No A data stored as B |
| TC42 | Same noteId across A/B | D+A+I | Account-scoped identity |
| TC43 | Shared UI shows server ACK too early | A+I | Not marked ACKED before server |
| TC44 | Swift Flow observer not disposed | I | No retain/stale scene updates |
| TC45 | Kotlin coroutine cancelled | D+I | No stale callbacks/unsafe commit |
| TC46 | Kotlin exception crossing Swift | I | Defined mapping, no termination |
| TC47 | Obj-C framework enum evolves | I+C | Safe unknown/default case |
| TC48 | Swift export vs Obj-C export build | I | Correct mode/version API |
| TC49 | iOS ARM64/device and simulator framework | I | Both build targets supported |
| TC50 | Android minSdk runtime | A | Shared core works on supported API |
| TC51 | Gradle/Kotlin Native toolchain update | A+I | Both target CI gates |
| TC52 | Versioned API schema old client/new server | C+B | Backward compatibility |
| TC53 | Unknown shared error code in app UI | A+I | Non-crashing fallback |
| TC54 | Flutter channel method unknown | A+I | No silent privileged action |
| TC55 | React Native TurboModule input wrong type | A+I | Validated rejection |
| TC56 | Shared model accidentally imports Android Context | D+I | commonMain build fails/architecture gate |
| TC57 | Client guard passes but server denies owner | B | Backend remains authoritative |
| TC58 | Shared rule changed without golden tests | D+C | CI/PR review blocks |
| TC59 | 59 tests pass, TC41 cross-account leak | A+I+B | Block release |
| TC60 | 60 definitions, 20 NOT_RUN on iOS | I | No claim 60/60 PASS |

### 36.1. Các tầng kiểm thử bổ sung nhau

- **D:** hàm thuần, golden fixtures, property tests và boundary values.
- **C:** wire schemas, error codes, version migrations, serializer behavior; test cả Kotlin/Swift/JS khi ứng dụng dùng stack đó.
- **A:** Android UI, permission, Room, WorkManager, process death, runtime API.
- **I:** iOS SwiftUI, Keychain, PhotosPicker, BGTask, Kotlin Native/Swift interop/cancellation, scene lifecycle.
- **B:** backend authorization, idempotency, cursor/revision semantics và compatibility.

### 36.2. Không dùng “cùng core” thay bằng chứng runtime

KMP `commonTest` pass trên JVM không chứng minh iOS simulator/compiler frameworks hoạt động. Flutter Dart unit test pass không chứng minh Camera plugin có OS permission. React Native TypeScript build pass không chứng minh TurboModule native thực thi đúng. Đòi cả **pure test + platform adapter integration + backend contract** cho các đường có side effects.

### 36.3. Thứ tự kiểm thử gợi ý

- **Mỗi PR:** common test + Swift/Kotlin conformance fixtures + schema check; type/API compatibility và selected platform integration.
- **Nightly:** nhiều Android API/iOS runtime versions, offline/process death, permissions, adapter error/cancel tests.
- **Release candidate:** physical device flows, account isolation, migration nhiều phiên bản, verified backend ACK và rollback.
- **Sau server schema deploy:** monitor old app compatibility và lỗi unknown fields/statuses, không chờ Android/iOS rollout xong.

## 37. Anti-patterns khi xác định phần có thể chia sẻ

| Anti-pattern | Hậu quả | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| Đo shared success chỉ bằng % dòng code | Tối ưu số dòng, bỏ qua chất lượng | Theo dõi drift/defects/TCO |
| Quyết định framework trước khi phân tích invariants | Architecture bị ép theo công cụ | Inventory rules và boundaries trước |
| Chia sẻ toàn bộ `ViewModel` dù UI native khác | Lifecycle và UI state coupling | Shared use case/policy, UI state riêng |
| Cho domain import `android.content.Context` | KMP commonMain không portable | Port/interface, adapter Android |
| Đưa `UIImage`/`Uri` vào domain DTO | Không serialize hay resume bền | Opaque logical media ref |
| Dùng chung Room `@Entity` với SwiftData model | Schema/migration/lifetime lệch | Domain model + mappers |
| Cho HTTP DTO làm UI state | API change phá UI | Mapper và ViewState |
| Dùng một `GodModel` cho DB/API/UI | Mọi thay đổi tạo ripple | Model theo boundary |
| Tin `String.length` Kotlin = Swift `String.count` | Unicode limits lệch | Explicit UTF-8/grapheme contract |
| Dùng `Double` để tính tiền | Floating rounding | Exact decimal/minor units |
| Dùng `Date.now` trong pure rule | Non-deterministic tests | Inject time/clock |
| So local device times để giải conflict | Lost updates do clock skew | Server revisions/ETag |
| Coi timezone luôn UTC khi hiển thị ngày lịch | Lệch ngày khi travel/DST | Separate instant and local calendar |
| Dùng cùng enum status cho UI spinner và server ACK | Fake sync success | Separate domain sync status/UI state |
| Retry với operationId mới mỗi lần | Duplicated server mutations | Stable idempotency key |
| Tuyên “exactly-once” chỉ vì shared reducer | Không kiểm server | Server idempotency + contract tests |
| Shared rule có `ownerId` ⇒ bỏ backend auth | Unauthorized data operations | Server authoritative |
| Chỉ check account trước `await` | Session race A→B | Check trong transaction/commit |
| Return receipt đúng sau khi đã write sai | Không rollback được | Repository invariant/transaction first |
| Chia sẻ OS permission prompt | UI/permission behavior lệch | Share eligibility, native permissions |
| Coi camera permission của Android giống iOS | UX/security regressions | Platform-specific adapter tests |
| Coi BGTask chạy ngay như WorkManager | App offline không sync đúng | Durable outbox + OS scheduler |
| Lưu content URI/PhotosPickerItem vào shared DB | File handle hết hiệu lực | Copy to owned durable storage |
| KMP shared module không có commonTest | Bug phát cả hai nền tảng | Golden fixtures and commonTest |
| Chỉ chạy commonTest trên JVM | iOS interop/Native bug chưa biết | iOS target tests/XCTest |
| Giả Kotlin sealed interface thành Swift enum native | API code không compile | Explicit Swift facade/wrapper |
| Bỏ `@Throws`/error mapping qua bridge | iOS process termination | Documented interop error contract |
| Bỏ cancellation khi Swift view biến mất | Stale callbacks/memory leak | Task/scope/observer lifecycle |
| Swift export và Obj-C export giả cùng type mapping | Compile/API break | Pin exact Kotlin toolchain/export route |
| Dùng global coroutine scope cho từng screen | Leak/account mix | Lifecycle-owned scope |
| Không version KMP framework/public ABI | iOS app mismatch | Release compatibility policy |
| Chỉ dùng one platform's locale tests | Labels/Unicode different | Cross-platform golden cases |
| Client tự suy `null` là missing | Data loss/migration bug | Explicit schema semantics |
| Generated DTO thay domain validation | Malformed model vẫn qua | Validators + mapping |
| Dùng SwiftPM/Gradle lock để bảo đảm logic đúng | Dependency pin ≠ correctness | Behavioral/contract tests |
| Mọi API SDK được gọi qua one generic bridge | Security/maintenance burden | Narrow typed capabilities |
| Flutter MethodChannel tự động type safe | Runtime argument mismatch | Typed schema/Pigeon + validation |
| React Native Codegen thay permission checks | Typed malicious request vẫn có quyền | Native permission/owner policy |
| Native platform logic viết hết trong Dart/JS | OS APIs/lifecycle cần native | Plugin adapter + integration tests |
| Chia sẻ offline storage để tránh hai schema migration | Data retention/migration bị coi nhẹ | Test drivers & migration histories |
| Không giữ old client compatibility | Backend update phá users offline | Versioned contract matrix |
| Áp shared change và OS SDK upgrade trong cùng PR | Không cô lập regression | Controlled variable experiments |
| Chọn công nghệ chỉ vì 97/100 | Hard constraints bị bỏ qua | Security/data-loss gates |
| Cộng trùng chi phí maintenance/CI khi tính ROI | Business case sai | TCO periods và distinct costs |
| Không có rollback khi shared lib phát hành | Bug lan cả Android/iOS | Version pin/revert strategy |
| Dùng test “Không crash” làm bằng chứng không leak | DB/backend có thể sai | Side-effect assertion |
| Đặt tất cả shared code vào một giant module | Build coupling/ownership khó | Small bounded modules |
| Gọi platform-specific difference là “bug parity” | Giảm native UX | Separate invariant vs OS behavior |
| Chia sẻ secrets cùng `User` DTO | Token leak vào UI/logs | Secure platform credential port |
| Tạo abstraction cho pure one-line function | Overengineering | Share plain function hoặc tests |
| Dùng mock-only tests để tuyên release-ready | Không kiểm real OS | Device/Simulator integration gates |
| Shared backend logic ⇒ app không cần offline validation | Mạng mất/UX lỗi | Client rules + server authority |
| Không ghi owner của một shared rule | Changes bất ngờ cross-team | Contract owner/review path |
| Không test migrations từ nhiều phiên bản | User data mất khi update | Versioned DB fixtures/migration tests |

### 37.1. Kiểm chứng “đã chia sẻ đúng ranh giới chưa?”

Hãy hỏi: **Nếu Android đổi CameraX API hoặc iOS thay quy tắc background execution, có cần sửa `DraftPolicy.validate`, `SyncReducer` hay `NoteDtoV2` không?** Nếu có, nhiều khả năng adapter/platform state đã lọt vào core, hoặc business requirement thực sự thay đổi cần được công bố.

### 37.2. Cân bằng abstraction với tính rõ ràng

Một shared library tốt **ít phải biết** nền tảng; không có nghĩa mọi component đều phải qua factory/DI. Một hàm thuần đơn giản có thể chỉ là hàm. Chỉ đặt port khi có side effect, nhiều implementations, test seam hoặc boundary phiên/lifecycle đáng kể.

## 38. Bài tập thực hành A–Z: xác định phần nào thực sự dùng chung

**Quy ước:** Mỗi bài độc lập hoặc reset fixture FieldNotes mục 35. Không có project/data thật được chạy. Mỗi lời giải nêu **cần dùng chung specification/source hay giữ riêng**, vì sao và test oracle.

### Bài A — Validation ghi chú

Android giới hạn 4.096 UTF-8 bytes, iOS đang kiểm `String.count <= 4096`. Có parity không? Bạn sẽ chọn shared implementation, shared test hay platform logic nào?

### Bài B — Unicode và emoji

FieldNotes nhập 1.025 emoji `😀`, những trường khác hợp lệ. Tính byte count theo fixture, rule quyết định gì và native UI nên phản hồi ra sao?

### Bài C — Hai loại “ký tự”

Product viết “2.000 ký tự”. Android dùng Kotlin `String.length`, Swift dùng `String.count`. Nêu ba cách đo có thể khác nhau và cách chốt contract.

### Bài D — Domain vs Room model

Một class `@Entity DraftEntity` được đưa thẳng vào KMP commonMain. Vì sao khó? Đề xuất ba model/boundary đúng.

### Bài E — API DTO cùng backend

Android và iOS đều gọi API v2, nhưng một app vẫn offline ở v1. Có thể share DTO source thì cần kiểm điều gì trước release backend v2?

### Bài F — Temporary photo URI

Android Photo Picker trả `content://...`, iOS trả `PhotosPickerItem`. Có nên cho chung `Draft.attachmentPath` = OS handle không? Cần shared fields và adapter nào?

### Bài G — Camera permission

Cả hai app có nút “Đính ảnh”. Quy tắc nào dùng chung? Vì sao request/permission OS implementation nên để riêng?

### Bài H — Định vị GPS

Model chung chỉ có latitude/longitude hai số Double, nhưng một app muốn chính xác 50 m. Thiếu metadata gì và validation nào nên chia sẻ?

### Bài I — Retry và operationId

`OP-204` gửi server, timeout trước ACK. Có được sinh `OP-205` cho lần gửi lại không? Cần shared rule và backend contract nào?

### Bài J — Offline state reducer

Trạng thái `LOCAL_SAVED` nhận event `SERVER_ACK` trực tiếp. Test oracle nào đúng theo reducer mẫu? Vì sao?

### Bài K — WorkManager vs BGTask

Team muốn một shared function `scheduleUploadAt(now+5 seconds)` đảm bảo chạy đúng giờ cả Android/iOS. Chỉ ra giả định không hợp lý và phần nào chia sẻ được.

### Bài L — Logout A/login B

SaveDraft của A bắt đầu, sau `await` mới ghi vào B database. Shared guard trước `await` đã pass. Cần thay kiến trúc và test thế nào?

### Bài M — Backend authorization

Shared `mayCommit` trả true, nhưng backend thấy token không có quyền ghi note. Có được xem shared code là authority không? Vì sao?

### Bài N — Timestamp seconds vs milliseconds

Android gửi `epochMillis=1_700_000_000_000`, iOS đang dùng `Date.timeIntervalSince1970`. Nếu iOS gửi raw Double dưới tên millis thì sai bao nhiêu lần? Cần adapter gì?

### Bài O — Time zone và ngày lịch

Một deadline vào 00:30 UTC có thể là ngày hôm trước tại UTC−7. Có nên lưu cả UI localized string trong domain làm nguồn truth không?

### Bài P — Money

Một tính năng giả có phí 12.300 VND + 2.700 VND. Tính kết quả và nêu representation tránh rounding; có được giả mọi currency đều có 100 minor units không?

### Bài Q — KMP source sets

Bạn có core validation không cần OS và một adapter đọc current wall clock. Phân loại source set `commonMain`/`androidMain`/`iosMain` và khi nào interface/DI tốt hơn `expect/actual`?

### Bài R — Swift bridge API

Kotlin `sealed`/`enum class` được export sang Objective-C-compatible framework; Swift team muốn viết exhaustive Swift switch. Vì sao cần wrapper/API tests?

### Bài S — Kotlin exception sang Swift

Một Kotlin shared function ném exception không được `@Throws` chỉ định. Nguy cơ khi vượt Obj-C interop là gì? Chọn error strategy nào?

### Bài T — Swift Task cancellation

SwiftUI screen đã biến mất nhưng Kotlin coroutine vẫn trả kết quả. Test nào cần chứng minh rằng result cũ không hiện hoặc ghi vào session mới?

### Bài U — Flutter platform channel

Dart `MethodChannel` gửi `pickOneImage` tới Kotlin/Swift. Vì sao channel này không tự an toàn hoặc type-safe? Dùng chung phần gì?

### Bài V — React Native TurboModule

TurboModule được Codegen type-safe nhưng nhận một file path từ JS. Native handler có thể mở path ngay không? Các checks cần là gì?

### Bài W — Chọn stack hiện tại

Hai apps native đã có production code, chỉ có hai validators đang lệch, và team iOS không có bandwidth KMP. Phương án dùng chung nào hợp lý trước?

### Bài X — Điểm số một ứng viên

Từ rubric: `SyncReducer` có S=5, P=5, I=5, M=4, C=4. Tính điểm và nêu một hard constraint có thể chặn reuse dù điểm cao.

### Bài Y — Chi phí sau hai năm

Theo bảng effort ở mục 33, tính native và shared engineering-days sau hai năm, số ngày giảm, tỷ lệ giảm và hai điều kiện có thể làm forecast không đúng.

### Bài Z — Đề xuất migration có kiểm chứng

Thiết kế ít nhất tám bước đưa đúng **DraftPolicy + SyncReducer** vào KMP core, giữ camera/DB/UI native. Bao gồm contract ownership, UTF-8/test vectors, iOS Swift interop, offline/account isolation, CI matrix, feature rollout và rollback.

## 39. Đáp án tham khảo A–Z

<details>
<summary>Mở lời giải, phép tính và tiêu chí kiểm chứng</summary>

- **A:** Chưa parity: Kotlin `String.length` đếm UTF-16 code units, Swift `String.count` đếm extended grapheme clusters; cả hai không đồng nghĩa UTF-8 bytes. Chuẩn hóa hard rule theo `body.utf8`/`encodeToByteArray()` ≤ 4.096 bytes và cùng golden fixtures. Có thể chia sẻ Kotlin source qua KMP hoặc specification + 2 test suites.
- **B:** `1.025 × 4 = 4.100 bytes`, lớn hơn `4.096` nên `BODY_TOO_LARGE`. Android/iOS giữ nguyên user draft và hiển thị localized error/accessibility feedback; không cắt dữ liệu im lặng.
- **C:** UTF-16 code units, Unicode scalar values/code points và grapheme clusters có thể khác nhau. Chốt đơn vị/Unicode segmentation version, hard API bytes và UI UX metric; thêm tiếng Việt/emoji/ZWJ fixtures.
- **D:** `Room @Entity` phụ thuộc Android database APIs, không portable. Dùng `Domain Draft` + `NoteDtoV2` wire + `Room DraftEntity` và `SwiftData/SQLite record` qua mapper. Không đưa DB migration semantics vào domain object.
- **E:** Commit/generate versioned DTO, test unknown fields, null vs absent, server revision, migration và old client compatibility. Shared source không cập nhật old app đã cài và không tự là backend authorization.
- **F:** Không. OS handle/temporary URI có lifetime/permission riêng. Adapter copy/chọn file vào app-owned durable store sau consent; core nhận opaque logicalRef, owner, MIME, size, checksum nếu cần, uploadStatus.
- **G:** Shared requirement “chỉ thêm attachment user đã chọn và đã validate”; native Photo Picker/PhotosPicker permission/callback/lifecycle riêng. Kiểm Cancel/denied không đọc file.
- **H:** Cần accuracy metres, capture-time, consent/permission provenance theo product và possibly provider/mock status. Core kiểm finite/ranges/accuracy nonnegative; OS adapter chịu trách nhiệm capture, permission và user intent. Không suy coords hợp lệ là đáng tin.
- **I:** Nếu là **cùng logical operation** và API idempotency hỗ trợ, retry cùng `OP-204`; không đổi ID. Shared rule về queue/retry, server cần dedup/idempotency key, platform scheduler riêng.
- **J:** `SyncTransition.Illegal`. Server ACK chỉ hợp lệ từ `SENDING` trong state machine mẫu, và còn phải verify ACK/operation identity rồi commit durable. Không biểu diễn “đã sync” chỉ sau local save.
- **K:** Không thể bảo đảm OS background scheduler sẽ chạy đúng 5 giây sau yêu cầu: iOS/Android có quotas, lifecycle, network/energy policies. Shared eligibility/priority/idempotency; native schedule và recovery/fallback.
- **L:** Check trước `await` bị TOCTOU. Repository kiểm current account/session generation ngay tại **transaction boundary**, có account-scoped keys và cancel/ignore stale UI completions. Test database B không chứa A, backend cũng kiểm ownership.
- **M:** Không. Client guard chỉ giúp UX và giảm lỗi logic. Backend kiểm token, tenant/account owner, revision/authorization cho mọi mutation.
- **N:** `Date.timeIntervalSince1970` là **seconds**; nếu ghi tên millis mà không nhân 1.000 thì giá trị sai theo hệ số **1.000**. Adapter phải chuyển `Double seconds ×1000` và định nghĩa rounding/overflow; không coi wall clock là server authority.
- **O:** Không. Domain giữ UTC instant/zone ID/calendar policy theo hợp đồng; localized string là **presentation result**, có thể thay theo locale/timezone/DST. Test conversion hai timezone.
- **P:** `12.300 + 2.700 = 15.000 VND`. Dùng exact decimal/minor-unit integer với currency code/scale theo contract; không giả mọi currency đều có 100 minor units, và kiểm overflow.
- **Q:** DraftPolicy/SyncReducer ở `commonMain`; test ở `commonTest`; OS clock trong `androidMain` và `iosMain` qua expect/actual hoặc DI. DI tốt khi nhiều environments/fakes, per-session impl, lifecycle/close hoặc cần tách storage/network adapter.
- **R:** Kotlin enums/sealed types qua Obj-C framework không tự map như Swift native enum với exhaustive cases. Tạo Swift-friendly facade/error DTO, test generated signatures và unknown-case behavior đúng Kotlin version/export route.
- **S:** Kotlin Native Obj-C exception không export an toàn có thể gây termination. Dùng typed `Result`/error code tại boundary, hoặc khai báo `@Throws` cho expected exceptions theo docs, kiểm Swift `do/try/catch`, không catch-all che security/data loss.
- **T:** Cancel Swift Task/observation, invalidate session generation, kiểm before commit và result UI state, test lifecycle/owner changes; không giả cancel = rollback DB/server mutation đã xảy ra.
- **U:** `MethodChannel` mặc định message name/argument runtime không type-safe và không là authorization. Có thể share Dart policy/schema, generate typed channels qua Pigeon khi phù hợp; native handler kiểm method/version/inputs/permissions.
- **V:** Không mở arbitrary path. Kiểm nguồn call, account ownership, OS sandbox, scoped file grant/user intent, MIME/size, rate limit, liveness và allowed operations. Type-checked argument không có nghĩa trusted.
- **W:** Shared OpenAPI/JSON Schema + golden fixtures chạy trên Kotlin/JUnit và Swift/XCTest, trước khi đầu tư KMP framework; đo bug drift và team capacity để quyết định sau.
- **X:** `(25×5+25×5+20×5+15×4+15×4)/5 = 470/5 = 94`. Nếu core gây mất dữ liệu do platform adapter sai hoặc không có iOS build/test support, vẫn không được release.
- **Y:** Native `48+2×14=76 ngày`; shared `50+2×8=66 ngày`; giảm `10 ngày = 10/76 ≈ 13,16%`. Forecast sai nếu interop/CI cost thực cao, hoặc maintenance drift không ổn định/tính trùng.
- **Z:** (1) Inventory requirements/owner; (2) viết invariant/spec cho UTF-8, state transitions; (3) tạo golden fixtures và mapping source; (4) chuyển đúng `DraftPolicy`/`SyncReducer` sang `commonMain`, giữ UI/native DB; (5) thiết kế Kotlin/Swift facade/versioned errors; (6) viết commonTest, Android JVM + iOS Kotlin Native/Swift XCTest; (7) kiểm offline process death, ACK/idempotency, account A→B DB transaction; (8) pin Gradle/Kotlin/Xcode/framework integration, artifacts & CI; (9) controlled rollout/feature fallback; (10) theo dõi crash/latency/drift và có rollback. Hard blockers: cross-account leak, data loss, permission bypass hoặc unsupported iOS framework build.

</details>

### 39.1. Rubric chấm

Một lời giải đạt phải:

1. Phân biệt **business invariant** và **OS implementation** thay vì liệt kê tên framework.
2. Gọi đúng **mức chia sẻ**: shared requirement/specification, shared schema, shared code hoặc platform-specific.
3. Giải thích dữ liệu biên: Unicode/UTF-8, nullability, timestamps/units, IDs, schema version.
4. Xác định **side effects, ownership và transaction boundary**; không tự chuyển authorization sang client.
5. Nêu ít nhất một **test oracle** cho Android và iOS, gồm negative case và legitimate positive control.
6. Với số liệu, ghi công thức/trọng số/đơn vị và điều kiện giả định.
7. Có rollout/rollback và đối chiếu app cũ/backend mới.
8. Không coi 60 test definitions là 60 test executions.

**Không đạt** nếu chỉ viết “phần nào dùng được thì share”, “KMP/Flutter tự xử lý mọi permission”, “UI và DB chung sẽ tiết kiệm nhất” hoặc “đã validate owner ở client thì không cần backend”.

## 40. Checklist quyết định dùng chung trước khi merge

**Hiểu đúng yêu cầu và scope**

- [ ] Đã ghi mục tiêu ứng dụng: Android, iOS, offline-first, permissions, background behavior, UI/accessibility.
- [ ] Có danh sách invariants thực sự giống trên hai nền tảng, không chỉ các lớp trùng tên.
- [ ] Mỗi invariant có product/domain owner và một nguồn truth.
- [ ] Có phân biệt shared specification, shared schema, shared source và shared UI.
- [ ] Có lý do không chia sẻ implementation ở những nơi OS behavior khác.
- [ ] Có matrix Android/iOS versions, API schema và rollout cadence.
- [ ] Có case study/mẫu dữ liệu thật đã được ẩn danh hoặc synthetic fixtures, không đưa PII.
- [ ] Không quyết định technology dựa vào % lines reused duy nhất.
- [ ] Có baseline chi phí/bugs để so shared vs native implementations.
- [ ] Có ghi hard constraints về security, privacy, data loss và accessibility.

**Domain model và contracts**

- [ ] Domain type không import Android `Context`/`Uri` hoặc SwiftUI/UIKit/Photos type.
- [ ] API DTO có version, null/absent semantics, unknown field/enum policy.
- [ ] DB entities không bị dùng trực tiếp như API/UI/domain model nếu khác lifecycle.
- [ ] Có mapper rõ giữa wire → domain → storage → UI.
- [ ] IDs có scope (account/tenant/temporary vs server IDs) và giữ qua retry.
- [ ] Error codes có stable contract, không leak platform-specific exception string.
- [ ] Shared type/Swift wrapper API được review cho nullability, boxing, ABI, collections.
- [ ] Unknown enum/version có fallback an toàn, không crash/mất draft.
- [ ] Có test schema migration nhiều versions trên Android và iOS.
- [ ] DTO generated/source phải được chốt theo OpenAPI/JSON Schema hoặc protocol owner.

**Validation, normalization và dữ liệu đo**

- [ ] “Ký tự” là UTF-8 bytes, grapheme, scalar hay UTF-16 units đã định nghĩa.
- [ ] UTF-8 boundary cases: 4.096/4.097 ASCII bytes, emoji, Vietnamese combining marks.
- [ ] Blankness/whitespace/Unicode normalization có contract và golden vectors.
- [ ] Việc sửa raw user text được chủ động quyết định, không tự trim mọi fields.
- [ ] Number/decimal/minor units không phụ thuộc floating rounding ngầm.
- [ ] Coordinates có range, accuracy/time/consent provenance phù hợp.
- [ ] Timestamp units (seconds vs millis), timezone/calendar/DST được kiểm.
- [ ] Clock/randomness được inject khi cần deterministic tests.
- [ ] Overflow/negative/NaN/infinite values có policy ở numeric boundaries.
- [ ] API body size đo trên serialized bytes chứ không giả string length đủ.

**Offline, session và authorization**

- [ ] Local saved khác synced/server ACK trong domain state.
- [ ] State reducer từ chối illegal transitions, có positive tests.
- [ ] Retry giữ stable operation ID theo backend idempotency contract.
- [ ] Không dùng client wall clock làm version/revision authority nếu contract không cho.
- [ ] Conflict classification được xác định từ base/server revision hoặc server rule rõ.
- [ ] Outbox được giữ durable qua process death/scene lifecycle.
- [ ] Repository local write/outbox có transaction/invariant atomic tương ứng.
- [ ] Owner/current session được kiểm tại commit boundary, không chỉ lúc gọi use case.
- [ ] Logout A/login B có test UI + DB + backend không rò dữ liệu.
- [ ] Backend kiểm authorization/tenant cho mọi mutation dù client shared guard PASS.
- [ ] OS permission/consent vẫn được kiểm bởi native adapter tại thời điểm sử dụng.
- [ ] Background scheduler failure/delay không làm dữ liệu người dùng biến mất.
- [ ] Data retention/migration support cho app update không đồng thời.
- [ ] Thao tác được hủy không tự giả DB/server đã rollback nếu side effect hoàn tất.

**Kotlin Multiplatform / Swift interop (nếu chọn KMP)**

- [ ] `commonMain` chỉ chứa portable/domain source theo design.
- [ ] `commonTest` có fixtures; test thực sự chạy cho targets Android và iOS.
- [ ] `androidMain`/`iosMain` đặt adapters/`expect/actual` đúng source set.
- [ ] Chọn DI interface thay expect/actual khi nhiều implementations/test seams cần.
- [ ] Kotlin/Gradle/AGP/Xcode/Swift version matrix được pin và kiểm.
- [ ] iOS framework integration local/remote có owner, artifacts và version policy.
- [ ] Swift exported facade nhỏ, không expose internal Android/platform types.
- [ ] `@Throws`/error bridging đã được test theo export route.
- [ ] `suspend`/Flow/Swift Task cancellation và observer cleanup đã được kiểm.
- [ ] Swift Obj-C framework và Swift export mappings không bị giả đồng nhất.
- [ ] iOS ARM64/simulator frameworks và supported OS minimum build/test pass.
- [ ] Kotlin/Native runtime/memory/interop performance trên máy thật được đánh giá.
- [ ] Binary framework/API compatibility giữa ứng dụng và shared version có plan.
- [ ] Không tạo circular Gradle/Xcode dependency trong build pipeline.
- [ ] Hệ thống debug/crash symbols cho shared framework đủ để điều tra release bugs.

**Flutter/React Native/contract-only (nếu chọn)**

- [ ] Dart/TS shared rules có runtime/schema validation, không chỉ compile-time types.
- [ ] MethodChannel/TurboModule operations được versioned, typed/narrow và bounded.
- [ ] Native plugin không có arbitrary file/permission/intent operations.
- [ ] OS permission, PhotosPicker/Photo Picker, background APIs được test thật.
- [ ] UI accessibility/dynamic type/back gestures được kiểm từng platform.
- [ ] Nếu dùng contract-only, Android JUnit và Swift XCTest chạy cùng golden vectors.
- [ ] Generated DTO không tự thay domain repository/business validation.
- [ ] Dependency/build toolchain/CI ownership đúng đội chịu trách nhiệm.
- [ ] Tỷ lệ logic drift và lợi ích TCO được theo dõi thay vì tuyên bố reuse cảm tính.

**Test, rollout và quality gates**

- [ ] Có test boundary giá trị đúng/invalid/unknown/null/timezones/cancellation.
- [ ] Có ít nhất một positive control cho mỗi hành vi shared hợp lệ.
- [ ] Android API/lifecycle, local DB, WorkManager, camera/permission tests phù hợp.
- [ ] iOS SwiftUI/Keychain/PhotosPicker/BGTask/Swift bridge integration tests phù hợp.
- [ ] Có multi-version client↔server contract tests trước backend rollout.
- [ ] Có offline/no-network/process death/migration tests giữ draft/outbox.
- [ ] Có account isolation tests A→B với repository/database assertion.
- [ ] Có physical device smoke cho behavior OS không mô phỏng đủ.
- [ ] CI phân biệt `PASS`, `FAIL`, `NOT_RUN`, `INFRA_FAILURE`, `INCONCLUSIVE`.
- [ ] Có đo build time, startup, memory, binary size và owner/cost của shared library.
- [ ] Chia sẻ theo vertical slice nhỏ, có feature flag/rollback contract.
- [ ] Hard blockers (data loss, cross-account leak, unauthorized sensor, server auth bypass) không được bù bằng điểm số.
- [ ] Không khai báo bài STEP 4 là content QA STEP 6 hoặc production build đã pass.

## 41. Runbook khi một module dùng chung gây lỗi trên một nền tảng

### 41.1. Android pass nhưng iOS Kotlin/Native hoặc Swift UI không build

1. Ghi commit của shared module, Kotlin/Gradle plugin, Xcode/Swift version, iOS deployment target, export mechanism và framework artifacts.
2. Xác định lỗi ở `commonMain` compile, `iosMain` actual implementation, Kotlin/Native link, generated header, Swift import hay app target.
3. Kiểm source set dependencies/default hierarchy và target architecture: iOS device vs simulator không phải một binary.
4. So public exported facade với phiên bản Kotlin trước; không suy Kotlin `data class`/`enum class` có Swift syntax tương tự.
5. Kiểm `@Throws`/nullability/generics/Flow adapter; tránh sửa domain logic chỉ để vượt lỗi import.
6. Tái hiện trên một clean supported macOS/Xcode runner với correct framework integration.
7. Bổ sung Swift interop compile test và iOS integration smoke trong CI, giữ Android baseline.
8. Revert/roll back shared version nếu không đáp ứng release gate; document root cause/owner.

### 41.2. Android/iOS validation lệch với Unicode tiếng Việt và emoji

1. Lưu input fixture synthetic đã được sanitize, xác định encoding/normalization và error code từ mỗi platform.
2. Phân biệt Kotlin UTF-16 `String.length`, Swift grapheme `String.count` và UTF-8 byte count.
3. Chốt business rule: hard serialized bytes hay grapheme clusters? Làm rõ text normalize/trim.
4. Test `4.096`/`4.097` ASCII, `1.025` emoji, composed/decomposed Vietnamese, ZWJ/NBSP.
5. Thêm cùng golden vectors vào `commonTest` và XCTest/generator tests.
6. Sửa pure function hoặc platform mapping tương ứng; không tự cắt raw draft khi bị reject.
7. Rerun API/backend contract tests để xác nhận bytes sau JSON escaping.
8. Kiểm UI localized counters/accessibility trên Android/iOS, ghi version Unicode policy.

### 41.3. Shared sync rule đúng nhưng app báo “đã đồng bộ” sai

1. Chụp safe state transitions của `LOCAL_SAVED`, `QUEUED`, `SENDING`, `ACKED` và operation IDs, không log nội dung note.
2. Kiểm repository/outbox durable state và server ACK identity/revision, không dựa vào spinner.
3. Xác nhận app chỉ emit `SERVER_ACK` từ transport adapter sau **valid verified ACK**.
4. Phân biệt HTTP timeout, 401, 409/412, 429 và server failure theo API policy.
5. Kiểm retry vẫn giữ `operationId` và server idempotency, không gửi duplicate logical mutation.
6. Kiểm Android WorkManager/iOS BGTask scheduling không được giả chạy ngay.
7. Reproduce offline→reconnect→process death theo nhiều app versions, assert no lost draft.
8. Sửa đúng layer (pure reducer vs adapter vs backend), bổ sung tests.

### 41.4. User B thấy draft của user A sau khi chuyển tài khoản

1. Xem đây là lỗi isolation nghiêm trọng; theo incident/security/privacy process.
2. Không dump ảnh/note/refresh token vào public logs/issue; chỉ dùng synthetic reproduction.
3. Xác định shared caller có giữ stale session generation không, native DB/Swift scene/Android coroutine nào vẫn active.
4. Kiểm current owner **trước và tại DB transaction**; không chỉ check result sau khi commit.
5. Kiểm outbox account keys, cache/DB partition, backend auth/tenant boundary.
6. Tạo controlled gate cho callback A đến sau login B, assert B database và UI không chứa A.
7. Thử logout/cancel/process death, server 401/revoke, restore và offline retry.
8. Chỉ mở lại release sau khi side-effect oracle pass trên cả hai platform và backend.

### 41.5. Framework dùng chung làm app iOS chậm hoặc tăng dung lượng

1. Đo startup, memory, binary download/install size và hot path trên **cùng device/version/profile** trước/sau.
2. Phân biệt shared Kotlin Native framework/exports, extra dependencies và compiler changes.
3. Kiểm Swift bridge allocations/boxing/Flow observers, UI update frequency và thread hopping.
4. Profile native Swift baseline so với KMP/shared, không coi JUnit microbenchmark là iOS runtime benchmark.
5. Giảm public ABI/bridge chatty calls, batch data khi phù hợp, tránh serialize payload lớn nhiều lần.
6. Không dùng “giảm % shared lines” như một lý do chấp nhận performance regression.
7. Rerun functional/accessibility/offline tests sau tối ưu; kiểm memory leaks/cancellation.
8. Nếu trade-off không đạt budget, giữ spec/tests nhưng revert shared binary hoặc narrow module scope.

### 41.6. Server schema v3 làm app offline v1 mất dữ liệu

1. Reproduce với fixture DB/queued drafts từ old app version v1 và server v3; không xóa dữ liệu để làm test xanh.
2. Ghi schema version/DTO mappings/unknown fields/revision/cursor semantics.
3. Kiểm Android Room và iOS local storage migrations riêng; shared DTO không bảo đảm persistence.
4. Không tự điền thiếu `serverRevision` bằng 0 hoặc thay server timestamp bằng device now.
5. Xác định backward-compatible API window/migration protocol và feature flag/upgrade UX.
6. Kiểm old client writes có conflict-safe retry và stable operation ID.
7. Test round-trip old→new→offline→reconnect, so DB/outbox data integrity.
8. Phê duyệt rollout sau compatibility matrix và device regression pass; có rollback contract.

### 41.7. Đội dự án tranh luận “có nên đưa thêm module vào shared?”

1. Ghi candidate và ba ví dụ business rules **đang lệch** giữa Android/iOS, nếu có.
2. Xác định phần pure vs OS side effects và types sẽ đi qua boundary.
3. Đánh giá rubric S/P/I/M/C, nhưng tách hard constraints (privacy, data loss, OS support).
4. Ước lượng initial TCO và recurring maintenance, không cộng trùng effort.
5. So **shared source**, **shared spec/golden tests**, **native separate** trên cùng feature.
6. Làm proof-of-concept một vertical slice, có iOS Swift facade/Android integration.
7. Đo CI build time, defect drift, runtime and ownership complexity; không so lines alone.
8. Quyết định có căn cứ, lưu ADR/owner/revisit date/rollback trigger thay vì bắt buộc chia sẻ.

### 41.8. Một runbook dùng chung không đồng nghĩa thao tác OS giống nhau

Mỗi bước trên là **quy trình chẩn đoán**, còn thao tác kiểm logs, OS permissions, DB transactions, iOS scenes/Swift Tasks, Android process death/WorkManager phải dùng công cụ và test case đúng nền tảng. Dựa vào một stack trace ở KMP không được suy toàn bộ root cause nằm trong shared code.

## 42. Tổng kết: chia sẻ ý nghĩa, giữ quyền hệ điều hành đúng nơi

- **Đặt câu hỏi đúng trước tiên:** “Cùng invariant nào nên có một nguồn định nghĩa?” chứ không phải “Có thể đưa bao nhiêu % code sang shared module?”.
- **Có nhiều mức chia sẻ:** requirements, specification/golden tests, API schema, pure source, data layer và UI runtime. Mỗi mức có lợi ích/chi phí khác nhau.
- **Ưu tiên pure domain rules:** Validation UTF-8/units, state transitions, conflict classification, error codes và model identity có phạm vi là những ứng viên đầu tiên.
- **Domain ≠ DTO ≠ DB entity ≠ UI state ≠ OS handle:** Mapper ở các biên giúp schema migration, authorization và platform lifetime đúng nghĩa.
- **Định nghĩa byte/time/number contract:** Kotlin/Swift đếm Unicode khác, epoch seconds khác milliseconds, currency minor units khác nhau; test theo specification trước khi share.
- **Offline-first phải có durable ownership:** Local save không phải server ACK; operation ID phải bền theo retry/idempotency; conflict không giải bằng client clock thắng.
- **OS adapters không biến mất:** Camera, PhotosPicker, Core Location, WorkManager/BGTask, Keychain/Keystore, navigation/lifecycle và accessibility cần implementation/testing theo platform.
- **Shared authorization guard không thay backend:** Account/tenant permissions và transaction safety vẫn được kiểm tại repository/backend, đặc biệt với late callbacks khi A logout/B login.
- **Kotlin Multiplatform cho phép shared Kotlin business logic với native UI**, nhưng Kotlin/Swift interop, framework export, error/cancellation/Flow và Xcode builds cần QA riêng.
- **Flutter/React Native có thể chia sẻ UI/logic**, nhưng platform channels/TurboModules phải có type/validation/lifecycle/auth/permission boundaries.
- **Contract-only vẫn là một lựa chọn tốt:** Shared OpenAPI/JSON Schema và golden vectors có thể tránh drift mà không thêm shared binary.
- **Quyết định theo số liệu nhưng có hard gates:** Ma trận 0–100 và effort theo năm hỗ trợ đối thoại, không bù cho data loss/privacy/security/OS incompatibility.
- **Triển khai theo vertical slice có thể rollback:** Bắt đầu với validation/reducer rồi mở rộng khi chứng minh chất lượng/chi phí; không ép di chuyển UI và DB ngay.
- **Đánh giá cùng Android, iOS và backend:** Pure tests, cross-platform contract, adapter integration, real OS/device tests và app-version compatibility bổ sung nhau.
- **Các số liệu và nguồn dữ liệu ở đây là ví dụ học tập:** FieldNotes, 60 ca regression, 26 bài tập và điểm số không phải test run đã thực thi.

Đối với FieldNotes, cách dùng chung tốt nhất chưa chắc là một thư viện chứa mọi logic Android/iOS. Đó có thể là **một bộ invariant rõ, vài pure functions thật sự ổn định, versioned schema, adapter native đúng API và các bằng chứng kiểm thử trên cả hai hệ điều hành**. Tư duy đó giúp ứng dụng giữ được chất lượng khi SDK/OS thay đổi mà vẫn tiết kiệm công sức sửa business rules trùng lặp.

## Tài liệu tham khảo chính thức

- Android Developers — [Guide to app architecture](https://developer.android.com/topic/architecture).
- Android Developers — [Architecture data layer](https://developer.android.com/topic/architecture/data-layer).
- Android Developers — [Domain layer](https://developer.android.com/topic/architecture/domain-layer).
- Android Developers — [Architecture recommendations](https://developer.android.com/topic/architecture/recommendations).
- Android Developers — [Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Guide to WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- Android Developers — [App lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- Android Developers — [Handle lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle).
- Android Developers — [ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel).
- Android Developers — [Saved state](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [Android Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
- Android Developers — [Request runtime permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [CameraX](https://developer.android.com/media/camera/camerax).
- Android Developers — [Android Keystore](https://developer.android.com/privacy-and-security/keystore).
- Android Developers — [Jetpack Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility).
- Android Developers — [java.time.Instant](https://developer.android.com/reference/java/time/Instant).
- Kotlin Multiplatform — [Share code between platforms](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html).
- Kotlin Multiplatform — [Basics of multiplatform project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html).
- Kotlin Multiplatform — [Use platform-specific APIs](https://kotlinlang.org/docs/multiplatform/multiplatform-connect-to-apis.html).
- Kotlin Multiplatform — [Native UI with shared business logic](https://kotlinlang.org/docs/multiplatform/multiplatform-upgrade-app.html).
- Kotlin Multiplatform — [Integration in existing Android/iOS apps](https://kotlinlang.org/docs/multiplatform/multiplatform-integrate-in-existing-app.html).
- Kotlin Multiplatform — [iOS integration methods](https://kotlinlang.org/docs/multiplatform/multiplatform-ios-integration-overview.html).
- Kotlin Multiplatform — [Test your multiplatform app](https://kotlinlang.org/docs/multiplatform/multiplatform-run-tests.html).
- Kotlin — [Build a Kotlin Multiplatform library](https://kotlinlang.org/docs/api-guidelines-build-for-multiplatform.html).
- Kotlin/Native — [Interoperability with Swift/Objective-C](https://kotlinlang.org/docs/native-objc-interop.html).
- Kotlin/Native — [Mappings between Kotlin and Swift](https://kotlinlang.org/docs/native-swift-export-mappings.html).
- Kotlin — [Serialization](https://kotlinlang.org/docs/serialization.html).
- Kotlin — [Coroutines guide](https://kotlinlang.org/docs/coroutines-guide.html).
- Apple Developer — [SwiftData ModelContainer](https://developer.apple.com/documentation/swiftdata/modelcontainer).
- Apple Developer — [Preserving SwiftData across launches](https://developer.apple.com/documentation/swiftdata/preserving-your-apps-model-data-across-launches).
- Apple Developer — [Core Location](https://developer.apple.com/documentation/corelocation).
- Apple Developer — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
- Apple Developer — [AVFoundation](https://developer.apple.com/documentation/avfoundation).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
- Apple Developer — [DateFormatter](https://developer.apple.com/documentation/foundation/dateformatter).
- Apple Developer — [ISO8601DateFormatter](https://developer.apple.com/documentation/foundation/iso8601dateformatter).
- Apple Developer — [SwiftUI NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Swift — [Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).
- Flutter — [Architectural overview](https://docs.flutter.dev/resources/architectural-overview).
- Flutter — [App architecture guide](https://docs.flutter.dev/app-architecture/guide).
- Flutter — [Platform channels](https://docs.flutter.dev/platform-integration/platform-channels).
- Flutter — [Testing overview](https://docs.flutter.dev/testing/overview).
- React Native — [Turbo Native Modules](https://reactnative.dev/docs/turbo-native-modules-introduction).
- OpenAPI Initiative — [OpenAPI Specification](https://spec.openapis.org/oas/latest.html).
- JSON Schema — [Specification](https://json-schema.org/specification).
- IETF RFC Editor — [RFC 8259: JSON](https://www.rfc-editor.org/rfc/rfc8259).
- IETF RFC Editor — [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
