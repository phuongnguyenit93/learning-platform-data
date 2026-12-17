# Tối ưu danh sách dài, phân trang và cập nhật giao diện

Một ứng dụng có thể tải danh sách 20 bản ghi rất mượt, nhưng khi số lượng tăng lên hàng chục nghìn, người dùng bắt đầu thấy cuộn giật, hình ảnh nhấp nháy, pin tiêu hao nhanh, danh sách nhảy về đầu sau khi làm mới, tải trang kế tiếp lặp vô hạn hoặc mất bản ghi khi một người khác thêm dữ liệu cùng lúc. Những vấn đề này không thể giải quyết bền vững chỉ bằng việc “tăng RAM”, “gọi API ít hơn” hoặc đổi mọi màn hình sang một thành phần lazy. Cần phối hợp **mô hình dữ liệu, phân trang, danh tính phần tử, thuật toán cập nhật UI, kích thước/bộ nhớ của media và kiểm thử trên thiết bị thật**.

Bài **“Tối ưu danh sách dài, phân trang và cập nhật giao diện”** nằm trong chương **Hiệu năng và tài nguyên** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK native; hiểu lifecycle, lưu trữ ngoại tuyến, công việc nền, quyền truy cập và biết lúc nào giải pháp đa nền tảng phù hợp. Chủ đề tập trung vào danh sách cuộn dài, paging, refresh, cập nhật một phần tử, hiệu năng render và memory. Ví dụ dùng **Kotlin/Jetpack Compose + Paging 3 + Room** và **Swift/SwiftUI + UIKit**; các API cần được điều chỉnh theo phiên bản SDK và kiến trúc dự án thực.

> **Nguyên tắc:** danh sách dài phải **hiển thị đúng dữ liệu và ổn định khi đang thay đổi**, không chỉ cuộn nhanh trong một benchmark. “Lazy” giảm khối lượng view được dựng, nhưng không tự sửa truy vấn database chậm, ảnh decode quá lớn, API phân trang thiếu nhất quán, ID không ổn định hoặc state cập nhật làm reset vị trí cuộn.

## 1. Mục tiêu sau bài học

Sau khi học xong, người học có thể:

1. Phân biệt dữ liệu toàn phần, cửa sổ hiển thị, cache, prefetch, pagination và virtualization/recycling.
2. Thiết kế hợp đồng tải trang có **sort ổn định, cursor/keyset, identity, nextCursor, hasMore**, trạng thái empty/error và quyền truy cập theo account/query.
3. Tính dung lượng, số trang, số requests và chi phí sơ bộ của một kịch bản mà không biến con số minh họa thành benchmark thực.
4. Dùng Compose `LazyColumn/LazyRow`, `items(key=...)`, state hoisting, placeholder có kích thước hợp lý và Paging 3 để giảm công việc render.
5. Hiểu `PagingSource`, `Pager`, `PagingData`, `RemoteMediator`, Room invalidation và các trạng thái `refresh/append/prepend`.
6. Dùng SwiftUI `List`/`LazyVStack` cùng một controller phân trang có chống request trùng, danh tính ổn định và xử lý hủy tác vụ; phân biệt giới hạn của lazy container với database fetch.
7. Dùng UIKit `UICollectionView/UITableView`, diffable data source và prefetching khi cần kiểm soát cao đối với cell reuse và cập nhật lớn.
8. Giữ vị trí cuộn, lựa chọn, state của hàng và thứ tự khi insert/delete/update hoặc refresh giữa lúc người dùng đang xem.
9. Giảm memory/CPU/I/O bằng thumbnail đúng kích thước, tải ảnh có hủy/caching, transaction, chỉ số DB phù hợp và lifecycle-aware collection.
10. Đo frame time, jank, memory, allocations, số lần bind/recompose và latency bằng công cụ Android/iOS; lập ma trận test và giải thích giới hạn bằng chứng.

## 2. Kịch bản xuyên suốt: 25.000 báo cáo hiện trường

Ứng dụng giả định **Sổ tay hiện trường** hiển thị danh sách báo cáo của tài khoản thử nghiệm, sắp theo thời điểm cập nhật mới nhất. Người dùng cuộn liên tục, lọc theo trạng thái, xem thumbnail, chọn một hàng để xem chi tiết và có thể sửa ghi chú khi offline. Cùng tập dữ liệu được dùng để so sánh Android/iOS; đây là **fixture do bài học đặt ra**, không phải PRACTICE_CONTEXT do Prime cung cấp.

### 2.1. Bộ dữ kiện cố định

| Thuộc tính | Giá trị giả định | Ý nghĩa |
|---|---|---|
| Account sở hữu dữ liệu | `test-A` | Mọi query, cursor và local cache phải partition theo account |
| Account khác | `test-B` | Dùng kiểm không lộ dữ liệu khi chuyển phiên |
| Số báo cáo thuộc query A ở snapshot ban đầu | **25.000** | Giá trị synthetic, không phải dữ liệu production |
| Kích thước trang | **50 bản ghi** | Client/server agreement cho ví dụ |
| Thứ tự | `updatedAt DESC, id DESC` | Total ordering khi nhiều bản ghi cùng timestamp |
| ID mẫu | `REP-00001`…`REP-25000` | Stable identity, không dùng vị trí hàng |
| Dòng đang xem khi thử insert | `REP-00120` | Anchor để kiểm scroll position |
| Trang đầu | Tối đa 50 item | Không tải cả 25.000 item vào RAM lúc mở |
| Query filter | `status=OPEN` hoặc `status=ALL` | Cursor/cache key phải gắn query |
| Thumbnail hiển thị | 72 dp Android / 72 pt iOS (giả định thiết kế) | Kích thước layout, **không phải kích thước ảnh gốc** |
| Thumbnail nguồn | 3000 × 2000 pixel | Ảnh thử lớn để phát hiện decode sai |
| Mạng lỗi | HTTP 503 hoặc offline (nhánh riêng) | UI giữ nội dung đã tải và có retry |
| Server có insert mới | ID `REP-25001` | Phát hiện duplicate/skip khi offset paging |

**Chú ý về con số:** 25.000 là tổng item của **một snapshot/query giả định**. Nếu thay filter OPEN/ALL, account hoặc thời điểm snapshot, số bản ghi có thể khác; không tự lấy 25.000 cho mọi query. `REP-00120` chỉ là ID làm anchor, không suy rằng nó ở index 119 nếu sort theo `updatedAt`.

### 2.2. Phép tính trang đầu tiên

Với 25.000 bản ghi và mỗi trang tối đa 50:

\[
\text{Số trang đầy đủ}=\left\lceil\frac{25{,}000}{50}\right\rceil=500.
\]

Trang đầu có tối đa **50 items**, chưa phải 25.000 composables/cells. Nếu client tải toàn bộ 500 trang theo từng request tuần tự chỉ để vẽ màn hình đầu, người dùng sẽ chờ vô lý. Tuy nhiên số request thực tế cũng không nhất thiết đúng 500: có thể cache, refresh, prefetch, retry, filter, server page cap hoặc dataset thay đổi. **500 là phép tính lý thuyết cho một snapshot không đổi**.

### 2.3. Đầu ra UX cần đạt

- Vào màn danh sách: thấy cache cũ hợp lệ ngay (nếu có), hoặc loading/empty state đúng; không bắt mạng có sẵn để cuộn phần đã cache.
- Cuộn gần cuối dữ liệu đã tải: chỉ yêu cầu **trang kế tiếp** theo cursor còn hiệu lực; không gửi nhiều request cùng trang do mỗi hàng xuất hiện trong viewport.
- Refresh: có trạng thái đang làm mới mà không tự xóa list cũ, trừ khi product cố ý đổi scope và phải tránh lộ dữ liệu.
- Một bản ghi cập nhật: hàng tương ứng đổi nội dung, nhưng các hàng khác không bị tạo lại không cần thiết, focus/selection không chuyển sang ID khác.
- Có item mới ở đầu: vị trí người đang đọc không bất ngờ nhảy sang một hàng khác, trừ khi user bấm “Về đầu” hoặc policy chủ động reset.
- Error append: dữ liệu 50/100/150 bản ghi đã tải vẫn xem được; có Retry hữu dụng.
- Thay tài khoản A → B: không hiển thị thumbnail/text A dù chỉ một frame trong B.
- Logout/app background/process recreation: state được giữ/khôi phục theo contract; không vô tình chạy đồng thời nhiều job không cần thiết.

### 2.4. Bảy nhánh thực hành độc lập

| Nhánh | Trường hợp | Kỳ vọng cốt lõi |
|---|---|---|
| **A — List gốc** | 25.000 item, page 50 | Trang đầu không tạo 25.000 views và không tải 500 trang ngay |
| **B — Cuộn sâu** | User tới gần cuối trang 2 | Append trang 3 một lần; không duplicate hoặc runaway prefetch |
| **C — Insert đồng thời** | Server thêm `REP-25001` giữa requests | Cursor ổn định hoặc snapshot policy không bỏ/trùng bản ghi |
| **D — Refresh khi đang đọc** | Viewport đang neo quanh `REP-00120` | Giữ anchor/selection theo ID; không nhảy vô cớ |
| **E — 503 ở append** | Append response HTTP 503 | Giữ trang cũ, hiển thị retry, không báo end of list |
| **F — Ảnh lớn** | 3000×2000 pixel được dùng làm thumbnail 72 dp/pt | Decode/resize/cache hợp lý, không giữ bitmap gốc mọi hàng |
| **G — Account switch** | A logout, B login khi page A đang tải | Không commit/hiển thị dữ liệu A trong B |

Không gộp các nhánh như thể một lần scroll đồng thời có tất cả sự kiện. Từng nhánh dùng fixture/test run riêng; nếu cần kết hợp race nhiều lỗi, viết case riêng với timeline được chỉ rõ.

## 3. Danh sách dài chậm vì điều gì?

### 3.1. Tổng chi phí không chỉ là số dòng

Một khung hình danh sách có nhiều công đoạn:

```text
Dataset / local DB query
  -> pagination and cache
  -> UI state emission
  -> diff / invalidation
  -> create/reuse visible cells
  -> measure and layout
  -> text shaping and image decoding
  -> drawing/compositing
  -> interaction / accessibility
```

Vì vậy có thể có ba kiểu “lag” khác nhau:

- **Lần mở đầu chậm:** API, DB, JSON parse, layout khởi tạo, image load hoặc nhiều expensive computations trên main thread.
- **Cuộn giật:** cell composition/binding nặng, ảnh decode/crop trên main thread, measure lặp, recomposition bất hợp lý, GC/memory pressure, GPU overdraw.
- **Làm mới nhảy/chớp:** identity/key sai, diff xóa rồi add lại, state giữ theo index, UI xóa list trong loading, snapshot update ngoài thứ tự.

Giải pháp tùy bottleneck. Đổi sang lazy list không chữa API sort thiếu index; tăng trang từ 50 lên 500 có thể giảm requests nhưng tăng parse/memory/UI work, làm cuộn giật hơn.

### 3.2. Đơn vị dữ liệu và đơn vị hiển thị phải tách

| Khái niệm | Là gì | Bẫy thường gặp |
|---|---|---|
| Dataset | Tất cả 25.000 reports thuộc scope | Đọc toàn bộ trước khi mở UI |
| Page | Một batch API/DB, ví dụ tối đa 50 records | Coi page index là identity |
| Cache | Data đã lưu ở local memory/DB | Trộn account/filter, mất version |
| Viewport | Những hàng đang thấy trên màn | Giả viewport bằng đúng một page |
| Prefetch window | Vùng gần viewport để tải trước | Prefetch vô hạn, fetch khi chỉ xem trang đầu |
| Virtualization/recycling | Giới hạn công việc view đang hoạt động | Vẫn giữ 25.000 bitmap/VM |
| Stable identity | ID bất biến của record | Dùng array index làm key |
| UI update | Insert/move/update/delete theo ID | Replace cả list như một item |

### 3.3. Vấn đề “lazy” không đảm bảo tiết kiệm toàn bộ RAM

`LazyColumn`/`LazyVStack`/`List` chỉ có thể dựng/measure phần tử theo nhu cầu viewport và cache/prefetch cụ thể của framework. Nếu ViewModel đã tải 25.000 DTO chứa full-resolution images hoặc một blob lớn, memory vẫn cao dù dùng lazy container. Nếu server trả 25.000 rows và view chỉ vẽ 12 rows, chi phí network/parse/sort/copy vẫn tồn tại. **Thiết kế từ data source đến UI**, không chỉ đổi widget.

### 3.4. Frame budget là giới hạn, không phải mục tiêu mỗi hàm

Với màn hình 60 Hz, một frame có khoảng:

\[
T_{60}=\frac{1000}{60}\approx16.67\ \text{ms}.
\]

Với 120 Hz:

\[
T_{120}=\frac{1000}{120}\approx8.33\ \text{ms}.
\]

Đó là **khoảng giữa hai khung hình**, không phải toàn bộ thời gian mà code Compose/SwiftUI được phép sử dụng: main thread còn input handling, animation, layout/render submission, hệ điều hành và tác vụ khác. Không định nghĩa một threshold tuyệt đối cho mọi thiết bị từ các số trên; đo frame pacing/jank bằng công cụ phù hợp và đặt SLO trên **ma trận thiết bị đã chọn**.

## 4. Thiết kế hợp đồng phân trang trước khi tối ưu UI

### 4.1. Không có sort ổn định thì không có paging đáng tin

Giả sử server trả 50 báo cáo theo `updatedAt DESC` nhưng nhiều báo cáo có cùng `updatedAt`. Nếu query DB không có trường tie-breaker, thứ tự các item cùng timestamp có thể đổi giữa lần tải trang. Điều đó gây **trùng hoặc thiếu item**, và vị trí cuộn sẽ khó ổn định. Ví dụ chọn sort:

```sql
ORDER BY updated_at DESC, id DESC
```

ID phải là stable globally unique **trong scope query** và có kiểu/so sánh thống nhất. Nếu `updatedAt` có thể thay đổi khi user sửa report, một record có thể **di chuyển giữa các trang**; keyset cursor giải quyết nhiều lỗi offset nhưng không tự mang lại một snapshot cố định khi dữ liệu liên tục thay đổi. Muốn snapshot nhất quán xuyên nhiều pages cần API hỗ trợ snapshot token/generation, hoặc mô hình event/reconciliation đã định.

### 4.2. Offset/limit paging: đơn giản nhưng dễ dịch chuyển

Một API có thể hỗ trợ:

```http
GET /v1/reports?limit=50&offset=0&sort=updatedAt_desc
GET /v1/reports?limit=50&offset=50&sort=updatedAt_desc
```

Ở snapshot cố định, hai trang tương ứng các vị trí 1–50 và 51–100. Nhưng nếu server **chèn một item mới ở đầu** sau trang 1, item vốn ở vị trí 50 có thể thành vị trí 51, khiến trang 2 bắt đầu bằng item đó lần nữa.

```text
T0: page 1 returns A01..A50
T1: new report X inserted at top
T2: offset=50 returns A50..A99

Problem: A50 duplicated; item coverage changed.
```

Nếu một item bị xóa trước offset, trang 2 có thể bỏ qua một item. Offset đơn giản và phù hợp dataset nhỏ, ít biến động, hoặc queries có snapshot/version pinning, nhưng khi cuộn sâu trên dữ liệu thay đổi liên tục, cần cân nhắc keyset/cursor.

### 4.3. Cursor/keyset pagination với tie-breaker

API gợi ý:

```http
GET /v1/reports?limit=50&status=OPEN
GET /v1/reports?limit=50&status=OPEN&cursor=opaque-cursor-1
```

Response ví dụ:

```json
{
  "items": [
    {
      "id": "REP-00001",
      "updatedAt": "2026-12-01T09:00:00Z",
      "title": "Kiểm tra bơm cấp nước số 2"
    }
  ],
  "nextCursor": "opaque-cursor-2",
  "hasMore": true,
  "snapshotId": "snapshot-debug-001"
}
```

Một page thực có thể có tới 50 items; JSON trên **minh họa schema**, không tự khẳng định 1 item là page đủ. Cursor là opaque token do server tạo, có thể chứa vị trí cuối cùng, sort/query fingerprint và snapshot/version, được ký hoặc xác minh chống giả mạo khi cần. Client **không** đoán token từ page number hay sửa nội dung.

### 4.4. Điều kiện keyset SQL cho sort hai chiều DESC

Với `updated_at DESC, id DESC` và anchor là item cuối trang trước, rows tiếp theo có thể chọn:

```sql
SELECT id, owner_account, title, updated_at
FROM reports
WHERE owner_account = :owner
  AND status = :status
  AND (
    updated_at < :lastUpdatedAt
    OR (
      updated_at = :lastUpdatedAt
      AND id < :lastId
    )
  )
ORDER BY updated_at DESC, id DESC
LIMIT :limit;
```

**Lưu ý dấu so sánh:** do sort DESC, rows sau anchor phải có tuple nhỏ hơn theo thứ tự (updatedAt, id). Nếu sort ASC hoặc mixed order, điều kiện phải đổi tương ứng. Query trên là ví dụ dành cho **các trang tiếp theo**, không thể dùng nguyên cho trang đầu khi chưa có anchor. Các DB và kiểu ID có semantic collation khác nhau; cursor phải dùng đúng representation/index order của server.

### 4.5. Index và query plan

Với bảng lớn theo owner/filter/sort, một index phù hợp **có thể** là:

```sql
CREATE INDEX idx_reports_owner_status_order
ON reports (
  owner_account,
  status,
  updated_at DESC,
  id DESC
);
```

