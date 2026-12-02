# Quản lý kích thước dữ liệu, vòng đời đối tượng và áp lực GC

Với Map-backed Spring Data KeyValue, adapter giữ entity bằng các tham chiếu trong heap của JVM. Dữ liệu không tự biến mất chỉ vì request đã kết thúc hoặc người dùng đã rời màn hình. Một entry tiếp tục chiếm bộ nhớ khi store, cache, collection, listener hoặc một object khác còn giữ đường tham chiếu tới nó.

Quản lý bộ nhớ vì vậy cần hai việc song song: giới hạn thời gian và số lượng dữ liệu được giữ trong store; đồng thời kiểm soát các tham chiếu ngoài store để object có thể trở nên không còn reachable khi hết vòng đời. Garbage Collector chỉ thu hồi object không còn được tham chiếu từ các GC roots; nó không tự hiểu entity nào đã hết hạn theo nghiệp vụ.

## 1. Phân biệt dữ liệu đang sống và object được cấp phát tạm

Khi theo dõi bộ nhớ, cần phân biệt hai khái niệm:

- **Retained/live data:** object vẫn còn reachable và phải được giữ lại, ví dụ entity còn nằm trong Map hoặc cache.
- **Allocation churn:** object mới được tạo liên tục rồi sớm trở nên unreachable, ví dụ DTO, query result, iterator wrapper hoặc collection tạm.

Hai tình huống tạo áp lực khác nhau. Store giữ quá nhiều entity làm live set lớn và khiến heap còn ít khoảng trống. Query tạo nhiều collection tạm có thể làm allocation rate tăng, khiến các đợt Young GC diễn ra thường xuyên dù dữ liệu cuối cùng không tăng.

Một luồng đọc có thể tạo object tạm như sau:

~~~text
Map store
   |
   +--> Product objects (được giữ lâu)
   |
   +--> findAll / query
           |
           +--> result List
           +--> DTO objects
           +--> response serialization buffers
                    |
                    +--> trở nên unreachable sau request
~~~

Nếu request giữ collection kết quả trong cache hoặc một biến static, các object tưởng là tạm lại trở thành dữ liệu sống lâu. Vì vậy, cần tìm cả nguồn giữ dữ liệu lẫn nơi tạo allocation.

## 2. Vòng đời của một entity trong Map store

Một entity thường đi qua các giai đoạn:

1. Được tạo từ request, message hoặc tác vụ nền.
2. Được lưu vào repository hoặc KeyValueTemplate.
3. Được đọc và sử dụng trong một hay nhiều use case.
4. Hết hạn theo quy tắc nghiệp vụ hoặc bị xóa.
5. Không còn tham chiếu từ store và các thành phần khác.
6. Đủ điều kiện để GC thu hồi khi JVM thực hiện chu kỳ phù hợp.

Xóa entity khỏi repository chỉ xử lý một đường tham chiếu. Ví dụ, nếu một cache vẫn giữ cùng object thì object chưa thể được thu hồi:

~~~java
Product product = products.findById("p-100").orElseThrow();

products.deleteById("p-100");

// Cache vẫn giữ Product nên object còn reachable.
recentlyViewed.put(product.getId(), product);
~~~

Nếu cache cần giữ dữ liệu sau khi xóa khỏi repository, đó là chính sách retention riêng và phải có giới hạn. Nếu không cần giữ nữa, hãy xóa entry khỏi cache hoặc chỉ cache ID/DTO gọn thay vì giữ toàn bộ entity graph.

## 3. Tìm các nguồn giữ tham chiếu ngoài dự kiến

GC roots là các điểm bắt đầu mà JVM dùng để xác định object còn reachable. Trong ứng dụng Spring, một số nguồn giữ tham chiếu thường gặp là:

| Nguồn giữ | Ví dụ | Cách kiểm soát |
|---|---|---|
| Static field | `static Map<String, Product>` | Tránh cache static không giới hạn; cung cấp chính sách xóa |
| Singleton bean | Collection nằm trong service singleton | Giới hạn kích thước và thời gian lưu |
| Cache | Cache không có maximum size hoặc expiry | Dùng eviction theo size/time và theo dõi hit/miss |
| ThreadLocal | Giữ request context hoặc entity sau khi thread xử lý xong | Gọi `remove()` trong `finally` |
| Listener/callback | Listener được đăng ký lâu dài và giữ closure chứa entity | Hủy đăng ký khi hết vòng đời; không capture object lớn |
| Future/task queue | Task chưa chạy giữ payload trong closure | Giới hạn queue và thời gian chờ; hủy task hết hạn |
| Iterator/result | Kết quả query hoặc iterator còn được giữ | Tiêu thụ xong thì bỏ tham chiếu; đóng CloseableIterator |

