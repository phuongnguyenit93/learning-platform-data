# Đồng bộ tăng dần với cursor hoặc mốc thay đổi theo API

Người dùng ứng dụng khảo sát **FieldNotes** lưu hàng trăm phiếu ở điện thoại để làm việc ngoại tuyến. Sau ba ngày không có mạng, server có 12 phiếu mới, 5 phiếu sửa và 2 phiếu đã xóa. Nếu ứng dụng tải lại toàn bộ 50.000 phiếu mỗi lần kết nối, pin, dữ liệu di động và thời gian đồng bộ đều bị lãng phí. Nhưng nếu chỉ hỏi “những phiếu có `updated_at` mới hơn mốc cũ”, ứng dụng có thể **bỏ sót bản ghi bị xóa, thay đổi đến đúng ranh giới thời gian hoặc bản ghi cập nhật trong lúc đang phân trang**.

**Đồng bộ tăng dần (incremental synchronization, delta sync)** là cách lấy **phần thay đổi kể từ một checkpoint tin cậy**, rồi cập nhật nguồn dữ liệu cục bộ mà giao diện đang đọc. Trọng tâm không phải chỉ là một tham số `cursor` hay `since` trên URL, mà là **hợp đồng về thứ tự thay đổi, phân trang ổn định, xử lý xóa, lưu checkpoint nguyên tử, phục hồi sau lỗi và quyền truy cập theo tài khoản**.

Bài thuộc chương **Thiết kế ngoại tuyến**, trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; sử dụng lưu trữ ngoại tuyến, vòng đời ứng dụng, tác vụ nền và cân nhắc giải pháp đa nền tảng. Ví dụ dùng **Retrofit + Room + WorkManager** (Android) và **URLSession + Core Data** (iOS). API `https://api.example.invalid`, tài khoản `test-A`, phiếu `F-204` và token `C-100` là **dữ liệu học tập**, không phải một dịch vụ thật.

> **Quy tắc quan trọng nhất:** Chỉ nâng checkpoint sau khi **tất cả thay đổi của trang đã được áp dụng bền vững**. Nếu dữ liệu được lưu mà checkpoint chưa lưu, có thể nhận lại trang (phải xử lý idempotent). Nếu checkpoint được lưu trước dữ liệu, một lần crash có thể khiến **thay đổi bị mất vĩnh viễn khỏi lần kéo kế tiếp**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt full snapshot, incremental pull, event stream, push notification và upload local outbox.
2. Chọn **opaque cursor/change token** hoặc **watermark timestamp/sequence** phù hợp với bảo đảm của backend.
3. Định nghĩa hợp đồng API cho trang thay đổi: thứ tự, giới hạn, `nextCursor`, điều kiện kết thúc, xóa, scope và token hết hiệu lực.
4. Giải thích vì sao một timestamp đơn lẻ hoặc `OFFSET/LIMIT` không đủ để đồng bộ chính xác khi dữ liệu thay đổi liên tục.
5. Thiết kế bootstrap snapshot nhất quán với việc ghi đang diễn ra và quy trình tái đồng bộ toàn phần.
6. Áp dụng upsert/delete một cách **idempotent**, chống trùng trang, hồi đáp muộn và phiên đăng nhập đổi account.
7. Lưu **thay đổi và cursor trong cùng transaction** local, chỉ tiến cursor theo một chiều đúng contract.
8. Phân biệt local dirty draft/outbox với bản server và tránh ghi đè công việc chưa upload.
9. Triển khai client pull trên Android/iOS, tổ chức lịch chạy nền, cancellation và retry có giới hạn.
10. Viết test với nhiều trang, cập nhật/xóa đồng thời, cursor expired, process death, thay đổi quyền và nhiều thiết bị.

## 2. Kiến trúc offline-first và nguồn sự thật cho UI

Mô hình cơ bản:

~~~mermaid
flowchart TD
    UI["Compose / SwiftUI: quan sát dữ liệu"] --> DB["Local database: Room / Core Data"]
    EDIT["User edits offline"] --> TX["Local transaction: draft + outbox"]
    TX --> DB
    BG["Sync coordinator"] --> PULL["Pull /changes theo cursor"]
    PULL --> API["Authorized backend change feed"]
    API --> PULL
    PULL --> MERGE["Validate, merge, commit page + cursor"]
    MERGE --> DB
    BG --> PUSH["Push outbox operations"]
    PUSH --> API
    DB --> BG
~~~

**UI đọc từ local store** và phản ứng với các thay đổi do sync worker ghi. Đây là lựa chọn kiến trúc phù hợp với offline-first vì:

- Mất mạng không khiến màn hình phụ thuộc trực tiếp một request GET mới hiển thị được dữ liệu đã lưu.
- Thay đổi từ mạng, thao tác local và lần khởi động mới đi qua cùng bộ quy tắc repository.
- Một màn hình đóng không làm mất `PENDING` operations đã được commit.
- “Đã lưu trên máy” **khác** “server đã nhận thành công”; UI cần hiển thị hai trạng thái.

**Hai chiều đồng bộ độc lập nhưng phối hợp:**

- **Pull:** server → local, đọc các sự kiện/bản ghi thay đổi kể từ checkpoint.
- **Push:** local outbox → server, gửi các thao tác người dùng đã cam kết, với operation ID/idempotency và base revision.

Một hệ thống có thể push trước pull, pull trước push hoặc xen kẽ tùy conflict policy. **Không cho việc kéo dữ liệu xóa hoặc ghi đè mất một bản nháp còn PENDING chỉ vì server chưa biết bản local đó.**

## 3. “Tăng dần” là tăng theo cái gì?

| Cơ chế | Ý tưởng | Điểm mạnh | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Opaque cursor/delta token** | Server trả token mô tả vị trí trong change feed/snapshot | Ẩn chi tiết thứ tự, có thể hỗ trợ phân trang và scope | Token hết hạn, mất hiệu lực khi đổi scope, cần contract rõ |
| **Monotonic change position** | `change_seq > last_seq` | Gọn, kiểm tra tiến độ rõ | Phải đảm bảo thứ tự **visibility/commit**, không chỉ auto-increment |
| **Timestamp watermark** | `changed_at > last_time` | Dễ bổ sung vào API đã có | Timestamp trùng, độ chính xác, đồng hồ, delete, commit races |
| **Composite watermark** | `(changed_at, event_id) > (T, ID)` | Phân biệt các sự kiện cùng mốc | Vẫn cần thứ tự bất biến, snapshot/fence và tombstone |
| **Snapshot/full scan** | Tải tập dữ liệu hiện tại theo trang | Dùng cho bootstrap/reconciliation | Nặng, phải bảo vệ local dirty/outbox |
| **HTTP ETag/304** | Kiểm tra phiên bản một resource/representation | Tránh tải lại response giống nhau | Không tự thành feed bao gồm mọi tạo/sửa/xóa |

**Cursor không có nghĩa là offset.** Một opaque cursor có thể chứa snapshot ID, vị trí change log, filter/tenant/permission scope và thời hạn; client không nên tự sửa hoặc giải mã dựa trên cấu trúc nội bộ của server.

### 3.1. Chỉ biết “bản ghi mới” là chưa đủ

Giả sử cache có F-205. Server đã xóa F-205. API chỉ trả danh sách các row hiện tại có `updated_at > T` sẽ **không trả F-205**, nên F-205 vẫn nằm trên điện thoại vô thời hạn. Muốn incremental sync đúng cần một trong các cơ chế:

- **Tombstone/delete event:** feed trả `DELETE F-205`.
- **Change log:** bao gồm sự kiện tạo/sửa/xóa/di chuyển quyền truy cập.
- **Periodic authoritative reconciliation:** quét danh sách resource và phát hiện bản ghi không còn tồn tại, với quy tắc tránh xóa local dirty data.

## 4. Hợp đồng API tối thiểu

Trước khi viết client, chốt với backend những điều sau:

| Thuộc tính | Backend phải nói rõ |
| --- | --- |
| **Scope** | Feed theo account, tenant, collection, filter, role hay device? |
| **Identity** | ID nào định danh record, có ổn định khi đổi owner/move không? |
| **Order** | Mỗi event có thứ tự bền vững, không thay đổi khi phân trang không? |
| **Consistency** | Page 1 và page 2 có thuộc cùng một snapshot/fence không? |
| **Pagination** | Khi nào `nextCursor` hợp lệ, khi nào là trang cuối? |
| **Checkpoint** | Cursor đại diện **đã xử lý đến đâu** và có thể dùng lại không? |
| **Replay** | Events/pages có thể lặp không; clients phải idempotent tới mức nào? |
| **Deletes** | Có tombstone/removed event và cả “mất quyền truy cập” không? |
| **Version** | Mỗi record có `serverVersion`/revision để phát hiện stale update không? |
| **Retention** | Tombstone/change history được giữ bao lâu? Cursor hết hạn trả gì? |
| **Errors** | 401, 403, 409, 410, 429, 5xx và các error code cụ thể? |
| **Payload** | Có thể chỉ thay một vài field hay luôn là bản ghi đầy đủ? |
| **Recovery** | Token hỏng/đổi filter/đổi quyền: full resync có bảo vệ outbox thế nào? |
| **Security** | Token có bị ràng buộc account/scope và có thể lộ thông tin không? |

Nếu backend không thể phát change feed hoàn chỉnh, **không quảng cáo incremental sync là lossless**. Có thể dùng `updatedAfter` với overlap và full reconciliation định kỳ nhưng phải nêu rõ giới hạn.

## 5. Scope và identity: mỗi tập dữ liệu có một checkpoint

Một cursor cho `test-A/drafts` **không được tái sử dụng** cho `test-B/drafts`. Tương tự, feed của `drafts?status=OPEN` khác feed của `drafts?status=ALL`: khi một phiếu đổi từ OPEN sang CLOSED, nếu backend không phát sự kiện rời tập lọc thì client có thể giữ phiếu cũ trong màn hình OPEN mãi.

### 5.1. Khóa checkpoint đúng scope

~~~text
SyncScope {
    authIssuer: "https://auth.example.invalid"
    accountId:  "test-A"
    tenantId:   "tenant-1"
    collection: "drafts"
    filterHash: "ALL:v1"
    schemaFeedVersion: 1
}

SyncCheckpoint {
    scopeKey:   hash(stable scope fields)
    cursor:     "C-100"
    updatedAt:  server-or-local metadata for display only
}
~~~

Hash/scope fields chỉ để định danh ở client; không thay thế authorization server. Không gửi cursor của A dưới token của B để “thử xem backend trả gì”. Checkpoint nên nằm trong **cùng local database với dữ liệu đang cập nhật**, không phải trong UI `rememberSaveable`/`@SceneStorage`.

### 5.2. Khi quyền hoặc filter thay đổi

- Logout A → chặn requests cũ và partition cache/cursor/outbox A.
- Login B → bootstrap hoặc dùng checkpoint **riêng** của B theo chính sách.
- Backend bỏ quyền xem phiếu → feed phải báo tombstone/“removed from scope”, hoặc cần resync trên tập có quyền hiện tại.
- Filter/order thay đổi → cursor có thể không còn tương thích; phải reset đúng scope, không tiếp tục từ token khác.
- Đổi phiên bản representation → negotiate feed version/migrate cache; một cursor có thể cần tái cấp.

**Không thể phát hiện việc mất quyền bằng cách chỉ xét `updated_at` của entity**, vì việc thay đổi ACL có thể không sửa chính row của entity.

## 6. Bootstrap: xây dữ liệu ban đầu không để lọt thay đổi

Lần cài mới không có cursor. Có hai phương án chính, tùy backend:

### 6.1. Full snapshot kết hợp delta barrier

~~~mermaid
sequenceDiagram
    participant App as Mobile app
    participant API as Sync API
    App->>API: Start snapshot for scope A/drafts
    API-->>App: snapshotId=S1, barrier=C-100
    loop Snapshot pages
        App->>API: GET snapshot page using stable snapshot token
        API-->>App: Records from same logical snapshot
        App->>App: Persist page as staging / versioned scope
    end
    App->>App: Reconcile snapshot + local dirty records
    App->>App: Atomically establish baseline C-100
    App->>API: GET /changes?cursor=C-100
    API-->>App: Events after barrier, including concurrent edits
~~~

**Điều kiện không thể bỏ qua:** `barrier=C-100` phải có nghĩa “mọi thay đổi đã phản ánh trong snapshot đến vị trí C-100 hoặc sẽ có trong feed sau đó”. Nếu snapshot chỉ là danh sách OFFSET đang đổi, còn token lại lấy trước/sau tùy ý, **có thể tạo khoảng trống** giữa snapshot và delta feed.

### 6.2. Dùng delta endpoint để bootstrap

