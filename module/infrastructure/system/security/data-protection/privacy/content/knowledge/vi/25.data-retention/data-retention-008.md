# Dữ liệu trong cache và search index

> **Chương:** Lưu trữ và thời hạn  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ mục đích, tối thiểu hóa thu thập, minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Những **bản sao dữ liệu cá nhân trong cache và search index**, thời hạn tồn tại của chúng, quyền truy cập, cách invalidation và xóa lan truyền, nguy cơ dữ liệu cũ xuất hiện lại khi đồng bộ/reindex/restore, cùng phương pháp kiểm chứng thực sự mà không khẳng định quá mức.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **cache** và **search index** là các kho dữ liệu cần quản trị privacy, dù thường được gọi là “lớp tăng tốc” hoặc “dữ liệu phát sinh”.
2. Phân biệt **TTL, cache eviction, invalidation, delete, index refresh, tombstone, compaction/segment merge, snapshot expiration và physical eradication**; biết giới hạn của từng trạng thái.
3. Lập bản đồ dữ liệu cá nhân đi qua **browser, service worker, CDN, application cache, Redis/distributed cache, search engine, replicas và snapshots**.
4. Xác định mục đích, row/field scope, retention, nguồn sự thật, owner và điều kiện xóa đối với từng lớp.
5. Thiết kế cache key, namespace, authorization và cache-control để hạn chế **lộ dữ liệu giữa người dùng, vai trò hoặc tenant**.
6. Thiết kế search index dùng **field allowlist, tenant/subject scope, filter đúng quyền, hạn dữ liệu nhạy cảm**, và biết rằng ẩn ở UI không thay bảo vệ index.
7. Xây luồng **sửa/xóa/rút quyền → outbox/CDC/event → invalidation/delete → đối soát**, xử lý retry, DLQ, event đến muộn và quyền thay đổi.
8. Ngăn dữ liệu đã xóa hoặc hết hạn **hồi sinh** qua reindex, stale cache refill, replay hoặc restore snapshot.
9. Kiểm tra yêu cầu quyền dữ liệu, withdrawal, legal hold và retention theo từng mục đích, không xóa tùy tiện dữ liệu còn nghĩa vụ lưu hoặc giữ lại vô hạn do một cache.
10. Thiết lập audit, SLO nội bộ, test và tình huống thực hành cho hệ thống SaaS học trực tuyến.

## 1. Một học viên đã đổi tên nhưng tìm kiếm vẫn hiện tên cũ

Nền tảng học trực tuyến giả định **LearningHub** cho học viên sửa tên hiển thị. Học viên A đổi từ tên cũ sang tên mới. API hồ sơ đọc từ database chính đã trả đúng tên mới, nhưng:

- Thanh tìm kiếm giảng viên vẫn gợi ý **tên cũ** của A.
- Một trang danh sách lớp lấy từ cache trả email cũ.
- Công cụ hỗ trợ đọc cache ứng dụng vẫn hiển thị số điện thoại vừa được gỡ khỏi profile.
- Search index chứa bản ghi từ trước khi cập nhật.
- Search snapshot và một job reindex còn khả năng khôi phục bản cũ.
- CDN đang cache ảnh hoặc chứng chỉ có metadata chứa tên trước đây.

Nhóm phát triển nói: “Chờ TTL là tự hết”. Câu trả lời này chỉ có thể đúng **trong phạm vi cache có TTL và cơ chế đọc chính xác như đã giả định**. Nó không chứng minh:

- Search index đã xử lý sự kiện sửa;
- dữ liệu cũ không tiếp tục hiện trong autocomplete;
- hệ thống không có cache khác với TTL dài hơn;
- không có người dùng đang giữ response cũ trên thiết bị;
- dữ liệu đã được xóa khỏi mọi snapshot và backup;
- event cũ không tái tạo bản ghi sau khi TTL hết.

> **Điểm chính:** Cache và search index phải được xem là **những đích xử lý dữ liệu riêng trong vòng đời privacy**. Sửa/xóa dữ liệu ở nguồn chính là bước cần thiết nhưng chưa đủ để kết luận mọi bản sao đã phù hợp với quyết định mới.

## 2. Cache và search index khác nhau thế nào?

### 2.1. Cache

**Cache** lưu kết quả hoặc dữ liệu nhằm giảm thời gian phản hồi, chi phí truy vấn hoặc phụ thuộc vào một service. Cache có thể nằm trong RAM, ổ đĩa, browser, CDN, key-value store hoặc bên thứ ba.

Ví dụ:

- HTML/JSON của dashboard tiến độ.
- Hồ sơ học viên đã serialize.
- Kết quả truy vấn các khóa học.
- Session và quyền đăng nhập.
- Ảnh đại diện, chứng chỉ PDF.
- Kết quả tính điểm hoặc báo cáo.

Cache có thể bị loại do **TTL, giới hạn bộ nhớ, thay đổi dữ liệu, lệnh purge hoặc sự kiện ứng dụng**. Không phải mọi cache đều có TTL được bảo đảm và không phải mọi eviction đều tương đương xóa an toàn ở các lớp thấp hơn.

### 2.2. Search index

**Search index** tổ chức dữ liệu để tìm kiếm, lọc, sắp xếp, autocomplete và thống kê nhanh, có thể dùng các cấu trúc như inverted index, postings, doc values, stored fields, segments và replica. Một document index thường là **bản sao hoặc biểu diễn dẫn xuất** của dữ liệu nghiệp vụ.

Ví dụ search document:

~~~json
{
  "tenant_ref": "school-a",
  "learner_ref": "learner-24",
  "display_name": "Ví dụ Học viên",
  "course_refs": ["course-101"],
  "completion_status": "IN_PROGRESS",
  "last_activity_period": "2026-11"
}
~~~

Đây là dữ liệu giả cho học tập. Mặc dù chỉ có các trường trên, document vẫn có thể là **dữ liệu cá nhân** vì `learner_ref` hoặc tổ hợp thuộc tính có thể liên kết một người.

### 2.3. Những khác biệt quan trọng

| Chiều so sánh | Cache | Search index |
| --- | --- | --- |
| Mục đích chính | Tăng tốc truy xuất/kết quả | Tìm kiếm, autocomplete, filter, ranking/aggregate |
| Tính chất | Có thể là dữ liệu thô hoặc response hoàn chỉnh | Document, field đã phân tích và cấu trúc phục vụ tìm kiếm |
| Độ mới | Có thể stale theo TTL/invalidation | Có thể có độ trễ indexing/refresh/replication |
| Tác vụ cập nhật | Invalidate, overwrite, refresh entry | Index/update/delete document và refresh tìm kiếm |
| Cơ chế giữ | TTL, eviction, persistence, snapshots | Lifecycle index, update/delete, snapshot/backup, segment mechanics |
| Rủi ro đặc thù | Cache poisoning, key collision, cross-user response | Autocomplete, count/facet, stored fields, search disclosure, reindex |
| Kiểm tra quyền | Khi cache lookup và/hoặc phục vụ response | Khi query/search, truy cập document và index admin |
| Xóa dữ liệu | Xóa entry + bản sao/persistence liên quan | Xóa document + bản sao/snapshot/nguồn reindex liên quan |
| Nguy cơ hồi sinh | Cache refill từ nguồn stale | Reindex/CDC/replay từ nguồn cũ |

**Không phải cache nào cũng dùng Redis; không phải search engine nào cũng dùng Elasticsearch/OpenSearch.** Các nguyên tắc chung vẫn áp dụng nhưng câu lệnh, thời gian refresh và khả năng xóa phải đối chiếu phiên bản/cấu hình sản phẩm thực tế.

## 3. Vì sao bản sao “chỉ để tối ưu” vẫn là dữ liệu cá nhân?

Một bản sao có thể là dữ liệu cá nhân nếu nó chứa **định danh trực tiếp, mã có thể liên kết, đặc điểm hành vi hoặc tổ hợp có thể nhận diện**. Việc nó nằm trong cache hoặc index không đổi bản chất ấy.

### 3.1. Các ví dụ dễ bị xem nhẹ

- Cache key `user:email@example.test:progress` tiết lộ email ngay trong tên key.
- Redis value chứa `internal_support_note` dù UI chỉ cần trạng thái khóa học.
- CDN access log ghi IP và đường dẫn chứng chỉ của học viên.
- Search index có tên, lớp và điểm số.
- Gợi ý `did-you-mean` làm lộ tên người học ngoài quyền.
- Query log lưu nội dung người dùng tìm kiếm tên một học viên.
- Search click analytics lưu liên kết giữa người tìm và người được tìm.
- Index có trường `deleted=false` và `tenant_id`, nhưng một query bỏ filter làm lộ bản ghi.

### 3.2. Dữ liệu dẫn xuất không tự mất tính cá nhân

Tokenize, stem, hash, normalize hay tạo vector embedding từ dữ liệu học viên **không tự chứng minh đã ẩn danh**. Những cấu trúc đó có thể hỗ trợ truy hồi hoặc suy luận về cá nhân và cần đánh giá theo khả năng liên kết thực tế.

### 3.3. “Chúng tôi không dùng làm nguồn sự thật” không phải ngoại lệ

Một dữ liệu còn đọc được, phục vụ response hoặc có thể khôi phục từ snapshot vẫn cần quản trị **mục đích, thời hạn, quyền và kết thúc xử lý** trong phạm vi áp dụng.

## 4. Storage limitation áp dụng ra sao cho cache và index?

**Storage limitation** yêu cầu không giữ dữ liệu cá nhân ở dạng cho phép nhận diện **lâu hơn mức cần thiết cho mục đích xử lý**, theo luật và điều kiện áp dụng. Trong GDPR, Điều 5(1)(e) là nguyên tắc tham khảo trực tiếp; có các điều kiện riêng cho một số trường hợp giữ lâu hơn, cần xem chính xác theo hoạt động.

Đối với cache/index, cần trả lời:

1. **Mục đích:** cache nhằm tăng tốc chức năng nào? Index phục vụ tìm kiếm nghiệp vụ nào?
2. **Phạm vi dữ liệu:** có cần full entity hay chỉ một field set tối thiểu?
3. **Mối liên hệ với nguồn:** nguồn thật và authoritative decision nằm ở đâu?
4. **Thời gian cần thiết:** entry/document nên sống bao lâu và cập nhật theo trigger nào?
5. **Quyền:** ai được đọc/search, theo tenant, lớp, case và vai trò nào?
6. **Sự kiện thay đổi:** đổi tên, xóa tài khoản, rút consent, mất assignment, legal hold, hết mục đích.
7. **Tác vụ kết thúc:** invalidate, purge, delete document, giảm dữ liệu, xóa index generation hoặc quy trình khác?
8. **Bản sao:** replicas, snapshots, cache persistence, CDN, browser, vendor.
9. **Bằng chứng:** đo/kiểm tra end action thế nào, với phạm vi nào?

