# DTO tích hợp và tách biệt với entity hoặc mô hình nghiệp vụ nội bộ

Khi xây dựng HTTP client gọi dịch vụ bên ngoài, một lựa chọn tưởng như tiết kiệm thời gian là giải mã JSON trực tiếp vào entity của JPA hoặc đối tượng nghiệp vụ đang được sử dụng trong toàn hệ thống. Cách làm này khiến một thay đổi nhỏ từ API đối tác — đổi tên field, thêm trạng thái, thay cách biểu diễn tiền hoặc thời gian — có thể lan truyền tới database, business rule, controller và các test nội bộ.

**Integration DTO (Data Transfer Object)** là mô hình biểu diễn dữ liệu ở **ranh giới tích hợp**, theo hợp đồng của dịch vụ được gọi. **Domain model** biểu diễn khái niệm, quy tắc và bất biến nghiệp vụ của ứng dụng. **Persistence entity** biểu diễn cách ứng dụng lưu trữ dữ liệu. Ba mô hình có thể chứa một số field tương tự nhưng có *trách nhiệm thay đổi khác nhau*; không nên coi chúng là một.

Bài thuộc chương **Hợp đồng và dữ liệu** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trọng tâm là thiết kế HTTP client tin cậy: URI/HTTP status, giải mã response, validation, mapping, tách biệt model, xử lý lỗi, timeout, retry, bảo mật, quan sát và kiểm thử hợp đồng khi upstream thay đổi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt integration DTO, domain model, persistence entity và response DTO của chính ứng dụng.
2. Lý giải tại sao không trả thẳng JPA entity hoặc external DTO qua nhiều tầng.
3. Thiết kế adapter/anti-corruption layer chuyển external data thành kiểu dữ liệu nội bộ.
4. Viết DTO phản ánh tên field, nullability và cấu trúc JSON của đối tác.
5. Kiểm tra dữ liệu không đáng tin tại biên: identifier, enum, số lượng, tiền, thời gian, tính nhất quán.
6. Tách lỗi HTTP/transport/schema khỏi các lỗi nghiệp vụ và chính sách fallback.
7. Tiến hóa contract khi upstream thêm, bỏ hoặc đổi field mà không làm vỡ domain.
8. Dùng Spring RestClient, WebClient hoặc JDK HttpClient mà không ràng buộc domain với thư viện HTTP.
9. Xây dựng bộ kiểm thử mapping, contract, HTTP integration và các tình huống bất thường.

## 2. Bốn mô hình dễ bị nhầm lẫn

| Loại | Đại diện cho điều gì? | Ai sở hữu? | Thường có phụ thuộc |
| --- | --- | --- | --- |
| **Integration DTO** | JSON/XML/protobuf theo API đối tác | Adapter tích hợp | Jackson, annotation tên field, version external |
| **Domain model** | Khái niệm và bất biến của ứng dụng | Tầng domain | Kiểu giá trị, quy tắc, hành vi nghiệp vụ |
| **Persistence entity** | Cấu trúc lưu và truy vấn dữ liệu | Adapter persistence | JPA/Hibernate, database schema |
| **Inbound/API response DTO** | Hợp đồng HTTP ứng dụng cung cấp cho caller | Adapter inbound | JSON field, API version, serialization |

Ví dụ một hệ thống quản lý tồn kho gọi Partner Inventory API:

~~~text
               HTTP client outbound
                       |
                       v
            PartnerInventoryDto
           field: available_units
                       |
                DTO mapper/validator
                       |
                       v
                InventorySnapshot
           type: Sku, Money, StockStatus
                       |
             +---------+---------+
             |                   |
             v                   v
       Application service   Persistence mapper
             |                   |
             v                   v
       StockSummaryResponse  InventoryEntity
             |                   |
             v                   v
         HTTP caller           Database
~~~

Hướng phụ thuộc nên rõ ràng: **adapter biết domain**, còn **domain không cần biết Jackson, Spring WebClient hay JPA**. Một thay đổi của JSON đối tác được hấp thụ trong DTO và mapper; một thay đổi bảng dữ liệu được hấp thụ trong persistence adapter.

### Cùng một tên field không có nghĩa là cùng một mô hình

- DTO có thể lưu giá dạng số nguyên ở đơn vị nhỏ nhất, ví dụ 129900 đồng.
- Domain có thể dùng kiểu Money bao gồm amount và currency.
- Entity có thể lưu amount và currency ở hai cột phù hợp database.
- API trả caller có thể dùng chuỗi decimal kèm nhãn tiền tệ và cảnh báo dữ liệu cũ.

Việc lặp lại một số thông tin giữa các model là có chủ ý để bảo vệ **ranh giới thay đổi**, không phải mặc định là thiết kế thừa.

## 3. Rủi ro khi dùng chung DTO, entity và domain

### 3.1. API đối tác đổi field khiến business logic vỡ

Phiên bản cũ:

~~~json
{
  "sku": "SKU-817",
  "quantity": 12
}
~~~

Phiên bản mới:

~~~json
{
  "item_code": "SKU-817",
  "available_units": 12
}
~~~

Nếu domain hoặc JPA entity gắn trực tiếp tên JSON field, thay đổi này có thể yêu cầu sửa nhiều lớp. Với integration DTO riêng, chỉ DTO và mapper thay đổi; domain vẫn hiểu “SKU có 12 đơn vị khả dụng”.

### 3.2. Entity có metadata nội bộ không nên đưa ra ngoài

Entity có thể chứa:

- ID database, version lock, created/updated timestamps.
- Cờ kiểm duyệt, thông tin audit, liên kết lazy-loaded.
- Giá nội bộ, thông tin đối tác, trạng thái reconciliation.
- Các cột chỉ phục vụ kỹ thuật persistence.

Serialize thẳng entity có thể làm lộ field ngoài ý muốn hoặc gây truy vấn bổ sung do lazy loading. Ngay cả khi hiện tại annotation che được một số field, một đợt refactor entity vẫn có thể thay đổi contract HTTP không chủ ý.

### 3.3. External DTO có ngữ nghĩa khác domain

Đối tác có thể trả trạng thái “B” (backorder) nhưng domain gọi là “AVAILABLE_LATER”. Đối tác gửi giá ở đơn vị nhỏ nhất còn domain tính theo Currency; hoặc upstream cho phép null ở trường domain bắt buộc. Truyền nguyên DTO vào business layer khiến quy tắc chuyển đổi bị lặp lại khắp hệ thống.

### 3.4. ORM lifecycle làm rò rỉ vào HTTP client

JPA entity có state managed/detached, lazy association, proxy và dirty checking. Nếu HTTP client điền trực tiếp vào entity, một thao tác tưởng chỉ là “đọc response” có thể gây side effect persistence hoặc làm sai trạng thái transactional. DTO ở biên không nên là entity đang được Hibernate quản lý.

## 4. Nguyên tắc thiết kế ranh giới dữ liệu

Một thiết kế thực dụng áp dụng các nguyên tắc:

1. **Một owner cho mỗi contract:** đối tác sở hữu external API, ứng dụng sở hữu domain, database và public API của mình.
2. **Deserialize ở adapter:** HTTP response trở thành DTO tại lớp giao tiếp với upstream.
3. **Validate trước khi đưa vào domain:** không giả định dữ liệu từ upstream đúng chỉ vì HTTP 200.
4. **Map có chủ đích:** đổi tên, đơn vị, kiểu thời gian, enum, identifier và semantics tại một nơi.
5. **Không để annotation infrastructure vào domain:** tránh phụ thuộc Jackson/JPA/Spring nếu không có lý do kiến trúc rõ ràng.
6. **Phân biệt schema-valid và business-valid:** JSON parse được vẫn có thể sai logic.
7. **Không mất thông tin có ý nghĩa:** trạng thái unknown hoặc null cần chính sách rõ ràng, không tự biến thành zero.
8. **Đường đi lỗi cũng là contract:** timeout, 404, 429, 5xx, decode error và contract error phải có ngữ nghĩa khác nhau.
9. **Kiểm thử mapper tách khỏi network:** mapping là logic có thể test hoàn toàn offline.
10. **Tối ưu sau khi đo:** mapping có chi phí nhưng hiếm khi là nút thắt chính so với network, JSON parsing và database.

