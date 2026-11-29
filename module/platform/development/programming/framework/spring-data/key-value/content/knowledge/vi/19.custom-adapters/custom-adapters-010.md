# Xây dựng bộ kiểm tra hợp đồng cho adapter mới

Khi triển khai một `KeyValueAdapter` mới, cần chứng minh adapter tuân thủ cùng một hợp đồng hành vi mà `KeyValueTemplate` và repository mong đợi. Một bộ kiểm tra hợp đồng (contract test suite) gom các kiểm tra đó vào một lớp test trừu tượng có thể tái sử dụng. Mỗi adapter cụ thể chỉ cần cung cấp factory tạo adapter và cấu hình truy vấn phù hợp với backend; toàn bộ kiểm tra CRUD, keyspace, đếm, duyệt entry, truy vấn và dọn dữ liệu sẽ chạy lại trên implementation mới.

Contract test giúp phát hiện khác biệt hành vi trước khi adapter được dùng trong ứng dụng. Ví dụ, một backend có thể đọc đúng theo ID nhưng vô tình làm rò dữ liệu giữa hai keyspace, trả sai giá trị cũ khi ghi đè, hoặc không đóng iterator. Các lỗi này thường không xuất hiện nếu chỉ kiểm thử một luồng `save()`/`findById()` đơn giản.

## 1. Hợp đồng mà `KeyValueAdapter` công bố

`KeyValueAdapter` trong package `org.springframework.data.keyvalue.core` là abstraction che giấu cách lưu trữ cụ thể. Interface này kế thừa `DisposableBean` và định nghĩa các thao tác ở mức keyspace/key:

| Phương thức | Hành vi cần kiểm tra |
| --- | --- |
| `put(id, item, keyspace)` | Ghi item theo ID trong keyspace và trả về item đã được liên kết với ID trước đó. |
| `get(id, keyspace)` | Đọc item theo ID; trả `null` khi không có entry. |
| `contains(id, keyspace)` | Cho biết ID có tồn tại trong keyspace hay không. |
| `delete(id, keyspace)` | Xóa entry và trả về item đã xóa; trả `null` nếu không tìm thấy. |
| `getAllOf(keyspace)` | Lấy mọi item trong keyspace; trả tập rỗng khi keyspace không có item. |
| `entries(keyspace)` | Duyệt các cặp key/value qua `CloseableIterator`. |
| `deleteAllOf(keyspace)` | Xóa mọi item trong đúng keyspace được chỉ định. |
| `clear()` | Xóa mọi item do adapter quản lý ở tất cả keyspace. |
| `count(keyspace)` | Đếm số item trong keyspace. |
| `find(query, keyspace)` | Trả các item khớp `KeyValueQuery` trong keyspace. |
| `count(query, keyspace)` | Đếm các item khớp truy vấn trong keyspace. |
| `exists(query, keyspace)` | Cho biết truy vấn có ít nhất một kết quả; đây là default method của interface. |

Interface còn có các overload có kiểu như `get(id, keyspace, type)`, `delete(id, keyspace, type)`, `getAllOf(keyspace, type)` và `entries(keyspace, type)`. Chúng hỗ trợ caller nhận kết quả theo kiểu mong đợi. Khi dùng `AbstractKeyValueAdapter`, một số thao tác `find`, `count(query, ...)`, `get(..., type)` và `delete(..., type)` được cung cấp dựa trên query engine.

Các tham số `id`, `keyspace`, `query` và `type` được quy định không null ở những phương thức tương ứng. Javadoc của `put` nêu rõ `id` và `keyspace` phải khác null; chính sách với `item == null` cần được xác định theo adapter/backend cụ thể. Bộ test nên xác minh adapter từ chối đầu vào không hợp lệ, nhưng chỉ ràng buộc chính xác loại exception nếu dự án đã quy định rõ loại đó.

## 2. Tách contract test khỏi chi tiết backend

Một contract suite nên kiểm tra hành vi chung, còn fixture và cách tạo adapter thuộc về từng implementation. Cấu trúc điển hình:

```text
src/test/java
└── ...
    ├── contract
    │   └── AbstractKeyValueAdapterContractTests.java
    └── adapter
        ├── MapKeyValueAdapterContractTest.java
        └── RedisKeyValueAdapterContractTest.java
```

