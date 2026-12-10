# Tách module nghiệp vụ dựa trên độ kết dính và phụ thuộc thực tế

Tách module trong Clean Architecture là quyết định về quyền sở hữu nghiệp vụ và hướng phụ thuộc, không chỉ là chuyển class sang package khác. Một module tốt gom những quy tắc thường thay đổi cùng nhau, sở hữu dữ liệu và hành vi nhất quán, đồng thời cung cấp hợp đồng rõ ràng cho phần còn lại của hệ thống. Ranh giới nên phản ánh cách nghiệp vụ vận hành thực tế thay vì sơ đồ tổ chức hoặc tên bảng database.

Mục tiêu là tăng độ kết dính bên trong module (high cohesion), giảm phụ thuộc chéo (low coupling) và giữ Dependency Rule: mã lõi phụ thuộc vào hợp đồng ổn định của phía trong; chi tiết kỹ thuật và tích hợp nằm ở phía ngoài. Tách quá ít khiến module thành một khối khó thay đổi; tách quá nhiều tạo ra nhiều lời gọi, mapping và giao dịch xuyên module không cần thiết.

## 1. Tìm ranh giới từ lý do thay đổi

Hãy bắt đầu bằng việc tìm hiểu những thay đổi thực tế trong hệ thống:

- Những quy tắc nào thường được sửa cùng nhau trong một yêu cầu nghiệp vụ?
- Class, bảng và API nào thường cùng thay đổi trong một pull request?
- Nhóm nào chịu trách nhiệm giải thích và quyết định các quy tắc đó?
- Dữ liệu nào cần được cập nhật nguyên tử để bảo vệ một invariant?
- Những module nào gọi nhau thường xuyên, theo hướng nào và vì mục đích gì?
- Một thay đổi ở module này có buộc module khác hiểu chi tiết nội bộ của nó không?

Lịch sử commit, pull request, incident và luồng request cung cấp bằng chứng tốt hơn việc chỉ nhìn cấu trúc thư mục. Nếu `Order`, `PriceCalculator` và `PromotionRule` luôn thay đổi cùng nhau vì cùng một chính sách định giá đơn hàng, chúng có thể thuộc một ranh giới nghiệp vụ. Nếu `ProductCatalog` thay đổi độc lập theo quy trình quản lý danh mục, nó có thể là module riêng.

| Tín hiệu | Gợi ý về ranh giới |
| --- | --- |
| Quy tắc và dữ liệu thường thay đổi cùng nhau | Có thể thuộc cùng module |
| Cùng một invariant cần bảo vệ trong một transaction | Nên cân nhắc cùng aggregate hoặc cùng module sở hữu thao tác |
| Có ngôn ngữ nghiệp vụ và vòng đời riêng | Có thể là bounded context/module riêng |
| Nhiều caller cần truy cập dữ liệu nội bộ trực tiếp | Boundary chưa rõ hoặc API module chưa đủ |
| Phụ thuộc vòng hoặc gọi qua lại liên tục | Ranh giới có thể đang chia sai hoặc thiếu abstraction |
| Giao tiếp ít, qua hợp đồng ổn định | Dấu hiệu tốt của module độc lập |

Không dùng số lượng class, số dòng code hoặc số bảng làm tiêu chí duy nhất. Một module ít class nhưng chứa quy tắc quan trọng vẫn có thể cần ranh giới riêng; một module lớn nhưng các quy tắc luôn thay đổi cùng nhau có thể nên giữ chung.

## 2. Phân biệt cohesion, coupling và quyền sở hữu dữ liệu

**Cohesion** thể hiện các thành phần trong module có cùng phục vụ một năng lực nghiệp vụ hay không. Module `Ordering` có thể sở hữu tạo đơn, xác nhận đơn và quy tắc trạng thái đơn vì các hành vi đó cùng bảo vệ vòng đời của một đơn hàng.

**Coupling** thể hiện mức độ một module phải biết về module khác. Phụ thuộc vào một interface nhỏ như `ProductCatalogQuery` thường ít ràng buộc hơn việc đọc trực tiếp entity ORM, bảng hoặc class nội bộ của Catalog.

