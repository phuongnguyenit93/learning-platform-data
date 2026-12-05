# Phân biệt cache, nguồn dữ liệu chính và hàng đợi công việc

## 1. Ba vai trò dữ liệu thường bị nhầm lẫn

Một ứng dụng có thể giữ cùng một thông tin ở database, cache và message queue. Cả ba đều chứa byte hoặc object, nhưng chúng tồn tại để giải quyết ba vấn đề khác nhau:

- **Nguồn dữ liệu chính (source of truth):** nơi có thẩm quyền quyết định trạng thái nghiệp vụ hiện tại. Dữ liệu ở đây cần được bảo vệ bằng transaction, constraint, durability, backup và quy tắc cập nhật rõ ràng.
- **Cache:** bản sao hoặc kết quả tính toán được giữ để truy cập nhanh hơn. Cache có thể hết hạn, bị eviction hoặc xóa rồi dựng lại từ nguồn chính.
- **Hàng đợi công việc (work queue):** nơi giữ công việc đang chờ xử lý hoặc cần retry. Một item chỉ được xem là hoàn tất theo hợp đồng khi worker xử lý thành công và acknowledge/commit phù hợp.

Phân biệt đúng ba vai trò này giúp ứng dụng kiểm soát heap, off-heap, disk, thread, connection pool và tải nền. Nếu dùng cache làm nơi lưu công việc duy nhất, eviction có thể làm mất việc cần thực hiện. Nếu dùng queue như cache, consumer có thể lấy mất item mà caller khác đang cần đọc. Nếu dùng nguồn chính để phục vụ mọi lần đọc mà không có cache, database có thể chịu tải không cần thiết.

Trong module RUNTIME_RESOURCE_MANAGEMENT, bài này tập trung vào:
- Quyền quyết định dữ liệu và vòng đời của từng bản sao.
- Độ bền, freshness, consistency và khả năng phục hồi.
- Cache-aside, read-through, write-through và invalidation.
- Queue lifecycle, acknowledgement, retry, ordering và dead-letter.
- Outbox để phối hợp database transaction với công việc bất đồng bộ.
- Backpressure, giới hạn memory và capacity planning.
- Metrics, failure modes và kiểm thử.

## 2. Bảng so sánh nhanh

| Thuộc tính | Nguồn dữ liệu chính | Cache | Hàng đợi công việc |
|---|---|---|---|
| Mục đích | Lưu trạng thái có thẩm quyền | Giảm latency và tải đọc | Chuyển giao công việc cần xử lý |
| Vai trò của dữ liệu | Bản ghi gốc | Bản sao hoặc dữ liệu suy ra | Lệnh, sự kiện hoặc job đang chờ |
| Có thể xóa tùy ý? | Không | Thường có, theo policy | Không nếu chưa hoàn tất hoặc có bản lưu bền tương đương |
| Khi đầy | Từ chối/điều tiết ghi, mở rộng có kiểm soát | Evict, từ chối cache hoặc bypass | Backpressure, reject producer hoặc lưu bền |
| Khi process crash | Phục hồi theo durability/backup | Có thể dựng lại | Phải phục hồi item chưa ack nếu queue có yêu cầu durable |
| Truy cập | Query theo khóa/index | Lookup nhanh theo key | Consumer nhận item theo cơ chế phân phối |
| Kết thúc vòng đời | Retention/archive/delete theo nghiệp vụ | TTL, eviction, invalidation | Ack/commit, retry hoặc dead-letter |
| Sai lầm nguy hiểm | Mất hoặc ghi sai dữ liệu gốc | Stale data, memory leak, stampede | Mất việc, xử lý trùng, backlog tăng |

Một hệ thống có thể dùng Redis cho cả cache và queue, nhưng cách dùng đó không làm hai vai trò trở thành một. Cần chọn data structure, persistence, eviction policy, consumer protocol và failure handling theo semantics mong muốn.

## 3. Nguồn dữ liệu chính: nơi quyết định trạng thái nghiệp vụ

Nguồn dữ liệu chính là nơi ứng dụng dựa vào để xác định trạng thái có thẩm quyền. Thường là relational database, nhưng cũng có thể là document store, object store, event log hoặc một hệ thống chuyên biệt.

Ví dụ:
- Số dư tài khoản có thẩm quyền nằm trong database ledger.
- File upload đã hoàn tất nằm trong object storage và metadata tương ứng.
- Trạng thái đơn hàng nằm trong database nghiệp vụ.
- Lịch sử sự kiện bất biến có thể được giữ trong event log có durability.

