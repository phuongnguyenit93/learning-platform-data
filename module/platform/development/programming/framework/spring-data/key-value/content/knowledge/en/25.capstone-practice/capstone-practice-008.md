# Triển khai adapter tối thiểu và kiểm tra hợp đồng lưu trữ

Một adapter Spring Data KeyValue là lớp nối giữa abstraction `KeyValueTemplate`/repository và cấu trúc lưu trữ thực tế. Adapter nhận keyspace, ID và value rồi chuyển chúng thành thao tác của backend. Để triển khai adapter tối thiểu, cần bảo đảm hợp đồng đọc, ghi, xóa, duyệt entry, đếm dữ liệu và giải phóng tài nguyên; sau đó kiểm tra các thao tác này trực tiếp và thông qua `KeyValueTemplate`.

Bài thực hành xây dựng `MemoryKeyValueAdapter` trên `ConcurrentHashMap` để làm rõ contract. Cách cài đặt này dùng cho học tập và kiểm thử trong một JVM. Khi nối Redis, database hoặc kho lưu trữ riêng, giữ cùng contract nhưng thay phần thao tác Map bằng client/backend tương ứng, đồng thời bổ sung semantics về serialization, lỗi, query, concurrency và lifecycle.

## 1. Vị trí của adapter trong kiến trúc

Spring Data KeyValue cung cấp abstraction cho cấu trúc dữ liệu dạng key-value. `KeyValueTemplate` làm việc với `KeyValueAdapter`, còn adapter che giấu chi tiết của kho lưu trữ. Dữ liệu được phân vùng theo keyspace; mỗi entity được xác định bằng ID bên trong keyspace đó.

```mermaid
flowchart TB
    APP[Service / Application] --> TEMPLATE[KeyValueTemplate]
    REPO[Repository] --> TEMPLATE
    TEMPLATE --> ADAPTER[KeyValueAdapter]
    ADAPTER --> STORE[Native Store / Client]
    STORE --> DATA[(Keyspace + ID + Value)]
```

Một thao tác như `template.insert(session)` đi qua mapping context để xác định ID và keyspace, sau đó gọi adapter để ghi value. Khi đọc, template lấy ID/keyspace từ metadata và yêu cầu adapter trả value. Adapter không nên tự quyết định quy tắc nghiệp vụ như session hết hạn hay khách hàng có quyền truy cập hay không; các quy tắc đó thuộc service/domain.

## 2. Đọc hợp đồng `KeyValueAdapter`

`KeyValueAdapter` nằm trong package `org.springframework.data.keyvalue.core` và kế thừa `DisposableBean`. Hợp đồng này mô tả những thao tác storage cơ bản:

| Phương thức | Ý nghĩa | Kết quả quan trọng |
| --- | --- | --- |
| `put(id, item, keyspace)` | Thêm hoặc thay value tại ID trong keyspace | Trả về value trước đó nếu đã tồn tại; nếu chưa có thì trả `null`. |
| `get(id, keyspace)` | Đọc value theo ID | Trả `null` nếu không có entry. |
| `contains(id, keyspace)` | Kiểm tra ID có tồn tại trong keyspace | Trả `true` hoặc `false`. |
| `delete(id, keyspace)` | Xóa một entry | Trả value đã xóa hoặc `null` nếu không tìm thấy. |
| `getAllOf(keyspace)` | Lấy tất cả value của keyspace | Trả iterable rỗng nếu keyspace chưa có dữ liệu. |
| `entries(keyspace)` | Duyệt ID/value trong keyspace | Trả `CloseableIterator<Map.Entry<Object,Object>>`. |
| `count(keyspace)` | Đếm entry trong keyspace | Trả số lượng dạng `long`. |
| `deleteAllOf(keyspace)` | Xóa tất cả entry trong một keyspace | Không xóa keyspace khác. |
| `clear()` | Xóa toàn bộ dữ liệu adapter quản lý | Phạm vi là tất cả keyspace của adapter. |
| `destroy()` | Kết thúc lifecycle adapter | Được kế thừa từ `DisposableBean`; dùng để giải phóng tài nguyên. |

