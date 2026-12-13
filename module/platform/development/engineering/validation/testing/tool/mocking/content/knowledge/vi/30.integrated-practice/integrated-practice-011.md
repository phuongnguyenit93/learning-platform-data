# Lập ma trận kịch bản và xác định phần còn cần bằng chứng tích hợp

Khi hoàn thành một loạt unit test bằng Mockito, ta thường biết các trường hợp **service trả đúng kết quả khi dependency trả một phản hồi đã được lập trình**. Nhưng một bộ mock xanh không tự chứng minh rằng HTTP client gửi đúng payload, repository thực có transaction an toàn, message broker sẽ nhận event hoặc hai request đồng thời không giữ quá số hàng tồn kho. Ngược lại, một integration test chạy với database thật cũng không nhất thiết bảo vệ đầy đủ các nhánh tính toán và ngoại lệ nghiệp vụ.

Trong bài thực hành tổng hợp này, ta sẽ biến yêu cầu thành **ma trận kịch bản có thể truy vết**: mỗi dòng nêu đầu vào, phản hồi dependency, hành vi kỳ vọng, bài test cần có, điều bài test chứng minh được và **khoảng trống bằng chứng** vẫn còn. Từ đó lựa chọn mock, stub, fake, spy hoặc integration/contract test theo ranh giới thích hợp, thay vì mặc định dùng cùng một công cụ cho tất cả.

> **Thông điệp chính:** “Unit test xanh” là một bằng chứng có giới hạn và rất có giá trị, không phải chứng nhận toàn bộ workflow production hoạt động đúng. Hãy **ghi rõ giới hạn**, chỉ định test ở tầng phù hợp và theo dõi phần chưa kiểm chứng cho đến khi có bằng chứng thực.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân rã một use case Java thành các **quy tắc và ranh giới phụ thuộc** có thể kiểm thử.
2. Lập ma trận kịch bản với mã định danh, đầu vào, phản hồi giả lập, expected outcome và side effect.
3. Phân loại test theo **unit, adapter, contract, integration và end-to-end (E2E)**.
4. Xác định khi nào Mockito mock/stub đủ chứng minh một quy tắc và khi nào cần hệ thống thật.
5. Viết unit test JUnit Jupiter với Mockito, `verify` và `ArgumentCaptor` mà không mock chính SUT.
6. Chọn fake có state khi cần kiểm thử nhiều thao tác, đồng thời không suy rộng kết quả fake sang database thật.
7. Ưu tiên các kịch bản failure, timeout, idempotency, dữ liệu sai và đồng thời theo rủi ro nghiệp vụ.
8. Tách **thiếu test**, **thiếu hạ tầng để chạy test** và **thiếu cơ chế production cần thiết**.
9. Lập sổ theo dõi bằng chứng còn thiếu, người chịu trách nhiệm, điều kiện chấp nhận và mức rủi ro.
10. Kiểm tra ma trận chống lại việc verify quá chi tiết hoặc stubbing quá rộng khiến test dễ vỡ.
11. Thiết kế một bộ smoke/canary và lịch chạy CI hợp lý cho các tầng.
12. Bàn giao nhận định “đã chứng minh”, “giả định” và “chưa chứng minh” một cách trung thực.

## 2. Ba tầng câu hỏi trước khi viết test

| Câu hỏi | Ví dụ | Bằng chứng phù hợp |
| --- | --- | --- |
| **Quy tắc nghiệp vụ có đúng không?** | Tổng tiền = đơn giá × số lượng | Unit test trên service thật |
| **Adapter giao tiếp đúng giao thức không?** | POST giữ hàng có header idempotency và JSON đúng | HTTP stub/contract test |
| **Hạ tầng và nhiều thành phần phối hợp đúng không?** | DB lưu đơn và event không bị mất sau crash | Integration/system test với thiết kế transaction/outbox phù hợp |

Các tầng **bổ sung**, không thay thế hoàn toàn nhau. Không cần khởi động database để kiểm tra `Math.multiplyExact`; cũng không được dùng `verify(repository).save(...)` để kết luận một transaction thực sự commit thành công.

### “Coverage 100%” chưa đồng nghĩa “có đủ bằng chứng”

Code coverage phản ánh dòng/nhánh được thực thi trong tập test; nó **không** chứng minh assertion đủ mạnh, mock đúng hợp đồng hoặc failure mode của hạ tầng đã được kiểm tra. Một unit test có thể chạm mọi dòng của `OrderSubmissionService` với response giả, trong khi chưa có bài nào kiểm tra JSON, SQL hoặc race condition.

## 3. Use case xuyên suốt: lập đơn và giữ tồn kho

Giả định hệ thống bán hàng có workflow đồng bộ:

1. Nhận `orderId`, `sku` và `quantity`.
2. Tra đơn giá qua `PriceCatalog`.
3. Xác thực currency VND, SKU khớp, đơn giá không âm.
4. Tính tổng tiền với phép toán kiểm tra overflow.
5. Xin giữ tồn kho qua `StockGateway`.
6. Khi có mã giữ hàng, lưu đơn vào `OrderStore`.
7. Gửi event `OrderSubmitted` qua `OrderPublisher`.
8. Trả receipt cho caller.

Đây là workflow **có tác dụng phụ** và hữu ích để học giới hạn của test double. Đặc biệt, nếu giữ hàng thành công nhưng lưu DB thất bại, hệ thống minh họa **chưa có compensation/lease recovery**. Nếu lưu DB thành công nhưng publish thất bại, hệ thống **chưa có transactional outbox**. Ta sẽ ghi hai điểm đó thành **rủi ro kiến trúc chưa được giải quyết**, thay vì giả vờ một unit test Mockito có thể xóa bỏ chúng.

### Biên giới được phép mock

```mermaid
flowchart TD
    T["JUnit 5 / Mockito unit test"] --> S["OrderSubmissionService thật"]
    S --> P["PriceCatalog"]
    S --> K["StockGateway"]
    S --> D["OrderStore"]
    S --> E["OrderPublisher"]
    P -. "Production" .-> PP["HTTP/catalog adapter"]
    K -. "Production" .-> KK["Inventory adapter"]
    D -. "Production" .-> DD["SQL database"]
    E -. "Production" .-> EE["Message broker"]
```

Trong unit test, **SUT là `OrderSubmissionService` thật**, còn bốn port được thay bằng mock hoặc fake. Ở test adapter và integration, thay các mock đó bằng implementation thực với phụ thuộc test có kiểm soát.

## 4. Model Java 17 và hợp đồng dữ liệu

```java
import java.util.Optional;

record PlaceOrderRequest(
        String orderId,
        String sku,
        int quantity) {}

record UnitQuote(
        String sku,
        long unitPriceMinor,
        String currency) {}

record StockHold(String holdId) {}

record StoredOrder(
        String orderId,
        String sku,
        int quantity,
        long totalMinor,
        String holdId) {}

record OrderSubmitted(
        String orderId,
        long totalMinor,
        String holdId) {}

record PlaceOrderReceipt(
        String orderId,
        long totalMinor,
        String holdId) {}

interface PriceCatalog {
    Optional<UnitQuote> quoteFor(String sku);
}

interface StockGateway {
    Optional<StockHold> hold(
            String sku, int quantity, String orderId);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface OrderPublisher {
    void orderSubmitted(OrderSubmitted event);
}
```

**Giải thích:**

- `PriceCatalog.quoteFor(...)` trả `Optional.empty()` nếu không có giá.
- `StockGateway.hold(...)` trả `Optional.empty()` nếu không thể giữ hàng.
- `OrderStore.save(...)` và `OrderPublisher.orderSubmitted(...)` là method `void`: sự thành công ở unit test chỉ biểu diễn rằng lời gọi mock diễn ra **mà không ném exception**.
- `StoredOrder`, `OrderSubmitted` và `PlaceOrderReceipt` là `record` có equality theo nội dung. Chúng **nên là object thật** trong test.
- `unitPriceMinor`/`totalMinor` được hiểu là số đồng VND trong **ví dụ này**. Ứng dụng đa tiền tệ cần biểu diễn currency/rounding đúng hợp đồng thực tế.

### Exception nghiệp vụ

```java
final class MissingPriceException extends RuntimeException {
    MissingPriceException(String sku) {
        super("Không tìm thấy giá cho SKU: " + sku);
    }
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Không giữ được tồn kho cho SKU: " + sku);
    }
}
```

Test sẽ assert **loại exception** và side effect bị cấm, thay vì bắt `Exception.class` quá rộng khiến một NPE do fixture sai có thể vô tình làm test xanh.

## 5. Service thật, đơn giản nhưng đủ điểm tích hợp

