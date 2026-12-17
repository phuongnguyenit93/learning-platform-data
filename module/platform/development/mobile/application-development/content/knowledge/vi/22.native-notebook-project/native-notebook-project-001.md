# Thống nhất mã ghi chú, phiên bản và hành vi khi người dùng mở liên kết từ ngoài ứng dụng

> **Chương:** Sổ tay trên Android và iOS  
> **Phạm vi:** Thiết kế hợp đồng nhận diện ghi chú, phiên bản dữ liệu và điều hướng từ liên kết ngoài cho **cùng một sản phẩm sổ tay native** trên Android và iOS. Liên hệ API/backend, Room/SwiftData hoặc Core Data, vòng đời ứng dụng, quyền truy cập, dữ liệu ngoại tuyến, tác vụ nền, kiểm thử và khả năng mở rộng sang giải pháp đa nền tảng.

Một sổ tay có hai ứng dụng native chỉ thực sự là **một sản phẩm** nếu người dùng có thể tạo ghi chú trên Android, nhận liên kết qua email hoặc tin nhắn, rồi mở đúng ghi chú đó trên iPhone — kể cả khi nội dung đã được sửa, thiết bị đang ngoại tuyến, app bị hệ điều hành kết thúc hoặc người dùng đang đăng nhập tài khoản khác.

Ba loại sai lệch rất dễ xảy ra:

1. **Sai mã ghi chú:** Android coi ID là một số tự tăng trong SQLite, iOS dùng một UUID mới cho cùng ghi chú; liên kết mở hai bản khác nhau hoặc không tìm thấy ghi chú.
2. **Sai phiên bản:** Android giữ revision 7, iOS đã gửi revision 8; một thao tác lưu từ Android vô tình ghi đè nội dung mới.
3. **Sai luồng mở liên kết:** khi nhấn URL từ trình duyệt, notification hoặc ứng dụng khác, app hiển thị ghi chú trước khi xác minh quyền, mở thêm hai màn hình trùng nhau, hoặc đánh mất đích điều hướng trong lúc đang đăng nhập.

Bài này giải quyết **cả ba bằng một hợp đồng xuyên nền tảng**, thay vì chỉ thêm một hàm xử lý URL ở mỗi app. Các ví dụ dùng **Sổ Tay** như dự án minh họa: ứng dụng Android viết bằng Kotlin/Jetpack Compose, iOS viết bằng Swift/SwiftUI hoặc UIKit, backend HTTP có phân quyền và lưu trữ ngoại tuyến. Dữ liệu, account, domain và ID trong ví dụ đều giả; không có Practice Context bổ sung từ Prime.

## Mục tiêu học tập

Sau bài, người học có thể:

- Thiết kế một **noteId ổn định, không mang dữ liệu cá nhân** và phân biệt nó với local row ID, UI slug, notebookId và idempotency key.
- Thống nhất **mô hình ghi chú**, contract tạo/sửa/xóa, định dạng JSON và xử lý identity mapping giữa Android/iOS/backend.
- Phân biệt **note revision, ETag, schemaVersion, link format version và app version**.
- Giải quyết xung đột khi nhiều thiết bị sửa cùng ghi chú bằng **optimistic concurrency**, không mặc định “last write wins” trên dữ liệu quan trọng.
- Thiết kế **canonical HTTPS link** mở được từ ngoài ứng dụng nhưng **không tự cấp quyền** cho người cầm URL.
- Tích hợp **Android App Links** và **iOS Universal Links** theo nguyên tắc xác minh domain, xử lý cold start/warm start/multi-window và fallback web.
- Xây **đường điều hướng có trạng thái**: nhận URL → chuẩn hóa/kiểm tra → chờ restore/login → xác minh quyền → tải dữ liệu → hiển thị đúng note.
- Xử lý **offline, note bị xóa/di chuyển, revision cũ, account switch, click lặp, lời mời chia sẻ** và worker đồng bộ không làm lộ dữ liệu.
- Xây test contract và end-to-end xuyên hai OS với **barrier/fake clock, server fixture, Android instrumentation, XCTest/XCUITest** và bằng chứng thực tế.

## 1. Hợp đồng sản phẩm xuyên Android, iOS và backend

### 1.1. Vì sao không thể chỉ đồng bộ giao diện?

Hai app có thể dùng cùng thiết kế nút **Lưu**, nhưng vẫn khác biệt quan trọng:

| Câu hỏi | Nếu mỗi nền tảng tự quyết | Hợp đồng chung cần có |
| --- | --- | --- |
| Một note được nhận diện thế nào? | Android SQLite rowId=42, iOS UUID khác. | Một **server/global noteId** ổn định, tách khỏi ID database. |
| Note mới offline có ID gì? | Mỗi app tạo format tùy ý. | Local draft ID rõ; quy tắc map tới canonical ID sau sync. |
| “Mới nhất” nghĩa là gì? | Dựa vào đồng hồ thiết bị hoặc số lần nhấn Lưu. | Revision/ETag do backend điều phối; quy tắc conflict. |
| Liên kết note có cấu trúc gì? | Android dùng custom scheme, iOS dùng HTTPS khác. | **Một URL HTTPS canonical** và parser/schema đã thống nhất. |
| Ai có quyền mở note? | App tin URL hoặc local cache. | API xác minh principal/tenant/note permission. |
| App chưa đăng nhập làm gì? | Một app mất link; app kia hiển thị lỗi. | Pending destination có scope, login rồi kiểm tra lại. |
| Note bị xóa/di chuyển? | Mỗi app cho kết quả khác. | Contract 404/403/410/moved và UX nhất quán. |
| App đang offline? | Một app mở cache bất kể ai đăng nhập. | Offline access policy và bản sao thuộc đúng account. |

**Điều thống nhất là ngữ nghĩa**, không phải bắt buộc Android và iOS có code UI giống hệt. Lifecycle, hệ thống liên kết, secure storage và điều hướng native khác nhau, nhưng ý nghĩa của noteId, revision và quyền mở note phải tương thích.

### 1.2. Mô hình minh họa cố định trong bài

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Sản phẩm | **Sổ Tay** — ghi chú văn bản/ảnh, có offline drafts và đồng bộ. |
| Tài khoản thử | **A** (có quyền với ghi chú) và **B** (ban đầu không có quyền). |
| Sổ tay | **NB-1**, thuộc workspace **W-1**. |
| Ghi chú hiển thị | **N-001**, nhãn cho người đọc, không phải khóa định danh tin cậy. |
| Canonical noteId | **8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230** (UUID mẫu). |
| Local draft ID | **local-47** trên Android trước khi tạo được bản ghi server. |
| Server revision ban đầu | **7**; sau một lần cập nhật hợp lệ thành **8**. |
| Canonical link | **https://notes.example/n/8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230**. |
| Link version | **v1** — hình dạng đường dẫn và tham số, không phải revision 7/8. |
| Thiết bị | **D-A** Android; **D-I** iOS; đôi khi thêm iPad scene thứ hai. |

**notes.example là domain dành cho minh họa**, không phải địa chỉ triển khai đã được đăng ký hoặc xác minh App Links/Universal Links. Mọi test HTTP thật phải dùng một domain/host test mà nhóm sở hữu và cấu hình association hợp lệ.

### 1.3. Bất biến sản phẩm phải giữ

1. **ID1 — Cùng note:** với cùng canonical noteId, Android/iOS/backend chỉ cùng một tài nguyên đã được phân quyền, không tự tạo bản thứ hai vì nhận link hai lần.
2. **ID2 — Không tái sử dụng ID:** một note bị xóa không làm noteId được cấp cho note mới khác; link cũ không âm thầm mở sai note.
3. **V1 — Không ghi đè thay đổi mới hơn:** request cập nhật dựa trên revision cũ phải bị phát hiện conflict theo contract.
4. **V2 — Không nhầm version:** schemaVersion/appVersion/linkVersion không bị dùng để kết luận nội dung note mới hay cũ.
5. **L1 — URL là định tuyến, không phải quyền:** việc mở HTTPS link chỉ xác định đích mong muốn; server phải xác minh quyền.
6. **L2 — Không hiện chéo tài khoản:** link của A không làm nội dung của A xuất hiện trong phiên B chỉ vì có cache.
7. **L3 — Không mất đích khi khôi phục:** cold start/login/restore có thể tiếp tục tới note khi session và quyền hợp lệ, nhưng không giữ secret ở navigation state.
8. **L4 — Không mở trùng từ cùng sự kiện:** app xử lý callback/intent đúng nghĩa, không tạo chuỗi màn hình trùng vô hạn.
9. **O1 — Offline đúng giới hạn:** app chỉ mở bản đã cache cho account có quyền offline theo chính sách, ghi rõ nội dung có thể cũ.
10. **S1 — Không lộ bí mật:** note body, token, private share link và attachment không bị đưa vào log/analytics thông thường.

### 1.4. Sơ đồ đường dữ liệu

~~~mermaid
flowchart LR
    EXTERNAL["Browser / email / QR / app khác"] --> LINK["HTTPS canonical link"]
    LINK --> ANDROID["Android App Links"]
    LINK --> IOS["iOS Universal Links"]
    ANDROID --> ROUTER["Validated Destination"]
    IOS --> ROUTER
    ROUTER --> AUTH["Account/Session Coordinator"]
    AUTH --> REPO["Account-scoped Note Repository"]
    REPO --> LOCAL["Room / SwiftData / local files"]
    REPO --> API["Authenticated Note API"]
    API --> DB["Server noteId + revision + ACL"]
    API --> REPO
    REPO --> UI["Native Note Detail Screen"]
~~~

Tầng router **không tự quyết định note có được xem không**. Nó chỉ nhận biết một yêu cầu điều hướng hợp lệ về **hình dạng**. Account/session coordinator chọn scope đã xác minh; repository/backend trả về note có quyền; UI trình bày dữ liệu trong đúng scope.

## 2. Chọn một mã ghi chú ổn định

### 2.1. Phân biệt ba loại định danh

| Loại | Ví dụ | Vòng đời và vai trò |
| --- | --- | --- |
| **Canonical noteId** | UUID mẫu ở mục 1.2. | Khóa duy nhất trong hệ thống, dùng ở API, link và đồng bộ. Không đổi khi sửa tiêu đề. |
| **Local database primary key** | Room row 42, Core Data object ID. | Tối ưu local persistence; không được gửi ra làm link toàn cục. |
| **User-visible code/slug** | N-001 hoặc “ghi-chu-hop”. | Dễ nhớ/tìm kiếm; có thể đổi, trùng scope hoặc chứa dữ liệu nhạy cảm. |

Không sử dụng **auto-increment integer từ Room** làm ID toàn cục: thiết bị Android D-A và iOS D-I đều có thể có row 42 nhưng là hai tài nguyên khác nhau. Ngược lại, một ID toàn cục nên được server **xác định hoặc chấp nhận một cách có kiểm tra**, không tin mọi UUID do client đưa vào mà bỏ qua quyền.

### 2.2. UUID, ULID và mã do server sinh

Có nhiều phương án hợp lệ:

- **UUID v4 ngẫu nhiên:** tương đối dễ sinh độc lập ở client; xác suất trùng rất thấp nếu dùng nguồn ngẫu nhiên phù hợp. URL có thể dài.
- **UUID v7/time-ordered UUID hoặc ULID:** có tính chất sắp xếp theo thời gian ở một số cấu trúc, nhưng cần dùng thư viện/định dạng nhất quán và đánh giá việc bộc lộ thời gian tạo.
- **Opaque ID do server sinh:** server kiểm soát tính duy nhất và quy tắc phát hành; offline draft cần một local ID riêng tới khi tạo trên server.
- **Composite key accountId+noteId:** có thể phù hợp nội bộ, nhưng **đừng gắn email/tên tài khoản vào URL**; nếu noteId đã toàn cục, tenant/account vẫn cần để phân quyền chứ không nhất thiết là thành phần URL.

Không chọn ID dựa trên **title, email, timestamp giây hoặc số đếm chỉ trong process** nếu yêu cầu tạo offline và đồng bộ nhiều thiết bị. **Không đặt ID là quyền truy cập**: UUID khó đoán không thay authorization.

### 2.3. Quy tắc chuẩn hóa và tính duy nhất

Contract cần nêu:

1. Định dạng canonical được chấp nhận: ví dụ **UUID lowercase có dấu gạch nối**, 36 ký tự, hoặc một opaque ID do server định nghĩa.
2. ID bất biến sau khi note đã được tạo trên server; sửa title/notebook không đổi noteId trừ khi có nghiệp vụ chuyển/bản sao với ID mới rõ ràng.
3. Một noteId không bị tái sử dụng cho tài nguyên khác sau xóa.
4. Client kiểm tra **cú pháp, độ dài, ký tự** trước khi route, server vẫn kiểm tra owner và quyền.
5. API và database có **unique constraint** bảo vệ tính duy nhất theo miền định danh.
6. Mỗi response liên quan note trả về **noteId cùng semantic**, không lấy cột rowId local để điền vào link.

**Canonical lowercase là quyết định API minh họa.** Nếu hệ thống dùng opaque case-sensitive ID, không tự lowercase vì có thể đổi danh tính tài nguyên. Chỉ chuẩn hóa theo hợp đồng được công bố.

### 2.4. Note mới khi chưa có mạng

Có hai chiến lược:

**A. Client tạo canonical ID trước khi sync**

~~~text
T0: Android tạo noteId=UUID-v4 và ghi Room.
T1: User sửa offline, outbox giữ noteId đó.
T2: Server nhận create với idempotency key, kiểm tra ID, scope.
T3: iOS nhận cùng noteId từ API.
~~~

Ưu điểm: noteId ổn định ngay từ khi tạo, hỗ trợ link local (nhưng **link public chỉ hữu ích sau khi server đã nhận note và quyền được thiết lập**). Cần server chống tạo trùng/đánh cắp ID và có contract rõ khi collision/conflict.

**B. Server cấp canonical ID sau sync**

~~~text
T0: Android ghi localDraftId=local-47.
T1: Offline, chưa có canonical server ID.
T2: Khi online, gửi create với idempotencyKey K-47.
T3: Server trả noteId=UUID mẫu, revision=1.
T4: Repository lưu mapping local-47 -> UUID mẫu.
T5: Chỉ tạo share link từ canonical ID đã được xác nhận.
~~~

Ưu điểm: server kiểm soát phát hành; nhược điểm: UI và storage phải quản lý mapping. **Không tạo deep link công khai chứa local-47** vì ID đó chỉ có nghĩa trên một cài đặt.

### 2.5. Local mapping phải bền và nguyên tử

Trong chiến lược B, một transaction repository nên đảm bảo:

- Ghi mapping **localDraftId ↔ canonical noteId**.
- Cập nhật các attachment/outbox references về cùng một danh tính logic.
- Không tạo note thứ hai khi response create bị mất nhưng server đã commit.
- Không đổi local ID trong những đường UI đang sửa mà không có migration state.
- Khôi phục mapping sau process death/restore backup hoặc đối chiếu idempotency với server.

**Idempotency key** nhận diện một ý định create, **khác với noteId** và khác với network attempt ID. Nếu server commit nhưng response timeout, retry cùng idempotency key, không sinh noteId mới để thử lại.

## 3. Hợp đồng dữ liệu cho ghi chú

### 3.1. Một schema chung, hai lớp trình bày native

Ví dụ JSON response minh họa:

~~~json
{
  "id": "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230",
  "notebookId": "NB-1",
  "workspaceId": "W-1",
  "title": "Kế hoạch kiểm tra thiết bị",
  "body": "Nội dung thử nghiệm, không chứa thông tin thật.",
  "revision": 7,
  "schemaVersion": 2,
  "updatedAt": "2026-08-05T10:15:30Z",
  "deletedAt": null,
  "attachments": []
}
~~~

Điều quan trọng là **ý nghĩa của từng trường**, không phải Android phải dùng cùng tên property trong Kotlin và iOS trong Swift. JSON fields nên được versioning và định nghĩa rõ nullability, giới hạn kích thước, timezone, encoding và dữ liệu HTML/Markdown.

### 3.2. Contract bất biến cho note

| Field | Định nghĩa đề xuất | Lưu ý |
| --- | --- | --- |
| **id** | Canonical opaque noteId, bất biến. | Không chứa tên người dùng/tên note, không tái sử dụng. |
| **workspaceId/notebookId** | Quan hệ phân vùng và tổ chức ghi chú. | Server xác minh membership và quyền trên từng note. |
| **title/body** | Nội dung nghiệp vụ. | Cần kiểm tra giới hạn, encoding, xử lý nội dung nguy hiểm. |
| **revision** | Phiên bản thay đổi do server kiểm soát theo note. | Phục vụ optimistic concurrency; không dùng đồng hồ client làm nguồn duy nhất. |
| **schemaVersion** | Phiên bản định dạng payload được client/server hỗ trợ. | Không đồng nghĩa nội dung mới hơn. |
| **updatedAt** | Thời gian server xác nhận cập nhật theo contract. | Hữu ích hiển thị/sắp xếp, không thay thế revision. |
| **deletedAt** | Metadata về trạng thái xóa/tombstone nếu có. | Quyền, retention và undo do server quyết định. |
| **attachments** | ID/file metadata được liên kết với note. | Download có thể cần auth, URL ký số có expiry, không coi có link là có quyền. |

Không đặt **access token, refresh token hoặc secret share key** trong JSON note như thuộc tính phải cache/backup theo cùng record. Tách dữ liệu xác thực và chia sẻ khỏi nội dung nghiệp vụ.

### 3.3. Kotlin DTO và domain model

~~~kotlin
@Serializable
data class NoteDto(
    val id: String,
    val notebookId: String,
    val workspaceId: String,
    val title: String,
    val body: String,
    val revision: Long,
    val schemaVersion: Int,
    val updatedAt: String,
    val deletedAt: String? = null
)

@JvmInline
value class NoteId(val value: String)

data class NoteSummary(
    val id: NoteId,
    val title: String,
    val revision: Long
)
~~~

