# Chọn mức cô lập phù hợp khi dùng Spring Boot, JPA hoặc framework tương tự

**Clean Architecture không yêu cầu phải loại bỏ Spring Boot hoặc JPA.** Nó yêu cầu đặt **chính sách nghiệp vụ** vào vị trí không bị những công nghệ đó chi phối quá mức. Spring Boot có thể tiếp tục cung cấp HTTP routing, security, dependency injection, transaction, observability và lifecycle; JPA có thể cung cấp object-relational mapping và persistence. Câu hỏi kiến trúc cần trả lời không phải “có dùng framework hay không”, mà là **mức độ nào của code phía trong được phép biết framework, và đổi công nghệ sẽ làm thay đổi bao nhiêu chính sách nghiệp vụ?**

Ví dụ một hệ thống đăng ký lớp học đang dùng `@RestController`, `@Service`, `JpaRepository` và `@Entity`. Ở một ứng dụng CRUD nội bộ nhỏ, việc một service gọi Spring Data repository có thể chấp nhận được. Nhưng nếu quy tắc xét điều kiện, giữ chỗ và xác nhận đăng ký ngày càng phức tạp, một class `EnrollmentService` dùng trực tiếp `EntityManager`, ném `DataIntegrityViolationException` vào controller và dựa trên lazy loading để quyết định chính sách sẽ làm lõi phụ thuộc framework. Khi chuyển REST sang message consumer, thay ORM hay kiểm thử use case mà không khởi động Spring context, sự phụ thuộc này trở thành chi phí thực.

Bài thuộc chương **Framework và hạ tầng** của module Clean Architecture. Mục tiêu là chọn **mức cô lập có chủ đích** giữa domain/application với Spring Boot, JPA và công nghệ tương tự; thiết kế entity, use case, boundary, adapter, composition root, và kiểm thử hướng phụ thuộc theo **Dependency Rule**. Bài không đặt “tách tối đa” làm mục tiêu tự thân. Thay vào đó, người học đánh giá tính phức tạp miền, nhịp thay đổi, chi phí mapping và mức bảo đảm giao dịch để chọn giải pháp **đủ bảo vệ chính sách, nhưng không tạo kiến trúc hình thức**.

## 1. “Mức cô lập” ở đây là cô lập điều gì?

Có hai loại “isolation” rất dễ bị lẫn khi làm việc với JPA:

- **Cô lập kiến trúc (*architectural isolation*)**: mức độ entity/use case **không phụ thuộc** API, annotation, lifecycle và mô hình dữ liệu của Spring/JPA. Đây là **chủ đề chính** của bài.
- **Mức cô lập giao dịch (*transaction isolation level*)**: mức `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE` hoặc tương đương; quy định những lịch thực thi/read/write nào được phép trong database. Nó ảnh hưởng tới tính nhất quán, **không tự biến application thành độc lập framework**.

Một application có thể chạy giao dịch `SERIALIZABLE` nhưng vẫn vi phạm Dependency Rule vì domain import `EntityManager`. Ngược lại, application có thể có domain thuần Java nhưng dùng `READ_COMMITTED` với locking/conditional update phù hợp để giữ bất biến.

### Những dạng phụ thuộc cần nhận diện

| Dạng phụ thuộc | Ví dụ | Câu hỏi kiến trúc |
| --- | --- | --- |
| **Import khi biên dịch** | `application` import `org.springframework...`, `jakarta.persistence...` | Nếu bỏ framework, use case có phải sửa không? |
| **Shape của dữ liệu** | Use case nhận `OrderJpaEntity` hoặc `Pageable` | Ngôn ngữ miền có đang bị ORM/web API quyết định không? |
| **Vòng đời và proxy** | Dựa vào open session, lazy association, transactional proxy | Có thể gọi use case trực tiếp trong unit test mà vẫn đúng không? |
| **Lỗi hạ tầng** | `DataAccessException` rò qua port | Chính sách có bị buộc hiểu driver/constraint SQL không? |
| **Ranh giới transaction** | `@Transactional` trên service, propagation, flush | Những tác dụng phụ cần nguyên tử được điều phối ở đâu? |
| **Wiring/runtime** | `@Configuration`, DI container, application startup | Ai chọn implementation; phía trong có tự tạo adapter không? |
| **Hệ thống build** | Domain module phụ thuộc Spring starter | Dependency Rule được thực thi hay chỉ ghi trên sơ đồ? |

Một phụ thuộc “nhỏ” có thể vẫn là một quyết định hợp lý. Ví dụ `@Transactional` trên application service giúp triển khai nhanh, nhưng tạo sự phụ thuộc vào **Spring transaction interception**. Nhóm cần biết trade-off, thay vì tuyên bố mọi annotation đều sai hoặc mọi annotation đều vô hại.

## 2. Dependency Rule là tiêu chuẩn, không phải số lượng folder

```mermaid
flowchart LR
    Client["REST / Batch / CLI"] --> InAdapter["Spring Controller / input adapter"]
    InAdapter --> InPort["ChangeDeliveryAddress input boundary"]
    Handler["ChangeDeliveryAddress use case"] --> InPort
    Handler --> Domain["Order / DeliveryAddress"]
    Handler --> OutPort["OrderStore output port"]
    JpaAdapter["JpaOrderStore adapter"] --> OutPort
    JpaAdapter --> Domain
    JpaAdapter --> Jpa["Spring Data JPA / EntityManager"]
    Jpa --> Db[("Database")]
    Root["Spring Boot composition root"] --> InAdapter
    Root --> Handler
    Root --> JpaAdapter
```

Sơ đồ cho thấy **quan hệ trách nhiệm và hướng phụ thuộc**. Use case gọi output port ở runtime; adapter hiện thực port đó, nên trong mã nguồn **adapter phụ thuộc interface do phía trong sở hữu**, không có import ngược.

Với mức cô lập tương đối chặt:

```text
domain/
  Order.java
  DeliveryAddress.java
  OrderStatus.java
    Không import org.springframework.*, jakarta.persistence.*

application/
  ChangeDeliveryAddress.java
  ChangeDeliveryAddressHandler.java
  OrderStore.java
  ChangeAddressCommand.java
  ChangeAddressResult.java
    Phụ thuộc domain, không phụ thuộc web/JPA.

adapters/in/http/
  ChangeAddressController.java
    Phụ thuộc input boundary, Spring MVC/Security.

adapters/out/jpa/
  OrderRecord.java
  SpringOrderJpaRepository.java
  JpaOrderStore.java
  OrderRecordMapper.java
    Phụ thuộc application port + domain + JPA.

bootstrap/
  Application.java
  UseCaseConfiguration.java
    Cấu hình Spring và chọn implementation.
```

**Tên thư mục không bảo đảm hướng phụ thuộc.** Nếu `application/ChangeDeliveryAddressHandler.java` import `JpaOrderStore`, thì dù file đặt đúng folder, chính sách vẫn phụ thuộc adapter. Ngược lại, dự án một module Java với package rules chặt và architecture tests vẫn có thể cô lập tốt dù chưa tách Maven/Gradle modules.

### Ranh giới nào đang được bảo vệ?

- **Domain**: bất biến, value object, entity, quy tắc chuyển trạng thái.
- **Application**: mục tiêu tác nhân, điều phối use case, input/output port và kết quả nghiệp vụ.
- **Interface adapters**: chuyển HTTP/JSON/principal và kết quả thành giao thức; chuyển row/ORM entity thành domain model.
- **Frameworks/infrastructure**: Spring Boot, Spring Data JPA, database driver, Spring Security, message broker, configuration.
- **Composition root**: tạo object, chọn implementation, cấu hình transaction/exception mapping.

Với Spring Boot, interface adapter và infrastructure thường đều được triển khai trong ứng dụng Spring; điều này **không có nghĩa** phải đưa API Spring xuống domain.

## 3. Bốn mức cô lập có thể chọn

Không có chuẩn phổ quát bắt buộc gọi tên các mức sau. Đây là **thang đánh giá thực dụng** để nhóm lựa chọn.

### Mức 0 — Framework-centric, controller/service gọi persistence trực tiếp

```java
// Ví dụ nhanh nhưng coupling cao: controller biết repository JPA
@RestController
class OrdersController {
    private final SpringDataOrderRepository orders;

    OrdersController(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    @PatchMapping("/orders/{id}/address")
    void changeAddress(@PathVariable UUID id, @RequestBody Map<String, String> body) {
        var entity = orders.findById(id).orElseThrow();
        entity.setAddressLine1(body.get("line1"));
        orders.save(entity);
    }
}
```

Ưu điểm: ít lớp, có thể hoàn thành CRUD/demo rất nhanh. Nhược điểm: validation, authorization, transaction và quy tắc “được đổi địa chỉ khi nào” dễ nằm rải rác trong controller; HTTP, JPA và chính sách bị trộn.

**Chỉ phù hợp** với thử nghiệm nhỏ, thao tác ít chính sách hoặc code ngắn hạn mà chi phí thay đổi được chấp nhận rõ. Với tác dụng phụ quan trọng, multi-user concurrency hoặc nhiều kênh truy cập, đây thường là nền tảng khó giữ đúng.

### Mức 1 — Spring service làm application layer, dùng JPA thuận tiện

```java
@Service
public class ChangeAddressService {
    private final SpringDataOrderRepository orders;

    public ChangeAddressService(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void change(UUID id, AddressInput input) {
        var order = orders.findById(id).orElseThrow();
        order.changeAddress(input);
        // ORM dirty checking persist state khi transaction flush/commit.
    }
}
```

Đây là lựa chọn phổ biến: controller mỏng, logic tập trung vào service, `@Transactional` đặt ở boundary dễ hiểu, JPA tự quản lý object state. **Không nên mặc định chê là sai.** Nếu miền đơn giản, ít thay ORM, team quen Spring và chi phí mapping không đáng, có thể là điểm cân bằng tốt.

Nhưng application service import Spring và Spring Data API; `order` nhiều khả năng là JPA-managed entity. Test unit logic có thể vẫn chạy, nhưng những điều kiện phụ thuộc transaction proxy, lazy loading, flush và dirty checking đòi test trong Spring/JPA. Nếu domain phức tạp hơn, cần xem việc dùng một model cho cả DB và miền có bắt đầu gây hại không.

### Mức 2 — Domain/application thuần Java, framework trong adapter

