# Gửi lại R1 sau khi mất phản hồi và xác minh N01 chỉ tăng từ phiên bản 3 lên 4

Ứng dụng sổ tay Android có thể hoạt động đúng khi mạng ổn định nhưng tạo **hai lần cập nhật cho cùng một lần người dùng bấm Lưu** khi phản hồi HTTP bị mất. Ví dụ, thiết bị gửi yêu cầu **R1** để cập nhật ghi chú **N01** đang ở phiên bản server **3**. Server đã ghi nội dung và tăng phiên bản lên **4**, nhưng đường truyền đứt trước khi response tới điện thoại. WorkManager tưởng thao tác chưa hoàn tất và gửi R1 lần nữa. Nếu backend coi lần gửi lại là một chỉnh sửa mới, phiên bản có thể thành **5**, lịch sử thay đổi bị nhân đôi, hoặc nội dung sửa sau bị ghi đè. Một client chỉ nhìn lỗi timeout cũng không biết liệu server **đã commit hay chưa**.

Đây là bài thực hành cuối trong chương **Hoàn thiện sổ tay**, thuộc lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: Kotlin/Jetpack Compose quản lý màn hình bằng ViewModel và luồng dữ liệu, lưu bền bằng Room, đồng bộ khi mất mạng và retry bằng WorkManager, kiểm thử trên thiết bị, sau cùng có thể đóng gói phát hành qua Google Play. Trọng tâm của bài **không phải** xây cả ứng dụng từ đầu mà là chứng minh một bất biến có thể kiểm tra từ đầu đến cuối:

> **Sau khi R1 đã được server commit thành công, việc gửi lại chính R1 một hay nhiều lần phải trả về cùng kết quả đã xác nhận, không tạo thêm lần tăng phiên bản. Với dữ kiện bài này, N01 chuyển đúng một lần từ serverVersion 3 sang 4 và không tự tăng lên 5.**

Chúng ta sẽ thiết kế **giao thức idempotency**, hàng đợi Room bền vững, Worker retry, UI Compose và bộ thử nghiệm có fault injection. Không dùng một response timeout làm bằng chứng “server chưa ghi”, không dùng một HTTP 200 làm bằng chứng “Room đã commit ACK”, và không dùng một lần bấm nút làm danh tính thao tác nếu client có thể tạo request ID mới sau crash.

## 1. Mục tiêu và dữ kiện cố định của capstone

### 1.1. Kết quả học tập cần đạt

Sau bài này, người học có thể:

1. Giải thích vì sao **request gửi lại** khác **chỉnh sửa mới**, kể cả khi chúng dùng cùng endpoint.
2. Phân biệt **request chưa tới server**, **server đã commit nhưng response bị mất**, **server lỗi trước commit** và **client chết trước khi lưu ACK**.
3. Thiết kế khóa idempotency đủ phạm vi để **R1 có cùng danh tính qua mọi lần retry**.
4. Dùng **compare-and-set** theo `expectedServerVersion=3` để ngăn hai thao tác cạnh tranh cùng sửa N01 mà không kiểm soát xung đột.
5. Giữ **outbox trong Room** đủ lâu để xử lý loss of response, process death và khởi động lại ứng dụng.
6. Xây Worker không tự sinh R1 mới hoặc biến timeout thành thao tác khác.
7. Lưu **ACK của R1 cùng trạng thái version** trong một Room transaction, tránh đánh dấu “Đã đồng bộ” quá sớm.
8. Kiểm tra server không thực hiện side effect thứ hai với request R1 được gửi lại.
9. Không coi 409/412 từ một thao tác **khác R1** là thành công của R1; đối chiếu idempotency ledger trước khi hòa giải xung đột.
10. Đo bằng test tự động để xác minh **N01: 3 → 4, không có 4 → 5 do R1**, đồng thời vẫn cho phép **một chỉnh sửa mới R2** tăng 4 → 5 hợp lệ ở bài tập tách biệt.

### 1.2. Fixture thống nhất của bài

| Trường | Giá trị ban đầu | Ý nghĩa |
| --- | --- | --- |
| Tài khoản đang xác thực | `acct-A` | Phạm vi quyền trên server/Room. |
| Ghi chú | `N01` | Một ghi chú duy nhất cần kiểm thử. |
| Phiên bản đã xác nhận ở server | **3** | Giá trị trước khi R1 commit. |
| Nội dung server tại phiên bản 3 | “Kế hoạch tuần: bản cũ” | Dữ liệu giả, không có thông tin riêng tư. |
| Nội dung người dùng vừa lưu | “Kế hoạch tuần: cập nhật thứ Hai” | Payload **P1** của R1. |
| Local edit sequence | **7** | Số thứ tự sửa cục bộ, **không phải serverVersion**. |
| Logical operation ID | **R1** | Danh tính bất biến của thao tác lưu này. |
| Expected server version của R1 | **3** | Điều kiện trước khi áp dụng chỉnh sửa. |
| Idempotency scope | `(acct-A, R1)` | Server không cho một tài khoản reuse R1 với payload khác. |
| Expected commit | **N01: 3 → 4** | Một lần tăng version do R1. |
| Expected duplicate response | `ACK R1, serverVersion=4` | Cùng kết quả, **không ghi lần hai**. |
| WorkManager | `SyncOutboxWorker` | Retry khi mạng trở lại hoặc lỗi tạm thời. |
| Backend test | Fake server có idempotency ledger và nút ngắt response | Phân biệt commit với delivery. |

**Các giá trị là fixture của bài, không phải dữ liệu từ dự án đang hoạt động.** Vì Prime không cung cấp `PRACTICE_CONTEXT` riêng và `SPECIAL_NOTE` rỗng, ví dụ tự chứa ở đây là **giả định bài học**; giữ nguyên R1, N01 và đích phiên bản 3→4 xuyên suốt. Không trộn các trường như `localEditSequence=7` vào phép tính `serverVersion=3→4`.

### 1.3. Điều gì được xem là PASS?

Giả sử test gửi **đúng một logical request R1** nhưng truyền tới backend **ba HTTP attempts**, gồm một attempt có commit mà phản hồi bị cắt:

```text
Trước R1       : N01.serverVersion = 3
R1 attempt #1  : server áp dụng P1, version 3 -> 4
                  response bị mất trên đường truyền
R1 attempt #2  : server nhận diện duplicate R1
                  trả lại ACK(version=4), KHÔNG update N01
R1 attempt #3  : nếu cố gửi tiếp trong test, vẫn ACK(version=4)
Sau cả ba      : N01.serverVersion = 4
                  R1 có đúng MỘT successful apply
                  Room cuối cùng lưu ACK 4 cho R1
```

**Ba HTTP attempts không có nghĩa ba lần lưu**. Từ “đúng một lần” trong bài là **một side effect được commit cho một logical operation ID**, chứ không hứa cơ sở hạ tầng mạng chỉ giao gói tin đúng một lần. Hệ thống có thể gửi thông điệp nhiều lần và vẫn đạt **effectively-once application** nhờ idempotency và giao dịch.

### 1.4. Ranh giới của bài

Bài không thử giải bài toán “một server bất kỳ sẽ luôn trả response giống hệt sau mọi loại lỗi”. Ta **chỉ bảo đảm kết quả** khi server triển khai đúng giao thức, ledger chưa hết hạn/được tra cứu bền, các transaction đã commit đúng và client dùng lại cùng idempotency key/payload. Khi thiếu các điều kiện này, phải **hòa giải với server**, không cho phép client suy đoán version=4 rồi đánh dấu SYNCED.

## 2. Mất response khác mất request và khác HTTP 500

### 2.1. Bốn điểm đứt mạng cần phân biệt

| Điểm thất bại | Server đã commit R1? | Client biết chắc không? | Hành động an toàn |
| --- | --- | --- | --- |
| A. Mạng mất trước khi request tới server | Chưa | Không thể chắc chỉ từ timeout | Retry **cùng R1** khi đủ điều kiện. |
| B. Request tới server nhưng lỗi trước transaction commit | Chưa | Có thể không biết | Retry cùng R1 nếu lỗi retryable. |
| C. Server commit 3→4, response ACK mất | **Đã** | **Không**, nếu chưa đọc ACK | Retry cùng R1; server replay ACK 4. |
| D. Client nhận ACK 4 nhưng process chết trước Room commit | **Đã** | Local DB vẫn có thể ghi PENDING | Retry cùng R1; server replay ACK, Room commit bền. |

**Timeout/IOException không cho biết commit status.** Đây là lý do cách viết `catch (IOException) { createAnotherRequest() }` có thể gây duplicate. Ở A–D, R1 phải có danh tính không đổi, request body và precondition không đổi.

### 2.2. Sơ đồ dòng sự kiện: phản hồi mất sau commit

```text
Android (Room + Worker)         API Server             Database/ledger
       │                           │                         │
       │  PUT N01 / request R1     │                         │
       │  expectedVersion=3        │                         │
       ├──────────────────────────►│                         │
       │                           │ BEGIN transaction       │
       │                           ├────────────────────────►│
       │                           │ N01 version 3 -> 4      │
       │                           │ store ledger R1 = ACK4  │
       │                           │ COMMIT                  │
       │                           │◄────────────────────────┤
       │    X  ACK(version=4)      │                         │
       │◄ ─ ─ ─ [LOST] ─ ─ ─ ─ ─ ┤                         │
       │                           │                         │
       │ Room vẫn giữ R1=PENDING   │                         │
       │ WorkManager retry R1      │                         │
       ├──────────────────────────►│ read ledger R1          │
       │                           ├────────────────────────►│
       │                           │ cached ACK4             │
       │                           │◄────────────────────────┤
       │◄──────────────────────────┤ 200 ACK(version=4)      │
       │                           │ NO SECOND WRITE         │
       │ Room transaction: ACK R1  │                         │
       │ lastAckedServerVersion=4  │                         │
```

Hãy kiểm tra hai số đo **độc lập**:

- **Số HTTP attempts** có thể lớn hơn 1.
- **Số committed updates của R1** phải là **1**, và version cuối của N01 phải là **4**.

Không dùng số lần gọi endpoint để kiểm chứng idempotency. Một endpoint có 3 lượt gọi vẫn có thể đúng; một endpoint chỉ có 1 lượt gọi chưa chứng minh hoạt động khi response bị mất.

### 2.3. Tại sao `POST/PUT` không tự là idempotency đầy đủ?

HTTP `PUT` có ngữ nghĩa idempotent theo tài nguyên trong lý thuyết giao thức, nhưng nếu backend mỗi lần nhận PUT đều chạy `revision = revision + 1`, append history và gửi notification, **side effect có thể bị lặp**. Vì vậy cần hợp đồng ứng dụng rõ:

- Operation **R1** có **idempotency key** và payload bất biến.
- Server ghi **deduplication result** bền vững trong cùng transaction cập nhật N01.
- Conditional update yêu cầu N01 đang ở **expectedVersion=3**, không blind overwrite.
- Nếu nhận lại R1, server trả **recorded outcome** chứ không kiểm lại precondition theo cách biến ACK thành conflict.
- Nếu cùng key nhưng body khác, server **từ chối key reuse sai**.

Không dựa duy nhất vào việc dùng HTTP PUT hay chọn một framework server cụ thể để suy rằng mọi side effect đã idempotent.

## 3. Bất biến cần được chứng minh thay vì đoán từ UI

### 3.1. Các bất biến của N01/R1

| Mã | Bất biến | Cách quan sát |
| --- | --- | --- |
| I01 | R1 có **một logical ID** xuyên các retry. | Room outbox key, request logs chỉ ghi ID giả. |
| I02 | R1 mang **cùng account, N01, baseVersion=3, payload P1** trên mọi attempts. | Canonical request fingerprint/hash, request fixture. |
| I03 | Server ghi N01 **tối đa một lần** cho R1. | Server commit count/ledger, test DB. |
| I04 | Nếu R1 commit, serverVersion chuyển **3→4**. | DB version và revision history trên fake server. |
| I05 | Nếu R1 duplicate sau commit, server trả ACK đã ghi **version=4**. | HTTP test + ledger lookup. |
| I06 | N01 **không thành 5 do retry R1**. | DB version cuối + commit-count assertion. |
| I07 | R1 ở Room chỉ chuyển ACKED khi có bằng chứng server đã áp dụng/đã ghi outcome. | Room transaction/readback. |
| I08 | Ack local giữ được sau process restart và không xóa draft mới hơn. | Room DB file test, sequence tests. |
| I09 | Không gửi N01 của acct-A bằng token acct-B. | Session/account guards ở client và authorization server. |
| I10 | R2 là chỉnh sửa mới, nếu có, phải có ID khác và precondition hợp lệ. | Queue order + conflict resolution. |

Một test “UI hiện SYNCED” chỉ kiểm **một** kết quả hiển thị, không đủ cho I03/I06. UI có thể nhận một callback thành công từ network nhưng server đã tăng version hai lần hoặc Room chưa commit. Test thật cần **đọc trạng thái server sau mỗi attempt**, kiểm ledger và Room.

### 3.2. Phân biệt ba loại phiên bản

1. `serverVersion=3/4`: số version do **server cấp và kiểm soát** cho N01; chủ đề của bài.
2. `localEditSequence=7`: thứ tự sửa trên **thiết bị cục bộ**, có thể tăng khi người dùng sửa offline; **không so trực tiếp** với serverVersion.
3. `schemaVersion=...` của **Room database**: version dùng để migrate cấu trúc bảng, **không phải** version của N01.

Không dùng `Room schemaVersion=4` để chứng minh N01 là version 4. Không dùng `localEditSequence=8` để suy server đã ACK version 8. Mọi assertion của bài phải ghi rõ biến đang xét.

### 3.3. Điều kiện thành công, xung đột và kết quả chưa xác định

```text
R1 PENDING local
      │
      ▼
Send R1(expectedVersion=3, payload=P1)
      │
      ├── ACK R1 v4 ────────► persist ACK → R1 ACKED
      │
      ├── IOException/503 ──► R1 PENDING → retry/backoff
      │
      ├── 401 ──────────────► WAITING_AUTH, không retry mù
      │
      ├── 409/412 R1? ──────► query/reconcile ledger R1
      │                       nếu R1 ACKED v4: persist ACK
      │                       nếu thao tác khác: CONFLICT
      │
      ├── same key, diff payload ► INVALID_REQUEST / investigate
      │
      └── deleted/forbidden ► permanent resolution path
```

Phải định nghĩa chính xác status code trong **API contract của backend**; bảng là mô hình, không áp đặt rằng tất cả server trả HTTP 409 hay 412 giống nhau. Với một backend có conditional header `If-Match`, 412 có thể biểu thị precondition failed; với một API domain khác, 409 có thể là conflict. **Không được coi mọi 409 là ACK 4**.

## 4. Hợp đồng API: mỗi retry của R1 phải mang cùng danh tính

### 4.1. Request R1 ban đầu và các request gửi lại

Ví dụ backend quy định endpoint cập nhật ghi chú theo account đã xác thực:

```http
PUT /v1/accounts/acct-A/notes/N01 HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN_TEST>
Content-Type: application/json
Idempotency-Key: R1
If-Match: "v3"

{
  "operationId": "R1",
  "expectedServerVersion": 3,
  "localEditSequence": 7,
  "body": "Kế hoạch tuần: cập nhật thứ Hai"
}
```

Đây là **hợp đồng giả định do bài định nghĩa**, không phải API chuẩn mà Android/Retrofit tự cung cấp. Tên header, cấu trúc JSON, cách biểu diễn `ETag/If-Match` và status code cần được thỏa thuận giữa app và backend; `If-Match: "v3"` chỉ có nghĩa nếu server đã định nghĩa **strong ETag** tương ứng với version 3. Không sử dụng `If-Match` cho một giá trị được tạo tùy ý mà backend không kiểm tra.

Ở lần thử 2, **không** đổi `R1` thành `R1-retry-2`, không cập nhật `expectedServerVersion` từ 3 thành 4 và không lấy nội dung mới nhất trong Editor để thay payload P1. Nếu người dùng tạo một chỉnh sửa tiếp theo, nó trở thành **thao tác R2 riêng**, có quy tắc thứ tự/cơ sở version khác.