Ví dụ giả định **kotlinx.serialization** và imports tương ứng. **NoteId** là type wrapper, nhưng **chưa xác minh UUID**: repository/network boundary cần parse/validate theo contract, và không tạo NoteId trực tiếp từ một URL tùy ý mà bỏ kiểm tra.

### 3.4. Swift Codable và domain model

~~~swift
import Foundation

struct NoteDTO: Codable, Sendable {
    let id: UUID
    let notebookId: String
    let workspaceId: String
    let title: String
    let body: String
    let revision: Int64
    let schemaVersion: Int
    let updatedAt: Date
    let deletedAt: Date?
}

struct NoteSummary: Sendable, Identifiable {
    let id: UUID
    let title: String
    let revision: Int64
}
~~~

Với JSON ISO 8601, **JSONDecoder.dateDecodingStrategy** phải được cấu hình tương thích, kể cả fractional seconds nếu server phát các dạng khác nhau. Swift UUID decoding đòi ID ở định dạng UUID mà Foundation hỗ trợ; nếu backend dùng opaque ID không phải UUID, dùng String wrapper và validator riêng. **Không tự chọn UUID trên iOS nếu API dùng loại ID khác**.

### 3.5. Không để tên hiển thị làm khóa

Hai note có thể cùng title **“Việc cần làm”** và một note có thể đổi title nhiều lần. URL phải dựa trên noteId bất biến; **N-001** chỉ là nhãn giao diện. Đối với link chia sẻ, tránh đặt title hoặc body trong query để không lộ nội dung vào browser history, log server hoặc ứng dụng nhắn tin.

## 4. Phân biệt các loại phiên bản

### 4.1. Không phải version nào cũng thuộc về nội dung

| Loại | Ví dụ | Thay đổi khi nào? | Có dùng chống ghi đè không? |
| --- | --- | --- | --- |
| **Note revision** | 7 → 8 | Server xác nhận một mutation theo chính sách. | **Có**, theo optimistic concurrency. |
| **ETag** | "note-r7" → "note-r8" | Server cung cấp validator cho representation theo HTTP contract. | **Có** nếu dùng If-Match đúng cách. |
| **Payload schemaVersion** | 2 → 3 | API/format dữ liệu thay đổi. | **Không trực tiếp**. |
| **Local database schema version** | Room 5 → 6; SwiftData model v1 → v2 | Migration storage trên thiết bị. | **Không**. |
| **Link format version** | /n/{id} v1 → /notes/{id} v2 | Thay đổi routing/URL contract. | **Không**. |
| **App release version** | Android 2.4.0; iOS 2.4.1 | Phát hành ứng dụng. | **Không**. |
| **Sync cursor / checkpoint** | cursor opaque | Server cấp vị trí trong change feed. | **Không đồng nghĩa** revision một note. |

Ví dụ **Android app 2.1** có thể đọc note ở **revision 18** với **schemaVersion 2**, còn iOS app 2.3 đọc cùng note ở revision 18. Không có mâu thuẫn vì mỗi con số thuộc một miền ý nghĩa khác nhau.

### 4.2. Revision do server kiểm soát

Với optimistic concurrency, client đọc note revision 7. Khi người dùng bấm lưu, client gửi **expectedRevision=7** hoặc **If-Match ETag nhận từ server**. Backend áp điều kiện tại transaction:

~~~mermaid
sequenceDiagram
    participant A as Android
    participant S as Note API
    participant I as iOS
    A->>S: GET note
    S-->>A: revision=7, ETag="note-r7"
    I->>S: GET note
    S-->>I: revision=7, ETag="note-r7"
    I->>S: PATCH If-Match: "note-r7"
    S-->>I: 200, revision=8, ETag="note-r8"
    A->>S: PATCH If-Match: "note-r7"
    S-->>A: 412 Precondition Failed
    A->>S: GET note/reconcile conflict
    S-->>A: revision=8
~~~

**Không suy “request 2 gửi trước nên được ghi sau” dựa vào đồng hồ/packet timing**. Backend phải kiểm tra điều kiện version tại nơi commit. Dạng ETag trên chỉ là chuỗi giả minh họa; **ETag thực là validator opaque**, client không nên phân tích "note-r7" thành 7 rồi tự suy ra quy tắc tăng.

### 4.3. ETag và HTTP conditional requests

Một contract phổ biến:

~~~http
GET /v1/notes/8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230 HTTP/1.1
Authorization: Bearer TEST_TOKEN_ONLY
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "note-r7"
Cache-Control: private, no-store
~~~

Sau khi edit:

~~~http
PATCH /v1/notes/8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230 HTTP/1.1
Authorization: Bearer TEST_TOKEN_ONLY
Content-Type: application/json
If-Match: "note-r7"

{"title":"Tiêu đề cập nhật"}
~~~

Server có thể trả:

- **200 OK** hoặc **204 No Content** khi cập nhật hợp lệ (với ETag mới theo contract).
- **412 Precondition Failed** khi điều kiện If-Match không khớp.
- **428 Precondition Required** nếu hệ thống bắt buộc client gửi điều kiện mà request thiếu.
- **401/403** khi chưa xác thực/không được phép.
- **404** khi note không tồn tại hoặc server che sự tồn tại theo chính sách.

Các đoạn **TEST_TOKEN_ONLY** là placeholder giả, không gửi đến API thật. **Cache-Control: private, no-store** là chính sách minh họa cho note nhạy cảm; sản phẩm có thể lựa chọn cache được bảo vệ khác, nhưng phải đánh giá ETag, quyền và HTTP cache semantics theo RFC. **ETag strong/weak** có quy tắc so khớp HTTP riêng: If-Match sử dụng **strong comparison**; không tùy tiện dùng weak ETag làm precondition ghi.

### 4.4. Version của một bản nháp chưa sync

Đừng tăng **server revision** trong khi người dùng gõ offline rồi giả vờ đã có revision 8 từ server. Có thể tách:

~~~text
serverRevision = 7       // bản đã được server xác nhận
localEditSequence = 3    // số lần local commit kể từ base
syncState = DIRTY
expectedServerRevision = 7
~~~

Khi một edit được server nhận, nó trả revision mới. Nếu server đã ở revision 8 vì iOS sửa trước, Android phải đi vào **CONFLICT** thay vì tự đẩy localEditSequence=3 như revision 10.

### 4.5. SchemaVersion là hợp đồng tương thích

Với JSON payload, cần mô tả:

- Trường bắt buộc/mặc định, nullable và giới hạn dữ liệu.
- Cách client cũ bỏ qua trường mới hoặc báo **UPDATE_REQUIRED** khi không hiểu dữ liệu thiết yếu.
- Cách server hỗ trợ endpoint/version khác khi cần breaking change.
- Cách migration local giữ noteId và revision không bị tạo lại.
- Cách parser xử lý **unknown enum** mà không nhầm với trạng thái đã xóa hoặc không có quyền.

**Không tăng note revision chỉ vì app nâng schema cục bộ**, trừ khi backend thực sự commit một mutation tương ứng theo quy tắc đã định.

### 4.6. Khi nào cần lịch sử phiên bản?

Revision của note chỉ giúp **phát hiện stale write**, không tự cho người dùng xem mọi bản cũ. Nếu cần “Mở phiên bản lúc 09:00”, backend phải có **note history/version storage**, quyền đọc lịch sử, retention và API rõ ràng. Một link kiểu **?rev=7** chỉ có ý nghĩa nếu sản phẩm thực sự hỗ trợ xem snapshot revision 7.

Không thêm tham số rev vào URL rồi âm thầm yêu cầu app tải dữ liệu hiện tại nhưng gắn nhãn “phiên bản cũ”. Điều này gây sai lệch cả nội dung lẫn audit.

## 5. API contract cho tạo, sửa, xóa và tải ghi chú

### 5.1. Bảng endpoint tối thiểu

| Hành động | Endpoint giả định | Ràng buộc |
| --- | --- | --- |
| **Đọc note** | GET /v1/notes/{noteId} | Server kiểm tra note-level và workspace permission. |
| **Tạo note** | POST /v1/notes | Trả canonical ID, revision đầu và hỗ trợ idempotency. |
| **Sửa note** | PATCH /v1/notes/{noteId} | Bắt buộc expected revision/If-Match. |
| **Xóa note** | DELETE /v1/notes/{noteId} | Phân quyền và precondition, không tái sử dụng noteId. |
| **Lấy thay đổi** | GET /v1/notes/changes?cursor=... | Cursor opaque, scope theo account/workspace. |
| **Lấy quyền/share metadata** | GET /v1/notes/{noteId}/access | Không trao quyền chỉ vì có URL. |
| **Lịch sử (nếu có)** | GET /v1/notes/{noteId}/revisions/{revision} | Quyền và retention của lịch sử, không mặc định có. |

Một số sản phẩm chỉ cần GET/POST/PATCH và **không có API lịch sử**. Không tự thêm endpoint revision trong app khi backend chưa triển khai. Nếu note di chuyển notebook/workspace, hãy định nghĩa rõ **noteId giữ hay đổi**, quyền và canonical link sau chuyển.

### 5.2. Mutation chỉ thành công sau server ACK hợp lệ

Ví dụ contract cập nhật:

~~~json
{
  "noteId": "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230",
  "expectedRevision": 7,
  "operationId": "4c0c615c-8ca6-42a4-8f15-1709bb93dd19",
  "changes": {
    "title": "Kế hoạch kiểm tra thiết bị — cập nhật"
  }
}
~~~

Backend cần kiểm tra:

1. Credential và quyền EDIT trên note/workspace.
2. **noteId** có đúng tài nguyên được phép, không chỉ workspaceId do client gửi.
3. **expectedRevision** khớp revision hiện tại tại điểm commit.
4. **operationId/idempotency key** có được dùng lại hợp lệ cho cùng ý định ghi không.
5. Dữ liệu nhập đạt schema/size/encoding validation.
6. Transaction trả **noteId + serverRevision + ETag/ACK** nhất quán.

Không cho phép một request thiếu If-Match mặc định ghi đè mọi dữ liệu, nếu sản phẩm đã chọn optimistic concurrency bắt buộc.

### 5.3. Trạng thái xóa và tombstone

Một note có thể:

- **Active:** đọc/sửa nếu có quyền.
- **Soft-deleted:** có tombstone, có thể phục hồi trong thời hạn theo policy.
- **Permanently removed:** không có nội dung có thể trả lại, nhưng noteId không tái sử dụng.
- **Moved:** thay notebook/workspace, vẫn có thể giữ canonical noteId và kiểm tra quyền ở vị trí mới.

Đối với link cũ, server có thể trả **404, 410 Gone hoặc một error code nghiệp vụ đã thiết kế**, tùy chính sách che sự tồn tại. **Không mặc định 410 cho mọi người dùng**, vì mã này có thể làm lộ rằng một note từng tồn tại. Chỉ người có quyền cần biết xóa/khôi phục mới được nhận thông tin chi tiết.

### 5.4. Backend kiểm tra quyền trên mọi đường đọc

Một người dùng không có quyền có thể thử:

~~~text
GET /v1/notes/{noteId}
GET /v1/notes/{noteId}/attachments/{attachmentId}
GET /v1/notes/{noteId}/revisions/7
GET /v1/notes/{noteId}/export
~~~

**Mỗi route** phải kiểm tra account/tenant/workspace/note permission, không tin noteId do App Links hoặc Universal Links đã parse. Một người chia sẻ screenshot URL không đồng nghĩa cho người nhận quyền đọc note.

### 5.5. Retry, idempotency và lỗi mạng

Khi POST create gửi xong nhưng response bị mất, server có thể đã tạo note. Client không nên tự tạo một ID mới rồi POST lần nữa; dùng **cùng idempotency key** và kiểm tra result. Khi PATCH trả timeout, cũng chưa chắc server chưa commit: cần query lại note/operation status trước khi tạo mutation khác.

~~~text
Client base revision = 7
PATCH operation = O-123, If-Match "note-r7"
Server commit revision = 8
Network drops response
Client restores outbox and retries O-123
Server responds with prior result or equivalent idempotent outcome
Client now knows canonical noteId + revision 8
~~~

**Idempotency contract phải do backend triển khai**, bao gồm thời hạn lưu key và sự tương ứng với request payload; client đơn phương gắn một header không tạo được exactly-once effect.

## 6. Canonical link: một URL, nhiều cách mở

### 6.1. Mẫu HTTPS được đề xuất

~~~text
https://notes.example/n/8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230
~~~

URL này diễn đạt **ý định mở một note**, không nhúng tên, email, nội dung ghi chú, token hay vai trò. Android và iOS nên sinh **cùng một URL từ cùng canonical noteId**.

Ví dụ hàm tạo URL ở Kotlin:

~~~kotlin
fun canonicalNoteUrl(noteId: UUID): String =
    "https://notes.example/n/" + noteId.toString().lowercase()
~~~

Và ở Swift:

~~~swift
import Foundation

func canonicalNoteURL(noteID: UUID) -> URL? {
    let id = noteID.uuidString.lowercased()
    return URL(string: "https://notes.example/n/" + id)
}
~~~

**Ví dụ nhỏ minh họa format**: trong production, quản lý base URL qua cấu hình được ký/kiểm soát theo environment, tránh force unwrap và đảm bảo cả hai app dùng một canonical formatter đã test. Không trỏ production share link vào staging host hoặc dùng giá trị host nhận từ nội dung note không đáng tin.

### 6.2. URL không nên phụ thuộc phiên bản nội dung

Nếu người dùng chia sẻ note ở revision 7, người nhận mở link sau khi revision lên 8:

- Với **link thông thường**, app mở **bản hiện tại** mà người nhận được phép xem, có thể ghi rõ revision 8 nếu cần.
- Với **link lịch sử** đã được thiết kế, app mở snapshot được quyền xem; không mặc định tồn tại.
- Khi không có quyền, không tự mở bản cache chỉ vì URL chứa noteId.

Không tạo URL /n/{id}/r7 làm mặc định rồi khiến mọi link trở nên cũ ngay sau khi người dùng sửa nội dung.

### 6.3. Version hóa hình dạng link

Giả sử tương lai chuyển từ:

~~~text
v1: https://notes.example/n/{noteId}
v2: https://notes.example/notes/{noteId}
~~~

Giữ **một canonical format được công bố cho các link mới**, đồng thời có chiến lược xử lý v1:

- Web server có thể redirect hợp lệ đến canonical v2.
- App parser có thể nhận v1 và chuẩn hóa thành **Destination.Note(noteId)**.
- Android intent filters và Apple association files phải bao phủ những path còn được hỗ trợ.
- Link v1 không tự đổi noteId hoặc quyền.
- Phải test cả app cũ và app mới theo compatibility window đã cam kết.

**Link format version** là phiên bản route, không phải dữ liệu note hay phiên bản app.

### 6.4. Không nhét quyền truy cập vào query mặc định

Tránh:

~~~text
https://notes.example/n/{noteId}?access_token=...
https://notes.example/n/{noteId}?email=...
https://notes.example/n/{noteId}?body=...
~~~

URL có thể xuất hiện trong **browser history, server access logs, thiết bị nhận share, clipboard, screenshot, referrer, analytics và notification previews**. Với tính năng **“ai có liên kết đều xem được”**, cần một mô hình **share capability** riêng: phạm vi quyền tối thiểu, expiry, revocation, rate limit, khả năng copy/forward và handling token ở server/browser. Không coi việc noteId khó đoán là một share capability an toàn. Nếu buộc dùng capability link, thiết kế xử lý secret trên URL riêng và hạn chế rò rỉ theo security review.

### 6.5. Fallback web khi app không được cài

Một HTTPS link có thể mở trình duyệt khi app chưa cài hoặc liên kết chưa được verified. Web endpoint nên:

1. Xử lý URL có định dạng đúng và redirect/phân quyền phù hợp.
2. Không đưa private note body vào HTML metadata/preview cho người chưa xác thực.
3. Cung cấp login hoặc landing page an toàn, có thể dẫn tới store/app theo UX.
4. Giữ đường quay lại note sau khi người dùng đăng nhập **nhưng phải kiểm tra quyền lại**.
5. Tránh tạo một chuỗi redirect làm mất noteId hoặc đẩy token vào URL/log.

**Cài app từ store không bảo đảm mọi OS tự động tiếp tục deep link đã nhấn trước đó.** Deferred deep linking cần giải pháp/UX riêng, kiểm thử và đánh giá quyền riêng tư; không hứa hệ điều hành luôn giữ destination sau cài mới.

## 7. Android App Links: xác minh host và nhận URL

### 7.1. App Links khác custom scheme

Android có thể điều hướng từ URL HTTPS tới một ứng dụng nhờ intent filter. **Verified App Links** bổ sung cơ chế chứng minh domain liên kết với package/signing certificate của app thông qua file **Digital Asset Links** do chủ domain cung cấp.

**Custom URI scheme** như sotay://note/123 dễ có xung đột giữa ứng dụng cùng đăng ký scheme và không có ràng buộc domain như App Links. Với liên kết chia sẻ công khai, ưu tiên **HTTPS canonical URL đã verified**; custom scheme chỉ là lựa chọn riêng nếu có use case và security review rõ.

Để link đến đúng app trên thiết bị, cần đồng thời:

1. App đã đăng ký intent filter nhận scheme/host/path phù hợp.
2. Domain thực có file **assetlinks.json** hợp lệ.
3. Package name và **SHA-256 certificate fingerprint** chính xác với bản cài đặt.
4. Hệ điều hành hoàn tất bước verification theo phiên bản/chính sách; người dùng cũng có thể thay đổi lựa chọn mở link.
5. App parse URL và thực hiện auth/authorization nội bộ.

**Verified link chỉ xác minh quan hệ app–domain**, không chứng minh user có quyền với noteId trong URL.

### 7.2. AndroidManifest.xml

Ví dụ cấu hình Activity chứa router của Sổ Tay:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="notes.example"
            android:pathPrefix="/n/" />
    </intent-filter>
</activity>
~~~

