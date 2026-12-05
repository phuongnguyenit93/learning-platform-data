# Giới hạn thao tác quét hoặc xóa hàng loạt trên môi trường thật

> **Học phần:** DATA_CACHING · **Chương:** Redis cho cache

Giả sử một phiên bản ứng dụng mới thay đổi định dạng value trong Redis. Nhóm vận hành muốn xóa hàng triệu key cũ có tiền tố `course-public:v2:` trước khi chuyển sang `v3`. Lệnh `KEYS course-public:v2:*` có vẻ tiện để tìm key, rồi một script có thể `DEL` tất cả. Trên Redis production đang gánh traffic, cách làm này có thể tạo **đỉnh CPU và độ trễ**, chiếm nhiều bộ nhớ tại client, làm cache miss hàng loạt và dồn truy vấn về database. Nguy hiểm hơn, một pattern quá rộng có thể xóa key của **tenant khác hoặc namespace khác**.

Redis cung cấp các công cụ như `SCAN` để duyệt tăng dần và `UNLINK` để tách việc xóa key khỏi phần thu hồi bộ nhớ nặng. Nhưng **dùng SCAN không tự biến một tác vụ xóa hàng loạt thành an toàn**: tổng công việc vẫn tỷ lệ với keyspace, có thể lặp hoặc bỏ lỡ key khi dữ liệu đổi, và những lệnh xóa liên tiếp vẫn tạo áp lực Redis, replica, mạng và nguồn dữ liệu.

Bài học này thuộc module **DATA_CACHING**: thiết kế cache để giảm độ trễ và tải nguồn mà vẫn giữ tính đúng đắn, độ mới và dung lượng. Chúng ta sẽ thiết kế thao tác quét/xóa có **phạm vi rõ, ngân sách tài nguyên, dry-run, giới hạn tốc độ, khả năng dừng, theo dõi và kế hoạch khôi phục**; liên hệ cache key, TTL, invalidation, stampede, Redis Cluster, Caffeine L1 và Spring Cache.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `KEYS` và xóa hàng loạt không kiểm soát là rủi ro trên Redis production.
2. Dùng `SCAN` với `MATCH`, `COUNT`, `TYPE` theo đúng ngữ nghĩa **cursor-based, incremental, không phải snapshot**.
3. Hiểu vì sao `SCAN` có thể trả **trùng key, batch rỗng và số phần tử khác COUNT**.
4. Phân biệt `DEL`, `UNLINK`, `EXPIRE` và quản lý namespace/generation bằng TTL.
5. Thiết kế công cụ **dry-run mặc định**, allowlist namespace, kiểm tra quyền, batch giới hạn, rate limit, deadline, kill switch và thống kê.
6. Xử lý race giữa người quét/xóa và writer, nguy cơ stale fill sau invalidation và cold-cache stampede.
7. Hiểu Redis Cluster cần duyệt đúng **từng shard/primary**, không mặc định một `SCAN` quét toàn cluster.
8. Đo CPU, p95/p99, memory, lazy-free backlog, Redis/DB QPS, cache hit và kiểm thử có kiểm soát trước rollout.

## 2. Tại sao thao tác quản trị cache dễ gây sự cố?

Một cache được xây dựng để giữ **hot working set** trong RAM. Khi có một job quét tất cả key, nó dùng chung Redis event loop, network và tài nguyên máy với request thật. Khi job xóa key đang được truy cập, các lần GET sau sẽ **miss**, rồi ứng dụng phải tải nguồn hoặc gọi downstream service.

~~~mermaid
flowchart LR
    Users["Traffic người dùng"] --> API["API instances"]
    API --> Redis["Redis cache"]
    Redis -->|"Miss"| DB["DB / nguồn"]
    Job["Cleanup job: scan + delete"] --> Redis
    Job -.->|"Xóa working set"| Miss["Cache misses tăng"]
    Miss --> DB
    DB -.->|"Độ trễ tăng"| API
~~~

Một công việc tưởng như chỉ “dọn bộ nhớ Redis” có thể đồng thời làm **Redis chậm đi** và **database quá tải**. Vấn đề không nằm duy nhất ở câu lệnh, mà còn ở thời điểm chạy, kích thước key, lượng key bị xóa, tỉ lệ truy cập và khả năng tái nạp.

### 2.1. Bốn loại tác động

| Tác động | Vì sao xảy ra | Dấu hiệu |
| --- | --- | --- |
| **Chặn hoặc kéo dài xử lý Redis** | Lệnh duyệt toàn keyspace hoặc xóa object lớn phải làm nhiều việc | Redis latency, slowlog, CPU tăng |
| **Tăng bộ nhớ/tải client** | Lấy hàng triệu key trong một response và giữ ở RAM | Client OOM, network burst |
| **Mất hit rate** | Key nóng bị xóa hàng loạt | Redis miss, source QPS, p99 API tăng |
| **Sai phạm vi/tính đúng đắn** | Pattern rộng, tenant/namespace sai, writer đang cập nhật | Dữ liệu bị xóa nhầm, cold reads hoặc stale fill |

Đối với cache tái tạo được, xóa nhầm value thường không mất dữ liệu gốc, nhưng vẫn có thể làm **gián đoạn dịch vụ**, chi phí tăng và phát sinh stale/permission bugs khi loader nạp lại từ nguồn chưa đủ mới.

### 2.2. Quy tắc thực hành

**Không lấy một yêu cầu “xóa cache” làm giấy phép quét toàn bộ Redis.** Trước tiên hỏi: những key nào thật sự sai? Có thể xóa **đúng key**, **đổi generation**, **để TTL tự hết** hoặc **chuyển namespace** thay vì tìm/xóa mọi key không?

## 3. KEYS: tại sao nguy hiểm trên production?

Ví dụ:

~~~redis
KEYS course-public:v2:*
~~~

`KEYS` duyệt keyspace để liệt kê những key phù hợp pattern. Độ phức tạp của nó là **O(N)** theo tổng số key trong database Redis đang được quét. Một pattern hẹp **không đồng nghĩa Redis chỉ phải kiểm tra đúng vài key** trong kiểu tra cứu này.

### 3.1. Vấn đề của KEYS

- Redis phải xử lý một lượng công việc lớn trong **một lệnh**, làm tăng thời gian những lệnh khác phải chờ.
- Response có thể chứa một danh sách key khổng lồ, tạo áp lực memory trên Redis/client và network.
- Nếu client tiếp tục gửi `DEL` cho toàn bộ danh sách, xóa và cache miss có thể bùng phát cùng lúc.
- Một pattern `*` hoặc pattern có ký tự đại diện sai có thể mở rộng phạm vi bất ngờ.

Không suy rằng `KEYS some-prefix:*` sẽ nhẹ chỉ vì prefix “có vẻ cụ thể”. Trên môi trường thật, lượng key biến đổi theo tenant, thời gian và traffic.

### 3.2. KEYS có hoàn toàn bị cấm?

Không nhất thiết. Nó có thể hữu ích trên **Redis thử nghiệm riêng, dataset nhỏ và giới hạn**, hoặc trong công cụ phát triển khi biết rõ keyspace. Nhưng nó **không phải mặc định an toàn cho tác vụ quản trị production**, đặc biệt với dữ liệu lớn hoặc latency SLO chặt chẽ.

### 3.3. Anti-pattern nguy hiểm

~~~text
keys = redis.KEYS("*")
for each key in keys:
    redis.DEL(key)
~~~

Đừng triển khai logic này như một nút “Clear cache” trong API người dùng. Nó vừa có chi phí liệt kê không giới hạn, vừa không có phạm vi, giới hạn tốc độ hay cơ chế kiểm tra key còn đúng mục tiêu sau khi được liệt kê.

## 4. SCAN: duyệt key theo từng bước

`SCAN` dùng **cursor** để duyệt keyspace tăng dần qua nhiều lần gọi. Một phiên duyệt bắt đầu với cursor `0`; Redis trả về **cursor tiếp theo** và một danh sách key. Lặp đến khi cursor trả về `0`.

Ví dụ trên **Redis thử nghiệm** với prefix riêng:

~~~redis
SCAN 0 MATCH demo:course:v3:* COUNT 100
~~~

Kết quả có dạng khái niệm:

~~~text
1) "42"                   # cursor tiếp theo
2) 1) "demo:course:v3:735"
   2) "demo:course:v3:736"
~~~

Tiếp tục:

~~~redis
SCAN 42 MATCH demo:course:v3:* COUNT 100
~~~

Lặp theo cursor thực tế được trả về; `42` chỉ là **ví dụ**, không phải giá trị cố định. Cursor là token do Redis trả, ứng dụng **không tự tăng cursor** như số trang.

### 4.1. Sơ đồ vòng lặp SCAN

~~~mermaid
flowchart TD
    Start["Cursor = 0"] --> Call["SCAN cursor MATCH phạm_vi COUNT hint"]
    Call --> Receive["Nhận nextCursor và batch keys"]
    Receive --> Evaluate["Lọc/kiểm tra, ghi metric, xử lý theo budget"]
    Evaluate --> Done{"nextCursor = 0?"}
    Done -->|"Không"| Throttle["Rate limit / deadline / kill switch"]
    Throttle --> Call
    Done -->|"Có"| End["Một vòng duyệt hoàn thành"]
~~~

### 4.2. COUNT là **gợi ý công việc**, không phải giới hạn cứng

`COUNT 100` **không đảm bảo chính xác 100 key trả về**, cũng không phải giới hạn tuyệt đối về số key mỗi vòng hoặc thời gian Redis xử lý. Redis có thể trả **0 key nhưng cursor vẫn khác 0**; một số cấu trúc/encoding có thể khiến số phần tử trả về khác đáng kể COUNT.

Vì vậy một client an toàn cần:

1. Chấp nhận batch rỗng mà vẫn tiếp tục theo cursor.
2. Xử lý batch lớn hơn dự tính bằng **chunk nhỏ tại client**.
3. Theo dõi thời gian từng lệnh `SCAN` và lượng bytes trả về.
4. Không đặt `COUNT` lớn vô hạn chỉ để giảm số round trip.

### 4.3. MATCH là bộ lọc, không phải bảo đảm bảo mật

`MATCH demo:course:v3:*` chỉ lọc key trả về theo **glob-style pattern**. Nó không tự làm việc quét có chi phí O(số key có prefix), không kiểm tra tenant authorization và không chống xóa nhầm.

Redis glob pattern có ký tự đại diện như `*`, `?`, `[...]`. Nếu ghép dữ liệu người dùng chưa được kiểm tra vào pattern, ý nghĩa mẫu có thể mở rộng. Nên dùng **namespace/prefix được cấu hình tĩnh, allowlisted** và xác minh lại key theo quy tắc canonical của ứng dụng trước khi xóa.

### 4.4. TYPE lọc kiểu key

Ở Redis hỗ trợ tùy chọn `TYPE` cho `SCAN`, có thể lọc kiểu dữ liệu Redis:

~~~redis
SCAN 0 MATCH demo:course:v3:* TYPE string COUNT 100
~~~

`TYPE string` nói về **kiểu Redis** của key, không phải JSON DTO, schema version hay quyền sở hữu của value. Redis String value chứa JSON và chứa bytes nén đều có type `string`. Không coi `TYPE` là bộ lọc an toàn cho tenant hoặc phiên bản.

## 5. SCAN không phải snapshot và không trả mỗi key đúng một lần

Đây là ràng buộc quan trọng nhất khi dùng `SCAN` cho cleanup.

### 5.1. Một key có thể xuất hiện nhiều lần

Trong một vòng duyệt, Redis **có thể trả cùng một key nhiều lần**. Nếu job tăng bộ đếm “đã quét 100.000 key” theo tổng số phần tử nhận được, con số đó có thể lớn hơn số **key duy nhất**.

Khi hành động xử lý có side effect, nó nên **idempotent**. `UNLINK key` hai lần không xóa hai object khác nhau nếu không có writer tái tạo key, nhưng **trong lúc có writer**, lần thứ hai có thể xóa **value mới** được tạo lại giữa hai lần quét. Đó là lý do không thể chỉ dựa vào idempotence của câu lệnh.

### 5.2. Key thêm hoặc xóa trong khi duyệt

Nếu Redis có writer đồng thời:

~~~text
T0: Job bắt đầu SCAN namespace v2.
T1: API tạo key v2 mới.
T2: API xóa một key v2 cũ.
T3: Job kết thúc vòng SCAN.
~~~

Kết quả của key được tạo/xóa giữa vòng duyệt **không có snapshot isolation**: có thể được trả hoặc không được trả. Ngay cả một vòng duyệt đã tới cursor 0 cũng **không bảo đảm namespace sẽ trống** nếu writer vẫn có thể tạo key mới.

### 5.3. Key tồn tại liên tục trong vòng duyệt

Một vòng `SCAN` hoàn chỉnh trên keyspace ổn định về mặt tồn tại có bảo đảm tìm thấy các phần tử tồn tại trong toàn bộ vòng theo ngữ nghĩa Redis, nhưng vẫn có thể trả duplicate. Đảm bảo này **không thay thế snapshot** và có giới hạn khi dữ liệu đang thay đổi, thay topology hoặc duyệt cluster.

### 5.4. Không dừng vì batch rỗng

Sai:

~~~text
nextCursor, keys = SCAN(cursor)
if keys is empty:
    stop
~~~

Đúng:

~~~text
cursor = 0
do:
    cursor, keys = SCAN(cursor, MATCH pattern, COUNT hint)
    process(keys)
while cursor != 0
~~~

**Chỉ cursor quay về 0 mới biểu thị một vòng duyệt kết thúc**, không phải số lượng key trả về trong một lần gọi.

## 6. SCAN ít gây chặn hơn KEYS, nhưng không miễn phí

So sánh:

| Đặc điểm | `KEYS pattern` | `SCAN cursor MATCH pattern` |
| --- | --- | --- |
| Cách duyệt | Một lệnh duyệt lớn | Nhiều bước theo cursor |
| Chi phí tổng khi duyệt toàn bộ | O(N) | Vẫn O(N) trên toàn vòng duyệt, theo giả định |
| Tác động một lệnh | Có thể rất lớn khi N lớn | Thường nhỏ hơn, có thể điều chỉnh COUNT |
| Trả tất cả kết quả một lần | Có | Không, chia nhiều lần |
| Snapshot nhất quán | Không là snapshot transaction | **Không** |
| Có thể trả key trùng | Không phải tính năng chính | **Có thể** |
| Chạy nhiều client cùng lúc | Dễ gây áp lực | Vẫn có thể gây áp lực nếu quá nhiều job |
| Phù hợp cleanup có giới hạn | Không nên mặc định | **Có thể**, khi có budget và kiểm soát |

“Không blocking” trong quảng bá `SCAN` không có nghĩa không có thời gian xử lý CPU trong Redis. Nó là lệnh có **lượng công việc thường nhỏ hơn mỗi lượt**, giúp ứng dụng xen các request khác. Nếu đặt COUNT rất lớn, quét lặp không nghỉ hoặc đồng thời 50 job, hệ vẫn có thể bị ảnh hưởng nghiêm trọng.

### 6.1. Tổng thời gian có thể vẫn dài

Với 10 triệu key và khoảng 1.000 key/quãng xử lý hiệu dụng, job có thể cần rất nhiều vòng Redis round trip để quét hết. Mục tiêu production không phải “xong càng nhanh càng tốt bằng mọi giá”, mà là **xong trong maintenance budget mà không phá latency SLO**.

### 6.2. Không dùng SCAN như API phân trang người dùng

Cursor `SCAN` không phải thứ tự ổn định, không sắp xếp theo tên key và không có snapshot. Không phù hợp với yêu cầu “trang 2 của tất cả key” hay tổng số key chính xác khi hệ đang ghi. Một giao diện quản trị cần inventory chính xác nên dùng metadata/index hoặc nguồn quản trị được thiết kế riêng.

## 7. DEL và UNLINK: cùng làm mất key, khác cách thu hồi bộ nhớ

`DEL key` loại key và thu hồi dữ liệu theo đường thực thi của Redis, có thể tốn thời gian nếu object có cấu trúc lớn. `UNLINK key` **tách key khỏi keyspace ngay** để các GET sau không tìm thấy, nhưng phần thu hồi bộ nhớ nặng được xử lý **bất đồng bộ** khi phù hợp.

