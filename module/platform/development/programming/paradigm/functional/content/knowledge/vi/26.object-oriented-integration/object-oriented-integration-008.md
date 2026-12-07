# Áp dụng kỹ thuật hàm trong ứng dụng Spring mà vẫn rõ vòng đời thành phần

**Lập trình hàm và lập trình hướng đối tượng không loại trừ nhau.** Trong một ứng dụng Spring, ta vẫn cần đối tượng để quản lý dependency, vòng đời bean, giao tiếp cơ sở dữ liệu và HTTP. Đồng thời, các quy tắc nghiệp vụ có thể được biểu diễn bằng **hàm thuần** nhận dữ liệu bất biến và trả về kết quả mới. Cách kết hợp này giúp chương trình vừa dễ kiểm thử, vừa giữ rõ ai quản lý tài nguyên và khi nào tác dụng phụ xảy ra.

Thách thức không nằm ở việc thay mọi method Java bằng lambda. Thách thức là **không nhầm một bean singleton với một đối tượng dành riêng cho mỗi request**, không vô tình giữ trạng thái người dùng trong closure của bean dùng chung, và không để sự lazy của Stream hoặc callback che khuất các ranh giới giao dịch, tài nguyên hoặc xử lý lỗi.

Bài học thuộc chương **Tích hợp hướng đối tượng** của module **`FUNCTIONAL_PROGRAMMING`**. Các ví dụ lấy Spring Boot 3.x, Spring Framework 6.x và Java 17 làm bối cảnh minh họa, tập trung vào khái niệm ổn định: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, vòng đời bean và kiểm soát tác dụng phụ. Cú pháp cấu hình cụ thể có thể điều chỉnh theo phiên bản đang dùng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **vòng đời bean Spring** với **vòng đời dữ liệu nghiệp vụ**, request HTTP và tài nguyên I/O.
- Thiết kế ứng dụng theo **functional core, imperative shell**: phần lõi thuần xử lý giá trị, phần vỏ điều phối hiệu ứng.
- Dùng `record`, `List.copyOf`, `Function`, `Predicate`, `Optional` và Stream mà không lạm dụng abstraction.
- Viết `@Service` singleton **không giữ trạng thái theo request**, bảo đảm hợp đồng phù hợp với xử lý đồng thời.
- Hiểu lựa chọn `singleton`, `prototype`, `request`, `session` và khi nào cần `ObjectProvider` hoặc scoped proxy.
- Xác định ranh giới `@Transactional`, Spring AOP proxy, `@Async`, listener và những tác dụng phụ không được transaction tự hoàn tác.
- Kiểm thử hàm nghiệp vụ mà không khởi động Spring; kiểm thử wiring và hạ tầng bằng mức tích hợp thích hợp.

## 2. Hai câu hỏi khác nhau: ai quản lý đối tượng và ai xử lý phép tính?

**Spring container** trả lời các câu hỏi như: bean được tạo khi nào, phụ thuộc bean khác ra sao, scope là gì, có callback khởi tạo/hủy nào, có proxy bao quanh method hay không.

**Thiết kế hàm** trả lời: dữ liệu đi vào là gì, phép tính có phụ thuộc trạng thái bên ngoài không, kết quả có bị thay đổi qua alias không, các bước có thể hợp thành và kiểm thử độc lập không.

Không nên dùng hai bộ câu hỏi như thể chúng là một.

| Phân tầng | Vấn đề chính | Ví dụ |
| --- | --- | --- |
| Spring container | Tạo, kết nối và quản lý bean | `@Service`, `@Repository`, `@Bean`, bean scope |
| Ứng dụng/use case | Điều phối một tác vụ | Lấy giá sản phẩm, gọi hàm báo giá, ghi đơn |
| Lõi nghiệp vụ | Phép tính, quy tắc và bất biến | `calculateQuote(lines, rules)` |
| Hạ tầng | Tác dụng phụ và tài nguyên | Database, HTTP client, message broker |
| Request/response | Dữ liệu ở ranh giới giao tiếp | JSON request, mã HTTP, DTO |

**Một bean không mặc nhiên là hàm thuần.** Method của `@Service` có thể truy vấn database, đọc đồng hồ hoặc gửi thông báo. Ngược lại, **một hàm thuần không nhất thiết phải được đăng ký thành bean**. Đôi khi một static method hoặc đối tượng giá trị nhỏ là đủ.

Sự kết hợp phù hợp là dùng container để quản lý **đối tượng có dependency/vòng đời**, và dùng hàm thuần để quản lý **logic có thể xác định từ dữ liệu đầu vào**.

## 3. Kiến trúc functional core / imperative shell

Mô hình thực dụng là phân tách:

- **Functional core:** các hàm nhận giá trị hợp lệ, không truy vấn hệ thống bên ngoài, không sửa trạng thái ngoài và trả kết quả có thể suy ra từ đầu vào.
- **Imperative shell:** nhận yêu cầu, kiểm tra dữ liệu ở ranh giới, truy vấn adapter, gọi lõi thuần, quản lý giao dịch và thực hiện hiệu ứng đã được thiết kế.

```mermaid
flowchart TD
    A["HTTP request"] --> B["Spring Controller"]
    B --> C["Application Service (singleton)"]
    C --> D["Catalog/Repository adapter (I/O)"]
    D --> C
    C --> E["Functional Core: pure quote calculation"]
    F["Immutable PricingRules bean"] --> E
    E --> C
    C --> G["HTTP response / event / persistence"]
```

Có thể viết theo công thức:

```text
Kết quả = PureCore(dữ liệu đã xác thực, cấu hình bất biến)

Ứng dụng = đọc dữ liệu + PureCore + ghi/xuất kết quả
            ^                         ^
         có hiệu ứng                có hiệu ứng
```

Từ góc nhìn lập trình hàm, ta cố ý giữ **điểm vào/ra của tác dụng phụ** ở bên ngoài lõi tính toán. Điều này làm test đơn vị đơn giản hơn và giúp tìm nguyên nhân khi xảy ra lỗi I/O.

## 4. Vòng đời Spring bean khác vòng đời request

Mặc định, một bean do Spring quản lý có scope **singleton trong phạm vi một ApplicationContext**. Nghĩa là container thường tạo **một đối tượng bean cho mỗi bean definition trong context**, và dùng lại tham chiếu đó cho nhiều nơi yêu cầu bean.

**Singleton của Spring không đồng nghĩa singleton toàn bộ JVM**, cũng không có nghĩa một đối tượng được tạo mới cho từng request.

| Scope | Khi nào bean được tạo/dùng? | Điểm dễ nhầm |
| --- | --- | --- |
| `singleton` (mặc định) | Một bean instance theo định nghĩa trong container | Nhiều request cùng gọi method trên bean |
| `prototype` | Mỗi lần container được yêu cầu cung cấp bean sẽ tạo instance mới | Inject trực tiếp vào singleton **không** tự tạo mới mỗi lần gọi method |
| `request` | Theo vòng đời một HTTP request trong môi trường web phù hợp | Chỉ tồn tại khi có request scope đang hoạt động |
| `session` | Theo HTTP session | Nhiều request trong cùng session có thể truy cập state cùng bean |
| Application/websocket scopes | Phụ thuộc môi trường hỗ trợ | Không dùng thay cho dữ liệu nghiệp vụ bất biến |

Ví dụ:

```java
@Service
public class QuoteService {
    // Nếu không khai báo scope khác, QuoteService là singleton.
}
```

Hai request HTTP có thể gọi `QuoteService.calculate` **đồng thời trên cùng instance**. Spring không tự khóa mọi method bean singleton để bảo vệ các trường mutable.

Đây là lý do quan trọng để **để dữ liệu theo request ở biến cục bộ** và chỉ lưu dependency/cấu hình ổn định trong các trường `final` của service.

### 4.1. Singleton an toàn không phải do chữ final trên class

Một service chỉ giữ các dependency:

```java
@Service
class StatelessPricingService {
    private final PriceCatalog catalog;
    private final PricingRules rules;

    StatelessPricingService(PriceCatalog catalog, PricingRules rules) {
        this.catalog = catalog;
        this.rules = rules;
    }

    Quote calculate(QuoteRequest request) {
        // Dùng biến cục bộ cho dữ liệu của request.
        // Không lưu request vào trường của bean.
        return calculateFromRequest(request);
    }
}
```

Đây là **mã phác họa cấu trúc**, các kiểu và hàm phụ sẽ được định nghĩa ở ví dụ hoàn chỉnh phía dưới. Điểm quan trọng là không lưu `currentRequest` hoặc `currentQuote` làm field của bean. `final` ở dependency ngăn gán lại tham chiếu, nhưng **không tự làm dependency mutable trở thành bất biến hoặc thread-safe**.

Một service singleton có thể vẫn không an toàn nếu dependency mà nó dùng chia sẻ trạng thái mutable không có đồng bộ. Hãy đánh giá toàn bộ các đối tượng reachable mà service dựa vào.

## 5. Thiết kế lõi thuần bằng kiểu giá trị bất biến

Ta lấy bài toán báo giá một giỏ hàng. Các quy tắc minh họa:

1. Mỗi dòng hàng có mã SKU, giá đơn vị tính bằng VND và số lượng dương.
2. Tổng tiền hàng bằng tổng `unitPriceVnd × quantity`.
3. Giảm `10%` tiền hàng, lấy phần nguyên theo đơn vị VND.
4. Nếu số tiền **sau giảm** dưới `300.000` VND, cộng `30.000` VND phí vận chuyển.
5. Nếu tràn kiểu `long`, ném ngoại lệ thay vì âm thầm ghi một số tiền sai.

Giả sử giá đã được **lấy ở phía server** từ nguồn có thẩm quyền. Không dùng giá do client gửi trực tiếp để chốt tiền thanh toán.

Dùng Java `record` để biểu diễn dữ liệu:

```java
import java.util.Objects;

record PricedLine(String sku, long unitPriceVnd, int quantity) {
    PricedLine {
        Objects.requireNonNull(sku, "sku");

        if (sku.isBlank() || unitPriceVnd < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid priced line");
        }
    }
}

record PricingRules(
        int discountPercent,
        long freeShippingAtVnd,
        long shippingFeeVnd
) {
    PricingRules {
        if (discountPercent < 0 || discountPercent > 100 ||
            freeShippingAtVnd < 0 || shippingFeeVnd < 0) {
            throw new IllegalArgumentException("Invalid pricing rules");
        }
    }
}

record Quote(
        long subtotalVnd,
        long discountVnd,
        long shippingFeeVnd,
        long totalVnd
) {}
```

`PricedLine` và `PricingRules` chỉ chứa `String` và primitive, không có getter trả mutable object. Đây là các giá trị thuận tiện cho hàm thuần. `record` sẽ **không tự tạo bất biến sâu** nếu thành phần của nó là mảng hoặc `List` mutable; trường hợp đó cần defensive copy.

Hàm tính toán:

```java
import java.util.List;
import java.util.Objects;

final class QuoteFunctions {
    private QuoteFunctions() {}

    static Quote calculate(
            List<PricedLine> input,
            PricingRules rules
    ) {
        Objects.requireNonNull(input, "input");
        Objects.requireNonNull(rules, "rules");

        List<PricedLine> lines = List.copyOf(input);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart is empty");
        }

        long subtotal = lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        line.quantity()
                ))
                .reduce(0L, Math::addExact);

        long discount = Math.multiplyExact(
                subtotal,
                rules.discountPercent()
        ) / 100L;

        long afterDiscount = Math.subtractExact(
                subtotal,
                discount
        );

        long shipping = afterDiscount >= rules.freeShippingAtVnd()
                ? 0L
                : rules.shippingFeeVnd();

        long total = Math.addExact(afterDiscount, shipping);

        return new Quote(subtotal, discount, shipping, total);
    }
}
```

Với dòng `BOOK × 2` giá `100.000` VND và `PEN × 1` giá `40.000` VND:

| Bước | Giá trị |
| --- | ---: |
| Tiền hàng | 240.000 VND |
| Giảm 10% | 24.000 VND |
| Tiền hàng sau giảm | 216.000 VND |
| Phí vận chuyển | 30.000 VND |
| Tổng báo giá | 246.000 VND |

Vì sao `QuoteFunctions.calculate` có thể coi là thuần trong phạm vi các giá trị đầu vào hợp lệ?

- Không đọc database, đồng hồ, biến mutable dùng chung hay Spring context.
- Không sửa danh sách nguồn và không thay đổi `PricedLine`.
- Luật tính được truyền rõ bằng `PricingRules`.
- Cùng `input` và `rules`, hàm trả cùng kết quả hoặc cùng kiểu lỗi số học/xác thực theo hợp đồng.

`List.copyOf` tạo snapshot container, nhưng không chụp nguyên tử nếu một luồng khác đồng thời sửa input; ở ứng dụng thật, dữ liệu phải được quản lý quyền sở hữu hoặc snapshot tại ranh giới phù hợp.

**Lưu ý:** Phép tính chiết khấu này là quy tắc minh họa. Ứng dụng tài chính thật phải xác định rõ đơn vị, làm tròn, thứ tự áp dụng khuyến mãi, phí và xử lý số tiền lớn. Một hàm thuần vẫn có thể hiện thực **sai chính sách nghiệp vụ** nếu quy tắc thiết kế ban đầu không đúng.

## 6. Ví dụ Spring Boot 3 / Java 17: từ request đến hàm thuần

Để thấy rõ container và logic nghiệp vụ phối hợp ra sao, dưới đây là ứng dụng Spring MVC nhỏ. Ví dụ dùng `spring-boot-starter-web`, chạy với Java 17 và cố tình dùng catalog tĩnh trong bộ nhớ; chưa đưa cơ sở dữ liệu hoặc cơ chế thanh toán thực vào luồng.

Toàn bộ ví dụ đặt trong tệp `FunctionalQuoteApplication.java` thuộc cùng package `example.functional`. Các lớp lồng tĩnh giúp đoạn mã tự chứa; trong dự án thật, nên tách các kiểu thành file riêng theo module/layer.

