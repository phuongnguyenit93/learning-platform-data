# Fallback về nguồn dữ liệu khi cache không hoạt động

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cache miss với lỗi cache và xác định khi nào cần fallback về nguồn dữ liệu chính.
- Thiết kế fallback cho cache-aside hoặc read-through mà vẫn giữ đúng hợp đồng dữ liệu.
- Bảo vệ database hoặc nguồn dữ liệu khỏi quá tải khi nhiều request đồng loạt bỏ qua cache.
- Kết hợp timeout, circuit breaker, bulkhead, giới hạn concurrency và stale-if-error theo mức rủi ro.
- Xử lý nhất quán dữ liệu, quyền truy cập và các trường hợp ghi khi cache không khả dụng.
- Kiểm thử cache outage, phục hồi cache và xác minh SLI/SLO cùng tính đúng nghiệp vụ.

## 1. Vai trò của fallback khi cache gặp sự cố

Cache lưu bản sao dữ liệu để giảm thời gian đọc và tải lên nguồn dữ liệu chính. Trong mô hình cache-aside, ứng dụng đọc cache trước; nếu không có dữ liệu phù hợp, ứng dụng đọc nguồn chính rồi có thể ghi kết quả trở lại cache. Với read-through, thư viện hoặc lớp cache thực hiện bước tải dữ liệu từ nguồn khi cache miss.

Khi cache không hoạt động, ứng dụng có thể đọc trực tiếp từ nguồn dữ liệu nếu kiến trúc cho phép. Cơ chế này thường được gọi là fallback hoặc bypass cache. Mục tiêu là duy trì chức năng quan trọng trong thời gian cache gặp lỗi.

Tuy nhiên, fallback không miễn phí. Cache thường hấp thụ phần lớn read traffic. Nếu cache ngừng hoạt động, cùng một lượng request sẽ dồn về database, search service hoặc API nguồn. Một database vốn khỏe khi cache hoạt động có thể nhanh chóng bão hòa khi phải nhận toàn bộ traffic. Khi đó, lỗi cache biến thành sự cố dây chuyền ở nguồn dữ liệu.

Vì vậy, fallback phải trả lời đồng thời ba câu hỏi:

1. **Có được phép bỏ qua cache không?** Dữ liệu nào có thể đọc từ nguồn chính và dữ liệu nào cần fail closed hoặc trả trạng thái tạm thời?
2. **Nguồn dữ liệu chịu được bao nhiêu tải fallback?** Cần giới hạn concurrency, timeout, rate và phạm vi request.
3. **Làm sao quay lại cache an toàn?** Cần tránh cache stampede, dữ liệu cũ ghi đè dữ liệu mới và đợt tải đột biến khi cache vừa phục hồi.

Một fallback tốt giữ được hợp đồng nghiệp vụ trong giới hạn đã định. Nó không đơn giản là bắt mọi lỗi cache rồi gửi một truy vấn không giới hạn tới database.

## 2. Phân biệt cache miss và cache unavailable

Hai trạng thái này có ý nghĩa khác nhau và cần được đo riêng.

| Trạng thái | Ý nghĩa | Hành vi thường dùng |
| --- | --- | --- |
| Cache hit | Có entry hợp lệ cho key được yêu cầu. | Trả dữ liệu cache nếu version, TTL và quyền truy cập phù hợp. |
| Cache miss | Cache hoạt động bình thường nhưng không có entry hoặc entry đã hết hạn. | Đọc nguồn chính, sau đó có thể nạp cache. |
| Cache timeout | Request tới cache không nhận phản hồi trong ngân sách thời gian. | Dừng chờ cache và áp dụng fallback/circuit breaker theo chính sách. |
| Cache connection error | Không thể kết nối, socket bị reset hoặc pool kết nối cache lỗi. | Đánh dấu lỗi, giới hạn retry và tránh chờ lặp vô hạn. |
| Cache server unavailable | Cache node/cluster dừng, failover hoặc không có quorum theo semantics của hệ thống. | Chuyển sang degraded mode nếu được phép và bảo vệ nguồn dữ liệu. |
| Cache response invalid | Entry sai định dạng, sai schema hoặc không qua kiểm tra integrity. | Không dùng entry; xử lý như dữ liệu không đáng tin và ghi nhận lỗi riêng. |
| Cache stale | Entry còn tồn tại nhưng cũ hơn freshness policy. | Đọc nguồn, refresh hoặc dùng stale-if-error nếu nghiệp vụ cho phép. |

