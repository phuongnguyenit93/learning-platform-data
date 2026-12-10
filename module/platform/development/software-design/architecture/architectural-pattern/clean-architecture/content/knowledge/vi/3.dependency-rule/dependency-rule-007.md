# Giữ kiểu dữ liệu của framework và cơ sở dữ liệu ngoài hợp đồng của lõi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kiểu dữ liệu của framework, ORM và database không nên xuất hiện trong hợp đồng của domain hoặc use case.
2. Nhận diện sự phụ thuộc bị rò rỉ qua tham số, kiểu trả về, generic, annotation, exception và kiểu kế thừa.
3. Thiết kế input/output model và port do phía trong sở hữu, đồng thời ánh xạ chúng tại adapter.
4. Phân biệt domain entity, application model, transport DTO và persistence entity.
5. Kiểm tra Dependency Rule bằng unit test, integration test và quy tắc phụ thuộc ở mức kiến trúc.

## 1. Vấn đề: kiểu dữ liệu có thể mang theo cả một framework

Trong Clean Architecture, **Dependency Rule** yêu cầu mã nguồn của các vòng ngoài phụ thuộc vào vòng trong. Domain và use case chứa chính sách của hệ thống; framework, HTTP, ORM và database là các cơ chế triển khai nằm ở rìa. Vì vậy, hợp đồng mà lõi công bố phải được diễn đạt bằng những kiểu dữ liệu mà chính lõi kiểm soát.

Giả sử một use case có nhiệm vụ đọc đơn hàng. Nếu chữ ký của nó là:

~~~java
public interface GetOrder {
    org.springframework.data.domain.Page<OrderJpaEntity> execute(
        org.springframework.data.domain.Pageable page
    );
}
~~~

thì lõi đã phụ thuộc vào Spring Data và kiểu entity của persistence. Người gọi phải biết Pageable; người triển khai phải trả về Page và OrderJpaEntity. Chỉ cần thay ORM hoặc cách phân trang, hợp đồng ứng dụng cũng có thể phải thay đổi. Unit test cho use case cũng bị kéo theo các kiểu kỹ thuật đó.

Vấn đề không nằm ở tên thư viện hay việc dùng một class cụ thể. **Kiểu dữ liệu trong chữ ký là một phần của hợp đồng và tạo ra phụ thuộc mã nguồn.** Khi một kiểu của framework/database lọt vào hợp đồng phía trong, công nghệ bên ngoài đã có quyền chi phối cách lõi được gọi và cách lõi biểu diễn kết quả.

### Quy tắc cần giữ

- Domain chỉ sử dụng mô hình và kiểu có ý nghĩa đối với miền nghiệp vụ.
- Use case công bố input, output và port bằng kiểu do domain/application sở hữu.
- Adapter được phép dùng kiểu framework, ORM, driver và database để triển khai việc chuyển đổi.
- Composition root có thể biết cả lớp lõi lẫn lớp triển khai để lắp ghép chúng.

Điều này áp dụng cho **hợp đồng và hướng phụ thuộc**, không có nghĩa phải cấm framework khỏi toàn bộ ứng dụng. Controller có thể dùng ResponseEntity; repository adapter có thể dùng JpaRepository; JDBC adapter có thể dùng ResultSet. Chúng chỉ cần ở đúng phía của ranh giới.

## 2. Những kiểu dữ liệu thường làm rò rỉ chi tiết kỹ thuật

Kiểu rò rỉ không chỉ xuất hiện ở tham số hàm. Hãy kiểm tra cả kiểu trả về, trường dữ liệu, kiểu generic, lớp cha, annotation và exception.

| Nhóm | Ví dụ không nên xuất hiện trong hợp đồng phía trong | Vì sao gây phụ thuộc |
| --- | --- | --- |
| HTTP / web framework | HttpServletRequest, ResponseEntity, HttpStatus, MultipartFile | Use case bị gắn với giao thức và cách framework biểu diễn request/response |
| ORM / persistence | JpaRepository, EntityManager, Session, Page, Pageable, Specification, OrderJpaEntity | Lõi phải biết cách truy vấn hoặc cấu trúc lưu trữ |
| Database / driver | ResultSet, PreparedStatement, SQLException, kiểu JSON/array riêng của database | Chính sách nghiệp vụ phụ thuộc driver hoặc database cụ thể |
| Serialization / validation | JsonNode, JsonObject, annotation Jackson, kiểu lỗi từ thư viện validation | Mô hình lõi bị chi phối bởi cách đọc/ghi dữ liệu bên ngoài |
| Runtime / framework | ApplicationContext, SecurityContext, Mono, Flux hoặc kiểu DI cụ thể | Hợp đồng phụ thuộc runtime hoặc framework đang triển khai |
| Kiểu kế thừa / annotation | Kế thừa base class của ORM; gắn @Entity, @Table, @Component, @Transactional vào lớp lõi | Framework tham gia trực tiếp vào định nghĩa hoặc vòng đời của lõi |

