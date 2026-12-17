# Phát hiện xung đột và lựa chọn quy tắc hợp nhất phù hợp nghiệp vụ

Một ứng dụng **offline-first** cho phép người dùng đọc và sửa dữ liệu trên thiết bị ngay cả khi mạng biến mất. Nhưng nếu nhân viên A chỉnh sửa báo cáo trên Android trong lúc người quản lý B sửa cùng báo cáo trên iPhone, điều gì xảy ra khi cả hai có mạng trở lại? Chỉ gửi bản ghi mới nhất từ client lên server có thể làm mất bản sửa của người còn lại. Chỉ lấy bản server mới nhất về thiết bị cũng có thể ghi đè nháp người dùng đã lưu ngoại tuyến. Đó là bài toán **phát hiện xung đột** và **lựa chọn quy tắc hợp nhất phù hợp nghiệp vụ**.

Bài thuộc chương **Thiết kế ngoại tuyến** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và công việc nền, đồng thời đánh giá giải pháp đa nền tảng. Bài tập trung vào giao thức và chính sách dữ liệu **giống nhau về semantics trên hai nền tảng**, còn Android Room/WorkManager và iOS SwiftData/Core Data/SQLite, URLSession/BGTaskScheduler chỉ là công cụ thực thi theo OS.

**Nguyên tắc trọng tâm:** phát hiện rằng dữ liệu đã thay đổi **không có nghĩa** biết nên lấy phiên bản nào. Một merge đúng phải đồng thời giữ được **ý định người dùng, quyền truy cập, quan hệ nhân quả, các ràng buộc nghiệp vụ và khả năng kiểm toán**. Không chọn “last write wins” hay “cộng hai giá trị” theo thói quen mà chưa biết dữ liệu biểu diễn điều gì.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **local save**, **pending sync**, **server ACK**, **concurrent edits**, **conflict detection**, **conflict resolution** và **business validation**.
2. Thiết kế cơ chế **optimistic concurrency control** bằng server revision/opaque ETag và precondition HTTP, tránh ghi đè mất dữ liệu.
3. Giải thích khi nào có thể dùng **field-wise merge**, **three-way merge** (base/local/remote), **last writer wins**, **append-only events**, **set union**, **domain operation merge** hoặc **CRDT**, và khi nào cần người dùng xác nhận.
4. Nhận diện xung đột khó: **delete vs update**, **approve vs edit**, **đính kèm trùng**, **thay đổi quyền**, **số liệu tồn kho**, **đơn hàng/tiền** và **các thao tác không giao hoán**.
5. Lưu bền vững bản gốc làm căn cứ (base), bản sửa local và outbox; xử lý retry, idempotency, lỗi 409/412, server revision và xung đột đến muộn.
6. Xây kiến trúc Android/iOS giữ giao diện tương tác khi offline, không cho callback từ tài khoản/phiên cũ cập nhật dữ liệu phiên mới.
7. Tạo giao diện giải quyết xung đột hiển thị rõ **cả hai thay đổi**, lưu được lựa chọn, có đường quay lại và tránh nói “Đã đồng bộ” trước khi backend xác nhận.
8. Kiểm thử các tình huống nhiều thiết bị, mạng chập chờn, lệch đồng hồ, retry trùng, xóa/sửa đồng thời và migration schema.

## 2. Tình huống xuyên suốt: hai thiết bị cùng sửa nhật ký công việc

Ứng dụng **Nhật ký công việc** dùng trên Android và iOS quản lý công việc `CV-101`. Một nhân viên hiện trường (A) và quản lý (B) có quyền chỉnh sửa một số trường theo chính sách server. Các dữ liệu ví dụ được chốt riêng cho bài:

| Trường | Server tại revision 12 (*base*) | Android A sửa offline | iOS B sửa online |
|---|---|---|---|
| `title` | “Kiểm tra máy bơm” | “Kiểm tra máy bơm số 2” | Không đổi |
| `notes` | “Đã kiểm tra van” | Không đổi | “Đã kiểm tra van và áp suất” |
| `priority` | `normal` | `high` | `urgent` |
| `checklist` | `{van}` | Thêm `ống dẫn` | Thêm `cảm biến` |
| `approvalStatus` | `draft` | Không đổi | Chuyển `approved` sau quy trình phê duyệt |
| `serverRevision` | `12` | Base vẫn là 12, chưa được server ACK | Server phát sinh revision 13 |

Theo giả định thử nghiệm:

- A đã **lưu thành công trên Android** trong Room/local store và có một pending operation. A chưa có server ACK, nên UI ghi **“Đã lưu trên thiết bị · Chờ đồng bộ”**.
- B có mạng, gửi chỉnh sửa hợp lệ và server commit revision **13**. Đây là “remote” khi A kết nối lại.
- A gửi thay đổi dựa trên revision 12. Backend từ chối precondition vì revision hiện hành là 13. App **không xóa bản sửa A**, tải revision 13 và thực hiện quyết định theo từng trường/quy tắc nghiệp vụ.
- Cấu hình quyền sửa sau khi một báo cáo `approved` do backend định nghĩa; theo giả định bài, **không tự sửa báo cáo đã approved** mà phải tạo yêu cầu thay đổi hoặc xin mở lại báo cáo.

**Điểm cần thấy ngay:** `title` do A sửa và `notes` do B sửa là hai trường độc lập **nếu** báo cáo còn được phép sửa. Nhưng `priority` bị cả A/B sửa khác nhau, nên có **xung đột cùng trường**. `checklist` có thể hợp nhất các thao tác *thêm mới* nếu định danh phần tử ổn định; còn chuyển sang `approved` có thể **chặn cả việc tự hợp nhất các trường còn lại** vì quy tắc nghiệp vụ mạnh hơn một phép merge kỹ thuật.

Không dùng những thay đổi minh họa này như dữ liệu chung của dự án; API và quy tắc phê duyệt thực tế cần được định nghĩa bởi backend/product.

### 2.1. Các khái niệm trong tình huống

- **Base:** snapshot từ server mà A đã tải và dùng làm điểm xuất phát, revision 12.
- **Local:** trạng thái/ý định chỉnh sửa của A, đã commit trên thiết bị nhưng chưa được server chấp nhận.
- **Remote:** trạng thái hiện tại trên server, revision 13 do B chỉnh sửa.
- **Concurrent logical changes:** hai thay đổi đều bắt nguồn từ base cũ và chưa được tuần tự hóa theo cùng một quy trình; không nhất thiết chạy cùng một mili-giây.
- **Conflict candidate:** server thấy precondition không còn khớp hoặc app phát hiện thay đổi cạnh tranh.
- **Resolved change:** quyết định merge được tạo với base/version mới; **chưa synced** cho tới khi server ACK lần gửi tiếp theo.

## 3. Offline-first cần bảo đảm điều gì?

| Yêu cầu | Điều đúng | Điều phải tránh |
|---|---|---|
| Local-first UX | Sửa và đọc local ngay khi offline | Khóa toàn bộ form chỉ vì không có mạng |
| Không mất dữ liệu | Thay đổi người dùng đã lưu nằm trong kho bền vững | Chỉ giữ nội dung trong ViewModel/SwiftUI @State |
| Không ghi đè người khác | Gửi kèm base revision/precondition | PUT/PATCH không version và dùng server response làm “bản cuối” mù quáng |
| Đồng bộ cuối cùng | Retry/reconcile khi OS cho chạy và điều kiện phù hợp | Hứa chính xác số giây sẽ hoàn tất |
| Giải quyết theo nghiệp vụ | Quy tắc từng loại dữ liệu được định nghĩa, kiểm tra và audit | Áp LWW cho mọi trường |
| Khả năng kiểm toán | Biết ai sửa, lúc nào, dựa trên base nào và quyết định merge gì | Chỉ lưu một cờ `hasConflict` không có context |
| Cách ly tài khoản | Pending A không gửi bằng token B | Lấy “token hiện tại” không kiểm tra owner |
| Bảo vệ quyền | Server xác minh quyền/trạng thái ở **thời điểm commit** | Tin client rằng người dùng vẫn được phép sửa sau khi offline |

Một ứng dụng offline-first **không nhất thiết đồng bộ mọi thao tác tùy ý**. Nhiều nghiệp vụ cho phép tạo nháp ngoại tuyến nhưng **không** cho phê duyệt/thu tiền/chuyển quyền khi chưa xác minh với server. Khả năng làm việc offline cần được xác định riêng cho từng hành động.

## 4. Xung đột kỹ thuật khác với xung đột nghiệp vụ

### 4.1. Xung đột kỹ thuật

Hai bản sửa **cùng một tài nguyên** dựa trên revision khác nhau. Server có thể dùng optimistic concurrency để phát hiện thay đổi giữa lúc client đọc và ghi.

Ví dụ:

```text
Server: CV-101, revision = 12
Client A (offline): chỉnh priority, baseRevision = 12
Client B (online): chỉnh notes, commit revision = 13
Client A (online lại): gửi update nếu revision == 12
Server: revision 13 != 12 -> REJECT STALE PRECONDITION
```

Một precondition mismatch **chưa chứng minh** có xung đột nội dung cần người dùng giải quyết; có thể B chỉ sửa một trường độc lập và việc merge là hợp lệ sau kiểm tra domain.

### 4.2. Xung đột ngữ nghĩa

Hai thay đổi có thể không cùng trường nhưng **không được cùng tồn tại**.

Ví dụ: A sửa checklist của báo cáo, B phê duyệt báo cáo và khóa chỉnh sửa. Dù checklist và `approvalStatus` khác trường, server phải chặn thay đổi muộn vào báo cáo đã approved theo quy tắc sản phẩm.

Ngược lại, hai thiết bị đều thêm hai ghi chú độc lập vào timeline có thể **không** xung đột nếu timeline là tập sự kiện append-only có ID riêng, kể cả server revision của aggregate đã thay đổi.

### 4.3. Xung đột về quyền

Trong lúc offline, một tài khoản có thể bị thu hồi quyền hoặc được chuyển sang bộ phận khác. Một thay đổi từng hợp lệ **khi được nhập** không nhất thiết hợp lệ **khi server nhận**. App giữ nháp và giải thích lý do từ chối; **không bypass server authorization** bằng cách sửa baseRevision hay dùng token tài khoản khác.

### 4.4. Xung đột về bất biến miền

Các tình huống như **tồn kho không âm**, **đặt chỗ không trùng**, **số dư**, **duyệt chi có hai cấp**, **trạng thái đã khóa** đòi hỏi server kiểm tra transaction/invariant. Hai phép cộng/trừ có thể tính được trên client mà vẫn sai nghiệp vụ. Một thuật toán merge JSON không thay thế được cơ chế kiểm tra những bất biến này.

## 5. Phát hiện bằng optimistic concurrency và revision

### 5.1. Bản ghi tối thiểu nên có

| Field | Thuộc tính | Mục đích |
|---|---|---|
| `entityId` | ID ổn định | Xác định record, ví dụ `CV-101` |
| `serverRevision` | Token/version do server cấp | Nhận biết snapshot nào đã được client đọc |
| `baseSnapshot` hoặc patch base | Ảnh chụp từ server | So sánh ba chiều khi xung đột |
| `localDraft` | Bản sửa local đã commit | Giữ ý định của người dùng khi offline |
| `operationId` | UUID/ID ổn định mỗi ý định ghi | Retry idempotent, không tạo hiệu ứng trùng |
| `accountScope`/`sessionGeneration` | Chủ sở hữu phiên | Tránh đồng bộ A bằng quyền B |
| `syncState` | pending, sending, conflict, synced, blocked... | Hiển thị trạng thái đúng |
| `resolvedFromRevision` | Revision remote dùng để quyết định merge | Chứng minh quyết định áp dụng cho phiên bản nào |

**Revision do server quản lý** có thể là số tăng dần theo bản ghi hoặc một token opaque; client **không nên tự đoán revision tiếp theo**. Server có thể dùng version theo resource, aggregate hoặc document; cần ghi rõ phạm vi mà revision bao phủ.

### 5.2. API dùng số revision

Ví dụ hợp đồng:

```http
PUT /v1/tasks/CV-101
Authorization: Bearer <token-test>
Content-Type: application/json
Idempotency-Key: op-A-101-r12-1

{
  "baseRevision": 12,
  "patch": {
    "title": "Kiểm tra máy bơm số 2",
    "priority": "high"
  }
}
```

Backend **trong cùng một transaction** phải:

1. Xác thực, phân quyền và kiểm tra workflow state.
2. Tìm record hiện hành và **so sánh baseRevision với revision hiện tại**.
3. Nếu trùng và toàn bộ bất biến miền hợp lệ, áp patch, tăng revision và commit.
4. Nếu không trùng, trả một lỗi xung đột/stale revision theo contract và đủ metadata để client lấy remote an toàn.
5. Quản lý `Idempotency-Key` để request lặp lại sau timeout không tạo hai hiệu ứng.

Backend không được chỉ `SELECT revision` rồi `UPDATE` ngoài transaction/condition, vì hai request có thể cùng đọc revision 12 và cùng ghi revision 13. Có thể dùng conditional update kiểu `UPDATE ... WHERE id = ? AND revision = ?` và kiểm tra affected row count, cùng các kiểm tra domain trong transaction.

**Đoạn HTTP trên là hợp đồng giả định**, không phải API tiêu chuẩn chung cho mọi backend. Header token chỉ là placeholder; không log/commit credential thật.

### 5.3. Dùng ETag và HTTP conditional requests

Khi API dùng HTTP ETag, response có thể cung cấp:

```http
HTTP/1.1 200 OK
ETag: "task-CV-101-v12"
Content-Type: application/json

{"id":"CV-101","title":"Kiểm tra máy bơm","revision":12}
```

Client gửi thay đổi kèm precondition:

```http
PATCH /v1/tasks/CV-101
If-Match: "task-CV-101-v12"
Idempotency-Key: op-A-101-01
Content-Type: application/merge-patch+json

{"title":"Kiểm tra máy bơm số 2"}
```