### 4.1. TTL là công cụ, không phải chính sách retention

Một cache có TTL 24 giờ có thể là quyết định hợp lý **nếu được duyệt cho mục đích và rủi ro cụ thể**, nhưng không có thời hạn “24 giờ” phổ quát. Nếu học viên thay email hoặc quyền bị thu hồi, chờ TTL có thể không phù hợp; cần **invalidation theo sự kiện** hoặc kiểm tra quyền tại điểm đọc.

### 4.2. Index có thể cần tồn tại lâu hơn một cache entry

Search document phục vụ khóa học còn hoạt động có thể được giữ khi vẫn cần. Khi khóa học kết thúc hoặc hồ sơ mất mục đích, cần đánh giá **giảm field, bỏ khỏi tìm kiếm, xóa document hoặc chuyển xử lý hạn chế** thay vì chỉ chờ index rollover.

### 4.3. Khả năng tìm thấy là rủi ro riêng

Một bản ghi trong DB giới hạn qua authorization có thể khó lộ. Nếu nó bị đưa vào search index có autocomplete, một người có thể phát hiện **sự tồn tại** của học viên hoặc trạng thái nhạy cảm. Storage limitation kết hợp **purpose, minimization và authorization** để hạn chế khả năng ấy.

## 5. Data map: từ nguồn đến từng bản cache và search

~~~mermaid
flowchart LR
    USER["Người học / Giảng viên / Support"] --> API["API có Authorization"]
    API --> PRIMARY[("Hồ sơ / Tiến độ<br/>Database nguồn")]
    PRIMARY --> OUTBOX["Change Events / Outbox"]
    OUTBOX --> BUS["Broker / Retry / DLQ"]
    BUS --> SEARCH[("Search Index<br/>Primary + Replicas")]
    BUS --> CACHE["Invalidation Consumer"]
    API --> APP[("Application / Redis Cache")]
    API --> CDN["CDN / Edge Cache"]
    USER --> BROWSER[("Browser / Service Worker<br/>Local Cache")]
    APP --> API
    CACHE --> APP
    CACHE --> CDN
    SEARCH --> API
    PRIMARY --> BACKUP[("DB Backup / Snapshots")]
    SEARCH --> SNAP[("Search Snapshots")]
    APP --> PERSIST[("Cache Persistence / Snapshots")]
    POL["Retention + Rights Policy"] --> DEL["Deletion / Reconciliation Orchestrator"]
    DEL --> PRIMARY
    DEL --> APP
    DEL --> SEARCH
    DEL --> CDN
    DEL --> BUS
    DEL --> AUD[("Minimal Audit + Exceptions")]
    SNAP --> REST["Restore / Reindex Controls"]
    BACKUP --> REST
    REST --> POL
~~~

Sơ đồ là **bản đồ logic**; không khẳng định mọi hệ thống dùng cùng một thành phần. Các đường từ thiết bị người dùng và vendor phải được bổ sung theo data map thực tế.

### 5.1. Bốn lớp luôn cần kiểm kê

**Lớp lưu:** cache store, document index, replicas, snapshots, data files.  
**Lớp truyền:** outbox, CDC, event broker, DLQ, API batch, ETL.  
**Lớp phục vụ:** REST, GraphQL, search, autocomplete, dashboard, export, CDN.  
**Lớp quản trị:** job xóa, log, policy, vendor console, backup/restore.

### 5.2. Hỏi “bản sao được tạo khi nào?”

Cache thường xuất hiện khi một request đầu tiên đọc dữ liệu. Search index có thể xuất hiện qua backfill hoặc reindex. Một số bản sao chỉ được tạo sau **các sự kiện hiếm** như failover hoặc report export; vẫn cần vào inventory.

### 5.3. Không chỉ kiểm path thành công

Dữ liệu có thể được sao chép vào **error logs, traces, dead-letter messages và debug snapshots** khi luồng bình thường thất bại. Retention schedule phải bao phủ cả các lớp này.

## 6. Các loại cache và điểm kiểm soát của chúng

| Lớp | Ví dụ | Rủi ro privacy | Kiểm soát cần có |
| --- | --- | --- | --- |
| Browser HTTP cache | Response `/me/profile` | Thiết bị dùng chung, tài khoản khác đọc bản cũ | Cache-Control phù hợp, không cache dữ liệu nhạy cảm ngoài thiết kế |
| Service worker | Offline progress | Dữ liệu tồn sau logout/đổi tài khoản | Namespace per account, cleanup/logout, offline policy |
| Local storage/IndexedDB | Draft, offline course | Giữ dữ liệu qua phiên và thiết bị | Retention/clear strategy, encryption khi phù hợp |
| CDN/reverse proxy | JSON hoặc file chứng chỉ | Phân phối response người này cho người khác | Private/no-store theo nội dung, Vary/key và auth đúng |
| API/application cache | DTO profile/progress | Key không mang tenant/role, stale permissions | Scoped key, TTL, event invalidation |
| Redis/memcached | Session, authorization decisions | Quyền cũ còn hiệu lực, PII trong key/value | TTL/invalidation/revalidation, access control |
| Query cache | Kết quả DB/BI | Tổng hợp ngoài scope, dùng data cũ | Scope đúng, invalidate và kiểm soát aggregate |
| Search result cache | Danh sách tìm, facet, count | Kết quả user khác, stale delete | Scope query, invalidation theo index/policy |
| Image/media cache | Avatar, thumbnail, certificate | File cũ còn tìm được | Storage lifecycle, cache purge, recipient controls |
| Vendor/client SDK cache | Events buffer, telemetry | Event thu từ mục đích đã chấm dứt được gửi muộn | Purpose gating, buffer deletion và consumer validation |

**Bảng là phân loại chức năng**, không phải khẳng định mỗi sản phẩm có cùng cache semantics.

### 6.1. Cache dữ liệu riêng khác cache tài nguyên công khai

Có thể cache catalog khóa học công khai theo CDN, nhưng response chứa **điểm, email hoặc ghi chú học viên** cần chính sách riêng. “Cùng endpoint domain” không tạo cùng phạm vi công khai.

### 6.2. Dữ liệu của nhân viên cũng cần quản trị

Session của support agent, audit metadata và cache quyền admin có thể liên quan người lao động và cho phép truy cập học viên. Cần bảo vệ cả quyền riêng tư của nhân viên lẫn người học.

## 7. Cache key: rò thông tin và trộn quyền giữa người dùng

### 7.1. Ví dụ key nguy hiểm

~~~text
progress:{course_id}
profile:{learner_id}
report:{tenant_id}
user:{email}:last_login
~~~

Nếu response phụ thuộc **người gọi, tenant, quyền hoặc thời điểm**, một key quá chung có thể phục vụ dữ liệu của người khác. Key chứa email/số điện thoại cũng tiết lộ định danh trong dashboard Redis, log hoặc monitoring.

### 7.2. Nguyên tắc tạo key

Một key có thể cần những yếu tố đã xác minh:

- Service và schema/cache version.
- Tenant được xác nhận ở server.
- Resource identifier không chứa PII trực tiếp.
- Loại view/field set.
- Quyền hoặc authorization scope khi cache response phụ thuộc quyền.
- Purpose hoặc trạng thái dữ liệu khi phù hợp.
- Data/policy version để invalidation.

~~~text
cache_key = hash(
    service,
    verified_tenant,
    resource_reference,
    approved_view_id,
    policy_version,
    effective_scope_version
)
~~~

Đây là **mô hình**. Chỉ đưa thêm scope vào key không bảo đảm an toàn nếu hệ thống vẫn **không kiểm tra quyền ở thời điểm đọc**.

### 7.3. Cache dữ liệu thô hay cache response?

**Cache response đã project** có lợi về hiệu năng, nhưng mỗi role/tenant có field allowlist khác nhau. Nếu dùng cache chung, phải bảo đảm key và invalidation bao gồm **sự khác nhau về quyền**.

**Cache dữ liệu nguồn** có thể dùng chung nội bộ, nhưng phải lưu ở vùng có quyền hẹp và **authorize/project lại** trước khi trả; đừng để cache trở thành đường bypass các kiểm tra DB/API.

### 7.4. Một key hợp lệ hôm qua có thể sai hôm nay

Giảng viên T mất quyền lớp CLASS-7 nhưng cache response T đã xem còn tồn. Nếu API chỉ kiểm tra “cache hit” rồi trả data, quyền bị thu hồi không hiệu lực. Cần kiểm tra quyền hiện hành hoặc bảo đảm cơ chế invalidation theo quan hệ quyền đáp ứng rủi ro đã xác định.

## 8. TTL, eviction, expiration và invalidation khác nhau

| Thuật ngữ | Điều thường xảy ra | Không được tự kết luận |
| --- | --- | --- |
| **TTL** | Entry hết thời gian hiệu lực theo cơ chế cache | Mọi bản sao đã bị xóa vật lý ngay lập tức |
| **Eviction** | Cache loại entry vì bộ nhớ/thuật toán | Có policy retention đầy đủ |
| **Lazy expiration** | Entry hết hạn được xử lý khi truy cập/cleanup | Byte biến mất tại đúng thời khắc hết hạn |
| **Proactive expiration** | Job/nền dọn entry quá hạn | Backup/persistence cũng hết ngay |
| **Invalidate** | Đánh dấu kết quả không còn được dùng hoặc xóa key | Nguồn, index và browser cache đã được sửa |
| **Overwrite** | Thay giá trị entry | Giá trị cũ không còn trong snapshot/log |
| **Purge** | Yêu cầu loại bản sao theo API của hệ thống | Mọi edge, thiết bị và bản đã tải đều được thu hồi |
| **Reauthorize** | Kiểm tra quyền trước khi trả | Dữ liệu cached tự hết retention |

### 8.1. TTL không tự đáp ứng quyền sửa/xóa

Nếu người dùng đổi tên ngay, không nên hiển thị tên cũ kéo dài chỉ vì response có TTL dài nếu chức năng/luật yêu cầu cập nhật phù hợp. Có thể **invalidate theo sự kiện** và dùng TTL như lớp dự phòng.

