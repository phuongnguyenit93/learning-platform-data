# Offset pagination, cursor pagination và header Link

Một ứng dụng tích hợp cần đồng bộ 100.000 đơn hàng từ API đối tác về kho dữ liệu. API chỉ trả tối đa 100 đơn cho mỗi request. Nếu chỉ gọi trang đầu rồi kết luận đã đồng bộ xong, hệ thống thiếu dữ liệu; nếu tăng **offset** liên tục trên tập dữ liệu đang thay đổi, một đơn hàng có thể được đọc hai lần hoặc bị bỏ qua. Nếu API trả **nextCursor** nhưng client tự cộng trang như với offset, việc đồng bộ sẽ hỏng. Nếu API trả URL trang kế trong **Link header**, client phải đọc, parse và kiểm tra URL ấy trước khi gọi tiếp, tránh nhầm link relation, rò token hoặc SSRF.

**Pagination** là cách chia một tập kết quả thành nhiều đơn vị có kích thước giới hạn. **Aggregation** là việc ứng dụng tiêu thụ và tổng hợp các trang thành một kết quả logic: danh sách, số liệu thống kê, tập bản ghi đưa vào pipeline, hoặc các cập nhật có checkpoint. Pagination không chỉ là thay số trang; nó liên quan trực tiếp tới **thứ tự ổn định, tính nhất quán dữ liệu, memory, timeout, retry, rate limit, định danh tenant và an toàn mạng**.

Bài học thuộc chương **Phân trang và tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng đến xây dựng HTTP client Java tin cậy: URI, headers, methods và phản hồi, authentication, timeout, retry, connection pooling, observability và kiểm thử mạng bất thường bằng JDK HttpClient, Spring RestClient/WebClient. Bài này đi sâu vào **offset pagination, cursor pagination và header Link**; các ví dụ dùng API JSON minh họa và phân biệt rõ phần do chuẩn HTTP quy định với phần do API đối tác tự định nghĩa.

Sau bài học, bạn có thể:

1. Phân biệt **offset/limit**, **page/size**, **cursor/token** và **hypermedia Link rel=next**.
2. Giải thích vì sao offset không bảo đảm không lặp/thiếu dữ liệu nếu dữ liệu được chèn/xóa trong lúc duyệt.
3. Áp dụng **stable ordering**, **unique tie-breaker**, snapshot/watermark và cursor/keyset pagination đúng ngữ cảnh.
4. Đọc **Link header** theo RFC 8288, phân biệt link relation và không parse bằng cách split dấu phẩy mù quáng.
5. Xây vòng lặp JDK HttpClient có giới hạn số trang, deadline, body size, rate limit và next-page validation.
6. Triển khai phân trang có kiểm soát với **Spring RestClient/WebClient**, streaming và backpressure.
7. Thiết kế aggregation **bounded-memory**, deduplication/idempotency, checkpoint và resume.
8. Phân biệt **HTTP errors** với **kết thúc trang**, xử lý 429/Retry-After, 5xx và token/cursor hết hạn.
9. Kiểm thử phân trang bằng MockWebServer/WireMock, kể cả dữ liệu thay đổi, empty page, cursor loop và Link sai host.

> **Phạm vi và giả định:** Java 17+; Spring Framework 6.x trong các ví dụ Spring; thư viện Jackson 2.x cho JSON khi được sử dụng; một số API hoặc headers phụ thuộc phiên bản HTTP transport. Các host như **api.example.com** là domain minh họa. **offset, page, limit, nextCursor, hasMore** không phải những tên JSON/query bắt buộc của HTTP: phải đọc contract thực tế của từng upstream. Không ghi access token, cursor hoặc URL có secret vào logs.

## 1. Pagination là một hợp đồng dữ liệu, không chỉ là vòng lặp HTTP

Một API có thể trả:

~~~http
GET /v1/orders?limit=3&offset=0 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"o1"},{"id":"o2"},{"id":"o3"}],"total":15}
~~~

Đây chỉ là **trang đầu**. Client cần biết bằng cách nào lấy trang tiếp theo, lúc nào dừng, và kết quả có nhất quán không.

### 1.1. Bốn khái niệm dễ lẫn

| Khái niệm | Ví dụ | Ai định nghĩa? |
| --- | --- | --- |
| **Page size** | limit=100 hoặc size=100 | API contract; có thể có max size. |
| **Page position** | offset=200, page=3 | API offset/page contract. |
| **Continuation token** | nextCursor=opaque-token | Server phát, client thường chỉ gửi lại. |
| **Next link** | Link: ...; rel="next" | HTTP link representation theo RFC 8288; URL/semantics do API định nghĩa. |

Các cơ chế này **có thể cùng tồn tại**: một server trả Link header với URL chứa **cursor=...**; một API khác trả **nextCursor** trong JSON body và không có Link. Không giả định endpoint hỗ trợ mọi kiểu phân trang chỉ vì hỗ trợ HTTP GET.

### 1.2. Những câu hỏi bắt buộc trước khi code

1. Pagination **zero-based hay one-based** (page=0 hay page=1)?
2. Offset biểu thị **số bản ghi bỏ qua** hay index trang?
3. Server có **max limit** và có thể trả ít hơn limit không?
4. Thứ tự **ORDER BY** có ổn định và duy nhất không?
5. Khi nào được coi là kết thúc: empty items, hasMore=false, nextCursor=null, thiếu Link rel=next, hay total?
6. Có **snapshot consistency** hay chỉ live view?
7. Response có thể thay đổi giữa các lần gọi không? Có idempotency, dedup key và update timestamp?
8. Cursor/Link có expiration, tenant/scope binding hoặc được phép retry không?
9. Có rate limit/Retry-After, quota, max-page cap, overall deadline không?
10. Khi job gián đoạn, checkpoint nào đủ để tiếp tục mà không mất/nhân dữ liệu?

### 1.3. Định nghĩa tính đúng đắn

Trong một tác vụ đồng bộ, “duyệt hết trang” chưa đủ. Cần định nghĩa:

- **Completeness:** mọi bản ghi thuộc tập snapshot/mốc đồng bộ cần xử lý đã được lấy.
- **Uniqueness:** không có tác động nghiệp vụ trùng không mong muốn.
- **Ordering:** kết quả có thứ tự đúng theo contract, nếu nghiệp vụ cần.
- **Consistency:** có biết dữ liệu đại diện cho **thời điểm nào** không?
- **Resumability:** thất bại ở trang 37 có tiếp tục từ checkpoint an toàn không?
- **Bounded resources:** memory, requests, time và concurrency đều có giới hạn.

API live pagination không có snapshot có thể **không cam kết completeness tuyệt đối khi có ghi đồng thời**. Client phải phản ánh giới hạn này, không viết comment “exactly-once guaranteed” chỉ vì đã lặp hết số trang.

## 2. Offset pagination: limit, offset và page/size

**Offset pagination** cho phép client yêu cầu bỏ qua N phần tử đầu trong thứ tự server chọn rồi lấy L phần tử:

~~~text
GET /v1/orders?limit=50&offset=0    -> items 1..50
GET /v1/orders?limit=50&offset=50   -> items 51..100
GET /v1/orders?limit=50&offset=100  -> items 101..150
~~~

Một API tương đương có thể dùng **page=0&size=50** hoặc **page=1&size=50**. Phải kiểm tra index base: công thức offset=page*size **chỉ đúng cho page zero-based**; one-based là offset=(page-1)*size theo contract.

### 2.1. SQL tương ứng và ORDER BY bắt buộc

~~~sql
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
~~~

Nếu không có **ORDER BY** rõ ràng, thứ tự rows không được SQL đảm bảo; offset từ các requests khác nhau có thể trả các tập không ổn định ngay cả khi data không thay đổi đáng kể. **ORDER BY created_at DESC** một mình cũng chưa đủ nếu nhiều orders có cùng created_at: thêm **id** unique làm tie-breaker.

Với client HTTP, không thể tự ép SQL ORDER BY nếu API không hỗ trợ. Cần contract của endpoint bảo đảm sort, hoặc truyền **sort=createdAt:desc,id:desc** theo API-specific syntax khi hỗ trợ.

### 2.2. Ưu điểm của offset

- Dễ hiểu, dễ triển khai và debug.
- Cho phép **truy cập ngẫu nhiên** trang n nếu server hỗ trợ offset/page.
- Phù hợp bảng kết quả nhỏ, ít thay đổi hoặc đã **chốt snapshot**.
- Dễ hiển thị “trang 2/20” nếu total đáng tin và pagination được thiết kế cho UI.

### 2.3. Nhược điểm hiệu năng khi offset lớn

Với truy vấn SQL, **OFFSET 1.000.000 LIMIT 100** có thể yêu cầu database duyệt/sắp xếp hoặc bỏ qua rất nhiều rows trước khi trả 100 rows, tùy query/index/engine. Chi phí thường tăng khi offset sâu; không kết luận mọi database luôn chậm theo cùng công thức nhưng phải benchmark.

Nếu API chỉ cho offset, có thể:

- Giới hạn page size tối đa theo contract.
- Chạy incremental sync bằng **updatedSince** hoặc time-window do API cung cấp.
- Chia tập dữ liệu theo partition cố định nếu upstream hỗ trợ.
- Dùng snapshot hoặc export job khi cần tải dữ liệu lớn.
- Dừng khi đạt budget thay vì cố kéo hàng triệu trang vô thời hạn.

### 2.4. Offset có thể bỏ sót hoặc lặp dữ liệu

Giả sử kết quả sắp xếp **mới nhất trước**, limit=3:

<text strong size="sm">Lúc trang 1</text>

~~~text
Offset 0: [F, E, D]  | Các bản ghi còn lại: [C, B, A]
~~~

Ngay sau đó server thêm **G** vào đầu:

~~~text
Toàn bộ: [G, F, E, D, C, B, A]
Offset 3: [D, C, B]   => D bị đọc hai lần; G có thể chưa được đọc.
~~~

Nếu một bản ghi bị xóa hoặc thứ tự cập nhật giữa các pages, client còn có thể **bỏ sót** phần tử. Dedup sau khi tải xử lý duplicate output, nhưng **không thể khôi phục bản ghi đã bỏ sót** do window dịch chuyển.

### 2.5. Điều kiện dừng offset

Các contract phổ biến:

~~~text
Body:
  items = [...]
  total = 1560
  offset = 100
  limit = 100
~~~

Có thể dừng khi:

- API cung cấp **hasMore=false** rõ ràng.
- API trả **nextOffset=null** theo contract.
- Có snapshot ổn định và **offset + count >= total** theo semantics total của snapshot.
- API quy định trang rỗng đánh dấu kết thúc.

Không suy rằng **items.size() < requestedLimit** luôn là trang cuối nếu API có **server-side throttling, filtering/post-processing hoặc page cap** khiến trang trung gian ngắn. Chỉ dùng điều kiện đó nếu contract nói rõ. Ngược lại, với API nói rõ “trang ngắn là cuối”, không cần request dư lấy trang rỗng.

### 2.6. Rủi ro overflow và lệch kích thước

Offset và limit là số không âm, có upper bounds. Tránh:

~~~java
int offset = page * pageSize; // overflow nếu page rất lớn
~~~

Có thể dùng **long** và **Math.multiplyExact()**; đồng thời giới hạn **max pages/records** của job. Khi server giới hạn limit nhỏ hơn requestedLimit, client phải dùng **offset kế tiếp theo hợp đồng**, thường dựa trên số rows trả hoặc nextOffset do server cung cấp, không tự nhảy vượt dữ liệu do sai giả định.

## 3. Cursor pagination: continuation token thay vì số hàng bỏ qua

**Cursor pagination** yêu cầu client gửi một token do API cung cấp để lấy trang tiếp. Một phản hồi minh họa:

~~~http
GET /v1/orders?limit=3 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [{"id":"F"},{"id":"E"},{"id":"D"}],
  "nextCursor": "opaque-page-token-1"
}
~~~

Lần tiếp:

~~~http
GET /v1/orders?limit=3&cursor=opaque-page-token-1 HTTP/1.1
Host: api.example.com
~~~

**Cursor là opaque với client** trừ khi provider chính thức định nghĩa cách diễn giải. Không tự giải mã Base64 rồi thay sort key, không tự cộng giá trị cursor, không giả định nó là page index. Có API dùng UUID, signed token, bookmark trong snapshot, offset được encode, hoặc keyset marker dưới dạng cursor.

### 3.1. Keyset pagination thường đứng sau cursor

Một kiểu cursor phổ biến dựa trên **giá trị khóa sắp xếp** của phần tử cuối. Giả sử ORDER BY created_at DESC, id DESC:

~~~sql
-- Trang đầu:
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit;

-- Trang tiếp, marker là (last_created_at, last_id):
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

Điều kiện **nhỏ hơn** phù hợp hướng **DESC** cho các trường hợp giá trị không null và sort keys như ví dụ; nếu sort ASC, nullable fields hoặc collation khác, phải thiết kế predicate tương ứng. Các DB có hỗ trợ **row value comparison** có thể viết tuple predicate, nhưng cần test thứ tự, tie-breaker, null behavior và index.

Một index phù hợp với tenant filter và sort keys có thể giúp seek theo cursor nhanh hơn offset sâu, tùy database/query plan.

### 3.2. Cursor và insert mới

Sau trang đầu [F,E,D], cursor đánh dấu **sau D**. Nếu server thêm G mới trước F, page tiếp theo theo keyset vẫn lấy [C,B,A] (nếu dữ liệu/ordering keys cũ không thay đổi), tránh duplicate D do offset dịch chuyển. Nhưng G mới sẽ **không xuất hiện trong chuỗi scan hiện tại**. Đây không nhất thiết là lỗi: cursor scan có thể đại diện một hướng duyệt từ mốc bắt đầu.

Nếu rows bị cập nhật làm đổi sort key, deleted hoặc backfilled, **cursor pagination cũng không tự bảo đảm snapshot-consistent exactly-once**. Để đồng bộ hoàn chỉnh cần snapshot token hoặc mốc thời gian cố định, change feed, versioning hay reconciliation phù hợp contract.

### 3.3. Cursor phải gắn với context truy vấn

Một cursor hợp lệ có thể phụ thuộc:

- Tenant/user/principal và authorization scope.
- Endpoint resource collection.
- Filters như status, updatedSince, date range.
- Sort order và unique tie-breaker.
- Page size hoặc server configuration.
- Snapshot ID / consistency level.
- Expiration, key rotation và server state.

**Không lấy cursor của tenant A gửi vào request tenant B**, dù API có trả dữ liệu hoặc lỗi 400. Một server an toàn nên validate cursor scope, signature/encoding và quyền; client vẫn phải quản lý checkpoint đúng context.

### 3.4. Đừng tin cursor như dữ liệu không nhạy cảm

Cursor có thể chứa hoặc cho phép suy ra thông tin nội bộ, identifiers, snapshot references hoặc là **bearer-like capability**. Không log nguyên cursor, không đưa vào metric labels, không đặt vào public support tickets. Nếu URL chứa cursor trong query, request URL logging/traces cần redact query. Nếu cần correlation, dùng opaque short identifier do ứng dụng tạo, không hash cursor tùy tiện mà thiếu đánh giá bảo mật.

### 3.5. Cursor hết hạn

Một API có thể từ chối continuation token bằng **400 invalid_cursor**, **410 Gone** hoặc mã khác do contract định nghĩa. Không tự động “sửa” bằng cách bắt đầu từ trang đầu rồi **append toàn bộ** vào output cũ; điều đó dễ tạo duplicate và thiếu data. Nên:

1. Phân loại cursor expiration/invalidation theo API error schema.
2. Dừng scan hiện tại hoặc khởi động một **scan mới có phiên bản** theo business policy.
3. Reconcile những records đã xử lý bằng stable IDs/version và idempotent upsert.
4. Nếu có checkpoint/snapshot do API hỗ trợ, resume theo token phù hợp.
5. Ghi status **partial/incomplete**, không báo scan hoàn tất giả.

### 3.6. Cursor không nhất thiết cho jump tới trang bất kỳ

Offset/page numbering thường phù hợp UI random access. Cursor có thể chỉ cho **next/previous** theo chain, không biết số trang tổng hay vị trí ngẫu nhiên. UI dùng cursor nên hiển thị “Tiếp theo/Trước đó” theo các tokens nhận được, thay vì tạo page=999 không tồn tại.

## 4. HTTP Link header: điều hướng bằng quan hệ liên kết

**Link** là HTTP response header dùng để mô tả các **links** liên quan tới response, được quy định bởi **RFC 8288 — Web Linking**. API pagination có thể trả một hoặc nhiều links với quan hệ **next**, **prev**, **first**, **last**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?limit=50&cursor=next-opaque>; rel="next"
Link: </v1/orders?limit=50&cursor=prev-opaque>; rel="prev"

{"items":[{"id":"o50"}]}
~~~

**Link header không nhất thiết phải là pagination header**. Nó cũng dùng được cho các quan hệ như canonical, describedby, alternate hoặc relations khác. Client phải tìm **đúng rel="next"** và chỉ follow khi API contract cho phép.

### 4.1. Cấu trúc link-value

~~~text
Link: <URI-reference>; rel="next"; type="application/json"
      |             | |        |
      link target    | relation target attribute
                     parameter separator
~~~

- **URI-reference** nằm trong dấu góc **<...>**, có thể là URI tuyệt đối hoặc tương đối.
- **rel** là relation type, có thể có danh sách relation types cách nhau bằng spaces trong giá trị rel đã trích dẫn.
- **type** và các link parameters khác chỉ là metadata; không có nghĩa response luôn có Content-Type đó.
- Một Link header field có thể chứa nhiều link-values ngăn bằng comma theo cú pháp header.
- Một response có thể có **nhiều Link header field lines**; HTTP header APIs có thể trả nhiều giá trị hoặc một giá trị được gộp.

Ví dụ gộp:

~~~http
Link: <https://api.example.com/v1/orders?offset=50>; rel="next", <https://api.example.com/v1/orders?offset=0>; rel="first"
~~~

### 4.2. Không parse bằng split dấu phẩy

Một URL hoặc quoted parameter có thể chứa dấu phẩy; một header có thể chứa escaping và nhiều parameters:

~~~http
Link: </v1/orders?tags=a,b>; rel="next"; title="Orders, continued"
~~~

Nếu code dùng **header.split(",")**, nó có thể cắt cả URI lẫn quoted string và làm sai URL. Parse bằng thư viện hỗ trợ RFC 8288 hoặc lexer/state machine nhận biết **inside angle brackets**, **quoted strings**, escapes và separators. Không giả định cứ có dấu phẩy là kết thúc một link.

### 4.3. Resolve URI tương đối đúng theo response URI

Giả sử request hiện tại:

~~~text
https://api.example.com/v1/orders?limit=50&offset=0
~~~

Nhận:

~~~http
Link: <?limit=50&offset=50>; rel="next"
~~~

Client cần resolve target theo **effective context URI** được xác định theo semantics của Link và request. Với link không dùng **anchor** đặc biệt, thường resolve **relative to URL của response hiện tại**, không resolve với **base URL khởi đầu của toàn job** và không tự nối string.

~~~java
URI current = URI.create(
        "https://api.example.com/v1/orders?limit=50&offset=0");
URI resolved = current.resolve(
        URI.create("?limit=50&offset=50"));
~~~

Nếu server đổi path trong một hop trước đó, dùng đúng context của response. Đừng lấy URL trang đầu làm base cho mọi Link tương đối.

### 4.4. rel là một quan hệ, không phải vị trí cố định

Không lấy **link đầu tiên** làm next, vì thứ tự các link-values không bảo đảm phù hợp:

~~~http
Link: </orders?cursor=start>; rel="first", </orders?cursor=z>; rel="next"
~~~

Nên tìm **relation next** sau khi parse, kiểm tra có **duy nhất** một next theo API contract, rồi validate đích. Nếu có hai Link next mâu thuẫn hoặc anchor/context không được hỗ trợ, **fail closed** thay vì tự chọn ngẫu nhiên.

### 4.5. Thiếu rel=next nghĩa gì?

Nếu API contract nói **không có Link rel=next khi hết trang**, absence là điều kiện dừng. Nhưng **không có Link không phải bảo đảm phổ quát** rằng kết quả đầy đủ: có API dùng nextCursor trong JSON body, một số responses thiếu header do lỗi proxy hoặc endpoint chỉ trả một trang khi query sai. Chỉ dừng thành công khi hiểu rõ contract, status, body và pagination metadata.

### 4.6. Header Link khác HTTP Location

| Header | Ngữ nghĩa thường gặp | HTTP client có tự follow không? |
| --- | --- | --- |
| **Location** trong 301/302/303/307/308 | Redirect request sang URI mới. | Có thể tùy followRedirects policy. |
| **Link rel=next** trong 200 | Trang tiếp theo có liên quan, client chủ động gọi. | Thường **không tự follow** như redirect. |
| **Content-Location** | Định danh liên quan tới representation, không là next page. | Không dùng như next. |

Không bật **automatic HTTP redirects** để kỳ vọng HTTP client tự đi qua các **Link**; Link navigation là **logic ứng dụng** và cần chính sách bảo mật riêng.

## 5. So sánh offset, cursor và Link

| Tiêu chí | Offset/page | Cursor/keyset | Link rel=next |
| --- | --- | --- | --- |
| **Định vị trang** | Số nguyên/page index. | Continuation token. | URI target do server cung cấp. |
| **Client tạo vị trí tiếp?** | Có thể, nếu contract quy định. | Thường **không**, phải dùng token server. | **Không tự chế**, follow URL được phát và validate. |
| **Jump trang N** | Thường hỗ trợ. | Thường không. | Phụ thuộc link relations/contract. |
| **Chi phí khi trang rất sâu** | Có thể tăng do OFFSET lớn. | Keyset có thể seek hiệu quả với index. | Tùy backend dùng offset hay cursor. |
| **Dữ liệu đổi giữa requests** | Dễ duplicate/skip do window dịch chuyển. | Keyset ổn định hơn với inserts trước marker, vẫn có hạn chế. | Tùy cơ chế đứng sau Link. |
| **Total count** | Hay xuất hiện nhưng không bắt buộc. | Có thể không có/đắt. | Không định nghĩa total. |
| **Kết thúc** | total/empty/hasMore theo API. | Null/absent nextCursor hoặc hasMore=false theo API. | Thiếu rel=next nếu contract quy định. |
| **Rủi ro bảo mật đặc biệt** | Offset cực lớn gây tải DB; injection qua query. | Token lộ/hết hạn/sai tenant. | Next URL cross-origin/SSRF/credential leakage. |
| **Resume sau crash** | Checkpoint offset, dễ trượt nếu tập live. | Checkpoint cursor nếu còn hợp lệ. | Checkpoint next URL nếu còn hợp lệ và được phép. |

**Link không phải lựa chọn đối lập với cursor**: một API hoàn toàn có thể trả Link rel=next với query **cursor=opaque-token**. Khi nói “API hỗ trợ Link pagination”, vẫn phải hỏi nó duyệt dữ liệu theo offset, cursor, snapshot hay một kiểu khác.

## 6. Tính nhất quán và khóa sắp xếp: điều kiện để tổng hợp đúng

### 6.1. Stable ordering không phải snapshot

Một endpoint có ORDER BY created_at DESC, id DESC giúp kết quả có **thứ tự xác định** tại một thời điểm. Nhưng nếu dữ liệu thay đổi trong thời gian scan, hai requests vẫn có thể nhìn thấy hai tập phiên bản khác nhau. **Stable sorting không tự tạo transaction snapshot giữa requests HTTP.**

Ví dụ server có thể cung cấp:

~~~text
GET /v1/orders?snapshot=2026-12-01T00:00:00Z&limit=100
GET /v1/orders?snapshot=2026-12-01T00:00:00Z&cursor=...
~~~

Đây chỉ là **ví dụ contract giả định**, không phải cú pháp chuẩn. Nếu provider có snapshot token/consistent read, dùng cùng snapshot cho mọi trang và giữ token đến khi kết thúc. Nếu provider không hỗ trợ, cần chấp nhận consistency semantics và reconciliation.

### 6.2. High-watermark cho incremental sync

Một chiến lược là chốt một **upper bound** tại đầu job:

~~~text
Start:
  watermark = latest committed updatedAt/sequence at server

Scan:
  WHERE updatedAt <= watermark
  ORDER BY updatedAt ASC, id ASC
  Cursor = (lastUpdatedAt, lastId)

Next run:
  scan changes newer than previous completed watermark
~~~

Mốc do **server cấp** đáng tin hơn việc lấy local wall clock rồi nghĩ đó là transaction snapshot. Nếu cập nhật backdated, clock skew hoặc delayed writes có thể xảy ra, chỉ dùng timestamp upper bound chưa bảo đảm completeness; cần overlap window, stable sequence/change feed hoặc reconciliation theo API semantics.

### 6.3. Dedup không sửa mọi lỗi consistency

Dedup theo **order.id** có thể ngăn lưu cùng order hai lần, nhưng nếu một order xuất hiện trong các trang với nội dung đã thay đổi, cần chọn phiên bản nào. Thường dùng:

~~~text
record identity: tenantId + orderId
record version: updateSequence hoặc updatedAt + tie-breaker đáng tin
write mode: upsert-if-newer hoặc compare-and-set
~~~

Nếu chỉ dùng HashSet ID, client có thể **bỏ qua update mới** của record đã thấy ở page trước. Dedup phải theo yêu cầu nghiệp vụ: exactly-once side effect khác với latest-state upsert.

### 6.4. “Exactly once” hiếm khi đến miễn phí

HTTP GET trang có thể bị retry; client có thể crash **sau khi ghi dữ liệu nhưng trước khi commit checkpoint**. Khi chạy lại, cùng page sẽ được đọc lại. Vì vậy thiết kế thực tế thường hướng tới:

- **At-least-once delivery** từ API pagination/worker.
- **Idempotent upsert** ở destination theo stable identity/version.
- **Checkpoint atomically** với trạng thái đã xử lý, nếu hạ tầng cho phép.
- **Reconciliation** cho missed updates và dữ liệu xóa.

Nếu API có snapshot hoặc change feed với exactly-once contract riêng, có thể tận dụng nhưng phải chứng minh các điều kiện end-to-end, không dựa vào tên cursor.

### 6.5. Snapshot không bao gồm các bản ghi mới sau mốc

Một snapshot nhất quán tại thời điểm T giúp quét không bị window shift, nhưng **không bao gồm** các bản ghi mới phát sinh sau T. Điều này hợp lý nếu job được định nghĩa là “đồng bộ trạng thái tính đến T”; cần job khác hoặc change feed để nhận updates mới. Đừng đánh đồng “không thấy dữ liệu sau T” với pagination bug.

## 7. Hợp đồng API mẫu để triển khai một bộ đọc trang an toàn

Để code Java không lẫn giả định, ta định nghĩa hai API **minh họa rõ ràng**, không khẳng định mọi partner trả JSON như vậy.

**Offset API:**

~~~http
GET /v1/orders?limit=2&offset=0 HTTP/1.1
Host: api.example.com
Authorization: Bearer synthetic-token

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": "A", "amountCents": 1500},
    {"id": "B", "amountCents": 3200}
  ],
  "nextOffset": 2
}
~~~

Trang cuối có **nextOffset:null**. Giả định **nextOffset là giá trị server tính và chỉ tăng**, thay vì client tự tính khi có filters. Response trống nhưng nextOffset tiếp tục tiến có thể hợp lệ nếu server có lọc; server contract cần quy định có hay không.

**Cursor API:**

~~~http
GET /v1/orders?limit=2 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [{"id":"A","amountCents":1500}],
  "nextCursor": "cursor-for-page-two",
  "hasMore": true
}
~~~

Trang cuối có **hasMore:false** và **nextCursor:null**. Tính nhất quán/tenant binding/expiry của token phải được server công bố.

### 7.1. Tách ba trách nhiệm trong code

~~~mermaid
flowchart LR
    A["Page transport: HTTP, TLS, headers, timeout"] --> B["Page decoder: JSON schema and validation"]
    B --> C["Paginator: next offset/cursor/link, limits"]
    C --> D["Aggregation sink: upsert, checkpoint, dedup"]
    C --> A
~~~

- **Transport** chỉ gửi một GET tới URI đã được duyệt, đọc response có giới hạn, phân loại status.
- **Paginator** quyết định next-page token/URI, max pages, repeated position, overall deadline.
- **Aggregation sink** xử lý một item/page, dedup hoặc upsert và commit checkpoint.

Không làm một method khổng lồ vừa parse Link, retry vô hạn, giữ 100.000 bản ghi trong List, vừa tự sinh Bearer credentials. Tách trách nhiệm cho phép test từng ranh giới.

### 7.2. Một HTTP transport JDK chung có chặn body lớn

Ví dụ phụ thuộc **Jackson databind**; dùng **JDK HttpClient**, không bật automatic redirects:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class PageHttp {
    private static final int MAX_BODY_BYTES = 256 * 1024;
    private final ObjectMapper json = new ObjectMapper();

    private final HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public <T> T getJson(
            URI uri, String token, Class<T> type, Duration budget)
            throws Exception {
        // Địa chỉ được dựng từ approved API base URL
        // hoặc được validated bằng outbound URL policy.
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || !"api.example.com".equalsIgnoreCase(
                        uri.getHost())
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawUserInfo() != null) {
            throw new SecurityException("Page origin denied");
        }
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("No time budget");
        }
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(budget)
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token)
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                // 3xx, 401, 403, 429, 5xx...:
                // không parse HTML login/error thành một Page.
                throw new IllegalStateException(
                        "Page HTTP status " + response.statusCode());
            }
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(java.util.Locale.ROOT)
                    .startsWith("application/json")) {
                throw new IllegalStateException(
                        "Unexpected content type");
            }
            byte[] payload = body.readNBytes(MAX_BODY_BYTES + 1);
            if (payload.length > MAX_BODY_BYTES) {
                throw new IllegalStateException(
                        "Page response too large");
            }
            return json.readValue(payload, type);
        }
    }
}
~~~

**Giới hạn quan trọng:** readNBytes hạn chế số bytes giữ trong RAM ở ví dụ này; đóng stream trong **try-with-resources** kể cả khi HTTP status bất thường. Tuy nhiên, **HttpRequest.timeout với BodyHandlers.ofInputStream() không bảo đảm toàn bộ quá trình đọc body sau khi send đã trả InputStream bị hủy đúng overall deadline**. Production cần thêm **read/response timeout hoặc watchdog/cancellation bao toàn bộ body consumption**, connection/pool timeouts, kích thước headers và JSON decoder limits. Không viết “chỉ cần request.timeout là chắc chắn body không bao giờ treo”.

