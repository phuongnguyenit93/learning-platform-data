# Chọn quy tắc giải quyết xung đột ghi chú làm phần logic dùng chung giữa hai ứng dụng native

## Mục tiêu thực hành

Hoàn thành lab này, người học có thể:

1. Mô tả được vì sao hai ứng dụng native có thể cùng sửa một ghi chú offline và tạo ra hai phiên bản hợp lệ nhưng khác nhau.
2. So sánh Last-Write-Wins (LWW), ghi đè, xử lý xung đột thủ công, three-way merge và CRDT theo yêu cầu sản phẩm.
3. Chọn chính sách không làm mất dữ liệu cho ghi chú dạng văn bản khi Android và iOS đồng bộ độc lập.
4. Thiết kế model có base revision, base content, local content, remote content và operation ID ổn định.
5. Viết hàm merge thuần trong `commonMain`, không phụ thuộc Android SDK, UIKit, giờ hệ thống hoặc network.
6. Phân biệt merge được tự động với xung đột cùng trường cần người dùng quyết định.
7. Dùng optimistic concurrency/compare-and-swap ở server để bảo vệ bản ghi khỏi race condition.
8. Tổ chức outbox bền vững, retry idempotent và lưu conflict qua process death.
9. Kết nối shared use case với Android ViewModel/WorkManager và iOS SwiftUI/background scheduling.
10. Viết unit tests dùng chung cho hai target, integration tests cho adapter và end-to-end tests cho đồng bộ.
11. Phân tích trường hợp retry sau timeout, HTTP conflict, account switch, duplicate request và dữ liệu offline cũ.
12. Xác định điều kiện GO/NO GO cho một tính năng chia sẻ logic KMP.

Bài thuộc chương **Kotlin Multiplatform thực hành** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module bao gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, vòng đời, quyền truy cập, lưu trữ offline, tác vụ nền và đánh giá code sharing. Lab này tập trung vào một quyết định nghiệp vụ có thể dùng chung: **quy tắc giải quyết xung đột khi hai native app sửa cùng một ghi chú**. UI, lưu trữ vật lý và background scheduler vẫn do mỗi nền tảng sở hữu.

> **Nguyên tắc của lab:** Shared Kotlin quyết định dữ liệu nào có thể hợp nhất một cách xác định; không tự chọn người thắng khi hai người cùng sửa một trường theo hai giá trị khác nhau. Server dùng revision để ngăn ghi đè đồng thời; local outbox giữ thay đổi cho đến khi có kết quả xác nhận.

**Phạm vi và giả định:** Lab tự định nghĩa bộ dữ liệu thực hành giả lập vì không có fixture nghiệp vụ bổ sung. Mọi tên sản phẩm, ID, nội dung ghi chú, revision, timestamp, số lượng và kết quả test trong bài đều là dữ liệu minh họa. Ví dụ dùng Kotlin Multiplatform với `commonMain`, `androidMain` và `iosMain`; cú pháp Gradle, Swift import, coroutine interop, database driver và background APIs phải được điều chỉnh theo phiên bản toolchain thực tế. Không có ràng buộc bổ sung ngoài phạm vi học tập của chương.

## 1. Bài toán: hai native app cùng sửa một ghi chú

### 1.1. Sản phẩm giả lập FieldNotes

FieldNotes là ứng dụng ghi chú công việc hiện trường:

- Android app dùng Kotlin và Jetpack Compose.
- iOS app dùng Swift và SwiftUI.
- Cả hai ứng dụng có thể đọc và sửa ghi chú khi offline.
- Shared Kotlin module chứa model, validation, conflict policy và sync use case.
- Mỗi platform cung cấp storage adapter, secure session, file access, UI và background scheduler.
- Backend lưu phiên bản canonical của từng ghi chú.

Một nhân viên dùng điện thoại Android ở hiện trường, sau đó mở iPad/iPhone. Hai thiết bị cùng đăng nhập một tài khoản nhưng có thể mất mạng trong một khoảng thời gian. Cả hai tải bản ghi chú revision 12, sửa độc lập và sau đó kết nối lại. Không có thứ tự đáng tin cậy để nói chỉnh sửa nào “mới hơn” chỉ dựa trên đồng hồ local.

### 1.2. Fixture của bài lab

| Thuộc tính | Giá trị giả lập | Ý nghĩa |
| --- | --- | --- |
| Lab ID | `fieldnotes-kmp-conflict-001` | Nhận diện fixture |
| Note ID | `NOTE-204` | Ghi chú cần đồng bộ |
| Account | `TECH-E` | Chủ sở hữu |
| Base revision | **12** | Bản cả hai app đã tải |
| Android edit ID | `EDIT-AND-204-A` | Logical edit phía Android |
| iOS edit ID | `EDIT-IOS-204-B` | Logical edit phía iOS |
| Android attempt ID | `OP-AND-204-01` | Idempotency key của lần gửi |
| iOS attempt ID | `OP-IOS-204-01` | Idempotency key của lần gửi |
| Note fields | **3** | title, body, pinned |
| Test vectors | **18** | Unit/contract cases trong lab |
| Automatic rebase limit | **2** | Giới hạn ví dụ trước khi defer |
| Platform targets | **2** | Android và iOS |

### 1.3. Nội dung base snapshot

~~~json
{
  "note_id": "NOTE-204",
  "revision": 12,
  "title": "Kiểm tra cửa kho",
  "body": "Xác nhận chốt cửa sau ca chiều.",
  "pinned": false
}
~~~

Đây là dữ liệu tổng hợp, không phải ghi chú của người dùng thật. Revision 12 là số phiên bản do server cấp, không phải timestamp và không do thiết bị tự tăng.

### 1.4. Hai chỉnh sửa offline

Android thay đổi tiêu đề thành “Kiểm tra cửa kho A”, giữ nguyên body và pinned. iOS không sửa tiêu đề/body nhưng bật pinned. Cả hai thao tác đều xuất phát từ cùng base revision 12.

| Field | Base revision 12 | Android local | iOS remote |
| --- | --- | --- | --- |
| title | Kiểm tra cửa kho | Kiểm tra cửa kho A | Kiểm tra cửa kho |
| body | Xác nhận chốt cửa sau ca chiều. | Xác nhận chốt cửa sau ca chiều. | Xác nhận chốt cửa sau ca chiều. |
| pinned | false | false | true |

Các thay đổi này không xung đột về mặt field: Android thay title, iOS thay pinned. Một quy tắc merge theo field có thể hợp nhất tự động mà không làm mất thay đổi nào.

### 1.5. Trường hợp xung đột thật

Ở một lần chỉnh sửa khác, cả hai thiết bị đều sửa body:

| Field | Base | Android local | iOS remote |
| --- | --- | --- | --- |
| body | Xác nhận chốt cửa sau ca chiều. | Xác nhận chốt cửa sau và niêm phong. | Đã kiểm tra; cửa đang hoạt động bình thường. |

Hai giá trị đều khác base và khác nhau. Không có thông tin nghiệp vụ nào cho phép shared code tự khẳng định một bên đúng hơn. Chọn một bên bằng timestamp, thứ tự request hoặc thứ tự thiết bị có thể làm mất nội dung có giá trị.

### 1.6. Điều kiện thành công

- Không mất một chỉnh sửa đã lưu local.
- Không ghi đè bản server mới bằng payload stale.
- Thay đổi ở các field độc lập có thể merge tự động.
- Thay đổi khác nhau trên cùng field được lưu thành conflict để người dùng quyết định.
- Retry cùng payload dùng cùng attempt ID.
- Payload đã thay đổi sau merge/user resolution dùng attempt ID mới.
- Conflict và outbox tồn tại qua app restart.
- Android và iOS dùng cùng một hàm quyết định domain.
- Server vẫn kiểm revision và quyền sở hữu; client không phải authority.

## 2. Mô hình hóa xung đột trước khi chọn thuật toán

### 2.1. Phân biệt base, local và remote

Three-way merge cần ba trạng thái có vai trò khác nhau:

- **Base (B):** snapshot mà người dùng bắt đầu chỉnh sửa. Base gồm revision và nội dung tại thời điểm đó.
- **Local (L):** nội dung hiện tại trên thiết bị đang gửi thay đổi.
- **Remote (R):** snapshot canonical mới nhất mà server trả về khi phát hiện revision conflict.

Không thể xác định field nào “đã thay đổi ở phía nào” nếu chỉ so local với remote. Base là mốc để phân biệt chỉnh sửa mới với giá trị chưa đụng tới.

### 2.2. Timeline optimistic concurrency

~~~mermaid
sequenceDiagram
    participant A as Android
    participant S as Server
    participant I as iOS
    A->>S: GET NOTE-204 revision 12
    S-->>A: Base B (rev 12)
    I->>S: GET NOTE-204 revision 12
    S-->>I: Base B (rev 12)
    A->>A: Offline edit title
    I->>I: Offline edit pinned
    I->>S: Save expectedRevision=12
    S->>S: Atomic compare-and-swap
    S-->>I: Saved revision 13
    A->>S: Save expectedRevision=12
    S-->>A: Conflict; current snapshot revision 13
    A->>A: Three-way merge B, L, R
    A->>S: Save merged content expectedRevision=13
    S-->>A: Saved revision 14
~~~

Thứ tự iOS thắng lần ghi đầu chỉ là diễn biến fixture. Nếu Android gửi trước thì kết quả logic vẫn phải đúng: server chấp nhận đúng một lệnh dựa trên revision 12, lệnh còn lại nhận conflict và xử lý dựa trên base/local/remote.