Nguồn chính cần bảo vệ các invariant nghiệp vụ bằng transaction, unique constraint, foreign key, version check, conditional write hoặc cơ chế tương đương. Nó cũng cần backup/restore và quy trình khôi phục đã được kiểm thử.

### 3.1. Nguồn chính không nhất thiết là một máy duy nhất

Một hệ thống có thể phân vùng dữ liệu hoặc dùng nhiều store theo bounded context. Với mỗi loại dữ liệu, phải xác định rõ hệ thống nào có thẩm quyền cập nhật và giải quyết conflict.

Nếu hai database đều cho phép cập nhật cùng một sự thật mà không có quy tắc đồng bộ, ứng dụng có hai nguồn quyết định và có thể phát sinh split-brain ở tầng nghiệp vụ.

### 3.2. Không coi bản sao đọc là nguồn chính

Read replica, search index, materialized view và analytics store có thể phục vụ đọc nhanh nhưng thường có độ trễ đồng bộ. Chúng không nên được dùng để quyết định giao dịch cần trạng thái mới nhất nếu consistency contract không cho phép.

Ví dụ, kiểm tra số dư qua replica rồi ghi debit ở primary có thể tạo race. Quyết định cuối cùng phải được bảo vệ tại nơi có thẩm quyền ghi.

### 3.3. Durability và backup là hai lớp khác nhau

Commit thành công không thay thế backup. Replication có thể sao chép cả thao tác xóa nhầm hoặc corruption. Nguồn chính cần backup, point-in-time recovery hoặc cơ chế phục hồi phù hợp; phải kiểm tra khả năng restore chứ không chỉ kiểm tra job backup chạy thành công.

## 4. Cache: bản sao có thể tái tạo

Cache lưu kết quả đọc, object đã tính toán hoặc dữ liệu tham chiếu để giảm chi phí truy cập. Cache có thể nằm trong heap JVM, direct/off-heap memory, Redis, Memcached hoặc một tầng CDN.

Ví dụ:
- Thông tin hồ sơ ít thay đổi.
- Kết quả cấu hình theo tenant.
- Metadata sản phẩm.
- Kết quả query phổ biến.
- Tokenized response hoặc nội dung đã render có thời hạn.

Cache thường tối ưu cho lookup theo key. Nó có thể dùng TTL, LRU/LFU, size limit, admission policy hoặc invalidation theo sự kiện.

### 4.1. Cache miss phải có đường đi rõ ràng

Khi cache miss, ứng dụng đọc nguồn chính hoặc nơi có thẩm quyền, sau đó có thể đưa kết quả vào cache. Nếu nguồn chính không sẵn sàng, phải có policy: trả lỗi, dùng stale data được cho phép hay dùng fallback.

Không trả dữ liệu giả mặc định chỉ để tránh cache miss nếu điều đó có thể bị hiểu là trạng thái nghiệp vụ thật.

### 4.2. Cache có thể mất mà không mất sự thật

Một cache đúng nghĩa có thể bị xóa toàn bộ và dựng lại từ nguồn chính. Thời gian rebuild có thể ảnh hưởng latency và tải database, nhưng việc xóa cache không được làm mất đơn hàng, thanh toán hoặc công việc chưa xử lý.

Nếu mất cache làm mất dữ liệu duy nhất của nghiệp vụ, dữ liệu đó thực chất không phải cache; nó cần durability và ownership của nguồn chính hoặc queue.

## 5. Hàng đợi công việc: giữ việc chưa hoàn tất

Work queue giữ job hoặc message để worker xử lý sau. Item thường mô tả điều cần làm hoặc sự kiện đã xảy ra:
- Gửi email xác nhận.
- Tạo thumbnail.
- Đồng bộ dữ liệu sang hệ thống khác.
- Xử lý file upload.
- Tính báo cáo nền.
- Gửi webhook.
- Retry một operation tạm thời thất bại.

Queue có thể là in-memory queue trong process, durable broker hoặc bảng job trong database. Khác biệt quan trọng là item có sống sót qua process/host crash hay không.

### 5.1. In-memory queue và durable queue

In-memory queue nhanh và đơn giản, nhưng item có thể mất khi process restart hoặc crash. Nó phù hợp cho công việc best-effort hoặc khi producer có thể tạo lại công việc.