ObjectMapper ở đây dùng schema JSON cố định; nếu API có polymorphism, record fields khác hoặc Java time types, cấu hình Jackson phù hợp. **Không** đưa nguyên error body hoặc Bearer token vào exception/log. Đối với HTTP 429/503, layer cao hơn phải áp Retry-After/backoff/budget; helper cố ý **chưa retry** để tránh double retries.

### 7.3. Page DTO records

~~~java
import java.util.List;

public record Order(String id, long amountCents) {}

public record OffsetOrderPage(
        List<Order> items, Long nextOffset) {}

public record CursorOrderPage(
        List<Order> items, String nextCursor, Boolean hasMore) {}
~~~

Ví dụ giả định mỗi record **id** là non-null, unique per tenant, và **nextOffset/nextCursor** có null semantics đã nêu. Java record không tự kiểm tra business constraints; paginator vẫn phải reject null/blank IDs, duplicate positions, non-progress và responses bất thường.

**Lưu ý khi đưa vào dự án Java:** Ba khai báo **public record** ở trên minh họa ba kiểu DTO; hãy đặt mỗi public record trong **một tệp .java riêng** cùng package (hoặc điều chỉnh visibility theo cấu trúc source). Với nextOffset=null là dấu kết thúc, JSON schema validator cần phân biệt **field thật sự được trả về với null** và **field bị thiếu do response lỗi** nếu contract yêu cầu sự hiện diện của key. Không dựa vào Jackson default null để âm thầm kết luận một response thiếu metadata là trang cuối.

## 8. JDK HttpClient: vòng lặp offset có giới hạn

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

public final class OffsetOrderReader {
    private static final int LIMIT = 100;
    private static final int MAX_PAGES = 500;
    private static final int MAX_RECORDS = 50_000;
    private final PageHttp pageHttp;

    public OffsetOrderReader(PageHttp pageHttp) {
        this.pageHttp = pageHttp;
    }

    public void scan(String token, Consumer<Order> sink)
            throws Exception {
        long deadline = System.nanoTime()
                + Duration.ofSeconds(30).toNanos();
        long offset = 0L;
        long count = 0L;
        Set<Long> visited = new HashSet<>();

        for (int page = 0; page < MAX_PAGES; page++) {
            if (!visited.add(offset)) {
                throw new IllegalStateException(
                        "Offset cycle or non-progress");
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new IllegalStateException("Scan deadline");
            }

            URI uri = URI.create(
                    "https://api.example.com/v1/orders?limit="
                    + LIMIT + "&offset=" + offset);
            OffsetOrderPage response = pageHttp.getJson(
                    uri, token, OffsetOrderPage.class,
                    Duration.ofNanos(remaining));

            List<Order> items = response.items();
            if (items == null || items.size() > LIMIT) {
                throw new IllegalStateException(
                        "Invalid page item count");
            }
            for (Order item : items) {
                if (item == null || item.id() == null
                        || item.id().isBlank()) {
                    throw new IllegalStateException(
                            "Invalid order identity");
                }
                if (++count > MAX_RECORDS) {
                    throw new IllegalStateException(
                            "Record budget exceeded");
                }
                sink.accept(item); // ví dụ: idempotent upsert
            }

            Long next = response.nextOffset();
            if (next == null) {
                return; // API contract: null means last page
            }
            if (next <= offset) {
                throw new IllegalStateException(
                        "Non-monotonic nextOffset");
            }
            offset = next;
        }
        throw new IllegalStateException("Max pages exceeded");
    }
}
~~~

### 8.1. Tại sao sink thay vì List tất cả?

~~~java
reader.scan(token, order -> repository.upsertIfNewer(order));
~~~

**repository** là component ứng dụng giả định có API upsert được thiết kế cho business identity/version. Với **Consumer<Order> sink**, scanner không tích lũy mọi bản ghi; memory chủ yếu phụ thuộc **kích thước một page**, Jackson payload và downstream buffer. Nếu sink là một List::add không giới hạn thì lại trở thành unbounded aggregation — vấn đề nằm ở consumer, không chỉ scanner.

### 8.2. Khi nào code dừng?

Chỉ khi **nextOffset==null** theo contract cụ thể. Nó **không dựa vào** items.size() nhỏ hơn LIMIT. Trường hợp server trả **nextOffset=offset** hoặc lặp lại offset được coi là lỗi, tránh vòng vô hạn. Nếu server trả nextOffset tăng nhưng page rỗng, ví dụ này sẽ tiếp tục; một production policy có thể đặt **max consecutive empty pages** nếu API không bảo đảm liveness.

### 8.3. Khi nào không dùng vòng lặp offset này?

Không dùng nguyên mẫu khi API chỉ có **page=1**, không có nextOffset, hoặc trả total theo snapshot. Khi đó phải định nghĩa lại vị trí trang và điều kiện dừng; cũng không dùng **offset** làm checkpoint ổn định nếu dữ liệu liên tục thay đổi mà API không cung cấp snapshot.

### 8.4. Quản lý lỗi và deadline

Ví dụ phân biệt **scan deadline** với lỗi HTTP status. Nhưng overall deadline mới được kiểm tra **trước mỗi send**; nếu stream body/read or sink chậm, phần giới hạn đó cần một **deadline/watchdog ở tầng orchestrator**. Với sink ghi DB, mỗi batch nên có timeout và transaction scope riêng; không kéo một transaction database qua cả 500 HTTP requests.

## 9. JDK HttpClient: cursor opaque và kiểm tra vòng lặp

Với cùng PageHttp và Order DTO:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

public final class CursorOrderReader {
    private final PageHttp http;
    private static final int MAX_PAGES = 500;
    private static final int LIMIT = 100;

    public CursorOrderReader(PageHttp http) {
        this.http = http;
    }

    public void scan(String token, Consumer<Order> sink)
            throws Exception {
        long deadline = System.nanoTime()
                + Duration.ofSeconds(30).toNanos();
        String cursor = null;
        Set<String> observedCursors = new HashSet<>();

        for (int page = 0; page < MAX_PAGES; page++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new IllegalStateException("Scan deadline");
            }

            String query = "?limit=" + LIMIT;
            if (cursor != null) {
                query += "&cursor=" + URLEncoder.encode(
                        cursor, StandardCharsets.UTF_8);
            }
            URI uri = URI.create(
                    "https://api.example.com/v1/orders" + query);
            CursorOrderPage response = http.getJson(
                    uri, token, CursorOrderPage.class,
                    Duration.ofNanos(remaining));

            List<Order> items = response.items();
            if (items == null || items.size() > LIMIT) {
                throw new IllegalStateException(
                        "Invalid page item count");
            }
            for (Order item : items) {
                if (item == null || item.id() == null
                        || item.id().isBlank()) {
                    throw new IllegalStateException(
                            "Invalid order identity");
                }
                sink.accept(item);
            }

            if (response.hasMore() == null) {
                throw new IllegalStateException(
                        "Missing hasMore metadata");
            }
            if (!response.hasMore()) {
                if (response.nextCursor() != null) {
                    throw new IllegalStateException(
                            "Conflicting end-of-pagination metadata");
                }
                return;
            }

            String next = response.nextCursor();
            if (next == null || next.isBlank()
                    || !observedCursors.add(next)) {
                throw new IllegalStateException(
                        "Missing or repeated continuation cursor");
            }
            cursor = next;
        }
        throw new IllegalStateException("Max pages exceeded");
    }
}
~~~

### 9.1. Token và cursor cần được encode khác nhau

