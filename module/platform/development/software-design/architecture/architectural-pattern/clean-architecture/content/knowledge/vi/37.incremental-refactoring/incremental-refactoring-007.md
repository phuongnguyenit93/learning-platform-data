# Duy trì khả năng tương thích và kiểm soát giai đoạn mã cũ cùng tồn tại với mã mới

Tái cấu trúc một hệ thống đang chạy thường diễn ra qua nhiều lần phát hành. Trong một khoảng thời gian, mã cũ và mã mới cùng tồn tại: client cũ vẫn gọi API cũ, một số instance vẫn chạy phiên bản cũ, database còn schema cũ, trong khi use case mới đã được đưa vào. Nếu thay đổi contract hoặc dữ liệu quá sớm, một phần hệ thống có thể ngừng hoạt động dù code mới chạy đúng.

Mục tiêu của giai đoạn chuyển tiếp là **giữ hành vi đã cam kết với caller, giới hạn số đường ghi dữ liệu và có thể quan sát, dừng hoặc đảo ngược từng bước**. Trong Clean Architecture, compatibility facade và adapter đặt ở vòng ngoài để dịch contract cũ sang input port mới; domain và application tiếp tục giữ policy độc lập với legacy framework hoặc schema.

Bài thuộc chương **Tái cấu trúc từng bước** của module Clean Architecture. Nội dung tập trung vào các dạng tương thích, facade cho caller cũ, adapter cho persistence cũ, thay đổi schema theo expand–migrate–contract, rollout bằng feature flag, kiểm thử contract và cách rollback an toàn.

## 1. Xác định thứ cần giữ tương thích

“Tương thích” không chỉ là API vẫn trả HTTP 200. Trước khi sửa, ghi lại contract mà caller và hệ thống phụ thuộc vào.

| Phạm vi | Những gì cần giữ hoặc chuyển đổi có kiểm soát | Ví dụ thay đổi dễ gây lỗi |
| --- | --- | --- |
| API/client | URL, method, field bắt buộc, status code, error shape, semantics | Đổi tên customerId, đổi 404 thành 200 với body rỗng |
| Hành vi nghiệp vụ | Invariant, thứ tự xử lý, idempotency, quy tắc tính tiền | Một request retry tạo hai đơn hàng |
| Database | Cột, kiểu dữ liệu, constraint, transaction và dữ liệu hiện hữu | Xóa cột khi instance cũ vẫn ghi vào cột đó |
| Event/message | Tên event, schema, key, ordering và semantics | Consumer cũ không đọc được field mới bắt buộc |
| Tích hợp | Authentication, timeout, retry, callback và rate limit | Provider callback không còn khớp chữ ký |
| Vận hành | Config, secret, health check, metric và quy trình deploy | Bản mới yêu cầu biến môi trường chưa có trên production |

Tương thích phải được đánh giá từ phía consumer. Một thay đổi có vẻ nhỏ với producer có thể phá consumer cũ. Ví dụ, thêm một field optional vào JSON thường an toàn hơn đổi kiểu của field hiện có; tuy nhiên vẫn phải kiểm tra consumer có parser strict hay không.

### 1.1. Ghi lại baseline trước khi refactor

Trước khi thay implementation, thu thập:

- Các request/response thực tế và mã lỗi được client sử dụng.
- Quy tắc nghiệp vụ quan trọng, kể cả hành vi có vẻ bất tiện nhưng đã thành contract.
- Dữ liệu mẫu đại diện: null, giá trị cũ, bản ghi thiếu field mới và trạng thái hiếm.
- Những phiên bản ứng dụng có thể cùng chạy trong quá trình rolling deployment.
- Consumer của event, batch job, báo cáo và tích hợp ngoài.

Dùng characterization test hoặc contract test để ghi lại hành vi hiện tại. Test này không khẳng định mọi hành vi cũ đều lý tưởng; nó giúp nhóm nhận biết thay đổi nào có chủ đích và thay đổi nào vô tình phá tương thích.

## 2. Giữ contract cũ bằng compatibility facade

Một facade ở vòng ngoài có thể tiếp tục nhận request theo contract cũ rồi chuyển đổi sang input model mới. Caller cũ không cần biết use case đã được tổ chức lại.

Giả sử API cũ nhận LegacyCreateOrderRequest và trả LegacyOrderResponse. Use case mới có input port riêng:

