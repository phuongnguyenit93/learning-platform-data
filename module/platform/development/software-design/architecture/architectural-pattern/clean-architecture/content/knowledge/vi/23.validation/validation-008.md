# Tránh lệch quy tắc khi lặp validation ở giao diện, ứng dụng và cơ sở dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kiểm tra định dạng đầu vào, bất biến nghiệp vụ, điều kiện của use case và ràng buộc toàn vẹn dữ liệu.
- Đặt mỗi loại validation ở đúng boundary trong Clean Architecture.
- Thiết kế phản hồi sớm ở giao diện mà vẫn bảo vệ ứng dụng trước dữ liệu không đáng tin cậy.
- Dùng domain model làm nguồn chân lý cho quy tắc nghiệp vụ, đồng thời giữ ràng buộc database nhất quán.
- Kiểm thử để phát hiện khi validation ở UI, API, application và database bắt đầu lệch nhau.

Các ví dụ sử dụng Java 17, Jakarta Bean Validation và SQL. Trọng tâm là một quy tắc nghiệp vụ phải có nơi sở hữu rõ ràng; những lớp khác có thể hỗ trợ trải nghiệm hoặc bảo vệ dữ liệu, nhưng không được tự tạo ra một phiên bản chính sách khác.

## 1. Vì sao validation dễ bị lệch?

Một trường số lượng có thể được kiểm tra ở nhiều nơi:

- UI đặt giá trị tối thiểu là 1 để người dùng thấy lỗi ngay khi nhập.
- REST adapter từ chối JSON có số lượng thiếu hoặc không phải số dương.
- Domain từ chối một OrderLine có số lượng bằng 0 hoặc âm.
- Database từ chối lưu một dòng hàng có số lượng không hợp lệ.

Việc lặp lại cùng một ý định kiểm tra ở nhiều boundary có thể cần thiết. Vấn đề xuất hiện khi mỗi nơi tự định nghĩa quy tắc riêng. Ví dụ, UI cho phép số lượng tối đa 100, API cho phép 500, domain không giới hạn và database chỉ kiểm tra lớn hơn 0. Người dùng có thể nhận các kết quả khác nhau tùy giao diện hoặc đường ghi dữ liệu.

Clean Architecture giúp phân định quyền sở hữu:

- Domain sở hữu bất biến và quy tắc nghiệp vụ cốt lõi.
- Application điều phối các điều kiện cần kiểm tra để thực hiện một use case.
- Adapter xác thực và chuyển đổi dữ liệu của giao thức trước khi gọi application.
- UI cung cấp phản hồi sớm để người dùng sửa dữ liệu thuận tiện.
- Database thực thi các ràng buộc toàn vẹn mà nó có thể bảo đảm, kể cả khi có ghi đồng thời hoặc đường ghi khác.

Không có một lớp validation duy nhất thay thế tất cả các lớp còn lại. Mỗi lớp bảo vệ một ranh giới khác nhau.

## 2. Phân loại validation trước khi quyết định vị trí

| Loại kiểm tra | Ví dụ | Nơi sở hữu chính |
|---|---|---|
| Cú pháp và cấu trúc giao thức | JSON đúng kiểu, trường bắt buộc có mặt, payload không vượt kích thước | Adapter đầu vào |
| Phản hồi tương tác | Ô số lượng không nhận số âm, báo thiếu trường ngay trên form | UI |
| Bất biến nghiệp vụ | Số lượng phải dương, đơn hàng phải có ít nhất một dòng | Domain |
| Điều kiện của use case | Người gọi có quyền thao tác, sản phẩm còn khả năng cung ứng, lệnh chưa được xử lý | Application phối hợp domain và output port |
| Toàn vẹn lưu trữ | NOT NULL, CHECK, FOREIGN KEY, UNIQUE | Database |
| Dữ liệu từ hệ thống ngoài | Message hoặc response có schema hợp lệ, giá trị nằm trong miền adapter hỗ trợ | Adapter tích hợp |

Một kiểm tra có thể xuất hiện ở nhiều lớp với mục đích khác nhau. Ví dụ, UI và REST adapter có thể cùng kiểm tra số lượng lớn hơn 0 để phản hồi sớm. Domain vẫn phải bảo vệ bất biến này vì use case có thể được gọi từ CLI, message consumer, test hoặc một adapter mới trong tương lai.