Durable queue ghi item vào storage có persistence/replication phù hợp để worker có thể tiếp tục sau crash. Durability không miễn phí: cần disk, network, replication, retention và vận hành broker.

Chọn theo hậu quả khi mất job. Công việc gửi email có thể được tạo lại từ trạng thái nghiệp vụ trong một số hệ thống; lệnh chuyển tiền hoặc cập nhật dữ liệu bắt buộc cần cơ chế durable và kiểm soát trùng lặp.

### 5.2. Queue không phải nơi lưu kết quả cuối cùng

Queue thường giữ item đến khi được acknowledge hoặc hết retention. Kết quả nghiệp vụ nên được ghi vào nguồn chính hoặc một result store có hợp đồng riêng. Đừng kỳ vọng message biến mất sau ack là bằng chứng đầy đủ về trạng thái nghiệp vụ.

### 5.3. Queue khác event log

Queue thường phân phối công việc cho một consumer hoặc một nhóm consumer; sau ack, item có thể được loại khỏi queue. Event log thường giữ chuỗi sự kiện trong retention window để nhiều consumer độc lập đọc lại bằng offset riêng.

Một nền tảng có thể cung cấp cả queue và log semantics, nhưng cần xác định rõ: consumer có thể replay không, ack có xóa item không, ordering theo partition ra sao và retention kéo dài bao lâu.

## 6. Không dùng cache thay queue hoặc queue thay cache

Cache và queue khác nhau ở quyền truy cập và điều kiện kết thúc:

- Cache: nhiều request có thể đọc cùng một key; entry có thể bị eviction mà không cần consumer xác nhận.
- Queue: item được giao cho consumer theo protocol; worker phải ack/commit hoặc để item được retry.
- Cache freshness: quan tâm dữ liệu còn mới đến mức nào.
- Queue completion: quan tâm công việc đã được xử lý bền vững hay chưa.

Nếu dùng cache key để ghi nhận "cần gửi email", TTL hết hạn có thể làm mất công việc. Nếu dùng queue để lưu profile cho mọi request, consumer có thể lấy item khỏi queue và request tiếp theo không còn thấy dữ liệu.

Nếu cần một trạng thái công việc có thể query, lưu trạng thái job trong nguồn chính; queue chỉ kích hoạt worker xử lý. Nếu cần kết quả đọc nhanh, cache kết quả đó riêng.

## 7. Cache-aside: mẫu đọc phổ biến

Trong cache-aside, ứng dụng tự điều khiển cache:
1. Đọc cache theo key.
2. Nếu hit, trả kết quả.
3. Nếu miss, đọc nguồn chính.
4. Ghi kết quả vào cache với TTL phù hợp.
5. Trả kết quả.

Ví dụ:

    Product product = cache.get(key);

    if (product == null) {
        product = repository.loadProduct(productId);
        if (product != null) {
            cache.put(key, product, ttl);
        }
    }

    return product;

Mẫu này dễ áp dụng và cache có thể mất mà không ảnh hưởng nguồn chính. Nhưng nhiều request cùng miss một key có thể đồng thời query database, gây cache stampede.

### 7.1. Chống cache stampede

Các kỹ thuật thường dùng:
- Single-flight: chỉ một request load key; request khác chờ cùng kết quả.
- Refresh-ahead: làm mới trước khi TTL hết.
- TTL jitter: thêm độ lệch ngẫu nhiên để nhiều key không hết hạn cùng lúc.
- Stale-while-revalidate: trả dữ liệu cũ trong khoảng được cho phép, đồng thời refresh nền.
- Admission control: giới hạn số lần load miss đồng thời.

Không dùng stale data cho dữ liệu mà nghiệp vụ yêu cầu freshness nghiêm ngặt như authorization hoặc quyết định số dư.

### 7.2. Cache penetration và negative caching

Một key không tồn tại có thể liên tục miss và đánh vào database. Negative caching lưu kết quả "không tồn tại" trong thời gian ngắn để giảm truy vấn lặp.

Negative cache phải có TTL ngắn và được invalidated khi record mới được tạo. Không cache lỗi database hoặc timeout như thể record chắc chắn không tồn tại.

## 8. Freshness, TTL và invalidation

TTL đặt thời gian entry được xem là hợp lệ theo policy. TTL hết không nhất thiết xóa byte ngay lập tức; cache có thể lazy-expire khi lookup hoặc dọn theo chu kỳ.