```java
package example.functional;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Repository;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@SpringBootApplication
public class FunctionalQuoteApplication {

    public static void main(String[] args) {
        SpringApplication.run(FunctionalQuoteApplication.class, args);
    }

    // -------- HTTP request --------

    public record RequestedLine(String sku, int quantity) {
        public RequestedLine {
            if (sku == null || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid requested line"
                );
            }
        }
    }

    public record QuoteRequest(List<RequestedLine> lines) {
        public QuoteRequest {
            if (lines == null || lines.isEmpty() ||
                    lines.stream().anyMatch(Objects::isNull)) {
                throw new IllegalArgumentException("Invalid cart");
            }
            lines = List.copyOf(lines);
        }
    }

    // -------- Immutable domain values --------

    public record PricedLine(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public PricedLine {
            if (sku == null || sku.isBlank() ||
                    unitPriceVnd < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record PricingRules(
            int discountPercent,
            long freeShippingAtVnd,
            long shippingFeeVnd
    ) {
        public PricingRules {
            if (discountPercent < 0 || discountPercent > 100 ||
                    freeShippingAtVnd < 0 || shippingFeeVnd < 0) {
                throw new IllegalArgumentException(
                        "Invalid pricing rules"
                );
            }
        }
    }

    public record Quote(
            long subtotalVnd,
            long discountVnd,
            long shippingFeeVnd,
            long totalVnd
    ) {}

    // -------- Functional core: không phụ thuộc Spring --------

    public static final class QuoteFunctions {
        private QuoteFunctions() {}

        public static Quote calculate(
                List<PricedLine> source,
                PricingRules rules
        ) {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(rules, "rules");
            List<PricedLine> lines = List.copyOf(source);

            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Cart is empty");
            }

            long subtotal = lines.stream()
                    .mapToLong(line -> Math.multiplyExact(
                            line.unitPriceVnd(),
                            line.quantity()
                    ))
                    .reduce(0L, Math::addExact);

            long discount = Math.multiplyExact(
                    subtotal,
                    rules.discountPercent()
            ) / 100L;

            long afterDiscount =
                    Math.subtractExact(subtotal, discount);

            long shipping =
                    afterDiscount >= rules.freeShippingAtVnd()
                            ? 0L
                            : rules.shippingFeeVnd();

            return new Quote(
                    subtotal,
                    discount,
                    shipping,
                    Math.addExact(afterDiscount, shipping)
            );
        }
    }

    // -------- Port + adapter: đọc giá phía server --------

    public interface PriceCatalog {
        OptionalLong findUnitPriceVnd(String sku);
    }

    @Repository
    public static class FixedPriceCatalog implements PriceCatalog {
        private final Map<String, Long> prices = Map.of(
                "BOOK", 100_000L,
                "PEN", 40_000L
        );

        @Override
        public OptionalLong findUnitPriceVnd(String sku) {
            Long price = prices.get(sku);
            return price == null
                    ? OptionalLong.empty()
                    : OptionalLong.of(price);
        }
    }

    // -------- Application shell: điều phối dependency --------

    @Service
    public static class QuoteService {
        private final PriceCatalog catalog;
        private final PricingRules rules;

        public QuoteService(
                PriceCatalog catalog,
                PricingRules rules
        ) {
            this.catalog = catalog;
            this.rules = rules;
        }

        public Quote calculate(QuoteRequest request) {
            Objects.requireNonNull(request, "request");

            List<PricedLine> pricedLines =
                    request.lines().stream()
                            .map(line -> new PricedLine(
                                    line.sku(),
                                    catalog.findUnitPriceVnd(line.sku())
                                            .orElseThrow(() ->
                                                    new IllegalArgumentException(
                                                            "Unknown SKU: " +
                                                            line.sku()
                                                    )
                                            ),
                                    line.quantity()
                            ))
                            .toList();

            return QuoteFunctions.calculate(pricedLines, rules);
        }
    }

    // -------- HTTP adapter --------

    @RestController
    @RequestMapping("/quotes")
    public static class QuoteController {
        private final QuoteService service;

        public QuoteController(QuoteService service) {
            this.service = service;
        }

        @PostMapping
        public Quote create(@RequestBody QuoteRequest request) {
            return service.calculate(request);
        }
    }

    @RestControllerAdvice
    public static class QuoteErrors {
        @ExceptionHandler(IllegalArgumentException.class)
        public ResponseEntity<Map<String, String>> badInput(
                IllegalArgumentException error
        ) {
            return ResponseEntity.badRequest().body(
                    Map.of("error", error.getMessage())
            );
        }
    }

    // -------- Spring quản lý cấu hình bất biến --------

    @Configuration(proxyBeanMethods = false)
    public static class PricingConfiguration {
        @Bean
        public PricingRules pricingRules() {
            return new PricingRules(10, 300_000, 30_000);
        }
    }
}
```

Request minh họa:

```http
POST /quotes HTTP/1.1
Content-Type: application/json

{
  "lines": [
    { "sku": "BOOK", "quantity": 2 },
    { "sku": "PEN", "quantity": 1 }
  ]
}
```

Kết quả từ nghiệp vụ:

```json
{
  "subtotalVnd": 240000,
  "discountVnd": 24000,
  "shippingFeeVnd": 30000,
  "totalVnd": 246000
}
```

### 6.1. Thành phần nào có vòng đời Spring?

| Thành phần | Ai quản lý vòng đời? | Có giữ state theo request không? |
| --- | --- | --- |
| `QuoteController` | Spring, bean singleton mặc định | Không |
| `QuoteService` | Spring, bean singleton mặc định | Không; chỉ giữ dependency `final` |
| `FixedPriceCatalog` | Spring, bean singleton mặc định | Giữ `Map.of` không sửa được |
| `PricingRules` | Spring tạo từ `@Bean`; singleton mặc định | Là record bất biến |
| `QuoteFunctions` | **Không phải bean**; Java class với static method | Không |
| `QuoteRequest`, `RequestedLine` | Tạo từ dữ liệu HTTP khi binding | Dữ liệu riêng của request |
| `PricedLine` và `Quote` | Tạo trong lời gọi nghiệp vụ | Dữ liệu giá trị của lần tính |

Dù `QuoteService` là singleton, mỗi lần gọi `calculate` có các biến cục bộ `request` và `pricedLines` riêng. Trạng thái của từng request **không bị ghi vào field** của service.

### 6.2. Tại sao controller không tính tiền trực tiếp?

Controller tập trung vào HTTP. `QuoteService` điều phối việc lấy giá từ `PriceCatalog` và gọi hàm thuần. `QuoteFunctions` tập trung vào quy tắc tính.

Điều này cho phép thay `FixedPriceCatalog` bằng một adapter JDBC/JPA hoặc HTTP client mà **không phải sửa công thức báo giá**. Ngược lại, khi thay quy tắc giảm giá, test của `QuoteFunctions` có thể chạy mà không cần dựng Spring context.

### 6.3. Các giới hạn có chủ đích của ví dụ

- Catalog là dữ liệu bộ nhớ cố định, không phải cơ sở dữ liệu hoặc giá sản phẩm cập nhật theo thời gian.
- `PricingRules` được tạo từ hằng số để tập trung vào vòng đời; ứng dụng thật có thể bind cấu hình qua `@ConfigurationProperties`, kiểm tra giá trị và xác định chính sách thay đổi cấu hình.
- `QuoteErrors` minh họa quy đổi một lỗi đầu vào sang HTTP 400; lỗi parse JSON có thể được Spring MVC bọc thành loại exception khác, nên API sản phẩm cần cơ chế xử lý lỗi ở ranh giới HTTP đầy đủ hơn.
- `ArithmeticException` do tràn số không tự thành lỗi đầu vào 400. Cần định nghĩa cách phân loại, ghi log và phản hồi khi phép tính số tiền vượt giới hạn.
- Không có xử lý thuế, kho, điều kiện khuyến mãi chồng nhau hoặc lưu đơn hàng; không dùng demo này làm hệ thống thanh toán sản xuất.

