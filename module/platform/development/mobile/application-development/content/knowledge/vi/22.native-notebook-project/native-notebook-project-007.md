# Đối chiếu lịch sử đồng bộ và số bản ghi sau lỗi mạng trên hai ứng dụng native

Một ứng dụng **Sổ tay** chạy riêng trên Android và iOS có thể hiển thị cùng một tài khoản nhưng không nhất thiết thấy cùng số ghi chú ở mọi thời điểm. Nhân viên ghi chú khi mất mạng, điện thoại đột ngột chuyển từ Wi-Fi sang mạng di động, hoặc server đã tạo ghi chú nhưng phản hồi chưa tới thiết bị. Nếu ứng dụng chỉ dựa vào thông báo “đồng bộ thành công” của một worker hay đếm tất cả hàng trong database, rất dễ kết luận sai: ghi chú bị nhân đôi, bản đã xóa vẫn được tính, hoặc thay đổi chưa được server nhận lại được hiển thị như đã đồng bộ.

Bài thuộc chương **Sổ tay trên Android và iOS** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, nơi người học thiết kế, kiểm thử và phát hành ứng dụng native bằng SDK Android/iOS, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, rồi đánh giá khi nào giải pháp đa nền tảng phù hợp. Trọng tâm là **đo đạc, giải thích và đối soát kết quả sau lỗi mạng** của hai ứng dụng native, không chỉ viết API đồng bộ.

**Định nghĩa quan trọng:** một lượt WorkManager/BGTask kết thúc, một HTTP response thành công, một hàng được insert vào Room/SwiftData và một thay đổi được server commit là **bốn sự kiện khác nhau**. Cần bằng chứng có thể đối chiếu bằng **ID ghi chú ổn định, ID thao tác, revision, server cursor, ACK và trạng thái local**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa rõ **số ghi chú đang hoạt động trên server**, **số bản local đang hiển thị**, **số bản chưa đồng bộ**, **số tombstone** và **số operation trong outbox**, tránh so những đại lượng khác nhau.
2. Dựng cùng một bộ dữ liệu và thao tác trên Android native và iOS native để có **baseline, expected và actual** sau mỗi lần ngắt mạng.
3. Gắn mỗi thao tác create/update/delete với **client-generated note ID**, **operation ID/idempotency key**, **account scope**, **base revision** và trạng thái ACK.
4. Phân biệt **mất ACK sau khi server commit** với **request chưa bao giờ tới server** và với **409/412 do xung đột phiên bản**.
5. Dùng lịch sử sự kiện server, thay đổi có cursor và outbox local để **đối chiếu số bản ghi**, không tự tin rằng retry được chạy đúng một lần.
6. Cài đặt repository/hàm đếm và bộ xử lý ACK có điều kiện bằng Room/Kotlin, cùng mô hình tương đương bằng Swift/iOS.
7. Trình bày báo cáo chênh lệch khi hai thiết bị chưa cùng cursor, khi có tombstone, bản nháp chưa sync, lỗi quyền và xung đột chỉnh sửa.
8. Tạo bài kiểm thử lặp được qua airplane mode, timeout, server fault injection, app background, process death và account switching, không hứa thời gian chạy nền cố định.

## 2. Tình huống xuyên suốt và dữ kiện cố định

Hai ứng dụng native dùng chung API thử nghiệm với **một tài khoản kiểm thử A**, hai thiết bị được nhận diện bằng ID opaque:

- **Android**: ứng dụng viết bằng Kotlin, Jetpack Compose, Room, Retrofit/OkHttp và WorkManager.
- **iOS**: ứng dụng viết bằng Swift, SwiftUI, một kho local bền vững (SwiftData/Core Data hoặc SQLite theo dự án) và URLSession; tác vụ nền sử dụng cơ chế iOS phù hợp, không coi BGTaskScheduler là cron.
- **Backend**: giữ ghi chú theo `noteId`, revision theo từng ghi chú, log thay đổi và cursor theo phạm vi tài khoản. Backend kiểm tra authorization, optimistic concurrency và idempotency cho mỗi operation.

Đây là **fixture học tập tự xác định**, không phải kết quả đã chạy hay một API chuẩn bắt buộc. Để có bài toán kiểm chứng được, ta chọn ID người dùng tạo **ổn định trước khi kết nối mạng**; server không tự tạo ID khác cho cùng một ý định rồi khiến client không thể phát hiện bản trùng.

### 2.1. Trạng thái ban đầu

Tại thời điểm `T0`:

- Backend có **12 ghi chú đang hoạt động**, ID `N-001` đến `N-012`; không có ghi chú đã xóa trong tập này.
- Hai ứng dụng đã tải đủ dữ liệu và nhận cùng **server cursor `c100`**.
- Mỗi ghi chú có revision ban đầu `r1` theo từng note.
- Android hiển thị 12 ghi chú; iOS hiển thị 12 ghi chú; outbox của cả hai rỗng.
- `N-002` có nội dung “Kiểm tra hộp điện”; `N-003` và `N-004` còn hoạt động.
- Cả hai thiết bị được xác thực hợp lệ, có quyền create/update/delete trong **tình huống thử**.

### 2.2. Thao tác khi hai thiết bị mất mạng

| Thiết bị | Operation ID | Loại | Đối tượng | Ý định | Tác động tới số active khi được chấp nhận |
|---|---|---|---|---|---:|
| Android | `op-a-create-13` | CREATE | `A-013` | Thêm ghi chú “Bơm số 1” | +1 |
| Android | `op-a-create-14` | CREATE | `A-014` | Thêm “Bơm số 2”; sẽ thử mất ACK | +1 |
| Android | `op-a-create-15` | CREATE | `A-015` | Thêm “Bơm số 3” | +1 |
| Android | `op-a-update-02` | UPDATE | `N-002` | Đổi nội dung thành “Kiểm tra hộp điện A” dựa trên r1 | 0 |
| Android | `op-a-delete-03` | DELETE | `N-003` | Xóa ghi chú dựa trên r1 | −1 |
| iOS | `op-i-create-16` | CREATE | `I-016` | Thêm ghi chú “Tủ điện 1” | +1 |
| iOS | `op-i-create-17` | CREATE | `I-017` | Thêm ghi chú “Tủ điện 2” | +1 |
| iOS | `op-i-update-02` | UPDATE | `N-002` | Đổi nội dung thành “Kiểm tra hộp điện iOS” dựa trên r1 | 0 |
| iOS | `op-i-delete-04` | DELETE | `N-004` | Xóa ghi chú dựa trên r1 | −1 |

**Hai UPDATE cùng `N-002` được cố ý đặt vào bài** để chứng minh khác biệt giữa **số lượng ghi chú** và **nội dung hợp nhất**. Hai bản sửa này sẽ xung đột khi một bên được server chấp nhận trước. Xung đột không làm tăng số active, nhưng khiến một operation **chưa được ACK**.

### 2.3. Kết quả cục bộ ngay sau khi lưu offline

| Nơi quan sát | Baseline | Tạo thêm local | Xóa local | **Active hiển thị** | Operation chờ |
|---|---:|---:|---:|---:|---:|
| Android, chưa sync | 12 | +3 | −1 (N-003) | **14** | **5** |
| iOS, chưa sync | 12 | +2 | −1 (N-004) | **13** | **4** |
| Server, chưa nhận operation | 12 | +0 | −0 | **12** | Không có outbox client |

Điều này **không phải lỗi dữ liệu**. Android 14, iOS 13 và server 12 cùng đúng trong các **góc nhìn khác nhau** khi offline. Chỉ so “Android có 14, iOS có 13” rồi kết luận một ứng dụng sai là **không đúng tiêu chí đối soát**.

### 2.4. Kết quả cuối cùng mong đợi

Giả sử backend nhận các operation **create/delete độc lập**, chấp nhận UPDATE N-002 của Android trước, sau đó từ chối UPDATE N-002 của iOS do stale revision. Khi hai ứng dụng tải đầy đủ change feed và áp dụng tombstone:

\[
\text{Server active} = 12 + 3 + 2 - 1 - 1 = \boxed{15\ \text{ghi chú}}
\]

- Android cuối cùng hiển thị **15** ghi chú active sau khi nhận thêm I-016, I-017 và tombstone N-004.
- iOS cuối cùng hiển thị **15** ghi chú active sau khi nhận A-013, A-014, A-015 và tombstone N-003.
- Android có **5 operation được backend chấp nhận**; iOS có **3 operation được backend chấp nhận** và **1 UPDATE N-002 ở trạng thái cần giải quyết xung đột**.
- Backend có **8 operation độc lập đã chấp nhận**; **1 operation chưa chấp nhận**. Cả hai app chỉ được báo toàn bộ thao tác “đã đồng bộ” sau khi giải quyết tiếp UPDATE bị chặn và nhận ACK mới.
- Hành động update không thay đổi tổng số bản ghi; việc iOS có conflict N-002 không được che khuất bởi việc **count** đã khớp 15.

Không cộng các ID tombstone vào active count. Nếu bảng dữ liệu vật lý vẫn giữ `N-003` và `N-004` với cờ deleted, số **row** có thể lớn hơn 15: đó là **cách lưu trữ**, không phải số ghi chú đang hiển thị.

## 3. Cần chốt nghĩa của “số bản ghi” trước khi so sánh

Một câu hỏi “Có bao nhiêu ghi chú?” có thể có ít nhất sáu đáp án nếu không khai báo query:

| Tên metric | Định nghĩa | Có tính tombstone? | Có tính ghi chú chưa ACK? |
|---|---|---|---|
| `serverActiveCount` | Ghi chú active mà backend trả cho account/tenant và filter cụ thể | Không | Không |
| `localVisibleCount` | Ghi chú app đang hiển thị theo filter/account hiện tại | Không | **Có**, nếu bản nháp local có hiệu lực hiển thị |
| `localRowCount` | Tổng row thật của một hoặc nhiều bảng local | Tùy schema | Tùy schema |
| `pendingCreateCount` | CREATE operation chưa được server ACK/đối soát | Không phải active server | **Có** |
| `pendingDeleteCount` | DELETE operation local, chưa ACK | Không tự thay server active | **Có** |
| `unsyncedOperationCount` | Số *operation* còn pending/conflict/ACK unknown | Có thể chứa UPDATE và DELETE | Có |
| `conflictCount` | Số operation/record đang cần review theo hợp đồng | Không trực tiếp | Có |
| `serverChangeEventCount` | Số sự kiện thay đổi trong server log theo cursor/range | Có delete và update | Không tương đương số ghi chú |

### 3.1. Ba phép đếm không đồng nhất

**Không dùng:** `SELECT COUNT(*) FROM notes` nếu bảng giữ tombstone, có nhiều tài khoản hoặc có nhiều phiên bản/snapshot cùng note ID.

**Định nghĩa local visible cho kịch bản:**

```sql
SELECT COUNT(*)
FROM notes
WHERE account_scope = :currentScope
  AND deleted = 0;
```

**Định nghĩa pending operations:**

```sql
SELECT COUNT(*)
FROM sync_operations
WHERE account_scope = :currentScope
  AND state IN ('pending', 'sending', 'ack_unknown',
                'conflict', 'retryable');
```

Các query trên là **schema minh họa**, và cần điều kiện tenant, notebook, quyền hiển thị, archived/hidden/pinned, filter tìm kiếm tùy app. Một ứng dụng ẩn ghi chú archived nhưng backend `serverActiveCount` tính cả archived thì chênh lệch là **do định nghĩa query**, không phải lỗi sync.

### 3.2. Phải so cùng snapshot và cùng scope

Trước khi so Android với iOS, ghi:

1. Account/tenant và quyền đọc hiện hành có giống nhau không?
2. Có cùng notebook/category, filter archived, search query, deleted status và pagination không?
3. Cả hai đã nhận change feed tới **cùng server cursor** chưa?
4. Có pending CREATE/DELETE local làm khác visible count không?
5. Có cùng phiên bản schema và quy tắc mapping deleted/tombstone không?
6. Có server update xảy ra **sau** lần count đầu tiên không?

Nếu một app ở `c107` còn app kia ở `c108`, chưa được kết luận data drift. **Cursor chỉ đại diện cho tiến độ đồng bộ khi nó được server định nghĩa và áp dụng đúng**; không tự suy từ số chữ trong chuỗi `c107`.

## 4. Bốn bất biến để phát hiện lỗi thật

| Mã | Bất biến | Vì sao |
|---|---|---|
| **INV-01 — identity** | Mỗi `noteId` trong account scope tương ứng đúng một thực thể logic | Tránh duplicate khi CREATE retry |
| **INV-02 — operation** | Mỗi `operationId` đại diện một ý định bất biến; retry cùng ý định giữ ID/payload theo contract | Backend idempotency có thể loại trùng |
| **INV-03 — ACK** | Chỉ đánh dấu một operation synced khi có ACK/reconciliation khớp đúng operation và revision | Không nhầm HTTP timeout/worker success |
| **INV-04 — cursor** | Chỉ advance local cursor sau khi trang thay đổi tương ứng đã được apply thành công trong local transaction | Không bỏ sót thay đổi nếu app crash |
| **INV-05 — deletion** | Tombstone được xử lý trước khi tính active count, không tự tạo lại từ snapshot cũ | Tránh “hồi sinh” ghi chú đã xóa |
| **INV-06 — ownership** | Worker/callback của account/session cũ không ghi local store của account mới | Tránh rò dữ liệu A→B |
| **INV-07 — count** | Khi cùng scope, cùng server snapshot/cursor, không có pending local làm thay đổi tập active, query active của hai app phải cùng kết quả | Có thước đo E2E cụ thể |
| **INV-08 — conflict** | Khớp count không chứng minh mọi field/revision đều khớp; conflict vẫn cần báo | Tránh false success |
| **INV-09 — pagination** | Mỗi change page áp dụng một lần về hiệu ứng, cursor và rows nhất quán qua crash | Không mất/trùng do retry pull |
| **INV-10 — server authority** | Backend xác minh quyền, precondition và idempotency; client không quyết định server đã commit chỉ bằng local UI | Đúng semantics nhiều thiết bị |

