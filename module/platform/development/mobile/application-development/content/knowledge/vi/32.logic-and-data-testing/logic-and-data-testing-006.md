# Kiểm thử repository với nguồn cục bộ và nguồn từ xa

Một màn hình danh sách ghi chú có thể chạy hoàn hảo khi điện thoại luôn kết nối Internet, nhưng gặp lỗi sau vài thao tác thực tế: ứng dụng tải dữ liệu từ server rồi ghi đè bản nháp chưa đồng bộ; cache thuộc tài khoản A hiện ra sau khi B đăng nhập; API trả lỗi 503 làm danh sách đang có trong máy biến mất; hai lần refresh về ngược thứ tự khiến dữ liệu mới bị thay bằng dữ liệu cũ; hoặc người dùng thấy “Đã đồng bộ” dù server chưa xác nhận. Những lỗi này nằm ở **repository** — lớp phối hợp dữ liệu giữa nguồn cục bộ và nguồn từ xa — chứ không chỉ ở giao diện hoặc HTTP client.

Bài học **“Kiểm thử repository với nguồn cục bộ và nguồn từ xa”** thuộc chương **Kiểm thử logic và dữ liệu** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi bao gồm phát triển và kiểm thử ứng dụng Android/iOS native, vòng đời ứng dụng, lưu trữ ngoại tuyến, API, quyền truy cập và công việc nền; các nguyên tắc kiểm thử cũng áp dụng khi đánh giá cách triển khai đa nền tảng. Mục tiêu không phải “mock mọi thứ” mà là kiểm **hợp đồng dữ liệu**: khi nào UI được đọc cache, khi nào gọi remote, thay đổi nào được phép ghi xuống local, lỗi nào vẫn giữ dữ liệu, và điều kiện nào chứng minh dữ liệu đã đồng bộ.

> **Luật quan trọng:** có **một nguồn sự thật được định nghĩa rõ cho từng loại trạng thái**. Với dữ liệu hiển thị offline-first, local database thường là nguồn phát cho UI; remote là nguồn xác thực phiên bản server, không phải lời mời ghi đè mọi local edit. Với quyền server hoặc giao dịch thanh toán, máy chủ mới là nguồn quyết định cuối. Repository phải biểu diễn những ranh giới này bằng state và kiểm thử được chúng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **repository**, **local data source**, **remote data source**, domain model, DTO và UI state.
2. Định nghĩa chính sách **local-first**, **network-first**, **cache-first**, **stale-while-revalidate** và chọn theo dữ liệu/độ rủi ro.
3. Thiết kế repository với **local observable source**, remote refresh, metadata freshness, server revision/ETag và dirty state.
4. Viết các test **cache hit/miss**, không mạng, HTTP 401/403/404/409/429/503, timeout và response malformed.
5. Chống **remote overwrite local dirty edits**, stale responses, duplicate records và kết quả từ tài khoản khác.
6. Kiểm thử local transaction, upsert, rollback, outbox, retry/idempotency và crash windows.
7. Dùng fakes/spy/controlled clock có contract rõ, không biến test thành phụ thuộc Internet/OS.
8. Viết ví dụ Kotlin với coroutines/Flow, Android Room/Retrofit adapters và Swift với async/await, actor/AsyncStream hoặc repository observer có kiểm soát.
9. Phân biệt unit repository test, adapter contract test, database integration test và kiểm thử lifecycle trên thiết bị Android/iOS.
10. Xây ma trận kiểm thử và bài thực hành có dữ liệu đầu vào/đầu ra đủ để tái hiện lỗi.

## 2. Tình huống xuyên suốt: ghi chú bảo trì NOTE-108

Ứng dụng **Sổ tay bảo trì** cho kỹ thuật viên lưu ghi chú, sửa offline, đồng bộ lên API rồi xem từ nhiều điện thoại. Có hai tài khoản thử nghiệm `test-A` và `test-B`, một ghi chú `NOTE-108`. Mỗi record có owner scope, remote revision, local revision và trạng thái đồng bộ. Dữ liệu trong bài là **fixture giả định**, không phải dữ liệu production.

### 2.1. Bộ dữ liệu chính

| Trường | Giá trị | Ý nghĩa |
|---|---|---|
| Account đang đăng nhập | `test-A` | Scope của cache, API và các mutation |
| Account dùng kiểm tra chuyển phiên | `test-B` | Không được nhìn thấy dữ liệu A |
| Note ID | `NOTE-108` | Identity logic ổn định |
| Text ban đầu tại local | “Máy bơm hoạt động ổn định” | Bản đã đồng bộ |
| Server revision local biết | `7` | Mốc optimistic concurrency |
| Local revision | `3` | Mốc sửa dữ liệu trên thiết bị |
| Local state ban đầu | `CLEAN` | Không có chỉnh sửa chờ upload |
| Thời điểm refresh thành công trước đó | 09:00 UTC | Thời gian metadata, không đồng nghĩa file lock |
| Cache TTL chính sách ví dụ | 10 phút | Không phải rule từ Android/iOS |
| Kiểm cache 09:08 UTC | Tạm coi **fresh** | Chưa vượt TTL |
| Kiểm cache 09:11 UTC | **Stale** | Được phép refresh tùy policy |
| Server khi refresh | Revision `8`, text “Đã kiểm tra van trước ca” | Bản mới hơn trên remote |

**Tách các nhánh độc lập:** trong nhánh *CLEAN*, local không có sửa đổi chờ và remote revision 8 có thể được áp sau kiểm chứng. Trong nhánh *DIRTY*, trước lúc refresh, A sửa local thành “Có tiếng ồn bất thường” ở local revision 4; cùng remote revision 8 **không được âm thầm ghi đè**. Hai nhánh này là các fixture riêng, không đồng thời xảy ra ở cùng một dòng lịch sử.

### 2.2. Các bất biến cần bảo vệ

1. Local record thuộc `test-A` không được xuất hiện trong query của `test-B`.
2. Lúc offline, UI vẫn đọc được dữ liệu đã lưu và nhận biết nó **có thể cũ**.
3. Nếu refresh trả 503, local dữ liệu **không biến mất**; repository báo lỗi refresh mà vẫn giữ cached content.
4. Server revision 8 chỉ được thay revision 7 khi owner/ID hợp lệ, response mới và bản local không có dirty change xung đột.
5. Một local edit được ghi bền trước khi báo “Đã lưu trên thiết bị”, có outbox/dirty state để phục hồi.
6. Một upload chỉ được đánh dấu `SYNCED` sau server ACK hợp lệ **và local transaction commit**.
7. Cùng một operation ID gửi lại không tạo hai server effects.
8. Response bắt đầu trong phiên A đến sau khi B đăng nhập không được commit vào local UI/cache của B.

### 2.3. Điều ta muốn quan sát trong test

```text
09:00 local NOTE-108 revision 7, CLEAN, lastFetched=09:00
09:08 observe list -> emit cached note (fresh)
09:11 observe list -> emit cached note (stale)
09:11 remote fetch returns revision 8
     |-- CLEAN branch -> local transaction applies server r8
     |-- DIRTY branch -> preserve local edit; mark CONFLICT

When remote HTTP 503:
     keep local note, mark refresh error, do not mark SYNCED.
```

## 3. Repository thực sự làm những gì?

### 3.1. Ba lớp dữ liệu không đồng nhất

| Lớp | Dữ liệu điển hình | Quyền quyết định |
|---|---|---|
| **Local data source** | Room/SQLite/Core Data/SwiftData records, draft, outbox, refresh metadata | Lưu bền và stream trạng thái local |
| **Remote data source** | HTTP API, JSON DTO, ETag, server revision, pagination | Bằng chứng trạng thái server hoặc mutation ACK |
| **Repository** | Policy chọn nguồn, merge/validation, transaction, owner/session, refresh state | Cung cấp domain state nhất quán cho use case/UI |

Repository **không nên** nhúng trực tiếp SQL/HTTP JSON trong domain policy. Ngược lại, remote adapter không tự quyết định “xóa local nếu API 404”; quyết định đó còn tùy dữ liệu, owner, tombstone, quyền và sản phẩm.

### 3.2. Cách hiểu “single source of truth”

Trong ứng dụng offline-first, câu “local DB là source of truth” thường nghĩa: **UI quan sát local DB** và repository đưa kết quả remote đã kiểm chứng về DB, thay vì UI nghe hai streams bất đồng bộ rồi tự gộp. Không có nghĩa local luôn đáng tin hơn server: local dữ liệu có thể stale, chưa xác minh, hoặc đang dirty.

Với trạng thái **quyền truy cập server**, **giá thanh toán**, **số dư chịu quản lý phía máy chủ**, UI có thể dùng local snapshot để hiển thị nhưng không được dùng nó làm authorization cuối cùng. Chọn nguồn sự thật phải cụ thể theo mỗi loại dữ liệu.

### 3.3. Những API đáng có ở repository

```text
observeNotes(owner) -> stream of local domain notes
refreshNotes(owner, force) -> typed refresh outcome
saveDraft(owner, noteId, edit) -> locally persisted revision
syncPending(owner) -> per-operation sync outcome
deleteNote(owner, noteId) -> tombstone/outbox as policy
getSyncState(owner, noteId) -> CLEAN/DIRTY/UPLOADING/CONFLICT/...
```

Một lựa chọn khác có thể gộp `observeNotes` và `refresh` thành một stream data state, nhưng cần định nghĩa rõ trách nhiệm side effects. **Đừng để mỗi lần Compose/SwiftUI re-render tự gọi network vô điều kiện**; làm vậy gây duplicate refresh và những race khó kiểm.

### 3.4. Chính sách đọc dữ liệu

| Policy | Đọc lần đầu | Khi mạng lỗi | Dùng cho |
|---|---|---|---|
| **Local-only** | Chỉ DB local | Vẫn dữ liệu local | Draft chưa publish, dữ liệu thuần offline |
| **Remote-only** | Cần response server | Có thể báo không khả dụng | Quyết định nhạy cảm phải có authority mới |
| **Network-first** | Thử server trước, fallback cache theo policy | Cache có stale flag | Dữ liệu cần tương đối mới nhưng không nguy hiểm khi stale |
| **Cache-first** | Trả cache fresh, refresh nếu stale | Giữ cache có nhãn | Danh sách/thông tin tham khảo |
| **Stale-while-revalidate** | Emit cache ngay, refresh nền và emit lại | Giữ cache + refresh error | UI offline-first |

Không có policy đúng cho mọi feature: danh sách ghi chú và entitlement dùng chính sách khác; khoản chi/thu giao dịch khác thông báo tin tức. Trong test, phải viết rõ **được phép phát cache khi lỗi hay không**, thời gian fresh/stale và hành vi nếu không có cache.

## 4. Data flow cần test như một state machine

```mermaid
flowchart TD
    UI["UI observe(account A)"] --> DB["Local DB stream, account scoped"]
    DB --> VIEW["Cached domain state + sync/freshness metadata"]
    UI --> REF["Repository refresh if policy allows"]
    REF --> API["Remote API with auth + conditional headers"]
    API --> CHK{"Response valid and owner/session current?"}
    CHK -->|"No"| IGNORE["Drop/retry; never cross-account write"]
    CHK -->|"Yes"| MERGE{"Local dirty or newer?"}
    MERGE -->|"No, remote newer"| TX["Transaction upsert remote revision"]
    MERGE -->|"Dirty conflict"| HOLD["Preserve edit, mark CONFLICT"]
    TX --> DB
    HOLD --> DB
    UI --> EDIT["Edit note offline"]
    EDIT --> SAVE["Transaction local edit + outbox operation"]
    SAVE --> DB
    SAVE --> WORK["Background sync orchestration"]
    WORK --> API
```

### 4.1. Một kết quả repository có thể mang dữ liệu và lỗi đồng thời

Nếu local cache chứa 12 ghi chú nhưng refresh lỗi 503, trạng thái đúng có thể là:

```text
NotesViewState {
  notes: 12 cached items,
  isRefreshing: false,
  freshness: STALE,
  refreshError: TEMPORARY_REMOTE_ERROR
}
```

**Đừng biểu diễn mọi trạng thái bằng `Result<List<Note>>` chỉ có success hoặc failure** nếu UI cần tiếp tục hiển thị cache khi lỗi. Có thể tách stream `Flow<List<Note>>` và refresh status, hoặc dùng state object nhất quán. Hợp đồng nên rõ cách UI hiển thị lỗi mà không xóa dữ liệu.

### 4.2. Ba loại thời điểm không giống nhau

- `lastFetchedAt`: lần cuối server response được xác minh/áp thành công.
- `lastAttemptAt`: lần thử refresh gần nhất, có thể thất bại.
- `updatedAt`: thời điểm dữ liệu hoặc mutation thay đổi; có thể do client/server.

Nếu 09:11 request 503 nhưng ghi `lastFetchedAt=09:11`, cache cũ có thể **bị xem nhầm là fresh** và không refresh lại. Test bắt buộc phát hiện lỗi này.

### 4.3. Dữ liệu được đọc không đồng nghĩa dữ liệu đã đồng bộ

Một note ở UI có thể là:

| Sync state | Ý nghĩa | Điều UI được phép nói |
|---|---|---|
| `CLEAN` | Server revision đã được xác nhận, không có local change chờ | “Đã đồng bộ” theo dữ liệu mới nhất biết |
| `DIRTY` | Local edit bền, chưa có server ACK | “Đã lưu trên thiết bị” |
| `UPLOADING` | Outbox đang được worker claim/gửi | “Đang đồng bộ” |
| `RETRY_DUE` | Lỗi tạm và có lịch thử lại | “Chưa đồng bộ; sẽ thử lại” |
| `CONFLICT` | Local/remote cùng thay đổi cần giải quyết | “Có thay đổi khác cần đối chiếu” |
| `AUTH_REQUIRED` | Không đủ auth để gửi | “Đăng nhập lại để tiếp tục” |
| `DELETED_PENDING` | Có tombstone local chờ xác nhận remote | “Đang chờ xóa đồng bộ” |

Không cho UI tự suy `CLEAN` chỉ vì API trả HTTP 200; còn phải xác thực receipt và commit DB, giữ nguyên local edit mới xảy ra trong khi request đang bay.

## 5. Kiểm thử đọc cache và freshness trước khi có mạng

### 5.1. Quy tắc TTL của ví dụ

Giả sử chính sách cho danh sách ghi chú là TTL 10 phút, chỉ tính fresh nếu:

\[
0 \leq t_{\mathrm{now}}-t_{\mathrm{lastSuccess}} < 10\text{ phút}.
\]

Nếu `lastSuccess=09:00`:

- **09:08**: tuổi cache là 8 phút, vẫn fresh.
- **09:10:00**: tuổi đúng 10 phút, stale vì ranh giới **không bao gồm** 10 phút.
- **09:11**: tuổi 11 phút, stale.
- Nếu đồng hồ thiết bị bị chỉnh về **08:55**, hiệu số âm không thể tự chứng minh dữ liệu “mới hơn tương lai”; cần time-trust policy/refresh khi có mạng.

