# Tránh áp dụng đồng loạt DDD, CQRS hoặc microservices khi yêu cầu chưa cần

Domain-Driven Design (DDD), Command Query Responsibility Segregation (CQRS) và microservices đều giải quyết những vấn đề có thật. Tuy nhiên, chúng không phải bộ tiêu chuẩn phải bật cùng lúc cho mọi hệ thống. Áp dụng chúng khi bài toán chưa cần có thể tạo thêm abstraction, model trùng lặp, network boundary, quy trình vận hành và chi phí phối hợp mà không cải thiện kết quả người dùng.

Trong Clean Architecture, mục tiêu là bảo vệ policy nghiệp vụ khỏi framework và chi tiết hạ tầng. Điều đó **không bắt buộc** dự án phải dùng DDD đầy đủ, tách command/query thành hai model, hoặc chia ứng dụng thành nhiều service triển khai độc lập. Một modular monolith với ranh giới module rõ, use case dễ kiểm thử và persistence adapter có thể là lựa chọn phù hợp trong thời gian dài.

Bài thuộc chương **Đánh đổi thiết kế** của module Clean Architecture. Mục tiêu là nhận diện vấn đề trước khi chọn kỹ thuật; biết dùng DDD, CQRS và microservices ở phạm vi cần thiết; ước lượng chi phí sở hữu; và kiểm tra bằng test rằng các ranh giới thực sự mang lại lợi ích.

## 1. Bắt đầu từ vấn đề, không bắt đầu từ tên kiến trúc

Một quyết định kiến trúc nên trả lời ba câu hỏi:

1. Vấn đề hiện tại là gì và bằng chứng nào cho thấy nó đáng giải quyết?
2. Kỹ thuật được chọn giải quyết phần nào của vấn đề?
3. Chi phí mới nào sẽ xuất hiện khi triển khai và vận hành kỹ thuật đó?

| Tín hiệu thực tế | Có thể cân nhắc | Chưa đủ để kết luận |
| --- | --- | --- |
| Quy tắc giá, hoàn tiền và hạn mức thay đổi phức tạp; thuật ngữ nghiệp vụ thường bị hiểu khác nhau | DDD có chọn lọc: ubiquitous language, bounded context, aggregate, value object | Chỉ vì dự án có nhiều bảng database |
| Một màn hình tổng hợp cần join/aggregate lớn, trong khi command cần mô hình ghi chặt chẽ | CQRS ở một số use case hoặc read model riêng | Chỉ vì API có GET và POST |
| Một miền nghiệp vụ cần deploy/scale độc lập, có ownership và nhịp release riêng | Microservice cho bounded context đã ổn định | Chỉ vì team muốn dùng Docker hoặc Kubernetes |
| Nhiều module thường xuyên truy cập dữ liệu nội bộ của nhau | Làm rõ module boundary, API nội bộ và ownership dữ liệu | Tách mỗi package thành một service |
| CRUD đơn giản, ít quy tắc và ít thay đổi | Layered hoặc modular monolith đơn giản | Không cần DDD/CQRS/microservices chỉ vì chúng đang phổ biến |

Không dùng số lượng class, số bảng hay độ lớn repository làm đại diện duy nhất cho độ phức tạp nghiệp vụ. Một module có ít bảng nhưng nhiều quy tắc giá/thuế có thể cần model miền tốt. Một module có nhiều bảng tham chiếu nhưng chủ yếu CRUD có thể không cần aggregate phức tạp.

## 2. DDD là công cụ để mô hình hóa miền phức tạp

DDD giúp nhóm phát triển hiểu và mô hình hóa miền nghiệp vụ thông qua ngôn ngữ chung, bounded context và model phù hợp với quy tắc. DDD không đồng nghĩa với việc mọi entity phải có repository riêng, mọi bảng phải biến thành aggregate, hoặc mọi module phải áp dụng toàn bộ tactical patterns.

### 2.1. Phân biệt DDD chiến lược và chiến thuật

- **Strategic DDD:** xác định domain/subdomain, bounded context, ubiquitous language và quan hệ giữa các context. Có ích khi nhiều nhóm hoặc hệ thống dùng cùng một từ nhưng hiểu khác nhau.
- **Tactical DDD:** dùng entity, value object, aggregate, domain service, repository và domain event để thể hiện quy tắc cụ thể. Chỉ cần dùng những pattern giúp giữ invariant và ranh giới rõ.