Danh sách này là tín hiệu để kiểm tra, không phải danh sách cấm tuyệt đối mọi thư viện. Một kiểu chỉ nên thuộc hợp đồng lõi khi ngữ nghĩa của nó thực sự thuộc về ứng dụng và lõi có thể kiểm soát nó. Chẳng hạn, OrderId, Money, OrderStatus hoặc DateRange có thể là kiểu miền do ứng dụng định nghĩa.

### Rò rỉ gián tiếp cũng là rò rỉ

Một interface có thể trông độc lập nhưng vẫn mang chi tiết ngoài qua:

- List&lt;OrderJpaEntity&gt; hoặc Optional&lt;Page&lt;OrderJpaEntity&gt;&gt;: generic chứa kiểu persistence.
- Function&lt;JpaEntity, ResponseEntity&lt;?&gt;&gt;: callback buộc lõi biết cả ORM và HTTP.
- Map&lt;String, Object&gt; chứa trực tiếp tên cột hoặc cấu trúc JSON của database.
- throws DataAccessException hoặc trả exception của framework.
- Order được gắn annotation ORM/Jackson và được dùng đồng thời làm domain model, request body và bản ghi database.
- Một port trả IQueryable, Criteria, SQL fragment hoặc biểu thức truy vấn đặc thù thư viện.

Do đó, cần đọc toàn bộ chữ ký đệ quy: kiểu tham số, kiểu trả về, generic argument, field lồng nhau và kiểu lỗi. Chỉ đổi tên một interface thành OrderRepository không tạo ra ranh giới nếu phương thức của nó vẫn nhận Pageable và trả Page&lt;OrderJpaEntity&gt;.

## 3. Thiết kế hợp đồng do lõi sở hữu

Một hợp đồng tốt mô tả **điều use case cần hoặc điều use case cung cấp**, không mô tả cách framework thực hiện nó.

Ví dụ use case đọc đơn hàng có thể dùng những kiểu đơn giản thuộc application/domain:

~~~java
// domain/order/OrderId.java
package domain.order;

import java.util.UUID;

public record OrderId(UUID value) {}
~~~

~~~java
// domain/order/OrderStatus.java
package domain.order;

public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

~~~java
// application/order/OrderDetails.java
package application.order;

import domain.order.OrderId;
import domain.order.OrderStatus;

public record OrderDetails(
    OrderId id,
    long totalVnd,
    OrderStatus status
) {}
~~~

~~~java
// application/order/OrderReader.java
package application.order;

import domain.order.OrderId;
import java.util.Optional;

public interface OrderReader {
    Optional<OrderDetails> findById(OrderId id);
}
~~~

~~~java
// application/order/GetOrder.java
package application.order;

import domain.order.OrderId;
import java.util.Optional;

public final class GetOrder {
    private final OrderReader orders;

    public GetOrder(OrderReader orders) {
        this.orders = orders;
    }

    public Optional<OrderDetails> execute(OrderId id) {
        return orders.findById(id);
    }
}
~~~

Các kiểu OrderId, OrderDetails và OrderStatus thuộc về mô hình mà ứng dụng định nghĩa. OrderReader là output port do phía trong sở hữu. Use case không biết dữ liệu đến từ JPA, JDBC, một API khác hay fake repository trong kiểm thử.

OrderDetails ở đây là **application result model** dành cho ca sử dụng đọc đơn. Nó không bắt buộc phải là domain entity đầy đủ. Nếu use case cần thực hiện hành vi miền, nó có thể làm việc với domain entity và value object; nếu chỉ cần trả một tập thông tin, một result model nhỏ có thể rõ ràng và ít phụ thuộc hơn. Tránh đưa entity ORM vào thay cho cả hai.

## 4. Adapter ánh xạ giữa hợp đồng lõi và kiểu bên ngoài

