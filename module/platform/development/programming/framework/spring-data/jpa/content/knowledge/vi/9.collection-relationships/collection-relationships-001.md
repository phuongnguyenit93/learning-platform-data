# Ánh xạ một-nhiều bằng @OneToMany

Một đơn hàng có nhiều dòng hàng, một bài viết có nhiều bình luận hoặc một phòng ban có nhiều nhân viên đều có thể được nhìn từ phía “một” như một collection. Trong JPA, `@OneToMany` mô tả collection các entity liên quan, nhưng annotation này không tự quyết định toàn bộ schema, vòng đời dữ liệu hay cách tải tối ưu.

Để ánh xạ đúng với Spring Data JPA, cần biết phía nào ghi quan hệ xuống database, collection có dùng bảng nối hay khóa ngoại trực tiếp, và việc loại một phần tử có nghĩa là bỏ liên kết hay xóa entity. Các quyết định đó phải xuất phát từ nghiệp vụ và schema, không chỉ từ việc Java cần một `List`.

Bài này dùng Jakarta Persistence 3.1 và Hibernate 6.6 làm mốc. Ví dụ chính là quan hệ hai chiều giữa `PurchaseOrder` và `OrderLine`, trong đó dòng hàng thuộc riêng về một đơn hàng.

## 1. Quan hệ một-nhiều ở mô hình và database

Trong ví dụ:

```text
PurchaseOrder 1 ---- 0..N OrderLine

Một đơn hàng có thể chưa có dòng hàng.
Mỗi dòng hàng trong schema bắt buộc thuộc một đơn hàng.
```

Schema quan hệ thường phù hợp là:

```text
purchase_orders
  id                primary key
  order_number

order_lines
  id                primary key
  order_id          foreign key -> purchase_orders.id
  sku
  quantity
```

Khóa ngoại nằm ở bảng `order_lines`, tức phía nhiều. Bảng cha không có một cột chứa danh sách ID của tất cả dòng hàng.

Một quan hệ một-nhiều không tự có nghĩa cha phải có ít nhất một phần tử. Nếu nghiệp vụ yêu cầu đơn hàng đã xác nhận phải có dòng hàng, đó là invariant cần được kiểm tra ở thao tác nghiệp vụ thích hợp; chỉ FK từ con tới cha chưa diễn đạt được quy tắc này.

## 2. Những thuộc tính quan trọng của @OneToMany

| Thuộc tính | Vai trò | Mặc định cần nhớ |
|---|---|---|
| `mappedBy` | Chỉ thuộc tính ở phía đối diện đang sở hữu mapping quan hệ. | Không có tên mặc định cho một quan hệ hai chiều. |
| `cascade` | Lan truyền những thao tác entity đã chọn từ cha tới con. | Không cascade thao tác nào. |
| `orphanRemoval` | Áp dụng remove cho entity con bị loại khỏi quan hệ theo ngữ nghĩa orphan. | false. |
| `fetch` | Yêu cầu hoặc gợi ý cách tải collection. | LAZY. |
| `targetEntity` | Chỉ entity đích khi không suy ra được từ kiểu collection. | Thường suy từ generic type. |

