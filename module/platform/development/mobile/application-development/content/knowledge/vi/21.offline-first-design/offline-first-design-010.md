# Hiển thị trạng thái pending, stale, conflict và thất bại

## Mục tiêu và bối cảnh

Nhân viên kho đang kiểm kê một lô hàng trên ứng dụng **Kiểm Kê Nhanh**. Họ nhập số lượng, bấm **Lưu**, rồi đi vào khu vực không có sóng. Ứng dụng đã ghi dữ liệu vào cơ sở dữ liệu trên thiết bị nhưng chưa gửi được lên máy chủ. Sau đó người dùng quay lại màn danh sách, nơi có một số phiếu được tải từ hôm trước. Một đồng nghiệp đã sửa cùng phiếu trên thiết bị khác; đến khi có mạng trở lại, yêu cầu đồng bộ của nhân viên bị từ chối do phiên bản dữ liệu đã thay đổi.

Trong tình huống ấy, giao diện không thể chỉ hiển thị một nhãn chung **“Thành công”** hoặc **“Lỗi”**. Phải phân biệt được:

- **Pending:** thay đổi đã được lưu trên thiết bị nhưng chưa nhận xác nhận đồng bộ cho chính thay đổi ấy.
- **Stale:** bản dữ liệu đọc từ nguồn bên ngoài có thể không còn mới, hoặc không còn thỏa chính sách xác minh hiện tại.
- **Conflict:** có hai thay đổi/phiên bản không thể tự áp dụng an toàn thành một kết quả, cần chính sách hợp nhất hoặc quyết định của người dùng.
- **Failure:** một thao tác cụ thể không đạt hậu điều kiện mong muốn, cần phân biệt lỗi lưu cục bộ, lỗi mạng tạm thời, lỗi phân quyền, lỗi dữ liệu và lỗi đồng bộ.

Một phiếu **có thể đồng thời** có bản đọc máy chủ *stale*, thay đổi local *pending* và một lỗi tải ảnh tạm thời. Đây là các **chiều trạng thái khác nhau**, không nên ép mọi trường hợp vào một enum duy nhất rồi đánh mất thông tin quan trọng.

Bài thuộc chương **Thiết kế ngoại tuyến** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Nội dung tập trung vào **thiết kế biểu đạt trạng thái dữ liệu và thao tác trong UI**; API, persistence và đồng bộ được giải thích như những điều kiện để UI báo đúng.

Sau bài này, bạn có thể:

1. Xác định chính xác lúc nào được hiện **Đã lưu trên thiết bị**, **Đang chờ đồng bộ**, **Đã đồng bộ**, **Dữ liệu có thể đã cũ**, **Xung đột** và **Chưa lưu được**.
2. Thiết kế state model tách **local durability, sync outcome, remote freshness, conflict, access và lỗi**.
3. Xây các màn danh sách, chi tiết và biểu mẫu có thông điệp, hành động và chỉ báo đủ rõ cho người dùng offline.
4. Liên kết các trạng thái UI với **database transaction + outbox + operation ID ổn định**, thay vì chỉ với callback HTTP.
5. Xử lý **409/412, ETag/version, 401/403, 422, 429, timeout, cancellation** và ACK bị mất mà không ghi đè hoặc báo sai.
6. Dùng ví dụ Kotlin/Jetpack Compose và Swift/SwiftUI để diễn tả trạng thái theo kiến trúc dễ kiểm thử.
7. Đảm bảo accessibility, bản địa hóa, quyền riêng tư, vòng đời Android/iOS, chuyển tài khoản và tác vụ nền không làm mất tính trung thực của UI.
8. Lập ma trận kiểm thử với các ca khó: mất mạng, process death, stale data, conflict, retry trùng, logout và cập nhật đến muộn.

## 1. Nguyên tắc đầu tiên: chỉ báo trạng thái khi hậu điều kiện đã đúng

Một thao tác **Lưu phiếu** thường trải qua nhiều ranh giới:

```text
1. Người dùng nhập dữ liệu                  -> DraftEditing
2. Ứng dụng kiểm tra dữ liệu                -> Validated
3. Đang ghi local database                  -> SavingLocally
4. Local transaction commit thành công     -> SavedLocally
5. Outbox còn yêu cầu chưa gửi              -> PendingSync
6. Worker thực sự gửi request              -> Syncing
7. Backend xác nhận đúng operation/revision -> Synced
```

**Không được** hiển thị `SavedLocally` chỉ vì `onClick` đã chạy; phải chờ local commit. **Không được** hiển thị `Synced` chỉ vì có Internet, request đã khởi tạo, nhận HTTP 202 (*Accepted*) hoặc một request GET khác trả 200. Trạng thái `Synced` phải gắn với **xác nhận của backend cho đúng operation hoặc cơ chế reconciliation tương đương đã được hợp đồng xác lập**.

### 1.1. Pending không có nghĩa chưa lưu

**PendingSync** là trạng thái hợp lệ và thường tích cực trong hệ thống offline-first: người dùng đã lưu được công việc trên thiết bị; thao tác còn chờ mạng hoặc lượt scheduler phù hợp. Nó khác:

- `DraftUnsaved`: dữ liệu chỉ trong RAM/chưa commit.
- `SavingLocally`: đang cố commit, chưa được phép báo đã lưu.
- `UploadInFlight`: request đã được bắt đầu, nhưng outcome chưa được xác nhận.
- `Synced`: server đã xác nhận đúng phiên bản/thao tác.
- `NeedsAttention`: server từ chối do conflict, validation hoặc vấn đề không thể retry mù.

### 1.2. Stale không tự là một lỗi

Một danh sách phiếu hiển thị từ database với dòng chữ **“Cập nhật lần cuối 08:30”** có thể hữu ích hơn màn hình trắng khi mất mạng. Stale thể hiện **độ mới của bản dữ liệu đọc**, không nhất thiết nghĩa dữ liệu sai. Nhưng nếu nghiệp vụ cần **giá tồn kho tức thời** để ra quyết định quan trọng, có thể phải vô hiệu hóa hành động dựa trên dữ liệu cũ và yêu cầu xác minh lại.

### 1.3. Conflict không tự là “mất mạng”

Nếu backend trả `412 Precondition Failed` khi client gửi `If-Match` với revision cũ, máy chủ đã nhận và xử lý request tới mức **biết precondition không còn đúng**. Tự thử lại bằng cách bỏ `If-Match` có thể gây **mất cập nhật của đồng nghiệp**. UI phải cho người dùng hiểu có hai phiên bản cần giải quyết.

### 1.4. Failure luôn cần **đối tượng thất bại**

Chữ “Thất bại” phải trả lời **việc gì** thất bại:

| Thao tác | Lỗi ví dụ | Điều vẫn có thể đúng |
|---|---|---|
| Lưu dữ liệu trên máy | Database bị đầy hoặc transaction rollback | Draft còn trong editor RAM |
| Tải danh sách mới | Timeout/503 | Danh sách cached trước đó vẫn có |
| Đồng bộ phiếu | Mất mạng hoặc 429 | Phiếu đã commit local vẫn an toàn |
| Gửi phiếu | 422/409/412 | Local draft vẫn còn, cần sửa/giải quyết |
| Tải thumbnail | File cache miss, URL lỗi | Phiếu và ảnh gốc không mất |
| Làm mới phiên | Refresh token hết hạn | Local data có thể còn nhưng quyền đọc bị giới hạn |

Không gộp mọi lỗi thành **“Chưa lưu”** hoặc **“Đã mất dữ liệu”**. Khi đã commit local mà sync thất bại, thông điệp đúng thường là **“Đã lưu trên thiết bị. Chưa đồng bộ được.”**

## 2. Nên mô hình hóa trạng thái theo nhiều chiều độc lập

Một anti-pattern phổ biến:

```kotlin
enum class ScreenStatus {
    LOADING, SUCCESS, PENDING, STALE, CONFLICT, ERROR
}
```

Enum này không diễn tả được một danh sách đã tải thành công nhưng stale, đang có một phiếu pending và đồng thời có lỗi refresh. Nếu dùng `STALE`, UI sẽ mất thông tin pending; nếu dùng `PENDING`, UI có thể bỏ nhãn stale. Thay vào đó hãy tách các **trục trạng thái**.

### 2.1. Trục A — Độ bền của thay đổi local

| Trạng thái | Ý nghĩa | Nguồn sự thật |
|---|---|---|
| `Editing` | Nháp đang sửa trong UI | Screen/VM state |
| `SavingLocal` | Transaction local chưa hoàn tất | Repository operation |
| `LocalCommitted` | Nội dung đã commit thành công | Database |
| `LocalSaveFailed` | Chưa bảo đảm lưu được dữ liệu mới | Lỗi transaction/storage |

**Không suy ra `LocalCommitted` từ trạng thái trong ViewModel** nếu DB write còn chưa xong. Nếu ứng dụng có autosave, phải phân biệt snapshot đã commit và các ký tự người dùng vừa nhập sau snapshot đó.

### 2.2. Trục B — Kết quả gửi thay đổi lên server

| Trạng thái | Ý nghĩa | UI gợi ý |
|---|---|---|
| `NotApplicable` | Không có thay đổi local cần gửi | Không hiện badge pending |
| `Queued` | Outbox đã commit, chưa gửi/đang chờ điều kiện | **Chờ đồng bộ** |
| `Sending` | Worker đã phát request có operation ID | **Đang đồng bộ** |
| `AwaitingResolution` | Outcome không thể tự kết luận (ví dụ ACK mất) | **Đang kiểm tra trạng thái đồng bộ** |
| `Synced` | Backend đã xác nhận operation/revision tương ứng | **Đã đồng bộ** |
| `BlockedConflict` | Conflict cần xử lý | **Có xung đột** |
| `BlockedValidation` | Server từ chối nội dung cần sửa | **Cần sửa dữ liệu** |
| `BlockedAuth` | Thiếu phiên/quyền phù hợp | **Cần đăng nhập/kiểm tra quyền** |

Ở tầng lưu trữ, các trạng thái như `Sending` phải có **lease/timeout/recovery**. Nếu app chết khi đang gửi, lần mở lại không được giữ `Sending` vĩnh viễn. Có thể đưa về queued/unknown outcome và dùng **cùng operation ID** để reconciliation.

### 2.3. Trục C — Độ mới của dữ liệu nhận từ server

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| `NeverLoaded` | Chưa có snapshot server/local hợp lệ | Loading/empty-onboarding theo dữ liệu thực |
| `Fresh(asOf)` | Được xác minh mới theo chính sách | Hiển thị bình thường |
| `Stale(lastVerifiedAt)` | Vượt freshness policy/chưa revalidate | Gắn nhãn thời điểm, cho refresh khi phù hợp |
| `Revalidating` | Đang kiểm tra bản dữ liệu cũ | Giữ nội dung cũ + indicator không che toàn màn |
| `Unavailable` | Không đọc được source hoặc không có snapshot | Error/empty tùy nguyên nhân |

**Freshness không thay thế authorization**. Một snapshot chưa hết TTL không cho phép tài khoản B đọc dữ liệu thuộc tài khoản A. Khi một quyền bị thu hồi, app cần tuân thủ chính sách **offline access** đã định nghĩa, không lấy `lastVerifiedAt` làm bằng chứng quyền còn hiệu lực.

### 2.4. Trục D — Quyền truy cập và định danh tài khoản

| Trạng thái | UI/logic |
|---|---|
| `Authorized(accountID)` | Có thể xem dữ liệu đúng scope |
| `NeedsAuthentication` | Hiển thị cổng đăng nhập, không hiện protected data |
| `Forbidden` | Không có quyền với tài nguyên; không retry vô hạn |
| `SessionChecking` | Chưa xác minh session khôi phục; không chớp dữ liệu cũ |
| `AccountSwitched` | Hủy/gắn generation và cache/data namespace mới |

Account scope là **điều kiện đầu vào** của việc render, không phải một badge phụ có thể bỏ qua.

### 2.5. Trục E — Lỗi và ý định khôi phục

Lỗi nên mang **operation**, **cause**, **retryability** và một hành động khắc phục:

```text
Failure:
    operation = SAVE_LOCAL | REFRESH_READ | SYNC_WRITE | LOAD_ATTACHMENT
    category = NETWORK | SERVER | VALIDATION | AUTH | CONFLICT
               | STORAGE | DECODING | PERMISSION
    isRetryable = true / false / requiresDecision
    occurredAt = timestamp
    correlationID? = opaque troubleshooting ID
    retainedLocalData = true / false
```

UI không nên lấy trực tiếp `exception.message` làm thông báo người dùng: nó có thể chứa địa chỉ file, token, stack trace hoặc chi tiết server nhạy cảm. Hãy map lỗi có kiểu sang **chuỗi bản địa hóa và hành động cụ thể**.

### 2.6. Một ví dụ trạng thái đồng thời

```text
Phiếu X:
    localCommit = LocalCommitted
    sync = Queued
    serverSnapshot = Stale(lastVerifiedAt = 08:30)
    access = Authorized(account A)
    lastRefreshError = NetworkTimeout

UI có thể hiện:
    Nội dung phiếu từ DB local
    Badge: "Chờ đồng bộ"
    Thông báo nhỏ: "Dữ liệu máy chủ cập nhật lần cuối 08:30"
    Nút: "Thử cập nhật"
    Dòng trạng thái: "Phiếu đã lưu trên thiết bị"
```

Không cần một màn hình lỗi phủ toàn bộ nội dung, vì người dùng **vẫn có dữ liệu local hợp lệ** và có thể tiếp tục các tác vụ offline được sản phẩm cho phép.

## 3. Sơ đồ trạng thái: từ nhập liệu đến server ACK

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> SavingLocal: User taps Save
    SavingLocal --> LocalSaveFailed: DB transaction fails
    LocalSaveFailed --> Editing: User retries/edits
    SavingLocal --> PendingSync: DB commits form + outbox
    PendingSync --> Sending: Worker can run
    Sending --> Synced: ACK confirms operation/version
    Sending --> PendingSync: Retryable failure / backoff
    Sending --> UnknownOutcome: Timeout after request may have committed
    UnknownOutcome --> PendingSync: Retry same idempotency key
    UnknownOutcome --> Synced: Reconcile confirms same operation
    Sending --> Conflict: 409/412 version conflict
    Sending --> NeedsCorrection: 422 validation
    Sending --> NeedsAuth: Invalid session or permissions
    Conflict --> PendingSync: User resolves + new valid operation
    NeedsCorrection --> Editing: User corrects fields
    NeedsAuth --> PendingSync: Session restored for same account
