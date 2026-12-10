# Định nghĩa API nội bộ để ngăn module truy cập trực tiếp dữ liệu của nhau

## 1. Mỗi module phải sở hữu dữ liệu và quy tắc của mình

Trong một hệ thống chia thành nhiều module, việc dùng chung database không có nghĩa các module được phép đọc và ghi trực tiếp bảng của nhau. Nếu module Orders truy vấn bảng **inventory_stock**, nó đang phụ thuộc vào schema, tên cột, quy tắc cập nhật và cách lưu trữ nội bộ của Inventory. Một thay đổi trong Inventory có thể buộc Orders sửa theo, dù capability nghiệp vụ không đổi.

Giải pháp là để module sở hữu dữ liệu cung cấp **API nội bộ theo capability nghiệp vụ**. Module khác gửi yêu cầu qua contract công khai và nhận kết quả đã được định nghĩa. Module sở hữu dữ liệu tự quyết định cách đọc, xác thực, cập nhật và lưu dữ liệu.

```mermaid
flowchart LR
    ORD["Orders module"]
    API["Inventory internal API"]
    UC["Inventory use case"]
    REPO["Inventory repository"]
    DB[("Inventory-owned tables")]
    ORD -->|"ReserveStockCommand"| API
    API --> UC --> REPO --> DB
    DB -. "Không cho Orders truy cập trực tiếp" .-> ORD
```

Bài thuộc chương **Mở rộng và tiến hóa** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Module tập trung tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể thiết kế contract nội bộ ổn định, giữ entity/repository/schema trong module sở hữu, gọi capability qua API và kiểm thử kiến trúc để phát hiện phụ thuộc xuyên module trái phép.

## 2. Dữ liệu nội bộ khác với API nội bộ

API nội bộ là contract giữa các module trong cùng ứng dụng hoặc modular monolith. Nó không nhất thiết là REST endpoint hay network service. Có thể là Java interface được inject qua composition root, application service hoặc message contract tùy kiến trúc.

| Thành phần | Được module khác sử dụng? | Lý do |
| --- | --- | --- |
| API command/result hoặc interface | Có | Là hợp đồng capability được công bố |
| Entity và aggregate nội bộ | Không | Module sở hữu phải kiểm soát invariant |
| Repository và ORM entity | Không | Là chi tiết lưu trữ |
| Bảng, view và câu SQL nội bộ | Không | Schema thuộc quyền sở hữu của module |
| Adapter database hoặc SDK | Không | Implementation có thể thay đổi |

Ví dụ, Orders cần giữ chỗ tồn kho. Nó chỉ cần hỏi Inventory: “Có thể giữ số lượng này cho SKU này không?” Orders không cần biết Inventory lưu available_quantity ở bảng nào, có dùng JPA hay Redis, hoặc entity tồn kho tên gì.

Contract nên diễn đạt ý định nghiệp vụ, có kiểu dữ liệu rõ và không làm lộ cấu trúc lưu trữ. Tránh trả Map, Object, ORM entity hoặc một collection có thể sửa trực tiếp.

## 3. Thiết kế API theo capability

Giả sử Inventory cung cấp khả năng giữ chỗ hàng. API công khai nằm trong package com.acme.inventory.api.

### 3.1. Command, result và port

```java
// inventory/api/ReserveStockCommand.java
package com.acme.inventory.api;

public record ReserveStockCommand(String sku, int quantity) {
    public ReserveStockCommand {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }
    }
}
```

```java
// inventory/api/ReservationStatus.java
package com.acme.inventory.api;

public enum ReservationStatus {
    RESERVED,
    INSUFFICIENT_STOCK,
    SKU_NOT_FOUND
}
```

```java
// inventory/api/ReservationResult.java
package com.acme.inventory.api;

import java.util.Objects;

public record ReservationResult(ReservationStatus status) {
    public ReservationResult {
        Objects.requireNonNull(status, "status");
    }
}
```

```java
// inventory/api/InventoryUnavailable.java
package com.acme.inventory.api;

public final class InventoryUnavailable extends RuntimeException {
    public InventoryUnavailable() {
        super("Dịch vụ tồn kho hiện không khả dụng");
    }
}
```

