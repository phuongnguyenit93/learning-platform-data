# Chọn dữ liệu được phép cũ trong từng luồng nghiệp vụ

> **Module:** DATA_CACHING · **Chương:** Thiết kế nghiệp vụ
>
> Cache giảm độ trễ và tải lên database/API nguồn bằng cách phục vụ một bản sao đã lưu. Nhưng câu hỏi quan trọng nhất không phải “TTL bao nhiêu giây?” mà là **ở bước nghiệp vụ này, dữ liệu nào được phép cũ, cũ đến mức nào và điều gì phải xảy ra nếu không thể kiểm chứng độ mới?** Cùng một trường `price` hay `inventory` có thể được phép hơi cũ khi hiển thị danh mục nhưng **không được dùng như sự thật cuối cùng** khi chốt tiền hoặc giữ hàng. Vì thế chính sách cache phải bắt đầu từ **luồng nghiệp vụ và bất biến (invariant)**, rồi mới được chuyển thành key, TTL, eviction, invalidation, Caffeine, Redis, Spring Cache và HTTP caching.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại **từng dữ liệu/từng bước** trong một luồng thành dữ liệu tham khảo, dữ liệu cần giới hạn độ cũ, dữ liệu cần read-your-writes và dữ liệu bắt buộc kiểm chứng tại nguồn có thẩm quyền.
2. Viết **freshness contract** có thể kiểm thử: phạm vi dữ liệu, khoảng cũ tối đa, yêu cầu revision, xử lý khi nguồn/cache lỗi, đối tượng chịu ảnh hưởng và điểm đo.
3. Phân biệt **tuổi entry**, **tuổi snapshot**, **thời gian từ commit đến quan sát**, **replication/event lag** và hiểu tại sao chỉ đặt TTL không đủ bảo đảm một giới hạn cũ tuyệt đối.
4. Nhận diện stale value, stale membership, stale ordering, stale permission và lỗi read-your-writes trong nhiều bước nghiệp vụ.
5. Chọn cách đọc **cache-aside**, **stale-while-revalidate**, **read-through**, **bypass cache**, **version/min-revision**, **conditional write** hay **fail closed** theo rủi ro thực.
6. Phân tách cache Caffeine L1, Redis L2, Spring Cache, DB replica và HTTP/CDN: một tầng mới không chứng minh các tầng khác đã mới.
7. Thiết kế cache key, TTL, event invalidation, retry và source fallback theo quyền, tenant, transaction và tải nguồn.
8. Viết ví dụ Java/Spring và kế hoạch kiểm thử/metrics chứng minh **độ đúng nghiệp vụ**, không chỉ hit ratio.

**Câu hỏi xuyên suốt:** “Nếu bản cache này chậm hơn một thay đổi vừa được commit, kết quả chỉ là giao diện chưa kịp cập nhật hay có thể tạo quyết định sai, thất thoát tiền, lộ dữ liệu hoặc phá vỡ tính duy nhất?”

## 2. “Dữ liệu được phép cũ” không phải “được phép sai vô hạn”

Một bản cache là ảnh chụp của một trạng thái được biết tại một thời điểm. Nó có thể:

- **Đúng theo một snapshot cũ:** mô tả sản phẩm revision 17 đã được commit, nhưng nguồn hiện là revision 18.
- **Không còn đúng về tập kết quả:** sản phẩm vừa hết bán vẫn xuất hiện trong danh sách `availableProducts`.
- **Không còn đúng về quyền:** người dùng vừa bị thu hồi quyền nhưng entry `canApprove=true` còn trong cache.
- **Không nhất quán giữa các nguồn:** giá từ catalog revision 18, khuyến mãi từ revision 16 và phí vận chuyển từ cấu hình khác.
- **Không đủ tính hiện hành để ra quyết định:** tồn kho hiển thị 3 nhưng chỉ còn 1 khi tạo đơn.

### 2.1. Cùng một dữ liệu, hai quyết định khác nhau

| Luồng | Giá trị đang dùng | Chấp nhận bản cũ? | Cách bảo vệ bất biến |
| --- | --- | --- | --- |
| Trang duyệt sản phẩm | Giá tham khảo để người dùng xem | Có thể trong ngân sách độ mới công bố | Hiển thị đúng ngữ cảnh, không cam kết giá thanh toán |
| Xác nhận đơn | Giá cuối phải thu | **Không dựa vào giá cache tùy ý** | Pricing/quote có thẩm quyền, kiểm tra hạn/phiên bản và commit giao dịch |
| Kết quả tìm kiếm | “Còn hàng” để ưu tiên xếp hạng | Có thể hơi cũ nếu UI cho phép | Khi đặt hàng phải xác minh/giữ tồn kho ở nguồn |
| Đặt giữ hàng | Số lượng còn có thể bán | Không được ra lệnh chỉ từ cache | Conditional update/transaction hoặc reservation service |
| Dashboard doanh thu | Tổng quan để theo dõi | Có thể chậm vài phút nếu gắn rõ “cập nhật lúc...” | Không lấy dashboard làm sổ cái thanh toán |
| Duyệt thanh toán | Số dư/hạn mức tại thời điểm ghi | Không dựa vào cache thiếu transactional guarantee | Kiểm tra và ghi ở hệ thống có thẩm quyền |

Ví dụ những ngân sách “10 giây”, “1 phút”, “5 phút” trong bài chỉ là **giả định để luyện thiết kế**, không phải SLO khuyến nghị chung. Giá trị thật phải được chủ nghiệp vụ chấp thuận dựa trên rủi ro, quy định và chi phí vận hành.

### 2.2. Bản cũ còn hợp lệ cho hiển thị không có nghĩa hợp lệ cho hành động

Một trang có thể hiển thị “khoảng 12 sản phẩm”, hoặc “còn ít hàng” từ cache. Nút **Mua ngay** không được suy rằng quantity vẫn chính xác. Tại điểm commit, workflow cần kiểm chứng tại nguồn và xử lý trường hợp dữ liệu thay đổi giữa **xem** và **mua**.

## 3. Phân loại dữ liệu theo mức độ hậu quả

Đừng phân loại toàn bộ endpoint “có thể cache” hay “không cache” trước khi phân tách các trường và quyết định mà endpoint hỗ trợ.

| Lớp dữ liệu | Ví dụ | Mức cũ thường có thể chấp nhận | Chính sách khởi đầu |
| --- | --- | --- | --- |
| **Tham khảo/khám phá** | Mô tả công khai, hình ảnh, bài viết, gợi ý | Theo ngân sách giao diện, có thể từ giây đến phút | Cache với TTL/validator/invalidation; chấp nhận stale có kiểm soát |
| **Quan sát thống kê** | Analytics, chỉ số tổng hợp, leaderboard | Theo cửa sổ số liệu công bố | Snapshot `asOf`, hiển thị độ trễ, tránh ra quyết định transaction từ dashboard |
| **Dữ liệu phiên làm việc** | Các thay đổi người dùng vừa lưu | Thường cần **read-your-writes** | Min revision/version token hoặc bypass cache ngay sau write |
| **Quyết định có rủi ro** | Quote, giá cuối, hạn mức, số lượng có thể đặt | Phải đáp ứng tính hiện hành được định nghĩa tại điểm quyết định | Đọc/ghi ở nguồn, xác minh quote/version và conditional operation |
| **Quyền truy cập/bảo mật** | Role, khóa tài khoản, consent, policy revocation | Không cho phép stale positive authorization nếu làm lộ quyền đã thu hồi | Authoritative check hoặc fail closed, cơ chế revoke chặt |
| **Trạng thái phối hợp/duy nhất** | Lock, idempotency, reservation, quota | Cần protocol có tính nguyên tử và chống replay | Transaction/conditional write/fencing; không dùng cache best-effort làm nguồn duy nhất |

**Điểm tinh tế:** Một kết quả quyền **deny** cũ có thể khiến người vừa được cấp quyền chưa truy cập được; đó là vấn đề availability/UX. Một kết quả **allow** cũ sau khi bị thu hồi có thể là lỗi bảo mật. Hai hướng sai không nhất thiết có cùng mức nghiêm trọng.

### 3.1. “Rủi ro thấp” vẫn cần giới hạn rõ

Nếu danh mục cho phép stale 60 giây, hãy nêu **60 giây tính từ đâu**: từ lúc snapshot nguồn được tạo, lúc cache được fill, hay từ lúc external commit? Các cách đo khác nhau có thể cho kết quả rất khác khi có replica lag và batch refresh. Không viết “TTL 60s => dữ liệu chỉ cũ tối đa 60s” mà chưa chứng minh đường nạp luôn đọc nguồn đủ mới.

## 4. Cần định nghĩa ít nhất bốn loại độ mới

### 4.1. Tuổi cache entry

`cacheEntryAge = now - cachedAt`. Đây là khoảng từ khi một value được lưu vào L1/L2. Nếu loader vừa đọc replica đang chậm 30 giây và cache put xong 1 giây trước, entry age chỉ 1 giây nhưng dữ liệu có thể đã chậm **31 giây hoặc hơn** so với DB primary.

### 4.2. Tuổi snapshot được quan sát

`snapshotAge = now - sourceSnapshotAsOf`, khi `sourceSnapshotAsOf` là mốc đáng tin phản ánh snapshot của **toàn bộ nội dung** value. Nếu bảng tổng hợp có nhiều dependency chưa được cập nhật cùng lúc, một trường `product.updatedAt` không nhất thiết đại diện cho snapshot toàn query.

### 4.3. Độ trễ từ commit đến quan sát

`commitToVisible = firstCompliantReadTime - commitTime` cho một sự kiện ở nguồn và một phạm vi reader đã định. Cần kiểm tra từng pod/tenant/query vì Redis L2 đã invalidate nhưng Caffeine L1 hoặc browser vẫn fresh có thể tiếp tục phục vụ bản cũ.

### 4.4. Độ trễ nhân bản và sự kiện

`replicaLag`, `CDC/outboxLag`, `invalidatedAt` và `HTTP max-age` có thể cộng/trùng nhau trên đường dữ liệu. Một TTL nhỏ ở Redis không đảm bảo loader đến từ replica đã cập nhật; một event đến Redis không có nghĩa các L1 hay CDN đã thay đổi.

~~~mermaid
flowchart LR
    W["DB COMMIT rev42"] --> R["Replica bắt kịp"]
    W --> E["Outbox/CDC event"]
    E --> L2["Redis L2 đổi/xóa key"]
    L2 --> L1["Caffeine L1 các pod"]
    L1 --> H["HTTP/CDN/browser refresh"]
    R --> M["Cache miss loader đọc nguồn"]
    M --> L2
