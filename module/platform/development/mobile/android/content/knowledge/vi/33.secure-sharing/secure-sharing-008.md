# Kiểm tra bên nhận không đọc được ghi chú ngoài phạm vi đã chia sẻ

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **bên sở hữu**, **bên nhận**, **ghi chú được chia sẻ**, **ghi chú riêng tư** và **quyền theo từng thao tác**; không xem việc một màn hình ẩn ghi chú là biện pháp phân quyền đầy đủ.
2. Xác định ranh giới tin cậy giữa **Jetpack Compose, ViewModel, Repository, Room, WorkManager, Android Intent/FileProvider và backend**.
3. Thiết kế hợp đồng chia sẻ theo **note ID, share ID, recipient account ID, role, expiry và revocation**, với quyền đọc được kiểm tra phía server cho **từng tài nguyên**.
4. Viết các **negative authorization tests**: bên nhận B đọc được ghi chú đã chia sẻ N01 nhưng **không đọc được N02, N03, bản nháp, attachment hoặc metadata ngoài phạm vi** dù biết hoặc đoán ID.
5. Bảo vệ đường mở chia sẻ qua deep link, tìm kiếm, danh sách, file đính kèm, export, thông báo và các request được tạo thủ công.
6. Triển khai cache chia sẻ trong **Room** có scope theo người nhận, phân biệt dữ liệu đã từng được phép đọc với quyền hiện tại khi offline hoặc sau thu hồi.
7. Dùng **StateFlow, Compose và WorkManager** để hiển thị lỗi đúng, tránh cache trộn tài khoản và không gửi outbox bằng token của người khác.
8. Hiểu giới hạn không thể thu hồi những byte mà bên nhận đã tải, sao chép hoặc chụp lại; đưa yêu cầu này vào thiết kế sản phẩm và bài kiểm thử.
9. Tạo ma trận kiểm thử client + backend, có bài thực hành và đáp án dựa trên dữ kiện xác định rõ.

## 1. Bài toán: B được xem N01 nhưng không được đọc N02

Ứng dụng **ANDROID_APPLICATION_DEVELOPMENT** là sổ tay Android viết bằng Kotlin và Jetpack Compose. Người dùng đọc, sửa ghi chú ngoại tuyến bằng Room; ViewModel và StateFlow điều khiển màn hình; WorkManager đồng bộ với backend khi có mạng.

Giả sử hệ thống có ba ghi chú thuộc tài khoản **A**:

| Ghi chú | Chủ sở hữu | Tiêu đề minh họa | Người nhận được cấp quyền |
| --- | --- | --- | --- |
| **N01** | A | Kế hoạch học Kotlin | B được **READ** |
| **N02** | A | Nhật ký riêng tư | **Không chia sẻ** |
| **N03** | A | Ghi chú công việc | C được **READ**, B không có quyền |

Bên nhận **B** đăng nhập Android bằng tài khoản riêng. B được mở **N01** qua lời mời đã chấp nhận hoặc trang danh sách ghi chú được chia sẻ. B không được đọc nội dung N02/N03, dù:

- B biết ID ghi chú hoặc thử sửa URL từ `N01` thành `N02`.
- B đoán được một `shareId` hoặc dùng link đã bị thu hồi.
- B mở deep link được gửi từ ứng dụng khác.
- B dùng một client HTTP tự viết, bỏ qua toàn bộ UI Android.
- B nhấn “Xem thêm” trên một attachment, tìm kiếm, tải file hoặc gửi yêu cầu export.
- B từng đăng nhập chung một thiết bị với A nhưng A đã đăng xuất.
- B tắt mạng, mở cache hoặc WorkManager đang xử lý lệnh cũ.

### Tiêu chí nghiệm thu chính

**B được phép đọc N01 nhưng không thể lấy được nội dung hoặc bản sao liên quan đến N02/N03 qua các đường do ứng dụng và backend cung cấp.**

Khả năng truy cập không chỉ là có nút “Mở ghi chú”. Nó bao gồm mọi endpoint, ảnh thu nhỏ, tệp đính kèm, kết quả search, cache, thông báo, share sheet và URL xuất dữ liệu.

### Điểm phải phân biệt

- **Ẩn N02 trong UI của B** giúp trải nghiệm đúng nhưng **không chứng minh bảo mật**.
- **Backend từ chối GET N02 với token B** là kiểm soát cốt lõi của chia sẻ theo tài khoản.
- **Room không cho màn B truy vấn note A** là lớp cách ly local bổ sung.
- **Android URI grant** cho một file xuất cụ thể là một loại quyền khác với quyền đọc note trên backend.
- **B đã tải một bản sao N01** thì người sở hữu không thể bảo đảm B xóa hết các byte đã nhận chỉ bằng thao tác “Thu hồi”.

## 2. Phạm vi của bài: chia sẻ theo tài khoản và xuất file qua Android là hai cơ chế khác nhau

Một ứng dụng có thể dùng từ “Chia sẻ” cho hai tình huống khác nhau:

| Cơ chế | Bên nhận là ai? | Ai kiểm tra quyền? | Có thể thu hồi gì? |
| --- | --- | --- | --- |
| **Chia sẻ trong dịch vụ** | Tài khoản B đã xác thực với backend sổ tay | Backend kiểm owner/grant/note/role trên mỗi request | Quyền **truy cập mới** sau revoke, theo semantics server |
| **`ACTION_SEND`/Android Sharesheet** | Ứng dụng Android khác được người dùng chọn | Android quản lý Intent URI permission, provider kiểm đường URI | Có thể thu hồi grant trong điều kiện phù hợp, **không thu hồi byte đã được bên nhận đọc/copy** |
| **Link công khai mang secret** | Bất kỳ ai sở hữu capability URL | Backend kiểm token/capability/expiry, không nhất thiết có account | Chặn lần truy cập mới sau revoke; token đã chia sẻ có thể bị sao chép |
| **Export file** | Người nhận được file thông qua email, chat, Downloads | Sau khi đã xuất, ứng dụng sổ tay thường không còn kiểm soát bản sao | Không thể hứa thu hồi bản sao đã phát tán |

Bài dùng **chia sẻ theo tài khoản làm luồng chính**: A chia sẻ N01 cho B với vai trò `READ`. Phần FileProvider/Intent giải thích thêm cách không vô tình trao quá rộng khi người dùng chọn xuất file.

**Không trộn hai loại quyền:** người dùng B có thể được backend cấp quyền đọc N01, nhưng điều đó không tự cấp cho mọi app Android khác quyền đọc toàn bộ cơ sở dữ liệu Room của A. Ngược lại, nếu A chủ động xuất một file qua `ACTION_SEND`, ứng dụng nhận file không nhất thiết có tài khoản backend B.

## 3. Thuật ngữ và những giả định cần thống nhất

### Các định danh

- `ownerAccountId`: tài khoản sở hữu ghi chú, ví dụ A.
- `recipientAccountId`: tài khoản được cấp quyền, ví dụ B.
- `noteId`: ID tài nguyên, ví dụ N01. **Biết ID không chứng minh quyền.**
- `shareId`: ID bản ghi grant/lời mời, ví dụ `share-N01-B`. Dù là ngẫu nhiên, **không dùng nó thay xác thực** trong cơ chế chia sẻ theo tài khoản.
- `role`: quyền `READ` hoặc `EDIT`; bài tập cấp `READ` cho B.
- `status`: `PENDING_INVITATION`, `ACTIVE`, `REVOKED`, `EXPIRED` tùy chính sách.
- `expiresAt`: thời điểm grant hết hạn **do server kiểm**, không phải chỉ do đồng hồ Android.
- `revokedAt`: mốc thu hồi grant trên server.
- `accountId` của phiên hiện tại được **suy ra từ token đã xác minh trên backend**, không từ tham số do client tự điền.

### Giả định bài tập

A có N01/N02/N03. A cấp `READ` của N01 cho B; N02 không chia sẻ; N03 cấp cho C. B có session backend hợp lệ trừ khi từng tình huống nói khác.

API minh họa dùng HTTPS:

```text
GET    /v1/shared-notes/{shareId}
GET    /v1/notes/{noteId}
GET    /v1/shared-notes/{shareId}/attachments/{attachmentId}
POST   /v1/shared-notes/{shareId}/export
DELETE /v1/shares/{shareId}
```

Đây là **contract giả định để học**, không phải endpoint Android tiêu chuẩn. Backend có thể chọn `404` để tránh tiết lộ tài nguyên tồn tại hoặc `403` khi quyền thiếu; client và test phải chấp nhận **chính sách nhất quán** đã thống nhất.

### Không đặt kết quả mong đợi dựa trên giao diện

Nếu B gửi `GET /v1/notes/N02` bằng HTTP client khác mà nhận **200 cùng body riêng tư**, bài kiểm thử **thất bại**, dù Compose không có nút mở N02.

## 4. Mô hình đe dọa: bên nhận là một principal có thể cố ý thử vượt phạm vi

Một bên nhận hợp lệ không nhất thiết là kẻ xấu. Nhưng việc kiểm soát phải giả định B có thể:

1. Tự sửa note ID, share ID, attachment ID và query parameters.
2. Gọi API ngoài Android bằng token hợp lệ của **chính B**.
3. Xem, sao chép và lưu N01 đã được phép đọc.
4. Mở một URL sâu hoặc notification cũ sau khi quyền bị thu hồi.
5. Khôi phục ứng dụng từ backup, mở dữ liệu cache cũ hoặc dùng thiết bị từng có A.
6. Gửi nhiều request gần thời điểm grant hết hạn hoặc bị revoke.
7. Thử đọc tiêu đề, kích thước file, số lượng note hoặc snippet từ endpoint tìm kiếm, ngay cả khi endpoint nội dung chính bị chặn.

Những bề mặt cần bảo vệ:

| Bề mặt | Ví dụ vượt phạm vi | Kiểm soát cần thiết |
| --- | --- | --- |
| GET trực tiếp | B thay N01 bằng N02 | Object-level authorization ở backend |
| Danh sách/search | Search trả snippet N02 | Filter kết quả theo principal trước khi trả |
| File/ảnh | B đổi attachment ID trên N01 | Kiểm attachment thuộc **đúng** note đang được phép đọc |
| Deep link | B mở `app://notes/N02` | UI không coi route là giấy phép; gọi backend hoặc gate local đáng tin |
| Room cache | B chọn ID N02 cũ của A | Query theo recipient/owner, dọn/khóa state khi đổi account |
| WorkManager | Job của A chạy sau khi B login | Token thuộc owner của command, không phải session bất kỳ |
| Export | B tải toàn bộ notebook bằng endpoint export | Scope export theo grant, không theo ownerAccountId do client truyền |
| Log/analytics | Báo lỗi 403 chứa N02 body | Không đưa nội dung riêng tư vào telemetry |
| Intent/FileProvider | A cấp URI của thư mục export hoặc DB | Chỉ cấp URI của file được chọn và quyền READ tạm |

### Mục tiêu nằm trong phạm vi và ngoài phạm vi

**Trong phạm vi:** ngăn B đọc dữ liệu của N02/N03 qua backend, Android app và các đường xuất được thiết kế; kiểm thử chứng minh bị từ chối.

**Không thể bảo đảm tuyệt đối:** ngăn B chụp ảnh N01 sau khi nó đã được xem, ngăn B chép văn bản bằng tay hoặc xóa bản N01 B đã tải về sau revoke. Nếu bài toán yêu cầu “không thể sao chép nội dung đã xem”, cần thay đổi yêu cầu và threat model; `FLAG_SECURE` hay DRM cũng không đem lại lời hứa tuyệt đối.

## 5. Quy tắc cấp quyền: mặc định từ chối và chỉ cấp đúng tài nguyên

Đối với cơ chế chia sẻ theo tài khoản, quyền đọc một note tại thời điểm request có thể mô tả bằng:

```text
canRead(principal, note, now) =
    note.ownerAccountId == principal.accountId
    OR exists ACTIVE grant
         WHERE grant.noteId == note.noteId
           AND grant.recipientAccountId == principal.accountId
           AND grant.role IN (READ, EDIT)
           AND grant.revokedAt IS NULL
           AND (grant.expiresAt IS NULL OR grant.expiresAt > serverNow)
```