Nếu ETag không còn khớp, API theo semantics HTTP có thể trả:

```http
HTTP/1.1 412 Precondition Failed
ETag: "task-CV-101-v13"
```

Một API có thể dùng **409 Conflict** cho xung đột miền hoặc sử dụng body riêng nêu `currentRevision`. **412** là kết quả precondition HTTP không thỏa; **409** là mã có phạm vi khác, thường dùng cho conflict với trạng thái hiện tại của tài nguyên. Không giả định 409/412 luôn đồng nghĩa hoặc luôn chứa đủ remote snapshot. Nếu API yêu cầu request có điều kiện, có thể dùng **428 Precondition Required** theo contract.

**Điểm quan trọng về ETag:**

- ETag là **opaque entity-tag do server cấp**. Client không trích số version từ chuỗi hoặc tự chế ETag.
- `If-Match` sử dụng **strong comparison**; một ETag yếu với tiền tố `W/` không thỏa strong comparison cho semantics này. Thiết kế API cần cung cấp validator phù hợp.
- ETag phải gắn với **đúng representation/resource**. Nếu PATCH theo trường và các representation khác nhau, backend cần mô tả cách validator ánh xạ tới aggregate.
- Caching ETag/HTTP `If-None-Match` dùng cho đọc có mục tiêu khác `If-Match` dùng để ngăn ghi đè lost update.
- API phải xử lý auth, validation, idempotency, deletion và transaction; ETag **chỉ là một phần** của kiểm soát đồng thời.

### 5.4. Lỗi timeout không phải conflict

Nếu client gửi request với `baseRevision=12`, server commit thành revision 13 nhưng ACK thất lạc, request retry cùng ID có thể thấy serverRevision=13 và nghĩ “bị người khác sửa”. Đây là lý do **idempotency-key phải được kiểm tra như một thao tác đã xử lý**, không coi mọi precondition mismatch sau timeout là một xung đột mới. Server phải trả kết quả đã commit cho operation ID lặp theo hợp đồng và retention window, hoặc cung cấp endpoint reconcile operation.

## 6. Vì sao timestamp của thiết bị không đủ?

Một lựa chọn hấp dẫn là `updatedAt` lớn nhất thắng. Nhưng:

- Thiết bị A có thể đặt giờ nhanh/chậm hàng phút hoặc giờ.
- Thời điểm người dùng bấm Lưu chưa chắc là thời điểm một chỉnh sửa trở thành hợp lệ trên server.
- Timestamp độ phân giải thấp có thể trùng giữa nhiều thay đổi.
- Mạng trì hoãn làm thứ tự nhận request khác thứ tự người dùng thực hiện.
- Một client cố ý hoặc vô ý gửi timestamp tương lai có thể “thắng” vô thời hạn.
- Thứ tự thời gian **không cho biết** hai thao tác có tương thích nghiệp vụ không.

**Kết luận:** đồng hồ client là metadata hiển thị/quan sát, **không dùng làm căn cứ duy nhất của quyền ghi/merge**. Nếu sản phẩm thực sự chọn LWW, cần một thứ tự có kiểm soát (ví dụ server commit sequence hoặc timestamp đáng tin) và chấp nhận được việc mất một số ý định.

### 6.1. Logical clocks có ích nhưng không giải quyết domain

- **Monotonic server revision:** tiện cho một record có nguồn ghi tuần tự ở backend; không biểu diễn đầy đủ quan hệ nhân quả nhiều replica độc lập.
- **Lamport clock:** giúp tạo một thứ tự phù hợp với quan hệ “happens-before” khi được cập nhật theo quy tắc; nhưng `clockA < clockB` **không đủ chứng minh** A đã xảy ra trước B theo nghĩa nhân quả.
- **Vector clock/version vector:** có thể phân biệt “một bản là hậu duệ của bản kia” với “hai bản concurrent”, đổi lại phải lưu/đồng bộ metadata cho mỗi actor/replica và quản lý pruning/dynamic participants.
- **Hybrid logical clock:** kết hợp thời gian vật lý và bộ đếm logic để sắp thứ tự hữu ích; vẫn **không tự xác định** một merge hợp lệ về nghiệp vụ.

Đối với phần lớn app CRUD nhỏ dùng backend trung tâm, **server revision + ETag/precondition + base snapshot** đơn giản và dễ kiểm toán hơn việc tự viết distributed causal metadata. Chỉ cân nhắc version vector/CRDT khi bài toán thực sự có nhiều replica ghi độc lập, offline cộng tác dài hạn và nhóm có năng lực vận hành thuật toán.

## 7. Các kết quả khi đồng bộ cần phân biệt

```mermaid
flowchart TD
    LOCAL["Local commit + pending operation"] --> TRY["Gửi request với base/precondition"]
    TRY --> SERVER{"Backend xử lý"}
    SERVER -->|ACK và revision mới| SYNCED["Synced: cập nhật đúng operation"]
    SERVER -->|Timeout/không có ACK| UNKNOWN["Unknown: giữ pending + idempotency"]
    SERVER -->|Stale revision 409/412| FETCH["Tải remote + base"]
    SERVER -->|401/403/workflow blocked| BLOCKED["Blocked: giữ local, không tự ép merge"]
    UNKNOWN --> RETRY["Reconcile/retry cùng operation ID"]
    RETRY --> TRY
    FETCH --> ANALYZE{"Phân tích thay đổi + domain rules"}
    ANALYZE -->|Merge an toàn| MERGE["Tạo proposal dựa trên remote revision"]
    ANALYZE -->|Không thể tự quyết| UI["Needs review: user/owner giải quyết"]
    MERGE --> REBASE["Gửi precondition của remote mới"]
    UI --> REBASE
    REBASE --> SERVER
```

Một **conflict detected** không nên lập tức đổi record local thành dữ liệu remote và xóa nháp. Hãy giữ base/local/remote đủ lâu cho tới khi có quyết định có thể gửi lại và được ACK. Nếu remote tiếp tục đổi trong khi user giải quyết, lần gửi sau có thể lại gặp 409/412 — phải **recheck/rebase**, không “force overwrite”.

### 7.1. Trạng thái local minh bạch

| State | Ý nghĩa | UX nên hiển thị |
|---|---|---|
| `SAVED_LOCAL` | Đã commit trên thiết bị | “Đã lưu trên thiết bị” |
| `PENDING_SYNC` | Chờ mạng/OS cấp lượt | “Chờ đồng bộ” |
| `SENDING` | Một attempt đang được xử lý | “Đang đồng bộ” |
| `ACK_UNKNOWN` | Server có thể đã nhận nhưng client không có ACK | “Đang xác nhận kết quả” |
| `CONFLICT_DETECTED` | Base stale; đang tải remote/so sánh | “Có thay đổi khác cần đối chiếu” |
| `NEEDS_REVIEW` | Quy tắc tự động không đủ an toàn | “Cần bạn kiểm tra thay đổi” |
| `MERGE_PENDING` | Có proposal, chưa được server ACK | “Đã chọn cách xử lý · Chờ đồng bộ” |
| `BLOCKED_AUTH` | Phiên/quyền không hợp lệ | “Không có quyền đồng bộ nội dung này” |
| `BLOCKED_WORKFLOW` | Phê duyệt/khóa trạng thái ngăn ghi | “Báo cáo đã khóa, cần yêu cầu chỉnh sửa” |
| `SYNCED` | Backend ACK đúng operation/revision | “Đã đồng bộ” |

**Nguồn chân lý UI:** local repository và operation record, **không phải** chỉ `WorkInfo.SUCCEEDED` hoặc việc iOS BGTask kết thúc. WorkManager/BGTaskScheduler là cơ chế thực thi có thể bị trì hoãn, không tự xác nhận server đã hợp nhất thành công.

## 8. Chọn quy tắc merge theo loại dữ liệu, không theo thói quen

| Loại dữ liệu | Quy tắc có thể cân nhắc | Khi nào phù hợp | Rủi ro/cấm tự động |
|---|---|---|---|
| Nội dung form ở **trường độc lập** | Three-way merge theo trường | Local và remote đổi hai field không phụ thuộc, domain cho phép | Hai field cùng đổi, hoặc có workflow lock |
| Mô tả văn bản dài | Three-way text merge hoặc hiển thị diff và cho user chọn | Có đủ base, định nghĩa vị trí sửa đáng tin | Ghép chuỗi bằng cách nối cuối tạo văn bản sai nghĩa |
| Giá trị enum/priority | Yêu cầu quyết định của owner, rule có ưu tiên được chốt | Có quy tắc domain (ví dụ cấp độ cao nhất thắng theo chính sách) | Không tự chọn giá trị có timestamp lớn nhất |
| Danh sách các phần tử có ID ổn định | Merge theo operation/add/remove, version/causality | Hai bên thêm phần tử khác ID, không phụ thuộc | Set union đơn giản làm mục đã xóa xuất hiện lại |
| Timeline ghi chú/sự kiện | Append-only với event ID và idempotency | Mỗi event độc lập, server xác nhận quyền | Duplicates, reorder bất lợi, event không còn hợp lệ |
| Bộ đếm lượt xem không quan trọng | Phép cộng/CRDT counter khi có model đúng | Các increment độc lập, không cần hạn mức cứng | Dùng `localValue + remoteValue` sẽ đếm lặp base |
| Điểm danh/checkbox | Theo từng ID/trạng thái và domain policy | Tick là thao tác độc lập, có base/actor rõ | “Bỏ chọn” và “chọn” cạnh tranh cần semantics |
| Số dư/tồn kho/đặt chỗ | Server-authoritative transaction, reservation/ledger | Có bất biến mạnh và quyền kiểm soát server | Không dùng client LWW hoặc merge số học thô |
| Trạng thái phê duyệt/đóng hồ sơ | Server workflow/compare-and-set, review | Quyền và transition có ràng buộc | Không trộn tự do `approved` với sửa nội dung |
| Xóa bản ghi và sửa đồng thời | Tombstone + domain resolution | Có chính sách ai được khôi phục/xóa | Không “hồi sinh” record chỉ vì update đến trễ |
| Tệp đính kèm | Immutable file object + manifest/operation ID | Upload từng file, metadata tham chiếu an toàn | LWW trên URL/file bytes làm mất ảnh |
| Tùy chọn UI không quan trọng | LWW với nguồn thời gian đáng tin và quyết định rõ | Mất một thay đổi nhỏ được chấp nhận | Không dùng cho tài chính, quyền hay hồ sơ pháp lý |

Một giải pháp có thể **kết hợp nhiều rule** trên cùng entity. Ví dụ: timeline dùng append-only; checklist thêm mục bằng operation ID; title dùng three-way merge; priority cho người quản lý quyết định; approval chỉ server được đổi sau validation.

### 8.1. Quy tắc phải được viết thành hợp đồng

Mỗi field/operation cần mô tả ít nhất:

1. **Owner và quyền:** ai được sửa khi offline, ai được xác nhận trên server?
2. **Đơn vị thay đổi:** replace toàn bộ, patch một field, thêm event hay một domain command?
3. **Căn cứ nhân quả:** server revision/ETag, base field revision, operation ID, actor ID.
4. **Có giao hoán không?** A rồi B có cùng kết quả với B rồi A không?
5. **Có idempotent không?** Cùng thao tác được nhận hai lần có tạo hiệu ứng trùng không?
6. **Bất biến:** giá trị cuối phải đáp ứng điều kiện nào và ai kiểm tra?
7. **Xóa/undo:** có tombstone, khoảng giữ lịch sử hay cơ chế khôi phục không?
8. **Giao diện giải quyết:** tự merge được hay cần người dùng/đối tượng có thẩm quyền?
9. **Audit:** lưu lý do, base, hai phiên bản và người quyết định như thế nào?

Một merge có thể **tất định** mà vẫn **sai nghiệp vụ**. Ví dụ “giữ priority cao nhất” chỉ hợp lệ nếu sản phẩm chốt rằng việc tăng ưu tiên không được giảm bởi thay đổi đồng thời; trong các sản phẩm khác, người quản lý cố tình giảm mức ưu tiên phải được tôn trọng.

## 9. Three-way merge: base, local, remote

Three-way merge được dùng khi biết **base B**, **local L** và **remote R**; mỗi field được phân tích theo thay đổi tương đối với base, thay vì chỉ so L với R.

### 9.1. Quy tắc cấp trường cho dữ liệu đơn giản

| Điều kiện | Ý nghĩa | Kết quả nếu không có domain veto |
|---|---|---|
| L = B và R = B | Không ai thay đổi | Giữ B |
| L khác B, R = B | Chỉ local sửa | Chọn L |
| L = B, R khác B | Chỉ remote sửa | Chọn R |
| L khác B, R khác B, L = R | Hai bên đến cùng giá trị | Chọn giá trị đó; không tự tạo conflict |
| L khác B, R khác B, L khác R | Hai bên sửa khác nhau | **Conflict**; cần rule hoặc review |

Đây là bảng cho **một field có phép so sánh ngữ nghĩa phù hợp**. Null, thiếu field, reset về mặc định, normalization Unicode, định dạng thời gian và list order đều cần phân biệt. Hai chuỗi giống hiển thị không nhất thiết là cùng dữ liệu nếu sản phẩm có yêu cầu giữ nguyên raw text/audit.

### 9.2. Áp dụng cho dữ kiện CV-101

| Field | Base B (r12) | Local L (A) | Remote R (r13) | Đánh giá trước domain |
|---|---|---|---|---|
| title | “Kiểm tra máy bơm” | “Kiểm tra máy bơm số 2” | “Kiểm tra máy bơm” | Chỉ local đổi → chọn local |
| notes | “Đã kiểm tra van” | “Đã kiểm tra van” | “Đã kiểm tra van và áp suất” | Chỉ remote đổi → chọn remote |
| priority | normal | high | urgent | Cả hai đổi khác → conflict |
| checklist | {van} | {van, ống dẫn} | {van, cảm biến} | Hai bên thêm phần tử khác ID → **có thể** union sau validation |
| approvalStatus | draft | draft | approved | Remote đổi → chọn remote về mặt dữ liệu, **nhưng tạo workflow veto** với các field có thể bị khóa |

