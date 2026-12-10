# Kiểm thử ánh xạ trình bày và thay đổi giao diện mà không sửa use case

## 1. Vì sao cần tách phần trình bày khỏi use case?

Một ứng dụng bán hàng có chức năng xem chi tiết đơn hàng. Ban đầu, giao diện web chỉ cần hiển thị mã đơn, trạng thái, tổng tiền và thời điểm tạo. Use case có thể trả kết quả như sau:

```java
// Chống ví dụ: use case trả thẳng chuỗi đã định dạng cho giao diện.
public String getOrderDetails(String id) {
    Order order = repository.findById(id).orElseThrow();
    return "Đơn " + order.id()
            + " - " + order.totalVnd() + " ₫"
            + " - " + order.status();
}
```

Khi ứng dụng cần thêm một giao diện khác, vấn đề xuất hiện:

- Web muốn nhãn trạng thái tiếng Việt, định dạng tiền và ngày theo múi giờ người dùng.
- API mobile muốn trạng thái dạng mã ổn định, số tiền dạng số và thời điểm ISO-8601.
- CLI muốn một dòng văn bản ngắn.
- Một màn hình quản trị muốn thêm nút “Hủy đơn” nếu trạng thái cho phép.

Nếu use case tự ghép chuỗi hoặc quyết định tên trường JSON, **chính sách ứng dụng bị buộc vào một cách trình bày cụ thể**. Đổi ngôn ngữ giao diện, định dạng ngày giờ hoặc cấu trúc API có thể buộc sửa use case dù quy tắc nghiệp vụ không thay đổi.

Clean Architecture giải quyết vấn đề bằng cách tách **response model của use case** khỏi **view model của presenter**. Use case trả dữ liệu có ngữ nghĩa ứng dụng; presenter chuyển dữ liệu đó thành hình thức phù hợp với một giao diện. Presenter có thể được kiểm thử độc lập bằng các response cố định.

Bài thuộc chương **Presenter** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

**Sau bài học, bạn có thể:**

1. Phân biệt response model của application với view model/DTO của giao diện.
2. Giải thích presenter là output adapter và nơi đặt hợp đồng output boundary.
3. Kiểm thử ánh xạ trạng thái, tiền, thời gian, nhãn và khả năng thao tác mà không cần khởi động web server.
4. Thêm một presenter cho giao diện mới mà không thay đổi use case.
5. Tránh lỗi về dữ liệu nhạy cảm, locale/time zone, vòng đời presenter và tương thích API.

## 2. Presenter làm gì trong Clean Architecture?

**Presenter** là một **output adapter** chuyển kết quả của use case thành dữ liệu phù hợp với một cách trình bày. Nó có thể tạo:

- View model cho trang web hoặc ứng dụng desktop.
- Response DTO cho REST API.
- Dòng văn bản hoặc bảng cho CLI.
- Cấu trúc dữ liệu để xuất PDF, email hoặc thông báo.

Presenter quyết định **cách biểu diễn**: nhãn, định dạng số, ngày giờ, nhóm trường, trạng thái hiển thị và nội dung thông báo. Nó không quyết định thay domain xem một giao dịch có được phép hay không.

### 2.1. Phân biệt ba mô hình dữ liệu

| Mô hình | Bên sở hữu | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- | --- |
| **Domain model** | Domain | Đối tượng và quy tắc nghiệp vụ nào đúng? | `Order`, `Money`, `OrderStatus` |
| **Use-case response model** | Application | Hành động ứng dụng vừa hoàn tất với kết quả gì? | `OrderDetailsResponse` |
| **Presentation/view model** | Presenter/output adapter | Giao diện cụ thể cần nhận dữ liệu theo hình thức nào? | `OrderDetailsViewModel`, `OrderDetailsApiResponse` |

Response model có thể chứa `Instant`, enum trạng thái và số tiền nguyên theo đơn vị rõ ràng. View model có thể chứa `"Đã xác nhận"`, `"1.234.567 ₫"` hoặc chuỗi thời gian theo múi giờ Việt Nam. **Không nên đưa các chuỗi dành riêng cho một giao diện trở ngược vào use case.**

### 2.2. Luồng dữ liệu và hướng phụ thuộc

```mermaid
flowchart TB
    subgraph Outer["Interface Adapters / Frameworks & Drivers"]
      WEB["Web Controller"]
      PRES["Web Presenter"]
      API["API Presenter"]
      JSON["JSON / HTML / CLI response"]
      ROOT["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
      INPUT["GetOrderDetailsInputPort"]
      UC["GetOrderDetailsInteractor"]
      RESPONSE["OrderDetailsResponse"]
      READER["OrderReader (output port)"]
    end
    subgraph Domain["Domain"]
      ORDER["Order / OrderStatus"]
    end
    WEB --> INPUT
    UC -.->|"implements"| INPUT
    UC --> READER
    UC --> ORDER
    UC --> RESPONSE
    READER -.->|"implemented by"| DB["Persistence Adapter"]
    WEB --> PRES
    PRES --> RESPONSE
    API --> RESPONSE
    PRES --> JSON
    API --> JSON
    ROOT --> UC
    ROOT --> DB
```

Sơ đồ minh họa một biến thể trong đó **input port trả response model**, controller gọi presenter để tạo view model. Một biến thể khác là interactor gọi một **output boundary** do application định nghĩa và presenter hiện thực. Cả hai đều có thể tuân thủ Dependency Rule nếu kiểu dữ liệu hướng vào trong và không mang framework vào use case.

## 3. Response model không phải view model

Giả sử use case đọc một đơn hàng. Dữ liệu cần thiết cho ứng dụng có thể là:

```java
// example/application/OrderDetailsResponse.java
package example.application;

import example.domain.Order;
import java.time.Instant;
import java.util.Objects;

public record OrderDetailsResponse(
        String orderId,
        Order.Status status,
        long totalVnd,
        Instant createdAt,
        boolean cancellationAllowed) {

    public OrderDetailsResponse {
        if (orderId == null || orderId.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("Kết quả đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(createdAt, "createdAt");
    }
}
```

Response model thể hiện:

- Mã đơn là một giá trị ổn định.
- Trạng thái là enum domain, không phải nhãn dịch theo ngôn ngữ.
- Tiền là số nguyên VNĐ, không phải chuỗi đã thêm dấu phân cách.
- Thời gian là `Instant`, không bị gắn cứng vào múi giờ hiển thị.
- `cancellationAllowed` là kết quả của chính sách ứng dụng/domain đã được xác định, không phải quyết định của presenter dựa trên chuỗi trạng thái.

Presenter web có thể biến response đó thành:

```java
// example/adapter/web/OrderDetailsViewModel.java
package example.adapter.web;

public record OrderDetailsViewModel(
        String heading,
        String orderNumber,
        String statusText,
        String totalText,
        String createdAtText,
        boolean cancelButtonVisible) {}
```

Đây là một **view model** cho một cách trình bày cụ thể. Nếu website đổi từ nút “Hủy đơn” sang menu hành động, hoặc đổi nhãn trạng thái, presenter/view model có thể thay đổi mà không buộc use case đổi theo.

### 3.1. Ai quyết định khả năng thao tác?

Presenter có thể **hiển thị hoặc ẩn** nút dựa trên `cancellationAllowed`. Nhưng nó không phải nơi bảo vệ quyền hủy đơn. Khi người dùng bấm nút, use case hủy đơn vẫn phải xác minh quyền và trạng thái hiện tại.

Một nút bị ẩn không phải cơ chế authorization. Client có thể tự gửi HTTP request, dùng CLI hoặc gọi một input adapter khác. **Chính sách có thể/không thể hủy phải được bảo vệ ở domain/use case; presenter chỉ biểu diễn kết quả chính sách cho người dùng.**

## 4. Hai cách tổ chức output boundary

Trong các mô hình Clean Architecture, có hai cách phổ biến để nối interactor với presenter.

### 4.1. Cách A: use case trả response model, adapter gọi presenter

```java
OrderDetailsResponse response =
        getOrderDetails.execute(new OrderDetailsQuery(orderId));
OrderDetailsViewModel view = presenter.present(response);
```

Đặc điểm:

- Input port có kiểu trả về là **response model của application**.
- Presenter là adapter được controller hoặc một thành phần ngoài gọi.
- Presenter có thể là hàm/class stateless, trả view model bất biến.
- Dễ kiểm thử và dễ hiểu cho use case đồng bộ.
- Controller biết cả input port và presenter, nhưng **use case không biết presenter**.

Đây là cách dùng trong ví dụ xuyên suốt của bài.

### 4.2. Cách B: interactor gọi output boundary

Một số cách trình bày Clean Architecture đặt **output boundary** trong application:

```java
// example/application/OrderDetailsOutputBoundary.java
package example.application;

public interface OrderDetailsOutputBoundary {
    void present(OrderDetailsResponse response);
}
```

Interactor nhận hoặc được cung cấp output boundary rồi gọi `present(response)`. Presenter ở adapter hiện thực interface đó và tạo view model.

Đặc điểm:

- Use case không trả view model; nó gọi hợp đồng output do application sở hữu.
- Presenter là implementation của output boundary.
- Có thể phù hợp khi muốn interactor điều khiển rõ bước xuất kết quả.
- Nếu presenter lưu view model trong field, **instance phải có vòng đời theo request** hoặc dùng cơ chế trả kết quả phù hợp; không chia sẻ mutable presenter singleton giữa các request.

Không có một biến thể bắt buộc cho mọi dự án. **Điểm không thay đổi:** response model thuộc phía chính sách; presenter thuộc phía ngoài; application không import kiểu HTML, JSON, Spring MVC hay UI framework.

## 5. Ví dụ xuyên suốt: xem chi tiết đơn hàng

Ta dùng các giả định nghiệp vụ:

1. Đơn hàng có mã, trạng thái, tổng tiền VNĐ và thời điểm tạo.
2. Đơn ở trạng thái `DRAFT` có thể được yêu cầu hủy; các trạng thái khác không được hủy trong ví dụ.
3. Use case đọc đơn và trả response model trung lập với giao diện.
4. Web presenter hiển thị nhãn tiếng Việt, tiền VNĐ và thời gian theo múi giờ `Asia/Ho_Chi_Minh`.
5. API presenter trả mã trạng thái ổn định, số tiền dạng số và thời gian ISO-8601.

Đây là **ví dụ Java 17**. Mỗi khối code là một tệp logic theo package; domain/application không cần biết Spring, JSON serializer hay template engine.

### 5.1. Domain entity cung cấp dữ liệu và quy tắc

```java
// example/domain/Order.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record Order(
        String id, Status status, long totalVnd, Instant createdAt) {

    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    public Order {
        if (id == null || id.isBlank() || totalVnd < 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(createdAt, "createdAt");
    }

    public boolean canCancel() {
        return status == Status.DRAFT;
    }
}
```

`Order.canCancel()` là quy tắc theo trạng thái trong phạm vi ví dụ. Với sản phẩm thật, khả năng hủy có thể phụ thuộc thanh toán, vận chuyển, quyền người dùng hoặc thời hạn; khi đó entity/domain policy/use case cần bảo vệ điều kiện đầy đủ. Presenter chỉ nhận **kết quả đã được xác định**.

### 5.2. Application query và output port đọc dữ liệu

```java
// example/application/OrderDetailsQuery.java
package example.application;

public record OrderDetailsQuery(String orderId) {
    public OrderDetailsQuery {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
        orderId = orderId.strip();
    }
}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

`OrderReader` là output/gateway port do application sở hữu vì use case cần đọc đơn. Adapter JDBC hoặc HTTP hiện thực nó. `Optional.empty()` nghĩa là không có đơn; lỗi timeout hoặc lỗi đọc dữ liệu phải được xử lý riêng, không giả vờ như “không tìm thấy”.

### 5.3. Input port và interactor trả response model

```java
// example/application/GetOrderDetailsInputPort.java
package example.application;