TTL đơn giản nhưng tạo một khoảng stale window. Nếu dữ liệu thay đổi ngay sau khi cache được nạp, entry cũ có thể tiếp tục được trả cho tới khi hết TTL hoặc bị invalidated.

### 8.1. Invalidate sau write

Một chiến lược phổ biến:
1. Commit thay đổi vào nguồn chính.
2. Xóa hoặc cập nhật cache key liên quan.
3. Request sau đọc lại nguồn chính và nạp cache mới.

Không xóa cache trước commit nếu transaction có thể rollback, vì request khác có thể nạp dữ liệu cũ vào cache ngay trước khi transaction commit.

### 8.2. Race giữa invalidate và cache fill

Một race có thể xảy ra:
1. Request A đọc giá trị cũ từ DB.
2. Request B ghi giá trị mới và invalidate cache.
3. Request A hoàn tất chậm rồi ghi giá trị cũ vào cache.

Cache lại chứa dữ liệu stale dù invalidation đã chạy. Có thể dùng version/fencing token, compare-and-set theo version, khóa per-key hoặc thiết kế read/write path phù hợp.

### 8.3. Cache invalidation qua event/outbox

Nếu cần phát sự kiện invalidation sau database commit, ghi event vào outbox cùng transaction với dữ liệu chính. Worker phát event sau commit; consumer xóa hoặc cập nhật cache.

Outbox tránh dual-write giữa database và broker: không có trường hợp DB commit nhưng process crash trước khi publish mà không để lại dấu vết cần phát. Consumer vẫn phải idempotent vì event có thể được gửi nhiều lần.

## 9. Write-through, write-behind và ranh giới consistency

Các pattern ghi cache có semantics khác nhau:

| Pattern | Trình tự | Đánh đổi |
|---|---|---|
| Cache-aside write | Ghi nguồn chính rồi invalidate cache | Đơn giản, có stale race cần xử lý |
| Write-through | Ghi qua cache layer, layer cập nhật nguồn chính đồng bộ | Tăng latency; cần xử lý lỗi hai bước |
| Write-behind | Ghi cache trước, cập nhật nguồn chính sau | Nhanh nhưng rủi ro mất dữ liệu nếu cache không durable hoặc flush lỗi |
| Refresh-ahead | Nạp mới trước khi entry hết hạn | Giảm miss, cần kiểm soát refresh load |

Write-behind chỉ phù hợp khi chấp nhận rõ cửa sổ dữ liệu chưa được ghi vào nguồn chính và có cơ chế durable log/flush/replay. Không dùng cache volatile làm nơi duy nhất giữ giao dịch quan trọng.

### 9.1. Cache không thay transaction

Nếu hai field cần cập nhật nguyên tử, transaction và constraint nên được bảo vệ ở nguồn chính. Cache có thể được cập nhật sau đó, nhưng không nên là nơi duy nhất quyết định invariant.

### 9.2. Versioning giúp phát hiện dữ liệu cũ

Lưu version hoặc updatedAt cùng cache value có thể giúp từ chối ghi đè bằng bản cũ. Tuy nhiên, timestamp từ nhiều node có thể lệch clock; version tăng đơn điệu từ nguồn chính thường rõ nghĩa hơn.

## 10. Queue lifecycle: enqueue, deliver, process, acknowledge

Một work item thường đi qua các trạng thái:

    CREATED
       |
       | enqueue/persist
       v
    READY
       |
       | deliver/claim
       v
    IN_FLIGHT
       |
       +---- xử lý thành công + ack ----> COMPLETED/REMOVED
       |
       +---- lỗi tạm thời --------------> RETRY/READY
       |
       +---- lỗi không thể xử lý -------> DEAD_LETTER

Với queue visibility timeout hoặc lease-based claim, item có thể trở lại READY nếu worker không ack trước deadline. Worker có thể bị crash sau khi đã tạo side effect nhưng trước khi ack, nên item có thể được giao lại.

Ack chỉ nên thực hiện sau khi kết quả cần thiết đã được ghi bền vững. Nếu ack trước khi lưu kết quả rồi process crash, queue nghĩ công việc hoàn tất trong khi kết quả chưa tồn tại.

### 10.1. Ack sau commit, nhưng side effect ngoài DB vẫn cần idempotency

Nếu worker cập nhật database rồi ack broker:
- Commit DB thành công, process crash trước ack: message được giao lại.
- Ack trước commit DB: process crash có thể làm mất công việc.

