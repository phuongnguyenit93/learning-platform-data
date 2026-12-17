# Kiểm thử hàng đợi offline và giải quyết xung đột đồng bộ

> **Chương:** Kiểm thử logic và dữ liệu  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; hiểu vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và giới hạn khi chọn giải pháp đa nền tảng.  
> **Trọng tâm:** Xây dựng bằng chứng rằng **outbox offline**, retry, đồng bộ hai chiều và **giải quyết xung đột** giữ đúng dữ liệu, quyền sở hữu và kết quả nghiệp vụ dưới mạng không ổn định, process death và nhiều thiết bị. Code, ID, thời gian, số liệu và test cases trong bài là ví dụ đào tạo; không phải dữ liệu sản phẩm đang chạy.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **local draft**, **outbox operation**, **server record**, **inbox/delta event**, **sync cursor** và **UI projection**; xác định đâu là nguồn sự thật của mỗi trạng thái.
2. Viết **invariants có thể kiểm thử**: không mất thao tác đã lưu local, không nhân đôi tác dụng lên server, không hồi sinh bản ghi đã xóa, không ghi đè thay đổi mới hơn, không rò dữ liệu khác tài khoản.
3. Thiết kế state machine cho outbox với `PENDING`, `IN_FLIGHT`, `UNKNOWN_OUTCOME`, `CONFLICT`, `ACKED`, `BLOCKED_AUTH`, `FAILED_PERMANENT`, `CANCELLED` và thử từng đường chuyển hợp lệ.
4. Kiểm tra **tính nguyên tử** giữa lưu local, ghi outbox, apply delta và cập nhật cursor, kể cả khi crash ngay giữa thao tác.
5. Tách **network delivery “at least once”**, **backend idempotency** và **exactly-once business effect**; mô phỏng timeout sau khi server commit.
6. Sử dụng `opId` ổn định, `expectedRevision`/`If-Match`/ETag, server revisions, `eventSeq`, `accountScope` và dependency keys để kiểm duplicate/ordering.
7. Kiểm thử xung đột update/update, update/delete, delete/update, create/delete, multi-device và đổi tài khoản bằng chính sách rõ ràng: server-wins, field-level merge, manual resolution, hoặc workflow-specific.
8. Phát hiện **stale cache**, cursor hết hạn, tombstone GC, retry storm, vô hạn 401/409, starvation và race giữa hai workers.
9. Viết Kotlin **JUnit + Room test + fake transport + WorkManager integration** và Swift **XCTest + actor/store abstraction** kiểm tra bền vững trạng thái.
10. Đề xuất **test oracle** và bằng chứng: kiểm server event count/revision, local DB rows, outbox status, cursor, UI message thay vì chỉ quan sát spinner biến mất.
11. Tạo fault-injection matrix có crash, airplane mode, 409/412, 429/5xx, duplicate event, partial batch, đổi timezone, logout, expired auth, disk full và migration.
12. Hoàn thành bài thực hành theo một timeline nhất quán, giải thích nguyên nhân conflict, tính số request/unique effects và đưa ra verdict dữ liệu có được bảo toàn hay không.

## 1. Vì sao đồng bộ offline khó kiểm thử hơn gọi một API bình thường?

Ứng dụng “Phiếu công việc” cho kỹ thuật viên sửa nội dung phiếu **#42** khi mất mạng. Một thao tác **“Lưu ghi chú”** phải cập nhật màn hình ngay, lưu bền vững trong database, chờ mạng, gửi lên backend, nhận xác nhận và sau đó xuất hiện đúng trên thiết bị thứ hai.

Các lỗi có thể không xuất hiện trong một demo online:

- Lưu vào bộ nhớ nhưng **chưa ghi DB**, app bị OS kill → ghi chú biến mất.
- DB có ghi chú mới nhưng **outbox không có thao tác** → không bao giờ gửi.
- Server commit thành công rồi HTTP response thất lạc → retry dùng ID mới, ghi chú bị **tạo hai lần**.
- Thiết bị B sửa phiếu lên revision mới, A offline gửi update dựa revision cũ → dữ liệu B bị ghi đè.
- Server đã xóa phiếu, một thiết bị offline lâu ngày gửi snapshot cũ → phiếu bị **hồi sinh**.
- Delta events đã apply vào DB nhưng cursor chưa/cập nhật trước → mất hoặc nhận lặp events.
- User A logout, B login trên cùng điện thoại khi WorkManager/BGTask còn chạy → dữ liệu A hiển thị trong session B.

Điểm quan trọng: **“ứng dụng vẫn hoạt động khi không có mạng” chưa đủ chứng minh offline-first đúng**. Cần chứng minh hệ quả cuối cùng **sau** những sự kiện bất lợi.

## 2. Hệ thống dưới kiểm thử: các bản sao và biên tin cậy

~~~mermaid
flowchart LR
    U["UI: tạo/sửa/xóa phiếu"] --> R["Repository / transaction"]
    R --> DB["Local DB: ticket + outbox + cursor"]
    DB --> W["Sync worker / coordinator"]
    W --> API["Authenticated sync API"]
    API --> S["Backend DB / idempotency ledger"]
    S --> LOG["Server change log"]
    LOG --> DELTA["Delta sync API"]
    DELTA --> W
    W --> DB
    DB --> UI["UI: local projection + sync status"]
~~~

| Thành phần | Chứa gì | Cách kiểm |
|---|---|---|
| **Local entity** | Phiếu theo account, revision gần nhất, pending state | DB readback sau crash/relaunch |
| **Outbox** | `opId`, intent, payload, expected revision, trạng thái | Số row, thứ tự, transition |
| **Sync worker** | Scheduling, retry/backoff, lifecycle | Fake scheduler + integration worker |
| **Backend store** | Phiếu và revision có thẩm quyền | Query/trace test API, không chỉ response |
| **Idempotency ledger** | Operation IDs đã xử lý và kết quả trả lại | Dedupe khi request lặp |
| **Change log/delta** | Thay đổi cùng sequence/cursor | Apply atomic, gap/expired cursor |
| **UI** | Trạng thái local và cảnh báo conflict | Compose/SwiftUI semantics/UI tests |

**Phân quyền:** backend quyết định user có được sửa/xóa phiếu không. Cờ `ownerId` trên client là hỗ trợ hiển thị và lọc cache, **không** là authorization proof.

## 3. Định nghĩa đúng “đồng bộ thành công”

Có ít nhất bốn thời điểm khác nhau:

1. **Locally accepted:** transaction ghi local entity **và** outbox thành công.
2. **Sent/attempted:** worker thử chuyển thao tác qua network; HTTP vẫn có thể thất bại.
3. **Server committed:** backend validate quyền, revision và ghi effect idempotently.
4. **Client acknowledged/reconciled:** client nhận proof/re-fetch state và đánh dấu outbox phù hợp.

Nếu chỉ đạt (1), UI có thể nói **“Đã lưu trên thiết bị, chờ đồng bộ”**. Không nói **“Đã lưu lên hệ thống”**. Nếu (3) xảy ra nhưng response mất, client có trạng thái **UNKNOWN_OUTCOME**; không suy thành failed vĩnh viễn hoặc tự tạo op mới.

### Bằng chứng tối thiểu

Một ca test thành công phải đối chiếu:

~~~text
Local ticket #42:         nội dung đúng, revision đúng
Outbox op-42-note-1:      ACKED hoặc xóa an toàn theo policy
Backend ticket #42:       nội dung đúng
Backend idempotency:      một effect cho một opId
Delta cursor:             không bỏ qua sequence
UI sync badge:            khớp trạng thái thực
Security:                 đúng account scope
~~~

**Không có “exactly-once network packet delivery” đáng tin trong hệ thống phân tán này.** Điều cần đạt là *at-least-once attempts + dedup/idempotency + một tác dụng nghiệp vụ được commit cho mỗi logical operation*.

## 4. Chọn mô hình dữ liệu để test chính xác

Ví dụ một request cập nhật phiếu:

~~~json
{
  "accountScope": "tenant-lab/user-A",
  "aggregateId": "ticket-42",
  "opId": "op-42-note-1",
  "kind": "UPDATE_NOTE",
  "expectedRevision": 8,
  "payload": {
    "note": "Đã kiểm tra nguồn điện."
  },
  "createdAtLocal": "2026-12-15T01:00:00Z",
  "clientSchemaVersion": 3
}
~~~

Backend trả (nếu chấp nhận):

~~~json
{
  "opId": "op-42-note-1",
  "result": "APPLIED",
  "ticketId": "ticket-42",
  "revision": 9,
  "eventSeq": 105,
  "serverUpdatedAt": "2026-12-15T01:01:00Z"
}
~~~

**Schema minh họa của bài, không phải chuẩn API của Android/iOS.**

### Các khóa quan trọng

| Khóa | Ý nghĩa | Assertion khi test |
|---|---|---|
| `accountScope` | Phạm vi tenant/user được phép | Không gửi/merge nhầm account |
| `aggregateId` | Đối tượng nghiệp vụ | Thứ tự thao tác theo đối tượng |
| `opId` | Logical operation identity | Retry **giữ nguyên** |
| `expectedRevision` | Revision mà thao tác dựa vào | 409/412 khi đã cũ |
| `eventSeq` | Thứ tự change feed server | Không bỏ sót/gom sai delta |
| `cursor` | Vị trí đã apply an toàn | Chỉ advance sau DB commit |
| `clientSchemaVersion` | Contract của payload offline cũ | Migration/compatibility test |

`createdAtLocal` chỉ để diễn giải UX/analytics; **không** dùng đồng hồ thiết bị như nguồn thứ tự toàn cục giữa nhiều máy. Người dùng có thể đổi giờ, DST hoặc thiết bị bị sai đồng hồ.

## 5. Invariants quan trọng hơn kết quả của một lần gọi API

**Invariant** là mệnh đề luôn phải đúng với mọi chuỗi thao tác và lỗi được cho phép.

| ID | Invariant | Cách kiểm trực tiếp |
|---|---|---|
| `INV-01` | Một edit được local commit thì entity và outbox tồn tại cùng nhau | DB transaction rollback/injection |
| `INV-02` | Retry cùng logical intent giữ `opId` | Trace/DB outbox |
| `INV-03` | Một `opId` có tối đa một tác dụng nghiệp vụ server | Count ledger + resulting revision |
| `INV-04` | Update dựa revision cũ không ghi đè bất hợp lệ revision mới | Backend 409/412 + DB |
| `INV-05` | Terminal delete/tombstone không hồi sinh do delta/snapshot cũ | Full resync/stale device |
| `INV-06` | Cursor chỉ tiến qua những events đã apply bền vững | Crash boundary test |
| `INV-07` | Đồng bộ không lẫn account/tenant | Logout/login + late callbacks |
| `INV-08` | Pending conflict không âm thầm bị bỏ | Outbox status + UI |
| `INV-09` | UI “đã đồng bộ” chỉ khi có server acknowledgement đáng tin | UI + receipts |
| `INV-10` | Work được retry có giới hạn/backoff, không vòng vô hạn | Fake clock/scheduler |
| `INV-11` | Khi mất mạng, action local không làm đóng băng main thread | UI responsiveness test |
| `INV-12` | Một record mới phía server không bị ghi đè chỉ vì clock client chậm | Multi-device conflict test |

**Số lượng assertions không thay thế chất lượng oracle.** Nếu test chỉ so response 200, có thể bỏ lọt duplicate writes và corruption.

## 6. Outbox state machine cần được test

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: lease + network available
    IN_FLIGHT --> ACKED: verified server result
    IN_FLIGHT --> UNKNOWN_OUTCOME: timeout / dropped response
    IN_FLIGHT --> CONFLICT: 409 / 412
    IN_FLIGHT --> BLOCKED_AUTH: 401 / account invalid
    IN_FLIGHT --> FAILED_PERMANENT: invalid request / forbidden
    UNKNOWN_OUTCOME --> IN_FLIGHT: retry same opId
    CONFLICT --> PENDING: new authorized resolution op
    BLOCKED_AUTH --> PENDING: reauthenticated same owner
    PENDING --> CANCELLED: safe local coalesce/undo
    ACKED --> [*]
    FAILED_PERMANENT --> [*]
    CANCELLED --> [*]
~~~

Trạng thái `IN_FLIGHT` **không thể tồn tại vĩnh viễn** sau crash; cần lease/timeout và recovery. `UNKNOWN_OUTCOME` là “không biết server đã commit hay chưa”, không phải “đã thất bại chắc chắn”.

### Chuyển trạng thái phải có guard

- Không được `PENDING → ACKED` chỉ vì `ConnectivityManager` hoặc NWPathMonitor báo online.
- Không được `IN_FLIGHT → ACKED` chỉ dựa vào HTTP success không khớp `opId`/revision hoặc thiếu business result.
- `CONFLICT → PENDING` không phải tự gửi lại payload cũ với expectedRevision mới tùy ý: phải qua **resolution policy**.
- `BLOCKED_AUTH` cần giữ scope A; token của B không được retry operation của A.
- `FAILED_PERMANENT` có thể còn local draft để user sửa/khắc phục, tùy UX; không xóa dữ liệu người dùng vô điều kiện.
- `CANCELLED` chỉ hợp lệ khi thao tác chưa được server commit hoặc đã có business compensation rõ. Không suy “undo” local có thể đảo một side effect đã commit.

## 7. Retry: network at-least-once và business exactly-once effect

~~~mermaid
sequenceDiagram
  participant A as Client A
  participant S as Server
  participant D as Idempotency ledger
  A->>S: POST opId=note-1, expectedRev=8
  S->>D: reserve/commit opId, effect rev9
  S--xA: response bị mất
  Note over A: UNKNOWN_OUTCOME
  A->>S: Retry cùng opId=note-1
  S->>D: Tìm kết quả đã commit
  D-->>S: APPLIED rev9
  S-->>A: Trả lại result rev9 (dedup)
  Note over A,S: 2 requests, 1 business effect
~~~

**Điều kiện để đạt:** backend phải giữ idempotency record bền vững và định nghĩa scope/key/TTL đủ bao trùm khoảng retry. “Client giữ opId” nhưng backend **không hỗ trợ dedupe** chưa bảo đảm một effect.

### Test quan trọng nhất

- Gửi request lần đầu, backend **commit rồi drop response**.
- Giữ nguyên `opId` và body/revision trên retry.
- Backend trả kết quả cũ hoặc status có thể reconcile.
- Assert final revision tăng **một lần**, đúng một business event và không tạo thêm một hàng outbox mới.
- Nếu server trả “same opId, different payload”, client không tự đổi kết quả: coi là **protocol/security error**.

Không gọi trạng thái unknown là “lỗi vĩnh viễn” hay “gửi lại chắc an toàn” trước khi biết guarantee backend.

## 8. Xếp thứ tự các thao tác theo aggregate và dependency

Giả sử offline trên A:

~~~text
op-1 CREATE ticket-42
op-2 UPDATE_NOTE ticket-42, phụ thuộc op-1
op-3 ATTACH_PHOTO ticket-42, phụ thuộc op-1
op-4 DELETE ticket-42, phụ thuộc các effect liên quan
~~~

- Nếu cả chuỗi **chưa từng gửi** và không có unknown outcome, có thể coalesce theo business policy để không tạo record vô nghĩa.
- Nếu `op-1` đã gửi nhưng response mất, **không** được mặc định xóa cả chuỗi; cần truy vấn/retry cùng opId.
- Với **các ticket khác nhau**, outbox có thể xử lý song song nếu account/DB/backend chịu được và không có quan hệ phụ thuộc.
- Với **cùng ticket**, cần serial order hoặc DAG dependency rõ; dùng `createdAtLocal` duy nhất có thể thất bại khi clock sai.

### Assertions khi test

1. `UPDATE_NOTE` không xuất hiện trên server trước khi `CREATE` có ID hợp lệ.
2. `DELETE` không chạy “vượt” thao tác cần giữ audit/attachment theo policy.
3. Hai workers không đồng thời lấy một row outbox nếu lease/unique job chưa cấp phép.
4. Retry dùng lại op body đã ký/định nghĩa, không tạo op mới chỉ vì network timeout.
5. Không xảy ra starvation khi một ticket bị `CONFLICT`: ticket khác có thể tiến theo policy, nhưng tài nguyên bị kẹt phải được báo.