Đây là **TTL nghiệp vụ minh họa**, không phải quy định OS. Có thể dùng server-provided cache headers, ETag, nextRefreshAt hoặc app policy thay một TTL tĩnh. Đừng dùng cùng TTL cho danh sách tin tức và quyền thanh toán.

### 5.2. Cache hit không có nghĩa không bao giờ refresh

Ở 09:08, policy cache-first có thể không yêu cầu remote; nhưng user chọn **Pull to refresh** thì được phép force refresh, hoặc app có background invalidation/hint hợp lệ. Test cần phân biệt:

```text
observe() -> emits current local notes, no remote request by itself
refresh(force=false) at 09:08 -> SkippedFresh
refresh(force=true) at 09:08 -> executes remote request
refresh(force=false) at 09:11 -> executes remote request
```

Đừng giả việc `observeNotes()` luôn phải call network; nếu UI subscribe lại sau rotation/recomposition, test phải kiểm không nhân request.

### 5.3. Khi không có cache

| Local cache | Remote | Repository outcome |
|---|---|---|
| Rỗng lần đầu | 200 + notes | Ghi DB, emit notes |
| Rỗng lần đầu | 503 | Empty + error/retry, không giả có dữ liệu |
| 12 records | 503 | Giữ 12 records + stale/error |
| 12 records | 304 Not Modified hợp lệ | Giữ 12 records; cập nhật validated freshness metadata theo policy |
| 12 records | 200 + empty list hoàn chỉnh | Chỉ xóa/sửa dữ liệu theo contract snapshot/tombstones, không mặc định mọi local draft biến mất |
| 12 records | Malformed JSON | Không commit một nửa data; freshness không nhảy lên |

Phân biệt **chưa load** với **đã load và danh sách thực sự rỗng**. API trả `[]` có thể là trang đầu trống, filter trống hoặc snapshot complete, không đủ để tuyên bố mọi local records nên bị xóa.

### 5.4. 304 và ETag

Nếu server có ETag:

```http
GET /v1/notes HTTP/1.1
If-None-Match: "notes-a-7"
Authorization: Bearer REDACTED
```

Response `304 Not Modified` thường không mang full body; repository **không nên cố parse response thành list rỗng** rồi xóa local. Một 304 hợp lệ cần có cache base tương ứng, owner/query/locale/filter/pagination scope đúng. Nếu client không có local snapshot hoặc ETag thuộc B, phải fetch đầy đủ hoặc báo inconsistent cache, không giữ 304 rồi cho rằng có dữ liệu.

### 5.5. Freshness sau refresh thất bại

Một test cụ thể:

```text
Given:
  cache includes NOTE-108 r7
  lastSuccess=09:00, lastAttempt=09:00
When:
  now=09:11, refresh returns HTTP 503
Then:
  cached note remains
  lastSuccess remains 09:00
  lastAttempt becomes 09:11
  error=RETRYABLE
  no remote overwrite, no SYNCED flag
```

Ở lần retry sau, cache vẫn stale vì **lastSuccess không đổi**. Một implementation chỉ cập nhật một field `lastUpdatedAt` chung rất dễ đánh dấu sai.

## 6. Merge rule: không ghi đè thay đổi đang chờ

### 6.1. Ba nhánh server/local revision

| Local state | Remote revision | Hành động |
|---|---:|---|
| CLEAN r7 | r8 | Áp remote r8 sau validation và DB transaction |
| CLEAN r8 | r7 (response muộn) | Không hạ về r7 |
| DIRTY dựa trên server r7 | r8 | Đánh dấu CONFLICT/đối chiếu, không mất local edit |
| DIRTY dựa trên r7 | r7 | Giữ dirty; có thể upload với precondition |
| CLEAN r8 | r8 | Có thể cập nhật freshness, không tạo giả “dữ liệu thay đổi” |
| CONFLICT | r9 | Bảo toàn local edit và metadata remote mới; resolver quyết định |

Server revision phải được hiểu theo **phạm vi note/entity** và contract backend. Không dùng local revision 4 so số học trực tiếp với server revision 8; hai bộ đếm thuộc hai hệ thống khác nhau.

### 6.2. Vì sao `updatedAt` không phải unique conflict detector

Đồng hồ client có thể sai, timezone khác, thiết bị offline 3 ngày hoặc request đến ngược thứ tự. Một field `updatedAt` đơn lẻ không đảm bảo thứ tự write giữa server và các thiết bị. Tốt hơn là server revision, ETag hoặc vector/version semantics do backend thiết kế, cùng precondition:

```http
PUT /v1/notes/NOTE-108 HTTP/1.1
If-Match: "rev-7"
Idempotency-Key: op-108
Authorization: Bearer REDACTED
Content-Type: application/json

{"text":"Có tiếng ồn bất thường"}
```

Nếu remote đã r8, server có thể trả `409 Conflict` hoặc `412 Precondition Failed` tùy API contract. Repository không retry mãi cùng payload như thể lỗi mạng; phải đưa conflict vào state/resolution flow. Một conflict có thể được merge tự động nếu các trường không đè nhau và sản phẩm định nghĩa rule rõ; với dữ liệu quan trọng, cần user confirmation.

### 6.3. Remote 404 không đồng nghĩa delete local không hỏi

Một 404 có thể là:

- Note đã bị xóa trên server, có tombstone.
- User không còn quyền, server che thông tin bằng 404.
- Client đang gửi sai tenant/ID.
- Record mới tạo offline chưa từng được tạo ở server.
- Endpoint path/version sai.

Nếu local note đang DIRTY hoặc có outbox chưa hoàn tất, repository **không nên xóa bản nháp** chỉ vì GET trả 404. Định nghĩa rule theo server tombstone/owner/auth và chính sách lưu dữ liệu; đưa vào state như `REMOTE_DELETED_CONFLICT` nếu cần.

### 6.4. Delete và tombstone

Nếu A xóa NOTE-108 offline:

```text
Local note state = DELETED_PENDING
Outbox operation op-delete-108, owner=test-A
UI filters note from active list, but durable tombstone remains
Later backend verifies delete or reports conflict
Only then compaction/cleanup under retention policy
```

Nếu repository chỉ chạy `DELETE FROM notes` ngay lập tức, crash hoặc retry có thể làm mất khả năng gửi remote delete. Test phải hỏi **xóa có cần đồng bộ không, và tombstone sống bao lâu?**. Server pagination refresh cũng không được tự resurrect record đã có local tombstone chưa ACK.

### 6.5. Pagination không phải full snapshot

Giả sử API trả 20 notes/trang. Client có 100 notes đã cache, page 1 fetch chỉ gồm 20. **Không được xóa 80 notes còn lại** nếu response không có cờ snapshot complete/đang ở trang khác. Test cần:

- Upsert trang theo owner/query/filter.
- Dedupe cùng note xuất hiện ở hai trang hoặc sau refresh.
- Cursor/page boundary và snapshot consistency khi server có insert/delete giữa trang.
- “List rỗng” ở một trang **không** đồng nghĩa xóa toàn dataset.
- Cache pagination metadata phải partition theo account và query key.

### 6.6. Một reducer merge đúng trách nhiệm

```text
merge(local, remote):
  require remote.owner == requested account (or server-authenticated scope)
  require remote.id matches entity key
  reject invalid/malformed revisions

  if local absent:
      insert remote as CLEAN unless tombstone/outbox conflicts
  else if local has pending edit/delete:
      if remote revision differs from base revision:
          preserve local edit and record conflict(remote)
      else:
          keep dirty for upload; update safe metadata only
  else if remote.revision > local.serverRevision:
      apply remote record in transaction
  else:
      do not regress data
```

Trong hệ thống thực, còn cần phân biệt **same revision, different content** (vi phạm contract/corruption), server echo cho local operation, deleted tombstones và trường conflict có thể auto-merge. Các nhánh đó cần test với fixture cụ thể.

## 7. Phân biệt source adapter tests và repository tests

| Loại test | Thay thế bằng fake? | Kiểm điều gì? | Không chứng minh |
|---|---|---|---|
| **Repository unit** | Fake local/remote/clock/auth | Chính sách nguồn, merge, retry, owner, kết quả | SQL/JSON/HTTP thực |
| **Remote adapter contract** | Mock HTTP server/URLProtocol | Path, auth, ETag, JSON, 304/409/503 mapping | Backend production state |
| **Local adapter integration** | Room/SQLite/Core Data/SwiftData test store | Transaction, migrations, index, Flow/notifications | OS background scheduler |
| **Repository + real DB + fake API** | Room/SQLite thật, fake remote | Merge upsert, rollback, emitted stream | Server authorization/idempotency |
| **Backend integration** | Test server + database | If-Match, idempotency, owner scope | Device lifecycle |
| **Device/UI E2E** | Dùng emulator/simulator/device, test backend | Process death, UI cache state, offline behavior | Tất cả thiết bị/OS tương lai |

**Một fake LocalDataSource không thể chứng minh Room DAO transaction đã đúng.** Ngược lại, adapter SQLite thật PASS không chứng minh repository không xóa dirty edit nếu merge code chưa được test. Hai tầng bổ sung cho nhau; không thay thế nhau.

## 8. Kotlin: domain models và merge policy có thể kiểm thử

### 8.1. Mô hình tách server và local revisions

```kotlin
enum class LocalSyncStatus {
    CLEAN, DIRTY, RETRY_DUE, CONFLICT, DELETED_PENDING
}

data class CachedNote(
    val owner: String,
    val id: String,
    val text: String,
    val serverRevision: Long,
    val localRevision: Long,
    val syncStatus: LocalSyncStatus
)

data class RemoteNote(
    val owner: String,
    val id: String,
    val text: String,
    val serverRevision: Long
)

sealed interface MergeDecision {
    data class Apply(val note: CachedNote) : MergeDecision
    data class Keep(val reason: String) : MergeDecision
    data class Conflict(val remote: RemoteNote) : MergeDecision
    data class Reject(val reason: String) : MergeDecision
}
```

Lưu ý `serverRevision` và `localRevision` không cùng hệ đếm. Server revision là dữ liệu từ API đã xác minh; local revision phục vụ chống race khi user sửa giữa lúc refresh và commit. Hệ thống có thể dùng ETag/string version thay Long.

### 8.2. Pure merge policy

```kotlin
fun decideMerge(
    expectedOwner: String,
    local: CachedNote?,
    remote: RemoteNote
): MergeDecision {
    if (remote.owner != expectedOwner ||
        remote.id.isBlank() ||
        remote.serverRevision < 0L
    ) {
        return MergeDecision.Reject("INVALID_REMOTE_SCOPE_OR_VERSION")
    }
    if (local == null) {
        return MergeDecision.Apply(
            CachedNote(
                owner = expectedOwner,
                id = remote.id,
                text = remote.text,
                serverRevision = remote.serverRevision,
                localRevision = 0L,
                syncStatus = LocalSyncStatus.CLEAN
            )
        )
    }
    if (local.owner != expectedOwner || local.id != remote.id) {
        return MergeDecision.Reject("LOCAL_IDENTITY_MISMATCH")
    }

    val dirty = local.syncStatus != LocalSyncStatus.CLEAN
    if (dirty && remote.serverRevision != local.serverRevision) {
        return MergeDecision.Conflict(remote)
    }
    if (dirty) {
        return MergeDecision.Keep("PENDING_LOCAL_MUTATION")
    }
    if (remote.serverRevision < local.serverRevision) {
        return MergeDecision.Keep("OLDER_REMOTE_VERSION")
    }
    if (remote.serverRevision == local.serverRevision) {
        return if (remote.text == local.text) {
            MergeDecision.Keep("UNCHANGED")
        } else {
            MergeDecision.Reject("SAME_REVISION_DIFFERENT_DATA")
        }
    }
    return MergeDecision.Apply(
        local.copy(
            text = remote.text,
            serverRevision = remote.serverRevision,
            syncStatus = LocalSyncStatus.CLEAN
        )
    )
}
```

**Ý nghĩa code:** nhánh `DIRTY r7 + remote r8` trở thành Conflict chứ không áp ghi đè. `CLEAN r8 + remote r7` giữ local. Cùng revision nhưng khác text được đánh dấu dữ liệu đáng ngờ; một sản phẩm cho phép server canonicalization có thể định nghĩa khác, nhưng phải có hợp đồng và test rõ. Không nên dùng trực tiếp hàm này để merge một response **chưa validate chữ ký/auth/cấu trúc**.

Một tình huống chưa bao phủ: local tombstone, server deleted, partial fields, CRDT/merge từng field, server revision jump/rebase. Các loại dữ liệu đó cần reducer riêng thay vì ép hàm minh họa thành thuật toán đồng bộ đa thiết bị tổng quát.

### 8.3. Unit tests Kotlin cho merge

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteMergePolicyTest {
    private val local = CachedNote(
        owner = "test-A",
        id = "NOTE-108",
        text = "Máy bơm hoạt động ổn định",
        serverRevision = 7,
        localRevision = 3,
        syncStatus = LocalSyncStatus.CLEAN
    )

    private val remote8 = RemoteNote(
        owner = "test-A",
        id = "NOTE-108",
        text = "Đã kiểm tra van trước ca",
        serverRevision = 8
    )

    @Test
    fun cleanNoteCanAcceptNewerServerRevision() {
        val result = decideMerge("test-A", local, remote8)
        assertTrue(result is MergeDecision.Apply)
        val updated = (result as MergeDecision.Apply).note
        assertEquals(8, updated.serverRevision)
        assertEquals(remote8.text, updated.text)
        assertEquals(LocalSyncStatus.CLEAN, updated.syncStatus)
    }

    @Test
    fun dirtyEditMustSurviveRemoteUpdate() {
        val dirty = local.copy(
            text = "Có tiếng ồn bất thường",
            localRevision = 4,
            syncStatus = LocalSyncStatus.DIRTY
        )
        val result = decideMerge("test-A", dirty, remote8)
        assertTrue(result is MergeDecision.Conflict)
        assertEquals(dirty.text, "Có tiếng ồn bất thường")
    }

    @Test
    fun olderResponseCannotRegressVersion() {
        val local8 = local.copy(
            serverRevision = 8, text = remote8.text
        )
        val result = decideMerge(
            "test-A",
            local8,
            remote8.copy(serverRevision = 7)
        )
        assertEquals(
            MergeDecision.Keep("OLDER_REMOTE_VERSION"),
            result
        )
    }

    @Test
    fun wrongOwnerRejected() {
        val result = decideMerge(
            "test-A",
            local,
            remote8.copy(owner = "test-B")
        )
        assertEquals(
            MergeDecision.Reject("INVALID_REMOTE_SCOPE_OR_VERSION"),
            result
        )
    }

    @Test
    fun sameRevisionDifferentContentIsNotSilentlyApplied() {
        val result = decideMerge(
            "test-A",
            local,
            remote8.copy(serverRevision = 7)
        )
        assertEquals(
            MergeDecision.Reject("SAME_REVISION_DIFFERENT_DATA"),
            result
        )
    }
}
```

**Đây là unit tests minh họa chưa thực thi.** Chúng kiểm rule thuần, không chứng minh transaction SQLite, delivery của Flow hoặc auth backend. Một suite production nên dùng table-driven/parameterized cases cho mọi trạng thái, bao gồm `DELETED_PENDING` và conflict resolution.

### 8.4. Vì sao `localRevision` phải được kiểm trong DB transaction?

Giả sử repository fetch local CLEAN localRevision 3 rồi chờ HTTP 300 ms. Trong lúc đó user sửa note, local trở thành DIRTY localRevision 4. Nếu repository merge dựa trên **snapshot r3 cũ** rồi ghi remote r8, nó xóa mất edit mới.

```text
T0 read local r7, localRevision=3 CLEAN
T1 launch remote fetch
T2 user edits -> localRevision=4 DIRTY, committed
T3 remote response r8 arrives
T4 unsafe code uses cached T0 object -> overwrite local DIRTY
```

**Cách đúng:** Local data source phải **đọc lại row và quyết định merge bên trong cùng transaction/CAS** ở T4, hoặc dùng precondition `WHERE local_revision = 3 AND status = CLEAN`. Nếu row changed, retry merge với current value hoặc trả Conflict. Pure merge policy là cần thiết nhưng **chưa đủ** nếu database commit không atomic.

## 9. Kotlin: cổng local, remote và đồng hồ

### 9.1. Định nghĩa hợp đồng thay vì SDK cụ thể

```kotlin
import kotlinx.coroutines.flow.Flow