Câu hỏi hữu ích khi đặt validation là: “Nếu bỏ lớp này đi, loại lỗi nào có thể lọt qua?” Nếu câu trả lời là “người dùng không được phản hồi sớm”, đó thường là validation hỗ trợ UX. Nếu câu trả lời là “domain có thể rơi vào trạng thái không hợp lệ”, quy tắc phải được bảo vệ trong domain. Nếu câu trả lời là “hai request đồng thời có thể tạo dữ liệu trùng”, cần ràng buộc lưu trữ hoặc thao tác nguyên tử.

## 3. Vai trò của từng boundary

### 3.1. UI: giúp người dùng sửa dữ liệu sớm

UI có thể kiểm tra required, kiểu dữ liệu, độ dài, định dạng và giới hạn hiển thị. Ví dụ:

~~~html
<label for="quantity">Số lượng</label>
<input
  id="quantity"
  name="quantity"
  type="number"
  min="1"
  max="50"
  step="1"
  required
/>
~~~

Trình duyệt có thể ngăn gửi giá trị không phù hợp và hiển thị thông báo gần trường nhập. UI cũng có thể kiểm tra lại bằng JavaScript để hỗ trợ trải nghiệm tốt hơn.

Tuy nhiên, dữ liệu từ trình duyệt luôn có thể bị thay đổi hoặc gửi trực tiếp bằng HTTP client. Thuộc tính min, required hay đoạn JavaScript không phải hàng rào bảo mật và không bảo vệ được các adapter khác. UI không được là nơi duy nhất thực thi quy tắc.

Không nên sao chép toàn bộ domain model sang frontend chỉ để dùng lại validation. Hãy chia sẻ hợp đồng giao tiếp ở mức phù hợp, chẳng hạn OpenAPI hoặc JSON Schema cho cấu trúc request; chính sách nghiệp vụ vẫn thuộc domain/application.

### 3.2. Adapter đầu vào: bảo vệ ranh giới giao thức

REST adapter cần xác thực cấu trúc request trước khi chuyển thành command. Jakarta Bean Validation phù hợp cho các kiểm tra hình dạng dữ liệu:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.domain.Quantity;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Max;

import java.util.List;

public record CreateOrderRequest(
    @NotEmpty List<@NotNull @Valid LineRequest> lines
) {
    public record LineRequest(
        @NotBlank String sku,
        @NotNull @Positive @Max(Quantity.MAX_PER_LINE) Integer quantity
    ) {}
}
~~~

Controller kích hoạt validation của request body:

~~~java
import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import jakarta.validation.Valid;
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
    ResponseEntity<Void> create(
        @Valid @RequestBody CreateOrderRequest request
    ) {
        var command = new PlaceOrderCommand(
            request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        placeOrder.execute(command);
        return ResponseEntity.noContent().build();
    }
}
~~~

Các kiểu CreateOrderRequest và LineRequest thuộc adapter web. Chúng phản ánh hợp đồng HTTP, không phải entity của domain. Bean Validation giúp từ chối payload thiếu danh sách dòng hàng, SKU trống hoặc số lượng không dương trước khi gọi use case.

Validation ở adapter nên tập trung vào cấu trúc và giới hạn giao thức: kiểu trường, trường bắt buộc, độ dài payload, định dạng ngày giờ, giới hạn kích thước danh sách. Những kiểm tra này bảo vệ application khỏi dữ liệu sai hình dạng và giảm lỗi chuyển đổi.

Nếu một giới hạn là chính sách nghiệp vụ, ví dụ mỗi đơn hàng không được có quá 20 dòng, hãy đặt nó trong domain khi đó là invariant của mọi đơn hàng. Nếu giới hạn phụ thuộc gói dịch vụ, actor hoặc luồng use case, application phối hợp policy và dữ liệu cần thiết để quyết định. Adapter có thể phản ánh giới hạn đó trong request contract để trả lỗi sớm, nhưng không được là nguồn duy nhất quyết định giới hạn.

### 3.3. Domain: nguồn chân lý của bất biến nghiệp vụ

Domain phải tự bảo vệ trạng thái hợp lệ bất kể dữ liệu đến từ đâu. Đừng đưa annotation của HTTP, Spring hoặc JPA vào domain chỉ để dùng chung validation.