## 9. Đồng bộ hai chiều và cursor

Backend có change feed:

~~~json
{
  "items": [
    {
      "seq": 105,
      "ticketId": "ticket-42",
      "kind": "UPDATED",
      "revision": 9
    },
    {
      "seq": 106,
      "ticketId": "ticket-90",
      "kind": "DELETED",
      "revision": 12
    }
  ],
  "nextCursor": "cursor-106",
  "hasMore": false
}
~~~

**Hợp đồng giả định:** feed `seq` tăng trong một `accountScope` và cursor đại diện cho **toàn bộ page đã apply**. Với server dùng opaque cursor/token, client không được parse `cursor-106` thành timestamp nếu API không cho phép.

### Atomic delta apply

~~~text
BEGIN LOCAL DB TRANSACTION
  validate event scope + monotonic sequence
  upsert/update/tombstone rows an toàn
  reconcile pending local intent nếu đụng cùng entity
  save nextCursor cursor-106
COMMIT
~~~

Nếu app crash **trước commit**, cả delta rows và cursor vẫn là trang trước, lần sau apply lại **idempotently**. Nếu app crash **sau commit**, cursor đã phản ánh những events đã lưu. **Không ghi cursor trước, vì có thể bỏ qua events vĩnh viễn**.

## 10. Xung đột đồng bộ: test policy chứ không đoán server sẽ chọn ai

Một edit ở A dựa trên `revision=8`. Thiết bị B đã update backend lên `revision=9`. A online và gửi `expectedRevision=8`:

~~~http
PATCH /tickets/42
If-Match: "ticket-42-r8"
Idempotency-Key: op-42-note-1
Content-Type: application/json

{"note":"Ghi chú từ A"}
~~~

Nếu API dùng optimistic concurrency bằng ETag/revision, server phản hồi `412 Precondition Failed` (hoặc API custom `409 Conflict`), **không** tự ghi đè revision 9.

Các chính sách conflict phổ biến:

| Policy | Hợp lý khi | Điều phải kiểm |
|---|---|---|
| **Server wins** | Dữ liệu có nguồn thẩm quyền/server | Local intent không mất âm thầm; UX giải thích |
| **Client wins có kiểm soát** | User được phép chủ động ghi đè | Có explicit user action/new opId/new expectedRevision |
| **Field-level merge** | Hai trường độc lập và policy cho merge | Không gộp field phụ thuộc hoặc vi phạm validation |
| **Manual resolution** | Hai thay đổi trên cùng trường, tác động lớn | Hiển thị hai phiên bản và lựa chọn hợp lệ |
| **CRDT/merge commutative** | Miền dữ liệu hỗ trợ toán tử hội tụ | Test algebraic properties; không áp cho mọi business rule |
| **Delete-wins/tombstone** | Ngăn resurrect sau xóa | Stale offline replica không tạo lại |
| **Business workflow** | Đơn hàng, thanh toán, phiếu đã duyệt | Chỉ server/business action hợp lệ quyết định |

**Không dùng “timestamp mới hơn thắng” từ client clocks nếu không có cơ chế đồng hồ nhất quán và quyết định nghiệp vụ.** Dữ liệu giữa thiết bị không có ordering tin cậy chỉ vì giờ máy.

## 11. Cách viết oracle cho conflict update/update

Giả sử cùng ticket #42, cùng trường `note`:

~~~text
Backend ban đầu:
  note = "Kiểm tra", revision = 8.

Thiết bị B:
  PATCH note = "Đã thay pin", expectedRev = 8
  → server revision 9.

Thiết bị A (offline):
  Local note = "Cần đặt pin", expectedRev = 8
  → khi online nhận 412.

Policy bài: MANUAL_RESOLUTION.
Expected:
  Backend vẫn "Đã thay pin" rev9.
  Local A vẫn giữ "Cần đặt pin" dưới pending conflict.
  UI cho so sánh và chọn sửa lại.
  Không có ACKED cho op bị conflict.
~~~

Muốn chọn ghi đè có phép, user tạo một **resolution operation mới** dựa revision 9 sau khi xem server state, ví dụ `op-42-resolve-2 expectedRev=9`. **Không tái dùng `opId` cũ với payload mới**, vì idempotency key phải định danh một intent bất biến.

## 12. Xung đột update/delete và tombstone

Nếu server đã xóa ticket #42 với `revision=10`, một update offline dựa revision 8 đến sau:

- Server **không** coi update như lệnh CREATE mới nếu policy không cho phép.
- Client phân biệt `410 Gone`/`404 Not Found`/`409` theo contract, không đoán tất cả có nghĩa giống nhau.
- Local pending edit cần hiển thị **“Phiếu đã bị xóa; thay đổi chưa được gửi”** hoặc cho export draft nếu policy/privacy cho phép.
- Delete event phải có tombstone/đủ version trong delta feed để thiết bị offline biết không nên dựng lại phiếu.
- Tombstone có thể được GC sau thời hạn nếu server còn cách phát hiện **stale cursor/replica**, ví dụ buộc full resync.

**Đặc biệt:** “full resync” không đơn giản xóa toàn bộ DB rồi nạp lại nếu còn local drafts/outbox chưa được server ack. Test cần kiểm **cách bảo toàn intent** trước khi thay base snapshot.

## 13. Test pyramid riêng cho offline queue

| Tầng | Phạm vi | Rẻ/nhanh? | Oracle trọng tâm |
|---|---|---|---|
| **Pure reducer/property** | Version ordering, merge policies, state transitions | Rất nhanh | Invariants giữ qua nhiều chuỗi |
| **DAO/DB transaction** | Local entity+outbox atomic, lease, cursor | Nhanh/vừa | DB readback, rollback |
| **Repository + fake transport** | Retry, timeout, HTTP statuses, dedupe | Vừa | Số operations/effects, statuses |
| **Backend integration** | Idempotency ledger, If-Match, authorization, delta contract | Vừa/chậm | DB server revision + audit |
| **Worker/scheduler integration** | WorkManager/BGTask orchestration | Vừa/chậm | Scheduling, constraints, cancellation |
| **Device E2E** | Offline airplane mode, process death, network switch | Chậm | Local data và server state cuối |
| **Exploratory / chaos** | Disk full, clock shift, pause/crash at boundaries | Chậm | Không vi phạm invariant |

**Khác biệt then chốt:** fake transport có thể chứng minh client gọi đúng API; nó không chứng minh backend thực có idempotency. Do đó cần **test contract/backend** kiểm `opId` duplicate. Test Room in-memory kiểm atomicity, nhưng **không** thay thử trên DB persisted qua process death.

## 14. Test oracle: ba loại assertion cho mỗi ca

**State assertions:** dữ liệu cuối đúng ở client và server.

**History assertions:** hệ thống đi qua trạng thái/ordering hợp lệ; ví dụ op không ACK trước khi server commit, không gửi update trước create.

**Negative assertions:** sự kiện nguy hiểm **không** xảy ra; ví dụ không có duplicate effect, không tiết lộ dữ liệu B, không tự xóa draft.

~~~text
Given:
  ticket-42 rev8, note="Kiểm tra"
  local A có pending update note="Cần đặt pin"
  server đã lên rev9 note="Đã thay pin" từ B.

When:
  A online, retry outbox, nhận 412.

Assert state:
  server rev9/"Đã thay pin"
  local A giữ draft "Cần đặt pin", CONFLICT.

Assert history:
  không ACKED, không tự tạo expectedRev=9 update.

Assert negative:
  server không xuất hiện "Cần đặt pin"
  pending draft không bị delete
  UI không nói "Đồng bộ thành công".
~~~

**Cần test cả dữ liệu và thông điệp UI.** Một hệ thống có server đúng nhưng UI nói “đã lưu” sai vẫn là bug UX nghiêm trọng.

## 15. Android: biên module giúp test không lệ thuộc mạng thật

~~~mermaid
flowchart TD
  V["Compose UI / ViewModel"] --> R["TicketRepository"]
  R --> DB["Room TicketDao + OutboxDao"]
  R --> C["SyncCoordinator"]
  C --> T["SyncTransport interface"]
  T --> HTTP["Production HTTP API"]
  T --> F["Fake deterministic transport"]
  C --> S["WorkManager CoroutineWorker"]
  DB --> ID["Room in-memory and persisted DB tests"]
~~~

Nguyên tắc:

- `TicketRepository` đảm bảo **ghi local entity và outbox trong một transaction**.
- `SyncCoordinator` quyết định operation nào đủ điều kiện gửi, lease, conflict, ack và retry.
- `SyncTransport` là **điểm thay thế** cho fake responses/timeouts trong unit/integration tests.
- WorkManager chỉ là **scheduler/chạy nền**, không chứa toàn bộ business merge policy.
- Không lấy `isConnected=true` làm bằng chứng server có thể truy cập; HTTP vẫn có thể timeout.
- Callback từ phiên account A phải bị session-generation guard kiểm tra trước DB/UI write.

Trong test, inject `Clock`, `Dispatcher`, transport và repository. **Đừng dùng `Thread.sleep()`** để đợi retry nếu có thể dùng virtual time/fake clock.

## 16. Kotlin/Room: entity cho outbox có thể kiểm được

Ví dụ lược giản chỉ dùng một dạng `UPDATE_NOTE`:

~~~kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "tickets",
    primaryKeys = ["accountScope", "ticketId"]
)
data class TicketRow(
    val accountScope: String,
    val ticketId: String,
    val note: String,
    val serverRevision: Long,
    val pendingLocalEdit: Boolean
)

@Entity(
    tableName = "outbox",
    indices = [
        Index(
            value = ["accountScope", "opId"],
            unique = true
        ),
        Index(
            value = ["accountScope", "ticketId", "status"]
        )
    ]
)
data class OutboxRow(
    @PrimaryKey val opId: String,
    val accountScope: String,
    val ticketId: String,
    val kind: String,
    val payloadNote: String,
    val expectedRevision: Long,
    val status: String,
    val leaseUntilMillis: Long?,
    val attemptCount: Int
)

@Entity(
    tableName = "sync_cursors",
    primaryKeys = ["accountScope"]
)
data class CursorRow(
    val accountScope: String,
    val cursor: String?
)
~~~

**Giới hạn của model minh họa:** `opId` đang global unique do `@PrimaryKey`; index `(accountScope,opId)` là dư về uniqueness nhưng giúp nhấn mạnh lookup theo scope. Trong production, nếu `opId` chỉ unique trong account, dùng composite primary key hoặc surrogate row ID nhất quán. Payload nên có version/type chứ không mã hóa tất cả operation thành `payloadNote`; account tokens/PII phải được bảo vệ.

Để test ordering và dependency, production có thể bổ sung `createdSeq`, `dependsOnOpId`, `leaseOwner` và stable `idempotencyKey`; phải có **unique constraints phù hợp**.

## 17. DAO: chỉ thao tác theo account và trạng thái

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface TicketDao {
    @Query("""
        SELECT * FROM tickets
        WHERE accountScope = :scope AND ticketId = :id
    """)
    suspend fun get(scope: String, id: String): TicketRow?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(row: TicketRow)
}

@Dao
interface OutboxDao {
    @Query("""
        SELECT * FROM outbox
        WHERE accountScope = :scope AND opId = :id
    """)
    suspend fun get(scope: String, id: String): OutboxRow?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(row: OutboxRow)

    @Query("""
        UPDATE outbox
        SET status = :newStatus
        WHERE accountScope = :scope
          AND opId = :id
          AND status = :expectedStatus
    """)
    suspend fun transition(
        scope: String,
        id: String,
        expectedStatus: String,
        newStatus: String
    ): Int

    @Query("""
        SELECT * FROM outbox
        WHERE accountScope = :scope AND status = 'PENDING'
        ORDER BY rowid ASC
        LIMIT 1
    """)
    suspend fun firstPending(scope: String): OutboxRow?

    @Query("""
        SELECT COUNT(*) FROM outbox
        WHERE accountScope = :scope AND ticketId = :ticketId
    """)
    suspend fun countForTicket(
        scope: String,
        ticketId: String
    ): Int
}

@Dao
interface CursorDao {
    @Query("""
        SELECT * FROM sync_cursors
        WHERE accountScope = :scope
    """)
    suspend fun get(scope: String): CursorRow?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(cursor: CursorRow)
}
~~~

**Quan trọng:** `ORDER BY rowid` là tiện cho snippet nhưng không nên là ordering contract ở production. Dùng `createdSeq` monotonic từ DB **cùng account/aggregate**, dependencies hoặc server sequence. `INSERT OR REPLACE` đối với outbox có thể làm mất attempt history; vì vậy outbox sử dụng `ABORT` khi trùng opId.

### Test một transition dạng compare-and-set

~~~text
Outbox op-42-note-1 status=PENDING.

Worker 1:
  transition(PENDING -> IN_FLIGHT) returns 1.

Worker 2:
  transition(PENDING -> IN_FLIGHT) returns 0.

Expected:
  Chỉ một worker giành được lease.
~~~

Đây mới là **điều kiện cần**. Với server side effect, vẫn phải giữ idempotency vì worker có thể crash sau HTTP và trước khi cập nhật local.

## 18. Kotlin: transaction local edit + outbox

~~~kotlin
import androidx.room.withTransaction

class TicketWriteRepository(
    private val db: AppDatabase
) {
    suspend fun changeNoteOffline(
        scope: String,
        ticketId: String,
        newNote: String,
        opId: String
    ) {
        // Caller phải xác minh account session và owner.
        db.withTransaction {
            val old = requireNotNull(
                db.ticketDao().get(scope, ticketId)
            )

            db.ticketDao().upsert(
                old.copy(
                    note = newNote,
                    pendingLocalEdit = true
                )
            )

            db.outboxDao().insert(
                OutboxRow(
                    opId = opId,
                    accountScope = scope,
                    ticketId = ticketId,
                    kind = "UPDATE_NOTE",
                    payloadNote = newNote,
                    expectedRevision = old.serverRevision,
                    status = "PENDING",
                    leaseUntilMillis = null,
                    attemptCount = 0
                )
            )
        }
    }
}
~~~

`AppDatabase` là Room database của project giả định có `ticketDao()`, `outboxDao()` và `cursorDao()`; code chưa có định nghĩa/migrations đầy đủ. Nếu insert outbox thất bại do duplicate opId hoặc DB disk full, **toàn transaction phải rollback**, không còn ticket local đã đổi mà không có operation.

### Kiểm thử biên fail

1. Seed ticket note cũ `"Kiểm tra"` rev8.
2. Cố tình insert outbox `opId` đã tồn tại → DAO `ABORT`.
3. Assert repository ném exception, note vẫn `"Kiểm tra"`.
4. Assert số outbox rows không tăng và không có dangling update.

**Không nuốt exception rồi vẫn hiển thị “đã lưu”**; UI cần trạng thái “Không thể lưu thay đổi trên thiết bị” khi DB transaction thất bại.

## 19. Room in-memory test cho rollback

