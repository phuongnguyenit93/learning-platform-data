# Vai trò AbstractKeyValueAdapter và hợp đồng KeyValueAdapter

Spring Data KeyValue tách phần thao tác dữ liệu khỏi cách một kho lưu trữ thực hiện việc đọc và ghi. **KeyValueAdapter** là hợp đồng ở ranh giới lưu trữ: nó mô tả các thao tác trên một keyspace và ID mà **KeyValueTemplate** cần sử dụng. **AbstractKeyValueAdapter** cung cấp phần triển khai dùng chung, đặc biệt là việc ủy quyền truy vấn và đếm theo **QueryEngine**. Các adapter cụ thể như **MapKeyValueAdapter** hiện thực những thao tác còn gắn với backend.

Khi đọc kiến trúc này, cần phân biệt ba trách nhiệm:

- **Template và mapping context** xác định kiểu miền, ID và keyspace, sau đó gọi adapter.
- **Abstract adapter và query engine** cung cấp cách thực thi truy vấn chung trên dữ liệu của adapter.
- **Adapter cụ thể** ánh xạ các thao tác cơ bản vào Map, Redis hoặc một hệ thống lưu trữ khác.

Nhờ ranh giới đó, repository và service không cần biết dữ liệu nằm trong ConcurrentHashMap, một database hay một kho key/value từ xa.

## 1. Vị trí của adapter trong kiến trúc

Một luồng truy cập điển hình có dạng:

~~~text
Service / ứng dụng
       |
       v
ProductRepository hoặc KeyValueTemplate
       |
       v
KeyValueOperations
       |
       +---- MappingContext / KeySpaceResolver
       |        | xác định ID và keyspace
       |        v
       |    (keyspace, id)
       |
       v
KeyValueAdapter
       |
       v
Backend cụ thể
  Map / Redis / kho tùy biến
~~~

Repository là API theo kiểu miền. KeyValueTemplate cung cấp API thao tác ở mức template. Khi nhận một entity, template dùng metadata mapping để lấy ID và keyspace tương ứng rồi chuyển thao tác xuống KeyValueAdapter.

Adapter nhận keyspace và ID đã được xác định. Nó không cần tự phân tích annotation Id hoặc KeySpace trên từng lớp miền. Việc phân giải metadata thuộc tầng mapping; việc truy cập dữ liệu thuộc tầng adapter.

Ví dụ, với entity:

~~~java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
}
~~~

Khi template lưu Product có ID P-100, adapter nhận thông tin tương đương:

~~~java
put("P-100", product, "products");
~~~

Adapter chỉ cần thực hiện hợp đồng đó trên backend của mình.

## 2. KeyValueAdapter là hợp đồng truy cập lưu trữ

org.springframework.data.keyvalue.core.KeyValueAdapter là interface thống nhất truy cập kho key/value. Interface này kế thừa DisposableBean, nên adapter cũng có điểm móc vòng đời destroy() để giải phóng tài nguyên khi container hủy bean.

Hợp đồng có thể được chia thành các nhóm thao tác:

| Nhóm | Phương thức | Ý nghĩa |
|---|---|---|
| Ghi | put(id, item, keyspace) | Ghi đối tượng tại ID trong keyspace; trả về giá trị trước đó nếu có |
| Kiểm tra | contains(id, keyspace) | Kiểm tra ID có tồn tại trong keyspace |
| Đọc một bản ghi | get(id, keyspace) | Đọc giá trị; trả về null nếu không có |
| Xóa một bản ghi | delete(id, keyspace) | Xóa và trả về giá trị đã xóa; trả null nếu không tìm thấy |
| Đọc toàn bộ | getAllOf(keyspace) | Lấy các giá trị trong keyspace |
| Duyệt entry | entries(keyspace) | Duyệt các cặp ID và object bằng CloseableIterator |
| Xóa theo phạm vi | deleteAllOf(keyspace) | Xóa tất cả entry của một keyspace |
| Xóa toàn bộ | clear() | Xóa dữ liệu của tất cả keyspace |
| Đếm | count(keyspace) | Đếm entry trong keyspace |
| Truy vấn | find(query, keyspace) | Tìm các entry phù hợp query |
| Đếm theo truy vấn | count(query, keyspace) | Đếm các entry phù hợp query |
| Kiểm tra theo truy vấn | exists(query, keyspace) | Xác định query có ít nhất một kết quả |
| Vòng đời | destroy() | Giải phóng tài nguyên mà adapter sở hữu khi bean bị hủy |