**Data ownership** xác định module nào có quyền thay đổi dữ liệu. Module khác có thể nhận dữ liệu qua API hoặc event, nhưng không nên tự ghi vào bảng nội bộ của module sở hữu. Nếu hai module thường xuyên cần cập nhật chung một invariant trong một transaction, hãy xem lại ranh giới trước khi tách chúng thành hai module độc lập.

## 3. Ví dụ: từ module bán hàng lớn thành các module có trách nhiệm rõ

Giả sử một ứng dụng ban đầu có package `sales` chứa:

- Quản lý sản phẩm, SKU, trạng thái bán và tra cứu thông tin danh mục.
- Tạo đơn, tính tổng, áp dụng giảm giá và quản lý vòng đời đơn.
- Tạo shipment, chọn đơn vị vận chuyển và theo dõi giao hàng.

Sau khi xem lịch sử thay đổi, nhóm nhận thấy danh mục sản phẩm thay đổi theo quy trình merchandising; đơn hàng thay đổi theo quy tắc bán hàng và thanh toán; fulfillment thay đổi theo hãng vận chuyển và quy trình kho. Có thể hình thành ba module trong cùng một modular monolith:

```mermaid
flowchart LR
    A[HTTP / Message adapters] --> O[Ordering]
    O -->|ProductCatalogQuery| C[Catalog]
    O -->|OrderPlaced event| F[Fulfillment]
    C --> CD[(Catalog data)]
    O --> OD[(Order data)]
    F --> FD[(Fulfillment data)]
```

Mỗi module sở hữu dữ liệu riêng. `Ordering` hỏi Catalog thông tin cần thiết khi tạo đơn, rồi lưu snapshot tên sản phẩm, SKU và đơn giá đã áp dụng vào dòng đơn. Sau khi đơn được xác nhận, Ordering phát `OrderPlaced`; Fulfillment nhận event và tạo shipment trong mô hình riêng. Fulfillment không sửa bảng đơn hàng và không cần phụ thuộc vào entity `Order`.

Điểm quan trọng là snapshot giá thuộc đơn hàng sau khi chốt. Khi giá catalog đổi ngày hôm sau, tổng tiền của đơn cũ không được tự thay đổi. Điều này cho thấy ranh giới dữ liệu được xác định bởi quy tắc nghiệp vụ và thời điểm sở hữu giá trị.

## 4. Thiết kế API module thay vì chia sẻ class nội bộ

Ví dụ Catalog công bố một API truy vấn nhỏ:

```java
// Hợp đồng công khai của module Catalog
package com.acme.catalog.api;

import java.util.Optional;

public interface ProductCatalogQuery {
    Optional<SellableProduct> findSellableProduct(String sku);
}

public record SellableProduct(
    String sku,
    String displayName,
    Money currentUnitPrice
) {}
```

Ordering sử dụng hợp đồng đó để tạo snapshot thuộc domain của mình:

```java
package com.acme.ordering.application;

import com.acme.catalog.api.ProductCatalogQuery;

public final class CreateOrderService {
    private final ProductCatalogQuery catalog;
    private final OrderRepository orders;

    public CreateOrderService(ProductCatalogQuery catalog, OrderRepository orders) {
        this.catalog = catalog;
        this.orders = orders;
    }

    public OrderId create(CreateOrderCommand command) {
        var lines = command.items().stream().map(item -> {
            var product = catalog.findSellableProduct(item.sku())
                .orElseThrow(() -> new ProductNotSellable(item.sku()));
            return new OrderLineSnapshot(
                product.sku(), product.displayName(),
                product.currentUnitPrice(), item.quantity()
            );
        }).toList();

        Order order = Order.create(command.customerId(), lines);
        orders.save(order);
        return order.id();
    }
}
```

