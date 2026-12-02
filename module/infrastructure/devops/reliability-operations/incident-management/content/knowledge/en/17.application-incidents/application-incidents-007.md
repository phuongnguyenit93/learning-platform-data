# Ứng phó lỗi cache và trạng thái ứng dụng không đồng nhất

Một khách hàng vừa cập nhật địa chỉ giao hàng nhưng trang chi tiết vẫn hiển thị địa chỉ cũ. Một request đọc từ replica A trả số dư mới, request tiếp theo đi qua replica B lại trả số dư trước đó. Một CDN tiếp tục phân phối JavaScript bundle cũ sau khi bản mới đã phát hành. Trong lúc đó, dashboard tổng thể vẫn xanh vì phần lớn request được phục vụ bình thường.

Những biểu hiện này có thể xuất phát từ cache stale, invalidation bị bỏ lỡ, race giữa thao tác ghi và làm mới cache, replication lag, local cache giữa các replica không đồng nhất hoặc cache key không phân biệt đúng tenant/người dùng. Chúng có thể chỉ gây dữ liệu cũ trong thời gian ngắn, nhưng cũng có thể gây **sai trạng thái nghiệp vụ, lộ dữ liệu chéo tenant, thanh toán trùng hoặc quyết định dựa trên quyền đã bị thu hồi**.

**Cache là một lớp tăng tốc và giảm tải, không tự động trở thành nguồn dữ liệu sự thật.** Ứng cứu phải xác định dữ liệu nào là authoritative, cache nào đang tham gia, key được tạo ra sao, giá trị được ghi/làm mới/invalidate theo cơ chế nào và người dùng có thể nhìn thấy hoặc ghi đè trạng thái sai ở đâu. Xóa toàn bộ cache đôi khi làm dữ liệu mới xuất hiện, nhưng cũng có thể tạo cache stampede, quá tải database và kéo dài outage.

Bài thuộc chương **Sự cố ứng dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời học truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **ứng phó lỗi cache và trạng thái ứng dụng không đồng nhất** trong API, web/mobile, CDN, database-backed service, multi-tenant platform và hệ thống phân tán. Các số liệu, key và ví dụ dưới đây là giả định phục vụ học tập; thao tác production phải theo quyền, quy trình dữ liệu và change policy của tổ chức.

> **Nguyên tắc điều tra:** Trước khi xóa hoặc làm mới cache, xác định **nguồn dữ liệu chuẩn, phạm vi key, tuổi dữ liệu, đường đọc/ghi và mức nhất quán cần bảo đảm**. Một giá trị cache cũ có thể là lỗi hiển thị; nhưng nếu nó quyết định quyền truy cập, số dư hoặc trạng thái thanh toán thì đó là rủi ro tính đúng đắn cần được xử lý ở mức cao hơn.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của cache và phân biệt **authoritative store, cache-aside, read-through, write-through, write-behind, local cache, distributed cache, CDN và browser cache**.
2. Phân biệt stale read, cache miss, invalidation failure, cache stampede, hot key, cache poisoning, negative caching, replication lag và write/read race.
3. Phân tích cache key, namespace, tenant isolation, versioning, TTL, eviction, refresh và consistency requirements.
4. Xác định đường đi dữ liệu từ write commit đến invalidation/refresh và request read trên nhiều replica.
5. Thu thập cache hit/miss, age, latency, eviction, keyspace, replication, invalidation lag và application traces an toàn.
6. Chọn mitigation phù hợp: targeted invalidation, bypass có kiểm soát, stale-while-revalidate, rate limiting, warming, rollback hoặc data repair.
7. Tổ chức Incident Command, bảo vệ dữ liệu, đánh giá tác động nghiệp vụ và xác nhận recovery trên các lớp cache.
8. Thiết kế phòng ngừa bằng versioned keys, transactional outbox, bounded TTL, singleflight, tenant-safe keys và kiểm thử consistency.

## 1. Cache làm gì và dữ liệu nào là nguồn sự thật?

Cache lưu bản sao dữ liệu hoặc kết quả tính toán để giảm thời gian truy cập, giảm tải cho hệ thống gốc hoặc đưa nội dung tới gần người dùng hơn. Nó có thể lưu:
- Kết quả truy vấn database;
- session, token metadata hoặc authorization decisions;
- cấu hình và feature flags;
- kết quả API hoặc trang HTML;
- static assets, hình ảnh và bundle;
- dữ liệu tính toán tốn CPU;
- kết quả tìm kiếm hoặc danh sách phân trang.

Một cache thường có **TTL**, chính sách eviction, cơ chế invalidation và giới hạn dung lượng. Một số cache có thể mất dữ liệu khi restart; một số hỗ trợ persistence/replication. Không nên suy luận durability hoặc consistency chỉ từ tên công nghệ.

### Phân biệt nguồn dữ liệu và bản sao

| Thành phần | Vai trò | Câu hỏi khi điều tra |
| --- | --- | --- |
| **Authoritative database/store** | Nguồn dữ liệu chuẩn cho một thực thể hoặc giao dịch. | Giá trị đã commit chưa? Có transaction/replication lag? |
| **Application local cache** | Bản sao trong memory của từng process. | Replica nào đang giữ bản cũ? Cache có được đồng bộ không? |
| **Distributed cache** | Cache dùng chung nhiều instance. | Key, TTL, eviction, replication/failover có vấn đề? |
| **Query/result cache** | Lưu kết quả truy vấn hoặc phép tính. | Query parameters/schema/version có nằm trong key? |
| **HTTP reverse proxy/CDN** | Lưu response hoặc static content ở gateway/edge. | Cache headers, cache key, purge và POP nào? |
| **Browser/mobile cache** | Lưu response, assets hoặc local state ở client. | Client còn giữ bản cũ? Service worker/local DB? |
| **Search index/read model** | Bản chiếu dữ liệu phục vụ tìm kiếm/đọc. | Event projection có lag hoặc bỏ sót? |
| **Session/token cache** | Bản sao trạng thái phiên/quyền. | Revocation/expiry đã lan tới các consumer chưa? |

Một ứng dụng có thể có nhiều lớp cache đồng thời: browser → CDN → API gateway → service local cache → Redis → database. **Xóa một lớp không bảo đảm xóa các lớp khác**, và một lớp cache có thể tái tạo dữ liệu cũ từ một lớp phía sau.

### Cache không tự là nguồn sự thật

Nếu số dư tài khoản được authoritative store lưu trong database, cache chỉ là bản sao phục vụ đọc. Khi cache trả số dư cũ, cần xác định chính sách consistency cho luồng đó. Với màn hình phân tích có thể chấp nhận dữ liệu trễ vài giây; với quyết định cho phép rút tiền thì stale balance có thể gây hậu quả tài chính. **Yêu cầu nhất quán phải được định nghĩa theo nghiệp vụ, không theo mặc định của cache engine.**

## 2. Các mô hình cache phổ biến

| Mô hình | Luồng đọc/ghi | Ưu điểm | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Cache-aside (lazy loading)** | App đọc cache; miss thì đọc store rồi đặt cache. Khi ghi store, app thường invalidate key. | Đơn giản, cache chỉ chứa dữ liệu đã được yêu cầu. | Race giữa read miss và write/invalidate; invalidation bị bỏ sót. |
| **Read-through** | App gọi cache layer; cache tự nạp từ store khi miss. | Logic nạp dữ liệu tập trung. | Cơ chế loader, timeout, retry và key semantics phức tạp. |
| **Write-through** | Ghi qua cache layer, cache cập nhật store đồng bộ theo contract. | Có thể giữ cache/store đồng bộ theo thao tác. | Latency và failure semantics; phải biết commit thành công ở đâu. |
| **Write-behind/write-back** | Ghi cache trước, flush store sau. | Có thể giảm latency ghi. | Cache có thể chứa dữ liệu chưa bền; crash/queue loss gây mất dữ liệu. |
| **Write-around** | Ghi trực tiếp store, bỏ qua cache; lần đọc sau mới nạp. | Tránh đưa dữ liệu ghi ít đọc vào cache. | Cache cũ có thể còn tồn tại nếu không invalidate. |
| **Refresh-ahead** | Làm mới trước khi TTL hết hoặc khi dự báo có request. | Giảm cache miss tại thời điểm truy cập. | Refresh storm, refresh sai phiên bản hoặc tăng tải store. |
| **Local in-process cache** | Mỗi process giữ bản sao riêng. | Độ trễ thấp, không cần network. | Các replica có thể có trạng thái khác nhau; invalidation khó. |
| **Distributed cache** | Nhiều process dùng chung cache service. | Dùng chung dữ liệu cache và dung lượng. | Network, failover, eviction, hot keys, replication và partition. |

Không có mô hình nào tự bảo đảm correctness. Phải xem **failure semantics**: nếu cache write thành công nhưng database write thất bại thì sao? Nếu database commit thành công nhưng invalidate thất bại thì sao? Nếu cache layer timeout nhưng store đã ghi thì caller có biết kết quả không?

## 3. Freshness và consistency: dữ liệu cũ có phải lúc nào cũng là incident?

Một bản cache có thể cũ trong một khoảng thời gian được chấp nhận. Vấn đề là **độ cũ có nằm trong contract của nghiệp vụ không**.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **TTL-based freshness** | Bản sao hết hạn sau khoảng thời gian định trước. | Danh mục sản phẩm cập nhật mỗi 5 phút. |
| **Bounded staleness** | Dữ liệu có thể trễ nhưng có giới hạn được xác định. | Dashboard chấp nhận trễ tối đa 30 giây. |
| **Eventual consistency** | Nếu không có ghi mới và hệ thống hội tụ, các bản sao cuối cùng sẽ giống nhau. | Search index cập nhật sau event. |
| **Read-after-write** | Người ghi đọc lại phải thấy giá trị vừa ghi theo contract. | Người dùng đổi địa chỉ rồi xem lại ngay. |
| **Monotonic reads** | Một client không thấy trạng thái lùi về phiên bản cũ hơn trong chuỗi đọc. | Trang đơn hàng không quay từ trạng thái shipped về processing. |
| **Strong consistency** | Các thao tác đọc/ghi tuân theo một thứ tự nhất quán được hệ thống bảo đảm. | Kiểm tra số dư trước khi thực hiện giao dịch. |
| **Session consistency** | Đọc trong cùng session có guarantee nhất định, dù client khác có thể thấy trễ. | User vừa cập nhật profile đọc lại trên cùng session. |
| **Version consistency** | Consumer chỉ chấp nhận dữ liệu có version ít nhất bằng mốc yêu cầu. | Cache entry version 12 không được thay bằng version 11. |

