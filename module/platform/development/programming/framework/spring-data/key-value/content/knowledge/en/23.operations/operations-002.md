# Giới hạn dữ liệu, theo dõi bộ nhớ và tránh giữ đối tượng vô hạn

Spring Data KeyValue cung cấp abstraction để lưu và truy vấn entity theo keyspace và ID. Khi dùng Map adapter, các entity được giữ trong bộ nhớ của tiến trình JVM. Nếu ứng dụng liên tục thêm dữ liệu mà không có chính sách giới hạn hoặc xóa dữ liệu cũ, heap sẽ tăng dần cho đến khi garbage collector phải làm việc nhiều hơn hoặc ứng dụng gặp OutOfMemoryError.

Muốn vận hành an toàn, cần quản lý cả **dữ liệu được lưu trong adapter** lẫn **các tham chiếu do code ứng dụng giữ lại**. Xóa một biến cục bộ, đóng một request hay chờ TTL logic hết hạn không bảo đảm object được giải phóng nếu vẫn còn tham chiếu sống.

Bài viết tập trung vào cách giới hạn lượng dữ liệu, theo dõi heap và GC, thiết kế thời hạn lưu trữ, dọn dữ liệu theo lô và nhận biết thời điểm Map adapter không còn phù hợp.

## 1. Dữ liệu trong Map adapter nằm ở đâu?

MapKeyValueAdapter lưu dữ liệu trong các cấu trúc Map thuộc tiến trình JVM. Keyspace phân nhóm entity; ID dùng để tìm một entity trong keyspace. Khi một entity được lưu, adapter giữ tham chiếu tới object hoặc dữ liệu đã được mapping theo implementation cụ thể.

Ví dụ entity Session:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(String id, String userId, Instant expiresAt) {
        this.id = id;
        this.userId = userId;
        this.expiresAt = expiresAt;
    }

    public String getId() {
        return id;
    }

    public String getUserId() {
        return userId;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }
}
```

Khi một Session được lưu bằng repository hoặc KeyValueTemplate, bản ghi được giữ trong keyspace sessions của adapter. Nếu không xóa nó, tham chiếu từ Map vẫn tồn tại và object tiếp tục reachable từ GC root thông qua bean adapter.

Sơ đồ đơn giản:

```mermaid
flowchart TD
    A["GC Roots: Spring ApplicationContext"]
    B["MapKeyValueAdapter bean"]
    C["Map keyspace: sessions"]
    D["Entry: session ID"]
    E["Session object"]
    F["Các object được Session tham chiếu"]

    A --> B --> C --> D --> E --> F