Ví dụ trong ứng dụng bán hàng:

- Quy tắc tổng tiền, giảm giá, trạng thái đơn và hoàn tiền thuộc miền Order/Payment.
- Danh sách tỉnh/thành hoặc danh mục mã vận chuyển có thể chỉ là dữ liệu tham chiếu đơn giản.
- Không cần biến mỗi bảng Country, Color hay ProductCategory thành aggregate giàu hành vi nếu chúng chỉ được đọc và quản trị đơn giản.

### 2.2. Dùng aggregate ở nơi có invariant

Nếu đơn hàng phải có ít nhất một dòng hàng, và tổng tiền phải được tính từ các dòng hàng, aggregate có thể bảo vệ các quy tắc đó:

```java
package com.example.shop.order.domain;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record OrderLine(String productId, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);
        if (productId.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("INVALID_ORDER_LINE");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}

public final class Order {
    private final UUID id;
    private final List<OrderLine> lines;

    private Order(UUID id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        this.lines = List.copyOf(lines);
        if (this.lines.isEmpty()) {
            throw new IllegalArgumentException("ORDER_REQUIRES_LINES");
        }
    }

    public static Order place(UUID id, List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public UUID id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Ở đây aggregate hữu ích vì nó giữ invariant đơn hàng phải có dòng hàng và tính tổng từ dữ liệu hợp lệ. Nếu một entity chỉ chứa vài field CRUD và không có invariant cần bảo vệ, không cần thêm factory, domain service, repository và event chỉ để làm code trông giống DDD.

### 2.3. Đừng nhầm DDD với Clean Architecture

DDD tập trung vào hiểu và mô hình hóa domain. Clean Architecture tập trung vào ranh giới và hướng phụ thuộc. Hai cách tiếp cận có thể kết hợp, nhưng không thay thế nhau:

- Có thể dùng DDD trong một modular monolith.
- Có thể dùng Clean Architecture với domain model đơn giản, không cần tactical DDD đầy đủ.
- Có thể dùng DDD nhưng vẫn mắc dependency sai chiều nếu domain import ORM hoặc framework.
- Bounded context không nhất thiết phải là một microservice; nó có thể là module độc lập trong cùng process.

## 3. CQRS chỉ đáng dùng khi mô hình đọc và ghi thực sự khác nhau

CQRS tách trách nhiệm xử lý command (thay đổi state) và query (đọc dữ liệu). Lý do hợp lý để dùng CQRS là khi mô hình ghi cần bảo vệ invariant, còn mô hình đọc cần projection/tổng hợp khác đáng kể để phục vụ truy vấn.

CQRS **không đồng nghĩa** với event sourcing, hai database hoặc hai microservice. Có thể tách command/query ở mức class/use case trong cùng ứng dụng và cùng database.

### 3.1. Khi không cần CQRS

Nếu một màn hình chỉ đọc thông tin sản phẩm theo ID, cùng một model có thể phục vụ cả đọc và ghi. Tạo hai model trùng nhau, hai repository và mapping hai chiều có thể chỉ làm tăng bảo trì.

Giả sử Product là domain object, ProductRepository là port của application và ProductNotFound là lỗi nghiệp vụ đã được định nghĩa:

```java
package com.example.shop.catalog.application;

import java.math.BigDecimal;
import java.util.Optional;

record ProductView(
        String id, String name, BigDecimal price) {}

public final class ProductService {
    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<ProductView> find(String id) {
        return products.findById(id)
                .map(p -> new ProductView(p.id(), p.name(), p.price()));
    }

    public void rename(String id, String newName) {
        var product = products.findById(id)
                .orElseThrow(() -> new ProductNotFound(id));
        product.rename(newName);
        products.save(product);
    }
}
```

Ví dụ vẫn có query và command riêng về mặt hành động, nhưng chưa cần hai bounded model hoặc read database độc lập. Phân tách method/use case không tự động có nghĩa là áp dụng CQRS đầy đủ.

### 3.2. Khi CQRS có thể giúp ích

Giả sử trang quản trị cần báo cáo doanh thu theo ngày, cửa hàng, loại sản phẩm và trạng thái thanh toán. Query phải join/aggregate nhiều nguồn và có thể dùng projection tối ưu. Trong khi đó, command CapturePayment cần kiểm tra trạng thái thanh toán, hạn mức và idempotency.

```mermaid
flowchart LR
    CMD["CapturePayment command"]
    WRITE["Write model / domain"]
    DB[("Primary database")]
    EVENT["OrderPaid event / outbox"]
    PROJECTOR["Projection handler"]
    READDB[("Read projection")]
    QUERY["RevenueReport query"]
    CMD --> WRITE
    WRITE --> DB
    DB --> EVENT
    EVENT --> PROJECTOR
    PROJECTOR --> READDB
    QUERY --> READDB