### 4.1. Chứng minh bằng tập ID, không chỉ bằng COUNT

Với fixture trên, tập ghi chú server active cuối:

```text
Initial:       N-001 ... N-012              (12)
Android added: A-013, A-014, A-015         (+3)
iOS added:     I-016, I-017                (+2)
Deleted:       N-003, N-004                (-2)
Expected:      N-001,N-002,N-005..N-012,
               A-013,A-014,A-015,I-016,I-017 (15)
```

Hai tập có thể cùng `COUNT=15` nhưng **không cùng phần tử**: một app thiếu A-015 nhưng có N-003 đã xóa, vẫn hiển thị 15. Vì vậy đối soát cần:

- So **tập note IDs** nếu môi trường kiểm thử có quyền lấy danh sách.
- So **revision hoặc content digest theo ID** sau khi giải quyết conflict.
- So **tombstone/deleted flags**.
- So **operation history** và **cursor**.

Không chỉ so một tổng để kết luận “đã đồng bộ đúng”.

## 5. Mô hình dữ liệu tối thiểu để đối soát được

### 5.1. Record và sự kiện

```text
Note {
  accountScope       // opaque, phân vùng nhiều tài khoản
  noteId             // ID ổn định, sinh trước khi offline create
  title, body
  deleted            // tombstone hoặc trạng thái xóa
  localRevision      // phiên bản local do repository quản lý
  serverRevision     // phiên bản backend đã ACK gần nhất
  syncState          // local/pending/sending/ack_unknown/conflict/synced
}

SyncOperation {
  operationId        // immutable idempotency key
  accountScope
  sessionGeneration
  noteId
  type               // CREATE / UPDATE / DELETE
  payloadRef         // nội dung ý định, immutable hoặc versioned
  baseServerRevision // cần cho UPDATE/DELETE
  localRevision
  state
  attemptCount
}

ServerChange {
  changeId           // ID event duy nhất
  serverCursor       // vị trí do server cấp
  noteId
  serverRevision
  kind               // UPSERT / DELETE
  payloadOrTombstone
}
```

Không lưu token vào operation log hoặc WorkManager InputData. `noteId` và `operationId` có thể là UUID thực tế; `A-013` và `I-016` chỉ để người học nhìn bảng dễ dàng. Server có thể dùng ID mới nếu **cung cấp mapping ổn định** từ client ID sang server ID, được lưu bền vững và dùng cho retry; mô hình bài chọn ID chung để giảm độ phức tạp.

### 5.2. Idempotency contract

**Cùng `operationId` + cùng account/endpoint/semantics + cùng payload**:

- Nếu operation chưa được xử lý, backend thực thi một lần về **hiệu ứng nghiệp vụ**, rồi lưu kết quả theo policy.
- Nếu đã commit và client gửi lại sau timeout, backend trả **kết quả cũ hoặc trạng thái reconciled** đủ để client biết lần ghi trước thành công.
- Nếu cùng ID bị dùng cho payload khác, backend phải **từ chối** hoặc xử lý theo hợp đồng lỗi, không âm thầm coi là operation mới.
- Thời gian giữ kết quả idempotency (retention window) phải đủ cho thiết bị offline theo cam kết sản phẩm, hoặc có endpoint tra cứu kết quả operation khi key đã hết hạn.

Một client không thể tự đảm bảo exactly-once qua HTTP chỉ bằng “không retry”. Đúng hướng là **at-least-once attempt với hiệu ứng idempotent** và reconciliation.

### 5.3. Tombstone thay vì xóa không dấu

Nếu xóa `N-003` trên server rồi lập tức quên ID/revision, một thiết bị offline có snapshot cũ có thể upload lại note như thể chưa từng xóa. Change feed nên biểu diễn xóa bằng **tombstone** hoặc sự kiện delete có revision/cursor, và server có deletion semantics rõ.

Ví dụ event:

```json
{
  "changeId": "evt-204",
  "cursor": "c204",
  "noteId": "N-003",
  "revision": 2,
  "kind": "DELETE",
  "deleted": true
}
```

**Không tính event này là “một ghi chú active mới”**. Khi áp vào local DB, note N-003 được đánh dấu deleted/tombstone hoặc loại khỏi active projection theo policy, nhưng đồng thời giữ metadata đủ để nhận ra ID này đã bị xóa và không tự phục hồi.

## 6. Timeline chi tiết: mạng lỗi ở CREATE A-014

Fixture cố ý ngắt kết nối **sau khi backend đã commit nhưng trước khi Android nhận ACK**:

| Thời điểm | Trạng thái | Android biết gì? | Backend biết gì? |
|---|---|---|---|
| `T0` | Hai app nhận 12 active, cursor c100 | 12 notes, outbox 0 | 12 active |
| `T1` | Android lưu offline 5 operations | Hiển thị 14; pending 5 | Vẫn 12 |
| `T2` | iOS lưu offline 4 operations | iOS hiển thị 13; pending 4 | Vẫn 12 |
| `T3` | Android gửi CREATE A-013 | Nhận ACK, mark op tương ứng | 13 active |
| `T4` | Android gửi CREATE A-014, server commit rồi ACK bị mất | `ACK_UNKNOWN`; **không tạo CREATE mới** | 14 active; đã lưu op-a-create-14 |
| `T5` | Android retry **cùng op-a-create-14** | Nhận kết quả idempotent; mark ACK | Vẫn **14**, không 15 |
| `T6` | Android CREATE A-015 | Nhận ACK | 15 active |
| `T7` | Android DELETE N-003 và UPDATE N-002 | 5 ops Android được ACK | 14 active; N-003 deleted, N-002 r2 |
| `T8` | iOS CREATE I-016, I-017 | 2 create được ACK | 16 active |
| `T9` | iOS DELETE N-004 | Delete được ACK | **15 active** |
| `T10` | iOS UPDATE N-002 dựa trên r1 | Precondition stale; local iOS vẫn giữ bản sửa | N-002 đã r2; **count vẫn 15** |
| `T11` | Hai app pull toàn bộ change feed được phép và apply tombstone | Mỗi app **15 active**; iOS còn 1 conflict | **15 active**, 8 ops accepted |

Timeline chỉ là **kịch bản kiểm thử có thứ tự được cố định**, không phải thứ tự tự nhiên bắt buộc của WorkManager và iOS BGTaskScheduler. Trong E2E test thực, cần dùng backend test driver/fault injection để kiểm soát đúng thứ tự và chụp số liệu sau mỗi bước; nếu scheduler thực chạy khác thứ tự, dùng event log để giải thích.

### 6.1. Phép tính kiểm tra từng bước

```text
Server active ban đầu:                    12
Sau A-013:                               13
Sau A-014 (ACK mất):                      14
Sau retry cùng op-a-create-14:            14  (KHÔNG tạo bản thứ hai)
Sau A-015:                               15
Sau DELETE N-003:                         14
Sau UPDATE N-002:                         14  (không đổi count)
Sau I-016 và I-017:                       16
Sau DELETE N-004:                         15
Sau UPDATE N-002 của iOS bị conflict:     15  (không được ACK)
```

**Bằng chứng quan trọng:** ngay sau `T4`, **Android chưa biết A-014 đã được server commit**, mặc dù server active đã tăng lên 14. Vì vậy log UI hợp lệ là “Chưa xác nhận kết quả upload” hoặc “Đang chờ kiểm tra lại”, không phải “Đã đồng bộ” và cũng **không** tự tạo một A-014 mới.

### 6.2. Hai kiểu lỗi mạng dễ bị nhầm

| Tình huống | Server có thể đã commit? | Client được kết luận gì? | Hành động |
|---|---|---|---|
| DNS fail trước khi kết nối | Thông thường chưa gửi request tới server đích, nhưng vẫn phân loại theo kết nối thực | Chưa có ACK | Giữ operation, retry theo policy |
| Timeout khi chờ response | **Có thể đã commit** | Không biết chắc | Query status/retry cùng operation ID |
| TCP reset sau khi gửi body | **Có thể đã commit** | Không biết chắc | Reconcile bằng idempotency |
| HTTP 2xx đúng contract + body/ID hợp lệ | Có thể xác nhận kết quả được backend báo | Được ACK khi response khớp operation | Transaction update local |
| HTTP 409/412 | Có thể là conflict; tùy API và operation/replay logic | Không tự đoán ACK | Đọc machine-readable error, fetch/reconcile |
| HTTP 401/403 | Auth/permission không hợp lệ | Không được gửi tiếp như cũ | Chặn, reauth/quyền đúng account |
| Process bị kill trước khi lưu ACK local | Có thể đã commit | Local vẫn pending | Outbox bền vững, retry/reconcile cùng ID |

**Một HTTP response 200 không đủ nếu sai `noteId`, `operationId`, account hoặc revision.** ACK cần được đối chiếu với operation đã gửi và kết quả nghiệp vụ.

## 7. Hợp đồng API để đối chiếu được lịch sử đồng bộ

### 7.1. Một operation idempotent

Ví dụ Android gửi A-014 qua API của **môi trường test do nhóm kiểm soát**:

```http
POST /v1/notes
Authorization: Bearer <test-token>
Content-Type: application/json
Idempotency-Key: op-a-create-14

{
  "noteId": "A-014",
  "title": "Bơm số 2",
  "body": "Kiểm tra hiện trường",
  "clientOperationId": "op-a-create-14"
}
```

