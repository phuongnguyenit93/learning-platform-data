# Đánh giá đánh đổi giữa model lưu trữ riêng và tái sử dụng model có annotation

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **domain model**, **persistence model**, **application port** và **mapping** theo hướng phụ thuộc của Clean Architecture.
2. So sánh hai phương án: **tách persistence entity/row model riêng** và **gắn annotation ORM trực tiếp lên domain entity**, mà không mặc định một phương án luôn đúng trong mọi dự án.
3. Nhận diện chi phí thực tế: mã ánh xạ, trùng cấu trúc, rò framework, vòng đời ORM, lazy loading, dirty checking, bất biến miền, schema migration và kiểm thử.
4. Thiết kế cách ánh xạ **value object, enum, identity, version** và trạng thái entity từ database sang miền, bảo đảm dữ liệu khôi phục không phá bất biến.
5. Chọn phương án theo mức phức tạp nghiệp vụ, tốc độ thay đổi của schema, yêu cầu kiểm thử và ranh giới triển khai; lập kế hoạch chuyển đổi an toàn nếu phương án ban đầu không còn phù hợp.
6. Kiểm chứng Dependency Rule và các bảo đảm về transaction/concurrency mà không nhầm **có annotation** với **có hành vi nghiệp vụ đúng**.

## 1. Câu hỏi thật sự không phải “có bao nhiêu class?”

Giả sử hệ thống bán hàng có một **Order**. Ta có thể lưu nó theo hai cách:

- **Phương án A — model riêng:** Order là entity miền thuần Java. Database được biểu diễn bởi một OrderJpaRow có annotation JPA. Một mapper chuyển giữa hai kiểu. Repository adapter dùng ORM, còn use case chỉ biết Order và OrderRepository port.
- **Phương án B — tái sử dụng model có annotation:** chính Order vừa mang hành vi nghiệp vụ, vừa có các annotation như @Entity, @Id, @Version và @Column. Repository adapter thao tác với cùng đối tượng đó qua EntityManager.

Phương án A có **nhiều lớp hơn**, nhưng tách rõ lý do thay đổi. Phương án B có **ít mã ánh xạ hơn**, nhưng có thể đưa quy tắc của công nghệ lưu trữ vào entity. Bài này hướng đến khả năng **đánh giá đánh đổi có bằng chứng**, không áp đặt “mọi dự án phải tạo hai model” hoặc “mapper luôn lãng phí”.

Trong Clean Architecture, Dependency Rule yêu cầu **mã nguồn của vòng trong không phụ thuộc vòng ngoài**. Đối tượng nghiệp vụ không nên phải biết controller, framework, SQL driver hay cấu trúc bảng chỉ để xác định liệu một đơn có được đổi địa chỉ giao hàng không.

### Những khái niệm không được đánh đồng

| Khái niệm | Có nghĩa gì? | Điều không được suy ra |
| --- | --- | --- |
| **Domain entity** | Có identity, hành vi và bất biến nghiệp vụ | Không bắt buộc phải là một hàng trong bảng |
| **Persistence entity/row** | Hình dạng dữ liệu mà ORM/DB dùng để đọc, ghi và theo dõi | Không tự động là domain entity |
| **DTO/API model** | Dữ liệu đi qua hợp đồng HTTP/message | Không được dùng trực tiếp làm domain hoặc row vì tiện |
| **Mapper** | Chuyển dữ liệu qua biên và xác thực ý nghĩa | Không chỉ là copy field máy móc |
| **Repository port** | Năng lực đọc/ghi mà use case cần | Không phải JpaRepository/EntityManager |
| **Unit of Work/transaction** | Giới hạn nhất quán của việc ghi | Không đồng nghĩa với vòng đời một entity |
| **Annotation ORM** | Metadata hướng dẫn mapping và lifecycle | Không thay thế domain rules hoặc security policy |

Một repository có thể trả **aggregate** cho use case thay đổi trạng thái, nhưng trả **read projection** cho màn hình danh sách. Không nên ép mọi đường đọc phải đi qua một object graph đầy đủ chỉ vì framework làm được.

## 2. Ca sử dụng xuyên suốt: đổi địa chỉ trước khi giao hàng

Ta xét use case **ChangeDeliveryAddress** của nền tảng bán hàng, với các quy tắc minh họa:

1. Người mua đã xác thực chỉ được đổi địa chỉ trên đơn do họ sở hữu.
2. Đơn ở trạng thái **DRAFT** hoặc **CONFIRMED** được đổi địa chỉ; **DISPATCHED** hoặc **CANCELLED** không được đổi.
3. Địa chỉ giao hàng phải có đường phố, thành phố, mã bưu chính và quốc gia **VN**.
4. Tổng tiền đơn có giá trị không âm, biểu diễn bằng **số nguyên VND**.
5. Nếu đơn bị thay đổi kể từ khi use case đọc, thao tác ghi phải phát hiện **xung đột phiên bản**; không được ghi đè một đơn đã chuyển sang DISPATCHED.
6. Chỉ báo thành công khi cập nhật được commit theo hợp đồng transaction.

Đây là giả định của bài học, không phải chính sách bắt buộc của mọi hệ thống bán hàng. Chúng giúp thể hiện các mối quan tâm khác nhau:

- **Chính sách miền:** trạng thái nào cho phép đổi địa chỉ?
- **Quyền ứng dụng:** ai được đổi địa chỉ của đơn nào?
- **Bất biến giá trị:** địa chỉ và số tiền có hợp lệ?
- **Persistence:** lưu dữ liệu vào cột nào và phát hiện version conflict ra sao?
- **Presentation:** trả mã HTTP/thông báo nào cho người mua?

### Mô hình dữ liệu khái niệm

~~~text
Domain:
Order
  id: OrderId
  ownerId: CustomerId
  status: OrderStatus
  deliveryAddress: DeliveryAddress
  total: MoneyVnd
  changeDeliveryAddress(next): void

Database:
sales_orders
  id VARCHAR(64) PK
  owner_id VARCHAR(64)
  status VARCHAR(24)
  address_street TEXT
  address_city TEXT
  address_postal VARCHAR(32)
  address_country CHAR(2)
  total_vnd BIGINT
  version BIGINT
~~~

Không nhất thiết mỗi value object tương ứng một bảng: một DeliveryAddress có thể được **flatten** thành bốn cột; một Order aggregate nhiều dòng hàng có thể được lưu qua nhiều bảng. Vì vậy, object model và relational model không phải hai hình dạng luôn trùng nhau.

## 3. Hai phương án trên sơ đồ phụ thuộc

### Phương án A: model lưu trữ tách riêng

~~~mermaid
flowchart TD
    CTRL["HTTP controller"] --> UC["ChangeDeliveryAddress use case"]
    UC --> DOM["Order / DeliveryAddress / MoneyVnd"]
    UC --> PORT["OrderRepository port"]
    DBAD["JpaOrderRepositoryAdapter"] -.->|implements| PORT
    DBAD --> MAPPER["OrderMapper"]
    MAPPER --> DOM
    MAPPER --> ROW["OrderJpaRow @Entity"]
    DBAD --> ROW
    ROW --> ORM["JPA provider / database"]
~~~

Lớp phía trong không import JPA, ORM entity hoặc framework transaction. **JpaOrderRepositoryAdapter** phụ thuộc vào application port và domain type để triển khai năng lực đọc/ghi, đồng thời phụ thuộc JPA để thực hiện việc lưu.

### Phương án B: domain entity được annotate trực tiếp

~~~mermaid
flowchart TD
    CTRL2["HTTP controller"] --> UC2["ChangeDeliveryAddress use case"]
    UC2 --> DOM2["Order @Entity / @Id / @Version"]
    UC2 --> PORT2["OrderRepository port"]
    AD2["JpaOrderRepositoryAdapter"] -.->|implements| PORT2
    AD2 --> DOM2
    DOM2 --> JPA["jakarta.persistence API"]
    AD2 --> ORM2["JPA provider / database"]
~~~

Phương án B có thể vẫn giữ **controller và use case không phụ thuộc trực tiếp vào Hibernate Session**; tuy nhiên chính **domain Order phụ thuộc mã nguồn vào JPA API**. Nếu module coi JPA là chi tiết của vòng ngoài, đây là một sự nới lỏng Dependency Rule. Có nhóm chấp nhận phụ thuộc vào một chuẩn annotation ổn định để đổi lấy tốc độ phát triển; cần gọi đúng tên đánh đổi thay vì tuyên bố hoàn toàn tách biệt hạ tầng.

**Lưu ý:** mũi tên trong sơ đồ mô tả phụ thuộc của mã nguồn và quan hệ triển khai, không khẳng định mọi lời gọi runtime luôn đi đúng một đường cố định. Khi chạy, interactor vẫn có thể gọi repository interface và đối tượng thực có thể là JPA adapter.

## 4. Bảng so sánh theo các chiều quan trọng

