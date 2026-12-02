# Phân biệt `clear` toàn kho với xóa một keyspace

Trong Spring Data KeyValue, `KeyValueAdapter.clear()` và `KeyValueAdapter.deleteAllOf(keyspace)` có phạm vi xóa khác nhau. `clear()` xóa toàn bộ object mà adapter quản lý, bao gồm dữ liệu ở mọi keyspace. `deleteAllOf(keyspace)` chỉ xóa các object trong keyspace được chỉ định. Nếu chỉ muốn xóa một entity, dùng thao tác `delete(id, keyspace)` ở adapter hoặc API xóa theo ID ở `KeyValueTemplate`/repository.

Đây là khác biệt quan trọng khi một adapter phục vụ nhiều loại entity. Gọi nhầm `clear()` trong một luồng nghiệp vụ có thể xóa cả session, customer, feature flag và dữ liệu của các module khác đang dùng chung adapter. Hãy chọn API theo đúng phạm vi dữ liệu cần dọn.

## 1. Mô hình nhiều keyspace trong cùng adapter

Một `KeyValueAdapter` che giấu cấu trúc lưu trữ bên dưới. Với `MapKeyValueAdapter`, store là một cấu trúc Map chứa các Map con theo keyspace. Có thể hình dung:

```text
MapKeyValueAdapter
└── backing store
    ├── "sessions"
    │   ├── "session-101" -> Session(...)
    │   └── "session-102" -> Session(...)
    ├── "customers"
    │   ├── "customer-201" -> Customer(...)
    │   └── "customer-202" -> Customer(...)
    └── "feature-flags"
        ├── "checkout-v2" -> FeatureFlag(...)
        └── "new-search" -> FeatureFlag(...)
```

Keyspace là vùng logic để nhóm các entry. ID chỉ định một entry bên trong vùng đó. Vì vậy, cùng một adapter có thể quản lý nhiều keyspace và nhiều repository cùng sử dụng một backing store.

Hai thao tác xóa có phạm vi như sau:

```text
deleteAllOf("sessions")
    -> xóa mọi entry trong "sessions"
    -> giữ nguyên "customers" và "feature-flags"

clear()
    -> xóa mọi entry trong mọi keyspace
    -> "sessions", "customers", "feature-flags" đều trống
```

## 2. `KeyValueAdapter.clear()` xóa toàn bộ object

`KeyValueAdapter` định nghĩa:

```java
void clear();
```

Hợp đồng của phương thức là xóa tất cả object mà adapter quản lý. Nó không nhận tham số keyspace, ID hay kiểu entity, nên caller không thể giới hạn phạm vi bằng đối số. Với `MapKeyValueAdapter`, thao tác này áp dụng lên backing store của adapter và xóa nội dung ở mọi keyspace do store đó quản lý.

Ví dụ dùng trực tiếp adapter:

```java
import org.springframework.data.map.MapKeyValueAdapter;

MapKeyValueAdapter adapter = new MapKeyValueAdapter();

adapter.put("session-101", session, "sessions");
adapter.put("customer-201", customer, "customers");
adapter.put("checkout-v2", featureFlag, "feature-flags");

// Xóa toàn bộ object do adapter này quản lý.
adapter.clear();
```

Sau `clear()`, các keyspace không còn entry. Khi ứng dụng ghi dữ liệu mới, adapter có thể tạo/lấy Map cho keyspace và lưu entry mới theo cơ chế của implementation.

`clear()` là API mức adapter. `KeyValueOperations`/`KeyValueTemplate` không cung cấp một phương thức `clear()` tương đương trong contract thông thường. Điều này giúp tầng nghiệp vụ thao tác theo entity hoặc keyspace thông qua API cấp cao hơn, còn thao tác dọn toàn kho vẫn nằm ở abstraction adapter.

## 3. `KeyValueAdapter.deleteAllOf(keyspace)` xóa một keyspace

`KeyValueAdapter` cũng định nghĩa:

```java
void deleteAllOf(String keyspace);
```

Phương thức này xóa tất cả object thuộc keyspace được truyền vào. Những keyspace khác trong cùng adapter không nằm trong phạm vi của lời gọi.

Ví dụ:

```java
adapter.put("session-101", session1, "sessions");
adapter.put("session-102", session2, "sessions");
adapter.put("customer-201", customer, "customers");

adapter.deleteAllOf("sessions");

boolean sessionExists = adapter.contains("session-101", "sessions");
boolean customerExists = adapter.contains("customer-201", "customers");
```

Sau thao tác trên, `sessionExists` là `false`, còn `customerExists` vẫn là `true`. Tên keyspace phải được truyền đúng theo metadata mapping hoặc cấu hình backend. Nếu entity dùng `@KeySpace("user-sessions")`, không nên tự suy ra keyspace từ tên class `Session`.