~~~

**Kết luận kỹ thuật:** TTL, snapshot age và commit-to-visible là **những phép đo khác nhau**. Chọn SLA bằng ngôn ngữ nghiệp vụ trước, sau đó chỉ rõ công thức, điểm đo và giả định về đồng hồ/transaction của từng tầng.

## 5. Viết freshness contract theo từng bước nghiệp vụ

Một freshness contract đủ tốt để lập trình/kiểm thử phải trả lời:

1. **Ai đọc?** Người dùng công khai, chủ đơn hàng, admin, hệ thống chống gian lận hay batch analytics?
2. **Đọc để làm gì?** Hiển thị tham khảo, quyết định cho phép, đề xuất, hay ghi thay đổi không thể đảo ngược?
3. **Đơn vị dữ liệu nào?** Một field, một entity, danh sách có thứ tự, số đếm, projection nhiều bảng hay snapshot đa service?
4. **Cũ theo tiêu chí nào?** Giới hạn tuổi snapshot, giới hạn commit-to-visible, minimum revision, nhất quán trong một phiên hay transaction hiện hành?
5. **Nếu không đạt?** Đọc nguồn đủ mạnh, không lưu cache result, cho phép degraded response có nhãn hay từ chối thao tác?
6. **Ràng buộc bảo mật?** Quyền/tenant/currency/visibility có buộc kiểm tra lại ở mọi cache hit không?
7. **Cách chứng minh?** Metric, cảnh báo, test race, fault injection và acceptance criteria nào?

### 5.1. Mẫu contract có thể review

| Trường | Ví dụ cho danh sách catalog |
| --- | --- |
| `Workflow` | Người dùng duyệt danh mục công khai |
| `DataScope` | Product title + thumbnail + trạng thái “ước lượng” theo locale/tenant |
| `SourceOfTruth` | Catalog DB primary hoặc snapshot publish có revision |
| `StalenessModel` | Bounded eventual: sau commit, mọi pod phải thấy dataset revision mới trong ngân sách giả định 30 giây |
| `OnCacheMiss` | Nạp snapshot từ nguồn phù hợp, có coalescing và bulkhead |
| `OnCacheUnavailable` | Có thể đọc nguồn với concurrency budget; không biến lỗi thành NotFound |
| `OnSourceUnavailable` | Chỉ phục vụ bản cũ nếu nằm trong policy stale-if-error riêng; nếu không trả degraded/503 |
| `AfterWrite` | Client vừa sửa sản phẩm yêu cầu ít nhất revision đã commit |
| `Observability` | Stale violation rate, commit-to-visible theo pod, DB QPS, p99, cache hit/miss |
| `Owner` | Product/catalog owner phê duyệt, SRE xác nhận năng lực nguồn |

Một bảng dành riêng cho bước **đặt hàng** sẽ khác: giá cuối và tồn kho cần quote/reservation/conditional transaction; cache dùng cho gợi ý UI, không cho phép tự xác nhận đơn dựa trên bản stale.

### 5.2. Đừng gán một “stale allowance” cho cả HTTP response nếu các field có rủi ro khác nhau

~~~json
{
  "productId": 982,
  "title": "Bàn làm việc",
  "displayPrice": 899000,
  "availableLabel": "Còn hàng",
  "canPurchaseNow": true
}
~~~

Ba trường đầu có thể là gợi ý hiển thị với freshness contract được công bố. `canPurchaseNow` nếu được hiểu là **bảo đảm chấp nhận đơn** thì không thể dựa vào cùng cache TTL. Có thể thiết kế response theo hướng:

~~~json
{
  "productId": 982,
  "display": {
    "title": "Bàn làm việc",
    "indicativePrice": 899000,
    "availabilityHint": "Còn hàng",
    "catalogRevision": 41
  },
  "checkout": {
    "requiresFreshQuote": true,
    "requiresInventoryReservation": true
  }
}
~~~

Đây là **thiết kế API minh họa**, không phải schema chuẩn. Mục tiêu là tách “gợi ý có thể cũ” khỏi “lệnh chấp nhận giao dịch” để cả code lẫn client không hiểu nhầm mức đảm bảo.

### 5.3. Mẫu “policy as data”

Có thể duy trì một bảng review hoặc cấu hình typed cho từng workflow:

~~~yaml
workflow: catalog.browse
dataScope: product-cards
freshness:
  model: bounded-eventual
  maxCommitToVisible: 30s  # giả định học tập, phải đo và duyệt
fallback:
  cacheUnavailable: bounded-source-read
  sourceUnavailable: degraded-with-label
invariants:
  - never-use-display-inventory-to-confirm-order
  - validate-authorization-before-serving-cache
owner: catalog-team
~~~

Đừng đưa nguyên YAML vào code và coi comment là bảo đảm kỹ thuật. Các điều khoản cần được hiện thực bằng deadline, revision, metric, integration test và runbook. Policy cũng phải có **người chịu trách nhiệm**, điều kiện đổi và phương án rollback.

## 6. Từ các bước luồng nghiệp vụ đến điểm quyết định có thẩm quyền

### 6.1. Luồng mua hàng

~~~mermaid
flowchart TD
    B["Duyệt catalog"] --> S["Xem product detail"]
    S --> C["Tạo giỏ hàng"]
    C --> Q["Yêu cầu quote có thời hạn/version"]
    Q --> V{"Quote còn hợp lệ?"}
    V -->|Không| Q2["Tính giá lại, yêu cầu xác nhận"]
    V -->|Có| R["Giữ tồn kho atomically"]
    R --> X{"Giữ được hàng?"}
    X -->|Không| Y["Thông báo hết hàng / phương án thay thế"]
    X -->|Có| P["Xử lý thanh toán theo nguồn có thẩm quyền"]
    P --> O["Commit đơn / idempotent result"]
    B -. "Cache title, image, price gợi ý" .-> S
    S -. "Cached availability chỉ là hint" .-> C
~~~

**Ranh giới:** Product description, ảnh, đề xuất, điểm đánh giá có thể cache. Giá giao dịch có thể được giữ bằng **quote đã ký/versioned/expiry** và được xác minh; tồn kho phải dùng reservation/conditional decrement ở source. Không suy “Redis có `stock=5`” nghĩa hệ thống chắc chắn có thể bán 5 chiếc.

### 6.2. Luồng quản trị quyền

~~~text
Admin thu hồi quyền user U tại T0.
Admin API COMMIT policy revision 62.

User U gửi action approve tại T1.
  - Nếu chỉ dựa vào Caffeine "canApprove=true" rev61:
    hành động có thể được chấp nhận sai.
  - Nếu policy contract yêu cầu revoke có hiệu lực tại commit:
    kiểm tra ở authority/revision fence/fail closed.
~~~

Đọc thông tin mô tả role trên trang profile có thể chấp nhận cache nhỏ; **ủy quyền hành động** phải đạt chính sách security cụ thể. Một deny cũ sau khi grant có thể khiến UX không tốt, nhưng một allow cũ sau revoke có thể làm lộ dữ liệu/tác động trái phép.

### 6.3. Luồng báo cáo

Dashboard “Doanh thu hôm nay” có thể lấy snapshot `asOf=10:00` và hiển thị lúc `10:04` nếu chủ nghiệp vụ chấp nhận độ trễ. Tác vụ chốt sổ hoặc đối soát khoản tiền **không được** dùng số liệu dashboard như ledger. Nếu dashboard trễ, cần **nhãn thời gian/snapshot generation** và dấu hiệu “đang xử lý”; không cần che mọi số liệu khi warehouse đồng bộ chậm nếu người xem hiểu tính tham khảo.

### 6.4. Luồng hỗ trợ khách hàng

Thông tin trạng thái giao vận có thể trễ vài phút trên timeline, nhưng **quyết định hoàn tiền** cần kiểm tra state máy trạng thái đơn, điều kiện chính sách và idempotent claim tại source. Nếu agent nhìn bản cũ, giao diện nên cho biết `lastUpdatedAt`; action mutation vẫn xác minh revision/expected state mới nhất.

### 6.5. Hành động được đọc lại phải có semantics riêng

Sau khi người dùng lưu địa chỉ, một GET kế tiếp trả địa chỉ cũ trong vài giây có thể vi phạm **read-your-writes** dù contract toàn hệ thống cho phép eventual consistency. Để bảo vệ phiên vừa ghi: gửi minimum revision trong session/response, bypass stale L1, hoặc đảm bảo route đọc nguồn có phiên bản ít nhất bằng transaction đã commit. Không giảm quy tắc về “TTL 10s là đủ cho mọi user”.

## 7. Ba kiểu bảo đảm thường cần trong cùng sản phẩm

| Bảo đảm | Cách hiểu | Phương án triển khai | Giới hạn |
| --- | --- | --- | --- |
| **Eventual consistency có giới hạn** | Sau khi commit, bản mới được thấy trong một ngân sách được đo | TTL/hard age + invalidation event/CDC + bounded lag | Định nghĩa phải gồm mọi L1/L2/HTTP và replica |
| **Read-your-writes** | Caller vừa ghi phải đọc ít nhất revision mình đã commit | Revision token, routing primary, cache bypass/version check | Không nhất thiết làm mọi caller khác thấy ngay |
| **Read monotonicity** | Trong một session, reader không bị quay lại revision cũ sau khi đã thấy revision mới | Ghi nhớ highest observed version và từ chối cached value thấp hơn | Cần revision có ordering rõ cho scope tương ứng |
| **Authoritative decision** | Quyết định nhất định phải đúng với transaction/source protocol tại thời điểm ghi | Conditional update, reservation, unique constraint, optimistic locking | Cache đơn thuần không tạo được bảo đảm transaction |

Các thuật ngữ này không thay thế nhau. “Mọi pod hội tụ sau tối đa 30 giây” là một **SLO vận hành**, không tự đồng nghĩa với linearizability. “Sau khi tôi cập nhật, tôi thấy bản mới” là tính phiên, không bảo đảm danh sách người khác đang xem cũng đã mới.

### 7.1. Minimum revision phải có miền so sánh đúng

Một `revision=54` của tenant 42 không tự so sánh được với `revision=54` của tenant 84; một thứ tự version từ pricing service không tự áp cho inventory service. Nếu cần xác minh một aggregate nhiều nguồn, phải định nghĩa generation/version vector hoặc một snapshot publication protocol rõ ràng, không so số nguyên từ các hệ thống độc lập.