```java
package com.example.order.application.port.in;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
        String customerId,
        List<String> productIds) {}

public record PlaceOrderResult(UUID orderId, String status) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}
```

Trong mã nguồn thật, mỗi public type nằm trong file Java tương ứng. Adapter tương thích giữ interface mà caller cũ đang sử dụng:

```java
package com.example.order.adapters.compatibility;

public record LegacyCreateOrderRequest(
        String customerCode,
        String[] skuCodes) {}

public record LegacyOrderResponse(
        String orderNumber,
        String state) {}

public interface LegacyOrderApi {
    LegacyOrderResponse create(LegacyCreateOrderRequest request);
}
```

Facade chuyển đổi contract cũ sang input port mới:

```java
package com.example.order.adapters.compatibility;

import com.example.order.application.port.in.PlaceOrderCommand;
import com.example.order.application.port.in.PlaceOrderUseCase;

import java.util.Arrays;

public final class LegacyOrderCompatibilityFacade implements LegacyOrderApi {
    private final PlaceOrderUseCase placeOrder;

    public LegacyOrderCompatibilityFacade(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @Override
    public LegacyOrderResponse create(LegacyCreateOrderRequest request) {
        // Request đã qua validation tương thích với API cũ.
        var command = new PlaceOrderCommand(
                request.customerCode(),
                Arrays.asList(request.skuCodes()));

        var result = placeOrder.handle(command);

        return new LegacyOrderResponse(
                result.orderId().toString(),
                result.status());
    }
}
```

Facade là adapter: nó biết contract cũ và input port mới. Use case không import LegacyCreateOrderRequest, không biết URL cũ và không cần duy trì hai model API. Khi caller đã chuyển sang contract mới, có thể ngừng route qua facade sau thời gian tương thích đã công bố.

Trong hệ thống thật, facade phải giữ đúng validation, error mapping và semantics cũ; không được âm thầm biến dữ liệu không hợp lệ thành dữ liệu hợp lệ. Nếu thứ tự SKU, giá trị null hoặc cách biểu diễn lỗi là một phần contract, cần test chúng.

## 3. Dùng adapter để mã mới làm việc với persistence cũ

Không nhất thiết phải đổi database cùng lúc với use case. Có thể giữ schema và DAO cũ sau một output port mới. Adapter ánh xạ domain model sang kiểu dữ liệu legacy.

Domain model mới giữ invariant độc lập với schema:

```java
package com.example.order.domain;

import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record Order(
        UUID id, String customerId, List<String> productIds, Status status) {
    public enum Status {
        PENDING, ACCEPTED, CANCELLED
    }

    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(status);
        productIds = List.copyOf(productIds);
        if (customerId.isBlank() || productIds.isEmpty()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }

    public static Order restore(
            UUID id, String customerId, List<String> productIds, Status status) {
        return new Order(id, customerId, productIds, status);
    }
}
```

Port do application sở hữu:

```java
package com.example.order.application.port.out;

import com.example.order.domain.Order;
import java.util.Optional;
import java.util.UUID;

public interface OrderStore {
    void save(Order order);
    Optional<Order> findById(UUID id);
}
```

Legacy DAO và row là chi tiết hạ tầng đang tồn tại:

```java
package com.example.order.legacy.persistence;

public interface LegacyOrderDao {
    void insert(LegacyOrderRow row);
    LegacyOrderRow find(String orderNumber);
}

public record LegacyOrderRow(
        String orderNumber,
        String customerCode,
        String itemsCsv,
        String state) {}
```

Trong mã nguồn, LegacyOrderDao và LegacyOrderRow cũng nằm ở các file riêng.

Adapter triển khai port mới bằng DAO cũ:

```java
package com.example.order.adapters.persistence;

import com.example.order.application.port.out.OrderStore;
import com.example.order.domain.Order;
import com.example.order.legacy.persistence.LegacyOrderDao;
import com.example.order.legacy.persistence.LegacyOrderRow;

import java.util.Optional;
import java.util.UUID;

public final class LegacyOrderStoreAdapter implements OrderStore {
    private final LegacyOrderDao dao;

    public LegacyOrderStoreAdapter(LegacyOrderDao dao) {
        this.dao = dao;
    }

    @Override
    public void save(Order order) {
        var row = new LegacyOrderRow(
                order.id().toString(),
                order.customerId(),
                LegacyItemCodec.encode(order.productIds()),
                order.status().name());
        dao.insert(row);
    }

    @Override
    public Optional<Order> findById(UUID id) {
        var row = dao.find(id.toString());
        if (row == null) {
            return Optional.empty();
        }

        return Optional.of(Order.restore(
                UUID.fromString(row.orderNumber()),
                row.customerCode(),
                LegacyItemCodec.decode(row.itemsCsv()),
                Order.Status.valueOf(row.state())));
    }
}
```