@FunctionalInterface
public interface GetOrderDetailsInputPort {
    OrderDetailsResponse execute(OrderDetailsQuery query);
}
```

```java
// example/application/GetOrderDetails.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class GetOrderDetails implements GetOrderDetailsInputPort {
    private final OrderReader orders;

    public GetOrderDetails(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public OrderDetailsResponse execute(OrderDetailsQuery query) {
        Objects.requireNonNull(query, "query");
        Order order = orders.findById(query.orderId())
                .orElseThrow(() -> new OrderNotFound(query.orderId()));

        return new OrderDetailsResponse(
                order.id(),
                order.status(),
                order.totalVnd(),
                order.createdAt(),
                order.canCancel());
    }

    public static final class OrderNotFound extends RuntimeException {
        public OrderNotFound(String id) {
            super("Không tìm thấy đơn hàng: " + id);
        }
    }
}
```

Interactor không gọi `NumberFormat`, không biết nhãn “Đã xác nhận”, không chuyển thời gian sang giờ Việt Nam và không tạo JSON. Nó trả dữ liệu mà application có ý nghĩa: **đơn nào, trạng thái nghiệp vụ nào, số tiền bao nhiêu, thời điểm nào và có được phép yêu cầu hủy theo chính sách hay không**.

### 5.4. Web presenter ánh xạ sang view model tiếng Việt

```java
// example/adapter/web/OrderDetailsViewModel.java
package example.adapter.web;

public record OrderDetailsViewModel(
        String heading,
        String orderNumber,
        String statusText,
        String totalText,
        String createdAtText,
        boolean cancelButtonVisible) {}
```

```java
// example/adapter/web/WebOrderDetailsPresenter.java
package example.adapter.web;

import example.application.OrderDetailsResponse;
import example.domain.Order;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

public final class WebOrderDetailsPresenter {
    private final Locale locale;
    private final ZoneId zoneId;

    public WebOrderDetailsPresenter(Locale locale, ZoneId zoneId) {
        this.locale = Objects.requireNonNull(locale, "locale");
        this.zoneId = Objects.requireNonNull(zoneId, "zoneId");
    }

    public OrderDetailsViewModel present(OrderDetailsResponse response) {
        Objects.requireNonNull(response, "response");

        String statusText = switch (response.status()) {
            case DRAFT -> "Chờ xác nhận";
            case CONFIRMED -> "Đã xác nhận";
            case CANCELLED -> "Đã hủy";
        };

        // Tạo formatter cục bộ: DecimalFormat không thread-safe.
        DecimalFormat money = new DecimalFormat(
                "#,##0", DecimalFormatSymbols.getInstance(locale));
        String totalText = money.format(response.totalVnd()) + " ₫";

        DateTimeFormatter dateTime = DateTimeFormatter
                .ofPattern("dd/MM/yyyy HH:mm", locale)
                .withZone(zoneId);
        String createdAtText = dateTime.format(response.createdAt());

        return new OrderDetailsViewModel(
                "Chi tiết đơn hàng",
                "Mã đơn: " + response.orderId(),
                statusText,
                totalText,
                createdAtText,
                response.cancellationAllowed());
    }
}
```

Presenter:

- Chuyển enum thành nhãn tiếng Việt.
- Định dạng số tiền theo locale, thêm đơn vị VNĐ.
- Chuyển `Instant` sang ngày giờ hiển thị ở múi giờ được cấu hình.
- Đổi cờ chính sách `cancellationAllowed` thành `cancelButtonVisible` của giao diện.
- Không gọi database, không kiểm tra quyền hủy lại và không sửa entity.

`DecimalFormat` không thread-safe, vì vậy ví dụ tạo một formatter cục bộ cho mỗi lần gọi. `DateTimeFormatter` là immutable và thread-safe, nên có thể tái sử dụng nếu được cấu hình an toàn. Nếu presenter được dùng bởi nhiều request đồng thời, **không lưu một `DecimalFormat` mutable dùng chung trong field singleton**.

### 5.5. API presenter có cách biểu diễn khác

Một API mobile có thể cần mã trạng thái và dữ liệu có cấu trúc thay vì nhãn đã dịch:

```java
// example/adapter/api/OrderDetailsApiResponse.java
package example.adapter.api;

public record OrderDetailsApiResponse(
        String orderId,
        String status,
        long totalVnd,
        String currency,
        String createdAt,
        boolean cancellationAllowed) {}
```

```java
// example/adapter/api/ApiOrderDetailsPresenter.java
package example.adapter.api;

import example.application.OrderDetailsResponse;
import java.util.Objects;

public final class ApiOrderDetailsPresenter {
    public OrderDetailsApiResponse present(OrderDetailsResponse response) {
        Objects.requireNonNull(response, "response");
        return new OrderDetailsApiResponse(
                response.orderId(),
                response.status().name(),
                response.totalVnd(),
                "VND",
                response.createdAt().toString(),
                response.cancellationAllowed());
    }
}
```

Hai presenter dùng cùng `OrderDetailsResponse` nhưng tạo hai hợp đồng khác nhau:

| Thành phần | Web presenter | API presenter |
| --- | --- | --- |
| Trạng thái | `"Đã xác nhận"` | `"CONFIRMED"` |
| Tiền | `"1.234.567 ₫"` | `1234567` và `"VND"` |
| Thời gian | `"10/12/2026 09:00"` | `"2026-12-10T02:00:00Z"` |
| Hành động | `cancelButtonVisible` | `cancellationAllowed` |
| Ngôn ngữ | Theo locale web | Mã ổn định cho client tự dịch |

Khi website đổi nhãn hoặc format, chỉ web presenter cần đổi. Khi API v2 đổi cấu trúc JSON, API presenter/response DTO có thể thay đổi theo version. **Không phải sửa `GetOrderDetails` nếu ngữ nghĩa kết quả use case vẫn như cũ.**

Lưu ý: `totalVnd` được giữ là số nguyên VNĐ trong ví dụ. Nếu hỗ trợ nhiều tiền tệ hoặc đơn vị nhỏ nhất khác nhau, cần chuyển sang domain Value Object `Money` và response model mang cả số tiền lẫn tiền tệ; không chỉ đổi nhãn currency ở presenter.

### 5.6. Controller gọi use case rồi presenter

```java
// example/adapter/web/OrderDetailsController.java
package example.adapter.web;

