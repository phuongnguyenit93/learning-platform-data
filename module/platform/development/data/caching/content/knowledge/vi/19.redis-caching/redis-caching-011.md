# Phân biệt loại bỏ khóa, hết hạn khóa và lỗi thiếu bộ nhớ

## 1. Cùng là Redis không có key, nhưng ba nguyên nhân và một lỗi có ý nghĩa khác nhau

Trong chương **Redis cho cache** của module **DATA_CACHING**, Redis giúp nhiều JVM dùng chung dữ liệu đã tính toán để giảm độ trễ và tải database. Tuy nhiên, không phải mọi lần `GET` trả `nil` đều có cùng nguyên nhân; và không phải mọi lần bộ nhớ Redis đầy đều dẫn tới eviction thành công.

Giả sử endpoint trả thông tin sản phẩm:

~~~http
GET /products/42/summary
~~~

Ứng dụng đọc:

~~~redis
GET shop:product-summary:v2:t17:42
~~~

Có bốn tình huống thường gặp:

1. **Hết hạn (expiration):** key được gắn TTL 120 giây và đã hết thời gian sống.
2. **Bị loại do áp lực bộ nhớ (eviction):** Redis đang gần/vượt `maxmemory`, chính sách như `allkeys-lru` chọn bỏ key dù TTL còn.
3. **Bị xóa chủ động (explicit deletion/invalidation):** ứng dụng gửi `DEL`/`UNLINK` sau khi database cập nhật, hoặc người vận hành xóa theo một thao tác hợp lệ.
4. **Không ghi thêm được do thiếu bộ nhớ (Redis OOM rejection):** Redis áp dụng `noeviction` hoặc không có key phù hợp để loại; một lệnh cần thêm bộ nhớ bị từ chối bằng lỗi `OOM` thay vì cache tự động nhường chỗ.

Ba tình huống đầu thường làm `GET` trả `nil`, còn tình huống thứ tư thường xuất hiện trên **đường ghi** như `SET`, `HSET` hoặc cache populate. Các trường hợp có thể xảy ra liên tiếp: key đã expired, loader đọc DB rồi cố `SET`, nhưng `SET` lại bị OOM.

### Ví dụ giao dịch nghiệp vụ

~~~text
12:00:00  product 42 được lưu Redis với TTL 120 giây
12:01:10  một loạt key khác được đưa vào Redis
12:01:11  Redis chạm ngưỡng maxmemory và loại product 42
12:01:12  API GET product 42 -> nil dù TTL dự kiến còn gần 50 giây
12:01:12  ứng dụng query DB để nạp lại
~~~

Nếu chỉ nhìn `GET nil`, người vận hành có thể kết luận sai “TTL đã quá ngắn”. Hậu quả là tăng TTL nhưng vẫn không giải quyết eviction do bộ nhớ; Redis tiếp tục đẩy key ra, DB QPS và API p99 vẫn cao.

**Mục tiêu học tập:** phân biệt đúng các nguyên nhân key biến mất, hiểu ý nghĩa của `maxmemory-policy` và lỗi OOM, thiết kế đường cache-aside/Spring Cache phản ứng an toàn, đồng thời đo hiệu năng và tính mới thay vì chỉ nâng TTL hoặc tăng RAM theo cảm tính.

## 2. Từ điển: expiration, eviction, deletion và OOM

| Khái niệm | Ai hoặc điều gì kích hoạt? | Redis có thể trả gì sau đó? | Dấu hiệu quan sát | Cách xử lý thường gặp |
| --- | --- | --- | --- | --- |
| **Expiration (hết hạn)** | TTL/absolute expire timestamp đã tới | `GET` → `nil` | `expired_keys` tăng; key có TTL trước đó | Cache miss, load lại với giới hạn tải |
| **Eviction (loại do bộ nhớ)** | Redis cần giải phóng bộ nhớ theo `maxmemory-policy` | `GET` → `nil` | `evicted_keys` tăng | Xem capacity, policy, hit rate và working set |
| **Explicit deletion/invalidation** | `DEL`, `UNLINK` hoặc logic ứng dụng | `GET` → `nil` | Trace/event ứng dụng, audit lệnh; không mặc nhiên tăng hai bộ đếm trên | Chấp nhận miss, bảo vệ race với writer |
| **Redis OOM rejection** | Lệnh cần bộ nhớ nhưng Redis không thể/không được eviction đủ | Lệnh ghi có thể trả lỗi `OOM ...` | Error replies, command failure, memory pressure | Xác định policy, headroom, xử lý write failure |
| **Process/host OOM** | OS/container thiếu RAM, có thể kill Redis | Connection fail/restart thay vì chỉ OOM reply | Container OOMKilled, RSS, restart | Sửa hạn mức RAM/overhead/fragmentation |

### 2.1. Điểm chung và khác nhau

- **Expiration** xảy ra vì *thời gian* của một key đã hết, không cần `maxmemory` đầy.
- **Eviction** xảy ra vì *chính sách dung lượng*, có thể loại key **trước TTL**.
- **Deletion** là *một yêu cầu cụ thể* từ ứng dụng hoặc người vận hành; nó không đồng nghĩa eviction vì thiếu RAM.
- **Redis OOM** là *một lệnh bị từ chối*, không phải sự kiện chứng minh key vừa bị xóa.
- **Host/container OOM** là lỗi ở cấp process/hạ tầng, khác hẳn Redis trả lỗi có cấu trúc cho một command.

Trong báo cáo vận hành, không ghi chung “cache expired/evicted/OOM” thành một chỉ số nếu mục tiêu là tìm nguyên nhân: mỗi vấn đề có cách xử lý và ảnh hưởng khác nhau.

### 2.2. GET trả nil không lưu thông tin nguyên nhân

~~~redis
GET product:42
# (nil)
~~~

Tại thời điểm đọc, Redis chỉ cho biết **không có value hợp lệ cho key**. Lệnh GET không trả “key bị evicted vì LRU” hoặc “key bị DEL lúc 12:01”. Sau khi key biến mất, `TTL key` thường cũng chỉ cho biết không tồn tại.

Muốn biết *vì sao*, phải có **metrics theo thời điểm, log/trace của thao tác invalidation, lịch sử TTL và bằng chứng từ cấu hình Redis**. Các chỉ số Redis thường là **cấp instance**, nên không chứng minh được key cụ thể nào bị loại nếu không có instrumentation bổ sung.

## 3. Expiration: TTL là điều kiện hết hạn, không phải cam kết còn trong cache

### 3.1. Gắn TTL và kiểm tra thời gian sống

~~~redis
SET demo:product:42 "{\"revision\":10,\"name\":\"Bàn phím A\"}" EX 120
TTL demo:product:42
PTTL demo:product:42
~~~

- `EX 120` đặt thời gian sống tính theo **giây**.
- `PX 120000` đặt thời gian sống tính theo **mili giây**.
- `TTL` trả thời gian còn lại tính bằng giây; `PTTL` tính bằng mili giây.
- `EXPIRE key 120` có thể gắn lại expiration cho key đang tồn tại.
- `PERSIST key` loại bỏ expiration của key, nếu tồn tại; đó **không phải** cách refresh value hay bảo đảm dữ liệu đúng.

Các giá trị trả về đặc biệt của `TTL`/`PTTL`:

| Giá trị | Ý nghĩa |
| --- | --- |
| Số không âm | Thời gian sống còn lại, theo đơn vị lệnh |
| `-1` | Key tồn tại nhưng **không có expiration** |
| `-2` | Key **không tồn tại** |

Ví dụ một cache key bị quên gắn TTL có `TTL = -1` không có nghĩa Redis đang lỗi. Nhưng với chính sách `volatile-*`, key không có TTL **không thuộc nhóm ứng viên eviction** và có thể góp phần khiến Redis thiếu key để giải phóng.

### 3.2. Redis làm hết hạn key bằng cách nào?

Redis sử dụng cơ chế **passive expiration** và **active expiration**:

- Khi truy cập key đã quá hạn, Redis có thể phát hiện và coi key đó không còn tồn tại.
- Redis cũng chạy công việc dọn key hết hạn trong nền theo cơ chế nội bộ, không chờ mọi key được đọc lại.
- Vì việc thu hồi vật lý và quản lý allocator là các bước riêng, **không nên suy rằng heap/RSS giảm đúng mili giây TTL chạm 0**.

Điểm quan trọng: nếu TTL đã hết, ứng dụng **không được xem giá trị đó còn hợp lệ chỉ vì memory chưa được trả lại OS**. Ngược lại, một key còn TTL vẫn có thể bị Redis evict do áp lực bộ nhớ hoặc bị ứng dụng xóa.

### 3.3. TTL dài không bảo đảm dữ liệu mới

~~~text
Redis key: product 42, revision 10, TTL còn 90 giây
Database: writer đã COMMIT revision 11
~~~

Redis vẫn có thể trả revision 10 nếu invalidation đến trễ hoặc bị mất. TTL giới hạn **tuổi kể từ lần populate** chứ không chứng minh dữ liệu nguồn chưa đổi.

Đối với giá chốt thanh toán, tồn kho chính thức, quyền truy cập bị thu hồi hoặc thông tin yêu cầu nhất quán chặt, cần sử dụng đường dữ liệu đủ tin cậy, event invalidation/revision check hoặc bypass cache theo chính sách; không tăng TTL chỉ để giảm DB QPS.

### 3.4. Đừng nhầm GET với gia hạn TTL

Một `GET` thông thường **không tự làm TTL dài thêm**. Nếu ứng dụng dùng `GETEX`, `EXPIRE`, `SET` thay thế hoặc tính năng time-to-idle của một thư viện/manager cụ thể thì tuổi key có thể thay đổi. Phải biết **đường đọc thực tế có cập nhật TTL không**.

Với RedisCacheManager, cơ chế TTL/TTI còn phụ thuộc cấu hình và phiên bản Spring Data Redis. Nếu refresh TTL ở mỗi hit, một hot key có thể sống rất lâu và trở thành stale nếu không có invalidation/revision đáng tin cậy.

## 4. Eviction: Redis loại key khi cần giữ giới hạn bộ nhớ

### 4.1. Tại sao key chưa hết hạn vẫn bị loại?

Redis được cấu hình `maxmemory` và `maxmemory-policy`. Khi thao tác làm Redis vượt/tiến sát giới hạn bộ nhớ được tính cho eviction, Redis có thể chọn một hoặc nhiều key phù hợp theo policy để giải phóng chỗ cho thao tác ghi.

~~~text
Redis maxmemory = 256 MiB
Cache data + overhead được tính ≈ 254 MiB
Một lệnh SET cần thêm bộ nhớ
    -> Redis chọn ứng viên eviction theo policy
    -> key đang còn TTL cũng có thể bị loại
    -> thử thực hiện lệnh
~~~

Eviction không chờ TTL. Với `allkeys-lru`, một key còn TTL 1 giờ vẫn có thể biến mất nếu nó ít được truy cập so với các key khác và Redis thiếu bộ nhớ. “Đã SET thành công với EX 3600” **không phải bảo đảm key sẽ có mặt đủ 3600 giây**.

### 4.2. Eviction policy không giống cache admission

Redis có thể làm eviction để giữ `maxmemory`, nhưng **không tự biết một key được tải sớm có hữu ích về mặt nghiệp vụ không**. Preload một triệu key lạnh có thể đẩy key hot đang phục vụ người dùng ra khỏi cache.

Bởi vậy nên có thêm:

- Candidate/admission policy ở ứng dụng để không lưu key ít khả năng được đọc lại.
- Giới hạn dung lượng value, key cardinality và preload rate.
- Phân tách cache với dữ liệu Redis **không được phép mất**.
- Headroom cho burst, allocator và các cấu trúc không được tính giống cache key.

### 4.3. Eviction không phải invalidation

Một key evicted có thể được ứng dụng tải lại từ DB; Redis không biết liệu database có bản mới hay không. Eviction vì bộ nhớ **không thay thế** cơ chế invalidation khi writer commit, cũng không chặn loader cũ ghi snapshot stale sau `DEL`.

### 4.4. LRU và LFU trên Redis được xấp xỉ

Các chính sách LRU/LFU của Redis chọn ứng viên theo thuật toán và mẫu thống kê, không đồng nghĩa chạy một phép lựa chọn **LRU tuyệt đối** qua toàn bộ key. Vì vậy không hứa “key ít dùng nhất chắc chắn bị evict” hoặc “key hot không thể bị evict”. Kiểm tra qua workload thật và các thông số policy phù hợp.

## 5. Bảng chính sách maxmemory: allkeys, volatile và noeviction

Redis hỗ trợ nhiều eviction policy. Với một Redis instance dùng làm **cache có thể tái tạo**, những lựa chọn phổ biến là `allkeys-lru` hoặc `allkeys-lfu`; với hệ có dữ liệu không được evict, cần cân nhắc kỹ mô hình lưu trữ trước khi chọn.

| Policy | Tập key có thể bị loại | Tiêu chí chọn khái quát | Rủi ro cần nhớ |
| --- | --- | --- | --- |
| `allkeys-lru` | Mọi key | LRU xấp xỉ | Key chưa hết TTL vẫn có thể mất |
| `allkeys-lfu` | Mọi key | Tần suất truy cập xấp xỉ | Workload đổi nhanh có thể làm chính sách thích nghi chậm |
| `allkeys-random` | Mọi key | Ngẫu nhiên | Không ưu tiên key hot |
| `volatile-lru` | **Chỉ key có expiration** | LRU trong nhóm có TTL | Không có key TTL → không có ứng viên |
| `volatile-lfu` | Chỉ key có expiration | LFU trong nhóm có TTL | Key không TTL vẫn chiếm RAM, không được loại |
| `volatile-random` | Chỉ key có expiration | Ngẫu nhiên | Một số key TTL nóng vẫn có thể bị loại |
| `volatile-ttl` | Chỉ key có expiration | Ưu tiên key sắp hết hạn | Không phù hợp mọi workload |
| `noeviction` | Không chủ động evict key vì maxmemory | Từ chối một số ghi cần thêm memory | Ứng dụng phải xử lý lỗi OOM write |

`volatile-*` chỉ có nghĩa ứng viên eviction phải có TTL; nó **không bảo đảm một key có TTL sẽ đợi đến TTL mới bị evict**. Nó cũng không có nghĩa “key không có TTL không bao giờ biến mất”: ứng dụng vẫn có thể `DEL`, `UNLINK` hoặc instance gặp restart/failover.

### 5.1. Ví dụ chọn sai volatile-lru

~~~text
maxmemory-policy volatile-lru

Key A: counter:global       không có TTL, 120 MiB
Key B: session:1            không có TTL, 60 MiB
Key C: product:42           có TTL, 1 KiB
Key D: product:43           có TTL, 1 KiB
~~~

Redis có thể loại C và D khi memory pressure, nhưng **không chọn A/B** vì chúng không có expiration. Nếu toàn bộ ứng viên có TTL đã hết mà Redis vẫn cần chỗ cho ghi, lệnh có thể trả **OOM** dù hệ đang bật policy tên “lru”.

Đặc biệt nguy hiểm nếu không ai nhận ra một số key “vĩnh viễn” đã chiếm phần lớn memory. Cần theo dõi TTL coverage, keyspace composition và điều kiện OOM, không chỉ policy name.

### 5.2. Ví dụ chọn noeviction

Nếu Redis được dùng chứa dữ liệu không muốn bị loại tự động, `noeviction` có thể phù hợp hơn một eviction policy, nhưng **một write bị từ chối không có nghĩa ứng dụng có thể im lặng**. Với Redis làm cache-aside, lệnh `SET` thất bại có thể phải được xử lý như “không populate được cache” để trả dữ liệu nguồn đúng cho request, kèm metrics/circuit breaker.

Nếu Redis đồng thời mang dữ liệu queue, lock, idempotency hoặc session không được phép biến mất, dùng `allkeys-lru` chung có thể làm hỏng những cơ chế đó. **Tách instance/tài nguyên theo mức độ bền vững và khả năng eviction** thường an toàn hơn.