LegacyItemCodec đại diện cho bộ chuyển đổi định dạng legacy. Không nên dùng String.join và split tùy tiện nếu SKU có thể chứa dấu phân cách, escape hoặc ký tự Unicode. Order.restore cần kiểm tra invariant và xử lý trạng thái cũ không còn tồn tại trong domain mới bằng mapping/exception policy rõ ràng.

Composition root inject LegacyOrderStoreAdapter vào use case. Sau này, khi schema mới sẵn sàng, có thể thay bằng SqlOrderStoreAdapter mà không đổi port hoặc policy nếu semantics của OrderStore được giữ nguyên.

## 4. Không thay API, domain và database trong cùng một bước

Khi nhiều ranh giới thay đổi cùng lúc, lỗi khó định vị và rollback khó hơn. Chia chuyển đổi thành lát nhỏ:

1. Thêm input/output port mới và test policy.
2. Tạo facade giữ API cũ.
3. Tạo adapter dùng persistence cũ.
4. Đưa use case mới vào composition root nhưng chỉ route một nhóm nhỏ.
5. Theo dõi kết quả, so sánh hành vi và mở rộng traffic.
6. Chuyển schema/database ở một đợt riêng nếu thật sự cần.
7. Chỉ xóa facade/adapter cũ sau khi không còn caller và dữ liệu phụ thuộc.

Đây là cách áp dụng Strangler Fig: hệ thống mới dần nhận trách nhiệm qua một ranh giới định tuyến, còn phần cũ tiếp tục phục vụ các chức năng chưa chuyển đổi. Không cần thay toàn bộ hệ thống trong một lần deploy.

## 5. Thay đổi database theo expand–migrate–contract

Schema thường được nhiều phiên bản ứng dụng dùng chung trong rolling deployment. Vì vậy, migration cần tương thích ngược trong khoảng thời gian phiên bản cũ còn chạy.

### 5.1. Expand: mở rộng schema theo hướng tương thích

Ví dụ muốn thay customer_code bằng customer_id:

```sql
ALTER TABLE orders
    ADD COLUMN customer_id VARCHAR(64) NULL;
```

Thêm cột nullable hoặc có default tương thích để phiên bản cũ vẫn insert/update được. Chưa xóa customer_code, chưa đặt constraint NOT NULL lên cột mới nếu dữ liệu cũ chưa được backfill.

Các câu lệnh dưới đây dùng cú pháp PostgreSQL minh họa; kiểm tra dialect và lock behavior của database đang vận hành.

### 5.2. Migrate: chuyển dữ liệu và ứng dụng

- Backfill customer_id từ customer_code theo batch có giới hạn.
- Thiết kế job idempotent: chạy lại không làm sai dữ liệu đã chuyển.
- Ghi checkpoint và số lượng bản ghi thành công/thất bại.
- Reconcile số lượng, null, duplicate và các trường hợp không ánh xạ được.
- Chỉ chuyển reader/writer sang cột mới khi các writer cũ đã được xử lý.

Một câu lệnh backfill có điều kiện chỉ cập nhật bản ghi chưa được chuyển:

```sql
UPDATE orders
SET customer_id = customer_code
WHERE customer_id IS NULL
  AND customer_code IS NOT NULL;
```

Với bảng lớn, chia theo khoảng khóa chính hoặc batch có giới hạn để kiểm soát lock và transaction duration. Có thể dùng truy vấn đối soát để tìm bản ghi còn thiếu:

```sql
SELECT COUNT(*)
FROM orders
WHERE customer_code IS NOT NULL
  AND customer_id IS NULL;
```