## 7. Bean singleton có thể chứa hàm, nhưng đừng chứa trạng thái request

Một sai lầm nguy hiểm:

```java
@Service
class UnsafeCartService {
    private List<String> currentSkus;

    void start(List<String> skus) {
        this.currentSkus = skus;
    }

    int count() {
        return currentSkus.size();
    }
}
```

Giả sử request A gọi `start(["BOOK"])`, request B gọi `start(["PEN", "BAG"])` rồi A gọi `count()`. Cả hai dùng **cùng instance singleton**, nên A có thể nhận kết quả của B.

Không khắc phục bằng cách thêm `final` vào tham chiếu danh sách nếu danh sách vẫn bị sửa. Cũng không nên mặc định thêm `synchronized` cho toàn bộ service để “giữ riêng từng request”: vừa có thể tạo nghẽn, vừa khó xác định ranh giới một use case gồm nhiều method.

Cách đơn giản hơn là truyền dữ liệu vào **tham số**:

```java
@Service
class SafeCartService {
    int count(List<String> skus) {
        return skus.size();
    }
}
```

Ở đây không có state của request lưu trên bean. Nếu nguồn đầu vào mutable và có thể bị sửa từ luồng khác, ứng dụng còn phải xác định ownership, snapshot và yêu cầu đồng thời ở ranh giới thích hợp.

### 7.1. Closure cũng có thể giữ tham chiếu nguy hiểm

Lambda là một giá trị và có thể capture dữ liệu:

```java
List<String> skus = new ArrayList<>(List.of("BOOK"));

Supplier<Integer> countLater = () -> skus.size();

skus.add("PEN");
System.out.println(countLater.get()); // 2
```

`skus` là biến cục bộ effectively final, nhưng **đối tượng ArrayList mà nó trỏ tới vẫn mutable**. Lambda giữ tham chiếu, không chụp bất biến nội dung danh sách.

Nếu cất `countLater` vào field của singleton, cache hoặc hàng đợi async, ta có nguy cơ kéo theo dữ liệu request và trạng thái mutable vượt khỏi vòng đời mong muốn.

Khi thật sự cần trì hoãn phép tính, có thể tạo snapshot:

```java
List<String> snapshot = List.copyOf(skus);
Supplier<Integer> stableCount = () -> snapshot.size();
```

Với phần tử `String` bất biến, snapshot này ổn định về nội dung. Nếu phần tử là đối tượng mutable, cần tiếp tục xét phòng vệ ở cấp phần tử.

## 8. Chọn scope theo ý nghĩa trạng thái, không theo sở thích cú pháp

Không phải mọi thứ đều nên biến thành singleton. Nhưng cũng không nên chuyển một service sang request scope chỉ vì nó đang giữ state theo request do thiết kế chưa tốt.

### 8.1. Khi nào cần request scope?

Có những thông tin thực sự gắn với vòng đời request, ví dụ một đối tượng tổng hợp metadata được cung cấp qua container:

```java
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.context.annotation.ScopedProxyMode;
import org.springframework.stereotype.Component;
import org.springframework.web.context.annotation.RequestScope;

@Component
@RequestScope(proxyMode = ScopedProxyMode.TARGET_CLASS)
class RequestTrace {
    private final String traceId;

    RequestTrace(HttpServletRequest request) {
        String header = request.getHeader("X-Trace-Id");
        this.traceId = header == null ? "" : header;
    }

    String traceId() {
        return traceId;
    }
}
```

Với request scope, mỗi HTTP request có thể nhận một đối tượng `RequestTrace` riêng. Khi bean singleton cần tham chiếu tới bean request-scoped, **scoped proxy** giúp việc tra cứu đối tượng đích diễn ra trong request hiện hành.

Nhưng đừng nhầm:

- Proxy được inject vào singleton **không làm singleton trở thành request-scoped**.
- Request scope cần một request context đang hoạt động; gọi nó từ một background thread không có context có thể lỗi.
- Dữ liệu bảo mật hoặc quyền truy cập vẫn phải được xác thực; giá trị header như `X-Trace-Id` không tự đáng tin.
- Một giá trị bất biến truyền qua tham số thường đơn giản hơn việc lạm dụng scoped bean trong toàn bộ lõi nghiệp vụ.

### 8.2. Prototype không tự được tạo lại mỗi lần service gọi method

Xét một bean:

```java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
class WorkBuffer {
    // Trạng thái dùng cho một tác vụ.
}
```

Nếu `WorkBuffer` được inject trực tiếp vào constructor của một **singleton service**, dependency ấy thường được resolve khi singleton được tạo. Không có nghĩa Spring tự tạo `WorkBuffer` mới trong mỗi lần gọi method của service.

Khi muốn lấy một prototype mới theo nhu cầu, dùng cơ chế tra cứu có chủ đích như `ObjectProvider`:

```java
import org.springframework.beans.factory.ObjectProvider;

@Service
class BufferService {
    private final ObjectProvider<WorkBuffer> buffers;

    BufferService(ObjectProvider<WorkBuffer> buffers) {
        this.buffers = buffers;
    }

    void handleOneTask() {
        WorkBuffer buffer = buffers.getObject();
        // Mỗi lời gọi getObject yêu cầu một instance prototype.
    }
}
```

Spring container thường quản lý việc tạo và khởi tạo prototype; **nó không tự theo dõi và gọi callback hủy cho từng prototype** như cơ chế vòng đời singleton thông thường. Nếu prototype giữ tài nguyên cần đóng, người dùng phải xác định rõ trách nhiệm giải phóng.

**Đánh đổi:** Khi một tác vụ chỉ cần vài biến cục bộ hoặc record bất biến, không cần tạo prototype bean. Dùng prototype khi thật sự có đối tượng mang state/vòng đời riêng và cần container hỗ trợ tạo dependency.

### 8.3. Session scope không tự bảo đảm an toàn đồng thời

Một session có thể có nhiều request đồng thời. Nếu session-scoped bean có mutable fields, việc dùng scope này không tự loại bỏ race condition. Cần mô hình state, đồng bộ hoặc chiến lược lưu trữ phù hợp.

Tóm lại: **scope là quy tắc sở hữu bean**, không phải lời hứa rằng mọi trạng thái của bean đều bất biến hay thread-safe.

## 9. Constructor injection giúp tách chức năng khỏi hạ tầng

Dependency injection thuận lợi nhất khi mỗi bean có các dependency **tường minh**:

```java
@Service
class NotificationUseCase {
    private final MessageGateway gateway;
    private final MessageFormatter formatter;

    NotificationUseCase(
            MessageGateway gateway,
            MessageFormatter formatter
    ) {
        this.gateway = gateway;
        this.formatter = formatter;
    }

    void send(Notification notification) {
        String text = formatter.format(notification);
        gateway.send(text);
    }
}
```

Đoạn này minh họa một cấu trúc; `MessageGateway`, `MessageFormatter` và `Notification` là các kiểu miền do ứng dụng định nghĩa.

- `formatter.format` nên là phép biến đổi thuần: `Notification → String`.
- `gateway.send` là tác dụng phụ, thuộc adapter.
- `NotificationUseCase` điều phối hai trách nhiệm nhưng không tự lưu state theo request.
- Constructor injection giúp unit test truyền fake/stub thay vì tự tạo Spring context.

