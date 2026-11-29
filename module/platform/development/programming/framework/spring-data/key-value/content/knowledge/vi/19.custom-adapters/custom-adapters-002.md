# Lựa chọn triển khai trực tiếp hoặc kế thừa AbstractKeyValueAdapter

Khi kết nối Spring Data KeyValue với một kho lưu trữ mới, ứng dụng cần một lớp **KeyValueAdapter** để che giấu API riêng của kho đó. Có hai cách triển khai chính: **implements KeyValueAdapter** trực tiếp hoặc **extends AbstractKeyValueAdapter**.

Triển khai trực tiếp cho phép kiểm soát toàn bộ hợp đồng truy cập dữ liệu, bao gồm cách thực thi truy vấn. Kế thừa AbstractKeyValueAdapter giúp dùng lại phần xử lý query thông qua QueryEngine và một số thao tác tiện ích, trong khi lớp con tập trung vào các thao tác lưu trữ cơ bản. Nếu kho dữ liệu có thể biểu diễn bằng Map theo keyspace, hãy cân nhắc tận dụng MapKeyValueAdapter cùng KeySpaceStore trước khi viết adapter hoàn toàn mới.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vai trò của KeyValueAdapter trong kiến trúc Spring Data KeyValue.
- Liệt kê các nhóm thao tác mà một adapter cần cung cấp.
- Phân biệt triển khai trực tiếp KeyValueAdapter với kế thừa AbstractKeyValueAdapter.
- Hiểu phần việc AbstractKeyValueAdapter thực hiện qua QueryEngine.
- Xây dựng một adapter minh họa bằng cách kế thừa AbstractKeyValueAdapter.
- Đăng ký adapter thành Spring bean và kết nối với KeyValueTemplate.
- Xác định các yêu cầu về keyspace, concurrency, iterator, exception và lifecycle khi tích hợp storage thật.

## 1. KeyValueAdapter nằm ở đâu?

Spring Data KeyValue tách API nghiệp vụ khỏi cấu trúc lưu trữ cụ thể:

- **KeyValueOperations** là hợp đồng thao tác cấp cao.
- **KeyValueTemplate** triển khai KeyValueOperations và xử lý metadata entity.
- **KeyValueAdapter** che giấu API của kho lưu trữ, thực hiện các thao tác theo keyspace và key.
- **Storage backend** là hệ thống thực tế, ví dụ Map, Redis hoặc một kho nội bộ.

Khi service gọi template để lưu hoặc đọc entity, template xác định keyspace và ID từ metadata rồi gọi adapter. Adapter chuyển thao tác đó thành lệnh phù hợp với storage backend.

~~~mermaid
flowchart TD
    A["Service / Repository"] --> B["KeyValueOperations"]
    B --> C["KeyValueTemplate"]
    C --> D["KeyValueAdapter"]
    D --> E["Storage backend"]
    E --> F["Map / Redis / kho tùy chỉnh"]
~~~

Adapter không quyết định entity thuộc keyspace nào theo nghiệp vụ. Metadata và keyspace resolver của Spring Data cung cấp thông tin định vị; adapter chịu trách nhiệm lưu trữ và truy xuất theo keyspace cùng ID đã nhận.

## 2. Hợp đồng mà KeyValueAdapter cung cấp

KeyValueAdapter là interface trong package `org.springframework.data.keyvalue.core`. Interface này mở rộng `DisposableBean`, vì vậy vòng đời giải phóng tài nguyên cũng là một phần của hợp đồng.

Các nhóm thao tác chính:

| Nhóm | Phương thức tiêu biểu | Trách nhiệm |
|---|---|---|
| Ghi | `put(id, item, keyspace)` | Lưu value tại key trong keyspace; trả về value trước đó nếu có |
| Đọc một bản ghi | `get(id, keyspace)` và `get(id, keyspace, type)` | Đọc value theo ID; overload có kiểu nhận thêm Class của entity |
| Xóa một bản ghi | `delete(id, keyspace)` và `delete(id, keyspace, type)` | Xóa và trả value cũ; overload có kiểu nhận thêm Class của entity |
| Kiểm tra | `contains(id, keyspace)` | Kiểm tra key có tồn tại |
| Đếm | `count(keyspace)` | Đếm số bản ghi trong keyspace |
| Đọc tập | `getAllOf(keyspace)`, `entries(keyspace)` | Đọc value hoặc cặp key/value trong keyspace |
| Xóa tập | `deleteAllOf(keyspace)`, `clear()` | Xóa một keyspace hoặc toàn bộ dữ liệu |
| Truy vấn | `find(query, keyspace, type)`, `count(query, keyspace)` | Tìm và đếm theo KeyValueQuery |
| Vòng đời | `destroy()` | Giải phóng tài nguyên adapter sở hữu |

Một số overload tiện ích như `exists(query, keyspace)`, `find(query, keyspace)`, `entries(keyspace, type)` và `getAllOf(keyspace, type)` là default method trong API hiện hành. Các phương thức còn lại phải được triển khai theo hợp đồng của phiên bản Spring Data mà dự án sử dụng.

### Ý nghĩa của các thao tác cơ bản

**put** nhận ba giá trị: ID, object và keyspace. Kết quả là object trước đó gắn với cùng ID, hoặc null nếu chưa có. Cần xác định rõ thao tác ghi có ghi đè hay từ chối trùng khóa theo semantics mà template mong đợi.

**get** và **delete** trả null khi không có bản ghi. Template và tầng repository có thể chuyển kết quả này thành Optional hoặc hành vi phù hợp với API cấp cao.

**entries** trả về `CloseableIterator<Map.Entry<Object, Object>>`. Với kho từ xa, iterator có thể giữ cursor, connection hoặc tài nguyên khác; lời gọi `close()` phải giải phóng chúng.

**destroy** thuộc vòng đời bean. Với adapter dùng client hoặc connection pool, đây là nơi đóng tài nguyên do adapter sở hữu. Không nên xóa dữ liệu bền vững chỉ để giải phóng bean.

## 3. Cách 1: implements KeyValueAdapter trực tiếp

Khai báo lớp triển khai trực tiếp có dạng sau. Đây là phác thảo chữ ký; các thân phương thức được lược bỏ:

~~~java
public class NativeKeyValueAdapter implements KeyValueAdapter {
    // Tự triển khai toàn bộ các phương thức trừu tượng
    // của KeyValueAdapter và DisposableBean.
}
~~~

Lớp phải tự chịu trách nhiệm cho cả hai phần:

1. **Storage operations:** put, get, delete, contains, count, duyệt keyspace, xóa dữ liệu và giải phóng tài nguyên.
2. **Query operations:** thực thi `KeyValueQuery` và trả kết quả đúng kiểu; đếm kết quả phù hợp với query.

Với API hiện hành, những phương thức query như `find(query, keyspace, type)` và `count(query, keyspace)` cũng nằm trong hợp đồng cần đáp ứng khi implements trực tiếp. Một số overload khác được cung cấp sẵn dưới dạng default method.

Ngoài các thao tác storage không có kiểu, lớp triển khai trực tiếp còn phải xử lý các overload typed `get(id, keyspace, type)` và `delete(id, keyspace, type)`, cùng hai thao tác query `find(query, keyspace, type)` và `count(query, keyspace)`. Hãy kiểm tra danh sách abstract/default method trong Javadoc đúng phiên bản dependency; không dựa vào một danh sách chép từ phiên bản khác.

### Khi nào nên implements trực tiếp?

Cách này hợp lý khi:

- Storage engine đã có API truy vấn riêng và adapter muốn chuyển query xuống engine theo cách native.
- Query semantics không phù hợp với QueryEngine chung.
- Adapter cần toàn quyền quyết định cách đọc, ghi, sort, paging và count.
- Implementation cần tích hợp sâu với lifecycle hoặc transaction của client.
- Nhóm phát triển chấp nhận quản lý toàn bộ hợp đồng KeyValueAdapter và kiểm thử từng thao tác.

### Chi phí của cách triển khai trực tiếp