Index này chỉ là **ứng viên thiết kế** cho query ví dụ. Kiểm query planner bằng EXPLAIN/EXPLAIN QUERY PLAN, tính selectivity, số row scans, chi phí insert/update index, collations và việc DB engine hỗ trợ sort/index như thế nào. Truy vấn `status=ALL` dùng index/strategy khác vì không filter một status cụ thể. Không tạo quá nhiều indexes rồi gọi “tối ưu” nếu write performance và disk usage tăng không cần thiết.

### 4.6. Query identity phải gắn với cursor

Cursor dành cho:

```text
owner=test-A
status=OPEN
sort=updatedAt DESC, id DESC
search=""
pageSize=50
snapshot=snapshot-debug-001
```

không được reuse khi đổi owner `test-B`, filter `ALL`, sort `createdAt ASC` hay search query. Trong app có thể dùng một khóa logic:

```text
QueryKey = (
  accountId,
  filter,
  normalizedSearch,
  sortSpec,
  API schema/version
)
```

Server nên xác thực scope của cursor/owner trong API authorization. Client key chỉ giúp tránh lẫn cache; **không thay backend permission check**. Đừng đưa raw user text search vào analytics/cache key được log toàn cục; có thể dùng key nội bộ hoặc mã băm có bảo vệ theo mục đích.

### 4.7. `nextCursor=null`, `hasMore=false` và trang rỗng

Backend contract phải định nghĩa **khi nào hết danh sách**:

- `nextCursor = null` hoặc `hasMore = false` thường biểu thị không còn page tiếp, **theo contract**.
- Page có ít hơn 50 items **không nhất thiết** hết nếu backend page size là “tối đa”, có lọc server-side hoặc pagination continuation.
- Page rỗng nhưng có nextCursor có thể xảy ra khi server lọc/visibility sau pagination; client cần chính sách giới hạn số pages rỗng liên tiếp để tránh vòng lặp.
- Cursor cũ/expired có thể trả 400/409/410 theo API: reset đúng query và rebuild local projection theo policy, không âm thầm xóa offline dirty items.
- `hasMore=true` nhưng `nextCursor` không tiến lên là dữ liệu bất thường, cần cảnh báo/fail-safe thay vì fetch vô hạn.
- Nếu backend trả item trùng IDs giữa pages, client nên dedupe theo stable ID nhưng **vẫn ghi metric lỗi paging**, không dùng dedupe để che dữ liệu bị skip.

### 4.8. Cập nhật đồng thời khi đang phân trang

Keyset có thể tránh trùng item do **chèn ở phía trước anchor** trong một số tình huống, nhưng item đang có sẵn có thể thay `updatedAt` và “nhảy” qua anchor sau refresh. Các lựa chọn:

| Chính sách | Lợi ích | Đánh đổi |
|---|---|---|
| **Snapshot token cố định** | Một lượt paging thấy cùng snapshot | Backend cần snapshot lifetime/storage hoặc versioned reads |
| **Live keyset + reconciliation** | Cập nhật gần real-time | Item có thể move, cần delta/diff và conflict handling |
| **Offset + versioned snapshot** | Đơn giản cho API cũ nếu có snapshot | Offset sâu vẫn có thể chậm, phải quản snapshot |
| **Client refresh toàn query** | Dễ khởi đầu | Vị trí cuộn/state phải giữ, tốn network cho dữ liệu lớn |
| **Change feed/tombstones + paging** | Đồng bộ chính xác hơn | Protocol và local store phức tạp hơn |

Với app có offline edits, phải giữ local pending/dirty reports khi remote refresh; một page server không có ID đó **không** là lệnh xóa bản ghi local. Pagination và đồng bộ thay đổi là hai chính sách liên quan nhưng khác nhau.

### 4.9. Hợp đồng API cần kiểm bằng examples

```text
GET page 1 (A, OPEN, sort desc) -> items 1..50,
  nextCursor=C1, snapshot=S1
GET page 2 (A, OPEN, cursor C1) -> items 51..100,
  nextCursor=C2, snapshot=S1

Change filter to ALL:
  invalidate A+OPEN cursor; start fresh ALL query.

Switch account A -> B:
  cancel/fence pending A requests and UI state;
  use B-specific query and authorization.

Server inserts REP-25001:
  response depends on snapshot/reconciliation policy;
  no silent duplicate/skipped list items.
```

Không ghi literal page1 `1..50` như thể ID có thứ tự tăng: ở đây là **vị trí đã sắp theo sort**, không phải tên ID. Server cần enforce max page size để client không yêu cầu `limit=100000` gây quá tải.

## 5. Mô hình trạng thái tải trang của một màn hình

### 5.1. Tách ba loại loading

Một list có thể có:

```text
refresh: initial load or full query refresh
append:  fetch next page after current tail
prepend: fetch before current head when supported
```

Không dùng một Boolean `isLoading` duy nhất cho mọi thứ. Nếu user đã có 150 items và append thất bại, UI vẫn nên hiển thị 150 items cùng footer retry; nếu initial refresh lỗi khi DB rỗng, cần full-screen error với Retry.

### 5.2. State machine cho append

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Near end && hasMore
    Loading --> Appended: Valid page && next cursor advances
    Loading --> Error: HTTP/parse/DB error
    Loading --> End: hasMore=false
    Appended --> Idle: Commit & render
    Error --> Loading: User retry / backoff allows
    Error --> Idle: Query changed / cancelled
    End --> [*]
```

Đây là mô hình logic; Paging 3 dùng các state và event riêng theo API. UI phải bảo vệ **chỉ một append in-flight cho cùng query/cursor** hoặc có cơ chế coalescing an toàn, không để `onAppear`/`LaunchedEffect` của nhiều cell liên tiếp tạo hàng chục requests.

### 5.3. Loading/empty/error thuộc chính query

| Trạng thái | UI nên làm | Không nên làm |
|---|---|---|
| Initial empty + loading | Skeleton/progress ít gây layout shift | Vẽ 25.000 placeholders |
| Initial empty + 503 | Full-screen error và Retry | Hiện “Không có dữ liệu” |
| Cache có dữ liệu + refresh | Giữ content, có refresh indicator theo UX | Clear list khi bắt đầu request |
| Append loading | Footer progress/hint khi gần cuối | Bật spinner toàn màn |
| Append 503 | Giữ cached pages, footer Retry | Đánh `endReached=true` |
| Query trả empty hợp lệ | Empty state theo filter/account | Lẫn “chưa tải” với “0 records” |
| Cursor exhausted | End of list rõ, không fetch lặp | Gọi nextCursor=null vô hạn |
| Logout/switch owner | Reset/switch state cùng owner scope | Flash item A ở màn B |

### 5.4. Prefetch khoảng bao xa?

Một heuristic là tải trang kế khi viewport còn cách cuối dữ liệu đã tải một **ngưỡng nhỏ** (ví dụ 10 items) hoặc dựa tốc độ cuộn và network latency. Ngưỡng 10 chỉ là fixture, không phải con số tối ưu chung. Cần cân đối:

- Prefetch quá muộn → người dùng chạm cuối và thấy loading.
- Prefetch quá sớm → nhiều request/page và ảnh được tải mà không đọc.
- Prefetch mọi item `onAppear` → request storm.
- Prefetch theo pixel/item nên đo trên màn hình/tablet và tốc độ scroll khác nhau.
- Mạng cellular/battery saver, low memory và background có thể yêu cầu chiến lược nhẹ hơn.
- Nếu người dùng đổi filter/account, cancel/ignore prefetch cũ.

### 5.5. Deduplication ở nhiều ranh giới

Một ID có thể xuất hiện hai lần vì server paging, WebSocket update, Room invalidation hoặc optimistic local item. **Single source of truth** là projection có khóa stable ID trong DB/store; không append blindly hai arrays. Khi nhận dữ liệu trùng:

1. Xác minh owner/query.
2. So identity theo ID.
3. So version/sort key và dirty/outbox state.
4. Merge/update đúng một row.
5. Phát một UI projection theo thứ tự mới.
6. Ghi metric duplicate/cursor inconsistency đã giảm nhạy cảm.

Không dùng `distinctBy(id)` một cách vô điều kiện nếu item sau có revision mới hơn: “giữ bản đầu” có thể khiến UI stale. Quy tắc merge cần version/identity và local edit protection.

## 6. Android Compose: LazyColumn và identity ổn định

### 6.1. `Column + verticalScroll` khác `LazyColumn`

Nếu viết:

```kotlin
@Composable
fun InefficientReportList(reports: List<ReportRow>) {
    Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
        reports.forEach { report ->
            ReportCard(report)
        }
    }
}
```

thì UI thường phải compose/measure toàn bộ children trong column scroll ngay từ đầu. Với vài hàng nhỏ, cách này có thể hợp lý; với 25.000 hàng chứa ảnh và state, nó rất tốn. `LazyColumn` chỉ compose/layout các item cần thiết theo viewport và cơ chế prefetch/cache của framework, phù hợp danh sách dài.

### 6.2. Composable danh sách có key rõ

```kotlin
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

data class ReportRow(
    val id: String,
    val title: String,
    val updatedAtMillis: Long,
    val thumbnailUrl: String?,
    val syncState: String
)

@Composable
fun ReportList(
    reports: List<ReportRow>,
    onOpenReport: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier = modifier.fillMaxSize()) {
        items(
            items = reports,
            key = { report -> report.id }
        ) { report ->
            ReportCard(
                report = report,
                onClick = { onOpenReport(report.id) }
            )
        }
    }
}
```

**Đây là đoạn minh họa UI:** `ReportCard`/imports còn do dự án định nghĩa. Nếu nhiều loại row (headers, ads, footer), keys cần unique **trên toàn danh sách lazy**, không chỉ unique giữa report rows; đặt prefix theo loại, ví dụ `report:REP-00001` và `header:2026-12`. Key nên stable, được Compose lưu được trong SaveableStateRegistry nếu muốn giữ state item qua một số tình huống; kiểu String phù hợp cho ví dụ.

### 6.3. Vì sao không dùng index làm key?

Giả sử list đang hiển thị:

```text
index 0 -> REP-100
index 1 -> REP-099
index 2 -> REP-098
```

Server chèn `REP-101` vào đầu:

```text
index 0 -> REP-101
index 1 -> REP-100
index 2 -> REP-099
index 3 -> REP-098
```

Nếu row state hoặc selection gắn theo index, state của REP-100 có thể bị gán cho REP-101. Key theo stable report ID giúp framework nhận biết item đã move, không phải item mới hoàn toàn, và giảm sai lệch state. Tuy nhiên **stable key không tự ngăn mọi recomposition hay bảo toàn scroll** nếu datasource bị reset/filters đổi; phải kiểm state ownership và scroll policy.

### 6.4. `contentType` cho item khác loại

Trong list chứa hàng báo cáo, tiêu đề nhóm, skeleton và footer, dùng content type khi API/framework hỗ trợ:

```kotlin
sealed interface ReportListItem {
    data class Report(val row: ReportRow) : ReportListItem
    data class Header(val label: String) : ReportListItem
}

@Composable
fun MixedList(items: List<ReportListItem>) {
    LazyColumn {
        items(
            count = items.size,
            key = { index ->
                when (val item = items[index]) {
                    is ReportListItem.Report -> "report:${item.row.id}"
                    is ReportListItem.Header -> "header:${item.label}"
                }
            },
            contentType = { index ->
                when (items[index]) {
                    is ReportListItem.Report -> "report"
                    is ReportListItem.Header -> "header"
                }
            }
        ) { index ->
            when (val item = items[index]) {
                is ReportListItem.Report ->
                    ReportCard(item.row) { /* open item.id */ }
                is ReportListItem.Header ->
                    androidx.compose.material3.Text(item.label)
            }
        }
    }
}
```

Đây là sketch với `ReportCard` callback phù hợp dự án, cần điều chỉnh để build. Không dùng `header:label` nếu hai headers có cùng label; cần một stable group ID. Việc cấp `contentType` có thể giúp khả năng reuse/composition theo loại, nhưng **không thay benchmark**; không phải mọi list đều cần nhiều types.

### 6.5. State của item thuộc đâu?

| State | Nên gắn với | Ví dụ |
|---|---|---|
| Selection | Stable report ID | `selectedIds: Set<String>` |
| Expanded/collapsed | ID hoặc keyed saveable state nếu product cho | Report card mở rộng |
| Input đang sửa | Editor ViewModel/durable draft theo ID | Không mất draft khi row scroll ra khỏi viewport |
| Hover/pressed animation | UI row state transient | Có thể reset khi row dispose |
| Image loading | Image request/cache keyed đúng URL/version/size | Không download lại mọi lần compose |
| Pagination | QueryKey + cursor / PagingData generation | Không gắn vào index cell |
| Error append | Paging load state/query | Không gắn vào hàng cuối đang đổi |

Tránh đặt network request trong thân `ReportCard` mỗi lần compose. Compose có thể recompose nhiều lần; **render function không phải exactly-once execution hook**. Dùng ViewModel/PagingSource/remembered effect với key và cancellation phù hợp.

### 6.6. Stabilize data, không lạm dụng `remember`

- Hoist state lên owner thích hợp; render mỗi row từ immutable model.
- Tránh tạo `List<ReportRow>` mới với toàn objects thay đổi do clock ticks không liên quan.
- Derived values rẻ có thể tính trực tiếp; dùng `remember`/`derivedStateOf` khi profile chứng minh giảm công việc đáng kể, không memoize mọi string đơn giản.
- Không ép mutable data class bị sửa tại chỗ rồi hy vọng Compose tự thấy state change; dùng observable state/immutable snapshots theo kiến trúc.
- Khi chỉ một report đổi, local DB/state transformation nên giữ identity ổn định cho các report khác khi có thể.
- Với Compose Lazy layout, keys và content types giúp framework nhận dạng item; nhưng việc recomposition còn phụ thuộc stability inference, lambda captures và read scopes. **Đo bằng công cụ thay vì coi “stable” là không recompose bao giờ**.

### 6.7. Đừng tạo nested vertical lazy lists không có giới hạn

Một `LazyColumn` bọc nhiều `LazyColumn` cùng hướng cuộn thiếu chiều cao hữu hạn có thể gây layout constraints error hoặc nested scrolling phức tạp. Với headers/sections, ưu tiên một lazy list có nhiều item types hoặc các API section/sticky headers phù hợp; với horizontal carousel trong row, dùng constraints hợp lý. Test màn hình nhỏ, landscape, font scale và accessibility.

### 6.8. Item height và placeholders

Placeholder có chiều cao quá nhỏ so với row thật có thể làm viewport chứa rất nhiều placeholders, khiến paging tải nhiều pages hơn dự kiến để lấp màn hình. Một skeleton giữ **chiều cao gần tương ứng row thật** giúp giảm layout shift và unbounded prefetch. Với nội dung đa dòng, chiều cao có thể thay đổi hợp lệ; cần test scroll anchoring khi ảnh/text đến muộn.

## 7. Android Paging 3, Room và RemoteMediator

### 7.1. Vai trò từng lớp

```mermaid
flowchart LR
    U["Compose LazyColumn"] --> L["LazyPagingItems"]
    L --> P["PagingData from Pager"]
    P --> S["Room PagingSource"]
    P --> M["RemoteMediator"]
    M --> A["Remote API / nextCursor"]
    M --> D["Room transaction"]
    D --> S
    S --> P
```

Trong kiến trúc offline-first, **Room là nguồn dữ liệu quan sát cho UI**, còn `RemoteMediator` phối hợp remote fetch và ghi vào Room. Database invalidation làm `PagingSource` hiện hành bị vô hiệu khi query thay đổi; Pager tạo generation mới theo contract. Cách này giúp UI không hiển thị remote DTO và local rows như hai nguồn tranh quyền, nhưng **không tự bảo đảm merge local DIRTY edits, owner fencing hay pagination cursor đúng**.

### 7.2. Bảng local và khóa ổn định

```kotlin
import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "reports",
    primaryKeys = ["owner", "id"],
    indices = [
        Index(value = ["owner", "status", "updatedAtMillis", "id"])
    ]
)
data class ReportEntity(
    val owner: String,
    val id: String,
    val title: String,
    val status: String,
    val updatedAtMillis: Long,
    val serverRevision: Long,
    val syncState: String,
    val thumbnailUrl: String?
)
```

Ví dụ index trên phục vụ query owner + status + sort, nhưng **không mặc nhiên tốt nhất**: SQLite có thứ tự index riêng và cần xem EXPLAIN QUERY PLAN. Query `status=ALL` cần điều kiện khác thay vì so `status='ALL'` không có trong DB. Local pending/dirty/deleted state phải có policy merge riêng.

### 7.3. Room DAO trả PagingSource

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.paging.PagingSource

@Dao
interface ReportDao {
    @Query(
        """
        SELECT * FROM reports
        WHERE owner = :owner AND status = :status
        ORDER BY updatedAtMillis DESC, id DESC
        """
    )
    fun pageByStatus(
        owner: String,
        status: String
    ): PagingSource<Int, ReportEntity>
}
```

Với ví dụ status OPEN, query sẽ trả cả records đã cache thuộc scope và PagingSource cung cấp windows phù hợp. Room/Paging có thể dùng offset để phân trang **local query**, trong khi remote API dùng keyset cursor; đây không nhất thiết là mâu thuẫn vì DB local cache và remote snapshot có quy mô/consistency policy khác. Nếu local bảng có 25.000 rows, vẫn phải profile query/index. Đừng dùng cùng một PagingSource object cho hai generations; factory tạo mới theo yêu cầu của Pager.

