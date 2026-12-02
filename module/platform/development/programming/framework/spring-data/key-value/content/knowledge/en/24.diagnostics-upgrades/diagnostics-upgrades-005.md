# Lỗi đường dẫn thuộc tính, toán tử và kiểu tham số truy vấn

Truy vấn Spring Data KeyValue thường được xây dựng từ tên phương thức repository hoặc từ một `KeyValueQuery`. Khi truy vấn không chạy đúng, nguyên nhân thường thuộc một trong ba nhóm: đường dẫn thuộc tính không khớp với entity, toán tử không phù hợp với kiểu dữ liệu hoặc query engine, hoặc kiểu tham số không tương thích với thuộc tính được so sánh.

Để chẩn đoán chính xác, cần phân biệt hai đường xử lý. Repository phân tích tên phương thức thành property path và predicate rồi tạo `KeyValueQuery`. `KeyValueTemplate` nhận criteria của `KeyValueQuery` trực tiếp. Với Map adapter mặc định, query và sort thường được thực thi bởi `SpelQueryEngine`; SpEL cần getter và setter cho những thuộc tính được truy vấn hoặc sắp xếp. Adapter khác có thể dùng `QueryEngine` riêng, vì vậy không nên mặc định mọi cú pháp hoặc toán tử đều được hỗ trợ giống nhau.

## 1. Xác định truy vấn đang chạy qua đường nào

Spring Data KeyValue có hai cách thường gặp để tạo điều kiện truy vấn:

| Cách truy vấn | Ví dụ | Thành phần xử lý |
| --- | --- | --- |
| Derived query từ repository | `findByReferenceAndTotalCentsGreaterThanEqual(...)` | Repository parser phân tích `PartTree`, property path và tham số, sau đó query creator tạo `KeyValueQuery`. |
| Criteria trực tiếp qua template | `new KeyValueQuery<>("totalCents >= 10000")` | `KeyValueTemplate` chuyển query cho `QueryEngine` mà adapter đăng ký. Map adapter mặc định sử dụng SpEL query engine. |

Một lỗi ở tên phương thức thường xuất hiện khi Spring khởi tạo repository, vì framework phải phân tích property path và tạo query. Một lỗi trong biểu thức SpEL có thể chỉ xuất hiện khi ứng dụng thực thi query và engine đánh giá biểu thức trên entity. Phân biệt thời điểm lỗi giúp khoanh vùng nhanh hơn.

## 2. Mô hình entity dùng trong ví dụ

Các ví dụ dùng `Purchase` có thuộc tính số, thời gian, enum và một đường dẫn lồng nhau qua `Customer` và `Address`:

```java
import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("purchases")
public class Purchase {

    @Id
    private String id;

    private Customer customer;
    private PurchaseStatus status;
    private Integer totalCents;
    private BigDecimal discount;
    private Instant createdAt;
    private String reference;

    protected Purchase() {
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public Customer getCustomer() { return customer; }
    public void setCustomer(Customer customer) { this.customer = customer; }
    public PurchaseStatus getStatus() { return status; }
    public void setStatus(PurchaseStatus status) { this.status = status; }
    public Integer getTotalCents() { return totalCents; }
    public void setTotalCents(Integer totalCents) { this.totalCents = totalCents; }
    public BigDecimal getDiscount() { return discount; }
    public void setDiscount(BigDecimal discount) { this.discount = discount; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant createdAt) { this.createdAt = createdAt; }
    public String getReference() { return reference; }
    public void setReference(String reference) { this.reference = reference; }
}
```

```java
public class Customer {

    private Address address;

    public Address getAddress() { return address; }
    public void setAddress(Address address) { this.address = address; }
}

public class Address {

    private String postalCode;

    public String getPostalCode() { return postalCode; }
    public void setPostalCode(String postalCode) { this.postalCode = postalCode; }
}

public enum PurchaseStatus {
    NEW,
    PAID,
    CANCELLED
}
```

Các getter/setter được viết tường minh để property accessor và SpEL có thể đọc/ghi các thuộc tính. Trong code thực tế, có thể dùng Lombok hoặc record nếu mapping/query engine của ứng dụng hỗ trợ đúng mô hình đó; khi dùng SpEL query/sort theo tài liệu KeyValue, hãy xác nhận accessor mà engine yêu cầu.

## 3. Lỗi property path: tên trong query không tồn tại trên entity

