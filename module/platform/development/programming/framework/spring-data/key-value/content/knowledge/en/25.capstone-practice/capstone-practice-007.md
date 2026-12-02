# Mô phỏng mất cập nhật khi nhiều luồng cùng sửa dữ liệu

Một lỗi đồng thời phổ biến trong ứng dụng lưu trữ là **lost update**: hai luồng cùng đọc một giá trị cũ, mỗi luồng tính ra kết quả mới từ snapshot đó, rồi lần ghi sau ghi đè kết quả của lần ghi trước. Cả hai lệnh ghi có thể thành công, nhưng một thay đổi nghiệp vụ đã bị mất.

Trong Spring Data KeyValue, tình huống này có thể xuất hiện khi hai request cùng đọc một entity qua repository hoặc KeyValueTemplate, thay đổi một thuộc tính rồi gọi `update`. Một thao tác `put` riêng lẻ có thể an toàn ở mức cấu trúc Map, nhưng chuỗi **đọc → tính toán → ghi** không tự trở thành một thao tác nguyên tử.

Bài thực hành xây dựng một kho tồn với số lượng ban đầu 100. Hai luồng cùng đặt giữ 10 sản phẩm. Kết quả đúng phải là 80; nếu cả hai cùng ghi từ snapshot 100, kết quả cuối có thể là 90. Sau khi tái hiện lỗi bằng test đồng bộ có chủ đích, bạn sẽ so sánh khóa trong một tiến trình với cơ chế compare-and-set nguyên tử tại storage.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích lost update bằng một lịch thực thi cụ thể.
- Phân biệt thread-safe operation với atomic read-modify-write.
- Dùng CountDownLatch để tái hiện race condition một cách lặp lại được.
- Kiểm tra lost update qua Spring Context và MapKeyValueAdapter thật.
- Hiểu vì sao hai lệnh update đều thành công nhưng một thay đổi vẫn bị mất.
- Áp dụng khóa trong một tiến trình và nêu rõ giới hạn của nó.
- Thiết kế optimistic compare-and-set dựa trên version ở storage có hỗ trợ atomicity.
- Viết kiểm thử chứng minh cả lỗi lẫn biện pháp khắc phục.

## 1. Bối cảnh nghiệp vụ: hai yêu cầu giữ hàng

Giả sử keyspace `stock-items` có một entity:

| Thuộc tính | Giá trị ban đầu |
|---|---:|
| ID | SKU-1 |
| quantity | 100 |
| version | 0 |

Hai request đến gần như cùng lúc:

- Request A giữ 10 sản phẩm.
- Request B giữ 10 sản phẩm.

Nếu xử lý tuần tự, trạng thái sẽ là:

\[
100 - 10 - 10 = 80
\]

Nhưng nếu cả hai cùng đọc quantity = 100 trước khi ghi, mỗi luồng tính ra 90:

\[
A: 100 - 10 = 90
\]

\[
B: 100 - 10 = 90
\]

Sau đó hai luồng lần lượt ghi giá trị 90. Giá trị cuối là 90 thay vì 80. Cả hai request có thể nhận phản hồi thành công dù hệ thống chỉ ghi nhận một lần giữ hàng.

### Lịch thực thi gây mất cập nhật

| Thời điểm | Luồng A | Luồng B | quantity trong Map |
|---|---|---|---:|
| T0 | Đọc entity | — | 100 |
| T1 | — | Đọc entity | 100 |
| T2 | Tính 100 - 10 = 90 | — | 100 |
| T3 | — | Tính 100 - 10 = 90 | 100 |
| T4 | Ghi 90 | — | 90 |
| T5 | — | Ghi 90 | 90 |