~~~redis
DEL demo:course:v3:735
UNLINK demo:course:v3:736
~~~

### 7.1. So sánh

| Yếu tố | `DEL` | `UNLINK` |
| --- | --- | --- |
| Key biến mất với request Redis khác | Khi lệnh thực thi | Khi lệnh thực thi |
| Thu hồi bộ nhớ value | Có thể làm nhiều việc trên đường lệnh | Có thể đẩy phần thu hồi nặng sang background |
| Rủi ro chặn event loop bởi object lớn | Thường đáng quan tâm hơn | Thường giảm phần chi phí giải phóng nặng |
| Bộ nhớ RSS giảm ngay sau lệnh? | Không bảo đảm allocator/OS trả ngay | **Không**; background reclaim có độ trễ |
| Xóa key sai phạm vi? | Có nếu key sai | **Có nếu key sai** |
| Ngăn cache stampede? | Không | **Không** |

**UNLINK không “xóa chậm để vẫn GET được”.** Key bị detach khỏi keyspace trong thao tác, chỉ việc thu hồi bộ nhớ được hoãn. Đừng dùng UNLINK để kỳ vọng API tiếp tục hit trong quá trình xóa.

### 7.2. Khi nào ưu tiên UNLINK?

Khi phải xóa key có value lớn hoặc cấu trúc Redis chứa nhiều phần tử, `UNLINK` thường là lựa chọn tốt để giảm thời gian giải phóng đồng bộ. Nhưng nó không phải công tắc cho phép xóa không giới hạn:

- Hàng triệu UNLINK vẫn gây **cache misses**.
- Redis vẫn phải tìm key, xử lý lệnh và cập nhật keyspace.
- Background lazy-free có thể tạo **backlog và áp lực CPU/RAM**.
- Replication, AOF/persistence và network cũng phải được tính trong workload.

### 7.3. Không khẳng định RAM sẽ giảm tức thời

Nếu job UNLINK nhiều key, `used_memory` và RSS có thể không giảm theo cùng nhịp. Theo dõi các chỉ số lazy-free pending objects (tên thực tế phụ thuộc Redis version) và RAM cùng lúc. Không tạo một job thứ hai chỉ vì RSS chưa giảm trong vài giây mà không biết tiến độ bộ thu hồi bộ nhớ.

## 8. Xóa bằng TTL thay cho quét hàng loạt

Khi một key đã có TTL phù hợp:

~~~redis
SET demo:course:v3:735 "{\"version\":42}" EX 120
~~~

nó sẽ hết hạn theo policy mà không cần job duyệt cả keyspace. Với phần lớn cache value tái tạo được, **TTL là cơ chế dọn cơ bản**, còn xóa hàng loạt nên là ngoại lệ có lý do.

### 8.1. Trường hợp có thể chờ TTL

- Schema v2 không còn được đọc sau release v3 và v2 keys đã được đặt TTL ngắn hữu hạn.
- Dữ liệu công khai eventual consistency chấp nhận tuổi tối đa đã công bố.
- Redis chưa thiếu bộ nhớ; orphan entries tự mất khi hết hạn hoặc eviction.

### 8.2. Trường hợp không thể chỉ chờ TTL

- Quyền truy cập bị thu hồi cần có hiệu lực tức thời.
- Một lỗi caching đã lưu thông tin không được phép chia sẻ.
- Key không có TTL do bug.
- Dung lượng Redis quá cao và cần giảm có kiểm soát trước khi hết TTL.
- Một namespace cũ vẫn bị các writer cũ tạo lại, cần sửa đường ghi/cutover.

Nhưng với yêu cầu **bảo mật tức thời**, một đợt quét kéo dài nhiều phút cũng không đủ. Cần invalidation tại key phụ thuộc hoặc kiểm tra quyền ở nguồn đủ nhất quán trên đường đọc.

### 8.3. Giới hạn tuổi dữ liệu xuyên L1/L2

Nếu Caffeine L1 nạp từ Redis L2, một value sắp hết TTL ở L2 không được tự nhiên trở thành “fresh 60 giây” trong L1 nếu hard freshness cutoff chỉ còn 3 giây. Lưu `loadedAt`/`hardExpiresAt` hoặc generation trong envelope và kiểm tra tại điểm đọc. Xóa L2 cũng **không tự xóa Caffeine local**.

## 9. Đổi namespace hoặc generation: thay cho xóa ngay

Nếu cần bỏ toàn bộ projection v2 khi nâng DTO:

~~~text
Reader phiên bản cũ -> course-public:v2:t17:...
Reader phiên bản mới -> course-public:v3:t17:...
~~~

Các request mới chỉ đọc/ghi v3. Key v2 trở thành **không còn được tham chiếu**, rồi biến mất theo TTL. Đây là cách tránh phải quét/xóa hàng triệu key đúng lúc deploy.

### 9.1. Generation cho query/page cache

Một danh mục có các trang cache:

~~~text
category-generation:t17:c42             -> 19
category-page:v3:t17:c42:g19:p0:s20       -> [...]
~~~

Khi membership thay đổi, tăng generation lên 20; request mới đọc generation hiện hành và dùng `g20`. Các key `g19` có thể hết hạn tự nhiên. Điều kiện:

1. Generation phải được lấy từ nguồn đủ mới/được điều phối đáng tin cậy.
2. Writer cũ không được tiếp tục publish vào generation mới với nội dung của generation cũ.
3. Caffeine L1 ở mỗi JVM không được giữ generation cũ quá freshness SLO.
4. TTL của namespace cũ phải hữu hạn, hoặc cần một cleanup riêng sau cutover.

### 9.2. TTL và version không thay thế nhau

Versioned key giảm khả năng reader mới dùng bytes của schema cũ; TTL giới hạn dung lượng mồ côi. Nhưng **sourceVersion** vẫn cần để tránh loader đọc replica cũ rồi ghi vào key generation mới; thay namespace không làm nguồn đọc tự nhất quán.

## 10. Trước khi xóa: định nghĩa phạm vi thật chặt

Một đề xuất “xóa cache khóa học” chưa đủ thông tin để chạy job. Cần xác định:

| Thuộc tính | Câu hỏi bắt buộc |
| --- | --- |
| **Cache namespace** | Chỉ `course-public:v2` hay cả permission, search, counts? |
| **Tenant / region** | Tenant 17 hay toàn bộ tenant? Có ranh giới GDPR/bảo mật? |
| **Contract version** | v2 đã bị ngừng ghi/đọc chưa? |
| **Source** | Dữ liệu có tái tạo được không, DB chịu được bao nhiêu miss? |
| **Key format** | Prefix canonical có delimiters rõ, có glob chars không? |
| **Tổng key/bytes** | Dự kiến bao nhiêu key, memory, hot-key share? |
| **TTL còn lại** | Có thể để tự hết không? |
| **Bên liên quan** | Owner dịch vụ, DBA/SRE, người chịu trách nhiệm rollback |
| **Cửa sổ vận hành** | Peak traffic, deployment, replication lag, source capacity |
| **Dừng và khôi phục** | Có kill switch, deadline, observability, prewarm không? |

### 10.1. Scope theo prefix rõ ràng

Nếu chỉ định xóa key v2 của tenant 17, pattern có thể là:

~~~text
course-public:v2:tenant=17:*
~~~

Tránh:

~~~text
course*
*735*
*
~~~

Những pattern rộng có thể bắt query/page cache, quyền, tenant khác hoặc namespace ứng dụng khác. Prefix phải được hiểu theo **schema key thực tế**, không dựa vào việc nhìn giống tên.

### 10.2. Không ghép raw input vào glob

Nếu admin nhập chuỗi `tenant=17*` và ứng dụng ghép trực tiếp thành `MATCH`, phạm vi có thể mở rộng. Nên validate tenant ID là số/UUID theo contract; tạo pattern từ các thành phần đã escape/canonicalize và **allowlist loại cache**. Không coi ACL Redis là lý do cho phép pattern tùy ý.

### 10.3. RBAC và tách quyền quét/xóa

