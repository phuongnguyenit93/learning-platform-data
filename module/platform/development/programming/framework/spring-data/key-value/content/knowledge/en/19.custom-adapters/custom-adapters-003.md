# Thực hiện put, get, contains và delete theo khóa cùng keyspace

Một `KeyValueAdapter` là lớp kết nối giữa abstraction Spring Data KeyValue và cơ chế lưu trữ cụ thể. Khi tự xây adapter, bốn thao tác nền tảng cần được xác định rõ là `put`, `get`, `contains` và `delete`. Mỗi thao tác nhận một ID cùng tên keyspace để định vị entry. Vì vậy, địa chỉ logic của dữ liệu là cặp **(keyspace, ID)** chứ không chỉ là ID riêng lẻ.

Ví dụ, sản phẩm có ID `42` trong keyspace `products` và khách hàng có ID `42` trong keyspace `customers` là hai entry độc lập. Adapter phải giữ được sự phân tách này, quy định nhất quán kết quả khi key không tồn tại và xử lý an toàn khi nhiều luồng cùng truy cập.

## 1. Vai trò của KeyValueAdapter

Spring Data KeyValue chia trách nhiệm thành các lớp:

- **Entity và mapping metadata:** xác định kiểu đối tượng, thuộc tính `@Id` và keyspace.
- **`KeyValueTemplate`:** cung cấp API thao tác ở mức đối tượng và điều phối các thành phần KeyValue.
- **`KeyValueAdapter`:** thực hiện thao tác lưu trữ ở mức ID, value và keyspace.
- **Backend:** nơi giữ dữ liệu, ví dụ Map trong bộ nhớ hoặc một kho lưu trữ do ứng dụng tích hợp.

Adapter là abstraction mức thấp. Nó không nên tự quyết định quy tắc nghiệp vụ của `Product`, `Customer` hoặc các entity khác. Nhiệm vụ của nó là thực hiện đúng hợp đồng lưu trữ theo keyspace và ID được truyền vào.

Các thao tác chính của `KeyValueAdapter` có dạng:

```java
Object put(Object id, Object item, String keyspace);
Object get(Object id, String keyspace);
boolean contains(Object id, String keyspace);
Object delete(Object id, String keyspace);
```

Interface còn có các thao tác quản lý tập dữ liệu như `getAllOf`, `deleteAllOf`, `clear` và `destroy`. Khi triển khai interface, cần đáp ứng toàn bộ hợp đồng của phiên bản Spring Data KeyValue mà dự án đang dùng.

## 2. Mô hình dữ liệu theo keyspace và ID

Một cách triển khai đơn giản là dùng Map lồng nhau:

```text
store
├── products
│   ├── 42 -> Product(...)
│   └── 43 -> Product(...)
└── customers
    └── 42 -> Customer(...)
```

Map ngoài ánh xạ tên keyspace tới một Map con. Map con ánh xạ ID tới value. Cách tổ chức này giữ riêng hai chiều định danh mà không cần nối chuỗi keyspace và ID thành một chuỗi duy nhất.

| Keyspace | ID | Value | Entry |
|---|---|---|---|
| `products` | `42` | Product A | `(products, 42)` |
| `products` | `43` | Product B | `(products, 43)` |
| `customers` | `42` | Customer A | `(customers, 42)` |

Nếu ghép keyspace và ID thành chuỗi, ví dụ `keyspace + ":" + id`, cần quy tắc escaping hoặc encoding rõ ràng. Nếu không, ký tự phân tách xuất hiện trong ID có thể gây va chạm. Map lồng nhau giữ hai thành phần riêng nên dễ kiểm soát hơn.

## 3. Hợp đồng của bốn thao tác

### 3.1. put — thêm mới hoặc thay thế value

`put(id, item, keyspace)` lưu value tại entry được xác định bởi keyspace và ID. Với semantics giống `Map.put`, nếu entry đã tồn tại thì value mới thay thế value cũ; giá trị trước đó được trả về. Nếu entry chưa tồn tại, value được thêm mới và kết quả trả về là `null`.

Ví dụ:

```java
adapter.put("42", product, "products");
```

Thao tác này chỉ ảnh hưởng tới `(products, 42)`. Một entry `(customers, 42)` không bị thay đổi.

### 3.2. get — đọc value

`get(id, keyspace)` trả về value đang được lưu tại entry tương ứng. Nếu keyspace hoặc ID không tồn tại, adapter trả `null` theo semantics thường dùng của KeyValue adapter.

```java
Object value = adapter.get("42", "products");
```

Vì `null` thường được dùng để biểu diễn không tìm thấy, implementation nên quy định rõ có cho phép lưu value null hay không. Ví dụ dưới đây từ chối null value để kết quả `get` không nhập nhằng giữa “không có entry” và “entry có value null”.

