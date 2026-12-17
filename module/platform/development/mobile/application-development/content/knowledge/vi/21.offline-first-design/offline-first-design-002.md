# Thiết kế local source of truth cho trạng thái hiển thị

## 1. Mở ứng dụng khi không có mạng: màn hình lấy sự thật ở đâu?

Kỹ thuật viên mở ứng dụng **FieldNotes** trong tầng hầm không có sóng để kiểm tra biên bản bảo trì. Ngày hôm qua, anh đã tải công việc, thêm ghi chú và lưu bản nháp. Nếu màn hình phụ thuộc trực tiếp vào phản hồi HTTP, hôm nay nó có thể chỉ hiển thị vòng quay **Đang tải** hoặc trang lỗi, mặc dù dữ liệu cần thiết vẫn có trên thiết bị. Nếu mạng trở lại, callback API lại cập nhật giao diện bằng một bản cũ hơn thay đổi đang nhập, ứng dụng còn có nguy cơ **mất dữ liệu mà người dùng tưởng đã lưu**.

Trong chương **Thiết kế ngoại tuyến** của học phần **MOBILE_APPLICATION_DEVELOPMENT**, bài này tập trung thiết kế **local source of truth cho trạng thái hiển thị**. Theo phạm vi học phần, người học xây dựng, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Mục tiêu không phải chỉ thêm một cache vào API client: đó là **xác lập nơi dữ liệu hiển thị được đọc, nơi thay đổi được cam kết và nơi server được hợp nhất về local**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **local source of truth**, **server authority**, **cache**, **UI state** và dữ liệu đang chỉnh chưa được cam kết.
2. Thiết kế luồng **UI quan sát local repository/database**, network sync cập nhật local, không cập nhật View trực tiếp từ callback.
3. Xây read model có **nội dung, tính mới, trạng thái lưu/sync và lỗi** riêng biệt.
4. Tạo lệnh **lưu cục bộ + outbox trong một transaction**, tránh mất thay đổi khi process death.
5. Xử lý refresh dữ liệu từ server có **revision, conflict và ACK đến muộn** mà không ghi đè bản nháp đang sửa.
6. Sử dụng **Room/Flow/StateFlow/Compose** và **SwiftData/Core Data/SwiftUI** theo owner/lifecycle thích hợp.
7. Phân biệt trạng thái mạng với kết quả backend, thiết kế scheduler nền Android/iOS tương ứng.
8. Giải quyết **dữ liệu cũ (stale)**, bootstrap, phân trang, account isolation, ảnh đính kèm và backup.
9. Viết kiểm thử khởi chạy ngoại tuyến, đổi mạng, lưu giữa gián đoạn, đổi tài khoản, process death và conflict.

**Bối cảnh ví dụ:** FieldNotes là ứng dụng giả định, thông số và ID trong bài chỉ dùng cho học tập. Code minh họa interface, repository và state machine, không thay hợp đồng backend hoặc biện pháp bảo mật của dự án thực tế. **Local source of truth** ở đây là quy ước kiến trúc của ứng dụng, không có nghĩa database cục bộ quyết định cuối cùng mọi quyền hoặc sự kiện trên máy chủ.

## 2. “Một nguồn sự thật” chính xác là một nguồn cho điều gì?

Khái niệm **Single Source of Truth (SSOT)** dễ bị hiểu sai nếu diễn giải thành “mọi sự thật của cả hệ thống chỉ nằm trên điện thoại”.

| Phạm vi | Nguồn có thẩm quyền | Ví dụ |
|---|---|---|
| **Trạng thái nghiệp vụ đang được màn hình hiển thị** | **Local repository/read model** đã được cam kết và quan sát | Danh sách báo cáo trên FieldNotes. |
| **Lệnh chỉnh sửa người dùng đã lưu ở thiết bị** | **Local database/file + outbox** sau commit | Ghi chú đã lưu khi offline. |
| **Quyền truy cập, server version, commit của backend** | **Backend theo hợp đồng** | Ai được xem báo cáo, số phiên bản được chấp thuận. |
| **Raw input chưa nhấn lưu/chưa autosave thành công** | **Editor state có owner** | Chuỗi đang gõ, lựa chọn ảnh tạm. |
| **Hiển thị spinner, focus, snackbar, animation** | **Presentation state theo lifecycle** | Đang lưu, form đang focus. |
| **Network path hiện tại** | **Tín hiệu OS** (chỉ là gợi ý kết nối) | Có Wi-Fi, cellular hay đường mạng chưa xác minh. |

Một báo cáo **đang chờ đồng bộ** có thể là sự thật cục bộ đã được lưu, nhưng chưa được server xác nhận. Màn hình phải thể hiện **cả hai chiều thông tin**: nội dung đã lưu cục bộ và trạng thái đang chờ phía server. Nếu gọi một Boolean duy nhất là **isSaved** để bao cả hai, UX sẽ nói sai trong tình huống offline.

### 2.1. Source of truth không phải “cache HTTP trả về mới nhất”

Một HTTP response không được đặt thẳng vào state của màn hình rồi coi đó là authoritative UI data. Request có thể:

- Trả muộn sau khi người dùng rời màn hình hoặc đã đổi tài khoản.
- Chứa server revision cũ hơn dữ liệu cục bộ đang chờ gửi.
- Chỉ trả một phần trường (projection, trang dữ liệu, metadata).
- Thất bại sau khi server đã xử lý một lệnh ghi.
- Kết thúc trong lúc UI đang bị hệ điều hành hủy.

Nếu API response luôn ghi đè UI state, kết quả hiển thị phụ thuộc vào **thứ tự callback**, không phụ thuộc vào các bất biến nghiệp vụ. Thiết kế offline-first cho dữ liệu hiển thị chuyển trách nhiệm hợp nhất vào repository/local transaction.

### 2.2. Một bản ghi có thể có hai “phiên bản đúng”

**Local revision 5** là bản nháp đã lưu với thay đổi người dùng; **server version 12** là phiên bản backend xác nhận trước đó. Cả hai thông tin có thể cùng đúng:

- Trên màn hình editor, local revision 5 là nội dung người dùng đang làm việc.
- Trong điều kiện đồng bộ, server version 12 là mốc đối chiếu với backend.
- Khi server báo version 13 do thiết bị khác cập nhật, không được xóa local revision 5 mà không có quy tắc conflict.

Vì vậy, local source of truth không có nghĩa luôn **local wins** hay **server wins**. Nó có nghĩa mọi thay đổi đã được phân giải theo một chính sách rõ mới trở thành dữ liệu hiển thị được cam kết trong local store.

## 3. Kiến trúc dữ liệu một chiều cho màn hình ngoại tuyến

~~~mermaid
flowchart TD
    UI["SwiftUI / Compose / UIKit / Android Views"] -->|"User action"| VM["ViewModel / Presentation owner"]
    VM -->|"Repository command"| REPO["Repository + domain rules"]
    DB[("Local DB: reports, sync metadata, outbox")] -->|"Observe / Fetch"| REPO
    REPO -->|"State/Flow/Query"| VM
    VM -->|"Render only"| UI
    REPO -->|"Fetch / sync request"| NET["Network client"]
    NET -->|"HTTP response / error"| REPO
    REPO -->|"Validate + transaction"| DB
    WORK["WorkManager / iOS background coordinator"] -->|"Read pending ops"| REPO
    OS["Connectivity and lifecycle hints"] -->|"Schedule, not truth"| WORK
~~~

**Quy tắc chính:**

1. **UI chỉ phát lệnh và hiển thị trạng thái**, không giữ bản sao nghiệp vụ độc lập để tự quyết định đã lưu.
2. **Local database** giữ bản ghi đã cam kết, metadata đồng bộ và hàng đợi gửi.
3. **Repository** đọc database, điều phối lệnh ghi, fetch/sync, xác minh owner/revision và thực hiện merge.
4. **Network** là nguồn phản hồi để repository cập nhật local, không là đường tắt ghi vào Text/RecyclerView/SwiftUI state nghiệp vụ.
5. **Scheduler/lifecycle** quyết định khi nào có thể thử kết nối, nhưng không quyết định server đã commit hay chưa.

### 3.1. Luồng đọc

~~~text
Screen enters
  → subscribe local query for current account/report
  → database emits cached/persisted data
  → render immediately, including freshness/sync state
  → request remote refresh when policy says useful
  → network result is validated and merged in DB transaction
  → database observer emits a new snapshot
  → UI re-renders from local only
~~~

### 3.2. Luồng ghi

~~~text
User edits report and chooses Save
  → domain validates input and account ownership
  → DB transaction updates local report + revision + outbox
  → local commit succeeds
  → UI can say "Đã lưu trên thiết bị"
  → background coordinator sends stable operationID
  → backend acknowledges specific operation/revision
  → local transaction records acknowledgment
  → UI can say "Đã đồng bộ" for that revision
~~~

**Không đặt HTTP request trong database transaction.** Transaction cục bộ không kéo dài qua một server hoặc filesystem transaction; outbox tạo ranh giới bền vững để gửi sau.

## 4. Phân biệt dữ liệu bền vững, trạng thái đồng bộ và trạng thái UI

Một ViewModel chỉ có **Loading | Success | Error** thường không đủ cho offline-first. Trong một thời điểm, màn hình có thể có **nội dung hợp lệ trong database** và **một lỗi refresh nền**. Nếu biến lỗi mạng thành Error toàn màn hình, dữ liệu offline đã có có thể bị che.

| Thành phần | Cần lưu ở đâu? | Ví dụ |
|---|---|---|
| **Report content đã commit** | Local DB/file | Tiêu đề, ghi chú, mã tài sản. |
| **Local revision, dirty/pending flag** | Local DB | revision=7, syncState=PENDING. |
| **Server version, last sync result** | Local DB hoặc metadata có lifecycle được xác định | ETag, confirmedRevision, lastSyncAt. |
| **Outbox command** | Local DB với operationID duy nhất | UPDATE_REPORT revision 7. |
| **Thời điểm dữ liệu được server xác nhận** | Metadata local ghi bền vững | lastConfirmedAt. |
| **Raw text chưa validate** | Editor/UI state; có chính sách autosave nếu cần | Chuỗi số lượng "2,". |
| **Spinner/refresh gesture** | ViewModel hoặc View lifecycle state | isRefreshing=true. |
| **Network hint** | System monitor, mapping sang presentation | Wi-Fi chưa validated. |
| **Thông báo một lần** | UI effect/event theo vòng đời | Snackbar "Không thể đồng bộ". |
| **Access/refresh token** | Credential vault, không phải Report DB/UI | Keychain hoặc Keystore-protected vault. |

### 4.1. Trạng thái nội dung và trạng thái vận hành là hai trục

Thay vì:

~~~text
ScreenState = Loading | Success | Error
~~~

có thể tổ chức:

~~~text
ScreenModel:
  content:
    Uninitialized | NoLocalRecord | ReportSnapshot
  persistence:
    Editing | SavingLocal | SavedLocal | SaveFailed
  synchronization:
    Unknown | Pending | Sending | AwaitingConfirmation
    | Synced | Conflict | NeedsAuthentication | FailedRetryable
  freshness:
    NeverFetched | Fresh | Stale | Unknown
  remoteRefresh:
    Idle | Refreshing | RefreshFailed
  connectivityHint:
    Unknown | Offline | PathAvailable
~~~

**Không bắt buộc tạo tích Descartes của mọi enum** trong một object rất lớn. Sử dụng những trạng thái cần thiết theo màn hình và derive chúng từ dữ liệu bền vững, metadata và UI action. Điều quan trọng là **lỗi làm mới nội dung không xóa content**, **SavedLocal khác Synced** và **network available không làm Synced**.

### 4.2. Khi nào nội dung rỗng là hợp lệ?

Một danh sách trả rỗng có thể là:

- **Chưa fetch lần nào** và database trống.
- **Đã fetch thành công**, server không có báo cáo.
- Có dữ liệu nhưng **không có bản ghi nào khớp bộ lọc**.
- Tài khoản vừa chuyển, màn hình chưa bootstrap dữ liệu đúng owner.

Không dùng **emptyList** như bằng chứng “server không có báo cáo”. Cần metadata **initial sync completed**, trạng thái filter và owner; UI chỉ hiển thị **Không có báo cáo** sau khi đủ bằng chứng phù hợp.

## 5. Các bất biến kiến trúc nên được ghi thành quy tắc kiểm thử

1. **Một nguồn đọc nội dung:** màn hình report luôn lấy snapshot từ repository/local query; HTTP callback không tự phát content khác.
2. **Lưu cục bộ là sự kiện có xác nhận:** chỉ khi DB/file transaction thành công mới báo SavedLocal.
3. **Không tự xóa pending edit:** remote refresh không được ghi đè thay đổi chưa đồng bộ nếu chưa áp dụng policy merge/conflict.
4. **ACK có danh tính:** nhận ACK chỉ cập nhật sync state của operationID/revision tương ứng.
5. **Identity có scope:** mọi query/command phải gắn account/tenant/reportID, không hiển thị response account A trong B.
6. **Process death không xóa commit:** dữ liệu đã commit, outbox và metadata cần thiết được phục hồi từ storage.
7. **Network chỉ là tín hiệu:** có Wi-Fi không đồng nghĩa backend reachable hoặc sync thành công.
8. **Không gửi trùng nghiệp vụ:** retry giữ operationID, server có idempotency/reconciliation.
9. **Không nhân đôi nguồn thực thi:** nhiều observer/worker không được tạo các lệnh ghi mới ngoài ý định người dùng.
10. **Lỗi không xóa bằng chứng:** timeout refresh, 403, conflict hay storage full được biểu diễn phù hợp, không giả thành dữ liệu trống.

**Nếu một invariant không thể viết thành test**, cần làm rõ owner hoặc hợp đồng dữ liệu thay vì trông chờ vào thứ tự callback tình cờ.

## 6. Read model tối thiểu cho FieldNotes

Tình huống học tập có các bảng/metadata:

| Bảng hoặc read model | Trường tiêu biểu | Mục tiêu hiển thị |
|---|---|---|
| **reports** | id, ownerID, title, note, assetCode, localRevision, baseServerVersion, updatedAt | Danh sách/chi tiết/editor. |
| **report_sync** hoặc các cột đồng bộ hợp lý | reportID, confirmedRevision, lastConfirmedAt, syncState, lastErrorCode | Badge trạng thái và freshness. |
| **outbox_operations** | operationID, ownerID, reportID, payloadRevision, state, retryAfter | Bền vững qua kill/retry. |
| **attachments** | attachmentID, reportID, relativePath, uploadState | Hiển thị thumbnail/ảnh. |
| **query_metadata** | accountID, collectionKey, lastFetchedAt, initialFetchCompleted, page cursor | Diễn giải danh sách rỗng và tính mới. |

Có thể kết hợp hoặc tách bảng tùy workload; mục tiêu là **một projection hiển thị nhất quán**, không phải làm UI JOIN phức tạp không kiểm soát. Khi hiển thị danh sách, đọc projection vừa đủ và đảm bảo thứ tự ổn định; khi vào chi tiết mới đọc note/attachments theo cần thiết.

### 6.1. Identity cục bộ và server

Một biên bản lập offline cần **localReportID** ngay khi tạo, vì UI, ảnh và outbox cần tham chiếu. **serverReportID** có thể NULL trước khi sync. Không thay toàn bộ local foreign keys khi server cấp ID; lưu mapping theo contract.

### 6.2. Revision cục bộ và mốc server

**localRevision** tăng theo mỗi lần lưu thành công; **serverVersion/ETag** có thể cập nhật sau mỗi phiên bản được server chấp thuận. Một operation outbox ghi **payloadRevision** để ACK không xác nhận nhầm phiên bản mới. Thời điểm updatedAt lấy từ đồng hồ thiết bị chỉ để hỗ trợ sort/UX; không dùng timestamp làm cơ chế giải quyết mọi conflict với server.

### 6.3. Query metadata thuộc tài khoản và tập dữ liệu

