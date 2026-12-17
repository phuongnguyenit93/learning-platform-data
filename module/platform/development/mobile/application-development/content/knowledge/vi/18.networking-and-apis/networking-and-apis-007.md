# Pagination, tải từng phần và tổng hợp dữ liệu danh sách

Một ứng dụng phiếu kiểm tra hiện trường có 50.000 bản ghi. Nếu mỗi lần mở màn hình đều tải đủ 50.000 phiếu, điện thoại sẽ tiêu tốn băng thông, bộ nhớ, năng lượng và thời gian để parse JSON, lưu cache, dựng danh sách. Nếu chỉ tải 20 phiếu đầu, người dùng cuộn xuống sẽ không nhìn thấy phần còn lại. Nếu đồng thời có người ở máy khác sửa, thêm hoặc xóa phiếu, cách lấy “trang kế tiếp” ngây thơ có thể khiến danh sách **lặp phiếu, thiếu phiếu, đảo thứ tự** hoặc hiển thị trạng thái không còn đúng.

**Pagination (phân trang)** là một hợp đồng giữa nguồn dữ liệu và client để lấy tập kết quả theo những phần có giới hạn. **Tải từng phần** gồm điều phối khi nào cần request mới, hiển thị dữ liệu đã có, hủy thao tác không còn cần và xử lý retry. **Tổng hợp dữ liệu danh sách** là công việc ghép các trang, trộn với bản ghi cục bộ hoặc nhiều nguồn, khử trùng lặp, giữ thứ tự, cập nhật theo ID và cung cấp một snapshot nhất quán cho UI.

Bài thuộc chương **API và kết nối mạng** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào chọn giải pháp đa nền tảng. Ví dụ xuyên suốt là màn hình **FieldNotes** có danh sách phiếu kiểm tra, bộ lọc trạng thái đồng bộ, tìm kiếm, ảnh thu nhỏ, kéo để làm mới và truy cập ngoại tuyến. Mục tiêu là người học không chỉ biết gọi API với page=2, mà có thể chứng minh **dữ liệu đúng, trải nghiệm mượt và cách thất bại có kiểm soát**.

> **Phạm vi:** các đoạn mã minh họa bằng HTTP/JSON, Kotlin/Retrofit/Room/Paging 3/Compose và Swift/URLSession/SwiftUI; cần thêm dependencies, database, route và cấu hình SDK của dự án thật. Hành vi cụ thể của thư viện hoặc dịch vụ có thể thay đổi theo phiên bản. Không tự suy ra API của backend hỗ trợ cursor, snapshot, ETag hoặc idempotency nếu hợp đồng chưa quy định. Các dữ liệu, ngày và giới hạn trong bài đều là **giả định thực hành**, không phải kết quả đo hệ thống thực.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích sự khác biệt giữa **phân trang API**, **tải từng phần ở client** và **ảo hóa View trong danh sách**.
2. So sánh **offset/page**, **cursor/keyset** và **snapshot pagination**, chỉ ra rủi ro khi dữ liệu thay đổi giữa hai lượt tải.
3. Đề xuất hợp đồng API gồm **sort ổn định, page size, next cursor, hasMore, ID và lỗi**.
4. Thiết kế state machine cho initial load, append, refresh, retry, empty, offline và end-of-list.
5. Bảo đảm **không tải trùng trang**, không đưa response của truy vấn cũ vào danh sách mới và không tạo vòng lặp cursor.
6. Ghép các trang bằng **ID ổn định**, xử lý duplicate, update, deletion, reorder và việc item xuất hiện ở nhiều nguồn.
7. Thiết kế mô hình **offline-first**: Room/SQLite là nguồn đọc, network pagination cập nhật cache, UI nhận snapshot.
8. Dùng **Android Paging 3**, **PagingSource**, **RemoteMediator**, **PagingDataAdapter** hoặc **Compose LazyPagingItems** đúng trách nhiệm.
9. Triển khai state phân trang cơ bản bằng **Swift async/await và SwiftUI**, có chống request trùng và hủy theo truy vấn.
10. Kiểm thử các chuỗi offset shift, cursor lặp, network timeout, partial failure, cache stale, filter đổi trong lúc append và hạn chế rate limit.
11. Đo latency, request count, duplicate rate, memory và khả năng hoàn thành tác vụ thay vì chỉ đo số item đã tải.

## 2. Ba tầng khác nhau thường bị gộp làm một

### 2.1. Pagination trên máy chủ

Backend định nghĩa cách lấy một phần kết quả từ tập dữ liệu lớn:

~~~http
GET /v1/inspections?limit=20&cursor=eyJzb3J0S2V5Ijo...
Authorization: Bearer <access-token>
Accept: application/json
~~~

Server trả các item và thông tin cho lần truy vấn tiếp theo, theo một thứ tự đã xác định. Client không nên suy rằng **trang thứ 2 là item 21–40 trong một danh sách bất biến** trừ khi API thật sự bảo đảm điều đó.

### 2.2. Incremental loading trong ứng dụng

Client quyết định khi nào cần trang mới: khi danh sách tới gần cuối, khi người dùng yêu cầu Load more, khi refresh hoặc khi quay lại từ offline. Nó cũng cần xử lý:

- Không phát hai request cho cùng một cursor khi scroll/recomposition lặp.
- Hủy hoặc bỏ qua response thuộc bộ lọc cũ.
- Giữ các item đã hiển thị khi append thất bại và cho phép Retry.
- Không coi “server trả về mảng rỗng” luôn là lỗi.
- Chỉ chuyển endReached theo hợp đồng nextCursor/hasMore.
- Không gửi vô hạn request khi cursor không tiến.
- Đảm bảo phân trang không chạy nghiệp vụ Save/Upload nhầm lần.

### 2.3. View virtualization/recycling

**RecyclerView/LazyColumn** trên Android và **List/LazyVStack/UICollectionView** trên iOS giúp giới hạn số View/cell hoặc chi phí dựng nội dung, nhưng **không tự bảo đảm số bản ghi lấy từ mạng nhỏ**. Một màn hình có thể dùng RecyclerView nhưng vẫn request toàn bộ 50.000 bản ghi và giữ hết trong RAM.

~~~mermaid
flowchart TD
    API["API: trả các trang có giới hạn"] --> LOAD["Load controller / PagingSource"]
    LOAD --> CACHE["Repository cache / Room nếu offline-first"]
    CACHE --> STATE["Snapshot, paging stream, loading states"]
    STATE --> VIEW["RecyclerView / LazyColumn / SwiftUI List"]
    VIEW -- "Cuộn gần cuối" --> LOAD
    SYNC["Worker đồng bộ trạng thái"] --> CACHE
~~~

Ba tầng cần được đánh giá riêng. **Tối ưu View** không chữa lỗi tải quá nhiều network; **phân trang API** không tự chữa lỗi View sử dụng bitmap quá lớn; **có cache** không tự bảo đảm sort/dedupe đúng.

## 3. Định nghĩa “trang” và những tham số phải được chốt

Một “trang” có thể là tập **20 kết quả** hoặc phần tiếp theo được xác định bởi một **cursor**. API nên giải thích ít nhất:

| Thuộc tính | Câu hỏi hợp đồng |
|---|---|
| **limit/pageSize** | Số item tối đa một response? Min/max thế nào? |
| **sort** | Sắp theo createdAt, updatedAt, priority? Có tie-breaker không? |
| **filter/query** | Status, project, assignee, search có được cố định xuyên các trang? |
| **position** | page/offset hay cursor/afterKey? |
| **nextCursor/nextLink** | Ai tạo và khi nào null? Có opaque không? |
| **hasMore** | Có trường riêng hay suy từ nextCursor? |
| **ID** | Mỗi item có ID ổn định, duy nhất trong scope nào? |
| **total** | Đếm chính xác, gần đúng hay không trả? Đếm ở thời điểm nào? |
| **snapshot/version** | Các trang cùng snapshot hay đọc tập dữ liệu sống? |
| **deletion** | Item đã xóa được nhận biết bằng tombstone hay refresh toàn bộ? |
| **error** | Timeout, 401/403, 429, 5xx, cursor expired trả thế nào? |
| **scope/quyền** | Cursor có gắn người dùng/tenant/filter, có hạn sử dụng? |

**Quy tắc nền tảng:** mọi trang trong cùng một chuỗi tải phải dùng **cùng sort/filter/account/query identity**. Nếu người dùng đổi bộ lọc từ “Tất cả” sang “Chờ đồng bộ”, client bắt đầu một generation mới, không append response cũ vào danh sách mới.

### 3.1. Ví dụ mô hình dữ liệu

~~~json
{
  "items": [
    {
      "id": "INSP-204",
      "title": "Kiểm tra bơm A",
      "updatedAt": "2026-12-01T08:30:00Z",
      "syncStatus": "synced"
    },
    {
      "id": "INSP-198",
      "title": "Đo áp suất",
      "updatedAt": "2026-12-01T08:00:00Z",
      "syncStatus": "synced"
    }
  ],
  "nextCursor": "opaque-token-from-server",
  "hasMore": true
}
~~~

Đây là ví dụ **hợp đồng giả định**. Cursor là chuỗi opaque: client lưu/truyền lại theo API, **không tách nó ra để tự sửa sort key**, không log nguyên văn khi có thể chứa thông tin nhạy cảm. Tên trường và quyền truy cập phải dựa vào schema backend thật.

### 3.2. Sort phải xác định, không chỉ “mới nhất”

Sort theo updatedAt giảm dần **chưa phải total order** nếu nhiều bản ghi có cùng timestamp. Cần tie-breaker ổn định, ví dụ:

~~~text
ORDER BY updated_at DESC, id DESC
~~~

Nếu timestamp bằng nhau, ID quyết định thứ tự. Server và client phải dùng cùng quy tắc khi so sánh. Trong sản phẩm thật, cần xác định độ chính xác timestamp, collation của ID, timezone, trạng thái null và sự thay đổi thứ tự khi updatedAt của item được cập nhật.

### 3.3. total không phải lúc nào cũng chính xác

Giá trị total có thể là:

- Tổng chính xác tại snapshot của request.
- Số gần đúng để hiển thị “hơn 1.000 kết quả”.
- Không có vì việc đếm tốn chi phí trên tập dữ liệu lớn.
- Có nhưng không cùng thời điểm với các trang khác.

Đừng lấy total=100 rồi coi đã tải 100 item là đủ nếu API đồng thời cho **nextCursor không null**. Cũng đừng hiển thị “100/100” như một tỷ lệ đáng tin khi tổng có thể đổi do server nhận thêm bản ghi.

## 4. Offset/page pagination: dễ triển khai, rủi ro khi dữ liệu biến động

**Offset pagination** thường dùng offset và limit, hoặc page/pageSize rồi dịch sang offset.

~~~http
GET /v1/inspections?limit=3&offset=0
GET /v1/inspections?limit=3&offset=3
GET /v1/inspections?page=3&pageSize=3
~~~

Page có thể là **0-based hoặc 1-based**, tùy hợp đồng. Không tự đoán. Với số lượng lớn, nhiều database phải bỏ qua lượng hàng tương ứng offset, khiến performance kém theo quy mô truy vấn và index thực.

### 4.1. Ví dụ không có thay đổi dữ liệu

~~~text
Sort updatedAt DESC:

Trước:
  [A, B, C, D, E, F, G, H]

GET offset=0 limit=3 -> [A, B, C]
GET offset=3 limit=3 -> [D, E, F]

Ghép -> [A, B, C, D, E, F]
~~~

Nếu tập dữ liệu và thứ tự bất biến, phân trang offset dễ hiểu và hữu ích ở bảng admin, danh sách nhỏ, dữ liệu tĩnh hoặc backend đã có cơ chế snapshot riêng.

### 4.2. Lỗi duplicate khi thêm bản ghi mới

~~~text
Ban đầu:
  [A, B, C, D, E, F]

Client tải offset=0 limit=3:
  [A, B, C]

Server thêm X vào đầu:
  [X, A, B, C, D, E, F]

Client tiếp tục offset=3 limit=3:
  [C, D, E]

Ghép ngây thơ:
  [A, B, C, C, D, E]  <-- C bị trùng
~~~

Dedupe theo ID có thể xóa bản sao C ở UI nhưng **không khôi phục đầy đủ logic snapshot**. Ví dụ X mới không xuất hiện trong những trang client đã đọc; nếu cần nhất quán theo snapshot, backend phải hỗ trợ snapshot/version hoặc client refresh theo chính sách.

### 4.3. Lỗi bỏ sót khi xóa bản ghi

~~~text
Ban đầu:
  [A, B, C, D, E, F]

Client tải offset=0 limit=3:
  [A, B, C]

Server xóa B:
  [A, C, D, E, F]

Client tiếp offset=3 limit=3:
  [E, F]

Ghép:
  [A, B, C, E, F]  <-- D bị bỏ qua, B đã bị xóa
~~~

Offset pagination **không thể bảo đảm không thiếu/trùng** trên danh sách liên tục thay đổi nếu các request đọc các snapshot khác nhau. Giải pháp gồm keyset/cursor, snapshot token, refresh hoặc một số chiến lược incremental sync phù hợp.

### 4.4. Khi nào vẫn dùng offset?

Offset có thể phù hợp khi:

1. Tập dữ liệu nhỏ hoặc tương đối tĩnh.
2. Có nhu cầu **nhảy trực tiếp đến trang N**.
3. Backend/query planner tối ưu offset và khối lượng cho phép.
4. Các thay đổi trong lúc phân trang không nghiêm trọng hoặc có refresh hợp lý.
5. API đã cung cấp snapshot ID cùng offset để giữ các trang nhất quán.

Không nên thay API offset của backend bằng cách tự mã hóa offset thành một “cursor” ở client rồi kỳ vọng lỗi dịch trang biến mất.

## 5. Cursor/keyset pagination: tiếp tục theo một vị trí ổn định

Cursor thường là token do server phát. Một dạng triển khai là **keyset pagination**: tiếp tục từ sort key và tie-breaker của item cuối cùng đã tải.

### 5.1. Ý tưởng keyset với total order

Sort:

~~~sql
ORDER BY updated_at DESC, id DESC
~~~

Request đầu:

~~~sql
SELECT id, title, updated_at
FROM inspections
WHERE account_id = :accountId
ORDER BY updated_at DESC, id DESC
LIMIT :limit;
~~~

Request tiếp theo sau item cuối có sort key (**lastUpdatedAt**, **lastId**):

~~~sql
SELECT id, title, updated_at
FROM inspections
WHERE account_id = :accountId
  AND (
    updated_at < :lastUpdatedAt
    OR (updated_at = :lastUpdatedAt AND id < :lastId)
  )
ORDER BY updated_at DESC, id DESC
LIMIT :limit;
~~~