*Hai lần ghi đều thành công; kết quả của một lần cập nhật bị ghi đè.*

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Spring Data KeyValue
    A->>S: findById(SKU-1)
    S-->>A: quantity=100, version=0
    B->>S: findById(SKU-1)
    S-->>B: quantity=100, version=0
    A->>A: Tính quantity=90
    B->>B: Tính quantity=90
    A->>S: update(SKU-1, quantity=90)
    S-->>A: Ghi thành công
    B->>S: update(SKU-1, quantity=90)
    S-->>B: Ghi thành công
    Note over S: Giá trị cuối 90, thay vì 80
~~~

## 2. Chuẩn bị entity và repository

Entity dùng keyspace riêng và có thuộc tính version để quan sát số lần cập nhật:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("stock-items")
public class StockItem {

    @Id
    private String id;

    private int quantity;

    // Trường version do ứng dụng quản lý trong bài thực hành.
    private long version;

    protected StockItem() {
    }

    public StockItem(String id, int quantity, long version) {
        this.id = id;
        this.quantity = quantity;
        this.version = version;
    }

    public String getId() {
        return id;
    }

    public int getQuantity() {
        return quantity;
    }

    public long getVersion() {
        return version;
    }
}
~~~

Entity không cung cấp setter. Khi cập nhật, chương trình tạo một snapshot mới thay vì sửa object đang được giữ trong Map. Cách làm này giúp bài thực hành tập trung vào xung đột giữa các lần đọc/ghi, tránh việc hai luồng vô tình cùng sửa một object mutable thông qua reference dùng chung.

Repository:

~~~java
import org.springframework.data.repository.CrudRepository;

public interface StockItemRepository
        extends CrudRepository<StockItem, String> {
}
~~~

Repository cung cấp `findById`, `save` và các thao tác CRUD. Trong bài mô phỏng, phần ghi dùng `KeyValueOperations.update(id, entity)` để thể hiện rõ thao tác ghi vào keyspace sau khi hai luồng đã đọc cùng snapshot.

## 3. Tạo Spring Context dùng MapKeyValueAdapter thật

Dùng cấu hình Map repositories để Spring tạo repository proxy và KeyValueTemplate:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = StockItemRepository.class)
@Import(SynchronizedInventoryService.class)
public class InventoryTestConfiguration {
}
~~~

Integration test sẽ inject:

- `StockItemRepository` để đọc entity.
- `KeyValueOperations` để gọi update theo ID tường minh.
- `KeyValueAdapter` để xác nhận cấu hình đang dùng MapKeyValueAdapter thật nếu cần.

Không mock repository trong bài thực hành này. Mục đích là quan sát lost update qua đường đi thực tế từ repository/template tới Map adapter.

## 4. Xây dựng thao tác giữ hàng

Thuật toán nghiệp vụ cơ bản đọc entity, kiểm tra số lượng, tạo snapshot mới rồi ghi lại:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class InventoryService {

    private final KeyValueOperations operations;

    public InventoryService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public StockItem reserve(String id, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Số lượng giữ phải lớn hơn 0"
            );
        }

        StockItem current = operations.findById(id, StockItem.class)
            .orElseThrow(() -> new StockItemNotFoundException(id));

        if (current.getQuantity() < amount) {
            throw new InsufficientStockException(id);
        }

        StockItem updated = new StockItem(
            current.getId(),
            current.getQuantity() - amount,
            current.getVersion() + 1
        );

        operations.update(id, updated);
        return updated;
    }
}
~~~

Hai ngoại lệ nghiệp vụ có thể được khai báo đơn giản:

~~~java
public class StockItemNotFoundException extends RuntimeException {
    public StockItemNotFoundException(String id) {
        super("Không tìm thấy mặt hàng: " + id);
    }
}

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String id) {
        super("Không đủ tồn kho cho mặt hàng: " + id);
    }
}
~~~

Thuật toán trên đúng khi các yêu cầu được xử lý tuần tự. Nó chưa có cơ chế bảo vệ khoảng thời gian từ lúc đọc entity đến lúc ghi entity. Hai request có thể cùng vượt qua kiểm tra số lượng dựa trên cùng một snapshot.