### 4.2. Response thành công được lưu vào ledger

Server commit R1 và tạo response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v4"

{
  "operationId": "R1",
  "noteId": "N01",
  "previousServerVersion": 3,
  "serverVersion": 4,
  "outcome": "APPLIED",
  "canonicalPayloadHash": "<HASH_P1_FROM_SERVER>"
}
```

Nếu response lần 1 mất, lần 2 gửi lại **cùng R1 và P1** thì server trả **recorded outcome tương đương ACK 4**, thay vì tính `4 + 1 = 5`. Payload hash ở ví dụ là giá trị được server tính từ một dạng chuẩn hóa được thống nhất; dấu `<...>` là placeholder **không có giá trị mật mã thật**. Không bắt client tự tin rằng hash nó gửi là bằng chứng server đã áp dụng.

### 4.3. Phân biệt response duplicate hợp lệ và trùng key sai

| Tình huống | Backend nhìn thấy | Kết quả hợp lệ |
| --- | --- | --- |
| R1 lần đầu, N01 ở 3 | R1 chưa ở ledger, P1, expected=3 | Commit N01→4 và ledger R1→ACK4. |
| R1 lần hai, ACK lần đầu bị mất | R1 ở ledger, hash P1 khớp | Trả ACK4 từ ledger, **không update**. |
| R1 lần ba, process Android vừa restart | R1 ở ledger, hash khớp | Vẫn ACK4, không ghi lần ba. |
| R1 tái sử dụng với body **P2 khác P1** | Cùng key, hash khác | **Idempotency key reuse conflict**, không apply P2. |
| R2 mới nhưng cùng expected=3 | R2 chưa ở ledger, N01 hiện 4 | **Version conflict**; không coi R2 là R1. |
| R2 mới, expected=4, P2 hợp lệ | R2 chưa ở ledger, N01 hiện 4 | Có thể commit phiên bản **4→5** cho **R2**, không phải retry R1. |

Đối với học phần này, **version 5 chỉ hợp lệ nếu có operation mới R2 được xác nhận độc lập**; một test chỉ gửi R1 phải khẳng định N01 kết thúc ở **4**. Nếu backend trả `currentServerVersion=4` cho một yêu cầu thất bại nhưng không ghi operationId, client **không thể tự biết** R1 đã được apply hay một operation khác đã chiếm version đó.

### 4.4. Phạm vi idempotency key trên server

Một thiết kế có thể dùng unique key:

```text
(authenticatedAccountId, operationId)
        = (acct-A, R1)
```

Kèm các giá trị được ràng buộc trong fingerprint:

```text
targetNoteId          = N01
expectedServerVersion = 3
canonicalBodyHash     = hash(P1)
apiOperationType      = UPDATE_NOTE
```

**Account ID phải được kiểm tra với principal đã xác thực**, không tin bất kỳ client nào chỉ vì nó ghi path `/accounts/acct-A`. Server phải xác thực rồi authorize N01 thuộc acct-A **trước khi trả nội dung ledger**, để một tài khoản khác không dò R1 và lấy response. Idempotency key là **công cụ chống lặp side effect**, **không phải token xác thực**.

Nếu hai tài khoản đều tạo operationId `R1`, server không được xem đó là cùng thao tác. Tương tự cùng account nhưng một R1 nhắm N01 và một R1 nhắm N02 là **reuse sai**, nếu contract unique theo account+operationId; bên gửi cần tạo ID đủ duy nhất cho từng logical edit.

### 4.5. Payload fingerprint phải ổn định

Một retry hợp lệ phải giữ **ngữ nghĩa nội dung**. Nếu hash request dùng bytes JSON thô, thay thứ tự thuộc tính JSON hoặc format ký tự có thể tạo hash khác dù nội dung tương đương. Hai cách phổ biến:

1. Chốt **cách canonicalize** payload giữa client và server (encoding, Unicode normalization, field order, content type) rồi băm.
2. Chỉ dùng **server-computed semantic fingerprint** từ các trường domain đã parse, với quy tắc so sánh xác định.

Trong bài dùng phương án 2 để nhấn mạnh server không tin client: `(accountId, N01, UPDATE_NOTE, expectedVersion=3, body P1)` được chuẩn hóa theo contract rồi hash trên backend. Client giữ nguyên P1 trong Room outbox. Nếu user nhập thêm ký tự sau khi R1 gửi, không sửa payload của R1: tạo **R2** khi đủ điều kiện.

### 4.6. Version conflict và duplicate phải được phân loại riêng

Giả sử một client gửi R1 lần đầu nhưng server thấy N01 hiện version 4:

- Nếu **ledger chứa R1→ACK4**, đây là **duplicate hợp lệ**.
- Nếu **ledger không có R1** và một thao tác khác đã tạo version 4, đây là **xung đột precondition**, cần giữ bản sửa cục bộ và hòa giải.
- Nếu **ledger đã hết thời gian lưu**, việc chỉ nhìn N01 ở 4 **không chứng minh** R1 từng được áp dụng. Có thể cần endpoint truy vấn operation outcome/historical revision hoặc quy trình reconciliation do backend bảo đảm.

Không viết `if (response.code()==409) markAcked(4)`. 409 không mang danh tính outcome và có thể che xung đột mất dữ liệu. Cũng không retry vô hạn một precondition conflict rõ ràng với cùng dữ liệu nếu backend đã xác nhận **R1 chưa apply**: cần chuyển sang xử lý conflict/đăng nhập/sửa nội dung tùy loại lỗi.

## 5. Server: compare-and-set và idempotency ledger trong cùng transaction

### 5.1. Hai bảng minh họa và ràng buộc duy nhất

Backend giả định lưu:

```sql
-- SQL minh họa kiểu PostgreSQL; không phải migration của Room.
CREATE TABLE server_notes (
    account_id          TEXT NOT NULL,
    note_id             TEXT NOT NULL,
    server_version      BIGINT NOT NULL CHECK (server_version >= 1),
    body                TEXT NOT NULL,
    PRIMARY KEY (account_id, note_id)
);

CREATE TABLE request_outcomes (
    account_id          TEXT NOT NULL,
    operation_id        TEXT NOT NULL,
    note_id             TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    result_version      BIGINT NOT NULL,
    response_body_json  TEXT NOT NULL,
    PRIMARY KEY (account_id, operation_id)
);
```

Để dễ quan sát, fixture khởi tạo đúng một N01:

```sql
INSERT INTO server_notes
    (account_id, note_id, server_version, body)
VALUES
    ('acct-A', 'N01', 3, 'Kế hoạch tuần: bản cũ');
```

`request_outcomes` chưa có R1 trước khi bắt đầu. **Không** dùng SQL fixture này với production database. Ở hệ thống thật cần backup, permission, telemetry và retention cho ledger; nếu response chứa P1 thì ledger cũng là dữ liệu nhạy cảm, phải có chính sách bảo vệ tương tự dữ liệu note. Test chỉ dùng nội dung giả.

### 5.2. Conditional update chỉ được phép 3→4

Một câu SQL cốt lõi:

```sql
UPDATE server_notes
SET body = :P1,
    server_version = server_version + 1
WHERE account_id = 'acct-A'
  AND note_id = 'N01'
  AND server_version = 3;
```

**Chỉ khi số rows cập nhật bằng 1** mới được coi precondition đã đạt. Nếu bằng 0, không tự bump lên 5 để ép update. Với ràng buộc khóa duy nhất và transaction đúng, tối đa một thao tác có thể thỏa `server_version=3` tại thời điểm cập nhật; thao tác cạnh tranh phải xử lý conflict/retry như một logical operation riêng.

**Nhưng conditional update một mình chưa đủ để trả ACK cũ**: khi R1 tới lần hai, rows updated sẽ bằng 0 vì version hiện 4. Client sẽ thấy conflict và không biết R1 đã commit hay không. Đó là lý do cần **request outcomes ledger**.

### 5.3. Thuật toán transaction có khóa note và ledger

```text
function applyUpdate(authenticatedPrincipal, request):
    account = requireAuthorizedAccount(authenticatedPrincipal,
                                       request.accountId)
    requireCanEdit(account, request.noteId)
    fingerprint = canonicalFingerprint(request)

    BEGIN DATABASE TRANSACTION
      note = SELECT ... FROM server_notes
             WHERE account_id=account AND note_id=request.noteId
             FOR UPDATE

      if note not found:
          return NOT_FOUND (theo contract), ROLLBACK

      existing = SELECT ... FROM request_outcomes
                 WHERE account_id=account
                   AND operation_id=request.operationId

      if existing exists:
          if existing.fingerprint != fingerprint:
              ROLLBACK; return IDEMPOTENCY_KEY_REUSED
          ROLLBACK/COMMIT READ-ONLY
          return existing.recordedResponse

      if note.server_version != request.expectedServerVersion:
          ROLLBACK; return PRECONDITION_FAILED

      updated = UPDATE server_notes
                SET body=P1, server_version=4
                WHERE account_id=account
                  AND note_id=N01 AND server_version=3
      require updated == 1

      INSERT INTO request_outcomes(
          account_id=account, operation_id=R1,
          note_id=N01, payload_fingerprint=fingerprint,
          result_version=4, response_body_json=ACK4
      )

    COMMIT DATABASE TRANSACTION
    return ACK4
```

**Đây là pseudocode, không phải Kotlin có thể build ngay.** Nó giả định **row-level locking/transaction semantics** phù hợp backend (ví dụ PostgreSQL), cùng ràng buộc unique ledger. Với hai request R1 đồng thời cho cùng N01, transaction đầu khóa row, ghi version4 + ledger, commit; transaction sau nhận khóa, **tra ledger trước khi kiểm version**, và trả ACK4. Trong triển khai thật phải đảm bảo isolation, order of locks, xử lý deadlock/unique conflict, và xem xét yêu cầu concurrent operations trên **nhiều notes**: note lock có thể đủ cho **đúng một target**, còn dedup đa-target/reused key nên có reservation/unique lock theo (account, operationId) để tránh race.

Điểm quan trọng là **cả thay đổi N01 và record ACK R1 commit nguyên tử**: không có trạng thái server “N01 đã thành 4 nhưng ledger R1 chưa tồn tại” sau một transaction thành công. Nếu tách hai database hoặc gửi event sang hệ thống khác, cần thêm transactional outbox/saga theo yêu cầu; không thể tuyên bố atomic chỉ vì hai lệnh nằm gần nhau trong code.

### 5.4. Hai thứ tự triển khai sai và hậu quả

| Cách sai | Kịch bản crash | Hậu quả |
| --- | --- | --- |
| Cập nhật N01→4 rồi commit; sau đó lưu ledger R1 | Crash giữa hai commits | R1 retry không thấy ledger, báo conflict hoặc duplicate logic. |
| Lưu ledger ACK4 rồi commit; sau đó cập nhật N01 | Crash giữa hai commits | Server trả ACK4 trong khi N01 vẫn version3. |

Muốn test thật, cần fault injection **ngay trước commit** và **ngay sau commit nhưng trước HTTP response**. Nếu server chết **trước** transaction commit, cả N01/ledger phải rollback. Nếu chết **sau** commit, cả hai phải tồn tại. Một in-memory map tự ghi success trước database update không thể chứng minh điều này.

### 5.5. Số phiên bản chỉ tăng bởi một successful edit

Một bộ số đo server-side minh họa:

```text
server_notes["acct-A","N01"].server_version : 3 -> 4
request_outcomes["acct-A","R1"].result_version: 4
applied_operations_for_N01_with_op_id_R1      : 1
http_attempts_with_op_id_R1                   : 3
version_after_retries_of_R1                   : 4
```

**Bất biến là số commit**, không phải số request. Server có thể duy trì audit table revision history với `(noteId, version, operationId)` để test COUNT chính xác, hoặc fake server đếm successful CAS transactions. Nếu một thao tác R2 hợp lệ được thực hiện **sau** đó, version tổng có thể lên 5, nhưng audit phải chứng minh **R2**, không phải R1, tạo phiên bản này.

### 5.6. Ledger TTL, backup và retention phải phù hợp retry horizon

Nếu ledger chỉ giữ 10 phút nhưng WorkManager có thể retry sau **nhiều giờ/ngày** vì offline, client có thể gửi R1 khi outcome đã bị xóa. Với N01 ở 4 và expected=3, CAS ngăn **lặp ghi** nhưng backend không thể trả ACK4 từ ledger, gây conflict chưa xác định. Để giữ semantics:

- Lưu outcome ít nhất bằng **thời gian tối đa operation có thể được retry/reconciled**, hoặc có **operation-status endpoint** bền đủ lâu.
- Tránh TTL ngắn hơn vòng đời outbox offline không được kiểm soát.
- Có cơ chế reconciliation khi ledger hết hạn: query revision history/operation hash nếu được lưu bền, **không đánh dấu ACK theo suy đoán từ version**.
- Nếu outcome không thể xác định, giữ R1 ở trạng thái **NEEDS_RECONCILIATION/CONFLICT**, không tự tái tạo operation mới rồi chấp nhận tăng thêm version.

Nếu backend có thể reset/delete rồi tạo lại N01 với version=3, CAS cũng không còn đủ nhận diện lịch sử: cần note generation/resource ID và domain policy ngăn **ABA** (version đi vòng về cùng số). Fixture giả định version của cùng N01 là **monotonic, không reset/reuse**.

## 6. Room: lưu outbox R1 bền và không lẫn serverVersion với local edits

### 6.1. Tổ chức hai thực thể riêng

Một triển khai Room có thể dùng:

```kotlin
// com.example.notes.data.NoteAndOutbox.kt
package com.example.notes.data

import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val body: String,
    val localEditSequence: Long,
    val lastAckedLocalSequence: Long,
    val lastAckedServerVersion: Long
)

enum class OutboxState {
    PENDING,
    SENDING,
    WAITING_AUTH,
    NEEDS_RECONCILIATION,
    CONFLICT,
    ACKED,
    BLOCKED
}

@Entity(
    tableName = "note_outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(value = ["accountId", "noteId"]),
        Index(value = ["accountId", "state"])
    ]
)
data class NoteOutboxEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val expectedServerVersion: Long,
    val submittedLocalSequence: Long,
    val payloadBody: String,
    val payloadFingerprint: String,
    val state: OutboxState,
    val attemptCount: Int,
    val lastErrorClass: String?
)
```

Các import/thực thể là **mẫu một phần**, chưa có `RoomDatabase`, DAO hoặc migration schema hoàn chỉnh. Foreign key (nếu cần) phải định nghĩa và kiểm tra với phạm vi composite account+note; ví dụ không bật cascade delete vì **xóa note mà kéo mất operation chưa ACK** có thể làm mất dữ liệu. Không dùng `@TypeConverter` để serialize nguyên DTO HTTP tùy ý rồi thay payload R1 sau timeout.

### 6.2. Fixture Room trước lần gửi R1

```text
notes:
  (acct-A, N01)
    body = "Kế hoạch tuần: cập nhật thứ Hai"
    localEditSequence = 7
    lastAckedLocalSequence = 6
    lastAckedServerVersion = 3

note_outbox:
  (acct-A, R1)
    noteId = N01
    expectedServerVersion = 3
    submittedLocalSequence = 7
    payloadBody = "Kế hoạch tuần: cập nhật thứ Hai"
    state = PENDING
    attemptCount = 0
```

**Ý nghĩa:** UI đã lưu bản nháp **cục bộ** nhưng không nói server đã nhận. R1 lưu **payload snapshot**; khi người dùng tiếp tục sửa, không thay nội dung R1 mà tạo operation mới theo chính sách queue. Field `lastAckedServerVersion=3` nói server còn ở version cuối **client biết chắc đã ACK**, không phải server chắc chắn vẫn ở 3 trong thời gian mất mạng.

### 6.3. Ghi local note và R1 cùng transaction

```kotlin
// Phần DAO minh họa, cần ghép trong một @Dao.
@Insert(onConflict = OnConflictStrategy.REPLACE)
suspend fun upsertNote(note: NoteEntity)