### 7.2. Giới hạn từ phía client

API trả `updatedAt` hoặc `revision` có ích cho client để nhận biết bản vừa xem. Nhưng timestamp từ đồng hồ nhiều máy có thể lệch; version có ý nghĩa giao dịch thường đáng tin hơn nếu nguồn quản lý. Client không thể tự ép Redis/replica trả dữ liệu revision cao chỉ bằng việc truyền số; server phải **kiểm tra và thực hiện fallback** khi cache không đạt yêu cầu.

## 8. Chọn chiến lược cache theo luồng, không theo framework

### 8.1. Fresh hit, stale hit và authoritative read

~~~text
Request tới CatalogReader
    |
    +-- Validate identity/tenant/permission ở boundary
    |
    +-- Kiểm tra read contract:
          |
          +-- Display / bounded stale?
          |     -> L1/L2 cache hit đạt policy -> trả snapshot
          |     -> cache miss/expired -> loader có giới hạn
          |
          +-- Require minimum revision?
          |     -> cache hit rev >= minRevision -> có thể dùng
          |     -> cache rev thấp hơn -> bypass/refresh từ source thích hợp
          |
          +-- Final business decision?
                -> dùng nguồn transaction/conditional command
                   theo protocol nghiệp vụ, không chỉ cached read
~~~

**Không đồng nhất “đọc từ primary” với transaction đúng tuyệt đối:** ngay cả primary read ở T0 rồi ghi ở T1 vẫn có race. Đặt hàng cần reservation/conditional update hoặc cơ chế ghi có kiểm tra tại commit. Cache bypass chỉ giải quyết một phần điều kiện đọc cũ.

### 8.2. Cache-aside cho đường hiển thị

Khi service cache miss, đọc DB/API nguồn rồi đặt value vào Caffeine hoặc Redis với TTL. Phương án này đơn giản và phù hợp dữ liệu có thể tái dựng. Nhưng nếu loader đọc replica stale, TTL không giới hạn được lag so với commit. Nếu loader chạy trước commit và put sau invalidation, entry mới có thể chứa snapshot cũ.

### 8.3. Stale-while-revalidate (SWR)

SWR cho phép phục vụ bản đã quá hạn **mềm** trong một cửa sổ được xác định, đồng thời refresh ở nền. Nó phù hợp với thông tin khám phá/tổng hợp rủi ro thấp khi muốn giảm p99, nhưng phải định nghĩa:

- Soft TTL: khi nào bắt đầu refresh?
- Hard deadline: lúc nào **không được** trả bản cũ nữa?
- Refresh lỗi hoặc chậm thì trả stale đến mốc nào, có hiển thị nhãn độ cũ không?
- Có single-flight/coalescing cho cùng key và source bulkhead không?
- Nếu dữ liệu thay đổi về quyền hoặc trạng thái giao dịch, có bypass refresh/cached value không?

### 8.4. Stale-if-error không có nghĩa stale vô hạn

Khi Redis hoặc DB lỗi, một catalog/public page có thể trả snapshot cũ **trong ngân sách được phê duyệt** để giữ dịch vụ hoạt động. Với quyền bị thu hồi, hạn mức hay số dư, “lỗi nguồn nên lấy giá trị cache gần nhất” có thể là lỗi an toàn. Sự khác biệt phải là **policy tường minh**, không phải catch `Exception` rồi return cache value trong mọi controller.

### 8.5. Cache-through hoặc write-through không tạo giao dịch nguồn tự động

Write-through có thể cố ghi cache cùng lúc ghi nguồn, nhưng Redis và DB thường không ở một transaction chung. Không tự coi “cache vừa được update” là mọi read đều thấy đúng revision, nhất là nhiều pod, retries hoặc network partition. Dữ liệu nhạy cần source commit và conditional protocol có thẩm quyền; cache synchronization là bước phụ có thể thất bại.

### 8.6. Một bảng lựa chọn nhanh

| Luồng/điểm | Cơ chế phù hợp | Điều không được suy ra |
| --- | --- | --- |
| Hiển thị catalog công khai | Cache-aside + TTL + versioned invalidation | TTL luôn đảm bảo độ cũ từ DB commit |
| Gợi ý tìm kiếm cá nhân | Cache theo scope đã kiểm tra, TTL ngắn; cân nhắc privacy | Shared key theo query đủ ngăn rò dữ liệu |
| Dashboard phân tích | Snapshot generation + as-of watermark + SWR có giới hạn | “Refresh thành công” nghĩa mọi nguồn đã cùng revision |
| Xem đơn ngay sau sửa | Min-revision token / cache bypass nếu cần | L2 mới nghĩa L1 tất cả pod đều mới |
| Tính quote | Pricing authority + quote ID/expiry/version | Giá UI cache có thể dùng để thanh toán |
| Giữ tồn kho | Conditional source update/reservation | `GET stock` từ Redis bảo đảm còn hàng |
| Kiểm tra thu hồi quyền | Authoritative policy + fail closed khi không kiểm chứng | Cached allow cũ vẫn được phép dùng |
| Cache lỗi khi load UI | Source fallback có timeout/bulkhead | Fail-open luôn an toàn và nguồn có vô hạn capacity |

## 9. Thiết kế key và value phục vụ freshness contract

Key xác định **bản sao của nội dung nào**, value metadata xác định **snapshot nào**. Hai phần phải ăn khớp với domain scope.

### 9.1. Key theo business identity và biến thể

~~~text
catalog-card:v4:tenant42:product982:locale=vi
catalog-list:v5:tenant42:category=desk:sort=price:page=0:epoch=77
pricing-quote:v2:quoteId=Q123             (lookup, không tự quyết định giá)
report:sales:v3:tenant42:dataset=2026-12-05:generation=18
~~~

Ví dụ key không áp đặt một format chính thức; production phải escape/canonicalize input hoặc dùng deterministic `KeyGenerator`. Không đưa token, email, PII và secret vào raw key nếu hạ tầng monitoring/Redis CLI có thể xem.

### 9.2. Value cần phản ánh freshness đáng tin

~~~json
{
  "payload": {"productId": 982, "title": "Bàn làm việc"},
  "sourceRevision": 77,
  "snapshotAsOf": "2026-12-05T03:00:00Z",
  "cachedAt": "2026-12-05T03:00:01Z",
  "dataScope": "catalog-product-card",
  "schemaVersion": 4
}
~~~

`snapshotAsOf` chỉ có ý nghĩa nếu là mốc của **snapshot nguồn đáng tin** và đồng hồ/mốc giao dịch có semantics rõ. Nếu “cập nhật lúc” lấy từ cache writer nhưng source thực ra là replica cũ, field đó không chứng minh dữ liệu mới. Có thể chỉ dùng revision monotonic khi đồng hồ không đáng tin hoặc kết hợp cả hai theo contract.

### 9.3. Cache query membership và versioned namespace

Query `products?available=true` có thể thay đổi dù ID mới chưa từng thuộc kết quả cũ. Xóa cache theo từng product ID không bảo đảm invalidation của các filter/page/top-N. Có thể đưa **dataset epoch theo tenant/bộ dữ liệu** vào query key để toàn bộ các query liên quan dùng namespace mới sau publish:

~~~text
Trước ETL: catalog-list:v5:tenant42:epoch76:filterF1
Sau ETL:   catalog-list:v5:tenant42:epoch77:filterF1
~~~

Epoch phải lấy từ nguồn/metadata đủ mới. Nếu pod A cache epoch76 lâu hơn SLA, nó vẫn dùng namespace cũ. Old keys vẫn chiếm dung lượng đến khi TTL/eviction; cần capacity policy và giới hạn churn.

### 9.4. Negative cache và quyền truy cập

Kết quả `Missing` có thể cache ngắn cho ID không tồn tại để giảm cache penetration; nhưng sau CREATE phải invalidate Missing, và khi replica lag gây NotFound giả phải tránh lưu negative. `403` không phải `404`: không dùng chung cached Missing để che lỗi quyền hoặc rò trạng thái tồn tại. Với quyền, kiểm tra authorization trước cache hit và phân biệt **deny/allow** với source unavailable.

## 10. TTL là thông số kỹ thuật của một chính sách, không phải chính sách

### 10.1. Ví dụ ngân sách theo luồng (chỉ minh họa)

| Dữ liệu và bước | Soft TTL | Hard TTL/max snapshot age | Cần cơ chế bổ sung |
| --- | --- | --- | --- |
| Thẻ sản phẩm công khai | 20 giây | 90 giây | Event invalidation, đo độ trễ nguồn→client |
| Danh sách khuyến nghị | 1 phút | 5 phút | Dataset/model generation, refresh coalescing |
| Dashboard báo cáo | 2 phút | 15 phút | Watermark `asOf`, nhãn “đang đồng bộ” |
| Địa chỉ vừa được cập nhật | Không chỉ dựa vào TTL | Min revision của caller | Read-your-writes |
| Giá cuối checkout | Không áp dụng cache TTL làm bảo đảm | Quote/transaction authority | Reprice/check quote trong lệnh |
| Quyền duyệt giao dịch | Không dùng stale allow | Policy authority | Fail closed / revocation guard |

Những con số này **không được bê nguyên vào production**. Đặc biệt “hard TTL” chỉ là **tuổi của bản ghi từ lúc cache fill** trừ khi đã chứng minh nguồn không lag và đường nạp dùng snapshot đúng. Muốn SLO commit-to-visible 30 giây, cần đo/prove replication, CDC, L1, CDN và refresh behavior, không chỉ cấu hình Redis EX 30.

### 10.2. TTL jitter và dồn tải

Nhiều key có cùng TTL có thể hết hạn đồng loạt, làm Redis/Caffeine miss burst và DB QPS tăng. Cân nhắc jitter theo key ở điểm cấu hình hỗ trợ, single-flight cho hot key, bulkhead loader và refresh có giới hạn. Nhưng **đừng kéo dài hard stale window** chỉ để tối ưu hit ratio mà chưa duyệt lại với chủ nghiệp vụ.

### 10.3. Expiration không phải invalidation

- **TTL** bảo vệ chống những event invalidation bị mất bằng cách giới hạn thời gian lưu entry trong trường hợp loader nguồn đúng.
- **Invalidation** đẩy nhanh việc nhìn thấy bản mới sau commit.
- **Revision/epoch** giúp reader biết một bản cache có thuộc generation hiện hành không.
- **Conditional source operation** giữ bất biến tại điểm ghi.