**Mã cấu hình minh họa:** một Activity thường cũng có intent filter LAUNCHER riêng trong manifest; ở đây chỉ hiển thị phần App Links. Trong production, cần cấu hình host thật, build variants/signing đúng, các path v1/v2 được hỗ trợ và API tương ứng. **android:exported=true** làm Activity có thể được gọi từ bên ngoài, nên **mọi Intent phải được xem là untrusted input**, kể cả explicit intent không đi qua xác minh App Links.

Không thiết kế App Links yêu cầu permission bí mật chỉ hiện trong manifest rồi bỏ qua validation; hệ thống chỉ giao một **destination intent**, không cấp session hay quyền note.

### 7.3. Digital Asset Links trên domain

Chủ domain cần phục vụ qua HTTPS:

~~~text
https://notes.example/.well-known/assetlinks.json
~~~

Ví dụ nội dung:

~~~json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.sotay",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:DD:EE:FF:...:CERT_FINGERPRINT_PLACEHOLDER"
      ]
    }
  }
]
~~~

**Fingerprint trên chỉ là placeholder cố ý không hợp lệ**, phải thay bằng SHA-256 thực của certificate ký bản app cần xác minh. Nếu sản phẩm phát hành qua **Play App Signing**, có thể cần fingerprint của **app signing certificate**, không chỉ upload key của lập trình viên. Với staging/debug/release, cấu hình host/package/certificate cần được tách và kiểm thử; không trộn certificate test vào file production không cần thiết.

File association phải được phục vụ tại đúng đường dẫn với HTTPS hợp lệ, nội dung JSON và khả năng truy cập theo yêu cầu của Android. Không để một redirect/login page hoặc HTML response thay file rồi kỳ vọng verification tự thành công.

### 7.4. Cold start và onNewIntent

Android có thể giao URL qua **Intent khi tạo Activity**, hoặc qua **onNewIntent** khi Activity được tái sử dụng theo launch mode/flags. Một mẫu thu URL:

~~~kotlin
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        routeIncomingIntent(intent)
        setContent {
            SotayApp()
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        routeIncomingIntent(intent)
    }

    private fun routeIncomingIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_VIEW) return
        val data = intent.data ?: return
        destinationCoordinator.acceptUrl(data.toString())
    }
}
~~~

**Code khung**, giả định đã có destinationCoordinator có lifecycle/DI phù hợp, imports và SotayApp. Không khởi chạy request trong onCreate rồi tái khởi chạy ở composable theo cách gây hai lần mở màn hình. **onNewIntent không nhất thiết được gọi cho mọi link**: điều đó còn phụ thuộc launchMode, task và flags; cả onCreate và onNewIntent đều cần hỗ trợ. Nếu dùng Compose Navigation tự handle deep link, cần thống nhất **một đường tiêu thụ sự kiện** để tránh router và Navigation cùng push hai destination.

### 7.5. Intent có thể đến khi app đã mở hoặc đang có editor

Kịch bản:

~~~text
App đang chỉnh N-002, chưa lưu thay đổi.
Người dùng nhấn link N-001 từ email.
Android đưa Intent tới app đang chạy.
Router xác minh URL rồi đòi chuyển màn hình.
~~~

Đừng lập tức hủy form N-002. Một NavigationCoordinator nên xác định:

- Thay đổi N-002 đã **commit local** hay chỉ trong UI?
- Có cần hiển thị **“Lưu nháp / Hủy / Tiếp tục”**?
- Pending destination N-001 có được giữ trong lúc người dùng quyết định?
- Nếu nhấn link lần hai tới cùng note, có tạo back-stack lặp hoặc note editor trùng không?
- Nếu active account đã đổi, current editor có còn quyền và thuộc scope đúng không?

Nhận Intent là **sự kiện điều hướng**, không phải lệnh bỏ qua chính sách chống mất dữ liệu.

### 7.6. Kiểm tra verification đúng cách

Khi kiểm thử Android App Links, cần quan sát **kết quả domain verification thực** trên device/emulator phù hợp, không chỉ:

- Xác nhận Intent filter có trong manifest.
- Mở Activity được bằng explicit intent từ ADB.
- Thấy URL đôi khi mở app trên một phiên bản Android.

Các công cụ hệ thống như **App Links verification state/DomainVerificationManager** và lệnh ADB được hỗ trợ theo phiên bản OS có thể giúp chẩn đoán. **Không dùng adb am start với explicit component để tuyên bố domain đã verified**: explicit Intent bỏ qua một phần cơ chế chọn ứng dụng. Test thêm người dùng tắt quyền “Open supported links”, nhiều app đủ điều kiện và browser fallback.

## 8. iOS Universal Links: domain association và scene lifecycle

### 8.1. Universal Links cần hai phía

Trên iOS/iPadOS, **Universal Links** liên kết domain HTTPS với app qua:

1. **Associated Domains entitlement** trong app, ví dụ applinks:notes.example.
2. File **apple-app-site-association** do domain phục vụ, nêu app IDs và path/components được hỗ trợ.
3. Team ID + bundle ID khớp chính xác với bản app ký/cài.
4. Hệ thống tiếp nhận link theo ngữ cảnh; người dùng có thể chọn ở lại Safari hoặc thay đổi ưu tiên.
5. App nhận và kiểm tra URL, sau đó tự xác minh phiên/quyền.

Không có guarantee mọi thao tác chạm URL trong Safari đều luôn mở app: ngữ cảnh click, domain hiện tại, hành vi user, cài đặt và cache association có thể làm URL ở lại trình duyệt. **Universal Link không phải một cơ chế authorization**.

### 8.2. Associated Domains capability

Trong signing/capabilities của target iOS:

~~~text
applinks:notes.example
~~~

Thay host giả bằng host thực; kiểm tra đúng **Team ID, Bundle Identifier, entitlements** cho Debug/Staging/Release. Nếu app hỗ trợ nhiều app/bundle với cùng domain, file association cần chọn rõ paths và ưu tiên phù hợp, tránh app thử nghiệm chiếm link của production.

### 8.3. Apple App Site Association (AASA)

Domain có thể phục vụ file **không có đuôi .json** tại:

~~~text
https://notes.example/.well-known/apple-app-site-association
~~~

Ví dụ cấu trúc AASA hiện đại:

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": ["TEAMID1234.com.example.sotay"],
        "components": [
          {
            "/": "/n/*",
            "comment": "Canonical note links"
          }
        ]
      }
    ]
  }
}
~~~

**TEAMID1234.com.example.sotay là placeholder**, chưa phải app thật. Apple có các dạng schema tương thích theo phiên bản, ví dụ **appID/paths** ở cấu hình cũ; cần dùng cấu trúc mà thiết bị/OS mục tiêu hỗ trợ, và đối chiếu nội dung/đường dẫn/content type/HTTPS với tài liệu hiện hành. Đừng đưa nội dung HTML, một trang đăng nhập hoặc redirect không được hỗ trợ thay cho AASA hợp lệ.

### 8.4. SwiftUI: nhận URL và NSUserActivity

Ví dụ UI chủ yếu minh họa **chuyển URL sang coordinator**, không tự mở note trong handler:

~~~swift
import SwiftUI
import Foundation

struct SotayRoot: View {
    let onExternalURL: (URL) -> Void

    var body: some View {
        RootNavigationContent()
            .onOpenURL { url in
                onExternalURL(url)
            }
            .onContinueUserActivity(
                NSUserActivityTypeBrowsingWeb
            ) { activity in
                guard let url = activity.webpageURL else { return }
                onExternalURL(url)
            }
    }
}
~~~

**Ví dụ giả định RootNavigationContent đã được định nghĩa**, Xcode target có Associated Domains và SwiftUI lifecycle phù hợp. Tùy integration/OS, Universal Links được chuyển qua URL/openURL hoặc **NSUserActivity continuation**. Nếu cùng một sự kiện đi qua nhiều callback trong kiến trúc thực, coordinator phải **idempotent theo event**, không tạo hai note screens. Không tự cho rằng onOpenURL sẽ nhận **mọi** Universal Link trong mọi cách tổ chức app/scene.

### 8.5. UIKit và nhiều scene

Với UIKit/UIScene-based app, các entrypoints liên quan có thể gồm:

- **scene(_:willConnectTo:options:)** — lấy pending connectionOptions khi tạo scene.
- **scene(_:continue:)** — nhận NSUserActivity, thường dùng cho Universal Links trong scene đang hoạt động.
- **scene(_:openURLContexts:)** — nhận URL contexts cho loại URL thích hợp.
- **application(_:continue:restorationHandler:)** — có vai trò trong cấu hình lifecycle không dùng scenes hoặc các đường tương ứng.

Một UIKit app không nên chỉ implement một callback cho cold start mà bỏ qua scene đang tồn tại. Cũng không nên tự động push cùng note trong app delegate và scene delegate nếu cả hai được nối tới cùng router.

**iPad có thể có nhiều scene**: cần xác định link tạo scene mới hay mở trong scene hiện tại theo policy. Nếu session toàn app đổi account, tất cả scene chứa dữ liệu bảo vệ phải được re-scope/invalidate. Nếu mỗi scene dùng workspace riêng, coordinator phải có scene identity rõ.

### 8.6. Universal Links và hành vi của Safari

Một vài trường hợp đáng thử:

- Nhấn link từ Mail/Notes/Messages hoặc một ứng dụng thứ ba.
- Nhấn link từ Safari đang ở một trang cùng domain hoặc khác domain.
- App vừa được cài xong, association có thể chưa sẵn sàng.
- Người dùng đã chọn mở web thay vì app trong ngữ cảnh hỗ trợ.
- App chưa cài, app tắt hoặc server association gặp lỗi.
- Liên kết đi qua dịch vụ rút gọn URL hoặc redirect trung gian.

Không kiểm tra chỉ bằng việc gõ một URL vào Safari address bar rồi suy ra “Universal Links lỗi”; hành vi **nhập URL trực tiếp** có thể khác **nhấn một liên kết**. Dùng các nguồn click tương ứng với trải nghiệm thật và ghi lại điều kiện kiểm thử.

## 9. Bộ phân tích URL chung: coi mọi link là dữ liệu không tin cậy

### 9.1. Destination là đối tượng miền, không phải chuỗi URL tự do

Nên chuyển một link đã kiểm tra cú pháp thành cấu trúc rõ:

~~~text
ExternalDestination:
  type = NOTE_DETAIL
  noteId = 8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230
  source = EXTERNAL_LINK
  linkFormat = V1
~~~

**Không bao gồm accountId, role, token hoặc note body** chỉ vì chúng có mặt trong URL. Một event có thể mang thêm **eventId/receivedAt** để deduplicate và telemetry, nhưng không dùng các giá trị này để nâng quyền. Vùng lưu pending destination nên nhỏ và có hạn đời.

### 9.2. Những kiểm tra cấu trúc bắt buộc

Với hợp đồng v1 chỉ hỗ trợ **https://notes.example/n/{UUID}**, parser cần:

1. Scheme **https** và host **notes.example**, không nhận http hoặc lookalike.
2. Không có username/password, port ngoài hợp đồng hoặc fragment không hỗ trợ.
3. Path có đúng **hai segment n + canonical UUID**; không cho path tùy ý.
4. Không cho thêm segment, **dot segments**, encoded slash hoặc path traversal.
5. Không nhận query ngoài allowlist; ví dụ đầu tiên **không hỗ trợ bất kỳ query** nào.
6. ID đúng độ dài/format, không decode/normalize theo cách làm biến đổi danh tính.
7. Giới hạn độ dài toàn URL, xử lý malformed encoding mà không crash.
8. Sau parse, **vẫn cần session + resource authorization tại server**.

Không chỉ dùng điều kiện chuỗi chứa notes.example: chuỗi **notes.example.evil.test** hoặc query chứa host đó có thể vượt kiểm tra sơ sài.

### 9.3. Kotlin parser sử dụng android.net.Uri

~~~kotlin
import android.net.Uri
import java.util.UUID

sealed interface LinkParseResult {
    data class OpenNote(val id: UUID) : LinkParseResult
    data object Unsupported : LinkParseResult
}

private val canonicalUuidPattern = Regex(
    "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-" +
    "[0-9a-f]{4}-[0-9a-f]{12}"
)

fun parseNoteLink(raw: String): LinkParseResult {
    if (raw.length > 512) return LinkParseResult.Unsupported

    val uri = runCatching { Uri.parse(raw) }
        .getOrNull() ?: return LinkParseResult.Unsupported

    if (uri.scheme != "https") return LinkParseResult.Unsupported
    if (uri.host != "notes.example") return LinkParseResult.Unsupported
    if (uri.port != -1) return LinkParseResult.Unsupported
    if (!uri.userInfo.isNullOrEmpty()) {
        return LinkParseResult.Unsupported
    }
    if (uri.encodedQuery != null || uri.encodedFragment != null) {
        return LinkParseResult.Unsupported
    }

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "n") {
        return LinkParseResult.Unsupported
    }

    val candidate = segments[1]
    if (!canonicalUuidPattern.matches(candidate)) {
        return LinkParseResult.Unsupported
    }

    // Từ chối encoded slash, extra separators và path không canonical.
    if (uri.encodedPath != "/n/" + candidate) {
        return LinkParseResult.Unsupported
    }

    return try {
        LinkParseResult.OpenNote(UUID.fromString(candidate))
    } catch (invalid: IllegalArgumentException) {
        LinkParseResult.Unsupported
    }
}
~~~

**Code minh họa một parser v1 nghiêm ngặt**, yêu cầu noteId lowercase canonical. Trên Android, phần SDK Uri và xử lý **host/encoding** có thể có khác biệt ở các URI không chuẩn; vì thế phải test cả trường hợp userinfo, Unicode/IDN, percent encoding và host giả mạo. Nếu hợp đồng tương lai cho phép tracking query hoặc đường v2, cần triển khai **allowlist/parser version riêng**, không tự bỏ qua mọi query khi có thể chứa secret hoặc ý nghĩa nghiệp vụ.

### 9.4. Swift URLComponents parser

~~~swift
import Foundation

enum NoteLinkParseResult: Equatable {
    case openNote(UUID)
    case unsupported
}

func parseNoteLink(_ url: URL) -> NoteLinkParseResult {
    guard url.absoluteString.utf8.count <= 512,
          let components = URLComponents(
            url: url,
            resolvingAgainstBaseURL: false
          ),
          components.scheme == "https",
          components.host == "notes.example",
          components.port == nil,
          components.user == nil,
          components.password == nil,
          components.query == nil,
          components.fragment == nil else {
        return .unsupported
    }

    let parts = components.percentEncodedPath
        .split(separator: "/", omittingEmptySubsequences: false)

    guard parts.count == 3,
          parts[0].isEmpty,
          parts[1] == "n" else {
        return .unsupported
    }

    let rawID = String(parts[2])
    guard rawID.count == 36,
          let noteID = UUID(uuidString: rawID),
          noteID.uuidString.lowercased() == rawID else {
        return .unsupported
    }
    return .openNote(noteID)
}
~~~

Hàm trên **cố tình từ chối query/fragment và path không canonical**, không phải parser Universal Links cho mọi URL trong hệ sinh thái. Cần viết test kiểm tra trailing slash, percent-encoded slash/dot, host case, userinfo/port, invalid UUID và chuỗi quá dài. **Swift URLComponents có thể chuẩn hóa URL trong một số trường hợp**, do đó nếu yêu cầu byte-level strictness còn cao hơn, kiểm tra thêm raw input tại boundary và quyết định policy nhất quán với Android.

### 9.5. Một bảng acceptance test chung

| URL | Kết quả v1 mong đợi | Lý do |
| --- | --- | --- |
| https://notes.example/n/{UUID lowercase} | **Accept** | Đúng canonical link. |
| http://notes.example/n/{UUID} | Reject | Không phải HTTPS. |
| https://notes.example.evil.test/n/{UUID} | Reject | Host sai. |
| https://evil.test/?next=https://notes.example/n/{UUID} | Reject | Không phải host sản phẩm. |
| https://notes.example/n/{UUID}/edit | Reject | Route v1 chỉ có hai path segments. |
| https://notes.example/n/{UUID}?token=secret | Reject | Query chưa được phép. |
| https://notes.example/n/%2e%2e/admin | Reject | ID/path invalid. |
| https://user@notes.example/n/{UUID} | Reject | Có userinfo. |
| https://notes.example:8443/n/{UUID} | Reject | Port không thuộc contract. |
| https://notes.example/n/not-a-uuid | Reject | Note ID không hợp lệ. |
| https://notes.example/n/{UUID uppercase} | Reject/normalize theo **contract** | Ví dụ hiện tại chọn lowercase nghiêm ngặt. |

**{UUID} trong bảng là placeholder** cho UUID mẫu ở mục 1.2. Nếu muốn hỗ trợ chữ hoa, hãy công bố normalization hợp lệ và test Android/iOS/web/backend giống nhau; không để một nền tảng nhận trong khi nền kia âm thầm từ chối.

### 9.6. Parser không được mở mạng tùy ý

Không cho URL ngoài định dạng canonical biến thành **server URL cần fetch trực tiếp**. Repository phải dựng request tới **API base URL được cấu hình**, với path parameter noteId đã parse, không lấy một URL tùy ý từ email làm endpoint. Điều này giảm rủi ro open redirect/SSRF-style behavior trong các lớp webview/network tùy kiến trúc.

## 10. Điều hướng từ link là một state machine

### 10.1. Vì sao không gọi navigate ngay?

Ngay khi app nhận URL, có thể xảy ra:

- Secure token store chưa mở xong.
- App đang xác minh session, refresh token hoặc cần login.
- Người dùng đang ở account B, note chỉ thuộc A.
- Router đã nhận event nhưng note repository chưa khởi tạo/migration xong.
- Hệ điều hành đang khôi phục navigation/back stack.
- Một editor khác có thay đổi chưa lưu.
- Mạng không có hoặc note đã bị xóa.

**Navigate thẳng sang NoteDetail với một noteId không được xác thực** có thể khiến UI hiển thị cache của account trước, màn hình nhấp nháy hoặc note không tải được nhưng lại lặp login.

### 10.2. Các trạng thái nên tách