Quyền “được xem thống kê cache” không nhất thiết đồng nghĩa “được xóa hàng triệu key”. Cân nhắc tách một job/service vận hành chuyên trách có:

- Tài khoản Redis chỉ được phép thao tác trong phạm vi cần thiết theo khả năng ACL/kiến trúc.
- Danh sách namespace được duyệt riêng, không cho request gọi `FLUSHALL`.
- Audit có người yêu cầu, lý do, phạm vi, chế độ dry-run, giới hạn và kết quả.
- Hai bước review/approval cho cleanup quy mô lớn theo quy định tổ chức.

**Lưu ý:** ACL command/key pattern là lớp bảo vệ bổ sung; không thay ứng dụng kiểm tra scope và tránh lệnh có thể xóa nhầm khi chạy với quyền quá rộng.

## 11. Quy trình production: dry-run rồi mới thực thi có giới hạn

Thực hành nên đi theo các pha rõ ràng:

~~~mermaid
flowchart TD
    A["Yêu cầu cleanup có phạm vi"] --> B["Xác minh owner, key contract, TTL"]
    B --> C["Dry-run: SCAN lấy mẫu và ước lượng"]
    C --> D{"Phạm vi và capacity đủ an toàn?"}
    D -->|"Không"| E["Bỏ xóa; chọn TTL/version hoặc thu hẹp scope"]
    D -->|"Có"| F["Chạy canary nhỏ"]
    F --> G{"Latency, DB QPS, miss ổn?"}
    G -->|"Không"| H["Kill switch / dừng, đánh giá lại"]
    G -->|"Có"| I["Quét và xóa chunk nhỏ, rate limited"]
    I --> J["Giám sát Redis, L1, DB và abort threshold"]
    J --> K["Kết thúc cursor, ghi audit / reconciliation"]
~~~

### 11.1. Pha 0: thiết kế trước khi chạy

- Chứng minh vì sao không thể giải quyết bằng exact-key eviction, TTL hoặc namespace generation.
- Ước lượng **key count, bytes và hit traffic** của tập đích.
- Kiểm tra **đường tái nạp**, replica lag, latency nguồn và source QPS budget.
- Xác nhận writer cũ đã ngừng tạo key đích nếu mục tiêu là dọn sạch vĩnh viễn.

### 11.2. Pha 1: dry-run mặc định

Dry-run **chỉ SCAN và ghi số liệu**, không gửi `DEL`/`UNLINK`. Thu mẫu key, kiểm tra prefix, TTL và kích thước từ một **mẫu nhỏ**. Không kéo cả danh sách hàng triệu key về RAM chỉ để “đếm chính xác”.

Một vòng SCAN đầy đủ có thể dùng ước lượng số key trong thời điểm quan sát, nhưng vì duplicates và writes đồng thời, **không nên công bố là số lượng chính xác**. Cần ghi rõ tính gần đúng và thời điểm đo.

### 11.3. Pha 2: canary nhỏ

Ví dụ giới hạn minh họa:

~~~text
Canary: tối đa 100 key được duyệt rõ
Max delete rate: 20 key/s
Max job duration: 30s
Abort khi DB QPS hoặc API p99 vượt ngưỡng đã phê duyệt
~~~

Những con số này **không phải khuyến nghị mặc định** cho mọi hệ thống; chọn theo benchmark Redis, traffic thực và source capacity. Quan trọng là có **ngưỡng đo được** và dừng khi thấy tín hiệu xấu.

### 11.4. Pha 3: chạy chia nhỏ và có thể dừng

Giai đoạn thực thi dùng cursor, **batch nhỏ**, rate limit, deadline và kiểm tra kill switch thường xuyên. Nếu Redis/DB đang quá tải, job có thể dừng giữa vòng; nó không cần coi “quét chưa hết keyspace” là lý do để tiếp tục bằng mọi giá.

### 11.5. Pha 4: đối soát

Ghi nhận số key đã xem/đã gửi unlink/số key thực sự bị loại, tổng thời gian, lỗi, retry và ảnh hưởng SLO. Nếu mục tiêu là dọn namespace không còn writer, có thể chạy một vòng xác minh **read-only** sau đó, nhưng không tuyên bố một scan chứng minh vĩnh viễn không còn key trong hệ đang ghi.

## 12. Pseudocode cleanup có ngân sách

Ví dụ sau là **mã giả vận hành**, không phải công cụ có quyền mặc định chạy vào production:

~~~text
cleanup(redisPrimary, approvedScope, plan):
    require plan.operatorApproval and plan.scopeAllowlisted
    require plan.dryRun == true OR plan.explicitExecutionApproval
    require noActiveWritersForRetiredNamespace OR plan.hasRaceMitigation

    cursor = "0"
    stats = new Counters()

    do:
        assert not plan.killSwitchTriggered()
        assert not plan.deadlineExceeded()

        nextCursor, keys = redisPrimary.SCAN(
            cursor, MATCH=plan.fixedPattern, COUNT=plan.scanCountHint)

        for key in keys:
            if not matchesCanonicalNamespace(key, approvedScope):
                stats.rejectedOutOfScope += 1
                continue
            stats.seen += 1  # có thể gồm duplicate

            if plan.dryRun:
                recordBoundedSample(key)  # không giữ tất cả key trong RAM
                continue

            if plan.killSwitchTriggered() OR plan.deadlineExceeded():
                stopSafely()

            tokenBucket.acquire(1)   # giới hạn key/s trên cả job
            recheckDeletionSafetyIfNeeded(key, approvedScope)
            result = redisPrimary.UNLINK(key)  # một key/command
            stats.unlinkAffected += result
            observeLatencyErrorsAndAbortThresholds()

        cursor = nextCursor
        sleepOrYieldIfRequired()
    while cursor != "0"

    return stats
~~~

Đừng xem `recheckDeletionSafetyIfNeeded` như một kiểm tra atomic nếu nó chỉ `GET` rồi `UNLINK`: writer có thể đổi key **giữa** hai lệnh. Với namespace còn writer, cần một giao thức **conditional delete** có fencing hoặc chuyển sang generation để tránh xóa bản mới.

### 12.1. Giới hạn cả tốc độ SCAN lẫn UNLINK

Token bucket chỉ cho `UNLINK` chưa đủ: dry-run quét rất nhanh vẫn chiếm CPU/network Redis. Cần giới hạn **SCAN calls/s**, COUNT hint, số job đồng thời và thời gian thực thi, đồng thời quan sát p99.

### 12.2. Giới hạn retry

Redis timeout sau `UNLINK` không cho biết chắc command đã chạy chưa. Retry có thể không nguy hiểm nếu namespace **đã ngừng ghi và key không bị tái tạo**, nhưng với writer đang hoạt động, retry muộn có thể xóa một value mới. Retry phải có deadline, idempotency assumptions và policy theo generation/namespace.

### 12.3. Không lưu toàn bộ key vào List trước khi xóa

Sai:

~~~text
allKeys = []
while cursor != 0:
    allKeys.addAll(SCAN(...))
UNLINK(allKeys)
~~~

Cách này làm client dễ OOM, trì hoãn việc xóa và khiến key đã liệt kê trở nên **lỗi thời** trước khi thực thi. Nên xử lý theo từng chunk, ghi thống kê thay vì tích lũy toàn bộ.

## 13. Redis-cli: ví dụ đọc an toàn trên môi trường thử nghiệm

Các ví dụ dưới đây chỉ dùng namespace `demo:`, không nhằm xóa dữ liệu thật.

### 13.1. Tạo dữ liệu thử

~~~bash
redis-cli SET demo:course:v3:735 v42 EX 120
redis-cli SET demo:course:v3:736 v19 EX 120
redis-cli SET demo:other:v1:1 x EX 120
~~~

### 13.2. Duyệt thủ công theo cursor

~~~bash
redis-cli SCAN 0 MATCH 'demo:course:v3:*' COUNT 100
~~~

Lấy cursor từ kết quả để gọi tiếp cho tới khi nhận cursor `0`. Không tự thay bằng số trang.

### 13.3. Redis-cli scan mode

~~~bash
redis-cli --scan --pattern 'demo:course:v3:*'
~~~