### 2.3. Local save và remote sync là hai thời điểm

Khi user nhấn Save, ứng dụng phải ghi local draft/outbox một cách bền vững trước khi báo đã lưu offline. Sync có thể xảy ra sau đó. Không giữ thay đổi chỉ trong ViewModel/SwiftUI state rồi mất khi process bị OS kết thúc.

### 2.4. Revision không phải đồng hồ

Revision là thứ tự phiên bản do server cấp cho một tài nguyên. Timestamp client có thể lệch, đổi múi giờ, bị chỉnh thủ công hoặc không tăng đơn điệu. Timestamp có thể hữu ích cho hiển thị/audit nhưng không được dùng làm bằng chứng duy nhất để phân xử hai nội dung cạnh tranh.

### 2.5. Một logical edit có thể có nhiều network attempts

Phân biệt:

- `editId`: định danh một thay đổi logic của người dùng, giữ ổn định qua rebase.
- `attemptId`: idempotency key cho một payload cụ thể gửi lên server.

Nếu request timeout và chưa biết server đã commit chưa, retry **cùng payload với cùng attempt ID**. Nếu server trả conflict và client tạo payload mới sau merge, dùng **attempt ID mới**. Giữ edit ID để truy vết cùng một thay đổi người dùng.

## 3. So sánh các chính sách giải quyết xung đột

### 3.1. Last-Write-Wins (LWW)

LWW chọn giá trị có timestamp lớn hơn:

~~~text
winner = max(local.updatedAt, remote.updatedAt)
~~~

Ưu điểm:

- Dễ giải thích và triển khai cho một số loại dữ liệu.
- Có thể tự động hội tụ nếu timestamp và tie-breaker thống nhất.
- Phù hợp khi nghiệp vụ thật sự chấp nhận một giá trị thay thế toàn bộ giá trị cũ.

Rủi ro:

- Clock skew có thể khiến bản cũ bị xem là mới.
- Cả hai chỉnh sửa có thể bị mất một cách âm thầm.
- Timestamp do client kiểm soát không phải authority.
- Tie-breaker theo device ID chỉ làm kết quả xác định, không làm kết quả đúng về nghiệp vụ.

**Kết luận cho body ghi chú:** Không dùng LWW làm quy tắc mặc định. Một đoạn văn bản có thể chứa nội dung kiểm tra an toàn, sự cố hoặc ghi nhận hiện trường; âm thầm bỏ một bản sửa là rủi ro dữ liệu.

### 3.2. Ghi đè vô điều kiện

Client gửi nội dung mới và server luôn ghi đè bản hiện tại.

Ưu điểm là đơn giản. Nhược điểm là client cũ có thể ghi đè dữ liệu đã cập nhật trên thiết bị khác; kết quả phụ thuộc thứ tự request và có thể mất dữ liệu. Đây không phải conflict resolution an toàn.

### 3.3. Từ chối mọi xung đột và yêu cầu người dùng xử lý toàn bộ ghi chú

Server trả conflict; client giữ cả local và remote; người dùng chọn một bản hoặc tự viết bản hợp nhất.

Ưu điểm:

- Không tự ý bỏ chỉnh sửa.
- Chính sách đơn giản, minh bạch.

Nhược điểm:

- Người dùng phải giải quyết ngay cả khi hai bên sửa hai field độc lập.
- Tạo nhiều conflict không cần thiết, làm giảm trải nghiệm offline.

### 3.4. Three-way field merge

So sánh từng field giữa base, local và remote:

1. Nếu local bằng remote, hai bên đã hội tụ ở field đó.
2. Nếu local bằng base, chỉ remote thay đổi; nhận remote.
3. Nếu remote bằng base, chỉ local thay đổi; nhận local.
4. Nếu cả hai khác base và khác nhau, đánh dấu conflict ở field đó.

Ưu điểm:

- Tự động hợp nhất thay đổi độc lập.
- Giữ được thông tin về base/local/remote khi có xung đột.
- Hàm merge thuần, deterministic, dễ unit test trong commonMain.

Giới hạn:

- Chỉ an toàn theo ranh giới field được mô hình hóa.
- Hai chỉnh sửa khác nhau trong cùng body vẫn cần người dùng.
- Không tự suy ra quan hệ ngữ nghĩa giữa các câu trong một đoạn văn bản.

### 3.5. Text diff/automatic merge

Có thể phân tích body theo dòng, đoạn hoặc token rồi ghép các vùng không chồng lấn. Cách này hữu ích với tài liệu dài, nhưng cần xác định newline, Unicode, normalization, overlap, delete-vs-edit, reorder và conflict markers. Không nên tự viết thuật toán diff sơ sài rồi coi là an toàn.

Với ghi chú ngắn trong lab, body là một field nguyên tử: hai bên sửa khác nhau thì tạo conflict. Có thể mở rộng sau khi có requirement, test vectors và thư viện merge đã được đánh giá.

### 3.6. CRDT hoặc Operational Transformation

CRDT/OT phù hợp hơn khi sản phẩm cần cộng tác đồng thời, nhiều người gõ cùng một tài liệu, đồng bộ từng thao tác và tự hội tụ. Chúng đòi hỏi mô hình operation/causal metadata, tombstone, compaction, ordering và kiểm thử phân tán. Chúng không phải lựa chọn mặc định chỉ vì app có offline mode.

### 3.7. Chính sách được chọn trong lab

Chọn **optimistic concurrency ở server + three-way merge theo field ở shared Kotlin + giữ conflict cùng ba phiên bản để user giải quyết**:

- Server atomic compare-and-swap bằng expected revision.
- CommonMain merge title/body/pinned dựa trên base/local/remote.
- Field thay đổi độc lập được merge tự động.
- Field cùng thay đổi khác nhau không tự chọn winner.
- Conflict được persist, hiển thị cho user và chỉ retry sau khi có quyết định.
- Không dùng timestamp client làm tie-breaker.

### 3.8. Ma trận chọn policy

| Loại dữ liệu | Policy gợi ý | Lý do |
| --- | --- | --- |
| Toggle độc lập như pinned | Three-way field merge | Thay đổi boolean có thể so sánh rõ |
| Title | Three-way field merge | Một field ngắn, conflict có thể review |
| Body ghi chú | Atomic field merge; user resolve nếu cùng sửa | Tránh ghép văn bản sai ngữ nghĩa |
| Counter cộng dồn | Operation/increment model hoặc server aggregation | Không merge bằng overwrite |
| Danh sách append-only | Item ID + deduplication/merge theo item | Các phần tử độc lập |
| Trạng thái thanh toán/đã duyệt | Server-authoritative state machine | Không cho client tự chọn winner |
| Collaborative document | CRDT/OT hoặc dịch vụ chuyên dụng | Nhiều thao tác đồng thời |

## 4. Đặc tả contract trước khi viết code

### 4.1. Invariants

1. Một save chỉ được commit nếu server revision hiện tại bằng expected revision.
2. Server tăng revision sau một commit thành công.
3. Conflict response phải chứa snapshot canonical hiện tại hoặc cách client lấy snapshot đó.
4. Client luôn giữ base snapshot dùng để tạo edit.
5. Local edit được persist trước khi đưa vào queue sync.
6. Mọi payload retry sau timeout giữ attempt ID cũ.
7. Payload mới sau rebase/resolution dùng attempt ID mới.
8. Merge thuần không đọc clock, network, database, locale hay device identifier.
9. Conflict phải lưu đủ base/local/remote và field xung đột.
10. Chỉ canonical ACK mới cho phép clear pending mutation và cleanup file liên quan theo policy.
11. Backend authorize account/tenant/note cho mọi read/write.
12. Một stale callback không được ghi đè state của account/session mới.

### 4.2. Contract save request

~~~json
{
  "note_id": "NOTE-204",
  "expected_revision": 12,
  "edit_id": "EDIT-AND-204-A",
  "attempt_id": "OP-AND-204-01",
  "content": {
    "title": "Kiểm tra cửa kho A",
    "body": "Xác nhận chốt cửa sau ca chiều.",
    "pinned": false
  }
}
~~~

Payload là fixture giả lập. `expected_revision` là điều kiện compare-and-swap; `attempt_id` là idempotency key cho payload; `edit_id` dùng theo dõi logical edit. Không đưa user ID từ client vào payload như bằng chứng quyền truy cập; server lấy identity từ authenticated session/token.

`AccountScope` trong local model chỉ giúp tách outbox/conflict trên thiết bị. Adapter không được dùng giá trị này để giả mạo identity; backend luôn lấy account từ credential đã xác thực và kiểm quyền trên note.

### 4.3. Contract response

| HTTP/result | Body tối thiểu | Client action |
| --- | --- | --- |
| Saved | Canonical snapshot + revision mới | Cập nhật local canonical, clear outbox attempt đã ACK |
| Conflict | Current canonical snapshot/revision | Three-way merge |
| Unauthorized/Forbidden | Stable error code | Không retry mù; xử lý session/access |
| Validation rejected | Field/code có thể hiển thị | Giữ draft, báo lỗi, không tự drop |
| Rate limited/transient | Retry hint nếu có | Giữ outbox, backoff |
| Timeout/connection lost | Không biết commit hay chưa | Retry cùng payload/attempt ID |

### 4.4. Server compare-and-swap phải atomic

Client-side check không đủ. Hai thiết bị có thể cùng đọc revision 12 và gần như đồng thời gửi save. Server phải kiểm revision và commit trong một transaction/atomic operation:

~~~text
begin transaction
  authenticate caller and authorize note owner
  if attempt_id already committed:
      return stored canonical result
  lock/read note
  if current.revision != expected_revision:
      return Conflict(current snapshot)
  validate content
  write content with revision = current.revision + 1
  persist idempotency result for attempt_id
commit
~~~

Nếu trả conflict, không commit nội dung local. Contract idempotency cần được định nghĩa thống nhất. Lab giả định server lưu kết quả idempotency cho mutation đã commit; client vẫn tạo attempt ID mới khi payload thay đổi sau conflict. Nếu backend cache cả conflict response theo key, key mới cho payload mới vẫn tránh replay conflict cũ.

Idempotency key nên được scope theo tenant/account và resource hoặc có namespace đủ duy nhất. Server lưu payload hash cùng kết quả đã commit; cùng key + cùng hash replay kết quả, cùng key + hash khác bị reject. Không dùng attempt ID làm authorization token.

## 5. Thiết kế module KMP

### 5.1. Phân chia trách nhiệm

| Layer/source set | Trách nhiệm | Không nên làm |
| --- | --- | --- |
| commonMain/domain | Note model, validation, merge, sync state machine, use cases | Import Android/UIKit |
| commonMain/data contracts | Repository, remote API, outbox, ID generator interfaces | Tự tạo network/database singleton |
| androidMain/app | Android storage/network driver, WorkManager, permission/UI | Viết conflict policy riêng |
| iosMain/app | iOS storage/network driver, background scheduling, Keychain/UI | Viết conflict policy khác |
| Backend | Auth, atomic revision check, canonical data, idempotency | Tin expected revision từ client mà không kiểm tra |

### 5.2. Luồng phụ thuộc

~~~mermaid
flowchart TD
    A["Android Compose / ViewModel"] --> C["Shared Note use cases"]
    B["iOS SwiftUI / facade"] --> C
    C --> D["Pure commonMain conflict resolver"]
    C --> E["NoteRepository / Outbox ports"]
    E --> F["Android storage + WorkManager adapter"]
    E --> G["iOS storage + background adapter"]
    F --> H["Backend atomic revision API"]
    G --> H
    H --> I["Canonical note + revision"]
~~~

### 5.3. Vì sao merge policy phải ở commonMain?

Đây là quy tắc nghiệp vụ thuần: cùng một base/local/remote phải tạo cùng một kết quả trên mọi nền tảng. Nếu Android chọn local còn iOS chọn remote, người dùng sẽ thấy kết quả khác nhau tùy thiết bị. Đặt merge trong commonMain giúp:

- Một implementation và một bộ test vectors.
- Không phụ thuộc giờ hệ thống, locale hay API native.
- Có thể chạy trên JVM và Kotlin/Native.
- Giảm drift giữa hai app.

### 5.4. Điều gì vẫn là platform-specific?

- Lưu trữ local transaction và schema migration.
- Network stack/HTTP engine configuration.
- Background scheduling và OS constraints.
- Secure credential storage.
- Notification, permission, lifecycle và UI conflict editor.
- File picker, file access và cleanup.

### 5.5. Chọn dependency injection cho clock và ID

Merge không cần clock. Tạo ID là dependency ngoài, inject qua interface:

~~~kotlin
interface IdGenerator {
    fun newId(): String
}

interface NoteClock {
    fun nowEpochMillis(): Long
}
~~~

`IdGenerator` được dùng để tạo edit/attempt ID ở application layer; `NoteClock` chỉ phục vụ audit/display nếu cần. Không đưa `System.currentTimeMillis()` hoặc `NSDate()` vào hàm merge. Test có thể dùng fake generator và fixed clock.

## 6. Xây dựng domain model trong commonMain

### 6.1. Nội dung ghi chú và snapshot

Tạo file `commonMain/kotlin/notes/NoteModels.kt`:

~~~kotlin
@JvmInline
value class AccountScope(val value: String)

@JvmInline
value class NoteId(val value: String)

data class NoteContent(
    val title: String,
    val body: String,
    val pinned: Boolean
)

data class NoteSnapshot(
    val id: NoteId,
    val revision: Long,
    val content: NoteContent
)
~~~

`NoteContent` chứa đúng các field mà lab muốn merge. Revision thuộc snapshot server; không đặt revision vào từng field. Nếu cần expose API này cho Swift, có thể dùng facade nhận/ trả string và DTO phù hợp export; không giả `value class` luôn có Swift representation như mong muốn.

### 6.2. Pending edit phải giữ base

~~~kotlin
data class PendingNoteEdit(
    val editId: String,
    val accountScope: AccountScope,
    val noteId: NoteId,
    val baseRevision: Long,
    val base: NoteContent,
    val desired: NoteContent,
    val attemptId: String,
    val attemptNumber: Int
)
~~~

Ý nghĩa:

- `baseRevision` là revision đã đọc trước khi user bắt đầu edit.
- `accountScope` phân vùng local outbox/conflict theo account đã xác thực; không được lấy pending của account cũ cho session mới.
- `base` là nội dung ancestor dùng cho three-way merge.
- `desired` là nội dung user muốn lưu.
- `attemptId` gắn với đúng payload hiện tại.
- `attemptNumber` hỗ trợ diagnostics/backoff; không dùng nó để xác định bản nào mới hơn.

Không chỉ lưu `desired` rồi xóa base. Nếu mất base, client không biết field nào đã thay đổi ở local và field nào chỉ thay đổi ở remote.

### 6.3. Conflict record phải giữ đủ ba phiên bản

~~~kotlin
enum class NoteField {
    TITLE,
    BODY,
    PINNED
}

data class NoteConflictRecord(
    val editId: String,
    val accountScope: AccountScope,
    val noteId: NoteId,
    val baseRevision: Long,
    val base: NoteContent,
    val local: NoteContent,
    val remote: NoteSnapshot,
    val conflictingFields: Set<NoteField>
)
~~~

Conflict record là dữ liệu cần persist. Không chỉ lưu một boolean `hasConflict`; UI và người dùng cần biết nội dung nào đến từ base, local và remote để đưa ra quyết định. `accountScope` là khóa phân vùng local; không thay thế authorization của backend.

### 6.4. Validation trước khi tạo outbox

Validation nghiệp vụ nên nằm trong shared layer:

~~~kotlin
sealed interface NoteValidation {
    data object Valid : NoteValidation
    data class Invalid(val code: String) : NoteValidation
}

fun validateNote(content: NoteContent): NoteValidation {
    if (content.title.isBlank()) {
        return NoteValidation.Invalid("title_required")
    }
    if (content.title.length > 160) {
        return NoteValidation.Invalid("title_too_long")
    }
    if (content.body.length > 20_000) {
        return NoteValidation.Invalid("body_too_long")
    }
    return NoteValidation.Valid
}
~~~

Các giới hạn 160 và 20.000 ký tự là fixture của lab, không phải giới hạn OS hay backend mặc định. Production cần thống nhất đơn vị ký tự/byte, Unicode normalization, server validation và thông báo native. Validation client cải thiện UX nhưng backend vẫn phải validate.

## 7. Cài đặt three-way field merge thuần

### 7.1. Quy tắc cho một field

Với một field bất kỳ, gọi giá trị base là `B`, local là `L` và remote là `R`:

| Điều kiện | Giá trị ứng viên | Conflict? |
| --- | --- | --- |
| `L == R` | L (hai bên đã hội tụ) | Không |
| `L == B` | R (local không đổi field này) | Không |
| `R == B` | L (remote không đổi field này) | Không |
| Còn lại | L chỉ để preview | Có |

Thứ tự kiểm tra quan trọng: trường hợp local bằng remote đứng trước hai trường hợp “một bên không đổi”. Trong trường hợp conflict, candidate chỉ là giá trị tạm để preview; tuyệt đối không lưu candidate như một merge thành công khi danh sách conflict chưa rỗng.

### 7.2. Hàm mergeField

~~~kotlin
data class FieldMerge<T>(
    val candidate: T,
    val hasConflict: Boolean
)

fun <T> mergeField(
    base: T,
    local: T,
    remote: T
): FieldMerge<T> {
    return when {
        local == remote ->
            FieldMerge(candidate = local, hasConflict = false)

        local == base ->
            FieldMerge(candidate = remote, hasConflict = false)

        remote == base ->
            FieldMerge(candidate = local, hasConflict = false)

        else ->
            FieldMerge(candidate = local, hasConflict = true)
    }
}
~~~

Hàm không đọc giờ, network, database, platform hoặc random ID. Cùng một bộ input luôn cho cùng một kết quả. Có thể dùng cho String/Boolean hoặc value type có equality semantics rõ.

### 7.3. Merge toàn bộ NoteContent

~~~kotlin
data class NoteMergeResult(
    val candidate: NoteContent,
    val conflicts: Set<NoteField>
) {
    val isClean: Boolean
        get() = conflicts.isEmpty()
}

fun mergeNote(
    base: NoteContent,
    local: NoteContent,
    remote: NoteContent
): NoteMergeResult {
    val title = mergeField(base.title, local.title, remote.title)
    val body = mergeField(base.body, local.body, remote.body)
    val pinned = mergeField(base.pinned, local.pinned, remote.pinned)

    val conflicts = mutableSetOf<NoteField>()
    if (title.hasConflict) conflicts += NoteField.TITLE
    if (body.hasConflict) conflicts += NoteField.BODY
    if (pinned.hasConflict) conflicts += NoteField.PINNED

    return NoteMergeResult(
        candidate = NoteContent(
            title = title.candidate,
            body = body.candidate,
            pinned = pinned.candidate
        ),
        conflicts = conflicts
    )
}
~~~