Trong thời gian old app và new app cùng chạy, cần biết phiên bản nào còn ghi schema cũ. Nếu old app không biết cột mới, nó có thể tạo bản ghi mà customer_id vẫn null. Có thể giữ adapter tương thích ghi vào schema cũ trong giai đoạn này, dùng trigger/CDC có kiểm soát, hoặc đợi old writer được drain trước khi chuyển nguồn dữ liệu chuẩn. Không giả định backfill một lần là đủ nếu writer cũ vẫn tiếp tục tạo hoặc sửa bản ghi.

### 5.3. Contract: loại bỏ cấu trúc cũ sau cùng

Chỉ xóa cột cũ khi:

- Không còn instance, batch job hoặc consumer nào đọc/ghi cột đó.
- Backfill và reconciliation đạt tiêu chí đã định.
- Reader/writer mới chạy ổn định qua thời gian quan sát.
- Có kế hoạch khôi phục dữ liệu hoặc forward-fix nếu migration không thể rollback trực tiếp.

Ví dụ contract migration:

```sql
ALTER TABLE orders
    ALTER COLUMN customer_id SET NOT NULL;

ALTER TABLE orders
    DROP COLUMN customer_code;
```

Đây là bước cuối, không chạy cùng release đầu tiên thêm cột. Constraint và syntax cụ thể phụ thuộc database; cần kiểm tra lock, thời gian migration và ảnh hưởng tới production trước khi áp dụng.

### 5.4. Tránh dual write không có cơ chế nhất quán

Ghi đồng thời vào hai database hoặc hai bảng bằng hai lời gọi độc lập có thể tạo trạng thái một nơi thành công, nơi kia thất bại. Nếu bắt buộc phải phát sự kiện hoặc đồng bộ hai hệ thống, dùng transaction outbox/CDC, idempotent consumer, retry và reconciliation. Nếu chỉ cần chuyển adapter, ưu tiên một nguồn ghi chuẩn tại mỗi giai đoạn.

## 6. Rollout mã mới bằng feature flag và cohort

Feature flag cho phép bật use case mới theo tenant, nhóm người dùng hoặc tỷ lệ traffic. Flag nên được đánh giá ở boundary; domain không đọc flag hoặc biến môi trường trực tiếp.

Ví dụ router chọn đúng một implementation cho mỗi request:

```java
package com.example.order.application.port.in;

public record OrderReceipt(java.util.UUID orderId, String status) {}
```

```java
package com.example.order.application.port.in;

public interface OrderFlow {
    OrderReceipt place(PlaceOrderCommand command);
}
```

OrderFlow và OrderReceipt thuộc input contract của application. OrderRolloutPolicy và OrderFlowRouter là type ở adapter routing. Mỗi public type nằm trong file riêng. Policy chỉ quyết định cohort; nó không được gọi cả hai implementation:

```java
package com.example.order.adapters.routing;

@FunctionalInterface
public interface OrderRolloutPolicy {
    boolean useNewFlow(String customerId);
}
```

```java
package com.example.order.adapters.routing;

import com.example.order.application.port.in.OrderFlow;
import com.example.order.application.port.in.OrderReceipt;
import com.example.order.application.port.in.PlaceOrderCommand;

public final class OrderFlowRouter implements OrderFlow {
    private final OrderFlow legacyFlow;
    private final OrderFlow newFlow;
    private final OrderRolloutPolicy rollout;

    public OrderFlowRouter(
            OrderFlow legacyFlow,
            OrderFlow newFlow,
            OrderRolloutPolicy rollout) {
        this.legacyFlow = legacyFlow;
        this.newFlow = newFlow;
        this.rollout = rollout;
    }

    @Override
    public OrderReceipt place(PlaceOrderCommand command) {
        if (rollout.useNewFlow(command.customerId())) {
            return newFlow.place(command);
        }
        return legacyFlow.place(command);
    }
}
```

Legacy flow và new flow triển khai cùng input port. Router chọn một flow cho một request và ghi nhận cohort để có thể đối chiếu.

Policy rollout cần ổn định cho cùng customer/aggregate trong suốt một giai đoạn; tránh request kế tiếp của cùng đơn bị route sang implementation khác khi state đang được quản lý ở một nơi.

Feature flag phải có owner, ngày xem xét/xóa và giá trị mặc định an toàn. Khi phát hiện lỗi, tắt flag có thể đưa traffic về flow cũ nếu dữ liệu và side effect vẫn tương thích. Flag không tự rollback database migration hoặc hoàn tác giao dịch đã commit.

## 7. Shadow read, side effect và single-writer rule