## 5. Tái hiện lost update bằng CountDownLatch

Để kiểm thử race condition ổn định, không nên dựa vào `Thread.sleep` và hy vọng hai thread chạy đúng thời điểm. Dùng hai CountDownLatch:

- `bothRead` chỉ được mở khi cả hai luồng đã đọc và tính xong từ snapshot.
- `allowWrites` giữ cả hai luồng lại cho tới khi test xác nhận chúng đã cùng đọc dữ liệu cũ.

Như vậy, test điều khiển được interleaving gây lỗi.

### Integration test

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(InventoryTestConfiguration.class)
class LostUpdateIntegrationTest {

    @Autowired
    private StockItemRepository stockItems;

    @Autowired
    private KeyValueOperations operations;

    @Autowired
    private KeyValueAdapter adapter;

    @Autowired
    private SynchronizedInventoryService synchronizedInventory;

    @AfterEach
    void cleanUp() {
        stockItems.deleteAll();
    }

    @Test
    void contextUsesTheRealMapKeyValueAdapter() {
        assertTrue(adapter instanceof MapKeyValueAdapter);
    }

    @Test
    void twoConcurrentReservationsLoseOneUpdate() throws Exception {
        operations.insert(new StockItem("SKU-1", 100, 0));

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Void> reserveTen = () -> {
            StockItem snapshot = stockItems.findById("SKU-1")
                .orElseThrow();

            StockItem updated = new StockItem(
                snapshot.getId(),
                snapshot.getQuantity() - 10,
                snapshot.getVersion() + 1
            );

            // Báo cho test rằng luồng này đã đọc và tính từ snapshot cũ.
            bothRead.countDown();

            if (!allowWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Hết thời gian chờ cho phép ghi"
                );
            }

            operations.update(snapshot.getId(), updated);
            return null;
        };