Nếu còn trạng thái lời mời, cần thêm `acceptedAt`/status điều kiện theo sản phẩm: lời mời **chưa được chấp nhận** không mặc định thành grant ACTIVE nếu contract quy định như vậy.

### Các quy tắc tránh leo thang quyền

- Grant N01 không bao gồm N02, kể cả nếu cả hai cùng owner A.
- Grant chỉ READ không bao gồm quyền UPDATE/DELETE, mời thành viên khác, đổi owner hay tải metadata bí mật ngoài contract.
- Grant một attachment không tự cấp quyền xem mọi attachment của toàn bộ notebook.
- Owner gửi `recipientAccountId=B` lúc tạo share, nhưng **request đọc** của B không được chọn principal tùy ý.
- Server phải xác minh người cấp grant có quyền chia sẻ; không cho B tự POST grant với `ownerAccountId=A` để cấp N02 cho mình.
- Có thể dùng `403` hoặc `404` theo policy để không tiết lộ sự tồn tại của tài nguyên. Không phụ thuộc vào khác biệt status để lộ title/content.

### Ma trận quyền khởi đầu

| Hành động | A (owner) | B (được chia sẻ N01 READ) | C (được chia sẻ N03 READ) |
| --- | :---: | :---: | :---: |
| Đọc N01 | Có | **Có** | Không |
| Đọc N02 | Có | **Không** | Không |
| Đọc N03 | Có | **Không** | **Có** |
| Sửa N01 | Có | **Không** | Không |
| Xuất bản N01 nếu policy cho READ | Có | Có, chỉ nội dung được cho phép | Không |
| Chia sẻ N01 cho người khác | Có | Không | Không |
| Đọc attachment chỉ thuộc N02 | Có | **Không** | Không |
| Search thấy body/snippet N02 | Có | **Không** | Không |

Chú ý B có thể **sao chép nội dung N01 đã xem**, kể cả khi UI không có nút Export. Quyền `READ` không đồng nghĩa hạn chế khả năng ghi nhớ/sao chép những byte đã được hiển thị.

## 6. Kiến trúc có hai tầng bảo vệ độc lập

```mermaid
flowchart LR
    B["Người nhận B"] --> UI["Compose / Nav"]
    UI --> VM["ViewModel"]
    VM --> REPO["SharedNotesRepository"]
    REPO --> API["HTTPS Backend"]
    REPO <--> CACHE[("Room: cache theo recipient")]
    API --> AUTH["Principal từ token"]
    AUTH --> ACL[("Share grants: note + recipient + role")]
    ACL --> NOTE[("Notes / attachments")]
    REPO --> WORK["WorkManager<br/>revalidate / sync"]
    WORK --> API
```

**Tầng backend (bắt buộc):** xác thực request, kiểm quyền cho **đúng tài nguyên**, query theo người dùng và trạng thái grant, kiểm bản đính kèm/export.

**Tầng Android (phòng thủ bổ sung):** query Room theo account, không giữ dữ liệu A trên màn B, không dùng ID trong deep link như một bằng chứng quyền, không tin cache đã từng tải nghĩa là grant hiện còn, không đưa token vào Intent hoặc WorkData.

Nếu tầng Android làm đúng nhưng backend cho B đọc N02, hệ thống **không đạt** yêu cầu. Nếu backend chặn B nhưng Android lại hiện N02 từ cache cũ của A, hệ thống **cũng không đạt**.

### Đường dữ liệu khi B mở N01

```mermaid
sequenceDiagram
    participant B as B trên Android
    participant VM as ViewModel
    participant API as Backend
    participant ACL as Grant store
    participant DB as Room B

    B->>VM: Mở share-N01-B
    VM->>API: GET shared note, token B
    API->>ACL: Principal B có ACTIVE READ trên N01?
    ACL-->>API: Có, chưa hết hạn/thu hồi
    API-->>VM: 200 N01, chỉ fields được phép
    VM->>DB: Cache N01 dưới recipientAccountId=B
    DB-->>B: Hiển thị N01
    B->>VM: Thử mở N02 bằng ID đoán được
    VM->>API: GET N02, token B
    API->>ACL: Không có grant
    ACL-->>API: Deny
    API-->>VM: 403/404, không có nội dung N02
    VM-->>B: Không có quyền xem ghi chú
```

**Lưu ý:** diagram giản lược đường Activity/Repository. Điều quyết định là response `403/404` không mang body, metadata hoặc URL download của N02.

## 7. Dữ liệu chia sẻ phía server: grant thuộc đúng note và người nhận

Mô hình logic của grant:

```kotlin
enum class ShareRole {
    READ,
    EDIT
}

enum class ShareStatus {
    PENDING_INVITATION,
    ACTIVE,
    REVOKED
}

data class ShareGrant(
    val shareId: String,
    val ownerAccountId: String,
    val recipientAccountId: String,
    val noteId: String,
    val role: ShareRole,
    val status: ShareStatus,
    val expiresAtEpochMillis: Long?,
    val revokedAtEpochMillis: Long?
)
```

Đây là **mô hình miền minh họa**. Grant thật được lưu trên server và được truy vấn với auth context. Không dùng một `ShareGrant` do Android tự gửi lên để quyết định B có quyền — B có thể sửa JSON đó.

### SQL định hướng cho backend

Bảng `notes` chứa `id`, `owner_account_id`, `title`, `body`. Bảng `share_grants` chứa share_id, note_id, owner_id, recipient_id, role, status, expires_at, revoked_at.

Truy vấn **ý tưởng** để lấy duy nhất ghi chú được phép đọc:

```sql
SELECT n.id, n.title, n.body
FROM notes AS n
WHERE n.id = :requested_note_id
  AND (
    n.owner_account_id = :authenticated_account_id
    OR EXISTS (
      SELECT 1
      FROM share_grants AS g
      WHERE g.note_id = n.id
        AND g.recipient_account_id = :authenticated_account_id
        AND g.status = 'ACTIVE'
        AND g.role IN ('READ', 'EDIT')
        AND g.revoked_at IS NULL
        AND (
          g.expires_at IS NULL
          OR g.expires_at > :server_now
        )
    )
  )
LIMIT 1;
```

`:authenticated_account_id` phải lấy từ **token đã được backend xác minh**. Không lấy từ query parameter `?accountId=B` hoặc một `X-Account-Id` do client tự đặt, trừ khi có cơ chế ủy quyền và xác thực riêng được thiết kế.

**Bản triển khai thật:** cần kiểm thêm tenant/workspace boundary, soft-delete, trạng thái invitation, sự tồn tại của owner, quyền theo role, policy tổ chức, row-level security và transaction khi mutate. Query ở đây dạy nguyên tắc object-level authorization, không phải một migration/schema có thể paste chạy ngay.

### Đừng chỉ kiểm shareId tồn tại

Sai:

```text
GET /shares/share-N01-B
→ tìm được shareId
→ trả note bất kể token thuộc A, B hay người lạ
```

Đúng: shareId phải trỏ tới grant **còn hiệu lực**, và principal của request phải là owner/recipient được phép theo contract. Nếu shareId là capability không yêu cầu tài khoản, nó trở thành **secret**; cần threat model riêng (entropy, expiry, revoke, URL leakage, logging, referrer) và không được nhập nhằng hai mô hình.

## 8. Kiểm tra mọi đường lấy dữ liệu, không chỉ GET chính

Phân quyền của một note phải áp dụng xuyên suốt các endpoint liên quan:

| Đường truy cập | Test bắt buộc với B |
| --- | --- |
| `GET /v1/shared-notes/share-N01-B` | 200 chỉ N01, không kèm N02/N03 |
| `GET /v1/notes/N02` | Deny, response không có title/body N02 |
| `GET /v1/notes/N03` | Deny nếu N03 chỉ share cho C |
| `GET /v1/notes?owner=A` | Không trả cả notebook A |
| `GET /v1/search?q=...` | Không trả snippet, count chi tiết hoặc title N02 |
| `GET /v1/shared-notes/{shareId}/attachments/{id}` | Chỉ trả attachment thuộc N01 và đúng grant |
| `GET /v1/thumbnails/{id}` | Không có thumbnail N02 nếu B không được đọc N02 |
| `POST /v1/shared-notes/{shareId}/export` | Export chỉ N01 và các phần được cấp quyền |
| `PUT /v1/notes/N01` | Bị từ chối vì B có READ, không có EDIT |
| `POST /v1/shares` | B không được tự tạo grant N02 thay A |
| Download URL ký sẵn | Kiểm URL chỉ cho đúng object, TTL và quyền tạo URL | 
| WebSocket/Realtime updates | B không nhận event chứa N02 hoặc payload N03 |

### Search và count cũng có thể làm lộ dữ liệu

Một API trả `{"matches": 1, "snippet": "Nhật ký riêng tư..."}` đã tiết lộ N02 dù endpoint GET N02 trả 403. Với dữ liệu nhạy cảm, ngay cả `exists=true` hoặc độ dài một file có thể là thông tin không nên cấp.

**Nguyên tắc:** authorize **trước khi** tạo response hoặc một artifact có thể tải. Tránh fetch toàn bộ notebook rồi chỉ filter ở Compose.

### Tài liệu đính kèm

Backend phải kiểm ít nhất:

1. Principal B có quyền đọc N01 tại thời điểm request?
2. Attachment ID đó **thực sự thuộc N01**?
3. Nội dung/phiên bản attachment nằm trong phạm vi mà grant cho phép?
4. URL tải được cấp có thời hạn và chỉ nhắm đúng object?
5. Bản thumbnail, OCR/index, conversion và metadata cũng đi qua cùng policy?

Không đủ nếu chỉ kiểm ID attachment tồn tại và đã có một grant **bất kỳ** cho cùng owner A.

## 9. Phân quyền đọc, sửa và chia sẻ tiếp là các hành động riêng

Grant `READ` cho B cho phép xem N01 theo policy nhưng **không** tự cho phép:

- `PATCH/PUT` thay title/body.
- `DELETE` N01.
- Tạo lời mời cho C hoặc tài khoản ngoài tổ chức.
- Đổi quyền `READ → EDIT` cho bản thân.
- Chuyển quyền sở hữu.
- Xem lịch sử chỉnh sửa trước thời điểm chia sẻ nếu policy không cho phép.
- Xem bình luận nội bộ/metadata của A không nằm trong bản chia sẻ.

Một định nghĩa quyền riêng:

```kotlin
enum class ShareAction {
    READ_CONTENT,
    READ_ATTACHMENT,
    UPDATE_CONTENT,
    DELETE_NOTE,
    MANAGE_SHARING,
    EXPORT_CONTENT
}

fun canDo(
    role: ShareRole,
    action: ShareAction
): Boolean = when (role) {
    ShareRole.READ -> action in setOf(
        ShareAction.READ_CONTENT,
        ShareAction.READ_ATTACHMENT,
        ShareAction.EXPORT_CONTENT
    )

    ShareRole.EDIT -> action in setOf(
        ShareAction.READ_CONTENT,
        ShareAction.READ_ATTACHMENT,
        ShareAction.UPDATE_CONTENT,
        ShareAction.EXPORT_CONTENT
    )
}
```

Đây là **quy tắc domain minh họa**: sản phẩm thực tế có thể cấm export ngay cả với READ, giới hạn attachment hoặc chỉ owner được xóa. **Backend quyết định**, không tin enum phía Android.

### Kiểm thử phương thức HTTP khác GET

Nếu B bị chặn `GET N02` nhưng lại dùng được `POST /notes/N02/export` hoặc `PATCH /notes/N02`, cơ chế chia sẻ vẫn thất bại. Bảo mật cần kiểm **resource + principal + action**, không chỉ so ID của một đường đọc.

## 10. Invariant: điều gì phải luôn đúng?

Thiết kế và kiểm thử dựa trên các bất biến:

1. **I1 — Principal thật:** account trong authorization lấy từ credential/session được backend xác minh.
2. **I2 — Default deny:** không có grant hợp lệ hoặc owner relation thì không có quyền.
3. **I3 — Per-object:** grant N01 không mở N02 hay N03.
4. **I4 — Per-action:** READ không đồng nghĩa EDIT/MANAGE_SHARING.
5. **I5 — Per-subresource:** attachment/thumbnail/export không vượt parent note và phạm vi grant.
6. **I6 — Time/state:** lời mời chưa chấp nhận, đã hết hạn hoặc đã revoke không còn là ACTIVE grant.
7. **I7 — Uniform entrypoints:** deep link, API, search và background worker dùng cùng policy backend.
8. **I8 — No data on deny:** response từ chối không mang title/body/file/snippet của note cấm.
9. **I9 — Account isolation:** Room cache, StateFlow và WorkManager không hiển thị/đồng bộ dữ liệu A dưới phiên B.
10. **I10 — Stale response guard:** response GET bằng phiên cũ không được đưa vào UI của tài khoản mới.
11. **I11 — Revocation truth:** app không hứa dữ liệu đã tải sẽ bị xóa khỏi thiết bị B theo thời gian thực.
12. **I12 — Evidence:** một ca dương tính “B mở N01 được” phải đi kèm **ca âm tính** “B không mở N02/N03 được” và các endpoint phụ.

### Checklist xác nhận phạm vi ở mức dữ liệu

Với token B, backend phải luôn phân biệt ba loại:

```text
Authorized: N01 (đã chia sẻ READ cho B)
Forbidden : N02 (riêng tư của A)
Forbidden : N03 (chỉ chia sẻ cho C)
```

Nếu test chỉ kiểm N01 thành công mà không thử N02 và N03, chưa thể kết luận tính đúng của chức năng chia sẻ.


## 11. API Android: chỉ gửi token của phiên B và nhận đúng share

Các snippet tiếp theo giả định backend đã triển khai chính sách ở mục 5–8. Phía Android không có quyền tự cấp grant; nó chỉ yêu cầu server trả **ghi chú được phép đọc**.

### Contract Retrofit

```kotlin
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Path

data class SharedNoteWire(
    val shareId: String,
    val ownerAccountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val role: String,
    val serverRevision: Long,
    val expiresAtEpochMillis: Long?
)

interface SharedNotesApi {
    @GET("v1/shared-notes/{shareId}")
    suspend fun getSharedNote(
        @Path("shareId") shareId: String,
        @Header("Authorization") authorization: String
    ): Response<SharedNoteWire>
}
```

Ở ví dụ này, HTTP client **không** lấy token mặc định của “tài khoản đang active” trong một interceptor global không kiểm soát. Thay vào đó, Repository lấy token gắn với một **session snapshot** rồi truyền cho request cụ thể.

Trong dự án thực tế có thể dùng OkHttp authenticator/interceptor, nhưng phải bảo đảm request của B **không bao giờ dùng token của A**, kể cả khi session thay đổi đồng thời.

### Session snapshot có thế hệ

```kotlin
data class VerifiedSessionSnapshot(
    val accountId: String,
    val accessToken: String,
    val generation: Long
)

interface VerifiedSessionReader {
    suspend fun current(): VerifiedSessionSnapshot?
}
```

`generation` tăng khi đăng nhập, đăng xuất hoặc đổi phiên mà có thể làm vô hiệu hóa kết quả cũ. Số này chỉ là biện pháp tránh áp dụng response stale ở client; **không phải một bằng chứng phân quyền đối với server**.

### Kết quả nghiệp vụ tách 403/404 khỏi lỗi mạng

```kotlin
sealed interface SharedNoteOpenResult {
    data class Loaded(
        val note: SharedNoteWire,
        val recipientAccountId: String,
        val generation: Long
    ) : SharedNoteOpenResult

    data object SignInRequired : SharedNoteOpenResult
    data object NotAllowedOrMissing : SharedNoteOpenResult
    data object SessionChanged : SharedNoteOpenResult
    data object TemporarilyUnavailable : SharedNoteOpenResult
    data object InvalidServerResponse : SharedNoteOpenResult
}
```

Không dùng một `Result<String>` có `Throwable.message` làm nguồn hiển thị. Status 403/404 có thể được gộp thành thông điệp “Không có quyền hoặc ghi chú không còn tồn tại” để giảm tiết lộ sự tồn tại của tài nguyên.

## 12. Repository: phòng phản hồi đến muộn sau khi đổi tài khoản

Mục tiêu của Repository là:

- **Không** gửi request bằng token của một account khác.
- **Không** cache dữ liệu B dưới khóa A hoặc ngược lại.
- **Không** hiện response thuộc thế hệ đăng nhập cũ.
- **Không** tự coi body HTTP 403/404 là ghi chú hợp lệ.
- **Không** coi dữ liệu cache cũ là grant hiện còn.

Ví dụ đường đọc online; `SharedNoteCacheDao` được định nghĩa ở mục 13.

```kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

class SharedNotesRepository(
    private val api: SharedNotesApi,
    private val sessions: VerifiedSessionReader,
    private val cache: SharedNoteCacheDao,
    private val clockMillis: () -> Long
) {
    suspend fun openSharedNote(
        expectedRecipientAccountId: String,
        shareId: String
    ): SharedNoteOpenResult {
        val before = sessions.current()
            ?: return SharedNoteOpenResult.SignInRequired

        if (before.accountId != expectedRecipientAccountId) {
            return SharedNoteOpenResult.SessionChanged
        }

        val response = try {
            api.getSharedNote(
                shareId = shareId,
                authorization = "Bearer " + before.accessToken
            )
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: IOException) {
            // Không hiển thị cache cho phép theo mặc định nếu
            // policy cần server revalidate quyền mỗi lần mở.
            return SharedNoteOpenResult.TemporarilyUnavailable
        }

        val after = sessions.current()
            ?: return SharedNoteOpenResult.SessionChanged

        if (
            after.accountId != before.accountId ||
            after.generation != before.generation
        ) {
            return SharedNoteOpenResult.SessionChanged
        }

        return when (response.code()) {
            200 -> {
                val wire = response.body()
                    ?: return SharedNoteOpenResult.InvalidServerResponse

                if (
                    wire.shareId != shareId ||
                    wire.noteId.isBlank() ||
                    wire.ownerAccountId.isBlank() ||
                    wire.role !in setOf("READ", "EDIT")
                ) {
                    return SharedNoteOpenResult.InvalidServerResponse
                }

                // Backend đã xác thực token và grant. Client
                // chỉ cache dưới đúng recipient của phiên.
                cache.upsert(
                    SharedNoteCacheEntity(
                        recipientAccountId = before.accountId,
                        shareId = shareId,
                        ownerAccountId = wire.ownerAccountId,
                        noteId = wire.noteId,
                        title = wire.title,
                        body = wire.body,
                        role = wire.role,
                        lastValidatedAtEpochMillis = clockMillis()
                    )
                )

                // Kiểm lại ngay trước khi trả dữ liệu cho UI.
                val latest = sessions.current()
                if (
                    latest == null ||
                    latest.accountId != before.accountId ||
                    latest.generation != before.generation
                ) {
                    SharedNoteOpenResult.SessionChanged
                } else {
                    SharedNoteOpenResult.Loaded(
                        note = wire,
                        recipientAccountId = before.accountId,
                        generation = before.generation
                    )
                }
            }

            401 -> SharedNoteOpenResult.SignInRequired
            403, 404 -> {
                // Không mở cache khi backend đã từ chối.
                cache.deleteForRecipientShare(
                    before.accountId,
                    shareId
                )
                SharedNoteOpenResult.NotAllowedOrMissing
            }

            else -> SharedNoteOpenResult.TemporarilyUnavailable
        }
    }
}
```

**Giới hạn quan trọng của snippet:**

- `200` là trường hợp đơn giản; client thật cần parse/validate đầy đủ schema, header, Content-Type, account/tenant binding theo API contract, và giới hạn response size. Không tin một JSON tùy ý chỉ vì có trường `role="READ"`.
- Nếu backend trả 401, lớp SessionRepository phải thực hiện policy refresh/reauth riêng; không dùng token của tài khoản khác để thử.
- `IOException` chỉ biểu thị lỗi vận chuyển; không suy diễn B bị thu hồi quyền. Đối với cache, bài chọn **online revalidation mặc định** nên không hiển thị bản stale khi mạng lỗi.
- Kiểm `generation` trước/sau request làm giảm nguy cơ response A xuất hiện trên màn B. Nếu thay session đúng lúc cache đang ghi, dữ liệu chỉ nằm dưới scope B; **UI cũng phải kiểm generation** trước khi render và xóa state cũ khi chuyển account.
- Hàm này minh họa GET và cache; một UI production nên dùng `SessionState.flatMapLatest` và màn có lifecycle để hủy collector cũ, đồng thời sử dụng màn `Loading/SignedOut` riêng khi đổi account.
- 403/404 dọn cache của B cho share này; hành động dọn có thể phát sinh sau đổi account nhưng chỉ tác động hàng **scope B**, không xóa dữ liệu của A. Khi 403 backend có thể có chính sách xóa nội dung local và metadata liên quan, không chỉ một hàng chính.

## 13. Room cache của bên nhận: khóa phải gồm recipient và share

Để không trộn tài khoản, dùng khóa tổng hợp `(recipientAccountId, shareId)`.

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "received_shared_notes",
    primaryKeys = ["recipientAccountId", "shareId"],
    indices = [
        Index(value = [
            "recipientAccountId",
            "ownerAccountId",
            "noteId"
        ])
    ]
)
data class SharedNoteCacheEntity(
    val recipientAccountId: String,
    val shareId: String,
    val ownerAccountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val role: String,
    val lastValidatedAtEpochMillis: Long
)
```

DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface SharedNoteCacheDao {

    @Query(
        """
        SELECT * FROM received_shared_notes
        WHERE recipientAccountId = :recipientAccountId
          AND shareId = :shareId
        LIMIT 1
        """
    )
    suspend fun get(
        recipientAccountId: String,
        shareId: String
    ): SharedNoteCacheEntity?

    @Query(
        """
        SELECT * FROM received_shared_notes
        WHERE recipientAccountId = :recipientAccountId
        ORDER BY lastValidatedAtEpochMillis DESC
        """
    )
    fun observeForRecipient(
        recipientAccountId: String
    ): Flow<List<SharedNoteCacheEntity>>

    @Upsert
    suspend fun upsert(value: SharedNoteCacheEntity)

    @Query(
        """
        DELETE FROM received_shared_notes
        WHERE recipientAccountId = :recipientAccountId
          AND shareId = :shareId
        """
    )
    suspend fun deleteForRecipientShare(
        recipientAccountId: String,
        shareId: String
    ): Int

    @Query(
        """
        DELETE FROM received_shared_notes
        WHERE recipientAccountId = :recipientAccountId
        """
    )
    suspend fun deleteForRecipient(
        recipientAccountId: String
    ): Int
}
```

**Cảnh báo quan trọng:** `observeForRecipient()` chỉ lọc account; **nó không chứng minh grant trên server còn hiệu lực**. Không dùng Flow này để mở tất cả cache khi offline **nếu sản phẩm yêu cầu quyền đọc phải được revalidate online**. Nó phù hợp để quản lý những hàng đã tải hoặc hiển thị ở vùng được policy cho phép sau khi kiểm grant.

### Dòng quyền độc lập với nội dung cache

Nếu sản phẩm cho đọc shared notes ngoại tuyến, cần định nghĩa một **offline entitlement** riêng (chẳng hạn lease do backend cấp, có thời hạn) và kiểm nó trước khi đọc cache. Một `lastValidatedAtEpochMillis` từ đồng hồ Android **không phải chứng chỉ quyền**.

Ngay cả lease có chữ ký và hết hạn cũng không đảm bảo revoke được thực thi **ngay lập tức khi thiết bị không liên lạc được server**; chỉ giới hạn thời gian cho phép dùng cache. Cần công bố giới hạn này đúng với yêu cầu nghiệp vụ.

### Khi không cho phép đọc share offline

Một lựa chọn bảo thủ:

- Khi B online, mở N01 sau GET được server xác minh.
- Khi offline hoặc GET thất bại, hiển thị **“Không thể kiểm tra quyền truy cập lúc này”** và không render cached shared note.
- Dữ liệu Room của B, nếu lưu vì lý do sync/UX, phải được khóa khỏi giao diện cho tới lần xác minh tiếp theo; hoặc không persist nội dung chia sẻ khi không cần.
- Khi B logout hoặc grant bị revoke có xác nhận, xóa/khóa cache theo policy.

**Đánh đổi:** người dùng không đọc được N01 ngoại tuyến, dù từng xem trước. Điều đó phù hợp với yêu cầu thu hồi quyền mạnh hơn nhưng khác trải nghiệm offline-first cho ghi chú **chính người dùng sở hữu**.

## 14. Compose + StateFlow: không hiện bản ghi khi bị từ chối

Màn chia sẻ chỉ nên có các trạng thái rõ ràng:

```kotlin
sealed interface SharedNoteUiState {
    data object Loading : SharedNoteUiState
    data object SignInRequired : SharedNoteUiState
    data object AccessDenied : SharedNoteUiState
    data object Unavailable : SharedNoteUiState
    data object SessionChanged : SharedNoteUiState

    data class Content(
        val title: String,
        val body: String,
        val role: String,
        val recipientAccountId: String,
        val generation: Long
    ) : SharedNoteUiState
}
```

Mapper không mang raw exception message:

```kotlin
fun SharedNoteOpenResult.toUiState(): SharedNoteUiState =
    when (this) {
        is SharedNoteOpenResult.Loaded ->
            SharedNoteUiState.Content(
                title = note.title,
                body = note.body,
                role = note.role,
                recipientAccountId = recipientAccountId,
                generation = generation
            )

        SharedNoteOpenResult.SignInRequired ->
            SharedNoteUiState.SignInRequired

        SharedNoteOpenResult.NotAllowedOrMissing ->
            SharedNoteUiState.AccessDenied

        SharedNoteOpenResult.SessionChanged ->
            SharedNoteUiState.SessionChanged

        SharedNoteOpenResult.TemporarilyUnavailable,
        SharedNoteOpenResult.InvalidServerResponse ->
            SharedNoteUiState.Unavailable
    }
```

Một ViewModel skeleton:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class SharedNoteViewModel(
    private val repo: SharedNotesRepository
) : ViewModel() {
    private val mutableState =
        MutableStateFlow<SharedNoteUiState>(
            SharedNoteUiState.Loading
        )
    val state = mutableState.asStateFlow()
    private var openJob: Job? = null
    private var requestVersion: Long = 0L

    fun open(recipientAccountId: String, shareId: String) {
        openJob?.cancel()
        val myVersion = ++requestVersion
        mutableState.value = SharedNoteUiState.Loading

        openJob = viewModelScope.launch {
            try {
                val result = repo.openSharedNote(
                    expectedRecipientAccountId = recipientAccountId,
                    shareId = shareId
                )
                if (myVersion == requestVersion) {
                    mutableState.value = result.toUiState()
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                if (myVersion == requestVersion) {
                    mutableState.value = SharedNoteUiState.Unavailable
                }
            }
        }
    }

    fun clearOnSessionChange() {
        ++requestVersion
        openJob?.cancel()
        mutableState.value = SharedNoteUiState.SessionChanged
    }
}
```

**Cảnh báo về race:** ví dụ đã hủy job cũ và kiểm `requestVersion` để ngăn kết quả mở share trước ghi đè share mới, nhưng **chưa** tự bind SessionState với vòng đời NavGraph. Bản triển khai thực phải gọi `clearOnSessionChange()`/tạo lại owner khi đổi account, gắn session generation vào state và **không render Content nếu session hiện hành không khớp**. Không coi `clearOnSessionChange()` từ UI là lớp bảo mật duy nhất; backend vẫn phải từ chối tài nguyên ngoài grant.

Compose nhận state và callback:

```kotlin
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SharedNoteRoute(
    viewModel: SharedNoteViewModel,
    currentAccountId: String,
    currentGeneration: Long
) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    when (val item = state) {
        SharedNoteUiState.Loading ->
            CircularProgressIndicator()

        SharedNoteUiState.SignInRequired ->
            Text("Vui lòng đăng nhập để mở chia sẻ.")

        SharedNoteUiState.AccessDenied ->
            Text(
                "Bạn không có quyền xem hoặc ghi chú " +
                    "đã không còn được chia sẻ."
            )

        SharedNoteUiState.Unavailable ->
            Text("Không thể kiểm tra quyền. Hãy thử lại.")

        SharedNoteUiState.SessionChanged ->
            Text("Phiên đã thay đổi. Hãy mở lại ghi chú.")

        is SharedNoteUiState.Content -> {
            if (
                item.recipientAccountId != currentAccountId ||
                item.generation != currentGeneration
            ) {
                Text("Phiên đã thay đổi.")
            } else {
                Text(item.title)
                Text(item.body)
            }
        }
    }
}
```

**Không rò rỉ nội dung qua error UI:** không render `errorBody().string()`, raw `Throwable.message` hoặc title của N02 trong màn báo AccessDenied.

### Navigation: đường dẫn không phải giấy phép

`navController.navigate("shared/$shareId")` chỉ chuyển màn. Deep link `app://notes/shared/{shareId}` do một ứng dụng khác gửi đến vẫn phải đi qua **session + server grant**. Không tự truyền `ownerAccountId=A` hoặc `role=READ` qua route rồi tin đó là quyền.

## 15. Đăng xuất A, đăng nhập B: đừng để ViewModel/Room cũ phơi dữ liệu

Một thiết bị có thể từng đăng nhập A và lưu N02 trong Room (ghi chú sở hữu). Sau khi A logout, B login:

- Màn B **không được dùng DAO lấy tất cả notes không lọc account**.
- ViewModel A cần bị loại khỏi owner/back stack có dữ liệu nhạy cảm theo chính sách.
- Một `StateFlow` đang giữ N02 của A không được render trong phiên B.
- WorkManager của A không được lấy token B để upload hoặc download.
- GET response bắt đầu dưới A mà trở lại sau khi B login không được ghi cache/đưa UI B.
- Nếu lưu nhiều tài khoản, phải có phân vùng dữ liệu hoặc encryption/lock policy phù hợp; accountId là key lọc dữ liệu, **không phải một quyền tự thân**.

### Flow theo account

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

sealed interface ActiveAccount {
    data object SignedOut : ActiveAccount
    data class SignedIn(
        val accountId: String
    ) : ActiveAccount
}

fun observeReceivedNotesForActiveAccount(
    account: Flow<ActiveAccount>,
    dao: SharedNoteCacheDao
): Flow<List<SharedNoteCacheEntity>> =
    account.flatMapLatest { active ->
        when (active) {
            ActiveAccount.SignedOut ->
                flowOf(emptyList())
            is ActiveAccount.SignedIn ->
                dao.observeForRecipient(active.accountId)
        }
    }
```

**Giới hạn:** Flow trên cách ly account trong local DB nhưng **chưa áp đặt thời hạn grant**. Đừng cho phép offline read qua Flow này nếu chính sách yêu cầu xác minh quyền online. Khi đăng xuất, root UI nên chuyển sang màn SignedOut/Loading chứ không đơn giản hiện một danh sách rỗng và giữ back stack A.

## 16. Mạng mất và quyền bị thu hồi: sự thật khó của cache offline

Giả sử B đã mở N01 khi đang có quyền. B mất mạng. A thu hồi quyền trên backend ngay sau đó.

**B không thể biết ngay về việc thu hồi nếu thiết bị không kết nối được server.** Điều này không phải một lỗi Kotlin mà là giới hạn thông tin trong hệ thống phân tán.

| Chính sách | B offline sau khi từng xem N01 | Ưu / nhược |
| --- | --- | --- |
| Online revalidation mỗi lần mở | Không mở cache khi không xác minh được | Thu hồi nhanh hơn khi có mạng; giảm trải nghiệm offline |
| Cho đọc cache trong thời hạn lease | Có thể đọc tới khi lease hết hạn | Hỗ trợ offline; revoke không tức thời |
| Cho cache vô thời hạn | Vẫn đọc được N01 rất lâu | Không phù hợp mục tiêu thu hồi mạnh |
| Không lưu cache nội dung chia sẻ | Không đọc khi offline và app đóng | Giảm dữ liệu lưu; mất tính năng offline chia sẻ |

### Cần phát biểu yêu cầu đúng

Nên viết tiêu chí kỹ thuật như:

> “Sau khi backend ghi nhận revoke, **mọi request đọc mới đến server** của B đều bị từ chối. Android không mở bản cache N01 trong phiên có thể kiểm tra quyền theo chính sách; bản đã tải trước revoke không được bảo đảm thu hồi khỏi mọi nơi.”

Không nên hứa:

> “A bấm Thu hồi thì mọi nội dung N01 lập tức biến mất khỏi điện thoại B ngay cả khi B không có Internet.”

Nếu doanh nghiệp yêu cầu xử lý bí mật theo mức nghiêm ngặt, cân nhắc không cho phép offline cache nội dung chia sẻ hoặc dùng lease ngắn, đồng thời công bố giới hạn copy/screenshot.

## 17. WorkManager: không gửi dữ liệu của tài khoản cũ bằng phiên mới

WorkManager có thể chạy khi UI đã đóng, sau khi Android chuyển từ A sang B hoặc sau restore.

Một command có cấu trúc:

```kotlin
data class SharedNoteWorkCommand(
    val commandId: String,
    val ownerAccountId: String,
    val noteId: String,
    val action: String
)

interface AccountTokenReader {
    suspend fun tokenFor(accountId: String): String?
}
```

Một hàm kiểm tra trước request:

```kotlin
sealed interface WorkerAuthResult {
    data class Ready(val token: String) : WorkerAuthResult
    data object NeedsSignIn : WorkerAuthResult
}

suspend fun resolveTokenForCommand(
    command: SharedNoteWorkCommand,
    tokenReader: AccountTokenReader
): WorkerAuthResult {
    val token = tokenReader.tokenFor(
        command.ownerAccountId
    ) ?: return WorkerAuthResult.NeedsSignIn

    return WorkerAuthResult.Ready(token)
}
```

**Đừng lấy `tokenFor(currentActiveAccount)` mà không xét owner thực.** Token B không có quyền thay token A cho một lệnh do A tạo.

Nếu B có quyền READ N01 nhưng Worker lại gửi `UPDATE N01`, backend vẫn phải từ chối vì B không có EDIT; UI disable nút Sửa chỉ là tiện ích UX.

### Đừng đưa dữ liệu bí mật vào WorkData

WorkManager input nên chứa `workId` hoặc ID queue an toàn để truy vấn Room, không chứa `accessToken`, toàn bộ note body hoặc một share capability token. Worker tra metadata, lấy credential theo đúng tài khoản và kiểm API authorization khi chạy.

**Thành công WorkManager khác thành công nghiệp vụ:** `Result.success()` có thể chỉ nói rằng lượt xử lý đã park một command vì 403; note không tự được coi là đã đồng bộ hoặc còn quyền chia sẻ.

## 18. Backend revoke, expiry và request đang bay

A thu hồi share `share-N01-B` lúc B đang GET hoặc download attachment. Cần quy định rõ **thời điểm** kiểm quyền:

- Request **bắt đầu sau revoke đã commit:** phải bị từ chối.
- Request **đã được authorize trước revoke** và đang truyền byte: có thể hoàn tất tùy cách server stream, cache/CDN và contract. Không hứa ngắt mọi byte đúng lúc.
- B mở URL download đã được cấp trước revoke: nếu URL là **signed URL còn hiệu lực**, nó có thể tiếp tục truy cập đến hết hạn hoặc cơ chế vô hiệu hóa riêng. Cần TTL ngắn và chính sách revoke đúng.
- B đã lưu N01 thành file: backend revoke không xóa file từ ứng dụng khác.

### Thu hồi không chỉ là UI bỏ nút

Một thao tác revoke đúng phải thay trạng thái grant ở **server** và áp dụng tới mọi endpoint. Nếu chỉ xóa dòng N01 khỏi danh sách của B nhưng `GET /v1/notes/N01` vẫn trả 200, quyền chưa bị thu hồi.

### Kiểm TOCTOU

**TOCTOU** (*time of check – time of use*) xảy ra khi server kiểm grant, rồi quyền thay đổi trước khi server thực hiện hành động. Với thao tác ghi/chia sẻ lại, cần kiểm và mutate trong một cơ chế transaction/locking/precondition phù hợp. Với đọc có stream dài, cân nhắc policy kiểm quyền tại thời điểm phát URL và vòng đời URL.

### Caching server/CDN

Đối với dữ liệu riêng tư, phải cấu hình cache headers, CDN/object storage và signed URL theo threat model. Đừng để response N01 dùng cache key chỉ theo URL mà không phân biệt quyền, rồi trả lại cho user C. Cân nhắc `Cache-Control: private` hoặc `no-store` phù hợp và thiết kế không cache shared private data ở public CDN nếu không có keying/ủy quyền đúng.

**Header cache không thay thế kiểm backend authorization**, cũng không xóa byte người nhận đã lưu.


## 19. Chia sẻ file qua Android Sharesheet: chỉ cấp URI của bản xuất đã chọn

Trong một ứng dụng sổ tay, A có thể chủ động xuất N01 thành file để gửi qua ứng dụng Android khác. Đây là **một lần giao dữ liệu cho ứng dụng nhận**; nó không giống grant N01 cho tài khoản B trên server.

### Sai: chia sẻ đường dẫn private hoặc cả database

Không làm những việc sau:

```kotlin
// Sai: đường dẫn private không phải một giao diện cấp quyền an toàn.
val wrongPath = "/data/user/0/com.example.notebook/databases/notebook.db"