data class RefreshMeta(
    val lastSuccessEpochMillis: Long?,
    val lastAttemptEpochMillis: Long?,
    val etag: String?
)

data class RemotePage(
    val notes: List<RemoteNote>,
    val etag: String?,
    val completeSnapshot: Boolean
)

sealed interface FetchNotesResult {
    data class Changed(val page: RemotePage) : FetchNotesResult
    data object NotModified : FetchNotesResult
    data class TemporaryError(val reason: String) : FetchNotesResult
    data object AuthRequired : FetchNotesResult
    data class Rejected(val reason: String) : FetchNotesResult
}

interface RemoteNotesSource {
    suspend fun fetchNotes(
        owner: String,
        etag: String?
    ): FetchNotesResult
}

data class ApplySummary(
    val applied: Int,
    val conflicts: Int,
    val rejected: Int
)

interface LocalNotesSource {
    fun observe(owner: String): Flow<List<CachedNote>>

    suspend fun metadata(owner: String): RefreshMeta

    suspend fun recordRefreshAttempt(
        owner: String,
        atMillis: Long
    )

    // Must atomically recheck current rows and session fence.
    suspend fun applyRemotePageAtomically(
        owner: String,
        expectedSessionGeneration: Long,
        page: RemotePage,
        fetchedAtMillis: Long
    ): ApplySummary?

    suspend fun recordNotModifiedAtomically(
        owner: String,
        expectedSessionGeneration: Long,
        validatedAtMillis: Long
    ): Boolean
}

interface WallClock {
    fun nowMillis(): Long
}

data class SessionSnapshot(
    val owner: String,
    val generation: Long
)

interface SessionState {
    fun current(): SessionSnapshot?
    fun stillCurrent(snapshot: SessionSnapshot): Boolean
}
```

Điểm đặc biệt: hàm `applyRemotePageAtomically` nhận `expectedSessionGeneration` và trả `null` nếu session không còn hợp lệ tại commit. Một local adapter production cần triển khai việc **recheck generation/owner tại boundary commit**, không chỉ kiểm ở repository trước một `suspend` khác. Cách cụ thể là giao dịch DB có session fence/token hoặc một scoped repository actor/serialized dispatcher kết hợp kiểm lại, theo cách auth state được đồng bộ.

### 9.2. Kết quả refresh có kiểu riêng

```kotlin
sealed interface RefreshOutcome {
    data object SkippedFresh : RefreshOutcome
    data class Applied(val summary: ApplySummary) : RefreshOutcome
    data object ValidatedNotModified : RefreshOutcome
    data class RetryableError(val reason: String) : RefreshOutcome
    data object RequiresLogin : RefreshOutcome
    data object DiscardedStaleSession : RefreshOutcome
    data class Rejected(val reason: String) : RefreshOutcome
}
```

**Không biến lỗi mạng thành một danh sách rỗng**, vì UI có thể tiếp tục đọc cache. Kết quả refresh và stream local state nên được hiển thị cùng nhau ở UI layer, nhưng không nên tự tạo fake remote data khi lỗi.

### 9.3. Kotlin repository refresh

```kotlin
class NotesRepository(
    private val local: LocalNotesSource,
    private val remote: RemoteNotesSource,
    private val session: SessionState,
    private val clock: WallClock,
    private val freshMillis: Long = 10 * 60 * 1000L
) {
    init {
        require(freshMillis > 0)
    }

    fun observe(owner: String): Flow<List<CachedNote>> =
        local.observe(owner)

    suspend fun refresh(force: Boolean = false): RefreshOutcome {
        val current = session.current()
            ?: return RefreshOutcome.RequiresLogin
        val meta = local.metadata(current.owner)
        val now = clock.nowMillis()
        val age = meta.lastSuccessEpochMillis?.let { now - it }

        if (!force && age != null &&
            age >= 0L && age < freshMillis
        ) {
            return RefreshOutcome.SkippedFresh
        }

        local.recordRefreshAttempt(current.owner, now)
        val result = remote.fetchNotes(current.owner, meta.etag)

        if (!session.stillCurrent(current)) {
            return RefreshOutcome.DiscardedStaleSession
        }

        return when (result) {
            is FetchNotesResult.Changed -> {
                val summary = local.applyRemotePageAtomically(
                    current.owner, current.generation,
                    result.page, clock.nowMillis()
                ) ?: return RefreshOutcome.DiscardedStaleSession
                RefreshOutcome.Applied(summary)
            }

            FetchNotesResult.NotModified -> {
                val committed = local.recordNotModifiedAtomically(
                    current.owner, current.generation,
                    clock.nowMillis()
                )
                if (committed) RefreshOutcome.ValidatedNotModified
                else RefreshOutcome.DiscardedStaleSession
            }

            is FetchNotesResult.TemporaryError ->
                RefreshOutcome.RetryableError(result.reason)
            FetchNotesResult.AuthRequired ->
                RefreshOutcome.RequiresLogin
            is FetchNotesResult.Rejected ->
                RefreshOutcome.Rejected(result.reason)
        }
    }
}
```

**Giới hạn rõ của ví dụ:** `observe(owner)` chỉ nên được gọi cho owner đã xác thực ở tầng app; tránh đưa owner client tùy chọn vào server API. Đoạn refresh chưa thêm mutex/coalescing cho các requests đồng thời, pagination cursor, per-query ETag, Retry-After, network exceptions hoặc race store generation trong adapter giả. Các vấn đề đó là phần kiểm thử mở rộng. Tính `age=now-lastSuccess` dùng wall clock cho tiện minh họa: trong production cần xử lý clock jump và có thể dùng server time/monotonic session metadata.

Quan trọng: **`applyRemotePageAtomically` không được tự xóa notes chỉ vì `completeSnapshot=false`**, và khi `completeSnapshot=true` vẫn phải xét local DIRTY/deleted pending/owner/query scope. Với `NotModified`, local adapter phải có cache baseline hợp lệ mới được cập nhật freshness.

## 10. Kotlin: viết fake local/remote/clock cho repository

### 10.1. Fake remote phải phát lỗi khi hết script

```kotlin
class ScriptedRemoteNotes(
    outcomes: List<FetchNotesResult>
) : RemoteNotesSource {
    private val replies = ArrayDeque(outcomes)
    val calls = mutableListOf<Pair<String, String?>>()

    override suspend fun fetchNotes(
        owner: String,
        etag: String?
    ): FetchNotesResult {
        calls += owner to etag
        check(replies.isNotEmpty()) {
            "Unexpected remote request: fake has no reply"
        }
        return replies.removeFirst()
    }
}

class MutableWallClock(
    var millis: Long
) : WallClock {
    override fun nowMillis(): Long = millis
}

class MutableSessionState(
    initial: SessionSnapshot?
) : SessionState {
    var active: SessionSnapshot? = initial

    override fun current(): SessionSnapshot? = active
    override fun stillCurrent(snapshot: SessionSnapshot): Boolean =
        active == snapshot
}
```

**Lưu ý:** `calls`/`ArrayDeque` ở fake này không thread-safe; chỉ dùng test repository tuần tự. Nếu kiểm hai requests concurrently, fake cần mutex/actor, controlled gates hoặc queue có lock để test không phát sinh data race từ chính công cụ kiểm thử.

### 10.2. Fake local có state/metadata rõ

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map

class InMemoryNotesSource(
    initialNotes: List<CachedNote>,
    initialMeta: RefreshMeta,
    private val sessions: SessionState
) : LocalNotesSource {
    private val rows = MutableStateFlow(initialNotes)
    var meta: RefreshMeta = initialMeta
        private set

    override fun observe(owner: String): Flow<List<CachedNote>> =
        rows.map { list -> list.filter { it.owner == owner } }

    override suspend fun metadata(owner: String): RefreshMeta = meta

    override suspend fun recordRefreshAttempt(
        owner: String,
        atMillis: Long
    ) {
        meta = meta.copy(lastAttemptEpochMillis = atMillis)
    }

    override suspend fun applyRemotePageAtomically(
        owner: String,
        expectedSessionGeneration: Long,
        page: RemotePage,
        fetchedAtMillis: Long
    ): ApplySummary? {
        if (sessions.current() !=
            SessionSnapshot(owner, expectedSessionGeneration)
        ) return null

        var applied = 0
        var conflicts = 0
        var rejected = 0
        var updated = rows.value

        for (remote in page.notes) {
            val existing = updated.firstOrNull {
                it.owner == owner && it.id == remote.id
            }
            when (val decision = decideMerge(owner, existing, remote)) {
                is MergeDecision.Apply -> {
                    updated = updated.filterNot {
                        it.owner == owner && it.id == remote.id
                    } + decision.note
                    applied++
                }

                is MergeDecision.Conflict -> {
                    // Preserve local edit; real DB stores conflict evidence.
                    updated = updated.map {
                        if (it.owner == owner && it.id == remote.id)
                            it.copy(syncStatus = LocalSyncStatus.CONFLICT)
                        else it
                    }
                    conflicts++
                }

                is MergeDecision.Keep -> Unit
                is MergeDecision.Reject -> rejected++
            }
        }

        // Simplified fake: no pagination deletions or real SQL rollback.
        rows.value = updated
        meta = meta.copy(
            lastSuccessEpochMillis = fetchedAtMillis,
            etag = page.etag
        )
        return ApplySummary(applied, conflicts, rejected)
    }

    override suspend fun recordNotModifiedAtomically(
        owner: String,
        expectedSessionGeneration: Long,
        validatedAtMillis: Long
    ): Boolean {
        if (sessions.current() !=
            SessionSnapshot(owner, expectedSessionGeneration)
        ) return false
        meta = meta.copy(lastSuccessEpochMillis = validatedAtMillis)
        return true
    }
}
```

**Giới hạn của fake này rất quan trọng:**

- `rows.value` và `meta` **không được ghi trong một SQL transaction thật**; test crash/concurrency cần adapter DB riêng.
- Metadata ở đây là **một object** cho một owner và một query giả định. Production phải partition meta theo owner + query/filter/pagination.
- Fake không tự validate toàn bộ remote page trước commit: trong production nên **từ chối response sai scope/schema và rollback toàn page**, không đánh lastSuccess mới nếu dữ liệu vi phạm contract.
- Fake không lưu remote conflict candidate để user chọn merge; production cần persisted conflict record.
- Fake không xóa missing records ở full snapshot. Việc delete/tombstone phải có policy riêng.
- Không dùng fake này để xác nhận cùng lúc hai refresh không ghi đè nhau.

Những giới hạn được ghi rõ để **không nâng kết quả test fake thành kết luận về Room/SQLite**.

### 10.3. Kotlin test cache fresh và stale

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class NotesRepositoryRefreshTest {
    private val old = CachedNote(
        owner = "test-A",
        id = "NOTE-108",
        text = "Máy bơm hoạt động ổn định",
        serverRevision = 7,
        localRevision = 3,
        syncStatus = LocalSyncStatus.CLEAN
    )
    private val newRemote = RemoteNote(
        owner = "test-A",
        id = "NOTE-108",
        text = "Đã kiểm tra van trước ca",
        serverRevision = 8
    )

    @Test
    fun freshCacheSkipsRemoteButStaleRefreshAppliesR8() = runTest {
        val auth = MutableSessionState(
            SessionSnapshot("test-A", generation = 1)
        )
        val clock = MutableWallClock(millis = 8 * 60_000L)
        val local = InMemoryNotesSource(
            listOf(old),
            RefreshMeta(0L, 0L, etag = "notes-a-7"),
            auth
        )
        val remote = ScriptedRemoteNotes(
            listOf(
                FetchNotesResult.Changed(
                    RemotePage(
                        notes = listOf(newRemote),
                        etag = "notes-a-8",
                        completeSnapshot = true
                    )
                )
            )
        )
        val repo = NotesRepository(local, remote, auth, clock)

        assertEquals(RefreshOutcome.SkippedFresh, repo.refresh())
        assertEquals(0, remote.calls.size)
        assertEquals(7L, repo.observe("test-A")
            .first().single().serverRevision)

        clock.millis = 11 * 60_000L
        val outcome = repo.refresh()
        assertTrue(outcome is RefreshOutcome.Applied)
        val updated = repo.observe("test-A").first().single()
        assertEquals(8L, updated.serverRevision)
        assertEquals(newRemote.text, updated.text)
        assertEquals(1, remote.calls.size)
        assertEquals("notes-a-7", remote.calls.single().second)
        assertEquals(11 * 60_000L,
            local.meta.lastSuccessEpochMillis)
    }
}
```

Ở đây số epoch test `0` tượng trưng 09:00; `8*60_000` là 09:08, `11*60_000` là 09:11. **Đây là fake logical time**, không phải Unix timestamp thật và không phụ thuộc timezone CI. Nếu muốn mô phỏng date/time thật, inject fixed `Instant`/`Date` UTC rồi tính duration bằng policy rõ.

### 10.4. Kotlin test 503 không xóa cache

```kotlin
@Test
fun remote503KeepsCacheAndLastSuccess() = runTest {
    val auth = MutableSessionState(SessionSnapshot("test-A", 1))
    val clock = MutableWallClock(11 * 60_000L)
    val cached = CachedNote(
        owner = "test-A", id = "NOTE-108",
        text = "Máy bơm hoạt động ổn định",
        serverRevision = 7, localRevision = 3,
        syncStatus = LocalSyncStatus.CLEAN
    )
    val local = InMemoryNotesSource(
        listOf(cached),
        RefreshMeta(0L, 0L, "notes-a-7"),
        auth
    )
    val remote = ScriptedRemoteNotes(
        listOf(FetchNotesResult.TemporaryError("HTTP_503"))
    )
    val repo = NotesRepository(local, remote, auth, clock)

    assertEquals(
        RefreshOutcome.RetryableError("HTTP_503"),
        repo.refresh()
    )
    assertEquals(cached, repo.observe("test-A").first().single())
    assertEquals(0L, local.meta.lastSuccessEpochMillis)
    assertEquals(11 * 60_000L,
        local.meta.lastAttemptEpochMillis)
}
```

Đặt đoạn test vào một Kotlin test class có các import như mục 10.3. Nó minh họa bất biến **lastSuccess không đổi sau lỗi**, chứ không chỉ kiểm “callback báo 503”.

### 10.5. Kotlin test DIRTY không bị remote ghi đè

```kotlin
@Test
fun dirtyLocalEditSurvivesRemoteR8() = runTest {
    val auth = MutableSessionState(SessionSnapshot("test-A", 1))
    val local = InMemoryNotesSource(
        listOf(
            CachedNote(
                owner = "test-A", id = "NOTE-108",
                text = "Có tiếng ồn bất thường",
                serverRevision = 7, localRevision = 4,
                syncStatus = LocalSyncStatus.DIRTY
            )
        ),
        RefreshMeta(0L, 0L, "notes-a-7"), auth
    )
    val remote = ScriptedRemoteNotes(
        listOf(
            FetchNotesResult.Changed(
                RemotePage(
                    listOf(RemoteNote(
                        "test-A", "NOTE-108",
                        "Đã kiểm tra van trước ca", 8
                    )),
                    etag = "notes-a-8",
                    completeSnapshot = true
                )
            )
        )
    )
    val clock = MutableWallClock(11 * 60_000L)
    val outcome = NotesRepository(local, remote, auth, clock)
        .refresh()
    assertTrue(outcome is RefreshOutcome.Applied)
    val row = local.observe("test-A").first().single()
    assertEquals("Có tiếng ồn bất thường", row.text)
    assertEquals(LocalSyncStatus.CONFLICT, row.syncStatus)
    assertEquals(4L, row.localRevision)
}
```

Trong production, nếu conflict được phát hiện, backend/local adapter phải ghi **remote conflict candidate/revision 8** để user hoặc merge engine đối chiếu. Fake chỉ chuyển flag; không thể được dùng để claim conflict-resolution hoàn chỉnh.

## 11. Flow/observable states: kiểm cả thứ tự emission

### 11.1. Một snapshot cuối đúng chưa đủ

Repository dùng Kotlin `Flow` hoặc Swift observation có thể phát:

```text
Emission 1: NOTE-108 r7, freshness=STALE, isRefreshing=false
Emission 2: NOTE-108 r7, freshness=STALE, isRefreshing=true
Emission 3: NOTE-108 r8, freshness=FRESH, isRefreshing=false
```

Hoặc nếu remote 503:

```text
Emission 1: NOTE-108 r7, STALE
Emission 2: NOTE-108 r7, REFRESHING
Emission 3: NOTE-108 r7, STALE + retryable error
```

Test phải xác minh **UI không nháy danh sách rỗng**, không hiển thị “đã đồng bộ” khi chỉ bắt đầu refresh và không phát hàng chục state trùng vô hạn. Tuy nhiên **StateFlow conflates** các thay đổi nhanh: collector chậm có thể không quan sát mọi intermediate state. Nếu cần event tuyệt đối không được mất, dùng event channel/queue và durable intent thay vì suy từ số emissions.

### 11.2. Mô hình kết hợp cache và refresh status

```kotlin
enum class Freshness {
    UNKNOWN, FRESH, STALE
}