Tên sau `By` phải ánh xạ được tới property của domain type. Ví dụ repository khai báo:

```java
List<Purchase> findByTotalAmountGreaterThan(Integer amount);
```

nhưng entity chỉ có `totalCents`, không có `totalAmount`. Spring Data không thể tạo property path hợp lệ. Hãy so sánh tên phương thức với tên property Java, không so sánh với tên cột SQL, nhãn JSON hoặc tên hiển thị trong giao diện.

Repository đúng với entity mẫu:

```java
import java.time.Instant;
import java.util.Collection;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface PurchaseRepository extends CrudRepository<Purchase, String> {

    List<Purchase> findByTotalCentsGreaterThanEqual(Integer minimumCents);

    List<Purchase> findByStatusAndCreatedAtAfter(
            PurchaseStatus status,
            Instant createdAfter);

    List<Purchase> findByCreatedAtBetween(Instant start, Instant end);

    List<Purchase> findByCustomer_Address_PostalCode(String postalCode);

    List<Purchase> findByStatusIn(Collection<PurchaseStatus> statuses);
}
```

Nếu tên property sai, hãy sửa tên phương thức hoặc sửa mô hình entity theo đúng domain. Không thêm property giả chỉ để làm cho parser chấp nhận tên truy vấn.

## 4. Đường dẫn lồng nhau và sự mơ hồ của camel case

Spring Data có thể phân tích property path lồng nhau từ tên camel case. Ví dụ `findByCustomerAddressPostalCode(...)` có thể được hiểu là `customer.address.postalCode`. Thuật toán ưu tiên thử tên property dài trước; nếu entity có property trực tiếp tên `customerAddress`, parser có thể chọn đường phân tách khác với ý định.

Giả sử entity có cả hai cấu trúc:

```java
class Purchase {
    private Customer customer;
    private String customerAddress;
    // getters/setters
}
```

Khi tên ghép có thể bị hiểu nhầm, dùng dấu gạch dưới `_` để chỉ rõ ranh giới property:

```java
List<Purchase> findByCustomer_Address_PostalCode(String postalCode);
```

Đường dẫn trên thể hiện `customer.address.postalCode`. Dấu `_` là ký hiệu phân tách dành riêng trong property expression; nên dùng tên field theo camel case chuẩn và tránh đặt underscore tùy tiện trong tên property.

Một số quy tắc cần nhớ:

- Parser tìm property trực tiếp trước khi thử tách thành nhiều đoạn nested path.
- Có thể dùng `_` để khóa ranh giới traversal khi có tên property mơ hồ.
- Property ở mỗi đoạn phải tồn tại trên kiểu của đoạn trước. `customer.address.postalCode` yêu cầu `Purchase.customer`, `Customer.address` và `Address.postalCode` đều hợp lệ.
- Kiểu property trung gian phải có thể được truy cập theo mapping/accessor mà query engine sử dụng.

## 5. Phân biệt `findById` với property có tên `id`

`findById(ID)` là phương thức dành riêng kế thừa từ `CrudRepository`. Nó luôn tìm theo property được đánh dấu `@Id`, kể cả khi property định danh có tên khác `id`.

Ví dụ:

```java
class Purchase {

    @Id
    private String purchaseKey;

    private String id;
    // getters/setters
}
```

Trong trường hợp này:

```java
Optional<Purchase> findById(String value);
```

tham chiếu `purchaseKey`, không phải property `id`. Nếu cần query property `id` thông thường, hãy đặt một token mô tả giữa subject và `By` để tránh chữ ký dành riêng:

```java
Optional<Purchase> findPurchaseById(String id);
```

Quy tắc tương tự áp dụng cho các phương thức dành riêng như `existsById` và `deleteById`. Khi query theo định danh, ưu tiên phương thức repository có sẵn. Khi query theo property khác tình cờ tên `id`, dùng tên phương thức derived query không va chạm.

## 6. Kiểm tra getter/setter khi dùng SpEL

Tài liệu Spring Data KeyValue yêu cầu getter và setter hiện diện cho các property được query bằng SpEL. Sorting bằng `SpelPropertyComparator` cũng cần getter/setter cho property được sắp xếp.

Ví dụ class chỉ có field private:

```java
class Purchase {
    private Integer totalCents;
}
```