Ở mức `KeyValueAdapter`, `deleteAllOf` nhận tên keyspace dạng `String`. Adapter không tự hiểu tên class entity ở lời gọi này; caller cần cung cấp đúng keyspace đã được mapping.

## 4. Phân biệt xóa một entry, một keyspace và toàn store

| API | Tầng | Phạm vi xóa |
| --- | --- | --- |
| `delete(id, keyspace)` | `KeyValueAdapter` | Một entry theo ID trong một keyspace. |
| `deleteAllOf(keyspace)` | `KeyValueAdapter` | Tất cả entry của một keyspace. |
| `clear()` | `KeyValueAdapter` | Tất cả entry trong mọi keyspace của adapter. |
| `delete(id, type)` | `KeyValueOperations` / `KeyValueTemplate` | Một entity theo ID và kiểu entity. |
| `delete(entity)` | `KeyValueOperations` / `KeyValueTemplate` | Entity được truyền vào. |
| `delete(type)` | `KeyValueOperations` / `KeyValueTemplate` | Các entity thuộc kiểu được chỉ định, theo metadata/keyspace. |
| `deleteAll()` | `CrudRepository` | Tất cả entity do repository quản lý. |

Không nên xem các API trên là những cách viết khác nhau của cùng một thao tác. Chúng thuộc các tầng abstraction khác nhau và có phạm vi ảnh hưởng khác nhau.

## 5. Dùng API cấp cao `KeyValueTemplate.delete(type)`

Ở tầng ứng dụng, thông thường nên dùng `KeyValueOperations` thay vì gọi trực tiếp adapter. `KeyValueTemplate` triển khai `KeyValueOperations` và cung cấp thao tác xóa theo kiểu entity:

```java
void delete(Class<?> type);
```

Ví dụ:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SessionMaintenanceService {

    private final KeyValueOperations keyValues;

    public SessionMaintenanceService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public void removeAllSessions() {
        keyValues.delete(Session.class);
    }
}
```

Javadoc mô tả `delete(type)` là xóa tất cả phần tử của kiểu entity và tôn trọng `@KeySpace` nếu có. Với entity dùng keyspace mặc định, mapping context xác định keyspace theo kiểu entity. Với entity có `@KeySpace`, template sử dụng keyspace được khai báo trong metadata.

Khi các kiểu có quan hệ kế thừa và dùng chung keyspace, semantics theo kiểu còn xét những phần tử có thể gán cho kiểu yêu cầu. Ví dụ, nếu `AdminSession` kế thừa `Session` và cùng lưu trong keyspace `sessions`, thao tác xóa theo `Session.class` có thể bao gồm cả các phần tử `AdminSession` vì chúng có thể gán cho `Session`. Cần thiết kế keyspace và hierarchy rõ ràng nếu nhiều kiểu cùng chia sẻ một vùng dữ liệu.

Đừng tự thay `keyValues.delete(Session.class)` bằng `adapter.deleteAllOf("sessions")` khi keyspace có thể chứa nhiều kiểu không cùng quan hệ kế thừa. API adapter chỉ nhận keyspace và xóa toàn bộ entry trong vùng đó; API cấp cao có thêm metadata kiểu entity.

## 6. Xóa một entity qua template

Khi chỉ cần xóa một entity, dùng một trong các overload sau:

```java
// Xóa theo ID và kiểu entity.
Session deletedById = keyValues.delete("session-101", Session.class);

// Xóa theo chính entity được truyền vào.
Session deleted = keyValues.delete(session);
```

Overload theo ID trả về entity đã xóa hoặc `null` nếu không tìm thấy. Overload nhận entity cho phép template lấy ID và keyspace từ metadata entity. Đây là cách phù hợp cho thao tác nghiệp vụ xóa một bản ghi.

Nếu cần xóa theo ID ở repository:

```java
sessionRepository.deleteById("session-101");
```

Không gọi `deleteAllOf("sessions")` hoặc `clear()` khi yêu cầu chỉ là xóa một phiên cụ thể.

## 7. `CrudRepository.deleteAll()` có xóa toàn bộ adapter không?

Không. `CrudRepository.deleteAll()` xóa tất cả entity do repository đó quản lý. Trong implementation `SimpleKeyValueRepository`, phương thức này ủy quyền tới `operations.delete(entityInformation.getJavaType())`.

Ví dụ:

```java
public interface SessionRepository extends CrudRepository<Session, String> {
}