import example.application.GetOrderDetailsInputPort;
import example.application.OrderDetailsQuery;
import example.application.OrderDetailsResponse;
import java.util.Objects;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
public final class OrderDetailsController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final WebOrderDetailsPresenter presenter;

    public OrderDetailsController(
            GetOrderDetailsInputPort getOrderDetails,
            WebOrderDetailsPresenter presenter) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.presenter = Objects.requireNonNull(presenter);
    }

    @GetMapping("/{id}")
    public OrderDetailsViewModel details(@PathVariable("id") String id) {
        OrderDetailsResponse response =
                getOrderDetails.execute(new OrderDetailsQuery(id));
        return presenter.present(response);
    }
}
```

Controller là HTTP input adapter, nên được phép biết `@GetMapping` và `@PathVariable`. Nó nhận input port và presenter qua constructor, chuyển path thành query, rồi yêu cầu presenter tạo view model. **Use case không biết controller hoặc presenter cụ thể.**

Nếu thêm một API controller khác, nó có thể gọi cùng input port và dùng `ApiOrderDetailsPresenter`. Không cần viết lại chính sách đọc đơn.

### 5.7. Map lỗi ở HTTP adapter

```java
// example/adapter/web/OrderDetailsHttpErrors.java
package example.adapter.web;

import example.application.GetOrderDetails;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class OrderDetailsHttpErrors {
    public record ErrorResponse(String code) {}

    @ExceptionHandler(GetOrderDetails.OrderNotFound.class)
    public ResponseEntity<ErrorResponse> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorResponse("ORDER_NOT_FOUND"));
    }
}
```

Presenter ở đây xử lý **kết quả thành công**. Exception handler là một phần output adapter của HTTP, chuyển lỗi ứng dụng sang HTTP 404. Use case không ném `ResponseStatusException` và không biết status code. Một sản phẩm thật cần xử lý thêm lỗi input, authorization, timeout và lỗi hạ tầng bằng contract an toàn, không trả stack trace hoặc câu SQL cho client.

### 5.8. Composition root nối các implementation

```java
// example/bootstrap/OrderDetailsConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderReader;
import example.adapter.web.WebOrderDetailsPresenter;
import example.application.GetOrderDetails;
import example.application.GetOrderDetailsInputPort;
import example.application.OrderReader;
import java.time.ZoneId;
import java.util.Locale;
import javax.sql.DataSource;
import org.springframework.context.annotation.*;

@Configuration
public class OrderDetailsConfiguration {
    @Bean
    public OrderReader orderReader(DataSource source) {
        return new JdbcOrderReader(source);
    }

    @Bean
    public GetOrderDetailsInputPort getOrderDetails(OrderReader orders) {
        return new GetOrderDetails(orders);
    }

    @Bean
    public WebOrderDetailsPresenter webOrderDetailsPresenter() {
        return new WebOrderDetailsPresenter(
                Locale.forLanguageTag("vi-VN"),
                ZoneId.of("Asia/Ho_Chi_Minh"));
    }
}
```

Composition root được phép biết adapter JDBC, use case và presenter web để lắp ghép. Controller được Spring tạo và nhận các dependency qua constructor. Có thể thay `JdbcOrderReader` bằng adapter khác nếu adapter đó đáp ứng `OrderReader`; **không cần đưa logic định dạng giao diện vào composition root**.

## 6. Kiểm thử presenter: xác nhận mapping bằng input cố định

Presenter thường là một class thuần, nên test mapping không cần database, HTTP server hoặc Spring context. Ta tạo response model cố định rồi assert view model.

### 6.1. Unit test web presenter

```java
// example/adapter/web/WebOrderDetailsPresenterTest.java — JUnit 5
package example.adapter.web;

import example.application.OrderDetailsResponse;
import example.domain.Order;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WebOrderDetailsPresenterTest {
    private final WebOrderDetailsPresenter presenter =
            new WebOrderDetailsPresenter(
                    Locale.forLanguageTag("vi-VN"),
                    ZoneId.of("Asia/Ho_Chi_Minh"));

    @Test
    void mapsStatusMoneyAndInstantToVietnameseView() {
        var response = new OrderDetailsResponse(
                "O-42",
                Order.Status.CONFIRMED,
                1_234_567L,
                Instant.parse("2026-12-10T02:00:00Z"),
                false);

        OrderDetailsViewModel view = presenter.present(response);

        assertEquals("Chi tiết đơn hàng", view.heading());
        assertEquals("Mã đơn: O-42", view.orderNumber());
        assertEquals("Đã xác nhận", view.statusText());
        assertEquals("10/12/2026 09:00", view.createdAtText());
        assertFalse(view.cancelButtonVisible());
        assertTrue(view.totalText().endsWith(" ₫"));
        assertEquals("1234567",
                view.totalText().replaceAll("\\D", ""));
    }

    @Test
    void showsCancelActionOnlyWhenUseCaseAllowsIt() {
        var draft = new OrderDetailsResponse(
                "O-43",
                Order.Status.DRAFT,
                200_000L,
                Instant.parse("2026-12-10T02:00:00Z"),
                true);
        var confirmed = new OrderDetailsResponse(
                "O-44",
                Order.Status.CONFIRMED,
                200_000L,
                Instant.parse("2026-12-10T02:00:00Z"),
                false);

        assertTrue(presenter.present(draft).cancelButtonVisible());
        assertFalse(presenter.present(confirmed).cancelButtonVisible());
    }

    @Test
    void mapsEveryDomainStatusToAUserLabel() {
        assertEquals("Chờ xác nhận",
                presenter.present(response(Order.Status.DRAFT)).statusText());
        assertEquals("Đã xác nhận",
                presenter.present(response(Order.Status.CONFIRMED)).statusText());
        assertEquals("Đã hủy",
                presenter.present(response(Order.Status.CANCELLED)).statusText());
    }

    private OrderDetailsResponse response(Order.Status status) {
        return new OrderDetailsResponse(
                "O-1", status, 10_000L,
                Instant.parse("2026-12-10T02:00:00Z"), false);
    }
}
```

Test kiểm tra những gì thuộc presenter:

- Nhãn trạng thái được ánh xạ đúng.
- Tiền được biểu diễn bằng số có nhóm chữ số và đơn vị.
- `Instant` chuyển đúng sang giờ địa phương đã cấu hình.
- Cờ chính sách được biểu diễn thành trạng thái nút trên view.
- Presenter không phải tự đọc clock hoặc database để tạo kết quả.

Test dùng thời điểm cố định, vì vậy không phụ thuộc ngày chạy. Kiểm tra tiền bằng cách lấy chữ số và hậu tố đơn vị tránh phụ thuộc ký tự nhóm số cụ thể của một bản JDK; nếu format dấu phân cách là một phần hợp đồng sản phẩm, hãy thêm test riêng cho đúng locale và runtime được hỗ trợ.

### 6.2. Unit test API presenter

```java
// example/adapter/api/ApiOrderDetailsPresenterTest.java — JUnit 5
package example.adapter.api;