```java
// inventory/api/StockReservation.java
package com.acme.inventory.api;

/** Internal API: capability giữ chỗ tồn kho cho module khác. */
public interface StockReservation {
    ReservationResult reserve(ReserveStockCommand command);
}
```

API công bố ba kết quả có ý nghĩa đối với caller. **INSUFFICIENT_STOCK** và **SKU_NOT_FOUND** là kết quả nghiệp vụ dự kiến; lỗi kết nối database hoặc lỗi ngoài dự kiến cần đi theo cơ chế lỗi kỹ thuật đã thống nhất. Contract không chứa StockItem, InventoryRepository, tên bảng hay kiểu của ORM.

### 3.2. Cấu trúc package

Một cách tổ chức đơn giản:

```text
com.acme.inventory
├── api
│   ├── ReserveStockCommand
│   ├── ReservationResult
│   ├── ReservationStatus
│   ├── InventoryUnavailable
│   └── StockReservation
└── internal
    ├── StockItem
    ├── InventoryRepository
    ├── InventoryAccessException
    ├── InventoryModuleConfiguration
    └── StockReservationService

com.acme.orders
└── application
    └── PlaceOrderInteractor
```

Chỉ package inventory.api là contract được module khác sử dụng. Các class trong inventory.internal thuộc quyền sở hữu của Inventory; không biến chúng thành API chỉ vì chúng đang được khai báo public.

## 4. Giữ entity và repository trong module sở hữu

Inventory quản lý mô hình tồn kho và cách lưu trữ. Ví dụ domain model tối giản:

```java
// inventory/internal/StockItem.java
package com.acme.inventory.internal;

record StockItem(String sku, int availableQuantity) {
    StockItem {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        if (availableQuantity < 0) {
            throw new IllegalArgumentException("Tồn kho không thể âm");
        }
    }

    StockItem reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }
        if (quantity > availableQuantity) {
            throw new IllegalStateException("Không đủ tồn kho");
        }
        return new StockItem(sku, availableQuantity - quantity);
    }
}
```

```java
// inventory/internal/InventoryRepository.java
package com.acme.inventory.internal;

import java.util.Optional;

interface InventoryRepository {
    Optional<StockItem> findBySku(String sku);
    void save(StockItem item);
}
```

Repository là package-private vì chỉ service nội bộ cần sử dụng. Adapter JPA/SQL hiện thực repository trong module Inventory; Orders không được inject nó.

Adapter persistence chuyển lỗi framework/database thành exception nội bộ ổn định của Inventory, không để caller bên ngoài biết SQLException hoặc exception của ORM:

```java
// inventory/internal/InventoryAccessException.java
package com.acme.inventory.internal;

final class InventoryAccessException extends RuntimeException {
    InventoryAccessException(Throwable cause) {
        super(cause);
    }
}
```

### 4.1. Hiện thực API bằng use case nội bộ

```java
// inventory/internal/StockReservationService.java
package com.acme.inventory.internal;

import com.acme.inventory.api.ReservationResult;
import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import com.acme.inventory.api.InventoryUnavailable;
import com.acme.inventory.api.StockReservation;
import java.util.Objects;

final class StockReservationService implements StockReservation {
    private final InventoryRepository inventory;

    StockReservationService(InventoryRepository inventory) {
        this.inventory = Objects.requireNonNull(inventory);
    }

    @Override
    public ReservationResult reserve(ReserveStockCommand command) {
        Objects.requireNonNull(command, "command");

        try {
            var item = inventory.findBySku(command.sku());
            if (item.isEmpty()) {
                return new ReservationResult(ReservationStatus.SKU_NOT_FOUND);
            }

            StockItem current = item.orElseThrow();
            if (command.quantity() > current.availableQuantity()) {
                return new ReservationResult(
                        ReservationStatus.INSUFFICIENT_STOCK);
            }

            inventory.save(current.reserve(command.quantity()));
            return new ReservationResult(ReservationStatus.RESERVED);
        } catch (InventoryAccessException ex) {
            // Ghi root cause trong Inventory; không làm lộ kiểu exception nội bộ.
            throw new InventoryUnavailable();
        }
    }
}
```