### 7.4. ViewModel khởi tạo Pager theo query

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.flatMapLatest

data class ReportsQuery(
    val owner: String,
    val status: String
)

class ReportsViewModel(
    private val dao: ReportDao,
    private val mediatorFactory:
        (ReportsQuery) -> androidx.paging.RemoteMediator<Int, ReportEntity>
) : ViewModel() {
    private val activeQuery =
        MutableStateFlow(ReportsQuery("test-A", "OPEN"))

    val reports: Flow<PagingData<ReportEntity>> =
        activeQuery.flatMapLatest { query ->
            Pager(
                config = PagingConfig(
                    pageSize = 50,
                    prefetchDistance = 10,
                    enablePlaceholders = false
                ),
                remoteMediator = mediatorFactory(query),
                pagingSourceFactory = {
                    dao.pageByStatus(query.owner, query.status)
                }
            ).flow
        }.cachedIn(viewModelScope)

    fun setQuery(query: ReportsQuery) {
        activeQuery.value = query
    }
}
```

**Giới hạn mẫu:** ViewModel ở trên sử dụng account `test-A` làm giá trị khởi tạo fixture, **không dùng nguyên code để thiết lập auth production**. Trong app thật query phải bắt nguồn từ authenticated session owner, và khi logout/session switch phải reset list và fence remote work theo generation; `flatMapLatest` cancel collector cũ nhưng backend request/DB commit muộn vẫn cần guard tại adapter.

`PagingConfig.pageSize=50` điều khiển PagingSource local load sizing, **không tự ép server API trả chính xác 50**. Mediator phải gửi limit phù hợp API, và server có thể giới hạn page size. `prefetchDistance=10` là lựa chọn ví dụ cần đo trên thiết bị. Nếu dùng Compose/Paging version khác, kiểm API/import/opt-in của môi trường thực.

### 7.5. Compose collect và render PagingData

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.runtime.Composable
import androidx.paging.LoadState
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun ReportsPagingScreen(
    vm: ReportsViewModel,
    onOpen: (String) -> Unit
) {
    val rows = vm.reports.collectAsLazyPagingItems()

    LazyColumn {
        items(
            count = rows.itemCount,
            key = rows.itemKey { row -> "report:${row.id}" },
            contentType = rows.itemContentType { "report" }
        ) { index ->
            val row = rows[index]
            if (row == null) {
                ReportPlaceholder()
            } else {
                ReportCard(
                    report = row.toUi(),
                    onClick = { onOpen(row.id) }
                )
            }
        }
        if (rows.loadState.append is LoadState.Loading) {
            item(key = "footer:loading") {
                AppendProgress()
            }
        }
        if (rows.loadState.append is LoadState.Error) {
            item(key = "footer:error") {
                RetryFooter { rows.retry() }
            }
        }
    }
}
```

Đây là **UI sketch**: `ReportPlaceholder`, `ReportCard`, `AppendProgress`, `RetryFooter` và `toUi()` là phần phải định nghĩa trong dự án. Với `enablePlaceholders=false`, `rows[index]==null` ít khi là placeholder chưa tải theo semantics mong đợi, nhưng xử lý null vẫn tránh crash; muốn placeholders thực, cần itemCount/placeholder size contract và IDs đặc thù. Có thể thêm render `loadState.refresh` initial loading/error/empty state ở ngoài/lồng trong LazyColumn theo UX.

**Phân biệt rõ:** `rows.retry()` thử lại failed load, `rows.refresh()` tạo refresh/invalidation theo semantics Paging (có thể kích hoạt mediator refresh), không thay thế cho nhau. Một append error không nên reset entire query nếu chỉ cần retry page hiện tại.

### 7.6. Source và mediator load states

`CombinedLoadStates` có `refresh/append/prepend` tổng hợp và có thể truy cập `source`/`mediator` riêng. Khi Room load tốt nhưng remote network fail, UI vẫn có cached rows; cần hiển thị stale/network error phù hợp, không chỉ kiểm `rows.itemCount==0`. Phân biệt:

- **Source refresh:** local PagingSource load/invalidation.
- **Mediator refresh:** remote synchronization into DB.
- **Append:** cần fetch trang sau hoặc đọc local data còn chưa hiển thị.
- **Prepend:** nếu feed hỗ trợ load items ở phía trước; một sorted newest-first API có thể không cho prepend theo cách same cursor.
- **End of pagination:** remote hết dữ liệu theo server contract và local paging state; không đánh chỉ vì một request lỗi.

Nếu UI đang hiển thị cache, `refresh LoadState.Loading` không nhất thiết đồng nghĩa xóa list. Hãy test cụ thể với combined/source/mediator error states theo Paging version của dự án.

### 7.7. RemoteMediator phải quản cursor riêng

Với server keyset cursor, cần lưu remote key theo `QueryKey`; có thể là:

```kotlin
data class RemoteCursorState(
    val owner: String,
    val queryKey: String,
    val snapshotId: String?,
    val nextCursor: String?,
    val fullyLoaded: Boolean,
    val lastSuccessEpochMs: Long
)
```

Không lưu một biến singleton `nextCursor` toàn app. Nếu user A đổi từ OPEN sang ALL hoặc logout để B login, key phải khác. Sau process death, nếu muốn resume paging ở vị trí cũ, persisted cursor phải đi cùng dữ liệu và snapshot/query; nếu cursor server expired, phải refresh/restore an toàn, không reuse token sai scope.

### 7.8. RemoteMediator load contract dạng pseudocode

```text
load(REFRESH):
  capture authenticated owner + query generation
  request first remote page with cursor=null
  validate response owner/query/snapshot/schema
  DB transaction:
    re-check owner/generation fence
    reconcile remote rows; preserve offline DIRTY/tombstones
    atomically replace/advance query-specific remote key
    update freshness metadata
  return endOfPaginationReached according server contract

load(APPEND):
  read query-specific cursor from DB
  if fullyLoaded -> endOfPaginationReached=true
  request page with that cursor
  validate query/snapshot and forward cursor progress
  transactionally merge rows and cursor
  return endOfPaginationReached appropriately

load(PREPEND):
  if feed contract has no earlier-items endpoint,
    return endOfPaginationReached=true
  else implement separate backward cursor
```

**Quan trọng:** không dùng `DELETE FROM reports` tất cả rows mỗi lần refresh nếu có offline drafts, partial queries, nhiều accounts hoặc local dirty edits. Nếu cần clear remote projection cho query, chỉ xóa/mark stale các membership rows đã xác nhận thuộc query snapshot, giữ owner/dirty isolation. Remote transaction không thay backend authorization.

### 7.9. `RemoteMediator.initialize()` và refresh policy

Một mediator có thể quyết định `LAUNCH_INITIAL_REFRESH` hay `SKIP_INITIAL_REFRESH` dựa freshness cache đã lưu theo query và policy, nhưng đây không phải nơi cấp quyền. Nếu cache cũ còn dùng được, app có thể hiện rows ngay và refresh sau; nếu fresh theo TTL, có thể tránh network không cần thiết. Dù chọn cách nào, test:

1. Cold start chưa có cache → page đầu tải.
2. Có cache fresh → không gửi remote request không cần thiết.
3. Có cache stale + offline → vẫn đọc rows cache nếu policy cho, hiện stale.
4. Refresh không xóa local dirty drafts.
5. Account/query đổi → không dùng freshness của account/query cũ.

### 7.10. Room invalidation không phải lý do query lại vô hạn

Sau DB transaction, Room có thể invalidate PagingSource để UI nhận snapshot mới. Nếu mediator mỗi lần invalidate lại luôn tự làm full remote fetch không điều kiện, có thể gây load storm. Cần hiểu lifecycle của Pager/RemoteMediator, initialize/refresh policy và cờ đã load/nextCursor. Tương tự, nếu ViewModel tạo `Pager` mới mỗi recomposition do tham số/lambda không ổn định, số requests có thể tăng. Test network call count khi một row update và sau rotation.

### 7.11. Kiểm transaction cùng remote key

Một remote page gồm 50 rows và `nextCursor` mới phải được commit cùng nhau:

```text
transaction:
  verify active account + query generation
  validate all remote rows belong to expected scope
  re-read affected local rows
  merge by ID/version, preserve DIRTY/tombstones
  upsert page rows, update query membership if needed
  advance cursor C1 -> C2 and snapshot metadata
  commit
```

Nếu app bị kill sau row thứ 30 trước khi cursor update, transaction phải rollback hoặc dùng staging/generation có recovery. Không ghi “đã tải trang” trong metadata trước khi lưu rows; nếu cursor đi trước dữ liệu, lần mở sau sẽ **skip vĩnh viễn** một đoạn records. Test low storage, corrupt DTO và cancellation ở giữa commit.

### 7.12. Hạn chế trước khi copy code

Code ở trên là **khung bài học**, không tự đủ để chạy toàn app: thiếu DAO Upsert, local converter, remote API DTO, Retrofit/HTTP errors, RemoteMediator implementation, DI, auth/session fence, DB migration và UI composables. Những phần đó cần cấu hình theo AndroidX Paging/Room/Compose phiên bản dự án. Bài học nhấn mạnh **hợp đồng và invariants**, không hứa có một sample copy-paste duy nhất phù hợp mọi ứng dụng.

## 8. iOS SwiftUI: List, LazyVStack và một controller phân trang

### 8.1. Chọn `List` hay `ScrollView + LazyVStack`?

| Thành phần | Điểm mạnh | Cần kiểm |
|---|---|---|
| SwiftUI `List` | Semantics danh sách, hành vi cuộn, selection/swipe actions theo OS | Style, row lifecycle, scroll APIs, performance theo iOS version |
| `ScrollView + LazyVStack` | Linh hoạt layout, mixed sections/custom spacing | Phải tự thiết kế separators/insets/accessibility/scroll behaviors |
| `VStack` trong ScrollView | Đơn giản cho rất ít rows | Có thể tạo/measure mọi child, không hợp 25.000 cells |
| UIKit `UICollectionView` | Cell reuse, compositional layout, prefetch, diffable snapshots | Quản lý data source/cell lifecycle chính xác |
| UIKit `UITableView` | Mạnh cho list đơn giản, cell reuse và established APIs | Cập nhật batch/diff/height cần quản lý |

Một “lazy” SwiftUI container **không có nghĩa toàn bộ datasource được phân trang**. Nếu ViewModel decode 25.000 ảnh full-res trước khi đưa vào `List`, bộ nhớ vẫn tăng. Cần kiểm data fetch, main actor updates, image decode và measured row composition.

### 8.2. Mô hình dữ liệu Swift và identity

```swift
import Foundation

struct ReportSummary: Identifiable, Codable, Sendable, Equatable {
    let id: String
    let owner: String
    let title: String
    let updatedAt: Date
    let serverRevision: Int64
    let thumbnailURL: URL?
}

struct ReportPage: Sendable {
    let items: [ReportSummary]
    let nextCursor: String?
    let hasMore: Bool
    let snapshotId: String?
}

protocol ReportPageSource: Sendable {
    func page(
        owner: String,
        status: String,
        cursor: String?,
        limit: Int
    ) async throws -> ReportPage
}
```

`ReportPageSource` là protocol để inject HTTP client thật hoặc scripted fake; production implementation phải authenticate user, validate owner/query scope/cursor, map HTTP/JSON và tuân thủ cancellation. URL của thumbnail là data do backend cung cấp, không tự động an toàn để tải: cần hạn chế scheme/host, auth và cache policy nếu ảnh riêng tư.

### 8.3. SwiftUI view model chống duplicate requests

```swift
import Foundation
import Observation

@MainActor
@Observable
final class ReportListModel {
    private let source: any ReportPageSource
    private(set) var items: [ReportSummary] = []
    private(set) var nextCursor: String? = nil
    private(set) var hasMore = true
    private(set) var isLoading = false
    private(set) var errorMessage: String? = nil
    private(set) var queryGeneration: Int = 0

    private var owner: String
    private var status: String

    init(
        owner: String,
        status: String,
        source: any ReportPageSource
    ) {
        self.owner = owner
        self.status = status
        self.source = source
    }

    func reset(owner: String, status: String) {
        queryGeneration += 1
        self.owner = owner
        self.status = status
        items = []
        nextCursor = nil
        hasMore = true
        isLoading = false
        errorMessage = nil
    }

    func loadNext() async {
        guard !isLoading && hasMore else { return }
        isLoading = true
        errorMessage = nil

        let generation = queryGeneration
        let requestOwner = owner
        let requestStatus = status
        let cursor = nextCursor
        defer {
            if queryGeneration == generation {
                isLoading = false
            }
        }

        do {
            let page = try await source.page(
                owner: requestOwner,
                status: requestStatus,
                cursor: cursor,
                limit: 50
            )
            guard !Task.isCancelled,
                  queryGeneration == generation else { return }

            guard !page.hasMore ||
                  (page.nextCursor != nil &&
                   page.nextCursor != cursor) else {
                errorMessage = "CURSOR_NOT_ADVANCING"
                return
            }

            guard page.items.allSatisfy({
                $0.owner == requestOwner && !$0.id.isEmpty
            }) else {
                errorMessage = "INVALID_PAGE_SCOPE"
                return
            }
            var seen = Set(items.map(\.id))
            var unique: [ReportSummary] = []
            for report in page.items {
                if seen.insert(report.id).inserted {
                    unique.append(report)
                }
            }
            items.append(contentsOf: unique)
            nextCursor = page.hasMore ? page.nextCursor : nil
            hasMore = page.hasMore
        } catch is CancellationError {
            // A cancelled load must not report success.
        } catch {
            if queryGeneration == generation {
                errorMessage = "PAGE_LOAD_FAILED"
            }
        }
    }

    func needsMore(after visibleID: String) -> Bool {
        let tailIDs = Set(items.suffix(10).map(\.id))
        return hasMore && !isLoading && tailIDs.contains(visibleID)
    }
}
```

**Mã minh họa giả định Swift với Observation framework** và chỉ xử lý append đơn giản. Nó **không** cập nhật item đã có ID khi backend gửi revision mới, không lưu cache disk, không phân biệt refresh/append errors hay snapshot ID, và `reset` phải được gọi khi owner/filter thay đổi. Một request đang bay của query cũ vẫn có thể hoàn thành nhưng guard generation ngăn mutate state của query mới. Khi chuyển tài khoản thực, auth repository/backend và local DB vẫn phải enforce owner scope, chứ chỉ reset UI chưa đủ.

Điểm tốt: `isLoading=true` được đặt **trước await** trên MainActor để nhiều lời gọi `loadNext()` gần nhau bị coalesce. Actor isolation của Swift đảm bảo không có data race với state thuộc model, nhưng **actor methods reentrant tại await**; guard `queryGeneration` sau await là bắt buộc. Với test production, thêm explicit cancellation của request cũ, error retry policy và kiểm không có nhiều calls cho cùng cursor. `items.map(\.id)` tạo Set từ toàn bộ items mỗi page; với 25.000 records có thể duy trì một `Set<String>` theo generation để giảm công việc O(n) lặp lại, đồng bộ với store.

### 8.4. SwiftUI List dùng identity

```swift
import SwiftUI

struct ReportsListView: View {
    @State var model: ReportListModel
    let openReport: (String) -> Void

    var body: some View {
        List {
            ForEach(model.items) { report in
                Button {
                    openReport(report.id)
                } label: {
                    VStack(alignment: .leading) {
                        Text(report.title)
                            .lineLimit(2)
                        Text(report.id)
                            .font(.caption)
                    }
                }
                .accessibilityIdentifier("report.\(report.id)")
                .onAppear {
                    if model.needsMore(after: report.id) {
                        Task { await model.loadNext() }
                    }
                }
            }
            if model.isLoading {
                ProgressView("Đang tải tiếp")
            }
            if let message = model.errorMessage {
                Button("Thử tải lại") {
                    Task { await model.loadNext() }
                }
                .accessibilityIdentifier("paging.retry")
                .accessibilityHint(message)
            }
        }
        .task {
            if model.items.isEmpty {
                await model.loadNext()
            }
        }
    }
}
```

**Lưu ý quan trọng:** `.onAppear` có thể chạy nhiều lần khi rows tái hiện/đổi viewport và **không phải callback exactly-once**; model single-flight guard là cần thiết. Nếu page đầu rỗng nhưng `hasMore=true`, một lần `.task` có thể không đủ để tải tiếp, hoặc ngược lại việc auto-fetch liên tục có thể tạo vòng lặp; cần chính sách explicit cho empty pages/nextCursor. Với app thật, sẽ không hiển thị raw `report.id` như một phần UX trừ khi người dùng cần, và không dùng raw ID chứa PII làm accessibilityIdentifier/log.

### 8.5. Cập nhật item đã tồn tại thay vì append duplicate

Code append tối giản ở trên bỏ qua item đã có ID. Đó là lựa chọn để minh họa **không nhân item**, nhưng khi server trả revision mới của record đó, cần update/merge:

```swift
func mergeIncoming(
    current: [ReportSummary],
    incoming: [ReportSummary]
) -> [ReportSummary] {
    var byID = Dictionary(
        uniqueKeysWithValues: current.map { ($0.id, $0) }
    )
    for report in incoming {
        if let old = byID[report.id] {
            if report.serverRevision > old.serverRevision {
                byID[report.id] = report
            }
        } else {
            byID[report.id] = report
        }
    }
    return byID.values.sorted {
        if $0.updatedAt == $1.updatedAt {
            return $0.id > $1.id
        }
        return $0.updatedAt > $1.updatedAt
    }
}
```