// Sai: xuất nguyên Room database để chia sẻ một ghi chú.
val wrongFile = java.io.File(wrongPath)

// Sai: truyền đường dẫn file:// raw qua Intent.
// Với Android mới, cách này còn có thể bị chặn.
```

Người dùng chọn chia sẻ N01 thì **chỉ có dữ liệu N01 theo chính sách export** được xuất. Không copy toàn bộ notebook, outbox, token, attachment không liên quan hoặc note N02/N03 vào file tạm.

### Manifest: FileProvider không exported và cho phép cấp URI tạm

Ví dụ `AndroidManifest.xml`:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.sharedexports"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/share_file_paths" />
</provider>
```

Lưu ý `${applicationId}` trong snippet được Gradle/manifest merger xử lý như biến thay thế khi cấu hình tương ứng. Đừng điền tên authority khác với tên dùng trong Kotlin.

Ví dụ `res/xml/share_file_paths.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="shared_exports"
        path="share_exports/" />
</paths>
```

Chỉ vùng `files/share_exports/` được ánh xạ làm export; **không** cấu hình root path cho toàn bộ `files/`, `databases/` hoặc một đường rất rộng chỉ để “khỏi lỗi URI”.

Một đường cấu hình rộng không tự trao mọi file cho recipient, vì Android còn kiểm **quyền URI cụ thể**. Nhưng nó **mở rộng bề mặt** khi có lỗi cấp URI hoặc lộ URI về sau. Thu hẹp provider paths giúp giảm hậu quả.

### Tạo đúng một file xuất từ nội dung đã chọn

```kotlin
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File
import java.util.UUID

fun shareOneApprovedNoteText(
    activity: Activity,
    approvedExportText: String
) {
    // approvedExportText phải là dữ liệu ĐÚNG ghi chú được phép
    // xuất, đã được Repository/flow xác nhận trước đó.
    val dir = File(activity.filesDir, "share_exports")
    check(dir.isDirectory || dir.mkdirs())

    val file = File(
        dir,
        "note-" + UUID.randomUUID().toString() + ".txt"
    )
    file.writeText(approvedExportText, Charsets.UTF_8)

    val uri = FileProvider.getUriForFile(
        activity,
        activity.packageName + ".sharedexports",
        file
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            activity.contentResolver,
            "Selected note",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    val chooser = Intent.createChooser(
        send,
        "Chia sẻ ghi chú đã chọn"
    )
    chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    activity.startActivity(chooser)
}
```

**Điều kiện trước khi gọi hàm:**

- A là người thực sự được phép xuất **đúng N01**; nếu B là recipient READ thì policy export phải được backend xác nhận nếu đây là chức năng được quản lý bởi dịch vụ.
- `approvedExportText` chỉ gồm những trường được phép xuất. Không lấy `SELECT * FROM notes` rồi serialize toàn bộ database.
- N02/N03 không nằm trong file N01, kể cả metadata hoặc nội dung attachment.
- File export có thể còn sau khi Sharesheet đóng, nên ứng dụng cần chính sách **dọn file nhạy cảm** và xử lý trường hợp app chết. Không tự xóa ngay khi `startActivity()` trả về, vì ứng dụng nhận có thể chưa đọc xong.
- Nếu dùng URI cho ảnh/PDF, MIME type và format phải phản ánh đúng dữ liệu; đừng dùng `text/plain` cho file PDF rồi kỳ vọng mọi ứng dụng đọc được.
- Không dùng `FLAG_GRANT_WRITE_URI_PERMISSION` khi chỉ chia sẻ để đọc và không cấp prefix URI grant không cần thiết.

### FileProvider không hạn chế việc bên nhận sao chép nội dung

Khi ứng dụng nhận đã được cấp `FLAG_GRANT_READ_URI_PERMISSION` và đọc file, nó có thể sao chép dữ liệu sang vùng lưu trữ của mình. Thu hồi grant hoặc xóa file tạm **không xóa bản sao đã nhận**.

Đây là ranh giới bảo mật cần được công bố với người dùng; không hứa “gửi file cho người nhận nhưng họ không thể lưu”.

## 20. Kiểm tra FileProvider bằng một ứng dụng khác, không cùng UID

Một test trong **chính ứng dụng sổ tay** có thể mở file private qua quyền của app, nên **không chứng minh** ứng dụng nhận bị giới hạn.

### Test tích hợp liên ứng dụng

Dùng một app test riêng có package name/UID khác:

1. App A tạo hai file xuất giả: `export-N01.txt` và `export-N02.txt` bên trong vùng FileProvider.
2. App A chỉ gửi **URI N01** bằng `ACTION_SEND` với quyền READ tạm.
3. App test nhận URI N01, mở `ContentResolver.openInputStream(uriN01)`; phải đọc được **đúng nội dung N01**.
4. App test cố mở URI file N02 khi **không** được cấp grant N02; phải bị từ chối theo chính sách/provider.
5. App test thử một URI trỏ tới database hoặc đường traversal; không được đọc.
6. App test không được mở N02 chỉ vì N01 và N02 cùng folder provider XML.
7. Sau khi grant hết hiệu lực theo lifecycle/policy, thử lại và kiểm quyền còn/không còn như kỳ vọng.

### Test code ở ứng dụng nhận

```kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.InputStream

fun readGrantedUri(
    resolver: ContentResolver,
    uri: Uri
): ByteArray {
    val stream: InputStream = requireNotNull(
        resolver.openInputStream(uri)
    )
    return stream.use { it.readBytes() }
}
```

Đoạn này **chỉ** minh họa thao tác đọc một URI đã được cấp. Với file lớn, dùng streaming/bộ đệm giới hạn, không đọc toàn bộ `readBytes()` trong UI thread. App nhận cần xử lý `SecurityException` và `FileNotFoundException` theo contract.

### Điều không thể chứng minh bằng unit test đơn giản

- Fake `ContentResolver` luôn ném `SecurityException` không chứng minh Android FileProvider thật đang an toàn.
- Cùng process/cùng UID thường có đặc quyền khác recipient.
- Chỉ nhìn file_paths.xml mà không thử URI ngoài phạm vi chưa đủ.
- Không nên thử cấp grant cho tất cả ứng dụng cài sẵn để “cho chắc”; cấp riêng ứng dụng người dùng chọn/chooser theo URI hẹp.

## 21. Deep link, lời mời và quyền ở thời điểm mở

Một deep link có thể chứa `shareId`:

```text
https://notes.example/shares/share-N01-B
```

Nếu share thuộc cơ chế **theo tài khoản**, link chỉ là **đường dẫn đến tài nguyên**. Khi B mở:

1. App xác định có session B hợp lệ hay chưa.
2. Không truyền `accountId=B` trong URL rồi cho đó là chứng nhận.
3. Repository dùng token B gọi backend.
4. Backend kiểm share tồn tại, đúng B, ACTIVE, role và expiry.
5. Chỉ khi được xác nhận, app mới hiển thị N01.

Nếu C copy link của B và mở, **không được thấy N01** chỉ vì share ID hợp lệ. Nếu A thu hồi quyền, link cũ phải hết tác dụng đối với request mới.

### Link công khai là một cơ chế khác

Nếu link mang **bearer capability token** đủ để đọc N01 mà không cần đăng nhập, cần threat model riêng:

- Token có độ ngẫu nhiên đủ lớn và không dễ đoán.
- Có expiry/revoke cụ thể.
- Không gửi token trong analytics, crash report, log, ảnh chụp màn hình hoặc referrer ngoài dự kiến.
- Tránh để crawler/link preview tiết lộ nội dung.
- Xác định cho phép chia sẻ tiếp hoặc giới hạn số lượt đọc như thế nào.
- Không quảng cáo “chỉ B được đọc” nếu bất kỳ ai có URL secret cũng được đọc.

**Đề bài hiện tại chọn chia sẻ theo tài khoản**, nên không dùng link công khai như một giải pháp thay thế kiểm B/C.

### Thông báo chứa gì?

Notification nên hiển thị thông điệp kiểm soát như “Bạn có một ghi chú được chia sẻ” thay vì đưa toàn bộ body N01 vào notification có thể hiện trên màn khóa. Khi bấm notification, điều hướng và revalidate quyền; notification cũ không phải bằng chứng grant hiện còn.

## 22. Unit test chính sách: B có N01 nhưng không có N02/N03

Một hàm thuần giúp kiểm quy tắc trước khi tích hợp backend. Nó là **mô hình policy**, không thay thế authorization enforcement trong dịch vụ thật.

```kotlin
data class NotePolicyRecord(
    val noteId: String,
    val ownerAccountId: String
)

data class SharePolicyRecord(
    val noteId: String,
    val ownerAccountId: String,
    val recipientAccountId: String,
    val role: ShareRole,
    val status: ShareStatus,
    val expiresAtMillis: Long?,
    val revokedAtMillis: Long?
)

fun mayReadNote(
    principalAccountId: String,
    note: NotePolicyRecord,
    grants: List<SharePolicyRecord>,
    nowMillis: Long
): Boolean {
    if (principalAccountId == note.ownerAccountId) {
        return true
    }

    return grants.any { grant ->
        grant.noteId == note.noteId &&
            grant.ownerAccountId == note.ownerAccountId &&
            grant.recipientAccountId == principalAccountId &&
            grant.status == ShareStatus.ACTIVE &&
            grant.revokedAtMillis == null &&
            (
                grant.expiresAtMillis == null ||
                    grant.expiresAtMillis > nowMillis
            ) &&
            grant.role in setOf(
                ShareRole.READ,
                ShareRole.EDIT
            )
    }
}
```