Câu SQL mang tính minh họa; backend thật phải dùng đúng kiểu dữ liệu/collation/index. Điều kiện nhỏ-hơn tương ứng thứ tự giảm dần. Với sort tăng dần, null values hoặc nhiều trường, điều kiện thay đổi. Nhiều API tạo **opaque cursor** từ khóa sort và các metadata khác, thay vì buộc client gửi hai trường.

### 5.2. Lợi thế và giới hạn

Nếu server thêm X ở đầu sau khi client tải [A,B,C], request keyset sau C vẫn tìm các mục **đứng sau C theo sort order**, không bị offset đẩy. Tuy nhiên:

- Nếu item D thay đổi updatedAt và nhảy lên phía trên C trước khi trang tiếp được đọc, nó có thể không xuất hiện trong phần sau; cần refresh/delta sync nếu cần consistency mạnh.
- Nếu item A đã tải đổi sort key xuống sau C, có thể xuất hiện lại ở các trang tiếp; dedupe vẫn cần.
- Xóa/đổi quyền có thể khiến kết quả khác snapshot ban đầu.
- Cursor có thể hết hạn hoặc không hợp lệ khi filter/account đổi.
- Cursor cho trang sau **không tự hỗ trợ nhảy tùy ý tới trang 37**.

**Cursor cải thiện tính ổn định của ranh giới** so với offset trong nhiều trường hợp, nhưng **không tự động tạo snapshot bất biến**.

### 5.3. Next cursor do server quyết định

~~~json
{
  "items": [
    { "id": "INSP-184", "updatedAt": "2026-12-01T07:00:00Z" }
  ],
  "nextCursor": "page-token-2",
  "hasMore": true
}
~~~

Một response chỉ có 1 item **không nhất thiết** có nghĩa đã hết dữ liệu. Server có thể lọc sau khi query, áp chính sách quyền hoặc có trạng thái phân tán. Client nên ưu tiên tín hiệu kết thúc theo hợp đồng API, ví dụ **nextCursor=null/hasMore=false**. Nếu hai trường mâu thuẫn, xử lý như **lỗi hợp đồng** hoặc có một quy tắc ưu tiên được API quy định, không lặp vô hạn.

### 5.4. Opaque cursor an toàn hơn cho client, không mặc nhiên an toàn về bảo mật

Một cursor có thể chứa hoặc mã hóa sort key, account, filter, version và expiry. Nếu có thể chỉnh sửa token, server phải xác minh; nếu chứa thông tin nhạy cảm, cần thiết kế mã hóa/ký phù hợp. Cursor **không thay cho authorization**: mỗi request vẫn phải kiểm quyền của caller. Client tránh đưa cursor trong log analytics, share link hoặc báo lỗi hiển thị cho người khác.

## 6. Snapshot, đồng bộ tăng dần và nhất quán xuyên trang

Một sản phẩm có thể cần mạnh hơn “danh sách nhìn hợp lý” — ví dụ màn hình duyệt giao dịch kiểm toán hoặc kết quả xuất báo cáo không được bỏ sót.

### 6.1. Snapshot token

Backend có thể trả **snapshotId** hoặc **readVersion** ở trang đầu; những trang tiếp theo gửi lại cùng snapshot:

~~~http
GET /v1/inspections?limit=20
GET /v1/inspections?limit=20&cursor=token2&snapshot=rev-783
~~~

Điều này chỉ có ý nghĩa nếu backend cam kết thực sự duy trì **consistent view** tại revision đó và quy định TTL/cách xử lý khi hết hạn. Client không được tự gán snapshotId tùy ý rồi coi các trang đã nhất quán. Hết hạn snapshot có thể buộc refresh, cung cấp thông báo hoặc tiếp tục với consistency yếu hơn theo chính sách.

### 6.2. Delta sync không giống paging

**Paging** trả các phần của danh sách theo một truy vấn/sort. **Delta sync** trả những thay đổi từ một version/sync token: thêm, sửa, xóa/tombstone. Một app offline-first có thể kết hợp:

~~~text
Lần đầu:
  Paging -> cache các phiếu cần xem

Những lần sau:
  Delta sync -> áp dụng thay đổi đã xác nhận
  Paging -> tải các trang chưa có khi người dùng cuộn

Khi mất trạng thái/version:
  Full refresh hoặc cơ chế recovery của backend
~~~

Nếu một phiếu bị xóa trên server nhưng chỉ upsert các item mới vào cache, bản cũ có thể tồn tại mãi. Cần quy tắc xử lý deletion, tombstone, version và chính sách làm sạch cache. Không tự xóa bản nháp địa phương chưa đồng bộ chỉ vì API refresh không thấy nó.

### 6.3. Mức consistency cần được nêu trong thiết kế

| Mức kỳ vọng | Ứng dụng ví dụ | Thiết kế tương ứng |
|---|---|---|
| **Best effort / eventual** | Feed tin hoặc danh sách phiếu | Cursor + refresh + dedupe, chấp nhận item mới xuất hiện chậm |
| **Consistent query snapshot** | Tải nhiều trang để đối chiếu tập bản ghi | Snapshot token/version do backend bảo đảm |
| **Incremental synchronized cache** | Ứng dụng offline-first | Cursor paging kết hợp delta sync/tombstone |
| **Auditable exhaustive export** | Xuất báo cáo kiểm toán | API export/snapshot job riêng; không tự cuộn UI để xuất đủ |

Không dùng chức năng cuộn vô hạn để bảo đảm **xuất báo cáo đầy đủ, đúng mọi thời điểm**. Với nhu cầu đó, một export endpoint có snapshot/transaction/manifest phù hợp thường rõ ràng và đáng tin hơn.

## 7. State machine của một danh sách tải từng phần

Mô hình state cần tách **lần tải đầu**, **thêm trang**, **làm mới**, **lỗi**, **end-of-list** và **dữ liệu đang cache**. Một Boolean isLoading không đủ để điều khiển tất cả hành vi.

### 7.1. Các trạng thái chính

~~~text
InitialIdle
  |
  v
InitialLoading -> Content(items, nextCursor, canAppend)
      |             |
      +-> Empty     +-> Appending -> Content(updated items)
      |             |        |
      +-> Error     |        +-> AppendError (giữ items cũ)
                    |
                    +-> Refreshing -> Content(new generation)
                    |          |
                    |          +-> RefreshError (có thể giữ cache)
                    |
                    +-> EndReached
~~~

**AppendError không đồng nghĩa InitialError.** Nếu đã có 80 phiếu và trang 5 gặp timeout, người dùng vẫn phải đọc được 80 phiếu, thấy lỗi ở cuối và có Retry; không nên xóa cả màn hình thành “Không tải được”.

### 7.2. Mô hình state đề xuất

~~~text
ListState {
  queryKey: (account, search, filters, sort)
  generationId: unique epoch/request generation
  orderedIds: [...]
  entitiesById: {...}
  nextCursor: opaque token | null
  initialLoad: idle/loading/error/complete
  appendLoad: idle/loading/error/complete
  refreshLoad: idle/loading/error/complete
  endReached: boolean
  source: cache/network/mixed
  lastSuccessfulSync: time | null
}
~~~

Không nhất thiết phải lưu toàn bộ state như một class duy nhất. Framework Paging có cách quản lý riêng; đây là **mô hình suy luận**, đặc biệt hữu ích để tự triển khai client iOS hoặc định nghĩa hành vi UX.

### 7.3. Những bất biến cần giữ

1. **At most one active append** cho một query generation và cursor tương ứng, trừ khi API cho phép parallel prefetch có thứ tự rõ.
2. Mỗi ID xuất hiện **tối đa một lần** trong danh sách được render theo chính sách nhất quán.
3. Response của generation cũ không được ghi đè generation mới.
4. **nextCursor** chỉ cập nhật khi response hợp lệ và các item/state của trang đã được áp dụng an toàn.
5. **endReached** chỉ được xác định theo hợp đồng API, không tự suy từ chiều cao viewport.
6. Lỗi append không xóa các trang đã có.
7. Refresh không tự làm mất bản nháp chưa đồng bộ.
8. UI dùng **ID ổn định** để nhận diện item thay vì index của một trang.
9. Thay đổi account/permission làm vô hiệu cache và cursor ngoài scope được phép.
10. Không có đường nào tự kích hoạt Save/Upload từ callback load trang.

### 7.4. Refresh và append không nên cạnh tranh không kiểm soát

~~~mermaid
sequenceDiagram
    participant UI as Danh sách
    participant C as Paging controller
    participant API as Server
    UI->>C: Append cursor C2, generation G1
    C->>API: GET page(C2)
    UI->>C: User đổi filter: pendingOnly=true
    C->>C: Tạo generation G2, hủy/bỏ qua G1
    C->>API: GET first page cho G2
    API-->>C: Page cũ thuộc G1 về muộn
    C->>C: Reject theo generation
    API-->>C: Page đầu G2
    C-->>UI: Chỉ hiển thị dữ liệu G2
~~~

Đặc biệt với iOS Swift async/await, **Task.cancel không bảo đảm callback đã hoàn thành sẽ biến mất**. Cần kiểm generation/query identity **trước khi commit** kết quả vào model. Android Paging 3 có generation của PagingData; client tự làm vẫn cần thiết kế tương đương.

## 8. Ghép các trang: identity, thứ tự và bản ghi trùng

Một implementation thường bắt đầu bằng:

~~~text
items = items + response.items
~~~

Cách này chỉ đúng khi backend không bao giờ trả trùng item, danh sách không đổi, không có bản ghi local và mọi response đến đúng thứ tự. Trong ứng dụng thực tế, cần phân biệt **identity của item**, **thứ tự hiển thị** và **version nội dung**.

### 8.1. Dedupe theo ID, không theo toàn bộ object

Ví dụ:

~~~text
Trang 1:
  A(version=1, pending)
  B(version=2, synced)
  C(version=1, pending)

Trang 2:
  C(version=3, synced)
  D(version=1, pending)

Ghép ngây thơ:
  A, B, C(v1), C(v3), D

Ghép theo ID:
  A, B, C(v3), D
~~~

Một chính sách có thể dùng **một entry hiển thị cho mỗi ID** và chọn nội dung từ version mới hơn. Nhưng nếu server không cung cấp version đáng tin, không thể tự cho rằng response đến sau luôn mới hơn — request cũ có thể về chậm hơn request mới.

### 8.2. Ordered IDs và entity map

Một mô hình đơn giản:

~~~text
orderedIds = ["A", "B", "C", "D"]

byId = {
  "A": Inspection(id=A, version=1),
  "B": Inspection(id=B, version=2),
  "C": Inspection(id=C, version=3),
  "D": Inspection(id=D, version=1)
}
~~~

Khi nhận trang mới:

1. Xác minh query generation và scope.
2. Với mỗi item, chuẩn hóa ID và kiểm tra phiên bản/ưu tiên nguồn.
3. Nếu ID chưa có, thêm vào danh sách ID tại vị trí phù hợp.
4. Nếu ID đã có, cập nhật nội dung theo quy tắc conflict, **không append ID thêm lần nữa**.
5. Nếu sort key thay đổi, xác định có cần di chuyển item theo comparator chung hay không.
6. Chỉ sau đó ghi nextCursor/endReached và công bố snapshot mới.
7. Nếu lưu qua database, thực hiện các cập nhật có liên quan bằng transaction.

**Khử trùng lặp theo object equality không đủ**: một phiếu A thay tiêu đề sẽ có nội dung khác nhưng vẫn là cùng một phiếu.

### 8.3. Kotlin: một hàm merge giản lược

~~~kotlin
data class InspectionRow(
    val id: String,
    val title: String,
    val revision: Long,
)

fun mergeById(
    current: List<InspectionRow>,
    incoming: List<InspectionRow>,
): List<InspectionRow> {
    val byId = LinkedHashMap<String, InspectionRow>()

    for (row in current) {
        byId[row.id] = row
    }

    for (row in incoming) {
        val old = byId[row.id]
        if (old == null || row.revision > old.revision) {
            byId[row.id] = row
        }
    }

    return byId.values.toList()
}
~~~

Hàm này chỉ minh họa **merge nội dung theo revision** và giữ thứ tự xuất hiện đầu tiên của ID. Nó **không tự sắp xếp lại** khi revision/update time đổi, không xử lý tombstone, quyền truy cập, pending local draft hoặc sự kiện xung đột. **revision** phải có nghĩa nhất quán từ backend, không tự so sánh các sequence ID thuộc những hệ thống khác nhau.

Nếu muốn sort tổng theo updatedAt/id:

~~~kotlin
val sorted = rows.sortedWith(
    compareByDescending<InspectionRow> { it.revision }
        .thenByDescending { it.id }
)
~~~

Đoạn này chỉ hợp lý nếu **revision thật sự là trường sort mong muốn**. Nếu API sắp theo updatedAt rồi id, client phải dùng cùng sort key; không thay bằng revision vì tiện. Khi phân trang đã cung cấp thứ tự authoritative, client thường giữ thứ tự đó và chỉ xử lý vị trí của duplicate theo chính sách, thay vì sort lại bằng comparator không tương thích.

### 8.4. Khi không có version thì sao?

Những lựa chọn cần cân nhắc:

- Dùng **serverUpdatedAt** có độ phân giải/collation phù hợp, tie-break khi bằng nhau.
- Dùng **ETag/rowVersion** từ API nếu có.
- Dùng metadata từ delta sync hoặc transaction revision.
- Dựa trên **một generation duy nhất** và chỉ nhận response của nó khi không có version.
- Với local pending edit, ưu tiên bản nháp trên thiết bị đến khi conflict được giải quyết.

Không tự tạo version = thời điểm điện thoại nhận response rồi coi response về muộn là mới hơn. Đồng hồ thiết bị lệch và network reorder có thể khiến dữ liệu cũ thắng dữ liệu mới.

### 8.5. Deletion và tombstone

Nếu item A đã nằm trong cache nhưng bị xóa trên server, việc page 1 mới không chứa A **không chứng minh A bị xóa**: nó có thể đang ở trang khác hoặc bị lọc. Chính sách xóa cần dựa vào:

- Explicit delete/tombstone từ delta sync.
- Full refresh hoàn tất phạm vi snapshot đã xác định.
- Cache replacement theo query với transaction và tính toàn vẹn rõ.
- Quyền truy cập thay đổi: cần ẩn/xóa dữ liệu không còn được phép theo chính sách, không chờ A tình cờ biến mất khỏi một trang.

Không xóa bản nháp đang chờ sync chỉ vì API chưa thấy nó ở server.

## 9. Tổng hợp nhiều nguồn: server, cache, bản nháp và trạng thái live

**Tổng hợp dữ liệu danh sách** không chỉ là nối các trang HTTP. Một ứng dụng offline-first có thể có:

~~~text
1. Server: phiếu đã được đồng bộ.
2. Room: bản ghi server đã cache.
3. Local drafts: phiếu mới chưa có server ID.
4. Outbox: trạng thái upload/sync đang chờ hoặc lỗi.
5. Live updates: server push hoặc kết quả worker.
6. Filter/preferences: chỉ hiện phiếu pending của dự án X.
~~~