```text
HTTP / Spring MVC adapter
          |
          v
Application input port --> Use case thuần Java
                              |
                              v
                      OrderStore output port
                              ^
                              |
                   Spring Data JPA adapter
                              |
                        ORM entity / DB
```

Domain và use case không import Spring/JPA. Adapter JPA có entity lưu trữ riêng và mapper. Spring Boot được giữ cho bootstrap, controller, transaction và infrastructure. Đây là **mức cô lập thực chất, thường có ích** khi quy tắc nghiệp vụ có tuổi thọ dài hơn lựa chọn ORM/framework hoặc có nhiều input/output adapter.

Chi phí: thêm interface, mapper, model và các quyết định về transaction boundary; cần test sự tương thích giữa ORM model và domain model. Nếu chỉ có một màn hình CRUD cực đơn giản, chi phí này có thể chưa đem lại giá trị đủ lớn.

### Mức 3 — Ranh giới được thực thi bằng module, build và kiểm thử kiến trúc

Tiếp tục mức 2 nhưng bổ sung **cơ chế ngăn vi phạm**:

```text
:domain         (không cần Spring/JPA)
    ^
    |
:application    (phụ thuộc :domain)
    ^
    |
:adapters       (phụ thuộc :application và :domain)
    ^
    |
:boot           (phụ thuộc adapters, cấu hình Spring)
```

Có thể dùng multi-module Maven/Gradle, Java module boundaries khi thích hợp, package conventions và ArchUnit/dependency tests. Không cần biến thành microservices: **modular monolith** vẫn có thể đạt mức này.

Mức 3 phù hợp khi có nhiều nhóm, codebase lớn, vòng đời dài, dễ bị import ngược hoặc cần chứng minh độc lập một cách liên tục. Chi phí nằm ở cấu hình build, module API, packaging, test fixtures, vòng đời dependency và sự phối hợp đội ngũ.

### So sánh tổng hợp

| Tiêu chí | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
| --- | --- | --- | --- | --- |
| Entity thuần domain | Thường không | Có thể một phần | Có | Có |
| Use case không import Spring | Thường không | Thường không | Có | Có |
| JPA model tách khỏi domain | Ít khi | Tùy chọn | Thường có | Thường có |
| Output port độc lập ORM | Ít khi | Có thể | Có | Có |
| Test nghiệp vụ không khởi động Spring | Khó | Tùy code | Thuận lợi | Thuận lợi và được bảo vệ |
| Thay ORM/schema ít ảnh hưởng chính sách | Thấp | Trung bình | Cao hơn | Cao hơn, kèm kiểm tra |
| Chi phí khởi đầu | Thấp nhất | Thấp | Trung bình | Cao hơn |
| Ngăn import ngược tự động | Không | Ít | Phụ thuộc kỷ luật | Có thể thực thi qua build/tests |

Các mức là **phổ lựa chọn**, không phải điểm trưởng thành để “leo cấp” bằng mọi giá. Một sản phẩm có thể dùng mức 1 ở module quản lý cấu hình đơn giản và mức 2–3 ở module giao dịch quan trọng. Mục tiêu là đặt ranh giới **nơi thay đổi hoặc chính sách cần được bảo vệ**, không nhân bản boilerplate đồng đều.

## 4. Ra quyết định theo rủi ro và chi phí thay đổi

Trước khi chọn mức cô lập, hỏi:

1. **Luật nghiệp vụ có phức tạp và thay đổi thường xuyên không?** Nếu có nhiều trạng thái, phân quyền, giá/tiền, concurrency và chính sách, nên giữ chúng trong entity/use case độc lập framework.
2. **Có nhiều kênh cùng dùng use case không?** HTTP, event consumer, CLI, batch, GraphQL là dấu hiệu nên chuẩn hóa input boundary/application result.
3. **Có nhiều adapter cần thay không?** Thay ORM, thêm search index, API đối tác hoặc storage theo tenant khiến output port có giá trị.
4. **JPA lifecycle đang ảnh hưởng quyết định nghiệp vụ chưa?** Lazy proxy, dirty checking, flush timing, entity manager state hay exception driver là tín hiệu coupling tăng.
5. **Có yêu cầu kiểm thử nhanh, deterministic không?** Nếu use case thuần Java có thể test với fake port trong vài mili giây, chi phí feedback giảm đáng kể.
6. **Có bao nhiêu người/nhóm cùng sửa?** Khi module bị import ngược thường xuyên, mức 3 giúp bảo vệ quyết định qua CI.
7. **Chi phí mapping có đáng không?** Với data-centric CRUD ít invariant, thêm domain model thứ hai có thể làm tăng thời gian mà không cải thiện đúng đắn.
8. **Tác dụng phụ và độ tin cậy quan trọng đến đâu?** Thanh toán, giữ chỗ, hoàn phí, quản lý quyền cần contract giao dịch, idempotency và lỗi hạ tầng rõ hơn.
9. **Có giới hạn hiệu năng không?** Domain mapping cần tránh load aggregate lớn cho query danh sách; có thể kết hợp write-side domain với read projection.
10. **Có đủ năng lực vận hành kiểm thử các ranh giới không?** Port đẹp nhưng adapter sai transaction/concurrency vẫn gây hỏng dữ liệu.

### Ma trận lựa chọn theo tình huống

| Bối cảnh | Mức khởi đầu hợp lý | Điều kiện nâng mức |
| --- | --- | --- |
| Prototype vài endpoint CRUD, không tồn tại lâu | 0–1, có kiểm soát | Xuất hiện nghiệp vụ, người dùng thật hoặc dữ liệu khó sửa |
| Ứng dụng nội bộ ổn định, một nhóm, ít policy | 1 | Logic nghiệp vụ rò vào controller/ORM lifecycle |
| Core quản lý đơn, đăng ký, tài chính, giữ chỗ | 2 | Nhiều nhóm sửa/import ngược hoặc yêu cầu governance |
| Hệ thống nhiều kênh, DB/ORM có khả năng đổi | 2 | Build cần ngăn coupling tái diễn |
| Modular monolith lớn, nhiều đội | 3 có chọn lọc | Giữ architecture tests và dependency graph |
| Query/reporting nhiều, không có hành vi miền phức tạp | 1 hoặc query adapter chuyên biệt | Có workflow ghi yêu cầu domain rules rõ |
| Bắt đầu migration legacy Spring/JPA | Đi từng use case lên 2 | Không nhất thiết viết lại toàn bộ ORM/entity một lần |

**Quy tắc thực dụng:** chọn *mức thấp nhất vẫn bảo vệ được bất biến và các hướng thay đổi quan trọng*. Không định lượng bằng “dự án có bao nhiêu lớp”; đo bằng phạm vi sửa khi thay giao thức, quy tắc, ORM, database và khả năng test độc lập.

## 5. Tình huống xuyên suốt: đổi địa chỉ giao hàng trước khi đóng gói

Để thấy rõ mức 2, xét một module đơn hàng trong nền tảng số. Những quy tắc **minh họa**:

- **R1:** Khách chỉ sửa địa chỉ đơn của chính mình; không để lộ sự tồn tại của đơn khách khác.
- **R2:** Đơn ở trạng thái `PLACED` mới được sửa; `PACKING`, `SHIPPED`, `CANCELLED` không được sửa.
- **R3:** Địa chỉ cần dòng địa chỉ, thành phố và mã quốc gia hợp lệ theo quy tắc cấu trúc đã thống nhất; ví dụ này không xác nhận địa chỉ ngoài đời.
- **R4:** Khách gửi `expectedVersion`; nếu trạng thái đơn thay đổi giữa lúc xem và lưu, không được ghi đè.
- **R5:** Khi báo `CHANGED`, địa chỉ đã được cập nhật và commit; version tăng một đơn vị.
- **R6:** Khi địa chỉ không đổi, trả `UNCHANGED`, không tạo tác dụng phụ mới.
- **R7:** Lỗi database chưa xác định kết quả commit phải được biểu diễn khác với từ chối nghiệp vụ chắc chắn.

Từ những yêu cầu đó, use case cần `OrderStore.load(orderId)` và `updateAddressIfVersionMatches(...)`. **Chúng được suy ra từ use case**, không được tạo chỉ vì bảng `orders` có cột `address_line1`.

### Contract ở phía trong

| Thành phần | Nội dung nhận/trả | Không được biết |
| --- | --- | --- |
| `DeliveryAddress` | Giá trị địa chỉ hợp lệ, kiểm tra invariant | JSON, JPA embedded mapping, tên cột |
| `Order` | Identity, owner, status, version, hành vi đổi địa chỉ | `@Entity`, `EntityManager` |
| `ChangeDeliveryAddress` | Command và result theo ngôn ngữ nghiệp vụ | `ResponseEntity`, HTTP 409 |
| `OrderStore` | Tải order, conditional update với hậu điều kiện rõ | `JpaRepository`, `Pageable`, SQLSTATE |
| HTTP controller | Route, auth principal, mapping input/result | Câu SQL, cơ chế locking |
| JPA adapter | Mapping DB row, conditional update/transaction | Quy tắc nghiệp vụ ngoài contract |
| Spring configuration | Ghép use case và adapter | Không chứa chính sách quyết định đơn được sửa |

### 5.1. Cấu trúc code ví dụ

Các khối code tiếp theo biểu thị **các file Java khác nhau**. Ví dụ hướng tới Java 17+ và môi trường Spring Boot dùng namespace `jakarta.persistence`; nếu dự án ở thế hệ Spring/JPA khác, package API và cách cấu hình có thể khác. Mục đích là thể hiện **hợp đồng và dependency direction**, không cung cấp một repository ứng dụng đầy đủ.

```text
com.example.order
  domain/
    DeliveryAddress.java
    Order.java
    OrderStatus.java
    OrderSnapshot.java
  application/
    ChangeAddressCommand.java
    ChangeAddressResult.java
    ChangeDeliveryAddress.java
    ChangeDeliveryAddressHandler.java
    OrderStore.java
  infrastructure/jpa/
    OrderRecord.java
    SpringOrderJpaRepository.java
    OrderRecordMapper.java
    JpaOrderStore.java
  infrastructure/http/
    ChangeAddressController.java
  bootstrap/
    OrderUseCaseConfiguration.java
```

## 6. Domain thuần Java: entity không cần biết JPA

### 6.1. Value object thay vì các chuỗi tự do khắp nơi