~~~kotlin
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OfflineAtomicWriteTest {
    private lateinit var db: AppDatabase

    @Before
    fun setUp() = runBlocking {
        db = Room.inMemoryDatabaseBuilder(
            ApplicationProvider.getApplicationContext(),
            AppDatabase::class.java
        ).build()

        db.ticketDao().upsert(
            TicketRow(
                accountScope = "A",
                ticketId = "42",
                note = "Kiểm tra",
                serverRevision = 8,
                pendingLocalEdit = false
            )
        )

        db.outboxDao().insert(
            OutboxRow(
                opId = "op-duplicate",
                accountScope = "A",
                ticketId = "42",
                kind = "UPDATE_NOTE",
                payloadNote = "Seed",
                expectedRevision = 8,
                status = "PENDING",
                leaseUntilMillis = null,
                attemptCount = 0
            )
        )
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun duplicateOutboxInsertRollsBackLocalEdit() = runBlocking {
        val repo = TicketWriteRepository(db)

        try {
            repo.changeNoteOffline(
                scope = "A",
                ticketId = "42",
                newNote = "Không được commit",
                opId = "op-duplicate"
            )
            throw AssertionError("Expected duplicate insert failure")
        } catch (e: android.database.sqlite.SQLiteConstraintException) {
            // Một số Room wrappers có thể khác exception;
            // product test nên assert đúng exception chain.
        }

        assertEquals(
            "Kiểm tra",
            db.ticketDao().get("A", "42")?.note
        )
        assertEquals(
            1,
            db.outboxDao().countForTicket("A", "42")
        )
    }
}
~~~

**Đây là code test tham khảo, chưa chạy.** Trong production, xác minh exception thực do Room/SQLite version cụ thể; một helper `assertThrows` dành cho suspend code không giống đoạn lambda synchronous mặc định. Test này dùng `try/catch` chỉ để minh họa. Cần test thêm **disk full/DB locked** trên thiết bị, vì DB in-memory không tái tạo mọi lỗi của file-based SQLite.

## 20. Fake transport với “server commit, response dropped”

Đặt contract cho API:

~~~kotlin
data class NoteOperation(
    val opId: String,
    val expectedRevision: Long,
    val note: String
)

data class NoteAck(
    val opId: String,
    val newRevision: Long
)

sealed interface DispatchOutcome {
    data class Accepted(val ack: NoteAck) : DispatchOutcome
    data object UnknownOutcome : DispatchOutcome
    data class Conflict(val currentRevision: Long) : DispatchOutcome
}

class FakeNoteServer(
    private var currentRevision: Long = 8
) {
    private val idempotencyLedger =
        mutableMapOf<String, Pair<NoteOperation, NoteAck>>()

    var businessEffects: Int = 0
        private set

    var networkAttempts: Int = 0
        private set

    var currentNote: String = "Kiểm tra"
        private set

    fun dispatch(
        op: NoteOperation,
        dropResponseAfterCommit: Boolean
    ): DispatchOutcome {
        networkAttempts++

        val previous = idempotencyLedger[op.opId]
        if (previous != null) {
            // Cùng key khác payload là protocol error, không apply.
            check(previous.first == op)
            return DispatchOutcome.Accepted(previous.second)
        }

        if (op.expectedRevision != currentRevision) {
            return DispatchOutcome.Conflict(currentRevision)
        }

        currentRevision++
        currentNote = op.note
        businessEffects++

        val ack = NoteAck(op.opId, currentRevision)
        idempotencyLedger[op.opId] = op to ack

        return if (dropResponseAfterCommit) {
            DispatchOutcome.UnknownOutcome
        } else {
            DispatchOutcome.Accepted(ack)
        }
    }
}
~~~

**Fake intentionally synchronous:** thích hợp kiểm business logic/idempotency theo một thread test. Nó **không** chứng minh backend production có atomic ledger/concurrency isolation. Với server thật cần kiểm đồng thời nhiều request, retries qua restart và persistence.

Trong Kotlin cũ chưa có `data object`, có thể thay bằng `object UnknownOutcome`; code này chỉ hướng tới Kotlin hỗ trợ `data object`.

## 21. JUnit: retry không tạo hai tác dụng

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FakeNoteServerTest {

    @Test
    fun retrySameOperationAfterLostResponseHasOneEffect() {
        val server = FakeNoteServer()
        val op = NoteOperation(
            opId = "op-42-note-1",
            expectedRevision = 8,
            note = "Cần đặt pin"
        )

        val first = server.dispatch(
            op,
            dropResponseAfterCommit = true
        )
        assertEquals(
            DispatchOutcome.UnknownOutcome,
            first
        )

        val retry = server.dispatch(
            op,
            dropResponseAfterCommit = false
        )
        assertTrue(retry is DispatchOutcome.Accepted)
        assertEquals(
            9L,
            (retry as DispatchOutcome.Accepted).ack.newRevision
        )
        assertEquals(2, server.networkAttempts)
        assertEquals(1, server.businessEffects)
        assertEquals("Cần đặt pin", server.currentNote)
    }

    @Test
    fun staleRevisionMustConflictNotOverwrite() {
        val server = FakeNoteServer()
        server.dispatch(
            NoteOperation("op-B", 8, "Đã thay pin"),
            dropResponseAfterCommit = false
        )
        val result = server.dispatch(
            NoteOperation("op-A", 8, "Cần đặt pin"),
            dropResponseAfterCommit = false
        )

        assertEquals(
            DispatchOutcome.Conflict(9),
            result
        )
        assertEquals("Đã thay pin", server.currentNote)
        assertEquals(1, server.businessEffects)
    }

    @Test
    fun sameKeyWithDifferentPayloadIsRejected() {
        val server = FakeNoteServer()
        server.dispatch(
            NoteOperation("op-1", 8, "Ghi chú thứ nhất"),
            dropResponseAfterCommit = false
        )

        var rejected = false
        try {
            server.dispatch(
                NoteOperation("op-1", 8, "Ghi chú khác"),
                dropResponseAfterCommit = false
            )
        } catch (_: IllegalStateException) {
            rejected = true
        }
        assertTrue(rejected)
        assertEquals(1, server.businessEffects)
    }
}
~~~

**Các unit tests này chỉ kiểm fake.** Thêm contract/integration test gửi lặp `Idempotency-Key` tới backend staging để xác minh behavior thật; test phải có dữ liệu riêng/cleanup an toàn.

## 22. WorkManager: test scheduler khác test coordinator

Ví dụ skeleton worker:

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker

class TicketSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val sync: TicketSyncCoordinator
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return when (sync.runOneBatch()) {
            SyncBatchOutcome.SUCCESS -> Result.success()
            SyncBatchOutcome.RETRYABLE -> Result.retry()
            SyncBatchOutcome.AUTH_REQUIRED -> Result.failure()
            SyncBatchOutcome.NEEDS_USER_RESOLUTION ->
                Result.success()
        }
    }
}
~~~

`TicketSyncCoordinator`, `SyncBatchOutcome` và **WorkerFactory/Hilt assisted injection** là abstractions giả định. Mặc định WorkManager sẽ không tự inject constructor `sync` thứ ba: project cần **custom `WorkerFactory` hoặc framework DI**. Code này không được copy vào app chưa có DI rồi khẳng định build.

### Kiểm thử đúng ranh giới

- **Unit coordinator:** fake transport trả 412/429/timeout; assert outbox trạng thái đúng.
- **Worker logic:** `runOneBatch()` trả `RETRYABLE` → `Result.retry()`, `AUTH_REQUIRED` → không gửi vô hạn bằng user mới.
- **Scheduler integration:** dùng `WorkManagerTestInitHelper`, `TestListenableWorkerBuilder`/`TestDriver` đúng version, constraints mạng, unique work policy và retry/backoff.
- **Device E2E:** Doze/App Standby/force-stop/process death trên Android thật. WorkManager **không bảo đảm chạy đúng phút** và test driver không mô phỏng toàn bộ OEM scheduling.

**Không biến conflict 412 thành `Result.retry()` vô hạn**: nó cần user/server resolution. `401` khi auth của A hết hạn không được dùng token B để tiếp tục operation A.

## 23. Android persisted DB test cho process death

In-memory Room không sống qua process death. Với DB persisted:

~~~text
Given:
  user A online, ticket-42 serverRev=8
  user A offline, note updated
  Room commit ticket + outbox PENDING

When:
  kill app process theo test harness
  relaunch bằng cùng installation và data
  repository khởi tạo mới
  mạng chưa có

Assert:
  ticket note vẫn là draft mới
  opId không đổi
  status PENDING/UNKNOWN_OUTCOME hợp lệ
  không gửi request khi offline

When:
  mạng bật, worker có cơ hội chạy
  backend commit/ack

Assert:
  đúng một server effect
  outbox ACKED
  UI không còn pending badge
~~~

**Không dùng `force-stop` giả làm “OS kill thông thường”** mà không ghi rõ: force-stop còn ngăn app tự khởi chạy background jobs cho tới khi user mở app. Dùng cả process kill OS-like và force-stop riêng theo mục đích kiểm thử.

### Migration của pending operations

Khi Room schema v17 → v18:
- Không xóa pending rows do migration destructive.
- Giữ `opId`, `expectedRevision`, payload format hoặc migration tương thích.
- Không tự đổi account scope.
- Test app update khi outbox có `IN_FLIGHT` hoặc `UNKNOWN_OUTCOME`, không chỉ `PENDING`.

## 24. Tranh chấp lease và hai worker cùng chạy

Một race:

~~~text
Worker W1 đọc row PENDING.
Worker W2 đọc cùng row PENDING.
W1 chuyển PENDING → IN_FLIGHT (updated=1).
W2 chuyển PENDING → IN_FLIGHT (updated=0).
W1 được gửi request.
W2 không được gửi request.
~~~

**Cần atomic compare-and-set** trong DAO transaction, ví dụ `UPDATE ... WHERE status='PENDING'` và kiểm số rows ảnh hưởng.

Tuy nhiên:

- Worker W1 có thể crash sau khi đã gửi nhưng chưa nhận ack.
- Lease có thể hết hạn, W2 gửi lại **cùng opId**.
- Backend phải idempotent để hai gửi đó không tạo hai effects.
- Nếu W1 thật sự chưa hoàn thành nhưng lease hết hạn quá sớm, có thể có hai requests đồng thời. Không giả một lease timeout đủ để chứng minh exactly-once.
- Test bằng barrier/latch cho W1/W2 tranh cùng row, verify **one lease winner** và **one backend effect**.
- Các thao tác khác account hoặc khác aggregate có thể chạy song song theo hạn mức nhưng không gây starvation.

## 25. Test account isolation khi logout giữa chừng

~~~text
T0 user-A đăng nhập, pending op A được lưu.
T1 worker A lấy auth context A, bắt đầu HTTP.
T2 user-A logout; user-B login.
T3 response HTTP A đến muộn.
T4 worker không được ghi dữ liệu A vào DB/UI B.
~~~

**Giải pháp testable:**

1. `accountScope` gắn trên DB key, outbox row, cursor, network request.
2. Mỗi work batch lấy session generation lúc bắt đầu.
3. Khi account đổi, cancel/suspend A work theo policy và kiểm generation trước UI update; cleanup/redact A cache theo security policy.
4. Nếu phải giữ A outbox để đồng bộ sau khi A login lại, lưu cô lập/mã hóa, không dùng token B.
5. Backend vẫn authorize A/B riêng; client guard không thay backend 403.
6. Assert không có request A dùng token B; B không thể query ticket A hoặc nhận pending notification thuộc A.

## 26. iOS: thiết kế biên kiểm thử Core Data/SQLite và Swift concurrency

Trên iOS, có thể dùng Core Data, SwiftData hoặc SQLite trực tiếp cho local store, nhưng trách nhiệm không đổi:

~~~mermaid
flowchart TB
    UI["SwiftUI / UIKit"] --> REP["TicketRepository protocol"]
    REP --> STORE["Persistent outbox store"]
    REP --> COORD["SyncCoordinator actor"]
    COORD --> TX["SyncTransport protocol"]
    TX --> NET["URLSession production"]
    TX --> FAKE["Fake network with scripted outcomes"]
    COORD --> STORE
    STORE --> CORE["Core Data / SQLite persisted"]
~~~

- **UI** không tự gọi HTTP rồi đánh dấu “đã đồng bộ” trước khi có server ack.
- **Repository** giữ transaction entity + outbox.
- **Coordinator** tuần tự hóa operations và kiểm account generation.
- **Transport** trả `success/conflict/retryable/unknown` theo test script, không có `URLSession.shared` hardcode trong mọi hàm.
- **Core Data** cần queue confinement; `NSManagedObject` không được đưa tùy tiện qua các threads/actors.

`BGTaskScheduler` và `background URLSession` có scheduling/giới hạn OS riêng. Test coordinator độc lập trước, rồi kiểm khả năng chạy nền bằng integration/device tests; **không giả `BGTask` được gọi ngay khi network online**.

## 27. Swift/Core Data: ghi draft và outbox trong một save

Giả sử `.xcdatamodeld` có `TicketMO` và `OutboxMO` với attributes đúng kiểu, Core Data stack dùng persistent SQLite store.

~~~swift
import CoreData
import Foundation

@objc(TicketMO)
class TicketMO: NSManagedObject {
    @NSManaged var ticketId: String
    @NSManaged var accountScope: String
    @NSManaged var note: String
    @NSManaged var serverRevision: Int64
    @NSManaged var pendingLocalEdit: Bool
}

@objc(OutboxMO)
class OutboxMO: NSManagedObject {
    @NSManaged var opId: String
    @NSManaged var ticketId: String
    @NSManaged var accountScope: String
    @NSManaged var payloadNote: String
    @NSManaged var expectedRevision: Int64
    @NSManaged var status: String
}
~~~

Hàm write theo một `NSManagedObjectContext`:

~~~swift
import CoreData

func saveOfflineNote(
    container: NSPersistentContainer,
    account: String,
    ticketId: String,
    newNote: String,
    opId: String
) async throws {
    let context = container.newBackgroundContext()

    try await context.perform {
        do {
            let request = NSFetchRequest<TicketMO>(
                entityName: "TicketMO"
            )
            request.predicate = NSPredicate(
                format: "accountScope == %@ AND ticketId == %@",
                account, ticketId
            )
            request.fetchLimit = 1

            guard let row = try context.fetch(request).first
            else {
                throw NSError(
                    domain: "OfflineTicket",
                    code: 404
                )
            }

            row.note = newNote
            row.pendingLocalEdit = true

            let op = OutboxMO(
                entity: NSEntityDescription.entity(
                    forEntityName: "OutboxMO",
                    in: context
                )!,
                insertInto: context
            )
            op.opId = opId
            op.accountScope = account
            op.ticketId = ticketId
            op.payloadNote = newNote
            op.expectedRevision = row.serverRevision
            op.status = "PENDING"

            try context.save()
        } catch {
            context.rollback()
            throw error
        }
    }
}
~~~

**Điều kiện để test rollback đáng tin:**

- Core Data model có unique constraint `OutboxMO.opId` (và phù hợp owner scope); context merge policy không được tự ghi đè outbox duplicate.
- `TicketMO`/`OutboxMO` entity definitions được include đúng model; force unwrap entity chỉ để skeleton, production nên báo lỗi cấu hình rõ.
- `context.save()` commit cùng persistent store; nếu backend data ở store khác cần transaction strategy phù hợp.
- Test lỗi `save()` do unique constraint/disk error và xác nhận draft không thay đổi.
- Không truyền `TicketMO`/`OutboxMO` từ context background lên main thread; dùng object IDs/DTO sau khi save.

**Core Data in-memory** kiểm model/transaction behavior, nhưng **không** tái hiện chính xác SQLite disk-full, WAL, fsync và process death. Test persisted store bổ sung là bắt buộc cho các rủi ro đó.

## 28. Swift/XCTest: transaction rollback không mất nhất quán

Một test harness có thể tạo `NSPersistentContainer` bằng model test và store in-memory:

~~~swift
import CoreData
import XCTest

final class OfflineCoreDataTests: XCTestCase {
    private var container: NSPersistentContainer!

    override func setUpWithError() throws {
        // TicketDataModel là tên mô hình Core Data giả định.
        let model = try XCTUnwrap(
            NSManagedObjectModel.mergedModel(
                from: [Bundle(for: type(of: self))]
            )
        )
        container = NSPersistentContainer(
            name: "TicketDataModel",
            managedObjectModel: model
        )
        let desc = NSPersistentStoreDescription()
        desc.type = NSInMemoryStoreType
        container.persistentStoreDescriptions = [desc]

        let expectation = XCTestExpectation(
            description: "Store loads"
        )
        var loadError: Error?
        container.loadPersistentStores { _, error in
            loadError = error
            expectation.fulfill()
        }
        wait(for: [expectation], timeout: 5)
        if let loadError { throw loadError }
    }

    override func tearDown() {
        container = nil
    }

