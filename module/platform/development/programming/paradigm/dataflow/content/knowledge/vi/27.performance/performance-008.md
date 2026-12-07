# Tái sử dụng kết quả trung gian khi đem lại lợi ích thực tế

Trong một dataflow graph, nhiều nhánh có thể cần cùng một kết quả trung gian. Một pipeline cũng có thể gặp lại cùng key qua nhiều event hoặc nhiều lần chạy. Nếu tính lại mọi thứ, hệ thống tiêu tốn CPU, I/O và thời gian không cần thiết. Nhưng cache mọi kết quả cũng có thể làm tăng memory, GC, độ phức tạp invalidation và nguy cơ dùng dữ liệu cũ.

Tái sử dụng chỉ có lợi khi chi phí lấy lại kết quả thấp hơn chi phí tính lại, kết quả vẫn đúng với ngữ cảnh sử dụng và cơ chế lưu giữ không tạo nút thắt mới. Trong dataflow, có ba cách thường gặp: **chia sẻ một kết quả trong cùng graph**, **cache kết quả giữa nhiều lần xử lý**, và **materialize kết quả bền vững để dùng lại qua batch/restart**.

Bài này trình bày cách chọn đúng phạm vi tái sử dụng, đánh giá cost model, xác định cache key và freshness, thiết kế bounded cache có single-flight cho tác vụ bất đồng bộ, phối hợp với backpressure, đo hiệu quả và kiểm thử tính đúng đắn. Ví dụ Java 17 chia sẻ một future cho nhiều nhánh và dùng cache bất đồng bộ có giới hạn để tránh tải cùng profile nhiều lần.

## 1. Ba phạm vi tái sử dụng kết quả

Không phải mọi trường hợp tái sử dụng đều cần một cache. Hãy xác định kết quả sống trong bao lâu và được ai dùng lại.

| Phạm vi | Cơ chế | Vòng đời | Ví dụ |
| --- | --- | --- | --- |
| Trong cùng graph | Chia sẻ node hoặc Future/CompletionStage | Một lần chạy graph hoặc một event | Hai nhánh cùng dùng kết quả normalize |
| Giữa nhiều event/request | Cache memory hoặc distributed cache | Nhiều lần gọi trong một khoảng thời gian | Nhiều order cùng tra customer profile |
| Qua batch/restart | Materialization, checkpoint hoặc persisted intermediate | Nhiều lần chạy, có thể qua process restart | Lưu kết quả parse/aggregate đắt tiền để resume |

### 1.1. Chia sẻ kết quả trong cùng graph

Giả sử hai nhánh cần cùng một kết quả normalize:

```mermaid
flowchart LR
    S["Raw event"] --> N["Normalize once"]
    N --> R["Risk branch"]
    N --> O["Offer branch"]
    R --> J["Join"]
    O --> J
```

Nếu mỗi nhánh tự gọi normalize, cùng một phép tính có thể chạy hai lần. Nếu normalize là phép biến đổi thuần, hãy tạo một stage rồi nối cả hai nhánh vào kết quả đó.

```java
CompletableFuture<NormalizedOrder> normalized =
        CompletableFuture.supplyAsync(
                () -> normalize(rawOrder),
                cpuExecutor);

CompletableFuture<Risk> risk =
        normalized.thenApply(this::calculateRisk);

CompletableFuture<Offer> offer =
        normalized.thenApply(this::selectOffer);

CompletableFuture<Decision> decision =
        risk.thenCombine(offer, Decision::new);
```

Normalize chạy một lần cho order đó. Hai nhánh nhận cùng kết quả immutable từ future chung. Không cần cache toàn cục vì vòng đời dữ liệu chỉ nằm trong một graph execution.

### 1.2. Cache giữa nhiều event hoặc request

Nhiều order có thể cần cùng customer profile. Nếu profile thay đổi chậm hơn tần suất order đến, cache có thể tránh nhiều lần đọc database hoặc gọi service.

```mermaid
flowchart TD
    O1["Order 1"] --> C["Profile cache"]
    O2["Order 2"] --> C
    O3["Order 3"] --> C
    C -->|miss| DB["Profile service"]
    C -->|hit| P["Cached profile"]
    DB --> P
    P --> R["Downstream branches"]
```

Cache cần key, freshness policy, capacity và hành vi khi miss/failure. Cache không nên trở thành nơi lưu giữ vô hạn mọi key từng xuất hiện.

### 1.3. Materialize kết quả qua nhiều lần chạy

Với batch graph dài, một intermediate có thể tốn nhiều phút hoặc giờ để tạo. Lưu kết quả đã tính cùng metadata đủ để xác định nó thuộc input/version nào có thể giúp:

- Resume sau restart mà không tính lại toàn bộ.
- Nhiều downstream job đọc chung một kết quả.
- Tách compute job và serving job.
- Replay một bước phía sau để điều tra lỗi.

Đây là materialization/checkpoint. Nó cần storage bền vững, schema/version, atomic commit và quy tắc cleanup. Một in-memory cache không thay thế được cơ chế này.

## 2. Khi nào tái sử dụng thực sự có lợi?

Hãy so sánh tổng chi phí của hai phương án.

Không tái sử dụng:

\[
C_{recompute} = N \times C_{compute}
\]

Tái sử dụng:

\[
C_{reuse} = C_{compute} + N \times C_{lookup}
              + C_{store} + C_{maintenance}
\]

Trong đó N là số lần cần kết quả giống nhau; C_compute là chi phí tính mới; C_lookup là chi phí tra cứu; C_store là chi phí lưu; C_maintenance là chi phí eviction, refresh, invalidation, serialization và vận hành.

Tái sử dụng có lợi khi:

\[
(N - 1) \times C_{compute}
>
N \times C_{lookup} + C_{store} + C_{maintenance}
\]

Đây là mô hình đơn giản để suy nghĩ, không phải phép đo thay benchmark. Trong thực tế, cần tính cả hit ratio, cache miss, tail latency, memory pressure và chi phí đồng bộ.

### 2.1. Ví dụ có lợi

Một service đọc profile từ database mất 40 ms. Trong một cửa sổ ngắn, 100 order cùng tham chiếu một customer. Cache có hit ratio cao và lookup trong memory mất rất ít thời gian. Nếu freshness cho phép, tải profile một lần rồi dùng lại có thể giảm đáng kể database traffic và latency.

### 2.2. Ví dụ không có lợi

Một phép trim string mất vài microsecond nhưng cache key và entry tạo object, lock, memory retention và eviction. Nếu mỗi giá trị chỉ xuất hiện một lần, cache có thể tốn nhiều hơn tính lại.

### 2.3. Những câu hỏi cần trả lời

- Kết quả có thực sự được yêu cầu lặp lại không?
- Chi phí tính lại có đáng kể không?
- Kết quả có ổn định trong khoảng tái sử dụng không?
- Có thể tạo key xác định và đầy đủ không?
- Có thể giới hạn số entry và byte sử dụng không?
- Cache hit có giảm end-to-end latency hoặc tải dependency không?
- Khi dữ liệu đổi, có cách phát hiện và làm mới không?

Nếu chưa có bằng chứng, hãy đo trước khi thêm cache.

## 3. Kết quả nào an toàn để tái sử dụng?

Cache phù hợp nhất với kết quả có thể xác định từ input và version/configuration rõ ràng.

### 3.1. Pure computation

Một phép tính thuần có cùng input sẽ tạo cùng output và không gây side effect:

```java
NormalizedAddress normalize(Address input) {
    return new NormalizedAddress(
            input.street().strip(),
            input.city().strip().toUpperCase(Locale.ROOT));
}
```

Nếu function không phụ thuộc clock, random, locale mặc định, mutable global state hoặc quyền truy cập của caller, kết quả thường dễ tái sử dụng.

### 3.2. Kết quả phụ thuộc ngữ cảnh

Một kết quả có thể thay đổi theo tenant/account, user authorization, locale/timezone, feature flag, model/rule version, currency, rounding policy, snapshot dữ liệu nguồn hoặc request-specific context.

Nếu những yếu tố này ảnh hưởng output, chúng phải được đưa vào key hoặc được xác định bằng version/invalidation policy. Không nên cache kết quả isCustomerAllowed chỉ theo customerId nếu quyền còn phụ thuộc tenant và role. Key thiếu security scope có thể trả dữ liệu của ngữ cảnh khác.

### 3.3. Tránh cache side effect

Không cache trực tiếp kết quả của thao tác tạo payment, gửi email, ghi database hoặc cấp shipment với ý nghĩ cache sẽ ngăn gọi lặp. Cache không phải cơ chế exactly-once.

Nếu cần chống lặp side effect, hãy dùng idempotency key, transactional outbox/inbox, deduplication store bền vững, unique constraint hoặc workflow state machine. Cache có thể hỗ trợ tra cứu trạng thái nhưng không thay thế tính đúng đắn của side effect.

### 3.4. Immutable result

Giá trị cache nên immutable hoặc được bảo vệ khỏi mutation. Nếu caller sửa object dùng chung, caller khác có thể thấy state đã thay đổi. Ưu tiên Java record, immutable collection hoặc defensive copy ở ranh giới API.

## 4. Chọn key đầy đủ và ổn định

Cache key xác định hai yêu cầu có thực sự tương đương không. Key thiếu field tạo collision về mặt nghiệp vụ; key có field không cần thiết làm giảm hit ratio.

