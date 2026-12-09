# Truy cập lười, fetch plan và các truy vấn phát sinh ngoài dự kiến

## 1. Truy vấn đối tượng không chỉ lấy các hàng gốc

Trong ứng dụng dùng ORM (Object-Relational Mapping), truy vấn thường trả về đối tượng có quan hệ với những đối tượng khác. Ví dụ, một `Order` có `Customer` và danh sách `OrderItem`; một `Department` có nhiều `Employee`. Khi lấy một đơn hàng, ứng dụng có thể chỉ cần mã và trạng thái, hoặc cần cả khách hàng và các mặt hàng để dựng màn hình chi tiết.

Đặc tả truy vấn thường mô tả **đối tượng nào cần tìm**, điều kiện lọc, sắp xếp và phân trang. Một quyết định khác là **đồ thị dữ liệu nào cần được nạp** để đáp ứng trường hợp sử dụng. Quyết định này được gọi là fetch plan (kế hoạch nạp dữ liệu).

Nếu fetch plan không rõ, ứng dụng có thể phát sinh SQL khi truy cập thuộc tính mà người viết không nhận ra. Một vòng lặp tưởng như chỉ đọc dữ liệu trong bộ nhớ có thể tạo hàng chục hoặc hàng trăm truy vấn. Hiểu lazy loading, eager loading và fetch plan giúp kiểm soát thời điểm truy cập cơ sở dữ liệu, số truy vấn và lượng dữ liệu nạp.

## 2. Lazy loading và eager loading

### Lazy loading: chỉ nạp khi cần

Lazy loading (nạp lười) trì hoãn việc tải một quan hệ hoặc thuộc tính cho đến khi ứng dụng thực sự truy cập nó. ORM có thể trả về proxy hoặc collection được quản lý. Khi thuộc tính được đọc lần đầu, ORM kiểm tra trạng thái persistence context và có thể gửi thêm SQL để lấy dữ liệu.

Ví dụ với Jakarta Persistence:

```java
@Entity
class Order {
    @Id
    Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    List<OrderItem> items;
}
```

Khi truy vấn `Order`, ứng dụng có thể nhận được đối tượng đơn hàng mà chưa tải `customer` và `items`. Nếu sau đó gọi `order.getCustomer().getName()`, ORM có thể tải khách hàng; nếu gọi `order.getItems().size()`, ORM có thể tải collection hoặc thực hiện một truy vấn phù hợp với provider.

Lazy loading hữu ích khi nhiều trường hợp sử dụng chỉ cần đối tượng gốc. Nó tránh đọc dữ liệu quan hệ không cần thiết và giảm lượng dữ liệu ban đầu. Đổi lại, thời điểm truy vấn phụ thuộc vào đường đi của chương trình. Một getter, vòng lặp, mapper hoặc serializer có thể kích hoạt SQL.

### Eager loading: cần dữ liệu ngay trong lần nạp

Eager loading (nạp sớm) yêu cầu quan hệ được nạp khi đối tượng được lấy hoặc trước khi thao tác nạp hoàn tất theo ngữ nghĩa của ORM. Điều này không đồng nghĩa provider bắt buộc phải dùng một câu SQL với JOIN. Provider có thể dùng join, truy vấn phụ hoặc một chiến lược khác miễn đáp ứng hợp đồng fetch.

Trong Jakarta Persistence, mặc định `@ManyToOne` và `@OneToOne` là `EAGER`; `@OneToMany` và `@ManyToMany` là `LAZY`. `FetchType.LAZY` là một chỉ dẫn/hint đối với provider trong một số mapping, vì vậy mức hỗ trợ chi tiết có thể phụ thuộc ORM và cấu hình. Cần kiểm tra hành vi của provider đang sử dụng.

Eager loading có thể phù hợp với quan hệ luôn cần trong mọi trường hợp sử dụng. Nhưng nếu đặt quá nhiều quan hệ eager ở cấp mapping, truy vấn đơn giản cũng có thể kéo theo nhiều dữ liệu và SQL phụ. Một mapping eager toàn cục thường khó tối ưu cho mọi màn hình, báo cáo và API.

