# Khóa lạc quan và kiểm tra phiên bản khi tự bổ sung cơ chế hỗ trợ

Khi hai request cùng đọc và cập nhật một entity, request ghi sau có thể vô tình ghi đè thay đổi của request ghi trước. Khóa lạc quan giúp phát hiện tình huống này bằng một số phiên bản: mỗi lần cập nhật phải chứng minh rằng phiên bản đang lưu vẫn bằng phiên bản mà caller đã đọc.

Trong Spring Data KeyValue, cần phân biệt annotation `@Version` với một cơ chế optimistic locking hoàn chỉnh. Tài liệu KeyValue mô tả `@Version` trong chiến lược nhận diện entity mới; còn hợp đồng `KeyValueAdapter` cung cấp các thao tác như `get` và `put`, không có tham số expected-version hoặc thao tác compare-and-set chuẩn. Vì vậy, không nên mặc định chỉ thêm `@Version` là Map adapter tự kiểm tra xung đột. Nếu ứng dụng cần bảo vệ cập nhật đồng thời, phải xác minh adapter cụ thể hoặc tự bổ sung thao tác kiểm tra phiên bản có tính nguyên tử.

## 1. Vấn đề lost update

Giả sử một sản phẩm có giá 100.000 đồng và version bằng 4. Hai request cùng đọc dữ liệu đó:

1. Request A đọc giá 100.000, version 4.
2. Request B cũng đọc giá 100.000, version 4.
3. A đổi giá thành 110.000 và lưu.
4. B đổi tên sản phẩm rồi lưu bản sao cũ, trong đó giá vẫn là 100.000.

Nếu lần ghi của B không kiểm tra version, thay đổi giá của A có thể bị ghi đè. Đây là lỗi *lost update*.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Store

    A->>S: Đọc entity version 4
    S-->>A: Giá 100.000, version 4
    B->>S: Đọc entity version 4
    S-->>B: Giá 100.000, version 4
    A->>S: Ghi giá 110.000, expected 4
    S-->>A: Thành công, version 5
    B->>S: Ghi tên mới, expected 4
    S-->>B: Xung đột: version hiện tại là 5
~~~

Khóa lạc quan không giữ một khóa trong suốt thời gian người dùng chỉnh sửa. Nó kiểm tra xung đột tại thời điểm ghi, nhờ đó các thao tác đọc không phải chờ nhau. Cơ chế này phù hợp khi xung đột hiếm và thời gian xử lý giữa đọc với ghi có thể kéo dài.

## 2. Quy tắc kiểm tra version

Một bản ghi có thể lưu version số nguyên cùng dữ liệu. Khi tạo mới, version bắt đầu ở một giá trị quy ước, thường là 0. Khi cập nhật, caller gửi lại version đã đọc:

- Nếu version trong store bằng version caller gửi, cập nhật được chấp nhận và version tăng lên 1.
- Nếu version trong store khác version caller gửi, dữ liệu đã thay đổi sau lần đọc; từ chối cập nhật.
- Nếu bản ghi đã bị xóa, cập nhật theo một version cũ cũng phải bị từ chối.
- Khi xóa có yêu cầu bảo vệ optimistic locking, thao tác xóa cũng phải so sánh version trước khi loại bỏ bản ghi.

Quy tắc có thể biểu diễn bằng phép cập nhật có điều kiện:

~~~text
current = store.get(id)

if current does not exist:
    report conflict or not-found according to the use case
else if current.version != expectedVersion:
    reject with OptimisticLockingFailureException
else:
    store[id] = newValue with version = expectedVersion + 1
~~~

Điểm quyết định là bước kiểm tra và ghi phải nguyên tử. Nếu chỉ đọc version, so sánh trong Java rồi gọi `put` riêng, một request khác vẫn có thể ghi giữa hai thao tác đó. Đây vẫn là race condition.

## 3. Vai trò của @Version trong Spring Data

`@Version` thuộc Spring Data Commons và đánh dấu thuộc tính version trong entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Spring Data dùng thuộc tính `@Version` trong chiến lược nhận diện entity mới: với thuộc tính wrapper như `Long`, giá trị `null` cho biết entity mới; với kiểu số nguyên thủy, giá trị mặc định 0 được xem là mới. Khi không có thuộc tính version, Spring Data có thể quay về kiểm tra ID.

