# Xử lý xóa dữ liệu, tombstone và thay đổi từ nhiều thiết bị

> **Chương:** Thiết kế ngoại tuyến  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng khi phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **xóa khỏi giao diện**, **đánh dấu xóa cục bộ**, **tombstone đã được server xác nhận**, **xóa vật lý** và **thu hồi dữ liệu vì lý do bảo mật**.
2. Giải thích vì sao hệ thống offline-first cần truyền **sự kiện xóa**, không chỉ đồng bộ danh sách những bản ghi đang còn.
3. Thiết kế một thao tác xóa offline được ghi **atomically** cùng operation trong outbox để tồn tại qua process death.
4. Dùng **server revision/ETag**, **operation ID**, **sync cursor** và thứ tự sự kiện để tránh cập nhật cũ làm bản ghi bị hồi sinh.
5. Xử lý xung đột **xóa so với sửa**, **xóa so với xóa**, **tạo rồi xóa trước khi upload**, và **khôi phục sau khi đã xóa** theo quy tắc nghiệp vụ rõ ràng.
6. Phân biệt chính sách **delete-wins**, **update-wins**, **server-authoritative** và **manual resolution**; chỉ áp dụng khi backend có hợp đồng tương ứng.
7. Thiết kế retention/garbage collection tombstone với giới hạn của các client offline lâu ngày và cơ chế **full resync** an toàn.
8. Viết ví dụ Android **Room + Kotlin Coroutines/Flow + WorkManager** và iOS **Core Data/SwiftUI/Swift Concurrency** giữ đúng tính nhất quán.
9. Kiểm thử race conditions, retry, 404/409/412, mất kết nối, đổi tài khoản, quyền bị thu hồi, rollback, dọn tệp đính kèm và tính riêng tư.
10. Giải bài thực hành có timeline hai thiết bị, tự tính trạng thái bản ghi, outbox và sync cursor trước/sau đồng bộ.

## 1. Tại sao một lệnh Xóa có thể khiến dữ liệu “sống lại”?

Ứng dụng bảo trì cho phép nhân viên làm việc ở hiện trường không có sóng. Hai điện thoại A và B đã từng đồng bộ cùng **phiếu #42**.

~~~text
08:00  Server có phiếu #42, revision=8.
08:05  Điện thoại A mất mạng, vẫn giữ bản #42.
08:10  Điện thoại B online và xóa phiếu #42.
08:12  Server ghi nhận bản xóa, phát sự kiện DELETED.
09:00  Điện thoại A có mạng lại, gửi snapshot #42 cũ.
09:01  Nếu server/app coi snapshot cũ là bản ghi mới → #42 hồi sinh.
~~~

Nếu thuật toán đồng bộ chỉ so sánh “có row hay không” hoặc dùng một danh sách các bản ghi còn tồn tại làm nguồn duy nhất, thiết bị A có thể:

- Tái tạo bản ghi đã bị xóa.
- Hiển thị phiếu mà người dùng không còn quyền truy cập.
- Gửi lại các file đính kèm đã được thu hồi.
- Xóa nhầm bản sửa của một thiết bị khác.
- Làm UI B lại hiện #42 sau lần refresh.

**Giải pháp cốt lõi:** xóa là một **thay đổi có định danh, phiên bản và thứ tự** cần được đồng bộ, chứ không chỉ là thiếu một row trong kết quả GET.

### Đối tượng xuyên suốt

Bài dùng phiếu bảo trì #42 với hai điện thoại đã có phiên hợp lệ và backend hỗ trợ đồng bộ theo phiên bản. Các tên tài khoản, revision, timestamp và API ở đây là **dữ liệu minh họa**, không phải tuyên bố về một hệ thống đang hoạt động. Chính sách xóa thực tế phải do sản phẩm/backend/pháp lý xác định.

## 2. Xóa ở tầng nào?

| Thuật ngữ | Thao tác | Đối tượng cần biết | Lưu ý |
|---|---|---|---|
| **Ẩn khỏi UI** | Không render row trong danh sách | UI | Không chứng minh DB/server đã xóa |
| **Pending local delete** | Local store đánh dấu người dùng muốn xóa | Thiết bị hiện tại + outbox | Chưa được server xác nhận |
| **Soft delete** | Giữ record nhưng đặt trạng thái đã xóa | Repository/DB/server theo thiết kế | Không đồng nghĩa bảo mật hay xóa vật lý |
| **Tombstone** | Giữ một dấu vết “entity X đã bị xóa”, thường gồm ID/version/sequence | Các replica cần sync | Ngăn snapshot cũ làm entity hồi sinh |
| **Hard delete** | Loại bỏ nội dung vật lý theo cơ chế storage | DB/file/object store | Có thể cần tombstone riêng để đồng bộ |
| **Purge/erase vì riêng tư** | Loại dữ liệu theo retention/quyền/xóa tài khoản | Toàn hệ thống và bản sao liên quan | Không thể chỉ “đánh dấu đã xóa” rồi khẳng định dữ liệu đã bị xóa hoàn toàn |

**Tombstone không nhất thiết chứa toàn bộ bản ghi cũ.** Nhiều hệ thống chỉ giữ ID, tenant, revision, loại sự kiện và metadata tối thiểu. Không nên giữ ghi chú, ảnh, tọa độ hoặc nội dung nhạy cảm vô hạn trong tombstone.

### Hai mục đích khác nhau

**Đồng bộ:** thiết bị cũ cần biết ID #42 đã bị xóa, dù server không còn payload.

**Bảo mật và tuân thủ:** sản phẩm có thể phải xóa thực thể chứa thông tin cá nhân khỏi DB, file, cache, logs hoặc bản sao lưu theo chính sách. Tombstone chỉ phục vụ nhận biết sự kiện, **không thay thế quy trình xóa dữ liệu thực sự**.

## 3. Thiết kế offline-first có ít nhất ba nguồn sự thật theo vai trò

Ứng dụng offline-first thường đọc UI từ **local database**, nhưng **server** vẫn là nguồn quyết định cho những thay đổi đã đồng bộ và quyền truy cập.

~~~mermaid
flowchart LR
    UI["UI Android/iOS"] --> REPO["Repository"]
    REPO --> DB["Local database: entity + tombstone"]
    REPO --> OUT["Outbox: pending operation"]
    OUT --> WORK["Sync worker"]
    WORK --> API["Backend: validation + revision"]
    API --> LOG["Server change log"]
    LOG --> PULL["Incremental pull"]
    PULL --> REPO
~~~

- **Local DB:** source of truth cho những gì UI hiện đang có thể xem, bao gồm pending trạng thái.
- **Outbox:** bằng chứng bền vững về ý định thay đổi chưa được server xác nhận.
- **Server state + change log:** quyết định revision, quyền và sự kiện được các thiết bị khác nhận.
- **Sync cursor:** vị trí client đã áp dụng trong luồng thay đổi server.
- **Phiên người dùng:** quyết định thiết bị có được phép tiếp tục đọc/gửi thao tác hay không.

Không coi một local delete thành **đã xóa trên mọi thiết bị** khi outbox vẫn pending. Không coi server xóa thành đã xóa sạch bản cache của một thiết bị đang offline ngay lập tức.

## 4. Data model đủ để ngăn resurrection

Một mô hình tối thiểu ở server:

~~~text
Ticket:
  tenantId
  ticketId
  payload (khi chưa xóa)
  serverRevision
  deleted
  modifiedAtServer

ChangeEvent:
  serverSequence
  tenantId
  ticketId
  kind = UPSERT | DELETE
  entityRevision
  operationId (nếu sự kiện đến từ client)
  minimal metadata
~~~

Một mô hình tối thiểu ở local database:

~~~text
LocalTicket:
  tenantId, accountId, ticketId
  note / payload
  localRevision
  knownServerRevision
  deleteState = ACTIVE | PENDING_DELETE | CONFIRMED_DELETE
  lastAppliedServerSequence (nếu cần theo entity)

OutboxOperation:
  operationId
  tenantId, accountId, ticketId
  kind = UPDATE | DELETE | RESTORE
  expectedServerRevision
  snapshot or immutable revision reference
  state = PENDING | IN_FLIGHT | WAITING_AUTH
          | UNKNOWN_OUTCOME | CONFLICT | ACKED
~~~

Trạng thái **CONFIRMED_DELETE** không có nghĩa body cũ được giữ lại; có thể lưu một local tombstone tối thiểu để chống reintroduction. Định nghĩa tên cột và enum trên chỉ là cấu trúc học tập, không phải chuẩn giao thức bắt buộc.

### Những ID có vai trò khác nhau

| ID | Vai trò | Không được lẫn |
|---|---|---|
| **ticketId** | Định danh entity nghiệp vụ | Không là request id |
| **operationId** | Định danh một ý định ghi để retry an toàn | Không tạo mới sau timeout của cùng thao tác |
| **serverRevision** | Phiên bản server của entity | Không dùng localRevision làm thay thế |
| **serverSequence** | Thứ tự trong change log/scope đồng bộ | Không mặc định là global xuyên mọi tenant |
| **syncCursor** | Mốc server events client đã áp dụng bền vững | Không tăng chỉ vì đã nhận response mạng |
| **accountId/tenantId** | Phạm vi bảo mật và dữ liệu | Không gộp bản ghi các người dùng khác nhau |

## 5. Máy trạng thái của thao tác xóa

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> PENDING_DELETE: Người dùng xóa khi offline
    PENDING_DELETE --> IN_FLIGHT: Worker gửi DELETE
    IN_FLIGHT --> CONFIRMED_DELETE: Server xác nhận và client commit
    IN_FLIGHT --> UNKNOWN_OUTCOME: Timeout / response mất
    UNKNOWN_OUTCOME --> IN_FLIGHT: Đối soát/retry cùng operation ID
    IN_FLIGHT --> CONFLICT: Server báo revision/permission conflict
    CONFLICT --> PENDING_DELETE: User/policy giải quyết hợp lệ
    PENDING_DELETE --> ACTIVE: Undo trước khi gửi theo policy
    CONFIRMED_DELETE --> [*]: Local purge khi an toàn
~~~

**Lưu ý:** đây là mô hình **ý định xóa ở local**, không thay thế state machine trong backend. Các hệ thống có thể thêm WAITING_AUTH, RETENTION_HOLD, PENDING_REMOTE_PURGE hoặc RESTORE_REQUIRED.

### Hiển thị trạng thái với người dùng

| State | Nội dung UI |
|---|---|
| ACTIVE | Hiển thị phiếu đang hoạt động |
| PENDING_DELETE | Ẩn khỏi danh sách chính, nhưng cho biết **Đang chờ xóa trên máy chủ** |
| IN_FLIGHT | **Đang gửi yêu cầu xóa**; chưa khẳng định thành công |
| UNKNOWN_OUTCOME | **Chưa xác nhận được kết quả xóa**; ứng dụng sẽ đối soát an toàn |
| CONFLICT | Cần xác minh bản mới/quyền hiện tại trước khi quyết định |
| CONFIRMED_DELETE | **Đã xóa trên máy chủ** theo xác nhận API; không đồng nghĩa đã purge tất cả backups |

Nếu app cung cấp mục **“Đang chờ đồng bộ”**, operation DELETE nên hiện ở đó thay vì biến mất khỏi mọi giao diện khiến người dùng tưởng đã hoàn tất.