Service dịch từ API command sang hành vi domain rồi lưu qua repository nội bộ. Caller chỉ nhận kết quả đã công bố. Root cause cần được ghi log trong Inventory với ngữ cảnh phù hợp; exception API không mang theo kiểu exception database để caller không thể phụ thuộc vào chi tiết nội bộ. Trong production, việc đọc và trừ tồn kho phải được bảo vệ bằng transaction và cơ chế concurrency phù hợp (optimistic locking, row lock hoặc câu lệnh cập nhật có điều kiện); ví dụ trên tập trung vào ranh giới module, chưa mô phỏng xử lý đồng thời.

### 4.2. Module tự lắp implementation

Composition root của Inventory tạo service nội bộ và chỉ đăng ký kiểu API. Ứng dụng có thể component-scan package gốc để nạp cấu hình module:

```java
// inventory/internal/InventoryModuleConfiguration.java
package com.acme.inventory.internal;

import com.acme.inventory.api.StockReservation;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InventoryModuleConfiguration {
    @Bean
    StockReservation stockReservation(InventoryRepository inventory) {
        return new StockReservationService(inventory);
    }
}
```

Bean public có kiểu trả về là StockReservation. Consumer chỉ cần inject interface API; nó không cần import configuration, service hoặc repository nội bộ. Cấu hình production của Inventory cũng đăng ký persistence adapter cho InventoryRepository trong cùng module.

## 5. Module khác chỉ gọi API

Orders cần giữ chỗ hàng khi đặt đơn. Use case phụ thuộc StockReservation, không phụ thuộc class nội bộ của Inventory:

```java
// orders/application/PlaceOrderOutcome.java
package com.acme.orders.application;

public enum PlaceOrderOutcome {
    ACCEPTED,
    OUT_OF_STOCK,
    UNKNOWN_SKU
}
```

```java
// orders/application/PlaceOrderInteractor.java
package com.acme.orders.application;

import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import com.acme.inventory.api.StockReservation;
import java.util.Objects;

public final class PlaceOrderInteractor {
    private final StockReservation stock;

    public PlaceOrderInteractor(StockReservation stock) {
        this.stock = Objects.requireNonNull(stock);
    }

    public PlaceOrderOutcome reserveForOrder(String sku, int quantity) {
        var result = stock.reserve(new ReserveStockCommand(sku, quantity));
        return switch (result.status()) {
            case RESERVED -> PlaceOrderOutcome.ACCEPTED;
            case INSUFFICIENT_STOCK -> PlaceOrderOutcome.OUT_OF_STOCK;
            case SKU_NOT_FOUND -> PlaceOrderOutcome.UNKNOWN_SKU;
        };
    }
}
```

Orders chuyển kết quả của Inventory thành ngôn ngữ của chính nó. Nếu Inventory thay JPA bằng một store khác hoặc đổi cách tổ chức bảng, PlaceOrderInteractor không cần biết. Nếu contract API thay đổi, đó là thay đổi có chủ đích cần được quản lý tương thích.

## 6. Kiểm thử API consumer bằng fake

Test của Orders không cần tạo Inventory database hoặc khởi động Inventory implementation. Fake chỉ cần thực hiện contract công khai:

```java
// orders/test/PlaceOrderInteractorTest.java
package com.acme.orders.application;

import com.acme.inventory.api.ReservationResult;
import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import com.acme.inventory.api.StockReservation;
import org.junit.jupiter.api.Test;
import java.util.concurrent.atomic.AtomicReference;
import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderInteractorTest {
    @Test
    void acceptsOrderWhenStockWasReserved() {
        StockReservation fake = command ->
                new ReservationResult(ReservationStatus.RESERVED);
        var useCase = new PlaceOrderInteractor(fake);

        var outcome = useCase.reserveForOrder("SKU-1", 2);

        assertEquals(PlaceOrderOutcome.ACCEPTED, outcome);
    }

    @Test
    void sendsTypedCommandThroughThePublishedApi() {
        var received = new AtomicReference<ReserveStockCommand>();
        StockReservation fake = command -> {
            received.set(command);
            return new ReservationResult(ReservationStatus.RESERVED);
        };
        var useCase = new PlaceOrderInteractor(fake);

        useCase.reserveForOrder("SKU-9", 4);

        assertEquals(new ReserveStockCommand("SKU-9", 4), received.get());
    }

    @Test
    void reportsOutOfStockWithoutKnowingInventoryModel() {
        StockReservation fake = command ->
                new ReservationResult(ReservationStatus.INSUFFICIENT_STOCK);
        var useCase = new PlaceOrderInteractor(fake);

        var outcome = useCase.reserveForOrder("SKU-1", 20);

        assertEquals(PlaceOrderOutcome.OUT_OF_STOCK, outcome);
    }

    @Test
    void mapsUnknownSkuToOrdersOutcome() {
        StockReservation fake = command ->
                new ReservationResult(ReservationStatus.SKU_NOT_FOUND);
        var useCase = new PlaceOrderInteractor(fake);

        var outcome = useCase.reserveForOrder("SKU-X", 1);

        assertEquals(PlaceOrderOutcome.UNKNOWN_SKU, outcome);
    }

    @Test
    void rejectsInvalidCommandBeforeCallingTheApi() {
        StockReservation fake = command -> {
            fail("API không được gọi với quantity không hợp lệ");
            return new ReservationResult(ReservationStatus.RESERVED);
        };
        var useCase = new PlaceOrderInteractor(fake);

        assertThrows(
                IllegalArgumentException.class,
                () -> useCase.reserveForOrder("SKU-1", 0));
    }
}
```

Test này chứng minh Orders sử dụng đúng contract. Nó không kiểm tra thuật toán trừ tồn kho; trách nhiệm đó thuộc test nội bộ của Inventory.

## 7. Kiểm thử implementation của module sở hữu

Inventory kiểm tra logic nội bộ bằng fake repository. Test đặt cùng package với implementation để có thể truy cập các class package-private:

```java
// inventory/test/StockReservationServiceTest.java
package com.acme.inventory.internal;

import com.acme.inventory.api.InventoryUnavailable;
import com.acme.inventory.api.ReservationStatus;
import com.acme.inventory.api.ReserveStockCommand;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class StockReservationServiceTest {
    static final class FakeInventoryRepository
            implements InventoryRepository {
        private final Map<String, StockItem> items = new HashMap<>();
        private int saveCalls;

        void add(StockItem item) {
            items.put(item.sku(), item);
        }

        @Override
        public Optional<StockItem> findBySku(String sku) {
            return Optional.ofNullable(items.get(sku));
        }

        @Override
        public void save(StockItem item) {
            saveCalls++;
            items.put(item.sku(), item);
        }

        StockItem stored(String sku) {
            return items.get(sku);
        }

        int saveCalls() {
            return saveCalls;
        }
    }

    @Test
    void reservesStockAndPersistsNewQuantity() {
        var repository = new FakeInventoryRepository();
        repository.add(new StockItem("SKU-1", 10));
        var service = new StockReservationService(repository);

        var result = service.reserve(new ReserveStockCommand("SKU-1", 3));

        assertEquals(ReservationStatus.RESERVED, result.status());
        assertEquals(7, repository.stored("SKU-1").availableQuantity());
        assertEquals(1, repository.saveCalls());
    }

    @Test
    void doesNotSaveWhenStockIsInsufficient() {
        var repository = new FakeInventoryRepository();
        repository.add(new StockItem("SKU-1", 2));
        var service = new StockReservationService(repository);

        var result = service.reserve(new ReserveStockCommand("SKU-1", 3));

        assertEquals(ReservationStatus.INSUFFICIENT_STOCK, result.status());
        assertEquals(2, repository.stored("SKU-1").availableQuantity());
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void reportsUnknownSkuWithoutSaving() {
        var repository = new FakeInventoryRepository();
        var service = new StockReservationService(repository);

        var result = service.reserve(new ReserveStockCommand("SKU-X", 1));

        assertEquals(ReservationStatus.SKU_NOT_FOUND, result.status());
        assertNull(repository.stored("SKU-X"));
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void translatesPersistenceFailureToPublishedApiException() {
        InventoryRepository brokenRepository = new InventoryRepository() {
            @Override
            public Optional<StockItem> findBySku(String sku) {
                throw new InventoryAccessException(
                        new RuntimeException("database unavailable"));
            }

            @Override
            public void save(StockItem item) {
                fail("Không được ghi khi thao tác đọc đã thất bại");
            }
        };
        var service = new StockReservationService(brokenRepository);

        assertThrows(
                InventoryUnavailable.class,
                () -> service.reserve(new ReserveStockCommand("SKU-1", 1)));
    }
}
```