Response khi server xử lý thành công:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "operationId": "op-a-create-14",
  "noteId": "A-014",
  "outcome": "accepted",
  "serverRevision": 1,
  "serverChangeCursor": "c102"
}
```

`c102` ở đây là **cursor minh họa** cho một response, không phải khẳng định c101/c102 luôn ứng với thứ tự gửi nếu backend có sự kiện khác. Khi client retry cùng operation ID sau ACK bị mất, backend có thể trả lại kết quả tương đương với mã thành công theo hợp đồng đã công bố (không nhất thiết luôn là HTTP 201). Client phải kiểm tra `operationId`/`noteId` và `outcome`, không phụ thuộc duy nhất vào HTTP status.

### 7.2. Dòng lịch sử do server cấp

Để đối chiếu giữa Android/iOS, API nên có **change feed** hoặc audit/reconciliation endpoint theo tenant/notebook. Một dạng contract:

```http
GET /v1/notes/changes?cursor=c100&limit=100
Authorization: Bearer <test-token>
```

Response ví dụ rút gọn:

```json
{
  "fromCursor": "c100",
  "nextCursor": "c103",
  "hasMore": true,
  "changes": [
    {
      "changeId": "evt-101",
      "kind": "UPSERT",
      "noteId": "A-013",
      "revision": 1,
      "cursor": "c101",
      "title": "Bơm số 1"
    },
    {
      "changeId": "evt-102",
      "kind": "UPSERT",
      "noteId": "A-014",
      "revision": 1,
      "cursor": "c102",
      "title": "Bơm số 2"
    },
    {
      "changeId": "evt-103",
      "kind": "UPSERT",
      "noteId": "A-015",
      "revision": 1,
      "cursor": "c103",
      "title": "Bơm số 3"
    }
  ]
}
```

**Không ghép danh sách change events thành danh sách ghi chú cuối:** UPDATE có thể tạo thêm event nhưng không thêm note active; DELETE cũng tạo event nhưng làm giảm active. Client dùng `UPSERT` theo noteId + revision và `DELETE` theo noteId + tombstone để xây **projection** active. Khi truy vấn chỉ trang đầu, `hasMore=true` nghĩa là chưa thể so count cuối.

### 7.3. Cursor là opaque; phải xử lý atomically

Quy tắc quan trọng:

1. Gọi change feed với **cursor đã commit bền vững** của account.
2. Nhận một trang gồm changes + nextCursor.
3. Trong **một local database transaction**, áp từng change idempotent và lưu nextCursor.
4. Nếu transaction fail, giữ cursor cũ để kéo lại trang sau.
5. Chỉ nói “đã nhận toàn bộ thay đổi tới cursor X” khi tất cả trang cần thiết đã được áp dụng; `hasMore=true` nghĩa là phải tải tiếp.
6. Nếu backend trả cursor hết hạn/compacted log, thực hiện **full reconciliation** theo contract của server; không tự nối một cursor bất kỳ hoặc chọn MAX(updatedAt) từ đồng hồ client.

Cursor phải có phạm vi account/filter/notebook cụ thể; một cursor của A không được dùng cho B. Trong production, backend cần thiết kế snapshot/ordering để client không bỏ sót thay đổi khi có ghi đồng thời trong lúc phân trang. Nếu pagination contract không bảo đảm tính nhất quán, một lần tải trang sau có thể bỏ/trùng sự kiện.

### 7.4. Query snapshot và xác minh count

Một endpoint chẩn đoán hoặc snapshot cho tập hiện hành có thể trả:

```json
{
  "accountScope": "test-A",
  "notebookId": "main",
  "snapshotCursor": "c108",
  "activeCount": 15,
  "activeNoteIds": [
    "N-001", "N-002", "N-005", "N-006", "N-007",
    "N-008", "N-009", "N-010", "N-011", "N-012",
    "A-013", "A-014", "A-015", "I-016", "I-017"
  ]
}
```

Đây là **ví dụ của trạng thái cuối fixture**, với cursor `c108` được quy ước tương ứng **8 operation được chấp nhận từ c100**. Trong implementation thực, một operation có thể sinh nhiều event hoặc event khác xen vào; không được suy ra bằng phép cộng `100 + 8` trừ khi backend đặc tả đúng vậy. Nếu tài liệu API chỉ cung cấp `activeCount` mà không cho danh sách ID, test cần lấy đầy đủ các trang notes đang hoạt động hoặc một checksum/snapshot được server cung cấp để đối chiếu danh tính.

**Bảo mật:** endpoint phục vụ đối soát vẫn phải thực thi authorization, giới hạn response và không phơi bày audit của tài khoản khác. Giao diện production không nên tải hàng nghìn note IDs chỉ để hiện một con số nếu không có nhu cầu; fixture test có thể nhỏ để kiểm chứng kỹ.

## 8. Thu thập lịch sử: server audit log và client sync ledger

### 8.1. Những sự kiện cần ghi

| Nguồn | Event | Fields hữu ích để đối soát |
|---|---|---|
| Local Android/iOS | `LOCAL_COMMITTED` | deviceId, accountScope, noteId, operationId, localRevision |
| Local | `SEND_STARTED` | operationId, attemptNo, baseRevision, thời điểm quan sát |
| Backend | `RECEIVED` | operationId, account/tenant, requestId server |
| Backend | `ACCEPTED` hoặc `REJECTED` | operationId, noteId, serverRevision, business error |
| Local | `ACK_RECEIVED` | operationId, serverRevision, response type |
| Local | `ACK_UNKNOWN` | operationId, exception class, retry policy |
| Local | `CHANGE_PAGE_APPLIED` | fromCursor/nextCursor, events applied, transaction result |
| Local | `CONFLICT_DETECTED` | noteId, localRevision, remoteRevision, base |
| Local | `SYNC_STATE_UPDATED` | operationId, from/to state |

Một client ledger nên là **tài liệu quan sát và phục hồi có giới hạn**, không phải bản copy vô hạn của toàn bộ body. Tài khoản, thiết bị, token và nội dung ghi chú cần được bảo vệ. Khi cần forensic test, dùng dữ liệu giả và môi trường backend được phép.

### 8.2. Bảng đối chiếu operation cuối kịch bản

| Operation | Lịch sử backend | Kết quả local sau reconcile | Tác động active |
|---|---|---|---:|
| op-a-create-13 | ACCEPTED 1 lần | Android ACK; iOS nhận qua feed | +1 |
| op-a-create-14 | ACCEPTED **1 lần**, client gửi 2 attempts | Android ACK sau retry cùng ID; iOS nhận feed | +1 |
| op-a-create-15 | ACCEPTED 1 lần | Hai thiết bị thấy | +1 |
| op-a-update-02 | ACCEPTED 1 lần | N-002 revision r2 | 0 |
| op-a-delete-03 | ACCEPTED 1 lần | N-003 tombstone | −1 |
| op-i-create-16 | ACCEPTED 1 lần | Hai thiết bị thấy | +1 |
| op-i-create-17 | ACCEPTED 1 lần | Hai thiết bị thấy | +1 |
| op-i-update-02 | REJECTED stale revision | **Conflict iOS còn chờ** | 0 |
| op-i-delete-04 | ACCEPTED 1 lần | N-004 tombstone | −1 |

**Đối soát count và operation là hai câu kiểm tra khác nhau:**

- **Accepted unique operations:** 8.
- **Attempt của CREATE A-014:** 2, nhưng **accepted effect:** 1.
- **Chưa chấp nhận:** iOS UPDATE N-002 = 1.
- **Delta active:** 5 creates − 2 deletes = +3.
- **Active cuối:** 12 + 3 = **15**.

Nếu backend log 9 **HTTP requests nhận được**, điều đó không tự chứng minh có 9 writes thành công; retry request/duplicate receipt và rejected UPDATE phải được loại khỏi nhóm unique accepted operations.

### 8.3. Nguyên nhân khi ba số đo không khớp

| Triệu chứng | Câu hỏi kiểm tra | Nguyên nhân có thể |
|---|---|---|
| Server active 15, Android 16 | Android có tombstone N-003/N-004 chưa apply? | Delete event bị bỏ, cursor advance sai |
| Server 15, iOS 14 | I-016/I-017 hoặc A-015 đã apply hết chưa? | Thiếu trang change feed, filter khác |
| Android/iOS đều 15 nhưng một ghi chú sai | Tập note IDs và revisions có giống? | Một bản thiếu, một tombstone cũ được tính |
| Server 16 sau retry A-014 | Backend có unique constraint/idempotency? | Hai CREATE khác ID hoặc server không chống lặp |
| Android có pending 1 dù server đã có A-014 | Local có nhận được ACK không? | Mất ACK; cần reconcile operation |
| iOS hiển thị 15 nhưng nói “Tất cả đã đồng bộ” | iOS còn UPDATE N-002 conflict? | Gộp active count với sync state |
| Server log 9 requests accepted? | Một operation được đếm hai lần hay là nhiều events? | Nhầm attempt với unique operation |
| Thống kê thay đổi 8 nhưng active tăng 3 | Có UPDATE/DELETE không? | Hoàn toàn có thể đúng |

### 8.4. Nguyên tắc không dùng clock làm khóa đối soát

Điện thoại Android và iPhone có thể lệch múi giờ, sai đồng hồ, đổi thời gian do người dùng hoặc mạng; log client và log server không có cùng trục thời gian chính xác. Ưu tiên:

1. `operationId` để nối ý định cùng request qua lần retry.
2. `noteId` để xác định thực thể.
3. `serverRevision`/`changeId` để xác định hiệu ứng đã commit.
4. `serverCursor` để biết dữ liệu đã được pull tới đâu.
5. Timestamp chỉ để **hỗ trợ quan sát**, phải ghi rõ nguồn giờ và timezone, không làm căn cứ duy nhất cho trạng thái synced.

## 9. Cách đối soát sau mỗi nhóm lỗi mạng

### 9.1. Mất mạng trước khi gửi

App đã lưu local, API chưa được gọi. Trạng thái `PENDING` vẫn ở outbox, local visible count có thể tăng/giảm, server count chưa đổi. Khi network trở lại, cùng operation ID được gửi. **Không** tạo một note ID mới cho cùng ý định do màn hình được render lại.

### 9.2. Timeout sau khi gửi (ACK unknown)

Client giữ `ACK_UNKNOWN`, không xóa outbox hoặc tạo operation mới. Khi có mạng, ưu tiên endpoint tra cứu operation status hoặc retry **cùng ID và payload**. Khi backend trả lại ACK, repository commit ACK có điều kiện. Nếu hết idempotency retention và không thể tra cứu kết quả, cần reconciliation bằng stable note ID/server state; nếu còn mơ hồ, chuyển trạng thái cần xử lý, **không mạo hiểm tạo thêm bản**.

### 9.3. 409/412 do revision stale

Nếu N-002 đã r2 trên server khi iOS gửi UPDATE dựa trên r1, **không** retry liên tục cùng payload mà không giải quyết. Giữ draft local của iOS, tải bản remote được phép, lập conflict bundle và dùng policy:

- Nếu hai bên sửa hai field độc lập, có thể tạo đề xuất three-way merge với base.
- Nếu hai bên sửa cùng nội dung khác nhau (như fixture), cần user hoặc quy tắc nghiệp vụ được chốt.
- Nếu báo cáo đã approved hoặc user mất quyền, server workflow/authorization quyết định, không client force overwrite.

Việc giữ conflict **không làm tăng activeCount**, nhưng phải tăng `unsyncedOperationCount` hoặc `conflictCount`.

### 9.4. 401/403 hoặc đổi tài khoản

Không lấy token của user B để gửi operation của user A. Worker phải có session lease/owner, kiểm tra durable session fence trước request và trước local commit. Với 403, giữ/khóa draft theo policy và thông báo quyền; không retry vô hạn như timeout. Nếu logout xóa local data theo chính sách, cảnh báo trước với pending changes và dọn đúng scope.

### 9.5. Process death trong khi apply change feed

Nếu apply trang changes rồi app chết **trước khi lưu nextCursor**, một lần pull lại sẽ nhận các event cũ. Upsert/delete phải idempotent theo noteId/revision, không cộng count theo số events nhận. Nếu lưu nextCursor **trước khi** apply events và app chết, client có thể bỏ sót vĩnh viễn. Vì vậy apply events + cursor trong cùng local transaction.

### 9.6. Server cursor hết hạn hoặc full reload

Nếu backend đã compact change log, cursor c100 không còn hợp lệ. Client cần **full resync có snapshot boundary**; không đơn giản xóa toàn bộ Room/SwiftData rồi tải lại, vì cách đó có thể làm mất pending local drafts, conflict bundles và ảnh nguồn chưa upload. Cần:

1. Lưu riêng pending local intents.
2. Lấy một snapshot server nhất quán theo contract.
3. Rebuild projection server-acked.
4. Rebase/đối chiếu lại pending changes trên snapshot mới.
5. Giữ nguyên account scope, operation IDs, tombstone semantics và attachment references.
6. Chỉ advance cursor khi snapshot mới được commit thành công.

## 10. Android native: schema Room để đếm đúng

### 10.1. Entity ghi chú theo account

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountScope", "noteId"],
    indices = [Index(value = ["accountScope", "deleted"])]
)
data class NoteEntity(
    val accountScope: String,
    val noteId: String,
    val title: String,
    val body: String,
    val deleted: Boolean,
    val localRevision: Long,
    val serverRevision: Long?,
    val syncState: String
)

@Entity(
    tableName = "sync_operations",
    primaryKeys = ["accountScope", "operationId"],
    indices = [Index(value = ["accountScope", "state"])]
)
data class SyncOperationEntity(
    val accountScope: String,
    val operationId: String,
    val sessionGeneration: Long,
    val noteId: String,
    val type: String,       // CREATE/UPDATE/DELETE
    val payloadJson: String,
    val baseServerRevision: Long?,
    val localRevision: Long,
    val state: String,      // pending/sending/ack_unknown/conflict/synced
    val attemptCount: Int
)
```

Đây là **schema minh họa**, không có mọi foreign key/index, encryption, snapshots và migration. `accountScope` phải là mã nội bộ opaque và dùng nhất quán; nếu app cho nhiều notebook, cần notebook ID trong khóa/filter. Tùy chính sách, local draft và server projection có thể cần **hai bảng/tầng riêng** để pull remote không ghi đè người dùng đang chỉnh sửa.

### 10.2. DAO đếm và liệt kê danh tính

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NotebookMetricsDao {
    @Query(
        "SELECT COUNT(*) FROM notes " +
        "WHERE accountScope = :scope AND deleted = 0"
    )
    fun observeVisibleCount(scope: String): Flow<Int>

    @Query(
        "SELECT noteId FROM notes " +
        "WHERE accountScope = :scope AND deleted = 0 " +
        "ORDER BY noteId"
    )
    suspend fun activeNoteIds(scope: String): List<String>

    @Query(
        "SELECT COUNT(*) FROM notes " +
        "WHERE accountScope = :scope AND deleted = 1"
    )
    suspend fun tombstoneCount(scope: String): Int

    @Query(
        "SELECT COUNT(*) FROM sync_operations " +
        "WHERE accountScope = :scope " +
        "AND state IN ('pending','sending','ack_unknown'," +
        "'retryable','conflict')"
    )
    fun observeUnsyncedOperationCount(scope: String): Flow<Int>

    @Query(
        "SELECT operationId FROM sync_operations " +
        "WHERE accountScope = :scope ORDER BY operationId"
    )
    suspend fun allOperationIds(scope: String): List<String>
}
```

**Đây là count của projection theo schema trên**, không phải server authoritative count. Nếu một UPDATE local đang conflict nhưng user vẫn xem nội dung nháp, `visibleCount` vẫn bằng 15 trong fixture. Nếu dữ liệu có archive/search filter, thêm điều kiện vào cả định nghĩa metric và UI.

Khi đối chiếu ID, **không log toàn bộ ghi chú cá nhân**. Với môi trường test, có thể so set ID giả; production nên dùng safe telemetry và endpoint đã được phân quyền.

### 10.3. Save local + operation trong cùng transaction

Với một CREATE mới, cần commit **note row** và **outbox entry** cùng nhau. Nếu chỉ insert note mà app chết trước khi tạo operation, ghi chú có thể nằm mãi trên thiết bị không bao giờ được gửi.

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Transaction

@Dao
interface NotebookWriteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNewNote(note: NoteEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOperation(operation: SyncOperationEntity)

    @Transaction
    suspend fun saveOfflineCreate(
        note: NoteEntity,
        operation: SyncOperationEntity
    ) {
        require(note.accountScope == operation.accountScope)
        require(note.noteId == operation.noteId)
        require(operation.type == "CREATE")
        require(operation.state == "pending")
        insertNewNote(note)
        insertOperation(operation)
    }
}
```

Hàm chỉ minh họa **CREATE mới**. `OnConflictStrategy.ABORT` buộc caller xử lý trùng ID; **không tự thay bằng REPLACE** nếu việc replace có thể ghi đè nội dung mới hơn. UPDATE/DELETE cần ghi thay đổi local và operation trong transaction theo `localRevision`/baseRevision được kiểm soát, không chỉ chèn operation vào một hàng đợi rồi thay state UI.

### 10.4. ACK phải cập nhật đúng operation và local revision

Một race rất phổ biến: Android gửi một bản ghi có `localRevision=7`, trong lúc chờ response người dùng chỉnh tiếp thành `localRevision=8`. ACK của r7 không chứng minh r8 đã đồng bộ.

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Transaction

@Dao
interface NotebookAckDao {
    @Query(
        "UPDATE sync_operations SET state = 'synced' " +
        "WHERE accountScope = :scope AND operationId = :operationId " +
        "AND localRevision = :expectedLocalRevision " +
        "AND state IN ('pending','sending','ack_unknown','retryable')"
    )
    suspend fun markOperationAcked(
        scope: String,
        operationId: String,
        expectedLocalRevision: Long
    ): Int