import example.application.OrderDetailsResponse;
import example.domain.Order;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ApiOrderDetailsPresenterTest {
    @Test
    void keepsMachineReadableStatusAmountAndUtcTimestamp() {
        var response = new OrderDetailsResponse(
                "O-42", Order.Status.CONFIRMED, 1_234_567L,
                Instant.parse("2026-12-10T02:00:00Z"), false);

        var api = new ApiOrderDetailsPresenter().present(response);

        assertEquals("O-42", api.orderId());
        assertEquals("CONFIRMED", api.status());
        assertEquals(1_234_567L, api.totalVnd());
        assertEquals("VND", api.currency());
        assertEquals("2026-12-10T02:00:00Z", api.createdAt());
        assertFalse(api.cancellationAllowed());
    }
}
```

Test này bảo vệ **hợp đồng machine-readable**. Nếu API v2 đổi tên field hoặc format ngày giờ, thay đổi cần được đánh giá theo versioning/contract test của API; không nên sửa test use case chỉ vì JSON thay đổi.

## 7. Kiểm thử use case độc lập với presenter

Use case phải trả đúng **response model** và không biết nhãn giao diện. Ta kiểm tra nó bằng fake repository:

```java
// example/application/GetOrderDetailsTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderDetailsTest {
    @Test
    void returnsApplicationResponseWithoutPresentationFormatting() {
        Order order = new Order(
                "O-42", Order.Status.CONFIRMED, 1_234_567L,
                Instant.parse("2026-12-10T02:00:00Z"));
        OrderReader fake = id -> Optional.of(order);
        var useCase = new GetOrderDetails(fake);

        OrderDetailsResponse response =
                useCase.execute(new OrderDetailsQuery("O-42"));

        assertEquals("O-42", response.orderId());
        assertEquals(Order.Status.CONFIRMED, response.status());
        assertEquals(1_234_567L, response.totalVnd());
        assertEquals(Instant.parse("2026-12-10T02:00:00Z"),
                response.createdAt());
        assertFalse(response.cancellationAllowed());
    }

    @Test
    void reportsMissingOrderAsApplicationOutcome() {
        OrderReader fake = id -> Optional.empty();
        var useCase = new GetOrderDetails(fake);

        assertThrows(GetOrderDetails.OrderNotFound.class,
                () -> useCase.execute(new OrderDetailsQuery("missing")));
    }
}
```

Test không assert `"Đã xác nhận"`, `"1.234.567 ₫"` hoặc `"10/12/2026 09:00"` vì đó là **quyết định của presenter**. Nhờ phân chia này:

- Khi chính sách `canCancel` thay đổi, domain/use case test phải thay theo.
- Khi ngôn ngữ web đổi từ tiếng Việt sang tiếng Anh, web presenter test thay theo.
- Khi API đổi format timestamp, API presenter/contract test thay theo.
- Khi đổi database, persistence adapter test thay theo.

## 8. Thay giao diện mà không sửa use case

### 8.1. Thêm một CLI presenter

Một giao diện dòng lệnh có thể muốn kết quả một dòng:

```java
// example/adapter/cli/CliOrderDetailsPresenter.java
package example.adapter.cli;

import example.application.OrderDetailsResponse;
import java.util.Objects;