`redis-cli --scan` thực hiện duyệt theo cursor cho bạn và in các key tìm được. **Đừng pipe trực tiếp đầu ra vào lệnh xóa trên production**; không có giới hạn tốc độ, xác minh scope và kiểm soát race chỉ từ một pipe. Một lệnh in hàng triệu key cũng có thể làm terminal/log/storage quá tải, nên kết hợp giới hạn output theo cách không lẫn với cơ chế cleanup thật.

### 13.4. Đo một key mẫu

~~~bash
redis-cli TYPE demo:course:v3:735
redis-cli PTTL demo:course:v3:735
redis-cli MEMORY USAGE demo:course:v3:735
~~~

Đó là phép kiểm tra key **cụ thể**, không nên gọi `MEMORY USAGE` cho hàng triệu key một cách đồng thời không giới hạn. `MEMORY USAGE` cho thông tin theo cách Redis ước lượng/lưu trữ, không đồng nghĩa RSS sẽ giảm chính xác bằng số đó sau `UNLINK`.

### 13.5. Xóa một key demo được chọn tường minh

~~~bash
redis-cli UNLINK demo:course:v3:735
redis-cli EXISTS demo:course:v3:735
~~~

Không dùng câu lệnh demo này để suy rằng xóa 1 triệu key sẽ có latency/tác động tương đương 1 key.

## 14. Giới hạn batch/pipeline trong Redis

Khi có 10.000 key đích, gửi mỗi `UNLINK` rồi đợi response mới gửi tiếp có thể tốn nhiều RTT. **Pipelining** có thể giảm round trip, nhưng cần giới hạn số command/bytes trong một batch.

~~~text
for chunk of at most 50 approved keys:
    pipeline:
        UNLINK key1
        UNLINK key2
        ...
        UNLINK keyN
    await responses
    check abort thresholds
    rateLimitNextChunk()
~~~

### 14.1. Pipeline không phải transaction

Pipeline là cách client gửi nhiều command mà không chờ từng response. Nó **không** cung cấp atomicity cho toàn batch, không tự rollback nếu một lệnh lỗi và không đảm bảo snapshot của các key được quét.

### 14.2. Vì sao không gửi một UNLINK với hàng nghìn key?

`UNLINK k1 k2 ...` hỗ trợ nhiều key trên Redis standalone, nhưng một command cực lớn vẫn tốn thời gian xử lý và tạo burst. Trong Redis Cluster, **multi-key command thường phải thỏa cùng hash slot**; danh sách key khác slot có thể báo `CROSSSLOT`.

Để tương thích cluster, có thể **pipelining các lệnh UNLINK một-key** qua client cluster-aware và rate limit từng shard; hoặc grouping theo slot khi thực sự cần multi-key operation và đã kiểm tra driver. Không dùng `UNLINK` nhiều key xuyên slot rồi kỳ vọng client luôn tự tách lệnh.

### 14.3. Chọn kích thước batch dựa trên đo

Ví dụ 20–100 key/chunk chỉ để hình dung. Nên xác định theo:

- Redis RTT và p99 trong lúc có user traffic.
- Bytes trả về của `SCAN` và kích thước key.
- Sức chịu đựng của background lazy free, replication/AOF.
- Mức Redis ops/s và CPU đang sử dụng.
- Source QPS tăng khi các key nóng biến mất.

Nếu p99 vượt ngưỡng, job cần **giảm batch/rate hoặc dừng**, không tự tăng COUNT để hoàn thành nhanh.

## 15. Redis Cluster: phải duyệt từng primary/shard

Redis Cluster dùng **16.384 hash slot**, các slot được phân cho Redis primary. `SCAN` là lệnh duyệt keyspace **trên node mà lệnh được thực thi**. Một lệnh `SCAN` gửi tới một node Redis Cluster không mặc nhiên trả về mọi key trong toàn cluster.

~~~mermaid
flowchart TD
    Job["Cleanup coordinator"] --> M["Lấy topology primary + slot ownership"]
    M --> A["Primary A: SCAN cursor A"]
    M --> B["Primary B: SCAN cursor B"]
    M --> C["Primary C: SCAN cursor C"]
    A --> Stats["Thống kê / phạm vi / rate budgets"]
    B --> Stats
    C --> Stats
~~~

### 15.1. Một cursor cho mỗi node

Không dùng cursor của A để tiếp tục ở B; cursor thuộc **một vòng duyệt trên một node**. Nếu cluster resharding trong lúc job chạy, key có thể chuyển owner và được thấy nhiều lần hoặc không nằm trong vòng đang thực hiện theo kỳ vọng ban đầu. Với cleanup quan trọng, cần kiểm soát topology change, reconciliation và versioned namespace.

### 15.2. Không quét replica rồi xóa primary theo suy đoán

Replica có độ trễ replication; danh sách key đọc từ replica có thể khác primary tại thời điểm xóa. Các thao tác write như `UNLINK` thực hiện ở primary, và việc quét từ replica không tạo snapshot có thẩm quyền cho primary. Dùng topology/driver phù hợp và xác nhận semantics trên Redis version đang chạy.

### 15.3. Cấu hình client có thể khác nhau

Một số API/driver cung cấp cách quét toàn cluster hoặc `SCAN` theo từng node, số khác chỉ quét một connection. **Không được mặc định một lời gọi `RedisTemplate.scan()` quét mọi primary trong mọi chế độ và phiên bản**. Kiểm tra thực tế với cluster có key trên nhiều slot, cả khi chuyển slot/`MOVED`/`ASK`.

### 15.4. Rate limit theo node lẫn toàn cụm

Nếu 5 primary cùng cleanup, rate limit 100 UNLINK/s **mỗi primary** có thể thành 500 UNLINK/s toàn cụm. Phải có cả **global budget** theo nguồn/cụm và **per-node budget** theo sức chịu đựng của từng shard. Cùng lúc theo dõi DB QPS vì các key từ nhiều shard có thể nạp lại cùng một database.

## 16. Spring Data Redis: quét có kiểm soát

Với ứng dụng Spring, có thể dùng `ScanOptions` và `Cursor` để duyệt tăng dần. Ví dụ này **chỉ đọc một tập mẫu** trong namespace `demo:`, không xóa:

~~~java
import java.io.IOException;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisKeySampler {
    public List<String> sample(StringRedisTemplate redis)
            throws IOException {
        Set<String> keys = new LinkedHashSet<>();
        ScanOptions options = ScanOptions.scanOptions()
            .match("demo:course:v3:*")
            .count(128)
            .build();

        try (Cursor<String> cursor = redis.scan(options)) {
            while (cursor.hasNext() && keys.size() < 100) {
                String key = cursor.next();
                if (key.startsWith("demo:course:v3:")) {
                    keys.add(key);
                }
            }
        }
        return List.copyOf(keys);
    }
}
~~~

`StringRedisTemplate`, `Cursor`, `ScanOptions` và API `scan` phụ thuộc phiên bản Spring Data Redis và topology. Đoạn này minh họa **đóng cursor, giới hạn RAM và lọc lại prefix**; kiểm tra driver có quét tất cả shard hay chỉ connection hiện tại trước khi sử dụng trong cluster. Thao tác sample dừng khi đã đủ 100 key, **không** tuyên bố đã duyệt hết namespace.

### 16.1. Cấu hình RedisCacheWriter khi clear cache

Một số phiên bản Spring Data Redis hỗ trợ **BatchStrategies.scan(batchSize)** trong `RedisCacheWriter`, thay cho chiến lược xóa dựa trên `KEYS` cho một số thao tác như `Cache.clear()`. Ví dụ ý tưởng cấu hình:

~~~java
RedisCacheWriter writer =
    RedisCacheWriter.nonLockingRedisCacheWriter(
        connectionFactory,
        BatchStrategies.scan(500));

RedisCacheManager manager = RedisCacheManager.builder(writer)
    .cacheDefaults(cacheConfiguration)
    .build();
~~~

Để đưa đoạn này vào dự án, cần import đúng `RedisCacheWriter`, `BatchStrategies`, `RedisCacheManager` và cung cấp các bean thực. **Phải xác minh support của driver, chế độ Cluster, API Spring Data Redis và lệnh Redis thực chạy**: không phải mọi tổ hợp driver/cluster đều hỗ trợ quét toàn namespace theo cùng cách. Hơn nữa, `BatchStrategies.scan(500)` **không tự thêm** approval, rate limit, kill switch hay bảo vệ source khỏi cache stampede.