Cache miss thường là một phần bình thường của hoạt động. Cache unavailable là lỗi hạ tầng hoặc kết nối. Nếu gộp cả hai vào một metric, đội vận hành khó nhận ra sự cố cache thật sự và khó ước lượng lượng traffic đang dồn về nguồn chính.

Một số client cache trả về `null` cho cả miss và lỗi nếu cấu hình hoặc wrapper xử lý exception không rõ ràng. Hãy thiết kế API phân biệt kết quả hit, miss và error, hoặc ít nhất ghi metric/log riêng trước khi quyết định fallback.

## 3. Chọn chính sách fallback theo loại dữ liệu

Không phải mọi request đều nên fallback theo cùng cách. Cần xét tính quan trọng, freshness, chi phí đọc nguồn và hậu quả khi trả dữ liệu cũ.

| Loại dữ liệu | Chính sách có thể phù hợp | Điều cần bảo vệ |
| --- | --- | --- |
| Danh mục sản phẩm công khai | Đọc nguồn chính; có thể dùng stale-if-error trong thời gian ngắn. | Không làm database quá tải; hiển thị rõ dữ liệu có thể cũ. |
| Cấu hình nghiệp vụ | Đọc nguồn có thẩm quyền hoặc dùng bản đã xác thực còn hiệu lực theo policy. | Không áp dụng cấu hình cũ nếu có thể gây sai giao dịch. |
| Số dư hoặc trạng thái thanh toán | Thường cần đọc nguồn có thẩm quyền và xác minh freshness. | Không trả giá trị cũ như dữ liệu hiện tại; không tạo quyết định tài chính sai. |
| Quyền truy cập/authorization | Fail closed nếu không thể xác minh theo chính sách bảo mật. | Không cấp quyền chỉ vì cache hoặc dependency không sẵn sàng. |
| Nội dung ít thay đổi | Có thể phục vụ bản stale trong một giới hạn được phê duyệt. | Giới hạn tuổi dữ liệu và có chỉ báo freshness. |
| Dữ liệu cá nhân/tenant | Fallback từ nguồn có kiểm tra tenant và authorization. | Không bỏ qua kiểm soát quyền khi cache hỏng. |
| Dữ liệu có thể tái tạo | Có thể trả trạng thái degraded hoặc tái tạo theo giới hạn. | Tránh tái tạo đồng loạt và chiếm hết tài nguyên nguồn. |

Hãy phân loại dữ liệu theo nguồn có thẩm quyền, mức độ nhất quán, freshness requirement và hậu quả nghiệp vụ. Không dùng stale data cho quyết định không cho phép dữ liệu cũ, và không fail open trong các bước kiểm soát bảo mật.

## 4. Luồng fallback trong cache-aside

Một luồng đọc cơ bản có thể mô tả như sau:

```text
Request đọc dữ liệu
       |
       v
Đọc cache trong timeout ngắn
       |
       +---- Hit và entry hợp lệ ----> Trả kết quả
       |
       +---- Miss -------------------> Đọc nguồn chính
       |                                  |
       |                                  v
       |                             Trả kết quả
       |                                  |
       |                                  v
       |                             Nạp cache best-effort
       |
       +---- Cache error/timeout ----> Kiểm tra fallback policy
                                          |
                              +-----------+-----------+
                              |                       |
                         Được fallback            Không được
                              |                       |
                              v                       v
                    Đọc nguồn có giới hạn       Fail closed/degraded
                              |
                              v
                    Trả kết quả nếu hợp lệ
```

Điểm quan trọng:

- Cache call phải có timeout ngắn để không giữ request lâu.
- Fallback chỉ áp dụng cho loại lỗi và dữ liệu đã được xác định.
- Đọc nguồn phải đi qua giới hạn tải, không bỏ qua pool hoặc rate limit.
- Ghi lại cache error riêng với cache miss.
- Nạp cache sau fallback nên là best-effort; lỗi ghi cache không được làm mất kết quả đã đọc thành công từ nguồn chính.
- Entry được nạp phải gắn TTL/version phù hợp và không ghi đè dữ liệu mới hơn.

## 5. Bảo vệ nguồn dữ liệu khi cache mất tác dụng

### 5.1 Hiện tượng cache stampede