~~~mermaid
stateDiagram-v2
    [*] --> Received: External URL
    Received --> Unsupported: Malformed/unknown link
    Received --> PendingSession: Valid note destination
    PendingSession --> AwaitingLogin: Signed out
    PendingSession --> Resolving: Session active
    AwaitingLogin --> Resolving: Verified login completed
    AwaitingLogin --> Cancelled: User cancels
    Resolving --> Loading: Scope chosen; request note
    Loading --> Opened: Authorized + note available
    Loading --> OfflineCandidate: No network
    Loading --> AccessDenied: 403/authorization
    Loading --> NotFound: Missing/deleted/moved
    OfflineCandidate --> Opened: Eligible scoped cache
    OfflineCandidate --> UnavailableOffline: No eligible cache
    Opened --> [*]
    Unsupported --> [*]
    AccessDenied --> [*]
    NotFound --> [*]
    UnavailableOffline --> [*]
    Cancelled --> [*]
~~~

Thực tế có thể có các trạng thái **SwitchAccount, WaitingForUnsavedDraftDecision, RetryAfterRefresh, LinkExpired** hoặc nhiều pending links. Sơ đồ là mô hình tối thiểu, không bắt buộc mọi app dùng tên class giống hệt.

### 10.3. Destination khác dữ liệu note

~~~kotlin
sealed interface ExternalDestination {
    data class Note(val id: UUID) : ExternalDestination
}

sealed interface DestinationResolution {
    data object AwaitingSession : DestinationResolution
    data class Loading(val id: UUID) : DestinationResolution
    data class Ready(val note: NoteSummary) : DestinationResolution
    data object RequiresLogin : DestinationResolution
    data object AccessDenied : DestinationResolution
    data object NotFound : DestinationResolution
    data object OfflineUnavailable : DestinationResolution
    data object Unsupported : DestinationResolution
}
~~~

**ExternalDestination.Note** có thể tồn tại trước login vì noteId không tự cấp quyền. Nhưng **DestinationResolution.Ready** chỉ được phát sau khi repository đã kiểm tra scope/authorization theo chính sách và nhận/có cache đủ điều kiện. UI không nên giữ một NoteDTO chứa body trong SavedStateHandle chỉ để quay lại từ login.

### 10.4. Pending link khi chưa đăng nhập

Một luồng điển hình:

~~~text
1. Nhận HTTPS link, parse thành noteId.
2. Store pendingDestination = noteId (không chứa body/secret).
3. AuthCoordinator bắt đầu RESTORING.
4. Nếu signed out: hiển thị login, giữ pending destination có thời hạn.
5. User đăng nhập, xác minh subject/account/tenant.
6. Repository yêu cầu note theo session hiện tại và server permission.
7. Nếu allowed: chuyển tới đúng detail; nếu denied: thông báo phù hợp.
8. Xóa pending destination khi đã xử lý hoặc user hủy.
~~~

**Đừng tự lưu access token vào pending link** để mang qua login. Nếu người dùng đổi account sau khi nhận link, pending destination vẫn chỉ là **mong muốn**, server quyết định account nào có quyền. Sau process death, có thể khôi phục **noteId intent** trong storage nhỏ nếu policy cho phép; không khôi phục nội dung note hoặc quyền từ đó.

### 10.5. Hai link đến liên tục

Ví dụ user nhấn N-001 rồi N-002 khi đang đăng nhập. Cần định nghĩa:

- **Latest-wins:** giữ N-002 là đích cuối; bỏ request N-001 cho UI.
- **Queue:** hiển thị N-001 rồi có cách mở N-002 theo thứ tự.
- **Multi-scene/tab:** mở mỗi note ở một không gian khác nếu thiết kế hỗ trợ.

Không có lựa chọn tốt nhất cho mọi sản phẩm. Với ứng dụng sổ tay điện thoại một màn hình chính, **latest-wins** thường dễ hiểu hơn; với iPad đa cửa sổ, multi-scene có thể hợp lý. **Contract phải chỉ rõ**, tránh Android latest-wins còn iOS queue vô hạn.

### 10.6. Sự kiện trùng và lần nhấn hợp lệ sau đó

Một Universal Link/Intent có thể đến qua nhiều callback hoặc được tái giao sau Activity recreation. Nên có **dedupe trong phạm vi event** hoặc trạng thái “đang mở note X”, không push trùng vào stack. Nhưng:

**Không gắn một tập noteId đã từng mở rồi chặn vĩnh viễn**: người dùng phải có thể nhấn lại cùng link sau khi đóng màn hình hoặc sau khi quyền thay đổi. Quy tắc dedupe cần dựa trên **eventId/source lifecycle, trạng thái điều hướng hiện tại và thời hạn nhỏ**, không biến noteId thành dấu “đã xử lý suốt đời”.

### 10.7. Link mở khi editor có thay đổi chưa lưu

Nếu user đang sửa N-002, click link N-001 không được tự làm mất local edits:

~~~mermaid
flowchart TD
    LINK["Nhận link N-001"] --> UNSAVED{"Editor N-002 dirty?"}
    UNSAVED -->|Không| OPEN["Resolve N-001"]
    UNSAVED -->|Có| DECISION["Nhắc Lưu nháp / Bỏ / Hủy"]
    DECISION -->|Lưu nháp| COMMIT["Commit local transaction"]
    COMMIT --> OPEN
    DECISION -->|Bỏ thay đổi có xác nhận| OPEN
    DECISION -->|Hủy| STAY["Ở lại N-002, hủy pending link"]
~~~

**Lưu nháp local** không đồng nghĩa server đã ACK. Nếu user lưu offline và mở N-001, N-002 phải còn trong outbox đúng account. Nếu account bị revoke trong thời gian chờ, cần xử lý quyền và dữ liệu nháp theo policy.

### 10.8. Khôi phục app không phải cấp lại quyền

Android Activity recreation/iOS scene restoration có thể giữ lại noteId destination, nhưng không tự xác nhận:

- Token còn hiệu lực.
- Note vẫn tồn tại.
- Workspace membership còn hợp lệ.
- Account đang active là account đã mở note trước đó.
- Local offline cache được phép xem.

Khi restore, app có thể hiện một **skeleton/loading state**, xác minh phiên và note mới rồi mở. Không vội render nội dung A từ SavedState khi B đang đăng nhập.

## 11. Tài khoản, quyền chia sẻ và các kết quả mở link

### 11.1. Link không phải một lời mời tự động

Hai mô hình sản phẩm khác nhau:

1. **Private deep link:** URL chỉ chỉ tới noteId. Người mở phải đăng nhập và có quyền đã được cấp từ trước.
2. **Invitation/share link:** URL chứa hoặc dẫn tới một invitation/capability có thời hạn/quyền riêng. Người nhận có thể chấp nhận lời mời rồi mới được cấp quyền.

Không dùng cùng một API handler để ngầm cấp quyền VIEW mỗi khi có người gửi canonical note URL. Đó là lỗi authorization nghiêm trọng. Nếu muốn “bất kỳ ai có link có thể xem”, cần **hợp đồng share capability** riêng, xét khả năng forwarding, expiry, revocation, password/step-up, rate limit, link preview và việc URL rò trong log.

### 11.2. Bảng trạng thái truy cập khi mở

| Trạng thái của app/người dùng | Hành vi đề xuất | Điều tuyệt đối không làm |
| --- | --- | --- |
| **Đang mở đúng account có quyền** | Load note theo ID và scope, điều hướng chi tiết. | Tin cache một cách vô điều kiện nếu quyền vừa bị thu hồi. |
| **Signed out** | Giữ destination không nhạy cảm, cho login. | Đưa note body vào login screen/log/notification. |
| **Đăng nhập B, note thuộc A** | Kiểm tra B có quyền; nếu không, thông báo AccessDenied hoặc đề nghị đổi account theo UX. | Tự thay credential bằng A hoặc hiển thị cache A. |
| **A có nhiều workspace** | Xác minh note thuộc workspace được phép; đổi workspace qua luồng có quyền nếu cần. | Tin workspaceId đính kèm trong URL để cấp quyền. |
| **Đã bị revoke** | API từ chối; invalidation cache theo policy, hiển thị trạng thái phù hợp. | Cho xem note chỉ vì đã mở trước đó. |
| **Không còn note** | NotFound/Deleted tùy quyền và contract. | Mở note mới tái sử dụng ID cũ. |
| **Note được chuyển notebook** | Canonical ID vẫn trỏ note nếu contract giữ ID; kiểm tra quyền theo vị trí mới. | Tự mở note dưới workspace sai. |
| **Session đang refresh** | Chờ kết quả auth, thử lại giới hạn nếu 401 phù hợp. | Retry vô hạn hoặc log token. |
| **App offline, không có cache** | OfflineUnavailable, có Retry khi mạng trở lại. | Dựng nội dung từ metadata link. |
| **App offline, có cache được phép** | Hiển thị bản cache có dấu “Có thể chưa cập nhật”, theo offline policy. | Tự kết luận quyền hiện tại được server xác nhận. |

### 11.3. Phân biệt 401, 403, 404, 410 và 412

- **401:** client chưa có credential hợp lệ; luồng refresh hoặc login theo hợp đồng.
- **403:** người dùng đã xác thực nhưng không có quyền; đừng refresh vô hạn như lỗi token hết hạn.
- **404:** note không tồn tại hoặc server ẩn sự tồn tại; không suy diễn người dùng có/không có quyền dựa một response.
- **410:** có thể biểu thị tài nguyên đã bị xóa vĩnh viễn, nhưng chỉ khi backend contract và privacy policy chọn cách này.
- **412:** mismatch If-Match khi ghi, **không phải lỗi mở link đọc note** trừ khi request có precondition. UI cần giải quyết conflict bản nháp.
- **429, 5xx, timeout:** lỗi tạm thời hoặc chưa biết kết quả, có retry/backoff thích hợp.

Các UI messages nên mô tả đủ mà không tiết lộ note có tồn tại trong workspace riêng của người khác:

~~~text
Không thể mở ghi chú này bằng tài khoản hiện tại.
Bạn có thể kiểm tra tài khoản hoặc yêu cầu người sở hữu cấp quyền.
~~~

Thông báo không nên vô tình hiện **title/ảnh của note A** để giải thích cho tài khoản B rằng họ không có quyền.

### 11.4. Session generation bảo vệ callback cũ

Giả sử:

~~~text
T0: active=A/W-1, generation=21; mở note N-001 qua link.
T1: GET note đang chờ.
T2: Người dùng logout A và login B, generation=22.
T3: Response GET của A về muộn.
T4: App chỉ được bỏ/giữ trong partition A theo policy,
    không được render/cached nó dưới B.
~~~

Mỗi request có **expected session generation + account/workspace scope**, repository kiểm tra tại điểm ghi và UI chỉ nhận snapshot đúng active scope. **Cancellation hữu ích nhưng không đủ**: callback/network request có thể đã hoàn thành hoặc server đã ghi trước khi bị hủy.

### 11.5. Push notification và QR cũng là external link sources

Sổ Tay có thể nhận:

- Người dùng chạm **push notification “Có người nhắc bạn trong N-001”**.
- Scan QR chứa canonical HTTPS link.
- Chạm link trong email/chat/browser.
- App widget/shortcut mở note gần đây.
- Siri/Assistant hoặc Android shortcut nếu sản phẩm hỗ trợ.

Tất cả đi về **cùng validated destination + auth/permission router**. Không xây một đường “internal notification opens note directly” bỏ qua kiểm tra mà browser link phải qua. Payload push không nên chứa toàn bộ note body nếu privacy policy không cho hiển thị ở màn hình khóa.

### 11.6. Không tạo open redirect hoặc phishing qua link

Nếu web endpoint hỗ trợ tham số kiểu redirect=..., phải giới hạn đích được phép và bảo vệ không chuyển user tới domain giả. Trong app, nếu link không có host/path canonical, mở theo chính sách browser an toàn hoặc hiển thị Unsupported; **không tự đưa URL vào WebView và gắn auth token**. Các domain giống chữ, punycode, Unicode hoặc host có tiền tố đáng ngờ cần được kiểm thử ở lớp URL/parser và web.

## 12. Ghi chú ngoại tuyến, revision và xung đột nhiều thiết bị

### 12.1. Một sơ đồ trạng thái dữ liệu note

~~~mermaid
stateDiagram-v2
    [*] --> Clean: Server revision 7 confirmed
    Clean --> Dirty: Local edit committed
    Dirty --> Queued: Outbox event created
    Queued --> InFlight: Sync allowed
    InFlight --> Clean: ACK revision 8 and current local edit
    InFlight --> RetryWait: Timeout/5xx
    InFlight --> Conflict: 409/412 version mismatch
    InFlight --> AuthRequired: Session rejected
    InFlight --> AccessRevoked: No EDIT permission
    RetryWait --> Queued: Backoff/revalidate
    Conflict --> Queued: User resolves and creates new mutation
~~~

**Local save, queued, server ACK và conflict là những trạng thái khác nhau.** Giao diện Android/iOS phải dùng chung ý nghĩa để người dùng không hiểu lầm một ghi chú đã được đồng bộ chỉ vì app đã ghi Room/SwiftData.

### 12.2. Hai thiết bị sửa note ở base revision 7

~~~text
Android D-A:
  read revision 7
  offline edit: title = "Kế hoạch A"
  expectedRevision = 7
  outbox event = O-A

iOS D-I:
  read revision 7
  online edit: body = "Nội dung iOS"
  PATCH If-Match "note-r7" -> ACK revision 8

Android trở lại mạng:
  PATCH If-Match "note-r7" -> HTTP 412
  must resolve conflict; not auto overwrite revision 8
~~~

**Kết quả đúng** phụ thuộc merge policy. Nếu hai edit tác động các field độc lập, repository có thể gợi ý merge sau khi kiểm tra, nhưng vẫn cần validate nội dung và revision mới. Với rich text, checklist, attachment hoặc xóa note, merge tự động khó hơn và có thể gây mất thông tin.

### 12.3. Một cách trình bày conflict cho người dùng

Ví dụ:

~~~text
Ghi chú đã thay đổi trên thiết bị khác.

Bản đang lưu trên máy này:
  "Kế hoạch A"

Bản mới nhất trên máy chủ:
  "Kế hoạch B"

Chọn:
  Xem khác biệt / Hợp nhất có kiểm tra / Giữ thành bản sao riêng
~~~

Không có nút “Ghi đè phiên bản trên server” mặc định nếu sản phẩm không cho phép. Nếu cho phép, vẫn cần API kiểm tra quyền và revision hiện hành, kèm xác nhận rõ và audit theo policy. Tạo bản sao riêng phải cấp **noteId mới**, không tái sử dụng ID gốc.

### 12.4. Đồng hồ thiết bị không phải nguồn sắp xếp tuyệt đối

**updatedAt** do server cấp có thể hỗ trợ UI, nhưng trong môi trường ngoại tuyến, đồng hồ Android/iOS có thể lệch, bị người dùng sửa hoặc không đồng bộ. Không dùng “last timestamp wins” như cơ chế chống conflict mặc định. Dùng **expectedRevision/ETag + server transaction**, hoặc protocol merge chuyên biệt như CRDT nếu sản phẩm thật sự cần đồng biên tập và đội ngũ đã thiết kế đầy đủ.

Không thêm CRDT chỉ để giải quyết một trường title, rồi bỏ qua authorization, note deletion hoặc attachment consistency.

### 12.5. Link tới note chưa được tạo trên server

Nếu note offline mới chỉ có **local-47**, nút Share Link nên:

- **Vô hiệu và giải thích:** “Cần đồng bộ ghi chú trước khi tạo liên kết”, hoặc
- **Tạo share draft chỉ trong phạm vi thiết bị** với UX/format rõ là local-only, không quảng cáo là link xuyên máy; hoặc
- Nếu client đã có canonical ID từ lúc tạo và backend sắp tiếp nhận, vẫn phải xác định **khả năng mở từ máy khác** và trạng thái chưa đồng bộ.

Không tạo URL HTTPS rồi tuyên bố link sử dụng được khi backend chưa biết note hoặc chưa xác nhận quyền. Người nhận sẽ thấy NotFound/Unauthorized dù URL có cú pháp hợp lệ.

### 12.6. Offline open qua canonical noteId

Khi link hợp lệ nhưng không có mạng:

1. AuthCoordinator biết **account hiện tại** và offline policy.
2. Repository tra **account/workspace-scoped cache** bằng noteId.
3. Cache phải có metadata **lastVerifiedAt, serverRevision, localEditState** và protection phù hợp.
4. Chỉ render nếu policy cho phép account đó đọc offline và dữ liệu giải mã được.
5. Hiển thị **Bản ngoại tuyến – có thể chưa cập nhật** khi cần.
6. Không tự biến “không kết nối được” thành “note đã bị xóa”.

Nếu app chưa từng tải note hoặc user đang đăng nhập B không có cache hợp lệ, trả **OfflineUnavailable**. Nếu account A đã bị revoke khi máy đang offline, client không thể biết ngay sự kiện mới; offline access phải có giới hạn và revalidation theo chính sách, không tuyên bố revoke tức thì khi không thể kết nối.

### 12.7. Deep link mở khi local dirty và server đã có revision mới

Một link có thể dẫn tới note N-001 mà app đang có **local edits chưa sync**. Nếu router luôn tải server revision 8 và ghi đè Room revision 7+local edits, người dùng mất công việc. Repository nên trả một đối tượng gồm **server snapshot + local draft + sync state**, rồi UI xử lý theo policy:

| Local state | Remote state | UX |
| --- | --- | --- |
| CLEAN rev7 | Server rev7 | Mở bình thường. |
| CLEAN rev7 | Server rev8 | Cập nhật cache/revision rồi mở. |
| DIRTY base7 | Server rev7 | Hiện draft local; sync sau theo điều kiện. |
| DIRTY base7 | Server rev8 | Conflict/reconciliation, không overwrite draft. |
| DIRTY base7 | Server deleted/revoked | Quản lý draft theo retention/permissions policy, không auto publish. |
| Missing local | Offline | OfflineUnavailable, không giả tạo nội dung. |

### 12.8. Outbox qua process death và đổi máy

