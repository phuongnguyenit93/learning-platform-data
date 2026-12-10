# Kiểm tra mức bao phủ hành vi và hợp đồng bằng các lớp kiểm thử phù hợp

Một hệ thống có thể đạt 90% line coverage nhưng vẫn xử lý sai quy tắc nghiệp vụ, trả response không tương thích hoặc phụ thuộc ngược vào framework. Vì vậy, review kiến trúc cần xem xét **hành vi nào đã được kiểm chứng, hợp đồng nào được bảo vệ và mỗi kiểm tra đang chạy ở lớp phù hợp hay chưa**.

Trong Clean Architecture, mỗi lớp có trách nhiệm kiểm thử khác nhau: domain tests bảo vệ invariant; application tests xác minh use case qua port; adapter integration tests kiểm tra database hoặc dịch vụ ngoài; contract tests bảo vệ API/message/port semantics; architecture tests bảo vệ hướng phụ thuộc; end-to-end tests xác minh một số hành trình quan trọng xuyên hệ thống.

Bài thuộc chương **Review kiến trúc** của module Clean Architecture. Mục tiêu là lập ma trận bao phủ từ yêu cầu đến test, chọn đúng loại test cho từng rủi ro, đọc các khoảng trống và tránh dùng một con số coverage để kết luận chất lượng.

## 1. Phân biệt bao phủ hành vi và bao phủ hợp đồng

**Bao phủ hành vi** trả lời: các kết quả nghiệp vụ, trạng thái, quy tắc hợp lệ và trường hợp lỗi quan trọng đã được kiểm tra chưa?

Ví dụ với use case đặt hàng:

- Đơn hợp lệ được tạo với tổng tiền chính xác.
- Đơn không có dòng hàng bị từ chối.
- Số lượng bằng 0 hoặc giá âm không được chấp nhận.
- Gửi lại cùng command không tạo đơn trùng nếu contract yêu cầu idempotency.
- Lỗi lưu dữ liệu không được báo thành công.

**Bao phủ hợp đồng** trả lời: các thành phần có tuân thủ đúng giao diện và semantics mà thành phần khác dựa vào không?

Hợp đồng có thể là:

- Input/output port giữa application và adapter.
- HTTP API: route, status code, field, validation và error format.
- Event/message: schema, version, key và semantics.
- Persistence: save/find, transaction, uniqueness và not found.
- Quy tắc kiến trúc: domain/application không phụ thuộc adapter hoặc framework.

Một hành vi có thể đúng trong unit test nhưng contract API vẫn sai. Ngược lại, hai class có thể cùng compile với interface nhưng adapter vẫn sai semantics, ví dụ phương thức lưu trả về trước khi transaction commit hoặc truy vấn tìm kiếm bỏ sót bản ghi.

## 2. Lập ma trận bao phủ trước khi chọn test

Đừng bắt đầu bằng câu hỏi “cần bao nhiêu test?”. Hãy liệt kê hành vi và hợp đồng có rủi ro, sau đó gắn mỗi mục với lớp kiểm thử phù hợp.

Ví dụ module Order:

| Yêu cầu/rủi ro | Hợp đồng liên quan | Lớp test phù hợp | Bằng chứng mong đợi |
| --- | --- | --- | --- |
| Đơn phải có ít nhất một dòng hàng | Invariant của `Order` | Domain unit test | Từ chối danh sách rỗng |
| Tổng tiền tính từ quantity và unit price | Quy tắc domain | Domain unit test | Kết quả chính xác, không dùng floating point |
| Use case lưu đơn hợp lệ | Output port `OrderStore` | Application unit test | Lưu đúng aggregate và trả đúng ID |
| Repository lưu rồi đọc lại được | Persistence port/schema | Adapter integration/contract test | Round-trip qua database thật |
| API cũ vẫn trả `orderId` và status như đã công bố | HTTP contract | API/provider contract test | Response tương thích với consumer |
| Event `OrderPlaced` có schema tương thích | Message contract | Consumer/provider contract test | Consumer đọc được payload được phát hành |
| Domain không import JPA/Spring | Dependency Rule | Architecture test | Build thất bại khi có dependency sai |
| Khách hàng đặt hàng qua HTTP | Hành trình xuyên hệ thống | E2E test chọn lọc | Request tạo được đơn và nhận response đúng |

Ma trận này giúp phát hiện những vùng không có bằng chứng. Nó cũng tránh lặp lại nhiều test cùng xác minh một chi tiết implementation trong khi một hợp đồng quan trọng chưa được kiểm tra.