Ví dụ, số lượng là một value object:

~~~java
package com.acme.shop.order.domain;

public record Quantity(int value) {
    public static final int MAX_PER_LINE = 50;

    public Quantity {
        if (value <= 0 || value > MAX_PER_LINE) {
            throw new InvalidQuantity(value);
        }
    }
}
~~~

InvalidQuantity là exception nghiệp vụ thuần Java, được đặt trong package domain:

~~~java
package com.acme.shop.order.domain;

public final class InvalidQuantity extends RuntimeException {
    public InvalidQuantity(int value) {
        super("Quantity must be between 1 and "
            + Quantity.MAX_PER_LINE + ": " + value);
    }
}
~~~

Mã SKU cũng có thể được biểu diễn bằng kiểu riêng:

~~~java
package com.acme.shop.order.domain;

import java.util.Objects;

public record Sku(String value) {
    public Sku {
        Objects.requireNonNull(value, "SKU is required");
        if (value.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
    }
}
~~~

OrderLine nhận những kiểu đã được kiểm tra:

~~~java
package com.acme.shop.order.domain;

import java.util.Objects;

public record OrderLine(Sku sku, Quantity quantity) {
    public OrderLine {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(quantity);
    }
}
~~~

Aggregate bảo vệ bất biến ở cấp đơn hàng:

~~~java
package com.acme.shop.order.domain;

import java.util.List;

public final class Order {
    private final List<OrderLine> lines;

    private Order(List<OrderLine> lines) {
        this.lines = List.copyOf(lines);
    }

    public static Order place(List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }
        return new Order(lines);
    }

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

Ở đây, quy tắc số lượng từ 1 đến 50 nằm trong Quantity; quy tắc đơn hàng phải có ít nhất một dòng nằm trong Order. Mọi adapter đều phải đi qua các kiểu và factory này khi tạo domain object. Nếu một use case khác hoặc một message consumer cũng tạo OrderLine, quy tắc vẫn được thực thi.

Không nên biến mọi điều kiện thành value object hoặc exception. Hãy tạo kiểu domain khi nó có ý nghĩa nghiệp vụ và giúp bảo vệ invariant. Với kiểm tra đơn giản ở một điểm, constructor hoặc factory method của entity có thể đủ.

### 3.4. Application: phối hợp điều kiện của ca sử dụng

Application nhận command, tạo domain object, gọi các output port và điều phối luồng thực hiện. Command không cần annotation HTTP:

~~~java
package com.acme.shop.order.application;

import java.util.List;

public record PlaceOrderCommand(List<Line> lines) {
    public PlaceOrderCommand {
        lines = List.copyOf(lines);
    }

    public record Line(String sku, int quantity) {}
}
~~~

Input port và output port được định nghĩa ở phía application:

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;

public interface PlaceOrderUseCase {
    void execute(PlaceOrderCommand command);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
~~~

Use case chuyển command thành domain object và lưu đơn hàng:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderLine;
import com.acme.shop.order.domain.Quantity;
import com.acme.shop.order.domain.Sku;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public void execute(PlaceOrderCommand command) {
        var lines = command.lines().stream()
            .map(line -> new OrderLine(
                new Sku(line.sku()),
                new Quantity(line.quantity())
            ))
            .toList();

        var order = Order.place(lines);
        orders.save(order);
    }
}
~~~

Ví dụ lược bỏ ID, giá, tồn kho và transaction để tập trung vào ranh giới validation. Trong hệ thống thực tế, application còn có thể:

- Xác định actor và kiểm tra quyền thực hiện use case.
- Tải dữ liệu qua output port để kiểm tra điều kiện phụ thuộc trạng thái hiện tại.
- Điều phối reservation, thanh toán hoặc các thao tác cần thiết.
- Chuyển lỗi từ output port thành kết quả có ý nghĩa với use case.

Application không nên kiểm tra lại mọi invariant bằng một bộ điều kiện riêng rồi để domain kiểm tra lần nữa. Hãy để domain bảo vệ invariant; application điều phối những thông tin domain không thể tự biết, như trạng thái từ repository hoặc kết quả từ dịch vụ bên ngoài.

### 3.5. Database: hàng rào toàn vẹn cuối cùng

Database bảo vệ dữ liệu khi có lỗi trong ứng dụng, script bảo trì, tiến trình khác hoặc nhiều transaction chạy đồng thời. Với PostgreSQL, có thể khai báo:

~~~sql
CREATE TABLE order_line (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 50)
);
~~~