## 6. Bấm Xóa khi offline: transaction phải chứa cả tombstone và outbox

Một thao tác local delete đáng tin cậy cần ghi ít nhất:

1. Trạng thái xóa **PENDING_DELETE** cho entity (hoặc local tombstone tương ứng).
2. Một outbox operation DELETE với **operationId cố định** và **expectedServerRevision**.
3. Nếu cần, metadata undo/dependency và thời điểm tạo trong cùng transaction.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as UI
    participant DB as Local DB
    participant W as Worker
    UI->>DB: BEGIN
    UI->>DB: Set PENDING_DELETE for #42
    UI->>DB: Insert DELETE operation op-42-del-1
    alt Hai thao tác đều hợp lệ
        DB-->>UI: COMMIT
        UI-->>U: Đã lưu yêu cầu xóa trên thiết bị
    else Một thao tác lỗi
        DB-->>UI: ROLLBACK
        UI-->>U: Chưa lưu được yêu cầu xóa
    end
    Note over W: Worker chỉ gửi sau khi DB commit và có auth/network
~~~

### Điều không được làm

~~~text
Đánh dấu xóa trong UI
    ↓
Gọi network DELETE
    ↓
Nếu có mạng mới lưu operation vào DB
~~~

Nếu process chết trước bước cuối, ý định xóa của người dùng không còn ở queue và lần refresh sau có thể hiển thị lại bản gốc.

**Quy tắc:** ghi local intent bền vững **trước** khi dựa vào background sync. Mỗi operation mang owner account/tenant rõ; xóa local của user A không bao giờ được gửi dưới token của user B.

## 7. UX cho thao tác xóa không có mạng

Một thông điệp chính xác sau transaction commit:

> **Đã lưu yêu cầu xóa trên thiết bị. Phiếu sẽ được xóa trên máy chủ khi kết nối và quyền truy cập cho phép.**

Không dùng:

> **Đã xóa vĩnh viễn trên mọi thiết bị.**

vì điện thoại chưa liên hệ server.

Nếu chức năng xóa có hậu quả không thể đảo ngược, UI có thể yêu cầu confirmation và phải nói rõ phạm vi tác động. Ví dụ với phiếu chưa đồng bộ, có thể cho Undo trước khi outbox được gửi; nhưng Undo sau khi server đã xác nhận xóa là **một thao tác nghiệp vụ khác**, không phải xóa tombstone tùy ý.

### Accessibility

- TalkBack/VoiceOver phải đọc được trạng thái **Chờ xóa**, **Đã xóa**, **Cần giải quyết xung đột**.
- Không chỉ dùng màu/icon thùng rác.
- Khi font scale hoặc Dynamic Type lớn, thông báo và nút Hoàn tác vẫn có thể bấm.
- Nếu kết quả xóa chưa xác nhận, biểu thị rõ trong lịch sử hoạt động.
- Đảm bảo người dùng có cách biết thao tác nào đang chờ khi máy đang offline.

## 8. Gửi DELETE sau reconnect: server phải kiểm tra phiên bản

Một API có thể dùng:

~~~http
DELETE /v1/tickets/42 HTTP/1.1
Authorization: Bearer <redacted>
If-Match: "ticket-42-rev-8"
Idempotency-Key: op-42-del-1
~~~

Đây là **hợp đồng API minh họa**. Idempotency-Key là một cách truyền operation identity khi backend hỗ trợ; không phải mọi server mặc định hiểu header này.

Backend cần:

1. Xác thực người gọi và tenant/account ownership.
2. Kiểm tra quyền xóa tại thời điểm nhận request.
3. Kiểm tra **If-Match / expected revision** theo contract.
4. Thực hiện xóa/đánh dấu xóa và ghi **change event DELETE** như một đơn vị nhất quán ở phía server.
5. Ghi nhận operationId để retry cùng ý định không nhân đôi side effects.
6. Trả acknowledgment có ý nghĩa rõ (revision, sequence hoặc metadata theo API contract).
7. Khi retry, trả kết quả nhất quán hoặc hỗ trợ đối soát operation đã thực hiện.

### Ví dụ kết quả

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "ticketId": "42",
  "deleted": true,
  "serverRevision": 9,
  "serverSequence": 105,
  "operationId": "op-42-del-1"
}
~~~

Nếu API chọn **204 No Content**, response không có body; client cần cách khác lấy revision/sequence khi cần (ví dụ response headers hoặc delta sync). Không tự parse JSON từ 204.

### Ngữ nghĩa idempotency

DELETE trên cùng tài nguyên thường được xem là **idempotent theo ý nghĩa hiệu ứng mong muốn của HTTP**; điều đó **không** tự bảo đảm API trả cùng status/body hoặc tránh một hệ thống nghiệp vụ phát event/email tính phí nhiều lần. Với outbox/timeout/retry, **operationId và server deduplication/reconciliation** vẫn rất hữu ích.
## 9. Xung đột nhiều thiết bị: xóa và sửa cạnh tranh

Một server có hai thao tác cho phiếu #42 cùng dựa trên revision 8:

- Máy A gửi **DELETE** theo expectedServerRevision=8.
- Máy B gửi **UPDATE** theo expectedServerRevision=8.

Backend phải có thứ tự commit và policy rõ, không cho cả hai ghi đè tùy tiện.

### Kịch bản update đến server trước

~~~text
S0 Server: #42 rev8, ACTIVE.
S1 B gửi UPDATE If-Match rev8.
S2 Server commit UPDATE → rev9, ACTIVE.
S3 A gửi DELETE If-Match rev8.
S4 Server trả 412: xóa chưa được commit.
~~~

A có thể hiển thị **Chưa xóa được vì có bản mới**, tải bản rev9 và cho người dùng lựa chọn lại nếu có quyền. Không tự xóa bằng request thiếu If-Match để vượt qua conflict.

### Kịch bản xóa đến server trước

~~~text
S0 Server: #42 rev8, ACTIVE.
S1 A gửi DELETE If-Match rev8.
S2 Server commit DELETE → rev9, DELETED.
S3 B gửi UPDATE If-Match rev8.
S4 Server trả 412: update không được commit.
~~~

B có thể giữ bản nháp local theo retention policy nhưng **không được hồi sinh phiếu** bằng UPSERT vô điều kiện.

### Các chính sách xung đột

| Policy | Quy tắc | Lợi ích | Rủi ro |
|---|---|---|---|
| **Delete-wins** | Xóa thắng cạnh tranh theo quy tắc đã định nghĩa | Tránh hồi sinh sau xóa | Mất bản sửa có giá trị |
| **Update-wins** | Sửa có thể thắng xóa trong điều kiện xác định | Giữ nội dung sửa | Có thể khôi phục dữ liệu lẽ ra bị xóa |
| **Server-authoritative revision** | Server serialize và từ chối bản cũ | Tránh lost update không chủ đích | Cần UI xử lý 409/412 |
| **Manual resolution** | Người dùng có quyền giải quyết trên bản mới | Phù hợp dữ liệu nghiệp vụ quan trọng | UX và quy trình phức tạp |
| **Merge/CRDT chuyên dụng** | Mô hình toán học giải quyết concurrent changes | Cộng tác phức tạp, nhiều thiết bị | Delete semantics/authorization vẫn phải thiết kế |

**Không có lựa chọn mặc định đúng cho mọi sản phẩm.** Với phiếu bảo trì có dữ liệu đã được phê duyệt, thường cần server precondition và quyết định rõ ràng hơn là “bản cuối thắng”.

## 10. Thứ tự người dùng bấm nút không phải thứ tự server commit

~~~mermaid
sequenceDiagram
    participant A as Máy A
    participant B as Máy B
    participant API as Server
    Note over A,API: #42 rev8
    A->>A: 08:10 Xóa khi offline
    B->>API: 08:12 UPDATE If-Match rev8
    API-->>B: 200, rev9
    A->>API: 09:00 DELETE If-Match rev8
    API-->>A: 412 conflict
    A->>A: Giữ local intent, chờ xử lý
    A->>API: Fetch trạng thái mới
    API-->>A: ACTIVE rev9
~~~

A bấm Xóa trước B bấm Sửa nhưng server nhận update trước. App không được nói “server sai thứ tự” khi hai máy thiếu một kênh đồng bộ causality chung.

Khi response 412 đến, A nên giữ operation state **CONFLICT** và trình bày rõ rằng xóa chưa được server chấp nhận. Nếu chính sách cho phép người dùng xác nhận xóa phiên bản rev9, đó là **một quyết định mới có kiểm tra quyền**, không phải lặp yêu cầu rev8 mãi mãi.

## 11. Vì sao last-write-wins theo đồng hồ thiết bị nguy hiểm?

Một thuật toán đơn giản nhưng sai:

~~~text
if local.updatedAt > remote.updatedAt:
    upload local
else:
    download remote
~~~

Đồng hồ của các thiết bị có thể lệch, bị chỉnh lùi hoặc đi trước thời gian thực. Thiết bị A offline lâu ngày có timestamp “tương lai” dễ vô tình thắng tombstone server.

**Phân biệt các đồng hồ:**

- **Client timestamp:** hữu ích cho UX, không là quyền ưu tiên tuyệt đối.
- **Server revision/ETag:** điều kiện tiền đề để cập nhật một entity.
- **Server change sequence/cursor:** thứ tự các thay đổi trong phạm vi sync.
- **Lamport/vector clocks:** cơ chế biểu diễn thứ tự/quan hệ nhân quả khi hệ phân tán cần, nhưng không tự quyết định xóa có nên thắng sửa.
- **Operation ID:** nhận diện một ý định để retry, không mô tả thời điểm event theo thứ tự.

Ưu tiên **phiên bản do server xác nhận và precondition hợp đồng**, thay vì dùng updatedAt của điện thoại làm thuật toán conflict duy nhất.

## 12. Tombstone phải xuất hiện trong incremental sync

Nếu endpoint chỉ trả danh sách phiếu chưa xóa, client ngoại tuyến lâu ngày không nhận được thông tin rằng một ID đã biến mất.

### Delta feed có sự kiện xóa

~~~http
GET /v1/sync/changes?cursor=c104&limit=100 HTTP/1.1
Authorization: Bearer <redacted>
~~~

~~~json
{
  "events": [
    {
      "sequence": 105,
      "ticketId": "42",
      "kind": "DELETE",
      "entityRevision": 9
    },
    {
      "sequence": 106,
      "ticketId": "99",
      "kind": "UPSERT",
      "entityRevision": 4,
      "payload": {"status": "IN_PROGRESS"}
    }
  ],
  "nextCursor": "c106",
  "hasMore": false
}
~~~

**c104/c106 là opaque tokens minh họa.** Server có thể dùng số sequence hoặc một token khác. Event DELETE cần chứa đủ identity, scope và revision cho việc áp dụng; không nhất thiết giữ payload nhạy cảm.

### Apply delta đúng transaction

1. Xác nhận token/session/tenant/account của response khớp nguồn local.
2. Đọc cursor đã **commit trước đó**.
3. Kiểm tra duplicate/order theo contract, bỏ qua event cũ an toàn.
4. Áp UPSERT/DELETE với guard revision và pending local state.
5. Ghi tombstone và xử lý conflict tương ứng.
6. Lưu nextCursor **trong cùng DB transaction** với toàn bộ thay đổi của trang.
7. Chỉ sau commit mới thông báo UI đã đồng bộ tới cursor mới.