**Authorization Bearer** là một HTTP header do HTTP library tạo; **cursor** là query parameter nên phải được **encode đúng một lần theo API contract**. **URLEncoder** sử dụng form-style encoding phù hợp với nhiều query parsers (space thành **+**), nhưng không phải mọi API dùng cùng semantics. Với opaque token có **+**, **/**, **=** và Unicode, cần test query builder/URI encoding với provider thực để tránh double encoding hoặc làm hỏng token.

Nếu API trả **nextLink** chứa cursor đã encode, hãy parse/validate link và dùng đúng URL; không giải mã rồi encode lại tùy tiện. Đừng in cursor vào log khi HTTP 400.

### 9.2. Bộ nhớ của observedCursors

HashSet chỉ lưu tối đa **MAX_PAGES** tokens trong ví dụ, nên chi phí bị giới hạn. Token không được gửi ra logs. Nếu cursor chứa secret/capability, lưu trong RAM cũng cần kiểm soát crash dumps và scope. Với job kéo dài nhiều ngày, có thể dùng **checkpoint token** trong một secret-protected store thay vì HashSet vô hạn.

### 9.3. Khi hasMore=true nhưng items rỗng

Không nên mặc định dừng chỉ vì items rỗng, vì có API filtering/snapshot semantics cho phép trang rỗng trung gian. Tuy nhiên cần **progress guarantee**: cursor mới khác cursor cũ, max page budget, max consecutive empties và deadline. Nếu provider không bảo đảm các điều đó, một chuỗi empty pages với cursors luôn mới vẫn có thể làm job chạy vô ích cho tới max pages.

### 9.4. Cần giới hạn records tổng

Ví dụ cursor tập trung vào continuation token, **chưa giới hạn tổng số records** ngoài MAX_PAGES*LIMIT (50.000 theo cấu hình). Trong production nên khai báo record budget riêng, như phần offset, để dễ điều chỉnh khi LIMIT hoặc max pages thay đổi. Cần đảm bảo sink không giữ mọi item vô hạn.

## 10. Java: đọc Link rel=next và chống chuyển trang sai origin

Có hai việc khác nhau:

1. **Parse Link header đúng cấu trúc** và tìm relation **next**.
2. **Authorize URI đích** trước khi client dùng URL được server đưa ra.

**Không chỉ kiểm tra URL trang đầu**. Một API đã qua xác thực vẫn có thể bị cấu hình sai hoặc open redirect, trả Link tới host khác. Client tự động gắn Authorization vào mọi Link next sẽ làm lộ Bearer token nếu Link chứa origin ngoài phạm vi.

### 10.1. Ví dụ bộ trích next link theo tập cú pháp giới hạn

Sau đây là **một parser thận trọng cho subset của RFC 8288**, đủ minh họa việc tránh split dấu phẩy bừa bãi, nhận nhiều header values, rel token và chặn anchor/context thay đổi. Nó **không tuyên bố hỗ trợ đầy đủ mọi cú pháp extension và quoted-pair của RFC 8288**. Với API có Link parameters/URI phức tạp ngoài subset, chọn thư viện parser RFC 8288 đã được kiểm thử hoặc mở rộng parser và bộ test tương ứng; **fail closed** thay vì đoán.

~~~java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

public final class StrictNextLink {
    private static final int MAX_CHARS = 16_384;
    private static final int MAX_LINKS = 32;

    public static Optional<URI> next(
            URI responseUri, List<String> linkFields) {
        if (linkFields == null || linkFields.isEmpty()) {
            return Optional.empty();
        }
        int chars = 0;
        int count = 0;
        URI result = null;
        for (String field : linkFields) {
            if (field == null) {
                throw new SecurityException("Null Link field");
            }
            chars = Math.addExact(chars, field.length());
            if (chars > MAX_CHARS) {
                throw new SecurityException("Oversized Link headers");
            }

            for (String value : splitOutside(field, ',', true)) {
                if (++count > MAX_LINKS) {
                    throw new SecurityException("Too many Link values");
                }
                if (value.isBlank() || value.charAt(0) != '<') {
                    throw new SecurityException("Malformed Link value");
                }
                int closing = value.indexOf('>');
                if (closing < 2) {
                    throw new SecurityException("Invalid Link target");
                }

                String target = value.substring(1, closing);
                String parameters = value.substring(closing + 1);
                if (!parameters.isBlank()
                        && !parameters.stripLeading().startsWith(";")) {
                    throw new SecurityException("Invalid Link params");
                }

                String rel = null;
                for (String part :
                        splitOutside(parameters, ';', false)) {
                    if (part.isBlank()) {
                        continue;
                    }
                    int equal = part.indexOf('=');
                    if (equal < 1) {
                        throw new SecurityException(
                                "Invalid Link parameter");
                    }
                    String name = part.substring(0, equal).trim();
                    String raw = part.substring(equal + 1).trim();

                    // Không hỗ trợ anchor override trong policy này.
                    if (name.equalsIgnoreCase("anchor")) {
                        throw new SecurityException(
                                "Link anchor is not supported");
                    }
                    if (name.equalsIgnoreCase("rel")) {
                        if (rel != null) {
                            throw new SecurityException(
                                    "Duplicate rel parameter");
                        }
                        rel = simpleValue(raw);
                    }
                }

                if (rel == null) {
                    continue;
                }
                boolean isNext = false;
                for (String relation : rel.split("\\s+")) {
                    if (relation.equalsIgnoreCase("next")) {
                        isNext = true;
                    }
                }
                if (!isNext) {
                    continue;
                }
                URI resolved;
                try {
                    resolved = responseUri.resolve(URI.create(target));
                } catch (IllegalArgumentException ex) {
                    throw new SecurityException(
                            "Malformed next Link URI", ex);
                }
                validateNextUri(resolved);
                if (result != null) {
                    throw new SecurityException(
                            "Multiple next links");
                }
                result = resolved;
            }
        }
        return Optional.ofNullable(result);
    }

    private static String simpleValue(String raw) {
        if (raw.length() >= 2 && raw.startsWith("\"")
                && raw.endsWith("\"")) {
            String value = raw.substring(1, raw.length() - 1);
            if (value.contains("\\")) {
                throw new SecurityException(
                        "Unsupported quoted-pair in rel");
            }
            return value;
        }
        if (raw.isBlank() || raw.contains("\"")) {
            throw new SecurityException("Invalid rel");
        }
        return raw;
    }

    private static List<String> splitOutside(
            String text, char separator, boolean angles) {
        List<String> parts = new ArrayList<>();
        StringBuilder part = new StringBuilder();
        boolean quoted = false;
        boolean escaped = false;
        boolean angle = false;

        for (int i = 0; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (escaped) {
                part.append(ch);
                escaped = false;
                continue;
            }
            if (quoted && ch == '\\') {
                part.append(ch);
                escaped = true;
                continue;
            }
            if (ch == '"' && !angle) {
                quoted = !quoted;
                part.append(ch);
                continue;
            }
            if (angles && ch == '<' && !quoted) {
                if (angle) {
                    throw new SecurityException("Nested Link target");
                }
                angle = true;
            } else if (angles && ch == '>' && !quoted) {
                if (!angle) {
                    throw new SecurityException("Stray >");
                }
                angle = false;
            }
            if (ch == separator && !quoted && !angle) {
                parts.add(part.toString().trim());
                part.setLength(0);
            } else {
                part.append(ch);
            }
        }
        if (quoted || escaped || angle) {
            throw new SecurityException("Unclosed Link syntax");
        }
        parts.add(part.toString().trim());
        return parts;
    }

    private static void validateNextUri(URI uri) {
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || !"api.example.com".equalsIgnoreCase(
                        uri.getHost())
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || !"/v1/orders".equals(uri.getPath())) {
            throw new SecurityException("Next page URL denied");
        }
    }
}
~~~

### 10.2. Đây là parser kiểu fail-closed, không phải bộ parser Web Linking đầy đủ

Code hỗ trợ nhiều **Link header fields**, nhiều values ngăn bởi dấu phẩy khi nằm **ngoài URI <...>** và **ngoài quoted string**, đồng thời cho phép rel có nhiều relation tokens. Nó reject duplicate next, anchor override, URI sai host/port/scheme và path khác. Nó **cố ý không hỗ trợ quoted-pair trong rel, extension parameters phức tạp, một số cú pháp tương đương theo RFC**; integration với đối tác cần parser chuẩn nếu họ dùng các trường hợp đó.

Nếu một header có **title="Orders, continued"**, splitOutside không tách tại dấu phẩy bên trong quotes. Nếu URL có **?tags=a,b** bên trong **<...>**, dấu phẩy đó không phải separator. **Không** dùng split(",") hoặc regex một dòng để làm parser tổng quát.

### 10.3. Tại sao vẫn cần network security sau khi host match?

Đoạn **validateNextUri** chỉ kiểm tra URI syntax/origin/path. Nó **không chứng minh IP thực mà transport kết nối** được phép: DNS rebinding, CNAME, forward proxy và service mesh có thể thay đổi route. Với URL hoặc Link chịu tác động từ nguồn không tin cậy, thêm **egress controls**, DNS/connection policy và redirect validation theo từng hop. **followRedirects(NEVER)** chỉ ngăn HTTP 3xx tự tạo request tới nơi khác, không chặn DNS rebinding.

### 10.4. Link có thể có query chưa được phép

Code cho phép mọi query khi cùng exact origin và path, phù hợp **mô hình minh họa**. Production có thể yêu cầu:

- Chỉ cho **limit, cursor, sort, filter** theo schema đã chọn.
- Giữ **tenant/status filter** ban đầu không bị Link mới thay đổi.
- Không cho server nâng **limit** vượt giới hạn.
- Không forward signed URL hoặc query lạ chứa secrets sang logs.
- Kiểm tra URL canonicalization theo semantics của backend.

Đặc biệt, Link **rel=next** có thể đổi filter/tenant mà vẫn cùng host/path. Nếu app không xác minh query context, nó có thể lấy **dữ liệu ngoài phạm vi đồng bộ** dù origin validation pass. Nên bind query context với job configuration và server-side authorization.

### 10.5. Kiểm thử parser Link tối thiểu

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.URI;
import java.util.List;
import org.junit.jupiter.api.Test;

class StrictNextLinkTest {
    private final URI page = URI.create(
            "https://api.example.com/v1/orders?limit=50&offset=0");

    @Test
    void findsNextAmongMultipleLinksAndQuotedCommas() {
        URI next = StrictNextLink.next(
                page,
                List.of(
                        "</v1/orders?offset=0>; rel=\"first\", "
                        + "</v1/orders?offset=50&tags=a,b>; "
                        + "rel=\"next\"; title=\"Orders, more\""))
                .orElseThrow();
        assertEquals("api.example.com", next.getHost());
        assertTrue(next.toString().contains("offset=50"));
    }

    @Test
    void rejectsCrossOriginAndDuplicateNext() {
        assertThrows(SecurityException.class, () ->
                StrictNextLink.next(page, List.of(
                        "<https://other.example.net/x>; rel=\"next\"")));

        assertThrows(SecurityException.class, () ->
                StrictNextLink.next(page, List.of(
                        "</v1/orders?offset=50>; rel=next, "
                        + "</v1/orders?offset=100>; rel=next")));
    }

    @Test
    void noNextRelationMeansEndByThisApiContract() {
        assertTrue(StrictNextLink.next(
                page,
                List.of("</v1/orders?offset=0>; rel=\"first\""))
                .isEmpty());
    }
}
~~~

Các tests này là **parser/unit tests**. Để xác minh không gửi request tới host bị từ chối, còn cần **HTTP integration test hai origins** và egress test cho IP thực. Một Link không có rel=next chỉ là kết thúc scan khi API contract quy định như vậy.

## 11. JDK HttpClient: duyệt các trang theo Link header

JSON body chứa **items**; Link header của mỗi response cung cấp **next-page URI**. Vòng lặp dùng **StrictNextLink.next** và xác minh status, Content-Type, body size, số trang và URL đã thăm trước khi gọi tiếp.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.function.Consumer;

record LinkOrderPage(List<Order> items) {}

public final class LinkOrderReader {
    private static final int MAX_PAGES = 200;
    private static final int MAX_BODY_BYTES = 256 * 1024;
    private final ObjectMapper json = new ObjectMapper();
    private final HttpClient http = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public void scan(String bearerToken, Consumer<Order> sink)
            throws Exception {
        URI current = URI.create(
                "https://api.example.com/v1/orders?limit=100");
        Set<URI> visited = new HashSet<>();
        long deadline = System.nanoTime()
                + Duration.ofSeconds(30).toNanos();

        for (int page = 0; page < MAX_PAGES; page++) {
            // Cùng URL policy như StrictNextLink, kể cả page đầu.
            if (!visited.add(current)) {
                throw new IllegalStateException("Repeated page URL");
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                throw new IllegalStateException("Scan deadline");
            }
            HttpRequest request = HttpRequest.newBuilder(current)
                    .header("Accept", "application/json")
                    .header("Authorization",
                            "Bearer " + bearerToken)
                    .timeout(Duration.ofNanos(remaining))
                    .GET()
                    .build();

            HttpResponse<InputStream> response = http.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());
            LinkOrderPage pageData;
            try (InputStream body = response.body()) {
                if (response.statusCode() != 200) {
                    throw new IllegalStateException(
                            "Unexpected page HTTP status "
                            + response.statusCode());
                }
                String type = response.headers()
                        .firstValue("Content-Type").orElse("");
                if (!type.toLowerCase(java.util.Locale.ROOT)
                        .startsWith("application/json")) {
                    throw new IllegalStateException(
                            "Non-JSON pagination response");
                }
                byte[] bytes = body.readNBytes(MAX_BODY_BYTES + 1);
                if (bytes.length > MAX_BODY_BYTES) {
                    throw new IllegalStateException(
                            "Oversized pagination page");
                }
                pageData = json.readValue(
                        bytes, LinkOrderPage.class);
            }

            if (pageData.items() == null) {
                throw new IllegalStateException("Missing items");
            }
            for (Order order : pageData.items()) {
                sink.accept(order);
            }

            var next = StrictNextLink.next(
                    response.uri(),
                    response.headers().allValues("Link"));
            if (next.isEmpty()) {
                return; // Contract: no rel=next => finished.
            }
            current = next.orElseThrow(); // URI đã được validate.
        }
        throw new IllegalStateException("Max pages exceeded");
    }
}
~~~

### 11.1. Các điểm an toàn của vòng lặp

- **HttpClient.Redirect.NEVER** ngăn response 302 tự kéo client tới host khác. 3xx ở đây là lỗi, không phải Link pagination.
- **StrictNextLink.next** kiểm tra target theo URI page hiện tại, không cấp quyền cho host lạ chỉ vì trang trước đã hợp lệ.
- **Visited set** và **MAX_PAGES** chặn URL lặp hoặc link chain không kết thúc.
- **Response body** được đọc có giới hạn bytes và đóng trước request tiếp.
- **Consumer<Order>** giúp scanner không gom toàn bộ dataset vào một List.
- **Time budget** được tính cho toàn scan trước mỗi hop, không nhân lên theo số trang.

### 11.2. Những chốt chặn cần thêm khi đưa vào production

Ví dụ **chưa đảm bảo overall watchdog bao body InputStream read**, như mục 7. Ngoài ra:

- Kiểm tra **query context, tenant, sort và limit** của Link mới, không chỉ host/path.
- Giới hạn **items mỗi trang** và **tổng records**.
- Kiểm tra **Order identity**, idempotent sink và checkpoint.
- Gắn Bearer đúng audience/origin, quản lý token expiry và 401.
- Có DNS/actual-connect/egress policy khi hostname không đáng tin.
- Chọn response-cache policy theo authorization và tính nhạy cảm.
- Retry 429/503 theo tổng budget, không tự retry mọi exception.

Khi HTTP status là 429, upstream có thể gửi **Retry-After** nhưng không có next link; client phải phân loại/throttle thay vì kết thúc scan thành công.

## 12. Spring RestClient: đọc cả page body và Link header

RestClient là abstraction blocking tiện lợi cho workflow duyệt trang tuần tự, trong khi redirect/pool/TLS/timeouts phụ thuộc underlying **ClientHttpRequestFactory**.

### 12.1. Cấu hình JDK transport không auto-redirect

~~~java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient transport = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(
                new JdkClientHttpRequestFactory(transport))
        .build();
~~~

Không mặc định mọi RestClient trong mọi dự án dùng JDK transport; classpath có Apache/Jetty hoặc request factory khác có thể đổi behavior. Chọn transport rõ và kiểm thử behavior thực tế.

### 12.2. Lấy cả body và Link header

~~~java
import java.net.URI;
import java.util.List;
import org.springframework.http.ResponseEntity;

URI pageUri = URI.create(
        "https://api.example.com/v1/orders?limit=100");

ResponseEntity<LinkOrderPage> response =
        restClient.get()
                .uri(pageUri)
                .headers(h -> h.setBearerAuth(accessToken))
                .retrieve()
                .toEntity(LinkOrderPage.class);

if (response.getStatusCode().value() != 200) {
    throw new IllegalStateException("Unexpected page status");
}

LinkOrderPage page = response.getBody();
if (page == null || page.items() == null) {
    throw new IllegalStateException("Missing items");
}

List<String> values = response.getHeaders().get("Link");
List<String> linkHeaders =
        values == null ? List.of() : values;
var next = StrictNextLink.next(pageUri, linkHeaders);
~~~

**accessToken** đến từ provider xác thực của ứng dụng. Trong production cần bảo đảm Link target được kiểm tra trước khi dùng URI cho hop sau; ví dụ chỉ minh họa **một hop** và phải được kết hợp max pages, visited set, overall deadline. RestClient.retrieve() có default status handlers cho 4xx/5xx, nên phân loại 401/403, 429/Retry-After, 503 thay vì coi lỗi là trang rỗng.

RestClient.toEntity đọc body vào DTO: phải có giới hạn response size và JSON nesting khi nguồn không tin cậy. Đừng mặc định message converter có giới hạn phù hợp với mọi workload.

### 12.3. Offset/page parameters bằng UriBuilder

~~~java
ResponseEntity<OffsetOrderPage> result =
        restClient.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("limit", 100)
                        .queryParam("offset", offset)
                        .build())
                .headers(h -> h.setBearerAuth(accessToken))
                .retrieve()
                .toEntity(OffsetOrderPage.class);
~~~

**offset** là số không âm đã kiểm tra. UriBuilder giúp tạo query có cấu trúc; với cursor opaque vẫn phải test URI encoding và provider contract để tránh double encode hoặc đổi dấu **+** thành space.

### 12.4. Không dùng catch-all exception để dừng phân trang

Một 404/429/503 từ upstream là HTTP response, không tự là dấu hiệu hết trang. Nếu API quy định cách kết thúc khác, phải xử lý **đúng schema/status contract**. Đừng dùng catch(Exception) rồi return emptyList, vì nó che token expiry, DNS, TLS, parser error và dữ liệu chưa lấy đủ.

## 13. Spring WebClient: đọc tuần tự bằng reactive pipeline

**WebClient** thích hợp khi nguồn HTTP, xử lý dữ liệu và downstream sink đều hỗ trợ non-blocking I/O. Nhưng một cursor chain có **phụ thuộc dữ liệu**: phải đọc page N để biết nextCursor của page N+1. Không thể dùng **flatMap concurrency=100** để tự đoán 100 cursors chưa có.

### 13.1. Cấu hình WebClient rõ transport, codecs và redirect

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(4));

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .exchangeStrategies(strategies)
        .build();
~~~

**maxInMemorySize** giới hạn memory buffering của codecs cho nhiều response decoding scenarios, nhưng không thay giới hạn số items, JSON nesting, header size hay streaming sink. DNS/connect/pool acquisition và overall deadline phải cấu hình theo SLA.

### 13.2. Flux duyệt cursor có thứ tự, không gom mọi trang

Ví dụ dùng DTO **CursorOrderPage** ở mục 7 và giữ **seen cursor riêng từng subscription**:

~~~java
import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveCursorOrders {
    private static final int LIMIT = 100;
    private static final int MAX_PAGES = 500;
    private final WebClient webClient;

    public ReactiveCursorOrders(WebClient webClient) {
        this.webClient = webClient;
    }

    public Flux<Order> scan(String accessToken) {
        return Flux.defer(() -> {
            long deadline = System.nanoTime()
                    + Duration.ofSeconds(30).toNanos();
            return fetchPage(
                    null, 0, new HashSet<>(),
                    accessToken, deadline);
        });
    }

    private Flux<Order> fetchPage(
            String cursor, int pageNumber,
            Set<String> seen, String token,
            long deadline) {
        return Flux.defer(() -> {
            if (pageNumber >= MAX_PAGES) {
                return Flux.error(
                        new IllegalStateException("Max pages exceeded"));
            }
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0L) {
                return Flux.error(
                        new IllegalStateException("Scan deadline"));
            }

            Mono<CursorOrderPage> pageMono = webClient.get()
                    .uri(builder -> {
                        var b = builder.path("/v1/orders")
                                .queryParam("limit", LIMIT);
                        if (cursor != null) {
                            b.queryParam("cursor", cursor);
                        }
                        return b.build();
                    })
                    .headers(h -> h.setBearerAuth(token))
                    .exchangeToMono(response -> {
                        if (response.statusCode().value() != 200) {
                            return response.createException()
                                    .flatMap(Mono::error);
                        }
                        return response.bodyToMono(
                                CursorOrderPage.class);
                    })
                    .timeout(Duration.ofNanos(remaining));

            return pageMono.flatMapMany(page -> {
                List<Order> items = page.items();
                if (items == null || items.size() > LIMIT
                        || page.hasMore() == null) {
                    return Flux.error(
                            new IllegalStateException(
                                    "Invalid page metadata"));
                }
                Flux<Order> current = Flux.fromIterable(items);
                if (!page.hasMore()) {
                    if (page.nextCursor() != null) {
                        return Flux.error(
                                new IllegalStateException(
                                        "Conflicting final cursor"));
                    }
                    return current;
                }
                String next = page.nextCursor();
                if (next == null || next.isBlank()
                        || !seen.add(next)) {
                    return Flux.error(
                            new IllegalStateException(
                                    "Missing/repeated cursor"));
                }
                // Trang kế chỉ subscribe sau khi phát xong trang này.
                return current.concatWith(
                        Flux.defer(() -> fetchPage(
                                next, pageNumber + 1,
                                seen, token, deadline)));
            });
        });
    }
}
~~~

### 13.3. Ưu điểm và giới hạn của pipeline

- **Flux.defer()** tạo observed cursors và deadline cho mỗi subscription; không dùng HashSet mutable global.
- **concatWith** giữ thứ tự, subscribe next-page sau khi downstream nhận items của trang hiện tại.
- **exchangeToMono** từ chối HTTP status khác 200, không biến 302 login hoặc 429 thành empty Flux.
- Không **block()** trên Netty event loop để chờ HTTP, token provider hoặc database.
- Khi subscriber cancel, reactive chain có thể hủy in-flight request và cleanup resources theo connector semantics.

**Giới hạn:** timeout ở **pageMono** áp cho request theo **remaining deadline tại lúc bắt đầu page**. Nó không tự ngắt subscriber/sink bị treo trong khi tiêu thụ items của trang cuối. Muốn hard end-to-end deadline, cần **external job watchdog/supervisor** có quyền cancel cả subscription và sink, và không commit sau deadline.

### 13.4. Backpressure không có nghĩa không thể hết memory

Flux vẫn decode một trang JSON thành **List<Order>**; response quá lớn có thể gây memory pressure trước item đầu. Giới hạn page size, codec maxInMemorySize, response bytes, record size và JSON nesting. Nếu API hỗ trợ NDJSON/export streaming, có thể dùng mô hình streaming theo contract thay vì buffer page JSON khổng lồ.

Nếu downstream repository là blocking, không gọi save trên Netty event loop. Dùng reactive repository hoặc isolate blocking work vào **boundedElastic/worker pool có giới hạn**, với backpressure và idempotent writes.

### 13.5. Khi nào được song song hóa?

Cursor chain phải đọc metadata từng page **tuần tự**. Có thể song song xử lý records **trong một page** nếu sink idempotent và không cần ordering, hoặc chạy **partitions độc lập** với cursors/checkpoints riêng. Với offset có **snapshot bất biến** và random access, có thể tải một window pages song song nhưng phải ghép đúng page order, giới hạn concurrency và quota. Không song song offset pages trên live mutable data rồi mặc định không duplicate/skip.

## 14. Aggregation: không nhất thiết gom mọi records vào một List

Sau khi lấy từng page, ứng dụng cần một trong các kết quả:

| Mục tiêu | Tổng hợp phù hợp | Rủi ro |
| --- | --- | --- |
| **UI hiển thị trang** | Giữ một page và next/back metadata. | Không cần tải cả collection. |
| **Đồng bộ dữ liệu** | Stream/batch upsert vào DB, checkpoint. | Duplicate/partial commits và token expiry. |
| **Tính tổng/số đếm** | Online aggregation có bounds. | Double count do duplicates, overflow. |
| **Export** | Ghi streaming ra file/object store với bounded buffers. | Partial artifacts, disk pressure và timeout. |
| **Join nhiều APIs** | Bounded join theo stable IDs hoặc external store. | Fan-out/N+1 và rate limit. |

### 14.1. Bounded-memory aggregation theo page

~~~text
Page 1 -> validate -> transform -> write batch -> commit -> checkpoint
Page 2 -> validate -> transform -> write batch -> commit -> checkpoint
Page 3 -> validate -> transform -> write batch -> commit -> checkpoint
...
~~~

Không nên làm thế này với collection không giới hạn:

~~~java
List<Order> all = new ArrayList<>();
while (hasNext) {
    all.addAll(downloadNextPage());
}
repository.saveAll(all);
~~~

Thay vào đó, ghi/upsert từng page hoặc từng bounded batch. **Consumer<Order>** chỉ giúp scanner không giữ mọi item; nếu consumer lại liên tục gọi **all.add(order)** vào List vô hạn, memory vẫn tăng.

### 14.2. Aggregation số học: overflow và duplicate

~~~java
long totalCents = 0L;
long count = 0L;
for (Order order : page.items()) {
    totalCents = Math.addExact(
            totalCents, order.amountCents());
    count = Math.addExact(count, 1L);
}
~~~

**Math.addExact** phát hiện overflow thay vì wrap âm, nhưng nếu cùng Order bị lặp giữa pages, tổng vẫn sai. Với tiền tệ, dùng **minor units (long) hoặc BigDecimal** theo contract/rounding policy; tránh float/double cho số tiền cần chính xác.

Nếu cần sum trên **unique order IDs**, dedup bằng HashSet chỉ phù hợp khi tập nhỏ có record budget. Với dataset lớn, dùng temporary database table/unique index, idempotent upsert và aggregate từ bảng chuẩn hóa, hoặc state store có TTL/partition theo nghiệp vụ.

### 14.3. Checkpoint phải gắn với durable writes

Giả sử đã đọc page P và nhận nextCursor C:

~~~text
Unsafe:
  persist checkpoint C
  write items of P
  crash giữa chừng -> mất các items chưa ghi

Safer:
  begin transaction
  upsert items of P idempotently
  persist checkpoint C cho cùng scan identity
  commit
~~~

Nếu sink database và checkpoint store **không nằm trong cùng transaction**, không thể giả vờ atomicity. Có thể dùng outbox/idempotent writes, durable queue/ack semantics hoặc reconciliation. Trường hợp crash **sau khi ghi page nhưng trước checkpoint**, worker có thể chạy lại page P; idempotent upsert giúp replay an toàn.

### 14.4. Một checkpoint đủ thông tin

~~~text
jobId: catalog-sync-2026-12
upstream: catalog-api
tenantScope: tenant-A
queryFingerprint: digest of normalized filter/sort/policy
strategy: CURSOR
continuationToken: [encrypted-protected-value]
snapshotId: optional
completedPages: 37
completedItems: 3650
schemaVersion: 1
lastDurableCommit: 2026-12-11T00:30:00Z
~~~

Đây là **schema minh họa**, không phải hướng dẫn ghi raw cursor vào file công khai. Token có thể nhạy cảm, phải lưu theo secret policy. Không resume bằng cursor của **tenant/query/sort** khác hoặc đã hết hạn. **completedItems** chỉ là metric, không thay transactional checkpoint.

### 14.5. Join nhiều nguồn và N+1 calls

Nếu mỗi Order cần thêm GET /customer/{id}, tải 10.000 orders có thể sinh thêm 10.000 calls. Dùng batch endpoint, server-side expansion, local bounded cache, request coalescing, concurrency limits và quota controls nếu upstream hỗ trợ. Pagination giảm page size chứ **không tự giải quyết fan-out**.

### 14.6. Chia batch theo transactions có giới hạn

Không giữ database transaction qua hàng trăm HTTP requests: tăng lock contention, timeout và rollback cost. Thường commit theo page hoặc bounded batch. Với consistency mạnh, dùng snapshot/version/change feed và reconciliation thay vì một transaction database kéo dài xuyên mạng.

### 14.7. Khi kết quả không thể biểu diễn bằng một lần scan

Một business report yêu cầu “doanh thu tháng 12 chính xác đến giờ khóa sổ” nhưng API chỉ cho live cursor, data có thể sửa trong lúc scan và không có snapshot. **Không tự gắn nhãn authoritative** cho phép cộng tổng qua các page. Cần export snapshot phía provider, reconciliation theo ledger/sequence hoặc change feed đủ mạnh; nếu chưa có, ghi rõ báo cáo có consistency limits.

## 15. Timeout, retry, rate limiting và lỗi giữa các trang

Một scan có thể gặp lỗi ở trang 1, 37 hay 500. Retry và checkpoint giúp tiếp tục nhưng phải giữ đúng **snapshot/cursor context**, không nhân requests vô hạn.

### 15.1. Phân biệt các loại timeout

~~~mermaid
flowchart LR
    A["Logical scan"] --> B["Page N"]
    B --> C["Pool acquisition"]
    C --> D["DNS, TCP, TLS"]
    D --> E["Response headers"]
    E --> F["Response body"]
    F --> G["Downstream sink + checkpoint"]
    G --> H["Page N+1"]
~~~

| Giới hạn | Cần bảo vệ điều gì? |
| --- | --- |
| **Pool acquire timeout** | Chờ connection/stream capacity tại client. |
| **DNS/connect/TLS timeout** | Thiết lập network transport. |
| **Response timeout** | Chờ response headers hoặc read inactivity theo HTTP library. |
| **Body size/time limit** | Ngăn trang dữ liệu quá lớn hoặc stream kéo dài. |
| **Per-page deadline** | Không để một trang treo vô hạn. |
| **Overall scan deadline** | Không để 500 pages × 5 giây vượt job SLA. |
| **Sink/database timeout** | Không để writes/checkpoint treo. |
| **Queue/worker deadline** | Không giữ background job khi caller đã cancel/lease hết hạn. |

Một request timeout 5 giây **không tự biến toàn bộ scan 500 trang thành 5 giây**. Muốn hard deadline phải bao **network, body, xử lý và sink**. Với JDK BodyHandlers.ofInputStream, đọc body sau khi send trả InputStream cần ranh giới timeout/cancellation bổ sung.

### 15.2. 429 và Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{"title":"Rate limit exceeded"}
~~~

**Retry-After** có thể là **delta-seconds** hoặc **HTTP date**. Parser phải xử lý theo RFC semantics; khi value không hợp lệ, áp fallback policy có giới hạn. Không sleep vô hạn hay tin unbounded Retry-After vượt job deadline. Retry attempts cũng phải qua **rate limiter**, không nhân thêm lưu lượng.

Với nhiều workers dùng cùng API key/tenant quota, giới hạn concurrency trong từng worker chưa đủ. Cần shared/distributed quota hoặc coordinator nếu upstream rate limit theo account.

### 15.3. Khi nào retry một GET page?

Một GET page **thường an toàn về HTTP side effects** để retry, nhưng kết quả page có thể khác trên live dataset. Cần phân biệt:

- Retry cùng **snapshot/cursor token** trong thời gian hiệu lực: thường phù hợp khi provider bảo đảm stable view/replay.
- Retry **offset** trên live collection: có thể nhận một trang khác do inserts/deletes; sink idempotent và reconciliation vẫn cần.
- Retry sau **429/503**: dùng backoff/jitter, tôn trọng Retry-After/deadline.
- Retry sau **connection reset**: GET có thể được thử lại theo policy, nhưng không mặc định báo “đã quét ổn định”.
- **401 invalid_token**: chỉ reacquire token có điều kiện, retry GET hữu hạn khi registration/audience đúng; **403 insufficient_scope** không giải quyết bằng retry cùng token.
- **400 invalid_cursor** hoặc **410 cursor expired**: **không retry vô hạn** với cùng token; đánh dấu scan chưa hoàn tất.

Không đưa **mọi RuntimeException** vào retry. JSON decoder failure, malformed Link, repeated cursor, security policy rejection và invalid authorization đều có thể là **permanent errors**.

### 15.4. Retry budget và page budget là hai đồng hồ riêng

Ví dụ:

~~~text
Max logical pages = 200
Max HTTP attempts total = 230
Max retries per page = 2
Max overall wall time = 60 seconds
Max simultaneous in-flight page reads = 1 (cursor chain)
~~~

Nếu mỗi trang có tới ba attempts, worst-case không được phép là 600 requests không kiểm soát. Có **total attempts budget** bên cạnh max retries per page. Nếu đã hết budget, kết quả phải là **partial/failed**, không báo “no more pages”.

### 15.5. Body lỗi HTTP không phải một page rỗng

Một server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html>Sign in to continue...</html>
~~~

hoặc:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"error":"maintenance"}
~~~

Nếu decoder hoặc filter biến mọi lỗi thành **items=[]**, job có thể dừng sớm và báo dữ liệu đã đồng bộ đủ. Luôn kiểm tra **status + content type + schema + pagination metadata**, sau đó quyết định retry/dừng. Một HTTP 200 chứa HTML login page **không phải** trang JSON hợp lệ.

### 15.6. Page count, payload size và decompression

Các limits không thay thế nhau:

- **MAX_PAGES** chặn rất nhiều requests nhỏ.
- **MAX_RECORDS** chặn số items xử lý.
- **MAX_PAGE_BYTES** chặn một response JSON quá lớn.
- **MAX_JSON_DEPTH** và string length limits giảm parser/heap pressure.
- **MAX_DECOMPRESSED_BYTES** quan trọng khi server dùng gzip/br; Content-Length có thể phản ánh compressed size hoặc không có.
- **MAX_TOTAL_BYTES** chặn data volume cộng dồn.

Không tự coi header **Content-Length** là đáng tin đủ để giới hạn body; response có thể dùng chunked/HTTP2 DATA frames. Giới hạn cần được thực thi trên bytes đọc/decompressed/decoded theo transport.

### 15.7. HTTP/2 multiplexing không cho phép bỏ quota

HTTP/2 có thể có nhiều streams trên cùng TCP connection. **maxConnections=4 không có nghĩa tối đa bốn GET pages đồng thời**. Với cursor chain, concurrency trang vẫn nên là 1 theo dependency; với partitions có thể dùng concurrency limit và kiểm soát upstream **SETTINGS_MAX_CONCURRENT_STREAMS**, HTTP status 429 và flow-control pressure.

### 15.8. Cancellation và partial output

Nếu caller hủy scan sau page 25:

1. Không khởi tạo page 26.
2. Cancel/close in-flight HTTP stream và release pool resources.
3. Hoàn tất/rollback batch đang ghi theo transaction policy.
4. Persist checkpoint **chỉ đến trang đã commit**.
5. Đánh dấu job **cancelled/partial** thay vì completed.
6. Không xóa dữ liệu đã ghi nếu pipeline hỗ trợ safe resume, trừ khi business contract yêu cầu transaction-like rollback.

## 16. Bảo mật URL, Link, cursor và credentials

**Pagination** không được phép bypass các hàng rào outbound HTTP security. Một Link next hoặc cursor từ upstream là input chưa tin cậy đối với application. Đặt URL policy trước mỗi request và giữ credentials theo resource origin/audience.

### 16.1. Tình huống Link next sai origin

~~~http
HTTP/1.1 200 OK
Link: <https://untrusted.example.org/collect?x=1>; rel="next"
Content-Type: application/json

{"items":[{"id":"order-42"}]}
~~~

Nếu client copy **Authorization: Bearer INVENTORY_TOKEN** vào request tới host đó, token bị lộ. Thứ tự đúng:

~~~text
Parse Link -> resolve URI -> validate scheme/host/port/path
-> validate network destination and tenant/query scope
-> select credentials for approved origin
-> send ONE HTTP request
~~~

**Không** xây URL bằng Link rồi gọi ngay trước khi validate; và không chỉ kiểm tra URL trang đầu.

### 16.2. Những dạng target cần xét

| Link target/cursor URL | Rủi ro |
| --- | --- |
| **http://api.example.com/...** | HTTPS downgrade, credential over plaintext. |
| **https://api.example.com:8443/...** | Đổi effective port và origin. |
| **https://api.example.com.evil.test/...** | Hostname giả qua prefix/suffix. |
| **https://api.example.com@evil.test/...** | api.example.com chỉ là userinfo, host thật evil.test. |
| **https://127.0.0.1/...** hoặc **https://[::1]/...** | Loopback SSRF. |
| **https://api.example.com/admin/...** | Same-origin nhưng ngoài route được cấp. |
| **?tenant=other&cursor=...** | Có thể đổi tenant/filter trong cùng origin. |
| **//cdn.example.net/...** | Network-path reference đổi host. |
| **?cursor=secret-value** | Secret có thể vào URL logs/traces/history. |