Không cơ chế nào ở trên một mình thay thế hoàn toàn các cơ chế còn lại khi nhiều services, replicas và tầng cache cùng tồn tại.

## 11. Tính đúng đắn trong hệ thống nhiều tầng Caffeine, Redis, DB và HTTP

~~~mermaid
flowchart LR
    B["Browser/private HTTP cache"] --> CDN["CDN/shared HTTP cache"]
    CDN --> API["Spring API"]
    API --> L1["Caffeine L1 trên từng pod"]
    L1 --> L2["Redis L2 chia sẻ"]
    L2 --> R["DB read replica / materialized view"]
    R --> DB["DB primary nguồn có thẩm quyền"]
    W["Business writer"] --> DB
    DB --> E["Outbox / CDC / revision feed"]
    E --> L2
    E --> L1
    E --> CDN
~~~

Mũi tên event trên sơ đồ là **thiết kế cần hiện thực**; không có nghĩa một outbox tự làm tất cả hệ thống nhận thông báo, hoặc mọi client đều có thể bị purge. Mỗi tầng có một vòng đời cache độc lập:

| Tầng | Dữ liệu giữ | Nếu source commit bản mới |
| --- | --- | --- |
| Caffeine L1 mỗi pod | DTO/query hot trong heap | `@CacheEvict` ở pod A không tự xóa L1 của pod B |
| Redis L2 dùng chung | Shared cache entry/version | Có thể invalidate đúng key, nhưng write in-flight/replica lag gây stale repopulation |
| Hibernate persistence context/L2/query cache | Entity/query results theo ORM region | External SQL/ETL không tự kích hoạt tất cả vòng đời ORM |
| HTTP/CDN/browser | Stored HTTP response, ETag, max-age | Purge CDN không buộc browser đang fresh hỏi origin |
| DB replica/search index | Bản sao read model theo async replication/indexing | Cache miss vẫn có thể nạp snapshot cũ sau commit primary |

### 11.1. Phân phối invalidation có thể bị mất hoặc đến muộn

Một Spring service có thể phát event `ProductChanged(tenant42,id982,revision77)` sau commit. Redis Pub/Sub giúp fan-out nhanh, nhưng subscriber offline có thể bỏ lỡ event; muốn hội tụ đáng tin cần outbox/durable event log, checkpoint, reconciliation hoặc TTL/hard age theo SLO. Event handler phải xử lý trùng lặp/out-of-order và không **giảm** current epoch khi event cũ đến.

### 11.2. Xóa key sau commit vẫn có race

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as DB
    participant W as Writer
    R->>C: GET K
    C-->>R: miss
    R->>D: SELECT snapshot rev76
    D-->>R: rev76
    W->>D: COMMIT rev77
    W->>C: EVICT K
    C-->>W: OK
    R->>C: PUT K=rev76 sau eviction
    Note over C: Stale rev76 lại xuất hiện
~~~

Khi cần tránh điều này, có thể dùng **versioned key/epoch**, min-revision check hoặc revision fence được lưu riêng; `SET NX` sau eviction đơn thuần không ngăn loader cũ điền key rỗng. Nếu business chỉ chấp nhận eventual stale, TTL giới hạn và đo stale window vẫn cần thực hiện.

### 11.3. Cache error không giống cache miss

Nếu Redis GET timeout, không thể kết luận “key không tồn tại”. Một service cho phép fail-open đối với public catalog có thể bỏ qua Redis và đọc DB **trong ngân sách nguồn**, nhưng không được đổi timeout thành `Missing` rồi trả 404. Với quyết định quyền, cached allow cũ không phải phương án fallback được phép khi policy authority lỗi.

### 11.4. Source fallback cần bảo vệ tải

Redis unavailable làm mọi request trở thành cache miss giả có thể khiến DB connection pool cạn. Dùng source bulkhead, deadline, hot-key single-flight, retry backoff+jitter, load shedding và degraded response theo nghiệp vụ. Không đếm riêng hit rate Redis mà bỏ qua p99, source QPS và stale violations.

## 12. Spring Cache: thuận tiện cho display, cần ranh giới riêng cho strong read

### 12.1. Ví dụ một DTO snapshot

~~~java
// Java 17 - model minh họa
import java.time.Instant;

public record CatalogCard(
        long tenantId,
        long productId,
        String locale,
        String title,
        long displayPriceCents
) {}

public record CachedSnapshot<T>(
        T payload,
        long sourceRevision,
        Instant sourceSnapshotAsOf,
        Instant cachedAt
) {}
~~~

`sourceRevision` có thể so trong một miền (ví dụ tenant/dataset) nếu nguồn định nghĩa ordering; `cachedAt` chỉ là thời điểm cache fill; `sourceSnapshotAsOf` phải là mốc nguồn có semantics rõ. DTO nên immutable và không chứa JPA managed entities có thể bị sửa bên ngoài cache.

### 12.2. Cached reader cho bước hiển thị

~~~java
// CatalogRepository.java - application interface, không phải Spring API.
public interface CatalogRepository {
    CachedSnapshot<CatalogCard> loadPublicCard(
            long tenantId, long productId, String locale);
}
~~~

~~~java
// CachedCatalogReader.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogReader {
    private final CatalogRepository source;

    public CachedCatalogReader(CatalogRepository source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "publicCatalogCards",
        key = "#p0 + ':' + #p1 + ':' + #p2",
        unless = "#result == null"
    )
    public CachedSnapshot<CatalogCard> readCached(
            long tenantId, long productId, String locale) {
        return source.loadPublicCard(tenantId, productId, locale);
    }
}
~~~

Đây là ví dụ cache-aside cho dữ liệu **công khai và ít rủi ro**, khi L1/L2 manager có TTL/eviction được cấu hình riêng. Tên tham số có thể không có metadata khi chạy SpEL, nên dùng `#p0`, `#p1`, `#p2` minh họa rõ thứ tự. Nếu `locale` có phân biệt hoa/thường hoặc dấu, normalize ở một boundary tin cậy và dùng giống nhau ở mọi đường đọc/xóa.

**Giới hạn:** Method body có `@Cacheable` có thể **không được gọi khi cache hit**. Nếu đặt auth, min-revision check, TTL theo domain hoặc “không được stale” **chỉ trong body** thì tất cả có thể bị bypass. Đặt kiểm tra quyền và freshness gate ở bean façade mà caller phải đi qua, hoặc dùng orchestration cache thủ công cho các luồng mạnh hơn.

### 12.3. Policy gate chạy cả khi cache hit

~~~java
// DisplayPolicy.java
import java.time.Duration;

public record DisplayPolicy(
        Duration maxCacheEntryAge,
        long minimumRevision
) {
    public DisplayPolicy {
        if (maxCacheEntryAge.isNegative()
                || minimumRevision < 0) {
            throw new IllegalArgumentException("Invalid policy");
        }
    }
}
~~~

~~~java
// SnapshotFreshnessGate.java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class SnapshotFreshnessGate {
    private final Clock clock;

    public SnapshotFreshnessGate(Clock clock) {
        this.clock = clock;
    }

    public boolean usableForDisplay(
            CachedSnapshot<?> snapshot, DisplayPolicy policy) {
        if (snapshot == null || snapshot.cachedAt() == null) {
            return false;
        }
        Instant now = clock.instant();
        Duration entryAge = Duration.between(
                snapshot.cachedAt(), now);
        return !entryAge.isNegative()
                && entryAge.compareTo(
                        policy.maxCacheEntryAge()) <= 0
                && snapshot.sourceRevision()
                        >= policy.minimumRevision();
    }
}
~~~

**Không hiểu quá mức ví dụ:** Hàm này chỉ kiểm tra **tuổi entry** và revision đã biết, **không tự chứng minh snapshot chỉ chậm DB một khoảng bằng `maxCacheEntryAge`**. Nếu caller không biết minimum revision mới nhất, cache rev76 có thể vượt qua check khi DB đã rev77. Muốn bảo đảm mức chậm từ commit, cần nguồn version, invalidation/replica lag bound và test end-to-end.

### 12.4. Tách façade bắt buộc khỏi cached method

~~~java
// CatalogReadGuard.java - ứng dụng tự triển khai.
public interface CatalogReadGuard {
    void requireAccess(long principalId, long tenantId);
}

// VersionAwareCatalogSource.java
public interface VersionAwareCatalogSource {
    CachedSnapshot<CatalogCard> readPrimaryAtLeast(
            long tenantId,
            long productId,
            String locale,
            long minimumRevision);
}
~~~

~~~java
// CatalogDisplayFacade.java
import org.springframework.stereotype.Service;

@Service
public class CatalogDisplayFacade {
    private final CatalogReadGuard guard;
    private final CachedCatalogReader cache;
    private final VersionAwareCatalogSource source;
    private final SnapshotFreshnessGate gate;

    public CatalogDisplayFacade(
            CatalogReadGuard guard,
            CachedCatalogReader cache,
            VersionAwareCatalogSource source,
            SnapshotFreshnessGate gate) {
        this.guard = guard;
        this.cache = cache;
        this.source = source;
        this.gate = gate;
    }

    public CatalogCard view(
            long principalId,
            long tenantId,
            long productId,
            String locale,
            DisplayPolicy policy) {

        // Must execute for BOTH hits and misses.
        guard.requireAccess(principalId, tenantId);

        CachedSnapshot<CatalogCard> candidate =
                cache.readCached(tenantId, productId, locale);
        if (gate.usableForDisplay(candidate, policy)) {
            return candidate.payload();
        }

        CachedSnapshot<CatalogCard> current =
                source.readPrimaryAtLeast(
                        tenantId, productId, locale,
                        policy.minimumRevision());

        if (current.sourceRevision() < policy.minimumRevision()) {
            throw new IllegalStateException(
                    "Primary read did not satisfy revision contract");
        }

        // Đường fallback này KHÔNG put vào cache một cách mù:
        // revision fence / key epoch phải được xét riêng.
        return current.payload();
    }
}
~~~

`VersionAwareCatalogSource` và `CatalogReadGuard` là **giao diện do ứng dụng định nghĩa**, không phải class có sẵn của Spring. Service này minh họa việc thực thi access và freshness ngoài caching proxy; cần thêm xử lý NotFound, source overload, response mapping, telemetry và cấu hình bean `Clock`/`SnapshotFreshnessGate` khi triển khai thực tế.