```

Garbage collector chỉ thu hồi object khi object không còn reachable từ GC root. Vì adapter vẫn giữ entry, Session chưa thể được thu hồi dù request đã kết thúc từ lâu.

## 2. Hiểu object graph và retained memory

Một entity không chỉ chiếm bộ nhớ bằng các field nhìn thấy trong source code. Nó có thể tham chiếu tới:

- String và mảng ký tự/byte.
- Collection lồng nhau.
- Object con hoặc value object.
- Map, Set và cấu trúc index phụ.
- Metadata, wrapper hoặc object được tạo trong quá trình mapping.
- Các object khác được giữ bởi listener hoặc service.

Do đó, kích thước field nông (shallow size) của một object không phản ánh toàn bộ bộ nhớ mà object khiến JVM phải giữ lại. Khi phân tích heap, cần quan tâm retained size: lượng bộ nhớ có thể được giải phóng nếu một tham chiếu hoặc một nhóm object không còn được giữ.

Ví dụ một Session có thể tham chiếu tới một UserProfile, danh sách quyền và metadata. Nếu Map giữ Session, toàn bộ object graph có thể tiếp tục sống.

Không nên ước lượng heap chỉ bằng cách nhân số lượng entity với số byte của vài field. Hãy đo trên dữ liệu thực tế bằng profiler hoặc heap dump.

## 3. Vì sao dữ liệu tăng không giới hạn?

Các nguyên nhân thường gặp:

1. Ứng dụng tạo entity mới nhưng không có luồng xóa hoặc hết hạn.
2. Session, token, cache entry hoặc job result được lưu mãi dù chỉ cần tồn tại trong thời gian ngắn.
3. Dữ liệu test hoặc dữ liệu phát sinh từ request không được dọn sau khi hoàn tất.
4. Index phụ giữ ID cũ sau khi entity bị xóa.
5. Một collection khác giữ lại entity ngoài adapter.
6. Listener, callback hoặc queue giữ tham chiếu tới payload lớn.
7. Job cleanup không chạy, chạy quá chậm hoặc thất bại nhưng không có cảnh báo.
8. Retry tạo bản ghi mới với ID mới thay vì cập nhật cùng một entity.
9. Mỗi tenant hoặc request tạo một keyspace/nhóm dữ liệu riêng mà không có quota.
10. Ứng dụng tải toàn bộ dữ liệu vào một collection và giữ collection đó lâu hơn dự kiến.

Map adapter không tự biết bản ghi nào đã lỗi thời về mặt nghiệp vụ. Nếu ứng dụng cần thời hạn lưu trữ, giới hạn dung lượng hoặc eviction, cần thiết kế chính sách đó ở tầng ứng dụng hoặc chọn backend có tính năng phù hợp.

## 4. Phân biệt TTL, eviction và delete

Ba khái niệm này có liên quan nhưng không giống nhau:

| Cơ chế | Ý nghĩa | Kết quả đối với bộ nhớ |
|---|---|---|
| TTL (time to live) | Bản ghi được xem là hết hạn sau một thời điểm | Chưa chắc giải phóng heap nếu chưa bị xóa vật lý |
| Eviction | Loại entry khỏi vùng lưu trữ theo chính sách như LRU hoặc giới hạn dung lượng | Có thể giải phóng tham chiếu nếu không còn nơi khác giữ object |
| Delete | Xóa bản ghi khỏi keyspace | Adapter bỏ tham chiếu; GC thu hồi sau khi không còn tham chiếu khác |

Đặt expiresAt trong entity chỉ lưu lại thời điểm hết hạn. Nó không tự làm MapKeyValueAdapter xóa entry vào thời điểm đó.

Tương tự, kiểm tra expiresAt < now khi đọc có thể ngăn trả về bản ghi hết hạn nhưng không xóa entry khỏi Map. Nếu chỉ đánh dấu dữ liệu hết hạn mà không có cleanup, heap vẫn tăng.

Với backend có TTL native, hãy xác minh TTL được áp dụng cho đúng key và có semantics phù hợp. Với Map adapter, cần tự triển khai cơ chế xóa hoặc dùng một cache có eviction nếu bài toán thực sự là cache.

## 5. Xác định chính sách retention trước khi lưu

Mỗi loại dữ liệu nên có chính sách vòng đời rõ ràng:

| Loại dữ liệu | Retention gợi ý | Cách quản lý |
|---|---|---|
| Session đăng nhập | Theo thời hạn phiên và gia hạn | expiresAt, cleanup định kỳ |
| OTP hoặc token tạm | Thời gian ngắn, giới hạn số lần dùng | TTL logic và xóa sau khi dùng |
| Kết quả job | Theo nhu cầu tra cứu và điều tra | Giữ trong khoảng thời gian xác định |
| Cache response | Theo độ mới và ngân sách bộ nhớ | TTL, size limit, eviction |
| Dữ liệu nghiệp vụ chính | Theo yêu cầu nghiệp vụ và lưu trữ | Backend bền vững, retention theo chính sách |
| Audit record | Theo yêu cầu kiểm toán | Lưu ở hệ thống có độ bền, không dùng Map làm kho duy nhất |

Retention phải dựa trên nhu cầu sản phẩm, pháp lý và vận hành. Không nên đặt một TTL chung cho mọi entity trong module vì Session, dữ liệu nghiệp vụ và audit có vòng đời khác nhau.

## 6. Lưu thời điểm hết hạn trên entity

Một cách đơn giản là lưu expiresAt:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private Instant expiresAt;

    // Constructor và accessor được lược bớt.
}
```

Có thể thêm repository query để tìm các session đã hết hạn:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface SessionRepository
        extends KeyValueRepository<Session, String> {

    List<Session> findByExpiresAtBefore(Instant cutoff);
}
```

Method query ở trên minh họa derived query theo property. Cần xác minh keyword và kiểu trả về được hỗ trợ bởi phiên bản Spring Data KeyValue đang dùng. Với Map adapter, truy vấn này có thể cần duyệt các entity nếu không có index trên expiresAt; nó không tự tạo TTL index.

Khi đọc session, service cũng nên kiểm tra thời điểm hết hạn trước khi trả về:

```java
import java.time.Instant;