Một số phương thức có overload nhận Class<T> để trả về kiểu cụ thể. Interface cũng có các phương thức mặc định như exists(query, keyspace), getAllOf(keyspace, type) và entries(keyspace, type).

Các tham số id và keyspace phải có giá trị. Với thao tác đọc hoặc xóa một ID không tồn tại, hợp đồng biểu diễn trường hợp không tìm thấy bằng null. Với getAllOf hoặc find không có kết quả, kết quả là collection/iterable rỗng.

### Phân biệt put và insert

Adapter chỉ định nghĩa thao tác lưu cơ bản là put. Nó không có phương thức insert riêng trong hợp đồng. Quy tắc insert và kiểm tra trùng khóa thuộc tầng KeyValueTemplate/KeyValueOperations, nơi có thể kiểm tra contains trước khi gọi put.

Vì vậy, put của adapter thường mang ngữ nghĩa đặt giá trị tại khóa và trả về giá trị cũ nếu có. Không nên tự suy ra rằng gọi trực tiếp adapter.put sẽ từ chối ID đã tồn tại.

## 3. Hợp đồng theo phạm vi keyspace và ID

Một bản ghi được định vị bằng cặp (keyspace, id). Cùng một ID có thể xuất hiện ở các keyspace khác nhau:

~~~text
products
└── P-100 -> Product

customers
└── P-100 -> Customer
~~~

Adapter phải giữ đúng phạm vi này trong mọi thao tác. get(P-100, products) không được trả về bản ghi Customer trong customers; deleteAllOf(products) không được xóa dữ liệu của keyspace khác.

Hãy xem keyspace là một phần của địa chỉ dữ liệu, không phải metadata tùy chọn có thể bỏ qua khi triển khai adapter. Nếu backend vật lý không có khái niệm keyspace, adapter có thể ánh xạ nó thành prefix, collection, bảng, partition hoặc namespace.

Ví dụ một backend dạng bảng có thể ánh xạ:

~~~text
keyspace  -> cột namespace
id        -> cột record_key
item      -> payload hoặc các cột dữ liệu
~~~

Backend dạng document có thể dùng một collection cho mỗi keyspace. Backend Redis có thể ghép keyspace và ID thành một key vật lý. Cách ánh xạ tùy adapter, nhưng phạm vi logic phải được giữ nguyên.

## 4. AbstractKeyValueAdapter cung cấp phần nào?

AbstractKeyValueAdapter là lớp cơ sở triển khai KeyValueAdapter. Nó giữ một QueryEngine để ủy quyền thực thi các thao tác find(query, keyspace) và count(query, keyspace). Nó cũng cung cấp các overload có kiểu cho get và delete, cùng các phương thức truy vấn có kiểu.

Lớp này không phải backend lưu trữ. Nó không quyết định dữ liệu được ghi xuống Map hay Redis. Các thao tác cơ bản như put, contains, get, delete, getAllOf, entries, deleteAllOf, clear và count(keyspace) vẫn cần được adapter cụ thể hiện thực.

Có thể tóm tắt ranh giới như sau:

| Thành phần | Trách nhiệm |
|---|---|
| KeyValueAdapter | Định nghĩa hợp đồng thao tác lưu trữ |
| AbstractKeyValueAdapter | Dùng QueryEngine cho query/count và cung cấp một số overload dùng chung |
| MapKeyValueAdapter | Thực hiện thao tác cơ bản bằng Map và kế thừa xử lý query từ lớp cơ sở |
| Adapter tùy biến | Ánh xạ hợp đồng vào backend riêng; có thể kế thừa lớp cơ sở để dùng lại query engine |

### QueryEngine trong lớp cơ sở

Constructor mặc định của AbstractKeyValueAdapter dùng query engine mặc định. Constructor nhận QueryEngine cho phép truyền engine khác; nếu truyền null, lớp cơ sở mặc định dùng SpelQueryEngine.