Khi cache bị xóa, restart hoặc không truy cập được, nhiều request cùng yêu cầu một key có thể đồng loạt đọc database. Nếu cùng một key nóng có hàng nghìn request, database có thể thực hiện cùng truy vấn lặp lại hàng nghìn lần. Đây là cache stampede hoặc thundering herd.

Các biện pháp giảm tải:

- **Single-flight/request coalescing:** gộp các request cùng key để chỉ một lần tải nguồn đang diễn ra; các request khác chờ kết quả dùng chung trong giới hạn.
- **Bounded concurrency:** giới hạn số truy vấn fallback đang chạy đồng thời.
- **Rate limiting/admission control:** giới hạn tốc độ truy cập nguồn và từ chối sớm khi đã hết capacity.
- **Jitter TTL:** phân tán thời điểm hết hạn để tránh nhiều key hết hạn cùng lúc.
- **Stale-while-revalidate:** trả dữ liệu cũ trong giới hạn cho phép trong khi một tác vụ refresh chạy nền.
- **Circuit breaker:** ngừng gọi cache hoặc nguồn đang lỗi trong một khoảng để tránh lặp request gây quá tải.
- **Bulkhead:** tách pool hoặc semaphore dành cho fallback để nó không chiếm toàn bộ worker/connection của luồng quan trọng khác.

Single-flight thường hữu ích khi nhiều request hỏi cùng một key. Nó không giải quyết được trường hợp hàng triệu key khác nhau cùng fallback; khi đó cần giới hạn tổng tải và chính sách degraded mode.

### 5.2 Giới hạn concurrency và timeout

Giả sử nguồn dữ liệu có thể xử lý tối đa một mức truy vấn nhất định mà vẫn giữ SLO. Khi cache outage, ứng dụng cần giới hạn số truy vấn fallback đồng thời theo capacity đó. Request vượt giới hạn có thể nhận phản hồi quá tải có thể retry sau, được đưa vào queue có giới hạn hoặc phục vụ stale data nếu chính sách cho phép.

Timeout của fallback phải nằm trong deadline end-to-end. Nếu request có ngân sách 500 ms, không thể chờ cache 500 ms rồi tiếp tục đợi database thêm 500 ms. Cần phân bổ ngân sách, ví dụ cache 30 ms và source read 350 ms, phần còn lại dành cho xử lý và response. Các giá trị phải được xác định theo SLO thực tế.

Không retry cache nhiều lần ngay trong một request khi cache đang unavailable. Một lần retry ngắn chỉ phù hợp nếu lỗi được xác định là transient và tổng thời gian vẫn trong deadline. Retry không giới hạn làm tăng tải và kéo dài request.

### 5.3 Bulkhead và pool riêng

Nếu fallback dùng chung toàn bộ connection pool với các luồng quan trọng, một đợt cache outage có thể chiếm hết connection và làm các thao tác khác không thể truy cập database. Có thể dùng semaphore, pool riêng hoặc giới hạn theo loại operation để giữ capacity dự phòng.

Pool riêng không tạo thêm năng lực database. Tổng giới hạn giữa các pool phải nằm trong capacity mà database có thể chịu. Cần xem tổng connection từ tất cả replica, worker và service, không chỉ giới hạn của một instance.

## 6. Circuit breaker và degraded mode

Circuit breaker giúp ngăn ứng dụng liên tục gọi một cache hoặc dependency đang lỗi. Một mô hình thường có ba trạng thái:

- **Closed:** request được phép đi tới cache; lỗi được đếm theo threshold.
- **Open:** tạm ngừng gọi cache và chuyển sang fallback hoặc degraded response.
- **Half-open:** cho phép một số probe giới hạn để xác định cache đã phục hồi.

Khi breaker open, ứng dụng cần tiếp tục áp dụng giới hạn cho fallback. Nếu bỏ qua cache nhưng không giới hạn nguồn, circuit breaker chỉ chuyển điểm quá tải từ cache sang database.

Degraded mode là chế độ phục vụ với một phần chức năng hoặc chất lượng giảm có kiểm soát. Ví dụ:

- Tạm thời không hiển thị số liệu gợi ý nhưng vẫn cho phép xem sản phẩm.
- Trả dữ liệu danh mục gần nhất trong giới hạn stale age.
- Giới hạn tốc độ truy vấn tìm kiếm trực tiếp.
- Tạm hoãn báo cáo hoặc tác vụ nền không thiết yếu.
- Từ chối sớm thao tác có nguy cơ làm hỏng dữ liệu nếu không thể xác minh nguồn có thẩm quyền.