| Tiêu chí | A. Domain model và persistence model riêng | B. Một model có annotation ORM |
| --- | --- | --- |
| **Phụ thuộc mã nguồn** | Domain không cần import ORM | Domain mang annotation/đôi khi import kiểu ORM |
| **Số lớp và mapping** | Nhiều kiểu, cần mapper hai chiều | Ít mapping giữa domain và persistence |
| **Bất biến miền** | Kiểm soát qua factory/restore; ORM row không tự thành domain | ORM có thể nạp field ngoài constructor nghiệp vụ |
| **Lý do thay đổi** | Schema/ORM đổi chủ yếu ở adapter | Đổi schema có thể sửa domain class/annotation |
| **Dirty checking** | Quản lý qua persistence row hoặc chuyển đổi khi lưu | Trực tiếp theo dõi annotated entity nếu đang managed |
| **Lazy loading/proxy** | Có thể cách ly khỏi domain | Có thể hiện diện ngay trên entity miền |
| **Hiệu năng** | Có chi phí mapping/copy, đổi lại kiểm soát fetch và projection | Tránh một số copy nhưng dễ phụ thuộc persistence context |
| **Test thuần đơn vị** | Domain tạo bằng constructor/factory, không cần ORM | Vẫn unit test được, nhưng lifecycle ORM cần test riêng |
| **Schema migration** | Hai mô hình có thể thay đổi độc lập theo mapper | Có thể tăng tác động lên domain |
| **Ứng dụng CRUD đơn giản** | Có thể nhiều boilerplate hơn lợi ích | Thường hấp dẫn nếu miền rất mỏng |
| **Miền phức tạp/nhiều nguồn lưu** | Ranh giới thường có giá trị lớn | Nguy cơ coupling lớn hơn |
| **Rủi ro chính** | Mapper sai, copy nhiều, trùng model, chi phí bảo trì | Phụ thuộc hạ tầng, field/lifecycle bị ORM chi phối |

Không có phép đo “tách model = luôn nhanh/chậm hơn”. Chi phí mapping thuần CPU nhiều khi nhỏ so với I/O database, nhưng mapping aggregate lớn, deep copy không cần thiết hoặc truy vấn N+1 có thể đáng kể. Hãy đo **query count, latency, bộ nhớ, số entity managed và độ phức tạp thay đổi**, thay vì suy đoán bằng số dòng code.

## 5. Phương án A — domain model thuần, không annotation

Ta biểu diễn các giá trị và hành vi quan trọng bằng Java 17. Các class nằm ở module/package domain và **không import jakarta.persistence, Spring hay Hibernate**.

### 5.1. Money và Address bảo vệ bất biến

~~~java
// domain/MoneyVnd.java
package domain;

public record MoneyVnd(long units) {
    public MoneyVnd {
        if (units < 0) {
            throw new IllegalArgumentException("NEGATIVE_MONEY");
        }
    }

    public MoneyVnd plus(MoneyVnd other) {
        return new MoneyVnd(Math.addExact(units, other.units()));
    }
}
~~~

Ở ví dụ này MoneyVnd lưu **số nguyên VND**, không dùng double. Nếu hệ thống có nhiều currency, value object cần kèm currency và scale/đơn vị nhỏ nhất rõ ràng. Không để mapper suy đơn vị từ locale của người dùng.

~~~java
// domain/DeliveryAddress.java
package domain;

public record DeliveryAddress(
        String street,
        String city,
        String postalCode,
        String countryCode
) {
    public DeliveryAddress {
        street = required(street);
        city = required(city);
        postalCode = required(postalCode);
        countryCode = required(countryCode);
        if (!countryCode.equals("VN")) {
            throw new IllegalArgumentException("UNSUPPORTED_COUNTRY");
        }
    }

    private static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ADDRESS_REQUIRED");
        }
        return value.trim();
    }
}
~~~

Địa chỉ là **value object bất biến**: không có danh tính lưu trữ riêng chỉ để sử dụng trong Order. Một JPA adapter có thể lưu bốn trường này thành bốn cột. Domain không cần biết @Embeddable, @Column hoặc quy tắc đặt tên của database.

### 5.2. Order có hành vi thay vì public setter

~~~java
// domain/OrderStatus.java
package domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    DISPATCHED,
    CANCELLED
}
~~~

~~~java
// domain/Order.java
package domain;

import java.util.Objects;

public final class Order {
    private final String id;
    private final String ownerId;
    private OrderStatus status;
    private DeliveryAddress deliveryAddress;
    private final MoneyVnd total;

    private Order(
            String id,
            String ownerId,
            OrderStatus status,
            DeliveryAddress address,
            MoneyVnd total
    ) {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ORDER_IDENTITY");
        }
        this.id = id;
        this.ownerId = ownerId;
        this.status = Objects.requireNonNull(status);
        this.deliveryAddress = Objects.requireNonNull(address);
        this.total = Objects.requireNonNull(total);
    }

    // Factory dùng để khôi phục dữ liệu đã được xác thực.
    public static Order restore(
            String id, String ownerId, OrderStatus status,
            DeliveryAddress address, MoneyVnd total
    ) {
        return new Order(id, ownerId, status, address, total);
    }

    public void changeDeliveryAddress(DeliveryAddress next) {
        Objects.requireNonNull(next);
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("ORDER_NOT_EDITABLE");
        }
        deliveryAddress = next;
    }

    public void markDispatched() {
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("INVALID_DISPATCH");
        }
        status = OrderStatus.DISPATCHED;
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public OrderStatus status() { return status; }
    public DeliveryAddress address() { return deliveryAddress; }
    public MoneyVnd total() { return total; }
}
~~~

Domain Order có identity, state và behavior. Không có constructor rỗng cho ORM, không có setter công khai cho status và không có annotation lên address. Khi use case đổi địa chỉ, nó **gọi hành vi** thay vì set bốn cột. Lõi có thể được kiểm thử hoàn toàn không cần database.

### Phiên bản dữ liệu có nhất thiết là thuộc tính domain?

Không nhất thiết. Nếu version chỉ dùng cho optimistic concurrency, ta có thể đặt nó trong **wrapper application** đi cùng aggregate khi đọc. Domain Order khi đó không cần @Version hay biết cơ chế của database:

~~~java
// application/LoadedOrder.java
package application;

import domain.Order;

public record LoadedOrder(Order aggregate, long version) {
    public LoadedOrder {
        if (aggregate == null || version < 0) {
            throw new IllegalArgumentException("INVALID_LOADED_ORDER");
        }
    }
}
~~~

Đây là một lựa chọn, không phải yêu cầu tuyệt đối. Một **business revision** (phiên bản tài liệu được nghiệp vụ công bố) có thể thực sự là khái niệm domain; còn giá trị @Version phục vụ so sánh khi commit có thể ở port/persistence.

### 5.3. Repository port của application

~~~java
// application/OrderRepository.java
package application;

import domain.DeliveryAddress;
import java.util.Optional;

public interface OrderRepository {
    Optional<LoadedOrder> findById(String orderId);

    SaveOutcome saveAddressIfVersionMatches(
            String orderId,
            long expectedVersion,
            DeliveryAddress address
    );

    enum SaveOutcome { SAVED, CONFLICT }
}
~~~

Port không chứa JpaRepository, EntityManager, Optional của ORM hoặc tên bảng. Nó nói rõ năng lực mà use case cần: **đọc một đơn kèm version** và **ghi địa chỉ nếu trạng thái/phiên bản còn hợp lệ**.

### 5.4. Use case giữ chính sách quyền và điều phối

~~~java
// application/ChangeDeliveryAddress.java
package application;

import domain.DeliveryAddress;
import domain.Order;

public final class ChangeDeliveryAddress {
    private final OrderRepository orders;

    public ChangeDeliveryAddress(OrderRepository orders) {
        this.orders = orders;
    }

    public Result execute(
            String orderId,
            String authenticatedOwnerId,
            DeliveryAddress nextAddress
    ) {
        var loaded = orders.findById(orderId);
        if (loaded.isEmpty()) return Result.NOT_FOUND;

        LoadedOrder snapshot = loaded.orElseThrow();
        Order order = snapshot.aggregate();
        if (!order.ownerId().equals(authenticatedOwnerId)) {
            return Result.NOT_AUTHORIZED;
        }
        try {
            order.changeDeliveryAddress(nextAddress);
        } catch (IllegalStateException ex) {
            return Result.NOT_EDITABLE;
        }

        var saved = orders.saveAddressIfVersionMatches(
                order.id(), snapshot.version(), order.address()
        );
        return saved == OrderRepository.SaveOutcome.SAVED
                ? Result.CHANGED
                : Result.CONCURRENT_CHANGE;
    }

    public enum Result {
        CHANGED, NOT_FOUND, NOT_AUTHORIZED,
        NOT_EDITABLE, CONCURRENT_CHANGE
    }
}
~~~

authenticatedOwnerId phải do inbound adapter lấy từ **principal được xác thực**, không phải do client tự khai. Code minh họa bắt IllegalStateException từ hành vi miền; trong hệ thống lớn nên định nghĩa loại lỗi miền cụ thể để không nuốt nhầm exception lập trình.

**Đặc biệt:** use case không tự mở transaction với framework JPA. Ranh giới transaction/commit được adapter hoặc một unit-of-work port/transaction orchestrator triển khai theo hợp đồng ứng dụng. Nếu lưu thất bại, entity trong bộ nhớ có thể đã thay đổi nhưng **không có nghĩa database đã commit**; cần loại bỏ snapshot hiện tại hoặc tải lại theo chính sách.

## 6. Persistence model riêng với annotation JPA