Bạn phải tự bảo đảm các thao tác đơn và thao tác query nhất quán với nhau. Ví dụ, `get(id, keyspace)` và `find(query, keyspace, type)` phải nhìn thấy cùng một tập dữ liệu; `count(query, keyspace)` phải khớp với số phần tử mà find trả về; `deleteAllOf` phải tác động đúng keyspace.

Nếu tự triển khai query, cần định nghĩa rõ cách xử lý:

- Điều kiện so sánh và logic AND/OR.
- Sort và thứ tự khi có nhiều phần tử bằng nhau.
- Offset, giới hạn số dòng và phân trang.
- Giá trị null, kiểu dữ liệu và conversion.
- Không tìm thấy dữ liệu, lỗi kết nối và lỗi ghi.
- Tài nguyên iterator/cursor và cleanup.

Triển khai trực tiếp đem lại quyền kiểm soát, nhưng cũng khiến adapter sở hữu nhiều logic hơn và cần nhiều kiểm thử hợp đồng hơn.

## 4. Cách 2: extends AbstractKeyValueAdapter

`AbstractKeyValueAdapter` là lớp cơ sở triển khai một phần KeyValueAdapter. Lớp này giữ một **QueryEngine** để ủy quyền các thao tác tìm kiếm và đếm theo `KeyValueQuery`.

Lớp cơ sở cung cấp các hành vi chính:

- Thực thi `find(query, keyspace)` và `find(query, keyspace, type)` thông qua QueryEngine.
- Thực thi `count(query, keyspace)` thông qua QueryEngine.
- Cung cấp các overload có kiểu cho `get(id, keyspace, type)` và `delete(id, keyspace, type)`.
- Cho phép lớp con truy cập QueryEngine qua `getQueryEngine()`.

Lớp con vẫn phải triển khai các thao tác lưu trữ cụ thể như put, get, delete, contains, count theo keyspace, getAllOf, entries, deleteAllOf, clear và lifecycle destroy theo hợp đồng phiên bản đang dùng.

### QueryEngine mặc định

Constructor không tham số của AbstractKeyValueAdapter sử dụng QueryEngine mặc định. Trong cấu hình cơ bản của Spring Data KeyValue, engine mặc định là `SpELQueryEngine`. Có thể truyền QueryEngine riêng vào constructor khi storage cần tận dụng khả năng query native hoặc cần semantics khác.

QueryEngine nhận KeyValueQuery, trích xuất criteria, sort, offset và giới hạn kết quả rồi thực hiện trên dữ liệu do adapter cung cấp. Vì vậy, QueryEngine được chọn phải hiểu dạng query mà ứng dụng tạo ra.

### Khi nào nên kế thừa AbstractKeyValueAdapter?

Đây thường là lựa chọn phù hợp khi:

- Storage backend chủ yếu cung cấp thao tác key/value cơ bản.
- Có thể dùng QueryEngine hiện có để thực thi query.
- Muốn giảm phần code lặp lại cho find, count và các overload có kiểu.
- Muốn tập trung lớp con vào mapping keyspace, lưu trữ và lifecycle.
- Không cần thay toàn bộ cơ chế query của Spring Data KeyValue.

## 5. Ví dụ adapter kế thừa AbstractKeyValueAdapter

Ví dụ sau xây dựng một adapter trong bộ nhớ, lưu mỗi keyspace bằng một ConcurrentHashMap. Đây là ví dụ minh họa các thao tác lưu trữ; adapter production cần chọn backend, chính sách persistence và cách quản lý tài nguyên phù hợp.