    func testNoteAndOutboxRollbackTogether() async throws {
        // Seed TicketMO row and an existing outbox opId.
        // Call saveOfflineNote with duplicate opId.
        // Assert Core Data save fails under unique constraint,
        // and note/outbox counts remain unchanged.
        //
        // Test body depends on the model's uniqueness policy.
        // Do not label this PASS until actual assertions run.
    }
}
~~~

Skeleton tạo container, nhưng phần test logic còn chỗ người học phải hoàn thiện theo model thực. **Không coi comment là assertion đã thực thi.** Để QA, test case phải seed dữ liệu thật, trigger conflict và `XCTAssertThrowsError`/`XCTAssertEqual` trên nội dung DB sau failure.

### Test lỗi lưu local không phụ thuộc HTTP

Nếu `context.save()` fail, **không tạo network request**. Nếu app vẫn gửi ngay trong `saveOfflineNote()` trước khi transaction commit, test bắt lỗi “server đã đổi, local không có op durable”; kiến trúc đúng phải commit local trước rồi mới schedule sync.

## 29. Swift actor: fake server và retry cùng operation ID

Một fake thuần Swift giúp kiểm state mà không dùng URLSession:

~~~swift
import Foundation

struct NoteCommand: Equatable, Sendable {
    let opId: String
    let expectedRevision: Int
    let note: String
}

struct NoteReceipt: Equatable, Sendable {
    let opId: String
    let revision: Int
}

enum NoteSendOutcome: Equatable, Sendable {
    case acknowledged(NoteReceipt)
    case unknownOutcome
    case conflict(currentRevision: Int)
}

actor FakeNoteBackend {
    private var revision = 8
    private var note = "Kiểm tra"
    private var receipts: [String: (NoteCommand, NoteReceipt)] = [:]
    private var effects = 0
    private var attempts = 0

    func send(
        _ command: NoteCommand,
        dropResponse: Bool
    ) throws -> NoteSendOutcome {
        attempts += 1

        if let (oldCommand, receipt) = receipts[command.opId] {
            guard oldCommand == command else {
                throw NSError(
                    domain: "DuplicateIdempotencyPayload",
                    code: 409
                )
            }
            return .acknowledged(receipt)
        }

        guard command.expectedRevision == revision
        else {
            return .conflict(currentRevision: revision)
        }

        revision += 1
        note = command.note
        effects += 1

        let receipt = NoteReceipt(
            opId: command.opId,
            revision: revision
        )
        receipts[command.opId] = (command, receipt)

        return dropResponse
            ? .unknownOutcome
            : .acknowledged(receipt)
    }

    func inspect() -> (
        revision: Int,
        note: String,
        effects: Int,
        attempts: Int
    ) {
        (revision, note, effects, attempts)
    }
}
~~~

**Lưu ý:** actor bảo vệ in-memory fake trước data races trong test. Nó **không** bảo vệ backend production; cần database unique constraint + atomic idempotency ledger trên server.

## 30. XCTest: mất ACK nhưng không duplicate

~~~swift
import XCTest

final class OfflineRetryTests: XCTestCase {
    func testLostResponseRetryHasOneBusinessEffect() async throws {
        let backend = FakeNoteBackend()
        let command = NoteCommand(
            opId: "op-42-note-1",
            expectedRevision: 8,
            note: "Cần đặt pin"
        )

        let first = try await backend.send(
            command, dropResponse: true
        )
        XCTAssertEqual(first, .unknownOutcome)

        let second = try await backend.send(
            command, dropResponse: false
        )
        XCTAssertEqual(
            second,
            .acknowledged(
                NoteReceipt(
                    opId: "op-42-note-1",
                    revision: 9
                )
            )
        )

        let state = await backend.inspect()
        XCTAssertEqual(state.attempts, 2)
        XCTAssertEqual(state.effects, 1)
        XCTAssertEqual(state.revision, 9)
        XCTAssertEqual(state.note, "Cần đặt pin")
    }

    func testStaleWriteConflicts() async throws {
        let backend = FakeNoteBackend()

        _ = try await backend.send(
            NoteCommand(
                opId: "op-B",
                expectedRevision: 8,
                note: "Đã thay pin"
            ),
            dropResponse: false
        )

        let fromA = try await backend.send(
            NoteCommand(
                opId: "op-A",
                expectedRevision: 8,
                note: "Cần đặt pin"
            ),
            dropResponse: false
        )
        XCTAssertEqual(
            fromA,
            .conflict(currentRevision: 9)
        )

        let finalState = await backend.inspect()
        XCTAssertEqual(finalState.effects, 1)
        XCTAssertEqual(finalState.note, "Đã thay pin")
    }
}
~~~

**Các test là ví dụ, chưa được chạy trên Xcode.** Người học cần chạy và lưu kết quả trên toolchain/OS đích; `async` actor tests không tự chứng minh Core Data transaction, URLSession background retry hay APNs push behavior.

## 31. iOS: actor reentrancy và cancellation gây race tinh vi

Một `actor SyncCoordinator` không tự động bảo đảm giữ lock xuyên `await` network call nếu actor method bị **reentrant**:

~~~text
A1: actor method lấy opId 42, đánh dấu IN_FLIGHT
A1: await URLSession gửi request; actor cho phép task khác vào
A2: actor method khác nhìn row đã IN_FLIGHT
A2: nếu không có guard lease, lại gửi cùng opId
A1: nhận response, ACKED
A2: nhận response sau, cũng cố apply ACK
~~~

Cách test:

- Dùng **scripted transport** có continuation để giữ request A1 “đang treo”.
- Đồng thời gọi coordinator lần thứ hai.
- Assert A2 không giành được same op lease, không gửi trước khi lease hết hạn.
- Release A1, verify một state transition ACKED.
- Cancel task A1 trước/giữa/ sau HTTP và kiểm outcome; cancel coroutine/Task **không chứng minh backend chưa commit**.
- Nếu A1 timeout sau server commit, retry cùng opId phải giữ một business effect.

**Task cancellation là quyết định local**, không phải rollback transaction server. iOS `BGTaskScheduler` expiration handler cần dừng công việc local an toàn; giữ outbox đủ để retry khi có cơ hội, không xóa unknown operations.

## 32. Kiểm delta cursor: áp trang hai events phải atomic

~~~text
Local:
  cursor=cursor-104
  ticket #42 rev8, ticket #90 rev11

Backend delta:
  seq105 UPDATE ticket #42 → rev9
  seq106 DELETE ticket #90 → rev12
  nextCursor=cursor-106

Expected after full commit:
  ticket #42 rev9
  ticket #90 tombstone rev12
  cursor=cursor-106
~~~

### Crash point injection

| Crash point | Kết quả local mong đợi |
|---|---|
| Trước BEGIN | Mọi thứ giữ rev8/rev11/c104 |
| Sau apply seq105 nhưng trước commit | Rollback toàn trang về c104 |
| Sau apply seq106 nhưng trước save cursor | Rollback toàn trang về c104 |
| Sau set cursor nhưng trước COMMIT | Rollback toàn trang về c104 |
| Ngay sau COMMIT | rev9, tombstone rev12, cursor c106 |
| Rerun cùng page sau crash/response lost | Không duplicate side effect, cursor không đi lùi |

Nếu API hỗ trợ partial-page checkpoint, đó phải là một contract khác có **cursor hợp lệ cho prefix đã apply**. Không tự nâng cursor chỉ vì vòng lặp xử lý phần đầu đã xong.

### Test độc lập cho cursor

- Cursor scoped theo account; B không dùng cursor A.
- Có event gap (seq 105, 107 thiếu 106) thì policy cần fetch/reconcile; không giả seq liên tục nếu API không cam kết.
- Duplicated event seq105 phải apply idempotent.
- Cursor opaque không được so lexical nếu server không định nghĩa ordering.
- Mạng lỗi khi lấy page 2: page 1 đã commit an toàn, page 2 retry mà không mất cursor.
- Feed có cả pending local edit và server update: không âm thầm đè draft.

## 33. Cursor hết hạn và full resync có local pending edits

Backend có thể chỉ giữ change log/tombstones hữu hạn. Nếu thiết bị offline 30 ngày, cursor c104 hết hạn:

~~~text
GET /changes?cursor=c104
→ 410 CURSOR_EXPIRED (API ví dụ)

Không nên:
  clear toàn bộ local DB
  → xóa mọi pending drafts/outbox rồi replace snapshot.

Nên:
  1. Đánh dấu cần REBASE, ngăn delta advance.
  2. Lưu bền vững local intents chưa ACK, account scope.
  3. Fetch full snapshot cùng snapshot-generation/cursor mới.
  4. Apply snapshot với transaction/temporary staging.
  5. Rebase hoặc đánh dấu conflict cho pending intents.
  6. Chỉ commit cursor mới nếu snapshot hoàn chỉnh/consistent.
  7. Tiếp tục sync theo policy, không tự resurrect tombstone.
~~~

**Không có universal algorithm cho rebase**; server có thể cung cấp snapshot-at-cursor hoặc API riêng. Test phải kiểm contract thực, đặc biệt **pending delete** và **new local create không có server ID**.

### Oracles cho expired cursor

- Local draft vẫn đọc được sau resync hoặc nằm trong conflict-recovery storage.
- Snapshot không khôi phục bản server đã delete.
- Cursor mới tương ứng snapshot hoàn chỉnh, không bỏ delta giữa lúc fetch.
- Nếu snapshot bị cắt trang giữa chừng, app chưa công bố resync hoàn tất.
- Restore không tạo duplicate outbox operations.
- User vẫn thấy thông điệp “Đang đồng bộ lại / Cần xử lý xung đột”, không báo success giả.

## 34. HTTP status và chính sách retry phải được test riêng

| Kết quả | Ý nghĩa theo contract | Hành vi test mong đợi |
|---|---|---|
| `200/201` + business receipt hợp lệ | Đã apply/ack | ACKED đúng opId/revision |
| `202 Accepted` | Có thể chỉ queued, chưa commit | Poll/reconcile, **không** tự ACKED nếu contract chỉ enqueue |
| `204 No Content` | Success HTTP nhưng receipt không có | Dựa vào contract; nếu cần proof thì re-fetch |
| `400/422` | Payload invalid, schema/business validation | FAILED_PERMANENT hoặc user correction, giữ draft |
| `401` | Session expired | Pause, refresh/re-auth, không token account khác |
| `403` | Không được phép | Block, giữ local data theo policy, không retry mù |
| `404/410` | Không thấy/xóa/cursor expired | Phân loại **theo endpoint**, không gộp tùy ý |
| `409/412` | Revision/business conflict | CONFLICT, fetch authoritative state, không retry cùng stale payload vô hạn |
| `408/429` | Timeout/rate limit | Backoff, `Retry-After` nếu có; outcome cần phân biệt |
| `500/502/503/504` | Server/proxy lỗi | Retry có giới hạn, idempotency |
| Socket timeout/reset | Không biết server đã commit chưa | UNKNOWN_OUTCOME, retry same opId |
| Client cancel/OS process death | Client không có completion evidence | Bền vững op, reconcile later |
| TLS/certificate validation failure | Transport không tin cậy | Không bypass TLS; theo policy dừng/retry có điều kiện |

**Không mọi `HTTP 200` đồng nghĩa domain success.** Payload có thể báo conflict trong body, ID có thể sai scope, hoặc server chỉ xác nhận hàng đợi. Test phải biết contract.

## 35. Clock, scheduler và retry backoff

Một test cần fake clock để điều khiển:

- Thời gian lease `IN_FLIGHT` hết hạn.
- Retry-after do backend đưa ra.
- Exponential backoff + jitter.
- Auth token expiry và session generation.
- Tombstone retention / cursor expiry fixture.
- UI “lần đồng bộ gần nhất” và stale badge.

~~~text
Policy ví dụ:
  baseDelay = 5s
  maxDelay = 120s
  backoff = min(maxDelay, baseDelay * 2^(attempt-1))
  jitter = deterministic 0..20% khi test

attempt #1 fail → earliest retry 5s
attempt #2 fail → earliest retry 10s
attempt #3 fail → earliest retry 20s
attempt #4 fail → earliest retry 40s
~~~

**Đây là policy giả định**, không phải default WorkManager/BGTaskScheduler. Với rate limit, tôn trọng `Retry-After` có thể vượt thời gian trên. Không có đảm bảo OS sẽ chạy worker đúng mốc earliest retry.

### Những assertions phải có

1. Trước mốc cho phép, coordinator không gửi lại.
2. Hết lease nhưng vẫn không có session hợp lệ → không gửi.
3. Jitter được seed trong test, không flaky.
4. Backoff không overflow, giới hạn max.
5. Sau ACKED, không còn scheduled retries cho operation.
6. Sau 409/412, không retry như transient network error.
7. Không dùng thời gian thiết bị để quyết định “B update xảy ra sau A” nếu server revision đã nói khác.

## 36. Property-based tests: thử nhiều chuỗi thay vì vài ví dụ đẹp

Ví dụ 20 sự kiện từ backend và client có thể đến theo rất nhiều thứ tự. Thay vì tự viết từng case:

1. Tạo command sequence: `Create`, `Update`, `Delete`, `Ack`, `Timeout`, `Reconnect`, `Logout`, `ApplyDelta`.
2. Sinh các chuỗi hữu hạn với seed tái lập (`seed=20261215`, số steps cố định).
3. Chạy **reference model** tuần tự có quy tắc rõ ràng.
4. Chạy system under test bằng fake transport/DB.
5. So invariants và final state sau từng bước, không chỉ cuối.
6. Nếu fail, **shrink** chuỗi để tìm trường hợp tối thiểu.
7. Lưu seed/trace/test artifact để tái hiện.

### Các thuộc tính nên thử

| Property | Diễn giải |
|---|---|
| **Idempotency** | `apply(op, apply(op, state))` có effect giống một lần với cùng idempotency key |
| **Replay safety** | Re-run cùng delta page không đổi kết quả |
| **Monotonic revision** | Revision server không giảm |
| **Cursor monotonicity** | Cursor chỉ advance qua prefix/page đã commit |
| **Isolation** | Operation của A không thay đổi projection B |
| **No lost local intent** | Pending đã local commit còn ở outbox hoặc explicit resolved/rejected |
| **No resurrection** | Tombstone cũ không bị snapshot/delta stale ghi đè |
| **Convergence** | Sau khi mọi operation hợp lệ đã settle và nhận cùng snapshot, các replica hội tụ |
| **No duplicate effect** | N requests retry cùng opId → ≤1 committed business effect |
| **Bounded retry** | Permanent errors không tạo retry vô hạn |

**Cẩn trọng với convergence:** hai người chỉnh sửa cùng một trường, chính sách manual resolution có thể để replica ở **CONFLICT**; trong trạng thái đó không thể đòi UI tự đồng nhất khi chưa có resolution. Thuộc tính phải đặt điều kiện “mọi conflict đã được giải quyết”.

## 37. Model-based testing: tìm bug ở transition hiếm

Một reference model đủ đơn giản:

~~~text
Per operation:
  status ∈ {PENDING, IN_FLIGHT, UNKNOWN_OUTCOME,
            CONFLICT, ACKED, BLOCKED_AUTH,
            FAILED_PERMANENT, CANCELLED}
  ownerScope
  immutable opId + payload
  expectedRevision
  attempts

Per aggregate:
  localBaseRevision
  localDraft?
  backendRevision
  backendValue
  tombstone?
  pendingOperations[]
~~~

Ví dụ generator:

~~~text
repeat seed-controlled 500 scenarios:
  start ticket rev8
  perform 1..20 randomly selected actions
  after each:
    assert no foreign-owner content
    assert op payload immutable for a given opId
    assert server effects unique by opId
    assert no ACK without valid receipt
    assert no "sync complete" while CONFLICT exists
  after healNetwork + resolveConflicts:
    assert backend final value matches reference model
~~~

**Không tự chọn expected value bằng cùng thuật toán đang test**, vì reference và production có thể cùng bug. Dùng một **spec model nhỏ, độc lập** hoặc tập test oracle được review. Trong property tests, giảm số bước khi thất bại để tạo một trace kiểm chứng cụ thể.