Nếu screen danh sách lọc **owner A + trạng thái DRAFT**, trạng thái “đã fetch” của **tập tất cả báo cáo** chưa chắc xác nhận bộ lọc riêng rỗng. Cần định nghĩa metadata theo **collection/version/owner và filter** đủ rõ khi nó ảnh hưởng Empty state. Không ghi query metadata của A vào session B.

## 7. Local source of truth không phải “local database luôn đúng hơn server”

Backend vẫn có thể là nơi quyết định **quyền truy cập, xung đột phiên bản, dữ liệu của đồng nghiệp và giao dịch hoàn tất**. Local read model là bản đã được repository giải quyết để UI hiển thị **nhất quán**, không phải một bản copy bất biến hoặc một cache chỉ lưu các response mới nhất.

~~~mermaid
flowchart TD
    R["Server snapshot v13"] --> DECIDE{"Local có thay đổi pending?"}
    DECIDE -- "Không" --> APPLY["Upsert server snapshot + metadata"]
    DECIDE -- "Có" --> CHECK{"Có merge an toàn theo domain?"}
    CHECK -- "Có" --> MERGE["Merge với revision/base rõ ràng"]
    CHECK -- "Không" --> CONFLICT["Giữ bản local và lưu conflict state"]
    APPLY --> DB[("Local source of truth")]
    MERGE --> DB
    CONFLICT --> DB
    DB --> VIEW["UI observe local"]
~~~

**Cấm mô hình nguy hiểm:** mỗi lần tải server thành công, gọi **REPLACE** toàn bộ hàng báo cáo mà không xem **pending edits, revision, owner và tombstone**. Việc này có thể xóa chỉnh sửa offline, reset trạng thái sync hoặc làm hồi sinh một báo cáo mà người dùng đã yêu cầu xóa.

## 8. Thiết kế các trạng thái hiển thị dựa trên dữ liệu thực

| Dữ liệu local | Metadata | Network/refresh | UI đúng nghĩa |
|---|---|---|---|
| Có báo cáo A | lastConfirmedAt cũ | Offline | Hiển thị A + nhãn “Dữ liệu có thể chưa cập nhật”. |
| Có báo cáo A revision 5 pending | confirmedRevision=4 | Mạng có hoặc không | Hiển thị revision 5 + “Đã lưu trên thiết bị, chờ đồng bộ”. |
| Có báo cáo A đã xác nhận | confirmedRevision=5 | Remote refresh gặp lỗi | Giữ A + banner “Chưa làm mới được”. |
| Không có bản ghi | initialFetchCompleted=false | Offline | Trạng thái “Chưa có dữ liệu trên thiết bị”, không khẳng định server trống. |
| Không có bản ghi | initialFetchCompleted=true cho scope đúng | Online/offline | “Không có báo cáo trong bộ lọc này” theo snapshot đã fetch. |
| Có báo cáo A | syncState=CONFLICT | Bất kỳ | Giữ nội dung local và hiển thị đường giải quyết xung đột. |
| Có bản nháp lưu cục bộ | syncState=NEEDS_AUTH | Token bị thu hồi | Giữ nháp, yêu cầu đăng nhập lại; không dùng token tài khoản khác. |
| Có báo cáo A | đang refresh | Online | Giữ nội dung, hiển thị progress nhỏ, không xóa sang spinner toàn màn hình. |

### 8.1. Vẫn có lúc nên chặn màn hình

Nếu dữ liệu bắt buộc chưa có trên thiết bị và không thể thực hiện thao tác an toàn khi offline, một màn hình **Cần kết nối/Đăng nhập lại** là hợp lý. Local-first không có nghĩa dùng cache cũ để phê duyệt giao dịch, truy cập dữ liệu đã bị thu hồi hoặc thực thi quyền mới khi server chưa xác nhận.

### 8.2. Trạng thái “đã lưu” phải có đối tượng

Nên hiển thị **Đã lưu bản nháp trên thiết bị** và **Đã đồng bộ báo cáo revision 5** theo ý nghĩa, không chỉ “Thành công”. Khi người dùng tiếp tục chỉnh revision 6, màn hình phải chuyển trở lại **Đã lưu trên thiết bị, đang chờ đồng bộ**, ngay cả khi ACK của revision 5 đến sau.

## 9. Cold start, warm start và bootstrap từ local

### 9.1. Cold start khi hoàn toàn không có mạng

~~~mermaid
sequenceDiagram
    participant UI as Màn hình
    participant VM as Presentation owner
    participant DB as Local DB
    participant CO as Refresh coordinator
    participant API as Server
    UI->>VM: Open reports
    VM->>DB: Observe reports(owner A)
    DB-->>VM: Local snapshot + metadata
    VM-->>UI: Render nội dung cũ có nhãn
    VM->>CO: Refresh nếu policy cần
    CO->>API: GET /reports
    Note over API: Không có mạng
    API-->>CO: Transport error
    CO->>DB: Ghi refresh error metadata nếu cần
    DB-->>VM: Snapshot vẫn tồn tại
    VM-->>UI: Giữ nội dung, hiển thị banner offline
~~~

**Không đợi GET kết thúc rồi mới bắt đầu query DB.** Nếu dữ liệu local đã có, UI có thể hiển thị trước khi mạng trở lại. Thời gian truy vấn DB vẫn phải phù hợp performance; nếu dữ liệu quá lớn, dùng projection và paging.

### 9.2. Warm start trong cùng phiên

Khi quay từ màn chi tiết về danh sách, UI có thể nhận ngay kết quả qua observer của database mà không cần tải lại toàn bộ từ mạng mỗi lần. Một **refresh policy** dựa trên age, user pull-to-refresh, push invalidation hoặc network availability quyết định lúc nào nên revalidate.

Không tự gọi request mạng trong **Composable body/SwiftUI body**: hai hàm render có thể được chạy lại nhiều lần. Dùng ViewModel/repository coordinator, effect có key, lifecycle owner và cơ chế chống nhiều refresh trùng.

### 9.3. Khởi chạy sau process death

Sau khi OS kết thúc tiến trình, **ViewModel/Task/CoroutineScope trong RAM đã mất**. Repository được dựng lại, đọc local DB và metadata đã commit. Nếu app có outbox, scheduler được khôi phục/đăng ký theo cơ chế OS; không lấy biến **isSaved=true** trong màn hình cũ làm nguồn phục hồi.

### 9.4. Trạng thái bootstrap cần phân biệt “chưa biết” và “rỗng”

~~~text
App opens
  → UI bootstrap đang đọc DB
  → DB trả zero records
  → metadata initialFetchCompleted=false
  → hiển thị "Chưa có dữ liệu ngoại tuyến"
  → nếu online: thử fetch, có progress và thông báo kết quả

Nếu server fetch trả danh sách rỗng hợp lệ
  → DB ghi snapshot/metadata đã fetch theo scope
  → hiển thị "Chưa có báo cáo"
~~~

Một lỗi HTTP 500 hoặc timeout không được đánh dấu **initialFetchCompleted=true** như thể đã xác nhận danh sách rỗng.

## 10. Thiết kế chính sách freshness và stale-while-revalidate

**Stale-while-revalidate (SWR)** là một cách diễn đạt dễ hiểu cho hành vi: hiển thị dữ liệu local sẵn có, đánh dấu khả năng cũ, rồi kiểm tra server nếu điều kiện cho phép. Nhưng SWR không tự giải quyết conflict và không nên áp máy móc cho dữ liệu cần xác nhận quyền/giá trị tức thời.

### 10.1. Những metadata có thể cần

| Trường | Ý nghĩa |
|---|---|
| **lastSuccessfulFetchAt** | Lần gần nhất đọc từ server thành công cho một scope dữ liệu. |
| **lastAttemptAt** | Lần gần nhất thử refresh, dù thành công hay không. |
| **initialFetchCompleted** | Đã từng có kết quả hợp lệ cho scope đó. |
| **serverETag/snapshotVersion** | Token so sánh thay đổi do server cấp nếu có. |
| **lastConfirmedRevision** | Phiên bản local được server xác nhận. |
| **lastErrorCode** | Lỗi refresh/sync an toàn, không chứa token/body nhạy cảm. |
| **nextAllowedRefreshAt** | Chống retry storm theo backoff/policy. |
| **queryScopeKey** | Xác định metadata thuộc account, collection và filter nào. |

**lastSuccessfulFetchAt không đồng nghĩa tất cả hàng trong cache đều mới tuyệt đối**. Nếu API phân trang, một lần fetch trang đầu không xác nhận dữ liệu toàn bộ collection. Nếu server trả 304 Not Modified, có thể cập nhật metadata xác minh lại cho representation/ETag đúng scope theo HTTP contract; không tự gán version sai.

### 10.2. Quy tắc freshness minh họa

Trong một **bài tập**, giả sử màn danh sách có TTL mềm **5 phút**; đây không phải ngưỡng chung cho mobile.

~~~text
now - lastSuccessfulFetchAt < 5 phút:
    hiển thị dữ liệu local, chưa cần tự refresh vì TTL

now - lastSuccessfulFetchAt >= 5 phút:
    hiển thị dữ liệu local và yêu cầu revalidate theo policy

lastSuccessfulFetchAt chưa có:
    hiển thị dữ liệu local nếu có, đánh dấu chưa xác minh

user chủ động kéo để làm mới:
    cho phép revalidate phù hợp với rate limit/backoff
~~~

TTL **không phải thời hạn bảo đảm quyền truy cập** và có thể bị override khi app nhận push invalidation, user logout, schema change, backend version change hoặc một use case có yêu cầu mới tuyệt đối.

### 10.3. Không dùng thời gian tường thực làm version

Đồng hồ thiết bị có thể lệch, bị chỉnh hoặc đổi múi giờ. Dùng thời điểm cho **UI freshness** với quy tắc rõ; dùng **server ETag/revision/sequence** để kiểm việc đã thay đổi. Trong một process, elapsed/monotonic clock giúp đo khoảng thời gian ngắn; sau reboot/process death phải chọn chiến lược lưu timestamp phù hợp và chấp nhận clock skew.

### 10.4. Những trường hợp không thể chấp nhận stale

Thông tin **quyền cấp phép thao tác nguy hiểm, số dư có tính quyết định, xác nhận giao dịch, quyền truy cập vừa bị thu hồi** có thể yêu cầu kiểm tra server trước khi cho phép action. Có thể hiển thị cache để đọc dưới chính sách, nhưng phải khóa hành động cần xác minh online; local source of truth không phải bypass authorization.

## 11. Repository làm mới dữ liệu: network là input cho local transaction

Một hàm **refreshReports(ownerID)** nên được xem là **command cập nhật kho dữ liệu**, không phải hàm trả một list cho View render trực tiếp.

~~~text
refreshReports(account, scope):
  1. Kiểm session/account/refresh policy.
  2. Gọi API đúng scope, xử lý HTTP/transport/cancel.
  3. Parse và validate schema, owner/issuer/version.
  4. Trong DB transaction:
       - upsert bản server được phép áp dụng;
       - giữ mọi pending local edit chưa được xử lý;
       - cập nhật metadata snapshot/scope;
       - đánh dấu remote deletion theo giao thức khi hợp lệ.
  5. Trả kết quả vận hành (success/error) cho coordinator.
  6. Observer từ DB phát snapshot mới cho UI.
~~~

**Không xóa sạch bảng rồi insert tất cả response** nếu API chỉ trả một trang, chỉ một subset, hoặc người dùng đang có pending edits. Xóa những hàng không thấy trong một trang có thể phá dữ liệu offline. Nếu API hỗ trợ **full snapshot** với semantics xóa vắng mặt, phải xác minh token/scope/coverage rồi mới áp chính sách remove.

### 11.1. Network response cần kiểm identity

Trước khi commit vào DB, kiểm:

- Response thuộc **account/tenant và collection** nào?
- Request bắt đầu với **sessionGeneration** nào; session đó còn hiệu lực?
- **serverReportID/local mapping** hợp lệ không?
- Response có **serverVersion/ETag** đủ để so với local pending không?
- Có chứa **tombstone/deletion marker** hay chỉ thiếu một hàng vì phân trang?
- Response thuộc **thế hệ refresh** mới nhất khi hai lượt refresh chạy đồng thời không?

Một GET A trả sau GET B không nên ghi nội dung A lên màn B. Việc cập nhật database theo ID vẫn có thể hợp lệ nếu đúng owner và policy, nhưng UI observer phải được scope theo reportID đang mở.

### 11.2. Bản đọc remote và bản local pending

Nếu report **không dirty**, server snapshot mới có thể cập nhật local theo version hợp lệ. Nếu report **dirty/pending**, lựa chọn:

1. Giữ bản local, ghi remote shadow/serverVersion mới để giải quyết sau.
2. Merge những field độc lập được phép.
3. Đưa report vào **Conflict**, yêu cầu người dùng chọn.

Không định nghĩa **server luôn thắng** mà vẫn hứa người dùng chỉnh offline sẽ không mất dữ liệu.

## 12. Ghi dữ liệu offline: command và transaction trước UI badge

Một form có thể chứa text chưa hợp lệ; không cần biến mọi ký tự thành một hàng database. Khi người dùng nhấn Lưu hoặc autosave theo policy, command đi qua repository:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant E as Editor state
    participant R as Repository
    participant D as Local database
    participant W as Sync coordinator
    U->>E: Nhập title/note
    U->>R: Save(reportID, expectedRevision, payload)
    R->>R: Validate + owner/revision check
    R->>D: Transaction update report + add outbox
    alt Commit thành công
        D-->>R: Local revision mới
        R-->>E: SavedLocal(revision)
        D-->>W: Pending operation
    else Storage fail / conflict
        D-->>R: Error/row count 0
        R-->>E: SaveFailed / Conflict
    end
~~~

### 12.1. Trạng thái lưu trong editor

| Trạng thái | Điều đang đúng | UX |
|---|---|---|
| **Editing** | Có thay đổi trong RAM chưa commit | Nút Lưu, cảnh báo khi rời nếu có dữ liệu rủi ro. |
| **SavingLocal** | Transaction đang xử lý | Chống nhấn gửi lặp, vẫn cho phép điều hướng theo policy. |
| **SavedLocal(revision)** | Storage xác nhận đã commit | Nhãn “Đã lưu trên thiết bị”. |
| **SaveFailed** | Không có xác nhận commit mới | Giữ input, thông báo đủ dung lượng/Retry. |
| **Conflict(baseRevision)** | Có bản mới hoặc owner thay đổi | Cho xem khác biệt, không blind overwrite. |

**Không phát SavedLocal chỉ vì coroutine đã launch**, vì mạng đã có, hay vì SharedPreferences/DataStore edit được gọi nhưng persistence chưa xác nhận theo contract.

### 12.2. Đồng bộ không được khóa thao tác offline

Sau commit, outbox có thể chờ khi người dùng tiếp tục chỉnh. **Không bắt spinner “Gửi server...” làm toàn bộ form không dùng được** nếu domain cho phép tiếp tục offline. Mỗi lần chỉnh mới có revision riêng; coordinator có thể gộp operation chưa gửi khi an toàn, nhưng phải giữ identity/idempotency rõ.

### 12.3. Khi storage đầy

Nếu database hoặc file ảnh không ghi được, UI phải báo **Chưa lưu thành công**, không tự xóa raw input. Có thể cho người dùng giải phóng dung lượng, lưu một phần theo chính sách hoặc export trong giới hạn bảo mật; không hứa rằng mọi dữ liệu đều an toàn sau process death khi commit thất bại.

## 13. Outbox: phần không thể thiếu nếu ghi ngoại tuyến cần lên server

**Outbox pattern** lưu thao tác cần đồng bộ cùng trạng thái và danh tính của nó. Nó phân biệt **đã lưu trên thiết bị** với **đã được backend xác nhận**.