    @Query(
        "UPDATE notes SET serverRevision = :serverRevision, " +
        "syncState = 'synced' " +
        "WHERE accountScope = :scope AND noteId = :noteId " +
        "AND localRevision = :expectedLocalRevision " +
        "AND deleted = 0"
    )
    suspend fun markCurrentNoteSynced(
        scope: String,
        noteId: String,
        expectedLocalRevision: Long,
        serverRevision: Long
    ): Int

    @Transaction
    suspend fun applyUpsertAck(
        scope: String,
        operationId: String,
        noteId: String,
        localRevision: Long,
        serverRevision: Long
    ): Boolean {
        val acked = markOperationAcked(
            scope, operationId, localRevision
        )
        if (acked != 1) return false
        // Nếu localRevision đã tiến lên, note vẫn cần sync tiếp.
        markCurrentNoteSynced(
            scope, noteId, localRevision, serverRevision
        )
        return true
    }
}
```

**Giới hạn phải hiểu rõ:** đoạn này chỉ minh họa ACK cho **UPSERT**, không xử lý tombstone DELETE; thiếu kiểm tra `sessionGeneration`, revision từ server, duplicate ACK, storage của server anchor khi local đã r8 và trường hợp operation được ACK nhưng note đã bị xóa. Production cần:

- Xác minh response `operationId` và `noteId` **đúng với entry đã gửi** trước khi gọi DAO, cùng account/session lease.
- Lưu server ACK/revision ở bảng riêng hoặc state đủ mạnh ngay cả khi note local đã chuyển sang r8; giữ r8 pending.
- Đảm bảo operation ACK được idempotent khi cùng response tới hai lần; điều kiện ví dụ trả false ở lần lặp **không phải** một bản ghi bị sync thất bại.
- Với DELETE, cập nhật tombstone và operation tương ứng theo cùng nguyên tắc.
- Không ghi `syncState='synced'` nếu chưa có server ACK hợp lệ hoặc nếu còn pending operation mới hơn.

### 10.5. Kotlin: đối chiếu các tập note ID

Một hàm thuần để xác định ID chỉ có ở local hay server, có ích cho test fixture:

```kotlin
data class NoteIdDifference(
    val onlyLocal: Set<String>,
    val onlyRemote: Set<String>,
    val common: Set<String>
) {
    val exactlyEqual: Boolean
        get() = onlyLocal.isEmpty() && onlyRemote.isEmpty()
}

fun compareActiveNoteIds(
    localIds: Collection<String>,
    remoteIds: Collection<String>
): NoteIdDifference {
    val local = localIds.toSet()
    val remote = remoteIds.toSet()
    return NoteIdDifference(
        onlyLocal = local - remote,
        onlyRemote = remote - local,
        common = local intersect remote
    )
}
```

Giới hạn: hàm so **set** nên nếu local có duplicate physical rows cùng note ID thì `toSet()` sẽ che mất. Schema cần unique key `(accountScope, noteId)` và test riêng về duplicate; đối soát set chỉ thực hiện khi **hai bên đã đủ cursor/snapshot, cùng owner và không còn local-only CREATE/DELETE**. Nếu còn pending, hãy báo *expected temporary difference* thay vì fail E2E.

### 10.6. Unit test tính toán count và identity

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NativeNotebookReconciliationTest {
    private val baseline = (1..12)
        .map { "N-" + it.toString().padStart(3, '0') }
        .toSet()

    @Test
    fun androidOfflineVisibleCountIs14() {
        val android = (baseline + setOf("A-013", "A-014", "A-015")) -
            "N-003"
        assertEquals(14, android.size)
    }

    @Test
    fun iosOfflineVisibleCountIs13() {
        val ios = (baseline + setOf("I-016", "I-017")) - "N-004"
        assertEquals(13, ios.size)
    }

    @Test
    fun allAcceptedCreatesAndDeletesYield15() {
        val server = (
            baseline + setOf(
                "A-013", "A-014", "A-015", "I-016", "I-017"
            )
        ) - setOf("N-003", "N-004")
        assertEquals(15, server.size)
    }

    @Test
    fun sameCountDoesNotGuaranteeSameRecords() {
        val expected = (
            baseline + setOf(
                "A-013", "A-014", "A-015", "I-016", "I-017"
            )
        ) - setOf("N-003", "N-004")
        val wrong = (expected - "A-015") + "N-003"
        assertEquals(expected.size, wrong.size)
        assertFalse(compareActiveNoteIds(wrong, expected).exactlyEqual)
        assertTrue(compareActiveNoteIds(expected, expected).exactlyEqual)
    }
}
```

Đây là **unit test về phép tập hợp**, chưa gọi API hoặc chạy WorkManager. Nó chứng minh con số mong đợi và cho thấy **COUNT bằng nhau nhưng danh tính sai** vẫn phải FAIL. Để kiểm chứng mất ACK, cần mock backend có idempotency và kiểm tra server thật không tạo duplicate khi retry cùng ID.

## 11. Android: Retrofit/OkHttp, WorkManager và đối soát retry

### 11.1. API models có thể liên kết với operation

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.POST
import retrofit2.http.Query

data class CreateNoteRequest(
    val noteId: String,
    val title: String,
    val body: String,
    val clientOperationId: String
)

data class WriteReceipt(
    val operationId: String,
    val noteId: String,
    val outcome: String,
    val serverRevision: Long,
    val serverChangeCursor: String
)

data class NoteChangeDto(
    val changeId: String,
    val cursor: String,
    val kind: String,
    val noteId: String,
    val revision: Long,
    val title: String?
)

data class ChangePageDto(
    val fromCursor: String,
    val nextCursor: String,
    val hasMore: Boolean,
    val changes: List<NoteChangeDto>
)

interface NotebookApi {
    @POST("v1/notes")
    suspend fun createNote(
        @Header("Idempotency-Key") operationId: String,
        @Body request: CreateNoteRequest
    ): Response<WriteReceipt>

    @GET("v1/notes/changes")
    suspend fun changes(
        @Query("cursor") cursor: String,
        @Query("limit") limit: Int
    ): ChangePageDto
}
```

Đoạn model dùng `String? title` để biểu diễn tombstone không mang body; production cần validate `kind`, nullable fields, các field update/delete, revision/authorization, filter và pagination contract. Không hardcode token vào model/request. Nếu backend trả ETag/revision cho UPDATE/DELETE, thêm precondition tương ứng.

### 11.2. Kiểm tra receipt đúng operation

```kotlin
sealed interface CreateAttempt {
    data class Acked(val receipt: WriteReceipt) : CreateAttempt
    data object UnknownOrRetryable : CreateAttempt
    data object NeedsReview : CreateAttempt
}

fun interpretCreateResponse(
    operation: SyncOperationEntity,
    response: Response<WriteReceipt>
): CreateAttempt {
    if (response.isSuccessful) {
        val body = response.body() ?: return CreateAttempt.NeedsReview
        if (body.operationId != operation.operationId ||
            body.noteId != operation.noteId ||
            body.outcome != "accepted"
        ) return CreateAttempt.NeedsReview
        return CreateAttempt.Acked(body)
    }
    return when (response.code()) {
        429, 500, 502, 503, 504 -> CreateAttempt.UnknownOrRetryable
        else -> CreateAttempt.NeedsReview
    }
}
```

**Kotlin:** `data object` yêu cầu toolchain Kotlin hỗ trợ (Kotlin 1.9+). Một response 5xx không tự chứng minh backend chưa commit. `interpretCreateResponse` chưa xử lý IOException/timeout trước khi có HTTP response; caller phải giữ `ACK_UNKNOWN` hoặc retryable state theo nguyên nhân. Với 409 do operation ID đã xử lý hoặc note ID trùng, **không tự tạo ID khác**: tra cứu receipt/operation status theo backend contract. Nếu 401/403, không retry vô hạn, cần auth/authorization.

### 11.3. Worker phải đọc operation, không lấy payload từ màn hình

```text
CoroutineWorker.doWork():
  lease = read accountScope + sessionGeneration from WorkRequest
  if durableSessionFence(lease) != ACTIVE:
      return stopWithoutSendingOldAccountData

  for operation in repository.pendingBatch(lease):
      check cancellation and lease
      send same operationId + immutable payload
      if HTTP accepted:
          verify receipt operationId/noteId/account contract
          repository.transaction:
              mark exact operation ACKED
              update server anchor only when localRevision permits
      else if timeout/transport uncertain:
          keep operation ACK_UNKNOWN, backoff/reconcile
      else if stale/permission:
          mark CONFLICT/BLOCKED; preserve local draft

  pull server changes from committed cursor:
      page = api.changes(cursor)
      repository.transaction:
          apply idempotent upserts/tombstones
          commit page.nextCursor
      continue while page.hasMore

  return Result.success() only for completed work attempt;
  repository sync state still determines whether ALL notes are synced.
```

Đây là **pseudocode thiết kế**, không phải class `CoroutineWorker` có thể copy nguyên vào Android Studio. Implementation thực dùng WorkManager constraints, backoff policy, coroutine cancellation, dependency injection/WorkerFactory và giới hạn batch để tránh worker chạy quá mức. `Result.success()` nghĩa worker đã hoàn thành lượt theo logic, **không** khẳng định mọi operation đã có backend ACK.

### 11.4. Đừng để nhiều worker cùng xử lý một operation

Nếu app bị mở hai lần, WorkManager và foreground sync có thể đồng thời xem cùng `pending`. Repository cần cơ chế **claim/lease attempt** theo operation ID (transaction, trạng thái sending, expiry và xử lý worker chết). Một `claim` local giảm request song song nhưng **không thay thế backend idempotency**: process có thể chết sau khi gửi body và trước khi ghi ACK.

Khi worker A còn sống nhưng B login, không đọc `currentAccessToken` rồi dùng cho operation thuộc A. Credential lookup phải kiểm tra account/session lease, và local ACK transaction cũng phải lọc đúng lease.

### 11.5. Quan sát Compose UI bằng trạng thái repository

Một màn hình lịch sử có thể hiển thị:

```text
Sổ tay A
Ghi chú đang hiển thị: 14
Đang chờ đồng bộ: 5 thao tác
Nhận thay đổi đến: c100
Trạng thái: Ngoại tuyến

Sau đồng bộ đầy đủ:
Ghi chú đang hiển thị: 15
Đang chờ đồng bộ: 0 (Android)
Nhận thay đổi đến: c108
Trạng thái: Không có công việc chưa đồng bộ trên Android
```

Không lấy UI count `LazyColumn.items.size` làm kết luận nếu danh sách đang phân trang, có filter hoặc chỉ render những phần tử gần viewport. Dùng count từ repository/query có scope và điều kiện được định nghĩa.

Không gửi một callback Compose đến backend trực tiếp rồi xóa local row khi response thất bại; **local transaction trước, background operation sau** là nền tảng của trải nghiệm offline-first.

## 12. iOS native: kho local và định nghĩa count tương đương Android

Phía iOS nên có **cùng semantic contract**, không bắt buộc cùng lớp repository hay thư viện DB. Có thể dùng SwiftData, Core Data hoặc SQLite phù hợp với deployment target và yêu cầu concurrency. Cần bảo đảm các trường **accountScope, noteId, deleted, localRevision, serverRevision, operationId, syncState, cursor** giống ý nghĩa Android.

### 12.1. Mô hình Swift để tính metrics

```swift
import Foundation

struct NotebookNote: Equatable, Identifiable {
    let accountScope: String
    let noteId: String
    var title: String
    var deleted: Bool
    var localRevision: Int64
    var serverRevision: Int64?

    var id: String { accountScope + ":" + noteId }
}

enum OperationState: String, Codable {
    case pending
    case sending
    case ackUnknown
    case retryable
    case conflict
    case synced
}

struct NotebookOperation: Equatable {
    let accountScope: String
    let operationId: String
    let noteId: String
    let localRevision: Int64
    var state: OperationState
}

struct NotebookCounters: Equatable {
    let visibleNotes: Int
    let tombstones: Int
    let unsyncedOperations: Int
    let conflicts: Int
}

func counters(
    notes: [NotebookNote],
    operations: [NotebookOperation],
    accountScope: String
) -> NotebookCounters {
    let scopedNotes = notes.filter { $0.accountScope == accountScope }
    let scopedOps = operations.filter { $0.accountScope == accountScope }
    return NotebookCounters(
        visibleNotes: scopedNotes.filter { !$0.deleted }.count,
        tombstones: scopedNotes.filter { $0.deleted }.count,
        unsyncedOperations: scopedOps.filter {
            $0.state != .synced
        }.count,
        conflicts: scopedOps.filter { $0.state == .conflict }.count
    )
}
```

Đây là **hàm thuần cho dữ liệu đã nạp vào bộ nhớ**, không phải lời khuyên đưa toàn bộ DB production vào một `Array` để đếm: dữ liệu lớn phải dùng aggregate query/fetch count ở store với predicate theo scope. `Identifiable.id` ghép chuỗi để minh họa; với ID không tin cậy hoặc có dấu `:`, nên dùng composite key/opaque ID không mơ hồ.

### 12.2. SwiftData/Core Data transaction và schema

Nếu dùng SwiftData, có thể có model `@Model` với `accountScope`/`noteId` và một **composite opaque key** được tạo từ bộ định danh tin cậy; nếu dùng Core Data, đặt unique constraint tương ứng. Ví dụ model logic:

```text
PersistentStore:
  NoteRow:
    scopedKey
    accountScope
    noteId
    title, body
    deleted
    localRevision, serverRevision, syncState

  SyncOperationRow:
    accountScope, operationId [composite unique]
    noteId, type, immutable payload
    baseRevision, localRevision
    state, attemptCount, lastErrorClass

  CursorRow:
    accountScope, notebookId [unique]
    committedCursor

  ConflictBundleRow:
    accountScope, noteId
    base/local/remote references
    localRevision, serverRevision, resolution state