Model này nằm trong **adapter**. Nó có thể thỏa quy tắc ORM về constructor rỗng, field access, proxy hoặc dirty checking mà không ép domain entity thay đổi hình dạng.

### 6.1. JPA row model

~~~java
// adapters/persistence/OrderJpaRow.java
package adapters.persistence;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "sales_orders")
@Access(AccessType.FIELD)
public class OrderJpaRow {
    @Id
    @Column(name = "id", length = 64, nullable = false)
    private String id;

    @Column(name = "owner_id", nullable = false)
    private String ownerId;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "address_street", nullable = false)
    private String addressStreet;

    @Column(name = "address_city", nullable = false)
    private String addressCity;

    @Column(name = "address_postal", nullable = false)
    private String addressPostal;

    @Column(name = "address_country", nullable = false)
    private String addressCountry;

    @Column(name = "total_vnd", nullable = false)
    private long totalVnd;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected OrderJpaRow() {
        // Constructor dành cho JPA.
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public String status() { return status; }
    public String addressStreet() { return addressStreet; }
    public String addressCity() { return addressCity; }
    public String addressPostal() { return addressPostal; }
    public String addressCountry() { return addressCountry; }
    public long totalVnd() { return totalVnd; }
    public long version() { return version; }

    public void setAddressColumns(
            String street, String city,
            String postal, String country
    ) {
        addressStreet = street;
        addressCity = city;
        addressPostal = postal;
        addressCountry = country;
    }
}
~~~

Đây là ví dụ cho dữ liệu **đã tồn tại**. Đường tạo đơn mới cần constructor/factory cho persistence row với dữ liệu ban đầu và quy ước tạo version của ORM; không nên khởi tạo một row thiếu trường bắt buộc rồi lưu với mong đợi database tự điền. Adapter có thể giới hạn quyền gọi các phương thức của row trong package phù hợp.

Annotation được đặt ở vòng ngoài. Nếu schema đổi address_postal thành delivery_postcode, thay đổi chính nằm ở OrderJpaRow/mapper/migration, không bắt domain DeliveryAddress đổi trường chỉ để khớp tên cột.

### 6.2. Mapper từ row sang domain

~~~java
// adapters/persistence/OrderMapper.java
package adapters.persistence;

import application.LoadedOrder;
import domain.DeliveryAddress;
import domain.MoneyVnd;
import domain.Order;
import domain.OrderStatus;

public final class OrderMapper {
    public LoadedOrder toLoadedOrder(OrderJpaRow row) {
        if (row == null) {
            throw new IllegalArgumentException("ROW_REQUIRED");
        }
        try {
            OrderStatus status = OrderStatus.valueOf(row.status());
            DeliveryAddress address = new DeliveryAddress(
                    row.addressStreet(),
                    row.addressCity(),
                    row.addressPostal(),
                    row.addressCountry()
            );
            Order order = Order.restore(
                    row.id(),
                    row.ownerId(),
                    status,
                    address,
                    new MoneyVnd(row.totalVnd())
            );
            return new LoadedOrder(order, row.version());
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new CorruptStoredOrderException(row.id(), ex);
        }
    }
}
~~~

~~~java
// adapters/persistence/CorruptStoredOrderException.java
package adapters.persistence;

public final class CorruptStoredOrderException
        extends RuntimeException {
    public CorruptStoredOrderException(String id, Throwable cause) {
        super("INVALID_PERSISTED_ORDER: " + id, cause);
    }
}
~~~

**Mapper không chỉ copy:** nó chuyển String trạng thái thành enum đã biết, các cột địa chỉ thành value object hợp lệ, số nguyên tiền thành MoneyVnd và version thành application wrapper. Nếu row chứa trạng thái lạ, địa chỉ rỗng hoặc tiền âm, adapter **báo dữ liệu lưu trữ không hợp lệ**; không âm thầm tạo domain entity giả.

Các exception có thể chứa ID đơn trong log nội bộ nếu chính sách cho phép, nhưng không được đưa trực tiếp vào HTTP response công khai. Ở hệ thống nhiều tenant, cả ID lẫn thông tin mapping có thể cần được lọc trước khi ghi log.

### 6.3. Mapping ngược lại để ghi

Khi use case muốn đổi địa chỉ, adapter không cần serialize toàn bộ domain thành một entity JPA detached mới. Nó có thể tải row **managed**, lấy các thuộc tính được phép thay đổi rồi ghi theo hợp đồng:

~~~java
// adapters/persistence/JpaOrderRepositoryAdapter.java
package adapters.persistence;

import application.LoadedOrder;
import application.OrderRepository;
import domain.DeliveryAddress;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.Optional;

@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    @PersistenceContext
    private EntityManager em;

    private final OrderMapper mapper = new OrderMapper();

    @Override
    @Transactional(readOnly = true)
    public Optional<LoadedOrder> findById(String id) {
        OrderJpaRow row = em.find(OrderJpaRow.class, id);
        return Optional.ofNullable(row).map(mapper::toLoadedOrder);
    }

    @Override
    @Transactional
    public SaveOutcome saveAddressIfVersionMatches(
            String id, long expectedVersion,
            DeliveryAddress address
    ) {
        OrderJpaRow row = em.find(OrderJpaRow.class, id);
        if (row == null || row.version() != expectedVersion) {
            return SaveOutcome.CONFLICT;
        }
        if (!"DRAFT".equals(row.status())
                && !"CONFIRMED".equals(row.status())) {
            return SaveOutcome.CONFLICT;
        }
        row.setAddressColumns(
                address.street(),
                address.city(),
                address.postalCode(),
                address.countryCode()
        );
        em.flush(); // Có thể phát hiện optimistic lock ở đây.
        return SaveOutcome.SAVED;
    }
}
~~~

Đây là code minh họa cho **Spring + JPA adapter**, không phải use case. @Transactional, EntityManager và @Repository xuất hiện đúng nơi được phép phụ thuộc framework. Lõi chỉ thấy OrderRepository.

**Điều kiện cần lưu ý khi dùng đoạn code này:**

- Kiểm tra version đã đọc từ database **không đủ** nếu một transaction khác cập nhật ngay sau đó. Annotation @Version giúp ORM thực hiện optimistic locking khi flush/commit đối với row managed đã đổi.
- Khi hai transaction cạnh tranh, ORM có thể phát sinh OptimisticLockException, StaleObjectStateException hoặc dạng bọc tương đương. **Đó không phải kết quả SAVED**; adapter/transaction boundary cần rollback rồi chuẩn hóa thành CONFLICT nếu đúng chính sách.
- Không bắt exception optimistic lock trong một transaction đã bị đánh dấu rollback-only rồi tiếp tục như thể transaction có thể commit.
- em.flush() **không đồng nghĩa đã commit**. Nếu method trên tham gia một transaction lớn bên ngoài, SAVED chỉ là kết quả của flush trong transaction đó; response thành công phải đợi transaction chính thực sự commit.
- Khi method được gọi qua Spring transactional proxy và **nó sở hữu transaction**, commit thường xảy ra khi method thoát qua proxy. Nhưng việc gọi nội bộ trong cùng class, async boundary hay transaction lồng có thể thay đổi hành vi; cần integration test đúng cách lắp ghép.
- Nếu địa chỉ mới bằng địa chỉ cũ, ORM có thể không phát sinh UPDATE hay tăng version vì không có dirty change. Hợp đồng cần quy định **no-op** và cách hiểu SAVED; không nên suy ra “version luôn tăng một” cho mọi lời gọi.

Nếu use case muốn một kết quả **SAVED/CONFLICT** không dựa vào exception ORM, adapter có thể sử dụng **conditional UPDATE** theo version và trạng thái trong SQL, kiểm tra số dòng bị ảnh hưởng, rồi xử lý persistence context cẩn thận. Việc dùng bulk update có thể bỏ qua dirty checking và làm entity managed đang giữ trở nên lỗi thời; tránh trộn cả hai đường cập nhật trong cùng persistence context mà không có chiến lược refresh/clear.

## 7. Bảo đảm concurrency: domain policy và điều kiện commit là hai lớp khác nhau

Khi hai request cùng đọc Order version = 7:

~~~text
Request A                         Request B
---------                         ---------
Đọc version 7                     Đọc version 7
Đổi địa chỉ trong domain          Đổi địa chỉ trong domain
Ghi với expectedVersion = 7       Ghi với expectedVersion = 7
Commit thành công, version = 8    Conflict, rollback
~~~

Một truy vấn cập nhật có điều kiện có thể biểu diễn:

~~~sql
-- Pseudocode SQL; cú pháp parameter tùy DBMS.
UPDATE sales_orders
SET address_street = :street,
    address_city = :city,
    address_postal = :postal,
    address_country = :country,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status IN ('DRAFT', 'CONFIRMED');
~~~

Nếu số hàng ảnh hưởng là 1, cập nhật này đã vượt điều kiện kiểm tra; **thành công cuối cùng vẫn phụ thuộc commit**. Nếu bằng 0, dữ liệu đã thay đổi hoặc trạng thái không còn cho phép — phải xử lý như conflict hoặc đọc lại để phân biệt nguyên nhân theo chính sách.

**Vì sao cần cả domain lẫn database guard?** Domain kiểm tra hành vi theo snapshot trong bộ nhớ, phục vụ mọi adapter và unit test. Tại commit, database/ORM kiểm tra trạng thái cạnh tranh thực tế. Bỏ một trong hai có thể khiến rule nằm sai chỗ hoặc tạo race condition.