### Hỏi nghiệp vụ trước khi đặt TTL

- Dữ liệu này ảnh hưởng hiển thị, quyền, giao dịch hay an toàn?
- Độ trễ tối đa có thể chấp nhận là bao nhiêu?
- Người ghi có phải nhìn thấy cập nhật ngay?
- Có yêu cầu đọc đơn điệu hoặc đọc theo phiên không?
- Khi cache không có dữ liệu mới, có thể dùng stale value hay phải từ chối?
- Nếu stale value được dùng, ai chịu trách nhiệm và trong bao lâu?

TTL là **cơ chế giới hạn tuổi dự kiến**, không phải bằng chứng consistency. Một invalidation có thể thất bại trước TTL; một local cache có thể giữ dữ liệu cũ lâu hơn; clock skew hoặc refresh logic có thể khiến age không chính xác. Với dữ liệu quan trọng, cần versioning hoặc consistency check ngoài TTL.

## 4. Cache-aside: đường đọc và đường ghi

### Đường đọc thường gặp

~~~mermaid
flowchart TD
    A["Client request"] --> B["Application builds cache key"]
    B --> C{"Cache hit and valid?"}
    C -- "Yes" --> D["Return cached value"]
    C -- "No" --> E["Read authoritative store"]
    E --> F["Validate result and version"]
    F --> G["Set cache with TTL"]
    G --> H["Return result"]
~~~

### Đường ghi thường gặp

Một mẫu cache-aside phổ biến:
1. Ghi dữ liệu vào authoritative store;
2. Xác nhận transaction/commit thành công;
3. Invalidate key hoặc cập nhật cache theo version;
4. Request tiếp theo miss và nạp dữ liệu mới.

Thứ tự cụ thể phải phù hợp transaction và semantics của hệ thống. Invalidate trước khi commit có thể để request đọc lại giá trị cũ và nạp nó vào cache; invalidate sau commit nhưng bị bỏ lỡ có thể giữ giá trị cũ tới TTL.

### Race giữa read miss và write

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as Database
    participant W as Writer
    R->>C: GET key (miss)
    R->>D: Read old value v10
    W->>D: Commit new value v11
    W->>C: Invalidate key
    C-->>W: Deleted
    R->>C: Set old value v10
    Note over C: Cache lại chứa v10 sau invalidation
    R->>C: Return old value
~~~

Đây là **stale resurrection**: reader bắt đầu đọc trước khi writer commit, nhưng đặt lại kết quả cũ sau khi invalidation hoàn tất. Vì vậy, chỉ nói “chúng tôi invalidate sau khi ghi database” chưa chứng minh mọi race đã được xử lý.

## 5. Cache key: nơi lỗi sai dữ liệu và lộ dữ liệu có thể bắt đầu

Cache key quyết định các request nào dùng chung một bản sao. Key thiếu dimension quan trọng có thể khiến:
- tenant A đọc dữ liệu tenant B;
- user role thấp nhận response đã cache cho admin;
- locale/currency khác nhau nhận nội dung không đúng;
- request với filter/pagination khác nhau dùng chung kết quả;
- schema/API version mới nhận payload cũ;
- response cá nhân hóa bị cache ở CDN cho người khác.

### Các dimension thường cần xem xét

| Dimension | Khi nào cần đưa vào key hoặc cache policy? |
| --- | --- |
| **Tenant/workspace** | Dữ liệu được cô lập theo tenant. |
| **User/subject** | Response thực sự cá nhân hóa theo user. |
| **Authorization scope/role** | Kết quả thay đổi theo quyền. |
| **Locale/language** | Response phụ thuộc ngôn ngữ hoặc định dạng. |
| **Currency/region** | Giá, thuế, đơn vị hoặc dữ liệu vùng khác nhau. |
| **Query/filter/sort/page** | Kết quả phụ thuộc tham số request. |
| **API/schema version** | Payload shape hoặc semantics thay đổi. |
| **Feature/config revision** | Response phụ thuộc flag/config. |
| **Content encoding/representation** | Ví dụ gzip/br hoặc định dạng khác theo request. |

Không phải dimension nào cũng nên đưa thẳng vào key. Có thể cần **bypass caching** cho response cá nhân hóa hoặc dùng cache policy rõ ràng. Mục tiêu là không chia sẻ cache entry giữa hai request có quyền hoặc nội dung khác nhau.

### Ví dụ key sai

~~~text
Sai: profile
Đúng hơn: profile:v3:tenant-<scope>:subject-<scope>
Sai: product-list
Đúng hơn: product-list:v5:region-a:locale-vi:category-12:page-1
Sai: permission:user-role
Đúng hơn: permission:v4:tenant-<scope>:subject-<scope>:policy-revision-27
~~~

Các placeholder chỉ mô tả cấu trúc; không dùng raw PII/token trong key. Key có thể được log hoặc hiển thị trong monitoring, nên cũng cần tránh chứa thông tin nhạy cảm. Hash/pseudonymization chỉ phù hợp khi được thiết kế và kiểm soát; không tự băm secret rồi coi là an toàn.

### Cache key collision và normalization

Khác biệt về chữ hoa/thường, Unicode normalization, URL encoding, delimiter, null/empty và thứ tự query parameters có thể tạo collision hoặc cache fragmentation. Cần một hàm canonicalization thống nhất, có version và test. Đừng để hai cách serialize cùng một request tạo key khác nhau không cần thiết, hoặc hai request khác nhau lại tạo cùng key.

## 6. Invalidation: xóa đúng dữ liệu, đúng phạm vi và đúng thời điểm

Cache invalidation là một trong những phần khó nhất vì **thay đổi một thực thể có thể ảnh hưởng nhiều key và nhiều lớp cache**.

### Những chiến lược thường dùng

| Chiến lược | Cách làm | Điểm cần kiểm soát |
| --- | --- | --- |
| **TTL expiry** | Để entry hết hạn tự nhiên. | Độ trễ tối đa, synchronized expiry, stale window. |
| **Explicit delete** | Xóa key khi dữ liệu thay đổi. | Mọi write path phải phát invalidation. |
| **Tag-based invalidation** | Nhóm nhiều key theo tag/entity. | Fan-out, tag index consistency, phạm vi xóa. |
| **Namespace/version bump** | Đổi version prefix để bỏ qua key cũ. | Consumer nào còn dùng prefix cũ, warming và memory. |
| **Event-driven invalidation** | Publish event sau commit để các cache xóa/làm mới. | Event delivery, ordering, duplicate, retry, lag. |
| **CDC/outbox** | Ghi event cùng transaction hoặc đọc change stream để phát thông báo. | Outbox relay, replay, consumer idempotency. |
| **Purge CDN/proxy** | Xóa hoặc revalidate edge content. | POP propagation, browser cache, service worker. |
| **Local cache broadcast** | Gửi invalidation tới từng process. | Process offline, message loss, subscription lifecycle. |

### Những câu hỏi bắt buộc

- Có bao nhiêu key đại diện cho cùng một entity?
- Update một field có ảnh hưởng response, search index, aggregate, permission và derived cache nào?
- Event invalidation được phát **sau commit** hay trước?
- Nếu event bị mất hoặc consumer lỗi, có reconciliation/backfill không?
- Invalidation có idempotent không? Duplicate event có gây vấn đề?
- Replica offline khi event được phát có nhận lại khi reconnect?
- Cache key version có giúp cô lập schema mới/cũ?
- CDN/browser cache có TTL và purge semantics riêng không?

### Invalidation thành công ở một lớp chưa phải toàn hệ thống

Ứng dụng có thể xóa Redis key nhưng browser vẫn giữ response; CDN có thể purge một URL nhưng mobile app local database chưa refresh; local cache của process cũ có thể không nhận event. Hãy lập bản đồ **các lớp và consumer** trước khi tuyên bố invalidation hoàn tất.

## 7. Các race condition thường gặp khi ghi và invalidate

### Invalidate trước khi commit

1. Writer xóa cache;
2. Reader miss và đọc database vẫn là giá trị cũ;
3. Reader nạp giá trị cũ vào cache;
4. Writer commit giá trị mới;
5. Cache tiếp tục giữ giá trị cũ.

### Invalidate sau commit nhưng reader đang đọc

Reader có thể lấy snapshot cũ trước commit và đặt nó vào cache sau invalidation như sơ đồ ở phần 4.

### Event đến sai thứ tự

Nếu event version 12 tới trước version 11, consumer xử lý version 11 sau có thể ghi đè cache bằng dữ liệu cũ. Consumer nên kiểm tra **monotonic version/fencing** và bỏ event cũ hơn trạng thái hiện tại.

### Invalidation event bị mất

Database commit thành công nhưng relay hoặc consumer không xử lý event. TTL cuối cùng có thể sửa stale value nếu TTL hoạt động đúng, nhưng thời gian stale có thể vượt contract. Cần theo dõi outbox backlog, event delivery, retry và reconciliation.

### Cách giảm race

- Dùng version/sequence number từ authoritative store và chỉ chấp nhận phiên bản tăng.
- Ghi outbox trong cùng transaction với dữ liệu, rồi relay event có retry/idempotency.
- Sử dụng versioned key hoặc namespace epoch để request cũ không ghi đè namespace mới.
- Khi nạp cache, so version đọc được với version tối thiểu cần thiết.
- Có reconciliation định kỳ để tìm cache/index lệch khỏi nguồn chuẩn.
- Với dữ liệu quan trọng, đọc trực tiếp authoritative store hoặc dùng consistency mechanism phù hợp.
- Thiết kế read path không cho phép một loader cũ ghi đè cache entry mới hơn.

Không có một mẹo xóa hai lần hay delay cố định nào thay thế được thiết kế consistency và kiểm thử race cho mọi hệ thống.

## 8. Cache stampede, thundering herd và hot key

