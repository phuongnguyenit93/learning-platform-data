# Phân biệt Clean Architecture với MVC và cách phối hợp ở tầng giao diện

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt MVC là mẫu tổ chức giao diện với Clean Architecture là cách tổ chức phụ thuộc toàn hệ thống.
- Đặt MVC controller ở inbound adapter và view/presenter ở ranh giới hiển thị.
- Gọi use case qua input port, rồi ánh xạ kết quả thành ViewModel hoặc response DTO.
- Tránh đưa entity, repository và quy tắc nghiệp vụ vào controller/view.
- Kiểm thử riêng use case và MVC adapter.

## 1. Hai khái niệm giải quyết hai phạm vi khác nhau

**MVC (Model–View–Controller)** tổ chức tương tác giao diện:

- **Model:** dữ liệu/trạng thái mà giao diện cần trình bày. Tùy framework, từ “Model” có thể chỉ domain object, application data hoặc ViewModel.
- **View:** hiển thị HTML, template hoặc giao diện.
- **Controller:** nhận input từ người dùng, điều phối hành động và chọn dữ liệu/view trả về.

**Clean Architecture** tổ chức toàn bộ hệ thống theo ranh giới và hướng phụ thuộc:

- Entity/domain chứa quy tắc nghiệp vụ cốt lõi.
- Use case điều phối một mục tiêu nghiệp vụ.
- Interface adapter chuyển đổi giữa framework và hợp đồng bên trong.
- Framework/driver là chi tiết ở vòng ngoài.

Vì vậy, MVC và Clean Architecture **không phải hai lựa chọn loại trừ nhau**. Một ứng dụng có thể dùng Spring MVC, ASP.NET MVC hoặc một MVC framework khác ở vòng ngoài, trong khi controller gọi use case qua input port. View nhận ViewModel được tạo ở adapter/presenter.

| Câu hỏi | MVC trả lời | Clean Architecture trả lời |
| --- | --- | --- |
| Ai nhận thao tác từ người dùng? | Controller | Inbound adapter/controller |
| Dữ liệu nào đưa cho giao diện? | Model/ViewModel | Response model/ViewModel do adapter ánh xạ |
| Quy tắc đặt hàng, hoàn tiền nằm ở đâu? | Không được quyết định chỉ bởi MVC | Entity/use case |
| Use case có phụ thuộc Spring MVC không? | MVC không quy định | Không; dependency hướng vào trong |
| Có thể đổi giao diện mà giữ nghiệp vụ không? | MVC tự nó không bảo đảm | Ranh giới use case/port giúp đạt điều đó |

Điểm dễ nhầm: **Model trong MVC không đồng nghĩa với Entity trong Clean Architecture.** Không nên mặc định đưa JPA entity hoặc domain aggregate thẳng vào template hay JSON response.

## 2. Luồng phối hợp ở tầng giao diện

Ví dụ người dùng mở trang chi tiết đơn hàng:

~~~mermaid
flowchart LR
    B["Browser"] --> C["MVC Controller"]
    C --> I["GetOrder input port"]
    I --> U["GetOrder use case"]
    U --> P["OrderReader output port"]
    P --> D[("Database adapter")]
    U --> R["Application result"]
    R --> C
    C --> V["ViewModel / Presenter"]
    V --> H["MVC View"]
    H --> B
~~~

1. MVC controller nhận route, query/path parameter và identity đã xác thực.
2. Controller chuyển input thành request model của application.
3. Use case áp dụng chính sách và gọi output port để đọc dữ liệu.
4. Use case trả kết quả thuộc application, không trả ModelAndView, HttpServletRequest hoặc ResponseEntity.
5. Controller/presenter ánh xạ kết quả sang ViewModel hoặc response DTO.
6. MVC view render dữ liệu.

Controller là adapter của giao diện. Nó có thể điều phối request/response, nhưng không nên tự truy vấn database, tính quyền nghiệp vụ hoặc thực hiện quy tắc trạng thái.

## 3. Hợp đồng use case độc lập MVC

Ví dụ dùng Java 17. Application định nghĩa input port, query, output result và output port đọc đơn hàng:

~~~java
// application/GetOrderInputPort.java
package example.application;

public interface GetOrderInputPort {
    GetOrderResult execute(GetOrderQuery query);
}

// application/GetOrderQuery.java
package example.application;

public record GetOrderQuery(
    String actorId, String tenantId, String orderId
) {}

// application/OrderReader.java
package example.application;

import java.util.Optional;

public interface OrderReader {
    Optional<OrderSnapshot> find(String tenantId, String orderId);
}

// application/OrderSnapshot.java
package example.application;