## 38. Contract test backend: idempotency và optimistic concurrency

Hai test thiết yếu nên chạy với backend staging có DB riêng (không chạy trên user data thật).

### Test A: request lặp

~~~text
Initial ticket #42 rev8, note="Kiểm tra".

POST op=op-42-note-1 expectedRev8 note="Cần đặt pin"
  → 200 receipt {rev9, opId=...}

POST lại y hệt op=op-42-note-1 expectedRev8 ...
  → same receipt hoặc documented duplicate response.

Assert:
  backend ticket rev9
  note="Cần đặt pin"
  idempotency ledger đúng 1 effect
  audit không ghi 2 business updates
~~~

HTTP status lần hai có thể là 200, 208 hoặc giá trị riêng **theo API contract**; test không ép tất cả backend phải chọn giống nhau. **Một effect** là oracle quan trọng.

### Test B: request conflict

~~~text
Initial rev8.
B sends expectedRev8 → accepted rev9.
A sends expectedRev8 → 409/412.

Assert:
  A không được apply
  server giữ rev9 của B
  response conflict cho phép fetch current state
  không có side effect của A
~~~

Thêm test **two concurrent requests** với cùng opId và với hai opIds khác nhau, vì race trong backend unique constraint không được phát hiện bằng unit fake tuần tự.

## 39. Bảo mật: offline operation không phải quyền sửa vĩnh viễn

Người dùng có thể sửa ticket khi offline, nhưng trong lúc đó backend thu hồi quyền:

~~~text
08:00 user-A có quyền sửa ticket #42.
08:01 A offline, tạo op PENDING.
08:02 admin thu hồi quyền sửa A.
08:10 A online và gửi operation.
→ Backend phải kiểm authorization HIỆN HÀNH.
→ Response 403, không commit.
~~~

Test phải kiểm:

- App giữ draft riêng tư theo policy hoặc hướng dẫn người dùng export dữ liệu hợp lệ, nhưng **không** ép server accept.
- Không retry 403 vô hạn.
- Nếu account bị deactivated, xử lý cache/keys và retention theo privacy rules.
- Không thể đổi `ownerScope` trong JSON rồi bypass server.
- Logout A/login B không được dùng session B gửi op A.
- Logs/CI không chứa raw access token, phiếu nhạy cảm, ảnh hay vị trí chính xác.

**Tính bền vững offline không được biến thành quyền truy cập quá hạn.**

## 40. UX testing: conflict phải dễ hiểu, không gây mất nội dung

Một xung đột là **kết quả nghiệp vụ có thể xử lý**, không nhất thiết là crash hoặc spinner vô hạn.

### Ví dụ copy

~~~text
"Thay đổi chưa được đồng bộ.
Phiếu đã được cập nhật trên thiết bị khác.

Phiên bản của bạn:
  Cần đặt pin

Phiên bản trên hệ thống:
  Đã thay pin

[Xem khác biệt] [Giữ bản hệ thống]
[Đề xuất ghi chú mới]
~~~

Test UX:

- Hiển thị trạng thái local pending/unknown/conflict khác nhau.
- Cả hai phiên bản có thể đọc, không nhồi một chuỗi diff khó hiểu.
- Nút "Giữ bản hệ thống" không xóa draft khi user chưa xác nhận hoặc không có đường khôi phục theo policy.
- Nếu user chọn ghi đè, cần quyền và expectedRevision mới.
- Nếu phiếu đã xóa, không có nút “Gửi lại” giả tạo như update vẫn hợp lệ.
- TalkBack/VoiceOver thông báo trạng thái rõ; không dùng màu đỏ/biểu tượng làm tín hiệu duy nhất.
- Nếu thiết bị offline, UI không ép user online ngay để tiếp tục một công việc có thể lưu local.

### Compose/SwiftUI test

Kiểm qua semantics/accessibility identifiers thay vì pixel coordinates. Mock server trả 412, assert UI có text “Thay đổi chưa được đồng bộ” và action resolution; assert **không** có thông báo “Đã lưu lên hệ thống”.

## 41. Observability: khi nào người kiểm thử thực sự biết đã ACK?

Một trace có correlation IDs (đã pseudonymize):

~~~json
{
  "operationId": "op-42-note-1",
  "aggregateId": "ticket-42",
  "accountScope": "A-test",
  "clientBuild": "2.9.0-rc2",
  "platform": "android",
  "phase": "server_result_applied",
  "serverRevision": 9,
  "eventSeq": 105,
  "attemptNumber": 2,
  "clientState": "ACKED",
  "durationMs": 830,
  "evidence": "server_receipt"
}
~~~

**Các phase phải phân biệt:**

- `local_transaction_committed`: DB local đúng.
- `sync_attempt_started`: worker đã thử gửi.
- `transport_failed`: timeout/network error, **không chắc server không commit**.
- `server_result_applied`: có receipt/verified readback.
- `operation_conflict`: có server revision mới, cần resolution.
- `delta_page_applied`: DB page + cursor đã commit.
- `ui_status_shown`: client render badge, không đồng nghĩa backend effect.

**Không log note text, raw auth token, user email, ảnh phiếu hoặc full HTTP body**. Test logs cần link đến backend request/trace ID an toàn, không đưa secret vào CI artifacts.

### Các KPI có mẫu số đúng

| Metric | Công thức | Lưu ý |
|---|---|---|
| Local durability | `operations surviving restart / committed local intents tested` | Đếm logical operations |
| Backend effect dedup | `unique business effects / unique committed opIds` | Mục tiêu bằng 1 khi eligible |
| Duplicate network rate | `extra requests / unique operations` | Có thể >0 mà vẫn an toàn |
| Sync success by deadline | `eligible ops acknowledged by deadline / eligible attempted ops` | Định nghĩa deadline và offline windows |
| Conflict rate | `ops ending CONFLICT / eligible submitted update ops` | Không mặc định conflict là lỗi |
| Conflict resolution time | `resolvedAt - conflictDetectedAt` | Phụ thuộc user behavior |
| Pending queue age | `now - oldest eligible PENDING enqueueAt` | Không đo như network latency khi offline |
| Cursor drift | `server latest seq - local applied seq` khi contract cho phép | Opaque cursor không tính số học tùy ý |
| Retry exhaustion | `ops reaching terminal retry policy / eligible attempted` | Phân biệt auth/permanent |
| Data-loss incident count | Số event mất durable user content | Zero-tolerance hard gate |

**Đừng lấy “số lần gửi thất bại” làm trực tiếp số người mất dữ liệu.** Một request timeout có thể đã commit trên server, vẫn giữ outbox an toàn.

## 42. Performance và starvation: đúng dữ liệu nhưng chờ quá lâu vẫn lỗi

Một hệ thống có thể không mất dữ liệu nhưng queue bị kẹt mãi:

| Tình huống tải | Test | Chỉ số |
|---|---|---|
| 1 thao tác | First ACK latency | Baseline |
| 500 pending ops một account | Batch pagination/rate limits | P95 queue drain, memory |
| Một op 409 ở ticket A | Worker còn xử lý ticket B? | Fairness/no starvation |
| Attachment lớn + note nhỏ | Không chặn mọi ghi chú vì ảnh | Per-aggregate dependencies |
| 429 nhiều lần | Tôn trọng Retry-After, không hammer | Request count/backoff |
| 10k tombstones trong snapshot | Memory/SQLite transaction | Peak RAM, query time |
| Đồng bộ khi app foreground | Main thread không block | UI frames/hangs/ANR |
| Kết nối liên tục nhảy online/offline | Không spawn workers vô hạn | Unique work count/leases |

**Performance thresholds phải theo sản phẩm và thiết bị**, không giả từ ví dụ. Android dùng Android Profiler/Perfetto/Room query tools, iOS dùng Instruments/Time Profiler/MetricKit; kiểm trên release-like builds.

## 43. Fault-injection: cắt ở mọi ranh giới quan trọng

Thay vì chỉ bật airplane mode một lần, inject lỗi tại các **cut points**:

~~~text
C0: trước DB local BEGIN
C1: sau ticket upsert nhưng trước outbox insert
C2: sau outbox insert nhưng trước COMMIT
C3: sau local COMMIT, trước enqueue worker
C4: sau lấy lease, trước HTTP send
C5: trong khi HTTP request đang bay
C6: server commit, trước response
C7: response nhận, trước ACKED local commit
C8: sau ACKED, trước delta fetch
C9: sau apply delta item, trước cursor commit
C10: sau cursor COMMIT, trước UI refresh
~~~

| Cut point | Điều cần chứng minh |
|---|---|
| C0–C2 | Transaction rollback; không có half-written local intent |
| C3 | Restart/recovery tìm được outbox row và schedule lại |
| C4–C5 | Lease recovery, same opId, no lost intent |
| C6 | `UNKNOWN_OUTCOME`, retry same opId, one effect |
| C7 | Retry/lookup server receipt, ACKED một lần |
| C8 | Local ack không bỏ mất delta consistency |
| C9 | Cursor rollback cùng page |
| C10 | UI nhận dữ liệu bền vững khi mở lại |

### Lỗi tài nguyên

- Disk full giữa SQLite commit.
- Database locked/busy, WAL checkpoint hoặc corruption được phát hiện.
- Memory pressure/OS process death lúc tải ảnh.
- WorkManager unique work được enqueue nhiều lần.
- iOS background task expiration/cancellation.
- Clock/timezone thay đổi, DST/locale.
- Network captive portal, TLS failure và repeated 5xx.

**Test fixture cần có quyền kiểm soát failpoint**; không giả đã kiểm C6 chỉ vì fake API trả `IOException` *trước khi* server commit.

## 44. Bộ test chạy trong CI và test trên thiết bị

Một chiến lược theo chi phí:

| Trigger | Test bắt buộc | Ghi chú |
|---|---|---|
| Mỗi PR | Pure reducer, state-machine transitions, idempotency fake, serialization | Nhanh, deterministic |
| Mỗi merge main | Room/Core Data transaction tests, contract with fake API, property seeds | Test DB behavior |
| Mỗi release candidate | Backend staging idempotency/concurrency, migration, WorkManager/BGTask orchestration | Cùng schema/API version |
| Mỗi RC trên thiết bị | Offline edit/process death/network switch/account change/permission/time shift | Android/iOS riêng |
| Trước phát hành | Security/PII/authorization, no-data-loss signoff, failure runbook | Hard gates |
| Sau canary | Sync backlog, duplicate side effects, 409 spikes, crash/hangs, auth errors | Đúng version/cohort |

Mỗi báo cáo phải gắn `testId`, `platform`, `build`, `OS`, `device`, `seed`, `backendContract`, `result`, `evidence` và **owner**. Quarantine test flaky có ticket, không loại vĩnh viễn một critical test để dashboard xanh.

**Mã kiểm thử trong bài không được coi là đã chạy.** Muốn phát hành thật, lưu test run/trace và người review cho đúng artifact.

## 45. Các tiêu chí release gate cho đồng bộ offline

Đề xuất baseline **giả định nội bộ**:

| Gate | Điều kiện PASS | Fail/thiếu bằng chứng |
|---|---|---|
| `O-ATOMIC` | 100% ca crash boundary local DB đúng; không half-write | BLOCK |
| `O-IDEMP` | 100% ca duplicate/timeout-after-commit không có double effect | BLOCK |
| `O-CONFLICT` | 100% ca 409/412 giữ server rev và local draft, đúng policy | BLOCK |
| `O-CURSOR` | 100% delta crash cut tests không skip/change cursor sai | BLOCK |
| `O-DELETE` | 100% tombstone/resync tests không resurrection | BLOCK |
| `O-AUTH` | 0 cross-account data leak/unauthorized write | BLOCK |
| `O-MIGRATE` | Pending outbox và draft sống qua required schema migrations | BLOCK |
| `O-UX` | VoiceOver/TalkBack hoàn thành conflict workflow, không thông báo success giả | BLOCK nếu critical |
| `O-RETRY` | Có bound/backoff, không retry storms hoặc infinite 401/409 | BLOCK theo impact |
| `O-SYNC-SLO` | ≥99% eligible operations ACK đúng deadline đã định, đủ mẫu | BLOCK hoặc giữ rollout theo policy |
| `O-OBS` | Server trace, outbox state và metrics theo build/account scope đủ | INSUFFICIENT_EVIDENCE nếu thiếu |

**Các ngưỡng là ví dụ, không phải yêu cầu mặc định Android/iOS hoặc Google/Apple**. Một bản có sync rate 99,9% nhưng có một trường hợp mất dữ liệu không được coi là đạt tổng vì `O-ATOMIC/O-AUTH` là hard gates.

### Cần phân biệt các kết quả

- `PASS`: bằng chứng đủ và assertions đạt.
- `BLOCK`: invariant sai hoặc case quan trọng thất bại.
- `INSUFFICIENT_EVIDENCE`: không chạy, thiếu device/DB/staging contract.
- `WARN`: vấn đề phụ chưa vượt hard gate, có owner theo dõi.
- `NOT APPLICABLE`: chỉ khi use case không tồn tại và có giải thích; không dùng thay PASS.

**Không hứa nền tảng “luôn chạy ngầm, luôn đồng bộ tức thì”**. Gate hợp lệ kiểm **khả năng phục hồi và nhất quán** khi OS trì hoãn background jobs.

## 46. Ma trận 80 ca kiểm thử offline queue và đồng bộ

Đây là **kế hoạch**, chưa có ca nào được chạy trong workspace. Mỗi ca có trạng thái ban đầu **NOT RUN**, cần gắn đúng build/platform, scenario, test data, evidence, owner, expected/actual trước khi đánh PASS. “Cả 80 ca pass” là kết luận chỉ hợp lệ nếu thật sự có test reports.