```

Write model bảo vệ invariant và transaction. Projection tạo read model phù hợp cho báo cáo. Nếu projection cập nhật bất đồng bộ, hệ thống có **eventual consistency**: ngay sau khi command thành công, báo cáo có thể chưa phản ánh thay đổi.

Trước khi chọn CQRS, cần xác định:

- Query nào đang chậm hoặc khó tối ưu bằng index/query/materialized view?
- Read model có cấu trúc khác đáng kể với write model không?
- Độ trễ cập nhật đọc được phép là bao lâu?
- Ai chịu trách nhiệm rebuild projection khi schema hoặc logic thay đổi?
- Cần xử lý event duplicate, retry, ordering và poison message ra sao?
- Người dùng cần thấy trạng thái nào khi projection chưa cập nhật?

Nếu một index hoặc query tối ưu đã giải quyết được vấn đề, chưa cần dựng event pipeline và read store riêng.

### 3.3. Kiểm thử semantics của CQRS

Test command cần xác minh invariant và state change. Test query cần xác minh projection. Nếu dùng eventual consistency, test cần chờ theo điều kiện hoặc gọi projector trực tiếp trong test; không dùng Thread.sleep() tùy ý.

Đoạn test dưới đây là một method trong test class của module Payment; phần setup tạo payment đã capture và cấu hình use case.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

@Test
void capturePaymentRejectsAlreadyCapturedPayment() {
    var payment = Payment.alreadyCaptured();
    var result = capturePayment.execute(payment.id());

    assertEquals(CaptureResult.ALREADY_CAPTURED, result);
    assertEquals(PaymentStatus.CAPTURED, payment.status());
}
```

Test projection nên kiểm tra event được xử lý lặp không tạo doanh thu hai lần. Consumer cần idempotency, ví dụ lưu event ID đã áp dụng hoặc dùng upsert có version.

## 4. Microservices là lựa chọn về ranh giới triển khai và vận hành

Microservices tách ứng dụng thành các service có thể được phát triển, triển khai và vận hành độc lập. Mỗi service cần có ownership rõ, giao tiếp qua contract mạng và chịu trách nhiệm với dữ liệu của mình.

Microservices có thể hữu ích khi:

- Một bounded context có nhu cầu scale độc lập rõ ràng.
- Nhóm sở hữu domain và có thể release độc lập.
- Các phần của hệ thống có SLA, security boundary hoặc công nghệ khác nhau.
- Tốc độ thay đổi của một miền gây cản trở release của phần khác.
- Nhóm đã có năng lực observability, automation, incident response và vận hành phân tán.

Chúng tạo thêm chi phí:

- Network timeout, retry, circuit breaker và partial failure.
- Eventual consistency, saga và xử lý giao dịch phân tán.
- Authentication/service identity, secrets và network policy.
- Logging, tracing, metrics xuyên service.
- Versioning API/event và tương thích ngược.
- Deployment pipeline, container/runtime, service discovery và on-call.
- Test contract, integration và end-to-end trên nhiều service.

Nếu nhóm chưa cần deploy hoặc scale độc lập, chia ứng dụng thành service có thể biến lời gọi method đơn giản thành network call có failure mode.

### 4.1. Bounded context không đồng nghĩa microservice

Một bounded context là ranh giới mô hình và ngôn ngữ nghiệp vụ. Một microservice là ranh giới triển khai/vận hành. Có thể ánh xạ một context thành một service, nhưng không phải quy tắc bắt buộc.

Modular monolith có thể tổ chức:

```text
shop/
  order/
    api/
    application/
    domain/
    infrastructure/
  catalog/
    api/
    application/
    domain/
    infrastructure/
  payment/
    api/
    application/
    domain/
    infrastructure/
  bootstrap/
```