Tất cả cần đi về một **mô hình đọc duy nhất** cho UI.

### 9.1. Đề xuất ownership

~~~mermaid
flowchart TD
    API["Paginated API"] --> MED["Repository fetch / RemoteMediator"]
    DRAFT["Local draft & outbox"] --> DB["Room / SQLite"]
    MED --> DB
    WORK["Background sync & delta updates"] --> DB
    DB --> Q["Observable query / PagingSource"]
    FILTER["Account, filter, search, sort"] --> Q
    Q --> VM["ViewModel: UiState & presentation"]
    VM --> UI["Lazy list / RecyclerView / SwiftUI List"]
~~~

Đây là kiến trúc tham khảo, không bắt buộc tất cả hệ thống dùng Room hoặc RemoteMediator. Điểm quan trọng là **UI không tự ghép mạng với cache bằng những callback cập nhật mảng thiếu giao dịch**, đặc biệt khi local draft và server response đồng thời đổi.

### 9.2. Quy tắc merge bản nháp cục bộ

Giả sử người dùng tạo phiếu **LOCAL-7** khi offline. Sau đó server chấp nhận tạo phiếu và trả **INSP-921**. Nếu UI chỉ append bản ghi server, có thể thấy hai hàng cùng nội dung. Thiết kế cần một **local correlation ID / operation ID** hoặc ánh xạ localID → serverID.

~~~text
Trước sync:
  localId=LOCAL-7, serverId=null, operationId=OP-44
  UI: [LOCAL-7 pending]

Sau server ack:
  localId=LOCAL-7, serverId=INSP-921, operationId=OP-44
  Repository transaction:
    gắn serverID, cập nhật trạng thái
    hợp nhất tránh hai bản ghi
  UI: [phiếu đã sync, một hàng duy nhất]
~~~

Chuyển định danh hiển thị có thể ảnh hưởng selection, navigation route và DiffUtil identity. Một giải pháp là dùng **stable local UUID** làm identity trong UI/cache, đồng thời lưu server ID như thuộc tính; server records tải về phải được map qua correlation để khớp cùng local entity. Nếu chọn thay ID UI, cần cập nhật mọi tham chiếu liên quan trong một giao dịch và test scroll/selection.

### 9.3. Local edit không được bị remote page cũ ghi đè

~~~text
T0: Room có A title="Kiểm tra", revision=10
T1: User sửa A title="Kiểm tra xong", pending local edit
T2: Một page từ server trả A revision=10 cũ
T3: Nếu upsert REPLACE mù quáng -> mất local edit
~~~

Cần lưu trạng thái localDirty/pending operations, phiên bản cơ sở, chiến lược merge và conflict UI. Trong một app chỉ đọc danh sách, chính sách **server wins** có thể phù hợp; trong ứng dụng ghi nháp offline, không thể tùy tiện áp dụng mà không mất dữ liệu.

### 9.4. Tổng hợp nhiều endpoint có thứ tự toàn cục

Ví dụ một màn hình hợp nhất phiếu từ endpoint **/assigned** và **/recent**. Nếu lấy 20 item mỗi endpoint rồi chỉ ghép/sort, có thể thiếu những item nên đứng trong top 20 toàn cục khi hai nguồn có nhiều overlap hoặc nguồn thứ ba có item ưu tiên hơn.

Để có global ranking đúng, tốt nhất backend cung cấp **một endpoint tổng hợp có cursor toàn cục**. Nếu client bắt buộc merge nhiều luồng, phải thiết kế:

- Comparator chung được áp dụng cho mọi nguồn.
- Mỗi nguồn có cursor và end-of-list riêng.
- Cách nhận diện cùng ID giữa các nguồn.
- Trạng thái partial failure theo nguồn.
- Quy tắc tìm **top K**: không thể tuyên bố đã có top K khi còn nguồn chưa tải đủ để xác định phần tử kế tiếp.
- Độ trễ/rate limit khi đồng thời fetch nhiều endpoint.
- Quy tắc snapshot/version khác nhau giữa nguồn.

### 9.5. Ví dụ sai khi chỉ ghép hai trang đầu

~~~text
Endpoint A (sort timestamp desc):
  A100, A90, A80, ...

Endpoint B (sort timestamp desc):
  B105, B99, B98, B97, ...

Client tải pageSize=1 mỗi nguồn:
  A100 và B105
Hiển thị "Top 3":
  mới có 2 item, chưa thể khẳng định item #3

Ngay cả khi tải 3 từ A:
  A100, A90, A80
và 1 từ B:
  B105
thì B99, B98 phải đứng trước A90.
~~~

Khi tổng hợp nhiều nguồn, client cần đủ **frontier** từ từng nguồn hoặc một API tổng hợp có sắp xếp chính xác. Điều này khác bài toán “append page 2 vào page 1” từ cùng endpoint.

## 10. Query identity, bộ lọc và tìm kiếm: tạo generation mới

Một bộ lọc là phần của identity của toàn bộ chuỗi trang.

~~~text
queryKey = (
  accountId,
  projectId,
  normalizedSearch,
  statusFilter,
  sortField,
  sortDirection
)
~~~

Nếu **queryKey** đổi, cursor cũ có thể không còn hợp lệ. Một cursor có thể gắn vào scope quyền hoặc version filter. Không dùng cursor của “pending” cho danh sách “all”.

### 10.1. Search debounce rồi switch sang luồng mới

Ví dụ Kotlin:

~~~kotlin
data class ListQuery(
    val text: String,
    val pendingOnly: Boolean,
)

val queryFlow: StateFlow<ListQuery> = /* state holder */

val pages = queryFlow
    .debounce(300)
    .distinctUntilChanged()
    .flatMapLatest { query ->
        repository.pager(query).flow
    }
~~~

Đây là khung, cần scope/opt-in phù hợp. **flatMapLatest** hủy collection thế hệ tìm kiếm trước khi query mới tới; client cũng cần kiểm kết quả muộn nếu request/adapter cache ngoài pipeline không hợp tác cancellation. Với app, có thể debounce **text search** nhưng không muốn trì hoãn filter thay đổi hoặc chuyển account; chia event/path nếu UX đòi phản hồi ngay.

### 10.2. Không đưa text chưa chuẩn hóa vào cache key bừa bãi

Dấu cách đầu/cuối, chữ hoa/thường, locale và Unicode normalization có thể tạo nhiều query keys tương đương. Tuy nhiên, **chuẩn hóa phải đúng search semantics backend**: nếu server phân biệt hoa/thường hoặc dấu, client không được tự lower-case rồi thay đổi nghĩa truy vấn. Thỏa thuận cách tạo queryKey giữa client/cache/API để không hiển thị dữ liệu từ bộ lọc khác.

### 10.3. Search và pagination không giải quyết mọi bài toán

Tìm kiếm toàn văn có thể cần index, query debouncing, server-side ranking và một **cursor cho từng search query**. Không tải 5.000 phiếu rồi lọc client mà gọi đó là search có pagination thực sự. Với dữ liệu offline, có thể hỗ trợ local search trên cache nhưng cần ghi rõ **“Kết quả trên thiết bị”** và trạng thái dữ liệu chưa tải hết từ server.

## 11. HTTP contract và lỗi có thể khôi phục

Pagination là một luồng request nhiều bước nên cần hợp đồng retry và invalidation rõ.

### 11.1. Các kết quả thường thấy

| HTTP/result | Ý nghĩa thường gặp | Hành vi client nên cân nhắc |
|---|---|---|
| **200 + items** | Trang hợp lệ | Validate schema/cursor, merge rồi cập nhật state |
| **200 + [] + end=true** | Không còn item theo truy vấn | End-of-list hoặc empty state |
| **200 + [] + nextCursor** | Trang rỗng nhưng còn token | Theo hợp đồng, có guard chống loop |
| **304 Not Modified** | Điều kiện cache hợp lệ cho resource đã chọn | Dùng cache đúng query/scope/version theo ETag |
| **400** | Tham số/cursor sai định dạng | Không retry y nguyên vô hạn; log và xử lý |
| **401** | Chưa xác thực/token không hợp lệ | Quy trình auth/refresh token có giới hạn |
| **403** | Không đủ quyền | Dừng/ẩn dữ liệu ngoài scope; không retry vô hạn |
| **404** | Endpoint/resource không tồn tại | Phân loại theo API, không tự coi là end-of-list |
| **408/timeout** | Request chưa có kết quả chắc chắn | Retry có backoff và giới hạn |
| **409/410** | Có thể báo conflict hoặc snapshot/cursor hết hạn theo API | Invalidate/refresh theo hợp đồng cụ thể |
| **429** | Bị rate limit | Tôn trọng Retry-After nếu có, backoff |
| **5xx** | Lỗi server | Retry có giới hạn, giữ cache cũ nếu an toàn |
| **Parse/schema error** | Response không đáp ứng hợp đồng | Báo lỗi khả phục hồi, không coi là danh sách rỗng |

Ý nghĩa 409/410/404 **phụ thuộc backend**, không được tự suy ra “cursor expired” chỉ vì status 410. HTTP ETag/If-None-Match phải dùng theo ngữ nghĩa resource/representation và quyền; cache response một query không được lẫn tài khoản khác.

### 11.2. Timeout và retry an toàn

Một lần **GET trang** thường có thể retry về mặt nghiệp vụ nếu endpoint GET không có side effect và cùng query/cursor/scope. Nhưng:

- Retry sau timeout có thể trả **dữ liệu cập nhật khác** nếu API dùng live dataset; cần merge/consistency policy.
- Retry với cursor đã hết hạn phải refresh hoặc nhận lỗi rõ.
- Tránh retry vô hạn trên 401/403/400.
- Với 429, tránh dùng một vòng lặp request nhanh gây thêm rate limit.
- Đồng bộ bản ghi (POST/PUT) cần idempotency riêng, không suy GET an toàn nghĩa thao tác Save cũng an toàn.

### 11.3. ETag và cache validation

Nếu API hỗ trợ **ETag** cho kết quả truy vấn, client có thể dùng conditional GET để tránh tải lại representation không đổi. Nhưng mỗi query/sort/page/cursor/account có thể có **cache key và ETag riêng**. Một ETag cho page 1 không tự chứng minh page 7 vẫn hợp lệ khi tập dữ liệu thay đổi.

Không cache kết quả private theo URL mà quên identity tài khoản/authorization. Với dữ liệu nhạy cảm, cân nhắc Cache-Control, storage encryption, invalidation khi logout và chính sách phân phối qua CDN/backend.

### 11.4. Tránh lộ token và cursor trong log

Log phát triển có thể in URL đầy đủ, bao gồm cursor/query hoặc thông tin nhạy cảm. Dữ liệu kiểm thử nên dùng IDs giả và redaction:

~~~text
GET /inspections?cursor=<redacted>&limit=20
queryKeyHash=<non-sensitive>
pageSize=20
responseCount=18
latencyMs=210
nextCursorPresent=true
status=200
~~~

Không đưa access token, secret URL, tên người thật, nội dung biên bản hoặc vị trí nhạy cảm vào log/analytics.

## 12. Tải trước (prefetch), page size và ngân sách tài nguyên

**Tải trước** giúp người dùng ít thấy spinner khi cuộn, nhưng tải quá sớm tạo request không cần thiết, đặc biệt khi dùng mạng di động hoặc pin yếu.

### 12.1. Trade-off page size

| Page size | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| Nhỏ, ví dụ 10 | First content nhanh, ít bytes mỗi response | Nhiều round trips, header overhead |
| Trung bình, ví dụ 20–40 | Cân bằng trong nhiều danh sách | Cần đo latency/row size |
| Lớn, ví dụ 100+ | Ít request nếu user đi sâu | Response/parse/cache lớn; dễ tải dư |

Không có pageSize tối ưu phổ quát. **Một hàng chứa 30 byte text khác một hàng chứa metadata ảnh và nội dung dài**. API nên phân trang **metadata/thumbnail references**, không nhúng ảnh full-resolution vào mỗi item.

### 12.2. Một cách ước lượng đơn giản

Giả định thực hành:

~~~text
20 items × 1,5 KiB JSON metadata ≈ 30 KiB body / page
50 items × 1,5 KiB ≈ 75 KiB body / page

Không tính:
  headers, TLS overhead, gzip hiệu quả khác nhau,
  ảnh thumbnail, decode, index và database writes.
~~~

Nếu người dùng chỉ xem 8 hàng, tải 200 hàng có thể gây lãng phí. Nhưng nếu scroll rất nhanh và RTT cao, page size quá nhỏ có thể khiến UI chờ giữa các trang. Cần đo **time-to-first-content**, **request count**, **bytes per session**, **scroll stall**, **RAM** trên thiết bị/mạng mục tiêu.

### 12.3. Prefetch distance

**Prefetch distance** là số item gần vùng đang xem mà client dùng để kích hoạt nạp thêm theo policy. Nó không phải số page luôn nằm trong RAM. Trong Paging 3, prefetchDistance phụ thuộc PagingConfig; với tự viết client SwiftUI, có thể trigger khi item hiện tại nằm trong **N item cuối**.

Tải trước nên được dừng hoặc invalidated khi query/account đổi, và phải có giới hạn concurrent requests. Một lần scroll tới gần cuối có thể gọi **onAppear nhiều lần**; cần guard isLoading/cursor/generation, không gửi 10 request giống nhau.

### 12.4. Ảnh trong danh sách có vòng đời riêng

Mỗi item có thumbnail URL/cache key, được tải riêng hoặc qua thư viện image loader hỗ trợ cache/resize/cancel. Khi cell được tái sử dụng, callback ảnh cũ không được ghi vào item mới. **Pagination của metadata và prefetch ảnh** là hai pipelines khác nhau; chúng cần phối hợp budget mạng/bộ nhớ nhưng không nên buộc trang chỉ “hoàn thành” khi mọi ảnh full-size đã tải xong.

### 12.5. Hành vi khi tiết kiệm dữ liệu hoặc pin

Android/iOS có những tín hiệu/chính sách về mạng hạn chế, tiết kiệm dữ liệu, low power mode hoặc background activity tùy OS. Khi sản phẩm phù hợp, giảm prefetch/ảnh và tránh network dư trong background. Nhưng đừng dừng các thao tác nghiệp vụ cần bền vững chỉ vì danh sách không còn hiển thị; outbox/sync cần chính sách riêng.

## 13. Quy tắc khi refresh, insert, delete và reorder

Khi người dùng đang ở hàng thứ 80 rồi kéo để refresh, nếu reset mảng ngay về [] thì màn hình có thể nhảy về đầu và mất ngữ cảnh. Ngược lại, giữ mãi cache stale mà không báo refresh cũng gây hiểu nhầm.

### 13.1. Refresh thành một generation mới

Một chính sách thường hợp lý:

1. Đánh dấu refresh đang chạy nhưng vẫn giữ dữ liệu cũ nếu an toàn.
2. Request trang đầu với **queryKey, account và sort hiện tại**.
3. Tạo/đánh dấu generation mới.
4. Khi nhận kết quả, commit snapshot/cache theo transaction và dữ liệu quyền phù hợp.
5. Invalidate cursor/pages cũ.
6. Công bố state mới, trả UI về vùng hiển thị hợp lý theo sản phẩm.
7. Nếu thất bại, giữ dữ liệu cache đã hợp lệ và hiện **lỗi làm mới** thay vì xóa trắng.

Không được giữ các item cache cũ sau logout nếu người dùng mới chưa có quyền xem.

### 13.2. Insert bản ghi mới ở đầu

Nếu server trả X mới với updatedAt mới nhất, client nên:

- Thêm X ở vị trí theo global sort nếu đã có confirmation.
- Giữ ID ổn định để RecyclerView/List diff tránh nhảy nội dung sai.
- Nếu đang scroll rất sâu, cân nhắc hiển thị “Có 1 phiếu mới” cho người dùng chọn quay đầu thay vì tự kéo scroll.
- Hủy/invalidate cursor nếu sort key/chiến lược phân trang yêu cầu.

### 13.3. Delete không nên thao tác theo index cũ

Người dùng xóa phiếu A sau khi danh sách vừa insert X ở đầu: chỉ số index của A đã đổi. UI cần gửi **Delete(A)** bằng ID, repository kiểm quyền và áp mutation; không dựa vào position được capture từ một lần render cũ.

Nếu xóa offline, có thể dùng tombstone/outbox và optimistic UI với rollback/undo. Khi server trả conflict, cần trạng thái giải thích; không coi việc A biến mất trên UI là bằng chứng xóa server đã thành công.

### 13.4. Item chuyển trạng thái làm đổi filter

Ví dụ người dùng đang bật **pendingOnly=true**. Khi worker xác nhận A synced, A **biến mất khỏi danh sách đã lọc**. Đó có thể là hành vi đúng, nhưng dễ khiến người dùng nghĩ phiếu mất. UI nên có feedback “Phiếu A đã đồng bộ” hoặc cơ chế xem “Tất cả” rõ ràng, đồng thời giữ dữ liệu A trong repository. Phân trang phải dùng **filter từ nguồn sự thật** chứ không giữ một bản sao UI cũ.

### 13.5. Scroll restoration gắn ID, không chỉ absolute index

Khi query/size/layout đổi, lưu **item ID neo (anchor)** và offset trong viewport có thể hữu ích hơn chỉ số hàng N. Với Paging 3, khả năng refresh key và restoration chịu ảnh hưởng PagingSource/PagingState và stable item keys; với SwiftUI, có thể dùng ScrollViewReader phù hợp. Nếu anchor không còn trong dữ liệu vì filter hoặc permission, có fallback rõ ràng, không truy cập sai index.

## 14. Android Paging 3: các thành phần và phạm vi trách nhiệm

**AndroidX Paging 3** giúp nạp dữ liệu theo từng phần vào RecyclerView hoặc Compose, phối hợp trạng thái refresh/append, sử dụng PagingSource và khi cần có RemoteMediator để tải dữ liệu mạng vào database.

| Thành phần | Vai trò |
|---|---|
| **PagingSource<Key, Value>** | Đọc một trang từ một nguồn theo key; trả LoadResult.Page hoặc Error |
| **Pager** | Tạo Flow<PagingData<Value>> theo PagingConfig và factory |
| **PagingConfig** | Page size, prefetchDistance, initialLoadSize, placeholders, maxSize theo policy |
| **PagingData** | Mô tả một generation dữ liệu phân trang; không phải List đầy đủ |
| **cachedIn(scope)** | Cache/chia sẻ PagingData trong scope phù hợp; hỗ trợ collection khi UI recreate |
| **RemoteMediator** | Điều phối fetch mạng, ghi DB và remote keys để Room trở thành nguồn đọc |
| **PagingSource từ Room** | Đọc các hàng đã cache theo query/sort, invalidated khi DB đổi |
| **LazyPagingItems** | Adapter PagingData sang Compose lazy UI và load states |
| **PagingDataAdapter** | Adapter cho RecyclerView, dùng DiffUtil stable identity |
| **LoadState** | Phân biệt Loading, NotLoading, Error ở refresh/append/prepend |

**Paging 3 không tự sửa hợp đồng API sai**: nếu server trả cursor lặp, ID không ổn định, sort thay đổi tùy request hoặc token thuộc tài khoản khác, client vẫn cần validate và xử lý đúng.

### 14.1. Đường dữ liệu thuần mạng

~~~text
Retrofit API
    |
    v
NetworkPagingSource<String, InspectionDto>
    |
    v
Pager -> Flow<PagingData<InspectionDto>>
    |
    v
ViewModel.cachedIn(viewModelScope)
    |
    v
Compose LazyPagingItems / RecyclerView PagingDataAdapter
~~~

Cách này phù hợp khi danh sách chỉ cần truy cập mạng, chấp nhận mất dữ liệu đã tải khi không có cache bền vững và không cần offline-first mạnh.

### 14.2. Đường offline-first

~~~text
Retrofit API --> RemoteMediator --> Room transaction
                                          |
                                          v
                                Room DAO PagingSource<Int, Entity>
                                          |
                                          v
                               Pager / PagingData / Android UI
~~~

**RemoteMediator không cung cấp item trực tiếp cho UI**. Nó ghi các trang mạng vào nguồn cache; **PagingSource của Room** mới phát dữ liệu cho Pager/UI. Khi worker cập nhật trạng thái đồng bộ trong Room, danh sách được invalidated/reloaded theo cơ chế thích hợp.

### 14.3. Khi nào không cần Paging 3?

Nếu màn hình chỉ hiển thị tối đa 10 mục đã được nạp sẵn, dùng Flow<List<T>> có thể đơn giản hơn. Nếu dữ liệu là một báo cáo export hoàn chỉnh yêu cầu snapshot bất biến, một background export/download API có thể phù hợp hơn infinite list. Không dùng Paging để bọc một API luôn trả toàn bộ hàng nghìn item rồi hy vọng thư viện giảm số bytes tải về.

## 15. Android: PagingSource gọi cursor API với Retrofit

Giả định API FieldNotes trả các trang theo **cursor**, sort ổn định theo updatedAt DESC, id DESC, mỗi trang tối đa 50 item và nextCursor null khi kết thúc.

### 15.1. DTO và endpoint

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Query

data class InspectionDto(
    val id: String,
    val title: String,
    val updatedAt: String,
    val syncStatus: String,
)

data class InspectionPageDto(
    val items: List<InspectionDto>,
    val nextCursor: String?,
)

interface InspectionApi {
    @GET("v1/inspections")
    suspend fun listInspections(
        @Query("limit") limit: Int,
        @Query("cursor") cursor: String?,
        @Query("search") search: String,
    ): InspectionPageDto
}
~~~

DTO và endpoint là **hợp đồng giả định**, cần cấu hình JSON converter phù hợp, base URL, auth interceptor và lỗi HTTP. Không hardcode access token vào source hoặc để response có content nhạy cảm bị log nguyên văn.

### 15.2. PagingSource khóa String theo cursor

~~~kotlin
import androidx.paging.PagingSource
import androidx.paging.PagingState
import kotlinx.coroutines.CancellationException

class InspectionNetworkPagingSource(
    private val api: InspectionApi,
    private val search: String,
) : PagingSource<String, InspectionDto>() {

    override suspend fun load(
        params: LoadParams<String>,
    ): LoadResult<String, InspectionDto> {
        return try {
            val cursor = params.key

            val response = api.listInspections(
                limit = params.loadSize.coerceIn(1, 50),
                cursor = cursor,
                search = search,
            )

            // Chặn trường hợp API tự trả lại cùng cursor.
            if (response.nextCursor != null &&
                response.nextCursor == cursor
            ) {
                LoadResult.Error(
                    IllegalStateException("Cursor không tiến")
                )
            } else {
                LoadResult.Page(
                    data = response.items,
                    prevKey = null,
                    nextKey = response.nextCursor,
                )
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            LoadResult.Error(error)
        }
    }

    override fun getRefreshKey(
        state: PagingState<String, InspectionDto>,
    ): String? {
        // Cursor opaque không cho phép suy ra key quanh anchor.
        // Chính sách ở đây: refresh từ trang đầu.
        return null
    }
}
~~~

**Giải thích:**

- **params.key=null** là trang đầu; những lần tiếp theo dùng token server trả về.
- **nextKey=null** là dấu hiệu kết thúc theo hợp đồng này.
- **prevKey=null** nghĩa PagingSource một chiều, không hỗ trợ prepend/backward fetch từ API.
- **getRefreshKey=null** khởi động một refresh từ đầu, đơn giản nhưng có thể ảnh hưởng scroll anchor/chi phí tải lại. Nếu API hỗ trợ bidirectional cursor, chính sách khác có thể phù hợp.
- **loadSize** của Paging không phải lúc nào cũng bằng pageSize (initial load có thể lớn hơn). Ví dụ giới hạn bằng max API = 50; backend và client cần chấp nhận trang đầu có kích thước khác.
- **CancellationException** được truyền tiếp. Đừng gộp cancellation vào UI error để tái thử vô ích.
- Chặn cursor bằng key vừa request chỉ xử lý **vòng lặp ngay lập tức**, không tự phát hiện chu kỳ A→B→A hoặc duplicate item giữa các trang. Backend contract/test cần bao quát.
- Ví dụ không có authorization/account scope trong chữ ký; sản phẩm thật phải gắn session/scope vào request và invalidate Pager khi đổi account.

### 15.3. Pager và ViewModel

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
class InspectionPagingViewModel(
    private val api: InspectionApi,
) : ViewModel() {

    private val searchText = MutableStateFlow("")

    fun onSearchChanged(text: String) {
        searchText.value = text
    }

    val pages: Flow<PagingData<InspectionDto>> =
        searchText
            .debounce(300)
            .distinctUntilChanged()
            .flatMapLatest { search ->
                Pager(
                    config = PagingConfig(
                        pageSize = 20,
                        initialLoadSize = 20,
                        prefetchDistance = 5,
                        enablePlaceholders = false,
                    ),
                    pagingSourceFactory = {
                        InspectionNetworkPagingSource(
                            api = api,
                            search = search,
                        )
                    },
                ).flow
            }
            .cachedIn(viewModelScope)
}
~~~

**Điểm cần hiểu:**

1. Mỗi query tạo một **Pager/PagingSource generation** mới qua flatMapLatest. Data của query trước không được append vào query mới.
2. **cachedIn(viewModelScope)** giữ PagingData theo scope ViewModel, hữu ích khi UI recreate; không tạo cache bền vững qua process death.
3. Khi **người dùng đổi tài khoản**, phải đưa account identity vào query key hoặc hủy/reset ViewModel/session đúng phạm vi, không dùng cachedIn để giữ dữ liệu không còn quyền.
4. Debounce toàn bộ search phù hợp demo; với filter/status hoặc account change, có thể cần phát mới ngay và chỉ debounce text input.
5. **ViewModel không tự đặt mã thông báo “đã đồng bộ”**: nội dung nên phản ánh dữ liệu API/repository có nguồn thẩm quyền.

### 15.4. Compose hiển thị LazyPagingItems và load states

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.paging.LoadState
import androidx.paging.compose.collectAsLazyPagingItems
import androidx.paging.compose.itemKey

@Composable
fun InspectionsPagingScreen(
    viewModel: InspectionPagingViewModel,
) {
    val rows = viewModel.pages.collectAsLazyPagingItems()
    val refresh = rows.loadState.refresh

    Column {
        if (refresh is LoadState.Loading && rows.itemCount == 0) {
            CircularProgressIndicator()
        }

        if (refresh is LoadState.Error && rows.itemCount == 0) {
            Text("Không tải được danh sách")
            Button(onClick = { rows.retry() }) {
                Text("Thử lại")
            }
        }

        LazyColumn {
            items(
                count = rows.itemCount,
                key = rows.itemKey { item -> item.id },
            ) { index ->
                val item = rows[index]
                if (item != null) {
                    Text(item.title)
                } else {
                    Text("Đang nạp hàng...")
                }
            }

            item {
                when (val append = rows.loadState.append) {
                    is LoadState.Loading -> {
                        CircularProgressIndicator()
                    }
                    is LoadState.Error -> {
                        Text("Tải trang tiếp theo thất bại")
                        Button(onClick = { rows.retry() }) {
                            Text("Thử tải tiếp")
                        }
                    }
                    is LoadState.NotLoading -> Unit
                }
            }
        }
    }
}
~~~

Ví dụ có thể cần điều chỉnh imports API Paging Compose theo phiên bản, Material theme, accessibility labels và các màn hình detail; chưa có search input/empty state. **rows[index]** trong list giúp Paging nhận dấu hiệu truy cập để nạp gần cuối theo prefetchDistance. **rows.peek(index)** chỉ nhìn cache hiện có mà không kích hoạt load, nên không dùng peek thay rows[index] cho toàn bộ màn hình nếu muốn infinite scroll.

Khi **rows.itemCount==0 và refresh NotLoading**, cần UI **Empty** rõ; với màn hình có filter, “Không có phiếu chờ đồng bộ” khác “Chưa có phiếu”. Khi refresh lỗi nhưng đã có data cache, nên hiện banner/error refresh không che toàn bộ danh sách. Nếu dùng RemoteMediator, xem cả load states từ nguồn và mediator để xác định thông điệp thích hợp.

### 15.5. RecyclerView bằng PagingDataAdapter

Một adapter dùng **DiffUtil.ItemCallback** để xác định item theo ID:

~~~kotlin
import android.view.ViewGroup
import androidx.paging.PagingDataAdapter
import androidx.recyclerview.widget.DiffUtil
import androidx.recyclerview.widget.RecyclerView

class InspectionsAdapter(
    private val onOpen: (String) -> Unit,
) : PagingDataAdapter<InspectionDto, InspectionViewHolder>(DIFF) {

    override fun onCreateViewHolder(
        parent: ViewGroup,
        viewType: Int,
    ): InspectionViewHolder =
        InspectionViewHolder.create(parent)

    override fun onBindViewHolder(
        holder: InspectionViewHolder,
        position: Int,
    ) {
        val item = getItem(position) ?: return
        holder.bind(item) {
            onOpen(item.id)
        }
    }

    companion object {
        private val DIFF =
            object : DiffUtil.ItemCallback<InspectionDto>() {
                override fun areItemsTheSame(
                    oldItem: InspectionDto,
                    newItem: InspectionDto,
                ): Boolean = oldItem.id == newItem.id

                override fun areContentsTheSame(
                    oldItem: InspectionDto,
                    newItem: InspectionDto,
                ): Boolean = oldItem == newItem
            }
    }
}
~~~

**InspectionViewHolder** là class thuộc dự án cần được định nghĩa với create/bind/cleanup; đoạn này minh họa contract của PagingDataAdapter, chưa phải file code độc lập để build. **getItem(position)** có thể null khi placeholders, phải handle. Listener dùng item ID đã bind, không giữ position cũ qua insert/filter.

Tại Fragment/Activity, thu thập PagingData theo lifecycle rồi submit:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.pages.collectLatest { page ->
            adapter.submitData(page)
        }
    }
}
~~~