**Hạn chế minh họa:** hàm trên chỉ merge remote CLEAN records với version cao hơn; **không được dùng nguyên** khi có local DIRTY edits, tombstones, account khác, conflict hoặc snapshot query membership. Nó re-sort toàn bộ list mỗi lần nên với nhiều updates liên tục cần profile/thay bằng indexed store/diff phù hợp. Điểm chính là **merge theo stable ID/revision, không chỉ append mù quáng**.

### 8.6. Một danh sách SwiftUI có thể chậm dù dùng List

Kiểm các yếu tố:

- `ForEach` dùng `id: \.self` trên mutable object/tuple khiến identity đổi khi title thay.
- Mỗi row tạo một networking task khi redraw/onAppear không có gate.
- Toàn list được tạo từ `Array(map)` mới với heavy computed fields ở mỗi body evaluation.
- Ảnh full-res decode vào `UIImage`/`Image` mà không downsample và có 1.000 images cache cùng lúc.
- `GeometryReader`/preference đo mọi row để tính height liên tục.
- Sync DB fetch/JSON decode trên MainActor khi cuộn.
- Animation áp cho toàn 25.000 items vì một change trong query/filter.
- Một timer cập nhật toàn model mỗi giây dù row chỉ cần timestamp rất ít khi.

Hãy đo bằng Instruments và signpost/timeline, không mặc định “SwiftUI chậm hơn UIKit” nếu chưa kiểm data/algorithm khác nhau.

### 8.7. `ScrollViewReader` và neo vị trí cuộn

Trong SwiftUI, có thể dùng `ScrollViewReader` với stable `.id(report.id)` để cuộn tới phần tử mong muốn khi user yêu cầu hoặc khi policy cần restore. Những API scroll position mới thay đổi theo phiên bản iOS, nên xem deployment target và test. **Không gọi `scrollTo(firstID)` vô điều kiện sau mỗi page hoặc mỗi View.body update**; nó tạo bug “nhảy lên đầu” đúng lúc user đang đọc item 120.

Để giữ anchor qua insert, lưu **visible anchor ID + khoảng offset** khi framework/OS API cho phép đo hợp lệ; sau diff/update restore tối thiểu theo policy. Trong SwiftUI, việc đo exact pixel offset phức tạp và API khác theo iOS version; với màn cần kiểm soát chính xác lớn có thể dùng UIKit list/diffable/data source.

## 9. UIKit: diffable data source, cell reuse và prefetch

### 9.1. Khi nào UICollectionView đáng cân nhắc?

Nếu màn hình cần:

- Hàng nghìn cards với nhiều content types và layout bất đối xứng.
- Cell reuse rất cụ thể, image cancellation/prefetch theo index paths.
- Batch updates có animation và scroll position chính xác.
- Selection/multi-select/reordering/swipe actions phức tạp.
- Kiểm soát kích thước/estimated heights để tránh layout jank.

thì `UICollectionView` kết hợp `UICollectionViewDiffableDataSource` là lựa chọn native mạnh. Nhưng UIKit **không tự giải quyết API paging, DB cursor hoặc memory image**; lỗi logic giống SwiftUI vẫn có thể xảy ra.

### 9.2. Diffable snapshot theo stable ID

```swift
import UIKit

enum ReportSection: Hashable {
    case main
}

final class ReportsViewController: UIViewController {
    private var collectionView: UICollectionView!
    private var dataSource:
        UICollectionViewDiffableDataSource<ReportSection, String>!

    func applyReportIDs(_ ids: [String], animated: Bool) {
        var snapshot = NSDiffableDataSourceSnapshot<
            ReportSection, String
        >()
        snapshot.appendSections([.main])
        snapshot.appendItems(ids, toSection: .main)
        dataSource.apply(
            snapshot,
            animatingDifferences: animated
        )
    }
}
```

**Đây là đoạn cấu trúc:** bạn phải tạo collection view/layout, đăng ký cell, cấu hình cell provider và dataSource **trước khi gọi** `applyReportIDs`. ID phải unique trong snapshot; nếu server trả trùng IDs, chuẩn hóa/migrate theo identity policy rồi mới apply, không dùng index làm ItemIdentifier.

### 9.3. ID ổn định chưa đủ cập nhật nội dung cell

Một `NSDiffableDataSourceSnapshot` chứa cùng danh sách IDs với title thay đổi có thể **không tự yêu cầu cell reconfigure** theo cách bạn mong muốn, tùy API/configuration. Sau khi repository cập nhật nội dung, dùng cơ chế reconfigure/reload items phù hợp:

```swift
func refreshChangedReports(
    ids: [String],
    source: UICollectionViewDiffableDataSource<
        ReportSection, String
    >
) {
    var snapshot = source.snapshot()
    let existing = Set(snapshot.itemIdentifiers)
    let changed = ids.filter { existing.contains($0) }
    snapshot.reconfigureItems(changed)
    source.apply(snapshot, animatingDifferences: true)
}
```

`reconfigureItems` yêu cầu iOS version hỗ trợ và cell configuration/provider cập nhật lại nội dung từ store hiện tại; dùng `reloadItems` khi cần lifecycle/layout behavior khác. Không dùng `reloadData()` cho mọi thay đổi nếu đang cố giữ scroll/animation/focus ổn định. Tùy trường hợp nội dung đổi làm row height thay đổi, cần test layout invalidation và scroll anchoring.

### 9.4. Lưu row data theo ID, không tìm bằng index cũ

Ví dụ store:

```swift
final class ReportLookup {
    private(set) var byID: [String: ReportSummary] = [:]

    func replace(_ rows: [ReportSummary]) {
        byID = Dictionary(
            uniqueKeysWithValues: rows.map { ($0.id, $0) }
        )
    }

    func report(id: String) -> ReportSummary? {
        byID[id]
    }
}
```

Nếu cell provider nhận `indexPath` và `itemIdentifier`, dùng **itemIdentifier** để tìm report, không lấy một `array[indexPath.item]` từ snapshot cũ sau khi server insert item đầu list. Đồng thời, store phải được cập nhật **trước** khi apply snapshot. Việc giữ store mutable trên main actor/serialized access tránh data race với callbacks image/network.

### 9.5. Prefetching trong UICollectionView

`UICollectionViewDataSourcePrefetching` cung cấp danh sách `indexPaths` có thể sớm cần. Một quy trình:

```text
collectionView(_:prefetchItemsAt:):
  map indexPaths -> stable report IDs in current snapshot
  ask image loader to prefetch thumbnail at target pixel size
  possibly ask pager to load next page (single-flight)

collectionView(_:cancelPrefetchingForItemsAt:):
  cancel image prefetch requests that are no longer needed,
  unless same image is needed elsewhere
```

**Prefetch là gợi ý, không phải cam kết thứ tự.** System có thể gọi nhiều lần hoặc không gọi; tải trang tiếp cần checkpoint/cursor gate ở repository. Một indexPath cũ có thể trỏ sang ID khác khi diffable snapshot thay; map ID lúc callback và tránh giữ index lâu. Không cancel một shared image download nếu hai visible cells cùng cần ảnh; cache/request loader nên hỗ trợ reference tracking.

### 9.6. Cell reuse là cơ chế cần lifecycle đúng

Trong `prepareForReuse()` hoặc lúc configure cell:

- Reset placeholder, loading badge và error state.
- Cancel/stop image request thuộc **cell này** nếu không còn cần; cập nhật request token/ID.
- Khi ảnh về, chỉ apply nếu cell vẫn đang hiển thị **cùng stable report ID + URL/version/size**.
- Không giữ strong reference tới ViewController từ callback lâu không cần thiết.
- Không gọi API Save/Like trong `cellForItemAt` chỉ vì cell được reuse.
- Hạn chế expensive date formatting/HTML parsing trong cell configure; precompute trên background/format cache phù hợp.

Race kinh điển: cell A cuộn khỏi màn, được reuse cho B, nhưng ảnh tải chậm của A về rồi đặt lên cell B. Stable ID/request token check giúp loại lỗi đó. Cùng vấn đề có thể xảy ra trong SwiftUI khi task image không được cancel/identified đúng.

### 9.7. Batch updates không được chia làm hai nguồn sự thật

Nếu nhận một remote page rồi **vừa** append array UI **vừa** Room/Core Data emit changed rows, diffable datasource có thể apply hai snapshots và tạo duplicates/scroll jumps. Chọn một source-of-truth local projection; UI nhận **một snapshot có thứ tự**, sau đó áp diff. Nếu có optimistic local writes, chúng cũng đi qua cùng store/merge pipeline, không tạo “shadow list” thiếu identity reconciliation.

### 9.8. UIKit và SwiftUI có thể kết hợp

Nếu màn danh sách có yêu cầu scrolling/diff phức tạp nhưng phần còn lại là SwiftUI, có thể bọc UICollectionView bằng `UIViewRepresentable`. Tuy nhiên cần tối giản bridge updates, tránh recreate coordinator/layout/data source mỗi SwiftUI body evaluation, và đồng bộ selection/scroll state. Đây là tradeoff về độ phức tạp, không phải tối ưu hiệu năng tự động.

## 10. Giữ vị trí cuộn và cập nhật giao diện có chủ đích

### 10.1. Cập nhật theo ID, không theo vị trí

Những sự kiện làm thay đổi list:

```text
insert   new report at head
update   title/status of current report
move     report to different sorted position after updatedAt
delete   report becomes tombstone or removed by authorized policy
append   next 50 remote records
refresh  revalidate snapshot/query against server
filter   switch OPEN -> ALL
account  switch test-A -> test-B
```

Không phải sự kiện nào cũng có cùng chính sách scroll:

| Sự kiện | Mục tiêu UX | Điều cần tránh |
|---|---|---|
| Append | Giữ viewport/anchor, thêm rows phía cuối | Jump to top; mất selection |
| Cập nhật nội dung row | Giữ cùng ID đang đọc, cập nhật phần thay đổi | Row local state đổi sang ID khác |
| Insert đầu feed | Có thể hiện badge “N báo cáo mới”; không giật anchor | Auto-scroll khi user đang đọc sâu |
| Delete row gần viewport | Giữ item kế tiếp/anchor hợp lý | Focus biến mất không được chuyển |
| Sort/filter chủ động đổi | Có thể reset về đầu có thông báo/UX rõ | Lặng lẽ dùng cursor/filter cũ |
| Account switch | Reset/switch private data ngay | Flash dữ liệu A trên B |
| Refresh dữ liệu cached | Hiển thị stale/refresh, giữ scroll theo policy | Clear toàn list mỗi request |

### 10.2. Anchor theo ID và offset

Với user đang nhìn `REP-00120` ở vị trí cách mép trên khoảng 12 px (fixture), một chiến lược khôi phục là:

```text
before mutation:
  anchorReportId = REP-00120
  anchorTopOffsetPx = 12
  activeQueryKey = A/OPEN/sort-desc

after mutation:
  if same query and anchor still exists:
      restore anchor row at same visual offset
  else:
      choose nearest surviving neighbor or policy fallback
      never restore A anchor into B account
```

Khi phần tử phía trên được thêm/xóa, framework có thể tự giữ vị trí tương đối nếu keys ổn định. Nếu chủ động scrollTo, cần cẩn trọng tránh **hai cơ chế anchoring đánh nhau**. Với ảnh đến muộn làm thay chiều cao row, nên dùng reserved thumbnail frame và test actual scroll. Không giả mọi framework cung cấp pixel-accurate anchor trong mọi phiên bản; nếu không có, giảm layout shifts và đặt UX fallback.

### 10.3. Compose LazyListState có thể hỗ trợ quan sát viewport

```kotlin
@Composable
fun ReportsWithScrollState(reports: List<ReportRow>) {
    val state = androidx.compose.foundation.lazy.rememberLazyListState()
    LazyColumn(state = state) {
        items(reports, key = { it.id }) { report ->
            ReportCard(report) { /* open detail via injected action */ }
        }
    }
}
```

Trong màn thật, lưu scroll state qua `rememberLazyListState` hoặc cơ chế saveable/navigation state phù hợp. Đừng ghi `state.firstVisibleItemIndex` vào database trên **mọi frame**; có thể đọc bằng `snapshotFlow`/throttling khi thực sự cần event. `firstVisibleItemIndex` là index trong projection hiện tại, **không phải stable identity** cho state bền khi insert/filter/sort. Nếu lưu anchor, lấy ID tương ứng và query scope, cùng offset phù hợp.

### 10.4. Search/filter debounce không được hiển thị nhầm kết quả

Giả sử user nhập:

```text
search "p"  -> request Q1
search "pu" -> request Q2
search "pump" -> request Q3
```

Q3 có thể về trước Q1. UI phải chỉ render results cho query generation đang active, không lấy response Q1 ghi đè results Q3. Dùng `debounce` để giảm calls khi gõ (ví dụ 250–400 ms là số minh họa cần đo), `distinctUntilChanged`, `flatMapLatest`/cancellation + commit-time query fencing. **Cancellation không tự ngăn server side effect hoặc DB commit đã bắt đầu**; guard generation ngay ở transaction/actor boundary. Lịch sử search có thể chứa thông tin nhạy cảm, không log raw query.

### 10.5. Cập nhật realtime và notification badge

Với WebSocket/push “có report mới”, lựa chọn:

- Chèn ngay nếu app có record hợp lệ, owner/query được xác minh, sort consistent.
- Hoặc tăng badge “Có 3 báo cáo mới” và chỉ refresh/chèn khi user chọn để tránh làm giật viewport.
- Nếu chỉ nhận ID từ push, fetch full record theo quyền trước khi hiển thị.
- Đừng coi push delivery là exactly-once: dedupe theo ID/version, sự kiện đến không theo thứ tự.
- Khi app ở background, đừng hứa OS sẽ chạy network/paging ngay; khi foreground, reconcile query theo policy.

### 10.6. Mỗi hàng cập nhật không đồng nghĩa rebuild mọi hàng

Nếu REP-00120 đổi trạng thái OPEN→DONE:

1. Repository commit new state và version trong local store.
2. Query OPEN có thể remove REP-00120; query ALL có thể chỉ đổi badge/sort vị trí.
3. UI diff theo ID; không sử dụng replace toàn dataset như một item.
4. Nếu selection/focus đang ở REP-00120, UX phải quyết định chuyển sang detail, thông báo lọc loại item, hay show a transient row.
5. Test background refresh không hồi sinh OPEN status cũ do response stale.

Không tối ưu bằng cách cho UI tự thay status mà không ghi DB nếu app offline-first có source-of-truth local; khi Room emit snapshot, trạng thái cũ có thể đè UI optimistic state.

## 11. Ảnh, bộ nhớ, disk cache và chi phí của một hàng

### 11.1. Một ảnh 3000 × 2000 pixel không nhỏ chỉ vì widget 72 dp

Fixture có ảnh nguồn **3000 × 2000 px**, giả sử giải mã thành bitmap 4 bytes/pixel (RGBA 8888):

\[
3000\times2000\times4=24{,}000{,}000\text{ bytes}\approx22.9\text{ MiB}.
\]

Nếu giữ 50 bitmap decode full size cùng lúc:

\[
50\times24{,}000{,}000=1{,}200{,}000{,}000\text{ bytes}
\approx1.12\text{ GiB}.
\]

Đây là **ước lượng bộ nhớ pixel thuần, không gồm texture GPU, image object/cache, metadata, alignment, compression hoặc GC**. Một ảnh JPEG trên đĩa chỉ 500 KB vẫn có thể giải mã ra hàng chục MB trong RAM. Mục tiêu là hiểu **thứ gì được decode và giữ lại**, không suy memory consumption thực từ đúng hai phép tính.

### 11.2. Tối ưu thumbnail theo kích thước hiển thị

Giả sử ô thumbnail là 72 dp/pt vuông và màn có mật độ 3 physical pixels trên một đơn vị layout:

\[
72\times3=216\text{ pixel mỗi chiều}.
\]

Một decoded thumbnail 216 × 216 × 4 bytes có:

\[
216\times216\times4=186{,}624\text{ bytes}
\approx182.25\text{ KiB}.
\]

50 thumbnail lý thuyết tiêu tốn:

\[
50\times186{,}624=9{,}331{,}200\text{ bytes}
\approx8.90\text{ MiB}.
\]

**So sánh:** 8.90 MiB pixel cho 50 thumbnails vuông với khoảng 1.12 GiB khi giữ 50 ảnh nguồn full-res; nhưng app thực có thể decode một phần, dùng GPU textures/caches, downsample nhiều kích thước và giữ những images khác, nên **không thể khẳng định tiết kiệm thực đúng tỉ lệ này**. Density 3× là fixture, không phải mọi Android/iPhone/iPad đều như vậy.

### 11.3. Quy trình tải thumbnail đúng

```text
list row becomes eligible for image
  -> lookup memory cache by URL/version/requested size
  -> lookup disk cache if allowed for privacy
  -> request thumbnail derivative or stream source image
  -> decode/downsample off UI thread when possible
  -> cache bounded result
  -> deliver only if row still belongs to same report ID
  -> cancel/deprioritize when row disappears
```

Không download ảnh full resolution cho list nếu backend có thumbnail derivative endpoint phù hợp; để ảnh full-res cho Detail viewer khi user mở. Với ảnh private, cache partition theo account/permission/URL version, áp retention/encryption policy, xóa/ẩn khi logout; **không dùng một public static key** cho thumbnails có signed URLs hoặc content riêng tư.

### 11.4. Android: Coil/Glide và kích thước target