sealed interface RefreshStatus {
    data object Idle : RefreshStatus
    data object Loading : RefreshStatus
    data class Failed(val reason: String) : RefreshStatus
}

data class NotesScreenData(
    val notes: List<CachedNote>,
    val freshness: Freshness,
    val refreshStatus: RefreshStatus
)
```

Ở presentation layer, có thể `combine(local.observe(owner), refreshStatusFlow, freshnessFlow)` rồi dùng `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...), initial)`. Nhưng:

- Xác định rõ khi `lastSuccess` đổi thì state freshness được cập nhật cùng DB transaction thế nào.
- Không để flow combine đọc các trường không đồng bộ dẫn tới `FRESH` với cache r7 khi remote r8 chưa commit.
- Khi owner đổi, **switch/cancel previous collection** (ví dụ `flatMapLatest` theo authenticated session) và reset UI hợp lý.
- Test emission có thể dùng thư viện Turbine hoặc custom Flow collection với test scheduler; đừng assert một số emissions tuyệt đối nếu contract không yêu cầu.

### 11.3. Một ví dụ test Flow theo trạng thái cuối cùng

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class CacheObservationTest {
    @Test
    fun observerReadsSameLocalSourceAsRefresh() = runTest {
        val auth = MutableSessionState(SessionSnapshot("test-A", 1))
        val cache = InMemoryNotesSource(
            listOf(
                CachedNote(
                    "test-A", "NOTE-108", "Cũ",
                    7, 3, LocalSyncStatus.CLEAN
                )
            ),
            RefreshMeta(0L, 0L, null),
            auth
        )
        val api = ScriptedRemoteNotes(
            listOf(
                FetchNotesResult.Changed(
                    RemotePage(
                        notes = listOf(
                            RemoteNote("test-A", "NOTE-108", "Mới", 8)
                        ),
                        etag = "r8",
                        completeSnapshot = true
                    )
                )
            )
        )
        val repo = NotesRepository(
            cache, api, auth, MutableWallClock(11 * 60_000L)
        )

        assertEquals("Cũ", repo.observe("test-A").first().single().text)
        repo.refresh()
        assertEquals("Mới", repo.observe("test-A").first().single().text)
    }
}
```

Test này kiểm **initial/final local projection**, không kiểm toàn bộ emission ordering. Để kiểm sequence, bắt đầu collector **trước khi refresh**, đồng bộ thời điểm subscription bằng barrier, sau đó drive fake remote và assert states theo business contract. Không start collector sau khi refresh rồi tuyên bố đã thấy cả cache và server.

### 11.4. UI state không được là network response stream

Nếu UI dùng `combine(localFlow, remoteFlow)` và network trả r8 trước khi Room commit r8, màn hình có thể hiện r8 rồi quay lại r7 do local emission. Tránh **hai nguồn dữ liệu độc lập cùng tranh quyền hiển thị**; repository đưa remote vào local transaction trước, UI quan sát một projection rõ. Với trường hợp live collaboration có CRDT hoặc optimistic UI, vẫn cần định nghĩa reconciliation/ownership và test state transitions.

## 12. Remote adapter contract tests: Retrofit/OkHttp và URLSession

### 12.1. Những gì repository không nên tự làm

Repository nhận `FetchNotesResult.Changed/NotModified/TemporaryError/...`; remote adapter chịu trách nhiệm:

- Header Authorization và owner/tenant scope từ session đã xác thực.
- Base URL, route, query filters/cursor, ETag/If-None-Match.
- Parse JSON, date/number/Unicode, optional fields và schema version.
- Ánh xạ HTTP 304/401/403/404/409/429/5xx theo API contract.
- Timeout, cancellation, TLS/certificate errors.
- Giới hạn body size/pagination; không log token hoặc note text nhạy cảm.

Không chỉ mock `RetrofitApiService` trả DTO mẫu rồi nghĩ HTTP adapter đã đúng; cần test **wire-format mapping** với local test server.

### 12.2. Android MockWebServer-style test plan

Ví dụ một fixture giả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "notes-a-8"

{
  "items": [
    {
      "id": "NOTE-108",
      "owner": "test-A",
      "text": "Đã kiểm tra van trước ca",
      "revision": 8
    }
  ],
  "completeSnapshot": true
}
```

Test phải kiểm request:

```http
GET /v1/notes HTTP/1.1
Authorization: Bearer REDACTED_TEST_TOKEN
If-None-Match: "notes-a-7"
Accept: application/json
```

Trong Android adapter tests, có thể dùng OkHttp MockWebServer/MockWebServer3 tương ứng phiên bản dependency; set base URL của Retrofit đến local server và kiểm method/path/headers/parsed result. Không dùng Internet thật, không hardcode production keys. Khi backend đổi JSON schema, contract test cho adapter phải FAIL trước khi repository bị ảnh hưởng.

### 12.3. Ma trận HTTP edge cases

| Phản hồi | Expected adapter result | Lỗi dễ mắc |
|---|---|---|
| 200 + valid full page | Changed(page) | Bỏ qua owner/revision field |
| 200 + malformed JSON | Rejected parse/typed error | Dùng empty list thay lỗi |
| 200 + duplicate note IDs | Validated dedup hoặc schema rejection theo contract | DB insert duplicate |
| 304 + cached ETag hợp lệ | NotModified | Parse 304 thành empty list |
| 304 khi không có baseline cache | Inconsistent cache, re-fetch | Đánh fresh với DB rỗng |
| 401 | AuthRequired/reauth flow | Retry vô hạn bằng token cũ |
| 403 | PermissionDenied typed | Xóa local note của người dùng mù quáng |
| 404 | NotFound/Deleted according contract | Mặc định purge cả cache |
| 409/412 | Conflict with revision details | Retry ghi đè server |
| 429 + Retry-After | Retryable với policy backoff | Gọi API liên tục |
| 500/502/503 | TemporaryError | Emit empty list và lưu lastSuccess mới |
| Network timeout | Retryable transport issue | Giả server chưa xử lý |
| TLS error | Security transport error | Disable certificate validation |
| Cancelled request | Propagate cancellation | Tạo background retry trái auth |

### 12.4. iOS URLProtocol injection

Với Swift, tạo `URLSessionConfiguration.ephemeral` và custom `URLProtocol` trong test để trả dữ liệu HTTP 200/304/503 theo kịch bản. Ví dụ interface:

```swift
import Foundation

enum RemoteFetchOutcome: Sendable {
    case changed([RemoteNoteDTO], etag: String?)
    case notModified
    case retryable(String)
    case authRequired
    case rejected(String)
}

struct RemoteNoteDTO: Codable, Sendable {
    let id: String
    let owner: String
    let text: String
    let revision: Int64
}

protocol NotesRemoteSource: Sendable {
    func fetch(owner: String, etag: String?) async throws
        -> RemoteFetchOutcome
}
```

**Chú ý:** `URLSession.data(for:)` có thể trả `HTTPURLResponse` với status 503 **mà không throw**. URLSession adapter phải đọc `statusCode` và chỉ decode note DTO cho response được phép có body. Với `304`, **không** decode JSON list. Với timeout/cancellation, propagate typed errors và kiểm Task cancellation. Không gửi owner account arbitrary nếu backend không xác thực.

### 12.5. Contract fake và real không được diverge

Nếu fake network trả `NotModified` ngay cả khi cache chưa từng tải, repository test có thể PASS trong trạng thái không hợp lệ. Một contract test nên định nghĩa preconditions: 304 chỉ hợp lệ nếu đã gửi ETag tương ứng và local có baseline. Dùng chung bảng cases cho scripted fake và remote adapter local server khi phù hợp; không bỏ qua schema/owner validation của adapter.

## 13. Local adapter integration tests: Room/SQLite thực sự lưu gì?

### 13.1. Transaction của một remote page

Một lần refresh 20 notes có thể cập nhật nhiều rows và metadata. Nếu app crash sau 12 rows nhưng trước metadata:

```text
unsafe:
  upsert note 1...12
  process killed
  upsert 13...20
  set lastSuccess
```

UI có thể thấy một nửa page nhưng freshness metadata vẫn cũ, hoặc sau restart xuất hiện list hỗn hợp. Nên xác định transaction boundary:

```text
database transaction:
  validate account/query scope and session fence
  read current rows/revisions
  merge remote page preserving dirty edits/tombstones
  update pagination cursor/ETag
  update lastSuccess if response applied correctly
commit
```

Nếu page rất lớn, product có thể chọn chunked commits, nhưng cần **generation marker/staging table** để UI không coi partial snapshot là complete. Test phải theo contract đã chọn.

### 13.2. Room `withTransaction` ví dụ

```kotlin
import androidx.room.withTransaction

// AppDatabase, NoteDao, NoteEntity and RefreshMetaDao
// are defined in the actual Android project.
suspend fun applyRemotePageInRoom(
    db: AppDatabase,
    owner: String,
    page: RemotePage,
    fetchedAtMillis: Long
) {
    db.withTransaction {
        // Re-read current state inside this transaction.
        for (item in page.notes) {
            require(item.owner == owner)
            val old = db.noteDao().find(owner, item.id)
            when (val action = decideMerge(
                owner, old?.toDomain(), item
            )) {
                is MergeDecision.Apply ->
                    db.noteDao().upsert(action.note.toEntity())
                is MergeDecision.Conflict ->
                    db.conflictDao().record(
                        owner, item.id, item.serverRevision,
                        item.text
                    )
                is MergeDecision.Keep -> Unit
                is MergeDecision.Reject ->
                    error("Invalid remote data: rollback page")
            }
        }
        db.refreshMetaDao().setSuccess(owner, fetchedAtMillis, page.etag)
    }
}
```

**Code mang tính cấu trúc**: entities/DAO/converters chưa có trong bài, cần validate session generation và query scope **trong transaction thực tế**, xử lý pagination/full-snapshot metadata, không được log `item.text` nhạy cảm. `withTransaction` giải quyết atomic commit trong Room, nhưng không tự giải quyết stale HTTP response hoặc người dùng đổi tài khoản; đó là precondition business phải thêm.

### 13.3. Các ca cần kiểm với DB thật

- Atomic rollback nếu note thứ 13 có dữ liệu invalid, không update lastSuccess.
- Hai refresh cùng owner cùng lúc, response r9 về trước r8: DB không hạ r9 thành r8.
- User edit local r4 giữa fetch và commit: giữ DIRTY text và tạo conflict.
- Database unique key theo `(owner,id)`; note cùng ID ở account B là record khác.
- Migration thêm `serverRevision/localRevision/syncStatus` không xóa draft.
- Duplicate item IDs trong response không tạo hai records.
- Pagination cursor/ETag scope theo owner/query; 304 không làm mất local.
- Low disk/SQLiteException: repository báo lỗi và giữ khả năng retry, không giả lastSuccess.
- Reopen database sau process restart vẫn có dirty note và outbox.
- Flow/observer nhận projection sau transaction, không phát mỗi row một trạng thái partial nếu contract atomic.

### 13.4. Không đánh đồng Room in-memory với file-backed

Room in-memory test có thể nhanh và kiểm được DAO/transaction logic. Nhưng in-memory DB bị xóa khi close, không chứng minh crash/restart/migration của file-backed database. Dùng thêm file-backed test database và instrumented tests khi muốn chứng minh durability. Với iOS, tương tự Core Data in-memory store/SwiftData in-memory model container không thay SQLite disk persistence.

## 14. Swift/iOS: repository dùng protocol và actor

### 14.1. Vì sao actor giúp nhưng chưa đủ?

Trong Swift Concurrency, `actor` giúp serialize việc truy cập state mutable trong actor. Nó thích hợp để tạo fake repository/store có thể chạy nhiều asynchronous tasks mà không data race thuần bộ nhớ. Tuy vậy:

- **Actor fake không tạo SQLite transaction** và không chứng minh dữ liệu sống qua process death.
- Một actor method có `await` ở giữa có thể **reentrant**: state có thể đổi trong lúc method chờ.
- `URLSession` trả response không theo thứ tự request.
- Auth session có thể đổi khi network call đang chờ; cần recheck owner/generation ngay trước commit.
- SwiftUI/ObservableObject/`@Observable` chỉ làm UI cập nhật, không thay repository consistency logic.

### 14.2. Domain models với hai revisions

```swift
import Foundation

