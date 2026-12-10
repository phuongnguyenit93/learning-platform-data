# Quyền sở hữu interface và vị trí đặt port theo chính sách sử dụng

## 1. Vì sao vị trí đặt interface quyết định khả năng thay đổi?

Một ứng dụng bán hàng có use case báo phí giao hàng. Use case phải đọc đơn hàng; bản triển khai hiện tại dùng PostgreSQL. Nhóm phát triển tạo interface `OrderRepository` ngay trong package `infrastructure.jpa` rồi cho use case import nó:

```java
// Chống ví dụ: application import abstraction do infrastructure sở hữu.
import infrastructure.jpa.OrderRepository;

public final class QuoteShipping {
    private final OrderRepository repository;

    public QuoteShipping(OrderRepository repository) {
        this.repository = repository;
    }
}
```

Mặc dù đã có interface và constructor injection, **chiều phụ thuộc mã nguồn vẫn từ application tới infrastructure**. Khi repository đổi sang API khác hoặc package hạ tầng được thay thế, mã use case có thể phải sửa import, kiểu trả về hay cách gọi. Đặt tên `Repository` hoặc thêm interface không tự làm kiến trúc sạch.

Trong **Clean Architecture**, câu hỏi thiết kế quan trọng là:

> **Ai cần một năng lực, ai định nghĩa hợp đồng của năng lực ấy, và ai hiện thực nó?**

Theo **Dependency Rule**, thành phần chứa chính sách phải không bị khóa vào chi tiết giao diện, database, framework hay nhà cung cấp. Một cách đạt điều đó là **để bên sở hữu chính sách sử dụng định nghĩa port/interface theo nhu cầu của mình**, còn adapter ở phía ngoài phụ thuộc vào hợp đồng để hiện thực.

Bài thuộc chương **Input và Output Port**, module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework bằng Dependency Rule; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để dễ thay đổi hệ thống.

**Sau bài học, bạn có thể** phân biệt input port và các loại output port, quyết định interface nên đặt tại domain hay application, giải thích chiều import so với luồng gọi runtime, xây dựng ví dụ Java hoàn chỉnh từ HTTP tới use case và database, kiểm thử bằng fake, và nhận diện những interface có tên đúng nhưng quyền sở hữu sai.

## 2. “Port” là gì?

**Port** là **hợp đồng giao tiếp tại ranh giới kiến trúc**, thể hiện một khả năng hoặc một cách sử dụng mà phía sở hữu chính sách muốn cung cấp hoặc cần được cung cấp. Port thường là interface trong ngôn ngữ hướng đối tượng, nhưng có thể được thể hiện bằng hàm, protocol, abstract type hoặc chữ ký public ổn định.

Điểm cốt lõi không phải cú pháp `interface`. Điểm cốt lõi là **hợp đồng mô tả ý định**, không mang chi tiết triển khai mà phía chính sách không nên biết.

Ví dụ, một use case có thể cần:

```java
// Hợp đồng về năng lực ứng dụng cần.
interface OrderReader {
    Optional<Order> findById(String id);
}
```

Use case muốn “tìm đơn theo mã” — không nhất thiết muốn “chạy SELECT từ bảng orders”, “dùng JpaRepository”, hoặc “gọi GET đến dịch vụ X”.

### 2.1. Port và adapter khác nhau

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Port** | Định nghĩa hợp đồng cần dùng hoặc được cung cấp | `OrderReader.findById` |
| **Adapter** | Chuyển đổi một giao thức/cơ chế cụ thể thành lời gọi port hoặc hiện thực port | `JdbcOrderReader`, `HttpQuoteController` |
| **Use case/interactor** | Thực thi chính sách và trình tự của hành động ứng dụng | `QuoteShippingInteractor` |
| **Domain entity/service** | Bảo vệ bất biến và phép tính nghiệp vụ cốt lõi | `Order.shippingFeeVnd()` |
| **Composition root** | Chọn hiện thực, cấu hình và nối object | Spring `@Configuration` hoặc `main` |

Một port **không bắt buộc có nhiều adapter hiện tại**. Chỉ cần một adapter JDBC hôm nay vẫn có giá trị nếu ranh giới này bảo vệ chính sách khỏi chi tiết lưu trữ. Nhưng cũng không cần tạo interface cho mọi class không hề đi qua biên hoặc không có năng lực cần thay thế.

## 3. Input port, output port và output boundary

### 3.1. Input port: phía ngoài yêu cầu ứng dụng thực hiện mục đích

**Input port** (*inbound/driving port*) mô tả **hành động mà ứng dụng cung cấp cho bên gọi**. Ví dụ:

```java
public interface QuoteShippingInputPort {
    void execute(QuoteShippingRequest request,
                 QuoteShippingOutputPort output);
}
```

- **Bên sở hữu hợp đồng:** tầng **application/use case**.
- **Bên hiện thực:** interactor/use case ở tầng application.
- **Bên gọi:** HTTP controller, CLI handler, message consumer hoặc test — đều là phía ngoài.
- **Chữ ký:** request/response models thuộc application hoặc domain, không nhận `HttpServletRequest`/`ResponseEntity`.

Trong Clean Architecture, interactor có thể **chính là class có phương thức public `execute(...)`** mà không cần tách interface input port nếu không có nhu cầu trừu tượng hóa. Khi chọn interface, cần có lý do như muốn đóng gói API của use case, làm hợp đồng mô-đun rõ ràng hoặc để nhiều driving adapters không phụ thuộc class interactor cụ thể.

### 3.2. Output port cho hạ tầng: ứng dụng cần một năng lực ở ngoài

Một use case có thể cần truy cập dữ liệu, thanh toán, phát sự kiện hoặc gửi thông báo:

```java
public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

- **Bên sở hữu hợp đồng:** thông thường tầng **application**, vì use case cần chức năng ấy.
- **Bên hiện thực:** adapter hạ tầng như JDBC, HTTP gateway, filesystem.
- **Bên gọi lúc chạy:** use case gọi interface; object adapter nhận lời gọi.
- **Chiều import:** adapter import interface application, không phải application import adapter.

Loại này thường được gọi là **outbound/driven port**, **gateway boundary**, **repository port**, hoặc **secondary port** trong các cách trình bày Ports & Adapters. Tên gọi có thể thay đổi; vai trò và chiều phụ thuộc mới là điều quan trọng.

### 3.3. Output boundary cho presenter: ứng dụng công bố kết quả

Trong cách trình bày Clean Architecture với **Interactor – Output Boundary – Presenter**, use case gọi output boundary để thông báo kết quả cho một presenter bên ngoài:

```java
public interface QuoteShippingOutputPort {
    void quoteReady(QuoteShippingResponse response);
    void orderNotFound(String orderId);
}
```

- **Bên sở hữu hợp đồng:** tầng **application/use case**, vì chính use case quyết định những loại kết quả có ý nghĩa.
- **Bên hiện thực:** presenter HTTP, CLI, desktop UI, một adapter output khác.
- **Kiểu dữ liệu:** kiểu thuộc phía use case hoặc phía trong, không chứa HTTP status hay `ResponseEntity`.
- **Chiều gọi lúc chạy:** use case gọi presenter qua interface.
- **Chiều import mã nguồn:** presenter import output boundary; use case không import presenter.

**Lưu ý về thuật ngữ:** Có tài liệu gọi cả repository gateway và presenter boundary là *output port*, có tài liệu tách chúng thành *outbound port* và *output boundary*. Khi thảo luận trong nhóm, hãy chỉ rõ bạn đang nói đến **năng lực phía ngoài mà use case cần gọi** hay **hợp đồng trình bày kết quả của use case**, thay vì dựa vào từ “output” một cách mơ hồ.

### 3.4. Bảng đối chiếu ba loại hợp đồng

| Hợp đồng | Được định nghĩa ở đâu? | Ai sử dụng khi chạy? | Ai hiện thực? | Ví dụ |
| --- | --- | --- | --- | --- |
| Input port | Application | HTTP/CLI adapter gọi use case | Interactor trong application | `QuoteShippingInputPort` |
| Outbound/gateway port | Application, hoặc domain khi chính domain cần năng lực | Use case/domain policy gọi | Persistence/network adapter | `OrderReader`, `PaymentGateway` |
| Output boundary/presenter port | Application | Use case gọi để xuất kết quả | Presenter/output adapter | `QuoteShippingOutputPort` |

**Port không được phân loại chỉ bằng chiều truyền dữ liệu.** Một input port có thể trả một kết quả. Một output port đọc database có thể trả dữ liệu *vào* use case. “Input”/“output” nói về **hướng sử dụng năng lực so với lõi ứng dụng**, không phải `void` hay kiểu trả về.

## 4. Quyền sở hữu interface theo chính sách sử dụng

Quy tắc thiết kế thực dụng là:

> **Đặt abstraction ở tầng thấp nhất đủ ổn định về chính sách mà bên sử dụng cần biết, tránh để tầng chính sách phải import tầng chi tiết.**

Đó không phải mệnh lệnh “mọi interface đều nằm trong một thư mục `interfaces`”. Cần tìm **bên có quyền định nghĩa ngữ nghĩa của hợp đồng**.

### 4.1. Khi use case cần đọc đơn

`OrderReader` được đặt trong `application` vì use case định nghĩa điều nó cần: tìm một đơn để tính phí. Database adapter phụ thuộc nó.

```text
application
  QuoteShippingInteractor ---------> OrderReader (interface)
                                          ^
                                          | implements/import
adapter.jdbc                         JdbcOrderReader
                                          |
                                          v
                                      PostgreSQL
```

**Nếu giữ interface trong `infrastructure`:** use case sẽ phải import infrastructure để biết `OrderReader`, vô hiệu hóa một phần mục tiêu Dependency Rule dù dùng DI.

### 4.2. Khi domain policy cần một khái niệm miền

Đôi khi một domain service thật sự cần hỏi một năng lực nghiệp vụ, chẳng hạn `BusinessCalendar` để xác định ngày thanh toán hợp lệ:

```java
// Domain-level abstraction khi chính sách miền cần năng lực này.
public interface BusinessCalendar {
    boolean isSettlementDay(LocalDate date, MarketId market);
}
```

Khi đó có thể đặt `BusinessCalendar` trong **domain**, nếu nó mô tả một năng lực cốt lõi theo ngôn ngữ miền và domain policy trực tiếp phụ thuộc. Adapter bên ngoài hiện thực bằng dữ liệu lịch hoặc dịch vụ chuyên dụng.

Tuy nhiên, không nên đưa network I/O vào domain một cách mặc định. Nếu có thể để use case đọc lịch qua port application và **truyền snapshot dữ liệu vào domain policy**, cách đó thường dễ kiểm thử và dễ kiểm soát nhất quán hơn.

### 4.3. Khi chỉ adapter cần abstraction kỹ thuật

Không phải interface nào cũng phải nằm trong domain/application. Ví dụ một `JsonSerializer` dùng riêng trong web adapter, hoặc `JdbcConnectionFactory` dùng riêng trong persistence adapter, có thể được định nghĩa tại tầng adapter/hạ tầng bởi **chỉ tầng đó cần nó**.

Không cần ép các chi tiết về JSON, retry HTTP, JDBC connection pool hay logging infrastructure thành khái niệm domain chỉ để “hướng mọi interface vào trong”.

### 4.4. Khi nhiều use case có cùng nhu cầu

Nếu các use case `QuoteShipping` và `ConfirmOrder` đều cần đọc đơn, có thể có một port chung `OrderReader` — **nếu hợp đồng thực sự phù hợp nhu cầu cả hai**. Nhưng đừng tạo `IGenericRepository<T>` có `findAll`, `saveAll`, `criteriaQuery` và hàng chục khả năng chỉ vì mong “tái sử dụng”.

Một port quá lớn bắt application biết các khái niệm ORM hoặc làm fake test phải hiện thực nhiều method không dùng tới. Ưu tiên **interface nhỏ, định hướng mục đích**, và chỉ hợp nhất khi ngữ nghĩa thống nhất, không phải vì cùng lớp lưu trữ.

## 5. Dependency Rule và hai chiều cần phân biệt

```mermaid
flowchart TB
    subgraph Outer["Interface Adapters / Frameworks & Drivers"]
      WEB["HTTP Controller"]
      PRES["HTTP Presenter"]
      JDBC["JDBC Order Reader"]
      BOOT["Composition Root"]
    end
    subgraph UseCase["Application / Use Case"]
      IN["QuoteShippingInputPort"]
      UC["QuoteShippingInteractor"]
      OUT["QuoteShippingOutputPort"]
      READER["OrderReader"]
    end
    subgraph Domain["Domain / Enterprise Rules"]
      ORDER["Order.shippingFeeVnd()"]
    end
    WEB -->|"phụ thuộc"| IN
    UC -.->|"implements"| IN
    UC --> OUT
    UC --> READER
    UC --> ORDER
    PRES -.->|"implements"| OUT
    JDBC -.->|"implements"| READER
    JDBC --> ORDER
    BOOT --> UC
    BOOT --> JDBC
