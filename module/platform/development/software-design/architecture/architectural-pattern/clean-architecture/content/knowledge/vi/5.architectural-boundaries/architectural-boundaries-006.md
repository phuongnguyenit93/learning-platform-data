# Kiểm soát dữ liệu đi qua biên để tránh chia sẻ chi tiết triển khai

## 1. Vì sao dữ liệu đi qua biên cũng có thể phá vỡ kiến trúc?

Một ứng dụng bán hàng có chức năng báo phí giao hàng. Ban đầu, API dùng Spring MVC và JDBC để lấy đơn hàng từ PostgreSQL. Nhóm muốn sau này có thể thêm giao diện dòng lệnh (CLI), thay thư viện truy cập dữ liệu và kiểm thử việc tính phí mà không khởi động web server.

Lập trình viên đã chia package thành `controller`, `application` và `persistence`, nhưng use case vẫn có phương thức:

```java
// Chống ví dụ: kiểu dữ liệu của tầng ngoài đi vào tầng ứng dụng.
public ResponseEntity<OrderJpaEntity> quoteShipping(
        HttpServletRequest request,
        Pageable page) {
    // ...
}
```

Vấn đề không nằm ở tên package. **Biên giữa các tầng đã bị xuyên thủng bằng các kiểu dữ liệu của tầng ngoài**:

- `HttpServletRequest` và `ResponseEntity` buộc use case biết Spring và giao thức HTTP.
- `Pageable` mang một quy ước phân trang của thư viện/framework vào chính sách ứng dụng.
- `OrderJpaEntity` mang mô hình persistence, annotation, lazy loading và có thể cả cấu trúc bảng dữ liệu sang phía sử dụng.

Ngay cả khi code đi qua một interface, **chữ ký của interface có thể mang phụ thuộc sai chiều**. Đổi HTTP, ORM hoặc database lúc này có khả năng buộc sửa use case. Nếu đối tượng persistence được serialize thẳng thành JSON, client còn có thể vô tình phụ thuộc vào các trường nội bộ.

**Mục tiêu của bài:** Thiết kế và kiểm soát dữ liệu đi qua ranh giới giữa entity, use case, boundary, adapter và framework theo **Dependency Rule**. Người học sẽ biết chọn kiểu dữ liệu do bên trong sở hữu, thực hiện mapping ở adapter, hạn chế rò rỉ chi tiết kỹ thuật và kiểm thử hợp đồng để hệ thống dễ thay đổi hơn.

Bài thuộc chương **Ranh giới kiến trúc** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Đúng với mục tiêu áp dụng Clean Architecture của module, kiến thức ở đây tập trung vào việc tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework, đồng thời hỗ trợ thiết kế port/adapter, composition root và kiểm thử phụ thuộc.

## 2. “Biên kiến trúc” là gì và dữ liệu nào đi qua?

**Biên kiến trúc** (*architectural boundary*) là đường phân chia các thành phần có **trách nhiệm và lý do thay đổi khác nhau**. Ví dụ:

1. **HTTP adapter → use case:** chuyển yêu cầu từ thế giới HTTP thành một lệnh hoặc request model của ứng dụng.
2. **Use case → domain:** đưa các giá trị nghiệp vụ vào entity hoặc domain service để áp dụng chính sách.
3. **Use case ↔ persistence port:** use case yêu cầu đọc/ghi dữ liệu bằng hợp đồng do phía trong định nghĩa; adapter hiện thực bằng SQL/ORM.
4. **Use case → presenter/output adapter:** trả kết quả ở dạng có ý nghĩa với ứng dụng; adapter chuyển sang JSON, HTML, gRPC hoặc giao diện khác.
5. **Use case ↔ dịch vụ ngoài:** adapter chuyển đổi dữ liệu của SDK/nhà cung cấp sang kiểu dữ liệu ổn định mà ứng dụng hiểu.

Khi một lời gọi đi qua biên, không chỉ có **giá trị** đi qua; còn có cả **kiểu dữ liệu, tên trường, quy tắc hợp lệ, cách biểu diễn lỗi, vòng đời đối tượng và giả định về công nghệ**. Mỗi yếu tố đó có thể trở thành phụ thuộc nếu không được thiết kế có chủ đích.

### 2.1. Dependency Rule áp dụng cả cho kiểu tham số và giá trị trả về

Trong Clean Architecture, phụ thuộc mã nguồn phải hướng **vào trong**, về phía chính sách nghiệp vụ. Điều này áp dụng cho toàn bộ chữ ký:

```text
Không phù hợp:
application/QuoteShipping --> org.springframework.http.ResponseEntity
application/OrderReader   --> org.springframework.data.domain.Page
domain/Order              --> jakarta.persistence.Entity

Phù hợp hơn:
web/ShippingController    --> application/QuoteShippingCommand
application/QuoteShipping --> application/OrderReader
jdbc/JdbcOrderReader      --> application/OrderReader
jdbc/JdbcOrderReader      --> domain/Order
```

Mã nguồn ở tầng ngoài **được phép biết** kiểu của tầng trong để thực hiện mapping và lắp ghép. Tầng trong không phải biết kiểu do framework, driver hay SDK bên ngoài sở hữu.

**Nguyên tắc thực hành:** dữ liệu đi vào và đi ra qua biên phải có **hợp đồng rõ ràng**, với kiểu mà bên sử dụng phía chính sách có thể hiểu mà không import chi tiết triển khai. Dữ liệu đơn giản thường là các giá trị bất biến, record/DTO tự định nghĩa hoặc entity/value object của domain ở đúng ranh giới.