| ID | Kích hoạt lỗi/trạng thái | Kết quả bắt buộc |
|---|---|---|
| OD-01 | Offline edit một ticket | Local DB và outbox cùng commit |
| OD-02 | Lỗi insert outbox trong local transaction | Rollback ticket edit |
| OD-03 | Disk full trước DB commit | Không có half-written intent |
| OD-04 | DB locked/busy | Thông báo retryable, không báo saved giả |
| OD-05 | App bị kill sau local commit | Outbox PENDING còn qua relaunch |
| OD-06 | App bị kill trước local commit | Không còn draft nửa vời |
| OD-07 | Local opId duplicate | Không sinh row thứ hai |
| OD-08 | App UI bấm submit hai lần | Một logical operation hoặc business policy xác định |
| OD-09 | WorkManager enqueue lặp | Unique work/lease, không spawn storm |
| OD-10 | Hai workers tranh row PENDING | Một lease winner qua compare-and-set |
| OD-11 | Lease hết hạn sau worker crash | Recovery giữ original opId |
| OD-12 | Worker bị cancel lúc HTTP đang bay | Không suy server rollback |
| OD-13 | Retry trước earliest backoff | Không gửi quá sớm |
| OD-14 | Retry 429 có Retry-After | Tuân thủ mốc server |
| OD-15 | Network chuyển Wi-Fi→cellular | Giữ opId, không duplicate |
| OD-16 | Captive portal/DNS failure | Không chuyển ACKED |
| OD-17 | TLS validation error | Không bypass certificate |
| OD-18 | Timeout **trước** server commit | Pending/unknown được retry an toàn |
| OD-19 | Timeout **sau** server commit | Retry same opId, một effect |
| OD-20 | Retry same opId same body | Server trả kết quả idempotent |
| OD-21 | Same opId, payload khác | Protocol error, không ghi thêm |
| OD-22 | Same opId, hai requests đồng thời | Server unique constraint, một effect |
| OD-23 | Response ack có opId sai | Không ACK outbox row khác |
| OD-24 | HTTP 202 chỉ queued | Không báo domain committed khi chưa có proof |
| OD-25 | HTTP 204 không có receipt theo contract | Reconcile/validate trước ACK |
| OD-26 | 400/422 payload sai | Giữ draft, không retry mù |
| OD-27 | 401 token A hết hạn | Suspend/re-auth A, không token B |
| OD-28 | 403 quyền A bị thu hồi | Không server commit, không vòng retry |
| OD-29 | 409/412 stale revision | CONFLICT, giữ cả server/local values |
| OD-30 | 500/503 | Backoff, không mất intent |
| OD-31 | Request đã ACK nhưng local commit ACK thất bại | Retry/reconcile một effect |
| OD-32 | CREATE → UPDATE cùng entity | UPDATE không đi trước CREATE |
| OD-33 | CREATE → DELETE đều chưa gửi | Coalesce chỉ nếu business policy an toàn |
| OD-34 | CREATE đã gửi, outcome unknown; user DELETE | Không bỏ operations vì tưởng chưa commit |
| OD-35 | Attachment phụ thuộc ticket ID server | Không gửi trước record tồn tại |
| OD-36 | Ticket A CONFLICT, ticket B PENDING | Ticket B vẫn tiến theo fairness policy |
| OD-37 | Hai ticket độc lập chạy song song | Không làm hỏng ordering mỗi aggregate |
| OD-38 | Cùng ticket update 1 rồi update 2 | Dependency/serialization đúng |
| OD-39 | Client clock lùi 1 giờ | Không thay server revision ordering |
| OD-40 | Đổi timezone/DST/locale | Không biến event timestamp thành conflict order |
| OD-41 | Device B update rev8→9, A gửi expectedRev8 | Server không cho stale overwrite |
| OD-42 | Conflict cùng field note | Manual resolution hiển thị hai bản |
| OD-43 | User chọn server wins | Local draft xử lý có xác nhận/audit |
| OD-44 | User chọn authorized overwrite | New opId và expectedRev mới |
| OD-45 | Hai fields độc lập | Field-level merge chỉ đúng contract |
| OD-46 | Hai fields phụ thuộc | Không merge ngây thơ gây invalid state |
| OD-47 | Server DELETE rev10, A update rev8 | Không resurrection |
| OD-48 | Tombstone seq mới hơn stale update | Tombstone giữ ưu tiên hợp lệ |
| OD-49 | Duplicate tombstone event | No extra delete side effect |
| OD-50 | Full resync sau tombstone GC | Bản xóa không tự tái xuất hiện |
| OD-51 | Cursor c104 nhận page seq105–106 | Apply page + cursor atomic |
| OD-52 | Crash sau item đầu trước commit | Rollback toàn page/cursor |
| OD-53 | Crash sau cursor write trước commit | Không advance cursor |
| OD-54 | Crash ngay sau page COMMIT | State và cursor đều bền vững |
| OD-55 | Delta page duplicated | Idempotent re-apply |
| OD-56 | Delta events out of order | Không ghi đè revision mới |
| OD-57 | Delta gap theo contract liên tục | Không skip event |
| OD-58 | Opaque cursor string khác lexical order | Không parse/sort tùy ý |
| OD-59 | Cursor expired 410 | Rebase/full resync, giữ pending |
| OD-60 | Full snapshot đang tải bị cắt trang | Không đánh dấu hoàn tất |
| OD-61 | Pending local delete khi full resync | Không resurrect server copy cũ |
| OD-62 | Account A cursor dùng dưới B | Từ chối/scope-isolated |
| OD-63 | Logout A, worker A response tới dưới B | Không render/write A vào B |
| OD-64 | Permission A bị thu hồi offline | Backend 403, không bypass |
| OD-65 | Backend returns 403 deep link B→ticket A | Không leak cached A data |
| OD-66 | PII/token trong sync logs | Security test fail và redact |
| OD-67 | Room in-memory transaction test | Không claim process durability |
| OD-68 | Persisted Room DB qua process death | Pending op sống và resume |
| OD-69 | Room migration với outbox UNKNOWN | Không đổi opId/payload/owner |
| OD-70 | iOS Core Data save lỗi | Rollback entity và outbox |
| OD-71 | iOS background context crossing queues | Không dùng NSManagedObject sai thread |
| OD-72 | Swift actor reentrancy cạnh tranh | Guard lease, không duplicate effect |
| OD-73 | BGTaskScheduler không chạy đúng phút | Data vẫn pending/recover được |
| OD-74 | Android WorkManager bị Doze trì hoãn | Không nói “đã đồng bộ” khi chưa ack |
| OD-75 | Android/iOS conflict UI TalkBack/VoiceOver | Đọc rõ local/server versions |
| OD-76 | Crash sau server commit trước local ACK | Recovery idempotent |
| OD-77 | 500 pending operations | Backpressure, bounded memory/latency |
| OD-78 | 10.000 tombstones/change events | Không OOM/main-thread hang |
| OD-79 | CI test chạy trên RC khác release artifact | Evidence invalid/NOT EVALUATED |
| OD-80 | Không có backend/device evidence | Không được tự báo PASS |

### Áp dụng ma trận theo platform

- Android-specific `OD-67–69`, `OD-74` chạy trên Android; iOS-specific `OD-70–73` chạy trên iOS. Còn lại là behavior/contract chung có thể có hai test implementations.
- `NOT APPLICABLE` chỉ khi một platform/app không sử dụng thành phần đó, có lý do rõ; **không** tính N/A là PASS.
- Ưu tiên hard gates: `OD-01/02/05/19/22/29/47/51/52/59/63/64/65/68/70/76`.
- Dữ liệu test cần có sample accounts/tenants và cleanup; không dùng phiếu thật của khách hàng.
- `OD-79/80` là **kiểm tra độ tin cậy của bằng chứng**, không phải một thao tác người dùng.

## 47. Bài thực hành: hai thiết bị và một bản sao offline lâu ngày

### 47.1. Phạm vi và giả định

**Một tình huống liên tục** để người học tính kết quả, không có operations hoặc server events ẩn. Tất cả dữ kiện **giả định**, không là dữ liệu production. Giờ theo **Asia/Ho_Chi_Minh (UTC+7)**, trừ khi ghi ngày khác.

**Backend:**
- Tenant `tenant-demo`, app account `user-A` có quyền đọc/sửa ticket #42 và #90.
- App account `user-B` **không** có quyền đọc hai ticket trên, backend trả 403.
- Global event `seq` được server cấp tuần tự **trong scope** của `user-A`; `revision` lại tăng **riêng từng ticket**.
- Mỗi `opId` lưu idempotency ledger bền vững; retry same `opId + payload + expectedRevision` trả kết quả ban đầu **không commit lại**.
- 409/412 vì revision cũ **không commit**. Manual resolution tạo một **opId mới**.
- Delta page apply vào DB và cursor trong cùng transaction; crash trước COMMIT rollback cả hai.
- Ticket #90 `DELETE` tạo tombstone; stale updates/snapshot không hồi sinh.
- Khi cursor của thiết bị quá cũ và server đã GC tombstone, server trả `410 CURSOR_EXPIRED` rồi yêu cầu full resync/snapshot consistent.
- Server chỉ có các commits và seq ghi trong timeline, không tự thay revision lúc user bấm nút.
- **HTTP request count** được tính cho **mutating operations**; GET delta/snapshot, login, 403 reads và ACK UI không nằm trong số này.
- Khi đổi account, client giữ DB offline A được mã hóa/cô lập; login B không đọc được. Login A lại bằng auth hợp lệ có thể mở lại bản A.

**Trạng thái ban đầu (08:00, 15/12/2026):**

| Thành phần | Ticket #42 | Ticket #90 | Cursor |
|---|---|---|---|
| Backend | rev8, note “Kiểm tra” | rev11, status ACTIVE | Latest seq104 |
| Android D (user-A) | rev8 | rev11 | c104 |
| iPhone I (user-A) | rev8 | rev11 | c104 |
| Android C (user-A, lâu không đồng bộ) | rev8 | rev11 | c104 |

Bản C **không có local pending edits/outbox** trong tình huống này. Android D và iPhone I đều dùng **cùng app account A** nên có thể sửa cùng phiếu; đây là xung đột *multi-device cùng người dùng*, không phải truy cập trái tài khoản.

### 47.2. Các opIds cố định

| Op | Thiết bị | Ticket | Hành động và expected revision | Kết quả dự kiến |
|---|---|---|---|---|
| `op-I-42-1` | iPhone I | #42 | Note “Đã thay pin”, rev8 | Accepted rev9 seq105 |
| `op-D-42-1` | Android D | #42 | Note “Cần đặt pin”, rev8 | 412, giữ conflict draft |
| `op-D-90-1` | Android D | #90 | Tag “Kiểm tra lại”, rev11 | Accepted rev12 seq106 |
| `op-D-42-resolve-2` | Android D | #42 | Note “Cần đặt pin; đã đối chiếu thay pin”, rev9 | Accepted rev10 seq107, response drop lần đầu |
| `op-I-90-del-1` | iPhone I | #90 | DELETE, rev12 | Accepted tombstone rev13 seq108 |
| `op-I-42-2` | iPhone I | #42 | Note “Ghi chú từ iPhone offline”, rev9 | 412, user chọn server wins |

**Không tái sử dụng `op-D-42-1` để gửi nội dung resolution mới.** Nó là intent bị conflict; op mới có ID khác, expectedRevision mới.

### 47.3. Quy tắc giải quyết conflict

- #42 có **manual resolution**: A phải xem hai phiên bản, tạo update mới trên revision server hiện tại hoặc chọn giữ bản server.
- #90 **delete wins**: khi backend đã xóa, update cũ không làm phiếu xuất hiện lại.
- Người dùng chủ động chọn **server wins** ở cuối tình huống iPhone, tức bỏ bản nháp conflict **sau xác nhận**; server không có operation mới từ quyết định đó.
- Client D áp delta seq105–108 khi bản local #42 đã biết rev10: event rev9 **không** được ghi đè rev10; event rev10 không nhân đôi.
- Response từ session A đến sau khi D login B không được ghi dữ liệu A vào màn hình B.

## 48. Timeline T0–T20 của bài thực hành

