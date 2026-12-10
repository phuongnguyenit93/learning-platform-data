# Xác minh việc thay giao diện không làm thay đổi quy tắc và kết quả nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao REST API, web UI, mobile app hoặc CLI có thể cùng sử dụng một use case.
- Tách hợp đồng của use case khỏi HTTP request, form, view model và framework giao diện.
- Thiết kế adapter để ánh xạ dữ liệu đầu vào và kết quả đầu ra mà không đưa quy tắc nghiệp vụ vào controller.
- Kiểm thử rằng các giao diện khác nhau tạo cùng lệnh nghiệp vụ và nhận cùng kết quả nghiệp vụ trong cùng điều kiện.
- Phân biệt khác biệt trình bày hợp lệ với thay đổi hành vi nghiệp vụ ngoài ý muốn.

Các ví dụ dùng Java 17 trở lên. Trọng tâm là giữ ổn định chính sách nghiệp vụ khi thay đổi cách người dùng hoặc hệ thống bên ngoài tương tác với ứng dụng.

## 1. Điều cần giữ ổn định khi thay giao diện

Một hệ thống có thể cung cấp cùng khả năng đặt hàng qua REST API, trang web, ứng dụng di động và công cụ quản trị. Mỗi giao diện có cách nhập dữ liệu, xác thực, hiển thị lỗi và điều hướng khác nhau. Tuy nhiên, nếu tất cả cùng thực hiện một ý định nghiệp vụ — chẳng hạn đặt một đơn hàng — thì quy tắc đặt hàng phải được áp dụng nhất quán.

Clean Architecture đặt use case ở phía trong ranh giới giao tiếp. Controller hoặc giao diện chỉ chuyển đổi yêu cầu bên ngoài thành dữ liệu mà use case hiểu được. Use case phối hợp domain và các output port để thực hiện công việc. Kết quả nghiệp vụ được trả về dưới dạng mô hình độc lập với giao thức; adapter tự quyết định cách trình bày mô hình đó.

~~~text
                  REST API
              HTTP Controller
                    |
                    v
             +----------------------+
             |  PlaceOrderUseCase   |----> Domain
             |                      |----> Output ports
             +----------------------+
                    ^
                    |
              Web UI Controller
                    |
                 Web Form

REST adapter: HTTP request -> command -> application result -> HTTP response
UI adapter:   form input    -> command -> application result -> view model
~~~

Mũi tên từ adapter hướng vào use case thể hiện chiều phụ thuộc của mã nguồn. Use case không cần biết yêu cầu đến từ trình duyệt, ứng dụng di động hay một dịch vụ tích hợp.

Điều cần giữ ổn định là:

- Bất biến và quy tắc trong domain.
- Trình tự và quyết định của use case.
- Ý nghĩa nghiệp vụ của kết quả và lỗi.
- Các tác động được yêu cầu qua output port, trong cùng điều kiện đầu vào và môi trường.

Những thứ có thể thay đổi theo giao diện gồm bố cục, nhãn, ngôn ngữ, định dạng ngày giờ, HTTP status, cấu trúc JSON, điều hướng và cách thông báo lỗi. Chúng không được âm thầm làm thay đổi quyền được thực hiện hành động, cách tính giá, trạng thái đơn hàng hoặc các chính sách khác.

## 2. Xác định ranh giới giữa giao diện và nghiệp vụ

### 2.1. Adapter đầu vào chịu trách nhiệm chuyển đổi

Adapter đầu vào nhận dữ liệu theo giao thức hoặc framework cụ thể:

- REST controller đọc path, query, header và JSON body.
- Web controller nhận form, session và thông tin điều hướng.
- Mobile API adapter xử lý payload của ứng dụng di động.
- CLI adapter phân tích tham số dòng lệnh.
- Message consumer chuyển message thành lệnh ứng dụng.

Adapter có thể kiểm tra cấu trúc và tính hợp lệ về mặt giao thức, ví dụ JSON có đúng kiểu, trường bắt buộc có hiện diện và số lượng có phải là số nguyên hay không. Sau đó, adapter ánh xạ dữ liệu sang command hoặc query của application.

Adapter không nên tự quyết định quy tắc nghiệp vụ như khách hàng có được đặt hàng hay không, đơn hàng có đủ điều kiện giảm giá hay không, hoặc một đơn đã thanh toán có được hủy hay không. Những quyết định này thuộc use case và domain.