Hãy đặt một persistence adapter ở vòng ngoài. Adapter có thể sử dụng Spring Data/JPA và entity dành riêng cho database:

~~~java
// adapters/persistence/OrderJpaEntity.java
package adapters.persistence;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    protected OrderJpaEntity() {}

    @Id
    UUID id;
    long totalVnd;
    String status;
}
~~~

~~~java
// adapters/persistence/SpringDataOrders.java
package adapters.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

public interface SpringDataOrders
        extends JpaRepository<OrderJpaEntity, UUID> {}
~~~

Adapter triển khai port và chuyển đổi entity ORM sang kiểu lõi:

~~~java
// adapters/persistence/JpaOrderReader.java
package adapters.persistence;

import application.order.OrderDetails;
import application.order.OrderReader;
import domain.order.OrderId;
import domain.order.OrderStatus;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
public class JpaOrderReader implements OrderReader {
    private final SpringDataOrders rows;

    JpaOrderReader(SpringDataOrders rows) {
        this.rows = rows;
    }

    @Override
    public Optional<OrderDetails> findById(OrderId id) {
        return rows.findById(id.value()).map(row ->
            new OrderDetails(
                new OrderId(row.id),
                row.totalVnd,
                OrderStatus.valueOf(row.status)
            )
        );
    }
}
~~~

Ví dụ giả định dữ liệu status trong bảng luôn tương ứng với một giá trị OrderStatus. Hệ thống thực tế cần xử lý rõ dữ liệu cũ hoặc không hợp lệ: adapter có thể chuyển đổi sang lỗi persistence có ý nghĩa, ghi nhận lỗi toàn vẹn dữ liệu và áp dụng chính sách phục hồi phù hợp. Không để IllegalArgumentException, PersistenceException hoặc kiểu lỗi của Spring/JPA trở thành một phần ngẫu nhiên của hợp đồng lõi.

Luồng này có hai hướng cần phân biệt:

- **Phụ thuộc mã nguồn:** JpaOrderReader import OrderReader, OrderDetails và OrderId; application không import JpaOrderReader, JpaRepository hay OrderJpaEntity.
- **Thực thi lúc chạy:** use case gọi OrderReader; đối tượng thực tế được composition root truyền vào là JpaOrderReader, rồi adapter gọi Spring Data và database.

### Adapter HTTP cũng cần ánh xạ

Controller nhận kiểu của giao thức HTTP, chuyển sang input của use case, rồi chuyển kết quả sang response DTO:

~~~java
// adapters/http/OrderResponse.java
package adapters.http;

import application.order.OrderDetails;
import java.util.UUID;

record OrderResponse(UUID id, long totalVnd, String status) {
    static OrderResponse from(OrderDetails details) {
        return new OrderResponse(
            details.id().value(),
            details.totalVnd(),
            details.status().name()
        );
    }
}
~~~

~~~java
// adapters/http/OrderController.java
package adapters.http;

import application.order.GetOrder;
import domain.order.OrderId;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class OrderController {
    private final GetOrder getOrder;

    OrderController(GetOrder getOrder) {
        this.getOrder = getOrder;
    }

    @GetMapping("/orders/{id}")
    ResponseEntity<OrderResponse> find(@PathVariable UUID id) {
        return getOrder.execute(new OrderId(id))
            .map(OrderResponse::from)
            .map(body -> ResponseEntity.ok(body))
            .orElseGet(() -> ResponseEntity.<OrderResponse>notFound().build());
    }
}
~~~

ResponseEntity, @RestController, @GetMapping và @PathVariable nằm trong adapter HTTP. Use case chỉ nhận OrderId và trả Optional<OrderDetails>. Nếu API đổi từ REST sang GraphQL, CLI hoặc message consumer, adapter đầu vào có thể thay đổi cách parse và biểu diễn kết quả trong khi hợp đồng use case vẫn giữ nguyên nếu mục tiêu nghiệp vụ không đổi.

Composition root khởi tạo Spring Data repository, JpaOrderReader, GetOrder và controller. Nơi này được phép biết các implementation cụ thể để kết nối chúng; đó là vai trò của điểm lắp ghép, không phải lý do để đưa Spring vào domain.

## 5. Bốn loại mô hình không nên nhập làm một

Một nguyên nhân phổ biến của rò rỉ phụ thuộc là dùng cùng một class cho mọi tầng. Các mô hình có thể có dữ liệu giống nhau nhưng phục vụ những hợp đồng khác nhau.