## 5. Ví dụ xuyên suốt: hợp đồng của Partner Inventory API

Giả sử ứng dụng gọi:

~~~http
GET /v1/inventory/SKU-817 HTTP/1.1
Host: inventory.partner.example
Accept: application/json
~~~

Đối tác trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "inventory-sku817-v14"
~~~

~~~json
{
  "item_code": "SKU-817",
  "inventory_state": "IN_STOCK",
  "available_units": 12,
  "unit_price_minor": 129900,
  "currency_code": "VND",
  "observed_at": "2026-12-11T08:00:00Z"
}
~~~

Trong hợp đồng minh họa:

- item_code là SKU bên phía partner.
- inventory_state có ba giá trị đã biết: IN_STOCK, OUT_OF_STOCK, BACKORDER.
- available_units là số nguyên không âm, không phải quantity đặt hàng đã cam kết.
- unit_price_minor là số nguyên ở đơn vị tiền nhỏ nhất theo ISO 4217; với VND, phần thập phân mặc định bằng 0.
- currency_code là mã tiền tệ ba chữ cái.
- observed_at là thời điểm dữ liệu inventory được hệ thống nguồn ghi nhận, ở UTC theo định dạng RFC 3339 tương thích Instant.

Đây là **contract được giả định cho bài học**, không phải API thật của một nhà cung cấp đã được xác minh. Trong dự án thực tế, phải dùng OpenAPI/JSON Schema/tài liệu đối tác và làm rõ từng field trước khi map.

### DTO chỉ mô tả dữ liệu đi qua đường truyền

Với Java 17+, Spring Framework 6 và Jackson hỗ trợ records:

~~~java
package example.integration.partner;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PartnerInventoryDto(
        @JsonProperty("item_code") String itemCode,
        @JsonProperty("inventory_state") String inventoryState,
        @JsonProperty("available_units") Integer availableUnits,
        @JsonProperty("unit_price_minor") Long unitPriceMinor,
        @JsonProperty("currency_code") String currencyCode,
        @JsonProperty("observed_at") String observedAt
) {}
~~~

**Vì sao dùng Integer/Long wrapper thay vì int/long?** Khi field JSON vắng mặt hoặc null, wrapper cho phép nhận diện thiếu dữ liệu trước khi map. Nếu dùng primitive, thiếu field có thể thành giá trị mặc định 0 trong một số cấu hình, che lỗi contract.

**Vì sao inventoryState là String?** Enum external có thể xuất hiện giá trị mới mà client chưa biết. Nhận chuỗi rồi map có kiểm tra giúp chủ động quyết định unknown value, thay vì vô tình đồng nhất một giá trị mới với trạng thái domain hợp lệ.

**Vì sao ignoreUnknown = true?** Bỏ qua *field mới không liên quan* hỗ trợ additive evolution. Nhưng các field domain bắt buộc vẫn phải được kiểm tra rõ ràng; không nên coi ignoreUnknown là giấy phép chấp nhận dữ liệu sai.

### Request DTO cũng cần ranh giới riêng

Nếu upstream nhận JSON request, tạo DTO outbound riêng theo contract của đối tác. Không serialize nguyên command/domain object vì nó có thể chứa field mà partner không cần, hoặc làm lộ dữ liệu nội bộ. Ví dụ:

~~~java
package example.integration.partner;

import com.fasterxml.jackson.annotation.JsonProperty;

public record PartnerReservationRequest(
        @JsonProperty("item_code") String itemCode,
        @JsonProperty("requested_units") int requestedUnits,
        @JsonProperty("client_reference") String clientReference
) {}
~~~

Mapper từ command nghiệp vụ sang request DTO phải kiểm soát giá trị, format, idempotency/reference và chỉ xuất những field được phép. Request DTO và response DTO không nhất thiết đối xứng.

## 6. Domain model biểu đạt nghiệp vụ, không biểu đạt JSON

Tầng domain nên dùng kiểu dữ liệu làm rõ ý nghĩa, hạn chế “chuỗi bất kỳ” chạy khắp hệ thống:

~~~java
package example.domain.inventory;

public record Sku(String value) {
    public Sku {
        if (value == null || !value.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
    }
}
~~~

~~~java
package example.domain.inventory;

public enum StockStatus {
    AVAILABLE,
    OUT_OF_STOCK,
    BACKORDER
}
~~~

~~~java
package example.domain.inventory;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount không được âm");
        }
    }
}
~~~

~~~java
package example.domain.inventory;

import java.time.Instant;
import java.util.Objects;

public record InventorySnapshot(
        Sku sku,
        StockStatus status,
        int availableUnits,
        Money unitPrice,
        Instant observedAt) {

    public InventorySnapshot {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(unitPrice, "unitPrice");
        Objects.requireNonNull(observedAt, "observedAt");
        if (availableUnits < 0) {
            throw new IllegalArgumentException("availableUnits không được âm");
        }
        if (status == StockStatus.OUT_OF_STOCK && availableUnits != 0) {
            throw new IllegalArgumentException(
                    "OUT_OF_STOCK phải có availableUnits = 0");
        }
        if (status == StockStatus.AVAILABLE && availableUnits == 0) {
            throw new IllegalArgumentException(
                    "AVAILABLE phải có availableUnits > 0");
        }
    }
}
~~~

Các lớp trên không dùng annotation Jackson, JPA hoặc Spring. Điều đó giúp domain ổn định khi partner đổi JSON, khi hệ thống đổi database hoặc khi chuyển từ RestClient sang WebClient.

**Chú ý:** những bất biến minh họa của InventorySnapshot là chính sách *được giả định* cho use case này. Có hệ thống cho phép hàng BACKORDER với số lượng khả dụng > 0 hoặc AVAILABLE tạm thời bằng 0 do giữ chỗ; business owner phải xác nhận semantics trước khi áp dụng validation.

## 7. Mapper biến dữ liệu ngoài thành kiểu nghiệp vụ

Mapper là nơi chuyển nghĩa từ contract bên ngoài sang domain. Một mapper tốt nên:

- Kiểm tra body tồn tại và identifier đúng request.
- Kiểm tra field bắt buộc không null/rỗng.
- Phân loại enum external; không gán unknown sang một trạng thái hợp lệ tùy tiện.
- Kiểm tra số lượng, đơn vị tiền, timestamp và các quan hệ giữa field.
- Ném một loại lỗi contract có ý nghĩa, không để NullPointerException rò ra ngẫu nhiên.
- Không gọi HTTP, database, clock hay secret manager nếu mapping có thể là hàm thuần.

~~~java
package example.integration.partner;

public final class PartnerContractException extends RuntimeException {
    public PartnerContractException(String message) {
        super(message);
    }

    public PartnerContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

~~~java
package example.integration.partner;

import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Money;
import example.domain.inventory.Sku;
import example.domain.inventory.StockStatus;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Currency;

public final class PartnerInventoryMapper {