| Mốc | Giờ / ngày | Sự kiện và bằng chứng |
|---|---|---|
| T0 | 15/12 08:00 | Backend và D/I/C đều ở trạng thái ban đầu rev8 (#42), rev11 (#90), cursor c104. |
| T1 | 08:02 | Android D mất mạng. User-A sửa note #42 thành “Cần đặt pin”; transaction local ghi draft + outbox `op-D-42-1` **PENDING** expectedRev8. |
| T2 | 08:03 | Android D bị OS kill **sau local COMMIT**. App relaunch khi còn offline: draft và `op-D-42-1` vẫn tồn tại, opId không đổi. |
| T3 | 08:05 | iPhone I online gửi `op-I-42-1` expectedRev8; backend **commit #42 rev9, seq105** note “Đã thay pin”. I nhận ACK, biết rev9; cursor I có thể theo API đồng bộ riêng, trong fixture coi đã apply seq105 → c105. |
| T4 | 08:06 | Android D (vẫn offline) thêm tag cho #90: outbox `op-D-90-1` expectedRev11, PENDING. Không liên quan conflict của #42. |
| T5 | 08:07 | D online, gửi `op-D-42-1` expectedRev8 → server **412**, không có effect; D giữ local draft và trạng thái **CONFLICT**, server #42 vẫn rev9. |
| T6 | 08:08 | D vẫn xử lý ticket #90 độc lập: gửi `op-D-90-1` expectedRev11 → backend commit **#90 rev12, seq106**, D nhận ACK. |
| T7 | 08:10 | User-A trên D xem conflict #42 và chủ động tạo `op-D-42-resolve-2` expectedRev9, note “Cần đặt pin; đã đối chiếu thay pin”. Backend commit **#42 rev10, seq107**, nhưng response đầu tiên bị mất → D ghi **UNKNOWN_OUTCOME**. |
| T8 | 08:11 | D retry **cùng** `op-D-42-resolve-2` và body; backend trả lại ACK rev10/seq107 từ ledger, **không commit lần hai**. D ghi ACKED, local #42 rev10. |
| T9 | 08:12 | iPhone I chỉ refresh **ticket #90** và đọc rev12, rồi gửi `op-I-90-del-1` expectedRev12. Backend commit **tombstone #90 rev13, seq108**. I nhận ACK. I **chưa** nhận rev10 của #42, vẫn giữ local #42 rev9. |
| T10 | 08:13 | D fetch page seq105–108 từ cursor c104. Trong transaction, apply thử các items nhưng **crash trước COMMIT**. Cả delta page và cursor rollback; D vẫn c104, #90 local rev12 còn ACTIVE. #42 local rev10 từ ACK T8 vẫn bền vững. |
| T11 | 08:14 | D fetch lại cùng page, apply và **COMMIT atomic**; cursor thành **c108**, #42 giữ rev10 với note resolution, #90 tombstone rev13. |
| T12 | 08:15 | Một duplicate/stale event seq106 UPDATE #90 rev12 đến sau seq108 DELETE rev13; D loại, #90 vẫn tombstone rev13. |
| T13 | 08:16 | Android D user-A logout, user-B login. Một duplicate ACK `op-D-42-resolve-2` của session A đến muộn; app B không render dữ liệu A. |
| T14 | 08:17 | User-B trên D mở deep link ticket #42 → backend **403**; không hiện cached title/note A. |
| T15 | 08:18 | iPhone I (đang user-A, local #42 rev9) offline rồi lưu `op-I-42-2` expectedRev9 với note “Ghi chú từ iPhone offline”, local pending. |
| T16 | 08:19 | I online, gửi `op-I-42-2` expectedRev9 → backend trả **412** vì current #42 rev10, không commit; I giữ draft CONFLICT. |
| T17 | 08:20 | User-A trên I xem hai phiên bản, **chủ động chọn server wins** và xác nhận bỏ local draft `op-I-42-2`; I revalidate #42 rev10, apply delta hợp lệ đến c108 và không phát mutating request mới. |
| T18 | 08:21 | Android D user-B logout, user-A login lại; app mở lại dữ liệu cô lập đúng owner: #42 rev10, #90 tombstone rev13, cursor c108. |
| T19 | 14/01/2027 10:00 | Android C online lại sau **30 ngày** không đồng bộ, vẫn c104, #42 rev8, #90 rev11. Backend đã hết retention delta/tombstone event cho c104 và trả **410 CURSOR_EXPIRED**; C **không có pending ops**. |
| T20 | 14/01/2027 10:10 | C full resync từ snapshot nhất quán: #42 rev10, #90 **không có trong tập active**, cursor snapshot mới `snapshot-20270114`; không tái tạo #90 từ cache rev11. Backend không phát thêm mutating events. |

### Ghi chú để không tự suy thêm

- **T5 và T16** là hai conflict của **hai opIds khác nhau** và **không tạo server event seq**.
- **T7 và T8** là **hai HTTP attempts cho một op**; chỉ T7 tạo seq107.
- **T10 crash trước DB COMMIT** không hủy ACKED #42 ở T8; nó chỉ rollback transaction apply delta của T10.
- Ở T9 iPhone có rev12 của **ticket #90** sau refresh nhưng không đồng nghĩa đã nhận rev10 của **ticket #42**.
- Ở T13 late ACK từ user A không chứng minh người dùng B có quyền xem dữ liệu A.
- T19–T20 cursor mới là **opaque snapshot token**; không cộng số học `c108 + 1` và không bịa các events 109–200.
- Không có tác vụ offline chưa ACK trên C; nếu có, quy trình rebase phải bảo toàn riêng nhưng **không tự thêm dữ kiện này vào bài tập**.
- Android C resync là **GET/full snapshot**, không phải một mutating business operation.

## 49. Câu hỏi thực hành

Hãy giải trước khi mở đáp án. Tách **server commit**, **HTTP attempt**, **local commit**, **ACK**, **conflict** và **delta cursor**. Chỉ dùng dữ kiện mục 47–48.

### A. Phân tích trạng thái

1. T0, revision của #42/#90 và cursor trên D/I/C là gì? Vì sao không so rev trực tiếp với global `seq`?
2. T1, những rows nào trên Android **phải được ghi cùng transaction**?
3. T2 sau OS kill, trạng thái local nào còn? Có hứa worker chạy ngay không?
4. T3, `op-I-42-1` tạo revision và event sequence nào?
5. T4, operation #90 có thể tiến khi #42 pending/conflict không? Điều kiện?
6. T5, tại sao `op-D-42-1` nhận 412? Backend note #42 có đổi không?
7. T5, vì sao không sửa expectedRev=9 trên **cùng opId** rồi retry?
8. T6, #90 lên revision/seq nào?
9. T7, vì sao `UNKNOWN_OUTCOME` không phải “server chắc chắn thất bại”?
10. T8, retry an toàn có dùng opId mới không? Tác dụng server có tăng lần hai?
11. T9, iPhone lấy rev12 của #90 từ đâu? Điều đó có chứng minh đã nhận rev10 của #42 không?
12. T10, cursor D và trạng thái #90 local sau crash **trước COMMIT**?
13. T10, #42 rev10 đã ACK từ T8 có quay về rev8 không? Vì sao?
14. T11, trạng thái #42/#90 và cursor D sau commit delta page?
15. T12, stale update seq106 có hồi sinh #90 không?
16. T13–T14, B có quyền đọc dữ liệu A không? Ai kiểm quyền?
17. T15, I tạo `op-I-42-2` dựa revision nào? Vì sao?
18. T16, backend và local I phải giữ trạng thái gì?
19. T17, user chọn server wins có thêm server mutation không?
20. T18, user-A login lại D có thể dùng cursor hay access token B không?

### B. Các phép đếm chính xác

21. Đếm tất cả **mutating HTTP attempts** T0–T20, phân bổ theo opId (không đếm GET/403).
22. Có bao nhiêu **unique opIds đã gửi**, bao nhiêu **unique effects đã commit**?
23. Có bao nhiêu conflicts 412? Chúng có làm server tăng revision/seq không?
24. Backend cấp các seq105–108 ở mốc nào? Tổng số delta events?
25. #42 và #90 tăng bao nhiêu revision từ ban đầu đến T20?
26. Khoảng T1 08:02 đến T5 08:07; T7 08:10 đến T8 08:11?
27. T19 10:00 đến T20 10:10 mất bao lâu? T0 15/12/2026 08:00 đến T19 14/01/2027 10:00 có đúng 30×24 giờ không?

### C. Thiết kế test và phán đoán

28. Chọn **ít nhất 15** ca OD-xx: atomic rollback, duplicate-after-commit, conflict, tombstone, cursor, account isolation, Room persisted DB, Core Data/actor và retry/rate limit.
29. Viết oracle “server commit rồi response mất”: ba server assertions, hai local/outbox assertions và một UI assertion.
30. Viết oracle “crash giữa apply delta” cho **trước COMMIT** và **sau COMMIT**.
31. Nếu chỉ có fake server JUnit PASS, chưa test backend idempotency thật, `O-IDEMP` có PASS không?
32. Callback 401 của user-A tới sau user-B login; có thể dùng token B gửi op A không?
33. Làm sao kiểm một queue bị kẹt nhưng dữ liệu vẫn bền vững?
34. Sửa câu sai: “HTTP 200 nghĩa là đồng bộ xong và xóa outbox ngay”.
35. Sửa câu sai: “WorkManager/BGTask không chạy đúng giờ nghĩa là app đã mất dữ liệu”.
36. Vì sao Room in-memory test không chứng minh outbox sống qua app uninstall?
37. User A muốn chủ động ghi đè note B sau conflict: cần quyền, expectedRevision và opId ra sao?
38. Phân biệt `CONFLICT`, `FAILED_PERMANENT` và `UNKNOWN_OUTCOME` trong UX.
39. Nếu full resync xảy ra khi còn pending local draft, vì sao không clear toàn bộ DB?
40. RC đã PASS `O-ATOMIC/O-DELETE` nhưng có một cross-account leak xác nhận; Go hay No-Go?

### Bài cần nộp

- **Timeline T0–T20**: device, app account, opId, expectedRev, HTTP outcome, local outbox, server revision/seq, cursor và UI status.
- **Operation ledger**: mỗi opId → attempts, server committed?, final status.
- Bảng cuối cho D/I/C và backend: #42, #90, cursor, account isolation, pending/conflicts.
- Hai test oracles câu 29–30, nhấn mạnh không duplicate effect và không advance cursor trước DB commit.
- Danh sách ít nhất 15 ca OD-xx, ghi **NOT RUN** nếu chưa thực thi; đây không phải report QA production.

## 50. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự giải timeline và tính các phép đếm</summary>

### 50.1. Trạng thái và nguyên nhân

**1.** T0, server và D/I/C có #42 rev8, #90 rev11, cursor c104. Revision tăng theo entity; `seq` tăng trong change feed, không thể cộng/trừ giữa hai thước đo.

**2.** T1, local #42 note “Cần đặt pin” và outbox `op-D-42-1` (PENDING, account A, expectedRev8) phải được commit cùng transaction.

**3.** T2, ticket draft + outbox row tồn tại qua process death. Không được hứa WorkManager/BGTask chạy ngay khi relaunch, đặc biệt lúc offline.

**4.** T3, backend commit #42 rev9 note “Đã thay pin”, seq105, iPhone I nhận ACK và cursor c105 sau delta theo fixture.

**5.** T4, #90 là aggregate độc lập, nên có thể tiến sau khi mạng trở lại ngay cả khi #42 conflict; vẫn phải kiểm account/ordering/dependencies.

**6.** T5 expectedRev8 đã cũ so với server rev9 → 412; backend không ghi note của D, local draft còn CONFLICT.

**7.** `opId` gắn một intent/payload/precondition bất biến. Đổi expectedRev trên cùng key vi phạm idempotency contract và có thể làm ghi đè mà user chưa đồng ý. Resolution là op mới.

**8.** T6 #90 rev12, tag “Kiểm tra lại”, seq106; operation D-90 ACKED.

**9.** T7 server đã commit #42 rev10/seq107 nhưng response mất. Client không có proof nên trạng thái UNKNOWN; không tự hủy operation.

**10.** T8 retry **cùng** `op-D-42-resolve-2`, expectedRev9 và payload. Server ledger trả receipt rev10; không có effect thứ hai.

**11.** T9 I fetch riêng ticket #90 trước delete, biết rev12. Không có bằng chứng I đã lấy update #42 rev10, nên I vẫn giữ #42 rev9.

**12.** T10 crash trước delta COMMIT nên D giữ **cursor c104**, #90 local ACTIVE rev12, chưa tombstone rev13; backend đã xóa nhưng D chưa commit delta.

**13.** Không. #42 rev10/ACKED đã được local commit ở T8 (transaction khác). Crash T10 chỉ rollback phần delta page/cursor đang apply.

**14.** T11 D có #42 rev10 note resolution, #90 tombstone rev13, cursor c108. Server events cũ không được đè revision mới.

**15.** Không. Event seq106/#90 rev12 cũ hơn tombstone rev13; no resurrection.

**16.** User-B không được xem dữ liệu A. Backend trả 403; client phải cô lập cache và chặn late callback theo account/session generation.

**17.** I chưa nhận #42 rev10 nên offline edit dựa local #42 rev9 ở T15. Server kiểm precondition khi gửi lên.

**18.** T16 backend #42 rev10 không thay đổi, 412 và không tạo event; I giữ local draft CONFLICT để user xử lý.

**19.** Không có mutating request mới ở T17: user xác nhận bỏ local conflict, revalidate server #42 rev10 và apply delta đến c108.

**20.** A phải login bằng phiên A hợp lệ, chỉ dùng data/cursor scope A; không dùng access token/cursor của B.

### 50.2. Phép đếm HTTP attempts và business effects

| Operation | Mutating attempts | Effect server | Trạng thái cuối |
|---|---:|---|---|
| `op-I-42-1` | 1 (T3) | #42 rev9 / seq105 | ACKED |
| `op-D-42-1` | 1 (T5) | **Không**, 412 | CONFLICT đã xử lý bằng op mới |
| `op-D-90-1` | 1 (T6) | #90 rev12 / seq106 | ACKED |
| `op-D-42-resolve-2` | **2** (T7/T8) | #42 rev10 / seq107 **một lần** | UNKNOWN → ACKED |
| `op-I-90-del-1` | 1 (T9) | #90 tombstone rev13 / seq108 | ACKED |
| `op-I-42-2` | 1 (T16) | **Không**, 412 | CONFLICT → server wins |
| **Tổng** | **7** | **4** | **6 logical opIds** |

**21–22.** Bảy mutating HTTP requests, sáu unique opIds và bốn unique committed effects; không đếm GET delta/snapshot/403 read.

**23.** Hai conflicts 412 (D-42-1 và I-42-2), không có revision/seq mới.

**24.** seq105 tại T3, seq106 tại T6, seq107 tại T7, seq108 tại T9: **bốn** delta events. T8 retry không sinh seq109.

**25.** #42 rev8→9→10 = **2 lần tăng**; #90 rev11→12→13 = **2 lần tăng** (rev13 là tombstone).

**26.** 08:02 đến 08:07 = **5 phút**. 08:10 đến 08:11 = **1 phút**.

**27.** 10:00 đến 10:10 = **10 phút**. T0 15/12 08:00 đến T19 14/01 10:00 = **30 ngày 2 giờ**, không phải đúng 30 ngày × 24 giờ.

### 50.3. Test oracle và quyết định

**28.** Chọn ví dụ: OD-01, OD-02, OD-05, OD-10, OD-14, OD-19, OD-22, OD-29, OD-41, OD-47, OD-51, OD-52, OD-59, OD-63, OD-68, OD-70, OD-72. Có **17 ca gợi ý**, tất cả **NOT RUN** khi chưa thực thi.

**29.** Server: ticket #42 tăng revision **một lần**; ledger/audit ghi **một effect**; note cuối đúng. Local: giữ same opId+body ở UNKNOWN rồi ACKED, local revision/note khớp server sau reconcile. UI: chỉ hiển thị “Đã đồng bộ” sau receipt, không khi response unknown.

**30.** Crash trước COMMIT: rollback cả page/cursor, retry từ cũ. Crash sau COMMIT: mọi rows và cursor mới đều persisted; re-apply cùng page idempotent.

**31.** `O-IDEMP=INSUFFICIENT_EVIDENCE`, vì fake test không chứng minh backend real idempotency/unique ledger/concurrent requests.

**32.** Không. Dùng token B cho op A sẽ vi phạm ownership; phải re-auth đúng user A, backend vẫn kiểm quyền.

**33.** Đo queue age, lease owner/expiry, retry attempts/backoff, 409 stuck per aggregate, scheduler constraints, actual connectivity, 429 rate-limit và queue drain P95; xác nhận DB outbox vẫn bền vững.

**34.** “HTTP success chỉ có nghĩa theo contract của endpoint. ACK/xóa outbox an toàn khi đã xác minh opId/receipt hoặc fetch authoritative result và commit local state.”

**35.** “OS có thể trì hoãn background tasks. Bảo vệ draft/outbox persisted và thử lại khi có cơ hội; chỉ kết luận mất dữ liệu nếu có bằng chứng intent đã mất.”

**36.** DB in-memory không sống qua process death. Uninstall thường xóa app sandbox; **pending local-only data chưa sync không được hứa khôi phục sau gỡ cài đặt**. Muốn phục hồi cần thiết kế backup/server sync riêng. Test persisted DB trên cùng installation và migration.

**37.** Cần xác nhận của user, backend authorization, đọc revision mới, tạo **opId mới** với expectedRevision mới; không sửa intent cũ.

**38.** `CONFLICT`: hai phiên bản cần xử lý; `FAILED_PERMANENT`: payload/permission không hợp lệ theo contract, sửa/hỗ trợ; `UNKNOWN_OUTCOME`: có thể server đã commit, kiểm/retry same opId.

**39.** Pending intent có thể là bản dữ liệu duy nhất chưa server ack. Clear DB sẽ mất draft; preserve outbox, full snapshot consistent, rebase hoặc đánh dấu conflict.

**40.** **NO-GO**: `O-AUTH` cross-account leak là hard blocker bất kể atomic/delete tests PASS. Sửa và chạy lại security/regression trước phát hành.

### 50.4. Trạng thái cuối

| Nơi | Ticket #42 | Ticket #90 | Cursor | Tình trạng |
|---|---|---|---|---|
| Backend | rev10, “Cần đặt pin; đã đối chiếu thay pin” | Tombstone rev13, không active | Global seq108 | 4 effects, 2 rejected conflicts |
| Android D / user-A | rev10, đúng note | Tombstone rev13 | c108 | D-42-resolve-2 và D-90-1 ACKED; D-42-1 đã được xử lý bằng op mới |
| iPhone I / user-A | rev10, đúng note | Tombstone rev13 | c108 | I-42-2 conflict được user bỏ sau xác nhận |
| Android C / user-A | rev10 từ full snapshot | #90 không còn trong active set | `snapshot-20270114` | Không có pending |
| Android D / user-B | Không quyền đọc | Không quyền đọc | Cursor B riêng (không có số liệu) | Không lộ dữ liệu A |

**Không tạo thêm mutation ở T17/T20**, không tự tăng revision vì full resync và không suy các server events sau seq108.

</details>

## 51. Bổ sung test logic: bất biến không phụ thuộc UI

### Kotlin: kiểm tra state transition hợp lệ

~~~kotlin
enum class SyncStatus {
    PENDING,
    IN_FLIGHT,
    UNKNOWN_OUTCOME,
    CONFLICT,
    ACKED,
    BLOCKED_AUTH,
    FAILED_PERMANENT,
    CANCELLED
}

fun canTransition(
    from: SyncStatus,
    to: SyncStatus
): Boolean = when (from) {
    SyncStatus.PENDING ->
        to == SyncStatus.IN_FLIGHT ||
        to == SyncStatus.CANCELLED
    SyncStatus.IN_FLIGHT ->
        to == SyncStatus.ACKED ||
        to == SyncStatus.UNKNOWN_OUTCOME ||
        to == SyncStatus.CONFLICT ||
        to == SyncStatus.BLOCKED_AUTH ||
        to == SyncStatus.FAILED_PERMANENT
    SyncStatus.UNKNOWN_OUTCOME ->
        to == SyncStatus.IN_FLIGHT
    SyncStatus.CONFLICT ->
        to == SyncStatus.PENDING  // Chỉ qua resolution được ủy quyền.
    SyncStatus.BLOCKED_AUTH ->
        to == SyncStatus.PENDING  // Chỉ re-auth cùng owner.
    SyncStatus.ACKED,
    SyncStatus.FAILED_PERMANENT,
    SyncStatus.CANCELLED -> false
}
~~~

**Quan trọng:** Đây là **cấu trúc kiểm transition minh họa**, không phải permission engine. Trong production, trạng thái `CONFLICT → PENDING` phải gắn **operation mới**, không sửa payload/opId cũ; `BLOCKED_AUTH → PENDING` phải xác thực lại cùng account. Các transition không hợp lệ cần được reject và log an toàn.

### JUnit: âm tính và dương tính

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SyncStateTransitionTest {
    @Test
    fun ackRequiresInFlightResult() {
        assertFalse(
            canTransition(
                SyncStatus.PENDING,
                SyncStatus.ACKED
            )
        )
        assertTrue(
            canTransition(
                SyncStatus.IN_FLIGHT,
                SyncStatus.ACKED
            )
        )
    }

    @Test
    fun conflictDoesNotRetryAsUnknown() {
        assertFalse(
            canTransition(
                SyncStatus.CONFLICT,
                SyncStatus.IN_FLIGHT
            )
        )
        assertTrue(
            canTransition(
                SyncStatus.UNKNOWN_OUTCOME,
                SyncStatus.IN_FLIGHT
            )
        )
    }

    @Test
    fun acknowledgedCannotGoBackToPending() {
        assertFalse(
            canTransition(
                SyncStatus.ACKED,
                SyncStatus.PENDING
            )
        )
    }
}
~~~

**Lưu ý thực hành:** code state machine cần bảo vệ tính **bất biến của operation payload và identity** bên ngoài hàm `canTransition`. Một Boolean cho phép transition không làm được database atomicity.

### Kotlin: reducer nhận delta với tombstone

~~~kotlin
data class RemoteTicketState(
    val revision: Long,
    val deleted: Boolean,
    val note: String?
)

fun mergeRemoteIfNewer(
    local: RemoteTicketState?,
    incoming: RemoteTicketState
): RemoteTicketState {
    if (local != null &&
        incoming.revision <= local.revision
    ) {
        return local
    }
    return incoming
}
~~~

Test mẫu:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class TombstoneMergeTest {
    @Test
    fun staleUpdateCannotResurrectDelete() {
        val current = RemoteTicketState(
            revision = 13,
            deleted = true,
            note = null
        )
        val stale = RemoteTicketState(
            revision = 12,
            deleted = false,
            note = "Cũ"
        )

        assertEquals(
            current,
            mergeRemoteIfNewer(current, stale)
        )
    }
}
~~~

Hàm này chỉ dùng **server revision** của cùng một record và cùng account scope, chưa bảo vệ pending local operations/merge policy/permission. Không đưa một record của account B hoặc khác ticket vào hàm mà không kiểm identity.

### Swift: test logic dữ liệu từ revision

~~~swift
import XCTest

struct ServerTicket: Equatable {
    let id: String
    let revision: Int
    let isDeleted: Bool
}

func shouldApplyRemote(
    local: ServerTicket,
    remote: ServerTicket
) -> Bool {
    local.id == remote.id &&
    remote.revision > local.revision
}

final class VersionMergeTests: XCTestCase {
    func testDeletedTicketRejectsOlderUpdate() {
        let local = ServerTicket(
            id: "90", revision: 13, isDeleted: true
        )
        let old = ServerTicket(
            id: "90", revision: 12, isDeleted: false
        )
        XCTAssertFalse(
            shouldApplyRemote(local: local, remote: old)
        )
    }

    func testNewerDeleteCanApply() {
        let local = ServerTicket(
            id: "90", revision: 12, isDeleted: false
        )
        let delete = ServerTicket(
            id: "90", revision: 13, isDeleted: true
        )
        XCTAssertTrue(
            shouldApplyRemote(local: local, remote: delete)
        )
    }
}
~~~

**Các đoạn Kotlin/Swift trên chưa được chạy**. Khi tích hợp, bổ sung test thật ở DAO/SQLite/Core Data và backend service, vì một pure function không chứng minh durability hoặc legal authorization.

## 52. Phản mẫu dễ tạo lỗi đồng bộ

| Phản mẫu | Hậu quả | Cách sửa/test |
|---|---|---|
| Gửi HTTP trước khi local DB commit | Server đổi nhưng client mất intent khi crash | Commit entity+outbox rồi schedule |
| Lưu entity và outbox trong hai transactions | Half-written state | One atomic transaction |
| Dùng RAM queue duy nhất | Mất thao tác sau process death | Persistent outbox |
| Mỗi retry tạo opId mới | Double business effect | Immutable idempotency key |
| Coi timeout nghĩa server chưa commit | Retry có side effects trùng | UNKNOWN_OUTCOME + idempotent retry |
| Chỉ giữ opId client, server không dedupe | Không có exactly-once effect | Backend atomic ledger |
| Dùng `orderId`/timestamp thay ID operation | Collisions/clock skew | Stable per-intent ID |
| ACK vì nhận HTTP 202 | Có thể mới queued | Reconcile domain receipt |
| ACK bất kỳ 200 response | Có thể sai opId/business status | Verify receipt/identity |
| Xóa row outbox ngay khi bắt đầu gửi | Không còn đường recovery | Retain until verified ACK |
| Xóa draft khi 409 | User mất sửa offline | CONFLICT with local preservation |
| Retry stale 412 vô hạn | Hammer server, overwrite danger | Manual/policy resolution |
| Đổi `expectedRev` trên opId cũ | Vi phạm idempotency contract | New resolution operation |
| Client time newest-wins | Device clocks lệch | Server rev/domain merge |
| Hai workers cùng lấy PENDING | Duplicate requests/lease races | Atomic CAS + server dedupe |
| WorkManager chạy nên coi đã sync | Worker có thể fail/retry | Backend receipt + DB ACK |
| BGTaskScheduler chạy đúng giờ theo giả định | OS trì hoãn | Persist + opportunistic sync |
| `actor` tự đảm bảo single network flight qua `await` | Reentrancy | Lease/operation guard |
| `NSManagedObject` đi qua actors/queues | Data race/concurrency violation | DTO/objectID + context.perform |
| Room in-memory test được gọi disk durability PASS | Không sống qua process death | Persisted DB test |
| Ghi cursor trước event rows | Mất event vĩnh viễn khi crash | Atomic page apply+cursor |
| Retry page delta nhưng upsert duplicate sai | Reapplied double side effects | Idempotent merge |
| Sort opaque cursor theo chuỗi | Có thể đi lùi/sai thứ tự | Treat cursor as server-defined token |
| Full resync xóa luôn pending outbox | Mất dữ liệu offline chưa gửi | Preserve/rebase |
| Tombstone GC không chặn stale replica | Deleted item hồi sinh | Cursor expiry/full snapshot |
| Coi 404 và 410 tương đương mọi endpoint | Chẩn đoán sai | Contract-specific handling |
| User A logout, token B gửi op A | Cross-account corruption/leak | Scope + generation + server auth |
| Log full HTTP payload/PII | Rò dữ liệu | Redacted correlation IDs |
| Chỉ assert spinner biến mất | Không biết server outcome | State + history + negative assertions |
| Test fake backend là bằng chứng backend thật | Idempotency chưa có thật | Contract/integration staging |
| Không có lỗi trong 10 test = release an toàn | Coverage thiếu | Matrix/chaos/device gates |
| Dùng force-stop làm OS kill duy nhất | Background restrictions khác | Test cả process death/force-stop |
| Disk full bị nuốt và UI báo đã lưu | Mất intent | Error handling + rollback |
| Rate-limit response gây tight retry loop | Hao pin, backend DoS | Retry-After/backoff/jitter |
| Conflicts không hiện trên UI | User tin đã sync | Accessible conflict status |

**Đặc biệt:** lỗi dữ liệu, authorization hoặc resurrect sau delete là vấn đề **data integrity/security**, không nên xem như một flaky test có thể bỏ qua trước release.

## 53. Checklist trước khi phát hành và khi kiểm incident

### Local storage và data correctness

- [ ] Đúng `accountScope`, `aggregateId`, `opId`, `expectedRevision`, schema payload.
- [ ] Entity+outbox ghi trong **cùng transaction**; lỗi insert/disk rollback hoàn toàn.
- [ ] Op payload/ID bất biến khi retry, status transitions hợp lệ.
- [ ] In-flight lease có expiry/recovery; race với workers được kiểm.
- [ ] ACK/xóa outbox chỉ sau server proof hoặc reconciliation.
- [ ] Full delta page áp cùng cursor trong transaction; crash cut tests PASS.
- [ ] Stale event không đè revision mới, tombstone không resurrect.
- [ ] Cursor expired/full resync **giữ pending local intent** và snapshot consistency.
- [ ] DB migrations giữ opId/payload/owner và không dùng destructive migration sai.
- [ ] Persistent DB test qua process death/relaunch, không chỉ in-memory.

### Conflict/retry/backend

- [ ] Backend idempotency ledger có unique constraint và contract rõ.
- [ ] Test concurrent requests same opId + different opIds trên backend thực.
- [ ] Timeout-before-commit và timeout-after-commit phân biệt trong harness.
- [ ] Retry cùng key không tạo double effects, response body nhất quán.
- [ ] `409/412` không retry mù; manual/field merge/domain policy có test.
- [ ] `401/403` xử lý account/auth đúng; không dùng token phiên khác.
- [ ] `429` tuân Retry-After và backoff; không có tight loops.
- [ ] `5xx`/socket reset giữ durable unknown state, có bound retry.
- [ ] CREATE/UPDATE/DELETE/attachment dependencies đúng.
- [ ] Khi một aggregate conflict, aggregate khác tiến theo fairness policy.
- [ ] Server event seq và per-ticket revision không bị lẫn.
- [ ] Tombstone GC có stale-replica/cursor expiry safeguards.

### Android

- [ ] Room DAO indexes/transaction isolation phù hợp và được test.
- [ ] WorkManager WorkerFactory/DI cấu hình thực, không copy skeleton thiếu constructor.
- [ ] Unique work/lease/scheduling/network constraints được thử.
- [ ] Process death, Activity recreation/Doze/force-stop được tách test.
- [ ] Test migration giữ pending outbox/tombstone và thuộc đúng account.
- [ ] Không làm blocking IO/DB trên main thread; performance tests low RAM.
- [ ] Compose conflict UI có semantics TalkBack và action dễ hiểu.
- [ ] Background task trì hoãn không khiến UI báo sync success giả.

### iOS

- [ ] Core Data/SwiftData/SQLite transactions đúng và rollback khi save fail.
- [ ] Unique constraint opId và conflict merge policy được kiểm.
- [ ] `NSManagedObjectContext.perform`/actor ownership đúng concurrency.
- [ ] App suspended/terminated/BGTask expiry không làm mất outbox.
- [ ] URLSession cancellation không được coi là server rollback.
- [ ] XCTest pure reducers + persisted Core Data tests + device E2E có evidence.
- [ ] SwiftUI/UIKit conflict UI accessible bằng VoiceOver.
- [ ] Không hứa nền chạy chính xác theo đồng hồ hoặc có mạng liên tục.

### Bảo mật, quan sát và QA

- [ ] Account A→B switch không rò dữ liệu/cursor/token/outbox.
- [ ] Backend authorization luôn kiểm hiện hành dù operation tạo offline.
- [ ] Không log raw tokens, ticket note, ảnh/PII vào test reports/analytics.
- [ ] Traces phân biệt local commit, attempt, provider reply, backend receipt, ACK, delta commit.
- [ ] Các test OD-xx có build/OS/device/seed/backend contract/evidence.
- [ ] Chạy đủ failpoints C0–C10 và ghi expected/actual.
- [ ] Hard gates data loss, duplicate effects, cursor loss, unauthorized access PASS.
- [ ] Không có NOT RUN ở critical gate; thiếu evidence là **INSUFFICIENT_EVIDENCE**.
- [ ] Có cách bật lại kết nối, retry/reconcile, support workflow khi conflict không giải quyết được.
- [ ] Release/incident owner có runbook để quan sát queue age, leases, stuck conflicts và rollback/hotfix.

## 54. Tài liệu chính thức và nguồn tham khảo

**Ghi chú:** Các API/SDK có thể được thay đổi theo phiên bản. Ví dụ Kotlin/Swift trong bài là **mẫu giảng dạy, chưa biên dịch/chạy** trong repository được giao. Khi tích hợp cần đối chiếu Gradle/Room/WorkManager/Kotlin/Coroutines, phiên bản Xcode/iOS, deployment target và backend contract thực tế.

### Android, Kotlin, Room và WorkManager

- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): DAO, entities, database, migrations.
- [Android Developers — `RoomDatabase.withTransaction`](https://developer.android.com/reference/kotlin/androidx/room/package-summary#withTransaction(androidx.room.RoomDatabase,kotlin.coroutines.SuspendFunction0)): transaction atomically trong suspend code.
- [Android Developers — Room migration testing](https://developer.android.com/training/data-storage/room/migrating-db-versions): schema versions và MigrationTestHelper.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work, constraints/retry.
- [Android Developers — Test workers](https://developer.android.com/develop/background-work/background-tasks/testing/persistent): WorkManager testing, test driver/worker builder.
- [Android Developers — Test apps](https://developer.android.com/training/testing): local/instrumented tests và dependencies.
- [Android Developers — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, virtual time, controlled dispatchers.
- [Kotlin coroutines — `kotlinx.coroutines.test`](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): deterministic time/fake scheduler.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): repositories, state holders và single source of truth.
- [Android Developers — Background work restrictions](https://developer.android.com/develop/background-work/background-tasks): lựa chọn API, limits theo OS.

### Apple, Swift concurrency và dữ liệu iOS

- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): persistence, managed objects và context.
- [Apple Developer — Using Core Data in the background](https://developer.apple.com/documentation/coredata/using-core-data-in-the-background): background contexts, queue confinement.
- [Apple Developer — NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext): `perform`, `save`, `rollback`.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata): model container, model context và concurrency.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): asynchronous tests, expectations và assertions.
- [Apple Developer — Testing and debugging asynchronous code](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations): async test patterns.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): URL loading/error/cancellation.
- [Apple Developer — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler): iOS background scheduling, expiration.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): memory, CPU, energy và database tracing.

### Protocol, database correctness và bảo mật

- [SQLite — Atomic Commit in SQLite](https://www.sqlite.org/atomiccommit.html): transaction/durability/rollback.
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html): WAL, readers/writers và crash considerations.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): 409 Conflict, 412 Precondition Failed, conditional requests.
- [HTTP Conditional Requests — RFC 9110 §13](https://www.rfc-editor.org/rfc/rfc9110#section-13): `If-Match`, validators, ETags.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): storage, authentication, network và privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): kỹ thuật kiểm thử mobile.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): background study về consistency, transactions, replication và concurrency.

### Cần rà lại trước lần triển khai thật

1. **API contract:** exactly semantics của opId/idempotency, 409/412/202, cursor expiry và snapshot-at-cursor.
2. **Account security:** tenant isolation, dữ liệu draft sau logout, backend permission changes.
3. **Transactional DB:** rollback/WAL/migration trên loại persistence đang dùng.
4. **OS scheduling:** Android WorkManager và iOS BGTaskScheduler không có SLA chạy ngay.
5. **Test evidence:** fake backend, backend integration, DB persisted và real-device E2E là các lớp khác nhau.
6. **Release thresholds:** các ngưỡng ở mục 45 chỉ là ví dụ, không có tính bắt buộc từ Android/iOS.

## 55. Kết luận

**Kiểm thử hàng đợi offline và giải quyết xung đột không phải chỉ kiểm mạng mất rồi có lại.** Điều phải chứng minh là một thao tác đã được người dùng lưu có thể **tồn tại bền vững, được xử lý theo đúng quyền, không nhân đôi tác dụng và không ghi đè hoặc hồi sinh dữ liệu sai** ngay cả khi app, mạng và máy chủ không trả lời theo thứ tự dự kiến.

Mười nguyên tắc cần nhớ:

1. **Local write và outbox là một transaction**; rollback khi có lỗi.
2. **Retry cùng opId** sau timeout; backend idempotency ledger bảo đảm một business effect.
3. **UNKNOWN_OUTCOME khác FAILED**; response mất không chứng minh server chưa commit.
4. **Optimistic revision/If-Match bảo vệ dữ liệu mới**; 409/412 cần resolution policy, không retry mù.
5. **Tombstone/delete có version**; stale delta/snapshot không hồi sinh bản ghi.
6. **Data page và sync cursor commit atomic**; cursor expired cần snapshot/rebase bảo vệ drafts.
7. **Thứ tự theo aggregate/dependency**, không tin tuyệt đối đồng hồ client.
8. **Logout và quyền bị thu hồi là bài test bảo mật**; không dùng token account B cho operations A.
9. **Room/WorkManager và Core Data/Swift concurrency cần test đúng biên của mình**; fake server không thay backend, in-memory DB không thay persisted process-death.
10. **Các oracle phải có state/history/negative assertions** và được chạy với fault injection, tests trên thiết bị, build và backend contract cụ thể.

Trong tình huống thực hành, sáu logical operations dẫn đến **bảy HTTP attempts nhưng chỉ bốn server effects**, hai conflicts được giữ và giải quyết rõ ràng; delta cursor được rollback đúng trước commit, tombstone ngăn resurrection và account B không xem được dữ liệu A. Đó là cách kiểm thử biến một lời hứa **“offline-first”** thành những bất biến có thể quan sát, tái hiện và kiểm toán.

Khi nhóm phát triển áp cùng một bộ test oracle cho Android và iOS — với cách triển khai native khác nhau — họ có cơ sở để phát hành ứng dụng **không làm mất thao tác đang chờ, không cấp quyền sai, không nhân đôi kết quả và vẫn hội tụ về trạng thái được backend xác nhận**.