`OrderLineSnapshot`, `OrderRepository`, `Order` và `CreateOrderCommand` là các kiểu do Ordering sở hữu. Ordering không lấy `ProductEntity` hoặc `ProductJpaRepository` từ Catalog. Trong dự án thực, cần quyết định rõ API đồng bộ trả giá hiện tại hay một quote có thời hạn; nếu giá có thể thay đổi giữa lúc báo giá và lúc thanh toán, quy tắc xác nhận giá phải được thể hiện trong hợp đồng.

Với Fulfillment, hợp đồng tích hợp có thể là event bất biến:

```java
public record OrderPlaced(
    String eventId,
    String orderId,
    String destination,
    List<ShipmentLine> lines
) {}

public record ShipmentLine(String sku, int quantity) {}
```

Event chứa dữ liệu Fulfillment cần để bắt đầu công việc, không phải toàn bộ aggregate của Ordering. Trong hệ thống cần đảm bảo không mất event, hãy ghi event vào outbox cùng transaction xác nhận đơn; relay gửi event sau commit. Consumer Fulfillment xử lý idempotent vì message có thể được giao lại.

## 5. Kiểm tra dependency direction tự động

Đặt package theo module và phân tách API công khai khỏi implementation:

```text
com.acme.catalog.api
com.acme.catalog.domain
com.acme.catalog.infrastructure
com.acme.ordering.api
com.acme.ordering.application
com.acme.ordering.domain
com.acme.ordering.infrastructure
com.acme.fulfillment.api
com.acme.fulfillment.application
com.acme.fulfillment.domain
com.acme.fulfillment.infrastructure
```

ArchUnit có thể xác nhận Ordering không phụ thuộc vào package implementation của Catalog và không có dependency vòng giữa các module:

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class ModuleBoundaryTest {
    @ArchTest
    static final ArchRule ordering_uses_only_catalog_api =
        noClasses()
            .that().resideInAPackage("com.acme.ordering..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("com.acme.catalog.domain..",
                                "com.acme.catalog.infrastructure..");

    @ArchTest
    static final ArchRule business_modules_are_acyclic =
        slices().matching("com.acme.(*)..")
            .should().beFreeOfCycles();
}
```

Pattern `com.acme.(*)..` cần khớp với cấu trúc package thực tế; nếu API và implementation được tổ chức trong các module build riêng, nên dùng thêm cấu hình build để giới hạn dependency ở mức module. ArchUnit kiểm tra bytecode đã import, nên test phải quét đủ module production trong phạm vi.

## 6. Kiểm thử hợp đồng và quyền sở hữu dữ liệu

Architecture test xác nhận hướng phụ thuộc, nhưng không chứng minh API module giữ đúng ý nghĩa nghiệp vụ. Bổ sung test cho hợp đồng và hành vi:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CreateOrderServiceTest {
    @Test
    void stores_price_snapshot_returned_by_catalog() {
        ProductCatalogQuery catalog = sku -> Optional.of(
            new SellableProduct(
                sku, "Keyboard", new Money(new BigDecimal("800000"), "VND")
            )
        );
        var orders = new InMemoryOrderRepository();
        var useCase = new CreateOrderService(catalog, orders);

        var id = useCase.create(new CreateOrderCommand(
            "customer-1", List.of(new CreateOrderItem("KB-1", 1))
        ));

        var saved = orders.findById(id).orElseThrow();
        assertEquals("Keyboard", saved.lines().get(0).productName());
        assertEquals(new BigDecimal("800000"),
            saved.lines().get(0).unitPrice().amount());
    }

    @Test
    void refuses_unknown_product_without_saving_order() {
        ProductCatalogQuery catalog = sku -> Optional.empty();
        var orders = new InMemoryOrderRepository();
        var useCase = new CreateOrderService(catalog, orders);

        assertThrows(ProductNotSellable.class, () -> useCase.create(
            new CreateOrderCommand("customer-1", List.of(new CreateOrderItem("BAD", 1)))
        ));

        assertTrue(orders.all().isEmpty());
    }
}
```

`InMemoryOrderRepository` là fake trong test source set. Trong dự án thực, bổ sung các nhóm kiểm thử sau:

- **Contract test:** xác nhận API Catalog trả đúng ý nghĩa của sản phẩm có thể bán, giá và currency; thay đổi field nội bộ không phá consumer.
- **Module integration test:** khởi tạo module với adapter thật hoặc test adapter, xác nhận wiring và transaction trong phạm vi module.
- **Event contract test:** xác nhận schema `OrderPlaced` tương thích consumer và có versioning khi thay đổi.
- **Data ownership test:** xác nhận Fulfillment không ghi bảng của Ordering, Catalog không sửa snapshot đơn hàng.
- **Consumer idempotency test:** cùng `eventId` được giao hai lần nhưng chỉ tạo một shipment.

## 7. Tách module theo từng bước

Không cần chuyển tất cả cùng lúc. Có thể thực hiện theo trình tự:

1. **Lập bản đồ phụ thuộc:** tìm caller, package, bảng, event và luồng transaction liên quan đến năng lực nghiệp vụ.
2. **Xác định chủ sở hữu:** chọn module sở hữu quy tắc và dữ liệu; ghi rõ API công khai và các kiểu nội bộ.
3. **Tạo facade/port:** chuyển consumer sang hợp đồng công khai trước khi di chuyển implementation.
4. **Đưa implementation vào module sở hữu:** giữ adapter hiện có, chỉ đổi nơi đặt và ánh xạ qua boundary.
5. **Loại bỏ truy cập xuyên module:** thay import class nội bộ hoặc truy vấn bảng trực tiếp bằng API/event.
6. **Thêm architecture và contract tests:** chặn dependency mới, xác nhận hành vi ở boundary.
7. **Quan sát và điều chỉnh:** theo dõi số lời gọi chéo, lỗi tích hợp, transaction xuyên module và thay đổi phải sửa nhiều module.

Nếu một thao tác thường xuyên cần transaction nguyên tử trên dữ liệu của hai module, đừng vội tách database hoặc module vật lý. Có thể giữ chúng trong cùng một deployable modular monolith nhưng làm rõ ownership trước; hoặc thiết kế workflow/eventual consistency nếu nghiệp vụ cho phép. Tách package, tách build module và tách microservice là ba quyết định khác nhau, không cần thực hiện cùng lúc.

## 8. Khi nào nên giữ chung và khi nào nên tách

| Tình huống | Hướng quyết định |
| --- | --- |
| Hai nhóm quy tắc thường thay đổi cùng nhau và bảo vệ một invariant chung | Giữ cùng module hoặc cùng aggregate boundary |
| Một nhóm nghiệp vụ có thuật ngữ, vòng đời, dữ liệu và owner riêng | Cân nhắc module riêng |
| Module khác cần đọc một vài thông tin ổn định | Công bố query API hoặc read model |
| Module khác cần phản ứng với một sự kiện đã xảy ra | Dùng domain/integration event phù hợp |
| Hai module gọi nhau qua lại để hoàn tất một thao tác đơn giản | Xem lại ranh giới và quyền sở hữu use case |
| Chia module chỉ để giảm kích thước folder | Chưa đủ lý do để tách |

## 9. Checklist review ranh giới module

- Module có một năng lực nghiệp vụ và lý do thay đổi dễ giải thích.
- Quy tắc và dữ liệu cần nhất quán cùng nhau có owner rõ ràng.
- Consumer chỉ dùng API/event công khai, không truy cập entity hoặc bảng nội bộ.
- Dependency direction không có chu trình và được kiểm tra trong CI.
- Contract test bảo vệ ý nghĩa của API và event.
- Transaction xuyên module, retry, idempotency và eventual consistency được quyết định rõ.
- Có bằng chứng từ lịch sử thay đổi và vận hành cho thấy ranh giới mới giảm coupling.

Một module tốt không chỉ có thư mục riêng; nó sở hữu một phần nghiệp vụ có ý nghĩa, kiểm soát dữ liệu của mình và giao tiếp qua hợp đồng ổn định. Dựa vào độ kết dính và phụ thuộc thực tế giúp nhóm chọn ranh giới vừa đủ, mở rộng hệ thống mà không tạo ra mạng lưới module phụ thuộc lẫn nhau.