### 2.2. Luồng dữ liệu và chiều phụ thuộc mã nguồn

```mermaid
flowchart TB
    subgraph Outer["Interface adapters / Frameworks & Drivers"]
       HTTP["HTTP Controller (JSON, request, response)"]
       JDBC["JDBC Adapter (SQL, ResultSet)"]
       BOOT["Composition root (wiring)"]
    end
    subgraph App["Application / Use Cases"]
       CMD["QuoteShippingCommand"]
       UC["QuoteShippingUseCase"]
       PORT["OrderReader (output port)"]
       OUT["ShippingQuote (output model)"]
    end
    subgraph Domain["Domain / Entities"]
       ORDER["Order / shippingFeeVnd()"]
    end
    HTTP -->|"tạo"| CMD
    CMD --> UC
    UC --> PORT
    UC --> ORDER
    UC --> OUT
    JDBC -.->|"implements"| PORT
    JDBC -->|"mapping"| ORDER
    HTTP -->|"đọc và trình bày"| OUT
    BOOT -->|"kết nối"| UC
    BOOT -->|"kết nối"| JDBC
```

Mũi tên diễn tả **quan hệ phụ thuộc, tạo và mapping**. Khi chạy, use case gọi `OrderReader.findById`; đối tượng thực thi có thể là `JdbcOrderReader`. Điều đó không khiến use case phải import JDBC, vì port thuộc application còn adapter phụ thuộc vào port.

## 3. Phân biệt các kiểu dữ liệu ở từng ranh giới

Không có một “DTO chung” nên dùng cho mọi nơi. Mỗi mô hình dữ liệu có **bên sở hữu và mục đích riêng**.

| Loại dữ liệu | Bên sở hữu điển hình | Mục đích | Có nên truyền nguyên vẹn vào domain/use case? |
| --- | --- | --- | --- |
| HTTP request, path/query param, JSON transport DTO | HTTP adapter | Đọc/ghi giao thức, validation ở mức transport | Không truyền thẳng các kiểu framework; chuyển sang input model |
| Use-case command/request model | Application | Mô tả input một hành động, không ràng buộc giao thức | Có; use case sở hữu hợp đồng này |
| Entity, value object, domain policy | Domain | Bất biến, khái niệm và quy tắc nghiệp vụ | Có, tại biên phù hợp; không expose nguyên entity làm public API khi không cần |
| Port interface và kiểu hợp đồng port | Domain/Application theo nhu cầu | Diễn tả năng lực phải được cung cấp | Có; tránh phụ thuộc SDK/driver |
| ORM entity, SQL row, `ResultSet`, document database | Persistence adapter | Đọc/ghi và ánh xạ lưu trữ | Không; chuyển sang dữ liệu do phía trong định nghĩa |
| SDK request/response, thông báo của bên thứ ba | External-service adapter | Tương tác với nhà cung cấp | Không; chuyển sang mô hình hoặc kết quả của use case |
| Use-case response/output model | Application | Công bố kết quả dùng được cho nhiều đầu ra | Có; adapter chuyển sang hình thức trình bày |
| HTTP response DTO, gRPC protobuf, UI view model | Output adapter | Định dạng payload cho một kênh | Không đưa ngược vào use case/domain |

### 3.1. Dữ liệu “đơn giản” nghĩa là gì?

“Đơn giản” không đồng nghĩa phải trả về `Map<String, Object>` hoặc chỉ dùng `String`. Một hợp đồng tốt có thể là:

```java
// Kiểu do application sở hữu, không import framework.
public record ShippingQuote(
        String orderId,
        long shippingFeeVnd,
        long totalVnd) {}
```

Tính **đơn giản** ở đây là: trường dữ liệu thể hiện đúng ý nghĩa, có kiểu được kiểm soát, không chứa object quản lý session, connection, framework request, proxy lazy loading hoặc callback kỹ thuật. Đối với Java, record bất biến thường thuận tiện; ở ngôn ngữ khác có thể dùng immutable DTO, struct, data class hoặc value object tương đương.

Không nhất thiết tạo bản sao cho *mọi* lời gọi bên trong một mô-đun có chung quyền sở hữu. Cần mapping rõ ở **ranh giới có lý do thay đổi khác nhau**; thêm lớp DTO một-một ở mọi dòng code sẽ làm tăng chi phí bảo trì.

## 4. Quy trình kiểm soát dữ liệu qua biên

Một cách làm nhất quán gồm năm quyết định:

1. **Xác định bên sở hữu hợp đồng:** use case quyết định cần input nào, kết quả nào và port nào; HTTP/ORM không quyết định hộ.
2. **Định nghĩa ngữ nghĩa, không chỉ kiểu:** `totalVnd` là tiền trước hay sau phí? `createdAt` ở múi giờ nào? `null` mang nghĩa gì? Mỗi trường cần được hiểu thống nhất.
3. **Mapping tại adapter:** chuyển từ JSON/query/row/SDK sang kiểu do domain hoặc application định nghĩa, và ngược lại ở output adapter.
4. **Kiểm tra đầu vào đúng cấp:** transport kiểm tra cú pháp, use case kiểm tra điều kiện của hành động, domain bảo vệ bất biến; adapter kiểm tra dữ liệu nhận từ nguồn ngoài trước khi đưa vào trong.
5. **Kiểm chứng hợp đồng và hướng import:** unit test cho domain/use case, integration test cho adapter, contract test nơi cần thiết và phép kiểm tra kiến trúc chặn import ngược.

