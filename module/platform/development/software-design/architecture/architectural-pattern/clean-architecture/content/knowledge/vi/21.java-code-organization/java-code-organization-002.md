# Thiết kế module domain, application, adapter và bootstrap theo quy mô hệ thống

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của domain, application, adapter và bootstrap trong một hệ thống theo Clean Architecture.
- Đặt class, interface và package vào đúng nơi dựa trên vai trò và hướng phụ thuộc.
- Tổ chức mã trong một ứng dụng nhỏ, một hệ thống nhiều module và một modular monolith có nhiều bounded context.
- Thiết kế input port, output port và adapter để thay đổi framework hoặc công nghệ lưu trữ mà không làm thay đổi chính sách nghiệp vụ.
- Kiểm soát cấu trúc bằng quy tắc build, unit test, integration test và architecture test.

Các ví dụ mã nguồn sử dụng Java 17 trở lên để minh họa record và các API collection hiện đại.

## 1. Tổ chức module là cách thực thi Dependency Rule

Clean Architecture yêu cầu mã nguồn phụ thuộc hướng vào các chính sách nghiệp vụ. Domain mô tả nghiệp vụ cốt lõi; application điều phối các ca sử dụng; adapter chuyển đổi giữa thế giới bên ngoài và các hợp đồng bên trong; bootstrap lắp ghép những thành phần cụ thể thành ứng dụng có thể chạy.

Một cấu trúc thư mục có tên domain, application, adapter và bootstrap chưa tự động tạo ra Clean Architecture. Điều quyết định là các module có giữ đúng ranh giới và hướng phụ thuộc hay không. Ví dụ, nếu một class trong domain import Spring, JPA hoặc một DTO của REST API thì ranh giới đã bị phá vỡ, dù class đó nằm trong thư mục domain.

Trong các sơ đồ dưới đây, mũi tên biểu thị chiều phụ thuộc của mã nguồn: thành phần ở bên trái biết và gọi thành phần ở bên phải.

~~~text
adapter.in.web -----------+
                          v
                      application ------> domain
                          ^
                          |
adapter.out.persistence --+

bootstrap ------> application
bootstrap ------> adapter.in.web
bootstrap ------> adapter.out.persistence
~~~

Application định nghĩa các hợp đồng mà ca sử dụng cần. Adapter bên ngoài triển khai những hợp đồng đó. Bootstrap biết các triển khai cụ thể để tạo và kết nối object graph. Domain không cần biết application, adapter hay bootstrap tồn tại.

Một nguyên tắc thực tế để quyết định vị trí của class là hỏi: “Ai cần khả năng này và ai chịu trách nhiệm về quy tắc này?”. Quy tắc như đơn hàng không được có dòng hàng rỗng thuộc domain. Việc một yêu cầu HTTP được chuyển thành lệnh đặt hàng thuộc adapter đầu vào. Việc lưu đơn hàng là một khả năng mà ca sử dụng cần, vì vậy application định nghĩa port tương ứng và adapter persistence triển khai port đó.

## 2. Bốn vùng trách nhiệm

### 2.1. Domain: mô hình và quy tắc nghiệp vụ

Domain chứa những khái niệm có ý nghĩa trong ngôn ngữ nghiệp vụ:

- Entity và aggregate bảo vệ tính nhất quán của trạng thái.
- Value object biểu diễn giá trị có quy tắc rõ ràng, chẳng hạn Money, OrderId hoặc EmailAddress.
- Domain service xử lý quy tắc không thuộc tự nhiên về một entity cụ thể.
- Domain event ghi nhận một sự kiện nghiệp vụ đã xảy ra.
- Specification hoặc policy có thể biểu diễn các quy tắc nghiệp vụ có thể tái sử dụng.

Domain không nên phụ thuộc vào Spring, Hibernate, Jakarta Persistence, servlet, JSON, SQL hoặc client của message broker. Những công nghệ này là chi tiết triển khai và có thể thay đổi theo môi trường.

Ví dụ, một dòng hàng phải có mã sản phẩm hợp lệ và số lượng dương. Quy tắc đó được bảo vệ ngay trong mô hình:

~~~java
package com.acme.shop.order.domain;

public record OrderLine(String sku, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

OrderId là value object giữ kiểu định danh rõ ràng trong domain:

~~~java
package com.acme.shop.order.domain;

import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}
~~~

Aggregate Order tiếp tục bảo vệ quy tắc của chính nó:

~~~java
package com.acme.shop.order.domain;

import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;

    private Order(OrderId id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        this.lines = List.copyOf(lines);
    }

    public static Order place(OrderId id, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }
        return new Order(id, lines);
    }

    public OrderId id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

OrderId có thể là một value object riêng. Các class trong domain nên thể hiện bất biến bằng constructor, factory method và hành vi có tên theo ngôn ngữ nghiệp vụ. Không cần tạo interface cho mọi entity; chỉ tạo abstraction khi có ranh giới hoặc hành vi đa hình thực sự cần thiết.

### 2.2. Application: điều phối ca sử dụng

Application diễn đạt hệ thống làm gì đối với một yêu cầu nghiệp vụ. Mỗi use case thường có một đầu vào rõ ràng, phối hợp domain object và các cổng cần thiết, quản lý luồng xử lý, rồi trả kết quả cho bên gọi.

Application thường chứa:

- Input port: hợp đồng mà adapter đầu vào gọi, chẳng hạn PlaceOrderUseCase.
- Use case service: triển khai luồng nghiệp vụ của ca sử dụng.
- Output port: hợp đồng mà use case cần từ bên ngoài, chẳng hạn OrderRepository hoặc PaymentGateway.
- Command, query, result và các kiểu dữ liệu phục vụ ranh giới use case.
- Quyết định ở cấp use case như transaction boundary hoặc quyền truy cập. Cơ chế framework cụ thể để mở transaction nên được cung cấp qua cấu hình, decorator hoặc adapter, tránh làm use case phụ thuộc Spring chỉ vì cần transaction.

Application không nên nhận HttpServletRequest, trả về ResponseEntity hoặc phụ thuộc trực tiếp vào Spring Data repository. Nó làm việc với các kiểu dữ liệu và hợp đồng do chính lớp trong định nghĩa.

Ví dụ, input port và command của ca sử dụng đặt trong application:

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;

public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}
~~~

~~~java
package com.acme.shop.order.application;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
    UUID orderId,
    List<Line> lines
) {
    public record Line(String sku, int quantity) {}
}
~~~

Kết quả của use case cũng thuộc application, nhờ vậy adapter đầu vào không phải phụ thuộc trực tiếp vào kiểu domain:

~~~java
package com.acme.shop.order.application;

import java.util.UUID;

public record PlaceOrderResult(UUID orderId) {}
~~~

Use case cần lưu đơn hàng, vì vậy application định nghĩa output port:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
~~~

Use case service điều phối domain và output port:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.OrderLine;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        var lines = command.lines().stream()
            .map(line -> new OrderLine(line.sku(), line.quantity()))
            .toList();

        var order = Order.place(new OrderId(command.orderId()), lines);
        orders.save(order);
        return new PlaceOrderResult(order.id().value());
    }
}
~~~

Ví dụ đã lược bỏ transaction, kiểm tra tồn kho và xử lý lỗi để tập trung vào ranh giới phụ thuộc. Trong ứng dụng thực tế, hãy xác định rõ use case nào mở transaction và các lỗi nghiệp vụ nào được trả về cho adapter đầu vào.

### 2.3. Adapter: chuyển đổi giữa hợp đồng và công nghệ

Adapter là nơi chuyển đổi dữ liệu, giao thức và API bên ngoài thành các hợp đồng mà application hoặc domain hiểu được. Có hai nhóm thường gặp:

**Adapter đầu vào (driving/primary adapter)** khởi chạy một use case. Ví dụ: REST controller, GraphQL resolver, CLI handler, message consumer hoặc giao diện dòng lệnh quản trị. Adapter đầu vào đọc định dạng bên ngoài, xác thực cấu trúc, chuyển thành command/query và gọi input port.

**Adapter đầu ra (driven/secondary adapter)** thực hiện một khả năng mà use case yêu cầu. Ví dụ: adapter JPA, JDBC, HTTP client gọi dịch vụ thanh toán, object storage hoặc message publisher. Adapter đầu ra triển khai output port do application định nghĩa.

REST controller chỉ cần biết input port:

Các DTO HTTP thuộc package adapter web. Có thể đặt mỗi record trong một file riêng:

~~~java
package com.acme.shop.order.adapter.in.web;

import java.util.List;
import java.util.UUID;

record CreateOrderRequest(UUID orderId, List<Line> lines) {
    record Line(String sku, int quantity) {}
}

