# Kiểm tra destroy, khởi tạo lại và hành vi mất dữ liệu

Spring Data KeyValue cung cấp `MapKeyValueAdapter` để lưu entity trong cấu trúc `Map` của JVM. Adapter này triển khai `KeyValueAdapter`, đồng thời là một Spring `DisposableBean`. Khi adapter được Spring quản lý như bean, container gọi callback `destroy()` trong quá trình đóng context. Khi tạo một adapter mới bằng constructor mặc định, adapter nhận một backing store mới dựa trên `ConcurrentHashMap`; dữ liệu của adapter cũ không tự chuyển sang instance mới.

Các bài kiểm thử vòng đời cần phân biệt ba việc: callback `destroy()` có được gọi hay không, adapter mới có dùng lại đúng backing store cũ hay không, và dữ liệu có thể tồn tại qua ranh giới tiến trình hay không. Một callback được gọi không đồng nghĩa dữ liệu đã được ghi bền vững hoặc mọi store bên ngoài đều bị xóa.

## 1. Các thành phần tham gia vòng đời

Trong cấu hình Spring Data KeyValue, các thành phần chính gồm:

- **`ApplicationContext`:** tạo và quản lý bean, gọi callback hủy khi context đóng bình thường.
- **`MapKeyValueAdapter`:** triển khai `KeyValueAdapter` và giữ dữ liệu theo keyspace/ID.
- **`KeyValueTemplate`:** dùng adapter để thực hiện thao tác ở mức entity.
- **Repository:** gọi các thao tác qua template đã được cấu hình.

`KeyValueAdapter` kế thừa `DisposableBean`, do đó có phương thức `destroy()`. `MapKeyValueAdapter` cũng được công bố là triển khai `DisposableBean`. Constructor mặc định của `MapKeyValueAdapter` tạo backing store bằng `ConcurrentHashMap`. Ngoài ra, API có constructor nhận một `Map` hoặc `KeySpaceStore` được cung cấp từ bên ngoài.

Điều đó tạo ra hai cách tổ chức store:

1. Mỗi adapter tự tạo backing store riêng. Adapter mới có store mới.
2. Nhiều adapter được tạo với cùng một đối tượng store do ứng dụng cung cấp. Chúng có thể nhìn thấy cùng dữ liệu trong khi đối tượng store đó còn tồn tại trong JVM.

## 2. Phân biệt destroy, clear và deleteAllOf

Các thao tác này có mục đích khác nhau:

| Thao tác | Phạm vi | Ý nghĩa |
|---|---|---|
| `deleteAllOf(keyspace)` | Một keyspace | Xóa các entry thuộc keyspace được chỉ định. |
| `clear()` | Toàn bộ store của adapter | Xóa tất cả object trong adapter. |
| `destroy()` | Vòng đời bean/adapter | Callback hủy tài nguyên theo hợp đồng `DisposableBean`. |
| `ApplicationContext.close()` | Toàn bộ context | Đóng context và gọi callback hủy của các bean do context quản lý. |

Không nên xem `destroy()` như một tên khác của `clear()`. Javadoc mô tả `clear()` là thao tác xóa toàn bộ object, trong khi `destroy()` là callback lifecycle và không mô tả chi tiết mọi side effect trên backing store được truyền từ bên ngoài. Nếu ứng dụng phụ thuộc vào việc store bị xóa khi destroy, hãy xác minh implementation đúng phiên bản đang dùng bằng test.

Tương tự, `context.close()` không phải lệnh ghi dữ liệu xuống đĩa. Nó đóng các bean và giải phóng tài nguyên theo lifecycle; độ bền dữ liệu phụ thuộc backend.

## 3. Luồng khởi tạo, sử dụng và đóng context

Với adapter mặc định được đăng ký như bean, vòng đời khái niệm như sau:

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant C as ApplicationContext
    participant A as MapKeyValueAdapter
    participant M as Backing Map
    App->>C: refresh()
    C->>A: tạo bean adapter
    A->>M: tạo ConcurrentHashMap mới
    App->>A: put(id, entity, keyspace)
    A->>M: lưu entry trong heap JVM
    App->>C: close()
    C->>A: destroy()
    Note over A,M: Callback hủy được gọi theo DisposableBean
    App->>C: tạo context mới
    C->>A: tạo adapter instance mới
    A->>M: tạo backing Map mới
    App->>A: get(id, keyspace)
    A-->>App: không tìm thấy entry cũ