Một số API hỗ trợ bắt đầu từ cursor đặc biệt/không truyền token, đi qua mọi trang, cuối cùng nhận delta token dùng cho lần sau. Khi đó client chỉ cần **một giao thức** cho full và incremental, nhưng vẫn phải phân biệt:

- `nextPageToken/nextLink`: bước tiếp theo của đợt enumeration đang chạy.
- `deltaToken/newStartPageToken/deltaLink`: checkpoint để theo dõi **những thay đổi sau khi đã kết thúc** đợt enumeration.

Hai loại token **không mặc nhiên thay nhau được**. Microsoft Graph sử dụng `@odata.nextLink` và `@odata.deltaLink`, Google Drive Changes có `nextPageToken` và `newStartPageToken`; client của từng provider phải tuân semantics riêng, không sao chép literal token qua API khác. Các ví dụ tham khảo nằm cuối bài.

### 6.3. Đừng gán checkpoint ngay khi chỉ mới tạo snapshot

Một lỗi phổ biến:

~~~text
T0  Server trả head cursor C-100.
T1  Client mới tải page 1/10 của snapshot.
T2  App bị kill.
T3  Client khởi động, dùng C-100 để kéo changes.
    9 trang snapshot còn thiếu sẽ không bao giờ xuất hiện
    nếu chúng chưa đổi kể từ C-100.
~~~

Chỉ ghi stable baseline **sau khi toàn bộ snapshot được nhận/validate**; có thể lưu progress pages/staging ở local, nhưng chưa công bố tập đó là fully synced và chưa dùng cursor baseline như một delta checkpoint hoàn tất.

## 7. Thiết kế change log phía server

Với API tự thiết kế, mô hình đáng tin là **change feed có thứ tự bền vững**:

~~~text
ChangeEvent {
    scope             // tenant/account/collection visibility
    position          // strictly ordered change-log position
    eventId           // stable identifier for dedup
    entityId
    operation         // UPSERT | DELETE | REMOVE_FROM_SCOPE
    serverVersion
    representation    // complete record for UPSERT if contract says so
    occurredAt        // informational timestamp, not ordering source
}
~~~

Thao tác ghi business entity và sự kiện change feed nên được commit cùng transaction (transactional outbox/change log). **Quan trọng: cấp một số tăng dần tại thời điểm transaction bắt đầu không tự bảo đảm thứ tự commit.** Ví dụ transaction T1 nhận sequence 101 nhưng chưa commit; T2 nhận 102 và commit trước. Nếu feed cho client đi qua 102 rồi đánh cursor 102 trước khi 101 hiển thị, sự kiện 101 sẽ bị bỏ sót vĩnh viễn. Backend phải xây **vị trí đồng bộ nhất quán với thứ tự visibility/commit**, hoặc có cơ chế fence/scan đảm bảo mọi vị trí trước checkpoint đã an toàn.

### 7.1. Một thứ tự được bảo đảm nghĩa là gì?

Backend phải đảm bảo:

1. Không phát một checkpoint cao hơn khi còn sự kiện **đáng lẽ xuất hiện trước** nhưng chưa được commit/hiển thị.
2. Một event có `position` ổn định qua retry và pagination.
3. Nếu event được ghi thành công và thuộc scope client, event sẽ xuất hiện trong một trang hợp lệ hoặc được phản ánh trong snapshot đã cấp theo contract.
4. Page cursor không bỏ qua events chưa trả; rỗng trang không tự đồng nghĩa đã đến đầu feed nếu server còn xử lý.
5. Mất quyền xem/tombstone được xử lý theo policy (không trả thông tin tài khoản khác).

**Cách làm** có thể dựa vào commit-ordered log/CDC, outbox dispatcher được serialize theo partition, database snapshot/LSN hoặc giải pháp chuyên biệt. Chọn theo infrastructure thật; không mô phỏng thứ tự commit chỉ bằng `MAX(id)` và hy vọng concurrent transactions không xuất hiện.

### 7.2. High-water mark của một đợt kéo

Một đợt kéo có thể đóng băng mục tiêu `highWatermark=C-106` ở lúc bắt đầu, rồi phân trang events trong khoảng `(C-100,C-106]`. Khi trang cuối đã được commit, client có checkpoint `C-106`. Những event mới sau C-106 sẽ nằm ở đợt sau.

~~~text
Existing checkpoint: C-100
First fetch locks logical high-water: C-106
Page 1: events 101,102 -> next C-102
Page 2: events 103,104 -> next C-104
Page 3: events 105,106 -> final C-106
After local commit: checkpoint C-106
New server events 107+ remain for the next poll.
~~~

Không cần giữ snapshot SQL transaction mở nhiều phút qua các HTTP round-trips nếu API dùng retained change log có semantics đủ mạnh. Cursor có thể mã hóa fence/snapshot ID, page position và scope để server trả các trang ổn định.

## 8. REST change feed minh họa: cursor opaque và tombstone

**Hợp đồng giả định FieldNotes v1**: cursor `C-xxx` là token mờ; `hasMore=true` nghĩa là còn trang trong một đợt có fence ổn định; `nextCursor` luôn là vị trí đã cung cấp đầy đủ events của trang. Các API thương mại khác có thể dùng hai token `nextPage`/`delta` riêng; **không suy semantics của chúng từ FieldNotes**.

### 8.1. Request

~~~http
GET /v1/sync/changes?collection=drafts&cursor=C-100&limit=2 HTTP/1.1
Host: api.example.invalid
Authorization: Bearer <redacted>
Accept: application/json
~~~

Mọi request phải kiểm tra auth/scope. `limit=2` chỉ minh họa; server có giới hạn kích thước trang và trả ít hơn tùy chính sách. Không đưa `Authorization` vào query URL hoặc log.

### 8.2. Page 1: cập nhật và xóa

~~~json
{
  "scope": "drafts",
  "changes": [
    {
      "eventId": "evt-101",
      "position": "101",
      "kind": "UPSERT",
      "entityId": "F-204",
      "serverVersion": 8,
      "record": {
        "id": "F-204",
        "accountId": "test-A",
        "note": "Đã kiểm tra khu vực A",
        "revision": 8
      }
    },
    {
      "eventId": "evt-102",
      "position": "102",
      "kind": "DELETE",
      "entityId": "F-205",
      "serverVersion": 9,
      "record": null
    }
  ],
  "nextCursor": "C-102",
  "hasMore": true,
  "highWatermark": "C-106"
}
~~~

**Lưu ý:** `C-102` **chưa phải** kết quả hoàn tất cả đợt C-100→C-106, nhưng có thể là **cursor trang bền vững** nếu backend cho phép resume từ đó. Client chỉ lưu nó sau khi cả hai events đã được apply cùng transaction. Server phải đảm bảo việc tiếp tục với `C-102` không phụ thuộc bí mật vào một page 1 trong RAM đã mất khi app restart.

### 8.3. Page cuối và lần tiếp theo

~~~json
{
  "scope": "drafts",
  "changes": [
    {
      "eventId": "evt-105",
      "position": "105",
      "kind": "UPSERT",
      "entityId": "F-206",
      "serverVersion": 2,
      "record": {
        "id": "F-206",
        "accountId": "test-A",
        "note": "Đã đo nhiệt độ",
        "revision": 2
      }
    },
    {
      "eventId": "evt-106",
      "position": "106",
      "kind": "REMOVE_FROM_SCOPE",
      "entityId": "F-207",
      "serverVersion": 4,
      "record": null
    }
  ],
  "nextCursor": "C-106",
  "hasMore": false,
  "highWatermark": "C-106"
}
~~~

`REMOVE_FROM_SCOPE` nghĩa là resource không còn thuộc tập mà client được phép nhìn thấy (đổi quyền, filter, tenant, move) — **không nhất thiết đã bị xóa khỏi server**. Client cần ẩn/xóa bản sao trong scope cũ theo privacy policy mà không phát sinh operation DELETE lên server.

### 8.4. Tại sao serverVersion vẫn hữu ích khi đã có cursor?

Cursor mô tả **tiến độ của feed**; `serverVersion` mô tả **revision của một entity**. Một record có thể xuất hiện ở nhiều events hoặc trong full snapshot, và request network có thể về muộn. Nếu cache đang giữ revision 9 mà response chỉ mang revision 8, app không được ghi đè bản mới bằng bản cũ. Đồng thời, nếu record local là `PENDING` và chứa ghi chú chưa upload, không được cho bất kỳ remote revision nào xóa local dirty state không qua conflict policy.

## 9. Đồng bộ bằng mốc thời gian: cách đơn giản nhưng nhiều góc khuất

Nếu API chưa có cursor/change log, backend đôi khi cung cấp:

~~~http
GET /v1/drafts/changes?updatedAfter=2026-12-01T10%3A00%3A00.000Z HTTP/1.1
~~~

Ý tưởng: chỉ trả những row có `updated_at` mới hơn checkpoint. **Cách này chỉ đáng tin khi backend có quy tắc timestamps, xóa, pagination và data visibility rõ**, không phải chỉ một cột timestamp được cập nhật tùy ý.

### 9.1. Bỏ sót vì điều kiện lớn hơn (>) và timestamp trùng

~~~text
Row A: updated_at = 10:00:00.000
Row B: updated_at = 10:00:00.000
Page size = 1
Client nhận A, lưu lastTime = 10:00:00.000.
Trang sau WHERE updated_at > lastTime
→ B bị bỏ qua dù chưa nhận.
~~~

Đổi thành `>=` có thể trả lại A liên tục nếu không có **tie-breaker** và điều kiện tiến bộ. Có thể dùng **composite watermark**:

\[
W = (\mathrm{changedAt}, \mathrm{eventId})
\]

Sắp thứ tự lexicographic tăng, chỉ lấy rows/events có cặp lớn hơn watermark:

~~~sql
SELECT event_id, changed_at, entity_id, event_type
FROM change_events
WHERE changed_at > :lastTime
   OR (
        changed_at = :lastTime
        AND event_id > :lastEventId
   )
ORDER BY changed_at ASC, event_id ASC
LIMIT :pageSize;
~~~

**Điều kiện tiền đề:** `event_id` có thứ tự bất biến, so sánh đúng collation, có index phù hợp và backend không phát sự kiện tương lai với cặp thứ tự **nhỏ hơn** watermark đã cấp. Nếu có một event commit muộn với `changed_at` cũ hơn watermark, composite watermark **vẫn bị mất**. Cần commit-order fence hoặc snapshot/change-log semantics, không chỉ SQL đẹp.

### 9.2. Mốc thời gian phải đến từ server

- `updated_at` do **server gán** theo contract, tránh lấy `Date.now()/System.currentTimeMillis()` trên điện thoại rồi dùng làm “since” cho server.
- Chuẩn hóa timezone UTC và độ chính xác (microsecond/millisecond/second) trong JSON, DB và query.
- Không tùy tiện làm tròn từ microsecond về second trước khi lưu watermark.
- Nếu server dùng nhiều nodes, clock skew giữa nodes có thể khiến event của node chậm “đi ngược thời gian”; cần quy tắc chọn timestamp/commit-order đáng tin.
- Nếu update có thể sửa lại `updated_at` về quá khứ, timestamp watermark không còn tin cậy.

### 9.3. Overlap window chỉ là giảm rủi ro, không phải bảo đảm

Một policy tương thích với API legacy:

~~~text
checkpoint = 10:00:00 UTC
next query starts at 09:58:00 UTC (overlap 2 min)
deduplicate by stable entityId + version/changeEventId
reconcile or full scan periodically
~~~

Overlap giúp đỡ khi timestamp precision hoặc clock skew nằm trong cửa sổ đã biết, **không ngăn mọi bỏ sót** khi update đến muộn hơn cửa sổ, records bị hard-delete, server giữ timestamps cũ hay filter/ACL đổi. Cửa sổ 2 phút chỉ là **ví dụ**, không phải giá trị chung.

### 9.4. Nên dùng changedAt của entity hay của change event?

Nếu chỉ cần **trạng thái mới nhất** của record và có cơ chế phát hiện deletes, entity `updatedAt` có thể đủ cho một ứng dụng đơn giản với contract chặt. Nếu cần **mọi operation**, lịch sử sửa/xóa/move, hoặc nhiều updates giữa hai lần sync, nên dùng **event log** có sequence/time riêng. “Có cập nhật một lần” và “đã có ba sự kiện chỉnh sửa” là hai yêu cầu khác nhau.

## 10. Pagination: vì sao OFFSET/LIMIT dễ bỏ sót

Một API `GET /drafts?updatedAfter=T&offset=100&limit=100` có thể bị sai nếu các row được thêm/xóa khi client đang đọc:

~~~text
Page 1: OFFSET 0, LIMIT 2 → A, B
Trong lúc đó, row A bị xóa.
Danh sách mới: B, C, D
Page 2: OFFSET 2, LIMIT 2 → D
→ C bị bỏ sót.
~~~

**Keyset pagination** hoặc cursor cố định theo snapshot/change-log position có thể tránh lỗi này khi backend đảm bảo thứ tự và fence. Không có gì bảo đảm chỉ cần đổi từ `offset` sang `cursor` là tự đúng; semantics của cursor phải được định nghĩa.

### 10.1. Một trang phải tự mô tả checkpoint

Các dạng hợp lý:

- **Per-page resumable cursor:** mỗi trang có `nextCursor` bền, có thể tiếp tục sau restart. Ghi cursor trang cùng transaction apply.
- **Next page + final delta token:** trong đợt enumeration dùng `nextPageToken`; chỉ cuối đợt mới nhận `deltaToken` ổn định cho lần sau. Có thể persist **progress tạm** của đợt (staging) nhưng không gán nextPage thành final delta checkpoint.
- **One-shot full delta:** API trả toàn bộ thay đổi trong một response có checkpoint; phù hợp dữ liệu nhỏ, cần body size và timeout rõ.

Nếu response là trang rỗng nhưng `hasMore=true` hoặc có `nextPageToken`, vẫn phải tiếp tục theo contract. **Số phần tử ít hơn limit không tự có nghĩa là trang cuối**.

### 10.2. Cursor phải đi tới (forward progress)

Server không được trả `nextCursor` mãi bằng cursor cũ với `hasMore=true` mà không có tiến bộ, trừ khi có quy tắc retry/long polling và deadline rõ. Client có thể giới hạn **số trang, thời gian, byte, trang lặp** để phát hiện vòng vô hạn; đây là safety guard, không phải phép suy ra dữ liệu đã sync xong.

## 11. Chỉ ghi checkpoint sau khi apply page thành công

Một transaction local nên làm đồng thời:

1. Đọc checkpoint hiện hành cho đúng account/collection/filter.
2. So với cursor **đã dùng để request**; nếu worker khác đã tiến thì bỏ trang cũ hoặc xử lý lại theo policy.
3. Validate response: scope, schema version, order và data.
4. Apply từng `UPSERT/DELETE/REMOVE_FROM_SCOPE` theo version/dirty policy.
5. Lưu `nextCursor` hoặc page progress **trong cùng database transaction**.
6. Commit; chỉ sau đó mới xem trang đã được chấp nhận.

~~~mermaid
sequenceDiagram
    participant Worker as Sync worker
    participant API as Change API
    participant DB as Local DB transaction
    Worker->>API: GET cursor=C-100
    API-->>Worker: Events 101,102; next C-102
    Worker->>DB: Begin transaction; checkpoint must be C-100
    DB->>DB: Apply UPSERT F-204
    DB->>DB: Apply DELETE F-205 / preserve dirty
    DB->>DB: Set checkpoint = C-102
    alt Commit success
        DB-->>Worker: ACK local commit
        Worker->>API: GET cursor=C-102
    else Crash / disk full
        DB-->>Worker: No committed checkpoint C-102
        Worker->>API: Retry C-100 later
    end
~~~

### 11.1. Tại sao “checkpoint trước” nguy hiểm?

~~~text
Receive [event101, event102]
Write cursor = C-102 to Preferences.
Crash BEFORE writing event102 to Room.
Next app start asks after C-102.
→ event102 never fetched again: data loss.
~~~

### 11.2. “Dữ liệu trước, cursor sau” có thể ổn khi được idempotent

~~~text
Persist event101/102.
Crash BEFORE cursor update.
Next start fetches event101/102 again.
Apply idempotent by eventId/version.
→ No lost data, but duplicate processing avoided.
~~~

Tốt hơn: transaction dữ liệu + checkpoint **nguyên tử trong cùng store**. Nếu dùng Room cho records nhưng DataStore/UserDefaults cho cursor, không có transaction chung; phải thiết kế recovery/dedup để đạt behavior tương đương. **Không coi ghi vào hai file/DB khác nhau là atomic chỉ vì hai lời gọi nằm trong một coroutine/Swift Task.**

### 11.3. “Exactly once delivery” và “exactly once effects”

HTTP requests có thể lặp; server có thể trả event hai lần; client có thể crash. Thực tế nên thiết kế theo **at-least-once delivery + idempotent effects**:

- Stable `eventId` hoặc remote version/position để nhận ra replay.
- Upsert chỉ khi version mới hơn hoặc bằng và payload đúng contract.
- Delete tombstone giữ enough metadata để replay không hồi sinh record cũ.
- Cursor tiến cùng transaction; không phát side-effect notification hoặc upload mới mỗi lần replay.
- Client UI observe state; không phát nhiều toast vì cùng event được nhận lại.

## 12. Tombstones, xóa vật lý và thay đổi quyền

| Sự kiện | Server response | Client handling |
| --- | --- | --- |
| CREATE/UPDATE | UPSERT kèm full record/version | Upsert remote shadow, merge policy |
| Soft delete | DELETE kèm ID, deletion version | Ẩn/xóa cached server record, bảo vệ local dirty |
| Hard delete trên server | Tombstone retained trong feed | Remove/mark deleted theo policy |
| Resource bị chuyển tenant | REMOVE_FROM_SCOPE | Không hiện trong scope cũ, không phát xóa server |
| User mất quyền | Removed/permission-change event hoặc rebootstrap | Xóa/ẩn dữ liệu không còn được phép đọc |
| Record ra khỏi filter OPEN | Removal from filtered set | Tránh cache OPEN giữ record cũ |
| Record đã có local PENDING edit | DELETE/CONFLICT server | Giữ local work, đưa vào Conflict/NeedsReview |

### 12.1. Tombstone cần được giữ bao lâu?

Nếu app có thể offline 30 ngày nhưng server chỉ giữ tombstones 7 ngày, sau 30 ngày client **không thể dựa vào feed cũ để biết mọi delete**. Cần token expiry + full resync/authoritative comparison, hoặc retention đủ dài theo product requirements. Không giữ tombstones “vĩnh viễn” mà bỏ qua privacy/retention và storage cost.

### 12.2. Không xóa nhầm local dirty record

Giả sử local F-205 đang `PENDING` note mới, server phát DELETE F-205:

- Có thể server đã xóa bởi thiết bị khác hoặc user mất quyền.
- Không âm thầm xóa local unsynced note; lưu conflict/recovery theo policy, đồng thời **không tiếp tục hiển thị nội dung nhạy cảm nếu quyền đã bị thu hồi**.
- Server authorization cuối cùng quyết định có thể khôi phục/upload hay không.
- “Giữ dữ liệu để recovery” và “cho user tiếp tục xem” là **hai quyền khác nhau**.

### 12.3. Delete event đến sau update trong feed

Nếu event update revision 4 tới muộn sau tombstone revision 5, local version guard phải không “hồi sinh” row. Một bảng metadata tombstone (`lastRemoteVersion`, `lastPosition`) có thể cần tồn tại ngay cả khi record đã bị xóa khỏi UI cache.

## 13. Mô hình local data: remote shadow + local edit + checkpoint