Candidate được tính cho tất cả field để UI có thể trình bày phần đã merge tự động. Application layer chỉ được persist candidate khi `isClean` là true. Nếu còn conflict, phải persist `NoteConflictRecord` với cả ba snapshot và danh sách field xung đột.

### 7.4. Tại sao merge theo field có thể tự động?

Trong fixture disjoint:

- title: local khác base, remote bằng base → chọn local.
- body: local bằng base, remote bằng base → hai bên bằng nhau → giữ body.
- pinned: local bằng base, remote khác base → chọn remote.

Kết quả là title Android và pinned iOS cùng tồn tại. Không cần biết app nào gửi request trước.

### 7.5. Tại sao không tự merge body khi cả hai cùng sửa?

Một field body có thể chứa câu, số đo, mã thiết bị, ghi nhận sự cố hoặc hướng dẫn. Ghép hai chuỗi theo timestamp/độ dài/substring có thể làm thay đổi ý nghĩa. Lab coi body là một giá trị nguyên tử. Nếu hai bên cùng đổi body khác nhau, người dùng xem base/local/remote rồi chọn local, remote hoặc viết nội dung mới.

### 7.6. Không dùng timestamp để phá tie

Nếu hai bên sửa body khác nhau, code không đọc `updatedAt` để chọn winner. Timestamp có thể được lưu cho audit/display, nhưng không giải quyết được clock skew và không biểu diễn ý định người dùng. Nếu sản phẩm thật sự yêu cầu LWW cho một field cụ thể, policy đó phải được ghi rõ và kiểm thử riêng, không áp toàn cục.

### 7.7. Equality và normalization phải nhất quán

Hàm ví dụ dùng equality chính xác của Kotlin String/Boolean. Nếu sản phẩm chuẩn hóa Unicode, line endings hoặc khoảng trắng, quy tắc chuẩn hóa phải được áp dụng nhất quán khi tạo base, local desired và remote snapshot. Không tự trim/đổi hoa-thường body trong merge vì có thể làm thay đổi nội dung người dùng. Không để Android và iOS áp hai normalization rules khác nhau rồi kết quả merge khác nhau.

## 8. Định nghĩa repository và remote API

### 8.1. Save command

~~~kotlin
data class SaveNoteCommand(
    val noteId: NoteId,
    val expectedRevision: Long,
    val editId: String,
    val attemptId: String,
    val content: NoteContent
)
~~~

### 8.2. Remote result

~~~kotlin
sealed interface RemoteSaveResult {
    data class Saved(val snapshot: NoteSnapshot) : RemoteSaveResult
    data class Conflict(val current: NoteSnapshot) : RemoteSaveResult
    data class RetryableFailure(val code: String) : RemoteSaveResult
    data class Rejected(val code: String) : RemoteSaveResult
}

interface NoteRemoteDataSource {
    suspend fun save(command: SaveNoteCommand): RemoteSaveResult
}
~~~

Không trả raw HTTP response hoặc platform-specific exception vào domain. Adapter map HTTP 409/412 thành `Conflict` với canonical snapshot; timeout/network unavailable thành `RetryableFailure`; 401/403/validation thành `Rejected` với code có semantics ổn định.

### 8.3. Local store và outbox

~~~kotlin
interface NoteLocalStore {
    suspend fun findPending(
        accountScope: AccountScope,
        noteId: NoteId
    ): PendingNoteEdit?
    suspend fun storePending(edit: PendingNoteEdit)
    suspend fun storeConflict(conflict: NoteConflictRecord)
    suspend fun acceptCanonical(
        accountScope: AccountScope,
        snapshot: NoteSnapshot,
        editId: String
    )
    suspend fun replaceConflictWithPending(
        accountScope: AccountScope,
        conflictEditId: String,
        pending: PendingNoteEdit
    )
    suspend fun markRejected(
        accountScope: AccountScope,
        editId: String,
        code: String
    )
}
~~~

Đây là port logic. `storeConflict` phải ghi conflict và đánh dấu outbox edit là `CONFLICTED` trong cùng transaction; `acceptCanonical` phải persist canonical snapshot và clear pending/conflict của edit trong cùng transaction; `replaceConflictWithPending` phải chuyển conflict thành pending mới atomically. Với SQLDelight/Room/Core Data hoặc storage khác, chọn schema/migration và transaction API tương ứng; không để commonMain gọi trực tiếp Android Context hay UIKit.

### 8.4. Contract của local save

Khi user nhấn Save:

1. Validate input trong shared domain.
2. Tạo `editId` và `attemptId`.
3. Lưu base revision/content, desired content và IDs vào outbox transaction.
4. Cập nhật local view state.
5. Lập lịch sync theo platform policy.

Chỉ báo “đã lưu offline” sau khi transaction local thành công. Không báo “đã đồng bộ” trước canonical ACK.

## 9. Viết sync use case và giới hạn rebase

### 9.1. Kết quả của use case

~~~kotlin
sealed interface NoteSyncOutcome {
    data object NoPendingEdit : NoteSyncOutcome
    data class Synced(val snapshot: NoteSnapshot) : NoteSyncOutcome
    data class NeedsUserResolution(
        val conflict: NoteConflictRecord
    ) : NoteSyncOutcome
    data class Deferred(val reason: String) : NoteSyncOutcome
    data class Rejected(val code: String) : NoteSyncOutcome
}
~~~

Các kiểu kết quả trên là internal domain contract. Nếu expose qua Kotlin/Native, có thể map sang DTO/API facade cụ thể đã kiểm generated interface.

### 9.2. Pseudocode của SyncNoteEdit

~~~kotlin
class SyncNoteEdit(
    private val remote: NoteRemoteDataSource,
    private val local: NoteLocalStore,
    private val ids: IdGenerator,
    private val maxAutomaticRebases: Int = 2
) {
    suspend operator fun invoke(
        accountScope: AccountScope,
        noteId: NoteId
    ): NoteSyncOutcome {
        var pending = local.findPending(accountScope, noteId)
            ?: return NoteSyncOutcome.NoPendingEdit
        var rebaseCount = 0

        while (true) {
            val command = SaveNoteCommand(
                noteId = pending.noteId,
                expectedRevision = pending.baseRevision,
                editId = pending.editId,
                attemptId = pending.attemptId,
                content = pending.desired
            )

            when (val result = remote.save(command)) {
                is RemoteSaveResult.Saved -> {
                    local.acceptCanonical(
                        pending.accountScope,
                        result.snapshot,
                        pending.editId
                    )
                    return NoteSyncOutcome.Synced(result.snapshot)
                }

                is RemoteSaveResult.Conflict -> {
                    val merge = mergeNote(
                        base = pending.base,
                        local = pending.desired,
                        remote = result.current.content
                    )

                    if (!merge.isClean) {
                        val conflict = NoteConflictRecord(
                            editId = pending.editId,
                            accountScope = pending.accountScope,
                            noteId = pending.noteId,
                            baseRevision = pending.baseRevision,
                            base = pending.base,
                            local = pending.desired,
                            remote = result.current,
                            conflictingFields = merge.conflicts
                        )
                        local.storeConflict(conflict)
                        return NoteSyncOutcome.NeedsUserResolution(conflict)
                    }

                    if (merge.candidate == result.current.content) {
                        local.acceptCanonical(
                            pending.accountScope,
                            result.current,
                            pending.editId
                        )
                        return NoteSyncOutcome.Synced(result.current)
                    }

                    if (rebaseCount >= maxAutomaticRebases) {
                        return NoteSyncOutcome.Deferred("too_many_concurrent_updates")
                    }

                    val rebased = pending.copy(
                        baseRevision = result.current.revision,
                        base = result.current.content,
                        desired = merge.candidate,
                        attemptId = ids.newId(),
                        attemptNumber = pending.attemptNumber + 1
                    )
                    local.storePending(rebased)
                    pending = rebased
                    rebaseCount += 1
                }

                is RemoteSaveResult.RetryableFailure ->
                    return NoteSyncOutcome.Deferred(result.code)

                is RemoteSaveResult.Rejected -> {
                    local.markRejected(
                        pending.accountScope,
                        pending.editId,
                        result.code
                    )
                    return NoteSyncOutcome.Rejected(result.code)
                }
            }
        }
    }
}
~~~

Đây là implementation skeleton cho lab; production cần bổ sung transaction API/atomic transition, telemetry, auth/session scope, cancellation, backoff và mapping đầy đủ. Không catch `CancellationException` rồi chuyển thành retry bình thường. Không clear pending khi server trả transient error hoặc validation rejection.

### 9.3. Tại sao persist rebased attempt trước khi gửi?

Sau conflict, merged payload khác payload ban đầu. Lưu attempt mới vào outbox trước network call để process death không làm mất mối liên hệ giữa revision mới, payload mới và idempotency key mới. Nếu request sau đó timeout, worker đọc lại đúng pending payload/attempt ID và retry nguyên trạng.

### 9.4. Khi nào tạo attempt ID mới?

| Sự kiện | Payload | Attempt ID |
| --- | --- | --- |
| Timeout/connection lost | Chưa biết server commit | Giữ nguyên |
| Retry do app restart | Không đổi | Giữ nguyên |
| Server trả conflict, auto-merge tạo payload khác | Đã đổi | Tạo mới |
| User chọn local/remote hoặc custom resolution | Đã đổi | Tạo mới |
| Chỉ đổi backoff schedule | Không đổi | Giữ nguyên |

### 9.5. Giới hạn automatic rebase