        try {
            Future<Void> first = executor.submit(reserveTen);
            Future<Void> second = executor.submit(reserveTen);

            assertTrue(
                bothRead.await(5, TimeUnit.SECONDS),
                "Cả hai luồng phải đọc xong trước khi cho phép ghi"
            );

            // Cả hai đã giữ snapshot quantity=100 và cùng tính ra 90.
            allowWrites.countDown();

            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            StockItem result = stockItems.findById("SKU-1")
                .orElseThrow();

            assertEquals(90, result.getQuantity());
            assertEquals(1, result.getVersion());
            assertNotEquals(80, result.getQuantity());
        } finally {
            // Không để thread bị treo nếu assertion hoặc Future thất bại.
            allowWrites.countDown();
            executor.shutdownNow();
        }
    }

    @Test
    void synchronizedServicePreventsLostUpdateInOneJvm() throws Exception {
        operations.insert(new StockItem("SKU-1", 100, 0));

        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Void> reserveTen = () -> {
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Không nhận được tín hiệu bắt đầu");
            }
            synchronizedInventory.reserve("SKU-1", 10);
            return null;
        };

        try {
            Future<Void> first = executor.submit(reserveTen);
            Future<Void> second = executor.submit(reserveTen);
            start.countDown();

            first.get(5, TimeUnit.SECONDS);
            second.get(5, TimeUnit.SECONDS);

            StockItem result = stockItems.findById("SKU-1")
                .orElseThrow();

            assertEquals(80, result.getQuantity());
            assertEquals(2, result.getVersion());
        } finally {
            start.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

Kết quả mong đợi của test mô phỏng:

| Assertion | Giá trị |
|---|---:|
| Tồn kho ban đầu | 100 |
| Số lượng mỗi luồng giữ | 10 |
| Tồn kho đúng nếu tuần tự | 80 |
| Tồn kho thực tế sau lost update | 90 |
| Version cuối | 1 |

Version chỉ tăng từ snapshot 0 lên 1 ở cả hai luồng. Lần ghi sau thay thế entity trước bằng một object cũng mang version 1. Điều này cho thấy **chỉ lưu một trường version không tự phát hiện xung đột**.

Test điều khiển cả hai luồng đọc trước khi ghi nên không phụ thuộc scheduler có tình cờ tạo ra race hay không. Nó mô phỏng rõ hai lần update dựa trên cùng một trạng thái ban đầu.

## 6. Vì sao Map thread-safe vẫn có thể mất cập nhật?

Cần phân biệt hai khái niệm:

- **Thread-safe primitive:** thao tác đơn như đọc một key hoặc put một value không làm hỏng cấu trúc dữ liệu khi nhiều thread cùng gọi.
- **Atomic read-modify-write:** toàn bộ chuỗi đọc giá trị, tính toán và ghi giá trị mới được thực hiện như một đơn vị không thể bị xen ngang.

Một Map đồng thời có thể bảo vệ thao tác put riêng lẻ. Nhưng hai luồng vẫn có thể cùng đọc 100, cùng tính 90 rồi lần lượt put 90. Không có thao tác ghi nào thất bại, nhưng một lần giảm số lượng đã bị mất.

Trong bài này, `operations.update(id, entity)` ghi entity mới vào key tương ứng. KeyValueOperations không tự biến chuỗi `findById → tính toán → update` thành compare-and-set. Hành vi thread-safe của primitive cũng phụ thuộc adapter và storage backend cụ thể.

### Ba điều không nên nhầm

| Khái niệm | Bảo đảm |
|---|---|
| Thread-safe Map | Các thao tác Map riêng lẻ tuân theo bảo đảm đồng thời của implementation |
| Atomic update | Đọc, kiểm tra và ghi có điều kiện là một thao tác nguyên tử |
| Transaction | Một nhóm thao tác có ranh giới commit/rollback theo transaction manager và resource |

Không suy ra atomicity nghiệp vụ chỉ từ việc backend dùng ConcurrentHashMap hoặc từ việc service được gắn `@Transactional`.

## 7. Biện pháp 1: khóa trong một tiến trình

Với ứng dụng chạy một instance và tất cả đường ghi đều đi qua cùng một service bean, có thể dùng synchronized để tuần tự hóa thao tác giữ hàng:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SynchronizedInventoryService {

    private final KeyValueOperations operations;

    public SynchronizedInventoryService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public synchronized StockItem reserve(String id, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException(
                "Số lượng giữ phải lớn hơn 0"
            );
        }

        StockItem current = operations.findById(id, StockItem.class)
            .orElseThrow(() -> new StockItemNotFoundException(id));

        if (current.getQuantity() < amount) {
            throw new InsufficientStockException(id);
        }

        StockItem updated = new StockItem(
            current.getId(),
            current.getQuantity() - amount,
            current.getVersion() + 1
        );

        operations.update(id, updated);
        return updated;
    }
}
~~~

Khi hai thread gọi cùng một singleton service instance, chỉ một thread đi vào method tại một thời điểm. Request thứ hai đọc sau khi request đầu đã ghi, do đó hai lần giữ hàng tạo ra quantity 80.

Có thể kiểm thử service này bằng hai Future chạy đồng thời và xác nhận:

- quantity cuối bằng 80.
- version cuối bằng 2.
- Không có request nào ghi từ snapshot version 0 sau khi request kia đã hoàn tất.

### Giới hạn của synchronized

- Chỉ khóa trong cùng một JVM.
- Chỉ bảo vệ các lời gọi đi qua cùng object monitor.
- Không bảo vệ thao tác ghi trực tiếp qua repository/template khác.
- Không đồng bộ nhiều instance ứng dụng.
- Một synchronized method khóa toàn bộ instance, có thể làm giảm throughput nếu nhiều key độc lập.

Khóa trong bộ nhớ phù hợp cho bài thực hành hoặc ứng dụng đơn tiến trình với phạm vi kiểm soát rõ. Nó không phải giải pháp đồng bộ phân tán.