Không phải mọi thay đổi đều có thể gói trong một database transaction. Nếu còn gọi thanh toán, vận chuyển hoặc message broker, cần idempotency, outbox hoặc quy trình đối soát tương ứng. Mapper không thể tự giải quyết sự nhất quán giữa nhiều hệ thống.

## 8. Phương án B — tái sử dụng entity miền có annotation ORM

Với ứng dụng đơn giản, việc tạo hai mô hình có nhiều trường giống nhau dễ tạo cảm giác dư thừa. Phương án B là cho JPA quản lý **chính domain Order**, đồng thời giữ hành vi nghiệp vụ trên entity đó.

### 8.1. Một entity vừa có hành vi vừa có annotation

Ví dụ sau là **phương án thay thế** cho Order thuần ở phần 5, không đặt cả hai class cùng lúc vào cùng package khi chạy sản phẩm. Đoạn code cố ý cho thấy coupling về mặt mã nguồn.

~~~java
// domain/Order.java — phiên bản lựa chọn B, không dùng đồng thời với A.
package domain;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.Objects;

@Entity
@Table(name = "sales_orders")
@Access(AccessType.FIELD)
public class Order {
    @Id
    @Column(name = "id", length = 64, nullable = false)
    private String id;

    @Column(name = "owner_id", nullable = false)
    private String ownerId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "address_street", nullable = false)
    private String addressStreet;

    @Column(name = "address_city", nullable = false)
    private String addressCity;

    @Column(name = "address_postal", nullable = false)
    private String addressPostal;

    @Column(name = "address_country", nullable = false)
    private String addressCountry;

    @Column(name = "total_vnd", nullable = false)
    private long totalVnd;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    // JPA cần có no-arg constructor theo yêu cầu provider/spec.
    protected Order() {}

    public Order(
            String id, String ownerId,
            DeliveryAddress address, MoneyVnd total
    ) {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()) {
            throw new IllegalArgumentException("INVALID_IDENTITY");
        }
        this.id = id;
        this.ownerId = ownerId;
        this.status = OrderStatus.DRAFT;
        setAddressFields(Objects.requireNonNull(address));
        this.totalVnd = Objects.requireNonNull(total).units();
    }

    public void changeDeliveryAddress(DeliveryAddress next) {
        if (status != OrderStatus.DRAFT
                && status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException("ORDER_NOT_EDITABLE");
        }
        setAddressFields(Objects.requireNonNull(next));
    }

    private void setAddressFields(DeliveryAddress next) {
        addressStreet = next.street();
        addressCity = next.city();
        addressPostal = next.postalCode();
        addressCountry = next.countryCode();
    }

    public DeliveryAddress deliveryAddress() {
        return new DeliveryAddress(
                addressStreet, addressCity,
                addressPostal, addressCountry
        );
    }

    public MoneyVnd total() {
        return new MoneyVnd(totalVnd);
    }

    @PostLoad
    private void validateAfterHydration() {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()
                || status == null || version < 0) {
            throw new IllegalStateException("INVALID_STORED_ORDER");
        }
        deliveryAddress(); // Gọi kiểm tra của Value Object.
        total();           // Không chấp nhận số tiền âm.
    }

    public String id() { return id; }
    public String ownerId() { return ownerId; }
    public OrderStatus status() { return status; }
    public long persistenceVersion() { return version; }
}
~~~

Trong phương án này **không có setter công khai cho status**. JPA field access có thể ghi các field private, còn các caller bình thường phải gọi hành vi nghiệp vụ. Vì vậy, **gắn annotation không tự động đồng nghĩa với anemic domain model**.

Nhưng đánh đổi đã xuất hiện:

- Domain Order phải import **jakarta.persistence**, một API thuộc cơ chế lưu trữ trong cách phân tầng nghiêm ngặt.
- Domain phải có constructor không tham số dành cho JPA. Khi ORM khôi phục object, constructor nghiệp vụ không phải đường tạo duy nhất.
- Fields của domain phản chiếu các cột address_street, address_city...; đổi cấu trúc persistence có thể làm domain đổi theo.
- Domain có annotation @Version và callback @PostLoad; các khái niệm persistence tham gia trực tiếp vào lifecycle object nghiệp vụ.
- Entity không thể đơn giản trở thành final với mọi provider/proxy strategy; khả năng hỗ trợ class final, constructor, field access hoặc record cần kiểm tra theo phiên bản provider.
- Một instance đang managed có thể bị ORM tự flush thông qua dirty checking; quyết định khi nào trạng thái được commit phụ thuộc transaction boundary.

**Điểm cần cân bằng:** @PostLoad ở đây giúp phát hiện một số dữ liệu hỏng, nhưng chính callback đó cho thấy domain đã bị ràng buộc với lifecycle ORM. Nếu muốn kiểm tra khôi phục dữ liệu mà không cần callback, phương án A dùng mapper gọi Order.restore là ranh giới tự nhiên hơn.

### 8.2. JPA annotation có bắt buộc getter/setter công khai không?

Không phải lúc nào cũng vậy. JPA có thể dùng **field access** (annotation trên field) để nạp field private; việc phải viết public setter cho mọi field thường là thói quen thiết kế, không phải bản chất của ORM. Hãy xem yêu cầu của **JPA spec, provider, proxy và kiểu mapping cụ thể** đang sử dụng.

Điều nên tránh là:

~~~java
// Anti-pattern: mọi caller đều có thể phá chính sách miền.
public void setStatus(OrderStatus status) {
    this.status = status;
}

public void setTotalVnd(long amount) {
    this.totalVnd = amount;
}
~~~

Nếu use case có thể gọi setStatus(DISPATCHED) từ DRAFT mà không kiểm tra nghiệp vụ, entity không còn là nơi bảo vệ vòng đời đơn. Tách persistence model **không tự động** sửa được lỗi này; domain model của phương án A vẫn phải có hành vi và bất biến đúng.

### 8.3. Vấn đề của field access và callback

ORM có thể nạp field theo cơ chế khác với constructor/factory của domain. Đối tượng tạm thời có thể ở trạng thái chưa hoàn chỉnh trong lúc được tạo/hydrate. Không nên gọi hành vi nghiệp vụ từ callback đang nạp dữ liệu hoặc dựa vào kết quả kiểm tra trước khi tất cả quan hệ cần thiết được nạp, nếu provider không bảo đảm điều đó.

Một số entity cần thêm callback @PrePersist, @PreUpdate hoặc @PostLoad. Khi số callback tăng và có logic miền, mối quan hệ giữa **trạng thái object**, **trạng thái database** và **transaction** trở nên khó dự đoán. Các callback hạ tầng nên chủ yếu xử lý vấn đề hạ tầng; chính sách nghiệp vụ phải có điểm thực thi rõ ràng trong entity/use case.

### 8.4. Có thể giữ domain gần thuần hơn bằng mapper/Embeddable không?

Một giải pháp trung gian là entity có annotation nhưng các value object có thể dùng AttributeConverter hoặc @Embeddable. Điều này giảm việc flatten địa chỉ thành nhiều String trong entity, nhưng có thể yêu cầu thêm quy ước ORM cho value object, constructor rỗng, access strategy hoặc kiểu dữ liệu tương thích provider.

Ví dụ:

~~~java
// Lựa chọn B mở rộng: code minh họa mapping theo trường.
@jakarta.persistence.Embedded
@jakarta.persistence.AttributeOverrides({
    @jakarta.persistence.AttributeOverride(
        name = "street",
        column = @jakarta.persistence.Column(name = "address_street")
    ),
    @jakarta.persistence.AttributeOverride(
        name = "city",
        column = @jakarta.persistence.Column(name = "address_city")
    )
})
private AddressEmbeddable address;
~~~

Đoạn này chỉ minh họa hai trường và giả định **AddressEmbeddable là kiểu có mapping phù hợp với provider**; nó không thay thế đầy đủ mã Order ở trên. Cần khai báo các trường postal/country, construction, equals/hashCode và quy tắc chuyển đổi cho triển khai thật.

**Tradeoff vẫn còn:** annotation và yêu cầu lifecycle có thể chuyển từ Order sang AddressEmbeddable, thay vì biến mất. Domain có thể chọn giữ DeliveryAddress thuần và adapter chuyển sang embeddable riêng — lúc đó thiết kế đã tiến gần hơn phương án A.

## 9. Dependency Rule: mức độ “thuần” cần được xác định bằng hợp đồng dự án

Clean Architecture nhấn mạnh **chính sách không phụ thuộc cơ chế**. Nhưng các nhóm thực tế có mức chấp nhận phụ thuộc khác nhau. Có thể chia thành ba mức:

| Mức | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Tách nghiêm ngặt** | Domain không import bất kỳ annotation ORM; adapter có row model riêng | Phụ thuộc rõ, đổi ORM dễ cô lập hơn; cần mapper |
| **Pragmatic annotation** | Domain import jakarta.persistence chuẩn nhưng không import API đặc thù provider | Ít mã mapping hơn; vẫn có coupling mã nguồn với cơ chế persistence |
| **Phụ thuộc framework sâu** | Domain dùng Hibernate Session, lazy collection API, query framework, transaction manager | Lõi khó kiểm thử/thay hạ tầng; ranh giới bị xói mòn đáng kể |