Khung trên cần imports Lifecycle/coroutines thích hợp và phải đặt trong Fragment có viewLifecycleOwner, adapter và viewModel. **collectLatest** có ý nghĩa quan trọng: một generation PagingData mới làm việc submit của generation cũ bị hủy theo API. Khi người dùng đổi query, không nối thủ công item cũ vào dữ liệu query mới.

### 15.6. LoadStateAdapter và retry

RecyclerView có thể gắn header/footer dựa LoadState, ví dụ **withLoadStateFooter** với adapter hỗ trợ retry. Footer chỉ cần xử lý **append**, giữ nguyên các hàng đã tải trong khi request trang sau thất bại. Với refresh lỗi khi cache trống, hiển thị empty/error toàn màn hình; với cache có sẵn, có thể giữ nội dung và hiển thị thông báo tương ứng.

**refresh()** và **retry()** khác nhau: retry thường thử lại thao tác load thất bại; refresh yêu cầu tạo mới generation/invalidating dữ liệu theo Paging pipeline. Không dùng refresh thay cho retry một cách bừa bãi nếu không muốn tải lại toàn bộ.

## 16. Android offline-first: Room PagingSource và RemoteMediator

Khi FieldNotes cần đọc phiếu đã xem lúc offline, mô hình thích hợp là **network → Room** rồi **Room → UI**, thay vì thêm một cache List trong Composable.

### 16.1. Cache theo scope truy vấn

Đề xuất hai loại bảng:

~~~text
inspection_entities:
  stableLocalId, serverId, title, updatedAt,
  serverRevision, localDirty, syncState

query_memberships:
  queryKey, stableLocalId, displayRank

remote_keys:
  queryKey, nextCursor, lastFetchAt, snapshotVersion
~~~

**query_memberships** liên kết một phiếu với một tập kết quả/sort cụ thể. Cùng phiếu A có thể nằm trong nhiều query keys mà không cần nhân bản toàn bộ dữ liệu nghiệp vụ; rank được gắn với từng query. Khi backend trả thêm trang, repository cập nhật memberships cùng remote key **trong một transaction**. Nếu chỉ dùng một remote key toàn ứng dụng, cursor của dự án X có thể bị dùng nhầm cho dự án Y.

Một ứng dụng đơn giản có thể dùng bảng cached rows gắn queryKey và ID, miễn đảm bảo đúng isolation, dedupe, sort và local draft.

### 16.2. DAO PagingSource cho UI

Ví dụ một bảng cache đơn giản:

~~~kotlin
import androidx.paging.PagingSource
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query

@Entity(
    tableName = "cached_inspections",
    primaryKeys = ["queryKey", "id"],
)
data class CachedInspection(
    val queryKey: String,
    val id: String,
    val title: String,
    val rank: Long,
)

@Dao
interface CachedInspectionDao {
    @Query(
        "SELECT * FROM cached_inspections " +
        "WHERE queryKey = :queryKey " +
        "ORDER BY rank ASC, id ASC"
    )
    fun pagingSource(
        queryKey: String,
    ): PagingSource<Int, CachedInspection>
}
~~~

Ở ví dụ này, **queryKey + id** là khóa chính để một ID không xuất hiện trùng trong cache một query; rank là thứ tự server mà client ghi nhận. Cần xây thêm DAO upsert/delete/maxRank và transaction mapping; class annotation Room cần dependencies/compiler tương ứng. Không đưa bản ghi pending local edit vào bảng cache rồi upsert REPLACE mù quáng để server page cũ ghi đè.

### 16.3. Remote keys phải ghi cùng transaction với data

Ý tưởng xử lý:

~~~text
RemoteMediator.load(REFRESH):
  queryKey từ account, filter, search, sort
  request page đầu từ API
  transaction {
    xóa/đánh dấu thay các memberships cũ của query theo policy
    upsert entities từ response theo serverRevision/localDirty policy
    upsert memberships với rank liên tiếp và ID duy nhất
    lưu remote_keys[queryKey] = response.nextCursor
  }
  Success(end = nextCursor == null)

RemoteMediator.load(APPEND):
  đọc remote_keys[queryKey].nextCursor
  nếu null -> Success(end=true)
  request trang tiếp theo
  validate cursor không lặp, query/scope/version hợp lệ
  transaction {
    hợp nhất entities, không phá local edits
    thêm memberships mới theo server order;
    ID đã có được update theo policy, không append trùng
    lưu nextCursor mới cùng lúc
  }
  Success(end = nextCursor == null)

RemoteMediator.load(PREPEND):
  nếu API không hỗ trợ trang trước -> Success(end=true)
~~~

Đây là **pseudocode có chủ ý**: một RemoteMediator production còn cần implement **initialize(), load(loadType, state)**, xử lý CancellationException, token expired, snapshot invalidation, retry/backoff, timestamp/cache TTL, server revision, auth scope, Room DAOs/transactions. Không dùng pseudocode như class Kotlin đã biên dịch.

**Tại sao transaction quan trọng?** Nếu ghi 20 item mới rồi process bị kết thúc **trước khi lưu nextCursor**, lần APPEND sau có thể tải lại trang cũ và xử lý sai. Nếu lưu cursor **trước khi ghi item**, lần sau có thể bỏ qua cả một trang. Transaction giữ cache membership và cursor nhất quán tại cùng điểm commit.

### 16.4. Tạo Pager có RemoteMediator

~~~kotlin
@OptIn(ExperimentalPagingApi::class)
fun pagedCachedInspections(
    query: ListQuery,
    database: FieldNotesDatabase,
    api: InspectionApi,
): Flow<PagingData<CachedInspection>> {
    val queryKey = query.stableCacheKey()

    return Pager(
        config = PagingConfig(
            pageSize = 20,
            prefetchDistance = 5,
            enablePlaceholders = false,
        ),
        remoteMediator = InspectionRemoteMediator(
            query = query,
            queryKey = queryKey,
            api = api,
            database = database,
        ),
        pagingSourceFactory = {
            database.cachedInspectionDao()
                .pagingSource(queryKey)
        },
    ).flow
}
~~~

Đoạn này minh họa **cách ghép thành phần**; FieldNotesDatabase, ListQuery.stableCacheKey, InspectionRemoteMediator và các DAOs phải được định nghĩa, dependencies androidx.paging: paging-runtime và các imports tương ứng cần được bổ sung. QueryKey phải gồm account/tenant, search/filter/sort với normalized semantics hợp lệ. Không chứa raw access token như một phần key được log.

### 16.5. RemoteMediator.initialize và cache freshness

Một policy có thể quyết định:

- Nếu cache trống/hết TTL: **LAUNCH_INITIAL_REFRESH**.
- Nếu cache còn dùng được: **SKIP_INITIAL_REFRESH**, hiển thị cache và refresh khi có tín hiệu hợp lý.
- Khi user kéo refresh: yêu cầu load mới theo Paging flow.
- Khi token/cursor hết hạn: xóa remote keys và refresh query theo transaction; không xóa local pending drafts.

TTL không bằng server correctness; cache có thể stale trước TTL nếu dữ liệu cập nhật liên tục. UI nên biểu diễn **last updated** và trạng thái “Có thể chưa cập nhật” nếu quan trọng. Khi truy cập lại từ offline, không nói “đã đồng bộ” nếu chưa có server ack.

### 16.6. Một lỗi khó: cursor và rank đổi nhưng Room chưa invalidated

Nếu mạng đã tải trang mới nhưng DAO upsert không làm thay đổi kết quả query observable theo cách mong muốn, PagingSource có thể không cập nhật UI. Cần xác minh các writes chạm bảng/query phù hợp và Room invalidation hoạt động. **Không tự gọi notifyDataSetChanged trên PagingDataAdapter để chữa dữ liệu nguồn sai**. Với local drafts, entity update và membership changes cần transaction/DAO phù hợp để item hiển thị theo đúng filter.

### 16.7. RemoteMediator không thay một sync engine đầy đủ

Paging load trả những phần UI cần xem. Một outbox upload phải chạy ngay cả khi người dùng **không cuộn tới item đó**; delta sync/tombstone cũng có thể cần cập nhật cả các phiếu không nằm trong viewport. Vì vậy **Paging/RemoteMediator và WorkManager/offline sync** có nhiệm vụ bổ trợ, không thể mặc định cái này thay cái kia.

## 17. Xử lý loading, error và empty UX của Paging

Một danh sách có thể đồng thời **hiển thị 40 bản ghi đã cache**, **đang refresh từ mạng** và **append gặp lỗi**. UI chỉ có một isLoading sẽ không diễn đạt đủ.

### 17.1. Ba loại load state cơ bản

| Load type | Đang làm gì? | UX phù hợp |
|---|---|---|
| **refresh** | Tải dữ liệu đầu/generation mới hoặc làm mới | Spinner toàn màn hình nếu chưa có data; nếu có cache, có thể dùng indicator nhỏ |
| **append** | Tải phía sau những item đã có | Footer spinner/retry, giữ item cũ |
| **prepend** | Tải phía trước nếu nguồn hỗ trợ | Header spinner/retry, giữ scroll anchor |

Trong mô hình RemoteMediator, có trạng thái từ **source** và **mediator**; một loại có thể loading trong khi loại kia NotLoading. Khi dùng **CombinedLoadStates**, phải hiểu đang hiển thị **cache local** hay lỗi **network mediator**. Không xóa item Room vì mediator báo lỗi mạng, và không coi source NotLoading là server mới nhất.

### 17.2. Thiết kế các trạng thái empty

~~~text
A. Chưa tải, spinner:
   "Đang tải phiếu..."

B. Load thành công, dữ liệu rỗng thực sự:
   "Chưa có phiếu"

C. Lọc pending, kết quả rỗng:
   "Không có phiếu đang chờ đồng bộ"

D. Offline, cache rỗng:
   "Không có dữ liệu trên thiết bị. Kết nối mạng để tải phiếu."

E. Lỗi ban đầu:
   "Không thể tải danh sách" + Retry

F. Có cache, làm mới lỗi:
   Giữ phiếu cũ + "Không cập nhật được dữ liệu mới"
~~~

Những câu này minh họa; cần bản địa hóa và accessibility. **Empty** không đồng nghĩa **lỗi parse**, **401**, **offline cache empty** hoặc **đã đến cuối danh sách**.

### 17.3. Tính nhất quán khi retry

Khi người dùng nhấn **Retry append**:

- Giữ các item đã được render.
- Dùng cursor/query scope đúng nếu còn hợp lệ.
- Không append lại ID đã có.
- Nếu cursor hết hạn, chuyển sang refresh có thông báo/scroll policy.
- Không tăng số lượng request vô hạn vì nút bị nhấn liên tục.
- Không che các lỗi cần hành động khác, như 401 yêu cầu đăng nhập.

**Retry** một trang GET thường được phép, nhưng backend có thể trả snapshot mới; dùng consistency/dedupe đã định. Với dữ liệu có thể sửa, retry không thay xử lý local edit conflicts.

### 17.4. Accessibility và scroll

Đối với screen reader, nên thông báo một cách tiết chế khi danh sách có trang mới hoặc xảy ra lỗi. Footer Retry phải có accessible label/action và vùng chạm phù hợp. Khi append thành công, không tự dời focus tới đầu danh sách; người dùng phải tiếp tục vị trí đang duyệt. Với dynamic text size, chiều cao row tăng có thể khiến prefetch diễn ra sớm hơn; state machine phải đúng dù item không có chiều cao cố định.

## 18. iOS: URLSession và hợp đồng phân trang có kiểu dữ liệu

SwiftUI không bắt buộc ứng dụng dùng một thư viện tương đương Paging 3. Có thể tự tạo một **pagination store/view model** với async/await, hoặc dùng thư viện phù hợp nếu đã đánh giá kỹ. Cần giữ cùng các bất biến: **request key, query generation, next cursor, ID dedupe và trạng thái initial/append**.

### 18.1. DTO Swift

~~~swift
import Foundation

struct Inspection: Identifiable, Codable, Equatable, Sendable {
    let id: String
    let title: String
    let updatedAt: String
    let syncStatus: String
}

struct InspectionPage: Decodable, Sendable {
    let items: [Inspection]
    let nextCursor: String?
}

protocol InspectionPageFetching: Sendable {
    func fetchPage(
        search: String,
        cursor: String?,
        limit: Int
    ) async throws -> InspectionPage
}
~~~

Đây là một schema giả định trùng API của phần Android. Với sản phẩm thật, server có thể dùng snake_case hoặc ISO date được decode thành Date; cần cấu hình **JSONDecoder** và validation theo hợp đồng. **Sendable** giúp làm rõ việc chuyển giá trị qua các concurrency domains; types thực tế phải thực sự an toàn khi chia sẻ.

### 18.2. URLSession client

~~~swift
import Foundation

enum PagingClientError: Error {
    case invalidURL
    case invalidResponse
    case httpStatus(Int)
}

struct URLSessionInspectionPageClient: InspectionPageFetching {
    let baseURL: URL

    func fetchPage(
        search: String,
        cursor: String?,
        limit: Int
    ) async throws -> InspectionPage {
        let endpoint = baseURL.appendingPathComponent(
            "v1/inspections"
        )

        guard var parts = URLComponents(
            url: endpoint,
            resolvingAgainstBaseURL: false
        ) else {
            throw PagingClientError.invalidURL
        }

        var queryItems = [
            URLQueryItem(name: "limit", value: String(limit)),
            URLQueryItem(name: "search", value: search)
        ]

        if let cursor {
            queryItems.append(
                URLQueryItem(name: "cursor", value: cursor)
            )
        }

        parts.queryItems = queryItems

        guard let url = parts.url else {
            throw PagingClientError.invalidURL
        }

        let request = URLRequest(url: url)
        let (data, response) = try await URLSession.shared.data(
            for: request
        )

        guard let http = response as? HTTPURLResponse else {
            throw PagingClientError.invalidResponse
        }

        guard (200...299).contains(http.statusCode) else {
            throw PagingClientError.httpStatus(http.statusCode)
        }

        return try JSONDecoder().decode(
            InspectionPage.self,
            from: data
        )
    }
}
~~~

Đây là **client tối giản để học**. Ứng dụng thật phải inject URLSession/URLSessionConfiguration, auth request signing, base URL và HTTP error mapping; có thể cần đường refresh token có giới hạn, retry/backoff, timeout và cache policy. **Không gắn access token trong query URL**; auth nên dùng cơ chế được backend hỗ trợ với lưu trữ an toàn. Trong sản phẩm, không log toàn bộ request/response chứa cursor hoặc dữ liệu riêng tư.