## 6. Lỗi Redis OOM: cache miss và cache write failure là hai việc khác nhau

### 6.1. OOM xảy ra trong những điều kiện nào?

Khi Redis đang ở vùng áp lực bộ nhớ, một lệnh cần thêm tài nguyên có thể bị từ chối nếu chính sách **không cho eviction** hoặc Redis không tìm/giải phóng đủ ứng viên phù hợp. Lỗi thường xuất hiện dưới dạng phản hồi command:

~~~text
(error) OOM command not allowed when used memory > 'maxmemory'.
~~~

Thông điệp cụ thể có thể khác theo phiên bản hoặc đường gọi client. Điểm cần nắm là **lệnh ghi không thành công**; đừng coi thao tác cache đã được thực hiện.

Một số thao tác chỉ đọc như `GET` vẫn có thể thành công, và expiration/explicit deletion vẫn có thể diễn ra. Redis không nhất thiết ngừng phục vụ mọi lệnh ngay khi một `SET` nhận OOM.

### 6.2. OOM của Redis khác OOMKilled của container

| Trạng thái | Dấu hiệu | Ý nghĩa |
| --- | --- | --- |
| Redis trả `-OOM` cho `SET` | Client nhận Redis command error | Process Redis còn chạy, một lệnh bị từ chối |
| Redis connection timeout | Client không nhận phản hồi đúng hạn | Có thể do mạng/server/pool, không suy OOM trực tiếp |
| Container Redis `OOMKilled` | Redis restart/chết, connection reset | OS/container thiếu RAM thực hoặc bị giới hạn |
| JVM `OutOfMemoryError` | Ứng dụng Java cấp phát thất bại | Heap/native memory của ứng dụng, không phải Redis trả OOM |
| Một key tự mất | Redis `GET` → `nil` | Có thể expiration/eviction/DEL, không suy OOM |

Redis có thể đang tuân thủ `maxmemory` nhưng process RSS vẫn tăng do fragmentation, buffers hoặc hạ tầng. Vì vậy **Redis OOM reply** và **host OOM kill** cần alert và runbook khác nhau.

### 6.3. Một request có thể đọc DB thành công rồi thất bại ở bước cache put

~~~text
API: GET product 42
Redis: MISS
DB: trả rev12 chính xác
Ứng dụng: Redis SET value EX 120
Redis: -OOM
~~~

Nếu code coi `SET` là bước bắt buộc để có response, người dùng có thể nhận 500 **dù DB đã trả dữ liệu đúng**. Với cache-aside dùng Redis chỉ làm tối ưu, một chính sách hợp lý là trả DB value đúng (nếu yêu cầu nghiệp vụ cho phép) và ghi nhận `cache_put_failed_total{reason="oom"}`, đồng thời giới hạn các lần load nguồn sau đó.

Tuy nhiên, trong một số ứng dụng, Redis được dùng để giữ trạng thái **bắt buộc** (lock/idempotency/queue). Khi đó không được “nuốt OOM” rồi xác nhận nghiệp vụ thành công. Phải phân loại Redis đang đóng vai trò **cache có thể bỏ qua** hay **dependency bắt buộc**.

### 6.4. Eviction cũng có thể không giải quyết được lệnh ghi quá lớn

Ngay cả khi bật `allkeys-*`, không thể hứa mọi write sẽ thành công. Một payload quá lớn, quá ít memory có thể thu hồi, overhead/fragmentation hoặc lỗi hạ tầng vẫn có thể dẫn tới failure. Cần giới hạn **max value bytes**, số key/batch và hành vi khi `SET` thất bại. Không tăng `maxmemory` vô hạn để nhận một object graph không phù hợp làm cache.

## 7. DEL, UNLINK, invalidation và expiration không thay thế nhau

### 7.1. Xóa chủ động

~~~redis
DEL shop:product-card:v2:t17:42
UNLINK shop:category-list:v2:t17:7
~~~

- `DEL` xóa key được chỉ định; lệnh có thể chịu chi phí giải phóng bộ nhớ tùy kiểu dữ liệu và kích thước cấu trúc.
- `UNLINK` tách key khỏi keyspace và cho phép xử lý thu hồi memory ở luồng nền theo cơ chế Redis; hữu ích khi xóa một value lớn cần giảm thời gian block.
- Cả hai đều là **xóa chủ động**, không phải “key tự hết TTL” hoặc Redis chọn key do maxmemory.
- Với một cache key vừa bị xóa, `GET` kế tiếp trả `nil` dù TTL cũ còn bao lâu.

`UNLINK` không cam kết RSS giảm ngay lập tức và không phải công cụ sửa mọi vấn đề fragmentation. Có thể đo chi phí command và memory release trong staging trước khi thay `DEL` bằng `UNLINK` rộng rãi.

### 7.2. Invalidation sau database commit

Một write flow cache-aside thông dụng:

~~~text
DB transaction:
    UPDATE Product rev12
    COMMIT thành công

Sau commit:
    invalidate product detail
    invalidate category/search projections liên quan
~~~

Nếu xóa cache **trước** khi DB commit, một reader có thể miss, đọc bản DB cũ rồi populate lại trước commit. Tuy nhiên ngay cả xóa **sau** commit vẫn có race với loader đã đọc bản cũ và chuẩn bị put sau invalidation.

Với freshness chặt, dùng **generation/versioned key, revision guard hoặc compare-and-set** phù hợp để ngăn loader cũ phục hồi snapshot stale. Key group/list có thể cần invalidate cả nhóm cũ và nhóm mới sau khi bản ghi chuyển category.

### 7.3. Redis maxmemory eviction không phải cơ chế invalidation nghiệp vụ

Nếu Redis evict một key không liên quan tới update, request sau có thể load DB bản hiện hành, nhưng sự kiện này **không chứng minh** value khác đã được invalidate. Dùng eviction để “tự dọn bản cũ” là thiết kế sai đối với dữ liệu phải thay ngay sau commit.

### 7.4. Tại sao không nhìn expired_keys/evicted_keys để đếm DEL?

`INFO stats` phân biệt các bộ đếm `expired_keys` và `evicted_keys`. Một `DEL` do ứng dụng thường **không làm tăng** cả hai chỉ số theo nghĩa expiration hay maxmemory eviction. Nếu cần đo chủ động invalidation, instrument riêng:

~~~text
cache_invalidation_total{cache="productCard", outcome="success"}
cache_invalidation_total{cache="productCard", outcome="failure"}
~~~

Tránh đưa product ID, user ID hoặc raw cache key làm metric label vì cardinality cao; dùng trace/log có kiểm soát cho điều tra key cụ thể.

## 8. Maxmemory không bằng RSS: Redis đang tính bộ nhớ gì?

### 8.1. Những con số cần đọc cùng nhau

~~~redis
INFO memory
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO stats
~~~

Các nhóm giá trị thường hữu ích:

| Chỉ số | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `maxmemory` | Ngưỡng bộ nhớ Redis dùng làm căn cứ eviction theo cấu hình | Không phải mức RAM host/container cứng |
| `used_memory` | Bộ nhớ Redis được allocator ghi nhận cho dữ liệu/cấu trúc | Không tự bằng resident set của process |
| `used_memory_peak` | Đỉnh `used_memory` đã quan sát | Giúp nhận biết burst, không phải tải hiện tại |
| `used_memory_rss` | Dung lượng resident memory của process Redis theo OS | Có thể cao hơn `used_memory` vì fragmentation và overhead |
| `mem_fragmentation_ratio` | Một góc nhìn về quan hệ RSS/memory allocator | Không nên diễn giải một mình; xem chi tiết INFO memory |
| `mem_not_counted_for_evict` | Các khoản memory/buffer Redis báo là không tính vào phép so cho eviction, khi phiên bản hỗ trợ | Cần headroom ngoài `maxmemory` |
| `evicted_keys` | Tổng key bị loại vì memory policy tính từ khi thống kê bắt đầu | Đếm ở cấp Redis instance, không theo cache name |
| `expired_keys` | Tổng key bị hết hạn và được Redis xử lý | Không đo trực tiếp số key đã bị DEL |
| `keyspace_hits/misses` | Thống kê lookup tại Redis | Không thay thế hit rate API/cache name |