```

Mọi **import ở ranh giới kiến trúc** phải hướng vào chính sách hoặc hợp đồng phía trong. Nhưng **khi chạy**, luồng có thể như sau:

```text
Controller --> InputPort --> Interactor --> OrderReader --> JdbcOrderReader --> DB
                                   |
                                   +--> Domain Order (tính phí)
                                   |
                                   +--> OutputPort --> HttpQuotePresenter
```

Use case có thể gọi adapter JDBC và presenter **qua interface**, nhưng không import class cụ thể của hai adapter. Đây là cách Dependency Inversion Principle giúp thực hiện Dependency Rule.

Ba khái niệm liên quan nhưng khác nhau:

- **Dependency Inversion Principle (DIP):** quy định hướng phụ thuộc module chính sách và chi tiết về abstraction.
- **Dependency Injection (DI):** cách cung cấp object cụ thể cho dependency; ví dụ constructor nhận `OrderReader`.
- **Composition root/IoC container:** nơi tạo và nối object, có thể làm bằng `new` hoặc framework.

**Có DI hoặc có IoC container không đủ chứng minh thiết kế port đúng.** Nếu constructor của use case nhận `JdbcOrderReader` hoặc port trả `ResultSet`, use case vẫn bị khóa vào công nghệ.

## 6. Ví dụ xuyên suốt: báo phí giao hàng bằng hai phía của port

Giả định nghiệp vụ:

1. Đơn có mã, tổng tiền hàng theo VNĐ và khu vực giao hàng.
2. Tổng tiền hàng từ **500.000 VNĐ** được miễn phí giao.
3. Đơn dưới ngưỡng có phí **25.000 VNĐ** nội thành hoặc **40.000 VNĐ** ngoại thành.
4. Chức năng báo phí nhận mã đơn, đọc đơn, tính phí và xuất kết quả; nếu không tìm thấy đơn, báo lỗi có ý nghĩa application.

Các đoạn mã dưới đây là ví dụ Java 17, trình bày thành **từng tệp riêng** theo package. Domain/application không dùng Spring hoặc JDBC; các adapter sẽ làm phần việc đó.

### 6.1. Domain entity bảo vệ dữ liệu và phép tính

```java
// demo/domain/Order.java
package demo.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Zone zone) {
    public enum Zone { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(zone, "zone");
    }

    public long shippingFeeVnd() {
        if (subtotalVnd >= 500_000L) return 0L;
        return zone == Zone.INNER_CITY ? 25_000L : 40_000L;
    }

    public long totalWithShippingVnd() {
        return Math.addExact(subtotalVnd, shippingFeeVnd());
    }
}
```

`Order` không biết HTTP route, `JdbcOrderReader`, `ResponseEntity` hay database schema. Quy tắc phí giao hàng theo giả định đang là **quy tắc cốt lõi của đơn hàng**; trong một hệ thống có phí theo nhà vận chuyển hoặc chiến dịch phức tạp, có thể tách phép tính thành `ShippingFeePolicy` domain service mà không thay đổi nguyên tắc sở hữu port.

### 6.2. Application định nghĩa request và response model

```java
// demo/application/QuoteShippingRequest.java
package demo.application;

public record QuoteShippingRequest(String orderId) {
    public QuoteShippingRequest {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
    }
}
```

```java
// demo/application/QuoteShippingResponse.java
package demo.application;

public record QuoteShippingResponse(
        String orderId,
        long shippingFeeVnd,
        long totalVnd) {}
```

Input model mô tả một **hành động nghiệp vụ** thay vì `@PathVariable`; output model mô tả **kết quả có ý nghĩa với use case** thay vì HTTP JSON. Chỉ các adapter cần chuyển đổi dữ liệu giữa mô hình transport và các kiểu application này.

### 6.3. Input port do application sở hữu

```java
// demo/application/QuoteShippingInputPort.java
package demo.application;

public interface QuoteShippingInputPort {
    void execute(QuoteShippingRequest request,
                 QuoteShippingOutputPort output);
}
```

Đây là **API mà use case cung cấp**. Controller phụ thuộc interface và không cần biết class interactor. `execute` nhận một output boundary **riêng cho từng lời gọi**; điều này còn giúp tránh lỗi chia sẻ presenter có trạng thái giữa nhiều HTTP request.

### 6.4. Hai output port ứng dụng cần

**Port đọc đơn** (*gateway/outbound port*):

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

**Output boundary của presenter**:

```java
// demo/application/QuoteShippingOutputPort.java
package demo.application;