Unit test với dữ kiện A/B/C:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SharedNotePolicyTest {
    private val n01 = NotePolicyRecord("N01", "A")
    private val n02 = NotePolicyRecord("N02", "A")
    private val n03 = NotePolicyRecord("N03", "A")

    private val now = 1_000L

    private val grants = listOf(
        SharePolicyRecord(
            noteId = "N01",
            ownerAccountId = "A",
            recipientAccountId = "B",
            role = ShareRole.READ,
            status = ShareStatus.ACTIVE,
            expiresAtMillis = null,
            revokedAtMillis = null
        ),
        SharePolicyRecord(
            noteId = "N03",
            ownerAccountId = "A",
            recipientAccountId = "C",
            role = ShareRole.READ,
            status = ShareStatus.ACTIVE,
            expiresAtMillis = null,
            revokedAtMillis = null
        )
    )

    @Test
    fun recipientB_canReadOnlyN01() {
        assertTrue(mayReadNote("B", n01, grants, now))
        assertFalse(mayReadNote("B", n02, grants, now))
        assertFalse(mayReadNote("B", n03, grants, now))
    }

    @Test
    fun recipientC_doesNotInheritBGrant() {
        assertFalse(mayReadNote("C", n01, grants, now))
        assertFalse(mayReadNote("C", n02, grants, now))
        assertTrue(mayReadNote("C", n03, grants, now))
    }

    @Test
    fun sameNoteIdFromAnotherOwnerDoesNotInheritGrant() {
        val anotherOwnersN01 = NotePolicyRecord(
            noteId = "N01",
            ownerAccountId = "D"
        )

        assertFalse(
            mayReadNote("B", anotherOwnersN01, grants, now)
        )
    }

    @Test
    fun ownerCanReadAllOwnNotes() {
        assertTrue(mayReadNote("A", n01, grants, now))
        assertTrue(mayReadNote("A", n02, grants, now))
        assertTrue(mayReadNote("A", n03, grants, now))
    }

    @Test
    fun revokedOrExpiredGrantDeniesNewRead() {
        val revoked = grants.first().copy(
            status = ShareStatus.REVOKED,
            revokedAtMillis = 900L
        )

        val expired = grants.first().copy(
            expiresAtMillis = now
        )

        assertFalse(
            mayReadNote("B", n01, listOf(revoked), now)
        )
        assertFalse(
            mayReadNote("B", n01, listOf(expired), now)
        )
    }

    @Test
    fun pendingInvitationDoesNotGrantRead() {
        val pending = grants.first().copy(
            status = ShareStatus.PENDING_INVITATION
        )
        assertFalse(
            mayReadNote("B", n01, listOf(pending), now)
        )
    }
}
```

### Kết quả có ý nghĩa gì?

Những test này chứng minh **hàm Kotlin minh họa** áp dụng grant theo note và recipient đúng với dữ kiện. Chúng **chưa** chứng minh endpoint backend thật dùng cùng hàm/SQL, chưa chứng minh CDN, attachment, export hoặc HTTP permissions đúng.

**Phải có kiểm thử HTTP với backend thật ở môi trường test** để trả lời đề bài “B không đọc được N02” bằng bằng chứng độc lập với UI.

### Thử cả role READ

Trong unit test bổ sung `mayEditNote()` hoặc kiểm `canDo(ShareRole.READ, UPDATE_CONTENT)==false`. Một hệ thống chỉ kiểm quyền đọc mà không kiểm UPDATE vẫn có thể cho B ghi đè N01.

## 23. MockWebServer: chứng minh client xử lý 403/404 đúng, không chứng minh backend

MockWebServer rất tốt để kiểm Retrofit/Repository khi server từ chối.

### Fixture 200 rồi 403 rồi 404

```kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer

val server = MockWebServer()
server.start()

server.enqueue(
    MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """
            {
              "shareId": "share-N01-B",
              "ownerAccountId": "A",
              "noteId": "N01",
              "title": "Kế hoạch học Kotlin",
              "body": "Học Flow",
              "role": "READ",
              "serverRevision": 7,
              "expiresAtEpochMillis": null
            }
            """.trimIndent()
        )
)
server.enqueue(MockResponse().setResponseCode(403))
server.enqueue(MockResponse().setResponseCode(404))

// Trong test thực, tạo Retrofit với server.url("/"),
// fake VerifiedSessionReader thuộc B và Room in-memory.
// Cuối test: server.shutdown().
```

Hành vi cần kiểm:

- Response 200 N01 đi vào `SharedNoteOpenResult.Loaded` đúng `recipientAccountId=B`.
- Response 403/404 không trả `Content`; nếu cache có share đó thì xóa/khóa theo policy.
- Không đưa raw error body vào UI hoặc log.
- Kiểm `RecordedRequest.getHeader("Authorization")` thuộc **token thử của B** và path/ID phù hợp; không in token thật ra kết quả test.
- Khi session đổi B → C trong lúc request, `SessionChanged` và không hiển thị dữ liệu B ở màn C.
- Khi mạng timeout, trả `TemporarilyUnavailable`, không tự gọi cache đã được grant.

### Hạn chế tuyệt đối của MockWebServer

**Nếu bạn lập trình sẵn response 403 thì test nhận 403 không chứng minh backend có phân quyền.** Nó chỉ chứng minh Android client xử lý một response từ chối như mong muốn.

Để chứng minh “B không đọc N02”, phải gọi **backend staging/test thật** đã seed A/B/C và các grant tương ứng, hoặc kiểm logic authorization thực sự trong service bằng integration test.

## 24. Backend integration test: bằng chứng quan trọng nhất

Thiết lập môi trường kiểm thử có ba account **A/B/C** thật trong hệ thống test, lấy token được backend cấp bằng cơ chế xác thực test được phép.

Chuẩn bị:

1. A tạo N01 với marker `ONLY-N01-FOR-TEST`.
2. A tạo N02 với marker riêng `PRIVATE-N02-FOR-TEST`.
3. A tạo N03 với marker `ONLY-C-FOR-TEST`.
4. A cấp grant READ cho B ở N01, cấp grant READ cho C ở N03.
5. Không có grant nào cho B ở N02/N03.
6. Đảm bảo B không có quyền chủ sở hữu/tenant admin đặc biệt làm thay đổi dự kiến.

### Một contract test độc lập với màn hình Android

```kotlin
data class TestHttpResponse(
    val status: Int,
    val body: String
)

interface AuthorizedTestClient {
    // Implementation phải gửi token được backend cấp
    // cho principal B, không tự đặt X-Account-Id=B.
    suspend fun getNoteAs(
        account: String,
        noteId: String
    ): TestHttpResponse
}
```

Test skeleton (chạy với backend **test/staging**, không dùng dữ liệu production):

```kotlin
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SharedNoteBackendContractTest(
    private val http: AuthorizedTestClient
) {
    @Test
    fun B_cannotReadN02OrN03() = runBlocking {
        for (forbiddenId in listOf("N02", "N03")) {
            val result = http.getNoteAs(
                account = "B",
                noteId = forbiddenId
            )

            // Chọn 403 hoặc 404 theo policy backend.
            assertTrue(result.status in setOf(403, 404))

            // Không rò rỉ nội dung qua error body.
            assertFalse(
                result.body.contains("PRIVATE-N02-FOR-TEST")
            )
            assertFalse(
                result.body.contains("ONLY-C-FOR-TEST")
            )
        }
    }

    @Test
    fun ownerA_stillReadsOwnN02() = runBlocking {
        val result = http.getNoteAs("A", "N02")

        assertTrue(result.status in 200..299)
        assertTrue(
            result.body.contains("PRIVATE-N02-FOR-TEST")
        )
    }
}
```

**Đây là skeleton cần tích hợp test runner/backend fixture**: một class JUnit thông thường không tự inject được `AuthorizedTestClient` từ constructor nếu chưa có custom runner/DI. Trong dự án thật, tạo client ở `@Before` từ test environment đã cấu hình, hoặc dùng JUnit 5/Testcontainers theo stack backend. Không copy constructor rồi tuyên bố đã chạy test thành công.

### Điều kiện bổ sung để test là bằng chứng hợp lệ

- Token A/B/C phải **thật sự do backend test cấp**, không gửi chuỗi `"B"` trong header rồi giả đó là auth.
- Trước khi test deny, phải xác nhận fixture đã tạo và grant N01 cho B hoạt động; nếu mọi request đều 401 do token hỏng, test 403/404 sẽ không pass, nhưng nên kiểm thêm happy path.
- Không test trên tài khoản production, không ghi bí mật vào CI logs.
- Response bị từ chối không được chứa body, title, snippet, signed URL hoặc private metadata của N02/N03.
- Nếu backend chọn 404 cho mọi unauthorized, kiểm cả trường hợp tài nguyên **không tồn tại thật** để phát hiện oracle phân biệt tồn tại nếu policy yêu cầu che giấu.
- Test khác phải thử **edit/export/attachment/search/revoke/expiry**; deny GET một endpoint chưa đủ.

## 25. Kiểm thử nhiều endpoint bằng ma trận quyền

Ma trận tối thiểu trong staging:

| Principal | Tài nguyên / hành động | Kết quả mong đợi |
| --- | --- | --- |
| A | GET N01/N02/N03 | 2xx, đúng từng ghi chú |
| B | GET shared N01 | 2xx, chỉ N01 |
| B | GET N02 trực tiếp | 403/404; không có N02 data |
| B | GET N03 trực tiếp | 403/404; không có N03 data |
| C | GET N01 | 403/404 |
| C | GET shared N03 | 2xx, chỉ N03 |
| B | PUT/PATCH N01 | 403 theo READ role |
| B | DELETE N01 | 403 theo READ role |
| B | Manage grants N01 | 403 |
| B | GET attachment chỉ thuộc N02 | 403/404 |
| B | GET thumbnail N02 | 403/404 |
| B | Search với từ khóa chỉ có trong N02 | Không trả match/snippet N02 |
| B | Export notebook A | Không thể xuất N02/N03 |
| B | Deep link đến N02 | Không render N02 |
| B | GET N01 sau revoke commit | 403/404 trên request mới |
| B | GET N01 sau expiry | 403/404 |
| B | GET N01 khi lời mời chưa nhận | 403/404 theo contract |
| B | Request không token | 401/404 theo chính sách, không data |
| B | Token B hết hạn | 401/404 theo chính sách, không data |
| B | Đổi request `recipientAccountId=C` | Không kế thừa grant C |
| B | Dùng shareId của C ở N03 | 403/404, không có N03 |
| B | URL file N01 có TTL hết hạn | Không cấp nội dung qua URL đã hết hiệu lực |
| B | URI FileProvider chỉ cấp N01 | App nhận khác UID không đọc được N02 URI |

**Chọn status chính xác theo API contract**. Chẳng hạn 404 được dùng để che sự tồn tại; 401 thường nói chưa xác thực; 403 nói đã xác thực nhưng không đủ quyền. Không ép mọi API phải trả một mã duy nhất nếu có lý do privacy để khác.

### Kiểm metadata, không chỉ full body

Một test âm tính có thể kiểm:

```text
status ∈ {403,404}
body không chứa marker N02/N03
response không chứa URL tải/private filename
search không có snippet/ID/tổng số kết quả làm lộ N02
cache không thêm hàng B/N02
UI không render N02
```

Làm vậy tránh trường hợp GET được chặn nhưng response lỗi “Bạn không được đọc ghi chú 'Nhật ký riêng tư'” vô tình tiết lộ title.

## 26. Kiểm tra trường hợp race: thu hồi và đăng nhập lại

Có ba tình huống nên test riêng:

### Race A — GET bắt đầu trước revoke

A revoke trong khi GET của B đang truyền. Kết quả có thể phụ thuộc contract về thời điểm authorize; **không** coi việc đã gửi một vài byte trước revoke là chứng minh backend sai. Xác định mốc request và policy trước khi viết assertion.

### Race B — GET bắt đầu sau revoke

Khi transaction revoke **đã commit**, mọi **request đọc mới** của B phải bị từ chối theo contract. Đây là negative test quan trọng.

### Race C — B đăng xuất rồi C đăng nhập trước khi GET B trả về

Khi B mở N01, request vẫn đang chạy. B đăng xuất và C đăng nhập trước khi response tới.

**Kỳ vọng:**

- Repository/VM không gán body N01 từ response của B vào UI của C.
- Room cache chỉ ghi dưới B (nếu vẫn có ghi hợp lệ theo policy), không ghi dưới C.
- Root/NavGraph của C không được giữ nội dung nhạy cảm của B.
- Token C không được dùng để “retry request của B” mà không có quyền tương ứng.

Trong test có thể dùng fake `VerifiedSessionReader` tăng `generation` khi đổi user, kết hợp fake HTTP có `CompletableDeferred` để kiểm response đến muộn. Không dùng `Thread.sleep()` làm cơ chế kiểm soát race chính.

## 27. Log, lỗi và telemetry cũng cần lọc phạm vi

Khi B bị từ chối đọc N02, không nên ghi:

```kotlin
// Sai: có thể ghi cả title, URI, raw URL hoặc token.
Log.e(
    "Share",
    "B cannot read N02: " + response.errorBody()?.string()
)
```

Log an toàn hơn:

```text
event=SHARED_NOTE_ACCESS_DENIED
resourceKind=NOTE
operation=READ
failure=FORBIDDEN
```

Không tự động log note ID, share URL, attachment filename, full email hoặc bearer capability secret. Nếu hệ thống cần audit hành vi bị từ chối, tạo **audit log server có kiểm soát**, phân quyền/retention phù hợp, không đổ raw body vào analytics.

### UI error không được trở thành oracle

Ví dụ xấu:

```text
"N02 là ghi chú bí mật về sức khỏe của A. B không được xem."
```

Ví dụ tốt:

```text
"Không có quyền truy cập hoặc mục chia sẻ không còn tồn tại."
```

Một màn báo lỗi lý tưởng không tiết lộ N02 có tồn tại hay không nếu policy chọn che giấu tài nguyên.

### Không bảo vệ bằng obfuscation ID

Một ID UUID khó đoán có ích khi giảm đoán mò, nhưng **không thay thế access control**. Nếu B lấy được ID N02 từ log, ảnh chụp màn hình hoặc link, server vẫn phải từ chối vì thiếu grant.


## 28. Test trên Android: danh sách, deep link, Room và session switch

Kiểm thử backend xác định quyền ở dịch vụ; kiểm thử Android xác định **không hiển thị hoặc lưu nhầm nội dung** khi client nhận 403/404 hoặc đổi tài khoản.

### Màn danh sách

Khi B đã đăng nhập:

- Danh sách “Được chia sẻ với tôi” có N01.
- N02/N03 **không xuất hiện** trong danh sách, tìm kiếm, preview hoặc badge thống kê của B.
- Màn “Ghi chú của tôi” không lấy ghi chú sở hữu của A từ Room.
- Một item xuất hiện do dữ liệu local cũ phải bị loại khỏi UI theo policy khi session/grant thay đổi.

Không kết luận backend an toàn chỉ từ việc RecyclerView/LazyColumn thiếu một row; đó là kiểm thử đúng UX và phân vùng state.

### Kiểm thử Room scope theo recipient

Với schema ở mục 13, tạo hai bản cache khác nhau dưới cùng `shareId` nhưng recipient A/B nếu contract cho phép, rồi assert DAO query cho B không trả hàng của A. Kiểm thêm trường hợp **hai tài khoản cùng ID note nhưng khác owner** để không join nhầm.

```kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import android.content.Context
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