`AbstractKeyValueAdapterContractTests` chứa các test có thể chạy cho mọi adapter. Mỗi lớp test cụ thể kế thừa nó và cung cấp:

- Factory tạo một adapter test mới hoặc một adapter trỏ tới database/schema dùng riêng cho test.
- Query factory tạo `KeyValueQuery` theo ngôn ngữ mà query engine của adapter hỗ trợ.
- Cấu hình tài nguyên và lifecycle cần thiết cho backend, chẳng hạn container, database schema hoặc client.

Không đưa cú pháp query riêng của Redis, SpEL hay một database vào phần contract chung. Hợp đồng chung là `find` và `count` phải áp dụng query theo semantics mà adapter công bố; cách biểu diễn criteria có thể khác giữa các query engine.

## 3. Tạo abstract contract test bằng JUnit 5

Ví dụ dưới đây dùng JUnit 5 và AssertJ. Mỗi test có keyspace riêng để tránh phụ thuộc dữ liệu từ test khác. Factory phải tạo adapter được cô lập; nếu backend là dịch vụ dùng chung, hãy cấp schema/database riêng cho lần chạy contract test.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

abstract class AbstractKeyValueAdapterContractTests {

    protected KeyValueAdapter adapter;
    protected String keyspace;
    protected String otherKeyspace;

    @BeforeEach
    void setUp() {
        adapter = createAdapter();

        String suffix = UUID.randomUUID().toString();
        keyspace = "adapter-contract-" + suffix;
        otherKeyspace = keyspace + "-other";
    }

    @AfterEach
    void tearDown() throws Exception {
        try {
            adapter.deleteAllOf(keyspace);
            adapter.deleteAllOf(otherKeyspace);
        } finally {
            adapter.destroy();
        }
    }

    protected abstract KeyValueAdapter createAdapter();

    protected abstract KeyValueQuery<?> queryByStatus(String status);
}
```

`destroy()` được gọi trong `finally` để đóng tài nguyên adapter kể cả khi cleanup dữ liệu gặp lỗi. Với adapter có client/connection pool, implementation `destroy()` cần giải phóng đúng tài nguyên mà adapter sở hữu. Nếu backend test được quản lý bên ngoài, hãy để test fixture đóng backend theo lifecycle riêng.

Không dùng `clear()` trong `@AfterEach` của một backend dùng chung vì thao tác đó xóa mọi keyspace của adapter. Dùng keyspace duy nhất cho test và gọi `deleteAllOf` để dọn đúng phạm vi. Test `clear()` toàn kho được tách riêng và chỉ chạy với backend test dùng riêng.

## 4. Fixture entity dùng cho kiểm tra query

Contract suite cần một value đơn giản có thể được serialize bởi backend và truy vấn bằng query engine. Dùng JavaBean thay vì giả định mọi query engine truy cập record accessor theo cùng cách:

```java
import java.io.Serializable;

public class ContractValue implements Serializable {

    private String status;
    private String label;

    public ContractValue() {
    }