public Session getActiveSession(String id) {
    Session session = repository.findById(id)
            .orElseThrow(() -> new SessionNotFoundException(id));

    if (!session.getExpiresAt().isAfter(Instant.now())) {
        repository.deleteById(id);
        throw new SessionExpiredException(id);
    }

    return session;
}
```

Đây là kiểm tra ở đường đọc để tránh sử dụng session hết hạn. Cleanup định kỳ vẫn cần thiết vì những session không bao giờ được đọc lại sẽ còn nằm trong Map.

## 7. Dọn dữ liệu hết hạn theo lịch

Có thể dùng Spring Scheduling để chạy cleanup định kỳ:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class SessionCleanupJob {

    private final SessionRepository repository;

    public SessionCleanupJob(SessionRepository repository) {
        this.repository = repository;
    }

    @Scheduled(fixedDelay = 60_000L)
    public void removeExpiredSessions() {
        Instant cutoff = Instant.now();

        List<Session> expired =
                repository.findByExpiresAtBefore(cutoff);

        for (Session session : expired) {
            repository.deleteById(session.getId());
        }
    }
}
```

Bật scheduling bằng `@EnableScheduling` trong cấu hình ứng dụng. Ví dụ trên phù hợp để minh họa với tập dữ liệu nhỏ. Nếu keyspace lớn, findByExpiresAtBefore có thể scan và materialize toàn bộ kết quả vào List, làm tăng bộ nhớ tạm đúng lúc ứng dụng đang chịu áp lực.

Trong production, hãy dọn theo batch hoặc cursor nếu adapter/backend hỗ trợ. Nếu không có API batch/cursor, cần giới hạn kích thước keyspace, chia phạm vi công việc hoặc chuyển cleanup sang backend có khả năng phù hợp.

## 8. Tránh xóa nhầm bản ghi vừa được gia hạn

Cleanup có thể chạy đồng thời với request gia hạn session:

1. Job đọc session và thấy expiresAt đã cũ.
2. Request khác gia hạn session và ghi expiresAt mới.
3. Job dùng snapshot cũ để xóa session.
4. Session vừa gia hạn bị xóa nhầm.

Vì vậy, việc tìm bản ghi hết hạn rồi delete theo ID không luôn an toàn khi có cập nhật đồng thời.

Một biện pháp cơ bản là đọc lại và kiểm tra điều kiện trước khi xóa:

```java
Session current = repository.findById(candidate.getId()).orElse(null);

if (current != null
        && !current.getExpiresAt().isAfter(cutoff)) {
    repository.deleteById(current.getId());
}
```

Đoạn này giảm nguy cơ xóa dựa trên snapshot cũ nhưng vẫn có race window giữa lần đọc lại và delete. Nếu cần bảo đảm mạnh, backend phải cung cấp compare-and-delete, conditional update hoặc optimistic locking/transaction phù hợp. Không phải mọi KeyValueAdapter đều hỗ trợ các primitive đó.

## 9. Giới hạn dung lượng và quota theo keyspace

TTL không phải chính sách duy nhất. Một hệ thống còn có thể giới hạn:

- Tổng số entity trong một keyspace.
- Số entity trên mỗi tenant.
- Số session đang hoạt động của một user.
- Kích thước tối đa của payload.
- Số job result được giữ cùng lúc.
- Tổng ngân sách bộ nhớ cho từng nhóm dữ liệu.

Ví dụ, trước khi tạo một session mới, ứng dụng có thể kiểm tra số session hiện tại của user và áp dụng giới hạn. Cách triển khai cần chú ý concurrency: hai request cùng đọc quota còn trống rồi cùng tạo record có thể vượt giới hạn.

Nếu quota là một ràng buộc cứng, cần thao tác nguyên tử tại backend hoặc một cơ chế điều phối đáng tin cậy. Một chuỗi count rồi save không tự bảo đảm quota khi nhiều request chạy đồng thời.