Không nên gộp hai mức cuối rồi kết luận chúng có rủi ro như nhau. Dùng một số annotation JPA không nghiêm trọng bằng việc entity tự mở transaction qua Hibernate Session; tuy nhiên cả hai vẫn là dạng phụ thuộc mà **thiết kế Clean Architecture nghiêm ngặt muốn tránh**.

Nếu tổ chức đặt yêu cầu **domain module phải build được mà không có persistence library**, phương án B là vi phạm hợp đồng kiến trúc — dù ứng dụng chạy tốt. Nếu tổ chức chấp nhận JPA API là một dependency kỹ thuật ổn định trong một monolith nhỏ, đó là lựa chọn có đánh đổi được công bố và kiểm thử.

### Đừng chỉ nhìn import ở use case

Một use case có thể trông độc lập vì chỉ gọi OrderRepository, nhưng nếu Order trả ra từ port là Hibernate proxy với lazy collection thì code nghiệp vụ vẫn có thể phụ thuộc **ngầm** vào session đang mở. Không import provider trực tiếp chưa đủ: phải xem cả **lifecycle, kiểu dữ liệu và behavior tại runtime**.

## 10. Đánh đổi thực sự: boilerplate, chi phí mapper và thay đổi schema

### 10.1. Chi phí của model riêng

Phương án A thêm:

1. Một hoặc nhiều persistence entity/row model.
2. Mapper row → domain, domain → row hoặc **phương thức cập nhật có điều kiện**.
3. Kiểm thử mapping và migration.
4. Chính sách quản lý identity, version và quan hệ khi khôi phục aggregate.

Nếu một bảng CRUD có 70 trường đơn giản, không có hành vi đáng kể và thay đổi rất ít, việc nhân đôi 70 property có thể không mang lại giá trị tương xứng. Mapper generator như MapStruct có thể giảm việc gõ tay, nhưng **không giải quyết thay các quyết định về invariant, identity, version, collections, null hay transaction**.

### 10.2. Chi phí của entity annotate trực tiếp

Phương án B có thể tiết kiệm mapper, nhưng chi phí nằm ở:

- Sửa domain khi thay tên cột, join table, cascade hoặc provider mapping.
- Khó tách lifecycle ORM khỏi việc test hành vi và serialization.
- Bất biến có thể bị bypass khi ORM nạp field, khi một update SQL không đi qua entity hoặc khi framework bind request trực tiếp vào object managed.
- Trạng thái trong persistence context có thể khác trạng thái đã commit.
- Domain phải làm thỏa các ràng buộc proxy, constructor, non-final class, fetch strategy và mapping VO.

Vì vậy, **ít file hơn** không đồng nghĩa **tổng chi phí thay đổi thấp hơn**.

### 10.3. Mapper không nên copy toàn bộ object graph

Không phải mọi thao tác đều cần đọc một cây aggregate đầy đủ rồi chuyển từng entity con. Một màn hình liệt kê 100 đơn có thể dùng:

~~~java
// application/OrderSummary.java
package application;

import domain.OrderStatus;
import domain.MoneyVnd;
import java.time.Instant;

public record OrderSummary(
    String id,
    OrderStatus status,
    MoneyVnd total,
    Instant createdAt
) {}
~~~

Một SQL query hoặc JPA projection có thể ánh xạ trực tiếp sang OrderSummary ở adapter, thay vì nạp 100 Order entity cùng dòng hàng và thông tin quan hệ. Điều này vẫn giữ **kiểu response thuộc application** và không buộc entity miền biết cơ chế đọc tối ưu.

### 10.4. Schema và domain có nhịp thay đổi khác nhau

Một thay đổi hạ tầng như:

- Tách bảng địa chỉ khỏi bảng đơn.
- Đổi VARCHAR sang JSONB có kiểm soát.
- Thêm index hoặc bảng lịch sử.
- Đổi driver hoặc chuyển sang một data service.

có thể thực hiện bằng adapter và mapper khi dùng phương án A, trong khi domain vẫn giữ DeliveryAddress. Nhưng nếu yêu cầu nghiệp vụ đổi nghĩa **địa chỉ được phép giao**, domain vẫn phải thay đổi ở cả A và B. Không được nói “model riêng giúp không bao giờ sửa domain”; nó chỉ giúp **cô lập những thay đổi không thuộc nghiệp vụ**.

## 11. Những vấn đề ORM không biến mất khi dùng annotation

### 11.1. Managed, detached và transient state

Một ORM như JPA phân biệt các trạng thái lifecycle:

- **New/transient:** object chưa được quản lý/lưu.
- **Managed:** đang được persistence context theo dõi; thay đổi field có thể được flush.
- **Detached:** object từng managed nhưng hiện ngoài persistence context; thay đổi không tự lưu.
- **Removed:** được đánh dấu xóa theo transaction.

Nếu domain Order chính là JPA entity, cùng một phương thức changeDeliveryAddress có thể được gọi trên object managed hoặc detached. Việc gọi thành công **không chứng minh** thay đổi đã được commit. Với phương án A, Order thuần luôn là object nghiệp vụ trong bộ nhớ; adapter quyết định cập nhật row managed khi nào.

### 11.2. Dirty checking không thay thế transaction boundary

Khi ORM phát hiện field của managed entity thay đổi, nó có thể phát sinh SQL lúc flush. Nhưng flush không bảo đảm commit thành công; DB có thể từ chối do constraint, concurrency, timeout hoặc rollback sau đó.

**Hậu điều kiện use case** phải tương ứng với hiệu ứng đã commit hoặc với trạng thái trung gian đã được xác nhận, không phải “đã gán field trong RAM”. Nếu nghiệp vụ có thông báo thành công, không phát thông báo trước commit; khi cần gửi sau commit đáng tin cậy có thể dùng outbox.

### 11.3. Lazy loading và session boundary

Quan hệ @OneToMany, @ManyToOne hoặc @ElementCollection có thể được nạp theo những thời điểm khác nhau tùy mapping và fetch strategy. Nếu domain behavior duyệt một collection lazy khi persistence context đã đóng, nó có thể phát sinh lỗi lazy initialization (tùy provider). Nếu bật “Open Session in View” để chữa tạm, controller hoặc presenter có thể vô tình kích hoạt SQL và làm ranh giới trình bày khó kiểm soát.

Ở phương án A, adapter có thể tải trước các dữ liệu **mà invariant cần**, rồi tạo aggregate đầy đủ. Nhưng nếu mapper thiếu một quan hệ quan trọng và vẫn tạo domain object như thể đã đủ, bất biến có thể bị kiểm tra sai. Tách model **không tự động** loại bỏ yêu cầu lập kế hoạch fetch.

### 11.4. Quan hệ một-nhiều, cascade và orphan removal

Ví dụ Order có nhiều OrderLine. ORM có thể biểu diễn chúng bằng @OneToMany hoặc @ElementCollection:

~~~java
// Ví dụ ý niệm bên trong persistence entity.
@jakarta.persistence.OneToMany(
    mappedBy = "order",
    cascade = jakarta.persistence.CascadeType.ALL,
    orphanRemoval = true
)
private java.util.List<OrderLineJpaRow> lines;
~~~

Ở phía domain, OrderLine có thể là một value object bất biến hoặc entity con với identity và hành vi. Một quy tắc “xóa dòng hàng khi bỏ khỏi collection” trong ORM phải tương ứng **chính xác** với quyền xóa của nghiệp vụ. Không được để một phép thay collection tùy ý làm mất dữ liệu lịch sử có giá trị kiểm toán.

Khi dùng mapper riêng, phải xác định cách **đồng bộ collection**: so sánh theo ID, cập nhật dòng còn tồn tại, thêm mới và xóa có điều kiện. Xóa toàn bộ rồi insert lại có thể làm mất ID con, version, lịch sử và tăng chi phí.

### 11.5. N+1 và eager fetch quá mức

Nếu màn hình danh sách Order truy cập mỗi order.lines qua lazy collection, hệ thống có thể chạy thêm một query cho mỗi Order (N+1). Ngược lại, eagerly fetch mọi quan hệ có thể tạo object graph khổng lồ hoặc nhiều hàng JOIN trùng nhau.

Các giải pháp thuộc adapter/query design: fetch join phù hợp, entity graph, batch loading, read projection hoặc tách query đọc. Chọn phương án A hay B **không thay thế** việc đo SQL thực tế và kiểm tra query plan.

### 11.6. Identity và equals/hashCode

Domain entity có identity nghiệp vụ; database có thể dùng primary key riêng. Nếu ORM tự sinh ID sau khi persist, equals/hashCode dựa trên ID có thể thay đổi khi object đang ở trong HashSet, gây hành vi khó đoán. Nếu dùng proxy, so sánh theo getClass hoặc tham chiếu cũng có thể cần chính sách cẩn thận.

Với phương án A, domain có thể dùng OrderId bất biến được cấp trước, còn row sử dụng khóa DB theo mapping. Với B, nếu Order là JPA entity, phải thiết kế equals/hashCode, ID generation và proxy semantics tương thích. **Không mặc định mọi entity bằng nhau khi tất cả field bằng nhau**: đó là semantics của value object, không phải identity của entity.

### 11.7. Validation ở đâu?