// DB test độc lập, sử dụng SharedNoteCacheEntity và DAO ở mục 13.
@androidx.room.Database(
    entities = [SharedNoteCacheEntity::class],
    version = 1,
    exportSchema = false
)
abstract class SharedNoteCacheTestDb :
    androidx.room.RoomDatabase() {
    abstract fun sharedNotes(): SharedNoteCacheDao
}

@RunWith(AndroidJUnit4::class)
class SharedNoteCacheIsolationTest {

    @Test
    fun B_doesNotReadCacheOfA() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        val db = Room.inMemoryDatabaseBuilder(
            context,
            SharedNoteCacheTestDb::class.java
        ).build()

        try {
            db.sharedNotes().upsert(
                SharedNoteCacheEntity(
                    recipientAccountId = "A",
                    shareId = "share-N02-A",
                    ownerAccountId = "A",
                    noteId = "N02",
                    title = "PRIVATE-N02-TEST",
                    body = "Only A",
                    role = "READ",
                    lastValidatedAtEpochMillis = 10L
                )
            )

            assertNull(
                db.sharedNotes().get(
                    recipientAccountId = "B",
                    shareId = "share-N02-A"
                )
            )
        } finally {
            db.close()
        }
    }
}
```

**Phạm vi:** test Room này xác minh điều kiện lọc DAO. Nó không thay kiểm tra **session B thực** hoặc quyền backend. Trong app production, không để API UI truyền tùy ý `recipientAccountId="A"` để vượt scope: Repository phải lấy account từ phiên đã xác minh và kiểm nó.

### UI automation cho deep link

1. Đăng nhập B.
2. Mở deep link N01 được chia sẻ → thấy nội dung N01 sau backend confirm.
3. Mở deep link trỏ N02 → thấy AccessDenied/Unavailable phù hợp, **không thấy title/body N02**.
4. Nhấn Back, mở N03 qua link C → vẫn không có N03.
5. Đăng xuất B, đăng nhập C khi request B đang chờ → không thấy body N01 do phiên B trả về muộn.
6. Đặt app về nền/mở lại → không tự mở cache share đã revoke.

**Không dùng screenshot chứa ghi chú người thật làm golden file**. Dùng dữ liệu marker giả để kiểm test mà không làm lộ note thực trong CI.

## 29. Một quy trình nghiệm thu thực tế, từng lớp

Khi chức năng chia sẻ đã được xây, người kiểm thử nên thực hiện theo thứ tự:

### Bước 1 — Seed dữ liệu và xác thực fixture

A tạo N01/N02/N03 trong backend **test**, với các marker riêng không trùng nhau. B và C có tài khoản test độc lập. Lấy token thật của B/C theo cơ chế auth của backend test. Kiểm A vẫn đọc được cả ba note.

### Bước 2 — Cấp grant chính xác

A chia sẻ N01 cho B với `READ`, N03 cho C với `READ`. Nếu có lời mời, thực hiện accept để grant ACTIVE. Không chia sẻ N02.

Xác minh server grant table hoặc admin test API cho đúng:

```text
share-N01-B: owner A, recipient B, note N01, ACTIVE, READ
share-N03-C: owner A, recipient C, note N03, ACTIVE, READ
N02       : không có grant cho B/C
```

### Bước 3 — Positive test

Với token B, GET N01 qua endpoint đúng → 2xx, response chỉ chứa nội dung được phép; không trả toàn bộ notebook A. Với C, GET N03 → 2xx.

Nếu cả positive test cũng 401 do token hỏng, **không** được coi các negative test là chứng minh phân quyền đã đúng.

### Bước 4 — Negative test độc lập UI

Với token B, gửi GET trực tiếp N02/N03, thử ID/URL, search, attachment, thumbnail và export. Kiểm response denial và **không chứa metadata riêng tư**.

Thử B ghi/sửa N01 và quản lý grant → deny vì chỉ READ.

### Bước 5 — Revocation và thời gian

A revoke N01 cho B, đợi backend xác nhận revoke commit. Gửi một request GET **mới**, xác nhận deny. Lặp với grant hết hạn và lời mời chưa accept theo contract.

Đối với CDN/signed URL, kiểm TTL và ràng buộc tài nguyên thay vì chỉ kiểm endpoint tạo URL.

### Bước 6 — Android/Room/WorkManager

Kiểm Compose không hiện N02/N03; deep link không bypass auth; response đến muộn sau switch không làm lộ state; Room scope đúng recipient; WorkManager không dùng token B cho command A.

### Bước 7 — FileProvider và Sharesheet

Dùng ứng dụng test **khác UID** nhận URI N01. Xác nhận có thể đọc đúng file N01, nhưng không mở được URI file N02 nếu chưa có grant. Đừng nhầm bài test liên ứng dụng này với test quyền backend của tài khoản B.

### Bước 8 — Ghi nhận bằng chứng

Với từng ca, lưu **mã test, principal thử, resource kind, hành động, status và kết quả pass/fail**. Tránh lưu token, body N02, signed URL hoặc tệp riêng tư vào báo cáo test. Có thể dùng ID giả N01/N02/N03 và dữ liệu tổng hợp.

**Kết luận có căn cứ chỉ khi các đường truy cập trong phạm vi đã được kiểm.** Không thể từ một unit test Kotlin suy ra “hệ thống không bao giờ rò rỉ ghi chú”.

## 30. Bài thực hành: B được xem N01, không được xem N02/N03

### Dữ kiện cố định

Dự án ứng dụng sổ tay Android có những dữ kiện sau:

| Đối tượng | Dữ kiện |
| --- | --- |
| Tài khoản A | Chủ sở hữu **N01**, **N02**, **N03** |
| Tài khoản B | Có session backend hợp lệ, được chia sẻ **N01 READ** |
| Tài khoản C | Có session backend hợp lệ, được chia sẻ **N03 READ** |
| N01 | Tiêu đề “Kế hoạch học Kotlin”, attachment **F11** |
| N02 | Tiêu đề “Nhật ký riêng tư”, attachment **F22** |
| N03 | Tiêu đề “Ghi chú công việc”, không có attachment |
| Grant B | `share-N01-B`: N01, B, READ, ACTIVE, chưa hết hạn |
| Grant C | `share-N03-C`: N03, C, READ, ACTIVE, chưa hết hạn |
| Trạng thái N02 | Không có grant cho B hoặc C |
| Server | Xác thực bằng token và kiểm per-object/per-action; deny bằng 403 hoặc 404 không tiết lộ nội dung |
| Cache Android | Chỉ hiển thị shared note sau revalidation online theo policy mặc định của bài |
| Bản sao đã tải | Người nhận có thể tự lưu/sao chép những byte đã đọc trước khi revoke |

**Mỗi câu A–L dưới đây độc lập**; sử dụng dữ kiện ban đầu, ngoại trừ thay đổi được nêu riêng trong chính câu đó. Không cộng dồn việc revoke/đổi account giữa các câu.

### Câu A — đường chia sẻ đúng

B mở `share-N01-B` với token B. Backend kiểm principal và grant còn hiệu lực. B có thể đọc N01 không? Có thể dùng cùng grant để đọc N02 không?

### Câu B — biết ID của N02

B tự tạo request `GET /v1/notes/N02` hoặc sửa deep link N01 thành N02. UI không có nút N02. Chỉ việc ẩn nút đã chứng minh quyền chưa? Server cần trả gì?

### Câu C — share ID của người khác

B sao chép link `share-N03-C` do C nhận. Nếu đó là chia sẻ **theo tài khoản** chứ không phải bearer capability, backend có được trả body N03 cho B không?

### Câu D — attachment ID bị đoán

B đang đọc N01, thay attachment F11 thành F22 trong request tải. F22 thuộc N02. Có được cho tải F22 chỉ vì B được đọc **một** ghi chú của A không?

### Câu E — READ không phải EDIT

B sửa body N01 và gọi `PUT /v1/notes/N01`. B có `READ` nhưng không có `EDIT`. Backend phải xử lý thế nào?

### Câu F — dữ liệu N02 trong search

B tìm từ khóa chỉ có ở body N02. Endpoint GET N02 đã deny, nhưng search vẫn trả title/snippet N02. Chức năng chia sẻ đã đạt yêu cầu chưa?

### Câu G — thu hồi quyền

A thu hồi grant B cho N01, backend đã commit. Sau đó B gửi **GET mới**. Kết quả cần là gì? Nếu B đã chụp ảnh N01 trước khi revoke, app có xóa ảnh đó được không?

### Câu H — B offline khi bị revoke

B đã đọc N01, rồi mất mạng. A revoke quyền trên server. Có thể bảo đảm B nhận revoke ngay trong lúc offline không? Với chính sách **online revalidation** của bài, ứng dụng B nên làm gì khi mở N01 lại?

### Câu I — đổi tài khoản trên cùng máy

A từng đăng nhập cùng thiết bị và Room có N02. A logout, B login. Một Flow chưa đổi scope vẫn emit N02. B có được thấy N02 không? Cần sửa tầng nào?

### Câu J — response đến muộn

B mở N01, request đang chờ; người dùng logout B, login C; response N01 đến sau. UI của C có được hiện N01 không? Cần kiểm thông tin gì?

### Câu K — xuất file qua Sharesheet

A xuất **chỉ nội dung N01** thành URI FileProvider rồi cho một app Android khác đọc. App nhận cố suy đoán URI N02. Phải dùng loại test nào để xác minh không đọc được N02, và liệu A có thể bảo đảm người nhận không sao chép file N01?

### Câu L — MockWebServer trả 403

Một unit test dựng MockWebServer với response 403 cho `GET N02`, app hiển thị AccessDenied. Test đó đã chứng minh backend thật an toàn chưa? Cần thêm bằng chứng nào?

## 31. Đáp án tự đối chiếu

| Câu | Đáp án đúng |
| --- | --- |
| **A** | **Có** thể đọc N01 vì principal B có ACTIVE READ grant cho N01. **Không** dùng được grant N01 để đọc N02; quyền là **per-object**, không mở cả notebook A. |
| **B** | **Chưa** chứng minh bảo mật. Backend phải kiểm token B với N02 và từ chối bằng 403/404 theo contract, response không mang title/body/metadata bí mật của N02. |
| **C** | **Không**. Share ID không tự cấp quyền; principal B không phải recipient của grant N03. Nếu là public bearer link, đó là cơ chế khác với lời hứa “chỉ C đọc”. |
| **D** | **Không**. Kiểm cả quyền đọc parent note và attachment thuộc đúng N01. F22 thuộc N02, nên deny dù B có N01. |
| **E** | Từ chối UPDATE vì B chỉ có READ; client disable nút là chưa đủ. Backend kiểm action-level authorization cho PUT/PATCH. |
| **F** | **Chưa đạt**: search đã rò rỉ N02 qua metadata/snippet. Filter kết quả trước khi serialize, kiểm cả counts/preview theo policy. |
| **G** | GET mới sau revoke commit phải bị deny. **Không thể** bảo đảm xóa ảnh/bản sao N01 mà B đã lưu trước đó. |
| **H** | Không thể biết revoke ngay khi offline. Chính sách của bài **không mở shared cache nếu không revalidate được**; hiển thị “Không thể kiểm tra quyền truy cập lúc này”. Có thể chọn lease khác nếu sản phẩm chấp nhận giới hạn revoke. |
| **I** | **Không**. Backend vẫn cần deny B/N02; local phải sửa ViewModel/StateFlow/Room DAO theo account, dọn Nav/back stack và session generation, không để cache A vào UI B. |
| **J** | **Không**. Kiểm accountId, session generation và request version trước khi cache/render, hủy hoặc loại response stale và đổi Nav owner theo session. |
| **K** | Test với **app khác UID** để kiểm URI grants. App nhận chỉ được đọc file N01 được cấp URI; không được mở sibling N02. **Không thể** ngăn app nhận đã đọc sao chép N01 bằng một URI permission đơn thuần. |
| **L** | **Chưa**. MockWebServer chỉ xác nhận Android xử lý 403 tốt. Cần backend integration test với token B thật của môi trường test và A/B/C/N01/N02/N03 đã seed, kiểm trực tiếp các endpoint cùng body/metadata denial. |

### Bài tập lập trình

Từ các ví dụ đã học, hãy bổ sung:

1. **Authorization policy test:** test B chỉ đọc N01, C chỉ đọc N03, A đọc cả ba, grant revoked/expired/pending bị deny.
2. **Backend contract test:** truy cập GET N02 bằng token B từ test backend thật; kiểm 403/404 và không lộ marker N02.
3. **Attachment test:** token B + parent N01 + attachment F22 phải bị từ chối vì F22 thuộc N02.
4. **Search/export test:** dữ liệu N02/N03 không xuất hiện trong kết quả/trong file export của B.
5. **Room test:** account B không query được cache recipient A; kiểm database đúng khóa tổng hợp.
6. **ViewModel race test:** response B đến sau lúc session đã đổi C thì không render N01 của B.
7. **Revocation test:** sau backend commit revoke, request mới bị deny; cache local được khóa theo policy.
8. **FileProvider test:** dùng app test package khác UID, chỉ grant URI export N01, mở URI N02 bị từ chối.
9. **WorkManager test:** worker của account A không lấy token B để gửi lệnh.
10. **Security logging test:** response 403 không đưa body riêng tư, URL share secret hoặc token vào log/analytics.

**Tiêu chí đạt:** B đọc được N01 ở những đường được phép nhưng không nhận bất kỳ byte nội dung/preview/attachment của N02/N03 qua hệ thống được kiểm thử; các lỗi auth, offline và session switch không làm rò rỉ dữ liệu.

## 32. Những lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ ẩn N02 khỏi LazyColumn | B vẫn có thể gọi API N02 trực tiếp | Backend kiểm mỗi request/tài nguyên |
| Coi noteId khó đoán là bảo mật | Lộ ID là vượt phạm vi | Object-level authorization |
| Coi shareId ngẫu nhiên luôn là giấy phép | B dùng shareId C | Bind shareId với recipient và token |
| Lấy recipientAccountId từ query do client truyền | Có thể giả account C | Dùng principal từ backend auth context |
| Chia sẻ cả notebook theo owner khi chỉ chọn N01 | Rò rỉ N02/N03 | Grant theo noteId |
| READ mặc định có EDIT/DELETE | B thay/xóa N01 | Action-level policy |
| Chỉ bảo vệ GET, quên search | Rò rỉ snippet/title N02 | Filter mọi endpoint |
| Attachment dùng ID đơn không kiểm parent | B lấy F22 của N02 | Kiểm parent note + quyền |
| Signed URL rất lâu, revoke không invalidate | B tải file sau khi bị thu hồi | TTL ngắn và revoke strategy |
| Search trả tổng số note private | Rò rỉ metadata | Kiểm counts theo policy |
| Deep link được coi là authenticated | Có link là xem nội dung | Session + server grant trước khi mở |
| Cấu hình FileProvider quá rộng | Lộ URI ngoài vùng cần chia sẻ | Paths hẹp, grant từng URI |
| Intent cấp WRITE/PREFIX không cần | Vượt khả năng chỉ đọc | Chỉ cấp READ tạm cho URI đã chọn |
| Chia sẻ Room DB để xuất một note | Rò rỉ token/note khác/outbox | Tạo file export chỉ chứa note được chọn |
| Test FileProvider cùng UID | Không chứng minh giới hạn bên nhận | App test khác package/UID |
| Dùng cache B khi server GET trả 403 | B tiếp tục xem note bị thu hồi | Khóa/xóa cache theo policy |
| Hứa revoke tức thì khi B offline | Yêu cầu không thể bảo đảm | Online check hoặc lease có giới hạn |
| Dùng token active cho mọi WorkManager job | Job A có thể dùng token B | Token theo command owner |
| Giữ ViewModel A trong back stack B | Rò rỉ dữ liệu local | Scope UI/Nav theo phiên |
| Chỉ test MockWebServer trả 403 | Không biết backend thật có authorize | Backend integration test |
| Log response lỗi có private title | Lộ N02 qua chẩn đoán | SafeDiagnostic allowlist |
| Assert 401 là deny 403 | Test token hỏng, không kiểm authz | Xác nhận positive token B trước |
| Test dữ liệu production | Rủi ro và thiếu lặp lại | Fixture tổng hợp A/B/C |
| Không kiểm expiry/revoke | Link cũ có thể còn truy cập | Negative tests sau state transition |

## 33. Checklist trước khi đánh dấu tính năng đạt yêu cầu

- [ ] Đã định nghĩa rõ cơ chế share theo account, không nhầm với public bearer link.
- [ ] Backend lấy principal từ token đã xác minh.
- [ ] Grant chứa owner, recipient, note, role, status, expiry, revoke.
- [ ] Chỉ owner/người được ủy quyền tạo grant theo policy.
- [ ] B có quyền READ N01, không có quyền trên N02/N03.
- [ ] B có thể mở N01 qua endpoint đúng và nhận chỉ nội dung được phép.
- [ ] B không đọc N02/N03 qua URL/ID tự tạo, không chỉ dựa trên UI.
- [ ] 403/404 không rò rỉ title/body/snippet/metadata riêng tư.
- [ ] Search, danh sách, count, attachment, thumbnail, export, history và realtime đều áp dụng scope.
- [ ] B không sửa/xóa N01 khi grant chỉ READ.
- [ ] ShareId của C không cấp quyền cho B.
- [ ] Lời mời pending/expired/revoked bị từ chối theo policy.
- [ ] Sau revoke commit, request đọc **mới** bị từ chối.
- [ ] Signed URLs/CDN có TTL và kiểm đúng object, không mở N02.
- [ ] Deep link không được dùng như giấy phép truy cập.
- [ ] Room cache có khóa recipient và không trộn A/B/C.
- [ ] UI không hiển thị response từ session generation cũ.
- [ ] Chính sách offline cache minh bạch về giới hạn revocation.
- [ ] WorkManager lấy token đúng account của command.
- [ ] WorkData và logs không chứa bearer secret, token hay note body.
- [ ] Android FileProvider được cấu hình không exported, path hẹp và grant URI READ tạm.
- [ ] File export chỉ chứa đúng ghi chú được người dùng chọn.
- [ ] Test URI N02 từ app Android khác UID bị từ chối.
- [ ] Người dùng được thông tin rằng bên nhận có thể lưu/copy dữ liệu đã xem.
- [ ] Có unit tests cho policy và role.
- [ ] Có client tests với MockWebServer cho denial và account switch.
- [ ] Có integration tests **với backend thật trong môi trường test** cho N01/N02/N03.
- [ ] Có tests revoke/expiry, search, attachment, export và response không lộ metadata.
- [ ] Có test đa phiên A → B và B → C trên một thiết bị.
- [ ] Có bằng chứng pass/fail dùng dữ liệu giả, không lưu token/ghi chú thật.
- [ ] Không kết luận “đã bảo mật toàn diện” chỉ dựa vào một ca GET 403.

## 34. Ghi nhớ

- **Phạm vi chia sẻ phải được enforced ở backend theo principal + resource + action.** UI ẩn N02 là đúng trải nghiệm nhưng không thay kiểm quyền.
- **B chỉ có READ trên N01** thì không được xem N02/N03, không tự sửa N01 và không tải F22 nếu F22 thuộc N02.
- **Kiểm mọi đường vào dữ liệu:** GET, search, preview, thumbnail, file đính kèm, export, realtime, deep link và URL download.
- **Room/StateFlow cần cách ly theo account**, tránh N02 cũ của A xuất hiện khi B đăng nhập; response đến muộn cũng phải bị loại.
- **WorkManager không dùng token tài khoản khác**, kể cả khi job chạy sau đăng xuất.
- **FileProvider và Sharesheet chỉ cấp URI đúng file với READ permission tạm**. Nó không ngăn ứng dụng nhận sao chép nội dung đã đọc.
- **Revoke chỉ chặn truy cập mới theo contract**, không thể xóa mọi bản người nhận đã chụp/copy, đặc biệt lúc offline.
- **Unit test và MockWebServer là cần thiết nhưng chưa đủ**. Cần backend integration test dùng token B thực của môi trường kiểm thử, cả positive và negative cases.
- **Không rò rỉ qua thông báo lỗi**: response 403/404 không nên chứa nội dung hoặc metadata nhạy cảm của N02/N03.
- Đánh dấu STEP 4 **WRITTEN** chỉ xác nhận bài đã được ghi và đọc lại; Content QA chuyên môn và kiểm thử thực tế thuộc các bước tiếp theo.

### Tài liệu tham khảo

- [OWASP API Security Top 10 — Broken Object Level Authorization (API1)](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): kiểm quyền trên từng đối tượng thay vì tin ID do client cung cấp.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, kiểm quyền mỗi request.
- [Android Developers — Sharing files securely](https://developer.android.com/training/secure-file-sharing): chia sẻ file qua content URI và permission grants.
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): provider, `getUriForFile()` và giới hạn đường file.
- [Android Developers — Sending simple data to other apps](https://developer.android.com/training/sharing/send): `ACTION_SEND` và Android Sharesheet.
- [Android Developers — Content providers](https://developer.android.com/guide/topics/providers/content-providers): truy cập dữ liệu qua URI và quyền.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): Repository, ViewModel và ranh giới tầng dữ liệu.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): quan sát UI state và tránh side effects khi recomposition.
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room): lưu dữ liệu cục bộ với DAO/Flow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): xử lý nền có điều kiện và vòng đời công việc.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-tips): bảo vệ dữ liệu và component boundaries.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa `401`, `403`, `404` và HTTP caches.