Lớp cơ sở cũng có constructor nhận SortAccessor<Comparator<?>> để cấu hình cách truy cập comparator phục vụ sắp xếp. Constructor này có từ Spring Data KeyValue 3.1.10.

QueryEngine chịu trách nhiệm đánh giá query trên dữ liệu của adapter. Adapter phải cung cấp các thao tác nền tảng để engine lấy và duyệt dữ liệu trong keyspace. Query engine và adapter cần tương thích với nhau: một engine chỉ có thể thực hiện những truy vấn mà nó hiểu và backend có thể cung cấp dữ liệu để xử lý.

## 5. MapKeyValueAdapter là một implementation cụ thể

MapKeyValueAdapter nằm trong package org.springframework.data.map và kế thừa AbstractKeyValueAdapter. Đây là implementation lưu dữ liệu bằng Map trong bộ nhớ.

Constructor mặc định sử dụng ConcurrentHashMap làm kiểu Map nền. Có thể truyền kiểu Map khác, một Map store có sẵn hoặc một KeySpaceStore. Adapter tổ chức dữ liệu theo từng keyspace; mỗi keyspace có một Map ánh xạ ID sang object:

~~~text
MapKeyValueAdapter
└── KeySpaceStore
    ├── "products"  -> Map<ID, Product>
    ├── "customers" -> Map<ID, Customer>
    └── "sessions"  -> Map<ID, Session>
~~~

Các thao tác cơ bản được ánh xạ vào Map:

| Hợp đồng | Hành vi Map tương ứng |
|---|---|
| put | map.put(id, item) |
| contains | map.containsKey(id) |
| get | map.get(id) |
| delete | map.remove(id) |
| getAllOf | Lấy các value của Map |
| entries | Duyệt các entry |
| count | Lấy kích thước Map |
| deleteAllOf | Xóa Map của một keyspace |
| clear | Xóa toàn bộ store |

MapKeyValueAdapter kế thừa phần query execution từ AbstractKeyValueAdapter; nó không cần tự viết lại toàn bộ logic SpEL query và count theo query.

### KeySpaceStore là điểm mở rộng của Map adapter

Từ Spring Data KeyValue 4.0, KeySpaceStore cung cấp một strategy interface để lấy Map cho một keyspace. Interface này có phương thức getKeySpace(String keyspace) và clear(). Nó cho phép tùy biến cách tạo hoặc lấy Map của từng keyspace.

Ví dụ, có thể tạo store mặc định:

~~~java
KeySpaceStore store = KeySpaceStore.create();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
~~~

Hoặc chọn kiểu Map cho từng keyspace:

~~~java
KeySpaceStore store = KeySpaceStore.of(ConcurrentHashMap.class);
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
~~~

KeySpaceStore có thể được dùng để nối Map adapter với một cấu trúc map-backed khác, ví dụ MapDB hoặc Infinispan. Tuy nhiên, khi store được triển khai cho nhiều luồng, cả đối tượng store và các Map mà nó trả về cần đáp ứng yêu cầu thread-safety tương ứng.

Không nên nhầm KeySpaceStore với KeyValueAdapter: KeySpaceStore chỉ cung cấp Map theo keyspace cho MapKeyValueAdapter; KeyValueAdapter là hợp đồng đầy đủ gồm đọc, ghi, xóa, đếm và truy vấn.

## 6. Ví dụ gọi adapter ở mức thấp

Trong ứng dụng thông thường, nên gọi KeyValueTemplate hoặc repository để metadata mapping được áp dụng nhất quán. Khi thật sự cần một thao tác đặc thù ở tầng adapter, KeyValueTemplate.execute(KeyValueCallback) cho phép thực hiện callback với adapter đang được cấu hình.

Ví dụ đếm trực tiếp số entry trong keyspace:

~~~java
long productCount = template.execute(
        adapter -> adapter.count("products")
);
~~~

Ví dụ duyệt các entry cần bảo đảm đóng iterator:

~~~java
template.execute(adapter -> {
    try (CloseableIterator<Map.Entry<Object, Object>> entries =
                 adapter.entries("products")) {
        while (entries.hasNext()) {
            Map.Entry<Object, Object> entry = entries.next();
            System.out.println(entry.getKey() + " -> " + entry.getValue());
        }
    }
    return null;
});
~~~