Nếu server liên tục thay đổi trong lúc client rebase, không lặp vô hạn. Sau số lần giới hạn, giữ pending và trả `Deferred` để thử lại sau hoặc yêu cầu refresh. Đây là giới hạn vận hành, không phải quy tắc chọn winner. Fixture dùng tối đa 2 lần auto rebase; production cần tune theo latency, tần suất cập nhật và UX.

### 9.6. Chuyển conflict thành user resolution

UI phải cho người dùng:

- Xem base/local/remote và highlight field xung đột.
- Chọn giá trị local hoặc remote cho từng field.
- Sửa nội dung cuối cùng bằng editor native.
- Hủy và giữ conflict để xử lý sau.

Khi người dùng xác nhận, tạo pending edit mới với:

- Base revision = remote revision trong conflict.
- Base content = remote content.
- Desired content = kết quả user chọn.
- Edit ID có thể giữ cùng logical edit để truy vết.
- Attempt ID mới vì payload đã thay đổi.

Nếu người dùng chọn remote cho mọi field, có thể nhận remote canonical và clear pending/conflict trong một local transaction mà không cần gửi mutation mới.

### 9.7. Use case lưu user resolution

~~~kotlin
class ResolveNoteConflict(
    private val local: NoteLocalStore,
    private val ids: IdGenerator
) {
    suspend operator fun invoke(
        conflict: NoteConflictRecord,
        resolvedContent: NoteContent
    ) {
        require(validateNote(resolvedContent) == NoteValidation.Valid)

        if (resolvedContent == conflict.remote.content) {
            local.acceptCanonical(
                conflict.accountScope,
                conflict.remote,
                conflict.editId
            )
            return
        }

        val pending = PendingNoteEdit(
            editId = conflict.editId,
            accountScope = conflict.accountScope,
            noteId = conflict.noteId,
            baseRevision = conflict.remote.revision,
            base = conflict.remote.content,
            desired = resolvedContent,
            attemptId = ids.newId(),
            attemptNumber = 0
        )
        local.replaceConflictWithPending(
            conflict.accountScope,
            conflict.editId,
            pending
        )
    }
}
~~~

Use case này nhận nội dung cuối cùng do native conflict editor thu thập; nó không quyết định người dùng phải chọn local hay remote. Nếu user chọn đúng remote canonical, không cần mutation mới. Nếu user chọn local/custom content, tạo attempt ID mới và dùng remote revision làm base.

## 10. Outbox, persistence và lifecycle offline

### 10.1. State machine cho một logical edit

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Queued: Local transaction committed
    Queued --> Sending: Worker starts
    Sending --> Synced: Canonical ACK
    Sending --> Queued: Timeout / transient
    Sending --> Rebasing: Revision conflict
    Rebasing --> Queued: Clean merge + new attempt
    Rebasing --> Conflict: Same-field conflict
    Conflict --> Queued: User resolution saved
    Conflict --> Discarded: User accepts remote
    Queued --> Rejected: Permanent validation/auth error
    Rejected --> Queued: User fixes/re-authenticates
    Synced --> [*]
    Discarded --> [*]
~~~

Đây là state machine logic. Trạng thái thực tế phải được lưu transactionally trong local database; không chỉ tồn tại trong memory của Worker/ViewModel.

### 10.2. Conflict phải rời khỏi hàng đợi tự động

Khi `storeConflict` được gọi, implementation nên atomically:

1. Ghi conflict record có base/local/remote và fields.
2. Đánh dấu logical edit là `CONFLICTED` hoặc chuyển sang conflict table.
3. Đảm bảo `findPending` chỉ trả các edit đang được phép gửi tự động.

Nếu không, background worker có thể gửi lại cùng payload stale mãi và tạo vòng conflict vô hạn. Khi user resolution được lưu, transaction tạo pending attempt mới và chuyển trạng thái khỏi conflict.

### 10.3. Các bảng local tối thiểu

| Bảng | Field quan trọng | Mục đích |
| --- | --- | --- |
| `notes` | account_scope, note_id, canonical_revision, canonical_content | Snapshot gần nhất đã biết |
| `note_edits` | account_scope, edit_id, base_revision, base_content, desired_content, attempt_id, state | Outbox |
| `note_conflicts` | account_scope, edit_id, base, local, remote, conflicting_fields | Chờ user resolution |
| `sync_attempts` | account_scope, attempt_id, payload_hash, state, retry metadata | Diagnostics/idempotency tracking |

Đây là logical schema, không áp đặt tên bảng hay SQL engine. Nếu dùng một bảng outbox duy nhất, vẫn phải lưu đủ semantics và có unique constraints phù hợp.

### 10.4. Transaction khi user sửa note

Trong một local transaction:

1. Kiểm note snapshot/revision đang được sửa.
2. Lưu draft mới.
3. Tạo hoặc cập nhật logical edit phù hợp.
4. Lưu base snapshot/revision.
5. Lưu attempt ID cho payload hiện tại.
6. Commit.

Nếu app bị kết thúc trước commit, user không được thấy thông báo save thành công. Nếu app bị kết thúc sau commit, worker có thể tiếp tục từ outbox.

### 10.5. Nhiều lần sửa local trước khi sync

Nếu user sửa một note nhiều lần khi offline, không nên tạo vô hạn outbox commands gửi cùng một base revision. Có thể coalesce thành một desired snapshot mới cho cùng logical edit nếu chưa có attempt đang in-flight:

- Giữ base revision/content ban đầu.
- Cập nhật desired content.
- Tạo attempt ID mới vì payload thay đổi.
- Giữ edit lineage/audit theo product policy.

Nếu một attempt đang in-flight hoặc có kết quả chưa rõ, không sửa payload gắn với attempt ID đó. Tạo state/command tiếp theo hoặc đợi kết quả, tránh idempotency key trỏ tới hai payload khác nhau.

### 10.6. App process death

Khi app bị OS dừng:

- Pending edit và conflict phải còn trong storage.
- In-flight request có thể đã commit dù client không nhận response.
- Worker chạy lại phải dùng cùng attempt ID/payload nếu chưa có definitive response.
- Nếu server đã commit, idempotency response trả canonical result.
- Không tự xóa local draft vì request đã được gửi.

### 10.7. Account switch

Gắn outbox với account/tenant scope từ session đã xác thực. Khi logout hoặc chuyển account:

- Không gửi pending edit của TECH-E bằng credential TECH-W.
- Tạm dừng hoặc khóa outbox của account cũ theo policy.
- Không hiển thị conflict record của account khác.
- Khi account cũ đăng nhập lại, tiếp tục với session mới sau authorization.
- Server vẫn authorize owner cho từng request.

Trong lab, `findPending`, `acceptCanonical`, `replaceConflictWithPending` và `markRejected` nhận account scope để truy vấn đúng partition. Worker chỉ chạy nếu scope của công việc khớp session đang active; nếu không, giữ job chờ hoặc hủy schedule mà không xóa dữ liệu. Scope từ input data không phải credential và không được gửi như bằng chứng quyền truy cập.

### 10.8. Cleanup chỉ sau canonical ACK

Với note text, giữ pending edit đến khi có canonical snapshot/revision xác nhận. Nếu note có attachment, giữ file gốc và metadata cho đến khi server xác nhận attachment và note reference theo contract. HTTP request được gửi hoặc upload progress 100% không tự động đồng nghĩa canonical ACK.

### 10.9. Backoff và retry

Dùng exponential backoff có jitter cho transient failures và tôn trọng retry-after nếu server cung cấp. Không retry vô hạn:

- 401: xử lý refresh/authentication theo policy.
- 403: không retry mù.
- Validation: giữ draft, yêu cầu user sửa.
- Conflict: merge/review.
- Timeout/5xx/429: retry có giới hạn và cùng attempt ID nếu payload không đổi.
- Cancellation do OS/user: giữ outbox để lần schedule sau tiếp tục.

### 10.10. Trạng thái hiển thị trong UI

Không dùng một boolean `isSynced` cho mọi trạng thái. Nên phân biệt:

| UI state | Ý nghĩa |
| --- | --- |
| Saved locally | Local transaction đã commit |
| Waiting for network | Outbox còn pending |
| Syncing | Có attempt đang chạy |
| Conflict needs review | Có field xung đột cần user |
| Synced | Canonical ACK đã được persist |
| Needs attention | Rejected/auth/validation cần xử lý |

## 11. Chạy lại fixture bằng tay

### 11.1. Trường hợp A — thay đổi độc lập được merge

Base:

~~~text
revision = 12
title = "Kiểm tra cửa kho"
body = "Xác nhận chốt cửa sau ca chiều."
pinned = false
~~~

Local Android:

~~~text
title = "Kiểm tra cửa kho A"
body = "Xác nhận chốt cửa sau ca chiều."
pinned = false
~~~

Remote iOS canonical sau lần save đầu:

~~~text
revision = 13
title = "Kiểm tra cửa kho"
body = "Xác nhận chốt cửa sau ca chiều."
pinned = true
~~~

Kết quả merge:

~~~text
title = "Kiểm tra cửa kho A"       // local changed
body = "Xác nhận chốt cửa sau ca chiều." // unchanged on both
pinned = true                      // remote changed
conflicts = []
~~~

Client lưu rebased pending với base revision 13, base content = remote revision 13, desired content = merged result và attempt ID mới. Server chấp nhận nếu revision vẫn là 13, trả canonical revision 14.

### 11.2. Trường hợp B — cùng sửa body khác nhau

Base body:

~~~text
Xác nhận chốt cửa sau ca chiều.
~~~

Local Android body:

~~~text
Xác nhận chốt cửa sau và niêm phong.
~~~