có thể không đáp ứng yêu cầu accessor của SpEL query/sort. Hãy cung cấp JavaBean accessors:

```java
public Integer getTotalCents() {
    return totalCents;
}

public void setTotalCents(Integer totalCents) {
    this.totalCents = totalCents;
}
```

Khi query một nested path, kiểm tra accessor ở từng đoạn. Với `customer.address.postalCode`, cần accessor cho `customer`, `address` và `postalCode`. Getter trả về `null` cũng cần được tính đến; truy cập tiếp một property trên object null có thể làm biểu thức thất bại khi thực thi.

## 7. Phân biệt toán tử trong tên repository với toán tử SpEL

Hai cách truy vấn dùng hai cách viết khác nhau:

| Ý định | Derived query method | SpEL trong `KeyValueQuery` |
| --- | --- | --- |
| Bằng | `findByReference(reference)` | `reference == 'INV-1'` |
| Khác | `findByReferenceNot(reference)` | `reference != 'INV-1'` |
| Lớn hơn | `findByTotalCentsGreaterThan(value)` | `totalCents > 10000` |
| Lớn hơn hoặc bằng | `findByTotalCentsGreaterThanEqual(value)` | `totalCents >= 10000` |
| Nhỏ hơn | `findByTotalCentsLessThan(value)` | `totalCents < 50000` |
| Khoảng | `findByCreatedAtBetween(start, end)` | `createdAt between {T(java.time.Instant).parse('2026-01-01T00:00:00Z'), T(java.time.Instant).parse('2026-02-01T00:00:00Z')}` |
| Kết hợp điều kiện | `findByReferenceAndTotalCentsGreaterThan(...)` | `reference == 'INV-1' and totalCents > 10000` |
| Một trong tập giá trị | `findByReferenceIn(references)` | `reference in {'INV-1', 'INV-2'}` |

Derived query dùng keyword trong tên phương thức, còn `KeyValueQuery<String>` dùng biểu thức SpEL. Không đặt keyword `GreaterThan` hoặc `Containing` trực tiếp vào chuỗi SpEL rồi kỳ vọng parser hiểu chúng như tên repository.

Danh sách keyword của Spring Data Commons gồm các nhóm như `And`, `Or`, `Between`, `GreaterThan`, `LessThan`, `In`, `IsNull`, `Containing`, `StartingWith`, `IgnoreCase` và `OrderBy`. Đây là danh sách keyword chung; tài liệu lưu ý khả năng hỗ trợ chính xác còn phụ thuộc store và query creator. Hãy xác nhận capability của adapter đang sử dụng trước khi dựa vào một keyword nâng cao.

## 8. Chọn toán tử phù hợp với kiểu property

Toán tử phải có ý nghĩa đối với kiểu dữ liệu được so sánh:

| Kiểu property | Toán tử thường phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| `String` | `Equals`, `Containing`, `StartingWith`, `EndingWith`, `Like`, `IgnoreCase` | Quy tắc hoa/thường, chuỗi rỗng, ký tự wildcard và capability của store. |
| `Integer`, `Long`, `BigDecimal` | `GreaterThan`, `LessThan`, `Between` | Kiểu tham số cùng miền số; tránh so sánh tiền tệ bằng `double`. |
| `Instant`, `LocalDate`, `LocalDateTime` | `Before`, `After`, `Between` | Dùng cùng loại thời gian và thống nhất múi giờ/độ chính xác. |
| `Boolean` | `True`, `False`, `Is` | Phân biệt `false` với `null`. |
| `Enum` | `Is`, `In`, `Not` | Truyền enum đúng kiểu; không tự giả định enum có thể so sánh với tên String. |
| Property đơn và tham số collection; hoặc property là collection | `In`, `NotIn`; `IsEmpty`, `IsNotEmpty` | Với `In`, kiểu phần tử của tham số phải tương thích với property. `IsEmpty`/`IsNotEmpty` áp dụng cho property collection. |

SpEL hỗ trợ toán tử quan hệ `==`, `!=`, `<`, `<=`, `>`, `>=` cho `Number` và kiểu triển khai `Comparable`. Các toán tử văn bản `eq`, `ne`, `lt`, `le`, `gt`, `ge` là dạng tương đương. SpEL cũng hỗ trợ logic `and`, `or`, `not`, `between` và `matches`. Tuy nhiên, biểu thức chỉ chạy đúng khi kiểu thực tế của hai vế có thể so sánh theo semantics của SpEL.