public record OrderSnapshot(
    String id, String tenantId, String ownerId,
    String customerName, long totalMinor,
    String currency, String status
) {}

// application/OrderAccessPolicy.java
package example.application;

public interface OrderAccessPolicy {
    boolean canRead(String actorId, OrderSnapshot order);
}

// application/OrderDetails.java
package example.application;

public record OrderDetails(
    String id, String customerName, long totalMinor,
    String currency, String status
) {}

// application/GetOrderResult.java
package example.application;

public sealed interface GetOrderResult
    permits GetOrderResult.Found, GetOrderResult.NotFound,
            GetOrderResult.Forbidden {
    record Found(OrderDetails order) implements GetOrderResult {}
    record NotFound() implements GetOrderResult {}
    record Forbidden() implements GetOrderResult {}
}
~~~

Use case không biết trang HTML, tên template, session MVC hoặc status HTTP:

~~~java
// application/GetOrderUseCase.java
package example.application;

import java.util.Objects;

public final class GetOrderUseCase implements GetOrderInputPort {
    private final OrderReader orders;
    private final OrderAccessPolicy access;

    public GetOrderUseCase(OrderReader orders, OrderAccessPolicy access) {
        this.orders = Objects.requireNonNull(orders);
        this.access = Objects.requireNonNull(access);
    }

    @Override
    public GetOrderResult execute(GetOrderQuery query) {
        var found = orders.find(query.tenantId(), query.orderId());
        if (found.isEmpty()) return new GetOrderResult.NotFound();

        var order = found.orElseThrow();
        if (!order.tenantId().equals(query.tenantId())) {
            return new GetOrderResult.NotFound();
        }
        if (!access.canRead(query.actorId(), order)) {
            return new GetOrderResult.Forbidden();
        }
        return new GetOrderResult.Found(new OrderDetails(
            order.id(), order.customerName(), order.totalMinor(),
            order.currency(), order.status()
        ));
    }
}
~~~

Trong ví dụ, actorId và tenantId đến từ identity đã xác thực do adapter ánh xạ, không lấy từ tham số do người dùng tự khai. Use case gọi OrderAccessPolicy trước khi trả dữ liệu; tenant-scoped query không thay thế toàn bộ authorization. Nếu quyền owner/editor là invariant của aggregate, đặt phép kiểm tra ngay trong domain; policy port phù hợp khi quyết định cần grants hoặc dữ liệu từ hệ thống bên ngoài.

## 4. MVC controller chuyển đổi request và kết quả

Controller nhận Principal, chuyển thành context tin cậy, gọi input port và tạo dữ liệu dành riêng cho view:

~~~java
// adapter/web/OrderPageModel.java
package example.adapter.web;

public record OrderPageModel(
    String orderNumber, String customer,
    String totalText, String statusText
) {}

// adapter/web/AuthenticatedActorMapper.java
package example.adapter.web;

import example.application.ActorContext;
import java.security.Principal;

public interface AuthenticatedActorMapper {
    ActorContext from(Principal verifiedPrincipal);
}

// application/ActorContext.java
package example.application;

public record ActorContext(String actorId, String tenantId) {}
~~~

~~~java
// adapter/web/OrderController.java
package example.adapter.web;

import example.application.*;
import java.security.Principal;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.ModelAndView;

@Controller
@RequestMapping("/orders")
public final class OrderController {
    private final GetOrderInputPort getOrder;
    private final AuthenticatedActorMapper actors;

    public OrderController(
        GetOrderInputPort getOrder, AuthenticatedActorMapper actors
    ) {
        this.getOrder = getOrder;
        this.actors = actors;
    }

    @GetMapping("/{id}")
    public ModelAndView show(
        @PathVariable String id, Principal principal
    ) {
        if (principal == null) {
            return new ModelAndView("errors/unauthorized");
        }
        ActorContext actor = actors.from(principal);
        GetOrderResult result = getOrder.execute(
            new GetOrderQuery(actor.actorId(), actor.tenantId(), id)
        );

        if (result instanceof GetOrderResult.NotFound) {
            return new ModelAndView("errors/not-found");
        }
        if (result instanceof GetOrderResult.Forbidden) {
            return new ModelAndView("errors/forbidden");
        }

        var details = ((GetOrderResult.Found) result).order();
        var page = new OrderPageModel(
            details.id(),
            details.customerName(),
            formatMoney(details.totalMinor(), details.currency()),
            displayStatus(details.status())
        );
        return new ModelAndView("orders/detail", "order", page);
    }

    private String formatMoney(long minor, String currency) {
        return currency + " " + minor; // Rút gọn; production dùng Money formatter.
    }