Các ràng buộc trên bảo đảm:

- Mỗi dòng có ID.
- Dòng hàng tham chiếu đến một đơn hàng tồn tại.
- SKU và số lượng không được NULL.
- Số lượng phải lớn hơn 0.
- Số lượng mỗi dòng không vượt quá giới hạn 50 theo chính sách ví dụ.

Database không thay thế domain model. CHECK trên một dòng không tự bảo đảm aggregate Order có ít nhất một dòng hàng, bởi điều đó phụ thuộc sự tồn tại của các dòng khác. Quy tắc cấp aggregate nên được bảo vệ trong domain và transaction của use case. Nếu một invariant liên quan nhiều hàng cần được database bảo vệ tuyệt đối, phải thiết kế cơ chế phù hợp như constraint trigger hoặc transaction protocol; không giả định một CHECK thông thường giải quyết được.

Database cũng không nên trả lỗi SQL thô trực tiếp cho người dùng. Adapter persistence cần nhận diện constraint có ý nghĩa và chuyển thành lỗi application phù hợp.

Trong ví dụ này, Quantity.MAX_PER_LINE là hằng số chính sách được domain sở hữu; annotation @Max của request DTO tham chiếu trực tiếp hằng số đó. Frontend có thể nhận giới hạn từ API schema được sinh ra nếu công cụ hỗ trợ, hoặc được kiểm tra bằng contract test. Migration SQL vẫn phải ghi giới hạn 50 vì database không đọc hằng số Java; integration test cần xác minh constraint trong schema khớp với giá trị domain. Khi thay đổi giới hạn, cập nhật migration và các contract liên quan trong cùng thay đổi.

## 4. Tránh lệch giữa kiểm tra trùng lặp và ràng buộc database

Một ví dụ quan trọng là email phải duy nhất. Application có thể hỏi repository xem email đã tồn tại để trả thông báo thân thiện:

~~~java
if (customers.existsByEmail(email)) {
    throw new EmailAlreadyRegistered();
}
customers.save(customer);
~~~

Nhưng kiểm tra trước khi lưu không bảo đảm duy nhất khi có request đồng thời:

~~~text
Request A: kiểm tra email -> chưa tồn tại
Request B: kiểm tra email -> chưa tồn tại
Request A: insert thành công
Request B: insert cùng email
~~~

Cả hai request đều có thể vượt qua bước kiểm tra trước khi một request ghi dữ liệu. Vì vậy database cần unique constraint trên giá trị email đã chuẩn hóa:

~~~sql
ALTER TABLE customer
    ALTER COLUMN normalized_email SET NOT NULL;

CREATE UNIQUE INDEX uq_customer_normalized_email
    ON customer (normalized_email);
~~~

Nếu email là bắt buộc, migration cần xử lý các giá trị NULL hiện có rồi đặt cột normalized_email thành NOT NULL trước khi tạo unique index; unique index không ngăn nhiều hàng có giá trị NULL trong PostgreSQL.

Application pre-check giúp phản hồi sớm; unique index là hàng rào quyết định cuối cùng khi ghi đồng thời. Adapter persistence bắt lỗi vi phạm constraint này và ánh xạ thành lỗi EmailAlreadyRegistered hoặc kết quả conflict phù hợp. Không phụ thuộc vào việc so sánh chuỗi thông báo lỗi database; hãy nhận diện constraint hoặc mã lỗi cụ thể của driver/database.

Việc chuẩn hóa phải thống nhất. Nếu nghiệp vụ coi email không phân biệt chữ hoa chữ thường, hãy xác định quy tắc chuẩn hóa tại value object hoặc domain service, lưu giá trị canonical, và tạo unique constraint trên chính giá trị đó. Không để UI tự lowercase theo một quy tắc, application trim theo quy tắc khác và database so sánh theo collation không được kiểm soát.

## 5. Quy tắc đặt validation để tránh trùng lặp không cần thiết

Một ma trận quyết định giúp xác định nơi sở hữu:

| Câu hỏi | Nơi xử lý chính | Lớp khác có thể làm gì? |
|---|---|---|
| Request có đúng cấu trúc JSON và kiểu trường không? | Adapter | UI hỗ trợ nhập đúng; contract test xác minh schema |
| Người dùng có thể sửa lỗi ngay khi nhập không? | UI | Server vẫn xác thực lại dữ liệu không đáng tin cậy |
| Quantity có nằm trong khoảng 1..50 không? | Domain Quantity | UI và adapter có thể phản hồi sớm; DB CHECK bảo vệ lưu trữ |
| Đơn hàng có thể không có dòng nào không? | Domain Order | UI có thể chặn submit; transaction bảo đảm luồng ghi đúng |
| Email đã được đăng ký chưa? | Application phối hợp repository; DB unique constraint bảo đảm đồng thời | UI có thể hiển thị gợi ý nhưng không quyết định cuối cùng |
| Actor có quyền hủy đơn không? | Use case/policy phía server | UI ẩn thao tác để hỗ trợ UX; không thay authorization |
| Dữ liệu từ message ngoài có đúng schema không? | Adapter tích hợp | Domain tiếp tục bảo vệ invariant khi tạo object |

Hãy dùng các nguyên tắc sau:

1. **Một chủ sở hữu cho mỗi quy tắc nghiệp vụ.** Ghi rõ invariant thuộc entity/value object/policy nào. Những lớp khác chỉ phản ánh hoặc bảo vệ nó theo vai trò riêng.
2. **Không đưa framework vào domain để tái sử dụng annotation.** DTO có thể dùng Bean Validation; domain dùng constructor, factory method và kiểu domain thuần Java.
3. **Không xem validation phía client là tin cậy.** Mọi request, message và lệnh quản trị đều có thể được tạo ngoài UI.
4. **Để database bảo vệ điều kiện mà database có thể bảo đảm.** Unique, foreign key, NOT NULL và CHECK rất hữu ích; chúng bổ sung cho domain.
5. **Không kiểm tra một điều kiện bằng nhiều thuật toán khác nhau.** Nếu cần phản hồi sớm ở nhiều nơi, hãy dùng cùng một hợp đồng hoặc kiểm thử tính tương đương để phát hiện drift.
6. **Không để application trở thành bản sao domain.** Application điều phối trạng thái bên ngoài và quyền truy cập; domain giữ quy tắc cốt lõi.

Với các giới hạn kỹ thuật như kích thước request tối đa, giới hạn upload hoặc số phần tử tối đa để chống lạm dụng, adapter có thể áp dụng giới hạn riêng. Không phải mọi giới hạn kỹ thuật đều là invariant nghiệp vụ và cần đưa vào domain.

## 6. Trả lỗi validation qua các boundary

Lỗi cần có ý nghĩa ổn định để adapter trình bày theo cách phù hợp. Một lỗi application có thể mang mã, trường liên quan và thông tin an toàn:

~~~java
public record ValidationIssue(
    String code,
    String field,
    String messageKey
) {}
~~~

Ví dụ mã lỗi:

| Mã lỗi | Ý nghĩa | REST có thể trả | UI có thể hiển thị |
|---|---|---|---|
| REQUEST_FIELD_REQUIRED | Thiếu trường theo contract | 400 | Báo trường bắt buộc |
| QUANTITY_OUT_OF_RANGE | Quantity nằm ngoài khoảng 1..50 | 422 hoặc mã đã quy ước | Báo số lượng không hợp lệ |
| ORDER_EMPTY | Đơn không có dòng hàng | 422 | Yêu cầu thêm sản phẩm |
| EMAIL_ALREADY_REGISTERED | Xung đột duy nhất | 409 | Gợi ý đăng nhập hoặc dùng email khác |
| ORDER_NOT_CANCELLABLE | Trạng thái không cho phép hủy | 409 | Giải thích không thể hủy |

Mã HTTP là một lựa chọn của hợp đồng API; điều quan trọng là công bố nhất quán và không để domain phụ thuộc vào HTTP status. Một lỗi domain như InvalidQuantity có thể được application chuyển thành lỗi use case có mã ổn định, sau đó REST adapter ánh xạ sang response và UI adapter ánh xạ sang thông báo.