### 7.1. Shadow read chỉ dùng cho đường đọc an toàn

Có thể gửi cùng query tới hệ thống cũ và mới, trả kết quả cũ cho user, rồi so sánh kết quả mới ở chế độ shadow. Ghi metric về mismatch nhưng không để shadow response ảnh hưởng request.

Không áp dụng cách này một cách mù quáng cho command. Gọi hai đường ghi có thể tạo hai đơn, gửi hai email hoặc thu tiền hai lần.

### 7.2. Giữ một nguồn ghi chuẩn

Trong từng giai đoạn, xác định rõ implementation nào là writer chính cho mỗi aggregate/dữ liệu. Nếu new flow chỉ là facade trên legacy DAO, cả caller cũ và mới vẫn ghi qua một persistence path. Khi chuyển sang store mới, cần cutover có kiểm soát và bảo đảm writer cũ đã dừng hoặc có cơ chế đồng bộ được thiết kế rõ.

### 7.3. Side effect nên có idempotency

Nếu use case gửi event sau khi lưu đơn, ghi event vào outbox trong cùng transaction với dữ liệu đơn. Publisher có thể retry; consumer phải xử lý duplicate an toàn bằng event ID hoặc idempotency key. Điều này giúp deploy lại hoặc chuyển adapter mà không phát sinh side effect trùng.

## 8. Kiểm thử compatibility facade và adapter

Test cần bảo vệ contract cũ, mapping giữa model và persistence, và semantics mà cả implementation cũ/mới phải giữ.

### 8.1. Kiểm thử facade giữ contract cũ

```java
package com.example.order.adapters.compatibility;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.order.application.port.in.PlaceOrderResult;
import com.example.order.application.port.in.PlaceOrderUseCase;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class LegacyOrderCompatibilityFacadeTest {
    @Test
    void mapsLegacyRequestAndPreservesLegacyResponseShape() {
        var expectedId = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        PlaceOrderUseCase useCase = command -> {
            assertEquals("customer-7", command.customerId());
            assertEquals(List.of("sku-1", "sku-2"), command.productIds());
            return new PlaceOrderResult(expectedId, "ACCEPTED");
        };

        LegacyOrderApi facade =
                new LegacyOrderCompatibilityFacade(useCase);

        var response = facade.create(
                new LegacyCreateOrderRequest(
                        "customer-7", new String[]{"sku-1", "sku-2"}));

        assertEquals(expectedId.toString(), response.orderNumber());
        assertEquals("ACCEPTED", response.state());
    }
}
```

Test này xác minh request cũ được chuyển thành command mới và response vẫn giữ field/semantics cũ. Trong bộ contract test của API, bổ sung status code, validation error, serialization và header mà client đang dựa vào.

### 8.2. Kiểm thử adapter với legacy DAO

```java
package com.example.order.adapters.persistence;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.example.order.domain.Order;
import com.example.order.legacy.persistence.LegacyOrderDao;
import com.example.order.legacy.persistence.LegacyOrderRow;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class LegacyOrderStoreAdapterTest {
    @Test
    void mapsDomainOrderToLegacyRow() {
        var dao = mock(LegacyOrderDao.class);
        var adapter = new LegacyOrderStoreAdapter(dao);
        var id = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        var order = Order.restore(
                id, "customer-7", List.of("sku-1"), Order.Status.PENDING);

        adapter.save(order);

        var captor = ArgumentCaptor.forClass(LegacyOrderRow.class);
        verify(dao).insert(captor.capture());
        assertEquals(id.toString(), captor.getValue().orderNumber());
        assertEquals("customer-7", captor.getValue().customerCode());
        assertEquals("sku-1", captor.getValue().itemsCsv());
    }

    @Test
    void restoresDomainOrderFromLegacyRow() {
        var dao = mock(LegacyOrderDao.class);
        var id = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        when(dao.find(id.toString())).thenReturn(
                new LegacyOrderRow(
                        id.toString(), "customer-7", "sku-1", "PENDING"));
        var adapter = new LegacyOrderStoreAdapter(dao);

        var restored = adapter.findById(id).orElseThrow();

        assertEquals(id, restored.id());
        assertEquals("customer-7", restored.customerId());
        assertEquals(List.of("sku-1"), restored.productIds());
    }
}
```