**Điểm quan trọng:** dù title và notes có thể merge về mặt kỹ thuật, **không được tự gửi patch thay đổi title vào record đã approved** nếu hợp đồng nghiệp vụ cấm sửa. Merge engine nên trả một **proposal** và các **blocker/violation**; không trực tiếp ghi server hay âm thầm xóa local intent.

### 9.3. Thuật toán cấp field tối thiểu

```text
mergeScalar(base, local, remote):
  if local == base:
      return remote, noConflict
  if remote == base:
      return local, noConflict
  if local == remote:
      return local, noConflict
  return unresolved(local, remote)

mergeEntity(base, local, remote, domainContext):
  for each field with declared merge policy:
      detect base->local and base->remote changes
      propose field result or conflict
  validate cross-field invariants + permissions + workflow state
  if any hard violation:
      return BLOCKED / NEEDS_REVIEW (preserve local draft)
  else:
      return merge proposal based on remote revision
```

Phép `==` phải là equality đã được định nghĩa cho domain. Với object lồng nhau, enum, array và attachment, **không mặc định so JSON chuỗi** vì thứ tự key, normalization và các field hệ thống có thể làm kết quả sai. Nếu một client đã đổi “chỉ một phần trong mô tả dài”, hãy dùng text diff có base hoặc yêu cầu người dùng chọn, không giả định cả trường được thay thế luôn phù hợp.

### 9.4. Chi phí giữ base snapshot

Nếu lưu cả ba bản full record, dung lượng có thể tăng đáng kể. Có các lựa chọn:

- Giữ base snapshot đầy đủ cho các entity đang có pending edits và dọn khi được ACK theo policy.
- Giữ base field values chỉ cho field có thay đổi cùng mã hóa patch/metadata đủ để so đúng.
- Với sự kiện append-only, giữ operation ID/causal metadata thay vì nhân bản cả document.
- Nếu bản base bị mất và remote đã thay đổi, **không bịa một base bằng remote hiện tại**. Đưa operation vào needs-review hoặc dùng một giao thức domain-specific khác có căn cứ.

Base phải được bảo vệ và scope theo account, tránh để B xem bản nháp/base snapshot của A sau account switch.

## 10. Các phương án hợp nhất và trade-off

### 10.1. Server wins

Khi gặp xung đột, bỏ local và nhận remote. Có thể phù hợp với **cache chỉ đọc, dữ liệu server luôn authoritative** hoặc một loại thông tin client không được phép sửa.

**Không phù hợp** cho báo cáo người dùng đã soạn offline nếu nó là dữ liệu duy nhất: bỏ local mà không lưu/đưa lựa chọn sẽ gây mất dữ liệu. Nếu server wins là chính sách bất biến, phải báo trước rằng local input chỉ là thao tác tạm có thể bị từ chối.

### 10.2. Client wins

Client gửi lại bản local, có thể bằng endpoint overwrite được cho phép. Dùng cho vài dữ liệu cá nhân ít rủi ro khi client là owner duy nhất và backend được thiết kế cho replace.

**Không** retry một cách mù quáng với `force=true` sau 409. Client wins trên báo cáo có phê duyệt, tài chính hoặc tài nguyên dùng chung có thể ghi đè thay đổi của người khác. Server vẫn phải xác thực quyền và invariants tại commit.

### 10.3. Last writer wins (LWW)

LWW chọn giá trị theo một tiêu chí thời gian/thứ tự, thường kết hợp timestamp/actor tie-breaker. Nó giúp hệ thống có kết quả **deterministic**, nhưng có thể **mất thay đổi không được chọn**.

Ví dụ A đặt priority `high`, B đặt `urgent`, LWW theo last server commit chọn `urgent`. Điều này có thể hợp lý cho “màu nền ưa thích” nhưng không chứng minh đúng khi B muốn priority urgent, A đánh giá tình huống không cần urgent. **Định nghĩa quyền và ý nghĩa của priority trước khi chọn.**

### 10.4. Field-wise / three-way merge

Phù hợp khi các field đủ độc lập. Phải có base và domain validation; nếu hai bên sửa cùng field khác nhau, tạo conflict/nhờ người dùng. Với nested object, cần chỉ định granularity: update địa chỉ nguyên khối có thể không an toàn như đổi `street` và `zip` riêng biệt vì các trường cùng mô tả một thực thể.

### 10.5. Append-only, event log, set union

Đối với timeline ghi chú, thay vì gửi nguyên list:

```text
AddNote(
  eventId = "evt-A-221",
  taskId = "CV-101",
  author = A,
  text = "Đã kiểm tra ống dẫn"
)
```

Server có thể kiểm tra `eventId` và append nếu event hợp lệ, độc lập với note B. Lặp request cùng `eventId` không append hai lần. Tuy nhiên **sự kiện audit đã append không được tự sửa/xóa** khi policy yêu cầu lịch sử bất biến; thay đổi nội dung có thể là event “đính chính”, không ghi đè event cũ.

**Set union** đơn thuần phù hợp với các hành động *chỉ thêm* và item IDs ổn định; nếu có xóa, union của snapshot có thể hồi sinh phần tử. Khi sản phẩm có add/remove đồng thời, phải chỉ rõ semantics như **remove-wins**, **add-wins**, **observed-remove set (OR-Set)** hoặc chính sách review. CRDT không tự chọn một trong các semantics thay bạn.

### 10.6. Các thao tác miền thay vì ghi đè state

Với tồn kho, thay vì mỗi client gửi `stockQuantity = 6`, có thể gửi lệnh `Reserve(quantity=3, operationId=...)`. Server kiểm tra tồn khả dụng và tạo một ledger entry nếu hợp lệ. Việc diễn đạt bằng **operation có nghĩa nghiệp vụ** giúp đối chiếu/loại trùng và tránh tranh chấp giá trị snapshot.

Điều này **không** cho phép hai client tự offline reserve vượt hạn mức rồi server luôn chấp nhận. Với bất biến mạnh, server phải quyết định/giữ chỗ theo transaction hoặc dùng một mô hình phân bổ quota/escrow được thiết kế cẩn thận từ trước.

### 10.7. CRDT: hội tụ không tương đương hợp lệ

CRDT (*Conflict-free Replicated Data Type*) được thiết kế để các replica có thể hợp nhất các update theo quy tắc đại số và hội tụ dưới giả định/giao thức tương ứng. Ví dụ G-Counter chỉ tăng, PN-Counter cho phép tăng/giảm, OR-Set theo dõi phần tử đã quan sát để thực hiện add/remove.

**Thường phù hợp:** văn bản cộng tác, bộ đếm không có giới hạn kinh doanh cứng, bộ thuộc tính/set có semantics được chốt, đồng bộ nhiều replica ngang hàng. **Thường không đủ một mình:** thanh toán, phân quyền, phê duyệt, một chiếc ghế chỉ có thể bán một lần, số dư không âm. CRDT có thể hội tụ ở một giá trị mà vẫn **vi phạm bất biến nghiệp vụ** nếu không có cơ chế đặt điều kiện bổ sung.

Không dùng chữ “CRDT” làm lý do bỏ quản lý schema, security, tombstone garbage collection, actor identity, dữ liệu đã xóa hoặc chi phí metadata. Với một ứng dụng CRUD có backend trung tâm, **optimistic concurrency + domain operations + conflict UI** thường dễ triển khai và kiểm toán hơn.

## 11. Ví dụ số: đừng merge tồn kho bằng cách cộng giá trị client

Giả sử server đang có **10 đơn vị vật tư còn sẵn**. A offline lập phiếu dùng 7 đơn vị, B offline lập phiếu dùng 6 đơn vị. Cả hai nhìn base stock=10.

Nếu chỉ trừ trên mỗi thiết bị:

| Thiết bị | Số ban đầu | Yêu cầu | “Tồn sau dùng” local |
|---|---:|---:|---:|
| A | 10 | 7 | 3 |
| B | 10 | 6 | 4 |

Một thuật toán “lấy giá trị mới nhất” sẽ để tồn **3 hoặc 4**, làm mất một yêu cầu. Một thuật toán “gộp thay đổi” có thể tính:

\[
\text{Tồn nếu chấp nhận cả hai} = 10 - 7 - 6 = -3
\]

Kết quả **-3 vi phạm bất biến** tồn kho không âm. Do đó:

1. App cho phép nhập **yêu cầu sử dụng** offline với trạng thái `PENDING_APPROVAL`/`PENDING_RESERVATION`, **không** nói đã giữ chắc vật tư.
2. Khi có mạng, backend transaction chỉ chấp nhận một hoặc nhiều yêu cầu nếu còn đủ số lượng và quyền; giả sử A được xử lý trước, chấp nhận 7, còn 3.
3. Khi B gửi yêu cầu 6, backend phải **từ chối/đề xuất thay đổi**, không âm thầm ép tồn -3 hoặc xóa yêu cầu B.
4. Client B giữ ý định 6 trong trạng thái cần giải quyết, cho user xin cấp thêm, giảm số lượng hoặc hủy.

Nếu B được xử lý trước, server có thể chấp nhận 6 còn 4, rồi từ chối 7 của A. **Thứ tự server thực sự cấp quyền** ảnh hưởng kết quả; timestamps trên hai thiết bị không tạo quyền đặt chỗ. Với sản phẩm có “reservation offline” thật, cần giao thức quota phân bổ hoặc escrow chặt chẽ, không chỉ dùng một counter CRDT.

## 12. Delete vs update: xóa là một thay đổi có ý nghĩa

### 12.1. Trường hợp nguy hiểm

```text
Base: CV-101 còn tồn tại ở serverRevision 12.
A offline: sửa title dựa trên revision 12.
B online: xóa CV-101, server ghi tombstone revision 13.
A online lại: gửi update dựa trên revision 12.
```

Nếu API coi update như upsert không điều kiện, CV-101 có thể bị **hồi sinh** sau khi B cố tình xóa. Nếu client chỉ thấy 404 rồi bỏ nháp, thay đổi của A lại bị mất. Cần một chính sách rõ:

| Chính sách | Khi dùng | Kết quả đúng |
|---|---|---|
| **Delete wins** | Xóa được ưu tiên, record không được tự khôi phục | Giữ local edit ở trạng thái conflict/backup theo policy, không upsert lại |
| **Update wins** | Có quy tắc phục hồi rõ và quyền cho phép | Tạo yêu cầu restore có ID/quyền, không giả làm update thường |
| **Manual review** | Hồ sơ quan trọng, xóa/cập nhật đều có lý do | Hiển thị xung đột và cho owner/admin quyết định |
| **Soft delete + tombstone** | Cần giữ lịch sử phiên bản/xóa nhiều replica | Đồng bộ trạng thái xóa, không xóa tombstone quá sớm |

### 12.2. Tombstone cần tồn tại đủ lâu

Nếu B xóa record mà hệ thống lập tức quên “record từng tồn tại”, A offline nhiều tháng có thể gửi snapshot cũ và vô tình tạo lại. Tombstone (hoặc một cơ chế lưu revision/xóa tương đương) giúp server nhận ra “record bị xóa ở revision 13” thay vì coi ID không tồn tại nên có thể tạo mới.

Retention/tombstone GC cần dựa vào **giả định replica đã đồng bộ, tối đa thời gian offline, chính sách dữ liệu và khả năng khôi phục**, không chọn TTL tùy tiện. Với sự kiện tài chính/audit, có thể cần retention khác với một danh sách nháp thông thường.

### 12.3. Xóa phần tử trong checklist

Một phép union snapshot `{van, cảm biến} ∪ {van, ống dẫn}` hợp lý nếu chỉ có thêm. Nhưng nếu A **xóa van**, B vẫn dùng snapshot chứa van và thêm cảm biến, phép union có thể hồi sinh “van”.

Khi hỗ trợ remove:

- Ghi event/operation add/remove theo item ID và causal context; hoặc
- Dùng per-item version với domain rule; hoặc
- Đánh dấu conflict và yêu cầu người dùng xem.

Không dùng `Set(local).union(remote)` cho một checklist hỗ trợ xóa mà không giải thích rõ semantics.

## 13. Kiến trúc offline-first: local DB + outbox + resolver

### 13.1. Luồng dữ liệu

```mermaid
flowchart TD
    EDIT["User chỉnh sửa local"] --> TX["Local transaction: draft + base + outbox"]
    TX --> UI["UI quan sát DB: Saved local/Pending"]
    TX --> SCHED["Schedule opportunistic sync"]
    SCHED --> WORK["Android WorkManager / iOS BGTask or foreground"]
    WORK --> API{"Backend precondition + domain validation"}
    API -->|ACK| ACK["Transaction: mark synced + new revision"]
    API -->|409/412| REMOTE["Fetch remote revision"]
    API -->|Temporary network failure| WAIT["Keep pending, retry policy"]
    REMOTE --> RESOLVER["Three-way + domain rules"]
    RESOLVER -->|Safe proposal| REBASE["New attempt against new base"]
    RESOLVER -->|Needs review| REVIEW["Persist conflict bundle, notify UI"]
    REBASE --> API
    ACK --> UI
    REVIEW --> UI
    WAIT --> SCHED
```

**Lưu ý nền tảng:** WorkManager phù hợp với công việc trì hoãn cần khôi phục trên Android. Trên iOS, BGTaskScheduler chỉ cung cấp cơ hội thực thi do OS quyết định và **không có lịch bảo đảm**; với file lớn có thể dùng background URLSession phù hợp. Mỗi nền tảng có thể **đồng bộ khi app đang mở** và tiếp tục theo scheduling policy khi vào nền. **Outbox bền vững** là điểm chung về nghiệp vụ; không dựa vào một coroutine/Swift Task trong RAM để giữ ý định ghi.