Degraded mode phải được định nghĩa trước, có metric riêng và có tiêu chí thoát. Không nên âm thầm trả dữ liệu stale hoặc bỏ qua kiểm tra quyền.

## 7. Stale-if-error và stale-while-revalidate

Trong một số trường hợp, dữ liệu cache cũ vẫn hữu ích hơn việc không có dữ liệu. Hai mẫu thường gặp:

- **Stale-if-error:** nếu nguồn chính hoặc cache refresh gặp lỗi, có thể trả entry stale trong một khoảng tuổi tối đa đã định.
- **Stale-while-revalidate:** trả entry stale ngay, đồng thời refresh nền để cập nhật dữ liệu mới.

Chỉ dùng khi nghiệp vụ chấp nhận độ cũ đó. Ví dụ, danh mục công khai có thể chấp nhận vài phút stale; trạng thái thanh toán hoặc quyền truy cập thường không được phép dùng stale mà không có kiểm soát.

Entry nên chứa metadata như `createdAt`, `expiresAt`, `version` hoặc source revision. Khi trả stale, cần đo stale age và ghi rõ trong telemetry. Không nên kéo dài TTL vô hạn khi nguồn chính vẫn lỗi.

Nếu cache không hoạt động hoàn toàn và không thể đọc entry stale, stale-if-error chỉ hữu ích khi có bản sao khác (local cache, CDN, replica hoặc snapshot) còn truy cập được. Cần nói rõ stale source nằm ở đâu và có failure domain độc lập hay không.

## 8. Nhất quán dữ liệu khi cache không hoạt động

### 8.1 Cache chỉ là bản sao hay tham gia vào quyết định nghiệp vụ?

Nếu cache chỉ là bản sao có thể tái tạo từ database, fallback đọc database thường phù hợp. Nhưng một số hệ thống dùng cache để lưu session, rate-limit counter, distributed lock, idempotency state hoặc dữ liệu tạm chưa ghi bền vững. Trong trường hợp đó, cache không còn đơn thuần là bản sao hiệu năng.

Trước khi bypass cache, cần xác định:

- Dữ liệu có bản nguồn bền vững không?
- Có thể tái tạo mà không làm mất trạng thái đang xử lý không?
- Cache có tham gia vào authorization, deduplication, lock hoặc giới hạn giao dịch không?
- Có thể chấp nhận đọc dữ liệu từ replica có độ trễ không?
- Nếu cache ghi nhận state trước database, có cơ chế phục hồi hoặc đối soát không?

Nếu cache đang giữ trạng thái duy nhất của một thao tác chưa persist, bypass có thể làm mất thông tin hoặc tạo giao dịch trùng. Khi chưa xác định được semantics, nên fail closed hoặc đưa request vào trạng thái chờ có kiểm soát thay vì giả định có thể đọc nguồn.

### 8.2 Thứ tự ghi và invalidation

Với cache-aside, một quy tắc thường dùng là ghi nguồn chính thành công trước rồi invalidate hoặc cập nhật cache. Nếu database commit thành công nhưng cache không thể invalidation, ứng dụng cần ghi nhận lỗi invalidation và có cơ chế sửa lại (retry nền, outbox, version check hoặc TTL giới hạn).

Không nên coi thao tác ghi cache là bằng chứng giao dịch đã commit. Database hoặc hệ thống có thẩm quyền phải quyết định kết quả nghiệp vụ. Nếu cache không hoạt động, thao tác ghi vẫn có thể tiếp tục khi nguồn chính và hợp đồng nhất quán cho phép; sau đó cần đảm bảo cache được nạp lại hoặc invalidated khi phục hồi.

Nếu hệ thống dùng write-through hoặc write-behind, semantics khác nhau. Với write-behind, cache có thể chứa dữ liệu chưa được ghi xuống nguồn. Mất cache có thể đồng nghĩa mất dữ liệu. Không được bật fallback đọc nguồn như thể cache chỉ là bản sao; cần khôi phục queue ghi hoặc journal theo thiết kế.

### 8.3 Tránh dữ liệu cũ ghi đè dữ liệu mới khi cache phục hồi

Một race condition có thể xảy ra:

1. Request A đọc dữ liệu cũ từ nguồn.
2. Request B cập nhật dữ liệu mới và invalidates cache.
3. Cache phục hồi; request A hoàn tất chậm và ghi dữ liệu cũ vào cache.

Để tránh, có thể dùng version tăng đơn điệu, compare-and-set, generation key hoặc kiểm tra source version trước khi ghi cache. TTL ngắn chỉ giảm thời gian tồn tại của entry sai, không bảo đảm không có stale overwrite.

## 9. Ví dụ triển khai fallback có giới hạn

Ví dụ Java dưới đây minh họa cấu trúc cache-aside. Đây là mã khái niệm; tên client, semaphore và metric cần thay bằng API của ứng dụng thực tế.

```java
public Product findProduct(String productId) {
    try {
        Optional<Product> cached = cacheClient.get(productId, Duration.ofMillis(30));
        if (cached.isPresent()) {
            metrics.cacheHit();
            return cached.get();
        }
        metrics.cacheMiss();
    } catch (CacheUnavailableException ex) {
        metrics.cacheError();
        circuitBreaker.recordFailure(ex);
    }

    if (!fallbackGate.tryAcquire()) {
        throw new ServiceDegradedException("Fallback capacity exhausted");
    }

    try {
        Product product = productRepository.findByIdWithTimeout(
            productId, Duration.ofMillis(350));

        // Cache write is best-effort; source result remains authoritative.
        try {
            cacheClient.put(productId, product, Duration.ofMinutes(5));
        } catch (CacheUnavailableException ex) {
            metrics.cacheWriteFailure();
        }
        return product;
    } finally {
        fallbackGate.release();
    }
}
```

Trong triển khai thực tế, cần chú ý:

- Phân biệt cache miss với cache exception; ví dụ trên chỉ minh họa một loại exception.
- Circuit breaker có thể được kiểm tra trước khi gọi cache để tránh chờ timeout lặp lại.
- Fallback gate phải có giới hạn concurrency và được release an toàn.
- Repository call phải có timeout ở driver/database, không chỉ timeout ở lớp gọi.
- Không phải dữ liệu nào cũng được phép trả về nếu nguồn chính không truy cập được.
- Cache write best-effort cần có version/invalidation strategy để tránh stale overwrite.
- Nếu dữ liệu không tồn tại, cần quyết định có negative-cache hay không và đặt TTL phù hợp.

### 9.1 Negative caching

Negative caching lưu kết quả “không tìm thấy” trong thời gian ngắn để giảm truy vấn lặp cho key không tồn tại. Khi cache outage, fallback có thể khiến nhiều request cùng truy vấn một ID không tồn tại. Tuy nhiên, negative entry có thể che giấu dữ liệu vừa được tạo nếu TTL quá dài hoặc invalidation không đúng.

Chỉ negative-cache khi:

- Kết quả not-found được định nghĩa rõ và không nhầm với timeout hoặc lỗi nguồn.
- TTL ngắn phù hợp với tốc độ tạo dữ liệu.
- Có invalidation khi record mới được tạo.
- Không dùng negative cache để thay thế kiểm tra authorization hoặc che giấu lỗi truy cập.

## 10. Kiểm thử khi cache không hoạt động

### 10.1 Kịch bản cần bao phủ

| Kịch bản | Tác động | Hành vi mong đợi |
| --- | --- | --- |
| Cache server dừng | Cache endpoint không phản hồi. | Request fallback trong timeout và concurrency đã giới hạn. |
| Cache timeout một phần | Một số request cache chậm hoặc timeout. | Circuit breaker/timeout ngăn chờ kéo dài; không retry vô hạn. |
| Mất một cache node | Một phần key hoặc shard không truy cập được. | Xử lý đúng hit/miss/error theo topology; không giả định toàn bộ cache giống nhau. |
| Cache cluster failover | Endpoint hoặc topology cache thay đổi. | Client reconnect có giới hạn và không tạo connection storm. |
| Cache trả dữ liệu lỗi schema | Entry không parse hoặc version không tương thích. | Bỏ entry không hợp lệ, ghi metric và fallback theo policy. |
| Cache cold start | Cache trống sau restart. | Nạp lại dần, có giới hạn tải nguồn và tránh stampede. |
| Cache outage kéo dài | Fallback hoạt động lâu hơn dự kiến. | Degraded mode, rate limit và bảo vệ nguồn chính giữ được hệ thống. |
| Cache phục hồi | Endpoint hoạt động trở lại. | Half-open probe thành công, warm-up có kiểm soát, dữ liệu mới không bị ghi đè bởi stale value. |