Một constructor với **một constructor duy nhất** không cần bắt buộc gắn `@Autowired` trong Spring hiện đại để thực hiện constructor injection.

### 9.1. Có nên inject Function/Predicate trực tiếp?

Có thể định nghĩa một bean mang kiểu functional interface:

```java
@Configuration(proxyBeanMethods = false)
class DiscountFunctions {
    @Bean
    UnaryOperator<Long> cappedAtMillion() {
        return amount -> Math.min(amount, 1_000_000L);
    }
}
```

Tuy nhiên, khi có nhiều bean `Function<A,B>` hoặc `Predicate<T>` cùng generic signature, injection có thể mơ hồ và cần `@Qualifier` hoặc một kiểu giao diện chuyên biệt.

Quan trọng hơn, tên nghiệp vụ thường có giá trị hơn kiểu `Function` chung:

```java
@FunctionalInterface
interface DiscountPolicy {
    long discountFor(long subtotalVnd);
}
```

Nếu đây là một **chính sách cần được cấu hình/thay thế** theo môi trường, đăng ký nó thành bean có thể hợp lý. Nhưng nếu chỉ là một helper một dòng không có dependency hay vòng đời, đưa nó vào Spring container có thể làm tăng số lượng bean không cần thiết.

**Quy tắc:** Đừng biến mọi lambda thành bean, và đừng vì dùng `@Component` mà quên định nghĩa hợp đồng thuần của thao tác.

## 10. Vòng đời khởi tạo và hủy: nơi thích hợp cho hiệu ứng quản lý tài nguyên

Spring hỗ trợ callback vòng đời như `@PostConstruct` và `@PreDestroy`:

```java
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

@Component
class ManagedClient {
    @PostConstruct
    void initialize() {
        // Khởi tạo tài nguyên/kiểm tra cấu hình.
    }

    @PreDestroy
    void shutdown() {
        // Đóng tài nguyên do bean này sở hữu.
    }
}
```

Lưu ý:

- Constructor nên ưu tiên thiết lập bất biến và dependency. Không nên để hàm tính toán thuần phải phụ thuộc vào việc Spring gọi callback vòng đời.
- Một số thao tác I/O khởi tạo có thể phù hợp ở lifecycle hook hoặc một cơ chế startup được quản lý; khi cần retry/health-check, phải thiết kế theo đặc tính vận hành, không chỉ đặt I/O tùy ý vào constructor.
- Với singleton do Spring quản lý, container thường chịu trách nhiệm gọi callback hủy khi đóng context theo vòng đời bình thường.
- Prototype có quy tắc hủy khác; tài nguyên ở request/session scope cũng phải được quản lý theo hợp đồng scope.
- `@PreDestroy` không bảo đảm chạy nếu tiến trình bị dừng đột ngột. Không dựa vào nó làm cơ chế duy nhất bảo đảm giao dịch hoặc gửi sự kiện quan trọng.

Một biểu thức `Supplier` hoặc lambda **không có vòng đời Spring riêng** trừ khi chính nó được đăng ký như bean hoặc gắn với một thành phần có vòng đời được quản lý. Giữ `InputStream` hay transaction bên trong closure rồi dùng về sau rất dễ tạo rò rỉ tài nguyên.

## 11. `@Transactional`: ranh giới hiệu ứng, không phải thuộc tính của hàm thuần

Khi có database, transaction là trách nhiệm của **application shell/persistence boundary**, không nên bị giấu trong công thức tính giá trị.

Ví dụ minh họa với một repository lưu DB:

```java
@Service
class CheckoutService {
    private final DatabaseOrders orders;
    private final QuoteCalculator calculator;

    CheckoutService(
            DatabaseOrders orders,
            QuoteCalculator calculator
    ) {
        this.orders = orders;
        this.calculator = calculator;
    }

    @Transactional
    public SavedOrder checkout(CheckoutCommand command) {
        Quote quote = calculator.calculate(command);
        return orders.save(command, quote);
    }
}
```

Các kiểu `DatabaseOrders`, `QuoteCalculator`, `CheckoutCommand` và `SavedOrder` là ranh giới giao diện ứng dụng, không phải các lớp Spring có sẵn. Điểm quan trọng:

- `QuoteCalculator.calculate` có thể là hàm thuần nếu chỉ nhận dữ liệu đã chuẩn bị.
- `orders.save` là thao tác I/O thuộc phạm vi transaction.
- `@Transactional` gắn với cơ chế quản lý transaction của Spring, thông thường hoạt động thông qua **proxy**.
- Có `@Transactional` không có nghĩa mọi hệ thống bên ngoài như HTTP API hay message broker cũng được hoàn tác theo transaction của database.

### 11.1. Spring AOP proxy và self-invocation

Trong cấu hình Spring dựa trên proxy thông thường, lời gọi phải **đi qua proxy** mới kích hoạt advice:

```java
@Service
class InvoiceService {

    public void process() {
        persist(); // self-invocation: gọi qua this, không qua proxy.
    }

    @Transactional
    public void persist() {
        // Thao tác database.
    }
}
```

Nếu `process()` được gọi qua proxy, lời gọi nội bộ tới `persist()` vẫn là lời gọi trên `this`, nên **transaction advice của `persist()` không được áp dụng riêng** trong chế độ proxy tiêu chuẩn. Không nên suy ra có transaction mới chỉ vì method nội bộ mang annotation.

Tương tự, method reference `this::persist` cũng không “tự biến” đối tượng hiện tại thành proxy khi callback được gọi. Cần tổ chức ranh giới transaction tại method bean được gọi qua proxy hoặc dùng một cơ chế quản lý transaction tường minh.

Spring còn có những giới hạn phụ thuộc kiểu proxy, khả năng intercept method và cấu hình transaction. Không nên đặt annotation trên private helper rồi giả định proxy sẽ thực thi nó.

### 11.2. Tác dụng phụ bên ngoài transaction

Giả sử một workflow:

```text
Lưu đơn vào DB → gửi email → commit DB
```

Nếu email đã gửi nhưng transaction DB rollback, **Spring không thể thu hồi email**. Nếu DB commit rồi tiến trình chết trước khi gửi email, hệ thống có thể mất thông báo.

Với sự kiện có yêu cầu bền vững, có thể cân nhắc **transactional outbox**: ghi cả dữ liệu nghiệp vụ và bản ghi sự kiện vào cùng transaction DB; một worker khác đọc outbox và giao sự kiện với chính sách retry/idempotency. `@TransactionalEventListener(phase = AFTER_COMMIT)` có thể trì hoãn listener tới sau commit, nhưng **không tự cung cấp độ bền qua sự cố tiến trình**.

Điểm liên hệ với lập trình hàm: **lõi thuần tạo kết quả hoặc mô tả sự kiện cần phát**, còn phần vỏ chịu trách nhiệm quyết định **khi nào và bằng cách nào** thực hiện hiệu ứng, tránh nhầm lẫn giữa tính toán và giao dịch.

## 12. Lazy evaluation và vòng đời transaction/tài nguyên

`Stream` thường lazy: thao tác `map`/`filter` được thực thi khi có terminal operation. Điều này hữu ích, nhưng dễ nguy hiểm nếu Stream được xây bên trong một transaction rồi **tiêu thụ sau khi transaction đã đóng**.