Thường chọn commit DB trước ack và làm handler idempotent để xử lý duplicate delivery. Nếu side effect là HTTP/email/broker khác, dùng idempotency key hoặc outbox ở bước tiếp theo.

### 10.2. Visibility timeout không phải thời gian xử lý tối đa

Nếu worker xử lý lâu hơn visibility timeout, queue có thể giao lại item trong khi worker đầu vẫn chạy. Có thể gia hạn visibility/lease khi tiến trình còn khỏe, hoặc đặt timeout phù hợp với p99 processing time và có heartbeat.

Không đặt visibility timeout quá dài đến mức job bị treo làm queue chậm phát hiện; cũng không đặt quá ngắn gây duplicate storm.

## 11. Delivery semantics, retry và dead-letter queue

Các hệ thống queue thường cung cấp một trong các semantics:

- At-most-once: item có thể mất nhưng không được giao lặp theo cơ chế đó.
- At-least-once: item được retry cho tới khi ack hoặc hết policy; duplicate có thể xảy ra.
- Exactly-once: thường chỉ đạt trong phạm vi transaction/protocol nhất định; side effect ngoài hệ thống vẫn cần idempotency.

Trong ứng dụng phân tán, hãy thiết kế handler an toàn khi nhận lại cùng message. Đừng dựa vào giả định message chỉ được giao đúng một lần.

### 11.1. Retry có giới hạn

Retry cần:
- Phân loại lỗi transient và permanent.
- Số lần retry tối đa.
- Exponential backoff và jitter.
- Deadline tổng.
- Retry budget theo dependency.
- Giới hạn concurrency của retry.
- Ghi nhận attempt count và nguyên nhân.

Retry ngay lập tức có thể làm database hoặc API đang quá tải càng quá tải. Không giữ thread, connection hoặc buffer trong lúc backoff nếu có thể giải phóng chúng.

### 11.2. Dead-letter queue

Sau khi vượt retry policy hoặc gặp lỗi permanent, message có thể chuyển vào dead-letter queue (DLQ). DLQ giúp cô lập poison message và cho phép điều tra/replay có kiểm soát.

DLQ không phải thùng rác vô thời hạn. Cần retention, alert, quy trình phân loại, sửa dữ liệu và replay. Trước khi replay, xác định side effect đã xảy ra hay chưa và handler có idempotent không.

## 12. Ordering và partitioning

Một queue có thể bảo đảm ordering toàn cục, theo partition, theo key hoặc không bảo đảm ordering tùy hệ thống.

Nếu các event của cùng order/account cần đúng thứ tự, partition theo aggregate key hoặc dùng sequence/version để consumer phát hiện event đến muộn. Ordering toàn cục thường giới hạn parallelism và throughput.

Nếu worker xử lý song song, message sau có thể hoàn tất trước message trước. Đừng dựa vào thứ tự enqueue để suy ra thứ tự side effect khi consumer concurrency lớn.

## 13. Idempotency: xử lý trùng mà không nhân đôi side effect

At-least-once delivery có thể gửi lại cùng message. Worker nên có một idempotency key ổn định, thường là message ID hoặc business operation ID.

Một pattern database:
1. Bắt đầu transaction.
2. Insert message ID vào bảng processed_messages có unique constraint.
3. Nếu đã tồn tại, bỏ qua side effect nghiệp vụ và commit/ack.
4. Nếu mới, áp dụng thay đổi nghiệp vụ.
5. Commit.
6. Ack message.

Unique constraint giúp hai worker cùng nhận duplicate không cùng áp dụng side effect nếu transaction được thiết kế đúng.

Với side effect bên ngoài database, gửi idempotency key tới API hỗ trợ deduplication hoặc ghi outbox. Không thể đạt exactly-once end-to-end chỉ bằng cách bật một option của broker.

## 14. Outbox và phân biệt nguồn chính với queue

Transactional outbox kết nối database transaction với queue mà không yêu cầu distributed transaction:

    BEGIN;

    UPDATE orders
       SET status = 'PAYMENT_PENDING'
     WHERE order_id = ?;

    INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
    VALUES (?, ?, 'PAYMENT_REQUESTED', ?);

    COMMIT;

Worker đọc outbox theo batch, claim item bằng lock/lease hoặc trạng thái, commit việc claim rồi publish ra broker. Sau publish, cập nhật trạng thái delivered bằng transaction riêng.