| Mô hình | Chủ sở hữu | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| **Domain entity / value object** | Domain | Biểu diễn khái niệm, trạng thái và bất biến nghiệp vụ | Order, OrderId, Money |
| **Application input/output model** | Use case | Diễn đạt dữ liệu cần để thực thi và kết quả của một ca sử dụng | PlaceOrderInput, OrderDetails |
| **Transport DTO** | Adapter giao tiếp | Khớp request/response của HTTP, GraphQL hoặc message | CreateOrderRequest, OrderResponse |
| **Persistence entity / record** | Adapter lưu trữ | Khớp bảng, document, schema và mapping ORM | OrderJpaEntity, OrderRow |

Không phải lúc nào cũng cần đủ bốn loại. Một use case đơn giản có thể nhận trực tiếp một value object của domain; một adapter nhỏ có thể ánh xạ bằng hàm thuần mà không cần mapper framework. Điều quan trọng là **không để mô hình thuộc vòng ngoài trở thành hợp đồng bắt buộc của vòng trong**.

### Tại sao không dùng luôn JPA entity làm domain entity?

Một JPA entity có thể mang:

- Annotation @Entity, @Table, @Column và quy tắc mapping.
- Lazy proxy, quan hệ hai chiều, collection do ORM quản lý.
- ID generation, optimistic locking và trạng thái persistence.
- Quy ước nullability, kiểu cột và vòng đời gắn với session.

Trong khi đó, domain entity cần thể hiện danh tính, hành vi và bất biến nghiệp vụ. Khi gộp hai mục đích, thay đổi schema hoặc ORM có thể buộc sửa mô hình miền; việc khởi tạo và kiểm thử domain cũng có thể cần persistence context. Adapter mapping giúp mỗi mô hình thay đổi theo lý do riêng.

### Có phải DTO ở mọi ranh giới đều cần một bản sao?

Không. Đừng tạo lớp trung gian chỉ để đổi tên một field mà không bảo vệ hợp đồng nào. Hãy tạo mô hình riêng khi:

- Cấu trúc bên ngoài khác với dữ liệu hoặc ngữ nghĩa mà lõi cần.
- Một bên thay đổi độc lập với bên kia.
- Cần che giấu chi tiết schema, giao thức hoặc dữ liệu nhạy cảm.
- Cần xác thực, chuẩn hóa hoặc chuyển đổi đơn vị/kiểu dữ liệu.
- Việc dùng chung sẽ buộc một tầng phụ thuộc vào thư viện của tầng khác.

Nếu hai phía thực sự chia sẻ một kiểu miền ổn định và việc chia sẻ không kéo theo phụ thuộc ngoài, có thể dùng kiểu đó. Mục tiêu là ranh giới có ý nghĩa, không phải số lượng DTO.

## 6. Phân trang, sắp xếp và truy vấn phức tạp

Đây là nơi kiểu framework thường lọt vào port một cách vô thức. Ví dụ Pageable, Sort, Specification của Spring Data rất tiện cho adapter, nhưng không nên trở thành hợp đồng use case.

Thay vào đó, lõi có thể định nghĩa một truy vấn theo ngôn ngữ ứng dụng:

~~~java
public record OrderPageQuery(
    int pageNumber,
    int pageSize,
    OrderSort sort
) {}

public enum OrderSort {
    CREATED_AT_ASC,
    CREATED_AT_DESC,
    TOTAL_DESC
}

public record PageResult<T>(
    java.util.List<T> items,
    int pageNumber,
    int pageSize,
    long totalItems
) {}

public interface SearchOrders {
    PageResult<OrderDetails> execute(OrderPageQuery query);
}
~~~

Adapter chuyển OrderPageQuery thành Pageable/Sort, gọi repository và chuyển Page&lt;OrderJpaEntity&gt; thành PageResult&lt;OrderDetails&gt;. Use case cần xác thực pageNumber không âm, pageSize dương và giới hạn pageSize tối đa theo chính sách ứng dụng. Adapter chịu trách nhiệm dịch hợp đồng sang API của thư viện.

Với truy vấn nghiệp vụ phức tạp, đừng đưa Specification, Criteria API hoặc SQL fragment ra ngoài. Hãy đặt tên theo mục tiêu: findOverdueOrders(cutoff), searchOrders(criteria) hoặc loadOrderSummary(id). Adapter có thể dùng query builder, SQL view hay stored procedure để thực hiện port đó.