```java
import java.util.Objects;
import java.util.Optional;

final class OrderSubmissionService {
    private final PriceCatalog prices;
    private final StockGateway stock;
    private final OrderStore orders;
    private final OrderPublisher publisher;

    OrderSubmissionService(
            PriceCatalog prices,
            StockGateway stock,
            OrderStore orders,
            OrderPublisher publisher) {
        this.prices = Objects.requireNonNull(prices);
        this.stock = Objects.requireNonNull(stock);
        this.orders = Objects.requireNonNull(orders);
        this.publisher = Objects.requireNonNull(publisher);
    }

    PlaceOrderReceipt place(PlaceOrderRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Yêu cầu lập đơn không hợp lệ");
        }

        Optional<UnitQuote> quoteResult =
                prices.quoteFor(request.sku());
        if (quoteResult == null) {
            throw new IllegalStateException(
                    "PriceCatalog phải trả Optional không-null");
        }
        UnitQuote quote = quoteResult.orElseThrow(
                () -> new MissingPriceException(request.sku()));

        if (!request.sku().equals(quote.sku())
                || !"VND".equals(quote.currency())
                || quote.unitPriceMinor() < 0) {
            throw new IllegalStateException(
                    "Dữ liệu báo giá không hợp lệ");
        }

        long total = Math.multiplyExact(
                quote.unitPriceMinor(), request.quantity());

        Optional<StockHold> holdResult = stock.hold(
                request.sku(),
                request.quantity(),
                request.orderId());
        if (holdResult == null) {
            throw new IllegalStateException(
                    "StockGateway phải trả Optional không-null");
        }
        StockHold hold = holdResult.orElseThrow(
                () -> new OutOfStockException(request.sku()));
        if (hold.holdId() == null || hold.holdId().isBlank()) {
            throw new IllegalStateException(
                    "Mã giữ hàng không hợp lệ");
        }

        StoredOrder row = new StoredOrder(
                request.orderId(),
                request.sku(),
                request.quantity(),
                total,
                hold.holdId());
        orders.save(row);
        publisher.orderSubmitted(new OrderSubmitted(
                request.orderId(), total, hold.holdId()));

        return new PlaceOrderReceipt(
                request.orderId(), total, hold.holdId());
    }
}
```

Các guard làm rõ kết quả giả `Optional.empty()` khác với **dependency vi phạm hợp đồng và trả chính `null`**. Không phải mọi project đều dùng exception như vậy; đây là **hợp đồng được định nghĩa cho bài thực hành**.

## 6. Hạn chế quan trọng của service minh họa

Service trên **không**:

- Bảo đảm `orders.save(...)` và `publisher.orderSubmitted(...)` nguyên tử.
- Release lại `StockHold` khi lưu đơn thất bại.
- Bảo đảm retry cùng `orderId` không tạo nhiều lần giữ hàng.
- Bảo đảm `StockGateway` không over-reserve dưới tải đồng thời.
- Phân biệt lỗi timeout chưa rõ kết quả với lỗi chắc chắn chưa xảy ra.
- Bảo đảm event được broker nhận bền vững hoặc consumer không xử lý trùng.
- Chứng minh hệ thống có thể khôi phục sau crash giữa các bước.

**Đây không chỉ là “thiếu test”.** Một phần đòi **thiết kế lại production** (idempotency, lease/compensation, outbox, transaction boundary), sau đó mới có thể viết integration test chứng minh cơ chế đó hoạt động. Ma trận phải ghi rõ khác biệt giữa **bằng chứng chưa có** và **bảo đảm chưa được xây**.

## 7. Xác định hành vi trước khi liệt kê mọi tổ hợp

Đầu tiên, viết một danh sách quy tắc có mã để truy vết:

| Mã quy tắc | Quy tắc kiểm thử được | Tác dụng phụ mong đợi |
| --- | --- | --- |
| R01 | Đầu vào không hợp lệ bị từ chối | Không gọi bất kỳ port nào |
| R02 | Không có báo giá → `MissingPriceException` | Không giữ hàng/lưu đơn/phát event |
| R03 | Quote sai SKU/currency/giá âm → lỗi dữ liệu | Không giữ hàng/lưu đơn/phát event |
| R04 | Tính tổng chính xác, chống overflow | Không có side effect sau overflow |
| R05 | Hết hàng → `OutOfStockException` | Không lưu đơn/phát event |
| R06 | Mã giữ hàng không hợp lệ → lỗi | Không lưu đơn/phát event |
| R07 | Thành công → đúng row/event/receipt | Lưu đơn trước, sau đó publish event |
| R08 | Lưu đơn thất bại → không publish | Rủi ro hold tồn đọng cần xử lý |
| R09 | Publish thất bại → caller nhận lỗi | Rủi ro row đã lưu nhưng thiếu event |
| R10 | Dependency lỗi/timeout → phản hồi có kiểm soát | Không tuyên bố trạng thái ngoài đã rollback |

**Lưu ý về R07:** trong code mẫu, thứ tự `save → publish` là một phần workflow đã mô tả. Ta có thể verify **đúng hai hành động quan trọng** bằng `InOrder`. Không nên verify mọi getter hoặc mọi helper bên trong service.

## 8. Ma trận kịch bản: không chỉ có đường thành công

Ma trận dưới đây gắn **kịch bản** với **quy tắc**, **phản hồi giả lập** và **quan sát cần assert**. Mỗi dòng có thể thành một hoặc vài `@Test`; không nhất thiết một ô tương ứng chính xác một test method.

| ID | Đầu vào / điều kiện | Arrange dependency | Kết quả và tác dụng phụ | Quy tắc |
| --- | --- | --- | --- | --- |
| S01 | `quantity = 0` | Không stub | `IllegalArgumentException`; không I/O | R01 |
| S02 | `orderId` rỗng | Không stub | `IllegalArgumentException`; không I/O | R01 |
| S03 | SKU không có giá | `quoteFor → Optional.empty()` | `MissingPriceException`; không hold/save/event | R02 |
| S04 | Quote là USD hoặc sai SKU | Quote record không hợp lệ | `IllegalStateException`; không hold/save/event | R03 |
| S05 | Đơn giá âm | Quote giá âm | `IllegalStateException`; không hold/save/event | R03 |
| S06 | Tổng vượt `Long.MAX_VALUE` | Quote giá rất lớn | `ArithmeticException`; không hold/save/event | R04 |
| S07 | Hết hàng | Quote đúng, `hold → Optional.empty()` | `OutOfStockException`; không save/event | R05 |
| S08 | `holdId` rỗng | Quote đúng, hold chứa ID rỗng | `IllegalStateException`; không save/event | R06 |
| S09 | Giá 120.000, số lượng 2, có hold | Quote/hold hợp lệ | Row + event + receipt cùng tổng 240.000 | R04, R07 |
| S10 | Repository ném lỗi khi save | Quote/hold đúng, `save` ném | Không publish; caller thấy lỗi | R08 |
| S11 | Publisher ném lỗi | Quote/hold đúng, save xong | Caller thấy lỗi, row có thể đã lưu | R09 |
| S12 | Catalog ném lỗi | `quoteFor` ném | Không hold/save/event | R10 |
| S13 | `quoteFor` trả chính `null` | `thenReturn(null)` | Vi phạm contract; không hold/save/event | R03 |
| S14 | `hold` trả chính `null` | Quote đúng; hold null | Vi phạm contract; không save/event | R05 |
| S15 | Stock trả mã trùng cho nhiều request | Fake/adapter trả ID trùng | Kịch bản rủi ro, cần ràng buộc hệ thống | Chưa có quy tắc thực thi |

Mỗi test phải rõ **mock trả gì**, **service thật làm gì** và **điểm quan sát có thể assert**. Không cho tất cả dependency `any()` rồi chỉ assert `receipt != null`: ma trận như vậy sẽ không phát hiện sai SKU, total hoặc hold ID.

## 9. Chọn mức test cho từng quy tắc

Một kịch bản có thể cần **nhiều tầng kiểm chứng**:

| Kịch bản | Unit test service | Adapter/contract | Integration/system |
| --- | --- | --- | --- |
| S01/S02 input sai | **Bắt buộc**: validate, no I/O | Thường không cần cùng logic | API boundary có thể kiểm tra HTTP 400 |
| S03 thiếu giá | Có: stub `Optional.empty()` | Mapping HTTP 404 → empty đúng? | Provider có trả trạng thái như contract? |
| S04/S05 quote sai | Có: từ chối dữ liệu | Parse currency/amount chính xác? | Nguồn dữ liệu thật có constraint? |
| S06 overflow | **Bắt buộc**: phép tính | DTO/JSON có giữ nguyên `long`? | DB cột lưu amount có giới hạn phù hợp? |
| S07 hết hàng | Có: không save/event | Mapping stock 409/422? | Race/concurrency trên stock thật? |
| S08 mã hold rỗng | Có: fail-fast | Parse body thiếu field? | Gateway contract có validate ID? |
| S09 thành công | Có: giá trị/interaction | HTTP/DB/event encoding | DB commit + broker nhận? |
| S10 save lỗi | Có: không publish | SQL lỗi được bọc/propagate? | Hold recovery/compensation có hoạt động? |
| S11 publish lỗi | Có: lỗi propagate | Publisher adapter có retry? | Outbox/replay có tránh mất event? |
| S12 external exception | Có: không side effect sau lỗi | Timeout/error mapping? | Recovery đúng khi kết quả mơ hồ? |

**Một dấu hỏi trong bảng không phải là PASS.** Nó nghĩa là cần chủ sở hữu hoặc tiêu chí chấp nhận khác; đừng đánh dấu “đã kiểm thử” vì có mock mô phỏng trạng thái đó.

## 10. Tạo fixture JUnit Jupiter + MockitoExtension

Đây là class test với **SUT thật** và bốn port giả lập. Những method `@Test` ở các mục sau được thêm vào class này.

```java
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderSubmissionServiceTest {
    @Mock PriceCatalog prices;
    @Mock StockGateway stock;
    @Mock OrderStore orders;
    @Mock OrderPublisher publisher;

    OrderSubmissionService service;

    @BeforeEach
    void setUp() {
        service = new OrderSubmissionService(
                prices, stock, orders, publisher);
    }

    private PlaceOrderRequest request() {
        return new PlaceOrderRequest("ORD-7", "SKU-1", 2);
    }

    private UnitQuote validQuote() {
        return new UnitQuote("SKU-1", 120_000L, "VND");
    }

    // @Test từ các mục tiếp theo được đặt ở đây.
}
```

**Đừng đặt `when(...)` chung trong `@BeforeEach`:** các test input sai/thiếu giá không dùng đến hold, save hay publisher. Stubbing dư có thể sinh `UnnecessaryStubbingException` ở `MockitoExtension`, đồng thời làm fixture khó đọc.