### 8.2. Không dùng chỉ một đồng hồ

Mỗi dữ liệu có thể có:

- `created_at`.
- `source_updated_at`.
- `cached_at`.
- `expires_at`.
- `last_read_at`.
- `policy_version`.

Không lấy `last_read_at` làm cơ sở gia hạn vô hạn khi mục đích chỉ cần giữ theo event gốc. “Sliding expiration” phải có lý do và giới hạn tương ứng.

### 8.3. Expired entry có thể vẫn ở persistence

Một số cache engine có thể ghi snapshot hoặc append-only log chứa giá trị cũ. Xóa key ở memory chưa đủ để kết luận các bản sao backup/persistence đã được xử lý; cần kiểm tra chính sách thực tế.

## 9. HTTP cache-control cho dữ liệu cá nhân

HTTP header giúp hướng dẫn cache của browser/intermediary, nhưng không thay authentication, authorization hay quản trị dữ liệu ngoài browser.

### 9.1. Minh họa response nhạy cảm

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Authorization

{
  "course_id": "course-101",
  "completion_status": "COMPLETED"
}
~~~

Đây chỉ là ví dụ. `Cache-Control: no-store` được dùng khi không muốn lưu response trong các cache tuân thủ cơ chế HTTP; nó **không xóa dữ liệu đã tồn tại từ trước**, không ngăn screenshot/download, và không bảo đảm mọi client custom tuân thủ.

### 9.2. Các directive cần hiểu

| Directive/khái niệm | Công dụng khái quát | Cảnh báo |
| --- | --- | --- |
| `no-store` | Yêu cầu cache tuân thủ không lưu response/request theo ngữ nghĩa HTTP | Không phải lệnh purge mọi bản copy đã có |
| `private` | Chỉ cho phép cache riêng tư theo quy tắc HTTP, không cho shared cache lưu response theo phạm vi đó | Không có nghĩa dữ liệu “không bao giờ ghi trên thiết bị” |
| `no-cache` | Cache có thể lưu nhưng cần revalidate trước khi dùng lại theo semantics | **Không đồng nghĩa no-store** |
| `max-age` | Thời gian response được xem là còn mới | Không thay chính sách xóa bên dưới |
| `s-maxage` | Thời gian cho shared cache theo ngữ nghĩa HTTP | Nguy hiểm nếu áp sai cho response cá nhân |
| `Vary` | Xác định header ảnh hưởng lựa chọn biến thể cache | Có giới hạn; không thay authorization |
| ETag/conditional request | Hỗ trợ kiểm tra dữ liệu đổi | ETag hay metadata cũng cần xem rủi ro |

### 9.3. Đừng gắn một header chung cho mọi endpoint

Tài nguyên công khai có thể cần caching dài; hồ sơ cá nhân hoặc token cần chính sách khác. Cần **phân loại endpoint theo data category và action**, không dùng `max-age=3600` cho toàn domain vì tối ưu hiệu năng.

### 9.4. Kiểm thử proxy và CDN thật

Một test response có header đúng không tự bảo đảm CDN đã cấu hình cache bypass/private đúng. Kiểm tra **cache key, status hit/miss, purge, cookies/headers, edge logging và quyền** trong môi trường tương đương production.

## 10. Redis và cache phân tán: ví dụ kỹ thuật

Redis là một lựa chọn phổ biến cho key-value cache. Ví dụ sau minh họa TTL và invalidation; cú pháp/sự bảo đảm phụ thuộc phiên bản, mode cluster/persistence và cách triển khai.

### 10.1. Đặt entry có thời hạn

~~~text
SET learner-view:example-key "approved-serialized-view" EX 600
TTL learner-view:example-key
~~~

`EX 600` chỉ là **con số minh họa để giải thích thao tác**, không phải retention policy được đề xuất. Trong thực tế cần lấy thời hạn từ cấu hình/chính sách đã duyệt và xét loại dữ liệu, quyền, khả năng cập nhật.

### 10.2. Invalidation khi đổi dữ liệu

~~~text
DEL learner-view:example-key
~~~

Lệnh `DEL` loại key khỏi không gian key hiện hành theo semantics Redis, nhưng không tự chứng minh các **snapshot, persistence, replicas, client caches hoặc log** đã xóa toàn bộ thông tin.

### 10.3. Kiểm tra những trạng thái khác

- Redis dùng memory-only hay RDB/AOF persistence?
- Có replica/sentinel/cluster hoặc backup không?
- Dữ liệu đã bị evict có còn trong snapshot không?
- Key/value có PII trực tiếp không?
- Ai có quyền `SCAN`, dump hoặc truy cập console?
- Key không có TTL có được nhận diện và review?
- Eviction policy có làm kết quả thay đổi khác kỳ vọng?
- Có app layer cache khác nằm trước Redis?
- Dữ liệu có được tái tạo từ nguồn cũ qua cache miss không?

### 10.4. Tránh liệt kê/xóa hàng loạt trên pattern ở production mà không kiểm soát

Xóa theo prefix qua thao tác quét keys cần đánh giá hiệu năng, concurrency, quyền và nguy cơ xóa sai tenant. Nên dùng **namespaced keys, version/generation, event-driven invalidation hoặc index key thuộc phạm vi** phù hợp với kiến trúc.

## 11. Browser, offline cache và Service Worker

Trên mobile/web, dữ liệu có thể nằm ngoài máy chủ trong **browser cache, Cache Storage, IndexedDB, local/session storage hoặc bộ nhớ ứng dụng**.

### 11.1. Những tình huống privacy điển hình

- Học viên A logout, học viên B đăng nhập trên cùng thiết bị, offline screen vẫn hiện dữ liệu A.
- Chứng chỉ của A được lưu dưới URL không gắn owner.
- Service worker dùng cache-first cho `/api/me/progress` và không kiểm tra session.
- Local storage giữ email và token cũ sau đóng tài khoản.
- Sự kiện analytics buffered khi offline rồi gửi sau khi người dùng rút lựa chọn.
- PWA update không migrate/clear cache schema cũ.

### 11.2. Thiết kế cần cân bằng offline và privacy

Có thể có nhu cầu hợp lệ cho **offline learning**, nhưng cần:

- Mục đích và dữ liệu tối thiểu cho offline.
- Namespace theo account/tenant và thiết bị.
- Authentication/authorization khi mở dữ liệu nhạy cảm theo khả năng sản phẩm.
- Thời gian lưu hoặc điều kiện hết hiệu lực rõ.
- Cleanup khi logout, đổi account, thu hồi quyền hoặc hủy offline.
- Bảo vệ dữ liệu trên thiết bị theo threat model.
- Trình bày trung thực giới hạn nếu thiết bị không online để nhận lệnh xóa ngay.

### 11.3. Không hứa xóa tức thời trên thiết bị offline

Server có thể ghi nhận yêu cầu xóa và chặn đồng bộ, nhưng một thiết bị lâu không kết nối vẫn có bản local. Thiết kế cần có **expiry local, kiểm tra trạng thái ở lần online kế tiếp và chính sách bảo vệ thiết bị**; nêu giới hạn có căn cứ khi phản hồi.

## 12. CDN, edge cache và nguy cơ rò qua shared cache

CDN có thể phân phối dữ liệu qua nhiều edge và phục vụ các request cùng URL. Nếu không tách nội dung công khai và nội dung cá nhân, một response có thể bị cache và trả sai người.

### 12.1. Các lỗi phổ biến

- Response cá nhân bị cấu hình `public`.
- Cache key chỉ dựa vào URL nhưng URL không phản ánh user/tenant.
- CDN không chuyển hoặc không xét header cần thiết.
- Query string chứa user ID nhưng có thể đoán và endpoint thiếu authorization.
- CDN cache file export từ link có token và có log truy cập.
- Purge một URL nhưng bản khác còn theo query/version.
- Cache ở edge khác hoặc browser vẫn giữ artifact.

### 12.2. Phương án kiểm soát

- Tránh cache response nhạy cảm ở shared cache khi không có thiết kế phân quyền chặt.
- Đặt cache-control theo resource.
- Bảo đảm API kiểm tra quyền không bị bỏ qua vì cache hit.
- Hạn dữ liệu cá nhân trong URL, filename, header/log.
- Gắn purge/invalidation với thay đổi quyền và dữ liệu.
- Kiểm tra multi-region/edge, stale response và error path.
- Xem nơi lưu và thời hạn CDN logs/cache khi có nghĩa vụ.

### 12.3. “Purge success” không phải mọi người đều mất bản tải

Một file đã được người nhận tải xuống, xem preview hoặc lưu offline không thể tự thu hồi bằng CDN purge. **Phân biệt purge điểm phục vụ với deletion toàn bộ các bản copy**.

## 13. Search index: document không chỉ là JSON hiện ra trong API

Các search engine như **Lucene-based search** có thể tổ chức nội dung thành nhiều cấu trúc. Việc xóa một document khỏi kết quả tìm kiếm có thể **không đồng nghĩa các byte liên quan biến mất ngay lập tức khỏi mọi segment, replica hoặc snapshot**.

### 13.1. Các lớp nội dung có thể tồn tại

| Cấu trúc | Công dụng | Điều cần đánh giá |
| --- | --- | --- |
| Stored fields / `_source` tương đương | Trả tài liệu/giá trị cho ứng dụng | Có chứa field nhạy cảm không cần cho search không? |
| Inverted index/postings | Tìm từ/giá trị trong documents | Field nhạy cảm có bị index dù không trả trực tiếp không? |
| Doc values | Filter/sort/aggregation | Có lộ thông tin qua sort/facet/count không? |
| Term dictionary | Tra cứu tokens phục vụ search | Dữ liệu định danh có bị tokenize không cần thiết không? |
| Replicas/shards | Sẵn sàng và truy vấn phân tán | Cần lan truyền update/delete và kiểm tra quyền. |
| Segments | Cấu trúc lưu vật lý trong engine | Delete có thể được đánh dấu trước khi segment được hợp nhất/xử lý theo engine. |
| Translog/WAL tương đương | Phục hồi hoạt động gần đây | Có retention/bản sao riêng; kiểm tra theo sản phẩm. |
| Snapshots/backups | Khôi phục index | Có thể giữ trạng thái trước khi delete. |
| Search cache/result cache | Tăng tốc query | Có thể trả dữ liệu stale hoặc ngoài scope khi key/policy sai. |
| Reindex pipeline | Xây lại document từ nguồn | Có thể hồi sinh dữ liệu nếu nguồn/điều kiện đã lỗi thời. |