### 2.2. Application định nghĩa hợp đồng ổn định

Input port mô tả khả năng mà ứng dụng cung cấp. Command diễn đạt ý định nghiệp vụ và chứa dữ liệu cần thiết để thực hiện ý định đó. Nó không nên chứa HttpServletRequest, ResponseEntity, đối tượng form của framework hoặc annotation giao diện.

Ví dụ hợp đồng đặt hàng:

~~~java
package com.acme.shop.order.application;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
    UUID customerId,
    List<Line> lines
) {
    public record Line(String sku, int quantity) {}
}
~~~

~~~java
package com.acme.shop.order.application;

import java.math.BigDecimal;
import java.util.UUID;

public record PlaceOrderResult(
    UUID orderId,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

PlaceOrderCommand mô tả điều người gọi muốn làm; PlaceOrderResult mô tả kết quả nghiệp vụ mà application công bố. Hai kiểu dữ liệu này thuộc application. Chúng không phải DTO riêng của HTTP hoặc view model của trang web.

Trong hệ thống thực tế, không nên tin customerId do client tùy ý gửi lên nếu danh tính khách hàng phải lấy từ phiên đăng nhập. Adapter xác thực danh tính rồi truyền actor/customer đã được xác minh qua một context hoặc trường đầu vào phù hợp. Quyền thực hiện hành động vẫn phải được kiểm tra trong use case hoặc policy phía trong, nơi quy tắc truy cập nghiệp vụ được bảo vệ.

Trong hai ví dụ tiếp theo, CurrentCustomer là một dependency thuộc adapter, đọc customer ID từ principal đã được xác thực (chẳng hạn Spring Security). Nó không lấy ID từ JSON body hoặc form.

### 2.3. Use case thực thi quy tắc một lần

Use case gọi domain và các output port do application định nghĩa. Ví dụ dưới đây là phần khung để làm rõ trách nhiệm:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        var order = Order.place(
            command.customerId(),
            command.lines().stream()
                .map(line -> new Order.Line(line.sku(), line.quantity()))
                .toList()
        );

        orders.save(order);

        return new PlaceOrderResult(
            order.id().value(),
            order.status().name(),
            order.total().amount(),
            order.total().currency().getCurrencyCode()
        );
    }
}
~~~

Order.place chịu trách nhiệm bảo vệ bất biến của aggregate. OrderRepository là output port mà application cần; adapter persistence triển khai port này bằng JPA, JDBC hoặc công nghệ lưu trữ khác. Ví dụ lược bỏ kiểm tra tồn kho, thanh toán và transaction để tập trung vào ranh giới giữa giao diện với use case.

Output port lưu trữ được định nghĩa ở phía application:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
~~~

Không đưa logic tính giá hoặc quyết định trạng thái vào controller chỉ vì một màn hình cần hiển thị chúng. Nếu nhiều giao diện cùng cần một quy tắc, đó là dấu hiệu quy tắc nên được đặt trong domain hoặc use case thích hợp.

## 3. Hai giao diện, một hợp đồng use case

### 3.1. REST adapter

REST DTO phản ánh hợp đồng HTTP. Adapter chuyển đổi DTO sang command, gọi input port và ánh xạ kết quả sang response:

Hợp đồng adapter đọc danh tính từ principal đã xác thực:

~~~java
package com.acme.shop.security.adapter.in;

import java.util.UUID;

public interface CurrentCustomer {
    UUID id();
}
~~~

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.security.adapter.in.CurrentCustomer;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.UUID;

record PlaceOrderHttpRequest(List<Line> lines) {
    record Line(String sku, int quantity) {}
}

record PlaceOrderHttpResponse(
    UUID orderId,
    String status,
    String total,
    String currency
) {}

@RestController
@RequestMapping("/orders")
final class PlaceOrderController {
    private final PlaceOrderUseCase placeOrder;
    private final CurrentCustomer currentCustomer;