### 16.2. Spring Cache @CacheEvict(allEntries = true)

~~~java
@CacheEvict(cacheNames = "coursePublicV3", allEntries = true)
public void invalidateAllCourseViews() {
    // Không tự động là thao tác nhẹ trên Redis.
}
~~~

Một annotation có thể trông vô hại nhưng provider `Cache.clear()` có thể dẫn đến **xóa hàng loạt** theo chiến lược cache writer. Không để endpoint người dùng gọi `allEntries=true` tùy ý trên cache lớn. Ưu tiên evict key phụ thuộc chính xác hoặc generation bump khi hợp đồng cho phép.

### 16.3. Spring @Cacheable và namespace khác nhau

`@Cacheable(cacheNames = "coursePublicV3")` không nói rõ key Redis cuối cùng nếu `RedisCacheManager` còn thêm prefix/cache name hoặc cấu hình custom. Trước khi chạy cleanup, phải xác minh **physical key pattern thực tế**, tránh suy pattern từ mỗi annotation. Sai một dấu phân cách hoặc prefix có thể làm job không tìm thấy key hoặc quét quá rộng.

## 17. Race giữa SCAN và xóa khi vẫn có writer

Vấn đề không chỉ là một key bị liệt kê trùng. Key có thể đổi **nội dung** sau khi job nhìn thấy nó:

~~~mermaid
sequenceDiagram
    participant Job as Cleanup job
    participant Redis
    participant Writer as API writer
    Job->>Redis: SCAN -> thấy course:v2:735
    Writer->>Redis: SET course:v2:735 newValue EX 120
    Job->>Redis: UNLINK course:v2:735
    Note over Redis: NewValue vừa ghi cũng bị xóa
~~~

Nếu namespace đã **retired** và mọi writer ngừng ghi, rủi ro thấp hơn. Nếu namespace vẫn hoạt động, xóa theo pattern là **không phải invalidation chính xác**.

### 17.1. Recheck trước xóa chưa đủ

~~~text
value = GET K
if value.version == oldVersion:
    UNLINK K
~~~

Writer có thể cập nhật K **giữa** `GET` và `UNLINK`. Muốn “chỉ xóa nếu value còn phiên bản cũ”, phải dùng **atomic compare-and-delete** (Lua/Redis Function hoặc giao thức khác được kiểm chứng) tại Redis, và đảm bảo value/version được kiểm tra cùng scope. Với key đa shard, điều kiện phải thỏa ràng buộc slot/atomicity tương ứng.

### 17.2. Không viết một script quét cả keyspace bên trong Lua

Redis script được chạy nguyên tử về mặt không xen lệnh khác trong thời gian thực thi. Nếu đưa một vòng duyệt/xóa hàng triệu key vào script, nó có thể **giữ Redis bận lâu**, đúng điều ta đang muốn tránh. Chỉ dùng script cho **kiểm tra và xóa một key hoặc nhóm rất nhỏ trong một slot**, không thay SCAN phân đợt bằng một EVAL khổng lồ.

### 17.3. Retire namespace trước cleanup

Một phương án an toàn hơn:

~~~text
Giai đoạn 1: Deploy reader/writer sử dụng namespace v3.
Giai đoạn 2: Xác minh không còn writer nào tạo v2.
Giai đoạn 3: Cho v2 hết TTL hoặc cleanup v2 trong rate budget.
Giai đoạn 4: Xác minh v2 giảm theo kỳ vọng; dọn metadata theo quy trình.
~~~

Khi writer vẫn tồn tại ở phiên bản cũ, phải lên kế hoạch rolling deployment/canary kỹ, không bắt đầu xóa v2 chỉ vì một instance mới đã sẵn sàng.

## 18. Invalidation chính xác khác xóa hàng loạt

Một transaction đổi khóa học 735:

~~~text
DB COMMIT course v43
  -> invalidate course-public:v3:t17:vi:id735
  -> invalidate category page/count phụ thuộc nếu cần
  -> fan-out tới Caffeine L1
~~~

Đây là **dependency invalidation**. Nó có thể cần nhiều key, nhưng tập đích được xác định theo thay đổi nghiệp vụ; không phải “quét Redis rồi xóa mọi key liên quan bằng pattern tùy ý”.

### 18.1. Stale fill sau invalidation

~~~text
T0 Loader A đọc replica version 41.
T1 Writer COMMIT primary version 42.
T2 Invalidation xóa Redis key cũ.
T3 Cleanup job cũng UNLINK một số key.
T4 Loader A hoàn tất, SET Redis version 41 EX 120.
~~~

Xóa bao nhiêu lần cũng không bảo đảm cache đúng nếu loader cũ có thể **ghi lại giá trị lỗi thời** sau xóa. Cần sourceVersion, generation/fencing hoặc kiểm tra nguồn đủ mới tại điểm publish. Lệnh `SET EX` đặt TTL nguyên tử, **không** chứng minh version 41 còn hợp lệ.

### 18.2. Caffeine L1 giữ bản sao độc lập

Redis L2 đã bị xóa không có nghĩa API B với Caffeine L1 sẽ miss ngay. Cần local invalidation fan-out, TTL ngắn, reconnect resync hoặc version check tùy freshness SLO. Một cleanup Redis đơn lẻ không phải chính sách thu hồi quyền truy cập tức thời.

### 18.3. Query/page/collection dễ bị bỏ sót

Nếu course 735 chuyển danh mục:

~~~text
course-public:735
category-page:old-category:*
category-page:new-category:*
category-count:old/new
search-results:filters-involving-course
~~~

Quét tất cả `category-page:*` có thể là phản ứng quá rộng. Có thể dùng group generation hoặc dependency mapping để vô hiệu hóa chính xác các tập hợp bị ảnh hưởng, giảm cache misses và tránh xóa dữ liệu không liên quan.

## 19. Cache stampede sau khi xóa diện rộng

Giả sử API phục vụ 10.000 GET/giây, Redis hit ratio ban đầu 95%, nghĩa là theo mô hình đơn giản còn khoảng **500 lần đọc nguồn/s**. Một cleanup xóa 50% working set nóng có thể khiến lượng miss tăng mạnh, thậm chí đạt nhiều nghìn request/s vào nguồn.

~~~text
Trước: R = 10.000/s, hit = 95%  -> source ≈ 500/s
Sau xóa: hit tạm xuống 50%     -> source ≈ 5.000/s

=> Tải nguồn có thể tăng gấp 10 lần theo giả định.
~~~

Con số chỉ minh họa; thực tế còn Caffeine L1, coalescing, negative caching, TTL, traffic distribution và failures. Nhưng điểm chính là: **cleanup phải được budget theo source capacity**, không chỉ Redis CPU.

### 19.1. Giảm tải sau xóa

- Chỉ xóa đúng namespace/keys không còn hợp lệ.
- Bỏ cache theo **generation**, để key cũ tự hết hạn nếu có thể.
- Làm cleanup ngoài peak traffic và **ramp** từng phần.
- Prewarm hot keys từ nguồn đủ mới trước hoặc sau cutover theo kế hoạch.
- Dùng single-flight Caffeine trong từng instance và coordination cho hot key chung khi thực sự cần.
- Giới hạn đồng thời/truy cập database bằng bulkhead, queue có giới hạn và deadline.
- Dùng SWR/stale-if-error **chỉ** cho dữ liệu có hợp đồng cho phép cũ; không trả stale permission.

### 19.2. Xóa “trọn vẹn” chưa chắc là mục tiêu đúng

Nếu Redis đang giữ v2 đã retired và reader mới chỉ đọc v3, việc để v2 tự expire có thể **tốt hơn** một purge gây tải. Khi dùng namespace version, key v2 không còn tham gia request nên tác động chính là memory, không phải freshness. Cân nhắc memory headroom và TTL trước khi quyết định chạy cleanup.

## 20. Khi nào cần FLUSHDB hoặc FLUSHALL?

`FLUSHDB` xóa các key của database được chọn; `FLUSHALL` tác động rộng hơn tới toàn bộ các database trên Redis instance theo semantics/version. Đây là thao tác **phạm vi cực lớn**, không dùng để xóa một namespace hoặc một tenant.