@Insert(onConflict = OnConflictStrategy.ABORT)
suspend fun insertOperation(operation: NoteOutboxEntity)

@Transaction
suspend fun saveEditWithOperation(
    note: NoteEntity,
    op: NoteOutboxEntity
) {
    require(note.accountId == op.accountId)
    require(note.noteId == op.noteId)
    require(note.localEditSequence == op.submittedLocalSequence)
    upsertNote(note)
    insertOperation(op)
}
```

**Đây là phương thức DAO interface có thân mặc định**, cần các imports `androidx.room.Dao`, `Insert`, `OnConflictStrategy`, `Transaction` và implementation thích hợp. Với `REPLACE` trên bảng note có foreign keys, SQLite replacement semantics có thể gây side effects delete/insert; trong app thật ưu tiên `@Upsert` hoặc `UPDATE` với optimistic local sequence guards phù hợp, tránh ghi đè draft mới hơn. Mục tiêu của snippet là **atomic local note + durable outbox**, không phải yêu cầu dùng REPLACE cho mọi nghiệp vụ.

Nếu app ghi body mới rồi crash **trước khi chèn R1**, người dùng thấy bản mới trong Room nhưng không có thao tác để gửi; đây là lỗi bền vững cần tránh. Room transaction giúp commit đồng thời **nội dung local và outbox entry**.

### 6.4. Outbox phải có khóa đúng và không thể sinh R1 lần hai

```sql
-- Mô tả ràng buộc Room mong muốn.
PRIMARY KEY (accountId, operationId)
-- Account A có operation R1 đúng một row local.
```

Nếu user bấm Lưu liên tiếp hay UI recomposition, repository không được tự tạo cùng R1 ở hai row; unique constraint bắt lỗi. Nếu đó là **hai thao tác logic khác nhau**, phát hai ID khác nhau (R1/R2) có thứ tự/payload rõ. Đừng dựa vào timestamp millis làm key duy nhất khi có concurrency và process restart.

### 6.5. Trạng thái local là một máy trạng thái

```text
                    PENDING
                      │  Worker chọn gửi
                      ▼
                    SENDING
                      │
         ┌────────────┼─────────────┐
         │            │             │
         ▼            ▼             ▼
      timeout      401 auth      ACK R1 v4
         │            │             │
         ▼            ▼             ▼
      PENDING      WAITING_AUTH   ACKED
         │            │
         └── retry ◄──┘ (sau re-auth có quyền)

      version conflict (R1 chưa commit)
             ▼
         CONFLICT

      ambiguous ledger / TTL / server outcome unknown
             ▼
       NEEDS_RECONCILIATION
```

`SENDING` là trạng thái tạm, **không phải bằng chứng server đã áp dụng**. Nếu process chết trong lúc SENDING, startup/Worker mới cần nhận diện **stale lease** và đưa R1 về pending/reconciliation theo policy; không coi như ACK. Với nhiều workers, dùng **lease/claim ownership** hoặc unique WorkManager work để ngăn race local, nhưng chỉ **server idempotency** mới là rào chắn cuối chống lặp side effect sau crash hay multi-device.

### 6.6. Quy tắc lưu payload bất biến

Khi lần retry R1:

- Đọc `operationId, accountId, noteId, expectedServerVersion, payloadBody` **từ cùng row outbox**.
- Không lấy `note.body` hiện tại làm payload nếu local draft đã được sửa sau đó.
- Không tăng `submittedLocalSequence` của R1 để “theo kịp UI”.
- Không đổi `expectedServerVersion=3` thành 4 vì thấy HTTP timeout.
- Không bỏ R1 trước khi ACK/reconcile được lưu bền.

Một request fingerprint tính trên client có thể hỗ trợ kiểm **payload local không bị thay** nhưng **server vẫn tự canonicalize và hash**. Hash không thay thế encryption at rest; Room lưu nội dung riêng tư cần tuân thủ chính sách lưu trữ/backup và threat model của ứng dụng.

## 7. Ghi ACK R1 vào Room một cách nguyên tử

Server đã commit version4 là **sự thật phía server**; để app không gửi mãi R1, nó phải lưu được một **ACK bền** vào Room. Trường hợp response đã tới nhưng process chết trước khi commit local vẫn tương đương **response-lost theo góc nhìn outbox**. Vì vậy ACK handler phải idempotent và không được vô tình đánh dấu draft mới hơn đã sync.

### 7.1. Đầu vào để ghi ACK

Response được chấp nhận khi:

```text
operationId   = R1       == outbox.operationId
accountId     = acct-A   == session + outbox.accountId
noteId        = N01      == outbox.noteId
previous      = 3        == outbox.expectedServerVersion
serverVersion = 4        == 3 + 1
payloadHash   = hash(P1) == fingerprint đã gắn với R1
```

Ở ví dụ **mỗi successful edit tăng một version**, nên expected result là **4**. Với backend khác có multi-event revision policy, không hard-code công thức `base+1` mà dùng contract của server; ở capstone này kiểm đúng mục tiêu **3→4**. Một HTTP 200 chứa `operationId=R2` hoặc `serverVersion=5` **không được coi là ACK hợp lệ cho R1**.

### 7.2. DAO để ACK một row đúng account/op

```kotlin
// com.example.notes.data.AckDao.kt — trích đoạn @Dao.
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Transaction

@Dao
interface AckDao {
    @Query("""
        SELECT * FROM note_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
        LIMIT 1
    """)
    suspend fun findOperation(
        accountId: String,
        operationId: String
    ): NoteOutboxEntity?

    @Query("""
        UPDATE note_outbox
        SET state = :newState,
            lastErrorClass = NULL
        WHERE accountId = :accountId
          AND operationId = :operationId
          AND state != 'ACKED'
    """)
    suspend fun updateState(
        accountId: String,
        operationId: String,
        newState: OutboxState
    ): Int

    @Query("""
        UPDATE notes
        SET lastAckedServerVersion = :ackVersion,
            lastAckedLocalSequence = :submittedSequence
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND lastAckedServerVersion = :expectedVersion
          AND lastAckedLocalSequence <= :submittedSequence
    """)
    suspend fun advanceAcknowledgedRevision(
        accountId: String,
        noteId: String,
        expectedVersion: Long,
        ackVersion: Long,
        submittedSequence: Long
    ): Int

    @Transaction
    suspend fun applyR1Ack(
        accountId: String,
        operationId: String,
        noteId: String,
        expectedVersion: Long,
        ackVersion: Long,
        submittedSequence: Long
    ) {
        val op = requireNotNull(
            findOperation(accountId, operationId)
        ) { "Outbox operation not found." }
        require(op.noteId == noteId)
        require(op.expectedServerVersion == expectedVersion)
        require(op.submittedLocalSequence == submittedSequence)
        require(ackVersion == expectedVersion + 1L)

        // Ví dụ đường tuyến tính khi R1 là operation chưa ACK
        // đầu tiên của N01. Không silently bỏ qua CAS fail.
        val advanced = advanceAcknowledgedRevision(
            accountId = accountId,
            noteId = noteId,
            expectedVersion = expectedVersion,
            ackVersion = ackVersion,
            submittedSequence = submittedSequence
        )
        check(advanced == 1) {
            "ACK chain mismatch: needs reconciliation."
        }
        updateState(
            accountId,
            operationId,
            OutboxState.ACKED
        )
    }
}
```

**Giới hạn bắt buộc:** đây là **đường tuyến tính đơn giản của fixture R1**. Method `applyR1Ack` chưa xử lý trường hợp **R1 đã ACKED và ACK duplicate tới lần nữa**: handler thực tế phải nhận diện `op.state==ACKED`, xác minh metadata ACK đã ghi và trả **no-op idempotent**, không cố CAS từ 3 một lần nữa. Cũng chưa xử lý ACK không theo thứ tự R2 trước R1; cần một protocol ordered queue/ack log và phiên bản monotonic. Không copy nguyên đoạn này làm bản hoàn chỉnh nếu app có nhiều edits đồng thời. Các cải tiến có kiểm tra được nêu ngay sau đây.

### 7.3. Nâng cấp ACK handler để chịu duplicate local ACK

Để tránh báo lỗi giả khi callback R1 lặp, thiết kế một phương thức:

```text
applyAck(accountId=acct-A, operationId=R1, ACK4):
  BEGIN ROOM TRANSACTION
    op = read outbox[acct-A,R1]
    assert op target=N01, expected=3, payload hash=P1

    if op.state == ACKED:
        verify op.ackVersion == 4
        return NO_OP_DUPLICATE_ACK

    currentNote = read notes[acct-A,N01]
    if currentNote.lastAckedServerVersion == 3:
        update note.lastAckedServerVersion=4
        update note.lastAckedLocalSequence=max(existing,7)
        mark R1 ACKED, save ackVersion=4
        COMMIT
        return ACK_PERSISTED

    if currentNote.lastAckedServerVersion >= 4:
        verify operation ack chain / known result
        do not decrement serverVersion
        mark R1 ACKED only if proof matches
        COMMIT
        return ACK_PERSISTED_OR_NO_OP

    else:
        ROLLBACK; NEEDS_RECONCILIATION
```

Ở bảng `NoteOutboxEntity` đơn giản mục 6 chưa có `ackVersion`; để triển khai kiểm chứng duplicate local ACK thật, nên **thêm cột `ackedServerVersion: Long?`** (và schema migration phù hợp) hoặc lưu một **ACK outcome table** riêng. Đừng giả vờ có cột chưa khai báo; snippet này là **thiết kế đầy đủ hơn** cần triển khai trước khi dùng production.

**Không áp dụng quy tắc “serverVersion >= 4 là ACK của R1” một cách trần trụi**: nếu ledger chứng minh một R2 đã tăng từ 4→5 và R1 chưa được ACK local, phải dựa vào **operation outcome được server ghi** để nhận diện R1; nếu serverVersion 4 do **một operation khác**, không có cơ sở gắn nó cho R1. Hãy giữ ack history/operation graph đủ để áp dụng hoặc phân loại UNKNOWN thay vì tự gộp mọi phiên bản.

### 7.4. Không ghi đè local draft mới hơn trong callback

Giả sử người dùng gửi R1 ở `localEditSequence=7`, rồi tiếp tục sửa N01 thành `localEditSequence=8` khi Worker đang chờ ACK. Khi R1 trở về ACK4:

- `lastAckedLocalSequence` có thể tăng từ 6→7.
- `lastAckedServerVersion` chuyển 3→4.
- `notes.body` vẫn là bản cục bộ sequence8, **không thay lại bằng P1**.
- UI vẫn phải biểu diễn **chưa đồng bộ hết**, vì edit sequence8 còn chờ R2.
- R2 cần cơ sở version4 hoặc phải chờ R1 được ACK/reconcile để tạo precondition đúng.

Không viết `onResponse { note.body = response.body; note.synced = true }`, vì như vậy có thể xóa mất đoạn người dùng vừa gõ thêm sau R1. Bản ACK xác nhận **một operation snapshot**, không có quyền ghi đè tất cả state đang hiện trên Editor.

### 7.5. UI status không phải một Boolean dễ dàng

```text
localEditSequence = 7
lastAckedLocalSequence = 6
R1 = PENDING              → "Đã lưu trên thiết bị · Chờ đồng bộ"

localEditSequence = 7
lastAckedLocalSequence = 7
R1 = ACKED
serverVersion = 4         → "Đã đồng bộ"