```

**Điểm bắt buộc:** transaction tạo note + outbox phải lưu nhất quán; transaction apply page + nextCursor phải cùng thành công hoặc cùng rollback. Đừng chỉ update một `@State`/`ObservableObject` vì không bền vững qua process death. SwiftData/Core Data có cách quản lý context và concurrency riêng; không để hai actor/context cùng ghi đè tài nguyên mà không có version/merge policy.

### 12.3. URLSession tạo ghi chú với idempotency

Ví dụ client request bằng URLSession. Endpoint placeholder `api.example.invalid` **không thực sự hoạt động**; phải thay bằng backend test tin cậy đã định nghĩa contract.

```swift
import Foundation

struct CreateNotePayload: Encodable {
    let noteId: String
    let title: String
    let body: String
    let clientOperationId: String
}

struct CreateNoteReceipt: Decodable {
    let operationId: String
    let noteId: String
    let outcome: String
    let serverRevision: Int64
    let serverChangeCursor: String
}

enum CreateSendOutcome {
    case acked(CreateNoteReceipt)
    case retryableOrAckUnknown
    case needsReview(statusCode: Int)
}

enum NotebookProtocolError: Error {
    case invalidEndpoint
    case invalidReceipt
    case invalidResponse
}

func sendCreate(
    payload: CreateNotePayload,
    session: URLSession
) async throws -> CreateSendOutcome {
    guard let url = URL(
        string: "https://api.example.invalid/v1/notes"
    ) else { throw NotebookProtocolError.invalidEndpoint }

    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    request.setValue(
        payload.clientOperationId,
        forHTTPHeaderField: "Idempotency-Key"
    )
    request.setValue(
        "application/json",
        forHTTPHeaderField: "Content-Type"
    )
    request.httpBody = try JSONEncoder().encode(payload)

    // Auth của đúng account/session lease phải được cung cấp
    // bởi lớp được phân quyền, không hardcode vào ví dụ.
    let responsePair: (Data, URLResponse)
    do {
        responsePair = try await session.data(for: request)
    } catch {
        if Task.isCancelled { throw CancellationError() }
        // Timeout/mất mạng có thể xảy ra SAU KHI server commit.
        return .retryableOrAckUnknown
    }

    let (data, response) = responsePair
    guard let http = response as? HTTPURLResponse else {
        throw NotebookProtocolError.invalidResponse
    }

    if (200...299).contains(http.statusCode) {
        let receipt = try JSONDecoder().decode(
            CreateNoteReceipt.self, from: data
        )
        guard receipt.operationId == payload.clientOperationId,
              receipt.noteId == payload.noteId,
              receipt.outcome == "accepted"
        else { throw NotebookProtocolError.invalidReceipt }
        return .acked(receipt)
    }

    if http.statusCode == 429 || (500...599).contains(http.statusCode) {
        return .retryableOrAckUnknown
    }
    return .needsReview(statusCode: http.statusCode)
}
```

**Giới hạn của ví dụ:**

- `URLSession.data(for:)` không phải background URLSession file transfer. Với app foreground hoặc request JSON nhỏ, nó thường đủ cho lượt sync đang được thực thi; nếu muốn OS cho phép xử lý khi app không chạy, dùng cơ chế background phù hợp nhưng không hứa thời gian cố định.
- Một số lỗi `URLError.cancelled` có thể được ném dưới dạng `URLError` thay vì `CancellationError`; ví dụ kiểm tra `Task.isCancelled`, còn coordinator production phải phân biệt **cancellation có chủ đích** với một lỗi mạng không rõ kết quả, **không** retry nóng task người dùng đã hủy. Nếu request đã tới server trước khi hủy, vẫn phải reconcile operation theo hợp đồng.
- Không có auth header trong ví dụ vì credential phải đến từ session-bound auth layer. Backend thật cần TLS đúng, quyền truy cập và xử lý redirect theo policy.
- Nếu server trả HTTP 204 No Content hoặc ACK ở header, phải sửa parser theo contract; không tự coi một body không đọc được là ACK.
- Caller phải commit ACK vào local store **có điều kiện** theo operation/localRevision/session lease. Hàm gửi request này chưa có persistence/retry scheduling.
- Nếu đã mất ACK, `retryableOrAckUnknown` không đồng nghĩa chắc chắn server thất bại. Khi retry, **giữ nguyên payload.noteId và clientOperationId**.

### 12.4. Swift: đối chiếu tập ID

```swift
import Foundation

struct ActiveIdDifference: Equatable {
    let onlyOnDevice: Set<String>
    let onlyOnServer: Set<String>

    var matchesExactly: Bool {
        onlyOnDevice.isEmpty && onlyOnServer.isEmpty
    }
}

func compareActiveIds(
    device: Set<String>,
    server: Set<String>
) -> ActiveIdDifference {
    ActiveIdDifference(
        onlyOnDevice: device.subtracting(server),
        onlyOnServer: server.subtracting(device)
    )
}
```

Chỉ dùng khi cùng notebook/account/filter và **hai bên đã có cùng snapshot logic**. Nếu iOS vẫn đang ở cursor c100 nhưng server đã c108, kết quả “chỉ có ở server” là **thiếu sync có thể giải thích**, không nhất thiết data corruption.

### 12.5. XCTest về ba mốc count

```swift
import XCTest

final class NotebookCountTests: XCTestCase {
    private var baseline: Set<String> {
        Set((1...12).map {
            String(format: "N-%03d", $0)
        })
    }

    func testAndroidLocalCountIs14() {
        let android = baseline
            .union(["A-013", "A-014", "A-015"])
            .subtracting(["N-003"])
        XCTAssertEqual(android.count, 14)
    }

    func testIOSLocalCountIs13() {
        let ios = baseline
            .union(["I-016", "I-017"])
            .subtracting(["N-004"])
        XCTAssertEqual(ios.count, 13)
    }

    func testFinalServerCountIs15() {
        let expected = baseline
            .union(["A-013", "A-014", "A-015", "I-016", "I-017"])
            .subtracting(["N-003", "N-004"])
        XCTAssertEqual(expected.count, 15)
    }

    func testSameCountCanHideWrongNote() {
        let expected = baseline
            .union(["A-013", "A-014", "A-015", "I-016", "I-017"])
            .subtracting(["N-003", "N-004"])
        let wrong = expected
            .subtracting(["A-015"])
            .union(["N-003"])

        XCTAssertEqual(expected.count, wrong.count)
        XCTAssertFalse(
            compareActiveIds(device: wrong, server: expected)
                .matchesExactly
        )
    }
}
```

Đây là **unit tests cho fixture**, không chứng minh URLSession/background task tự chạy, server idempotency hoặc Core Data/SwiftData migration. E2E cần kết nối tới test backend có thể làm rơi ACK sau commit.

## 13. So khớp kết quả giữa Android và iOS bằng báo cáo chung

### 13.1. Giao thức kiểm chứng hai thiết bị

1. **Seed backend** với N-001..N-012, active=12, cursor c100.
2. **Cài hai bản native** phiên bản test, đăng nhập cùng account A hợp lệ; xác minh mỗi app đã tải đủ note IDs và cùng cursor c100.
3. **Cắt mạng cả hai** bằng công cụ test được phép; cho Android và iOS thực hiện đúng 9 operations ở mục 2.
4. **Chụp checkpoint local**: Android 14 active/5 pending; iOS 13 active/4 pending; server vẫn 12 active.
5. **Cho Android có mạng trước**; kiểm soát backend drop response sau commit CREATE A-014; buộc retry cùng operation ID.
6. **Kiểm tra backend** sau Android: 14 active, 5 accepted unique operations, N-003 tombstone, N-002 r2.
7. **Cho iOS có mạng**; xử lý 2 creates, 1 delete và từ chối UPDATE N-002 theo precondition stale.
8. **Kiểm tra backend** sau cả hai: 15 active, 8 accepted operations, 1 rejected conflict. Không có A-014 thứ hai.
9. **Bật pull changes** cho cả hai ứng dụng tới cùng snapshot/cursor và **chờ hoàn tất các trang theo hợp đồng**, không chỉ nhận một trang.
10. **Đối chiếu** count, set ID, tombstone flags, revisions, pending/conflict và operation history.
11. **Khởi động lại ứng dụng** sau đồng bộ; các count/trạng thái phải bền vững.
12. **Giải quyết UPDATE N-002 của iOS** bằng một lựa chọn được quyền cho phép; sau khi ACK operation mới, cả hai tiếp tục có **15 active** nhưng nội dung/revision N-002 cập nhật theo quyết định.

**Không nên biến thứ tự WorkManager/BGTask thật thành giả định**: E2E có thể điều khiển bằng foreground sync/test driver/backend fault injection để xác định thứ tự, sau đó thêm test thực tế cho background scheduling. Nếu hai app tự động sync song song, thứ tự UPDATE N-002 ai được server chấp nhận trước có thể đảo ngược; điều phải kiểm tra là **server chấp nhận một ý định trên base cũ và từ chối ý định stale còn lại**, không mặc định Android luôn thắng.

### 13.2. Bảng checkpoint cần thu

| Checkpoint | Server active | Android visible | iOS visible | Android chưa ACK | iOS chưa ACK |
|---|---:|---:|---:|---:|---:|
| T0 — trước offline | 12 | 12 | 12 | 0 | 0 |
| T1/T2 — hai app đã lưu offline | 12 | 14 | 13 | 5 | 4 |
| T4 — server đã commit A-014 nhưng Android chưa nhận ACK | 14 | 14 | 13 | Phụ thuộc những ACK đã nhận; riêng A-014 là ACK_UNKNOWN | 4 |
| T7 — Android đã được backend chấp nhận 5 operations | 14 | 14 trước pull iOS | 13 trước pull Android | 0 sau reconcile ACK | 4 |
| T10 — tất cả operations đã được xét | 15 | 14 nếu chưa pull iOS | 13 nếu chưa pull Android | 0 | 1 conflict |
| T11 — cả hai pull tới snapshot cuối | **15** | **15** | **15** | **0** | **1 conflict** |

Tại T4, số operation Android `pending/ack_unknown` cụ thể phụ thuộc thứ tự gửi và checkpoint đo; **không tự đặt 0** chỉ vì server đã commit A-014. Bảng này cố ý ghi điều kiện “chưa pull” để không trộn **server write acceptance** và **client change-feed convergence**.

### 13.3. Tại sao “đã nhận đủ changes” vẫn cần xét local draft

Khi iOS nhận N-002 r2 từ server, ứng dụng **không được ghi đè** bản local “Kiểm tra hộp điện iOS” chưa được chấp nhận rồi báo `unsynced=0`. Phải giữ bản local intent và conflict bundle, trong khi phần **server projection** có N-002 r2. UI có thể ưu tiên hiển thị draft local kèm badge “Cần xem lại” hoặc hiển thị bản remote và nút mở nháp — nhưng metric count active vẫn 15 vì cả hai là **một note ID**.

### 13.4. Bộ kết luận riêng từng loại

| Khẳng định | Có thể nói tại T11 không? | Bằng chứng |
|---|---|---|
| “Số ghi chú active trên hai ứng dụng khớp server” | **Có** | 15/15/15, cùng snapshot/filter |
| “Tập ID ghi chú active giống nhau” | **Có**, nếu đã so set | Danh sách 15 ID đúng |
| “Không có CREATE bị nhân đôi do mất ACK” | **Có**, nếu backend unique accepted op A-014 = 1 | Audit/idempotency log + note ID |
| “Mọi chỉnh sửa trên iOS đã đồng bộ” | **Không** | op-i-update-02 còn conflict |
| “Nội dung N-002 trên hai app đã đồng nhất hoàn toàn” | **Chưa thể kết luận** nếu iOS còn draft | Local vs server revision + conflict |
| “Mọi dữ liệu đã được backup” | **Không** | Sync server không tự đồng nghĩa backup policy |
| “WorkManager/iOS BGTask đã chạy đúng giờ” | **Không thể suy ra** | OS scheduling độc lập |

**Tổng khớp không che trạng thái conflict.** UI và báo cáo phải chứa đủ “count convergence” và “operation convergence”.

## 14. Giao diện lịch sử đồng bộ: hiển thị có căn cứ

### 14.1. Thiết kế màn hình cho từng bản native

```text
SỔ TAY — TÀI KHOẢN A

Ghi chú đang hiển thị:                 15
Đã nhận thay đổi đến:                c108
Lần cuối áp dụng changes:            [giờ của thiết bị, có nhãn]
Thao tác chờ xác nhận:                1
Xung đột cần xem lại:                 1
Tình trạng mạng:                     Có kết nối

LỊCH SỬ GẦN ĐÂY
✓  Tạo I-016 — server đã chấp nhận
✓  Tạo I-017 — server đã chấp nhận
✓  Xóa N-004 — server đã chấp nhận
!  Sửa N-002 — bản hệ thống đã đổi, cần giải quyết