```java
// domain/DeliveryAddress.java
package com.example.order.domain;

import java.util.Objects;

public record DeliveryAddress(
        String line1,
        String city,
        String postalCode,
        String countryCode
) {
    public DeliveryAddress {
        Objects.requireNonNull(line1, "line1");
        Objects.requireNonNull(city, "city");
        Objects.requireNonNull(postalCode, "postalCode");
        Objects.requireNonNull(countryCode, "countryCode");

        line1 = line1.trim();
        city = city.trim();
        postalCode = postalCode.trim();
        countryCode = countryCode.trim().toUpperCase(java.util.Locale.ROOT);

        if (line1.isEmpty() || city.isEmpty()
                || !countryCode.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("INVALID_DELIVERY_ADDRESS");
        }
    }
}
```

`DeliveryAddress` là value object bất biến. JPA adapter có thể lưu nó thành bốn cột, một embedded type hoặc JSON; lựa chọn đó **không làm thay đổi** kiểm tra domain. Chuỗi quốc gia có hai ký tự là một **quy tắc cấu trúc của ví dụ**, không xác minh rằng địa chỉ có giao được hàng hay không.

### 6.2. Domain Order có hành vi, không có annotation ORM

```java
// domain/OrderStatus.java
package com.example.order.domain;

public enum OrderStatus {
    PLACED, PACKING, SHIPPED, CANCELLED
}
```

```java
// domain/OrderSnapshot.java
package com.example.order.domain;

import java.util.UUID;

public record OrderSnapshot(
        UUID id,
        UUID customerId,
        long version,
        OrderStatus status,
        DeliveryAddress deliveryAddress
) {}
```

```java
// domain/Order.java
package com.example.order.domain;

import java.util.Objects;
import java.util.UUID;

public final class Order {
    public enum AddressChange { CHANGED, UNCHANGED, NOT_ALLOWED }

    private final UUID id;
    private final UUID customerId;
    private final long version;
    private final OrderStatus status;
    private DeliveryAddress deliveryAddress;

    private Order(OrderSnapshot state) {
        this.id = state.id();
        this.customerId = state.customerId();
        this.version = state.version();
        this.status = state.status();
        this.deliveryAddress = state.deliveryAddress();
    }

    public static Order rehydrate(OrderSnapshot state) {
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(state.id(), "id");
        Objects.requireNonNull(state.customerId(), "customerId");
        Objects.requireNonNull(state.status(), "status");
        Objects.requireNonNull(state.deliveryAddress(), "address");
        if (state.version() < 0 || state.version() == Long.MAX_VALUE) {
            throw new IllegalArgumentException("INVALID_ORDER_VERSION");
        }
        return new Order(state);
    }

    public AddressChange changeDeliveryAddress(DeliveryAddress next) {
        Objects.requireNonNull(next, "next");
        if (status != OrderStatus.PLACED) {
            return AddressChange.NOT_ALLOWED;
        }
        if (deliveryAddress.equals(next)) {
            return AddressChange.UNCHANGED;
        }
        deliveryAddress = next;
        return AddressChange.CHANGED;
    }

    public UUID id() { return id; }
    public UUID customerId() { return customerId; }
    public long version() { return version; }
    public OrderStatus status() { return status; }
    public DeliveryAddress deliveryAddress() { return deliveryAddress; }
}
```

**Những đặc điểm đáng chú ý:**

1. Entity bảo vệ luật `PLACED` trước khi thay địa chỉ; controller/SQL adapter không được tự tùy biến luật.
2. `rehydrate` giữ identity và version từ dữ liệu đã lưu, kiểm tra bất biến và **không tạo sự kiện “đặt đơn mới”** khi chỉ đọc.
3. Constructor không public giúp tránh tạo một `Order` sai trạng thái rồi sửa thủ công.
4. Entity không import `jakarta.persistence.Entity`, `Spring Data`, `HttpServletRequest` hay driver.
5. `version` được giữ để phát hiện lost update ở thời điểm lưu; **kiểm tra version ở use case chưa đủ nếu lệnh ghi không có điều kiện nguyên tử**.

Có thể mô hình hóa `OrderStatus` và `DeliveryAddress` theo cách khác, nhưng những lựa chọn đó phải xuất phát từ **miền**, không vì ORM cần constructor hay setter public.

## 7. Application: input port, output port và use case

### 7.1. Input contract độc lập transport

```java
// application/ChangeAddressCommand.java
package com.example.order.application;

import com.example.order.domain.DeliveryAddress;
import java.util.UUID;

public record ChangeAddressCommand(
        UUID orderId,
        UUID actorCustomerId,
        long expectedVersion,
        DeliveryAddress newAddress
) {}
```

```java
// application/ChangeAddressResult.java
package com.example.order.application;

public enum ChangeAddressResult {
    CHANGED,
    UNCHANGED,
    NOT_FOUND,
    CHANGE_NOT_ALLOWED,
    VERSION_CONFLICT
}
```

```java
// application/ChangeDeliveryAddress.java
package com.example.order.application;

public interface ChangeDeliveryAddress {
    ChangeAddressResult handle(ChangeAddressCommand command);
}
```

Không có `ResponseEntity` hoặc HTTP status trong kết quả. Một input adapter HTTP có thể dùng 200/204/404/409; một CLI adapter có thể dùng exit code riêng cho **cùng use case**.

### 7.2. Output port mô tả nhu cầu của use case, không phải CRUD của bảng

```java
// application/OrderStore.java
package com.example.order.application;

import com.example.order.domain.DeliveryAddress;
import com.example.order.domain.Order;
import java.util.Optional;
import java.util.UUID;

public interface OrderStore {
    Optional<Order> load(UUID orderId);

    enum WriteOutcome { SAVED, PRECONDITION_FAILED }

    // SAVED: địa chỉ đã commit và version tăng đúng một.
    // PRECONDITION_FAILED: không ghi vì version/owner/status
    // tại thời điểm UPDATE không còn thỏa contract.
    WriteOutcome updateAddressIfVersionMatches(
            UUID orderId,
            UUID customerId,
            long expectedVersion,
            DeliveryAddress next
    );
}
```

Tên phương thức nói về **điều cần bảo đảm**: chỉ ghi nếu version còn khớp và đơn còn cho phép sửa. Interface không bắt buộc SQL, PostgreSQL, JPA hay locking syntax cụ thể.

**Contract còn cần ghi ngoài chữ ký:** `load` trả domain object hợp lệ; `PRECONDITION_FAILED` không ghi bởi lời gọi đó; `SAVED` chỉ sau khi commit; lỗi không biết commit phải được phân loại khác với xung đột chắc chắn. Nếu adapter không thể chứng minh commit, nó **không được trả `SAVED` chỉ vì đã dispatch query**.

### 7.3. Use case gọi port, không gọi Spring Data

```java
// application/ChangeDeliveryAddressHandler.java
package com.example.order.application;

import com.example.order.domain.Order;
import java.util.Objects;

public final class ChangeDeliveryAddressHandler
        implements ChangeDeliveryAddress {

    private final OrderStore orders;

    public ChangeDeliveryAddressHandler(OrderStore orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public ChangeAddressResult handle(ChangeAddressCommand command) {
        Objects.requireNonNull(command, "command");
        Objects.requireNonNull(command.orderId(), "orderId");
        Objects.requireNonNull(command.actorCustomerId(), "actorCustomerId");
        Objects.requireNonNull(command.newAddress(), "newAddress");

        if (command.expectedVersion() < 0) {
            return ChangeAddressResult.VERSION_CONFLICT;
        }

        var found = orders.load(command.orderId());
        if (found.isEmpty()) return ChangeAddressResult.NOT_FOUND;

        Order order = found.get();
        // Giấu sự tồn tại của order không thuộc actor.
        if (!order.customerId().equals(command.actorCustomerId())) {
            return ChangeAddressResult.NOT_FOUND;
        }
        if (order.version() != command.expectedVersion()) {
            return ChangeAddressResult.VERSION_CONFLICT;
        }

        var outcome = order.changeDeliveryAddress(command.newAddress());
        if (outcome == Order.AddressChange.NOT_ALLOWED) {
            return ChangeAddressResult.CHANGE_NOT_ALLOWED;
        }
        if (outcome == Order.AddressChange.UNCHANGED) {
            return ChangeAddressResult.UNCHANGED;
        }

        var saved = orders.updateAddressIfVersionMatches(
                order.id(),
                order.customerId(),
                order.version(),
                order.deliveryAddress()
        );
        return saved == OrderStore.WriteOutcome.SAVED
                ? ChangeAddressResult.CHANGED
                : ChangeAddressResult.VERSION_CONFLICT;
    }
}
```

**Tại sao vừa kiểm tra version khi đọc, vừa kiểm tra ở lệnh ghi?** Sau `load` có thể có một transaction khác chuyển đơn từ `PLACED` sang `PACKING`. Kiểm tra trong use case chỉ phản ánh snapshot đã đọc; **conditional update** ở adapter phải kiểm tra lại trạng thái và version ngay khi ghi để ngăn lost update.

**Giới hạn của ví dụ:** `UNCHANGED` trả sau khi đọc, không thực hiện thao tác so sánh nguyên tử tại thời điểm trả kết quả. Nếu hệ thống đòi kết luận tuyệt đối về snapshot mới nhất, cần làm rõ hậu điều kiện mạnh hơn trong port. Lỗi hạ tầng không phân loại được vẫn cần một error boundary; với hệ thống có retry ghi, nên bổ sung idempotency/operation ledger để đối soát kết quả commit chưa biết.

## 8. JPA chỉ ở adapter: model lưu trữ và mapper riêng

### 8.1. JPA entity phản ánh cách lưu, không đóng giả domain entity

```java
// infrastructure/jpa/OrderRecord.java
package com.example.order.infrastructure.jpa;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderRecord {
    @Id
    @Column(name = "order_id", nullable = false)
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @Column(name = "status_code", nullable = false)
    private String statusCode;

    @Column(name = "address_line1", nullable = false)
    private String addressLine1;

    @Column(name = "address_city", nullable = false)
    private String addressCity;

    @Column(name = "postal_code", nullable = false)
    private String postalCode;

    @Column(name = "country_code", nullable = false)
    private String countryCode;

    protected OrderRecord() {}  // Theo yêu cầu JPA.

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public long getVersion() { return version; }
    public String getStatusCode() { return statusCode; }
    public String getAddressLine1() { return addressLine1; }
    public String getAddressCity() { return addressCity; }
    public String getPostalCode() { return postalCode; }
    public String getCountryCode() { return countryCode; }
}
```