Ngoài mapping, adapter integration test cần kiểm tra dữ liệu legacy thật: null, trạng thái cũ, chuỗi danh sách rỗng, encoding và transaction. Unit test với mock không chứng minh SQL hoặc schema hoạt động.

### 8.3. Kiểm thử router bảo đảm chỉ một flow được gọi

```java
package com.example.order.adapters.routing;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.order.application.port.in.PlaceOrderCommand;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderFlowRouterTest {
    @Test
    void routesRequestToNewFlowWhenCohortIsEnabled() {
        var legacy = mock(OrderFlow.class);
        var modern = mock(OrderFlow.class);
        OrderRolloutPolicy rollout = customerId -> true;
        var router = new OrderFlowRouter(legacy, modern, rollout);
        var command = new PlaceOrderCommand("customer-7", List.of("sku-1"));

        router.place(command);

        verify(modern).place(command);
        verifyNoInteractions(legacy);
    }

    @Test
    void routesRequestToLegacyFlowWhenCohortIsDisabled() {
        var legacy = mock(OrderFlow.class);
        var modern = mock(OrderFlow.class);
        OrderRolloutPolicy rollout = customerId -> false;
        var router = new OrderFlowRouter(legacy, modern, rollout);
        var command = new PlaceOrderCommand("customer-7", List.of("sku-1"));

        router.place(command);

        verify(legacy).place(command);
        verifyNoInteractions(modern);
    }
}
```

Bổ sung test cho cohort cũ, flag mặc định khi config không tải được và tính ổn định của cohort. Không để cả hai flow được gọi cho một command.

### 8.4. Contract test cho các implementation

Nếu legacy và new adapter cùng triển khai một port, chạy cùng bộ contract tests trên cả hai implementation. Kiểm tra save/find, not found, idempotency, ordering và transaction semantics. Contract test giúp phát hiện khác biệt hành vi trước khi đổi traffic.

## 9. Quan sát chuyển đổi và đặt điều kiện dừng

Không tăng traffic chỉ vì deploy thành công. Theo dõi theo từng flow/version/cohort:

- Tỷ lệ lỗi và timeout.
- Latency p50/p95/p99.
- Số request đi qua facade cũ và use case mới.
- Tỷ lệ mismatch giữa shadow reads.
- Số bản ghi chưa backfill, mapping lỗi và reconciliation mismatch.
- Event outbox backlog, retry và duplicate.
- Tỷ lệ business outcome: đơn tạo thành công, thanh toán thành công, trạng thái cuối.

Đặt trước ngưỡng dừng, ví dụ: error rate hoặc p95 vượt baseline quá mức cho phép, số mismatch tăng, hoặc dữ liệu không reconcile được. Khi vượt ngưỡng, dừng tăng cohort, tắt flag nếu đường cũ còn an toàn, điều tra và sửa trước khi tiếp tục.

Log cần có correlation ID và version/route label để lần theo một request qua facade, use case và adapter. Không log thông tin cá nhân hoặc dữ liệu nhạy cảm chỉ để debug migration.

## 10. Rollback và điểm không thể quay lại

Rollback an toàn phụ thuộc vào việc các bước trước có giữ tương thích hay không.

- Trước khi đổi writer/schema: thường có thể tắt feature flag và route về flow cũ.
- Sau khi new flow ghi dữ liệu mà old flow không hiểu: cần compatibility mapping hoặc forward-fix; không được giả định tắt flag là đủ.
- Sau khi backfill: có thể giữ cả hai cột để quan sát và sửa dữ liệu trước khi contract.
- Sau khi drop cột/bảng cũ: rollback ứng dụng có thể không còn khả thi nếu phiên bản cũ cần schema đã xóa.

Vì vậy, trì hoãn destructive migration đến khi old callers/writers đã biến mất. Chuẩn bị backup/restore hoặc forward migration cho thay đổi không thể đảo ngược. Một rollback plan phải nêu rõ dữ liệu nào đã được ghi, flow nào đọc được dữ liệu đó và thao tác khôi phục có mất cập nhật mới hay không.

## 11. Quy trình chuyển đổi theo từng giai đoạn