Các tham số `id` và `keyspace` phải khác `null`. `put` trả value cũ; `get` và `delete` trả `null` nếu không tìm thấy. `entries` phải cung cấp iterator có thể đóng vì adapter backend có thể giữ cursor, connection hoặc tài nguyên trong lúc duyệt.

## 3. Vì sao nên kế thừa `AbstractKeyValueAdapter`?

`AbstractKeyValueAdapter` là lớp nền triển khai một phần contract và giữ `QueryEngine` để thực hiện query/count có criteria. Lớp này đã cung cấp các overload có kiểu như `get(id, keyspace, type)`, `delete(id, keyspace, type)`, `find(query, keyspace, type)` và `count(query, keyspace)`.

Constructor mặc định sử dụng query engine mặc định của lớp nền. Khi không truyền engine, Javadoc mô tả engine được mặc định thành `SpelQueryEngine`. Vì vậy adapter con chỉ cần tập trung vào thao tác storage nền tảng, còn phần lọc/sort theo `KeyValueQuery` được lớp nền chuyển cho query engine.

Các thao tác storage mà adapter con cần triển khai gồm:

- `put`, `get`, `delete` và `contains` theo ID/keyspace.
- `getAllOf` và `entries` để đọc dữ liệu trong một keyspace.
- `count(keyspace)` và `deleteAllOf(keyspace)`.
- `clear()` và `destroy()` cho toàn adapter/lifecycle.

Nếu backend có API query native, có thể truyền một `QueryEngine` phù hợp vào constructor của `AbstractKeyValueAdapter`. Khi đó query engine phải hiểu đúng criteria do repository query creator hoặc `KeyValueQuery` tạo ra. Đừng ghép một `QueryCreator` tạo kiểu criteria với `QueryEngine` chỉ hiểu một kiểu khác.

## 4. Thiết kế store cho adapter tối thiểu

Ta cần một Map ngoài để tìm keyspace và một Map trong để tìm entry theo ID:

```java
ConcurrentMap<String, ConcurrentMap<Object, Object>> keyspaces;
```

Mỗi keyspace có một Map riêng:

```text
keyspaces
├── "sessions" -> { "s-101" -> Session, "s-102" -> Session }
└── "carts"    -> { "c-201" -> Cart }
```

Ví dụ dùng `ConcurrentHashMap` ở cả hai cấp để các thao tác Map cơ bản có thể được nhiều thread gọi đồng thời trong cùng JVM. Điều đó không biến chuỗi đọc-sửa-ghi thành transaction và không cung cấp chia sẻ dữ liệu giữa nhiều JVM.

## 5. Cài đặt `MemoryKeyValueAdapter`

Đoạn mã sau triển khai contract storage bằng Map. `getAllOf` và `entries` tạo snapshot trong bộ nhớ để iterator không phụ thuộc vào vòng đời của một cursor ngoài. Với backend lớn, không nên sao chép toàn bộ dữ liệu; hãy trả iterator streaming và giải phóng cursor trong `close()`.