```

Đây là sơ đồ **logic**. Không nên coi mọi kết quả HTTP `2xx` là `Synced`: với API trả `202 Accepted`, client phải chờ trạng thái xử lý thực theo contract. Với thao tác gửi trong outbox, nếu backend ACK đã được lưu bền vững nhưng UI chưa re-render, UI có thể cập nhật khi observer đọc lại database; **DB là nguồn chân lý local**, không phải callback của screen.

### 3.1. Timeline mất mạng và quay lại

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant UI as Form UI
    participant DB as Local DB + Outbox
    participant SYNC as Sync coordinator
    participant API as Backend
    U->>UI: Nhập 12, bấm Lưu
    UI->>DB: Transaction(form + operationID)
    DB-->>UI: Commit thành công
    UI-->>U: Đã lưu trên thiết bị / Chờ đồng bộ
    Note over UI,SYNC: Không có mạng, không có server ACK
    SYNC->>DB: Đọc queued khi OS cho phép
    SYNC->>API: POST với stable operationID
    alt Server xác nhận xong
        API-->>SYNC: ACK cho đúng operation
        SYNC->>DB: Cập nhật Synced + server revision
        DB-->>UI: Observe cập nhật
        UI-->>U: Đã đồng bộ
    else Mất ACK hoặc timeout
        SYNC->>DB: Giữ pending / unknown outcome
        DB-->>UI: Vẫn là Chờ đồng bộ
        UI-->>U: Công việc vẫn lưu trên thiết bị
    end
```

**Một câu status có chủ ngữ và hậu điều kiện rõ** thường đáng tin hơn icon cloud có dấu tick không có giải thích.

## 4. Giao diện nên thể hiện trạng thái ở đúng cấp độ

Thông tin đồng bộ có thể liên quan tới **một thao tác**, **một phiếu**, **toàn bộ danh sách** hoặc **cả tài khoản**. Một banner “Đang đồng bộ...” phía trên cùng không giải thích phiếu nào đã xong, phiếu nào xung đột.

### 4.1. Bốn cấp độ hiển thị

| Cấp độ | Thông tin cần thể hiện | Ví dụ |
|---|---|---|
| **Trường nhập** | Validation và tình trạng bản nháp | “Số lượng phải lớn hơn 0” |
| **Phiếu/bản ghi** | Pending, sending, synced, conflict, needs correction | “Phiếu này chờ đồng bộ” |
| **Danh sách/nguồn đọc** | Freshness, stale, đang làm mới, lỗi tải | “Cập nhật lần cuối 08:30” |
| **Ứng dụng/tài khoản** | Offline, phiên hết hạn, worker bị trì hoãn | “Đang ngoại tuyến. Các thay đổi được lưu trên máy.” |

Đừng lặp một toast sau mỗi lần Room/SwiftData observer cập nhật. Những trạng thái **dài hạn** cần nhãn tồn tại trong màn hình; snackbar/toast chỉ thích hợp phản hồi **một sự kiện ngắn hạn** và không nên là nơi duy nhất lưu thông tin “phiếu chưa đồng bộ”.

### 4.2. Bảng ngôn ngữ giao diện khuyến nghị

| Trạng thái thực | Nhãn ngắn | Thông điệp chi tiết | Hành động |
|---|---|---|---|
| Local transaction đang chạy | Đang lưu… | “Đang lưu thay đổi trên thiết bị.” | Chặn nút Lưu lặp theo policy |
| DB commit thành công, chưa gửi | Chờ đồng bộ | “Đã lưu trên thiết bị. Sẽ đồng bộ khi có kết nối và hệ thống cho phép.” | Xem chi tiết trạng thái |
| Request đang gửi | Đang đồng bộ | “Đang gửi thay đổi. Bạn có thể tiếp tục công việc khác.” | Không gửi thao tác trùng |
| Backend ACK cho operation | Đã đồng bộ | “Bản cập nhật này đã được máy chủ xác nhận.” | Không cần hoặc Xem lịch sử |
| Snapshot server quá thời hạn kiểm tra | Dữ liệu có thể đã cũ | “Thông tin được xác minh lần cuối lúc 08:30.” | Thử cập nhật |
| Conflict chưa xử lý | Cần giải quyết xung đột | “Phiếu đã thay đổi ở nơi khác. Chọn cách giữ thông tin.” | Xem khác biệt |
| Local DB commit thất bại | Chưa lưu được | “Thay đổi mới chưa được lưu trên thiết bị.” | Thử lưu, giữ bản nháp |
| Network failure sau local commit | Chưa đồng bộ được | “Thay đổi vẫn được lưu trên thiết bị.” | Thử lại khi phù hợp |
| 422 business validation | Cần sửa nội dung | “Máy chủ không chấp nhận số lượng hiện tại.” | Mở trường lỗi |
| 401/refresh không thể hoàn tất | Cần đăng nhập lại | “Để đồng bộ, hãy đăng nhập đúng tài khoản.” | Đăng nhập |
| 403 không có quyền | Không có quyền | “Tài khoản này không được phép xem/chỉnh sửa phiếu.” | Quay lại/Xin quyền |

**Giới hạn cam kết:** từ “Sẽ đồng bộ khi có kết nối” phải hiểu là **hệ thống sẽ thử theo điều kiện phù hợp**, không phải bảo đảm đồng bộ lập tức hoặc thành công trong mọi trường hợp. Nếu quy trình có thể bị chặn bởi xung đột, xác thực, quyền hoặc validation, UI nên cung cấp nơi xem **các mục cần chú ý**.

### 4.3. Thẻ phiếu ở màn danh sách

Ví dụ một thẻ:

```text
┌────────────────────────────────────────────────────┐
│ Phiếu KK-2084                         Chờ đồng bộ  │
│ Mã hàng: SP-001 • Số lượng: 12                    │
│ Đã lưu trên thiết bị lúc 09:42                     │
│ Chạm để xem chi tiết                              │
└────────────────────────────────────────────────────┘
```

Với một phiếu khác:

```text
┌────────────────────────────────────────────────────┐
│ Phiếu KK-2079                      Có xung đột     │
│ Mã hàng: SP-002 • Số lượng trên máy: 8            │
│ Có thay đổi mới từ máy chủ                         │
│ [So sánh hai phiên bản]                            │
└────────────────────────────────────────────────────┘
```

Đây là **minh họa bố cục bằng ký tự**, không phải yêu cầu thiết kế pixel cố định. Trên màn nhỏ, font lớn hoặc TalkBack/VoiceOver, nội dung phải xuống dòng và giữ thứ tự đọc hợp lý. Không phụ thuộc chỉ một màu cam/đỏ hoặc biểu tượng đám mây.

### 4.4. Banner cấp danh sách

Ở đầu danh sách có thể hiển thị:

> **Đang ngoại tuyến.** Bạn vẫn xem được các phiếu đã lưu trên thiết bị. Một số thông tin từ máy chủ có thể đã cũ. Có 3 thay đổi đang chờ đồng bộ.

Khi trực tuyến nhưng server lỗi:

> **Chưa lấy được dữ liệu mới.** Danh sách dưới đây là bản lưu từ 08:30. Các phiếu bạn đã nhập vẫn được lưu trên thiết bị.

Số **3** phải tính từ outbox/database **trong account scope hiện tại**, không phải một bộ đếm RAM tăng sau click và không giảm khi worker đã ACK. Nếu hệ thống không có trạng thái network chính xác, tránh khẳng định chắc chắn “không có Internet”; có thể nói **“Chưa kết nối được dịch vụ”** hoặc **“Chưa cập nhật được”**.

### 4.5. Loading không được xóa mất nội dung hợp lệ

Anti-pattern:

```text
User kéo refresh
  -> UI đổi toàn bộ màn hình thành spinner
  -> mất bản danh sách cũ
  -> API timeout
  -> màn hình lỗi trắng, dù DB vẫn còn dữ liệu
```

Thiết kế tốt hơn:

```text
User kéo refresh
  -> giữ danh sách đang có
  -> hiện indicator "Đang kiểm tra dữ liệu mới"
  -> khi API thành công: cập nhật DB rồi render
  -> nếu API thất bại: giữ danh sách cũ + báo "Chưa cập nhật được"
```

Đây là kiểu **stale-while-revalidate ở tầng trải nghiệm ứng dụng**, không có nghĩa tùy tiện bỏ qua các ràng buộc `Cache-Control` hoặc quyền truy cập. Nếu dữ liệu cần xác minh trước khi thực hiện một giao dịch quan trọng, **giữ bản đọc cũ để tham khảo** không đồng nghĩa được cho phép thao tác ghi.

## 5. Pending: thể hiện đúng điều gì đang chờ

Pending cần gắn với **một công việc xác định và một operation ID**. “Pending” chỉ từ việc có một request đang chạy trong màn hình không đủ để phục hồi sau process death.

### 5.1. Phân biệt các biến thể pending

| Biến thể | Điều kiện | Hiển thị | Bấm “Thử lại”? |
|---|---|---|---|
| `LocalSaving` | Chưa commit DB | Đang lưu… | Chờ kết quả/hủy theo policy |
| `QueuedOffline` | DB + outbox đã commit; chưa có mạng | Đã lưu trên máy — Chờ mạng | Thường không cần bấm liên tục |
| `QueuedScheduled` | Có mạng nhưng worker chưa được chạy | Chờ đồng bộ | Có thể cung cấp thử ngay nếu hợp lệ |
| `Sending` | Request đang thực hiện | Đang đồng bộ | Không bắt đầu request trùng |
| `RetryScheduled` | Lỗi tạm, có `nextAttemptAt` | Sẽ thử lại | Cho xem lịch và thử lại có giới hạn |
| `UnknownRemoteOutcome` | Timeout/ACK mất sau khi gửi | Đang xác minh kết quả | Reconcile hoặc retry cùng operation ID |
| `NeedsAuthentication` | Worker thiếu phiên hợp lệ | Cần đăng nhập để đồng bộ | Mở login đúng account |

**Đã lưu trên máy** là thông tin quan trọng nhất khi người dùng chuẩn bị rời màn, mất mạng hoặc đóng app. Không yêu cầu giữ màn mở trong khi worker gửi request, và không hứa tác vụ background sẽ luôn chạy ngay.

### 5.2. Khi nào được cho sửa phiếu đang pending?

Có nhiều lựa chọn hợp lệ:

- **Cho phép sửa tiếp:** mỗi thay đổi có local revision mới và được xếp/ghép trong outbox theo quy tắc nghiệp vụ.
- **Khóa khi đang sending:** chỉ khóa một số trường trong thời gian ngắn để tránh đua revision, nhưng cần UX không gây bế tắc khi mạng chập chờn.
- **Cho sửa với versioning:** giữ phiên bản local mới trong khi thao tác cũ được gửi; khi ACK cũ đến, **không được đánh dấu revision mới đã Synced**.

Ví dụ:

```text
Local revision 5 -> POST operation X (đang gửi)
User tiếp tục sửa -> Local revision 6 -> operation Y queued
Backend ACK operation X / revision 5

Đúng:
    revision 5 đã xác nhận
    revision 6 vẫn PendingSync

Sai:
    toàn bộ phiếu chuyển "Đã đồng bộ" chỉ vì ACK X
```

Màn chi tiết có thể hiện “Đồng bộ lần cuối phiên bản 5; bản sửa mới đang chờ”, hoặc chỉ “Chờ đồng bộ” nếu người dùng không cần thấy revision kỹ thuật. Đừng biến `serverID != null` thành `Synced` vì ID server có thể thuộc phiên bản cũ.

### 5.3. Pending là trạng thái bền vững, không chỉ là spinner

Một spinner tự biến mất khi Activity/scene bị hủy **không đảm bảo** có outbox. Khi mở lại app, repository đọc database:

```text
SELECT form.localID,
       form.localRevision,
       outbox.operationID,
       outbox.state
FROM forms / outbox
WHERE accountScope = currentAccount
```

Kết quả được map thành UI state. Nếu một request đã được gửi nhưng app chết trước khi ghi ACK, outbox có thể vẫn pending: đó là trạng thái bảo toàn dữ liệu, không phải lỗi cần xóa.

### 5.4. Không ẩn pending quá lâu mà không có hành động

Người dùng cần biết tại sao một phiếu chờ:

- **Đang ngoại tuyến / không kết nối được dịch vụ**.
- **Hệ thống chưa cấp thời gian chạy tác vụ nền**.
- **Sẽ thử lại** sau giới hạn/rate limit nếu có lịch cụ thể.
- **Cần đăng nhập lại đúng tài khoản**.
- **Cần giải quyết xung đột / sửa validation**: lúc này đã chuyển từ queued tự động sang needs attention.

Thời gian thử lại chỉ nên hiển thị khi **có lịch chắc chắn trong ứng dụng**, không suy diễn “còn 3 giây sẽ gửi” nếu hệ điều hành có thể trì hoãn worker.

### 5.5. Người dùng đóng màn có làm mất pending không?

Không nếu form và outbox đã **commit bền vững**. Với Android `WorkManager` và iOS `BGTaskScheduler`/background transfer phù hợp, app có thể lên lịch thử đồng bộ khi OS cho phép. Các API này **không bảo đảm** chạy ngay sau khi thoát màn, khi người dùng force-stop/force-quit hoặc trong mọi điều kiện mạng/pin. Khi app mở lại, **đọc outbox** và lập kế hoạch tiếp, thay vì trông vào một coroutine/Task thuộc UI còn sống.

## 6. Stale: hiển thị dữ liệu cũ một cách có điều kiện

Stale thể hiện **trạng thái của bản đọc**. Nó có thể tồn tại trong một ứng dụng offline-first ngay cả khi không có thao tác pending nào. Ngược lại, một phiếu pending không nhất thiết có snapshot máy chủ stale nếu local data mới nhất là bản đang hiển thị.

### 6.1. Các mốc thời gian cần phân biệt

| Mốc | Nguồn | Có nghĩa là gì? |
|---|---|---|
| `lastLocalEditedAt` | Thiết bị | User thay đổi bản local khi nào |
| `lastLocalCommittedAt` | Database | Bản sửa được commit local lúc nào |
| `lastSyncAcknowledgedAt` | Kết quả operation/server theo contract | Khi nào một revision được xác nhận đã sync |
| `lastServerVerifiedAt` | Lần GET/revalidation thành công | Bản đọc server được xác minh khi nào |
| `serverUpdatedAt` | Field response từ backend | Backend nói bản ghi thay đổi khi nào |
| `nextRetryAt` | Scheduler/outbox retry policy | Khi nào worker được **đề nghị** thử lại |

Không đặt một biến chung `lastUpdatedAt` để đại diện cho cả sáu. Một hiển thị **“Cập nhật 09:42”** mơ hồ nếu 09:42 chỉ là lúc nhân viên bấm lưu local, trong khi server snapshot cũ từ 08:30.

### 6.2. Freshness policy theo nghiệp vụ

| Dữ liệu | Có thể hiện stale? | Gợi ý hành động |
|---|---|---|
| Tham chiếu mã hàng không nhạy cảm | Có thể | Hiển thị thời điểm kiểm tra, refresh khi có mạng |
| Phiếu local do chính user chưa sync | Hiển thị bản local + Pending | Không gọi đó là bản server fresh |
| Giá/số lượng tồn tức thời để chốt giao dịch | Tùy rủi ro; có thể phải chặn thao tác | “Cần cập nhật trước khi xác nhận” |
| Tài nguyên bị thay đổi quyền truy cập | Theo policy offline authorization | Không dùng stale để vượt quyền |
| Bản ghi có xung đột chưa giải quyết | Có thể hiện hai bản để so sánh | Không tự coi một bản là bản đã thắng |