| Giai đoạn | Việc làm | Điều kiện để đi tiếp |
| --- | --- | --- |
| 1. Baseline | Ghi contract, characterization test, metric và dữ liệu mẫu | Hành vi cũ có thể tái hiện |
| 2. Boundary | Thêm input/output port, facade và legacy adapter | Use case mới chạy trên legacy path |
| 3. Canary | Bật flag cho cohort nhỏ, chỉ một writer | Error/latency/business metrics trong ngưỡng |
| 4. Expand/migrate | Thêm schema tương thích, backfill và reconcile | Old/new readers và writers được hiểu rõ |
| 5. Cutover | Chuyển writer/reader theo kế hoạch, tăng traffic | Không còn mismatch và old writer đã drain |
| 6. Contract | Xóa facade/schema cũ sau thời gian chờ | Không còn consumer cũ; rollback window đã kết thúc |

Không nhất thiết mỗi giai đoạn là một release riêng, nhưng mỗi bước cần có tiêu chí hoàn tất và cách quay lại. Nếu một bước chưa đạt, giữ traffic ở cohort hiện tại thay vì tiếp tục mở rộng.

## 12. Bài tập thực hành

**Bài tập A — Compatibility facade:** Một client cũ gửi customerCode và nhận orderNumber; API mới dùng customerId và orderId. Thiết kế facade chuyển đổi request/response và viết test giữ status/error contract.

**Bài tập B — Legacy persistence adapter:** Một DAO cũ lưu danh sách SKU trong một cột CSV. Viết adapter chuyển domain collection sang row cũ và khôi phục ngược; xử lý rõ chuỗi rỗng, dấu phân cách và dữ liệu lỗi.

**Bài tập C — Expand–migrate–contract:** Đổi customer_code thành customer_id. Viết migration thêm cột mới, kế hoạch backfill idempotent, reconciliation và điều kiện drop cột cũ.

**Bài tập D — Feature flag:** Viết router chọn legacy/new flow theo tenant. Test xác minh mỗi request chỉ gọi một flow và cùng tenant được giữ cohort ổn định.

**Bài tập E — Dual-write risk:** Mô tả tình huống database A commit nhưng database B timeout. Đề xuất outbox/CDC, idempotency và reconciliation; nêu nguồn dữ liệu chuẩn trong từng giai đoạn.

**Bài tập F — Rollback:** New flow đã ghi thêm trạng thái mà old flow không hiểu. Xác định vì sao tắt flag chưa đủ và lập kế hoạch forward-fix hoặc mapping tương thích.

### Câu hỏi tự kiểm tra

1. Những loại contract nào cần được kiểm tra trước khi refactor?
2. Compatibility facade thuộc layer nào và nó bảo vệ ai?
3. Vì sao use case mới không nên biết DTO hoặc DAO legacy?
4. Legacy persistence adapter giúp trì hoãn thay đổi database ra sao?
5. Expand, migrate và contract khác nhau thế nào?
6. Vì sao old writer có thể làm cột mới bị thiếu dữ liệu sau backfill?
7. Khi nào cần trigger/CDC hoặc outbox để đồng bộ?
8. Vì sao dual write bằng hai lời gọi độc lập nguy hiểm?
9. Feature flag nên đặt ở đâu và cần có vòng đời thế nào?
10. Shadow read phù hợp với query nào và vì sao không nên dùng cho command?
11. Làm sao bảo đảm một aggregate có một nguồn ghi chuẩn?
12. Những test nào bảo vệ facade, adapter và rollout router?
13. Metric nào cho biết có thể tăng traffic?
14. Khi nào tắt flag không còn đủ để rollback?
15. Điều kiện nào phải đạt trước khi xóa API hoặc schema cũ?

## 13. Kết luận

**Duy trì khả năng tương thích và kiểm soát giai đoạn mã cũ cùng tồn tại với mã mới** đòi hỏi giữ contract ở boundary, dịch request cũ qua compatibility facade, và để adapter mới làm việc với persistence legacy trong khi policy được chuyển vào domain/application. Thay schema theo expand–migrate–contract, rollout theo cohort và giữ một nguồn ghi chuẩn giúp giảm rủi ro trong giai đoạn chuyển tiếp.

Mỗi bước cần test contract, mapping và routing; theo dõi lỗi, latency, mismatch và dữ liệu chưa chuyển; đồng thời xác định trước điều kiện dừng và rollback. Chỉ xóa API, adapter hoặc schema cũ khi không còn consumer/writer phụ thuộc và dữ liệu đã được đối soát. Cách làm này cho phép hệ thống tiến hóa từng phần mà vẫn giữ dịch vụ ổn định trong suốt quá trình.