Ví dụ thiết kế cần tránh:

```java
@Service
class ReportService {
    private final StreamingRepository repository;

    ReportService(StreamingRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Stream<OrderRow> getRows() {
        return repository.streamRows();
    }
}
```

Các kiểu `StreamingRepository` và `OrderRow` ở đây là API ứng dụng giả định. Nếu `streamRows()` trả Stream sử dụng tài nguyên DB/connection hoặc persistence context, việc trả stream ra khỏi method có thể khiến bên gọi tiêu thụ **sau khi ranh giới transaction đã kết thúc**.

Cách tổ chức thường an toàn hơn là thực hiện terminal operation **bên trong ranh giới tài nguyên** rồi trả dữ liệu đã vật chất hóa:

```java
@Transactional(readOnly = true)
public List<OrderSummary> listSummaries() {
    try (Stream<OrderRow> rows = repository.streamRows()) {
        return rows
                .map(row -> new OrderSummary(
                        row.id(),
                        row.amountVnd()
                ))
                .toList();
    }
}
```

Ví dụ giả định Stream do repository trả về hỗ trợ `close()` để giải phóng tài nguyên và kiểu `OrderSummary` là một giá trị không giữ đối tượng JPA lazy.

**Hai điểm cần nhớ:**

1. `@Transactional` chỉ đảm bảo ranh giới theo cách method thực sự được gọi qua transaction infrastructure, không kéo dài vô hạn theo vòng đời của Stream trả ra.
2. `Stream.toList()` tạo kết quả dữ liệu. Nó không tự đóng mọi Stream I/O; nguồn yêu cầu đóng cần được quản lý bằng `try-with-resources` hoặc cơ chế tương ứng.

Trong hệ thống có lượng dữ liệu rất lớn, không nhất thiết phải gọi `toList` để giữ tất cả trong RAM. Có thể tiêu thụ từng phần **trong transaction/resource scope** và phát kết quả theo một giao thức phù hợp, nhưng phải thiết kế backpressure, phân trang, lỗi và giới hạn bộ nhớ có chủ đích.

## 13. `@Async`, thread và request scope: không tự di chuyển context

Khi một bean singleton gọi method `@Async` qua proxy được cấu hình đúng, phần việc có thể chạy ở executor thread khác. Nhưng **các bean hoặc dữ liệu gắn với HTTP request không tự động luôn có hiệu lực ở thread nền**.

Điều nguy hiểm là capture tham chiếu đến `HttpServletRequest`, bean request-scoped hoặc một entity gắn persistence context rồi sử dụng sau khi request/transaction kết thúc.

Cách thực dụng là **chuyển dữ liệu cần thiết thành giá trị bất biến trước khi giao cho tác vụ nền**:

```java
record AuditCommand(
        String orderId,
        String actorId,
        long amountVnd
) {}

AuditCommand command = new AuditCommand(
        orderId,
        actorId,
        amountVnd
);

// Gửi giá trị độc lập sang tác vụ nền qua API được quản lý.
// auditDispatcher.submit(command);
```

Thay vì:

```java
// Tránh: callback kéo theo request hoặc state mutable ra khỏi scope.
// auditDispatcher.submit(() -> requestScopedBean.readAndSend());
```

Nếu workflow cần transaction, định danh người dùng, trace context hoặc security context khi chuyển thread, phải **truyền/khôi phục đúng ngữ cảnh qua cơ chế được hỗ trợ**, không giả định `ThreadLocal` hay scope của thread request luôn có mặt.

**Phân biệt:** `java.util.stream.Stream` không phải Reactor `Mono`/`Flux` của Spring WebFlux. Các kiểu Reactor có mô hình subscription, scheduler và xử lý bất đồng bộ riêng. Không nên chuyển một API blocking sang reactive bằng cách bọc nó trong lambda rồi gọi trực tiếp trên event-loop, hoặc xem `parallelStream()` như mô hình điều phối tác vụ mạng.

## 14. Optional và Result ở ranh giới domain/adapter

Hàm thuần hỗ trợ hợp thành tốt khi phân biệt **không có kết quả hợp lệ** với **lỗi**.

Ví dụ port catalog:

```java
interface PriceCatalog {
    OptionalLong findUnitPriceVnd(String sku);
}
```

- `OptionalLong.empty()`: SKU không có trong catalog theo hợp đồng này.
- Ngoại lệ từ database hoặc HTTP: lỗi truy xuất nguồn, không nên tự động chuyển hết thành empty.
- Giá âm: vi phạm bất biến của mô hình, cần kiểm tra tại ranh giới dữ liệu/giá.

Khi chuyển đổi từ adapter sang lõi:

```java
long unitPrice = catalog.findUnitPriceVnd(sku)
        .orElseThrow(() ->
                new UnknownProductException(sku)
        );
```

`UnknownProductException` là loại lỗi nghiệp vụ do ứng dụng tự định nghĩa, không phải kiểu có sẵn của Spring. Trong HTTP adapter, có thể ánh xạ lỗi này thành mã phản hồi phù hợp. Không để domain thuần biết về `ResponseEntity` hoặc `HttpStatus`.

Nếu có nhiều khả năng lỗi cần được **trả như dữ liệu**, có thể dùng sealed interface:

```java
sealed interface QuoteOutcome
        permits QuoteSucceeded, QuoteRejected {}

record QuoteSucceeded(Quote value) implements QuoteOutcome {}

record QuoteRejected(String reason) implements QuoteOutcome {}
```

Nhưng không cần đóng gói mọi lời gọi vào `Result` nếu chỉ có một đường lỗi được xử lý tốt bằng exception hoặc dữ liệu vắng mặt. Chọn mô hình lỗi dựa trên **quy tắc nghiệp vụ và khả năng hợp thành**, không phải phong cách cú pháp.

## 15. Kiểm thử hàm thuần trước, kiểm thử Spring wiring sau

Một lợi thế lớn của thiết kế này là có thể kiểm tra quy tắc giá **mà không khởi động container**.

### 15.1. Unit test lõi nghiệp vụ

Ví dụ JUnit 5 cho các kiểu ở `FunctionalQuoteApplication`:

```java
package example.functional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;

import example.functional.FunctionalQuoteApplication.PricedLine;
import example.functional.FunctionalQuoteApplication.PricingRules;
import example.functional.FunctionalQuoteApplication.Quote;
import example.functional.FunctionalQuoteApplication.QuoteFunctions;

class QuoteFunctionsTest {

    @Test
    void computesQuoteFromImmutableInputs() {
        List<PricedLine> lines = List.of(
                new PricedLine("BOOK", 100_000L, 2),
                new PricedLine("PEN", 40_000L, 1)
        );

        PricingRules rules =
                new PricingRules(10, 300_000L, 30_000L);

        Quote result = QuoteFunctions.calculate(lines, rules);

        assertEquals(
                new Quote(240_000L, 24_000L, 30_000L, 246_000L),
                result
        );
    }

    @Test
    void rejectsInvalidAmount() {
        PricingRules rules =
                new PricingRules(10, 300_000L, 30_000L);

        assertThrows(
                ArithmeticException.class,
                () -> QuoteFunctions.calculate(
                        List.of(new PricedLine(
                                "EXPENSIVE",
                                Long.MAX_VALUE,
                                2
                        )),
                        rules
                )
        );
    }
}
```