### 18.3. Vì sao cần một interface/protocol?

Tách **InspectionPageFetching** khỏi URLSession để UI state machine có thể được kiểm thử bằng fake service:

~~~text
Production:
  InspectionPageFetching -> URLSession + backend

Tests:
  InspectionPageFetching -> FakePages(
    cursor=nil: [A,B,C], next="C2"
    cursor=C2 : [D,E],   next=nil
  )
~~~

Nhờ vậy, test có thể chủ động làm request C2 trả muộn, trả 429, trả cùng cursor hoặc một bản ghi trùng A mà không cần phụ thuộc Internet.

## 19. iOS: @MainActor pagination store và SwiftUI List

Một **ObservableObject** quản lý state UI dưới MainActor giúp giảm race khi nhiều callback cùng cập nhật danh sách. Tuy vậy, **actor isolation không tự bảo đảm mọi request luôn về theo thứ tự phát đi**: sau await, state có thể đã thuộc query mới. Cần **generation ID** trước khi commit.

### 19.1. Mẫu model có refresh, append và dedupe

~~~swift
import SwiftUI

@MainActor
final class InspectionFeedModel: ObservableObject {
    @Published private(set) var items: [Inspection] = []
    @Published private(set) var isLoading = false
    @Published private(set) var hasMore = true
    @Published private(set) var errorMessage: String?

    private let api: any InspectionPageFetching
    private var searchText = ""
    private var nextCursor: String?
    private var generation: UInt64 = 0
    private var activeTask: Task<Void, Never>?

    init(api: any InspectionPageFetching) {
        self.api = api
    }

    func refresh(search: String) {
        generation &+= 1
        activeTask?.cancel()

        searchText = search
        items = []
        nextCursor = nil
        hasMore = true
        errorMessage = nil
        isLoading = true

        let epoch = generation
        activeTask = Task { [weak self] in
            await self?.loadPage(cursor: nil, epoch: epoch)
        }
    }

    func appendIfNearEnd(current: Inspection) {
        guard !isLoading, hasMore else { return }

        guard let index = items.firstIndex(
            where: { $0.id == current.id }
        ) else { return }

        let threshold = max(0, items.count - 5)
        guard index >= threshold else { return }

        isLoading = true
        errorMessage = nil

        let cursor = nextCursor
        let epoch = generation

        activeTask = Task { [weak self] in
            await self?.loadPage(cursor: cursor, epoch: epoch)
        }
    }

    func retryIfPossible() {
        guard !isLoading else { return }

        if items.isEmpty {
            refresh(search: searchText)
            return
        }

        guard hasMore else { return }
        isLoading = true
        errorMessage = nil

        let cursor = nextCursor
        let epoch = generation

        activeTask = Task { [weak self] in
            await self?.loadPage(cursor: cursor, epoch: epoch)
        }
    }

    private func loadPage(
        cursor: String?,
        epoch: UInt64
    ) async {
        do {
            let page = try await api.fetchPage(
                search: searchText,
                cursor: cursor,
                limit: 20
            )

            guard !Task.isCancelled, epoch == generation else {
                return
            }

            // Không nhận cùng cursor làm trạng thái tiến tiếp.
            if let next = page.nextCursor, next == cursor {
                isLoading = false
                errorMessage = "Cursor không tiến"
                return
            }

            var seen = Set(items.map { $0.id })

            for incoming in page.items {
                if seen.insert(incoming.id).inserted {
                    items.append(incoming)
                } else if let index = items.firstIndex(
                    where: { $0.id == incoming.id }
                ) {
                    // Demo chỉ gán mới; production kiểm revision.
                    items[index] = incoming
                }
            }

            nextCursor = page.nextCursor
            hasMore = page.nextCursor != nil
            isLoading = false
        } catch {
            guard !Task.isCancelled, epoch == generation else {
                return
            }

            isLoading = false
            errorMessage = "Không tải được trang"
        }
    }
}
~~~

**Đây là mô hình học tập có giới hạn cố ý:**

- **isLoading** chặn append trùng khi SwiftUI onAppear của nhiều row chạy gần nhau.
- **generation** ngăn response request cũ ghi vào query mới ngay cả khi cancellation không đủ.
- **Set ID** ngăn append bản ghi trùng. Cập nhật item đang có ở đây là **last response wins**, không bảo đảm revision đúng khi server/live data thay đổi; triển khai thực phải so version/dirty local state theo mục 8–9.
- **cursor không tiến** được coi là lỗi. Để chống chu kỳ dài A→B→A, cần lưu cursor history có giới hạn theo generation hoặc backend validation; không giữ vô hạn mọi cursor.
- **refresh** xóa các item trước khi request; sản phẩm offline-first nên **giữ cache cũ trong khi refresh**, có error state riêng và data store bền vững.
- **retryIfPossible** khi không có item bắt đầu lại trang đầu, còn khi đã có item retry cursor hiện tại; cần phân biệt “append error” và “refresh error” trong UI production.
- Nếu API phản hồi trang rỗng với nextCursor mới, hasMore vẫn true. Guard tránh loop, có giới hạn request không tiến về mặt kết quả khi backend sai.
- Trong example này, **searchText** được lấy trong loadPage khi task chạy, nhưng nếu đổi query trước khi task bắt đầu, epoch sẽ chặn commit sau await; production có thể snapshot search per request để trace và test dễ hơn.
- **@MainActor** đảm bảo state mutation chạy trên main actor; nếu async method có await, actor có thể interleave event mới, do đó **epoch phải kiểm sau await**.
- Model cần được sở hữu bởi View/scene có vòng đời phù hợp; nếu người dùng đổi account, phải reset cache/epoch và check authorization trước khi hiển thị.

### 19.2. Một cải tiến: query snapshot cho mỗi request

Để loại bỏ bất định về searchText khi task chưa bắt đầu, truyền query đã capture:

~~~swift
private func startLoad(
    cursor: String?,
    epoch: UInt64,
    query: String
) {
    activeTask = Task { [weak self] in
        await self?.loadPage(
            cursor: cursor,
            epoch: epoch,
            search: query
        )
    }
}
~~~

Đoạn này là **hướng refactor**, cần đổi chữ ký loadPage để nhận search và dùng nó khi gọi api.fetchPage; không dùng trực tiếp song song với code mục 19.1 nếu chưa sửa chữ ký. Mục tiêu là request được gắn **(query, cursor, epoch)** bất biến; khi request về, chỉ commit nếu current epoch/query còn khớp.

### 19.3. SwiftUI List tải khi gần cuối

~~~swift
import SwiftUI

struct InspectionListScreen: View {
    @ObservedObject var model: InspectionFeedModel