Không cần khởi động Spring context để unit test phép tính và điều phối port ở đây. Nếu service là Spring bean trong production, test injection bằng Spring là một **bài test tầng khác**, không bắt buộc cho mỗi quy tắc nghiệp vụ.

## 11. S01 — Input sai phải dừng trước mọi dependency

```java
@Test
void place_khiQuantityKhongDuong_dungTruocMoiPort() {
    PlaceOrderRequest invalid =
            new PlaceOrderRequest("ORD-7", "SKU-1", 0);

    assertThrows(IllegalArgumentException.class,
            () -> service.place(invalid));

    verifyNoInteractions(prices, stock, orders, publisher);
}
```

**Bằng chứng unit:** service kiểm tra quantity trước khi gọi bất kỳ port nào. Nếu service lỡ tra giá hoặc giữ hàng trước validation, test thất bại.

**Chưa có bằng chứng:** HTTP controller có trả `400` cho request sai, validation serialization có hoạt động, gateway có chống request invalid trực tiếp hay không. Những điều này thuộc API/adapter test, không thể suy ra từ `verifyNoInteractions` trên service.

## 12. S03 — Không có giá: Optional.empty chứ không phải null

```java
@Test
void place_khiKhongCoGia_khongGiuHangHayLuuDon() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.empty());

    assertThrows(MissingPriceException.class,
            () -> service.place(request()));

    verify(prices).quoteFor("SKU-1");
    verifyNoInteractions(stock, orders, publisher);
}
```

`Optional.empty()` là phản hồi domain **có chủ đích**. Test không nên để `quoteFor(...)` unstubbed rồi dựa vào default answer hiện tại của Mockito, vì khi đó test có thể xanh ngoài ý muốn.

**Integration gap:** adapter có thực sự map HTTP 404 / “not found” thành `Optional.empty()` không? Một stub Mockito trên `PriceCatalog` **không gửi bất kỳ HTTP request nào**.

## 13. S04–S06 — Giá không hợp lệ và overflow

**Quote sai currency:**

```java
@Test
void place_khiCurrencyKhongPhaiVnd_khongGiuHang() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(
                    new UnitQuote("SKU-1", 120_000L, "USD")));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

**Quote âm:**

```java
@Test
void place_khiGiaAm_khongLuuDon() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(
                    new UnitQuote("SKU-1", -1L, "VND")));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

**Tràn số:**

```java
@Test
void place_khiNhanDonGiaTranLong_khongGiuHang() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(
                    new UnitQuote("SKU-1", Long.MAX_VALUE, "VND")));

    assertThrows(ArithmeticException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

Mỗi test chỉ stub `prices.quoteFor(...)` vì service dừng **trước stock**. Nếu bạn stub stock cho ba trường hợp này, strict stubbing có thể báo stubbing không dùng.

**Bằng chứng tích hợp còn thiếu:** JSON/client có giữ đúng đơn vị tiền, currency, giới hạn số khi parse và lưu SQL? Lỗi tràn số Java xảy ra trước khi gọi store trong ví dụ; nó không chứng minh database có column type đủ sức chứa mọi amount của những đường đi khác.

## 14. S07–S08 — Trường hợp giữ hàng thất bại

```java
@Test
void place_khiHetTonKho_khongLuuHayPhatEvent() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.empty());

    assertThrows(OutOfStockException.class,
            () -> service.place(request()));

    verify(stock).hold("SKU-1", 2, "ORD-7");
    verifyNoInteractions(orders, publisher);
}

@Test
void place_khiMaHoldRong_thongBaoLoiDuLieu() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold(" ")));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(orders, publisher);
}
```

**Bằng chứng unit:** khi stock trả không có hold hoặc hold ID không hợp lệ, service không lưu đơn và không publish.

**Không chứng minh:** stock adapter trả `Optional.empty()` đúng khi provider báo hết hàng, có reservation TTL, hoặc hai lượt giữ hàng đồng thời không vượt tổng tồn kho. Cần contract/integration test thật ở ranh giới stock.

## 15. S09 — Happy path: assert dữ liệu, số lần và thứ tự có ý nghĩa

```java
@Test
void place_khiDuGiaVaHang_luuTruocPublishVaTraReceipt() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    PlaceOrderReceipt result = service.place(request());

    assertEquals(
            new PlaceOrderReceipt("ORD-7", 240_000L, "HOLD-9"),
            result);

    StoredOrder row = new StoredOrder(
            "ORD-7", "SKU-1", 2, 240_000L, "HOLD-9");
    OrderSubmitted event = new OrderSubmitted(
            "ORD-7", 240_000L, "HOLD-9");

    org.mockito.InOrder sequence =
            inOrder(orders, publisher);
    sequence.verify(orders).save(row);
    sequence.verify(publisher).orderSubmitted(event);

    verify(prices).quoteFor("SKU-1");
    verify(stock).hold("SKU-1", 2, "ORD-7");
}
```

**Vì sao có `InOrder`?** Trong **hợp đồng workflow minh họa**, lưu đơn phải được yêu cầu trước phát event. Chỉ verify hai ranh giới liên quan, không khóa test vào thứ tự gọi mọi getter/helper.

**Giới hạn quan trọng:** `sequence.verify(orders).save(...)` chỉ chứng minh service **gọi method `save` trước method `orderSubmitted` trên hai mock**. Nó **không** chứng minh transaction đã commit trước khi broker nhận event. Một `void save` trên mock không chạy SQL, còn `void orderSubmitted` trên mock không gửi message ra broker.

## 16. S09 — ArgumentCaptor khi cần soi dữ liệu gửi qua port

Với `StoredOrder` là record, `verify(orders).save(expectedRow)` đã đủ rõ cho phần lớn trường hợp. Khi DTO lớn hoặc có trường biến thiên, `ArgumentCaptor` giúp kiểm tra **giá trị thực tế** của từng field.

```java
import org.mockito.ArgumentCaptor;