Các tên cấu trúc trên **không áp dụng nguyên xi cho mọi search engine**. Cần đọc tài liệu phiên bản thực tế về deletion, refresh, merge, snapshot và persistence.

### 13.2. “Không trả field” khác “không lưu field”

Một ứng dụng có thể lọc `staff_private_note` ở JSON output nhưng vẫn lưu nó trong `_source`/stored fields của index. Admin, snapshot hoặc một endpoint khác có thể đọc được. Nguyên tắc minimization khuyến khích **không index/store dữ liệu không phục vụ mục đích tìm kiếm**.

### 13.3. Một document có nhiều đường dùng

Ngoài tìm kiếm chi tiết, index có thể phục vụ:

- Autocomplete, suggest.
- Facets/aggregations.
- Sorting và filter.
- Related content, ranking.
- Search highlight/snippets.
- Export hoặc BI connectors.
- Search logs và personalized query history.

Mỗi use case có **quyền, trường dữ liệu và retention** cần đánh giá riêng.

## 14. Thiết kế schema search theo mục đích, không sao chép nguyên entity

### 14.1. Cách nguy hiểm

~~~text
indexDocument = JSON.serializeEntireLearnerEntity(databaseRow)
searchEngine.upsert(indexDocument)
~~~

Nếu entity sau này thêm email xác minh, private note hoặc trường nhạy cảm, index có thể bắt đầu lưu các field ấy mà không có review.

### 14.2. Document tối thiểu theo use case

Ví dụ tìm học viên trong **lớp được phân công**:

~~~json
{
  "tenant_ref": "school-a",
  "class_ref": "class-7",
  "learner_ref": "learner-24",
  "display_name": "Người học minh họa",
  "enrollment_state": "ACTIVE",
  "search_schema_version": "2.0",
  "source_revision": 18
}
~~~

Cần kiểm tra xem tên thật có cần cho người dùng đó không, có cách dùng ID/biệt danh không, và **ai được tìm**. Field có `tenant_ref` chưa đủ bảo vệ nếu query không kiểm tra đúng quan hệ lớp.

### 14.3. Dùng allowlist cả khi đọc và ghi

- **Write allowlist:** chỉ những field được duyệt mới đi vào index.
- **Index mapping:** xác định trường nào được search, filter, sort, stored.
- **Read projection:** chỉ trả những field người gọi được phép.
- **Query authorization:** mọi request đều được kiểm tra row/tenant/relationship.
- **Data-classification review:** bổ sung field mới phải qua review mục đích và retention.

### 14.4. Full-text có thể lộ nội dung ngoài dự định

Nếu Support cần tìm theo mã lỗi nhưng engine còn index full nội dung ticket chứa email/ghi chú riêng, kết quả search có thể tiết lộ nội dung cho role không phù hợp. Có thể **tách index theo purpose/data category**, index ít field hơn hoặc giới hạn truy vấn ở service có quyền.

## 15. Quyền truy cập tìm kiếm: kiểm tra trên cả kết quả và gợi ý

Search index có thể dùng chung cho nhiều tenant và role; một query thiếu filter có thể trả dữ liệu ngoài phạm vi.

### 15.1. Mô hình kiểm tra

~~~text
function searchLearners(actor, query, classRef):
    authContext = requireCurrentAuthenticatedActor(actor)
    verifiedScope = resolveClassesAssignedToActor(authContext)

    if classRef not in verifiedScope:
        return NOT_AUTHORIZED

    result = searchEngine.query(
        tenant = authContext.verifiedTenant,
        class = classRef,
        term = validateSearchTerm(query),
        fieldSet = approvedInstructorSearchFields
    )

    return projectAndRecheckIfRequired(result, authContext)
~~~

Trong hệ thống thật cần xác định **authorization có được enforce tại search layer hay ở service**, cách cập nhật assignment và xử lý index lag. Không tin `tenant_id`, `role` hoặc `class_id` do client tự khai là bằng chứng quyền.

### 15.2. Gợi ý cũng là tiết lộ

Một endpoint `/autocomplete?q=Lan` có thể làm lộ tên người học, lớp tham gia, tài khoản có tồn tại hay không. Nó cần kiểm tra quyền **tương đương với loại thông tin mà nó tiết lộ**, không được bỏ qua chỉ vì trả tối đa mười ký tự.

### 15.3. Filter và sort có thể tiết lộ field bị ẩn

Người dùng không được xem `score` nhưng có thể tìm người học với `score > 95`, hoặc sort theo `risk_label`. Việc đó có thể lộ thông tin suy luận. **Quyền đối với filter/sort/aggregate** phải được xem cùng field policy.

### 15.4. Cache kết quả search theo scope

Nếu search response cache dùng chung cho các role, có thể trả kết quả của admin cho người học thường. Policy, role, tenant và assignment cần được xem khi chọn cache key và khi phục vụ kết quả.

## 16. Autocomplete, facets, count và nguy cơ nhận diện lại

Khi hồ sơ được xóa khỏi kết quả chi tiết, vẫn có thể rò qua các API phụ.

| Đường rò | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Autocomplete** | Tên đã xóa còn trong suggest dictionary | Regenerate/invalidate suggestions đúng scope |
| **Facet counts** | Một lớp chỉ một người thuộc loại nhạy cảm | Kiểm soát nhóm nhỏ và aggregate |
| **Total hits** | Search trả 1 kết quả dù detail bị chặn | Áp row filter trước count, lỗi nhất quán |
| **Snippets/highlight** | Nội dung note bị trích trong preview | Field allowlist, tắt/giới hạn highlight |
| **Spell correction** | Gợi ý truy vấn chứa tên riêng đã bị xóa | Kiểm soát dữ liệu đầu vào suggest corpus |
| **Ranking** | Sắp xếp theo score bí mật tạo tín hiệu | Giới hạn features/fields và quyền sort |
| **Search analytics** | Log truy vấn tên người học vẫn lưu dài | Retention riêng cho query logs |
| **Cached reports** | Dashboard cũ giữ danh sách/mức điểm | Invalidation, scope, TTL và storage lifecycle |

### 16.1. Không coi “bỏ email” là ẩn danh

Một facet về khóa học hiếm hoặc một lớp nhỏ vẫn có thể cho phép nhận diện. **Aggregates cũng cần xem rủi ro kết hợp/differencing**, không tự exempt khỏi privacy chỉ vì không có ID trực tiếp.

### 16.2. Deletion phải bao gồm derived suggestions

Một autocomplete engine có thể xây tập từ lịch sử query hoặc index cũ. Xóa một document chưa chắc xóa suggestion nếu nó là corpus/tập dữ liệu khác. Cần liệt kê **các derived indexes** như một đích riêng.

## 17. Sự khác nhau giữa update, delete, refresh và physical cleanup của search

Đây là trọng tâm dễ hiểu sai khi đánh giá sự tuân thủ.

### 17.1. Update

Khi cập nhật document, engine có thể viết một biểu diễn mới và đánh dấu bản cũ không còn hiệu lực logic theo cơ chế nội bộ. **Không suy rằng mọi byte của phiên bản cũ đã bị ghi đè ngay**.

### 17.2. Delete

Một thao tác delete có thể khiến document không còn xuất hiện trong kết quả tìm kiếm sau khi cơ chế refresh/visibility áp dụng. Tuy nhiên:

- Có thể tồn tại **replica** chưa đồng bộ hoặc request đang xử lý.
- Segment cũ có thể còn dữ liệu cho tới khi cơ chế merge/cleanup thực hiện.
- Snapshot/backup có thể chứa phiên bản trước đó.
- Query caches/suggestions có thể còn kết quả cũ.
- Index khác hoặc alias khác vẫn giữ document.
- Data pipeline có thể tái tạo document sau khi xóa.

### 17.3. Refresh

Trong nhiều search engine, refresh làm cho các thay đổi được **nhìn thấy trong tìm kiếm**; nó **không tự chứng minh xóa vật lý khỏi mọi segment/snapshot**. Cần hiểu semantics của engine và phiên bản thực tế.

### 17.4. Force merge/compaction

Một số engine có cách hợp nhất segment để loại các document bị đánh dấu đã xóa. **Không coi force merge là thao tác bắt buộc cho mọi yêu cầu xóa**, không thực hiện tùy tiện trên production; nó có chi phí/điều kiện vận hành và không tự xóa snapshot, source hoặc bản sao ngoài engine.

### 17.5. Những mốc kết luận nên tách

~~~text
DELETE_REQUESTED
    -> SEARCH_DELETE_ACCEPTED
    -> SEARCH_VISIBILITY_VERIFIED
    -> REPLICAS_AND_ALIASES_CHECKED
    -> SNAPSHOT_LIFECYCLE_EVALUATED
    -> SOURCE_REINDEX_GUARD_VERIFIED
    -> RETENTION_TASK_VERIFIED_IN_DEFINED_SCOPE
~~~

**Không có một bước duy nhất trong chuỗi trên chứng minh mọi bản sao ở mọi nơi đã biến mất.**

## 18. Search engine lifecycle: rollover, aliases và snapshots

Một search service có thể dùng nhiều index generation, alias đọc/ghi, các index theo kỳ hoặc snapshot.

### 18.1. Rollover không đồng nghĩa xóa dữ liệu cũ

Tạo index mới `learners-v4` và chuyển alias `learners-current` sang v4 không xóa `learners-v3`. Index cũ có thể vẫn được query qua tên trực tiếp, snapshot hoặc phục vụ job khác.

### 18.2. ILM/ISM và retention

Các engine có cơ chế quản lý vòng đời index, nhưng cần xác định:

- Index nào thuộc policy.
- Điều kiện rollover/delete.
- Dữ liệu theo ngày hay nhiều kỳ trộn chung.
- Có legal hold hoặc mục đích khác cùng index không.
- Có snapshots/replicas và warm/cold tiers không.
- Khi xóa index, có mất dữ liệu còn cần theo nghĩa vụ không.
- Ai có quyền thay policy và phải review những gì.

**Index-level retention** có thể phù hợp dữ liệu phân vùng theo thời gian, nhưng không đủ khi một cá nhân cần được xóa khỏi index vẫn giữ các document khác.

### 18.3. Alias có thể che sự tồn tại của index cũ

Ứng dụng chỉ dùng alias hiện hành có thể không thấy index cũ, nhưng quyền admin, tooling hoặc job reindex vẫn đọc được. Cần inventory **mọi index generation** và quyền truy cập, không chỉ alias dùng bởi API.