Không lấy một con số `used_memory_rss` trừ `used_memory` rồi mặc định toàn bộ là “rò bộ nhớ”; fragmentation, allocator retention, buffers và thời điểm GC/cleanup đều ảnh hưởng. Nếu memory giảm sau `DEL` nhưng RSS chưa giảm ngay, chưa chắc Redis không thu hồi key.

### 8.2. Eviction có thể xảy ra dù RSS vẫn còn headroom

Redis dựa trên cách **tính memory cho maxmemory**, không phải đợi OS báo container thiếu RAM. Nếu `maxmemory` đặt thấp hơn giới hạn máy/container, Redis có thể chủ động evict để bảo vệ budget cache dù host vẫn còn RAM.

Ngược lại, `maxmemory` quá gần container limit có thể không để đủ chỗ cho:

- Replication/AOF buffers, cấu trúc cấp phát đặc biệt và metadata.
- Allocator fragmentation và memory page chưa trả về OS.
- Temporary buffers trong lúc xử lý command lớn.
- Memory của quá trình restart, fork/persistence hoặc migration tùy triển khai.
- Overhead runtime/các tiến trình khác nếu chia host.

Một số loại memory không được tính giống entry cache khi quyết định eviction; vì vậy **đặt maxmemory = container memory limit** thường không phải cấu hình an toàn. Cần headroom từ đo thực tế, không áp một tỷ lệ chung cho mọi workload.

### 8.3. Khi tăng maxmemory chưa chắc giải quyết OOM

Nếu key cardinality tăng vô hạn hoặc entry lớn bất thường, nâng `maxmemory` chỉ trì hoãn tình trạng memory pressure. Cần kiểm tra:

- Bao nhiêu key có TTL, bao nhiêu key không TTL?
- Có key dạng session/queue/lock bị giữ mãi trên cache instance?
- Có namespace/schema cũ tồn tại sau deploy không?
- Payload p95/p99 lớn đến đâu; một key vài trăm MiB có hợp lý không?
- Tốc độ tăng số key có vượt tốc độ expiration/eviction?
- Prewarm có nạp nhiều key không được đọc lại?
- Có dùng policy `volatile-*` nhưng không đủ key mang TTL để loại không?

Tối ưu capacity gồm **giảm số candidate, giới hạn kích thước value, TTL đúng, eviction/admission phù hợp, tách workload** rồi mới tính tăng RAM/node.

## 9. Chẩn đoán bằng metric: cùng miss nhưng biểu đồ khác nhau

### 9.1. Bộ đếm tích lũy phải tính theo tốc độ thay đổi

`INFO stats` có thể chứa:

~~~text
expired_keys: 120000
evicted_keys: 8000
keyspace_hits: 9000000
keyspace_misses: 500000
~~~

Những số này là **tổng từ khi bộ đếm được khởi tạo/reset**, không phải số sự kiện trong một giây. Muốn điều tra lúc API p99 tăng, tính **delta/rate trong cùng khoảng thời gian**:

~~~text
expired/s = Δexpired_keys / Δtime
evicted/s = Δevicted_keys / Δtime
miss/s    = Δkeyspace_misses / Δtime
~~~

Đừng cộng số keyspace_hits/misses của một Redis instance rồi khẳng định đó là hit rate của riêng `productSummary` nếu Redis được nhiều dịch vụ dùng chung. Đo thêm ở ứng dụng theo `cache_name`, `outcome`, `tier` và route template, không đưa product ID vào label.

### 9.2. Ma trận dấu hiệu

| Quan sát | Giả thuyết ưu tiên | Cần xác minh |
| --- | --- | --- |
| `expired_keys/s` tăng, eviction ổn định | Nhiều key chạm TTL, có thể đồng bộ thời điểm | TTL distribution, preload time, hot-key miss |
| `evicted_keys/s` tăng, TTL còn nhiều | Working set lớn hơn memory budget, policy chọn bỏ key | `maxmemory`, policy, used memory, cache hit rate |
| `SET` có lỗi OOM, `evicted_keys/s` gần 0 | `noeviction` hoặc `volatile-*` không có ứng viên | Config policy, TTL coverage, memory error replies |
| `SET` lỗi OOM dù eviction vẫn xảy ra | Không giải phóng đủ hoặc value/batch lớn | Payload, headroom, error replies, Redis logs |
| `GET` trả nil sau writer commit | Invalidation hợp lệ có thể vừa chạy | Trace `DEL`/`UNLINK`, event revision |
| `GET` nil, không thấy expired/evicted tăng | Explicit deletion, key chưa từng tồn tại, restart, replica/failover hoặc khác instance | Key construction, logs, topology |
| Redis `used_memory` giảm nhưng RSS cao | Allocator/fragmentation hoặc memory OS chưa nhả | `INFO memory` đầy đủ, RSS, load history |
| API p99 cao, DB QPS tăng | Miss burst/stampede hoặc Redis lỗi | In-flight loader, pool wait, timeouts |
| Redis client lỗi connection | Redis/network/failover/process chết | Health, container status, client retry |
| Hit rate rất cao nhưng stale reads tăng | TTL dài/invalidation mất hoặc loader cũ ghi lại | Writer events, revision/epoch, source consistency |

Không thể suy nguyên nhân chắc chắn từ **một metric duy nhất**. Với Redis Cluster, cần xem **từng node/shard**: số liệu tổng cụm có thể che một node nóng đang eviction hoặc OOM khi các node khác còn rộng bộ nhớ.

### 9.3. Keyspace notifications có thể hỗ trợ quan sát nhưng không phải nguồn audit bền vững

Redis có **keyspace notifications** cho các loại event nhất định khi được cấu hình. Có thể dùng trong môi trường kiểm thử/quan sát để nhận biết expired/evicted/del events, nhưng:

- Thông báo dựa trên cơ chế Pub/Sub nên subscriber mất kết nối **không được replay**.
- Event có thể phát khi Redis thực sự xử lý expiration, không nhất thiết đúng tuyệt đối mốc TTL.
- Cần cấu hình loại notification được phát; không nên coi nó tự bật và bao phủ mọi sự kiện.
- Listener/notification cũng có overhead, cần đánh giá khi số key thay đổi lớn.

Vì vậy không dùng keyspace notifications làm **hệ thống audit chính thức** hoặc cơ chế bảo đảm invalidation không mất. Nếu sự kiện bắt buộc bền vững qua crash, dùng outbox/broker/stream với retention và checkpoint phù hợp.

## 10. Ảnh hưởng của expiration, eviction và OOM lên đường cache-aside

Một request qua Redis và DB thường có ba điểm quyết định:

~~~mermaid
flowchart TD
    A[GET product 42] --> G{Redis GET}
    G -- HIT hợp lệ --> H[Trả cache value]
    G -- MISS vì key không có --> L[Đọc database]
    G -- Redis error/timeout --> F[Fallback có giới hạn / báo lỗi]
    L --> V{Dữ liệu nguồn hợp lệ?}
    V -- Không có bản ghi --> N[Không thấy, negative cache nếu hợp lệ]
    V -- Có --> P[Thử populate Redis với TTL và version guard]
    P -- Thành công --> R[Trả DB value]
    P -- Cache OOM / lỗi không bắt buộc --> E[Ghi metric, trả DB value nếu policy cho phép]
    F --> B[Bulkhead, rate limit, deadline]
    B --> L
~~~

**Phân biệt hành vi:**