```java
import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.data.keyvalue.core.AbstractKeyValueAdapter;
import org.springframework.data.util.CloseableIterator;

public final class MemoryKeyValueAdapter extends AbstractKeyValueAdapter {

    private final ConcurrentMap<String, ConcurrentMap<Object, Object>> keyspaces =
            new ConcurrentHashMap<>();

    private ConcurrentMap<Object, Object> keyspace(String name) {
        Objects.requireNonNull(name, "keyspace must not be null");
        return keyspaces.computeIfAbsent(name, ignored -> new ConcurrentHashMap<>());
    }

    @Override
    public Object put(Object id, Object item, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(item, "item must not be null");
        return keyspace(keyspace).put(id, item);
    }

    @Override
    public Object get(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? null : values.get(id);
    }

    @Override
    public Object delete(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? null : values.remove(id);
    }

    @Override
    public boolean contains(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values != null && values.containsKey(id);
    }

    @Override
    public Iterable<Object> getAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? List.of() : new ArrayList<>(values.values());
    }

    @Override
    public CloseableIterator<Map.Entry<Object, Object>> entries(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        List<Map.Entry<Object, Object>> snapshot = new ArrayList<>();

        if (values != null) {
            values.forEach((id, value) -> snapshot.add(
                    new AbstractMap.SimpleImmutableEntry<>(id, value)));
        }

        Iterator<Map.Entry<Object, Object>> delegate = snapshot.iterator();

        return new CloseableIterator<>() {

            @Override
            public boolean hasNext() {
                return delegate.hasNext();
            }

            @Override
            public Map.Entry<Object, Object> next() {
                return delegate.next();
            }

            @Override
            public void close() {
                // Snapshot trong heap không giữ connection hoặc cursor ngoài.
            }
        };
    }

    @Override
    public long count(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? 0L : values.size();
    }

    @Override
    public void deleteAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        if (values != null) {
            values.clear();
        }
    }

    @Override
    public void clear() {
        keyspaces.values().forEach(Map::clear);
        keyspaces.clear();
    }

    @Override
    public void destroy() {
        clear();
    }
}
```

Adapter này chọn chính sách không nhận `null` làm value vì `ConcurrentHashMap` không cho phép null. Đây là giới hạn của implementation cụ thể; khi viết adapter cho backend khác, cần quy định rõ null có nghĩa là xóa, giá trị rỗng hay lỗi đầu vào và ánh xạ nhất quán.

## 6. Hiểu các quyết định trong implementation

**Tạo keyspace theo nhu cầu.** `computeIfAbsent` tạo Map cho keyspace khi có thao tác ghi đầu tiên. Việc này tránh phải tạo trước tất cả keyspace và bảo đảm các thread cùng yêu cầu một keyspace nhận cùng Map được lưu trong store.

**`put` trả value cũ.** Contract yêu cầu trả object trước đó được liên kết với ID. Không trả object vừa ghi vì caller có thể cần biết có ghi đè dữ liệu hiện tại hay không.

**`get` và `delete` trả null khi thiếu.** Caller có thể phân biệt không tìm thấy với value hợp lệ. Implementation từ chối null value để tránh nhầm lẫn giữa missing và value null.

**`getAllOf` trả snapshot.** Snapshot tách vòng lặp của caller khỏi Map nội bộ và không cho caller sửa trực tiếp backing store qua collection trả về. Đổi lại, chi phí bộ nhớ tăng theo số entry trong keyspace.

**`entries` trả `CloseableIterator`.** Snapshot iterator không cần giải phóng tài nguyên ngoài nên `close()` là no-op. Adapter kết nối database hoặc server nên giữ cursor/statement trong iterator và đóng chúng trong `close()`, kể cả khi caller dừng duyệt sớm.

**`deleteAllOf` chỉ tác động một keyspace.** Phương thức không được xóa các vùng dữ liệu khác. `clear()` mới có phạm vi toàn store của adapter.

**`destroy` giải phóng tài nguyên do adapter sở hữu.** Ví dụ in-memory gọi `clear()` để giải phóng Map riêng. Adapter dùng client/connection pool bên ngoài nên đóng tài nguyên mà nó sở hữu; nếu client được chia sẻ và quản lý bởi bean khác, không tự đóng tài nguyên mượn.

Snapshot của `getAllOf`/`entries` là snapshot nông: danh sách và `Map.Entry` không thay đổi theo Map sau khi tạo, nhưng object value vẫn là cùng reference. Implementation cũng chỉ có tính atomic ở thao tác Map theo key mà `ConcurrentHashMap` cung cấp. `deleteAllOf` và `clear` không tạo transaction hay rào chắn nguyên tử với mọi thao tác ghi đang chạy; nếu nhiều thread ghi/xóa cùng lúc, kết quả phụ thuộc thứ tự các thao tác thực tế.