Không dùng **WorkManager job ID** trên Android hoặc **URLSessionTask identifier** trên iOS làm note ID hay idempotency key. Business outbox event cần:

~~~text
eventId: opaque random
noteId: canonical UUID
ownerAccount: A
ownerWorkspace: W-1
baseRevision: 7
localRevision: 3
idempotencyKey: stable for the business mutation
status: QUEUED | IN_FLIGHT | ACKED | CONFLICT | AUTH_REQUIRED
~~~

Khi process chết/backup được restore, worker/repository **reconcile với server**, giữ key ổn định khi retry cùng mutation, xác nhận ACK đúng noteId/owner/revision. Khi người dùng A logout rồi B login, event của A **không bao giờ** được gửi bằng token B.

## 13. Android: kết nối LinkCoordinator, ViewModel, Room và Compose Navigation

### 13.1. Chia trách nhiệm thành các tầng

~~~text
MainActivity
  nhận Intent ACTION_VIEW / onNewIntent
        |
        v
NoteLinkParser
  kiểm tra scheme/host/path/ID
        |
        v
ExternalDestinationCoordinator
  pending destination, dedupe, policy khi nhiều link
        |
        v
AuthCoordinator
  RESTORING/ACTIVE/REAUTH_REQUIRED + generation
        |
        v
NoteRepository
  Room cache theo account/workspace + API authorization
        |
        v
NoteDetailViewModel / Compose Navigation
  loading, ready, error, conflict, offline
~~~

Activity không nên sở hữu token, DB connection hoặc giữ nguyên một NoteDTO khi process chết. Router không nên trực tiếp quyết định server permission. **Tách lớp** giúp unit test parser/flow, integration test repository và test UI điều hướng.

### 13.2. Coordinator giữ pending destination

~~~kotlin
data class PendingNote(
    val id: UUID,
    val deliveryId: Long
)

class ExternalDestinationCoordinator {
    private val _pending = MutableStateFlow<PendingNote?>(null)
    val pending: StateFlow<PendingNote?> = _pending.asStateFlow()

    private var nextDeliveryId = 0L

    @Synchronized
    fun acceptUrl(raw: String) {
        val result = parseNoteLink(raw)
        if (result !is LinkParseResult.OpenNote) return

        nextDeliveryId += 1
        // Chính sách latest-wins, event mới nhất thay event trước.
        _pending.value = PendingNote(result.id, nextDeliveryId)
    }

    @Synchronized
    fun markConsumed(deliveryId: Long) {
        if (_pending.value?.deliveryId == deliveryId) {
            _pending.value = null
        }
    }
}
~~~

**Khung minh họa**, cần imports Kotlin coroutines Flow/UUID và DI. Trong production, **deliveryId** có thể lấy từ cơ chế app/router có xử lý event dedupe; counter in-memory bị reset sau process death, vì vậy không dùng làm ID bảo mật hoặc nhận diện nghiệp vụ. Code này chọn latest-wins nhưng chưa xử lý tất cả tình huống unsaved editor, restore/savedState và callbacks trùng; các phần đó phải được bổ sung theo policy. Không đánh dấu event consumed trước khi đã lưu/điều hướng an toàn nếu cần bảo đảm continuation.

### 13.3. Mở note trong ViewModel với scope/generation

Ví dụ mô tả đường xử lý bất đồng bộ:

~~~kotlin
class OpenNoteViewModel(
    private val auth: AuthCoordinator,
    private val notes: NoteRepository
) : ViewModel() {

    private val _state =
        MutableStateFlow<DestinationResolution>(
            DestinationResolution.AwaitingSession
        )
    val state: StateFlow<DestinationResolution> = _state.asStateFlow()

    private var activeOpenJob: Job? = null

    fun open(noteId: UUID) {
        activeOpenJob?.cancel()
        activeOpenJob = viewModelScope.launch {
            val expected = auth.awaitVerifiedSession()
            if (expected == null) {
                _state.value = DestinationResolution.RequiresLogin
                return@launch
            }

            _state.value = DestinationResolution.Loading(noteId)
            val result = notes.loadNote(
                noteId = noteId,
                scope = expected.scope
            )

            // Kiểm tra ngay trước khi phát kết quả cho UI.
            if (auth.currentSnapshot()?.generation
                != expected.generation) {
                return@launch
            }

            _state.value = result
        }
    }

    override fun onCleared() {
        activeOpenJob?.cancel()
    }
}
~~~

**AuthCoordinator/NoteRepository là interface giả định**, và result đã được repository chuyển thành DestinationResolution. Đoạn này có **cancellation và generation check** nhằm minh họa, nhưng một production coordinator cần đồng bộ session transitions/StateFlow để không có race giữa việc kiểm tra và consumer UI, đồng thời kiểm tra **account/workspace scope**, không chỉ generation. **Repository phải từ chối cache chéo** và API kiểm tra quyền thực tế. Nếu coroutine bị hủy sau khi đã gửi một PATCH, không mặc định server chưa commit.

### 13.4. Room schema có partition rõ

~~~kotlin
@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "workspaceId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val workspaceId: String,
    val noteId: String,
    val notebookId: String,
    val title: String,
    val body: String,
    val serverRevision: Long,
    val localEditSequence: Long,
    val syncState: String
)

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND workspaceId = :workspaceId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        workspaceId: String,
        noteId: String
    ): NoteEntity?
}
~~~

**Lưu ý:** tuy noteId canonical là toàn cục, local database vẫn có thể chọn composite key để **cách ly snapshot theo account**. Nhưng cần giữ invariant server uniqueness và không tạo cùng noteId như hai tài nguyên độc lập nếu data model thực ra dùng một note được share cho nhiều account. **String syncState** ở ví dụ cần chuyển thành enum/converter trong sản phẩm. Thay đổi schema local phải có migration thay vì destructive reset khi còn ghi chú offline.

### 13.5. Compose Navigation và tránh stack trùng

Thay vì gọi navigate từ mọi composable recomposition, thiết kế **destination event chỉ được tiêu thụ đúng lần khi coordinator báo ready**:

~~~kotlin
fun openNoteInNav(
    navController: NavHostController,
    noteId: UUID
) {
    val route = "note/" + noteId.toString().lowercase()
    navController.navigate(route) {
        launchSingleTop = true
    }
}
~~~

**launchSingleTop** ngăn thêm màn hình trùng khi đích hiện tại ở trên cùng theo semantics Navigation, nhưng **không tự xử lý** nhiều bản NoteDetail ở các vị trí khác trong back stack hoặc unsaved edits. Trong sản phẩm, có thể **popUpTo, restoreState hoặc single-document behavior** tùy yêu cầu, và test cold/warm start. Không cần gửi note body qua route; truyền canonical noteId rồi ViewModel/repository nạp đúng scope.

### 13.6. Khi Activity bị tái tạo

Android có thể tạo lại Activity sau rotation, process death hoặc áp lực bộ nhớ. Cần phân biệt:

- **SavedStateHandle:** lưu noteId/route nhỏ nếu cần restore navigation, không lưu token/body/ảnh.
- **ViewModel:** giữ state qua một số recreation nhưng không sống qua process death.
- **Repository/Room:** nguồn bền vững của nháp và cache theo scope.
- **AuthCoordinator:** đọc protected credential, xác minh session/permissions theo policy.
- **WorkManager:** xử lý outbox, không là nguồn sự thật của note revision.

Đừng xử lý Intent ở onCreate và để Navigation tự xử lý lại cùng deep link sau khi restore back stack mà không dedupe; test rotation và cold start riêng.

### 13.7. Tác vụ nền không tự mở UI

Worker có thể sync note N-001 rồi phát một notification; nhưng **không tự mở Activity từ background** nếu nền tảng hạn chế. Notification chứa một **PendingIntent tới canonical note destination** được cấu hình an toàn theo Android version/security policy. Khi user chạm, app quay lại cùng router và authorization check. Không cho worker đặt token/body trong PendingIntent extras.

### 13.8. Android test layers

| Lớp | Đối tượng | Bằng chứng |
| --- | --- | --- |
| Kotlin unit tests | Parser, ID, revision reducer, session generation. | Assertions deterministic, không cần OS link verification. |
| Room + MockWebServer | Cache scope, ETag/412, outbox idempotency. | Database/server fixture trạng thái cuối. |
| Android instrumentation | Intent cold/warm, rotation, navigation stack, login. | UI state và activity/task behavior. |
| App Links device test | assetlinks, SHA-256 cert, user link preference. | Domain verification thực và browser fallback. |
| Backend security test | Note permission, delete/move, token revoke. | API status/DB/audit theo principal. |

**Unit test parser PASS không đồng nghĩa đã kiểm chứng Android App Links verified**, và Android instrumentation PASS không tự chứng minh iOS Universal Links hoạt động.

## 14. iOS: URL router, actor, SwiftUI NavigationStack và nhiều scene

### 14.1. Kiến trúc được đề xuất

~~~text
SwiftUI App / Scene / UIKit SceneDelegate
  onOpenURL / onContinueUserActivity / scene continuation
        |
        v
NoteLinkParser (Foundation URLComponents)
        |
        v
Scene-aware ExternalNoteCoordinator
  latest-wins/queue, pending link, unsaved editor check
        |
        v
AuthSessionActor
  active account/workspace, generation, secure credentials
        |
        v
NoteRepository (actor / async data layer)
  SwiftData/Core Data/local files + URLSession API
        |
        v
SwiftUI NavigationStack / UIKit coordinator
  Loading / Note / Denied / Not Found / Offline / Conflict
~~~

Một LinkCoordinator có thể dùng **@MainActor** nếu nó sở hữu presentation/navigation state; auth/data layer có thể dùng **Swift actors** để quản lý đồng bộ state. **Không cho actor tự giữ tham chiếu lâu dài tới UIViewController/WindowScene** chỉ để mở màn hình sau refresh; chuyển kết quả thành state/event để scene owner hiện tại render.

### 14.2. Swift async flow có session generation

~~~swift
import Foundation
import Combine

struct VerifiedSessionSnapshot: Sendable, Equatable {
    let accountID: String
    let workspaceID: String
    let generation: UInt64
}

struct LoadedNote: Sendable {
    let id: UUID
    let title: String
    let revision: Int64
}

protocol VerifiedAuthGateway: Sendable {
    func activeSession() async -> VerifiedSessionSnapshot?
}

protocol NoteReadGateway: Sendable {
    func load(
        noteID: UUID,
        scope: VerifiedSessionSnapshot
    ) async throws -> LoadedNote
}

enum NoteOpenPresentation {
    case idle
    case loginRequired
    case loading
    case opened(LoadedNote)
    case unavailable
}

@MainActor
final class ExternalNoteModel: ObservableObject {
    @Published private(set) var presentation:
        NoteOpenPresentation = .idle

    private let auth: any VerifiedAuthGateway
    private let notes: any NoteReadGateway
    private var activeTask: Task<Void, Never>?

    init(auth: any VerifiedAuthGateway, notes: any NoteReadGateway) {
        self.auth = auth
        self.notes = notes
    }

    func receive(_ url: URL) {
        guard case .openNote(let id) = parseNoteLink(url) else {
            presentation = .unavailable
            return
        }

        activeTask?.cancel()
        activeTask = Task {
            guard let expected = await auth.activeSession() else {
                presentation = .loginRequired
                // Real app giữ destination để resume sau login.
                return
            }
            presentation = .loading

            do {
                let loaded = try await notes.load(
                    noteID: id,
                    scope: expected
                )
                guard !Task.isCancelled,
                      loaded.id == id,
                      let current = await auth.activeSession(),
                      current == expected else {
                    return
                }
                presentation = .opened(loaded)
            } catch {
                guard !Task.isCancelled else { return }
                // Real app phân loại 401/403/404/offline riêng.
                presentation = .unavailable
            }
        }
    }
}
~~~

**Đây là khung mô phỏng**, không phải toàn bộ ứng dụng có thể chạy độc lập: repository cần xác minh authorization, các presentation states còn thiếu Denied/Offline/Conflict, và auth service phải phát **generation thay đổi khi logout/switch**. **Task.cancel() không bảo đảm request server chưa chạy**. Với Swift concurrency, các lời gọi actor/async là các điểm suspension: luôn kiểm tra session/scope **sau await** trước khi commit kết quả. Nếu UI active session có thể đổi ngay tại điểm commit, dùng state phối hợp trong MainActor hoặc cơ chế transaction/generation tại repository.

### 14.3. SwiftUI NavigationStack chỉ giữ route

~~~swift
import SwiftUI

enum NoteRoute: Hashable {
    case detail(UUID)
}

struct NotebookNavigation: View {
    @State private var path: [NoteRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            NotebookHomeView()
                .navigationDestination(for: NoteRoute.self) { route in
                    switch route {
                    case .detail(let id):
                        NoteDetailContainer(noteID: id)
                    }
                }
        }
    }

    func navigateToNote(_ id: UUID) {
        if path.last != .detail(id) {
            path.append(.detail(id))
        }
    }
}
~~~

**NotebookHomeView/NoteDetailContainer là các view giả định.** Hàm navigateToNote chỉ là minh họa cách biểu diễn route; một app thực cần gọi từ event/UI state của coordinator, không gọi nó từ một instance view mới không nằm trong tree. **NoteDetailContainer** không được render nội dung chỉ dựa vào ID: phải observe repository theo scope đã xác minh. Dedupe bằng path.last chỉ chặn hai route trùng liên tiếp, không thay thế chiến lược back stack/multi-scene và chính sách unsaved edits.

### 14.4. SwiftUI lifecycle và pending link

Một app có thể mở từ Universal Link trước khi state restore xong. Vì vậy:

1. Giữ destination đã parse trong **scene-owned coordinator** hoặc shared router theo multi-scene policy.
2. Đợi auth actor đọc Keychain/session hợp lệ.
3. Nếu yêu cầu login, giữ đúng **noteId intent**, không lưu credential trong SceneStorage/AppStorage.
4. Sau login, kiểm tra quyền/server revision rồi điều hướng.
5. Nếu người dùng đổi account trong lúc tải, bỏ kết quả cũ.
6. Khi scene bị đóng, quyết định hủy/di chuyển pending destination theo UX; không để task cũ điều hướng window không tồn tại.

**SceneStorage chỉ dành cho dữ liệu khôi phục nhỏ và không nhạy cảm**, không lưu body ghi chú, access token, ảnh hoặc signed URL.

### 14.5. Nhiều scene dùng chung auth nhưng state hiển thị riêng

iPad có thể mở N-001 ở scene 1 và N-002 ở scene 2. Cần thống nhất:

- App dùng **một active account toàn app** hay cho phép mỗi scene một account?
- Nếu shared auth session bị logout/revoke, có phát sự kiện invalidate cho **cả hai scene**?
- Nếu URL tới khi hai scene đều có thể nhận, ai là owner của event để tránh mở hai lần?
- Việc xóa note từ scene 2 có khiến scene 1 hiển thị Deleted thay vì nội dung cache cũ không?
- Mỗi scene có đúng **navigation path và pending destination** riêng không?

Không để một singleton **currentNoteID** áp cho mọi scene nếu sản phẩm muốn mỗi cửa sổ mở note khác nhau. Ngược lại, nếu app chỉ có một account global, không cho một scene giữ secret của account A sau khi scene khác đã chuyển sang B.

### 14.6. Keychain và Universal Link là hai nhiệm vụ độc lập

Universal Link chỉ giúp hệ điều hành đưa URL tới app. Keychain có thể giúp auth layer đọc credential theo accessibility/access group. **Không dùng sự kiện nhận link làm lý do đọc và log Keychain secret**, hoặc buộc UserDefaults lưu token để deep link hoạt động qua relaunch.

Khi Keychain tạm không đọc được vì thiết bị khóa/không đủ điều kiện, router nên ở trạng thái **AwaitingSession/Locked**, không tự coi note đã bị xóa. Khi user mở khóa hoặc đăng nhập lại, kiểm tra lại quyền.

### 14.7. Background URLSession, push và shortcuts

Một background upload của note N-001 có thể hoàn tất sau khi người dùng đã mở note khác qua link. Callback cập nhật **outbox/repository theo noteId + account + revision**, không điều hướng tới N-001 chỉ vì upload xong. Nếu gửi notification “Đã đồng bộ ghi chú”, hành vi chạm notification vẫn đi qua **validated destination** và auth/permission.

### 14.8. Kiểm thử iOS

| Lớp | Thực hiện | Mục tiêu |
| --- | --- | --- |
| XCTest unit | URLComponents parser, generation, revision reducer. | Cùng semantics với Android contract tests. |
| Repository integration | Local store/URLSession stub/backend fixture. | Cache scope, ETag 412, deleted/moved, offline. |
| XCUITest | Login/deep-link/cold start/warm start/navigation. | UI đúng note, không lost destination hoặc duplicate stack. |
| iPhone/iPad device | Associated Domains/AASA, Safari/Mail/other apps. | Universal Link delivery thực theo OS/user setting. |
| Multi-scene iPad | Mở link khi hai scene đang hoạt động, account switch. | Chính sách chọn scene và invalidation nhất quán. |

**Simulator XCTest PASS chưa đủ để tuyên bố Universal Links luôn mở app trên mọi thiết bị hoặc trong mọi ngữ cảnh Safari.** Các đường OS phải được kiểm chứng riêng.

## 15. Giữ tương thích khi nâng cấp app, API và định dạng link

### 15.1. Những thành phần được phát hành độc lập

Một sản phẩm có thể có các phiên bản đang hoạt động cùng lúc:

~~~text
Android app 2.1
iOS app 2.3
API service deployment 2026.08
Note schemaVersion 2
Note revision 8
Link format v1
Room schema 6 / SwiftData model v3
~~~

Không ép tất cả số version tăng đồng thời. Cần **compatibility matrix** ở API và chính sách link, chứ không chỉ yêu cầu người dùng cả hai OS cập nhật cùng ngày.

### 15.2. Định nghĩa một Compatibility Contract