Xem khác biệt | Thử lại | Kiểm tra đồng bộ
```

Đây là **ví dụ giao diện iOS tại T11**; Android tại T11 có `Thao tác chờ=0/Xung đột=0` cho chính 5 operations Android, nhưng vẫn phải hiển thị đúng cursor và note IDs. Với lịch sử chung do server cung cấp, cả hai có thể xem cùng accepted event timeline nếu API và quyền cho phép, nhưng **local history** có thể khác nhau do mỗi thiết bị thực hiện những thao tác khác.

### 14.2. Cách gọi trạng thái tránh gây hiểu nhầm

| Trạng thái | Nhãn gợi ý cho người dùng | Không nên nói |
|---|---|---|
| Local commit chưa network | “Đã lưu trên thiết bị · Chờ đồng bộ” | “Đã lưu trên máy chủ” |
| ACK unknown | “Chưa xác nhận được kết quả; sẽ kiểm tra lại” | “Tạo thất bại, hãy tạo ghi chú mới” |
| Server ACK và local commit | “Đã đồng bộ” đối với operation đó | “Tất cả ghi chú đã đồng bộ” nếu còn conflict khác |
| Stale revision N-002 | “Có thay đổi khác cần xem lại” | “Đã tự ghi đè thành công” |
| Change-feed kéo chưa đủ trang | “Đang cập nhật dữ liệu từ hệ thống” | “Hai thiết bị chắc chắn đã khớp” |
| Không có quyền 403 | “Không có quyền hoàn tất thao tác này” | “Lỗi mạng, đang thử vô hạn” |

**Khả năng tiếp cận:** TalkBack/VoiceOver cần đọc rõ tổng, phạm vi và trạng thái; count nên có nhãn không phụ thuộc màu (“1 thao tác cần xem lại”, không chỉ chấm đỏ). Với dynamic text size/landscape, lịch sử không bị cắt mất operation ID/mã hỗ trợ. Không hiển thị token, email hoặc body ghi chú nhạy cảm trên notification lock screen.

### 14.3. Đừng dùng mỗi “Đồng bộ gần nhất lúc...”

Một timestamp “đồng bộ gần nhất” có thể là:

- Lần network call bắt đầu.
- Lần server ACK một operation.
- Lần pull/apply page cuối.
- Lần hoàn thành toàn bộ queue.

Các nghĩa này **khác nhau**. Nên phân biệt `lastSuccessfulPullAt` với `lastAcknowledgedPushAt` và trạng thái conflict còn chờ. Để so hai thiết bị, dùng **server cursor/operation IDs** làm bằng chứng chính, timestamp chỉ hỗ trợ.

## 15. Báo cáo đối soát có thể kiểm chứng tự động

### 15.1. Một biên bản đủ thông tin

Khi test thất bại, “Android có 16 còn iOS có 15” không đủ để tìm lỗi. Mỗi snapshot cần chứa:

| Trường | Ví dụ | Lý do |
|---|---|---|
| Test case/run ID | `NBS-31 / run-fixture-01` | Liên kết log, không trộn các lần reset server |
| App/OS/build | Android API/test build; iOS version/test build | Phát hiện khác biệt implementation |
| Account/tenant/notebook scope | `test-A/main` | Bảo đảm so đúng tập dữ liệu |
| Last committed cursor | `c100` hoặc `c108` | Biết thiết bị đã pull tới đâu |
| Local active count | 14/13/15 | Số ghi chú user thấy theo metric |
| Local active IDs (fixture) | Opaque IDs | Phát hiện count bằng nhưng ID sai |
| Tombstone IDs | `N-003`, `N-004` | Chứng minh xóa đã được áp dụng |
| Unsynced operation IDs | `op-i-update-02` | Còn thao tác chưa ACK không? |
| Operations accepted by server | 8 unique IDs | Kiểm tra retry không nhân đôi |
| Attempt count | `op-a-create-14: 2` | Chứng minh tình huống mất ACK |
| Conflict reason | `STALE_REVISION r1→r2` | Tách lỗi nội dung khỏi thiếu record |
| Observation time + timezone | Log có ghi rõ nguồn | Hỗ trợ trace, không thay revision/cursor |

Không để token, cookie, tên người thật, nội dung ghi chú nhạy cảm hoặc URL ký vào báo cáo. Nếu không được phép tải danh sách ID vì quyền riêng tư, có thể dùng **digest được backend tính trên tập đã chuẩn hóa trong test** hoặc kết quả so tại server; phải có hợp đồng canonicalization để digest so được.

### 15.2. Công thức kiểm chứng chung

Với **một snapshot server nhất quán**:

\[
\text{ActiveFinal} =
\text{ActiveBaseline}
 + \text{UniqueAcceptedCreates}
 - \text{UniqueAcceptedDeletes}
\]

Điều kiện:

- Các CREATE thực sự tạo ID mới trong scope; DELETE thực sự xóa record đang active.
- UPDATE không làm thay đổi active count; restore/undelete, transfer giữa notebooks và delete idempotent của record đã xóa cần được hạch toán riêng.
- Đếm **unique accepted effects** từ server audit/operation receipts, không đếm HTTP attempts hay số events bất kỳ.
- Baseline và events cùng account/notebook/filter; không có side effect ngoài fixture.

Trong bài:

\[
12 + 5 - 2 = 15,\qquad
8\ \text{accepted operations} = 5\ \text{creates} + 2\ \text{deletes} + 1\ \text{update}
\]

Nếu một DELETE trùng được server xử lý idempotent, **không trừ thêm 1**. Nếu một UPDATE chỉ thay nội dung, **không cộng thêm 1**. Nếu một CREATE với cùng note ID được retry, **không cộng thêm lần hai**.

### 15.3. Lệnh SQL chỉ để minh họa backend kiểm thử

Giả sử backend **thử nghiệm** có schema `notes(account_scope,note_id,deleted,revision)` và `accepted_operations(account_scope,operation_id,note_id,kind)`:

```sql
-- Tập active của tài khoản kiểm thử A
SELECT COUNT(*) AS active_count
FROM notes
WHERE account_scope = :scope
  AND deleted = FALSE;

-- Đếm unique accepted operations, KHÔNG đếm HTTP requests
SELECT kind, COUNT(DISTINCT operation_id) AS unique_accepted
FROM accepted_operations
WHERE account_scope = :scope
GROUP BY kind;

-- Kiểm tra mỗi note ID chỉ xuất hiện một record logic
SELECT note_id, COUNT(*) AS duplicate_rows
FROM notes
WHERE account_scope = :scope
GROUP BY note_id
HAVING COUNT(*) > 1;
```

Đây **không phải lệnh được chạy trên database thật**. Nếu backend dùng event sourcing có nhiều version row theo note ID, query duplicate phải chạy trên **current projection**, không phải event log đầy đủ. Nếu accepted_operations lưu cả retry attempt, cần lọc đúng **một accepted effect per operation** trước khi COUNT. Không cấp quyền chạy SQL này trên production cho ứng dụng di động; dùng test backend/đầu ra đối soát đã phân quyền.

### 15.4. Tính chính xác của content cần được đối chiếu sau count

Một kiểm chứng mạnh hơn:

```text
Phase 1: Count
  server 15 == android 15 == ios 15

Phase 2: Identity
  activeNoteIdSet(server)
  == activeNoteIdSet(android)
  == activeNoteIdSet(ios)

Phase 3: Server-accepted revision
  For each active note:
      serverProjectionRevision(android, noteId)
      == serverRevision(server, noteId)
      serverProjectionRevision(ios, noteId)
      == serverRevision(server, noteId)

Phase 4: Pending local intent
  Android unsynced = 0
  iOS unsynced = 1, conflict = 1 (N-002)
  => Count & server projection converged,
     BUT all local intents NOT yet converged.
```

Nếu app chỉ có một bảng `notes` kết hợp server projection và local draft, để so revision nội dung cần tách **server-acked version** và **local unsynced version**. Không ghi đè draft N-002 chỉ để làm cho checksum giống server.

## 16. Fault injection: tạo lỗi đúng thời điểm, không làm yếu TLS

### 16.1. Mô phỏng mất phản hồi **sau commit**

Một proxy test hoặc backend fault injection có thể tạo:

```text
Client Android -> POST A-014 (op-a-create-14)
Backend:
  BEGIN transaction
  Check unique(accountScope,operationId)
  Insert note A-014 if not already present
  Store receipt for operation
  COMMIT
  Test hook: drop response to client BEFORE delivery
Android: timeout/connection closed, state ACK_UNKNOWN
Android -> retry SAME request, SAME operationId
Backend: lookup prior receipt, no second insert
Android: receive ACK
```

**Khác với “network unavailable trước khi gửi”:** nếu test chỉ bật airplane mode khi chưa gửi, server không có cơ hội commit và **không kiểm chứng được** idempotency sau mất ACK. Để test `ACK_UNKNOWN`, cần backend xác nhận transaction đã commit **trước** khi cố ý cắt response qua test hook có quyền.

Không được tắt hostname verification, bỏ TLS certificate validation hoặc dùng intercept bất hợp pháp để “giả lập timeout”. Dùng backend lab, test gateway hoặc API giả có chủ đích. Nếu production có dữ liệu nhạy cảm, không áp dụng fault injection trực tiếp mà không có thiết kế an toàn và quyền kiểm thử.

### 16.2. Những vị trí nên tiêm lỗi

| Vị trí | Lỗi giả lập | Mong đợi |
|---|---|---|
| Trước local commit | DB transaction fail | Không báo Saved; không có operation mồ côi |
| Sau local commit, trước enqueue | App process death | Outbox còn, lần mở sau có thể schedule lại |
| Trước khi gửi request | Offline/DNS fail | Server count chưa đổi; pending còn |
| Sau khi backend commit, trước ACK | Drop response A-014 | Server count tăng đúng 1, local ACK_UNKNOWN |
| Sau khi client nhận ACK, trước local ACK commit | Process death | Retry/reconcile không tạo bản trùng |
| Giữa các trang change feed | Network drop | Cursor không advance qua trang chưa apply |
| Sau apply rows, trước commit cursor | DB rollback/crash | Trang được apply lại idempotent |
| Trong lúc app đổi account | Callback cũ hoàn tất | Không ghi sai owner |
| Trong conflict N-002 | HTTP 409/412 | Giữ draft, không force overwrite |
| Sau khi app vào nền | Scheduler bị OS trì hoãn | Outbox bền vững; không hứa sync đúng giờ |

### 16.3. Đặt tên ca test dễ tái hiện

Một kịch bản nên ghi rõ:

```text
Scenario: Android ACK loss after commit, A-014
Backend run ID: nbs-test-2026-fixture
Initial server snapshot: 12 active, cursor c100
Operation ID: op-a-create-14
Payload ID: A-014
Failure point: after server COMMIT, before HTTP response reaches app
Expected:
  - Backend note A-014 exists exactly once
  - Backend accepted operationId exists exactly once
  - Android does NOT mark synced before reconciliation
  - Retry uses same ID/payload and gets matching receipt
  - Final server count stays correct (no +1 on retry)