**Trade-off:** Khi candidate stale, fallback đọc nguồn nhưng **không tự làm cache entry mới**, nên request tiếp theo vẫn có thể tốn nguồn. Đường repair nên được thiết kế riêng: invalidate/advance epoch, nạp vào đúng versioned key và dùng load coalescing. Không tự gọi `cache.put(key,current)` sau bất kỳ request nào vì write muộn có thể ghi lùi revision.

### 12.5. Khi nào không dùng @Cacheable cho một đường?

Nếu cần quyết định theo **client minimum revision, deadline, hard stale limit, fallback budget và source snapshot** cho mỗi request, cấu trúc `@Cacheable` mặc định có thể che quá nhiều chi tiết. Khi đó dùng `CacheManager/Cache` trực tiếp hoặc một typed cache adapter với các trạng thái:

~~~text
HIT_ACCEPTABLE(value, revision, asOf)
HIT_TOO_OLD(value, revision, asOf)
MISS
CACHE_UNAVAILABLE(errorClass)
SOURCE_UNAVAILABLE(errorClass)
AUTHORITATIVE_NOT_FOUND
~~~

Chỉ gọi `@Cacheable` cho tuyến mà kết quả mỗi hit có thể được dùng theo contract hoặc có một façade chắc chắn kiểm tra thêm trước khi phục vụ.

## 13. Điểm ghi mạnh: conditional command bảo vệ invariant

Một transaction đặt hàng thường cần bảo đảm **không bán vượt lượng còn** và **không dùng giá không được xác nhận**. Cache quantity/price cho bước duyệt không tạo được bất biến đó.

### 13.1. SQL conditional reserve

~~~sql
-- Ví dụ RDBMS hỗ trợ transaction và row-level update.
BEGIN;

UPDATE inventory
   SET available = available - :quantity,
       revision = revision + 1
 WHERE sku = :sku
   AND available >= :quantity;

-- Ứng dụng kiểm tra affected row count == 1.
-- Nếu 0: rollback hoặc xử lý unavailable/out-of-stock.
-- Nếu 1: ghi reservation/order state cùng transaction
--         khi chúng có chung nguồn transactional.

COMMIT;
~~~

Điều kiện `available >= quantity` được kiểm tra **ngay trong update của nguồn** để tránh pattern không an toàn:

~~~text
Thread A: GET cached stock=1
Thread B: GET cached stock=1
Thread A: accept order 1
Thread B: accept order 1
=> oversell nếu không có conditional source operation
~~~

Một database transaction trong hệ thống đơn nguồn không làm payment gateway bên ngoài tham gia cùng atomic commit. Với nhiều service, cần reservation expiry, idempotency, saga/compensation và xử lý kết quả thanh toán không rõ, tùy nghiệp vụ. Mẫu SQL không giải quyết các bước đó.

### 13.2. Spring service gọi nguồn, không gọi cache để quyết định

~~~java
// InventoryRepository.java
public interface InventoryRepository {
    // Return true chỉ khi conditional mutation ở source
    // đã thực sự reserve được quantity.
    boolean reserveIfAvailable(
            long tenantId, long skuId,
            long quantity, String requestId);
}
~~~

~~~java
// InventoryReservationService.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class InventoryReservationService {
    private final InventoryRepository inventory;

    public InventoryReservationService(
            InventoryRepository inventory) {
        this.inventory = inventory;
    }

    @Transactional
    public void reserve(
            long tenantId, long skuId,
            long quantity, String requestId) {
        if (quantity <= 0 || requestId == null
                || requestId.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        boolean reserved = inventory.reserveIfAvailable(
                tenantId, skuId, quantity, requestId);
        if (!reserved) {
            throw new IllegalStateException(
                    "Inventory not available for reservation");
        }
    }
}
~~~

Trong ví dụ, **implementation của `reserveIfAvailable` phải xử lý idempotency của `requestId` và transaction cùng nguồn** (ví dụ unique constraint trên reservation ID). `@Transactional` bên ngoài không tự bảo đảm phân tán, không tự chống replay nếu repository chỉ decrement quantity, và không bảo vệ khỏi transaction nằm ngoài DataSource được Spring quản lý.

### 13.3. Quote có thể cache để tra cứu, nhưng phải được xác minh khi sử dụng

Một quote có thể chứa `quoteId`, `tenantId`, `priceVersion`, `currency`, `expiresAt` và chữ ký/authority reference. Workflow checkout cần kiểm tra quote chưa hết hạn, thuộc caller/đơn, policy hiện hành và nguồn pricing cho phép, **không chỉ đọc lại cached DTO và tin `valid=true`**.

**Luồng tham khảo:** `catalog displayPrice` → `request quote` → `verify quote + reserve inventory` → `pay idempotently`. Số tiền ở bước cuối phải lấy từ quote/authority đã xác minh, không lấy trực tiếp từ dữ liệu hiển thị có TTL.

### 13.4. Tránh kiểm tra rồi ghi cách rời rạc

Không chỉ:

~~~java
if (cachedStock > 0) {
    orderRepository.createOrder(); // Sai nếu không có reserve atomic.
}
~~~

Ngay cả khi `cachedStock` được refresh tại thời điểm kiểm tra, một thread khác có thể lấy hàng trước khi createOrder. Chuyển business invariant thành **conditional write, unique constraint, transaction hoặc reservation protocol**, rồi dùng cache để tối ưu phần quan sát.

## 14. Read-your-writes và monotonic reads sau mutation

### 14.1. Gửi min revision trong response ghi

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "productId": 982,
  "committedRevision": 77,
  "status": "UPDATED"
}
~~~

Client sau đó có thể yêu cầu:

~~~http
GET /api/products/982 HTTP/1.1
X-Min-Revision: 77
~~~

`X-Min-Revision` chỉ là **header thiết kế minh họa**; không phải header HTTP chuẩn. Server phải validate scope/identity/expiry của token, không tin một con số từ client để vượt kiểm tra quyền, và thực hiện:

~~~text
1. AuthN/AuthZ, tenant scope.
2. Kiểm tra cache entry revision >= minRevision?
     Có -> có thể đọc nếu thỏa các điều kiện khác.
     Không -> bypass/refresh từ nguồn đủ mới.
3. Nếu replica chưa theo kịp -> primary hoặc chờ có deadline.
4. Nếu không đạt -> lỗi/retryable response rõ, không trả bản thấp hơn
   rồi giả đã bảo đảm read-your-writes.
~~~

Một min-revision token không tự bảo đảm **nhất quán đa entity/dataset** nếu mỗi nguồn dùng version độc lập. Với aggregate, cần snapshot/generation token bao phủ đúng phạm vi hoặc giao thức riêng.

### 14.2. Monotonic read ở client/session

Nếu client đã thấy revision 77 ở request trước, request sau vào pod khác không nên trả rev76 khi contract là monotonic. Client hoặc gateway có thể mang highest-seen revision; server check cached value rồi fallback nguồn. Không chỉ dùng sticky session: rollout/restart và chuyển vùng có thể khiến request vào node có L1 cũ.

### 14.3. External writer và quyền

Sau khi admin thu hồi quyền, access check không được chỉ nhìn token/role cache chưa được invalidated theo cơ chế event best-effort. Tùy mức bảo đảm cần kiểm tra tại policy authority hoặc một revision fence/deny mechanism có tính nhất quán phù hợp. Với lỗi không kiểm chứng được, **fail closed** đối với hành động nhạy cảm, thay vì cho phép theo bản `allow` cũ.

## 15. Quyết định khi cache, nguồn hoặc event pipeline gặp lỗi

Một chính sách thực sự chỉ được định nghĩa đầy đủ khi trả lời **hệ thống làm gì lúc không thể bảo đảm độ mới**. “Ưu tiên availability” không có nghĩa được phép tạo dữ liệu nghiệp vụ sai.

### 15.1. Ma trận theo lỗi và điểm nghiệp vụ

| Lỗi | Catalog/UI | Dashboard | Checkout/Reservation | Kiểm tra quyền |
| --- | --- | --- | --- | --- |
| Redis GET timeout | Có thể thử nguồn với ngân sách; không coi là 404 | Có thể dùng snapshot cũ có nhãn nếu trong hard limit | Không dùng cache để xác nhận giá/tồn kho | Không biến timeout thành allow |
| Cache miss | Nạp nguồn có bảo vệ tải | Nạp materialized snapshot đã publish | Gọi authority/conditional command | Authoritative policy check |
| DB primary lỗi | Degraded/stale nếu được duyệt hoặc 503 | Trả bản đã publish với `asOf` và cảnh báo | Không tiếp tục giao dịch thiếu guarantee | Fail closed hoặc đường authority dự phòng đủ mạnh |
| DB replica trễ | Có thể dùng nếu nằm trong stale budget; đo revision | Dùng snapshot đã publish có watermark | Bypass replica/chọn primary/protocol phù hợp | Không quyết định bằng replica kém mới |
| CDC/outbox lag | Chỉ dùng cache trong giới hạn đã đo; alert | Hiển thị “đang đồng bộ” | Không phụ thuộc lagging query cache | Không cho phép stale authorization |
| Caffeine L1 stale | Refresh/bypass khi hard age/min revision không đạt | Có thể phục vụ snapshot theo generation | Không lấy L1 làm nguồn quyết định | Invalidate/bypass ngay ở action boundary |
| Cache eviction sau DB commit lỗi | Có TTL/repair, đo stale budget | Reconciliation và watermark | Giao dịch đã commit không được tự “undo” | Correctness incident nếu revoked allow còn hiệu lực |
| Source timeout nhưng có cached `Missing` | Không tự dùng Missing nếu cần xác nhận CREATE vừa xảy ra | Có thể đánh dấu dữ liệu chưa đủ | Không suy “không có” thành transaction decision | Không suy deny/allow từ error |

### 15.2. Đừng để fallback phá hủy nguồn

Khi Redis L2 mất khả dụng, 50 pods cùng fallback DB cho hot keys có thể làm nguồn cạn connection. Đây là một dạng **cache stampede** xuyên nhiều pod: cache hỏng hoặc đồng loạt hết hạn làm các request cùng dồn về nguồn. Những biện pháp thường đi cùng fail-open read:

1. **Deadline đầu-cuối**: cache attempts + source fallback cùng nằm trong SLA request.
2. **Source bulkhead**: giới hạn concurrent loads theo pod và tổng cụm.
3. **Single-flight**: gộp load cùng key trong một JVM; nếu cần distributed coalescing, thiết kế riêng.
4. **Retry budget và backoff/jitter**: tránh driver, application, gateway và client tự nhân attempts.
5. **Load shedding**: trả response lỗi/degraded rõ khi không đủ capacity, thay vì cho request xếp hàng vô hạn.
6. **Hard stale policy**: chỉ dùng stale-if-error ở workflow đã chấp thuận, không mặc định mọi cache có thể stale vô thời hạn.

### 15.3. Bảo đảm an toàn khi kết quả write không rõ

Redis timeout sau `SET/DEL` không chứng minh lệnh chưa thực thi. Với cache best-effort, có thể bỏ cache fill thất bại, invalidate lại/reconcile theo revision; với idempotency key, lock và quota, retry mù có thể nhân side effects hoặc xóa state của owner khác. Dùng conditional source operation, idempotency và fencing khi cần. Một kết quả cache error sau DB commit không tự rollback DB.

### 15.4. Nguồn lỗi có thể thay đổi cách “cho phép cũ”

Nếu dashboard được phép chậm 10 phút khi mọi thứ khỏe, khi warehouse chết 2 giờ không có nghĩa tự động cho phép hiển thị số liệu 2 giờ tuổi mà không nhãn. Phải có **chính sách outage riêng**: có cho xem snapshot cũ không, dùng nhãn gì, khi nào ẩn số, khi nào trả lỗi, ai được thông báo và giới hạn thời gian nào không thể vượt.

## 16. Thiết kế invalidation theo sự kiện nghiệp vụ thay vì chỉ theo key

### 16.1. Business event nói rõ điều gì thay đổi

~~~json
{
  "eventId": "evt-8c7f",
  "type": "CatalogProductChanged",
  "tenantId": 42,
  "productId": 982,
  "datasetRevision": 77,
  "affectedScopes": [
    "catalog-card",
    "catalog-list",
    "category-summary"
  ]
}
~~~

Event trên minh họa **phạm vi invalidation**; không nên copy nguyên thông tin định danh nhạy vào broker nếu không cần. `datasetRevision` chỉ hợp lệ nếu có nguồn canonical quản lý monotonic revision của tenant/dataset. `affectedScopes` phải được xác định từ domain dependency, không đoán qua các ID tình cờ xuất hiện trong kết quả cũ.

### 16.2. Tại sao “xóa product ID” chưa đủ?

Một thay đổi giá có thể đưa product vào hoặc ra khỏi filter, đổi thứ tự top-N và làm thay đổi trang phân trang. Khi product trước đó **không nằm trong cached list**, reverse index theo danh sách ID cũ không thể biết cached result đó cần refresh. Với search/list/count/aggregate, invalidate theo dataset/category epoch hoặc một dependency graph đủ mạnh.

### 16.3. Chọn mốc phát invalidation sau commit

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as DB Primary
    participant O as Outbox/CDC
    participant C as Cache Consumers
    W->>DB: BEGIN + UPDATE + revision advance
    W->>DB: INSERT outbox event (nếu writer hợp tác)
    W->>DB: COMMIT
    DB-->>W: committed revision77
    O->>DB: Read committed outbox / change log
    DB-->>O: revision77 event
    O->>C: Invalidate / advance epoch
    C-->>O: apply/checkpoint or retry
~~~

Khi source có nhiều đường ghi từ ETL/SQL ngoài ứng dụng, outbox do application ghi **không tự nhận biết** tất cả thay đổi. Dùng CDC ở tầng DB, trigger/revision protocol hoặc governance buộc mọi writer đi qua một giao thức; luôn test những thay đổi thực sự bypass ORM.

### 16.4. Tính thứ tự và lặp sự kiện

Event revision 78 có thể đến trước 77 nếu partitions/retries khác nhau. Consumer không được giảm epoch từ 78 về 77 hoặc tự PUT lại DTO cũ khi nhận message muộn. Dùng monotonic compare/checkpoint, idempotent handling và một **source generation/lineage ID** nếu backup restore có thể khiến revision reset. Redis Pub/Sub thuần không có replay cho pod offline; cần reconciliation/TTL hoặc durable log.

### 16.5. Đổi phiên bản chính sách cũng cần xử lý

Khi workflow thay đổi từ “cho phép stale 5 phút” sang “chỉ cho phép 30 giây”, một Caffeine/Redis entry đã fill dưới policy cũ có thể còn tồn tại 4 phút. Nếu áp policy tại **reader gate**, request mới có thể từ chối entry quá tuổi; nếu logic chỉ nằm trong TTL lúc tạo cache, thay đổi config chưa chắc tác động các entries cũ. Với bảo mật/thu hồi quyền, cần kế hoạch chuyển đổi/purge/epoch hoặc bypass thay vì chờ TTL tự hết.

## 17. Đo độ mới theo hiệu quả nghiệp vụ, không chỉ hit ratio

### 17.1. Một dashboard đúng phải có cả availability và correctness

| Nhóm | Metric/quan sát | Câu hỏi |
| --- | --- | --- |
| Cache | L1/L2 hit, miss, eviction, expired, refresh latency | Cache có giảm tải thật? |
| Nguồn | DB/source QPS, pool saturation, p95/p99, retry count | Fallback có gây overload? |
| Freshness | Source revision gap, snapshot age, commit-to-visible | Có đang trả bản cũ quá hợp đồng? |
| Phiên | Read-your-writes violations, revision regressions per session | Caller có nhìn thấy bản thấp hơn sau write? |
| Bảo mật | Revoked permission accepted count, policy check bypass | Có stale allow gây vi phạm? |
| Nghiệp vụ | Quote mismatch at checkout, reservation rejected, price recalculation | Đã để UI snapshot ảnh hưởng giao dịch ra sao? |
| Sự kiện | Outbox/CDC lag, oldest pending, missed event, checkpoint | Các pod có hội tụ đúng không? |
| Nội dung | Search membership/order/count mismatches | Query cached result có đúng tập và thứ tự? |
| HTTP | Browser/CDN freshness, `Age`, revalidation, purge lag | Client còn giữ response cũ dù backend đã mới? |
| Dung lượng | Caffeine heap/GC, Redis bytes/evictions, old epochs | Giữ quá nhiều phiên bản có tăng chi phí? |

### 17.2. Định nghĩa commit-to-visible có thể kiểm chứng

~~~text
T0  DB COMMIT domain event revision77.
T1  Change feed/outbox quan sát event.
T2  Redis/epoch invalidation áp dụng.
T3  Mỗi JVM local L1 biết epoch77 hoặc hết hard stale age.
T4  Synthetic/canary reads qua các đường phục vụ tương ứng
    không trả revision76 trái contract.

SLO latency quan sát = T4 - T0, với cùng data scope.
~~~

Nếu một pod không có traffic, không thể suy rằng nó đã hội tụ chỉ vì chưa thấy stale. Dùng canary probes/consumer watermarks hoặc các phép đo khác để chứng minh phạm vi áp dụng.

### 17.3. Một tỉ lệ cache hit cao không đủ

~~~text
Trường hợp X:
  cache hit = 99,5%
  API p99 thấp
  role vừa revoke vẫn bị stale allow trong 45 giây
=> Không đạt correctness dù hit rate đẹp.

Trường hợp Y:
  cache hit = 91%
  API p99 trong SLO
  checkout luôn reprice/reserve tại nguồn
  catalog stale trong ngân sách cho phép
=> Có thể là thiết kế tốt hơn về nghiệp vụ.
~~~

Phân tách **hit ratio**, **source-load reduction**, **API latency**, **stale violation rate** và **business invariant violations**. Một “tỉ lệ 304 cao” trong HTTP cũng không tự nghĩa origin không còn tốn DB query.

### 17.4. Chọn nhãn metric có cardinality hữu hạn

Không dùng raw user ID, tenant ID không giới hạn, product ID, quote token, cache key hoặc dữ liệu riêng tư làm Prometheus labels. Dùng `workflow`, `data_class`, `cache_layer`, `policy_type`, `result=hit/too_old/error` và buckets của revision gap/age. Debug cụ thể qua sampled tracing có redaction/phân quyền.

## 18. Kiểm thử policy độ mới bằng tình huống nghiệp vụ

Một test “`@Cacheable` gọi repository lần đầu, lần hai không gọi” chỉ chứng minh cache hoạt động cơ học. Nó **không chứng minh bản cache đủ mới** hoặc không ảnh hưởng bất biến nghiệp vụ. Cần kiểm tra cả policy gate, transaction source, multi-pod invalidation và các lịch cạnh tranh.

### 18.1. Test policy với Clock cố định