Không trả stack trace, SQL, tên bảng hoặc chi tiết nội bộ của hệ thống cho người dùng. Có thể ghi chi tiết kỹ thuật vào log với correlation ID để điều tra. Tránh bắt mọi exception rồi trả cùng một lỗi 400: lỗi validation, xung đột nghiệp vụ và lỗi hệ thống cần được phân loại đúng.

## 7. Kiểm thử để phát hiện validation bị lệch

| Phạm vi | Loại test | Điều cần xác minh |
|---|---|---|
| Domain | Unit test | Value object và aggregate không nhận trạng thái vi phạm invariant |
| Application | Unit test với fake port | Quyền, điều kiện use case và cách xử lý kết quả từ output port |
| Adapter đầu vào | MVC/controller test | Annotation, mapping và lỗi request được chuyển đúng |
| Persistence | Integration test | CHECK, UNIQUE, FK và mapping lỗi constraint hoạt động |
| Contract | Schema/contract test | OpenAPI hoặc JSON Schema khớp với DTO và tài liệu API |
| Toàn hệ thống | Integration test có chọn lọc | Các boundary được lắp ghép đúng và lỗi được trình bày nhất quán |

Ví dụ test domain:

~~~java
@Test
void quantityMustBeWithinAllowedRange() {
    assertThrows(
        InvalidQuantity.class,
        () -> new Quantity(0)
    );
    assertThrows(
        InvalidQuantity.class,
        () -> new Quantity(51)
    );
}
~~~

Ví dụ test adapter bảo đảm request có quantity bằng 0 bị từ chối trước khi gọi use case:

~~~java
@Test
void rejectsNonPositiveQuantityAtHttpBoundary() throws Exception {
    mockMvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"lines":[{"sku":"SKU-1","quantity":0}]}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(placeOrderUseCase);
}
~~~

Thêm trường hợp quantity bằng 51 để xác minh giới hạn trên của contract cũng được thực thi ở adapter.

Test database cần thử insert dữ liệu vi phạm CHECK hoặc UNIQUE trực tiếp qua JDBC/repository, để chứng minh ràng buộc thực sự tồn tại trong schema được migrate. Chỉ kiểm tra annotation hoặc file migration không đủ chứng minh database đã áp dụng constraint.

Với quy tắc được phản ánh ở nhiều lớp, hãy tạo test đối chiếu. Ví dụ, các giá trị hợp lệ/không hợp lệ trong contract request cần tạo cùng kết quả như adapter mong đợi; các trường hợp domain cần từ chối phải không thể đi qua bất kỳ use case nào. Không cần buộc UI và domain dùng cùng thư viện validation; cần chứng minh chúng cùng hiểu một hợp đồng và domain vẫn là nơi bảo vệ invariant.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ kiểm tra ở JavaScript hoặc HTML | Gọi API trực tiếp có thể bỏ qua validation | Xác thực ở server và domain |
| Dồn mọi kiểm tra vào controller | Use case từ CLI/message có thể bỏ qua quy tắc | Đưa invariant vào domain, điều kiện use case vào application |
| Gắn annotation framework lên entity domain | Chính sách phụ thuộc framework | Dùng value object, constructor và factory method |
| Sao chép giới hạn vào nhiều nơi mà không kiểm soát | Mỗi lớp dần có một giá trị khác nhau | Xác định nguồn sở hữu và kiểm thử contract |
| Chỉ pre-check email trước khi insert | Race condition tạo dữ liệu trùng | Dùng unique constraint và xử lý conflict |
| Chỉ dựa vào database constraint | Người dùng nhận lỗi kỹ thuật khó hiểu; use case không có phản hồi sớm | Kiểm tra ở domain/application và ánh xạ lỗi persistence |
| Bắt mọi exception thành lỗi validation | Che giấu lỗi lập trình hoặc lỗi hạ tầng | Phân loại lỗi và giữ nguyên lỗi hệ thống |
| Dùng một thông báo lỗi cho mọi trường hợp | UI khó chỉ đúng vị trí cần sửa | Dùng mã lỗi và field path ổn định |

Một dấu hiệu cảnh báo khác là domain entity có thể được tạo trực tiếp từ dữ liệu request hoặc ORM mà không đi qua constructor/factory bảo vệ invariant. Hãy kiểm tra mọi đường tạo object, bao gồm mapper, deserialization và cơ chế khôi phục dữ liệu.