public final class CliOrderDetailsPresenter {
    public String present(OrderDetailsResponse response) {
        Objects.requireNonNull(response, "response");
        return "ORDER " + response.orderId()
                + " | " + response.status().name()
                + " | " + response.totalVnd() + " VND"
                + " | created=" + response.createdAt();
    }
}
```

CLI adapter gọi cùng `GetOrderDetailsInputPort`, sau đó dùng `CliOrderDetailsPresenter`. Không cần sao chép truy vấn hoặc phép tính nghiệp vụ. Nếu CLI cần định dạng thân thiện hơn, thay presenter và test của nó.

### 8.2. Đổi locale và múi giờ web

Nếu website phục vụ thêm người dùng ở múi giờ khác, có thể cấu hình `WebOrderDetailsPresenter` với `Locale` và `ZoneId` khác. Use case tiếp tục trả `Instant`; nó không cần biết thời điểm sẽ được hiển thị theo giờ Hà Nội hay Tokyo.

Không được suy ra múi giờ chỉ từ ngôn ngữ: người dùng nói tiếng Việt có thể đang ở nhiều quốc gia. Adapter cần lấy zone từ **cấu hình/ưu tiên đáng tin cậy** và áp dụng chính sách mặc định rõ ràng.

### 8.3. Đổi cấu trúc API

API v1 có thể trả:

```json
{
  "orderId": "O-42",
  "status": "CONFIRMED",
  "totalVnd": 1234567,
  "currency": "VND",
  "createdAt": "2026-12-10T02:00:00Z"
}
```

API v2 có thể nhóm tiền thành object:

```json
{
  "id": "O-42",
  "state": "CONFIRMED",
  "amount": {
    "value": 1234567,
    "currency": "VND"
  },
  "createdAtUtc": "2026-12-10T02:00:00Z"
}
```

Hai presenter hoặc hai mapper có thể chuyển cùng response model sang hai schema. Nếu API có client phát hành độc lập, cần giữ v1 theo cam kết tương thích, versioning, contract tests và quy trình deprecation. **Thay đổi giao diện không sửa use case không có nghĩa được phép phá hợp đồng của người tiêu thụ giao diện.**

### 8.4. So sánh phạm vi thay đổi

| Thay đổi | Thành phần thường cần sửa | Use case có cần sửa? |
| --- | --- | --- |
| Đổi nhãn trạng thái trên web | Web presenter và test | Không |
| Đổi cách nhóm chữ số/đơn vị hiển thị | Web presenter và test | Không, nếu ngữ nghĩa tiền không đổi |
| Đổi múi giờ hiển thị | Cấu hình/presenter và test | Không |
| Thêm API presenter cho mobile | API adapter/presenter và contract test | Không |
| Đổi JSON field từ `totalVnd` sang `amount.value` | API presenter/DTO và versioning | Không, nếu response model còn đáp ứng nhu cầu |
| Chính sách cho phép hủy đơn thay đổi | Domain/use case và test nghiệp vụ | Có thể cần |
| Use case phải trả thêm dữ liệu nghiệp vụ để giao diện quyết định | Application response model/use case và test | Có |
| Thêm nguồn dữ liệu mới | Gateway port/adapter và integration test | Thường không, nếu hợp đồng không đổi |

Ranh giới tốt không đảm bảo **không bao giờ** phải sửa use case. Khi yêu cầu nghiệp vụ thay đổi hoặc response model không còn đủ dữ liệu để thể hiện kết quả ứng dụng, application cần được cập nhật. Mục tiêu là tránh sửa chính sách vì một thay đổi chỉ thuộc trình bày.

## 9. Output boundary: kiểm soát vòng đời presenter

Nếu chọn biến thể interactor gọi `OrderDetailsOutputBoundary`, presenter có thể giữ view model sau khi nhận response:

```java
// Ví dụ presenter kiểu stateful cho một lần thực thi.
public final class CapturingOrderDetailsPresenter
        implements OrderDetailsOutputBoundary {

    private OrderDetailsViewModel viewModel;

    @Override
    public void present(OrderDetailsResponse response) {
        viewModel = /* ánh xạ response thành view model */;
    }

    public OrderDetailsViewModel viewModel() {
        if (viewModel == null) {
            throw new IllegalStateException("Chưa có kết quả");
        }
        return viewModel;
    }
}
```

Presenter trên có mutable state. Nếu được dùng chung làm Spring singleton, hai request có thể ghi đè `viewModel` của nhau. Khi dùng kiểu này, có thể:

- Tạo một presenter mới cho mỗi lần thực thi/use case.
- Dùng request scope với cấu hình phù hợp của framework.
- Thiết kế output boundary theo một cơ chế trả kết quả an toàn theo request.
- Chọn biến thể use case trả response model và presenter stateless như ví dụ chính của bài.

**Không inject một presenter mutable singleton vào interactor singleton** rồi giả định nó an toàn chỉ vì interface được gọi là output port. Cần kiểm tra lifetime và concurrency như mọi dependency khác.

### 9.1. Không đưa view model ngược vào use case

Một output boundary do application định nghĩa có thể nhận `OrderDetailsResponse`, nhưng không nên nhận `ModelAndView`, `ResponseEntity`, `JsonNode` hoặc class của một UI toolkit. Nếu chữ ký chứa các kiểu đó, tầng trong phải biết framework trình bày.

Chiều phụ thuộc đúng:

```text
application:
  OrderDetailsOutputBoundary
  OrderDetailsResponse

adapter.web:
  WebOrderDetailsPresenter implements OrderDetailsOutputBoundary
  OrderDetailsViewModel
  Spring MVC / template / JSON serializer

adapter.cli:
  CliOrderDetailsPresenter implements OutputBoundary
  Cli output format