### 18.4. Snapshots là bản sao khác

Xóa document/index đang chạy không xóa snapshot đã tạo. Snapshot lifecycle và khả năng restore cần nằm trong **retention schedule và cơ chế đánh giá ngoại lệ**; không mặc định có thể xóa từng document trong snapshot.

## 19. CDC, outbox và event-driven invalidation

Để đồng bộ nguồn chính, cache và search, hệ thống thường dùng events hoặc CDC (*change data capture*). Thiết kế cần xác định **ai là nguồn sự thật và sự kiện nào kích hoạt hành động**.

~~~mermaid
sequenceDiagram
    participant U as Người dùng / Rights Workflow
    participant API as Application API
    participant DB as Authoritative DB
    participant OUT as Transactional Outbox
    participant BUS as Broker + Retry
    participant CC as Cache Invalidation
    participant IDX as Search Indexer
    participant AUD as Reconciliation & Audit

    U->>API: Sửa / Xóa / Thu hồi quyền theo điều kiện
    API->>DB: Commit trạng thái dữ liệu/quyền
    DB->>OUT: Ghi sự kiện cùng transaction logic
    OUT->>BUS: Publish event có ID/revision
    BUS->>CC: Invalidate keys/views trong scope
    BUS->>IDX: Update/Delete document phiên bản mới
    CC-->>AUD: Per-cache outcome / exception
    IDX-->>AUD: Search-visible outcome / exception
    AUD->>DB: Đối soát policy và revision
    AUD-->>API: Kết quả có giới hạn và phần còn mở
~~~

### 19.1. Tại sao outbox có ích?

Nếu DB cập nhật thành công nhưng ứng dụng crash trước khi publish event, cache/index có thể stale. Transactional outbox hoặc cơ chế bảo đảm delivery tương đương giúp **giảm khoảng trống giữa commit và công bố thay đổi**. Tuy nhiên vẫn cần xử lý duplicate, ordering, retry và theo dõi downstream.

### 19.2. Event cần đủ thông tin nhưng không chứa thừa PII

Một event dạng:

~~~json
{
  "event_id": "evt-example-091",
  "aggregate_type": "learner_profile",
  "tenant_ref": "school-a",
  "resource_ref": "learner-24",
  "source_revision": 47,
  "event_type": "PROFILE_UPDATED",
  "changed_field_categories": ["display_name"],
  "policy_version": "2026.11",
  "occurred_at": "2026-11-30T03:00:00Z"
}
~~~

không cần gửi full email/điểm/note vào mọi consumer nếu mỗi consumer có thể truy vấn nguồn tin cậy đúng quyền khi cần.

### 19.3. Hạn quyền consumer

Event bus không phải kênh công khai; service chỉ được subscribe và xử lý những sự kiện/dữ liệu cần cho mục đích. Một cache invalidation consumer không cần quyền đọc toàn bộ hồ sơ học viên.

## 20. Sự kiện đến muộn và nguy cơ dữ liệu bị hồi sinh

Hãy xét chuỗi:

~~~text
T1  Bản ghi R phiên bản 14 được thêm vào search
T2  Người học xóa/thu hồi theo quyết định hợp lệ, revision 15
T3  Search xử lý DELETE revision 15
T4  Broker retry lại UPSERT revision 14
T5  Search không kiểm tra revision nên tạo lại R
~~~

Tại T5, dữ liệu đã xóa **hồi sinh** từ sự kiện cũ.

### 20.1. Bảo vệ bằng revision/ordering

Có thể thiết kế:

- Mỗi resource có **monotonic revision** từ nguồn có thẩm quyền.
- Consumer không chấp nhận event có revision cũ hơn trạng thái đã áp dụng.
- Deletion/tombstone ghi lại trạng thái xóa đủ để chặn replay.
- Idempotency theo `event_id`/resource/revision.
- Reindex kiểm tra nguồn sự thật, không copy snapshot cũ tùy ý.
- Retention của tombstone/ledger được đánh giá riêng, tránh lưu định danh vô hạn.

### 20.2. Vì sao chỉ dùng timestamp có thể nguy hiểm?

Timestamp từ client có thể sai hoặc đến trễ. Hai event ở service khác có thể có clock skew. Khi cần thứ tự quyết định, dùng **revision/sequence được quản lý bởi nguồn có thẩm quyền** hoặc cách kiểm chứng tương đương, không chỉ so `updated_at` không bảo đảm.

### 20.3. Xóa tombstone quá sớm cũng gây lỗi

Nếu tombstone đã bị xóa nhưng một queue giữ message cũ lâu hơn, event có thể tái tạo hồ sơ. Cần đối chiếu **retention window của event/retry/reindex** với cơ chế chống hồi sinh, có mục đích và hạn riêng cho metadata tombstone.

## 21. Reindex và backfill: kiểm tra nguồn trước khi dựng lại

Một lý do phổ biến khiến dữ liệu cũ quay lại là **reindex từ data lake, backup, warehouse hoặc snapshot chưa áp dụng các quyết định mới**.

### 21.1. Quy trình reindex an toàn hơn

1. Xác định lý do, dataset và mục đích của reindex.
2. Chọn nguồn authoritative về dữ liệu **và quyết định xóa/hạn chế**.
3. Kiểm tra schema/field allowlist hiện hành.
4. Xác định retention và legal hold/ngoại lệ theo loại dữ liệu.
5. Chỉ rebuild document còn được phép hiện diện.
6. Kiểm thử tenant/row/field authorization.
7. Kiểm tra index mới trước khi chuyển alias.
8. Ngăn index cũ tiếp tục được truy cập sau cutover.
9. Cập nhật dữ liệu theo event mới phát sinh trong khoảng rebuild.
10. Review snapshots và bằng chứng đối soát.

### 21.2. “Dùng backup mới nhất” không đủ

Backup mới nhất có thể vẫn thiếu quyết định xóa phát sinh sau khi snapshot tạo. Phải đối soát **tombstones/revisions/rights state**, không mặc định snapshot mới là sự thật đầy đủ cho privacy.

### 21.3. Reindex có thể làm thay đổi nơi xử lý

Nếu reindex chạy trên region hoặc vendor khác, còn phải đánh giá **bên nhận, địa điểm và mục đích**, ngoài chính sách giữ. Một job tạm cũng có thể tạo file/log chứa PII.

## 22. Xóa theo quyền cá nhân: nguồn, cache và index cần đồng bộ

Khi một người yêu cầu xóa dữ liệu hoặc sửa thông tin, quyền và ngoại lệ phải được đánh giá trước theo luật áp dụng. Cache/index phải được đưa vào danh sách đích, nhưng không được xóa sai hồ sơ còn nghĩa vụ giữ.

### 22.1. Workflow khái niệm

~~~text
REQUEST_RECEIVED
    -> IDENTITY_AND_SCOPE_VERIFIED
    -> APPLICABLE_RIGHTS_AND_EXCEPTIONS_REVIEWED
    -> DECISION_APPROVED
    -> PRIMARY_ACTION_APPLIED
    -> CACHE_INVALIDATION_DISPATCHED
    -> SEARCH_UPDATE_OR_DELETE_DISPATCHED
    -> DOWNSTREAM_OUTCOMES_RECONCILED
    -> BACKUP_RESTORE_RULE_REVIEWED
    -> RESPONSE_WITH_VERIFIED_SCOPE
~~~

### 22.2. Một yêu cầu có thể dẫn tới kết quả khác nhau

- **Sửa tên:** cập nhật nguồn, index tên, cache profile, autocomplete.
- **Xóa trường email không cần thiết:** loại khỏi nguồn/phụ thuộc, cache và index; giữ trường cần theo nghĩa vụ riêng nếu có, với quyền hạn chế.
- **Rút consent analytics:** dừng luồng thuộc mục đích, xử lý buffer/queue/vendor và dữ liệu cũ theo quyết định được duyệt.
- **Đóng tài khoản:** vô hiệu quyền truy cập, kiểm tra retention của từng loại dữ liệu, không tự áp delete tất cả.
- **Hạn chế xử lý:** có thể ngăn index/search của một purpose trong khi dữ liệu được giữ cho một mục đích hợp lệ khác.

### 22.3. Không lấy “search không ra kết quả” làm bằng chứng xóa toàn bộ

Một query có thể không thấy vì row filter, alias đổi, refresh chậm hoặc index riêng. Cần chứng minh **document state, các thế hệ index, bản sao/snapshot theo phạm vi và nguồn reindex**.

## 23. Legal hold, retention dài hơn và xử lý hạn chế

Có trường hợp phải bảo lưu dữ liệu vì nghĩa vụ hợp lệ hoặc legal hold được thẩm quyền phê duyệt. Nhưng điều đó **không tự cho phép dữ liệu tiếp tục xuất hiện ở autocomplete hoặc cache của người dùng thường**.

### 23.1. Tách “phải giữ” và “được dùng”

Một hồ sơ giao dịch cần bảo lưu cho nghĩa vụ cụ thể có thể:

- Được chuyển sang datastore hạn quyền.
- Không còn được index cho tìm kiếm lớp học.
- Không được cache trong dashboard thông thường.
- Chỉ được truy cập theo nhiệm vụ được duyệt.
- Có thời hạn/điều kiện review và end action riêng.

### 23.2. Index thường không phải kho lưu giữ chứng cứ duy nhất

Nếu cần giữ bằng chứng pháp lý, đừng xem search index tối ưu cho tìm kiếm là **nơi lưu bằng chứng chuẩn**. Có thể cần kho bảo lưu có kiểm soát, version, quyền và audit riêng. Mức cần thiết phụ thuộc yêu cầu thực tế.

### 23.3. Không bật legal hold vô hạn

Hold cần có **case reference, scope, thẩm quyền, hạn review, điều kiện release**. Không đặt một flag `do_not_delete=true` không có owner để giữ mọi dữ liệu khỏi TTL.

## 24. Một người – nhiều mục đích: cache/index không được trộn retention

Dữ liệu học viên có thể phục vụ đăng nhập, học tập, phân tích tùy chọn và an ninh. Khi một mục đích hết hiệu lực, xử lý ở index/cache phải tôn trọng việc **mỗi bản sao thuộc mục đích nào**.

### 24.1. Ví dụ email học viên

- Email trong **account service** có thể còn cần để đăng nhập theo điều kiện tương ứng.
- Email trong **marketing index** có thể không còn phù hợp sau khi opt-out.
- Email trong **support search** chỉ cần cho case/role được duyệt.
- Email trong **security audit** có thể có policy/giới hạn khác.
- Email trong **cache report class progress** thường có thể không cần nếu báo cáo tổng hợp.