    public InventorySnapshot toDomain(
            PartnerInventoryDto dto, Sku requestedSku) {

        if (dto == null) {
            throw new PartnerContractException("Response body rỗng");
        }
        if (!requestedSku.value().equals(dto.itemCode())) {
            throw new PartnerContractException(
                    "item_code không khớp SKU đã yêu cầu");
        }
        if (dto.availableUnits() == null || dto.availableUnits() < 0) {
            throw new PartnerContractException(
                    "available_units thiếu hoặc âm");
        }
        if (dto.unitPriceMinor() == null || dto.unitPriceMinor() < 0) {
            throw new PartnerContractException(
                    "unit_price_minor thiếu hoặc âm");
        }

        StockStatus status = mapStatus(dto.inventoryState());

        if (dto.currencyCode() == null) {
            throw new PartnerContractException("currency_code thiếu");
        }

        Currency currency;
        try {
            currency = Currency.getInstance(dto.currencyCode());
        } catch (IllegalArgumentException error) {
            throw new PartnerContractException(
                    "currency_code không hợp lệ", error);
        }
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new PartnerContractException(
                    "Tiền tệ không có minor unit xác định");
        }
        // Contract đối tác xác nhận unit_price_minor theo ISO 4217.
        Money unitPrice = new Money(
                BigDecimal.valueOf(dto.unitPriceMinor(), scale),
                currency);

        Instant observedAt;
        try {
            observedAt = Instant.parse(dto.observedAt());
        } catch (DateTimeParseException | NullPointerException error) {
            throw new PartnerContractException(
                    "observed_at thiếu hoặc sai định dạng", error);
        }

        try {
            return new InventorySnapshot(
                    requestedSku,
                    status,
                    dto.availableUnits(),
                    unitPrice,
                    observedAt);
        } catch (IllegalArgumentException error) {
            throw new PartnerContractException(
                    "Response vi phạm bất biến inventory", error);
        }
    }

    private StockStatus mapStatus(String raw) {
        if (raw == null) {
            throw new PartnerContractException(
                    "inventory_state thiếu");
        }
        return switch (raw) {
            case "IN_STOCK" -> StockStatus.AVAILABLE;
            case "OUT_OF_STOCK" -> StockStatus.OUT_OF_STOCK;
            case "BACKORDER" -> StockStatus.BACKORDER;
            default -> throw new PartnerContractException(
                    "inventory_state chưa được hỗ trợ");
        };
    }
}
~~~

### Những chi tiết chủ ý trong mapper

- **Requested identifier:** không tin body item_code nếu khác SKU trong request, tránh ghép nhầm dữ liệu do upstream/cache.
- **Enum mapping:** trạng thái mới được nhận diện là contract change thay vì bị convert thành AVAILABLE.
- **Money:** chuyển long minor units sang BigDecimal theo scale của Currency; không dùng float/double cho tiền.
- **Timestamp:** dùng Instant cho một thời điểm tuyệt đối, không dùng LocalDateTime mơ hồ múi giờ.
- **Bất biến:** domain record kiểm soát quan hệ giữa trạng thái và số lượng, mapper chuyển lỗi thành contract violation.
- **Error body:** không đưa toàn bộ DTO hoặc trường nhạy cảm vào exception/log.

Nếu contract của partner quy định số chữ số thập phân khác ISO 4217 hoặc dùng một đơn vị điểm thưởng riêng, phải map theo **chính contract đó**, không đoán qua currency code. Currency được parse thành công cũng chưa chứng minh giá đó được phép trong use case; ví dụ policy chỉ nhận VND có thể cần kiểm tra riêng.

## 8. Validation gồm nhiều lớp, không phải một annotation

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Transport** | Có nhận response hoàn chỉnh, đúng HTTP status/media type/size không? | HTTP 200 nhưng Content-Type không phải JSON |
| **Deserialization** | JSON có thể chuyển thành integration DTO không? | Trường số lượng là object thay vì number |
| **Contract validation** | Field bắt buộc, kiểu, enum, timestamp, id có đúng hợp đồng không? | available_units = -5 |
| **Domain validation** | Dữ liệu có tuân thủ bất biến nghiệp vụ không? | AVAILABLE nhưng availableUnits = 0 |
| **Use-case policy** | Dữ liệu có được dùng cho hành động cụ thể không? | Giá/tồn kho quá cũ để đặt hàng |

Bean Validation hữu ích với các kiểm tra cục bộ, nhưng không thay thế kiểm tra cross-field và semantics. Chẳng hạn annotation @NotNull không chứng minh observed_at đúng múi giờ, item_code đúng request hoặc unit_price_minor dùng đúng minor units.

### Không đồng nhất “parse thành công” với “an toàn dùng”

Một response:

~~~json
{
  "item_code": "SKU-817",
  "inventory_state": "IN_STOCK",
  "available_units": 0,
  "unit_price_minor": 129900,
  "currency_code": "VND",
  "observed_at": "2026-12-11T08:00:00Z"
}
~~~

là JSON hợp lệ, có thể deserialize đầy đủ, nhưng vi phạm bất biến minh họa của domain. Tầng mapper cần từ chối thay vì tự sửa thành AVAILABLE với quantity 1 hoặc OUT_OF_STOCK với quantity 0. Nếu business đã quy định quy tắc chuẩn hóa, thực hiện trong chính policy có kiểm thử và telemetry, không tự “làm đẹp” dữ liệu.

## 9. Anti-corruption layer và port/adapter

Trong kiến trúc hexagonal/clean architecture, HTTP integration adapter triển khai một **port** do application/domain sử dụng. Port nói ngôn ngữ nội bộ, không nhắc DTO hay RestClient.

~~~text
Application use case
        |
        v
  InventoryGateway (port)
        |
        v
PartnerInventoryHttpAdapter
        |
        +--> RestClient HTTP status/timeout
        |
        +--> Jackson -> PartnerInventoryDto
        |
        +--> PartnerInventoryMapper
                     |
                     v
              InventorySnapshot
~~~

~~~java
package example.application.port;

import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;

public interface InventoryGateway {
    InventorySnapshot fetch(Sku sku);
}
~~~

Application service chỉ phụ thuộc port:

~~~java
package example.application;

import example.application.port.InventoryGateway;
import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;

public final class GetInventoryUseCase {
    private final InventoryGateway inventoryGateway;

    public GetInventoryUseCase(InventoryGateway inventoryGateway) {
        this.inventoryGateway = inventoryGateway;
    }

    public InventorySnapshot execute(String rawSku) {
        return inventoryGateway.fetch(new Sku(rawSku));
    }
}
~~~

Nhờ đó có thể thay Partner API bằng mock trong test, một nhà cung cấp khác trong migration, hoặc một adapter đọc replica/cache mà không sửa quy tắc domain. Đây là cách sử dụng anti-corruption layer: **hấp thụ khác biệt semantics ngay tại ranh giới**.

## 10. Spring RestClient: giải mã DTO rồi mới map

Với Java 17+, Spring Framework 6.1+ và cấu hình RestClient thích hợp:

~~~java
package example.integration.partner;