Một điều kiện ở adapter có thể trùng về mặt hình thức với điều kiện domain nhưng khác mục đích. Ví dụ adapter từ chối JSON không phải số; domain vẫn phải bảo vệ ràng buộc `subtotalVnd >= 0` để các kênh khác không thể bỏ qua.

## 5. Ví dụ thực hành: báo phí giao hàng nhưng không lộ Spring hoặc JDBC

Giả định:

- Đơn có tổng giá trị hàng hóa (`subtotalVnd`) và khu vực giao hàng.
- Đơn từ **500.000 VNĐ** được miễn phí giao; nhỏ hơn ngưỡng thì **25.000 VNĐ** nội thành hoặc **40.000 VNĐ** ngoại thành.
- REST API có đường dẫn `GET /orders/{id}/shipping-quote`.
- Dữ liệu được lưu ở PostgreSQL, adapter dùng JDBC.

Ta muốn đổi framework HTTP, thay JDBC bằng công nghệ khác, hoặc test chính sách mà **không sửa use case** nếu hợp đồng nghiệp vụ vẫn đáp ứng. Code dưới đây sử dụng cú pháp Java 17+, chia thành các tệp theo package. Những phần phụ thuộc framework nằm ở các đoạn adapter.

### 5.1. Domain chỉ có dữ liệu và chính sách nghiệp vụ

```java
// demo/domain/Order.java
package demo.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Zone destination) {
    public enum Zone { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(destination, "destination");
    }

    public long shippingFeeVnd() {
        if (subtotalVnd >= 500_000L) return 0L;
        return destination == Zone.INNER_CITY ? 25_000L : 40_000L;
    }
}
```

`Order` không chứa annotation JPA, `ResultSet` hay HTTP response. Nó bảo vệ dữ liệu hợp lệ và tính phí theo một chính sách của domain. Để đơn giản, ví dụ dùng số nguyên VNĐ. Hệ thống có nhiều đơn vị tiền hoặc yêu cầu làm tròn phức tạp cần value object `Money` phù hợp; đó là một **quyết định của domain**, không phải dạng số do JSON hoặc driver trả về.

### 5.2. Application sở hữu input model, output model và output port

```java
// demo/application/QuoteShippingCommand.java
package demo.application;

public record QuoteShippingCommand(String orderId) {
    public QuoteShippingCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
    }
}
```

```java
// demo/application/ShippingQuote.java
package demo.application;

public record ShippingQuote(
        String orderId,
        long shippingFeeVnd,
        long totalVnd) {}
```

```java
// demo/application/OrderReader.java
package demo.application;

import demo.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

`QuoteShippingCommand` không chứa `HttpServletRequest`, `@RequestBody`, query map hoặc HTTP headers. `ShippingQuote` không chứa `ResponseEntity` hay định dạng JSON. `OrderReader` trả về **entity do domain sở hữu**, không trả về `OrderJpaEntity` hoặc `ResultSet`.

Việc port trả entity là hợp lý **ở ranh giới persistence → application**, vì application cần hành vi của entity. Ngược lại, việc output model trả cả entity cho giao diện bên ngoài thường làm UI phụ thuộc vào cấu trúc nội bộ, có thể gây lộ dữ liệu hoặc khiến API công khai thay đổi theo refactor domain. Do đó output model nên mô tả **những thông tin use case có chủ đích công bố**.

### 5.3. Use case chỉ phụ thuộc hợp đồng phía trong

```java
// demo/application/QuoteShippingUseCase.java
package demo.application;

import demo.domain.Order;
import java.util.Objects;

public final class QuoteShippingUseCase {
    private final OrderReader orders;