Hai nhóm test có mục tiêu khác nhau: Orders kiểm tra cách dùng API; Inventory kiểm tra quy tắc và side effect nội bộ. Nhờ tách biệt, một thay đổi trong persistence của Inventory không buộc test của Orders phải sửa.

## 8. Dùng kiểm thử kiến trúc để ngăn truy cập xuyên module

Code review có thể bỏ sót một import trực tiếp tới inventory.internal. Một architecture test giúp biến quy tắc module thành kiểm tra tự động.

Thêm ArchUnit vào test dependencies (ví dụ Gradle):

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
```

```java
// architecture/test/ModuleBoundaryTest.java
package com.acme.architecture;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ModuleBoundaryTest {
    @Test
    void ordersMustNotDependOnInventoryInternals() {
        JavaClasses classes = new ClassFileImporter()
                .importPackages("com.acme");

        ArchRule rule = noClasses()
                .that().resideInAPackage("com.acme.orders..")
                .should().dependOnClassesThat()
                .resideInAPackage("com.acme.inventory.internal..");

        rule.check(classes);
    }
}
```

Test sẽ thất bại nếu code trong Orders import hoặc gọi class thuộc package nội bộ Inventory. Orders vẫn có thể phụ thuộc com.acme.inventory.api. Có thể mở rộng rule tương tự cho package persistence, entity ORM hoặc adapter nếu module tổ chức các package đó riêng.

Một architecture test không thay thế review contract. Nó kiểm tra chiều phụ thuộc package; reviewer vẫn cần đánh giá API có lộ dữ liệu nội bộ qua DTO, mutable object hoặc kiểu persistence hay không.

ArchUnit bảo vệ dependency trong source code, nhưng không thể ngăn một module dùng JDBC và tự viết SQL tới bảng của module khác nếu cả hai đang dùng chung database credential. Với hệ thống cần ranh giới mạnh hơn, dùng schema/database riêng hoặc quyền database chỉ cho phép module sở hữu ghi/đọc dữ liệu của mình. Có thể đặt adapter persistence dưới package inventory.internal để rule trên bao phủ cả implementation lưu trữ.

## 9. Quản lý thay đổi API nội bộ

API nội bộ cũng cần được tiến hóa có kiểm soát. Khi contract được nhiều module sử dụng, thay đổi field hoặc semantics có thể ảnh hưởng nhiều caller.

- Ưu tiên thêm field tùy chọn hoặc method mới khi có default semantics rõ; không thêm dữ liệu chỉ vì “có thể cần”.
- Không đổi ý nghĩa của enum/result hiện có mà không đánh giá caller.
- Khi cần breaking change, tìm tất cả consumer, chuyển đổi theo từng bước và xóa contract cũ sau khi không còn caller.
- Giữ DTO bất biến, nhỏ và có validation ở boundary.
- Không trả entity hoặc collection nội bộ có thể bị caller sửa.
- Ghi rõ semantics của lỗi, transaction và idempotency trong contract.

API giữ chỗ tồn kho thực tế có thể cần reservationId để chống trừ kho hai lần khi request được retry. Chỉ thêm trường đó khi xác định được semantics: cùng một ID lặp lại trả kết quả cũ, còn cùng ID với payload khác phải bị từ chối. Không chỉ thêm một Map metadata chung để trì hoãn quyết định contract.

## 10. Transaction và quyền sở hữu dữ liệu

Một API nội bộ không tự giải quyết mọi vấn đề phân tán. Nếu Orders và Inventory dùng chung một database, transaction boundary vẫn phải do kiến trúc xác định. Nếu mỗi module có store riêng, không nên mở transaction xuyên module như thể hai module là một repository.

Với thao tác giữ chỗ tồn kho, Inventory phải bảo đảm kiểm tra và cập nhật số lượng là nguyên tử. Một câu lệnh cập nhật có điều kiện hoặc locking phù hợp có thể cần thiết để hai request đồng thời không cùng giữ chỗ số hàng cuối cùng.

Nếu quy trình đặt hàng cần phối hợp nhiều module và không thể dùng một transaction nguyên tử, cân nhắc workflow/saga, trạng thái chờ và hành động bù trừ. Không để Orders sửa trực tiếp bảng Inventory nhằm “đơn giản hóa” phối hợp; điều đó phá quyền sở hữu dữ liệu và khiến invariant khó bảo vệ.

## 11. Lỗi thường gặp

| Phản mẫu | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Orders query bảng Inventory trực tiếp | Phụ thuộc schema và invariant của module khác | Gọi API capability |
| Trả JPA entity qua API | Rò lazy loading, mapping và mutable state | Trả DTO/record contract |
| Công khai repository để tiện tái sử dụng | Caller bỏ qua use case và quy tắc domain | Giữ repository trong module sở hữu |
| Dùng API chung getData trả Map | Contract mơ hồ, khó kiểm tra và tiến hóa | Command/result có kiểu và semantics rõ |
| Để module gọi class internal | Phụ thuộc implementation | Chỉ phụ thuộc package API |
| Dùng chung bảng để tránh API | Các module cùng ghi và tranh chấp invariant | Một module sở hữu mỗi tập dữ liệu |
| Thêm version/abstraction quá sớm | Tăng chi phí duy trì | Chỉ version hóa khi có consumer và nhu cầu tương thích |

## 12. Checklist thiết kế module API

1. Mỗi tập dữ liệu có một module sở hữu rõ ràng?
2. Caller diễn đạt nhu cầu qua capability nghiệp vụ?
3. API chỉ công bố command, result và interface cần thiết?
4. Entity, repository, ORM model và schema vẫn ở trong module sở hữu?
5. DTO bất biến, có kiểu rõ và không mang reference tới object nội bộ?
6. Kết quả nghiệp vụ được phân biệt với lỗi kỹ thuật?
7. Consumer test chỉ cần fake API contract?
8. Owner module test riêng domain logic và persistence adapter?
9. Architecture test ngăn dependency tới package nội bộ?
10. Transaction, concurrency và idempotency có semantics phù hợp?

## 13. Bài tập tự đánh giá

**Bài tập A — Quyền sở hữu.** Orders cần biết số lượng tồn kho. Vì sao truy vấn trực tiếp bảng inventory_stock là rủi ro?

*Gợi ý:* Orders phụ thuộc schema và có thể đọc dữ liệu không phản ánh quy tắc giữ chỗ. Inventory nên cung cấp capability phù hợp.

**Bài tập B — Thiết kế contract.** API giữ chỗ nên trả StockItem hay ReservationResult?

*Gợi ý:* Trả result mô tả outcome nghiệp vụ. StockItem là model nội bộ, không phải dữ liệu caller cần sở hữu.

**Bài tập C — Kiểm thử.** Test Orders cần xác minh mapping INSUFFICIENT_STOCK thành OUT_OF_STOCK. Có cần khởi tạo database Inventory không?

*Gợi ý:* Không. Dùng fake StockReservation; Inventory tự kiểm tra database trong integration test của nó.

**Bài tập D — Ngăn vi phạm.** Làm sao phát hiện một developer import com.acme.inventory.internal.StockItem vào Orders?

*Gợi ý:* Dùng ArchUnit rule cấm package Orders phụ thuộc package Inventory internal, kết hợp code review contract.

## 14. Ghi nhớ

**Module sở hữu dữ liệu phải sở hữu cả quy tắc thay đổi dữ liệu đó.** Module khác giao tiếp qua API nội bộ mô tả capability, command và result; entity, repository, ORM và schema được giữ trong module chủ quản.

Kiểm thử consumer bằng fake contract, kiểm thử implementation tại module sở hữu và dùng architecture test để ngăn dependency xuyên module. Khi cần phối hợp transaction hoặc retry, định nghĩa semantics rõ ràng thay vì cho caller ghi trực tiếp vào dữ liệu của nhau. Cách này giữ các module có thể tiến hóa độc lập và duy trì Dependency Rule.