```

Adapter có thể import application để hiện thực hợp đồng; application không import adapter.

## 10. Những gì presenter nên và không nên làm

### 10.1. Công việc phù hợp với presenter

- Ánh xạ enum/kiểu trạng thái thành nhãn phù hợp locale.
- Định dạng ngày giờ theo múi giờ và quy ước giao diện.
- Định dạng số tiền/số lượng theo hợp đồng output, nếu domain đã cung cấp đơn vị và dữ liệu rõ.
- Đổi cấu trúc response model thành view model hoặc API DTO.
- Chọn thông tin nào cần xuất hiện trong một màn hình/response, trong giới hạn dữ liệu được phép công bố.
- Chuẩn bị text/label cho trạng thái rỗng, thành công hoặc thông báo nghiệp vụ đã được use case xác định.

### 10.2. Công việc không nên đẩy vào presenter

- Tự quyết định một đơn có được hủy hay khách có đủ điều kiện hoàn tiền.
- Đọc database, gọi API, kiểm tra tồn kho hoặc tự gửi email.
- Đổi trạng thái entity hoặc thực hiện transaction.
- Bỏ qua kiểm tra authorization vì nút giao diện đã bị ẩn.
- Tự lấy `Instant.now()` để quyết định hiệu lực nghiệp vụ.
- Dùng giá trị tiền chưa rõ đơn vị để suy đoán cách định dạng.
- Trả toàn bộ entity/ORM graph và để serializer tự quyết định trường nào được công bố.

Presenter có thể **biểu diễn** một kết quả đã có; nó không nên tạo ra sự thật nghiệp vụ mới.

### 10.3. Không biến presenter thành “controller thứ hai”

Nếu presenter bắt đầu đọc repository, gọi service bên ngoài, kiểm tra quyền và tính giá, nó đã vượt khỏi trách nhiệm mapping. Hãy đưa việc lấy dữ liệu và điều phối về use case; chính sách về entity/domain service; presenter giữ nhiệm vụ chuyển response model thành output.

## 11. Kiểm thử presenter có chiều sâu

### 11.1. Kiểm thử bảng ánh xạ enum

Mỗi trạng thái domain cần một kết quả trình bày rõ. Test nên bao phủ **tất cả nhánh enum**, tránh một trạng thái mới làm rơi vào nhãn mặc định không rõ nghĩa.

```java
@Test
void mapsAllStatuses() {
    assertEquals("Chờ xác nhận",
            presenter.present(response(Order.Status.DRAFT)).statusText());
    assertEquals("Đã xác nhận",
            presenter.present(response(Order.Status.CONFIRMED)).statusText());
    assertEquals("Đã hủy",
            presenter.present(response(Order.Status.CANCELLED)).statusText());
}
```

Nếu thêm trạng thái `REFUNDED`, compiler có thể giúp phát hiện switch expression cần cập nhật. Test phải bổ sung nhãn theo yêu cầu sản phẩm; không nên để trạng thái mới hiển thị thành `null` hoặc chuỗi nội bộ khó hiểu.

### 11.2. Kiểm thử ngày giờ ở biên múi giờ

Một thời điểm UTC có thể hiển thị thành ngày khác ở địa phương. Test cần dùng `Instant` cố định và `ZoneId` cụ thể:

```java
Instant utc = Instant.parse("2026-12-10T17:30:00Z");
ZoneId tokyo = ZoneId.of("Asia/Tokyo");
// Ở Tokyo, thời điểm này là 11/12/2026 02:30.
```

Không test bằng `LocalDateTime.now()` hoặc zone mặc định của máy chạy CI; kết quả sẽ phụ thuộc môi trường. Khi sản phẩm hỗ trợ giờ mùa hè, cần test thời điểm quanh DST và phân biệt instant với giờ địa phương nhập từ người dùng.

### 11.3. Kiểm thử dữ liệu nhạy cảm không xuất hiện

View model nên chỉ có trường mà giao diện cần. Có thể kiểm thử schema/serialization để bảo đảm không vô tình thêm:

- Số tài khoản đầy đủ, token truy cập, thông tin thanh toán nhạy cảm.
- Ghi chú nội bộ hoặc thông tin khách hàng không có quyền xem.
- Dữ liệu ORM lazy proxy hoặc quan hệ nội bộ.
- Stack trace, câu SQL, hostname hoặc mã lỗi của nhà cung cấp.

Không nên chỉ kiểm tra class presenter; một integration/contract test của HTTP adapter cần xác nhận JSON cuối cùng. Logging cũng cần chính sách redaction riêng vì `record.toString()` có thể đưa mọi field ra log.

### 11.4. Golden/snapshot test: dùng có chọn lọc

Snapshot test có thể hữu ích cho HTML, email template hoặc JSON phức tạp, nhưng dễ trở nên nhiễu nếu thay đổi whitespace hoặc thuộc tính không quan trọng. Hãy:

- Assert các trường/nhãn/ngữ nghĩa quan trọng.
- Dùng snapshot khi cấu trúc lớn khó mô tả bằng assertion riêng.
- Review diff snapshot như một thay đổi hợp đồng, không tự động chấp nhận.
- Giữ test formatter nhỏ, deterministic và dùng locale/zone cố định.

## 12. Các lỗi thường gặp

### 12.1. Use case trả sẵn chuỗi đã dịch

```java
// Không tốt: application phụ thuộc tiếng Việt và cách hiển thị tiền.
return new Result("Đã xác nhận", "1.234.567 ₫");
```

Trả enum/trạng thái, số tiền có đơn vị và thời điểm có nghĩa; presenter chuyển thành chuỗi. Nếu một thông báo là **nội dung nghiệp vụ cố định** (ví dụ lý do từ chối theo chính sách), response model có thể chứa mã/lý do nghiệp vụ trung lập; presenter dịch/hiển thị theo giao diện.

### 12.2. Presenter tự gọi use case hoặc repository

Nếu presenter phải đọc thêm dữ liệu, hãy xem xét response model có thiếu thông tin mà giao diện cần không. Use case có thể đọc qua port và trả một projection có chủ đích. Không để presenter trở thành nơi điều phối use case thứ hai.

### 12.3. Dùng một response DTO cho mọi kênh

Web cần label; API cần enum code; CLI cần một dòng; PDF cần nhóm trường. Dùng một DTO duy nhất có nhiều trường tùy chọn cho tất cả kênh dễ tạo trạng thái mơ hồ. Tách view model theo giao diện khi chúng có **lý do thay đổi khác nhau**, nhưng không copy máy móc nếu các kênh thực sự cùng contract.

### 12.4. Presenter có state nhưng được chia sẻ giữa request

Một presenter giữ `currentViewModel` hoặc `StringBuilder` trong field singleton có thể gây rò rỉ dữ liệu giữa người dùng. Dùng presenter stateless hoặc bảo đảm lifetime theo request; formatter mutable nên tạo cục bộ hoặc quản lý an toàn.

### 12.5. Tự suy ra quyền thao tác từ nhãn hiển thị

Không kiểm tra `statusText.equals("Chờ xác nhận")` để quyết định có được hủy. Đó là string trình bày, có thể đổi ngôn ngữ. Quyết định phải dựa trên domain state và chính sách được use case bảo vệ.

### 12.6. Trộn locale với currency

Ngôn ngữ giao diện `vi-VN` không tự chứng minh mọi số tiền là VND. Người dùng Việt Nam có thể xem giao dịch USD; format tiền phải dựa trên **currency của giá trị**, còn locale quyết định dấu phân cách/vị trí biểu tượng. Nếu chỉ có VNĐ theo giả định bài học, ghi rõ đơn vị thay vì tổng quát hóa sai.

### 12.7. Thay presenter nhưng vô tình phá API contract

Thay một presenter JSON có thể đổi tên field, enum hoặc format thời gian khiến client cũ không parse được. Thay đổi không cần sửa use case nhưng vẫn phải có versioning, compatibility policy và contract tests cho người tiêu thụ API.

## 13. Refactor khi use case đang biết giao diện

Giả sử `GetOrderDetails` hiện trả `String` hoặc `ResponseEntity`. Có thể refactor từng bước:

1. **Liệt kê dữ liệu nghiệp vụ thực sự cần.** Mã đơn, trạng thái, tổng tiền, thời điểm tạo, kết quả chính sách thao tác.
2. **Tạo application response model trung lập.** Dùng kiểu domain/standard type, đơn vị và ý nghĩa rõ.
3. **Sửa use case trả response model hoặc gọi output boundary.** Bỏ nhãn, format tiền/ngày và framework type khỏi application.
4. **Tạo presenter cho giao diện hiện tại.** Chuyển response thành view model/DTO và viết unit test.
5. **Chuyển controller thành input adapter mỏng.** Gọi input port, gọi presenter hoặc nhận output boundary result, mapping lỗi giao thức.
6. **Thêm presenter thứ hai.** Ví dụ CLI/API để chứng minh response model không bị khóa vào một giao diện.
7. **Viết contract/integration tests.** Kiểm tra JSON/HTML cuối cùng, trường nhạy cảm và versioning.
8. **Kiểm tra chiều import.** Application không import web, JSON serializer, template engine hoặc class presenter.

Không nhất thiết phải tạo output boundary interface nếu mô hình trả response model đã đáp ứng nhu cầu. Khi dùng output boundary, hãy thiết kế lifetime presenter và kiểu dữ liệu của interface ngay từ đầu.

## 14. Checklist review presenter

Trước khi chấp nhận thay đổi:

1. Presenter nhận **response model của application** hoặc implement output boundary đúng tầng?
2. View model có thuộc **giao diện cụ thể** và chỉ chứa trường cần công bố?
3. Presenter có tự gọi database, network, clock hoặc thay đổi entity không?
4. Trạng thái và quyền thao tác được quyết định ở domain/use case, hay presenter tự suy đoán từ label?
5. Tiền có currency/đơn vị rõ? Thời gian có zone và locale được cấu hình rõ?
6. Formatter mutable có được tạo theo lời gọi hoặc quản lý thread-safe?
7. Presenter có state không? Lifetime có phù hợp với request và concurrency?
8. Test có bao phủ toàn bộ enum, trường hợp thiếu dữ liệu, timezone và định dạng tiền?
9. Có test chứng minh use case không chứa label/JSON/HTML/framework type?
10. API/HTML contract có test tương thích và bảo vệ dữ liệu nhạy cảm?
11. Thêm presenter mới có thể dùng cùng response model mà không sửa use case không?

## 15. Bài tập tự đánh giá

### Bài tập A — Tách response model khỏi chuỗi trình bày

Một use case trả:

```java
return "Đơn " + order.id() + " đã xác nhận lúc "
        + order.createdAt() + " với tổng tiền "
        + order.totalVnd() + " ₫";