Các module ở cùng process nhưng có API công khai và ownership dữ liệu rõ. Module Order không truy cập trực tiếp bảng nội bộ của Payment; nó gọi public API hoặc phát command/event nội bộ qua boundary được định nghĩa.

Cấu trúc này cho phép nhóm xác minh ranh giới trước khi cân nhắc tách deployment. Nếu sau này Payment cần scale/release độc lập và boundary đã ổn định, có thể tách nó thành service với thay đổi có kiểm soát.

### 4.2. Khi nào chưa nên tách service?

- Một nhóm nhỏ đang sở hữu toàn ứng dụng và release cùng nhịp.
- Các module thường xuyên cần transaction ACID chung.
- Domain boundary còn thay đổi liên tục.
- Hệ thống chưa có tracing, metrics, deployment automation và khả năng xử lý sự cố phân tán.
- Lợi ích scale/release độc lập chưa được đo lường.

Không dùng microservices chỉ để giải quyết package coupling. Trước hết hãy tạo module boundary, giảm truy cập dữ liệu chéo và test dependency. Nếu ranh giới trong cùng process vẫn không ổn định, tách qua mạng sẽ làm việc phối hợp khó hơn.

## 5. So sánh chi phí và lợi ích

| Lựa chọn | Lợi ích chính | Chi phí/rủi ro | Bằng chứng nên có trước khi chọn |
| --- | --- | --- | --- |
| DDD chiến lược | Ngôn ngữ chung, context rõ, giảm hiểu nhầm domain | Workshop, glossary, context mapping và phối hợp nhóm | Thuật ngữ xung đột, nhiều context hoặc nhiều nhóm |
| DDD chiến thuật | Invariant được bảo vệ trong model | Aggregate, factory, repository, mapping và learning curve | Quy tắc phức tạp, state transition quan trọng |
| CQRS đơn giản | Tách use case ghi/đọc, dễ tối ưu query riêng | Nhiều handler và model hơn | Query và command có nhu cầu khác nhau |
| CQRS với projection/event | Read model chuyên biệt, scale đọc riêng | Eventual consistency, projection rebuild, retry/idempotency | Query nặng, read/write workload khác biệt rõ |
| Microservices | Deploy/scale/ownership độc lập | Network, observability, security và vận hành phân tán | Nhu cầu độc lập đo được, team và platform sẵn sàng |
| Modular monolith | Module boundary rõ, vận hành một process | Cần kỷ luật dependency và ownership dữ liệu | Muốn cô lập domain nhưng chưa cần deploy riêng |

Một kỹ thuật có thể được áp dụng theo mức độ. DDD không phải bật hết tactical patterns; CQRS có thể chỉ là hai use case; microservices có thể là mục tiêu tương lai sau khi modular monolith chứng minh boundary.

## 6. Ví dụ chọn giải pháp cho một hệ thống bán hàng

Giả sử nhóm xây ứng dụng bán hàng với các chức năng: quản lý danh mục, đặt đơn, thanh toán và báo cáo doanh thu.

### Bước 1: Phân loại độ phức tạp

- Catalog: phần lớn CRUD, quy tắc đơn giản.
- Order: có invariant về dòng hàng, giá tại thời điểm đặt và trạng thái.
- Payment: tích hợp provider, idempotency, retry và trạng thái bất đồng bộ.
- Revenue report: query tổng hợp nhiều nguồn, không cần cập nhật tức thì từng mili giây.

### Bước 2: Chọn kỹ thuật có mục tiêu

| Module | Lựa chọn ban đầu | Lý do |
| --- | --- | --- |
| Catalog | CRUD/module đơn giản | Không có domain complexity đáng kể |
| Order | DDD có chọn lọc | Aggregate bảo vệ invariant của đơn |
| Payment | Domain model + application ports/adapters | Tách policy thanh toán khỏi SDK provider |
| Revenue report | Read projection nếu query thực sự nặng | Read shape khác write model |
| Toàn hệ thống | Modular monolith | Chưa có yêu cầu deploy/scale độc lập |

### Bước 3: Đo rồi mới mở rộng

Theo dõi latency query, tải database, thời gian release, tần suất conflict giữa nhóm và lỗi tích hợp. Nếu báo cáo vẫn đáp ứng SLA bằng query/index đơn giản, không cần CQRS projection. Nếu Payment có nhu cầu deploy độc lập, boundary đã ổn định và nhóm có on-call/platform, khi đó mới đánh giá tách service.