## 7. Nối adapter vào `KeyValueTemplate`

`KeyValueTemplate` nhận một `KeyValueAdapter` trong constructor. Khi template được khai báo là Spring bean, container cũng có thể inject `ApplicationEventPublisher` thông qua callback `ApplicationEventPublisherAware`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
public class CustomKeyValueConfiguration {

    @Bean
    KeyValueAdapter memoryKeyValueAdapter() {
        return new MemoryKeyValueAdapter();
    }

    @Bean
    KeyValueOperations customKeyValueTemplate(KeyValueAdapter memoryKeyValueAdapter) {
        return new KeyValueTemplate(memoryKeyValueAdapter);
    }
}
```

Service có thể inject `KeyValueOperations` và thao tác qua template:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String status;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(String status, Instant expiresAt) {
        this.status = status;
        this.expiresAt = expiresAt;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getExpiresAt() { return expiresAt; }
    public void setExpiresAt(Instant expiresAt) { this.expiresAt = expiresAt; }
}
```

```java
import java.time.Instant;
import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SessionStore {

    private final KeyValueOperations keyValues;

    public SessionStore(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Session create(Instant expiresAt) {
        return keyValues.insert(new Session("ACTIVE", expiresAt));
    }

    public Optional<Session> find(String id) {
        return keyValues.findById(id, Session.class);
    }

    public void update(Session session) {
        keyValues.update(session);
    }

    public void delete(String id) {
        keyValues.delete(id, Session.class);
    }
}
```

`insert` có thể cấp ID nếu entity chưa có ID và template có generator phù hợp. `findById` trả `Optional`; `update` ghi entity đã có định danh; `delete(id, type)` xóa theo ID và metadata của entity. Adapter chỉ nhận keyspace/ID/value đã được template phân giải.

## 8. Query và vai trò của `QueryEngine`

`AbstractKeyValueAdapter` thực hiện query/count có criteria thông qua `QueryEngine`. Với constructor mặc định, query engine mặc định của lớp nền là SpEL. Ví dụ sau có thể chạy trên entity `Session` vì class cung cấp getter/setter cho property `status`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'");