| Redis state | READ `GET` | DB fallback | WRITE `SET` | Kết luận |
| --- | --- | --- | --- | --- |
| Key expired | Thường MISS | Cần load nếu value được yêu cầu | Có thể thành công nếu đủ memory/policy | TTL có thể gây cold miss |
| Key evicted | MISS | Cần load | Có thể gây eviction key khác để nhường chỗ | Memory budget có thể tạo churn |
| Key DEL/UNLINK | MISS | Cần load | Có thể populate lại **chỉ nếu version còn đúng** | Invalidation không tự chặn stale-fill |
| Redis OOM nhưng key khác vẫn có | GET key còn sống có thể HIT | Với miss, DB có thể load | Một số lệnh tăng memory bị từ chối | Không báo cache populate thành công |
| Redis process chết | Error/timeout | Fallback bounded hoặc fail closed | Không thực hiện được | Không đổ toàn bộ traffic vào DB |

### 10.1. Spring Cache không tự phân biệt nguyên nhân MISS

Ví dụ:

~~~java
@Cacheable(
    cacheNames = "productSummary",
    key = "#p0 + ':' + #p1"
)
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.loadSummary(tenantId, productId);
}
~~~

Với Redis-backed `CacheManager`, cache interceptor có thể thấy `Cache.get(key)` trả không có value trong trường hợp key expired, evicted hay deliberately invalidated. Nhưng khi cache provider ném exception do Redis timeout hoặc OOM trong `put`, đó **không phải** một cache miss bình thường.

Spring Cache abstraction **không tự biết tại sao một key bị thiếu** và cũng không tự cung cấp toàn bộ retry/fallback/consistency. Việc exception có đi ra request hay được xử lý phụ thuộc `CacheErrorHandler`, cache adapter và cấu hình thực. Không giả định exception luôn được nuốt hoặc luôn được retry đúng cách.

### 10.2. Một cache error handler phải phân loại kết quả

Ở hệ chỉ dùng Redis như **bộ tăng tốc đọc**, có thể thiết kế cache gateway:

~~~java
public ProductSummary readThrough(ProductKey key) {
    try {
        ProductSummary cached = redisCache.getValidated(key);
        if (cached != null) return cached;
    } catch (RedisConnectionFailureException | QueryTimeoutException e) {
        metrics.recordCacheReadError(e);
        // Tiếp tục tới nguồn chỉ qua budget đã cấp.
    }

    ProductSummary loaded = sourceLoadLimiter.withPermit(
        () -> repository.loadCurrentSummary(key));

    try {
        redisCache.putIfCurrent(key, loaded);
    } catch (RedisSystemException e) {
        metrics.recordCacheWriteFailure(e);
        // Cache chỉ là tối ưu. Quyết định trả loaded theo hợp đồng.
    }

    return loaded;
}
~~~

**Mã này là mô hình kiến trúc, không phải class tự biên dịch**: `ProductKey`, `redisCache.getValidated/putIfCurrent`, `sourceLoadLimiter` và `metrics` là interface tự định nghĩa. Phải bổ sung xử lý timeout và exception theo đúng Spring Data Redis/client version đang dùng; một lỗi OOM có thể được bọc trong loại exception khác. Không tự động catch toàn bộ `RuntimeException` nếu nó có thể chứa lỗi logic, authorization hay DB.

Điều quan trọng là:

- Cache GET miss khác cache GET error.
- Cache write OOM không được báo thành công giả.
- Source load có concurrency/rate limit để không gây stampede.
- Redis `putIfCurrent` bảo vệ generation/revision, không `SET` vô điều kiện sau writer commit.
- Nếu cache là **dependency nghiệp vụ bắt buộc**, không dùng chính sách “bỏ qua lỗi và trả thành công” như đối với cache thuần.

### 10.3. Khi một key vừa hết hạn, đừng để trăm request cùng vào DB

~~~text
T0: hot-key product 42 hết TTL
T1: 100 GET gần đồng thời -> Redis MISS
T2: 100 source queries -> DB pool saturation
T3: p99 API tăng cao dù Redis chỉ hết một key
~~~

Eviction dưới memory pressure cũng tạo cùng biểu hiện. Đây là dạng **cache stampede** (nhiều request cùng nạp lại một key) và không nên được coi là lỗi riêng của TTL. Cơ chế giảm tải:

- Single-flight local theo key; distributed coordination nếu nhiều JVM cùng đọc Redis.
- TTL jitter **giữa nhiều key**; không tự giải quyết một hot key.
- Early refresh hot key có giới hạn tốc độ/concurrency.
- Source loader budget, timeout, circuit breaker và bounded retry.
- Chỉ cho stale-while-revalidate/stale-if-error khi freshness contract cho phép.

## 11. Ba sự cố giả định: xử lý khác nhau dù đều có cache miss

### 11.1. Sự cố A — TTL trùng mốc gây bão miss

~~~text
09:00:00  preload 100.000 key, tất cả EX 300
09:05:00  expired_keys/s tăng đột ngột
09:05:01  DB QPS tăng; Redis evicted_keys không tăng rõ
09:05:02  API p99 xấu trong vài giây
~~~

**Điều tra:** nhiều key được tạo cùng lúc với cùng TTL; expiration theo mốc gần nhau tạo burst source load. Tăng Redis `maxmemory` không nhất thiết giúp nếu các key đã đến hạn và không còn được trả.

**Biện pháp:** TTL jitter trong ranh giới freshness, preload rải đều, refresh sớm có budget, single-flight và DB load limiter. Không đặt TTL dài hơn mức stale được phép.

### 11.2. Sự cố B — Working set vượt RAM, Redis evict liên tục

~~~text
maxmemory-policy allkeys-lru
used_memory gần maxmemory
evicted_keys/s tăng liên tục
GET hot key: thỉnh thoảng MISS dù TTL còn dài
DB QPS cao; mỗi lần preload lại đẩy key khác ra
~~~

**Điều tra:** xem entry count, payload distribution, hot/cold key, namespace cũ, key cardinality, Redis memory trên từng shard. Không tự kết luận “do Redis lỗi” khi policy đã làm đúng việc cấu hình: evict để nhường memory.

**Biện pháp:** chọn admission đúng hot set, giới hạn preload, giảm payload, sửa key cardinality, điều chỉnh TTL theo hợp đồng hoặc tăng capacity có headroom nếu lợi ích kinh tế chứng minh được. Xem `allkeys-lfu` khi workload có hot set ổn định, nhưng cần benchmark trước.

### 11.3. Sự cố C — Volatile policy không có ứng viên, SET OOM

~~~text
maxmemory-policy volatile-lru
Phần lớn key không có TTL
used_memory sát maxmemory
evicted_keys/s rất thấp
SET product:42 ... EX 120 -> OOM
GET một số key hiện có vẫn trả value
~~~

**Điều tra:** nhiều key không TTL không thuộc tập ứng viên của `volatile-lru`. Redis không thể giải phóng đủ dung lượng phù hợp với policy, nên từ chối một số ghi.

**Biện pháp:** sửa TTL cho những key vốn là cache, tách dữ liệu không được evict sang Redis khác, chọn policy đúng vai trò instance; tăng RAM chỉ khi đã tính chi phí và headroom. Ứng dụng phải báo rõ cache put failure và bảo vệ DB fallback.

### 11.4. Đừng áp một cách chữa cho ba sự cố

| Phương án | TTL burst | Eviction churn | OOM do volatile/noeviction |
| --- | --- | --- | --- |
| Tăng `maxmemory` | Thường ít giúp nếu key đã hết hạn | Có thể giúp nếu working set hợp lý | Có thể giảm lỗi tạm thời, không sửa policy sai |
| Tăng TTL | Có thể giảm số lần expire nhưng tăng stale | Có thể giữ key lâu hơn và làm churn tệ hơn | Có thể làm memory pressure nặng hơn |
| TTL jitter | Giúp rải thời điểm expiry | Không sửa thiếu capacity | Không làm key không TTL trở thành evictable |
| Single-flight | Giảm source burst | Giảm duplicate loads | Giảm DB tải khi populate không được, nhưng không sửa OOM |
| Sửa admission/key size | Ít ảnh hưởng nguyên nhân đồng mốc | Rất hữu ích | Giảm áp lực memory |
| Sửa eviction policy | Không sửa expiration burst | Có thể hữu ích | Có thể là bước cốt lõi nếu phù hợp nghiệp vụ |