Remote iOS body:

~~~text
Đã kiểm tra; cửa đang hoạt động bình thường.
~~~

Kết quả:

~~~text
candidate.body = local body (preview only)
conflicts = [BODY]
base.body = "Xác nhận chốt cửa sau ca chiều."
local.body = "Xác nhận chốt cửa sau và niêm phong."
remote.body = "Đã kiểm tra; cửa đang hoạt động bình thường."
~~~

Không gửi candidate lên server. Lưu conflict record và hiển thị màn hình so sánh.

### 11.3. Trường hợp C — cả hai cùng đặt một giá trị

Nếu local và remote cùng đổi pinned thành true, field không xung đột vì local == remote. Kết quả là true; không cần hỏi user chỉ vì hai thiết bị cùng thực hiện một ý định tương đương.

### 11.4. Trường hợp D — remote không sửa field local đã sửa

Nếu remote revision tăng do thay đổi một field khác, nhưng body vẫn bằng base, local body có thể được rebase lên remote revision. Server CAS vẫn kiểm revision mới trước khi commit.

### 11.5. Trường hợp E — remote thay đổi field local chưa đụng tới

Nếu local title bằng base nhưng remote title đổi, nhận remote title. Không ghi title stale của local trở lại server.

### 11.6. Trường hợp F — request timeout sau khi server commit

Client gửi attempt ID `OP-AND-204-01` với payload P. Server commit revision 13 nhưng response bị mất. Client retry đúng P và cùng attempt ID. Server trả lại canonical result của lần commit trước, không tạo revision 14 lần nữa.

### 11.7. Trường hợp G — conflict rồi merge tạo payload mới

Server trả conflict cho attempt ID cũ. Client merge sạch và thay payload từ P thành P2. Client tạo attempt ID mới; edit ID vẫn giữ nguyên. Nếu dùng lại attempt ID cũ, server có thể replay kết quả cũ hoặc từ chối vì cùng key nhưng payload khác.

### 11.8. Trường hợp H — server liên tục thay đổi

Client rebase hai lần nhưng vẫn nhận conflict mới. Giữ pending và trả Deferred; không tăng revision giả, không tự chọn winner và không xóa local edit. Lần schedule sau tải canonical mới và chạy lại merge.

## 12. Tích hợp Android

### 12.1. ViewModel gọi shared use case

Contract tối thiểu cho phần lưu local và scheduler:

~~~kotlin
sealed interface LocalSaveResult {
    data class Saved(val editId: String) : LocalSaveResult
    data class Invalid(val code: String) : LocalSaveResult
    data class Failed(val code: String) : LocalSaveResult
}

interface SaveNoteLocally {
    suspend operator fun invoke(
        accountScope: AccountScope,
        noteId: NoteId,
        content: NoteContent
    ): LocalSaveResult
}

interface NoteSyncScheduler {
    fun enqueue(accountScope: AccountScope, noteId: NoteId)
}

interface ActiveAccountProvider {
    fun currentScope(): AccountScope?
}
~~~

Implementation của `SaveNoteLocally` phải đọc canonical local snapshot, giữ snapshot đó làm base, validate và persist outbox transaction trước khi trả `Saved`.

~~~kotlin
class NoteViewModel(
    private val saveNote: SaveNoteLocally,
    private val syncScheduler: NoteSyncScheduler
) : ViewModel() {
    fun save(
        accountScope: AccountScope,
        noteId: NoteId,
        content: NoteContent
    ) {
        viewModelScope.launch {
            when (val result = saveNote(accountScope, noteId, content)) {
                is LocalSaveResult.Saved -> {
                    // Local transaction succeeded.
                    syncScheduler.enqueue(accountScope, noteId)
                }
                is LocalSaveResult.Invalid -> {
                    // Publish field-level validation to Compose.
                }
                is LocalSaveResult.Failed -> {
                    // Keep the editor state; report local persistence error.
                }
            }
        }
    }
}
~~~

ViewModel không tự cài thuật toán merge. Nó chỉ nhận trạng thái use case, publish UI state và yêu cầu scheduler chạy sync.

### 12.2. WorkManager adapter

~~~kotlin
class SyncNoteWorker(
    appContext: Context,
    params: WorkerParameters,
    private val syncNoteEdit: SyncNoteEdit,
    private val activeAccount: ActiveAccountProvider
) : CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        val rawScope = inputData.getString("account_scope") ?: return Result.failure()
        val rawId = inputData.getString("note_id") ?: return Result.failure()
        val scope = AccountScope(rawScope)
        if (activeAccount.currentScope() != scope) return Result.success()
        return when (val outcome = syncNoteEdit(scope, NoteId(rawId))) {
            is NoteSyncOutcome.Synced,
            NoteSyncOutcome.NoPendingEdit -> Result.success()

            is NoteSyncOutcome.Deferred -> Result.retry()

            is NoteSyncOutcome.NeedsUserResolution -> Result.success()

            is NoteSyncOutcome.Rejected -> Result.failure()
        }
    }
}
~~~

Đây là adapter minh họa; DI construction, WorkManager factory, network constraints, retry/backoff và mapping permanent/transient errors cần cấu hình trong app thật. `NeedsUserResolution` không nên trả retry liên tục; conflict đã được persist và cần native UI. Rejected cần publish trạng thái để người dùng xử lý thay vì bỏ draft.

### 12.3. Enqueue work có tính duy nhất

Có thể dùng unique work theo note ID hoặc account scope để tránh nhiều worker đồng bộ cùng logical note đồng thời trên một installation. Đây chỉ là tối ưu phía client; server CAS vẫn bắt buộc vì Android và iOS là hai process/device độc lập.

### 12.4. Compose hiển thị conflict

Compose nhận `NoteConflictRecord` đã map thành UI model:

- Hiển thị field conflict.
- Cho xem base/local/remote.
- Cho chọn giá trị hoặc mở editor custom.
- Lưu resolution bằng shared use case.

Không để Compose tự merge chuỗi body theo quy tắc khác shared code.

## 13. Tích hợp iOS

### 13.1. Swift facade

SwiftUI không cần biết chi tiết repository hoặc SQL. App target tạo một facade/wrapper gọi shared Kotlin use case và map result thành Swift-owned model:

~~~swift
protocol NoteSyncing {
    func sync(noteID: String) async throws -> NoteSyncViewState
}
~~~

Đây là protocol của iOS app; `NoteSyncViewState` là Swift-owned presentation model, ví dụ các case `.synced`, `.pending`, `.conflict` và `.failed(code:)`. Adapter cụ thể dùng generated framework API hoặc callback/async bridge đã được xác minh. Tên type và signature Kotlin export phụ thuộc Kotlin/Xcode version.

### 13.2. SwiftUI ViewModel

~~~swift
@MainActor
final class NoteEditorModel: ObservableObject {
    @Published private(set) var state: NoteEditorState = .idle
    private let service: NoteSyncing

    init(service: NoteSyncing) {
        self.service = service
    }

    func sync(noteID: String) async {
        state = .syncing
        do {
            state = .result(try await service.sync(noteID: noteID))
        } catch is CancellationError {
            // Cancellation is not a user-visible permanent failure.
        } catch {
            state = .failed(mapError(error))
        }
    }
}
~~~

SwiftUI state được cập nhật trên MainActor. Cancellation của UI task không tự động có nghĩa shared outbox bị xóa; durable sync phải có owner riêng.

### 13.3. Background scheduling

iOS background execution chịu điều phối của hệ điều hành. App có thể dùng BGTaskScheduler hoặc cơ chế phù hợp để yêu cầu processing, nhưng không được hứa rằng task chạy đúng giờ hay luôn có đủ thời gian. Outbox phải bền và có thể tiếp tục ở foreground khi background opportunity không đến.

### 13.4. Conflict editor native

SwiftUI hiển thị ba phiên bản theo field và cho user chọn local/remote/custom. Khi xác nhận, Swift gọi shared resolution use case; không tự tạo revision hoặc gửi request bypass shared policy. Native presentation có thể khác Android nhưng cùng domain outcome.

### 13.5. Cancellation và scene lifecycle

Khi scene biến mất, hủy subscription UI-only và load task dành riêng màn hình. Không hủy durable outbox hoặc xóa conflict. Nếu shared sync operation tiếp tục trong app scope, phải có ownership rõ và callback không giữ view model cũ.

## 14. Bộ kiểm thử dùng chung trong commonTest

### 14.1. Test merge thuần

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class NoteMergeTest {
    private val base = NoteContent(
        title = "Kiểm tra cửa kho",
        body = "Xác nhận chốt cửa sau ca chiều.",
        pinned = false
    )

    @Test
    fun mergesIndependentFields() {
        val local = base.copy(title = "Kiểm tra cửa kho A")
        val remote = base.copy(pinned = true)

        val result = mergeNote(base, local, remote)

        assertTrue(result.isClean)
        assertEquals("Kiểm tra cửa kho A", result.candidate.title)
        assertEquals(base.body, result.candidate.body)
        assertEquals(true, result.candidate.pinned)
    }

    @Test
    fun flagsDifferentEditsToSameField() {
        val local = base.copy(body = "Bản ghi từ Android")
        val remote = base.copy(body = "Bản ghi từ iOS")

        val result = mergeNote(base, local, remote)

        assertEquals(setOf(NoteField.BODY), result.conflicts)
    }

    @Test
    fun identicalEditsConverge() {
        val same = base.copy(pinned = true)

        val result = mergeNote(base, same, same)

        assertTrue(result.isClean)
        assertEquals(same, result.candidate)
    }
}
~~~

