# Thực hiện count, getAllOf và deleteAllOf theo keyspace

Một `KeyValueAdapter` cần quản lý dữ liệu theo keyspace và ID. Ngoài thao tác đọc/ghi một ID, adapter còn phải cung cấp cách đếm số phần tử, lấy toàn bộ phần tử và xóa toàn bộ một keyspace. Ba thao tác này có phạm vi giống nhau: chúng nhận tên keyspace và làm việc với dữ liệu thuộc keyspace đó.

Trong Spring Data KeyValue, các method quan trọng là:

- `count(String keyspace)`: trả về số phần tử trong keyspace.
- `getAllOf(String keyspace)`: trả về các phần tử trong keyspace.
- `deleteAllOf(String keyspace)`: xóa toàn bộ phần tử trong keyspace.

Cần phân biệt API cấp adapter với API cấp `KeyValueOperations`. Adapter nhận tên keyspace trực tiếp; template nhận kiểu entity, dùng mapping metadata để phân giải `@KeySpace` và áp dụng quy tắc kiểu đối tượng.

## 1. Keyspace là phạm vi của ba thao tác

Giả sử adapter quản lý ba keyspace:

~~~text
catalog
├── p-100 -> Product
└── p-200 -> Product

customers
├── c-100 -> Customer
└── c-200 -> Customer

sessions
└── s-001 -> Session
~~~

Khi gọi `count("catalog")`, adapter đếm hai entry trong keyspace catalog. Khi gọi `getAllOf("catalog")`, adapter trả về các giá trị của hai entry đó. Khi gọi `deleteAllOf("catalog")`, adapter xóa dữ liệu trong catalog, còn customers và sessions vẫn được giữ nguyên.

Keyspace và ID tạo thành địa chỉ lưu trữ. ID có thể trùng giữa hai keyspace khác nhau, nhưng hai đối tượng trong cùng keyspace cần tuân theo quy tắc định danh để không ghi đè cùng entry.

## 2. Hợp đồng API của KeyValueAdapter

Trong API Spring Data KeyValue 4.1, các method có chữ ký chính như sau:

~~~java
long count(String keyspace);

Iterable<Object> getAllOf(String keyspace);

void deleteAllOf(String keyspace);
~~~

Ý nghĩa từng method:

| Method | Phạm vi | Kết quả |
|---|---|---|
| `count(keyspace)` | Một keyspace | Số entry dưới dạng `long`; keyspace rỗng trả 0 |
| `getAllOf(keyspace)` | Một keyspace | Iterable các giá trị; không có dữ liệu thì trả collection rỗng |
| `deleteAllOf(keyspace)` | Một keyspace | Xóa mọi entry thuộc keyspace; không trả về danh sách đã xóa |

Tên tham số `keyspace` không được null. Adapter không nên trả `null` thay cho collection rỗng từ `getAllOf`, vì caller cần phân biệt “keyspace không có dữ liệu” với “thao tác thất bại”.

`getAllOf(String, Class<T>)` là overload mặc định có từ Spring Data KeyValue 2.5. Overload này cho phép yêu cầu kiểu kết quả cụ thể; khi triển khai method cơ bản, adapter vẫn cần cung cấp `getAllOf(String)`.

## 3. Phân biệt adapter API với KeyValueOperations

Ở tầng adapter, ba method nhận tên keyspace:

~~~java
long total = adapter.count("products");

Iterable<Object> allProducts =
    adapter.getAllOf("products");

adapter.deleteAllOf("products");
~~~

Ở tầng template, ứng dụng thường thao tác theo kiểu entity:

~~~java
long productCount = operations.count(Product.class);

Iterable<Product> products =
    operations.findAll(Product.class);

operations.delete(Product.class);
~~~

Các method cấp `KeyValueOperations` dùng `Class<?>` để phân giải metadata. Khi entity khai báo `@KeySpace`, template sử dụng keyspace tương ứng. Tài liệu API mô tả `count(Class)`, `findAll(Class)` và `delete(Class)` theo các entity có thể gán cho kiểu được yêu cầu.