| Field | Ví dụ | Ý nghĩa |
|---|---|---|
| **operationID** | op-A-update-r5 | Idempotency key bền vững cho cùng một lệnh gửi. |
| **accountID** | field-tech-A | Không gửi outbox A bằng token B. |
| **reportID** | local-report-A | Trỏ đúng bản ghi. |
| **payloadRevision** | 5 | Một operation cụ thể gửi revision nào. |
| **baseServerVersion** | 12 | Cơ sở kiểm conflict trên backend. |
| **payloadRef/snapshot** | Local revision 5 | Giữ nội dung đủ để retry đúng version. |
| **state** | PENDING, CLAIMED, AWAITING_CONFIRMATION, COMPLETE, NEEDS_ACTION | Vòng đời gửi. |
| **attemptCount/nextRetryAt** | 2 / một thời điểm tương lai | Backoff có giới hạn. |

### 13.1. State machine của outbox

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Claimed: Scheduler claim/lease hợp lệ
    Claimed --> Complete: Server ACK đúng operation
    Claimed --> AwaitingConfirmation: Timeout sau khi có thể commit
    Claimed --> Pending: Lỗi tạm + backoff
    Claimed --> NeedsAction: Lỗi quyền/validation không retry
    AwaitingConfirmation --> Complete: Reconcile thấy commit
    AwaitingConfirmation --> Pending: Reconcile cho phép retry cùng key
    NeedsAction --> Pending: Người dùng xử lý lỗi và tạo điều kiện hợp lệ
~~~

**Đừng giữ trạng thái Claimed vĩnh viễn** nếu worker bị OS dừng. Khi retry, phải có **lease expiration** hoặc chính sách phục hồi owner của claim; backend vẫn cần idempotency vì hai worker/thiết bị có thể gửi cùng operationID sau khi client không nhận ACK.

### 13.2. Một flag isSynced không đủ

Một báo cáo có thể có CreateReport hoàn tất, một UploadPhoto đang chờ, và UpdateNote bị conflict. Một Boolean ở reports không mô tả được mọi thao tác; UI có thể derive badge tổng hợp từ các outbox operation theo chính sách, còn worker cần trạng thái của từng operation riêng.

### 13.3. Không replay POST bằng operationID mới sau timeout

Nếu server đã tạo report nhưng response mất, retry với operationID mới có thể tạo trùng. Giữ key của lệnh gốc và dùng endpoint idempotency/reconciliation do server hỗ trợ. Không nhầm cancellation hay hết timeout ở client với rollback transaction server.

## 14. Quy tắc merge để bảo vệ thay đổi local

Khi backend trả một server snapshot mới, repository cần so với trạng thái local.

| Local | Remote | Quyết định mẫu |
|---|---|---|
| Chưa có bản ghi, response hợp lệ | Báo cáo server mới | Insert local snapshot theo ID mapping. |
| Bản local đã Synced, serverVersion mới hơn | Nội dung mới | Upsert server snapshot, ghi serverVersion. |
| Local pending revision 5, remote vẫn version gốc 12 | Không có conflict remote mới | Giữ bản local, chờ gửi. |
| Local pending revision 5, remote tăng từ 12 lên 13 | Có sửa đồng thời | Merge được kiểm soát hoặc Conflict; không xóa local. |
| Local tombstone chờ DELETE, server vẫn có bản ghi | Lệnh delete chưa xác nhận | Giữ tombstone, không “hồi sinh” row trong UI. |
| Server trả thiếu một row trong trang 1 | Không rõ row có bị xóa không | Không xóa local từ sự vắng mặt của partial page. |
| Server trả xóa/revocation hợp lệ | Dữ liệu cần bị thu hồi | Áp policy quyền riêng tư/retention, xử lý dirty data riêng. |

### 14.1. Trường được phép merge tự động

Một số thuộc tính có thể merge an toàn nếu **domain định nghĩa rõ**: ví dụ một trường local note chưa sửa, trong khi server chỉ thay đổi trạng thái kiểm định có quyền quản lý riêng. Nhưng **hai người cùng sửa một ghi chú tự do** thường không thể merge bằng cách nối chuỗi hoặc last-write-wins một cách mù quáng.

### 14.2. Server version và local revision không nhất thiết cùng số

LocalRevision 5 có thể đã qua 5 lần autosave nhưng serverVersion vẫn 12. Khi server chấp nhận, server có thể cấp version 13 thay vì 5. Lưu cả hai hệ version; nếu HTTP dùng **If-Match/ETag**, phải gửi đúng server version, không dùng localRevision thay vào.

### 14.3. Conflict là trạng thái bền vững

Nếu backend trả HTTP 409/412 hoặc nhận biết sửa đồng thời qua delta feed, lưu **conflict metadata và bản local** ở DB để người dùng có thể mở app sau process death rồi giải quyết. Không chỉ hiện một snackbar “Có xung đột” rồi mất mọi dấu vết khi đóng màn.

## 15. Server deletion, permission revocation và tính đúng đắn của cache

Offline-first không được biến thành cách xem tài liệu đã bị **thu hồi quyền** trái chính sách. Những dữ liệu nhạy cảm có yêu cầu online reauthorization hoặc retention cụ thể phải được quản lý:

- **Quyền truy cập** do server quyết định; local chỉ giữ thông tin phiên/quyền được phép dùng offline theo chính sách.
- Khi nhận tín hiệu **revoked/deleted** hợp lệ, repository có thể ẩn hoặc xóa dữ liệu theo retention và cleanup file/cache.
- Khi đang offline không có tín hiệu, UI không được khẳng định quyền vẫn có hiệu lực vĩnh viễn; một số màn có thể yêu cầu online check.
- Bản nháp offline chưa sync có thể cần giữ để xuất/giải quyết theo quyền người dùng hoặc yêu cầu pháp lý; không tự nhập nó với dữ liệu server bị thu hồi.
- Một response phân trang thiếu report không thể tự được diễn giải thành **server deletion**.

### 15.1. Delta feed, snapshot token và tombstone

Nếu backend hỗ trợ delta sync, response có thể có **updated records + deleted IDs + sync cursor**. Repository áp dụng chúng theo transaction và chỉ lưu cursor mới khi phần dữ liệu cần thiết đã được áp dụng hợp lệ. Nếu ghi cursor trước rồi crash giữa chừng, lần sync sau có thể bỏ qua thay đổi chưa áp dụng.

### 15.2. Full snapshot cần phạm vi rõ

Với một endpoint được hợp đồng cam kết trả **toàn bộ tập hợp của owner tại version X**, có thể xác định những hàng server không còn. Nhưng nếu local có pending draft hoặc partial page, phải bảo vệ dữ liệu đó khi áp deletion. **Quy tắc vắng mặt = xóa** chỉ hợp lệ khi metadata cho biết response đủ phạm vi.

## 16. Android: Room làm nguồn phát dữ liệu hiển thị

**Room** là lựa chọn phổ biến để cung cấp SQLite persistent state trên Android; DAO có thể trả **Flow**, giúp UI nhận snapshot mới sau những commit có liên quan. Mẫu dưới đây tập trung vào **dữ liệu đọc** và **trạng thái đồng bộ**, không lặp lại mọi ràng buộc schema của một hệ thống sản xuất.

### 16.1. Entity minh họa

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "reports",
    indices = [
        Index(value = ["owner_id", "updated_at_ms", "id"])
    ]
)
data class ReportRow(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "owner_id") val ownerID: String,
    val title: String,
    val note: String,
    @ColumnInfo(name = "asset_code") val assetCode: String,
    @ColumnInfo(name = "local_revision") val localRevision: Long,
    @ColumnInfo(name = "confirmed_revision") val confirmedRevision: Long,
    @ColumnInfo(name = "server_version") val serverVersion: String?,
    @ColumnInfo(name = "sync_state") val syncState: String,
    @ColumnInfo(name = "updated_at_ms") val updatedAtMs: Long,
    @ColumnInfo(name = "is_deleted") val isDeleted: Boolean
)

@Entity(
    tableName = "outbox",
    indices = [
        Index(value = ["owner_id", "operation_id"], unique = true),
        Index(value = ["state", "next_retry_at_ms"])
    ]
)
data class OutboxRow(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "owner_id") val ownerID: String,
    @ColumnInfo(name = "report_id") val reportID: String,
    @ColumnInfo(name = "operation_id") val operationID: String,
    @ColumnInfo(name = "payload_revision") val payloadRevision: Long,
    val state: String,
    @ColumnInfo(name = "next_retry_at_ms") val nextRetryAtMs: Long?
)
~~~

**Giả định:** trường syncState trong ví dụ là String để dễ quan sát SQL; một sản phẩm thực cần enum validation, CHECK/constraints phù hợp và foreign key của outbox tới reports nếu yêu cầu. **localRevision** bắt đầu ở 0 hoặc 1 theo policy nhất quán; **confirmedRevision** có thể bắt đầu ở -1 cho bản chưa từng được server nhận nếu schema/domain chấp nhận, hoặc dùng kiểu nullable. Đừng suy luận số 0 luôn là bản đã sync.

### 16.2. DAO quan sát theo owner và trạng thái

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface ReportDao {
    @Query(
        """
        SELECT *
        FROM reports
        WHERE owner_id = :ownerID AND is_deleted = 0
        ORDER BY updated_at_ms DESC, id DESC
        LIMIT :limit
        """
    )
    fun observeRecent(
        ownerID: String,
        limit: Int
    ): Flow<List<ReportRow>>

    @Query(
        """
        SELECT *
        FROM reports
        WHERE owner_id = :ownerID AND id = :reportID
        """
    )
    fun observeReport(
        ownerID: String,
        reportID: String
    ): Flow<ReportRow?>

    @Query(
        """
        SELECT *
        FROM reports
        WHERE owner_id = :ownerID AND id = :reportID
        """
    )
    suspend fun getForWrite(
        ownerID: String,
        reportID: String
    ): ReportRow?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(row: ReportRow)

    @Query(
        """
        UPDATE reports
        SET title = :title,
            note = :note,
            local_revision = local_revision + 1,
            updated_at_ms = :nowMs,
            sync_state = 'PENDING'
        WHERE owner_id = :ownerID
          AND id = :reportID
          AND local_revision = :expectedRevision
          AND is_deleted = 0
        """
    )
    suspend fun updateIfCurrent(
        ownerID: String,
        reportID: String,
        expectedRevision: Long,
        title: String,
        note: String,
        nowMs: Long
    ): Int
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: OutboxRow)
}
~~~

**Room Flow** giúp quan sát database, nhưng không phát nội dung bằng một sự kiện remote tách biệt. Repository nên xử lý **subscription, owner identity và error state**; UI chỉ lấy luồng theo đúng report hoặc collection cần hiển thị.

### 16.3. Database với transaction

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [ReportRow::class, OutboxRow::class],
    version = 1,
    exportSchema = true
)
abstract class FieldNotesDb : RoomDatabase() {
    abstract fun reportDao(): ReportDao
    abstract fun outboxDao(): OutboxDao
}
~~~

Đây là **schema khởi tạo giả định**, không phải migration của ứng dụng đã phát hành. Khi nâng version và thay bảng, cần export schema/test migration, **không dùng destructive migration** để sửa lỗi của bản nháp thực.

## 17. Android: lệnh lưu dùng Room transaction rồi phát trạng thái qua Flow

Hàm lưu sau **không cập nhật Compose state trực tiếp**. Nó commit thay đổi và outbox; chính observer của database khiến UI hiển thị revision mới.

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

class StaleLocalRevision : Exception()

class OfflineReportWriter(
    private val db: FieldNotesDb
) {
    suspend fun save(
        ownerID: String,
        reportID: String,
        expectedRevision: Long,
        title: String,
        note: String,
        nowMs: Long
    ): Long {
        require(ownerID.isNotBlank())
        require(title.isNotBlank())

        return db.withTransaction {
            val count = db.reportDao().updateIfCurrent(
                ownerID = ownerID,
                reportID = reportID,
                expectedRevision = expectedRevision,
                title = title,
                note = note,
                nowMs = nowMs
            )
            if (count != 1) throw StaleLocalRevision()

            val nextRevision = expectedRevision + 1
            db.outboxDao().insert(
                OutboxRow(
                    id = UUID.randomUUID().toString(),
                    ownerID = ownerID,
                    reportID = reportID,
                    operationID = UUID.randomUUID().toString(),
                    payloadRevision = nextRevision,
                    state = "PENDING",
                    nextRetryAtMs = null
                )
            )
            nextRevision
        }
    }
}
~~~

**Giới hạn quan trọng:** OutboxRow ở ví dụ chỉ có payloadRevision, chưa giữ **snapshot bất biến của payload**. Nếu worker đọc ReportRow sau khi đã có một thay đổi khác, nó có thể gửi nội dung revision mới dưới operationID cũ. Sản phẩm phải bổ sung **payload snapshot, immutable revision table** hoặc thiết kế coalescing/superseding operation được kiểm soát; đừng copy nguyên mẫu này làm giao thức sync đầy đủ.

### 17.1. Vì sao transaction phải bao cả outbox?

Nếu cập nhật ReportRow thành công mà insert OutboxRow thất bại, UI có thể hiển thị **SavedLocal** nhưng không có thao tác gửi nào; nếu outbox được insert mà ReportRow bị rollback, worker không có dữ liệu đúng. Room **withTransaction** bảo đảm trong phạm vi database những thay đổi SQL cùng commit hoặc cùng rollback theo contract.

### 17.2. Khi người dùng liên tục autosave

Nếu mỗi ký tự sinh một operation, outbox có thể phình và gửi nhiều phiên bản trung gian. Cân nhắc **debounce autosave**, update một pending operation chưa claim theo chính sách hoặc **gộp revision** khi không phá idempotency/ordering. Sau khi operation đã được gửi/claimed, không tự thay payload trong cùng operationID nếu backend coi key đó là một lệnh bất biến.

### 17.3. Đừng chạy lệnh lưu trong một effect chỉ vì UI render

Compose có thể recompose; SwiftUI body cũng có thể chạy lại. Nút **Lưu** hoặc một autosave controller có ownership rõ mới tạo repository command. UI observer nhận dữ liệu local sau commit, không được phát thêm lệnh UPDATE chỉ vì StateFlow phát lại.

## 18. Android: refresh mạng ghi database, không ghi trực tiếp UI

Một repository vừa có **observeReport** để phục vụ màn hình, vừa có **refreshReport** để hợp nhất dữ liệu server.

### 18.1. Hợp đồng repository

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface LocalFirstReports {
    fun observeReport(
        ownerID: String,
        reportID: String
    ): Flow<ReportRow?>

    suspend fun refreshReport(
        ownerID: String,
        reportID: String,
        sessionGeneration: Long
    ): RefreshOutcome
}

sealed interface RefreshOutcome {
    data object Applied : RefreshOutcome
    data object NoChange : RefreshOutcome
    data object DeferredDueToPendingEdit : RefreshOutcome
    data object NeedsAuthentication : RefreshOutcome
    data class Failed(val reason: String) : RefreshOutcome
}
~~~

**refreshReport** trả kết quả của thao tác refresh để cập nhật **isRefreshing/refreshError**; nó không trả một ReportRow cho UI vẽ từ response. UI tiếp tục quan sát ReportRow từ DB.

### 18.2. Ví dụ dữ liệu server có version

~~~kotlin
data class ServerReportDto(
    val serverID: String,
    val title: String,
    val note: String,
    val assetCode: String,
    val serverVersion: String
)

interface ReportsApi {
    suspend fun fetchReport(serverID: String): ServerReportDto
}
~~~

**DTO** minh họa một response đầy đủ. Với API có response 304, partial projection hoặc tombstone, repository phải diễn giải theo contract riêng thay vì coi mọi JSON là một hàng đầy đủ.

### 18.3. Thuật toán refresh bảo vệ pending edits

~~~text
fetch remote DTO (ngoài transaction)
  → validate account/session/report identity
  → transaction:
       read current local row
       if current row có pending local edits:
           lưu remote version/shadow hoặc conflict metadata
           không ghi đè title/note của editor
       else:
           kiểm remoteVersion không cũ hơn version đang có
           update report fields + server metadata
  → local Flow phát snapshot mới
  → presentation nhận RefreshOutcome để dừng spinner/banner
~~~