`@Entity`, `@Version` và `@Column` hợp lệ **ở infrastructure**. Chúng diễn tả cách JPA ánh xạ, không cần xuất hiện trên domain `Order`.

Dự án này cố ý có **hai mô hình có mục đích khác nhau**:

- `OrderRecord`: persistence entity do JPA quản lý, có định dạng cột và lifecycle của EntityManager.
- `Order`: domain entity được khôi phục qua factory, có hành vi và invariant mà use case sử dụng.

Không nên tạo bảng thứ hai chỉ vì có domain model thứ hai. Chúng **cùng đại diện một dữ liệu ở hai boundary**, chỉ là hai kiểu object trong mã nguồn.

### 8.2. Spring Data repository thuộc infrastructure

```java
// infrastructure/jpa/SpringOrderJpaRepository.java
package com.example.order.infrastructure.jpa;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface SpringOrderJpaRepository
        extends JpaRepository<OrderRecord, UUID> {
}
```

Giao diện này **không phải** `OrderStore` của application. Nó cung cấp API JPA theo nhu cầu adapter. Application không import `JpaRepository` hoặc `Pageable`. Nếu cần phân trang cho read use case, có thể tạo `OrderSummaryReader` riêng rồi adapter dịch `PageRequest`/`Pageable` ở vòng ngoài.

### 8.3. Mapper chuyển dữ liệu từ JPA sang miền

```java
// infrastructure/jpa/OrderRecordMapper.java
package com.example.order.infrastructure.jpa;

import com.example.order.domain.*;

final class OrderRecordMapper {
    private OrderRecordMapper() {}

    static Order toDomain(OrderRecord row) {
        try {
            var address = new DeliveryAddress(
                    row.getAddressLine1(),
                    row.getAddressCity(),
                    row.getPostalCode(),
                    row.getCountryCode()
            );

            var snapshot = new OrderSnapshot(
                    row.getId(),
                    row.getCustomerId(),
                    row.getVersion(),
                    OrderStatus.valueOf(row.getStatusCode()),
                    address
            );
            return Order.rehydrate(snapshot);
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new InvalidStoredOrderException(ex);
        }
    }
}
```

```java
// infrastructure/jpa/InvalidStoredOrderException.java
package com.example.order.infrastructure.jpa;

final class InvalidStoredOrderException extends RuntimeException {
    InvalidStoredOrderException(Throwable cause) {
        super("INVALID_STORED_ORDER", cause);
    }
}
```

Nếu DB có `status_code="R"` chưa được domain hỗ trợ, hoặc địa chỉ null, mapper **không** gán mặc định `PLACED`. Nó từ chối và đưa lỗi tới adapter/error boundary; **dữ liệu hỏng khác với đơn không tồn tại hoặc khách nhập sai**. Trong một hệ thống lớn, exception adapter này nên được chuẩn hóa thành loại `DataIntegrityFailure` trung lập theo hợp đồng output port, không để package infrastructure bị lộ trực tiếp vào application.

**Không dùng `Order.place()` để khôi phục:** factory tạo mới có thể cấp ID, reset version hoặc phát `OrderPlaced`. Đọc order đã có cần `rehydrate()` để bảo toàn lịch sử và không phát domain event mới.

## 9. Cùng một use case có thể chạy với JPA mà vẫn giữ Dependency Rule

### 9.1. Persistence adapter implement output port

```java
// infrastructure/jpa/JpaOrderStore.java
package com.example.order.infrastructure.jpa;

import com.example.order.application.OrderStore;
import com.example.order.domain.DeliveryAddress;
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.Optional;
import java.util.UUID;

@Repository
public class JpaOrderStore implements OrderStore {
    private final SpringOrderJpaRepository jpa;
    private final EntityManager entityManager;

    public JpaOrderStore(
            SpringOrderJpaRepository jpa,
            EntityManager entityManager
    ) {
        this.jpa = jpa;
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<com.example.order.domain.Order> load(UUID id) {
        return jpa.findById(id).map(OrderRecordMapper::toDomain);
    }

    @Override
    @Transactional
    public WriteOutcome updateAddressIfVersionMatches(
            UUID orderId,
            UUID customerId,
            long expectedVersion,
            DeliveryAddress next
    ) {
        int affected = entityManager.createQuery("""
            update OrderRecord o
               set o.addressLine1 = :line1,
                   o.addressCity = :city,
                   o.postalCode = :postal,
                   o.countryCode = :country,
                   o.version = o.version + 1
             where o.id = :id
               and o.customerId = :customerId
               and o.statusCode = 'PLACED'
               and o.version = :expectedVersion
            """)
            .setParameter("line1", next.line1())
            .setParameter("city", next.city())
            .setParameter("postal", next.postalCode())
            .setParameter("country", next.countryCode())
            .setParameter("id", orderId)
            .setParameter("customerId", customerId)
            .setParameter("expectedVersion", expectedVersion)
            .executeUpdate();

        return affected == 1
                ? WriteOutcome.SAVED
                : WriteOutcome.PRECONDITION_FAILED;
    }
}
```

Cùng Java service thuần ở application có thể sử dụng implementation này vì constructor nhận **`OrderStore`**. Spring chỉ cần tạo bean cho `JpaOrderStore` và inject nó vào use case.

**Hai điểm JPA cần đặc biệt thận trọng:**

1. **JPQL bulk update bỏ qua cơ chế dirty checking và optimistic versioning tự động của entity đang được quản lý.** Vì thế ví dụ **tự kiểm tra `version = :expectedVersion` và tăng `version = version + 1`**. Không mặc định `@Version` bảo vệ câu bulk update nếu không mã hóa điều kiện đúng.
2. Bulk update cũng có thể để **first-level persistence context stale** nếu cùng transaction đã tải `OrderRecord` rồi thực hiện bulk update. Ví dụ dùng `load` và `update` ở **hai transaction ngắn** và chuyển domain snapshot ra khỏi persistence context; khi tích hợp nhiều thao tác trong cùng transaction, cần giải pháp clear/refresh hoặc dùng managed entity update với versioning tương ứng.

**Atomicity ở đây giới hạn một bản ghi `orders` trong một câu UPDATE có điều kiện**. `load` và `update` không nằm trong cùng transaction, nhưng điều kiện ngay tại UPDATE bảo vệ các invariant được liệt kê cho một row. Nếu use case cần **đổi order, ghi audit và outbox cùng commit**, cách này chưa đủ: phải tạo transaction boundary chung qua Unit of Work hoặc transaction decorator, trình bày tiếp bên dưới.

### 9.2. Cần phân biệt “statement thành công” với “commit đã được xác nhận”

Phương thức `updateAddressIfVersionMatches` được Spring transaction proxy gọi từ bên ngoài bean. `@Transactional` thường bắt đầu transaction ở proxy, thực thi method, rồi commit trước khi trả về caller. **Mã trong thân method trả `SAVED` chưa chứng minh DB commit; chỉ khi cuộc gọi qua proxy hoàn tất bình thường mới phù hợp với hậu điều kiện “đã commit”.**

Nếu mất kết nối quanh COMMIT, có thể chưa biết transaction đã ghi hay chưa. Một hệ thống yêu cầu retry đáng tin phải định nghĩa **outcome unknown** và đối soát idempotency ở adapter/transaction boundary; không được bắt mọi exception rồi trả `PRECONDITION_FAILED` hoặc “chưa có thay đổi”.

### 9.3. Giữ adapter có ranh giới nhỏ và không lộ Spring Data ra trong

| Điều nên có ở adapter | Điều không nên có trong application |
| --- | --- |
| `@Repository`, `EntityManager`, Spring Data query | Import `JpaRepository` vào use case |
| Mapping `OrderRecord → Order` | Nhận `OrderRecord` làm input command |
| Conditional update, transaction configuration | Ghép chuỗi JPQL trong interactor |
| Chuyển lỗi driver/framework sang contract | Bắt `DataIntegrityViolationException` trực tiếp |
| Quản lý lazy loading trong boundary | Dựa vào open session của HTTP request |
| Metrics, logs với dữ liệu được kiểm soát | Trả stack trace/SQLSTATE cho người dùng |

Ứng dụng có thể **giữ Spring Boot nguyên vẹn** mà vẫn cô lập domain/application. Cô lập framework không đồng nghĩa ngừng tận dụng các thế mạnh của framework tại vòng ngoài.

## 10. Composition root: Spring tạo object, application không cần `@Service`

Ở mức cô lập 2, `ChangeDeliveryAddressHandler` là một class Java thường. Để Spring Boot sử dụng nó, khai báo bean ở vòng ngoài:

```java
// bootstrap/OrderUseCaseConfiguration.java
package com.example.order.bootstrap;

import com.example.order.application.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderUseCaseConfiguration {

    @Bean
    ChangeDeliveryAddress changeDeliveryAddress(OrderStore store) {
        return new ChangeDeliveryAddressHandler(store);
    }
}
```

Spring tạo `JpaOrderStore` nhờ `@Repository`; configuration nhận bean qua interface `OrderStore` và inject vào constructor của handler. Cách này không yêu cầu gắn `@Component` hay `@Service` lên application class.

**Không đồng nghĩa dependency injection bắt buộc phải dùng XML/annotation hay framework.** Test thuần Java có thể tạo `new ChangeDeliveryAddressHandler(fakeStore)`. Spring container chỉ là **một composition root của ứng dụng đang chạy**, giúp chọn adapter phù hợp với môi trường thực tế.

Nếu có nhiều implementation `OrderStore` (JPA, API đối tác, fake hoặc cache), composition root phải chọn bean bằng cấu hình, qualifier, profile hoặc cơ chế rõ ràng. **Không tự đặt một `switch(environment)` trong use case** rồi gọi `new JpaOrderStore(...)`.

### Vai trò của auto-configuration

Spring Boot auto-configuration thường hữu ích cho datasource, transaction manager, MVC và monitoring. Giữ auto-configuration ở **vòng ngoài** sẽ giúp tận dụng framework mà không kéo nó xuống domain. Nếu startup fail do thiếu database, application core vẫn có thể unit test được.

**Không nhất thiết phải tách tất cả framework configuration sang dự án khác ngay.** Ngay trong một Spring Boot application, class cấu hình ở package `bootstrap` cùng kiến trúc phụ thuộc đúng vẫn đem lại giá trị.