| Thành phần | Cần duy trì | Khi phá tương thích |
| --- | --- | --- |
| **noteId** | Không đổi qua app release, chuyển notebook, rename. | Cần migration/redirect mapping có quyền, không tái sử dụng ID. |
| **v1 canonical URL** | Vẫn route được trong support window. | Website và native parser báo rõ không hỗ trợ hoặc redirect có kiểm soát. |
| **JSON schemaVersion 2** | Client cũ đọc trường cốt lõi hoặc có graceful fallback. | API version mới, capability negotiation hay yêu cầu update có lý do. |
| **revision/ETag** | Client mới/cũ cùng tôn trọng optimistic concurrency. | Backend không được âm thầm cho client cũ bỏ If-Match rồi ghi đè. |
| **Android App Links paths** | assetlinks + intent filter bao phủ đường còn hỗ trợ. | Bổ sung v2 route, test Android sau upgrade/reinstall. |
| **iOS Universal Links paths** | AASA/entitlement bao phủ đúng path v1/v2. | Test re-association và web fallback trên thiết bị thật. |
| **Local DB schema** | Migration giữ ID, revision và outbox. | Có recovery strategy; không destructive reset nháp quan trọng. |
| **Backend authorization** | Quyền kiểm tra theo canonical ID và workspace thật. | Không dùng route mới để bỏ qua ACL cũ. |

### 15.3. Kế hoạch nâng link v1 → v2 an toàn

Một kế hoạch phát hành có thể:

1. Backend/web hỗ trợ **cả v1 và v2**, giữ mapping noteId bất biến.
2. Android/iOS parser học v2 trong khi vẫn giữ v1.
3. Cập nhật assetlinks/AASA và intent filters/entitlements cho **đúng domain/path**.
4. Kiểm thử **app cũ với link v1**, app mới với cả v1/v2, link trong browser khi chưa cài app.
5. Sau khi có độ phủ phiên bản cần thiết, mới phát link mới dạng v2.
6. Tiếp tục duy trì v1 theo thời hạn link đã cam kết; nếu hết hỗ trợ phải có web thông báo/fallback thích hợp.

**Đừng đổi link format và noteId cùng một lúc nếu không có lý do**: như vậy khó phân biệt lỗi dữ liệu, lỗi parser và lỗi association. Không để backend trả redirect sang host không được xác minh khiến App Links/Universal Links mở browser dù người dùng đã cài app.

### 15.4. Note chuyển workspace và link cũ

Khi note N-001 chuyển từ W-1 sang W-2:

- **Canonical noteId nên giữ nguyên** nếu cùng tài nguyên được move theo contract.
- Server cập nhật workspace/ACL; người ở W-1 có thể mất quyền xem.
- Link cũ dùng ID vẫn trỏ note nhưng người mở phải được xác minh quyền W-2.
- Client không tự giả workspaceId=W-1 vì link từng được tạo ở W-1.
- Nếu move thực chất là **copy**, bản copy có noteId khác và link cũ vẫn trỏ nguồn theo policy.

Nếu có redirect ID cũ → ID mới, **không cho redirect tiết lộ ID của note ở workspace mà người yêu cầu không có quyền**; bảo vệ resource lookup và response metadata.

### 15.5. Sửa một lỗi URL trên một OS không đủ

Ví dụ iOS parser từ chối UUID uppercase trong khi Android nhận. Nếu product contract yêu cầu lowercase, cần **đưa Android về đúng contract** hoặc cập nhật cả Android/iOS/web/API sang chính sách chấp nhận chữ hoa nhất quán. Không chỉ sửa một lớp mà để link format trở thành biến thể theo nền tảng.

Một **shared set of link fixtures** gồm input URL và expected destination sẽ giúp duy trì hành vi, dù code parser không dùng chung Kotlin/Swift.

### 15.6. Đánh giá giải pháp đa nền tảng

Nếu về sau chuyển sang Flutter, React Native hoặc Kotlin Multiplatform, có thể chia sẻ:

- Note domain model và canonical ID semantics.
- Link parser contract, state machine và test fixtures.
- Revision/ETag/conflict policy và sync reducer.
- Account/workspace scoping và pending destination logic.

Nhưng vẫn phải tích hợp:

- **Android** manifest/App Links/assetlinks/intent lifecycle.
- **iOS** Associated Domains/AASA/NSUserActivity/scene lifecycle.
- **Secure storage** theo Keystore/Keychain và các hạn chế background.
- **Notification/deep link handoff** từ OS vào router.

Một plugin “deep linking works” không chứng minh host verified, account switching an toàn hay hai thiết bị tránh conflict. **Khả năng test được trên cả hai OS** quan trọng hơn việc chọn một framework tuyên bố dùng chung toàn bộ code.

## 16. Chẩn đoán những lỗi dễ nhầm trong liên kết ghi chú

### 16.1. Phân biệt lỗi liên kết hệ thống và lỗi truy cập nội dung

| Triệu chứng | Tầng có thể gặp vấn đề | Bằng chứng cần thu |
| --- | --- | --- |
| **Nhấn link mở browser, không mở Android app** | Manifest, assetlinks, signing cert, OS/user preference. | Domain verification state, installed package/cert, URL/path thực tế. |
| **Nhấn link ở iOS mở Safari** | AASA, entitlement, click context, system association. | Team/bundle ID, AASA response, nguồn click và thiết bị/OS. |
| **Mở app nhưng hiện trang chủ** | Intent/onNewIntent/scene callback không chuyển tới coordinator, auth chưa khôi phục. | Parsed destination, routing state, login continuation. |
| **Mở hai màn hình cùng note** | Xử lý sự kiện trùng, Navigation và router xử lý độc lập. | Số callbacks/deliveryId, back stack, event dedupe. |
| **App crash vì URL lạ** | Parser không validate encoding/ID/length. | Input URL giả độc lập, stack đã làm sạch, unit assertion. |
| **Mở nhầm note** | Local row ID bị dùng như canonical ID hoặc ID mapping sai. | API noteId, local mapping, account/workspace, server object record. |
| **Android mở được, iOS báo NotFound** | Khác domain/path/case hoặc server ID mapping. | Shared fixture parser, network request route thực. |
| **Link đúng nhưng user B thấy note của A** | Cache chéo account hoặc backend authorization thiếu. | Session generation, scoped query, API principal/permission. |
| **Sau login bị mất link** | Pending destination bị xóa khi auth state thay đổi. | Restore/login state transitions, pending event lifetime. |
| **Sau logout link cũ vẫn hiện nội dung** | Back stack/saved state/thumbnail cache không bị re-scope. | UI/DB/image cache/OS surfaces theo account. |
| **Note có nhưng revision trong UI cũ** | Chỉ dùng cache stale, không revalidate hoặc offline indicator. | Server revision, local revision, TTL/lastVerified. |
| **Lưu trên Android ghi đè edit iOS** | Không dùng If-Match hoặc server không kiểm tra atomic. | Request precondition, 412 behavior, DB revision. |
| **Nhấn link sau khi note bị xóa mở note khác** | Tái sử dụng ID hoặc redirect mapping sai. | Tombstone/id uniqueness, server lookup contract. |
| **Link hoạt động online nhưng không khi offline** | Không có cache/scope không phù hợp/lease hết hạn. | Local state, owner, offline policy, device network. |
| **Người dùng mở link trong cùng domain Safari nhưng ở web** | Universal Links click context và preference. | Ngữ cảnh click, user override; không suy từ code parse. |
| **Link qua URL shortener mở trang web** | Redirect trung gian làm thay đổi handoff/association. | Chuỗi redirect, host cuối, OS behavior. |
| **Link cũ ngừng sau release** | Link format v1 bị bỏ hoặc association chỉ còn v2. | Compatibility matrix và fixtures v1/v2. |
| **Ghi chú offline được share nhưng người khác không mở được** | Local-only ID chưa có bản ghi trên backend. | Sync ACK, canonical ID mapping, share readiness. |
| **Ấn link nhận 403 rồi app refresh mãi** | Auth handler nhầm permission với expiry. | HTTP 401/403 contract, retry count. |
| **Attachment bị lộ qua link** | Auth chỉ bảo vệ note API, không bảo vệ ảnh/export. | Download permissions, signed URL policy và server audit. |

### 16.2. Cây quyết định khi link thất bại

~~~mermaid
flowchart TD
    TAP["User nhấn canonical URL"] --> OS{"OS giao cho app?"}
    OS -->|Không| ASSOC["Kiểm tra domain association, user prefs, browser fallback"]
    OS -->|Có| PARSE{"Parser nhận đúng noteId?"}
    PARSE -->|Không| FORMAT["Kiểm tra URL format/encoding/version"]
    PARSE -->|Có| AUTH{"Session đã xác minh?"}
    AUTH -->|Không| LOGIN["Restore/login; giữ pending destination"]
    AUTH -->|Có| FETCH{"Repository/API trả gì?"}
    LOGIN --> FETCH
    FETCH -->|200| REV["Kiểm tra scope, revision, local dirty"]
    FETCH -->|401| LOGIN
    FETCH -->|403| DENIED["Không có quyền; không lộ cache"]
    FETCH -->|404/410| MISSING["NotFound/Deleted theo policy"]
    FETCH -->|Offline| LOCAL["Kiểm tra cache và offline access"]
    REV --> OPEN["Mở đúng Note Detail hoặc Conflict"]
    LOCAL --> OPEN
~~~

Mỗi nhánh yêu cầu **bằng chứng ở đúng tầng**. Nếu parser đã nhận noteId mà server trả 403, đổi assetlinks.json sẽ không giải quyết quyền người dùng. Nếu OS không giao link tới app, sửa query Room sẽ không làm Verified App Links hoạt động.

### 16.3. Log đủ để chẩn đoán, không log dữ liệu ghi chú

Ví dụ telemetry an toàn:

~~~text
event=external_link_received
source=universal_link
format=v1
parse_result=VALID_NOTE_ROUTE

event=note_open_resolution
operation=OPEN_NOTE
result=ACCESS_DENIED
duration_ms=540
~~~

Không log **raw URL**, vì link tương lai có thể chứa share token hoặc query nhạy cảm; không log note body/title, access/refresh token, email hay ảnh. Nếu cần tương quan một bug, dùng **trace/request ID ngẫu nhiên và quyền truy cập có kiểm soát**, không dùng noteId là metric label khiến cardinality cao và lộ hành vi cá nhân.

### 16.4. Đừng sửa nhanh bằng những cách sau

| Workaround | Vấn đề tạo ra |
| --- | --- |
| Tin URL là bằng chứng note được phép xem. | Lộ dữ liệu nếu noteId được chia sẻ hoặc đoán được. |
| Dùng database row ID làm link. | Trùng ID giữa thiết bị/restore, mở nhầm nội dung. |
| Bỏ If-Match vì người dùng phàn nàn conflict. | Ghi đè sửa đổi trên thiết bị khác. |
| Lấy note body/title từ query URL. | Lộ nội dung trong logs, history, notification. |
| Khi 403 thì fallback sang cache bất kỳ. | Vượt quyền bị thu hồi hoặc lộ dữ liệu account khác. |
| Bật deep link trên một Activity exported mà không parse. | Chấp nhận Intent ngoài phạm vi và tấn công URL. |
| Chỉ xử lý onCreate/scene startup. | Warm start không điều hướng hoặc mất link. |
| Lưu token trong SavedState để login xong mở lại note. | Secret đi vào storage/log không thích hợp. |
| Auto-refresh sau mọi 403. | Retry loop khi quyền đã bị revoke. |
| Gộp app version và note revision. | Tự báo conflict hoặc overwrite sai. |
| Coi component cancellation là server rollback. | Tạo duplicate mutation khi retry. |

## 17. Ma trận kiểm thử hợp đồng và hành vi xuyên hai nền tảng

**Đây là ma trận đề xuất, không phải kết quả đã chạy.** Các ca cần được thực hiện trên test backend/domain/thiết bị có quyền, dùng dữ liệu giả. Kết quả phải ghi **PASS / FAIL / NOT RUN** dựa trên bằng chứng phù hợp, không suy từ việc code ví dụ trông hợp lý.

### 17.1. Canonical ID, schema và phiên bản

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **N01** | Tạo ghi chú trên Android, đọc qua API, mở trên iOS. | Cùng canonical noteId, cùng nội dung được phép, không trùng record. |
| **N02** | Tạo ghi chú trên iOS, mở link trên Android. | noteId giữ nguyên; Android không dùng rowId local làm key. |
| **N03** | Hai notes trùng title “Việc cần làm”. | ID khác nhau và link mở đúng từng note. |
| **N04** | Đổi title/notebook của note hiện có. | Canonical noteId không đổi nếu là cùng tài nguyên theo contract. |
| **N05** | Offline draft local-47 được server cấp noteId sau sync. | Mapping bền; attachment/outbox không còn trỏ sai. |
| **N06** | POST create commit nhưng response mất; retry cùng operationId. | Server chỉ tạo một note; client nhận lại đúng noteId. |
| **N07** | Android/iOS cùng load revision 7, iOS sửa thành 8, Android PATCH base7. | Server trả conflict/412; không ghi đè revision 8. |
| **N08** | Note payload schemaVersion 3, app chỉ hỗ trợ 2. | Migrate/compatibility hoặc UpdateRequired rõ; không tự hiểu sai field. |
| **N09** | App release version khác note revision. | UI/sync không lấy app version để xử lý conflict. |
| **N10** | Note bị soft delete rồi tạo note mới. | noteId cũ không bị tái sử dụng; link cũ không mở note mới. |

### 17.2. URL, domain association và lifecycle

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **N11** | Link canonical HTTPS với UUID lowercase. | Hai parser cùng trả OpenNote và đúng UUID. |
| **N12** | Host notes.example.evil.test hoặc HTTP. | Cả Android/iOS từ chối, không fetch URL thô. |
| **N13** | Encoded slash, path traversal, invalid UUID, overlong URL. | Parser từ chối không crash, không log raw URL. |
| **N14** | Link có token/query chưa cho phép hoặc userinfo. | Parser v1 từ chối; không xem query là quyền. |
| **N15** | Android bản ký release, verified App Links. | OS domain verification chính xác, tap từ app khác mở Sổ Tay khi user policy cho phép. |
| **N16** | Android app chưa cài, verification fail hoặc user chọn web. | HTTPS URL có web fallback an toàn. |
| **N17** | Android cold start bằng Intent ACTION_VIEW. | Không mất noteId; chờ auth và mở đúng note sau permission check. |
| **N18** | Android warm start/onNewIntent, note editor đang dirty. | Xử lý lựa chọn lưu/bỏ/hủy, không mất draft hoặc push trùng. |
| **N19** | iOS AASA + Associated Domains trên thiết bị thật. | Universal Link được giao ở các ngữ cảnh hỗ trợ; test xác định khi Safari fallback. |
| **N20** | iOS app chưa cài, mở link trong Safari. | Trang web không lộ private note; login/permission đúng. |
| **N21** | iOS scene đã mở, mở thêm link từ Mail/Notes. | Scene coordinator nhận sự kiện, điều hướng hợp lệ theo policy. |
| **N22** | iPad hai scenes và một link mới. | Không mở lặp trong hai scenes, không phá navigation khác ngoài policy. |
| **N23** | Cùng URL được giao hai callback cho một event. | Một hành động điều hướng hiệu dụng; click mới sau đó vẫn hoạt động. |
| **N24** | Link v1 cũ sau khi app/web hỗ trợ v2. | Route tương thích, không đổi noteId/quyền; không loop redirect. |

### 17.3. Xác thực, ngoại tuyến và đồng bộ

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **N25** | User signed-out nhấn link, rồi login account có quyền. | Pending destination được giữ; mở note sau khi xác minh phiên. |
| **N26** | User B nhấn link note thuộc A và B không có quyền. | AccessDenied; không đọc từ cache A hoặc lộ title/ảnh. |
| **N27** | A đang tải note, logout A/login B, callback A về muộn. | Session generation/scope chặn render và cache dưới B. |
| **N28** | Note tồn tại nhưng quyền READ bị thu hồi. | Backend từ chối; client không hiển thị cache trái offline policy. |
| **N29** | Link tới note đã xóa/di chuyển. | UX NotFound/Deleted/Moved đúng contract, không lộ note khác. |
| **N30** | Offline, account có cache đủ điều kiện của note. | Hiện nội dung cache và trạng thái stale/offline rõ. |
| **N31** | Offline, không cache hoặc sai account. | OfflineUnavailable, không giả tạo note hay dùng cache account khác. |
| **N32** | Link note đang có local dirty base7, server đã rev8. | Conflict/reconcile, không overwrite edit local hoặc server. |
| **N33** | Worker restore outbox cũ; server đã commit. | Retry idempotent, không tạo note/edit trùng, ACK đúng revision. |
| **N34** | User A logout, worker event A chạy khi B active. | Không gửi event A bằng token B. |
| **N35** | Refresh token hết hạn trong quá trình mở link. | ReauthRequired, giữ/hủy pending link theo policy, không retry vô hạn. |
| **N36** | API 403 và handler tự refresh. | Không refresh/redirect login loop; hiển thị trạng thái quyền đúng. |
| **N37** | Deep link mở note khi editor khác chưa commit. | Người dùng có đường lưu/giữ/cancel, không mất thay đổi. |
| **N38** | Android process death hoặc iOS app relaunch khi đang pending link. | Chỉ restore noteId intent có thể cho phép, xác minh lại phiên/quyền. |
| **N39** | Note export/attachment có ID hợp lệ nhưng user không có quyền. | Server kiểm tra object-level authorization, không lộ file. |
| **N40** | Sự kiện link chứa synthetic secrets trong query/header giả. | Telemetry không ghi URL/token/body; test canary ở những sink thực đã kiểm tra. |

### 17.4. Quy tắc đánh giá PASS

Một ca test có thể đạt ở **một phạm vi** nhưng chưa chứng minh toàn hệ thống:

| Bằng chứng | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Unit parser Kotlin/Swift | Hai parser xử lý fixture giống nhau. | OS đã verified App Links/Universal Links. |
| MockWebServer/URLProtocol test | Client tạo đúng request, xử lý 412/401/403/404. | Backend production áp transaction và ACL đúng. |
| Room/SwiftData integration | Mapping, cache scope và outbox local đúng. | Server đã commit idempotent. |
| Android instrumentation | Cold/warm Activity, navigation và login trên OS đã thử. | iOS Universal Link delivery đúng. |
| iOS XCUITest/device | Scene/NSUserActivity/navigation trên thiết bị đã thử. | Android assetlinks/signing đúng. |
| Auth/backend integration | Revision conflict, permission, idempotency theo server fixture. | Mọi cache/UI đã xóa dữ liệu cross-account. |
| End-to-end hai thiết bị | Contract ID/revision/link thật qua Android+iOS đã thử. | Tất cả OS/OEM/browsers luôn hành xử tương tự. |

**Không gán PASS cho N15/N19 bằng cách chỉ xem manifest/AASA JSON**. Cần có kết quả hệ điều hành/chạm link ở môi trường phù hợp. **Không gán PASS cho N07** nếu fake server chỉ được lập trình trả 412 vô điều kiện mà không thử cập nhật revision trong DB.

### 17.5. Thiết kế fixture chung Android và iOS

Một tệp test fixture có thể diễn đạt bằng JSON để hai platform đọc trong môi trường kiểm thử (đây là **ý tưởng**, bài STEP 4 không tạo file fixture riêng):

~~~json
{
  "name": "valid-canonical-note-link",
  "url": "https://notes.example/n/8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230",
  "expectation": {
    "kind": "NOTE_DETAIL",
    "noteId": "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230",
    "linkFormat": "V1"
  }
}
~~~

Thêm fixture cho host giả, invalid UUID, percent-encoded path, query/fragment, lowercase/uppercase, trailing slash, v1/v2. Dùng **cùng bộ inputs/expected output** trong Kotlin unit tests và Swift XCTest, không chỉ sao chép một bộ assert tương tự bằng tay rồi quên cập nhật một phía.

### 17.6. Kotlin unit test cho ID và host không hợp lệ

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.UUID

class NoteLinkContractTest {
    private val note = UUID.fromString(
        "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230"
    )

    @Test
    fun validLinkMapsToCanonicalNote() {
        val result = parseNoteLink(canonicalNoteUrl(note))
        assertEquals(LinkParseResult.OpenNote(note), result)
    }

    @Test
    fun maliciousHostIsRejected() {
        val url = "https://notes.example.evil.test/n/" + note
        assertTrue(parseNoteLink(url) is LinkParseResult.Unsupported)
    }

    @Test
    fun queryAndExtraPathAreRejected() {
        val base = canonicalNoteUrl(note)
        assertTrue(
            parseNoteLink(base + "?token=CANARY_TEST_ONLY")
                is LinkParseResult.Unsupported
        )
        assertTrue(
            parseNoteLink(base + "/edit")
                is LinkParseResult.Unsupported
        )
    }
}
~~~

**Điều kiện để chạy:** ví dụ trước dùng **android.net.Uri**, nên test Android có thể cần **instrumentation test hoặc Android-compatible test runtime (ví dụ Robolectric)**; một JUnit JVM trơn có thể không thực thi Uri.parse theo Android stub. Đừng ghi “unit JVM PASS” nếu chỉ compile code mà Uri chưa được thực thi. Test trên Android runtime là bằng chứng parser Android, không là bằng chứng domain verified.

### 17.7. Swift XCTest cho cùng URL fixture

~~~swift
import XCTest
import Foundation

final class NoteLinkContractTests: XCTestCase {
    func testValidLink() throws {
        let url = try XCTUnwrap(URL(
            string: "https://notes.example/n/" +
                "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230"
        ))
        let expected = try XCTUnwrap(
            UUID(uuidString:
                "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230")
        )
        XCTAssertEqual(parseNoteLink(url), .openNote(expected))
    }

    func testFakeHostAndQueryRejected() throws {
        let fakeHost = try XCTUnwrap(URL(
            string: "https://notes.example.evil.test/n/" +
                "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230"
        ))
        let query = try XCTUnwrap(URL(
            string: "https://notes.example/n/" +
                "8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230" +
                "?token=CANARY_TEST_ONLY"
        ))
        XCTAssertEqual(parseNoteLink(fakeHost), .unsupported)
        XCTAssertEqual(parseNoteLink(query), .unsupported)
    }
}
~~~

Code giả định **parseNoteLink** đã ở target/module test có thể truy cập; Foundation/XCTest trên phiên bản Apple SDK được dự án hỗ trợ. **XCTest parser PASS không chứng minh iOS đã nhận Universal Link qua NSUserActivity**. Muốn khẳng định handoff, cần test ở OS/device/simulator trong điều kiện thực tế.

### 17.8. Test race bằng barrier thay vì sleep

Với tình huống N27:

~~~mermaid
sequenceDiagram
    participant TEST as Test Harness
    participant APP as Sổ Tay UI/Coordinator
    participant API as Fake Note API
    TEST->>APP: Đăng nhập A, generation 21
    TEST->>APP: Mở link N-001
    APP->>API: GET N-001 với scope A
    TEST->>API: Giữ response chưa trả
    TEST->>APP: Logout A, login B, generation 22
    TEST->>API: Thả response cũ của A
    API-->>APP: 200 note A, rev7
    APP->>APP: Bỏ response A cho UI B
    TEST->>APP: Assert B không thấy body/title/cache A
~~~

Sử dụng **CompletableDeferred/TestDispatcher** ở Kotlin, **continuation/fake async service** ở Swift hoặc một fake HTTP server có barrier. Cần assert cả **session generation, rendered UI, scoped repository và network principal**; sleep ngẫu nhiên không ép được interleaving một cách đáng tin.

Thêm biến thể: hai request PATCH cạnh tranh ở base revision 7. Backend fixture phải thật sự thực hiện **transaction check-and-update**, khiến chỉ một request thành công, request kia nhận conflict. Một fake luôn trả 412 mà không giữ revision không chứng minh logic server.

### 17.9. Ma trận OS delivery riêng

| Trường hợp | Android | iOS |
| --- | --- | --- |
| **Cold start** | Activity onCreate nhận ACTION_VIEW; chờ AuthCoordinator. | Scene connection/NSUserActivity hoặc SwiftUI URL entrypoint; chờ auth. |
| **Warm start** | onNewIntent theo task/launch policy; không duplicate back stack. | scene continue/onOpenURL; đúng scene owner. |
| **App không cài** | HTTPS browser fallback. | Safari/web fallback. |
| **Domain association sai** | Hệ thống có thể mở web; kiểm tra assetlinks/signing. | Hệ thống có thể mở Safari; kiểm tra AASA/entitlements. |
| **Người dùng chọn web** | Tôn trọng OS link preference. | Tôn trọng ngữ cảnh/user preference. |
| **Thiết bị offline** | Link giao được hay không tùy nguồn; note load theo cache policy. | Tương tự; không giả app được cài sẽ có sẵn note. |
| **Process death/termination** | Restored route không tự cấp quyền. | Restored scene path không tự cấp quyền. |
| **Hai link liên tục** | Coordinator latest-wins/queue theo policy. | Coordinator + scene policy tương đương. |

Trước khi đóng issue liên quan link, ghi **app build, OS version, signing identity, source app, browser state, domain verification, account/workspace, server status và screenshot dùng dữ liệu giả**. Không đính kèm token hoặc note body thật vào bug report.

### 17.10. Mẫu báo cáo test

~~~text
Test ID: N07
Builds: Android 2.1-test, iOS 2.3-test
Backend: Fake/staging với optimistic concurrency thật
Account: A / workspace W-1, noteId=UUID mẫu
Precondition: cả hai tải revision=7
Interleaving:
  1. iOS PATCH If-Match r7, server ACK revision=8
  2. Android PATCH If-Match r7
Expected:
  Android nhận 412, không ghi đè server revision=8
  Local Android edit còn ở CONFLICT, không bị xóa
  Note ID không đổi, cùng link vẫn mở bản hiện hành có quyền
Actual: ...
Evidence:
  DB revisions, HTTP status, UI conflict screen,
  outbox state, sanitized server audit
Status: PASS / FAIL / NOT RUN
~~~

**Không cho test giả tạo số liệu PASS**: nếu chưa có staging backend, kiểm thử parser và UI trước, còn N07 backend transactional/N15 Android verified/N19 iOS Universal Links để **NOT RUN** với lý do rõ. Điều này giúp Prime/nhóm QA biết phần nào đã được chứng minh và phần nào còn rủi ro.

## 18. Bài thực hành tích hợp: một ghi chú, hai nền tảng, nhiều đường mở

### 18.1. Đề bài và dữ kiện cố định

Nhóm phát triển **Sổ Tay** phải giao một tính năng: “Người dùng có thể tạo hoặc sửa ghi chú trên Android/iOS, chia sẻ URL HTTPS, và mở đúng ghi chú trong app nhận link sau khi xác minh quyền.”

Hai bản native đã có các thành phần cơ bản (giả định để làm bài): màn hình danh sách/editor, lưu cục bộ, backend login/API, HTTP client và quyền Internet. **Bài này không yêu cầu triển khai lại toàn bộ ứng dụng**, mà tập trung vào **noteId, revision và external-link routing**. Cần ghi thêm phần phụ thuộc nào chưa triển khai thật khi đánh giá kết quả.

| Trường | Giá trị giả định |
| --- | --- |
| Account A | Có READ/EDIT trên note trong W-1. |
| Account B | Không có quyền trên note của A/W-1, trừ khi được cấp riêng. |
| Notebook | NB-1, thuộc workspace W-1. |
| Note | N-001 hiển thị, canonical ID **8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230**. |
| Initial revision | 7, ETag mẫu "note-r7". |
| Sau một update hợp lệ | Revision 8, ETag mẫu "note-r8". |
| Android D-A | Kotlin/Compose, Room, WorkManager nếu có offline sync. |
| iOS D-I | SwiftUI hoặc UIKit, local store, URLSession. |
| URL v1 | https://notes.example/n/8ce5b99c-6b10-4ae6-ae39-8e2fc09fd230 |
| Offline draft | local-47 (nếu chọn phương án server cấp ID), outbox O-A. |
| Auth state | Có thể ACTIVE, SIGNED_OUT, RESTORING, REAUTH_REQUIRED. |
| Mạng | Online/offline theo từng kịch bản. |

**Đây đều là giá trị học tập**. Domain notes.example và fingerprint trong các đoạn cấu hình chưa được triển khai thật; khi kiểm thử OS association cần dùng domain staging do nhóm kiểm soát. Không sử dụng account, token hoặc ghi chú thật trong test.

### 18.2. Nhiệm vụ A — Viết hợp đồng ID

Hãy lập một tài liệu ngắn trả lời:

1. noteId toàn cục là **UUID hay opaque server ID**? Ai tạo, server xác nhận như thế nào?
2. Khi offline, local ID khác canonical ID ra sao? Lúc nào nút Share Link được bật?
3. Khi title/notebook đổi, noteId có đổi không?
4. Khi xóa note, noteId có tái sử dụng không?
5. Backend/Android/iOS có chấp nhận UUID uppercase, trailing slash hoặc query tracking không?
6. Những loại ID nào **không được** lẫn với noteId: Room rowId, Core Data object ID, idempotency key, network attempt ID?

**Đầu ra:** bảng field/type/owner/format/lifetime và ít nhất ba bất biến về tính duy nhất, mapping, account scope. Không dùng title N-001 như khóa liên kết giữa hai thiết bị.

### 18.3. Nhiệm vụ B — Xác định contract phiên bản

Giải thích:

~~~text
Note ID: UUID mẫu, bất biến
Server revision lúc đầu: 7
Server ETag: "note-r7"
Payload schemaVersion: 2
Link format: v1
Android app version: 2.1
iOS app version: 2.3
~~~

Với mỗi version, trả lời **ai cấp, lúc nào thay đổi, có dùng chống ghi đè không**. Xây request PATCH dùng **If-Match** hoặc expected revision nhất quán, và response 412 khi stale.

Đừng tăng note revision chỉ vì app được cập nhật. Đừng parse nội dung ETag tự động để suy revision nếu backend công bố nó là opaque validator.

### 18.4. Nhiệm vụ C — Mở link trên Android và iOS

Thiết kế và triển khai **một canonical URL format** trong cả hai app:

~~~text
https://notes.example/n/{canonicalNoteId}
~~~

Android cần:

1. Intent filter HTTPS host/path đúng; **android:exported** phù hợp.
2. Assetlinks file trên domain thử nghiệm cùng SHA-256 certificate đúng bản cài.
3. Nhận cold start Intent và warm onNewIntent theo task policy.
4. Parse/validate URL, chuyển Destination.Note(UUID) vào coordinator.
5. Sau auth, tải note qua repository theo account/workspace rồi mở Compose detail.

iOS cần:

1. Associated Domains entitlement với domain thử.
2. AASA trên web server có Team/Bundle ID và components/path phù hợp.
3. Nhận NSUserActivity/onOpenURL hoặc UIKit scene callback theo lifecycle app.
4. Cùng parser policy, giữ pending link khi RESTORING/login.
5. Sau auth, mở đúng note trong NavigationStack hoặc UIKit coordinator.

Với **notes.example giả**, chỉ có thể demo parser/flow nội bộ; **không được ghi PASS cho verified App Links/Universal Links** cho tới khi có host/certificate/entitlements thật trên môi trường test.

### 18.5. Nhiệm vụ D — Tạo bảng expected cho sáu trạng thái

Lập bảng tự đối chiếu:

| Trạng thái khi nhấn link | Kỳ vọng tối thiểu |
| --- | --- |
| A có quyền, app chạy | Mở note UUID đúng, revision hiện hành theo chính sách. |
| App signed-out | Giữ noteId intent, login rồi re-authorize. |
| B không có quyền | AccessDenied, không hiện cache A. |
| A offline, có cache hợp lệ | Hiển thị bản offline/stale có nhãn, theo policy. |
| A offline, không có cache | OfflineUnavailable với retry, không dựng nội dung. |
| Note đã bị xóa hoặc di chuyển | Xử lý 404/410/moved theo backend contract và privacy policy. |

Khi làm bài, **không mô tả 403 bằng việc bắt người dùng login vô hạn**. Nếu user A hết hạn token, 401/refresh có nhánh riêng; nếu quyền bị thu hồi, login lại không tự cấp lại quyền.

### 18.6. Nhiệm vụ E — Hai thiết bị cập nhật cùng note

Đây là **kịch bản độc lập** với bài test xóa note/offline chưa sync:

~~~text
t0: Android D-A và iOS D-I cùng GET note rev7.
t1: D-I sửa body, PATCH If-Match "note-r7".
t2: Server ACK rev8, ETag "note-r8".
t3: D-A vẫn có base rev7 và chỉnh title.
t4: D-A PATCH If-Match "note-r7".
t5: Server trả 412 vì revision đã là 8.
~~~

Yêu cầu:

- Server **không bị ghi đè rev8** tại t4.
- Android vẫn giữ thay đổi local chưa gửi.
- UI thể hiện conflict và có cách hợp nhất hoặc tạo bản sao theo policy.
- Sau resolution hợp lệ, server tạo revision tiếp theo đúng contract.
- Link canonical tới noteId **không đổi** qua t0–t5.

Nếu merge title/body độc lập, hãy giải thích **điều kiện chứng minh chúng không xung đột** và kiểm tra lại revision trước commit; không tự coi mọi field edits đều merge an toàn.

### 18.7. Nhiệm vụ F — Một note mới khi offline

Kịch bản khác (reset fixture):

~~~text
t0: Android D-A offline, tạo local draft local-47.
t1: User nhấn Share Link.
t2: App chưa có server ACK hoặc server canonical ID.
t3: Mạng trở lại, create với idempotency key O-A.
t4: Server cấp canonical noteId, revision=1.
t5: App lưu mapping local-47 -> canonical noteId.
t6: Share Link tạo URL dùng canonical noteId.
~~~

Yêu cầu kiểm tra:

- Tại t1, app thông báo cần đồng bộ trước khi chia sẻ xuyên máy, hoặc có quy trình đã thiết kế đảm bảo link dùng được.
- Tại t3–t4, nếu server commit nhưng response mất, retry **cùng idempotency key**, không tạo note thứ hai.
- Tại t5, local mapping và attachment refs cập nhật nhất quán.
- iOS mở URL ở t6 thấy note mới sau login và được cấp quyền; không dùng local-47 của Android.

Nếu nhóm chọn **client-generated canonical UUID** ngay từ t0, sửa kỳ vọng tương ứng nhưng vẫn phải chứng minh **server đã tiếp nhận và người nhận có quyền** trước khi tuyên bố link dùng được.

### 18.8. Nhiệm vụ G — Race khi nhận link và đổi account

Dùng fake barrier:

~~~text
t0: A/W-1 ACTIVE, generation=21.
t1: D-A nhận link N-001, gửi GET; fake server giữ response.
t2: User logout A, login B/W-2; generation=22.
t3: Fake server trả 200 nội dung N-001 của A.
t4: Kiểm tra UI/cache/outbox dưới B không có nội dung A.
~~~

Thực hiện lại trên iOS với async/await và một fake note repository. Test **thứ tự sự kiện có điều khiển**, không chỉ chạy sleep rồi “thỉnh thoảng lỗi”. Ghi bằng chứng request được gửi với principal A, nhưng callback đã bị vô hiệu cho presentation B. Backend phải từ chối request mới từ B nếu B không có quyền.

### 18.9. Nhiệm vụ H — Khả năng tương thích và fallback web

Lập kế hoạch chuyển link v1 → v2:

1. Trong giai đoạn nào backend trả v1 và v2?
2. Các bản app cũ còn mở được URL nào?
3. Assetlinks/AASA/intent filters cập nhật ra sao?
4. Website hành xử thế nào nếu app chưa cài, session chưa đăng nhập?
5. Link tới note bị xóa/di chuyển hoặc B không có quyền thì hiện gì?
6. Có dùng một URL shortener/redirect ngoài domain? Nó ảnh hưởng verified links thế nào?
7. Test Android/iOS trên thiết bị thật gồm các nguồn click nào?