record CreateOrderResponse(UUID orderId) {}
~~~

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
        @RequestBody CreateOrderRequest request
    ) {
        var command = new PlaceOrderCommand(
            request.orderId(),
            request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        var result = placeOrder.handle(command);
        return ResponseEntity.accepted()
            .body(new CreateOrderResponse(result.orderId()));
    }
}
~~~

CreateOrderRequest và CreateOrderResponse là kiểu dữ liệu của adapter web. Chúng không nên được dùng làm domain entity hoặc command nội bộ nếu việc đó khiến application phụ thuộc vào định dạng HTTP.

Adapter persistence triển khai output port. Entity JPA và mapper thuộc adapter:

~~~java
package com.acme.shop.order.adapter.out.persistence;

import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;
import org.springframework.stereotype.Repository;

@Repository
final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository repository;

    JpaOrderRepositoryAdapter(SpringDataOrderJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(Order order) {
        repository.save(OrderJpaMapper.toEntity(order));
    }
}
~~~

OrderJpaMapper chuyển đổi giữa Order và OrderJpaEntity. Nhờ vậy, việc đổi schema, ORM hoặc cơ sở dữ liệu chủ yếu ảnh hưởng adapter persistence. Domain không cần gắn annotation JPA hoặc mang theo lazy-loading proxy.

### 2.4. Bootstrap: lắp ghép ứng dụng

Bootstrap là composition root: nơi tạo các thành phần, chọn implementation và kết nối dependency. Với ứng dụng Spring Boot, vùng này thường chứa class khởi động, cấu hình bean, cấu hình môi trường và cấu hình tích hợp.

Ví dụ cấu hình use case:

~~~java
package com.acme.shop.bootstrap;

import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.service.PlaceOrderService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderWiring {
    @Bean
    PlaceOrderUseCase placeOrderUseCase(OrderRepository orders) {
        return new PlaceOrderService(orders);
    }
}
~~~

Spring có thể phát hiện JpaOrderRepositoryAdapter qua component scanning và truyền implementation đó vào bean cấu hình. Class khởi động nên đặt ở package gốc com.acme.shop hoặc cấu hình scanBasePackages để Spring quét được cả bootstrap lẫn các adapter nằm trong package con tương ứng. Ở môi trường khác, composition root có thể chọn một adapter giả lập hoặc adapter khác mà không thay đổi use case.

Bootstrap được phép biết các adapter cụ thể vì nhiệm vụ của nó là lắp ghép chúng. Tuy nhiên, logic nghiệp vụ không nên chuyển vào class cấu hình hoặc class khởi động.

## 3. Một lát cắt hoàn chỉnh qua các vùng

Với use case đặt hàng, luồng xử lý đi qua các thành phần như sau:

~~~text
HTTP request
    |
    v
OrderController                 adapter.in.web
    |
    v
PlaceOrderUseCase               application input port
    |
    v
PlaceOrderService               application
    |
    +------> Order / OrderLine  domain
    |
    v
OrderRepository                 application output port
    ^
    |
JpaOrderRepositoryAdapter       adapter.out.persistence
    |
    v
Spring Data / database

ShopApplication + OrderWiring   bootstrap
    |
    +------ tạo PlaceOrderService
    +------ cung cấp OrderRepository implementation
    +------ khởi chạy ứng dụng
~~~

Controller không gọi thẳng JpaOrderRepositoryAdapter. PlaceOrderService không biết HTTP hay JPA. Cả hai cùng phụ thuộc vào hợp đồng phù hợp với vai trò của chúng. Điều này giúp thay REST bằng message consumer, hoặc thay JPA bằng JDBC, mà không phải viết lại quy tắc đặt hàng.

## 4. Cấu trúc package và module theo quy mô

Không có một số lượng module tối ưu cho mọi dự án. Hãy bắt đầu bằng ranh giới nghiệp vụ và yêu cầu kiểm soát phụ thuộc; chỉ tách module vật lý khi việc đó mang lại lợi ích rõ ràng cho build, quyền sở hữu hoặc triển khai.

### 4.1. Hệ thống nhỏ: một build module, nhiều package

Với một ứng dụng đơn giản, một nhóm nhỏ và một đơn vị triển khai, một Gradle/Maven module là đủ. Giữ các ranh giới bằng package và quy ước import:

~~~text
com.acme.shop
├── order
│   ├── domain
│   │   ├── Order.java
│   │   ├── OrderId.java
│   │   └── OrderLine.java
│   ├── application
│   │   ├── PlaceOrderCommand.java
│   │   ├── port
│   │   │   ├── in
│   │   │   │   └── PlaceOrderUseCase.java
│   │   │   └── out
│   │   │       └── OrderRepository.java
│   │   └── service
│   │       └── PlaceOrderService.java
│   └── adapter
│       ├── in
│       │   └── web
│       │       ├── OrderController.java
│       │       └── CreateOrderRequest.java
│       └── out
│           └── persistence
│               ├── JpaOrderRepositoryAdapter.java
│               ├── OrderJpaEntity.java
│               └── OrderJpaMapper.java
└── bootstrap
    ├── ShopApplication.java
    └── OrderWiring.java
~~~

Cách tổ chức theo feature/bounded context ở cấp cao nhất giúp các class liên quan đến đơn hàng nằm gần nhau. Bên trong feature, các package domain, application và adapter làm rõ ranh giới kiến trúc. Khi số feature tăng, nhóm có thể áp dụng cùng quy ước cho catalog, payment hoặc shipping.

Ở quy mô này, review code và architecture test có thể là lớp bảo vệ chính. Tuy vậy, đừng để một package chung như service, controller hoặc repository trở thành nơi chứa mọi feature; cách đó khiến một thay đổi nghiệp vụ phải tìm class ở nhiều vùng kỹ thuật và làm mờ quyền sở hữu.

### 4.2. Hệ thống vừa: tách module khi cần ràng buộc ở build

Khi nhiều nhóm cùng phát triển, thời gian build tăng hoặc cần ngăn phụ thuộc sai ngay lúc biên dịch, có thể tách một feature thành các Gradle/Maven module:

~~~text
orders-domain
orders-application
orders-adapter-web
orders-adapter-persistence
shop-bootstrap
~~~

Quy tắc phụ thuộc có thể được biểu diễn như sau:

| Module | Được phụ thuộc vào | Không nên phụ thuộc vào |
|---|---|---|
| orders-domain | Thư viện Java nhỏ, thuần domain | Application, adapter, Spring, JPA |
| orders-application | orders-domain | Adapter cụ thể, HTTP, ORM |
| orders-adapter-web | orders-application | Persistence adapter |
| orders-adapter-persistence | orders-application, orders-domain | Adapter web |
| shop-bootstrap | Các module cần lắp ghép | Không chứa quy tắc nghiệp vụ |

Trong Gradle multi-project, dependency giữa module được khai báo tường minh bằng project dependency. Ví dụ, orders-application phụ thuộc orders-domain; orders-adapter-persistence phụ thuộc orders-application và orders-domain; shop-bootstrap phụ thuộc vào application và các adapter cần khởi tạo. Không khai báo dependency ngược từ domain đến adapter chỉ để thuận tiện cho việc import một class.

Việc tách module vật lý tạo ràng buộc mạnh hơn package, nhưng cũng làm tăng cấu hình build, thời gian bảo trì và số hợp đồng phải quản lý. Chỉ tách khi nhóm thực sự cần compiler/build ngăn một loại phụ thuộc, cần quyền sở hữu độc lập hoặc có nhịp thay đổi khác nhau. Nếu chưa có nhu cầu đó, package boundary trong một module vẫn có thể là lựa chọn tốt.

### 4.3. Hệ thống lớn: modular monolith theo bounded context

Với nhiều năng lực nghiệp vụ và nhiều nhóm, tổ chức theo bounded context trước, sau đó giữ các lớp bên trong từng context:

~~~text
modules
├── orders
│   ├── domain
│   ├── application
│   ├── adapter
│   │   ├── in
│   │   └── out
│   └── module-api
├── catalog
│   ├── domain
│   ├── application
│   ├── adapter
│   └── module-api
├── payments
│   ├── domain
│   ├── application
│   ├── adapter
│   └── module-api
└── platform-bootstrap
~~~

Mỗi bounded context sở hữu mô hình và quy tắc riêng. Orders không nên truy cập trực tiếp repository hoặc entity nội bộ của Payments. Nếu Orders cần thanh toán, nó sử dụng một hợp đồng được công bố, gọi qua port hoặc trao đổi integration event. module-api chỉ nên công bố những kiểu dữ liệu và thao tác cần cho tích hợp; không biến nó thành nơi chia sẻ toàn bộ model nội bộ.