## 9. Lộ trình rà soát validation trong hệ thống hiện hữu

1. Chọn một luồng nghiệp vụ và liệt kê các quy tắc đang được kiểm tra ở UI, controller, service, entity và database.
2. Phân loại từng quy tắc: cấu trúc giao thức, invariant domain, điều kiện use case, bảo mật hay toàn vẹn lưu trữ.
3. Chỉ định một chủ sở hữu cho từng quy tắc và viết rõ ý nghĩa, giá trị biên, hành vi khi lỗi.
4. Đưa invariant vào domain; giữ kiểm tra cấu trúc ở adapter; chuyển các quyết định cần dữ liệu bên ngoài vào application.
5. Bổ sung hoặc sửa constraint database cho những điều kiện toàn vẹn có thể biểu diễn ở mức lưu trữ.
6. Chuẩn hóa mã lỗi và cách adapter ánh xạ lỗi sang giao thức hoặc giao diện.
7. Viết unit test, adapter test, integration test và contract test cho các trường hợp biên.
8. Xóa các bản kiểm tra cũ chỉ sau khi xác minh chúng không còn là hàng rào duy nhất bảo vệ một quy tắc.

Khi thay đổi một quy tắc nghiệp vụ, hãy cập nhật nơi sở hữu trước, sau đó cập nhật các hợp đồng phản ánh nó và các constraint cần thiết. Ví dụ, tăng giới hạn số lượng tối đa không nên chỉ sửa thuộc tính max ở UI. Cần xem lại invariant domain, API contract, migration nếu có constraint tương ứng và các test giá trị biên.

## 10. Checklist review

- [ ] Mỗi validation có loại rõ ràng: giao thức, UX, domain, use case, bảo mật hoặc lưu trữ.
- [ ] Domain tự bảo vệ mọi invariant quan trọng.
- [ ] Application điều phối điều kiện phụ thuộc trạng thái bên ngoài và quyền thực hiện use case.
- [ ] Adapter kiểm tra cấu trúc request và ánh xạ lỗi mà không chứa chính sách nghiệp vụ.
- [ ] UI chỉ hỗ trợ phản hồi sớm; server không tin dữ liệu từ client.
- [ ] Database có constraint cho tính toàn vẹn và tính duy nhất cần được bảo đảm khi ghi đồng thời.
- [ ] Lỗi constraint được chuyển thành mã lỗi có ý nghĩa, không lộ chi tiết database.
- [ ] Hợp đồng API và validation ở client được kiểm thử để tránh drift.
- [ ] Có test cho giá trị biên, dữ liệu null/thiếu, trạng thái sai và race condition quan trọng.
- [ ] Không có đường tạo domain object nào bỏ qua constructor hoặc factory bảo vệ invariant.

## 11. Bài tập vận dụng

Một hệ thống bán hàng cho phép đặt đơn qua web và REST API. Hiện tại web giới hạn số lượng mỗi dòng từ 1 đến 50, REST API chỉ kiểm tra số lượng lớn hơn 0, domain chưa có Quantity value object và database chỉ khai báo cột quantity là INTEGER NOT NULL. Hai request đồng thời cũng có thể tạo hai khách hàng với cùng email.

Hãy đề xuất kế hoạch sửa theo Clean Architecture.

Trong bài làm:

1. Phân loại từng kiểm tra hiện tại và xác định nơi sở hữu quy tắc số lượng hợp lệ.
2. Chỉ ra phần validation nào nên nằm ở UI, request DTO, domain và database.
3. Đề xuất cách bảo vệ giới hạn số lượng tối đa để web và REST không thể áp dụng hai giá trị khác nhau.
4. Giải thích vì sao kiểm tra email tồn tại trong application chưa đủ và đề xuất constraint database phù hợp.
5. Mô tả cách adapter persistence chuyển unique violation thành lỗi nghiệp vụ/API an toàn.
6. Đề xuất test domain, controller, contract và integration test để chứng minh các boundary nhất quán.

Thiết kế tốt phải chỉ rõ chủ sở hữu của từng quy tắc, cách các lớp khác phản ánh quy tắc đó và hàng rào cuối cùng bảo vệ dữ liệu khi có request không đáng tin cậy hoặc thao tác đồng thời.