### Phản ví dụ: nâng cursor trước khi apply

~~~text
Lưu cursor=c106
App bị kill
Chưa áp DELETE seq105
Lần sau bắt đầu sau c106
→ Đã bỏ sót bản xóa!
~~~

Chỉ nâng cursor tới **trang đã áp dụng thành công**. Nếu trang thứ hai lỗi, không lưu cursor của trang thứ hai.

## 13. Merge khi local có pending delete

| Local state | Delta server | Cách xử lý |
|---|---|---|
| ACTIVE rev8 | DELETE rev9 | Đánh dấu CONFIRMED_DELETE, không render payload |
| ACTIVE rev8 | UPSERT rev9 | Áp bản mới khi không có pending local edit |
| PENDING_DELETE rev8 | UPSERT rev9 | Không xóa ý định; đánh dấu conflict/remoteChanged |
| PENDING_DELETE rev8 | DELETE rev9 | Đối soát operationId; chỉ xác nhận operation local theo contract |
| PENDING_UPDATE rev8 | DELETE rev9 | Không hồi sinh; bảo vệ draft trong conflict/quarantine |
| CONFIRMED_DELETE rev9 | UPSERT rev8 | Bỏ qua sự kiện cũ |
| CONFIRMED_DELETE rev9 | RESTORE rev10 hợp lệ | Khôi phục theo sự kiện/version nghiệp vụ mới |

**Một UPSERT revision mới không tự đồng nghĩa được quyền restore.** Backend phải phân biệt tạo mới, cập nhật và khôi phục một entity đã xóa.

### Vì sao không “server luôn thắng” hoặc “local luôn thắng”?

Server luôn ghi đè local có thể làm mất ý định xóa offline. Local luôn ghi đè server có thể làm entity đã xóa hoặc đã bị thu hồi quyền sống lại. Cần giữ **base revision, local operation, remote event và conflict policy** cho từng case.

## 14. Tombstone và garbage collection

Giữ tombstone mãi làm database/log phình to. Dọn quá sớm khiến replica offline lâu ngày không biết bản ghi đã bị xóa.

~~~text
Ngày 1: Server commit DELETE #42, event seq105.
Ngày 2: Máy B nhận seq105.
Ngày 3: Server dọn tombstone.
Ngày 30: Máy A offline từ ngày 0 mới online, vẫn có #42 rev8.
~~~

Nếu server cho phép blind upload từ A, #42 có thể bị hồi sinh. **Tombstone retention và điều kiện chống stale writes là một thiết kế chung.**

### Các phương án

- Giữ deletion event tới khi các replica **được quản lý** đã ack theo protocol.
- Đặt thời gian offline tối đa được hỗ trợ, rồi yêu cầu full resync nếu cursor quá cũ.
- Duy trì một **minimal graveyard/deletion registry** hoặc generation marker lâu hơn payload.
- Từ chối update dựa trên revision không còn hợp lệ ngay cả khi body/tombstone cũ đã được purge.
- Dọn event cùng policy watermark và fallback có khả năng bảo toàn pending drafts.

**Không chỉ đặt TTL “7 ngày” rồi mặc định client offline 30 ngày vẫn delta-sync an toàn.** Nếu không quản lý replica ack hoặc bắt buộc rebase, việc dọn tombstone có thể phá tính đúng đắn.

## 15. Cursor quá cũ và full resync an toàn

Server có thể trả lỗi domain khi event log không còn phục vụ cursor c104:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/json

{
  "code": "SYNC_CURSOR_EXPIRED",
  "requiredAction": "FULL_RESYNC"
}
~~~

**410 là lựa chọn API minh họa**; không phải mọi HTTP 410 đều là cursor expired. Đọc contract backend.

### Quy trình rebase

1. Tạm ngưng gửi blind writes dựa trên revision cũ.
2. Bảo vệ outbox và local drafts chưa sync theo retention policy.
3. Xác minh account/permissions và tải một snapshot có ranh giới nhất quán.
4. Dùng staging/new snapshot generation để ghi đầy đủ entity authoritative.
5. Chỉ khi snapshot **đầy đủ theo scope** mới loại bản server-origin không còn trong snapshot.
6. Đối soát outbox local dựa trên phiên bản mới, giữ conflict để giải quyết.
7. Commit snapshot và cursor mới atomically hoặc bằng protocol phục hồi sau crash.
8. Mở lại incremental sync từ cursor mới.

**Vắng mặt khỏi một trang phân trang không có nghĩa đã xóa.** Chỉ sự kiện DELETE hoặc snapshot đầy đủ được backend xác nhận mới có giá trị tương ứng.

**Không xóa sạch local DB trước khi bắt đầu tải snapshot mới** nếu còn bản nháp quan trọng: lỗi mạng giữa chừng sẽ làm người dùng mất đường xem dữ liệu offline.

## 16. Xóa file, lịch sử và dữ liệu liên quan

Phiếu #42 có thể có:

- Row trong database cùng lịch sử và audit.
- Ảnh/tệp trên local filesystem.
- Ảnh trên object storage/CDN.
- Cache ảnh, HTTP cache, notification và deep link.
- Pending file upload hoặc UPDATE operation.
- Bản ghi ở thiết bị khác chưa nhận tombstone.

| Thành phần | Cần quyết định |
|---|---|
| Payload phiếu | Ẩn ngay, purge theo policy, giữ tombstone tối thiểu |
| Edit history | Retain/anonymize/delete theo luật và audit |
| File local | Xóa/khóa với cleanup có thể retry |
| Attachment server | Xóa/quarantine qua backend job và ghi nhận hoàn tất |
| Pending upload | Cancel/supersede phù hợp dependencies |
| Notifications/deep links | Tái kiểm tra quyền và trạng thái khi mở |
| Device offline khác | Nhận tombstone khi lần sau sync |

**File system và SQLite không có transaction chung.** Cần cleanup intent/recovery: sau khi DB commit xóa, nếu file xóa thất bại, worker có thể chạy lại và dọn orphan an toàn.

### Tombstone không thay quy trình xóa riêng tư

Một yêu cầu xóa dữ liệu cá nhân có thể bao gồm storage, backups, logs, CDN, analytics và retention compliance. Tombstone chỉ mang metadata đủ để biết “đã xóa”; không lưu ảnh/ghi chú nhạy cảm vô hạn trong tombstone chỉ để phục vụ sync.
## 17. Kiến trúc Android: Repository là nơi phối hợp, không phải Composable

Trên Android, các thành phần có trách nhiệm khác nhau:

~~~mermaid
flowchart TD
    UI["Compose / Android Views"] --> VM["TicketViewModel"]
    VM --> REPO["TicketRepository"]
    REPO --> ROOM["Room database"]
    ROOM --> LIVE["Flow: ticket, tombstone, outbox"]
    LIVE --> VM
    REPO --> SCHED["WorkManager scheduler"]
    SCHED --> SYNC["Sync worker / coordinator"]
    SYNC --> AUTH["Session/permissions"]
    SYNC --> API["HTTP API"]
    API --> SYNC
    SYNC --> ROOM
~~~

- **UI:** phát sự kiện xóa, hiển thị đang chờ/đã xác nhận/xung đột.
- **ViewModel:** giữ state màn hình, gọi repository từ coroutine scope.
- **Repository:** validate policy local, thực hiện transaction, lấy dữ liệu cho UI.
- **Room:** lưu entity, tombstone/outbox và cursor có tính bền vững.
- **WorkManager:** lập lịch đồng bộ theo điều kiện, không hứa chạy tức thì.
- **Network/session:** chỉ gửi khi credential, tenant và quyền phù hợp.
- **Merge engine:** áp response/delta theo revision, không dùng “response về cuối thì thắng”.

**Không xóa row trực tiếp trong Composable rồi gọi API từ click handler**. Một lần recomposition/Activity recreation không được làm phát thêm DELETE operation.

## 18. Room: local tombstone và outbox model

Mô hình Kotlin giản lược, chủ yếu để làm rõ atomicity và ownership.

### 18.1. Entity có trạng thái xóa

~~~kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "local_tickets",
    primaryKeys = ["accountId", "ticketId"],
    indices = [
        Index(value = ["accountId", "deleteState"]),
        Index(value = ["accountId", "updatedAtMs"])
    ]
)
data class LocalTicketEntity(
    val accountId: String,
    val ticketId: String,
    val note: String?,
    val knownServerRevision: Long,
    val localRevision: Long,
    val deleteState: String,
    val updatedAtMs: Long
)
~~~

`deleteState` minh họa các giá trị ACTIVE, PENDING_DELETE, CONFIRMED_DELETE, CONFLICT. Trong sản phẩm thật, dùng domain enum/mapper và có constraint/validation thay vì truyền String tùy ý.

### 18.2. Outbox có operationId ổn định

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "delete_outbox",
    indices = [
        Index(value = ["accountId", "state", "createdAtMs"]),
        Index(value = ["accountId", "ticketId"])
    ]
)
data class DeleteOutboxEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val ticketId: String,
    val expectedServerRevision: Long,
    val state: String,
    val createdAtMs: Long
)
~~~

Không lưu access token/refresh token trong outbox. `operationId` là định danh của **cùng một thao tác logic qua nhiều lần retry**.

### 18.3. Cursor theo scope

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "sync_cursors",
    primaryKeys = ["accountId", "scope"]
)
data class SyncCursorEntity(
    val accountId: String,
    val scope: String,
    val cursor: String
)
~~~

Một cursor cho tenant/account/query scope không được tái sử dụng tùy ý cho scope khác. Nếu có quyền thay đổi, client có thể cần đặt lại scope và xử lý local data theo policy.

### 18.4. Database

~~~kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        LocalTicketEntity::class,
        DeleteOutboxEntity::class,
        SyncCursorEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class OfflineDatabase : RoomDatabase() {
    abstract fun ticketDao(): LocalTicketDao
    abstract fun outboxDao(): DeleteOutboxDao
    abstract fun cursorDao(): SyncCursorDao
}
~~~

**Điều kiện:** các DAO ở phần sau phải được khai báo; Room runtime/compiler/dependencies cấu hình đúng. Version 1 chỉ phù hợp database mới giả định, không thay version thực tế của app đã phát hành. Với nhiều tenant, schema và primary keys phải chứa tenant/scope theo hợp đồng bảo mật.

## 19. Room: ghi yêu cầu xóa và outbox trong một transaction

### DAO tối thiểu

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface LocalTicketDao {
    @Query(
        "SELECT * FROM local_tickets " +
            "WHERE accountId = :accountId " +
            "AND ticketId = :ticketId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        ticketId: String
    ): LocalTicketEntity?

    @Query(
        "UPDATE local_tickets " +
            "SET deleteState = 'PENDING_DELETE', " +
            "localRevision = localRevision + 1, " +
            "updatedAtMs = :nowMs " +
            "WHERE accountId = :accountId " +
            "AND ticketId = :ticketId " +
            "AND localRevision = :expectedLocalRevision " +
            "AND deleteState = 'ACTIVE'"
    )
    suspend fun markPendingDelete(
        accountId: String,
        ticketId: String,
        expectedLocalRevision: Long,
        nowMs: Long
    ): Int
}