Nguồn chính vẫn là database chứa order và outbox record. Broker giữ bản message để phân phối. Nếu publish lặp do worker crash giữa publish và mark-delivered, consumer deduplicate bằng event ID.

### 14.1. Outbox cũng cần cleanup và retention

Outbox table có thể tăng liên tục. Cần:
- Index theo trạng thái và thời gian tạo.
- Batch claim giới hạn.
- Retention cho event đã delivered.
- Archive hoặc partition khi cần.
- Metric backlog và tuổi event cũ nhất.
- Giới hạn payload, tránh lưu blob lớn trực tiếp nếu có thể lưu object reference.

Không xóa event chưa delivered chỉ để giảm kích thước bảng.

## 15. Backpressure và giới hạn capacity

Queue hấp thụ burst nhưng không tạo thêm throughput. Nếu producer tạo việc nhanh hơn worker xử lý trong thời gian dài, backlog tăng không giới hạn.

Một queue hữu hạn cần policy khi đầy:
- Block producer trong giới hạn deadline.
- Reject enqueue và trả lỗi có thể retry.
- Giảm tốc producer qua backpressure.
- Shed low-priority work.
- Spill sang durable storage nếu thiết kế cho phép.
- Tăng worker concurrency trong giới hạn dependency capacity.

Không block event loop hoặc request thread quan trọng vô hạn khi queue đầy. Backpressure cần truyền ngược tới nguồn phát hoặc tạo kết quả overload rõ ràng.

### 15.1. Tốc độ đến và tốc độ xử lý

Nếu arrival rate là 1.000 job/giây và worker hoàn tất 800 job/giây, backlog tăng khoảng 200 job/giây. Tăng queue capacity chỉ kéo dài thời gian trước khi đầy; nó không sửa mất cân bằng throughput.

Tìm nguyên nhân worker chậm: CPU, database, HTTP dependency, file I/O, lock, payload lớn hoặc concurrency quá cao. Có thể tăng worker nếu downstream còn capacity, hoặc giảm producer/admission nếu dependency đã bão hòa.

### 15.2. Queue age quan trọng hơn chỉ queue depth

Depth 10.000 job có thể chấp nhận được nếu worker xử lý nhanh; depth 100 có thể nghiêm trọng nếu job cũ nhất đã chờ 30 phút. Theo dõi oldest message age và processing latency cùng depth.

## 16. Memory budget cho cache và queue

Cache và queue đều có thể tiêu thụ heap/off-heap/disk, nhưng cách budget khác nhau.

Cache budget:
- Maximum entry count hoặc maximum weight/bytes.
- TTL và eviction policy.
- Kích thước key/value.
- Overhead object/map/metadata.
- Số cache region và tenant.
- Heap hoặc off-heap budget.
- Tỷ lệ hit/miss và tốc độ churn.

Queue budget:
- Số item đang ready/in-flight.
- Kích thước message trung bình và p99.
- Số bản copy/serialization buffer.
- Retry/DLQ retention.
- Consumer prefetch và batch size.
- Disk/replication budget nếu durable.
- Số worker và concurrency downstream.

### 16.1. Ước lượng bộ nhớ

Với cache:

    Cache memory ≈ entry count × (average key bytes + value bytes + metadata overhead)

Với in-memory queue:

    Queue memory ≈ queued items × (message bytes + object/queue overhead)

Đây là ước lượng sơ bộ; object header, alignment, index, allocator, duplicate buffers và serialization có thể làm mức dùng thực tế cao hơn. Đo heap histogram, native memory và RSS trong tải đại diện.

### 16.2. Cache eviction và queue overflow khác nhau

Khi cache đầy, eviction có thể loại entry ít được dùng; request sau cache miss và đọc lại nguồn chính.

Khi queue đầy, xóa item cũ hoặc mới có thể làm mất công việc chưa hoàn tất. Chỉ drop nếu policy nghiệp vụ cho phép, ví dụ telemetry best-effort hoặc coalescing trạng thái mới nhất theo key. Với công việc bắt buộc, reject/backpressure hoặc lưu durable là lựa chọn an toàn hơn.

### 16.3. Không cache dữ liệu lớn không có giới hạn

Một cache có TTL nhưng không có size/weight limit vẫn có thể tăng memory rất lớn khi key churn hoặc nhiều tenant. TTL chỉ giới hạn tuổi entry, không đảm bảo tổng số entry bị chặn trong mọi thời điểm.