~~~java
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

    private ConcurrentMap<Object, Object> existingKeyspace(String keyspace) {
        return keyspaces.get(keyspace);
    }

    @Override
    public Object put(Object id, Object item, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(item, "item must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        return keyspaces
            .computeIfAbsent(keyspace, ignored -> new ConcurrentHashMap<>())
            .put(id, item);
    }

    @Override
    public Object get(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null ? null : values.get(id);
    }

    @Override
    public Object delete(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null ? null : values.remove(id);
    }

    @Override
    public boolean contains(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values != null && values.containsKey(id);
    }

    @Override
    public long count(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null ? 0 : values.size();
    }

    @Override
    public Iterable<Object> getAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null
            ? List.of()
            : new ArrayList<>(values.values());
    }

    @Override
    public CloseableIterator<Map.Entry<Object, Object>> entries(
            String keyspace) {

        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        List<Map.Entry<Object, Object>> snapshot = new ArrayList<>();

        if (values != null) {
            values.forEach((id, item) ->
                snapshot.add(new AbstractMap.SimpleImmutableEntry<>(id, item))
            );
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
                // Snapshot trong bộ nhớ không giữ tài nguyên bên ngoài.
            }
        };
    }

    @Override
    public void deleteAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");
        keyspaces.remove(keyspace);
    }

    @Override
    public void clear() {
        keyspaces.clear();
    }

    @Override
    public void destroy() {
        clear();
    }
}
~~~

### Đọc ví dụ theo trách nhiệm

- `keyspaces` giữ Map riêng cho từng keyspace.
- `put` tạo Map cho keyspace khi cần và ghi value theo ID.
- `get` trả null nếu keyspace hoặc ID chưa tồn tại.
- `delete` xóa entry và trả value cũ.
- `contains` kiểm tra sự tồn tại của key.
- `count` đếm số entry trong một keyspace.
- `getAllOf` trả snapshot các value trong keyspace.
- `entries` trả CloseableIterator trên snapshot của các cặp key/value.
- `deleteAllOf` xóa một keyspace, còn `clear` xóa toàn bộ.
- `destroy` giải phóng trạng thái của adapter minh họa trong bộ nhớ.

Vì lớp kế thừa AbstractKeyValueAdapter, các thao tác find và count nhận KeyValueQuery được ủy quyền cho QueryEngine của lớp cơ sở. Ví dụ dùng constructor mặc định nên sử dụng engine mặc định của Spring Data KeyValue.

Ví dụ này dùng ConcurrentHashMap nên không chấp nhận key hoặc value null. Nếu backend thật có quy tắc khác, adapter cần xác định rõ cách biểu diễn và kiểm tra giá trị null.

## 6. Đăng ký adapter và tạo KeyValueTemplate

Sau khi có adapter, đăng ký nó thành Spring bean rồi tạo KeyValueTemplate từ bean đó:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
public class CustomKeyValueConfiguration {

    @Bean
    public KeyValueAdapter customKeyValueAdapter() {
        return new MemoryKeyValueAdapter();
    }

    @Bean
    public KeyValueOperations customKeyValueTemplate(
            KeyValueAdapter customKeyValueAdapter) {
        return new KeyValueTemplate(customKeyValueAdapter);
    }
}
~~~