Bean Validation annotations như @NotNull hoặc @Size có ích cho dữ liệu kỹ thuật nhưng không thay thế business invariant. Ví dụ:

- address_street NOT NULL: bảo vệ tính toàn vẹn cấu trúc lưu trữ.
- DeliveryAddress yêu cầu nội dung không rỗng và quốc gia hỗ trợ: bất biến value object.
- Order chỉ đổi địa chỉ ở DRAFT/CONFIRMED: quy tắc vòng đời entity.
- Người gọi là chủ đơn: policy của use case.
- Version khớp tại commit: bảo đảm của persistence.

Nhiều lớp cùng phòng thủ là hợp lý, nhưng **nguồn chân lý của chính sách** phải được nhận diện rõ.

## 12. Mapping Value Object, enum, ngày giờ và dữ liệu cũ

### 12.1. Money và độ chính xác

Với tổng tiền nguyên VND, database BIGINT và Java long biểu diễn được số nguyên trong phạm vi đã quy định. Khi dùng nhiều currency/decimal:

- Chốt currency, minor unit và scale ở domain.
- Dùng BigDecimal hoặc kiểu decimal exact có quy ước làm tròn, không dùng double cho số tiền cần chính xác.
- Không chuyển tiền lưu dưới dạng cents thành đơn vị chính mà quên scale.
- Mapper kiểm tra overflow, âm, NULL và dữ liệu ngoài phạm vi.

Để đổi schema từ đơn vị VND sang minor unit, migration cần xác định dữ liệu cũ có thể chuyển an toàn không; không chỉ đổi tên field total thành amount.

### 12.2. Enum và tương thích dữ liệu

@Enumerated(EnumType.STRING) tránh rủi ro đổi thứ tự enum so với ORDINAL, nhưng **đổi tên enum** vẫn có thể làm dữ liệu cũ không đọc được. Phương án A có thể dùng mapping rõ từ mã lưu trữ sang mã domain và hỗ trợ giai đoạn migration:

~~~java
// adapters/persistence/OrderStatusCodec.java
package adapters.persistence;

import domain.OrderStatus;

public final class OrderStatusCodec {
    public OrderStatus decode(String code) {
        return switch (code) {
            case "DRAFT" -> OrderStatus.DRAFT;
            case "CONFIRMED" -> OrderStatus.CONFIRMED;
            case "SHIPPED", "DISPATCHED" ->
                    OrderStatus.DISPATCHED;
            case "CANCELLED" -> OrderStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                    "UNKNOWN_STORED_STATUS"
            );
        };
    }
}
~~~

Ví dụ này giả định **SHIPPED** là mã legacy cùng nghĩa với DISPATCHED. Điều đó chỉ đúng khi nghiệp vụ xác nhận; mapper không được tự coi hai trạng thái khác nhau là tương đương vì chúng nghe có vẻ gần nghĩa.

Phương án B cũng có thể dùng AttributeConverter thay cho EnumType.STRING để giữ mã lưu trữ độc lập tên enum, nhưng converter là thành phần ORM và cần được test theo phiên bản provider. Việc cần converter phức tạp là một tín hiệu domain và storage bắt đầu có nhịp thay đổi khác nhau.

### 12.3. Thời gian

Thời điểm tạo đơn là **instant**; ngày sinh hay ngày nghỉ phép có thể là **calendar date**. Mapping từ SQL TIMESTAMP, TIMESTAMP WITH TIME ZONE hoặc BIGINT epoch cần thống nhất precision, timezone và nullability.

Không tự cộng/trừ múi giờ tại mapper nếu database đã lưu instant UTC. Nếu cần một lịch hẹn “9 giờ sáng theo giờ địa phương”, domain nên có kiểu mang đủ date, local time, timezone và quy tắc xử lý DST. Presenter mới là nơi chọn định dạng cho người xem.

### 12.4. Dữ liệu lịch sử không hợp lệ

Khi mapper đọc một OrderRow có address null, status lạ hoặc total âm, các lựa chọn cần được quyết định theo chính sách:

1. **Fail fast** và giám sát dữ liệu hỏng, tránh biến thành dữ liệu nghiệp vụ giả.
2. Thực hiện **migration dữ liệu** có kiểm chứng để chuyển trạng thái cũ sang mới.
3. Dùng **compatibility mapper** có phiên bản, chấp nhận định dạng cũ trong thời gian chuyển tiếp khi semantics được xác nhận.
4. Trong một use case phục hồi riêng, biểu diễn trạng thái “cần kiểm tra” nếu đó là khái niệm thật sự của miền.

Không nên áp dụng mặc định “null total = 0”, “unknown status = PAID” hoặc “địa chỉ thiếu thì dùng địa chỉ chủ tài khoản”. Những fallback này có thể vi phạm tiền bạc, quyền và chính sách giao hàng.

## 13. Khung quyết định: khi nào chọn phương án nào?

Không nên quyết định chỉ dựa trên sở thích “ít file” hay “thuần kiến trúc”. Hãy đánh giá **chi phí hiện tại** và **độ nhạy với những thay đổi dự kiến**.

### 13.1. Câu hỏi đánh giá trước khi chọn

| Câu hỏi | Nếu câu trả lời là “có” | Gợi ý ảnh hưởng |
| --- | --- | --- |
| Miền có nhiều invariant, state machine và hành vi phức tạp? | Entity cần bảo vệ chính sách mạnh | Nghiêng về **A** |
| Domain cần build/test mà không mang ORM dependency? | Có quy định module boundary rõ | **A** gần như bắt buộc |
| Cần đổi provider/DB hoặc chạy nhiều adapter lưu trữ? | Schema/lifecycle có khả năng khác nhau | Nghiêng về **A** |
| Database đã có legacy schema khó khớp miền? | Nhiều mã legacy, join table, cột kỹ thuật | Nghiêng về **A** |
| Tính năng chủ yếu CRUD, model gần tương ứng từng bảng? | Ít business invariant, ít biến động | **B** có thể kinh tế hơn |
| Dự án nhỏ, hạn chế thời gian và một ORM ổn định? | Chi phí mapper có thể không đáng | Cân nhắc **B** |
| Cần lazy graph/dirty checking trong transaction phức tạp? | ORM lifecycle được dùng có chủ đích | **B** thuận tiện nhưng cần kiểm soát |
| Có nhiều luồng đọc phục vụ UI riêng? | Không cần aggregate cho mỗi query | Read projection, thường **độc lập** lựa chọn A/B |
| Có dữ liệu nhạy cảm, ràng buộc kiểm toán, transaction nhiều bước? | Hậu điều kiện nghiêm ngặt | Ưu tiên mô hình dễ kiểm chứng; thường **A** |
| Các schema và quy tắc nghiệp vụ đổi cùng nhịp? | Cùng một đội quản lý vòng đời | **B** có thể đủ tốt |

### 13.2. Ba tình huống thực tế

**Tình huống 1 — ứng dụng quản trị cấu hình đơn giản.** Một màn hình quản lý danh mục với ba field, không có quan hệ phức tạp và chỉ một database. Dùng entity có annotation trực tiếp cộng repository port có thể là lựa chọn thực dụng. Nhưng vẫn cần kiểm tra input, phân quyền và không phơi bày JPA entity trực tiếp ra API.

**Tình huống 2 — hệ thống thanh toán hoặc đơn hàng có vòng đời phức tạp.** Entity có nhiều rule, value object, trạng thái cần ghi có điều kiện, và có thể tích hợp nhiều hệ thống. Persistence model riêng thường tạo biên bảo vệ đáng giá: lỗi ORM/schema không kéo chính sách miền theo một cách vô thức.

**Tình huống 3 — hệ thống legacy đang dùng annotated entity khắp nơi.** Chưa chắc tách toàn bộ ngay lập tức là hợp lý. Có thể giữ entity hiện tại, tạo input/output boundary cho use case mới, giảm truy cập ORM trong controller và từng bước tách domain cho những aggregate có nhiều thay đổi hoặc nhiều lỗi. Chiến lược chuyển đổi tăng dần ít rủi ro hơn thay toàn bộ object graph trong một lần.

### 13.3. Một ma trận đánh giá thực dụng

Có thể gán từng tiêu chí mức **Thấp / Trung bình / Cao** cho rủi ro và chi phí, thay vì tự cộng điểm để có vẻ chính xác:

| Tiêu chí đo | Bằng chứng nên thu thập |
| --- | --- |
| **Mức thay đổi nghiệp vụ** | Số rule thay đổi trong các sprint, lỗi do setter bypass invariant |
| **Mức thay đổi schema** | Số migration, thay cột/bảng, lỗi tương thích dữ liệu cũ |
| **Chi phí mapper** | Số loại mapping, số dòng handwritten, tỉ lệ lỗi mapping, công cụ hỗ trợ |
| **Hiệu năng** | Query count, p95/p99 latency, số row fetch, bộ nhớ, profile CPU |
| **Độ phụ thuộc ORM** | Domain import graph, code gọi lazy collection, logic trong callback |
| **Khả năng test độc lập** | Test domain chạy không có database? Integration test mapping đáng tin cậy? |
| **Ranh giới tổ chức** | Nhóm sở hữu domain khác nhóm sở hữu persistence? Yêu cầu build/module? |
| **Rủi ro chuyển đổi** | Số luồng phụ thuộc entity, dữ liệu lịch sử, transaction, API public |