Actual: [ghi khi đã chạy]
Evidence: [sanitized server receipt, client ledger, DB query]
```

Không nhận `PASS` nếu chỉ thấy hai lần gọi POST mà chưa chứng minh backend **accepted effect một lần**. Nếu test backend không cung cấp operation receipts/trace, không nên phỏng đoán accepted count; báo `BLOCKED` cho kiểm chứng đó.

## 17. Cạm bẫy khi đối chiếu sau lỗi mạng

| Hiện tượng | Cách hiểu sai | Cách giải thích/khắc phục |
|---|---|---|
| Android 14, iOS 13 khi offline | “Một app sai” | Hai local projections khác nhau do pending CREATE/DELETE |
| Server 14, Android ACK_UNKNOWN A-014 | “Android chưa tạo trên server” | Có thể server đã commit; query/retry same operation |
| Server 15, Android 15, iOS 15 | “Mọi thứ đã sync” | Kiểm tra iOS conflict N-002 |
| Hai count bằng nhau nhưng ID khác | “Không có chênh lệch” | So sets/tombstone/revision |
| Change feed có 8 events | “Có 8 ghi chú mới” | Events gồm create/update/delete, delta chỉ +3 |
| WorkManager status SUCCEEDED | “Server có đầy đủ dữ liệu” | Worker status khác backend receipts |
| Bản iOS hiển thị N-002 local draft khác server | “iOS cache hỏng” | Có thể là bản sửa đang conflict cần giữ |
| Timeout rồi app tạo UUID mới | “Retry sẽ dễ thành công” | Có nguy cơ tạo duplicate; retry same ID/payload |
| HTTP 409 của CREATE cùng note ID | “Cần CREATE với note ID khác” | Kiểm tra idempotency/result trước; không tạo bản kép |
| App advance cursor trước khi ghi page | “Nhanh hơn” | Crash gây mất changes; transaction apply + cursor |
| Full resync xóa tất cả tables | “Đơn giản nhất” | Mất local drafts/outbox và pending attachments |
| Android/iOS cùng cursor nhưng count khác | “Cursor luôn sai” | Kiểm tra filter, migration, update/delete apply và pending local |
| Cùng count nhưng khác revision N-002 | “Hai bản đã đồng bộ” | Server projection/draft revisions chưa khớp |
| Đồng hồ iPhone nhanh 1 giờ | “iOS sync mới hơn” | Timestamp client không thay server revision/cursor |
| Backend báo accepted 9 attempts | “9 writes được commit” | Accepted unique ops chỉ 8, một conflict, một retry |
| Một DELETE không giảm count | “DELETE lỗi” | Có thể record đã tombstoned, filter khác, delete idempotent |
| Một UPDATE tăng row count | “UPDATE tạo bản mới” | Schema có version rows; active projection phải unique theo noteId |
| iOS background task chưa chạy | “iOS mất dữ liệu” | Local persistence và OS scheduling là hai chuyện khác |
| Worker Android chạy với token B khi A logout | “Không sao vì đều là app” | Vi phạm account ownership; cần session fence/lease |
| Tạo PDF xuất báo cáo sync rồi xóa file pending | “Không còn cần file nữa” | File nguồn chưa ACK phải được giữ theo retention |

## 18. So sánh Android và iOS: cùng bất biến, khác lifecycle

| Khía cạnh | Android native | iOS native | Hợp đồng chung |
|---|---|---|---|
| Local persistent store | Room/SQLite | SwiftData, Core Data, SQLite | Unique noteId/accountScope, transaction |
| Hiển thị state | Compose Flow/StateFlow | SwiftUI observation/store | Count dựa trên repository, không UI cell |
| Sync foreground | Coroutine/Repository | async/await/actor | Retry same operation, ACK check |
| Background scheduling | WorkManager; constraints/backoff | BGTaskScheduler theo OS; background URLSession cho transfer phù hợp | Không hứa lịch cố định |
| HTTP client | Retrofit/OkHttp | URLSession | TLS/auth/conditional requests/idempotency |
| Crash recovery | Room outbox + worker reschedule | Persistent outbox + launch/background opportunity | Không mất pending intent |
| Concurrency | Room transaction, Mutex/dispatcher, worker lease | Actor/context, task cancellation, persisted lease | Không ghi ACK stale |
| Deletion | Tombstone trong Room | Tombstone/persistent model | Active count không tính deleted |
| Logging | Logcat/test telemetry | OSLog/test telemetry | Không lộ token/body riêng tư |
| UI accessibility | TalkBack, font scaling | VoiceOver, Dynamic Type | State and count có nhãn rõ |

### 18.1. Đừng ép hai nền tảng phải dùng chung một lịch nền

Một bài kiểm thử kết thúc khi **cả hai đã hội tụ theo backend snapshot** không nên bắt buộc “Android và iOS phải tự khởi động sync trong vòng 10 giây”. OS quyết định cấp lượt background khác nhau. Với dự án có yêu cầu thời gian phản hồi ngắn, cần test riêng khả năng foreground/push notification/backend architecture và công bố giới hạn.

### 18.2. Khác biệt trong quản lý bộ nhớ không làm đổi count

Compose LazyColumn và SwiftUI List có thể chỉ render một phần danh sách. Kích thước mảng đang hiển thị/viewport không phải số ghi chú trong store. Khi số bản ghi lên hàng chục nghìn, repository nên cung cấp aggregate count, pagination state và cursor có phạm vi thay vì fetch tất cả rows chỉ để vẽ counter.

### 18.3. Khi nào nên cân nhắc đa nền tảng?

Trong một dự án Android/iOS native, **sync protocol, validation, operation ID, conflict policy và test fixtures** có thể chia sẻ ở cấp đặc tả dù UI/SDK được viết riêng. Nếu cần lựa chọn Kotlin Multiplatform hoặc framework khác, hãy cân nhắc phạm vi code có thể dùng chung, hỗ trợ SQLite/networking, lifecycle và nguồn lực kiểm thử. **Không bỏ qua phần native OS scheduling/permission/storage** chỉ vì logic business được dùng chung; các bất biến về ID/revision/ACK vẫn là yêu cầu của backend và dữ liệu.

## 19. Ma trận kiểm thử hai ứng dụng native sau lỗi mạng

Các test dưới đây là **kế hoạch**, chưa có kết quả thực thi. Chỉ ghi `PASS` sau khi quan sát được expected với bằng chứng; `FAIL` khi đã chạy mà sai; `BLOCKED` nếu thiếu backend fault hook, thiết bị hoặc quyền kiểm thử; `N/A` khi có lý do không áp dụng. Test dùng **dữ liệu giả**, không dùng ghi chú/ảnh/tài khoản cá nhân.

| Mã | Điều kiện/thao tác | Kết quả mong đợi | Bằng chứng chính |
|---|---|---|---|
| **NBK-01** | Seed backend N-001..N-012 | Server có 12 active và cursor c100 theo fixture | Server snapshot |
| **NBK-02** | Android/iOS tải baseline | Mỗi app 12 active, outbox 0, cùng c100 | Room/iOS store |
| **NBK-03** | Android offline tạo A-013..A-015 | Android local visible 15 trước delete; server vẫn 12 | Local IDs |
| **NBK-04** | Android offline xóa N-003 | Android local visible **14**, pending 4 nếu chưa UPDATE | Local projection |
| **NBK-05** | Android offline UPDATE N-002 | Visible vẫn 14, pending đạt **5** | Outbox + note revision |
| **NBK-06** | iOS offline tạo I-016/I-017 | iOS local visible 14 trước delete; server 12 | Swift local store |
| **NBK-07** | iOS offline xóa N-004 | iOS visible **13**, pending 3 trước UPDATE | Local IDs |
| **NBK-08** | iOS offline UPDATE N-002 | Visible 13, pending đạt **4** | Outbox |
| **NBK-09** | Offline cả hai chưa có request tới server | Server vẫn 12, không có accepted effect mới | Server audit |
| **NBK-10** | Android CREATE A-013 có ACK | Server 13, op-a-create-13 accepted | Receipt + DB |
| **NBK-11** | Android CREATE A-014 commit rồi mất ACK | Server 14, client ACK_UNKNOWN, chưa mark synced | Backend fault hook |
| **NBK-12** | Android retry A-014 với **cùng op ID** | Server vẫn 14; unique accepted effect 1 | Operation ledger |
| **NBK-13** | Android retry A-014 với operation ID khác (negative test) | Hệ thống phát hiện nguy cơ duplicate; quy trình chuẩn không tự đổi ID | Validation/backend |
| **NBK-14** | Android CREATE A-015 | Server active 15, operation accepted | Server snapshot |
| **NBK-15** | Android DELETE N-003 | Server active 14; tombstone N-003 được phát ra | Change feed |
| **NBK-16** | Android UPDATE N-002 dựa r1 | Server active 14, N-002 lên r2 | Revision |
| **NBK-17** | Sau 5 operations Android | Backend 5 accepted unique; Android pending 0 sau ACK reconciliation | Receipts + outbox |
| **NBK-18** | iOS CREATE I-016 và I-017 | Server active 16, hai IDs riêng | Snapshot |
| **NBK-19** | iOS DELETE N-004 | Server active **15**; tombstone được phát ra | Snapshot + events |
| **NBK-20** | iOS UPDATE N-002 dựa r1 khi server r2 | Precondition fail; iOS conflict=1; active không đổi | HTTP 409/412 contract |
| **NBK-21** | Sau cả hai đợt gửi | Backend accepted **8**, rejected conflict **1** | Unique operation ledger |
| **NBK-22** | Android pull chưa đủ trang | Không báo đã đối soát hoàn tất; cursor chỉ tới trang đã commit | Cursor record |
| **NBK-23** | iOS pull chưa đủ trang | Tương tự Android; không kết luận count sai trước khi đủ cursor | Cursor record |
| **NBK-24** | Hai app pull đủ tới snapshot cuối | Server=Android=iOS=**15 active** | Same snapshot + counts |
| **NBK-25** | Kiểm tra tập 15 ID sau pull | Đúng 10 ID N còn active + 3 A + 2 I | Set diff |
| **NBK-26** | Giữ N-003 trên một app dù đã có tombstone | Test phát hiện ID sai dù count có thể bằng | Tombstone + set diff |
| **NBK-27** | Hai app có cùng count nhưng khác ID | Báo mismatch, không PASS chỉ dựa COUNT | Pure set test |
| **NBK-28** | iOS đã pull remote N-002 r2 nhưng còn draft local | Conflict không bị ghi đè, iOS unsynced=1 | Conflict bundle |
| **NBK-29** | Android WorkManager SUCCEEDED nhưng còn operation chưa ACK (negative) | UI vẫn báo pending, không synced giả | Repository state |
| **NBK-30** | iOS BGTask hoàn tất nhưng còn conflict | UI vẫn báo needs-review, không synced giả | Swift store |
| **NBK-31** | Mất mạng **trước** khi gửi CREATE | Server không có accepted effect; local pending còn | Fault hook + outbox |
| **NBK-32** | Timeout **sau** server commit | Local ACK_UNKNOWN, không xóa/create ID mới | Server/client logs |
| **NBK-33** | App chết sau local commit, trước enqueue | Outbox còn; có đường chạy lại | Process death |
| **NBK-34** | App chết sau backend ACK, trước local ACK commit | Retry/reconcile same ID; server không nhân đôi | Fault injection |
| **NBK-35** | App chết giữa apply page change feed | Cursor không advance nếu transaction chưa commit | DB fault injection |
| **NBK-36** | Pull lại cùng trang changes | Không tạo duplicate note; tombstone/idempotent upsert đúng | Local unique keys |
| **NBK-37** | Trang cuối có hasMore=false | Chỉ lúc đó kết luận đã nhận đủ tới cursor tương ứng | Change feed |
| **NBK-38** | Backend trả cursor expired | Full reconcile không xóa pending local draft/outbox | Recovery |
| **NBK-39** | Bỏ sót một trang UPSERT A-015 | Đối soát ID và cursor phát hiện sai | Snapshot diff |
| **NBK-40** | Backend trả lỗi 401/403 | Không dùng token account khác, giữ/chặn local theo policy | Auth integration |
| **NBK-41** | A logout, B login trước ACK A | Callback A không sửa data/cursor B | Session fence |
| **NBK-42** | Cùng note ID xuất hiện hai physical rows | Unique key/schema hoặc test phát hiện duplicate | DB constraint |
| **NBK-43** | Một UPDATE bị tính như CREATE | Active count sai bị phát hiện; event count phân biệt | Projection |
| **NBK-44** | Một DELETE được retry cùng ID | Không trừ active hai lần; tombstone giữ đúng | Server idempotency |
| **NBK-45** | Kết quả idempotency key được dùng với payload mới | Backend từ chối mismatch, client không giả nhận ACK | Protocol |
| **NBK-46** | N-002 conflict được user giải quyết | Operation mới được ACK; active vẫn 15, server revision cập nhật | Merge + receipt |
| **NBK-47** | ACK của localRevision r7 đến khi có r8 | Không mark r8 synced; r8 vẫn pending | Conditional DB commit |
| **NBK-48** | Device clock iOS lệch 1 giờ | Cursor/operation ID mới là căn cứ, không dùng local time quyết định | Clock test |
| **NBK-49** | Android OS trì hoãn WorkManager khi vào nền | Data/outbox còn; không áp SLA không được OS đảm bảo | Android device |
| **NBK-50** | iOS user force-quit trước một BG task | Không hứa nền tự chạy; local store tồn tại và sync khi có cơ hội | iPhone device |
| **NBK-51** | Khởi động lại cả hai sau hội tụ | 15 active giữ nguyên, cursor/outbox/conflict persist | Device restart |
| **NBK-52** | Log/báo cáo kiểm thử có token hoặc nội dung riêng tư (negative) | Quy trình bảo vệ dữ liệu phát hiện và loại bỏ secret | Privacy audit |

### 19.1. Cách tổ chức test theo mức ưu tiên

Trước hết chạy `NBK-01..12`, `NBK-15..28` để xác minh số liệu, conflict và mất ACK; tiếp theo chạy `NBK-33..38` để kiểm tra crash/cursor; cuối cùng thực hiện device tests `NBK-49..51`. Đây là **trình tự ưu tiên đề xuất**, không phải lời khẳng định đã thực thi. Nếu test framework không cho tiêm lỗi sau server COMMIT, ghi `BLOCKED` cho `NBK-11/12/32/34` thay vì giả lập một lỗi khác rồi báo PASS.

### 19.2. Kiểm tra mọi số liệu ở các checkpoint

| Nhóm checkpoint | Công thức/đầu ra cần khớp |
|---|---|
| Ban đầu | Server=Android=iOS=12 |
| Android offline, đã đủ 5 ops | Android=12+3−1=14; outbox=5 |
| iOS offline, đã đủ 4 ops | iOS=12+2−1=13; outbox=4 |
| Sau Android server ACK 5 ops | Server=12+3−1=14 |
| Sau iOS được chấp nhận 3 ops | Server=14+2−1=15 |
| Retry A-014 | Delta=0 đối với retry same operation ID |
| UPDATE của Android và conflict của iOS | Delta=0; nhưng iOS conflict=1 |
| Sau full pull cả hai | Active=15/15/15; unique IDs đúng |
| Sau xử lý conflict N-002, không create/delete thêm | Active vẫn 15; có revision mới/ACK theo domain policy |

**Bẫy số liệu:** `NBK-04` mô tả Android có **4 operation** sau 3 creates + 1 delete, còn `NBK-05` đạt 5 khi thêm update. Tương tự iOS có 3 sau 2 creates + 1 delete, và 4 khi thêm update. Không cộng đôi các trạng thái trung gian.

### 19.3. Biểu mẫu báo cáo một ca test

```text
Test ID: NBK-11
Run/fixture ID: nbs-fixture-01
App: Android native, [version/build/variant]
OS/device: [API level, model, emulator vs real]
Account scope: test-A
Server initial snapshot: 12 active, cursor c100
Operation: op-a-create-14; noteId A-014
Fault location: AFTER backend COMMIT, BEFORE client receives ACK

Expected:
  Backend A-014 exists once; active count 14 at checkpoint T4.
  Accepted unique operation op-a-create-14 count = 1.
  Android records ACK_UNKNOWN, does not mark synced.
  Retry reuses same operationId/noteId/payload.
  After retry, backend active still 14 before later operations.

Actual:
  [record observed server transaction/receipt]
  [record local outbox and HTTP error class]
  [record retry correlation and counts]

Result: PASS / FAIL / BLOCKED / N/A
Evidence:
  [sanitized server event IDs, local operation logs, DB checks]
  [no tokens, private notes, raw PII or signed URLs]