@Test
void place_auditDuLieuLuuTruDungTheoHopDong() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    PlaceOrderReceipt receipt = service.place(request());

    ArgumentCaptor<StoredOrder> rowCaptor =
            ArgumentCaptor.forClass(StoredOrder.class);
    verify(orders).save(rowCaptor.capture());

    StoredOrder row = rowCaptor.getValue();
    assertAll("Đơn ORD-7 được ghi qua OrderStore",
            () -> assertEquals("ORD-7", row.orderId()),
            () -> assertEquals("SKU-1", row.sku()),
            () -> assertEquals(2, row.quantity()),
            () -> assertEquals(240_000L, row.totalMinor()),
            () -> assertEquals("HOLD-9", row.holdId()),
            () -> assertEquals(receipt.totalMinor(),
                    row.totalMinor()));
}
```

Đừng dùng captor chỉ để lặp lại cả logic của SUT bên trong test. Nó có giá trị khi một **field ở ranh giới** là phần cần bảo vệ. Nếu method port đơn giản, verify bằng literal/record thật dễ đọc hơn.

## 17. S10 — Repository thất bại sau khi stock đã giữ

```java
@Test
void place_khiLuuDonThatBai_khongPublishEvent() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    doThrow(new IllegalStateException("DB unavailable"))
            .when(orders)
            .save(any(StoredOrder.class));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verify(orders).save(new StoredOrder(
            "ORD-7", "SKU-1", 2, 240_000L, "HOLD-9"));
    verifyNoInteractions(publisher);
}
```

Test này **chứng minh một điều rất hẹp nhưng quan trọng**: khi `OrderStore.save(...)` ném exception, service không chuyển sang gọi `OrderPublisher`.

Nó **không chứng minh** stock được release. Thực tế code minh họa đã gọi `stock.hold(...)` trước `save` và không gọi phương thức bù trừ nào. Kết luận đúng phải là:

- **Đã test:** không publish trên nhánh save lỗi.
- **Chưa giải quyết:** hold còn tồn tại bao lâu, ai release, liệu retry an toàn?
- **Việc tiếp theo:** bổ sung thiết kế lease/recovery hoặc compensation có contract rõ, sau đó mới viết integration test xác minh bằng state thật.

Nếu nhóm chỉ ghi “S10 PASS” và đóng ticket, ma trận đã che mất chính rủi ro mà test vừa làm lộ.

## 18. S11 — Publisher thất bại sau khi store đã được gọi

```java
@Test
void place_khiPublishThatBai_baoLoiNhungDaGoiSave() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(Optional.of(new StockHold("HOLD-9")));

    doThrow(new IllegalStateException("Broker unavailable"))
            .when(publisher)
            .orderSubmitted(any(OrderSubmitted.class));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verify(orders).save(new StoredOrder(
            "ORD-7", "SKU-1", 2, 240_000L, "HOLD-9"));
    verify(publisher).orderSubmitted(new OrderSubmitted(
            "ORD-7", 240_000L, "HOLD-9"));
}
```

**Đừng diễn giải quá mức:** `verify(orders).save(...)` không chứng minh row đã commit. `verify(publisher).orderSubmitted(...)` không chứng minh broker đã nhận hoặc không nhận event trước khi method ném lỗi. Trong hệ thống phân tán, **timeout/lỗi trả về đôi khi không xác định được thao tác đã xảy ra bên ngoài hay chưa**.

Do đó ma trận đánh dấu **GAP cần thiết kế và bằng chứng**: transactional outbox hoặc cơ chế bảo đảm nhất quán có kiểm soát, retry/idempotency của event/consumer và test crash boundary.

## 19. S12–S14 — Exception và vi phạm hợp đồng của dependency

**Catalog lỗi trước khi giữ hàng:**

```java
@Test
void place_khiCatalogNemLoi_khongChamStockHayStore() {
    when(prices.quoteFor("SKU-1"))
            .thenThrow(new IllegalStateException("Catalog timeout"));

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(stock, orders, publisher);
}
```

**Catalog trả chính `null` thay vì `Optional`:**

```java
@Test
void place_khiCatalogTraNullOptional_baoLoiContract() {
    when(prices.quoteFor("SKU-1")).thenReturn(null);

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.place(request()));

    assertTrue(error.getMessage().contains("Optional"));
    verifyNoInteractions(stock, orders, publisher);
}
```

**Stock trả chính `null` thay vì `Optional`:**

```java
@Test
void place_khiStockTraNullOptional_khongLuuHayPublish() {
    when(prices.quoteFor("SKU-1"))
            .thenReturn(Optional.of(validQuote()));
    when(stock.hold("SKU-1", 2, "ORD-7"))
            .thenReturn(null);

    assertThrows(IllegalStateException.class,
            () -> service.place(request()));

    verifyNoInteractions(orders, publisher);
}
```

Các case này kiểm tra **phản ứng của service** khi cổng ngoài ném lỗi hoặc vi phạm contract. Chúng không chứng minh adapter thật đã đặt timeout đúng, phân biệt lỗi vĩnh viễn và lỗi tạm thời, hoặc tránh retry một operation có outcome mơ hồ.

## 20. Bảng “bằng chứng của unit test” và “điều chưa chứng minh”

Để tránh false confidence, mỗi nhóm unit test cần một kết luận có **giới hạn rõ ràng**:

| Điều đã quan sát bằng Mockito | Kết luận hợp lệ | Kết luận **không** hợp lệ |
| --- | --- | --- |
| `verify(prices).quoteFor("SKU-1")` | SUT gọi cổng giá với SKU đúng | HTTP adapter thật gửi URL/header đúng |
| `when(stock.hold(...)).thenReturn(Optional.empty())` | SUT xử lý tình huống hết hàng giả lập | Kho thật không bao giờ over-reserve |
| `verify(orders).save(expectedRow)` | SUT đã truyền row đúng vào cổng lưu trữ | SQL đã commit, constraint đã được thực thi |
| `InOrder` save rồi publish | SUT gọi hai mock theo thứ tự | Broker chỉ nhận event sau DB commit |
| `verifyNoInteractions(publisher)` khi save ném | SUT không tiếp tục phát event qua mock đó | Không tồn tại event bị gửi từ transaction/process khác |
| `assertThrows(OutOfStockException.class)` | SUT phân loại `Optional.empty()` đúng | Adapter map HTTP 409/422 chính xác |
| `ArgumentCaptor<StoredOrder>` | DTO gửi đến store có đúng field | JDBC/ORM giữ nguyên tiền/zone/timezone sau round-trip |
| Fake tồn kho còn 1 đơn vị | Fake xử lý case tuần tự theo logic riêng | Database thật chịu race/lock đúng |

Đây là sự phân biệt **giữa kết quả test và lời tuyên bố về hệ thống**. Khi phát biểu rộng hơn mức bằng chứng, người đọc tài liệu có thể bỏ qua một sự cố còn nằm ngay ở adapter/hạ tầng.

## 21. Một fake có state để khám phá luồng nhiều lần giữ hàng

Mock là lựa chọn tốt khi cần một phản hồi cụ thể cho một lời gọi. Với nhiều bước cần **trạng thái thay đổi**, fake in-memory có thể dễ đọc hơn:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryStockGateway implements StockGateway {
    private final Map<String, Integer> quantityBySku =
            new HashMap<>();

    void putStock(String sku, int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Stock âm");
        }
        quantityBySku.put(sku, quantity);
    }

    int remaining(String sku) {
        return quantityBySku.getOrDefault(sku, 0);
    }

    @Override
    public Optional<StockHold> hold(
            String sku, int quantity, String orderId) {
        int remaining = remaining(sku);
        if (quantity <= 0 || remaining < quantity) {
            return Optional.empty();
        }

        quantityBySku.put(sku, remaining - quantity);
        return Optional.of(new StockHold("HOLD-" + orderId));
    }
}
```

Fake này là **một implementation đơn giản**, có state, chứ không chỉ stub một return value. Nó không gọi mạng, SQL hoặc broker.

### Test hai request tuần tự bằng fake

```java
import java.util.Optional;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderSubmissionWithFakeTest {
    @Test
    void haiDonTongBaSanPham_chiDonDauGiuDuocHai() {
        InMemoryStockGateway stock =
                new InMemoryStockGateway();
        stock.putStock("SKU-1", 3);

        PriceCatalog prices = mock(PriceCatalog.class);
        OrderStore orders = mock(OrderStore.class);
        OrderPublisher publisher = mock(OrderPublisher.class);

        when(prices.quoteFor("SKU-1"))
                .thenReturn(Optional.of(
                        new UnitQuote("SKU-1", 120_000L, "VND")));

        OrderSubmissionService service =
                new OrderSubmissionService(
                        prices, stock, orders, publisher);

        PlaceOrderReceipt first = service.place(
                new PlaceOrderRequest("ORD-7", "SKU-1", 2));

        assertEquals(240_000L, first.totalMinor());
        assertEquals(1, stock.remaining("SKU-1"));

        assertThrows(OutOfStockException.class,
                () -> service.place(
                        new PlaceOrderRequest("ORD-8", "SKU-1", 2)));

        assertEquals(1, stock.remaining("SKU-1"));
        verify(orders).save(any(StoredOrder.class));
        verify(publisher).orderSubmitted(any(OrderSubmitted.class));
    }
}
```

Test này kiểm tra **hành vi tuần tự của fake**: sau đơn đầu còn 1 sản phẩm, đơn thứ hai cần 2 sẽ bị từ chối. Nó không xác minh cơ chế đồng bộ của stock gateway thật. `HashMap` trong fake **không thread-safe**; không dùng fake này để chứng minh tính đúng khi nhiều thread/process cùng đặt hàng.

Đừng thay một integration test database bằng fake chỉ vì fake chạy rất nhanh. Ngược lại, đừng khởi động database cho mỗi phép nhân tiền nếu một mock đã cung cấp đủ bằng chứng ở mức unit.

## 22. Mỗi loại test double giải quyết câu hỏi nào?

| Test double | Dùng trong bài toán này | Cảnh báo |
| --- | --- | --- |
| **Stub** | Giá 120.000, stock trả `Optional.empty()` | Stubbing quá rộng có thể che SKU/order ID sai |
| **Mock** | `verify(orders).save(...)`, `InOrder` save → publish | Verify invocation không phải commit hay broker delivery |
| **Fake** | `InMemoryStockGateway` có state qua nhiều lượt | Semantics khác DB/distributed stock |
| **Spy** | Partial mock một collaborator legacy có logic thật | Method chưa stub có thể chạy real I/O |
| **Dummy** | Một tham số không ảnh hưởng kịch bản | Nếu SUT bắt đầu sử dụng, test phải đổi |

Trong Mockito, một `mock(PriceCatalog.class)` có thể đóng vai **stub** khi dùng `when(...).thenReturn(...)` và đóng vai **mock theo nghĩa interaction test** khi dùng `verify(...)`. Điều quan trọng là *vai trò trong kịch bản*, không phải luôn phải tạo một class Java khác cho mỗi loại.

### Những gì không nên mock

Không mock `OrderSubmissionService`, `StoredOrder`, `PlaceOrderReceipt` hay phép toán `Math.multiplyExact`. Đó là code/dữ liệu cần thực thi thật trong unit test. Không mock API SDK sâu trong mọi test service nếu có thể inject port cấp cao; adapter nên chịu trách nhiệm giao tiếp SDK.

## 23. Đối chiếu scenario matrix với các tầng kiểm thử

Một quy trình thực dụng có thể chia trách nhiệm:

| Tầng | SUT thật | Phụ thuộc có kiểm soát | Điểm assert chính |
| --- | --- | --- | --- |
| Unit service | `OrderSubmissionService` | Mock `PriceCatalog/StockGateway/Store/Publisher` | Quyết định, row/event data, no-interaction |
| Unit adapter mapping | `HttpPriceCatalog`, `InventoryHttpGateway` | HTTP client adapter + fake transport hoặc mocked low-level response | Mapping field/error, headers |
| HTTP adapter contract | HTTP adapter thật | Local stub server/contract fixture | Method, path, JSON, status, timeout |
| Repository integration | JDBC/JPA repository thật | Database test đủ gần production | Constraint, round-trip, commit, rollback |
| Messaging integration | Publisher/consumer thật | Broker test | Serialization, routing, ack/retry, duplicate handling |
| Cross-component system | Workflow với nhiều adapter thật | DB + broker + inventory test service | Partial failure, restart, recovery |
| E2E | UI/API → workflow | Môi trường kiểm thử được cô lập | Hành trình có ý nghĩa từ góc nhìn người dùng |

**Contract test** có nhiều hình thức: consumer-driven contract, kiểm tra provider trực tiếp hoặc test adapter với response fixture. Một stub HTTP tại chỗ **không tự xác nhận provider thật** sẽ giữ contract; cần bằng chứng từ provider, sandbox hoặc quy trình đồng bộ contract thích hợp.

## 24. HTTP adapter: những gì Mockito không thể nhìn thấy

Giả sử adapter `HttpPriceCatalog` gọi API giá:

```http
GET /v1/prices/SKU-1 HTTP/1.1
Accept: application/json
X-Correlation-Id: test-correlation-id
```

Provider trả:

```json
{
  "sku": "SKU-1",
  "unitPriceMinor": 120000,
  "currency": "VND"
}
```

Một unit test trên `PriceCatalog` mock **không thể phát hiện**:

- Adapter gọi `/v1/product/SKU-1` thay vì `/v1/prices/SKU-1`.
- Thiếu `Accept` hoặc header bắt buộc theo contract.
- Parse nhầm `unitPriceMinor` thành đơn vị hàng trăm.
- Bỏ qua currency hoặc map nhầm `"USD"` thành `"VND"`.
- HTTP 404 bị coi là lỗi 500 thay vì `Optional.empty()`.
- HTTP 429/503 bị retry vô hạn hoặc không có timeout.
- Body thiếu field dẫn tới default `0` nhưng không báo data error.

### Kịch bản adapter nên có

| ID | Request/response từ stub HTTP | Assertion |
| --- | --- | --- |
| H01 | `GET /v1/prices/SKU-1` → JSON hợp lệ | Adapter trả đúng `UnitQuote` |
| H02 | HTTP 404 | Map thành `Optional.empty()` theo contract đã chốt |
| H03 | HTTP 503 | Ném lỗi dependency có phân loại, không map thành not-found |
| H04 | JSON thiếu `unitPriceMinor` | Báo lỗi dữ liệu; không im lặng trả `0` |
| H05 | JSON currency sai | Không tự biến currency thành VND |
| H06 | Server chậm hơn timeout | Test kết thúc hữu hạn, lỗi/timeout được phân loại |
| H07 | SKU chứa ký tự cần encode | URL encoding đúng, không nối chuỗi không an toàn |

**Cách kiểm chứng:** khởi tạo adapter thật với base URL trỏ đến một local HTTP stub server (ví dụ WireMock/MockWebServer), ghi request do server nhận, so sánh method/path/header/body, sau đó assert `Optional<UnitQuote>` hoặc exception của adapter. Đừng lấy chính một mock của `PriceCatalog` để làm “adapter test”: lúc đó adapter không được thực thi.

Để kiểm chứng provider thật giữ nguyên schema, cần thêm provider contract verification/sandbox test có kiểm soát. Stub local chỉ chứng minh adapter xử lý **response đã được định nghĩa trong fixture**.

## 25. Inventory adapter: kết quả mơ hồ và idempotency

Giả sử `StockGateway.hold(...)` gọi HTTP POST:

```http
POST /v1/stock/holds HTTP/1.1
Content-Type: application/json
Idempotency-Key: ORD-7

{"sku":"SKU-1","quantity":2}
```

Đây là **giao thức giả định của bài học**, chưa phải hợp đồng của provider cụ thể. Nếu API thật yêu cầu idempotency key, phải xác minh adapter gửi đúng, provider lưu key bao lâu và trường hợp retry có trả cùng kết quả không.

### Những tình huống cần phân biệt

| Trường hợp | Vì sao khó? | Bằng chứng cần thêm |
| --- | --- | --- |
| Provider từ chối vì hết hàng | Thường có response xác định | HTTP mapping + inventory integration |
| Provider giữ hàng rồi response timeout | Caller không biết hold đã xảy ra chưa | Contract idempotency + kiểm tra state provider |
| Caller retry ngay sau timeout | Có thể tạo hai hold | Cơ chế idempotency/reconciliation |
| Nhiều order giữ cùng SKU đồng thời | Có thể oversell nếu lock sai | Concurrency test trên inventory implementation thật |
| Hold được tạo nhưng save order lỗi | Hold có thể bị bỏ rơi | TTL/compensation/recovery flow |
| Order bị hủy | Cần release hold đúng một lần hoặc theo contract | State transition + release integration |

**Không retry operation có side effect chỉ vì gặp timeout** mà chưa biết idempotency/độ xác định outcome. Một unit test `thenThrow(new TimeoutException(...))` chỉ chứng minh **hành vi SUT trước exception**, không chứng minh retry an toàn.

## 26. Repository integration: gì cần database thật?

Nếu `OrderStore` dùng JDBC/JPA, các rủi ro vượt ngoài `verify(store).save(row)` gồm:

1. Unique constraint trên `orderId`/idempotency key.
2. Kiểu dữ liệu số tiền không tràn/không làm mất đơn vị.
3. Transaction commit/rollback và visibility giữa connection.
4. Mapping các trường `sku`, `quantity`, `holdId`.
5. Migration schema tương thích dữ liệu cũ.
6. Deadlock/isolation khi nhiều request cạnh tranh.
7. Lỗi connection giữa chừng và retry theo contract.

### Đề xuất các kiểm thử

| ID | Thiết lập hạ tầng thật | Assertion quan sát từ database |
| --- | --- | --- |
| D01 | Lưu một `StoredOrder` rồi đọc lại | Các field round-trip chính xác |
| D02 | Insert cùng `orderId` hai lần | Ràng buộc unique/idempotency xử lý đúng |
| D03 | Gây lỗi giữa transaction | Không còn row nửa chừng nếu transaction bảo đảm rollback |
| D04 | Lưu giá sát giới hạn type | Không overflow/truncate âm thầm |
| D05 | Đọc bằng connection thứ hai trước/sau commit | Visibility đúng isolation đã chọn |
| D06 | Chạy migration trên schema cũ với dữ liệu fixture | Dữ liệu/cột được chuyển tương thích |

Nếu production dùng PostgreSQL, SQLite/H2 in-memory **không tự tương đương PostgreSQL** về kiểu dữ liệu, isolation và SQL dialect. Có thể dùng Testcontainers với database tương ứng nếu CI hỗ trợ, hoặc một môi trường test DB được quản lý.

**Không thể đánh dấu D01–D06 PASS chỉ vì có Mockito repository mock.** Cần thực thi adapter thật trên database và assert **state đọc lại độc lập**, chứ không chỉ verify method đã được gọi.

## 27. Message broker: publish được gọi không có nghĩa event đã đến

Một unit test `verify(publisher).orderSubmitted(expectedEvent)` xác nhận **lời gọi ở cấp JVM**. Nó chưa kiểm tra:

- Serializer có gửi đúng schema/version không.
- Topic/routing key có đúng không.
- Broker có xác nhận lưu message không.
- Delivery mode/durability có phù hợp không.
- Consumer có parse được và xử lý trùng an toàn không.
- Event có đến sau khi DB transaction commit không.
- Consumer retry/dead-letter có làm mất hoặc gửi lặp nghiệp vụ không.

### Ma trận messaging

| ID | Thử nghiệm | Bằng chứng |
| --- | --- | --- |
| M01 | Serialize `OrderSubmitted` thật | Wire format/schema tương thích consumer |
| M02 | Publish tới broker test | Đúng topic/key, broker ack hoặc trạng thái được định nghĩa |
| M03 | Consumer nhận event hợp lệ | Side effect đúng, dữ liệu idempotency được lưu |
| M04 | Gửi cùng event hai lần | Consumer không thực hiện nghiệp vụ trùng ngoài contract |
| M05 | Consumer lỗi tạm thời | Retry/parking/DLQ tuân thủ chính sách |
| M06 | Process crash sau DB commit trước publish | Event vẫn có đường khôi phục nếu đã thiết kế outbox |

**Đừng tuyên bố “exactly once end-to-end” chỉ vì có một outbox hoặc broker ack.** Outbox thường giúp bảo đảm **ghi order và outbox record cùng transaction cục bộ**, còn dispatcher/consumer có thể hoạt động theo **at-least-once** và cần idempotency ở nơi xử lý.

## 28. Outbox: một khoảng trống về thiết kế, không chỉ về test

Service demo gọi:

```java
orders.save(row);
publisher.orderSubmitted(event);
```

Hai tác động nằm ở hai hệ thống khác nhau. Thứ tự lời gọi **không tạo atomicity phân tán**.

### Một phương án thiết kế khả thi

```mermaid
flowchart TD
    S["OrderService"] --> TX["DB transaction"]
    TX --> A["Insert OrderRow"]
    TX --> B["Insert OutboxEvent"]
    A --> C["COMMIT cả hai"]
    B --> C
    C --> W["Outbox dispatcher"]
    W --> BR["Message broker"]
    BR --> R["Consumer idempotent"]
```

Nếu chọn transactional outbox:

1. Lưu row và event outbox **trong cùng transaction database**.
2. Dispatcher đọc outbox chưa publish rồi gửi broker.
3. Sau một crash ở các điểm khác nhau, dispatcher có thể gửi lại.
4. Vì có thể gửi lặp, event cần ID bền vững và consumer cần xử lý idempotent.
5. Cần quan sát backlog, retry và trạng thái đã phát.

### Bằng chứng integration nên thu

- **O01:** Lưu đơn thành công → cùng transaction có outbox record.
- **O02:** Lỗi trước commit → cả order và outbox **không** được commit.
- **O03:** Crash sau commit trước publish → dispatcher khôi phục và phát event.
- **O04:** Broker nhận event nhưng ack bị mất → có thể gửi lại; consumer không xử lý trùng nghiệp vụ.
- **O05:** Outbox record lỗi thường xuyên → có metric, retry/backoff và quy trình xử lý.

**Quan trọng:** các test O01–O05 chỉ có ý nghĩa **sau khi production đã triển khai cơ chế outbox hoặc giải pháp tương đương**. Với code `OrderSubmissionService` ở mục 5, đánh dấu **BLOCKED_BY_DESIGN**, không phải “test chưa kịp viết”.

## 29. Hold recovery: phân biệt rollback, release và lease

Một câu hỏi khác cần giải quyết:

```text
Stock hold thành công
   → OrderStore.save ném exception
      → Có còn giữ hàng bên ngoài không?
```

Nếu `StockGateway` là HTTP service riêng, một database rollback ở ứng dụng **không tự rollback** hold tại inventory. Có thể cần:

- Reservation lease có TTL và worker dọn hold hết hạn.
- API `release(holdId)` với retry/idempotency.
- Saga/compensation với state transition rõ.
- Reconciliation định kỳ đối chiếu order chưa hoàn tất với stock holds.

Những lựa chọn trên có **trade-off nghiệp vụ**, không phải một annotation Mockito có thể quyết định.

### Test cần có sau khi thiết kế

| ID | Tiền đề | Assertion về trạng thái thật |
| --- | --- | --- |
| HLD01 | Hold thành công, save lỗi | Hold được release hoặc lease sẽ hết hạn đúng chính sách |
| HLD02 | Release timeout | Retry an toàn, không tăng/thay stock sai |
| HLD03 | Hệ thống crash trước compensation | Worker recovery tìm được hold tồn đọng |
| HLD04 | Hold đã dùng cho order thành công | Recovery không release nhầm hold hợp lệ |

**Nhãn khoảng trống:** cần thiết kế + integration/system test. Unit test hiện tại chỉ chứng minh **nó không publish khi save lỗi**, không chứng minh tồn kho được trả lại.

## 30. Idempotency: thử cùng orderId nhiều lần

Một thao tác lập đơn có thể được gọi lại do client retry, load balancer timeout hoặc consumer nhận event lặp.

Giả sử:

```text
place(orderId=ORD-7) lần 1: save thành công nhưng response bị mất
place(orderId=ORD-7) lần 2: client retry
```

Với service demo hiện tại, **không có nhánh kiểm tra `ORD-7` đã được xử lý chưa**, nên không thể khẳng định đơn không được tạo lặp, stock không bị giữ thêm hoặc event không phát lại.

### Các bảo đảm cần đặc tả trước

1. `orderId`/request idempotency key có được bảo vệ bằng unique constraint bền vững?
2. Hai request cùng key nhưng payload khác nhau trả lỗi gì?
3. Lượt retry nhận lại **kết quả trước** hay trạng thái đang xử lý?
4. Idempotency key tồn tại bao lâu?
5. Cơ chế nào bảo đảm stock hold/payment/event không thực thi trùng?
6. Retry sau crash có thể truy vết outcome cũ bằng cách nào?

**Ma trận đề xuất:** `ID01` same key/same payload tuần tự, `ID02` same key/different payload, `ID03` same key song song, `ID04` timeout rồi retry, `ID05` process restart rồi retry.

Unit test với mock có thể kiểm tra **nhánh dedup trong SUT sau khi cơ chế được thiết kế**. Còn tính an toàn của constraint/transaction và kết quả trên nhiều process cần integration/system evidence.

## 31. Concurrency: đừng để fake tuần tự chứng minh sai điều

Ở mục 21, fake dùng `HashMap` và mỗi lời gọi `hold` trừ stock một cách tuần tự. Đó không phải bằng chứng tránh oversell nếu 20 worker/process cùng đặt SKU.

Kịch bản concurrency phải có **điểm đồng bộ và quan sát độc lập**:

1. Set stock thật của SKU test = 5.
2. Khởi tạo đồng thời 10 request, mỗi request cần 1 đơn vị, các order ID khác nhau.
3. Dùng barrier để các worker bắt đầu gần nhau, không dựa vào `Thread.sleep`.
4. Chờ mọi task hoàn tất với timeout; thu success/failure đúng hợp đồng.
5. Đọc lại **state inventory thật** từ storage/provider.
6. Assert số hold thành công ≤ 5 và tồn kho không âm.
7. Kiểm tra số bản ghi/hold còn hiệu lực và không có duplicate ID.

**Không làm trong bài này:** giả định trước rằng thành công luôn phải đúng 5 nếu hệ thống cho phép timeout/lỗi tạm khác. Chỉ xác định ngưỡng và trạng thái hợp lệ theo hợp đồng thật.

Mockito `verify(stock, times(5)).hold(...)` trên một mock không thể chứng minh cơ chế lock/distributed race. Fake có thể dùng để kiểm tra thuật toán tuần tự; phải kiểm tra implementation thật ở mức phù hợp nếu oversell là rủi ro nghiệp vụ.

## 32. Ma trận rủi ro → bằng chứng → chủ sở hữu

Sau khi viết unit tests, lập **sổ khoảng trống bằng chứng**. Ví dụ minh họa:

| Gap ID | Rủi ro | Trạng thái khởi đầu | Bằng chứng cần có | Vai trò sở hữu | Ưu tiên gợi ý |
| --- | --- | --- | --- | --- | --- |
| G01 | Price adapter map sai HTTP 404/JSON | CHƯA KIỂM CHỨNG | H01–H07 adapter + provider contract | Nhóm adapter API | P1 |
| G02 | Stock hold retry gây giữ trùng | CHƯA THIẾT KẾ ĐỦ | ID01/04 và provider idempotency test | Nhóm inventory | P0 |
| G03 | SQL mất tiền/vi phạm constraint | CHƯA KIỂM CHỨNG | D01–D06 trên DB thật | Nhóm persistence | P1 |
| G04 | Save xong nhưng event mất | BỊ CHẶN BỞI THIẾT KẾ | Outbox + O01–O05 | Backend/architecture | P0 |
| G05 | Hold tồn đọng khi save lỗi | BỊ CHẶN BỞI THIẾT KẾ | HLD01–HLD04 | Backend/inventory | P0 |
| G06 | Consumer xử lý message trùng | CHƯA KIỂM CHỨNG | M03–M05 với broker thật | Nhóm messaging | P1 |
| G07 | Stock oversell dưới đồng thời | CHƯA KIỂM CHỨNG | Test race trên stock implementation thật | Nhóm inventory | P0 |
| G08 | API nhận input sai trả status sai | CHƯA KIỂM CHỨNG | HTTP controller/slice test 400/4xx | Nhóm API | P2 |
| G09 | Schema migration hỏng dữ liệu cũ | CHƯA KIỂM CHỨNG | D06 trên schema snapshot test | Nhóm persistence | P1 |
| G10 | CI không chạy broker/DB integration | THIẾU MÔI TRƯỜNG | Runner/image/quyền/test logs | Platform/CI | P1 |

**P0/P1/P2 chỉ là minh họa phân loại rủi ro**, không phải chính sách bắt buộc của tổ chức. Mỗi nhóm cần điều chỉnh theo khả năng xảy ra, tác động, khả năng phát hiện, yêu cầu pháp lý và các biện pháp giảm thiểu.

### Không trộn ba loại trạng thái

- **CHƯA KIỂM CHỨNG:** code/contract có thể đã tồn tại nhưng chưa có bằng chứng test phù hợp.
- **THIẾU MÔI TRƯỜNG:** test được thiết kế, chưa chạy được do DB/broker/CI/permission.
- **BỊ CHẶN BỞI THIẾT KẾ:** yêu cầu bảo đảm chưa được triển khai đủ; chỉ thêm test sẽ không tạo ra tính năng.

Đây là điểm cốt lõi để prime/tech lead không đánh đồng **thiếu automation** với **rủi ro kiến trúc**.

## 33. Mẫu hồ sơ bằng chứng chấp nhận được

Một dòng “H01 PASS” chỉ đáng tin khi biết:

| Trường | Nội dung cần lưu |
| --- | --- |
| Evidence ID | H01, D03, O04… |
| Trách nhiệm | Adapter/store/broker/service nào? |
| Điều kiện đầu vào | Request, fixture, schema version, seed data |
| SUT thực thi thật | Adapter/repository/consumer implementation nào? |
| Thành phần giả lập | HTTP stub, fake provider hay real test DB? |
| Kết quả quan sát | HTTP request captured, DB row readback, broker message consumed |
| Assertion | Quy tắc chấp nhận cụ thể |
| Môi trường | JDK, DB/broker version, config, CI job |
| Thời điểm | Commit/version/build và thời điểm chạy |
| Trạng thái | PASS / FAIL / BLOCKED / NOT_RUN |
| Giới hạn | Điều còn chưa chứng minh |

Không được tự tạo bằng chứng “PASS” khi chưa chạy. Trong một bài học như tài liệu này, bảng và test code là **kế hoạch, ví dụ**, không phải kết quả thực nghiệm trên ứng dụng thật.

## 34. Bản đồ truy vết từ quy tắc đến test và khoảng trống

Ma trận có thể được tổ chức theo cặp mã ổn định:

| Quy tắc | Scenario | Unit test minh họa | Evidence ở tầng khác |
| --- | --- | --- | --- |
| R01 validation | S01/S02 | `place_khiQuantityKhongDuong...` | API 400 test G08 |
| R02 not-found | S03 | `place_khiKhongCoGia...` | H02/provider G01 |
| R03 quote data | S04/S05/S13 | Quote invalid/null tests | H04/H05, D04 G01/G03 |
| R04 total | S06/S09 | Overflow/happy-path | D04 về giới hạn schema |
| R05 out-of-stock | S07/S14 | No-save/no-publish tests | Stock mapping/race G02/G07 |
| R06 hold ID | S08 | Invalid hold ID test | Provider contract G02 |
| R07 success | S09 | Receipt + InOrder | D01/M01–M02 G03/G06 |
| R08 save failure | S10 | Không publish sau save throw | Hold recovery G05 |
| R09 publisher failure | S11 | Exception, save đã được gọi | Outbox G04 |
| R10 dependency error | S12 | Không side effect sau catalog throw | H03/H06, retry contracts G01/G02 |

### Truy vết không bắt buộc một-một

Một test `S09` có thể bảo vệ ba quy tắc, và một quy tắc R07 cần nhiều test ở tầng khác nhau. Mục tiêu của traceability là **nhìn thấy khoảng trống** và tác động khi contract đổi, không phải tạo càng nhiều mã ID càng tốt.