Iterable<Session> activeSessions = keyValues.find(query, Session.class);
long activeCount = keyValues.count(query, Session.class);
```

Với Map hoặc adapter nhỏ có thể duyệt toàn bộ value để đánh giá SpEL. Với backend lớn, cách này có thể kéo tất cả dữ liệu về ứng dụng và gây tốn mạng/bộ nhớ. Adapter sản xuất nên cân nhắc `QueryEngine` tùy chỉnh để chuyển criteria thành native query, tận dụng index và pagination của backend.

Khi cấu hình repository, cần bảo đảm query creator sinh ra criteria mà query engine hiểu được. Ví dụ `@EnableMapRepositories` là cấu hình chuyên cho Map repositories và có query creator mặc định riêng; không nên gắn annotation đó vào adapter tùy chỉnh rồi mặc định rằng mọi query engine đều tương thích. Hãy cấu hình repository infrastructure và query creator theo backend cụ thể.

## 9. Kiểm tra hợp đồng storage trực tiếp

Contract test nên xác nhận từng phương thức ở mức adapter, độc lập với `KeyValueTemplate`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.util.CloseableIterator;

class MemoryKeyValueAdapterTest {

    private final MemoryKeyValueAdapter adapter = new MemoryKeyValueAdapter();

    @AfterEach
    void cleanUp() throws Exception {
        adapter.destroy();
    }

    @Test
    void putGetContainsCountAndDeleteFollowTheContract() {
        assertThat(adapter.put("s-1", "ACTIVE", "sessions")).isNull();
        assertThat(adapter.get("s-1", "sessions")).isEqualTo("ACTIVE");
        assertThat(adapter.contains("s-1", "sessions")).isTrue();
        assertThat(adapter.count("sessions")).isEqualTo(1L);

        assertThat(adapter.put("s-1", "CLOSED", "sessions"))
                .isEqualTo("ACTIVE");
        assertThat(adapter.get("s-1", "sessions")).isEqualTo("CLOSED");

        assertThat(adapter.delete("s-1", "sessions")).isEqualTo("CLOSED");
        assertThat(adapter.get("s-1", "sessions")).isNull();
        assertThat(adapter.delete("missing", "sessions")).isNull();
        assertThat(adapter.count("sessions")).isZero();
    }

    @Test
    void deleteAllOfOnlyRemovesTheRequestedKeyspace() {
        adapter.put("s-1", "ACTIVE", "sessions");
        adapter.put("c-1", "OPEN", "carts");

        adapter.deleteAllOf("sessions");

        assertThat(adapter.count("sessions")).isZero();
        assertThat(adapter.get("c-1", "carts")).isEqualTo("OPEN");
    }

    @Test
    void entriesCanBeConsumedAndClosed() throws Exception {
        adapter.put("s-1", "ACTIVE", "sessions");

        try (CloseableIterator<Map.Entry<Object, Object>> entries =
                     adapter.entries("sessions")) {

            assertThat(entries.hasNext()).isTrue();
            assertThat(entries.next().getKey()).isEqualTo("s-1");
            assertThat(entries.hasNext()).isFalse();
        }
    }

    @Test
    void clearRemovesEveryKeyspace() {
        adapter.put("s-1", "ACTIVE", "sessions");
        adapter.put("c-1", "OPEN", "carts");

        adapter.clear();

        assertThat(adapter.count("sessions")).isZero();
        assertThat(adapter.count("carts")).isZero();
    }
}
```

Những test trên kiểm tra contract tuần tự. Nếu adapter hứa hỗ trợ nhiều thread, bổ sung test cạnh tranh trên cùng key và nhiều key; nếu adapter kết nối backend từ xa, bổ sung test cho lỗi kết nối, timeout, serialization và retry. Test concurrency không nên khẳng định transaction hoặc atomicity nếu backend không cung cấp những semantics đó.

## 10. Kiểm tra contract thông qua `KeyValueTemplate`

Test tích hợp xác nhận template có thể dùng adapter để insert, đọc, query và xóa entity:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

class MemoryKeyValueTemplateTest {