Ví dụ key cho customer profile:

```java
record ProfileKey(
        String tenantId,
        String customerId,
        long profileVersion) {}
```

Tenant phân tách phạm vi dữ liệu, customer xác định entity, profileVersion làm rõ snapshot. Nếu profile còn phụ thuộc locale hoặc policy version, hãy thêm các trường đó.

Không dùng object có equals/hashCode thay đổi sau khi đưa vào cache. Key nên là record/value object bất biến. Chuẩn hóa ID bằng quy tắc domain rõ ràng, chẳng hạn Locale.ROOT, không dựa vào locale mặc định của máy.

Nếu thuật toán thay đổi, cùng input có thể tạo output khác. Hãy đưa version của rule/model/transform vào key hoặc invalidate namespace tương ứng.

Ví dụ key logic:

```text
tenant=acme
customer=customer-42
profileVersion=17
riskModelVersion=2026-12
locale=vi-VN
```

Không đưa secret/token vào key hoặc metric label.

## 5. Freshness, TTL và invalidation

Cache chỉ đúng khi kết quả vẫn còn hợp lệ cho yêu cầu hiện tại.

| Chiến lược | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| TTL | Entry hết hạn sau một khoảng thời gian | Chấp nhận dữ liệu cũ tối đa trong một giới hạn |
| Versioned key | Key chứa version/snapshot | Source có version tăng đơn điệu hoặc snapshot ID |
| Explicit invalidation | Source change phát tín hiệu xóa/làm mới | Cần freshness gần thời gian thực |

### 5.1. TTL

TTL 5 phút có nghĩa entry có thể cũ gần 5 phút trước khi hết hạn. Nó không đảm bảo dữ liệu được cập nhật ngay khi source thay đổi. Hãy chọn TTL theo nghiệp vụ. Profile hiển thị có thể chấp nhận vài phút; trạng thái quyền hoặc giới hạn tín dụng có thể yêu cầu kiểm tra mới hơn.

### 5.2. Versioned key

Nếu source cung cấp profileVersion, request mới dùng version mới sẽ tự động tạo key khác. Cách này giảm phụ thuộc vào việc xóa entry cũ đúng lúc. Entry version cũ vẫn chiếm memory cho đến khi eviction/TTL, nên cần capacity và cleanup phù hợp.

### 5.3. Explicit invalidation

Khi dữ liệu thay đổi, source có thể phát event invalidation hoặc cập nhật version. Invalidation phân tán cần xử lý event đến trễ/bị mất, nhiều instance có cache riêng, update và read đồng thời, race giữa refresh và invalidation, cũng như key được dùng ở nhiều graph/service.

Nếu correctness phụ thuộc freshness nghiêm ngặt, hãy cân nhắc đọc source-of-truth hoặc dùng version/transactional mechanism thay vì dựa vào best-effort invalidation.

### 5.4. Stale-while-revalidate

Với dữ liệu cho phép stale tạm thời, hệ thống có thể trả entry cũ trong khi refresh nền. Cần phân biệt fresh entry, stale entry, refresh in-flight và refresh failure. Policy phải quy định rõ có được trả stale khi refresh lỗi hay không.

Không áp dụng stale-while-revalidate cho dữ liệu nhạy cảm về quyền, thanh toán hoặc kiểm soát rủi ro nếu nghiệp vụ không cho phép.

## 6. Cache trong một DAG: chia sẻ stage trước khi thêm cache

Nếu hai nhánh trong cùng execution cần cùng kết quả, hãy chia sẻ stage trước. Đây là cách tái sử dụng ít phức tạp nhất.

```mermaid
flowchart TD
    I["Order input"] --> N["Normalize once"]
    N --> P["Load profile once"]
    P --> R["Risk evaluation"]
    P --> O["Offer selection"]
    R --> J["Join"]
    O --> J
    J --> S["Decision sink"]
```

Tạo một future cho profile rồi dùng nó ở cả hai nhánh:

```java
CompletableFuture<CustomerProfile> profile =
        CompletableFuture.supplyAsync(
                () -> profileRepository.load(customerId),
                ioExecutor);

CompletableFuture<Risk> risk =
        profile.thenApplyAsync(
                this::calculateRisk,
                cpuExecutor);

CompletableFuture<Offer> offer =
        profile.thenApplyAsync(
                this::selectOffer,
                cpuExecutor);

CompletableFuture<Decision> decision =
        risk.thenCombine(offer, Decision::new);
```

Một profile load được dùng bởi hai nhánh trong cùng order. Nếu nhiều order cùng customer cũng cần dùng chung profile, khi đó mới cân nhắc cache ở phạm vi rộng hơn.