import example.application.port.InventoryGateway;
import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PartnerInventoryHttpAdapter
        implements InventoryGateway {

    private final RestClient client;
    private final PartnerInventoryMapper mapper;

    public PartnerInventoryHttpAdapter(
            RestClient client,
            PartnerInventoryMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    @Override
    public InventorySnapshot fetch(Sku sku) {
        try {
            PartnerInventoryDto dto = client.get()
                    .uri("/v1/inventory/{sku}", sku.value())
                    .retrieve()
                    .body(PartnerInventoryDto.class);

            return mapper.toDomain(dto, sku);
        } catch (RestClientResponseException error) {
            // Giữ HTTP status dưới dạng lỗi integration riêng.
            throw new PartnerHttpException(
                    error.getStatusCode().value(), error);
        } catch (ResourceAccessException error) {
            // Lỗi I/O/transport: connect, read, timeout...
            throw new PartnerTransportException(error);
        }
    }
}
~~~

~~~java
package example.integration.partner;

public final class PartnerHttpException extends RuntimeException {
    private final int statusCode;

    public PartnerHttpException(int statusCode, Throwable cause) {
        super("Partner API HTTP " + statusCode, cause);
        this.statusCode = statusCode;
    }

    public int statusCode() {
        return statusCode;
    }
}

public final class PartnerTransportException extends RuntimeException {
    public PartnerTransportException(Throwable cause) {
        super("Không gọi được Partner API", cause);
    }
}
~~~

**Lưu ý về code trình bày:** Hai public class ở ví dụ cuối phải đặt trong hai file Java riêng nếu copy vào dự án thực. Đây là các đoạn minh họa theo từng kiểu; package/import phải khớp cấu trúc dự án.

RestClient Bean có thể được cấu hình:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerInventoryConfiguration {

    @Bean
    RestClient partnerInventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .build();
    }
}
~~~

Trong production, builder còn cần xác thực, connect/read timeout, TLS trust/proxy, connection pool, tracing và retry/circuit breaker nếu được phê duyệt. Đặt các thứ đó ở HTTP transport/adapters, không ép domain hiểu socket hoặc HTTP header.

**Điểm quan trọng:** RestClient mặc định xử lý nhiều response 4xx/5xx dưới dạng exception khi dùng retrieve(); đối chiếu behavior với phiên bản Spring đang chạy và cấu hình status handler tùy chỉnh. Nếu body 200 rỗng, mapper từ chối; không tự hiểu null là “hết hàng”.

## 11. Spring WebClient: giữ biên reactive sạch

WebClient trả Mono/Flux. Adapter có thể deserialize DTO rồi map ngay trong reactive pipeline:

~~~java
package example.integration.partner;

import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

public final class ReactivePartnerInventoryAdapter {
    private final WebClient client;
    private final PartnerInventoryMapper mapper;

    public ReactivePartnerInventoryAdapter(
            WebClient client, PartnerInventoryMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    public Mono<InventorySnapshot> fetch(Sku sku) {
        return client.get()
                .uri("/v1/inventory/{sku}", sku.value())
                .retrieve()
                .bodyToMono(PartnerInventoryDto.class)
                .switchIfEmpty(Mono.error(
                        new PartnerContractException("Response body rỗng")))
                .map(dto -> mapper.toDomain(dto, sku))
                .onErrorMap(
                        WebClientResponseException.class,
                        error -> new PartnerHttpException(
                                error.getStatusCode().value(), error));
    }
}
~~~

- Việc map ở đây là CPU-bound, nhanh và không blocking; không gọi database hoặc network từ mapper.
- Không dùng block() trên event loop để biến reactive call thành đồng bộ.
- Khi dùng timeout()/retryWhen()/circuit breaker, phân loại lỗi **transport**, **HTTP**, **contract** và **cancellation** riêng; không retry lỗi schema vô hạn.
- Với response lớn hoặc streaming, tránh gom toàn bộ vào List/byte[] mà không giới hạn; xử lý từng phần theo ngữ nghĩa contract và backpressure.

Port reactive có thể khai báo Mono<InventorySnapshot> nếu ứng dụng chọn kiến trúc reactive. Không cố trả Mono từ domain model thuần; đây là loại kết quả của application/adapter contract, không nhất thiết thuộc domain.

## 12. JDK HttpClient: lựa chọn thư viện không đổi hợp đồng domain

Nếu ứng dụng không dùng Spring RestClient/WebClient, JDK HttpClient có thể nhận response và đưa JSON qua Jackson vào **cùng DTO**. Mapper và domain không cần sửa.

~~~java
package example.integration.partner;

import com.fasterxml.jackson.databind.ObjectMapper;
import example.domain.inventory.InventorySnapshot;
import example.domain.inventory.Sku;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class PartnerJdkInventoryAdapter {
    private final HttpClient client;
    private final ObjectMapper json;
    private final PartnerInventoryMapper mapper;

    public PartnerJdkInventoryAdapter(
            HttpClient client,
            ObjectMapper json,
            PartnerInventoryMapper mapper) {
        this.client = client;
        this.json = json;
        this.mapper = mapper;
    }

    public InventorySnapshot fetch(Sku sku)
            throws IOException, InterruptedException {

        // Sku đã được validate chỉ gồm ký tự path-safe.
        URI uri = URI.create(
                "https://inventory.partner.example/v1/inventory/"
                        + sku.value());
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (response.statusCode() != 200) {
            throw new PartnerHttpException(
                    response.statusCode(),
                    new IOException("Partner trả HTTP non-200"));
        }

        PartnerInventoryDto dto = json.readValue(
                response.body(), PartnerInventoryDto.class);
        return mapper.toDomain(dto, sku);
    }
}
~~~

Ví dụ trên chỉ phù hợp với JSON nhỏ, có kích thước được kiểm soát. BodyHandlers.ofString() gom body trong bộ nhớ; nếu response rất lớn hoặc endpoint không đáng tin, dùng body streaming với giới hạn byte và parser phù hợp. Đừng quên cấu hình SSL/TLS, proxy, connect/request timeout và connection reuse cho HttpClient dùng chung.

Đặc biệt, **IOException khi JSON không giải mã được** không nên bị phân loại nhầm thành “network timeout”: khi vận hành thật, adapter nên bọc deserialization error thành PartnerContractException hoặc lỗi decode riêng. IOException từ client.send lại thuộc transport. Hai lỗi có cách retry, alert và xử lý khác nhau.

## 13. Persistence entity có vòng đời và mối quan tâm riêng

Một JPA entity chỉ nên diễn đạt cấu trúc lưu trữ mà ứng dụng kiểm soát, ví dụ:

~~~java
package example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "inventory_snapshot")
public class InventorySnapshotEntity {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private String stockStatus;

    @Column(nullable = false)
    private int availableUnits;

    @Column(nullable = false)
    private Instant observedAt;

    protected InventorySnapshotEntity() {
        // Constructor cho JPA.
    }

    // Các phương thức quản lý state được giới hạn trong persistence adapter.
}
~~~

Entity minh họa này có id database, tên cột và constructor JPA; domain InventorySnapshot thì không. Một persistence mapper riêng chuyển từ entity sang domain và ngược lại. Không nên biến PartnerInventoryDto thành @Entity chỉ để “đỡ phải map”.

### Vì sao không dùng entity làm response DTO?

- **Over-posting/mass assignment:** nếu deserialize request JSON vào entity, client có thể gửi cả các field chỉ hệ thống được phép thay đổi.
- **Thông tin nhạy cảm:** serializer có thể vô tình trả ID nội bộ, secret, audit flags.
- **Lazy loading:** serialize entity khi session đóng có thể lỗi; khi session mở có thể gây N+1 queries.
- **Vòng đời ORM:** managed entity bị thay đổi có thể flush ngoài dự định.
- **Schema coupling:** đổi cột database vô tình trở thành breaking change của API.
- **Object graph:** quan hệ hai chiều có thể tạo vòng lặp serialize hoặc payload rất lớn.

### Không phải mọi hệ thống đều cần JPA entity

Nếu ứng dụng không dùng database hoặc chỉ đóng vai trò proxy, có thể không có persistence entity. Điều cần tách vẫn là **external DTO** và **domain/application contract** khi hai bên có semantics khác nhau. Không tạo thêm model chỉ vì một mẫu kiến trúc yêu cầu đủ bốn lớp.

## 14. API trả cho caller cũng cần DTO riêng

Ứng dụng có thể chọn chỉ công khai một phần domain. Ví dụ response cho trang thông tin tồn kho:

~~~java
package example.api;

import example.domain.inventory.InventorySnapshot;