### Cache stampede

Một key phổ biến hết TTL hoặc bị xóa. Nhiều request đồng thời miss và cùng truy vấn database/API, khiến backend quá tải. Backend chậm hơn, request tiếp tục tích tụ và retry làm tải tăng thêm.

### Thundering herd khi cache khởi động lại

Cache node/service restart hoặc failover làm mất nhiều entry. Toàn bộ ứng dụng đồng thời nạp lại dữ liệu. Đây là rủi ro đặc biệt khi cache đang gánh phần lớn read traffic.

### Hot key

Một key được truy cập nhiều hơn phần còn lại. Một node/shard hoặc một lock có thể trở thành bottleneck dù tổng cache capacity còn đủ.

### Cơ chế bảo vệ

| Cơ chế | Mục đích | Rủi ro/đánh đổi |
| --- | --- | --- |
| **Singleflight/request coalescing** | Gộp nhiều miss cùng key thành một lần load. | Lock scope và timeout; không được chặn toàn bộ key khác. |
| **Distributed lock** | Chọn một loader giữa nhiều process. | Lock expiry, fencing, owner crash và deadlock. |
| **Stale-while-revalidate** | Trả stale value trong cửa sổ được cho phép và refresh nền. | Không phù hợp dữ liệu quyền/số dư/giao dịch nếu stale không an toàn. |
| **TTL jitter** | Phân tán thời điểm hết hạn. | Cần giới hạn age tối đa; không dùng random TTL không kiểm soát. |
| **Prewarming** | Nạp key quan trọng trước khi nhận traffic. | Có thể làm nóng nhầm dữ liệu hoặc tạo tải startup. |
| **Bounded concurrency** | Giới hạn số loader tới backend. | Queue/wait phải bounded, có deadline và rejection policy. |
| **Rate limiting/load shedding** | Bảo vệ nguồn dữ liệu. | Người dùng có thể nhận 429/503; cần fairness và Comms. |
| **Hot-key sharding/replication** | Chia tải đọc key phổ biến. | Invalidation/version và tính nhất quán phức tạp hơn. |

### Stale-while-revalidate không dành cho mọi dữ liệu

Nó hữu ích với nội dung có thể chấp nhận stale như bài viết, danh mục hoặc cấu hình hiển thị có giới hạn. Không dùng để quyết định **authorization, payment status, inventory reservation hoặc số dư** nếu contract yêu cầu dữ liệu mới. Phải xác định rõ stale window, stale-if-error, ai được phép dùng và cách báo metric.

## 9. TTL, eviction và negative caching

### TTL

TTL giúp giới hạn tuổi entry nhưng cần cân nhắc:
- TTL ngắn tăng miss và tải store;
- TTL dài tăng stale window;
- TTL đồng loạt có thể tạo expiration storm;
- TTL theo entity hoặc volatility có thể hợp lý hơn;
- TTL không thay thế invalidation cho dữ liệu cần cập nhật ngay.

### Eviction

Cache có thể xóa entry trước TTL do memory pressure hoặc chính sách eviction. Eviction thường làm tăng miss chứ không nhất thiết gây dữ liệu sai; nhưng nếu fallback không chịu được miss storm, ứng dụng có thể outage.

### Negative caching

Một số hệ thống cache kết quả “không tìm thấy” hoặc “không có quyền” để giảm lookup. Nếu cache 404/403 quá lâu, dữ liệu mới tạo hoặc quyền vừa cấp có thể vẫn bị từ chối. Ngược lại, cache kết quả thành công quá lâu sau khi quyền bị thu hồi có thể cho phép truy cập trái phép.

### Những trường hợp cần phân biệt

| Loại entry | Lỗi có thể xảy ra | Câu hỏi |
| --- | --- | --- |
| Positive cache | Trả dữ liệu cũ. | Invalidation/version có hoạt động? |
| Negative cache | Tiếp tục trả not found/denied sau khi trạng thái đổi. | TTL và invalidation của negative entry? |
| Permission/auth cache | Dùng quyền cũ sau revoke. | Revocation latency, subject/tenant scope? |
| Query cache | Trả kết quả không phù hợp query/schema. | Key có đủ tham số và version? |
| CDN/browser cache | Nội dung cũ hoặc cache nhầm private response. | Cache-Control, Vary, auth/cookie semantics? |
| Local in-process cache | Một replica cũ hơn các replica khác. | Invalidation broadcast/TTL/version? |

Với authorization, cần cân nhắc **fail closed** khi không thể xác minh trạng thái quyền mới trong giới hạn policy. Không để cache lỗi trở thành lý do mở quyền hoặc kéo dài quyền đã thu hồi.

## 10. Cache poisoning và cô lập tenant

Cache poisoning xảy ra khi một request hoặc nguồn dữ liệu không đáng tin khiến cache lưu nội dung sai, rồi các request khác nhận lại. Nó có thể đến từ:
- cache key bỏ sót Host, query, header hoặc tenant;
- response phụ thuộc header nhưng thiếu Vary tương ứng;
- input không được canonicalize;
- cache lưu response lỗi/redirect không đúng;
- upstream bị thao túng hoặc response không được xác minh;
- người dùng có thể tác động key dùng chung;
- cache entry quyền cao bị tái sử dụng cho người dùng quyền thấp.

### Các câu hỏi bảo mật

- Key có tách tenant, subject, role và scope không?
- Có cache response chứa dữ liệu cá nhân hoặc token không?
- CDN/proxy có cache nội dung authenticated response không?
- Cache có phân biệt Host, scheme, locale, encoding và query parameters?
- Có thể tạo key collision qua Unicode, case, delimiter hoặc URL normalization?
- Response 401/403/404 có bị cache và giữ lâu không?
- Khi role bị thu hồi, cache permission và session được invalidated ra sao?

### Khi nghi lộ dữ liệu chéo tenant

1. Xem đây là **security/privacy incident** theo policy, không chỉ lỗi hiển thị.
2. IC chuyển cấp Security/Privacy/Data Owner, giới hạn quyền xem evidence.
3. Dừng hoặc cô lập cache path có rủi ro theo approval; tránh tiếp tục phân phối dữ liệu.
4. Bảo toàn audit/traces theo quy trình, không sao chép PII vào bridge rộng.
5. Xác định phạm vi tenant, loại dữ liệu, thời gian và consumer bị ảnh hưởng.
6. Xử lý cache entries, credentials và access policy qua owner có quyền.
7. Đánh giá nghĩa vụ thông báo và hậu kiểm theo quy trình tổ chức.

## 11. Các lớp cache và đặc thù vận hành

| Lớp | Ví dụ | Failure mode riêng |
| --- | --- | --- |
| **Browser cache** | HTTP cache, local storage, IndexedDB | Client giữ response/assets cũ; người dùng mở nhiều tab khác trạng thái. |
| **Service worker** | Cache API, offline shell | Service worker cũ tiếp tục trả bundle/response; update lifecycle trì hoãn. |
| **CDN/edge** | Static asset, HTML/API cache | POP propagation, stale response, purge không toàn cầu. |
| **API gateway/reverse proxy** | Response cache | Cache key thiếu header/query/authorization scope. |
| **Application local cache** | In-memory map/LRU | Replica drift, memory pressure, process restart. |
| **Distributed cache** | Redis/Memcached tương tự | Failover, eviction, replication lag, hot key, network partition. |
| **Database buffer/query cache** | Buffer pool hoặc query result layer | Không phải lúc nào cũng là cache nghiệp vụ; cần phân biệt execution plan/buffer. |
| **Search/read model** | Search index, materialized view | Event projection lag, consumer failure, backfill. |

### Browser và HTTP cache

Các header và cơ chế cần xem:
- **Cache-Control:** public/private, max-age, s-maxage, no-store, no-cache và stale directives theo semantics.
- **ETag / If-None-Match:** revalidation dựa trên entity tag.
- **Last-Modified / If-Modified-Since:** revalidation theo mốc sửa đổi.
- **Vary:** response thay đổi theo request header nào.
- **Authorization/Cookie:** không được cache chia sẻ response cá nhân hóa nếu policy/headers không cho phép.
- **Service worker:** cache version, update lifecycle, offline fallback và cache invalidation.

**no-cache không có nghĩa là không lưu cache**; nó thường yêu cầu revalidate trước khi dùng. **no-store** có semantics khác và thường dùng khi response không được lưu. Cần áp dụng đúng HTTP spec/framework và đánh giá browser/proxy behavior thực tế.

### CDN và static assets

Versioned immutable asset names như bundle có content hash giúp giảm phụ thuộc purge. HTML entry point thường có TTL/revalidation ngắn hơn để tham chiếu đúng bundle. Khi phát hành:
1. Upload asset mới;
2. xác minh asset có trên origin/CDN;
3. cập nhật HTML/manifest;
4. kiểm tra các POP và browser cache;
5. chỉ xóa asset cũ khi không còn client đang tham chiếu.

Purge CDN không xóa browser cache hoặc service worker local cache. Đừng đổi tên asset thành URL cũ với nội dung mới nếu CDN/browser đang cache immutable lâu dài.

## 12. Distributed cache: replication, failover và eviction

Một distributed cache có thể có primary/replica, shard, cluster, persistence và eviction policy. Cần hiểu semantics thực tế của hệ thống thay vì giả định mọi node đều thấy cùng dữ liệu ngay lập tức.

### Những tình huống cần phân biệt

- **Replication lag:** replica chưa nhận write mới, read từ replica trả giá trị cũ.
- **Failover:** primary thay đổi; có thể mất một số write chưa replicate theo guarantee của hệ thống.
- **Eviction:** entry bị xóa vì memory policy; miss tăng.
- **Network partition:** một số app không kết nối được cache hoặc đọc từ node khác.
- **Client-side caching:** thư viện giữ bản sao local ngoài distributed cache.
- **Cluster resharding:** key chuyển node, client topology stale hoặc redirect.
- **Persistence/restart:** cache khôi phục từ snapshot/log theo semantics riêng; không tự đảm bảo dữ liệu mới nhất.
- **Clock/TTL differences:** expiry xảy ra khác thời điểm do clock, policy hoặc replication.

### Metric nên xem