## 8. Biện pháp 2: compare-and-set theo version

Với hệ thống có nhiều writer hoặc nhiều instance, storage cần cung cấp thao tác ghi có điều kiện nguyên tử.

Ý tưởng:

1. Đọc entity có version hiện tại, ví dụ 4.
2. Tính entity mới với version 5.
3. Yêu cầu storage chỉ ghi nếu version hiện tại vẫn là 4.
4. Nếu một writer khác đã đổi version, thao tác thất bại.
5. Caller đọc lại và thử lại hoặc trả conflict.

Hợp đồng có thể được biểu diễn bằng một abstraction riêng:

~~~java
public interface VersionedStockStore {

    boolean replaceIfVersionMatches(
        String id,
        long expectedVersion,
        StockItem replacement
    );
}
~~~

Service dùng kết quả boolean để phát hiện xung đột:

Đoạn mã dưới đây minh họa luồng điều phối. `loadStock`, `versionedStore` và `ConcurrentStockUpdateException` là collaborator/kiểu riêng của ứng dụng cần được định nghĩa và inject; chúng không thuộc API chuẩn của Spring Data KeyValue.

~~~java
public StockItem reserveWithRetry(
        String id,
        int amount,
        int maxAttempts) {

    for (int attempt = 0; attempt < maxAttempts; attempt++) {
        StockItem current = loadStock(id);

        if (current.getQuantity() < amount) {
            throw new InsufficientStockException(id);
        }

        StockItem updated = new StockItem(
            id,
            current.getQuantity() - amount,
            current.getVersion() + 1
        );

        boolean changed = versionedStore.replaceIfVersionMatches(
            id,
            current.getVersion(),
            updated
        );

        if (changed) {
            return updated;
        }
    }

    throw new ConcurrentStockUpdateException(id);
}
~~~

Trong ví dụ này, `replaceIfVersionMatches` phải được storage thực hiện nguyên tử. Không triển khai nó bằng hai lệnh rời nhau kiểu:

~~~text
if (get(id).version == expectedVersion) {
    put(id, replacement);
}
~~~

Một writer khác vẫn có thể ghi giữa lệnh get và put. Khi đó kiểm tra version không còn bảo vệ được dữ liệu.

### Ví dụ primitive nguyên tử ở các storage

- Với ConcurrentMap do adapter sở hữu, có thể dùng `compute` trên đúng key để so sánh version và thay value trong cùng phép tính nguyên tử.
- Với relational database, dùng câu lệnh cập nhật có điều kiện như `UPDATE ... WHERE id = ? AND version = ?`; số hàng được cập nhật cho biết compare-and-set thành công hay không.
- Với Redis, dùng Lua script hoặc primitive transaction/conditional write phù hợp để kiểm tra version và ghi trong một thao tác nguyên tử.

Đây là khả năng riêng của backend. Interface KeyValueAdapter chuẩn không cung cấp một hợp đồng compare-and-set tổng quát cho mọi adapter.

### Vai trò của trường version và @Version

Trường version hữu ích để phát hiện snapshot cũ, nhưng **chỉ có trường version hoặc thêm annotation @Version không tự bảo đảm optimistic locking**. Adapter phải thực hiện so sánh và ghi một cách nguyên tử, đồng thời báo xung đột khi version không khớp.

MapKeyValueAdapter mặc định với thao tác update kiểu put không tự cung cấp compare-and-set theo version cho chuỗi read-modify-write ở trên. Nếu cần bảo vệ bằng optimistic locking, hãy dùng adapter/storage có hỗ trợ và kiểm thử chính xác hành vi xung đột.

## 9. So sánh các chiến lược