public record StockSummaryResponse(
        String sku,
        String availability,
        int availableUnits,
        String unitPrice,
        String currency,
        String updatedAt) {

    public static StockSummaryResponse from(
            InventorySnapshot snapshot) {
        return new StockSummaryResponse(
                snapshot.sku().value(),
                snapshot.status().name(),
                snapshot.availableUnits(),
                snapshot.unitPrice().amount().toPlainString(),
                snapshot.unitPrice().currency().getCurrencyCode(),
                snapshot.observedAt().toString());
    }
}
~~~

Kết quả inbound có thể là:

~~~json
{
  "sku": "SKU-817",
  "availability": "AVAILABLE",
  "availableUnits": 12,
  "unitPrice": "129900",
  "currency": "VND",
  "updatedAt": "2026-12-11T08:00:00Z"
}
~~~

DTO trả caller không có item_code, inventory_state hay unit_price_minor. Nhờ đó partner đổi tên field hoặc thay URL không buộc caller đổi contract.

**Lưu ý freshness:** updatedAt cho biết khi nguồn ghi nhận dữ liệu, không phải bằng chứng dữ liệu vẫn mới. Nếu ứng dụng dùng stale cache/fallback, response nên thêm trạng thái degraded/source/age theo contract và chính sách nghiệp vụ; không nên biểu diễn snapshot cũ như vừa được xác nhận.

## 15. Lỗi HTTP và lỗi contract cần được phân loại khác nhau

Một HTTP client tin cậy phân biệt các lớp lỗi sau:

| Loại | Ví dụ | Ý nghĩa đối với application |
| --- | --- | --- |
| **Transport error** | Connect timeout, DNS, TLS handshake, connection reset | Không lấy được response hoàn chỉnh; nguyên nhân có thể tạm thời hoặc cấu hình |
| **HTTP 400/422** | Request sai hoặc validation phía partner | Thường cần sửa mapping/request, không retry mù quáng |
| **HTTP 401/403** | Credential/scopes của integration không hợp lệ | Lỗi bảo mật/cấu hình đối tác; không tự trả 401 của end-user |
| **HTTP 404** | Partner không có item | Có thể map thành not found nội bộ nếu contract xác nhận semantics |
| **HTTP 409** | Trạng thái xung đột | Cần hiểu contract và đối soát; không tự retry |
| **HTTP 429** | Rate limit | Có thể cân nhắc Retry-After, jitter, budget; không spam |
| **HTTP 502/503/504** | Upstream/gateway unavailable | Có thể retry an toàn hoặc fallback theo policy |
| **Decode error** | JSON sai cấu trúc, không decode được | Contract/response invalid, cần giám sát |
| **Contract violation** | Quantity âm, unknown enum, item_code khác request | Không đưa vào domain; không biến thành “hết hàng” |
| **Domain policy failure** | Dữ liệu quá cũ cho thao tác đặt hàng | Từ chối hành động theo quy tắc nghiệp vụ |

Không nên:

~~~java
try {
    // Gọi đối tác và map response.
} catch (Exception ignored) {
    return new InventorySnapshot(
            sku, StockStatus.OUT_OF_STOCK, 0,
            new Money(BigDecimal.ZERO, Currency.getInstance("VND")),
            Instant.now());
}
~~~

Đây là anti-pattern. Nó biến một lỗi mạng/credential/schema thành dữ liệu nghiệp vụ trông có vẻ thật: “hết hàng, giá 0, vừa cập nhật”. Caller có thể quyết định sai hoặc dashboard không phát hiện upstream hỏng.

### Tách lỗi cho circuit breaker và fallback

Circuit breaker thường nên quan sát lỗi của **upstream call** trước khi ứng dụng quyết định fallback. Không cấu hình mọi PartnerContractException thành lỗi mạng transient. Nếu một response 200 nhưng dữ liệu sai, cần quyết định breaker có ghi nhận lỗi đó theo policy không; tránh retry vô hạn cùng một payload vi phạm contract.

Fallback cache chỉ dùng khi policy cho phép, đúng phạm vi tenant/user và có maximum staleness. **Không dùng dữ liệu cũ để vượt qua kiểm tra quyền hoặc xác nhận giao dịch không thể đảo ngược.**

## 16. Thiếu field, null, empty và unknown không giống nhau

Trong JSON:

~~~json
{}
~~~

khác về mặt ý nghĩa so với:

~~~json
{"available_units": null}
~~~

và:

~~~json
{"available_units": 0}
~~~

Một contract GET có thể quy định field bắt buộc và không nullable; khi đó cả missing và null đều là lỗi, còn 0 là giá trị hợp lệ nếu tương thích business state.

| Trạng thái dữ liệu | Ví dụ | Hành vi tham khảo |
| --- | --- | --- |
| Missing | Không có available_units | Contract violation nếu required |
| Explicit null | available_units: null | Contract violation nếu non-nullable |
| Zero | available_units: 0 | Giá trị có nghĩa, vẫn kiểm tra inventory_state |
| Empty string | currency_code: "" | Không hợp lệ theo contract |
| Empty array | items: [] | Có thể là danh sách rỗng hợp lệ |
| Unknown enum | inventory_state: "ON_HOLD" | Không âm thầm chọn AVAILABLE |
| Unknown extra field | partner thêm warehouse_region | Có thể bỏ qua nếu additive và không ảnh hưởng semantics |

### Với PATCH và cập nhật một phần, cần giữ dấu vết field presence

Một PATCH request có thể hiểu:

- **Field vắng mặt:** giữ nguyên giá trị.
- **Field có null:** xóa giá trị (nếu được phép).
- **Field có giá trị:** đặt giá trị mới.

DTO chỉ dùng String/Integer nullable thông thường **không luôn phân biệt được missing với explicit null** sau deserialize. Nếu contract cần ba trạng thái, dùng JsonNode, wrapper lưu presence hoặc cơ chế hỗ trợ JSON Merge Patch/JSON Patch theo RFC phù hợp. Không suy luận null là “giữ nguyên” nếu hợp đồng quy định null là “xóa”.

## 17. Thay đổi hợp đồng và backward compatibility

API đối tác thay đổi theo thời gian. Không phải thay đổi nào cũng như nhau:

| Thay đổi upstream | Thường ảnh hưởng | Ứng xử |
| --- | --- | --- |
| Thêm field optional | DTO parser | Có thể bỏ qua nếu không thay semantics |
| Thêm giá trị enum | Mapper/domain | Cần policy unknown và test |
| Đổi tên field | DTO, mapper | Cần alias/version adapter hoặc migration |
| Đổi number thành string | Deserializer, mapper | Không ép kiểu ngầm nếu semantics khác |
| Đổi đơn vị tiền từ minor sang major | Domain pricing | Breaking semantic change, cần version |
| Đổi timezone/timestamp format | Time mapping | Có thể làm sai thứ tự và độ tươi |
| Bỏ field required | Validation | Contract violation hoặc thay contract v2 |
| Thay nghĩa HTTP 404 | Error mapping | Có thể thay business behavior |
| Đổi pagination cursor | Collection adapter | Cần mapping và test traversal |
| Thêm nested object optional | DTO schema | Có thể additive nếu client không sử dụng |

### Tolerant reader có giới hạn

Chấp nhận unknown fields giúp tương thích khi API thêm thuộc tính. Nhưng **không** nên chấp nhận unknown status code, currency unit hoặc một kiểu dữ liệu mới rồi biến thành default nghiệp vụ sai.

Ví dụ partner giới thiệu inventory_state = ON_HOLD. Nếu app không biết ON_HOLD nghĩa là có thể bán hay không, cần:

1. Ghi nhận contract change với low-cardinality metric.
2. Từ chối map thành AVAILABLE/OUT_OF_STOCK nếu không có quy tắc an toàn.
3. Làm rõ semantics với partner và business owner.
4. Bổ sung mapping/test và triển khai phiên bản mới.

Nếu nghiệp vụ thật sự có trạng thái UNKNOWN và contract cho phép hiển thị “chưa xác nhận”, mapper có thể map unknown sang UNKNOWN, nhưng không dùng UNKNOWN để xác nhận đặt hàng.

### Versioned integration DTO

Khi partner cung cấp hai schema khác nhau trong giai đoạn chuyển đổi:

~~~text
Partner API v1 JSON -> PartnerInventoryV1Dto -> V1Mapper --+
                                                           |
                                                           v
                                                    InventorySnapshot
                                                           ^
                                                           |
Partner API v2 JSON -> PartnerInventoryV2Dto -> V2Mapper --+
~~~

Domain không nhất thiết phải có phiên bản v1/v2 vì đó là phiên bản *contract đối tác*, không phải phiên bản nghiệp vụ. Giữ các DTO và mapper của từng phiên bản cho tới khi traffic v1 được rút hết và quan sát xác nhận không còn sử dụng.

## 18. Kiểu tiền, thời gian, identifier và trạng thái

Đây là những trường đặc biệt dễ xảy ra lỗi khi map:

### Tiền tệ

- Không dùng float/double cho số tiền cần chính xác.
- Phân biệt giá theo **major units** với giá theo **minor units**.
- Kiểm tra currency code và scale; không tự mặc định USD/VND khi thiếu field.
- Nếu partner dùng decimal string, dùng BigDecimal từ chuỗi, tránh double trung gian.
- Kiểm tra overflow khi nhân/đổi đơn vị và rounding mode khi phải làm tròn.

### Thời gian

- Một thời điểm tuyệt đối nên được chuẩn hóa về Instant.
- OffsetDateTime/ZonedDateTime phù hợp khi cần giữ offset/zone theo contract.
- LocalDateTime không tự chứa timezone; không đoán UTC nếu contract không nói.
- observed_at của upstream không phải thời điểm HTTP client nhận response.
- Dữ liệu từ cache cần metadata nguồn, fetchedAt và age theo yêu cầu.
- Timestamp tương lai hoặc quá cũ phải được xử lý theo freshness policy, không tự coi là “đúng”.

### Identifier

- External partner ID có thể khác internal UUID/database ID.
- Không gán internal primary key bằng external ID nếu chưa có chính sách namespace.
- Có thể cần bảng mapping hoặc composite key theo partner/tenant.
- Nếu response trả ID khác request, không bỏ qua vì đó có thể là lỗi cache/route.
- Validate và encode path/query param bằng URI builder, tránh ghép input chưa kiểm soát.

### Boolean, enum và unit

- Một số API trả yes/no hoặc 0/1; không tự cast thành boolean nếu contract không quy định.
- Giá trị status không khớp enum nội bộ cần mapping có kiểm thử.
- Kilogram, gram, meter, centimeter, milliseconds, seconds... phải chuyển đổi tường minh.
- Tránh dùng cùng tên quantity cho “stock physical”, “available-to-sell” và “reserved”; đây là ba đại lượng nghiệp vụ khác nhau.

## 19. Dữ liệu lớn, pagination và streaming

Không phải endpoint nào cũng trả một object nhỏ. Với danh sách lớn, DTO và mapper cần tôn trọng giới hạn bộ nhớ và HTTP lifecycle.

Một response phân trang minh họa:

~~~json
{
  "items": [
    {
      "item_code": "SKU-817",
      "inventory_state": "IN_STOCK",
      "available_units": 12,
      "unit_price_minor": 129900,
      "currency_code": "VND",
      "observed_at": "2026-12-11T08:00:00Z"
    }
  ],
  "next_cursor": "page-2-token"
}
~~~

Thiết kế DTO:

~~~java
package example.integration.partner;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record PartnerInventoryPageDto(
        @JsonProperty("items") List<PartnerInventoryDto> items,
        @JsonProperty("next_cursor") String nextCursor
) {}
~~~

Các điều kiện cần kiểm soát:

1. pageSize tối đa được server chấp nhận; không gửi 1 triệu record trong một request.
2. Tổng số trang/record tối đa theo deadline, bộ nhớ và use case.
3. Không lặp cursor vô hạn nếu upstream trả lại cùng một next_cursor.
4. Mỗi item phải được validate/map hoặc policy reject rõ; không âm thầm bỏ record sai.
5. Nếu mỗi trang thay đổi theo thời gian, kiểm tra snapshot/consistency token nếu contract có.
6. Với NDJSON hoặc streaming event, parse/map theo record với backpressure; không collectList vô hạn.
7. Đóng response body và giải phóng DataBuffer khi lỗi, cancel hoặc timeout.

**Tính nguyên tử của batch:** nhận 9 trang hợp lệ rồi trang 10 lỗi không đồng nghĩa batch hoàn chỉnh. Consumer phải biết kết quả là PARTIAL hoặc toàn bộ batch bị từ chối, tùy contract. Không tự lưu “đã hoàn tất đồng bộ” khi chưa có dữ liệu từ tất cả các trang.

## 20. Bảo mật và privacy tại ranh giới DTO

Integration DTO được xây từ dữ liệu *không đáng tin theo mặc định*. Bảo mật phải hiện diện trước, trong và sau mapping:

### Chỉ nhận và chỉ xuất những field cần thiết

- Dùng allowlist mapping từ request command sang external request DTO.
- Không gửi internal ID, tenant data hoặc audit metadata nếu partner không cần.
- Không cho caller quyết định tenant/permission scope qua một field JSON không được xác thực.
- Không bind trực tiếp JSON request thành JPA entity có field nhạy cảm.
- Không log raw request/response chứa PII, access token, địa chỉ hoặc thông tin thanh toán.

### Validate dữ liệu trước khi sử dụng làm URL, header hoặc query

Nếu DTO có URL callback, redirect URL hay link tải file, **không tự động gọi URL đó** khi chưa kiểm tra allowlist host/scheme/IP và chặn SSRF. Nếu upstream trả filename, không dùng trực tiếp làm đường dẫn local; chuẩn hóa tên file, cấm path traversal và kiểm soát thư mục đích.

### Tránh leak stack trace và upstream details

Partner error response có thể chứa chi tiết nội bộ. Lỗi trả caller nên là mã ổn định theo API của chính ứng dụng; log có thể chứa correlation ID/partner name/status nhưng không chép nguyên body nhạy cảm.

### Không đánh đồng partner authorization với end-user authorization

HTTP 403 từ partner có thể do credential/scopes của ứng dụng tích hợp. Nó không có nghĩa người dùng cuối bị cấm. Một tầng lỗi riêng giúp tránh trả sai status/error message và tránh đưa thông tin cấu hình partner ra public API.

## 21. Kiểm thử mapper và contract

Nên có ít nhất bốn lớp test:

| Lớp test | Phạm vi | Mục tiêu |
| --- | --- | --- |
| **Mapper unit test** | DTO -> domain, không network | Kiểm tra mapping và business invariants |
| **JSON codec test** | Fixture JSON -> DTO | Đúng tên field, nullable, number và timestamp |
| **HTTP adapter test** | Mock HTTP server/ExchangeFunction | URI, headers, status, decode, timeout, error classification |
| **Provider contract test** | Test env/schema partner hoặc contract artifact | Phát hiện drift contract trước production |

### Ví dụ unit test mapping