@Dao
interface DeleteOutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: DeleteOutboxEntity)

    @Query(
        "SELECT * FROM delete_outbox " +
            "WHERE accountId = :accountId " +
            "AND state = 'PENDING' " +
            "ORDER BY createdAtMs ASC LIMIT :limit"
    )
    suspend fun pending(
        accountId: String,
        limit: Int
    ): List<DeleteOutboxEntity>
}

@Dao
interface SyncCursorDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun setCursor(cursor: SyncCursorEntity)

    @Query(
        "SELECT * FROM sync_cursors " +
            "WHERE accountId = :accountId AND scope = :scope " +
            "LIMIT 1"
    )
    suspend fun get(
        accountId: String,
        scope: String
    ): SyncCursorEntity?
}
~~~

**Ghi chú:** REPLACE ở bảng cursor giản lược vì không có child reference trong ví dụ; không tự dùng REPLACE cho outbox/phiếu nghiệp vụ. Query cập nhật yêu cầu `localRevision` đúng và trạng thái ACTIVE để chống hai lần nhấn Xóa hoặc cạnh tranh với thao tác local khác.

### Repository dùng withTransaction

~~~kotlin
import androidx.room.withTransaction

data class PendingDeleteReceipt(
    val operationId: String,
    val ticketId: String
)

class OfflineTicketRepository(
    private val db: OfflineDatabase
) {
    suspend fun requestDelete(
        accountId: String,
        ticketId: String,
        operationId: String,
        nowMs: Long
    ): PendingDeleteReceipt = db.withTransaction {
        val ticket = db.ticketDao().find(
            accountId,
            ticketId
        ) ?: error("Không có phiếu thuộc account này")

        check(ticket.deleteState == "ACTIVE") {
            "Phiếu không ở trạng thái có thể xóa."
        }

        val changed = db.ticketDao().markPendingDelete(
            accountId = accountId,
            ticketId = ticketId,
            expectedLocalRevision = ticket.localRevision,
            nowMs = nowMs
        )
        check(changed == 1) {
            "Trạng thái phiếu đã thay đổi."
        }

        db.outboxDao().insert(
            DeleteOutboxEntity(
                operationId = operationId,
                accountId = accountId,
                ticketId = ticketId,
                expectedServerRevision =
                    ticket.knownServerRevision,
                state = "PENDING",
                createdAtMs = nowMs
            )
        )

        PendingDeleteReceipt(operationId, ticketId)
    }
}
~~~

**Tính chất:** nếu insert outbox lỗi UNIQUE, thao tác chuyển sang PENDING_DELETE **rollback**. Chỉ khi hàm trả receipt mới hiển thị **Đã lưu yêu cầu xóa trên thiết bị**.

**Còn thiếu ở sản phẩm thực:** tenant context, policy permissions, user confirmation, idempotency của double-tap, in-flight operation, tombstone purge và rollback/recovery. `accountId` phải đến từ nguồn phiên đáng tin cậy, không từ một trường text do người dùng nhập.

### Không tạo operation ID mới sau timeout

Nếu request được gửi nhưng không nhận response, outbox **vẫn giữ operationId**. Retry cùng ID và expected revision/contract, hoặc gọi endpoint đối soát, tránh tạo DELETE mới và phát thêm side effect.

## 20. Áp delta server bằng Room transaction

Phần nguy hiểm không chỉ là ghi DELETE local, mà là **merge khi client đang có outbox chưa xác nhận**.

### Repository nhận trang delta

~~~kotlin
data class RemoteChange(
    val ticketId: String,
    val revision: Long,
    val kind: String,
    val note: String? = null
)

data class DeltaPage(
    val changes: List<RemoteChange>,
    val nextCursor: String
)
~~~

Pseudocode có điều kiện:

~~~text
suspend applyDeltaPage(account, scope, expectedOldCursor, page):
    db.withTransaction:
        current = cursorDao.get(account, scope)
        require current.cursor == expectedOldCursor

        for change in page.changes in server-defined order:
            local = ticketDao.find(account, change.ticketId)

            if local has PENDING_DELETE/PENDING_UPDATE:
                record remote conflict or reconcile operation
                do not silently replace local intent
            else if change.kind == DELETE:
                if change.revision is newer than known revision:
                    upsert minimal confirmed tombstone
                    clear or quarantine obsolete payload
            else if change.kind == UPSERT:
                if allowed for account/scope
                   and change.revision newer
                   and not prohibited resurrection:
                    apply remote representation

        cursorDao.setCursor(account, scope, page.nextCursor)
    // Emit UI snapshot only after commit
~~~

**Đây là pseudocode**, chưa phải bộ xử lý hoàn chỉnh. “newer” cần contract revision rõ (số tăng theo entity hoặc ETag không thể so sánh toán học); nếu dùng opaque ETag, không được so `rev1 > rev2` bằng chuỗi.

### Cần thêm state gì?

- Bản server revision cuối đã xác nhận.
- Local draft revision và outbox state.
- “Remote changed while pending” để không mất intent.
- Loại event RESTORE có quyền nếu hệ thống hỗ trợ.
- Operation ID/server ack để khớp event DELETE với yêu cầu DELETE của chính client.

**Không dùng UPDATE ... REPLACE làm mất hàng chờ** chỉ vì nhận một response mới. Dữ liệu remote và ý định local phải có merge policy.

### Atomic cursor rất quan trọng

Nếu app áp một nửa trang event rồi lưu cursor cuối trang hoặc ngược lại, nó có thể bỏ qua DELETE hoặc apply lặp không idempotent. Sử dụng cùng transaction cho các thay đổi entity + tombstone + cursor của một trang, hoặc một staging protocol có checkpoint an toàn.

## 21. WorkManager: gửi outbox ở ngoài transaction

Một skeleton worker:

~~~kotlin
class DeleteSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val syncCoordinator: DeleteSyncCoordinator
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            syncCoordinator.syncPendingDeletes()
            Result.success()
        } catch (e: CancellationException) {
            throw e
        } catch (e: TransientNetworkFailure) {
            Result.retry()
        } catch (e: Exception) {
            // Ghi trạng thái lỗi có phân loại trong DB;
            // không retry vô hạn cho 403/412/invalid_grant.
            Result.failure()
        }
    }
}
~~~

**Điều kiện:** class DeleteSyncCoordinator, TransientNetworkFailure, DI WorkerFactory, imports WorkManager/Coroutines là các thành phần ứng dụng cần xây. Đây là skeleton kiểm soát trách nhiệm, không phải một worker tự chạy khi copy vào project.

### SyncCoordinator cần làm

1. Đọc account đang được phép sync; không dùng token của account mới cho operation cũ.
2. Claim một pending operation atomically, tránh hai worker gửi đồng thời.
3. Lấy credentials hợp lệ, kiểm tra quyền với backend theo contract.
4. Gửi DELETE với If-Match/operationId **ngoài DB transaction**.
5. Nếu server ack chắc chắn, cập nhật operation + local confirmed tombstone theo transaction.
6. Nếu timeout, giữ trạng thái **UNKNOWN_OUTCOME** và đối soát/retry an toàn.
7. Nếu 412, giữ local intent thành **CONFLICT**; không reset thành ACTIVE mà không xử lý.
8. Nếu 403 hoặc phiên bị từ chối, **WAITING_AUTH/REJECTED** theo domain, không retry như network timeout.
9. Nếu worker crash khi IN_FLIGHT, có lease/recovery để không bỏ quên operation.
10. Sau khi xử lý push, pull delta để nhận xóa/sửa từ thiết bị khác.

### Điều WorkManager không bảo đảm

- Không bảo đảm chạy ngay khi người dùng bấm Xóa.
- Không bảo đảm chạy vô hạn khi app bị giới hạn nền.
- Không thay backend idempotency, không tự giải conflict.
- Không cho phép tiếp tục dùng token đã revoke.
- Không làm local database và server commit thành một giao dịch ACID xuyên mạng.

## 22. Compose: UI đọc trạng thái xóa từ repository

State UI minh họa:

~~~kotlin
sealed interface TicketDeleteUiState {
    data object Ready : TicketDeleteUiState
    data object SavingLocally : TicketDeleteUiState

    data class WaitingForSync(
        val operationId: String
    ) : TicketDeleteUiState

    data object Sending : TicketDeleteUiState

    data class Conflict(
        val message: String
    ) : TicketDeleteUiState

    data object ConfirmedDeleted : TicketDeleteUiState

    data class Error(
        val message: String
    ) : TicketDeleteUiState
}
~~~

Giao diện Compose:

~~~kotlin
@Composable
fun DeleteTicketStatus(
    state: TicketDeleteUiState,
    onResolveConflict: () -> Unit
) {
    when (state) {
        TicketDeleteUiState.Ready -> Unit
        TicketDeleteUiState.SavingLocally -> {
            CircularProgressIndicator()
        }
        is TicketDeleteUiState.WaitingForSync -> {
            Text("Đã lưu yêu cầu xóa; chờ đồng bộ.")
        }
        TicketDeleteUiState.Sending -> {
            Text("Đang gửi yêu cầu xóa…")
        }
        is TicketDeleteUiState.Conflict -> {
            Text(state.message)
            Button(onClick = onResolveConflict) {
                Text("Xem xung đột")
            }
        }
        TicketDeleteUiState.ConfirmedDeleted -> {
            Text("Đã xóa trên máy chủ.")
        }
        is TicketDeleteUiState.Error -> {
            Text(state.message)
        }
    }
}
~~~

**Điều kiện:** project có Compose Material/Runtime và imports tương ứng, state lấy qua ViewModel/Flow với lifecycle-aware collection. UI state phải là projection từ **local database và outbox**, không chỉ một Boolean set trong click handler.

### Không “xóa khỏi UI rồi quên”

Nếu phiếu được ẩn khỏi danh sách chính, người dùng vẫn cần một nơi biết thao tác đang pending/conflict, nhất là khi thiết bị mất mạng nhiều ngày.

## 23. Android: hoạt động qua vòng đời, process death và đổi tài khoản

### Activity/Fragment recreation

- Room database và Repository được sở hữu tại phạm vi phù hợp.
- ViewModel quan sát Flow từ repository.
- Composable không tự gọi DELETE lại mỗi lần recompose.
- Với Fragment Views, collect bằng viewLifecycleOwner và repeatOnLifecycle.
- Sau process death, outbox vẫn tồn tại vì đã commit DB; UI dựng từ nguồn đó.

### Logout/account switch

Nếu account A xóa offline và B đăng nhập:

- Outbox A không biến thành operation của B.
- Worker B không được claim/gửi operation A.
- DB, file, image cache và UI state của A phải được xóa hoặc cách ly theo retention policy.
- Response network của A đến muộn không được ghi vào state B.
- Sync cursor của A không dùng cho B.
- Nếu quyền A bị server revoke, không lặp DELETE bằng token cũ vô hạn.

### Đơn vị giao dịch

Một transaction chỉ đảm bảo local data phù hợp ở **một database**. Nếu tệp ảnh và metadata cùng bị xóa, phải có cleanup/recovery riêng. Nếu sync API trả 204 và process chết trước khi lưu ack local, retry/đối soát phải hoạt động với cùng operation ID.
## 24. iOS Core Data: xóa cục bộ và outbox cùng một lần save

**Core Data** quản lý managed object graph, context và persistent store. Một lần context.save() có thể ghi các thay đổi thuộc cùng context vào persistent store như một đơn vị theo contract của Core Data. Nó **không** tạo transaction chung với mạng, file system hoặc nhiều persistent stores khác nhau.