entries trả về CloseableIterator, vì adapter có thể dùng cursor hoặc tài nguyên cần giải phóng. Với Map adapter trong bộ nhớ, thao tác đóng thường đơn giản; với backend từ xa, việc đóng iterator có thể giải phóng cursor hoặc kết nối đang được giữ.

Đây là API mức thấp. Nếu chỉ cần tìm entity theo ID, lưu entity hoặc chạy query, hãy ưu tiên các phương thức KeyValueOperations như findById, insert, update, find, count hoặc repository tương ứng.

## 7. Mở rộng adapter cho backend riêng

Khi backend mới không phải Map, có thể triển khai trực tiếp KeyValueAdapter hoặc kế thừa AbstractKeyValueAdapter. Kế thừa lớp cơ sở thường hữu ích khi muốn dùng query engine chung của Spring Data KeyValue.

Một adapter tùy biến cần xác định rõ cách ánh xạ:

1. **Keyspace:** backend biểu diễn mỗi keyspace bằng collection, namespace, prefix hay partition nào?
2. **ID:** kiểu ID được chuyển thành khóa vật lý ra sao? Quy tắc so sánh và chuẩn hóa khóa là gì?
3. **Value:** object được giữ nguyên, chuyển đổi thành document, byte array hay một cấu trúc lưu trữ khác?
4. **Put:** ghi trùng ID có thay thế giá trị cũ không? Có hỗ trợ insert-if-absent riêng không?
5. **Get/delete:** không tìm thấy bản ghi được biểu diễn đúng bằng null theo hợp đồng?
6. **Entries/getAllOf:** có thể duyệt toàn bộ keyspace và đóng tài nguyên đúng cách không?
7. **Count/find:** dữ liệu có được cung cấp đủ để QueryEngine thực hiện query không? Có thể đẩy query xuống backend hay phải lọc ở tầng adapter?
8. **Lifecycle:** adapter có sở hữu client, cursor hoặc connection cần đóng trong destroy() không?

Ví dụ dưới đây chỉ minh họa một phần triển khai put; những phương thức còn lại trong hợp đồng vẫn phải được cài đặt:

~~~java
public final class ExampleKeyValueAdapter extends AbstractKeyValueAdapter {

    private final ExampleStore store;

    public ExampleKeyValueAdapter(
            ExampleStore store,
            QueryEngine<? extends KeyValueAdapter, ?, ?> queryEngine) {
        super(queryEngine);
        this.store = store;
    }

    @Override
    public Object put(Object id, Object item, String keyspace) {
        return store.put(keyspace, id, item);
    }
}
~~~

ExampleStore là abstraction giả định của backend riêng, không phải lớp thuộc Spring Data. Khi hoàn thiện adapter, cần triển khai các phương thức còn lại như contains, get, delete, getAllOf, entries, deleteAllOf, clear, count(keyspace) và destroy(). Nếu không kế thừa AbstractKeyValueAdapter, implementation phải tự cung cấp cả các phương thức query/count theo hợp đồng.

### Chọn query engine

Nếu backend hỗ trợ truy vấn riêng, có thể cung cấp QueryEngine phù hợp để tận dụng khả năng lọc hoặc sắp xếp ở phía backend. Nếu dùng SpelQueryEngine, cần bảo đảm adapter cung cấp dữ liệu và cách duyệt mà engine cần để đánh giá biểu thức.

Không nên thay query engine mà không kiểm tra QueryCreator đang tạo ra biểu thức nào. Với repository query derivation, query creator và query engine phải hiểu cùng một mô hình query; nếu không, method name có thể được phân tích thành query nhưng adapter không thực thi đúng được.

## 8. Những bảo đảm mà hợp đồng không tự cung cấp

KeyValueAdapter chuẩn hóa cách gọi, nhưng không tự áp đặt mọi đặc tính vận hành của backend. Khi viết adapter hoặc chọn adapter, cần đánh giá riêng:

- **Độ bền dữ liệu:** dữ liệu có còn sau khi tiến trình hoặc máy chủ khởi động lại không?
- **Transaction:** một chuỗi ghi/xóa có nguyên tử không?
- **Concurrency:** nhiều luồng hoặc nhiều instance ghi cùng ID được xử lý ra sao?
- **Uniqueness:** backend có ràng buộc duy nhất hoặc insert-if-absent nguyên tử không?
- **Consistency:** đọc sau ghi có thấy ngay giá trị mới không?
- **Query capability:** truy vấn được đẩy xuống backend hay phải quét toàn bộ keyspace?
- **Pagination và sorting:** được thực hiện ở backend hay trong bộ nhớ?
- **Resource lifecycle:** cursor và connection được đóng ở thời điểm nào?

Ví dụ, ConcurrentHashMap hỗ trợ thao tác Map đồng thời an toàn ở mức phương thức, nhưng điều đó không tự biến chuỗi contains(id) rồi put(id, value) thành thao tác insert nguyên tử. Tương tự, một adapter Redis hoặc database có thể tận dụng lệnh hoặc ràng buộc nguyên tử của backend, nhưng phải triển khai đúng semantics đó.

destroy() là điểm móc lifecycle theo DisposableBean. Adapter quản lý client hoặc tài nguyên riêng cần giải phóng chúng đúng lúc. Nếu client được chia sẻ và do bean khác quản lý, adapter không nên tự ý đóng tài nguyên mà nó không sở hữu.

Với MapKeyValueAdapter mặc định, dữ liệu nằm trong Map của tiến trình. Adapter không tự cung cấp ghi xuống đĩa, sao lưu, replication hoặc khôi phục sau khi JVM dừng. Một backend khác có thể cung cấp các đặc tính đó, nhưng chúng đến từ implementation và hệ thống lưu trữ, không phải từ hợp đồng KeyValueAdapter.

## 9. Kiểm thử hợp đồng adapter

Một adapter mới nên được kiểm thử theo hành vi của KeyValueAdapter, không chỉ theo việc ứng dụng khởi động được. Có thể tổ chức kiểm thử thành các nhóm:

| Nhóm kiểm thử | Ca kiểm thử cần có |
|---|---|
| Ghi và đọc | put rồi get trả đúng object |
| Ghi đè | put cùng ID trả về giá trị cũ và lưu giá trị mới theo semantics đã chọn |
| Tồn tại | contains đúng trước và sau khi ghi/xóa |
| Xóa | delete trả object đã xóa; ID không có trả null |
| Phạm vi keyspace | Cùng ID ở hai keyspace không ảnh hưởng nhau |
| Duyệt | getAllOf và entries chỉ trả entry của keyspace yêu cầu |
| Dọn dữ liệu | deleteAllOf chỉ xóa một keyspace; clear xóa toàn bộ |
| Đếm | count(keyspace) và count(query, keyspace) khớp dữ liệu |
| Query | find và exists trả đúng kết quả theo query engine |
| Lifecycle | destroy() giải phóng tài nguyên adapter sở hữu |
| Đồng thời | Ghi và đọc đồng thời đáp ứng bảo đảm mà adapter công bố |

Ví dụ kiểm thử đơn giản cho phần hợp đồng:

~~~java
@Test
void storesAndReadsValueWithinItsKeyspace() {
    adapter.put("P-100", product, "products");

    assertThat(adapter.contains("P-100", "products")).isTrue();
    assertThat(adapter.get("P-100", "products")).isSameAs(product);
}

@Test
void sameIdInDifferentKeyspacesIsIndependent() {
    adapter.put("42", product, "products");
    adapter.put("42", customer, "customers");

    assertThat(adapter.get("42", "products")).isSameAs(product);
    assertThat(adapter.get("42", "customers")).isSameAs(customer);
}
~~~

Đây là test minh họa cho adapter giữ object reference như Map. Adapter có serialization hoặc conversion có thể trả về object khác instance; khi đó nên so sánh nội dung thay vì dùng isSameAs.

Với entries, cần xác minh test đóng iterator ngay cả khi vòng lặp kết thúc sớm hoặc phát sinh exception. Với backend từ xa, có thể cần kiểm thử thêm timeout, lỗi kết nối và việc thu hồi cursor.

## 10. Các lỗi thiết kế adapter thường gặp

### Bỏ qua keyspace

Nếu adapter chỉ dùng ID làm khóa vật lý mà không đưa keyspace vào namespace, hai kiểu miền có cùng ID có thể ghi đè lẫn nhau. Hãy đưa keyspace vào địa chỉ vật lý hoặc tổ chức backend thành vùng riêng.