**Exact-origin validation vẫn không đủ** nếu DNS hostname được allowlist resolve tới IP nội mạng hoặc proxy tự resolve khác JVM. Với URLs có thể bị tấn công, cần **actual-connect/egress network controls** chặn loopback/private/link-local/metadata theo contract, đồng thời giữ TLS SNI và hostname verification đúng.

### 16.3. Cursor của server cần được xác thực

Trên server, cursor có thể chứa last key, filters hoặc snapshot ID được encode. Không coi **Base64 là chữ ký**: attacker có thể sửa data nếu server không có signature/MAC hoặc server-side state validation. Với signed cursor:

- Bind tenant/principal/authorization và filter/sort.
- Có expiry/version để tránh cursor cũ kéo dài vô hạn.
- Giữ HMAC/signature validation và key rotation theo policy.
- Nếu token chứa dữ liệu nhạy cảm, **ký không phải mã hóa**; cân nhắc encrypt/opaque reference.
- Kiểm tra cursor đã decode không được phép mở rộng kết quả vượt phân quyền.

Trên client, cursor là opaque; đừng cố kiểm tra chữ ký của một token proprietary nếu API không cung cấp contract/key. Client nên giữ token an toàn và chuyển nguyên vẹn theo URI encoding policy.

### 16.4. User-supplied offset và resource abuse