### Model giả định

- **TicketMO**: accountId, ticketId, note, knownServerRevision, localRevision, deleteState.
- **DeleteOutboxMO**: operationId unique, accountId, ticketId, expectedServerRevision, state.
- Indexes và uniqueness constraints được cấu hình trong Core Data model.

### Private-queue context và rollback

~~~swift
import CoreData
import Foundation

func deleteTicketLocally(
    container: NSPersistentContainer,
    accountId: String,
    ticketId: String,
    operationId: String,
    completion: @escaping (Result<Void, Error>) -> Void
) {
    container.performBackgroundTask { context in
        do {
            let request = NSFetchRequest<TicketMO>(
                entityName: "TicketMO"
            )
            request.fetchLimit = 1
            request.predicate = NSPredicate(
                format: "accountId == %@ AND ticketId == %@",
                accountId,
                ticketId
            )

            guard let ticket =
                try context.fetch(request).first
            else {
                throw NSError(
                    domain: "OfflineStore",
                    code: 404
                )
            }

            guard ticket.deleteState == "ACTIVE" else {
                throw NSError(
                    domain: "OfflineStore",
                    code: 409
                )
            }

            let baseRevision = ticket.knownServerRevision
            ticket.localRevision += 1
            ticket.deleteState = "PENDING_DELETE"

            let operation = DeleteOutboxMO(context: context)
            operation.operationId = operationId
            operation.accountId = accountId
            operation.ticketId = ticketId
            operation.expectedServerRevision = baseRevision
            operation.state = "PENDING"

            try context.save()

            DispatchQueue.main.async {
                completion(.success(()))
            }
        } catch {
            context.rollback()
            DispatchQueue.main.async {
                completion(.failure(error))
            }
        }
    }
}
~~~

**Điều kiện:** TicketMO và DeleteOutboxMO phải tồn tại trong Core Data model dưới dạng generated NSManagedObject subclasses, thuộc tính và constraints khớp ví dụ. Code mô tả nguyên tắc context confinement và save/rollback, không có đầy đủ DI, session check và UI state.

### Tránh lỗi concurrency

- Managed objects của private context chỉ được dùng trên queue/context đó.
- Không chuyển object sống sang SwiftUI; chuyển immutable DTO/NSManagedObjectID rồi fetch lại đúng context.
- UI chỉ báo đã lưu local sau callback success.
- Context save thất bại → rollback, không trả success.
- Có kế hoạch merge thay đổi giữa background context và viewContext.
- Nếu xóa hàng nghìn entity, tránh batch trên main-queue viewContext làm UI khựng.

**Lưu ý:** NSBatchDeleteRequest có đặc tính riêng về change tracking/merge object IDs; không dùng nó như một delete bình thường rồi kỳ vọng UI tự hiểu toàn bộ thay đổi.

## 25. SwiftData ModelActor và Swift Concurrency

Với deployment target thích hợp (SwiftData từ iOS 17 và các nền tảng hỗ trợ), có thể dùng **ModelActor** làm owner cho ModelContext tránh chiếm UI executor.

~~~swift
import SwiftData

@ModelActor
actor OfflineStoreActor {
    func savePendingChanges() throws {
        // Fetch/mark tombstone và insert outbox qua modelContext
        // theo transaction API đúng version của SwiftData.
        try modelContext.save()
    }
}
~~~

**Đây là skeleton, không phải một chức năng xóa có thể chạy độc lập.** Cần @Model types, ModelContainer, transaction policy và kiểm tra uniqueness/actor isolation theo phiên bản SwiftData trong project.

### Actor không làm HTTP thành local transaction

Không tổ chức:

~~~text
actor:
    đổi model
    await URLSession DELETE
    save model
~~~

Một await có thể cho actor re-enter; nếu user logout hoặc đổi account, callback đến sau có thể ghi nhầm phiên mới. Tách:

1. Local transaction ghi tombstone + outbox.
2. Network send ngoài database transaction.
3. Khi response đến, kiểm tra account/session generation/operationId/revision.
4. Commit acknowledgment, conflict hoặc unknown outcome vào local storage.
5. Apply delta và cursor theo thứ tự đã được server xác nhận.

**Đừng truyền SwiftData @Model object sống giữa các actors tùy tiện**; dùng stable identifiers hoặc DTO rồi fetch lại trong context đích.

## 26. SwiftUI thể hiện trạng thái xóa trung thực

~~~swift
enum DeletePresentation: Equatable {
    case active
    case savingLocally
    case pending
    case sending
    case outcomeUnknown
    case conflict
    case confirmed
    case failed(String)
}
~~~

~~~swift
import SwiftUI

struct DeleteStatusView: View {
    let state: DeletePresentation
    let onResolve: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            switch state {
            case .active:
                EmptyView()
            case .savingLocally:
                ProgressView("Đang lưu yêu cầu xóa…")
            case .pending:
                Text("Đã lưu yêu cầu xóa trên thiết bị.")
                Text("Chờ kết nối và đồng bộ.")
            case .sending:
                ProgressView("Đang gửi yêu cầu xóa…")
            case .outcomeUnknown:
                Text(
                    "Chưa xác nhận được kết quả xóa. " +
                    "Ứng dụng sẽ kiểm tra lại."
                )
            case .conflict:
                Text("Phiếu đã thay đổi trên thiết bị khác.")
                Button("Xem xung đột", action: onResolve)
            case .confirmed:
                Text("Đã xóa trên máy chủ.")
            case .failed(let message):
                Text(message)
            }
        }
        .padding()
    }
}
~~~

View cần được một Observable state owner cung cấp dữ liệu từ DB/outbox, **không tạo sync task trong body**. State confirmed chỉ được phát khi có backend acknowledgment hoặc delta có thẩm quyền.

VoiceOver/Dynamic Type cần đọc đủ trạng thái; không dựa vào biểu tượng thùng rác hoặc màu sắc để biểu đạt xóa đã được server xác nhận.

## 27. Undo trước khi gửi khác RESTORE sau khi xóa server

### Undo khi chưa có network side effect

Một local DELETE đang PENDING, chưa được worker gửi, có thể Undo bằng transaction thay state local về ACTIVE và hủy outbox **nếu** có đồng bộ với cơ chế claim.

~~~text
BEGIN transaction:
    kiểm tra operation PENDING và chưa claimed
    đổi ticket về ACTIVE
    hủy/remove operation
COMMIT
~~~

Nếu worker đã claim/gửi request, UI có thể xóa queue trong khi server vẫn nhận DELETE. Undo sẽ báo thành công giả. Vì vậy dùng compare-and-set/claim protocol để Undo và worker không cùng thắng.

### RESTORE sau server DELETE

Nếu server đã commit DELETE, thao tác quay lại phải là **RESTORE được backend cho phép**, có quyền, expected revision/generation và event mới. Backend có thể:

- Khôi phục cùng ticket ID với revision/generation mới.
- Tạo một entity mới có ID khác, liên kết với bản cũ.
- Không hỗ trợ restore nếu payload đã bị purge.

**Không xóa tombstone trên client rồi gửi snapshot rev8 để “khôi phục”**. Đó chính là lỗi resurrection.

## 28. Tạo offline rồi xóa offline: có thể rút gọn operations?

~~~text
T0 Offline: tạo temp-77, outbox CREATE.
T1 Offline: user xóa temp-77.
~~~

Có thể gộp/hủy CREATE và DELETE khi **chắc chắn** CREATE chưa gửi, chưa claim và không có network outcome không rõ; không có dependent attachment/operation và retention policy cho phép. Thực hiện chỉnh queue và entity **trong transaction có đồng bộ với worker**.

Nếu CREATE có thể đã tới server rồi timeout, xóa outbox CREATE là nguy hiểm. Cần đối soát remote ID/operation outcome trước, rồi gửi DELETE đúng entity nếu cần.

**Coalescing operations phải tôn trọng causal dependencies và idempotency.** Không xóa hàng queue chỉ vì local ID giống nhau.

## 29. HTTP status và kết quả domain của DELETE

| Status/tình huống | Có thể hiểu | Hành động |
|---|---|---|
| **200** với ack hợp lệ | Server xác nhận xóa theo body contract | Commit confirmed state đúng operation |
| **204** | Thành công không có body | Lấy revision/cursor qua header/delta khi cần |
| **202** | Đã chấp nhận xử lý, chưa chắc đã hoàn tất | Chờ completion event/poll theo API |
| **401** | Credential không được chấp nhận | Refresh/re-auth đúng contract |
| **403** | Người gọi thiếu quyền | REJECTED/WAITING_AUTH tùy domain |
| **404** | Resource không tìm thấy trong phạm vi response | Không tự xác nhận chính operation của mình đã xóa |
| **410** | Resource không còn khả dụng | Không tự suy là cursor expired hay operation success |
| **409** | Conflict theo backend contract | Đọc domain code, giữ operation conflict |
| **412** | If-Match/expected revision không khớp | Revalidate, không blind overwrite |
| **429** | Rate limited | Backoff/Retry-After phù hợp |
| **5xx** | Lỗi phía server, có thể chưa rõ outcome | Retry/đối soát theo idempotency |
| **Timeout** | Không có response chắc chắn | UNKNOWN_OUTCOME; không suy rollback |

**Backend có thể dùng mã lỗi/domain body khác**; cần kiểm tra contract API thật. HTTP DELETE idempotent theo ý nghĩa effect không bảo đảm nhận cùng status code ở mọi lần retry.

## 30. Version vectors và CRDT khi nào có ích?

Với ứng dụng CRUD bảo trì, server authoritative revision + outbox + delta sync thường đủ rõ. Với cộng tác đa thiết bị đồng thời không mạng lâu, có thể cân nhắc version vectors hoặc CRDT.

~~~text
Replica A vector: {A:3, B:1}
Replica B vector: {A:2, B:2}
~~~

Hai vectors không trội theo mọi thành phần: các thay đổi là **concurrent**. Vectors giúp phát hiện quan hệ nhân quả, **không quyết định xóa hay sửa phải thắng**.

Một số CRDT xử lý add/remove thông qua tags và causal metadata. Nhưng:

- Không phải mọi CRDT có cùng delete semantics.
- Garbage collect tombstone/causal metadata có điều kiện replica acknowledgment.
- Permission và xóa dữ liệu cá nhân vẫn cần chính sách riêng.
- Đừng đưa CRDT vào chỉ để “giải quyết offline”; nó tăng độ phức tạp đáng kể.

## 31. Nền tảng background và chi phí đồng bộ

**Android:** WorkManager lập lịch công việc khi có mạng/điều kiện, không bảo đảm chạy ngay lúc user nhấn Xóa và không vượt quyền server.

**iOS:** BGTaskScheduler và background URLSession phục vụ những loại tác vụ phù hợp theo quyết định hệ điều hành. Một SwiftUI View `.task` không phải queue bền vững xuyên app termination.

### Tiết kiệm pin và dữ liệu