Một modular monolith vẫn có thể được triển khai thành một ứng dụng duy nhất. Ranh giới module giúp nhóm thay đổi và kiểm soát phụ thuộc độc lập mà không phải trả chi phí vận hành phân tán. Chỉ tách thành service triển khai độc lập khi có nhu cầu rõ về quyền sở hữu, mở rộng tải, chu kỳ phát hành, cách ly lỗi hoặc giới hạn bảo mật. Việc hệ thống có nhiều package hoặc nhiều developer tự nó chưa đủ để biện minh cho microservices.

## 5. Đặt interface và kiểu dữ liệu đúng phía

Một lỗi phổ biến là đặt mọi interface vào package có tên interfaces hoặc adapters. Vị trí đúng phụ thuộc vào bên cần hợp đồng:

- Input port thuộc application vì adapter đầu vào cần một hợp đồng để gọi use case.
- Output port thuộc application hoặc domain tùy khái niệm và trách nhiệm. Nếu nó là khả năng mà một use case cần, thường đặt trong application.
- Implementation của output port thuộc adapter vì nó phụ thuộc công nghệ cụ thể.
- DTO của REST, message schema hoặc persistence entity thuộc adapter tương ứng.
- Entity, value object và domain event thuộc domain khi chúng biểu diễn ngôn ngữ và quy tắc nghiệp vụ.

Không nên tạo một interface chỉ để đổi tên một class hoặc để mọi class đều có cặp IThing/Thing. Abstraction có ích khi nó đánh dấu một ranh giới, đảo chiều phụ thuộc hoặc cho phép thay thế implementation có ý nghĩa.

Cũng cần phân biệt domain event với integration event. Domain event mô tả điều đã xảy ra trong mô hình nghiệp vụ. Integration event là hợp đồng công bố ra ngoài một bounded context; nó thường được adapter ánh xạ từ domain event và có schema, versioning cùng quy tắc tương thích riêng. Không phát tán trực tiếp class entity nội bộ qua message broker.

## 6. Kiểm soát ranh giới bằng kiểm thử và build

Mỗi vùng cần loại kiểm thử phù hợp:

| Vùng | Kiểm thử phù hợp | Điều cần xác minh |
|---|---|---|
| Domain | Unit test | Invariant, trạng thái hợp lệ, quy tắc nghiệp vụ |
| Application | Unit test với fake/mock port | Luồng use case, gọi port, xử lý kết quả và lỗi |
| Adapter | Integration test | Mapping, truy vấn, HTTP/message contract, cấu hình công nghệ |
| Bootstrap | Context/startup test | Các dependency được lắp ghép đúng, ứng dụng khởi động được |
| Toàn kiến trúc | Architecture test và build rules | Không có phụ thuộc đi ngược ranh giới |

Ví dụ dùng ArchUnit để ngăn domain phụ thuộc framework và application phụ thuộc adapter:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.shop")
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule domainMustNotUseFrameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule applicationMustNotDependOnAdapters =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..");
}
~~~

Các rule trên là điểm khởi đầu; hãy điều chỉnh package pattern theo cấu trúc thực tế. Nếu đã tách Gradle/Maven module, dependency declaration nên ngăn phần lớn hướng phụ thuộc sai ngay trong build. Architecture test vẫn hữu ích để bảo vệ quy tắc ở cấp package, kiểm tra các ngoại lệ và ngăn ai đó vô tình nới lỏng module dependency.

Đừng chỉ kiểm tra rằng package có đúng tên. Một class có thể nằm trong adapter nhưng vẫn bị application gọi trực tiếp qua concrete type. Kiểm tra phải tập trung vào dependency thực tế và hợp đồng được sử dụng.

## 7. Lộ trình tái cấu trúc một hệ thống hiện hữu

Có thể chuyển dần mà vẫn giữ ứng dụng chạy được:

1. Chọn một ca sử dụng có phạm vi vừa phải, chẳng hạn đặt hàng, và mô tả luồng hiện tại từ đầu vào đến database.
2. Xác định quy tắc nghiệp vụ cần giữ ổn định; đưa entity, value object và invariant vào domain thuần Java.
3. Tách luồng điều phối thành use case trong application. Thay các lời gọi trực tiếp đến framework bằng input/output port phù hợp.
4. Di chuyển REST controller, message consumer và persistence implementation vào adapter. Viết mapper ở ranh giới để chuyển đổi DTO và persistence entity.
5. Đưa cấu hình dependency injection và việc chọn implementation về bootstrap.
6. Viết unit test cho domain và application, integration test cho adapter, rồi thêm architecture rule để ngăn phụ thuộc quay lại.
7. Lặp lại theo từng use case hoặc bounded context. Chỉ tách Gradle/Maven module khi package boundary đã ổn định và có nhu cầu build hoặc ownership cụ thể.