Quyết định có thể thay đổi theo bằng chứng. Không cần cam kết từ đầu rằng toàn hệ thống sẽ trở thành microservices.

## 7. Kiểm thử để chứng minh abstraction đáng giá

Kiến trúc không chỉ được đánh giá bằng số interface. Test phải chứng minh ranh giới giúp bảo vệ hành vi hoặc giảm coupling.

### 7.1. Unit test cho domain policy

```java
package com.example.shop.order.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {

@Test
void orderTotalIsCalculatedFromValidatedLines() {
    var order = Order.place(
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
            List.of(
                    new OrderLine("keyboard", 2, new BigDecimal("25.00")),
                    new OrderLine("mouse", 1, new BigDecimal("10.00"))
            ));

    assertEquals(new BigDecimal("60.00"), order.total());
}

@Test
void orderCannotBeCreatedWithoutLines() {
    assertThrows(
            IllegalArgumentException.class,
            () -> Order.place(
                    UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
                    List.of()));
}
}
```

Test này có thể chạy không cần Spring hoặc database. Trong test thật, dùng UUID cố định cả ở trường hợp invalid để kết quả dễ tái tạo.

### 7.2. Application test bằng fake port

Use case có thể test với fake repository và ID generator. Test xác minh command gọi đúng port, lưu aggregate hợp lệ và trả kết quả mong muốn. Không cần mock ORM adapter nếu use case không phụ thuộc nó.

### 7.3. Contract test cho nhiều adapter

Nếu có cả JPA và JDBC adapter triển khai cùng port, chạy cùng một bộ contract tests cho cả hai. Contract nên kiểm tra semantics như save/find, not found, transaction boundary và optimistic locking. Điều này quan trọng hơn việc hai adapter chỉ cùng compile với interface.

### 7.4. Architecture test cho module boundary

Có thể dùng ArchUnit để ngăn module truy cập package nội bộ của module khác:

```java
package com.example.shop.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.shop",
        importOptions = ImportOption.DoNotIncludeTests.class
)
class ModuleBoundaryTest {
    @ArchTest
    static final ArchRule catalog_must_not_depend_on_order_internals =
            noClasses()
                    .that().resideInAPackage("..catalog..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..order.internal..");
}
```

Điều chỉnh package pattern theo quy ước dự án. Test này giữ boundary ngay cả khi các module cùng một process. Nó không chứng minh toàn bộ behavior hay transaction semantics; cần unit/integration tests tương ứng.

### 7.5. Test vận hành cho microservices

Nếu tách service, bổ sung test cho contract API/event, timeout, retry, duplicate event, out-of-order event, service unavailable và backward compatibility. Một unit test use case không thể chứng minh hệ thống phân tán xử lý partial failure đúng.

## 8. Dấu hiệu đang overengineering

Xem xét đơn giản hóa khi:

- Một use case phải đi qua nhiều interface/decorator nhưng mỗi lớp chỉ chuyển tiếp tham số.
- Có hai database/read model nhưng query thực tế vẫn đơn giản.
- Một CRUD entity bị tách thành nhiều aggregate/service chỉ để đồng bộ tên pattern.
- Service gọi nhau qua HTTP dù cùng nhóm, cùng release và cần transaction đồng bộ.
- Nhóm dành nhiều thời gian duy trì event schema/projection hơn giá trị báo cáo mang lại.
- Không ai biết module nào sở hữu dữ liệu vì mọi service cùng truy cập database.
- Có nhiều abstraction nhưng không có test chứng minh contract hoặc boundary cần thiết.

Đừng loại bỏ abstraction chỉ vì code nhiều hơn. Hãy hỏi nó bảo vệ invariant, ownership hay thay đổi nào. Nếu câu trả lời rõ và được test chứng minh, chi phí có thể đáng giá. Nếu chỉ tồn tại vì một quy ước hình thức, hãy cân nhắc bỏ.

## 9. Quy trình ra quyết định có thể kiểm chứng