enum SyncStatus: Sendable, Equatable {
    case clean
    case dirty
    case conflict
    case deletedPending
}

struct LocalNote: Sendable, Equatable {
    let owner: String
    let id: String
    var text: String
    var serverRevision: Int64
    var localRevision: Int64
    var syncStatus: SyncStatus
}

struct ServerNote: Sendable, Equatable {
    let owner: String
    let id: String
    let text: String
    let revision: Int64
}

enum NoteMergeResult: Sendable, Equatable {
    case applied(LocalNote)
    case kept
    case conflict(ServerNote)
    case rejected
}
```

### 14.3. Pure reducer Swift

```swift
func merge(
    expectedOwner: String,
    existing: LocalNote?,
    incoming: ServerNote
) -> NoteMergeResult {
    guard incoming.owner == expectedOwner,
          !incoming.id.isEmpty,
          incoming.revision >= 0 else {
        return .rejected
    }

    guard let local = existing else {
        return .applied(
            LocalNote(
                owner: expectedOwner,
                id: incoming.id,
                text: incoming.text,
                serverRevision: incoming.revision,
                localRevision: 0,
                syncStatus: .clean
            )
        )
    }
    guard local.owner == expectedOwner,
          local.id == incoming.id else {
        return .rejected
    }
    if local.syncStatus != .clean {
        return incoming.revision == local.serverRevision
            ? .kept : .conflict(incoming)
    }
    if incoming.revision < local.serverRevision {
        return .kept
    }
    if incoming.revision == local.serverRevision {
        return incoming.text == local.text ? .kept : .rejected
    }
    var updated = local
    updated.text = incoming.text
    updated.serverRevision = incoming.revision
    updated.syncStatus = .clean
    return .applied(updated)
}
```

Tương tự Kotlin, function này không được dùng làm server verification hoặc conflict merge tổng quát; mục đích của nó là cho unit test một rule **deterministic** theo inputs. Actor store/DB adapter phải đọc current record ở thời điểm commit và áp rule đúng scope.

### 14.4. Swift actor fake store với session generation

```swift
import Foundation

struct UserScope: Sendable, Equatable {
    let account: String
    let generation: Int64
}

struct NoteKey: Hashable, Sendable {
    let owner: String
    let id: String
}

enum ApplyRemoteState: Sendable, Equatable {
    case applied
    case kept
    case conflict
    case rejected
    case staleSession
}

actor InMemoryNoteStore {
    private var session: UserScope?
    private var records: [NoteKey: LocalNote] = [:]

    init(session: UserScope?, notes: [LocalNote]) {
        self.session = session
        for note in notes {
            records[NoteKey(owner: note.owner, id: note.id)] = note
        }
    }

    func replaceActiveSession(_ scope: UserScope?) {
        session = scope
    }

    func get(owner: String, id: String) -> LocalNote? {
        records[NoteKey(owner: owner, id: id)]
    }

    func applyRemote(
        owner: String,
        generation: Int64,
        remote: ServerNote
    ) -> ApplyRemoteState {
        guard session == UserScope(
            account: owner, generation: generation
        ) else {
            return .staleSession
        }
        let key = NoteKey(owner: owner, id: remote.id)
        switch merge(
            expectedOwner: owner,
            existing: records[key],
            incoming: remote
        ) {
        case .applied(let value):
            records[key] = value
            return .applied
        case .kept:
            return .kept
        case .conflict:
            if var old = records[key] {
                old.syncStatus = .conflict
                records[key] = old
            }
            return .conflict
        case .rejected:
            return .rejected
        }
    }
}
```

**Cách code tránh reentrancy trong đoạn quyết định:** `applyRemote` không có `await` giữa việc kiểm session, đọc row và ghi row trong actor. Tuy nhiên **khi auth system thật đổi account**, cần đảm bảo actor store được thông báo/đồng bộ session generation **đúng thứ tự**; không chỉ thay session ở một actor khác rồi giả store biết ngay. Với Core Data/SwiftData/SQLite thật, transaction/session fence còn phải được kiểm trong adapter.

Fake actor này **không** lưu remote conflict candidate, refresh metadata, outbox hoặc dữ liệu vào disk; nó chỉ phục vụ unit tests cho merge/owner.

### 14.5. XCTest: remote mới áp được khi local clean

```swift
import XCTest

final class SwiftRepositoryMergeTests: XCTestCase {
    func testCleanAcceptsNewerRemote() async {
        let store = InMemoryNoteStore(
            session: UserScope(account: "test-A", generation: 1),
            notes: [
                LocalNote(
                    owner: "test-A",
                    id: "NOTE-108",
                    text: "Máy bơm hoạt động ổn định",
                    serverRevision: 7,
                    localRevision: 3,
                    syncStatus: .clean
                )
            ]
        )
        let state = await store.applyRemote(
            owner: "test-A",
            generation: 1,
            remote: ServerNote(
                owner: "test-A",
                id: "NOTE-108",
                text: "Đã kiểm tra van trước ca",
                revision: 8
            )
        )
        XCTAssertEqual(state, .applied)
        let saved = await store.get(owner: "test-A", id: "NOTE-108")
        XCTAssertEqual(saved?.serverRevision, 8)
        XCTAssertEqual(saved?.text, "Đã kiểm tra van trước ca")
    }

    func testDirtyNoteIsPreservedAndMarkedConflict() async {
        let store = InMemoryNoteStore(
            session: UserScope(account: "test-A", generation: 1),
            notes: [
                LocalNote(
                    owner: "test-A", id: "NOTE-108",
                    text: "Có tiếng ồn bất thường",
                    serverRevision: 7,
                    localRevision: 4,
                    syncStatus: .dirty
                )
            ]
        )
        let state = await store.applyRemote(
            owner: "test-A", generation: 1,
            remote: ServerNote(
                owner: "test-A", id: "NOTE-108",
                text: "Đã kiểm tra van trước ca", revision: 8
            )
        )
        XCTAssertEqual(state, .conflict)
        let note = await store.get(owner: "test-A", id: "NOTE-108")
        XCTAssertEqual(note?.text, "Có tiếng ồn bất thường")
        XCTAssertEqual(note?.localRevision, 4)
        XCTAssertEqual(note?.syncStatus, .conflict)
    }
}
```

**Đây là test minh họa chưa chạy**, không tự chứng minh Swift strict concurrency/SwiftData persistence trên phiên bản Xcode cụ thể. Với Swift version mới, kiểm Sendable/actor isolation và XCTest concurrency diagnostics trước khi sử dụng trong dự án.

### 14.6. XCTest: kết quả tài khoản A tới sau B login

```swift
func testOldSessionCannotCommitAfterSwitchToB() async {
    let store = InMemoryNoteStore(
        session: UserScope(account: "test-A", generation: 17),
        notes: []
    )

    // Simulates A request still in flight while user switches.
    await store.replaceActiveSession(
        UserScope(account: "test-B", generation: 18)
    )

    let result = await store.applyRemote(
        owner: "test-A", generation: 17,
        remote: ServerNote(
            owner: "test-A",
            id: "NOTE-108",
            text: "Dữ liệu A", revision: 8
        )
    )
    XCTAssertEqual(result, .staleSession)
    let noteB = await store.get(owner: "test-B", id: "NOTE-108")
    XCTAssertNil(noteB)
}
```

Đoạn này là **một phương thức đưa vào XCTestCase**, không phải file standalone. Nó kiểm commit-time fence ở fake. Với repository thật, nên dùng **controllable network gate** để thật sự giữ response A ở giữa `await`, đổi session, rồi release response; không dùng `Task.sleep` ngẫu nhiên để chờ race xuất hiện.

### 14.7. Swift repository orchestration với remote source

```swift
import Foundation

protocol RemoteNotesClient: Sendable {
    func fetchOne(
        owner: String, id: String
    ) async throws -> ServerNote
}

struct RefreshOneNote {
    let remote: any RemoteNotesClient
    let local: InMemoryNoteStore

    func run(
        account: String,
        generation: Int64,
        id: String
    ) async throws -> ApplyRemoteState {
        let result = try await remote.fetchOne(
            owner: account, id: id
        )
        return await local.applyRemote(
            owner: account,
            generation: generation,
            remote: result
        )
    }
}
```

**Tính an toàn:** repository không tự lấy một `currentUser` toàn cục sau khi `await fetchOne` để “mượn” session B. Nó truyền scope/generation của request gốc xuống store và store xác minh lại trước commit. Bản production còn phải kiểm cancellation, remote response owner/ID, DB migration và auth trên server; store fake chỉ minh họa rule.

### 14.8. AsyncSequence/Combine/SwiftUI observation test

Với iOS, local database có thể phát cập nhật qua Combine, AsyncSequence, SwiftData observation hoặc một repository-owned `AsyncStream`. Khi test:

1. Subscribe **trước khi** trigger refresh.
2. Xác nhận initial cached value; không suy có network chỉ vì subscribe.
3. Drive fake remote có thể giữ/chặn response.
4. Khi adapter transaction commit, quan sát state có revision 8 và đúng owner.
5. Nếu remote lỗi, vẫn thấy cached revision 7 và refresh error.
6. Khi view logout/change account, cancel subscription A và tránh hiển thị A trên UI B.
7. Đặt timeout/termination cho stream tests để không treo test runner.

Không viết một unit test đòi nhận **mọi** intermediate emission từ một stream có conflation/coalescing nếu contract không hứa điều đó. Có thể kiểm state cuối và những transition quan trọng với scheduler/barrier phù hợp.

## 15. Ghi offline: local edit, outbox và server ACK

### 15.1. Tại sao đọc repository và ghi repository phải khác policy?

Đọc dữ liệu stale có thể được cho phép, nhưng một local edit cần bảo đảm **không mất nội dung**. Khi A sửa NOTE-108:

```text
User changes NOTE-108 while offline:
  local text = "Có tiếng ồn bất thường"
  localRevision = 4
  baseServerRevision = 7
  syncStatus = DIRTY
  operationId = op-108
  outbox payload reference persisted

Later:
  upload op-108 with If-Match rev7
  server either ACK accepted new revision or signals conflict
```

Một repository tốt **không gọi remote trước rồi mới lưu local** nếu hợp đồng là “offline save” và user đã được báo lưu thành công. Nó commit note/outbox cùng một transaction, rồi mới request background scheduling (best-effort).

### 15.2. Local save transaction

```text
Transaction SaveLocalEdit:
  assert authenticated owner A
  load current local NOTE-108
  increment localRevision 3 -> 4
  set syncStatus DIRTY, text = new user edit
  insert Outbox(op-108, owner=A, baseServerRevision=7)
  commit

After commit:
  UI -> "Đã lưu trên thiết bị"
  scheduler adapter -> request sync
```

Nếu transaction fail, UI không được giả “saved”. Nếu scheduler enqueue fail sau commit, outbox vẫn bền và startup/foreground reconciliation sẽ schedule lại. Không dùng hai writes vào DB/file độc lập thiếu journal vì crash ở giữa có thể tạo note không có outbox.

### 15.3. Transactional outbox states

| Outbox state | Ý nghĩa | Repository phải kiểm |
|---|---|---|
| `READY` | Có operation chờ gửi | Đúng owner, payload/ID vẫn lưu |
| `IN_FLIGHT` | Worker đã claim lease | Claim token, lease expiry, không double claim |
| `RETRY_DUE` | Lỗi tạm, có dueAt | Không retry nóng, giữ opId |
| `AUTH_REQUIRED` | Phiên hết hạn/không có quyền | Không dùng auth B cho payload A |
| `CONFLICT` | Server revision không khớp | Không ghi đè server hoặc local edit |
| `SYNCED` | Server ACK hợp lệ và DB commit | Có receipt/server revision, xóa pending đúng lúc |
| `DEAD_LETTER` | Quá số lần/không thể auto retry | Dữ liệu gốc vẫn có đường xem/hỗ trợ |

### 15.4. Network reply không có exactly-once guarantee

Giả sử backend đã chấp nhận `op-108`, tạo server revision 9, nhưng client mất HTTP response. Khi mở lại app, local vẫn `RETRY_DUE`; gửi lại **cùng opId** phải được backend trả kết quả idempotent và repository mới mark `SYNCED`. Nếu mỗi retry sinh UUID mới, server có thể tạo hai mutations khác nhau.

**Local lease không thay backend idempotency.** Hai workers, process death hoặc network ACK loss đều có thể gây duplicate requests. Server cần unique operation key theo owner/tenant/product contract và replay-safe response.

### 15.5. Một test nhận server ACK khi user đã sửa lại lần nữa

```text
T0 local edit A: localRevision 4, op-108 in flight
T1 user edits again: localRevision 5, op-109 pending
T2 server ACK op-108 with serverRevision 9
```

**Sai:** repository mark toàn NOTE-108 CLEAN vì `op-108` đã success; edit mới r5 chưa được đồng bộ!

**Đúng:** transaction ACK xác nhận **chỉ effect của op-108**, cập nhật base/committed remote revision theo policy, nhưng giữ op-109/pending edit r5. Với pipeline sequential, có thể rebase op-109 lên revision 9 trước khi gửi. Test phải kiểm:

- Local text của edit r5 không bị thay bởi ACK r4.
- Outbox op-109 vẫn còn.
- UI không hiện “Đã đồng bộ hết”.
- Server revision mới được lưu mà không xóa local dirty state.

### 15.6. Xử lý HTTP 409/412

Nếu server có r8 nhưng client cố PUT `If-Match: rev-7`:

```text
Server rejects with conflict/precondition failure
Repository:
  retains NOTE-108 local edited text
  stores remote version/evidence for merge
  outbox op-108 -> CONFLICT (or rebase queue by policy)
  UI shows conflict resolution, not "Saved to server"