Offset không phải credential nhưng attacker có thể gửi **offset cực lớn, limit cực lớn hoặc page negative** gây tốn DB/CPU. Backend phải clamp/validate bounds, enforce pagination max size/max depth, rate limiting và query timeout. Một client không nên truy cập page=999999999 cho mọi user vì một parameter không giới hạn.

### 16.5. Redirect khác Link navigation nhưng cả hai cần validation

Một API có thể:

~~~text
GET /v1/orders?cursor=A
  -> HTTP 302 Location: /new-api/orders?cursor=A
  -> HTTP 200 Link: <...cursor=B>; rel=next
~~~

**HTTP redirect** và **Link next** là hai cơ chế khác nhau. Nếu bật automatic redirects, application có thể mất quyền kiểm tra intermediate Location. Với strict client, tắt auto-follow và áp **per-hop policy** cho cả 3xx trước khi xử lý Link 200; hoặc có transport pre-connect hook được kiểm chứng.

### 16.6. Cookies, cache và tenant isolation

Không gắn global Cookie/Authorization cho HTTP client dùng chung nhiều tenant. Nếu collection API được trả theo user session:

- Cookie jar phải partition theo user/tenant, không chia sẻ session state.
- Cached page JSON và nextCursor phải partition theo security context.
- **Cache-Control: private/no-store** theo độ nhạy; không giả định Link/ETag tự tách cache.
- **Vary** và HTTP cache semantics phải tương thích với auth; không lưu personalized response vào shared cache.

Không cache cả pagination result dưới key chỉ gồm URL nếu body phụ thuộc Authorization/Cookie/tenant hoặc snapshot. Một Link next có thể chứa cursor nhạy cảm; không xuất raw Link vào metrics.

## 17. Observability, caching và đánh giá hiệu năng

Phân trang có thể tạo hàng trăm HTTP exchanges cho một logical business operation. Một trace chỉ ghi **GET /v1/orders = 200** không cho biết job đã hoàn tất, gặp 429 ở trang 37 hay đang lặp cùng cursor.

### 17.1. Metrics theo logical scan và từng page

| Metric hoặc thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **scan.status** | completed, partial, cancelled, failed. | Phải phản ánh trạng thái checkpoint. |
| **scan.pages_fetched** | Số pages đã nhận thành công. | Không đồng nghĩa pages đã commit. |
| **scan.pages_committed** | Số pages đã được sink xác nhận bền vững. | Quan trọng khi resume. |
| **scan.records_seen** | Tổng records trong response. | Có thể gồm duplicates. |
| **scan.records_written** | Records ghi/upsert thành công. | Có thể khác records_seen. |
| **scan.duplicate_count** | Duplicates theo stable identity/version. | Phân tích snapshot/offset shifting. |
| **scan.duration** | Tổng thời gian từ start tới finish/cancel. | Gồm retries/backoff/sink. |
| **page.http.duration p95/p99** | Độ trễ từng request. | Tách network và body decoding khi có thể. |
| **page.size_items / size_bytes** | Phân phối kích thước page. | Phát hiện response cap/size anomalies. |
| **pagination.strategy** | offset, cursor, link. | Low cardinality. |
| **pagination.no_progress** | Offset/cursor/Link lặp, empty stalls. | Có thể là API bug hoặc replay loop. |
| **pagination.next_url_rejected** | URL policy chặn Link next. | Đo security boundary. |
| **http.status / retry_reason** | 200, 401, 429, 503, timeout, invalid_cursor. | Không gộp vào một 5xx. |
| **rate_limit.delay** | Thời gian chờ Retry-After/quota. | Không log raw credentials. |
| **checkpoint.age / resume_count** | Mức tiến độ và khả năng recovery. | Không ghi raw cursor vào labels. |

Các tên trên là **mô hình metrics minh họa**, không phải danh sách những metrics được Spring/Netty/OkHttp tự phát đúng tên. Chọn labels có cardinality thấp: upstream group, route template, tenant class nếu được duyệt, strategy, failure kind. Không đưa **cursor, offset raw rất lớn, order ID, Link URL, bearer token hoặc full query** vào metric labels.

### 17.2. Trace một scan nhiều trang

~~~text
span: catalog-sync
  strategy=cursor
  snapshot_mode=server-token
  pages_fetched=12
  pages_committed=11
  items_committed=1080
  status=partial
  last_failure=retry_budget_exhausted
  child spans:
    http GET /v1/orders (page 10): 200
    db upsert page 10: committed
    http GET /v1/orders (page 11): 429
    rate-limit delay: 2.0s
    http GET /v1/orders (page 11): 503
~~~

Đây là cách mô tả **logical operation** và per-page attempts; trace IDs giúp liên kết các tầng mà không công khai continuation token. Nếu job có nhiều partitions, thêm partition ID dạng low-cardinality/được bảo vệ, không đưa raw tenant IDs hay customer IDs vào telemetry chung.

### 17.3. Log đủ điều tra nhưng không lộ token

Nên log:

~~~text
upstream=catalog
route=/v1/orders
strategy=LINK
page_index=14
page_size=100
has_next=true
next_origin_allowed=true
http_status=200
elapsed_ms=83
~~~

Không log:

~~~text
Authorization: Bearer <secret>
Link: <https://api.example.com/v1/orders?cursor=<secret>>; rel=next
full customer data or signed export URL
~~~

**Cursor không phải UUID vô hại mặc định.** Nó có thể mang dữ liệu định danh hoặc token được ký/mã hóa. Nếu cần fingerprint để so sánh logs, chỉ làm theo security policy có secret-safe keyed hashing/retention và không đưa fingerprint vào public metrics labels.

### 17.4. Cache và pagination

HTTP responses có thể chịu **Cache-Control, ETag, Last-Modified, Vary**, nhưng cache đúng cho one page chưa đảm bảo collection snapshot. Lưu ý:

- Một GET page offset của public immutable catalog có thể cache theo policy, nhưng nếu server chèn/xóa records, các cached pages ở các thời điểm khác nhau có thể tạo **scan không nhất quán**.
- Cursor URL chứa query token có thể là secret và cần protection; không cache vào public CDN nếu body personalized.
- Một **304 Not Modified** không chứa representation body mới; client có HTTP cache đúng có thể dùng cached representation, nhưng paginator thủ công mong 200 JSON không nên coi 304 là **empty page**.
- **Vary: Authorization** hoặc **Vary: Cookie** không tự thay Cache-Control: private/no-store và identity isolation ở ứng dụng.
- Một response có **Link header** có thể được cache cùng representation; Link target đã cache vẫn cần kiểm tra outbound URL policy trước request.

Nếu cần **consistent full export**, một snapshot/export endpoint thường dễ kiểm soát hơn việc cache nhiều live pages rồi ghép chúng thành một kết quả giả snapshot.

### 17.5. Tuning page size và throughput

| Page size | Mặt lợi | Mặt hại |
| --- | --- | --- |
| **Nhỏ (10-25)** | Body nhỏ, lỗi ảnh hưởng ít records, UI nhanh. | Nhiều HTTP round trips, overhead/429 dễ tăng. |
| **Trung bình (50-200)** | Cân bằng throughput/latency cho nhiều APIs. | Phải benchmark theo payload thực. |
| **Lớn (1000+)** | Giảm số requests nếu API hỗ trợ. | Body decode lớn, GC/memory, timeout và replay page tốn hơn. |

Không khẳng định 100 luôn tốt nhất. Tối ưu theo **payload size distribution, server max limit, p95/p99, network RTT, DB write throughput và rate limit**. Khi JSON item rất lớn, limit=100 có thể đã vượt maxInMemorySize; khi item rất nhỏ, limit=100 có thể chưa đủ hiệu quả.

### 17.6. Ước lượng request count

Nếu tập có N items và mỗi page chứa tối đa L items, số pages lý tưởng khoảng:

\[
\left\lceil \frac{N}{L} \right\rceil
\]

Ví dụ 10.000 items với limit=100 thường cần khoảng **100 pages** nếu server trả đầy đủ và có snapshot ổn định. Thực tế có thể khác vì server cap, filtering, empty intermediate pages, retries hoặc partial windows. Nếu request quota chỉ 60 requests/phút, một job cần tối thiểu khoảng 100 giây chỉ cho request slots, chưa tính body/DB work; chọn deadline thực tế.

### 17.7. Một HTTP/2 connection có nhiều streams nhưng cursor vẫn tuần tự

HTTP/2 multiplexing giúp throughput khi có nhiều **independent** requests, không làm một cursor chain trở thành parallelizable. Một user-facing UI có thể đồng thời lấy **orders** và **customers** với hai endpoints độc lập; nhưng page N+1 của một cursor scan phụ thuộc token từ page N. Hiểu dependency để tránh concurrency ngẫu nhiên làm hỏng ordering/authorization.

## 18. Kiểm thử offset, cursor và Link qua HTTP socket

Một test chỉ mock **PageRepository.findNext()** không chứng minh JDK/RestClient/WebClient thực sự encode cursor, đọc Link headers, giữ Authorization đúng origin hoặc đóng HTTP response body. **MockWebServer** và **WireMock** cho phép kiểm thử HTTP wire behavior trên socket loopback có kiểm soát; database consistency cần tests riêng.

### 18.1. JUnit 5 + MockWebServer: cursor được phát lại chính xác