LAZY là một hint theo JPA, còn EAGER là yêu cầu phải tải sớm; cách provider thực hiện và số câu SQL vẫn cần được quan sát. Collection generic như `List<OrderLine>` thường đã đủ để xác định target entity. [Jakarta Persistence: OneToMany](https://jakarta.ee/specifications/persistence/3.0/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html).

Không có cascade mặc định nghĩa là chỉ thêm một object mới vào collection chưa đủ để bảo đảm object đó được persist khi cha được persist. Cần persist con riêng hoặc chọn cascade theo vòng đời đã thiết kế.

## 3. Ownership trong quan hệ hai chiều

Mapping hai chiều phổ biến:

```text
PurchaseOrder.lines: @OneToMany(mappedBy = "order")
                          |
                          | tham chiếu tên thuộc tính Java
                          v
OrderLine.order: @ManyToOne + @JoinColumn(name = "order_id")
```

`OrderLine.order` là phía sở hữu mapping khóa ngoại. Collection `PurchaseOrder.lines` là phía ngược lại, sử dụng `mappedBy` để chỉ tới thuộc tính đó.

Ba điều dễ nhầm:

- “Cha” theo nghiệp vụ không đồng nghĩa owning side của JPA.
- `mappedBy = "order"` dùng tên thuộc tính Java, không phải tên cột `order_id`.
- Hai annotation mô tả hai hướng đi của cùng quan hệ, không phải yêu cầu tạo hai khóa ngoại.

JPA yêu cầu phía nhiều sở hữu quan hệ một-nhiều/hai chiều tương ứng; ứng dụng cần giữ cả hai phía nhất quán. [Jakarta Persistence 3.1: Entity Relationships](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

Không đặt `@JoinColumn` lên collection có `mappedBy` rồi coi đó là một cách bổ sung thông tin cho cùng mapping. Cột join được khai báo tại phía sở hữu trong mô hình hai chiều này.

## 4. Ví dụ entity cha với helper quản lý collection

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @OneToMany(
            mappedBy = "order",
            cascade = CascadeType.ALL,
            orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("Order number is required");
        }
        this.orderNumber = orderNumber;
    }

    public OrderLine addLine(String sku, int quantity) {
        OrderLine line = new OrderLine(sku, quantity);
        line.attachTo(this);
        lines.add(line);
        return line;
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.detachFrom(this);
        }
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

Thiết kế trong ví dụ có chủ đích:

- Collection được khởi tạo ngay để entity mới có thể dùng helper.
- Chỉ `addLine` tạo dòng hàng mới, tránh tái sử dụng tùy tiện cùng một con cho hai cha.
- Thêm và loại phần tử cập nhật cả collection lẫn tham chiếu phía con.
- Getter không cho caller tùy tiện sửa collection ngoài helper.
- Field access của JPA được xác định bằng placement của các mapping trên field, nên provider quản lý field collection trực tiếp.

Unmodifiable view ở getter là một quyết định API Java. Nó không biến collection thành dữ liệu eager và không làm việc đọc collection sau khi persistence context đóng luôn an toàn.

Ví dụ helper `removeLine` giả định caller dùng instance dòng hàng thuộc graph hiện đang quản lý. Khi làm việc với entity từ nhiều persistence context, chính sách identity/equality và cách chọn phần tử cần được thiết kế rõ, không dựa vào việc hai object tình cờ có cùng dữ liệu.

## 5. Entity con giữ khóa ngoại

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {
    }

    OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    void attachTo(PurchaseOrder order) {
        if (order == null) {
            throw new IllegalArgumentException("Order is required");
        }
        if (this.order != null && this.order != order) {
            throw new IllegalStateException("Line already belongs to another order");
        }
        this.order = order;
    }

    void detachFrom(PurchaseOrder expectedOrder) {
        if (this.order != expectedOrder) {
            throw new IllegalStateException("Unexpected order");
        }
        this.order = null;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public PurchaseOrder getOrder() {
        return order;
    }
}
```

Hai lớp được đặt trong package cho phép sử dụng những helper package-private. `optional=false` diễn đạt quan hệ bắt buộc ở mô hình; `nullable=false` diễn đạt metadata cột. Schema migration thật vẫn cần tạo `order_id NOT NULL` và FK phù hợp.

Phía `@ManyToOne` được đặt LAZY tường minh vì mặc định của quan hệ to-one khác mặc định collection. Cách proxy và việc tải thực tế còn phụ thuộc provider/cấu hình, nên không coi annotation là bằng chứng không có truy vấn phát sinh.

Không cascade REMOVE từ dòng hàng tới đơn hàng trong ví dụ. Xóa một dòng không có nghĩa được phép xóa toàn bộ cha và các dòng khác.

## 6. Vì sao phải đồng bộ cả hai phía?

Hai đoạn thay đổi một phía có vấn đề khác nhau:

```java
order.getLines().add(line);
```

nếu collection cho phép sửa thì vẫn có thể chưa gán `line.order`. Phía sở hữu chưa phản ánh khóa ngoại mong muốn.

Ngược lại, nếu chỉ gán `line.order`, database có thể được cập nhật theo owning side khi persist/flush phù hợp, nhưng collection của cha đang có trong bộ nhớ có thể không phản ánh con mới.

Kết quả là code ở hai nơi nhìn cùng graph nhưng nhận hai câu trả lời khác nhau. Hibernate mô tả việc giữ hai phía đồng bộ bằng helper như một phần quan trọng của quan hệ hai chiều. [Hibernate 6.6: Bidirectional OneToMany](https://docs.hibernate.org/orm/6.6/userguide/html_single/#associations-one-to-many-bidirectional).

Do đó, helper không chỉ để “làm ORM vui”. Nó bảo vệ tính nhất quán của graph Java mà nghiệp vụ đang sử dụng.

Với getter unmodifiable của ví dụ, sửa trực tiếp collection sẽ bị từ chối. Caller phải dùng `addLine` hoặc `removeLine`, thay vì có một setter thay cả danh sách tùy tiện.

## 7. Lưu aggregate qua Spring Data JPA

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

Service tạo đơn:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long createOrder(String number) {
        PurchaseOrder order = new PurchaseOrder(number);
        order.addLine("BOOK-01", 2);
        order.addLine("PEN-02", 5);

        PurchaseOrder saved = repository.save(order);
        return saved.getId();
    }
}
```

Với cascade đã chọn, thao tác lưu cha có thể lan truyền thao tác persistence thích hợp xuống các dòng mới. Không cần gọi `save` cho từng dòng chỉ để lặp lại cùng ý định.

Thời điểm SQL phụ thuộc provider, chiến lược ID, flush và transaction. Không dùng ví dụ để khẳng định luôn có đúng ba câu INSERT liên tiếp ngay tại một dòng Java. Giao dịch ngoài còn có thể rollback sau khi SQL đã được phát.

Đặt `@Transactional` tại use case giúp quá trình tạo graph và lưu dữ liệu có ranh giới rõ. Quan hệ collection không tự làm một chuỗi nhiều thao tác repository thành một giao dịch nghiệp vụ nguyên tử.

## 8. Cascade và orphanRemoval khác nhau thế nào?

### Cascade

Cascade lan truyền một thao tác entity từ cha tới con theo loại đã chọn. Ví dụ:

- PERSIST: persist cha có thể persist con mới trong quan hệ.
- MERGE: merge graph có thể merge trạng thái con theo mapping.
- REMOVE: remove cha có thể remove những con tương ứng.
- ALL: tập các loại cascade của JPA, có phạm vi rộng hơn chỉ persist/remove.

Nó không có nghĩa mọi sửa đổi field đều đợi một lời gọi save để lan truyền. Entity managed còn chịu dirty checking trong persistence context.

### Orphan removal

`orphanRemoval=true` phù hợp khi con thuộc riêng vòng đời cha. Một con đã persistent/managed bị loại khỏi quan hệ có thể được remove khi flush theo ngữ nghĩa JPA.

```text
Xóa cha
    -> câu hỏi cascade/remove của graph

Loại một con khỏi collection nhưng giữ cha
    -> câu hỏi orphanRemoval hoặc xử lý liên kết
```

Specification nêu orphan removal dành cho entity được cha sở hữu riêng, có các giới hạn với entity mới, detached hoặc đã removed; ứng dụng portable không nên tái gán một orphan sang quan hệ khác rồi dựa vào thứ tự xóa cụ thể. [Jakarta Persistence 3.1: Orphan Removal](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

Ở ví dụ dòng hàng, tạm đặt `line.order=null` trong graph khi loại dòng là bước đồng bộ quan hệ trước khi orphan được xử lý. Không có nghĩa schema cho phép giữ một dòng sống độc lập với FK null sau commit.

### Khi không nên dùng cấu hình này

Nhân viên có thể chuyển phòng ban hoặc tài liệu có vòng đời độc lập với nhóm đang quản lý thường cần một hợp đồng khác. Loại nhân viên khỏi danh sách phòng ban không mặc định có nghĩa xóa nhân viên khỏi hệ thống.

Không áp `cascade=ALL, orphanRemoval=true` cho mọi collection theo thói quen. Nếu con có thể được chia sẻ hoặc chuyển chủ sở hữu, đánh giá lại lifecycle và thao tác nghiệp vụ.

## 9. Trường hợp không bật orphanRemoval

Nếu giữ con sau khi bỏ liên kết, cần trả lời con sẽ trỏ tới đâu:

- FK có được null không?
- Có chuyển sang cha mới bằng một use case rõ ràng không?
- Có một trạng thái nghiệp vụ thay vì xóa vật lý không?
- Việc xóa hoặc lưu con có được thực hiện riêng không?

Trong schema `order_id NOT NULL`, đặt FK null mà vẫn giữ hàng con không thể là trạng thái hợp lệ sau commit. Chỉ xóa phần tử khỏi inverse collection cũng không tự tạo một cách xử lý FK phù hợp.

Bỏ liên kết, xóa entity và thay đổi trạng thái nghiệp vụ là ba thao tác khác nhau. Thiết kế API của aggregate nên làm rõ thao tác nào đang được phép.

## 10. Các phương án ánh xạ một chiều

### Một chiều với join table

Một collection `@OneToMany` không có thuộc tính `@ManyToOne` ở phía con thường dùng bảng nối theo mapping mặc định:

```java
@OneToMany(cascade = CascadeType.PERSIST)
private List<OrderLine> lines = new ArrayList<>();
```

Đây là phương án thay thế cho mô hình hai chiều, không phải thay annotation trên cùng entity con vẫn giữ nguyên `order` rồi mặc định hai mapping là một quan hệ.

Schema khái quát:

```text
purchase_orders
order_lines
purchase_order_lines_link
  order_id
  line_id
```

Bảng nối của quan hệ một-nhiều cần ràng buộc phù hợp để mỗi con không bị liên kết như một quan hệ nhiều-nhiều ngoài ý định. Khi thêm/xóa phần tử, provider quản lý các hàng liên kết theo mapping. Chi phí SQL có thể khác quan hệ FK hai chiều. [Hibernate 6.6: Unidirectional OneToMany](https://docs.hibernate.org/orm/6.6/userguide/html_single/#associations-one-to-many-unidirectional).

### Một chiều với khóa ngoại ở bảng con

JPA cũng hỗ trợ khai báo cột join tại phía collection:

```java
@OneToMany(cascade = CascadeType.PERSIST)
@JoinColumn(name = "order_id")
private List<OrderLine> lines = new ArrayList<>();
```

Ở phương án này, entity con không cần tham chiếu Java ngược lại, nhưng bảng con vẫn giữ FK. Collection là phía điều khiển mapping một chiều đó.

Phương án này có thể phù hợp một schema hoặc hướng điều hướng nhất định, nhưng cần đo SQL và kiểm tra constraint với provider thực tế. Không hứa số INSERT/UPDATE giống hệt phương án hai chiều.

### Chọn theo nhu cầu

| Điều kiện | Hướng xem xét |
|---|---|
| Cần điều hướng từ con tới cha và FK rõ ràng | Hai chiều `OneToMany(mappedBy)` + `ManyToOne`. |
| Chỉ cần từ cha tới con, chấp nhận bảng nối | OneToMany một chiều với join table. |
| Chỉ cần từ cha tới con, schema giữ FK ở bảng con | OneToMany một chiều với JoinColumn, kiểm tra hành vi provider. |
| Collection rất lớn hoặc không cần truy cập từ cha | Có thể chỉ mapping ManyToOne và truy vấn con theo cha. |

Không bắt buộc phải có collection ở cha chỉ vì database có quan hệ một-nhiều. Mô hình truy cập dữ liệu có thể dùng repository của con để phân trang theo ID cha.

## 11. Fetch LAZY và nguy cơ N+1

Một collection LAZY thường được tải khi cần sử dụng trong persistence context phù hợp. Nếu tải danh sách nhiều đơn rồi duyệt `getLines()` của từng đơn, có thể phát sinh thêm nhiều truy vấn cho các collection.

```text
1 truy vấn lấy danh sách cha
+ các truy vấn tải collection của từng cha
= nguy cơ N+1
```

Đổi mọi collection thành EAGER không phải cách chữa tổng quát. Nó có thể làm những use case không cần dòng hàng vẫn phải tải graph lớn, hoặc phát sinh các kế hoạch truy vấn không phù hợp.

Với màn hình chi tiết một đơn, có thể chọn fetch plan riêng, chẳng hạn:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.lines
        where o.id = :id
        """)
Optional<PurchaseOrder> findDetailById(@Param("id") Long id);
```

Đây là method bổ sung trong repository, cần các import thích hợp của interface. `left join fetch` giữ khả năng trả về cha chưa có con. SQL có thể có nhiều hàng cho một cha do join; provider tái tạo graph entity theo ngữ nghĩa truy vấn.

Entity graph cũng là công cụ chọn fetch plan theo method của Spring Data JPA. Nó không tự là cam kết mọi provider phát đúng một SQL trong mọi tình huống. [Spring Data JPA: EntityGraph](https://docs.spring.io/spring-data/jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/EntityGraph.html).

Với phân trang cha có collection, không áp một fetch join collection rồi mặc định database phân trang cha chính xác và hiệu quả. Cần chiến lược phù hợp như lấy trang ID cha trước rồi tải phần detail cho tập ID, hoặc dùng projection/query khác theo use case.

## 12. Collection lớn và phạm vi transaction

Một đơn hàng có vài chục dòng khác với một tài khoản có hàng triệu giao dịch. Việc ánh xạ tất cả dưới một collection không làm collection trở thành API phân trang.

Những thao tác tưởng nhỏ có thể cần tải dữ liệu:

- Duyệt collection để tìm một con.
- Gọi `size`, kiểm tra hoặc sort tùy cách collection được quản lý.
- Serialize entity sang JSON.
- Ghi log hoặc `toString` có tham chiếu collection.
- So sánh entity nếu `equals/hashCode` kéo cả graph vào.

Khi chỉ cần một trang con, dùng query chọn con với điều kiện FK và `Pageable` phù hợp. Không tải toàn bộ rồi mới cắt một trang trong Java.

Đọc collection sau khi persistence context đã đóng có thể không khởi tạo được dữ liệu lazy. Một cách thiết kế thường dùng là chọn đúng fetch/projection trong service transaction và trả DTO phục vụ use case, thay vì mở transaction không giới hạn ở lớp trình bày để che mọi lỗi tải.

## 13. List, Set và thứ tự dữ liệu

### List không tự lưu thứ tự nghiệp vụ

Chọn `List<OrderLine>` không mặc định tạo một thứ tự bền vững theo lần thêm. Nếu cần thứ tự lúc đọc dựa trên thuộc tính, có thể xem `@OrderBy`:

```java
@OrderBy("id ASC")
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

`id` ở đây là thuộc tính entity, không phải tùy ý một biểu thức SQL cột. Ví dụ minh họa thêm thứ tự, không phải cấu hình đầy đủ thay cho cascade/lifecycle của mẫu chính.

Nếu cần lưu vị trí có thể thay đổi bằng kéo thả, `@OrderColumn` là một mô hình khác, sử dụng cột vị trí. Chèn/xóa/sắp xếp lại có thể làm nhiều hàng cần cập nhật.

### Set cần identity/equality đúng

`Set` diễn đạt không trùng theo equality của Java, nhưng không tự tạo mọi ràng buộc unique nghiệp vụ trong database. Với entity có ID sinh sau persist, việc dùng ID thay đổi trong `hashCode` có thể làm object không còn được tìm thấy đúng trong hash set.

Không sinh `equals`, `hashCode` và `toString` trên toàn bộ association hai chiều theo mặc định. Có thể gây recursion, tải lazy ngoài ý định và sự cố khi entity đổi trạng thái.

Trong mẫu chính, chưa cung cấp một implementation equality dùng cho mọi tình huống. Đó là quyết định cần làm nhất quán với vòng đời entity và cách ứng dụng trao đổi object qua các persistence context.

## 14. Xóa qua ORM khác xóa bulk hoặc database cascade

`CascadeType.REMOVE` và `orphanRemoval` là cơ chế vòng đời ORM. Chúng không đồng nghĩa tự có `ON DELETE CASCADE` trên FK trong schema do migration tạo.

Ngược lại, nếu database thực hiện cascade, persistence context hiện đang giữ các entity có thể cần được quản lý để không còn trạng thái cũ. Cần biết lớp nào là nguồn chịu trách nhiệm thao tác xóa.

Bulk JPQL/SQL hoặc các API batch delete không nên được coi như gọi remove từng entity theo cùng lifecycle. Callback, cascade và graph managed có thể có ngữ nghĩa khác.

Vì vậy, trước khi tối ưu xóa một aggregate bằng một câu bulk, kiểm tra:

- Các FK và constraint có cho phép không?
- Vòng đời con và callback có còn cần được thực hiện không?
- Persistence context có giữ entity đã bị xóa ngoài nó không?
- Có dữ liệu chia sẻ hoặc lịch sử nghiệp vụ cần bảo toàn không?

Không lấy việc test xóa một object trong bộ nhớ làm bằng chứng bulk delete production có cùng hành vi.

## 15. Kiểm tra mapping bằng trạng thái database

Một bài kiểm tra persistence có ý nghĩa nên đi qua flush và đọc lại, thay vì chỉ kiểm tra collection Java vừa được thêm bằng helper.

Các tình huống cần xem xét:

| Tình huống | Điều cần xác nhận |
|---|---|
| Tạo cha với nhiều con | Con được lưu, FK đúng, không có bảng nối ngoài ý định. |
| Đọc lại sau clear | Collection và tham chiếu con-cha khớp dữ liệu database. |
| Loại con đã lưu với orphanRemoval | Hàng con bị xóa theo hợp đồng, các con khác còn nguyên. |
| Remove cha | Con và constraint được xử lý đúng lifecycle/schema. |
| Chỉ sửa một phía trong một ca âm | Bộ test nhận ra graph hoặc FK không khớp kỳ vọng. |
| Collection không có phần tử | Đọc chi tiết vẫn trả cha nếu use case cho phép. |
| Dữ liệu lớn | Số SQL và lượng dữ liệu tải phù hợp, không phát sinh N+1 ngoài ý định. |

Trong test transaction được quản lý, trình tự quan sát có thể là:

```text
Tạo graph -> lưu -> flush -> clear
                         |
                         v
                   đọc lại từ database
```

Với orphan removal, lấy con hiện thuộc graph managed, dùng helper loại nó, flush và clear, rồi kiểm tra hàng con theo ID cùng collection còn lại. Không dựa vào việc object vừa biến mất khỏi `List` để kết luận database đã xóa.

Dùng database hoặc schema kiểm thử đại diện cho môi trường đích khi cần kiểm tra FK, nullability, identity và SQL. Những kiểm tra này là gợi ý cho người học; không thay thế việc thiết kế migration phù hợp dự án.

## 16. Những lỗi thường gặp

| Lỗi | Nguyên nhân hoặc cách sửa |
|---|---|
| `mappedBy="order_id"` | Đang dùng tên cột thay cho thuộc tính Java `order`. |
| Có bảng nối không mong đợi | Mapping một chiều hoặc thiếu phía đối diện theo thiết kế dự kiến. |
| FK null dù collection có phần tử | Owning side chưa được gán hoặc persistence/cascade chưa phù hợp. |
| Thêm con ở database nhưng collection cha cũ không đổi | Hai phía graph chưa được đồng bộ trong bộ nhớ. |
| Con mới không được lưu | Chưa persist con và không có cascade phù hợp. |
| Bỏ con khỏi collection làm xóa dữ liệu ngoài ý muốn | Orphan removal không khớp vòng đời con. |
| Xóa con kéo theo xóa cha | Cascade ở hướng con-cha bị cấu hình sai nhu cầu. |
| `LazyInitializationException` khi trả response | Fetch plan và ranh giới persistence context chưa phù hợp. |
| Nhiều SQL khi duyệt danh sách cha | N+1 do tải từng collection; cần query/fetch plan theo use case. |
| List đổi thứ tự sau đọc lại | Chưa thiết kế thứ tự bền vững hoặc thứ tự truy vấn. |
| Set không remove được entity | Equality/hashCode không ổn định theo lifecycle hoặc dùng nhầm instance. |

## 17. Tự kiểm tra cách hiểu

**Trong quan hệ hai chiều, phía có @OneToMany có luôn sở hữu FK không?**

Không. Với mapping chuẩn có `mappedBy`, phía `@ManyToOne` của con sở hữu quan hệ FK; collection của cha là phía ngược lại.

**MappedBy cần tên order hay order_id?**

Tên thuộc tính Java ở entity con, ví dụ `order`. Tên cột FK được khai báo ở `@JoinColumn`.

**Cascade ALL có đồng nghĩa xóa một phần tử khỏi List sẽ luôn xóa hàng con không?**

Không. Cascade thao tác và orphan removal là những khái niệm khác nhau. Cần xem lifecycle, trạng thái entity và mapping.

**Không cần điều hướng từ cha tới con thì có bắt buộc thêm collection không?**

Không. Có thể chỉ mapping `ManyToOne` và truy vấn con theo cha, đặc biệt với collection lớn.

**Vì sao helper vẫn cần cập nhật cả hai phía khi owning side mới quyết định FK?**

Để graph Java nhất quán trong khi nghiệp vụ đang sử dụng. Database và collection trong bộ nhớ không nên kể hai câu chuyện khác nhau.

**Đặt EAGER có loại bỏ mọi vấn đề N+1 không?**

Không. Nó thay hợp đồng tải và có thể làm tải thừa; cần fetch plan theo use case và quan sát SQL.

**List có bảo đảm thứ tự thêm được giữ sau khi tải lại không?**

Không tự động. Phải thiết kế thứ tự đọc hoặc vị trí lưu theo nhu cầu.

Một mapping `@OneToMany` tốt làm rõ schema, owning side và vòng đời của con trước khi chọn cascade hay fetch. Khi helper giữ graph nhất quán và query được thiết kế theo nhu cầu đọc, quan hệ collection trở thành một phần mô hình persistence có thể dự đoán và kiểm tra.