    PlaceOrderController(
        PlaceOrderUseCase placeOrder,
        CurrentCustomer currentCustomer
    ) {
        this.placeOrder = placeOrder;
        this.currentCustomer = currentCustomer;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    PlaceOrderHttpResponse create(@RequestBody PlaceOrderHttpRequest request) {
        var command = new PlaceOrderCommand(
            currentCustomer.id(),
            request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        var result = placeOrder.execute(command);

        return new PlaceOrderHttpResponse(
            result.orderId(),
            result.status(),
            result.total().toPlainString(),
            result.currency()
        );
    }
}
~~~

PlaceOrderHttpRequest và PlaceOrderHttpResponse thuộc adapter web. Có thể thay JSON bằng GraphQL schema hoặc một phiên bản API khác mà không phải thay đổi command, use case hay domain chỉ vì cấu trúc giao thức thay đổi.

### 3.2. Web UI adapter

Web UI có thể nhận form và trả về view model cho template. Nó gọi cùng input port:

~~~java
package com.acme.shop.order.adapter.in.webui;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.security.adapter.in.CurrentCustomer;

import java.util.List;
import java.util.UUID;

record PlaceOrderForm(List<Line> lines) {
    record Line(String sku, int quantity) {}
}

record OrderConfirmationView(
    String reference,
    String displayTotal,
    String message
) {}

final class PlaceOrderPageController {
    private final PlaceOrderUseCase placeOrder;
    private final CurrentCustomer currentCustomer;

    PlaceOrderPageController(
        PlaceOrderUseCase placeOrder,
        CurrentCustomer currentCustomer
    ) {
        this.placeOrder = placeOrder;
        this.currentCustomer = currentCustomer;
    }

    OrderConfirmationView submit(PlaceOrderForm form) {
        var command = new PlaceOrderCommand(
            currentCustomer.id(),
            form.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        var result = placeOrder.execute(command);

        return new OrderConfirmationView(
            result.orderId().toString(),
            result.total().toPlainString() + " " + result.currency(),
            "Đơn hàng đã được tiếp nhận"
        );
    }
}
~~~

View model có thể chứa chuỗi đã định dạng, nội dung thông báo hoặc dữ liệu điều hướng. Các trường đó phục vụ cách trình bày; chúng không được đưa ngược vào domain.

REST adapter trả JSON và HTTP status. UI adapter tạo view model và thông báo cho người dùng. Cả hai đều chuyển cùng ý định nghiệp vụ thành PlaceOrderCommand và gọi PlaceOrderUseCase.

### 3.3. Khi nào cần Presenter hoặc Output Boundary?

Với use case đơn giản, trả về một application result bất biến là đủ. Adapter tự chuyển result sang response hoặc view model.

Nếu việc trình bày phức tạp, application có thể định nghĩa output boundary và response model. Interactor gọi interface này; presenter thuộc adapter triển khai interface rồi chuyển response model thành cấu trúc phù hợp với giao diện. Mỗi request cần có presenter/context riêng nếu presenter lưu trạng thái tạm thời. Không để một presenter singleton chứa dữ liệu của request này rồi vô tình ghi đè dữ liệu của request khác.

Dù chọn cách trả result hay dùng presenter, nguyên tắc vẫn giống nhau: application định nghĩa hợp đồng ở phía trong; adapter triển khai chuyển đổi ở phía ngoài; use case không import kiểu dữ liệu của giao diện.

## 4. Composition root kết nối các adapter với cùng use case

Bootstrap là nơi lắp ghép dependency cụ thể. Hai adapter có thể nhận cùng implementation của PlaceOrderUseCase:

~~~java
package com.acme.shop.bootstrap;

import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.service.PlaceOrderService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderConfiguration {
    @Bean
    PlaceOrderUseCase placeOrderUseCase(OrderRepository orders) {
        return new PlaceOrderService(orders);
    }
}
~~~

Spring có thể inject bean này vào cả REST controller và web UI controller. Use case service nên giữ trạng thái request bên trong biến cục bộ của method; không lưu command, actor hoặc kết quả của một request vào field dùng chung. Các dependency có trạng thái như presenter hoặc transaction context cần scope phù hợp.

Composition root cũng là nơi chọn adapter persistence, payment gateway, clock hoặc các implementation theo môi trường. Khi thay đổi framework UI, bootstrap có thể thêm hoặc thay adapter trong khi giữ nguyên use case.

## 5. Định nghĩa thế nào là “cùng kết quả nghiệp vụ”

Không nên so sánh toàn bộ phản hồi HTTP với toàn bộ HTML hoặc view model. Hai giao diện có định dạng khác nhau theo thiết kế. Cần so sánh ở ranh giới application:

| Thành phần | REST API | Web UI | Cách đánh giá |
|---|---|---|---|
| Đầu vào bên ngoài | JSON request | Form | Có thể khác cấu trúc |
| Ý định sau ánh xạ | PlaceOrderCommand | PlaceOrderCommand | Phải tương đương |
| Quy tắc được thực thi | PlaceOrderUseCase + domain | PlaceOrderUseCase + domain | Cùng một chính sách |
| Kết quả application | PlaceOrderResult | PlaceOrderResult | Cùng ý nghĩa và dữ liệu nghiệp vụ |
| Đầu ra bên ngoài | JSON + HTTP status | View model + trang | Được phép khác cách trình bày |

Ví dụ, API có thể trả HTTP 201 Created, còn web UI chuyển hướng đến trang xác nhận. Hai hành vi đó khác nhau ở giao thức nhưng vẫn tương đương nếu cùng tạo một đơn hàng hợp lệ với cùng trạng thái và tổng tiền.

Ngược lại, nếu UI bỏ qua kiểm tra hạn mức mà API có áp dụng, đó là khác biệt nghiệp vụ. Nếu một adapter làm tròn giá trước khi gửi command còn adapter kia không làm, kết quả có thể lệch. Những chuyển đổi như làm tròn, đổi tiền tệ, áp dụng mã giảm giá hoặc xác định actor phải có quy tắc rõ ràng và nằm ở đúng boundary.

## 6. Kiểm thử để chứng minh giao diện không đổi nghiệp vụ

Một chiến lược kiểm thử tốt kiểm tra từng ranh giới và có một phép so sánh giữa các adapter.

### 6.1. Unit test domain

Kiểm tra invariant và quy tắc độc lập với giao diện:

- Không tạo được đơn hàng không có dòng hàng.
- Số lượng phải lớn hơn không.
- Tổng tiền tuân theo quy tắc giá và tiền tệ.
- Chỉ trạng thái hợp lệ mới được chuyển sang trạng thái tiếp theo.

Các test này không cần Spring, HTTP client, browser hoặc database thật.

### 6.2. Unit test use case với output port giả

Dùng fake repository, clock, pricing service hoặc payment gateway để kiểm soát điều kiện bên ngoài. Kiểm tra use case tạo kết quả đúng và phát ra đúng tác động:

~~~java
@Test
void placesOrderAndReturnsBusinessResult() {
    var repository = new InMemoryOrderRepository();
    var useCase = new PlaceOrderService(repository);

    var command = new PlaceOrderCommand(
        CUSTOMER_ID,
        List.of(new PlaceOrderCommand.Line("SKU-1", 2))
    );

    var result = useCase.execute(command);

    assertEquals("PLACED", result.status());
    assertEquals(1, repository.savedOrders().size());
    assertEquals(result.orderId(),
        repository.savedOrders().get(0).id().value());
}
~~~

Đây là ví dụ minh họa; fixture, kiểu Order và repository giả cần được định nghĩa theo domain thực tế. Test nên cố định thời gian, giá, tồn kho và các phản hồi bên ngoài để kết quả có thể lặp lại.

### 6.3. Test ánh xạ của từng adapter

Mỗi adapter cần test riêng để bảo đảm dữ liệu bên ngoài được chuyển đổi đúng:

- REST mapper giữ đúng customer, SKU, số lượng và các trường có ý nghĩa nghiệp vụ.
- UI mapper không bỏ sót trường bắt buộc hoặc tự thêm giá trị làm thay đổi ý định.
- Application result được ánh xạ sang JSON, status code, view model và thông báo đúng.
- Lỗi nghiệp vụ được chuyển thành mã lỗi hoặc thông báo tương ứng mà không biến thành thành công giả.

Nên tách mapping thành method/class thuần Java nếu mapping có nhiều quy tắc hoặc được dùng ở nhiều nơi. Các hàm thuần dễ kiểm thử hơn controller gắn với framework.

### 6.4. Kiểm thử tương đương giữa các giao diện

Tạo một bộ dữ liệu đầu vào nghiệp vụ chuẩn và cùng một actor đã xác thực. Đưa dữ liệu đó qua mapper REST và mapper UI, sau đó xác minh cả hai tạo ra command tương đương. Tiếp theo, chạy use case trong hai fixture độc lập nhưng có cùng dữ liệu ban đầu, clock, giá, tồn kho và phản hồi từ các cổng ngoài; so sánh kết quả application và tác động nghiệp vụ.

~~~java
@Test
void restAndUiMapTheSameIntentToTheSameBusinessOutcome() {
    var actorId = CUSTOMER_ID;
    var restCommand = restMapper.toCommand(restRequestFixture(), actorId);
    var uiCommand = uiMapper.toCommand(uiFormFixture(), actorId);

    assertEquals(restCommand, uiCommand);

    var restResult = newTestUseCase().execute(restCommand);
    var uiResult = newTestUseCase().execute(uiCommand);

    assertEquals(restResult, uiResult);
}
~~~

newTestUseCase phải tạo fixture độc lập nhưng có cấu hình giống nhau, chẳng hạn repository rỗng, clock cố định và fake pricing giống nhau. Nếu use case sinh ID ngẫu nhiên, hãy inject ID generator để test có thể kiểm soát giá trị; nếu không, so sánh các trường nghiệp vụ tương đương và xác minh số lượng tác động thay vì yêu cầu ID ngẫu nhiên giống nhau.

Test trên chứng minh hai adapter ánh xạ cùng ý định và use case cho cùng kết quả trong cùng điều kiện. Nó không thay thế unit test domain, test lỗi hoặc integration test với hệ thống thật.

### 6.5. Contract và integration test

- Contract test xác minh API request/response, mã HTTP, schema và quy tắc tương thích của phiên bản API.
- Integration test adapter persistence xác minh mapping và truy vấn với database phù hợp.
- UI integration test xác minh form, validation hiển thị, điều hướng và cách render kết quả.
- End-to-end test xác minh một số luồng quan trọng đi xuyên qua bootstrap và các adapter thật.

Không cần viết mọi tổ hợp giao diện × use case × framework thành end-to-end test. Giữ phần lớn kiểm thử ở domain, application và mapper; chọn một số luồng xuyên suốt để xác nhận các thành phần được lắp ghép đúng.

## 7. Xử lý lỗi và bảo mật nhất quán

### Lỗi

Application nên công bố lỗi theo ý nghĩa nghiệp vụ, chẳng hạn InsufficientStock, OrderNotAllowed hoặc InvalidOrderState. REST adapter có thể ánh xạ chúng thành HTTP 409 hoặc 422; UI adapter có thể hiển thị thông báo cạnh form hoặc trang lỗi. Không để domain ném ResponseStatusException hay application trả về HTTP status.

Phân biệt lỗi định dạng đầu vào với lỗi nghiệp vụ. JSON sai kiểu có thể bị từ chối ở adapter. Một SKU không tồn tại hoặc đơn hàng vượt hạn mức là kết quả của kiểm tra nghiệp vụ. Hai giao diện có thể diễn đạt khác nhau nhưng phải giữ cùng ý nghĩa lỗi.

### Bảo mật

Adapter xác thực thông tin đăng nhập và chuyển danh tính đã xác minh vào application. Quy tắc như “chỉ chủ đơn hàng hoặc nhân viên có quyền mới được hủy đơn” phải được thực thi ở use case hoặc policy phía trong. Ẩn nút trên UI chỉ cải thiện trải nghiệm; nó không thay thế kiểm tra quyền ở phía server.

Nếu REST và UI có quyền khác nhau do yêu cầu sản phẩm, hãy mô hình hóa actor, role hoặc policy một cách tường minh. Không để sự khác biệt đó xuất hiện ngẫu nhiên trong controller.

## 8. Các lỗi thiết kế thường gặp

| Cách làm | Vấn đề | Cách sửa |
|---|---|---|
| Controller tự tính giá hoặc áp dụng giảm giá | Mỗi giao diện có thể áp dụng một quy tắc khác | Đưa quy tắc vào domain/use case |
| Application nhận HttpServletRequest hoặc DTO của form | Use case phụ thuộc giao diện | Ánh xạ sang command/query độc lập |
| Trả JPA entity trực tiếp thành JSON | Schema database rò rỉ ra API | Dùng response DTO ở adapter |
| UI ẩn nút để thay cho authorization | API khác có thể bỏ qua kiểm tra | Kiểm tra quyền ở use case/policy |
| So sánh HTML với JSON trong parity test | So sánh sai tầng, test dễ vỡ | So sánh command, application result và tác động |
| Presenter singleton lưu kết quả request | Request đồng thời có thể ghi đè dữ liệu | Dùng presenter stateless hoặc scope theo request |
| Ép mọi giao diện dùng chung một use case dù ý định khác nhau | Luồng nghiệp vụ trở nên khó hiểu | Tạo use case riêng khi chính sách hoặc ý định thực sự khác |

Không phải mọi giao diện đều phải dùng chung một use case. Nếu nhân viên thực hiện “đặt hàng thay khách” với quyền và quy tắc riêng, đó có thể là một use case khác với “khách hàng tự đặt hàng”. Hãy tái sử dụng domain policy phù hợp, nhưng giữ tên và hợp đồng use case phản ánh đúng ý định nghiệp vụ.

## 9. Lộ trình thay giao diện an toàn

1. Ghi lại hành vi hiện tại của use case: dữ liệu đầu vào, quy tắc, kết quả, lỗi và tác động lên hệ thống.
2. Xác định phần nào là giao thức hoặc trình bày, phần nào là chính sách nghiệp vụ.
3. Định nghĩa input port, command/query và result trong application; chuyển quy tắc vào domain hoặc use case.
4. Tạo adapter mới, ánh xạ dữ liệu sang hợp đồng application và chuyển kết quả sang định dạng giao diện.
5. Dùng cùng bộ test nghiệp vụ cho use case; bổ sung test mapper và contract riêng cho từng adapter.
6. Chạy parity test với dữ liệu và điều kiện được kiểm soát; điều tra mọi khác biệt ở command, result hoặc tác động.
7. Chuyển lưu lượng hoặc người dùng sang giao diện mới theo từng phần, theo dõi lỗi và đối chiếu kết quả nghiệp vụ.

Trước khi gỡ giao diện cũ, xác minh các luồng quan trọng, quyền truy cập, xử lý lỗi, idempotency và các tích hợp bên ngoài. Với thao tác có side effect, không chạy đồng thời cả hai adapter cho cùng một yêu cầu thật chỉ để so sánh; dùng test fixture, dữ liệu mô phỏng hoặc cơ chế shadow an toàn để tránh tạo giao dịch trùng.

## 10. Checklist review

- [ ] Mỗi giao diện gọi input port của application thay vì gọi repository hoặc domain adapter trực tiếp.
- [ ] Command/query không phụ thuộc HTTP, template engine hoặc framework UI.
- [ ] Quy tắc nghiệp vụ được thực thi trong domain/use case.
- [ ] REST DTO và view model chỉ thuộc adapter tương ứng.
- [ ] Kết quả application có ý nghĩa ổn định và không chứa định dạng trình bày.
- [ ] Danh tính và quyền truy cập được kiểm tra ở phía server.
- [ ] Lỗi nghiệp vụ có ý nghĩa nhất quán qua các giao diện.
- [ ] Test xác minh mapping, use case, side effect và kết quả nghiệp vụ.
- [ ] Parity test kiểm soát clock, ID generator và phản hồi từ các output port.
- [ ] Composition root kết nối adapter với use case mà không đưa logic nghiệp vụ vào cấu hình.

## 11. Bài tập vận dụng

Một hệ thống quản lý đơn hàng hiện có REST API. Nhóm muốn bổ sung giao diện web cho nhân viên hỗ trợ khách hàng. Nhân viên có thể tìm đơn, xem chi tiết và yêu cầu hủy đơn; khách hàng chỉ được hủy đơn của chính họ khi đơn chưa được giao.

Hãy thiết kế cách tổ chức theo Clean Architecture và mô tả cách xác minh giao diện web mới không làm thay đổi quy tắc nghiệp vụ.

Trong bài làm:

1. Xác định use case nào có thể dùng chung và use case nào cần hợp đồng riêng cho thao tác của nhân viên.
2. Đề xuất input port, command/query và application result cho thao tác hủy đơn.
3. Chỉ ra dữ liệu nào REST và web UI phải ánh xạ vào command; danh tính actor lấy từ đâu.
4. Xác định adapter chịu trách nhiệm chuyển lỗi nghiệp vụ thành HTTP response hoặc thông báo trên giao diện.
5. Viết kế hoạch test domain, use case, mapper và parity test với cùng điều kiện đầu vào.
6. Nêu cách kiểm tra rằng người dùng không thể vượt qua quy tắc quyền hạn bằng cách gọi trực tiếp API.

Một thiết kế đạt yêu cầu phải chứng minh được rằng giao diện chỉ thay đổi cách tương tác và trình bày, còn mọi quyết định nghiệp vụ vẫn được thực thi tại ranh giới application/domain có thể kiểm thử độc lập.