    @Test
    void templateUsesTheCustomAdapterForEntityOperations() {
        MemoryKeyValueAdapter adapter = new MemoryKeyValueAdapter();
        KeyValueTemplate template = new KeyValueTemplate(adapter);

        try {
            Session inserted = template.insert(
                    new Session("ACTIVE", Instant.parse("2026-12-01T00:00:00Z")));

            assertThat(inserted.getId()).isNotBlank();
            assertThat(template.findById(inserted.getId(), Session.class))
                    .contains(inserted);

            KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'");
            assertThat(template.find(query, Session.class)).hasSize(1);
            assertThat(template.count(query, Session.class)).isEqualTo(1L);

            assertThat(template.delete(inserted.getId(), Session.class))
                    .isNotNull();
            assertThat(template.findById(inserted.getId(), Session.class))
                    .isEmpty();
        } finally {
            adapter.destroy();
        }
    }
}
```

Test này dùng SpEL query engine mặc định của `AbstractKeyValueAdapter`. Nếu đổi sang query engine native, cần thay criteria/test theo contract của engine mới. Khi adapter được quản lý bởi Spring container, để container thực hiện lifecycle callback; test tự tạo adapter thì tự cleanup trong `finally` hoặc `@AfterEach`.

## 11. Bảng kiểm contract trước khi dùng adapter

| Nhóm kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| Định danh | ID có bắt buộc khác null? Kiểu ID nào được backend hỗ trợ? ID có phân biệt theo keyspace không? |
| Keyspace | Keyspace có được phân vùng độc lập? Xóa một keyspace có giữ nguyên keyspace khác không? |
| Ghi | `put` trả value cũ đúng không? Ghi đè là hành vi hợp lệ hay phải báo trùng? |
| Đọc | Không tìm thấy trả null hay Optional ở đúng abstraction? Có phân biệt missing với value null không? |
| Xóa | `delete` trả value đã xóa? Xóa ID không tồn tại có an toàn không? |
| Duyệt | `getAllOf` và `entries` có xử lý keyspace rỗng? Iterator có được đóng khi duyệt dở? |
| Đếm | `count(keyspace)` và `count(query,keyspace)` có nhất quán với semantics query không? |
| Query | Query engine có hỗ trợ criteria mà repository tạo? Có đẩy lọc/sort xuống backend không? |
| Concurrency | Các thao tác theo key có atomic không? Nhiều bước có transaction không? |
| Lifecycle | `destroy()` đóng đúng tài nguyên do adapter sở hữu? Có vô tình xóa dữ liệu dùng chung không? |
| Lỗi | Exception backend được chuyển thành `DataAccessException` phù hợp và giữ cause không? |
| Độ bền | Dữ liệu có tồn tại sau restart? Có backup/restore và replication không? |

## 12. Những lỗi thường gặp khi tự viết adapter

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Query template luôn rỗng dù `get` đọc được | `getAllOf` trả sai keyspace hoặc query engine không nhận được value | Kiểm tra keyspace mapping, `getAllOf` và kiểu criteria. |
| `put` không trả value cũ | Implementation trả item vừa ghi thay vì kết quả `Map.put`/upsert trước đó | Trả đúng previous value theo contract backend. |
| `entries` làm rò connection | Iterator giữ cursor nhưng `close()` không đóng tài nguyên | Đóng cursor/statement trong `CloseableIterator.close()`. |
| `deleteAllOf` xóa nhầm dữ liệu | Implementation dùng clear toàn store | Xóa đúng một keyspace theo tham số. |
| `count(query)` khác kết quả `find(query)` | Query engine và cách đếm không dùng cùng criteria/semantics | Dùng chung query engine hoặc triển khai count native tương đương. |
| Repository khởi động nhưng query lỗi | Query creator và query engine không tương thích | Cấu hình đúng cặp query creator/engine cho store. |
| Adapter chạy được trong một thread nhưng lỗi khi có nhiều request | Map/store không thread-safe hoặc chuỗi read-modify-write không atomic | Xác định phạm vi concurrency và dùng primitive backend phù hợp. |
| Dữ liệu mất khi đóng context | `destroy()` xóa store hoặc backend chỉ lưu trong bộ nhớ | Xác định rõ lifecycle và yêu cầu persistence. |
| Exception native lọt lên service | Chưa cấu hình exception translation | Dùng `PersistenceExceptionTranslator` phù hợp với backend. |

## 13. Từ adapter minh họa tới adapter sản xuất

`MemoryKeyValueAdapter` ở trên minh họa contract bằng một Map trong heap. Khi chuyển sang backend thực, cần bổ sung các phần sau:

1. **Key encoding:** quy định cách ghép keyspace và ID thành key native; tránh collision giữa hai keyspace hoặc giữa ID có ký tự phân cách.
2. **Serialization:** quy định format, version schema, class mapping và xử lý dữ liệu không tương thích sau nâng cấp.
3. **Query engine:** chuyển criteria sang truy vấn native hoặc giới hạn rõ những query được hỗ trợ; tránh tải toàn bộ dữ liệu nếu store có khả năng lọc phía server.
4. **Pagination/sorting:** xác định sort ổn định, giới hạn và cursor/offset; không giả định backend hỗ trợ cùng semantics như Map.
5. **Atomicity:** ghi rõ thao tác nào atomic theo key, thao tác nào hỗ trợ transaction hoặc compare-and-set.
6. **TTL/lifecycle:** xác định TTL thuộc value, keyspace hay backend; không trộn thời điểm hết hạn với thao tác `destroy()`.
7. **Exception translation:** ánh xạ lỗi timeout, kết nối, serialization và constraint sang hệ thống `org.springframework.dao`, giữ exception gốc.
8. **Observability:** đo latency, số lỗi, timeout, retry và số lượng entry mà không log payload nhạy cảm.
9. **Resource ownership:** xác định adapter sở hữu client hay chỉ mượn client do Spring quản lý; đóng đúng tài nguyên trong `destroy()`.
10. **Durability:** kiểm tra persistence, replication, backup, restore và hành vi failover theo yêu cầu nghiệp vụ.

Không phải mọi backend đều hỗ trợ mọi khả năng. Một adapter có thể triển khai contract CRUD nhưng không hỗ trợ query phức tạp hoặc transaction. Hãy công bố giới hạn capability rõ ràng để service không dựa vào hành vi mà backend không thể bảo đảm.

## 14. Kế hoạch kiểm thử theo tầng

| Tầng | Mục tiêu | Ví dụ kiểm thử |
| --- | --- | --- |
| Unit test adapter | Xác nhận semantics từng method | Put/get/delete/contains/count/entries/clear/deleteAllOf. |
| Contract test | Dùng cùng bộ test cho nhiều adapter | Cùng một tập test chạy với Map adapter và adapter backend. |
| Template integration | Xác nhận mapping và query | Insert, generated ID, findById, query, count, delete. |
| Repository integration | Xác nhận repository factory/query creator | CRUD, derived query, sort và pagination mà adapter công bố hỗ trợ. |
| Backend integration | Xác nhận hành vi native | Serialization, TTL, timeout, reconnect, atomic update, transaction. |
| Operational test | Xác nhận lifecycle và phục hồi | Restart, failover, backup/restore, resource cleanup. |

Một bộ contract test tốt giúp kiểm tra cùng một hành vi trên nhiều implementation. Không nên chỉ test class adapter bằng mock của chính nó; cần ít nhất một test đi qua `KeyValueTemplate` để xác nhận adapter được tích hợp đúng với mapping và query engine.

## 15. Checklist hoàn thành capstone

- Adapter triển khai đúng contract `KeyValueAdapter` hoặc kế thừa `AbstractKeyValueAdapter`.
- ID/keyspace được kiểm tra trước khi gọi backend.
- `put` trả value cũ; `get`/`delete` trả null khi không có entry.
- `getAllOf` và `entries` xử lý keyspace rỗng.
- `CloseableIterator` giải phóng tài nguyên khi caller đóng.
- `count`, `deleteAllOf` và `clear` có phạm vi chính xác.
- `destroy` chỉ giải phóng tài nguyên thuộc quyền sở hữu adapter.
- Query engine hiểu criteria mà template/repository gửi.
- Có contract test trực tiếp và integration test qua `KeyValueTemplate`.
- Có kiểm thử concurrency nếu adapter công bố hỗ trợ đa luồng.
- Có kiểm thử serialization, exception translation và lifecycle cho backend ngoài tiến trình.
- Đã mô tả giới hạn transaction, consistency và durability của adapter.

Adapter tối thiểu không chỉ là một lớp bọc Map. Nó phải tuân thủ semantics của `KeyValueAdapter` để `KeyValueTemplate` có thể dựa vào cùng một hợp đồng khi đổi backend. Kế thừa `AbstractKeyValueAdapter` giúp tái sử dụng query engine; contract test xác nhận các thao tác storage; integration test qua template xác nhận mapping và query thực sự hoạt động. Khi chuyển sang backend sản xuất, cần mở rộng kiểm thử tới query native, lỗi, concurrency, lifecycle và độ bền dữ liệu.

## Tài liệu tham khảo

- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `AbstractKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data Commons — `CloseableIterator` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/util/CloseableIterator.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