**Lưu ý implementation:** Nếu kiểm sessionGeneration ở ngoài transaction, người dùng vẫn có thể logout/chuyển B **sau kiểm tra và trước commit**. Repository cần cơ chế **generation/owner check tại ranh giới commit** tương ứng với session owner/store; nếu không có atomic contract, không hứa tránh hoàn toàn race. Với serverVersion dạng ETag opaque, không so chúng bằng toán tử lớn/nhỏ trừ khi server công bố thứ tự version.

### 18.4. Không upsert theo REPLACE một cách mù quáng

**OnConflictStrategy.REPLACE** trong một schema SQLite có thể mang semantics thay hàng, ảnh hưởng foreign keys/triggers và dữ liệu cục bộ đang pending. Khi thực hiện remote merge, thường cần UPDATE có predicate/version hoặc một transaction kiểm chính sách domain, không chỉ một hàm insertOrReplace DTO.

## 19. Android: ViewModel kết hợp DB Flow và trạng thái refresh

Ví dụ sau cho thấy **một nguồn dữ liệu cho content** và **một trạng thái vận hành cho refresh**. UI không lấy content từ kết quả của request mạng.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.launch

data class ReportScreenUi(
    val report: ReportRow?,
    val isRefreshing: Boolean,
    val refreshError: String?
)

class LocalFirstReportViewModel(
    private val repository: LocalFirstReports,
    private val ownerID: String,
    private val reportID: String,
    private val sessionGeneration: Long
) : ViewModel() {
    private val refreshing = MutableStateFlow(false)
    private val error = MutableStateFlow<String?>(null)

    val screen: StateFlow<ReportScreenUi> =
        combine(
            repository.observeReport(ownerID, reportID),
            refreshing,
            error
        ) { local, busy, message ->
            ReportScreenUi(
                report = local,
                isRefreshing = busy,
                refreshError = message
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = ReportScreenUi(
                report = null,
                isRefreshing = false,
                refreshError = null
            )
        )

    fun refresh() {
        if (refreshing.value) return
        viewModelScope.launch {
            refreshing.value = true
            error.value = null
            try {
                when (val result = repository.refreshReport(
                    ownerID, reportID, sessionGeneration
                )) {
                    RefreshOutcome.Applied,
                    RefreshOutcome.NoChange,
                    RefreshOutcome.DeferredDueToPendingEdit -> Unit
                    RefreshOutcome.NeedsAuthentication ->
                        error.value = "Cần đăng nhập lại"
                    is RefreshOutcome.Failed ->
                        error.value = result.reason
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } finally {
                refreshing.value = false
            }
        }
    }
}
~~~

**Giới hạn:** ví dụ giả định **ViewModel gắn với một reportID/ownerID cố định**. Nếu màn hình có thể chọn A rồi B trong cùng ViewModel, phải dùng route-keyed flow như **flatMapLatest** hoặc hủy load theo identity và kiểm generation. Dòng check **refreshing.value** tránh lặp trong một caller tuần tự trên main; không phải atomic mutex nếu refresh có nhiều owner hoặc đa thread. Giá trị ban đầu **report=null** cần thêm **localLoading/initialized flag** nếu UI phải phân biệt đang bootstrap DB với bản ghi thực sự không tồn tại.

### 19.1. Compose quan sát một StateFlow thay vì một response network

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.material3.Button
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun OfflineReportScreen(vm: LocalFirstReportViewModel) {
    val state by vm.screen.collectAsStateWithLifecycle()

    val report = state.report
    if (report != null) {
        Text(report.title)
        Text(
            if (report.syncState == "SYNCED") "Đã đồng bộ"
            else "Đã lưu trên thiết bị, chờ xử lý"
        )
    } else {
        Text("Chưa có nội dung cục bộ")
    }

    if (state.isRefreshing) Text("Đang kiểm tra bản mới...")
    state.refreshError?.let { Text(it) }
    Button(onClick = vm::refresh) {
        Text("Làm mới")
    }
}
~~~

**Cảnh báo:** nhãn “Đã đồng bộ” ở snippet giả định syncState có semantics đúng và được cập nhật chỉ khi backend ACK revision hiện hành; sản phẩm thực nên derive từ **confirmedRevision == localRevision + trạng thái attachment/outbox** theo chính sách. Nút Refresh không được tạo thao tác ghi nghiệp vụ khác, chỉ yêu cầu revalidate khi còn hợp lệ.

### 19.2. Flow nên được collect theo lifecycle

Trong Compose dùng **collectAsStateWithLifecycle**; trong Fragment Android Views dùng **viewLifecycleOwner.lifecycleScope + repeatOnLifecycle** để tránh observer tiếp tục cập nhật một View đã bị hủy. Khi màn hình vào background, collector UI có thể dừng nhưng **DB và outbox đã cam kết vẫn tồn tại**.

## 20. Không đưa local store vào Compose rememberSaveable hoặc SavedStateHandle

**rememberSaveable** và **SavedStateHandle** hữu ích cho những thông tin UI nhỏ phải phục hồi sau thay đổi cấu hình hoặc một số trường hợp process recreation: route ID, tab đang chọn, bộ lọc nhẹ, raw form khi policy cho phép. Chúng **không thay database**:

- Kích thước state giới hạn; đừng nhét danh sách hàng nghìn báo cáo hoặc ảnh bytes.
- Không được xem là nguồn bền vững đáng tin cho transaction sau app crash/force-stop.
- Không nên chứa access/refresh token hoặc dữ liệu nhạy cảm vượt chính sách.
- Không tạo hai bản source of truth song song khiến UI state khác DB sau refresh.
- Đối với raw edit quan trọng, dùng autosave/draft store có confirm thay vì chỉ một Parcelable/Bundle.

Một **ViewModel** có thể cache projection để hiển thị mượt, nhưng sau process death hoặc đổi account phải dựng lại từ repository/DB và kiểm owner; không “khôi phục” snapshot UI cũ có thể không còn quyền.

## 21. iOS: SwiftData/Core Data cũng cần một local source of truth

Trên iOS, cùng nguyên lý áp dụng dù sử dụng **SwiftData**, **Core Data** hoặc một SQLite layer khác. Màn hình SwiftUI/UIKit quan sát **local model/read model**, còn URLSession fetch/update được **repository kiểm soát và ghi vào local store**.

| Công việc | SwiftData | Core Data |
|---|---|---|
| Định nghĩa model | **@Model** | Managed object model/NSManagedObject. |
| Nguồn dữ liệu hiển thị | **@Query** hoặc FetchDescriptor | NSFetchRequest, fetched results hoặc repository observer. |
| Context/sở hữu | **ModelContext**, actor isolation | **NSManagedObjectContext** và queue confinement. |
| Ghi dữ liệu | ModelContext insert/update/save theo contract | Context changes + save. |
| Nền / tác vụ nặng | ModelActor/context thích hợp và scheduler OS | Background context/perform, scheduler OS. |
| Migration | VersionedSchema/SchemaMigrationPlan theo SDK | Model versions/lightweight/custom migration. |
| Remote-to-local | Repository mapping/merge | Repository mapping/merge. |

**SwiftData** hướng tới target iOS mới (thông thường iOS 17+ cho các API nền tảng ban đầu); **Core Data** có thể phù hợp khi cần hỗ trợ iOS cũ hoặc app hiện hữu. Không đưa model object mutable từ context/actor này sang context khác tùy tiện; chuyển ID và value DTO, fetch model trong owner context.

### 21.1. SwiftData @Model cho báo cáo

~~~swift
import Foundation
import SwiftData

@Model
final class OfflineReportRecord {
    @Attribute(.unique) var id: String
    var ownerID: String
    var title: String
    var note: String
    var localRevision: Int
    var confirmedRevision: Int
    var serverVersion: String?
    var syncStateCode: String
    var updatedAt: Date
    var isDeleted: Bool

    init(id: String, ownerID: String, title: String) {
        self.id = id
        self.ownerID = ownerID
        self.title = title
        self.note = ""
        self.localRevision = 0
        self.confirmedRevision = -1
        self.serverVersion = nil
        self.syncStateCode = "PENDING"
        self.updatedAt = Date()
        self.isDeleted = false
    }
}
~~~

**Lưu ý:** đây là persistence model minh họa. Trường **confirmedRevision=-1** chỉ là sentinel giả định cho báo cáo chưa từng được server nhận; trong dự án có thể dùng nullable/enum để rõ nghĩa hơn. **@Attribute(.unique)** không thay transaction có điều kiện hoặc xử lý conflict giữa nhiều context.

### 21.2. SwiftUI @Query với predicate theo đúng owner

~~~swift
import SwiftData
import SwiftUI

struct OfflineReportList: View {
    private let ownerID: String
    @Query private var reports: [OfflineReportRecord]

    init(ownerID: String) {
        self.ownerID = ownerID
        let scopedOwner = ownerID
        let predicate = #Predicate<OfflineReportRecord> {
            $0.ownerID == scopedOwner && $0.isDeleted == false
        }
        _reports = Query(
            filter: predicate,
            sort: [
                SortDescriptor(
                    \OfflineReportRecord.updatedAt,
                    order: .reverse
                ),
                SortDescriptor(
                    \OfflineReportRecord.id,
                    order: .reverse
                )
            ]
        )
    }

    var body: some View {
        List(reports) { report in
            VStack(alignment: .leading) {
                Text(report.title)
                Text(
                    report.syncStateCode == "SYNCED"
                        ? "Đã đồng bộ"
                        : "Đang chờ đồng bộ"
                )
            }
        }
    }
}
~~~

**Quan trọng:** Predicate được áp ở **nguồn query**, không phải lấy toàn bộ báo cáo rồi lọc ở View. Tuy nhiên, @Query này vẫn có thể trả **toàn bộ báo cáo của owner**, chưa có phân trang/limit. Với tập lớn, dùng FetchDescriptor/repository phù hợp và kiểm thử hiệu năng. Khi owner thay đổi, UI/navigation phải tạo query với owner mới, không giữ state A dưới phiên B.

### 21.3. SwiftUI không tự cấp chính sách merge

Nếu một URLSession request trả về **title** mới, không trực tiếp set **@State title** trong View theo phản hồi mạng. Repository xác minh session, serverVersion, pending local và ghi **OfflineReportRecord** qua context; @Query/observer nhận thay đổi đã commit và SwiftUI hiển thị lại.

## 22. iOS: repository cập nhật local sau URLSession fetch

Một thuật toán minh họa trên **@MainActor**, với network call bất đồng bộ và kiểm identity trước commit:

~~~swift
import Foundation
import SwiftData

struct ServerReport: Sendable {
    let id: String
    let title: String
    let note: String
    let version: String
}

protocol ReportRemoteAPI: Sendable {
    func fetch(id: String) async throws -> ServerReport
}

@MainActor
final class ActiveSession {
    var ownerID: String
    var generation: Int

    init(ownerID: String, generation: Int) {
        self.ownerID = ownerID
        self.generation = generation
    }
}

@MainActor
final class LocalFirstIOSRepository {
    private let context: ModelContext
    private let api: any ReportRemoteAPI
    private let session: ActiveSession

    init(
        context: ModelContext,
        api: any ReportRemoteAPI,
        session: ActiveSession
    ) {
        self.context = context
        self.api = api
        self.session = session
    }

    func refresh(
        ownerID: String,
        reportID: String,
        expectedGeneration: Int
    ) async throws {
        let remote = try await api.fetch(id: reportID)
        guard session.ownerID == ownerID,
              session.generation == expectedGeneration,
              remote.id == reportID
        else {
            return
        }

        let target = reportID
        let owner = ownerID
        let descriptor = FetchDescriptor<OfflineReportRecord>(
            predicate: #Predicate {
                $0.id == target && $0.ownerID == owner
            }
        )
        let current = try context.fetch(descriptor).first

        if let current {
            if current.syncStateCode == "PENDING" {
                // Không ghi đè local edit; lưu conflict/remote shadow
                // qua repository chuyên trách trong ứng dụng thật.
                return
            }
            current.title = remote.title
            current.note = remote.note
            current.serverVersion = remote.version
            current.updatedAt = Date()
        } else {
            // Cần map serverID -> localID đúng hợp đồng;
            // ví dụ này chỉ minh họa tình huống ID trùng nhau.
            let row = OfflineReportRecord(
                id: remote.id,
                ownerID: ownerID,
                title: remote.title
            )
            row.note = remote.note
            row.serverVersion = remote.version
            row.syncStateCode = "SYNCED"
            row.confirmedRevision = 0
            context.insert(row)
        }

        try context.save()
    }
}
~~~

**Giới hạn cần đọc trước khi áp dụng:**

- Ví dụ giả định **remote.id khớp localReportID**. Với báo cáo được tạo offline rồi server cấp ID khác, repository phải dùng **mapping localID/serverID**, không tra remote.id như primary key local.
- **serverVersion** trong ví dụ là String opaque; không so sánh bằng phép lớn/nhỏ. Nếu response có thứ tự/hợp đồng ETag rõ, thêm logic bỏ response cũ.
- Một **@MainActor** repository chỉ đồng bộ trong owner actor của ví dụ; nếu có ModelContext khác/background writer, kiểm revision và merge policy phải được thiết kế rộng hơn. Đây **không phải CAS đa context**.
- **Date()** ở đây biểu thị thời điểm local apply, không phải server modification time. Production nên lưu metadata phù hợp.
- Nếu refresh trả phần dữ liệu không đủ hoặc tombstone, không dùng đoạn insert/update này mà cần protocol riêng.
- Network gọi **ngoài** phần save; khi request kết thúc, dữ liệu được ghi vào ModelContext, không gán thẳng vào SwiftUI View state.

### 22.1. Khi đọc từ Core Data

Với Core Data, có thể giữ **NSFetchedResultsController** hoặc một repository observer theo **NSManagedObjectContext**, đồng thời thực hiện fetch/merge mạng trong một background context rồi save. UI nhận thay đổi qua context merge, không lấy một bản NSObject từ callback HTTP rồi tự gán sang viewContext trên thread khác. Sử dụng **NSManagedObjectID/value DTO** khi qua context/thread boundary.

### 22.2. SwiftData context.save và dữ liệu chưa commit

Một ModelContext có thể giữ nhiều đối tượng đang thay đổi. Nếu user chỉnh editor nhưng chưa nhấn Lưu, **không tự coi sự thay đổi trong context như bản đã cam kết**; tách editor draft/validation/commit boundary, chọn autosave policy phù hợp và test lỗi save. Khi refresh dùng cùng context với editor, nguy cơ vô tình trộn thay đổi rất lớn: điều phối qua repository và kiểm owner/revision.

### 22.3. iOS scene và lifecycle

Một app có nhiều window/scene; việc scene A rời active không đồng nghĩa phải xóa database hoặc cancel mọi hoạt động đồng bộ hợp lệ. **Task phục vụ screen** có thể cancel khi view biến mất, còn **đồng bộ bền vững** cần owner/scheduler theo chính sách iOS. Không dựa vào một callback scenePhase chuyển background để ghi nốt mọi dữ liệu chưa commit.

## 23. Khi người dùng đang nhập: editor state và local snapshot tương tác ra sao?

Một vấn đề tinh vi: màn hình quan sát DB, nhưng người dùng đang gõ một bản chưa lưu. Nếu observer phát một snapshot mới từ network, có nên thay nội dung TextField ngay?

**Không tự động.** Cần thiết kế một lớp **EditorDraft** giữ:

| Thông tin | Mục đích |
|---|---|
| **baseLocalRevision** | Revision đã đọc lúc mở editor hoặc sau lần save thành công. |
| **raw fields** | Text đang nhập, có thể chưa hợp lệ. |
| **isDirty** | Có thay đổi chưa commit so với base snapshot không. |
| **saveStatus** | Editing/SavingLocal/SavedLocal/SaveFailed. |
| **conflictHint** | DB hoặc remote đã thay đổi trong lúc user chỉnh. |

### 23.1. Quy tắc khi DB observer phát lại