### Lazy và eager là thời điểm nạp; fetch strategy là cách nạp

Hai khái niệm thường bị nhầm:

- **Fetch timing:** dữ liệu được nạp sớm hay trì hoãn (eager/lazy).
- **Fetch strategy:** dữ liệu được lấy bằng JOIN, SELECT riêng, batch, subselect hoặc cách khác.

Ví dụ, một quan hệ eager có thể được tải bằng câu SELECT riêng thay vì JOIN. Ngược lại, một quan hệ được mapping lazy vẫn có thể được tải ngay trong một truy vấn cụ thể nếu fetch plan yêu cầu `JOIN FETCH` hoặc entity graph.

## 3. Persistence context và cơ chế khởi tạo lazy

Persistence context (ngữ cảnh lưu trữ) quản lý các entity đang được theo dõi trong một đơn vị làm việc. Trong Jakarta Persistence, `EntityManager` gắn với persistence context; trong Hibernate, `Session` đóng vai trò tương tự.

Persistence context thường đảm nhiệm:

- Duy trì identity của entity: cùng một định danh trong cùng context thường được biểu diễn bởi cùng một instance được quản lý.
- Theo dõi thay đổi để đồng bộ khi flush.
- Quản lý quan hệ và trạng thái entity.
- Cung cấp dữ liệu đã có trong context để tránh tải lại không cần thiết.
- Hỗ trợ khởi tạo proxy hoặc collection lazy khi còn đủ ngữ cảnh để truy cập dữ liệu.

Một entity hoặc proxy detached (đã tách khỏi context) không còn được quản lý trong context đó. Nếu ứng dụng cố truy cập quan hệ lazy chưa được khởi tạo sau khi context đóng, Hibernate thường ném `LazyInitializationException`. Các provider có thể có hành vi và thông báo khác nhau.

Ví dụ:

```java
EntityManager em = entityManagerFactory.createEntityManager();
Order order;
try {
    order = em.find(Order.class, orderId);
} finally {
    em.close();
}

// Context đã đóng; nếu customer chưa được nạp,
// việc truy cập này có thể thất bại.
String customerName = order.getCustomer().getName();
```

Giải pháp không phải là mở context vô thời hạn. Hãy xác định dữ liệu cần cho trường hợp sử dụng và nạp dữ liệu đó trong ranh giới transaction/service phù hợp, sau đó chuyển thành DTO hoặc cấu trúc kết quả độc lập với persistence context.

## 4. N+1 query: truy vấn phát sinh theo số lượng đối tượng

N+1 query là tình huống ứng dụng chạy một truy vấn để lấy N đối tượng gốc, rồi phát sinh thêm một truy vấn cho mỗi đối tượng khi truy cập một quan hệ lazy.

Ví dụ:

```java
List<Order> orders = entityManager.createQuery(
    "select o from Order o where o.status = :status", Order.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();

for (Order order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

Một cách thực thi có thể tạo SQL tương tự:

```sql
SELECT * FROM orders WHERE status = 'PAID';