Ví dụ với ThreadLocal, cần dọn giá trị trong mọi nhánh thực thi:

~~~java
private static final ThreadLocal<String> CURRENT_TENANT =
    new ThreadLocal<>();

public void process(String tenantId) {
    CURRENT_TENANT.set(tenantId);
    try {
        // Xử lý công việc của tenant.
    } finally {
        CURRENT_TENANT.remove();
    }
}
~~~

Không lưu entity hoặc object graph lớn trong ThreadLocal. Thread pool thường tái sử dụng thread sau khi request kết thúc; nếu không gọi `remove()`, dữ liệu của request cũ có thể tồn tại lâu hơn dự kiến hoặc bị nhìn thấy sai ngữ cảnh ở tác vụ tiếp theo.

## 4. Đặt giới hạn cho cache và dữ liệu phụ

Một cache không có giới hạn có thể trở thành một store thứ hai mà không có chính sách vòng đời rõ ràng. Mỗi cache cần xác định:

- **Maximum size/weight:** giới hạn số entry hoặc tổng trọng lượng ước lượng.
- **Expiry:** hết hạn sau thời gian kể từ khi ghi hoặc truy cập.
- **Eviction policy:** chọn entry nào bị loại khi vượt giới hạn.
- **Invalidation:** xóa cache khi entity bị cập nhật hoặc xóa.
- **Ownership:** cache giữ entity, DTO hay chỉ ID.
- **Metrics:** theo dõi kích thước, hit/miss, eviction và số entry hết hạn.

Không dùng `SoftReference` như một cơ chế cache production mặc định. Thời điểm JVM thu hồi soft reference phụ thuộc áp lực bộ nhớ và không thay thế được maximum size, expiry hoặc invalidation rõ ràng. `WeakReference` cũng không phù hợp để biểu diễn dữ liệu cần tồn tại theo một thời hạn nghiệp vụ.

Nếu cache chỉ cần phục vụ một request, giữ dữ liệu trong phạm vi request thường dễ quản lý hơn. Nếu cần chia sẻ giữa request, hãy dùng cache có giới hạn và quy định rõ khi nào dữ liệu bị loại bỏ.

## 5. Xây dựng chính sách TTL và retention cho entity

Map adapter cơ bản không tự cung cấp TTL như một số key-value server. Nếu entity cần hết hạn, ứng dụng phải biểu diễn thời điểm hết hạn và có cơ chế dọn dữ liệu.

Ví dụ Product có thời điểm hết hạn:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private Instant expiresAt;

    protected Product() {
    }

    public Product(String id, String name, Instant expiresAt) {
        this.id = id;
        this.name = name;
        this.expiresAt = expiresAt;
    }

    public String getId() {
        return id;
    }

    public Instant getExpiresAt() {
        return expiresAt;
    }
}
~~~

Repository có thể khai báo query tìm entity đã hết hạn:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByExpiresAtBefore(
        Instant cutoff,
        Pageable pageable
    );
}
~~~

Một tác vụ định kỳ dọn theo batch:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.data.domain.PageRequest;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ProductRetentionJob {

    private static final int BATCH_SIZE = 500;
    private static final int MAX_BATCHES_PER_RUN = 20;

    private final ProductRepository products;

    public ProductRetentionJob(ProductRepository products) {
        this.products = products;
    }

    @Scheduled(fixedDelayString = "${app.retention.cleanup-delay:60000}")
    public void removeExpiredProducts() {
        Instant cutoff = Instant.now();
        PageRequest firstBatch = PageRequest.of(0, BATCH_SIZE);

        for (int batch = 0; batch < MAX_BATCHES_PER_RUN; batch++) {
            List<Product> expired =
                products.findByExpiresAtBefore(cutoff, firstBatch);

            if (expired.isEmpty()) {
                return;
            }

            expired.forEach(product ->
                products.deleteById(product.getId())
            );
        }
    }
}
~~~

Bật scheduling trong cấu hình ứng dụng bằng `@EnableScheduling`. Ví dụ dùng `Pageable` để giới hạn số entity được giữ trong mỗi batch. Trước khi dùng, cần kiểm tra query method, toán tử `Before` và Pageable được adapter/version thực tế hỗ trợ.