## 11. Controller Spring MVC chuyển HTTP thành command, không thành domain service thứ hai

Controller nhận HTTP request, danh tính tin cậy từ Spring Security và response DTO. Nó có thể parse version/header và ánh xạ business result thành HTTP status.

```java
// infrastructure/http/ChangeAddressController.java
package com.example.order.infrastructure.http;

import com.example.order.application.*;
import com.example.order.domain.DeliveryAddress;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.util.Map;
import java.util.UUID;

// Ví dụ principal tùy biến: bộ lọc bảo mật phải tạo đúng kiểu này.
record CustomerPrincipal(UUID customerId) {}

record ChangeAddressBody(
        String line1,
        String city,
        String postalCode,
        String countryCode
) {}

@RestController
@RequestMapping("/orders")
public class ChangeAddressController {
    private final ChangeDeliveryAddress useCase;

    public ChangeAddressController(ChangeDeliveryAddress useCase) {
        this.useCase = useCase;
    }

    @PatchMapping("/{orderId}/delivery-address")
    public ResponseEntity<?> update(
            @PathVariable UUID orderId,
            @RequestHeader("X-Expected-Version") long expectedVersion,
            @AuthenticationPrincipal CustomerPrincipal principal,
            @RequestBody ChangeAddressBody body
    ) {
        if (principal == null) {
            return ResponseEntity.status(401)
                    .body(Map.of("code", "UNAUTHENTICATED"));
        }
        if (body == null || body.line1() == null
                || body.city() == null || body.postalCode() == null
                || body.countryCode() == null) {
            return ResponseEntity.badRequest()
                    .body(Map.of("code", "INVALID_ADDRESS"));
        }

        DeliveryAddress address;
        try {
            address = new DeliveryAddress(
                    body.line1(),
                    body.city(),
                    body.postalCode(),
                    body.countryCode()
            );
        } catch (IllegalArgumentException ex) {
            return ResponseEntity.badRequest()
                    .body(Map.of("code", "INVALID_ADDRESS"));
        }

        var result = useCase.handle(new ChangeAddressCommand(
                orderId,
                principal.customerId(),
                expectedVersion,
                address
        ));

        return switch (result) {
            case CHANGED, UNCHANGED ->
                ResponseEntity.ok(Map.of("code", result.name()));
            case NOT_FOUND ->
                ResponseEntity.status(404)
                        .body(Map.of("code", result.name()));
            case CHANGE_NOT_ALLOWED, VERSION_CONFLICT ->
                ResponseEntity.status(409)
                        .body(Map.of("code", result.name()));
        };
    }
}
```

**Giới hạn minh họa:** `CustomerPrincipal` ở đây không phải loại principal Spring Security tự phát sinh. Ứng dụng thực phải cấu hình authentication filter/converter để cấp danh tính khách đã xác minh. Không lấy `customerId` tự khai trong JSON body rồi coi đó là actor đáng tin.

`X-Expected-Version` là header **tự quy ước cho ví dụ**; API có thể dùng HTTP `ETag`/`If-Match` thay thế, nhưng khi đó phải tuân thủ chính xác semantics của conditional request và có thể trả `412 Precondition Failed`. Với input không parse được do HTTP framework, một exception handler chung nên chuyển thành phản hồi 400 an toàn.

Controller **không** đọc `OrderRecord`, không gọi `EntityManager`, không xét trạng thái `PLACED` hoặc tự quyết định lock. Hành vi miền nằm ở `Order`/use case, còn transaction và persistence ở adapter. Cùng use case này có thể được dùng từ scheduler hoặc message consumer với input adapter khác.

### Lỗi hạ tầng không được bị biến thành lỗi nghiệp vụ

Một database timeout có thể xuất hiện khi `JpaOrderStore.updateAddressIfVersionMatches` chạy. Controller không được bắt tất cả `DataAccessException` rồi trả `VERSION_CONFLICT`: **xung đột có nghĩa lời gọi chắc chắn không ghi**, còn timeout sau khi gửi COMMIT có thể đã ghi.

Ví dụ bài cố ý chưa xây error taxonomy đầy đủ để giữ trọng tâm **mức cô lập framework**. Khi sản phẩm cần retry/idempotency, bổ sung exception/result trung lập như `StorageUnavailable` và `OutcomeUnknown` ở contract application; JPA/transaction adapter chuẩn hóa lỗi theo **bằng chứng**, API error boundary map thành 503 hoặc mã giao thức đã thống nhất.

## 12. JPA lifecycle: chỗ phụ thuộc framework thường ẩn dưới vẻ ngoài “object”

### 12.1. Managed, detached, dirty checking

Trong JPA, persistence context theo dõi các object managed. Khi thay đổi thuộc tính của managed entity trong transaction, ORM có thể phát hiện thay đổi và flush SQL. **Đó là tiện ích persistence**, không phải luật nghiệp vụ.

Nếu một use case cần đối tượng miền thuần, hãy chuyển `OrderRecord` thành `Order` trước khi ra khỏi adapter. Khi đó:

- Domain không bị phụ thuộc vào session đang mở.
- Đọc entity không vô tình tạo SQL qua getter lazy.
- Việc thay đổi `Order` trong memory **không tự ghi DB**; cần gọi output port với contract rõ.
- Bài unit test không cần chạy `EntityManager` hoặc Spring transaction.

Nếu dùng một object làm cả JPA entity và domain entity ở mức cô lập 1, hãy test kỹ **dirty checking, detach/merge, cascade, versioning và lifecycle**. Một test JUnit thuần gọi method trên object không chứng minh hành vi khi object đã được managed và flush/commit.

### 12.2. Lazy loading và Open Session in View

Một association JPA có thể được cấu hình lazy. Nếu controller hoặc JSON serializer truy cập nó sau transaction, có thể phát sinh query ngoài chủ đích, lỗi truy cập session đã đóng hoặc N+1 query.

**Không thiết kế use case phụ thuộc vào việc HTTP request còn mở persistence context.** Với mức 2, adapter tải đủ dữ liệu cần thiết để khôi phục **aggregate** rồi trả domain model thuần. Với màn hình danh sách nhiều đơn, sử dụng read projection thay vì dựng 100 aggregate có nhiều quan hệ.

Nếu dùng Open Session/EntityManager in View trong một số cấu hình Spring Boot, cần chủ động đánh giá tác dụng và phạm vi. **Đừng dựa vào giá trị mặc định của phiên bản framework** để quyết định một controller có được truy cập lazy fields hay không. Thử nghiệm khi tắt cơ chế đó là một cách phát hiện ranh giới bị rò.

### 12.3. N+1 và projection

Ví dụ query danh sách:

```java
// Không phù hợp nếu mỗi đơn lại lazy load 50 dòng:
for (var orderRecord : jpa.findAll()) {
    count += orderRecord.getLines().size();
}
```

Nếu adapter cần tổng số dòng hoặc thông tin lịch sử đơn, nên cân nhắc:

- Query projection chỉ trả các trường thực sự cần.
- Fetch join/entity graph hoặc batch fetching đúng trường hợp, sau khi đo query count.
- Read model riêng cho reporting/search.
- Load aggregate đầy đủ **khi use case thực sự cần hành vi của aggregate**.

**Không phải mọi nơi đều cần map toàn bộ entity.** Tách write-side domain khỏi read projection có thể là lựa chọn thực dụng, không bắt buộc áp dụng CQRS phức tạp.

### 12.4. `equals`, `hashCode` và proxy

Entity JPA có identity và proxy semantics khác value object miền. Nếu dùng `equals` theo các trường mutable, đặt entity vào `HashSet` rồi thay field có thể làm rối hành vi. Nếu so sánh theo ID, cần cân nhắc ID được gán lúc nào và proxy subclasses.

Ở mức cô lập 2, `DeliveryAddress` dùng record equality cho **giá trị**, còn `Order` có identity rõ theo UUID. JPA `OrderRecord` thuộc hạ tầng và có chiến lược equality riêng theo yêu cầu ORM. **Không copy nguyên mẫu equals của persistence entity sang domain vì thuận tiện**.

## 13. `@Transactional` là điểm đánh đổi lớn nhất khi chọn mức cô lập

Ở mức 1, `@Transactional` trên application service là cách làm quen thuộc. Nó hợp lý nếu nhóm chấp nhận Spring là một phần của application API:

```java
@Service
public class ConfirmEnrollmentService {
    @Transactional
    public void confirm(UUID enrollmentId) {
        // Nhiều repository JPA tham gia cùng transaction,
        // nếu chúng dùng transaction manager/propagation đúng.
    }
}
```

Ở mức 2, annotation này không nên buộc use case thuần Java import Spring. Có vài cách:

1. **Transaction ở một adapter nguyên tử**: như `JpaOrderStore.updateAddressIfVersionMatches`, đủ cho thao tác ghi một row có hậu điều kiện rõ.
2. **Transaction decorator ở vòng ngoài**: bọc `ChangeDeliveryAddress`/use case bằng một object triển khai input port, dùng `TransactionTemplate` hoặc annotation ở infrastructure để mở transaction.
3. **Unit of Work port**: application nói rằng nhiều output adapter phải cùng commit; implementation ở infrastructure cấp transaction-scoped repositories.
4. **Một application service Spring có transaction**: mức 1 thực dụng khi chi phí tách chưa đáng; ghi nhận rõ trade-off.

### 13.1. Transaction decorator là cách giữ annotation ở vòng ngoài

```java
// infrastructure/tx/TransactionalChangeAddress.java
package com.example.order.infrastructure.tx;

import com.example.order.application.*;
import org.springframework.transaction.support.TransactionTemplate;

public final class TransactionalChangeAddress
        implements ChangeDeliveryAddress {

    private final ChangeDeliveryAddress delegate;
    private final TransactionTemplate transactions;

    public TransactionalChangeAddress(
            ChangeDeliveryAddress delegate,
            TransactionTemplate transactions
    ) {
        this.delegate = delegate;
        this.transactions = transactions;
    }

    @Override
    public ChangeAddressResult handle(ChangeAddressCommand command) {
        return transactions.execute(status -> delegate.handle(command));
    }
}
```

Wiring khi thật sự cần cả load và update trong **một transaction**:

```java
// bootstrap/OrderUseCaseConfiguration.java (biến thể thay bean ở phần 10)
@Bean
ChangeDeliveryAddress changeDeliveryAddress(
        OrderStore orders,
        TransactionTemplate transactionTemplate
) {
    var core = new ChangeDeliveryAddressHandler(orders);
    return new TransactionalChangeAddress(core, transactionTemplate);
}
```

**Không ghép đồng thời cả hai bean cùng tên** nếu copy các ví dụ vào một dự án; đây là **hai cấu hình thay thế nhau**. Khi transaction decorator chạy, các method repository dùng propagation mặc định phù hợp có thể tham gia transaction ngoài, **nếu** cùng transaction manager và datasource.

**Giới hạn quan trọng của đoạn minh họa:** decorator đang dùng quy tắc “callback kết thúc bình thường → commit”. Nó chỉ phù hợp khi mọi nhánh trả result đều **chưa làm những write cần rollback**, hoặc transaction đã được thiết kế rõ. Nếu use case có thể ghi một phần rồi trả `CAPACITY_UNAVAILABLE` bằng union, cần transaction decision/rollback-only rõ, **không** mặc định mọi result không ném exception đều được commit. Ngoài ra, các JPQL bulk update cần được kiểm soát với persistence context của transaction bao ngoài; phải xem lại ví dụ `JpaOrderStore` ở phần 9 trước khi áp dụng decorator.

### 13.2. Spring AOP/proxy có thể khiến annotation không chạy như tưởng

Những tình huống cần kiểm tra:

- Method nội bộ gọi method `@Transactional` khác **trên chính object `this`** có thể không đi qua proxy trong cấu hình proxy-based thông thường.
- Annotation trên method không được Spring quản lý, object tạo bằng `new` ngoài container, hoặc method không thể intercept theo cơ chế proxy sẽ không tự phát sinh transaction.
- Cấu hình propagation như `REQUIRES_NEW` có thể tạo một transaction khác, khiến một phần việc commit dù transaction ngoài rollback.
- Có nhiều datasource/transaction manager: cùng HTTP request **không** bảo đảm chúng dùng cùng transaction.
- Flush thành công chưa đồng nghĩa **commit đã được xác nhận**.
- Rollback mặc định đối với một số exception/checked exceptions tùy transaction policy; cần ghi rõ contract thay vì dựa vào phỏng đoán.

**Test thực tế nên kiểm chứng transaction behavior**, không chỉ assert class có `@Transactional`. Giữ đúng hướng import là điều kiện cần, nhưng transaction wiring đúng mới giữ invariant.

### 13.3. Phân biệt transaction isolation level

Cách đặt `@Transactional(isolation = ...)` là **lựa chọn của transaction adapter/framework** để thực thi mức bảo đảm cần thiết. Không thể kết luận domain độc lập hơn vì chọn isolation cao hơn.

| Vấn đề | Phương án đúng hướng |
| --- | --- |
| Nhiều người tranh chỗ cuối | Conditional update/lock/constraint trong adapter, test concurrency |
| Lost update đơn hàng | `expectedVersion` + conditional write/`@Version` đúng semantics |
| Snapshot đọc từ nhiều bảng | Transaction isolation/snapshot phù hợp |
| Nhiều adapter ghi cùng DB | Một UoW/transaction manager và cùng transaction context |
| Hai database/dịch vụ | Saga/outbox/idempotency, không giả định local ACID bao trùm |
| Mức cô lập application khỏi Spring | Ports, domain thuần, adapter, module boundaries |

Một lựa chọn thiết kế tốt phải trả lời **cả hai trục**: code phụ thuộc công nghệ ở đâu, và data consistency được bảo đảm bằng cơ chế nào.

## 14. Không phải cứ tách persistence entity là sẽ dễ bảo trì hơn

Một mapper riêng đáng giá khi:

- Domain entity có nhiều invariant, state transition, value object;
- JPA lazy proxy, cascade hoặc entity listener đang chi phối logic;
- Cấu trúc aggregate không trùng schema bảng;
- Có nhiều adapter hoặc nhiều giao diện cùng gọi use case;
- ORM entity chứa dữ liệu không nên được expose ra domain;
- Dữ liệu lịch sử cần rehydrate có kiểm tra và migration;
- Kiểm thử chính sách không cần hạ tầng là mục tiêu quan trọng.

Nhưng mapper cũng có chi phí:

- Trùng lặp một số field giữa `OrderRecord` và `Order`.
- Cần test mapping nullable, enum, BigDecimal, UTC time, quan hệ con.
- Nếu dùng aggregate lớn, mapping đầy đủ có thể làm tăng allocation và query.
- Persistence update không tự xảy ra khi domain object đổi; cần explicit save port.
- Khi schema và domain **cùng thay đổi hợp lý**, có thể phải sửa cả hai mô hình.

Vì vậy, ứng dụng nhỏ với một entity chủ yếu lưu/hiển thị dữ liệu có thể dùng `@Entity` và method nghiệp vụ ngay trên class đó ở mức 1. Chỉ cần **nhận thức rõ** domain đang phụ thuộc Jakarta Persistence, và vẫn cố gắng ngăn HTTP/controller, repository query, SQL exception chảy lẫn vào luật nghiệp vụ.

### Một điểm cân bằng trung gian: JPA entity có hành vi miền

```java
// Mức 1 có thể chấp nhận khi complexity thấp.
@Entity
class EnrollmentEntity {
    @Id
    private UUID id;

    @Enumerated(EnumType.STRING)
    private Status status;

    protected EnrollmentEntity() {}

    void confirm() {
        if (status != Status.PENDING) {
            throw new IllegalStateException("NOT_PENDING");
        }
        status = Status.CONFIRMED;
    }
}
```

Đây **không phải domain thuần framework** vì `@Entity` nằm ngay trên object có hành vi, nhưng rõ ràng tốt hơn việc controller tự thay `status` hoặc repository thực thi mọi transition không kiểm tra. Nếu policy phát triển, có thể tách domain model dần mà vẫn giữ nguyên database.

**Không xem “mọi JPA entity phải là anemic model” là chân lý.** Vấn đề là mức coupling có phục vụ nhu cầu và khả năng kiểm thử hay đang làm chính sách phụ thuộc ORM lifecycle.

## 15. Dữ liệu và lỗi không được mang framework vào output port

### 15.1. Tránh đưa `Pageable`, `Specification` hoặc JPA entity vào application

Một interface như sau có thể tiện lúc đầu:

```java
// Coupling rõ rệt với Spring Data:
Page<OrderRecord> listForCustomer(
        UUID customerId,
        Pageable pageable,
        Specification<OrderRecord> filter
);
```

Use case giờ phải hiểu `Page`, `Pageable`, `Specification` và `OrderRecord`. Nếu đổi sang database API, Elasticsearch hoặc test fake, ứng dụng phải tự mô phỏng khái niệm của Spring Data.

Một read port có ngôn ngữ của chính nó:

```java
// application/OrderSummaryReader.java
public interface OrderSummaryReader {
    OrderSummaryPage listForCustomer(
            UUID customerId,
            int limit,
            String cursor
    );
}

// OrderSummaryPage/OrderSummary là record của application:
// orderId, status, placedAt, total, nextCursor; không phải ORM entity.
```

Adapter dùng `PageRequest`, projection query, cursor decoder hay DSL riêng ở vòng ngoài; contract của read port nêu **sort order, giới hạn trang, mức nhất quán và ý nghĩa cursor** nếu những thuộc tính đó ảnh hưởng người dùng.

### 15.2. Mapping lỗi database đúng nghĩa

| Sự kiện trong adapter JPA | Ý nghĩa ứng dụng | Không nên làm |
| --- | --- | --- |
| `findById` không có row | Không thấy order | Đổi thành lỗi kết nối hoặc dữ liệu hỏng |
| Conditional UPDATE trả 0 row | Precondition tại thời điểm ghi không còn khớp | Khẳng định luôn là “không có order” |
| Vi phạm optimistic lock đã được xác nhận | Có concurrent modification, không ghi bởi lệnh đó | Gộp với timeout chưa biết commit |
| Vi phạm unique index đúng constraint nghiệp vụ | Có thể map thành conflict **sau khi xác minh** | Bắt mọi `DataIntegrityViolationException` thành 409 |
| Database unavailable trước khi có quyết định | Lỗi vận hành cần xử lý riêng | Trả `NOT_FOUND` hoặc `INVALID_INPUT` |
| Mất phản hồi quanh COMMIT | Outcome có thể chưa xác minh | Khẳng định rollback chắc chắn |
| Row có enum/giá trị sai | Lỗi dữ liệu/mapping | Tự mặc định trạng thái hợp lệ |
| Lỗi lập trình mapper | Bug, error boundary | Che tất cả thành lỗi nghiệp vụ |

Chuyển lỗi không chỉ đổi class exception: adapter cần giữ **độ chắc chắn về tác dụng phụ**. Điều này càng quan trọng với thao tác ghi thanh toán, xác nhận đăng ký hoặc phát event.

### 15.3. Không biến `@Transactional(readOnly = true)` thành lời hứa “không thể ghi”

Annotation read-only có thể giúp tối ưu theo transaction manager/ORM, nhưng không nên dựa vào nó làm **cơ chế authorization và bảo vệ dữ liệu tuyệt đối**. Quyền hạn database, phân tách command/query port, test hành vi và transaction configuration vẫn cần phù hợp.

## 16. Test theo mức cô lập: kiểm tra đúng thứ đang được bảo vệ

Mục tiêu của việc cô lập framework là **cho phép test chính sách nhanh và chính xác**, nhưng không vì thế bỏ integration test với JPA.

| Tầng test | Chạy Spring context? | Cần chứng minh |
| --- | --- | --- |
| **Domain test** | Không | Entity/value object bảo vệ invariant |
| **Use-case unit test** | Không | Điều phối đúng output port và business result |
| **Mapper test** | Không cần | Enum/null/BigDecimal/time chuyển đúng, dữ liệu lạ bị từ chối |
| **JPA adapter test** | Có, slice hoặc integration phù hợp | ORM mapping, transaction, optimistic locking, SQL thật |
| **HTTP adapter test** | Có thể là slice MVC | Auth, DTO, status mapping, input validation |
| **Architecture test** | Không cần app startup | Không import ngược vào application/domain |
| **E2E/contract test** | Có app và hạ tầng theo nhu cầu | Business outcome thật, security, concurrency, outbox |
| **Migration test** | Database/schema fixture | Dữ liệu lịch sử vẫn rehydrate đúng nghĩa |