- **Editor chưa dirty:** có thể cập nhật draft từ DB snapshot mới theo policy.
- **Editor đang dirty:** không xóa raw fields; phát hiện baseRevision thay đổi và đưa ra lựa chọn merge/reload.
- **Lệnh save thành công:** cập nhật baseLocalRevision từ DB/transaction result; raw state được đánh dấu đã commit.
- **Lệnh save thất bại:** giữ input, báo lỗi, không hiển thị SavedLocal.
- **Account đổi:** vô hiệu editor cũ theo sessionGeneration, không lưu vào owner mới.

### 23.2. Autosave phải có semantics rõ

Nếu autosave sau **500 ms không gõ** (con số giả định), đó chỉ là lịch bắt đầu lệnh lưu. **Không được báo đã lưu ở thời điểm debounce bắt đầu**, chỉ khi transaction hoàn tất. Nếu người dùng đóng app khi debounce còn chờ, data chưa cam kết có thể mất. Với dữ liệu rủi ro, có thể cần save explicit, flush có kiểm soát trước điều hướng hoặc autosave sớm hơn tùy UX và độ bền yêu cầu.

### 23.3. Không lưu raw editor trực tiếp trong Flow DB mỗi lần gõ

Nếu cứ gõ một ký tự rồi commit report/outbox, UI lại nhận Flow phát lại và ghi đè cursor, dễ tạo vòng phản hồi. Tách **raw editor buffer** với **committed report snapshot** và dùng **distinct identity + baseRevision** để xác định lúc nào nhận state từ database.

## 24. Đọc danh sách và phân trang mà vẫn duy trì source of truth

Màn hình có hàng nghìn báo cáo không nên query tất cả rồi giữ trong RAM. **Room PagingSource/Flow<PagingData>**, Core Data fetch batch hoặc SwiftData FetchDescriptor giúp giới hạn dữ liệu trong phần hiển thị.

### 24.1. Sort/cursor ổn định

~~~sql
SELECT id, owner_id, title, updated_at_ms, sync_state
FROM reports
WHERE owner_id = :owner_id
  AND is_deleted = 0
ORDER BY updated_at_ms DESC, id DESC
LIMIT :page_size;
~~~

Một cặp **updatedAt + id** làm thứ tự deterministic khi nhiều report có cùng timestamp. Dữ liệu local thay đổi khi sync có thể làm vị trí một row đổi; Paging source invalidation hoặc cursor policy phải giải quyết. **LIMIT/OFFSET không tự bảo đảm snapshot nhất quán** giữa các trang nếu DB tiếp tục được cập nhật.

### 24.2. Remote mediator khác với network-as-UI-source

Android **Paging 3 RemoteMediator** là ví dụ một cách liên kết tải trang từ mạng vào Room: remote fetch cập nhật database, còn PagingSource đọc Room. Đây phù hợp tinh thần local source of truth nếu **remote keys, transaction, pagination coverage và pending local edits** được thiết kế đúng.

~~~mermaid
flowchart LR
    UI["Compose LazyColumn"] --> PAGING["PagingData từ Room"]
    PAGING --> DB[("Local rows + remote keys")]
    MEDIATOR["RemoteMediator"] -->|"HTTP fetch"| API["Paginated API"]
    API --> MEDIATOR
    MEDIATOR -->|"DB transaction"| DB
~~~

**Không để remote mediator xóa toàn bộ reports khi refresh trang đầu** nếu bảng còn local pending drafts hoặc có dữ liệu thuộc collection khác. Remote keys phải gắn **owner/filter/query scope**, và việc clear khi refresh chỉ hợp lệ với phạm vi được trả đủ theo contract.

### 24.3. Empty state khi phân trang

Nếu database chỉ có trang 1 của collection nhưng user lọc một trạng thái nằm ở các trang chưa tải, kết quả rỗng hiện tại không chắc backend không có bản ghi. Cần metadata **initial load/remote end reached/filter scope** và hiển thị Empty/Loading/Offline đúng nghĩa, không dựa riêng vào list.size.

## 25. Ảnh và tệp đính kèm trong source of truth

FieldNotes cần chụp ảnh biên bản khi offline. **Database nên giữ metadata và tham chiếu bền vững**, còn ảnh lớn nằm trong storage được quản lý theo platform và security policy.

~~~text
UI thumbnail → Attachment metadata(localAttachmentID, relativePath, owner)
            → app-private file hoặc content reference được giữ hợp lệ
            → decoder/cache thumbnail theo lifecycle

Upload coordinator → outbox attachment operation + file
                   → backend ACK fileID/revision
                   → cập nhật attachment uploadState trong local DB
                   → UI observer phản ánh trạng thái mới
~~~

### 25.1. DB transaction không bao gồm file transaction

Nếu file copy thành công nhưng database insert thất bại, file có thể mồ côi. Nếu DB metadata được commit nhưng file copy thất bại, UI có đường dẫn không tồn tại. Cần **staging, kiểm file, compensate/cleanup và startup reconciliation**.

### 25.2. Thumbnail không phải authoritative file

Cache ảnh thu nhỏ có thể xóa hoặc tái tạo khi thiếu dung lượng; nguồn sự thật của attachment là **metadata + file gốc được bảo vệ và xác minh tồn tại**, cùng trạng thái upload. Không báo “Đã lưu ảnh ngoại tuyến” nếu chỉ có ảnh nằm trong image loader memory cache.

### 25.3. URI tạm từ picker

Android Photo Picker và iOS PhotosPicker có quy tắc lifetime/quyền truy cập riêng. Nếu cần giữ ảnh offline lâu dài, thường phải **copy vào vùng file riêng app** hoặc áp dụng cơ chế persisted access được OS hỗ trợ. Không lưu một URI tạm vào database rồi mặc định có thể đọc lại sau reboot.

## 26. Từ tín hiệu kết nối tới quyết định đồng bộ

**ConnectivityManager.NetworkCallback** trên Android và **NWPathMonitor** trên iOS cung cấp dấu hiệu đường mạng. Chúng không xác nhận backend FieldNotes đang hoạt động. Một app có thể có Wi-Fi nhưng đang ở captive portal, VPN sai cấu hình hoặc token hết hạn.

| Tín hiệu | Có thể dùng để | Không được suy ra |
|---|---|---|
| Android **onAvailable** | Gợi ý kiểm tra lại network constraints | API được truy cập thành công. |
| Android **NET_CAPABILITY_VALIDATED** | OS xác minh Internet theo cơ chế của OS | Backend riêng, TLS và authorization đều hợp lệ. |
| iOS **NWPath.status == .satisfied** | Đường mạng phù hợp tồn tại | Server đã nhận outbox. |
| Network expensive/constrained | Điều chỉnh upload ảnh lớn theo policy | Mọi tác vụ đều phải bị chặn vĩnh viễn. |
| Network lost | Hiển thị offline hint và để retry theo scheduler | Server đã rollback lệnh vừa gửi. |

### 26.1. Không buộc người dùng nhấn Refresh mới thấy nội dung

Khi offline, repository vẫn phát snapshot local. Khi mạng trở lại, coordinator có thể revalidate theo policy; trạng thái hiển thị **không nhảy từ rỗng sang đầy chỉ vì network callback**, mà thay đổi khi DB đã được merge và observer phát lại.

### 26.2. Chống retry storm

Một mạng chập chờn có thể phát nhiều event; nếu mỗi event gọi refresh ngay hoặc enqueue upload của mọi report, ứng dụng gây tốn pin và dữ liệu, dễ bị rate limit. Thiết kế **debounce/coalesce, unique work, backoff/jitter, concurrency cap và idempotency** phù hợp. Các giá trị backoff phải gắn vào network/retry policy và server Retry-After khi có.

## 27. Đưa công việc sync vượt khỏi màn hình: Android và iOS

Một request GET phục vụ màn hình có thể hủy khi người dùng đóng màn hình. Nhưng một thao tác **đã cam kết cục bộ** cần tồn tại để đồng bộ ngay cả khi ViewModel/Task cũ biến mất. **Lưu outbox bền vững là việc bắt buộc trước; scheduler chỉ là cơ chế chạy lại.**

### 27.1. Android WorkManager