Không có ngưỡng **“5 phút luôn là stale”** đúng cho mọi ứng dụng. Một màn theo dõi nhiệt độ kho thời gian thực có policy khác danh sách mô tả hàng hóa hiếm thay đổi. Freshness có thể dựa vào TTL, ETag, server revision, last successful validation và event stream; mỗi cách có giới hạn.

### 6.3. Dùng ETag và conditional request

Một ứng dụng có bản snapshot với ETag:

```http
GET /v1/forms/2084 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
If-None-Match: "form-2084-r7"
```

Nếu backend trả:

```http
HTTP/1.1 304 Not Modified
ETag: "form-2084-r7"
```

Client có thể **xác nhận bản cũ còn tương ứng** nếu đang sở hữu representation hợp lệ và semantics cache/conditional request được đáp ứng. **Không giải mã 304 như một JSON body rỗng rồi xóa phiếu**. Nếu cached representation không còn, cần request đầy đủ không điều kiện hoặc khôi phục hợp lệ khác.

Một server `200` có body/revision mới có thể làm mới snapshot trong database, **nhưng không tự ghi đè bản local đang pending**. Repository cần phân biệt bản gốc, bản local và bản remote khi có sửa chồng lấn.

### 6.4. Stale-while-revalidate trong UI

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Danh sách
    participant DB as Local read model
    participant API as Backend
    U->>UI: Mở danh sách khi mạng chậm
    UI->>DB: Observe forms + lastServerVerifiedAt
    DB-->>UI: Snapshot cũ / Stale
    UI-->>U: Danh sách + nhãn "Có thể đã cũ"
    UI->>API: Revalidate khi có quyền và mạng
    alt Server có dữ liệu mới
        API-->>UI: 200 + revision mới
        UI->>DB: Merge an toàn vào local read model
        DB-->>UI: Snapshot mới + Fresh
    else Không thay đổi
        API-->>UI: 304 + metadata
        UI->>DB: Update verification metadata
        DB-->>UI: Fresh theo policy
    else Mất mạng / 503
        UI-->>U: Giữ snapshot cũ + "Chưa cập nhật được"
    end
```

Sơ đồ đơn giản hóa: trong kiến trúc thật, **repository/network layer** thường là bên nhận HTTP và ghi database, không đặt request trực tiếp trong UI. Nếu app nhận 304 thông qua HTTP stack có cache tự động, API có thể trả reconstructed response theo semantics của stack; cần kiểm tra cách client thực tế biểu diễn.

### 6.5. Không tự so sánh đồng hồ để giải quyết xung đột

`lastLocalEditedAt > serverUpdatedAt` **không chứng minh** local mới hơn về lịch sử chỉnh sửa. Đồng hồ hai thiết bị có thể sai; hai thay đổi có thể chạm các trường khác nhau hoặc cùng trường. Dùng **server version/revision**, ETag/If-Match, base snapshot và quy tắc nghiệp vụ; không “thiết bị có giờ lớn hơn sẽ thắng” khi chưa được backend định nghĩa.

### 6.6. Stale là dữ liệu, không phải một màn hình trống

Nếu DB có dữ liệu cached hợp lệ và chính sách cho phép hiển thị, khi refresh lỗi nên giữ nội dung đó cùng thông báo có thời gian. **Empty** chỉ khi truy vấn/nguồn được xác nhận không có bản ghi thích hợp; **Error** khi không đọc được hoặc không có quyền. Không biến IOException khi đọc local DB thành danh sách rỗng.

## 7. Conflict: có hai phiên bản cần được giải quyết

Xung đột xuất hiện khi **một thao tác ghi không thể được áp dụng an toàn lên trạng thái hiện tại của server**, hoặc hai nhánh chỉnh sửa không có phép hợp nhất đáng tin. Xung đột không phải là một lỗi mạng tạm thời; nó thường cần **thông tin về hai phiên bản và quy tắc nghiệp vụ**.

### 7.1. Khi nào backend nên trả 409 hoặc 412?

| Tình huống | Response thường gặp theo contract | Ý nghĩa |
|---|---|---|
| Gửi `If-Match` với ETag đã cũ | `412 Precondition Failed` | Precondition/version không còn đúng |
| Đụng business invariant, trạng thái không cho thao tác | `409 Conflict` | Operation xung đột với resource/business state |
| Input thiếu hoặc sai theo validation | `422 Unprocessable Content` hoặc mã theo API | Không phải conflict version nhất thiết |
| Không có quyền chỉnh phiếu | `403 Forbidden` | Không dùng nút “Ghi đè” để vượt quyền |
| Token không hợp lệ hoặc thiếu | `401 Unauthorized` | Cần session handling riêng |

**Mã trạng thái phải được đọc theo contract backend**, không suy đoán mọi 409/412 đều có cùng payload. Với sync engine, response kiểu conflict phải đánh dấu operation **NeedsAttention** hoặc chuyển qua merge policy đã được chứng minh, không giữ trong vòng retry liên tục.

### 7.2. Ba bản dữ liệu: base, local và remote

Để quyết định merge, cần biết:

- **Base:** phiên bản chung khi user bắt đầu sửa, chẳng hạn server revision `r7`.
- **Local:** các thay đổi người dùng thực hiện từ base, có thể đã commit trong DB.
- **Remote:** phiên bản hiện tại của server, chẳng hạn `r8`.

```text
Base r7:
    quantity = 10
    note = "Đếm đầu ca"

Local (chỉnh từ r7):
    quantity = 12
    note = "Đếm đầu ca"

Remote r8:
    quantity = 10
    note = "Đã kiểm tra niêm phong"

Nếu contract cho phép merge theo field:
    quantity = 12 (local sửa)
    note = "Đã kiểm tra niêm phong" (remote sửa)

Nhưng nếu Local và Remote cùng sửa quantity:
    Local quantity = 12
    Remote quantity = 9
    -> cần quyết định nghiệp vụ, KHÔNG auto last-write-wins mù quáng
```

Một **three-way merge** có thể tự hợp nhất những trường độc lập, nhưng có thể không đủ với inventory business rule (số lượng âm, trạng thái đã chốt, quyền phê duyệt, đơn hàng liên quan...). Validation cần chạy sau merge, backend vẫn quyết định dữ liệu hợp lệ.

### 7.3. Sơ đồ ETag/If-Match

```mermaid
sequenceDiagram
    participant A as Thiết bị A
    participant B as Thiết bị B
    participant API as Backend
    A->>API: GET form X
    API-->>A: Revision r7, ETag "r7"
    B->>API: GET form X
    API-->>B: Revision r7, ETag "r7"
    A->>API: PATCH X + If-Match "r7"
    API-->>A: 200 + ETag "r8"
    B->>B: Đã lưu local edit từ r7
    B->>API: PATCH X + If-Match "r7"
    API-->>B: 412 Precondition Failed
    B->>API: GET X
    API-->>B: Current revision r8
    B->>B: So sánh Base r7, Local, Remote r8
    B-->>B: Giữ pending local + đánh dấu conflict
```

Nếu người dùng quyết định áp dụng bản hợp nhất, thao tác mới phải dùng **precondition trên revision mới** (`If-Match: "r8"`) và **operation ID mới cho thao tác mới**, theo contract. Không dùng lại operation ID của một payload khác vì có thể vi phạm semantics idempotency của backend.

### 7.4. Màn hình giải quyết xung đột

```text
Phiếu KK-2084 — Cần giải quyết xung đột

                    Bản trên máy        Bản trên máy chủ
Mã hàng:            SP-001              SP-001
Số lượng:           12                  9
Ghi chú:            Đếm lại ca tối      Đã kiểm tra niêm phong

Đã sửa trên máy: 09:42
Phiên bản máy chủ: r8 (thời gian theo server)

[Xem thay đổi] [Giữ bản trên máy] [Dùng bản máy chủ]
                   [Chỉnh sửa bản hợp nhất]

Chú thích: Một số lựa chọn có thể cần xác nhận hoặc bị hạn chế
theo quyền người dùng và quy tắc kiểm kê.
```

**Không nên:** hiển thị một dialog “Conflict” rồi chỉ có nút `OK`; tự động mất bản local khi user chọn Dùng bản máy chủ; hoặc để nút **Giữ bản trên máy** bỏ qua mọi kiểm tra version/authorization.

**Nên:**

1. Giữ nguyên bản local đã commit cho tới khi có quyết định và transaction hoàn tất.
2. Hiển thị **sự khác biệt có ý nghĩa** (trường nào, hai giá trị, nguồn và revision), không yêu cầu user đọc raw JSON.
3. Giải thích hậu quả của việc chọn một phiên bản; với dữ liệu khó khôi phục, cần xác nhận và có lịch sử/audit nếu hệ thống yêu cầu.
4. Cung cấp merge có kiểm soát hoặc yêu cầu người có quyền duyệt.
5. Tạo operation tiếp theo với **base revision mới**; nếu server lại thay đổi, tiếp tục xử lý xung đột, không ép ghi đè.
6. Nếu backend không có endpoint giải quyết conflict, UI phải thể hiện **cần hỗ trợ/quản trị**, không quảng cáo nút merge không thực hiện được.

### 7.5. Các trường hợp không thể auto-merge chỉ bằng text

- Hai nhân viên cùng thay **số lượng tồn kho thực**.
- Một phiếu đã **được duyệt/chốt** trên server nhưng client vẫn muốn sửa.
- Bản ghi bị xóa hoặc chuyển sang tenant khác.
- Quyền sửa bị thu hồi khi thiết bị offline.
- Business invariant như `quantity >= 0` hoặc tổng số lượng theo dòng phải bằng số liệu phiếu.
- Một thao tác tài chính/thanh toán có hậu quả bên ngoài.

Khi không chắc có an toàn không, **giữ local change và đưa vào NeedsAttention** là cách bảo vệ dữ liệu, nhưng phải có UX giúp người dùng giải quyết; không để pending vô hạn và không báo lỗi mơ hồ.

### 7.6. Xung đột không nhất thiết là lỗi toàn màn

Nếu danh sách có 50 phiếu và chỉ 2 phiếu conflict, vẫn có thể hiển thị 48 phiếu bình thường, kèm bộ lọc **“Cần xử lý (2)”**. Tránh phủ một màn error global làm người dùng không thể tiếp tục xem dữ liệu khác. Đồng thời, **đừng ẩn số lượng conflict** trong một badge nhỏ khó thấy: ưu tiên đặt hành động ở cấp bản ghi và dashboard tổng hợp.

## 8. Failure: phân loại, hậu điều kiện và hành động khôi phục

Một mạng di động có thể rớt giữa lúc gửi request; backend có thể trả lỗi validation; database có thể hết dung lượng. Các tình huống cần **hành vi UI khác nhau** vì dữ liệu đã được lưu ở những nơi khác nhau.

### 8.1. Ma trận xử lý lỗi

| Lỗi/response | Dữ liệu local đã commit? | UI chính | Retry tự động? |
|---|---|---|---|
| Local DB write thất bại | **Chưa** cho bản sửa mới | **Chưa lưu được trên máy**; giữ draft | Chỉ retry khi lỗi có thể khắc phục |
| Offline/DNS/connect timeout khi GET | Có thể có snapshot trước | **Chưa cập nhật được**, hiển thị stale nếu phép | Có giới hạn theo mạng |
| HTTP `500/502/503/504` | Pending local không đổi | **Dịch vụ tạm gián đoạn** | Có thể backoff |
| HTTP `429` | Pending local không đổi | **Sẽ thử lại sau** | Theo `Retry-After`/policy |
| HTTP `401` | Local DB có thể còn | **Cần xác minh phiên** | Refresh giới hạn khi hợp lệ |
| HTTP `403` | Local DB có thể còn nhưng quyền bị hạn chế | **Không có quyền** | Không retry vô hạn |
| HTTP `404` cho GET | Có thể có bản cached | **Không tìm thấy** hoặc unavailable theo contract | Không tự retry liên tục |
| HTTP `409`/`412` cho PATCH | Local change còn | **Có xung đột** | Không replay để ghi đè |
| HTTP `422` | Local draft còn | **Cần sửa dữ liệu** và liên kết field errors | Không retry cùng payload |
| JSON response sai schema | Local DB có thể còn | **Dữ liệu máy chủ không hợp lệ** | Không biến thành Empty |
| Task bị cancel do đổi screen | Local DB vẫn giữ nếu đã commit | Thường **không hiển thị lỗi** | Không tự gọi là network error |
| POST timeout sau gửi | Local DB đã commit | **Chưa xác định kết quả máy chủ** | Reconcile/retry cùng ID |
| Attachment cache mất | Original có thể còn | Placeholder + rebuild thumbnail | Có thể tải/tạo lại |
| Ảnh gốc chưa upload bị mất | Dữ liệu quan trọng thiếu | **Cần khôi phục/chụp lại** | Không giả cache miss bình thường |

**Trạng thái lỗi có thể cùng tồn tại với một danh sách usable**. Ví dụ GET refresh lỗi không nên xóa 100 phiếu đã có trong DB.

### 8.2. Lỗi tạm thời và lỗi cần hành động

**Retryable (có điều kiện):** mất kết nối, DNS tạm, server 503, rate limit, lỗi có `Retry-After`, một số timeout. Retry cần **exponential backoff + jitter, giới hạn số lần và cancellation**.

**Requires user decision:** conflict, field validation, cấp quyền, chọn lại ảnh thiếu, xác nhận xóa hoặc sửa phiếu đã chốt.

**Requires session action:** refresh token invalid, user logout hoặc tài khoản không phù hợp để gửi outbox.

**Local storage error:** disk full, database migration failure, file permission/integrity lỗi. Những lỗi này không được tự map thành “không có Internet”; nếu user đã sửa nhiều mà chưa commit, cảnh báo phải có **độ ưu tiên cao**.

### 8.3. Lỗi đồng bộ sau local commit không là lỗi lưu

```text
09:42: DB commit phiếu + outbox thành công
09:43: POST /forms thất bại do không có mạng

Thông điệp SAI:
    "Không lưu được phiếu"

Thông điệp ĐÚNG:
    "Phiếu đã lưu trên thiết bị.
     Chưa đồng bộ được với máy chủ."