## 3. Domain unit tests bảo vệ invariant

Domain nên kiểm tra được mà không khởi động web framework, ORM hoặc database. Test tập trung vào kết quả nghiệp vụ, giá trị biên và chuyển trạng thái.

Ví dụ, đặt hàng yêu cầu có ít nhất một dòng hàng; số lượng phải dương; đơn giá không âm.

`OrderLine.java`:

```java
package com.example.orders.domain;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(
        String sku, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(unitPrice);
        if (sku.isBlank() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("INVALID_ORDER_LINE");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
```

`Order.java`:

```java
package com.example.orders.domain;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record Order(
        UUID id, String customerId, List<OrderLine> lines) {
    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(customerId);
        lines = List.copyOf(lines);
        if (customerId.isBlank() || lines.isEmpty()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

Đặt test trong cùng package domain để kiểm tra public behavior của model:

```java
package com.example.orders.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {
    private static final UUID ORDER_ID =
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");

    @Test
    void calculatesTotalFromValidatedLines() {
        var order = new Order(
                ORDER_ID,
                "customer-7",
                List.of(
                        new OrderLine("keyboard", 2, new BigDecimal("25.00")),
                        new OrderLine("mouse", 1, new BigDecimal("10.00"))));

        assertEquals(new BigDecimal("60.00"), order.total());
    }

    @Test
    void rejectsOrderWithoutLines() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Order(ORDER_ID, "customer-7", List.of()));
    }

    @Test
    void rejectsZeroQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new OrderLine("keyboard", 0, new BigDecimal("25.00")));
    }
}
```

Ba test này bao phủ một kết quả hợp lệ và hai invariant quan trọng. Khi review, hãy hỏi còn giá trị biên nào có thể làm sai policy không: giá bằng 0, SKU trống, currency khác nhau, overflow, làm tròn hoặc trạng thái chuyển tiếp không hợp lệ. Chỉ thêm case có ý nghĩa với domain.

Không nên kiểm tra field private hoặc gọi method nội bộ chỉ để tăng coverage. Test nên thất bại khi hành vi nghiệp vụ sai, không phải khi refactor đổi cách cài đặt nhưng giữ nguyên contract.

## 4. Application tests kiểm tra use case qua port

Application điều phối domain và các output port. Unit test của use case nên dùng fake hoặc stub cho port để kiểm tra kết quả mà không cần khởi động database hay framework.

Port do application sở hữu:

```java
package com.example.orders.application.port.out;

import com.example.orders.domain.Order;
import java.util.Optional;
import java.util.UUID;

public interface OrderStore {
    void save(Order order);
    Optional<Order> findById(UUID id);
}
```

Command và use case:

Trong mã nguồn Java, đặt hai public type này ở hai file riêng: `PlaceOrderCommand.java` và `PlaceOrder.java`.

```java
package com.example.orders.application;

import com.example.orders.application.port.out.OrderStore;
import com.example.orders.domain.Order;
import com.example.orders.domain.OrderLine;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String customerId, List<OrderLine> lines) {}

public final class PlaceOrder {
    private final OrderStore orders;

    public PlaceOrder(OrderStore orders) {
        this.orders = orders;
    }

    public UUID handle(PlaceOrderCommand command) {
        var order = new Order(
                command.orderId(), command.customerId(), command.lines());
        orders.save(order);
        return order.id();
    }
}
```

Fake lưu aggregate trong bộ nhớ:

```java
package com.example.orders.application;

import com.example.orders.application.port.out.OrderStore;
import com.example.orders.domain.Order;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