Ngược lại, `KeyValueAdapter.deleteAllOf(String)` nhận đúng một tên keyspace và xóa toàn bộ entry trong keyspace đó. Nếu nhiều loại entity cùng chia sẻ keyspace, gọi trực tiếp adapter có thể xóa dữ liệu của tất cả loại đó. Không nên dùng `deleteAllOf(keyspace)` khi ý định chỉ xóa một subtype trong keyspace chung.

Tương tự, `adapter.count(keyspace)` đếm toàn bộ entry trong keyspace, không nhận tham số kiểu entity. Nếu cần đếm theo kiểu hoặc theo điều kiện, dùng API cấp template phù hợp như `operations.count(Product.class)` hoặc `operations.count(query, Product.class)`.

## 4. Cài đặt count trên Map-backed adapter

Một custom adapter có thể lưu từng keyspace bằng một Map lồng nhau:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MapBackedAdapter {

    private final ConcurrentMap<String, ConcurrentMap<Object, Object>>
        keyspaces = new ConcurrentHashMap<>();

    private ConcurrentMap<Object, Object> keyspaceForWrite(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        return keyspaces.computeIfAbsent(
            keyspace,
            ignored -> new ConcurrentHashMap<>()
        );
    }

    public long count(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> entries = keyspaces.get(keyspace);
        return entries == null ? 0L : entries.size();
    }
}
~~~

Đoạn mã tập trung vào cách tổ chức dữ liệu và method `count`; trong adapter thực tế, class còn phải triển khai các method khác của `KeyValueAdapter` hoặc kế thừa `AbstractKeyValueAdapter` và hoàn thiện các method abstract còn lại.

`count` cần đếm số entry thuộc đúng Map của keyspace được yêu cầu. Không dùng tổng kích thước của Map ngoài cùng, vì số đó là số keyspace chứ không phải số entity. Cũng không cộng dữ liệu từ các keyspace khác.

Nếu backend có lệnh đếm native, hãy tận dụng lệnh đó. Nếu phải duyệt entry để đếm, chi phí tăng theo số phần tử. Tài liệu adapter mô tả kết quả là số đối tượng trong keyspace; độ chính xác và khả năng quan sát cập nhật đồng thời còn phụ thuộc semantics của backend.

## 5. Cài đặt getAllOf và hợp đồng collection rỗng

Đặt method sau trong cùng adapter có field `keyspaces` ở ví dụ `count`. Với Map-backed store, `getAllOf` lấy các giá trị trong Map của một keyspace:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public Iterable<Object> getAllOf(String keyspace) {
    Objects.requireNonNull(keyspace, "keyspace must not be null");

    Map<Object, Object> entries = keyspaces.get(keyspace);

    if (entries == null || entries.isEmpty()) {
        return List.of();
    }

    return new ArrayList<>(entries.values());
}
~~~

Một vài điểm cần giữ đúng:

- Chỉ đọc Map của keyspace được truyền vào.
- Keyspace chưa từng được tạo hoặc đang rỗng phải trả collection rỗng.
- Không trả `null` để biểu diễn không có dữ liệu.
- Không mặc định thứ tự phần tử nếu adapter/backend không cam kết thứ tự.
- Cần cân nhắc sao chép kết quả để caller không thao tác trực tiếp trên collection nội bộ của store.

Ví dụ, `getAllOf("catalog")` không được trả về Customer hoặc Session từ keyspace khác. Nếu một keyspace có nhiều kiểu entity, overload có kiểu `getAllOf(keyspace, Product.class)` có thể được dùng khi cần lọc theo kiểu theo hợp đồng của phiên bản Spring Data đang sử dụng.

`getAllOf` trả về toàn bộ giá trị, nên với keyspace lớn nó có thể tiêu thụ nhiều heap và thời gian. Nếu backend hỗ trợ duyệt từng entry, cân nhắc API `entries(keyspace)` trả về `CloseableIterator`; caller phải đóng iterator theo hợp đồng tài nguyên của nó.