## 12. Lab an toàn: quan sát expiration, eviction và OOM thật sự khác nhau

**Chỉ thực hành trên Redis riêng dành cho test**, không dùng Redis chứa session, queue, idempotency marker hoặc dữ liệu production. Lệnh `CONFIG SET` có thể làm Redis thay đổi policy/evict key, nên tuyệt đối không thử trên shared instance đang phục vụ người dùng.

Trước khi thử, ghi lại:

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
DBSIZE
~~~

`DBSIZE` đếm key trong database đang chọn, không đo byte RAM hay số key có TTL.

### 12.1. Thí nghiệm A: key hết TTL dù RAM còn rộng

~~~redis
SET lab:expire:1 "hello" EX 3
TTL lab:expire:1
GET lab:expire:1
~~~

Sau khi quá ba giây:

~~~redis
GET lab:expire:1
TTL lab:expire:1
INFO stats
~~~

Kỳ vọng: `GET` trả `nil`, `TTL` trả `-2` khi key đã biến mất, `expired_keys` có thể tăng khi Redis thực sự xử lý expiration. `evicted_keys` không phải tăng chỉ vì key hết TTL.

**Đừng assert thời điểm tăng counter chính xác tới từng mili giây**: expiration có active/passive processing, còn các key test khác cũng làm metric thay đổi.

### 12.2. Thí nghiệm B: eviction trước TTL

Chọn Redis test có `maxmemory` hữu hạn, đủ cao hơn base memory của instance, bật:

~~~redis
CONFIG SET maxmemory-policy allkeys-lru
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Ghi các key có TTL dài:

~~~redis
SET lab:evict:hot "hot-value" EX 600
SET lab:evict:cold:1 "cold-value" EX 600
TTL lab:evict:cold:1
~~~

Dùng test harness ghi thêm value **có kích thước và số lượng giới hạn** theo từng batch để tăng memory pressure. Quan sát:

~~~redis
INFO stats
INFO memory
MEMORY USAGE lab:evict:hot
TTL lab:evict:cold:1
~~~

Kỳ vọng: `evicted_keys` tăng khi Redis bắt đầu loại key vì `maxmemory`; một key chưa hết TTL có thể bị mất. Key tên “hot” không tự được Redis ưu tiên; eviction phụ thuộc **lượt truy cập thật** và chính sách LRU xấp xỉ.

Nếu chỉ ghi vài key rất nhỏ, có thể chưa đạt memory pressure. Điều đó chỉ cho thấy test chưa gây eviction, không chứng minh policy sai.

### 12.3. Thí nghiệm C: OOM với noeviction

Trên một Redis test mới hoặc sau khi dọn dữ liệu test hợp lệ:

~~~redis
CONFIG SET maxmemory-policy noeviction
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Ghi các key có kích thước kiểm soát cho tới khi giới hạn được kích hoạt:

~~~text
SET lab:oom:next <test-payload> EX 600
-> OOM command not allowed ...  (khi memory không còn đủ theo policy)

GET lab:previous
-> vẫn có thể trả value đang tồn tại
~~~

Kỳ vọng:

- Client nhận lỗi command, **không phải `nil` hay SET success**.
- `noeviction` không tự tăng `evicted_keys` do áp lực memory.
- Các key vẫn có thể hết TTL hoặc bị DEL dù `noeviction`.
- Ứng dụng ghi nhận cache write failure; source fallback phải có giới hạn.

Không cố định “đúng 100 lần SET sẽ OOM”: base memory và allocator khác nhau theo version, cấu trúc dữ liệu và payload.

### 12.4. Thí nghiệm D: volatile-lru thiếu ứng viên

Trên Redis test sạch:

~~~redis
CONFIG SET maxmemory-policy volatile-lru
SET lab:pinned:1 "no-expiration"
TTL lab:pinned:1
# TTL = -1 nếu key còn tồn tại, không có expiration
~~~

Ghi thêm **nhiều key không có TTL** cho tới khi memory pressure xuất hiện. `volatile-lru` không được chọn các key này làm ứng viên, nên một write cần memory có thể OOM nếu không còn đủ key có expiration.

So sánh với việc đặt TTL cho **các key thật sự là cache** hoặc tách dữ liệu pinned sang instance khác. Không tự thêm TTL cho lock, idempotency/queue hay dữ liệu nghiệp vụ chỉ để làm biến mất lỗi OOM.

### 12.5. Thí nghiệm E: xóa chủ động không giống eviction

~~~redis
SET lab:delete:1 "manual" EX 600
TTL lab:delete:1
DEL lab:delete:1
GET lab:delete:1
~~~

Key biến mất sau lệnh `DEL` dù TTL dự kiến còn; đây không phải expiration. Đối chiếu log test và counter Redis. Có thể thử `UNLINK` với key lớn trong môi trường test để khảo sát thời gian tách key/cleanup, nhưng **không đòi RSS giảm ngay sau lệnh**.

### 12.6. Điều kiện hoàn thành lab

Lập bảng riêng cho mỗi thí nghiệm:

| Tình huống | GET/SET outcome | TTL trước sự kiện | Δexpired_keys | Δevicted_keys | Có Redis OOM reply? |
| --- | --- | --- | --- | --- | --- |
| Expiration | Đo | Đo | Đo | Đo | Đo |
| Eviction | Đo | Đo | Đo | Đo | Đo |
| Noeviction OOM | Đo | Đo | Đo | Đo | Đo |
| Volatile no candidates | Đo | Đo | Đo | Đo | Đo |
| DEL/UNLINK | Đo | Đo | Đo | Đo | Đo |

Không điền con số giả định vào báo cáo như kết quả benchmark thật.

## 13. Chọn policy và capacity theo vai trò của Redis

### 13.1. Redis chỉ dùng cho cache có thể tái tạo

Nếu mọi key đều có thể tải lại từ database và chấp nhận bị mất vì memory pressure:

- `allkeys-lru` thường phù hợp khi locality theo truy cập gần đây có ích.
- `allkeys-lfu` đáng thử khi có hot set được truy cập lặp lại.
- TTL vẫn cần bảo vệ tuổi dữ liệu theo freshness contract; TTL không phải bảo đảm key còn đủ thời gian.
- Cần memory headroom và giới hạn kích thước value; **allkeys policy không bảo đảm mọi SET thành công**.
- Đo hit/miss, `evicted_keys/s`, DB QPS và API p99 dưới cùng workload trước khi chốt policy.

Không chọn `allkeys-lfu` chỉ vì nghe “thông minh hơn”: hot set đổi nhanh, kích thước value và workload khác nhau có thể khiến kết quả thực khác.

### 13.2. Redis chứa cả cache và trạng thái quan trọng

Nếu cùng một Redis instance chứa product cache, session, lock, idempotency marker và queue:

- `allkeys-*` có thể loại cả lock/session/idempotency key mà nghiệp vụ không cho phép mất.
- `volatile-*` không chọn key không TTL để evict, nhưng các key pinned có thể làm SET khác bị OOM.
- `noeviction` không tự loại key, nhưng sẽ từ chối một số ghi cần tăng memory.
- Key prefix khác nhau **không phải cách ly memory budget hoặc fault domain**.

Cân nhắc **tách Redis deployment/instance theo vai trò và durability**. Chọn maxmemory-policy dựa trên cái gì được phép mất, không chọn chỉ để làm số OOM giảm.

### 13.3. Tính budget bằng payload và overhead được đo

Một ước lượng:

~~~text
400.000 entry × 1,2 KiB serialized payload
    = 480.000 KiB
    ≈ 468,75 MiB payload
~~~

**Không đặt `maxmemory = 469 MiB` từ phép tính này**: Redis còn key bytes, metadata, encoding của data structure, allocator overhead, buffer và fragmentation. Value p99 có thể lớn gấp nhiều lần trung bình.

Dùng `MEMORY USAGE` cho một mẫu key đại diện, `INFO memory` trên node, key cardinality, TTL distribution, replica/persistence overhead và benchmark thực để chọn RAM. Khi tăng replica/node, đo thêm chi phí network và failover.