Mỗi lần chạy bị giới hạn tối đa 20 batch (10.000 entity trong ví dụ). Nếu còn dữ liệu hết hạn, lần chạy định kỳ tiếp theo tiếp tục dọn; giới hạn này tránh một job giữ scheduler thread quá lâu khi backlog lớn hoặc dữ liệu hết hạn liên tục được thêm vào.

Với Map adapter, giới hạn batch không nhất thiết đồng nghĩa chỉ quét 500 entry. Query theo thuộc tính có thể vẫn duyệt toàn bộ keyspace rồi mới giới hạn kết quả. Nếu dữ liệu lớn, cân nhắc chỉ mục phụ theo thời điểm hết hạn hoặc adapter/backend có TTL và truy vấn phù hợp.

## 6. Chọn retention policy theo ý nghĩa dữ liệu

Không phải entity nào cũng nên hết hạn theo cùng một quy tắc:

| Loại dữ liệu | Chính sách thường gặp | Lưu ý |
|---|---|---|
| Session/tạm thời | TTL ngắn, gia hạn khi hoạt động | Xóa khi hết hạn; không giữ session vô thời hạn |
| Cache projection | TTL hoặc eviction theo size | Có thể tái tạo từ nguồn chính |
| Trạng thái tác vụ | Giữ tới khi hoàn tất rồi retention thêm một khoảng | Cần giữ đủ thông tin phục vụ retry/audit |
| Audit/history | Retention theo yêu cầu nghiệp vụ hoặc pháp lý | Không xóa chỉ vì heap tăng; cân nhắc kho lưu trữ bền vững |
| Dữ liệu tham chiếu | Giữ lâu hoặc cập nhật theo phiên bản | Có thể dùng cache bounded |
| Kết quả tính toán tạm | TTL và maximum size | Tránh mỗi key tạo một entry không có giới hạn |

Retention cần được xác định từ yêu cầu dữ liệu. Nếu dữ liệu phải lưu để audit hoặc phục hồi, chuyển nó sang backend bền vững có chính sách lưu trữ phù hợp; không dùng Map heap làm nơi lưu duy nhất chỉ vì muốn truy cập nhanh.

## 7. Dọn dữ liệu theo batch và tránh tạo thêm áp lực GC

Một lần gọi `findAll()` trên keyspace lớn có thể tạo một collection giữ nhiều entity cùng lúc. Nếu sau đó tạo thêm DTO, sort hoặc response buffer, peak heap có thể cao hơn đáng kể so với live set của store.

Để giảm áp lực trong tác vụ dọn:

- Xử lý theo batch vừa với ngân sách heap.
- Xóa từng ID sau khi xác nhận hết hạn.
- Không giữ toàn bộ kết quả đã xóa trong một collection audit tạm.
- Nếu backend hỗ trợ cursor, dùng iterator và đóng tài nguyên sau khi xử lý.
- Tránh chạy nhiều cleanup job đồng thời trên cùng keyspace.
- Ghi metric số entry đã xử lý, thời gian và lỗi để điều chỉnh batch.

Ví dụ dùng iterator cần đóng đúng cách:

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.util.CloseableIterator;
import org.springframework.stereotype.Component;

@Component
public class ExpiredProductScanner {

    private static final int BATCH_SIZE = 500;
    private static final int MAX_BATCHES_PER_RUN = 20;

    private final KeyValueTemplate template;

    public ExpiredProductScanner(KeyValueTemplate template) {
        this.template = template;
    }

    public void scanExpired() {
        Instant now = Instant.now();

        template.execute(adapter -> {
            for (int batch = 0; batch < MAX_BATCHES_PER_RUN; batch++) {
                List<Object> expiredIds = new ArrayList<>(BATCH_SIZE);

                try (CloseableIterator<Map.Entry<Object, Product>> iterator =
                         adapter.entries("products", Product.class)) {

                    while (iterator.hasNext()) {
                        Map.Entry<Object, Product> entry = iterator.next();
                        Product product = entry.getValue();

                        if (product.getExpiresAt().isBefore(now)
                                && expiredIds.size() < BATCH_SIZE) {
                            expiredIds.add(entry.getKey());
                        }
                    }
                }

                if (expiredIds.isEmpty()) {
                    return null;
                }

                expiredIds.forEach(id -> adapter.delete(id, "products"));
            }

            return null;
        });
    }
}
~~~