## 6. Cài đặt deleteAllOf mà không xóa nhầm keyspace

Đặt method sau trong cùng adapter. Với cấu trúc Map lồng nhau, xóa toàn bộ một keyspace có thể được biểu diễn bằng cách loại bỏ Map tương ứng:

~~~java
public void deleteAllOf(String keyspace) {
    Objects.requireNonNull(keyspace, "keyspace must not be null");

    keyspaces.remove(keyspace);
}
~~~

Method chỉ loại bỏ keyspace được chỉ định. Ví dụ:

~~~java
adapter.deleteAllOf("catalog");

assertThat(adapter.count("catalog")).isZero();
assertThat(adapter.count("customers")).isEqualTo(2L);
assertThat(adapter.count("sessions")).isEqualTo(1L);
~~~

Ở backend từ xa, cách làm tương đương có thể là xóa namespace, xóa partition hoặc xóa các khóa mang prefix của keyspace. Nếu backend không có thao tác xóa namespace nguyên tử, adapter có thể phải duyệt và xóa theo batch.

Không nhầm `deleteAllOf(keyspace)` với `clear()`:

- `deleteAllOf("catalog")` chỉ xóa một keyspace.
- `clear()` xóa tất cả dữ liệu mà adapter quản lý.

Nếu thao tác xóa theo batch có thể thất bại giữa chừng, adapter cần xác định và tài liệu hóa hành vi partial failure. Không báo thành công khi backend mới xóa được một phần mà hợp đồng yêu cầu xóa toàn bộ.

## 7. Xử lý keyspace có nhiều loại entity

Một ứng dụng có thể cho nhiều loại entity dùng chung keyspace:

~~~java
@KeySpace("catalog")
class Product {
    @Id
    String id;
    String name;
}

@KeySpace("catalog")
class ServicePlan {
    @Id
    String id;
    String title;
}
~~~

Ở cấp adapter:

~~~java
long allCatalogEntries = adapter.count("catalog");

Iterable<Object> allCatalogValues =
    adapter.getAllOf("catalog");

adapter.deleteAllOf("catalog");
~~~

Các thao tác trên làm việc với toàn keyspace catalog. `count` đếm cả Product và ServicePlan; `getAllOf` trả các giá trị của cả hai loại; `deleteAllOf` xóa tất cả entry trong catalog.

Nếu chỉ muốn thao tác theo kiểu entity, dùng API template có tham số `Class`:

~~~java
long productsOnly = operations.count(Product.class);

Iterable<Product> productsOnlyList =
    operations.findAll(Product.class);

operations.delete(Product.class);
~~~

API template được mô tả là tôn trọng `@KeySpace` và kiểu có thể gán cho entity được yêu cầu. Hãy kiểm thử hành vi này trên phiên bản adapter thực tế, đặc biệt khi có kế thừa entity hoặc nhiều subtype dùng chung keyspace.

## 8. Đồng thời và tính nhất quán khi count/getAllOf/deleteAllOf

Ba thao tác có thể chạy đồng thời với các thao tác ghi khác. Một adapter phải xác định semantics mà backend cung cấp:

- `count` trong lúc có ghi/xóa có thể phản ánh một thời điểm quan sát khác nhau tùy backend.
- `getAllOf` có thể là snapshot hoặc iterator yếu nhất quán; không mặc định nó là snapshot transaction.
- `deleteAllOf` chạy cùng lúc với `put` có thể để lại entry mới hoặc entry được ghi vào namespace vừa bị thay thế nếu không có phối hợp.

Với Map trong một JVM, `ConcurrentHashMap` bảo vệ các thao tác trên Map, nhưng không tự tạo một transaction bao trùm nhiều thao tác keyspace. Nếu yêu cầu xóa keyspace phải loại bỏ cả các ghi đồng thời, cần khóa theo keyspace hoặc thiết kế một thao tác thay thế namespace có tính nguyên tử; mọi đường ghi phải tuân thủ cùng cơ chế.