### 13.4. TTL dài có thể làm eviction churn tệ hơn

Nếu có 10 triệu key lạnh:

- TTL ngắn hợp lý khiến key ít dùng được expiration, nhường RAM.
- TTL 24 giờ có thể giữ nhiều key lạnh và khiến hot key bị eviction liên tục khi `maxmemory` không đủ.
- Bật refresh sớm cho mọi key có thể tiêu DB QPS mà không tăng hit rate hữu ích.

**Đừng tối ưu `expired_keys/s` một mình.** Mục tiêu là API p95/p99, hit của hot key, DB load, freshness và chi phí RAM cân bằng. Chọn TTL bằng ràng buộc độ mới và phân bố truy cập, không chỉ mong ít key biến mất.

## 14. Runbook khi production có eviction hoặc OOM

### 14.1. Xác nhận triệu chứng và phạm vi

Thu thập trong **cùng khoảng thời gian**:

~~~text
API p95/p99, timeout rate và 5xx
Cache GET HIT/MISS/ERROR, SET success/failure
Redis expired_keys/s, evicted_keys/s
Redis maxmemory, used_memory, used_memory_rss
Redis error replies và OOM nếu có
DB QPS, query p99, connection pool wait
Redis Cluster memory/errors theo từng node
~~~

Không suy nguyên nhân từ “Redis memory 99%” duy nhất. Trong Cluster, một shard có thể bị OOM hoặc eviction nhiều khi các shard khác còn RAM.

### 14.2. Phân loại nguyên nhân trước khi sửa

~~~mermaid
flowchart TD
    A[Cache MISS hoặc SET thất bại] --> B{Redis còn kết nối?}
    B -- Không --> N[Network, process, failover]
    B -- Có --> C{SET có lỗi OOM?}
    C -- Có --> O[Policy, TTL coverage, maxmemory, payload]
    C -- Không --> D{evicted_keys/s tăng?}
    D -- Có --> E[Working set, policy, RAM budget]
    D -- Không --> F{expired_keys/s tăng?}
    F -- Có --> T[TTL, preload, refresh cadence]
    F -- Không --> I[DEL, key mới, schema, topology]
~~~

Sơ đồ là **cách ưu tiên giả thuyết**, không chứng minh mỗi sự cố có duy nhất một nguyên nhân. Eviction và expiration có thể đồng thời xảy ra.

### 14.3. Ưu tiên bảo vệ database và người dùng

1. Giới hạn nguồn nạp đồng thời, queue và DB fallback QPS.
2. Single-flight/dedup loader hot key, phối hợp toàn cụm nếu nhiều JVM cùng miss.
3. Hạ tốc hoặc dừng prewarm/refresh không cấp thiết khi source đang quá tải.
4. Áp timeout, retry budget, backoff và circuit breaker theo request deadline.
5. Chỉ phục vụ stale trong **cửa sổ được nghiệp vụ cho phép**; dữ liệu phân quyền/giá giao dịch có thể phải fail closed hoặc đọc nguồn tin cậy.
6. Không chạy `FLUSHALL`/`FLUSHDB` để “giải phóng RAM” ở production, vì có thể biến toàn bộ cache thành miss và xóa dữ liệu quan trọng.

### 14.4. Khắc phục theo căn nguyên đã xác minh

| Nguyên nhân | Hành động dài hạn | Bằng chứng thành công |
| --- | --- | --- |
| TTL đồng bộ hết hạn | Jitter, stagger preload, refresh có budget | DB spike nhỏ hơn, expiration rải đều |
| Eviction liên tục | Admission, payload sizing, hot-set focus, tăng RAM có headroom nếu hợp lý | Evictions giảm, hit và p99 cải thiện |
| Volatile thiếu key TTL | Sửa lifecycle cache key hoặc tách pinned data | OOM giảm, write success tăng |
| Noeviction trên cache thuần | Cân nhắc policy phù hợp vai trò cache | Write failure giảm mà contract vẫn đúng |
| Container OOMKilled | Đo RSS/buffers, chỉnh budget container/node | Hết restart, latency ổn định |
| Invalidation quá rộng | Sửa dependency map, group key | Giảm miss burst mà freshness giữ nguyên |
| Stale-fill | Atomic generation/revision guard | Không còn put snapshot cũ trong test |

Không dừng điều tra khi `SET` đã thành công trở lại. Phải xác minh API p99, error/timeout, DB QPS, Redis memory và stale-read SLO cùng cải thiện.

## 15. Ma trận kiểm thử: phân biệt lỗi cache và giữ đúng dữ liệu

Một bài kiểm thử Redis cache không chỉ kiểm tra “đọc hai lần thì repository gọi một lần”. Cần chứng minh **key mất vì nguyên nhân gì, thao tác ghi ra sao khi memory pressure và API xử lý thế nào khi Redis lỗi**.

| Kịch bản | Phép thử | Điều phải đúng |
| --- | --- | --- |
| Hết TTL | SET EX ngắn, qua deadline | GET nil; không quy về maxmemory eviction |
| Key còn TTL nhưng bị evict | Dùng Redis test allkeys-lru với memory pressure | GET nil dù TTL trước đó còn; `evicted_keys` tăng |
| Xóa bằng DEL/UNLINK | Xóa key còn TTL | Key mất do chủ động; không tự ghi là expired/evicted |
| `noeviction` khi đầy | Đẩy SET đến memory budget | SET có thể báo OOM, Redis GET key còn sống vẫn được |
| `volatile-lru` toàn key không TTL | Ghi nhiều pinned keys trong Redis test | Không có ứng viên → OOM thay vì tự loại pinned key |
| TTL và eviction cùng tăng | Vừa preload, vừa tạo memory pressure | Phân tách được hai loại counter/nguồn miss |
| Cache-aside SET OOM | Redis GET miss, DB trả value, SET lỗi | Không tuyên bố populate thành công; response/fallback theo contract |
| Redis process OOMKilled | Hạn chế RAM trong staging và gây tải kiểm soát | Phân biệt timeout/restart với Redis OOM reply |
| Expiration đồng mốc | Nhiều key cùng TTL | DB source limit/single-flight bảo vệ p99 |
| Hot key bị evict trên nhiều JVM | Burst đồng thời ở nhiều instance | Local lock không bị nhầm là global coordination |
| Cache key sai tenant | Tenant A/B cùng resource ID | Không trả dữ liệu sai giữa các tenant |
| Revision đổi sau khi loader bắt đầu | Pause loader, DB commit revision mới, invalidate | Guard từ chối stale-fill |
| DB replica lag | Load từ replica cũ sau invalidation | Không populate revision thấp hơn requiredRevision |
| Redis L2 xóa nhưng Caffeine L1 chưa xóa | Writer commit, JVM B vẫn có local cache | B xử lý invalidation hoặc fallback theo freshness contract |
| Redis Cluster một shard nóng | Tạo workload tập trung ở slot/node | Metrics theo node phát hiện eviction/OOM cục bộ |
| OOM recovery | Hạ preload hoặc sửa policy trong test | SET success trở lại, error rate giảm, không tăng stale |
| Giới hạn payload | Value lớn bất thường | App từ chối cache hoặc xử lý theo limit, không khiến OOM dây chuyền |

### 15.1. Test stale-fill bằng barrier thay vì ngủ ngẫu nhiên

Mã Java minh họa:

~~~java
CountDownLatch oldSnapshotLoaded = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Loader test ghi nhớ generation trước khi load.
long generationAtStart =
    cacheCoordinator.currentGeneration("t17", 42L);

ProductSummary old = repository.loadFromPrimary("t17", 42L);
oldSnapshotLoaded.countDown();

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out awaiting writer commit");
}

// Sau khi thread test đã commit và invalidate:
boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "t17", 42L, generationAtStart, old);
~~~

Thread test đợi `oldSnapshotLoaded`, cho writer commit revision mới, xác minh generation đã được tăng theo chính sách, rồi gọi `allowPublish.countDown()`. Kỳ vọng `accepted == false` và request sau không nhìn thấy bản cũ ngoài freshness SLO.