### 16.1. Unit test use case bằng fake/mock output port

Một test JUnit/Mockito chỉ cần Java object, không chạy `@SpringBootTest`:

```java
// application test (JUnit 5 + Mockito minh họa)
import com.example.order.application.*;
import com.example.order.domain.*;
import org.junit.jupiter.api.Test;

import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ChangeDeliveryAddressHandlerTest {
    @Test
    void packingOrderCannotBeChanged() {
        var orderId = UUID.randomUUID();
        var customerId = UUID.randomUUID();
        var original = new DeliveryAddress(
                "10 Main St", "Ha Noi", "", "VN"
        );
        var order = Order.rehydrate(new OrderSnapshot(
                orderId,
                customerId,
                7,
                OrderStatus.PACKING,
                original
        ));

        OrderStore store = mock(OrderStore.class);
        when(store.load(orderId)).thenReturn(Optional.of(order));

        var handler = new ChangeDeliveryAddressHandler(store);
        var next = new DeliveryAddress(
                "20 New St", "Ha Noi", "", "VN"
        );
        var outcome = handler.handle(new ChangeAddressCommand(
                orderId, customerId, 7, next
        ));

        assertEquals(
                ChangeAddressResult.CHANGE_NOT_ALLOWED,
                outcome
        );
        verify(store).load(orderId);
        verifyNoMoreInteractions(store);
    }
}
```

Test này minh họa **không cần Spring context**, không có SQL, và assert điều user quan tâm: **đơn đã đóng gói không được đổi địa chỉ, không phát lệnh ghi**.

Nó **không chứng minh** JPQL conditional update chống lost update thật sự; một fake/mock có thể giả `SAVED` ngay cả khi implementation DB trong production sai. Phần đó thuộc adapter/integration tests.

### 16.2. Test persistence adapter với database thật

Tối thiểu cần thử:

1. Seed `OrderRecord` PLACED, version 7; map sang `Order` hợp lệ.
2. Ghi địa chỉ với version 7 → một row được update, version thành 8.
3. Ghi lại với version 7 → `PRECONDITION_FAILED`, không ghi đè.
4. Chuyển status sang PACKING giữa lần tải và ghi → update 0 row, không đổi địa chỉ.
5. Dữ liệu storage có status lạ → mapper từ chối, **không** coi là NOT_FOUND.
6. Gây lỗi khi commit và xác định cách adapter báo khi outcome chưa rõ.
7. Hai kết nối đồng thời cập nhật cùng version → tối đa một thành công; test đúng isolation.
8. Kiểm tra bulk update không để stale managed state bị tiếp tục flush hoặc đọc như dữ liệu mới.
9. Nếu có nhiều bảng/outbox, thử rollback một bước cuối để bảo đảm atomicity toàn UoW.

`@DataJpaTest` có thể giúp kiểm tra mapping/repository; nhưng test slice có thể dùng transaction tự rollback sau test. Để chứng minh **commit thật, tương tác nhiều transaction và sự cố kết nối**, cần setup integration phù hợp, không suy từ một test tự động rollback. Testcontainers hoặc một database test cô lập cùng engine production có thể hữu ích nếu môi trường cho phép.

**Một lưu ý JPA:** không phụ thuộc vào hành vi H2 hay in-memory database để khẳng định concurrency semantics của PostgreSQL/MySQL. Với các invariant liên quan lock, isolation hoặc SQL dialect, nên kiểm tra trên engine tương ứng.

### 16.3. Test controller xác minh adapter không dùng dữ liệu giả mạo

Với `@WebMvcTest` hoặc test HTTP phù hợp, giả input port và xác minh:

- Principal được tạo từ authentication middleware, không đọc `customerId` từ body;
- Header version/input format sai → 400, không gọi use case;
- `NOT_FOUND` → 404, `VERSION_CONFLICT` → 409 hoặc 412 theo API contract;
- Exception hạ tầng không rò SQL/stack trace;
- Handler không tự gọi repository/JPA khi nhận request.

Test này bảo vệ giao thức, **không thay thế** các test domain/application.

## 17. Thực thi hướng phụ thuộc bằng ArchUnit và build modules

Một architecture test có thể chạy trên bytecode Java:

```java
// architecture test: minh họa ArchUnit
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class DependencyRuleTest {

    @Test
    void coreMustNotDependOnSpringOrInfrastructure() {
        var classes = new ClassFileImporter()
                .importPackages("com.example.order");

        noClasses()
            .that().resideInAnyPackage(
                "..domain..",
                "..application.."
            )
            .should().dependOnClassesThat().resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence..",
                "..infrastructure..",
                "..bootstrap.."
            )
            .check(classes);
    }
}
```

Test trên mô tả **một rào chắn kỹ thuật**, nhưng cần cấu hình import rules đúng module, ngoại lệ thư viện chấp nhận và CI thực tế. Không tuyên bố class nằm trong package `domain` tự động thuần framework: chính quan hệ phụ thuộc trong bytecode mới quan trọng.

### Multi-module build để compiler giúp giữ luật

```text
domain        -> Java standard library (+ thư viện domain được chấp nhận)
application   -> domain
adapters      -> application + domain + Spring/JPA adapters
boot          -> adapters + application + domain + Spring Boot runtime
```

Không cho `domain` hoặc `application` phụ thuộc `adapters`. Cách tổ chức này biến một số import ngược thành **lỗi build**, không phải chỉ lỗi review. Nếu chưa đủ nguồn lực multi-module, package rules + architecture tests trong một module cũng là bước đi có giá trị.

**Không dùng nhiều module chỉ để “trông giống Clean Architecture”** nếu nhóm chưa có nhu cầu phối hợp hoặc khả năng quản lý version/test fixture. Mục tiêu là giảm chi phí đổi chính sách và hạ tầng.

## 18. Chi phí hiệu năng và cách tránh overengineering

Cô lập tốt không đồng nghĩa phải chuyển đổi mọi đối tượng theo cùng một pipeline.

### Mapping ở nơi có hành vi

- Use case ghi quan trọng nên làm việc với **aggregate đủ invariant**.
- JPA adapter có thể load toàn bộ dữ liệu cần thiết trong transaction rồi map vào domain.
- Các value object như `Money`, `DeliveryAddress`, `OrderStatus` được khôi phục bằng factory.
- Tránh domain object “nửa hợp lệ” do lazy association chưa tải hoặc state null bị che mặc định.

### Projection ở nơi chỉ cần dữ liệu hiển thị

- Danh sách đơn: trả ID, trạng thái, tổng, ngày, không nhất thiết hydrate toàn bộ `Order`.
- Report/analytics: query projection, view hoặc read model chuyên biệt.
- Search: adapter ngoài cung cấp results theo input contract, không để domain import query DSL của công cụ search.

Một thiết kế kết hợp thường hợp lý: **domain thuần ở write-side quan trọng**, còn **read-side có DTO/projection đơn giản** ở interface adapter/application read contract. Không cần CQRS phức tạp nếu không có giá trị rõ.

### Quan sát và vận hành cũng thuộc adapter

HTTP tracing, metrics, transaction timers, database slow-query logs, connection pool health và correlation ID có thể nằm ở Spring filters/interceptors/AOP và infrastructure. Những yếu tố này không nên thêm annotation vào mọi entity để được thu thập.

**Cẩn thận với aspect “tự động”**: logging aspect không được ghi dữ liệu cá nhân, payment detail hoặc access token; retry aspect không được thử lại lời gọi tạo tác dụng phụ khi outcome chưa rõ mà thiếu idempotency.

## 19. Lộ trình nâng mức cô lập từ một ứng dụng Spring Boot cũ

Không cần viết lại đồng loạt mọi controller, entity và repository.

1. **Chọn một hành vi có rủi ro thực:** ví dụ `ChangeDeliveryAddress`, xác nhận đăng ký hoặc tính học phí.
2. **Ghi quy tắc và kết quả nghiệp vụ:** actor, ownership, trạng thái, expectedVersion, hậu điều kiện, lỗi vận hành.
3. **Viết unit test mô tả behavior hiện tại** trước khi thay kiến trúc; xác nhận với người sở hữu nghiệp vụ nếu có điểm mơ hồ.
4. **Tạo interface input port/result** để controller không quyết định policy.
5. **Tạo output port từ nhu cầu use case**, không sao chép toàn bộ `JpaRepository`/CRUD methods.
6. **Rút domain value object/entity** khỏi code JPA tại những chỗ luật đáng bảo vệ. Không bắt buộc tách mọi class dữ liệu.
7. **Đưa JPA mapping vào persistence adapter**; bảo vệ null, enum lạ, version và transaction semantics.
8. **Wiring tại composition root**; Spring Boot tiếp tục phục vụ adapter, còn handler thuần Java.
9. **Test theo ranh giới:** domain/unit, mapper/JPA integration, HTTP/security, architecture rule.
10. **Dùng conditional update/transaction đúng** khi chuyển từ dirty checking sang explicit save; tránh mất optimistic locking.
11. **Chuyển từng caller cũ:** kiểm tra không còn controller/adapter khác cập nhật order bypass rule/version.
12. **Quan sát trước và sau:** tỉ lệ conflict, rollback, p95 latency, query count, CPU, memory, trace và số lần mapper lỗi.
13. **Chỉ thêm module build-level** khi tình trạng import ngược/team ownership khiến lợi ích rõ.
14. **Giữ phương án rollback deployment/migration** nếu thay data model hoặc transaction propagation.

### Cảnh báo khi cùng tồn tại đường ghi cũ và mới

Nếu đường cũ cập nhật `orders.status_code` mà không tăng version, trong khi đường mới dựa vào `expectedVersion`, lost update có thể xảy ra. Toàn bộ writer cần tuân thủ cùng quy ước optimistic lock/transaction. **Cô lập application khỏi JPA không tự làm database nhất quán**.

Một chiến lược di chuyển tốt là giữ schema cũ, thêm adapter mới và test tương đương trước, sau đó mới đổi hạ tầng sâu hơn. Đừng vừa di chuyển logic nghiệp vụ, vừa đổi database, vừa đổi API công khai cùng lúc nếu không có cơ chế kiểm chứng đủ mạnh.

## 20. Những anti-pattern và ngộ nhận thường gặp