Đối với dữ liệu tạm có thể loại bỏ, có thể dùng cache giới hạn kích thước với eviction policy. Đối với dữ liệu nghiệp vụ cần giữ chính xác, không được âm thầm eviction chỉ để bảo vệ heap; cần từ chối tải mới, chuyển sang backend bền vững hoặc áp dụng retention đã được nghiệp vụ phê duyệt.

## 10. Tránh giữ object reference ngoài adapter

Ngay cả khi đã delete entity khỏi repository, object vẫn có thể còn sống nếu một thành phần khác giữ tham chiếu.

Các nguồn giữ reference thường gặp:

- Static Map hoặc static List trong ứng dụng.
- Cache không có giới hạn.
- Queue chứa message hoặc payload lớn.
- Listener lưu event đã nhận vào collection.
- ThreadLocal không được remove trong thread pool.
- CompletableFuture hoặc callback giữ closure và object graph.
- Scheduled task giữ danh sách entity lâu dài.
- Log buffer hoặc diagnostic collection giữ payload.

Ví dụ cache không giới hạn:

```java
import java.util.HashMap;
import java.util.Map;

public class CustomerLookupCache {

    private final Map<String, Customer> cache = new HashMap<>();

    public void remember(Customer customer) {
        cache.put(customer.getId(), customer);
    }
}
```

Nếu không có giới hạn kích thước hoặc cơ chế xóa, cache này giữ Customer kể cả sau khi repository đã xóa bản ghi. Cache ứng dụng và Map adapter là hai nơi lưu tham chiếu độc lập.

Với ThreadLocal trong thread pool, cần gọi remove trong finally:

```java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
```

Đừng giữ entity đầy đủ nếu chỉ cần ID hoặc một projection nhỏ. Event queue và asynchronous task nên truyền dữ liệu tối thiểu cần thiết.

## 11. Tránh materialize toàn bộ keyspace

Các thao tác trả về collection lớn có thể tạo áp lực heap:

```java
List<Session> sessions = repository.findAll();
```

List giữ tham chiếu tới toàn bộ Session được trả về. Nếu code tiếp tục tạo một List khác bằng filter/map, heap có thể chứa nhiều collection tham chiếu tới cùng entity hoặc nhiều object đã chuyển đổi.

Với dữ liệu lớn:

- Tránh gọi findAll() chỉ để xử lý một phần dữ liệu.
- Dùng query có điều kiện để thu hẹp tập dữ liệu.
- Xử lý theo batch/cursor nếu adapter hỗ trợ.
- Giải phóng reference tới batch trước khi tải batch tiếp theo.
- Không gom tất cả kết quả vào một collection cuối cùng nếu không cần.
- Giới hạn concurrency của job quét dữ liệu.

Pagination chỉ giúp giảm bộ nhớ nếu implementation thực sự đọc và trả từng phần. Một query implementation có thể vẫn scan toàn bộ keyspace hoặc materialize kết quả trước khi cắt trang. Hãy đo behavior của adapter thay vì suy luận từ kiểu Page hoặc Pageable.

## 12. Theo dõi heap, non-heap và GC

JVM có nhiều vùng bộ nhớ. Với Map adapter, object entity chủ yếu nằm trong heap, nhưng tổng bộ nhớ tiến trình còn bao gồm metaspace, thread stack, direct buffer, code cache và native allocation.

Các tín hiệu cần theo dõi:

| Metric | Điều cần quan sát |
|---|---|
| jvm.memory.used | Heap/non-heap đang sử dụng theo pool |
| jvm.memory.max | Giới hạn vùng bộ nhớ nếu JVM báo được |
| jvm.gc.pause | Thời gian dừng do GC |
| jvm.gc.live.data.size | Dữ liệu sống sau GC nếu metric có sẵn |
| jvm.threads.live | Số thread đang sống |
| Process RSS | Bộ nhớ resident của toàn tiến trình |
| Số entity theo keyspace | Tốc độ tăng dữ liệu và hiệu quả cleanup |
| Số entity hết hạn | Khối lượng retention cần dọn |
| Cleanup duration/failures | Job có theo kịp tốc độ tạo dữ liệu không |

Tên và tính sẵn có của metric phụ thuộc phiên bản Spring Boot, Micrometer, JVM và registry. Với Spring Boot Actuator/Micrometer, cần bật endpoint và export registry phù hợp trước khi dashboard có thể đọc các metric đó.