Ví dụ dùng **MockWebServer 4.x**, **Jackson databind**, **JDK HttpClient** và **JUnit 5**. HTTP plaintext tại loopback chỉ dành cho test với credential tổng hợp; production phải dùng HTTPS và chính sách outbound rõ ràng.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.HashSet;
import java.util.concurrent.TimeUnit;
import okhttp3.HttpUrl;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class CursorOverHttpTest {
    record WirePage(
            List<String> items, String nextCursor, Boolean hasMore) {}

    @Test
    void encodesCursorAndStopsOnExplicitFinalPage()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"items\":[\"A\",\"B\"],"
                            + "\"nextCursor\":\"c+1/=\","
                            + "\"hasMore\":true}"));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setBody("{\"items\":[\"C\"],"
                            + "\"nextCursor\":null,"
                            + "\"hasMore\":false}"));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            ObjectMapper mapper = new ObjectMapper();
            String cursor = null;
            Set<String> seen = new HashSet<>();
            List<String> items = new ArrayList<>();

            for (int page = 0; page < 3; page++) {
                HttpUrl.Builder url = server.url("/v1/orders")
                        .newBuilder()
                        .addQueryParameter("limit", "2");
                if (cursor != null) {
                    url.addQueryParameter("cursor", cursor);
                }
                HttpRequest request = HttpRequest.newBuilder()
                        .uri(url.build().uri())
                        .header("Authorization",
                                "Bearer synthetic-test-token")
                        .GET()
                        .build();
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());
                assertEquals(200, response.statusCode());
                WirePage data = mapper.readValue(
                        response.body(), WirePage.class);
                assertNotNull(data.items());
                assertNotNull(data.hasMore());
                items.addAll(data.items());

                if (!data.hasMore()) {
                    assertNull(data.nextCursor());
                    break;
                }
                cursor = data.nextCursor();
                assertNotNull(cursor);
                assertTrue(seen.add(cursor));
            }
            assertEquals(List.of("A", "B", "C"), items);
            assertEquals(2, server.getRequestCount());

            RecordedRequest first =
                    server.takeRequest(2, TimeUnit.SECONDS);
            RecordedRequest second =
                    server.takeRequest(2, TimeUnit.SECONDS);
            assertNotNull(first);
            assertNotNull(second);
            assertNull(first.getRequestUrl()
                    .queryParameter("cursor"));
            assertEquals("c+1/=", second.getRequestUrl()
                    .queryParameter("cursor"));
            assertEquals("Bearer synthetic-test-token",
                    first.getHeader("Authorization"));
            assertEquals("Bearer synthetic-test-token",
                    second.getHeader("Authorization"));
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Vì sao dùng HttpUrl.Builder trong test?** Để test query-parameter encoding với một opaque cursor chứa dấu **+**, **/** và **=** mà không tự ghép chuỗi rồi nhầm form encoding. Trong production, URI builder phải tương thích chính xác provider contract; test đọc lại parameter **đã decode** từ request thực.

Đây là **test wire behavior với response nhỏ kiểm soát**, nên sử dụng **BodyHandlers.ofString()** cho đơn giản. Nó không có body byte limit; **không sao chép nguyên mẫu** tới endpoint cho phép response không giới hạn. Bản production ở mục 7-11 dùng stream có giới hạn bytes và cần watchdog đọc body.

### 18.2. Test Link next sai origin nhận zero requests

Một test bảo mật cần chứng minh **đích bị từ chối không hề nhận network request**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class LinkExfiltrationTest {
    @Test
    void deniedNextOriginDoesNotReceiveRequest()
            throws Exception {
        MockWebServer source = new MockWebServer();
        MockWebServer denied = new MockWebServer();
        source.start();
        denied.start();
        try {
            source.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setHeader("Link",
                            "<" + denied.url("/collect")
                                    + ">; rel=\"next\"")
                    .setBody("{\"items\":[]}"));

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(source.url("/v1/orders").uri())
                    .header("Authorization",
                            "Bearer synthetic-test-token")
                    .GET()
                    .build();
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            assertThrows(SecurityException.class, () ->
                    StrictNextLink.next(
                            response.uri(),
                            response.headers().allValues("Link")));
            assertEquals(1, source.getRequestCount());
            assertEquals(0, denied.getRequestCount());
        } finally {
            source.shutdown();
            denied.shutdown();
        }
    }
}
~~~

Test này dùng **localhost HTTP** để minh họa **Link target bị StrictNextLink từ chối**. Lỗi có thể do scheme/host/path đều ngoài allowlist strict (như dự kiến), và application test cố ý **không gọi next** sau khi parser trả lỗi. Để kiểm thử end-to-end paginator với allowed origin, nên **inject approved base URI và URL policy** trong fixture HTTPS có certificate test; không hard-code bypass production hostname validation. Thêm test **next link hợp lệ được follow đúng một lần** và kiểm tra actual requests/headers.

### 18.3. MockWebServer không thay được database consistency test

Một mock server có thể script phản hồi:

~~~text
Page 0 offset=0 returns [F,E,D]
Insert G before next request
Page 1 offset=3 returns [D,C,B]
~~~

Test này cho thấy **D duplicate**. Nó không chứng minh một backend dùng snapshot isolation trả kết quả đúng hoặc index hỗ trợ keyset seek. Cần DB integration tests với concurrent writes, ORDER BY ties, deletion và cursor predicates theo DB engine/collation thật.

### 18.4. Các test cực trị của token và status

Thiết lập fixtures để kiểm tra:

- **nextCursor rỗng/lặp**, hasMore=true nhưng null cursor, hasMore=false nhưng cursor còn.
- **nextOffset âm/không tăng**, page index vượt max, payload lớn hơn MAX_PAGE_BYTES.
- **Link có hai next**, rel khác next, title chứa dấu phẩy, target tương đối và Link cross-origin.
- **401/403/429/503** với Content-Type JSON/error; **200 HTML login**.
- Timeout ở response headers và body; gzip response quá lớn sau decompression.
- Cursor hết hạn giữa job, API trả 400/410 theo contract.
- Job cancel giữa DB commit và checkpoint.
- Concurrent modifications của dataset khi offset scan.

Tất cả tests phải có timeout hữu hạn và đóng servers, response bodies, sockets và reactors/connection providers khi tạo riêng.

### 18.5. Ma trận kiểm thử phân trang và tổng hợp

| # | Tình huống | Điều cần chứng minh |
| --- | --- | --- |
| 1 | Offset 0, limit 100 | URL/query đúng contract. |
| 2 | Page one-based vs zero-based | Không bỏ trang đầu hoặc lấy lại trang đầu. |
| 3 | Offset lớn | Overflow được chặn, deep pagination budget hữu hạn. |
| 4 | Server trả nextOffset khác offset+limit | Dùng nextOffset đúng contract, không nhảy mất records. |
| 5 | nextOffset giữ nguyên/giảm | Dừng với non-progress error. |
| 6 | items rỗng và nextOffset hợp lệ | Theo semantics API, không tự dừng sai. |
| 7 | Trang ngắn nhưng hasMore=true | Không tự kết luận trang cuối nếu contract không nói vậy. |
| 8 | Total count thay đổi | Không dùng live total như snapshot tuyệt đối. |
| 9 | ORDER BY không có unique tie-breaker | Test duplicates/skips khi sort ties. |
| 10 | Insert trước offset giữa 2 trang | Chứng minh duplicate/skip có thể xảy ra. |
| 11 | Delete trước offset giữa 2 trang | Kiểm tra records có thể bị bỏ sót. |
| 12 | Keyset (timestamp,id) DESC | Next predicate và unique order đúng. |
| 13 | Cursor opaque có dấu + / = | Query encode/decode bảo toàn token. |
| 14 | Cursor thuộc tenant khác | Resource server từ chối; client không reuse checkpoint sai. |
| 15 | Cursor hết hạn | Dừng/restart/reconcile theo policy, không bỏ qua. |
| 16 | Cursor lặp | Phát hiện cycle trước request mới. |
| 17 | hasMore=true, cursor null | Báo invalid metadata. |
| 18 | hasMore=false, cursor còn | Báo metadata mâu thuẫn. |
| 19 | Empty page có nextCursor mới | Có max empties/pages và tiến độ hợp lệ. |
| 20 | Missing hasMore | Không mặc định Boolean false và dừng im lặng. |
| 21 | Link rel=next cùng origin | Parse và follow đúng URL. |
| 22 | Link rel=first xuất hiện trước next | Không chọn link đầu làm next. |
| 23 | Link chứa URL với dấu phẩy | Không split sai trong <...>. |
| 24 | Link title quoted có dấu phẩy | Không cắt quoted parameter. |
| 25 | Nhiều Link field lines | Parser nhận đủ header values. |
| 26 | Link rel="next prev" | Tìm đúng next token trong rel list. |
| 27 | Duplicate rel=next | Fail closed, không chọn tùy ý. |
| 28 | Link anchor override | Chỉ hỗ trợ nếu context policy cho phép; ví dụ strict reject. |
| 29 | Link next sang host ngoài allowlist | Không phát network request/token. |
| 30 | Link next qua HTTP downgrade | Reject trước connect. |
| 31 | Link same-origin nhưng đổi tenant/filter | Không mở rộng scope của job. |
| 32 | DNS rebinding hoặc proxy resolve private IP | Egress policy chặn actual destination. |
| 33 | 302 Location thay vì Link 200 | Không follow tự động qua policy. |
| 34 | 200 HTML login page | Không parse thành page; phân loại session failure. |
| 35 | 401 invalid_token | Reacquire đúng policy, không vòng lặp. |
| 36 | 403 insufficient_scope | Không retry như 429/503. |
| 37 | 429 Retry-After | Delay có giới hạn, chia sẻ quota đúng. |
| 38 | 503 rồi phục hồi | Backoff/jitter và retry total budget. |
| 39 | 304 cache revalidation | Không hiểu body rỗng là pagination EOF. |
| 40 | JSON page vượt byte/item limit | Fail bounded-memory, cleanup body. |
| 41 | Job crash sau DB commit trước checkpoint | Replay idempotent, không duplicate effects. |
| 42 | Job crash sau checkpoint trước ghi records | Thiết kế atomicity ngăn mất records. |
| 43 | User A/B hoặc tenant A/B chạy song song | Cursor, bearer, cache và checkpoints tách biệt. |
| 44 | Downstream sink chậm | Backpressure, bounded queues, không tích lũy vô hạn. |
| 45 | HTTP/2 với nhiều partitions | Stream concurrency hạn chế, không bão 429. |
| 46 | Cancellation khi đang đọc body | Cancel/close stream, không commit checkpoint sai. |
| 47 | API trả 206 Partial Content | Không nhầm Range/Content-Range với page API. |
| 48 | Cached page stale so với snapshot | Báo inconsistent output hoặc dùng snapshot-specific cache. |

### 18.6. Không cần 48 phép thử trong một unit test

Có thể chia:

- **Unit tests:** nextOffset/nextCursor progression, Link lexer/parser, URL allowlist, deadline/attempt budget và checkpoint state machine.
- **HTTP integration tests:** JDK/RestClient/WebClient thực qua socket; status, body, headers, redirects, encoding, Link multiple fields và cleanup.
- **DB integration tests:** stable tie-breaker, keyset predicates, concurrent insert/update/delete, idempotent writes và transaction checkpoint.
- **Security tests:** wrong-tenant cursor, Link SSRF, TLS/credential scope, log redaction và egress IP blocks.
- **Load/soak tests:** large datasets, memory bounds, per-page latency, rate limiting, HTTP/2/connection pooling và recovery.

Một test chỉ assert **pagesFetched=100** không đủ chứng minh dữ liệu **đầy đủ và duy nhất**. Kiểm thử nghiệp vụ phải kiểm tra stable IDs/versions, expected snapshot records, duplicate effects và status của job.

## 19. Năm tình huống tích hợp thực tế

### 19.1. Trang quản trị hiển thị 25 bản ghi mỗi lần

Giả sử admin UI cần mở trang 5 trong một danh sách 1.000 khách hàng, và dữ liệu ít thay đổi trong thời gian ngắn. **Offset/page pagination** thường phù hợp:

~~~text
GET /v1/customers?page=5&size=25&sort=createdAt,desc
~~~

Nhưng cần xác minh **page=5 là one-based hay zero-based**, server giới hạn size nào, sort tie-breaker có ổn định không, total count có được cập nhật theo live view không. UI nên hiển thị **page 5 tại thời điểm lấy dữ liệu**, không hứa một record sẽ luôn ở cùng page khi dữ liệu thay đổi.

**Không tải tất cả 1.000 customers** chỉ để hiển thị 25; bảo đảm ứng dụng không gọi page N+1 liên tục khi user chưa yêu cầu.

### 19.2. Đồng bộ 10 triệu sự kiện theo cursor

Một dịch vụ audit cần đồng bộ event logs mới theo thứ tự **sequence ASC, eventId ASC**. Cursor/keyset có thể phù hợp hơn deep offset:

~~~text
GET /v1/events?limit=500&cursor=<opaque>
200 items=[...], nextCursor=...

Worker:
  validate response
  write events idempotently
  commit checkpoint per batch
  continue until snapshot/watermark boundary
~~~

Cần trả lời:

- Cursor có đại diện **snapshot** hay chỉ vị trí theo live view?
- Nếu records đến muộn, provider có stable sequence không?
- Cursor có expiry? Có thể resume sau job downtime 12 giờ?
- Có thể tạo **partitions theo tenant/date** với cursors độc lập không?
- Audit sink có unique index **(tenant,eventId)** và version rules không?

Một hệ thống audit có yêu cầu đầy đủ nghiêm ngặt thường cần **change feed/CDC, transaction log hoặc export snapshot**, không chỉ dựa vào opaque cursor từ endpoint bất kỳ.

### 19.3. SaaS CRM trả Link header với rel=next

Một API trả:

~~~http
HTTP/1.1 200 OK
Link: <https://api.example.com/v1/contacts?limit=50&cursor=C2>; rel="next"
Content-Type: application/json

{"items":[{"id":"c1"}]}
~~~

Client nên:

1. Lấy **Link** qua headers chứ không dựa vào body count.
2. Parse đúng **rel next** giữa các Link values.
3. Resolve URI relative nếu cần.
4. So **scheme/host/port/path**, filter/tenant context và actual egress destination.
5. Gắn token chỉ khi resource origin/audience được phép.
6. Kiểm tra status, body size, record IDs và tiếp tục cho tới khi không còn rel=next theo contract.
7. Giới hạn max pages/deadline/attempts và checkpoint sau durable writes.

Nếu một Link target là CDN cho downloads, policy có thể cho phép cross-origin **với credential riêng**; không vì đang parse Link next mà cho mọi external URLs quyền sử dụng token CRM.

### 19.4. Đồng bộ hóa đơn tài chính với snapshot và reconciliation

Đối với dữ liệu thanh toán, “tổng doanh thu chính xác” cần một **snapshot/watermark** đáng tin. Ví dụ provider hỗ trợ:

~~~text
POST /v1/reports  -> 202 Accepted + reportId
GET /v1/reports/{reportId} -> status=ready, snapshotId=S
GET /v1/reports/{reportId}/rows?cursor=... -> pages
~~~

Đây là **API giả định** minh họa một export snapshot; report creation có thể là POST với idempotency key theo provider contract. Client cần **poll job status có deadline/backoff**, lấy pages gắn cùng snapshot S, lưu records/version và đối soát tổng count/amount với metadata report nếu có.

Không tự sum các trang live offset được lấy trong 30 phút rồi đặt nhãn “báo cáo thanh toán thời điểm T” nếu không có snapshot. Với dữ liệu tài chính, mọi duplicate/missing record phải có quy trình reconciliation.

### 19.5. Một aggregator gọi ba upstreams để dựng dashboard

~~~mermaid
flowchart TD
    U["Dashboard request"] --> G["Aggregator service"]
    G --> A["Orders API: paginated"]
    G --> B["Inventory API: paginated"]
    G --> C["Pricing API: batch lookup"]
    A --> D["Merge by stable IDs with bounds"]
    B --> D
    C --> D
    D --> R["Dashboard summary"]
~~~

Nếu frontend SLA là 1 giây nhưng Orders API cần 200 pages, **không nên duyệt toàn collection trong synchronous request**. Có thể dùng precomputed summary, materialized view, incremental sync hoặc server-side aggregate endpoint. Dùng HTTP/2/parallelization cũng không thay thế giới hạn tổng latency và backend quotas.

Với một dashboard chỉ cần **số lượng đơn theo status**, tốt hơn yêu cầu API cung cấp **aggregate counts** hoặc duy trì cache/state đã được xác minh thay vì kéo mọi page rồi đếm.

### 19.6. Khi một trang bị lỗi giữa chừng

Ví dụ job chạy tới page 37:

~~~text
Pages 0..36: fetched and committed
Page 37: 429, Retry-After: 3
After bounded retry: 503
Overall deadline exhausted
~~~

Trạng thái đúng:

~~~text
jobStatus = PARTIAL
lastCommittedPage = 36
checkpoint = continuation after page 36
failureKind = retry_budget_exhausted
nextAction = resume when schedule/owner policy allows
~~~

Không báo **COMPLETED** chỉ vì đã xử lý 3.700 records; cũng không xóa checkpoint rồi bắt đầu lại một scan live offset không kiểm soát. Khi resume, kiểm tra cursor validity, query fingerprint, tenant/snapshot và idempotent sink.

### 19.7. Khi upstream trả total count khác số items đã duyệt

Ví dụ total=100 ở trang đầu nhưng job thực tế nhận 104 items sau nhiều redirects/updates. Có thể do total count là **ước lượng**, snapshot thiếu, duplicates, query filters đổi, hoặc server bug. Không đơn giản **truncate** xuống 100 rồi nói đã đúng.

Nên ghi sự khác biệt, kiểm tra documentation của total, so unique records, snapshot ID và quyết định:

- Chấp nhận **live total estimate** nếu contract cho phép.
- Yêu cầu snapshot/export khi cần count chính xác.
- Chạy reconciliation/incremental scan nếu có updates xen kẽ.
- Báo **inconsistent/partial** nếu vượt ngưỡng và nghiệp vụ không chấp nhận.

### 19.8. Phân trang nhiều tenants

Một worker xử lý nhiều tenant cần một **job context riêng** cho mỗi tenant: Bearer registration, filters, cursor/checkpoint, limits, quota và sink key. Không dùng một global **currentCursor** hoặc cache trang theo URL-only để đồng bộ tenant A/B.

Nếu tenants dùng chung connection pool, HTTP/2 connection reuse **không trao quyền** chia sẻ bearer/cookie hoặc pagination state. Token và query phải được gắn đúng từng HTTP request, không lưu làm default headers trong một client dùng chung cho mọi tenants.

## 20. Những nhầm lẫn và anti-pattern phổ biến

| Nhầm lẫn | Hậu quả | Cách sửa |
| --- | --- | --- |
| **API trả 100 items tức toàn bộ collection.** | Chỉ xử lý page đầu. | Theo next/hasMore/Link/total đúng contract. |
| **Offset và page là cùng một số.** | Bỏ sót trang hoặc lặp trang. | Biết page base và công thức offset. |
| **offset += requestedLimit luôn đúng.** | Nhảy mất items nếu server cap/filter khác. | Dùng nextOffset hoặc contract cụ thể. |
| **items.size() < limit luôn là trang cuối.** | Dừng sớm khi server cho partial page. | Dùng termination metadata được tài liệu hóa. |
| **items=[] luôn là kết thúc.** | Dừng trước khi next cursor/link hợp lệ. | Phân biệt empty intermediate vs end theo API. |
| **HTTP 404/429/503 nghĩa hết trang.** | Báo completed giả. | Phân loại status/error và retry. |
| **Không ORDER BY nhưng offset vẫn ổn định.** | Rows thay thứ tự giữa requests. | Stable sort, unique tie-breaker. |
| **ORDER BY created_at là duy nhất.** | Ties gây duplicate/skip. | Bổ sung id hoặc unique stable key. |
| **Offset scan không bị ảnh hưởng bởi inserts.** | Window shift làm trùng/thiếu. | Snapshot, keyset/cursor, reconciliation. |
| **Cursor luôn bảo đảm snapshot.** | Records updated/deleted có thể ảnh hưởng scan. | Hỏi consistency level của provider. |
| **Cursor là page index được Base64 hóa.** | Tự sửa token làm sai state/signature. | Coi cursor opaque. |
| **Có nextCursor nhưng hasMore=false vẫn follow.** | Duyệt ngoài contract hoặc loop. | Validate metadata consistency. |
| **Cursor null có nghĩa server error.** | Có thể là kết thúc bình thường. | Dựa trên hasMore/contract. |
| **Không giới hạn số cursors/pages.** | Vòng lặp vô hạn, tốn quota. | Max pages, repeated token detection, deadline. |
| **Link header đầu tiên là next.** | Đi nhầm first/prev/canonical. | Parse rel=next đúng. |
| **Tách Link bằng dấu phẩy thô.** | Cắt URI/query/quoted title sai. | RFC 8288 parser hoặc lexer hợp lệ. |
| **rel=next là HTTP redirect.** | Trông chờ transport auto-follow hoặc mất security check. | Application chủ động follow Link. |
| **Link từ trusted host luôn trusted.** | SSRF hoặc rò Authorization. | Validate từng target trước connect. |
| **Link same-origin chắc chắn cùng tenant.** | Query filter bị đổi, lộ dữ liệu. | Bind query context + server authorization. |
| **Parse Link xong gửi ngay.** | Token có thể tới cross-origin/HTTP downgrade. | Origin/path/egress/credential policy. |
| **TLS hostname hợp lệ chống được DNS rebinding.** | Có thể connect sai network destination. | Actual-connect/egress policy và TLS identity. |
| **Một timeout mỗi page bằng overall deadline.** | Tổng scan có thể dài hàng phút/giờ. | Global watchdog + per-page remaining budget. |
| **GET retry thì aggregation exactly-once.** | Page có thể được đọc/ghi nhiều lần. | Idempotent sink và durable checkpoint. |
| **Retry mọi exception.** | Invalid cursor/Link/403 bị retry vô hạn. | Retry classification, attempts cap. |
| **HTTP/2 cho phép gọi mọi cursor page song song.** | Chưa biết token tiếp theo; sai dependency. | Sequential chain, parallel partitions độc lập. |
| **flatMap với concurrency lớn luôn tăng tốc.** | Quota 429, memory pressure, out-of-order sink. | Backpressure/bulkhead theo quota. |
| **Gom tất cả items vào List rồi lưu.** | OOM khi dữ liệu rất lớn. | Streaming/batch write với bounds. |
| **Mono.cache() tạo HTTP snapshot an toàn.** | Chia sẻ trang/cursor sai user/tenant. | Cache strategy riêng có identity key/TTL. |
| **Cursor được phép log vì đã opaque.** | Token có thể là secret/PII/snapshot capability. | Redact token và Link query. |
| **Checkpoint trước khi ghi page.** | Crash có thể mất dữ liệu vĩnh viễn. | Ghi durable rồi commit checkpoint atomically khi có thể. |
| **Sau crash cứ reset offset 0 và append.** | Duplicate effects, inconsistent live scan. | Idempotent upsert + resume/reconciliation. |
| **Total count lúc đầu không bao giờ đổi.** | Sai end condition trên live data. | Hiểu total estimate/snapshot semantics. |
| **Một HTTP 200 nghĩa JSON page đúng.** | HTML login/error schema vẫn 200. | Content-Type, schema, metadata validation. |
| **Response nhỏ tính theo Content-Length header.** | Body có thể rất lớn/decompressed. | Limit bytes thực và decode bounds. |
| **Không đóng body khi gặp status khác 200.** | Connection pool leak/starvation. | Try-with-resources/releaseBody. |
| **Vary/ETag tự cô lập cache theo user.** | Personalized data leak. | Auth-sensitive cache directives và identity isolation. |
| **Thành công nghĩa đã fetch hết pages, không cần sink checkpoint.** | Data chưa commit có thể mất. | Phân biệt fetched/committed/completed. |
| **Dùng một token/cursor global cho mọi tenants.** | Rò auth/data giữa users. | Per-identity scan context và checkpoints. |

### 20.1. Những dấu hiệu phải dừng scan ngay

Không cố tiếp tục khi:

- Link target bị URL/egress policy chặn.
- Cursor bị lặp, nextOffset không tiến hoặc page count vượt giới hạn.
- Response 200 nhưng schema, items hoặc pagination metadata bắt buộc bị thiếu/mâu thuẫn.
- Trả 401/403 không giải quyết được theo token policy.
- Cursor thuộc tenant/filter/snapshot khác hoặc hết hạn mà không có recovery strategy.
- Record ID/version không hợp lệ đến mức không thể quyết định idempotent sink behavior.
- Overall deadline/attempt/byte/record budgets bị vượt.
- Checkpoint không thể commit an toàn.

Một job dừng vì những lý do này phải ghi status **FAILED hoặc PARTIAL** có phân loại, không lặng lẽ trả List rỗng rồi tạo báo cáo hoàn tất.

### 20.2. Khi có dữ liệu trùng, hỏi câu gì trước?

1. API dùng offset live hay cursor/snapshot?
2. Thứ tự có **unique tie-breaker** không?
3. Dữ liệu có insert/delete/update trong khoảng scan?
4. Cursor/page bị retry hay đọc lại sau crash?
5. Cùng order ID có nhiều **versions** hợp lệ không?
6. Sink có unique key/idempotent upsert không?
7. Có nhiều workers cùng xử lý partition hoặc checkpoint không?

**Duplicate records** và **duplicate side effects** là hai vấn đề khác nhau. Một record được đọc lại có thể bình thường trong at-least-once system, miễn sink idempotent và business metrics không bị cộng trùng.

### 20.3. Khi nghi dữ liệu bị bỏ sót

Đừng chỉ kiểm tra tổng số requests. So sánh stable record IDs/versions với snapshot/export hoặc authoritative provider counts. Kiểm tra query filters/tenant, offset arithmetic, 1-based vs 0-based, redirect/Link context, status 429 bị nuốt, total semantics và checkpoint đã commit trước khi sink ghi xong hay chưa.

Nếu API không có consistency contract mạnh, có thể cần **overlapping incremental windows và reconciliation**, không sửa bằng việc tăng max pages vô hạn.

## 21. Checklist triển khai production và bài tập tự kiểm tra

### 21.1. Checklist trước khi triển khai pagination HTTP client

1. **Xác định pagination strategy chính thức:** offset/page, cursor hay Link; không suy từ tên endpoint.
2. **Xác định page base và limit semantics:** page=0/1, offset là số rows hay index trang, max page size và server caps.
3. **Định nghĩa end condition chính xác:** nextOffset=null, nextCursor=null, hasMore=false, no rel=next hoặc total theo contract.
4. **Không dùng trang rỗng hay trang ngắn như EOF** nếu API không cam kết.
5. **Dùng sort ổn định với unique tie-breaker**, hoặc xác nhận server luôn dùng ordering phù hợp.
6. **Biết consistency level:** live read, keyset, snapshot token, watermark hoặc export.
7. **Không tuyên bố exactly-once** nếu không có idempotent sink, checkpoint atomicity và data consistency thích hợp.
8. **Giữ cursor opaque**, không tự decode/sửa/tăng token.
9. **Bind cursor/checkpoint với tenant, filter, sort, snapshot, API version và authorization context.**
10. **Parse Link theo RFC 8288**, nhận nhiều field lines, quoted strings/commas, rel next và duplicate/ambiguous links.
11. **Không nhầm Link rel=next với HTTP Location redirect**, điều khiển cả hai theo chính sách riêng.
12. **Validate mỗi next URL trước request mới:** scheme, exact origin, port, path, query context và actual egress destination.
13. **Không tự copy Authorization, Cookie, API keys sang host khác** khi Link hoặc redirect đổi origin.
14. **Chặn HTTP downgrade và SSRF** bằng URL policy kết hợp network/egress controls.
15. **Giới hạn số pages, records, bytes, empty pages, Link headers và repeated cursors/URLs.**
16. **Có overall scan deadline và per-phase timeouts**, bao gồm body read và sink.
17. **Có retry budget tổng, per-page max attempts, backoff/jitter và Retry-After policy.**
18. **Phân biệt 401/403/429/503/invalid_cursor/TLS/URL rejection** thay vì nuốt lỗi thành empty page.
19. **Không song song cursor chain phụ thuộc nhau**; chỉ parallelize partitions/pages khi consistency cho phép.
20. **Sử dụng bounded-memory aggregation** hoặc stream/batch writes; tránh tích lũy dataset không giới hạn.
21. **Dùng stable ID/version để dedup/upsert**, không chỉ tin mỗi page là duy nhất.
22. **Commit checkpoint sau durable writes**, transactional khi có thể; có resume/reconcile strategy.
23. **Không cache personalized page/cursor theo URL-only**, dùng Cache-Control, Vary/ETag và identity isolation đúng.
24. **Đo pages fetched/committed, records seen/written, duplicates, latency, retries, rate-limit waits, partial failures.**
25. **Không log raw cursor, Link URL query, Bearer token hoặc personal data** trong logs/traces/metrics.
26. **Test bằng HTTP socket thật** cho query encoding, header Link, redirect behavior, status/body và cleanup.
27. **Test DB consistency** với concurrent inserts/deletes/updates, sort ties và cursor predicates.
28. **Test lỗi giữa job:** 429, 503, cursor expired, JSON malformed, body quá lớn, network reset và cancellation.
29. **Test zero network requests** tới Link target bị origin/egress policy từ chối.
30. **Chuẩn bị runbook** cho incomplete scans, checkpoint recovery, upstream schema changes và export fallback.

### 21.2. Decision tree: chọn chiến lược phân trang

~~~mermaid
flowchart TD
    A["Cần đọc nhiều records qua HTTP?"] --> B{"Mục tiêu?"}
    B -->|"UI jump to page N"| C{"Dataset nhỏ/ổn định hoặc snapshot?"}
    C -->|Có| D["Offset/page có sort ổn định"]
    C -->|Không| E["Live offsets có nguy cơ; cân nhắc cursor UI"]
    B -->|"Long-running sync/export"| F{"Provider hỗ trợ snapshot/change feed?"}
    F -->|Có| G["Snapshot/change feed + cursor/checkpoint"]
    F -->|Không| H{"API có cursor/Link next?"}
    H -->|Có| I["Follow server continuation với validation"]
    H -->|Không| J["Offset incremental windows + reconciliation"]
    I --> K["Bounded sink + idempotent upsert"]
    J --> K
    G --> K
~~~

Không có một lựa chọn tốt nhất cho mọi API. **Offset** phù hợp random access/tập ổn định, **cursor/keyset** phù hợp deep sequential traversal, còn **Link** là cách server mô tả HTTP navigation và có thể bọc cả offset lẫn cursor. Bất kể lựa chọn nào, phải tôn trọng **server contract, consistency và security boundary**.

### 21.3. Bài tập thực hành

**Bài tập A — Offset:** Tạo server giả trả ba pages với nextOffset 0 → 50 → 100 → null. Thêm response có nextOffset không tiến ở trang thứ hai; client phải báo lỗi **non-progress** và không gửi request thứ tư. Gắn max pages và deadline.

**Bài tập B — Cursor:** Mock server trả token **abc+def/==** rồi token khác, cuối cùng hasMore=false. Kiểm tra query encoding qua recorded requests, không đổi plus thành space hay tự decode cursor. Sau đó tạo token lặp để kiểm tra phát hiện vòng lặp.

**Bài tập C — Link:** Trả Link header chứa first, prev, next với title quoted có dấu phẩy. Parser phải chọn đúng rel=next và resolve URI theo current page. Thử Link sang host khác: **không được có network request** tới đích.

**Bài tập D — Concurrency:** Dùng database test có nhiều rows cùng created_at; so sánh offset scan khi insert/delete đồng thời với keyset sort theo **(created_at, id)**. Ghi số duplicate/missing items so với snapshot ban đầu. Lưu ý cursor cũng có thể gặp vấn đề khi sort keys bị sửa.

**Bài tập E — Recovery:** Mock crash ngay sau khi commit page 3 nhưng trước khi ghi checkpoint. Resume sẽ đọc lại page 3. Dùng unique key/idempotent upsert để không tạo side effect trùng; sau đó test checkpoint ghi trước items để thấy nguy cơ mất dữ liệu.

### 21.4. Câu hỏi tự kiểm tra

1. Page=3 và offset=3 khác nhau ra sao? Khi nào page zero-based và one-based?
2. Vì sao ORDER BY created_at đơn độc không đủ cho phân trang ổn định?
3. Với limit=3, insert bản ghi ở đầu giữa hai offset pages tạo duplicate thế nào?
4. Server trả 80 items khi limit=100 nhưng hasMore=true thì client nên làm gì?
5. Cursor opaque có được decode để lấy offset và tự tăng không?
6. Keyset DESC theo **(created_at, id)** dùng predicate so sánh thế nào cho trang kế?
7. Keyset có bảo đảm snapshot khi bản ghi đổi sort key giữa requests không?
8. **nextCursor=null** luôn là lỗi hay có thể là kết thúc? Dựa vào contract nào?
9. **hasMore=true** nhưng nextCursor thiếu phải xử lý thế nào?
10. Khi cursor hết hạn, vì sao không nên lặng lẽ reset trang đầu rồi append?
11. Link header được RFC nào mô tả? rel next khác HTTP Location ra sao?
12. Tại sao không split Link bằng dấu phẩy?
13. Với hai links rel=first và rel=next, có được lấy URI đầu tiên không?
14. URI Link tương đối cần resolve với page URI nào?
15. Link next có hostname giả hoặc đổi port, client phải kiểm tra khi nào?
16. Link cùng origin nhưng đổi tenant query có an toàn không?
17. Vì sao **HttpRequest.timeout** không tự tạo tổng deadline chắc chắn cho hàng trăm pages và body processing?
18. GET page bị 429 có nghĩa đã hết dữ liệu không?
19. Khi nào retry GET page có thể trả kết quả khác vì live data?
20. Vì sao số TCP connections khác số HTTP requests khi dùng HTTP/2?
21. Có thể gọi 10 next cursors đồng thời nếu chưa nhận tokens từ server không?
22. PagesFetched và pagesCommitted khác nhau khi job crash?
23. Tại sao checkpoint trước DB write có thể làm mất records?
24. HashSet order IDs có bảo đảm nhận cập nhật mới nhất khi record xuất hiện hai lần không?
25. Vary: Cookie hoặc ETag có tự bảo vệ cache data theo tenant không?
26. Làm thế nào chứng minh Link target bị từ chối không nhận network request?
27. Khi nào nên dùng export snapshot thay vì live pages?
28. API trả 200 HTML login page, vì sao không được coi là trang rỗng?
29. 10.000 items, limit=100, có thể luôn khẳng định đúng 100 requests không?
30. Checkpoint cursor cần bảo vệ dữ liệu nào, và phải gắn với context gì?

**Kết luận:** **Offset pagination** định vị bằng số học, dễ dùng nhưng có thể tốn kém khi truy cập sâu và dễ trùng/thiếu trên tập live. **Cursor pagination** sử dụng token do server phát, thường phù hợp deep sequential reads và có thể dựa trên keyset seek, nhưng **không tự tạo snapshot** nếu provider không cam kết. **Link header** theo RFC 8288 biểu diễn relation điều hướng, không quy định backend dùng offset hay cursor và **không được tự động tin URL trang kế**. Một Java HTTP client tin cậy phải hiểu đúng hợp đồng, **kiểm tra từng continuation**, bảo vệ token, áp budgets và retry hữu hạn, tổng hợp **bounded-memory**, ghi checkpoint sau durable writes và có reconciliation cho dữ liệu thay đổi.

### Tài liệu tham khảo

- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) — Link field, target/context, relation types và link parameters.
- [RFC 5988 — Web Linking (được RFC 8288 thay thế)](https://www.rfc-editor.org/rfc/rfc5988) — lịch sử Link header.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI references, relative resolution và authority.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — GET, methods, status, Retry-After, redirects và representation metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — Cache-Control, ETag, Vary và shared/private caches.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) — 429 Too Many Requests.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — bảo vệ access token trong HTTP requests.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlist/egress controls cho URLs do nguồn ngoài cung cấp.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP/2, redirects, timeouts và connections.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — status, URI, headers và response body.
- [Java SE 21 — HttpHeaders](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpHeaders.html) — đọc nhiều Link header values.
- [Java SE 21 — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html) — URI.resolve và parsing.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, request factories và ResponseEntity.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP clients, status/response handling và codecs.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — redirects, pooling, TLS, timeouts và HTTP/2.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — Flux/Mono, concat, backpressure, error handling và cancellation.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — JSON parsing và data binding cho Java DTOs/records.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — kiểm thử HTTP pagination/status/headers qua socket.