**WorkManager** phù hợp cho nhiều công việc nền có yêu cầu được OS lên lịch, có network constraints và retry. Một **CoroutineWorker** nên đọc outbox từ DB, không nhận toàn bộ token/payload nhạy cảm trong inputData.

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleSync(context: Context) {
    val request = OneTimeWorkRequestBuilder<OutboxSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "fieldnotes-outbox",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

**OutboxSyncWorker** là class sẽ được ứng dụng định nghĩa với dependency injection phù hợp. **KEEP** giảm enqueue work trùng tên khi work tương ứng chưa kết thúc nhưng **không ngăn backend nhận duplicate mutation**; phải giữ operationID và có idempotency phía server. Nếu có operation mới sau khi work trước kết thúc, coordinator phải lập lịch lại theo policy, không tin KEEP tự xử lý mọi bản ghi phát sinh.

**NetworkType.CONNECTED** là điều kiện network, không có nghĩa server FieldNotes truy cập được. WorkManager chịu lịch của hệ điều hành; không hứa job chạy tức thì, đặc biệt khi pin yếu, background hạn chế hoặc user force-stop.

### 27.2. Android lifecycle owner không phải owner của sync bền vững

**viewModelScope** thuộc màn hình; khi ViewModel bị clear, công việc trong scope nhận cancellation. Dùng nó cho đọc/refresh phục vụ UI nhưng **không** cho lệnh sync phải sống qua process death. Với dữ liệu quan trọng, commit outbox rồi scheduler đọc lại sau. Nếu worker bị dừng giữa request, trạng thái **Claimed/Sending** cần lease/reconciliation để không kẹt.

### 27.3. iOS background policy

Trên iOS, một **Task async thông thường** không được đảm bảo tiếp tục khi app bị OS terminate. Có thể dùng **BGTaskScheduler** cho loại tác vụ phù hợp hoặc **background URLSession** cho file transfer theo hợp đồng, nhưng lịch chạy, điều kiện pin/mạng và quyền nền vẫn do OS quyết định.

Trong mọi trường hợp, giữ **outbox và dữ liệu đủ phục hồi** trong local storage; không đặt nguồn sự thật trong completion handler của Task. Nếu background URLSession upload file, cần giữ file nguồn còn tồn tại, cấu hình session identifier/delegate đúng và cập nhật local state khi nhận kết quả.

### 27.4. Token và trạng thái khóa thiết bị

Một worker chỉ được gửi dữ liệu bằng **session đúng owner**; nó không nên lưu refresh token trong metadata work. Trên iOS, Keychain accessibility có thể khiến token không đọc được khi máy khóa; Android authentication-bound Keystore key cũng có hạn chế tương tự. Khi chưa có credential hợp lệ, giữ outbox ở trạng thái **NeedsAuthentication/Deferred**, không xóa bản nháp hoặc dùng token của tài khoản đang đăng nhập khác.

## 28. ACK của backend phải được hợp nhất bằng transaction có điều kiện

Xem timeline:

~~~text
T0  Report A đang localRevision 5; worker bắt đầu gửi op-R5.
T1  Người dùng sửa tiếp và lưu localRevision 6.
T2  Server xác nhận đã xử lý op-R5.
T3  Worker cập nhật metadata của op-R5 trong local DB.
T4  Local source of truth vẫn phải cho biết revision 6 chưa sync.
~~~

Nếu worker tại T3 đặt **syncState=SYNCED** không kiểm revision, UI nói sai rằng nội dung hiện tại đã đồng bộ.

### 28.1. SQL cập nhật có điều kiện theo revision

~~~sql
UPDATE reports
SET confirmed_revision = :ack_revision,
    sync_state = 'SYNCED'
WHERE id = :report_id
  AND owner_id = :owner_id
  AND local_revision = :ack_revision
  AND is_deleted = 0;
~~~

**Chỉ được chạy logic này khi backend đã xác nhận đúng operationID và payloadRevision**. Nếu row count bằng 0 vì localRevision đã khác, transaction vẫn có thể đánh dấu outbox operation cũ là COMPLETE; báo cáo hiện tại giữ PENDING. Trong sản phẩm có nhiều attachment operation, derive trạng thái toàn bộ báo cáo theo **tất cả công việc còn chờ**, không chỉ một phép so sánh revision.

### 28.2. Trạng thái chưa xác nhận sau timeout

Nếu client gửi request, server đã xử lý nhưng response bị mất, cần **AwaitingConfirmation**; không coi timeout là backend rollback. Truy vấn operationID hoặc retry **cùng key** theo hợp đồng backend. Local DB vẫn giữ bản nháp để UI hiển thị đúng.

### 28.3. Đối soát sau crash giữa gửi và cập nhật DB

Worker có thể nhận HTTP 200 nhưng bị kill trước khi commit trạng thái COMPLETE vào local DB. Khi chạy lại, outbox vẫn còn PENDING/Claimed; **gửi lại cùng operationID** hoặc truy vấn backend để tái lập kết quả. Thiết kế này chấp nhận **at-least-once attempts ở client**, và dùng idempotency/reconciliation để tránh tạo nhiều giao dịch nghiệp vụ.

### 28.4. Giao dịch cục bộ và HTTP là hai transaction khác nhau

Không có atomic commit xuyên SQLite và backend theo mô hình đơn giản của mobile app. **Outbox** không cung cấp exactly-once network transport; nó giúp công việc không mất sau crash. Hợp đồng server và cơ chế nhận diện lệnh mới giải quyết hậu quả duplicate.

## 29. Đổi tài khoản: source of truth phải có owner

Nếu nhân viên **A** đăng xuất rồi nhân viên **B** đăng nhập trên cùng máy, database vẫn có thể chứa các báo cáo cũ của A theo chính sách lưu giữ. Một query không lọc owner hoặc một callback từ request A đến muộn có thể làm rò dữ liệu.

### 29.1. Những chỗ phải kiểm account/session generation

- **DAO query** dùng ownerID/tenant, không chỉ reportID.
- **Repository command** kiểm owner và quyền cục bộ đã được policy cho phép.
- **Remote merge** kiểm sessionGeneration ở thời điểm commit và owner của response.
- **Outbox worker** lấy credential đúng owner, không sử dụng session B để sync A.
- **UI navigation** hủy hoặc tái tạo observer khi account/route đổi.
- **File/thumbnail cache** có namespace đúng owner, tránh ảnh A hiện cho B.
- **Query metadata** và remote cursor không được dùng lẫn giữa các account/filter.

### 29.2. Logout không phải lệnh SQL DELETE tất cả

Chính sách sản phẩm có thể yêu cầu **xóa cache A ngay**, hoặc giữ bản nháp A đã lưu an toàn để A đăng nhập lại; có thể cho export nếu được phép. Quan trọng là **không hiển thị/đồng bộ trái owner**, và không vô tình xóa dữ liệu cần giữ khi offline. Quyền truy cập server có thể thay đổi nên không dùng cache cũ để bypass authorization.

### 29.3. Token và local data có lifecycle khác nhau

**Access/refresh token** nằm ở vùng lưu trữ secret như iOS Keychain hoặc Android Keystore-protected vault; không là cột plaintext trong database báo cáo. Mất token/reauth có thể ngăn sync, nhưng không tự đồng nghĩa những bản nháp đã được lưu bền vững phải biến mất.

## 30. Bảo mật và backup của local source of truth

**Sandbox ứng dụng không đồng nghĩa mọi nội dung SQLite được mã hóa mặc định**. Với báo cáo chứa hình ảnh công trường, tên người liên hệ, tọa độ hoặc thông tin bảo mật, cần threat model và chính sách bảo vệ storage:

| Thành phần | Rủi ro | Hướng bảo vệ |
|---|---|---|
| **Local DB** | Bị trích xuất từ thiết bị/backup theo threat model | App-private storage, mã hóa khi cần, key lifecycle. |
| **Ảnh/tệp** | Bản gốc chứa thông tin nhạy cảm | File protection/encryption, retention/cleanup, owner scope. |
| **Outbox payload** | Có thể chứa nội dung chưa được server nhận | Không log payload, bảo vệ như nội dung report. |
| **Sync metadata/log** | OperationID hoặc serverID có thể liên hệ người dùng | Giảm dữ liệu, namespace, telemetry redaction. |
| **Token** | Truy cập trái phép API | Credential vault, không đính vào row hoặc Worker inputData. |
| **Backup/restore** | Cache/outbox từ thiết bị khác thiếu khóa hoặc account không còn hợp lệ | Restore policy, reauth/reconciliation và migration. |

### 30.1. Nếu backup database và thiếu khóa

Một tệp database/file được mã hóa có thể không giải mã được trên thiết bị mới khi khóa bị ràng buộc với iOS/Android device. Không hardcode khóa để “sửa” lỗi này; cần **chính sách reauthentication, backup exclusion hoặc recovery** đã thiết kế trước. Trong một số trường hợp server có thể khôi phục dữ liệu sync, nhưng **bản nháp chưa sync** cần được người dùng hiểu rõ rủi ro và lựa chọn backup phù hợp.

### 30.2. Local source of truth không được bộc lộ log quá rộng

Không ghi raw report body, access/refresh token, đường dẫn ảnh nhạy cảm hoặc toàn bộ location vào Crashlytics/analytics/network interceptors. Log mã lỗi/operationID không nhạy cảm và tình trạng transition nếu policy cho phép, với retention/phân quyền truy cập log rõ.

### 30.3. File bị mất nhưng metadata còn

Nếu database có attachment metadata nhưng file đã bị hệ thống/người dùng xóa hoặc sao lưu không đủ, UI không nên crash khi decode. Hiển thị placeholder/lỗi rõ, giữ metadata để reconciliation theo policy và không phát **Đã lưu ảnh** nếu nội dung không còn.

## 31. Migration và tiến hóa read model

Source of truth tồn tại qua nhiều bản cập nhật ứng dụng. Khi thêm **confirmedRevision**, tách **syncState**, đổi tên field hoặc thêm outbox, cần **migration có kiểm thử** để dữ liệu cũ không mất.

### 31.1. Một migration ảnh hưởng UI nghĩa là gì?

Giả sử version 1 chỉ có **isSynced Boolean**. Version 2 có **syncState + confirmedRevision**. Không thể luôn suy ra confirmedRevision=localRevision cho mọi hàng isSynced=true nếu hàng có ảnh chưa sync hoặc status từng được dùng sai. Cần viết **data migration với giả định được chứng minh**, và trường hợp không rõ nên vào **UNKNOWN/PENDING_VERIFICATION** thay vì khẳng định đã đồng bộ.

### 31.2. Những việc phải test khi nâng schema

1. Bản nháp chưa đồng bộ vẫn còn ID/nội dung.
2. OperationID giữ nguyên qua migration.
3. Server ID mapping và revision không bị reset.
4. Metadata freshness không tự biến thành “vừa fetch” khi ứng dụng mới mở.
5. Attachment relationship và file path vẫn hợp lệ.
6. Outbox đang Sending/Claimed có đường recovery sau upgrade.
7. Owner isolation và mã hóa/backup tương thích.

**Không dùng destructive migration** như cách sửa nhanh với data người dùng đã commit. Một app cài mới schema version mới không phải bằng chứng migration từ version cũ an toàn.

## 32. Hiệu năng: đọc local ngay nhưng không kéo cả database vào UI

**Local-first không mặc định nhanh**. Một truy vấn DB thiếu index hoặc decode 50 ảnh gốc vào RAM vẫn có thể làm UI giật. Cần đo từng tầng:

| Hiện tượng | Nguyên nhân có thể | Hướng sửa |
|---|---|---|
| Danh sách chậm khi mở | SELECT *, scan/sort nhiều hàng | Projection, composite index, Paging. |
| List giật khi sync nhiều report | Flow re-query/mapping/rerender quá thường | Batch transaction, distinct projection, keyed items. |
| Mỗi row kéo một query ảnh | N+1 query | Batch/relationship fetch, load detail/thumbnail theo cần. |
| Ảnh làm tăng RAM | Decode full-resolution cho thumbnail | Downsample/cache thumbnail. |
| Gõ chậm khi autosave | Ghi DB/outbox mỗi ký tự, transaction nhiều | Debounce/batch theo UX, không báo commit sớm. |
| Worker làm UI kẹt | Giữ DB lock trong network call | HTTP ngoài transaction, transaction ngắn. |
| DB tăng quá nhanh | Outbox complete không cleanup, file orphan | Cleanup theo retention, audit size. |
| Lặp refresh do nhiều screen | Mỗi collector khởi động network call riêng | Coordinator single-flight/coalescing theo key. |

### 32.1. SQLite WAL không thay business concurrency

SQLite **Write-Ahead Logging** giúp một số tình huống đọc/ghi đồng thời tốt hơn, nhưng không cho phép tùy tiện nhiều writer song song mà không có transaction. Hai editor sửa cùng row vẫn cần **revision/merge policy** dù WAL được bật.

### 32.2. Một transaction remote merge nên vừa đủ nhỏ

Với API trả hàng nghìn bản ghi, có thể batch cập nhật và index đúng; nhưng nếu phải cập nhật **remote cursor + rows** atomically, ranh giới transaction phải bảo toàn điều kiện “không advance cursor nếu chưa áp đầy đủ những thay đổi cần thiết”. Không tăng UI responsiveness bằng cách tách commit làm mất invariant.

### 32.3. Không phát sinh tác vụ mạng từ việc collect lại Flow

Nếu code khởi tạo API request trong collector để “giữ dữ liệu tươi”, màn hình đổi vòng đời có thể liên tục tạo GET. Tách **refresh coordinator** với **DB observe**, thiết kế TTL/lifecycle trigger và single-flight theo collection key.

## 33. Chọn giải pháp đa nền tảng có làm mất source of truth không?

Flutter, React Native và Kotlin Multiplatform đều có thể triển khai local-first. Thách thức không nằm ở cú pháp framework mà ở **ranh giới owner, persistence và background scheduler**.

| Thành phần có thể chia sẻ logic | Ràng buộc native cần kiểm tra |
|---|---|
| Domain model, local/server revision, conflict state | SQLite/Room/SwiftData/Core Data và migration thực tế. |
| Retry/backoff/idempotency policy | WorkManager/Android lifecycle, BGTaskScheduler/iOS URLSession. |
| User-facing SavedLocal/Pending/Synced semantics | Khi nào OS cho phép đọc file/key lúc khóa máy. |
| Read model và repository contracts | Cách plugin database phát observable changes và transaction. |
| Bài test fake API/offline conflict | Device test Wi-Fi/cellular, force-stop/force-quit, backup/restore. |

### 33.1. Không dùng JS/Widget memory làm kho dữ liệu bền vững

**React state, Flutter widget state, Kotlin StateFlow hay SwiftUI @State** đều có owner/lifetime riêng. Chúng không thể thay local persistent database cho một bản nháp đã cam kết cần sống qua process death. Plugin database có thể giúp chia sẻ API, nhưng phải test transaction, schema migration, storage encryption và notification đúng trên từng OS.

### 33.2. Không giả định background plugin có quyền tương đương trên Android/iOS

Một công việc sync chạy tốt ở Android không có nghĩa iOS sẽ cho plugin Dart/JS tiếp tục vô hạn sau terminate. Dù business logic chia sẻ, scheduler native, mạng, permission và Keychain/Keystore vẫn cần implementation/test riêng.

## 34. Chẩn đoán local-first bằng event timeline không lộ dữ liệu

Các lỗi offline thường có dạng **thứ tự sự kiện** hơn là một exception đơn lẻ. Nên ghi những event có ranh giới rõ:

~~~text
10:00:00.100  owner=A report=R operation=save-start
10:00:00.160  owner=A report=R localRevision=5 db-commit-success
10:00:00.161  owner=A report=R ui-state=SavedLocal
10:00:02.000  owner=A operation=op-R5 sync-claimed
10:00:02.700  owner=A operation=op-R5 transport-timeout
10:00:02.710  owner=A operation=op-R5 AwaitingConfirmation
10:00:10.000  owner=A operation=op-R5 reconciled-success
10:00:10.010  owner=A report=R confirmedRevision=5
~~~

**Dữ kiện trên là timeline giả định.** Không log title/note/ảnh/token. Nếu ID có khả năng liên hệ tới cá nhân hoặc dữ liệu nhạy cảm, dùng mã ẩn danh/thuộc môi trường test và giới hạn telemetry theo policy.

### 34.1. Chỉ số vận hành nên quan sát

- **Time-to-first-local-content** từ lúc mở screen đến khi database snapshot hiển thị.
- **Local save success/failure rate**, thời gian commit p50/p95 và lỗi storage.
- **Outbox age**, số Pending/NeedsAction/AwaitingConfirmation.
- **Server-confirmed lag** giữa local commit và ACK, không chỉ HTTP latency.
- **Conflict rate** và tỷ lệ người dùng giải quyết thành công.
- **Duplicate operation prevention** và số lần retry theo operation.
- **Remote refresh failures** nhưng vẫn có local content, phân biệt với empty.
- **Owner/session transition bugs** và truy vấn sai scope (test/telemetry an toàn).
- **Database size, file orphan count, schema migration failures**.

### 34.2. Không coi “UI đã có dữ liệu” là đủ

Một màn hình có thể hiển thị cache đúng nhưng **outbox không hoạt động**, làm dữ liệu không bao giờ tới server. Cần theo dõi cả **khả năng làm việc offline** và **khả năng hội tụ** khi mạng/server trở lại, cùng những lỗi quyền/phiên không tự phục hồi.

## 35. Ma trận kiểm thử local source of truth

Một tính năng offline-first cần được kiểm tra trên nhiều tầng: local persistence, repository merge, UI lifecycle, background scheduler và hợp đồng backend. Một unit test **danh sách trả đúng 20 dòng** không thể chứng minh user edit không bị mất khi process death.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| **L01 — Cold offline** | Có report local, tắt mạng rồi mở app | DB phát nội dung, UI không chờ network vô hạn. |
| **L02 — Cold empty** | DB trống, chưa fetch lần nào, offline | “Chưa có dữ liệu trên thiết bị”, không tuyên bố server rỗng. |
| **L03 — Known empty** | Full-scope fetch hợp lệ trả rỗng | Metadata đánh dấu initial fetch; UI hiển thị Empty đúng. |
| **L04 — Refresh failure** | Có report local, HTTP 500 khi refresh | Giữ content, hiển thị banner lỗi làm mới. |
| **L05 — Refresh success** | Server trả version mới, local không dirty | Merge DB thành công, observer phát snapshot mới. |
| **L06 — Network direct UI** | API callback đến trong lúc màn khác hiển thị | Không có đường tắt cập nhật content View trái owner. |
| **L07 — Local save** | Bấm Lưu khi offline | DB+outbox cùng commit; UI báo SavedLocal. |
| **L08 — Save failure** | Disk full giữa transaction | Không báo SavedLocal; raw input được giữ theo policy. |
| **L09 — Transaction rollback** | Insert outbox lỗi sau UPDATE report | Report update rollback cùng outbox. |
| **L10 — Dirty preservation** | Local revision 5 Pending, server trả version cũ | Không ghi đè nội dung local đã commit. |
| **L11 — Remote conflict** | Local pending v5, server mới v13 | Merge/conflict theo policy, không silent replace. |
| **L12 — Remote no conflict** | Local synced, server version mới hợp lệ | Upsert chỉ trong transaction và đúng owner. |
| **L13 — Stale policy** | lastFetchedAt cách đây hơn TTL giả định | Hiển thị local trước, revalidate khi được phép. |
| **L14 — Fresh policy** | Dữ liệu còn trong TTL và không invalidated | Không gọi mạng trùng vô ích chỉ do recomposition. |
| **L15 — Pull refresh** | User kéo làm mới với dữ liệu local đang hiển thị | Progress nhỏ, không xóa content thành spinner toàn màn. |
| **L16 — Expired credentials** | Worker gặp 401/token bị thu hồi | Pending data giữ, RequiresAuth; không giả sync thành công. |
| **L17 — Owner switch** | A logout, B login khi request A đang chờ | Query và callback A không rò vào UI B. |
| **L18 — Session generation** | Refresh A trả sau khi generation đã đổi | Không ghi response vào DB sai owner/phiên. |
| **L19 — Route A/B** | A đang refresh, user mở B | Màn B quan sát DB B, không nhận content A. |
| **L20 — SavedState** | Process recreation sau save thành công | Đọc lại DB, không phụ thuộc ViewModel RAM. |
| **L21 — Editor dirty** | User đang gõ, DB nhận snapshot khác | Raw text không bị ghi đè; có conflict hint nếu cần. |
| **L22 — Autosave delayed** | App bị kill trước debounce commit | UI không từng báo SavedLocal khi commit chưa xảy ra. |
| **L23 — Autosave committed** | App bị kill sau transaction | Bản nháp/revision/outbox vẫn tồn tại. |
| **L24 — Revision CAS** | Hai editor cùng base revision | Lượt ghi sau nhận conflict thay vì lost update. |
| **L25 — Late ACK** | Server ACK revision 5 khi local đã là 6 | Không đánh dấu revision 6 đã sync. |
| **L26 — Unknown commit** | POST commit server nhưng response mất | AwaitingConfirmation và đối soát, không tạo duplicate. |
| **L27 — Retry idempotency** | Worker chạy lại sau timeout | Giữ nguyên operationID cho cùng thao tác. |
| **L28 — Worker stop** | OS dừng worker giữa upload | Lease/recovery, outbox vẫn xử lý được. |
| **L29 — Duplicate workers** | Hai worker cùng thấy Pending | Claim/lease có kiểm soát; server chống trùng. |
| **L30 — Offline deletion** | User xóa một report khi offline | Tombstone tồn tại, remote refresh không hồi sinh sai. |
| **L31 — Partial page** | GET chỉ trả 20 report đầu | Không xóa mọi local report khác từ sự vắng mặt. |
| **L32 — Delta cursor** | Transaction áp rows thất bại trước cursor commit | Cursor không advance làm mất các thay đổi chưa áp. |
| **L33 — Empty filter** | Filter rỗng nhưng collection chưa fetch đủ | Không tuyên bố backend không có dữ liệu khớp. |
| **L34 — Android Flow** | Room report thay đổi sau commit | UI collector nhận snapshot mới, không HTTP ngoài ý định. |
| **L35 — Android lifecycle** | Fragment onDestroyView khi collect | Collector của View được hủy, DB/outbox không bị xóa. |
| **L36 — Compose recompose** | Màn hình recompose nhiều lần | Không tạo thêm lệnh save hoặc API request chỉ do render. |
| **L37 — iOS @Query scope** | A/B có report, đổi account | Predicate mới trả đúng owner, không giữ dữ liệu cũ. |
| **L38 — iOS context concurrency** | Background merge khi UI đang đọc | Context/actor ownership đúng, không chuyển model object sai queue. |
| **L39 — Local file** | DB metadata có attachment nhưng file thiếu | Placeholder/cleanup có kiểm soát, không crash. |
| **L40 — Picker lifetime** | File URI từ picker không còn sau restart | Tệp quan trọng đã copy/persist quyền đúng hoặc có lỗi hợp lệ. |
| **L41 — Backup restore** | Khôi phục DB nhưng token/key không còn | Reauth/reconciliation, không coi dữ liệu đã sync tự động. |
| **L42 — Migration** | App nâng schema có pending edits | ID, revision, outbox, query metadata vẫn đúng. |
| **L43 — Network hint** | OS báo Internet nhưng backend unreachable | Không đổi Pending → Synced chỉ vì path available. |
| **L44 — Metered/Low Data Mode** | Ảnh lớn chờ upload trên mạng tốn phí | Tuân thủ policy, nội dung report vẫn hiển thị. |
| **L45 — Privacy** | HTTP/DB lỗi cần chẩn đoán | Không log raw token, ảnh hoặc nội dung biên bản. |
| **L46 — Performance** | 10.000 báo cáo local | Paging/projection/index giữ thời gian truy vấn phù hợp budget. |
| **L47 — Accessibility** | Screen reader đọc offline/sync banner | Có nhãn và hành động truy cập được, không chỉ biểu diễn bằng màu. |
| **L48 — Server revocation** | Quyền xem dữ liệu bị thu hồi | Local cache được hạn chế/cleanup đúng policy, không bypass server. |

### 35.1. Chọn tầng kiểm thử

| Tầng | Công cụ/điều kiện phù hợp | Tính chất kiểm |
|---|---|---|
| **Unit test domain** | Fake local rows, fake server DTO, fake clock | Freshness/merge, state derivation, revision. |
| **Room integration** | DB test thực, DAO, migration fixture | Transaction, Flow, query, row count, constraint. |
| **SwiftData/Core Data integration** | XCTest, ModelContainer/context fixture | Predicate, actor/queue, save và merge. |
| **Network contract** | Stub server, response có version/ETag, timeout | Partial response, error taxonomy, idempotency. |
| **Android UI/instrumentation** | Compose/Fragment lifecycle, WorkManager test tools | UI state, repeatOnLifecycle, worker logic. |
| **iOS UI/device** | XCTest/XCUITest, app scene/background | SwiftUI observation, khóa máy, app lifecycle. |
| **Thiết bị thật** | Tắt mạng, đổi Wi-Fi/cellular, restart, storage đầy | Behavior của OS, file lifetime và UX. |
| **Backend security** | Authorization, revoke, conflict và duplicate tests | Không cho local cache vượt quyền/không tạo giao dịch trùng. |

**runTest với thời gian ảo** giúp kiểm coroutine delay/retry; nó **không tự mô phỏng SQLite commit trên flash, HTTP socket thật hoặc WorkManager scheduling của OS**. Test với fake rất hữu ích nhưng không thay test device/process death.

### 35.2. Test double phải giữ được những tình huống race

Một fake repository quá đơn giản chỉ trả Success tức thì có thể che lỗi. Nên có khả năng:

1. Cho **GET A** trả sau **GET B**.
2. Cho DB commit **thất bại** hoặc delay.
3. Cho server **đã commit** nhưng response mất.
4. Cho worker **bị dừng** giữa send và ACK.
5. Cho local revision tăng trong lúc server response chờ.
6. Cho session account **đổi ngay trước remote merge**.
7. Cho file **có metadata nhưng bytes không tồn tại**.

Test cần khẳng định **trạng thái dữ liệu sau sự kiện**, không chỉ callback đã được gọi.

## 36. Kịch bản Gherkin nghiệm thu

~~~gherkin
Feature: Local source of truth cho trạng thái hiển thị FieldNotes

  Scenario: Mở lại ứng dụng khi không có mạng
    Given báo cáo A đã được ghi thành công trong database local
    And thiết bị không có Internet
    When kỹ thuật viên mở lại FieldNotes
    Then màn hình đọc và hiển thị báo cáo A từ local repository
    And không cần chờ HTTP thành công để hiển thị A
    And có thể hiển thị nhãn dữ liệu chưa được xác minh mới

  Scenario: Lỗi làm mới không xóa nội dung đã có
    Given màn hình đang hiển thị báo cáo A đã có ở local DB
    When request làm mới từ server nhận lỗi 503
    Then nội dung A vẫn hiển thị
    And màn hình có thông báo làm mới thất bại
    And lỗi refresh không được biến thành danh sách rỗng giả

  Scenario: Lưu offline và hiển thị trạng thái cục bộ
    Given kỹ thuật viên sửa ghi chú báo cáo A khi không có mạng
    When họ chọn Lưu
    And transaction báo cáo và outbox thành công
    Then nội dung mới được phát từ database observer
    And UI báo Đã lưu trên thiết bị
    And trạng thái đồng bộ vẫn là Pending

  Scenario: Không báo đã lưu khi storage thất bại
    Given kỹ thuật viên đang nhập ghi chú
    When database transaction thất bại vì hết dung lượng
    Then UI không báo Đã lưu trên thiết bị
    And raw input được giữ theo chính sách editor
    And người dùng có đường khắc phục hoặc thử lại

  Scenario: Server refresh không xóa thay đổi đang chờ
    Given báo cáo A có local revision 5 đang Pending
    And server trả dữ liệu dựa trên phiên bản cũ hơn
    When repository hợp nhất response vào local
    Then nội dung revision 5 vẫn được bảo vệ
    And trạng thái xung đột hoặc chờ sync được ghi đúng
    And HTTP callback không trực tiếp ghi đè editor

  Scenario: ACK của phiên bản cũ đến muộn
    Given worker đang gửi operation revision 5 của A
    When người dùng chỉnh tiếp và commit revision 6
    And server trả ACK cho operation revision 5
    Then operation revision 5 có thể được ghi nhận hoàn thành
    But báo cáo revision 6 vẫn chờ đồng bộ
    And UI không nói Đã đồng bộ cho revision 6

  Scenario: Backend đã commit nhưng response mất
    Given outbox có operationID ổn định cho tạo báo cáo A
    And backend đã commit lần gửi đầu
    When response bị mất và worker thử xử lý lại
    Then repository dùng reconciliation hoặc retry cùng operationID
    And backend không tạo bản ghi nghiệp vụ trùng
    And UI chỉ báo Synced sau xác nhận

  Scenario: Thay tài khoản trong lúc refresh đang chạy
    Given tài khoản A có request làm mới đang chờ
    When A đăng xuất và B đăng nhập
    And response của A đến muộn
    Then dữ liệu A không được ghi vào UI của B
    And repository kiểm owner và session generation
    And outbox của A không gửi bằng token B

  Scenario: Kết quả rỗng chưa chứng minh server không có dữ liệu
    Given local database chưa có báo cáo
    And metadata initialFetchCompleted là false
    When người dùng mở danh sách khi offline
    Then UI báo Chưa có dữ liệu trên thiết bị
    And không khẳng định server không có báo cáo

  Scenario: Dữ liệu đã lưu tồn tại sau process death
    Given database đã commit bản nháp và outbox thành công
    When hệ điều hành kết thúc tiến trình ứng dụng
    And người dùng khởi chạy lại ứng dụng
    Then dữ liệu được dựng lại từ local database
    And pending operation còn để retry theo policy
    And không cần ViewModel của tiến trình cũ

  Scenario: Ảnh chưa lưu bền vững không được đánh dấu đã lưu
    Given ảnh chỉ tồn tại trong cache hoặc URI tạm
    When người dùng nhấn Lưu báo cáo có ảnh
    Then ứng dụng xác minh file và metadata được lưu đúng
    And khi sao chép ảnh thất bại không báo Đã lưu ảnh offline

  Scenario: Dữ liệu tải phân trang không được xóa vì thiếu trang
    Given local database có nhiều report và pending drafts
    When API refresh chỉ trả trang đầu tiên
    Then repository chỉ merge phạm vi có bằng chứng
    And không xóa những report thiếu khỏi response phân trang
    And pending drafts vẫn tồn tại

  Scenario: Trợ năng cho trạng thái ngoại tuyến
    Given người dùng đang dùng TalkBack hoặc VoiceOver
    And một báo cáo đã lưu cục bộ nhưng chưa sync
    When màn hình hiển thị tình trạng dữ liệu
    Then có văn bản hoặc accessibility semantics nêu rõ Đã lưu trên thiết bị
    And trạng thái chờ đồng bộ và nút Thử lại được truy cập được
~~~

## 37. Bài thực hành: xây màn hình FieldNotes đọc từ local source of truth

### 37.1. Đề bài và dữ kiện chung

Đội phát triển xây màn danh sách và chi tiết FieldNotes trên **Android (Kotlin, Room, Flow, Compose)** và **iOS (SwiftData hoặc Core Data, SwiftUI/UIKit)**. Khi mạng hoạt động, backend cung cấp bản ghi và version. Khi offline, kỹ thuật viên phải **xem những gì đã lưu**, **sửa bản nháp**, **xem trạng thái chờ đồng bộ** và không bị một response cũ làm mất dữ liệu.

Toàn bộ dữ liệu sau là **giả định của bài tập**, không liên quan sản phẩm thực. Các trường thời gian là **ngày 08/03/2027 UTC**; epoch milliseconds dùng cho DB và bảng biểu dưới đây chỉ hiển thị HH:mm:ss cho dễ đọc. Các phép tính ở mỗi ca là **độc lập**, trừ khi đề ghi rõ sự kiện nối tiếp. Không cộng những thay đổi từ ca này vào kết quả của ca khác.

| localReportID | ownerID | title | localRevision | confirmedRevision | serverVersion | syncState | updatedAt UTC |
|---|---|---|---|---|---|---|---|
| **r-A1** | A | Kiểm tra bơm | 4 | 4 | v10 | SYNCED | 09:00:00 |
| **r-A2** | A | Kiểm tra van | 3 | 2 | v7 | PENDING | 09:02:00 |
| **r-A3** | A | Máy nén | 0 | -1 | null | PENDING | 08:58:00 |
| **r-B1** | B | Đường ống khu B | 1 | 1 | v3 | SYNCED | 09:03:00 |

**Quy ước của bài:** số **confirmedRevision=-1** nghĩa là chưa có revision nào được server xác nhận. Các bản ghi là **chưa xóa**. Danh sách lọc theo **owner hiện tại**, sort **updatedAt DESC, localReportID DESC**. **Không dùng serverVersion v10/v7 để so số**, vì đây là nhãn version opaque của backend; chỉ có thể so thứ tự nếu hợp đồng server định nghĩa.

Metadata của **collection báo cáo owner A** tại thời điểm **09:05:00 UTC**:

| Trường | Giá trị |
|---|---|
| **initialFetchCompleted** | true |
| **lastSuccessfulFetchAt** | 08:30:00 UTC |
| **lastAttemptAt** | 08:30:00 UTC |
| **freshness TTL mềm** | 10 phút |
| **network hiện tại** | Offline |
| **current account** | A |

Outbox của A có hai operation độc lập:

| operationID | reportID | payloadRevision | state |
|---|---|---|---|
| **op-A2-r3** | r-A2 | 3 | PENDING |
| **op-A3-create** | r-A3 | 0 | PENDING |

**Giả định backend:** các lệnh mutation có operationID ổn định, được backend đối soát/idempotent theo hợp đồng. Client không biết đã commit hay chưa nếu chỉ nhận network timeout; kết quả xác nhận được ghi vào local DB khi có bằng chứng.

### 37.2. Nhiệm vụ A — Vẽ kiến trúc và xác định SSOT

Vẽ sơ đồ chứa **màn hình, ViewModel/presentation owner, repository, Room/SwiftData/Core Data, network API, outbox và scheduler**. Chỉ rõ bằng mũi tên:

1. Luồng **đọc nội dung** vào UI đến từ local database.
2. Luồng **remote refresh** ghi lại vào DB sau validate/merge.
3. Luồng **save** ghi DB và outbox cùng commit.
4. Luồng **sync ACK** cập nhật đúng operationID/revision rồi DB phát UI state mới.
5. Vai trò của connectivity hint: chỉ gợi ý scheduler, không phải server acknowledgment.

Yêu cầu giải thích tại sao một callback API trả về ngay trong ViewModel **không được trở thành nguồn nội dung độc lập** với local DB.

### 37.3. Nhiệm vụ B — Tính trạng thái màn hình từ local

Sử dụng **bảng ban đầu tại 09:05 UTC**, chưa thực hiện lệnh ghi nào:

1. Tài khoản A thấy những report nào và theo thứ tự nào?
2. Báo cáo nào của A đã được server xác nhận đúng revision hiện tại?
3. Báo cáo nào đã được lưu trên thiết bị nhưng còn Pending?
4. Dữ liệu có được coi là Fresh trong TTL 10 phút không?
5. Khi Offline, UI nên hiển thị nội dung và banner nào?
6. Nếu current account đổi thành B, có được hiển thị r-A1/A2/A3 không?

**Đáp án tự đối chiếu:**

- A thấy **r-A2 → r-A1 → r-A3**, theo updatedAt giảm dần.
- **r-A1** có localRevision=confirmedRevision=4 và SYNCED; được xem đã đồng bộ theo giả định không còn attachment/outbox phụ thuộc.
- **r-A2, r-A3** có Pending; được xem là dữ liệu local đã commit nhưng chưa server xác nhận revision hiện tại.
- Từ 08:30 đến 09:05 là **35 phút**; vượt **TTL 10 phút**, nên dữ liệu cần được đánh dấu **Stale**. Việc revalidate phải đợi mạng/phù hợp policy; không xóa dữ liệu local.
- Có thể hiển thị cả ba báo cáo A với banner **“Đang xem dữ liệu đã lưu, chưa thể làm mới”** và trạng thái sync riêng từng báo cáo.
- Khi B đăng nhập, chỉ có **r-B1** trong dữ liệu ban đầu thuộc B; tuyệt đối không để A xuất hiện từ một collector cũ.

### 37.4. Nhiệm vụ C — Lưu ngoại tuyến và ACK đến muộn

Đây là **ca riêng** bắt đầu từ bảng ban đầu; worker đã gửi **op-A2-r3** nhưng chưa có ACK. Người dùng sửa r-A2 và commit một thay đổi mới thành **localRevision=4**, tạo operation **op-A2-r4** trong cùng transaction. Sau đó backend xác nhận **op-A2-r3**.

Yêu cầu:

1. Viết predicate UPDATE để chỉ mark report SYNCED nếu **localRevision bằng payloadRevision được ACK**.
2. Xác định row count khi ACK r3 đến.
3. Cho biết outbox op-A2-r3 và op-A2-r4 nên có trạng thái tương ứng nào.
4. UI lúc đó có được báo “Đã đồng bộ r-A2” không?
5. Mô tả vì sao chỉ dùng **isSynced Boolean** thiếu thông tin về revision.

**Đáp án tự đối chiếu:** điều kiện localRevision=3 không còn thỏa (hiện là 4), nên phép cập nhật mark Synced của report tác động **0 hàng**. Operation r3 có thể được ghi COMPLETE vì backend đã xác nhận; r4 vẫn Pending. UI vẫn cho thấy **revision 4 đã lưu cục bộ, chờ đồng bộ**.

### 37.5. Nhiệm vụ D — Remote refresh và conflict

Đây là **ca độc lập**, đưa r-A2 trở lại trạng thái ban đầu: localRevision 3, confirmedRevision 2, serverVersion v7, Pending. Server trả một snapshot mới **serverVersion v8** có phần **note** khác nội dung local đang chờ.

Yêu cầu:

1. Viết thuật toán merge có nhánh local dirty và remote version thay đổi.
2. Chỉ rõ giá trị nào được tiếp tục hiển thị trong editor.
3. Đề xuất cách lưu **remote shadow/conflict metadata** để sống qua app restart.
4. Mô tả UI khi người dùng chọn giữ bản local, giữ bản server hoặc giải quyết thủ công.
5. Nêu rủi ro nếu Room dùng **REPLACE** hoặc SwiftData model bị gán trực tiếp từ response.

**Tự đối chiếu:** không thể tự quyết định server thắng chỉ vì response đến sau; giữ nội dung local revision 3 và đưa vào **Conflict/NeedsAction** khi không có merge an toàn. Quyết định hợp nhất phải rõ về base version và có thể kiểm thử.

### 37.6. Nhiệm vụ E — Tập hợp rỗng và response phân trang

Hai tình huống **độc lập**:

- **E1:** owner C chưa có report local, **initialFetchCompleted=false**, đang offline.
- **E2:** owner A có các report ban đầu; API refresh chỉ trả **trang đầu gồm r-A1 và r-A2**, chưa có r-A3.

Yêu cầu:

1. Ở E1, viết empty-state message đúng nghĩa.
2. Ở E2, xác định có được xóa r-A3 vì không nằm trong response không.
3. Thiết kế queryScopeKey/remote page key hoặc metadata đủ để phân biệt **chưa tải trang** với **đã xác minh không tồn tại**.
4. Giải thích trường hợp nào có thể đánh dấu initialFetchCompleted=true cho phạm vi toàn collection.

**Tự đối chiếu:** E1 hiển thị **“Chưa có dữ liệu trên thiết bị”**, không khẳng định server trống. E2 **không xóa r-A3** chỉ vì thiếu trong một page; cần biết server có full-snapshot contract hay không và local pending edits vẫn phải được giữ.

### 37.7. Nhiệm vụ F — Tác vụ nền và process death

Ứng dụng đã commit **r-A3/op-A3-create**. Điện thoại bị OS terminate khi app vào background; mạng trở lại sau đó.

Yêu cầu:

1. Nêu thành phần phải tồn tại sau kill: report, outbox, operationID, payload và metadata.
2. Trên Android, xây kế hoạch WorkManager đọc outbox, xử lý constraints, retry và idempotency.
3. Trên iOS, chọn cơ chế background theo loại công việc, không giả định Task thường chạy qua terminate.
4. Mô tả recovery nếu HTTP gửi thành công nhưng worker bị kill trước khi DB ghi ACK.
5. Nếu app yêu cầu xác thực lại, outbox và bản nháp nên chuyển trạng thái gì?

**Tự đối chiếu:** dữ liệu đã commit không cần ViewModel còn sống; worker dùng **cùng op-A3-create** để đối soát/retry. Không mark Synced chỉ vì network available hoặc Worker đã enqueue. Khi thiếu token, giữ Pending/NeedsAuth theo policy, không dùng token B để gửi A.

### 37.8. Nhiệm vụ G — Triển khai và kiểm thử trên hai nền tảng

Trên **Android**:

1. Room Entity/DAO cho report + outbox.
2. Flow quan sát đúng owner/report; ViewModel combine với trạng thái refresh.
3. Transaction save/cập nhật revision và outbox.
4. WorkManager chỉ đọc outbox và cập nhật local sau backend ACK.
5. Compose thu thập bằng collectAsStateWithLifecycle, không gọi network trong composable body.

Trên **iOS**:

1. SwiftData @Model hoặc Core Data model có owner/revision/sync metadata.
2. @Query/FetchDescriptor hoặc fetched results quan sát local, lọc owner tại nguồn.
3. Repository gọi URLSession rồi validate/merge vào ModelContext/NSManagedObjectContext đúng actor/queue.
4. Tách raw editor draft khỏi committed record; có đường conflict/reauth.
5. Định nghĩa khả năng background và file protection theo target OS.

**Yêu cầu kiểm thử:** chọn tối thiểu **12 ca L01–L48**, bắt buộc có Cold offline, SaveFailed, late ACK, session switch, partial page, process death và một tình huống UI refresh error giữ content.

### 37.9. Sản phẩm cần nộp

Người học chuẩn bị một gói gồm:

- Sơ đồ data flow một chiều và định nghĩa local source of truth.
- Bảng state gồm content, sync, freshness, save status, refresh status.
- Model/report query và outbox transaction, identity/owner/version policy.
- Flow/SwiftData read path và refresh-to-DB write path minh họa.
- Quy tắc merge, conflict, tombstone, partial page và ACK theo revision.
- Bản tính tay ở bài B, C, D, E và phương án F.
- Ít nhất 12 test case cùng expected database/UI state.

### 37.10. Rubric chấm tự đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Nguồn sự thật** | Content UI đọc từ local DB, network chỉ cập nhật qua repository. |
| **Giữ dữ liệu** | Refresh failure không xóa content; offline save commit trước khi báo SavedLocal. |
| **Trạng thái rõ** | Stale khác Pending, SavedLocal khác Synced, empty-unknown khác known-empty. |
| **Revision** | ACK r3 không mark r4, local dirty không bị remote overwrite. |
| **Đồng bộ** | Outbox/operationID bền vững, worker recovery/idempotency đúng. |
| **Owner** | A/B không lẫn data/credential/callback. |
| **Cross-platform** | Room/Flow và SwiftData/Core Data có owner/context/lifecycle phù hợp. |
| **Kiểm thử** | Có race, process death, partial page, network lỗi, storage lỗi và data migration. |

## 38. Các sai lầm thường gặp khi thiết kế local-first

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| UI đọc trực tiếp API, database chỉ là cache phụ | Không mở được màn khi offline, data hai nơi mâu thuẫn | UI quan sát local repository; API merge về local. |
| Giữ bản sao report độc lập ở ViewModel và Room | Callback/recomposition gây state không nhất quán | Một nguồn nghiệp vụ, state presentation chỉ derive. |
| Coi local source of truth thắng server mọi trường hợp | Bỏ quyền/revocation/conflict server | Tách authority backend với local read model. |
| Dùng Loading/Success/Error duy nhất | Refresh lỗi làm mất content đã lưu | Tách content, save, sync, refresh, freshness. |
| Biến mọi IOException thành danh sách rỗng | Báo sai server không có report | Giữ content/metadata, hiện refresh error riêng. |
| Màn hình trống được hiểu “server rỗng” | Sai khi chưa initial fetch hoặc chưa tải đủ trang | Metadata theo owner/collection/filter. |
| Mạng available được hiểu “đã sync” | UI xác nhận sai dữ liệu | Chỉ Synced khi backend ACK operation/revision. |
| Có response server là UPDATE REPLACE không kiểm tra | Ghi đè pending local edits | Merge policy, revision và conflict. |
| Remote trả page 1 thì xóa mọi row không thấy | Mất dữ liệu trang khác hoặc local draft | Quản lý page keys/full-snapshot semantics. |
| Delta cursor commit trước khi rows được áp | Bỏ qua thay đổi trong lần sync sau | Cùng transaction theo hợp đồng delta feed. |
| Dùng timestamp client làm authority duy nhất | Clock skew/đổi timezone gây mất update | Local revision + server version/ETag. |
| Lấy ETag dạng String rồi so lớn/nhỏ | Version opaque không có thứ tự số | Dùng đúng contract server, không tự đoán. |
| Autosave báo SavedLocal khi timer được đặt | Dữ liệu mất nếu app bị kill trước commit | Xác nhận transaction rồi mới báo đã lưu. |
| Lưu report rồi quên outbox | Người dùng tưởng đã gửi nhưng không có operation | Ghi cùng DB transaction. |
| Không giữ payload/snapshot của operation | Worker gửi revision mới dưới operationID cũ | Immutable payload/ref, versioned operation. |
| Mỗi ký tự sinh một lệnh sync | Outbox phình, hao pin/data, race | Debounce/coalesce theo contract và owner. |
| HTTP timeout POST được hiểu server chưa commit | Retry gây duplicate report | AwaitingConfirmation, idempotency/reconciliation. |
| ACK r5 đặt Synced cho report đã lên r6 | Che mất thay đổi mới | Conditional update theo payloadRevision. |
| Không có lease khi worker đang Sending | App kill khiến outbox kẹt mãi | Lease expiry/recovery và idempotency. |
| Enqueue WorkManager là đã hoàn tất | Worker còn có thể đợi/dừng/lỗi | DB state bền vững và xác nhận server. |
| ViewModelScope dùng làm queue sync chính | Mất job khi owner/process chết | Outbox + scheduler nền đúng OS. |
| Tự làm network trong composable body | Recomposition tạo nhiều GET/POST | Coordinator/effect đúng owner, separate observe/refresh. |
| Collect Flow ở Fragment thay vì View lifecycle | Update View đã bị hủy, leak | viewLifecycleOwner + repeatOnLifecycle. |
| SwiftUI @Query fetch mọi account rồi filter View | Tốn RAM, tăng rủi ro lộ dữ liệu | Predicate owner ngay tại nguồn. |
| SwiftData model đổi từ background sai actor | Race/context corruption | Context/ModelActor ownership và DTO/ID crossing. |
| Check revision của object cũ coi là CAS đa context | Lost update giữa nhiều editor | Serial writer/conditional update/merge. |
| Gán response vào TextField khi người dùng đang gõ | Cursor nhảy, mất raw input chưa lưu | EditorDraft dirty state + base revision. |
| Tin database transaction cũng commit file và HTTP | File orphan/đồng bộ không nhất quán | Staging, compensation, outbox. |
| Lưu URI tạm từ picker rồi nói đã lưu offline | Sau restart không mở được ảnh | App-private file hoặc persisted access hợp lệ. |
| Đăng xuất A vẫn để worker A dùng token B | Lộ dữ liệu và vi phạm quyền | Account-bound outbox/session generation. |
| Token được lưu trong report DB | Rò secret, mở rộng quyền đọc | Credential vault riêng, log redaction. |
| Cache không có TTL/invalidations | Hiển thị dữ liệu cũ mà không cảnh báo | Metadata freshness và policy revalidate. |
| TTL quá ngắn dẫn tới refresh liên tục | Tốn pin và bị rate limit | Đo usage, coalescing, backoff/jitter. |
| Không test offline cold start | Lỗi chỉ phát hiện ngoài hiện trường | Test kill/restart offline và persistent DB. |
| Test chỉ dùng fake Success ngay | Che race, timeout, storage failure | Fake có delay/conflict/late callback và device tests. |
| Migrate schema bằng xóa DB | Mất pending drafts/outbox/ảnh | Versioned migrations với dữ liệu cũ. |
| Chỉ đo HTTP success rate | Không thấy save failed/outbox kẹt | Theo dõi local commit và time-to-sync. |

## 39. Checklist triển khai trước khi phát hành

### 39.1. Data contract

- **Domain vs persistence vs UI/editor state** có ranh giới rõ.
- Report có localID ổn định, owner, revision và server mapping đúng.
- Pending local edits không bị remote upsert/REPLACE xóa.
- Có metadata query scope và initial fetch để phân biệt unknown-empty.
- Freshness không đồng nhất với sync status; được derive theo policy.
- Server version, ETag, delta cursor và tombstone được áp theo contract.
- Không gửi token trong report/outbox plaintext hoặc log.

### 39.2. Đường đọc

- UI subscribe local repository/database cho đúng owner/report/filter.
- Bản local xuất hiện trước khi network call hoàn thành khi dữ liệu đã có.
- Refresh hợp lệ merge về DB, không bypass trực tiếp sang UI content.
- Failed refresh giữ content, có banner và đường Retry.
- List có projection/paging/index, không query toàn bộ/giải mã ảnh gốc.
- Compose/Fragment/SwiftUI observer có lifecycle/context ownership đúng.
- Raw editor chưa lưu không bị snapshot mới ghi đè.

### 39.3. Đường ghi và sync

- Lệnh Save có validation, owner, expectedRevision và transaction.
- Report và outbox cùng commit, có operationID bền vững.
- Chỉ SavedLocal sau commit thành công; storage error giữ raw input theo policy.
- Worker đọc outbox, claim/lease và retry có giới hạn, idempotency server.
- ACK chỉ đánh dấu đúng operationID/revision, không biến r6 thành Synced từ ACK r5.
- Timeout ở mutation có trạng thái AwaitingConfirmation/reconciliation.
- Background logic tuân thủ WorkManager/BGTaskScheduler/URLSession semantics.
- Token/key không nhét vào Worker inputData hoặc trạng thái UI.

### 39.4. Quyền riêng tư và thay đổi tài khoản

- Local query, remote merge, worker và ảnh có owner/session generation.
- Logout/reauth không làm data A xuất hiện cho B.
- Revocation server và sensitive cache có retention/cleanup policy.
- Backup/restore, key availability, ảnh file và URI lifetime đã kiểm thử.
- DB migration giữ localID, outbox, revision và query metadata.

### 39.5. Kiểm thử và vận hành

- Test cold offline, known empty/unknown empty, stale refresh, storage full.
- Test concurrent editor, late server response, late ACK và duplicate retry.
- Test partial page, tombstone, server conflict và owner switch.
- Test process death/OS stop trên Android và iOS device.
- Có metric local first content, outbox lag/age, conflict, migration và file orphan.
- VoiceOver/TalkBack có thể nhận biết trạng thái lưu/sync mà không chỉ dựa vào màu.

## 40. Tài liệu chính thức nên tham khảo

### 40.1. Android và Kotlin

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): định hướng repository, local data source, network sync và trạng thái offline.
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer): vai trò repository và source of truth trong kiến trúc Android.
- [Android Developers — Room overview](https://developer.android.com/training/data-storage/room): truy cập SQLite qua Entity, DAO, database.
- [Android Developers — Accessing data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): query, Flow và thao tác dữ liệu.
- [Android Developers — Paging 3 overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): dữ liệu phân trang.
- [Android Developers — Paging RemoteMediator](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db): kết hợp network fetch với local database.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): state và observation.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): viewModelScope, repeatOnLifecycle và lifecycle.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững và constraints.
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions): migration và kiểm thử.