`cacheCoordinator` là adapter do ứng dụng định nghĩa, không phải Redis API có sẵn. Khi dùng Redis, `putIfGenerationMatches` cần **kiểm tra và ghi nguyên tử** phù hợp (ví dụ script Lua trên các key cùng hash slot của Redis Cluster). Test phải có commit thật; một test Spring với `@Transactional` tự rollback có thể không kích hoạt listener `@TransactionalEventListener(AFTER_COMMIT)`.

### 15.2. Test Spring Cache error handling

Nếu ứng dụng dùng `RedisCacheManager` và `@Cacheable`:

1. Với cache **MISS bình thường**, kiểm tra method body chạy và populate giá trị.
2. Với cache **GET timeout**, kiểm tra chính sách có bypass/fail closed rõ, timeout không bị ghi thành miss bình thường.
3. Với cache **PUT OOM**, kiểm tra response có đáp ứng hợp đồng; lỗi cache được đo và không bị nuốt âm thầm.
4. Với cache **eviction**, kiểm tra lần đọc sau có load lại và không tạo DB stampede.
5. Với lỗi **decode/schema**, kiểm tra value không được trả sai và event invalidation tương ứng được áp dụng.

Đừng giả định `@Cacheable` tự có distributed lock, retry hoặc consistency. Hành vi phụ thuộc provider, Spring Cache ErrorHandler và custom adapter.

### 15.3. Phép đo đánh giá hiệu năng

Chạy cùng workload cho các cấu hình:

| Cấu hình | Nội dung cần so |
| --- | --- |
| A | Redis test không chạm `maxmemory`, TTL hợp lý |
| B | Redis allkeys-lru với working set lớn hơn RAM |
| C | Redis volatile-lru nhưng nhiều key không TTL |
| D | Redis noeviction dưới memory pressure |
| E | Một chính sách được điều chỉnh + admission/single-flight |

Thu thập **API p50/p95/p99, Redis GET/SET latency và error rate, expired_keys/s, evicted_keys/s, Redis memory/RSS, DB QPS, retry/fallback rate và stale reads**. Nếu p99 tốt hơn nhưng Redis mất session/idempotency key do eviction, thiết kế chưa thành công.

## 16. Bài thực hành tổng hợp: chẩn đoán ba sự cố Redis

### Bối cảnh

Một dịch vụ Spring Boot dùng Redis làm shared cache cho:

~~~text
Product(id, tenantId, name, revision)
GET   /products/{id}/summary
PATCH /products/{id}/name
~~~

Cache key:

~~~text
shop:product-summary:v2:tenant=t17:id=42
~~~

DB là nguồn dữ liệu chính thức. Product cache có TTL hai phút (chỉ là giá trị minh họa). Có một worker preload hot key vào Redis và nhiều JVM cùng phục vụ người dùng.

### Nhiệm vụ 1 — Xác định nguyên nhân

Prime đưa ba mẫu số liệu giả định:

| Quan sát | Sự cố A | Sự cố B | Sự cố C |
| --- | --- | --- | --- |
| `expired_keys/s` | Tăng vọt lúc 12:00 | Không đổi đáng kể | Không đổi đáng kể |
| `evicted_keys/s` | Gần 0 | Tăng liên tục | Gần 0 |
| Redis `SET` OOM | Không | Hiếm/không | Tăng rõ |
| Policy | `allkeys-lru` | `allkeys-lru` | `volatile-lru` |
| Key có TTL | Hầu hết có | Nhiều key có TTL còn dài | Phần lớn key không TTL |
| DB QPS | Spike ngắn | Cao kéo dài | Tăng vì populate thất bại |

Hãy kết luận A, B, C phù hợp nhất với **expiration burst, eviction churn hay OOM do thiếu ứng viên**; nêu dữ liệu bổ sung cần kiểm tra trước khi khẳng định.

### Nhiệm vụ 2 — Thiết kế xử lý

1. Với A, đề xuất TTL jitter, staggered preload và bounded refresh/loader.
2. Với B, đề xuất đo hot set, `MEMORY USAGE`, key cardinality, eviction policy và dung lượng.
3. Với C, xác định key nào thực sự là cache để đặt TTL hợp lý; phân tách pinned state và đổi policy **chỉ khi role của Redis cho phép**.
4. Viết đường GET cache-aside phân biệt `HIT`, `MISS` và `ERROR`; giới hạn DB fallback.
5. Viết đường PUT coi Redis `OOM` là **cache write failure** khi Redis chỉ là tối ưu, không trả thành công giả cho dependency bắt buộc.
6. Bảo vệ stale-fill nếu reader nạp rev10 rồi writer commit rev11 và evict.
7. Tạo metrics `cache_get_total{outcome}`, `cache_put_total{outcome}`, source QPS, Redis eviction/expiration và freshness.
8. Chạy fault injection riêng trên Redis test, không thay `CONFIG SET` trên shared production.

### Nhiệm vụ 3 — Viết báo cáo kết quả

Báo cáo cần có:

- Sơ đồ data flow DB → Redis, và Caffeine L1 nếu có.
- Sự khác nhau giữa TTL expiration, memory eviction, explicit DEL/UNLINK và Redis OOM.
- `maxmemory-policy` đã chọn và lý do **dữ liệu nào được phép mất**.
- API p95/p99, timeout, DB QPS, Redis used_memory/RSS, expired/evicted key rates và write errors.
- Kết quả kiểm tra version/invalidation, không chỉ hit rate.
- Kế hoạch rollback và cảnh báo khi `SET OOM` hoặc `evicted_keys/s` tăng.

### Câu hỏi tự kiểm tra

- Một Redis `GET` trả `nil` có nói được key vừa expired, evicted hay DEL không?
- Key còn TTL 30 phút có thể bị `allkeys-lru` loại không?
- `TTL = -1` và `TTL = -2` khác nhau ra sao?
- Redis hết hạn key có cần đợi application gửi DEL không?
- `noeviction` có ngăn tất cả key hết TTL hoặc bị xóa chủ động không?
- Vì sao `volatile-lru` có thể báo OOM dù tên policy là “lru”?
- `allkeys-lfu` có bảo đảm không bao giờ evict key hot không?
- `maxmemory` có bằng `used_memory_rss` hoặc container hard limit không?
- Vì sao Redis `-OOM` và container `OOMKilled` là hai loại sự cố khác nhau?
- Với cache thuần, DB đã trả value nhưng Redis PUT OOM, request có nhất thiết phải 500 không?
- Với Redis giữ idempotency key, có thể bỏ qua lỗi OOM và báo giao dịch thành công không?
- Lệnh `UNLINK` có nghĩa memory RSS giảm ngay tức thì không?
- Vì sao tăng TTL có thể làm eviction churn tệ hơn?
- Vì sao không được lấy `evicted_keys` làm thước đo số invalidation do writer?
- Single-flight chống duplicate load có tự bảo vệ loader cũ ghi sau evict không?
- Metrics nào giúp phân biệt TTL burst với working set vượt RAM?
- Vì sao không nên trộn cache có thể mất với lock/session/idempotency trên một Redis allkeys-lru chung?
- Làm cách nào chứng minh chỉnh maxmemory/policy đã giảm p99, DB QPS và OOM **mà không vi phạm độ mới**?

**Kết luận:** Trong **Redis cho cache**, **expiration** là key hết TTL, **eviction** là Redis tự loại key do áp lực bộ nhớ theo policy, **DEL/UNLINK** là xóa chủ động, còn **Redis OOM** là lệnh cần thêm memory bị từ chối khi không thể hoặc không được giải phóng đủ chỗ. Những sự kiện này có thể cùng tạo cache miss hoặc lỗi ghi nhưng cần **biện pháp khác nhau**. Hãy đo `expired_keys`, `evicted_keys`, `maxmemory`, used memory/RSS, cache GET/SET errors, API p95/p99 và DB QPS; thiết kế TTL, policy, admission, fallback và version guard theo freshness contract. Chỉ khi đó **DATA_CACHING** mới giảm độ trễ và tải nguồn mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng.