public interface QuoteShippingOutputPort {
    void quoteReady(QuoteShippingResponse response);
    void orderNotFound(String orderId);
}
```

Hai interface cùng ở application nhưng **mục đích khác nhau**. `OrderReader` yêu cầu một khả năng dữ liệu từ bên ngoài. `QuoteShippingOutputPort` cho interactor công bố loại kết quả phù hợp để presenter định dạng. Trong ví dụ này cả hai đều được sử dụng mà không để SQL hay HTTP xâm nhập chữ ký.

### 6.5. Interactor hiện thực input port và gọi các output port

```java
// demo/application/QuoteShippingInteractor.java
package demo.application;

import demo.domain.Order;
import java.util.Objects;
import java.util.Optional;

public final class QuoteShippingInteractor
        implements QuoteShippingInputPort {

    private final OrderReader orders;

    public QuoteShippingInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public void execute(QuoteShippingRequest request,
                        QuoteShippingOutputPort output) {
        Objects.requireNonNull(request, "request");
        Objects.requireNonNull(output, "output");

        Optional<Order> found = orders.findById(request.orderId());
        if (found.isEmpty()) {
            output.orderNotFound(request.orderId());
            return;
        }

        Order order = found.get();
        output.quoteReady(new QuoteShippingResponse(
                order.id(),
                order.shippingFeeVnd(),
                order.totalWithShippingVnd()));
    }
}
```

Interactor không biết HTTP status 404, JDBC `ResultSet` hay presenter class. Nếu không tìm thấy đơn, nó công bố **trạng thái có ý nghĩa với ứng dụng**; HTTP adapter quyết định trả 404, CLI adapter có thể in “Không tìm thấy đơn” và mã thoát tương ứng.

**Thiết kế đồng bộ của ví dụ**: method `execute` gọi output ngay trong một lần thực thi. Nếu use case chạy bất đồng bộ, việc truyền một presenter có trạng thái ngắn hạn cần được thay bằng hợp đồng thích hợp như `CompletionStage<Result>`, message/reply correlation hoặc cơ chế khác, tránh giả định kết quả sẵn ngay sau lời gọi.

### 6.6. JDBC adapter hiện thực port đọc đơn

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
                    throw new IllegalStateException(
                            "Dữ liệu subtotal_vnd bị NULL");
                }
                Order.Zone zone = switch (rows.getString("area_code")) {
                    case "CITY" -> Order.Zone.INNER_CITY;
                    case "OUTSIDE" -> Order.Zone.OUTER_CITY;
                    default -> throw new IllegalStateException(
                            "Mã khu vực không hỗ trợ");
                };
                return Optional.of(new Order(
                        rows.getString("id"), subtotal, zone));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Không thể đọc đơn hàng", ex);
        }
    }
}
```

Adapter biết `DataSource`, câu SQL, tên cột và quy tắc mapping `CITY`/`OUTSIDE`. **Application không biết những thứ đó**. Nếu schema đổi hoặc thay database bằng HTTP API, có thể viết adapter khác hiện thực `OrderReader` mà không sửa use case, miễn ngữ nghĩa hợp đồng được giữ.

Ví dụ dùng `IllegalStateException` để giữ code gọn. Trong ứng dụng thực, nếu use case cần phân biệt mất kết nối, dữ liệu hỏng và không tìm thấy, nên **định nghĩa lỗi hoặc result model thuộc application** rồi để adapter chuyển lỗi kỹ thuật tương ứng. `Optional.empty()` dành cho “không có đơn”, **không dùng thay cho lỗi timeout**.

### 6.7. Presenter HTTP hiện thực output boundary

```java
// demo/adapter/web/HttpQuotePresenter.java
package demo.adapter.web;

import demo.application.QuoteShippingOutputPort;
import demo.application.QuoteShippingResponse;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

public final class HttpQuotePresenter
        implements QuoteShippingOutputPort {

    public record QuoteHttpResponse(
            String orderId, long feeVnd, long totalVnd) {}
    public record ErrorHttpResponse(String errorCode) {}

    private ResponseEntity<?> response;

    @Override
    public void quoteReady(QuoteShippingResponse quote) {
        response = ResponseEntity.ok(new QuoteHttpResponse(
                quote.orderId(),
                quote.shippingFeeVnd(),
                quote.totalVnd()));
    }

    @Override
    public void orderNotFound(String orderId) {
        response = ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("ORDER_NOT_FOUND"));
    }

    public ResponseEntity<?> response() {
        return Objects.requireNonNull(
                response, "Use case chưa công bố kết quả");
    }
}
```

**Chỉ presenter** import `ResponseEntity` và `HttpStatus`; `QuoteShippingOutputPort` không có phụ thuộc Spring. Hai adapter khác nhau có thể có quy ước hiển thị khác nhau mà không cần sửa interactor.

Class presenter này có trạng thái `response` nên **phải tạo mới cho mỗi request** trong thiết kế ví dụ. Không đăng ký nó thành singleton chia sẻ giữa nhiều request đồng thời. Phương án khác là để input port **trả result model** rồi presenter xử lý kết quả theo kiểu stateless; cần chọn hợp đồng phù hợp với công nghệ và yêu cầu bất đồng bộ.

### 6.8. Controller là driving adapter gọi input port

```java
// demo/adapter/web/QuoteShippingController.java
package demo.adapter.web;

import demo.application.QuoteShippingInputPort;
import demo.application.QuoteShippingRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public final class QuoteShippingController {
    private final QuoteShippingInputPort input;

    public QuoteShippingController(QuoteShippingInputPort input) {
        this.input = input;
    }

    @GetMapping("/{id}/shipping-quote")
    public ResponseEntity<?> quote(@PathVariable("id") String id) {
        HttpQuotePresenter presenter = new HttpQuotePresenter();
        input.execute(new QuoteShippingRequest(id), presenter);
        return presenter.response();
    }
}
```