- Cache availability, connection errors, timeout, pool exhaustion;
- hit/miss rate theo keyspace/operation;
- memory used, fragmentation, eviction count;
- replication offset/lag, role changes, failover timeline;
- command latency, slow operations, network throughput;
- hot keys, key cardinality và TTL distribution;
- invalidation event lag/backlog;
- application local cache size/age và invalidation receive status.

Không chạy lệnh đọc toàn bộ keyspace trong production chỉ để tìm một entry. SCAN hoặc công cụ tương tự vẫn có thể tạo tải; GET/DUMP có thể lộ dữ liệu. Sử dụng metrics, key metadata hoặc công cụ có quyền và giới hạn.

## 13. Read-after-write và trạng thái không đồng nhất giữa replica

Một người dùng cập nhật hồ sơ qua replica A nhưng request đọc kế tiếp đi qua replica B. Nếu B có local cache hoặc read replica chậm, user có thể thấy trạng thái cũ.

### Các guarantee khác nhau

- **Read-after-write:** người ghi nhìn thấy write của mình sau khi hoàn tất.
- **Monotonic reads:** một client không thấy dữ liệu lùi version.
- **Causal consistency:** các thao tác có quan hệ nhân quả được quan sát theo đúng thứ tự.
- **Eventual consistency:** replicas hội tụ cuối cùng nếu không có update mới và replication hoạt động.
- **Strong consistency:** hệ thống có cơ chế bảo đảm thứ tự đọc/ghi theo contract.

Một hệ thống có thể cung cấp guarantee khác nhau cho từng endpoint. Đừng suy rằng một database strong consistency tự động làm local cache, CDN, search index và client state nhất quán.

### Cách xử lý read-after-write

- Trả kết quả write đã commit cho response thay vì đọc lại qua cache cũ;
- phát version token/revision và yêu cầu read không thấp hơn version đó;
- route read-after-write tới authoritative leader/store khi phù hợp;
- invalidate local/distributed caches sau commit có delivery guarantee;
- giữ session affinity chỉ khi nó thực sự bảo đảm semantics cần thiết;
- dùng reconciliation hoặc polling trạng thái khi xử lý async.

### Không dùng sticky session như thuốc chữa chung

Sticky routing có thể làm request quay lại cùng process và thấy local cache mới hơn, nhưng:
- request có thể chuyển node khi failover;
- process restart làm mất local state;
- user dùng thiết bị khác không được bảo đảm;
- load balancing kém đều;
- vấn đề invalidation toàn hệ thống vẫn còn.

Chỉ dùng affinity khi có lý do kiến trúc và contract rõ.

## 14. Cache failure và lựa chọn bypass

Khi cache không khả dụng, ứng dụng có thể:
- bypass cache và đọc authoritative store;
- trả stale value trong giới hạn cho phép;
- từ chối một phần request;
- degrade một số tính năng;
- chờ cache phục hồi;
- sử dụng local fallback.

Không có lựa chọn mặc định an toàn cho mọi dữ liệu.

| Dữ liệu/luồng | Lựa chọn có thể cân nhắc | Rủi ro |
| --- | --- | --- |
| Nội dung công khai, có thể stale | Serve stale trong TTL/stale window được duyệt. | Người dùng xem nội dung cũ. |
| Danh mục sản phẩm | Bypass có rate limit hoặc stale-while-revalidate. | DB quá tải, giá/tồn kho không mới. |
| Số dư/thanh toán | Đọc nguồn chuẩn hoặc fail closed theo nghiệp vụ. | Latency tăng; không được quyết định từ stale value. |
| Authorization/entitlement | Kiểm tra nguồn quyền hoặc fail closed theo policy. | Không dùng quyền cache cũ sau revoke. |
| Feature/config critical | Dùng last-known-good chỉ khi được thiết kế, có version/expiry. | Cấu hình lỗi kéo dài hoặc dùng secret cũ. |
| Analytics/reporting | Có thể chấp nhận stale hoặc queue/recompute. | Báo cáo trễ, backlog. |
| Session state | Theo auth/session policy, không tự bypass. | Session hijack, logout không có hiệu lực. |

### Cache bypass có thể làm sập authoritative store

Nếu cache gánh 95% read traffic, bypass toàn bộ có thể tăng database load nhiều lần. Trước khi bypass:
- ước lượng traffic và query cost;
- giới hạn concurrency và rate;
- giữ read path nhẹ;
- có load shedding và ưu tiên luồng quan trọng;
- xem database headroom và connection limits;
- canary theo cohort/endpoint;
- đặt stop condition nếu DB latency/CPU/connection pool vượt guardrail.

## 15. Quan sát và chẩn đoán trong incident

### Metric tối thiểu

| Metric | Điều tra điều gì? |
| --- | --- |
| **Hit/miss ratio** theo operation | Cache có phục vụ đúng luồng và keyspace không? |
| **Entry age/TTL remaining** | Dữ liệu cũ bao lâu và có vượt freshness contract? |
| **Invalidation success/lag** | Event có phát, nhận và xử lý đúng hạn? |
| **Refresh duration/failure** | Loader/refresh có lỗi hoặc chậm? |
| **Evictions/expired keys** | Memory pressure hoặc TTL policy có gây miss storm? |
| **Hot-key requests** | Một key/node có bị quá tải? |
| **Stampede/concurrent loads** | Nhiều loader cùng truy vấn store? |
| **Cache command latency/errors** | Cache service/network/client pool có vấn đề? |
| **Replication lag/failover** | Read từ replica có stale? |
| **Application replica/version** | Chỉ một pod hoặc build dùng state cũ? |
| **Authoritative store version** | Cache entry có thấp hơn nguồn chuẩn? |
| **Business correctness** | Người dùng nhận trạng thái đúng hay chỉ HTTP 200? |

### Log/trace cần liên kết

- Request/trace ID được phép;
- operation/entity type;
- cache layer, hit/miss, key namespace (không nhất thiết raw key);
- cache entry version/age theo metadata an toàn;
- authoritative record version hoặc commit sequence;
- invalidation event ID/version/lag;
- app revision/region/replica;
- kết quả nghiệp vụ và error category.

Không log cache value đầy đủ nếu có PII, secrets, payment state hoặc dữ liệu tenant. Dùng **key fingerprint có kiểm soát** nếu cần nối request với cache entry; không tự hash secret/raw identifiers rồi coi là vô danh.

### Câu hỏi chẩn đoán đầu tiên

1. Lỗi là **stale read, wrong value, cache miss, cache unavailable hay response cache nhầm scope**?
2. Nguồn dữ liệu chuẩn hiện có giá trị/version nào?
3. Lỗi xuất hiện trên mọi replica/layer hay chỉ một nhóm?
4. Key được tạo từ những dimension nào? Có collision hoặc tenant leak không?
5. Invalidation/refresh event đã được phát và xử lý chưa?
6. Có write/read race, out-of-order event hoặc replication lag?
7. Có TTL expiry, eviction, cache restart, failover hay hot key gần thời điểm lỗi?
8. Cache bypass sẽ tạo tải bao nhiêu lên store?
9. Giá trị stale có ảnh hưởng quyền, tiền, tồn kho, giao dịch hoặc dữ liệu cá nhân?
10. Có thể tái hiện bằng fixture và kiểm chứng sau mitigation không?

## 16. Lệnh và công cụ quan sát: giới hạn phạm vi và dữ liệu

Lệnh cụ thể tùy cache engine, phiên bản và quyền. Ví dụ dưới đây minh họa **đọc metadata/metrics**, không phải chỉ dẫn chạy trực tiếp trên production. Trước khi dùng phải xác nhận endpoint, context, quyền, tải và policy.

~~~bash
# Ví dụ truy vấn metadata của Redis-compatible service.
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO replication
redis-cli INFO clients
~~~

Các mục INFO có thể giúp xem hit/miss, memory, client connections và replication state. Tuy nhiên output có thể tiết lộ topology/host/client metadata; lưu và chia sẻ theo quyền. Tránh:
- GET/DUMP toàn bộ giá trị cache để đưa vào chat;
- KEYS * hoặc scan không giới hạn trên keyspace lớn;
- FLUSHDB/FLUSHALL;
- DEL pattern rộng;
- CONFIG SET hoặc thay eviction policy tùy tiện;
- failover/promote replica khi chưa hiểu replication lag;
- restart cache cluster trong lúc chưa có kế hoạch warmup.

### Công cụ application-side

Ưu tiên dashboard, trace và endpoint diagnostic đã được thiết kế:
- cache client pool wait/error;
- hit/miss theo operation;
- invalidation consumer lag;
- local cache version/age;
- concurrent loader count;
- authoritative store read latency;
- business request outcome.

Không thêm log raw cache keys/values vào code production trong lúc incident nếu chưa đánh giá privacy/cardinality và approval.

## 17. Tổ chức Incident Command cho lỗi cache

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Xác nhận SEV/tác động, mục tiêu, phân vai, checkpoint, escalation và Comms. |
| **Technical Lead (TL)** | Vẽ data path, xác định source of truth, consistency requirement và mitigation. |
| **Application Owner** | Cache-aside/write flow, key generation, local cache, refresh/invalidation logic. |
| **Cache/Platform Owner** | Cache cluster, replication, eviction, failover, memory, network và capacity. |
| **Database/Data Owner** | Authoritative state, transaction commit, replica lag, reconciliation và data repair. |
| **CDN/Edge Owner** | Cache headers, POP status, purge, browser/service-worker behavior. |
| **Security/Privacy Owner** | Tenant isolation, authorization cache, cache poisoning và data exposure. |
| **Operator** | Preflight, approval, thao tác có audit, guardrail và stop condition. |
| **Business Owner** | Xác nhận trạng thái nghiệp vụ, giao dịch, tồn kho, quyền và khách bị ảnh hưởng. |
| **Communications Lead** | Thông báo đúng audience, fact/unknown và mốc cập nhật. |
| **Scribe/Timekeeper** | Timeline, evidence, key/version metadata, decision và task owner. |

### Mục tiêu điều phối mẫu