```

Điểm cần kiểm tra là instance adapter và backing store nào đang được sử dụng. Nếu context mới tạo adapter mặc định mới, nó không có tham chiếu tới Map nội bộ của adapter cũ. Vì vậy, dữ liệu cũ không xuất hiện trong context mới.

## 4. Kiểm tra một adapter mặc định mới bắt đầu rỗng

Test đơn vị dưới đây chứng minh hai adapter tạo bằng constructor mặc định có store độc lập:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;

class MapAdapterReinitializationTest {

    @Test
    void newDefaultAdapterDoesNotSeeEntriesOfPreviousAdapter() throws Exception {
        MapKeyValueAdapter first = new MapKeyValueAdapter();
        first.put("p-42", "Coffee", "products");

        assertTrue(first.contains("p-42", "products"));

        MapKeyValueAdapter second = new MapKeyValueAdapter();

        assertFalse(second.contains("p-42", "products"));

        first.destroy();
        second.destroy();
    }
}
```

Test không cần khởi tạo Spring context vì mục tiêu là so sánh hai adapter instance. `first` và `second` được tạo độc lập; constructor mặc định cấp backing Map mới cho từng instance. Gọi `destroy()` ở cuối để thể hiện callback có thể được gọi trực tiếp khi adapter không do container quản lý.

## 5. Kiểm tra Spring gọi destroy khi context đóng

Vì `KeyValueAdapter` kế thừa `DisposableBean`, Spring gọi `destroy()` khi bean adapter được context quản lý và context đóng bình thường. Có thể tạo adapter con để ghi nhận callback:

```java
import org.springframework.data.map.MapKeyValueAdapter;

class TrackingMapKeyValueAdapter extends MapKeyValueAdapter {

    private boolean destroyCalled;

    @Override
    public void destroy() throws Exception {
        destroyCalled = true;
        super.destroy();
    }

    boolean isDestroyCalled() {
        return destroyCalled;
    }
}
```

Test lifecycle:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class AdapterDestroyLifecycleTest {

    @Test
    void contextCloseInvokesAdapterDestroy() {
        AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext();

        context.registerBean("mapAdapter", TrackingMapKeyValueAdapter.class);
        context.refresh();

        TrackingMapKeyValueAdapter adapter =
                context.getBean(TrackingMapKeyValueAdapter.class);

        context.close();

        assertTrue(adapter.isDestroyCalled());
    }
}
```

Test này xác nhận container gọi callback `destroy()`. Nó không kết luận backing Map bên ngoài luôn bị xóa, cũng không kết luận dữ liệu đã được lưu bền vững. Nếu cần xác nhận side effect cụ thể của `destroy()` trong một phiên bản Spring Data, hãy bổ sung assertion riêng trên store và chạy test với đúng phiên bản dependency của dự án.

## 6. Kiểm tra đóng rồi tạo context mới

Có thể kiểm tra hành vi ở cấp context bằng cách tạo hai context lần lượt. Mỗi context đăng ký một adapter mặc định mới:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.data.map.MapKeyValueAdapter;

class ContextRestartDataLossTest {

    @Test
    void freshContextGetsFreshDefaultMapStore() {
        AnnotationConfigApplicationContext firstContext =
                new AnnotationConfigApplicationContext();
        firstContext.registerBean("mapAdapter", MapKeyValueAdapter.class);
        firstContext.refresh();

        MapKeyValueAdapter firstAdapter =
                firstContext.getBean(MapKeyValueAdapter.class);
        firstAdapter.put("p-1", "Tea", "products");
        assertTrue(firstAdapter.contains("p-1", "products"));

        firstContext.close();

        AnnotationConfigApplicationContext secondContext =
                new AnnotationConfigApplicationContext();
        secondContext.registerBean("mapAdapter", MapKeyValueAdapter.class);
        secondContext.refresh();

        try {
            MapKeyValueAdapter secondAdapter =
                    secondContext.getBean(MapKeyValueAdapter.class);
            assertFalse(secondAdapter.contains("p-1", "products"));
        } finally {
            secondContext.close();
        }
    }
}
```

Test giữ hai context tách biệt và không chia sẻ backing Map. Khi context thứ hai tạo adapter mới bằng constructor mặc định, key `p-1` không tồn tại trong store mới. Đây là hành vi mong đợi của một kho in-memory mới.

## 7. Khởi tạo adapter mới nhưng dùng lại cùng backing Map