public interface CustomerRepository extends CrudRepository<Customer, String> {
}
```

Lời gọi:

```java
sessionRepository.deleteAll();
```

nhắm tới dữ liệu `Session` theo metadata của repository. Nó không phải lời gọi `KeyValueAdapter.clear()` và không có ý nghĩa xóa dữ liệu của `CustomerRepository` chỉ vì cả hai repository dùng chung một adapter.

Tương tự:

- `deleteById(id)` xóa một entity.
- `deleteAllById(ids)` xóa các entity có ID được liệt kê.
- `deleteAll(entities)` xóa các entity được truyền vào.
- `deleteAll()` xóa toàn bộ entity thuộc repository.

## 8. Ví dụ hoàn chỉnh với hai keyspace

Giả sử ứng dụng có `Session` và `Customer`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;

    protected Session() {
    }

    public Session(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }
}
```

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }
}
```

Với một `MapKeyValueAdapter`, có thể ghi và xóa dữ liệu ở từng phạm vi:

```java
MapKeyValueAdapter adapter = new MapKeyValueAdapter();

adapter.put("session-1", new Session("session-1", "user-1"), "sessions");
adapter.put("session-2", new Session("session-2", "user-2"), "sessions");
adapter.put("customer-1", new Customer("customer-1", "an@example.test"), "customers");

// Chỉ xóa keyspace sessions.
adapter.deleteAllOf("sessions");

// customers vẫn còn.
boolean customerStillExists = adapter.contains("customer-1", "customers");

// Chỉ khi chủ đích dọn mọi dữ liệu mới gọi clear.
adapter.clear();
```

Ví dụ dùng adapter trực tiếp để làm rõ phạm vi của API. Trong ứng dụng Spring thực tế, nên để Spring quản lý adapter/template và dùng `KeyValueTemplate` hoặc repository cho thao tác theo entity. Không nên expose `clear()` cho endpoint nghiệp vụ thông thường.

## 9. Kiểm thử sự khác nhau giữa `clear()` và `deleteAllOf()`

Có thể kiểm thử bằng `MapKeyValueAdapter` độc lập:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;

class MapAdapterClearTest {

    @Test
    void deleteAllOfRemovesOnlyTheSelectedKeyspace() throws Exception {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();

        try {
            adapter.put("session-1", "session-value", "sessions");
            adapter.put("customer-1", "customer-value", "customers");

            adapter.deleteAllOf("sessions");

            assertThat(adapter.contains("session-1", "sessions")).isFalse();
            assertThat(adapter.contains("customer-1", "customers")).isTrue();
        } finally {
            adapter.destroy();
        }
    }

    @Test
    void clearRemovesEntriesFromEveryKeyspace() throws Exception {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();

        try {
            adapter.put("session-1", "session-value", "sessions");
            adapter.put("customer-1", "customer-value", "customers");

            adapter.clear();

            assertThat(adapter.count("sessions")).isZero();
            assertThat(adapter.count("customers")).isZero();
        } finally {
            adapter.destroy();
        }
    }
}
```

Hai test tạo adapter riêng để tránh ảnh hưởng dữ liệu giữa các test. `destroy()` được gọi trong `finally` để kết thúc lifecycle của adapter sau khi test hoàn tất; đây là cleanup tài nguyên test, không phải thao tác xóa theo keyspace của test case.

## 10. Ảnh hưởng khi nhiều adapter dùng chung backing store

Nếu hai adapter được tạo từ cùng một object store, chúng cùng nhìn thấy dữ liệu của store đó. Vì vậy, gọi `clear()` trên một adapter sẽ ảnh hưởng tới dữ liệu mà adapter còn lại đang dùng nếu cả hai cùng tham chiếu backing store.

```text
Adapter A ─┐
           ├── Shared KeySpaceStore
Adapter B ─┘

Adapter A.clear()
    -> dữ liệu trong Shared KeySpaceStore bị xóa
    -> Adapter B cũng không còn thấy các entry cũ
```

Ngược lại, nếu mỗi adapter có store riêng, `clear()` trên adapter A không xóa store của adapter B. Phạm vi tác động được xác định bởi object store mà adapter quản lý hoặc chia sẻ, không chỉ bởi tên biến adapter.

Điều này đặc biệt quan trọng khi cấu hình nhiều `KeyValueTemplate` hoặc nhiều repository group. Hãy xác định rõ template nào dùng adapter nào và adapter nào dùng chung store trước khi cung cấp một thao tác dọn dữ liệu.

## 11. `clear()` khác `destroy()` như thế nào?

`clear()` là thao tác dữ liệu của `KeyValueAdapter`: xóa mọi object mà adapter quản lý. `destroy()` là callback lifecycle vì `KeyValueAdapter` triển khai `DisposableBean`. `MapKeyValueAdapter` cung cấp implementation cleanup của nó; không nên dùng `destroy()` như một API nghiệp vụ thay thế cho xóa một keyspace.