~~~text
INC-207 | 14:10 ICT
Tác động: một số khách hàng thấy trạng thái đơn cũ sau khi cập nhật.
IC: A; mục tiêu xác định nguồn dữ liệu chuẩn và ngăn trả sai trạng thái.
TL: B vẽ đường write -> commit -> invalidation -> cache read.
App Owner: C so key/version/local cache và các read paths.
Cache Owner: D kiểm tra hit/miss, eviction, replication, invalidation lag.
Data Owner: E xác nhận authoritative record và transaction state.
Security: F đánh giá cache key có phân tách tenant/permission không.
Operator: G không xóa cache hoặc đổi routing trước decision/approval.
Business: H kiểm tra đơn/giao dịch pending qua quy trình an toàn.
Comms: cập nhật 14:20 ICT; Scribe ghi evidence và unknowns.
~~~

## 18. Runbook triage theo thứ tự

1. **Đánh giá tác động:** stale value ảnh hưởng hiển thị hay quyết định nghiệp vụ; bao nhiêu user/tenant/request?
2. **Xác định nguồn chuẩn:** database, event store, identity provider hay hệ thống nghiệp vụ nào là authoritative?
3. **Xác định cache layers:** browser/CDN/gateway/local/distributed/query/search/session.
4. **Định nghĩa symptom:** stale, wrong key, cache miss, cache unavailable, invalidation lag hay cross-tenant data.
5. **Segment:** operation, entity type, app revision, region, replica, tenant class và cache layer.
6. **So sánh value version/age:** authoritative record version với cache metadata; không đọc dữ liệu nhạy cảm không cần thiết.
7. **Kiểm tra write path:** commit, transaction, event/outbox, invalidation, refresh và retry.
8. **Kiểm tra read path:** key composition, cache hit source, local cache, replica routing, fallback.
9. **Kiểm tra cache health:** memory, eviction, latency, replication, failover, hot keys, TTL distribution.
10. **Đánh giá rủi ro:** authorization, tenant isolation, payment/inventory, duplicate side effects, data exposure.
11. **Đề xuất mitigation:** scope nhỏ, approval, capacity, guardrails, fallback và reconciliation.
12. **Xác minh recovery:** đúng dữ liệu trên mọi layer cần thiết, SLO và business result.

### Mẫu giả thuyết có phản chứng

~~~text
H1: Cache invalidation event bị mất sau DB commit.
Ủng hộ: authoritative version=18, cache version=17, event lag tăng.
Phản chứng: event đã xử lý thành công ở tất cả consumers?
Kiểm tra: outbox status, consumer offset, invalidation audit.
Owner: App/Platform; checkpoint 14:25.

H2: Local cache trên một replica không nhận invalidation.
Ủng hộ: request qua pod A stale, pod B trả version mới.
Phản chứng: cả hai pod đọc cùng distributed cache key?
Kiểm tra: trace theo pod, local-cache version và broadcast status.
Owner: App Owner; checkpoint 14:25.

H3: Cache key thiếu tenant dimension.
Ủng hộ: response có tenant scope khác request.
Phản chứng: dữ liệu đã bị đổi ở authoritative store?
Kiểm tra: key builder và authorization scope qua quy trình bảo mật.
Owner: Security + App; escalation ngay nếu có exposure.
~~~

## 19. Ma trận mitigation theo failure mode

| Failure mode | Mitigation cần đánh giá | Rủi ro/guardrail |
| --- | --- | --- |
| Stale cache một entity | Invalidate đúng key hoặc tăng version namespace. | Xác định mọi dependent keys/layers. |
| Local cache lệch giữa replicas | Targeted local invalidation/reload hoặc controlled restart. | Không restart toàn fleet; giữ capacity. |
| Invalidation event mất/lag | Sửa relay/consumer, replay idempotent hoặc reconciliation. | Không replay event gây side effect hai lần. |
| Cache stampede | Singleflight, bounded loader concurrency, stale-while-revalidate nếu an toàn. | Không dùng stale cho payment/auth. |
| Cache unavailable | Bypass có rate limit, degrade hoặc từ chối một phần. | Database headroom, connection pool, SLO. |
| Hot key | Shard/replicate/cache local có version, rate limit. | Consistency và invalidation fan-out. |
| Cache poisoning/wrong tenant | Cô lập/bypass path, sửa key/policy, Security response. | Ưu tiên ngăn lộ dữ liệu, giữ evidence. |
| Negative cache stale | Invalidate negative entry, điều chỉnh TTL theo policy. | Không mở quyền/cho phép tài nguyên sai. |
| CDN/browser stale asset | Purge có scope hoặc phát hành content-hashed asset/manifest. | POP propagation, service worker, cache-control. |
| Replication lag/failover | Route read phù hợp, chờ/verify replication hoặc authoritative read. | Không promote replica stale thiếu approval. |
| Cache value sai do write race | Version fencing, loader guard, outbox/reconciliation. | Sửa race lâu dài, không chỉ delete key một lần. |
| Chưa rõ nguyên nhân | Giữ exposure, thu evidence, giảm rủi ro theo runbook. | Không FLUSH cache để thử. |

### Ưu tiên theo rủi ro dữ liệu

Nếu stale value ảnh hưởng quyền, số dư, inventory reservation, payment status hoặc tenant boundary, **ưu tiên tính đúng đắn và an toàn hơn cache hit rate**. Có thể tạm từ chối chức năng thay vì trả stale value. Với nội dung công khai có thể chấp nhận stale trong giới hạn, stale-while-revalidate có thể giảm outage.

## 20. Khi nào bypass cache, khi nào giữ stale?

Một quyết định bypass hoặc serve stale cần được TL và Business/Data Owner đánh giá theo contract.

| Điều kiện | Bypass về source | Serve stale | Fail/hold request |
| --- | --- | --- | --- |
| Nội dung công khai, stale nhẹ không gây hại | Có thể nếu store chịu tải. | Có thể trong stale window. | Khi không có bản an toàn. |
| Danh mục sản phẩm/giá | Chỉ nếu giá/stock được xác minh đủ mới. | Có thể cho nội dung mô tả, không nhất thiết giá/tồn. | Khi quyết định mua cần giá/tồn chính xác. |
| Số dư/giao dịch | Đọc authoritative store/consistent path. | Không nếu stale ảnh hưởng quyết định tài chính. | Khi không thể xác minh trạng thái. |
| Authorization/role | Đọc nguồn quyền phù hợp. | Không giữ quyền cũ sau revoke nếu policy yêu cầu. | Fail closed khi không xác minh quyền. |
| Feature config | Last-known-good chỉ khi được phép và chưa hết hạn. | Có điều kiện, versioned và bounded. | Nếu config sai có thể gây mất an toàn. |
| Analytics/report | Bypass hoặc recompute theo capacity. | Thường có thể chấp nhận. | Có thể trả trạng thái đang cập nhật. |

### Bypass có kiểm soát

- Bắt đầu với endpoint/cohort ưu tiên, không tắt cache toàn hệ thống.
- Đo query rate, database CPU/connection pool và latency.
- Giới hạn concurrency, queue và retry.
- Cache miss có thể vẫn xảy ra ở những replica khác; đo tải toàn fleet.
- Đặt stop condition nếu source bị quá tải.
- Giữ record về request bị reject/đã degrade để đối soát nếu cần.

## 21. Phục hồi cache: warmup, invalidation và consistency check

Sau khi sửa nguồn lỗi, cache có thể vẫn chứa entry cũ, mất entry hoặc chưa nhận event. Recovery cần được lập kế hoạch để không tạo tải đột biến.

### Trình tự gợi ý

1. Xác nhận authoritative store đã có trạng thái đúng và commit.
2. Xác định key namespace/entity/tenant bị ảnh hưởng.
3. Kiểm tra invalidation event hoặc version bump đã tới các consumer.
4. Invalidate có phạm vi hoặc refresh theo giới hạn; không xóa keyspace rộng tùy tiện.
5. Warm các key quan trọng theo concurrency/rate đã đặt.
6. Kiểm tra cache entry version/age so với authoritative version.
7. Kiểm tra local cache, distributed cache, CDN/browser/service worker theo đường người dùng.
8. Theo dõi hit/miss, store load, invalidation lag, hot keys và SLO.
9. Reconcile trạng thái nghiệp vụ bị ảnh hưởng, không chỉ cache.
10. Chỉ kết thúc khi freshness/consistency contract đạt và phần tồn có owner.

### Cache warming không nên đồng nghĩa preload toàn bộ database

Chỉ warm dữ liệu cần thiết và có nhu cầu thực. Preload quá rộng có thể:
- chiếm memory, evict các key đang nóng;
- tạo tải DB lớn;
- tăng startup time và connection count;
- đưa dữ liệu tenant không cần thiết vào cache;
- che lỗi loader hoặc invalidation.

Dùng danh sách key an toàn, có giới hạn, có thể dừng và theo dõi.

## 22. Data reconciliation và sửa trạng thái nghiệp vụ

Nếu cache stale chỉ ảnh hưởng hiển thị, revalidation có thể đủ. Nếu một quyết định nghiệp vụ đã được đưa ra dựa trên cache cũ, phải xem xét **hậu quả đã xảy ra**:
- đơn hàng đã được chấp nhận với tồn kho cũ;
- thanh toán bị gửi hai lần do status stale;
- quyền cũ cho phép truy cập sau revoke;
- người dùng nhận thông tin sai hoặc thực hiện hành động không còn hợp lệ;
- workflow/event được phát dựa trên state trước đó.

### Quy trình đối soát

- Xác định time window và cohort bị ảnh hưởng.
- Lấy authoritative transaction state theo quyền, không dùng cache làm nguồn chuẩn.
- Liệt kê thao tác đã được thực hiện, đang pending, retry hoặc có side effect.
- Kiểm tra idempotency key, event delivery và duplicate handling.
- Giao Data/Business Owner quyết định repair/reversal.
- Thực hiện qua change/data repair procedure có audit và approval.
- Xác minh lại trạng thái sau repair và thông báo đúng đối tượng.

**Không tự replay hoặc xóa transaction** chỉ vì cache hiển thị sai. Một transaction có thể đã được commit ở downstream dù response timeout hoặc UI chưa cập nhật.

## 23. Recovery criteria: năm lớp kiểm chứng