localEditSequence = 8
lastAckedLocalSequence = 7
R1 = ACKED, R2 = PENDING  → "Có thay đổi chưa đồng bộ"
```

Một flag `isSynced=true` khi nhận HTTP 200 dễ hiển thị sai nếu còn R2 hoặc transaction ACK bị rollback. Hãy derive status từ **Room rows/Flow** và queue state, không từ một biến callback trong Activity mất đi sau process death.

## 8. WorkManager retry R1: không tạo thêm logical operation

### 8.1. WorkManager chỉ là bộ lập lịch, không phải nền tảng idempotency

WorkManager có thể:

- Chạy lại Worker sau lỗi tạm thời.
- Chạy khi constraint mạng được thỏa, tùy scheduling của hệ thống.
- Khôi phục pending work sau process death/reboot theo điều kiện WorkManager.
- Chạy nhiều attempts của **cùng work**.

Nhưng WorkManager **không bảo đảm** server nhận đúng một HTTP request hay chỉ commit một lần. Nếu `doWork()` tạo **một operation ID mới** ở mỗi invocation, cả WorkManager lẫn Room đều không cứu được khỏi việc tăng N01 lên 5, 6... Server ledger mới là chốt chống duplicate side effects.

### 8.2. Lịch chạy một yêu cầu có bền

Ví dụ enqueue **một unique work** cho hàng đợi sync của tài khoản, không gắn một work mới cho mỗi Compose recomposition:

```kotlin
// com.example.notes.sync.SyncScheduler.kt — trích đoạn.
package com.example.notes.sync

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class SyncScheduler(
    private val context: Context
) {
    fun requestSync(accountId: String) {
        val request = OneTimeWorkRequestBuilder<SyncOutboxWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(
                        NetworkType.CONNECTED
                    )
                    .build()
            )
            .setBackoffCriteria(
                androidx.work.BackoffPolicy.EXPONENTIAL,
                30,
                TimeUnit.SECONDS
            )
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "sync-outbox-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**Điều kiện của ví dụ:** Worker xác định **tài khoản được phép đồng bộ** từ session/repository an toàn và truy vấn outbox theo account, **không** suy operation duy nhất từ tên WorkManager. Với app đa tài khoản, một job theo account phải có policy ngăn chạy công việc cũ khi credential khác đã active. Tên unique work giúp giảm jobs song song ở cùng scheduler, **không thay** CAS/ledger backend.

Lưu ý `ExistingWorkPolicy.KEEP`: nếu unique work cũ đã **hoàn thành**, enqueue mới tạo work mới; nếu work đang ENQUEUED/RUNNING, request mới có thể không tạo một worker khác. Worker nên **drain queue hoặc đảm bảo reschedule** khi có operation mới trong lúc đang chạy; không mặc định KEEP khiến mọi event enqueue được phục vụ tức thì.

### 8.3. Một HTTP adapter có outcome phân loại rõ

```kotlin
// Contract minh họa của repository/HTTP adapter.
package com.example.notes.sync

data class EditRequest(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val expectedServerVersion: Long,
    val submittedLocalSequence: Long,
    val body: String,
    val fingerprint: String
)

data class EditAck(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val previousServerVersion: Long,
    val serverVersion: Long,
    val fingerprint: String
)

sealed interface SendOutcome {
    data class Ack(val result: EditAck) : SendOutcome
    data object Retryable : SendOutcome
    data object NeedsAuthentication : SendOutcome
    data object Conflict : SendOutcome
    data object NeedsReconciliation : SendOutcome
    data object PermanentFailure : SendOutcome
}

interface NoteEditApi {
    // Implementation mapping HTTP:
    // 200 recorded ACK => Ack
    // IOException / 429 / retryable 5xx => Retryable
    // 401 => NeedsAuthentication
    // unresolved 409/412 => Conflict/NeedsReconciliation
    suspend fun submitR1(
        request: EditRequest,
        accessToken: String
    ): SendOutcome
}
```

**Kotlin version:** `data object` cần Kotlin phù hợp (ví dụ Kotlin 1.9+); với toolchain cũ dùng `object` thay thế. `NoteEditApi.submitR1` là abstraction phục vụ bài, không phải API Retrofit có sẵn. Bản production phải có timeout, HTTP parser, phân loại lỗi domain, chống leak token, và xác minh ACK đến từ principal/target/payload hợp lệ.

### 8.4. Worker chỉ đọc R1 từ Room, không tạo R2 khi retry

```kotlin
// com.example.notes.sync.SyncOutboxWorker.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker.Result

class SyncOutboxWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: PendingEditRepository,
    private val api: NoteEditApi,
    private val session: SessionTokenSource
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        // Ví dụ một-row R1 cho capstone; bản thực tế drain queue.
        val op = repository.nextEligibleForCurrentAccount()
            ?: return Result.success()

        val token = session.validTokenFor(op.accountId)
        if (token == null) {
            repository.pauseForAuthentication(
                op.accountId, op.operationId
            )
            // Work kết thúc; sau re-auth enqueue work mới.
            return Result.success()
        }

        // Repository đọc snapshot bất biến từ Room.
        val request = repository.toEditRequest(op)
        return when (val outcome = api.submitR1(request, token)) {
            is SendOutcome.Ack -> {
                repository.persistVerifiedAck(request, outcome.result)
                Result.success()
            }
            SendOutcome.Retryable -> {
                repository.recordRetryableFailure(
                    op.accountId, op.operationId
                )
                Result.retry()
            }
            SendOutcome.NeedsAuthentication -> {
                repository.pauseForAuthentication(
                    op.accountId, op.operationId
                )
                Result.success()
            }
            SendOutcome.Conflict -> {
                repository.recordConflict(
                    op.accountId, op.operationId
                )
                Result.success()
            }
            SendOutcome.NeedsReconciliation -> {
                repository.requestReconciliation(
                    op.accountId, op.operationId
                )
                Result.success()
            }
            SendOutcome.PermanentFailure -> {
                repository.recordPermanentFailure(
                    op.accountId, op.operationId
                )
                Result.success()
            }
        }
    }
}
```

**Đây là skeleton minh họa:** các interface `PendingEditRepository`, `SessionTokenSource` và cách inject worker qua `WorkerFactory`/DI phải được triển khai trong dự án; constructor có thêm dependencies **không tự được WorkManager mặc định tạo**. Bản production cần xử lý IOException nằm ngoài adapter, cancellation, retry cap/backoff, việc persist ACK có thể fail, và **drain/reschedule tất cả operations**; skeleton chỉ xử lý một R1 để tập trung bất biến 3→4. `Result.success()` ở trạng thái WAITING_AUTH/CONFLICT có nghĩa **work scheduling step đã dừng có chủ đích**, **không** mang nghĩa operation R1 đã ACKED.

### 8.5. Cách phân loại lỗi trước khi chọn Result

| Outcome / nguồn | Xử lý R1 | WorkManager result |
| --- | --- | --- |
| ACK4 đúng R1/P1 | Ghi ACK trong Room transaction. | Success **sau** persist ACK thành công. |
| Socket timeout / mất response | Giữ R1, record attempt, retry đúng payload. | Retry/backoff. |
| HTTP 503 | Giữ R1; retry theo policy, tôn trọng retry-after nếu có. | Retry hoặc schedule delay theo contract. |
| HTTP 429 | Rate limit; không tạo operation mới, tôn trọng chỉ dẫn server. | Retry có kiểm soát. |
| 401 token hết hạn | Đưa R1 sang WAITING_AUTH, không gửi bằng token account khác. | Success (pause work), re-enqueue sau auth. |
| 403/404 không có quyền hoặc note mất | Không “thử lại mãi”; giữ draft cho người dùng xử lý. | Success (domain BLOCKED) hoặc policy phù hợp. |
| 409/412 chưa xác định | Query/reconcile outcome trước khi xác nhận conflict. | Success (pause) hoặc retry bounded theo protocol. |
| Cùng key R1, body khác P1 | Ngừng, đánh dấu integrity/protocol error. | Fail/blocked theo policy, không đổi ID để vượt lỗi. |
| Room persist ACK thất bại | R1 local vẫn chưa ACK, **không** xóa outbox. | Retry hoặc fail có kiểm soát; phải giữ bất biến. |

Không dùng `Result.failure()` cho mọi HTTP status rồi xóa operation: WorkManager failure là kết quả scheduling, không thay thế state nghiệp vụ. Hơn nữa, **không nên spin retry vô hạn** cho 401 cần login, 409 cần người dùng giải quyết hoặc lỗi payload không hợp lệ.

### 8.6. Retry phải dùng thông tin đã lưu, không dùng callback cũ

Một Worker được khởi tạo lại sau reboot cần đọc:

```text
Room note_outbox[acct-A,R1] → {
  noteId=N01,
  expectedServerVersion=3,
  payloadBody=P1,
  submittedLocalSequence=7,
  state=PENDING
}
```

Sau đó lấy token **hiện hành và đúng account**, thực hiện request R1 với nội dung đó. Không serialize access token vào `WorkRequest.inputData`, không giữ API response cũ trong static singleton, và không dựa vào Activity vẫn còn sống. WorkManager có thể dừng Worker khi constraints thay đổi; repository state phải chịu được process restart và workers bị stop ở bất kỳ bước nào.

### 8.7. Retry không đồng nghĩa bảo đảm thời gian tuyệt đối

WorkManager chạy theo Android scheduler, constraints, battery optimization và trạng thái process. Nếu thiết bị offline nhiều ngày, R1 có thể nằm PENDING nhiều ngày; **không hứa “30 giây sau chắc chắn gửi lại”** dù backoff tối thiểu cấu hình 30 giây. Kết quả của bài là **safety (không lặp update)** và **eventual progress khi có mạng/được auth và service còn khả dụng**, không phải deadline cứng.

## 9. ViewModel và Compose: hiển thị đúng tiến độ của R1

UI có ít nhất ba thực tế khác nhau: bản chỉnh sửa đã được **lưu cục bộ**, R1 đã được **gửi lên server** hay chưa, và server đã **ACK phiên bản 4** hay chưa. Không gộp ba trạng thái đó vào một thông báo “Đã lưu” không giải thích.

### 9.1. Mô hình trạng thái UI theo note và outbox

```kotlin
// com.example.notes.ui.SyncUiState.kt
package com.example.notes.ui

import com.example.notes.data.NoteEntity
import com.example.notes.data.NoteOutboxEntity
import com.example.notes.data.OutboxState

enum class SyncBadge {
    LOCAL_PENDING,
    SENDING,
    WAITING_AUTH,
    NEEDS_RECONCILIATION,
    CONFLICT,
    SYNCED
}

data class NoteUiState(
    val accountId: String? = null,
    val noteId: String? = null,
    val body: String = "",
    val badge: SyncBadge = SyncBadge.LOCAL_PENDING,
    val lastAckedServerVersion: Long? = null
)

fun deriveBadge(
    note: NoteEntity,
    operations: List<NoteOutboxEntity>
): SyncBadge {
    val relevant = operations.filter {
        it.accountId == note.accountId && it.noteId == note.noteId
    }
    return when {
        relevant.any { it.state == OutboxState.CONFLICT } ->
            SyncBadge.CONFLICT
        relevant.any {
            it.state == OutboxState.NEEDS_RECONCILIATION
        } -> SyncBadge.NEEDS_RECONCILIATION
        relevant.any { it.state == OutboxState.WAITING_AUTH } ->
            SyncBadge.WAITING_AUTH
        relevant.any { it.state == OutboxState.SENDING } ->
            SyncBadge.SENDING
        relevant.any { it.state == OutboxState.PENDING } ||
            note.localEditSequence > note.lastAckedLocalSequence ->
            SyncBadge.LOCAL_PENDING
        note.localEditSequence == note.lastAckedLocalSequence ->
            SyncBadge.SYNCED
        else -> SyncBadge.NEEDS_RECONCILIATION
    }
}
```

**Điều kiện:** repository chỉ đưa operations của **đúng account/note**; code còn lọc lại để minh họa safety. Trong app thật cần trạng thái xử lý `BLOCKED` và các operation chưa ACK khác. Cụ thể, **không** trả SYNCED chỉ vì không thấy row PENDING khi một operation đã bị xóa nhầm: trạng thái bền `lastAckedLocalSequence` và reconciliation phải phù hợp domain policy. Khi `lastAckedLocalSequence > localEditSequence` là bất thường và phải xử lý lỗi dữ liệu, không tự ép giá trị.

### 9.2. Theo dõi Room bằng Flow, bỏ subscription cũ khi đổi tài khoản

```kotlin
// Pseudocode repository/ViewModel wiring: DAO methods cần triển khai.
class NoteViewModel(
    sessions: SessionRepository,
    notes: NoteRepository
) : ViewModel() {
    @OptIn(ExperimentalCoroutinesApi::class)
    val state: StateFlow<NoteUiState> =
        sessions.currentAccount.flatMapLatest { accountId ->
            if (accountId == null) {
                flowOf(NoteUiState())
            } else {
                combine(
                    notes.observeNote(accountId, "N01"),
                    notes.observeOperations(accountId, "N01")
                ) { note, ops ->
                    if (note == null) {
                        NoteUiState(accountId, "N01")
                    } else {
                        NoteUiState(
                            accountId = accountId,
                            noteId = note.noteId,
                            body = note.body,
                            badge = deriveBadge(note, ops),
                            lastAckedServerVersion =
                                note.lastAckedServerVersion
                        )
                    }
                }.onStart {
                    // Xóa UI state của tài khoản trước trong lúc chờ
                    // query account mới phát giá trị.
                    emit(NoteUiState(accountId, "N01"))
                }
            }
        }.stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            NoteUiState()
        )
}
```

Đây là **pseudocode định hướng kiến trúc**, không phải file standalone có đủ imports/constructor; cần `ViewModel`, `viewModelScope`, `Flow.combine`, `flatMapLatest`, `stateIn`, repository/DAO đã implement. Nó không cho phép tiếp cận ghi chú chỉ vì accountId đến từ UI: session phải được xác thực, DAO scope đúng account và backend cũng phải authorize. Khi chuyển acct-A sang acct-B, **không hiển thị lại P1 của A** khi query của B chưa xong.

### 9.3. Màn Compose không tự kết luận đã ACK từ network callback

```kotlin
// Trích đoạn Compose UI, imports triển khai tùy project.
@Composable
fun NoteSyncStatus(
    state: NoteUiState
) {
    val label = when (state.badge) {
        SyncBadge.LOCAL_PENDING -> "Đã lưu trên máy · Chờ đồng bộ"
        SyncBadge.SENDING -> "Đang gửi thay đổi"
        SyncBadge.WAITING_AUTH -> "Đăng nhập lại để đồng bộ"
        SyncBadge.NEEDS_RECONCILIATION ->
            "Đang kiểm tra trạng thái đồng bộ"
        SyncBadge.CONFLICT -> "Có xung đột cần xử lý"
        SyncBadge.SYNCED -> "Đã đồng bộ"
    }
    Text(
        text = label,
        modifier = Modifier.testTag("note-sync-status")
    )
}

@Composable
fun NoteRoute(viewModel: NoteViewModel) {
    val state =
        viewModel.state.collectAsStateWithLifecycle().value
    Column {
        // Trong app thật, Editor dùng state hoisting và local save.
        Text(state.body, modifier = Modifier.testTag("note-body"))
        NoteSyncStatus(state)
    }
}
```

Khi R1 đang pending, UI hiển thị “Đã lưu trên máy · Chờ đồng bộ”. Khi ACK4 đã commit trong Room, `Flow` phát state mới và UI hiện “Đã đồng bộ” **nếu không còn local edits chờ**. Không gọi `state.badge=SYNCED` trực tiếp khi `api.submitR1` trả 200: nếu transaction local lỗi hoặc R2 pending, nhãn đó sai.

**Khả năng truy cập:** status thay đổi cần được thể hiện bằng text/semantics phù hợp, không chỉ màu xanh/đỏ. Tránh làm một `liveRegion` quá ồn khi WorkManager retry nhiều lần; thông tin “chờ đồng bộ” phải đủ rõ ngay cả khi screen reader không nhận mọi transition.

### 9.4. Trạng thái cần diễn đạt sự không chắc chắn

Với **response lost** của R1, client biết:

```text
Đã lưu trên máy: CÓ
Đã gửi ít nhất một lần: CÓ
Server chắc chắn chưa áp dụng R1: KHÔNG BIẾT
Server chắc chắn đã áp dụng R1: CHƯA CÓ ACK Ở CLIENT
Trạng thái UI phù hợp: CHỜ ĐỒNG BỘ / ĐANG XÁC MINH
```

Không hiện “Lưu thất bại, hãy bấm Lưu lại” theo cách tạo **logical request mới** nếu thực tế Worker vẫn có R1 pending và server có thể đã commit. Nếu cho phép user thao tác thử lại, nút phải **kích hoạt retry R1** (hoặc yêu cầu xác nhận khi tạo chỉnh sửa mới), không phát R2 với cùng P1 một cách mù.

### 9.5. Lưu draft và idempotency không phụ thuộc vòng đời màn hình

Activity có thể bị tái tạo khi xoay, hệ thống có thể kill process khi nền hoặc thiết bị có thể reboot. ViewModel không tồn tại sau process death; `rememberSaveable` không phải kho lưu bền thay cho Room outbox. R1 cùng payload/scope/precondition phải tồn tại trong **database on disk**. UI chỉ subscribe trạng thái, còn WorkManager/repository tiếp tục retry theo quyền và constraints.

## 10. Thiết kế fault injection: giả lập mất ACK sau server commit

Một test network bình thường chỉ chứng minh đường happy path. Để xác minh 3→4 khi response mất, phải chủ động **cho server commit trước, rồi mới làm rơi response**. Đặt timeout trước request đến server là một case khác; cả hai cần được test.

### 10.1. Điểm tiêm lỗi phải có tên rõ

| Fault ID | Điểm ngắt | Server expected sau attempt 1 | Client expected |
| --- | --- | --- | --- |
| F01 | Drop request trước khi backend nhận | N01 vẫn version3, không ledger R1 | R1 PENDING, retry. |
| F02 | Crash server trước DB COMMIT | Transaction rollback, version3, không ledger R1 | R1 PENDING/retry. |
| F03 | Drop HTTP ACK **sau DB COMMIT** | **Version4, ledger R1 ACK4** | R1 PENDING; retry R1. |
| F04 | Kill app sau khi nhận ACK nhưng trước Room commit | Version4, ledger R1 ACK4 | Room vẫn PENDING; restart retry. |
| F05 | Kill app **sau Room ACK commit** | Version4, ledger R1 ACK4 | Room ACKED; không gửi lại nếu state đã bền. |
| F06 | Gửi R1 đồng thời từ hai Worker instances | **Một commit** | Hai attempts có thể nhận cùng ACK4. |
| F07 | Retry R1 sau R2 hợp lệ đã commit | Server có thể ở version5 do R2, ledger R1 vẫn ACK4 | R1 replay outcome version4; không downgrade local version5. |

**Lưu ý F07:** đây là **case khác** với acceptance chính “chỉ gửi R1”. Nếu đã có R2, số version cuối hợp lệ có thể là 5; muốn kiểm R1 không bị apply hai lần phải xem **ledger/audit theo operation ID**, không chỉ số version cuối. Trong test cơ sở không gửi R2, version cuối **phải là 4**.

### 10.2. Một fake server đồng bộ có idempotency ledger

```kotlin
// JVM test fixture: FakeNoteServer.kt
package com.example.notes.capstone

data class TestEdit(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val expectedServerVersion: Int,
    val body: String
)

data class TestAck(
    val operationId: String,
    val previousServerVersion: Int,
    val serverVersion: Int
)

class VersionConflict : RuntimeException()
class KeyReuseConflict : RuntimeException()

class FakeNoteServer {
    var serverVersion: Int = 3
        private set
    var commitCount: Int = 0
        private set
    var body: String = "Kế hoạch tuần: bản cũ"
        private set

    // Giá trị lưu là (fingerprint, previously recorded response).
    private val outcomes =
        mutableMapOf<Pair<String, String>, Pair<String, TestAck>>()

    @Synchronized
    fun apply(
        principalAccountId: String,
        request: TestEdit
    ): TestAck {
        require(principalAccountId == request.accountId)
        require(request.noteId == "N01")
        val key = request.accountId to request.operationId
        val fingerprint = listOf(
            request.noteId,
            request.expectedServerVersion.toString(),
            request.body
        ).joinToString(separator = "|")

        outcomes[key]?.let { (recordedHash, response) ->
            if (recordedHash != fingerprint) throw KeyReuseConflict()
            return response
        }

        if (serverVersion != request.expectedServerVersion) {
            throw VersionConflict()
        }

        val oldVersion = serverVersion
        body = request.body
        serverVersion += 1
        commitCount += 1
        val ack = TestAck(
            operationId = request.operationId,
            previousServerVersion = oldVersion,
            serverVersion = serverVersion
        )
        outcomes[key] = fingerprint to ack
        return ack
    }

    @Synchronized
    fun recordedOperationCount(): Int = outcomes.size
}
```

**Đây chỉ là fake server trong một JVM process**. `@Synchronized` bảo vệ race trong fake test chạy cùng process; không đại diện cho multi-instance server, database transaction, auth/ACL thực, server crash/restart, TTL ledger, encryption hoặc API security. Với production phải triển khai cơ chế ở mục 5 trong database dùng chung và test qua integration environment có transaction thật.

### 10.3. Transport chủ động làm rơi response đầu

```kotlin
// Test harness: server ĐÃ áp dụng request,
// nhưng client nhận IOException như mất mạng.
package com.example.notes.capstone

import java.io.IOException

class DropFirstAckTransport(
    private val server: FakeNoteServer
) {
    var attempts = 0
        private set

    fun send(
        request: TestEdit,
        principalAccountId: String
    ): TestAck {
        attempts += 1
        val recorded = server.apply(principalAccountId, request)
        if (attempts == 1) {
            throw IOException("Simulated lost response after commit")
        }
        return recorded
    }
}
```

Chú ý vị trí dòng `server.apply(...)` **trước** `throw IOException(...)`. Nếu ném IOException trước server.apply, bạn đang test **F01**, không phải **F03**. Đây là khác biệt quan trọng nhất của bài. Test không nên chỉ bật/tắt wifi thật rồi đoán request đến server; một proxy/fake transport có fault point chính xác sẽ cho bằng chứng rõ hơn.

### 10.4. JVM test quan trọng nhất: gửi R1 lại không tạo version5

```kotlin
// src/test/.../RetryAfterLostAckTest.kt
package com.example.notes.capstone

import org.junit.Assert.assertEquals
import org.junit.Assert.fail
import org.junit.Test
import java.io.IOException

class RetryAfterLostAckTest {
    private val r1 = TestEdit(
        accountId = "acct-A",
        operationId = "R1",
        noteId = "N01",
        expectedServerVersion = 3,
        body = "Kế hoạch tuần: cập nhật thứ Hai"
    )

    @Test
    fun resendingR1AfterLostAckChangesVersionOnlyOnce() {
        val server = FakeNoteServer()
        val transport = DropFirstAckTransport(server)

        try {
            transport.send(r1, "acct-A")
            fail("First HTTP response should be dropped.")
        } catch (_: IOException) {
            // Expected: backend committed but the client saw no ACK.
        }

        assertEquals(4, server.serverVersion)
        assertEquals(1, server.commitCount)
        assertEquals(1, server.recordedOperationCount())

        val second = transport.send(r1, "acct-A")
        val third = transport.send(r1, "acct-A")

        assertEquals(4, second.serverVersion)
        assertEquals(4, third.serverVersion)
        assertEquals("R1", second.operationId)
        assertEquals(3, second.previousServerVersion)
        assertEquals(3, transport.attempts)
        assertEquals(4, server.serverVersion)
        assertEquals(1, server.commitCount) // The core invariant.
        assertEquals(1, server.recordedOperationCount())
        assertEquals(
            "Kế hoạch tuần: cập nhật thứ Hai",
            server.body
        )
    }
}
```

Test này **không dùng Android emulator** và **không test Room/WorkManager**; nó kiểm đúng bất biến **logical operation R1, response lost after commit, retry R1, N01 chỉ 3→4** trên fake deterministic. Nếu nó PASS nhưng backend production ghi hai commits, toàn hệ thống vẫn có lỗi. Cần thêm integration test với DB/HTTP thật ở mục 11.

### 10.5. Kiểm hai loại lỗi không được lẫn nhau

```kotlin
// Các test bổ sung trên cùng FakeNoteServer.
@Test
fun reusingR1WithDifferentPayloadIsRejected() {
    val server = FakeNoteServer()
    server.apply("acct-A", r1) // commits 3 -> 4
    val bad = r1.copy(body = "Payload khác")
    try {
        server.apply("acct-A", bad)
        fail("Same ID with different payload must fail.")
    } catch (_: KeyReuseConflict) {
        // Expected.
    }
    assertEquals(4, server.serverVersion)
    assertEquals(1, server.commitCount)
}

@Test
fun newR2WithStaleExpectedVersionMustConflict() {
    val server = FakeNoteServer()
    server.apply("acct-A", r1) // commits R1 3 -> 4
    val r2 = r1.copy(
        operationId = "R2",
        body = "Một chỉnh sửa mới"
    )
    try {
        server.apply("acct-A", r2) // stale expected=3
        fail("R2 with base version 3 should conflict.")
    } catch (_: VersionConflict) {
        // Expected.
    }
    assertEquals(4, server.serverVersion)
    assertEquals(1, server.commitCount)
}
```

Hai test ngắn này là **phương thức thêm vào cùng class `RetryAfterLostAckTest`**, dùng lại trường `r1` và imports ở trên; chúng không phải file độc lập. Không nhầm R2 với retry R1: R2 có operationId mới nhưng phải dùng expectedVersion hợp lệ hoặc đi qua conflict resolution. Trong phạm vi bài, **chỉ R1** được dùng để chứng minh version cuối phải đúng 4.

### 10.6. Thêm test F01 và F02 cho transaction boundary

```text
F01: drop trước khi server.apply(...)
  expected after attempt #1:
    serverVersion=3, commitCount=0, ledger empty
  attempt #2:
    R1 commits, serverVersion=4, commitCount=1

F02: backend DB transaction rollback trước COMMIT
  expected after attempt #1:
    version=3, ledger empty, commitCount=0
  attempt #2:
    R1 commits 3->4, ledger ACK4

F03: server COMMIT xong, response mất
  expected after attempt #1:
    version=4, ledger ACK4, commitCount=1
  attempt #2:
    same R1 returns recorded ACK4; commitCount stays1
```

F02 phải được kiểm ở backend có transaction thật hoặc fake **mô phỏng nguyên tử**, chứ không thể kiểm đúng database rollback chỉ bằng bắt IOException trong client. Khi test F02 bằng DB, kiểm cả row note và ledger sau restart server/DB connection.

## 11. Kiểm thử tích hợp Room, WorkManager và backend

Một fake server JVM chứng minh hàm dedup trong bộ nhớ. Để khẳng định một ứng dụng Android thực sự đúng, cần kiểm **dữ liệu còn sau process death**, Worker lấy đúng R1 từ Room, backend atomic ledger và client persist ACK.

### 11.1. Bốn tầng test khác nhau

| Tầng | Cần kiểm | Không thể suy ra từ kết quả |
| --- | --- | --- |
| **JVM pure unit** | State machine, fingerprint, decision retry, FakeServer R1 dedup | SQLite/HTTP/server DB thật, WorkManager scheduling. |
| **Backend transaction integration** | CAS 3→4, ledger R1 ACK4 commit cùng transaction, hai requests cạnh tranh | Android Room/outbox, UI Compose. |
| **Android Room/WorkManager instrumented** | Local note+R1 durable, Worker retry trên emulator, ACK transaction | Play release/device fleet hoặc server cloud traffic. |
| **End-to-end có fault proxy** | Real HTTP requests, drop response sau server commit, retry R1, client/server re-check | Mọi loại mạng/thiết bị và offline nhiều ngày ngoài test. |

Một suite có thể PASS cả bốn tầng trong test fixture nhưng vẫn cần monitoring và QA khi phát hành; không gọi là “đảm bảo không bao giờ lỗi” với môi trường chưa được thử.

### 11.2. Kiểm tra giao dịch server bằng SQL sau lần gửi lại

Giả sử backend test có bảng `server_notes` và `request_outcomes` ở mục 5:

```sql
-- Chỉ trên fixture test với dữ liệu giả.
SELECT account_id, note_id, server_version, body
FROM server_notes
WHERE account_id = 'acct-A' AND note_id = 'N01';

SELECT account_id, operation_id, note_id, result_version
FROM request_outcomes
WHERE account_id = 'acct-A' AND operation_id = 'R1';

SELECT COUNT(*) AS r1_outcome_rows
FROM request_outcomes
WHERE account_id = 'acct-A' AND operation_id = 'R1';
```

Sau F03 và ba attempts R1, expected:

```text
server_notes:
  acct-A, N01, server_version=4, body=P1

request_outcomes:
  acct-A, R1, N01, result_version=4

COUNT(request_outcomes for acct-A/R1)=1
count(successful UPDATE caused by R1)=1
```

**Lưu ý:** `COUNT(request_outcomes)=1` do primary key **chưa đủ** để chứng minh chỉ một DB update nếu server còn side effect ở ngoài transaction. Cần audit/commit counter/trigger hoặc một bảng revision history trong test, và xác nhận không có side effect khác lặp (notification, event, external write). Nếu idempotency ledger luôn 1 nhưng server tăng version 3→4→5 rồi overwrite ledger, test version/commit history sẽ bắt được.

### 11.3. Backend integration test cho race đồng thời

Dùng hai HTTP clients/two connections gửi **cùng R1/P1** vào backend test:

```text
Client C1: PUT R1, expected=3, P1
Client C2: PUT R1, expected=3, P1
          └── cố đến gần cùng thời điểm

Expected:
  one transaction commits N01 3 -> 4 + ledger R1
  other transaction observes recorded R1 ACK4
  both successful outcomes identify R1 version4
  serverVersion remains 4
  audit successful applies for R1 = 1
```

Không làm race test bằng cách gửi hai lần **nối tiếp** rồi coi đó là bằng chứng locking đúng. Phải tạo contention có kiểm soát tại database transaction boundary; nếu backend chạy nhiều instances, chạy qua load balancer/DB shared thật trong test environment. Nếu một request bị timeout do lock lâu, client retry **vẫn cùng R1** và ledger phải cho kết quả đúng sau khi transaction đầu hoàn tất.

### 11.4. Room instrumented test: ghi R1 bền, khởi tạo lại database

Một kiểm thử file-backed Room (không chỉ `inMemoryDatabaseBuilder`):

```text
1. Tạo test database "capstone-notes-test.db".
2. Insert note acct-A/N01:
      localEditSequence=7, lastAckedLocalSequence=6,
      lastAckedServerVersion=3, body=P1
3. Insert outbox acct-A/R1:
      expected=3, submittedLocalSequence=7,
      payload=P1, state=PENDING
4. Close Room database.
5. Open lại cùng database file.
6. Assert note còn và outbox R1 còn,
   operationId/payload/baseVersion KHÔNG đổi.
7. Fake API trả ACK4.
8. Room transaction persist ACK R1.
9. Close/reopen DB lần nữa; assert:
      N01.lastAckedServerVersion=4
      N01.lastAckedLocalSequence=7
      R1=ACKED, ackVersion=4 (nếu schema có cột đó)
10. Test duplicate local ACK -> NO_OP, không downgrade.
```

Test đóng/mở DB trong **cùng process** chứng minh dữ liệu file-backed, **không thay** test **system process death** thực. Để kiểm process kill, cần điều phối hai pha (ghi, kill process, relaunch và đọc) và đối chiếu PID; không suy từ `ActivityScenario.recreate()`. Ngoài ra backup/restore/data migration trên Android có ràng buộc khác cần test riêng.

### 11.5. WorkManager TestDriver và điểm giới hạn

Trong Android instrumented test, có thể dùng công cụ kiểm thử WorkManager (ví dụ `WorkManagerTestInitHelper`, `TestDriver` hoặc test worker builder theo phiên bản thư viện) để điều khiển điều kiện mạng/delay **theo test**, không phải chờ hệ thống tự chạy vài phút. Expected:

1. R1 PENDING ở Room trước khi Worker chạy.
2. Worker nhận R1 qua repository đúng account.
3. Fake API áp dụng R1/ACK4 rồi ném IOException ở attempt đầu.
4. Worker trả retry/được điều phối lại theo policy.
5. Attempt tiếp theo đọc **cùng operationId=R1** và **cùng payload P1**.
6. API replay ACK4, repository lưu ACK bền.
7. Test đọc lại Room và server fake: **serverVersion4, commitCount1**.

**Giới hạn:** TestDriver mô phỏng scheduler không chứng minh WorkManager ngoài đời chạy đúng thời gian khi Doze, user force-stop hoặc mạng di động chập chờn. Khi cần quan sát reboot/device idle, dùng test thiết bị/emulator riêng và ghi chính xác trạng thái/constraints. **Không test bằng cách chờ `Thread.sleep(30_000)` rồi giả định Worker chắc chắn đã chạy**.

### 11.6. Test crash trong hai cửa sổ commit khác nhau

| Điểm crash | Backend đã commit? | Room đã ACK? | Khi khởi động lại |
| --- | --- | --- | --- |
| C0 — trước gửi request | Chưa | Chưa | Gửi R1 lần đầu. |
| C1 — sau server commit, trước HTTP ACK tới client | **Có** | Chưa | Retry R1, replay ACK4. |
| C2 — sau client đọc ACK, trước Room transaction | **Có** | Chưa | Retry R1, replay ACK4. |
| C3 — giữa Room transaction trước COMMIT | **Có** | **Chưa nếu rollback** | Retry R1 và commit ACK lại. |
| C4 — sau Room ACK COMMIT | **Có** | **Có** | Không resend R1 nếu queue state ACKED. |

Test nào không chủ động xác định crash point **không đủ** để chứng minh C1–C4. Với fake network, crash app process sau khi server commit nhưng trước client persist ACK; khi reopen phải không tạo operation ID mới. Với DB transaction, xác minh trạng thái local **đầy đủ hoặc không có gì**, không có “outbox ACKED nhưng note vẫn ở serverVersion3” sau commit.

### 11.7. Trình tự chính xác của một lần chạy nghiệm thu

```text
T0  Seed server note N01 v3; ledger empty.
T1  Seed Room note local sequence7, ack sequence6, known v3.
T2  Room enqueues R1(P1, expected3), commit local transaction.
T3  Worker attempt#1 sends R1; backend commits N01 v4
    + request_outcomes R1 ACK4 in one transaction.
T4  Network proxy drops ACK4; worker sees IOException.
T5  Room persists R1 pending/retry state; server remains v4.
T6  Device reconnect / WorkManager retry attempt#2,
    sends exact same R1/P1/expected3.
T7  Backend reads ledger R1, returns recorded ACK4,
    makes no new update.
T8  Room transaction records ACK4 for R1, note known v4.
T9  Compose Flow renders "Đã đồng bộ" (no newer edit).
T10 Reopen DB; check R1 ACKED and server v4, commitCount1.
```

**Acceptance T10 phải đọc server-side state**, không chỉ UI text hoặc client local DB. Nếu server final version5 do retry R1, test **FAIL** ngay cả khi UI “Đã đồng bộ”. Nếu server v4 nhưng Room vẫn PENDING sau successful replay ACK, test **FAIL liveness/local durability** và cần xem C2/C3/repository.

### 11.8. Lệnh test Gradle có thể dùng trong dự án Android

```bash
# Tên task minh họa với module :app và variant debug.
# Chạy trong repository Android đã cấu hình đúng dependencies.
./gradlew :app:testDebugUnitTest
./gradlew :app:connectedDebugAndroidTest
```

Đừng chạy các lệnh này chỉ để “xác nhận nội dung tài liệu”. Bài học chưa biết Gradle plugins, phiên bản AndroidX Test, cấu trúc module, test runner và backend test môi trường cụ thể của dự án đang dùng. Khi triển khai, xác định đúng tasks/flavors, dùng emulator có kết nối kiểm soát và kiểm tra JUnit XML; **0 tests discovered không phải PASS**.

## 12. Ma trận kiểm thử toàn bộ bất biến R1/N01

Những ca dưới đây được chọn để **bắt lỗi ngay cả khi retry network xảy ra ngoài dự kiến**. Dùng database/test fixture **độc lập** cho các ca, chỉ nối các bước trong cùng case khi đề ghi rõ.

### 12.1. Ma trận 35 ca từ backend tới UI

| ID | Thao tác hoặc lỗi được tiêm | Expected |
| --- | --- | --- |
| T01 | Seed server N01 v3, empty ledger | Initial fixture đúng, không có R1 cũ. |
| T02 | R1 lần đầu, response tới bình thường | N01 v4, R1 ledger ACK4, Room ACKED. |
| T03 | Drop request trước server | Version3, ledger rỗng, retry R1 về sau. |
| T04 | Server transaction rollback trước commit | Version3 và ledger rỗng. |
| T05 | **Server commit R1 v4, response lost** | Server version4, ledger ACK4; client vẫn PENDING. |
| T06 | Retry chính R1 sau T05 | Replay ACK4, **không tạo version5**. |
| T07 | Retry R1 thêm lần ba | Vẫn ACK4, commitCount1. |
| T08 | Gửi hai R1 đồng thời | Chỉ một commit, hai outcomes xác minh cùng ACK4. |
| T09 | Cùng R1, payload P2 khác P1 | Key-reuse conflict, N01 giữ v4/P1. |
| T10 | Cùng R1, expectedVersion đổi 3→4 | Reject mismatched fingerprint, không apply. |
| T11 | R2 mới nhưng expected3 sau R1 | Conflict, không gắn ACK R1 cho R2. |
| T12 | R2 mới expected4 sau ACK R1 | Nếu user edit mới hợp lệ, R2 có thể tạo v5; không tính cho R1. |
| T13 | acct-B dùng R1 để truy cập N01 của A | Authorization fail, không lộ R1 ledger/body. |
| T14 | R1 chỉ đổi noteId N01→N02 khi retry | Key-reuse conflict, không update N02. |
| T15 | HTTP 503 trước commit | Retry cùng R1, không tăng version trước successful commit. |
| T16 | HTTP 429 | Backoff/rate limit, không tạo logical ID mới. |
| T17 | HTTP 401, session hết hạn | WAITING_AUTH, không gửi bằng token sai account. |
| T18 | HTTP 403 hoặc note không còn | Không retry vô hạn, giữ local draft để xử lý. |
| T19 | 409/412 không có ledger R1 | CONFLICT/RECONCILIATION, không tự ACK4. |
| T20 | Ledger R1 ACK4, N01 hiện v5 do R2 | Replay R1 ACK4; client không downgrade v5. |
| T21 | Ledger hết TTL, N01 hiện v4 | Không giả vờ biết R1 apply; reconcile từ durable audit. |
| T22 | Room local save crash giữa note và outbox | Transaction không để lại note sửa mới mà thiếu R1. |
| T23 | C1: server commit rồi client process chết | Reopen Room, retry R1, ACK4 đúng. |
| T24 | C2: client đọc ACK rồi chết trước Room commit | R1 vẫn PENDING; replay ACK4 và persist. |
| T25 | C3: kill trong Room ACK transaction | Rollback hoặc commit trọn; không half-ACK. |
| T26 | C4: kill sau Room ACK commit | Reopen ACKED, không tạo/sync R1 lại vô cớ. |
| T27 | Local edit sequence8 sau R1 sequence7 | ACK R1 không overwrite draft seq8. |
| T28 | Room có R2 waiting sau ACK R1 | UI vẫn pending cho seq8, không SYNCED toàn note. |
| T29 | Chuyển acct-A→acct-B trước worker retry | Không gửi A bằng token B; UI không lộ P1. |
| T30 | WorkManager retry sau mạng trở lại | Đọc R1 từ Room, giữ payload và expected3. |
| T31 | WorkManager stop/constraint change | R1 durable, không suy work success là server ACK. |
| T32 | Server restart sau commit R1 | Ledger DB durable vẫn replay ACK4. |
| T33 | App restart/reboot khi R1 PENDING | R1 còn và được lên lịch lại khi đủ điều kiện. |
| T34 | Compose hiển thị trạng thái trước ACK | “Đã lưu trên máy · Chờ đồng bộ”, không “Đã đồng bộ”. |
| T35 | Sau ACK4 và không có edit mới | UI SYNCED; server v4, Room ack v4, commitCount1. |

**T05–T07** là chuỗi nghiệm thu quan trọng nhất của tiêu đề bài, nhưng trong test matrix chúng được xem là các **điểm đo của cùng một scenario có thứ tự**; trước một scenario độc lập khác, hãy reset fixture. Nếu chạy T12 với R2 hợp lệ, version5 **không vi phạm** bất biến “R1 chỉ áp dụng một lần”, nhưng khi báo cáo phải chỉ rõ T12 có thêm R2. Không dùng version cuối 5 của T12 để chấm FAIL cho riêng T06.

### 12.2. Test dữ liệu và test trạng thái khác nhau

Một run PASS phải có cả hai:

```text
SERVER-SIDE
  N01 serverVersion == 4
  N01 body == P1
  request_outcomes[(acct-A,R1)] == ACK4
  successful commits caused by R1 == 1

ANDROID-SIDE
  Room outbox R1 == ACKED (ACK version4 persisted)
  notes[(acct-A,N01)].lastAckedServerVersion == 4
  notes[(acct-A,N01)].lastAckedLocalSequence == 7
  notes[(acct-A,N01)].localEditSequence == 7
  Compose badge == SYNCED
```

Với R2/sequence8, đổi expectation phía UI: ACK R1 chỉ xác nhận local sequence7, **không** làm toàn note SYNCED. Nếu muốn kết luận “N01 chỉ tăng 3→4”, test phải **không gửi R2** trong kịch bản chính.

### 12.3. Bộ test dữ liệu trước/sau khi server restart

FakeServer trong JVM chỉ giữ ledger trong RAM. Nếu backend thật dùng cache process-local mà **không persist ledger**, sau restart sẽ quên R1. Thiết kế integration test:

1. Tạo N01 version3 trong database test **thật**.
2. Gửi R1, server commit 3→4 + ledger R1 ACK4, không trả response.
3. Kill **backend process** hoặc thay instance, giữ **database server**.
4. Gửi R1 từ một backend instance mới.
5. Assert trả recorded ACK4, không tạo version5.
6. Query DB/audit để chứng minh một commit.

Nếu ledger là cache TTL ngắn hoặc mất khi server restart, chức năng idempotency không đủ cho WorkManager offline dài ngày. Đây là lý do không dùng singleton map fake làm bằng chứng sản xuất.

### 12.4. Test nhiều accounts phải kiểm cả thông tin bị tiết lộ

Giả sử acct-B cố gửi `operationId=R1` và `noteId=N01` của acct-A. Backend phải **authorize trước khi trả cached outcome**. Không trả “R1 đã cập nhật N01 thành version4” cho user B, kể cả khi B không thể update note. Phản hồi 403/404 cần tuân thủ policy chống enumeration của sản phẩm.

Tương tự, `Room WHERE operationId='R1'` mà **thiếu accountId** có thể trả operation của tài khoản khác. Để tránh nhầm khi nhiều accounts cùng có id R1, mọi DAO query phải scope bằng cả account và op/note ID.

### 12.5. Coverage checklist trước khi kết luận “exactly once”

| Phát biểu | Bằng chứng cần |
| --- | --- |
| “Client đã gửi R1 đúng một lần” | Số HTTP attempts; **không phải mục tiêu** khi mạng mất. |
| “Server chỉ ghi một lần cho R1” | Transaction audit/commitCount, serverVersion sau retries. |
| “Client biết kết quả cuối” | Recorded ACK4, operation identity/hash được kiểm. |
| “Room không mất R1 khi restart” | File-backed storage/restart test. |
| “UI đã đồng bộ” | Room ACK persisted và không còn edit chưa ACK. |
| “Đúng account” | Authenticated principal + Room account scope + test không lộ dữ liệu. |
| “Không retry mãi khi lỗi permanent” | WAITING_AUTH/CONFLICT/BLOCKED states và triggers để resume. |
| “Hệ thống vẫn đúng sau server restart” | Ledger durable trên DB shared, không chỉ RAM. |

Nếu chỉ có **một screenshot “Đã đồng bộ”**, kết luận **INCONCLUSIVE** cho yêu cầu “N01 chỉ tăng 3→4”. Nếu server chỉ kiểm version sau khi R1 một lần rồi không gửi lại, kết luận **INCONCLUSIVE** cho phần mất phản hồi/retry. Bằng chứng phải đúng fault window.

## 13. Quan sát, chẩn đoán và bảo vệ dữ liệu trong lần retry

Một hệ thống đúng cần có cách nhận biết **R1 được replay chứ không commit lại**, nhưng báo cáo production không được làm lộ nội dung ghi chú, token hay danh sách hành động riêng tư của người dùng.

### 13.1. Phân biệt metrics chất lượng và bằng chứng đúng một operation

| Metric | Giá trị kỳ vọng trong test R1 | Giới hạn |
| --- | --- | --- |
| `HTTP attempts for R1` | **3** trong kịch bản gửi R1 ba lần | Cho biết số lần thử, không chứng minh đúng một commit. |
| `Server successful applies R1` | **1** | Chỉ đúng nếu đo tại transaction commit. |
| `Server idempotency replay R1` | **2** sau ba attempts, giả sử response #1 bị mất | Replay phải không update note. |
| `Server N01 final version` | **4** | Chỉ kết luận khi test **không có R2**. |
| `Server ledger outcome` | **R1 → ACK4** | Phải bền sau server restart. |
| `Room ACK durable` | **R1 ACKED, version4** | Cần close/reopen DB hoặc process restart test. |
| `Compose status` | **Đã đồng bộ** | Chỉ khi local sequence7 đã ACK và không có edit mới. |

**Không dùng metric production kiểu `HTTP 200 rate=100%` làm chứng minh side effects exactly-once**. Có thể 200 OK đều là phản hồi sau hai lần DB update nếu backend thiết kế sai. Quan trọng nhất là **transaction count/audit theo logical operation** và trạng thái tài nguyên sau retry.

### 13.2. Schema sự kiện chẩn đoán không chứa nội dung ghi chú

```kotlin
// com.example.notes.diagnostics.SyncDiagnostic.kt
package com.example.notes.diagnostics

enum class SyncEventType {
    OUTBOX_ENQUEUED,
    SEND_ATTEMPT_STARTED,
    TRANSIENT_NETWORK_ERROR,
    SERVER_REPLAY_ACK_ACCEPTED,
    SERVER_ACK_ACCEPTED,
    ROOM_ACK_COMMITTED,
    AUTH_REQUIRED,
    VERSION_CONFLICT,
    IDEMPOTENCY_KEY_MISMATCH,
    RECONCILIATION_REQUIRED
}

data class SyncDiagnostic(
    val event: SyncEventType,
    val appVersionCode: Long,
    val attemptBucket: String,
    val operationType: String = "UPDATE_NOTE",
    val errorCategory: String? = null
)
```

Trên **test fixture**, có thể ghi thêm op R1/N01 để liên kết chính xác. Trên **production**, operationId/noteId/accountId có thể là định danh người dùng có khả năng liên kết các hành động, nên phải cân nhắc tối thiểu hóa, hashing có phạm vi/quyền/retention, truy cập theo nhiệm vụ và chính sách privacy. Không log `body=P1`, bearer token, SQL bind args hoặc raw HTTP response chứa note. Nếu cần security incident forensic, dùng quy trình được phê duyệt, không mở full payload logging mặc định.

### 13.3. Timeline cho một báo cáo test có nguồn

```text
runId          = capstone-local-run-01  (test ID giả)
accountSlot     = A                     (không phải user ID thật)
noteSlot        = N01
operationSlot   = R1
scenario        = DROP_RESPONSE_AFTER_COMMIT

event 01        = ROOM_OUTBOX_R1_COMMITTED
event 02        = HTTP_R1_ATTEMPT_1
event 03        = SERVER_R1_COMMIT_V3_TO_V4
event 04        = HTTP_ACK_DROP_SIMULATED
event 05        = WORKMANAGER_R1_RETRY_SCHEDULED
event 06        = HTTP_R1_ATTEMPT_2
event 07        = SERVER_R1_LEDGER_REPLAY_ACK4
event 08        = ROOM_ACK_R1_VERSION4_COMMITTED

serverVersion   = 4
serverCommitCountForR1 = 1
clientR1State   = ACKED
result          = PASS
```

Đây là **expected report của một bài test**, không phải log thực tế đã chạy trong phiên làm bài Markdown. Nếu chưa có event 08 do Room transaction lỗi, kết luận **không PASS end-to-end** dù server commit count đã đúng; phân biệt test backend PASS và test client durability FAIL.

### 13.4. Timeout không nên gây retry storm

R1 có thể retry khi hết mạng, nhưng nếu hàng nghìn người dùng reconnect cùng lúc, WorkManager retry đồng loạt có thể gây quá tải. Hệ thống cần:

- Exponential backoff/jitter được thiết kế phù hợp, giới hạn attempts theo loại lỗi.
- Tôn trọng `Retry-After` nếu backend rate-limit/503 có hướng dẫn.
- Giới hạn concurrency theo account, queue ordering và global backend capacity.
- Không tạo operation mới khi retry; giữ R1 trong Room.
- Trạng thái chờ khi 401 cần login hoặc 409 cần resolve, thay vì spin.
- Monitoring queue backlog, retry delay, successful ACK, conflict và account scope violations.

**Liveness và safety là hai tiêu chí khác nhau.** Liveness muốn eventual ACK khi mạng/credentials tốt; safety yêu cầu không tạo phiên bản5 do R1 trong mọi trường hợp. Giải pháp “retry nhanh hơn” có thể tăng xác suất quá tải nhưng không sửa được backend nếu thiếu ledger.

### 13.5. Cẩn trọng với notification, search index và event bus

Thêm một dòng ledger cho DB note **chưa bảo đảm tất cả side effects khác** không lặp. Ví dụ khi server apply R1:

```text
DB note version 3->4
Search index update
Notification "N01 changed"
Audit/history event
Push event to other devices
```

Nếu notification/push được gửi **ngoài transaction** ở mỗi lần endpoint nhận request, retry R1 có thể gửi hai notifications dù N01 chỉ version4. Một mô hình bền hơn:

1. Trong **cùng transaction** cập nhật N01 và lưu ledger, tạo **server outbox event** có unique event ID ràng buộc R1.
2. Worker server-side dispatch event; consumer de-duplicate theo event ID nếu vận chuyển có thể lặp.
3. Nếu dispatch bị gián đoạn, retry event, **không insert event thứ hai cho R1**.

Không tuyên bố “exactly-once toàn hệ thống” chỉ vì update một row DB đúng một lần; cần xác định **đơn vị side effect nào** được bảo đảm, đặc biệt khi tích hợp search, analytics, notifications và push.

### 13.6. Quyền riêng tư khi tạo ảnh/log test

Nếu capstone bổ sung Compose screenshot để chẩn đoán khi UI chưa hiện “Đã đồng bộ”:

- Dùng fixture N01/P1 giả và tài khoản test acct-A.
- Không upload database người dùng hoặc màn hiển thị ghi chú riêng lên CI.
- Screenshot phải được copy khỏi emulator test về host và gắn đúng run/test case.
- JUnit XML nên ghi status/expected version, không ghi plaintext ghi chú thật.
- Debug APK/test APK và reports cần retention/quyền truy cập phù hợp.

**Ưu tiên bằng chứng có cấu trúc**: serverVersion=4, commitCountForR1=1, ledger ACK4, Room state ACKED. Ảnh UI giúp xác minh hiển thị, nhưng không thay được các assertions về backend.

### 13.7. Kết luận PASS, FAIL và INCONCLUSIVE

| Quan sát | Kết luận đúng |
| --- | --- |
| Server v4, R1 ledger ACK4, commitCount1, Room ACKED4, UI SYNCED | **PASS** cho scenario chính. |
| Server v5 dù chỉ gửi R1 | **FAIL**: duplicate side effect/vi phạm contract. |
| Server v4, commitCount1 nhưng Room R1 vẫn PENDING sau replay ACK | **FAIL** end-to-end: local ACK persistence/scheduling. |
| Server v4, client UI SYNCED nhưng chưa kiểm ledger/commitCount | **INCONCLUSIVE** về exactly-once. |
| Timeout sau request nhưng không biết server có commit | **INCONCLUSIVE** cho trạng thái server; retry cùng R1. |
| N01 v5 sau một R2 mới được ACK độc lập | Không phải FAIL của R1, kiểm audit theo operation. |
| R1 với P2 bị server từ chối, N01 v4/P1 | **PASS safety** cho test key misuse. |
| Server ledger hết hạn, hiện N01 v4 nhưng không có operation history | **NEEDS_RECONCILIATION**, không tự coi ACK R1. |

Không làm đẹp dashboard bằng cách chuyển mọi kết quả chưa đo được thành PASS. Một hệ thống offline-first phải xử lý trạng thái **chưa chắc server đã commit** như một phần bình thường của thiết kế.

## 14. Các sai lầm khiến R1 bị áp dụng hai lần hoặc bị đánh dấu ACK sai

| Sai lầm | Vì sao nguy hiểm | Cách sửa hoặc kiểm chứng |
| --- | --- | --- |
| Thấy timeout rồi tạo `R1-retry-2`. | Server coi là operation mới, không replay ACK cũ. | Giữ `operationId=R1` xuyên các attempts. |
| Bấm nút Lưu lại tạo operation mới dù R1 vẫn pending. | Có thể gửi trùng cùng nội dung như chỉnh sửa khác. | Nút “Thử đồng bộ lại” phải enqueue/retry R1; edit mới là R2 có contract riêng. |
| Sửa payload P1 trong row R1 khi user gõ tiếp. | Cùng key nhưng khác body, phá fingerprint/idempotency. | Payload snapshot bất biến; tạo R2 cho edit mới. |
| Đổi `expectedServerVersion=3` thành 4 khi retry. | Client tự giả định server đã commit. | Giữ baseVersion3 trong R1, hỏi ledger để biết outcome. |
| Dùng server `version++` cho mỗi HTTP call. | R1 có thể làm N01 thành 5/6 khi retry. | CAS expected3 + durable ledger dedup. |
| Dùng HTTP PUT rồi gọi là hoàn toàn idempotent. | Side effect version/history/notification vẫn có thể lặp. | Test commit count và mọi side effects liên quan. |
| Chỉ kiểm `serverVersion=4` sau attempt1. | Chưa chứng minh attempt2 không bump lên 5. | Gửi lại R1 nhiều lần và kiểm version/commit count. |
| Chỉ kiểm `COUNT(ledger)=1`. | Server có thể update hai lần trước khi overwrite row ledger. | Kiểm version/audit successful commits theo R1. |
| Ghi note rồi commit, sau đó ghi ledger trong transaction khác. | Crash giữa hai lần commit làm ledger thiếu. | Atomic note+ledger transaction. |
| Ghi ledger ACK trước rồi update note sau. | Crash có ACK4 giả, N01 vẫn v3. | Atomic transaction, test rollback/crash boundary. |
| Chỉ dùng in-memory dedup map trong server. | Restart backend mất history R1. | Ledger durable/shared DB và test restart. |
| Ledger TTL ngắn hơn thời gian Worker offline. | Retry sau vài ngày không tìm được ACK cũ. | Retention/reconciliation phù hợp retry horizon. |
| Thấy N01 hiện 4 rồi kết luận R1 đã commit. | Có thể thao tác khác tạo version4. | Tra outcome R1/audit, không suy từ current version. |
| Thấy 409 rồi tự đánh dấu R1 ACKED4. | Có thể xung đột với R2/thiết bị khác. | Phân loại idempotency replay và precondition failure riêng. |
| Cùng R1 gửi payload P2 nhưng server vẫn chấp nhận. | ID không còn đại diện một logical operation. | So fingerprint và reject key-reuse mismatch. |
| Idempotency key global không gắn account. | R1 của acct-B có thể va với R1 của acct-A. | Unique scope theo authenticated account+operationId. |
| Server trả ledger trước khi authorize. | Có thể lộ note/cached response của người khác. | AuthN/AuthZ trước khi replay outcome. |
| Client tin `accountId` trong Intent/deep link. | Gửi/hiển thị dữ liệu sai account. | Session-scoped repository/DAO và backend authorization. |
| Room query bằng operationId mà thiếu accountId. | Có thể lấy R1 từ account khác. | Composite key + WHERE accountId. |
| Lưu body mới và R1 ở hai Room transactions. | Crash có note local mới nhưng không có outbox. | Atomic local note+operation write. |
| Xóa R1 khỏi Room ngay khi bắt đầu gửi. | Timeout hoặc process death mất khả năng retry. | Giữ R1 đến khi ACK/reconcile được persist. |
| Coi state `SENDING` là chắc đã đến server. | Worker có thể chết trước network send. | SENDING chỉ là lease/trạng thái tạm. |
| Coi WorkManager `Result.success()` là ACK server. | Success cũng dùng khi pause auth/conflict. | Domain ACK nằm trong Room, scheduler result riêng. |
| Tự sinh `operationId` trong `doWork()`. | Mỗi retry một logical edit. | Chỉ đọc operation ID đã lưu từ Room. |
| Đưa access token vào WorkRequest.inputData. | Token cũ/rò và dễ dùng sai account. | Lấy credential an toàn tại thời điểm send, scope account. |
| Retry 401 vô hạn như lỗi mạng. | Gửi sai credential/lãng phí, không phục hồi. | WAITING_AUTH và resume sau re-auth. |
| Retry 409 vô hạn khi thật sự là conflict. | Không tạo tiến triển, nguy cơ quá tải. | Hòa giải version và cho user xử lý. |
| Cho hai Workers xử lý R1, tin uniqueWork bảo đảm once. | Có thể vẫn có race/process restart/multi-device. | Claim/lease local và server idempotency. |
| `ExistingWorkPolicy.KEEP` rồi không drain/reschedule. | Thao tác mới có thể không được chạy tới. | Worker xử lý queue hoặc bảo đảm enqueue lại. |
| Bỏ WorkManager constraints rồi chạy HTTP trên main thread. | Jank/ANR, không bền khi app nền. | CoroutineWorker, constraints, repository thread-safety. |
| Tin retry sẽ chạy đúng 30 giây dù thiết bị offline/Doze. | Android scheduling không có deadline đó. | Bảo đảm eventual safety, đo đúng constraints/time. |
| Nhận ACK4 rồi đánh SYNCED trước Room transaction. | Process death khiến UI nói đã sync nhưng DB vẫn pending. | Persist verified ACK trước, derive UI từ Flow. |
| Chỉ check HTTP 200, không check operationId. | ACK của R2 có thể bị gắn cho R1. | Xác minh account/note/op/fingerprint/version chain. |
| Duplicate local ACK làm CAS fail rồi báo conflict. | Một callback duplicate hợp lệ thành lỗi giả. | ACK handler idempotent, lưu ackVersion/outcome. |
| ACK R1 ghi đè note.body mới seq8 về P1. | Mất thay đổi local của người dùng. | ACK chỉ đánh dấu sequence7, không overwrite draft8. |
| ACK R1 đánh local sequence8 cũng đã sync. | R2 còn pending nhưng UI hiển thị SYNCED. | lastAckedLocalSequence=7, UI pending cho seq8. |
| App đổi account nhưng Worker gửi A bằng token B. | Vi phạm quyền riêng tư dữ liệu. | Pause/validate account scope và backend auth. |
| Dùng `ActivityScenario.recreate()` gọi là process death test. | Activity recreation không kill process. | Test hai pha/PID, file-backed Room. |
| Fake server map có `@Synchronized` rồi cho là production atomic. | Backend nhiều instances/DB có race khác. | Integration test DB transaction thật, shared ledger. |
| Chỉ drop request trước server rồi gọi là mất ACK sau commit. | Không kiểm cửa sổ nguy hiểm nhất F03. | Backend commit trước, proxy drop response sau. |
| Test trên DB Room in-memory và gọi là crash-safe. | Mất dữ liệu khi process chết. | Test file-backed Room, close/reopen và system kill. |
| Thấy UI Compose “Đã đồng bộ” rồi chốt PASS. | Không chứng minh N01 version/commit count. | Đọc server DB, ledger và Room ACK. |
| Lưu raw note body/token vào CI evidence. | Rò dữ liệu người dùng. | Fixture giả, safe event codes, retention và quyền truy cập. |
| Đưa tất cả error vào `Result.retry()`. | Permanent lỗi cũng loop vô hạn. | Outcome classifier, WAITING_AUTH/CONFLICT/BLOCKED. |
| Xóa note/outbox khi nâng cấp Room để “dọn dữ liệu cũ”. | Mất R1 pending và khả năng retry khi user offline. | Migration giữ operations, test upgrade. |
| Đồng bộ operation của acct-A khi đăng xuất chỉ vì outbox còn. | Có thể dùng token không hợp lệ hoặc sai principal. | Account-bound auth, disable/resume có kiểm soát. |
| Retry R1 có commit side effect ngoài DB hai lần. | Notification/search indexing bị duplicate. | Server transactional outbox, consumer idempotency. |
| Gắn version5 của R2 làm lỗi R1 nếu có audit R2 riêng. | Test kết luận sai khi có chỉnh sửa hợp lệ mới. | Scope bài test chỉ R1 hoặc audit theo operation. |
| Tự tăng local sequence rồi báo server version tăng. | Trộn local edit counters với server revision. | Dùng tên trường và assertions riêng. |

### 14.1. Cây chẩn đoán khi N01 tăng sai

```text
Sau retry, N01 serverVersion != 4?
      │
      ├── N01 vẫn 3
      │     ├── request chưa tới server?
      │     ├── transaction rollback?
      │     ├── 401/409/403?
      │     └── WorkManager chưa chạy vì constraints?
      │
      ├── N01 thành 5 mà chỉ có R1
      │     ├── client đã đổi operationId?
      │     ├── server thiếu ledger?
      │     ├── update version++ mỗi attempt?
      │     ├── ledger không atomic với note?
      │     └── side effect duplicated?
      │
      └── N01 thành 5 và có R2
            ├── audit ghi R1 v4, R2 v5? → Có thể hợp lệ
            └── R1 bị ghi hai lần?        → FAIL

N01 ở 4 nhưng Room vẫn PENDING?
      │
      ├── response đã mất và chưa retry?
      ├── ledger không replay outcome?
      ├── ACK validation sai op/payload?
      ├── Room ACK transaction rollback?
      └── session/account switch làm pause?
```

Không khắc phục “N01 lên 5” bằng cách gán cưỡng bức `serverVersion=4` sau khi dữ liệu đã bị ghi sai, vì có thể phá lịch sử và ghi đè thao tác R2 hợp lệ. Phải tìm commit/operation thực và có migration/reconciliation an toàn dựa trên bằng chứng.

### 14.2. Phân biệt an toàn dữ liệu với tiến trình đồng bộ

Một hệ thống có thể **an toàn nhưng chưa đồng bộ xong**:

- Server commit R1 đúng một lần, ACK mất, client pending.
- Backend tạm quá tải, chưa áp dụng R1, client retry theo backoff.
- Client chờ đăng nhập lại, không gửi bằng token khác.
- Ledger hết hạn, client dừng để hòa giải thay vì phát operation mới.

Đó có thể là **HOLD/NEEDS_ACTION**, không nên sửa bằng cách bỏ các guardrails và ép update. Ngược lại, nếu server đã bump version5 do retry R1, mặc dù client hiện SYNCED, đó là **FAIL correctness**.

### 14.3. Những phần không thể “đảm bảo bằng WorkManager”

WorkManager không biết:

- N01 version3 hay 4 trên server.
- Ledger R1 đã commit hay chưa.
- R1 đã gửi với payload P1 hay bị thay.
- Backend đang có R2 hợp lệ khác.
- ACK4 tới client có đúng operation account/scope không.

Vì vậy WorkManager chỉ nên **đánh thức domain sync logic**; repository, HTTP adapter, backend transaction và Room ACK validator thực hiện những bảo đảm còn lại.

### 14.4. Tiêu chí dừng trước khi đưa lên production

Không ship nếu:

1. Không tạo được test **response lost after server commit**.
2. Không có idempotency ledger bền được ghi nguyên tử với N01 update.
3. Client sinh request ID mới trong retry path hoặc payload có thể biến đổi.
4. Không có cách phân biệt **R1 replay** và **R2 conflict**.
5. Room ACK chưa bền, có thể xóa outbox trước khi persist.
6. Account switch có đường gửi A bằng credential B.
7. Room migration có thể làm mất pending operations.
8. Test fail mà pipeline CI vẫn xanh hoặc không lưu được báo cáo để điều tra.

Đây là **release gate ví dụ** cho tính năng đồng bộ ghi chú; khi hệ thống có rủi ro dữ liệu thật, một lỗi nghiêm trọng được xác nhận nên chặn rollout dù UI tests khác đang PASS.

## 15. Bài thực hành: chứng minh R1 bị gửi lại nhưng N01 chỉ tăng 3→4

**Đề bài.** Bạn phụ trách phần đồng bộ của một ứng dụng sổ tay Android bằng Kotlin, Jetpack Compose, ViewModel/Flow, Room và WorkManager. Một người dùng giả thuộc account **acct-A** vừa chỉnh sửa ghi chú **N01**. Server đang lưu **serverVersion=3**, còn điện thoại đã ghi bản nháp mới với **localEditSequence=7** và tạo một thao tác đồng bộ **R1**. Khi WorkManager gửi R1, response bị mất; phải chứng minh việc gửi lại không tạo revision5.

### 15.1. Dữ kiện chung cho tám ca

| Trường | Giá trị cố định |
| --- | --- |
| Account | **acct-A** |
| Note | **N01** |
| Server version ban đầu | **3** |
| Server body ban đầu | “Kế hoạch tuần: bản cũ” |
| Local body muốn lưu | **P1 = “Kế hoạch tuần: cập nhật thứ Hai”** |
| Logical request ID | **R1** |
| Expected server version trong R1 | **3** |
| Local edit sequence của P1 | **7** |
| Local last ACK sequence trước khi gửi | **6** |
| Local last ACK server version | **3** |
| Outbox row | **(acct-A,R1), state=PENDING** |
| Idempotency ledger ban đầu | **Rỗng** |
| Server contract | Một successful edit tăng version đúng 1 và atomic ledger. |
| Kết quả R1 hợp lệ | **ACK R1, previousVersion=3, serverVersion=4** |

**Các ca A–H độc lập.** Trước mỗi ca, **reset lại toàn bộ server note/version, ledger, Room outbox và các biến test** theo bảng chung. Nếu một ca nói “lần 1 rồi lần 2”, chỉ khi đó mới thực hiện liên tiếp trong cùng ca. Không lấy version4 hoặc ledger R1 của ca B làm trạng thái ban đầu của ca C; không cộng số HTTP attempts giữa các ca.

Những giá trị sau **không đồng nhất**:

- `serverVersion` của N01 được kiểm ở backend.
- `localEditSequence` của bản nháp trên Android.
- `attemptCount` là số lần truyền HTTP, **không phải số update DB**.
- `commitCountForR1` là số lần backend thực sự áp dụng R1.
- `Room ACK status` là trạng thái được client lưu bền, có thể chậm hơn server.

### 15.2. Ca A — Request mất trước khi tới server

Lần 1 WorkManager cố gửi R1 nhưng proxy chặn **trước khi backend nhận request**. Sau khi mạng trở lại, Worker đọc row R1 trong Room và gửi lại không đổi.

**Câu hỏi:**

1. N01 serverVersion và ledger phải thế nào ngay sau lần 1?
2. Lần 2 phải dùng operationId, expectedVersion và payload nào?
3. Sau khi lần 2 được commit bình thường, serverVersion và `commitCountForR1` bằng bao nhiêu?
4. Tổng số HTTP attempts có thể là 2 nhưng số successful applies là mấy?
5. Nếu UI hiện SYNCED ngay sau lần 1 timeout, lỗi thuộc tầng nào?
6. Trong ca này client có thể suy chắc server chưa commit chỉ từ IOException không, hay cần dựa vào fault injection đã biết?

### 15.3. Ca B — Server commit nhưng ACK bị mất (ca chính)

Lần 1 backend đã **COMMIT N01 từ 3 lên 4**, đồng thời ghi `request_outcomes[(acct-A,R1)]=ACK4`. Proxy xóa response trước khi Android đọc được, nên Room vẫn `R1=PENDING`. WorkManager gửi lại R1 ở lần 2; để test kỹ hơn, harness gửi R1 thêm lần 3, cùng ID và P1.

**Câu hỏi:**

1. Sau attempt1, server có thể hiện version mấy, client Room được phép tự ghi ACK chưa?
2. Lần 2 server cần kiểm tra gì **trước khi** điều kiện version3?
3. Lần 2 và 3 phải trả response gì?
4. Sau cả ba attempts, giá trị `serverVersion`, `commitCountForR1` và số ledger outcomes của R1 phải là bao nhiêu?
5. Room phải lưu gì sau khi nhận recorded ACK4?
6. Một test chỉ assert `serverVersion==4` sau attempt1 có đủ chứng minh đề bài không?
7. Nếu server trả ACK4 nhưng app chưa persist Room ACK vì storage exception, kết luận backend và end-to-end có giống nhau không?

### 15.4. Ca C — Retry sai cách làm thay đổi danh tính

Sau khi R1 đã commit thành version4 và response bị mất, một người lập trình viết code:

```kotlin
// SAI: tạo logical operation mới sau timeout.
catch (e: java.io.IOException) {
    val newOperationId = "R1-retry-2"
    sendEdit(
        operationId = newOperationId,
        noteId = "N01",
        expectedVersion = 3,
        body = "Kế hoạch tuần: cập nhật thứ Hai"
    )
}
```

**Câu hỏi:**

1. Vì sao backend không thể replay `request_outcomes[(acct-A,R1)]` cho `R1-retry-2`?
2. Nếu server dùng **CAS expectedVersion=3** và N01 hiện 4, lần thử mới phải tạo thành version5 hay conflict?
3. Nếu backend **mù quáng version++** ở mọi request, hậu quả là gì?
4. Sửa code retry như thế nào để giữ đúng danh tính và payload?
5. Nếu client không còn R1 row vì đã xóa nhầm khi gửi lần đầu, việc tạo R1 mới từ dữ liệu hiện tại có an toàn không?
6. Bài test cần kiểm thêm ledger/commitCount nào để bắt lỗi này?

### 15.5. Ca D — Cùng R1 nhưng nội dung thay đổi

Server đã commit R1/P1 thành N01 v4. Trong lúc response bị mất, user sửa thêm một ký tự, UI đổi body local thành **P2 = “Kế hoạch tuần: cập nhật thứ Hai và thứ Ba”** và tăng localEditSequence thành **8**. Một bản code lỗi đọc `notes.body` hiện tại làm payload của lần gửi lại R1 thành **P2**.

**Câu hỏi:**

1. Vì sao lần retry với `operationId=R1` nhưng `body=P2` phải bị từ chối?
2. Server version của N01 phải còn bao nhiêu sau request sai?
3. R1 còn đại diện cho payload nào?
4. P2 nên được lưu trong operation mới nào, và khi nào mới biết expectedServerVersion hợp lệ cho operation mới?
5. Khi ACK4 của R1 về, Android nên cập nhật những field ACK nào?
6. UI có được hiển thị SYNCED khi local sequence8 chưa được ACK không?
7. Nếu backend vô tình áp dụng P2 dưới R1, bất biến nào đã bị phá?

### 15.6. Ca E — Client chết sau khi nhận ACK, trước khi ghi vào Room

Độc lập với A–D: backend commit R1 v4 + ledger, response ACK4 **đã tới Worker**, nhưng app process bị kill ngay trước transaction lưu ACK vào Room. Khi app mở lại, Room còn row `R1=PENDING`, version được client biết vẫn **3**.

**Câu hỏi:**

1. R1 trong Room còn PENDING có chứng minh server chưa commit không?
2. Worker mới có nên tạo R2 với cùng P1 không?
3. Khi retry đúng R1, backend trả gì?
4. Sau khi client persist ACK transaction thành công, Room fields kỳ vọng là gì?
5. Nếu process lại chết **sau Room transaction commit**, lần khởi động sau có cần resend R1 không?
6. Test `ActivityScenario.recreate()` có đủ để chứng minh system process death không?

### 15.7. Ca F — Hai Workers cùng gửi R1 và có thêm R2

Độc lập với A–E: hai Worker instances W1 và W2 cùng lấy R1/P1 với expectedVersion3 rồi gửi gần như đồng thời. Server dùng transaction/ledger đúng và cuối cùng commit R1 đúng một lần, version4. Sau khi ACK4, người dùng **thực sự tạo một chỉnh sửa mới R2**, body P2, expectedVersion=4, và server commit R2 thành version5.

**Câu hỏi:**

1. Số HTTP attempts của R1 có thể là mấy? Số commits của **R1** bắt buộc là mấy?
2. Hai responses của R1 có thể cùng báo serverVersion nào?
3. Có phải serverVersion cuối **5** là bằng chứng R1 gửi lại sai không?
4. Muốn chứng minh đúng, cần truy vấn audit theo operation IDs như thế nào?
5. Nếu R2 gửi với expectedVersion3 thay vì 4 sau R1, backend phải làm gì?
6. Unique WorkManager work có thể thay hoàn toàn server ledger không?

### 15.8. Ca G — Đổi tài khoản trong lúc R1 pending

Độc lập với A–F: sau khi Room enqueue R1 của **acct-A**, người dùng logout A và login **acct-B**. WorkManager thức dậy khi mạng trở lại. Một implementation lỗi chỉ lấy “token hiện tại” mà không kiểm account của outbox.

**Câu hỏi:**

1. Vì sao gửi R1 của acct-A kèm token acct-B nguy hiểm?
2. Worker nên xử lý row R1 như thế nào khi không có credential hợp lệ cho A?
3. Server phải kiểm account ở điểm nào so với idempotency ledger?
4. Room DAO query phải dùng những khóa nào?
5. UI của B có được hiển thị body P1 thuộc A trong thời gian query B loading không?
6. Nếu acct-B cũng có operationId R1 của riêng mình, server dedup scope nào để không va nhau?

### 15.9. Ca H — Ledger hết hạn trước khi WorkManager retry

Độc lập với A–G: R1 đã commit N01 v4 nhưng HTTP ACK mất; thiết bị offline **14 ngày**. Hệ thống backend cấu hình xóa request outcomes sau **1 ngày**. Khi mạng trở lại, server nhận lại R1/P1 expectedVersion3, nhưng ledger R1 đã bị xóa và N01 đang version4.

**Câu hỏi:**

1. Conditional update có nên tăng N01 lên 5 chỉ để “cho retry thành công” không?
2. `serverVersion=4` mà ledger trống có đủ chứng minh R1 đã commit không?
3. Chỉ trả `409 version conflict` có giúp client biết chắc kết quả R1 không?
4. Những dữ liệu lâu dài nào có thể giúp reconcile R1?
5. Lỗi thiết kế của TTL=1 ngày là gì khi offline có thể kéo dài 14 ngày?
6. Nếu không có history/outcome nào đủ chứng minh, client nên đánh dấu ACKED, xóa R1 hay giữ NEEDS_RECONCILIATION?
7. Có thể gọi hệ thống này đạt guarantee “retry arbitrary time và always return ACK4” không?

### 15.10. Đáp án tự đối chiếu

| Ca | Kết luận đúng |
| --- | --- |
| **A — Attempt1** | Request chưa tới backend **theo fault injection**, server version3, ledger rỗng, commitCount0. |
| **A — Retry** | Cùng R1/P1/expected3; attempt2 commit version4, commitCountForR1=1, Room nhận và persist ACK4. |
| **A — Timeout** | Một IOException tự nó **không chứng minh** server chưa commit; chỉ test hook F01 cho biết. |
| **B — Attempt1** | Server đã v4, ledger R1 ACK4; Room còn PENDING vì response mất. |
| **B — Attempts2/3** | Server tra ledger R1 trước CAS check, replay **ACK4**, không update lần hai/ba. |
| **B — Kết quả** | **3 HTTP attempts, 1 successful commit, 1 ledger outcome, N01 serverVersion4**. |
| **B — Room** | ACK R1 cùng lastAckedServerVersion=4, lastAckedLocalSequence=7 trong transaction; nếu chưa persist thì end-to-end chưa PASS. |
| **B — Proof** | Version4 sau lần đầu chưa chứng minh retry; phải assert sau lần 2/3 và commitCount1. |
| **C — New ID** | `R1-retry-2` là operation khác, không có ledger recorded ACK cho key đó. |
| **C — CAS** | Với expected3 trên N01 hiện4, **conflict**, không commit version5; backend `version++` mù có thể tạo v5 sai. |
| **C — Sửa** | Worker đọc operationId R1/P1/expected3 từ Room, giữ nguyên qua mọi retry. |
| **D — Payload mismatch** | Same key R1/P2 khác fingerprint P1: reject; N01 vẫn v4/P1. |
| **D — Edit mới** | R2 là operation mới, chờ ACK/reconciliation R1 để chốt baseVersion4 rồi gửi P2 đúng thứ tự. |
| **D — Client UI** | ACK R1 đánh sequence7/serverVersion4; seq8 vẫn pending nên **không SYNCED** toàn note. |
| **E — Room PENDING** | Không chứng minh server chưa commit; client crash trước persist ACK. |
| **E — Recovery** | Retry **R1**, server replay ACK4; Room commit ACKED4/sequence7; restart sau commit không resend vô cớ. |
| **E — Process test** | Activity recreate không phải process kill; dùng file-backed/driver hai pha. |
| **F — Parallel R1** | Hai attempts R1 có thể cùng ACK4; successful commits for R1 **bằng 1**. |
| **F — R2** | Version5 hợp lệ nếu audit ghi **R1:3→4** và **R2:4→5**; R2 stale expected3 phải conflict. |
| **F — Scheduler** | Unique work giảm local duplication, **không thay** backend idempotency. |
| **G — Account** | Không gửi A bằng token B; R1 WAITING_AUTH cho A, resume đúng principal sau xác thực. |
| **G — Server** | AuthN/AuthZ trước ledger, unique scope `(authenticatedAccountId, operationId)`. |
| **G — Room/UI** | WHERE accountId+op/note ID, session switching reset UI; không lộ P1 ở B. |
| **H — TTL** | Khi ledger R1 đã mất, CAS expected3 ngăn version5 nhưng **không đủ chứng minh ACK R1**. |
| **H — Reconcile** | Durable operation history/operation-status có binding R1/P1, retention ≥ retry horizon, hoặc đưa vào NEEDS_RECONCILIATION. |
| **H — Verdict** | Không đánh ACKED/xóa R1 dựa vào currentVersion4; không hứa arbitrary-time replay khi TTL ngắn. |

### 15.11. Checklist nghiệm thu kỹ thuật cho N01/R1

1. **Fixture đúng:** N01 của acct-A đang serverVersion3, ledger R1 rỗng.
2. **Local edit bền:** Room lưu P1 localEditSequence7 cùng R1 trong transaction.
3. **R1 identity bất biến:** operationId, noteId, account, expectedVersion3, payload snapshot P1 cố định.
4. **Server authorize:** principal thuộc acct-A có quyền sửa N01, không tra ledger của account khác rồi rò nội dung.
5. **CAS đúng:** chỉ update N01 khi serverVersion đang bằng 3.
6. **Ledger nguyên tử:** ghi outcome R1→ACK4 trong cùng server DB transaction với N01→4.
7. **Lỗi F03 đúng điểm:** server commit thành công **rồi** proxy làm mất HTTP ACK.
8. **Client không tạo operation mới:** WorkManager retry chính R1.
9. **Replay response đúng:** R1 attempt2/3 trả ACK4 theo ledger, không chạy lại UPDATE.
10. **Server version đúng:** sau mọi retry **chỉ R1**, N01 serverVersion=4, không phải 5.
11. **Commit count đúng:** đúng một successful apply cho R1 và một recorded outcome.
12. **Payload không đổi:** P1 được giữ, cùng key với P2 bị reject.
13. **Xung đột tách riêng:** R2 khác ID, stale expected3 không tự ACK và không ghi đè.
14. **Auth lỗi có lối ra:** 401 → WAITING_AUTH, không retry mù hoặc dùng token B cho A.
15. **Response chưa tới không phải chưa commit:** UI giữ pending/uncertain cho tới ACK/reconcile.
16. **ACK check đủ trường:** account, noteId, R1, precondition, result version và payload/fingerprint.
17. **Room ACK atomic:** lastAckedServerVersion4, lastAckedLocalSequence7, R1 ACKED trong một transaction.
18. **Duplicate ACK local idempotent:** callback R1 thứ hai không làm CAS fail hoặc giảm serverVersion.
19. **Không mất draft mới:** nếu local sequence8 đang tồn tại, R1 ACK không overwrite P2.
20. **Compose trung thực:** SYNCED chỉ khi không còn edit chưa ACK; screen reader có label rõ.
21. **Khôi phục process:** R1 tồn tại sau close/reopen và system process death khi chưa ACK.
22. **Khôi phục backend:** ledger còn sau restart server, không chỉ process-local map.
23. **Ledger retention:** đủ retry horizon hoặc có durable operation reconciliation.
24. **Concurrency:** hai R1 đồng thời vẫn một commit, không phụ thuộc unique WorkManager work.
25. **Side effects khác:** search/push/notification cũng được dedup nếu contract yêu cầu.
26. **Privacy:** không log note body, token, dữ liệu thật vào test artifacts; dùng fixture giả.
27. **Báo cáo minh bạch:** phân biệt PASS backend, PASS Room, PASS UI và kết quả END-TO-END.
28. **Không gộp ca độc lập:** mỗi A–H reset về N01 version3 và ledger rỗng trước khi giải.

### 15.12. Tài liệu kỹ thuật tham khảo để triển khai thật

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): ViewModel, repository, UI state và data flow.
- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room): DAO, transaction, Flow và persistence.
- [Android Developers — Room database migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): giữ R1/outbox qua nâng cấp schema.
- [Android Developers — Persistent work with WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): constraints, retry/backoff và vòng đời Worker.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): điều khiển Worker và constraints trong test.
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing): kiểm chứng nhãn SYNCED/PENDING và semantics.
- [HTTP Semantics — Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa `If-Match`, precondition và status codes.
- [HTTP Semantics — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110): phân biệt HTTP request semantics với side effects ứng dụng.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): lock/transaction/race nếu backend dùng PostgreSQL.

**Kết luận:** để **gửi lại R1 sau khi mất phản hồi và xác minh N01 chỉ tăng từ phiên bản 3 lên 4**, không được dựa vào câu “WorkManager sẽ tự retry” hay “PUT vốn idempotent”. Android phải lưu **một R1 bất biến** trong Room; backend phải **authorize, kiểm precondition version3 và ghi ACK4 vào ledger trong cùng transaction** với lần tăng 3→4; khi response đã commit nhưng bị mất, lần gửi lại R1 phải **replay ACK4 mà không ghi N01 lần hai**. Room phải persist ACK bền trước khi Compose hiển thị SYNCED và vẫn giữ local edits mới hơn. Kết quả PASS của capstone là **serverVersion=4, exactly one committed apply for R1, recorded ACK4, Room R1=ACKED và không có bản nháp nào bị xóa**. Nếu bất kỳ tầng nào chưa được kiểm, hãy ghi rõ **INCONCLUSIVE** thay vì đoán rằng phiên bản không đổi nghĩa là mọi thứ đã an toàn.