### 13.2. Tách record hiển thị và conflict context

Một thiết kế có thể dùng:

- `tasks`: bản local đang hiển thị, có `accountScope`, `entityId`, trạng thái nghiệp vụ và local revision.
- `sync_operations`: operation ID, entity ID, account/session lease, base revision/ETag, patch hoặc tham chiếu payload, trạng thái retry/conflict, số lần thử.
- `sync_bases`: base snapshot hoặc các field base cần thiết cho three-way.
- `conflict_bundles`: base/local/remote metadata, field conflicts, domain blockers, remote revision dùng để review, thời điểm phát hiện.
- `attachment_manifest`: file ID/operation ID, owner, checksum/size, pending ACK và retention; không lưu file nhị phân vào InputData của scheduler.

**Không tạo hàng đợi lặp vô hạn:** một operation pending nên thể hiện một ý định có ID ổn định. Sau khi giải quyết conflict, có thể tạo operation mới để gửi proposal dựa trên remote revision mới, đồng thời liên kết tới operation cũ đã được supersede theo hợp đồng. Không giữ cả hai cùng chạy để đè lẫn nhau.

### 13.3. State machine cho một ý định chỉnh sửa

```mermaid
stateDiagram-v2
    [*] --> SavedLocal: Local transaction committed
    SavedLocal --> Pending
    Pending --> Sending: Scheduled or foreground attempt
    Sending --> Synced: Server ACK matching operation
    Sending --> Retryable: Timeout / 429 / 5xx
    Retryable --> Pending: Backoff / connectivity
    Sending --> Conflict: Stale precondition
    Conflict --> AutoMerge: Rules allow safe proposal
    Conflict --> NeedsReview: Ambiguous or domain-blocked
    AutoMerge --> MergePending: Persist new proposal
    NeedsReview --> MergePending: Authorized user decision
    MergePending --> Sending: Retry against current remote revision
    Sending --> Blocked: Authorization/workflow failure
    Blocked --> NeedsReview: Appropriate remediation
    Synced --> [*]
```

Một 409/412 do remote revision đổi **không xóa local row**. Nếu user tiếp tục sửa local trong khi conflict bundle đang mở, bundle phải biết draft revision nào nó đang giải quyết; không lấy một proposal cũ ghi đè nháp mới.

### 13.4. Thao tác nào thuộc cùng transaction?

| Thao tác | Ranh giới transaction |
|---|---|
| User Save offline | Update local draft + base reference + pending operation trong một local DB transaction khi cùng store |
| Nhận ACK | Mark operation synced + lưu server revision/snapshot tương ứng có điều kiện trong local DB |
| Phát hiện conflict | Persist remote snapshot/conflict bundle và trạng thái pending có điều kiện theo operation ID |
| User chọn cách merge | Persist quyết định, revision của proposal, và một work item mới/được rebase trong local DB |
| Upload file | File staging/persistent và DB thuộc hai tài nguyên khác nhau; cần file manifest/journal để reconcile |
| Backend commit | Authorization, optimistic version check, domain validation và idempotency trong server transaction |

**Không có transaction duy nhất** bao trùm Room/SQLite, file, WorkManager, iOS background URLSession và HTTP server. Thiết kế dựa trên **các bước idempotent, outbox và reconciliation**. Nếu app crash sau DB commit nhưng trước enqueue work, lần sau đọc outbox để schedule lại.

## 14. Kotlin: hàm three-way merge thuần logic

Trước khi xây networking, viết core resolver như **hàm thuần** để dễ unit test. Ví dụ sau dành cho **scalar field** (title, notes, priority), không áp dụng trực tiếp cho checklist với add/remove hoặc toàn bộ report đã approved.

```kotlin
sealed interface FieldMerge<out T> {
    data class Merged<T>(val value: T) : FieldMerge<T>
    data class Conflict<T>(
        val base: T,
        val local: T,
        val remote: T
    ) : FieldMerge<T>
}

fun <T> mergeScalar(
    base: T,
    local: T,
    remote: T
): FieldMerge<T> = when {
    local == base -> FieldMerge.Merged(remote)
    remote == base -> FieldMerge.Merged(local)
    local == remote -> FieldMerge.Merged(local)
    else -> FieldMerge.Conflict(base, local, remote)
}

data class ReportFields(
    val title: String,
    val notes: String,
    val priority: String
)

data class ReportMergeProposal(
    val title: FieldMerge<String>,
    val notes: FieldMerge<String>,
    val priority: FieldMerge<String>,
    val blockedByApproval: Boolean
)

fun proposeReportMerge(
    base: ReportFields,
    local: ReportFields,
    remote: ReportFields,
    remoteApproved: Boolean
): ReportMergeProposal = ReportMergeProposal(
    title = mergeScalar(base.title, local.title, remote.title),
    notes = mergeScalar(base.notes, local.notes, remote.notes),
    priority = mergeScalar(base.priority, local.priority, remote.priority),
    blockedByApproval = remoteApproved
)
```

**Đọc đúng mã:**

- `FieldMerge.Merged` là **đề xuất cấp field**, không phải quyền ghi server.
- `blockedByApproval` tượng trưng rule **của kịch bản bài học**: khi remote được phê duyệt, thay đổi local phải đi qua workflow; production có thể dùng `DomainDecision`/danh sách vi phạm phong phú hơn thay vì Boolean.
- `priority` là chuỗi cho dễ minh họa; trong app thật nên là enum/type an toàn với migration/unknown value.
- Với `String?` cần phân biệt xóa field (null) với “field không có trong patch”; dùng `OptionalPatch.Absent / Set(null)` hoặc mô hình patch rõ.
- Hàm không biết identity, quyền, server ACK, normalization, checklist hay tệp đính kèm; **không đưa kết quả thẳng vào API overwrite**.

### 14.1. Unit test Kotlin cho bốn trường hợp quan trọng

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ThreeWayMergeTest {
    @Test
    fun localOnlyEditIsKept() {
        assertEquals(
            FieldMerge.Merged("Kiểm tra máy bơm số 2"),
            mergeScalar(
                base = "Kiểm tra máy bơm",
                local = "Kiểm tra máy bơm số 2",
                remote = "Kiểm tra máy bơm"
            )
        )
    }

    @Test
    fun remoteOnlyEditIsKept() {
        assertEquals(
            FieldMerge.Merged("Đã kiểm tra van và áp suất"),
            mergeScalar(
                "Đã kiểm tra van",
                "Đã kiểm tra van",
                "Đã kiểm tra van và áp suất"
            )
        )
    }

    @Test
    fun sameEditDoesNotConflict() {
        assertEquals(
            FieldMerge.Merged("high"),
            mergeScalar("normal", "high", "high")
        )
    }

    @Test
    fun differentConcurrentEditsNeedReview() {
        val result = mergeScalar("normal", "high", "urgent")
        assertTrue(result is FieldMerge.Conflict)
        assertEquals(
            FieldMerge.Conflict("normal", "high", "urgent"),
            result
        )
    }
}
```

Đây là **mã mẫu chưa chạy trong bài viết**. Những test này chứng minh core equality/three-way, **không chứng minh** server conditional update, Room transaction, HTTP 412 hay quyền chỉnh sửa báo cáo đã approved. Một bộ integration test phải bổ sung cho phần đó.

### 14.2. Domain veto sau đề xuất

Hãy coi kết quả của `proposeReportMerge` gồm:

```text
title: merged = "Kiểm tra máy bơm số 2"
notes: merged = "Đã kiểm tra van và áp suất"
priority: CONFLICT (normal, high, urgent)
blockedByApproval: true
```

**Không tự gửi title và notes vào report đã approved** nếu hợp đồng domain cấm. Kết quả phù hợp là giữ nháp A, lưu conflict bundle và cung cấp:

1. Xem thay đổi của A so với bản server.
2. Gửi yêu cầu mở lại/chỉnh sửa báo cáo (nếu quyền cho phép), hoặc
3. Lưu thành bản nháp/sự kiện bổ sung riêng, tùy product rule, hoặc
4. Chọn bỏ thay đổi local sau khi user xác nhận rõ hậu quả.

Khi backend mở lại báo cáo hoặc tạo revision mới, client phải lấy **base mới** rồi kiểm tra lại precondition; không ép dùng revision 12 mãi.

## 15. Android: Room, Retrofit và WorkManager cho conflict-aware sync

### 15.1. Bản ghi có serverRevision và local intent

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "task_drafts")
data class TaskDraftEntity(
    @PrimaryKey val key: String,
    val accountScope: String,
    val entityId: String,
    val baseRevision: Long,
    val localRevision: Long,
    val title: String,
    val notes: String,
    val priority: String,
    val syncState: String
)

@Entity(tableName = "sync_operations")
data class SyncOperationEntity(
    @PrimaryKey val operationId: String,
    val accountScope: String,
    val sessionGeneration: Long,
    val entityId: String,
    val baseRevision: Long,
    val patchJson: String,
    val state: String,
    val attemptCount: Int
)
```

Đây là schema dạy học, **chưa gồm bảng base snapshots, conflict bundles, account/session fence, foreign keys, index, migrations, retry timestamp và attachment manifest**. Cần định nghĩa chúng khi triển khai thật. `key` nên là opaque unique key theo scope/entity, tránh dùng một `entityId` có thể trùng giữa các tenant làm khóa toàn app.

### 15.2. Tạo operation trong local transaction

Một use case có thể ghi:

```text
BEGIN LOCAL TRANSACTION
  VERIFY session lease ACTIVE
  UPSERT task_drafts:
    key = scope-A/CV-101
    baseRevision = 12
    localRevision = 7
    title = "Kiểm tra máy bơm số 2"
    priority = "high"
    syncState = PENDING
  INSERT sync_operations:
    operationId = op-A-101-r12-1
    accountScope = scope-A
    entityId = CV-101
    baseRevision = 12
    patchJson = explicit changes from base
    state = pending
COMMIT
UI: "Đã lưu trên thiết bị · Chờ đồng bộ"
SCHEDULER: yêu cầu chạy khi OS cho phép
```

Nếu transaction fail, **không** báo đã lưu. Nếu enqueue WorkManager fail sau commit, outbox vẫn còn và được schedule khi app foreground hoặc runner phù hợp quét lại. Một pending operation **không nên chứa access token**, token phải được lấy và kiểm tra theo lease khi worker thực hiện.

### 15.3. Retrofit contract cho precondition

```kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.Path

data class TaskPatchRequest(
    val title: String?,
    val notes: String?,
    val priority: String?
)

data class TaskServerDto(
    val id: String,
    val title: String,
    val notes: String,
    val priority: String,
    val revision: Long,
    val approved: Boolean
)

interface TaskSyncApi {
    @PATCH("v1/tasks/{id}")
    suspend fun patchTask(
        @Path("id") id: String,
        @Header("If-Match") etag: String,
        @Header("Idempotency-Key") operationId: String,
        @Body patch: TaskPatchRequest
    ): Response<TaskServerDto>
}
```

Đây là **interface hợp đồng giả định** cho backend hỗ trợ `PATCH` + ETag. Production cần JSON converter, auth interceptor an toàn, server ETag được persist nguyên vẹn, media type patch phù hợp, field presence semantics, migration, retry và timeout. Trong ví dụ `TaskPatchRequest` có các field nullable; converter mặc định có thể **bỏ null** hoặc serialize null tùy cấu hình, nên **không dùng null để biểu diễn đồng thời “không sửa” và “xóa giá trị”**. Cần patch model phân biệt absent/set/clear nếu API hỗ trợ xóa field.

### 15.4. Xử lý status trước khi quyết định

```kotlin
import retrofit2.Response

sealed interface SyncAttemptResult {
    data class Acked(
        val serverRecord: TaskServerDto,
        val returnedEtag: String?
    ) : SyncAttemptResult

    data object StaleVersion : SyncAttemptResult
    data object AuthenticationBlocked : SyncAttemptResult
    data object WorkflowBlocked : SyncAttemptResult
    data object Retryable : SyncAttemptResult
    data object UnexpectedFailure : SyncAttemptResult
}

fun classifyPatchResponse(
    response: Response<TaskServerDto>
): SyncAttemptResult = when {
    response.isSuccessful && response.body() != null ->
        SyncAttemptResult.Acked(
            response.body()!!,
            response.headers()["ETag"]
        )
    response.code() == 412 ->
        SyncAttemptResult.StaleVersion
    response.code() == 409 ->
        // 409 có thể là workflow/domain conflict; cần body/error code.
        SyncAttemptResult.WorkflowBlocked
    response.code() == 401 || response.code() == 403 ->
        SyncAttemptResult.AuthenticationBlocked
    response.code() == 429 || response.code() in 500..599 ->
        SyncAttemptResult.Retryable
    else ->
        SyncAttemptResult.UnexpectedFailure
}
```

`data object` trong mã cần phiên bản Kotlin phù hợp (từ Kotlin 1.9); nếu dự án cũ, thay bằng `object`. `response.body()!!` chỉ xuất hiện sau điều kiện `body()!=null` trong mã minh họa; có thể dùng một biến local để tránh force unwrap trong production. Một HTTP 409 **không mặc định là stale version**: nếu backend dùng 409 cho stale revision, cần đọc **mã lỗi máy đọc được** của API (ví dụ `STALE_REVISION` vs `APPROVAL_LOCKED`) thay vì mọi 409 cùng một cách. Tương tự, 404, 410 hoặc 422 phải xử lý theo contract chứ không phải luôn retry.

**Không triển khai `while(true) { retryImmediately() }` sau 412**. Nếu remote liên tục đổi, auto rebase có thể lặp; cần budget/giới hạn số lần, backoff, phát hiện rule blocker và đưa user review.

### 15.5. Skeleton cho Worker an toàn