Quyết định nên ghi lại bằng **ADR (Architecture Decision Record)** ngắn: bối cảnh, phương án, lý do, hệ quả chấp nhận và điều kiện xem xét lại. Không cần một “định luật” rằng mọi entity trên 10 trường đều phải tách.

## 14. Thiết kế kiểm thử để chứng minh lợi ích và rủi ro

Một lựa chọn kiến trúc tốt cần được xác minh bằng test đúng ranh giới. Cả A và B đều cần **domain tests, mapping/ORM integration tests, concurrency tests**; loại test và mức độc lập khác nhau.

### 14.1. Unit test domain không dùng ORM của phương án A

~~~java
// test/domain/OrderTest.java — JUnit 5
package domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    private DeliveryAddress original() {
        return new DeliveryAddress(
                "12 Duong A", "Ha Noi", "100000", "VN"
        );
    }

    private DeliveryAddress nextAddress() {
        return new DeliveryAddress(
                "23 Duong B", "Ha Noi", "100000", "VN"
        );
    }

    @Test
    void draftCanChangeAddress() {
        Order order = Order.restore(
                "O-1", "C-1", OrderStatus.DRAFT,
                original(), new MoneyVnd(200_000)
        );

        order.changeDeliveryAddress(nextAddress());
        assertEquals(nextAddress(), order.address());
    }

    @Test
    void dispatchedCannotChangeAddress() {
        Order order = Order.restore(
                "O-2", "C-1", OrderStatus.DISPATCHED,
                original(), new MoneyVnd(200_000)
        );

        assertThrows(
                IllegalStateException.class,
                () -> order.changeDeliveryAddress(nextAddress())
        );
        assertEquals(original(), order.address());
    }

    @Test
    void invalidAddressCannotExist() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new DeliveryAddress(
                        "", "Ha Noi", "100000", "VN"
                )
        );
    }
}
~~~

Test trên kiểm tra quy tắc **khi nào đổi được địa chỉ**, không khởi tạo Spring context và không cần database. Với phương án B, hành vi vẫn có thể được unit test bằng constructor nghiệp vụ; nhưng thêm kiểm thử JPA để xác minh ORM khôi phục entity đúng và @PostLoad/field access không bypass ràng buộc.

### 14.2. Test application bằng fake repository

~~~java
// test/application/ChangeDeliveryAddressTest.java
package application;

import domain.DeliveryAddress;
import domain.MoneyVnd;
import domain.Order;
import domain.OrderStatus;
import org.junit.jupiter.api.Test;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

class ChangeDeliveryAddressTest {
    @Test
    void concurrentUpdateDoesNotReportSuccess() {
        Order order = Order.restore(
                "O-3", "C-3", OrderStatus.CONFIRMED,
                new DeliveryAddress(
                        "A", "Ha Noi", "100000", "VN"
                ),
                new MoneyVnd(50_000)
        );

        OrderRepository fake = new OrderRepository() {
            @Override
            public Optional<LoadedOrder> findById(String id) {
                return Optional.of(new LoadedOrder(order, 7));
            }

            @Override
            public SaveOutcome saveAddressIfVersionMatches(
                    String id, long version, DeliveryAddress address
            ) {
                assertEquals("O-3", id);
                assertEquals(7, version);
                return SaveOutcome.CONFLICT;
            }
        };

        var result = new ChangeDeliveryAddress(fake).execute(
                "O-3", "C-3",
                new DeliveryAddress(
                        "B", "Ha Noi", "100000", "VN"
                )
        );
        assertEquals(
                ChangeDeliveryAddress.Result.CONCURRENT_CHANGE,
                result
        );
    }
}
~~~

Fake chứng minh use case **không báo thành công khi port trả CONFLICT**. Nó không chứng minh JPA adapter thật phát hiện concurrency. Test application với fake nên được kết hợp với test database bên dưới.

### 14.3. Mapping contract test

Với phương án A, các case quan trọng:

| Ca kiểm thử | Điều phải đúng |
| --- | --- |
| Row hợp lệ → domain | ID, status, address, MoneyVnd và version được khôi phục đúng |
| Domain thay địa chỉ → lưu → đọc lại | Bất biến vẫn đúng, địa chỉ không đổi nghĩa |
| Row có status không nhận diện | Mapper từ chối dữ liệu hỏng, không giả thành DRAFT |
| Row có tiền âm hoặc NULL sai schema | Không tạo Order hợp lệ giả |
| Row có địa chỉ thiếu countryCode | Domain VO từ chối, adapter ghi nhận lỗi dữ liệu |
| BIGINT sát giới hạn | Không làm tròn âm thầm hoặc overflow |
| Migration từ mã enum cũ | Codec tương thích đúng policy đã xác nhận |
| Ràng buộc column length/charset | Dấu tiếng Việt và Unicode không bị cắt/trùng |
| Nạp lại cùng ID sau sửa dữ liệu | Không dựa nhầm vào object managed cũ |

**Cách thực hiện:** với JPA adapter, kiểm thử trên database có cùng khả năng/semantics với môi trường triển khai, thực hiện insert qua fixture SQL hoặc persistence factory, rồi gọi repository adapter và xác minh domain. Không dùng một fake mapper hoàn toàn giống code production để “chứng minh” mapper đúng — vì hai bên có thể lặp cùng sai sót.

### 14.4. Transaction và optimistic concurrency test

Một integration test quan trọng:

1. Tạo Order CONFIRMED có version 7.
2. Hai transaction độc lập đều đọc version 7.
3. Transaction A đổi địa chỉ và commit.
4. Transaction B cố ghi theo version 7.
5. Xác nhận B báo conflict hoặc ném optimistic lock được adapter/transaction boundary chuẩn hóa; **không** ghi đè địa chỉ của A.
6. Đọc lại row và kiểm tra version/trạng thái/địa chỉ cuối.

Không chỉ thử lần lượt hai lời gọi trong cùng persistence context: ORM có first-level cache, một shared transaction hoặc cùng EntityManager có thể che các tương tác concurrent thật. Test nên dùng **hai transaction/persistence context riêng** và nắm rõ ranh giới commit.

### 14.5. Test lifecycle khi dùng model có annotation

Nếu chọn B, ngoài domain test hãy test:

- JPA có tạo và load entity qua protected no-arg constructor đúng không?
- Các field private được nạp đúng khi dùng AccessType.FIELD?
- @PostLoad phát hiện dữ liệu sai và không gây lazy loading ngoài ý muốn?
- Thay đổi qua phương thức nghiệp vụ có được dirty checking lưu tại commit không?
- Entity detached thay đổi trong bộ nhớ có bị hiểu nhầm là đã lưu không?
- @Version có phát hiện concurrent updates trong điều kiện thật không?
- Proxy/lazy collection có làm method domain gọi SQL bất ngờ không?
- Cấu hình equals/hashCode có ổn định với ID và proxy không?

Chỉ chạy unit test trực tiếp constructor không thể chứng minh phần JPA lifecycle này.

### 14.6. Architecture test

Nếu chọn A và yêu cầu domain phải độc lập persistence, có thể dùng ArchUnit:

~~~java
// test/architecture/DomainArchitectureTest.java
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition
        .noClasses;

class DomainArchitectureTest {
    @Test
    void domainMustNotDependOnPersistenceFramework() {
        var rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "jakarta.persistence..",
                "org.hibernate..",
                "org.springframework.."
            );

        rule.check(new ClassFileImporter().importPackages("domain"));
    }
}
~~~

Trong codebase thật cần cấu hình vùng package và module phù hợp, đồng thời chặn application import persistence adapter. Với B, rule cấm jakarta.persistence trên domain **sẽ không pass theo thiết kế**; cần ADR chấp nhận phụ thuộc đó, test các giới hạn còn lại (ví dụ cấm trực tiếp Hibernate Session, repository implementation và database driver trong domain).

**Không vừa chọn B vừa giữ rule của A rồi bỏ qua test đỏ.** Kiến trúc được chọn và các ràng buộc tự động phải thống nhất.

## 15. Anti-pattern liên quan đến mapping và annotation

| Dấu hiệu | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Controller trả thẳng JPA entity ra JSON | Rò dữ liệu, lazy loading, vòng tham chiếu | Application result + presenter DTO |
| Domain mang @Entity và tự gọi EntityManager | Chính sách trộn với cơ chế hạ tầng | Repository port và adapter |
| Domain có public setter cho mọi trạng thái | Caller bypass business invariant | Hành vi có tên, guard, VO |
| Mapper dùng BeanUtils copy mọi field vô điều kiện | Ghi đè ID/version/status, khó kiểm soát | Mapping tường minh theo use case |
| Khôi phục dữ liệu hỏng rồi tự điền giá trị giả | Hậu điều kiện/số tiền sai | Fail fast, migration hoặc policy phục hồi |
| Dùng merge trên detached graph không kiểm soát | Có thể ghi đè field hoặc quan hệ không mong muốn | Ghi có điều kiện, tải managed row, cập nhật trường cho phép |
| Không xem xét @Version và transaction | Lost update/race | Optimistic lock hoặc conditional UPDATE |
| Catch mọi ORM exception và trả NOT_FOUND | Che lỗi DB thành kết quả nghiệp vụ | Phân loại lỗi hạ tầng riêng |
| Mapper luôn tạo full object graph cho list view | N+1 và bộ nhớ lớn | Read projection, fetch/batch strategy |
| Thay mọi ORM entity bằng domain object nhưng mapper tự viết 1:1 | Nhiều boilerplate không có khác biệt semantics | Đánh giá lại ranh giới và chi phí |
| Domain dùng kiểu LazyCollection của provider | Coupling runtime/compile-time | Nạp aggregate qua adapter hoặc đọc projection |
| Tự gọi transaction/flush trong domain behavior | Không thể kiểm thử/đổi lưu trữ dễ | Unit of work ở adapter/boundary |
| Đặt business event gửi email trong @PostUpdate | Side effect không rõ commit/retry | Use case điều phối/outbox sau commit |
| Chọn phương án dựa trên số file | Bỏ qua chi phí thay đổi, vận hành | ADR có tiêu chí và bằng chứng |