## 7. Cache đồng thời và cache stampede

Khi nhiều event cùng yêu cầu một key chưa có trong cache, cache ngây thơ có thể làm tất cả cùng gọi loader:

```mermaid
flowchart TD
    A["Request A"] --> C["Cache miss"]
    B["Request B"] --> C
    D["Request C"] --> C
    C --> L1["Load profile"]
    C --> L2["Load profile"]
    C --> L3["Load profile"]
```

Đây là cache stampede: một key nóng bị miss khiến nhiều request cùng tính lại hoặc gọi database. Kết quả thường giống nhau nhưng dependency bị tải nhiều lần.

### 7.1. Single-flight

Single-flight lưu một future đang tải theo key. Request đầu tiên tạo future; request tiếp theo cùng key nhận future đó và chờ cùng kết quả.

```mermaid
flowchart TD
    A["Request A"] --> C["Cache / in-flight map"]
    B["Request B"] --> C
    D["Request C"] --> C
    C --> L["One loader for key"]
    L --> F["Shared CompletionStage"]
    F --> A
    F --> B
    F --> D
```

Caching giữ kết quả đã hoàn tất để dùng lại về sau. Single-flight gộp các lần tải đang chạy đồng thời. Một cache tốt thường cần cả hai.

Caller nên nhận một view riêng của future dùng chung. Nếu một caller hủy view của mình, việc chờ của caller đó kết thúc nhưng không được hủy computation đang phục vụ các caller khác. Chỉ hủy loader khi cache biết chắc không còn waiter và adapter hỗ trợ cancellation an toàn.

### 7.2. Failure và null

Nếu loader thất bại, future lỗi không nên ở lại cache như kết quả thành công. Xóa entry lỗi để lần gọi sau có thể retry theo policy. Nếu dependency đang lỗi liên tục, retry vô hạn có thể tạo tải lớn; dùng retry có giới hạn, backoff, circuit breaker và admission control.

Null thường gây mơ hồ giữa không tìm thấy dữ liệu và lỗi bị bỏ qua. Dùng Optional hoặc negative-cache entry có TTL riêng nếu cần cache kết quả “không tồn tại”.

## 8. Giới hạn memory và eviction

Cache không giới hạn có thể làm heap tăng theo số key từng xuất hiện. Dùng capacity hoặc giới hạn theo byte, kết hợp eviction policy.

### 8.1. LRU và LFU

Least Recently Used loại entry ít được truy cập gần đây. Least Frequently Used ưu tiên entry có tần suất truy cập cao. Admission policy có thể từ chối cache key chỉ xuất hiện một lần để tránh cache pollution.

Không có policy tốt cho mọi workload. Hãy đo phân bố key và hit ratio thực tế. LRU không thay thế TTL hoặc invalidation.

### 8.2. Chi phí thực của entry

Mỗi entry còn có key object, hash metadata, future/wrapper, map node, timestamp/expiry metadata và payload object graph. Một triệu entry nhỏ vẫn có thể chiếm nhiều heap. Nếu payload lớn, giới hạn byte quan trọng hơn số entry.

### 8.3. Không evict in-flight tùy tiện

Nếu xóa entry đang tải rồi request cùng key đến, loader thứ hai có thể được khởi động. Điều đó phá single-flight và nhân đôi dependency load.

Một policy đơn giản:

- Chỉ evict entry đã hoàn tất.
- Nếu cache đầy và mọi entry đều đang tải, reject hoặc backpressure key mới.
- Giải phóng slot khi load thất bại.
- Không để pending future không bao giờ hoàn tất; đặt timeout cho loader.
- Loader phải trả về nhanh một CompletionStage; không chạy blocking I/O trực tiếp trong lúc cache đang nhận request.

## 9. Backpressure khi cache đầy

Bounded cache giới hạn memory, nhưng cache không tự giới hạn toàn bộ công việc upstream. Nếu cache đầy vì nhiều key đang load, hệ thống phải tạm dừng request upstream, chờ slot bằng cơ chế bounded, reject request mới hoặc route công việc sang durable queue nếu nghiệp vụ cần.

Không tạo queue vô hạn ở trước cache để giải quyết cache full; như vậy chỉ chuyển memory leak sang nơi khác.

### 9.1. Capacity và loader concurrency

Capacity giới hạn số entry đang giữ. Loader concurrency giới hạn số operation đang gọi dependency. Nếu cache có 10.000 slot nhưng database chỉ chịu được 100 request đồng thời, cần thêm concurrency limit ở loader.

### 9.2. Admission control

Một request mới có thể được chấp nhận khi có cache hit, cùng key đã có load in-flight, hoặc có slot cache và loader còn capacity. Nếu không, request phải chờ hoặc bị từ chối theo policy. Đây là nơi cache, scheduler và backpressure cần phối hợp.