```

**Yêu cầu:** Thiết kế `OrderDetailsResponse` với trạng thái, số tiền và `Instant`; viết một presenter tiếng Việt tạo nhãn và chuỗi thời gian.

*Gợi ý:* Response giữ enum, số nguyên có đơn vị và Instant. Presenter nhận Locale/ZoneId; use case không import `DateTimeFormatter` hoặc `DecimalFormat`.

### Bài tập B — Kiểm thử mapping trạng thái

Một domain enum có `DRAFT`, `CONFIRMED`, `CANCELLED`. Web hiển thị nhãn tiếng Việt, API trả mã enum.

**Yêu cầu:** Viết hai presenter và test tất cả trạng thái. Giải thích test nào cần thay khi thêm `REFUNDED`.

*Gợi ý:* Cả hai presenter test cần bổ sung mapping; use case test chỉ thay nếu ngữ nghĩa response model hoặc chính sách ứng dụng thay đổi.

### Bài tập C — Đổi giao diện mà giữ use case

Web presenter trả `OrderDetailsViewModel` với tiền dạng chuỗi và nút hủy; một ứng dụng mobile muốn `totalVnd` dạng số và `createdAt` dạng ISO.

**Yêu cầu:** Tạo `ApiOrderDetailsPresenter` và output DTO riêng. Xác định file nào cần đổi và file nào không cần đổi.

*Gợi ý:* Tạo adapter/presenter/API DTO và contract test; giữ nguyên input port, interactor và response model nếu dữ liệu đã đủ.

### Bài tập D — Phân biệt trình bày với authorization

Presenter ẩn nút hủy khi `cancellationAllowed == false`. Một người dùng vẫn gửi request hủy đơn bằng HTTP client.

**Yêu cầu:** Giải thích vì sao ẩn nút không bảo vệ nghiệp vụ và xác định tầng cần từ chối yêu cầu.

*Gợi ý:* Use case/domain phải kiểm tra lại trạng thái, quyền và điều kiện hiện tại; presenter chỉ giúp giao diện biểu diễn khả năng thao tác.

### Bài tập E — Kiểm soát state của output boundary

Một `OrderDetailsPresenter` lưu `currentViewModel` trong field và được cấu hình singleton.

**Yêu cầu:** Mô tả race condition có thể xảy ra, sau đó chọn một trong ba cách: presenter stateless trả model, tạo instance theo request hoặc truyền một output boundary riêng cho mỗi lần thực thi.

*Gợi ý:* Không chia sẻ mutable state giữa request; kiểm tra lifetime trong composition root/DI container và test hai request độc lập.

## 16. Ghi nhớ

**Presenter chuyển response model của use case thành hình thức mà một giao diện cần.** Use case nên trả dữ liệu có ý nghĩa ứng dụng như mã, trạng thái, số tiền có đơn vị và thời điểm; presenter mới quyết định nhãn, định dạng, locale, múi giờ, cấu trúc view model hoặc JSON.

Trong Clean Architecture, presenter thuộc **output adapter**; nếu dùng output boundary, hợp đồng do application sở hữu và presenter hiện thực ở bên ngoài. Kiểm thử presenter với dữ liệu cố định giúp bảo vệ ánh xạ trình bày; kiểm thử use case riêng giúp bảo vệ chính sách. Khi thêm web, mobile, CLI hoặc API version mới, có thể thay presenter và hợp đồng giao diện tương ứng mà **không sửa use case nếu ngữ nghĩa nghiệp vụ vẫn giữ nguyên**.