Đừng đổi tên scenario ID mỗi lần refactor helper nhỏ; hãy giữ ID gắn với **hành vi**, còn test method/file có thể thay đổi.

## 35. Ưu tiên bằng chứng theo rủi ro, không theo số lượng test

Một cách thảo luận đơn giản:

```text
Rủi ro ưu tiên ≈
  tác động nếu lỗi × khả năng xuất hiện ×
  độ khó phát hiện trước khi gây hậu quả
```

Không cần xem công thức trên là mô hình định lượng chính xác. Có thể chấm thấp/trung bình/cao theo bảng của nhóm:

| Rủi ro | Tác động | Khả năng gặp | Khó phát hiện | Hướng ưu tiên |
| --- | --- | --- | --- | --- |
| Sai tổng tiền | Cao | Trung bình | Thấp nếu assert tốt | Unit bắt buộc trước merge |
| Event mất sau DB commit | Cao | Có thể hiếm | Cao | Thiết kế outbox và integration sớm |
| Sai header HTTP | Trung bình–cao | Trung bình | Trung bình | Adapter contract trên CI |
| Oversell do race | Cao | Phụ thuộc tải | Cao | Concurrency system test |
| Sai câu chữ exception nội bộ | Thấp nếu không thuộc contract | Trung bình | Dễ thấy | Không ưu tiên exact-message test |

**Không cố phủ mọi tổ hợp đầu vào bằng integration test đắt đỏ.** Hãy đặt logic thuần/branch coverage vào unit, giao thức vào contract, các invariant hệ thống vào integration và một vài hành trình cốt lõi vào E2E.

### Tiêu chí go/no-go mẫu

Một nhóm có thể thỏa thuận: không phát hành tính năng giữ hàng nếu G02/G04/G05/G07 còn **BỊ CHẶN BỞI THIẾT KẾ** và các rủi ro này là yêu cầu bắt buộc. Các mục ít nghiêm trọng hơn có thể được ghi nhận bằng risk acceptance có hạn và người chịu trách nhiệm.

Chính sách này **phải do sản phẩm/kỹ thuật/quản trị rủi ro xác nhận**, không thể tự suy ra chỉ từ số lượng unit test xanh.

## 36. CI test suite: nhanh ở PR nhưng không bỏ lỗ hổng

Gợi ý phân lớp:

| Giai đoạn | Test nên chạy | Mục tiêu |
| --- | --- | --- |
| Mỗi commit/PR | Unit Mockito/fake, linter, một số adapter local stubs | Phản hồi nhanh, bắt regression logic/mapping |
| Merge/branch chính | Đầy đủ unit + adapter contract + DB/broker integration quan trọng | Chặn lỗi tích hợp trước triển khai |
| Nightly / theo release | Bộ test concurrency, restart, recovery, migration | Phát hiện rủi ro đắt/hiếm |
| Khi provider đổi API/schema | Provider contract + consumer adapter test | Bắt breaking change giữa hệ thống |
| Staging/sandbox | Vài E2E journey và xử lý timeout thực | Bằng chứng tích hợp rộng hơn |

Đây là **đề xuất cadence**, không có nghĩa mọi P0 chỉ được chạy nightly. Các nguy cơ chặn phát hành phải có **bằng chứng trước thời điểm quyết định**, kể cả nếu test tốn thời gian.

**Đo bằng chứng chứ không đo màu xanh:** một job `BUILD SUCCESSFUL` nhưng không discover được test do JUnit engine sai phải được coi là **chưa có bằng chứng**. Nên lưu số test thực chạy, skipped, version JDK, dependency và log artifact.

## 37. Bộ fixture và dữ liệu test tối thiểu

Dữ liệu test tốt giúp dễ chẩn đoán mà không lộ dữ liệu thật:

| Trường | Giá trị mẫu | Lý do |
| --- | --- | --- |
| `orderId` | `ORD-7` | Có thể truy vết giữa receipt/row/event |
| `sku` | `SKU-1` | Có thể nhận biết input wrong-SKU |
| `quantity` | `2` | Đơn giản nhưng bắt được lỗi quên nhân |
| `unitPriceMinor` | `120_000L` | Tổng expected = 240.000 VND |
| `holdId` | `HOLD-9` | Phát hiện mapping sai từ stock |
| Currency | `"VND"` | Kiểm tra contract nội bộ |

Trong HTTP/DB/broker test, dùng **test tenant/credential được quản lý** và dữ liệu giả. Không để token, API key hoặc thông tin khách hàng thật trong assertion failure: Mockito và JUnit có thể in `toString()` của DTO khi đối số khác.

### Fixture nên chứa hành vi nào?

Nên dùng helper `request()`, `validQuote()` như mục 10 cho dữ liệu lặp nhỏ. Nếu helper tự stub tất cả các dependency, có thể làm test âm không dùng hết stubbing và che dấu nhánh nghiệp vụ. Giữ **Arrange sát scenario** để người đọc thấy chính xác phản hồi mock nào tạo kết quả.

## 38. Những anti-pattern khi lập ma trận kịch bản

| Anti-pattern | Vì sao sai | Cách cải thiện |
| --- | --- | --- |
| Chỉ liệt kê happy path | Bỏ các nhánh lỗi trước side effect | Liệt kê validation, dependency failure, timeout |
| Ghi `verify(save)` = “DB transaction PASS” | Mock không lưu DB | D01–D06 dùng repository thật |
| Ghi `verify(publish)` = “event delivered” | Mock không gửi broker | M01–M06 dùng publisher/consumer thật |
| Test fake tuần tự = “không oversell” | Không chứng minh race thật | Concurrency integration |
| Đếm 100% coverage = bảo đảm workflow | Thiếu giao thức/hạ tầng | Ma trận bằng chứng theo boundary |
| Dùng `any()` cho ID/tổng tiền | Che bug mapping | Literal/`eq(...)`/captor theo contract |
| Verify mọi helper trong SUT | Dễ vỡ khi refactor | Assert outcome + side effect quan trọng |
| Deep stubs SDK trong mọi unit service | Coupling vào chuỗi call | Port/adapter + test riêng |
| Bọc mọi exception thành success | Che timeout/partial failure | Error policy rõ, assert exception phù hợp |
| Dùng `Thread.sleep` để đợi publish | Flaky và không chứng minh completion | Future/latch/completion signal |
| Gộp “chưa test” với “chưa thiết kế” | Dễ đóng sai rủi ro kiến trúc | Ba trạng thái gap riêng |
| Đánh dấu PASS cho test chỉ mới lên kế hoạch | Đánh lừa decision maker | PASS chỉ khi có run artifact |
| Chỉ chạy adapter mock thay vì adapter thật | Giao thức không được test | Local stub/contract + provider verification |
| Xóa gap khi chỉ có người nhận việc | Chưa có bằng chứng | Giữ OPEN đến khi acceptance evidence đạt |
| Tất cả test phải chạy full Spring/DB | Suite chậm, khó bảo trì | Unit cho logic, integration cho ranh giới |

## 39. Bài tập 1 — Hoàn thiện scenario matrix

Từ `OrderSubmissionService` mục 5, lập ma trận thêm các scenario:

1. `orderId == null` hoặc blank.
2. `sku == null` hoặc blank.
3. Quote có SKU khác request.
4. `UnitQuote.unitPriceMinor == 0`: xem có hợp lệ theo contract ví dụ không.
5. Stock ném exception ngay khi hold.
6. `StockHold.holdId == null`.
7. `OrderStore.save(...)` trả bình thường nhưng hệ thống thật chưa commit.
8. Publisher trả exception với outcome broker không rõ.
9. Hai request khác nhau dùng cùng `orderId`.
10. Hai request song song cạnh tranh 1 sản phẩm cuối.

Với mỗi scenario, ghi:

- ID, quy tắc, input.
- Cần stub dependency gì (nếu là unit).
- Output/exception/side effect kỳ vọng.
- Test level nào cung cấp bằng chứng?
- Có cần production feature mới để kiểm chứng không?
- ID gap, vai trò sở hữu, mức ưu tiên.

**Câu hỏi trọng tâm:** scenario nào có thể kiểm chứng ngay bằng Mockito mà không cần I/O thật; scenario nào cần database/broker/stock adapter thật?

## 40. Bài tập 2 — Viết bộ test Mockito có ý nghĩa

Hãy dựng lại test class `OrderSubmissionServiceTest` với `MockitoExtension`, rồi hoàn thiện:

1. `S01`: input quantity 0 → không gọi bốn port.
2. `S03`: catalog trả `Optional.empty()` → missing price, không giữ hàng.
3. `S04`: quote sai currency → không save/event.
4. `S06`: `Long.MAX_VALUE × 2` → overflow trước hold.
5. `S07`: stock `Optional.empty()` → không save/event.
6. `S09`: success → assert receipt, row, event, tổng tiền và save trước publish.
7. `S10`: `doThrow(...)` trên `OrderStore.save` → không publish.
8. `S11`: `doThrow(...)` trên `OrderPublisher` → phân biệt save **được gọi** với DB **đã commit**.
9. Dùng `ArgumentCaptor<StoredOrder>` khi cần kiểm tra field thực tế.
10. Giữ stubbing theo từng test, không bật `lenient` chung.

### Bài kiểm tra mutation

Giả sử ai đó sửa code production:

```java
// BUG: bỏ quên số lượng.
long total = quote.unitPriceMinor();
```

Unit test nào phải đỏ? Nếu tất cả test vẫn xanh, hãy cải thiện assertion **giá trị cụ thể**. Sau đó thử mutation:

```java
// BUG: phát event với tổng tiền 0.
publisher.orderSubmitted(
        new OrderSubmitted(request.orderId(), 0L, hold.holdId()));
```