Tên test task/source set phụ thuộc KMP plugin; đoạn code là ví dụ commonTest. Không cần Android emulator hay iOS simulator để test hàm merge thuần.

### 14.2. 18 test vectors

| ID | Input/điều kiện | Expected |
| --- | --- | --- |
| MRG-01 | Local = base, remote đổi title | Chọn remote title, clean |
| MRG-02 | Remote = base, local đổi title | Chọn local title, clean |
| MRG-03 | Local = remote = giá trị mới | Hội tụ, clean |
| MRG-04 | Local và remote khác nhau, cả hai khác base ở title | Conflict TITLE |
| MRG-05 | Chỉ local đổi body | Chọn local body |
| MRG-06 | Chỉ remote đổi body | Chọn remote body |
| MRG-07 | Hai body đổi khác nhau | Conflict BODY |
| MRG-08 | Local đổi title, remote đổi pinned | Merge cả hai |
| MRG-09 | Local đổi title và body; remote đổi pinned | Merge sạch cả ba field |
| MRG-10 | Cả hai đổi title khác nhau và pinned cùng true | Chỉ conflict TITLE |
| MRG-11 | Base/local/remote giống hệt nhau | Candidate giữ nguyên |
| MRG-12 | Body rỗng hợp lệ theo product policy | Merge theo equality, không tự validate sai |
| SYNC-13 | Request timeout sau commit | Retry cùng attempt ID; một commit |
| SYNC-14 | Conflict rồi auto-merge sạch | Rebase revision, attempt ID mới |
| SYNC-15 | Conflict cùng field | Persist conflict; không gửi candidate |
| SYNC-16 | Vượt rebase limit | Deferred; pending không mất |
| SYNC-17 | Canonical ACK | Store snapshot rồi clear pending |
| SYNC-18 | Account switch khi callback cũ về | Không publish vào session mới |

MRG-01..MRG-12 là test vectors cho pure resolver; SYNC-13..SYNC-18 là contract/integration scenarios cho use case và adapter. Mỗi case cần actual result/evidence trên đúng test target; bảng expected không phải bằng chứng đã chạy.

### 14.3. Property-based invariants

Ngoài ví dụ cụ thể, có thể kiểm các tính chất:

- Nếu local = base, merge sạch và candidate = remote.
- Nếu remote = base, merge sạch và candidate = local.
- Nếu local = remote, merge sạch và candidate = local.
- Nếu cả local và remote thay đổi cùng field thành hai giá trị khác nhau, field đó luôn conflict.
- Cùng input gọi nhiều lần cho cùng output.
- Thay timestamp/clock không làm thay đổi merge result vì hàm merge không nhận timestamp.

Khi conflict, candidate tạm có thể chứa local ở field đó nên không yêu cầu candidate đối xứng; yêu cầu quan trọng là conflict set và ba giá trị gốc được giữ đầy đủ.

### 14.4. Test persistence qua process restart

1. Tạo pending edit và commit local transaction.
2. Kết thúc process giả lập.
3. Tạo lại repository/store.
4. Đọc pending edit.
5. Kiểm base revision/content, desired content, edit ID và attempt ID còn nguyên.
6. Nếu state là CONFLICTED, đảm bảo worker không tự gửi lại.
7. Mở conflict editor và xác minh base/local/remote không mất.

### 14.5. Test idempotency

- Gửi cùng attempt ID và cùng payload hai lần: chỉ một logical commit.
- Gửi cùng attempt ID nhưng payload khác: server reject theo contract.
- Timeout không rõ kết quả: client giữ attempt ID.
- Definitive conflict rồi rebase payload: client tạo attempt ID mới.
- App restart không tạo ID mới cho một payload chưa đổi.

### 14.6. Test server race

Hai request cùng expected revision 12 đến server đồng thời:

- Chỉ một request commit revision 13.
- Request còn lại nhận conflict với canonical revision 13.
- Không tồn tại hai canonical revision 13 khác nhau.
- Retry attempt đã commit trả lại cùng result.

Test này thuộc backend/integration suite; unit test commonMain không thể chứng minh transaction server atomic.

## 15. End-to-end test trên hai native app

### 15.1. Kịch bản A — disjoint field edits

1. Cài Android và iOS build cùng account test.
2. Cả hai tải NOTE-204 revision 12.
3. Tắt mạng hai thiết bị.
4. Android sửa title; iOS bật pinned.
5. Lưu local ở cả hai.
6. Bật mạng iOS và sync trước.
7. Bật mạng Android; nhận conflict revision 13.
8. Shared resolver merge title + pinned.
9. Android gửi attempt mới với expected revision 13.
10. Xác minh server canonical revision 14 có cả hai thay đổi.
11. Mở lại note trên cả hai thiết bị và so sánh.

### 15.2. Kịch bản B — same-field body conflict

1. Reset fixture về revision 12.
2. Cả hai app offline.
3. Android và iOS thay body bằng hai nội dung khác nhau.
4. Sync một app trước.
5. Sync app còn lại và nhận conflict.
6. Xác minh conflict record lưu base/local/remote.
7. Xác minh candidate không được gửi tự động.
8. Người dùng chọn local hoặc custom resolution.
9. Tạo attempt ID mới, expected revision bằng remote revision.
10. Server ACK canonical; hai app hiển thị cùng kết quả.

### 15.3. Kịch bản C — process death và retry

- Kill app sau local commit nhưng trước sync.
- Kill app sau request send nhưng trước response.
- Restart worker với cùng attempt ID.
- Mô phỏng server đã commit nhưng response bị mất.
- Xác minh không tạo duplicate commit và không mất outbox.

### 15.4. Kịch bản D — account isolation

- TECH-E tạo pending edit cho NOTE-204.
- Logout TECH-E, đăng nhập TECH-W.
- Xác minh worker không gửi pending của TECH-E bằng credential TECH-W.
- TECH-W không đọc được note/conflict của TECH-E.
- TECH-E đăng nhập lại; pending chỉ được tiếp tục sau khi session/authorization hợp lệ.

### 15.5. Kịch bản E — conflict storm

Trong lúc một client rebase, thiết bị khác liên tục cập nhật note:

- Mỗi lần server CAS vẫn từ chối stale revision.
- Auto rebase không vượt giới hạn.
- Outbox giữ desired content.
- UI hiển thị deferred/waiting, không giả synced.
- Khi không còn thay đổi cạnh tranh, lần sync sau hoàn tất.

## 16. Bài tập thực hành và phần tự đối chiếu

### 16.1. Đề bài

Không nhìn phần tự đối chiếu trước khi tự làm. Dùng fixture base revision 12 ở mục 1.3.

**Bài A — Chính sách**

1. Nêu ít nhất ba lý do không dùng LWW cho body ghi chú.
2. Giải thích vì sao optimistic concurrency vẫn cần khi client có three-way merge.
3. Chỉ ra phần nào phải ở commonMain và phần nào thuộc native adapter.

**Bài B — Tính merge**

Base:

~~~text
title = "Kiểm tra cửa kho"
body = "Xác nhận chốt cửa sau ca chiều."
pinned = false
~~~

Local:

~~~text
title = "Kiểm tra cửa kho A"
body = "Xác nhận chốt cửa sau ca chiều."
pinned = true
~~~

Remote:

~~~text
title = "Kiểm tra cửa kho"
body = "Đã kiểm tra chốt cửa."
pinned = false
~~~

Hãy xác định candidate và conflict set cho từng field. Sau đó giải thích vì sao title/body/pinned không nhất thiết có cùng nguồn thắng.

**Bài C — Retry**

Server trả conflict current revision 13. Merge tạo payload mới. Hãy ghi các giá trị:

- edit ID.
- base revision mới.
- base content mới.
- desired content.
- attempt ID mới.
- Điều gì xảy ra nếu request tiếp theo timeout?

**Bài D — Release**

Thiết kế 6 test case bổ sung cho account switch, process death, duplicate request, rebase limit, user resolution và server race. Ghi expected result và evidence cần thu.

### 16.2. Tự đối chiếu Bài A

- LWW phụ thuộc clock/tie-breaker, có thể âm thầm bỏ một bản sửa và không biểu diễn ý định nghiệp vụ.
- Three-way merge phía client không ngăn hai request đồng thời commit cùng một revision; server CAS là lớp bảo vệ cuối.
- Merge policy, model và use case thuần nằm trong commonMain. Storage/network/background scheduler/permission/UI thuộc adapter theo target. Server sở hữu canonical revision và authorization.

### 16.3. Tự đối chiếu Bài B

| Field | Base | Local | Remote | Candidate | Conflict |
| --- | --- | --- | --- | --- | --- |
| title | Kiểm tra cửa kho | Kiểm tra cửa kho A | Kiểm tra cửa kho | Kiểm tra cửa kho A | Không |
| body | Xác nhận chốt cửa sau ca chiều. | Xác nhận chốt cửa sau ca chiều. | Đã kiểm tra chốt cửa. | Đã kiểm tra chốt cửa. | Không |
| pinned | false | true | false | true | Không |

Không có conflict vì title chỉ local đổi; body chỉ remote đổi; pinned chỉ local đổi. Candidate là title local, body remote và pinned local. Nếu muốn bài tập có conflict body, thay remote body bằng một nội dung khác với base và local.

### 16.4. Tự đối chiếu Bài C

- edit ID giữ nguyên vì vẫn là cùng logical edit.
- base revision = 13 (revision server mới).
- base content = canonical snapshot revision 13.
- desired content = kết quả merge đã tính.
- attempt ID mới vì payload thay đổi sau conflict.
- Nếu request mới timeout, retry đúng payload và attempt ID mới đó; không sinh thêm ID chỉ vì timeout.