```kotlin
// PSEUDOCODE CÓ CHỦ ĐÍCH: các repository/contract sau do app định nghĩa.
// Worker thực tế cần CoroutineWorker, WorkerFactory/DI và Result mapping.
//
// for each operation in outbox.pendingBatch(accountLease):
//     ensureActive()
//     if (!sessionFence.isActive(accountLease)) return STOP
//     val response = api.patchTask(
//         id = operation.entityId,
//         etag = operation.baseEtag,
//         operationId = operation.operationId,
//         patch = operation.patch
//     )
//     when (classify(response)) {
//         ACKED -> repository.transaction {
//             if (lease && operationId && localRevision still match) {
//                 markSyncedAndStoreServerRevision()
//             }
//         }
//         STALE_VERSION -> {
//             val remote = api.getTask(operation.entityId)
//             repository.persistConflictBundle(base, local, remote)
//             resolver.proposeWithoutOverwritingLocal()
//         }
//         TEMPORARY -> retryWithBackoffAndSameOperationId()
//         AUTH/WORKFLOW -> keepLocalBlockedForReview()
//     }
```

Mã giả minh họa **nhiệm vụ** của worker, không phải Kotlin chạy được trực tiếp. Trong implementation cần dùng coroutine cancellation hợp tác, không nuốt `CancellationException`; auth/session lease check ngay trước gửi và lúc commit; tránh lưu dữ liệu của account A vào DB/cache B. Nếu worker bị dừng sau backend ACK nhưng trước local commit, **reconcile cùng operation ID** trước khi coi precondition mismatch là conflict mới.

## 16. Swift: three-way merge và kết quả bất đồng bộ

Mô hình Swift có thể biểu diễn proposal rõ ràng bằng generic enum:

```swift
import Foundation

enum FieldMerge<Value: Equatable>: Equatable {
    case merged(Value)
    case conflict(base: Value, local: Value, remote: Value)
}

func mergeScalar<Value: Equatable>(
    base: Value,
    local: Value,
    remote: Value
) -> FieldMerge<Value> {
    if local == base { return .merged(remote) }
    if remote == base { return .merged(local) }
    if local == remote { return .merged(local) }
    return .conflict(base: base, local: local, remote: remote)
}

struct ConflictDecision: Equatable {
    let resolvedTitle: FieldMerge<String>
    let resolvedNotes: FieldMerge<String>
    let resolvedPriority: FieldMerge<String>
    let workflowBlocked: Bool
}

func proposeMerge(
    base: (title: String, notes: String, priority: String),
    local: (title: String, notes: String, priority: String),
    remote: (title: String, notes: String, priority: String),
    remoteApproved: Bool
) -> ConflictDecision {
    ConflictDecision(
        resolvedTitle: mergeScalar(
            base: base.title, local: local.title, remote: remote.title
        ),
        resolvedNotes: mergeScalar(
            base: base.notes, local: local.notes, remote: remote.notes
        ),
        resolvedPriority: mergeScalar(
            base: base.priority,
            local: local.priority,
            remote: remote.priority
        ),
        workflowBlocked: remoteApproved
    )
}
```

Swift có thể tổng hợp `Equatable` cho enum generic trong ví dụ vì `Value: Equatable`; code chưa có storage, networking hay authorization. Một hàm trả về `ConflictDecision` **không được coi là thao tác “đã đồng bộ”**, và flag `workflowBlocked` chỉ đại diện giả định bài học.

### 16.1. XCTest cho merge và conflict

```swift
import XCTest

final class ThreeWayMergeTests: XCTestCase {
    func testOnlyLocalChanged() {
        XCTAssertEqual(
            mergeScalar(base: "old", local: "new", remote: "old"),
            .merged("new")
        )
    }

    func testBothChangedDifferently() {
        XCTAssertEqual(
            mergeScalar(
                base: "normal",
                local: "high",
                remote: "urgent"
            ),
            .conflict(
                base: "normal",
                local: "high",
                remote: "urgent"
            )
        )
    }

    func testBothChangedIdentically() {
        XCTAssertEqual(
            mergeScalar(base: "draft", local: "open", remote: "open"),
            .merged("open")
        )
    }
}
```

Đoạn mã phù hợp làm **unit test logic**, không chứng minh SwiftData/Core Data transaction, iOS background sync hay backend ETag. Lưu ý SwiftUI `.task` gắn với View có thể bị hủy; một ý định người dùng đã commit local phải được lưu ở repository, không chỉ trong state của màn hình. Không coi `BGTaskScheduler` là cron chính xác.

### 16.2. URLSession với If-Match và lỗi 412

```swift
import Foundation

struct PatchPayload: Encodable {
    let title: String
}

enum PatchOutcome {
    case accepted(Data, String?)
    case staleRevision
    case authenticationOrPermission
    case retryable
    case rejected(status: Int)
}

func sendConditionalPatch(
    id: String,
    etag: String,
    operationId: String,
    payload: PatchPayload,
    session: URLSession = .shared
) async throws -> PatchOutcome {
    // Production cần validate id và host từ cấu hình tin cậy,
    // không nhận raw URL tùy ý kèm credentials.
    let allowed = id.range(
        of: "^[A-Za-z0-9_-]{1,64}$",
        options: .regularExpression
    ) != nil
    guard allowed else { return .rejected(status: 0) }

    var components = URLComponents()
    components.scheme = "https"
    components.host = "api.example.invalid"
    components.path = "/v1/tasks/" + id
    guard let url = components.url else {
        return .rejected(status: 0)
    }

    var request = URLRequest(url: url)
    request.httpMethod = "PATCH"
    request.setValue(etag, forHTTPHeaderField: "If-Match")
    request.setValue(operationId, forHTTPHeaderField: "Idempotency-Key")
    request.setValue("application/json", forHTTPHeaderField: "Content-Type")
    request.httpBody = try JSONEncoder().encode(payload)

    let (data, response) = try await session.data(for: request)
    guard let http = response as? HTTPURLResponse else {
        return .rejected(status: 0)
    }
    switch http.statusCode {
    case 200, 201:
        return .accepted(
            data,
            http.value(forHTTPHeaderField: "ETag")
        )
    case 412:
        return .staleRevision
    case 401, 403:
        return .authenticationOrPermission
    case 429, 500...599:
        return .retryable
    default:
        return .rejected(status: http.statusCode)
    }
}
```

**Đây là client ví dụ, không thực hiện request tới host placeholder.** Nếu API trả 204 No Content khi thành công, mở rộng contract và response handling; nếu 409 là stale revision thì parse error code trước khi quyết định. Auth token không được hardcode/đặt trong ví dụ; dự án phải inject qua auth layer kiểm tra `accountScope/sessionGeneration` và chặn redirect không an toàn. Cần mapping `URLError` (offline/timeout/TLS/cancel) riêng với HTTP response và bảo toàn local outbox khi lỗi.

## 17. Phát hiện và giải quyết conflict một cách có thể khôi phục

### 17.1. Không phụ thuộc vào một callback còn sống

Khi server trả precondition mismatch, sync worker nên **ghi conflict state và dữ kiện quyết định vào local store**. Nếu app chuyển background, process chết hoặc người dùng thoát màn hình trong lúc chờ quyết định, conflict vẫn tồn tại.

Ví dụ một conflict bundle:

```json
{
  "conflictId": "conf-A-CV101-13",
  "entityId": "CV-101",
  "accountScope": "opaque-A",
  "localOperationId": "op-A-101-r12-1",
  "baseRevision": 12,
  "remoteRevision": 13,
  "baseSnapshotRef": "snapshot-r12",
  "localDraftRevision": 7,
  "remoteSnapshotRef": "snapshot-r13",
  "fieldConflicts": [
    {
      "field": "priority",
      "base": "normal",
      "local": "high",
      "remote": "urgent"
    }
  ],
  "domainBlockers": ["REPORT_ALREADY_APPROVED"],
  "status": "NEEDS_REVIEW"
}
```

Đây là **dữ liệu minh họa**, không phải JSON response bắt buộc. Trong thực tế, `baseSnapshotRef`/`remoteSnapshotRef` phải trỏ tới dữ liệu đã được lưu bền vững và bảo vệ đúng account, hoặc bundle cần chứa bản sao được phép lưu. Không đặt access token, PII hoặc full report vào WorkManager InputData/notification.

### 17.2. Tải remote với quyền hiện hành

Một lỗi 412 không cho phép app tự tải mọi phiên bản của tài khoản khác. Khi fetch remote để phân tích, server vẫn phải **xác thực và phân quyền read**. Nếu A mất quyền đọc báo cáo trong lúc offline:

- Không cố dùng token B hoặc tài khoản có quyền cao hơn để lấy remote.
- Giữ local draft đã được user lưu theo chính sách, báo trạng thái bị chặn và đường hỗ trợ/kháng nghị hợp lệ.
- Không hiển thị bản remote nếu account không được phép đọc.
- Khi A logout, áp dụng session fence và chính sách dọn data local riêng, không giữ conflict bundle để B truy cập.

### 17.3. Rebase không phải overwrite

Khi user chọn một proposal sau khi xem r13:

```text
Original:
  base = serverRevision 12
  local = A draft revision 7
  remote = serverRevision 13

Resolver:
  proposal = changes accepted by user/domain against r13
  new outbox operation = op-A-101-merge-02
  new baseRevision / ETag = revision 13
  previous operation = superseded/resolved in local journal

Send:
  If-Match: ETag(r13)
  Idempotency-Key: op-A-101-merge-02

Server:
  ACK -> store new revision, mark exact operation synced
  412 again -> fetch new remote revision and re-evaluate
```

**Tuyệt đối không** tái sử dụng `Idempotency-Key` của operation cũ cho một **payload khác** nếu backend định nghĩa idempotency key cố định theo request body/intent. Operation mới đại diện cho một **ý định merge mới**, nên cần ID mới; giữ quan hệ tới operation cũ trong audit/outbox. Nếu chỉ retry **cùng** request do timeout, mới dùng **cùng operation ID**.

### 17.4. Người dùng sửa local thêm trong lúc conflict đang mở

Giả sử màn hình conflict được mở cho local revision 7. Trong lúc người dùng đang xem, một thiết bị khác hoặc một form khác trong app lưu local revision 8. Nút “Áp dụng lựa chọn” dựa trên revision 7 **không được** ghi đè revision 8.

Giải pháp:

- Mỗi conflict bundle có `localDraftRevision` và `remoteRevision`.
- Khi user xác nhận, repository dùng **conditional update**: chỉ chuyển bundle sang merge-pending nếu local revision/lease/remote base vẫn phù hợp.
- Nếu local đã thay, tải lại bundle/recompute rồi yêu cầu xác nhận với dữ kiện mới.
- Nếu server cũng đã đổi từ r13 sang r14, request `If-Match(r13)` bị từ chối; cần re-evaluate, không tự bỏ precondition.
- Trạng thái conflict, quyết định user và operation mới được commit atomically **trong local DB** để không gửi cả operation cũ lẫn mới như hai thay đổi cạnh tranh.

## 18. Giao diện giải quyết xung đột phù hợp nghiệp vụ

Không phải mọi conflict đều đáng làm user phải đọc diff. UI tốt chỉ hỏi khi **máy không thể quyết định an toàn** và đưa ra hệ quả dễ hiểu.

### 18.1. Ba mức UI

| Mức | Điều kiện | UI gợi ý |
|---|---|---|
| **Tự xử lý an toàn** | Các field độc lập, không domain veto, rule đã chốt | Giữ trạng thái chờ, thông báo merge thành công sau ACK nếu cần |
| **Cần người dùng chọn** | Cùng field bị sửa khác nhau, vẫn có quyền chỉnh sửa | So sánh local/remote/base, cho chọn/tự nhập |
| **Bị chặn bởi workflow/quyền** | Đã approved, đã xóa, không có quyền, hết hạn nghiệp vụ | Giải thích lý do, giữ local draft và hành động phù hợp (xin mở khóa, tạo bản nháp mới...) |

### 18.2. Ví dụ màn hình giải quyết priority

```text
Công việc: CV-101 — Cần xem lại thay đổi

Bản trên thiết bị của bạn:
  Mức ưu tiên: Cao
  Đã lưu ngoại tuyến (chưa được máy chủ xác nhận)

Bản hiện hành trên hệ thống:
  Mức ưu tiên: Khẩn cấp
  Có thay đổi của người quản lý

Lựa chọn (chỉ khi workflow cho phép):
  ○ Giữ "Cao" của tôi
  ○ Dùng "Khẩn cấp" trên hệ thống
  ○ Trao đổi/xin xác nhận

Thông báo quan trọng:
  Báo cáo hiện đã được phê duyệt.
  Bạn không thể ghi đè trực tiếp; hãy yêu cầu mở lại.

Nút:
  Xem khác biệt | Giữ bản nháp | Yêu cầu mở lại
```

UI cần đặt **domain blocker** trước các nút gây ấn tượng “có thể lưu”. Với ví dụ đã approved, **không cho nhấn “Ghi đè lên hệ thống”**; việc lựa chọn priority chỉ là một proposal/nội dung đề nghị, không được thực hiện nếu server chưa mở quyền. Không gắn label “Đã đồng bộ” khi người dùng mới chọn proposal.

### 18.3. Những chi tiết UX thường bị bỏ quên