```

Đừng retry 409 giống 503 vô hạn, và đừng áp một merge “last write wins” dựa đồng hồ điện thoại nếu người dùng có thể mất dữ liệu. Một chiến lược merge tự động chỉ hợp lệ khi dữ liệu và policy cho phép, có tests cho đồng thời nhiều trường.

### 15.7. Xóa note ngoại tuyến

Nếu người dùng xóa NOTE-108 khi offline, repository cần tombstone/outbox. Một remote refresh r8 đến sau không được tự resurrect note đã có `DELETED_PENDING`. Khi server ACK delete, local có thể cleanup theo retention policy. Nếu server đã xóa và client đang edit, cần state conflict rõ. Test xóa offline và remote upsert trong cùng giai đoạn.

### 15.8. Tệp đính kèm và DB không chung transaction

Ảnh/video của báo cáo có thể lưu trong sandbox file, metadata trong Room/Core Data. **Không có transaction ACID chung giữa filesystem, SQLite và backend**. Repository cần staging file, durable reference, cleanup journal/recovery:

```text
write incoming image to staging .part
validate content & size
move/commit file to app-private path
insert note attachment metadata + outbox in local DB
recover orphaned staging/file/metadata on next launch
```

Test crash sau mỗi bước, tránh xóa file đang được worker upload. File không tồn tại sau khi server ACK cũng không được coi là đã upload nếu chưa có receipt. Với SDK Android/iOS cần kiểm quyền URI/file coordination tương ứng; fake filesystem không tự chứng minh SAF/security-scoped URL correctness.

## 16. Concurrency: hai refresh và một edit chạy đồng thời

### 16.1. Remote requests có thể hoàn thành ngược thứ tự

```text
R1 starts at 09:11, response will contain server revision 8
R2 starts at 09:12, response contains server revision 9
R2 returns first, local applies r9
R1 returns later, attempts to apply r8
```

**Bất biến:** local không quay từ r9 về r8. Kiểm version **tại commit**, không chỉ khi bắt đầu fetch. Với full-list snapshots còn có **snapshot-level version/ETag** và deletion/pagination semantics; per-record revision check không tự ngăn một older full snapshot xóa những rows mới xuất hiện trong newer snapshot. Cần generation counter/snapshot revision để tránh cả class race đó.

### 16.2. Coalesce hay serialize refresh?

Có ba chính sách có thể:

- **Coalesce:** cùng owner/query và cùng mục đích refresh, nhiều callers await một request đang bay.
- **Serialize:** xếp hàng những refresh cần apply theo thứ tự được định nghĩa; vẫn cần xử lý stale server versions.
- **Parallel + version guard:** cho fetch song song nhưng chỉ commit response không cũ hơn trạng thái đang có.

Không mặc định coalescing là giải pháp cho mọi race: `forceRefresh`, filter khác nhau, session mới và paginated requests có semantics khác. Test phải chứng minh cùng query không nhân requests quá mức, và query A không được coalesce nhầm với query B.

### 16.3. Controlled gates thay vì `sleep()`

Một test concurrency đáng tin:

```text
fakeRemote.fetch("R1") -> hold until releaseR1
fakeRemote.fetch("R2") -> hold until releaseR2

start R1; await R1 started
start R2; await R2 started
release R2 with remote r9
assert local r9
release R1 with older remote r8
assert local remains r9
```

Dùng `CompletableDeferred`/channel trong Kotlin, hoặc checked continuation/actor gate trong Swift, có test timeout/cleanup. Không dùng real Internet hoặc hai lệnh `Thread.sleep(20)` để hy vọng race xảy ra. Nếu repository intentionally coalesces R1/R2, kiểm test theo contract đó (chỉ một fetch), không ép hai requests trái thiết kế.

### 16.4. Session fencing ở thời điểm commit

```text
09:11 R1 starts with A generation=17
09:11+ A logs out; B logs in generation=18
09:12 R1 returns remote data for A
```

Repository phải bỏ qua response ở UI B, không ghi vào account B. Có thể lưu kết quả A vào cache partition A nếu policy cho phép và auth/session fence được thiết kế, nhưng không tự trộn scopes. **Một request đã bắt đầu trước logout không đồng nghĩa được phép ghi vào UI sau logout.**

### 16.5. Session fence ở tầng local adapter

Kiểm `session.stillCurrent()` sau HTTP ở repository **chỉ là một check trước commit**. Nếu user logout **giữa check đó và DB transaction**, vẫn có race. Một trong các thiết kế:

1. Lưu current session generation trong một serialized repository actor, và local apply method kiểm cùng generation mà không await ở giữa.
2. DB transaction kiểm owner/generation token bằng cơ chế được đồng bộ với session transitions.
3. Cancel request/stream cũ, và trước khi phát UI state kiểm generation tại collector/repository.

Production thường kết hợp nhiều lớp: owner partition ở DB, auth ở backend, generation fence ở repository và UI. Test A→B khi request đang giữ response, bao gồm **khoảng ngay trước commit**.

### 16.6. Observe streams khi chuyển account

Nếu ViewModel đang `collect(local.observe("test-A"))` rồi login B, app phải chuyển sang `observe("test-B")` và không dùng cached A list trong một `StateFlow` toàn cục chưa reset. Test:

```text
Given: A has NOTE-108; B has no notes.
When: switch active account A -> B.
Then: UI list for B is empty/not-loaded according policy;
      no A text visible even briefly after auth switch.
When: late A DB emission arrives.
Then: B UI still unchanged.
```

Với Compose/SwiftUI, đây là test phối hợp repository + presentation state. Backend vẫn cần enforce scope; client partition không thay authentication/authorization phía server.

## 17. Thời gian, dữ liệu và retry: những thứ test cần điều khiển

### 17.1. Tách wall clock và elapsed time

Time-to-live của cache thường liên quan server freshness và wall time; timeout network/duration nên đo bằng monotonic time hoặc test scheduler. Thời điểm user chỉnh giờ máy có thể khiến `lastSuccess` nằm ở “tương lai”. Đừng coi hiệu số âm là fresh vô hạn. Với chức năng bảo mật (entitlement, token expiry), dùng authority/server-time policy thay local clock.

### 17.2. Retry và backoff cho repository

Một cache refresh lỗi 503 có thể dùng backoff (ví dụ 1 s, 2 s, 4 s giới hạn) khác với outbox upload retry. Test inject `RetryPolicy` và fake clock; không sleep thật. Với HTTP 429/Retry-After, tôn trọng policy server; với 401, re-auth; với 409, conflict resolution; với 403, không retry nóng.

### 17.3. Clock rollback và reboot

Nếu `lastSuccess=09:00` rồi đồng hồ bị chỉnh về 08:50, hiệu tuổi cache là âm. Test phải assert refresh/unknown freshness theo policy, không fresh mãi. Đối với outbox dueAt persist qua reboot, đừng lưu raw monotonic elapsed timestamp như deadline bất biến vì base thay đổi; cần persistent UTC epoch có biện pháp chống clock drift hoặc reassess on boot.

### 17.4. Dữ liệu lớn và streaming

Repository có thể đọc 10.000 notes/ảnh/video; test cần:

- Không materialize toàn bộ ảnh vào RAM khi metadata là đủ.
- Dedupe/pagination có giới hạn bộ nhớ.
- Hủy network task khi màn hình không còn owner nhưng giữ persisted upload jobs phù hợp.
- Parser chặn response quá lớn/sai schema.
- Large Unicode text không bị truncate/encode sai.
- Slow consumer của Flow/AsyncSequence không làm nghẽn DB writer hoặc mất durable outbox.

Không biến load test/soak test thành unit test với fake nhỏ và tuyên bố đã đo memory pressure thật trên Android/iOS.

## 18. Kiểm các bất biến của repository bằng property-based và fault injection

### 18.1. Bất biến quan trọng hơn số lần gọi một DAO

Với một repository local+remote, những mệnh đề nên luôn đúng:

1. **Owner isolation:** record của A không thể xuất hiện ở query/cache B.
2. **Monotonic server version:** nếu local CLEAN đã r9, một remote r8 không làm nó lùi về r8.
3. **Dirty preservation:** remote refresh không xóa local edit chưa ACK.
4. **Successful refresh only:** lỗi remote không tăng `lastSuccess` hoặc ETag đã xác minh.
5. **No partial commit:** một page invalid không làm nửa page và freshness được đánh success.
6. **No duplicate server effect:** retry cùng operation ID được backend dedupe.
7. **ACK specificity:** ACK op-108 không tự mark op-109 hoặc edit r5 là SYNCED.
8. **Tombstone safety:** remote page cũ không làm sống lại item đang chờ delete.
9. **No account bleed:** response A tới sau logout không commit vào session B.
10. **No false empty:** HTTP 503/304 không làm `notes=[]` nếu cache hợp lệ đang có dữ liệu.

### 18.2. Property-based tests

Thay vì chỉ test một cặp revision 7/8, sinh nhiều revision không âm:

```text
For any local serverRevision L >= 0
and remoteRevision R >= 0:
  if local CLEAN and R < L:
      merge must not Apply remote

For any local DIRTY and R != baseServerRevision:
      merge must preserve local text

For any expectedOwner A and remoteOwner B != A:
      merge must reject or quarantine remote
```

Có thể dùng property testing frameworks phù hợp Kotlin/JVM hoặc Swift/XCTest. Khi một seed làm FAIL, log seed/input nhỏ đã sanitize để tái hiện. Không sinh dữ liệu người dùng thật rồi lưu vào CI artifacts. Với JSON parser, fuzz malformed/Unicode/có field thiếu theo giới hạn kích thước, nhưng test phải có upper bounds để không gây memory exhaustion trên CI.

### 18.3. Fault injection theo “điểm cắt”

Một sync có thể thất bại ở nhiều mốc:

| Điểm cắt | Hậu quả cần kiểm |
|---|---|
| Trước local save commit | UI không báo đã lưu nếu transaction fail |
| Sau save commit, trước enqueue | Outbox vẫn bền, startup recovery phát hiện |
| Trong remote GET trước response | Cache còn và lastSuccess không nhảy |
| Sau remote response, trước DB merge | Có thể retry fetch hoặc reapply idempotently |
| Sau một row upsert, trước page metadata | DB transaction rollback hoặc staging semantics |
| Sau user local edit, trước remote commit | Dirty edit không bị overwrite |
| Sau POST tới backend, trước HTTP ACK | Retry cùng operation ID, không duplicate server |
| Sau ACK, trước local mark SYNCED | Outbox vẫn có, reconcile khi restart |
| Sau local mark SYNCED, trước UI observation | UI sớm/muộn đọc đúng DB, không cần set Boolean riêng |
| Sau A logout, trước response A | Không ghi data của A vào B |

Không tự khẳng định “simulated crash” bằng việc throw exception ở một fake tương đương với **OS kill thật**; crash recovery cần file-backed DB/device test. Unit fake kiểm business compensation/state machine.

### 18.4. Kiểm mutation API idempotency trên backend

Một server contract hợp lệ có thể là:

```text
UNIQUE(ownerAccount, operationId)
POST op-108 from A:
  first request -> apply change once, return receipt revision 9
  retry after lost ACK -> return same receipt / current consistent result
POST op-108 from B:
  separate authorization/operation scope; cannot mutate A note