Controller biết web framework và request path. Nó biết `QuoteShippingInputPort` nhưng **không biết `QuoteShippingInteractor`**; input port thuộc application, nên chiều phụ thuộc phù hợp.

Ví dụ chưa hiện thực xác thực, phân quyền truy cập đơn hay mapping lỗi input; các khả năng đó phải được thiết kế khi triển khai thật. Việc người gọi biết `orderId` không đồng nghĩa có quyền xem phí giao hàng của đơn ấy.

### 6.9. Composition root nối các object

```java
// demo/bootstrap/QuoteShippingConfiguration.java
package demo.bootstrap;

import demo.adapter.jdbc.JdbcOrderReader;
import demo.application.OrderReader;
import demo.application.QuoteShippingInputPort;
import demo.application.QuoteShippingInteractor;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuoteShippingConfiguration {
    @Bean
    public OrderReader orderReader(DataSource source) {
        return new JdbcOrderReader(source);
    }

    @Bean
    public QuoteShippingInputPort quoteShipping(
            OrderReader orderReader) {
        return new QuoteShippingInteractor(orderReader);
    }
}
```

Spring cần một `DataSource` đã được cấu hình tại tầng ngoài. Trong Spring, controller có thể được quét bằng `@RestController` và constructor nhận `QuoteShippingInputPort`. Các thành phần domain/application không có annotation framework.

Ở ứng dụng nhỏ, có thể nối thủ công:

```java
OrderReader reader = new JdbcOrderReader(dataSource);
QuoteShippingInputPort useCase =
        new QuoteShippingInteractor(reader);
// Truyền useCase vào controller/CLI handler tại entry point.
```

Đoạn DI thủ công trên minh họa wiring, không phải tệp Java chạy độc lập: `dataSource` được cấp từ cấu hình khởi động. Dù có container hay không, **composition root được phép biết cả port lẫn adapter**, còn application không cần import implementation ngoài.

## 7. Quyền sở hữu kiểu dữ liệu cũng thuộc hợp đồng port

Một interface có thể đặt đúng package nhưng vẫn làm sai Dependency Rule nếu các kiểu trong chữ ký thuộc framework/adapter:

```java
// Chống ví dụ: tên port ở application nhưng nội dung vẫn rò rỉ ORM.
interface OrderReader {
    org.springframework.data.domain.Page<OrderJpaEntity> search(
            org.springframework.data.domain.Pageable pageable);
}
```

Use case muốn phân trang có thể cần:

```java
// Hợp đồng application theo nhu cầu, không áp nguyên API ORM.
public record SearchOrdersQuery(
        String customerId, int limit, String nextCursor) {}

public record OrderSlice(
        java.util.List<OrderSummary> items,
        String nextCursor) {}
```

Port application nhận `SearchOrdersQuery` và trả `OrderSlice`; persistence adapter tự chuyển sang cách truy vấn của nó. Cần định nghĩa thứ tự, độ ổn định cursor, giới hạn dữ liệu và cách ứng xử khi dữ liệu thay đổi — không đủ chỉ thay `Pageable` bằng một class tự đặt tên.

### 7.1. Quy tắc cho request/response model

- **Input model** của use case thể hiện hành động, kiểm tra dữ liệu cần thiết ở cấp application; không nhập `HttpServletRequest`, `ServerRequest`, `@RequestParam` hoặc JSON serializer type.
- **Output model** biểu diễn kết quả use case có chủ đích công bố; không trả cả entity/ORM graph cho API nếu không cần.
- **Port data types** được domain/application sở hữu hoặc đến từ các thư viện chuẩn ít phụ thuộc khi thực sự phù hợp, chẳng hạn `Instant`, `Optional` hoặc immutable collection.
- **Adapter** chuyển đổi qua biên: query SQL thành entity, response SDK thành snapshot domain, output use case thành HTTP/CLI DTO.
- **Lỗi** có ngữ nghĩa application không nên trực tiếp là SQL error code, HTTP status của provider hay exception của ORM.

Một kiểu `Order` thuộc domain có thể đi qua port đọc dữ liệu vì use case cần hành vi của entity. Nhưng việc chuyển nguyên `Order` sang một API công khai lại là **quyết định khác**, cần cân nhắc data minimization, quyền xem và contract versioning.

### 7.2. Vị trí hợp đồng khi có nhiều bounded context

Không phải mọi bộ phận doanh nghiệp nên chia sẻ một `OrderRepository` toàn cục. “Đơn hàng” trong context bán hàng có thể khác trong context giao vận hoặc kế toán. Port nên thuộc **mô-đun đang cần năng lực** và dùng ngôn ngữ của context đó; adapter tích hợp chuyển dữ liệu từ context bên ngoài sang mô hình mà phía sử dụng hiểu.

Khi một hợp đồng phục vụ nhiều module độc lập, cần làm rõ **bên nào sở hữu version và quyền sửa hợp đồng**. Đưa interface vào một thư viện shared chỉ để tất cả cùng import có thể tạo coupling theo phiên bản nếu một nhóm đổi DTO và ép nhiều module phát hành lại.

## 8. Kiểm thử ranh giới: chứng minh có thể thay adapter

### 8.1. Unit test interactor với fake gateway và fake presenter