Với giá trị null, hãy dùng predicate tường minh `IsNull`/`IsNotNull` hoặc `property == null`. Đừng dùng `property > null` để diễn đạt “có giá trị”; quy tắc so sánh null của SpEL không đồng nghĩa với kiểm tra null theo nghiệp vụ.

## 9. Kiểu tham số phải khớp với kiểu property

Khai báo kiểu tham số sát với kiểu property giúp tránh so sánh ngoài ý muốn. Ví dụ entity có `Integer totalCents` thì repository nên nhận `Integer` hoặc kiểu số tương thích đã được kiểm chứng:

```java
List<Purchase> findByTotalCentsGreaterThanEqual(Integer minimumCents);
```

Tránh khai báo tham số là `String` chỉ vì giá trị đến từ HTTP query parameter. Hãy chuyển đổi/validate tại boundary trước khi gọi repository:

```java
public List<Purchase> findAtLeast(String rawMinimum) {
    int minimum;
    try {
        minimum = Integer.parseInt(rawMinimum);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("minimum must be an integer", ex);
    }

    return purchases.findByTotalCentsGreaterThanEqual(minimum);
}
```

Những cặp kiểu thường gây lỗi hoặc kết quả sai:

- `Integer` property nhưng truyền chuỗi như `"10000"`.
- `Instant` property nhưng truyền `LocalDate` hoặc chuỗi ngày chưa parse.
- `BigDecimal` property nhưng truyền `double`, làm mất độ chính xác thập phân.
- `PurchaseStatus` property nhưng truyền `String` như `"PAID"`.
- `Collection<PurchaseStatus>` property/parameter nhưng truyền collection raw hoặc collection chứa String.
- So sánh hai object không triển khai `Comparable` bằng toán tử `<`/`>`.

Spring Expression Language có cơ chế chuyển đổi kiểu trong một số ngữ cảnh, nhưng không nên dựa vào coercion ngầm để thay thế việc khai báo đúng kiểu. Query creator, evaluation context và adapter có thể ảnh hưởng cách giá trị được xử lý. Dùng cùng kiểu domain rõ ràng là cách dễ dự đoán nhất.

## 10. Đếm đúng số tham số của từng predicate

Mỗi predicate tiêu thụ số tham số theo loại toán tử:

| Predicate | Số tham số | Ví dụ |
| --- | ---: | --- |
| `Status` hoặc `StatusIs` | 1 | `findByStatus(PurchaseStatus status)` |
| `TotalCentsGreaterThan` | 1 | `findByTotalCentsGreaterThan(Integer value)` |
| `CreatedAtBetween` | 2 | `findByCreatedAtBetween(Instant start, Instant end)` |
| `StatusIn` | 1 collection/array | `findByStatusIn(Collection<PurchaseStatus> statuses)` |
| `StatusIsNull` | 0 | `findByStatusIsNull()` |
| `ArchivedTrue` | 0 | `findByArchivedTrue()` |

Với `Between`, hai tham số phải cùng tương thích với kiểu property và theo đúng thứ tự cận dưới/cận trên. Với `In`, tham số là tập các giá trị có kiểu phần tử phù hợp. Với `IsNull`, `IsNotNull`, `True` và `False`, không truyền thêm một tham số giả.

Ví dụ:

```java
List<Purchase> findByCreatedAtBetween(Instant start, Instant end);

List<Purchase> findByStatusIn(Collection<PurchaseStatus> statuses);

List<Purchase> findByReferenceIsNull();

List<Purchase> findByTotalCentsGreaterThanAndStatus(
        Integer minimumCents,
        PurchaseStatus status);
```

Nếu thứ tự tham số không khớp với thứ tự predicate trong tên phương thức, query có thể nhận giá trị sai dù ứng dụng vẫn biên dịch. Đặt tên biến theo property và dùng kiểu cụ thể để code review dễ nhận ra nhầm lẫn.

## 11. Phân biệt kiểu thời gian và ranh giới khoảng

Với thời gian, chọn một kiểu domain rõ ràng. Nếu entity dùng `Instant createdAt`, repository cũng nên nhận `Instant`:

```java
List<Purchase> findByCreatedAtAfter(Instant createdAfter);

List<Purchase> findByCreatedAtBetween(Instant startInclusive, Instant endInclusive);
```