Service có thể phụ thuộc vào KeyValueOperations:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {

    private final KeyValueOperations operations;

    public ProductCatalog(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void save(Product product) {
        operations.insert(product);
    }

    public Product find(String id) {
        return operations.findById(id, Product.class).orElse(null);
    }
}
~~~

Nếu cần repository abstraction, cấu hình repository infrastructure tương ứng và trỏ `keyValueTemplateRef` tới bean KeyValueOperations đã tạo. Với cấu hình generic, có thể dùng `@EnableKeyValueRepositories`; `@EnableMapRepositories` dành cho Map repository configuration.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.config.EnableKeyValueRepositories;

@Configuration
@EnableKeyValueRepositories(
    basePackages = "com.example.catalog",
    keyValueTemplateRef = "customKeyValueTemplate"
)
public class CustomRepositoryConfiguration {
}
~~~

Không đăng ký đồng thời nhiều template mà không cấu hình rõ repository nào dùng template nào. Khi ứng dụng có nhiều store, cần phân tách package scan hoặc cấu hình bean reference để tránh repository bị gắn nhầm adapter.

## 7. Chọn QueryEngine phù hợp

Khi kế thừa AbstractKeyValueAdapter, có thể dùng QueryEngine mặc định hoặc truyền engine riêng vào constructor.

Chọn engine mặc định khi:

- Criteria và Sort đã được hỗ trợ.
- Storage có thể cung cấp dữ liệu cho engine đánh giá.
- Chi phí lọc và sắp xếp đáp ứng yêu cầu ứng dụng.

Chọn QueryEngine riêng khi:

- Backend có ngôn ngữ truy vấn native.
- Cần đẩy filter, sort hoặc paging xuống server.
- Cần tối ưu số lượt đọc hoặc tận dụng index.
- Query semantics của engine mặc định không phù hợp.

QueryCreator và QueryEngine phải tương thích với nhau. QueryCreator tạo cấu trúc query; QueryEngine phải biết cách diễn giải cấu trúc đó. Nếu engine riêng nhận một biểu thức khác với loại QueryCreator đang tạo, truy vấn có thể lỗi hoặc trả kết quả sai.

Với SpELQueryEngine mặc định, tài liệu Spring Data lưu ý property cần có getter và setter để truy vấn và sắp xếp bằng SpEL. Khi thay engine hoặc dùng mapping riêng, hãy xác minh yêu cầu truy cập thuộc tính của engine đó.

## 8. Quy tắc thiết kế adapter cho storage thật

### Biểu diễn keyspace và ID

Adapter cần ánh xạ cặp `(keyspace, id)` thành địa chỉ mà backend hiểu. Nếu backend chỉ có một namespace phẳng, cần tạo quy tắc ghép keyspace và ID không gây va chạm.

Ví dụ, không nên ghép chuỗi bằng dấu phân cách tùy tiện nếu ID có thể chứa chính dấu phân cách đó. Có thể dùng encoding, length-prefix hoặc cấu trúc key native của backend.

### Quy tắc ghi và trùng khóa

`put` trả về value trước đó nếu có. Hãy xác định backend ghi đè hay cần kiểm tra trùng trước khi ghi. Nếu nghiệp vụ yêu cầu insert-if-absent nguyên tử, không nên mô phỏng bằng hai lệnh contains rồi put khi backend có thể nhận thao tác đồng thời. Hãy dùng primitive có điều kiện nguyên tử của store.

### Mapping và serialization

Adapter có thể lưu object trực tiếp hoặc chuyển object thành byte/document trước khi ghi. Nếu serialize, cần có quy tắc tương thích schema, versioning, encoding, kiểu dữ liệu và xử lý dữ liệu cũ. Không để việc thay đổi class Java vô tình làm dữ liệu hiện có không thể đọc.

### Exception translation

Lỗi kết nối, timeout, serialization, vi phạm duy nhất hoặc dữ liệu hỏng nên được chuyển thành ngoại lệ phù hợp trong Spring DAO hierarchy khi có thể. KeyValueTemplate có thể dùng PersistenceExceptionTranslator được cấu hình để chuyển lỗi runtime của adapter. Không trả lỗi backend thô cho tầng nghiệp vụ nếu có thể cung cấp loại lỗi rõ ràng hơn.

### Concurrency và atomicity

Thread-safe của client hoặc cấu trúc Map không tự bảo đảm toàn bộ quy trình nghiệp vụ là nguyên tử. Cần xác định:

- Mỗi thao tác put/get/delete có atomic không?
- contains rồi put có thể bị race không?
- find/count có đọc snapshot nhất quán không?
- Nhiều instance ứng dụng có chia sẻ cùng store không?
- Update một entity có thể ghi đè thay đổi của request khác không?

Các bảo đảm này phải đến từ backend và cách adapter sử dụng backend, không phải chỉ từ việc implement interface.

### Iterator và resource cleanup

Nếu `entries` mở cursor hoặc stream từ backend, `CloseableIterator.close()` phải đóng cursor và giải phóng connection/resource liên quan. Nếu trả snapshot trong bộ nhớ như ví dụ, close có thể không cần thao tác gì.

`destroy()` nên đóng client, connection hoặc executor do adapter sở hữu. Với storage bền vững, không xóa dữ liệu trong destroy chỉ vì Spring đang đóng application context.

## 9. So sánh hai cách triển khai

| Tiêu chí | Implements KeyValueAdapter | Extends AbstractKeyValueAdapter |
|---|---|---|
| Quyền kiểm soát | Toàn bộ thao tác và query | Storage primitives; query dùng QueryEngine |
| Lượng code | Nhiều hơn | Ít hơn |
| Find/count theo query | Tự triển khai | Lớp cơ sở ủy quyền cho QueryEngine |
| Typed get/delete | Tự xử lý theo contract | Có implementation dùng lại |
| Query native | Chủ động toàn bộ | Có thể truyền QueryEngine riêng |
| Phù hợp | Store có query engine riêng hoặc semantics đặc biệt | Store có thao tác key/value cơ bản và dùng được QueryEngine |
| Công việc kiểm thử | Phải kiểm tra toàn bộ contract | Tập trung primitives, engine và tích hợp |

### Quy tắc lựa chọn

- Chọn **implements KeyValueAdapter** nếu adapter cần tự điều khiển toàn bộ việc thực thi query hoặc contract có semantics đặc biệt.
- Chọn **extends AbstractKeyValueAdapter** nếu chỉ cần ánh xạ các thao tác cơ bản xuống backend và có thể dùng QueryEngine.
- Nếu backend có thể được biểu diễn như Map theo keyspace, kiểm tra xem `KeySpaceStore` cùng `MapKeyValueAdapter` đã đáp ứng chưa. Đây có thể là đường triển khai ngắn hơn một adapter mới.
- Nếu chỉ cần thay đổi cách query, hãy xem xét custom QueryEngine trước khi viết lại toàn bộ KeyValueAdapter.

## 10. Kiểm thử adapter theo hợp đồng

Một adapter cần được kiểm thử độc lập với repository và qua KeyValueTemplate. Các nhóm test quan trọng:

| Nhóm | Trường hợp cần kiểm tra |
|---|---|
| Put/Get | Ghi rồi đọc lại cùng ID và keyspace |
| Put trả giá trị cũ | Ghi hai lần cùng key và xác nhận value trước đó |
| Delete | Xóa key tồn tại và key không tồn tại |
| Contains | Có key, không có key, keyspace rỗng |
| Keyspace | Cùng ID ở hai keyspace không xung đột |
| Count | Keyspace rỗng, có dữ liệu và sau khi xóa |
| Entries | Duyệt hết, đóng iterator và xử lý lỗi khi đọc |
| DeleteAllOf/Clear | Xóa đúng phạm vi và không giữ entry cũ |
| Query | Criteria, Sort, offset, limit và count nhất quán |
| Lifecycle | destroy đóng tài nguyên, không xóa dữ liệu bền vững ngoài ý muốn |
| Concurrency | Ghi đồng thời, ghi cùng ID và đọc khi đang cập nhật |

### Kiểm thử qua KeyValueTemplate

Sau khi test các primitive trực tiếp, hãy tạo KeyValueTemplate dùng adapter và kiểm tra luồng metadata:

~~~java
KeyValueOperations operations =
    new KeyValueTemplate(new MemoryKeyValueAdapter());

Product product = new Product("P-100", "Bàn phím");

operations.insert(product);

Product loaded = operations.findById("P-100", Product.class)
    .orElseThrow();

assertEquals("Bàn phím", loaded.getName());
~~~

Đoạn mã minh họa việc template dùng metadata entity để định vị keyspace và ID. Trong test thật, hãy dùng một adapter instance riêng hoặc dọn dữ liệu giữa các test để tránh phụ thuộc thứ tự chạy.

### Kiểm thử QueryEngine

Nếu adapter kế thừa AbstractKeyValueAdapter, cần kiểm tra ít nhất:

- Query không có kết quả trả iterable rỗng.
- Criteria trả đúng tập entity.
- Sort đúng hướng và đúng thuộc tính.
- Offset và rows chọn đúng đoạn kết quả.
- Count query bằng số phần tử find trả về.
- Các giá trị null và kiểu dữ liệu được xử lý theo semantics đã chọn.

Nếu dùng QueryEngine native, thêm test cho chuyển đổi query từ KeyValueQuery sang câu lệnh native và kiểm tra các điều kiện biên.

## 11. Những lỗi thường gặp

**Tự triển khai trực tiếp nhưng bỏ sót một phương thức của interface.** KeyValueAdapter có nhiều overload và kế thừa DisposableBean. Hãy đọc API theo phiên bản đang dùng và để compiler kiểm tra toàn bộ contract.

**Kế thừa AbstractKeyValueAdapter nhưng nghĩ rằng lớp cơ sở lưu dữ liệu.** Lớp cơ sở hỗ trợ query và một số thao tác typed; lớp con vẫn phải triển khai storage primitives.

**QueryEngine không tương thích với query được tạo.** Engine phải hiểu đúng criteria, sort và các thông tin trong KeyValueQuery.

**Không tách keyspace khi tạo key vật lý.** Hai loại entity có cùng ID có thể ghi đè nhau nếu adapter bỏ qua keyspace.

**Trả iterator nhưng không đóng cursor.** Tài nguyên backend có thể bị giữ lại sau khi caller duyệt xong.

**destroy xóa dữ liệu bền vững.** Cleanup vòng đời bean nên giải phóng client và resource, không đồng nghĩa xóa store.

**Giả định put luôn atomic theo nghiệp vụ.** Một thao tác put nguyên tử không tự làm cho chuỗi contains rồi put trở thành nguyên tử.

**Chuyển lỗi backend trực tiếp lên service.** Hãy dùng exception translation để tầng ứng dụng xử lý lỗi theo hợp đồng ổn định.

**Tự viết adapter khi KeySpaceStore đã đủ.** Nếu backend chỉ cần cung cấp Map theo keyspace, có thể tận dụng MapKeyValueAdapter thay vì triển khai lại toàn bộ contract.

## 12. Tự kiểm tra

1. KeyValueAdapter đóng vai trò gì giữa KeyValueTemplate và storage backend?
2. Vì sao implements trực tiếp KeyValueAdapter đòi hỏi nhiều code hơn?
3. AbstractKeyValueAdapter dùng QueryEngine để xử lý những thao tác nào?
4. Khi kế thừa AbstractKeyValueAdapter, lớp con vẫn cần triển khai những nhóm thao tác lưu trữ nào?
5. Vì sao QueryEngine phải tương thích với KeyValueQuery được tạo ra?
6. Khi nào nên dùng QueryEngine native thay cho engine mặc định?
7. Vì sao entries phải trả CloseableIterator?
8. destroy nên giải phóng những tài nguyên nào?
9. Khi nào có thể dùng KeySpaceStore cùng MapKeyValueAdapter thay cho adapter mới?
10. Vì sao contains rồi put không bảo đảm insert-if-absent dưới truy cập đồng thời?

**Gợi ý trả lời:** adapter che giấu API storage; triển khai trực tiếp phải tự làm cả query contract và lifecycle; AbstractKeyValueAdapter ủy quyền find/count qua QueryEngine và cung cấp typed get/delete; lớp con vẫn làm put/get/delete, contains, count, entries, getAllOf, clear/deleteAllOf và destroy; engine phải hiểu criteria/sort/limit; dùng engine native khi backend có query riêng; CloseableIterator cho phép đóng cursor; destroy đóng client/pool/executor; KeySpaceStore phù hợp khi backend có thể biểu diễn bằng Map theo keyspace; contains rồi put là hai thao tác có thể bị xen giữa bởi request khác.

## Tài liệu tham khảo

- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [QueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Template API – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)

## Kết luận

Implements KeyValueAdapter trực tiếp đem lại quyền kiểm soát toàn bộ contract, bao gồm query và lifecycle, nhưng đòi hỏi tự triển khai và kiểm thử nhiều thao tác hơn. Extends AbstractKeyValueAdapter giúp tái sử dụng QueryEngine cho find/count và các overload typed, để lớp con tập trung vào storage primitives. Hãy chọn theo khả năng truy vấn của backend, bảo đảm keyspace cùng ID được ánh xạ nhất quán, quản lý iterator và tài nguyên đúng vòng đời, rồi kiểm thử adapter qua cả contract thấp tầng lẫn KeyValueTemplate.