Không tự xóa toàn bộ link v1 đã chia sẻ khi phát hành v2 nếu chưa có compatibility policy.

### 18.10. Nhiệm vụ I — Bàn giao test report và rủi ro còn mở

Chọn **ít nhất 12 ca N01–N40**, bắt buộc có:

- Tạo note một OS, mở trên OS kia.
- URL host giả/invalid ID/query secret.
- Android cold/warm start.
- iOS Universal Link/scene callback.
- App signed-out mở link sau login.
- Account B không có quyền và cache isolation.
- Revision 7/8 với If-Match 412.
- Local draft offline chưa có canonical ID.
- Note bị xóa/moved.
- Worker/outbox idempotency.
- Link v1 sau nâng cấp v2.
- Synthetic secret không vào log.

Mẫu nộp:

~~~text
Test ID: N27
Builds: Android / iOS + OS / signing / simulator-or-device
Backend: controlled fake/staging
Account: A/W-1 -> B/W-2
Precondition: note UUID mẫu, A authorized, B unauthorized
Actions: hold GET(A), switch to B, release GET(A)
Expected:
  no A body/title in B UI or cache
  no B credential used for A request
  pending route handled per policy
Actual: ...
Evidence: screen, scoped DB snapshot, server request principal
Status: PASS / FAIL / NOT RUN
Unverified assumptions: ...
~~~

**Không dùng token thật hoặc ghi chú cá nhân thật trong test report.** Nếu domain verification chưa chạy do thiếu host/thiết bị, đánh dấu N15/N19 **NOT RUN**, không coi unit parser là bằng chứng thay thế.

### 18.11. Tự đối chiếu chất lượng thiết kế

Một giải pháp phù hợp phải có:

1. **Một canonical noteId** cho cùng note, bền qua hai OS, đổi title, app upgrade và chuyển notebook đúng contract.
2. **Revision/ETag do backend xác nhận**; stale edit không ghi đè dữ liệu mới.
3. **Một URL HTTPS canonical** không chứa nội dung/token mặc định, với domain association đúng.
4. **Một validated destination** nhận từ mọi nguồn link, không mở note chỉ vì parse thành công.
5. **Login/restore/account switch** giữ đích điều hướng nhưng không lộ dữ liệu chéo.
6. **Offline state và conflict state** rõ, không báo “đã đồng bộ” khi chưa có server ACK.
7. **Dedupe phù hợp** với một event, không chặn người dùng nhấn lại link sau đó.
8. **Web fallback và link v1/v2 compatibility** có chính sách và test thật.
9. **Bằng chứng nhiều lớp**, phân biệt parser test, OS association test và backend authorization test.

Một thiết kế **chưa đạt** là lưu rowId Android trong URL, bỏ If-Match, rồi ở iOS tự sinh UUID khác và cho đọc dữ liệu cache vì link có format đúng. Giao diện có thể giống nhau nhưng **ngữ nghĩa tài nguyên, phiên bản và quyền truy cập hoàn toàn không thống nhất**.

## 19. Checklist triển khai và phát hành Sổ Tay trên Android/iOS

### 19.1. Định danh ghi chú và storage

- [ ] Canonical noteId có **format, nguồn cấp, unique constraint và lifetime** rõ.
- [ ] Không dùng Room rowId, Core Data object ID, filename, note title hoặc timestamp làm global note identity.
- [ ] Một noteId không được tái sử dụng sau khi note bị xóa.
- [ ] Local draft ID và canonical ID có **mapping bền/transactional** khi server cấp ID sau sync.
- [ ] Outbox create dùng **idempotency key cố định** khi retry cùng một ý định, không tạo record trùng.
- [ ] Android và iOS đọc/ghi **cùng một JSON/API contract** cho noteId, workspace, title/body và revision.
- [ ] Database local tách theo account/workspace hoặc có cơ chế scope tương đương, không hiển thị nhầm ghi chú account khác.
- [ ] Ảnh và attachment file references dùng canonical noteId + scope, không chỉ tên file dễ trùng.
- [ ] Migration Room/SwiftData/Core Data giữ noteId, mapping, revision và local drafts.
- [ ] Backup/restore không làm một local row có vẻ là note server mới khi chưa được ACK.

### 19.2. Phiên bản, concurrency và API

- [ ] **Note revision** tách khỏi schemaVersion, linkVersion, appVersion và DB schemaVersion.
- [ ] Backend cấp/tăng revision tại **transaction commit** theo contract, không dựa client timestamp.
- [ ] Client ghi sửa bằng **If-Match/expectedRevision**; server thực thi precondition atomic.
- [ ] 412/409 được phân loại đúng và có UX **Conflict**, không xóa local edits.
- [ ] 401/403/404/410/429/5xx có hành vi khác nhau; không retry/refresh vô hạn.
- [ ] ETag được coi là **opaque validator**; nếu If-Match, dùng strong ETag đúng semantics.
- [ ] Server create/update/delete có idempotency hoặc state reconciliation phù hợp retry.
- [ ] ACK được kiểm tra đúng noteId/account/workspace/revision trước khi đánh dấu SYNCED.
- [ ] Note đã delete/move có contract rõ; không redirect sang đối tượng khác mà lộ quyền.
- [ ] Lịch sử revision chỉ được mở khi server có snapshot và authorization tương ứng.
- [ ] API attachment, export, revisions và note detail đều kiểm tra object-level permission.

### 19.3. Canonical link và parser

- [ ] Một **HTTPS canonical URL** dùng chung cho Android/iOS/web.
- [ ] URL không chứa body/title/email/access token/refresh token mặc định.
- [ ] noteId trong URL bất biến khi title hoặc notebook thay đổi theo move contract.
- [ ] Parser kiểm tra scheme, host, port, userinfo, path segments, UUID, length, query/fragment policy.
- [ ] URL encoding/IDN/Unicode/lookalike host, dot segments và encoded slash có regression tests.
- [ ] Parser không tự dùng URL untrusted làm API base URL hoặc WebView đính kèm credential.
- [ ] V1/v2 link format có compatibility policy, web redirects được kiểm soát và không loop.
- [ ] Không dùng link là authorization; backend vẫn check account/workspace/note.
- [ ] Share capability/invitation nếu có được tách riêng với canonical private link, có expiry/revocation.
- [ ] Browser fallback không đưa private note body vào Open Graph, metadata hoặc preview công khai.

### 19.4. Android App Links

- [ ] AndroidManifest chứa ACTION_VIEW, DEFAULT/BROWSABLE, HTTPS host/path đúng.
- [ ] Exported Activity nhận external Intent qua **parser và auth router**, không mở note trực tiếp.
- [ ] assetlinks.json có **package name + SHA-256 của certificate ký bản được cài**.
- [ ] Các build Debug/Staging/Release có association/signing configuration không lẫn.
- [ ] Đã kiểm tra **domain verification thực** trên ít nhất một thiết bị/OS hỗ trợ; không chỉ chạy explicit intent.
- [ ] Đã kiểm tra cold start **onCreate** và warm **onNewIntent** theo task/launch mode.
- [ ] App Links fallback browser và user preference có UX hợp lý khi OS không giao app.
- [ ] Compose Navigation không double-handle link nếu Navigation và custom router cùng tồn tại.
- [ ] launchSingleTop/popUpTo/back stack rules không làm mất editor draft.
- [ ] Android rotation/process death có đường khôi phục noteId intent nhưng không khôi phục quyền/token từ navigation.

### 19.5. iOS Universal Links

- [ ] Associated Domains entitlement dùng đúng **applinks:host**, Team ID và Bundle ID.
- [ ] AASA phục vụ qua HTTPS đúng đường/định dạng, gồm paths/components link đang hỗ trợ.
- [ ] Đã thử **tap link thật** từ nguồn bên ngoài; không kết luận từ việc gõ URL trong Safari.
- [ ] SwiftUI onOpenURL/onContinueUserActivity hoặc UIKit SceneDelegate nhận cold/warm state theo lifecycle đã chọn.
- [ ] Nếu nhiều callback nhận một event, coordinator không push hai màn hình trùng.
- [ ] iPad multi-scene có policy scene owner và session invalidation rõ.
- [ ] SceneStorage/AppStorage không giữ token hoặc note body để tái điều hướng.
- [ ] Keychain credential restore không được coi là quyền truy cập hiện tại khi server đã revoke.
- [ ] NavigationStack/UIViewController không bị điều hướng từ callback sau khi scene/view owner đã không còn.
- [ ] Universal Link có web fallback khi app chưa cài/association chưa sẵn sàng/user chọn Safari.

### 19.6. Tài khoản, offline và background

- [ ] Pending destination chỉ mang noteId/route metadata nhỏ, không chứa secret và có cơ chế tiêu thụ/hủy.
- [ ] RESTORING và LOGIN_REQUIRED vẫn giữ link hợp lệ theo UX, nhưng login không tự trao quyền.
- [ ] User B không thấy cache/title/body/thumbnail của A khi nhấn link thuộc A.
- [ ] Request và callback kiểm tra **session generation + account/workspace scope** tại điểm áp kết quả.
- [ ] Khi nhận hai links liên tục, latest-wins/queue/multi-scene policy được định nghĩa và test đồng nhất.
- [ ] Dedupe không chặn lần nhấn hợp lệ về sau tới cùng note.
- [ ] Offline open theo **scope và offline access policy**, có nhãn stale và trạng thái unavailable.
- [ ] Local dirty note không bị server refresh ghi đè khi mở link.
- [ ] User có editor chưa lưu được lưu nháp/bỏ/hủy theo chính sách trước khi mở link mới.
- [ ] WorkManager/background URLSession/outbox không dùng active token của account khác.
- [ ] Server revoke quyền được cưỡng chế ở backend kể cả khi app chưa nhận push/cập nhật UI.
- [ ] Chỉ hiện “Đã đồng bộ” sau ACK phù hợp; local save không đồng nghĩa remote sync.

### 19.7. Test, logging và release readiness

- [ ] Android/iOS dùng chung **link fixtures** về accepted/rejected/canonical ID.
- [ ] Có test ETag/412 với backend thực hiện check-and-update, không fake trả 412 vô điều kiện.
- [ ] Có test A→B đổi account trong khi GET cũ còn pending, callback không lộ dữ liệu A.
- [ ] Có test offline draft → server canonical ID mapping và retry create idempotent.
- [ ] Có test deleted/moved note, permission denied, no-network/no-cache và offline-cache được phép.
- [ ] Có test Android verified App Links và iOS Universal Links ở đúng môi trường OS/signing.
- [ ] Có test web fallback khi app chưa cài và compatibility link v1/v2.
- [ ] Có test nhiều scene/windows và note editor đang dirty nếu sản phẩm hỗ trợ.
- [ ] Log/analytics không chứa URL nguyên văn, note title/body, signed share token hoặc Authorization.
- [ ] Dùng **synthetic secrets** trong test security để phát hiện rò khi lỗi/parser fail.
- [ ] Test report có platform/OS/build/backend/principal/actual/evidence và **PASS/FAIL/NOT RUN**.
- [ ] Chưa có domain thực thì **N15/N19 chưa được coi PASS**, dù code parser compile.
- [ ] Backend permission kiểm tra độc lập được, không chỉ ẩn nút/nội dung trong UI.

### 19.8. Những câu hỏi chặn phát hành

Trước khi phát hành, đội phát triển và QA nên trả lời:

1. Một link được tạo trên Android có mở **cùng canonical noteId** trên iOS với tài khoản được phép không?
2. Khi hai app sửa revision 7, request thứ hai có bị **412/conflict** đúng thời điểm không?
3. Khi note được rename, move hoặc delete, link cũ dẫn đến đâu và **có lộ thông tin cho user không có quyền** không?
4. Nếu app chưa login hoặc process vừa cold start, destination có được giữ an toàn cho tới khi auth xong không?
5. Khi B nhận link của A, có chắc **UI, DB, image cache và backend** không lộ dữ liệu A không?
6. Khi Android App Links/iOS Universal Links không được verified, người dùng nhận được trải nghiệm web fallback nào?
7. Nếu note mới chỉ có local ID, app có hứa link xuyên thiết bị trước server ACK không?
8. Nếu công việc ngoại tuyến được restore, liệu idempotency key và revision có còn đủ để chống duplicate/overwrite không?
9. Những ca **NOT RUN** còn lại là gì, chúng ảnh hưởng đến release promise nào?

Nếu một câu hỏi quan trọng chưa có câu trả lời hoặc evidence, ghi rõ **rủi ro và phạm vi chưa được xác minh**, thay vì gọi toàn bộ tính năng “liên kết ghi chú đã hoàn tất”.

## 20. Tài liệu tham khảo và kết luận

API, tên callbacks và những ràng buộc hệ điều hành có thể khác theo **phiên bản Android, AndroidX Navigation, Kotlin/Compose, iOS/SwiftUI/UIKit, signing, cấu hình domain và target SDK**. Những đường dẫn sau là tài liệu chính thức/tiêu chuẩn để đối chiếu khi thực thi trên dự án thật. Các ví dụ trong bài **chưa được chạy trên một project hoặc domain thực**; test matrix chỉ mô tả expected outcomes.

### 20.1. Định danh, HTTP và concurrency

- [RFC 9562 – Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562) — format, UUID versions và nguyên tắc sinh định danh.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — ETag, conditional requests, If-Match, status codes 401/403/404/412/428 và HTTP methods.
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — chính sách HTTP caching, stale response và validators.
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm tra quyền ở từng resource/operation, least privilege.
- [OWASP – API Security Top 10](https://owasp.org/API-Security/) — các rủi ro như Broken Object Level Authorization.
- [OWASP – Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — kiểm tra dữ liệu từ URL/request không tin cậy.

### 20.2. Android: App Links, Compose và lưu trữ

- [Android Developers – App Links](https://developer.android.com/training/app-links) — liên kết web tới ứng dụng.
- [Android Developers – Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks) — verified links, Digital Asset Links, domain verification.
- [Android Developers – Intents and intent filters](https://developer.android.com/guide/components/intents-filters) — ACTION_VIEW, BROWSABLE, Activity entrypoints và external intents.
- [Google – Digital Asset Links](https://developers.google.com/digital-asset-links) — quan hệ app–website và assetlinks.json.
- [Android Developers – Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation) — route state, deep links, back-stack management.
- [Android Developers – App architecture](https://developer.android.com/topic/architecture) — UI/data layers, single source of truth.
- [Android Developers – StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow) — luồng trạng thái và sự kiện trong Kotlin.
- [Android Developers – Room](https://developer.android.com/training/data-storage/room) — entity/DAO, migration và local persistence.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — background work và retry; cần business outbox riêng.
- [Android Developers – Android Keystore](https://developer.android.com/privacy-and-security/keystore) — quản lý khóa và dữ liệu nhạy cảm.

### 20.3. iOS: Universal Links và vòng đời scene

- [Apple Developer – Supporting Universal Links in Your App](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app) — Associated Domains và AASA.
- [Apple Developer – Allowing Apps and Websites to Link to Your Content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content) — liên kết app–domain.
- [Apple Developer – NSUserActivity](https://developer.apple.com/documentation/foundation/nsuseractivity) — nhận ngữ cảnh web và các hệ thống activity.
- [Apple Developer – SwiftUI NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack) — navigation state và route presentation.
- [Apple Developer – SwiftUI Scene](https://developer.apple.com/documentation/swiftui/scene) — vòng đời window/scene.
- [Apple Developer – UIKit UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate) — scene connection, URL contexts và user activity.
- [Apple Developer – URLComponents](https://developer.apple.com/documentation/foundation/urlcomponents) — parse và xây dựng URL.
- [Apple Developer – Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency) — actors, async/await và cancellation.
- [Apple Developer – Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — credential storage không thuộc UI route.
- [Apple Developer – SwiftData](https://developer.apple.com/documentation/swiftdata) — model/context và lưu dữ liệu cục bộ.
- [Apple Developer – Core Data](https://developer.apple.com/documentation/coredata) — persistent storage và migration.

### 20.4. Quy tắc năm câu hỏi khi review một liên kết ghi chú

Khi nhận bất kỳ yêu cầu “Tạo link tới một note”, hãy hỏi:

1. **ID nào?** Đây có phải canonical noteId ổn định, không phải database rowId hoặc title?
2. **Version nào?** Link chỉ mở note hiện tại hay snapshot revision cụ thể? Request edit có If-Match không?
3. **Ai được quyền?** Link chỉ nêu đích hay có share capability được thiết kế riêng? Backend có kiểm tra note-level ACL không?
4. **Mở từ đâu và lúc nào?** Android/iOS có nhận cold/warm start, giữ pending link qua login, xử lý nhiều scene, offline và editor chưa lưu không?
5. **Đã kiểm chứng chưa?** Unit parser, device association, backend revision/permission, tài khoản A/B và web fallback có bằng chứng riêng không?

### 20.5. Tổng kết

Để một sổ tay native hoạt động nhất quán trên Android và iOS, **mã ghi chú, phiên bản và hành vi mở liên kết phải là một hợp đồng sản phẩm**, không phải ba tính năng tách rời. **Canonical noteId** giúp một URL luôn nhận diện cùng tài nguyên; **server revision/ETag và optimistic concurrency** ngăn sửa đổi stale ghi đè dữ liệu mới; **HTTPS App Links/Universal Links** đưa URL tới đúng app khi OS, domain và người dùng cho phép; còn **validated destination + auth/repository** quyết định có được hiển thị nội dung hay không.

Trong thực tế, phần khó nhất thường nằm ở những thời điểm chuyển tiếp: ghi chú chưa sync, request timeout, account vừa đổi, app đang khôi phục phiên, user nhấn link trong lúc editor có draft, hoặc note đã bị di chuyển/xóa. Một thiết kế có **ID bất biến, version được server xác nhận, URL parser nghiêm ngặt, trạng thái điều hướng rõ, offline policy và kiểm thử nhiều tầng** sẽ giúp người dùng mở đúng ghi chú từ bên ngoài ứng dụng mà không mất dữ liệu, không mở nhầm phiên bản và không vượt quyền truy cập.