~~~java
package example.integration.partner;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import example.domain.inventory.Sku;
import example.domain.inventory.StockStatus;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PartnerInventoryMapperTest {
    private final PartnerInventoryMapper mapper =
            new PartnerInventoryMapper();

    @Test
    void mapsValidPartnerInventoryToDomain() {
        PartnerInventoryDto dto = new PartnerInventoryDto(
                "SKU-817", "IN_STOCK", 12, 129900L, "VND",
                "2026-12-11T08:00:00Z");

        var snapshot = mapper.toDomain(dto, new Sku("SKU-817"));

        assertEquals(StockStatus.AVAILABLE, snapshot.status());
        assertEquals(12, snapshot.availableUnits());
        assertEquals(
                new BigDecimal("129900"),
                snapshot.unitPrice().amount());
    }

    @Test
    void rejectsUnknownExternalStatus() {
        PartnerInventoryDto dto = new PartnerInventoryDto(
                "SKU-817", "ON_HOLD", 12, 129900L, "VND",
                "2026-12-11T08:00:00Z");

        assertThrows(PartnerContractException.class,
                () -> mapper.toDomain(dto, new Sku("SKU-817")));
    }

    @Test
    void rejectsMismatchedSku() {
        PartnerInventoryDto dto = new PartnerInventoryDto(
                "SKU-999", "IN_STOCK", 12, 129900L, "VND",
                "2026-12-11T08:00:00Z");

        assertThrows(PartnerContractException.class,
                () -> mapper.toDomain(dto, new Sku("SKU-817")));
    }
}
~~~

### Ma trận test cần bao phủ

| Trường hợp | Kỳ vọng |
| --- | --- |
| JSON đúng hợp đồng | DTO decode và mapper tạo InventorySnapshot |
| Có thêm field optional | Không vỡ parser, không thay semantics |
| Thiếu item_code | Contract error |
| item_code không khớp request | Contract error |
| available_units = null hoặc âm | Contract error |
| inventory_state unknown | Contract error hoặc UNKNOWN theo policy rõ ràng |
| IN_STOCK với available_units = 0 | Từ chối theo domain example |
| currency_code không hợp lệ | Contract error |
| unit_price_minor thiếu/âm | Contract error |
| observed_at sai timezone/format | Contract error |
| JSON sai kiểu | Decode error, không thành inventory = 0 |
| HTTP 401/403 | Partner access/config error |
| HTTP 404 | Not found theo semantics đã thống nhất |
| HTTP 429 và Retry-After | Không retry sớm, tôn trọng budget |
| HTTP 502/503/504 | Transient failure theo policy, không biến thành domain success |
| Timeout/cancellation | Ngừng công việc đúng hạn, không trả DTO giả |
| Response lớn vượt size limit | Dừng decode, release tài nguyên |
| V1 và V2 fixtures | Cùng mapping domain khi semantics tương thích |
| Cache stale | Gắn age/degraded và chỉ chấp nhận theo max staleness |

Fixtures nên được version control cùng adapter. Khi partner thay OpenAPI/JSON Schema, chạy contract test và kiểm tra những trường hợp thay đổi ngữ nghĩa như đơn vị tiền, enum, thời gian và status 404.

## 22. Observability: phân biệt lỗi decode, mapping và domain

Theo dõi HTTP client và mapper riêng để không nhầm một hệ thống mạng khỏe với một hợp đồng đang vỡ:

- **partner_http_requests_total** theo dependency, endpoint template, status class.
- **partner_transport_errors_total** theo loại timeout/connect/reset/TLS (cardinality thấp).
- **partner_decode_errors_total** theo contract version và error category.
- **partner_contract_violations_total** theo field/reason code (không chứa giá trị nhạy cảm).
- **partner_unknown_enum_total** khi xuất hiện enum mới từ upstream.
- **partner_latency_seconds** tách transport và total mapping latency nếu cần.
- **partner_fallback_total** theo reason/source, tách khỏi HTTP upstream success.
- **schema_version_used** hoặc phiên bản connector để đối soát contract drift.

Log có thể chứa:

~~~json
{
  "event": "partner_contract_violation",
  "dependency": "inventory-partner",
  "operation": "GET /v1/inventory/{sku}",
  "reason": "UNKNOWN_INVENTORY_STATE",
  "schemaVersion": "v1",
  "correlationId": "req-42"
}
~~~

**Không gắn raw SKU, userId, email, token hoặc external error message làm metric tag.** Nếu cần debug một item cụ thể, dùng correlation ID và log có kiểm soát. Exception nội bộ có thể giữ cause để phục vụ chẩn đoán nhưng không trả nguyên stack trace cho caller.

### Ranh giới SLO

Một response upstream HTTP 200 có JSON sai là **lỗi tích hợp**, không phải thành công end-to-end. Một fallback trả dữ liệu stale cũng có thể là response HTTP 200 của ứng dụng, nhưng không đồng nghĩa upstream đã phục hồi. Cần đo riêng dependency health, contract health và degraded results.

## 23. Chọn công cụ mapping

| Cách tiếp cận | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Mapper viết tay** | Minh bạch, dễ review và test các chuyển đổi ngữ nghĩa | Có boilerplate |
| **MapStruct** | Sinh code mapping lúc biên dịch, phù hợp nhiều field và mapping cấu trúc | Các quy tắc tiền, enum, null, validation vẫn cần viết rõ |
| **ObjectMapper.convertValue** | Thuận tiện cho chuyển đổi cấu trúc đơn giản | Dễ che coupling và semantics sai giữa hai kiểu |
| **Reflection mapper động** | Giảm code trong vài use case | Có thể khó kiểm soát lỗi và hiệu năng |

Không dùng công cụ tự động chỉ để tránh viết 20 dòng mapping mà đánh mất tính rõ ràng của nghiệp vụ. Trong bài toán tiền, trạng thái, version, tenant và identifier, mapper viết tay hoặc các hàm custom của MapStruct thường dễ bảo đảm đúng hơn một phép copy field cùng tên.

### Khi nào có thể dùng một class cho nhiều lớp?

Một ứng dụng nhỏ, read-only, hoàn toàn không có domain rule/persistence và sở hữu cả hai đầu contract có thể dùng DTO tương tự cho nhiều tầng. Đây là trade-off hợp lý nếu contract đơn giản và được kiểm soát toàn bộ.

Nhưng khi có API đối tác độc lập, domain invariant, database schema riêng hoặc public API cần giữ ổn định, tách lớp thường giảm chi phí thay đổi về dài hạn. **Không cần tạo mapping không có ý nghĩa; cần tách đúng những ranh giới thay đổi.**

## 24. Tổ chức package và kiểm soát dependency

Một cách tổ chức tham khảo:

~~~text
example/
  domain/
    inventory/
      Sku.java
      StockStatus.java
      Money.java
      InventorySnapshot.java
  application/
    port/
      InventoryGateway.java
    GetInventoryUseCase.java
  integration/
    partner/
      PartnerInventoryDto.java
      PartnerReservationRequest.java
      PartnerInventoryMapper.java
      PartnerInventoryHttpAdapter.java
      PartnerContractException.java
      PartnerHttpException.java
  persistence/
    InventorySnapshotEntity.java
    InventoryPersistenceMapper.java
  api/
    StockSummaryResponse.java
    InventoryController.java
~~~

Điểm quan trọng không phải tên package, mà là **dependency direction**:

- Domain không import package integration, persistence, Spring WebClient hoặc Jackson.
- Application gọi port hoặc domain service, không truy cập DTO partner trực tiếp.
- Integration adapter import domain/port và dịch lỗi HTTP theo contract riêng.
- Persistence adapter dịch entity sang domain, không serialize entity cho client.
- API adapter map domain/use-case result sang response DTO công khai.

Nếu build dùng nhiều module, có thể enforce dependency qua Gradle/Maven, ArchUnit hoặc rule code review. Với một codebase nhỏ, package convention và test kiến trúc có thể đã đủ.