| Dấu hiệu | Vấn đề thực | Cách xử lý |
| --- | --- | --- |
| Domain import `EntityManager`, `ResponseEntity` | Policy phụ thuộc framework | Tách port/model giao thức ở adapter |
| Dùng `@Entity` trên mọi domain object vì Spring đang chạy | Mô hình miền bị điều kiện ORM chi phối | Chỉ dùng khi trade-off được chấp nhận; tách nếu coupling gây hại |
| “Clean Architecture = cấm mọi annotation” | Quá giáo điều, tăng boilerplate | Chọn mức cô lập theo chi phí thay đổi |
| Controller dùng `JpaRepository` để cập nhật state | Phân tán luật, bypass use case | Controller gọi input port |
| Use case trả `Page<OrderRecord>` | JPA shape rò vào application | Read projection + pagination contract riêng |
| Mapper `statusCode ?? PLACED` | Biến dữ liệu không hợp lệ thành nghiệp vụ sai | Từ chối hoặc migration có chủ đích |
| Thay domain object rồi nghĩ JPA tự save | Object đã tách khỏi persistence context | Explicit output port với hậu điều kiện rõ |
| `@Version` bảo vệ mọi JPQL bulk update | Bulk DML bỏ qua versioning tự động | Tự CAS/increment hoặc dùng managed entity |
| `@Transactional` trên method tự gọi qua `this` | Proxy có thể không intercept | Đặt boundary qua managed bean/decorator, test |
| Dùng nhiều `REQUIRES_NEW` trong một use case | Partial commit ngoài kỳ vọng | Thiết kế UoW/propagation thống nhất |
| Ẩn lazy loading sau Open Session in View | Query bất ngờ/N+1, coupling HTTP | Load/mapping trong adapter và projection |
| Mọi nhánh callback resolve đều commit | Từ chối nghiệp vụ vẫn có thể ghi partial | Commit/rollback decision rõ nếu đã có staged write |
| Test mock xác nhận `save()` được gọi, không test DB | Không chứng minh concurrency, transaction | Integration/contract test trên engine thật |
| Tách tất cả thành microservice vì muốn “cô lập” | Chi phí phân tán không cần thiết | Modular monolith/ports trong cùng process |
| Một port cho mỗi getter/setter | Boilerplate lớn, không có nghĩa nghiệp vụ | Thiết kế theo năng lực/use case |
| Đổi database trước khi xác định domain rules | Dời coupling, không giải quyết luật | Tách policy và contract trước |
| Retry tự động mọi lỗi ghi | Tác dụng phụ có thể đã commit | Phân biệt outcome unknown và idempotency |

## 21. Checklist lựa chọn mức cô lập trước khi merge

| Câu hỏi | Bằng chứng chấp nhận |
| --- | --- |
| Có nêu rõ vì sao chọn mức 1, 2 hoặc 3 không? | Rủi ro/chi phí được ghi, không chọn theo thời trang |
| Use case có thể chạy mà không có Spring context? | Có với mức 2–3; test JUnit thuần |
| Domain có phụ thuộc ORM lifecycle không? | Nếu có, được chấp nhận và kiểm thử rõ |
| Adapter có chuyển dữ liệu JPA thành domain hợp lệ? | Mapper từ chối enum/null sai, không gán mặc định |
| Input port có độc lập HTTP và output port độc lập JPA? | Không trả `ResponseEntity`/`Pageable`/`OrderRecord` |
| Ai ghép dependency? | Spring configuration/composition root ở vòng ngoài |
| Transaction có bao trùm các thao tác cần nguyên tử? | Test commit/rollback và propagation |
| Dùng JPQL bulk update có CAS/version guard không? | Không chỉ tin `@Version` |
| Lazy/N+1 đã được đánh giá? | Test query count và boundary loading |
| Có phân biệt conflict và commit-unknown không? | Không gộp mọi lỗi driver vào business 409 |
| HTTP/auth principal có được tin cậy đúng cách? | Principal từ Security config, không từ body |
| Có architecture test/build guard? | Phù hợp với mức cô lập đã chọn |
| Thay một adapter có buộc sửa domain không? | Có tiêu chí và contract test kiểm chứng |
| Có giải pháp cho legacy code/đường ghi cũ? | Migration theo use case và bảo vệ version |
| Có biết vì sao KHÔNG tách thêm không? | Đã đánh giá chi phí mapping và đội ngũ |

## 22. Bài tập thực hành

**Bài tập A — Chọn mức cô lập.** Một ứng dụng quản lý danh mục sản phẩm nội bộ có tám endpoint CRUD, một nhóm hai người và không có giao dịch phức tạp. Bạn chọn mức 1 hay 3? Hãy giải thích bằng chi phí mapping, khả năng thay đổi, tốc độ test và rủi ro import ngược.

**Bài tập B — Phân loại dependency.** Trong `application/ApproveRefundService` có `@Service`, `@Transactional`, `JpaRepository<RefundJpaEntity>` và `ResponseEntity`. Hãy phân loại chúng theo chi phí thay đổi và đề xuất phiên bản mức 2 với input port, output port và infrastructure adapter.

**Bài tập C — Bulk update và optimistic locking.** `OrderRecord` dùng `@Version`. Adapter lại chạy JPQL bulk update địa chỉ không có điều kiện version. Hai nhân viên cùng sửa đơn. Viết điều kiện cập nhật/đối soát để không ghi đè nhau; giải thích tại sao JPA `@Version` không tự giải quyết trong câu bulk update này.

**Bài tập D — Proxy và transaction.** Một Spring service gọi `this.doConfirm()`, trong đó `doConfirm()` gắn `@Transactional`. Hãy giải thích vì sao transaction có thể không được mở theo cấu hình proxy thường gặp và đề xuất boundary được Spring quản lý, có test integration để xác nhận.

**Bài tập E — Mapper lỗi.** Database có `status_code="UNKNOWN"` và địa chỉ null. JPA adapter hiện tạo `Order` với status `PLACED` và chuỗi rỗng để không lỗi. Hãy mô tả hậu quả nghiệp vụ, cách phân loại dữ liệu hỏng và chiến lược migration không thay đổi lịch sử ngầm.

**Bài tập F — Lazy loading và N+1.** Endpoint danh sách đơn load 100 `OrderRecord` rồi gọi `getLines()` của từng record khi serialize JSON. Thiết kế read projection, tiêu chí query count và giải thích vì sao domain không nên phụ thuộc Open Session in View.

**Bài tập G — Đổi kênh.** Cùng mục tiêu đổi địa chỉ cần gọi từ HTTP và message consumer. Thiết kế hai input adapter cùng dùng `ChangeDeliveryAddress`, cách truyền actor đáng tin và cách trình bày result theo từng giao thức.

**Bài tập H — Transaction đa adapter.** Use case xác nhận đăng ký phải tăng sức chứa, lưu trạng thái và tạo outbox record. Vì sao ba adapter mỗi bên tự `@Transactional(REQUIRES_NEW)` là sai? Đề xuất UoW chung hoặc transaction decorator có phạm vi đúng, rồi thiết kế test lỗi outbox rollback toàn bộ.

**Bài tập I — Architecture rule.** Viết một ArchUnit rule ngăn domain/application import `org.springframework..`, `jakarta.persistence..` và `..infrastructure..`. Nêu một điều rule đó không chứng minh được (ví dụ transaction commit hoặc bảo mật).

**Bài tập J — Lộ trình legacy.** Đội đang có 40 entity JPA, 25 service và nhiều controller gọi repository trực tiếp. Lập kế hoạch nâng **hai use case rủi ro nhất** lên mức 2 trước, giữ schema hiện tại, xác nhận regression test và chỉ tăng mức 3 khi có cơ sở.

### Câu hỏi tự kiểm tra

1. Cô lập framework khác transaction isolation ở đâu?
2. Một domain có `@Entity` có thể chứa hành vi tốt không? Vì sao vẫn có trade-off?
3. Trong Dependency Rule, ai sở hữu interface `OrderStore` và ai implement?
4. Vì sao phải phân biệt hướng import và hướng gọi runtime?
5. Khi nào mapping `OrderRecord → Order` có giá trị và khi nào nó là chi phí không cần thiết?
6. Tại sao `@Version` không mặc nhiên bảo vệ một JPQL bulk update?
7. Vì sao `@Transactional` annotation trong source không chứng minh transaction thực sự chạy?
8. Khi Spring bootstraps use case thuần Java, thành phần nào chọn `JpaOrderStore`?
9. Tại sao lazy proxy/OSIV có thể làm controller và domain bị coupling?
10. Khi nào nên tạo read projection riêng thay vì hydrate toàn bộ domain aggregate?
11. Test unit fake chứng minh điều gì, integration JPA test chứng minh điều gì?
12. Trong một module Java, ArchUnit có thể bảo vệ phần nào của Dependency Rule?
13. Nếu dùng nhiều database, `@Transactional` có tự đảm bảo commit nguyên tử xuyên chúng không?
14. Một lựa chọn “tách tối đa” có thể gây chi phí gì cho sản phẩm nhỏ?
15. Điều gì phải giữ nguyên khi thay Spring Data JPA bằng một adapter storage khác?

## 23. Kết luận

**Chọn mức cô lập phù hợp khi dùng Spring Boot, JPA hoặc framework tương tự** là bài toán quản trị **phụ thuộc và chi phí thay đổi**, không phải cuộc thi loại bỏ annotation. Với module CRUD ít chính sách, Spring service cùng JPA entity có thể là giải pháp thực dụng. Khi nghiệp vụ quan trọng hơn framework, nên chuyển sang **domain/use case thuần**, output port theo nhu cầu, adapter JPA chịu trách nhiệm mapping, transaction và lỗi hạ tầng. Với hệ thống lớn, bổ sung module boundaries và architecture tests để hướng phụ thuộc được thực thi liên tục.

Spring Boot vẫn có vai trò quan trọng ở **composition root, HTTP adapters, security, dependency injection và observability**; JPA vẫn hữu ích trong **persistence adapter**. Điều cần bảo vệ là **Dependency Rule và ngữ nghĩa nghiệp vụ**: entity không bị ORM điều khiển, use case không biết SQL/HTTP, kết quả thành công chỉ được báo theo hậu điều kiện thật, và concurrency/commit phải được kiểm chứng. Cách tiếp cận này cho phép tái cấu trúc theo từng use case, đạt mức độc lập **đủ dùng và có thể đo được** mà không phải thay framework hoặc database trước khi thực sự cần.