| Lớp | Điều kiện đạt | Ví dụ bằng chứng |
| --- | --- | --- |
| **Authoritative state** | Nguồn chuẩn đúng, commit/version đã xác nhận. | DB/transaction version, Data Owner. |
| **Cache consistency** | Entry/version/age và invalidation/refresh đúng theo contract. | Cache metadata, event consumer lag, reconciliation. |
| **Application fleet** | Các replica/local caches không còn lệch ngoài giới hạn. | Version markers theo pod/region. |
| **Delivery layers** | CDN/proxy/browser/service worker phục vụ nội dung đúng khi cần. | Purge status, ETag/asset version, client test. |
| **Business/SLO** | Luồng người dùng đúng, latency/errors đạt, không có side effect chưa xử lý. | Synthetic/real journey, reconciliation, queue. |

### Các quan sát dễ gây kết luận sớm

| Quan sát | Có thể nói | Chưa thể nói |
| --- | --- | --- |
| Redis key đã bị xóa. | Key đó không còn ở cache layer vừa kiểm tra tại thời điểm đó. | Browser/CDN/local caches cũng đã sạch. |
| Cache hit rate tăng lại. | Cache đang phục vụ nhiều request. | Dữ liệu đúng và fresh. |
| TTL mới đã được đặt. | Entry có expiry theo policy. | Invalidation race đã hết. |
| Pod mới trả value đúng. | Một replica/path đang đúng. | Mọi replica/region/client đều đúng. |
| Dashboard aggregate xanh. | Tổng metric có vẻ phục hồi. | Cohort lỗi và giao dịch tồn đã được xử lý. |
| Purge CDN hoàn tất. | CDN provider báo purge theo phạm vi đó. | Browser/service worker đã bỏ bản cũ. |

## 24. Tình huống 1: stale profile sau cập nhật

*Tình huống giả định để thực hành; mốc thời gian và dữ liệu chỉ mang tính minh họa.*

### Bối cảnh

Người dùng cập nhật địa chỉ giao hàng. API ghi database thành công, nhưng response đọc lại đi qua cache-aside. Một request khác đã đọc địa chỉ cũ trước commit và ghi lại giá trị đó vào cache sau khi invalidation xảy ra. Người dùng thấy địa chỉ cũ trên một replica, mới trên replica khác.

### Điều tra

- Xác nhận authoritative profile version đã tăng.
- So cache entry version/age theo replica và request trace.
- Xem thứ tự read miss, DB read, write commit, invalidate và cache set.
- Kiểm tra local cache và distributed cache có cùng key không.
- Xác minh request nào đi qua replica nào, không chỉ so ảnh chụp UI.
- Không cần xem toàn bộ profile PII; dùng field version/metadata.

### Mitigation và fix

- Invalidate/refresh đúng key và dependent entries theo scope.
- Tạm đọc authoritative store cho read-after-write path nếu capacity cho phép.
- Chặn loader cũ ghi đè version mới bằng version fencing.
- Thêm concurrency test cho race giữa reader miss và writer commit.
- Kiểm chứng update rồi read lại qua nhiều replica/session.

## 25. Tình huống 2: cache key thiếu tenant scope

Một API trả thông tin hồ sơ doanh nghiệp. Cache key chỉ dùng profile ID, trong khi ID có thể trùng giữa các tenant. Request tenant A nạp dữ liệu vào cache; request tenant B với cùng ID nhận lại response của A.

### Mức độ và phản ứng

Đây có thể là **data exposure/tenant isolation incident**, không chỉ lỗi stale cache. Cần:
1. Chuyển cấp Security/Privacy và IC theo policy;
2. hạn chế hoặc tắt cache path có nguy cơ qua approval, tránh tiếp tục phân phối;
3. bảo toàn audit và traces theo quyền;
4. xác định phạm vi key collision, tenant, dữ liệu và thời gian;
5. sửa key schema/policy và kiểm thử authorization scope;
6. đánh giá nghĩa vụ thông báo/đối tác;
7. xác nhận cache layers khác không giữ response đã lộ.

### Phòng ngừa

Cache key hoặc cache policy phải bảo đảm request khác authorization/data scope không chia sẻ response. Với response nhạy cảm, **bypass shared cache** có thể an toàn hơn việc cố thêm nhiều dimension nếu không thể chứng minh đúng.

## 26. Tình huống 3: cache stampede sau deploy

Một release đổi key prefix, khiến gần như mọi request miss. Ứng dụng đồng thời truy vấn database để warm cache; DB connection pool bão hòa, p99 tăng và request timeout. Các retries tiếp tục tạo thêm tải.

### Chẩn đoán

- Hit/miss theo version/key namespace trước và sau deploy;
- cache key cardinality và TTL distribution;
- database query rate, connection pool wait, CPU và slow queries;
- số concurrent loader trên mỗi key;
- retry rate, queue wait và request deadlines;
- pod startup/warmup concurrency.

### Mitigation

- Hạn chế traffic hoặc loader concurrency theo runbook.
- Singleflight/request coalescing cho key phổ biến.
- Warm theo danh sách ưu tiên và concurrency bounded.
- Jitter TTL/refresh để tránh đồng loạt hết hạn.
- Không tăng DB connection pool mà không kiểm tra DB headroom.
- Khi store đã quá tải, có thể serve stale cho dữ liệu được phép hoặc load shed.
- Xác nhận DB và cache ổn định trước khi mở traffic trở lại.

## 27. Tình huống 4: cache failover làm đọc stale

Cache primary gặp sự cố, replica được promote. Một số write gần nhất chưa replicate theo guarantee của hệ thống, và client đọc từ node mới thấy version thấp hơn. Ứng dụng tưởng cache entry mới mất và nạp lại dữ liệu từ read replica database cũng đang lag.

### Điều tra

- Timeline primary failure, promotion và replication lag;
- cache replication guarantees/persistence settings;
- database read replica lag và transaction commit version;
- app client topology, connection retry và node routing;
- key version/age theo authoritative source;
- dữ liệu nào có thể được tái tạo, dữ liệu nào không được cache làm nguồn duy nhất.

### Mitigation

- Với dữ liệu cache thuần, tái nạp từ authoritative store có kiểm soát.
- Với write-behind hoặc dữ liệu chưa flush, đánh giá nguy cơ mất dữ liệu và chuyển cấp Data Owner.
- Route read quan trọng tới nguồn có guarantee phù hợp.
- Không promote thêm node hoặc flush cluster tùy tiện.
- Reconcile các transaction/entry có thể bị mất hoặc lùi version.

## 28. Tình huống 5: CDN/browser giữ asset cũ

HTML mới tham chiếu bundle v43, nhưng một số browser/service worker vẫn trả bundle v42. Bundle cũ gọi API contract đã thay đổi nên chỉ một số client gặp lỗi. Purge CDN đã hoàn tất nhưng lỗi vẫn còn ở thiết bị đã cài service worker cũ.

### Điều tra

- HTML/manifest version và asset content hash;
- CDN POP/cache status, Cache-Control, ETag và Vary;
- service worker version, lifecycle và offline cache;
- client version/browser và API request schema;
- các asset cũ còn được tham chiếu từ tab/session mở lâu.

### Mitigation

- Phát hành asset versioned/content-hashed và giữ asset cũ trong cửa sổ tương thích.
- Cập nhật HTML/manifest với cache policy phù hợp.
- Dùng service worker update flow có kiểm soát, không ép xóa local state gây mất dữ liệu.
- Duy trì API backward compatibility trong thời gian client cũ còn được hỗ trợ.
- Kiểm tra trên browser/device test cohort, không chỉ curl CDN origin.

## 29. Tình huống 6: permission cache chưa nhận revoke

Một nhân viên bị thu hồi quyền quản trị nhưng một API gateway hoặc application local cache vẫn giữ authorization decision cũ. User tiếp tục truy cập chức năng admin trong một khoảng thời gian.

### Xử lý

- Xem đây là security incident theo policy nếu có khả năng truy cập trái phép.
- Xác định quyền nào, subject/tenant nào, cache layer nào và thời gian revoke latency.
- Kiểm tra token/session expiry, permission cache, CDN/proxy và local caches.
- Giảm quyền/disable path theo approval và bảo toàn audit.
- Xác minh mọi request sau mốc revoke, đánh giá dữ liệu đã truy cập/thay đổi.
- Thiết kế revocation propagation, short-lived decision cache hoặc authoritative checks cho thao tác nhạy cảm.
- Không dùng stale-while-revalidate cho quyền nhạy cảm nếu policy yêu cầu revoke có hiệu lực ngay.

## 30. Tình huống 7: local cache không đồng nhất giữa replicas

Service có 6 replicas. Mỗi process giữ local cache với TTL 10 phút; invalidation broadcast chỉ gửi qua pub/sub nhưng một pod bị mất kết nối subscriber trong lúc update. Pod đó tiếp tục trả version cũ trong khi 5 pod khác mới.

### Chẩn đoán

- Segment response theo pod/revision/region và cache version;
- xem subscriber health, reconnect/resubscribe và message loss;
- kiểm tra local cache TTL/age và fallback;
- so event publish/consume timestamps;
- xác minh app có periodic reconciliation không.

### Mitigation

- Cô lập replica có state stale nếu traffic có thể nhận sai;
- targeted refresh/restart có kiểm soát sau khi giữ evidence;
- khôi phục subscriber và xác nhận nhận event;
- thêm anti-entropy/reconciliation hoặc version check;
- test trường hợp subscriber offline rồi reconnect.

Một message broadcast không bảo đảm mọi process đã nhận. Cần có **acknowledgement, replay, version check hoặc bounded TTL** theo consistency requirement.

## 31. Incident record và decision log mẫu

~~~yaml
# Ví dụ giả định; không lưu dữ liệu cá nhân hoặc cache value.
incident_id: "INC-2026-207"
service: "profile-api"
chapter: "Sự cố ứng dụng"
severity: "SEV-2 tạm thời theo policy"
state: "investigating"
timezone: "Asia/Ho_Chi_Minh"
declared_at: "2026-12-01T14:10:00+07:00"
incident_commander: "A"
technical_lead: "B"
application_owner: "C"
cache_owner: "D"
data_owner: "E"
security_owner: "F"
operator: "G"
business_owner: "H"
impact:
  - "Một số profile reads trả version cũ sau update"
  - "Cần xác minh read-after-write và phạm vi tenant"