Không nên giữ mọi bản sao vì “account service vẫn cần email”. Cũng không nên xóa email ở account service chỉ vì mục đích marketing đã dừng khi còn căn cứ độc lập.

### 24.2. Purpose-bound index

Một thiết kế có thể tách index theo mục đích hoặc ít nhất theo policy và dữ liệu cho phép, tránh index chung chứa mọi thuộc tính mà nhiều role truy vấn khác nhau.

### 24.3. Retention theo loại document

Search index có thể chứa dữ liệu về khóa học, tài khoản, sự kiện, ticket với thời hạn khác nhau. Không áp một index rollover policy chung mà không phân loại, vì **xóa nguyên index quá sớm** cũng có thể sai; giữ nguyên index quá lâu cũng tạo rủi ro.

## 25. Bản đồ trạng thái cho một thao tác xóa

Để không báo cáo sai, nên theo dõi **mỗi đích** với ngữ nghĩa rõ.

| Trạng thái | Nội dung chứng minh | Điều chưa được suy ra |
| --- | --- | --- |
| `REQUESTED` | Yêu cầu được tạo | Đã được xem xét hợp lệ |
| `APPROVED` | Scope và hành động được phê duyệt | Đích đã nhận |
| `DISPATCHED` | Lệnh/event đã gửi | Đích đã áp dụng |
| `ACCEPTED` | Consumer nhận/nhận task | Search không còn kết quả |
| `CACHE_INVALIDATED` | Entry hoặc namespace cụ thể đã bị invalidated | Mọi browser/CDN/backup đã xóa |
| `INDEX_DELETE_APPLIED` | Engine áp dụng thao tác logic theo API | Mọi segment/snapshot bị loại ngay |
| `SEARCH_VISIBILITY_VERIFIED` | Không còn hiển thị theo các query/test được định nghĩa | Không còn byte/bản sao ngoài phạm vi |
| `REPLICA_SYNC_CHECKED` | Đã đối soát các replica theo phạm vi test | Snapshot cũ đã hết hạn |
| `RESTORE_GUARD_VERIFIED` | Có kiểm chứng chống hồi sinh từ nguồn/backup | Không còn bất kỳ copy nào đã tải |
| `EXCEPTION_RECORDED` | Có lý do, owner và review cho đích còn giữ | Giữ vô thời hạn hợp lệ |
| `VERIFIED_IN_SCOPE` | Đủ điều kiện đóng trong phạm vi evidence | “Xóa mọi nơi, mọi thời điểm” |

### 25.1. Ví dụ trạng thái JSON

~~~json
{
  "task_id": "PRIVACY-DELETE-EXAMPLE-081",
  "tenant_ref": "school-a",
  "subject_scope_ref": "restricted-learner-ref",
  "policy_version": "2026.11",
  "decision": "APPROVED_FOR_SCOPED_DELETION",
  "targets": [
    {
      "name": "profile_primary",
      "state": "APPLIED"
    },
    {
      "name": "redis_profile_cache",
      "state": "CACHE_INVALIDATED"
    },
    {
      "name": "learner_search_index",
      "state": "SEARCH_VISIBILITY_VERIFIED"
    },
    {
      "name": "autocomplete_derived_index",
      "state": "PENDING_REBUILD"
    },
    {
      "name": "search_snapshots",
      "state": "BACKUP_LIFECYCLE_REVIEWED"
    }
  ],
  "overall_status": "PARTIALLY_VERIFIED",
  "raw_personal_payload_logged": false
}
~~~

Đây là dữ liệu giả. Không đổi `overall_status` thành hoàn tất khi `autocomplete_derived_index` còn chờ, trừ khi có quy tắc kết thúc/ngoại lệ được quyết định rõ và phản hồi minh bạch trong phạm vi.

## 26. Observability và audit mà không tái tạo kho dữ liệu cá nhân mới

Muốn chứng minh retention chạy đúng, cần bằng chứng; nhưng audit/log chính là **một bản sao cần giới hạn lưu**.

### 26.1. Audit event gợi ý

~~~json
{
  "event_id": "retention-evidence-example-117",
  "action": "INVALIDATE_CACHE_AND_DELETE_SEARCH_DOCUMENT",
  "processing_activity_id": "learner_profile_service",
  "resource_scope_ref": "restricted-ref-117",
  "tenant_ref": "school-a",
  "policy_version": "2026.11",
  "source_revision": 56,
  "cache_target": "profile_view_cache",
  "search_target": "learner_directory_v3",
  "cache_outcome": "APPLIED",
  "search_outcome": "VISIBLE_REMOVAL_VERIFIED",
  "reindex_guard_outcome": "PASSED",
  "timestamp": "2026-11-30T03:11:00Z",
  "evidence_ref": "restricted-reconciliation-117",
  "raw_personal_payload_logged": false
}
~~~

Có thể lưu **reference hoặc hash có kiểm soát** thay email/tên và full document; ngay cả reference cũng có thể liên kết tới cá nhân và cần bảo vệ, retention riêng.

### 26.2. Tránh ghi những thứ sau vào log

- Full cache value hoặc serialized profile.
- Raw search document chứa điểm, ghi chú.
- Session token, signed URL, mật khẩu, API key.
- Full query string chứa tên/định danh nhạy cảm.
- Full DSAR request có giấy tờ xác minh.
- Lệnh delete có embedded raw personal data trong monitoring.

### 26.3. “DELETE succeeded” có nhiều ý nghĩa

Audit có thể ghi:

- Lệnh gửi thành công.
- Backend đã nhận.
- Key không còn đọc được tại thời điểm test.
- Index không trả document ở query sau refresh.
- Snapshot lifecycle đã được áp dụng.
- Reindex guard hoạt động.

Một log `status=200` không tự phân biệt các tầng ấy.

## 27. Metrics, SLO và theo dõi độ trễ xóa

Có thể đặt **SLO nội bộ** cho độ mới cache/index và độ trễ retention theo rủi ro. Không tự coi một mốc thời gian nội bộ là thời hạn pháp lý chung.

| Chỉ số | Ý nghĩa | Điều phải tránh |
| --- | --- | --- |
| Cache invalidation latency | Từ khi nguồn đổi đến khi entry không còn được dùng | Đo mỗi Redis mà bỏ CDN/browser |
| Search update visibility lag | Từ revision nguồn đến khi kết quả tìm phù hợp | Nhầm refresh với physical cleanup |
| Pending deletion per destination | Số task chưa hoàn tất theo đích | Gộp Accepted thành Applied |
| Stale authorized-result rate | Tỷ lệ response từ quyền/dữ liệu cũ | Test chỉ happy path |
| Index schema drift | Số field không còn trong allowlist | Bỏ qua _source, stored fields |
| Cache keys without TTL | Những key cần review chính sách | Coi mọi key không TTL đều chắc chắn vi phạm |
| DLQ age / replay window | Event cũ có thể bị phát lại | Tombstone bị xóa sớm hơn cửa sổ replay |
| Snapshot retention compliance | Snapshot/replica tuân thủ lifecycle được duyệt | Giả định xoá document là xóa snapshot |
| Rights reconciliation coverage | Đích trong data map đã có outcome | Chỉ kiểm source chính |
| Legal hold review overdue | Hold chưa được đánh giá lại | Tự purge khi chưa có thẩm quyền |
| Privacy incident recurrence | Các lỗi stale/index exposure lặp lại | Đếm cảnh báo mà không sửa thiết kế |

### 27.1. Tỷ lệ thành công tổng thể có thể đánh lừa

Một dịch vụ xóa thành công 99,9% entries nhưng 0,1% còn lại là **thông tin nhạy cảm của học viên** và được truy vấn rộng có thể vẫn là vấn đề nghiêm trọng. Đánh giá theo **mức tác động với cá nhân, loại dữ liệu, quy mô và khả năng lộ**, không chỉ số job.

### 27.2. Review các sự kiện bất thường

- TTL unexpectedly long.
- Tăng đột ngột số key không hạn.
- Index cũ vẫn có tài liệu sau alias cutover.
- Delete task retry nhiều lần.
- DLQ lâu ngày chứa bản ghi có định danh.
- Vendor index không phản hồi xóa.
- Snapshot restore đưa tài liệu đã xóa trở lại.
- Cache miss kích hoạt truy vấn nguồn dữ liệu chưa được phép.

## 28. Privacy-by-design cho cache và search

### 28.1. Thiết kế ít dữ liệu hơn ngay từ đầu

- Chỉ cache **projection** cần cho từng mục đích, hoặc giữ raw cache trong vùng có quyền và authorize lại.
- Không đưa bí mật, token hoặc private note vào key/value nếu không thực sự cần.
- Không index field chỉ vì database entity có nó.
- Tách công khai và riêng tư trong CDN/cache policy.
- Chỉ cho phép search theo các field đã được duyệt.
- Giảm retention của raw autocomplete/query history theo nhu cầu cụ thể.
- Thiết kế schema có version, field allowlist, owner và review.
- Thiết kế dữ liệu để xóa theo subject/tenant/purpose mà không quét toàn hệ thống mù.
- Tạo event cập nhật/xóa cùng lifecycle từ bản thiết kế.
- Đánh giá snapshots/reindex trước khi go-live.

### 28.2. Tránh “cache để chứa mọi thứ”

Một team có thể đưa full profile vào Redis vì “nhanh hơn” trong khi chỉ dùng `display_name`. Thay bằng DTO tối thiểu vừa giảm kích thước vừa giảm tác động khi key bị lộ.

### 28.3. Hạn chế exposure do debug và support

Không cấp quyền Redis admin/search raw index cho mọi kỹ sư. Cần quyền theo nhiệm vụ, log phù hợp, JIT khi cần và không để môi trường thử nghiệm tự đồng bộ bản đầy đủ từ production.

## 29. Chiến lược kiểm thử: chức năng, quyền, retention và khôi phục