```java
// demo/application/QuoteShippingInteractorTest.java — JUnit 5
package demo.application;

import demo.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingInteractorTest {
    static final class CapturingOutput
            implements QuoteShippingOutputPort {
        QuoteShippingResponse quote;
        String missingId;

        @Override
        public void quoteReady(QuoteShippingResponse response) {
            quote = response;
        }

        @Override
        public void orderNotFound(String orderId) {
            missingId = orderId;
        }
    }

    @Test
    void calculatesQuoteWithoutJdbcOrHttp() {
        OrderReader fake = id -> Optional.of(
                new Order("O-42", 200_000L,
                        Order.Zone.INNER_CITY));
        QuoteShippingInputPort useCase =
                new QuoteShippingInteractor(fake);
        CapturingOutput presenter = new CapturingOutput();

        useCase.execute(new QuoteShippingRequest("O-42"), presenter);

        assertNotNull(presenter.quote);
        assertEquals("O-42", presenter.quote.orderId());
        assertEquals(25_000L, presenter.quote.shippingFeeVnd());
        assertEquals(225_000L, presenter.quote.totalVnd());
        assertNull(presenter.missingId);
    }

    @Test
    void reportsMissingOrderThroughOutputBoundary() {
        OrderReader fake = id -> Optional.empty();
        QuoteShippingInputPort useCase =
                new QuoteShippingInteractor(fake);
        CapturingOutput presenter = new CapturingOutput();

        useCase.execute(new QuoteShippingRequest("missing"), presenter);

        assertEquals("missing", presenter.missingId);
        assertNull(presenter.quote);
    }

    @Test
    void isFreeShippingAtThreshold() {
        OrderReader fake = id -> Optional.of(
                new Order("O-500", 500_000L,
                        Order.Zone.OUTER_CITY));
        CapturingOutput presenter = new CapturingOutput();

        new QuoteShippingInteractor(fake).execute(
                new QuoteShippingRequest("O-500"), presenter);

        assertEquals(0L, presenter.quote.shippingFeeVnd());
        assertEquals(500_000L, presenter.quote.totalVnd());
    }
}
```

Điều được kiểm chứng:

1. Dùng **fake `OrderReader`** chứ không cần database.
2. Dùng **fake `QuoteShippingOutputPort`** chứ không cần web framework.
3. Test khẳng định **hành vi của use case/domain**, không phụ thuộc tên SQL table hay JSON field.
4. Đổi adapter JDBC sang HTTP API không làm test ứng dụng phải viết lại, nếu hợp đồng nghiệp vụ giữ nguyên.

Nếu use case lưu dữ liệu, cần bổ sung test thứ tự yêu cầu lưu, truyền expected version, không lưu khi domain từ chối. Với boundary bất đồng bộ, cần test timeout, cancellation hoặc completion theo hợp đồng đã chọn.

### 8.2. Integration test và contract test cho adapter

Unit test không chứng minh hai adapter ngoài hoạt động đúng. Cần kiểm tra riêng:

- **JDBC adapter:** schema, mã `CITY`/`OUTSIDE`, giá trị NULL, kết nối thất bại và ánh xạ row → entity.
- **HTTP presenter/controller:** tên trường JSON `feeVnd`/`totalVnd`, mapping not-found → 404, input lỗi và giới hạn dữ liệu công bố.
- **Composition root:** có bean `OrderReader`, input port được nối đúng, controller nhận dependency như dự kiến.
- **Adapter thay thế:** một `HttpOrderReader` mới cần đạt cùng các contract cases `found`, `not found`, lỗi nguồn và các điều kiện dữ liệu.

Contract test có ý nghĩa hơn khi các adapter hoặc hệ thống được phát hành độc lập, nhưng không thay thế việc kiểm tra quy tắc nghiệp vụ bên trong.

### 8.3. Kiểm tra chiều import tự động

Có thể dùng ArchUnit, lint, kiểm tra module hoặc luật của build để ngăn phụ thuộc sai chiều:

```text
domain:
  KHÔNG import application, adapter, bootstrap, Spring/JPA/HTTP SDK

application:
  CÓ THỂ import domain
  KHÔNG import adapter, bootstrap, Spring MVC, JDBC/ORM types

adapter:
  CÓ THỂ import application/domain và thư viện kỹ thuật cần dùng

bootstrap:
  CÓ THỂ import application, adapter, framework để nối các thành phần
```

Ví dụ một quy tắc ArchUnit cho mã trong package `demo`:

```java
import com.tngtech.archunit.core.importer.ClassFileImporter;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

var classes = new ClassFileImporter().importPackages("demo");

noClasses().that().resideInAPackage("..application..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("..adapter..", "..bootstrap..")
        .check(classes);
```

Đây là ví dụ **một quy tắc**, không phải cấu hình kiểm tra toàn bộ kiến trúc. Cần thêm luật domain không phụ thuộc application và rà soát các package/framework types lọt qua chữ ký port. Nếu `application` import `org.springframework.data.domain.Page` mà không import class `adapter`, vẫn có coupling với framework.

## 9. Các lỗi đặt port sai vị trí và cách sửa

### 9.1. Interface trong infrastructure, use case import ngược

```text
Sai:
  application.QuoteShipping --> infrastructure.jpa.IOrderRepository

Sửa:
  application.QuoteShipping --> application.OrderReader
  infrastructure.jpa.JpaOrderReader --> application.OrderReader
```

Đừng chỉ di chuyển tệp interface rồi giữ nguyên tham số kiểu `EntityManager`, `JpaSpecificationExecutor` hay trả `Page<OrderJpaEntity>`. Cần thiết kế lại **ngữ nghĩa hợp đồng theo use case**.

### 9.2. Một interface “chung” được mọi tầng dùng nhưng do framework định nghĩa

```java
// Chống ví dụ: application phụ thuộc contract của Spring Data.
public interface OrderRepository
        extends org.springframework.data.repository.CrudRepository<
                OrderJpaEntity, String> {}
```

Đây có thể là interface hữu ích **trong persistence adapter**, nhưng không nên tự coi nó là port của application. Tách `OrderReader` hoặc `OrderWriter` đúng nhu cầu rồi để adapter dùng repository của Spring Data ở bên trong.