    public QuoteShippingUseCase(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    public ShippingQuote execute(QuoteShippingCommand command) {
        Objects.requireNonNull(command, "command");
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        long feeVnd = order.shippingFeeVnd();
        long totalVnd = Math.addExact(order.subtotalVnd(), feeVnd);
        return new ShippingQuote(order.id(), feeVnd, totalVnd);
    }

    // Lỗi mang ý nghĩa của use case; không gắn trực tiếp với HTTP 404.
    public static final class OrderNotFound extends RuntimeException {
        public OrderNotFound(String id) {
            super("Không tìm thấy đơn hàng: " + id);
        }
    }
}
```

Ở use case:

- Kiểu vào/ra đều thuộc application.
- Quy tắc tính phí thuộc domain, không sao chép sang controller.
- `OrderReader` là output port theo nhu cầu của use case, có thể được hiện thực bằng database hoặc fake.
- Trường hợp “không tìm thấy đơn hàng” được biểu diễn bằng lỗi của application; **chưa quyết định** nó là HTTP 404, lỗi gRPC hay thông báo CLI.

Hàm `Math.addExact` giúp tránh tràn số nguyên khi cộng tiền. Trong hệ thống thực còn phải xác định quyền xem đơn: người dùng không được chỉ đoán một `orderId` rồi đọc đơn của người khác. Use case/port cần lấy danh tính đã xác thực và áp dụng chính sách truy cập phù hợp; ví dụ giữ một tham số để tập trung vào hợp đồng dữ liệu.

### 5.4. Persistence adapter chuyển SQL row thành domain entity

```java
// demo/adapter/jdbc/JdbcOrderReader.java
package demo.adapter.jdbc;

import demo.application.OrderReader;
import demo.domain.Order;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderReader implements OrderReader {
    private final DataSource source;

    public JdbcOrderReader(DataSource source) {
        this.source = source;
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = """
                SELECT id, subtotal_vnd, area_code
                FROM orders
                WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();

                long subtotal = rows.getLong("subtotal_vnd");
                if (rows.wasNull()) {
                    throw new IllegalStateException("subtotal_vnd bị NULL");
                }

                Order.Zone zone = switch (rows.getString("area_code")) {
                    case "CITY" -> Order.Zone.INNER_CITY;
                    case "OUTSIDE" -> Order.Zone.OUTER_CITY;
                    default -> throw new IllegalStateException(
                            "Mã khu vực chưa hỗ trợ");
                };
                return Optional.of(new Order(
                        rows.getString("id"), subtotal, zone));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Không đọc được đơn hàng", ex);
        }
    }
}
```

Adapter **biết** tên bảng, mã `CITY`/`OUTSIDE`, `DataSource` và `ResultSet`. Nó chuyển các chi tiết này sang `Order.Zone` trước khi đưa dữ liệu vào use case. Nếu schema đổi mã khu vực thành `URBAN`/`RURAL`, việc sửa có thể tập trung ở adapter, với điều kiện ngữ nghĩa vùng giao hàng vẫn tương thích.

Lỗi SQL được chuyển thành lỗi không phụ thuộc loại `SQLException` tại bề mặt hợp đồng. Trong dự án thực, nên định nghĩa loại lỗi truy cập dữ liệu do application sở hữu (chẳng hạn `OrderReadUnavailable`) nếu use case cần phân biệt lỗi tạm thời, timeout hoặc thất bại vĩnh viễn. Không nên trả chuỗi raw SQL, host database hay stack trace cho client.

Lưu ý: code dùng Java text block và switch expression, giả định Java 17+. Schema, kết nối, giao dịch, phân quyền và retry cần được triển khai và kiểm thử riêng.

### 5.5. HTTP adapter chuyển transport DTO thành application DTO

```java
// demo/adapter/web/ShippingController.java
package demo.adapter.web;

import demo.application.QuoteShippingCommand;
import demo.application.QuoteShippingUseCase;
import demo.application.ShippingQuote;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
public final class ShippingController {
    private final QuoteShippingUseCase quoteShipping;

    public ShippingController(QuoteShippingUseCase quoteShipping) {
        this.quoteShipping = quoteShipping;
    }

    @GetMapping("/{id}/shipping-quote")
    public QuoteHttpResponse quote(@PathVariable("id") String id) {
        ShippingQuote result = quoteShipping.execute(
                new QuoteShippingCommand(id));
        return new QuoteHttpResponse(
                result.orderId(), result.shippingFeeVnd(), result.totalVnd());
    }

    @ExceptionHandler(QuoteShippingUseCase.OrderNotFound.class)
    public ResponseEntity<String> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body("Không tìm thấy đơn hàng");
    }

    public record QuoteHttpResponse(
            String orderId,
            long feeVnd,
            long totalVnd) {}
}
```

Controller sở hữu kiểu `QuoteHttpResponse`: dùng tên `feeVnd` theo API hiện tại. Use case sở hữu kiểu `ShippingQuote`: dùng tên `shippingFeeVnd` theo hợp đồng ứng dụng. Sự khác biệt tên trường là một **quyết định mapping**, không phải lỗi trùng code.

Nếu một khách hàng dùng gRPC hoặc CLI, adapter mới có thể chuyển `ShippingQuote` thành định dạng khác. Nếu sau này API đổi từ `feeVnd` sang `shippingFeeAmount`, adapter có thể đổi mà không buộc use case đổi theo.

Ví dụ mapping lỗi `OrderNotFound` sang HTTP 404 chỉ minh họa một trường hợp. Với hệ thống thật cần xử lý thống nhất lỗi input, xác thực, phân quyền, lỗi nguồn dữ liệu và định dạng phản hồi an toàn.

### 5.6. Composition root nối các phụ thuộc

```java
// demo/bootstrap/ShippingConfiguration.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShippingUseCase;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ShippingConfiguration {
    @Bean
    public OrderReader orderReader(DataSource source) {
        return new JdbcOrderReader(source);
    }

    @Bean
    public QuoteShippingUseCase quoteShipping(OrderReader orders) {
        return new QuoteShippingUseCase(orders);
    }
}
```

Framework chỉ xuất hiện ở `adapter` và `bootstrap`. Nếu dùng DI thủ công thay cho Spring, composition root vẫn có thể tạo `new QuoteShippingUseCase(new JdbcOrderReader(source))`. **IoC Container không tự bảo đảm ranh giới sạch**: chính việc ứng dụng chỉ phụ thuộc vào `OrderReader` mới bảo vệ Dependency Rule.

### 5.7. Theo dõi một request từ ngoài vào rồi ra

| Bước | Dữ liệu đi qua | Ai quyết định biểu diễn? | Điều không nên bị kéo qua |
| --- | --- | --- | --- |
| 1. HTTP nhận `GET /orders/O-42/shipping-quote` | Path variable chuỗi `O-42` | HTTP adapter | `HttpServletRequest` vào use case |
| 2. Controller gọi use case | `QuoteShippingCommand("O-42")` | Application | HTTP status, header, route metadata |
| 3. Use case gọi port | `OrderReader.findById("O-42")` | Application | SQL, JDBC connection, ORM query |
| 4. JDBC adapter trả dữ liệu | `Order("O-42", 250000, INNER_CITY)` | Domain/application contract | `ResultSet`, tên cột, mã `CITY` |
| 5. Domain tính phí | 25.000 VNĐ | Domain | JSON field, framework |
| 6. Use case trả kết quả | `ShippingQuote("O-42", 25000, 275000)` | Application | `ResponseEntity` |
| 7. Controller trả HTTP | `{"orderId":"O-42","feeVnd":25000,"totalVnd":275000}` | HTTP adapter/API contract | Entity và các trường database không được công bố |

Các giá trị số ở bảng chỉ là tình huống minh họa theo quy tắc đã nêu. Nếu đơn giá trị 500.000 VNĐ trở lên, `shippingFeeVnd` phải bằng 0 bất kể dữ liệu được lấy bằng JDBC hay một adapter khác.

## 6. Chọn đúng nơi mapping: anti-corruption layer ở biên

Mapping có nhiệm vụ **đổi ngôn ngữ kỹ thuật hoặc ngôn ngữ của hệ thống khác thành ngôn ngữ thuộc mô hình của mình**. Ví dụ dịch vụ vận chuyển bên ngoài trả:

```json
{
  "shipment_ref": "S-991",
  "rate_in_minor_units": 25000,
  "region": "urban"
}
```

Use case nội bộ chỉ cần một mức phí và trạng thái tra cứu:

```java
// demo/application/ShippingRate.java
package demo.application;

public record ShippingRate(long feeVnd, boolean available) {
    public ShippingRate {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("Phí không được âm");
        }
    }
}
```

**Adapter/anti-corruption layer** chuyển `rate_in_minor_units` thành `feeVnd` sau khi xác nhận đơn vị tiền là VNĐ và cách biểu diễn của nhà cung cấp. Không nên mặc định mọi `minor_units` đều bằng 1 VNĐ: với một số đồng tiền, minor unit là 1/100 đơn vị chính. Nếu nhà cung cấp đổi schema hoặc mã khu vực, adapter sẽ hấp thụ thay đổi, còn application không phải import SDK type.

Một hợp đồng tốt **không giả vờ hiểu những thông tin chưa được quy đổi**. Nếu application cần xác nhận báo giá có còn hiệu lực trong 15 phút, cần thể hiện ngày hết hạn một cách rõ ràng (chẳng hạn `Instant validUntil`) thay vì silently bỏ trường của provider.

### 6.1. Ai sở hữu port và DTO?

Hợp đồng nên được định nghĩa theo **nhu cầu của bên có chính sách**:

```text
application/PaymentGateway:
    charge(ChargeRequest) -> ChargeResult

adapter/stripe/StripeGateway:
    nhận ChargeRequest
    chuyển sang Stripe SDK request
    gọi Stripe
    chuyển Stripe SDK response sang ChargeResult
```

Nếu `ChargeResult` trả thẳng `Stripe.PaymentIntent`, abstraction đã phụ thuộc vendor. Tên `PaymentGateway` không cứu được thiết kế; use case vẫn phải biết trạng thái, mã lỗi và kiểu object của Stripe. Hãy định nghĩa các trạng thái có ý nghĩa nội bộ (thành công, từ chối, cần xác thực thêm, không rõ kết quả...) và đặt mapping tại adapter, giữ đầy đủ ngữ nghĩa cần thiết để ứng dụng quyết định an toàn.

## 7. Các thuộc tính của hợp đồng dữ liệu phải được kiểm soát

Hợp đồng là nhiều hơn một danh sách trường. Khi review một DTO/port, cần xem các thuộc tính sau:

| Thuộc tính | Câu hỏi phải trả lời | Cách biểu diễn có chủ đích |
| --- | --- | --- |
| **Đơn vị** | Đây là VNĐ, xu, phần trăm hay giây? | Tên `amountVnd`, value object `Money`, tài liệu đơn vị |
| **Thời gian** | UTC hay giờ địa phương? Thời điểm hay ngày nghiệp vụ? | `Instant` cho một thời điểm; `LocalDate` cho ngày kinh doanh |
| **Null/thiếu dữ liệu** | Trường vắng nghĩa là chưa biết, không áp dụng hay giá trị mặc định? | Kiểu tùy chọn hoặc trạng thái riêng, quy ước rõ |
| **Danh tính và quyền** | Ai được truy cập bản ghi? ID có đáng tin nếu lấy từ client không? | Tách principal đã xác thực, kiểm tra ủy quyền tại boundary tin cậy |
| **Tính bất biến** | Đối tượng có bị thay đổi ngoài ý muốn sau khi gửi qua biên không? | Immutable DTO, record hoặc copy an toàn |
| **Lỗi** | Không tìm thấy, không hợp lệ, tạm thời không khả dụng khác nhau thế nào? | Result/error model thuộc phía use case, mapping tại adapter |
| **Phiên bản** | Nếu thêm/đổi trường, các adapter cũ có tiếp tục dùng được không? | Versioning, default có ngữ nghĩa rõ, contract test |
| **Thứ tự/kích thước** | Thứ tự phần tử có ý nghĩa? Có thể có hàng triệu bản ghi? | Pagination/cursor/streaming contract do nhu cầu use case quyết định |

### 7.1. Giữ quy tắc validation ở đúng cấp

**Transport validation:** kiểm tra request body có JSON hợp lệ, chuỗi quá dài, trường bắt buộc, cú pháp ID hoặc giới hạn payload. Những kiểm tra này thường thuộc adapter.

**Application validation:** kiểm tra lệnh có đủ dữ liệu để thực hiện use case, quyền thao tác, điều kiện tiền đề và trạng thái công việc.

**Domain validation:** bảo vệ bất biến như `subtotalVnd >= 0`, giới hạn tín dụng, quy tắc tính phí hoặc một trạng thái chuyển đổi hợp lệ.

Một adapter có thể từ chối dữ liệu sớm để đưa thông báo rõ ràng, nhưng không được là **đường bảo vệ duy nhất** cho một bất biến quan trọng. Batch job, test hoặc adapter khác vẫn phải không tạo được entity sai.

### 7.2. Không chia sẻ object có trạng thái ẩn qua biên

Một ORM entity có thể chứa proxy lazy loading. Nếu controller serialize entity đó:

- Việc truy cập property có thể kích hoạt truy vấn dữ liệu ngoài ý muốn.
- Việc serialize có thể thất bại sau khi transaction/session đóng.
- Quan hệ hai chiều có thể gây vòng lặp hoặc tải quá nhiều dữ liệu.
- Các trường nội bộ như mã nhân viên, ghi chú quản trị hoặc dữ liệu nhạy cảm có thể vô tình xuất hiện trong JSON.
- API của client trở nên phụ thuộc vào tên thuộc tính và quan hệ của persistence model.

Output DTO rõ ràng giúp quyết định **chính xác trường nào được công bố** và chỉ những trường ấy. Tuy nhiên DTO không tự giải quyết quyền truy cập; hệ thống vẫn cần xác thực, phân quyền và kiểm tra dữ liệu được phép xem.

### 7.3. Lỗi cũng là dữ liệu đi qua biên

Không nên để use case trả `ResponseEntity.notFound()` hoặc controller phải đọc mã lỗi PostgreSQL `23505` để quyết định logic nghiệp vụ.

Ví dụ phân tầng:

```text
Persistence:
  SQLException / constraint violation / timeout
       -> adapter diễn giải theo ngữ cảnh
Application:
  OrderNotFound | OrderReadUnavailable | Conflict
       -> use case quyết định xử lý hoặc trả kết quả
HTTP:
  404 | 503 | 409 + response body an toàn
CLI:
  thông báo người dùng + exit code thích hợp
```

Không thể quy mọi lỗi SQL unique constraint thành lỗi nghiệp vụ “đơn đã tồn tại” nếu không xác minh đúng constraint và thao tác; mapping lỗi cần xét ngữ cảnh. Những lỗi **chưa biết kết quả** (chẳng hạn timeout sau khi gửi yêu cầu thanh toán) cần được phân biệt với thất bại chắc chắn để tránh xử lý lặp gây tác động ngoài ý muốn.

## 8. Các phản ví dụ thường làm lộ chi tiết triển khai

### 8.1. Port trả về kiểu của framework/ORM

```java
// Sai ranh giới: application import kiểu của Spring Data và persistence.
interface OrderReader {
    org.springframework.data.domain.Page<OrderJpaEntity> findAll(
            org.springframework.data.domain.Pageable pageable);
}
```

Trong use case thực sự cần phân trang, hãy mô tả nhu cầu bằng một input như `OrderSearch(criteria, limit, cursor)` và output như `OrderSlice(items, nextCursor)` do application sở hữu. Adapter tự chuyển chúng sang cách phân trang của repository. Không nên sao chép toàn bộ API ORM thành một “interface trừu tượng” vì như vậy tầng trong vẫn phải biết ngữ nghĩa framework.

### 8.2. Dùng trực tiếp database entity làm HTTP response

```java
// Chống ví dụ: serializer có thể đi qua toàn bộ quan hệ của JPA entity.
@GetMapping("/orders/{id}")
public OrderJpaEntity get(@PathVariable String id) {
    return repository.findById(id).orElseThrow();
}
```

Ngay cả khi cách này chạy được, nó khóa hợp đồng API vào persistence schema và có nguy cơ lộ dữ liệu. Dùng response DTO được định nghĩa tại HTTP adapter, chỉ chứa những trường đã được chủ đích công bố.

### 8.3. Truyền Map/string mơ hồ để “né phụ thuộc”

```java
// Không có framework, nhưng hợp đồng rất khó kiểm chứng.
Map<String, Object> execute(Map<String, Object> request);
```

Không còn compile-time contract cho các trường `orderId`, `feeVnd` hoặc đơn vị tiền; mọi lỗi trở thành ép kiểu khi chạy. **Không phụ thuộc framework** là cần, nhưng còn phải **đúng ngữ nghĩa và được kiểm soát kiểu**. Những trường thực sự mở rộng động có thể dùng map, nhưng cần schema/validation nhất quán.

### 8.4. Tạo một “DTO toàn hệ thống” chứa mọi trường

`CustomerDto` dùng chung cho API công khai, mô hình domain, lưu trữ và message queue dễ tích tụ những trường không liên quan, dẫn tới mọi tầng phải thay đổi cùng lúc. Hợp đồng ở mỗi biên có mục đích riêng. Việc lặp lại một vài trường như `id`, `name` trong hai record thường rẻ hơn việc bắt mọi bên dùng chung một object có vòng đời thay đổi không giống nhau.

Tuy vậy, **không cần copy mù quáng** giữa hai record có cùng quyền sở hữu và semantics. Hãy tách khi cần giới hạn phụ thuộc hoặc kiểm soát công bố dữ liệu, tránh lạm dụng lớp chuyển đổi không mang giá trị.

## 9. Khi nào cần đổi dữ liệu, khi nào có thể chuyển tham chiếu?

Chọn mapping dựa trên **mức độ độc lập của ranh giới**:

- **Biên HTTP → application:** nên tạo input model thuộc use case; controller sở hữu parsing và chuyển đổi.
- **Biên SQL/ORM → domain:** nên tạo entity/value object hợp lệ từ row/document; tránh truyền proxy/lazy entity vào application.
- **Biên use case → HTTP/gRPC:** nên chuyển response model thành API/view model đúng với công bố của kênh.
- **Giữa hai hàm domain trong cùng bounded context:** có thể dùng cùng value object hoặc entity khi cùng ngữ nghĩa và trách nhiệm; không cần copy chỉ để đủ tầng.
- **Biên giữa các hệ thống độc lập:** phải xem schema, version, quyền sở hữu dữ liệu và tính tương thích; contract riêng giúp tránh rò rỉ mô hình nội bộ.

### 9.1. Chi phí của mapping

Mapping có giá: thêm code, kiểm thử, copy object và có thể phát sinh overhead nếu payload lớn. Với dữ liệu rất lớn, thay vì tải toàn bộ kết quả vào một danh sách rồi copy nhiều lần, có thể dùng **pagination hoặc streaming** với hợp đồng do use case định nghĩa và cơ chế quản lý tài nguyên an toàn ở adapter.

Điều cần tránh là cho use case nhận `ResultSet` mở hoặc một ORM session chỉ vì “không muốn copy”. Điều đó chuyển trách nhiệm quản lý tài nguyên, lỗi và thread safety sang tầng chính sách. Nếu ứng dụng cần streaming thật sự, hãy thiết kế rõ vòng đời, backpressure, hủy xử lý và giới hạn tài nguyên trong hợp đồng phù hợp.

### 9.2. Bounded context và tích hợp phân tán

Nếu “đơn hàng” trong hệ thống bán hàng khác “đơn hàng” trong hệ thống kế toán, không nên chia sẻ nguyên cùng một entity chỉ vì tên trùng. Adapter tích hợp có thể dịch khái niệm sang mô hình của context nhận (*anti-corruption layer*). Điều này càng quan trọng khi các nhóm phát hành phiên bản độc lập.

Đừng biến hợp đồng nội bộ của use case thành hợp đồng sự kiện công khai nếu không có yêu cầu. Message broker, schema registry, event versioning và tính tương thích ngược có mục đích riêng với boundary trong cùng một tiến trình.

## 10. Kiểm thử để ngăn rò rỉ chi tiết triển khai

### 10.1. Unit test use case với fake port

Với ví dụ phí giao hàng, có thể kiểm thử mà không cần Spring hoặc PostgreSQL:

```java
// demo/application/QuoteShippingUseCaseTest.java — JUnit 5
package demo.application;

import demo.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingUseCaseTest {
    @Test
    void quotesShippingUsingOnlyApplicationAndDomainTypes() {
        OrderReader fake = id -> Optional.of(
                new Order("O-42", 250_000L, Order.Zone.INNER_CITY));
        var useCase = new QuoteShippingUseCase(fake);

        ShippingQuote actual =
                useCase.execute(new QuoteShippingCommand("O-42"));

        assertEquals("O-42", actual.orderId());
        assertEquals(25_000L, actual.shippingFeeVnd());
        assertEquals(275_000L, actual.totalVnd());
    }

    @Test
    void reportsMissingOrderWithoutHttpOrSqlException() {
        OrderReader fake = id -> Optional.empty();
        var useCase = new QuoteShippingUseCase(fake);

        assertThrows(QuoteShippingUseCase.OrderNotFound.class,
                () -> useCase.execute(new QuoteShippingCommand("missing")));
    }
}
```

Ngoài các trường hợp trên, cần test đơn chạm ngưỡng 500.000 VNĐ, đơn ngoại thành, đầu vào rỗng và dữ liệu bất hợp lệ. Các test này kiểm tra hành vi use case/domain, không xác nhận JDBC hoặc serialization hoạt động.

### 10.2. Integration test cho mapper và API contract

Ở lớp adapter, cần kiểm tra:

- **JDBC mapping:** mã `CITY`/`OUTSIDE` chuyển thành `Order.Zone` đúng; NULL, giá trị không hợp lệ và lỗi connection được xử lý; câu SQL truy vấn đúng bản ghi.
- **HTTP contract:** `GET /orders/O-42/shipping-quote` trả tên trường `feeVnd` và `totalVnd` đúng; lỗi “không tìm thấy” được ánh xạ HTTP 404; response không có chi tiết JDBC.
- **Composition root:** các bean/đối tượng được nối đúng port; không có dependency chưa được cấu hình hoặc vòng khởi tạo.
- **Provider adapter:** DTO/SDK response mới được chuyển đổi đúng, đặc biệt với đơn vị tiền, trạng thái lạ và lỗi không xác định.

Contract test đặc biệt hữu ích khi client/server hoặc nhà cung cấp/adapter được phát hành độc lập. Test dùng payload đại diện và schema được cam kết; không chỉ assert rằng một mapper gọi đúng phương thức của chính nó.

### 10.3. Kiểm tra kiến trúc bằng quy tắc import

Đặt giới hạn trong build, lint hoặc ArchUnit để phát hiện phụ thuộc sai chiều:

```text
domain       -> không import application, web, jdbc, framework, SDK ngoài
application  -> được import domain; không import web, jdbc, Spring MVC, ORM
adapter      -> được import application/domain và thư viện chuyên dụng
bootstrap    -> được import adapter/application/framework để nối phụ thuộc
```

Ví dụ một quy tắc ArchUnit trong dự án dùng package `demo`:

```java
// Kiểm tra kiến trúc; cần dependency ArchUnit trong cấu hình test.
import com.tngtech.archunit.core.importer.ClassFileImporter;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

var classes = new ClassFileImporter().importPackages("demo");

noClasses().that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..adapter..", "..bootstrap..")
        .check(classes);
```

Quy tắc này chỉ kiểm soát một phần chiều phụ thuộc. Nên bổ sung kiểm tra `domain` không phụ thuộc `application` hoặc framework và rà soát **kiểu xuất hiện trong public signatures** của ports. Một project có thể không import package `adapter` nhưng vẫn phụ thuộc `org.springframework.data.domain.Page` — đó cũng là lỗi ranh giới.

## 11. Checklist review hợp đồng qua biên

Trước khi chấp nhận một interface/DTO ở ranh giới, hãy tự kiểm tra:

1. **Bên nào sở hữu nó?** Use case có cần biết kiểu do controller/ORM/SDK định nghĩa không?
2. **Tên trường có phải từ vựng nghiệp vụ không?** Có trường nào chỉ là tên cột SQL hoặc chi tiết HTTP không?
3. **Đơn vị và ngữ nghĩa đã rõ chưa?** Tiền, thời điểm, số lượng, trạng thái thiếu dữ liệu và cách làm tròn có được định nghĩa?
4. **Những gì không cần thiết đã bị loại chưa?** DTO có chứa password, internal note, proxy, session hoặc trạng thái riêng của vendor?
5. **Lỗi có được phân loại đúng phía không?** Use case có buộc biết HTTP status hoặc mã lỗi driver?
6. **Nếu thay adapter, có sửa mã chính sách không?** Thử giả định đổi từ JDBC sang HTTP API và xem các imports nào phải thay.
7. **Có test phù hợp không?** Unit test dùng fake port, integration test kiểm tra mapping, contract test bảo vệ giao thức công khai.

Đây là checklist cho **một biên cụ thể**, không yêu cầu mọi đối tượng phải qua nhiều lớp chuyển đổi. Tài liệu ranh giới tốt ghi rõ *ngữ nghĩa và quyền sở hữu*, để người viết adapter sau này không phải suy đoán.

## 12. Bài tập áp dụng

### Bài tập A: Phát hiện dữ liệu rò rỉ

Một use case `ApproveRefund` có chữ ký:

```java
ResponseEntity<RefundJpaEntity> execute(
        HttpServletRequest request,
        StripeRefund stripeRefund);
```

**Yêu cầu:** Liệt kê ít nhất ba phụ thuộc sai chiều, rồi đề xuất input model, output model và port thích hợp.

*Gợi ý:* Application có thể nhận `ApproveRefundCommand(refundId, approvedBy)` với thông tin danh tính đã được xác thực; trả `RefundApprovalResult`; cần một `RefundRepository` và `PaymentRefundGateway` do application định nghĩa. HTTP adapter, JPA adapter và Stripe adapter tự mapping sang loại tương ứng. Chính sách hoàn tiền cốt lõi phải đặt trong domain.

### Bài tập B: Thiết kế mapping từ provider

Một nhà cung cấp trả `amount_cents = 2500`, `currency = "USD"`, `status = "pending_review"`. Đội phát triển muốn có `PaymentResult(amountVnd, success)`.

**Yêu cầu:** Chỉ ra những thông tin không thể chuyển đổi an toàn theo định nghĩa hiện tại và đề xuất hợp đồng mới.

*Gợi ý:* Không được đổi 2.500 cents USD thành VNĐ nếu không có quy tắc tỷ giá và thời điểm áp dụng. `pending_review` không đồng nghĩa thành công hay thất bại. Một hợp đồng có `Money(amountMinor, currency)` và trạng thái nhiều giá trị có thể diễn đạt đúng hơn; chính sách quy đổi/định giá phải được định nghĩa riêng nếu cần.

### Bài tập C: Kiểm chứng khả năng thay đổi

Nhóm thay JDBC/PostgreSQL bằng một API đọc đơn ở hệ thống đối tác. API trả `total_before_tax` và `region = "M"` hoặc `"S"`.

**Yêu cầu:** Xác định nơi cần sửa và đặt câu hỏi nghiệp vụ trước khi mapping dữ liệu mới thành `Order`.

*Gợi ý:* Cần thêm/thay `OrderReader` adapter và test ánh xạ. Phải xác minh `total_before_tax` có cùng nghĩa với `subtotalVnd` không, `M`/`S` ứng với khu vực nào và API có bảo đảm độ mới dữ liệu phù hợp không. Nếu ngữ nghĩa khác, **không được ép mapping cho vừa kiểu cũ** mà cần cập nhật hợp đồng và chính sách tương ứng.

## 13. Ghi nhớ

**Ranh giới kiến trúc được bảo vệ bằng cả chiều phụ thuộc mã nguồn lẫn hợp đồng dữ liệu.** Một interface có tên đẹp vẫn sai nếu tham số hoặc kiểu trả về của nó mang HTTP request, ORM entity, SQL row hay SDK response vào phía chính sách.

Use case và domain nên làm việc với **dữ liệu có ngữ nghĩa nghiệp vụ, kiểu rõ ràng và quyền sở hữu ổn định**. Adapter chịu trách nhiệm chuyển đổi transport, persistence và provider models; composition root nối các hiện thực. Unit test, integration test, contract test và kiểm tra import giúp bảo đảm khi giao diện, cơ sở dữ liệu hoặc framework thay đổi, những chính sách không liên quan được giữ nguyên.