- **Nguồn dữ liệu:** “Trên thiết bị của bạn” khác “Trên hệ thống”; đừng gọi bản server “bản đúng” nếu đang so thay đổi chưa được review.
- **Thời gian:** có thể hiển thị theo server time hoặc metadata hỗ trợ, nhưng đừng dùng client timestamp sai lệch làm quyền quyết định.
- **Phạm vi:** nêu trường nào tự merge, trường nào còn conflict, tránh một badge đỏ cho cả báo cáo mà không giải thích.
- **Diff văn bản:** giữ tiếng Việt có dấu, emoji và ký tự Unicode đúng; không cắt theo đơn vị UTF-16 giữa surrogate pair.
- **Mất mạng giữa review:** lựa chọn có thể được **lưu cục bộ**, nhưng chưa được coi là server accepted.
- **Accessibility:** VoiceOver/TalkBack đọc “Bản của bạn”/“Bản trên hệ thống”, nhóm radio có label rõ, focus về heading khi conflict thay đổi, hỗ trợ Dynamic Type/font scaling.
- **Khả năng hồi phục:** cho phép “Để sau” nếu có quyền, không tự xóa draft; giữ quyết định trên thiết bị qua process death.
- **Conflict lại lần nữa:** nếu remote đổi trong lúc user chọn, báo rõ “Hệ thống đã có thay đổi mới, cần xem lại”, không silently force overwrite.
- **Thông báo:** không gửi nội dung nhạy cảm của report trong push/lock-screen notification; chỉ thông báo cần review theo policy.
- **Quyền hạn:** nút “Dùng bản của tôi” vẫn phải được backend kiểm tra; không cho user tự giả mạo vai trò manager.

### 18.4. Không biến mọi chỉnh sửa thành modal dialog

Nếu người dùng phải giải quyết conflict từng item khi đồng bộ sau nhiều ngày offline, thao tác có thể không sử dụng được. Cần tự merge các sự kiện **an toàn** (ví dụ hai note độc lập), nhóm conflict theo công việc và có **inbox “Cần xem lại”** thay vì gián đoạn liên tục. Tuy nhiên **không được hy sinh bất biến nghiệp vụ để tránh hiển thị dialog**.

## 19. Đồng bộ nhiều thực thể và thứ tự phụ thuộc

Một công việc có thể gồm title, checklist, ảnh, sự kiện audit và approval. Chúng không nhất thiết được merge cùng một cách.

### 19.1. Ảnh đính kèm là object độc lập

Giả sử A thêm `photo-A-7`, B thêm `photo-B-3`. Nếu cả hai attachment có ID riêng và quyền hợp lệ, backend có thể nhận cả hai. Không ghi đè nguyên mảng `attachments` bằng snapshot từ client cuối cùng.

Phương án:

1. Lưu file source persistent, tính checksum nếu cần, cấp `fileId`/`operationId` ổn định.
2. Upload file qua API/transfer theo nền tảng; backend xác thực file, owner, checksum và idempotency.
3. Chỉ sau khi có media ID/server ACK, gửi domain operation `AttachMedia(taskId, mediaId)` với revision phù hợp.
4. Nếu task đã deleted/approved và không cho thêm file, dừng ở blocked workflow; không attach lặng lẽ.
5. File nguồn chưa ACK phải còn đủ lâu cho retry; không xóa ảnh chỉ vì WorkManager/BGTask báo “đã chạy”.

### 19.2. Quan hệ giữa công việc và comment

Nếu comment là event độc lập:

```text
CreateComment(eventId=evt-A-33, taskId=CV-101, body=...)
```

thì B thay priority của task không nhất thiết cản comment A. Nhưng nếu task đã đóng và policy cấm bình luận, backend vẫn phải từ chối. **Event append-only không vượt quyền/điều kiện workflow**.

### 19.3. Tránh vòng lặp conflict do nhiều operation cũ

Nếu A offline sửa title 3 lần liên tục, có thể:

- **Coalesce** các thay đổi không cần giữ từng bước thành **một pending state** dựa trên base server hiện tại, nếu audit/product cho phép.
- Hoặc lưu event riêng nếu từng thao tác cần audit/undo/đồng bộ.

Không enqueue ba WorkRequests mỗi cái ghi toàn bộ snapshot để tự đè nhau khi retry không theo thứ tự. Xác định **một chủ sở hữu sync theo entity** hoặc một scheduler có ordering/dependency rõ; backend vẫn giữ precondition và idempotency, không dựa vào thứ tự thực thi tự phát của OS.

## 20. Xóa, khôi phục và các yêu cầu về tính nhất quán

### 20.1. Khi người dùng bấm Xóa offline

Không xóa record khỏi database và quên luôn nguồn gốc nếu việc xóa cần đồng bộ. Thường cần:

- Local tombstone hoặc trạng thái `DELETE_PENDING` để UI ẩn record theo ý định của user nhưng giữ metadata.
- Operation `DeleteTask(entityId, baseRevision, operationId)` có scope/owner.
- Khi server ACK, cập nhật tombstone/retention theo policy; khi remote đã đổi, resolution rule phải biết có thay đổi chưa được người dùng nhìn thấy.
- Một hành động “Khôi phục” phải là **domain command mới** có quyền/validation, không phải tự phát lại snapshot cũ với upsert.

### 20.2. Delete vs delete

Nếu A và B đều muốn xóa cùng record, điều đó **có thể** là cùng ý định, nhưng backend cần định nghĩa semantics idempotent:

- Gửi cùng operation ID lặp phải trả kết quả nhất quán.
- Hai operation ID khác nhau yêu cầu xóa cùng entity có thể được coi là “đã xóa” thay vì tạo lỗi, **nếu** policy cho phép và không có hiệu ứng phụ cần chạy hai lần.
- Audit vẫn cần nhận diện ai đã xóa và trạng thái cuối.

Đừng coi mọi 404 là thành công xóa: có thể client không có quyền xem record, ID chưa từng tồn tại hoặc resource bị ẩn vì tenant/authorization. Contract phải phân biệt đủ bằng safe error code.

### 20.3. Thay đổi quyền trong lúc offline

Một user có quyền sửa ở revision 12, nhưng tới revision 13 người quản lý thu hồi quyền. Khi đồng bộ:

1. Server từ chối bằng auth/authorization response phù hợp, không chỉ vì version.
2. Client không âm thầm “nâng quyền” hoặc gửi bằng token người dùng khác.
3. Bản nháp local được giữ hoặc dọn theo policy bảo mật, giải thích với user.
4. Nếu quyền mới cho phép gửi một yêu cầu điều chỉnh khác, biến đổi thành **domain command được hỗ trợ**, không ghi đè trực tiếp.

**Lưu ý privacy:** không hiển thị snapshot của tenant/account khác khi cố giải quyết conflict. Remote snapshot chỉ được lấy sau khi server kiểm tra read permission hiện tại.

## 21. Giới hạn retry, lỗi mạng và thứ tự callbacks

### 21.1. Retry không có nghĩa làm lại merge từ đầu ngay lập tức

| Tình huống | Cách xử lý |
|---|---|
| Mất mạng/timeout | Giữ pending, retry với backoff; nếu kết quả không rõ, kiểm tra cùng operation ID |
| HTTP 429 | Tôn trọng rate-limit/backoff contract, không spam server |
| HTTP 500/503 | Retry có giới hạn, giữ local data |
| HTTP 412 | Fetch remote, kiểm tra base; tạo conflict/proposal |
| HTTP 409 | Parse domain error code; có thể stale, workflow locked hoặc business conflict |
| HTTP 401 | Xử lý auth/session; không dùng token account khác |
| HTTP 403 | Quyền bị từ chối; không retry vô hạn cùng payload |
| HTTP 404/410 | Có thể deleted/removed; cần deletion policy, không tự upsert |
| HTTP 422 | Validation/domain schema lỗi; giữ local blocked, không retry mù |
| App bị kill giữa request | Local outbox còn, attempt có thể được chạy lại |
| Callback cũ sau khi account switch | So lease + operation ID + local revision trước DB/UI update |

### 21.2. Thời gian và giới hạn thực thi

- Android `WorkManager` có thể trì hoãn do constraints, Doze, battery, process scheduling. Nó **không bảo đảm chính xác thời điểm**.
- iOS `BGTaskScheduler` là cơ hội OS cấp theo policy, không phải cron. Với file transfer dùng background `URLSession` nếu phù hợp bài toán.
- Một conflict review có thể tồn tại **nhiều ngày** và phải giữ snapshot, audit, bản nháp qua app restart.
- Khi server xoay schema/version hoặc policy, client offline cũ có thể gửi operation với format đã lỗi thời. Cần protocol/version compatibility, migration hoặc thông báo cập nhật app, không parse patch cũ thành dữ liệu mới theo giả định.
- Hạn chế số lần auto rebase liên tiếp; nếu remote thay đổi quá nhanh, chuyển sang needs-review thay vì loop tới khi pin hết.

### 21.3. Cơ chế chống cập nhật stale trong local DB

Một callback ACK của operation `op-A-101-r12-1` chỉ được đánh dấu synced khi:

1. Account/session lease còn được phép và record thuộc cùng scope.
2. Operation ID đúng, chưa bị supersede/revoked.
3. Local draft revision khớp revision đã gửi hoặc update chỉ áp vào operation cũ, **không** đánh dấu nhầm một draft mới hơn.
4. Server ACK có revision/snapshot hợp đồng phù hợp.

Ví dụ A đang gửi local revision 7, trong lúc chờ user lưu local revision 8. ACK r7 **không** chứng minh r8 đã được đồng bộ. Nếu code đặt `tasks.synced = true WHERE taskId = CV-101` sẽ làm sai trạng thái.

## 22. Quyền, audit và bảo mật khi merge

### 22.1. Authority không thuộc thuật toán merge của UI

Backend phải là nơi kiểm tra:

- Account/tenant, quyền sửa field và vai trò approve/reopen.
- Trạng thái workflow hiện hành, điều kiện bất biến.
- Idempotency key và khả năng replay operation.
- Base revision/ETag và các domain operations.
- Audit người thực hiện, lý do giải quyết, revision trước/sau, operation ID.

Client có thể xây một proposal hợp lệ theo dữ liệu nó có, nhưng server vẫn được quyền **từ chối** nếu thông tin đã thay đổi hoặc user mất quyền.

### 22.2. Không log dữ liệu nhạy cảm trong conflict bundle

| Có thể quan sát | Không nên ghi vào log |
|---|---|
| Mã lỗi `STALE_REVISION`/`APPROVAL_LOCKED` | Raw access/refresh token, cookie |
| Operation ID giảm nhạy cảm | Toàn bộ nội dung báo cáo/ghi chú riêng tư |
| Base/remote revision, local revision | Attachment bytes, signed upload URL |
| Merge strategy ID/version | Thông tin cá nhân trong full JSON diff |
| Số field tự merge/needs review | Private key hoặc credentials của backend |
| Số lượt rebase và kết quả ACK | Raw account email/phone trong work tag |

Nếu việc audit bắt buộc lưu old/new value, cần kho bảo mật, phân quyền xem, retention và mã hóa phù hợp; **không dùng console log hoặc crash analytics thô** thay cho hệ thống audit.

### 22.3. Thay đổi merge rule là thay đổi contract

Nếu bản phát hành sau đổi rule priority từ **manual-review** sang **max-priority-wins**, các outbox cũ đã được lưu dưới chính sách trước có thể bị xử lý khác. Nên lưu `mergePolicyVersion`/operation schema version khi cần, hỗ trợ migration và xác minh backend–client đồng thuận.

**Đừng silently reinterpret** các quyết định có ảnh hưởng lớn (phê duyệt, quyền, tài chính) chỉ vì client mới đã cập nhật code. Nếu thay rule, cần review product/security, test trên bản cũ và phương án rollback.

## 23. Chiến lược kiểm thử conflict ở ba tầng

### 23.1. Unit test: giải thuật và quy tắc nghiệp vụ

Unit test phải chứng minh **từng nhánh** ba chiều (local-only, remote-only, both-same, both-different), nhưng cũng cần:

- Field bị xóa khác với field không đổi; null/absent semantics rõ.
- Đồng thời thêm **hai checklist item khác ID** có thể merge nếu domain cho phép.
- Xóa item ở A và sửa/giữ item ở B không được mặc định union hồi sinh.
- Remote `approved` chặn auto merge field đã bị khóa.
- Server-authoritative stock/reservation không dùng LWW hoặc cộng cả hai snapshot.
- LWW (nếu có) phải chọn một giá trị **theo tie-breaker đã được thiết kế**, không dùng giờ từ thiết bị tự ý.
- Remote tombstone gặp local update tạo conflict theo chính sách.
- Retry cùng operation ID không tạo hai event; tạo merge proposal mới phải có operation ID mới.
- Callback ACK local revision 7 không đánh dấu revision 8 là synced.

Unit test có thể dùng in-memory fixtures và fake clock, nhưng **không chứng minh** hệ điều hành thực thi background task khi app đã bị kết thúc.

### 23.2. Integration test: DB + mock backend

Một mock backend **có version/precondition thực sự** nên:

1. Tạo CV-101 r12 và cho Android A đọc snapshot.
2. Giữ A offline, cho A commit local draft + outbox.
3. Cho iOS B gửi update, server commit r13.
4. Khi A có mạng, server trả 412 cho If-Match(r12).
5. A tải r13, resolver nhận `base(r12), local(A), remote(r13)`.
6. Kiểm tra title/notes independent, priority needs-review và approval domain blocker.
7. Trong lúc user quyết định, cho B cập nhật tiếp thành r14; request rebase r13 phải bị từ chối, không force write.
8. Giả lập server commit rồi **mất ACK**; client retry đúng operation ID và nhận kết quả idempotent.
9. Test account switch trước khi callback ACK; lease cũ không cập nhật UI/repository của B.

Đừng tạo mock chỉ “luôn trả 409” rồi gọi đó là test optimistic concurrency: phải kiểm tra backend **atomic compare-and-set** hoặc một giả lập đủ sát. Nếu dùng fake response để unit test client error mapping, ghi rõ nó không kiểm chứng server transaction.

### 23.3. Device/E2E trên Android và iOS