### Nhầm put với insert

KeyValueAdapter.put là thao tác ghi giá trị và trả về giá trị cũ nếu có. Chính sách từ chối ID trùng thuộc tầng operation hoặc backend-specific method. Không nên tự đổi semantics của put mà không bảo đảm tương thích với template.

### Triển khai find/count không nhất quán

Nếu find dùng query engine nhưng count dùng một quy tắc lọc khác, số lượng và danh sách kết quả có thể không khớp. Khi kế thừa AbstractKeyValueAdapter, dùng cùng query engine cho cả hai thao tác.

### Trả null thay vì iterable rỗng

Với get hoặc delete, null biểu thị không có bản ghi. Với getAllOf và find, nên trả iterable/collection rỗng khi không có kết quả, theo hợp đồng API.

### Không đóng iterator

Một iterator trên backend có cursor hoặc connection cần được đóng. Trả CloseableIterator mà không quản lý lifecycle sẽ gây rò rỉ tài nguyên khi caller duyệt nhiều keyspace hoặc dừng giữa chừng.

### Dùng Map an toàn luồng nhưng giả định transaction

Thread-safe ở mức một thao tác không đồng nghĩa nhiều thao tác liên tiếp là nguyên tử. Hãy mô tả và kiểm thử đúng mức bảo đảm concurrency của backend.

### Để adapter phụ thuộc entity cụ thể

Adapter nên làm việc với ID, keyspace và object theo hợp đồng chung. Logic đặc thù như Product, Customer hoặc quy tắc nghiệp vụ nên nằm ở tầng miền, template hoặc query mapping, trừ khi adapter thực sự cần một converter theo kiểu.

## 11. Checklist khi triển khai hoặc chọn adapter

- [ ] Adapter tuân thủ đầy đủ phương thức của KeyValueAdapter.
- [ ] Mọi thao tác đều giữ đúng phạm vi (keyspace, id).
- [ ] put, get, contains và delete thống nhất semantics.
- [ ] Không tìm thấy bản ghi được biểu diễn đúng theo hợp đồng.
- [ ] getAllOf, entries, find và count không trả kết quả sai phạm vi.
- [ ] Query engine tương thích với query creator và dữ liệu backend.
- [ ] Sorting, paging và chi phí query đã được đánh giá.
- [ ] Thread-safety và uniqueness được xác định rõ.
- [ ] Transaction và durability được xác minh theo backend.
- [ ] CloseableIterator và destroy() quản lý tài nguyên đúng vòng đời.
- [ ] Có bộ kiểm thử contract bao gồm keyspace trùng ID và thao tác dọn dữ liệu.

## 12. Bài tập tự kiểm tra

1. KeyValueAdapter nằm ở tầng nào trong luồng từ repository tới backend?
2. Vì sao KeyValueAdapter nhận cả id và keyspace trong các thao tác cơ bản?
3. AbstractKeyValueAdapter giúp adapter mới tránh phải tự triển khai phần nào?
4. Nếu constructor của AbstractKeyValueAdapter nhận query engine là null, engine mặc định nào được sử dụng?
5. MapKeyValueAdapter khác KeySpaceStore ở trách nhiệm nào?
6. Vì sao KeySpaceStore không thể thay thế toàn bộ hợp đồng KeyValueAdapter?
7. Vì sao một ConcurrentHashMap không đủ để bảo đảm thao tác tạo mới duy nhất khi code gọi contains rồi put?
8. Khi backend trả về cursor cho entries, ai cần đóng iterator và tại sao?
9. Nếu find và count(query, keyspace) sử dụng hai cách đánh giá điều kiện khác nhau, có thể xảy ra vấn đề gì?

**Gợi ý:** Với mỗi phương thức, hãy xác định dữ liệu đầu vào, phạm vi keyspace, kết quả khi có và không có entry, rồi chỉ ra thành phần chịu trách nhiệm thực hiện nó: template, abstract adapter, query engine hay backend adapter.

## Tài liệu tham khảo

- [Spring Data KeyValue 4.1 – KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue 4.1 – AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [Spring Data KeyValue 4.1 – MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue 4.1 – KeySpaceStore API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/KeySpaceStore.html)
- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