| Chiến lược | Phạm vi bảo vệ | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Không khóa | Không bảo vệ chuỗi read-modify-write | Đơn giản, throughput cao khi không tranh chấp | Có thể mất cập nhật |
| synchronized | Một object trong một JVM | Dễ hiểu, dễ áp dụng | Không bảo vệ nhiều instance hoặc writer ngoài service |
| Lock theo key trong JVM | Một key trong một tiến trình | Các key khác nhau vẫn có thể xử lý song song | Không phải distributed lock |
| Atomic compare-and-set | Theo khả năng atomic của backend | Phát hiện writer đã thay đổi version | Cần adapter/storage hỗ trợ primitive nguyên tử |
| Transaction/optimistic locking của database | Theo transaction manager và database | Phù hợp với dữ liệu bền vững và nhiều writer | Phải cấu hình đúng; có thể cần retry |

Chọn chiến lược dựa trên nơi chạy ứng dụng, số writer, yêu cầu nhất quán và khả năng thực tế của adapter. Không có một annotation hoặc loại Map nào tự giải quyết mọi tình huống đồng thời.

## 10. Bài tập mở rộng

Sau khi tái hiện được lost update, thực hiện các phần sau:

### Bài tập A — Xác nhận lỗi có thể lặp lại

- Giữ hai CountDownLatch để bảo đảm hai thread cùng đọc snapshot.
- Chạy hai lần giữ hàng, mỗi lần 10 đơn vị.
- Xác nhận cả hai thao tác update hoàn thành.
- Xác nhận kết quả là 90 thay vì 80.
- Xác nhận version cuối là 1 thay vì 2.

### Bài tập B — Sửa bằng khóa trong một tiến trình

- Gọi cùng thao tác qua SynchronizedInventoryService.
- Gửi hai lời gọi đồng thời.
- Xác nhận kết quả là 80 và version là 2.
- Gọi thêm nhiều key khác nhau để quan sát việc synchronized method tuần tự hóa toàn bộ service instance.

### Bài tập C — Thiết kế compare-and-set

- Định nghĩa VersionedStockStore.
- Xây dựng implementation dùng primitive atomic của storage.
- Khi version không khớp, không ghi đè entity mới hơn.
- Thử lại với snapshot mới hoặc trả ConcurrentStockUpdateException.
- Kiểm thử hai writer cùng expectedVersion: chỉ một writer được phép thành công.

### Bài tập D — Kiểm tra giới hạn nhiều instance

- Mô tả điều gì xảy ra nếu hai JVM dùng hai lock synchronized riêng.
- Chỉ ra vì sao mỗi JVM đều nghĩ rằng nó đang giữ lock độc quyền.
- Chọn một cơ chế atomic tại storage dùng chung hoặc distributed coordination phù hợp.
- Không dùng Map cục bộ để kết luận hệ thống nhiều instance đã được bảo vệ.

## 11. Tiêu chí nghiệm thu capstone

| Tiêu chí | Kết quả cần đạt |
|---|---|
| Spring Context | Repository proxy và MapKeyValueAdapter thật được tạo |
| Dữ liệu ban đầu | SKU-1 có quantity 100, version 0 |
| Tái hiện race | Hai thread cùng đọc snapshot trước khi ghi |
| Lost update | Hai lần giữ 10 cho kết quả 90, version 1 |
| Phân tích | Giải thích đúng lịch đọc-tính-ghi và lần cập nhật bị mất |
| Khóa cục bộ | Hai lần giữ qua cùng synchronized service cho kết quả 80, version 2 |
| CAS design | So sánh version và ghi phải nguyên tử tại backend |
| Kiểm thử | Có timeout, giải phóng latch trong finally và dọn dữ liệu |
| Phạm vi bảo đảm | Nêu rõ khóa JVM không bảo vệ nhiều instance |
| Giới hạn adapter | Không khẳng định MapKeyValueAdapter mặc định cung cấp optimistic CAS |

Bài capstone hoàn tất khi bạn có thể chạy test tái hiện lỗi, giải thích được vì sao test luôn điều khiển hai luồng đọc cùng snapshot, rồi chứng minh một chiến lược sửa lỗi bằng test độc lập.