- **Android:** Room transactions, WorkManager schedule/retry, app background, process death, xoay màn hình, thiết bị mất mạng, Doze/battery saver, nhiều tài khoản.
- **iOS:** Core Data/SwiftData/SQLite persistence theo implementation, URLSession, BGTaskScheduler/foreground fallback, iPhone/iPad thật, user force-quit khác system termination.
- **Cả hai:** mở conflict review, chuyển app background, kill process trong môi trường test được phép rồi mở lại, xác nhận bundle/bản nháp còn, không coi state UI trong RAM là dữ liệu đã lưu.
- **Backend:** test tranh chấp hai request thật tới cùng revision, transaction không để cả hai cùng commit dựa trên base cũ; auth/authorization hoạt động ngay khi policy đổi.
- **App upgrade:** migration schema giữ operation IDs, base snapshots và conflict bundles. Nếu dữ liệu cũ không được diễn giải an toàn, đưa vào trạng thái cần review, không tự xóa.

Không có SLA chắc chắn WorkManager/BGTask sẽ chạy trong một số giây. Test scheduler thực trên thiết bị phải ghi **thời điểm thực tế**, network/pin/OS version. Dùng `BLOCKED` khi chưa quan sát được cơ hội thực thi, không tự coi “enqueue thành công” là “đã đồng bộ”.

## 24. Ma trận kiểm thử phát hiện xung đột và merge

Các mã dưới đây là **kịch bản đề xuất**, **chưa phải kết quả test đã chạy**. Ghi `PASS` khi đã thực thi và có bằng chứng đúng expected; `FAIL` khi đã chạy nhưng sai; `BLOCKED` nếu thiếu backend/thiết bị/điều kiện; `N/A` nếu tính năng không áp dụng và có lý do.

| Mã | Điều kiện/thao tác | Kỳ vọng | Lớp |
|---|---|---|---|
| **OFC-01** | A đọc CV-101 r12 rồi lưu local khi offline | Base r12, local draft và pending operation commit cùng nhau | Repository |
| **OFC-02** | Lưu local transaction fail | Không báo Saved, không tạo outbox orphan | DB integration |
| **OFC-03** | Server chưa đổi r12, A gửi If-Match(r12) | Commit thành revision mới, ACK đúng operation | Backend |
| **OFC-04** | B commit r13 trước A gửi r12 | Backend từ chối stale precondition, không mất local | Backend/API |
| **OFC-05** | API dùng ETag mạnh; A gửi If-Match cũ | HTTP 412 theo contract, không âm thầm overwrite | HTTP integration |
| **OFC-06** | API trả 409 do approval lock | Phân loại domain blocker, không coi mọi 409 là stale | Error mapping |
| **OFC-07** | Thiếu If-Match khi API yêu cầu precondition | Reject theo contract, ví dụ HTTP 428 | Backend |
| **OFC-08** | L = B, R khác B | Merge lấy remote | Unit |
| **OFC-09** | R = B, L khác B | Merge lấy local | Unit |
| **OFC-10** | L = R khác B | Không tạo conflict giả | Unit |
| **OFC-11** | L và R khác B, khác nhau | Field conflict rõ local/remote/base | Unit |
| **OFC-12** | Title chỉ A sửa, notes chỉ B sửa | Proposal giữ cả hai nếu không domain veto | Unit/domain |
| **OFC-13** | Priority A=high, B=urgent, base=normal | Needs-review hoặc rule domain đã chốt, không LWW ngầm | Domain |
| **OFC-14** | Hai bên thêm item ID khác nhau vào checklist | Có thể merge add nếu semantics cho phép | Domain set |
| **OFC-15** | A xóa checklist item, B còn item cũ | Không tự union hồi sinh item đã xóa | Set semantics |
| **OFC-16** | Hai bên dùng cùng ID event do retry | Event append đúng một lần | Idempotency |
| **OFC-17** | Hai note có event ID riêng biệt | Cả hai tồn tại, không mất note | Append-only |
| **OFC-18** | B approved r13 khi A có local draft r12 | Không auto ghi vào report đã khóa | Workflow |
| **OFC-19** | A mất quyền chỉnh sửa khi offline | Server chặn, client giữ draft theo policy | Authorization |
| **OFC-20** | A chưa có quyền đọc remote của tenant khác | Không fetch/hiển thị dữ liệu không được cấp quyền | Security |
| **OFC-21** | A update dựa trên r12, B xóa ở r13 | Tombstone/delete conflict, không hồi sinh bằng upsert | Delete/update |
| **OFC-22** | A và B cùng xóa record | Xử lý theo delete idempotency/domain contract | Delete/delete |
| **OFC-23** | Tombstone bị garbage collect quá sớm | Regression bắt được client offline cũ hồi sinh record | Retention |
| **OFC-24** | Device clock của A nhanh 2 giờ | Không ưu tiên A chỉ do timestamp tương lai | Clock |
| **OFC-25** | Hai backend requests cùng base r12 tới đồng thời | Atomic CAS chỉ cho kết quả hợp lệ, không lost update | Backend concurrency |
| **OFC-26** | A/B muốn dùng vật tư 7 và 6 từ tồn 10 | Server không cho tổng tồn thành -3 | Business invariant |
| **OFC-27** | Server commit nhưng ACK thất lạc | Retry cùng operation ID/reconcile, không tạo conflict giả | Network/backend |
| **OFC-28** | Retry sau timeout dùng operation ID mới | Regression cảnh báo duplicate effect; implementation chuẩn giữ ID | Idempotency |
| **OFC-29** | Server trả 429/503 | Backoff, local pending còn, không flood | Retry |
| **OFC-30** | Server trả 401/403 | Không tự merge hoặc retry vô hạn bằng token khác | Auth |
| **OFC-31** | User mở conflict bundle, app bị OS kill | Bundle/base/local/remote còn sau restart | Persistence |
| **OFC-32** | User đang review local r7, local đã sang r8 | Không ghi đè r8 bằng proposal r7 | Conditional local update |
| **OFC-33** | User review remote r13, server đã sang r14 | If-Match r13 fail và conflict được kiểm tra lại | Rebase |
| **OFC-34** | Proposal mới tạo sau review | ID mới, operation cũ superseded, không gửi hai lần cạnh tranh | Outbox |
| **OFC-35** | ACK op r7 tới khi local có r8 | Chỉ đánh dấu đúng operation/revision, r8 còn pending | Local race |
| **OFC-36** | A logout rồi B login trước callback A | Không ghi conflict/ACK của A vào store/UI B | Account isolation |
| **OFC-37** | Android WorkManager ENQUEUED, mạng offline | UI chờ đồng bộ, DB/bản nháp bền vững | Android offline |
| **OFC-38** | Android process bị hệ thống kết thúc khi sync | Outbox sống qua process death, phục hồi theo OS policy | Android device |
| **OFC-39** | iOS BG task chưa được OS cấp | App vẫn hiển thị local/pending, có foreground path | iOS device |
| **OFC-40** | iOS user force-quit trước background sync | Không hứa OS tự chạy như system termination; dữ liệu còn | iPhone device |
| **OFC-41** | Thêm hai ảnh A/B với file ID riêng | Giữ cả hai theo domain, source chưa ACK không bị xóa | Attachment |
| **OFC-42** | Upload ảnh đã thành công, attach bị khóa do approval | Không attach sai quyền, file/state xử lý theo policy | File/workflow |
| **OFC-43** | App nâng cấp schema khi conflict bundle chưa review | Migration giữ intent/revisions hoặc chuyển needs-review an toàn | Upgrade |
| **OFC-44** | Merge strategy được thay đổi giữa các release | Rule version tương thích hoặc migration, không âm thầm diễn giải lại | Compatibility |
| **OFC-45** | Tạo nhiều conflict trên cùng form dài | Nhóm hợp lý, screen reader đọc rõ local/remote, không mất draft | UX/a11y |
| **OFC-46** | Conflict bundle chứa dữ liệu nhạy cảm | Log không có token/raw diff/attachment, access theo account | Privacy |
| **OFC-47** | WorkManager SUCCEEDED/BGTask completed nhưng còn pending | UI dựa vào repository/ACK, không báo synced giả | State |
| **OFC-48** | User bấm “Giữ bản của tôi” khi report approved | Không bypass workflow; yêu cầu mở lại/điều chỉnh | Authorization/UX |

### 24.1. Các ca ưu tiên cho vòng đầu

Để kiểm chứng tính đúng của kiến trúc thay vì chỉ UI, ưu tiên `OFC-01/02`, `OFC-04/05`, `OFC-08..13`, `OFC-18/19`, `OFC-21`, `OFC-25..27`, `OFC-31..36` và `OFC-47/48`. Đây là các điểm có thể gây **mất sửa đổi, tạo bản ghi trùng, xóa sai, vượt quyền hoặc ghi đè bản mới**. Các ca OS-specific cần máy thật nếu kết luận liên quan process death và background execution.

### 24.2. Mẫu biên bản cho một xung đột có kiểm soát

```text
Case: OFC-18
App build: [version/build/variant]
Thiết bị: [Android API / iOS version, máy thật/simulator]
Backend fixture: CV-101 revision 12
User/session fixture: A (Android), B (iPhone)
Local A: title sửa, priority = high, base = r12
Remote B: notes sửa, priority = urgent, approval = approved
Server expected revision after B: r13
Steps:
  1. Seed CV-101 r12 và cho A đọc base.
  2. Ngắt mạng A; lưu local A, kiểm tra DB/outbox.
  3. B commit r13 và approved theo backend test contract.
  4. Khôi phục mạng A; gửi request với If-Match(r12).
  5. Quan sát 412, tải r13, kiểm tra conflict bundle.
  6. Mở conflict UI, thử chọn giữ title/priority của A.
Expected:
  - Không có lost update; local A vẫn còn.
  - Title/notes có proposal cấp field.
  - Priority cần quyết định theo policy.
  - Approved chặn sửa trực tiếp; không có forced overwrite.
  - UI không báo synced nếu server chưa ACK hợp lệ.
Actual: [ghi thực nghiệm, không bịa]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [request ID/ETag test, DB state, server revision,
           screenshot đã ẩn PII, trạng thái operation]
```

**Ghi rõ loại thời gian** trong log (server receive time hay device display time). Khi phân tích thứ tự, ưu tiên server revision và operation ID hơn timestamp thiết bị. Không chia sẻ token thật, nội dung nhạy cảm của báo cáo hoặc signed upload URL trong bằng chứng.

## 25. Những lỗi thiết kế thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Bản nháp của A biến mất ngay sau đồng bộ | Client replace local bằng remote khi gặp stale revision | Persist base/local/remote và conflict bundle trước |
| Server bị ghi đè bất ngờ | API không có precondition/atomic CAS | If-Match/server revision check trong transaction |
| Hai request cùng thắng r12 | Server so version ngoài transaction hoặc bỏ kiểm tra affected rows | Atomic conditional write + DB invariant |
| Hai thay đổi khác field cũng tạo dialog không cần thiết | So local với remote, không giữ base | Three-way merge sau domain validation |
| App tự chọn priority sai | Dùng LWW mặc định | Field/domain policy rõ, manual review |
| Báo cáo approved bị ghi title mới | Chỉ merge theo field, không kiểm tra workflow | Server-authoritative domain veto |
| Item đã xóa xuất hiện lại | Dùng union snapshot danh sách có remove | Tombstone/add-remove semantics |
| Record đã bị xóa được tạo lại | Upsert cũ khi không tìm thấy remote | Delete/version/tombstone contract |
| Tồn kho thành âm | Hai client offline trừ số và server cộng cả hai | Server reservation/ledger transaction |
| Mất ACK làm hiện “có người sửa” giả | Retry không dùng operation ID cũ/idempotency | Reconcile operation, same key on same request |
| Server từ chối 403 rồi worker retry mãi | Nhầm auth với network | Blocked auth, permission UX |
| UI báo synced sau WorkManager success | Nhầm scheduler với backend ACK | Repository state và operation/revision |
| User chọn merge r13 nhưng remote đã r14 | Rebase không precondition | If-Match mới, re-evaluate khi stale |
| ACK r7 đánh dấu r8 synced | Update theo taskId chung | Conditional update theo localRevision/operationId |
| A logout, B login, conflict A hiện trong B | Không gắn account/session lease | Scope + generation + fence |
| Schema mới không đọc được offline patch cũ | Không version schema/policy | Migration, compatibility, needs-review |
| Lưu toàn bộ full JSON vào logs | Debug tiện nhưng rò dữ liệu | Safe telemetry, audit store có quyền |
| Conflict review biến mất khi app đóng | Chỉ giữ trong ViewModel/SwiftUI @State | Persist conflict bundle trong DB |
| Conflict loop làm hao pin | Retry tức thì sau mọi 409/412 | Backoff, max auto rebase, review |
| “Giữ bản của tôi” bỏ qua approval lock | UI quyết định quyền thay server | Backend authorization/transition API |

## 26. Quy trình review kiến trúc và triển khai

**Bước 1 — Liệt kê loại thay đổi.** Phân biệt replace field, add event, add/remove item, delete/restore, approval, reserve/consume. Viết ai có quyền làm offline.

**Bước 2 — Chốt nguồn revision.** Backend cấp ETag hoặc revision theo resource, cùng hợp đồng precondition và mã lỗi. Quyết định 409/412/428 tương ứng với trường hợp nào.

**Bước 3 — Chốt quy tắc theo field và workflow.** Định nghĩa merge tự động, conflict cần review, thao tác server-authoritative và các bất biến. Không mặc định LWW cho mọi trường.

**Bước 4 — Thiết kế local outbox.** Transaction lưu base + local draft + operation ID/payload + accountScope. Hỗ trợ mất ACK và process death.

**Bước 5 — Triển khai backend CAS + idempotency.** Một request ghi không được vượt version check, quyền và domain validation; xử lý cùng operation ID lặp mà không nhân đôi.

**Bước 6 — Viết resolver thuần logic.** Unit test các nhánh three-way, nullable/absent semantics, deletion, set operations và domain veto.

**Bước 7 — Tích hợp networking theo OS.** Android Room/Retrofit/WorkManager; iOS persistent store/URLSession/BGTaskScheduler/foreground sync. Không hứa lịch OS chính xác.