Android image libraries như Coil/Glide cung cấp tải bất đồng bộ, downsample, memory/disk caching và lifecycle awareness khi cấu hình đúng. Một sketch dùng Coil (API/import phụ thuộc major version):

```kotlin
@Composable
fun ReportThumbnail(
    report: ReportRow,
    modifier: Modifier = Modifier
) {
    val density = androidx.compose.ui.platform.LocalDensity.current
    val targetPx = with(density) { 72.dp.roundToPx() }

    AsyncImage(
        model = ImageRequest.Builder(LocalContext.current)
            .data(report.thumbnailUrl)
            .size(targetPx, targetPx)
            .build(),
        contentDescription = "Ảnh báo cáo ${report.id}",
        modifier = modifier.size(72.dp),
        contentScale = ContentScale.Crop
    )
}
```

Đây là code minh họa, cần import `AsyncImage`, `ImageRequest`, `LocalContext`, `ContentScale`, `dp` và kiểm Coil 2/3 API tương ứng. 72 dp là chiều ô vuông giả định; nếu cell thực hiển thị 72 × 48 dp hoặc DPI khác, tính target px theo constraints thực. Trong production **không tự đưa report ID riêng tư vào accessibility description** nếu không phục vụ user; có thể dùng `contentDescription=null` khi ảnh trang trí hoặc mô tả ý nghĩa thực bằng nội dung đã được cho phép.

Khi scroll nhanh, cần kiểm image loader cancel requests của cell đã rời viewport hoặc ngừng apply ảnh sai row; “crossfade” đẹp nhưng có thể tốn frame/memory hơn, nên profile trước khi bật trên toàn list. Nếu URL signed đổi thường xuyên, key/caching phải theo content version hoặc stable authorized resource, không để ảnh thuộc A lộ sang B.

### 11.5. iOS: ImageIO downsample trước khi dựng UIImage

Với ảnh file sandbox synthetic, có thể dùng ImageIO đọc một thumbnail mà không phải decode full-resolution image trước:

```swift
import Foundation
import ImageIO
import CoreGraphics

func downsampleImage(
    fileURL: URL,
    maxPixelDimension: Int
) -> CGImage? {
    guard maxPixelDimension > 0 else { return nil }
    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]
    guard let source = CGImageSourceCreateWithURL(
        fileURL as CFURL,
        sourceOptions as CFDictionary
    ) else { return nil }

    let thumbOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixelDimension
    ]
    return CGImageSourceCreateThumbnailAtIndex(
        source, 0, thumbOptions as CFDictionary
    )
}
```

**Cần test trên phiên bản iOS/Xcode thực:** đây là helper decode từ file URL có quyền truy cập, không phải hoàn chỉnh network image loader. Hãy thực hiện decode/resize off main actor trong pipeline được đồng bộ, đóng/move file đúng lifetime và chỉ cập nhật SwiftUI/UIImageView trên main actor. Với ảnh từ Photo Picker/security-scoped resource, quyền đọc file URL có thể giới hạn lifetime; copy/stage vào app-owned sandbox khi cần theo privacy policy. Cache thumbnail có capacity/eviction; không giữ tất cả `CGImage`/`UIImage` trong mảng toàn app.

### 11.6. Memory pressure và cache budget

Giả sử app định budget cache thumbnail decoded là 32 MiB **theo giả định thiết kế**, còn thumbnail 216 × 216 × 4 ~ 182 KiB:

\[
\left\lfloor\frac{32\times1024\times1024}{186{,}624}\right\rfloor=179.
\]

Nghĩa là **tối đa lý thuyết 179 thumbnail chỉ xét pixel bytes**. Thực tế cần thấp hơn vì metadata, mipmaps, object overhead, GPU và các cache khác. Một chính sách LRU có thể giảm footprint, nhưng tuning phải dựa memory pressure trên thiết bị cũ/chạy đa cửa sổ. Trên iOS xử lý memory warning/context; trên Android dùng trim memory/lifecycle APIs của image loader. **Không ép GC thủ công như giải pháp chính**, không giữ strong references tới Activity/ViewController trong cache singleton.

### 11.7. N+1 requests khi render danh sách

Nếu mỗi report row gọi:

```text
GET /v1/reports/{id}/status
GET /v1/reports/{id}/thumbnail
```

thì 50 rows có thể tạo thêm tới **100 HTTP requests** ngoài page metadata, tùy thiết kế. Tốt hơn có thể đưa status/thumbnail URL vào page DTO, dùng CDN derivative/cache authorized, hoặc batch status endpoint khi cần. Tuy nhiên không nhét ảnh full-resolution base64 vào page JSON. Cân đối server payload, edge cache, auth và request concurrency limits; đo request count thực tế.

### 11.8. Tránh layout shift khi ảnh đến

Giữ vùng thumbnail 72 dp/pt cố định trước khi ảnh xuất hiện. Nếu row height đổi lớn sau khi ảnh tải, viewport có thể nhảy và list đo/đặt lại nhiều lần. Khi text dài hoặc Dynamic Type, row vẫn phải tăng chiều cao cho accessibility, nhưng placeholder nên dự đoán layout hợp lý. Test với thumbnail lỗi/timeout, không để icon hỏng làm row co về 0 height và kích hoạt append cascade.

### 11.9. Prefetch ảnh và trang là hai ngân sách khác nhau

Một màn có thể prefetch trang dữ liệu số 3 nhưng **chưa nên tải 50 ảnh** của trang đó nếu user có thể đổi filter ngay. Thiết kế budget:

| Loại | Trigger | Giới hạn |
|---|---|---|
| Metadata page | Cách tail khoảng N items | Một append/query/cursor, retry/backoff |
| Thumbnail prefetch | Sắp vào viewport | Ưu tiên một số ảnh gần, cancel khi đổi scroll |
| Full-res image | User mở Detail | Một hoặc ít ảnh có mục đích rõ |
| Offline cache download | User bật “Tải để dùng offline” | Quota/disk/battery/network policy |
| Search/filter result | Query đã debounce | Một active query generation |

Không cho prefetch ảnh dùng mọi connection slots khiến request UI ưu tiên cao bị chậm. Với network constrained, hủy/deprioritize lower-priority operations; làm theo policy app/OS chứ không tự giữ background service hoạt động vô thời hạn.

## 12. Đo hiệu năng trước và sau tối ưu

### 12.1. Hỏi đúng câu thay vì tuyên bố “mượt hơn”

Cần có ít nhất một **baseline** và kịch bản tái hiện cố định: thiết bị/API level/iOS version, build profile/release-like, dataset size, page size, thumbnail cache state, connectivity, frame rate, scroll gesture, app background/foreground state. Các metric nên gồm:

| Chỉ số | Cần định nghĩa thế nào? | Vì sao hữu ích |
|---|---|---|
| Time to first meaningful list | Từ mở route tới khi 1 page hiển thị, đo trên build thật | Trải nghiệm tải đầu |
| Time to append visible | Từ trigger prefetch tới row mới có thể xem | Phát hiện thiếu prefetch/network chậm |
| Frame duration p50/p95/p99 | Theo OS device refresh rate và measurement tool | Độ mượt/jank |
| Slow/frozen frames | Định nghĩa theo công cụ/nền tảng và frame pacing | Trải nghiệm cuộn giật |
| Main thread time | CPU/UI work khi scroll | Có blocking DB/decode không |
| Memory footprint | RSS/PSS/heap/GPU/image cache theo tool | OOM/memory pressure |
| Allocations/GC | Bytes/objects và pause | Scroll jank do tạo quá nhiều objects |
| DB query latency | p50/p95 query page/cache window, rows scanned | Index/query bottleneck |
| HTTP requests per 100 items | Theo cache cold/warm và account | Duplicates/prefetch storm |
| Bytes downloaded | Metadata/thumbnail/full image tách | Data usage/cellular |
| Energy/power | Theo công cụ OS và điều kiện test có kiểm soát | Battery/thermal impact |
| UI correctness | Duplicate/skipped IDs, scroll anchor, load states | Không đánh đổi đúng để lấy tốc độ |

Không dùng **mỗi một số FPS trung bình** để chứng minh list mượt: vài frame bị treo 200 ms có thể bị che bởi phần lớn frames tốt. Với dữ liệu ít, p95 không ổn định; chọn kích thước mẫu đủ, warmup, nhiều lần chạy và thống kê rõ.

### 12.2. Android: công cụ theo tầng

| Công cụ | Phù hợp | Giới hạn |
|---|---|---|
| Android Studio Profiler (CPU/memory) | Thread work, allocations, memory usage | Debugger/profiler có overhead |
| Perfetto/System Trace | Scheduling, frame timelines, main/render threads, I/O | Phải diễn giải đúng trace events |
| JankStats/FrameMetrics | Frame pacing/jank trên thiết bị hỗ trợ | Không chỉ ra root cause tất cả trường hợp |
| Jetpack Macrobenchmark | Scroll/startup trên build gần release/profileable | Cần thiết bị test và cấu hình instrumentation |
| Compose Layout Inspector | Recomposition/state/layout insights khi supported | Instrumentation có overhead, version-dependent |
| Room query tracing/EXPLAIN | Query plan/index, scans | Không tự đo GPU/render |
| Network Inspector/OkHttp events | Request count/latency | Không thấy mọi SDK/background protocol |

Từ profiler thấy Main thread block 40 ms trong JSON parse là **một tín hiệu bottleneck**; cần tìm code/path và đưa parse ra background phù hợp. Từ Inspector thấy 100 bitmap loads cho 12 visible rows, kiểm image loader/recomposition/cache thay vì mặc định tăng heap.

### 12.3. Android Macrobenchmark: kịch bản đo

Một benchmark scroll có cấu trúc:

```text
Setup:
  install release-like/profileable app build
  seed test-A dataset=25,000 reports in staging/test database
  reset or specify warm/cold cache state
  set account, filter=OPEN, page size=50

Measure:
  open Reports route
  wait for first page ready
  fling/scroll predetermined sequence
  allow append pages to load by controlled conditions
  record frame timing and startup/scroll phase durations

Repeat:
  warm up + multiple iterations, same device environment
  collect p50/p95/p99, device thermal state and memory
  compare before/after build with identical fixtures
```

Không hardcode `Thread.sleep(3_000)` để “đợi đủ trang” nếu app đã có một test-only readiness signal. Benchmark không nên chạy trên debug build có profiler logging/body dump nặng rồi lấy số đó làm hiệu năng release. Nếu OS task/background network thay đổi giữa iterations, phân tách data/network benchmark khỏi UI-only benchmark.

### 12.4. iOS: Instruments và XCTest performance

| Công cụ | Điều cần xem |
|---|---|
| Instruments Time Profiler | Call trees, main-thread CPU, SwiftUI body/formatter/image decode |
| Instruments Allocations/Leaks | Số allocations, retention cycle, image cache footprint |
| Core Animation / animation performance tools | Frame pacing, render/layout hitches |
| Network/URLSessionTaskMetrics | HTTP, connection reuse, data latency |
| os_signpost/Points of Interest | Time từ page request → decode → local commit → visible |
| XCTest performance measure | Repeated controlled operations, baseline regression |
| Xcode Organizer metrics/production telemetry (nếu có) | Trends thực tế, cần quyền riêng tư và sampling rõ |

Các bộ công cụ có tên/vị trí khác theo Xcode/iOS version; chọn phương pháp được hỗ trợ trong dự án thay vì cố dùng một screenshot hướng dẫn cố định. Profile trên thiết bị thật cho memory/thermal/120 Hz nếu sản phẩm hỗ trợ, không chỉ Simulator.

### 12.5. Signpost theo giai đoạn

Một timeline hữu ích:

```text
UI open list
  0 ms    route activated
  25 ms   local query requested
  50 ms   first cached 50 records available
  75 ms   list first content frame
  120 ms  remote refresh starts
  290 ms  HTTP page response received
  320 ms  decode finished
  345 ms  DB transaction committed
  365 ms  updated list visible
```

**Chỉ là fixture synthetic**, không phải kết quả đo. Từ route open tới first content = **75 ms**; remote refresh từ 120 tới response 290 = **170 ms**; từ response tới local commit = **55 ms**; từ commit tới updated UI = **20 ms**. Không so timestamp từ các clocks khác nhau mà chưa đồng bộ. Hãy lấy start/end markers có cùng source clock khi tính duration; network/data source spans có thể overlap.

### 12.6. Một thí nghiệm A/B có kiểm soát

Thí nghiệm: **A: render full-resolution bitmap trong mỗi row**; **B: downsample thumbnail theo target size, giữ cùng data/backend/screen**.

Đo:

1. Peak process memory trong 10 lượt scroll giống nhau.
2. p95/p99 frame times và số long frames.
3. Image cache hits/misses, download bytes và decode time.
4. Vị trí scroll/selection có giữ nguyên khi ảnh đến?
5. Visual quality trên thiết bị 1×/2×/3×.
6. Accessibility và nội dung placeholder khi ảnh không tải.

Không so “B nhanh hơn 40%” trước khi đo; tỷ lệ memory pixel theoretical không đồng nghĩa memory toàn app giảm tương ứng. Nhiệt độ pin, background apps, cold/warm cache và build optimization có thể thay đổi kết quả.

### 12.7. Chi phí ổn định của refresh

Refresh toàn query có thể:

- Tạo network GET nhiều lần do screen re-entries.
- Rebuild 25.000 objects mới dù chỉ 2 rows đổi.
- Thay toàn bộ snapshot khiến diff mất lợi thế.
- Tự set scroll index=0.
- Trigger image reload cho URLs không đổi.
- Gây DB full table write/invalidation nếu upsert mọi row vô điều kiện.

Phân loại bottleneck theo số records **changed** so với **loaded**, và trace DB write count/observer emissions. Một implementation tốt có thể chỉ update row thay đổi, nhưng các trường hợp server sort move/tombstone/query membership vẫn phải phản ánh đầy đủ.

### 12.8. Kết quả kiểm cần theo ma trận thiết bị

Không có một target frame time/MB chung an toàn cho mọi app. Ví dụ thiết bị cấu hình thấp 60 Hz, flagship 120 Hz, tablet màn lớn và máy đang nhiệt cao có các bottleneck khác nhau. Đặt tiêu chí nghiệm thu theo:

- Thời gian mở màn/append phân vị (p95) ở network fixture rõ.
- Mức memory tối đa trên nhóm thiết bị mục tiêu so với OS limits.
- Tỷ lệ frames quá deadline của refresh rate tương ứng.
- Không crash/OOM/ANR, không mất dữ liệu offline.
- Không duplicates/skips, scroll jump ngoài contract.
- Network bytes/CPU/energy theo tần suất sử dụng thật.
- Accessibility khi font lớn/màn hình nhỏ/screen reader đang chạy.

Nếu một optimization tăng tốc trên flagship nhưng gây OOM trên thiết bị cũ, chưa thể gọi đó là cải thiện chung. Đánh giá correctness trước và performance sau với phương pháp đo có thể lặp.

## 13. Lifecycle, tác vụ nền và việc hủy tải

### 13.1. Khi màn hình biến mất

Nếu user rời list, tùy policy:

- Cancel/deprioritize prefetch thumbnails không cần thiết.
- Hủy collection UI của PagingData/async stream theo lifecycle.
- Giữ pending local outbox/worker có nghĩa vụ đồng bộ bền, **không hủy chỉ vì màn hình đóng**.
- Không giữ Activity/ViewController trong request listener/cache singleton.
- Tái sử dụng cache/paging generation hợp lý khi quay lại nhưng không trộn account/query.

**UI scrolling task** và **durable background sync job** khác nhau. Một request GET prefetch có thể hủy khi view mất; một POST đã commit local outbox cần recovery và idempotency theo OS scheduling.

### 13.2. Android configuration change và process death

Với Compose:

- `rememberLazyListState`/SavedStateHandle giúp giữ state nhỏ trong phạm vi được OS hỗ trợ; không dùng để lưu 25.000 DTO.
- ViewModel có thể sống qua Activity rotation nhưng không chắc sống qua process death.
- PagingData đã `cachedIn(viewModelScope)` giúp reuse generation trong vòng đời ViewModel, không là persistent disk cache.
- Room/file-backed DB và query-specific cursor/metadata mới có thể phục hồi sau process death.
- Logout đổi session owner phải fence/refuse late writes và thay list trước khi render B.

Test rotation và process death riêng; “rotation PASS” không chứng minh app cold start offline vẫn hiện cache đúng.

### 13.3. SwiftUI view lifetime và Task cancellation

SwiftUI có thể tái tạo view bodies và gọi `onAppear` nhiều lần; các `Task` nên được giữ/scope hoặc dùng `.task(id:)` đúng khi query thay đổi. Khi view disappear hoặc owner/filter đổi, cần cancellation và generation checks. Một `@Observable` model có thể được giữ bởi parent với `@State`/DI; nếu tạo mới trong body mỗi render, pagination state sẽ reset. Test memory leak và multiple network requests khi pop/push list.

### 13.4. Khi device offline hoặc OS trì hoãn background

Danh sách đã cache vẫn xem được theo offline policy; append cần mạng thì hiển thị retry/pending và không clear rows. WorkManager/BGTaskScheduler có thể trì hoãn công việc nền theo power/network constraints; đừng hiển thị “sẽ tải trang tiếp trong 5 giây” như OS guarantee. Refresh khi foreground được kiểm tra dựa freshness, không tự tải lại 500 pages vì một callback kết nối.

### 13.5. Rate limit và backpressure

Khi scroll nhanh, client có thể nhận HTTP 429. Đặt guard:

1. Một append cho cùng cursor/query.
2. Max in-flight image requests theo budget.
3. Retry-After/backoff/jitter nếu server trả.
4. User refresh ưu tiên so với prefetch không cấp thiết.
5. Hủy requests từ query cũ; không chuyển token account B sang tải A.
6. Không dùng unlimited coroutine Task launches trong cell.

Tăng `pageSize` chỉ để giảm 429 có thể làm mỗi response nặng hơn và UI memory tăng; cần xem root cause và API capacity.

## 14. Kiểm thử policy phân trang mà không cần dựng UI

### 14.1. Đưa quy tắc ra khỏi widget

Một bộ quy tắc thuần nên quyết định:

- Có được fetch page tiếp khi `hasMore=false` không?
- Có cho fetch nữa nếu cùng `QueryKey+cursor` đang in-flight không?
- Cursor response có tiến hay lặp? Next cursor hết chưa?
- Có đúng owner/filter/snapshot không?
- Item IDs có trùng và revisions có giảm không?
- Late response từ query generation cũ được bỏ qua ở đâu?
- Append error nên giữ data/state gì?

Kiểm các mệnh đề này bằng Kotlin JUnit/Swift XCTest với fake data nhanh hơn và ít flaky hơn UI automation. Nhưng sau đó vẫn cần UI/integration test chứng minh widget/pager dùng đúng reducer.

### 14.2. Một pure policy nhỏ bằng Kotlin

```kotlin
data class PageBoundary(
    val queryKey: String,
    val cursor: String?,
    val hasMore: Boolean,
    val loading: Boolean
)

sealed interface PageDecision {
    data class Fetch(val cursor: String?) : PageDecision
    data object EndReached : PageDecision
    data object AlreadyLoading : PageDecision
}

fun shouldLoadNext(boundary: PageBoundary): PageDecision =
    when {
        !boundary.hasMore -> PageDecision.EndReached
        boundary.loading -> PageDecision.AlreadyLoading
        else -> PageDecision.Fetch(boundary.cursor)
    }

data class PageResponseMeta(
    val owner: String,
    val queryKey: String,
    val requestCursor: String?,
    val nextCursor: String?,
    val hasMore: Boolean
)

fun pageAdvances(
    expectedOwner: String,
    expectedQuery: String,
    page: PageResponseMeta
): Boolean =
    page.owner == expectedOwner &&
    page.queryKey == expectedQuery &&
    (!page.hasMore ||
        (page.nextCursor != null &&
         page.nextCursor != page.requestCursor))
```

Hàm này kiểm **một số bất biến cơ bản**, không phải full cursor validator: server có thể trả token khác nhưng trỏ cùng dữ liệu (cycle C1→C2→C1), hoặc nextCursor hết nhưng page có dữ liệu malformed. Production cần theo dõi cursor history/generation/snapshot, max empty-page count và validate dữ liệu trước DB commit.

### 14.3. Kotlin JUnit cases

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PagePolicyTest {
    @Test
    fun noFetchAfterEndReached() {
        val result = shouldLoadNext(
            PageBoundary("A:OPEN", null, false, false)
        )
        assertEquals(PageDecision.EndReached, result)
    }

    @Test
    fun duplicateInFlightLoadIsBlocked() {
        val result = shouldLoadNext(
            PageBoundary("A:OPEN", "C1", true, true)
        )
        assertEquals(PageDecision.AlreadyLoading, result)
    }

    @Test
    fun nextCursorMustAdvance() {
        assertFalse(pageAdvances(
            expectedOwner = "test-A",
            expectedQuery = "A:OPEN",
            page = PageResponseMeta(
                owner = "test-A", queryKey = "A:OPEN",
                requestCursor = "C1",
                nextCursor = "C1",
                hasMore = true
            )
        ))
    }

    @Test
    fun wrongAccountPageIsRejected() {
        assertFalse(pageAdvances(
            "test-A", "A:OPEN",
            PageResponseMeta(
                "test-B", "A:OPEN", "C1", "C2", true
            )
        ))
    }

    @Test
    fun validNextCursorAccepted() {
        assertTrue(pageAdvances(
            "test-A", "A:OPEN",
            PageResponseMeta(
                "test-A", "A:OPEN", "C1", "C2", true
            )
        ))
    }
}
```

Các tests chưa chạy trong bài viết. Chúng chứng minh rules khi được thực thi, **không chứng minh** Room transaction, HTTP adapter cursor hay frame performance. Test thực nên có request count assertions và race ordering dưới controlled fake, không chỉ check Boolean.

### 14.4. Test race với controllable network gate

```text
Given: query A/OPEN, nextCursor=C1, 50 items.
When: first append starts -> fake network holds response.
And: viewport triggers loadNext five more times.
Then: one HTTP append is active for C1.

When: user switches to query A/ALL.
And: fake releases old C1 response with 50 OPEN rows.
Then: ALL list does not gain those OPEN rows;
      old C1 is not stored as ALL cursor.
```

Với Android có thể dùng `CompletableDeferred` và `runTest`; với Swift actor fake có thể dùng checked continuation/test gate. Không sử dụng `Thread.sleep(100)` hoặc `Task.sleep(100_000_000)` như công cụ xác định thứ tự. Test phải có timeout/cleanup để runner không kẹt nếu code fail trước gate release.

### 14.5. Test snapshot và DB transaction

Một remote page có IDs `REP-00051…REP-00100` và nextCursor C2. Tiêm lỗi DB ở record thứ 31:

```text
Start transaction:
  upsert rows 51..80
  injected exception before row 81

Expected:
  rollback all uncommitted rows for this page
  nextCursor remains C1
  freshness timestamp not advanced
  retry can refetch C1 safely
```

Nếu design dùng staging/atomic generation thay full page transaction, expected tương đương từ **góc nhìn UI và recovery**: không hiển thị “fully loaded page 2” khi cursor đã nhảy nhưng rows thiếu. Không test logic này chỉ bằng in-memory fake list và tuyên bố SQLite transaction đã đúng.

### 14.6. Swift XCTest cho policy không phụ thuộc List

```swift
import XCTest

struct CursorState: Equatable {
    let cursor: String?
    let hasMore: Bool
    let loading: Bool
}

func mayLoadNext(_ state: CursorState) -> Bool {
    state.hasMore && !state.loading
}

final class CursorPolicyTests: XCTestCase {
    func testNoMorePages() {
        XCTAssertFalse(mayLoadNext(
            CursorState(cursor: nil, hasMore: false, loading: false)
        ))
    }

    func testDoNotLoadWhileRequestInFlight() {
        XCTAssertFalse(mayLoadNext(
            CursorState(cursor: "C1", hasMore: true, loading: true)
        ))
    }

    func testReadyToAppend() {
        XCTAssertTrue(mayLoadNext(
            CursorState(cursor: "C1", hasMore: true, loading: false)
        ))
    }
}
```

Đây là Swift unit tests thuần, không yêu cầu boot simulator. Test integration của `ReportListModel` phải sử dụng fake `ReportPageSource` có request barrier để kiểm `isLoading` đặt trước await và `queryGeneration` guard sau await. Test XCUITest kiểm user thấy footer loading/retry và không nhảy scroll.

### 14.7. Thử nghiệm property-based

Thay vì chỉ test 25.000 items với fixed sort, sinh dữ liệu:

```text
For all unique IDs within owner/query:
  output contains no duplicate ID

For all adjacent rows i, i+1:
  (updatedAt[i], id[i]) >= (updatedAt[i+1], id[i+1])
  under DESC comparator

For all cursor advances:
  nextCursor cannot reuse a known token without
  explicit reset/snapshot change

For any A and B, A != B:
  response scoped to A must never appear in B projection

For any failed append:
  already committed rows remain viewable
  and hasMore is not silently set false
```

Để property tests có ích, lưu random seed và một minimal failing fixture đã sanitize; không copy dữ liệu người dùng. Với sort time, test timestamps trùng nhau, timestamp bị thiếu/invalid, clock skew và stable ID collations. Benchmark performance riêng, không lạm dụng hàng triệu random cases trong UI test làm CI quá lâu.

## 15. Ma trận kiểm thử tối ưu danh sách, phân trang và cập nhật UI

**80 ca `LST-01…LST-80` dưới đây là test plan, chưa phải tests đã được chạy.** Mỗi ca cần xác định tầng: `UNIT` (reducer/policy), `HTTP_ADAPTER`, `DATABASE`, `ANDROID_UI`, `IOS_UI`, `DEVICE_BENCH` hoặc `BACKEND`. Ghi **PASS** chỉ khi thực thi đúng tầng và có bằng chứng; **FAIL** khi vi phạm; **BLOCKED** nếu thiếu thiết bị/fixture; **N/A** có lý do rõ. Không dùng Unit fake PASS thay cho phép đo frame/memory trên thiết bị thật.

### 15.1. Hợp đồng query, cursor, sort và pagination

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **LST-01** | 25.000 items, page size 50, snapshot cố định | Có 500 pages lý thuyết, không tải tất cả lúc mở | Unit/API |
| **LST-02** | First page request `limit=50` | Tối đa 50 rows, nextCursor theo contract | HTTP adapter |
| **LST-03** | Trang 1–2 không đổi dataset | Không duplicate/skip IDs qua 100 rows | Backend |
| **LST-04** | Two items cùng updatedAt | Tie-break `id DESC` tạo total ordering | DB/API |
| **LST-05** | Insert `REP-25001` vào đầu giữa offset pages | Test phát hiện duplicate A50/skip risk | Offset contract |
| **LST-06** | Cursor/keyset sau insert ở đầu | Không tự duplicate item đã thấy theo snapshot policy | Backend |
| **LST-07** | Row thay updatedAt khi đang scroll | Reconcile move hoặc snapshot pin đúng policy | Backend/domain |
| **LST-08** | Query `OPEN` đổi sang `ALL` | Cursor OPEN không được dùng cho ALL | Query policy |
| **LST-09** | Account `test-A` chuyển `test-B` | Cursor/remote keys/cache partition đúng owner | Security |
| **LST-10** | Có `hasMore=false` | Không append request nữa | Unit |
| **LST-11** | Có `hasMore=true` nhưng cursor lặp C1 | Fail-safe error, không infinite fetch | Unit |
| **LST-12** | Page rỗng vẫn có nextCursor hợp lệ | Tiếp tục/giới hạn theo policy, không sai end | Adapter/unit |
| **LST-13** | Page ít hơn 50 nhưng có nextCursor | Không kết luận hết chỉ dựa size | Domain |
| **LST-14** | Server trả duplicate ID giữa pages | Dedupe và validate revision; metric anomaly | Domain |
| **LST-15** | Cursor expired/invalid | Typed error/restart query theo policy, giữ dirty draft | API/domain |
| **LST-16** | Query deep page có DB index hay không | So query plan/latency trước kết luận optimization | DB bench |

### 15.2. Android Compose/Paging 3 và Room

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **LST-17** | Render 25.000 metadata records | LazyColumn không compose tất cả 25.000 rows ngay | Android UI/trace |
| **LST-18** | Scroll nhanh qua item có image | Không giữ mọi full-res bitmap trong heap | Android device |
| **LST-19** | Insert row vào đầu | Stable ID keys giữ row state/selection đúng | Compose UI |
| **LST-20** | Dùng index key rồi insert | Test minh họa state misbinding và fix stable IDs | Component |
| **LST-21** | Mixed header/report/footer | Keys unique và contentType phù hợp | Compose UI |
| **LST-22** | `PagingData` append 50 rows | Item count/loadState đúng, không duplicate | Paging unit/UI |
| **LST-23** | Append đang loading, trigger nhiều lần | Một remote page load/query/cursor | Paging integration |
| **LST-24** | Append trả HTTP 503 | Cached rows giữ, append Error, retry hữu dụng | Paging UI |
| **LST-25** | Initial load lỗi khi cache empty | Error full-screen, không show “0 reports” | Compose UI |
| **LST-26** | Cached rows và mediator refresh lỗi | UI vẫn hiển thị cache/stale indicator | Paging UI |
| **LST-27** | `PagingSource` invalidate sau DB upsert | Rows đổi theo query, không full UI reset không cần | Room/Paging |
| **LST-28** | Remote page rows insert fail giữa transaction | Cursor/freshness không đi trước rows | Room DB |
| **LST-29** | Refresh với local DIRTY draft | Draft không bị clear bởi remote snapshot | Room/domain |
| **LST-30** | Rotation khi đang scroll | State/cached generation đúng vòng đời | Android device |
| **LST-31** | Process death + reopen offline | DB/cache/remote key phục hồi theo policy | Android device |
| **LST-32** | Logout A rồi B login với Paging stream A còn bay | Không render/commit A vào B | Security |

### 15.3. SwiftUI/UIKit, diffable và scroll anchoring

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **LST-33** | SwiftUI `List` hiện 25.000 items thuộc query | Không render 25.000 rows cùng lúc theo profile | iOS device |
| **LST-34** | `ReportListModel.loadNext()` gọi liên tiếp | `isLoading` gate, không request trùng | Swift unit |
| **LST-35** | SwiftUI `onAppear` gọi lại sau scroll | Không gây append storm | SwiftUI UI |
| **LST-36** | Swift query generation đổi khi request cũ chờ | Late response cũ không mutate new query | Swift concurrency |
| **LST-37** | Item cập nhật revision nhưng ID không đổi | Merge current row, không ignore revision mới | Domain |
| **LST-38** | UIKit diffable có duplicate IDs | Reject/dedupe trước snapshot, không crash | UIKit integration |
| **LST-39** | UIKit row chỉ đổi title | reconfigure/reload đúng IDs, không reload toàn list | UIKit UI |
| **LST-40** | Snapshot reorder vì updatedAt đổi | Selection/focus còn đúng ID | UIKit UI |
| **LST-41** | Cell A reused thành B, ảnh A về muộn | B không hiển thị thumbnail A | UIKit race |
| **LST-42** | UICollectionView prefetch callbacks lặp | Bounded image/page requests, cancel đúng | iOS prefetch |
| **LST-43** | iOS user đang đọc REP-00120, insert đầu | Giữ anchor theo ID/offset hoặc UX badge | iOS UI |
| **LST-44** | SwiftUI `scrollTo` bị gọi mỗi update | Test bắt scroll jump và fix event-driven restore | iOS UI |
| **LST-45** | Large Dynamic Type khiến row cao hơn | Vẫn cuộn/tap/read được, anchor hợp lý | Accessibility |
| **LST-46** | SwiftUI view recreate/pop/push | Không reset pager hoặc tạo nhiều requests ngoài policy | iOS lifecycle |
| **LST-47** | iOS background/foreground, cache stale | State restore, không refresh 500 pages tức thời | iOS lifecycle |
| **LST-48** | UIKit/SwiftUI hybrid bridge snapshot update | Không recreate coordinator và selection không mất | iOS integration |

### 15.4. Ảnh, memory, frame pacing và I/O

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **LST-49** | 3000×2000×4-byte bitmap | Ước tính pixel 24 MB/ảnh (~22.9 MiB) đúng đơn vị | Unit/math |
| **LST-50** | 50 ảnh full-res trong RAM | Phát hiện worst-case ~1.12 GiB pixel, tránh giữ toàn bộ | Memory design |
| **LST-51** | Thumbnail 72 dp/pt ở 3× | Target ~216×216 px, source image được downsample | Image pipeline |
| **LST-52** | 50 decoded thumbnails 216×216×4 | Pixel tổng 9,331,200 bytes (~8.90 MiB) | Unit/math |
| **LST-53** | Image loader URL/version/size cache key | Không reuse ảnh private sai account/content | Security/media |
| **LST-54** | Cell/item đi khỏi viewport | Lower-priority image request cancel/deprioritize | UI/media |
| **LST-55** | Ảnh A về sau cell reuse sang B | Không render ảnh của sai ID | Image race |
| **LST-56** | Thumbnail lỗi/timeout | Placeholder giữ kích thước, không layout collapse | UI |
| **LST-57** | Cache bị memory pressure | Eviction/trim hợp lý, không OOM | Device |
| **LST-58** | 50 rows gây 100 N+1 HTTP requests | Test phát hiện và thay DTO/batch/thumbnail strategy | HTTP perf |
| **LST-59** | Rapid scroll sau image optimization | So p95 frame time/allocations trước-sau cùng device | Bench |
| **LST-60** | Device 60 Hz/120 Hz | Frame deadlines ~16.67/8.33 ms, measure theo refresh rate | Device |
| **LST-61** | Cold vs warm image cache | Báo cáo tách hai kịch bản, không trộn số | Bench |
| **LST-62** | DB query deep page có sort thiếu index | Query plan/latency regression được phát hiện | DB bench |
| **LST-63** | Page metadata lớn/binary embed | Chặn excessive memory/network và giữ UX | Load/perf |
| **LST-64** | Low-memory device + background apps | Không giữ 25.000 views/bitmaps và không crash | Device |

### 15.5. Lỗi mạng, race, offline, bảo mật và báo cáo

| Mã | Điều kiện / hành động | Expected | Tầng |
|---|---|---|---|
| **LST-65** | Scroll gần cuối trang 2 (items 51–100) | Append page 3 khi eligible; một fetch/cursor | End-to-end UI |
| **LST-66** | Append HTTP 503 khi 100 items đã có | Giữ 100 cached items và footer Retry | UI/integration |
| **LST-67** | HTTP 429/Retry-After khi prefetch | Backoff, không retry storm | HTTP/unit |
| **LST-68** | Offline giữa append | Giữ local list, hiển thị pending/offline | UI |
| **LST-69** | Response trang C1 về sau đổi filter | Không commit C1 cho query mới | Concurrency |
| **LST-70** | A logout/B login khi page A đang tải | Không cross-owner cache/thumbnail/UI leakage | Security |
| **LST-71** | Remote update REP-00120 làm move sort | Stable identity, selection vẫn đúng, anchor policy rõ | Domain/UI |
| **LST-72** | Delete item gần viewport | Anchor/focus chuyển hợp lý, không crash | UI |
| **LST-73** | Search Q3 về trước Q1 | Chỉ show Q3, không restore stale response | Race |
| **LST-74** | Insert/update/delete trong DB khi page đang load | Transaction/snapshot không mất rows/remote key | DB integration |
| **LST-75** | Cached page stale và remote network unavailable | Offline list vẫn đọc được theo policy | Offline |
| **LST-76** | WorkManager/BGTask delayed | Không hứa exact pagination/sync deadline | OS/device |
| **LST-77** | Screen reader, keyboard, large text, landscape | List/Retry/footer usable, focus đúng | Accessibility |
| **LST-78** | Test build so benchmark với debug profiler-heavy | Báo cáo build/OS/cache/thermal rõ, không so sai | QA |
| **LST-79** | Unit fake PASS nhưng iOS/Android device chưa chạy | DEVICE=BLOCKED/NOT_RUN; không claim benchmark PASS | QA |
| **LST-80** | Kịch bản 25.000 items, paging 50, insert REP-25001, 503, thumbnail, A→B tách nhánh | Đúng từng branch/invariant, evidence theo tầng | E2E plan |

### 15.6. Cách ưu tiên test khi tài nguyên hạn chế

Rủi ro **mất dữ liệu/lộ tài khoản và pagination sai** nên được kiểm trước: `LST-03…15`, `LST-28…32`, `LST-36…43`, `LST-65…75`. Tiếp theo kiểm user-visible scroll + error `LST-17…27`, `LST-33…48` và media budget `LST-49…58`. Benchmarks `LST-59…64` và release/device matrix vẫn cần bằng chứng trước khi gọi tối ưu thành công. Nếu ứng dụng trả kết quả sai nhưng FPS cao, ưu tiên sửa **correctness** rồi mới tối ưu hiệu năng.

## 16. Bài thực hành: 25.000 báo cáo, phân trang 50 và một lần insert đồng thời

### 16.1. Đề bài

Ứng dụng **Sổ tay hiện trường** có **25.000 báo cáo thuộc một query ban đầu của test-A**, sắp xếp `updatedAt DESC, id DESC`. Mỗi trang remote tối đa 50 items. List dùng thumbnail 72 dp/pt, ảnh nguồn 3000 × 2000 pixel. Người dùng có thể đổi filter OPEN/ALL, xem báo cáo, cuộn tới item `REP-00120`, refresh hoặc logout/login tài khoản khác.

Bạn hãy:

1. Vẽ luồng UI → local cache → remote pager → local transaction → UI update.
2. Chọn offset hoặc cursor và giải thích tradeoff khi server có insert/delete giữa requests.
3. Định nghĩa `QueryKey` theo owner, filter, sort, search và phiên bản API.
4. Viết page contract cho `nextCursor/hasMore/snapshotId`.
5. Dựng Android `LazyColumn`/Paging 3 + Room hoặc SwiftUI `List`/ReportListModel (có thể dùng UIKit diffable).
6. Thiết kế một fake remote page source có gated responses, không dùng Internet.
7. Kiểm số HTTP calls khi user cuộn nhanh chạm ngưỡng prefetch.
8. Kiểm insert đầu list và bảo toàn scroll anchor theo ID.
9. Kiểm append lỗi 503 mà không xóa loaded rows.
10. Kiểm thumbnail downsampling, memory budget và row reuse.
11. Kiểm đổi tài khoản A→B giữa request.
12. Đo một baseline thực trên thiết bị và báo cáo giới hạn, nếu môi trường có thiết bị/benchmark harness.

**Tách các nhánh dưới đây ra các test runs riêng.** Con số trang, frame và memory trong phần tự đối chiếu là số học synthetic; không đánh dấu performance PASS nếu chưa đo.

### 16.2. Fixture cho một snapshot bất biến

```text
Account: test-A
Query: status=OPEN, updatedAt DESC, id DESC
Snapshot: S1
Items: 25,000 (ordered synthetic records)
Page size: 50