## 12. Những lỗi thường gặp khi mô phỏng concurrency

**Dùng Thread.sleep để tạo race.** Kết quả phụ thuộc scheduler và có thể không tái hiện được. Dùng CountDownLatch, CyclicBarrier hoặc công cụ đồng bộ tương đương.

**Chỉ kiểm tra hai Future đều hoàn thành.** Hai thao tác thành công không chứng minh dữ liệu đúng. Hãy đọc trạng thái cuối và đối chiếu với kết quả tuần tự mong đợi.

**Chỉ thêm trường version.** Nếu không so sánh và ghi version nguyên tử, hai writer vẫn có thể ghi cùng version mới.

**Cho rằng ConcurrentHashMap giải quyết lost update.** Primitive Map an toàn không đồng nghĩa read-modify-write an toàn.

**Dùng synchronized rồi cho rằng cluster đã an toàn.** Monitor chỉ có ý nghĩa trong cùng JVM và cùng instance được chia sẻ.

**Kiểm tra version rồi put bằng hai lệnh riêng.** Đây vẫn là check-then-act và có race giữa hai bước.

**Dựa vào @Transactional với Map adapter.** MapKeyValueAdapter không tự cung cấp transaction rollback hoặc compare-and-set chỉ vì method có annotation.

**Quên giải phóng latch khi test thất bại.** Đặt release latch và shutdown executor trong finally để tránh thread treo.

**Dùng lại object mutable vừa đọc.** Hai luồng có thể chia sẻ reference. Tạo snapshot mới giúp mô phỏng rõ việc thay thế value và tránh side effect do mutate chung.

## 13. Tự kiểm tra

1. Lost update xảy ra khi nào?
2. Vì sao hai thao tác put riêng lẻ thành công vẫn có thể làm mất một cập nhật?
3. CountDownLatch giúp test tái hiện race condition ổn định ra sao?
4. Với quantity ban đầu 100, hai lần giữ 10, vì sao kết quả có thể là 90?
5. Trường version tăng từ 0 lên 1 ở cả hai luồng nói lên điều gì?
6. synchronized bảo vệ trong phạm vi nào?
7. Vì sao compare-and-set phải được thực thi nguyên tử tại storage?
8. @Version có tự bảo đảm optimistic locking cho mọi KeyValueAdapter không?
9. Vì sao một lock trong JVM không bảo vệ được hai application instance?
10. Khi nào nên trả conflict thay vì retry?

**Gợi ý trả lời:** lost update xảy ra khi nhiều writer cùng dựa trên snapshot cũ; atomic put không bao trọn read-calculate-write; latch chặn hai writer cho đến khi cả hai đọc xong; mỗi luồng đều tính 90 nên lần ghi cuối vẫn là 90; cả hai cùng tăng version từ 0 lên 1 cho thấy không phát hiện xung đột; synchronized bảo vệ cùng object monitor trong một JVM; compare-and-set phải kết hợp check và write; @Version chỉ có hiệu lực nếu persistence implementation hỗ trợ; mỗi JVM có monitor riêng; retry có giới hạn, còn conflict phù hợp khi không thể hoặc không nên thử lại.

## Kết luận

Lost update xuất hiện khi nhiều luồng cùng đọc một snapshot rồi ghi các giá trị mới được tính từ snapshot cũ. Với Spring Data KeyValue, `findById` và `update` là các thao tác riêng; MapKeyValueAdapter không tự biến chuỗi read-modify-write thành một cập nhật nguyên tử. Hãy tái hiện lỗi bằng CountDownLatch, xác nhận kết quả sai bằng assertion, rồi chọn khóa cục bộ cho một tiến trình hoặc compare-and-set nguyên tử tại backend khi cần bảo vệ nhiều writer. Trường version chỉ giúp ích khi storage thật sự kiểm tra và cập nhật nó theo một thao tác nguyên tử.