Với backend phân tán, hãy ưu tiên lệnh xóa namespace/partition hoặc transaction/script nguyên tử do backend cung cấp. Khóa trong một JVM không bảo vệ được các instance khác.

## 9. Kiểm thử hợp đồng ba thao tác

Bộ test adapter nên kiểm tra đúng keyspace và các trường hợp rỗng. Ví dụ dưới đây dùng `MapKeyValueAdapter` để minh họa hợp đồng; có thể chạy cùng bộ kiểm thử với custom adapter bằng cách thay fixture:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueAdapter;

class KeyspaceBulkOperationsTest {

    private final KeyValueAdapter adapter = new MapKeyValueAdapter();

    @Test
    void countAndGetAllOfAreScopedToKeyspace() {
        adapter.put("p-1", "Keyboard", "catalog");
        adapter.put("p-2", "Mouse", "catalog");
        adapter.put("c-1", "Customer A", "customers");

        assertThat(adapter.count("catalog")).isEqualTo(2L);
        assertThat(adapter.count("customers")).isEqualTo(1L);
        assertThat(adapter.count("missing")).isZero();

        assertThat(adapter.getAllOf("catalog"))
            .containsExactlyInAnyOrder("Keyboard", "Mouse");
        assertThat(adapter.getAllOf("missing")).isEmpty();
    }

    @Test
    void deleteAllOfRemovesOnlyRequestedKeyspace() {
        adapter.put("p-1", "Keyboard", "catalog");
        adapter.put("c-1", "Customer A", "customers");

        adapter.deleteAllOf("catalog");

        assertThat(adapter.count("catalog")).isZero();
        assertThat(adapter.getAllOf("catalog")).isEmpty();
        assertThat(adapter.count("customers")).isEqualTo(1L);
    }
}
~~~

Các kiểm tra quan trọng khác:

1. `count` trả 0 với keyspace rỗng.
2. `getAllOf` trả collection rỗng, không trả null.
3. Hai keyspace có cùng ID vẫn độc lập.
4. `deleteAllOf` không ảnh hưởng keyspace khác.
5. Gọi `deleteAllOf` với keyspace chưa tồn tại không làm hỏng keyspace khác.
6. Dữ liệu được ghi đồng thời trong lúc xóa tuân theo semantics đã công bố.
7. Lỗi backend được truyền/chuyển đổi thành exception phù hợp, không giả làm collection rỗng hoặc count bằng 0.

## 10. Checklist triển khai

- [ ] `count(String)` đếm entry trong đúng keyspace và trả `long`.
- [ ] `getAllOf(String)` trả tất cả giá trị của keyspace.
- [ ] Keyspace rỗng trả collection rỗng, không trả null.
- [ ] `deleteAllOf(String)` chỉ xóa keyspace được chỉ định.
- [ ] Phân biệt `deleteAllOf(keyspace)` với `clear()` toàn adapter.
- [ ] Không nhầm adapter API theo keyspace với template API theo kiểu entity.
- [ ] Xác định rõ hành vi khi nhiều subtype dùng chung keyspace.
- [ ] Đánh giá chi phí đếm, tải toàn bộ và xóa theo batch.
- [ ] Xác định semantics khi có đọc/ghi đồng thời.
- [ ] Có contract test cho keyspace rỗng, nhiều keyspace và xóa cô lập.

`count`, `getAllOf` và `deleteAllOf` là ba thao tác bulk cơ bản mà custom adapter cần thực hiện đúng theo phạm vi keyspace. Khi giữ đúng ranh giới này, template và repository có thể dựa vào adapter để đếm, lấy tập dữ liệu hoặc xóa một vùng lưu trữ mà không ảnh hưởng nhầm đến các keyspace khác.

## Tài liệu tham khảo

- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)