SELECT * FROM customers WHERE id = ?; -- order thứ nhất
SELECT * FROM customers WHERE id = ?; -- order thứ hai
SELECT * FROM customers WHERE id = ?; -- order thứ ba
-- ...
```

Tổng số truy vấn có thể là một truy vấn lấy đơn hàng cộng N truy vấn lấy khách hàng. Nếu N tăng từ 10 lên 500, số lần round-trip cũng có thể tăng gần tương ứng. Dữ liệu có thể vẫn đúng, nhưng độ trễ và tải cơ sở dữ liệu tăng mạnh.

### Vì sao N+1 dễ bị bỏ sót?

- Với vài bản ghi trong môi trường phát triển, số truy vấn nhỏ nên không thấy chậm.
- Getter trông như thao tác đọc thuộc tính trong bộ nhớ nhưng có thể kích hoạt SQL.
- Mapper chuyển entity thành DTO có thể duyệt quan hệ mà người viết truy vấn không để ý.
- Serializer JSON có thể gọi getter để dựng response.
- Template, log, debugger hoặc `toString()` có thể truy cập collection lazy.
- Một truy vấn có thể chạy ở service layer, còn truy vấn phụ lại phát sinh ở tầng trình bày.

N+1 không chỉ xảy ra với `@OneToMany`. Quan hệ `@ManyToOne` lazy cũng có thể tạo một truy vấn phụ cho mỗi entity nếu các đối tượng liên quan chưa có trong persistence context hoặc không được batch fetch.

## 5. JOIN thông thường không đồng nghĩa với fetch join

Trong JPQL, `JOIN` có thể dùng để lọc hoặc tham chiếu quan hệ trong điều kiện truy vấn. Nó không nhất thiết yêu cầu ORM khởi tạo quan hệ trong kết quả entity. `JOIN FETCH` thể hiện rằng quan hệ cần được nạp cùng kết quả truy vấn.

Ví dụ JOIN để lọc:

```jpql
select o
from Order o
join o.customer c
where c.region = :region
```

Truy vấn dùng customer để lọc đơn hàng. Nếu quan hệ `customer` được mapping lazy, việc JOIN trong điều kiện không tự động có nghĩa mọi chi tiết customer đều đã được nạp theo fetch plan.

Ví dụ fetch join:

```jpql
select distinct o
from Order o
left join fetch o.customer
where o.status = :status
```

`left join fetch` yêu cầu nạp customer cùng đơn hàng, kể cả đơn hàng chưa có customer liên kết. Điều này thường giúp tránh một truy vấn customer riêng cho từng đơn hàng.

`distinct` trong JPQL giúp yêu cầu loại bỏ kết quả entity gốc trùng lặp theo ngữ nghĩa truy vấn. JOIN trên collection có thể tạo nhiều dòng SQL cho một entity gốc; việc loại trùng kết quả entity không nhất thiết làm giảm số dòng trung gian mà cơ sở dữ liệu phải xử lý.

## 6. Fetch join collection và nguy cơ nhân bản dữ liệu

Fetch join một quan hệ to-one thường dễ kiểm soát hơn fetch join collection. Khi join collection, mỗi phần tử con tạo thêm một dòng kết quả SQL cho entity gốc.

Giả sử một đơn hàng có 5 mặt hàng:

```jpql
select o
from Order o
left join fetch o.items
where o.id = :id
```

SQL có thể trả 5 dòng chứa thông tin đơn hàng lặp lại cùng từng mặt hàng. ORM ghép các dòng đó thành một entity `Order` có collection `items`.

Nếu cùng lúc fetch join hai collection, ví dụ `items` và `payments`, số dòng có thể tăng theo tích số phần tử hai collection. Một đơn có 5 mặt hàng và 3 thanh toán có thể tạo 15 tổ hợp dòng trung gian. Điều này làm tăng dữ liệu truyền, bộ nhớ và công việc hydrate entity.

Một số ORM hoặc mapping còn hạn chế fetch đồng thời nhiều bag collection; Hibernate có thể báo `MultipleBagFetchException` trong các tình huống cụ thể. Không nên giải quyết bằng cách JOIN tất cả collection một cách máy móc. Hãy cân nhắc batch fetching, truy vấn riêng theo nhóm, DTO projection hoặc tải từng phần theo nhu cầu.

## 7. Chọn fetch plan theo trường hợp sử dụng

Fetch plan mô tả đồ thị dữ liệu cần có cho một thao tác nghiệp vụ. Cùng entity `Order`, các trường hợp sử dụng khác nhau có thể cần dữ liệu khác nhau:

| Trường hợp sử dụng | Dữ liệu thường cần |
| --- | --- |
| Danh sách đơn hàng | Mã, ngày tạo, trạng thái, tổng tiền |
| Danh sách kèm tên khách hàng | Các trường danh sách và tên customer |
| Trang chi tiết đơn hàng | Customer, items, sản phẩm và thông tin giao hàng |
| Báo cáo tổng hợp | Các cột cần tính toán, không nhất thiết cần entity đầy đủ |
| Tác vụ cập nhật trạng thái | Entity và các quan hệ thật sự cần cho quy tắc cập nhật |

Không nên đặt tất cả quan hệ thành eager chỉ vì một trang chi tiết cần nhiều dữ liệu. Hãy xác định fetch plan tại truy vấn hoặc repository method cho từng use case.

## 8. Dùng EntityGraph để mô tả đồ thị cần nạp

Jakarta Persistence hỗ trợ entity graph để mô tả các thuộc tính cần được fetch cho một thao tác. Cách này tách fetch plan khỏi JPQL và mapping cơ bản.

Ví dụ khai báo graph:

```java
@Entity
@NamedEntityGraph(
    name = "Order.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
class Order {
    // fields and mappings
}
```

Áp dụng graph cho một truy vấn:

```java
EntityGraph<?> graph = entityManager.getEntityGraph("Order.withCustomer");

List<Order> orders = entityManager.createQuery(
        "select o from Order o where o.status = :status", Order.class)
    .setParameter("status", OrderStatus.PAID)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Hai loại hint thường gặp:

- `jakarta.persistence.fetchgraph`: thuộc tính có trong graph được xem là eager cho thao tác; thuộc tính không có trong graph được xem là lazy.
- `jakarta.persistence.loadgraph`: thuộc tính có trong graph được xem là eager; thuộc tính không có trong graph giữ theo cách khai báo fetch của mapping.

Entity graph mô tả dữ liệu cần fetch, không ép buộc provider phải dùng đúng một câu SQL JOIN. Provider vẫn chọn chiến lược thực thi phù hợp và có thể nạp thêm trạng thái ngoài graph theo quyền của implementation. Vì vậy, cần kiểm tra SQL thực tế và số truy vấn sau khi thêm graph.

Với quan hệ lồng nhau, có thể dùng subgraph để mô tả sâu hơn, ví dụ Order → items → product. Không nên tạo graph quá sâu hoặc quá rộng nếu use case không cần toàn bộ dữ liệu đó.

## 9. Batch fetching: gom nhiều lần nạp lazy thành từng nhóm

Batch fetching giảm N+1 bằng cách gom nhiều định danh cần nạp vào một truy vấn có điều kiện `IN` hoặc chiến lược tương đương.

Thay vì:

```sql
SELECT * FROM customers WHERE id = ?;
SELECT * FROM customers WHERE id = ?;
SELECT * FROM customers WHERE id = ?;
```

ORM có thể nạp theo nhóm:

```sql
SELECT * FROM customers WHERE id IN (?, ?, ?, ...);
```

Trong Hibernate, có thể cấu hình batch size ở mapping hoặc cấu hình mặc định, ví dụ:

```java
@ManyToOne(fetch = FetchType.LAZY)
@BatchSize(size = 32)
Customer customer;
```

Hoặc cấu hình `hibernate.default_batch_fetch_size` theo phiên bản và cấu hình Hibernate đang dùng. Với collection, batch fetching cũng có thể gom các collection cần khởi tạo.

Batch fetching hữu ích khi cần truy cập nhiều quan hệ lazy nhưng không muốn JOIN làm nhân bản dòng. Nó giảm số round-trip từ gần N xuống gần số nhóm. Tuy nhiên, nó không làm số truy vấn cố định trong mọi trường hợp; kích thước nhóm, các entity đã có trong context và đường truy cập ảnh hưởng kết quả.

Batch fetching là tính năng/chiến lược của Hibernate hoặc provider, không phải một bảo đảm chung rằng mọi ORM sẽ tự gom truy vấn theo cùng cách.

## 10. Subselect fetching

Một chiến lược khác của Hibernate là subselect fetching. Khi một nhóm entity được tải bằng một truy vấn, ORM có thể dùng lại truy vấn đó làm cơ sở để nạp collection tương ứng cho cả nhóm khi cần, thay vì phát một truy vấn riêng cho từng entity.

Ví dụ cấu hình Hibernate:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
List<Employee> employees;
```

Khi collection của một department trong nhóm được truy cập, Hibernate có thể tải collection của các department thuộc kết quả truy vấn trước bằng một truy vấn subselect. Cách này có thể hữu ích khi thường xuyên truy cập collection cho cả nhóm entity.

Subselect fetching có thể nạp nhiều dữ liệu hơn nhu cầu nếu chỉ một số ít collection được sử dụng. Nó cũng phụ thuộc vào cách Hibernate theo dõi truy vấn trước đó và phiên bản. Hãy đo lượng dữ liệu và số truy vấn trong trường hợp thực tế.

## 11. DTO projection: chỉ lấy dữ liệu cần trả về

Nếu API hoặc màn hình chỉ cần một số trường, truy vấn DTO projection thường phù hợp hơn việc nạp entity cùng nhiều quan hệ rồi chuyển đổi sau.

Ví dụ JPQL constructor expression:

```java
public record OrderSummary(
    Long id,
    String customerName,
    BigDecimal totalAmount
) {}

List<OrderSummary> summaries = entityManager.createQuery(
    "select new com.example.OrderSummary(o.id, c.name, o.totalAmount) " +
    "from Order o join o.customer c " +
    "where o.status = :status",
    OrderSummary.class)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Truy vấn chỉ chọn các cột cần thiết và trả về DTO. Nó tránh tạo một đồ thị entity không cần thiết và giảm nguy cơ getter hoặc serializer kích hoạt lazy loading.

Projection đặc biệt hữu ích cho danh sách, báo cáo và API read-only. Với thao tác cập nhật entity, cần cân nhắc việc giữ entity được quản lý và các quy tắc đồng bộ thay đổi. DTO không thay thế entity trong mọi trường hợp; nó là mô hình đọc phù hợp khi dữ liệu đầu ra đã xác định.

## 12. Phân trang cùng collection fetch join

Phân trang trên truy vấn fetch join collection là trường hợp cần đặc biệt thận trọng. Một entity gốc có thể chiếm nhiều dòng SQL do collection. Nếu áp dụng `LIMIT/OFFSET` trực tiếp trên dòng SQL, trang có thể cắt giữa các phần tử con và làm collection không đầy đủ.

Tùy provider và phiên bản, ORM có thể cảnh báo, từ chối, hoặc tải nhiều dòng rồi phân trang trong bộ nhớ. Cách xử lý cụ thể khác nhau; phân trang trong bộ nhớ có thể gây tải dữ liệu rất lớn dù response chỉ yêu cầu một trang nhỏ.

Một cách làm thường an toàn hơn:

1. Truy vấn trang các ID entity gốc theo điều kiện và thứ tự ổn định.
2. Truy vấn entity cùng collection cần thiết bằng các ID vừa lấy.
3. Sắp xếp kết quả theo thứ tự ID của trang đầu tiên nếu truy vấn thứ hai không bảo toàn thứ tự đó.

Ví dụ khái niệm:

```java
List<Long> pageIds = entityManager.createQuery(
        "select o.id from Order o " +
        "where o.status = :status order by o.createdAt desc, o.id desc",
        Long.class)
    .setParameter("status", OrderStatus.PAID)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();

List<Order> page = entityManager.createQuery(
        "select distinct o from Order o " +
        "left join fetch o.items " +
        "where o.id in :ids", Order.class)
    .setParameter("ids", pageIds)
    .getResultList();
```

Truy vấn thứ hai có thể trả kết quả theo thứ tự khác với `pageIds`, nên cần khôi phục thứ tự nếu thứ tự trang là một phần của hợp đồng API. Cũng cần xử lý trang rỗng và giới hạn số ID trong `IN` theo khả năng của hệ quản trị.

Nếu chỉ cần dữ liệu hiển thị, DTO projection kết hợp phân trang thường đơn giản và tiết kiệm hơn.

## 13. Những truy vấn phát sinh ngoài dự kiến

SQL không chỉ phát sinh ở dòng code truy vấn repository. Nhiều thao tác tưởng như không truy cập cơ sở dữ liệu có thể kích hoạt lazy loading:

### Mapper chuyển entity sang DTO

```java
OrderResponse toResponse(Order order) {
    return new OrderResponse(
        order.getId(),
        order.getCustomer().getName(),
        order.getItems().stream().map(this::toItem).toList()
    );
}
```

Mapper truy cập `customer` và `items`, do đó có thể phát sinh SQL cho từng đơn hàng. Hãy kiểm tra mapper như một phần của fetch plan, không xem nó là bước chuyển đổi thuần túy.

### JSON serialization

Serializer có thể gọi getter để tạo JSON. Nếu response trả entity trực tiếp, việc tuần tự hóa có thể kích hoạt nhiều quan hệ lazy, gây N+1 hoặc lỗi khi persistence context đã đóng. Entity cũng có thể có quan hệ hai chiều dẫn đến vòng tham chiếu hoặc đệ quy vô hạn.

DTO response giúp xác định rõ dữ liệu API công khai và tránh để serializer tự quyết định đồ thị entity cần nạp.

### `toString`, `equals` và `hashCode`

Nếu các phương thức này truy cập collection hoặc quan hệ lazy, log, debugger hoặc việc đưa entity vào `Set` có thể phát sinh SQL ngoài dự kiến. `equals`/`hashCode` còn phải được thiết kế cẩn thận theo định danh entity và vòng đời trước/sau khi persist. Tránh đưa toàn bộ quan hệ vào các phương thức này một cách tự động.

### Template, debugger và logging

Một template hiển thị `order.customer.name` có thể kích hoạt truy vấn. Công cụ debugger khi mở rộng object tree hoặc logger khi gọi `toString()` cũng có thể truy cập thuộc tính. Khi điều tra SQL bất ngờ, hãy tìm mọi đường đọc property chứ không chỉ câu truy vấn repository.

## 14. Open Session in View có thể che giấu vấn đề

Một số ứng dụng giữ persistence context mở đến hết vòng đời HTTP request (thường được gọi là Open Session in View, OSIV). Cách này cho phép view hoặc serializer truy cập lazy association sau khi service method kết thúc.

Nó có thể giúp tránh lỗi lazy initialization ngay lập tức, nhưng cũng khiến truy vấn phát sinh ở tầng trình bày. Một endpoint có thể trả response thành công nhưng tạo nhiều SQL trong lúc serialize, ngoài ranh giới transaction mà nhóm phát triển tưởng rằng đã kiểm soát.

OSIV không tự giải quyết N+1. Nó chỉ kéo dài thời gian có thể lazy load. Cần quyết định có chủ ý dựa trên kiến trúc, tính nhất quán transaction và khả năng quan sát. Với API cần hợp đồng dữ liệu rõ, cách thường dễ kiểm soát hơn là nạp dữ liệu trong service/repository theo use case, chuyển sang DTO rồi đóng context trước khi serialize.

## 15. Flush và truy vấn phụ không chỉ do lazy loading

Trong ORM, một câu truy vấn có thể kích hoạt flush trước khi chạy để bảo đảm truy vấn nhìn thấy các thay đổi đang chờ theo quy tắc đồng bộ của persistence context. Vì vậy, khi quan sát SQL, cần phân biệt:

- SELECT do lazy association được khởi tạo.
- SELECT do chính query của ứng dụng.
- INSERT/UPDATE/DELETE được flush trước truy vấn hoặc khi transaction commit.
- Truy vấn phục vụ kiểm tra phiên bản, khóa hoặc chiến lược của provider.

Ví dụ, ứng dụng thay đổi trạng thái một entity rồi chạy JPQL query. Với flush mode phù hợp, ORM có thể phát UPDATE trước SELECT. Đây không phải N+1, nhưng vẫn là SQL phát sinh mà người chỉ nhìn dòng query có thể không dự đoán.

Không nên thay đổi flush mode để che một vấn đề hiệu năng nếu chưa hiểu ảnh hưởng đến tính nhất quán và kết quả truy vấn.

## 16. Quan sát fetch plan và số truy vấn thực tế

Fetch plan cần được xác nhận bằng SQL thực tế, không chỉ suy ra từ annotation hoặc JPQL.

Các cách quan sát:

- Bật SQL logging trong môi trường phát triển hoặc kiểm thử.
- Bật bind parameter logging khi cần xác định giá trị tham số, đồng thời tránh lộ dữ liệu nhạy cảm trong log.
- Dùng Hibernate statistics hoặc datasource metrics để đếm statement và đo thời gian.
- Dùng datasource proxy hoặc công cụ quan sát truy vấn để thu số lần gọi, thời gian và stack trace.
- Dùng `EXPLAIN` trên SQL đại diện để đánh giá kế hoạch của cơ sở dữ liệu.

Khi kiểm tra N+1, hãy thử với nhiều số lượng entity gốc. Nếu số truy vấn tăng gần tuyến tính theo số entity khi truy cập cùng một quan hệ, cần xem xét fetch join, entity graph hoặc batch fetching.

Đừng chỉ kiểm tra thời gian chạy của một bộ dữ liệu nhỏ. Một truy vấn duy nhất với JOIN quá rộng có thể chậm hơn một số truy vấn batch nhỏ; số câu SQL thấp không tự động đồng nghĩa hiệu năng tốt. Hãy đo cả số round-trip, số dòng trả về, lượng dữ liệu, thời gian và mức sử dụng bộ nhớ.

## 17. Kiểm thử fetch plan theo use case

Một kiểm thử hữu ích cần xác nhận cả dữ liệu và hành vi truy vấn:

1. Tạo dữ liệu có nhiều entity gốc, quan hệ có và không có dữ liệu, cùng collection có kích thước khác nhau.
2. Chạy repository/service method trong transaction và persistence context có kiểm soát.
3. Đọc các trường mà API hoặc use case thật sự cần.
4. Ghi nhận số SQL trước và sau khi truy cập các trường đó.
5. Kiểm tra không có truy vấn bổ sung ngoài dự kiến khi chuyển entity thành DTO hoặc serialize response.
6. Lặp lại với số entity lớn hơn để phát hiện số truy vấn tăng theo N.
7. Kiểm tra dữ liệu trả về vẫn đầy đủ, không bị trùng hoặc thiếu do JOIN và phân trang.

Không nên viết test phụ thuộc vào chính xác tên alias SQL hoặc cách format câu lệnh của provider. Hãy kiểm tra số lượng statement, kết quả và các đặc tính hiệu năng có ý nghĩa. Nếu test cần đếm query, có thể dùng Hibernate statistics hoặc datasource instrumentation phù hợp với môi trường.

## 18. Quy trình chọn chiến lược fetch

Khi thiết kế một truy vấn đối tượng, có thể làm theo trình tự:

1. **Xác định dữ liệu đầu ra:** use case cần entity gốc, quan hệ to-one, collection hay chỉ một số cột?
2. **Kiểm tra đường truy cập:** mapper, serializer, template, `toString` và các getter nào sẽ được gọi?
3. **Chọn fetch plan:** dùng fetch join cho quan hệ phù hợp, entity graph cho đồ thị theo use case, batch/subselect khi cần nạp nhiều quan hệ mà tránh JOIN rộng, hoặc DTO projection cho read model.
4. **Xem xét phân trang:** tránh fetch join collection trực tiếp cùng pagination nếu provider phải xử lý bằng cách tải toàn bộ dữ liệu.
5. **Đặt ranh giới transaction:** nạp dữ liệu cần thiết khi context còn mở, sau đó trả DTO hoặc kết quả độc lập.
6. **Đo SQL thực tế:** kiểm tra số truy vấn, số dòng, dữ liệu truyền, thời gian và kế hoạch cơ sở dữ liệu.
7. **Kiểm thử khi dữ liệu tăng:** xác nhận không có N+1 và không phát sinh Cartesian explosion.

## Kết luận

Lazy loading giúp trì hoãn dữ liệu quan hệ đến khi cần; eager loading yêu cầu dữ liệu sẵn có trong thao tác nạp. Fetch plan quyết định đồ thị dữ liệu cho từng use case và chiến lược thực thi có thể là JOIN, SELECT, batch hoặc subselect. Khi các quyết định này không rõ, getter, mapper, serializer hoặc logging có thể tạo SQL ngoài dự kiến.

Để kiểm soát truy vấn đối tượng, hãy thiết kế fetch plan theo nhu cầu thực tế, nhận diện N+1 và nguy cơ nhân bản dòng, dùng entity graph, fetch join, batch fetching hoặc DTO projection đúng chỗ, và xác minh bằng SQL cùng số liệu runtime. Mục tiêu là nạp đúng dữ liệu, trong đúng ranh giới công việc, với chi phí có thể dự đoán và kiểm thử.