1. Mô tả vấn đề bằng tình huống cụ thể, không dùng tên pattern.
2. Thu thập bằng chứng: latency, lỗi, tần suất thay đổi, coupling, thời gian release và nhu cầu scale.
3. Xác định policy/domain boundary và ownership dữ liệu.
4. Chọn giải pháp nhỏ nhất giải quyết được vấn đề.
5. Viết test cho invariant, port contract và module dependency.
6. Đo kết quả trước/sau: hiệu năng, lead time, lỗi và chi phí vận hành.
7. Ghi lại trade-off, giả định, điều kiện xem xét lại và người chịu trách nhiệm.
8. Chỉ mở rộng khi bằng chứng mới cho thấy giới hạn hiện tại đã xuất hiện.

Một Architecture Decision Record (ADR) ngắn nên ghi: bối cảnh, lựa chọn, phương án thay thế, hệ quả tích cực/tiêu cực, điều kiện xem xét lại. Ví dụ: “Giữ Payment là module trong modular monolith cho tới khi cần deploy độc lập hoặc SLA khác biệt được đo lường”.

## 10. Bài tập thực hành

**Bài tập A — Chọn DDD:** Với module Catalog chỉ CRUD tên và mô tả, xác định có cần aggregate/repository/domain service không. Với Order có quy tắc giá và trạng thái, chỉ ra invariant nào cần domain model bảo vệ.

**Bài tập B — Chọn CQRS:** Một màn hình danh sách đơn chỉ lọc theo trạng thái và ngày. So sánh query tối ưu/index với read model riêng. Nêu bằng chứng nào khiến bạn chọn projection.

**Bài tập C — Chọn microservices:** Payment cần tích hợp provider nhưng vẫn release cùng nhóm Order. Đánh giá modular monolith với adapter riêng so với service độc lập; tính cả network failure và vận hành.

**Bài tập D — Kiểm thử boundary:** Viết ArchUnit rule cấm Catalog phụ thuộc package internal của Order; sau đó thêm một class vi phạm trong branch thử nghiệm để xác minh rule bắt được.

**Bài tập E — CQRS consistency:** Mô tả hành vi UI khi command thành công nhưng read projection chưa cập nhật. Định nghĩa SLA freshness và cách test consumer idempotent.

**Bài tập F — ADR:** Viết ADR một trang cho quyết định giữ hệ thống ở modular monolith. Ghi rõ tín hiệu nào sẽ khiến nhóm xem xét tách một bounded context thành microservice.

### Câu hỏi tự kiểm tra

1. Vì sao DDD, CQRS và microservices không phải một bộ kiến trúc bắt buộc?
2. Strategic DDD khác tactical DDD thế nào?
3. Khi nào aggregate mang lại giá trị?
4. Bounded context có bắt buộc ánh xạ thành microservice không?
5. CQRS khác việc có method GET và POST như thế nào?
6. CQRS có bắt buộc event sourcing hoặc hai database không?
7. Eventual consistency ảnh hưởng trải nghiệm người dùng ra sao?
8. Vì sao microservices làm tăng failure mode và chi phí vận hành?
9. Modular monolith bảo vệ boundary bằng cách nào?
10. Những bằng chứng nào đủ mạnh để tách service?
11. Test nào chứng minh adapter cùng tuân thủ một port?
12. Architecture test có thể bảo vệ module boundary ra sao?
13. Khi nào abstraction trở thành overengineering?
14. ADR nên ghi những trade-off nào?
15. Làm sao đo lợi ích sau khi áp dụng một pattern?

## 11. Kết luận

**Tránh áp dụng đồng loạt DDD, CQRS hoặc microservices khi yêu cầu chưa cần** là một quyết định thiết kế có chủ đích. DDD giúp mô hình hóa miền phức tạp; CQRS hữu ích khi nhu cầu đọc và ghi khác nhau đáng kể; microservices phù hợp khi cần ownership, deploy hoặc scale độc lập và tổ chức đã sẵn sàng vận hành hệ thống phân tán.

Bắt đầu bằng policy và vấn đề quan sát được. Dùng DDD ở nơi có invariant và ngôn ngữ nghiệp vụ cần bảo vệ; tách query khi read workload thực sự khác write model; giữ modular monolith khi chưa cần ranh giới triển khai độc lập. Unit test, contract test, architecture test và số liệu vận hành giúp kiểm chứng lựa chọn. Mục tiêu là kiến trúc đủ đơn giản để hiểu và đủ vững để đáp ứng yêu cầu hiện tại, đồng thời có đường nâng cấp khi bằng chứng thay đổi.