```

Thời gian trong log phải có timezone và nguồn (server/client), nhưng không dùng khác biệt giờ để quyết định operation nào thật sự được server nhận.

## 20. Bài thực hành tổng hợp: chứng minh 15 bản ghi và một conflict

### 20.1. Đề bài

Nhóm phát triển **hai ứng dụng Sổ tay native** cần kiểm tra tính nhất quán sau một đợt làm việc offline. Backend thử có thể seed dữ liệu, cung cấp change feed có cursor và inject lỗi **drop response sau COMMIT**. Cả Android và iOS dùng **cùng một tài khoản test A**, không dùng dữ liệu production.

Dữ kiện bắt buộc:

- T0: Backend có `N-001..N-012`, tất cả active, revision của mỗi note r1, snapshot cursor `c100`. Android và iOS đều có 12 active, cursor c100, outbox rỗng.
- Android offline: tạo `A-013/A-014/A-015`; cập nhật `N-002` dựa r1; xóa `N-003`. Có đúng **5 pending operations**, local visible **14**.
- iOS offline: tạo `I-016/I-017`; cập nhật `N-002` dựa r1; xóa `N-004`. Có đúng **4 pending operations**, local visible **13**.
- Android sync trước. Backend đã commit CREATE A-014 nhưng response bị cố ý đánh rơi; Android nhận timeout và thử lại bằng **cùng op-a-create-14**.
- Backend chấp nhận cả 5 operations Android. Trong đó UPDATE N-002 tăng revision lên r2; DELETE N-003 tạo tombstone.
- iOS sync sau; backend chấp nhận 2 CREATE và DELETE N-004, nhưng UPDATE N-002 dựa r1 bị chặn vì server đã r2.
- Hai app được phép pull toàn bộ change feed tới cùng snapshot cuối `c108` của fixture, với giả định backend phát đúng một event cho mỗi accepted operation trong bài.

**Yêu cầu:** giải thích tại sao server active cuối phải là 15, hai app có thể có active 15 sau pull nhưng iOS chưa “đồng bộ toàn bộ”, và vì sao hai requests CREATE A-014 chỉ tạo một note logic trên server.

### 20.2. Nhiệm vụ triển khai

1. Xây **test fixture** seed 12 ghi chú có IDs ổn định, metadata accountScope, revision và cursor. Có hàm reset riêng môi trường test để mỗi lần chạy bắt đầu từ T0; không reset production.
2. Trên Android, tạo `NoteEntity`/`SyncOperationEntity` hoặc schema tương đương và local transaction cho create/update/delete. Chạy query visible count, pending count và danh sách IDs.
3. Trên iOS, triển khai schema tương đương trong SwiftData/Core Data/SQLite; tập trung semantics, không bắt buộc cùng code/UI với Android.
4. Hai app lưu operations offline **trước khi** enqueue/schedule worker. Xác minh Android 14/5 và iOS 13/4, server 12.
5. Dùng backend test hook làm rơi ACK của đúng `op-a-create-14` sau COMMIT. Chụp log server accepted effect và client ACK_UNKNOWN.
6. Buộc Android retry với **cùng operation ID, note ID và payload**. Chứng minh backend accepted unique operation chỉ 1 và count không tăng khi retry.
7. Kiểm tra server sau 5 operations Android: 14 active; sau 3 operations iOS được chấp nhận: 15 active. N-003/N-004 không còn active.
8. Cho iOS gửi UPDATE N-002 dựa r1, xác minh stale revision và lưu **conflict bundle**; không xóa draft và không thêm note ID.
9. Pull change feed đủ trang với cursor trong cùng local transaction. Tiêm lỗi trước cursor commit, rồi thử lại trang để chứng minh idempotent apply.
10. Trên cả hai app, so tập 15 active IDs; chạy negative test “count vẫn 15 nhưng thiếu A-015, thừa N-003” để chứng minh đối soát set bắt lỗi.
11. Kiểm tra operation history: backend accepted unique=8; Android accepted=5, iOS accepted=3, iOS conflict=1. Ghi số request attempts riêng, không cộng retry thành accepted effect.
12. Thử process death: sau local save/trước enqueue, sau backend commit/trước ACK, và giữa apply changes/cursor; đọc lại repository sau restart.
13. Giải quyết N-002 theo một quy tắc nghiệp vụ đã được phép, tạo **merge operation mới** với base revision hiện hành, nhận ACK mới; số active cuối vẫn 15.
14. Đưa cả hai ứng dụng vào background và ghi nhận hành vi WorkManager/BGTaskScheduler thật; không yêu cầu OS chạy đúng một khoảng thời gian cố định.
15. Bổ sung kiểm thử account switching: A logout, B login; worker/callback A không được ghi/chuyển sang dùng token B.
16. Xuất **hai bảng kết quả**: (a) active IDs/count/tombstones/cursor, (b) history operations/attempts/ACK/conflicts. Ghi rõ PASS/FAIL/BLOCKED/N/A, build/OS/thiết bị và bằng chứng đã lọc dữ liệu nhạy cảm.

### 20.3. Đáp án đối chiếu: các con số

| Câu hỏi | Đáp án theo dữ kiện |
|---|---|
| Server có bao nhiêu ghi chú tại T0? | **12 active** |
| Android offline có bao nhiêu ghi chú đang hiển thị? | **14 = 12 + 3 − 1** |
| Android có bao nhiêu operations chưa ACK trước sync? | **5 = 3 CREATE + 1 UPDATE + 1 DELETE** |
| iOS offline có bao nhiêu ghi chú đang hiển thị? | **13 = 12 + 2 − 1** |
| iOS có bao nhiêu operations chưa ACK trước sync? | **4 = 2 CREATE + 1 UPDATE + 1 DELETE** |
| Sau Android được backend chấp nhận đầy đủ? | **14 active** |
| Sau iOS nhận ACK cho 2 CREATE + 1 DELETE? | **15 active** |
| CREATE A-014 có bao nhiêu attempt? | **2 attempts** theo fault fixture |
| CREATE A-014 tạo bao nhiêu hiệu ứng accepted? | **1** vì idempotency |
| Backend có bao nhiêu unique accepted operations? | **8** |
| iOS còn bao nhiêu operation xung đột? | **1**, UPDATE N-002 |
| Server, Android, iOS sau pull đầy đủ? | **15 / 15 / 15 active** |
| Số active khi giải quyết xong UPDATE N-002? | Vẫn **15**, nếu không có CREATE/DELETE khác |

**Lưu ý:** từ “Android có pending 0 sau T7” chỉ đúng **sau khi** nó đã nhận hoặc đối soát mọi ACK, bao gồm A-014 bị mất response ban đầu. Tại T4, không được đánh dấu A-014 synced khi client chưa có bằng chứng receipt.

### 20.4. Mẫu báo cáo cuối của bài

```text
NATIVE NOTEBOOK RECONCILIATION — TEST RUN [ID]

Platforms:
  Android: [package, build variant, version, API, device]
  iOS:     [bundle ID, build, iOS version, device]
Backend:  [test environment, API version, fixture ID]
Scope:    [test account/tenant/notebook only]

BASELINE
  cursor: c100
  server active: 12
  android active: 12
  ios active: 12

OFFLINE CHECKPOINT
  android active=14, pending=5
  ios active=13, pending=4
  server active=12

FAULT-INJECTED ACK LOSS
  operationId: op-a-create-14
  backend accepted effect: 1
  client attempts: 2
  client status before retry: ack_unknown
  after retry: matching receipt

FINAL AFTER FULL PULL
  agreed snapshot cursor: c108 [fixture-specific]
  server active: 15
  android active: 15
  ios active: 15
  ID set match: [PASS / FAIL / BLOCKED]
  tombstones: N-003, N-004
  accepted unique operations: 8
  android outstanding operations: 0
  ios conflict operations: 1 (N-002)
  all local intents synced: NO

EVIDENCE
  backend receipts/event log: [links/internal test IDs]
  android Room counts/cursor/operations: [sanitized evidence]
  ios persistent store counts/cursor/operations: [sanitized evidence]
  lost ACK test hook: [server-side confirmation]
  device lifecycle/fault injection: [actual details]

Result: PASS / FAIL / BLOCKED / N/A, with reasons per assertion
No auth token, private note text, real email, or raw signed URL.
```

Một báo cáo tổng thể có thể nói **“count và identity đã hội tụ, nhưng còn một conflict cần giải quyết”**. Không đánh dấu kết quả “all synced” là PASS khi `op-i-update-02` còn chưa được server chấp nhận.

## 21. Câu hỏi tự kiểm tra

1. Vì sao Android 14 và iOS 13 khi cùng offline từ baseline 12 **không tự động** chứng minh một ứng dụng sai?
2. Khác biệt giữa `serverActiveCount`, `localVisibleCount`, `localRowCount` và `unsyncedOperationCount` là gì?
3. Vì sao CREATE/UPDATE/DELETE đều có thể tạo change event nhưng chỉ CREATE/DELETE thông thường làm thay đổi active count?
4. Nếu server đã commit CREATE A-014 rồi response mất, Android có được tạo một note ID/operation ID mới khi retry không?
5. Khi retry cùng ID, backend cần giữ thông tin gì để trả receipt và tránh hiệu ứng thứ hai?
6. Vì sao “gửi hai lần” không đồng nghĩa “server tạo hai ghi chú”?
7. Tính tổng active sau 5 CREATE, 2 DELETE trên baseline 12. Vì sao UPDATE N-002 không làm tăng tổng?
8. Vì sao hai tập note ID có thể đều có 15 phần tử nhưng vẫn khác nhau?
9. Khi N-003 đã có tombstone, client còn giữ row local thì query nào phải loại nó khỏi active count?
10. Nếu Room đã apply changes nhưng chưa lưu cursor và app chết, retry page cần có tính chất gì?
11. Nếu cursor được advance trước khi commit changes, điều gì có thể xảy ra khi app crash?
12. Vì sao một full resync không nên xóa sạch outbox hoặc bản nháp chưa ACK?
13. Khi iOS UPDATE N-002 dựa r1 trong lúc server r2, app cần làm gì với nội dung local?
14. Có thể nói “tất cả đã đồng bộ” khi hai app cùng có 15 active nhưng iOS còn một conflict không?
15. ACK của một UPDATE localRevision 7 có thể làm localRevision 8 thành synced không?
16. Vì sao WorkManager `SUCCEEDED` hoặc BGTask hoàn tất chưa đủ để kết luận backend đã ACK tất cả operation?
17. Trong báo cáo đối soát, cursor và operation ID giúp gì khi đồng hồ hai điện thoại lệch nhau?
18. Nếu server từ chối 403, có nên dùng access token tài khoản khác để đồng bộ operation cũ không?
19. Với iOS bị user force-quit, có thể bảo đảm background sync sẽ chạy trong một thời hạn cố định không?
20. Backend có 8 accepted operations và 1 rejected conflict, vậy tổng 9 operation có nghĩa server có 9 ghi chú mới không? Vì sao?
21. Khi nào nên so count, khi nào nên so tập note IDs và khi nào nên so revision/content digest?
22. Vì sao test mất ACK cần hook **sau COMMIT** thay vì chỉ bật airplane mode trước khi gửi?
23. Nếu một ứng dụng dùng filter archived khác ứng dụng kia, con số active có so trực tiếp được không?
24. Tại sao một lượt đồng bộ có thể có HTTP 200 nhưng vẫn không được đánh dấu synced nếu receipt không khớp `operationId`?

## 22. Checklist bàn giao bài native Sổ tay

- [ ] Android và iOS có **cùng định nghĩa** active, tombstone, pending, conflict và server ACK.
- [ ] Mỗi note ID ổn định qua offline và retry; database có unique constraint theo scope.
- [ ] Mỗi operation có ID bất biến, payload và base revision được quản lý.
- [ ] User Save offline commit note + outbox trong local transaction trước khi báo Saved.
- [ ] Server thực thi authorization, revision precondition và idempotency.
- [ ] Test mất ACK xảy ra **sau commit** và retry dùng cùng operation ID/note ID/payload.
- [ ] Không cộng HTTP attempts hoặc change events thành active record count.
- [ ] Apply change page và advance cursor trong cùng local transaction.
- [ ] Cursor hết hạn có lối full reconcile **không xóa pending local data**.
- [ ] Query active loại tombstone và lọc đúng account/notebook.
- [ ] Có bước so **tập ID**, không chỉ COUNT.
- [ ] Đối soát revision/content sau khi count khớp; conflict N-002 vẫn giữ local draft.
- [ ] Không đánh dấu localRevision mới là synced bởi ACK cho revision cũ.
- [ ] Android WorkManager/iOS scheduler không bị hiểu là server ACK.
- [ ] Callback cũ bị chặn bằng accountScope/session lease, không dùng nhầm token tài khoản khác.
- [ ] Test system process death, network timeout và background constraints trên thiết bị khi áp dụng.
- [ ] Lịch sử sync và báo cáo test không chứa token, private notes, signed URLs hoặc PII.
- [ ] Mỗi assertion có PASS/FAIL/BLOCKED/N/A dựa trên quan sát thật; không gộp tất cả thành một nhãn “đã sync”.

**Kết luận:** đối chiếu hai ứng dụng Sổ tay native sau lỗi mạng không chỉ là nhìn **Android và iOS cùng hiển thị bao nhiêu ghi chú**. Hãy xác định cùng account/filter/cursor, giữ local outbox và ID ổn định, kiểm tra backend accepted effects và idempotency sau mất ACK, áp dụng change feed/tombstone bằng transaction, rồi so **số active, tập note IDs, server revisions và trạng thái từng operation**. Với bộ dữ kiện trong bài, kết quả đúng sau đủ pull là **12 + 3 + 2 − 1 − 1 = 15 ghi chú active** ở server, Android và iOS; đồng thời **iOS vẫn còn một UPDATE N-002 cần giải quyết**. Chỉ khi hai loại kết luận — hội tụ dữ liệu và hoàn tất ý định người dùng — đều có bằng chứng thích hợp mới được tuyên bố đồng bộ thành công toàn diện.