```

Khi viết thông điệp, hãy hỏi: **Hậu điều kiện nào đã đạt?** Nếu có một phần thành công thì phải **nêu rõ phần đó** và phần còn chờ. Tránh cả hai thái cực: che lỗi đồng bộ lẫn dọa người dùng rằng dữ liệu đã mất.

### 8.4. Tên lỗi kỹ thuật không thay cho hướng dẫn người dùng

| Tên kỹ thuật | Cách nói tốt hơn | Hành động |
|---|---|---|
| `SocketTimeoutException` | “Chưa kết nối được dịch vụ. Phiếu vẫn lưu trên máy.” | Thử lại |
| `HTTP_412_PRECONDITION` | “Phiếu đã thay đổi ở thiết bị khác.” | So sánh phiên bản |
| `SQLiteFullException` | “Thiết bị gần hết dung lượng. Thay đổi mới chưa được lưu.” | Giải phóng dung lượng rồi lưu lại |
| `401 invalid_grant` | “Phiên đăng nhập đã hết hiệu lực.” | Đăng nhập lại |
| `JSONDecodeError` | “Chưa đọc được dữ liệu mới từ máy chủ.” | Thử cập nhật/liên hệ hỗ trợ |

Thông điệp nên chính xác, ngắn và dễ khắc phục. Không đưa stack trace, raw SQL, bearer token hoặc toàn bộ error body vào UI; với hỗ trợ kỹ thuật có thể dùng **correlation ID không nhạy cảm** và log đã được redacted.

### 8.5. Empty, error và forbidden là những kết quả khác nhau

```text
GET 200 + items: []       -> Empty
GET 200 + invalid JSON    -> InvalidServerData
GET 401                   -> NeedsAuth
GET 403                   -> Forbidden
GET timeout + old DB rows -> Content + Stale + RefreshFailure
Local DB read throws      -> StorageError, KHÔNG phải Empty
```

Một giao diện luôn hiển thị `items: []` khi có bất kỳ lỗi nào sẽ làm người dùng tin rằng “mọi phiếu đã bị xóa”, trong khi chỉ có lỗi đọc.

### 8.6. Không đồng nhất “online” với “API sẵn sàng”

Điện thoại có Wi‑Fi nhưng không truy cập được backend do captive portal, DNS, TLS, proxy, timeout hoặc server lỗi. `ConnectivityManager`/reachability chỉ cung cấp **tín hiệu về kết nối**, không bảo đảm token hợp lệ và API có thể xử lý request. UI nên dựa trên kết quả thực của thao tác và trạng thái repository, không đánh dấu mọi outbox là Synced ngay khi mạng có biểu tượng đầy.

## 9. Retry, idempotency và timeout không rõ kết quả

### 9.1. ACK bị mất không chứng minh server chưa ghi

```text
Client POST /forms
    operationID = X
    payload = {quantity:12}

Server:
    commit form thành công
    gửi 201 + server ID

Mạng:
    response bị mất

Client:
    thấy timeout, KHÔNG biết server đã commit hay chưa
```

**Nếu retry sinh operation ID mới**, backend có thể tạo bản ghi trùng. Thiết kế bền vững:

1. Sinh operation ID **một lần** khi tạo local outbox record.
2. Ghi record và payload vào **cùng transaction** với thay đổi local.
3. Gửi request kèm **idempotency key** hoặc contract chống trùng tương đương.
4. Nếu timeout/ACK mất, **giữ operation ID và payload của cùng thao tác**.
5. Retry sau backoff hoặc query trạng thái operation theo endpoint reconciliation nếu backend hỗ trợ.
6. Chỉ đánh dấu Synced khi backend xác nhận thao tác **với đúng phiên bản/ID**.

**Backend phải thật sự thực thi idempotency**; việc client tự thêm header không đủ. Cần thống nhất phạm vi key (account/tenant, endpoint), thời hạn lưu key, hành vi trả lại response, payload consistency và xử lý replay.

### 9.2. 202 Accepted là chưa chắc hoàn tất

Nếu API trả `202 Accepted` kèm operation status URL:

```text
POST -> 202 Accepted + operationID X
Poll/check X -> processing
Poll/check X -> completed / rejected
```

UI phải ở **Đang xử lý trên máy chủ** hoặc **Chờ xác nhận** cho tới khi completion contract thỏa, không chuyển Synced ngay tại 202. Nếu server trả `201 Created` nhưng còn pipeline xử lý ảnh nền, trạng thái từng tính năng có thể khác nhau: **phiếu được tạo** không đồng nghĩa **mọi attachment đã xử lý xong**.

### 9.3. Retry có kiểm soát

| Điều kiện | Chính sách thường phù hợp |
|---|---|
| GET lỗi mạng | Có thể retry, giữ bản cũ nếu phép |
| POST với idempotency key | Có thể retry cùng operation/payload |
| POST không idempotent | Không retry mù khi outcome không rõ |
| 429 và `Retry-After` | Tôn trọng lịch/giới hạn; không spam |
| 5xx tạm | Backoff theo chính sách |
| 409/412 | Chờ resolve conflict/version |
| 422 | Sửa dữ liệu; không gửi cùng payload vô hạn |
| 401 | Refresh single-flight nếu được phép, tránh vòng lặp |
| 403 | Cần quyền, không coi là lỗi transient |
| Cancel do screen đóng | Thường không tạo lỗi người dùng |

Backoff có thể dùng tăng theo cấp số nhân và jitter; mọi tham số về số lần, trần thời gian và đồng bộ nền phải được điều chỉnh theo backend/mobile constraints. Không hứa chính xác **“sẽ thử lại trong 10 giây”** nếu scheduler của hệ điều hành có thể trì hoãn.

### 9.4. Một operation có thể tồn tại qua nhiều lần mở app

```mermaid
flowchart LR
    UI["UI Save"] --> DB["DB transaction: form + outbox op X"]
    DB --> P["PendingSync persists"]
    P --> W["Background/foreground sync"]
    W --> API["POST op X"]
    API -->|"Confirmed"| DONE["DB: mark exact revision Synced"]
    API -->|"Timeout/5xx"| RETRY["Keep op X + backoff"]
    API -->|"409/412"| CONFLICT["NeedsAttention + versions"]
    API -->|"422"| FIX["NeedsCorrection + field errors"]
    RETRY --> W
    CONFLICT --> UI
    FIX --> UI
```

Những mũi tên là **hợp đồng logic**. Android `WorkManager` và iOS `BGTaskScheduler` có thể đóng vai trò scheduler nhưng không bảo đảm chạy mãi hay luôn kết thúc khi app bị force-stop. Dữ liệu và trạng thái phục hồi phải được lưu trong database, không phụ thuộc lifecycle của một màn hình.

## 10. Android: lưu form + outbox trong một Room transaction

Để UI báo đúng, trước hết tầng dữ liệu cần **bằng chứng bền vững** về việc đã commit. Trên Android, **Room** là một lựa chọn cho SQLite; **ViewModel/StateFlow** biểu diễn kết quả cho Compose hoặc Android Views. Ví dụ sau chỉ tập trung một phiếu mới và một operation tạo phiếu, không phải schema production hoàn chỉnh.

### 10.1. Entities: revision và operation phải có ID riêng

```kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "inventory_forms",
    indices = [Index(value = ["accountScope", "updatedAtMillis"])]
)
data class InventoryFormRow(
    @PrimaryKey val localID: String,
    val accountScope: String,
    val itemCode: String,
    val quantity: Int,
    val localRevision: Long,
    val acknowledgedRevision: Long,
    val syncState: String,  // QUEUED/SENDING/SYNCED/CONFLICT/...
    val serverID: String? = null,
    val baseServerRevision: String? = null,
    val lastServerVerifiedAt: Long? = null,
    val updatedAtMillis: Long
)