Điều đó không tự chứng minh rằng adapter đang dùng sẽ thực hiện compare-and-set khi cập nhật. Tài liệu Spring Data KeyValue mô tả `@Version` trong phần entity state detection, trong khi `KeyValueAdapter` công bố thao tác `put(id, item, keyspace)` và `get(id, keyspace)` mà không có expected-version riêng. Vì vậy, cần kiểm tra implementation thực tế trước khi dựa vào optimistic locking.

Với Map-backed store, `MapKeyValueAdapter` mặc định dùng `ConcurrentHashMap`. Cấu trúc này hỗ trợ các thao tác Map đồng thời, nhưng một chuỗi gồm đọc, so sánh version và ghi mới không tự trở thành một thao tác nguyên tử. Annotation `@Version` và một Map thread-safe riêng lẻ chưa đủ để ngăn lost update.

## 4. Thiết kế store có compare-and-set nguyên tử

Khi tự bổ sung optimistic locking, store cần cung cấp thao tác cập nhật có điều kiện. Một cách triển khai cho Map trong một JVM là dùng `ConcurrentHashMap.compute(key, ...)`, vì phép tính cho cùng một khóa được thực hiện nguyên tử.

Ví dụ dưới đây minh họa lõi lưu trữ cho Product. Store giữ một snapshot bất biến gồm version và dữ liệu, tách khỏi object mà caller đang chỉnh sửa:

~~~java
import java.math.BigDecimal;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.dao.OptimisticLockingFailureException;

record ProductSnapshot(String name, BigDecimal price) {
}

record StoredProduct(long version, ProductSnapshot data) {
}

public class VersionedProductStore {

    private final ConcurrentHashMap<String, StoredProduct> records =
        new ConcurrentHashMap<>();

    public Product insert(Product product) {
        StoredProduct initial = new StoredProduct(
            0L,
            snapshot(product)
        );

        StoredProduct previous =
            records.putIfAbsent(product.getId(), initial);

        if (previous != null) {
            throw new IllegalStateException(
                "Sản phẩm đã tồn tại: " + product.getId()
            );
        }

        product.setVersion(initial.version());
        return product;
    }

    public Product update(Product product) {
        Long expectedVersion = product.getVersion();

        if (expectedVersion == null) {
            throw new IllegalArgumentException(
                "Entity cập nhật phải có version"
            );
        }

        AtomicReference<StoredProduct> saved = new AtomicReference<>();

        records.compute(product.getId(), (id, current) -> {
            if (current == null) {
                throw new OptimisticLockingFailureException(
                    "Không còn sản phẩm để cập nhật: " + id
                );
            }

            if (current.version() != expectedVersion) {
                throw new OptimisticLockingFailureException(
                    "Version đã thay đổi cho sản phẩm " + id
                );
            }

            StoredProduct next = new StoredProduct(
                current.version() + 1,
                snapshot(product)
            );

            saved.set(next);
            return next;
        });

        product.setVersion(saved.get().version());
        return product;
    }

    public Optional<Product> findById(String id) {
        StoredProduct stored = records.get(id);

        if (stored == null) {
            return Optional.empty();
        }

        Product copy = new Product(
            id,
            stored.data().name(),
            stored.data().price()
        );
        copy.setVersion(stored.version());

        return Optional.of(copy);
    }

    private ProductSnapshot snapshot(Product product) {
        return new ProductSnapshot(
            product.getName(),
            product.getPrice()
        );
    }
}
~~~

Trong ví dụ:

- `insert` dùng `putIfAbsent` để không ghi đè bản ghi đã tồn tại.
- `update` lấy version caller đã đọc, sau đó kiểm tra và thay snapshot trong cùng một lần `compute`.
- Nếu bản ghi không còn hoặc version không khớp, store ném `OptimisticLockingFailureException`.
- Khi cập nhật thành công, store tăng version và trả version mới cho entity.
- `findById` tạo object mới từ snapshot để caller không sửa trực tiếp object đang lưu.

Đây là phần lõi minh họa thuật toán, chưa phải một implementation hoàn chỉnh của `KeyValueAdapter`. Khi tích hợp vào Spring Data KeyValue, custom adapter cần lấy expected version từ metadata `@Version`, chuyển thao tác ghi của đúng entity qua compare-and-set và bảo đảm mọi đường cập nhật đều đi qua logic đó. Không để một đường `put` thông thường bỏ qua kiểm tra version.