Không truyền trực tiếp chuỗi ISO từ HTTP vào repository. Parse chuỗi thành `Instant` tại controller/service boundary và xử lý lỗi định dạng ở đó.

Ngoài kiểu, cần thống nhất semantics biên khoảng. `Between` thường bao gồm hai đầu theo predicate được tạo; hãy kiểm tra semantics của query creator/backend đang dùng. Nếu nghiệp vụ yêu cầu khoảng nửa mở `[start, end)`, hãy dùng hai điều kiện rõ ràng:

```java
List<Purchase> findByCreatedAtGreaterThanEqualAndCreatedAtLessThan(
        Instant startInclusive,
        Instant endExclusive);
```

Kiểu `Instant` lưu thời điểm tuyệt đối. Nếu domain cần ngày theo múi giờ địa phương, chuyển thành `Instant` theo `ZoneId` đã chọn trước khi query hoặc lưu một kiểu ngày phù hợp với nghiệp vụ.

## 12. `IgnoreCase` chỉ phù hợp với thuộc tính có ngữ nghĩa chuỗi

Ví dụ hợp lệ về mặt ý định:

```java
List<Purchase> findByReferenceContainingIgnoreCase(String fragment);
```

Không dùng `IgnoreCase` cho enum, số, Boolean hoặc timestamp. Với chuỗi, cũng cần xác định việc bỏ qua hoa/thường có được query creator/adapter hỗ trợ hay không. Nếu kết quả phụ thuộc collation hoặc locale, kiểm thử với dữ liệu thực tế như `i`, `I`, ký tự có dấu và chuỗi Unicode.

Nếu chỉ cần so sánh chính xác, dùng equality và chuẩn hóa giá trị tại thời điểm ghi theo quy tắc domain. Không tự chuyển tất cả chuỗi thành chữ thường nếu dữ liệu cần giữ nguyên dạng hiển thị hoặc có quy tắc locale riêng.

## 13. Dùng `KeyValueQuery` với SpEL đúng cú pháp

Khi dùng template trực tiếp, Map adapter mặc định sử dụng SpEL expression. Ví dụ lọc purchase có mã tham chiếu và tổng tiền từ 10.000 cents:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>(
        "reference != null and totalCents >= 10000")
        .orderBy(Sort.by(Sort.Order.desc("createdAt")));

Iterable<Purchase> result = keyValues.find(query, Purchase.class);
```

Các chuỗi literal trong SpEL dùng dấu nháy đơn. Các property phải đúng tên JavaBean và có accessor. Khi sort bằng SpEL, property trong `Sort` cũng phải hợp lệ và có getter/setter.

Không nối trực tiếp input tùy ý của người dùng vào biểu thức SpEL. Nếu criteria đến từ request, validate giá trị theo kiểu domain, whitelist trường/operator được phép và cân nhắc derived query hoặc một query engine có cơ chế bind giá trị an toàn. Không cho client tự gửi nguyên biểu thức SpEL để thực thi trên entity.

## 14. Lỗi khi dùng toán tử trên sai kiểu

Một vài ví dụ sai thường gặp:

```java
// totalCents là Integer nhưng tham số lại là String.
List<Purchase> findByTotalCentsGreaterThan(String minimum);

// createdAt là Instant nhưng tham số là LocalDate.
List<Purchase> findByCreatedAtAfter(LocalDate date);

// status là PurchaseStatus nhưng tham số là String.
List<Purchase> findByStatus(String status);
```

Hãy sửa chữ ký để đồng nhất với model:

```java
List<Purchase> findByTotalCentsGreaterThan(Integer minimum);

List<Purchase> findByCreatedAtAfter(Instant createdAfter);