### 3.3. contains — kiểm tra sự hiện diện

`contains(id, keyspace)` trả về `true` nếu entry tồn tại, kể cả khi value có thể được biểu diễn theo một cách đặc biệt ở backend. Với implementation từ chối null value, `contains` là cách kiểm tra sự hiện diện rõ ràng mà không phải đọc và xử lý object.

```java
boolean exists = adapter.contains("42", "products");
```

`contains` chỉ kiểm tra trong keyspace đã truyền. Cùng ID ở keyspace khác không làm kết quả của truy vấn này thành `true`.

### 3.4. delete — xóa một entry

`delete(id, keyspace)` loại bỏ entry tương ứng và trả về value đã bị xóa. Nếu entry không tồn tại, kết quả trả về là `null`.

```java
Object removed = adapter.delete("42", "products");
```

Thao tác này không xóa entry có cùng ID ở keyspace khác. Xóa toàn bộ một keyspace là trách nhiệm của thao tác riêng như `deleteAllOf(keyspace)`.

## 4. Triển khai adapter dựa trên ConcurrentHashMap

Ví dụ sau triển khai bốn thao tác chính và các phương thức quản lý store còn lại. Dùng `ConcurrentHashMap` giúp thao tác đơn lẻ trên từng Map được bảo vệ theo hợp đồng của cấu trúc concurrent; điều đó không tạo transaction cho nhiều thao tác kết hợp.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.data.keyvalue.core.KeyValueAdapter;

public final class ConcurrentMapKeyValueAdapter implements KeyValueAdapter {

    private final ConcurrentMap<String, ConcurrentMap<Object, Object>> store =
            new ConcurrentHashMap<>();

    @Override
    public Object put(Object id, Object item, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(item, "item must not be null");
        return keyspace(keyspace).put(id, item);
    }

    @Override
    public Object get(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values == null ? null : values.get(id);
    }

    @Override
    public boolean contains(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values != null && values.containsKey(id);
    }

    @Override
    public Object delete(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values == null ? null : values.remove(id);
    }

    @Override
    public Collection<?> getAllOf(String keyspace) {
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values == null ? List.of() : List.copyOf(values.values());
    }

    @Override
    public void deleteAllOf(String keyspace) {
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        if (values != null) {
            values.clear();
        }
    }

    @Override
    public void clear() {
        store.clear();
    }

    @Override
    public void destroy() {
        clear();
    }

    private ConcurrentMap<Object, Object> keyspace(String name) {
        return store.computeIfAbsent(
                requireKeyspace(name),
                ignored -> new ConcurrentHashMap<>()
        );
    }

    private String requireKeyspace(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");
        if (keyspace.isBlank()) {
            throw new IllegalArgumentException("keyspace must not be blank");
        }
        return keyspace;
    }
}
```

Implementation áp dụng một số chính sách có chủ đích:

- Keyspace null hoặc rỗng bị từ chối.
- ID null và value null bị từ chối.
- Đọc/xóa ở keyspace chưa được tạo trả về `null`; `contains` trả `false`.
- `getAllOf` trả snapshot không cho sửa cấu trúc store nội bộ.
- `deleteAllOf` xóa các entry trong một keyspace; `clear` xóa mọi keyspace.
- `destroy` giải phóng dữ liệu trong bộ nhớ của adapter này.

Đây là một implementation minh họa cho store trong bộ nhớ. Khi triển khai adapter production, hãy đối chiếu chữ ký interface với phiên bản Spring Data KeyValue đang dùng và thay chính sách vòng đời theo yêu cầu sở hữu tài nguyên thực tế.

## 5. Vì sao dùng Map lồng nhau thay vì một Map duy nhất?

Có thể dùng một Map duy nhất với composite key, nhưng Map lồng nhau làm rõ namespace và đơn giản hóa các thao tác theo keyspace:

- `get` và `contains` truy cập Map con của keyspace trước.
- `deleteAllOf` chỉ cần xóa nội dung của Map con tương ứng.
- `getAllOf` chỉ trả values trong một keyspace.
- Hai entity có cùng ID nhưng khác keyspace không va chạm.

Với backend ngoài bộ nhớ, cách biểu diễn vật lý có thể khác. Adapter có thể mã hóa keyspace vào prefix, column family, collection hoặc namespace của backend. Điều quan trọng là semantics quan sát được vẫn phân biệt được keyspace và ID.

## 6. Kiểm thử bốn thao tác cốt lõi

Kiểm thử nên xác nhận cả kết quả trả về lẫn trạng thái sau thao tác:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConcurrentMapKeyValueAdapterTest {

    private ConcurrentMapKeyValueAdapter adapter;

    @BeforeEach
    void setUp() {
        adapter = new ConcurrentMapKeyValueAdapter();
    }

    @Test
    void putsGetsChecksAndDeletesWithinKeyspace() {
        Object product = new Object();

        assertNull(adapter.put("42", product, "products"));
        assertTrue(adapter.contains("42", "products"));
        assertSame(product, adapter.get("42", "products"));
        assertSame(product, adapter.delete("42", "products"));
        assertFalse(adapter.contains("42", "products"));
        assertNull(adapter.get("42", "products"));
    }

    @Test
    void sameIdInDifferentKeyspacesIsIndependent() {
        Object product = new Object();
        Object customer = new Object();

        adapter.put("42", product, "products");
        adapter.put("42", customer, "customers");

        assertSame(product, adapter.get("42", "products"));
        assertSame(customer, adapter.get("42", "customers"));

        adapter.delete("42", "products");

        assertFalse(adapter.contains("42", "products"));
        assertTrue(adapter.contains("42", "customers"));
    }

    @Test
    void putReplacesExistingValueAndReturnsPreviousValue() {
        Object first = new Object();
        Object second = new Object();

        assertNull(adapter.put("42", first, "products"));
        assertSame(first, adapter.put("42", second, "products"));
        assertSame(second, adapter.get("42", "products"));
    }
}
```