~~~java
// SnapshotFreshnessGateTest.java - JUnit 5, Java 17.
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SnapshotFreshnessGateTest {
    @Test
    void rejectsExpiredEntryAndOldRevision() {
        Instant now = Instant.parse("2026-12-05T03:02:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        SnapshotFreshnessGate gate =
                new SnapshotFreshnessGate(clock);

        CatalogCard card = new CatalogCard(
                42L, 982L, "vi", "Bàn làm việc", 899_000L);

        CachedSnapshot<CatalogCard> oldAge =
                new CachedSnapshot<>(
                        card, 77L,
                        Instant.parse("2026-12-05T02:59:00Z"),
                        Instant.parse("2026-12-05T03:00:00Z"));

        assertFalse(gate.usableForDisplay(
                oldAge, new DisplayPolicy(
                        Duration.ofSeconds(30), 77L)));

        CachedSnapshot<CatalogCard> recentButOldRevision =
                new CachedSnapshot<>(
                        card, 76L, now.minusSeconds(5),
                        now.minusSeconds(3));
        assertFalse(gate.usableForDisplay(
                recentButOldRevision,
                new DisplayPolicy(
                        Duration.ofSeconds(30), 77L)));

        CachedSnapshot<CatalogCard> acceptable =
                new CachedSnapshot<>(
                        card, 77L, now.minusSeconds(8),
                        now.minusSeconds(5));
        assertTrue(gate.usableForDisplay(
                acceptable,
                new DisplayPolicy(
                        Duration.ofSeconds(30), 77L)));
    }
}
~~~

Test trên chỉ chứng minh **logic gate** theo cache age và minimum revision. Nó **không** chứng minh `sourceSnapshotAsOf` phản ánh commit mới nhất hoặc DB replica đã đạt version. Cần test tích hợp với DB/source để xác minh phạm vi đảm bảo.

### 18.2. Race: cached result được ghi sau invalidation

~~~text
Reader A:
  cache miss product 982
  SELECT rev76
  [Barrier trước cache PUT]

Writer B:
  UPDATE product 982; COMMIT rev77
  EVICT old cache entry / publish epoch77

Reader A:
  release barrier -> PUT rev76

Reader C:
  GET với minimumRevision=77
  Kỳ vọng: không phục vụ rev76.
~~~

Dùng latch/barrier/fake repository để tạo **đúng lịch**. `Thread.sleep(100)` không bảo đảm race xảy ra. Nếu dùng versioned key, xác minh A chỉ put vào namespace epoch76; C dùng epoch77. Nếu dùng revision fence, xác minh fence không bị xóa cùng entry cache.

### 18.3. Hai yêu cầu đặt hàng cạnh tranh

~~~text
Tồn kho tại DB primary = 1.
Buyer A và Buyer B cùng xem cached stock=1.
Hai request cùng gọi reserve(quantity=1).

Kỳ vọng:
  - Source conditional operation chỉ cho một request thành công.
  - Request còn lại được trả out-of-stock/conflict hợp lệ.
  - Không có oversell dù cache hit đều là 1.
  - Idempotent replay của cùng requestId không trừ lần hai.
~~~

Test cần database thật hoặc một concurrency model đủ đại diện. Một unit test với repository mock trả true cho cả hai không chứng minh invariant tồn kho.

### 18.4. Thu hồi quyền và lỗi authority

~~~text
T0 cache permission: user U canApprove=true (rev61).
T1 admin COMMIT revoke (rev62).
T2 U gọi approve từ pod chưa nhận invalidation.
T3 policy source bị timeout.

Kỳ vọng:
  - Hành động không được chấp nhận từ cached allow rev61.
  - Khi authority không thể xác minh, fail closed.
  - Ghi nhận stale allow attempt, authority timeout và response.
~~~

Test cả hướng **grant**: cached deny cũ có thể cản quyền mới; đó là vấn đề khác với stale allow sau revoke, có thể xử lý theo hợp đồng read-your-writes/UX.

### 18.5. Đường đọc qua Spring proxy

Với Spring Cache, cần integration test lấy bean từ `ApplicationContext`; test gọi trực tiếp `new CachedCatalogReader(...)` không chứng minh `@Cacheable` hoạt động. Kiểm tra auth guard chạy trước mỗi hit, façade vẫn từ chối cached revision dưới minimum, và đường fallback không lưu value nguồn cũ một cách mù.

### 18.6. Ma trận test theo lớp dữ liệu

| Test | Điều cần chứng minh |
| --- | --- |
| Browse product cache hit cũ trong budget | Trả nội dung được phép, nhãn/contract phù hợp |
| Browse product cache hard expired | Refresh hoặc từ chối; không phục vụ stale vô hạn |
| Source replica chậm sau epoch advance | Không cache rev76 dưới key epoch77 khi cần minimumRevision77 |
| User vừa sửa profile rồi GET | Read-your-writes: không quay về revision thấp |
| User đi từ pod A sang B | Monotonic session read không giảm revision |
| Category product move | Query membership, sort, page/count đúng theo snapshot |
| Dashboard warehouse lag | Hiển thị as-of/watermark hoặc lỗi/degraded đúng mức |
| Quote thay đổi giữa browse và checkout | Reprice hoặc từ chối quote cũ; không thu giá UI |
| Concurrent inventory reservation | Source không oversell; replay cùng requestId không lặp |
| Redis GET error | Bounded fallback, không biến lỗi thành NotFound |
| Outbox/CDC event đến muộn | Đo commit-to-visible, cảnh báo khi vượt ngân sách |
| Duplicate/out-of-order event | Không giảm epoch hoặc phục vụ snapshot cũ |
| Caffeine L1 pod B offline | Redis invalidation không mặc định làm B mới; test reconcile/TTL |
| CDN purge nhưng browser còn fresh | Xác minh HTTP max-age/ETag nằm trong business stale allowance |
| Positive/negative cache sau CREATE/DELETE | Không giữ Found/Missing sai quá contract |
| Source error khi có stale value | Stale-if-error chỉ dùng ở workflow đã duyệt |
| Schema/representation upgrade | Old cache key/version không bị xem như new projection |
| Quyền bị thu hồi | Không nhận action từ cached allow |

### 18.7. Fault injection phải đo tải nguồn sau cache failure

Chạy workload đại diện với nhiều pods; giả lập Redis unavailable, delayed CDC, replica lag, DB timeout và cold cache sau epoch advance. Đo API p99, source QPS, pool saturation, retry attempts, stale violation rate và thời gian hội tụ **sau khi** Redis báo healthy. Không thực hiện fault injection phá hoại trên production nếu không có quy trình được phê duyệt.

## 19. Tình huống thực hành: chọn dữ liệu được phép cũ

### A. Catalog card hiển thị chậm 45 giây

Ứng dụng có Caffeine `expireAfterWrite(60s)`. Người dùng duyệt sản phẩm sau khi admin sửa tên ở DB 45 giây trước; cache vẫn chứa tên cũ.

**Quyết định:** Nếu UX đã duyệt eventual stale cho **mô tả công khai** và commit-to-visible budget lớn hơn thời gian này, có thể chấp nhận; nếu budget chỉ 30 giây thì đây là vi phạm. Kiểm tra event delivery, L1 age, HTTP cache và replica lag. Không lấy “TTL 60 giây” làm câu trả lời cho mọi luồng hoặc để chứng minh đúng SLA.

### B. Giá hiển thị được dùng luôn tại checkout

Catalog cached `displayPrice=899000`, pricing authority vừa áp chương trình mới `price=929000`. Checkout đọc cached card và thu `899000` vì “khách đã nhìn thấy giá đó”.

**Quyết định:** Phân biệt **giá tham khảo** với **giá đã cam kết bằng quote/offer hợp lệ**. Checkout phải xác minh quote/expiry/policy, thông báo chênh lệch và yêu cầu xác nhận khi contract đòi. Không sử dụng display cache như authority. Nếu doanh nghiệp chủ đích giữ giá đã hứa, đó phải là một quote/offer được hệ thống có thẩm quyền chấp nhận, không phải tình cờ do cache stale.

### C. Tồn kho hiển thị còn 1 nhưng hai người cùng mua

Hai người đồng thời nhận cached `available=1` từ Redis. Một người mua thành công; người kia cũng cố đặt vì màn hình chưa refresh.

**Quyết định:** Cho phép **availability hint** cũ ở bước khám phá trong giới hạn, nhưng `reserve` phải kiểm tra/giảm tồn kho atomically tại nguồn. Người thứ hai nhận out-of-stock/conflict đúng contract, không phải oversell. Chỉ kéo TTL nhỏ hơn không giải quyết race tại điểm commit.

### D. Quyền phê duyệt bị thu hồi nhưng cache còn allow

Admin hủy quyền của U; Caffeine pod B chưa nhận sự kiện, vẫn giữ `canApprove=true`. U gửi action vào B.

**Quyết định:** Đây là rủi ro bảo mật, không được dùng cached allow cũ nếu policy yêu cầu revoke có hiệu lực tại commit. Kiểm tra policy authority hoặc một cơ chế revoke/fence với bảo đảm đủ mạnh, fail closed khi không xác minh được. TTL ngắn chỉ giảm cửa sổ, không tự thỏa invariant.

### E. Vừa cập nhật hồ sơ nhưng GET trả bản cũ

Client PUT địa chỉ và nhận `committedRevision=27`; request GET kế tiếp vào pod khác trả `revision=26`.

**Quyết định:** Vi phạm read-your-writes dù có thể toàn hệ thống chấp nhận eventual stale. Truyền minimum revision theo session, từ chối cache dưới 27, route primary/read model đủ mới hoặc trả retryable error theo deadline.

### F. Dashboard cho biết doanh thu “hôm nay” nhưng warehouse trễ 12 phút

Hợp đồng dashboard cho phép số liệu chậm tối đa 15 phút. ETL cập nhật theo batch, view chứa `asOf=09:48` trong khi người dùng mở lúc 10:00.

**Quyết định:** Có thể hiển thị với nhãn as-of và trạng thái “ước tính” khi đang trong giới hạn; không dùng snapshot này để chuyển tiền/đối soát. Nếu nguồn ngừng 2 giờ, áp **outage policy** riêng thay vì cho phép stale mãi chỉ vì dashboard luôn dùng cache.

### G. Danh sách ACTIVE sai sau SQL ngoài ORM

Một ETL thay `status` product C từ INACTIVE sang ACTIVE; cached query trước đó chứa [A,B], không có C. Worker chỉ evict entity ID C.

**Quyết định:** Stale membership ở query cache. Invalidate theo dataset/tenant epoch hoặc dependency scope đủ rộng, vì C không xuất hiện trong cached result trước đó. Test membership/order/count/pagination, không chỉ field từng ID.

### H. Redis có epoch mới nhưng loader đọc replica cũ

DB primary commit catalog rev42, Redis epoch đã là 42. Reader miss rồi nạp từ read replica còn rev41 và ghi result vào key epoch42.

**Quyết định:** Versioned key đúng chưa bảo đảm source snapshot mới. Nguồn loader phải đáp ứng minimum revision (đợi replica có deadline, route primary hoặc từ chối fill). Sau đó mới có ý nghĩa dùng epoch để ngăn stale writes.

### I. Negative cache 404 còn tồn tại sau CREATE

Một ID chưa có sản phẩm nên cache `Missing` trong 60 giây. Đúng lúc sau, hệ thống CREATE sản phẩm thành công, nhưng API ngay sau đó vẫn trả 404 từ cache âm.

**Quyết định:** Đối với CREATE, phải invalidate negative key và những list/search liên quan, hoặc đọc với min revision/read-your-writes. Đừng cache `Missing` nếu nguồn chỉ là replica lagging hoặc timeout; phân biệt NotFound có thẩm quyền, lỗi nguồn và lỗi quyền.

### J. Source hỏng, public landing page có bản cũ 4 phút

Landing page có soft TTL 30 giây, hard stale-if-error 5 phút đã được duyệt. Redis và DB báo lỗi; Caffeine giữ snapshot từ 4 phút trước.

**Quyết định:** Có thể cho degraded response với nhãn “dữ liệu có thể chưa cập nhật”, metric/alert và deadline refresh nếu nội dung công khai không nhạy. Sau mốc hard limit, không tiếp tục trả stale chỉ để giữ HTTP 200. Nếu cùng page có thông báo an toàn khẩn cấp hoặc policy mới, cần loại các field đó khỏi fallback stale.

### K. Shipping tracking hiển thị trạng thái cũ khi agent xử lý hoàn tiền

Timeline của kiện hàng trong UI chậm 3 phút. Agent nhìn thấy “đang vận chuyển” trong khi authority đã xác nhận giao thành công và yêu cầu hoàn tiền có điều kiện khác.

**Quyết định:** Timeline có thể là thông tin tham khảo với `lastUpdatedAt`, nhưng lệnh hoàn tiền phải kiểm tra state máy trạng thái, policy và idempotency ở nguồn trước khi commit. Không lấy snapshot cache làm điều kiện duy nhất cho refund.

### L. Caffeine L1 stale nhưng Redis L2 và DB đều mới

Pod A chứa rev76; writer invalidated Redis và Caffeine pod B sau COMMIT rev77, nhưng A bị mất Pub/Sub message. Request tới A vẫn hit rev76.

**Quyết định:** Cache nhiều tầng có chu kỳ hội tụ khác nhau. Dùng durable event/reconciliation, hard age, minimum revision ở reader và đo từng pod; không dùng “Redis đã xóa key” làm bằng chứng toàn bộ hệ thống đã mới.

### M. Đồng hồ server lệch làm snapshot age âm

Một node ghi `cachedAt` theo đồng hồ nhanh hơn pod đọc 20 giây. Policy gate dùng `now-cachedAt` và có thể nghĩ entry vẫn fresh trong tương lai.

**Quyết định:** Xử lý age âm như metadata không hợp lệ hoặc đo qua nguồn thời gian/monotonic clock phù hợp trong cùng process; cảnh báo clock skew. Đối với consistency liên nút, source revision/generation thường đáng tin hơn wall-clock đơn thuần. Không tự dùng timestamp từ người dùng làm căn cứ.

### N. CDC chậm nhưng tỉ lệ cache hit vẫn 99,8%

Khi ETL import thay đổi dữ liệu, connector CDC lag 90 giây; service trả list cũ từ Redis và hệ thống vẫn có p99 thấp.

**Quyết định:** Đo stale violations/commit-to-visible theo dataset scope. Nếu policy chỉ cho phép 30 giây, phải chuyển read path sang nguồn đủ mới/bypass cache hoặc degrade thay vì tối ưu hit. Một hệ thống nhanh nhưng trả dữ liệu không phù hợp là thất bại của hợp đồng.

### O. Read-your-writes chỉ cho người vừa ghi, người khác vẫn eventual

Người sửa tiêu đề nhận rev100 và GET ngay thấy rev100 nhờ min-revision token. Người khác trên pod khác vẫn thấy rev99 vài giây theo eventual consistency budget.

**Quyết định:** Điều này **có thể hợp lệ** nếu contract phân biệt read-your-writes của writer và commit-to-visible toàn hệ thống. Phải kiểm thử/đo cả hai, không gán nhãn “hệ thống nhất quán mạnh” chỉ vì người vừa ghi không nhìn thấy bản cũ.

### P. Đổi chính sách độ mới nhưng cache vẫn giữ TTL cũ

Trước đây policy cho phép dashboard snapshot 15 phút, hôm nay compliance yêu cầu 3 phút. Các Redis keys đã được ghi trước đó với TTL 15 phút vẫn còn.

**Quyết định:** Áp **gate mới tại reader** hoặc purge/epoch/migration trước khi tuyên bố policy mới có hiệu lực. Chỉ đổi config TTL cho những lần put tương lai chưa đủ. Cần đo policyVersion và tìm các entry còn vượt hard age mới.

## 20. Checklist lựa chọn dữ liệu được phép cũ theo từng luồng

### 20.1. Xác định đúng quyết định nghiệp vụ

- [ ] Vẽ luồng từ **xem** → **chọn** → **xác nhận** → **commit**; đánh dấu nơi cache chỉ là gợi ý và nơi nguồn phải có thẩm quyền.
- [ ] Phân loại từng field/projection thành tham khảo, bounded stale, read-your-writes, session-monotonic hoặc authoritative decision.
- [ ] Đã hỏi chủ nghiệp vụ **hậu quả** nếu dữ liệu chậm một thay đổi (UX, tiền, quyền, an toàn, pháp lý, vận hành).
- [ ] Không đưa giá cuối, tồn kho reservation, số dư, quyền duyệt, idempotency state vào nhóm best-effort chỉ vì đọc chúng thường xuyên.
- [ ] Có người duyệt policy và số liệu budget; các thời gian ví dụ không được coi là chuẩn cho mọi sản phẩm.

### 20.2. Freshness contract có thể kiểm thử

- [ ] Mỗi luồng ghi rõ source of truth, data scope, dependency, tenant/visibility và chủ sở hữu.
- [ ] Định nghĩa “cũ tối đa” theo **entry age**, **source snapshot age** hay **commit-to-visible**; không trộn các loại đồng hồ.
- [ ] Xác định minRevision, source generation và tính nhất quán của nhiều entity/bảng nếu có yêu cầu.
- [ ] Có chính sách read-your-writes/monotonic reads cho người vừa ghi, riêng với eventual visibility của người khác.
- [ ] Có chính sách riêng lúc **cache unavailable**, **source unavailable**, **replica lagging** và **invalidation lagging**.
- [ ] Với stale-if-error, có hard deadline, nhãn degraded và xử lý khi không còn snapshot được phép dùng.
- [ ] Negative cache chỉ lưu NotFound có thẩm quyền, scope/TTL phù hợp và invalidated khi CREATE/DELETE.
- [ ] Authorization được kiểm tra ở boundary chạy cho **cả hit lẫn miss**, không chỉ trong `@Cacheable` body.

### 20.3. Kiến trúc, key, TTL và invalidation

- [ ] Cache key chứa identity, tenant, locale, projection, auth scope, filter/sort và version/epoch khi ảnh hưởng kết quả.
- [ ] Cache value có metadata đáng tin (source revision/snapshot generation, optional `asOf`), không chỉ một `cachedAt` mới.
- [ ] TTL/eviction đúng chi phí và stale allowance; hiểu loader đọc replica stale có thể kéo dài thời gian dữ liệu cũ.
- [ ] Có dependency graph từ source changes đến entity/query/list/count/aggregate caches.
- [ ] Event invalidation/outbox/CDC phản ánh những commits thực tế, kể cả external ETL/SQL khi có.
- [ ] Consumer xử lý duplicate/out-of-order, retries và không làm giảm epoch khi event đến muộn.
- [ ] Đã xét stale repopulation từ reader load trước commit rồi put sau invalidate; có versioned key/fencing hoặc bounded stale đúng hợp đồng.
- [ ] Caffeine L1 mỗi JVM, Redis L2 và Hibernate/HTTP/CDN có policy hội tụ riêng; không nhầm xóa một tầng là tất cả đã mới.
- [ ] Old epochs có TTL/capacity cleanup; invalidation hàng loạt không gây source stampede mất kiểm soát.

### 20.4. Ghi nguồn và xử lý sự cố

- [ ] Checkout dùng quote authority và inventory reservation/conditional source write, không xác nhận từ cached display.
- [ ] Action security/permission check không fail-open thành allow khi nguồn không thể xác minh.
- [ ] Retry của mutation có idempotency theo request ID/transaction, không tạo side effects lặp khi timeout ambiguous.
- [ ] Có source bulkhead, deadline, retry budget và load shedding khi Redis/HTTP cache mất hiệu lực hàng loạt.
- [ ] Không biến Redis GET timeout, DB 500/timeout hoặc 403 thành authoritative NotFound.
- [ ] Sau DB commit, cache eviction failure được quan sát/repaired; không nói DB rollback nếu commit đã thành công.
- [ ] Các thay đổi policy/TTL mới xử lý entries cũ và cached versions đang còn tồn tại.

### 20.5. Kiểm thử, metric và vận hành

- [ ] Test policy gate bằng `Clock` cố định cho cache age/revision/clock skew.
- [ ] Test concurrent checkout/reservation với hai writers và một đơn vị tồn kho; không oversell.
- [ ] Test read-your-writes qua hai pods và minRevision; không phục vụ phiên bản thấp hơn.
- [ ] Test revoke permission/authority failure; không cho action dựa trên stale allow.
- [ ] Test cache fill muộn sau invalidation với barrier, không dựa vào sleep.
- [ ] Test CDC/invalidation lag, external SQL, replica lag, Caffeine L1 offline và browser/CDN TTL.
- [ ] Test cache GET error/fallback source overload và stale-if-error hard deadline.
- [ ] Theo dõi p95/p99, L1/L2 hit/miss, source QPS, event lag, snapshot age, stale violation và business invariant violations.
- [ ] Metrics có label cardinality hữu hạn; không chứa raw key, PII, token và thông tin riêng tư.
- [ ] Có runbook rollback, cache bypass, outbox/CDC replay và epoch reconciliation khi vượt freshness budget.

### 20.6. Bốn câu hỏi cuối trước khi phê duyệt

1. **Nếu bản cache này là của 30 giây trước, điều gì có thể sai?** Chỉ là nhãn UI hay có thể tạo lệnh nghiệp vụ trái invariant?
2. **Ai bảo đảm nguồn đúng hơn?** DB primary, quote/reservation authority, policy engine hay một read model có version/snapshot đáng tin?
3. **Nếu thay đổi không tới cache, khi nào hệ thống phát hiện và ngừng phục vụ bản cũ?** TTL, CDC lag, L1/HTTP cache và read-your-writes đã được tính chưa?
4. **Khi nguồn không xác minh được, hệ thống làm gì?** Trả stale có nhãn, fallback trong budget, retry, fail closed hay từ chối giao dịch?

**Ghi nhớ:** Trong DATA_CACHING, **độ cũ được phép là một quyết định của nghiệp vụ**, không phải giá trị TTL mặc định do framework cung cấp. Một bản sao có thể đủ tốt để **xem**, nhưng không đủ để **phê duyệt, giữ hàng hoặc thu tiền**. Hãy mô hình hóa freshness contract cho từng bước, bảo vệ điểm ghi bằng nguồn có thẩm quyền, dùng revision/epoch và invalidation để giảm stale, kiểm soát fallback khi cache gặp sự cố, rồi đo **tính đúng đắn, độ mới, độ trễ, tải nguồn và dung lượng** trên toàn tuyến.