@Entity(
    tableName = "outbox_operations",
    foreignKeys = [
        ForeignKey(
            entity = InventoryFormRow::class,
            parentColumns = ["localID"],
            childColumns = ["formLocalID"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [
        Index("formLocalID"),
        Index(value = ["accountScope", "state"])
    ]
)
data class OutboxRow(
    @PrimaryKey val operationID: String,
    val accountScope: String,
    val formLocalID: String,
    val targetLocalRevision: Long,
    val operationType: String,
    val payloadJSON: String,
    val state: String,      // QUEUED/SENDING/NEEDS_ATTENTION
    val attemptCount: Int = 0,
    val nextAttemptAt: Long? = null
)
```

Điểm cần chú ý:

- `localID`: identity của phiếu trên thiết bị, không đổi khi server cấp ID khác.
- `operationID`: identity của **một hành động ghi cụ thể**; giữ ổn định qua retry cùng payload.
- `localRevision`: revision local hiện tại, tăng khi nội dung thay đổi.
- `acknowledgedRevision`: revision local gần nhất mà server đã xác nhận; không tự tăng khi request bắt đầu.
- `baseServerRevision`: revision server mà thay đổi local được xây dựng từ đó, dùng khi gửi precondition.
- `accountScope`: tránh worker gửi operation của tài khoản A bằng token của B.
- `lastServerVerifiedAt`: mốc freshness **của snapshot server**, không dùng làm chứng cứ local write.

Các string status trong ví dụ nhằm dễ đọc schema. Sản phẩm nên dùng **typed mapping, schema migrations, constraints và validation**; đừng để bất kỳ chuỗi không xác định nào tự được map thành `SYNCED`. `payloadJSON` phải có schema/version rõ và không được chứa bearer token.

### 10.2. Một transaction cho form và outbox

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Dao
abstract class InventoryDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    abstract suspend fun insertForm(form: InventoryFormRow)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    abstract suspend fun insertOutbox(operation: OutboxRow)

    @Query(
        "SELECT * FROM inventory_forms " +
        "WHERE accountScope = :accountScope " +
        "ORDER BY updatedAtMillis DESC"
    )
    abstract fun observeForms(
        accountScope: String
    ): Flow<List<InventoryFormRow>>

    @Query(
        "SELECT * FROM outbox_operations " +
        "WHERE accountScope = :accountScope " +
        "AND state IN ('QUEUED', 'SENDING')"
    )
    abstract fun observePending(
        accountScope: String
    ): Flow<List<OutboxRow>>

    @Transaction
    open suspend fun createOffline(
        form: InventoryFormRow,
        operation: OutboxRow
    ) {
        require(form.accountScope == operation.accountScope)
        require(form.localID == operation.formLocalID)
        require(form.localRevision == operation.targetLocalRevision)
        require(form.quantity > 0)
        insertForm(form)
        insertOutbox(operation)
    }
}
```

`@Transaction` giúp **insert form và insert outbox cùng commit/rollback** theo Room/SQLite. Chỉ sau khi `createOffline()` return thành công, use case mới được báo `SavedLocally`. Nếu insert outbox lỗi vì trùng operation ID, form cũng rollback; **không phát event thành công**.

**Giới hạn:** code xử lý thao tác **tạo mới** bằng `INSERT`. Với update, cần transaction tăng local revision, ghi snapshot/payload và outbox nhất quán; không dùng `REPLACE` mù vì có thể tác động tới foreign keys và semantics của các row khác. Khi đồng bộ ACK, worker phải cập nhật `acknowledgedRevision` và outbox **trong transaction**, kiểm tra ACK thuộc đúng revision.

### 10.3. Mapping sang trạng thái UI có kiểu

```kotlin
sealed interface SyncIndicator {
    data object Synced : SyncIndicator
    data object Pending : SyncIndicator
    data object Sending : SyncIndicator
    data object Conflict : SyncIndicator
    data object NeedsCorrection : SyncIndicator
    data object NeedsLogin : SyncIndicator
}

sealed interface ReadFreshness {
    data object NeverVerified : ReadFreshness
    data class Fresh(val verifiedAtMillis: Long) : ReadFreshness
    data class Stale(val verifiedAtMillis: Long) : ReadFreshness
}

data class InventoryCardUi(
    val localID: String,
    val itemCode: String,
    val quantity: Int,
    val sync: SyncIndicator,
    val freshness: ReadFreshness
)

fun InventoryFormRow.toCardUi(
    nowMillis: Long,
    staleAfterMillis: Long
): InventoryCardUi {
    val sync = when (syncState) {
        "SYNCED" ->
            if (acknowledgedRevision == localRevision)
                SyncIndicator.Synced
            else
                SyncIndicator.Pending
        "SENDING" -> SyncIndicator.Sending
        "CONFLICT" -> SyncIndicator.Conflict
        "NEEDS_CORRECTION" -> SyncIndicator.NeedsCorrection
        "NEEDS_LOGIN" -> SyncIndicator.NeedsLogin
        else -> SyncIndicator.Pending
    }

    val freshness = lastServerVerifiedAt?.let { verified ->
        if (verified <= nowMillis &&
            nowMillis - verified <= staleAfterMillis
        ) {
            ReadFreshness.Fresh(verified)
        } else {
            ReadFreshness.Stale(verified)
        }
    } ?: ReadFreshness.NeverVerified

    return InventoryCardUi(
        localID = localID,
        itemCode = itemCode,
        quantity = quantity,
        sync = sync,
        freshness = freshness
    )
}
```

**Chính sách freshness trong đoạn code là ví dụ, không phải chuẩn cố định**. `staleAfterMillis` phải lớn hơn hoặc bằng 0 và được chọn theo dữ liệu/contract. Nếu đồng hồ bị chỉnh ngược, đoạn này chọn `Stale` an toàn hơn, nhưng không thay HTTP `Age`/ETag semantics. Một phiếu **chưa từng được xác minh trên server** có `NeverVerified`, không nên dán nhãn “Server stale” lên bản local mới.

### 10.4. Không dùng một status string làm nguồn chân lý duy nhất

Một khi đã có `localRevision`, `acknowledgedRevision` và outbox, có thể kiểm tra **bất biến**:

```text
If localRevision > acknowledgedRevision:
    không hiện "Synced" cho bản đang hiển thị

If outbox has queued operation for targetLocalRevision:
    phải có lộ trình gửi/recover

If syncState == SYNCED:
    phải có ACK/reconciliation đúng operation hoặc revision

If accountScope != activeAccount:
    không hiển thị protected row
```

Với code production, nên derive sync indicator từ **trạng thái outbox + ACK metadata nhất quán**, thay vì để nhiều properties có thể mâu thuẫn mà không có validation. `syncState` trong ví dụ là một read-model thuận tiện; database migrations/recovery cần kiểm tra và sửa những hàng cũ không hợp lệ.

### 10.5. Repository: lưu local trước, rồi schedule sync

```kotlin
import java.util.UUID

data class NewInventoryInput(
    val itemCode: String,
    val quantity: Int
)

class InventoryWriteRepository(
    private val dao: InventoryDao,
    private val syncScheduler: SyncScheduler
) {
    suspend fun create(
        accountScope: String,
        input: NewInventoryInput,
        nowMillis: Long
    ): String {
        require(accountScope.isNotBlank())
        require(input.itemCode.isNotBlank())
        require(input.quantity > 0)

        val localID = UUID.randomUUID().toString()
        val operationID = UUID.randomUUID().toString()

        val form = InventoryFormRow(
            localID = localID,
            accountScope = accountScope,
            itemCode = input.itemCode,
            quantity = input.quantity,
            localRevision = 1L,
            acknowledgedRevision = 0L,
            syncState = "QUEUED",
            updatedAtMillis = nowMillis
        )
        val payload = buildCreatePayload(input) // Hàm do app định nghĩa.
        val operation = OutboxRow(
            operationID = operationID,
            accountScope = accountScope,
            formLocalID = localID,
            targetLocalRevision = 1L,
            operationType = "CREATE",
            payloadJSON = payload,
            state = "QUEUED"
        )

        dao.createOffline(form, operation)
        // DB đã commit. Lên lịch là bước riêng và có thể lỗi.
        runCatching { syncScheduler.requestSync() }
        return localID
    }
}

interface SyncScheduler {
    suspend fun requestSync()
}
```

`buildCreatePayload` là **hàm phụ thuộc contract API** chưa khai báo trong ví dụ; khi áp dụng phải có JSON serialization rõ, schema version và kiểm thử payload, không nối chuỗi JSON bằng input tùy ý. `syncScheduler` chỉ lên lịch: **không chứng minh operation đã gửi xong**.

Một điểm quan trọng: `runCatching` ở trên nhằm cho thấy **lên lịch không đảo ngược commit local đã hoàn tất**. Trong production, không nên nuốt **`CancellationException`** hoặc bỏ qua scheduler failure vĩnh viễn. Hãy lưu/ghi nhận lỗi enqueue không nhạy cảm, khôi phục lịch từ outbox khi app chạy lại và lan truyền cancellation đúng. Có thể dùng `try/catch` bắt những lỗi scheduler cụ thể thay cho `runCatching`.

### 10.6. ACK chỉ được xác nhận đúng target revision

Khi server ACK operation X nhắm revision 5 nhưng local đã lên revision 6, một transaction có thể:

```text
BEGIN TRANSACTION
    xác minh operation X thuộc đúng account/form/payload
    ghi serverID/serverRevision mới theo contract
    tăng acknowledgedRevision tối đa tới 5 (khi hợp lệ)
    đánh dấu operation X completed / remove khỏi pending
    nếu localRevision=6 > acknowledgedRevision=5:
        giữ biểu thị Pending cho revision 6
    else:
        Synced
COMMIT
```

Đây là mô hình logic: với thao tác cùng một phiếu có **phụ thuộc thứ tự**, worker cần gửi theo sequence và server revision phù hợp, không thể chỉ lấy `max(ackRevision)` khi ACK đến ngược thứ tự mà bỏ qua conflict. Chọn transaction và ordering dựa vào API contract.

## 11. Android: ViewModel, Flow và Compose hiển thị nhiều nhánh

Trên Android, **UI nên quan sát dữ liệu local**; API/sync service cập nhật database và ViewModel chuyển dữ liệu thành screen state. Việc Activity bị tạo lại do cấu hình không nên tự gửi lại POST.

### 11.1. Screen state có Content kèm metadata

```kotlin
sealed interface InventoryScreenState {
    data object LoadingLocal : InventoryScreenState
    data class Content(
        val cards: List<InventoryCardUi>,
        val refreshErrorMessage: String? = null,
        val isRefreshing: Boolean = false
    ) : InventoryScreenState
    data class LocalStorageFailure(
        val message: String
    ) : InventoryScreenState
}
```

`Content` không loại trừ `refreshErrorMessage`: màn có thể **hiển thị danh sách từ local DB và thông báo lỗi refresh nhẹ**. Khi không có bản local nào, UI quyết định `Empty` hay `Unavailable` dựa vào query/permission/result thực; đừng biến IOException thành `cards=[]`.

### 11.2. Compose card: sync badge và freshness độc lập

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

private fun SyncIndicator.label(): String = when (this) {
    SyncIndicator.Synced -> "Đã đồng bộ"
    SyncIndicator.Pending -> "Chờ đồng bộ"
    SyncIndicator.Sending -> "Đang đồng bộ"
    SyncIndicator.Conflict -> "Có xung đột"
    SyncIndicator.NeedsCorrection -> "Cần sửa dữ liệu"
    SyncIndicator.NeedsLogin -> "Cần đăng nhập"
}

@Composable
fun InventoryFormCard(
    form: InventoryCardUi,
    onOpen: () -> Unit,
    onResolveConflict: () -> Unit
) {
    val statusText = form.sync.label()
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier
                .padding(16.dp)
                .semantics {
                    contentDescription =
                        "Phiếu " + form.localID +
                        ", mã hàng " + form.itemCode +
                        ", số lượng " + form.quantity +
                        ", " + statusText
                },
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Text("Mã hàng: " + form.itemCode)
            Text("Số lượng: " + form.quantity)
            Text(statusText)

            if (form.freshness is ReadFreshness.Stale) {
                Text("Thông tin máy chủ có thể đã cũ")
            }

            Row {
                Button(onClick = onOpen) {
                    Text("Xem phiếu")
                }
                if (form.sync == SyncIndicator.Conflict) {
                    Button(onClick = onResolveConflict) {
                        Text("So sánh phiên bản")
                    }
                }
            }
        }
    }
}
```

**Giới hạn snippet:** đây là component biểu đạt trạng thái, chưa có Material theme, navigation, resource localization, dynamic TalkBack announcements hay responsive layout cho hai nút. Với màn thật, hãy dùng **`stringResource`** thay chuỗi hard-code, tránh dùng local ID kỹ thuật trong accessibility description nếu user không hiểu; có thể dùng mã phiếu thân thiện. `Row` chứa hai nút có thể tràn trên màn nhỏ/font lớn—dùng responsive `FlowRow` hoặc xếp dọc theo kích thước. Dòng `semantics.contentDescription` ở container cần test TalkBack để không che semantics riêng của các nút; cân nhắc `mergeDescendants` và role cho card theo hành vi thực.

### 11.3. Observe lifecycle-aware

Trong Activity/Compose, ViewModel có thể cung cấp `StateFlow<InventoryScreenState>`, còn composable dùng `collectAsStateWithLifecycle()` từ lifecycle compose integration ở phiên bản thư viện phù hợp:

```kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue

@Composable
fun InventoryListRoute(
    viewModel: InventoryListViewModel,
    onOpenForm: (String) -> Unit,
    onResolve: (String) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    when (val current = state) {
        InventoryScreenState.LoadingLocal -> {
            Text("Đang mở dữ liệu trên thiết bị…")
        }
        is InventoryScreenState.LocalStorageFailure -> {
            Text(current.message)
        }
        is InventoryScreenState.Content -> {
            Column {
                if (current.isRefreshing) {
                    Text("Đang kiểm tra dữ liệu mới…")
                }
                current.refreshErrorMessage?.let { Text(it) }
                for (form in current.cards) {
                    InventoryFormCard(
                        form = form,
                        onOpen = { onOpenForm(form.localID) },
                        onResolveConflict = {
                            onResolve(form.localID)
                        }
                    )
                }
            }
        }
    }
}
```

`InventoryListViewModel` là **interface/view model do dự án định nghĩa**, chưa được triển khai trong snippet. Danh sách dài nên dùng **`LazyColumn` với stable keys**, không `Column` sinh tất cả items như code rút gọn. ViewModel phải lấy data từ đúng **account-scoped repository**, refresh intent riêng, cancellation/generation và errors có kiểu. Không gọi `POST` bên trong vòng lặp composables khi UI render lại.

### 11.4. ViewModel không nên coi lỗi GET là lỗi của dữ liệu local

Một kiến trúc dễ kiểm thử tách:

```text
InventoryRepository.observeForms(account)
    -> Flow<List<InventoryFormRow>>

InventoryRepository.refreshFromServer(account)
    -> success / typed FetchFailure
    -> cập nhật DB qua merge policy nếu thành công

InventoryListViewModel
    -> combine local rows + refresh metadata
    -> Content(cards, isRefreshing, refreshError)
```

Ví dụ Kotlin dùng một owner của việc refresh:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

interface RemoteFormsRefresher {
    suspend fun refresh(accountScope: String)
}

class InventoryRefreshViewModel(
    private val accountScope: String,
    private val refresher: RemoteFormsRefresher
) : ViewModel() {
    private val _isRefreshing = MutableStateFlow(false)
    val isRefreshing: StateFlow<Boolean> = _isRefreshing

    private val _refreshMessage = MutableStateFlow<String?>(null)
    val refreshMessage: StateFlow<String?> = _refreshMessage

    private var refreshJob: Job? = null
    private var refreshGeneration = 0L

    fun refresh() {
        refreshJob?.cancel()
        val generation = ++refreshGeneration
        refreshJob = viewModelScope.launch {
            _isRefreshing.value = true
            _refreshMessage.value = null
            try {
                refresher.refresh(accountScope)
                if (generation == refreshGeneration) {
                    _refreshMessage.value = null
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                if (generation == refreshGeneration) {
                    _refreshMessage.value =
                        "Chưa cập nhật được. Dữ liệu đã lưu vẫn còn."
                }
            } finally {
                if (generation == refreshGeneration) {
                    _isRefreshing.value = false
                }
            }
        }
    }
}
```

**Lưu ý:** ví dụ chỉ quản lý refresh metadata; không trực tiếp chứa `Content` rows. Cần kết hợp `observeForms(accountScope)` ở tầng trình bày, và ánh xạ lỗi có kiểu (401/403/409/StorageError...) thay vì một câu cho mọi exception. **Không swallow cancellation**: `CancellationException` phải lan truyền. Khi đổi account, không chỉ thay string trong cùng ViewModel mà phải đổi repository/session owner, hủy job và chặn response cũ bằng session generation. `viewModelScope` phù hợp cho **yêu cầu tải hiển thị trong vòng đời màn**, không thay durable outbox worker cho thao tác lưu nghiệp vụ.

### 11.5. Đồng bộ theo WorkManager không phải spinner có hạn chót

Trên Android, WorkManager có thể lên lịch đồng bộ cần được khôi phục và chạy theo constraints phù hợp. Worker:

1. Đọc pending operations từ Room trong **đúng account scope**.
2. Kiểm tra session/credential hợp lệ và trạng thái token.
3. Claim operation có **lease** và request ID để chống gửi trùng cùng lúc.
4. Gửi HTTP cùng operation ID/payload, tôn trọng backoff/rate limits.
5. Xử lý ACK, timeout, conflict, validation, logout race.
6. Ghi trạng thái vào DB để Flow/UI tự cập nhật.

**Không có cam kết** một worker sẽ chạy ngay khi điện thoại vừa có sóng hoặc đang force-stop. UI hiển thị **“Chờ đồng bộ”** nếu DB chưa có ACK, không hiển thị phần trăm progress giả khi backend không cung cấp số liệu.

## 12. iOS: SwiftUI thể hiện trạng thái mà không gắn sync vào body

Trên iOS, SwiftUI view mô tả giao diện từ state. Trạng thái **local persistence và sync** nên do repository/model layer cung cấp, chẳng hạn qua **SwiftData/Core Data/SQLite** và một model quan sát được. `@State` là trạng thái giao diện ngắn hạn, không phải nơi duy nhất lưu form đã commit.

### 12.1. Kiểu dữ liệu hiển thị trong Swift

```swift
import Foundation

enum FormSyncStatus: Equatable {
    case pending
    case sending
    case synced
    case conflict
    case needsCorrection
    case needsLogin
}

enum RemoteFreshness: Equatable {
    case neverVerified
    case fresh(verifiedAt: Date)
    case stale(verifiedAt: Date)
}

struct FormCardState: Identifiable, Equatable {
    let id: UUID
    let displayNumber: String
    let itemCode: String
    let quantity: Int
    let sync: FormSyncStatus
    let freshness: RemoteFreshness
}
```

**Lưu ý kiểu:** `FormSyncStatus` chỉ là trạng thái hiển thị đã được **derive sau khi kiểm tra repository**, không phải biến tùy ý để màn hình gán `.synced`. Với UI nhiều tài khoản, source của `FormCardState` phải được lọc theo đúng account/tenant và auth policy.

### 12.2. Hàm thuần chuyển trạng thái thành nhãn

```swift
func label(for status: FormSyncStatus) -> String {
    switch status {
    case .pending:
        return "Chờ đồng bộ"
    case .sending:
        return "Đang đồng bộ"
    case .synced:
        return "Đã đồng bộ"
    case .conflict:
        return "Có xung đột"
    case .needsCorrection:
        return "Cần sửa dữ liệu"
    case .needsLogin:
        return "Cần đăng nhập"
    }
}

func isStale(_ freshness: RemoteFreshness) -> Bool {
    if case .stale = freshness { return true }
    return false
}
```

Hàm thuần giúp unit test kiểm tra nhãn, không phụ thuộc HTTP/Keychain. Trong production, nội dung cần được đưa vào **String Catalog/Localizable.strings** và dùng mã message thay string nếu ứng dụng đa ngôn ngữ; không gửi error nguyên văn từ backend.

### 12.3. SwiftUI card hiển thị pending và stale cùng lúc

```swift
import SwiftUI

struct InventoryFormRowView: View {
    let form: FormCardState
    let onOpen: () -> Void
    let onResolveConflict: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Phiếu " + form.displayNumber)
                .font(.headline)

            Text("Mã hàng: " + form.itemCode)
            Text("Số lượng: " + String(form.quantity))

            Text(label(for: form.sync))
                .font(.subheadline)
                .accessibilityAddTraits(.updatesFrequently)

            if isStale(form.freshness) {
                Text("Thông tin máy chủ có thể đã cũ")
                    .font(.footnote)
            }

            Button("Xem chi tiết", action: onOpen)

            if form.sync == .conflict {
                Button(
                    "So sánh phiên bản",
                    action: onResolveConflict
                )
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
    }
}
```

Đây là **view component**, không chứa network side effects và không tự đọc Keychain/DB trong `body`. Không bắt đầu login hoặc POST từ `body`. Khi dùng `List`/navigation, giữ IDs ổn định và cho view model/repository cập nhật state sau commit.

`.updatesFrequently` là accessibility trait có thể hữu ích cho một số nội dung động nhưng **không tự thông báo** mỗi thay đổi và có thể gây nhiều lời đọc không cần thiết nếu trạng thái cập nhật liên tục. Sản phẩm phải kiểm thử VoiceOver; thường nên **announce các chuyển trạng thái quan trọng có chọn lọc** như “Đã lưu trên máy” hoặc “Có xung đột” thay vì announce spinner mỗi giây.

### 12.4. State hoisting và màn danh sách

Một `@MainActor` model/presenter có thể quan sát data store và công bố **`@Published var cards`**, **`isRefreshing`** và **`refreshError`**. SwiftUI nhận qua `@StateObject`/`@ObservedObject` theo owner, hoặc Observation trên deployment target hỗ trợ. Logic:

```text
Local store publishes rows
    -> map to FormCardState[]
    -> SwiftUI List renders

Refresh intent:
    -> session-aware API request in repository
    -> if success: safe merge into local store
    -> if failure: keep cards, show refreshError
```

Nếu muốn xem mã riêng cho state model:

```swift
import Foundation
import Combine

@MainActor
final class InventoryListStateModel: ObservableObject {
    @Published private(set) var cards: [FormCardState] = []
    @Published private(set) var isRefreshing = false
    @Published private(set) var refreshError: String?

    func acceptLocalSnapshot(_ snapshot: [FormCardState]) {
        cards = snapshot
    }

    func refreshStarted() {
        isRefreshing = true
        refreshError = nil
    }

    func refreshSucceeded() {
        isRefreshing = false
        refreshError = nil
    }

    func refreshFailed() {
        isRefreshing = false
        refreshError =
            "Chưa cập nhật được. Phiếu đã lưu vẫn còn trên thiết bị."
    }
}
```

Ví dụ chỉ là **presentation model**. Tầng repository/service phải gọi các hàm sau khi có kết quả thật, không dùng `refreshSucceeded()` để đánh dấu sync ACK cho thao tác ghi. Trong ứng dụng thật, cần gắn **generation/cancellation** để response A đến sau B không được xóa lỗi hoặc ghi đè nội dung mới; kết nối DB observation/async tasks theo owner phù hợp và release khi không cần.

### 12.5. SwiftUI không bảo đảm đồng bộ xong khi view biến mất

`onDisappear`, scene phase, `Task` trong view và cả `deinit` không luôn được gọi hoặc hoàn tất trước khi app bị kill. Với offline-first:

- Ghi form + outbox trước khi UI báo SavedLocally.
- Nếu sync thuộc công việc bền vững, dùng cơ chế scheduling/background transfer phù hợp chứ không gắn với lifetime của card.
- Khi mở lại, đọc database/outbox và khôi phục pending.
- `BGTaskScheduler` và các hệ thống background iOS không bảo đảm thời điểm chính xác, đặc biệt sau force-quit.
- Nếu worker cần xác thực tương tác mới, nó không thể tự mở browser login tùy tiện ở background; đánh dấu NeedsLogin và thông báo khi app foreground.

### 12.6. SwiftData/Core Data và transaction

SwiftData `ModelContext` và Core Data `NSManagedObjectContext` có semantics/lifecycle riêng. Khi lưu phiếu và outbox:

```text
Begin unit of work
    validate form
    create/update form record
    insert outbox operation with stable ID
    commit/save same store transaction
If commit succeeds:
    UI state SavedLocally
If commit fails:
    rollback/recover
    UI state LocalSaveFailed, retain editor draft
```

Không mặc định **DB + file ảnh** cùng atomic nếu ảnh gốc được ghi ở nơi khác. Cần staging, file metadata, reconciliation và không xóa ảnh chưa upload như một thumbnail cache. Tương tự, một `save()` hoàn tất không có nghĩa network sync đã thành công.

## 13. Session, quyền truy cập và chuyển tài khoản

Offline-first không đồng nghĩa **mọi bản dữ liệu trên thiết bị luôn được phép xem**. Ứng dụng có thể hoạt động khi không có mạng, nhưng quyền đọc dữ liệu nhạy cảm offline phải được thiết kế theo chính sách của tổ chức.

### 13.1. Một phiếu pending thuộc đúng tài khoản đã tạo

Mô hình outbox nên chứa:

```text
OutboxOperation:
    operationID
    accountScope = issuer + subject + tenant hoặc ID nội bộ tin cậy
    formLocalID
    targetRevision
    payload
    state
    createdAt
    nextAttemptAt?
```

Khi user A đăng xuất và B đăng nhập:

- Worker không được dùng access token B để gửi outbox thuộc A.
- UI không được hiển thị danh sách/thumbnail của A trong màn của B.
- Callback HTTP request A đến muộn không được ghi vào DB/cache/phiên của B.
- Có thể **giữ outbox A được mã hóa/tách scope** theo retention policy để user A xử lý sau, hoặc yêu cầu user xác nhận về dữ liệu chưa sync trước logout.
- Không xóa outbox A âm thầm để giải phóng dung lượng và báo “đã đăng xuất thành công” mà không thông tin về công việc chưa gửi.

### 13.2. Session hết hạn và dữ liệu local

Một access token hết hạn **không xóa** local form đã commit. Nhưng nó có thể khiến app:

- Không thể gọi API cho tới khi refresh token hợp lệ hoặc user đăng nhập lại.
- Không được phép hiển thị dữ liệu protected offline quá thời hạn policy.
- Phải khóa/tách scope dữ liệu khi user đổi account hoặc quyền bị thu hồi đã được biết.
- Giữ `PendingSync` cho dữ liệu không thể gửi, thay vì chuyển thành `Synced` giả hoặc xóa local operations.

UI nên nói **“Cần đăng nhập lại để đồng bộ”**, không nói **“Phiếu chưa được lưu”** khi database vẫn đang có nội dung.

### 13.3. Phân biệt 401 và 403

- `401`: có thể khởi động refresh session **một lần** theo IdP/Backend policy; nếu không thể, NeedsLogin.
- `403`: quyền truy cập/tác vụ bị từ chối; **không retry/refresh vô hạn**.
- `404`: backend có thể không cho biết tài nguyên tồn tại, theo security policy; không mở cached protected data chỉ vì trước đó đã từng nhìn thấy.
- `409/412`: conflict, không dùng đổi tài khoản để lách precondition hoặc ghi đè.

Access token không được đưa vào outbox payload, navigation route, logs hoặc error message. Outbox lưu **operation nghiệp vụ**, còn session manager cung cấp token phù hợp ngay lúc gửi theo đúng account.

### 13.4. Stale data sau logout

Đừng dùng quy tắc **“snapshot vẫn fresh trong 5 phút”** để hiện thông tin công ty A cho công ty B. Trước khi chọn dữ liệu để render, repository cần thực thi **account filter, authorization gate và retention/offline access policy**; khi phiên được chuyển, generation thay đổi để kết quả cũ không quay lại UI.

### 13.5. Dữ liệu tải lại vẫn có thể nhạy cảm

Không nên đặt tất cả ảnh có thể tải lại vào disk cache dùng chung rồi coi chúng là public. Với ảnh có thông tin khách hàng:

- Cache key gắn account/tenant và revision.
- Cache HTTP tuân thủ `Cache-Control`/authorization contract.
- Khi logout/đổi account, purge hoặc cô lập cache protected.
- Không ghi signed URL/bearer token vào filename hay telemetry.
- Không để thông báo trạng thái ở màn hình khóa chứa dữ liệu nhạy cảm ngoài policy.

## 14. Vòng đời ứng dụng, background và nhiều màn hình

Một ứng dụng di động có thể bị kill bất kỳ lúc nào, mất mạng khi đổi scene, được mở bằng deep link hoặc có hai màn hình cùng một phiếu. UI trạng thái phải **dựng lại được từ persistence**, không phải ký ức của một screen instance.

### 14.1. Phân tích từng sự kiện vòng đời

| Sự kiện | Điều có thể mất | Điều cần giữ | UI khi mở lại |
|---|---|---|---|
| Android Activity recreation | View instance, focus ngắn hạn | DB + outbox + saved UI state hợp lý | Khôi phục pending từ Room |
| iOS scene bị hủy | View tree/task của scene | Persistent records và operation IDs | Đọc lại SwiftData/Core Data |
| Process death | RAM cache, coroutine/task | DB commit, file bền vững, outbox | Reconcile trạng thái Sending |
| App force-stop/force-quit | Scheduler có thể không chạy | Dữ liệu đã commit | Không hứa đã sync nền |
| Không có mạng | Request/refresh bị lỗi | Local form và outbox | Pending + nội dung usable |
| User bấm Back sau local commit | View đóng | Công việc local | List hiển thị badge pending |
| User đổi tài khoản | Session và cache owner thay | Data scope theo policy | B không thấy A |
| Hai cửa sổ cùng edit | UI instance độc lập | Revision và conflict rules | Không lost update âm thầm |

### 14.2. “Đã lưu bản nháp” khác “đã lưu phiếu hoàn chỉnh”

Nếu người dùng gõ thêm ba ký tự nhưng autosave chưa chạy:

```text
DB contains:
    title = "Kiểm kho A"

Editor RAM contains:
    title = "Kiểm kho A - ca tối"

UI không nên ghi:
    "Mọi thay đổi đã được lưu"
```

Một sản phẩm có thể dùng `DraftDirty` và `SavingDraft` riêng, cập nhật `DraftSavedLocally` khi autosave commit. Khi người dùng cố rời màn, nếu local save failed, UI cần thông báo đúng rủi ro và lựa chọn retry/giữ màn theo UX. Không chỉ dựa vào Android `onDestroy` hoặc SwiftUI `onDisappear` để lưu: các callback không luôn được chạy trước process death.

### 14.3. Navigation/deep link và pending state

Nếu app được mở từ link phiếu khi chưa đăng nhập:

1. Giữ pending route **tối thiểu**, không chứa token.
2. Kiểm tra session và account scope.
3. Sau login, xác minh user có quyền đọc tài nguyên.
4. Chọn local snapshot/pending change và server fetch theo policy.
5. Render stale/pending/conflict với **đúng account**; nếu 403, không tự hiển thị cached protected data trái chính sách.

Một deep link **không phải authorization**. Nếu link chứa form ID, không dùng ID đó như bằng chứng được phép xem dữ liệu local hoặc remote.

### 14.4. Đổi filter và response đến muộn

```text
T0: filter = Pending, GET request A
T1: user chuyển filter = Conflicts
T2: GET request B
T3: B trả dữ liệu Conflicts, UI render B
T4: A trả dữ liệu Pending đến muộn
```

Đúng: response A không được thay danh sách/filter B. Dùng request generation, query key và cancellation. Với database shared, repository cần **lưu data gắn query/account/revision đúng**, không phải “bỏ qua mọi response cũ” nếu nó chứa một cập nhật có thể hợp lệ cho cache khác; việc quyết định apply phải theo contract và version. **UI state của filter B** tuyệt đối không bị ghi đè bằng kết quả A.

### 14.5. Một phiếu mở ở hai nơi

Ví dụ iPad hai scene hoặc Android multiwindow:

- Cả hai đọc cùng committed local row (nếu cùng account và policy cho phép).
- Mỗi editor có unsaved draft riêng, **không** dùng một biến global `currentDraft`.
- Khi editor 1 commit revision 8, editor 2 đang dựa trên revision 7 cần phát hiện stale base/optimistic concurrency tại DB hoặc use case.
- Không lấy **revision local mới hơn về timestamp** làm bằng chứng editor 2 phải tự bị ghi đè.
- UI có thể báo “Phiếu đã được chỉnh sửa ở một cửa sổ khác. Xem lại trước khi lưu.”

Nếu ứng dụng đa nền tảng, các quy tắc **localID/revision/outbox/ACK/conflict** là domain contract có thể chia sẻ, nhưng lifecycle và UI frameworks vẫn cần adapter riêng.

## 15. Khả năng tiếp cận và giao tiếp trạng thái

Các nhãn pending/stale/conflict/failure thường được biểu diễn bằng màu và icon. Người dùng dùng **VoiceOver, TalkBack**, font lớn hoặc màn hình có độ tương phản thấp phải đọc được điều quan trọng **không dựa riêng vào màu**.

### 15.1. Không chỉ dùng icon hoặc màu

| Cách hiển thị | Vấn đề | Cách tốt hơn |
|---|---|---|
| Chấm vàng cạnh phiếu | Không biết nghĩa, khó cho color-blind users | “Chờ đồng bộ” + icon và màu hỗ trợ |
| Biểu tượng cloud có tick | Không rõ đã lưu local hay server | “Đã đồng bộ trên máy chủ” |
| Chữ đỏ “Lỗi” | Thiếu hành động/hậu điều kiện | “Chưa đồng bộ được; phiếu vẫn lưu trên máy. Thử lại.” |
| Spinner lâu vô hạn | Không biết đang chờ gì | “Đang kiểm tra kết quả” + lựa chọn rời màn |
| Toast “Conflict” 2 giây | Biến mất, khó thao tác | Badge bền vững + màn so sánh |

### 15.2. Nguyên tắc accessibility

1. **Tên trạng thái bằng chữ**: Pending, Stale, Conflict cần nhãn tiếng Việt dễ hiểu.
2. **Thông điệp có chủ ngữ**: “Phiếu này…” hoặc “Danh sách này…”, tránh “Chưa xong”.
3. **Thời gian có ý nghĩa**: “Lần xác minh từ máy chủ…” thay vì “Cập nhật…” mơ hồ.
4. **Dynamic Type/font scaling**: layout có thể xuống nhiều dòng, nút không bị cắt.
5. **Touch targets**: theo hướng dẫn từng nền tảng, không dùng icon nhỏ 16 px làm nút độc lập khó bấm.
6. **Screen reader**: trạng thái thay đổi quan trọng được đọc theo chính sách, không spam mỗi lần worker retry.
7. **Focus**: nếu lỗi 422 ở trường Số lượng, đưa focus/scroll tới trường; nếu conflict, focus vào tiêu đề và hướng dẫn.
8. **Bản địa hóa**: nội dung, số lượng, ngày giờ và số nhiều có formatting theo locale, không nối chuỗi số/đơn vị tùy tiện.
9. **Reduced motion**: không chỉ dùng chuyển động/spinner để diễn tả thay đổi.
10. **Khả năng phục hồi**: luôn có cách mở lại các trạng thái “Cần xử lý” sau khi banner biến mất.

### 15.3. Không announce mọi lần worker chạy

Nếu một worker retry cứ 30 giây, việc screen reader thông báo “Đang đồng bộ” → “Chờ đồng bộ” liên tục làm gián đoạn người dùng. Nên ưu tiên:

- Announce một lần khi **local save thành công**.
- Announce khi **conflict xuất hiện** hoặc có action bắt buộc.
- Announce khi **sync hoàn tất** nếu người dùng đang ở màn liên quan và policy UX phù hợp.
- Không announce từng network attempt hoặc thay đổi bytes progress nếu không hữu ích.

Với SwiftUI, áp dụng accessibility traits/announcements có kiểm soát theo API phiên bản; với Compose, kiểm tra semantics/live regions qua TalkBack trên thiết bị thật. Tránh đặt `LiveRegion.Assertive` cho toàn bộ danh sách mà mọi update đều đọc lại.

### 15.4. Mẫu bản địa hóa ngắn gọn

```text
status.pending.short    = "Chờ đồng bộ"
status.pending.details  = "Đã lưu trên thiết bị. Chưa gửi lên máy chủ."
status.stale.short      = "Dữ liệu có thể đã cũ"
status.stale.details    = "Lần xác minh từ máy chủ: {time}"
status.conflict.short   = "Có xung đột"
status.conflict.action  = "So sánh phiên bản"
status.localFail.title  = "Chưa lưu được"
status.localFail.body   = "Thay đổi mới chưa được lưu trên thiết bị."
status.syncFail.title   = "Chưa đồng bộ được"
status.syncFail.body    = "Phiếu vẫn được lưu trên thiết bị."
```

Đây là **bảng message IDs minh họa**, không phải cú pháp resource file cụ thể của Android/iOS. Ứng dụng thật dùng string resources/String Catalogs, xử lý số nhiều và format thời gian với locale/timezone đã định nghĩa. Không gửi error body thô tới màn hình.

## 16. Đo lường và chẩn đoán trạng thái mà không làm lộ dữ liệu

Các màn pending/stale/conflict tốt cần **telemetry có giới hạn** để biết chúng có thực sự giúp người dùng hay không.

### 16.1. Chỉ số gợi ý

| Metric | Ý nghĩa | Chú ý |
|---|---|---|
| `pendingOperationCount` | Số operation đang chờ trong account hiện tại | Đếm từ DB, không từ RAM |
| `oldestPendingAge` | Operation lâu nhất đang chờ | Không mặc định là lỗi |
| `syncAcknowledgedCount` | Operation được xác nhận | Gắn đúng account/revision |
| `conflictCount` | Bản ghi cần giải quyết | Phân nhóm theo nguyên nhân |
| `conflictResolutionTime` | Người dùng mất bao lâu để giải quyết | Không log nội dung các phiên bản |
| `staleSnapshotAge` | Tuổi bản đọc được hiển thị | Định nghĩa rõ mốc verified |
| `localSaveFailureRate` | Tỷ lệ transaction cục bộ lỗi | Ưu tiên vì nguy cơ mất nháp |
| `unknownOutcomeCount` | Timeout/ACK lost cần reconciliation | Tránh báo sai Synced |
| `retryAttempts` | Số lần retry theo loại lỗi | Bounded policy, tránh spam |
| `authBlockedSyncCount` | Sync bị chặn do phiên/quyền | Không dùng credential sai account |

### 16.2. Không log nội dung nhạy cảm

```text
Cho phép (ví dụ):
    operation_type = CREATE_FORM
    sync_state = CONFLICT
    http_status = 412
    retry_count = 1
    correlation_id = opaque-debug-id

Không log:
    raw bearer token
    refresh token
    toàn bộ form payload
    ảnh bằng chứng
    tên người/địa chỉ khách hàng
    signed URL chứa bí mật
```

Một correlation ID có thể giúp backend tra cứu, nhưng cần quản lý retention và tránh biến nó thành khóa theo dõi người dùng không cần thiết. Dashboard của nhân viên không được lấy dữ liệu debug internal để “giải thích trạng thái”.

### 16.3. Theo dõi các chuyển trạng thái bất thường

Các bất biến có thể giám sát:

```text
Synced nhưng acknowledgedRevision < localRevision
    -> lỗi trạng thái; UI không được gọi là Synced

Pending không có outbox hoặc recovery policy
    -> nguy cơ thao tác không bao giờ được gửi

CONFLICT nhưng không lưu base/local/remote metadata cần thiết
    -> user không thể giải quyết

Retry count tăng không giới hạn trên 422/403
    -> sai chính sách retry

AccountScope operation != active credential scope
    -> chặn worker, cảnh báo kỹ thuật
```

Không tự sửa bằng cách **xóa các hàng “bất thường”**. Cần migration/recovery có kiểm soát, không làm mất dữ liệu người dùng.

## 17. Kiểm thử trạng thái offline-first theo hậu điều kiện

Kiểm thử một màn hình offline-first không chỉ kiểm tra chữ “Chờ đồng bộ” có xuất hiện. Phải kiểm chứng **database đã commit gì**, **outbox còn gì**, **backend xác nhận revision nào** và **UI hiển thị hậu điều kiện đúng**.

### 17.1. Nhóm local save và pending

| Mã | Sự kiện | Kết quả cần chứng minh |
|---|---|---|
| UI-01 | Nhấn Lưu, DB transaction chưa hoàn tất | Hiển thị `Đang lưu`, không báo SavedLocally |
| UI-02 | Form + outbox commit cùng transaction | Hiện **Đã lưu trên thiết bị / Chờ đồng bộ** |
| UI-03 | Insert outbox lỗi, transaction rollback | Không có form mới được coi là đã lưu |
| UI-04 | Disk full khi local write | Hiện **Chưa lưu được** và giữ draft để thử lại |
| UI-05 | Local commit thành công, network offline | Vẫn có form và outbox sau restart |
| UI-06 | Có mạng nhưng worker chưa được chạy | Giữ badge pending, không hứa đồng bộ ngay |
| UI-07 | Worker bắt đầu gửi | Hiện Sending, không cho thao tác gửi trùng |
| UI-08 | HTTP request timeout sau khi đã phát | Không tự coi server chưa commit |
| UI-09 | Retry cùng operation ID sau ACK mất | Backend chỉ tạo một phiếu logic theo contract |
| UI-10 | Server trả `202 Accepted` chưa hoàn tất | Không hiển thị Synced trước completion |
| UI-11 | ACK cho local revision 5, current revision 6 | UI vẫn Pending cho revision 6 |
| UI-12 | ACK cho đúng revision hiện tại | Hiển thị Synced sau DB cập nhật |
| UI-13 | User đóng màn ngay sau commit | Outbox còn, trạng thái dựng lại được |
| UI-14 | App kill khi Sending | Recover lease/unknown outcome, không kẹt mãi |
| UI-15 | App mở lại sau force-quit | Không hứa đã sync; đọc DB/outbox |
| UI-16 | Hai lần bấm Lưu nhanh | Không tạo hai operation không mong muốn |

### 17.2. Nhóm stale và giữ nội dung khi refresh lỗi

| Mã | Sự kiện | Kết quả cần chứng minh |
|---|---|---|
| UI-17 | DB có snapshot nhưng hết freshness window | Hiện danh sách + nhãn stale |
| UI-18 | User kéo refresh khi đã có dữ liệu | Giữ danh sách trong lúc revalidating |
| UI-19 | GET lỗi timeout và DB vẫn có dữ liệu | Giữ dữ liệu + thông báo chưa cập nhật |
| UI-20 | GET trả 200 + bản mới | Merge theo policy, cập nhật freshness |
| UI-21 | GET trả `304`, cached representation còn | Revalidate không xóa dữ liệu |
| UI-22 | `304` nhưng representation mất | Recover bằng fetch hợp lệ; không tạo Empty giả |
| UI-23 | GET 200 với danh sách thực sự rỗng | `Empty` theo contract |
| UI-24 | GET 200 JSON sai schema | `InvalidServerData`, không Empty |
| UI-25 | Local database read lỗi | StorageError, không biến thành `[]` |
| UI-26 | Client clock lùi hoặc sai | Không tự coi dữ liệu fresh vĩnh viễn |
| UI-27 | Snapshot stale và form pending cùng lúc | Hiện **cả hai nhãn** đúng cấp độ |
| UI-28 | Backend từ chối quyền xem khi revalidate | Không dùng stale cache vượt quyền |

### 17.3. Nhóm conflict và validation

| Mã | Sự kiện | Kết quả cần chứng minh |
|---|---|---|
| UI-29 | PATCH `If-Match=r7`, server đã `r8` | Hiện Conflict/NeedsAttention |
| UI-30 | User có Local quantity 12, Remote quantity 9 | Hai giá trị hiển thị rõ, không tự chọn |
| UI-31 | Local sửa quantity, Remote sửa note | Merge chỉ theo quy tắc an toàn đã thống nhất |
| UI-32 | User chọn dùng Remote | Local draft được xử lý theo UX, không mất im lặng |
| UI-33 | User chọn merge rồi server lại đổi revision | Re-check precondition, xử lý conflict mới |
| UI-34 | Server trả `409` vì business state đã chốt | Không chỉ retry thao tác cũ |
| UI-35 | Server trả `422` field `quantity` | Hiện lỗi tại trường, focus/reveal |
| UI-36 | Server trả `403` cho thao tác resolve | Không cho user ghi đè để vượt quyền |
| UI-37 | Có 2 conflict trong danh sách 50 phiếu | Hiện “Cần xử lý (2)”, vẫn xem phiếu khác |
| UI-38 | User đóng dialog conflict | Conflict vẫn tồn tại trong DB/flow, không biến mất |

### 17.4. Nhóm failure, auth, retry và race

| Mã | Sự kiện | Kết quả cần chứng minh |
|---|---|---|
| UI-39 | Server trả `503` | Retry có backoff, giữ local commit |
| UI-40 | Server trả `429` + `Retry-After` | Tôn trọng rate limit, không gửi vòng lặp |
| UI-41 | Server trả `401` | Refresh giới hạn/session handling, không xóa local |
| UI-42 | Server trả `403` | AccessDenied, không retry vô hạn |
| UI-43 | Refresh bị cancel do screen đổi | Không hiện lỗi mạng giả |
| UI-44 | GET A cho filter cũ trả sau GET B | UI giữ kết quả filter B |
| UI-45 | User A logout khi POST A đang gửi | Response A không áp vào account B |
| UI-46 | User A có outbox, đăng nhập B | Không gửi operation A bằng token B |
| UI-47 | Worker không được OS chạy ngay | UI không hiện “Đã đồng bộ” giả |
| UI-48 | Network icon online nhưng backend TLS lỗi | Hiện lỗi kết nối dịch vụ, không coi Synced |
| UI-49 | Raw backend error chứa thông tin nhạy cảm | UI/log không hiển thị token/stack trace |
| UI-50 | App đang offline, thiếu access token | Thông điệp NeedsLogin theo policy, data được giữ/tách |

### 17.5. Nhóm accessibility, responsive và nhiều phiên

| Mã | Sự kiện | Kết quả cần chứng minh |
|---|---|---|
| UI-51 | Người dùng bật TalkBack/VoiceOver | Nhãn pending/stale/conflict đọc được bằng chữ |
| UI-52 | User tăng cỡ chữ lớn | Không mất nút So sánh/Thử lại hoặc che form |
| UI-53 | Badge chỉ được đổi màu không đổi text | Test phát hiện trạng thái thiếu semantics |
| UI-54 | 20 lần retry chạy trong nền | Không spam screen reader 20 thông báo |
| UI-55 | iPad hai scenes edit cùng phiếu | Phát hiện stale local revision hoặc conflict |
| UI-56 | Android split-screen đổi kích thước | Không tự kích hoạt thêm POST trong recompose |
| UI-57 | Deep link mở phiếu của account A sau login B | Không hiển thị protected data của A |
| UI-58 | User nhấn Back sau lỗi local save | Có cảnh báo draft chưa commit/đường khôi phục |
| UI-59 | Nhân viên mở lại phiếu Pending sau 1 ngày | Badge vẫn dựa trên outbox, không biến mất |
| UI-60 | Phiếu Conflict qua app upgrade | Migration giữ local/base/remote metadata cần giải quyết |

### 17.6. Unit test Kotlin: revision đã ACK không đánh dấu bản mới là Synced

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class InventoryPresentationTests {
    @Test
    fun acknowledgedOldRevisionDoesNotMarkCurrentSynced() {
        val form = InventoryFormRow(
            localID = "form-2084",
            accountScope = "account-a",
            itemCode = "SP-001",
            quantity = 12,
            localRevision = 6L,
            acknowledgedRevision = 5L,
            syncState = "SYNCED",
            lastServerVerifiedAt = 1_000L,
            updatedAtMillis = 2_000L
        )

        val card = form.toCardUi(
            nowMillis = 5_000L,
            staleAfterMillis = 1_000L
        )

        assertEquals(SyncIndicator.Pending, card.sync)
        assertEquals(
            ReadFreshness.Stale(1_000L),
            card.freshness
        )
    }
}
```

Đây là unit test cho hàm mapping ở mục 10. Một record có `syncState=SYNCED` nhưng `acknowledgedRevision < localRevision` là **dữ liệu mâu thuẫn**; mã phòng thủ vẫn hiển thị Pending, không tuyên bố bản mới đã sync. Trong production, repository nên **phát hiện và sửa trạng thái không nhất quán** theo migration/recovery policy, không dựa mã UI để che lỗi lưu trữ.

### 17.7. Unit test Swift: pending và stale được tính độc lập

```swift
import XCTest
import Foundation

final class FormStatusPresentationTests: XCTestCase {
    func testPendingDoesNotHideStale() {
        let card = FormCardState(
            id: UUID(),
            displayNumber: "KK-2084",
            itemCode: "SP-001",
            quantity: 12,
            sync: .pending,
            freshness: .stale(
                verifiedAt: Date(timeIntervalSince1970: 1000)
            )
        )

        XCTAssertEqual(label(for: card.sync), "Chờ đồng bộ")
        XCTAssertTrue(isStale(card.freshness))
    }

    func testSyncedHasDifferentLabelFromPending() {
        XCTAssertEqual(label(for: .synced), "Đã đồng bộ")
        XCTAssertNotEqual(
            label(for: .pending),
            label(for: .synced)
        )
    }
}
```

Unit tests xác minh **logic hiển thị**, chưa xác minh bảo mật, persistence hay HTTP ACK. Cần integration tests với Room/SwiftData/Core Data và fake API, cùng device tests cho lifecycle/screen reader.

### 17.8. Integration test quan trọng: ACK mất nhưng server đã commit

Fake backend cho phép:

```text
Given:
    operation X đã commit trên backend
    response 201 bị drop trước khi client nhận

When:
    client timeout
    outbox vẫn có operation X
    app/retry worker gửi lại cùng X và cùng payload

Then:
    backend chỉ có một logical form tương ứng X
    client nhận/đối chiếu server acknowledgement
    DB cập nhật acknowledgedRevision đúng
    UI chuyển Synced sau khi DB commit kết quả
```

Đừng dùng việc đếm “có 2 HTTP requests” làm bằng chứng duplicate; idempotency cho phép nhiều transport attempts nhưng chỉ một **logical operation** được áp dụng.

### 17.9. Test race thay vì dùng sleep đoán thời gian

Để kiểm tra request A đến sau B, fake network phải **giữ completion** theo barrier/test scheduler, rồi trả B trước A. Không dùng `sleep(0.3)` và hy vọng đủ lâu trên CI. Với logout race, thay session generation trước khi thả response A; assert không có row/cache/token A được publish trong scope B.

### 17.10. Bài học từ test matrix

Mỗi testcase phải kiểm tra ít nhất **hai tầng**:

- Hậu điều kiện **source of truth**: DB/outbox/server acknowledgment/account scope.
- Hiển thị **UI state**: thông điệp, mức độ ưu tiên, hành động, accessibility.

Nếu chỉ screenshot thấy nhãn xanh “Đã đồng bộ” mà không xác minh operation ID/revision, test có thể bỏ lọt lỗi dữ liệu nghiêm trọng.

## 18. Bài thực hành: cùng một phiếu qua pending, stale, conflict và failure

### 18.1. Bối cảnh và dữ kiện cố định

Ứng dụng **Kiểm Kê Nhanh** chạy Android/iOS có offline-first repository với local database và outbox. Người dùng **A** đang chỉnh phiếu **KK-2084**.

Ở thời điểm **08:00**, ứng dụng đã tải một bản hợp lệ:

```text
serverFormID = KK-2084
serverRevision = r7
quantity = 10
note = "Đếm đầu ca"
lastServerVerifiedAt = 08:00
```

Chính sách freshness cho màn danh sách: snapshot **được coi stale khi quá 10 phút kể từ lần xác minh thành công**, không phải quy tắc bảo mật và không dùng để giải quyết revision conflict.

Đến **08:05**, người dùng A mất mạng, sửa `quantity = 12` và bấm Lưu. Trong nhánh chính, transaction database **commit thành công**, ghi:

```text
localFormID = local-2084
accountScope = A
localRevision = 2
acknowledgedRevision = 1
baseServerRevision = r7
localQuantity = 12
outbox:
    operationID = op-X
    operationType = PATCH_FORM
    targetLocalRevision = 2
    ifMatchRevision = r7
    payload = {quantity:12}
    state = QUEUED
```

Giả định mỗi operation chỉ có một payload bất biến, backend hỗ trợ **idempotency key `op-X`** trong phạm vi account/resource phù hợp và xử lý replay nhất quán. UI không cần hiện chuỗi kỹ thuật `op-X` cho người dùng; đây là identity để giải thích test.

### 18.2. Các thời điểm chung trước khi tách nhánh

| Thời điểm | Sự kiện | Câu hỏi |
|---|---|---|
| 08:00 | GET revision r7 thành công | Danh sách fresh hay stale? |
| 08:05 | Local transaction của bản sửa quantity 12 thành công khi offline | Pending hay Synced? |
| 08:12 | Chưa GET/revalidate được server từ 08:00 | Data freshness thế nào? |
| 08:15 | User quay lại màn danh sách; outbox op-X vẫn QUEUED | Cần hiển thị gì trên thẻ và banner? |
| 08:16 | User đóng app | Có được xóa pending hoặc báo lỗi không? |
| 08:20 | App mở lại, DB/outbox vẫn còn | Trạng thái nào được dựng lại? |

### 18.3. Nhánh A — Conflict thật sự trên máy chủ

**Đây là một nhánh độc lập**, không cộng với nhánh B/C dưới đây:

Ở **08:21**, khi thiết bị có mạng, ứng dụng gửi PATCH với `If-Match: "r7"`, `Idempotency-Key: op-X`. Trong lúc A offline, đồng nghiệp đã cập nhật server thành **revision r8 với `quantity = 9`**. Backend trả `412 Precondition Failed`. App tải bản remote r8 để so sánh.

Câu hỏi:

1. Có được đánh dấu local revision 2 là Synced không?
2. Có nên tự bỏ `If-Match` rồi gửi lại cho tới khi server nhận không?
3. Màn conflict hiển thị những dữ kiện nào?
4. Nếu A chọn **giữ quantity 12** sau khi đọc bản remote, operation tiếp theo cần những revision/ID nào?
5. Nếu server tiếp tục thay đổi trước khi operation mới được ghi, UI phải làm gì?

### 18.4. Nhánh B — Server đã commit nhưng ACK bị mất

**Nhánh B độc lập với nhánh A**; trong nhánh B, chưa có đồng nghiệp sửa r7 trước PATCH.

Ở **08:21**, backend nhận `op-X` với `If-Match: "r7"`, commit `quantity = 12` thành server revision **r8**, nhưng response thành công **bị đứt trên đường về**. Client thấy timeout.

Ở **08:23**, worker retry **cùng `op-X` và cùng payload**, theo idempotency contract. Backend nhận ra operation đã áp dụng và trả kết quả đã được ghi nhận. App cập nhật acknowledgedRevision từ 1 lên 2 trong local DB.

Câu hỏi:

1. 08:21 timeout có chứng minh server chưa lưu không?
2. UI trước 08:23 nên hiển thị gì?
3. Vì sao không được sinh `op-Y` cho cùng thao tác bị timeout?
4. Sau khi nhận xác nhận về đúng local revision 2, điều kiện nào để hiện Synced?
5. Nếu sau đó người dùng lại sửa tạo local revision 3, nhãn Synced còn đúng không?

### 18.5. Nhánh C — Local save thất bại ngay từ đầu

**Nhánh C độc lập** với A/B: cũng xuất phát từ bản r7, nhưng khi user bấm Lưu lúc **08:05**, database trả lỗi thiếu dung lượng và **form + outbox transaction bị rollback**. Draft `quantity = 12` vẫn còn trong RAM của màn editor.

Câu hỏi:

1. Có được hiển thị “Đã lưu trên thiết bị” không?
2. Có operation `op-X` bền vững để worker gửi hay không?
3. UI cần ưu tiên thông điệp và hành động nào?
4. Nếu người dùng nhấn Back, phải xử lý bản nháp chưa lưu thế nào?

### 18.6. Nhánh D — Validation, auth và network sau local commit

**Nhánh D bắt đầu từ local commit của 08:05**, nhưng các kết quả dưới đây là **những ca độc lập**, không cộng dồn:

| Kết quả khi gửi op-X | Người học cần quyết định |
|---|---|
| Backend `422`: quantity không nằm trong miền nghiệp vụ cho phép | Pending tự động hay NeedsCorrection? |
| Backend `401`: access token hết hạn | Có thể refresh? Khi nào NeedsLogin? |
| Backend `403`: A không còn quyền sửa phiếu | Có retry tự động không? |
| Backend `429` + `Retry-After: 120` | Có gửi lại ngay không? |
| Backend `503` | Có thể retry thế nào, local dữ liệu có còn? |
| GET refresh trả `200` với JSON sai schema | Có được xóa danh sách local không? |
| Người dùng chuyển sang account B trước khi request A hoàn tất | Response A được áp vào DB/UI B không? |

### 18.7. Yêu cầu thực hiện

1. Vẽ **sơ đồ trạng thái** từ Editing → SavingLocal → PendingSync → Sending → Synced/Conflict/Failure.
2. Định nghĩa **năm trục**: local commit, sync outcome, remote freshness, authorization và failure.
3. Viết thông điệp **danh sách, thẻ phiếu và editor** cho 08:05, 08:12, 08:20 trong nhánh chính.
4. Tính độ cũ của server snapshot lúc 08:12 và xác định stale theo policy **quá 10 phút**.
5. Với nhánh A, so sánh **Base r7 quantity 10**, **Local quantity 12**, **Remote r8 quantity 9**; thiết kế màn giải quyết.
6. Với nhánh B, chỉ ra vì sao retry phải dùng **cùng op-X**, cùng payload và chính sách idempotency của backend.
7. Với nhánh C, viết thông điệp cho **LocalSaveFailed** và quy tắc giữ nháp khi user rời màn.
8. Với nhánh D, map từng kết quả sang Retryable/NeedsAttention/NeedsLogin/AccessDenied/InvalidServerData.
9. Dựng **Room/SwiftData/Core Data transaction** ghi form + outbox; tách file ảnh nếu có và mô tả recovery.
10. Viết UI bằng Compose hoặc SwiftUI hiển thị **pending và stale đồng thời**, không dùng chỉ một enum status.
11. Nêu điều kiện mới được hiện Synced khi ACK đến và `localRevision` có thể đã tăng sau đó.
12. Đề xuất **3 unit tests, 3 integration tests, 6 device/UI tests** gồm process death, local DB rollback, ACK loss, conflict, đổi account, screen reader.

### 18.8. Gợi ý tự đối chiếu — tình huống chung

```text
08:00:
    server snapshot fresh (vừa verified)

08:05:
    local revision 2 đã commit
    outbox op-X queued
    UI: "Đã lưu trên thiết bị — Chờ đồng bộ"
    KHÔNG "Đã đồng bộ"

08:12:
    12 phút kể từ 08:00, lớn hơn ngưỡng 10 phút
    remote snapshot = Stale
    local revision 2 = PendingSync
    UI có thể hiển thị cả hai trạng thái

08:15–08:20:
    app đóng/mở lại không xóa outbox đã commit
    đọc DB và khôi phục PendingSync, stale theo policy
```

**Lưu ý:** thời điểm 08:12 stale là do `lastServerVerifiedAt` 08:00 cách 12 phút; **không** dùng `lastLocalCommittedAt` 08:05 làm thời điểm xác minh server. Mốc local edit có thể gần đây hơn nhưng snapshot từ backend vẫn cũ.

### 18.9. Gợi ý tự đối chiếu — nhánh A

```text
Base r7 quantity = 10
Local quantity = 12
Remote r8 quantity = 9

-> Cùng field quantity đã thay đổi ở hai phía
-> Conflict, không tự last-write-wins
-> Giữ bản local và cung cấp màn so sánh
```

Nếu A chọn giữ 12 theo quyền/chính sách, tạo một **operation mới** với payload đã được xác nhận và precondition base là **r8**, thường với idempotency key mới cho thao tác quyết định mới. Nếu backend từ chối vì revision lại thay đổi, lặp **quy trình giải quyết có kiểm soát**, không bỏ mọi precondition để ép ghi.

### 18.10. Gợi ý tự đối chiếu — nhánh B

```text
08:21:
    timeout -> UnknownRemoteOutcome/Pending
    không chứng minh chưa commit

08:23:
    replay op-X, SAME payload, SAME account scope
    backend idempotent -> không tạo update logic trùng
    nhận ACK đúng op-X/targetLocalRevision=2
    DB transaction commit acknowledgedRevision=2
    nếu localRevision vẫn = 2:
        Synced
    nếu đã tăng lên 3:
        Pending cho revision 3
```

Nếu backend không hỗ trợ idempotency cho PATCH hoặc không có reconciliation endpoint, app cần **chính sách an toàn riêng** thay vì khẳng định retry là vô hại. Khi response ACK mất, **không tự tạo server record mới** để “chắc ăn”.

### 18.11. Gợi ý tự đối chiếu — nhánh C và D

**Nhánh C:** local transaction rollback ⇒ **chưa có committed local revision 2/outbox op-X theo contract**. Hiển thị **“Chưa lưu được. Thiết bị gần hết dung lượng; thay đổi mới chưa được lưu.”** Giữ draft trong editor; cho thử lại sau khi người dùng giải phóng dung lượng, hoặc một đường lưu/khôi phục có kiểm soát khác nếu sản phẩm hỗ trợ. Đừng tự nói “chờ đồng bộ” khi chưa lưu được thao tác bền vững.

**Nhánh D:**

- `422`: NeedsCorrection, gắn lỗi vào trường liên quan; không replay cùng payload.
- `401`: refresh session có giới hạn theo policy; nếu không thể hoặc account không phù hợp thì NeedsLogin.
- `403`: AccessDenied/NeedsAttention, không retry mù; offline data phải theo policy.
- `429`: giữ pending và lên lịch theo `Retry-After` đã parse hợp lệ, không gửi ngay.
- `503`: retry với backoff/jitter và giới hạn, local commit vẫn còn.
- JSON sai schema: InvalidServerData, **không xóa danh sách local**.
- Đổi account: chặn response A áp vào B bằng account scope và session/request generation.

### 18.12. Tiêu chí chấm bài thực hành

Một lời giải đạt yêu cầu phải chứng minh:

1. **Không có thông điệp sai hậu điều kiện:** commit local chưa xong thì không có SavedLocally; ACK đúng chưa có thì không Synced.
2. **Không mất dữ liệu offline:** form/outbox bền vững qua app restart; không xóa pending do một lỗi mạng.
3. **Không che stale:** thời điểm server verified và thời điểm local commit được phân biệt.
4. **Không mất cập nhật:** xung đột cùng field không tự ghi đè; có base/local/remote và version mới.
5. **Không duplicate:** retry giữ stable operation ID/payload và backend thực thi idempotency.
6. **Không lộ dữ liệu sai account:** UI/worker lọc theo session và accountScope.
7. **Trạng thái có khả năng tiếp cận:** nhãn bằng chữ, hành động giải quyết rõ, không phụ thuộc màu.
8. **Có phép thử hậu điều kiện:** kiểm tra DB, outbox, server và UI; không chỉ screenshot nhãn thành công.

## 19. Checklist trước khi phát hành

Trước khi phát hành màn hình có pending/stale/conflict/failure, hãy kiểm tra:

1. **Cấu trúc trạng thái đúng:** local save, sync, freshness, access và failure độc lập hoặc được ánh xạ không mất thông tin.
2. **Commit local thật:** chỉ báo “Đã lưu trên máy” sau transaction commit thành công.
3. **Outbox cùng transaction:** bản sửa và operation ID được lưu/rollback cùng nhau.
4. **Operation ID ổn định:** retry cùng payload giữ ID; backend đã triển khai idempotency/reconciliation.
5. **Server ACK đúng revision:** không báo Synced cho phiên bản local mới hơn bản đã ACK.
6. **Unknown outcome được thừa nhận:** timeout không chứng minh server chưa xử lý.
7. **202 không được coi hoàn tất:** hiển thị chờ xử lý cho đến completion theo contract.
8. **Pending phục hồi được:** mở lại app sau process death vẫn thấy trạng thái từ DB.
9. **Worker không hứa chạy lập tức:** UI không đặt đồng hồ đếm ngược giả với scheduling background.
10. **Stale có nghĩa rõ:** last verified của server, không bị nhầm với thời gian user sửa local.
11. **Có ngưỡng freshness theo nghiệp vụ:** nguồn nào được hiển thị stale và hành động nào phải chặn.
12. **Refresh giữ nội dung cũ khi phép:** lỗi network không xóa snapshot local hợp lệ.
13. **304 được xử lý đúng:** không parse body rỗng thành dữ liệu trống.
14. **DB read failure khác Empty:** không dùng `catch { return [] }` che lỗi storage.
15. **409/412 cần conflict resolution:** so sánh base/local/remote, tránh last-write-wins mù.
16. **422 liên kết trường:** validation errors hiển thị rõ và đưa focus đúng.
17. **401 khác 403:** refresh có giới hạn; không dùng retry để vượt authorization.
18. **429/5xx retry hữu hạn:** backoff, jitter, `Retry-After` và cancellation.
19. **Màn có cả pending và stale:** không dùng một enum khiến badge này xóa badge kia.
20. **Thông điệp đúng phạm vi:** một phiếu lỗi không che toàn danh sách; một thumbnail lỗi không đồng nghĩa mất phiếu.
21. **Đủ thông tin để hành động:** nút So sánh/Thử lại/Đăng nhập/Sửa dữ liệu phù hợp.
22. **Không phụ thuộc màu:** nhãn bằng chữ, screen reader và font lớn hoạt động.
23. **Không spam live region:** chỉ announce các trạng thái có giá trị cho người dùng.
24. **Account isolation:** dữ liệu, token, cache, outbox, in-flight responses không chảy từ A sang B.
25. **Vòng đời được thử:** xoay Android, iOS scene change, background, force-quit và multiwindow.
26. **Bản nháp chưa commit không bị che:** autosave và lỗi local write có UX phục hồi.
27. **Không log secrets:** error mapping và telemetry không chứa raw credentials/PII.
28. **Có test hậu điều kiện:** so DB/outbox/revision/backend, không chỉ xem icon thành công.
29. **Migrations giữ pending/conflict:** app update không xóa các thao tác chưa gửi.
30. **Offline/online được kiểm tra thực tế:** Wi‑Fi có tín hiệu không bảo đảm API sẵn sàng.

## 20. Tổng kết

Trong ứng dụng mobile **offline-first**, người dùng cần hiểu chính xác điều gì đã xảy ra, không cần đoán từ một dấu tick, spinner hay biểu tượng mất mạng. **Pending** nghĩa thao tác local đã commit nhưng chưa có ACK tương ứng; **stale** nói về độ mới của bản đọc; **conflict** nghĩa các phiên bản chưa thể hợp nhất an toàn; **failure** luôn phải chỉ ra **thao tác nào thất bại** và phần dữ liệu nào vẫn an toàn.

Thiết kế bền vững bắt đầu từ **database transaction + outbox + operation ID**, server revision/ETag và typed errors; UI Android/iOS chỉ **render những hậu điều kiện mà repository đã chứng minh**. Khi có mạng, lỗi, timeout, process death, account switch hoặc hai người sửa đồng thời, ứng dụng vẫn phải giữ công việc đã lưu, không báo Synced sai và cung cấp đường phục hồi rõ. Một màn hình có thể hiện **“Đã lưu trên máy — Chờ đồng bộ”** và **“Thông tin máy chủ có thể đã cũ”** cùng lúc: đó là sự diễn đạt trung thực, không phải thiết kế rối.