Bài test không cần `@SpringBootTest`: `QuoteFunctions` không có dependency Spring, database hay network. Đây là biểu hiện rõ ràng rằng lõi tính toán đã được tách khỏi container.

### 15.2. Unit test service với fake adapter

Vì `QuoteService` nhận dependency qua constructor, có thể cung cấp fake catalog trực tiếp:

```java
import java.util.OptionalLong;

import example.functional.FunctionalQuoteApplication.*;

PriceCatalog fake = sku ->
        "BOOK".equals(sku)
                ? OptionalLong.of(100_000L)
                : OptionalLong.empty();

QuoteService service = new QuoteService(
        fake,
        new PricingRules(10, 300_000L, 30_000L)
);

Quote quote = service.calculate(
        new QuoteRequest(List.of(new RequestedLine("BOOK", 2)))
);

System.out.println(quote.totalVnd()); // 210000
```

Đầu vào có tiền hàng `200.000` VND, giảm `20.000` VND, còn `180.000` VND và cộng `30.000` VND vận chuyển, nên tổng `210.000` VND.

**Lưu ý:** Đây là đoạn minh họa có thể đặt bên trong method test; để biên dịch như một tệp Java độc lập cần đặt các lệnh trong method/class phù hợp. Không cần Spring context để xác minh logic điều phối với port fake.

### 15.3. Khi nào cần Spring integration test?

Dùng `@SpringBootTest` hoặc test slice như `@WebMvcTest`, `@DataJpaTest` khi cần kiểm tra điều mà **chỉ container/hạ tầng mới cung cấp**:

- Wiring của `@Bean`, `@Component`, qualifier và cấu hình properties.
- Xử lý JSON, validation, mã HTTP và exception handler.
- Transaction proxy, database mapping và lifecycle callbacks.
- Tương tác scope/proxy với request HTTP.
- Các kết nối hạ tầng hoặc hành vi bảo mật thực tế.

Không nên dùng `@SpringBootTest` cho mọi phép toán `Math.addExact` hoặc mọi điều kiện lọc list. Test có Spring sẽ chậm hơn và không giúp khám phá nhiều lỗi logic thuần bằng test đơn vị có dữ liệu đầu vào rõ ràng.

## 16. Dùng hàm bậc cao và hợp thành ở đúng nơi

Một mục tiêu của module lập trình hàm là biết chọn **hàm bậc cao** và **hợp thành** có ý nghĩa.

Ví dụ quy tắc chọn đơn hàng được thể hiện bằng các `Predicate`:

```java
record Order(String id, boolean paid, long amountVnd) {}

Predicate<Order> isPaid = Order::paid;
Predicate<Order> highValue =
        order -> order.amountVnd() >= 300_000L;

Predicate<Order> eligible =
        isPaid.and(highValue);

List<Order> selected = orders.stream()
        .filter(eligible)
        .toList();
```

Đây là ví dụ hình dạng hàm; `orders` và kiểu `Order` được giả định cùng phạm vi với đoạn code. Khi những predicate là hàm thuần, việc tách và hợp thành giúp kiểm thử từng quy tắc.

Không cần tạo bean `IsPaidPredicate` và bean `HighValuePredicate` chỉ vì có hai hàm. Ngược lại, nếu quy tắc là chiến lược được cấu hình hoặc có dependency đặc biệt, một interface nghiệp vụ được Spring inject có thể phù hợp.

### 16.1. Đừng biến pipeline thành nơi thực thi effect khó theo dõi

Tránh:

```java
List<Receipt> receipts = orders.stream()
        .map(order -> paymentGateway.charge(order))
        .toList();
```

Nếu `charge` thực sự gửi yêu cầu thu tiền, `map` đã trở thành một bước có tác dụng phụ, trong khi tên gọi và hình dạng pipeline dễ khiến người đọc tưởng đây chỉ là phép biến đổi dữ liệu. Ngoài ra, việc gọi `toList` khác `count` hoặc `findFirst` có thể thay đổi số lần/điểm gọi mapper; nếu dùng stream song song, thứ tự và độ đồng thời có thể khác.

Nếu mục tiêu là **tạo yêu cầu thanh toán**, hãy ánh xạ thuần sang các `PaymentCommand` bất biến. Sau đó, phần application shell xử lý các lệnh theo chính sách transaction, idempotency, retry và error handling phù hợp.

Điểm cần tránh là ẩn việc gửi tiền/ghi DB trong một biểu thức dùng để “lọc, map, lấy danh sách”, không phải cấm mọi lời gọi I/O trong chương trình dùng Stream.

## 17. Bảng quyết định kết hợp OOP và FP trong Spring

| Nhu cầu | Nơi đặt thích hợp | Lý do |
| --- | --- | --- |
| Tính tổng tiền, chiết khấu, thuế theo quy tắc đã xác định | Hàm thuần / domain service thuần | Dễ kiểm thử, suy luận theo dữ liệu |
| Kiểm tra bất biến của giá trị | Record constructor hoặc validator thuần | Không để giá trị sai lọt vào lõi |
| Tra cứu sản phẩm từ DB/HTTP | Repository/adapter | I/O và lỗi hạ tầng có ranh giới |
| Điều phối một use case | `@Service` stateless singleton | Constructor DI, gắn dependency, tổ chức transaction |
| Nhận và trả HTTP | `@RestController` | Giữ framework types ngoài domain |
| Cấu hình chính sách ổn định | `@Bean` / `@ConfigurationProperties` trả object bất biến | Lifecycle/configuration do container quản lý |
| Giá trị riêng cho request | Tham số, DTO bất biến; request scope khi thực sự cần | Tránh giữ state ở singleton |
| Đối tượng mutable tạo mới theo từng yêu cầu của container | Prototype + `ObjectProvider` khi có lý do | Rõ nơi cấp phát và giải phóng |
| Mở/đóng kết nối, file, transaction | Adapter hoặc resource scope | Không để tài nguyên trốn trong closure |
| Gửi sự kiện sau commit bền vững | Outbox/worker có cơ chế retry | Transaction DB không bao phủ mạng |
| Tính toán song song trên dữ liệu độc lập | Pipeline thuần, phép gộp kết hợp | Tránh race và hiệu ứng thứ tự |
| Workflow bất đồng bộ dài | Executor/queue/reactive pipeline phù hợp | Quản lý context, lỗi, retry, hủy và tài nguyên |

Mục tiêu là giữ **đường đi của dữ liệu** và **đường đi của tác dụng phụ** đủ rõ để người bảo trì xác định chính xác phần nào thuộc domain, phần nào thuộc container và phần nào thuộc hạ tầng.

## 18. Những lỗi thiết kế thường gặp

**“Đánh dấu `@Service` là mọi lời gọi tự thread-safe.”** Không. Scope singleton cho phép nhiều request gọi cùng bean; state mutable chia sẻ phải được xử lý rõ ràng.

**“Mỗi request HTTP được Spring tạo một service singleton mới.”** Không. Singleton là mặc định trong cùng ApplicationContext, không phải mỗi request.

**“Dùng lambda thì method trở thành thuần.”** Không. Lambda có thể ghi database, tăng biến đếm hoặc gọi mạng; tính thuần phụ thuộc hành vi.

**“Mọi hàm cần là một `@Bean` để quản lý được.”** Không. Hàm thuần nhỏ không có dependency hoặc vòng đời có thể là method/module bình thường.