## 10. Cache local, distributed cache và materialization

| Cơ chế | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Local in-memory cache | Lookup nhanh, không cần network | Mỗi instance có bản riêng, memory giới hạn, invalidation phân tán |
| Distributed cache | Nhiều instance dùng chung | Network latency, serialization, availability, consistency |
| Durable materialization | Có thể phục hồi và dùng lại qua restart | Storage, schema evolution, commit protocol, cleanup |

### 10.1. Local cache

Phù hợp khi dữ liệu được dùng lặp lại trong một instance, có thể chấp nhận cache riêng mỗi instance, TTL/version policy đủ kiểm soát freshness và entry size/cardinality có thể giới hạn.

### 10.2. Distributed cache

Phù hợp khi nhiều instance cần dùng chung kết quả đắt tiền, hit ratio đủ cao để bù network lookup và có chiến lược serialization, key version và invalidation.

Đừng giả định distributed cache luôn nhanh hơn database. Đo end-to-end latency, network hop và tail latency trước khi chọn.

### 10.3. Materialized intermediate

Với batch computation, có thể lưu input snapshot/version, transform code/version, schema version, partition/window identity, output location/checksum và completion/commit marker.

Khi graph restart, chỉ reuse materialization nếu metadata chứng minh nó tương thích với input và computation hiện tại.

## 11. Tái sử dụng và correctness

Cache làm thay đổi thời điểm tính toán và có thể làm kết quả cũ được sử dụng. Cần xác định:

- **Determinism:** cùng key phải đại diện cho cùng input và computation.
- **Isolation:** kết quả của tenant/user này không được lộ cho tenant/user khác.
- **Freshness:** dữ liệu cũ tối đa được phép bao lâu.
- **Failure semantics:** miss, timeout, load failure, stale result và cache full được xử lý ra sao.
- **Cancellation:** một caller hủy việc chờ không nhất thiết nên hủy shared load đang được caller khác sử dụng.

Tách cancellation của waiter khỏi cancellation của shared computation. Chỉ hủy loader khi không còn consumer và adapter hỗ trợ an toàn.

## 12. Đo hiệu quả của tái sử dụng

Không chỉ nhìn hit ratio. Cache có thể hit nhiều nhưng vẫn không tiết kiệm đáng kể nếu computation vốn rất rẻ.

| Metric | Ý nghĩa |
| --- | --- |
| cache_requests_total | Tổng request tra cache |
| cache_hits_total | Request dùng được kết quả có sẵn |
| cache_misses_total | Request phải tạo load mới |
| cache_loads_total | Số lần loader thực sự được gọi |
| cache_singleflight_joins_total | Số request tham gia load đang chạy |
| cache_load_duration_seconds | Thời gian loader hoàn tất |
| cache_evictions_total | Entry bị loại |
| cache_load_failures_total | Loader thất bại |
| cache_entries | Số entry hiện tại |
| cache_estimated_bytes | Memory ước tính |
| cache_rejections_total | Request bị từ chối vì capacity |

Hit ratio:

\[
HitRatio = \frac{Hits}{Hits + Misses}
\]

Single-flight join nên được theo dõi riêng. Một request tham gia future đang tải không phải cache hit của kết quả đã hoàn tất, nhưng vẫn tiết kiệm được một lần gọi loader.

### 12.1. Giá trị tiết kiệm

Ước lượng số lần compute tránh được:

\[
AvoidedLoads \approx Requests - LoaderCalls
\]

Với cache có single-flight, chỉ số này bao gồm cả hit và request được gộp vào load đang chạy. Cần định nghĩa metric nhất quán để không tính trùng.

### 12.2. Đo trước và sau

So sánh end-to-end p50/p95/p99, loader throughput và dependency QPS, CPU time, cache lookup duration, heap usage, GC pause, eviction rate, cache churn và error/rejection rate.

Nếu dependency QPS giảm nhưng p99, memory và GC tăng, cache có thể chưa đem lại lợi ích tổng thể.

## 13. Ví dụ Java 17: bounded async cache với single-flight

Ví dụ sau minh họa:

- Cache LRU giới hạn số entry.
- Một key chỉ có một loader đang chạy tại một thời điểm.
- Request cùng key nhận bản sao của cùng future nội bộ.
- Chỉ evict entry đã hoàn tất.
- Load lỗi hoặc trả null sẽ bị xóa khỏi cache.
- Nếu cache đầy và mọi entry đều đang tải, request key mới nhận RejectedExecutionException.
- Key chứa tenant, customer và profile version.
- Một profile được chia sẻ cho hai nhánh risk và offer.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public class IntermediateReuseDemo {
    record ProfileKey(
            String tenantId,
            String customerId,
            long profileVersion) {
        ProfileKey {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(customerId);
        }
    }

    record CustomerProfile(
            String customerId,
            String segment,
            String riskTier) {}

    record OrderEvent(
            String orderId,
            String tenantId,
            String customerId,
            String sku,
            long profileVersion) {}

    record NormalizedOrder(
            String orderId,
            String customerId,
            String sku) {}

    record RiskResult(String orderId, String riskTier) {}
    record OfferResult(String orderId, String offerCode) {}
    record Decision(RiskResult risk, OfferResult offer) {}

    static final class BoundedAsyncCache<K, V> {
        private final int maxEntries;
        private final Function<K, ? extends CompletionStage<V>> loader;
        private final LinkedHashMap<K, CompletableFuture<V>> entries =
                new LinkedHashMap<>(16, 0.75f, true);

        BoundedAsyncCache(
                int maxEntries,
                Function<K, ? extends CompletionStage<V>> loader) {
            if (maxEntries <= 0) {
                throw new IllegalArgumentException(
                        "maxEntries must be positive");
            }
            this.maxEntries = maxEntries;
            this.loader = Objects.requireNonNull(loader);
        }

        CompletionStage<V> get(K key) {
            Objects.requireNonNull(key);
            CompletableFuture<V> created;

            synchronized (entries) {
                CompletableFuture<V> cached = entries.get(key);
                if (cached != null) {
                    // A copy prevents callers from completing the shared cache future.
                    return cached.copy();
                }

                if (entries.size() >= maxEntries) {
                    Iterator<Map.Entry<K, CompletableFuture<V>>> iterator =
                            entries.entrySet().iterator();
                    while (iterator.hasNext()) {
                        Map.Entry<K, CompletableFuture<V>> entry =
                                iterator.next();
                        if (entry.getValue().isDone()) {
                            iterator.remove();
                            break;
                        }
                    }
                }

                if (entries.size() >= maxEntries) {
                    return CompletableFuture.<V>failedFuture(
                            new RejectedExecutionException(
                                    "Cache is full of in-flight loads"));
                }

                created = new CompletableFuture<>();
                entries.put(key, created);
            }

            startLoad(key, created);
            return created.copy();
        }

        private void startLoad(K key, CompletableFuture<V> target) {
            try {
                CompletionStage<V> stage =
                        Objects.requireNonNull(
                                loader.apply(key),
                                "loader returned null stage");

                stage.whenComplete((value, error) -> {
                    if (error != null) {
                        removeIfSame(key, target);
                        target.completeExceptionally(unwrap(error));
                    } else if (value == null) {
                        removeIfSame(key, target);
                        target.completeExceptionally(
                                new NullPointerException(
                                        "Cache loader returned null value"));
                    } else {
                        target.complete(value);
                    }
                });
            } catch (RuntimeException error) {
                removeIfSame(key, target);
                target.completeExceptionally(error);
            }
        }

        private void removeIfSame(K key, CompletableFuture<V> expected) {
            synchronized (entries) {
                if (entries.get(key) == expected) {
                    entries.remove(key);
                }
            }
        }

        int size() {
            synchronized (entries) {
                return entries.size();
            }
        }
    }

    static Throwable unwrap(Throwable error) {
        while (error instanceof CompletionException
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static void pause(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new CompletionException(error);
        }
    }

    static CompletionStage<Decision> process(
            OrderEvent event,
            BoundedAsyncCache<ProfileKey, CustomerProfile> profileCache,
            ExecutorService cpuExecutor) {
        String customerId = Objects.requireNonNull(event.customerId())
                .strip().toUpperCase(Locale.ROOT);
        ProfileKey key = new ProfileKey(
                event.tenantId(),
                customerId,
                event.profileVersion());
        CompletionStage<CustomerProfile> profile = profileCache.get(key);

        // Do not schedule normalization if cache admission failed.
        return profile.thenCompose(customer -> {
            CompletableFuture<NormalizedOrder> normalized =
                    CompletableFuture.supplyAsync(
                            () -> new NormalizedOrder(
                                    event.orderId().strip().toUpperCase(Locale.ROOT),
                                    customerId,
                                    event.sku().strip().toUpperCase(Locale.ROOT)),
                            cpuExecutor);

            // Both branches reuse the same normalized result and profile value.
            CompletableFuture<RiskResult> risk =
                    normalized.thenApplyAsync(
                            order -> new RiskResult(
                                    order.orderId(), customer.riskTier()),
                            cpuExecutor);

            CompletableFuture<OfferResult> offer =
                    normalized.thenApplyAsync(
                            order -> new OfferResult(
                                    order.orderId(),
                                    customer.segment() + "-" + order.sku()),
                            cpuExecutor);

            return risk.thenCombine(offer, Decision::new);
        });
    }

    static void shutdown(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException error) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        ExecutorService cpuExecutor = Executors.newFixedThreadPool(4);
        AtomicInteger profileLoads = new AtomicInteger();

        BoundedAsyncCache<ProfileKey, CustomerProfile> profileCache =
                new BoundedAsyncCache<>(
                        64,
                        key -> CompletableFuture.supplyAsync(() -> {
                            profileLoads.incrementAndGet();
                            pause(40); // Simulate a database/service lookup.
                            return new CustomerProfile(
                                    key.customerId(),
                                    "GOLD",
                                    "LOW");
                        }, ioExecutor));

        try {
            List<OrderEvent> events = List.of(
                    new OrderEvent(
                            "o-101", "tenant-a", "customer-7",
                            "sku-1", 12),
                    new OrderEvent(
                            "o-102", "tenant-a", "customer-7",
                            "sku-2", 12),
                    new OrderEvent(
                            "o-103", "tenant-a", "customer-7",
                            "sku-3", 12)
            );

            List<CompletableFuture<Decision>> decisions =
                    new ArrayList<>();
            for (OrderEvent event : events) {
                decisions.add(
                        process(event, profileCache, cpuExecutor)
                                .toCompletableFuture());
            }

            CompletableFuture.allOf(
                    decisions.toArray(CompletableFuture<?>[]::new)).join();

            for (CompletableFuture<Decision> decision : decisions) {
                System.out.println(decision.join());
            }

            System.out.println("profileLoads=" + profileLoads.get());
            System.out.println("cacheEntries=" + profileCache.size());
        } finally {
            shutdown(cpuExecutor);
            shutdown(ioExecutor);
        }
    }
}
```

Lưu thành IntermediateReuseDemo.java, biên dịch và chạy bằng JDK 17+:

```text
javac IntermediateReuseDemo.java
java IntermediateReuseDemo
```

Output dự kiến:

```text
Decision[risk=RiskResult[orderId=O-101, riskTier=LOW], offer=OfferResult[orderId=O-101, offerCode=GOLD-SKU-1]]
Decision[risk=RiskResult[orderId=O-102, riskTier=LOW], offer=OfferResult[orderId=O-102, offerCode=GOLD-SKU-2]]
Decision[risk=RiskResult[orderId=O-103, riskTier=LOW], offer=OfferResult[orderId=O-103, offerCode=GOLD-SKU-3]]
profileLoads=1
cacheEntries=1
```

Thứ tự in kết quả giữ thứ tự event vì chương trình đợi tất cả future rồi duyệt danh sách theo input order. Các callback vẫn có thể chạy đồng thời.

### 13.1. Phân tích ví dụ

- BoundedAsyncCache giữ tối đa 64 entry.
- LinkedHashMap access-order tạo LRU đơn giản.
- Cùng ProfileKey nhận cùng future nội bộ nên ba order chỉ tạo một profile load.
- copy() trả future riêng cho caller, tránh caller tự complete shared future của cache; caller hủy bản copy cũng không hủy load dùng chung.
- Chỉ entry đã hoàn tất mới được eviction.
- Khi mọi slot đều chứa load chưa hoàn tất, key mới bị reject thay vì tạo pending map vô hạn.
- Load lỗi hoặc trả null được xóa khỏi cache để lần sau có thể thử lại.
- NormalizedOrder được tính một lần cho từng order rồi chia sẻ cho hai nhánh risk và offer.
- ProfileKey chứa tenant, customer và profile version để tách scope và freshness.

### 13.2. Giới hạn có chủ đích của demo

Cache trong ví dụ chưa có TTL, byte-size accounting, refresh nền hoặc distributed invalidation. Freshness được thể hiện bằng profileVersion trong key. Production cần thêm chính sách TTL/version phù hợp và giới hạn concurrency ở loader.

Khi cache đầy vì tất cả entry đang tải, demo trả RejectedExecutionException. Caller cần xử lý theo admission/backpressure policy; không nên retry ngay trong vòng lặp nóng.

## 14. Kiểm thử cache và intermediate reuse

Một cache có thể có hit ratio cao nhưng vẫn sai dữ liệu. Cần kiểm tra cả performance và correctness.

### 14.1. Kiểm thử single-flight

- Gửi nhiều request đồng thời cùng key.
- Đếm số lần loader được gọi.
- Xác nhận mọi caller nhận cùng giá trị.
- Xác nhận loader chỉ chạy một lần trong khoảng in-flight.

### 14.2. Kiểm thử key isolation

- Cùng customer nhưng khác tenant phải tạo key khác.
- Cùng tenant/customer nhưng khác profile version phải tạo key khác.
- Locale/model/policy khác nhau phải được tách nếu ảnh hưởng output.

### 14.3. Kiểm thử failure

- Loader ném exception đồng bộ.
- Loader trả failed future.
- Loader trả null stage hoặc null value.
- Load lỗi bị remove.
- Lần gọi tiếp theo có thể chạy loader mới.

### 14.4. Kiểm thử capacity và eviction

- Cache không vượt max entry.
- Entry completed cũ nhất bị evict khi cần slot.
- Entry in-flight không bị evict.
- Cache đầy toàn entry in-flight thì key mới bị reject.
- Khi một load lỗi và slot được giải phóng, key khác có thể được nhận.

### 14.5. Kiểm thử caller isolation

Caller không thể sửa shared future để thay đổi kết quả của caller khác. Nếu payload mutable, kiểm tra defensive copy hoặc chuyển sang immutable type.

### 14.6. Kiểm thử freshness

- Cùng version có thể hit.
- Version mới tạo miss và load snapshot mới.
- TTL hết hạn phải làm refresh theo policy.
- Invalidation không được xóa nhầm key của tenant khác.

## 15. Những lỗi tái sử dụng thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Cache phép tính quá rẻ | Lookup/eviction tốn hơn compute | Benchmark và bỏ cache nếu không có lợi |
| Key thiếu tenant/version/locale | Trả nhầm kết quả | Dùng value key đầy đủ, bất biến |
| Cache mutable object | Caller làm thay đổi dữ liệu dùng chung | Immutable result hoặc defensive copy |
| Cache side effect | Hiểu nhầm cache là exactly-once | Idempotency và transactional mechanism |
| Không có TTL/invalidation | Trả dữ liệu cũ | Version, TTL hoặc invalidation |
| Cache không giới hạn | Heap tăng, GC pressure | Capacity/byte limit và eviction |
| Evict in-flight | Cùng key bị load nhiều lần | Chỉ evict entry đã hoàn tất |
| Không single-flight | Cache stampede | Chia sẻ future theo key |
| Cache lỗi vô thời hạn | Một lỗi làm hỏng mọi request sau | Remove failure, retry có giới hạn |
| Bypass khi cache full không giới hạn | Dependency bị quá tải | Reject/backpressure hoặc bounded loader |
| Chỉ đo hit ratio | Bỏ qua latency, memory và churn | Đo saved load, p95, GC, bytes, eviction |
| Dùng local cache cho consistency nghiêm ngặt | Instance trả các version khác nhau | Source-of-truth hoặc distributed consistency |

## 16. Checklist quyết định có nên tái sử dụng

Trước khi thêm cơ chế reuse:

1. Có bằng chứng computation hoặc I/O đang bị lặp lại không?
2. Chi phí tính lại có lớn hơn lookup/store/maintenance không?
3. Có thể chia sẻ stage trong cùng DAG mà không cần cache không?
4. Kết quả có deterministic và không có side effect không?
5. Key có chứa đầy đủ tenant, version, locale và policy không?
6. Payload có immutable hoặc được copy an toàn không?
7. Freshness có TTL/version/invalidation policy không?
8. Cache có giới hạn entry/byte và eviction không?
9. Cache miss đồng thời có single-flight không?
10. Loader concurrency có giới hạn không?
11. Cache full có backpressure/rejection policy không?
12. Failure và cancellation có semantics rõ không?
13. Metrics có đo hit, miss, load, eviction, rejection và latency không?
14. Benchmark có so sánh end-to-end, memory và GC không?
15. Có test tenant isolation, version change và stale data không?

## 17. Tổng kết

Tái sử dụng kết quả trung gian có ích khi nó loại bỏ computation hoặc I/O lặp lại với chi phí thấp hơn phần chi phí cache và maintenance. Trong cùng graph, ưu tiên chia sẻ một node hoặc future cho các nhánh. Giữa nhiều event, dùng cache có key đầy đủ, freshness rõ ràng, capacity hữu hạn và single-flight. Qua nhiều lần chạy, dùng materialization/checkpoint bền vững có version và commit protocol.

Cache không tự bảo đảm dữ liệu mới, không thay thế idempotency cho side effect và không tự tạo backpressure. Khi capacity đầy, hệ thống cần giới hạn admission; khi source thay đổi, cần version/TTL/invalidation; khi loader lỗi, cần xóa entry lỗi và retry theo policy.

Một cơ chế reuse tốt phải chứng minh được cả hai điều: **kết quả vẫn đúng với ngữ cảnh hiện tại và tổng chi phí xử lý thực sự giảm**. Hãy đo end-to-end latency, dependency load, memory, eviction và failure trước khi giữ cache trong graph.