Trong mỗi bước, giữ cho ứng dụng có thể build và chạy. Nếu một class vừa chứa quy tắc nghiệp vụ vừa gọi database, hãy tách trách nhiệm theo một lát cắt nhỏ, thay vì di chuyển hàng loạt file chỉ dựa trên tên package.

## 8. Những dấu hiệu tổ chức module chưa tốt

| Dấu hiệu | Hệ quả | Hướng xử lý |
|---|---|---|
| Domain import annotation hoặc class framework | Quy tắc nghiệp vụ gắn với công nghệ | Loại dependency framework khỏi domain; ánh xạ ở adapter |
| Application gọi concrete repository JPA | Use case phụ thuộc chi tiết lưu trữ | Định nghĩa output port ở phía trong, triển khai ở adapter |
| Controller chứa tính toán giá hoặc trạng thái đơn hàng | Quy tắc bị khóa trong giao thức HTTP | Chuyển quy tắc vào domain, điều phối trong application |
| Một package common chứa DTO, entity và helper của mọi feature | Phụ thuộc chéo và quyền sở hữu mơ hồ | Đưa kiểu dữ liệu về bounded context sở hữu chúng |
| Các module import lẫn nhau theo vòng tròn | Build khó kiểm soát, ranh giới không rõ | Xác định lại owner của abstraction và hợp đồng tích hợp |
| Bootstrap chứa logic quyết định nghiệp vụ | Cấu hình trở thành một use case ngầm | Chuyển quyết định vào domain/application |
| Tạo quá nhiều module rất nhỏ | Build và cấu hình phức tạp | Gộp module khi không có nhu cầu độc lập thực tế |

Một package có tên đúng nhưng phụ thuộc sai vẫn là kiến trúc sai. Ngược lại, một ứng dụng đơn module vẫn có thể giữ Clean Architecture nếu hợp đồng, chiều phụ thuộc và kiểm thử được duy trì rõ ràng.

## 9. Checklist review thiết kế

Trước khi chấp nhận một thay đổi về cấu trúc, hãy kiểm tra:

- [ ] Domain biểu diễn quy tắc nghiệp vụ và không phụ thuộc framework hoặc adapter.
- [ ] Application có use case rõ ràng, input port và các output port cần thiết.
- [ ] Adapter đầu vào chuyển đổi request/message thành lời gọi use case.
- [ ] Adapter đầu ra triển khai port và giữ chi tiết công nghệ ở phía ngoài.
- [ ] DTO, persistence entity và integration schema không rò rỉ vào domain.
- [ ] Bootstrap là nơi lắp ghép implementation và cấu hình ứng dụng.
- [ ] Không có dependency cycle giữa package hoặc module.
- [ ] Kiểm thử xác minh cả hành vi use case lẫn quy tắc phụ thuộc.
- [ ] Mức độ tách module phù hợp với quy mô nhóm, build và yêu cầu triển khai.

## 10. Bài tập vận dụng

Một hệ thống bán hàng hiện tại có một class OrderService vừa nhận request từ REST, vừa kiểm tra quy tắc đặt hàng, vừa ghi dữ liệu qua Spring Data JPA, vừa gọi dịch vụ thanh toán. Hãy đề xuất cách tổ chức lại theo bốn vùng.

Trong câu trả lời, hãy:

1. Chỉ ra những quy tắc nào thuộc domain và những bước điều phối nào thuộc application.
2. Đề xuất input port và ít nhất hai output port mà use case cần.
3. Xác định adapter đầu vào và các adapter đầu ra tương ứng.
4. Chỉ ra những class nào được đặt trong bootstrap để lắp ghép implementation.
5. Chọn cấu trúc package hoặc module phù hợp với quy mô nhóm, giải thích vì sao.
6. Nêu ít nhất hai architecture rule hoặc loại test giúp ngăn phụ thuộc sai quay trở lại.

Một thiết kế tốt phải làm rõ ai sở hữu từng hợp đồng, chiều phụ thuộc của từng module và vị trí chuyển đổi giữa mô hình nghiệp vụ với công nghệ bên ngoài.