    private String displayStatus(String status) {
        return switch (status) {
            case "PLACED" -> "Đã đặt";
            case "SHIPPED" -> "Đang giao";
            case "CANCELLED" -> "Đã hủy";
            default -> "Đang xử lý";
        };
    }
}
~~~

OrderPageModel là Model/ViewModel của MVC, chỉ chứa dữ liệu đã định dạng cho màn hình. OrderDetails là response model của application, có thể được dùng bởi nhiều adapter. Controller chịu trách nhiệm chuyển đổi giữa hai loại này; use case không import Spring.

Nếu dùng REST thay cho server-side view, adapter vẫn gọi cùng input port nhưng ánh xạ GetOrderResult sang response DTO và HTTP status. Chỉ lớp adapter mới cần ResponseEntity.

Với giao diện phức tạp, có thể tách presenter thành class riêng để chuyển GetOrderResult thành OrderPageModel; controller khi đó chủ yếu nhận request, gọi input port và trả view. Dù gộp hay tách presenter, việc định dạng và chọn template vẫn ở vòng ngoài.

## 5. Những cách phối hợp sai thường gặp

| Cách làm | Vấn đề | Cách tổ chức phù hợp |
| --- | --- | --- |
| Controller gọi JpaRepository trực tiếp | Bỏ qua use case, policy và output port | Controller gọi input port; use case gọi repository port |
| Controller tính giảm giá/quyền truy cập | Quy tắc nghiệp vụ bị gắn với HTTP/MVC | Chuyển policy vào domain/use case |
| Trả JPA entity trực tiếp cho View/JSON | Rò schema persistence, lazy loading, coupling | Ánh xạ sang application result rồi ViewModel/DTO |
| Use case trả ModelAndView | Application phụ thuộc MVC framework | Trả result/response model thuần |
| Đặt toàn bộ nghiệp vụ trong MVC Model | Model trở thành lớp gom mọi thứ | Tách entity, use case, persistence model và view model |
| Tạo một controller cho mỗi thao tác nhưng không có input boundary | Khó gọi lại từ CLI/message/job | Định nghĩa input port theo mục tiêu nghiệp vụ |

MVC controller có thể kiểm tra input định dạng (ví dụ path parameter rỗng hoặc cú pháp sai) và authentication ở adapter. Nhưng quy tắc như “chỉ chủ đơn hàng hoặc nhân viên hỗ trợ được hủy đơn trong trạng thái cho phép” thuộc application/domain để mọi adapter cùng tuân thủ.

## 6. Kiểm thử use case không cần MVC

Unit test gọi input port với fake OrderReader. Test tập trung vào kết quả application:

~~~java
import example.application.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderUseCaseTest {
    @Test
    void returnsOrderDetailsForTenantScopedOrder() {
        OrderReader fake = (tenant, id) -> {
            assertEquals("tenant-7", tenant);
            assertEquals("order-42", id);
            return Optional.of(new OrderSnapshot(
                id, "tenant-7", "user-1", "Lan",
                125000, "VND", "PLACED"
            ));
        };
        GetOrderInputPort input = new GetOrderUseCase(
            fake, (actorId, order) -> actorId.equals(order.ownerId())
        );

        var result = input.execute(
            new GetOrderQuery("user-1", "tenant-7", "order-42")
        );

        assertEquals(
            new GetOrderResult.Found(
                new OrderDetails(
                    "order-42", "Lan", 125000, "VND", "PLACED"
                )
            ),
            result
        );
    }

    @Test
    void returnsNotFoundWhenReaderHasNoOrder() {
        GetOrderInputPort input = new GetOrderUseCase(
            (tenant, id) -> Optional.empty(), (actor, order) -> true
        );

        assertEquals(
            new GetOrderResult.NotFound(),
            input.execute(new GetOrderQuery("user-1", "tenant-7", "missing"))
        );
    }

    @Test
    void returnsForbiddenWhenPolicyDeniesAccess() {
        OrderReader fake = (tenant, id) -> Optional.of(
            new OrderSnapshot(
                id, tenant, "owner-1", "Lan", 125000, "VND", "PLACED"
            )
        );
        GetOrderInputPort input = new GetOrderUseCase(
            fake, (actorId, order) -> false
        );

        assertEquals(
            new GetOrderResult.Forbidden(),
            input.execute(new GetOrderQuery("user-2", "tenant-7", "order-42"))
        );
    }
}
~~~

Test này không khởi động Spring, không cần mock MVC và không biết view tên gì. Nó bảo vệ hành vi use case qua đúng input port.

## 7. Kiểm thử MVC adapter riêng

Adapter test xác minh route, principal mapping, tên view và ViewModel. Ví dụ dùng Spring MockMvc standalone; GetOrderInputPort được thay bằng stub:

~~~java
import example.application.*;
import example.adapter.web.*;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrderControllerTest {
    @Test
    void mapsApplicationResultToMvcViewModel() throws Exception {
        GetOrderInputPort stub = query -> {
            if (!query.tenantId().equals("tenant-7")) {
                return new GetOrderResult.NotFound();
            }
            return new GetOrderResult.Found(new OrderDetails(
                "order-42", "Lan", 125000, "VND", "PLACED"
            ));
        };
        AuthenticatedActorMapper actors = principal ->
            new ActorContext("user-1", "tenant-7");
        MockMvc mvc = standaloneSetup(
            new OrderController(stub, actors)
        ).build();

        mvc.perform(get("/orders/order-42")
                .principal(() -> "verified-user"))
            .andExpect(status().isOk())
            .andExpect(view().name("orders/detail"))
            .andExpect(model().attribute(
                "order",
                new OrderPageModel(
                    "order-42", "Lan", "VND 125000", "Đã đặt"
                )
            ));
    }

    @Test
    void mapsMissingOrderToNotFoundView() throws Exception {
        GetOrderInputPort stub = query -> new GetOrderResult.NotFound();
        AuthenticatedActorMapper actors = principal ->
            new ActorContext("user-1", "tenant-7");
        MockMvc mvc = standaloneSetup(
            new OrderController(stub, actors)
        ).build();

        mvc.perform(get("/orders/missing")
                .principal(() -> "verified-user"))
            .andExpect(status().isOk())
            .andExpect(view().name("errors/not-found"));
    }

    @Test
    void mapsForbiddenResultToForbiddenView() throws Exception {
        GetOrderInputPort stub = query -> new GetOrderResult.Forbidden();
        AuthenticatedActorMapper actors = principal ->
            new ActorContext("user-2", "tenant-7");
        MockMvc mvc = standaloneSetup(
            new OrderController(stub, actors)
        ).build();

        mvc.perform(get("/orders/order-42")
                .principal(() -> "verified-user"))
            .andExpect(status().isOk())
            .andExpect(view().name("errors/forbidden"));
    }
}
~~~

Đây là adapter test: nó kiểm tra mapping HTTP/MVC, không kiểm tra SQL. Test riêng nhánh không tìm thấy để xác nhận template errors/not-found; test authentication/security filter ở lớp web security tương ứng. Không nên dùng stub này để tuyên bố authorization nghiệp vụ đã được kiểm thử — điều đó cần unit test use case/policy.

## 8. Phân chia test theo ranh giới

| Test | Chứng minh | Không chứng minh |
| --- | --- | --- |
| Use case unit | Policy, kết quả application, output port được gọi đúng | Mapping URL, template, SQL |
| MVC adapter test | Route, request mapping, principal-to-context, ViewModel/view | Transaction database |
| Repository integration | SQL, mapping, transaction và tenant scope | Quy tắc giao diện |
| End-to-end | Luồng trình duyệt đến persistence trong môi trường tích hợp | Mọi nhánh nghiệp vụ hoặc mọi lỗi provider |

Không cần biến mọi test use case thành @SpringBootTest. Dùng test nhỏ theo từng ranh giới; chỉ thêm test tích hợp toàn ứng dụng cho các luồng quan trọng cần xác minh wiring.

## 9. Checklist review

- [ ] MVC chỉ xử lý giao tiếp, điều hướng và ánh xạ dữ liệu giao diện.
- [ ] Controller gọi input port, không gọi repository trực tiếp.
- [ ] Use case/domain không import MVC hoặc web framework.
- [ ] Application result không chứa ModelAndView, HttpServletRequest hay JPA entity.
- [ ] View nhận ViewModel/DTO dành cho hiển thị.
- [ ] Authentication context được ánh xạ từ identity đã xác thực; không tin tenant từ request body.
- [ ] Policy tài nguyên nằm ở use case/domain, dùng chung cho HTTP, CLI và message.
- [ ] Có unit test use case và adapter test riêng.

## Ghi nhớ

**MVC tổ chức cách người dùng tương tác; Clean Architecture bảo vệ hướng phụ thuộc và vị trí của chính sách nghiệp vụ.** Dùng MVC ở vòng ngoài: controller chuyển request thành lệnh/query cho input port, use case trả kết quả application, presenter/controller ánh xạ thành ViewModel rồi view render.

Giữ Model/ViewModel của MVC tách khỏi entity và persistence model. Khi giao diện đổi từ server-side MVC sang REST hoặc CLI, use case vẫn giữ nguyên vì nó không phụ thuộc controller, template hay HTTP.