### 40.2. iOS và Swift

- [Apple — SwiftData](https://developer.apple.com/documentation/swiftdata): @Model, ModelContainer, ModelContext và persistence.
- [Apple — Query (SwiftData)](https://developer.apple.com/documentation/swiftdata/query): quan sát local models trong SwiftUI.
- [Apple — FetchDescriptor](https://developer.apple.com/documentation/swiftdata/fetchdescriptor): predicate, sort, fetch limit.
- [Apple — ModelContext](https://developer.apple.com/documentation/swiftdata/modelcontext): truy cập model và save.
- [Apple — Core Data](https://developer.apple.com/documentation/coredata): quản lý object graph và persistent stores.
- [Apple — NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext): context và concurrency.
- [Apple — URLSession](https://developer.apple.com/documentation/foundation/urlsession): lấy dữ liệu server và network operations.
- [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): task nền theo chính sách iOS.
- [Apple — NWPathMonitor](https://developer.apple.com/documentation/network/nwpathmonitor): network path hints.

### 40.3. SQLite, đồng bộ và tiêu chuẩn

- [SQLite — Transactions](https://sqlite.org/lang_transaction.html): nguyên tắc commit/rollback.
- [SQLite — Foreign Keys](https://sqlite.org/foreignkeys.html): quan hệ và xóa tham chiếu.
- [SQLite — Write-Ahead Logging](https://sqlite.org/wal.html): concurrency của SQLite.
- [SQLite — Query Planner](https://sqlite.org/queryplanner.html): index và kế hoạch query.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): phương thức, status, conditional requests và validators.
- [OWASP Mobile Application Security](https://mas.owasp.org/): bảo vệ dữ liệu, mạng và kiểm thử ứng dụng di động.

**Lưu ý cập nhật:** Room, Kotlin coroutines, Paging, SwiftData, Core Data và chính sách scheduler OS tiếp tục thay đổi theo phiên bản. Trước khi dùng mẫu code, kiểm tra **Android minSdk/API level, iOS deployment target, thư viện, backend version/delta contract và quy tắc quyền/backup**; bài học diễn giải kiến trúc và tradeoff, không bảo đảm mọi snippet chạy độc lập trong mọi cấu hình.

## 41. Kết luận

**Local source of truth cho trạng thái hiển thị là một hợp đồng kiến trúc, không phải chỉ một tính năng cache.** Màn hình FieldNotes đọc nội dung đã cam kết từ local repository/database; network fetch hợp nhất vào local theo owner/revision/conflict policy; lệnh Save cập nhật bản nháp và outbox trong transaction; scheduler nền gửi operation bền vững; backend ACK được ghi có điều kiện trước khi UI báo đã đồng bộ. Thiết kế đó cho phép hiển thị dữ liệu ngay khi offline mà vẫn thừa nhận server là nơi có thẩm quyền về quyền truy cập và kết quả giao dịch. Trạng thái **nội dung, độ mới, lưu cục bộ, đồng bộ, lỗi refresh và raw editor** phải có ranh giới riêng, để một lần mất mạng không xóa dữ liệu đã lưu và một callback đến muộn không ghi đè chỉnh sửa mới. Khi kết hợp Room/Flow trên Android, SwiftData/Core Data trên iOS, outbox, conflict handling, account isolation, kiểm thử process death và migration, ứng dụng di động có thể duy trì trải nghiệm nhất quán ngay cả khi mạng thay đổi liên tục.