`S09` phải bắt được. Đừng chỉ `verify(publisher).orderSubmitted(any())`.

## 41. Bài tập 3 — Lập kế hoạch kiểm thử adapter và hạ tầng

Giả sử nhóm đã có:

- `HttpPriceCatalog` dùng Java HTTP client.
- `HttpStockGateway` gọi provider tồn kho.
- `JdbcOrderStore` trên PostgreSQL.
- `BrokerOrderPublisher` gửi event tới broker.

Hãy chọn ít nhất sáu bài kiểm chứng ngoài unit:

| Bài | SUT thật | Dependency test | Assertion bắt buộc |
| --- | --- | --- | --- |
| A01 | `HttpPriceCatalog` | Local HTTP stub | JSON → `UnitQuote`, 404 mapping |
| A02 | `HttpStockGateway` | Provider stub/contract | Header idempotency + timeout |
| A03 | `JdbcOrderStore` | PostgreSQL test | Save/readback + unique constraint |
| A04 | `BrokerOrderPublisher` | Broker test | Schema, routing, ack theo contract |
| A05 | Transaction/outbox mới | DB + broker | Crash/restart không mất event |
| A06 | Inventory service thật | Stock store + multi-worker | Không oversell dưới đồng thời |

Với A05 và A06, giải thích **cơ chế production nào phải tồn tại** để test có thể PASS. Đừng chỉ viết test rồi mặc định outbox hoặc concurrency control xuất hiện.

### Điều kiện chấp nhận

- Assertion quan sát từ state ngoài, không chỉ `verify(mock)`.
- Có test seed và cleanup.
- Có timeout hữu hạn, không sleep đoán.
- Có log CI và version dịch vụ/hạ tầng test.
- Có phân biệt expected failure vs provider outage.
- Có owner và mức rủi ro khi chưa hoàn thành.

## 42. Bài tập 4 — Rà soát bản báo cáo “toàn bộ test xanh”

Một nhóm báo:

```text
Unit tests: 214/214 PASS
Code coverage: 93%
HTTP contract tests: NOT_RUN
PostgreSQL integration tests: NOT_RUN
Broker tests: NOT_RUN
Concurrency test: NOT_RUN
Outbox: NOT_IMPLEMENTED
Stock compensation: NOT_IMPLEMENTED
```

Hãy viết hai kết luận:

1. **Kết luận đúng:** các behavior nghiệp vụ được mô hình hóa bởi unit tests có bằng chứng ở cấp mock/fixture; vẫn còn các khoảng trống G01–G07 có mức rủi ro khác nhau.
2. **Kết luận sai:** workflow production đã hoàn toàn an toàn vì unit coverage cao.

Sau đó lập kế hoạch **ba việc đầu tiên** cần thực hiện, dựa vào tác động và khả năng xảy ra. Nêu người sở hữu và acceptance evidence, không chỉ “bổ sung integration tests”.

## 43. Câu hỏi tự kiểm tra

1. Tại sao `verify(orders).save(row)` chưa chứng minh transaction commit?
2. Tại sao `InOrder(save, publish)` không giải quyết mất event khi crash?
3. `Optional.empty()` và `null` trên một method trả `Optional` khác nhau thế nào?
4. Với input không hợp lệ, vì sao không nên stub mọi dependency trong `@BeforeEach`?
5. Khi nào `ArgumentCaptor` tốt hơn literal `verify(...)`?
6. Fake in-memory chứng minh được gì về thao tác tuần tự? Nó không chứng minh gì về race?
7. Contract test trên HTTP stub có xác nhận provider production thật không?
8. Khi stock hold thành công nhưng save lỗi, tại sao không thể chỉ dựa vào DB rollback?
9. Transactional outbox bảo vệ nguyên tử điều gì và còn cần gì ở consumer?
10. Retry sau timeout vì sao có thể tạo side effect lặp?
11. Một gap **BỊ CHẶN BỞI THIẾT KẾ** khác **CHƯA KIỂM CHỨNG** như thế nào?
12. Một dòng `PASS` trong sổ bằng chứng nên có artifact tối thiểu nào?
13. Code coverage cao có loại bỏ nhu cầu test migration schema không?
14. Tại sao scenario IDs nên gắn với hành vi thay vì tên helper?
15. Khi nào cần test E2E, và vì sao không nên đẩy mọi branch logic xuống E2E?

## 44. Checklist bàn giao ma trận và khoảng trống bằng chứng

Trước khi nộp bài thực hành:

1. **Use case thật** có đầu vào, output và side effect rõ?
2. Quy tắc nghiệp vụ được mã hóa bằng `Rxx` hoặc cấu trúc truy vết tương đương?
3. Có cả happy path, validation, not-found, dữ liệu sai, overflow và dependency failure?
4. Mỗi scenario có expected result **cụ thể** và điều **không được xảy ra**?
5. SUT được test là object thật, không phải mock của chính nó?
6. Mock/fake có được tạo ở **ranh giới ngoài** cần cô lập?
7. Test chỉ stub đúng dependency được gọi; strict stubbing có giá trị?
8. Matcher quan trọng không quá rộng tới mức che sai ID/amount?
9. `verify(...)` chỉ bảo vệ tác dụng phụ và thứ tự **có ý nghĩa**?
10. `ArgumentCaptor` có dùng để assert field thực tế khi cần?
11. Có ghi rõ unit test **không** chứng minh giao thức/commit/delivery?
12. HTTP adapter có kế hoạch kiểm tra request/response và lỗi mapping?
13. Repository có kế hoạch round-trip, constraint, transaction và migration?
14. Broker có kế hoạch kiểm tra schema, routing, ack, retry, duplicate?
15. Stock có kiểm tra idempotency, timeout và cạnh tranh đồng thời?
16. Những bảo đảm chưa thiết kế (outbox/compensation) có được ghi riêng?
17. Mỗi gap có ID, owner, priority, acceptance criteria và trạng thái đúng?
18. Trạng thái `PASS` có evidence từ **test đã chạy**, không chỉ snippet?
19. Bằng chứng có ghi phiên bản JDK/framework/hạ tầng test/CI job?
20. CI có đo test **được discover/execute** thay vì chỉ compile?
21. Kịch bản P0 có được kiểm chứng trước quyết định release theo chính sách?
22. Test đa luồng dùng completion/barrier có timeout và dọn resource?
23. Dữ liệu test có tránh thông tin cá nhân thật hoặc secret trong log?
24. Nếu refactor adapter nhưng giữ hợp đồng, unit test service có ổn định?
25. Báo cáo cuối nêu **đã chứng minh**, **còn giả định**, **chưa chứng minh**?

Nếu một câu trả lời trọng yếu là “chưa”, hãy ghi **gap và việc cần làm cụ thể**. Đừng biến phần thiếu thành một lời hứa chung chung “sẽ test kỹ hơn”.

## 45. Mẫu báo cáo tổng hợp sau khi chạy test

Mẫu **minh họa**, chưa phải kết quả thực của dự án:

```text
MODULE: order-submission
COMMIT: <commit-id>
ENVIRONMENT: JDK 17, JUnit Jupiter, Mockito

BEHAVIORAL RULES:
  R01..R10: DEFINED

UNIT EVIDENCE:
  S01..S14: PLANNED
  executed: NOT_RUN
  outcome: NO_EVIDENCE_YET

ADAPTER/INTEGRATION:
  G01: OPEN — Price HTTP mapping
  G02: BLOCKED_BY_DESIGN — Stock idempotency
  G03: OPEN — PostgreSQL constraints
  G04: BLOCKED_BY_DESIGN — Outbox
  G05: BLOCKED_BY_DESIGN — Hold recovery
  G06: OPEN — Broker consumer idempotency
  G07: OPEN — Stock concurrency

RELEASE READINESS:
  NOT_ASSESSED — owners must assess P0 risk

NEXT EVIDENCE:
  A01: local HTTP adapter contract test
  D02: real DB uniqueness test
  O01: implement & verify transactional outbox
```

Nếu unit tests được chạy thành công trong dự án thật, hãy thay `PLANNED/NOT_RUN` bằng số test thực tế, commit, CI job và trạng thái PASS/FAIL có thể truy lại. Không được tự sửa `RELEASE READINESS` thành PASS khi một gap bắt buộc vẫn chưa được giải quyết.

## 46. Tổng kết

**Lập ma trận kịch bản là cách chuyển yêu cầu nghiệp vụ thành tập bằng chứng có thể kiểm toán.** Với Java/JUnit/Mockito, unit test service thật bảo vệ các nhánh validation, giá, giữ hàng, thứ tự lời gọi và dữ liệu row/event. Mock, stub, fake và `ArgumentCaptor` giúp cô lập dependency và kiểm tra đúng hợp đồng; chúng **không** tự chạy HTTP, SQL, broker hoặc concurrency control thật.

Vì vậy, sau unit test phải tiếp tục đặt câu hỏi: **điều gì chưa được chứng minh?** Map giá/stock HTTP, transaction database, event delivery, idempotency, retry sau timeout, oversell, crash/recovery và migration schema đều cần loại bằng chứng thích hợp. Một số khoảng trống chỉ thiếu test hoặc môi trường; một số **chưa có thiết kế production**, như compensation/outbox ở service minh họa, nên không thể được giải quyết bằng cách thêm stubbing.

Một bài thực hành hoàn chỉnh không chỉ nộp nhiều test xanh. Nó còn phải bàn giao **ma trận kịch bản, đường truy vết quy tắc, sổ khoảng trống có người sở hữu, tiêu chí chấp nhận và kết luận đúng mức bằng chứng đã quan sát**. Đó là cách duy trì sự tin cậy mà không biến test thành rào cản dễ vỡ khi refactor.