```

Nếu backend dùng `operationId` toàn cục, vẫn phải kiểm auth/owner trước mọi mutation. Nếu dùng unique key theo owner, không được cho B lấy receipt có thông tin A chỉ vì biết opId. Một HTTP client fake không chứng minh unique DB index hay exactly-once **effect** phía server.

### 18.5. Observability cho repository

Ghi telemetry đã giảm nhạy cảm:

| Metric | Nên đo | Tránh suy sai |
|---|---|---|
| Cache hit ratio | Số reads đáp ứng bằng cache theo policy | Cache luôn mới/đúng |
| Stale cache age | Tuổi `lastSuccess` khi UI dùng cache | Network chắc chắn lỗi |
| Refresh success/failure | Tỷ lệ 2xx/304/4xx/5xx và parser errors | Mọi 2xx đã DB commit |
| Merge conflict rate | Số local dirty vs remote changed | Backend dữ liệu bị mất |
| Remote version regression prevented | Stale response bị bỏ qua | Đã xử lý mọi pagination race |
| Outbox pending age | Tuổi các operations chưa ACK | OS hứa worker chạy đúng lúc |
| Duplicate operation prevented | Idempotency effects | Số request bằng số giao dịch |
| Session fence discard | A response bị chặn khi owner đổi | Dữ liệu từng bị lộ ra UI |
| Local transaction error | SQL failures/low storage/migrations | App luôn làm mất ghi chú |
| Device convergence lag | Từ remote commit tới local applied | Không bao gồm thiết bị offline chưa online |

Không log note text, email, token, signed receipts, raw SQL bind values nhạy cảm hoặc path người dùng nếu không cần. Dùng opaque owner/entity/operation hashes theo retention policy. Một HTTP 200 được nhận nhưng DB rollback phải được ghi **refresh-apply failure**, không tính là repository refresh success.

## 19. Ma trận kiểm thử repository local + remote

**80 ca `REP-01…REP-80` dưới đây là test plan, không phải test đã chạy.** Mỗi ca phải ghi đúng tầng và bằng chứng: `PASS` khi thực thi đạt expected; `FAIL` khi vi phạm; `BLOCKED` nếu thiếu môi trường; `N/A` nếu không áp dụng có lý do. Một unit fake PASS không được nâng thành backend/Room/iPhone device PASS.

### 19.1. Local read, cache policy và freshness

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **REP-01** | Local có NOTE-108 r7, UI subscribe | Emit cached note, không bắt buộc HTTP | Repository unit |
| **REP-02** | lastSuccess 09:00, now 09:08, TTL 10 phút | Cache fresh, `refresh(force=false)` bỏ qua remote | Unit clock |
| **REP-03** | now 09:10:00 đúng TTL boundary | Stale theo quy tắc tuổi nhỏ hơn TTL | Unit clock |
| **REP-04** | now 09:11, remote r8 | Refresh được phép, transaction áp r8 khi CLEAN | Repository |
| **REP-05** | User force refresh lúc 09:08 | Gọi remote dù cache còn fresh nếu policy cho | Repository |
| **REP-06** | Local có 12 notes, remote 503 | Vẫn 12 notes + error; không emit fake empty | Repository/UI |
| **REP-07** | Local r7, remote 503 lúc 09:11 | lastSuccess vẫn 09:00, lastAttempt = 09:11 | Repository |
| **REP-08** | Local r7, remote 304 có ETag hợp lệ | Giữ r7, cập nhật verified freshness theo contract | Repository/adapter |
| **REP-09** | Remote 304 nhưng local cache không tồn tại | Không báo danh sách đã fresh; re-fetch/error | Contract |
| **REP-10** | Local r7, HTTP 200 + empty filtered page | Không xóa ngoài query scope | Adapter/repository |
| **REP-11** | Server full snapshot có 0 notes | Xử lý delete/tombstone theo policy, không xóa dirty | Repository DB |
| **REP-12** | Page 1 trả 20/100 notes | Không xóa 80 records thuộc trang khác | Pagination |
| **REP-13** | Trùng note ID giữa hai pages | Dedupe theo owner/ID/revision; không duplicate UI | Repository |
| **REP-14** | Cache metadata ETag của A được dùng khi B login | Không gửi ETag A vào query B | Owner partition |
| **REP-15** | Đồng hồ bị chỉnh về trước lastSuccess | Không coi age âm là fresh vô hạn | Time policy |
| **REP-16** | Subscribe lại sau rotation/SwiftUI navigation | Không nhân refresh vô điều kiện nếu contract không yêu cầu | UI/lifecycle |

### 19.2. Merge revision, xóa và conflict

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **REP-17** | CLEAN r7, remote r8 cùng owner/ID | Apply r8, local CLEAN | Unit merge |
| **REP-18** | CLEAN r8, remote r7 đến muộn | Giữ r8, không version regression | Unit/DB |
| **REP-19** | DIRTY local r4 dựa r7, remote r8 | Giữ local text, đánh CONFLICT | Unit merge |
| **REP-20** | DIRTY local r4 dựa r7, remote vẫn r7 | Giữ DIRTY để upload, không auto CLEAN | Unit merge |
| **REP-21** | Cùng server revision nhưng text khác | Không silently apply, reject/diagnose theo contract | Unit |
| **REP-22** | Remote note owner B trong response A | Reject, không ghi vào A cache | Security |
| **REP-23** | Remote id khác note đang mở | Không overwrite NOTE-108 | Identity |
| **REP-24** | Remote revision âm/malformed | Không mutate cache, parser/reducer báo lỗi | Validation |
| **REP-25** | User edit local r4 khi fetch đang chờ | DB commit re-read, không overwrite edit | Race/DB |
| **REP-26** | Remote delete với local CLEAN | Áp tombstone/delete theo policy và version | Repository |
| **REP-27** | Remote delete với local DIRTY | Bảo toàn edit/conflict thay vì purge | Merge |
| **REP-28** | Local DELETED_PENDING, remote page cũ có note | Không resurrect note chưa ACK | Tombstone |
| **REP-29** | Server trả 404 do permission denial | Không xóa local draft mù quáng | Security/data |
| **REP-30** | Remote r9 đến sau r8 và r8 về cuối | Local cuối cùng r9 | Concurrency |
| **REP-31** | Remote cùng r8 lặp nhiều lần | Không duplicate state/DB row/effect | Idempotency |
| **REP-32** | Conflict đã ghi, remote r9 mới xuất hiện | Giữ local edit và lưu conflict evidence mới an toàn | Conflict workflow |

### 19.3. Offline writes, outbox, transaction và server ACK

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **REP-33** | A sửa NOTE-108 offline | Local text r4 + Outbox(op-108) commit atomically | DB integration |
| **REP-34** | Fail sau upsert Note trước insert Outbox | Transaction rollback hoặc journal recovery đúng | DB fault |
| **REP-35** | Local save thành công nhưng scheduler enqueue fail | Outbox vẫn READY, startup scan lại | Lifecycle |
| **REP-36** | User nhấn Save, DB bị full | Không báo “Đã lưu” giả; giữ editor state | Storage |
| **REP-37** | Outbox READY bị hai workers claim | Atomic claim/CAS, không hai lease cùng row | SQL concurrency |
| **REP-38** | Lease cũ gọi markSynced sau lease mới | 0-row update; không ghi đè claim mới | SQL concurrency |
| **REP-39** | POST op-108 lần đầu HTTP 503 | Giữ opId, RETRY_DUE, không SYNCED | Repository |
| **REP-40** | POST op-108 bị timeout sau server commit | Retry cùng opId, backend một effect | Backend integration |
| **REP-41** | Server ACK op-108, local markSynced fail | Outbox còn recoverable, UI không báo SYNCED | DB fault |
| **REP-42** | Op-108 ACK khi user đã tạo op-109 local r5 | Giữ edit r5 và op-109, không mark all CLEAN | Repository race |
| **REP-43** | PUT If-Match rev7 khi server rev8 | Nhận 409/412, chuyển CONFLICT; không overwrite | API contract |
| **REP-44** | Outbox của A tồn tại khi B login | Không upload bằng token B | Session/security |
| **REP-45** | Xóa offline rồi app crash | Tombstone/outbox còn qua restart | DB/device |
| **REP-46** | Upload ảnh bị kill sau file staging | Recovery không mất metadata/file cần gửi | File + DB |
| **REP-47** | Server trả ACK trùng cho same operation | Local state idempotent, không update nhiều lần | Backend/repository |
| **REP-48** | Retry đã vượt maxAttempts | DEAD_LETTER theo policy; giữ dữ liệu người dùng | Repository |

### 19.4. Concurrency, session, observable state và time

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **REP-49** | R2 r9 được commit trước R1 r8 | R1 không hạ r9; snapshot version guard | Race |
| **REP-50** | R1/R2 cùng owner+query khi policy coalesces | Một remote fetch, callers nhận outcome phù hợp | Concurrency |
| **REP-51** | A refresh in-flight, A logout/B login | Response A không commit UI/DB B | Session fence |
| **REP-52** | A response về sau session check nhưng trước DB commit | Adapter commit-time guard từ chối | Hard race |
| **REP-53** | B observe notes sau account switch | Không thấy note A, kể cả late local emission | UI+repository |
| **REP-54** | App ở background, Flow/AsyncSequence collector hủy | Không leak owner streams/tasks | Lifecycle |
| **REP-55** | Refresh lỗi 503 khi UI đã có notes | Không có emission list rỗng giả | UI state |
| **REP-56** | StateFlow conflates updates nhanh | Test không giả đã thấy mọi intermediate state | Flow contract |
| **REP-57** | Server refresh metadata thành công nhưng data rollback | lastSuccess/ETag không đổi | DB transaction |
| **REP-58** | Cache TTL đúng ranh 10 phút | 09:10 stale, 09:08 fresh | Fake clock |
| **REP-59** | Wall-clock rollback 15 phút | No indefinite freshness; retry policy rõ | Time |
| **REP-60** | Retry HTTP 429 có Retry-After | Không retry nóng, delay theo policy | Adapter/time |
| **REP-61** | Chỉnh timezone/DST | Revision/UTC freshness không bị tính sai | Time |
| **REP-62** | Reboot làm reset monotonic base | Persistent dueAt được re-evaluate, không kẹt | Device |
| **REP-63** | Task cancellation khi remote đang fetch | Cancellation propagates, không mark refresh success | Async |
| **REP-64** | 20 concurrent refresh/retry requests | Không race, deadlock, cross-owner leakage | Concurrency |

### 19.5. Adapter, persistence, device và QA

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **REP-65** | Mock HTTP 200 valid JSON/ETag | Typed Changed, auth/query headers đúng | Android HTTP adapter |
| **REP-66** | HTTP 304 với ETag baseline | Typed NotModified, không parse empty JSON | HTTP contract |
| **REP-67** | HTTP 401/403/404/409/503 | Ánh xạ đúng domain errors, không purge cache | Adapter |
| **REP-68** | Malformed JSON hoặc UTF-8 sai | Không partial DB commit/metadata success | Parser + DB |
| **REP-69** | Room in-memory transaction rollback | Note/page/meta đồng bộ hoặc rollback | Room integration |
| **REP-70** | Room file-backed DB reopen | Dirty/outbox data còn sau restart | Android persistence |
| **REP-71** | Room migration version cũ | Giữ local edits/revisions/owner/outbox | Android migration |
| **REP-72** | Core Data/SwiftData/SQLite transaction reopen | Notes/conflict/meta không mất | iOS persistence |
| **REP-73** | iOS URLProtocol trả 503/304/200 | URLSession adapter map outcome đúng | iOS HTTP adapter |
| **REP-74** | Swift actor session A→B trong khi fetch | ApplyRemote trả staleSession | iOS unit |
| **REP-75** | Android WorkManager delayed by Doze | Outbox vẫn durable, foreground recovery | Android device |
| **REP-76** | iOS BGTaskScheduler không được cấp lượt ngay | Không giả synced, startup/foreground recover | iOS device |
| **REP-77** | Unicode text/10.000 notes/pagination | Không truncate/crash/OOM bất thường, đúng scope | Device/load |
| **REP-78** | Logs có auth token/note text trong lỗi 503 | Security test phát hiện, redact | Privacy |
| **REP-79** | Unit fake PASS nhưng chưa có thiết bị/server integration | Ghi DEVICE/BACKEND BLOCKED hoặc NOT_RUN trung thực | QA |
| **REP-80** | NOTE-108 r7 ở 09:00; 09:08 fresh; 09:11 server r8, DIRTY/conflict nhánh riêng | Expected đúng từng branch, không cộng dồn | End-to-end test plan |

### 19.6. Những test nên ưu tiên khi thời gian hạn chế

Rủi ro lớn nhất thường là **mất dữ liệu hoặc lộ dữ liệu**: ưu tiên `REP-19`, `REP-25`, `REP-27…28`, `REP-33…47`, `REP-49…53` và DB/owner tests `REP-69…74`. Sau đó kiểm cache/freshness và UX `REP-01…16`, `REP-55…61`, rồi OS/background `REP-75…77`. Chọn thêm cases theo product risk; không đánh dấu một dải tests PASS khi chỉ chạy một kịch bản duy nhất.

## 20. Bài thực hành: kiểm thử repository NOTE-108 theo nhiều nhánh

### 20.1. Đề bài chung

Nhóm xây ứng dụng Sổ tay bảo trì có một `NotesRepository` đọc local database rồi đồng bộ với remote. Người dùng `test-A` có một note `NOTE-108`, local CLEAN dựa trên server revision 7. Ngày thử nghiệm, cache được fetch thành công lúc **09:00 UTC**, TTL 10 phút. Remote sau đó có revision 8. Hãy viết test trả lời:

- UI đọc cache lúc 09:08 có gọi network hay không?
- Refresh lúc 09:11 xử lý remote revision 8 thế nào?
- Nếu user sửa local trước khi fetch về, có mất dữ liệu không?
- Nếu remote lỗi 503, cache/freshness có bị sai không?
- Nếu hai requests về ngược thứ tự r9/r8, revision cuối là gì?
- Nếu A logout rồi B login trong khi request A đang bay, có rò dữ liệu không?
- Nếu upload op-108 đã được server ACK nhưng local commit fail, phải khôi phục ra sao?

**Các tình huống là các nhánh độc lập**, trừ khi đề ghi rõ chúng thuộc cùng một lịch. Không được cộng dồn một nhánh CLEAN với một nhánh DIRTY hoặc coi 503 và 200 xảy ra cùng trong một lần GET.

### 20.2. Bảng fixture tối thiểu

| Fixture | Giá trị |
|---|---|
| Account | `test-A` |
| Other account | `test-B` |
| Note | `NOTE-108` |
| Local text trước thay đổi | “Máy bơm hoạt động ổn định” |
| Local server revision | `7` |
| Local revision trước sửa | `3` |
| Last successful fetch | 09:00 UTC |
| TTL | 10 phút (hợp đồng minh họa) |
| Remote changed | `NOTE-108` revision 8, “Đã kiểm tra van trước ca” |
| Offline edit ở nhánh DIRTY | Local revision 4, “Có tiếng ồn bất thường” |
| Op ID ở nhánh upload | `op-108` |
| HTTP retry/error ở nhánh ERROR | GET trả `503` |
| Account session ban đầu | A, generation 17 |
| Session sau chuyển tài khoản | B, generation 18 |

### 20.3. Nhiệm vụ triển khai

1. Tạo domain models `CachedNote`, `RemoteNote` và `RefreshMeta` đúng các field đã nêu.
2. Viết pure merge reducer cho CLEAN, DIRTY, CONFLICT, REMOTE_OLDER và INVALID_OWNER.
3. Tạo `LocalNotesSource` và `RemoteNotesSource` dưới dạng Kotlin interface/Swift protocol; không gọi Room/URLSession trực tiếp từ reducer.
4. Tạo fake clock để đi từ 09:00 tới 09:08 rồi 09:11 mà không sleep thật.
5. Tạo scripted fake remote có các kịch bản `Changed(r8)`, `NotModified`, `TemporaryError(503)`.
6. Tạo fake local observable source; ghi rõ giới hạn không đại diện SQL durability.
7. Test cache fresh và stale.
8. Test local dirty edit tồn tại sau remote r8 và được đánh conflict.
9. Test 503 giữ local cache và lastSuccess cũ.
10. Test 304 giữ content/ETag cache đúng scope, không parse thành empty.
11. Test full page vs paginated page để không xóa nhầm dữ liệu.
12. Test response r9 tới trước r8 bằng controllable fake, không dựa real sleep.
13. Test A→B bằng session generation ở commit.
14. Test Room/Core Data/SQLite transaction thật bằng fault injection.
15. Test offline outbox op-108, server ACK lost và local ACK commit failure.
16. Test API contract với mock HTTP server/URLProtocol.
17. Ghi báo cáo theo tầng unit/adapter/DB/backend/device, không đánh PASS cho tầng chưa chạy.

### 20.4. Tự đối chiếu nhánh CLEAN

```text
Initial local:
  owner=A, NOTE-108 text="Máy bơm hoạt động ổn định"
  serverRevision=7, localRevision=3, syncStatus=CLEAN
  lastSuccess=09:00

09:08:
  age=8 minutes < TTL 10 minutes
  refresh(force=false) -> SkippedFresh
  UI still shows r7; no remote call required

09:11:
  age=11 minutes >= TTL
  remote returns r8, same owner and ID
  DB transaction rechecks local still CLEAN
  apply r8 and lastSuccess=09:11
  UI observes updated text="Đã kiểm tra van trước ca"
```

Tính toán:

\[
09{:}08-09{:}00=\boxed{8\ \text{phút}};\qquad
09{:}11-09{:}00=\boxed{11\ \text{phút}}.
\]

\[
\text{Fresh}(09{:}08)=\text{true};\quad
\text{Fresh}(09{:}10)=\text{false};\quad
\text{Fresh}(09{:}11)=\text{false}.
\]

Lưu ý từ 09:00 tới **đúng 09:10** là 10 phút, không còn trong khoảng fresh theo quy tắc `age < TTL`. Các mốc ở đây là fixture để kiểm policy, **không phải SLA đồng bộ**.

### 20.5. Tự đối chiếu nhánh DIRTY

Đây là nhánh **khác**, user sửa trước khi remote r8 về:

```text
Initial CLEAN serverRevision=7, localRevision=3
User edits offline -> localRevision=4,
  text="Có tiếng ồn bất thường", syncStatus=DIRTY

Remote refresh returns r8,
  text="Đã kiểm tra van trước ca"
Local merge transaction:
  do not overwrite local text
  record conflict(remoteRevision=8)
  expose CONFLICT state and resolution action
```

**Kết quả đúng** là giữ local text + local revision 4, đồng thời ghi bằng chứng remote r8. Đừng tự set CLEAN hay dùng `updatedAt` để chọn bừa bên thắng. Nếu product cho phép merge theo field hoặc CRDT, cần một fixture và test merge cụ thể, không thể suy từ ví dụ một trường text.

### 20.6. Tự đối chiếu nhánh ERROR (HTTP 503)

```text
Initial:
  local r7, lastSuccess=09:00
  now=09:11, refresh attempt issued
Remote:
  HTTP 503 (temporary)
Expected:
  local text and r7 unchanged
  lastAttempt=09:11
  lastSuccess=09:00
  UI shows cached data + stale/error indicator
  retry scheduled per policy, not forced immediately