## 25. Quy trình migration từ entity dùng chung sang DTO riêng

Nếu ứng dụng đang deserialize JSON trực tiếp vào JPA entity:

1. **Khảo sát field và nơi sử dụng:** nhận diện field nào từ upstream, field nào của database và field nào có business semantics.
2. **Đóng băng contract hiện tại bằng fixture:** ghi các JSON thành công, thiếu field, enum lạ và status lỗi đã thấy.
3. **Tạo integration DTO:** phản ánh tên field và nullability của upstream.
4. **Tạo mapper và validation:** kiểm tra đơn vị, timestamp, enum, ID và bất biến trước khi tạo domain.
5. **Giới thiệu domain model/port:** giảm chỗ phụ thuộc trực tiếp vào persistence entity.
6. **Thay một endpoint ở adapter:** không refactor cả hệ thống một lượt.
7. **Giữ response API hiện có:** dùng response DTO để caller không bị breaking change ngoài ý muốn.
8. **Chạy contract tests và so sánh kết quả:** tập trung sai lệch giá, số lượng, timezone và 404/429/5xx.
9. **Quan sát production:** đo contract violation và decode errors, kiểm soát rollout.
10. **Gỡ mapping cũ:** chỉ sau khi không còn caller sử dụng entity như transport DTO.

### Checklist review trước production

- [ ] Integration DTO chỉ ở adapter; không bị trả ra public API như domain object.
- [ ] Domain không phụ thuộc Jackson/JPA/HTTP client library.
- [ ] Mapper kiểm tra required/null/enum/identifier và các bất biến.
- [ ] Money, unit và timestamp được chuyển đổi theo contract, không đoán.
- [ ] HTTP 4xx/5xx, transport, decode, contract và domain errors được phân loại.
- [ ] Retry/circuit breaker không che lỗi schema hay auth configuration.
- [ ] Fallback có policy rõ, không biến dữ liệu cũ thành xác nhận nghiệp vụ mới.
- [ ] Request DTO chỉ có field cho phép, không mass assignment.
- [ ] Không log PII/secrets/raw response nhạy cảm.
- [ ] Có fixture JSON theo từng phiên bản hợp đồng và mapper unit tests.
- [ ] Có contract tests khi upstream thêm enum, đổi kiểu hoặc đổi đơn vị.
- [ ] Với response lớn: có body size, time budget, pagination và cleanup.
- [ ] Không expose JPA lazy relation hoặc internal database fields.
- [ ] Có ownership rõ giữa partner contract, domain và public API.

## 26. Bài tập thực hành

**Tình huống:** Partner Inventory API đổi phiên bản v2. Response mới:

~~~json
{
  "item": {
    "code": "SKU-817"
  },
  "availability": {
    "state": "READY",
    "sellable": 12
  },
  "price": {
    "amount": "129900",
    "currency": "VND"
  },
  "as_of": "2026-12-11T08:00:00Z"
}
~~~

Partner quy định:

- READY tương đương AVAILABLE; SOLD_OUT tương đương OUT_OF_STOCK.
- price.amount là decimal string ở **major units**, không phải minor units.
- as_of là UTC timestamp.
- item.code phải khớp path parameter.

**Yêu cầu:** Thiết kế PartnerInventoryV2Dto và một V2 mapper mới để tạo InventorySnapshot mà không sửa domain; đưa ra test cho amount sai, unknown status, thiếu item.code, timestamp sai và HTTP 503.

**Hướng giải:** Dùng các nested record tương ứng với item/availability/price, parse amount bằng new BigDecimal(String) thay vì BigDecimal.valueOf(minor, scale), kiểm tra unitPrice nonnegative/currency, chuyển READY/SOLD_OUT sang StockStatus theo mapping v2, giữ BACKORDER nếu contract v2 có quy định riêng. Mapper chỉ nhận DTO và requested Sku; HTTP 503 được phân loại tại adapter trước mapper. Có test bảo đảm cùng artifact đúng semantics giữa v1 và v2 cho dữ liệu tương đương.

## 27. Câu hỏi tự kiểm tra

1. Vì sao integration DTO không nên đồng nhất với JPA entity?
2. Domain model khác DTO ở trách nhiệm thay đổi nào?
3. Mapper nên kiểm tra những gì ngoài việc đổi tên field?
4. Vì sao wrapper Integer có thể phù hợp hơn int cho field JSON required?
5. Điều gì nguy hiểm khi map enum external không biết thành AVAILABLE?
6. Khi partner gửi đơn vị tiền minor nhưng domain dùng BigDecimal, cần thông tin nào?
7. Vì sao Instant phù hợp với timestamp UTC hơn LocalDateTime?
8. Response HTTP 200 nhưng quantity âm nên được xử lý như thế nào?
9. Tại sao HTTP 403 của partner không đồng nghĩa với 403 của end-user?
10. Khi partner thêm một field optional, có nên luôn reject không?
11. Khi partner đổi enum/đơn vị tiền, có nên chỉ bật ignoreUnknown không?
12. Vì sao không được deserialize PATCH JSON nullable theo cách làm mất dấu hiệu field absent/null?
13. Tại sao không nên retry lỗi mapper vô hạn?
14. Một batch có 10 trang nhưng trang 10 lỗi có phải kết quả hoàn chỉnh không?
15. Vì sao domain không nên chứa annotation JsonProperty của partner?
16. Khi nào một model dùng chung là trade-off có thể chấp nhận?

**Đáp án gợi ý:** (1) Entity có persistence lifecycle, ID/cột và dữ liệu nội bộ, có thể gây leak/lazy loading/dirty checking. (2) Domain sở hữu ngữ nghĩa và bất biến nội bộ, DTO sở hữu schema external. (3) Null, enum, ID, đơn vị, thời gian, range, cross-field và business invariants. (4) Phân biệt missing/null với zero. (5) Có thể cho phép hành động không an toàn. (6) Currency và quy ước scale/đơn vị của contract. (7) Instant biểu diễn thời điểm tuyệt đối. (8) Contract violation, không đưa vào domain. (9) Có thể do integration credential thiếu scope, không phải end-user. (10) Có thể chấp nhận nếu additive và không đổi semantics. (11) Không; phải cập nhật mapping và test. (12) PATCH cần phân biệt keep, clear, set. (13) Payload sai thường không trở nên đúng sau retry. (14) Không; cần PARTIAL hoặc fail theo contract. (15) Để partner đổi schema không lan vào domain. (16) Khi cả hai đầu contract được ứng dụng kiểm soát, không có domain rule riêng và coupling được chấp nhận.

## Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, WebClient và HTTP message conversion.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response handling, errors, codecs và resource lifecycle.
- [JDK HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTP client và BodyHandlers.
- [Jackson — Databind](https://github.com/FasterXML/jackson-databind): ObjectMapper, deserialization và cách xử lý JSON.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): entity state và persistence model.
- [Jakarta Bean Validation](https://jakarta.ee/specifications/bean-validation/): constraint validation và cross-field validation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status, representation và semantics.
- [RFC 7386 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7386): phân biệt absent, null và cập nhật một phần theo merge patch.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): biểu diễn các thao tác thay đổi JSON.

**Ghi nhớ:** Integration DTO là **ngôn ngữ của hệ thống bên ngoài**, domain là **ngôn ngữ nghiệp vụ của ứng dụng**, entity là **ngôn ngữ lưu trữ**, còn response DTO là **hợp đồng với caller**. Map và validate tại đúng ranh giới để thay đổi schema, công nghệ HTTP hoặc database không làm rò rỉ vào business logic. Một HTTP 200 chỉ có nghĩa transport/application upstream đã trả response; tính đúng đắn của dữ liệu phải được xác minh trước khi dùng.