- Batch operations có giới hạn, không giữ DB transaction trong lúc HTTP.
- Retry có backoff/jitter và Retry-After khi phù hợp.
- Claim/lease cùng recovery khi process bị kill.
- Dùng incremental delta có page cursor đã commit.
- Chỉ coalesce operations nếu hiểu dependency/idempotency.
- Không polling nhanh chỉ để cập nhật icon “đã xóa”.
- Khi logout/account switch, dừng sync cũ và cô lập queue.
- Không xóa tombstone theo timer local khi chưa có policy server về replica/cursor.
## 32. Quan sát và chẩn đoán lỗi “hồi sinh” dữ liệu

Một lỗi đồng bộ có thể xuất hiện theo thứ tự:

~~~text
account=A scope=tickets syncCursor=c104
event=LOCAL_DELETE ticket=42 operation=op-42-del-1 baseRev=8
event=NETWORK_RECONNECTED
event=DELETE_SENT ticket=42 baseRev=8
event=DELETE_CONFLICT http=412 remoteRev=9
event=RESOLUTION_NEW_DELETE operation=op-42-del-2 baseRev=9
event=DELETE_ACKED serverRev=10 serverSeq=106
event=DELTA_APPLIED cursor=c104->c106
~~~

Đây là log **giả định cho môi trường phát triển**, không phải log người dùng thật. Không ghi access token, refresh token, ghi chú phiếu, nội dung ảnh hoặc account ID mang tính nhận dạng cá nhân vào production logs. Thay bằng identifier đã ẩn/giảm thông tin khi cần.

### Những chỉ số có giá trị

- Số pending DELETE theo account/scope và tuổi queue.
- Tỷ lệ 412/409 do expected revision cũ.
- Số operation bị retry cùng ID; số lần server xác nhận dedupe.
- Số UNKNOWN_OUTCOME phải đối soát.
- Số client bị buộc full resync vì cursor hết hạn.
- Tombstone retained/garbage-collected theo watermark.
- Số lần server nhận stale write và từ chối.
- Số lần phát hiện hiện tượng resurrection trong test/telemetry an toàn.
- Thời gian từ local delete đến server ack và đến device B nhận DELETE.
- Độ dài WAL/local DB và tác động của tombstone retention.
- Số attachment cleanup còn pending sau xóa.

**Không suy rằng DELETE local ít lỗi chỉ vì UI không còn hiện phiếu.** Cần đo outbox, ack và delta đã được apply.

## 33. Chiến lược kiểm thử race, đồng bộ và phục hồi

### 33.1. Fake API có điều khiển

Một fake backend/test server nên cho phép:

- Trả DELETE **200/204**, **202**, **409/412**, **403**, **404/410**, **429**.
- Giả lập DELETE đã commit nhưng **response bị mất**.
- Trả thay đổi UPSERT rev9 và DELETE rev10 trong delta theo thứ tự.
- Phát event trùng để kiểm tra idempotent apply.
- Trả delta pages với `hasMore` và cursor qua nhiều trang.
- Báo **SYNC_CURSOR_EXPIRED** khi client dùng cursor ngoài retention window.
- Trả account/tenant khác để kiểm tra client từ chối cross-scope.
- Chặn response tới sau khi người dùng logout/đổi account.
- Giữ thao tác worker IN_FLIGHT để test process death và lease recovery.

### 33.2. Test local transaction

Với Room in-memory database, tạo phiếu rev8 ACTIVE và operation ID trùng đã tồn tại:

~~~text
Given:
  LocalTicket #42 ACTIVE, localRevision=3.
  delete_outbox đã có operationId=op-existing.