    var body: some View {
        List {
            ForEach(model.items) { item in
                VStack(alignment: .leading, spacing: 6) {
                    Text(item.title)
                    Text(item.syncStatus)
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
                .onAppear {
                    model.appendIfNearEnd(current: item)
                }
            }

            if model.isLoading {
                ProgressView("Đang tải...")
            }

            if let message = model.errorMessage {
                VStack(alignment: .leading, spacing: 8) {
                    Text(message)
                    Button("Thử lại") {
                        model.retryIfPossible()
                    }
                }
            }

            if !model.isLoading &&
                model.items.isEmpty &&
                model.errorMessage == nil {
                Text("Chưa có phiếu")
            }
        }
        .navigationTitle("Danh sách phiếu")
        .task {
            if model.items.isEmpty && !model.isLoading {
                model.refresh(search: "")
            }
        }
        .toolbar {
            Button("Làm mới") {
                model.refresh(search: "")
            }
        }
    }
}
~~~

**onAppear có thể chạy nhiều lần** khi SwiftUI xây lại View hoặc cell vào lại viewport; **không gọi network trực tiếp** ở callback row mà truyền qua store có guard/generation. Với trạng thái error, nút Retry có thể xuất hiện trong List; sản phẩm nên phân biệt initial/append và giữ scroll/focus khi mạng lỗi.

Một lỗi cần tránh trong snippet này nếu người dùng refresh thất bại lúc danh sách rỗng: **.task** có thể được gọi lại sau khi View xuất hiện và trigger một refresh mới theo guard, tùy vòng đời. Production nên có **initialLoadAttempted** hoặc state machine để không retry tự động vô hạn chỉ vì View xuất hiện lại; nút Retry phải có tác dụng rõ.

### 19.4. SwiftUI có thể hiển thị cache nhưng không tự lưu cache

**@ObservedObject** và **@StateObject** là công cụ quản lý/quan sát object; không thay Core Data/SwiftData/SQLite/file bền vững. Nếu yêu cầu offline-first, repository nên lưu các trang và remote keys vào persistent store, model theo dõi query/cache và UI render snapshot. Trong SwiftUI, có thể dùng cơ chế quan sát phù hợp SDK hoặc một publisher/AsyncSequence để cập nhật state khi database thay đổi.

### 19.5. async/await không bỏ được yêu cầu chống duplicate

~~~mermaid
sequenceDiagram
    participant UI as SwiftUI
    participant M as @MainActor Model
    participant S as URLSession
    UI->>M: onAppear item gần cuối
    M->>M: isLoading = true, epoch=7
    M->>S: GET cursor C2
    UI->>M: onAppear item khác gần cuối
    M-->>UI: Bỏ qua (isLoading)
    UI->>M: Đổi search, epoch=8, cancel C2
    M->>S: GET page đầu của search mới
    S-->>M: Response C2 cũ về
    M->>M: epoch 7 != 8 -> bỏ kết quả
    S-->>M: Response epoch 8
    M-->>UI: Render snapshot mới
~~~

Điều cần chứng minh là **response thuộc generation nào** và **nó có được phép sửa state hiện tại không**, không chỉ đếm số lần gọi Task.cancel.

## 20. Chọn kiến trúc theo nền tảng và yêu cầu sản phẩm

| Yêu cầu | Android | iOS |
|---|---|---|
| List online có nhiều trang | Paging 3 + network PagingSource | async/await + pagination model hoặc library phù hợp |
| Danh sách offline-first | Room PagingSource + RemoteMediator | Persistent cache (Core Data/SwiftData/SQLite) + fetch controller |
| React khi cache thay đổi | Room invalidation/Flow/PagingData | Observation/Combine/AsyncSequence/NSFetchedResultsController tùy stack |
| Identity/diff | Stable ID trong DiffUtil/Paging adapter | Identifiable/ID trong List, UICollectionViewDiffableDataSource |
| Refresh/load more | Paging load states | State machine do app/library quản lý |
| Hủy query cũ | Paging generation/flatMapLatest | Task.cancel + generation ID + check sau await |
| App background | UI collection dừng theo lifecycle; repository/outbox riêng | Scene/Task lifecycle; repository/background policy riêng |
| Ảnh thumbnail | Coil/Glide hoặc loader có cache/cancel | AsyncImage hoặc image loader/cache tùy nhu cầu |
| Xử lý lỗi | LoadState.Error/retry | State error + retry có key/cursor đúng |
| Bảo mật cache | Session-scoped DB/query keys, logout invalidation | Account-scoped store/cache và permission checks |

### 20.1. Flutter/React Native không thay hợp đồng server

Nếu chọn Flutter hoặc React Native, vẫn phải giải quyết đúng offset shift, cursor expiry, global sort, dedupe ID, query generation, offline cache, background sync, scroll restoration và permission. Framework có thể cung cấp list virtualization hoặc package infinite scroll, nhưng **không tự tạo snapshot consistency**.

### 20.2. Khi nào dùng giải pháp sẵn có?

Sử dụng một thư viện paging đáng tin và có test phù hợp thường tiết kiệm công sức hơn tự viết controller, nhất là khi cần load state, cancellation, placeholders, diffing và lifecycle. Tuy nhiên, nếu API có **cursor semantics đặc thù, multiple-source merge hoặc offline conflict**, vẫn phải thiết kế repository/API contract riêng.

### 20.3. Một nguyên tắc chung

**Phân trang là thuật toán điều phối dữ liệu; danh sách native là phần trình bày.** Hai nền tảng có thể dùng công cụ khác nhau mà vẫn giữ cùng outcome: không duplicate, không bỏ sót theo cam kết backend, không lộ account, lỗi append không xóa dữ liệu cũ và dữ liệu đã commit vẫn truy cập được sau khi ứng dụng bị hệ thống kết thúc.

## 21. Đo hiệu năng, tính đúng và độ tin cậy

Một danh sách “cuộn có vẻ mượt” hoặc một API “trả đủ 20 phần tử” chưa đủ để kết luận pagination tốt. Cần **đo tốc độ, băng thông, bộ nhớ, độ đầy đủ và tính nhất quán**, gắn với query, device và trạng thái mạng. Tính đúng đắn của dữ liệu vẫn quan trọng hơn những tối ưu khiến UI chỉ trông nhanh hơn.

### 21.1. Các chỉ số quan trọng

| Chỉ số | Ý nghĩa | Bối cảnh cần ghi |
|---|---|---|
| **Time to first content** | Từ lúc mở màn hình tới khi hàng hữu ích đầu tiên xuất hiện | Cold/warm cache, thiết bị, loại mạng |
| **Page response latency** | Thời gian request một cursor/offset | Status code, page size, backend region |
| **Scroll stall/frame time** | Khung hình chậm khi cuộn, dựng row hoặc decode ảnh | OS, text scale, ảnh, CPU/RAM |
| **Requests/session** | Số GET danh sách trong một phiên | Scroll depth, refresh, filter, retry |
| **Bytes/session** | Băng thông metadata và thumbnail | Compression, cache hit, prefetch |
| **Raw duplicate IDs** | Số bản ghi nhận từ server có ID trùng trong generation | QueryKey, sort, server revision |
| **Visible duplicate rows** | Số ID bị render nhiều hơn một lần | Sau logic merge/dedupe |
| **Missing expected IDs** | Số ID đáng lẽ có nhưng thiếu | Chỉ kết luận khi có snapshot chuẩn |
| **Append failure rate** | Phần trăm lần tải trang kế thất bại | Timeout, 429, 5xx, mạng |
| **Retry success rate** | Tỷ lệ retry phục hồi thành công | Cursor expiry, backoff, user action |
| **Cache freshness** | Tuổi snapshot hiển thị và tỷ lệ cache hit | Policy TTL, account, nguồn cập nhật |
| **Peak memory** | Dung lượng tối đa trong phiên cuộn dài | Image cache, JSON decode, list cache |

Không thể đo **missing items** chính xác chỉ bằng cách so số lượng hàng đang có với một **total** có thể thay đổi. Để kết luận “không bỏ sót”, cần tập dữ liệu kiểm thử bất biến, backend snapshot hoặc một bản export authoritative có cùng query và sort.

### 21.2. Ví dụ tính duplicate ratio

~~~text
Raw duplicate ratio =
  (số bản ghi nhận được - số ID duy nhất) / số bản ghi nhận được

Giả định cùng một query generation:
  Trang 1: A, B, C
  Trang 2: C, D, E
  Raw records = 6
  Distinct IDs = 5
  Raw duplicate ratio = 1 / 6 ≈ 16,7%

Sau khi client merge theo ID:
  Visible duplicate rows = 0

Nhưng:
  Không suy từ đó rằng không có ID bị bỏ sót.
~~~

Ví dụ offset shift ở mục 4 cho thấy **một danh sách không còn duplicate vẫn có thể thiếu bản ghi**. Cần xem raw metrics bên cạnh UI outcome và consistency contract.

### 21.3. Log truy vết nhưng không lộ dữ liệu

Một cấu trúc telemetry được khuyến nghị:

~~~text
queryHash        = q-b71
generation       = 14
loadType         = append
cursorHash       = c-82e
pageSize         = 20
receivedCount    = 18
newIdsCount      = 17
updatedIdsCount  = 1
nextCursorExists = true
latencyMs        = 241
httpStatus       = 200
source           = network
~~~

Đây là trace giả định. Không log **raw cursor, access token, tên phiếu riêng tư, địa chỉ, hình ảnh hoặc vị trí nhạy cảm**. Cursor có thể được server mã hóa kèm metadata người dùng; không mặc định token opaque là vô hại khi hiển thị trong analytics. Sử dụng ID giả hoặc hash được kiểm soát để liên hệ các sự kiện mà không phục hồi dữ liệu cá nhân.

### 21.4. Đo trên những điều kiện có rủi ro

- Wi-Fi nhanh và mạng di động RTT cao, dao động.
- Mất mạng giữa trang, offline rồi kết nối lại.
- Cache rỗng, cache còn dữ liệu và cache stale.
- Danh sách vài item, hàng nghìn item và row có ảnh thumbnail.
- Android phone cấu hình thấp, tablet/foldable thuộc phạm vi hỗ trợ.
- iPhone nhỏ, iPad cửa sổ thu hẹp và Dynamic Type lớn.
- Cuộn nhanh xuống sâu, đổi filter khi append, nhấn Retry liên tiếp.
- App chuyển nền, quay lại hoặc được hệ thống khôi phục sau process death.

**Không suy hiệu năng sản phẩm từ simulator chạy một danh sách 10 hàng**. Cần đo trên build, backend, thiết bị/mạng đại diện và ghi phân bố thay vì chỉ một lần chạy thuận lợi.

### 21.5. Tối ưu theo nguyên nhân

| Triệu chứng | Điều cần phân tích trước |
|---|---|
| Trang đầu lâu xuất hiện | RTT, payload, index server, auth, cache, JSON decoding |
| Cuộn giật | Bitmap decode, row layout, diffing, xử lý main thread |
| Request quá nhiều | Prefetch, onAppear lặp, Pager tạo lại, retry loop |
| RAM tăng liên tục | Bitmap cache, giữ quá nhiều snapshot, task không hủy |
| ID thiếu/trùng | Sort, cursor/offset semantics, generation, merge/version |
| Dữ liệu sai tài khoản | Cache key, session isolation, authorization, logout |
| Lỗi scroll anchor | Stable ID, refresh key, item reorder và layout change |

Tăng pageSize có thể giảm round trips nhưng tăng bytes và áp lực bộ nhớ; nó **không sửa** một cursor sai hoặc logic dedupe có thể làm mất dữ liệu.

## 22. Kiểm thử phân trang: dữ liệu tĩnh và dữ liệu đang đổi

Một chiến lược test tốt tách **hợp đồng server**, **controller/state machine**, **cache/repository**, **UI/lifecycle**. Tạo các chuỗi failure bằng fake API có thể điều khiển thứ tự, không chỉ chạy vài lần trên mạng thật và chờ lỗi xảy ra.

### 22.1. Ma trận kiểm thử

| Mã | Tình huống | Diễn biến | Kỳ vọng |
|---|---|---|---|
| P01 | Trang đầu | API trả A/B/C | Render đúng thứ tự và ID |
| P02 | Hai trang liên tiếp | Page1 A/B/C; page2 D/E | Một danh sách A/B/C/D/E |
| P03 | Trang cuối | nextCursor=null | End-of-list, không request thêm |
| P04 | Trang rỗng có nextCursor | items=[] nhưng token mới | Theo contract, không tự kết luận end |
| P05 | Cursor lặp | C2 trả C2 | Có lỗi/guard, không loop vô hạn |
| P06 | Chu kỳ cursor dài | A→B→A | Phát hiện/giới hạn an toàn |
| P07 | ID trùng giữa trang | C xuất hiện hai lần | Render một C, chọn content theo revision |
| P08 | Offset insert | Thêm X vào đầu giữa hai GET | Phát hiện duplicate, không cam kết snapshot sai |
| P09 | Offset delete | Xóa B trước request offset tiếp | Có thể thiếu D, test nêu giới hạn hợp đồng |
| P10 | Trùng sort key | Nhiều item có updatedAt bằng nhau | Tie-breaker bằng ID, không skip/duplicate |
| P11 | Item đổi updatedAt | D nhảy qua boundary | Kết quả theo consistency policy |
| P12 | Append timeout | Đã có 40 hàng | Giữ 40 hàng, footer Retry |
| P13 | Initial error | Cache rỗng | Full-screen error có retry rõ |
| P14 | Offline cache | DB có A/B, API mất kết nối | A/B xem được, stale/offline được báo |
| P15 | Refresh lỗi | Đang có cache | Cache không bị xóa ngoài policy |
| P16 | Filter đổi trong append | G1 về sau G2 | Response G1 không làm bẩn G2 |
| P17 | Search đổi nhanh | Query “A” rồi “AB” | Response A không ghi đè AB |
| P18 | onAppear kích hoạt hai lần | Cùng item gần cuối | Một append/cursor/generation |
| P19 | Cuộn nhanh | Qua nhiều vùng near-end | Không request storm hoặc lỗi index |
| P20 | Local draft được sync | LOCAL-7 → INSP-921 | Một row, selection đúng |
| P21 | Remote page cũ | A đang dirty local | Không ghi đè local edit |
| P22 | Tombstone | Server xóa A | Cache/route theo deletion policy |
| P23 | Cursor/snapshot hết hạn | Server từ chối continuation | Refresh có kiểm soát |
| P24 | 401/403 | Session hết hoặc mất quyền | Không lộ cache tài khoản cũ |
| P25 | 429 | Server trả Retry-After | Giới hạn retry và backoff |
| P26 | ETag/cache scope | Hai account cùng query URL | Không dùng cache xuyên account |
| P27 | Background giữa append | App rời foreground | UI collection/Task cleanup hợp lý |
| P28 | Process death | Room còn data/remote key | Phục hồi hợp lệ từ store |
| P29 | Nhiều endpoint, một lỗi | A thành công, B thất bại | Rõ partial result hay lỗi theo contract |
| P30 | Global ranking | A100/A90, B105/B99 | Top K theo frontier, không sort thiếu |
| P31 | Accessibility | Font lớn, TalkBack/VoiceOver | Footer Retry/Loading có semantics |
| P32 | Đổi query khi scroll sâu | Từ item thứ 70 sang search khác | Không dùng cursor hay index cũ |
| P33 | Thumbnail đến muộn | Cell A chuyển thành B | Không hiển thị ảnh A trên row B |
| P34 | Snapshot expiry | Revision hết hiệu lực ở giữa | Restart theo policy, không ghép sai snapshot |
| P35 | Filter và trạng thái sync | Worker chuyển A pending→synced | A biến mất khỏi pending filter, vẫn còn trong DB |

Ma trận là **kịch bản yêu cầu kiểm thử**, không phải kết quả đã chạy. Ghi riêng các thông số API contract, phiên bản backend, build, OS và thiết bị khi thực thi.

### 22.2. Unit test PagingSource với fake API

~~~kotlin
import androidx.paging.PagingSource
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class FakeInspectionApi : InspectionApi {
    override suspend fun listInspections(
        limit: Int,
        cursor: String?,
        search: String,
    ): InspectionPageDto {
        return when (cursor) {
            null -> InspectionPageDto(
                items = listOf(
                    InspectionDto("A", "Phiếu A", "2026-12-01T09:00:00Z", "synced"),
                    InspectionDto("B", "Phiếu B", "2026-12-01T08:00:00Z", "synced")
                ),
                nextCursor = "C2"
            )
            "C2" -> InspectionPageDto(
                items = listOf(
                    InspectionDto("C", "Phiếu C", "2026-12-01T07:00:00Z", "pending")
                ),
                nextCursor = null
            )
            else -> error("Cursor không nằm trong fake fixture")
        }
    }
}

class InspectionPagingSourceTest {
    @Test
    fun firstPageReturnsExpectedCursor() = runTest {
        val source = InspectionNetworkPagingSource(
            api = FakeInspectionApi(),
            search = ""
        )

        val result = source.load(
            PagingSource.LoadParams.Refresh(
                key = null,
                loadSize = 2,
                placeholdersEnabled = false
            )
        )

        assertTrue(result is PagingSource.LoadResult.Page)
        assertEquals(listOf("A", "B"), result.data.map { it.id })
        assertEquals("C2", result.nextKey)
    }
}
~~~

Test này kiểm happy path và cursor theo **hợp đồng giả định** của phần Android. Khi mang vào project cần dependencies Paging Runtime/kotlinx-coroutines-test và framework test thích hợp. Bổ sung test cho cursor lặp, cancellation, exception, loadSize, refresh key và nhiều generation.

### 22.3. Unit test hàm merge theo ID và revision

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals

class MergeByIdTest {
    @Test
    fun keepsOneRowPerBusinessId() {
        val current = listOf(
            InspectionRow("A", "A cũ", 1),
            InspectionRow("B", "B", 1)
        )
        val incoming = listOf(
            InspectionRow("A", "A mới", 2),
            InspectionRow("C", "C", 1)
        )

        val merged = mergeById(current, incoming)

        assertEquals(listOf("A", "B", "C"), merged.map { it.id })
        assertEquals(2L, merged.first().revision)
    }
}
~~~

Test dựa vào hàm đơn giản ở mục 8, **chưa** chứng minh global sort, local dirty, deletion hay snapshot consistency. Cần test thêm revision incoming nhỏ hơn, bằng nhau, pending local edit và một bản ghi tombstone.

### 22.4. iOS fake client và tác vụ đến muộn

Một kịch bản XCTest có thể điều khiển bằng fake actor:

~~~text
1. fetch(nil, query=all) -> [A,B,C], cursor=C2.
2. fetch(C2, query=all) bị giữ chưa hoàn thành.
3. User đổi query=pending; epoch tăng, cancel C2.
4. fetch(nil, query=pending) -> [D,E], nextCursor=nil.
5. Giải phóng response C2 cũ sau response mới.
6. Assert UI chỉ có D/E, không có A/B/C của generation cũ.
7. Trigger onAppear hai lần, assert chỉ một append hợp lệ.
~~~

Khi viết XCTest async thật, có thể dùng fake actor hoặc checked continuations **được resume đúng một lần** và dọn tài nguyên khi Task cancel. Không dựa vào sleep thực tế để hy vọng request về theo thứ tự cần kiểm.

### 22.5. Integration test backend với snapshot

Nếu backend cam kết snapshot:

1. Tạo dữ liệu có tie timestamp và ID xác định.
2. Gọi trang đầu, giữ snapshot/cursor.
3. Thêm/sửa/xóa item trước khi tải trang sau.
4. Tiếp tục với cùng snapshot theo API.
5. Thu tất cả ID, so với snapshot authoritative đã ghi.
6. Thử snapshot hết hạn và chính sách reset.
7. Thử cursor/query của tài khoản A với tài khoản B, xác minh không rò dữ liệu.

Nếu backend chỉ cam kết eventual consistency, **không chấm nó theo một bảo đảm snapshot chưa tồn tại**; đánh giá duplicate/missing theo phiên và tính hội tụ qua refresh/delta sync.

### 22.6. Mẫu bằng chứng tái hiện

~~~text
Test ID       : PAGING-CURSOR-08
Build         : [app/backend version thực tế]
Account       : tài khoản giả dùng cho test
QueryKey      : pendingOnly=false, updatedAt DESC, id DESC
Page size     : 3
Initial data  : A,B,C,D,E,F
Sequence      : GET đầu [A,B,C] -> server thêm X ->
                GET cursor tiếp sau C
Expected      : Không nhân ID trong UI, thứ tự đúng contract;
                X có thể chưa xuất hiện trước refresh
Observed      : [Chỉ điền sau khi chạy]
Evidence      : log đã ẩn cursor/token, danh sách ID giả, latency
~~~

Không ghi PASS chỉ vì code trông hợp lý. Mọi kết luận nên có điều kiện tái hiện, số lần request quan sát, dữ liệu kỳ vọng và dữ liệu thực nhận.

## 23. Bài tập thực hành: FieldNotes với cursor, cache và bộ lọc

### 23.1. Đề bài và dữ kiện

Ứng dụng mẫu **FieldNotes** có API danh sách theo cursor và khả năng truy cập ngoại tuyến. Server sắp xếp theo **updatedAt DESC, id DESC**; client hiển thị mỗi phiếu đúng một hàng theo identity ổn định, giữ bản nháp cục bộ và có bộ lọc “Chờ đồng bộ”.

Các bản ghi **giả định** tại thời điểm đầu:

| ID | updatedAt (UTC) | Trạng thái | Nguồn |
|---|---|---|---|
| **A** | 2026-12-01 10:00 | synced | Server |
| **B** | 2026-12-01 09:00 | synced | Server |
| **C** | 2026-12-01 08:00 | pending | Server/cache |
| **D** | 2026-12-01 07:00 | synced | Server |
| **E** | 2026-12-01 06:00 | pending | Server/cache |
| **F** | 2026-12-01 05:00 | synced | Server |
| **LOCAL-7** | 2026-12-01 11:00 | pending | Nháp cục bộ chưa có server ID |

Giả định:

- Server trả **tối đa 3 item/trang**, dùng opaque cursor và nextCursor=null khi hết.
- Cursor theo **keyset** có thể tiếp tục dựa vào sort key và tie-breaker của item cuối.
- Dữ liệu server có thể thay đổi giữa các request; **không có snapshot cố định** ngoài quy tắc keyset đã nêu.
- LOCAL-7 **không nằm trong kết quả API** cho tới khi đồng bộ tạo bản ghi trên server.
- Cả phiếu server và bản nháp cục bộ được lưu trong cache với policy về ID, sync status và version.
- UI không được báo server synced chỉ vì lưu cục bộ thành công.

### 23.2. Chuỗi sự kiện thực hành

~~~text
T0. GET first page:
    [A, B, C], nextCursor=CUR-2

T1. Server thêm X với updatedAt 11:30 vào đầu danh sách.

T2. GET tiếp bằng CUR-2:
    [D, E, F], nextCursor=null
    (giả định các bản ghi D/E/F không đổi sort key)

T3. Client tổng hợp cache server với LOCAL-7 pending.

T4. Người dùng bật pendingOnly=true.
    UI lọc những item pending đang có trong cache.

T5. Người dùng tắt bộ lọc rồi mở chi tiết C,
    ngay sau đó mở chi tiết E.
    Callback/truy vấn C trả về muộn hơn E.

T6. App offline. Người dùng sửa LOCAL-7 và nhấn Lưu.
    Repository commit nháp và outbox theo transaction.

T7. Worker đồng bộ LOCAL-7, server trả serverID=INSP-921.
    Repository gắn local ID với server ID trong transaction.

T8. Người dùng refresh sau khi có mạng trở lại.
    Một response của query generation trước đến muộn.

T9. Android/iOS process bị hệ thống thu hồi rồi app khởi động lại.
~~~

**Không có phép cộng trừ số liệu ẩn.** X được thêm phía trước A, nên keyset cursor tiếp sau C **không tự đưa X vào trang T2**. X chỉ xuất hiện khi client refresh hoặc có cơ chế delta/realtime thích hợp. Tất cả ID, timestamp và trạng thái được tạo cho bài tập; không dùng dữ liệu người thật.

### 23.3. Yêu cầu người học

1. Viết JSON response hợp lệ cho **T0** và **T2**, có mảng items và nextCursor.
2. Vẽ sơ đồ **API → repository/cache → PagingData/UiState → danh sách**.
3. Giải thích vì sao offset có thể trùng/thiếu khi thêm X, còn keyset theo ranh giới C vẫn đi tiếp D/E/F trong dữ kiện này.
4. Tính **tập ID server đã cache sau T2**, rồi mô tả cách thêm LOCAL-7 ở T3 mà không giả vờ nó đã đồng bộ.
5. Với pendingOnly=true ở T4, liệt kê những item pending **trong cache hiện có**; không suy rằng đó là mọi phiếu pending trên server.
6. Thiết kế state machine ngăn gửi hai lần GET CUR-2 khi cuộn nhanh hoặc onAppear được gọi nhiều lần.
7. Viết pseudo-code hoặc Kotlin mergeById có revision check; mô tả hạn chế khi backend không có server revision.
8. Phác thảo **Android PagingSource/RemoteMediator, Pager và UI LoadState** với Retry.
9. Phác thảo **Swift URLSession + @MainActor store**, query generation và guard khi append.
10. Ở T5, giải thích cách response C đến muộn không ghi đè màn hình đang xem E.
11. Ở T7, giải thích ánh xạ LOCAL-7 → INSP-921 để không tạo hai hàng hoặc mất selection.
12. Ở T8, mô tả cách bỏ response cũ, transaction cache và chính sách refresh.
13. Ở T9, phân loại dữ liệu nào phục hồi từ DB và dữ liệu nào chỉ là state RAM có thể mất.
14. Thiết kế ít nhất **10 ca kiểm thử** từ mục 22, bao gồm cursor cycle, duplicate ID, append error, offset shift, account switch, offline và local conflict.
15. Đề xuất tối thiểu **ba chỉ số đo** để so hiệu quả page size/prefetch trước và sau khi tối ưu.

### 23.4. Đáp án gợi ý: hai response đầu

Response T0:

~~~json
{
  "items": [
    { "id": "A", "updatedAt": "2026-12-01T10:00:00Z" },
    { "id": "B", "updatedAt": "2026-12-01T09:00:00Z" },
    { "id": "C", "updatedAt": "2026-12-01T08:00:00Z" }
  ],
  "nextCursor": "CUR-2"
}
~~~

Response T2:

~~~json
{
  "items": [
    { "id": "D", "updatedAt": "2026-12-01T07:00:00Z" },
    { "id": "E", "updatedAt": "2026-12-01T06:00:00Z" },
    { "id": "F", "updatedAt": "2026-12-01T05:00:00Z" }
  ],
  "nextCursor": null
}
~~~

Hai JSON rút gọn trường title/syncStatus để tập trung vào pagination. Với schema API production yêu cầu đầy đủ các trường, response thật phải chứa chúng.

### 23.5. Đáp án gợi ý: kết quả từng thời điểm

| Thời điểm | Kết quả/giải thích |
|---|---|
| **T0** | Cache server có A/B/C theo thứ tự updatedAt giảm dần. |
| **T1** | X mới được thêm ở đầu server; client chưa nhận X. |
| **T2** | Cache server có A/B/C/D/E/F; X vẫn chưa có do cursor tiếp sau C. |
| **T3** | UI có thể thêm LOCAL-7 ở vị trí theo policy (updatedAt 11:00, thường trước A); hiển thị pending/local. |
| **T4** | Trong cache đang có C, E và LOCAL-7 pending; không tuyên bố server chỉ có ba pending item. |
| **T5** | SelectedID/generation chuyển sang E; cancel collection C và kiểm ID trước khi commit kết quả. |
| **T6** | Ghi nháp và outbox thành công mới báo “Đã lưu trên thiết bị — chờ đồng bộ”. |
| **T7** | Gắn localId LOCAL-7 với serverId INSP-921, hợp nhất một entity/route và cập nhật status đã xác nhận. |
| **T8** | Response epoch cũ bị loại; cache memberships, version và cursor được cập nhật theo transaction. |
| **T9** | Đọc lại từ Room/SQLite và outbox; không dựa vào StateFlow/@Published/Task cũ trong RAM. |

**Lưu ý:** T7 giả định server đã xác nhận tạo phiếu, nhưng không tự chứng minh mọi ảnh đính kèm lớn đã upload hoàn tất. Nếu sản phẩm có nhiều loại đồng bộ, status phải phản ánh từng bước hoặc contract tổng hợp rõ ràng.

### 23.6. Đáp án gợi ý: state và identity

~~~mermaid
flowchart TD
    API["Paginated API, cursor"] --> F["Repository fetch"]
    F --> TX["Transaction: entities + memberships + remote keys"]
    DRAFT["Local draft + outbox"] --> TX
    TX --> DB["Room / SQLite source of truth"]
    DB --> Q["Observable query theo queryKey"]
    Q --> VIEW["Android PagingData hoặc iOS UI state"]
    VIEW -- "Refresh / Load more" --> F
    WORKER["Sync worker"] --> TX
    WORKER --> API
~~~

Ở production, worker gửi/nhận phản hồi qua API và repository chứ không tự mở transaction liên tục trong UI; sơ đồ rút gọn đường dữ liệu để người học tập trung phân biệt **fetch**, **cache** và **render**.

**Khóa chống trùng append** có thể xét bộ ba (generation, queryKey, cursor) và một cờ inFlight. Nếu request đã chạy, request thứ hai cùng bộ ba được bỏ qua hoặc chờ theo hợp đồng. Sau response thành công, cập nhật cursor và state atomically với dữ liệu; khi lỗi, giữ cursor để Retry. Khi refresh tạo generation mới, response cũ không được commit.

**Identity bản nháp** có thể dùng một stable local UUID cho UI, lưu serverId tùy chọn trong entity và operationId cho sync; khi server trả INSP-921, cập nhật mapping thay vì append một object mới độc lập. Nếu app chọn chuyển identity, mọi foreign references, selected route và DiffUtil/SwiftUI identity cần được cập nhật đồng nhất.

### 23.7. Câu hỏi tự kiểm tra nâng cao

**Câu 1.** Tại sao X không tự xuất hiện trong GET CUR-2?

**Đáp án:** X nằm phía trước sort key của C, còn CUR-2 là ranh giới để đọc phía sau C. Cần refresh, delta sync hoặc một live update để biết item vừa được thêm.

**Câu 2.** Một trang có 3 item nhưng 2 ID đã có trong cache. Có được cập nhật nextCursor không?

**Đáp án:** Có thể, nếu API cung cấp token tiến hợp lệ và dữ liệu/cursor được commit theo hợp đồng. Không đánh dấu endReached chỉ vì trang mới chỉ có 1 ID sau dedupe. Cần guard trường hợp cursor không tiến hoặc vòng lặp.

**Câu 3.** Nạp 20 phiếu từ Assigned và 20 phiếu từ Recent rồi sắp xếp có chắc là top 40 toàn cục?

**Đáp án:** Không. Một nguồn có thể chứa nhiều phiếu mới ở trang sau nhưng những phiếu đó đáng ra nằm trước các phiếu đã tải từ nguồn kia. Cần endpoint tổng hợp hoặc thuật toán merge nhiều nguồn với frontier.

**Câu 4.** Vì sao cache key chỉ là page=2 không đủ?

**Đáp án:** Trang phụ thuộc account, query/filter, sort, snapshot, page size và quyền. Dùng key quá chung có thể trả dữ liệu sai và thậm chí lộ dữ liệu khác tài khoản.

**Câu 5.** Items rỗng nhưng nextCursor khác null có phải hết không?

**Đáp án:** Không nhất thiết. Theo hợp đồng API, có thể còn continuation; cần chặn trường hợp token lặp/không tiến hoặc response liên tiếp vô nghĩa, không suy từ items.isEmpty() khi API định nghĩa end bằng cursor.

**Câu 6.** Khi offline, danh sách có thể cuộn để xem những trang server chưa lưu cache không?

**Đáp án:** Không. UI có thể hiển thị dữ liệu đã cache và nháp địa phương, đồng thời giải thích phần nào chưa có sẵn và đề nghị tải tiếp khi có mạng. Không được tuyên bố đang hiển thị toàn bộ tập dữ liệu nếu chỉ nạp một phần.

### 23.8. Tiêu chí đánh giá bài làm

Một bài thực hành đạt khi:

- Nêu chính xác ranh giới keyset và không nhầm item mới ở đầu sẽ tự xuất hiện trong trang sau.
- Tập ID sau T2/T3/T4 đúng và phân biệt server cache với local pending.
- Thể hiện queryKey/generation/cursor/owner rõ, chống double append và response về muộn.
- Dedupe theo **ID**, có quy tắc revision/conflict, không dựa vào index.
- Giữ local draft qua offline và process death; chỉ báo synced sau xác nhận thích hợp.
- Xử lý UI initial/append/refresh lỗi khác nhau và có Retry.
- Có kiểm thử request reorder, cursor lặp, account isolation và memory/network budget.
- Không tự tuyên bố test PASS nếu chưa chạy, có kế hoạch lấy evidence.

## 24. Checklist thiết kế và phát hành danh sách phân trang

### 24.1. API contract và tính đúng đắn

- [ ] Chọn offset/page hay cursor/keyset có lý do theo dữ liệu và nhu cầu nhảy trang.
- [ ] Sort có tie-breaker ổn định; cùng comparator giữa các trang.
- [ ] Page size và giới hạn API được quy định rõ, không tự suy từ response.
- [ ] Có định nghĩa end-of-list bằng nextCursor/hasMore đúng hợp đồng.
- [ ] Mỗi chuỗi tải gắn queryKey, account, filter/search/sort và scope quyền nhất quán.
- [ ] Nêu rõ cách xử lý insert/delete/reorder giữa các requests.
- [ ] Nếu yêu cầu snapshot chính xác, backend có version/snapshot semantics thực sự.
- [ ] Cursor opaque không bị chỉnh sửa tùy ý hoặc ghi vào log nhạy cảm.
- [ ] Mỗi page request được kiểm authorization, không coi cursor là quyền truy cập.
- [ ] Retry, timeout, 429, cursor hết hạn, 401/403 có đường xử lý được thử nghiệm.

### 24.2. Client state, merge và cache

- [ ] Không phát nhiều append trùng cùng cursor/generation.
- [ ] Response generation cũ không được áp vào query hiện tại.
- [ ] Dedupe dựa stable ID và xử lý version/conflict theo hợp đồng.
- [ ] Deletion/tombstone và local pending drafts có chính sách riêng.
- [ ] Tổng hợp nhiều nguồn có global sort/frontier hoặc backend aggregation.
- [ ] Không đánh dấu endReached dựa vào số item mới sau dedupe.
- [ ] AppendError giữ các hàng trước đó; Retry rõ ràng.
- [ ] Phân biệt initial loading, empty, offline cache và refresh error.
- [ ] Remote keys và query memberships được commit atomically với dữ liệu liên quan.
- [ ] Scroll/selection/route gắn ID, không chỉ position có thể thay đổi.
- [ ] Cache/account được cách ly; logout/permission change invalidate dữ liệu cần thiết.

### 24.3. Android, iOS và đa nền tảng

- [ ] Android PagingSource, Pager và RemoteMediator có trách nhiệm tách biệt.
- [ ] Room là nguồn đọc offline-first theo chính sách; không ghi đè local dirty mù quáng.
- [ ] PagingData được collect/submit theo lifecycle và query generation phù hợp.
- [ ] LazyPagingItems/PagingDataAdapter dùng stable item ID và DiffUtil đúng.
- [ ] SwiftUI model có @MainActor, isLoading, hasMore, epoch/query guard.
- [ ] Task.cancel không bị coi là bảo đảm ngăn mọi callback cũ.
- [ ] onAppear/prefetch được bảo vệ khỏi request storm.
- [ ] Framework/paging library không được dùng để che backend contract sai.
- [ ] Outbox/background sync có owner độc lập với View đang cuộn.
- [ ] Ảnh thumbnail có cache/cancel và identity binding riêng.

### 24.4. Chất lượng, kiểm thử và bảo mật

- [ ] Test offset insert/delete, keyset ties, cursor cycle, snapshot expiry.
- [ ] Test duplicate ID, mapping local draft→server ID, local conflict, tombstone.
- [ ] Test initial/append/refresh failure, 429, retry và auth errors.
- [ ] Test đổi filter/search nhanh, response reorder, scroll nhanh và repeated onAppear.
- [ ] Test offline, cache stale, process death, logout và account switch.
- [ ] Test VoiceOver/TalkBack, Dynamic Type và footer Retry/Loading.
- [ ] Đo time-to-first-content, request count, bytes, frame time và memory.
- [ ] Khi báo missing items có baseline snapshot đáng tin, không chỉ dựa total biến động.
- [ ] Không log access token, raw cursor hoặc thông tin phiếu/vị trí nhạy cảm.
- [ ] Kết quả PASS có build/thiết bị/test steps và evidence, không chỉ nhận xét chủ quan.

**Kết luận:** **Pagination** không chỉ là tăng biến page mỗi khi người dùng cuộn. Một danh sách đáng tin cậy cần hợp đồng API có **thứ tự xác định, ranh giới trang rõ và mức consistency được nói trước**; client cần **query generation, ID ổn định, merge/version policy, loading states và retry**; ứng dụng offline-first cần **cache/remote keys có giao dịch và sync độc lập UI**. Android Paging 3 và SwiftUI async/await cung cấp công cụ khác nhau, nhưng cả hai chỉ phát huy hiệu quả khi cùng bảo đảm: **người dùng nhận đúng dữ liệu trong phạm vi được phép, có thể tiếp tục từ dữ liệu đã có và không bị mất hoặc nhân đôi thông tin vì cách tải từng phần**.