### 16.5. Tự đối chiếu Bài D

Một test tốt cần có input, expected, owner, trạng thái và evidence. Ví dụ account switch phải chứng minh pending của TECH-E không gửi bằng session TECH-W; chỉ kiểm UI không thấy note là chưa đủ. Server race phải chứng minh đúng một mutation commit ở cùng expected revision. Process death phải chứng minh outbox đọc lại từ storage, không phải object còn trong memory.

## 17. Lỗi triển khai thường gặp

### 17.1. Chỉ lưu local content, không lưu base

Không có base thì không thể phân biệt field chưa sửa với field đã sửa. Kết quả là phải chọn overwrite hoặc yêu cầu resolve toàn bộ. Luôn giữ base snapshot/revision.

### 17.2. So local với remote mà không so base

Local và remote khác nhau không chứng minh cả hai cùng sửa. Có thể một bên chỉ giữ giá trị cũ. Three-way merge phải dùng base.

### 17.3. Dùng updatedAt để quyết định winner

Clock skew, timezone, manual clock và offline delay làm timestamp không đáng tin cho concurrency. Dùng server revision cho CAS; dùng timestamp chỉ cho audit/display.

### 17.4. Merge xong nhưng gửi expected revision cũ

Merge dựa trên remote revision mới thì attempt mới phải dùng remote revision làm expected revision. Nếu vẫn gửi revision cũ, server tiếp tục trả conflict.

### 17.5. Reuse attempt ID cho payload đã thay đổi

Idempotency key gắn với payload cụ thể. Sau conflict và rebase, payload đổi nên phải có attempt ID mới. Timeout với payload không đổi thì giữ key.

### 17.6. Xóa outbox khi request vừa được gửi

Request có thể timeout hoặc process bị dừng trước ACK. Xóa outbox sớm làm mất khả năng retry/đối chiếu. Chỉ clear sau canonical ACK hoặc quyết định user discard được persist.

### 17.7. Candidate conflict bị gửi như merge sạch

Trong ví dụ, candidate dùng local cho field conflict chỉ để preview. Nếu không kiểm `isClean` trước save, app sẽ âm thầm chọn local. Bắt buộc test guard này.

### 17.8. Worker tự retry conflict vô hạn

Conflict không phải transient network error. Persist conflict và dừng auto worker cho đến khi có resolution; dùng rebase limit cho các race liên tiếp.

### 17.9. Android và iOS viết hai thuật toán khác nhau

Hai bản implementation có thể lệch thứ tự điều kiện, null handling hoặc field semantics. Đặt resolver trong commonMain và chạy cùng vectors trên Android/JVM và iOS target.

### 17.10. Nhầm local save với server sync

Local transaction thành công chỉ cho phép nói “đã lưu trên thiết bị”. Chỉ canonical ACK mới cho phép nói “đã đồng bộ”.

### 17.11. Dùng client validation làm authorization

Client có thể bị sửa hoặc instrument. Backend phải kiểm authenticated owner/tenant và quyền thao tác trên từng note. Không tin account ID do request body tự khai.

### 17.12. Không kiểm schema migration

App mới cần đọc pending edit/conflict do app cũ ghi. Thay model hoặc serializer phải có migration và compatibility tests; không drop conflict/outbox trong upgrade.

## 18. Tiêu chí nghiệm thu lab

| ID | Tiêu chí | Evidence |
| --- | --- | --- |
| LAB-01 | Policy được chọn và lý do rõ | Decision record LWW/field merge/CRDT |
| LAB-02 | Base/local/remote được mô hình hóa | Domain model |
| LAB-03 | Merge field thuần, deterministic | commonMain source + unit tests |
| LAB-04 | Disjoint edits merge đúng | MRG-08/09 |
| LAB-05 | Same-field divergence tạo conflict | MRG-04/07/10 |
| LAB-06 | Candidate conflict không được persist tự động | Guard test |
| LAB-07 | Server CAS atomic | Backend integration evidence |
| LAB-08 | Retry timeout giữ attempt ID | Idempotency test |
| LAB-09 | Payload mới có attempt ID mới | Rebase test |
| LAB-10 | Outbox/conflict tồn tại qua restart | Persistence test |
| LAB-11 | Conflict editor hỗ trợ local/remote/custom | Android/iOS UI evidence |
| LAB-12 | Background worker không retry conflict liên tục | Scheduler test |
| LAB-13 | Account scope được bảo vệ | Negative authorization test |
| LAB-14 | Canonical ACK mới clear pending | State transition test |
| LAB-15 | Android và iOS cho cùng domain result | Cross-target contract tests |
| LAB-16 | Upgrade/rollback không mất outbox | Migration evidence |

### 18.1. GO / NO GO

**GO** khi:

- MRG-01..MRG-12 pass trên shared test target.
- SYNC-13..SYNC-18 pass với fake/contract/integration evidence.
- Server race chứng minh CAS và idempotency.
- Android và iOS đều dùng chung resolver.
- Outbox/conflict không mất qua process death/upgrade.
- Authorization/account isolation pass.
- Không còn lỗi làm mất dữ liệu hoặc âm thầm chọn winner ở field conflict.

**NO GO** nếu:

- Stale client có thể ghi đè canonical note.
- Candidate conflict được gửi tự động.
- Retry tạo duplicate mutation hoặc dùng cùng key cho payload khác.
- Pending/outbox bị xóa trước canonical ACK.
- Account khác có thể đọc/ghi note.
- Một nền tảng dùng policy khác.

**BLOCKED** nếu thiếu backend atomic API, target iOS chưa build/test, entitlement/storage chưa được xác minh hoặc không có evidence cần thiết. BLOCKED không được tính PASS.

## 19. Tài liệu tham khảo kỹ thuật

- [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html) — source sets, targets và chia sẻ code.
- [Kotlin Multiplatform project structure](https://kotlinlang.org/docs/multiplatform/multiplatform-discover-project.html) — tổ chức commonMain và target source sets.
- [Kotlin Coroutines and Flow](https://kotlinlang.org/docs/coroutines-flow.html) — coroutine, cancellation và stream.
- [Kotlin expect/actual](https://kotlinlang.org/docs/multiplatform-expect-actual.html) — platform-specific implementation.
- [Android WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — persistent background work.
- [Android app architecture](https://developer.android.com/topic/architecture) — UI/domain/data responsibilities.
- [Apple BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — iOS background scheduling constraints.
- [Apple Swift Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) — Task, async/await và actor isolation.

Các tài liệu này là điểm bắt đầu. Kiểm tra API theo Kotlin/KGP, Android SDK, Swift/Xcode và deployment target của dự án thực tế. Background scheduling do OS điều phối, không đảm bảo chạy chính xác thời điểm app yêu cầu.

## 20. Tổng kết

### 20.1. Luồng xử lý hoàn chỉnh

~~~mermaid
flowchart TD
    A["User edits note on Android or iOS"] --> B["Persist base + desired + edit/attempt IDs"]
    B --> C["Platform schedules sync"]
    C --> D["Server compare expected revision atomically"]
    D -->|ACK| E["Persist canonical snapshot; clear pending"]
    D -->|Conflict| F["Fetch canonical remote snapshot"]
    F --> G["commonMain three-way field merge"]
    G -->|No field conflicts| H["Persist rebased payload + new attempt ID"]
    H --> C
    G -->|Same-field conflict| I["Persist base/local/remote conflict"]
    I --> J["Native conflict editor"]
    J --> K["User selects or edits final content"]
    K --> L["Persist new attempt based on remote revision"]
    L --> C
~~~

### 20.2. Những điểm phải nhớ

1. Xung đột là hệ quả bình thường của offline editing, không phải lỗi hiếm có thể bỏ qua.
2. LWW chỉ phù hợp khi business semantics chấp nhận rõ ràng; timestamp client không phải bằng chứng thứ tự đáng tin.
3. Three-way merge cần base/local/remote; field độc lập có thể merge, cùng field khác giá trị phải giữ conflict.
4. Merge policy là logic nghiệp vụ dùng chung nên đặt trong commonMain; UI/storage/scheduler vẫn native.
5. Server compare-and-swap là bắt buộc để ngăn hai client cùng commit trên một revision.
6. Retry timeout giữ attempt ID; payload mới sau rebase/user resolution dùng attempt ID mới.
7. Outbox và conflict phải bền qua process death, logout/account switch và schema migration.
8. Chỉ canonical ACK mới cho phép đánh dấu synced và cleanup dữ liệu theo policy.
9. Android/iOS cần chạy cùng contract tests; server authorization luôn là authority.

### 20.3. Kết luận

Với ghi chú offline được chỉnh sửa từ hai native app, lựa chọn an toàn không phải luôn lấy bản có timestamp lớn hơn hoặc để request đến sau ghi đè request đến trước. Lab chọn optimistic concurrency ở server kết hợp three-way field merge trong Kotlin Multiplatform: thay đổi ở các field độc lập được hợp nhất tự động, còn hai giá trị khác nhau trên cùng field được lưu thành conflict để người dùng quyết định. Thiết kế này giữ base/local/remote, dùng revision để chống stale write, outbox và attempt ID để retry idempotent, đồng thời để Android và iOS sở hữu storage, UI và background scheduling. **Shared logic chỉ đáng tin khi cùng một input tạo cùng một quyết định trên cả hai nền tảng và không làm mất một chỉnh sửa chưa được xác nhận.**