When:
  requestDelete(#42, operationId=op-existing)
  markPendingDelete thành công trong transaction
  insert outbox bị UNIQUE constraint.

Then:
  repository ném lỗi, không có PendingDeleteReceipt.
  #42 vẫn ACTIVE, localRevision vẫn là 3.
  outbox không tăng số row.
  UI không hiển thị “Đã lưu yêu cầu xóa”.
~~~

Đây là **test specification**, không phải mã JUnit có thể chạy độc lập. Cần seed DAO, assertions và test dispatcher/dependencies đúng. In-memory DB đủ để kiểm tra atomicity cơ bản, nhưng **không** chứng minh file persistence qua process death.

### 33.3. Test apply cursor atomically

~~~text
Given:
  cursor c104, entity #42 rev8 ACTIVE.

Server returns:
  event 105: DELETE #42 rev9
  nextCursor c105.

Inject:
  database write failure before COMMIT.

Expect:
  transaction rollback.
  cursor vẫn c104.
  lần sync sau vẫn nhận được event105.
~~~

Sau khi không còn failure và commit thành công:

~~~text
#42 thành tombstone rev9
cursor=c105
UI không còn render #42 ACTIVE
~~~

Không tự đánh dấu PASS chỉ vì HTTP request thành công; phải đọc lại database.

### 33.4. Test concurrent operations

- Hai worker cùng claim một operation: chỉ một claim thành công.
- Undo và worker claim cùng lúc: chỉ một nhánh thắng theo transaction/policy.
- A DELETE rev8 và B UPDATE rev8 gửi ngược thứ tự: server chỉ commit theo precondition, không mất phiên bản.
- Client áp events 106 rồi gặp bản UPSERT rev8 đến muộn: không hồi sinh #42.
- Account A logout trong lúc network DELETE trả 200: response không được cập nhật UI/account B.
- Server xóa rồi client gửi snapshot cũ không có If-Match: backend phải có cơ chế chống blind resurrection.

Dùng barriers, latch hoặc scheduler giả lập có kiểm soát. **Không thử race chỉ bằng Thread.sleep ngẫu nhiên** rồi tin rằng một lần chạy không lỗi là đã đúng.

### 33.5. Thiết bị thật và storage lifecycle

- Android: Room trên disk, WorkManager recovery và Activity/process recreation.
- iOS: Core Data store trên disk, NSPersistentContainer context merge, app background/terminate.
- Cả hai: Airplane Mode, mạng captive portal, client offline quá retention window.
- Kiểm tra backup/restore, account switch, quyền bị thu hồi, lock screen.
- Kiểm tra xóa ảnh/tệp local và việc dọn orphan sau crash.
- Kiểm tra TalkBack/VoiceOver cùng cỡ chữ lớn với banner pending delete.

## 34. Ma trận kiểm thử xóa, tombstone và đa thiết bị

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| OD-01 | Xóa offline một phiếu ACTIVE | Local PENDING_DELETE và outbox được commit |
| OD-02 | Insert outbox lỗi UNIQUE | Toàn bộ local delete rollback |
| OD-03 | Local UPDATE ticket sai account | Không mark delete, không có outbox |
| OD-04 | Bấm Xóa hai lần | Không tạo hai ý định xóa ngoài policy |
| OD-05 | App bị kill sau local commit | Outbox vẫn có sau mở lại |
| OD-06 | App bị kill trước commit | Không có tombstone/queue nửa chừng |
| OD-07 | Worker claim một operation hai lần | Chỉ một claim thành công |
| OD-08 | Worker crash khi IN_FLIGHT | Lease/recovery không bỏ quên operation |
| OD-09 | Timeout trước khi gửi | Trạng thái phù hợp, không mất outbox |
| OD-10 | Server commit nhưng response mất | UNKNOWN_OUTCOME, retry/đối soát cùng op ID |
| OD-11 | DELETE 200 với revision/sequence hợp lệ | Chỉ sau ack mới CONFIRMED_DELETE |
| OD-12 | DELETE 204 không có body | Không parse JSON; nhận metadata qua contract |
| OD-13 | DELETE 202 Accepted | Không coi đã xóa hoàn toàn |
| OD-14 | DELETE 401 | Xác minh/refresh đúng policy, không loop |
| OD-15 | DELETE 403 | Không retry như lỗi mạng; xử lý quyền |
| OD-16 | DELETE 404 | Không suy chắc thao tác của mình thành công |
| OD-17 | DELETE 409 | Xử lý domain conflict, không blind overwrite |
| OD-18 | DELETE 412 stale If-Match | Conflict, revalidate bản mới |
| OD-19 | DELETE 429 | Retry theo backoff/Retry-After |
| OD-20 | DELETE 5xx | Outcome có thể chưa rõ; idempotency |
| OD-21 | A xóa rev8, B sửa rev8, DELETE đến trước | DELETE thắng commit, UPDATE bị từ chối |
| OD-22 | A xóa rev8, B sửa rev8, UPDATE đến trước | UPDATE thắng commit, DELETE cũ bị từ chối |
| OD-23 | A pending DELETE, delta UPSERT mới | Không bỏ local intent, nhận diện conflict |
| OD-24 | B pending UPDATE, delta DELETE mới | Không resurrect, giữ draft theo policy |
| OD-25 | Local CONFIRMED_DELETE rev9, UPSERT rev8 đến muộn | Bỏ qua bản cũ |
| OD-26 | RESTORE rev10 được server cho phép | Khôi phục theo event/version đúng |
| OD-27 | Client tự xóa tombstone rồi UPSERT rev8 | Backend chặn stale resurrection |
| OD-28 | Event DELETE đến lặp hai lần | Idempotent apply, không lặp side effect |
| OD-29 | Event UPSERT mới nhất đến sau DELETE cũ | Áp theo event semantics/revision, không đoán |
| OD-30 | Delta có DELETE seq105, cursor c104 | Áp tombstone và cursor atomically |
| OD-31 | Crash khi áp delta trước commit | Không nâng cursor bỏ sót event |
| OD-32 | Server trả nhiều trang delta | Chỉ advance cursor sau từng trang commit |
| OD-33 | Event thuộc tenant khác | Không áp vào local scope hiện tại |
| OD-34 | Cursor cũ hơn log retention | Báo full resync, không blind merge |
| OD-35 | Full resync network lỗi giữa chừng | Giữ bản local/queue theo policy |
| OD-36 | Full snapshot đã tải một phần | Không coi entity vắng mặt là đã xóa |
| OD-37 | Tombstone GC khi client chưa ack | Không phá cơ chế đồng bộ của replica được hỗ trợ |
| OD-38 | Client offline quá giới hạn | Full resync hoặc từ chối old writes |
| OD-39 | Server đã purge payload, giữ minimal graveyard | Không resurrect từ snapshot cũ |
| OD-40 | Create+Delete local chưa gửi | Có thể coalesce nếu không có dependency |
| OD-41 | Create request outcome unknown rồi Delete local | Không xóa queue trước khi đối soát |
| OD-42 | Undo so với worker claim cùng lúc | Chỉ một nhánh thành công theo policy |
| OD-43 | Undo sau server confirmed delete | Bắt buộc RESTORE riêng nếu được phép |
| OD-44 | Delete entity kèm ảnh local | Cleanup có thể retry, không orphan dài hạn |
| OD-45 | Delete phiếu có pending upload ảnh | Không upload ảnh sai lifecycle |
| OD-46 | Delete liên quan audit history | Retention/ON DELETE phù hợp domain |
| OD-47 | Logout account A, login B | Không lộ tombstone/ảnh/queue A |
| OD-48 | Auth token A bị revoke | Không gửi bằng token B, không retry vô hạn |
| OD-49 | iOS private context save lỗi | Rollback, UI không báo đã lưu |
| OD-50 | SwiftData actor dùng sai context | Test phát hiện isolation/lifecycle violation |
| OD-51 | WorkManager bị trì hoãn | Pending state vẫn chính xác, không hứa xóa ngay |
| OD-52 | BGTaskScheduler không chạy ngay | Outbox còn bền vững, resume khi có dịp |
| OD-53 | Local time bị chỉnh trước/sau xóa | Không dùng wall-clock LWW quyết định quyền |
| OD-54 | TalkBack/VoiceOver đọc trạng thái chờ xóa | Đọc đầy đủ giới hạn và hành động |
| OD-55 | Dynamic Type/font scale lớn | Không cắt hành động xử lý conflict |
| OD-56 | Telemetry/log deletion | Không lộ token, note, ảnh, thông tin riêng |
| OD-57 | Đổi schema có tombstone/outbox mới | Migration giữ pending ops |
| OD-58 | DB đầy/corrupt khi save | Không báo đã lưu; có recovery policy |
| OD-59 | Server trả 204 rồi process chết trước local ack | Retry cùng ID/đối soát, không tạo side effect trùng |
| OD-60 | Hai thiết bị nhận DELETE theo thời điểm khác nhau | Cuối cùng hội tụ khi được đồng bộ hợp lệ |

**Không tự đánh dấu PASS cho ca chưa chạy.** Khi triển khai test, ghi rõ: Android/iOS version, schema, server fixture, account/scope, revision/cursor, operation ID, thứ tự request, lỗi được inject và trạng thái DB sau test.

## 35. Bài thực hành: A xóa khi offline, B sửa rồi server xóa sau khi xác nhận lại

### 35.1. Dữ kiện cố định

**Một phiếu duy nhất:** #42 thuộc tenant-demo, được hai thiết bị A và B cho phép truy cập. Cả hai đã xác thực online ở thời điểm ban đầu. Không có tài khoản thứ ba nào có quyền tác động tới #42 trong bài.

**Trạng thái tại 08:00 ngày 15/12/2026, giờ Việt Nam (UTC+7):**

| Nơi | Phiếu #42 | Cursor | Outbox |
|---|---|---|---|
| Server | ACTIVE, revision 8, note “Kiểm tra bộ lọc” | Log tới seq104 | Không áp dụng |
| Máy A | ACTIVE, knownServerRevision 8 | c104 | 0 operation |
| Máy B | ACTIVE, knownServerRevision 8 | c104 | 0 operation |

**API contract của bài:**

- DELETE yêu cầu If-Match theo entity revision và operation ID.
- UPDATE cũng yêu cầu If-Match, server tăng revision khi commit.
- Server phát UPSERT/DELETE events theo sequence tăng trong scope.
- Khi precondition sai, server trả **412** và không commit mutation.
- Khi DELETE thành công, server trả **200** có serverRevision/serverSequence/operationId.
- Backend có deduplication theo operationId; **operationId gắn với một request intent bất biến**. Khi user xác nhận xóa một phiên bản mới sau conflict, phải tạo một operation ID mới.
- Local outbox **giữ operation cũ dạng SUPERSEDED** cho mục đích test; sản phẩm có thể có retention policy khác.
- Cursor local chỉ được cập nhật sau khi client commit các delta events, không tự nhảy khi nhận ack mutation.

### 35.2. Một timeline liên tục

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | Trạng thái ban đầu như bảng trên |
| T1 | 08:05 | Máy A mất mạng |
| T2 | 08:10 | A bấm xóa #42; local transaction tạo PENDING_DELETE và outbox **op-42-del-1** dựa trên rev8 |
| T3 | 08:12 | B đang online UPDATE note thành “Đã kiểm tra bộ lọc”; server commit rev9, event **UPSERT seq105**; B áp event và cursor c105 |
| T4 | 08:30 | B mất mạng, còn giữ #42 rev9 ACTIVE |
| T5 | 09:00 | A reconnect, gửi DELETE op-42-del-1 với If-Match rev8; server trả **412**; outbox chuyển CONFLICT, server vẫn rev9 ACTIVE |
| T6 | 09:05 | A tải rev9; người dùng được quyền và xác nhận lại việc xóa bản rev9. Local transaction đánh dấu op-42-del-1 SUPERSEDED, thêm **op-42-del-2** với expected rev9 |
| T7 | 09:07 | A gửi op-42-del-2; server commit DELETE thành **rev10**, event **DELETE seq106**; A nhận ack, local #42 thành CONFIRMED_DELETE, op-42-del-2 ACKED |
| T8 | 09:10 | A pull delta từ c104, nhận UPSERT seq105 và DELETE seq106; áp với revision guard, commit cursor **c106** |
| T9 | 09:30 | B reconnect từ c105, nhận DELETE seq106, commit local tombstone và cursor **c106** |
| T10 | 14/01/2027 (30 ngày sau T0) | Máy C (đã từng có snapshot rev8, cursor c104) quay lại sau log retention; server trả **SYNC_CURSOR_EXPIRED** cho c104 |

**Giả định T10:** C là một replica cũ bổ sung, không có pending changes; server đã không còn phục vụ delta từ c104 nhưng vẫn có cơ chế snapshot/anti-resurrection hợp lệ. Máy C không được phép blind upload snapshot rev8. Không thêm bất kỳ update/restore nào khác ngoài timeline.

### 35.3. Nhiệm vụ

1. Tại T2, row local #42 của A và outbox A có trạng thái gì? Server đã xóa chưa?
2. Sau T3, serverRevision và serverSequence là bao nhiêu? Máy A có thể biết update mới không?
3. Vì sao DELETE op-42-del-1 của A tại T5 bị 412 dù người dùng A bấm Xóa trước B sửa?
4. Tại T5, A có được báo **Đã xóa trên máy chủ** không? Có nên xóa outbox cũ không?
5. Tại T6, vì sao phải dùng **operation ID mới** nếu backend gắn ID với immutable request intent?
6. Tại T7, nêu server entity state, server revision/sequence, local state A và các state outbox của A.
7. Tại T8, vì sao UPSERT rev9 không được làm #42 hồi sinh ở A dù event này xuất hiện trước DELETE rev10 trong trang?
8. Tại T8, trước khi commit delta, cursor của A đang là gì? Sau commit là gì?
9. Tại T9, trạng thái #42 và cursor của B thay đổi thế nào?
10. Tại T10, C có được lấy row rev8 của mình gửi lại bằng UPSERT không? Cần làm gì với expired cursor?
11. Nếu T7 server commit nhưng response mất, trạng thái hợp lệ của A là gì và retry thế nào?
12. Nếu B có bản nháp local chưa gửi ở T9, nên merge thế nào để không hồi sinh?
13. Nêu hai trường hợp Undo khác nhau: trước khi request gửi và sau server DELETE confirmed.
14. Nếu phiếu có ảnh trong filesystem, vì sao SQLite transaction không thể đảm bảo xóa ảnh cùng lúc?
15. Viết test matrix tối thiểu **10 ca**, gồm 412, timeout, duplicate ack, delta apply crash, account switch, tombstone GC, full resync và VoiceOver/TalkBack.
16. Trong mô hình này, nếu server chỉ trả trang đầu danh sách phiếu và không có #42, client có đủ bằng chứng rằng #42 đã bị xóa không?

### 35.4. Yêu cầu nộp bài

Người học cần trình bày:

- State của server, A, B, C theo từng mốc yêu cầu.
- Thứ tự operations và ID giữ nguyên qua retry.
- Sự khác nhau giữa **serverRevision**, **sequence** và **cursor**.
- Vị trí transaction local cho outbox/delete và apply delta/cursor.
- Conflict policy và UX không đưa ra khẳng định sai.
- Bảng test có trạng thái **NOT RUN** cho những ca mới thiết kế nhưng chưa thực thi.

Không sao chép các mốc độc lập ở ví dụ khác để cộng dồn row/revision trong bài thực hành này.
## 36. Tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án gợi ý sau khi tự giải và ghi kết quả</summary>

**1. T2:** A có một LocalTicket #42 với deleteState **PENDING_DELETE**, knownServerRevision vẫn **8** và một outbox operation **op-42-del-1** ở trạng thái PENDING. Server chưa nhận request, nên vẫn ACTIVE rev8. Từ góc nhìn A, chỉ có **yêu cầu xóa đã lưu trên thiết bị**.

**2. T3:** Server đã commit UPDATE thành **rev9**, có change event **UPSERT seq105**. B đang online nên cập nhật local rev9/cursor c105 theo contract. A đang offline từ 08:05, không thể tự biết có thay đổi rev9; đồng hồ thiết bị hay local lastUpdated không thay server verification.

**3. T5:** Server xử lý UPDATE của B trước khi nhận DELETE của A. A gửi If-Match rev8 trong khi server đã rev9; precondition thất bại với **412**. Thời điểm A bấm xóa không tạo quyền ưu tiên tự động trước một request server đã commit.

**4. T5:** A **không** được hiển thị “Đã xóa trên máy chủ”. Outbox op-42-del-1 được giữ với trạng thái CONFLICT hoặc một record tương đương để giải quyết/đối soát, không bị xóa im lặng. Local intent có thể vẫn ẩn #42 khỏi danh sách chính nhưng phải hiện conflict rõ.

**5. T6:** Backend ràng buộc operation ID với immutable request intent. Xóa rev8 và quyết định mới xóa **rev9 sau khi người dùng đã xem bản sửa** là hai intents khác nhau. Bởi vậy giữ op-42-del-1 ở trạng thái **SUPERSEDED**, tạo **op-42-del-2** có expectedServerRevision=9 và xác minh quyền trước khi gửi. Nếu backend có contract khác, cách dùng ID phải tuân contract đó.

**6. T7:** Server #42 có trạng thái **DELETED, rev10**, change event **DELETE seq106**. Máy A đã nhận ack và ghi local tombstone **CONFIRMED_DELETE rev10**. Outbox A có **hai row** theo giả định retention bài tập: op-42-del-1 SUPERSEDED, op-42-del-2 ACKED. A chưa pull delta, nên cursor của A **vẫn c104**.

**7. T8:** Event UPSERT seq105 chứa bản rev9, **cũ hơn** local confirmed tombstone rev10 và không thể được dùng để hồi sinh phiếu. Nếu client áp cả hai event theo thứ tự trong **một transaction**, kết quả sau commit vẫn là DELETE rev10; merge engine cũng có thể bỏ UPSERT cũ do revision guard. Không phát một trạng thái ACTIVE rev9 thành kết quả cuối.

**8. T8:** A bắt đầu pull từ cursor **c104**. Sau khi áp events seq105 và seq106 **và commit local transaction**, cursor A thành **c106**. Không advance cursor nếu apply delta fail.

**9. T9:** B bắt đầu từ **c105**, nhận event DELETE seq106, cập nhật #42 từ ACTIVE rev9 thành **CONFIRMED_DELETE rev10**, không còn hiển thị trong danh sách active; commit cursor **c106**. B không cần nhận lại seq105 vì nó đã có thay đổi đó.

**10. T10:** C có snapshot cũ rev8 và cursor c104 đã hết hiệu lực. C **không được blind upload** #42. Nó phải xử lý SYNC_CURSOR_EXPIRED theo contract, tải authoritative full snapshot hoặc cơ chế rebase khác, áp vào local có staging/transaction và bảo vệ pending data theo policy. Backend vẫn phải ngăn stale writes hồi sinh entity.

**11. Nếu response T7 bị mất:** A không biết chắc server đã commit, nên chuyển operation op-42-del-2 sang **UNKNOWN_OUTCOME** hoặc trạng thái đối soát. Nó **không** tạo op-42-del-3 chỉ vì timeout. Client retry/đối soát **cùng op-42-del-2 và intent rev9**, để server dedup/trả kết quả theo contract.

**12. Nếu B có local pending edit:** B phải giữ nháp theo chính sách nhưng đưa thao tác vào **CONFLICT/QUARANTINED** khi nhận DELETE rev10. Không gửi blind UPSERT từ local rev9 để phục hồi phiếu; cần quyền/version mới hoặc người dùng xử lý conflict.

**13. Undo:** trước khi DELETE được gửi, Undo có thể hủy pending intent **nếu** tranh chấp với worker claim được giải quyết atomically. Sau khi server đã commit DELETE, “Undo” thực sự là **RESTORE nghiệp vụ** có authorization, version và server event mới nếu backend hỗ trợ.

**14. File ảnh:** SQLite transaction chỉ bao quát các thao tác trong SQLite database, không rollback file deletion trên filesystem. Thiết kế cleanup intent/retry, metadata và recovery khi process death để loại file orphan mà không xóa sai ảnh mới.

**15. Test:** có thể chọn OD-02, OD-10, OD-18, OD-25, OD-31, OD-34, OD-42, OD-47, OD-54 và OD-59. Test mới thiết kế là **NOT RUN**, không tự đánh dấu PASS.

**16. Trang đầu không có #42:** **không đủ bằng chứng để kết luận xóa**. Trang danh sách không đầy đủ có thể không chứa ID vì phân trang, filter hoặc quyền. Chỉ delta DELETE authoritative hoặc snapshot đầy đủ trong scope theo contract mới cho phép suy trạng thái vắng mặt.

### Bảng trạng thái rút gọn để kiểm tra chéo

| Mốc | Server #42 | A | B | Cursor A/B |
|---|---|---|---|---|
| T0 | ACTIVE rev8, log seq104 | ACTIVE rev8, outbox 0 | ACTIVE rev8 | c104 / c104 |
| T2 | ACTIVE rev8 | PENDING_DELETE, op1 PENDING | ACTIVE rev8 | c104 / c104 |
| T3 | ACTIVE rev9, UPSERT seq105 | PENDING_DELETE rev8 | ACTIVE rev9 | c104 / c105 |
| T5 | ACTIVE rev9 | op1 CONFLICT | ACTIVE rev9 | c104 / c105 |
| T6 | ACTIVE rev9 | op1 SUPERSEDED, op2 PENDING rev9 | ACTIVE rev9 | c104 / c105 |
| T7 | DELETED rev10, DELETE seq106 | CONFIRMED_DELETE, op2 ACKED | ACTIVE rev9 offline | c104 / c105 |
| T8 | DELETED rev10 | CONFIRMED_DELETE rev10 | ACTIVE rev9 offline | c106 / c105 |
| T9 | DELETED rev10 | CONFIRMED_DELETE rev10 | CONFIRMED_DELETE rev10 | c106 / c106 |

Máy C ở T10 cần **full resync**, không được dùng c104 để merge như thể server vẫn còn toàn bộ delta history.

</details>

## 37. Checklist thiết kế tombstone và đồng bộ xóa

### Định nghĩa nghiệp vụ và quyền

- [ ] Xóa khỏi UI, local pending delete, server confirmed delete và purge vật lý có định nghĩa riêng.
- [ ] Với từng loại dữ liệu, biết có được xóa offline hay phải xác minh online.
- [ ] Backend xác thực và phân quyền khi thực hiện DELETE/RESTORE.
- [ ] Đã chọn conflict policy cho delete-vs-edit, delete-vs-delete và offline create-vs-delete.
- [ ] User confirmation/Undo/Restore có phạm vi và thời điểm được mô tả chính xác.
- [ ] Delete/restore không làm mất dữ liệu được giữ lại theo yêu cầu audit/retention trái hợp đồng.

### Local transaction và outbox

- [ ] Bấm xóa ghi tombstone/PENDING_DELETE và outbox trong cùng local transaction.
- [ ] Nếu insert outbox lỗi, local delete rollback.
- [ ] OperationId duy nhất, ổn định qua retry cùng intent.
- [ ] Một intent mới sau conflict có operationId mới khi backend yêu cầu immutable request.
- [ ] Outbox có owner account/tenant và expected server revision.
- [ ] Worker claim operation atomically; Undo không race với claim/gửi.
- [ ] In-flight operation có lease/recovery sau process death.
- [ ] Timeout không bị coi là server rollback.
- [ ] Response/ack được áp vào đúng account, operation và revision.
- [ ] Không await HTTP trong database transaction.
- [ ] UI dựng từ DB/outbox chứ không chỉ click callback.

### Delta, cursor và chống resurrection

- [ ] Backend phát DELETE event với ID/scope/revision/sequence.
- [ ] Client không chỉ tải active rows mà bỏ qua các sự kiện xóa.
- [ ] Merge engine bảo vệ pending local intent trước remote UPSERT/DELETE.
- [ ] Old UPSERT không được ghi đè confirmed tombstone mới hơn.
- [ ] RESTORE chỉ thông qua sự kiện/quyền mới hợp lệ.
- [ ] Cursor được commit cùng các thay đổi của mỗi trang delta.
- [ ] Duplicate/out-of-order events được xử lý theo protocol.
- [ ] Cursor thuộc đúng account/tenant/query scope.
- [ ] Không suy xóa chỉ từ vắng mặt trong một trang phân trang.
- [ ] Stale client không thể gửi blind writes làm hồi sinh entity.

### Retention, GC và bảo mật

- [ ] Tombstone lưu metadata tối thiểu, không giữ payload nhạy cảm vô hạn.
- [ ] Tombstone GC có retention/ack/forced-resync policy phù hợp.
- [ ] Client offline quá retention window được xử lý bằng full resync/rebase.
- [ ] Full resync không xóa nháp local trước khi snapshot authoritative commit.
- [ ] Xóa file/attachment có cleanup intent/retry; không giả định SQLite rollback file I/O.
- [ ] Dữ liệu account A không bị lộ qua DB/image cache/worker của B.
- [ ] Logout/revoke dẫn đến dừng pending operations sai quyền.
- [ ] Quy trình xóa riêng tư xử lý backup/log/CDN/analytics theo policy, không đánh đồng với tombstone.
- [ ] Không ghi note, ảnh, token hoặc dữ liệu cá nhân vào debug logs.

### Kiểm thử và vận hành

- [ ] Đã thử cả hai thứ tự server nhận DELETE và UPDATE.
- [ ] Đã thử duplicate ACK, lost response, 409/412 và auth errors.
- [ ] Đã thử cursor transaction fail và process death.
- [ ] Đã thử tombstone GC với replica offline lâu ngày.
- [ ] Đã thử create-delete coalescing có dependency và unknown outcome.
- [ ] Đã thử Restore sau confirmed delete theo contract.
- [ ] Đã thử account switch, pending outbox của tài khoản cũ.
- [ ] Đã thử file cleanup và audit retention.
- [ ] Đã thử Android WorkManager/iOS background constraints thực tế.
- [ ] Đã thử VoiceOver/TalkBack, font scale/Dynamic Type lớn.
- [ ] Mọi test chưa chạy phải ghi **NOT RUN**, không suy đoán PASS.

## 38. Tài liệu chính thức để đối chiếu

Các API Room/WorkManager/SwiftData/Core Data và quy tắc HTTP có thể khác nhau theo phiên bản, hệ thống backend và deployment target. Các ví dụ trong bài là **tài liệu giảng dạy**, chưa thay kiểm thử tích hợp với project thật.

### HTTP, SQLite và sync semantics

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa DELETE, 200/202/204/404/409/410/412, conditional requests, If-Match/ETag và idempotent methods.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): begin, commit, rollback, transaction modes và concurrency.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): snapshots, WAL và checkpoint.
- [SQLite — Foreign Keys](https://www.sqlite.org/foreignkeys.html): quan hệ/xóa liên quan và các ràng buộc.
- [SQLite — Result Codes](https://www.sqlite.org/rescode.html): constraint, busy, I/O/full và xử lý lỗi.

### Android

- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth, đồng bộ và chiến lược dữ liệu ngoại tuyến.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entities, DAO, transactions và schema.
- [Android Developers — Accessing data using DAOs](https://developer.android.com/training/data-storage/room/accessing-data): suspend queries và reactive Flow.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): nâng cấp schema không làm mất dữ liệu.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable scheduling, constraints và retry.

### iOS

- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): managed object graph và persistent stores.
- [Apple Developer — NSPersistentContainer](https://developer.apple.com/documentation/coredata/nspersistentcontainer): viewContext và background contexts.
- [Apple Developer — NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext): save/rollback/concurrency.
- [Apple Developer — Using Core Data in the Background](https://developer.apple.com/documentation/coredata/using-core-data-in-the-background): object IDs, background contexts và merge.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata): ModelContainer, ModelContext, models.
- [Apple Developer — ModelActor](https://developer.apple.com/documentation/swiftdata/modelactor): actor isolation cho SwiftData.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): tác vụ nền theo điều kiện iOS.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): client HTTP và cancellation.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): kiểm soát lưu trữ, xác thực và bảo vệ dữ liệu nhạy cảm trên mobile.

## 39. Kết luận

**Trong ứng dụng offline-first, xóa là một sự kiện cần được đồng bộ, không chỉ là hành động bỏ một row khỏi danh sách.** Khi nhiều thiết bị có thể offline và cập nhật cùng tài nguyên, một hệ thống đúng cần kết hợp:

1. **Tombstone có phiên bản:** giữ đủ ID/scope/revision/sequence để mọi replica học được việc xóa, không giữ payload nhạy cảm vô hạn.
2. **Local outbox atomic:** lưu ý định xóa và pending operation cùng transaction; UI chỉ báo đã lưu local sau COMMIT.
3. **Server preconditions và idempotency:** chống DELETE/UPDATE từ bản cũ và retry an toàn khi response mất.
4. **Merge rõ xung đột:** xử lý delete-vs-update, offline create/delete, Undo và Restore theo semantics nghiệp vụ; không áp một phép last-write-wins bằng giờ thiết bị tùy tiện.
5. **Cursor transaction và retention:** không bỏ qua DELETE khi apply delta lỗi; không dọn tombstone trước khi có chiến lược bảo vệ client offline lâu ngày, bao gồm full resync.
6. **Bảo mật và data lifecycle:** cô lập account/tenant, kiểm tra quyền khi sync, dọn file/ảnh/cache/audit theo policy; tombstone không đồng nghĩa xóa vĩnh viễn mọi bản sao.
7. **Trải nghiệm đáng tin cậy:** phân biệt “Đã lưu yêu cầu xóa trên thiết bị”, “Đang chờ đồng bộ”, “Xung đột” và “Đã xóa trên máy chủ”.

Trên Android, **Room, Kotlin Coroutines/Flow và WorkManager** tạo nền tảng để lưu tombstone/outbox, hiển thị state và gửi công việc khi điều kiện cho phép. Trên iOS, **Core Data, SwiftData, Swift Concurrency và background APIs** phục vụ các mục tiêu tương tự nhưng có yêu cầu context/actor isolation riêng. Chỉ khi backend, local database và UI cùng tuân một giao thức revision/cursor/operation ID, ứng dụng mới tránh được dữ liệu bị hồi sinh và có thể xử lý xóa nhất quán giữa nhiều thiết bị.