Đặt cả TTL lẫn maximum size/weight. Với value có kích thước thay đổi, dùng weight theo bytes thay vì chỉ đếm số entry.

## 17. Failure modes và cách xử lý

| Sự cố | Cache | Nguồn dữ liệu chính | Queue |
|---|---|---|---|
| Process restart | Có thể mất; rebuild | Phục hồi từ durable storage/replica/backup | In-memory có thể mất; durable queue cần redeliver |
| Network partition | Miss/stale/không truy cập được | Có thể mất khả năng đọc/ghi theo topology | Producer/consumer có thể retry; backlog tăng |
| Dữ liệu cũ | TTL/invalidation/version | Phải bảo vệ transaction và write ordering | Message có thể trễ; cần version/ordering |
| Quá tải | Evict/bypass hoặc reject | Admission control và bảo vệ DB | Backpressure/reject/retry có giới hạn |
| Entry/message lỗi | Xóa hoặc rebuild | Sửa bằng migration/repair có kiểm soát | Retry rồi DLQ |
| Duplicate | Thường ghi đè theo key/version | Constraint và transaction | Idempotency/deduplication |

### 17.1. Cache outage

Nếu cache cluster mất, mọi request có thể dồn về database tạo thundering herd. Dùng circuit breaker, fallback có giới hạn, request coalescing và admission control. Không bypass cache cho mọi request vô hạn nếu database không đủ capacity.

### 17.2. Queue outage

Nếu broker không nhận enqueue, producer cần giữ trạng thái công việc ở nguồn chính hoặc trả lỗi để caller retry. Với outbox, event vẫn nằm trong database và worker có thể publish lại sau khi broker phục hồi.

Không xác nhận request thành công nếu công việc bắt buộc chưa được lưu bền vững ở bất kỳ nơi nào.

### 17.3. Source-of-truth outage

Cache có thể tiếp tục phục vụ stale data nếu nghiệp vụ cho phép, nhưng phải có freshness boundary rõ. Không cho cache trở thành nơi ghi chính tạm thời mà không có write-back log, conflict resolution và recovery plan.

## 18. Bảo mật và tenant isolation

Cache key phải bao gồm mọi chiều ảnh hưởng đến quyền truy cập và nội dung: tenant, locale, role/permission scope, version hoặc feature flag khi cần. Nếu key chỉ dựa trên resource ID, response đã lọc theo quyền của tenant A có thể bị trả cho tenant B.

Không cache secret hoặc dữ liệu nhạy cảm lâu hơn policy cho phép. Có thể cần encryption, access control, TTL ngắn, explicit invalidation và không ghi payload vào log.

Queue message cũng cần authorization và validation. Không tin payload chỉ vì nó đến từ broker nội bộ; message có thể cũ, malformed hoặc được replay. Tránh đưa credential vào message nếu có thể dùng secret reference.

## 19. Quan sát cache, source và queue

Metric cho cache:
- Hit/miss ratio theo cache region.
- Entry count và estimated bytes.
- Eviction/expiration/invalidation rate.
- Load latency và backend fallback rate.
- Stampede/single-flight waiters.
- Stale response rate nếu đo được.
- Refresh failure và rebuild duration.

Metric cho nguồn chính:
- Query/read/write latency.
- Transaction commit/rollback.
- Connection pool active/idle/pending.
- Replication lag.
- Storage usage, backup age và restore test.
- Error/timeout và lock contention.

Metric cho queue:
- Ready depth và in-flight count.
- Oldest message age.
- Enqueue/dequeue/ack rate.
- Processing duration và failure rate.
- Retry count, attempt distribution và DLQ depth.
- Redelivery/duplicate rate.
- Consumer lag và worker concurrency.
- Message bytes, retention và disk usage.

### 19.1. Không chỉ nhìn hit ratio

Cache hit ratio cao không chứng minh cache đúng. Cache có thể trả dữ liệu stale hoặc sai tenant. Cần kiểm tra correctness, invalidation lag và version mismatch.

Queue depth thấp không chứng minh công việc được xử lý đúng. Item có thể bị ack sớm hoặc dead-letter không được giám sát. Theo dõi kết quả nghiệp vụ và DLQ.

## 20. Kiểm thử semantics và khả năng phục hồi

Các test quan trọng:

- Xóa cache hoàn toàn và xác nhận dữ liệu được dựng lại từ nguồn chính.
- Cache miss đồng thời trên một hot key không tạo quá nhiều query.
- Update nguồn chính rồi invalidate; kiểm tra race giữa fill và invalidate.
- Source outage: stale fallback chỉ hoạt động ở endpoint được phép.
- Queue consumer crash trước xử lý, giữa side effect và ack, sau commit nhưng trước ack.
- Duplicate delivery không tạo side effect trùng.
- Retry policy dừng đúng ngưỡng và chuyển poison message sang DLQ.
- Broker outage: outbox giữ event và publish lại sau phục hồi.
- Queue đầy: producer backpressure/reject theo deadline.
- Cache đầy: eviction giữ memory dưới budget.
- Tenant key isolation không trả nhầm dữ liệu.
- Restart process: phân biệt in-memory queue mất item với durable queue redeliver.
- Restore backup nguồn chính và dựng lại cache từ dữ liệu phục hồi.

Dùng fault injection hoặc test broker/database riêng để mô phỏng crash ở các ranh giới quan trọng. Chỉ test happy path không chứng minh durability hoặc idempotency.

## 21. Những lỗi thường gặp

1. Dùng cache làm nơi lưu duy nhất trạng thái nghiệp vụ.
2. Dùng TTL thay cho transaction hoặc consistency contract.
3. Dùng queue như key-value store cho mọi request đọc.
4. Evict item queue chưa xử lý mà không có policy cho phép.
5. Ack message trước khi side effect được lưu bền vững.
6. Giả định at-least-once không tạo duplicate.
7. Retry không giới hạn và tạo retry storm.
8. Không có DLQ hoặc không theo dõi DLQ.
9. Publish event sau DB commit bằng hai lệnh độc lập và bỏ qua dual-write failure.
10. Cache invalidation trước commit làm cache nạp lại dữ liệu cũ.
11. Cache stampede sau khi nhiều key cùng hết hạn.
12. Chỉ đặt TTL mà không giới hạn maximum cache weight.
13. Chỉ nhìn queue depth mà bỏ qua oldest message age.
14. Dùng read replica cho quyết định cần trạng thái mới nhất.
15. Để queue payload lớn giữ heap hoặc disk không giới hạn.
16. Không tính retry, in-flight và prefetch vào queue budget.
17. Không tính tổng cache/worker memory theo số replica.
18. Cache key thiếu tenant hoặc authorization scope.

## 22. Checklist thiết kế

Trước khi chọn nơi lưu dữ liệu hoặc công việc, hãy xác nhận:

- Mỗi loại dữ liệu có một nguồn chính được chỉ định rõ.
- Invariant nghiệp vụ được bảo vệ ở nguồn chính.
- Cache chỉ giữ dữ liệu có thể dựng lại hoặc có fallback được định nghĩa.
- Cache có TTL, maximum size/weight và eviction policy.
- Freshness, stale-read và invalidation contract được ghi rõ.
- Cache miss/stampede không làm database quá tải.
- Queue lưu đúng job/event cần xử lý, không dùng thay cache.
- Durability của queue phù hợp hậu quả khi mất item.
- Ack chỉ sau khi kết quả cần thiết được ghi bền vững.
- Handler idempotent và có deduplication key.
- Retry có backoff, jitter, deadline và max attempts.
- DLQ có retention, alert và quy trình replay.
- Ordering/partition key phù hợp invariant nghiệp vụ.
- Outbox dùng khi cần atomicity giữa DB update và ý định phát event.
- Queue capacity, prefetch, worker concurrency và producer rate có giới hạn.
- Cache và queue có memory/disk budget riêng.
- Metrics có hit/miss, eviction, queue age, retry, DLQ và backend latency.
- Failure test bao gồm restart, network outage, duplicate và overload.
- Cache key và message payload tôn trọng tenant isolation và security policy.

Cache, nguồn dữ liệu chính và hàng đợi công việc có thể cùng chứa một phần thông tin nhưng không có cùng quyền quyết định và vòng đời. Nguồn chính bảo vệ sự thật nghiệp vụ; cache tăng tốc bằng bản sao có thể hết hạn và dựng lại; queue giữ công việc cho tới khi xử lý/ack theo contract. Khi chọn đúng vai trò, đặt durability và consistency phù hợp, giới hạn capacity và theo dõi freshness/backlog, ứng dụng tránh được stale data, mất job, memory growth và quá tải dây chuyền.