### 29.1. Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người học đổi tên | Profile API, cache và search dùng tên mới theo chính sách cập nhật |
| Người học đổi email | Email cũ không tiếp tục lộ qua cache/search ngoài phạm vi cần giữ |
| Support ticket đóng | Cache/index hỗ trợ theo case hết quyền sử dụng phù hợp |
| Giảng viên mất quyền lớp | Không xem được kết quả cached/indexed dù TTL còn |
| A dùng ID/key của B | Authorization chặn; không rò cross-user |
| Tenant A và B có cùng resource ID | Cache key và search scope không trộn dữ liệu |
| Admin response cached, learner request | Không phục vụ field set của admin cho learner |
| CDN với response riêng tư | Không cache public; kiểm thử HIT/MISS và headers |
| Browser logout, login tài khoản khác | Không hiển thị offline data của tài khoản trước |
| PWA service worker offline | Có hạn/cleanup và cơ chế xử lý quyền khi reconnect |
| Redis entry hết TTL | Không sử dụng stale entry; đánh giá persistence riêng |
| Cache invalidation event bị mất | Có reconciliation hoặc fallback ngăn stale kéo dài |
| Cache invalidation event trùng | Idempotent; không xóa nhầm tenant |
| Search document cập nhật | Search visibility phù hợp sau refresh/revision |
| Document deleted nhưng suggest còn | Derived suggest được invalidate/rebuild phù hợp |
| Search facet/count ngoài quyền | Không suy ra dữ liệu ngoài row scope |
| Field mới thêm vào entity | Index schema allowlist chặn khi chưa review |
| Query sort theo field cấm | Không tiết lộ thuộc tính qua thứ tự |
| Reindex từ snapshot cũ | Quyết định xóa/revision mới hơn được áp dụng |
| Upsert event cũ đến sau DELETE | Không hồi sinh document |
| Retry queue sau TTL/withdrawal | Consumer kiểm tra trạng thái mục đích/quyền |
| DLQ chứa dữ liệu quá hạn | Có retention, owner và cleanup |
| Search alias chuyển index mới | Index cũ không còn đường đọc ngoài phạm vi được phép |
| Snapshot sau xóa | Có lịch/ngoại lệ và restore safeguards theo policy |
| Restore index cũ | Không mở tìm kiếm khi chưa đối soát quyền/xóa |
| Vendor search cache còn dữ liệu | Có instruction, outcome và giới hạn xác minh |
| Retention rule xóa với legal hold hợp lệ | Không purge sai, nhưng không cho search rộng |
| Legal hold release | Kích hoạt đánh giá lại end action |
| Deletion audit | Không lưu full PII trong bằng chứng |
| Một delete API trả 202 | Không tự đánh dấu Verified |
| Search test không trả kết quả | Kiểm thêm aliases/replicas/index generations phù hợp |
| Stale query cache | Không dùng kết quả từ schema/policy version cũ |
| Purge CDN thành công | Không tự tuyên bố file đã tải đã bị thu hồi |
| Cache persistence/backup restore | Không dùng bản copy trái quyền/retention sau restore |

### 29.2. Negative tests quan trọng

Không chỉ kiểm “người có quyền tìm thấy dữ liệu”, mà phải kiểm:

- Người **không được quyền** không tìm thấy hoặc suy ra bản ghi.
- Quyền **vừa bị thu hồi** vẫn được enforce khi cache hit.
- Dữ liệu **đã xóa** không trở lại khi replay.
- Field **mới, nhạy cảm** không tự xuất hiện ở index.
- Index **cũ** không còn dễ truy cập sau migration.
- Autocomplete và facets **không bỏ qua filter**.
- Token URL hoặc PII không xuất hiện trong logs.
- Cache browser **không trộn tài khoản** khi offline.

### 29.3. Bằng chứng cần đủ phạm vi

Một test nên ghi build, policy version, dataset, role, tenant, query, search index/alias/generation, cache layer, kết quả, mốc thời gian và giới hạn. Dùng **test fixtures giả lập** khi có thể; không export hồ sơ thật chỉ để kiểm tra.

## 30. Tình huống xuyên suốt: LearningHub đổi tên, xóa tài khoản và reindex

### 30.1. Bối cảnh giả định

LearningHub có:

- `learner_profile` và `course_progress` ở database.
- Redis profile cache.
- CDN cho file chứng chỉ và một số API.
- Search cluster cho danh sách học viên trong lớp.
- Suggest/autocomplete index riêng.
- Broker và dead-letter queue.
- Warehouse cho báo cáo.
- Search snapshots dùng cho disaster recovery.

Khách hàng `School-A` và `School-B` cùng dùng nền tảng, nên mọi truy cập phải phân tách đúng tenant. Dữ liệu trong chương là giả.

### 30.2. Thiết kế ban đầu có vấn đề

~~~text
Cache:
  key = "profile:" + learner_id
  value = entire_learner_entity
  ttl = long_by_default

Search:
  document = serialize_entire_learner_entity
  query_filter = tenant_id_only_if_frontend_sends_it

Deletion:
  delete from primary DB
  return "success"
~~~

Vấn đề:

- Key thiếu tenant và purpose/view scope.
- Cache full entity có nhiều field không cần.
- TTL đặt dài theo thói quen.
- Search tin filter client.
- Index lưu private note và thông tin thanh toán không cần.
- Không xóa suggest/alias/old generations.
- Không có event ordering và tombstone guard.
- API báo thành công trước downstream.
- Restore từ snapshot có thể hồi sinh document.

### 30.3. Giai đoạn A — Học viên đổi tên

Học viên L24 đổi tên hiển thị. DB tạo revision 21. Consumer update search nhưng cache Redis còn bản cũ. Hệ thống phải:

1. Ghi revision/sự kiện từ nguồn.
2. Invalidate cache của L24 theo namespace/tenant.
3. Update search document theo field allowlist.
4. Refresh/check visibility theo semantics engine.
5. Invalidate/rebuild autocomplete nếu nó lưu tên.
6. Xác minh request giảng viên đúng lớp thấy tên mới.
7. Xác minh giảng viên khác hoặc tenant khác không thấy L24.
8. Ghi evidence tối thiểu cho phần đã cập nhật và còn pending.

### 30.4. Giai đoạn B — L24 yêu cầu xóa theo điều kiện đã được duyệt

Workflow quyền đánh giá phạm vi, ngoại lệ và mục đích; có dữ liệu giao dịch có nghĩa vụ giữ riêng, nhưng **không còn lý do để cho tên L24 xuất hiện ở directory lớp**.

Quyết định có thể:

- Hủy truy cập tài khoản.
- Xóa/giảm dữ liệu profile theo phạm vi được duyệt.
- Invalidate cache và browser flow trong quyền kiểm soát.
- Xóa document khỏi index directory.
- Loại tên khỏi suggest index.
- Hạn/đối soát warehouse và vendor theo mục đích.
- Giữ hồ sơ giao dịch cần thiết ở nơi hạn quyền theo điều kiện áp dụng.
- Quản trị backup lifecycle và restore guard.
- Ghi kết quả theo từng đích, không tự dùng một nhãn `deleted_everywhere`.

### 30.5. Giai đoạn C — Sự cố replay

Sau khi search không còn L24, một job retry cũ gửi `UPSERT revision 20`. Nếu indexer chỉ upsert, document xuất hiện lại.

Thiết kế sửa:

~~~text
function applySearchEvent(event):
    assertTrustedProducerAndTenant(event)

    currentDecision = lookupAuthoritativePrivacyState(
        event.tenantRef, event.resourceRef
    )

    if currentDecision.prohibitsIndexingForPurpose:
        removeDocumentIfPresent(event.resourceRef)
        return BLOCKED_BY_CURRENT_POLICY

    lastRevision = loadAppliedRevision(event.resourceRef)

    if event.sourceRevision <= lastRevision:
        return STALE_OR_DUPLICATE_IGNORED

    doc = buildApprovedDocumentFromAuthoritativeSource(
        event.resourceRef,
        allowedFields = currentIndexSchemaAllowlist
    )

    upsertDocument(doc, externalRevision = event.sourceRevision)
    saveAppliedRevision(event.resourceRef, event.sourceRevision)
~~~

Mã giả không xác định cách bảo đảm atomicity giữa store revision và index engine; triển khai thực cần xử lý **concurrency, crash windows, idempotency và race conditions**. Với deletion, cần state đủ để không bị upsert cũ vượt qua, kể cả sau restart/reindex.

### 30.6. Giai đoạn D — Reindex chuẩn bị release

Nhóm tìm kiếm tạo index v4 từ snapshot v2 và quên áp deletion ledger. L24 xuất hiện trong index mới dù index v3 đã xóa.

Biện pháp:

- Chỉ rebuild từ nguồn/decision hiện hành hoặc áp reconciliation tin cậy.
- Field allowlist v4 không chứa note nhạy cảm.
- Test các đối tượng đã xóa/đã hạn xử lý.
- Kiểm tra cả alias v3/v4 và quyền truy cập index cũ.
- Chặn chuyển alias cho đến khi PASS.
- Áp sự kiện mới đến trong khi rebuild.
- Ghi policy/data schema version.
- Review snapshot lifecycle trước khi công bố.

### 30.7. Bảng cải thiện

| Chiều | Trước | Sau |
| --- | --- | --- |
| Cache key | Chỉ learner ID | Tenant + resource + view/policy scope, từ nguồn tin cậy |
| Cache value | Full entity | DTO tối thiểu hoặc raw có kiểm soát và authorize lại |
| Cache expiry | TTL dài theo mặc định | Theo policy + event invalidation |
| Search document | Serialize toàn entity | Purpose-based field allowlist |
| Search auth | Tin filter frontend | Server xác minh tenant/quan hệ/action |
| Deletion | DB primary rồi báo DONE | Per-target status, reconciliation và ngoại lệ |
| Ordering | Last event wins bất kể tuổi | Revision/authoritative state guard |
| Autocomplete | Corpus cũ giữ tên | Derived index được cập nhật/xóa |
| Reindex | Snapshot cũ dựng trực tiếp | Rebuild có rights/retention reconciliation |
| Snapshot/restore | Khôi phục rồi phục vụ ngay | Restricted restore + apply newer decisions |
| Evidence | HTTP 200 | Policy, layer, result, timestamp, test scope |

### 30.8. Điều vẫn chưa được chứng minh

Ngay cả khi tất cả test ở production path đều PASS:

- Không thể nói file/screenshot đã tải ở ngoài quyền kiểm soát bị xóa.
- Không thể suy mọi byte của search segment bị ghi đè ngay.
- Không thể kết luận snapshot đã hết hạn nếu backup lifecycle chưa được kiểm tra.
- Không thể kết luận bên vendor đã xóa khi chỉ trả Accepted.
- Không thể xem việc có retention policy là bằng chứng mọi service đã tuân thủ.

**Bài học:** Cache và search index là các bản sao có đời sống riêng; xóa hoặc sửa dữ liệu ở nguồn phải được **lan truyền, kiểm chứng và bảo vệ khỏi hồi sinh**.