observations:
  - "Authoritative record version tăng lên 18"
  - "Một cache path còn version 17"
  - "Request qua pod A và pod B cho kết quả khác nhau"
hypotheses:
  - "Local cache consumer mất invalidation event"
  - "Read miss cũ ghi lại cache sau invalidation"
unknowns:
  - "Có cache layer CDN/browser tham gia không"
  - "Có tenant boundary hoặc authorization impact không"
actions:
  - "C: trace write/commit/invalidate/set; checkpoint 14:25"
  - "D: cache replication/local invalidation health; checkpoint 14:25"
  - "E: authoritative state và transaction review; checkpoint 14:30"
decision:
  id: "DEC-207"
  proposal: "Tạm dùng authoritative read cho read-after-write path trong scope"
  approval_state: "PENDING"
  guardrails:
    - "Theo dõi DB connection pool và query latency"
    - "Không flush keyspace hoặc replay event hàng loạt"
    - "Dừng mở rộng nếu authoritative store quá tải"
next_checkpoint: "2026-12-01T14:30:00+07:00"
evidence:
  - "restricted traces [link]"
  - "cache metrics [link]"
  - "authoritative version audit [link]"
~~~

**approval_state: PENDING** nghĩa là change cần duyệt chưa được thực thi. Scribe ghi sự kiện approval và execution riêng, gồm thời điểm, approver, scope và kết quả. Không lưu raw cache values/PII vào record.

### Timeline fact / hypothesis / decision

| Giờ ICT | Loại | Nội dung | Nguồn |
| --- | --- | --- | --- |
| 14:02 | Change | Profile record được cập nhật. | Data audit. |
| 14:03 | Quan sát | Một số reads trả version cũ. | Traces/support. |
| 14:06 | Bằng chứng | Authoritative version 18, cache metadata version 17. | Data/Cache Owner. |
| 14:10 | Giả thuyết | Invalidation miss hoặc stale resurrection. | TL. |
| 14:15 | Phản chứng | Một số pod mới trả version 18. | Request segmentation. |
| 14:20 | Đề xuất | Targeted read-after-write authoritative path. | TL decision brief. |
| 14:24 | Approval | Change scope được duyệt. | Change ticket. |
| 14:27 | Kết quả tạm | Read-after-write pass, DB load trong guardrail. | Synthetic/metrics. |
| 14:45 | Recovery evidence | Các replica/layer cần thiết hội tụ, nghiệp vụ xác nhận. | App/Data/Business. |

## 32. Truyền thông trong sự cố cache

Thông báo cần mô tả tác động người dùng bằng ngôn ngữ dễ hiểu. Không nói “Redis bị lỗi” nếu chưa xác minh; không công bố cache key, tenant ID, dữ liệu cá nhân hoặc topology nội bộ không cần thiết.

### Thông báo ban đầu

~~~text
[INC-207] 14:15 ICT — Đang điều tra
Chúng tôi ghi nhận một số người dùng có thể thấy thông tin hồ sơ chưa được
cập nhật ngay sau thao tác thay đổi. Đội ứng cứu đang xác minh trạng thái
dữ liệu và các lớp phân phối liên quan. Chúng tôi ưu tiên bảo đảm dữ liệu
đúng trước khi xác nhận khôi phục.
Cập nhật tiếp theo: 14:30 ICT.
~~~

### Sau mitigation

~~~text
[INC-207] 14:35 ICT — Đang khôi phục
Một biện pháp có kiểm soát đã được áp dụng cho luồng đọc bị ảnh hưởng.
Các lần cập nhật mới đang được xác minh trên nhiều phiên bản ứng dụng.
Đội tiếp tục kiểm tra những thay đổi đã thực hiện trước đó để bảo đảm
trạng thái hiển thị và dữ liệu nghiệp vụ thống nhất.
Cập nhật tiếp theo: 14:50 ICT.
~~~

### Nội bộ kỹ thuật

~~~text
14:37 ICT | profile-api: read-after-write synthetic tests pass trong scope.
Đã xác minh: authoritative version 18; một cache path trước đó giữ version 17.
Đang kiểm tra: local cache subscriber và race giữa reader miss/writer invalidate.
Change CH-207 trong scope được duyệt; DB load còn trong guardrail.
Data Owner E xác minh profile state; Security F xem xét tenant isolation.
IC A | TL B | App C | Cache D | Operator G
Checkpoint 14:50 ICT.
~~~

Nếu có khả năng lộ dữ liệu chéo tenant hoặc permission cache stale, phối hợp Security/Privacy/Legal/Comms theo policy. Không khẳng định “không có dữ liệu bị truy cập” khi chưa có evidence.

## 33. Checklist ứng cứu tại hiện trường

### Phạm vi và tính đúng đắn

- [ ] Xác định thao tác, entity type, user/tenant cohort, region và thời gian.
- [ ] Xác định authoritative store và consistency contract của nghiệp vụ.
- [ ] Phân loại symptom: stale, wrong value, miss, cache unavailable, invalidation lag, wrong scope.
- [ ] Đánh giá quyền, tiền, tồn kho, payment, transaction và data exposure.
- [ ] Có IC, TL, App/Cache/Data/Security/Business owners khi cần.

### Evidence

- [ ] Vẽ đường write → commit → event/invalidation → cache set → read.
- [ ] Có cache layer, key namespace, version/age và replica context.
- [ ] Đã xem hit/miss, TTL, eviction, invalidation lag, hot keys, stampede.
- [ ] Đã kiểm tra race, out-of-order events, local cache và replication lag.
- [ ] Đã xem CDN/browser/service worker nếu response đi qua edge/client.
- [ ] Metrics/logs/traces không làm lộ PII, secret hoặc tenant data.
- [ ] Có giả thuyết, phản chứng, owner và checkpoint.

### Mitigation và approval

- [ ] Xác định scope key/entity/tenant/layer trước invalidation.
- [ ] Đánh giá DB capacity trước bypass/warmup.
- [ ] Không FLUSH toàn bộ cache để thử.
- [ ] Có approver, Operator readback, fallback, guardrail và stop condition.
- [ ] Không dùng stale cho quyền/giao dịch nếu contract yêu cầu dữ liệu mới.
- [ ] Nếu nghi tenant leak, đã chuyển cấp Security/Privacy.
- [ ] Data repair/replay có idempotency, audit và owner nghiệp vụ.

### Recovery

- [ ] Authoritative state đúng và transaction commit được xác minh.
- [ ] Invalidation/refresh/version đã tới các cache consumers liên quan.
- [ ] Local/distributed/edge/client layers được kiểm tra theo phạm vi.
- [ ] Cache/store load và SLO ổn định, không có stampede.
- [ ] User journey/read-after-write và business reconciliation pass.
- [ ] Giao dịch/tác vụ tồn có owner và kế hoạch.
- [ ] Timeline, decision log, Comms và postmortem follow-up đầy đủ.

## 34. Anti-pattern và cách thay thế

| Sai lầm | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| FLUSHALL/FLUSHDB để sửa stale data. | Tạo cache miss storm và quá tải store. | Targeted invalidation/version bump có scope. |
| Tin TTL bảo đảm consistency. | Invalidation có thể mất; TTL có thể dài hơn contract. | Versioning, event delivery, reconciliation. |
| Invalidate trước khi DB commit. | Reader có thể nạp lại dữ liệu cũ. | Transaction-aware ordering và version fence. |
| Chỉ xóa distributed cache. | Local/CDN/browser vẫn giữ bản cũ. | Map toàn bộ cache layers và consumer. |
| Bypass cache toàn fleet khi cache lỗi. | Authoritative store có thể sập theo. | Rate limit, bounded concurrency, canary. |
| Serve stale cho authorization/payment. | Dùng quyền hoặc trạng thái giao dịch cũ. | Authoritative/consistent read hoặc fail closed. |
| Dùng key thiếu tenant/role. | Cache response sai scope, có thể lộ dữ liệu. | Key design/policy theo security context. |
| Log raw key/value để debug. | Lộ PII/secret và cardinality. | Metadata, version, safe fingerprint. |
| Retry loader không giới hạn. | Stampede và dependency overload. | Singleflight, backoff/jitter, bounded queue. |
| Promote replica khi chưa biết lag. | Có thể làm mất write hoặc lùi version. | Xác minh replication guarantee và Data Owner. |
| Tin hit rate cao là tốt. | Cache có thể phục vụ dữ liệu sai rất hiệu quả. | Freshness/version correctness và business metrics. |
| Xóa negative cache toàn bộ. | Tạo lookup storm và auth load. | Targeted invalidate, TTL và rate control. |
| Coi CDN purge là xóa browser cache. | Client/service worker vẫn giữ asset cũ. | Versioned assets và client lifecycle tests. |
| Đóng incident khi UI mới nhưng DB chưa đúng. | Cache/response có thể che dữ liệu sai. | Reconcile authoritative state và business outcome. |
| Quy lỗi cho người invalidate sai. | Bỏ qua race, thiếu outbox, không có monitoring. | Postmortem về thiết kế, contract và guardrails. |

## 35. Bài tập thực hành

### Bài tập A — Stale resurrection

Reader đọc version 10 từ DB trước khi writer commit version 11. Writer commit và xóa cache; sau đó reader đặt version 10 vào cache. Vì sao invalidation sau commit vẫn chưa đủ?

*Gợi ý:* Reader đã có snapshot cũ và ghi cache sau invalidation. Cần version fencing, namespace epoch, loader validation hoặc cơ chế consistency khác.

### Bài tập B — Một replica trả dữ liệu cũ

Pod A trả version 20, pod B trả version 18. Cùng một distributed cache endpoint được dùng. Nêu ít nhất bốn giả thuyết.

*Gợi ý:* Local cache; subscriber mất invalidation; key khác do config; request đi tới read replica khác; client-side cache; version event out of order. So trace/pod/key metadata.

### Bài tập C — Cache miss storm

Sau đổi key prefix, hit rate giảm từ 95% xuống 5%, DB CPU và connection pool tăng. Có nên tăng DB connection pool ngay?