Đoạn code gom tối đa 500 ID rồi mới xóa sau khi đóng iterator, tránh thay đổi Map ngay trong lúc đang duyệt. Mỗi vòng lặp quét lại để lấy batch kế tiếp; cách này có thể tốn nhiều lượt quét trên Map lớn. Hãy dùng đúng overload `entries` được API của phiên bản dự án cung cấp. Nếu adapter chỉ trả về một collection đã materialize, try-with-resources không làm nó trở thành streaming.

## 8. Hiểu áp lực GC khi live set tăng

Trong ví dụ iterator, `entries` là API của `KeyValueAdapter`, được truy cập qua `KeyValueTemplate.execute(adapter -> ...)`; overload `entries(keyspace, type)` có từ Spring Data KeyValue 2.5. Với phiên bản cũ hơn, dùng `entries(keyspace)` và xử lý kiểu value theo hợp đồng adapter. Việc gom ID rồi xóa sau khi đóng iterator tránh sửa cấu trúc Map trong lúc đang duyệt. Scanner cũng giới hạn 20 batch mỗi lần gọi; nếu còn dữ liệu hết hạn, scheduler hoặc caller gọi lại ở lượt sau.

JVM thường thu hồi object ngắn hạn ở các vùng young generation. Object sống qua nhiều chu kỳ có thể được chuyển sang old generation. Khi Map giữ entity trong thời gian dài, phần lớn object đó trở thành dữ liệu sống lâu; GC phải duy trì và kiểm tra tập object này.

Một số dấu hiệu thường gặp:

- Young GC xảy ra dày do query hoặc mapping tạo nhiều object tạm.
- Old generation tăng dần vì entity/cache không được xóa.
- Thời gian pause tăng khi heap gần giới hạn hoặc live set lớn.
- Sau cleanup, heap used có thể giảm sau GC nhưng heap committed vẫn giữ ở mức cao để JVM tái sử dụng.
- Nếu live set gần bằng heap tối đa, ứng dụng có nguy cơ gặp `OutOfMemoryError`.

Không nên chỉ nhìn số lần GC. Cần phân biệt GC đang xử lý nhiều object tạm với tình huống object sống lâu bị giữ ngoài dự kiến. Hai nguyên nhân cần cách sửa khác nhau: giảm allocation churn hoặc giảm retained live set.

## 9. Không dùng System.gc() để thay thế quản lý vòng đời

Gọi `System.gc()` không bảo đảm JVM sẽ chạy full GC ngay, cũng không bảo đảm bộ nhớ được trả về hệ điều hành. Đây chỉ là một gợi ý; JVM có thể bỏ qua hoặc xử lý theo chính sách collector.

Không gọi `System.gc()` sau mỗi lần xóa repository. Hành động này có thể gây pause lớn mà không giải quyết nguyên nhân nếu cache, static field hoặc Map vẫn giữ object.

Cũng không dựa vào finalizer để dọn tài nguyên. Finalization không có thời điểm thực thi đáng tin cậy và đã bị deprecated trong các JDK hiện đại. Tài nguyên như connection, file hoặc iterator cần được đóng bằng try-with-resources hoặc lifecycle rõ ràng; dữ liệu entity cần được xóa theo retention policy.

## 10. Vòng đời bean và shutdown của ứng dụng

Khi Spring context dừng, các singleton bean được giải phóng khỏi context, nhưng việc đóng tài nguyên phải được thực hiện tường minh. Nếu adapter dùng remote client, connection pool hoặc executor, hãy đóng chúng bằng `@PreDestroy`, `DisposableBean` hoặc cơ chế lifecycle mà thư viện client hỗ trợ.

~~~java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
public class RemoteStoreResources {

    private final RemoteClient client;

    public RemoteStoreResources(RemoteClient client) {
        this.client = client;
    }

    @PreDestroy
    public void close() {
        client.close();
    }
}
~~~

Ví dụ `RemoteClient` là abstraction của ứng dụng. Đóng client giải phóng connection và thread liên quan; không đồng nghĩa phải xóa dữ liệu trong backend. Với Map store chỉ thuộc một context, khi không còn tham chiếu tới adapter/store, dữ liệu trong heap sẽ đủ điều kiện thu hồi. Nếu store được chia sẻ hoặc có chủ đích giữ lại, không gọi `clear()` chỉ để “dọn GC” khi shutdown.

## 11. Chẩn đoán object bị giữ lại

Khi heap tăng nhưng không giảm sau khi workload kết thúc, hãy điều tra đường tham chiếu thay vì tăng heap ngay lập tức:

1. Chụp heap dump trong trạng thái đại diện.
2. Mở bằng Eclipse MAT hoặc công cụ tương đương.
3. Xem dominator tree để tìm object hoặc collection giữ nhiều retained heap.
4. Dùng Path to GC Roots để tìm static field, singleton, thread, ThreadLocal, listener hoặc cache giữ object.
5. Kiểm tra Map adapter còn entry nào không; xác nhận cleanup đã chạy và keyspace đã được xóa đúng.
6. So sánh heap dump trước/sau cleanup để biết retained object có thực sự biến mất hay không.

JFR hữu ích để tìm allocation hot spots và thời điểm GC. Heap dump hữu ích để tìm object còn sống và đường giữ tham chiếu. Hai công cụ trả lời hai câu hỏi khác nhau; không thay thế nhau.

Nếu dominator tree cho thấy một cache chiếm phần lớn heap, sửa chính sách cache. Nếu nhiều entity vẫn được giữ bởi Map, kiểm tra TTL/cleanup. Nếu ThreadLocal hoặc task queue giữ dữ liệu, sửa lifecycle của thread và task. Chỉ tăng `-Xmx` sau khi hiểu live set và xác định dung lượng mới đáp ứng được nhu cầu hợp lý.

## 12. Kiểm thử vòng đời và cleanup

Nên kiểm tra hành vi hết hạn ở cấp service/repository và xác nhận cả dữ liệu trong store lẫn cache liên quan:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.time.temporal.ChronoUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRetentionTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private ProductRetentionJob retentionJob;

    @Test
    void cleanupRemovesExpiredProductsAndKeepsActiveOnes() {
        Instant now = Instant.now();

        products.save(new Product(
            "expired-1",
            "Temporary",
            now.minus(1, ChronoUnit.HOURS)
        ));

        products.save(new Product(
            "active-1",
            "Current",
            now.plus(1, ChronoUnit.DAYS)
        ));

        retentionJob.removeExpiredProducts();

        assertThat(products.findById("expired-1")).isEmpty();
        assertThat(products.findById("active-1")).isPresent();
    }
}
~~~

Trong test thực tế, inject `ProductRepository` và `ProductRetentionJob` qua constructor hoặc Spring test context; có thể dùng `Clock` được inject thay cho `Instant.now()` để kiểm thử thời gian ổn định. Cũng cần kiểm tra:

- Cleanup chạy nhiều lần vẫn an toàn và không xóa nhầm entity còn hạn.
- Một batch lỗi không khiến toàn bộ dữ liệu bị đánh dấu đã dọn.
- Cache và listener không giữ object sau khi xóa.
- Job không chạy chồng lấn ngoài dự kiến.
- Iterator và remote resource được đóng khi có exception.

## 13. Checklist quản lý vòng đời và GC

- [ ] Xác định thời gian lưu hợp lệ cho từng loại entity.
- [ ] Có TTL, retention hoặc eviction policy cho dữ liệu tạm.
- [ ] Giới hạn kích thước cache và queue.
- [ ] Dọn ThreadLocal trong `finally`.
- [ ] Hủy listener/callback khi hết vòng đời.
- [ ] Không giữ entity graph lớn trong static field hoặc singleton collection.
- [ ] Xử lý kết quả query và iterator ngay khi xong; đóng CloseableIterator.
- [ ] Dọn dữ liệu theo batch và tránh nhiều cleanup job cùng chạy.
- [ ] Phân biệt allocation churn với retained live set khi điều tra GC.
- [ ] Dùng heap dump/Path to GC Roots khi object không được thu hồi.
- [ ] Đóng client, pool và executor theo lifecycle của Spring bean.
- [ ] Không dùng `System.gc()`, finalizer hoặc soft reference làm chính sách quản lý bộ nhớ.
- [ ] Không xóa dữ liệu cần audit chỉ để giảm heap; chuyển sang store có durability phù hợp.

Quản lý bộ nhớ hiệu quả bắt đầu từ vòng đời dữ liệu và quyền sở hữu tham chiếu. Khi mỗi entity có thời hạn lưu rõ ràng, cache và task queue có giới hạn, cleanup chạy theo batch và tài nguyên được đóng đúng lifecycle, GC có thể làm việc trên một live set có kiểm soát thay vì phải xử lý dữ liệu bị giữ lại vô thời hạn.

## Tài liệu tham khảo

- [Java Garbage Collection Tuning Guide](https://docs.oracle.com/en/java/javase/21/gctuning/)
- [Java Troubleshooting Guide — Memory Leaks](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html)
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/)
- [Spring Framework — Bean Lifecycle](https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)