## 5. Vì sao cần snapshot hoặc copy khi đọc?

Map adapter lưu object Java trong Map. Nếu `findById` trả về chính reference đang nằm trong Map, caller sửa thuộc tính của object có thể làm thay đổi dữ liệu trong store trước khi gọi `save`.

Khi đó, một kiểm tra version tự viết có thể mất ý nghĩa:

1. Store đang giữ object P với version 4.
2. Caller nhận cùng reference P.
3. Caller sửa P và tăng version thành 5.
4. Object trong Map cũng đã mang version 5 vì đó là cùng reference.
5. Lần ghi sau không còn nhìn thấy snapshot version 4 để so sánh.

Có hai hướng xử lý:

- **Copy khi đọc và ghi:** store giữ snapshot hoặc bản sao; caller thao tác trên object tách biệt.
- **Dùng entity bất biến:** mỗi thay đổi tạo một object mới; store chỉ thay reference sau khi compare-and-set thành công.

Không dựa vào `ConcurrentHashMap` để giải quyết vấn đề aliasing của mutable object. Thread-safe của cấu trúc Map không tự bảo vệ trạng thái bên trong object được lưu.

## 6. Phân biệt cập nhật lạc quan với kiểm tra trước khi ghi

Đoạn code sau chưa đủ để bảo vệ cập nhật:

~~~java
Product current = repository.findById(id).orElseThrow();

if (current.getVersion().equals(command.version())) {
    repository.save(command.toProduct());
}
~~~

Giữa bước so sánh và `save`, một request khác có thể ghi version mới. Cả hai request đều có thể vượt qua điều kiện trước khi một request ghi đè request còn lại.

Đây là lỗi *check-then-act*. Để tránh lỗi, store phải kết hợp kiểm tra version với cập nhật trong một thao tác nguyên tử như `compute`, `replace(key, oldValue, newValue)`, câu lệnh update có điều kiện hoặc transaction compare-and-set của backend.

Nếu chỉ đặt một `synchronized` quanh service, cơ chế đó chỉ điều phối các thread đi qua cùng monitor trong cùng JVM. Nó không bảo vệ khi có nhiều service instance hoặc một đường ghi khác bỏ qua monitor.

## 7. Nhiều instance cần cơ chế nguyên tử ở backend

`ConcurrentHashMap.compute` chỉ bảo đảm nguyên tử trong một tiến trình. Nếu ứng dụng chạy nhiều instance, mỗi instance có Map riêng và không nhìn thấy version của instance còn lại.

Với custom adapter kết nối kho bên ngoài, thao tác cập nhật phải dùng cơ chế nguyên tử do backend cung cấp, chẳng hạn:

- Update có điều kiện kiểu `WHERE id = ? AND version = ?`, đồng thời tăng version và kiểm tra số bản ghi bị tác động.
- Lệnh compare-and-set hoặc script nguyên tử của key-value server.
- Transaction có điều kiện nếu backend hỗ trợ và adapter thực sự sử dụng transaction đó.

Nếu backend báo không có bản ghi nào được cập nhật, custom adapter cần phân biệt bản ghi không còn tồn tại với version không khớp theo hợp đồng của ứng dụng. Trường hợp version cũ thường được biểu diễn bằng `OptimisticLockingFailureException`, thuộc nhóm `ConcurrencyFailureException` trong Spring DAO.

## 8. Xử lý xung đột ở tầng dịch vụ

Khi version không khớp, không nên tự động lưu lại cùng object cũ. Caller cần đọc dữ liệu mới nhất rồi quyết định cách xử lý:

- Thông báo xung đột và yêu cầu người dùng tải lại.
- So sánh các trường đã thay đổi và hợp nhất nếu quy tắc nghiệp vụ cho phép.
- Thử lại có giới hạn sau khi tải lại và áp dụng lại ý định cập nhật trên version mới.
- Ghi log thông tin định danh, version mong đợi và kết quả xung đột; tránh ghi toàn bộ dữ liệu nhạy cảm.

Ví dụ xử lý ở service:

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;

@Service
public class ProductCommandService {

    private final VersionedProductStore store;

    public ProductCommandService(VersionedProductStore store) {
        this.store = store;
    }