Page 1: positions 1..50, nextCursor=C1
Page 2: positions 51..100, nextCursor=C2
Page 3: positions 101..150, nextCursor=C3
...
Page 500: positions 24951..25000, hasMore=false
```

Đây là **chỉ số vị trí trong snapshot**, không phải ID. Trong nhánh này không có concurrent mutation và giả định backend hỗ trợ 50 records/page tới hết; khi cursor snapshot S1 không còn hiệu lực, expected phải theo API expiry policy chứ không cố tải 500 pages.

**Tự đối chiếu:**

\[
\left\lceil25{,}000/50\right\rceil=500\text{ pages}.
\]

Tải ba trang đầu có **150 items**, không phải 25.000; nếu 50 items/page từ 1–3 được trả đủ và không trùng. Không có lý do mặc định để tạo 25.000 row UI hoặc download 25.000 thumbnails.

### 16.3. Nhánh A — first screen và lazy rendering

```text
Given: no local cache and authenticated test-A.
When: open report list.
Then:
  request first page for query A/OPEN,
  render up to 50 loaded items using lazy list,
  compose/bind only viewport plus framework prefetch range,
  no automatic loop loading all 500 pages.
```

Để kiểm **UI thực**: bật counters/trace trong test build cho số row compositions/binds, memory và network calls, đo với viewport cụ thể. Không assert số composables chính xác bằng 12 cho mọi thiết bị: framework có thể precompose/cached items thêm, font scale và cell height khác nhau. Assertion đúng là không **eagerly** dựng toàn bộ 25.000 và không có runaway pages, dựa evidence.

### 16.4. Nhánh B — gần cuối page 2

```text
Given: loaded 100 ordered items (two pages of 50),
  nextCursor=C2, hasMore=true.
When: visible tail approaches prefetch threshold (e.g., 10 items).
Then:
  one append for C2 (unless already in-flight),
  50 new unique items added on valid response,
  nextCursor=C3,
  visible scroll anchor preserved.
```

Nếu user cuộn lên/xuống khiến `onAppear` hoặc Compose prefetch triggered nhiều lần, vẫn chỉ một request đang active cho **cùng query/cursor** theo policy. Ở snapshot này sau page 3 có tổng 150 items, **không cần tính 50+50+50 thành 200**. Một response chứa 50 duplicate IDs không được coi như thêm 50 unique reports.

### 16.5. Nhánh C — server chèn một bản ghi mới

Tại T0, client lấy 50 reports đầu. Tại T1, backend chèn `REP-25001` với `updatedAt` **mới nhất** trong fixture. Tại T2, client tải trang tiếp.

**Với offset:**

```text
T0: A01 A02 ... A49 A50
T1: NEW A01 ... A49 A50 A51 ...
T2: offset 50 -> A50 A51 ... A99

Result: A50 duplicated without reconciliation.
```

**Với keyset/snapshot:** client dùng cursor từ item cuối trang 1 và backend giữ `snapshotId=S1` nếu có, nên trang 2 không tự trùng A50 do chèn ở phía trước. Record mới không xuất hiện trong snapshot S1; app có thể có badge “Có báo cáo mới” và refresh sau. Nếu keyset live không có snapshot pinning, behavior cụ thể phụ thuộc sort/update và server contract; **không tự tuyên bố keyset bảo đảm snapshot consistency trong mọi trường hợp**.

### 16.6. Nhánh D — đang đọc REP-00120

Ở nhánh này, fixture **đặt REP-00120 trong viewport sau khi ít nhất ba pages đã được tải**; không suy vị trí từ chữ số ID. Giả định anchor row REP-00120 cách mép trên 12 px trước khi có update.

```text
Given: active query A/OPEN and anchor REP-00120 (topOffset=12px).
When: remote refresh inserts newest report REP-25001
  at head and updates unrelated report title.
Then:
  report REP-00120 remains the visible identity,
  position remains stable within UX tolerance/policy,
  selection/focus not transferred to a different ID,
  no automatic scrollTo(top).
```

Trong Compose kiểm `LazyListState`/stable keys cùng fixture; trong SwiftUI/iOS đo scroll/anchor bằng API và device test phù hợp; trong UIKit dùng diffable snapshot. Không tuyên bố “exactly 12 px restored” nếu framework không cho phép đo chính xác và product không quy định tolerance.

### 16.7. Nhánh E — HTTP 503 khi append

```text
Given: 100 cached items, nextCursor=C2, hasMore=true.
When: append C2 gets HTTP 503.
Then:
  100 items remain visible;
  appendError=HTTP_503, Retry footer shown;
  nextCursor stays C2, hasMore stays true;
  not an empty list or end-of-pagination.
When: retry later returns valid page C2->C3.
Then: unique items appear once and footer error clears.
```

Không xóa cache chỉ vì append lỗi, không tăng nextCursor trước DB commit và không tự đổi `hasMore=false` để giấu Retry. Với 429/Retry-After, delay theo policy; không trigger tight retry loop do footer recompose.

### 16.8. Nhánh F — thumbnail 3000 × 2000 và target 72 dp/pt

Tự tính theo RGBA 4 bytes/pixel:

| So sánh synthetic | Công thức | Kết quả |
|---|---|---|
| Một ảnh gốc decoded | 3000 × 2000 × 4 | **24.000.000 bytes ≈ 22,9 MiB** |
| 50 ảnh gốc decoded | 50 × 24.000.000 | **1.200.000.000 bytes ≈ 1,12 GiB** |
| Ô 72 dp/pt ở 3× | 72 × 3 | **216 px** mỗi chiều |
| Một thumbnail decoded | 216 × 216 × 4 | **186.624 bytes ≈ 182,25 KiB** |
| 50 thumbnails decoded | 50 × 186.624 | **9.331.200 bytes ≈ 8,90 MiB** |

Đây là **tính toán pixel buffer** để chỉ ra tầm quan trọng của downsampling, không phải dự báo RAM thực. Khi đo, phải kiểm URL/size cache, number of concurrent decode jobs, GPU memory, peak allocations và scroll jank trên test device. Nếu app sử dụng image loader có thumbnail derivative/downsample khác, hãy ghi đúng kích thước thực được giải mã.

### 16.9. Nhánh G — A logout, B login trước khi page A về

```text
T0 A/OPEN append C2 starts under account A generation=17.
T1 A logs out; B logs in generation=18.
T2 response for A/OPEN/C2 is released from test fake.

Expected:
  no A rows/thumbnail URLs/scroll anchor shown on B.
  no A cursor stored as B cursor.
  no A request retried with B authorization.
  A local partition retained/cleared only by explicit privacy policy.
```

Chỉ cancel task ở UI chưa đủ nếu DB commit đã được lên lịch sau cancel; kiểm owner/generation **ngay tại commit** và backend authorization. Nếu B có một report ID trùng với A, compound identity có thể là `(owner,id)`, không map chỉ theo ID toàn cục nếu API chưa bảo đảm global uniqueness.

### 16.10. Biên bản kiểm thử thực hành

```text
LAB: LIST-PAGING-25000
Case ID: LST-__
Build / revision: [actual]
Platform: ANDROID_COMPOSE | IOS_SWIFTUI | IOS_UIKIT | BACKEND
Test layer: UNIT | API | DB | UI | DEVICE_BENCH
Account/query: test-A / OPEN / updatedAt DESC,id DESC
Snapshot: S1 | LIVE
Dataset size / page size: 25,000 / 50
Start cursor / next cursor: [...]
Visible anchor ID + offset: [...]
Image source / decoded target size: [...]
Fault script: [none / insert / HTTP503 / old session]

Expected:
  HTTP request count and scope: [...]
  Loaded IDs/count/order: [...]
  UI load state, anchor, selection: [...]
  Local DB cursor + query owner: [...]
  Frame/memory budget when measured: [...]

Observed:
  request log (opaque IDs only): [...]
  DB projection / duplicate count: [...]
  UI trace / screenshot without user data: [...]
  profile metrics and configuration: [...]