Khi app có offline edits, tránh dùng một bảng record duy nhất có cột `note` rồi mọi server delta **REPLACE` vào chính note đó. Một thiết kế rõ ràng là:

~~~text
RemoteDraft {
    accountId, id, serverRevision,
    serverNote, remoteDeleted, lastRemotePosition
}
LocalDraftEdit {
    accountId, id, localRevision, baseServerRevision,
    editedNote, dirtyState = PENDING | CONFLICT | ...
}
SyncCheckpoint {
    scopeKey, cursor, feedVersion, lastSuccessAt
}
OutboxOperation {
    accountId, operationId, draftId,
    baseServerRevision, payloadVersion,
    state, retryCount
}
~~~

UI/domain repository tạo `DraftViewState`:

- Nếu không có local edit: render remote shadow/acknowledged record.
- Nếu có local PENDING: ưu tiên user edit theo policy, kèm nhãn chưa đồng bộ.
- Nếu có remote DELETE/conflict: hiện cần xử lý/khóa truy cập theo quyền và privacy.
- Khi server ack đúng operation/revision: đánh local edit là SYNCED/clear theo policy.

Tách remote shadow không phải bắt buộc cho mọi app, nhưng giúp tránh **server pull ghi đè local work** và giúp kiểm thử logic merge rõ.

### 13.1. Lưu metadata ngay cả khi UI không hiển thị

Remote record đã deleted có thể vẫn cần `serverRevision` và tombstone metadata để ngăn replay. Nếu user logout, cache/outbox/checkpoint cần partition hoặc xóa theo retention policy. Không giữ bản sao server nhạy cảm để “tránh sync lại” trái với quyền truy cập.

## 14. Trật tự local: version, position và hai worker cạnh tranh

Một app có thể sync từ startup và WorkManager cùng lúc. Hai worker cùng kéo `C-100`, request B trả trước request A.

**Đừng chỉ đặt lock ở UI.** Cần một owner per scope và guard ở DB:

~~~text
workerA fetches from C-100 → page 101..102
workerB fetches from C-100 → page 101..102
workerB commits data + checkpoint C-102
workerA attempts transaction:
    expectedCursor C-100 != stored C-102
    → abort/skip old page, reload checkpoint
~~~

Nếu không có guard, worker A có thể ghi cursor C-102 trong lúc worker C đã tiến tới C-106, gây **checkpoint regression**. Ngoài lock theo scope, transaction compare-and-set với expected cursor mới là tuyến phòng thủ bền vững qua process restarts. Nếu có nhiều app processes/extensions cùng truy cập store, in-process `Mutex`/actor **không thay được database guard hoặc interprocess coordination**.

## 15. Android: API Retrofit cho change pages

Ví dụ dùng Retrofit + Kotlin coroutines, và JSON keys của FieldNotes ở mục 8. Retrofit instance/OkHttpClient nên được tái sử dụng và inject; access token đến từ session owner, không hardcode trong repository.

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Query

data class RemoteDraftDto(
    val id: String,
    val accountId: String,
    val note: String,
    val revision: Long
)

data class ChangeDto(
    val eventId: String,
    val position: String,
    val kind: String,
    val entityId: String,
    val serverVersion: Long,
    val record: RemoteDraftDto?
)

data class ChangePageDto(
    val scope: String,
    val changes: List<ChangeDto>,
    val nextCursor: String,
    val hasMore: Boolean,
    val highWatermark: String
)

interface SyncApi {
    @GET("v1/sync/changes")
    suspend fun changes(
        @Query("collection") collection: String,
        @Query("cursor") cursor: String,
        @Query("limit") limit: Int
    ): ChangePageDto
}
~~~

Đây là **DTO schema minh họa**; Retrofit cần một JSON converter đã cấu hình. `position` và `nextCursor` để dạng String để không mất độ chính xác khi transit qua JavaScript/proxy và vì **không được tự tính toán opaque cursor**. Client cần validate `kind`, account/scope, version, record presence, page bounds và token. Trong production nên dùng enum/parser có **unknown event fallback**: không được skip một event chưa hiểu rồi lưu cursor tiến qua nó; hãy fail-safe yêu cầu cập nhật client hoặc resync theo version policy.

### 15.1. Không tự gắn Bearer vào mọi host

HTTPS/host allowlist, Authorization header đúng audience, không log token/cursor nhạy cảm. Nếu access token hết hạn, một session coordinator thực hiện refresh single-flight theo auth contract, rồi request GET có thể retry một lần với token mới. **401 khác 403**, và một lần auth failure không cho phép chuyển cursor.

## 16. Android: Room transaction áp dụng page và checkpoint

Dưới đây là sườn dùng **Room 2.x `androidx.room`** với coroutines; nếu dự án dùng Room 3.x thì điều chỉnh APIs/SQLiteDriver theo version. Điều cốt lõi là **cùng transaction áp dụng data + cập nhật checkpoint**.

### 16.1. Checkpoint entity và DAO

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query

@Entity(tableName = "sync_checkpoints")
data class SyncCheckpointEntity(
    @PrimaryKey val scopeKey: String,
    val cursor: String,
    val feedVersion: Int
)

@Dao
interface CheckpointDao {
    @Query(
        "SELECT * FROM sync_checkpoints " +
        "WHERE scopeKey = :scopeKey LIMIT 1"
    )
    suspend fun get(scopeKey: String): SyncCheckpointEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun put(checkpoint: SyncCheckpointEntity)
}
~~~

`REPLACE` ở **checkpoint table** với primary key đơn và không có child foreign keys có thể chấp nhận trong ví dụ này. Không áp dụng mù `REPLACE` cho draft/attachment có foreign keys: SQLite REPLACE có thể xóa row cũ, kích hoạt delete cascades. Với domain data, nên dùng update/upsert có kiểm tra version.

### 16.2. Repository đảm bảo atomic page apply

~~~kotlin
import androidx.room.RoomDatabase
import androidx.room.withTransaction

class SyncRepository(
    private val db: RoomDatabase,
    private val checkpointDao: CheckpointDao,
    private val draftChanges: RemoteDraftChangesDao
) {
    suspend fun applyPage(
        scopeKey: String,
        expectedCursor: String,
        page: ChangePageDto
    ): Boolean {
        require(page.scope == "drafts")
        require(page.nextCursor.isNotBlank())
        require(page.changes.size <= 500)

        return db.withTransaction {
            val old = checkpointDao.get(scopeKey)
            if (old?.cursor != expectedCursor) {
                return@withTransaction false
            }

            for (change in page.changes) {
                when (change.kind) {
                    "UPSERT" -> {
                        val body = requireNotNull(change.record)
                        require(body.id == change.entityId)
                        // Implement conditional insert/update:
                        // only if newer remote revision; do not
                        // replace local PENDING edits.
                        draftChanges.applyUpsert(
                            scopeKey, change, body
                        )
                    }
                    "DELETE", "REMOVE_FROM_SCOPE" -> {
                        // Preserve tombstone/version metadata.
                        // Keep unsynced edits in separate storage.
                        draftChanges.applyRemoval(
                            scopeKey, change
                        )
                    }
                    else -> error("Unsupported change kind")
                }
            }

            checkpointDao.put(
                SyncCheckpointEntity(
                    scopeKey = scopeKey,
                    cursor = page.nextCursor,
                    feedVersion = 1
                )
            )
            true
        }
    }
}
~~~

`RemoteDraftChangesDao` là **interface domain adapter do dự án phải hiện thực**, không phải Room API có sẵn. Bắt buộc bảo vệ `eventId`/`serverVersion`/scope, stale revisions và tombstone. `scopeKey` phải được ràng buộc với account/tenant/filter; một kiểm tra `page.scope == "drafts"` **chưa đủ chứng minh server trả đúng account**. Hãy đối chiếu request context/token/session generation cùng metadata xác thực và từ chối response cũ trước khi commit.

Các `require` nằm ngoài/ở trong transaction và các DAO functions có thể ném exception để rollback. **Đừng catch exception trong transaction rồi vẫn update cursor** nếu một event chưa được apply. Để hỗ trợ bootstrap, checkpoint ban đầu cần tạo record với token hợp lệ theo contract; nếu `old==null`, ví dụ chủ động trả `false` và yêu cầu bootstrap riêng.

### 16.3. Sync loop chỉ nhận trang tiếp sau commit

~~~kotlin
suspend fun pullUntilCaughtUp(
    api: SyncApi,
    repository: SyncRepository,
    scopeKey: String,
    startCursor: String
) {
    var cursor = startCursor
    var pages = 0

    do {
        check(pages++ < 100) {
            "Sync page budget exhausted"
        }
        val page = api.changes(
            collection = "drafts",
            cursor = cursor,
            limit = 100
        )

        val applied = repository.applyPage(
            scopeKey, cursor, page
        )
        if (!applied) {
            // Another worker changed the checkpoint.
            // Reload and reschedule instead of overwriting.
            return
        }

        cursor = page.nextCursor
        if (!page.hasMore) return
    } while (true)
}
~~~

Đây là **vòng kéo có giới hạn 100 trang** minh họa. Nếu đạt budget, nên lưu trạng thái **chưa hoàn tất nhưng đã checkpoint từng trang** và lên lịch tiếp, không báo Synced toàn bộ. Production cần auth/session epoch check, cancellation, timeout/retry, scope/version validation, metrics, page sequence guard và xử lý token expired. **Không tính “tổng số sự kiện đã nhận” là số row thay đổi**, vì một entity có thể xuất hiện nhiều events.

## 17. Android: WorkManager, cache và lifecycle

Pull sync nên chạy theo **owner dài hạn của công việc**, không chỉ vì một màn hình Compose đang hiển thị. Android WorkManager phù hợp với công việc có thể hoãn, cần được duy trì qua process death theo các điều kiện OS; không bảo đảm chạy tức thì hoặc chạy khi user force-stop.

### 17.1. Scheduler minh họa

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleDraftDeltaSync(
    context: Context,
    accountKey: String
) {
    val request = OneTimeWorkRequestBuilder<DraftDeltaWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()

    WorkManager.getInstance(context)
        .enqueueUniqueWork(
            "draft-delta-" + accountKey,
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

`DraftDeltaWorker` là **Worker do app cài đặt**. Ở production:

- Dữ liệu input nên là **account/job identifier không bí mật**, không phải bearer token hay cursor chứa sensitive scope. Với identifier thực, tránh đưa PII vào WorkManager name/telemetry.
- Worker đọc checkpoint hiện hành từ Room và lấy credential mới từ session owner **đúng account**; logout A rồi login B không được lấy token B để sync A.
- WorkManager có thể **chạy lại** do retry/process restart; apply page phải idempotent.
- `NetworkType.CONNECTED` không bảo đảm backend reachable. Captive portal, DNS/proxy, `429` và `503` vẫn phải được xử lý.
- Khi job hết budget/cancel vì constraint, đã commit được tới trang nào thì checkpoint ở đó; không tự đánh dấu “đã cập nhật toàn bộ”.
- Tránh tạo nhiều unique jobs cho cùng một scope khi user bấm refresh liên tục; dùng scheduler/coordinator phân biệt manual refresh và periodic sync.

### 17.2. Không để UI Compose điều khiển cursor

Compose có thể quan sát `Flow<List<Draft>>` từ Room và render trạng thái `LastSyncedAt`. Chỉ nút “Làm mới” **yêu cầu** sync coordinator lên lịch, không tự cập nhật cursor hay xóa DB. UI có thể hiển thị kết quả remote được nạp theo từng trang đã commit, nhưng nên đánh dấu `Syncing/PartiallyUpdated` khi đợt chưa kết thúc để người dùng hiểu độ mới.

### 17.3. Đổi phiên đăng nhập trong lúc page đang tải

Một request mang `scopeKey=test-A/drafts` và `sessionEpoch=41`. User logout A rồi login B, epoch thành 43. API response A về muộn phải bị từ chối **trước transaction**; repository cũng phải kiểm tra owner/epoch trong state được phối hợp bền vững. Nếu chưa có session validity, không được hiển thị data A cho B chỉ vì raw DTO trông hợp lệ.

## 18. iOS: URLSession tải delta page có kiểm tra status

SwiftUI không cần trực tiếp gọi HTTP ở `body`. Repository/SyncCoordinator được inject `URLSession`, base URL HTTPS và session provider; chỉ request context được phép gắn Authorization.

### 18.1. Swift Codable DTO

~~~swift
import Foundation

struct RemoteDraft: Decodable, Sendable {
    let id: String
    let accountId: String
    let note: String
    let revision: Int64
}

struct DeltaChange: Decodable, Sendable {
    let eventId: String
    let position: String
    let kind: String
    let entityId: String
    let serverVersion: Int64
    let record: RemoteDraft?
}

struct DeltaPage: Decodable, Sendable {
    let scope: String
    let changes: [DeltaChange]
    let nextCursor: String
    let hasMore: Bool
    let highWatermark: String
}

enum DeltaAPIError: Error {
    case invalidURL
    case invalidResponse
    case unauthorized
    case forbidden
    case expiredCursor
    case rateLimited
    case serverUnavailable
    case unexpectedStatus(Int)
}
~~~

`kind` ở dạng String chỉ để minh họa response JSON; adapter phải validate một tập giá trị được hỗ trợ và fail-safe nếu gặp loại event mới. Không decode unknown kind rồi bỏ qua khi vẫn lưu cursor.

### 18.2. GET /changes có query encoding

~~~swift
import Foundation

struct DeltaHTTPClient {
    let baseURL: URL
    let session: URLSession

    func fetchPage(
        cursor: String,
        accessToken: String
    ) async throws -> DeltaPage {
        guard baseURL.scheme == "https",
              baseURL.host == "api.example.invalid" else {
            throw DeltaAPIError.invalidURL
        }

        let endpoint = baseURL
            .appendingPathComponent("v1")
            .appendingPathComponent("sync")
            .appendingPathComponent("changes")

        guard var components = URLComponents(
            url: endpoint,
            resolvingAgainstBaseURL: false
        ) else {
            throw DeltaAPIError.invalidURL
        }

        components.queryItems = [
            URLQueryItem(name: "collection", value: "drafts"),
            URLQueryItem(name: "cursor", value: cursor),
            URLQueryItem(name: "limit", value: "100")
        ]

        guard let url = components.url else {
            throw DeltaAPIError.invalidURL
        }

        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Accept"
        )
        request.setValue(
            "Bearer " + accessToken,
            forHTTPHeaderField: "Authorization"
        )

        let (data, rawResponse) =
            try await session.data(for: request)

        guard let http =
            rawResponse as? HTTPURLResponse else {
            throw DeltaAPIError.invalidResponse
        }

        switch http.statusCode {
        case 200:
            let page: DeltaPage
            do {
                page = try JSONDecoder().decode(
                    DeltaPage.self,
                    from: data
                )
            } catch {
                throw DeltaAPIError.invalidResponse
            }

            guard page.scope == "drafts",
                  !page.nextCursor.isEmpty,
                  page.changes.count <= 500 else {
                throw DeltaAPIError.invalidResponse
            }
            return page

        case 401:
            throw DeltaAPIError.unauthorized
        case 403:
            throw DeltaAPIError.forbidden
        case 410:
            throw DeltaAPIError.expiredCursor
        case 429:
            throw DeltaAPIError.rateLimited
        case 500...599:
            throw DeltaAPIError.serverUnavailable
        default:
            throw DeltaAPIError.unexpectedStatus(
                http.statusCode
            )
        }
    }
}
~~~

**Quan trọng:** `URLSession.data(for:)` **không tự ném lỗi chỉ vì server trả HTTP 401/410/500**; phải đọc `HTTPURLResponse.statusCode`. Ngược lại `URLError.notConnectedToInternet`/`timedOut` thuộc transport error. Trong production:

- Validate Content-Type/body size/field limits, cursor/scope/schema và account/session epoch sau khi `await`.
- Nếu server trả `Retry-After` cho 429/503, tôn trọng khi hợp lệ và đặt retry budget.
- Handle redirect/allowlist, không đưa Authorization sang host ngoài, không log raw token hoặc cursor nhạy cảm.
- Cache policy có thể cần tránh HTTP caching không đúng cho personalized change feed; không giả định một `304` chứng minh không có delta nếu contract chưa định nghĩa.
- `DeltaHTTPClient` được tái sử dụng; không tạo `URLSession` mới ở mỗi lần SwiftUI render.

### 18.3. Kiểm soát cancellation và response đến muộn

~~~swift
// Sườn orchestration ở sync owner:
let expectedEpoch = await sessionOwner.currentEpoch()
let cursor = try await localStore.cursor(for: scope)

let page = try await api.fetchPage(
    cursor: cursor,
    accessToken: token
)

try Task.checkCancellation()

guard await sessionOwner.currentEpoch()
    == expectedEpoch else {
    // Logout/account switch: no stale data commit.
    return
}

try await localStore.commitPage(
    page,
    expectedCursor: cursor,
    scope: scope
)
~~~

`sessionOwner`/`localStore` là abstraction do app triển khai. **Ranh giới race tinh vi:** epoch có thể đổi giữa `guard` và `commitPage`. Cần ràng buộc token/account/epoch tại transaction owner hoặc serialized coordinator; chỉ kiểm tra một lần sau network **không đủ** khi logout cạnh tranh. Hủy Task của UI không được hủy công việc persisted outbox đã cam kết.

## 19. iOS: local commit bằng Core Data và checkpoint cùng store

Nguyên tắc tương tự Room: mỗi trang delta phải được ghi trong **một save/transaction hợp lệ** gồm remote entities/tombstones và checkpoint tương ứng. Dùng `NSPersistentContainer.newBackgroundContext()` và `perform` để thao tác đúng queue của context.

### 19.1. Pseudocode transaction trong một Core Data context

~~~swift
import CoreData
import Foundation

func applyPageToCoreData(
    page: DeltaPage,
    expectedCursor: String,
    scope: String,
    container: NSPersistentContainer
) async throws -> Bool {
    let context = container.newBackgroundContext()
    context.undoManager = nil

    return try await context.perform {
        // Fetch SyncCheckpointMO scoped to account/collection.
        let savedCursor = try readCursor(
            in: context,
            for: scope
        )
        guard savedCursor == expectedCursor else {
            return false
        }

        for change in page.changes {
            // Project-specific implementation:
            // validate change kind/version/account,
            // update RemoteDraftMO or TombstoneMO,
            // preserve pending local edits.
            try applyRemoteChange(
                change,
                in: context,
                scope: scope
            )
        }

        try writeCursor(
            page.nextCursor,
            in: context,
            scope: scope
        )
        try context.save()
        return true
    }
}
~~~

`readCursor`, `applyRemoteChange`, `writeCursor` và các Core Data model classes là **project-specific functions cần cài đặt**. Đoạn trên là **sườn transaction** để thấy đúng vị trí kiểm tra cursor/apply/save; không phải source file Swift biên dịch độc lập.

### 19.2. Một context save là cần thiết, chưa đủ cho mọi race

Core Data `context.save()` có thể persist các thay đổi trong context theo cơ chế store; nhưng **hai background contexts song song có thể đều đọc cùng một cursor cũ** trước khi một bên save. Do đó:

1. Tạo **một sync owner per scope** để serialize các page commits trong app process.
2. Với extensions/multi-process, cần **interprocess coordination hoặc DB-level CAS/version constraint** phù hợp store; Swift actor trong main app không khóa một extension.
3. Đặt checkpoint cùng entity store và validate scope/epoch; không lưu cursor riêng trong UserDefaults.
4. Cấu hình merge policies và `automaticallyMergesChangesFromParent`/context notifications phù hợp để UI nhìn thấy updates; không nhầm UI context stale với DB migration thất bại.
5. Với SwiftData, `ModelContext`/`ModelContainer` cũng cần store/transaction boundary và isolation thích hợp; không giả định `@Model` + `@AppStorage` là một transaction.

### 19.3. Core Data persistent history không phải server delta token

`NSPersistentHistoryToken` được Apple dùng để theo dõi **thay đổi trong persistent store cục bộ**, nhất là khi background contexts/extensions ghi vào đó. Nó **không phải** cursor của API server `/sync/changes`. Nếu cần cả hai, lưu và quản lý hai tiến độ riêng: một cho **local store history**, một cho **remote server feed**.

## 20. iOS background sync và lifecycle

- `BGAppRefreshTask`/`BGProcessingTask` có thể thích hợp cho một số công việc nền được hệ thống lên lịch theo chính sách và khả năng, nhưng **không bảo đảm thực hiện ngay/khi nào**.
- `URLSessionConfiguration.background` dành cho file upload/download phù hợp, khác với JSON delta `data(for:)` trong một default session; không tự biến mọi HTTP request thành persistent background request.
- App có thể bị suspend/terminated; **checkpoint và outbox nằm ở persistent store** để khôi phục.
- Nếu Keychain token tạm chưa truy cập được vì device khóa, xử lý `credential unavailable`, không tự xóa cursor hoặc coi tất cả row remote là deleted.
- Khi app chuyển scene, nhiều window hoặc mở lại, local repository là nguồn dữ liệu UI; không dùng `@SceneStorage` để nắm auth/cursor.

### 20.1. Ưu tiên thời điểm sync đúng yêu cầu

Một ứng dụng có thể trigger pull:

1. Lần mở sau khi có kết nối theo chính sách.
2. User pull-to-refresh.
3. Sau khi push outbox nhận ack để bắt kịp các thay đổi từ thiết bị khác.
4. Khi nhận APNs silent push/FCM data message **như tín hiệu** có thể có thay đổi.
5. Background scheduler định kỳ khi OS cho phép.
6. Trước khi cần màn hình có dữ liệu rất mới (theo product SLA).

**Push notification không thay delta feed**: message có thể bị gộp, trễ, mất hoặc đến sai thứ tự. Khi nhận push `“drafts changed”`, vẫn kéo bằng checkpoint đã persist và **không tin payload push như dữ liệu authoritative** trừ khi backend có hợp đồng bảo mật riêng.

## 21. Pull và outbox push: thứ tự nào, consistency ra sao?

Một app có local draft F-204 revision 5 chưa đồng bộ, server có F-204 revision 6 từ thiết bị khác. Nếu pull nhận remote rev6 và viết đè local note, người dùng **mất bản chỉnh sửa offline**.

### 21.1. Đường xử lý an toàn

~~~mermaid
sequenceDiagram
    participant UI as Editor UI
    participant Local as Local DB + Outbox
    participant Sync as Sync Coordinator
    participant API as Backend
    UI->>Local: Save local rev5; enqueue op-731
    Local-->>UI: "Đã lưu ngoại tuyến"
    Sync->>API: Pull delta from C-100
    API-->>Sync: UPSERT F-204 remote rev6
    Sync->>Local: Store remote shadow rev6; preserve local edit
    Local-->>UI: Conflict / Pending indicator
    Sync->>API: Reconcile op-731 (base rev4)
    API-->>Sync: 409/412 revision conflict
    Sync->>Local: Mark conflict; do not drop op
    Local-->>UI: Resolve conflict
~~~

**Không có một thứ tự pull/push luôn đúng**. Nếu push trước, backend có thể từ chối vì revision cũ; nếu pull trước, app cần giữ local edits. Cả hai đều cần **base revision, idempotency operation ID và conflict policy**.

### 21.2. Khi server ack nhưng pull vẫn trả sự kiện cũ

Suppose server ack operation `op-731` và trả remote revision 7, nhưng delta feed có thể có event revision 6 đến trễ do read replica/propagation. Client không được downgrade từ rev7 xuống rev6. Với mô hình source-of-truth khác nhau, đồng bộ phải dựa **revision/position có semantics đáng tin**, không dùng device time hoặc chỉ thứ tự arrival.

### 21.3. Exactly-once business effect không tự đến từ cursor

Cursor giúp **đọc** changes theo vị trí. Nó không thay `Idempotency-Key` cho thao tác **ghi**. POST/PUT upload có thể được server xử lý trước khi mất response; retry operation ID phải tuân backend contract, sau đó đối soát server revision. **Hủy request không rollback side effects.**

## 22. Conflict resolution khi cùng record đổi trên nhiều thiết bị

| Phương án | Ý nghĩa | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| Server wins | Remote value thắng | Cache chỉ đọc, server authoritative | Có thể xóa offline edits nếu dùng sai |
| Client wins | Local value ghi đè | Dữ liệu cá nhân, policy rõ | Có thể mất thay đổi từ thiết bị khác |
| Last write wins | Chọn timestamp mới hơn | Dữ liệu thấp rủi ro, clocks đáng tin | Clock skew, silent overwrite |
| Field-level merge | Gộp các field độc lập | Form nhiều trường ít conflict | Khó nếu hai thiết bị cùng sửa field |
| Revision/ETag compare-and-swap | Backend chỉ nhận base revision đúng | Cần kiểm soát lost updates | Cần UI conflict resolution |
| CRDT/OT | Merge operations có tính toán | Collaborative editing có yêu cầu đặc biệt | Phức tạp, schema/behavior riêng |
| Manual resolution | Người dùng chọn/ghép hai phiên bản | Ghi chú/phiếu nhạy cảm | Cần UX và bảo toàn hai bản |

**Delta pull không tự giải quyết conflicts.** Nó đưa về các event đã được backend chấp nhận. Conflict của local pending data phải qua domain layer (version, author, ownership, quyền, các trường nào được merge).

### 22.1. Server deletes và local edits

Nếu server đã DELETE F-204 trong khi local user sửa F-204, có thể yêu cầu người dùng lưu nội dung thành draft mới (nếu được phép), chứ không mặc định “hồi sinh” ID F-204 đã xóa. Với remote `REMOVE_FROM_SCOPE` do mất quyền, app còn phải bảo vệ dữ liệu local theo security policy, không chỉ UX merge.

## 23. Cursor hết hạn, thay đổi schema hoặc bị từ chối

Một cursor có thể không còn hợp lệ vì:

- Event log/tombstone retention quá ngắn so với thời gian offline.
- Server đổi snapshot/change feed version hay internal partition.
- Account/scope/filter khác với token ban đầu.
- Backend maintenance/resynchronization.
- Client gửi token sai định dạng/đã bị chỉnh sửa.
- Authorization không còn quyền truy cập.

**Không mọi lỗi đều là “cursor expired”.** `401` cần xử lý auth, `403` là authorization, `410 Gone` hoặc error code `CURSOR_EXPIRED` có thể yêu cầu full resync theo **hợp đồng của chính API**. `429/503` cần backoff, không reset cursor.

### 23.1. Recovery khi phải full resync

~~~text
1. Preserve local PENDING edits and outbox by account.
2. Mark remote snapshot cache for this scope as needing rebuild.
3. Fetch new authoritative snapshot or new delta baseline.
4. Store pages in staging / mark-and-sweep generation safely.
5. Keep local edits separate; do not wipe them.
6. After full snapshot validated, reconcile remote removals.
7. Atomically publish new remote baseline + stable cursor.
8. Resume incremental pulls; then eligible outbox sync.
~~~

**Không “DELETE FROM drafts” rồi tải lại tất cả** nếu bảng chứa local dirty edits hoặc dữ liệu đã lưu chưa sync. Có thể xóa remote shadow cache trong một transaction/staged generation sau khi snapshot mới đã sẵn sàng, nhưng phải preserve local edits và account/privacy constraints.

### 23.2. 410 Gone là một ví dụ, không phải chuẩn chung mọi API

Microsoft Graph delta API có documented `410 Gone` và hướng dẫn reset/re-enumerate theo resource cụ thể. API khác có thể dùng `400 invalidPageToken`, `404` hoặc error JSON riêng. **Đừng hardcode mọi HTTP 410 thành thao tác xóa cache**; hãy kiểm tra provider, resource type và recovery semantics.

### 23.3. Tính đúng sau retention gap

Nếu user offline lâu hơn thời gian change log được giữ, backend không thể cung cấp mọi tombstone. Khi đó:

- Tái lấy **tập bản ghi có quyền xem hiện tại**.
- So với cache remote-shadow đã có, đánh dấu những row không còn ở server **chỉ khi snapshot mới là authoritative và đã hoàn tất**.
- Giữ local dirty edits/outbox để resolve riêng.
- Re-validate permissions; không khôi phục bản server không còn quyền.
- Chỉ ghi checkpoint mới sau khi reconciliation xong.

Một snapshot **thiếu một row vì trang chưa tải** không được dùng làm bằng chứng xóa row đó.

## 24. Bảo mật: cursor không phải quyền truy cập

Cursor có thể bị copy/replay, chứa filter/tenant hoặc metadata có tính nhạy cảm. Thiết kế an toàn:

- **Mỗi request** được resource server kiểm tra access token, scope/tenant, quyền trên records — không chỉ dựa vào cursor được gửi.
- Opaque cursor được server bảo vệ khỏi sửa đổi (ký/HMAC/encrypt khi cần), ràng buộc dataset/user/filter/version/expiry.
- Không đặt access token trong `cursor`/query; một delta token cũng có thể nhạy cảm và cần tránh log, analytics, screenshots, clipboard.
- Nếu client gửi cursor của account A cùng token của B, server **từ chối**; không trả dữ liệu A hoặc tự diễn giải là cursor trống.
- Tombstone/permission events không được làm lộ id/nội dung resource user chưa từng được phép biết.
- Khi revoke/logout, reset hoặc partition checkpoint, local cache, thumbnails, outbox theo policy. Một stale network callback A không được write vào local scope B.
- HTTPS/TLS verification, ATS trên iOS và Android network security configuration luôn áp dụng.
- 403/invalid session không tự biến thành “không có sự kiện mới”; failure auth nghĩa là **chưa thể xác minh delta**.

### 24.1. Scope mutation và dữ liệu cũ

Giả sử server đổi user A từ quyền toàn tenant sang chỉ một dự án. Token/cursor cũ có thể vẫn đại diện đến feed tenant-wide. Backend phải **validate lại scope** và cấp resync/removal phù hợp; không cho client tiếp tục nhận cập nhật từ dự án đã mất quyền chỉ vì nó giữ token cũ.

## 25. Retry, rate limit và cancellation: không lẫn lỗi với “hết thay đổi”

| Trạng thái/lỗi | Ý nghĩa | Xử lý an toàn |
| --- | --- | --- |
| 200, page có data | Nhận một trang hợp lệ | Validate, apply + commit cursor |
| 200, empty page, hasMore=false | Theo contract đã catch up tới vị trí được chỉ định | Commit token/page nếu hợp lệ |
| 200, empty page, hasMore=true | Có thể còn trang hoặc server có bước tiến nội bộ | Theo next token, có loop guard |
| HTTP 204 | Không body, **chỉ hợp lệ nếu API nói vậy** | Không decode thành page rỗng tự tạo |
| HTTP 304 | Cache representation không đổi theo HTTP semantics | Không suy “không còn event” ngoài contract |
| 401 | Chưa có/không hợp lệ access token | Session refresh giới hạn, không advance cursor |
| 403 | Không được phép với scope/resource | Khóa/ẩn dữ liệu theo policy, không retry như offline |
| 409 | Scope/snapshot conflict nếu API định nghĩa | Đọc error contract, có thể restart snapshot |
| 410 hoặc CURSOR_EXPIRED | Change history không còn đủ/invalid token | Non-destructive full resync |
| 429 | Server rate limit | Respect Retry-After, backoff/jitter, giữ cursor |
| 500/502/503 | Backend tạm lỗi | Retry có budget, giữ dữ liệu/checkpoint |
| Timeout/DNS/TLS | Transport failure; request outcome có thể unknown | Với GET an toàn, retry; không gán đã sync xong |
| JSON/unknown event | Contract mismatch | Fail-safe, không skip rồi advance cursor |
| SQLite disk full | Local commit không thành công | Giữ cursor cũ; recovery và retry |
| Task cancellation | Owner/OS yêu cầu dừng | Giữ tất cả trang đã commit; resume khi được phép |
| Account changed | Scope cũ không còn quyền apply | Drop stale response, reload account checkpoint |

### 25.1. Retry GET khác retry POST

GET delta thường có thể replay nếu backend cho cùng cursor trả kết quả có semantics ổn định. Nhưng **upload local outbox có side effects** cần idempotency key/operation status contract; timeout POST có thể xảy ra sau khi server đã xử lý. Không dùng một retry decorator vô điều kiện chung cho cả pull và push.

### 25.2. Exponential backoff và jitter

~~~kotlin
import kotlin.random.Random

fun computeBackoffMillis(
    attempt: Int,
    random: Random = Random.Default
): Long {
    require(attempt >= 0)
    val exponential = 500L * (1L shl attempt.coerceAtMost(6))
    val upperBound = exponential.coerceAtMost(30_000L)
    return random.nextLong(
        from = upperBound / 2,
        until = upperBound + 1
    )
}
~~~

Đây chỉ là một hàm chọn delay minh họa. Production cần tính `Retry-After`, maximum retries, deadline, constraints pin/network, scheduler semantics và cancellation. **Không retry ở cả OkHttp, repository và WorkManager mà không biết nhau**, vì số request có thể nhân lên nhiều lần.

### 25.3. Chỉ báo “Up-to-date” khi nào?

Nếu 100 trang còn 3 trang chưa đọc, dù UI đã có hàng nghìn row mới, app nên hiển thị “Đang cập nhật” hoặc “Đã cập nhật một phần” theo product policy, không khẳng định đã hoàn thành. `lastSuccessAt` nên thể hiện thời điểm **đã hoàn tất một checkpoint hoặc đợt hợp lệ**, không phải thời điểm network request đầu tiên trả `200`.

## 26. Hiệu năng, pin và dữ liệu di động

Delta sync tiết kiệm nhất khi payload đủ nhỏ và scheduler biết trì hoãn:

- **Page size:** cân bằng số round trips với memory, latency, transaction size và khả năng resume.
- **Compression:** gzip/br/HTTP2 hoặc HTTP3 tùy platform/server support, không giả định mọi proxy đều giống nhau.
- **Streaming/limits:** không đưa một delta response vô hạn vào memory, đặt response/event size caps.
- **Index:** server có index cho `(scope, change_position)` hoặc `(changed_at,event_id)` theo workload; local có index `(accountId, entityId)`, `(scopeKey)`, tombstone/version.
- **Batch commit:** apply mỗi page một transaction, không commit từng record gây overhead, cũng không giữ 50 trang trong một transaction quá dài.
- **Parallelism:** nhiều scopes có thể sync song song với budget, **một scope cần ordered commits**.
- **Battery/data policy:** metered/cellular, Low Data Mode, user-triggered refresh, background budget khác nhau theo yêu cầu sản phẩm.
- **Incremental attachment metadata:** đồng bộ metadata nhỏ riêng trước, tải ảnh/video qua file transfer khi user cần/được phép; tránh đưa base64 ảnh lớn vào change feed.
- **Periodic reconciliation:** nếu API timestamp-only có giới hạn về losslessness, lên lịch full check hoặc rolling overlap theo ngân sách đã định.

### 26.1. Nhiều collection có quan hệ FK

Nếu feed `drafts` và `attachments` có hai cursors riêng, có thể tải attachment của F-204 trước khi draft tồn tại. Có ba lựa chọn:

1. Server phát một **global ordered change stream** với relationship semantics.
2. Client staging child records và apply khi parent đã có, với retry/bounds.
3. Sync collections theo dependencies, có foreign key/deferred handling phù hợp.

Không tự tắt `foreign_keys` rồi bỏ mọi orphan checks. Một global cursor cũng không tự giải quyết việc server event thiếu parent payload hoặc ACL thay đổi.

### 26.2. Data size vs event count

Một record sửa 10 lần có thể tạo 10 event nhưng chỉ một row cuối; event log bytes lớn hơn số row thay đổi. Nếu chỉ cần final state, backend có thể coalesce changes **khi có snapshot/version semantics đảm bảo không bỏ mất deletion/scope-removal**. Không dùng “coalescing” để làm mất các operation nghiệp vụ vốn cần audit.

## 27. Độ mới dữ liệu và UX offline-first

Một mô hình trạng thái hiển thị:

| Trạng thái | Ý nghĩa | Gợi ý UX |
| --- | --- | --- |
| `NeverSynced` | Chưa có baseline cho scope | “Chưa tải dữ liệu; cần kết nối ban đầu” |
| `CacheReady` | Đã có dữ liệu local nhưng có thể cũ | Hiển thị cache cùng mốc cập nhật |
| `Syncing` | Đang kéo pages | Progress/indicator, không khóa toàn app |
| `PartiallyUpdated` | Một số pages đã commit, chưa catch up | Hiển thị “Đang cập nhật phần còn lại” |
| `UpToDateAtCheckpoint` | Đã xử lý tới cursor được server xác nhận | “Đã cập nhật lúc...” **không phải realtime tuyệt đối** |
| `PendingLocalChanges` | Draft edits/outbox chưa lên server | “Đã lưu ngoại tuyến – chờ đồng bộ” |
| `Conflict` | Local và remote edits cần giải quyết | Giữ cả hai giá trị, action rõ |
| `NeedsReauth` | Phiên không thể gọi feed | Đăng nhập lại, bảo vệ local work |
| `ResyncRequired` | Cursor quá cũ/invalid | “Đang đối chiếu dữ liệu” không xóa người dùng |
| `ErrorRecoverable` | Lỗi mạng/server/storage tạm | Retry + reason gọn, giữ dữ liệu |

**Checkpoint không nói “dữ liệu cập nhật tới đúng thời gian wall-clock hiện tại”**; nó nói client đã xử lý tới một ranh giới backend xác nhận. Server có thể nhận changes mới sau ranh giới ngay lập tức. UI không nên khẳng định “Tất cả người dùng đều thấy cùng phiên bản” nếu không có consistency protocol thực sự.

### 27.1. Accessibility và trạng thái xóa

Khi một record biến mất do remote delete, đừng khiến user đang nhập trên một screen mất văn bản không cảnh báo. Nếu còn local edit, có thể hiện Conflict và cho copy/export theo permission policy. Với screen readers, status “Chưa đồng bộ”, “Đang tải”, “Cần đăng nhập lại” phải có text/semantic labels, không chỉ icon màu.

## 28. Kiểm thử hợp đồng phía server

Đây là nhóm test **quyết định sự chính xác của cursor**. Client đúng vẫn sẽ mất data nếu backend feed không có thứ tự visibility đáng tin.

### 28.1. Kiểm tra commit order race

~~~text
T1 allocates event position 101; transaction remains open.
T2 allocates position 102 and commits first.
Client asks for changes after 100.
Server must NOT confirm checkpoint 102 in a way that
could permanently hide eventual event 101.
T1 commits; client eventually sees event 101 or a
contract-defined consistent snapshot containing it.
~~~

Nếu server dùng raw auto-increment ID cấp trước commit và scan `WHERE id > lastId`, đây là lỗ hổng thường gặp. Test với **hai transactions thật**/controlled barriers, không chỉ sequential unit tests.

### 28.2. Ma trận backend test

| Fixture | Expected contract |
| --- | --- |
| Event positions 101..106 | Không mất/skip, cursor tiến đúng thứ tự |
| Concurrent insert khi phân trang | Event thuộc đúng snapshot/fence hoặc đợt sau |
| Concurrent update cùng entity | Version/order đúng; final state không cũ |
| Event delete | Tombstone được trả và retention đúng |
| ACL revoke/move out of filtered scope | Remove/permission semantics |
| Một event xuất hiện lại | Stable eventId/version, client được phép dedup |
| Page empty nhưng còn more | Token tiếp theo hợp lệ |
| Page limit nhỏ hơn số events | Có nhiều trang, không dùng OFFSET không nhất quán |
| Invalid/malformed token | Error rõ, không leak dữ liệu account khác |
| Token hết hạn do retention | Recovery contract không âm thầm trả empty như đã xong |
| 2 clients cùng dùng một cursor | Replay semantics xác định |
| User B thử cursor A | Unauthorized/invalid scope, không trả A data |
| Schema version event mới | Client có cơ chế fail-safe |
| Server crash giữa entity update và change log | Transaction/outbox không mất event |
| Change-log cleanup | Không xóa event còn cần trong token hợp lệ |
| Bootstrap snapshot trong lúc write | Không có gap snapshot↔delta |
| Multi-region replication lag | Cursor không chạy vượt events chưa visible |
| Pagination request retried | Deterministic semantics đủ để resume |

### 28.3. Property kiểm thử đáng phát biểu

Với một snapshot ban đầu đúng ở checkpoint `C-k` và một stream các events hợp lệ đến `C-n`:

\[
\mathrm{Apply}(\mathrm{State}_{k}, \mathrm{Events}(k,n))
=
\mathrm{AuthoritativeState}_{n}
\]

Đẳng thức là **trên trạng thái server-shadow tương ứng với scope**, không bao gồm local dirty edits chưa gửi. Nó đòi hỏi không thiếu event, có tombstone, deterministic apply, idempotent replay và scope consistency. Với event coalescing, operator Apply có thể dùng final state nhưng vẫn phải đảm bảo kết quả logic.

## 29. Kiểm thử client Android/iOS: network giả, DB thật

Chia kiểm thử thành ít nhất bốn lớp:

| Tầng | Android | iOS | Trọng tâm |
| --- | --- | --- | --- |
| Pure mapper | Kotlin/JUnit | Swift XCTest | UPSERT/DELETE/version/unknown |
| HTTP adapter | OkHttp MockWebServer | URLProtocol stub | Query cursor, 200/410/429/5xx/JSON |
| Local transaction | Room in-memory/file DB | Core Data test store | Apply data + checkpoint atomic |
| Integration/device | WorkManager/device/network faults | URLSession/background/scene | Resume, auth, process death, offline |

### 29.1. Fake API trả hai trang

~~~text
Starting cursor: C-100
Page A:
  events 101 UPSERT F-204 rev8,
         102 DELETE F-205 rev9
  nextCursor=C-102, hasMore=true
Page B:
  events 103 UPSERT F-208 rev1,
         104 UPSERT F-204 rev9
  nextCursor=C-104, hasMore=true
Page C:
  events 105 UPSERT F-206 rev2,
         106 REMOVE_FROM_SCOPE F-207
  nextCursor=C-106, hasMore=false
~~~

Tests phải assert:

- Sau page A commit, DB có F-204 rev8, F-205 tombstone, cursor C-102.
- Sau page B, F-204 rev9, F-208 rev1, cursor C-104.
- Sau page C, F-206 rev2, F-207 không còn hiển thị trong scope, cursor C-106.
- Nếu crash trước page B commit, cursor vẫn C-102 và replay B không tạo duplicate.
- Nếu server lặp event 102 hoặc app fetch lại C-100 sau crash, final state vẫn đúng.
- Nếu local F-204 có PENDING edit, **note local vẫn còn**; remote shadow chuyển rev8→9 và domain đánh Conflict khi cần.
- Nếu account switch khi page C đang tải, **không commit page C vào tài khoản mới**.

### 29.2. Test Kotlin với FakeSyncApi (ý tưởng)

~~~kotlin
// Fake repository stores pages in a test Room database.
// Underlying test must verify atomic writes, not just calls.
@Test
fun replayedPageDoesNotLoseData() = runTest {
    val first = fakePages.pageFor("C-100")
    assertTrue(
        repository.applyPage(
            "test-A/drafts", "C-100", first
        )
    )
    assertEquals(
        "C-102",
        checkpointDao.get("test-A/drafts")?.cursor
    )

    // Same page with stale expectedCursor is rejected.
    assertFalse(
        repository.applyPage(
            "test-A/drafts", "C-100", first
        )
    )
    assertEquals(
        8L,
        remoteDraftDao.get("test-A", "F-204")
            ?.serverRevision
    )
}
~~~

Đây là **test skeleton**: `fakePages`, `repository`, `checkpointDao`, `remoteDraftDao` được tạo trong JUnit/Room test setup với dữ liệu giả. Phải test thực bằng một DB/DAO đúng schema; assertion chỉ đếm calls mà không kiểm tra DB commit/cursor không đủ.

### 29.3. Test Swift với URLProtocol và Core Data fixture

~~~swift
// XCTest sketch:
let page = try await api.fetchPage(
    cursor: "C-100",
    accessToken: "test-token"
)
XCTAssertEqual(page.nextCursor, "C-102")
XCTAssertEqual(page.changes.count, 2)

// Commit via a test Core Data persistent store.
// Fetch entity F-204, tombstone F-205, checkpoint C-102.
// Close/reopen and assert same values.
// Then inject a store-save failure and assert
// checkpoint was NOT advanced.
~~~

`URLProtocol` cần stub response theo URL query và HTTP status, chạy trong URLSession injected. Store test dùng test bundle/temp container; không đọc/ghi production app database. Test thực phải bao gồm **Core Data save failures**, hai background contexts, UI viewContext merge và account epoch mismatch. Với SwiftData, dùng store-backed `ModelContainer` phù hợp thay vì chỉ test model in-memory.

### 29.4. Fault injection timeline

~~~mermaid
sequenceDiagram
    participant App as Client
    participant API as Server
    participant DB as Local DB
    App->>API: GET cursor C-100
    API-->>App: Page 101,102 next C-102
    App->>DB: Transaction apply 101,102 + C-102
    DB-->>App: Commit OK
    App->>API: GET cursor C-102
    API--xApp: Network lost
    App->>App: Suspend/reschedule
    App->>DB: Read persisted cursor C-102
    App->>API: Retry C-102
    API-->>App: Page 103,104
~~~

Với transaction failure tại apply page 101/102, cursor phải vẫn **C-100** và page có thể được replay; không có lỗ hổng mất event.

## 30. Case Study: FieldNotes kéo 6 thay đổi qua 3 trang

### 30.1. Trạng thái ban đầu

Ngày giả định trong môi trường thử nghiệm: thiết bị có dữ liệu local dưới tài khoản `test-A`, scope `drafts/ALL` và checkpoint `C-100`.

| Entity | Remote shadow local | Local edit | Trạng thái UI |
| --- | --- | --- | --- |
| `F-204` | server rev7, note “Kiểm tra kho” | local note “Đã kiểm tra máy”, `PENDING`, base rev7 | Hiện local note, chưa sync |
| `F-205` | server rev8, note “Hoàn tất” | Không | Hiện trong danh sách |
| `F-206` | Chưa có | Không | Chưa hiện |
| `F-207` | server rev3, note “Nội bộ” | Không | Hiện trong scope cũ |
| `F-208` | Chưa có | Không | Chưa hiện |

Giả định server hỗ trợ feed có event position theo commit visibility và khóa high-water `C-106` cho đợt này:

| Position | Event | Entity | Server version | Ý nghĩa |
| --- | --- | --- | --- | --- |
| 101 | UPSERT | F-204 | 8 | Server note thành “Đã kiểm tra khu vực A” |
| 102 | DELETE | F-205 | 9 | F-205 đã bị xóa |
| 103 | UPSERT | F-208 | 1 | Server tạo phiếu mới |
| 104 | UPSERT | F-204 | 9 | F-204 tiếp tục được chỉnh trên server |
| 105 | UPSERT | F-206 | 2 | Server cấp record mới |
| 106 | REMOVE_FROM_SCOPE | F-207 | 4 | F-207 không còn thuộc scope có quyền xem |

API giới hạn 2 events/page. Dữ liệu `F-204` local có thay đổi **chưa được server ack**, nên remote edits không được ghi đè local note.

### 30.2. Trang đầu và crash sau commit

~~~text
GET /v1/sync/changes?cursor=C-100&limit=2
→ events 101,102; nextCursor=C-102; hasMore=true

BEGIN local transaction:
    remote F-204 := rev8 (giữ local PENDING)
    remote F-205 := tombstone rev9
    checkpoint(test-A/drafts) := C-102
COMMIT.

Device loses network immediately afterward.
~~~

**Kỳ vọng:** khi app restart, checkpoint vẫn là C-102; F-205 không hiện như bản server còn tồn tại; local edited note của F-204 vẫn được bảo vệ. Không cần request lại C-100 nếu transaction thật sự commit xong.

### 30.3. Trang thứ hai, server trả lại event cũ

Backend có thể phát lại event 102 cùng một trang (replay policy). Client phải dedup theo event ID/version. Sau trang chứa event 103,104 đã commit:

~~~text
remote F-208 := rev1
remote F-204 := rev9
local edit F-204 vẫn PENDING (base rev7)
checkpoint := C-104
UI có thể hiện "Cần giải quyết khác biệt" cho F-204
~~~

Nếu server trả event 102 đã nhận một lần nữa, **không xóa thêm local edit hoặc phát notification trùng**. API phải cấp next cursor nhất quán với các events đã cung cấp dù có replay.

### 30.4. Trang thứ ba và quyền truy cập

~~~text
Page 105,106 → nextCursor=C-106, hasMore=false

remote F-206 := rev2
F-207 := removed from current scope (không phát DELETE lên server)
checkpoint := C-106
Sync run reaches its declared high-water mark C-106.
~~~

Nếu `REMOVE_FROM_SCOPE` do **mất quyền**, UI/cache cần tuân privacy policy: không chỉ giữ bản F-207 đang hiển thị vì nó là cache. Nếu F-207 có local edit riêng, có thể phải giữ record phục vụ recovery trong khu vực được bảo vệ nhưng **không phát dữ liệu ra UI trái quyền**.

### 30.5. Kết quả phải đo được

| Assertion | Giá trị mong đợi |
| --- | --- |
| Last successfully applied cursor | `C-106` |
| Event positions accounted for | 101,102,103,104,105,106 |
| Remote F-204 revision | 9 |
| Local F-204 edited note | “Đã kiểm tra máy” vẫn còn PENDING/Conflict |
| F-205 | Tombstone rev9, không hiện như active remote |
| F-206 | Có remote rev2 |
| F-207 | Không hiện trong scope cũ |
| F-208 | Có remote rev1 |
| Number of finished pages | 3 (không tính replay riêng) |
| Remote upload of local F-204 | **Chưa tự được coi là xong** |
| Sync complete for high-water | Có, sau commit C-106 |
| New events 107+ | Chờ lần pull kế tiếp |

### 30.6. Nếu server trả CURSOR_EXPIRED cho C-102

Giả sử thiết bị chỉ mở lại sau thời gian retention cho phép. API trả `410` với mã `CURSOR_EXPIRED`:

1. **Không reset/bỏ qua** local PENDING edit F-204.
2. Tạo snapshot mới cho scope test-A/drafts theo auth mới nhất.
3. Nhận đủ mọi snapshot pages vào staging; không coi row thiếu ở trang chưa tải là đã xóa.
4. Reconcile remote snapshot với remote shadow cũ, tombstone theo quyền/record.
5. Chỉ publish baseline cursor mới sau snapshot complete và validation.
6. Local edit F-204 base rev7 có thể Conflict với server rev9; giữ note của user và cho resolution.
7. Nếu account A đã logout và B đăng nhập, **không gửi cursor/data A dưới credential B**.

### 30.7. Acceptance criteria để bàn giao

- **AC-01:** Bootstrap nhất quán khi server liên tục có ghi mới.
- **AC-02:** Mọi trang tiếp theo dùng đúng token mà server cấp, không tự `cursor++`.
- **AC-03:** App crash sau page 1: resume không bỏ mất 103..106.
- **AC-04:** DB transaction fail trước commit: cursor không tiến.
- **AC-05:** Event replay tạo cùng final state và không double side effect.
- **AC-06:** Tombstone và REMOVE_FROM_SCOPE được xử lý theo semantics riêng.
- **AC-07:** Local PENDING F-204 không bị remote rev8/rev9 overwrite.
- **AC-08:** Account A→B không rò checkpoint/cache/content.
- **AC-09:** Cursor expired trigger non-destructive full resync.
- **AC-10:** 401/403/429/503 không bị hiểu nhầm là empty-success.
- **AC-11:** Khi đợt kết thúc, checkpoint đúng C-106 và events 107+ vẫn có thể nhận.
- **AC-12:** Server-side commit-order test chứng minh không có event đến muộn dưới watermark đã xác nhận.

## 31. Anti-patterns thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| GET toàn bộ dữ liệu mỗi lần mở màn hình | Pin/data/latency quá lớn | Cache local + delta feed |
| Dùng `updatedAt` local của thiết bị làm since | Clock skew và misses | Server cursor/event time |
| Chỉ lưu max timestamp một trang chưa đọc hết | Bỏ sót events cùng timestamp | Composite watermark + consistency |
| Dùng OFFSET/LIMIT trên bảng đang thay đổi | Page shift, thiếu row | Keyset/snapshot cursor |
| Coi cursor là số nguyên để `+1` | Đột phá hợp đồng opaque | Dùng token server trả |
| Nhận page 1 rồi lưu final delta token | Bỏ mất pages tiếp theo | Phân biệt next page và final token |
| Lưu cursor trước DB apply | Crash gây mất event vĩnh viễn | Transaction data + cursor |
| Lưu cursor ngoài Room/Core Data trong `UserDefaults` | Không có transaction chung | Cùng persistent store hoặc recovery có guard |
| Không chống replay | Duplicates, notify/upload lặp | Event ID/version idempotency |
| `REPLACE` row có child FKs | Cascades/xóa attachments | Conditional update/upsert đúng key |
| Chỉ trả records còn tồn tại | Hard deletes không được truyền | Tombstones/removed changes |
| Tombstone giữ 1 ngày nhưng app offline 1 tháng | Không biết xóa | Token expiry/full resync |
| Mỗi tab/worker dùng một cursor toàn cục | Sai scope, mất changes | Checkpoint per auth/scope/filter |
| Token account A dùng với token account B | Rò dữ liệu | Server validates token/scope, client partition |
| Một 403 được hiểu là empty page | Dữ liệu stale, vi phạm quyền | Auth/permission transition |
| Remote upsert ghi đè `PENDING` edits | Mất công việc offline | Remote shadow + local edit + conflict |
| Coi HTTP 200 là success nếu JSON invalid | Cursor có thể tiến sai | Decode/validate trước commit |
| Bỏ qua unknown event kind rồi lưu nextCursor | Mất data do client schema cũ | Fail-safe/version handshake |
| Hai worker cùng ghi cursor không compare | Checkpoint regression | Per-scope coordination + CAS/transaction |
| Push notification là sự thật duy nhất | Miss events khi push mất | Push là trigger, pull from checkpoint |
| Dùng `Last-Modified`/`ETag` làm delete feed | Không biết create/delete toàn collection | Delta contract riêng |
| Server phát sequence theo allocation trước commit | Late commit nằm dưới watermark | Commit visibility ordering/CDC |
| Tải ảnh gốc trong mỗi JSON delta | Payload lớn/OOM | Đồng bộ metadata, file transfer riêng |
| Retry 429 vô hạn không backoff | Rate-limit nặng, tốn pin | Retry-After + budget/jitter |
| Lỗi 410 → `DELETE FROM drafts` | Xóa local dirty/outbox | Staged non-destructive full resync |
| Báo “Đã đồng bộ” khi còn 3 trang | UX sai | UpToDateAtCheckpoint sau hoàn tất |
| Không kiểm thử process death | Có thể bỏ mất page | Fault injection + reopen persistence |
| Log raw cursor/token | Lộ scope/secrets | Redaction + correlation IDs |
| Bỏ qua account/tenant trong entity key | Cross-account cache leak | Composite keys + backend auth |

## 32. Bài tập thực hành

**Bài A — Chọn chiến lược.** Một API có 100.000 phiếu, user offline 14 ngày, thay đổi bao gồm create/update/delete. So sánh full fetch, `updatedAfter` và server-issued delta cursor; nói rõ điều kiện nào giúp phương án tăng dần tránh mất delete.

**Bài B — Timestamp collision.** Hai changes cùng `2026-12-15T10:00:00.000Z`. Trang chỉ chứa một change và client lưu timestamp. Hãy giải thích vì sao `>` bỏ sót, `>=` có thể replay, và cách dùng composite watermark. Có trường hợp nào composite vẫn sai không?

**Bài C — Commit-order race.** Transaction T1 nhận sequence 101 nhưng chưa commit; T2 nhận 102 và commit trước. Client lưu cursor 102. Khi T1 commit, chuyện gì xảy ra? Đề xuất giải pháp ở backend.

**Bài D — Per-page checkpoint.** Client nhận events 101,102, lưu cursor C-102 vào Preferences rồi crash trước Room writes. Nêu lỗi và viết thứ tự transaction đúng.

**Bài E — Hai worker song song.** Worker A và B cùng fetch từ C-100. B đã commit C-102, A sau đó commit lại. Vì sao cần compare expectedCursor; nếu A ở phía sau worker C đã commit C-106 thì sao?

**Bài F — Tombstones.** F-205 bị hard-delete trên server, local vẫn có F-205. Một endpoint chỉ trả `SELECT * WHERE updatedAt > since` sẽ xử lý thế nào? Thiết kế tombstone và retention.

**Bài G — Filter và scope.** Màn hình chỉ lấy `status=OPEN`, F-204 đổi sang CLOSED. Server không trả F-204 nữa. Làm sao tránh client giữ F-204 trong OPEN cache? Thay đổi filter có cần cursor mới?

**Bài H — Android Room.** Viết pseudocode `withTransaction` áp dụng UPSERT/DELETE, bảo toàn local edit và lưu cursor. Tạo test crash trước và sau commit, rồi test replay event.

**Bài I — iOS URLSession.** Viết `URLRequest` với `URLComponents` cho `cursor=C-102`. Nêu vì sao `URLSession.data(for:)` không tự ném khi 410 và cách chuyển sang resync.

**Bài J — Offline outbox.** F-204 local base rev7, note “Đã kiểm tra máy” PENDING; server có rev9. Khi pull UPSERT rev9, nên render và giữ dữ liệu thế nào? Có được tự đánh dấu SYNCED không?

**Bài K — Cursor expired.** Người dùng offline 60 ngày, server retention 30 ngày. Thiết kế full resync mà không xóa local unsynced drafts; nêu cách xác minh snapshot hoàn tất trước reconcile deletes.

**Bài L — Push hint.** App nhận FCM/APNs “có thay đổi” lúc điện thoại offline, message bị mất. Làm sao vẫn đạt eventual catch-up? Push chứa entity ID có được coi là authorization hay dữ liệu chuẩn không?

**Bài M — Test matrix.** Lập test cho API có 3 pages và C-100→C-106: replay, empty page with hasMore, 401, 403, 410, 429, 503, network loss sau page 1, DB full sau page 2, account switch lúc page 3.

**Bài N — Nhiều collection.** Draft F-204 nằm collection drafts và file photo-1 nằm attachments, hai cursor riêng. Nếu file metadata tới trước draft, client cần xử lý FK thế nào? Khi nào nên chọn global feed?

**Bài O — Bảo mật cursor.** Một client sửa `cursor=C-100` thành `C-900` hoặc gửi token của account A với credential B. Backend cần ràng buộc những thuộc tính nào; client nên báo lỗi và khôi phục ra sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Full fetch dễ đúng nếu snapshot authoritative nhưng tốn; timestamp-only cần quy tắc order/deletes; delta cursor + change log/tombstones phù hợp offline dài nếu retention hoặc recovery được thiết kế.
- **B:** Timestamp trùng làm `>` bỏ trang; `>=` cho phép replay. Composite `(changedAt,eventId)` giảm collision nhưng vẫn sai nếu event commit muộn có thứ tự thấp hơn watermark.
- **C:** T1 bị bỏ sót nếu checkpoint 102 được xác nhận quá sớm. Cần commit-visibility-ordered feed, CDC/LSN hoặc fence đảm bảo mọi event trước checkpoint đã visible.
- **D:** Dữ liệu và cursor trong một transaction; commit fail thì cursor cũ. Khi replay phải idempotent.
- **E:** So cursor trong transaction, bỏ/refresh stale page; không lùi từ C-106 về C-102. In-process mutex không đủ cho nhiều processes.
- **F:** Hard-delete biến mất khỏi bảng hiện tại; cần tombstone/change-log và retention đủ dài hoặc resync đối chiếu authoritative snapshot.
- **G:** Feed theo filter cần event REMOVE_FROM_SCOPE hoặc full reconciliation. Cursor gắn filter/scope, không tự dùng token cũ cho filter mới.
- **H:** Apply changes với version/tombstone, giữ local PENDING; update cursor trong cùng Room transaction. Test bằng DB thật và reopen.
- **I:** URLComponents encode query; cast HTTPURLResponse và switch 410; preserve dirty local + rebootstrap theo contract, không auto-wipe.
- **J:** Lưu remote shadow rev9, giữ local edit base rev7; có thể hiện Conflict/NeedsReview. Chỉ ack của server với operation/revision tương ứng mới xác nhận SYNCED.
- **K:** Staged full snapshot theo scope, reconcile remote shadow sau khi đủ pages, giữ local dirty/outbox, atomic baseline và permission validation.
- **L:** Push là trigger; periodic/startup/manual pull từ durable cursor vẫn catch up. Push không thay token/authorization/server feed.
- **M:** Assert cursor + data sau từng transaction, không chỉ HTTP count; 401/403/429/503 không advance; expired non-destructive; old account page không commit cho B.
- **N:** Dependency ordering/global stream hoặc staging children cho tới khi parent có; không tắt FK và bỏ orphan checks.
- **O:** Cursor là opaque, server validate signature/scope/account/expiry; client không tự sửa. Invalid token vào recovery/reauth theo status, tuyệt đối không nhận A data dưới B.

</details>

## 33. Checklist review trước khi phát hành

**API/server contract**

- [ ] Có định nghĩa scope, identity, filtering, authorization và phiên bản feed.
- [ ] Cursor/position có commit-visibility semantics; server test concurrent commits.
- [ ] Pagination stable, không skip khi dữ liệu thay đổi trong lúc fetch.
- [ ] `nextPage` và `final delta token` được phân biệt khi API dùng hai loại.
- [ ] Events có stable ID, version và UPSERT/DELETE/REMOVE_FROM_SCOPE.
- [ ] Tombstone/permission changes có retention và full resync contract rõ.
- [ ] Token hết hạn/bị từ chối có error code; không trả empty-success giả.
- [ ] Backend xác minh token, tenant/filter/permission trên mọi request.
- [ ] Snapshot/bootstrap có barrier hoặc enumeration protocol không có gap.
- [ ] Rate limit và response size được định nghĩa.

**Local data và checkpoint**

- [ ] UI dùng local store, không phụ thuộc network render mỗi màn hình.
- [ ] Checkpoint partition theo auth issuer/account/tenant/collection/filter.
- [ ] Data apply + checkpoint được commit trong cùng local transaction.
- [ ] Không advance cursor khi decode/validation/DB write fail.
- [ ] Conditional upsert/tombstone giữ version mới nhất, không hồi sinh stale row.
- [ ] Remote shadow và local PENDING edits được tách hoặc bảo vệ tương đương.
- [ ] Không dùng `REPLACE` làm rơi attachments/outbox ngoài ý muốn.
- [ ] Có per-scope sync owner và guard chống worker regression.
- [ ] Resync snapshot không xóa local PENDING outbox.
- [ ] Dữ liệu account cũ không xuất hiện sau login account mới.

**Android/iOS và lifecycle**

- [ ] Retrofit/URLSession kiểm tra HTTP status, schema và response bounds.
- [ ] Room/Core Data/SwiftData transaction phù hợp owner/threads/concurrency.
- [ ] WorkManager/background mechanisms không bị phụ thuộc Activity/SwiftUI View.
- [ ] Hủy/timeout/resume giữ checkpoint đã commit; không tạo “synced” giả.
- [ ] Auth refresh/session switch được xử lý trước khi commit delta.
- [ ] Push chỉ đánh tín hiệu cần pull, không thay delta feed.
- [ ] Mạng di động/Low Data Mode/battery policy theo yêu cầu sản phẩm.
- [ ] File upload/download lớn tách khỏi JSON change metadata.

**Kiểm thử và vận hành**

- [ ] Có test bootstrap fresh và incremental từ mỗi checkpoint fixture.
- [ ] Có test 3+ pages, repeated event, page empty, page size nhỏ.
- [ ] Có test equal timestamps, late commit, tombstone và ACL changes.
- [ ] Có test crash trước/sau DB transaction, process recreation và disk full.
- [ ] Có test cursor expired → non-destructive resync.
- [ ] Có test 401/403/410/429/503, invalid JSON và network loss.
- [ ] Có test outbox conflict/ack revision, account switch, multi-collection FK.
- [ ] Device tests: offline → online, background constraints, app kill/restore.
- [ ] Metrics không log raw Authorization/cursor nhạy cảm/dữ liệu phiếu.
- [ ] UI phân biệt cache stale, đang đồng bộ, pending, conflict và up-to-date checkpoint.

## 34. Tổng kết

- **Incremental sync chỉ đáng tin khi server phát một thứ tự thay đổi có nghĩa**: cursor, change event position hoặc mốc kết hợp phải không bỏ sót sự kiện do commit race.
- **Opaque cursor thường an toàn hơn tự ghép timestamp ở client**, nhưng không phải phép màu: server phải quy định scope, pagination, retention và token recovery.
- **Timestamp-only sync có giới hạn rõ**: trùng mốc, độ chính xác, clock skew, deletes và late commits; overlap/dedup không tự tạo bảo đảm lossless.
- **Tombstone/REMOVE_FROM_SCOPE là bắt buộc về mặt ngữ nghĩa** khi cần phản ánh xóa hoặc mất quyền; không chỉ kéo những record đang tồn tại.
- **Checkpoint là cam kết đã apply**, không phải “vừa nhận HTTP 200”. Lưu cursor cùng các thay đổi của trang **trong một transaction**, rồi mới lấy trang sau.
- **At-least-once + idempotent apply** là mô hình thực tế: request/page/event có thể lặp mà kết quả domain vẫn đúng.
- **Dữ liệu remote và local dirty/outbox là hai lớp khác nhau**; pull không được ghi đè bản nháp chưa upload, push cần operation ID/revision/conflict handling.
- **Android/iOS dùng công cụ khác nhau** (Room/Retrofit/WorkManager; Core Data/URLSession/background scheduler) nhưng cùng bất biến checkpoint, scope, auth và persistence.
- **Cursor expired cần resync không phá dữ liệu**, dựa trên snapshot đầy đủ, đúng quyền và reconciliation.
- **Test server order và crash boundaries quan trọng hơn chỉ test 200 OK**. Nếu server phát cursor vượt sự kiện chưa commit, client có hoàn hảo vẫn bỏ sót dữ liệu.

Đồng bộ tăng dần đúng nghĩa là **mỗi lần ứng dụng tiến một checkpoint, mọi thay đổi thuộc scope trước checkpoint đó đã được phản ánh vào dữ liệu local hoặc được xử lý theo một chính sách conflict/recovery rõ ràng**. Đây là nền tảng để ứng dụng di động thực sự sử dụng được khi mạng chập chờn và dữ liệu tiếp tục đổi ở nhiều thiết bị.

## Tài liệu tham khảo chính thức

- Android Developers — [Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [WorkManager for persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Connect to the network](https://developer.android.com/develop/connectivity/network-ops/connecting).
- Android Developers — [Monitor network connectivity](https://developer.android.com/develop/connectivity/network-ops/reading-network-state).
- Square — [Retrofit documentation](https://square.github.io/retrofit/).
- Square — [OkHttp documentation](https://square.github.io/okhttp/).
- Apple Developer — [URLSession](https://developer.apple.com/documentation/foundation/urlsession).
- Apple Developer — [Core Data](https://developer.apple.com/documentation/coredata).
- Apple Developer — [Using Core Data in the background](https://developer.apple.com/documentation/coredata/using-core-data-in-the-background).
- Apple Developer — [Persistent history](https://developer.apple.com/documentation/coredata/persistent-history).
- Apple Developer — [SwiftData](https://developer.apple.com/documentation/swiftdata).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Microsoft Learn — [Use delta query to track changes in Microsoft Graph data](https://learn.microsoft.com/en-us/graph/delta-query-overview).
- Microsoft Learn — [DriveItem delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta).
- Google for Developers — [Retrieve changes in Google Drive](https://developers.google.com/workspace/drive/api/guides/manage-changes).
- Google for Developers — [Changes: list (Drive API v3)](https://developers.google.com/workspace/drive/api/reference/rest/v3/changes/list).
- SQLite — [Transactions](https://www.sqlite.org/lang_transaction.html).
- SQLite — [Write-Ahead Logging](https://www.sqlite.org/wal.html).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html).
- IETF RFC Editor — [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).
- IETF RFC Editor — [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339.html).