## 7. Exception, transaction và annotation cũng thuộc ranh giới

### Chuyển lỗi kỹ thuật thành kết quả có ý nghĩa

Không để use case phải bắt SQLException, DataAccessException hoặc exception riêng của ORM. Port nên thể hiện các kết quả mà ứng dụng cần phân biệt, chẳng hạn:

- Không tìm thấy đơn hàng.
- Không thể ghi dữ liệu vì xung đột phiên bản.
- Kho dữ liệu tạm thời không sẵn sàng.

Adapter bắt lỗi kỹ thuật tại chỗ và ánh xạ sang kiểu lỗi do application định nghĩa, hoặc sang cơ chế kết quả/lỗi đã được thống nhất trong port. Controller tiếp tục ánh xạ lỗi ứng dụng sang HTTP status; message consumer có thể ánh xạ sang retry hoặc dead-letter policy. Tránh nuốt lỗi kỹ thuật rồi trả về “không tìm thấy”, vì điều đó làm sai ngữ nghĩa và che giấu sự cố.

### Transaction không nên làm ô nhiễm domain

Nhu cầu đảm bảo nhiều thao tác cùng thành công hoặc cùng thất bại có thể xuất phát từ use case. Tuy nhiên, EntityManager, PlatformTransactionManager hay annotation @Transactional là cơ chế của persistence/framework. Có thể đặt transaction interceptor/decorator hoặc cấu hình transaction ở adapter/composition root, bao quanh việc thực thi use case. Nếu dùng annotation Spring trực tiếp trên use case, application đã có phụ thuộc compile-time vào Spring; hãy cân nhắc liệu sự tiện lợi đó có đáng với ranh giới bị thu hẹp hay không.

Với một quy trình kéo dài qua nhiều dịch vụ, transaction database đơn lẻ không bảo đảm tính nguyên tử toàn hệ thống. Cần mô hình hóa trạng thái, retry, idempotency, outbox hoặc saga theo yêu cầu nghiệp vụ và khả năng của hạ tầng.

### Annotation và inheritance

Annotation cũng tạo phụ thuộc dù không xuất hiện trong chữ ký phương thức. Ví dụ, domain class có @Entity, @JsonProperty, @Component hoặc @Transactional đã phụ thuộc vào API của thư viện tương ứng. Tương tự, một port kế thừa JpaRepository đã để Spring Data định nghĩa hợp đồng.

Đặt annotation framework tại adapter/configuration. Nếu cần metadata cho nghiệp vụ, dùng kiểu hoặc cấu trúc do domain/application sở hữu thay vì mượn annotation kỹ thuật.

## 8. Cách kiểm tra Dependency Rule

Có thể kiểm tra ranh giới theo nhiều lớp, từ đơn giản đến tự động hóa.

### Kiểm tra chữ ký và import

Khi review, xem các package domain/application có import:

- org.springframework.., org.hibernate.., jakarta.persistence..
- Driver hoặc API database như java.sql.. trong hợp đồng use case.
- Kiểu HTTP, serialization, validation hoặc SDK chỉ thuộc adapter.

Tiếp tục xem generic, annotation, superclass, exception và các kiểu lồng bên trong. Một import trong adapter là bình thường; cùng import đó trong core cần có lý do rõ ràng.

### Unit test lõi bằng fake port

Use case GetOrder có thể được kiểm thử bằng một OrderReader giả lưu trong bộ nhớ. Bài kiểm thử chỉ tạo OrderId, OrderDetails và xác nhận hành vi. Nếu để chạy unit test phải khởi động Spring context, mở database hoặc tạo HTTP request thì hợp đồng có thể đang quá gần hạ tầng.

### Integration test adapter

Adapter JPA cần kiểm thử riêng việc mapping, truy vấn, transaction và xử lý dữ liệu lỗi. Có thể dùng database kiểm thử tương thích với môi trường thật để phát hiện sai khác schema/SQL. Những kiểm thử này xác minh cơ chế triển khai port; chúng không thay thế unit test của domain/use case.

### Kiểm tra phụ thuộc tự động

Với Java, có thể dùng ArchUnit trong test để cấm domain/application phụ thuộc các package hạ tầng. Ví dụ minh họa:

~~~java
@Test
void coreMustNotDependOnFrameworkOrPersistence() {
    noClasses()
        .that().resideInAnyPackage("..domain..", "..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "org.springframework..",
            "org.hibernate..",
            "jakarta.persistence..",
            "adapters.."
        )
        .check(importedClasses);
}
~~~

Đoạn mã giả định project đã cấu hình ArchUnit và biến importedClasses chứa các class cần kiểm tra. Cần điều chỉnh package và ngoại lệ theo cấu trúc thực tế. Có thể bổ sung module boundary ở build tool hoặc dependency rule trong linter để lỗi phụ thuộc bị phát hiện ngay trong CI.

## 9. Quy trình xử lý khi phát hiện kiểu ngoài lọt vào lõi

1. **Tìm nguồn sở hữu kiểu:** xác định kiểu đến từ HTTP, ORM, database, framework, SDK hay thư viện serialization.
2. **Xác định ngữ nghĩa lõi thực sự cần:** use case cần một OrderId, một tiêu chí tìm kiếm hay một kết quả phân trang? Nó không nhất thiết cần HttpServletRequest, Pageable hoặc OrderJpaEntity.
3. **Định nghĩa hợp đồng phía trong:** tạo input/output model hoặc port nhỏ, đặt tên theo ngôn ngữ miền/ứng dụng.
4. **Viết mapper tại adapter:** chuyển dữ liệu bên ngoài sang kiểu lõi trước khi gọi use case; chuyển kết quả/lỗi của lõi sang kiểu giao thức hoặc persistence sau khi gọi.
5. **Giữ lỗi và transaction đúng ranh giới:** ánh xạ exception kỹ thuật, cấu hình cơ chế transaction ở ngoài, không để annotation/manager của framework lan vào domain.
6. **Kiểm thử hai phía:** unit test use case bằng fake; integration test mapping và truy cập dữ liệu; chạy kiểm tra import/dependency rule.
7. **Đánh giá chi phí của abstraction:** chỉ giữ model/port riêng khi nó bảo vệ một hợp đồng hoặc lý do thay đổi có thật; loại bỏ lớp chuyển tiếp không mang ý nghĩa.

## 10. Tình huống tự đánh giá

Một use case tìm đơn hàng hiện có chữ ký:

~~~java
Page<OrderJpaEntity> search(
    Pageable pageable,
    Specification<OrderJpaEntity> filter
);
~~~

Nhóm muốn chuyển từ Spring Data JPA sang JDBC và đồng thời bổ sung một CLI để nhân viên vận hành tra cứu đơn.

Hãy trả lời:

1. Những kiểu nào trong chữ ký đang làm use case phụ thuộc vào framework/persistence?
2. CLI có nên tạo Pageable và Specification để gọi use case không? Vì sao?
3. Hợp đồng phía trong nên mô tả truy vấn, sắp xếp, phân trang và kết quả như thế nào?
4. Thành phần nào chuyển hợp đồng đó sang SQL/JDBC hoặc Spring Data?
5. Những kiểm thử nào xác nhận lõi không phụ thuộc framework và adapter vẫn truy vấn đúng?

**Gợi ý giải quyết:** thay chữ ký bằng một OrderSearchCriteria và OrderPageQuery do application sở hữu, trả PageResult&lt;OrderSummary&gt; hoặc kiểu kết quả phù hợp với nhu cầu use case. Spring Data adapter chuyển query sang Pageable/Specification; JDBC adapter chuyển query sang câu SQL có tham số. HTTP controller và CLI cùng tạo input model rồi gọi use case. Unit test kiểm tra chính sách lọc/phân trang ở application; integration test riêng xác minh mỗi adapter thực hiện đúng hợp đồng. Không nên để tiêu chí lọc là một biểu thức SQL hoặc API Criteria của ORM.

## Ghi nhớ

**Hợp đồng của lõi phải được viết bằng ngôn ngữ và kiểu dữ liệu mà lõi sở hữu.** ResponseEntity, Pageable, JpaRepository, entity ORM, SQL exception và annotation framework thuộc về adapter hoặc cấu hình bên ngoài. Adapter chịu trách nhiệm chuyển đổi giữa các mô hình; composition root kết nối implementation với port. Khi giữ được ranh giới đó, use case có thể được gọi từ HTTP, CLI hoặc message consumer, được kiểm thử bằng fake và tiếp tục ổn định khi framework hay công nghệ lưu trữ thay đổi.