List<Purchase> findByStatus(PurchaseStatus status);
```

Với toán tử `GreaterThan`, `LessThan`, `Between` hoặc sorting, property nên có kiểu số hoặc kiểu so sánh được theo semantics mà engine hỗ trợ. Với `Containing`, `StartingWith`, `Like` và `IgnoreCase`, property nên là chuỗi. Với `In`, kiểu phần tử trong collection phải tương thích với property.

## 15. Chẩn đoán theo thời điểm và loại lỗi

| Triệu chứng | Nhóm nguyên nhân | Nơi kiểm tra đầu tiên |
| --- | --- | --- |
| Application context không khởi động, repository bean không tạo được | Tên property hoặc method predicate không phân tích được | `PropertyReferenceException`, `QueryCreationException`, tên property và đường dẫn nested. |
| Query chạy rồi ném lỗi SpEL | Getter/setter thiếu, nested object null, expression sai cú pháp hoặc toán tử không áp dụng được | `SpelEvaluationException`, expression, property accessor và kiểu hai vế. |
| Query không lỗi nhưng trả danh sách rỗng | Property hợp lệ nhưng dữ liệu/kiểu/giá trị so sánh không khớp | Kiểu entity thực tế, giá trị tham số, enum, case, null và dữ liệu đã lưu. |
| Sort thất bại | Tên property sort sai hoặc property không truy cập được | `Sort.by(...)`, getter/setter và nested path. |
| Chỉ lỗi khi truyền một số tham số nhất định | Tham số không tương thích hoặc sai thứ tự | Chữ ký repository, thứ tự predicate và kiểu runtime của argument. |
| `Between` trả kết quả thiếu/thừa ở ranh giới | Hiểu nhầm semantics inclusive/exclusive hoặc precision | Kiểu thời gian/số, hai cận và quy tắc nghiệp vụ. |

`PropertyReferenceException` là exception Spring Data dùng khi tạo `PropertyPath` không thành công. Trong quá trình tạo repository, lỗi này có thể được bọc trong exception tạo query/repository. Khi lỗi chỉ xuất hiện lúc chạy query, đọc root cause để phân biệt lỗi SpEL, lỗi truy cập property hay lỗi backend. Không chỉ dựa vào message ngoài cùng.

## 16. Quy trình kiểm tra một truy vấn bị lỗi

Thực hiện theo thứ tự sau để tránh sửa nhầm nhiều thành phần cùng lúc:

1. **Xác định đường query:** repository derived method hay `KeyValueTemplate` với `KeyValueQuery`.
2. **Đọc entity:** xác nhận property Java, kiểu khai báo, getter/setter, `@Id` và nested object.
3. **Đọc property path:** tách tên method sau `By`, xác định từng đoạn và dùng `_` nếu đường dẫn mơ hồ.
4. **Đọc toán tử:** xác định predicate keyword của repository hay toán tử SpEL; kiểm tra adapter/query creator hỗ trợ.
5. **Đối chiếu tham số:** đếm số tham số theo predicate, kiểm tra thứ tự và kiểu compile-time/runtime.
6. **Kiểm tra null và ranh giới:** đặc biệt với nested path, `Between`, thời gian và `IgnoreCase`.
7. **Tạo test nhỏ:** một entity khớp, một entity không khớp và các giá trị ở ranh giới.
8. **Đọc root cause:** nếu lỗi còn tồn tại, lấy exception gốc và query cụ thể đã được tạo.

## 17. Kiểm thử property path, toán tử và kiểu tham số

Nên có repository test cho từng nhóm property và operator. Ví dụ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class PurchaseRepositoryQueryTest {

    @Autowired
    PurchaseRepository purchases;

    @Autowired
    KeyValueOperations keyValues;

    @Test
    void resolvesNestedPropertyPath() {
        Purchase saved = savePurchase(
                "700000", 25000, PurchaseStatus.PAID,
                Instant.parse("2026-01-15T12:00:00Z"));

        List<Purchase> result =
                purchases.findByCustomer_Address_PostalCode("700000");

        assertThat(result).extracting(Purchase::getId).contains(saved.getId());
    }

    @Test
    void comparesNumericPropertyUsingCompatibleParameterType() {
        Purchase saved = savePurchase(
                "700000", 25000, PurchaseStatus.PAID,
                Instant.parse("2026-01-15T12:00:00Z"));

        List<Purchase> result = purchases.findByTotalCentsGreaterThanEqual(20000);

        assertThat(result).extracting(Purchase::getId).contains(saved.getId());
    }

    @Test
    void appliesTemporalRangeWithInstantArguments() {
        Instant start = Instant.parse("2026-01-01T00:00:00Z");
        Instant end = Instant.parse("2026-02-01T00:00:00Z");

        Purchase saved = savePurchase(
                "700000", 15000, PurchaseStatus.NEW,
                Instant.parse("2026-01-15T12:00:00Z"));

        assertThat(purchases.findByCreatedAtBetween(start, end))
                .extracting(Purchase::getId)
                .contains(saved.getId());
    }

    private Purchase savePurchase(
            String postalCode,
            Integer totalCents,
            PurchaseStatus status,
            Instant createdAt) {

        Address address = new Address();
        address.setPostalCode(postalCode);

        Customer customer = new Customer();
        customer.setAddress(address);

        Purchase purchase = new Purchase();
        purchase.setCustomer(customer);
        purchase.setStatus(status);
        purchase.setTotalCents(totalCents);
        purchase.setCreatedAt(createdAt);
        purchase.setReference("INV-TEST");

        return keyValues.insert(purchase);
    }
}
```