Không chỉ quan sát phần trăm heap đã dùng. Hãy xem xu hướng sau GC: nếu mức heap live sau các chu kỳ GC liên tục tăng, có thể có dữ liệu được giữ lại lâu dài. Một lần heap tăng trong lúc xử lý request lớn chưa đủ để kết luận memory leak.

## 13. Đọc thông tin heap bằng JMX

Có thể đọc heap usage qua MemoryMXBean:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public class HeapSnapshot {

    public static void printHeapUsage() {
        MemoryMXBean memoryBean =
                ManagementFactory.getMemoryMXBean();

        MemoryUsage heap = memoryBean.getHeapMemoryUsage();

        System.out.printf(
                "heap used=%d MB, committed=%d MB, max=%d MB%n",
                toMb(heap.getUsed()),
                toMb(heap.getCommitted()),
                toMb(heap.getMax())
        );
    }

    private static long toMb(long bytes) {
        return bytes < 0 ? -1 : bytes / (1024 * 1024);
    }
}
```

used là lượng heap đang được dùng tại thời điểm lấy mẫu; committed là lượng heap JVM đã nhận từ hệ điều hành; max là giới hạn tối đa được JVM báo cáo hoặc giá trị âm nếu không xác định.

Đây là snapshot tức thời, không thay thế metrics theo thời gian. Nên lấy mẫu định kỳ qua hệ thống monitoring và so sánh với số entity, request rate, cleanup rate và GC pause.

Không gọi System.gc() như một cách cleanup định kỳ. Đây chỉ là gợi ý cho JVM và có thể gây pause; nó cũng không giải phóng object còn reachable từ Map hoặc collection.

## 14. Dùng heap dump và Java Flight Recorder để tìm object bị giữ

Khi heap tăng bất thường, cần xác định object nào chiếm nhiều retained memory và ai đang giữ chúng.

Quy trình điều tra:

1. Ghi nhận heap usage, GC và tốc độ tăng số entity.
2. Chụp heap dump tại thời điểm đại diện khi có thể làm an toàn.
3. Dùng Eclipse MAT hoặc công cụ tương đương để xem dominator tree.
4. Tìm MapKeyValueAdapter, keyspace Map và các collection lớn.
5. Xem path to GC roots để biết tham chiếu nào giữ object.
6. Kiểm tra cache, listener, queue, ThreadLocal và collection của ứng dụng.
7. So sánh hai heap dump ở các thời điểm khác nhau để xác định nhóm object tăng liên tục.

Java Flight Recorder giúp quan sát allocation, GC pause, object allocation hotspot và hoạt động của thread. Nó hữu ích để xác định code path tạo nhiều object; heap dump hữu ích hơn khi cần biết object nào đang được giữ và bởi tham chiếu nào.

Heap dump có thể chứa dữ liệu nghiệp vụ trong heap. Hãy lưu trữ và chia sẻ file dump theo chính sách bảo vệ dữ liệu của môi trường.

## 15. Đo số entity và tốc độ tăng dữ liệu

Ngoài metric JVM, nên theo dõi số entity trong từng keyspace. Nếu ứng dụng không có API count phù hợp cho từng adapter, có thể duy trì metric nghiệp vụ tại điểm ghi/xóa, nhưng cần xử lý sai lệch khi thao tác thất bại hoặc chạy lặp.

Một số metric hữu ích:

- keyvalue.entities{keyspace="sessions"}: số entity hiện có.
- keyvalue.entities.created: số entity được tạo trong khoảng thời gian.
- keyvalue.entities.deleted: số entity được xóa.
- keyvalue.cleanup.deleted: số bản ghi cleanup đã xóa.
- keyvalue.cleanup.duration: thời gian job cleanup.
- keyvalue.cleanup.failures: số lần cleanup thất bại.
- keyvalue.expired.pending: số bản ghi đã hết hạn nhưng chưa xóa.

Đây là tên metric gợi ý do ứng dụng định nghĩa, không phải tên metric mặc định của Spring Data KeyValue. Nếu dùng Micrometer, tránh gắn ID hoặc userId làm tag vì cardinality rất cao. Chỉ dùng các tag có tập giá trị giới hạn như keyspace, operation hoặc outcome.

## 16. Thiết kế cảnh báo và ngưỡng

Một cảnh báo hữu ích nên dựa trên xu hướng và thời gian duy trì, không chỉ một mẫu đơn lẻ.

Ví dụ tín hiệu cần cảnh báo:

- Heap live sau GC tăng liên tục qua nhiều cửa sổ.
- Heap usage tiến sát giới hạn trong một khoảng thời gian.
- GC pause hoặc tần suất GC tăng vượt ngân sách.
- Số entity trong keyspace vượt quota.
- Tốc độ tạo entity lớn hơn tốc độ cleanup trong thời gian dài.
- Cleanup job thất bại hoặc thời gian chạy vượt chu kỳ.
- Số bản ghi hết hạn chờ xóa tăng liên tục.
- RSS tăng dù heap ổn định, gợi ý kiểm tra native memory hoặc thread.

Ngưỡng cụ thể phải dựa trên heap sizing, latency SLO, GC collector và tải thực tế. Không nên đặt một ngưỡng phần trăm chung cho mọi ứng dụng. Cảnh báo cần kèm runbook: xác định keyspace tăng, kiểm tra job cleanup, xem GC log và quyết định giới hạn ghi hoặc chuyển workload.

## 17. Giới hạn Map adapter trong vận hành

Map adapter phù hợp cho học tập, test, prototype hoặc dữ liệu nhỏ có thể tái tạo. Nó có các giới hạn quan trọng:

- Dữ liệu nằm trong heap của tiến trình.
- Dữ liệu mất khi JVM kết thúc hoặc ứng dụng restart.
- Nhiều instance không tự chia sẻ cùng một Map.
- Không có replication hoặc backup tự động.
- Không có TTL/eviction policy chung được bảo đảm bởi KeyValueRepository.
- Không có giới hạn dung lượng tự động theo keyspace.
- Quét và giữ collection lớn có thể tạo áp lực heap/GC.
- Một instance có thể OOM dù các instance khác còn nhiều bộ nhớ.

KeyValueTemplate và repository cung cấp API truy cập thống nhất, nhưng không biến Map adapter thành một cache phân tán hoặc database bền vững. Nếu cần persistence, TTL native, eviction, giới hạn bộ nhớ và chia sẻ nhiều instance, hãy chọn backend được thiết kế cho các yêu cầu đó và dùng Spring Data module/adapter tương ứng.

## 18. Checklist giới hạn dữ liệu và bộ nhớ

1. Phân loại entity theo vòng đời: tạm thời, cache, nghiệp vụ hoặc audit.
2. Đặt retention/TTL rõ ràng cho dữ liệu tạm.
3. Xóa vật lý bản ghi hết hạn; không chỉ đánh dấu expiresAt.
4. Giới hạn số entity, payload và quota theo keyspace/tenant.
5. Không dùng count rồi save như một quota nguyên tử khi có concurrent writer.
6. Dọn dữ liệu theo batch/cursor nếu backend hỗ trợ.
7. Tránh findAll() và collection kết quả quá lớn.
8. Xem xét cache, queue, listener và ThreadLocal giữ reference ngoài adapter.
9. Theo dõi heap used/max, GC pause, RSS và số entity theo keyspace.
10. Dùng heap dump/JFR để tìm object giữ bộ nhớ khi xu hướng bất thường.
11. Kiểm tra cleanup job có chạy đủ nhanh và không xóa nhầm dữ liệu vừa gia hạn.
12. Đặt cảnh báo theo xu hướng heap live và tốc độ tăng dữ liệu.
13. Chuyển sang backend phù hợp khi cần durability, TTL native, quota hoặc nhiều instance.

Map adapter giữ dữ liệu trong bộ nhớ nên ứng dụng phải chủ động giới hạn số entity và thời gian lưu. Theo dõi heap cùng GC giúp phát hiện tăng trưởng bất thường, còn cleanup và chính sách retention giúp loại bỏ tham chiếu không còn cần thiết. Khi dữ liệu cần tồn tại lâu, chia sẻ giữa nhiều instance hoặc được quản lý bằng TTL/eviction có bảo đảm, hãy chọn backend có khả năng lưu trữ và vận hành tương ứng thay vì dựa vào một Map không giới hạn.