    public ContractValue(String status, String label) {
        this.status = status;
        this.label = label;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public String getLabel() {
        return label;
    }

    public void setLabel(String label) {
        this.label = label;
    }
}
```

`KeyValueAdapter` lưu `Object`, nên adapter không nhất thiết phải biết class `ContractValue`. Tuy nhiên, query engine hoặc serializer có thể cần metadata/JavaBean property. Với backend yêu cầu constructor, annotation mapping hoặc serialization marker riêng, có thể điều chỉnh fixture trong module test của adapter.

## 5. Kiểm tra `put`, `get`, `contains` và ghi đè key

`put` phải trả về value cũ nếu ID đã tồn tại. Lần ghi đầu tiên vào ID chưa có thường trả `null`; lần ghi tiếp theo trả value được liên kết trước đó. Test cũng xác nhận `get` và `contains` cùng phản ánh trạng thái mới:

```java
@Test
void putReturnsPreviousValueAndGetReturnsCurrentValue() {
    ContractValue first = new ContractValue("ACTIVE", "first");
    ContractValue second = new ContractValue("PAUSED", "second");

    assertThat(adapter.put("id-1", first, keyspace)).isNull();
    assertThat(adapter.contains("id-1", keyspace)).isTrue();
    assertThat(((ContractValue) adapter.get("id-1", keyspace)).getLabel())
            .isEqualTo("first");

    Object previous = adapter.put("id-1", second, keyspace);

    assertThat(((ContractValue) previous).getLabel()).isEqualTo("first");
    assertThat(((ContractValue) adapter.get("id-1", keyspace)).getLabel())
            .isEqualTo("second");
}

@Test
void missingIdIsNotPresentAndGetReturnsNull() {
    assertThat(adapter.contains("missing", keyspace)).isFalse();
    assertThat(adapter.get("missing", keyspace)).isNull();
}
```

Các phương thức test này được đặt trực tiếp bên trong `AbstractKeyValueAdapterContractTests`, cùng với `setUp()` và `tearDown()` ở phần trước. Mọi lớp adapter cụ thể kế thừa abstract class sẽ chạy lại chúng. Nếu backend deserialize object thành instance mới, hãy so sánh nội dung/field thay vì dùng `isSameAs` để yêu cầu cùng object reference.

## 6. Kiểm tra keyspace isolation

Một ID có thể được dùng ở hai keyspace khác nhau mà không ghi đè dữ liệu của keyspace còn lại. Đây là một trong những kiểm tra quan trọng nhất vì adapter phải phân vùng key theo keyspace:

```java
@Test
void sameIdInDifferentKeyspacesIsIndependent() {
    adapter.put("shared-id", new ContractValue("ACTIVE", "session"), keyspace);
    adapter.put("shared-id", new ContractValue("PAUSED", "customer"), otherKeyspace);

    ContractValue first = (ContractValue) adapter.get("shared-id", keyspace);
    ContractValue second = (ContractValue) adapter.get("shared-id", otherKeyspace);

    assertThat(first.getLabel()).isEqualTo("session");
    assertThat(second.getLabel()).isEqualTo("customer");
    assertThat(adapter.count(keyspace)).isEqualTo(1);
    assertThat(adapter.count(otherKeyspace)).isEqualTo(1);
}
```

Nếu backend ghép keyspace và ID thành một key vật lý, hãy kiểm tra cách ghép không gây va chạm. Ví dụ, chuỗi `a:b` không nên vô tình trùng với tổ hợp keyspace `a`/ID `b` và keyspace rỗng/ID `a:b`. Nên dùng encoding có phân tách rõ hoặc cấu trúc composite key an toàn.

## 7. Kiểm tra `delete` và giá trị trả về

`delete(id, keyspace)` phải trả về item đã bị xóa để caller có thể dùng dữ liệu đó nếu cần. Khi ID không tồn tại, hợp đồng quy định trả `null`:

```java
@Test
void deleteReturnsRemovedValueAndMissingDeleteReturnsNull() {
    adapter.put("id-1", new ContractValue("ACTIVE", "to-delete"), keyspace);

    Object removed = adapter.delete("id-1", keyspace);

    assertThat(((ContractValue) removed).getLabel()).isEqualTo("to-delete");
    assertThat(adapter.contains("id-1", keyspace)).isFalse();
    assertThat(adapter.delete("id-1", keyspace)).isNull();
}
```

Test này xác nhận cả kết quả trả về và trạng thái sau thao tác. Một adapter chỉ trả `true/false` hoặc luôn trả `null` dù đã xóa thành công sẽ không tuân thủ chữ ký/hành vi mà template có thể dựa vào.

## 8. Kiểm tra `getAllOf`, `count` và `entries`

Các API liệt kê phải cùng phản ánh một tập dữ liệu trong keyspace:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.stream.StreamSupport;

import org.springframework.data.util.CloseableIterator;

@Test
void getAllOfCountAndEntriesDescribeTheSameKeyspace() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("PAUSED", "two"), keyspace);

    assertThat(adapter.count(keyspace)).isEqualTo(2);
    assertThat(StreamSupport.stream(adapter.getAllOf(keyspace).spliterator(), false))
            .hasSize(2);

    Map<Object, String> labelsById = new HashMap<>();

    try (CloseableIterator<Map.Entry<Object, Object>> entries =
            adapter.entries(keyspace)) {
        while (entries.hasNext()) {
            Map.Entry<Object, Object> entry = entries.next();
            labelsById.put(entry.getKey(),
                    ((ContractValue) entry.getValue()).getLabel());
        }
    }

    assertThat(labelsById)
            .containsEntry("id-1", "one")
            .containsEntry("id-2", "two");
}
```

`entries` trả về `CloseableIterator`, vì vậy luôn đóng iterator bằng try-with-resources. Điều này đặc biệt quan trọng với adapter đọc cursor từ database hoặc giữ resource trong khi duyệt. Đừng giả định iterator đã được đóng chỉ vì vòng lặp kết thúc.

Khi keyspace rỗng, `getAllOf` phải trả tập rỗng, `count` trả `0`, `entries` không có phần tử và `contains` trả `false`. Contract test nên kiểm tra cả trạng thái rỗng lẫn trạng thái có dữ liệu.

## 9. Kiểm tra xóa theo keyspace và xóa toàn kho

`deleteAllOf(keyspace)` chỉ được xóa entry trong keyspace được chỉ định; keyspace khác phải giữ nguyên. `clear()` xóa mọi object mà adapter quản lý:

```java
@Test
void deleteAllOfRemovesOnlyTheRequestedKeyspace() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("ACTIVE", "two"), keyspace);
    adapter.put("id-3", new ContractValue("ACTIVE", "other"), otherKeyspace);

    adapter.deleteAllOf(keyspace);

    assertThat(adapter.count(keyspace)).isZero();
    assertThat(adapter.contains("id-3", otherKeyspace)).isTrue();
}

@Test
void clearRemovesEntriesFromEveryKeyspace() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("ACTIVE", "two"), otherKeyspace);

    adapter.clear();

    assertThat(adapter.count(keyspace)).isZero();
    assertThat(adapter.count(otherKeyspace)).isZero();
}
```

Test `clear()` phải chạy trên adapter/database test dùng riêng vì nó xóa toàn bộ dữ liệu mà adapter nhìn thấy, không chỉ keyspace của test hiện tại. Nếu contract suite chạy song song hoặc dùng chung một database ngoài, hãy tạo database/schema/container riêng cho suite này hoặc tắt chạy song song đối với test destructive.

## 10. Kiểm tra query engine và `exists`

`KeyValueAdapter` cung cấp `find(query, keyspace)` và `count(query, keyspace)`. `exists(query, keyspace)` là default method trả lời liệu truy vấn có ít nhất một kết quả hay không. Query grammar phụ thuộc `QueryEngine`, do đó contract suite nên yêu cầu implementation cung cấp query fixture tương ứng:

```java
@Test
void findCountAndExistsUseTheSameQueryCriteria() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("ACTIVE", "two"), keyspace);
    adapter.put("id-3", new ContractValue("PAUSED", "three"), keyspace);

    KeyValueQuery<?> activeQuery = queryByStatus("ACTIVE");
    KeyValueQuery<?> missingQuery = queryByStatus("MISSING");

    assertThat(StreamSupport.stream(
            adapter.find(activeQuery, keyspace).spliterator(), false))
            .hasSize(2);
    assertThat(adapter.count(activeQuery, keyspace)).isEqualTo(2);
    assertThat(adapter.exists(activeQuery, keyspace)).isTrue();
    assertThat(adapter.exists(missingQuery, keyspace)).isFalse();
}
```

Với adapter dùng `AbstractKeyValueAdapter`, query engine có thể xử lý `find` và `count(query, ...)`. Nếu tự triển khai trực tiếp `KeyValueAdapter`, cần bảo đảm hai phương thức này có semantics nhất quán: số lượng do `count(query, keyspace)` trả về phải bằng số phần tử mà `find(query, keyspace)` trả về trên cùng dữ liệu không đổi.

Ví dụ adapter Map dùng SpEL:

```java
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.data.map.MapKeyValueAdapter;

class MapKeyValueAdapterContractTest extends AbstractKeyValueAdapterContractTests {

    @Override
    protected KeyValueAdapter createAdapter() {
        return new MapKeyValueAdapter();
    }

    @Override
    protected KeyValueQuery<?> queryByStatus(String status) {
        return new KeyValueQuery<>("status == '" + status + "'");
    }
}
```

Với backend dùng SQL, Redis command hoặc DSL riêng, chỉ cần override `queryByStatus` để trả query tương ứng. Nếu query engine không hỗ trợ một tính năng, hãy tách capability test cho tính năng đó và ghi rõ giới hạn; không làm yếu contract của các thao tác cơ bản để che giấu một tính năng chưa hỗ trợ.

## 11. Kiểm tra các overload có kiểu

Trong API hiện hành, `KeyValueAdapter` có default overload để đọc/xóa theo `Class<T>` và liệt kê entry/value theo kiểu:

```java
@Test
void typedOverloadsReturnTheRequestedType() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);

    assertThat(adapter.get("id-1", keyspace, ContractValue.class))
            .isInstanceOf(ContractValue.class);
    assertThat(adapter.getAllOf(keyspace, ContractValue.class))
            .allMatch(ContractValue.class::isInstance);

    try (CloseableIterator<Map.Entry<Object, ContractValue>> entries =
            adapter.entries(keyspace, ContractValue.class)) {
        assertThat(entries.hasNext()).isTrue();
        assertThat(entries.next().getValue()).isInstanceOf(ContractValue.class);
    }

    ContractValue deleted = adapter.delete("id-1", keyspace, ContractValue.class);
    assertThat(deleted.getLabel()).isEqualTo("one");
}
```

Các overload này không thay thế kiểm tra mapping của `KeyValueTemplate`; chúng chỉ xác nhận cast/kiểu trả về ở ranh giới adapter. Nếu backend có thể chứa nhiều kiểu trong cùng keyspace, hãy kiểm tra thêm cách adapter lọc hoặc chuyển đổi dữ liệu theo `type` theo contract mà implementation công bố.

## 12. Kiểm tra đầu vào không hợp lệ

Javadoc quy định các đối số như ID, keyspace, query và type không được null ở những phương thức tương ứng. Chính sách với value null cần được xác định theo backend; ví dụ `ConcurrentHashMap` không chấp nhận null value. Bộ test nên có nhóm kiểm tra precondition cho các đầu vào bắt buộc:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void rejectsNullIdentifier() {
    assertThatThrownBy(() -> adapter.get(null, keyspace))
            .isInstanceOf(RuntimeException.class);
}
```

Đoạn trên chỉ minh họa cách xác nhận lỗi; nếu muốn contract liên adapter thực sự ổn định, hãy thống nhất exception type trong adapter của dự án và kiểm tra chính xác type đó. Javadoc `must not be null` xác định precondition, nhưng không nhất thiết quy định mọi implementation phải ném cùng một subtype exception. Không nên yêu cầu backend ném `IllegalArgumentException` nếu implementation hợp lệ đang dùng `Assert.notNull` và ném `IllegalArgumentException` hoặc `NullPointerException` khác với giả định của test.

Ngoài null, có thể kiểm tra ID có kiểu không được backend hỗ trợ, keyspace sai định dạng, value không serialize được hoặc query sai cú pháp. Những test này thuộc contract mở rộng của adapter cụ thể; ghi rõ exception và cách phục hồi mong đợi.

## 13. Kiểm tra lifecycle `destroy()`

`KeyValueAdapter` kế thừa `DisposableBean`, do đó adapter có callback `destroy()` để giải phóng tài nguyên. Với adapter dùng client, socket, cursor manager, executor hoặc connection pool riêng, cần kiểm tra callback này đóng đúng resource mà adapter sở hữu.

Ví dụ kiểm tra bằng resource spy/test double:

```java
@Test
void destroyClosesTheOwnedClient() throws Exception {
    RecordingStoreClient client = new RecordingStoreClient();
    KeyValueAdapter adapter = new CustomKeyValueAdapter(client);

    adapter.destroy();

    assertThat(client.isClosed()).isTrue();
}
```

`RecordingStoreClient` và constructor `CustomKeyValueAdapter(client)` là fixture giả định của dự án. Hãy thay bằng client thật hoặc test double phù hợp. Không nên khẳng định `destroy()` phải xóa dữ liệu bền vững; trách nhiệm lifecycle là giải phóng tài nguyên theo implementation, còn dữ liệu backend có thể vẫn tồn tại sau khi client đóng.

Nếu adapter được Spring quản lý, có thể kiểm tra lifecycle qua việc đóng `ApplicationContext`. Tránh gọi `destroy()` thủ công thêm lần nữa sau khi Spring đã hủy bean, trừ khi implementation công bố rõ callback idempotent.

## 14. Kiểm tra concurrency như một capability riêng

`KeyValueAdapter` không tự tuyên bố mọi implementation đều thread-safe. Vì vậy, không nên đưa một bài test đồng thời mang tính giả định vào contract chung nếu backend không công bố bảo đảm đó.

Nếu adapter cam kết nhiều thread có thể đọc/ghi đồng thời, bổ sung capability suite riêng để kiểm tra:

- Nhiều thread ghi ID khác nhau và không làm mất entry.
- Nhiều thread đọc cùng ID trong lúc cập nhật.
- Nhiều thread ghi cùng ID theo chính sách đã công bố (last-writer-wins, compare-and-set hoặc optimistic locking).
- Thao tác tăng/giảm hoặc read-modify-write có atomic hay không.
- Iterator/query trong lúc ghi có semantics gì.

Không suy ra atomicity của một quy trình nhiều bước chỉ từ việc backend dùng concurrent map hoặc client thread-safe. Test phải phản ánh chính xác lời hứa của adapter, ví dụ atomic theo key, transaction nhiều key hay chỉ eventual consistency.

## 15. Kiểm tra tích hợp qua `KeyValueTemplate` và repository

Contract test trực tiếp trên `KeyValueAdapter` chưa xác nhận toàn bộ Spring Data stack hoạt động đúng. Sau khi các primitive adapter pass, nên có một nhóm integration test dùng `KeyValueTemplate` và repository để kiểm tra:

- Entity có `@Id` và `@KeySpace` được mapping đúng.
- `insert`, `update`, `findById`, `findAll`, `delete` chuyển đúng ID/keyspace tới adapter.
- `IdentifierGenerator` được dùng khi entity thiếu ID nếu template được cấu hình generator.
- Query method và `KeyValueQuery` được dịch sang query engine/backend.
- `KeyValueEvent` được publish đúng khi event types được bật.
- Exception translator chuyển lỗi native của backend sang `DataAccessException` như cấu hình.
- Repository được đăng ký đúng package và dùng đúng `KeyValueTemplate` bean.

Những kiểm tra này nên nằm trong integration test của adapter/module, không trộn vào abstract contract test mức `KeyValueAdapter`, vì chúng phụ thuộc mapping context, template, repository registrar, event publisher và translator.

## 16. Ma trận kiểm tra trước khi công bố adapter

| Nhóm | Ca kiểm tra tối thiểu | Mục tiêu |
| --- | --- | --- |
| CRUD theo key | put/get/contains/delete, ghi đè, ID không tồn tại | Đúng semantics key và giá trị trả về. |
| Keyspace | Cùng ID ở hai keyspace, deleteAllOf | Không rò dữ liệu giữa vùng logic. |
| Liệt kê | getAllOf, entries, iterator close | Đủ entry, đúng key/value và giải phóng iterator. |
| Đếm | count(keyspace), count(query, keyspace) | Số lượng nhất quán với dữ liệu. |
| Truy vấn | find, exists, typed overload | Query được áp dụng đúng theo engine hỗ trợ. |
| Xóa rộng | clear | Xóa toàn store; chỉ chạy trên backend test cô lập. |
| Precondition | null, key/value không hợp lệ, query sai | Lỗi rõ ràng, có thể chẩn đoán. |
| Lifecycle | destroy, đóng client/connection | Không rò rỉ tài nguyên. |
| Concurrency | Chỉ các bảo đảm được adapter công bố | Kiểm tra đúng mức atomic/thread-safety đã hứa. |
| Tích hợp Spring | Template, repository, mapping, event, exception translation | Xác nhận adapter hoạt động trong toàn bộ stack. |

## 17. Quy trình chạy contract suite cho adapter mới

1. Tạo implementation adapter và xác định backend/test resource mà nó cần.
2. Viết một lớp test kế thừa `AbstractKeyValueAdapterContractTests`.
3. Cấp adapter test riêng và keyspace có namespace duy nhất cho từng test.
4. Cung cấp query fixture theo query engine của adapter.
5. Chạy contract suite trước; sửa implementation nếu một hành vi chung không đạt.
6. Chạy capability tests riêng cho query nâng cao, concurrency, transaction, TTL hoặc persistence nếu adapter công bố các khả năng đó.
7. Chạy integration tests qua `KeyValueTemplate` và repository.
8. Kiểm tra cleanup sau test và xác nhận backend test không còn dữ liệu/tài nguyên bị rò rỉ.

Không đánh dấu adapter đạt hợp đồng chỉ vì test happy path insert/findById thành công. Ít nhất phải xác nhận keyspace isolation, semantics giá trị trả về, delete, count, query, iterator và lifecycle. Với `clear()`, dùng môi trường test riêng vì phạm vi xóa của nó rộng hơn một keyspace.

## 18. Những sai lầm thường gặp khi viết contract test

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng chung keyspace cố định cho mọi test | Test phụ thuộc thứ tự chạy và dữ liệu tồn dư | Sinh namespace duy nhất hoặc dùng database riêng. |
| Gọi `clear()` trong cleanup trên backend dùng chung | Xóa dữ liệu ngoài phạm vi test | Dọn keyspace riêng; chỉ test clear trên store cô lập. |
| So sánh object bằng reference identity | Test fail khi backend deserialize thành object mới | So sánh field/giá trị hoặc implement equals/hashCode phù hợp. |
| Giả định query syntax giống SpEL ở mọi adapter | Contract bị gắn với một query engine | Dùng query factory do implementation cung cấp. |
| Không đóng `CloseableIterator` | Rò cursor/connection ở backend | Dùng try-with-resources. |
| Yêu cầu mọi adapter thread-safe giống Map | Ép contract vượt quá bảo đảm API | Tách concurrency thành capability suite. |
| Kiểm tra `destroy()` phải xóa dữ liệu | Nhầm cleanup tài nguyên với xóa persistence | Kiểm tra resource được đóng; test persistence riêng. |
| Chỉ test adapter, không test template/repository | Bỏ sót lỗi mapping, event hoặc translation | Bổ sung integration tests cho toàn stack. |

## 19. Checklist nghiệm thu adapter

- [ ] Adapter tuân thủ semantics `put`, `get`, `contains` và `delete`.
- [ ] `put` trả về value trước đó; `delete` trả về value đã xóa hoặc null khi không có.
- [ ] Cùng ID ở hai keyspace không gây ghi đè lẫn nhau.
- [ ] `getAllOf`, `entries`, `count` phản ánh cùng tập dữ liệu.
- [ ] Iterator được đóng đúng cách.
- [ ] `deleteAllOf` chỉ xóa một keyspace; `clear` xóa toàn store.
- [ ] `find`, `count(query)` và `exists` nhất quán theo query engine đã công bố.
- [ ] Các overload có kiểu trả về đúng kiểu entity.
- [ ] Precondition và lỗi backend được xử lý rõ ràng.
- [ ] `destroy()` giải phóng resource adapter sở hữu.
- [ ] Concurrency tests khớp chính xác với bảo đảm của adapter.
- [ ] Integration tests xác nhận `KeyValueTemplate` và repository hoạt động đúng.

Một bộ kiểm tra hợp đồng tốt biến `KeyValueAdapter` thành một ranh giới có thể xác minh: adapter mới phải giữ đúng semantics của key, keyspace, query và lifecycle trước khi được thay thế hoặc bổ sung vào ứng dụng. Contract suite chung bảo vệ hành vi nền tảng; capability và integration tests kiểm tra những cam kết riêng của backend. Cách tổ chức này giúp thêm adapter mới mà không phải viết lại toàn bộ kỳ vọng cho từng implementation.

## Tài liệu tham khảo

- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `AbstractKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [Spring Data KeyValue — `MapKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Framework — `DisposableBean` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/DisposableBean.html)