```

Không cập nhật `lastSuccess=09:11` vì điều đó làm cache tưởng đã kiểm chứng. Không xóa list để render trang lỗi trắng; người dùng vẫn có thể đọc note local theo offline policy.

### 20.7. Nhánh 304 Not Modified

Fixture:

```text
Local baseline: ETag="notes-a-7", NOTE-108 r7, owner=A
GET owner A with If-None-Match:"notes-a-7"
Response: HTTP 304, no JSON body
Expected: preserve note r7, update validated freshness
```

Nếu local baseline bị mất trong khi ETag vẫn còn hoặc ETag thuộc tài khoản B, không dùng 304 làm bằng chứng rằng database rỗng là đúng. Test buộc một full fetch hoặc lỗi inconsistent cache theo contract.

### 20.8. Nhánh concurrency R1/R2

```text
Start R1 for A -> hold response r8
Start R2 for A -> hold response r9
Release R2 -> local becomes r9
Release R1 -> local stays r9
```

Nếu repository coalesces cùng query, yêu cầu test điều chỉnh: chỉ có một request đang bay, không có hai responses giả. Không test sai chính sách rồi gọi một hành vi đúng là FAIL.

### 20.9. Nhánh chuyển tài khoản

```text
R1 starts with A generation=17
A logs out and B logs in generation=18
R1 returns NOTE-108 for A
Commit-time fence checks generation mismatch
Repository discards A response for active B UI
```

Nếu B chưa có note, UI B phải rỗng/not-loaded theo policy, không hiện text A ngay cả trong một frame transient sau session switch. Backend API phải kiểm auth/tenant; client fence chỉ là lớp phòng vệ bổ sung.

### 20.10. Nhánh outbox ACK loss

```text
Local DIRTY edit op-108, base remote rev7
Client PUT op-108 with If-Match rev7
Server commits new revision 9, response is lost
Client remains pending/retryable
Client retries SAME op-108
Backend returns existing idempotent receipt revision9
Client marks matching op-108 SYNCED by local transaction
```

Không tạo `op-109` chỉ vì retry; `op-109` chỉ phát sinh khi user thực hiện một **sửa đổi độc lập mới**. Nếu có sửa đổi mới sau đó, ACK của op-108 không được đánh dấu toàn bộ row CLEAN. Với request timeout, không tự suy backend đã rollback.

### 20.11. Biên bản kết quả mẫu

```text
Case: REP-__
Run ID: REPOSITORY-NOTE-108
Platform: ANDROID / IOS / DOMAIN
Test level: UNIT / HTTP_ADAPTER / DB / BACKEND / DEVICE
Account: test-A (opaque test reference)
Note / remote revision: NOTE-108 / 7 -> 8
Local revision and sync status: [actual]
Clock fixture: [lastSuccess / now / TTL]
Remote response script: [200/304/409/503/timeout]
Session generation: [before -> after]

Observed:
  initial local note + meta: [...]
  remote calls/ETag: [...]
  merge decisions: [...]
  DB transaction result: [...]
  final local note + meta: [...]
  outbox/ACK state, when applicable: [...]
  UI state, when applicable: [...]

Result: PASS / FAIL / BLOCKED / N/A
Evidence: sanitized test logs / DB snapshot / adapter trace
Limitations: [fake or real DB, server, device scope]
```

**Không** chép bearer tokens, thông tin người dùng, nội dung ghi chú thực hoặc raw server credentials vào test artifact. Nếu muốn kiểm Unicode, dùng dữ liệu giả.

## 21. Runbook khi repository trả dữ liệu sai

### 21.1. Người dùng báo vừa sửa xong nhưng note quay về bản cũ

| Câu hỏi | Bằng chứng cần xem |
|---|---|
| Local edit đã commit chưa? | Local revision, outbox record, DB transaction log đã giảm nhạy cảm |
| Remote refresh có xảy ra sau edit không? | HTTP request/response và response revision |
| Repository merge kiểm trạng thái DIRTY lúc nào? | Merge decision và local revision tại **commit** |
| Có hai refresh về ngược thứ tự không? | Request IDs, server revision, snapshot generation |
| Local DB có upsert unconditional? | SQL DAO và transaction/cơ chế WHERE |
| Có ACK operation cũ mark cả note CLEAN? | Outbox ID, local revision của mutation mới |

Nếu thấy remote r8 đè local DIRTY r4, kiểm trước tiên **read-then-write race**: repository đã kiểm DIRTY trước request nhưng ghi một object cũ sau network await. Chữa đúng bằng merge/CAS trong transaction và test tương ứng; không giải quyết bằng `delay(500)` để “đợi UI lưu xong”.

### 21.2. Người dùng báo app offline thì danh sách trống

1. Xác minh local DB còn records đúng owner.
2. Kiểm repository có biến lỗi 503/timeout thành `emptyList()` hay không.
3. Kiểm status `NotLoaded` khác `LoadedEmpty`.
4. Kiểm HTTP 304 có bị parse sai thành empty page.
5. Kiểm session switch làm query sang owner khác.
6. Kiểm database migration/destructive fallback làm mất cache.
7. Kiểm UI có luôn render `remoteResult` thay vì local observable source.

Một danh sách trống hợp lệ nếu user B thực sự không có notes; không sửa bằng cách hiển thị cache A cho B.

### 21.3. Người dùng báo note đã “Đồng bộ” nhưng không thấy trên thiết bị khác

Kiểm:

- Local state có thực là `SYNCED` do server ACK + DB commit không?
- Backend có receipt/operation effect tương ứng owner không?
- Thiết bị khác có fetch/query với đúng account không?
- ETag/TTL/pagination của device khác có bỏ lỡ dữ liệu mới không?
- Server API có eventual consistency/replica lag theo contract không?
- Sync metadata `lastSuccess` có bị cập nhật khi HTTP 503 không?

Không giải quyết bằng cách cho UI set `SYNCED=true` sau một lệnh enqueue; đó chỉ che lỗi.

### 21.4. Có hai notes trùng sau retry

Lần lượt kiểm **operation ID** có giữ nguyên qua retries, backend unique idempotency key có đủ owner scope, API POST có returned existing receipt khi replay và local upsert có unique key `(owner,id)`. Một remote API returning duplicate rows cần parser/dedupe policy, nhưng DB conflict có thể do server thực sự tạo hai records vì opId đổi.

### 21.5. Test đôi khi PASS, đôi khi FAIL trên CI

Nếu test dùng `Thread.sleep`, network thật hoặc `Date.now`, hãy thay bằng fake clock, scripted gateway, barrier control và isolated DB. Nếu test của hai accounts dùng một global fake/clock, chạy song song sẽ can thiệp nhau. Với Flow/AsyncStream, tránh assert transient emissions khi test collector chưa được đăng ký; dùng test dispatcher/barrier và timeout.

## 22. Checklist thiết kế và kiểm thử trước release

### 22.1. Contract của repository

- [ ] Repository công bố rõ local observable source và remote refresh trách nhiệm nào.
- [ ] Cache TTL, force refresh, stale-while-revalidate và offline behavior có policy rõ.
- [ ] Loaded empty khác not loaded/remote failure.
- [ ] Metadata `lastSuccess` chỉ đổi khi response được validate/áp thành công.
- [ ] ETag/304 được scope theo owner/query/snapshot baseline.
- [ ] Pagination cursor và `completeSnapshot` không gây xóa nhầm local notes.
- [ ] HTTP 401/403/404/409/429/5xx có typed handling theo contract.
- [ ] Note DTO validation kiểm owner, ID, revision, encoding và kích thước.
- [ ] Unknown fields/schema versions được xử lý phù hợp, không silently corrupt DB.
- [ ] UI quan sát local projection rõ, không để remote và local streams tranh quyền.

### 22.2. Merge và bảo toàn dữ liệu

- [ ] CLEAN r7 + remote r8 áp đúng.
- [ ] CLEAN r8 + late remote r7 không hạ revision.
- [ ] DIRTY r4 + remote r8 bảo toàn local edit và ghi conflict.
- [ ] Cùng server revision nhưng khác payload có xử lý theo contract.
- [ ] Remote delete/404 không xóa local draft chưa đồng bộ.
- [ ] Local DELETED_PENDING không bị remote page cũ hồi sinh.
- [ ] Server revision và local revision không bị so nhầm cùng hệ đếm.
- [ ] Local merge re-read/current revision check trong DB transaction.
- [ ] Page apply và freshness metadata cùng atomic commit, hoặc dùng staging generation rõ.
- [ ] File attachment/DB có recovery nếu crash ở khoảng giữa.

### 22.3. Outbox và công việc nền

- [ ] Edit local + outbox record ghi trong một transaction.
- [ ] Operation ID sinh một lần, persisted và giữ qua retries.
- [ ] In-flight claim có owner/claimId/lease expiry và atomic CAS.
- [ ] Retryable 503/timeout không làm mất outbox.
- [ ] 401/auth-required không dùng token của account mới để tiếp tục operation cũ.
- [ ] Server-side idempotency tránh double effects khi mất ACK.
- [ ] Server ACK op-108 không đánh dấu edit op-109 SYNCED.
- [ ] Local markSynced fail sau server commit có recovery path.
- [ ] Crash sau DB commit trước scheduler enqueue được startup scan xử lý.
- [ ] WorkManager/BGTaskScheduler chỉ best-effort; không giả ETA chính xác.
- [ ] Pending uploads có file/metadata lease được cleanup an toàn.

### 22.4. Kotlin/Android

- [ ] Unit test merge reducer không cần Android Context/Retrofit/Room.
- [ ] Scripted network fake hết script phải FAIL rõ.
- [ ] Fake clock kiểm 09:08 fresh, 09:10 boundary stale, 09:11 stale.
- [ ] `runTest` dùng test scheduler khi code có delay/Flow async.
- [ ] Flow tests kiểm initial/final projection và transition quan trọng theo contract.
- [ ] Room DAO tests kiểm upsert unique key theo owner/ID.
- [ ] Room `withTransaction` rollback không làm partial page.
- [ ] File-backed DB/migration test giữ draft/outbox qua restart.
- [ ] MockWebServer/adapter contract tests kiểm 200/304/409/503/headers.
- [ ] Android device test lifecycle/offline/Doze nếu phạm vi yêu cầu.

### 22.5. Swift/iOS

- [ ] Domain merge Swift là pure function có unit tests.
- [ ] Protocol remote/local cho phép fake URLSession/database.
- [ ] Actor fake không có data race khi test concurrent access.
- [ ] Session generation được kiểm trước local commit, không chỉ trước fetch.
- [ ] AsyncSequence/Combine observation không rò state A sang B.
- [ ] URLSession adapter kiểm HTTP status và JSON schema.
- [ ] URLProtocol test trả 304/409/503 không dùng Internet thật.
- [ ] Core Data/SwiftData/SQLite transaction và migrations có tests độc lập.
- [ ] iOS background URLSession/BGTask behavior được ghi mức bằng chứng thật.
- [ ] UI Dynamic Type/VoiceOver hiển thị stale/dirty/conflict rõ và an toàn.

### 22.6. QA, bảo mật và đo lường

- [ ] Đủ `REP-01…REP-80` có kết quả theo đúng tầng hoặc BLOCKED/N/A có lý do.
- [ ] Test account A/B ở UI + DB + backend auth.
- [ ] Test race có controlled gates, không phụ thuộc real sleep.
- [ ] Test concurrency thực kiểm unique constraints/transactions ở backend và DB.
- [ ] Logs/analytics không lộ token, note content cá nhân hoặc secret.
- [ ] Code coverage không bị coi là bằng chứng không mất dữ liệu/không rò owner.
- [ ] Crash/reopen và migration được kiểm trên môi trường phù hợp.
- [ ] Release report phân biệt unit fake, adapter, DB, backend, device evidence.
- [ ] Monitoring có cache staleness, merge conflict, outbox backlog và failed applies.

## 23. Câu hỏi tự kiểm tra

1. Repository khác local data source và remote data source ở trách nhiệm nào?
2. Tại sao UI offline-first thường quan sát local DB mà không gộp hai streams tùy tiện?
3. Khi nào network-first thích hợp hơn cache-first?
4. Stale-while-revalidate cho UI lợi ích gì và cần xử lý lỗi 503 ra sao?
5. `lastSuccess` khác `lastAttempt` ở điểm nào?
6. Nếu cache lastSuccess 09:00, TTL 10 phút, 09:08 là fresh hay stale?
7. Đúng 09:10:00 tại TTL boundary thì expected là gì theo bài?
8. 09:11 là cache bao nhiêu phút tuổi?
9. Khi remote HTTP 503 nhưng local có 12 notes, có nên emit empty list không?
10. Vì sao 304 Not Modified không được parse như body JSON rỗng?
11. ETag phải được partition theo những scope nào?
12. Response page 1 rỗng có đủ để xóa toàn bộ dataset không?
13. Server revision và local revision có cùng hệ đếm không?
14. Vì sao CLEAN r7 có thể áp remote r8?
15. Vì sao DIRTY local revision 4 dựa server r7 cần giữ khi remote r8 đến?
16. Có nên dùng timestamp từ điện thoại để tự chọn bên thắng conflict không?
17. Remote r7 tới sau khi local đã có r9 cần xử lý thế nào?
18. Vì sao merge pure function vẫn cần transaction/CAS ở adapter?
19. Local record biến thành DIRTY giữa network fetch và DB commit tạo race gì?
20. Vì sao remote 404 không luôn được xem là lệnh xóa local?
21. Tombstone giúp bảo vệ hành vi xóa offline ra sao?
22. Một local edit nên tạo outbox operation trong transaction nào?
23. Stable operation ID ngăn lỗi gì khi client mất HTTP ACK?
24. Server idempotency khác local worker lease ở điểm nào?
25. ACK của op-108 đến sau khi đã tạo op-109 phải cập nhật note ra sao?
26. HTTP 409/412 khác 503 về retry policy thế nào?
27. Tại sao một GET 200 có thể chưa phải repository refresh success?
28. Flow/StateFlow conflation tác động thế nào tới test số emissions?
29. Test emission phải bắt đầu collect trước hay sau khi trigger refresh?
30. Vì sao two concurrent refresh responses có thể làm dữ liệu quay về version cũ?
31. Controlled gates tốt hơn `Thread.sleep()` trong test race ở điểm nào?
32. Khi A logout và B login, phải kiểm session ở thời điểm nào để tránh lộ A?
33. Swift actor giúp data race gì, và nó có thay SQLite transaction không?
34. Vì sao URLSession trả HTTP 503 không nhất thiết throw?
35. MockWebServer/URLProtocol kiểm điều gì mà fake domain gateway không chứng minh?
36. Vì sao Room in-memory database không chứng minh durability qua process death?
37. Đổi timezone hoặc chỉnh đồng hồ lùi có thể làm TTL sai như thế nào?
38. Unit fake test PASS có đủ để kết luận WorkManager/BGTask đã chạy đúng không?
39. Những chỉ số nào giúp phân biệt server ACK, local apply và UI sync?
40. Báo cáo test release cần ghi bằng chứng gì cho owner isolation, crash recovery và idempotency?

**Kết luận:** kiểm thử repository với nguồn cục bộ và nguồn từ xa phải nhìn vào **hợp đồng giữa ba lớp: dữ liệu local bền, trạng thái remote đã xác minh và quyết định merge của repository**. Với `NOTE-108`, cache 09:08 vẫn fresh, 09:11 cần refresh theo TTL 10 phút, CLEAN r7 có thể áp r8 nhưng DIRTY r4 không được bị remote ghi đè; lỗi 503 giữ cache; response cũ hoặc sai account không được commit. Những bất biến này có thể kiểm nhanh bằng Kotlin/Swift fakes và controlled time, nhưng transaction, migrations, HTTP mapping, backend idempotency và lifecycle cần integration/device tests thật. **Một repository đáng tin không chỉ tải được dữ liệu khi có mạng; nó còn giữ đúng dữ liệu và quyền sở hữu khi mạng, thời gian, tài khoản và tiến trình thay đổi.**