**“Đổi bean thành prototype thì mỗi lần method chạy đều có instance mới.”** Không. Inject một prototype vào singleton thường chỉ resolve khi tạo singleton; cần `ObjectProvider` hoặc cơ chế tương đương khi muốn lấy mới cho từng lần.

**“Request-scoped bean có thể giữ rồi dùng ở background task.”** Không được giả định. Scope request có vòng đời giới hạn; background thread có thể không có request context hoạt động.

**“`@Transactional` trên method nội bộ luôn được kích hoạt.”** Không trong Spring AOP proxy mode thông thường khi self-invocation không đi qua proxy.

**“Transaction DB tự rollback email đã gửi.”** Không. Hiệu ứng ngoài database không trở thành một phần của transaction DB chỉ vì cùng nằm trong method `@Transactional`.

**“Một Stream được tạo trong transaction có thể trả ra và tiêu thụ tùy lúc.”** Không được giả định. Stream gắn với connection/persistence context có thể hết hiệu lực khi method transaction kết thúc.

**“Dùng `forEachOrdered` là làm cho toàn bộ pipeline song song an toàn.”** Không. Nó chỉ ràng buộc thứ tự terminal action; callback trung gian vẫn có thể chạy song song và chứa race.

**“Một record luôn bất biến sâu.”** Không. Nếu record chứa List mutable, array hoặc đối tượng lồng có setter, cần defensive copy/validation.

**“Mọi lỗi nên đổi thành `Optional.empty()` để code theo kiểu hàm.”** Không. Optional biểu diễn vắng mặt; lỗi I/O, dữ liệu sai và vi phạm invariant cần mô hình có chủ đích.

**“Test có Spring context luôn tốt hơn unit test.”** Không. Pure core nên được kiểm tra trực tiếp; integration test dành cho wiring, proxy, transaction và cơ chế framework.

## 19. Bài tập vận dụng

### Bài 1 — Chọn bean hay hàm thuần

Cho ba yêu cầu:

1. Làm tròn một số tiền theo quy tắc đã chốt.
2. Đọc tỷ giá từ API bên ngoài.
3. Tạo ID giao dịch từ cơ sở dữ liệu.

Hãy chỉ ra trách nhiệm nào có thể nằm trong pure core và trách nhiệm nào thuộc adapter/application shell. Giải thích vì sao một hàm tính toán có thể không cần `@Component`.

### Bài 2 — Phát hiện race condition trong singleton

```java
@Service
class ReportService {
    private String currentUserId;

    void begin(String userId) {
        currentUserId = userId;
    }

    String ownerOfReport() {
        return currentUserId;
    }
}
```

Hãy mô tả một lịch thực thi với hai request dẫn đến user A nhận dữ liệu user B. Sửa API thành method nhận `userId` và trả kết quả không lưu field. Nếu việc lấy user ID phụ thuộc security context, hãy chỉ ra vị trí thích hợp để chuyển thông tin đó thành một giá trị được xác thực.

### Bài 3 — Tách functional core

Một method `@Service` vừa gọi repository tìm sản phẩm, vừa tính khuyến mãi, vừa ghi log và tạo phản hồi HTTP. Hãy tách thành:

- Port truy vấn sản phẩm.
- Hàm thuần tính báo giá từ giá đã được xác thực.
- Application service điều phối.
- Controller ánh xạ kết quả/lỗi sang HTTP.

Nêu dữ liệu nào nên là record bất biến và vì sao không đưa `ResponseEntity` vào domain.

### Bài 4 — Prototype và ObjectProvider

Giải thích vì sao:

```java
@Service
class ExportService {
    private final MutableBuffer buffer;

    ExportService(MutableBuffer buffer) {
        this.buffer = buffer;
    }
}
```

không tạo buffer mới cho mỗi method call chỉ vì `MutableBuffer` có scope prototype. Viết lại theo mô hình `ObjectProvider<MutableBuffer>` hoặc bỏ bean nếu chỉ cần biến cục bộ.

### Bài 5 — Transaction proxy

Cho một bean có `process()` gọi `this.persist()`, trong đó chỉ `persist()` được gắn `@Transactional`. Hãy giải thích vì sao transaction advice có thể không chạy ở lời gọi nội bộ. Đề xuất một service khác chịu trách nhiệm phương thức giao dịch hoặc bố trí `@Transactional` ở use-case entry point được gọi qua proxy.

### Bài 6 — Stream và vòng đời tài nguyên

Một repository trả `Stream<OrderEntity>` gắn với connection DB. Service có `@Transactional` nhưng trả Stream để controller gọi `toList` sau đó. Vấn đề là gì? Hãy thiết kế lại để tiêu thụ Stream trong transaction và trả `List<OrderSummary>` bất biến hoặc dùng một cơ chế streaming có quản lý tài nguyên rõ ràng.

### Bài 7 — Outbox và tác dụng phụ

Một đơn hàng được commit thành công nhưng email thông báo chưa gửi vì tiến trình chết. Vì sao `@TransactionalEventListener(AFTER_COMMIT)` đơn thuần chưa đủ để đảm bảo không mất sự kiện? Mô tả mô hình outbox với transaction ghi đơn + event, worker gửi event, retry và yêu cầu idempotency.

### Bài 8 — Kiểm thử không khởi động Spring

Từ `QuoteFunctions.calculate`, hãy viết test cho:

- Giỏ có hai dòng với tổng `240.000` VND.
- Ngưỡng miễn phí ship tính **sau giảm giá**.
- Số lượng bằng `0` bị từ chối.
- Tràn số khi `unitPriceVnd × quantity` vượt `long`.

Sau đó chọn một integration test chỉ dành cho Spring: ví dụ xác minh `PricingRules` được inject đúng hoặc JSON lỗi được ánh xạ theo hợp đồng HTTP.

### Câu hỏi tự kiểm tra

**Nếu một service singleton chỉ có các field `final`, có thể kết luận mọi method của nó là pure và thread-safe không?**

**Không.** `final` ngăn gán lại field nhưng không bảo đảm dependency được tham chiếu là bất biến, không ngăn I/O, không ngăn truy cập clock hoặc state bên ngoài. Phải xét dữ liệu thực tế được đọc/ghi, scope của bean và cách gọi đồng thời.

## 20. Tổng kết

Kết hợp lập trình hàm với Spring không phải việc thay thế toàn bộ kiến trúc hướng đối tượng bằng lambda. Đó là việc **đặt phép tính thuần ở nơi có thể suy luận bằng dữ liệu** và **đặt dependency, scope, transaction, I/O cùng tài nguyên ở nơi có vòng đời rõ ràng**.

Hãy giữ `@Service` mặc định stateless, truyền dữ liệu request qua tham số/record bất biến, dùng constructor injection để nhìn rõ dependency, và viết logic nghiệp vụ dưới dạng các hàm nhận giá trị rồi trả kết quả. Khi cần bean có trạng thái, chọn scope theo **quyền sở hữu và vòng đời thật**; khi cần I/O, tổ chức nó ở shell với quản lý lỗi, giao dịch, đồng thời và tài nguyên phù hợp.

Với cách thiết kế ấy, Spring đảm nhận phần mà container làm tốt, còn tư duy functional programming đem lại **tính xác định, khả năng hợp thành và kiểm thử** cho lõi nghiệp vụ — hai mô hình bổ trợ nhau thay vì xung đột.