Các biến thể asynchronous như `FLUSHDB ASYNC`/`FLUSHALL ASYNC` chuyển một phần việc thu hồi memory sang nền, nhưng key vẫn bị loại theo phạm vi lệnh và **cache misses vẫn xảy ra**. “ASYNC” không biến thao tác thành không nguy hiểm.

### 20.1. Trường hợp có thể chấp nhận

Một Redis instance **cô lập hoàn toàn** dành riêng cho môi trường test, có kế hoạch tái tạo dữ liệu và được người có trách nhiệm cho phép. Trong production đa dịch vụ/đa tenant, không dùng các lệnh này để giải quyết một sự cố nhỏ của một cache name.

### 20.2. Bảo vệ bằng quyền vận hành

Tách service account quản trị, giới hạn quyền lệnh nguy hiểm, audit và cơ chế phê duyệt. Lập danh sách “không chạy khi không có approval” cho `FLUSHALL`/`FLUSHDB` và script xóa rộng. Không cấp một nút trong dashboard gọi trực tiếp các lệnh này chỉ vì cần “clear cache” nhanh.

## 21. Metrics và điều kiện dừng cleanup

Một cleanup job cần dashboard cùng lúc ở **job, Redis và ứng dụng/nguồn**:

| Metric logic | Nhìn điều gì? | Cách dùng |
| --- | --- | --- |
| `cache_cleanup_scan_calls_total` | Số lệnh SCAN đã thực hiện | Phát hiện job quét quá gấp |
| `cache_cleanup_candidates_total` | Số key xuất hiện trong kết quả | Có thể gồm duplicates |
| `cache_cleanup_out_of_scope_total` | Key không đạt whitelist | Phát hiện pattern sai |
| `cache_cleanup_unlink_affected_total` | Số key thực sự bị loại theo response | Không đồng nghĩa số key unique ban đầu |
| `cache_cleanup_rate_keys_per_second` | Tốc độ xóa | So với approved budget |
| `cache_cleanup_errors_total` | Timeout, rejection, CROSSSLOT, permission | Dừng khi vượt threshold |
| `redis_command_latency_seconds` | p95/p99 SCAN/UNLINK/GET | Tác động tới traffic khác |
| `redis_cpu_utilization` | CPU/shard | Phát hiện căng tài nguyên |
| `redis_used_memory_bytes` | Memory và fragmentation | Đo hiệu quả cleanup |
| `redis_lazyfree_pending_objects` | Backlog thu hồi background nếu Redis cung cấp | Tránh enqueue quá nhanh |
| `redis_evicted_keys_total` | Eviction do maxmemory | Phân biệt cleanup với eviction |
| `cache_hit_ratio` | L1/L2 theo cache name | Xem working set bị ảnh hưởng |
| `db_source_reads_total` | DB QPS, connection pool wait | Phát hiện miss storm |
| `api_request_duration_seconds` | p95/p99 và lỗi | Điều kiện dừng vì người dùng |
| `invalidation_lag_seconds` | Freshness sau DB commit | Không đánh đổi correctness |

Tên metric chỉ mang tính minh họa; xác nhận metric nào Redis/exporter/Micrometer thực sự có và bổ sung instrumentation khi cần. Không đặt full cache key, user ID hay raw token vào label vì cardinality và nguy cơ lộ dữ liệu.

### 21.1. Ví dụ điều kiện dừng

~~~text
STOP nếu:
  - API p99 vượt SLO trong cửa sổ quan sát đã quy định
  - DB pool wait/timeout hoặc QPS vượt budget đã duyệt
  - Redis GET p99 tăng vượt giới hạn
  - Redis lazy-free pending backlog tăng không kiểm soát
  - Out-of-scope keys > 0
  - Redis topology đang failover/resharding ngoài kế hoạch
  - Có cảnh báo security/authorization hoặc dữ liệu sai
  - Hết thời hạn job hoặc operator kích hoạt kill switch
~~~

Không nên đặt threshold chung cho mọi dự án; xác định baseline, SLO và giới hạn từ số liệu thực. Điều kiện dừng phải nằm trong **code thực thi** chứ không chỉ ghi trên ticket.

### 21.2. Kill switch có nghĩa gì?

Kill switch ngăn **gửi thêm** lệnh SCAN/UNLINK. Nó không “undo” các lệnh đã được Redis xử lý, không ngăn background free đã được khởi động và không khiến cache value đã xóa xuất hiện lại. Khi cần khôi phục, dùng **prewarm/refill từ nguồn đủ mới**, không rollback bằng cách đưa bytes cũ thiếu version vào cache.

## 22. Ma trận kiểm thử

| Ca | Dàn dựng | Kết quả mong đợi |
| --- | --- | --- |
| Dry-run chỉ đọc | Job không có execution approval | Không gửi DEL/UNLINK |
| Scope đúng | Chỉ `demo:course:v2:t17:*` | Không chạm key tenant 18 hoặc namespace khác |
| Pattern có glob từ input | User nhập `*`/`?` | Bị từ chối/escape, không mở rộng scope |
| SCAN trả batch rỗng | Cursor vẫn khác 0 | Job tiếp tục, không kết thúc sớm |
| SCAN trả duplicate | Cùng key xuất hiện hai lần | Thống kê rõ và xử lý race theo policy |
| SCAN trả >COUNT | Lượng key lớn hơn hint | Client chunk giới hạn, không OOM |
| Writer tạo key khi scan | Namespace vẫn có writer | Không tuyên bố sạch tuyệt đối sau một pass |
| Writer cập nhật key sau scan | Job đã thấy key cũ | Không xóa value mới trái hợp đồng |
| Redis timeout khi UNLINK | Response bị mất | Không retry xóa nhầm key tái tạo |
| Large Redis collection | Key có hàng nghìn phần tử | So DEL/UNLINK impact và lazy-free backlog |
| Redis Cluster nhiều shard | Key rải trên nhiều slot | Quét đúng từng primary, cursor riêng |
| Redis Cluster reshard | Slot owner đổi giữa job | Phát hiện topology change, dừng/reconcile |
| Multi-key UNLINK cross-slot | Hai key khác slot | Không dựa vào command không hợp lệ |
| Pipeline quá lớn | 10.000 command cùng batch | Job giới hạn batch/bytes và latency |
| Redis high load | GET p99 tăng khi scan | Abort/rate limit hoạt động |
| DB hot-key burst | Xóa key nóng nhận nhiều GET | Single-flight/bulkhead bảo vệ nguồn |
| Caffeine còn L1 | Redis key đã UNLINK | Không giả định mọi instance đã invalidated |
| Wrong source version | Loader replica cũ ghi lại | Version/generation guard |
| Negative cache | Key không tồn tại hoặc source timeout | Không cache timeout thành NOT_FOUND |
| Namespace v2 retired | Reader chuyển hết sang v3 | Không còn writer v2, TTL cleanup hiệu quả |
| ACL hạn chế | Service bình thường gọi FLUSHALL | Bị từ chối theo quyền/cấu hình |
| Kill switch | Operator yêu cầu dừng giữa vòng | Không gửi thêm lệnh xóa |
| Spring Cache clear | `allEntries=true` trên cache lớn | Strategy thực được kiểm chứng và có guard |

### 22.1. Test race bằng barrier

~~~text
T0: Redis có course:v2:735 = v41.
T1: Cleanup SCAN thấy key này; dừng trước UNLINK.
T2: Writer ghi course:v2:735 = v42, kèm TTL.
T3: Cho cleanup tiếp tục.
T4: GET course:v2:735.

ASSERT:
  - Nếu namespace active, cleanup không được vô điều kiện xóa v42.
  - Nếu namespace retired, writer cũ phải bị chặn từ bước cutover.
  - Job ghi nhận đúng trạng thái và không claim snapshot tuyệt đối.
~~~

Test tương tự nên chạy trên Redis tích hợp khi cần chứng minh CAS/script correctness. Mock `SCAN` đơn giản không tái hiện đủ sự đổi topology hoặc lệnh mạng đã thành công nhưng response bị mất.

## 23. Bài tập tình huống

Một nền tảng học trực tuyến có:

- Redis Cluster gồm **4 primary**, tổng cộng khoảng **8 triệu key**.
- 8 instance Spring Boot, mỗi instance có Caffeine L1.
- API đạt **10.000 GET/s**; Redis hit ratio 95% vào thời điểm bình thường.
- PostgreSQL primary và một read replica; replica có lúc chậm 2 giây.
- Một namespace cũ `course-public:v2:tenant=17:*` chiếm khoảng 2 triệu key, giá trị có TTL từ 30 phút tới **không có expiry** do một bug cũ.
- Release mới sử dụng `course-public:v3:tenant=17:*`.
- Một số JVM cũ vẫn có khả năng tạo key v2 khi rolling deployment chưa kết thúc.

Nhóm đề xuất:

1. Dùng `KEYS course-public:v2:*` trên một Redis node.
2. Kéo toàn bộ danh sách về RAM của ứng dụng quản trị.
3. Gửi `DEL` hoặc `UNLINK` mọi key cùng lúc.
4. Nếu Redis chậm, tăng COUNT lên 100.000 để quét cho nhanh.
5. Coi công việc hoàn tất khi một lệnh SCAN trả **batch rỗng**.
6. Dùng `@CacheEvict(allEntries=true)` như cách thay thế mà không kiểm tra cache writer.

**Câu hỏi:**

1. Vì sao `KEYS` và một đợt xóa hàng triệu key có thể ảnh hưởng p99 API ngay cả khi chỉ tác động cache?
2. Một lệnh SCAN trên một Redis Cluster primary có đủ nhìn toàn bộ 8 triệu key không?
3. `COUNT 100.000` có phải số key tối đa chắc chắn trong mỗi response không?
4. Vì sao phải đợi tất cả writer cũ ngừng ghi v2 trước khi cleanup?
5. Nếu mục tiêu chỉ là ngừng **đọc v2**, có lựa chọn nào thay vì purge ngay?
6. DEL và UNLINK khác nhau ở đâu? UNLINK có khiến key vẫn đọc được trong khi thu hồi memory không?
7. Với 10.000 GET/s, khi hit ratio tạm giảm 95% xuống 50%, source QPS theo mô hình giản lược thay đổi thế nào?
8. Thiết kế dry-run/canary/rate limit/abort/kill switch cho namespace tenant 17.
9. Làm sao giảm rủi ro loader từ replica cũ ghi stale value sau khi key bị xóa?
10. Nêu ít nhất sáu metric và năm ca kiểm thử để quyết định có thực hiện cleanup hay không.

### 23.1. Gợi ý lời giải

**1.** `KEYS` duyệt O(N) trong một command, response có thể lớn; xóa working set làm cache miss bùng phát, đẩy QPS/latency về DB. Redis và source có thể cùng căng.

**2.** Không. `SCAN` là duyệt node, cần topology-aware scan đúng từng primary/shard; resharding/failover đòi theo dõi và reconciliation.

**3.** Không. COUNT là hint, có thể ít, nhiều hoặc batch rỗng khi cursor chưa tới 0. Duyệt kết thúc khi cursor = 0.

**4.** Nếu còn writer v2, vừa quét vừa xóa có thể xóa bản mới, bỏ sót key mới và lặp mãi. Retire namespace trước, xác minh triển khai và tính tương thích rolling deployment.

**5.** Reader và writer cùng dùng v3, để key v2 có TTL tự expire; với key TTL=-1, cân nhắc cleanup có giới hạn **sau cutover** hoặc điều chỉnh expiry theo một quy trình đã được duyệt.

**6.** DEL có thể thu hồi memory đồng bộ tốn thời gian; UNLINK detach key ngay và phần thu hồi nặng chạy nền. UNLINK không giữ key đọc được sau khi lệnh thành công.

**7.** Trước: `10.000×(1−0,95)=500 source reads/s`. Sau: `10.000×(1−0,50)=5.000 source reads/s`. Tải có thể tăng khoảng 10 lần nếu không có L1/coalescing/budget khác.

**8.** Chọn pattern chính xác `course-public:v2:tenant=17:*`, audit/approval, dry-run lấy mẫu và thống kê, canary rất nhỏ, rate limit SCAN + UNLINK mỗi node và toàn cụm, theo dõi Redis p99/CPU/lazy-free backlog và DB QPS, stop khi vượt ngưỡng, không lưu toàn bộ key vào RAM.

**9.** Dùng sourceVersion/commit watermark, primary/verified replica, generation/fencing tại điểm publish. `SCAN`/`UNLINK` không ngăn stale fill và Redis DEL không xóa Caffeine L1.

**10.** Đo Redis GET p99, cleanup ops/s, memory/lazy-free pending, key count/bytes theo shard, hit/miss L1/L2, DB QPS/pool wait, API p95/p99, invalidation lag, stale fill rejected, số key out-of-scope. Test dry-run, scope, SCAN duplicates/batch rỗng, concurrent writes, cluster multi-shard/reshard, Redis timeout, kill switch, source miss storm và Spring Cache clear strategy.

## 24. Checklist vận hành trước khi quét hoặc xóa hàng loạt

~~~text
Đã hỏi vì sao cần xóa, thay vì exact eviction/TTL/generation chưa?
Redis key pattern đã xác nhận từ physical key format thật chưa?
Scope có cache name, tenant, region, schema version và delimiter rõ không?
Pattern có được tạo từ allowlist thay vì raw user input không?
Có dry-run mặc định và approval riêng cho thực thi không?
Đã đo hoặc ước lượng số key/bytes/hotness của tập đích chưa?
Reader/writer namespace cũ đã ngừng ghi trước cleanup chưa?
Nếu Redis Cluster, đã biết topology và quét từng primary đúng chưa?
Có cursor riêng cho mỗi node và quy trình khi reshard/failover không?
SCAN COUNT có được coi là hint, không là batch size cứng không?
Job có xử lý batch rỗng, duplicates và keyspace thay đổi không?
Client có giới hạn RAM, không tích lũy toàn bộ key vào List không?
SCAN calls/s và UNLINK/DEL keys/s có cùng ngân sách toàn cụm không?
Có giới hạn batch/pipeline và kiểm tra CROSSSLOT khi multi-key không?
UNLINK có được chọn có hiểu background reclaim và lazy-free backlog không?
Có deadline, abort thresholds và kill switch thật trong code không?
Có log/audit plan ID, scope, operator, thời điểm, kết quả và lỗi không?
DB source có đủ headroom cho cache misses do purge gây ra không?
Caffeine L1 có TTL/invalidation và không giữ data stale ngoài SLO không?
Loader cũ có thể SET sau UNLINK/invalidation không?
SourceVersion/generation và nguồn đọc có chống stale fill không?
Negative cache/permissions có được xử lý theo chính sách riêng không?
@CacheEvict(allEntries=true) đã xác minh RedisCacheWriter batch strategy chưa?
Có đo Redis CPU/p99, DB QPS, hit ratio, memory và application errors không?
Có canary, pause/ramp, prewarm và quy trình stop/restart an toàn không?
Đã test glob scope, batch rỗng, duplicates, cluster, race, timeout chưa?
Sau cleanup, có reconciliation hiểu rằng SCAN không phải snapshot không?
FLUSHDB/FLUSHALL đã bị loại khỏi đường xóa namespace bình thường chưa?
~~~

**Ghi nhớ:** Trên Redis production, **không lấy `KEYS` và xóa đồng loạt làm chiến lược mặc định**. `SCAN` giúp chia công việc duyệt thành nhiều bước nhưng **không phải snapshot, COUNT không là giới hạn cứng và toàn vòng vẫn tốn tài nguyên**. `UNLINK` giảm phần thu hồi bộ nhớ đồng bộ nhưng **vẫn xóa key ngay và làm tăng cache misses**. Cách vận hành an toàn là **giới hạn scope, dry-run, canary, rate limit, theo dõi và kill switch**; tốt hơn nữa, ưu tiên **TTL, exact-key invalidation hoặc namespace/generation** khi chúng đáp ứng mục tiêu. Đừng đánh đổi độ trễ, tính đúng đắn, an toàn đa tenant và tải nguồn chỉ để hoàn thành một đợt cleanup nhanh.