## 31. Bài tập thực hành

### Bài tập A — Phân tích một thiết kế cache

Ứng dụng có Redis key `profile:{learnerId}` lưu toàn bộ entity 7 ngày. Giảng viên trong tenant A xem hồ sơ học viên L; sau đó bị gỡ khỏi lớp. Học viên L đổi email sau một giờ.

Hãy trả lời:

1. Cache key hiện tại thiếu những yếu tố quyền nào?
2. Có nên lưu full entity hay chỉ field dùng cho dashboard?
3. Những trigger nào phải invalidate?
4. Khi giảng viên đã mất quyền, API cần làm gì trước khi trả cache hit?
5. Email cũ có thể còn ở những lớp nào ngoài Redis?
6. TTL 7 ngày có thể kết luận phù hợp không nếu chưa xác định mục đích?
7. Test nào phát hiện lỗi cross-tenant?
8. Evidence nào chứng minh cache đã không còn trả email cũ?

### Bài tập B — Sửa search index

Document hiện tại:

~~~json
{
  "tenant_id": "school-a",
  "learner_id": "L24",
  "full_name": "Ví dụ A",
  "email": "a@example.test",
  "private_support_note": "Nội dung nội bộ",
  "score": 92,
  "risk_label": "HIGH",
  "course_id": "C101"
}
~~~

Use case chỉ cho phép giảng viên tìm học viên **thuộc lớp được phân công** theo tên hoặc mã tham chiếu. Hãy thiết kế:

- Field allowlist để index.
- Quyền query theo tenant/class.
- Những field không được search/filter/sort.
- Cách xử lý autocomplete.
- Các sự kiện đổi tên, đổi lớp, xóa account.
- Index lifecycle và snapshots.
- Test rò qua count, highlight và source retrieval.

### Bài tập C — Phân tích một deletion report

~~~json
{
  "primary_db": "APPLIED",
  "redis": "APPLIED",
  "search_document": "DELETE_ACCEPTED",
  "suggest_index": "PENDING",
  "snapshot": "RETENTION_POLICY_APPLIES",
  "reindex_guard": "NOT_TESTED"
}
~~~

Giải thích:

1. Có được phản hồi “đã xóa mọi nơi” không?
2. Thành phần nào chưa chứng minh search visibility?
3. Vì sao suggest index cần task riêng?
4. Snapshot status có nói gì về bản copy còn tồn?
5. Vì sao reindex guard chưa test là vấn đề?
6. Cần owner/evidence/next action gì cho mỗi đích?
7. Khi nào được báo hoàn tất theo phạm vi đã định nghĩa?

### Bài tập D — Event ordering

Một resource có sự kiện:

~~~text
UPSERT revision 10
UPSERT revision 12
DELETE revision 13
UPSERT revision 11 (đến muộn)
~~~

Hãy mô tả state machine hoặc mã giả tránh tài liệu revision 11 xuất hiện lại. Cân nhắc:

- Quyết định xóa hiện hành từ nguồn.
- Revision/counter do nguồn có thẩm quyền phát hành.
- Duplicate và retry.
- Cửa sổ giữ tombstone.
- Cách reindex từ backup.
- Trường hợp xóa chỉ áp một purpose nhưng source còn dùng cho purpose khác.

### Gợi ý đáp án

Không chỉ “giảm TTL” hoặc “gọi DELETE API”. Thiết kế tốt phải có **mục đích, quyền hiện hành, schema tối thiểu, nguồn quyết định, trigger cập nhật, per-target outcome và guard chống hồi sinh**. Khi còn backup hoặc bản sao ngoài quyền kiểm soát, cần mô tả đúng giới hạn thay vì báo xóa tuyệt đối.

## 32. Checklist thiết kế và review cache/search index

### Mục đích, dữ liệu và retention

- [ ] Mỗi cache/index có purpose, owner và data category rõ.
- [ ] Đã xem dữ liệu có thể nhận diện/liên kết cá nhân, kể cả derived terms/suggestions.
- [ ] Không cache hoặc index full entity khi chỉ cần subset.
- [ ] Có retention criteria hoặc thời hạn phù hợp, không gán TTL tùy ý.
- [ ] Có trigger khi đổi tên, trường, mục đích, quyền, tenant hoặc khi hết retention.
- [ ] Có review khi thêm field mới hoặc mở mục đích tìm kiếm.
- [ ] Không đồng nhất pseudonymization/aggregation với ẩn danh.

### Cache và quyền

- [ ] HTTP/CDN/browser cache được phân loại công khai/riêng tư.
- [ ] Cache key không chứa PII trực tiếp khi tránh được, có namespace/scope đúng.
- [ ] Không trả response cached khi quyền hiện hành đã bị thu hồi.
- [ ] Cache response field set không bị dùng chéo giữa role/tenant.
- [ ] TTL, expiration, invalidation và persistence được phân biệt.
- [ ] Redis/session/cache admin có quyền tối thiểu và retention của logs.
- [ ] Browser/service worker/offline data có cleanup và chính sách khi đổi account.
- [ ] CDN purge không được tuyên bố đã thu hồi bản tải ở mọi nơi.

### Search index

- [ ] Index document có field allowlist và schema version rõ.
- [ ] Tenant/row/relationship authorization kiểm tra tại server hoặc search service đáng tin.
- [ ] Autocomplete, suggest, facet, count, sort, highlight và query caches được xét quyền.
- [ ] Không lưu field nhạy cảm trong stored source nếu không cần.
- [ ] Index generations, aliases, replicas, snapshots và data lineage có inventory.
- [ ] Hiểu deletion/refresh/segment semantics theo engine đang dùng.
- [ ] Có policy index-level và document-level phù hợp; không chỉ rollover.
- [ ] Reindex/backfill không bypass quyết định quyền/xóa mới hơn.

### Đồng bộ, xóa và khôi phục

- [ ] Có cơ chế outbox/CDC/events hoặc giải pháp tương đương đáng tin.
- [ ] Consumer xử lý idempotency, ordering và retry.
- [ ] Revision/tombstone/current policy ngăn event cũ hồi sinh document.
- [ ] DLQ và event replay có retention, owner và kiểm soát.
- [ ] Per-target status phân biệt REQUESTED/ACCEPTED/APPLIED/VERIFIED.
- [ ] Search-visible deletion được test sau refresh thích hợp.
- [ ] Persistence, snapshots, backups và restore guards được đối soát theo phạm vi.
- [ ] Legal hold có thẩm quyền không làm cache/index được dùng rộng ngoài mục đích.
- [ ] Có cơ chế quyền dữ liệu/withdrawal nối với các bản sao phù hợp.

### Bằng chứng, test và vận hành

- [ ] Audit giữ metadata tối thiểu, không chép full cache value/search document.
- [ ] Có negative tests cross-tenant, cross-role, stale rights, stale cache và hidden fields.
- [ ] Test sự kiện đến trễ, duplicate, DLQ, reindex và restore.
- [ ] Có SLO nội bộ và monitor stale update/delete, backlog và policy drift.
- [ ] Đã kiểm thử ở engine/phiên bản/hạ tầng tương đương production.
- [ ] Có owner/nhịp review khi đổi cache strategy, search schema, vendor hoặc retention.
- [ ] Kết luận xóa nêu đúng layer, phạm vi evidence và các ngoại lệ còn mở.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 5(1)(e) về storage limitation, Điều 5(2) về giải trình, Điều 17 về quyền xóa trong phạm vi điều kiện, Điều 25 về bảo vệ theo thiết kế và mặc định, Điều 28 về bên xử lý, Điều 32 về an ninh xử lý.
- **HTTP Caching — RFC 9111:** [RFC chính thức](https://www.rfc-editor.org/rfc/rfc9111) để hiểu ngữ nghĩa `no-store`, `private`, `no-cache`, `max-age`, `Vary` và các giới hạn của HTTP caches.
- **Redis documentation:** [Redis docs](https://redis.io/docs/latest/) về expiration, eviction, persistence, replication và semantics `SET`/`DEL` trong phiên bản được triển khai.
- **Apache Lucene / Elasticsearch / OpenSearch documentation:** Tài liệu phiên bản sản phẩm về document update/delete, refresh, segments, replicas, aliases, reindex, index lifecycle và snapshot. Không suy từ một sản phẩm/phiên bản sang toàn bộ search engines.
- **OWASP API Security:** [OWASP API Security Top 10](https://owasp.org/API-Security/) về Broken Object Level Authorization và Broken Object Property Level Authorization, liên hệ với endpoints search, autocomplete và cached responses.
- **NIST Privacy Framework:** [Tài liệu NIST](https://www.nist.gov/privacy-framework) về data processing management, kiểm kê luồng dữ liệu và quản trị rủi ro privacy.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, văn bản chi tiết và quy định chuyên ngành **theo hiệu lực tại thời điểm triển khai**. Thời hạn giữ, điều kiện xóa, ngoại lệ và nghĩa vụ với bên xử lý phải được xác định theo loại dữ liệu, hoạt động, vai trò và luật áp dụng.

Đây là tài liệu học tập, không phải tư vấn pháp lý hoặc bảo đảm kỹ thuật cho một loại cache/search engine cụ thể. Cần xác minh **cấu hình, phiên bản, hành vi thực tế, phạm vi quyền và nghĩa vụ áp dụng**.

## Ghi nhớ

**Cache và search index là những bản sao dữ liệu có vòng đời riêng**, không phải khu vực được miễn storage limitation vì chỉ phục vụ hiệu năng. Hãy xác định **mục đích, dữ liệu tối thiểu, quyền theo người/tenant/field, thời hạn, sự kiện sửa/xóa, các bản sao và cách đối soát** cho từng lớp. **TTL, cache eviction, refresh, index delete, alias cutover và snapshot expiration không đồng nghĩa nhau**; một kết quả tìm kiếm đã biến mất chưa chứng minh mọi byte hoặc bản copy đã xóa. Thiết kế **outbox/CDC, idempotent invalidation, revision và tombstone, reindex/restore safeguards, per-target status và negative tests** để tránh dữ liệu hoặc quyền cũ hồi sinh. Đừng bỏ quên **autocomplete, facets, CDN, browser/offline cache, Redis persistence, search snapshots, queues và vendors**. Chỉ tuyên bố “đã xóa” **trong phạm vi đã kiểm chứng**, tiếp tục xử lý đích còn mở và ưu tiên giữ ít dữ liệu ngay từ thiết kế.