Các test này nhắm trực tiếp vào adapter nên không cần tạo toàn bộ Spring context. Khi tích hợp với `KeyValueTemplate`, cần thêm integration test để xác minh template truyền đúng ID, keyspace và entity value xuống adapter.

## 7. Tích hợp adapter với KeyValueTemplate

Trong ứng dụng Spring, đăng ký adapter và template dưới dạng bean để container quản lý vòng đời và dependency:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
class CustomKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new ConcurrentMapKeyValueAdapter();
    }

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

`KeyValueTemplate` sử dụng adapter để thực hiện các thao tác theo metadata entity. Từ tầng service, ưu tiên gọi template hoặc repository thay vì gọi trực tiếp `put`/`delete` trên adapter; như vậy mapping ID, keyspace và các cơ chế tích hợp của template được giữ đúng ranh giới.

Việc bật repository cho một custom adapter phụ thuộc repository registrar/configuration extension mà ứng dụng sử dụng. `@EnableMapRepositories` dành cho Map store tích hợp sẵn; không nên giả định annotation đó tự cấu hình repository cho mọi adapter tùy chỉnh. Nếu xây một store module hoàn chỉnh, cần cung cấp cấu hình repository phù hợp hoặc dùng template trực tiếp.

## 8. Quy tắc key và value cần thống nhất

Một adapter cần định nghĩa rõ các quy tắc sau:

**ID phải ổn định.** Nếu ID là object tùy chỉnh dùng làm key trong Map, `equals()` và `hashCode()` phải nhất quán. Không sửa các trường tham gia `hashCode()` sau khi object đã được lưu làm key.

**Kiểu ID phải nhất quán.** `42` kiểu `Integer`, `42L` kiểu `Long` và `"42"` kiểu `String` có thể là các key khác nhau. Đừng dựa vào chuyển đổi ngầm để làm chúng tương đương.

**Keyspace phải chuẩn hóa.** Quyết định có phân biệt chữ hoa/thường hay không, có cho phép khoảng trắng hay không và dùng một quy tắc nhất quán ở mọi thao tác.

**Null cần có chính sách.** Nếu `get` trả null khi không có entry, từ chối null value giúp tránh nhập nhằng. Nếu backend cần lưu null, phải dùng thêm trạng thái hiện diện hoặc một wrapper để phân biệt rõ.

**Value có thể mutable.** Adapter Map giữ reference tới object; sửa object sau `get` có thể làm thay đổi trạng thái trong store mà không qua `put`. Backend serialize/copy có thể có semantics khác. Hãy quyết định rõ adapter lưu reference hay snapshot.

## 9. Đồng thời và giới hạn nguyên tử

`ConcurrentHashMap` làm cho thao tác đơn lẻ như `get`, `put`, `containsKey` và `remove` an toàn hơn khi nhiều thread cùng truy cập. Tuy nhiên, nó không tự làm một chuỗi thao tác trở thành nguyên tử.

Ví dụ không bảo đảm duy nhất:

```java
if (!adapter.contains("42", "products")) {
    adapter.put("42", product, "products");
}
```

Hai thread có thể cùng thấy key chưa tồn tại trước khi một thread thực hiện `put`. Nếu cần thao tác tạo mới chỉ khi chưa tồn tại, adapter nên cung cấp một operation nguyên tử riêng hoặc backend có primitive tương ứng. Interface cơ bản `contains` rồi `put` không tự tạo check-and-set.

Tương tự, `deleteAllOf` và `clear` không phải transaction. Trong lúc xóa một keyspace, thread khác có thể tiếp tục ghi entry. Nếu cần snapshot nhất quán hoặc ngăn ghi đồng thời trong lúc clear, phải bổ sung cơ chế đồng bộ phù hợp với yêu cầu và phạm vi nhiều instance.