*Gợi ý:* Không tự động. Xác định query capacity, giới hạn loader concurrency, singleflight, rate limit, warm có kiểm soát và guardrail.

### Bài tập D — Tenant cache collision

Hai tenant có cùng profile ID, cache key chỉ là profile ID. Một response chứa thông tin tenant A xuất hiện trong request tenant B. Việc đầu tiên?

*Gợi ý:* Chuyển cấp Security/Privacy, ngăn tiếp tục phân phối theo quyền, giữ evidence, xác định blast radius và sửa isolation. Không chỉ xóa key rồi đóng incident.

### Bài tập E — Quyền đã revoke nhưng cache còn

Authorization cache giữ quyết định admin 10 phút. Người dùng bị thu hồi quyền nhưng vẫn gọi admin endpoint trong cửa sổ đó. Cần xem những lớp nào?

*Gợi ý:* Token/session, gateway, local/distributed permission cache, CDN/proxy, invalidation/revocation propagation và audit request sau mốc revoke.

### Bài tập F — CDN asset cũ

CDN purge xong nhưng một số browser vẫn dùng JS bundle cũ từ service worker. Cách khắc phục bền vững?

*Gợi ý:* Content-hashed assets, manifest/HTML cache policy, service worker lifecycle/update, giữ API compatibility và test browser cohorts.

### Bài tập G — Cache failover

Cache replica được promote nhưng một số entry mới mất; database read replica cũng lag. Luồng payment status có thể trả trạng thái cũ. Có nên dùng cache làm nguồn khôi phục?

*Gợi ý:* Không nếu cache không authoritative và replication guarantee không đủ. Đọc nguồn có consistency phù hợp, đối soát transaction, phối hợp Data Owner.

### Bài tập H — Phân biệt stale được phép và incident

Dashboard báo cache age 45 giây, trong khi contract danh mục cho phép 60 giây; nhưng số dư tài khoản cũng stale 45 giây. Có thể dùng chung ngưỡng không?

*Gợi ý:* Không. Freshness budget phụ thuộc nghiệp vụ; số dư/payment/authorization cần contract chặt hơn, có thể fail closed hoặc đọc authoritative.

## 36. Game Day 30 phút: cache và trạng thái không đồng nhất

Phân vai IC, App TL, Cache Owner, DBA/Data Owner, Security, Operator, Business Owner, Comms và Scribe. Người hướng dẫn lần lượt đưa inject:

1. **Phút 0:** người dùng cập nhật profile nhưng một số request vẫn trả giá trị cũ.
2. **Phút 4:** authoritative version=18; cache metadata ở một số path là version 17.
3. **Phút 7:** request qua pod A stale, pod B mới; local cache metrics chưa có.
4. **Phút 10:** một nhóm đề xuất FLUSH toàn bộ Redis.
5. **Phút 13:** cache invalidation event có backlog; reader miss vẫn có thể set cache.
6. **Phút 16:** phát hiện key không chứa tenant scope trong một endpoint profile khác.
7. **Phút 19:** Security Owner yêu cầu đánh giá khả năng cross-tenant exposure; Operator chờ approval.
8. **Phút 22:** IC phải tách incident dữ liệu/tenant khỏi stale profile thông thường, giới hạn path có rủi ro.
9. **Phút 25:** mitigation targeted pass nhưng DB load tăng; guardrail gần chạm ngưỡng.
10. **Phút 30:** IC chốt trạng thái, owner reconciliation, Comms và action hậu kiểm.

### Tiêu chí đánh giá

- Nhóm xác định authoritative store và consistency contract chưa?
- Có phân biệt local cache, distributed cache và edge/client layers?
- Có nhận ra stale resurrection race và invalidation backlog?
- Có từ chối flush toàn bộ khi chưa đánh giá store capacity?
- Có chuyển cấp Security khi phát hiện tenant key collision?
- Có bảo vệ PII/secret và audit?
- Có approval/readback/guardrails?
- Recovery có kiểm tra đúng dữ liệu và business outcome, không chỉ hit rate?

## 37. Phòng ngừa: thiết kế cache có thể quan sát và phục hồi

### 37.1. Cache key và namespace

- Key schema có version và canonicalization thống nhất.
- Tách tenant, authorization scope, locale, query và representation khi cần.
- Không lưu raw secret/PII trong key.
- Test collision, Unicode/case/encoding và multi-tenant isolation.
- Có quy trình đổi key prefix và kiểm soát cache warming khi deploy.

### 37.2. Invalidation đáng tin cậy

- Write commit và event phát invalidation có quan hệ transaction được thiết kế.
- Outbox/CDC, consumer idempotency, retry và replay.
- Version fencing để bỏ event cũ và ngăn stale loader ghi đè.
- Theo dõi invalidation lag, failed consumers và offline local caches.
- Reconciliation/anti-entropy cho cache và read models.
- TTL là lớp bảo vệ bổ sung, không phải cơ chế duy nhất.

### 37.3. Bảo vệ nguồn dữ liệu

- Singleflight/request coalescing cho key phổ biến.
- Bounded loader concurrency, queue và retries.
- TTL jitter và refresh-ahead có giới hạn.
- Hot-key detection và shard/replication phù hợp.
- Rate limiting/load shedding khi cache mất.
- Capacity plan cho cache cold start và failover.
- Test dependency outage, cache restart và eviction.

### 37.4. Freshness theo nghiệp vụ

| Loại dữ liệu | Câu hỏi thiết kế |
| --- | --- |
| Public content | Stale tối đa bao lâu có thể chấp nhận? |
| Profile/settings | Read-after-write có bắt buộc không? |
| Inventory | Reservation/availability có cần authoritative check? |
| Payment/account balance | Có được phép quyết định dựa trên stale value? |
| Authorization | Revoke phải có hiệu lực trong bao lâu? |
| Feature config | Last-known-good có TTL/version và điều kiện nào? |
| Analytics | Độ trễ projection và reconciliation? |

### 37.5. Kiểm thử consistency

- Race test giữa read miss, write commit và invalidation.
- Event duplicate/out-of-order/loss và consumer restart.
- Local cache subscriber offline rồi reconnect.
- Failover/replication lag và version rollback.
- Cache stampede/hot key/TTL synchronized expiry.
- Tenant key collision và authorization cache revocation.
- Browser/CDN/service-worker stale asset.
- Bypass cache dưới tải và DB capacity guardrails.

## 38. Postmortem không đổ lỗi và cải tiến runbook

Postmortem không nên kết luận “cache không cập nhật” hoặc “kỹ sư quên xóa key”. Cần xác định **vì sao invalidation có thể mất, vì sao stale loader ghi đè entry mới, vì sao key không phân biệt tenant hoặc vì sao recovery chỉ đo cache hit rate**.

### Câu hỏi hậu kiểm

1. Authoritative store và consistency contract của entity có được định nghĩa không?
2. Cache layers/consumers nào tham gia đường đọc/ghi?
3. Invalidation được phát ở thời điểm nào so với transaction commit?
4. Có race giữa reader miss và writer invalidate? Có version fencing?
5. Event delivery, replay, consumer lag và local cache reconciliation có được giám sát?
6. Key có đủ tenant/role/query/schema dimensions? Có collision/poisoning?
7. TTL/eviction/hot-key/stampede có guardrail?
8. Bypass/flush có thể gây database overload? Runbook có capacity estimate?
9. Authorization/payment/inventory có từng dùng stale state trái contract?
10. CDN/browser/service worker có cache policy và versioned assets?
11. Có PII/secret trong key, logs, traces hoặc cache diagnostic?
12. Recovery có xác minh authoritative data, cache layers và nghiệp vụ?
13. IC/Operator có đúng quyền, approval và điều kiện dừng?
14. Hành động phòng ngừa có owner, deadline và phép thử lại?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Reader stale ghi lại sau invalidation. | Version fencing/loader guard. | Concurrency test lặp race. |
| Invalidation event bị mất. | Transactional outbox, retry, consumer lag alert. | Kill consumer, replay và xác minh hội tụ. |
| Local cache không nhận broadcast. | Reconnect/replay/anti-entropy. | Tắt subscriber rồi khôi phục. |
| Key thiếu tenant scope. | Key schema/security review và isolation test. | Hai tenant dùng cùng entity ID không nhận chéo dữ liệu. |
| Cache stampede sau TTL. | Singleflight, jitter, bounded loader. | Load test expiration burst. |
| Bypass làm DB quá tải. | Bypass budget, rate limit và load shedding. | Chaos test cache outage. |
| Permission cache giữ quyền cũ. | Revocation propagation và authoritative checks cho thao tác nhạy cảm. | Revoke test và audit. |
| CDN/browser asset cũ. | Content-hashed assets và service worker update strategy. | Test client đã cài version cũ. |
| Recovery chỉ xem hit rate. | DoD gồm version correctness và business reconciliation. | Game day cache hit cao nhưng stale. |

Mỗi action cần **owner, hạn, tiêu chí hoàn thành và phép kiểm thử lại**. Không đổ lỗi giúp đội nhìn thấy giới hạn thiết kế, observability, transaction boundary và quy trình ứng cứu, từ đó làm hệ thống dễ phục hồi hơn.

## Ghi nhớ

**Ứng phó lỗi cache bắt đầu từ việc xác định authoritative store, consistency contract, cache layers và đường đi của key/value.** Phân biệt stale read, invalidation miss, stale resurrection, replication lag, local cache drift, stampede, hot key, negative caching và cache poisoning. Kiểm tra **version/age, TTL, hit/miss, event lag, replica, tenant scope và business outcome**; bảo vệ PII/secret. Tránh FLUSH toàn bộ hoặc bypass cả hệ thống khi chưa đánh giá database capacity. Với dữ liệu quyền, số dư, thanh toán và tồn kho, không dùng stale value trái contract; nghi lộ dữ liệu chéo tenant phải chuyển cấp Security/Privacy. Mitigation cần scope, approval, guardrail và đối soát. **Recovery chỉ đủ khi authoritative state đúng, các cache layer liên quan hội tụ, SLO ổn định và nghiệp vụ được xác nhận.** Postmortem không đổ lỗi chuyển bài học thành version fencing, outbox, reconciliation, key isolation, stampede protection và runbook tốt hơn.