final class InMemoryOrderStore implements OrderStore {
    private final Map<UUID, Order> data = new HashMap<>();

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(UUID id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

Test use case:

```java
package com.example.orders.application;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.orders.domain.OrderLine;
import java.math.BigDecimal;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PlaceOrderTest {
    @Test
    void storesOrderAndReturnsItsId() {
        var store = new InMemoryOrderStore();
        var useCase = new PlaceOrder(store);
        var id = UUID.fromString(
                "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb");
        var command = new PlaceOrderCommand(
                id,
                "customer-7",
                List.of(new OrderLine(
                        "keyboard", 2, new BigDecimal("25.00"))));

        var result = useCase.handle(command);

        assertEquals(id, result);
        var saved = store.findById(id).orElseThrow();
        assertEquals("customer-7", saved.customerId());
        assertEquals(new BigDecimal("50.00"), saved.total());
    }
}
```

Test này xác minh kết quả use case và dữ liệu qua port. Nếu use case còn có idempotency, authorization, event publication hoặc transaction boundary, bổ sung test cho các contract đó. Ví dụ, gửi lại cùng command phải có kết quả xác định theo idempotency policy; không chỉ verify rằng phương thức lưu được gọi một lần trong một lần chạy.

Fake phù hợp để kiểm tra application policy. Nó không chứng minh adapter JDBC/JPA thực hiện đúng truy vấn, constraint hoặc transaction.

## 5. Adapter integration tests kiểm tra chi tiết hạ tầng

Adapter là nơi chuyển đổi giữa model bên trong và công nghệ bên ngoài. Những lỗi thường gặp gồm:

- Mapper bỏ sót field hoặc đổi sai precision.
- Query lọc sai trạng thái hoặc không xử lý pagination.
- Transaction không bao trùm đúng thao tác.
- Constraint/unique index khác với giả định của domain.
- Serialization hoặc encoding làm biến đổi dữ liệu.

Dùng integration test với database disposable/container hoặc database test tương thích. Chạy migration thật của ứng dụng; không thay toàn bộ database bằng mock.

Ví dụ trong một test class đã cấu hình `OrderStore` adapter với database thử nghiệm:

```java
@Test
void persistsAndRestoresOrder() {
    var id = UUID.fromString(
            "cccccccc-cccc-cccc-cccc-cccccccccccc");
    var order = new Order(
            id,
            "customer-9",
            List.of(new OrderLine(
                    "monitor", 1, new BigDecimal("199.90"))));

    orderStore.save(order);

    var restored = orderStore.findById(id).orElseThrow();
    assertEquals(order, restored);
}
```

Test setup phải tạo adapter với database thật, apply migration và dọn dữ liệu giữa các test. Bổ sung case not found, duplicate ID, rollback khi lỗi và round-trip với dữ liệu biên. Nếu adapter hỗ trợ nhiều database, chạy contract suite trên từng implementation hoặc dialect được hỗ trợ.

### 5.1. Tái sử dụng port contract tests

Khi nhiều adapter cùng triển khai `OrderStore`, định nghĩa một bộ contract tests dùng chung. Mỗi adapter chạy cùng các scenario: save/find, not found, duplicate, update semantics và transaction. Điều này kiểm tra **hành vi của abstraction**, không chỉ việc class có implements `OrderStore`.

Không ép các adapter có semantics khác nhau vào một port chung. Nếu một adapter không thể đáp ứng contract mà không giả lập hành vi sai, cần xem lại port hoặc capability thay vì nới test cho qua.

## 6. API và message contract tests bảo vệ consumer

Một controller test chỉ kiểm tra method Java được gọi chưa đủ để bảo vệ contract mà client nhìn thấy. Hãy kiểm tra serialization, status, error shape, header và schema/version.

Ví dụ API công bố response:

```json
{
  "orderId": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "status": "ACCEPTED"
}
```

Consumer có thể phụ thuộc vào tên field `orderId`, kiểu string và status `ACCEPTED`. Đổi tên thành `id`, trả enum mới hoặc chuyển lỗi validation sang cấu trúc khác có thể phá client dù use case vẫn đúng.

Có hai hướng kiểm tra bổ trợ:

- **Provider/API contract test:** ứng dụng cung cấp API phải trả đúng status, header, body và schema đã công bố. Kiểm tra cả response thành công và lỗi.
- **Consumer-driven contract test:** consumer mô tả những tương tác thực sự cần; provider xác minh các tương tác đó vẫn được đáp ứng. Hữu ích khi producer và consumer được release độc lập.

Với event/message, kiểm tra schema version, field bắt buộc/optional, default, event key và semantics. Consumer cũ phải đọc được payload mới trong thời gian tương thích đã cam kết. Test deserialize fixture từ các version được hỗ trợ; kiểm tra thay đổi breaking trước khi phát hành.

Không nên coi hai DTO Java cùng compile là bằng chứng contract tương thích. Runtime có thể dùng JSON, Avro hoặc Protobuf; cần test trên wire representation và schema registry/serialization configuration thực tế.

## 7. Architecture tests bảo vệ Dependency Rule

Architecture tests kiểm tra cấu trúc dependency từ bytecode. Chúng trả lời câu hỏi như domain có import JPA không, application có phụ thuộc controller hay adapter không, hoặc module này có gọi package nội bộ của module khác không.

Ví dụ ArchUnit:

```java
package com.example.orders.architecture;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.orders",
        importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_outer_layers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..application..",
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence..");

    @ArchTest
    static final ArchRule application_must_not_depend_on_adapters =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..adapters..",
                            "org.springframework..",
                            "jakarta.persistence..");
}
```

Điều chỉnh package pattern và namespace framework theo dự án. Đảm bảo `@AnalyzeClasses` scan đúng package production; nếu scan sai, test có thể xanh nhưng không bảo vệ được code cần kiểm tra.

Architecture test không xác minh runtime wiring, business outcome hoặc behavior của database. Nó bổ sung cho unit, integration và contract tests chứ không thay thế chúng.

## 8. End-to-end tests chỉ dành cho hành trình quan trọng

E2E test xác minh nhiều thành phần hoạt động cùng nhau qua entry point thật. Ví dụ: client gửi request đặt hàng, authentication được kiểm tra, controller gọi use case, adapter lưu database và response được trả đúng contract.

Giữ E2E tests cho một số hành trình có rủi ro cao:

- Đặt hàng thành công và đơn xuất hiện trong hệ thống.
- Thanh toán hoặc hoàn tiền qua sandbox/provider test.
- Quy trình đăng nhập/ủy quyền ảnh hưởng nhiều module.
- Một event quan trọng đi qua publisher, broker và consumer.

Không dùng E2E để kiểm tra mọi biến thể giá trị biên của domain. Những case đó chạy nhanh và dễ chẩn đoán hơn ở domain/application layer. E2E thường chậm, phụ thuộc môi trường và dễ thất bại do dữ liệu hoặc hạ tầng.

Một bộ test cân bằng không cần đạt tỷ lệ cố định, nhưng nên có nhiều test nhanh ở domain/application, đủ integration/contract tests cho adapter và chỉ một số E2E bảo vệ luồng xuyên hệ thống.

## 9. Đánh giá coverage mà không chạy theo phần trăm

Line coverage và branch coverage giúp phát hiện code chưa được thực thi, nhưng không đo được chất lượng assertion hoặc mức độ bao phủ requirement.

Ví dụ, test gọi `placeOrder()` nhưng không assert kết quả, trạng thái hoặc side effect vẫn có thể làm line coverage tăng. Một branch được chạy nhưng không kiểm tra output cũng chưa chứng minh behavior đúng.

Khi review, kết hợp:

1. **Requirement/behavior traceability:** mỗi invariant, state transition và error case quan trọng có test tham chiếu.
2. **Branch coverage:** nhánh điều kiện nghiệp vụ và lỗi có được thực thi.
3. **Boundary-value tests:** null, rỗng, giới hạn số lượng/tiền, overflow và dữ liệu cũ.
4. **Mutation testing (khi phù hợp):** thử thay đổi điều kiện hoặc phép tính để xem test có phát hiện lỗi không.
5. **Contract coverage:** API/event/port có test provider, consumer hoặc adapter semantics.
6. **Architecture coverage:** dependency rule và module boundary có test tự động.

Không đặt mục tiêu 100% line coverage bằng mọi giá. Ưu tiên vùng có tác động lớn: tiền, quyền truy cập, idempotency, transaction, dữ liệu cá nhân và tương thích API. Code mapping đơn giản vẫn cần test khi sai mapping có thể làm hỏng dữ liệu; code thuần chuyển tiếp không có policy có thể không cần test riêng nếu đã được bao phủ ở boundary.

## 10. Dấu hiệu test suite đang mất cân bằng

| Dấu hiệu | Rủi ro | Cách điều chỉnh |
| --- | --- | --- |
| Nhiều E2E nhưng ít domain tests | Lỗi invariant khó định vị, suite chậm | Đưa policy về domain và test trực tiếp |
| Mock mọi repository/adapter | Không phát hiện lỗi SQL, mapping, transaction | Bổ sung integration/contract tests với hạ tầng thật |
| Coverage cao nhưng ít assertion | Test chạy code mà không xác minh outcome | Assert kết quả, state, error và side effect |
| Test phụ thuộc tên method/private field | Refactor nhỏ làm test vỡ | Kiểm tra behavior qua public API |
| Không có API/event contract tests | Breaking change lọt tới consumer | Thêm schema/provider/consumer tests |
| Không có architecture tests | Dependency sai chiều tích lũy | Tự động hóa Dependency Rule |
| Test flaky do sleep/thời gian | CI không đáng tin cậy | Chờ theo condition, fake clock hoặc đồng bộ deterministic |
| Một test kiểm tra quá nhiều layer | Khó xác định nguyên nhân lỗi | Tách unit, integration, contract và E2E theo trách nhiệm |

## 11. Quy trình review mức bao phủ

Thực hiện theo thứ tự sau trong một lần review:

1. **Đọc use case và policy:** liệt kê kết quả hợp lệ, invariant, state transition và lỗi.
2. **Xác định boundary:** input port, output port, API, event, persistence và framework.
3. **Lập ma trận:** mỗi hành vi/hợp đồng có lớp test, owner và bằng chứng tương ứng.
4. **Kiểm tra domain/application:** test không khởi động hạ tầng và assert outcome nghiệp vụ.
5. **Kiểm tra adapter:** integration/contract tests dùng dependency thực hoặc container.
6. **Kiểm tra consumer:** API/message contract có fixture/version và backward compatibility.
7. **Kiểm tra cấu trúc:** architecture tests scan đúng package và chạy trong CI.
8. **Kiểm tra E2E:** chỉ giữ hành trình xuyên hệ thống quan trọng, ổn định.
9. **Đánh giá gap:** ưu tiên gap theo tác động, xác suất lỗi và khả năng phát hiện sau release.
10. **Ghi nhận quyết định:** nêu test còn thiếu, rủi ro chấp nhận và người chịu trách nhiệm.

Khi test thất bại, thông báo nên giúp xác định contract nào bị vi phạm. Ví dụ, một test có tên **OrderStore contract: save then find must return same order** dễ hành động hơn một test tên chung như **repositoryWorks**.

## 12. Bài tập thực hành

**Bài tập A — Ma trận hành vi:** Với use case đặt hàng, liệt kê ít nhất sáu tình huống: đơn hợp lệ, rỗng, quantity bằng 0, giá âm, trùng command và lỗi lưu. Gán từng tình huống cho domain, application hoặc integration test.

**Bài tập B — Port contract:** Viết contract test cho `OrderStore` gồm save/find, not found và duplicate ID. Chạy suite trên fake và adapter database thật; giải thích khác biệt nào là vi phạm contract.

**Bài tập C — API compatibility:** Tạo fixture JSON response cũ. Viết test xác minh tên field, kiểu dữ liệu, status code và error response sau khi refactor controller.

**Bài tập D — Architecture rule:** Viết ArchUnit rule cấm domain phụ thuộc Spring/JPA và application phụ thuộc adapter. Tạo dependency vi phạm trong branch thử nghiệm để xác minh test bắt được.

**Bài tập E — Coverage gap:** Chọn một test có line coverage cao nhưng assertion yếu. Bổ sung assertion hoặc mutation test để chứng minh test phát hiện được thay đổi sai.

**Bài tập F — E2E selection:** Chọn ba hành trình quan trọng nhất của sản phẩm. Giải thích vì sao chúng cần E2E và những case nào nên chuyển xuống domain/application/adapter tests.

### Câu hỏi tự kiểm tra

1. Bao phủ hành vi khác bao phủ hợp đồng như thế nào?
2. Vì sao line coverage cao chưa chứng minh policy đúng?
3. Domain unit test nên kiểm tra loại invariant nào?
4. Application test dùng fake port chứng minh điều gì?
5. Vì sao mock repository không thay thế integration test?
6. Port contract test nên được chạy trên những implementation nào?
7. Consumer-driven contract test bảo vệ ai?
8. Architecture test kiểm tra dependency nào và có giới hạn gì?
9. Khi nào cần E2E test?
10. Vì sao không nên kiểm tra mọi giá trị biên bằng E2E?
11. Mutation testing giúp đánh giá chất lượng assertion ra sao?
12. Những contract nào cần giữ tương thích khi refactor?
13. Làm sao phát hiện test suite đang quá phụ thuộc mock?
14. Một behavior matrix giúp review kiến trúc thế nào?
15. Làm sao ưu tiên khoảng trống kiểm thử theo rủi ro?

## 13. Kết luận

**Kiểm tra mức bao phủ hành vi và hợp đồng bằng các lớp kiểm thử phù hợp** nghĩa là bảo vệ từng loại rủi ro ở đúng boundary. Domain unit tests kiểm tra invariant; application tests xác minh use case qua port; adapter integration tests kiểm tra persistence và tích hợp; API/message contract tests bảo vệ consumer; architecture tests giữ Dependency Rule; E2E tests xác minh một số hành trình quan trọng.

Review tốt không dừng ở phần trăm line coverage. Hãy đối chiếu requirement với test, xem assertion có chứng minh outcome không, kiểm tra adapter bằng hạ tầng phù hợp và tự động hóa các hợp đồng cấu trúc. Ma trận bao phủ rõ ràng giúp nhóm biết điều gì đã được bảo vệ, khoảng trống nào còn lại và rủi ro nào cần xử lý trước release.