Helper tạo object graph đầy đủ và để `KeyValueOperations.insert` cấp ID cho entity mới. Không để nested property null khi test đường dẫn sâu. Dùng store riêng hoặc xóa dữ liệu giữa test để kết quả không phụ thuộc thứ tự thực thi.

Ngoài happy path, bổ sung test cho property path sai (xác nhận context/repository creation thất bại), nested property null, sai kiểu tham số, `Between` với cận bằng nhau, collection `In` rỗng và chuỗi khác biệt hoa/thường. Với lỗi khởi tạo repository, có thể kiểm tra cấu hình trong context test riêng để không làm hỏng context của các test khác.

## 18. Bảng tra cứu nhanh

| Vấn đề | Cách sửa ưu tiên |
| --- | --- |
| `No property ... found` | So sánh tên method với Java property; kiểm tra nested path và dấu `_`. |
| Method query theo nhầm `id` | Kiểm tra `@Id` và reserved method `findById`; đặt descriptive token nếu cần property `id` khác. |
| SpEL không đọc được field | Cung cấp getter/setter cho property được query/sort. |
| `GreaterThan` trên String hoặc object không comparable | Chọn toán tử phù hợp hoặc đổi model/kiểu dữ liệu theo domain. |
| `Between` sai kết quả | Dùng hai tham số cùng kiểu và xác định rõ ranh giới khoảng. |
| Enum query trả rỗng | Truyền enum cùng kiểu với property, kiểm tra mapping và giá trị enum đã lưu. |
| Date query không khớp | Parse sang cùng kiểu `Instant`/`LocalDate`/`LocalDateTime`, thống nhất timezone. |
| `IgnoreCase` không hoạt động | Xác nhận property là String và adapter/query creator hỗ trợ modifier. |
| Query SpEL lỗi khi có input đặc biệt | Không ghép input tùy ý vào expression; validate/whitelist hoặc dùng derived query. |

## 19. Checklist trước khi phát hành truy vấn

- Property trong query tồn tại trên entity và đúng tên Java.
- Nested path đã được xác nhận từng đoạn; dùng `_` khi có mơ hồ.
- Phân biệt reserved `findById` với derived query theo property tên `id`.
- Property SpEL có getter/setter và nested object được xử lý null phù hợp.
- Toán tử thuộc đúng cú pháp: derived keyword hoặc SpEL operator.
- Toán tử được query creator/adapter hỗ trợ.
- Kiểu tham số tương thích với kiểu property và đúng thứ tự.
- `Between`, `In`, `IgnoreCase` và null predicate có semantics rõ ràng.
- Property dùng sorting tồn tại và có thể được truy cập.
- Test bao gồm trường hợp khớp, không khớp, null và giá trị biên.

Lỗi truy vấn thường dễ sửa khi tách riêng ba lớp: property path có phân giải đúng không, toán tử có hợp với property và query engine không, và tham số có đúng kiểu/đúng vị trí không. Với Spring Data KeyValue, cũng cần nhớ repository derived query và SpEL `KeyValueQuery` là hai cách biểu diễn khác nhau. Kiểm tra theo từng lớp và xác nhận bằng test nhỏ sẽ giúp tìm đúng nguyên nhân mà không phải thay đổi đồng thời entity, query và adapter.

## Tài liệu tham khảo

- [Spring Data KeyValue — Template API và SpEL Querying](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Defining Query Methods](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/query-methods-details.html)
- [Spring Data KeyValue — Repository Query Keywords](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/query-keywords-reference.html)
- [Spring Data KeyValue — `SpelQueryEngine` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
- [Spring Data Commons — `PropertyReferenceException` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/core/PropertyReferenceException.html)
- [Spring Framework — SpEL Operators](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/operators.html)