| API | Mục đích | Thời điểm sử dụng |
| --- | --- | --- |
| `delete(id, keyspace)` | Xóa một entry | Khi xử lý nghiệp vụ xóa một entity. |
| `deleteAllOf(keyspace)` | Dọn một keyspace | Khi cần reset riêng một vùng dữ liệu. |
| `clear()` | Dọn toàn bộ store của adapter | Khi thật sự muốn xóa tất cả dữ liệu do adapter quản lý, thường trong test hoặc công cụ reset có kiểm soát. |
| `destroy()` | Kết thúc lifecycle adapter | Khi Spring/container đóng bean hoặc khi code tự quản lý adapter kết thúc sử dụng. |

Nếu Spring quản lý adapter, để container thực hiện lifecycle callback. Không gọi `destroy()` trong service hoặc request handler để xóa dữ liệu tạm.

## 12. Rủi ro khi expose thao tác xóa rộng

Một endpoint như `/admin/cache/clear` có thể có chủ đích xóa toàn bộ cache, nhưng cần xác định rõ adapter/store nào bị ảnh hưởng. Nếu cùng adapter chứa cả dữ liệu session và customer, một thao tác clear có thể làm ứng dụng mất dữ liệu tạm của nhiều chức năng cùng lúc.

Trước khi cung cấp chức năng reset, hãy xác định:

- Adapter nào được gọi và những repository/template nào đang dùng adapter đó.
- Keyspace cần xóa có chứa entity của nhiều kiểu hay không.
- Có adapter khác dùng chung backing store không.
- Dữ liệu có thể tái tạo hay cần backup trước khi xóa.
- Request có cần audit, phân quyền và xác nhận thao tác hay không.
- Sau khi xóa, service có đang tiếp tục dùng cache/store cũ không.

Với chức năng reset chỉ dành cho một loại entity, ưu tiên API theo type/keyspace. Chỉ dùng `clear()` khi phạm vi toàn store thực sự là yêu cầu đã xác định.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Dữ liệu của nhiều module cùng biến mất | Gọi `clear()` trên adapter dùng chung | Dùng `deleteAllOf(keyspace)` hoặc `delete(type)` theo phạm vi cần xóa. |
| Dữ liệu keyspace khác bị xóa khi reset một entity | Dùng `deleteAllOf` với keyspace đang được nhiều kiểu chia sẻ | Kiểm tra `@KeySpace` và dùng API cấp type khi phù hợp; tách keyspace nếu cần vòng đời độc lập. |
| `deleteAll()` xóa nhiều dữ liệu hơn dự kiến | Repository entity dùng chung keyspace hoặc có kiểu con assignable | Kiểm tra mapping, kế thừa và contract delete theo type. |
| Gọi `clear()` nhưng repository vẫn có dữ liệu | Repository đang dùng adapter/store khác | Kiểm tra bean `KeyValueOperations`, `keyValueTemplateRef` và backing store. |
| Một template khác cũng mất dữ liệu | Hai adapter/template cùng tham chiếu store | Xác định quyền sở hữu và chia sẻ store trước khi dọn. |
| Dùng `destroy()` để xóa một keyspace | Nhầm lifecycle cleanup với thao tác dữ liệu | Dùng delete theo ID/type hoặc `deleteAllOf(keyspace)`. |
| Test ảnh hưởng lẫn nhau | Dùng chung adapter/store hoặc không cleanup sau test | Tạo store riêng cho test và gọi lifecycle cleanup trong `finally`. |

## 14. Checklist chọn API xóa

- Xóa một entity: dùng `delete(id, keyspace)`, `delete(id, type)` hoặc `delete(entity)`.
- Xóa toàn bộ entity của repository: dùng `repository.deleteAll()`.
- Xóa dữ liệu trong một keyspace đã xác định: dùng `adapter.deleteAllOf(keyspace)`.
- Xóa mọi dữ liệu do adapter quản lý: dùng `adapter.clear()` chỉ khi có chủ đích reset toàn store.
- Kết thúc vòng đời adapter: để container gọi `destroy()` hoặc gọi từ nơi sở hữu adapter tự tạo.
- Kiểm tra `@KeySpace`, hierarchy và các kiểu entity chia sẻ keyspace.
- Xác định adapter có được nhiều template/repository dùng chung không.
- Không expose clear toàn kho cho luồng nghiệp vụ thông thường.
- Viết test xác nhận keyspace ngoài phạm vi vẫn còn sau thao tác xóa có giới hạn.

`clear()` và `deleteAllOf(keyspace)` khác nhau ở phạm vi dữ liệu: một thao tác dọn toàn bộ store, thao tác còn lại chỉ dọn một vùng keyspace. Ở tầng ứng dụng, `KeyValueTemplate.delete(type)` và `CrudRepository.deleteAll()` giúp diễn đạt ý định theo entity. Chọn đúng tầng API và kiểm tra quan hệ giữa adapter, store và keyspace sẽ tránh xóa nhầm dữ liệu của các module khác.

## Tài liệu tham khảo

- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `MapKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API and Keyspaces](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `SimpleKeyValueRepository` implementation](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