**Bước 8 — Làm conflict UI.** Hiển thị nguồn local/remote, khác biệt quan trọng, quyền/phê duyệt, có hành động giữ bản nháp hoặc yêu cầu xem lại, hỗ trợ accessibility.

**Bước 9 — Kiểm soát race.** Callback đến muộn, login/logout, r7 ACK khi r8 đã lưu, remote đổi trong lúc review, server commit rồi mất ACK, schema migration.

**Bước 10 — Kiểm thử và giám sát.** E2E hai thiết bị, các HTTP/DB failure points, metrics conflict rate/resolve rate/retry loop mà không log PII.

### 26.1. Checklist code review

| Câu hỏi | Điều cần chứng minh |
|---|---|
| Mọi write có precondition thích hợp? | ETag/revision contract và backend atomic check |
| Có giữ base và local draft? | Readback local DB khi conflict |
| Có idempotency cho retry? | Repeated same operation ID không tạo effect đôi |
| Có phân biệt 409/412/401/403/422? | Error mapping theo API |
| Có phân biệt independent vs same-field edits? | Three-way unit tests |
| Domain veto sau field merge? | Approval/stock/deletion tests |
| Có ngăn stale callback ghi r8/B? | Conditional commit + session fence |
| Có giữ conflict qua process death? | Durable conflict bundle |
| Có kiểm soát xóa/tombstones? | Delete/update + old replica tests |
| Có bảo vệ file đính kèm chưa ACK? | Manifest/outbox + backend ACK test |
| UI có giải thích local/remote và hậu quả? | UX/accessibility tests |
| Có test OS/background thật nếu cần? | Báo cáo Android/iOS device thật |

## 27. Bài thực hành: giải quyết CV-101 mà không làm mất dữ liệu

### 27.1. Dữ kiện đầu vào

Sử dụng **chỉ một** tình huống này, không cộng dồn với bài toán tồn kho ở mục 11:

**Server tại revision 12 (base):**

```json
{
  "id": "CV-101",
  "serverRevision": 12,
  "title": "Kiểm tra máy bơm",
  "notes": "Đã kiểm tra van",
  "priority": "normal",
  "checklist": [
    {"id": "van", "label": "Van", "checked": true}
  ],
  "approvalStatus": "draft"
}
```

**Android A lưu offline sau khi đã tải r12:**

```json
{
  "localRevision": 7,
  "baseRevision": 12,
  "title": "Kiểm tra máy bơm số 2",
  "notes": "Đã kiểm tra van",
  "priority": "high",
  "addedChecklistItem": {
    "id": "ong-dan",
    "label": "Ống dẫn",
    "checked": false
  },
  "operationId": "op-A-101-r12-1"
}
```

**iOS B gửi online, server chấp nhận revision 13:**

```json
{
  "id": "CV-101",
  "serverRevision": 13,
  "title": "Kiểm tra máy bơm",
  "notes": "Đã kiểm tra van và áp suất",
  "priority": "urgent",
  "checklist": [
    {"id": "van", "label": "Van", "checked": true},
    {"id": "cam-bien", "label": "Cảm biến", "checked": false}
  ],
  "approvalStatus": "approved"
}
```

**Quy tắc miền được chốt cho bài:**

- Khi báo cáo ở `draft`, title/notes có thể dùng three-way merge cấp field khi không xung đột; các mục checklist *chỉ thêm* theo ID có thể gộp nếu không trùng.
- Priority đổi đồng thời sang **hai giá trị khác nhau** cần người có thẩm quyền chọn; không mặc định highest-wins/LWW.
- Khi báo cáo đã `approved`, server không cho sửa trực tiếp title, notes, priority hoặc checklist; chỉ cho gửi **yêu cầu mở lại/điều chỉnh**, nếu được cấp quyền. Đây là rule giả định cho bài.
- Mọi thao tác ghi dùng server precondition và idempotency. Client chỉ được hiển thị `SYNCED` khi server ACK đúng operation/revision.
- A và B là hai tài khoản có quyền đối với cùng báo cáo trong phạm vi bài; mọi request vẫn được backend kiểm tra quyền thực tế.

### 27.2. Nhiệm vụ thực hiện

1. **Vẽ luồng** từ A lưu local r7 offline → B commit r13 → A gửi dựa trên r12 → server báo stale → tải r13 → resolver → conflict UI → yêu cầu mở lại.
2. **Thiết kế dữ liệu Room/iOS store** cho `baseSnapshot`, `localDraft`, `syncOperation`, `remoteSnapshot` và `conflictBundle`, gồm `accountScope` và generation.
3. **Viết giao thức API** có precondition bằng ETag hoặc revision và idempotency-key; chỉ ra nơi server cần atomic CAS.
4. **Thực hiện three-way** cho title, notes, priority; chỉ ra field nào có proposal an toàn và field nào cần review.
5. **Giải thích checklist**: vì sao thêm `ong-dan` và `cam-bien` có thể gộp nếu cả hai là add operations với ID ổn định, nhưng không thể dùng union snapshot khi có remove.
6. **Áp domain validation**: vì sao ngay cả title/notes độc lập cũng **không được tự commit** khi báo cáo đã approved?
7. **Thiết kế UI** cho A: hiển thị nháp local, bản server, priority conflict, approval blocker và lựa chọn hợp lệ.
8. **Giả lập stale lần hai**: sau khi user chọn proposal dựa trên r13, B cập nhật r14; bảo đảm If-Match r13 fail và không overwrite r14.
9. **Giả lập mất ACK**: server đã nhận một operation nhưng client timeout; retry cùng operation ID và chứng minh không có record/event trùng.
10. **Kiểm tra phiên**: A logout rồi tài khoản C login trước khi callback A tới; callback không được cập nhật UI/store của C.
11. **Kiểm tra attachment**: thêm file ảnh có `fileId` và pending upload; không xóa file nguồn khi stale hoặc chưa có backend ACK.
12. **Viết unit tests Kotlin/Swift** cho ba nhánh tự merge và conflict cùng field; thêm server integration test cho approval lock và atomic CAS.
13. **Thử nghiệm Android/iOS** theo khả năng: background/process death, offline, foreground fallback và reopen conflict bundle. Ghi `BLOCKED` nếu thiếu thiết bị để kiểm chứng OS behavior.
14. **Ghi báo cáo** expected/actual, revision và operation ID, lỗi HTTP, phương án merge, trạng thái DB và server ACK; không log token/PII.

### 27.3. Đáp án tự đối chiếu cho phép merge cấp field

Trước khi xem workflow lock:

| Thuộc tính | Kết luận |
|---|---|
| title | Chỉ A đổi so với base → proposal “Kiểm tra máy bơm số 2” |
| notes | Chỉ B đổi → proposal “Đã kiểm tra van và áp suất” |
| priority | A=high, B=urgent cùng khác base normal → **conflict** |
| checklist | Hai add operations khác ID có thể gộp thành `van + ong-dan + cam-bien` nếu không có remove/duplicate và domain cho phép |
| approvalStatus | Remote=approved, local=base=draft → remote wins về snapshot **và** workflow blocker |
| Được tự gửi proposal lên report đã approved? | **Không** theo rule bài; phải xin mở lại/điều chỉnh |
| Bản local A có được xóa khi 412? | **Không**, giữ đến khi quyết định và retention policy cho phép |
| Khi user nhấn “Giữ nháp” có thể báo synced? | **Không**, đây là local state |
| Khi được mở lại, gửi trên base nào? | Base/ETag mới mà server cung cấp, có precondition mới |
| Nếu server đổi nữa trong lúc review? | Fetch/re-evaluate, không force overwrite |

**Nhớ rằng** một “proposal đã tính ra” không có nghĩa nó được phép áp dụng. Domain validation là **vòng bảo vệ sau merge kỹ thuật**, và server phải kiểm tra lại tại thời điểm ghi.

### 27.4. Bài toán bổ sung độc lập: tồn kho

Không cộng số lượng này với checklist CV-101. Một kho có 10 đơn vị; hai nhân viên offline yêu cầu dùng 7 và 6. Hãy xác định:

\[
10 - (7+6) = -3
\]

Vì -3 vi phạm tồn kho không âm, **không được** auto merge thành một kết quả trừ cả hai rồi lưu. Hợp đồng đúng là ghi yêu cầu offline, backend xử lý transaction theo quyền/nguồn hàng. Nếu A được chấp nhận 7 trước, còn 3, thì B yêu cầu 6 phải bị từ chối hoặc cần điều chỉnh. Nếu B trước, có thể xử lý ngược. Đây là **quyết định nghiệp vụ**, không phải lỗi ba chiều của một field.

### 27.5. Tiêu chí đánh giá bài tập

| Hạng mục | Đạt khi |
|---|---|
| Phát hiện stale | Backend từ chối dựa trên revision/ETag đúng, không lost update |
| Phân tích đúng | Title, notes, priority, checklist, approval có kết luận riêng |
| Chính sách miền | Approval lock ngăn auto write dù field-wise proposal không xung đột |
| Bảo toàn dữ liệu | Local draft/outbox/conflict bundle không mất sau 412/process death |
| Rebase an toàn | Chỉ dùng base revision mới và precondition; có xử lý stale lần nữa |
| Retry/idempotency | Cùng request timeout giữ operation ID, không tạo effect đôi |
| Security | Account lease, authorization và thông tin audit đúng phạm vi |
| UX | Hiển thị local/remote và quyền lựa chọn; không báo synced giả |
| Kiểm thử | Có unit/integration/device evidence hoặc ghi BLOCKED trung thực |

### 27.6. Checklist nộp bài

- [ ] Đã phân biệt save local, pending, conflict, merge proposal và server ACK.
- [ ] Có snapshot base và serverRevision/ETag từ backend, không dựa duy nhất vào giờ thiết bị.
- [ ] API có conditional update và kiểm tra nguyên tử tại server.
- [ ] Same request retry dùng cùng idempotency key; merge intent mới dùng key mới.
- [ ] Resolver có bảng three-way cho từng field và domain veto.
- [ ] Không lấy set union cho danh sách có thể remove nếu chưa có rule.
- [ ] Delete/update và tombstone đã có semantics rõ.
- [ ] Có giải thích quyền và phê duyệt ở thời điểm server commit.
- [ ] Conflict bundle còn sau restart; không mất nháp khi nhận HTTP 412.
- [ ] Không dùng callback stale của tài khoản/phiên cũ để ghi record mới.
- [ ] Có state UI “Cần xem lại” và mô tả hậu quả lựa chọn.
- [ ] Bài test có PASS/FAIL/BLOCKED/N/A và bằng chứng không chứa secrets.

## 28. Câu hỏi tự kiểm tra

1. Tại sao offline-first không đồng nghĩa client có thể gửi mọi thay đổi và server luôn phải nhận?
2. Khác nhau giữa **server revision**, **local revision** và **operation ID** là gì?
3. Vì sao HTTP 412 thường liên quan tới precondition còn HTTP 409 có thể là business conflict?
4. `If-Match` có tác dụng gì? Vì sao ETag phải được xem là opaque token và ETag yếu không thích hợp cho strong comparison?
5. Tại sao cần giữ base snapshot để phân biệt “A sửa title, B sửa notes” với “cả hai sửa priority”?
6. Nếu local và remote đều đổi title sang **cùng** một chuỗi, có nhất thiết phải mở conflict dialog không?
7. Vì sao field-wise merge title/notes vẫn có thể bị từ chối khi remote report đã approved?
8. Với checklist chỉ có add operations, vì sao item ID ổn định giúp merge?
9. Nếu checklist hỗ trợ remove, vì sao phép union đơn giản có thể hồi sinh item đã xóa?
10. Server chỉ còn 10 đơn vị vật tư nhưng hai client offline yêu cầu 7 và 6; vì sao một phép cộng/trừ là không đủ?
11. Khi nào append-only events phù hợp hơn gửi cả danh sách snapshot?
12. Khi nào CRDT có lợi, và vì sao CRDT hội tụ không tự bảo đảm bất biến tồn kho/đặt chỗ?
13. Client timestamp sai 2 giờ có nên làm thay đổi local thắng một bản server không? Tại sao?
14. Nếu server đã commit nhưng ACK bị mất, vì sao không được coi revision mismatch khi retry là một chỉnh sửa cạnh tranh chắc chắn?
15. Vì sao user chọn “Giữ bản của tôi” không được biến thành một request bỏ If-Match?
16. Nếu remote đổi từ r13 sang r14 khi người dùng đang review r13, app phải làm gì?
17. Vì sao ACK cho local revision 7 không đồng nghĩa local revision 8 đã synced?
18. Một record bị xóa trên server nhưng client cũ offline vẫn sửa nó: tại sao cần tombstone hoặc deletion policy?
19. Vì sao cần persist conflict bundle thay vì chỉ dùng SwiftUI `@State`/Android ViewModel?
20. Một worker nền bị hệ điều hành trì hoãn có làm pending operation mất dữ liệu không nếu app thiết kế đúng?
21. Backend trả 403 lúc client sync lại, có được dùng account khác để gửi tiếp không?
22. Nên ghi gì vào telemetry để tìm lỗi conflict mà không làm lộ nội dung báo cáo hoặc token?

**Kết luận:** thiết kế ngoại tuyến đáng tin không chọn “phiên bản mới nhất” một cách máy móc. Hãy giữ local edit và base, để backend phát hiện stale write bằng revision/ETag cùng atomic precondition, áp dụng **three-way hoặc domain operations** cho những thay đổi an toàn, và dừng để người có thẩm quyền xem lại khi có xung đột cùng field, delete/update, approval, quyền hoặc bất biến mạnh. Mọi quyết định merge phải được gửi lại trên **base hiện hành** với idempotency và backend authorization; chỉ sau server ACK mới được nói “Đã đồng bộ”. Kết quả đúng là **không mất ý định người dùng, không ghi đè người khác, không vượt quy tắc nghiệp vụ và có thể khôi phục ngay cả khi ứng dụng mất mạng hoặc bị kết thúc**.