Thread safety của Map cũng không bảo vệ các field bên trong object value. Nếu nhiều thread nhận cùng một reference rồi sửa entity, cần thiết kế immutable value, copy khi đọc/ghi hoặc cơ chế đồng bộ ở tầng nghiệp vụ.

## 10. Vòng đời và độ bền dữ liệu

Adapter ví dụ giữ dữ liệu trong heap của JVM. Khi context đóng và bean bị hủy, `destroy()` gọi `clear()` để giải phóng dữ liệu do adapter quản lý. Dữ liệu cũng có thể mất khi tiến trình dừng hoặc bị khởi động lại.

Nếu adapter tùy chỉnh kết nối backend ngoài tiến trình, `destroy()` cần đóng tài nguyên do adapter sở hữu như client hoặc connection pool. Không đóng một client được bean khác quản lý hoặc đang được chia sẻ nếu adapter không sở hữu nó.

Triển khai `KeyValueAdapter` không tự cung cấp transaction, persistence, replication hoặc backup. Đây là trách nhiệm của backend và cấu hình adapter. Khi thay Map bằng backend bền vững, cần kiểm tra semantics của `put`, `delete`, lỗi kết nối, serialization, consistency và durability.

## 11. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ dùng ID làm key toàn cục | Hai entity khác keyspace có thể ghi đè nhau | Định vị bằng cả keyspace và ID. |
| Ghép chuỗi keyspace/ID không có encoding | Có thể tạo composite key va chạm | Dùng Map lồng nhau hoặc encoding có quy tắc. |
| `get` trả null nhưng vẫn cho phép lưu null value | Không phân biệt được entry vắng mặt và value null | Từ chối null hoặc bổ sung trạng thái hiện diện. |
| `contains` rồi `put` để bảo đảm duy nhất | Race condition giữa hai thao tác | Dùng thao tác nguyên tử hoặc constraint backend. |
| Trả trực tiếp Map con từ `getAllOf` | Caller có thể sửa store ngoài hợp đồng | Trả snapshot hoặc view có kiểm soát. |
| Cho rằng ConcurrentHashMap tạo transaction | Chuỗi nhiều thao tác vẫn có thể xen kẽ | Bổ sung đồng bộ/atomic operation hoặc backend transaction. |
| Không đóng client trong `destroy` | Rò rỉ tài nguyên kết nối | Đóng đúng tài nguyên mà adapter sở hữu. |

## 12. Bài tập và checklist

**Bài 1 — Bốn thao tác:** triển khai `put`, `get`, `contains`, `delete` và viết test cho key tồn tại, key vắng mặt, thay thế value và xóa.

**Bài 2 — Keyspace độc lập:** lưu Product và Customer cùng ID `42` ở hai keyspace. Xóa Product và xác nhận Customer còn nguyên.

**Bài 3 — Chính sách null:** thử ID null, keyspace rỗng và value null. Ghi rõ adapter từ chối hay chấp nhận từng trường hợp.

**Bài 4 — Kiểu ID:** lưu ID `42` dưới các kiểu Integer, Long và String; quan sát semantics equals/hashCode và xác định quy tắc chuẩn hóa cần dùng.

**Bài 5 — Đồng thời:** chạy nhiều thread gọi `contains` rồi `put` cùng một key. Quan sát race condition và đề xuất một operation nguyên tử.

**Bài 6 — Tích hợp template:** đăng ký adapter và `KeyValueTemplate` thành bean, sau đó kiểm tra entity metadata ánh xạ đúng ID/keyspace xuống adapter.

- [ ] Tôi hiểu `KeyValueAdapter` nằm ở đâu trong kiến trúc Spring Data KeyValue.
- [ ] Tôi triển khai đúng `put`, `get`, `contains` và `delete` theo `(keyspace, ID)`.
- [ ] Tôi phân biệt cùng ID ở keyspace khác nhau.
- [ ] Tôi quy định rõ hành vi khi key không tồn tại và khi value null.
- [ ] Tôi giữ ID có `equals()`/`hashCode()` ổn định.
- [ ] Tôi không nhầm thread-safe operation với transaction.
- [ ] Tôi quản lý `getAllOf`, `deleteAllOf`, `clear` và `destroy`.
- [ ] Tôi kiểm thử adapter độc lập và khi tích hợp với template.

Một custom adapter tốt giữ đúng ranh giới giữa keyspace và ID, định nghĩa nhất quán kết quả của từng thao tác và kiểm soát rõ chính sách null, đồng thời, vòng đời. Khi bốn thao tác nền tảng hoạt động đúng, `KeyValueTemplate` có thể dựa trên adapter để cung cấp API ở mức entity mà không phải biết chi tiết cấu trúc lưu trữ bên dưới.