Result: PASS | FAIL | BLOCKED | N/A
Evidence: [sanitized test output, trace, profiler]
Limitations: [fake vs real DB/device/backend]
```

**Không** điền vào mục metrics bằng 16.67 ms hoặc 22.9 MiB như thể đó là số đo thực: đó chỉ là frame interval lý thuyết hoặc pixel-buffer estimate. Khi dùng benchmark thật, luôn lưu device/API, refresh rate, cache cold/warm, build variant, sample count và test fixture.

## 17. Runbook: tìm nguyên nhân danh sách giật, mất hàng hoặc nhảy vị trí

### 17.1. Màn danh sách mở quá chậm

Đi từng bước:

1. Có request/DB query trước khi thấy hàng đầu tiên không? Cache có bị bỏ qua không?
2. API trả bao nhiêu rows/bytes, có vô tình trả cả dataset hoặc full-res image data không?
3. DB query có index theo owner/filter/sort và EXPLAIN đúng không?
4. JSON decoding, date formatting, image decoding có chạy trên main thread/MainActor không?
5. UI có eager `Column/VStack` thay lazy list không?
6. Thumbnail placeholder có kích thước hợp lý hay tạo layout recalculation không?
7. ViewModel/DI có khởi tạo Pager/session mỗi recomposition không?
8. Kết quả đo `time-to-first-content` tách được network, DB và UI phase không?

Ví dụ phát hiện DB query mất 480 ms nhưng layout chỉ 15 ms: sửa index/query, không dành tuần chỉ tối ưu `ReportCard`. Ngược lại, nếu network/DB trả 50 rows sau 70 ms nhưng list xuất hiện ở 1.2 s do decode full images, điều tra image pipeline.

### 17.2. Cuộn giật khi ảnh xuất hiện

| Dấu hiệu | Giả thuyết | Kiểm chứng |
|---|---|---|
| Peak memory tăng liên tục | Full-res decode/cache không có cap | Allocations/heap/decoded image sizes |
| GC pause theo mỗi lần scroll | Tạo/copy objects và bitmap liên tục | Memory profiler/trace |
| Row height nhảy khi ảnh về | Không reserved thumbnail frame | UI layout trace/visual observation |
| Thumbnail của row khác xuất hiện | Async callback từ reused cell/ID cũ | Fake image gate, item ID token |
| Network gọi lại cùng ảnh | Cache key sai, loader recreation | Request count/url-version log sanitized |
| UI thread bận | Image decode/date formatter/JSON parse trên main | Time Profiler/Perfetto |

Sửa bằng cách đo và thay đúng thành phần. Không khóa mọi animation như một “fix performance” nếu tương tác thiết kế cần animation; có thể tắt animation trong benchmarking để phân tích nguyên nhân, rồi bật lại có kiểm soát.

### 17.3. Pagination tải liên tục dù không cuộn

Cần kiểm:

- Placeholder rows có chiều cao quá nhỏ làm viewport luôn “gần cuối”.
- `onAppear`/Compose effect có tạo request nhiều lần cho cùng cursor không.
- `hasMore=true` nhưng server trả page rỗng/cursor lặp, client không phát hiện.
- Local PagingSource invalidation làm mediator/refresh loop.
- `PagingConfig.prefetchDistance` hoặc Swift near-tail threshold quá lớn.
- API page size nhỏ hơn client tưởng; mỗi lần fetch chỉ một phần tử.
- ViewModel/PageSource bị recreate do UI recomposition hoặc page state bị reset.
- Retry 503/429 không có backoff, khiến error footer trigger ngay lập tức.

Đo **HTTP requests per query/cursor** và tổng rows actually added. Nếu 100 requests nhưng chỉ 50 unique items tăng, đây là bug paging/identity hoặc retry loop, không phải user sử dụng nặng.

### 17.4. List xuất hiện trùng hoặc thiếu items

1. Kiểm sort có tie-breaker unique và cùng semantics giữa SQL/API.
2. Kiểm offset paging khi server insert/delete liên tục.
3. Kiểm server snapshot generation/cursor đang giữ đúng.
4. Kiểm IDs có globally unique hay chỉ unique theo owner.
5. Kiểm client dedupe có bỏ version mới hơn vì dùng `distinctBy` giữ first không.
6. Kiểm local DB unique key/upsert transaction/remote key atomicity.
7. Kiểm local DIRTY/delete pending bị remote snapshot xóa/resurrect.
8. Kiểm stale A page bị merge vào B query khi session switch.

Một duplicate hiển thị có thể đến từ **backend trả trùng** hoặc **UI có hai sources** cùng append, không chỉ từ lazy key; trace rows theo stable ID giữa API→DB→UI giúp khoanh đúng.

### 17.5. Scroll cứ nhảy về đầu sau refresh

- Có gọi `scrollToItem(0)`/`scrollTo(top)` không điều kiện không?
- Có tạo mới `LazyListState`/Swift model khi data emit không?
- Có dùng index thay ID khiến framework coi mọi row là item khác không?
- Có thay list trong loading thành empty rồi add lại không?
- Có sort/reload toàn bộ item IDs khi chỉ một field đổi không?
- Có dynamic row heights thay đổi lớn do ảnh không reserved size không?
- Có reset query key hoặc PagingData generation không cần thiết không?
- Với filter/account intentional change, UX có chủ động reset rõ ràng không?

Test cụ thể với anchor `REP-00120` và insert `REP-25001`. Không dùng “cảm giác nhìn vẫn ổn” thay measurement/ID assertion nếu đây là regression rủi ro.

### 17.6. UI nhận dữ liệu account cũ

Đây là lỗi privacy/security:

1. Kiểm session generation/owner ở repository và DB commit.
2. Hủy/fence UI stream cũ khi A logout/B login.
3. Partition cursor/query cache, Room/Core Data queries và thumbnail caches.
4. Kiểm backend authorization từ B tới report A.
5. Không render A snapshot trong B ngay cả frame chuyển tiếp.
6. Kiểm image loader keys không dùng cùng file path nếu ảnh private.
7. Kiểm persisted scroll anchor chỉ được restore khi cùng authenticated query.

Không xử lý bằng cách đơn thuần ẩn màn qua một overlay trong khi data store vẫn trộn scope. Security boundary chính ở backend, client cũng phải tối thiểu hóa rò dữ liệu UI/cache.

### 17.7. Tất cả benchmark “PASS” nhưng người dùng vẫn than giật

Kiểm các điểm:

- Benchmark chạy debug hay release-like, có profiler/debug flags làm lệch?
- Có chạy trên thiết bị giá rẻ/120 Hz/landscape/Dynamic Type lớn không?
- Dataset test có 50 rows quá ít thay vì 25.000?
- Ảnh trong benchmark được warm-cache nhưng user lần đầu đang cold-cache?
- Network test ở local server Wi-Fi nhanh, user thực dùng cellular chập chờn?
- p95/p99 có report hay chỉ FPS trung bình?
- Có đo memory/gc/thermal throttling và 10 phút scroll dài không?
- Có regression về correctness (trùng, nhảy, mất selection) dù frame tốt?

Việc tăng số lượng iterations không tự sửa test fixture không đại diện; cần chia workload theo cold/warm cache, thiết bị/cellular và data variability.

### 17.8. Khi nào không cần Paging 3 hay UIKit diffable?

Nếu danh sách chỉ 20–100 rows và ít thay đổi, một `LazyColumn` với local list hoặc SwiftUI `List` đơn giản có thể đủ. Thêm Pager/RemoteMediator/snapshot infra tăng độ phức tạp, migrations, cursor bugs và thời gian kiểm thử. Chỉ chọn giải pháp phức tạp khi dataset/UX/offline/consistency hoặc benchmark cho thấy cần. Ngược lại, một feed 25.000 reports có thumbnail và live updates thường cần thiết kế paging/identity rõ, không chỉ một `Column.verticalScroll()`.

## 18. Checklist thiết kế và kiểm thử trước khi phát hành

### 18.1. API và dữ liệu

- [ ] Tổng số records, sort, filter, search và page size có hợp đồng rõ.
- [ ] Tất cả pages dùng **total order** có tie-breaker unique và đúng collation/type.
- [ ] Offset paging được dùng chỉ khi tradeoff insert/delete/snapshot phù hợp.
- [ ] Cursor token opaque, được backend kiểm query/account/snapshot/expiry.
- [ ] Server enforce max page size, không cho client tải vô hạn trong một call.
- [ ] `nextCursor` và `hasMore` nhất quán; có guard khi cursor không tiến.
- [ ] Có policy cho empty page, partial page, duplicate IDs và cursor cycles.
- [ ] Snapshot/update concurrency được xử lý theo contract; không giả keyset là snapshot cố định.
- [ ] Local/remote records dùng stable ID và version/sync status.
- [ ] Backend authorization được kiểm độc lập theo owner/report ID.
- [ ] Query/cursor/metadata partition theo owner/filter/search/sort/API version.
- [ ] Room/SQLite/Core Data indexes được đo bằng query plan, không thêm tùy tiện.
- [ ] Page rows và remote cursor/freshness được commit atomically hoặc có staging recovery.
- [ ] Remote refresh không xóa local DIRTY drafts/tombstones hoặc rows ngoài query scope.

### 18.2. Android Compose + Paging

- [ ] Danh sách dài dùng lazy layout thay eager `Column.verticalScroll` khi cần.
- [ ] `items` có key theo stable report ID; mixed rows có unique typed keys.
- [ ] `contentType` được xét nếu list nhiều layout types và measurement cho thấy hữu ích.
- [ ] Selection/expanded/editor state gắn ID hoặc ViewModel đúng lifetime, không gắn index.
- [ ] Không gọi network/side effects trực tiếp mỗi composition của row.
- [ ] Pager scoped theo active authenticated query và cachedIn scope phù hợp.
- [ ] `PagingConfig.pageSize/prefetchDistance/placeholders` được đo trên thiết bị.
- [ ] Room PagingSource dùng index/filter/sort đúng và có tests invalidation.
- [ ] RemoteMediator phân biệt REFRESH/APPEND/PREPEND, lưu remote keys riêng query.
- [ ] Combined/source/mediator LoadStates được test với cache/503/empty.
- [ ] `retry()` và `refresh()` dùng đúng mục đích.
- [ ] `withTransaction`/DB adapter chống cursor advance trước khi rows commit.
- [ ] Không tạo nhiều Pager/remote requests khi recomposition/rotation.
- [ ] System back/navigation giữ scroll khi product yêu cầu; logout không restore private list.

### 18.3. iOS SwiftUI và UIKit

- [ ] Chọn List/LazyVStack/UIKit dựa layout, data volume và measurements.
- [ ] `ForEach` dùng `ReportSummary.id` stable; không dùng index hoặc mutable whole row identity.
- [ ] Model/pager không bị recreate mỗi SwiftUI body evaluation.
- [ ] `loadNext` single-flight, query generation guard sau await.
- [ ] `onAppear`/`.task` không giả callback chỉ một lần.
- [ ] Query đổi làm cancel/fence requests cũ; B không nhìn thấy data A.
- [ ] Error append giữ loaded rows và có Retry; empty khác initial loading.
- [ ] Diffable data source dùng stable unique identifiers, không indexPath làm ID.
- [ ] Content-only changes được reconfigure/reload đúng rows, không full reload mặc định.
- [ ] Cell reuse reset image/selection/error state và kiểm request token.
- [ ] Prefetch callbacks không tạo requests vô hạn và cancel đúng ownership.
- [ ] Scroll anchor/focus/selection được kiểm trên iPhone/iPad và iOS versions hỗ trợ.
- [ ] Swift Concurrency/Observation/actor ownership không leak tasks hoặc race.
- [ ] UIKit/SwiftUI bridge nếu dùng không recreate coordinator/data source liên tục.

### 18.4. Ảnh, memory và accessibility

- [ ] Thumbnail server hoặc client decode đúng pixel target, không giữ ảnh gốc mỗi row.
- [ ] Cache key gồm content identity/version/request size và owner security scope khi cần.
- [ ] Memory/disk cache có capacity, eviction và retention theo privacy policy.
- [ ] Raw images/EXIF không bị log/lưu dư thừa; private cache được xóa/phân vùng đúng logout.
- [ ] Images được hủy/deprioritize khi row mất viewport, không apply ảnh sai reused cell.
- [ ] Placeholder giữ geometry hợp lý, tránh layout shift/phantom prefetch.
- [ ] Download concurrency được giới hạn, không khiến metadata requests bị starve.
- [ ] List usable với text scale lớn, VoiceOver/TalkBack, keyboard/switch access.
- [ ] Selection/focus không mất khi row move/delete/refresh theo UX contract.
- [ ] App xử lý memory pressure mà không crash hoặc giữ toàn bộ bitmap cache.

### 18.5. Lifecycle, mạng và tính nhất quán

- [ ] Cache cũ vẫn xem được khi offline theo policy; append 503 không clear list.
- [ ] HTTP 429/503/backoff/Retry-After không gây retry storm.
- [ ] Mọi request gắn QueryKey/owner/session generation, guard ở commit.
- [ ] Prefetch work khác durable outbox/background sync về lifecycle.
- [ ] Process recreation khôi phục DB/cursor hợp lệ và không resume token sai scope.
- [ ] Logout A→B không flash A thumbnails/text/list/scroll state.
- [ ] Realtime insert/delete/update được merge theo ID/version/tombstone.
- [ ] Các bản ghi có updatedAt thay đổi được resort/reconcile đúng.
- [ ] Loading/empty/error/end states có accessibility text và Retry hữu dụng.

### 18.6. Profiling, benchmarking và báo cáo

- [ ] Có baseline trước tối ưu và cùng dataset/query/network/cache state sau tối ưu.
- [ ] Không benchmark debug body-logging build rồi so trực tiếp với release build.
- [ ] Frame p50/p95/p99, memory, allocations, DB latency, HTTP requests/bytes đều có định nghĩa.
- [ ] Kết quả phân tách 60 Hz/120 Hz, cache cold/warm, thiết bị cũ/mới và thermal conditions.
- [ ] Android Perfetto/Profiler/Macrobenchmark được dùng ở phạm vi phù hợp.
- [ ] iOS Instruments/Time Profiler/Allocations/Core Animation được dùng khi cần.
- [ ] Synthetic memory arithmetic không được báo là đo peak heap thật.
- [ ] Tests `LST-01…LST-80` có evidence theo tầng hoặc BLOCKED/N/A rõ.
- [ ] Security/correctness regression không bị chấp nhận vì “FPS đã tốt”.
- [ ] Test fixtures chỉ chứa synthetic IDs, không dump account/report thật vào CI artifacts.

## 19. Khi cân nhắc giải pháp đa nền tảng

Cùng một hệ thống API/paging contract và domain rules có thể được chia sẻ nếu ứng dụng dùng Kotlin Multiplatform hoặc framework đa nền tảng, nhưng các **điểm đo native** và hành vi thực vẫn cần kiểm:

| Vấn đề | Native Android/iOS | Đa nền tảng |
|---|---|---|
| API cursor/QueryKey/revision | Có thể chia sẻ hợp đồng backend và unit tests | Nên tái dùng test fixtures/API contract |
| Virtualized lists | Compose LazyColumn/Paging, SwiftUI List/UIKit | Recycler/virtualized list của framework cần profiler tương ứng |
| UI diff/identity | Stable keys, UIKit identifiers, SwiftUI Identifiable | KeyExtractor/item identity vẫn bắt buộc |
| Image pipeline | Coil/Glide, ImageIO/UIImage loaders | Plugins/native decode cache vẫn cần device profiling |
| Scroll anchoring | LazyListState/ScrollViewReader/UICollectionView | Framework-specific APIs, verify on both OS |
| DB/offline | Room/SQLite, SwiftData/Core Data | Shared DB hay storage plugin vẫn phải có transaction/query tests |
| Background/lifecycle | WorkManager, BGTaskScheduler | Shared code không thể bảo đảm OS scheduling |
| Benchmarks | Perfetto/Macrobenchmark, Instruments | Vẫn đo trên Android/iOS thật và test device matrix |

**Không chọn framework chỉ theo một số FPS quảng bá.** Hãy thử cùng workload, list complexity, dataset, image quality, accessibility và caching. Một app đa nền tảng có thể tái sử dụng nhiều logic phân trang/merge, nhưng không loại bỏ kiểm tra keyboard, background, image memory, high-refresh display hoặc native permission/security của từng OS.

## 20. Câu hỏi tự kiểm tra

1. Vì sao chuyển từ `Column.verticalScroll` sang `LazyColumn` có thể giúp nhưng không tự giảm chi phí parse 25.000 DTO?
2. Dataset, page, viewport và prefetch window khác nhau thế nào?
3. Với 25.000 records và page size 50, số pages tối thiểu lý thuyết trong một snapshot đủ 50 records/page là bao nhiêu?
4. Tại sao tải page 1 không đồng nghĩa phải tạo 25.000 row composables?
5. Thế nào là stable ID và vì sao index không phải identity đáng tin khi insert đầu list?
6. Vì sao sort theo `updatedAt DESC` cần thêm tie-breaker `id DESC`?
7. Khi server insert một item đầu danh sách giữa offset=0 và offset=50, duplicate có thể xuất hiện như thế nào?
8. Keyset cursor giảm rủi ro offset nhưng tại sao không bảo đảm snapshot consistency nếu `updatedAt` đang đổi?
9. Điều kiện SQL nào dùng cho next page khi sort `updatedAt DESC, id DESC`?
10. Tại sao cần gắn cursor với owner/filter/sort/snapshot và xác minh scope phía backend?
11. Page có 10 items và nextCursor khác null có chắc đã hết không?
12. `hasMore=true` và cursor không tiến có thể tạo lỗi gì?
13. Vì sao dedupe theo ID bằng `distinctBy` giữ item đầu có thể làm mất revision mới?
14. Remote page không có một local DIRTY item có nghĩa client được xóa item đó không?
15. Tại sao page rows và nextCursor nên được commit cùng transaction?
16. Refresh/append/prepend khác nhau trong Paging 3 và UX list?
17. `rows.retry()` và `rows.refresh()` khác nhau thế nào?
18. `RemoteMediator` và `PagingSource` của Room đảm nhận vai trò gì trong offline-first?
19. Khi `PagingSource` invalidate, có nhất thiết phải fetch mọi remote page lại không?
20. Android `LazyColumn.items(key=...)` giúp gì và chưa giải quyết được vấn đề nào?
21. Vì sao không nên gọi HTTP trong thân composable row hoặc mọi `onAppear`?
22. `contentType` trong Compose Lazy list có tác dụng gì đối với nhiều loại item?
23. Trong SwiftUI, `ForEach` dùng stable `Identifiable.id` khác `id: \.self` trên mutable object như thế nào?
24. Tại sao Swift `@MainActor` model vẫn cần kiểm `queryGeneration` sau `await`?
25. UIKit diffable data source cần thêm thao tác gì khi ID giữ nguyên nhưng title đổi?
26. Cell reuse có thể khiến ảnh của hàng A xuất hiện ở hàng B như thế nào?
27. `UICollectionViewDataSourcePrefetching` có cam kết thứ tự/đúng một callback không?
28. Để giữ vị trí REP-00120 khi insert đầu feed, nên lưu anchor theo ID hay theo index?
29. Khi user đổi filter OPEN→ALL, có nên giữ nguyên cursor và scroll state OPEN không?
30. Vì sao 3000×2000 ảnh JPEG có thể chiếm gần 22,9 MiB khi decode RGBA?
31. Một thumbnail 72 dp/pt trên màn 3× ứng với bao nhiêu pixel mỗi chiều?
32. 50 thumbnails 216×216×4 có kích thước pixel-buffer khoảng bao nhiêu MiB?
33. Cache full-res ảnh trong mọi row có thể gây OOM dù list là lazy vì sao?
34. Khi user scroll rất nhanh, prefetch ảnh và prefetch page nên có ngân sách khác nhau thế nào?
35. 60 Hz và 120 Hz có frame interval lần lượt khoảng bao nhiêu ms, và vì sao đó không là “toàn bộ CPU budget”?
36. Frame p95/p99 nói gì mà FPS trung bình có thể che giấu?
37. Khi 100 rows đã cache và append trả HTTP 503, UI và nextCursor phải ra sao?
38. Response trang A về muộn sau khi B login cần được bảo vệ ở những tầng nào?
39. Vì sao test bằng fake page source PASS không chứng minh thumbnail memory/scroll jank trên thiết bị thật?
40. Một báo cáo benchmark nên ghi những môi trường/metrics nào để so hai phiên bản ứng dụng một cách công bằng?

## 21. Kết luận và mô hình tư duy

Tối ưu một danh sách dài không phải là tối ưu một widget đơn lẻ; đó là một **đường ống có nhiều giới hạn**:

```text
API contract + stable sorted cursor
   ↓
bounded page request and retry policy
   ↓
validated owner/query/snapshot
   ↓
local indexed storage + atomic cursor update
   ↓
single-source-of-truth observable projection
   ↓
stable-ID diff / lazy cells / viewport anchoring
   ↓
bounded thumbnail decode and cache
   ↓
frame timing + memory + correctness measurements
```

Ở **Android**, `LazyColumn` cùng stable keys giúp tránh eager UI work, còn Paging 3/Room/RemoteMediator có thể tổ chức dữ liệu remote và cache offline nhất quán khi được cài đặt đúng. Ở **iOS**, `List`/`LazyVStack` với model phân trang/Swift Concurrency hoặc `UICollectionView` diffable/prefetch có thể đáp ứng cùng nhu cầu, nhưng identity, cursor, race và memory vẫn phải được thiết kế cẩn thận.

Trong bài thực hành 25.000 báo cáo và page 50, **500 pages** chỉ là phép tính của một snapshot đủ 50 records/page; user thường chỉ cần vài pages đầu. Nếu server chèn item mới, offset có thể trùng/bỏ hàng; nếu append lỗi 503, các rows đã cache phải còn; nếu người dùng đang đọc `REP-00120`, refresh không được vô cớ đưa về đầu; nếu tài khoản đổi, mọi request/cache/thumbnail/anchor phải theo owner mới. Với thumbnail 3000×2000, phép tính pixel buffer giải thích vì sao downsampling quan trọng, nhưng **chỉ benchmark thật** mới kết luận ứng dụng đã giảm memory và mượt hơn bao nhiêu.

**Bài học cốt lõi:** phân trang để giới hạn lượng dữ liệu, virtualize để giới hạn UI work, dùng stable IDs và transaction để giữ tính đúng, bảo vệ lifecycle/account để tránh race, và đo frame/memory/network trên thiết bị phù hợp. Một danh sách “tối ưu” là danh sách **không bỏ sót hoặc nhân đôi dữ liệu, không làm người dùng mất vị trí/cuộc thao tác, không rò dữ liệu giữa tài khoản và vẫn phản hồi ổn định khi số lượng bản ghi tăng mạnh**.
