### 9.3. Output port đòi use case trả HTTP response

```java
// Sai: hợp đồng phía ứng dụng lệ thuộc giao thức.
interface QuoteShippingOutputPort {
    ResponseEntity<QuoteHttpResponse> present(QuoteResult result);
}
```

Đặt hợp đồng báo kết quả thuộc application, còn presenter HTTP mới chuyển thành `ResponseEntity`. Khi thêm CLI, interactor không phải mang `org.springframework.http`.

### 9.4. Domain service gọi trực tiếp provider vì “cần dữ liệu”

```java
// Không nên để domain import vendor SDK.
interface PaymentCheck {
    StripePaymentIntent load(String paymentId);
}
```

Ngay cả khi tên interface có ý nghĩa, kiểu `StripePaymentIntent` vẫn rò rỉ vendor. Use case có thể lấy snapshot `PaymentStatus` qua application port; domain policy đánh giá snapshot. Nếu domain thật sự cần port, hợp đồng phải thuộc domain và trả dữ liệu theo ngôn ngữ miền.

### 9.5. Tạo port cho tất cả class theo một mẫu máy móc

`ShippingFeeCalculator` chỉ chứa phép tính thuần, không có hạ tầng cần thay đổi, không nhất thiết phải có `IShippingFeeCalculator`. Tạo interface không sử dụng trong các bài test, không tạo biên thật và không giải quyết phụ thuộc có thể chỉ làm code khó đọc.

**Chọn abstraction theo ranh giới và thay đổi cần cô lập**, không theo tên class, số lượng hiện thực hoặc mệnh lệnh “mỗi class phải có interface”.

### 9.6. Presenter dùng chung mutable state qua nhiều request

Nếu `HttpQuotePresenter` có field `response` và được đăng ký singleton, nhiều request có thể ghi đè kết quả của nhau. Trong ví dụ, controller tạo presenter mỗi lần gọi. Hoặc chọn use case **trả giá trị bất biến** và presenter stateless, phù hợp hơn cho một số ứng dụng. **Lifetime của dependency là vấn đề thực tế**, không chỉ tên input/output port.

## 10. Một số quyết định thực tế về phạm vi hợp đồng

### 10.1. Interface nên ở domain hay application?

Hãy hỏi:

- **Ai thực sự cần gọi năng lực này?** Nếu chỉ use case lấy order, `OrderReader` thuộc application.
- **Nó diễn đạt điều kiện nghiệp vụ cốt lõi hay thao tác của một tình huống sử dụng?** Domain policy có thể sở hữu `BusinessCalendar` khi nó là abstraction miền ổn định.
- **Nó có thể được giải quyết bằng dữ liệu đầu vào thuần không?** Nếu có, để use case lấy snapshot và truyền vào domain thường đơn giản hơn.
- **Chữ ký có phụ thuộc dữ liệu hạ tầng không?** Nếu có, hãy thay bằng value object, domain entity hoặc application DTO.
- **Chiều import có hướng vào chính sách không?** Bên hiện thực nên biết port; phía chính sách không nên biết adapter.

### 10.2. Có thể không có input port interface không?

Có. Nếu module đã tách biên rõ ràng, `QuoteShippingInteractor.execute(QuoteShippingRequest)` có thể là API ổn định. Controller phụ thuộc class application thay vì interface application; **Dependency Rule vẫn đúng** vì import vẫn hướng vào application. Input port interface hữu ích khi muốn công bố hợp đồng rõ hoặc giảm coupling với class implement, nhưng bản thân nó không phải dấu hiệu duy nhất của kiến trúc sạch.

### 10.3. Output boundary qua presenter hay return result?

Hai lựa chọn đều có thể tuân thủ Clean Architecture:

| Cách làm | Hợp đồng | Phù hợp khi | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Presenter output boundary** | `execute(request, output)` rồi `output.quoteReady(result)` | Muốn tách rõ công bố kết quả và trình bày, nhiều adapter output, view model chuyên biệt | Lifetime, trạng thái presenter, xử lý bất đồng bộ |
| **Trả result model** | `QuoteResult execute(request)` | Use case đồng bộ, luồng đơn giản, dễ phối hợp middleware | Controller/presenter vẫn phải mapping result sang HTTP/gRPC; không trả framework type từ use case |

Không nên đồng nhất “có presenter interface” với “luôn tốt hơn”. Hãy chọn một phương án nhất quán theo ngôn ngữ, framework và yêu cầu, nhưng **giữ quyền sở hữu dữ liệu ở phía chính sách**.

### 10.4. Giao tiếp bất đồng bộ, transaction và lỗi

Nếu use case phát sự kiện hoặc gọi cổng thanh toán:

- Port phải phân biệt **thành công**, **thất bại chắc chắn** và **chưa biết kết quả** (ví dụ timeout sau khi provider có thể đã nhận yêu cầu).
- Cần nêu rõ idempotency, retry, timeout và tính nhất quán trong hợp đồng hoặc chính sách use case.
- Không nên expose `KafkaProducer`, `StripeClient` hoặc `SQLException` qua port thuộc application.
- Giao diện message consumer là **input adapter**; một broker publisher có thể là **output adapter** hiện thực port do application định nghĩa.
- Transaction và outbox có thể cần thiết khi ghi dữ liệu và phát sự kiện phải nhất quán; port tự thân không tạo ra bảo đảm giao dịch.

Điều này cho thấy port không chỉ là interface Java. **Ngữ nghĩa về kết quả, lỗi và thời gian cũng là một phần hợp đồng** cần bảo vệ.

## 11. Cách refactor khi interface đang nằm sai chỗ

Xét một dự án nơi `OrderService` phụ thuộc `JpaOrderRepository` và mọi controller truy cập trực tiếp class này. Một quy trình đổi dần:

1. **Chọn use case cần cô lập.** Ví dụ báo phí giao hàng; viết các trường hợp hành vi cần giữ trước khi refactor.
2. **Xác định bên sở hữu chính sách.** Application cần tìm đơn theo mã và tính phí; domain sở hữu chính sách tính phí.
3. **Thiết kế input model và input port theo hành động.** `QuoteShippingRequest` và `QuoteShippingInputPort` nếu interface mang giá trị.
4. **Thiết kế outbound port theo nhu cầu.** `OrderReader.findById`, không sao chép toàn bộ API JPA.
5. **Di chuyển phụ thuộc triển khai ra ngoài.** `JpaOrderReader implements OrderReader`; ánh xạ ORM entity sang domain.
6. **Chọn cơ chế công bố kết quả.** Output boundary presenter hoặc result model; controller mapping sang HTTP.
7. **Cập nhật composition root.** Nối input port → interactor → output gateway adapter; không cho interactor tự `new` hạ tầng.
8. **Viết test và kiểm tra import.** Unit test với fake, integration test adapter, kiểm tra Dependency Rule.
9. **Đổi adapter thử nghiệm.** Một fake in-memory hoặc HTTP adapter mới phải dùng cùng port; xem có phải sửa công thức domain/use case không.

Đừng vừa refactor port vừa thay toàn bộ persistence schema nếu không cần. Thay đổi từng ranh giới với test hành vi sẽ giúp xác định lỗi đến từ mapping hay chính sách.

## 12. Bài tập tự đánh giá

### Bài tập A — Xác định người sở hữu interface

Cho bốn interface:

1. `OrderReader` để use case đọc đơn từ bất kỳ nguồn nào.
2. `PaymentGateway` để use case yêu cầu thu tiền.
3. `JsonSerializer` chỉ được web adapter dùng khi dựng HTTP response.
4. `BusinessCalendar` được domain service dùng để quyết định ngày thanh toán.

**Yêu cầu:** Xác định tầng có lý do sở hữu từng interface và bên có thể hiện thực nó.

*Gợi ý:* (1) và (2) thường thuộc application; (3) thuộc adapter; (4) có thể thuộc domain nếu chính sách domain trực tiếp cần abstraction, hoặc chuyển dữ liệu lịch thành snapshot qua application để domain thuần.

### Bài tập B — Phát hiện DIP giả

Một `PlaceOrderUseCase` nhận `JpaOrderRepository` qua constructor và gọi `saveAndFlush`. Lập trình viên nói: “Đã dùng constructor injection, vậy chúng tôi tuân thủ Clean Architecture”.

**Yêu cầu:** Giải thích điểm sai, định nghĩa một `OrderWriter` đơn giản theo nhu cầu use case, và vẽ hướng import sau khi sửa.

*Gợi ý:* DI không tự thực hiện DIP. Port phải thuộc phía chính sách, chữ ký không mang `JpaEntity`/`EntityManager`; adapter dùng JPA ở bên ngoài để hiện thực.

### Bài tập C — Thiết kế output boundary

Use case `ApproveRefund` có hai kết quả: phê duyệt thành công và từ chối vì khoản hoàn vượt hạn mức nghiệp vụ.

**Yêu cầu:** Viết một `ApproveRefundOutputPort` thuộc application và hai presenter: REST (HTTP 200 hoặc 422/409 theo hợp đồng API) và CLI (thông báo/exit code). Đảm bảo use case không import `ResponseEntity`.

*Gợi ý:* Port có thể có `approved(RefundApprovalResult)` và `rejected(RefundRejection)`. Việc HTTP status nào phù hợp cần được định nghĩa theo semantics API, không được domain hard-code.

### Bài tập D — Chọn interface nào không cần thiết

Một `TaxCalculator` là hàm thuần được gọi duy nhất bởi `Invoice`, không phụ thuộc database, clock hay network. Trong khi `ExchangeRateReader` phải lấy tỷ giá từ dịch vụ ngoài.

**Yêu cầu:** Giải thích vì sao có thể không cần `ITaxCalculator` nhưng nên có port cho dữ liệu tỷ giá; xác định liệu domain nên nhận snapshot tỷ giá hay giữ port miền.

*Gợi ý:* Hãy dựa vào ranh giới và nhu cầu thay thế/kiểm thử thật, không dựa vào tên “service”.

### Bài tập E — Kiểm tra hướng phụ thuộc và dữ liệu

Một `SearchOrdersInputPort` nhận `Pageable` và trả `Page<OrderJpaEntity>`; presenter chuyển thẳng entity sang JSON.

**Yêu cầu:** Vẽ lại input/output models và mapping; phân tích dữ liệu nào có nguy cơ lộ ra API và những test nào cần thêm.

*Gợi ý:* Đặt `OrderSearchCriteria`, `OrderSlice` và `OrderSummary` ở application theo nhu cầu; adapter đổi `Pageable`/ORM models sang các kiểu đó; HTTP presenter chỉ công bố trường cần thiết.

## 13. Ghi nhớ

**Interface nên do bên có chính sách sử dụng sở hữu**, không mặc định nằm ở nơi có class triển khai. Trong Clean Architecture, **input port** mô tả hành động application cung cấp, **outbound/gateway port** mô tả năng lực application/domain cần từ bên ngoài, và **output boundary** mô tả kết quả use case cần presenter thể hiện.

**Đặt interface đúng tầng và giữ chữ ký không phụ thuộc framework** giúp Dependency Rule được bảo toàn ở mức mã nguồn. Adapter phụ thuộc port để mapping và triển khai; composition root nối các object; unit test dùng fake port để kiểm tra chính sách không cần database hoặc web server. Khi thay giao diện, cơ sở dữ liệu hoặc nhà cung cấp, các phần chính sách không liên quan có thể giữ nguyên, với điều kiện ngữ nghĩa và hợp đồng port vẫn được đáp ứng.