`MapKeyValueAdapter` có constructor nhận một store do ứng dụng cung cấp. Nếu hai adapter nhận cùng một đối tượng Map còn sống trong JVM, dữ liệu có thể được chia sẻ qua hai adapter instance:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;

class SharedMapStoreTest {

    @Test
    void newAdapterCanReadFromTheSameSuppliedStore() {
        Map<String, Map<Object, Object>> sharedStore =
                new ConcurrentHashMap<>();

        MapKeyValueAdapter first = new MapKeyValueAdapter(sharedStore);
        first.put("p-42", "Coffee", "products");

        MapKeyValueAdapter second = new MapKeyValueAdapter(sharedStore);

        assertTrue(second.contains("p-42", "products"));
        assertEquals("Coffee", second.get("p-42", "products"));
    }
}
```

Đây là chia sẻ một object store trong cùng tiến trình. Nó cho thấy adapter instance và backing store là hai khái niệm riêng: thay adapter nhưng vẫn giữ cùng đối tượng Map thì dữ liệu vẫn có thể được nhìn thấy.

Không gọi `destroy()` giữa hai bước trong test này, vì mục tiêu là chứng minh việc tái sử dụng cùng backing store. Nếu ứng dụng cần dùng lại store sau khi adapter cũ bị hủy, hãy xác minh side effect của `destroy()` trong đúng phiên bản đang chạy và thiết kế quyền sở hữu store rõ ràng.

## 8. Khởi động lại JVM khác với tạo lại ApplicationContext

Đóng rồi tạo context mới trong cùng JVM là một phép thử lifecycle của Spring. Khởi động lại process là một ranh giới khác:

- **Tạo context mới:** heap JVM vẫn tồn tại; object Map cũ vẫn có thể còn nếu có tham chiếu khác, hoặc dữ liệu có thể được dùng lại nếu ứng dụng giữ và truyền cùng store object.
- **Tạo adapter mặc định mới:** adapter nhận một Map mới, nên không thấy dữ liệu của adapter cũ.
- **Khởi động JVM mới:** mọi object trong heap của process cũ không còn tồn tại. Một Map trong bộ nhớ không thể tự khôi phục dữ liệu chỉ từ việc tạo adapter mới.

Ngay cả khi ứng dụng gọi `destroy()` một cách có trật tự, callback đó không biến Map thành kho lưu trữ bền vững. Khi process bị dừng cưỡng bức, crash hoặc máy chủ mất điện, callback hủy còn có thể không được thực thi. Dù shutdown có trật tự hay không, dữ liệu chỉ tồn tại trong heap sẽ mất khi process kết thúc.

Muốn dữ liệu tồn tại qua process restart, cần backend có persistence thực sự, ví dụ database hoặc key-value store ngoài tiến trình có cơ chế ghi bền vững. Truyền một `Map` đã có dữ liệu vào constructor chỉ chia sẻ dữ liệu đang nằm trong bộ nhớ; nó không tự ghi Map xuống file hay khôi phục từ đĩa.

## 9. Kiểm tra hành vi clear và destroy riêng biệt

Nếu ứng dụng cần biết `clear()` và `destroy()` ảnh hưởng thế nào tới store của phiên bản đang dùng, hãy viết hai test độc lập:

```java
@Test
void clearRemovesAllEntries() {
    MapKeyValueAdapter adapter = new MapKeyValueAdapter();
    adapter.put("p-1", "Tea", "products");
    adapter.put("c-1", "An", "customers");

    adapter.clear();

    assertFalse(adapter.contains("p-1", "products"));
    assertFalse(adapter.contains("c-1", "customers"));
}
```

Test `clear()` xác minh hợp đồng xóa toàn bộ object. Với `destroy()`, trước hết xác minh callback được gọi khi context đóng; nếu yêu cầu kỹ thuật của ứng dụng còn phụ thuộc backing store bị xóa, hãy thêm test trên store được truyền từ bên ngoài để khóa hành vi theo phiên bản. Không dùng test `clear()` thay cho test lifecycle `destroy()`.

## 10. Cô lập test để tránh dữ liệu rò rỉ giữa các lần chạy

Spring Test có thể cache và tái sử dụng `ApplicationContext` giữa các test. Nếu repository dùng cùng một singleton Map adapter, dữ liệu do test trước ghi có thể còn khi test sau chạy.

Các cách kiểm soát:

- Dùng store mới cho mỗi test fixture khi có thể.
- Xóa keyspace hoặc gọi `clear()` trong bước setup/teardown nếu test sở hữu toàn bộ store.
- Dùng context riêng khi cần kiểm thử lifecycle, đồng thời đóng context sau test.
- Dùng `@DirtiesContext` khi muốn loại context khỏi cache và tạo context mới; lưu ý annotation này không làm backing store bên ngoài hoặc static store tự biến mất.
- Không chạy song song các test cùng ghi vào một Map dùng chung nếu không có cơ chế cô lập.

Một test context mới chỉ có store mới nếu cấu hình thực sự tạo backing store mới. Nếu cấu hình truyền cùng static Map hoặc singleton bên ngoài vào mỗi adapter, context mới vẫn có thể nhìn thấy dữ liệu cũ.

## 11. Những lỗi thường gặp

| Nhầm lẫn | Thực tế | Cách kiểm tra |
|---|---|---|
| `destroy()` chắc chắn giống `clear()` | `clear()` có hợp đồng xóa object; `destroy()` là lifecycle callback | Test riêng callback và side effect của phiên bản đang dùng. |
| Đóng context đồng nghĩa JVM đã dừng | Context có thể đóng trong khi process vẫn chạy | Phân biệt test context lifecycle với process restart. |
| Tạo adapter mới luôn mất dữ liệu | Nếu adapter mới nhận cùng store object, dữ liệu có thể được chia sẻ | Kiểm tra constructor và identity của backing store. |
| Dùng Map constructor nghĩa là dữ liệu được ghi xuống đĩa | Map được truyền vào vẫn là object trong bộ nhớ | Muốn durability phải dùng backend có persistence. |
| `@DirtiesContext` xóa mọi dữ liệu test | Nó đóng/loại context khỏi cache; store ngoài context có thể còn | Kiểm tra static/shared store và dọn dữ liệu rõ ràng. |
| Process crash vẫn gọi destroy | Shutdown cưỡng bức có thể bỏ qua callback | Không dựa vào destroy để bảo vệ dữ liệu. |

## 12. Bài tập và checklist

**Bài 1 — Adapter mới:** tạo hai `MapKeyValueAdapter` bằng constructor mặc định. Lưu một entry ở adapter đầu, kiểm tra adapter thứ hai không thấy entry đó.

**Bài 2 — Destroy callback:** đăng ký adapter như bean trong `AnnotationConfigApplicationContext`, đóng context và xác nhận `destroy()` được gọi.

**Bài 3 — Context restart:** lưu dữ liệu trong context thứ nhất, đóng context, tạo context thứ hai với adapter mặc định mới và xác nhận entry không còn.

**Bài 4 — Shared store:** truyền cùng một `Map<String, Map<Object, Object>>` vào hai adapter; xác nhận adapter thứ hai đọc được dữ liệu adapter thứ nhất ghi.

**Bài 5 — Destroy side effect:** nếu ứng dụng phụ thuộc việc destroy xóa store, viết test riêng với backing Map bên ngoài để xác minh đúng phiên bản thư viện. Không suy ra từ tên phương thức.

**Bài 6 — Process restart:** chạy ứng dụng ở hai process riêng, ghi dữ liệu ở process đầu và thử đọc ở process thứ hai. Quan sát Map mặc định không khôi phục dữ liệu; so sánh với backend persistent nếu có.

- [ ] Tôi biết `MapKeyValueAdapter` triển khai `DisposableBean`.
- [ ] Tôi phân biệt được `destroy()`, `clear()` và `deleteAllOf()`.
- [ ] Tôi biết constructor mặc định tạo backing Map mới.
- [ ] Tôi hiểu constructor nhận Map cho phép chia sẻ store trong cùng JVM.
- [ ] Tôi kiểm tra được Spring gọi destroy khi context đóng bình thường.
- [ ] Tôi phân biệt tạo context mới với khởi động process mới.
- [ ] Tôi không coi Map in-memory là dữ liệu bền vững.
- [ ] Tôi cô lập store để tránh test phụ thuộc thứ tự chạy.

Khi kiểm thử vòng đời Map storage, hãy quan sát riêng callback `destroy()`, identity của backing store và ranh giới process. Một adapter mới với Map mới sẽ không có dữ liệu cũ; một adapter mới dùng lại cùng Map trong JVM có thể tiếp tục thấy dữ liệu; còn khi JVM kết thúc, dữ liệu chỉ nằm trong heap sẽ mất. Những phép thử này giúp xác định rõ hành vi của adapter và tránh nhầm lifecycle cleanup với persistence.

## Tài liệu tham khảo

- [Spring Data KeyValue — MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