### Anti-pattern: annotation làm domain mất quyền quyết định

~~~java
// Không nên để REST body bind thẳng vào managed entity.
@org.springframework.web.bind.annotation.PutMapping("/orders/{id}")
public Order update(
        @org.springframework.web.bind.annotation.RequestBody
        Order incoming
) {
    return jpaRepository.save(incoming);
}
~~~

Client có thể gửi status, ownerId, total hoặc version tùy ý, tùy cách binding/mapping. Việc gắn @Entity không tự thực hiện authorization hoặc trạng thái hợp lệ. Controller phải chuyển request sang **input được giới hạn trường**, use case kiểm tra quyền và gọi hành vi miền, repository bảo vệ commit. Quy tắc này cần được giữ dù chọn A hay B.

## 16. Chuyển đổi giữa hai phương án một cách an toàn

### 16.1. Từ B sang A khi domain trở nên phức tạp

Một kế hoạch tăng dần có thể gồm:

1. **Ghi nhận hành vi hiện tại** bằng unit và integration tests, nhất là các luồng ngoài happy path.
2. **Định nghĩa repository port theo application**, không trả JpaRepository/EntityManager/ORM Page cho use case.
3. **Di chuyển logic nghiệp vụ quan trọng** vào domain entity/VO thuần, trước hết là các invariant thường bị bypass.
4. **Giữ annotated entity cũ làm persistence row**, đặt ở adapter, viết mapper để tạo domain model mới.
5. **Tách đường đọc danh sách thành projection** để tránh mapping nguyên aggregate khi không cần.
6. **Chuyển dần từng use case** sang domain thuần; không ép mọi endpoint thay cùng một lúc.
7. **Thêm test mapping, transaction và architecture rules**, so sánh hành vi trước/sau.
8. **Dọn code cũ** chỉ khi các kênh đã không còn phụ thuộc trực tiếp vào annotated domain entity.

Nếu muốn đổi tên class/package cùng lúc, nên ưu tiên tránh tác động lên schema trước. Việc di chuyển Java class thành OrderJpaRow **không nhất thiết phải đổi bảng/column**; giữ schema ổn định trong giai đoạn refactor giúp giảm rủi ro.

### 16.2. Từ A sang B khi chi phí mapping không đáng

Nếu một ứng dụng chỉ có CRUD đơn giản và hai model song song đang gây nhiều cập nhật lặp:

1. Kiểm tra xem domain entity thực sự có hành vi/VO và bất biến nào cần giữ.
2. Đánh giá ràng buộc module: có cho phép domain import JPA không?
3. Lập ADR với các tradeoff được chấp nhận.
4. Tạo entity annotated nhưng **không thêm setter công khai chỉ để ORM hoạt động**, dùng access strategy phù hợp.
5. Tách request DTO và response DTO, không để HTTP bind/serialize entity trực tiếp.
6. Viết integration tests về hydration, optimistic locking, lazy loading và transactions.
7. Loại mapper cũ khi hành vi được chứng minh tương đương và không làm mất lịch sử dữ liệu.

Tự động hóa mapping không phải lý do duy nhất để giữ A; ngược lại, việc xóa một mapper không bù được nguy cơ nếu domain phải mang nhiều chi tiết ORM không phù hợp.

### 16.3. Khi có cả hai kiểu trong một dự án

Hoàn toàn có thể dùng **A cho aggregate giàu nghiệp vụ** và **B cho bảng cấu hình/CRUD đơn giản** trong cùng một hệ thống. Nhưng cần quy ước rõ:

- Domain core nào phải không có ORM dependency?
- Persistence entity nào được phép đi qua port và tới layer nào?
- Khi nào một JPA entity có thể xuất hiện trong application? Nếu muốn nghiêm ngặt, câu trả lời là **không**.
- Điều gì khiến một loại dữ liệu chuyển từ B sang A?
- Test nào bắt buộc trước khi thay mapping?

**Tính nhất quán của tiêu chí** quan trọng hơn việc tất cả class trong codebase giống nhau về hình thức.

## 17. Bài tập vận dụng: ví điện tử và sổ giao dịch

Một hệ thống ví điện tử đang dùng class Wallet duy nhất với annotation @Entity, gồm các field:

~~~text
wallet_id: UUID
owner_id: UUID
balance_minor_units: BIGINT
currency: VARCHAR(3)
status: ACTIVE | FROZEN | CLOSED
version: BIGINT
~~~

Controller hiện tại đọc Wallet qua JpaRepository rồi trực tiếp setBalance và setStatus. Yêu cầu mới: chỉ ví ACTIVE được chuyển tiền; số dư không âm; hai lệnh chuyển tiền đồng thời không được tiêu quá số dư; mỗi giao dịch phải có lịch sử bất biến; sẽ bổ sung một gateway thanh toán bên ngoài.

**Yêu cầu bài tập:**

1. Chỉ ra ít nhất năm rủi ro khi giữ cách controller thao tác trực tiếp lên @Entity.
2. Đề xuất **domain Wallet** có hành vi debit, credit, freeze cùng Money value object, identity và invariant.
3. Thiết kế WalletRepository port, LoadedWallet/version và persistence model riêng; chỉ ra trường hợp có thể chấp nhận dùng Wallet @Entity trực tiếp.
4. Vẽ hướng phụ thuộc mã nguồn của controller → use case → repository port, JPA adapter → port/domain, payment adapter → gateway port.
5. Thiết kế hậu điều kiện ghi đồng thời số dư ví và bản ghi ledger theo một transaction; chỉ ra cách xử lý optimistic locking hoặc conditional UPDATE.
6. Nếu payment gateway xác nhận giao dịch trước khi DB commit và response bị timeout, mô tả trạng thái trung gian, idempotency và quy trình đối soát; không tự tuyên bố rollback hệ thống ngoài.
7. Viết bảng kiểm thử: không đủ số dư, ví FROZEN, amount âm, hai request cùng version, dữ liệu lưu trữ hỏng, mapping Money/currency, lỗi gateway, transaction rollback và callback trùng.
8. Đề xuất ADR chọn A hay B có lý do dựa trên thay đổi nghiệp vụ, kiểm toán, concurrency và ràng buộc module.

### Gợi ý trả lời

Với ví điện tử, rủi ro cao của **số dư và tính nhất quán** thường làm phương án A có lợi thế: Wallet domain thuần bảo vệ hành vi, WalletJpaRow là schema/ORM model, mapper kiểm tra số dư và currency, repository port quy định save-if-version, ledger/outbox nằm trong transaction được thiết kế rõ. Nhưng tách model **không tự đảm bảo** chuyển tiền nguyên tử: phải có transaction/locking/unique idempotency constraints trong adapter và kiểm thử cạnh tranh thực tế.

Một hệ thống nhỏ vẫn có thể chọn B khi có kiểm soát nghiêm các hành vi, hạn chế setter, test đủ concurrency và chấp nhận JPA dependency trong domain. Tuy nhiên, với yêu cầu ledger bất biến và khả năng tích hợp nhiều hệ thống, chi phí coupling thường lớn hơn lợi ích tiết kiệm vài mapper. Quyết định nên được ghi thành ADR và xem xét lại khi nhu cầu thay đổi.

## 18. Tổng kết: chọn ranh giới theo lý do thay đổi

**Model lưu trữ riêng** giúp domain và use case không bị chi phối bởi cấu trúc bảng, annotation, proxy và lifecycle ORM. Đổi lại phải viết/duy trì mapper, quản lý identity, version, quan hệ và các bài kiểm thử dữ liệu. **Domain model có annotation trực tiếp** giúp giảm mã mapping và khai thác dirty checking nhanh, nhưng đưa một phần cơ chế lưu trữ vào entity, có thể khiến bất biến và hướng phụ thuộc khó bảo vệ hơn.

Đừng đồng nhất số lượng class với chất lượng kiến trúc. Hãy chọn theo **độ phức tạp nghiệp vụ, tốc độ thay đổi, mức độc lập cần thiết, hiệu năng thực tế và năng lực kiểm thử**. Dù chọn phương án nào, controller không được sửa entity tùy ý, repository port không nên để lộ framework, persistence phải bảo vệ commit/concurrency, và use case/domain phải giữ quyền quyết định các quy tắc nghiệp vụ. Đó là cách áp dụng **Dependency Rule** thực chất để hệ thống vẫn dễ thay đổi khi database và framework thay đổi.