    public Product rename(String id, String newName, long expectedVersion) {
        Product product = store.findById(id).orElseThrow();

        if (!product.getVersion().equals(expectedVersion)) {
            throw new OptimisticLockingFailureException(
                "Sản phẩm đã được cập nhật bởi request khác"
            );
        }

        // Tạo bản cập nhật từ snapshot vừa đọc.
        Product changed = new Product(
            product.getId(),
            newName,
            product.getPrice()
        );
        changed.setVersion(expectedVersion);

        return store.update(changed);
    }
}
~~~

Kiểm tra version trong service giúp trả phản hồi sớm, nhưng compare-and-set trong store vẫn là bước quyết định vì dữ liệu có thể thay đổi sau lần đọc. Nếu xung đột được chuyển thành HTTP response, ứng dụng thường dùng HTTP 409 Conflict và trả mã lỗi ổn định để client biết cần tải lại dữ liệu.

Không retry vô hạn. Nếu xung đột liên tục, retry có thể làm tăng tải và che giấu một vấn đề thiết kế. Hãy đặt giới hạn, khoảng chờ phù hợp và chỉ tự động thử lại khi thao tác có thể được áp dụng an toàn trên phiên bản mới.

## 9. Kiểm thử hai cập nhật cạnh tranh

Một test quan trọng là mô phỏng hai caller cùng đọc một version, sau đó lần lượt ghi:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.dao.OptimisticLockingFailureException;

class VersionedProductStoreTest {

    @Test
    void rejectsUpdateFromStaleVersion() {
        VersionedProductStore store = new VersionedProductStore();
        store.insert(new Product(
            "p-1",
            "Bàn phím",
            new java.math.BigDecimal("1000000")
        ));

        Product requestA = store.findById("p-1").orElseThrow();
        Product requestB = store.findById("p-1").orElseThrow();

        requestA.setName("Bàn phím A");
        store.update(requestA);

        requestB.setName("Bàn phím B");

        assertThatThrownBy(() -> store.update(requestB))
            .isInstanceOf(OptimisticLockingFailureException.class);

        Product latest = store.findById("p-1").orElseThrow();
        assertThat(latest.getName()).isEqualTo("Bàn phím A");
        assertThat(latest.getVersion()).isEqualTo(1L);
    }
}
~~~

Test xác nhận request A cập nhật version 0 thành 1; request B vẫn giữ version 0 nên bị từ chối. Dữ liệu đã lưu vẫn là thay đổi của A.

Ngoài test tuần tự mô phỏng stale version, nên có kiểm thử đồng thời thực sự với nhiều thread cùng cập nhật một ID. Kết quả cần bảo đảm chỉ một cập nhật dùng cùng expected version thành công. Khi test custom adapter, cũng cần xác nhận các đường `repository.save`, `KeyValueTemplate.update` và xóa có version đều đi qua cơ chế kiểm tra mà adapter cung cấp.

## 10. Giới hạn và checklist triển khai

- [ ] Xác định adapter hiện tại có hỗ trợ optimistic locking thực sự hay chỉ ánh xạ thuộc tính `@Version`.
- [ ] Không coi `@Version` một mình là bằng chứng đã có compare-and-set.
- [ ] Giữ expected version mà caller đã đọc và tăng version sau mỗi lần cập nhật thành công.
- [ ] Kết hợp kiểm tra version và ghi mới trong một thao tác nguyên tử.
- [ ] Dùng snapshot/copy hoặc entity bất biến để tránh caller sửa trực tiếp object trong Map.
- [ ] Đảm bảo mọi đường ghi và xóa cần bảo vệ đều kiểm tra version.
- [ ] Với nhiều instance, dùng thao tác nguyên tử của backend dùng chung.
- [ ] Ném `OptimisticLockingFailureException` khi phát hiện version cũ.
- [ ] Xử lý xung đột ở service; không retry vô hạn hoặc ghi lại object cũ.
- [ ] Kiểm thử stale version, hai cập nhật cạnh tranh và các đường ghi khác nhau.

Khóa lạc quan chỉ đáng tin khi phép so sánh version và cập nhật dữ liệu được thực hiện nguyên tử trên nơi lưu trữ có thẩm quyền. Trong Spring Data KeyValue, hãy kiểm tra khả năng của adapter trước; nếu cần tự bổ sung, hãy đưa compare-and-set vào custom adapter/store và giữ bản sao dữ liệu tách khỏi object caller.

## Tài liệu tham khảo

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data @Version API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/annotation/Version.html)
- [OptimisticLockingFailureException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html)