### 10.2 Quy trình kiểm thử

1. Ghi baseline cache hit/miss/error, database QPS, pool wait, latency, error rate và queue depth.
2. Xác định loại dữ liệu được phép fallback và loại phải fail closed.
3. Ghi tải đầu vào, số replica, concurrency và trạng thái cache ban đầu.
4. Gây lỗi cache có kiểm soát: stop node, chặn kết nối hoặc thêm latency trong môi trường test.
5. Xác minh cache error được phân biệt với miss và fallback chỉ áp dụng đúng request/loại dữ liệu.
6. Theo dõi database QPS, connection pool, CPU, queue và latency khi traffic chuyển về nguồn.
7. Tăng tải theo từng nấc hoặc kéo dài outage trong giới hạn đã định để tìm điểm nguồn bắt đầu bão hòa.
8. Gỡ fault và quan sát circuit breaker, cache reconnect, warm-up và cache repopulation.
9. Đối chiếu dữ liệu, version, idempotency và các giao dịch trong cửa sổ lỗi.
10. Xác minh SLI/SLO và thời gian trở lại trạng thái ổn định.

### 10.3 Điều kiện dừng

Đặt trước các ngưỡng dừng theo capacity và rủi ro của nguồn chính, ví dụ:

- Database CPU, connection count hoặc query latency vượt giới hạn.
- Fallback concurrency hoặc queue đạt ngưỡng tối đa.
- Error rate hoặc p99 vượt SLO/guardrail.
- Giao dịch nghiệp vụ sai, duplicate hoặc mất dữ liệu.
- Cache outage lan sang dependency khác hoặc phạm vi target vượt kế hoạch.
- Không thể gỡ fault hoặc xác minh trạng thái phục hồi.

Khi chạm ngưỡng, dừng tăng tải, gỡ fault và chuyển sang quy trình phục hồi. Không tiếp tục thử chỉ để đạt một con số RPS nếu nguồn chính đã chạm giới hạn an toàn.

## 11. Metric và bằng chứng cần theo dõi

Để đánh giá fallback, cần xem cả cache, nguồn dữ liệu và ứng dụng.

| Nhóm | Metric/bằng chứng | Câu hỏi |
| --- | --- | --- |
| Cache | Hit ratio, miss rate, error rate, timeout, latency, connection error | Cache thực sự unavailable hay chỉ miss? |
| Fallback | Fallback request count, fallback concurrency, rejected fallback, fallback duration | Bao nhiêu request bị chuyển về nguồn và có vượt giới hạn không? |
| Source | QPS, CPU, query latency, lock wait, connection count | Nguồn chính có chịu được tải fallback không? |
| Queue/pool | Pending borrowers, pool wait, queue depth, oldest age | Có tích tụ request hoặc cạn connection không? |
| Application | p50/p95/p99, error rate, timeout, success ratio | Trải nghiệm và SLI thay đổi thế nào? |
| Circuit breaker | State transition, failure count, half-open probe result | Breaker mở/đóng đúng thời điểm không? |
| Data correctness | Version, stale age, missing/duplicate record, reconciliation | Fallback có trả dữ liệu đúng và đủ mới không? |
| Recovery | Reconnect rate, cache warm-up, source QPS, time to stable | Cache phục hồi có tạo thêm stampede không? |

Gắn metric theo service, cache cluster, key class hoặc endpoint khi phù hợp. Tránh đưa raw cache key hoặc dữ liệu nhạy cảm vào label có cardinality cao.

## 12. Ví dụ: cache danh mục dừng trong giờ cao điểm

Giả sử API danh mục nhận 2.000 request/giây. Bình thường cache hit ratio là 95%, nên nguồn chính chỉ nhận khoảng 100 request/giây. Khi cache cluster mất kết nối, tất cả request có thể chuyển về database.

Nếu database chỉ chịu được 500 request/giây trong khi giữ p99 trong SLO, fallback toàn phần có thể làm database quá tải gấp nhiều lần. Query latency tăng, pool chờ, request timeout; client retry làm tải tăng thêm.

Một chính sách phù hợp có thể gồm:

1. Cache timeout ngắn và circuit breaker mở khi lỗi vượt ngưỡng.
2. Với dữ liệu danh mục công khai, phục vụ bản stale từ local/CDN nếu tuổi dữ liệu còn trong giới hạn được chấp nhận.
3. Giới hạn fallback trực tiếp xuống database bằng semaphore/rate limit.
4. Gộp request cùng product/category key để tránh truy vấn trùng.
5. Từ chối sớm hoặc giảm chức năng không thiết yếu khi fallback capacity hết.
6. Khi cache phục hồi, probe giới hạn và nạp lại dần; không quét toàn bộ catalog cùng lúc.
7. Kiểm tra version để request cũ không ghi đè entry mới.

Sau thử nghiệm, báo cáo cần chỉ ra tỷ lệ request dùng stale, tỷ lệ fallback nguồn chính, database peak QPS, p99, error rate, số request bị từ chối và thời gian cache trở lại ổn định. Không chỉ báo “API vẫn trả 200” vì điều đó không phản ánh freshness hoặc tải đã chuyển sang database.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Xem cache miss như cache outage | Metric và chính sách fallback sai; khó nhận biết lỗi hạ tầng. | Phân biệt hit/miss/error/timeout. |
| Fallback mọi request không giới hạn | Database hoặc nguồn chính bị thundering herd. | Bounded concurrency, rate limit, bulkhead và admission control. |
| Retry cache nhiều lần trong một request | Tăng latency và giữ worker vô ích. | Timeout ngắn, breaker và retry hữu hạn nếu thật sự cần. |
| Trả stale cho mọi loại dữ liệu | Có thể đưa ra quyết định nghiệp vụ hoặc bảo mật sai. | Phân loại freshness và fail-closed cho dữ liệu nhạy cảm. |
| Dùng cache làm nguồn duy nhất nhưng vẫn bypass | Mất session, lock, counter hoặc trạng thái chưa persist. | Xác định cache semantics và phục hồi journal/state trước khi bypass. |
| Ghi cache lỗi làm thất bại giao dịch đã commit | Request báo lỗi dù nguồn chính đã lưu thành công; client có thể retry và tạo duplicate. | Tách commit nguồn chính khỏi cache write best-effort; có repair/invalidation. |
| Cache phục hồi và mọi request cùng warm key | Cache stampede và database load spike. | Warm-up dần, jitter, single-flight và giới hạn concurrency. |
| Không kiểm tra stale overwrite | Dữ liệu cũ ghi đè entry mới sau outage. | Dùng version/generation và conditional write. |
| Chỉ đo cache health | Không thấy nguồn chính bị quá tải do fallback. | Theo dõi source QPS, pool wait, latency và queue. |

## 14. Checklist trước khi chấp nhận kết quả

- [ ] Cache miss được phân biệt với timeout, connection error và cache unavailable.
- [ ] Mỗi loại dữ liệu có fallback policy hoặc fail-closed policy rõ ràng.
- [ ] Cache call và source call có timeout nằm trong deadline end-to-end.
- [ ] Fallback có giới hạn concurrency, rate và queue; có bulkhead nếu cần.
- [ ] Có biện pháp giảm cache stampede như single-flight, jitter hoặc stale-while-revalidate.
- [ ] Circuit breaker có trạng thái và ngưỡng mở/half-open phù hợp.
- [ ] Quyền truy cập và tính nhất quán không bị bỏ qua khi cache lỗi.
- [ ] Write path xác định rõ nguồn có thẩm quyền, invalidation và repair khi cache write thất bại.
- [ ] Cache recovery có warm-up giới hạn và version check chống stale overwrite.
- [ ] Metric bao gồm cache, fallback, nguồn chính, pool/queue, SLI và data correctness.
- [ ] Có điều kiện dừng và quy trình gỡ fault/khôi phục.
- [ ] Dữ liệu nghiệp vụ được đối soát trước khi kết luận pass.

## Kết luận

Fallback về nguồn dữ liệu giúp duy trì chức năng khi cache không hoạt động, nhưng có thể chuyển tải đột ngột sang database và gây sự cố dây chuyền. Cần phân biệt cache miss với cache error, chọn chính sách theo loại dữ liệu, giới hạn timeout và concurrency, bảo vệ nguồn bằng bulkhead/rate limit/circuit breaker, đồng thời giữ đúng semantics về quyền và nhất quán. Kiểm thử phải bao phủ cả cache outage lẫn cache recovery, đo tải nguồn chính và xác minh dữ liệu sau khi hệ thống trở lại trạng thái bình thường.
