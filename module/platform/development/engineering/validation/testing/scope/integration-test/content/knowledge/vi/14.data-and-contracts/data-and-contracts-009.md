# Kiểm tra dữ liệu qua nhiều lần chuyển đổi không bị mất ý nghĩa

> **Chương:** Dữ liệu và hợp đồng  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài sử dụng JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ được đường đi của dữ liệu qua HTTP JSON, DTO, domain model, persistence entity, PostgreSQL, outbox, event và downstream consumer.
2. Phân biệt **giữ nguyên byte**, **giữ nguyên cấu trúc** và **giữ nguyên ý nghĩa nghiệp vụ**; xác định khi nào dữ liệu được phép thay đổi biểu diễn.
3. Xác định các bất biến cần được bảo toàn: định danh, đơn vị tiền tệ, độ chính xác, số lượng, thời điểm, trạng thái, tính tùy chọn và quan hệ giữa các trường.
4. Thiết kế phép thử tích hợp để phát hiện mất số lẻ, làm tròn sai, đổi múi giờ, nhầm `null` với trường bị thiếu, đổi nghĩa enum và mất ký tự Unicode.
5. Xác minh mapping bằng JUnit, Spring TestContext và PostgreSQL Testcontainers; kiểm tra dữ liệu **đã commit** và payload outbox thực tế thay vì chỉ so sánh DTO trong bộ nhớ.
6. Tách kiểm thử mapping thuần, database integration, API–DB integration và messaging contract; đưa ra chiến lược versioning/schema evolution rõ ràng trong CI.

## 2. Một giá trị có thể đổi hình thức nhưng không được đổi nghĩa

Xét một request đặt hai sản phẩm có đơn giá **19,95 USD**, tổng cần thanh toán **39,90 USD**:

~~~json
{
  "requestKey": "it-order-73",
  "sku": "BOOK-73",
  "quantity": 2,
  "unitPrice": "19.95",
  "currency": "USD",
  "customerNote": "Giao sau 17 giờ"
}
~~~

Hệ thống có thể trải qua nhiều lớp:

~~~mermaid
flowchart TD
    HTTP["HTTP JSON: unitPrice = '19.95', quantity = 2"] --> DTO[Request DTO + validation]
    DTO --> DM[Domain: Money + Quantity + RequestKey]
    DM --> ENT[Persistence mapping]
    ENT --> DB["PostgreSQL: NUMERIC(19,2), UUID, TIMESTAMPTZ"]
    DB --> OB[Transactional outbox: JSONB]
    OB --> MSG["Event JSON: totalMinorUnits = 3990, currency = USD"]
    MSG --> CON[Consumer deserialization + domain mapping]
    CON --> PAY[Payment domain: 39.90 USD]
~~~

Ở HTTP, `unitPrice` là chuỗi decimal. Trong domain, nó là một đối tượng `Money`. Ở PostgreSQL, giá trị có thể được lưu bằng `NUMERIC(19,2)`. Trong event, tổng tiền có thể biểu diễn bằng **số đơn vị nhỏ nhất** (minor units), tức **3.990 cent**. Consumer dựng lại đối tượng tiền từ số này.

Các biểu diễn không giống nhau, nhưng **giá trị tiền, loại tiền và vai trò của trường** phải tương đương theo hợp đồng:

~~~text
2 × 19.95 USD
    = 39.90 USD
    = 3990 minor units của USD
~~~

Nếu consumer hiểu `3990` là **3.990 USD** thay vì **3.990 cent**, dữ liệu đã giữ đúng các chữ số nhưng mất ý nghĩa. Đây là lỗi *semantic drift* nghiêm trọng.

## 3. Ba mức bảo toàn dữ liệu

| Mức | Câu hỏi cần kiểm tra | Ví dụ |
|---|---|---|
| **Byte-level** | Byte mã hóa có giống nhau không? | Hash/signature, payload cần tái tạo chính xác |
| **Structural** | Các trường, kiểu và quan hệ cấu trúc có tương ứng không? | JSON field `quantity`, UUID, event schema |
| **Semantic** | Các trường vẫn biểu thị cùng sự thật nghiệp vụ không? | `"39.90"` USD ↔ `3990` cent |

Đa số integration test nghiệp vụ cần kiểm tra **semantic equivalence**, nhưng không được quên những tình huống byte-level có ý nghĩa như chữ ký số hoặc dữ liệu cần giữ nguyên nguyên văn.

### 3.1. Tương đương ngữ nghĩa không phải so sánh chuỗi

~~~text
"39.90" != "39.9"             (chuỗi khác nhau)
BigDecimal("39.90") compareTo
BigDecimal("39.9") == 0       (cùng độ lớn số học)
USD 39.90 != EUR 39.90        (khác đơn vị tiền tệ)
2026-02-23T10:00:00Z
    == 2026-02-23T17:00:00+07:00 (cùng một Instant)
~~~

Trong Java, `BigDecimal.equals()` so sánh cả scale nên `new BigDecimal("39.90").equals(new BigDecimal("39.9"))` trả `false`; `compareTo()` có thể trả `0`. Nhưng **scale cũng có thể mang ý nghĩa** ở các hợp đồng hiển thị hoặc định lượng. Phải quyết định rõ trường nào cần bằng nhau về giá trị, trường nào cần bằng nhau cả định dạng.

### 3.2. Viết oracle theo ý nghĩa trước khi chọn assertion

Ví dụ hợp đồng đặt hàng quy định:

- `quantity` là số sản phẩm, nguyên dương.
- `unitPrice` là tiền/đơn vị, decimal chính xác, không dùng binary floating point.
- `currency` là mã tiền tệ được hỗ trợ.
- `total = unitPrice × quantity`, không tự thay đổi vì serialize/deserialize.
- `requestKey` đại diện cùng một thao tác xuyên API, DB và event.
- `customerNote` được giữ nguyên nội dung sau khi lưu và đọc lại.
- `occurredAt` đại diện cùng **thời điểm tuyệt đối**; offset có thể đổi nếu hợp đồng chỉ yêu cầu Instant.

Những bất biến này tạo nên **oracle** mạnh hơn việc assert hai JSON có những trường cùng tên.

## 4. Lập bản đồ chuyển đổi và nơi dễ mất thông tin

| Ranh giới | Biểu diễn đầu vào | Biểu diễn đầu ra | Nguy cơ |
|---|---|---|---|
| JSON → DTO | `"19.95"`, `"USD"`, `2` | `String/BigDecimal`, currency enum, int | Parser dùng `double`, trường thiếu bị default thành 0 |
| DTO → domain | Price, currency, quantity | `Money`, `Quantity`, aggregate | Mất currency, nhân sai đơn vị, default không rõ |
| Domain → entity | Money + order ID | `NUMERIC`, `UUID`, `TIMESTAMPTZ` | Làm tròn/scale, cắt chuỗi, đổi timezone |
| Entity → database → entity | SQL parameters/result set | Domain tái dựng | Precision, nullable, enum DB, database defaults |
| Domain → outbox | Sự kiện typed | JSON/JSONB hoặc Avro/Protobuf | Tên trường, version, serializer, enum |
| Outbox → broker | Payload + headers | Message có key, timestamp, metadata | Encoding, ordering, duplicate delivery |
| Broker → consumer | Message bytes | Consumer DTO/domain | Mất field, không hiểu version, currency/exponent sai |
| Consumer → downstream DB | Domain từ event | Payment row/projection | Idempotency, mapping sai, unit drift |

Đừng mặc định có thể đảo ngược mọi chuyển đổi. Ví dụ tính tổng từ các line items là phép biến đổi nhiều-một; từ **39,90 USD** không thể suy duy nhất hai sản phẩm giá **19,95 USD**. Muốn consumer kiểm tra chi tiết line item, hợp đồng event phải chứa chi tiết cần thiết hoặc có cách truy vấn nguồn đáng tin.

## 5. Thiết kế hợp đồng tường minh bằng kiểu dữ liệu

### 5.1. Tách Money, Quantity và Identity

Sai lầm phổ biến:

~~~java
record Order(String id, double price, int units, String moneyType) {}
~~~

Kiểu `double` có thể tạo sai số biểu diễn, `moneyType` thiếu quy tắc, `units` không nói đơn vị, `id` không xác định kiểu định danh. Một mô hình rõ nghĩa hơn:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

record OrderId(UUID value) {}
record ProductSku(String value) {}
record Quantity(int pieces) {}
record Money(BigDecimal amount, String currency) {}
~~~

Kiểu domain rõ giúp thấy `Money.amount` được tính bằng **đơn vị tiền chính**, `event.totalMinorUnits` được tính bằng **đơn vị tiền nhỏ nhất**. Tuy nhiên, kiểu dữ liệu không tự validate đầy đủ: constructor/service phải kiểm tra số âm, currency không được hỗ trợ, scale và giới hạn số lượng.

### 5.2. Định nghĩa phép biến đổi sang minor units

Chỉ dùng exponent **theo hợp đồng**. Trong ví dụ, `USD` có hai chữ số thập phân:

~~~java
import java.math.BigDecimal;

public final class MoneyUnits {
    private MoneyUnits() {}

    public static long usdToMinorUnits(BigDecimal dollars) {
        if (dollars == null || dollars.signum() < 0) {
            throw new IllegalArgumentException("Invalid USD amount");
        }
        return dollars.movePointRight(2).longValueExact();
    }

    public static BigDecimal usdFromMinorUnits(long cents) {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative minor units");
        }
        return BigDecimal.valueOf(cents, 2);
    }
}
~~~

`longValueExact()` cố ý **từ chối** số không thể biểu diễn trọn vẹn bằng cent (ví dụ `19.999`) hoặc tràn phạm vi `long`; không âm thầm cắt lẻ. Nếu nghiệp vụ thực sự có làm tròn, cần công bố `RoundingMode` và **thời điểm làm tròn** (đơn giá, mỗi dòng hay tổng hóa đơn), rồi test đúng quy tắc đó.

Không suy ra exponent chung cho mọi currency. Một số đồng tiền thông dụng như JPY có exponent 0, USD có 2; dữ liệu ISO 4217 và policy thanh toán có thể khác giữa các nhà cung cấp. Khi thêm currency, dùng bảng mapping và contract đã được phê duyệt, không tự động `×100` cho mọi mã.

### 5.3. Giữ nguyên thứ tự tính toán

Với giá, chiết khấu và thuế, các biểu thức có vẻ tương đương về đại số có thể cho kết quả khác nếu làm tròn tại nhiều bước:

~~~text
round(unitPrice × quantity × taxRate)
versus
round(unitPrice × taxRate) × quantity
~~~

Hợp đồng phải nói rõ **đơn vị**, **chính sách rounding**, **thứ tự áp dụng thuế/giảm giá** và **đơn vị nhỏ nhất**. Test không nên chỉ dùng giá tròn như `10.00`; cần các ca ở biên nơi quy tắc làm tròn bộc lộ.

## 6. Các trường hợp dễ mất ý nghĩa ngoài tiền tệ

### 6.1. Thời gian: Instant, offset và local time

~~~json
{
  "occurredAt": "2026-02-23T10:00:00Z",
  "displayOffset": "+07:00"
}
~~~

`2026-02-23T10:00:00Z` và `2026-02-23T17:00:00+07:00` đại diện **cùng Instant**, nhưng không cùng chuỗi. Nếu hợp đồng là **thời điểm xảy ra sự kiện**, so sánh `Instant` sau parse là phù hợp; nếu hợp đồng là **giờ hẹn địa phương**, phải giữ timezone/zone ID hoặc thông tin địa phương phù hợp, không chỉ Instant.

| Khái niệm | Ví dụ | Phạm vi ý nghĩa |
|---|---|---|
| `Instant` | `2026-02-23T10:00:00Z` | Một điểm trên trục thời gian UTC |
| `OffsetDateTime` | `2026-02-23T17:00:00+07:00` | Ngày giờ kèm offset; có thể chuyển sang Instant |
| `LocalDateTime` | `2026-02-23T17:00:00` | Giờ địa phương **không có timezone**, không đủ để suy ra Instant duy nhất |
| `LocalDate` | `2026-02-23` | Ngày lịch, không phải timestamp |
| `ZoneId` | `Asia/Ho_Chi_Minh` | Bộ quy tắc timezone để diễn giải giờ địa phương |

PostgreSQL `TIMESTAMPTZ` lưu một thời điểm tuyệt đối (không bảo toàn tên zone ban đầu). Nếu hệ thống cần hiển thị “9:00 sáng tại thành phố X” trong tương lai, lưu thêm zone/giờ địa phương theo hợp đồng. Thử nghiệm nên bao gồm offset khác UTC, độ chính xác microsecond/nanosecond và các trường hợp DST **ở vùng có DST**.

### 6.2. Null, missing, blank và zero

Những giá trị sau **không mặc nhiên đồng nghĩa**:

~~~json
{}
~~~

~~~json
{"discountPercent": null}
~~~

~~~json
{"discountPercent": 0}
~~~

~~~json
{"customerNote": ""}
~~~

Trong một PATCH contract, field **không xuất hiện** có thể nghĩa “giữ nguyên”; `null` có thể nghĩa “xóa”, còn `0` có thể nghĩa “đặt về 0”. Trong một POST contract, missing hoặc null có thể đều bị validation từ chối. Nếu bind vào primitive `int` và mặc định `0`, ứng dụng có thể mất khả năng phân biệt “client không gửi” với “client gửi 0”.

Với test, cần xây những trường hợp **missing / explicit null / empty string / zero / whitespace** độc lập. Không so sánh object đã bind mà bỏ qua sự khác biệt về sự hiện diện trường trong JSON.

### 6.3. Enum, tên trạng thái và versioning

Ví dụ domain có `PENDING_PAYMENT` nhưng event phía consumer phiên bản cũ chỉ nhận `PENDING`. Nếu mapper tự chuyển mọi trạng thái không biết thành `COMPLETED`, một event có thể bị diễn giải như đã thanh toán khi thực tế chưa thanh toán.

Hợp đồng cần liệt kê:

- Danh sách giá trị hợp lệ và ý nghĩa từng giá trị.
- Quy tắc xử lý unknown enum: báo lỗi, đưa vào dead-letter queue hay dùng một trạng thái `UNKNOWN` riêng có kiểm soát.
- Quy tắc thêm giá trị mới mà không phá consumer cũ.
- Mapper tên trạng thái có chủ đích nếu các tầng dùng từ vựng khác nhau.

Thử nghiệm không chỉ xác minh tên enum có thể deserialize; phải assert **hành vi consumer** tương ứng, ví dụ `PENDING_PAYMENT` không được kích hoạt nghiệp vụ “đã thanh toán”.

### 6.4. UUID, khóa tự nhiên và correlation

Một `UUID` có thể được viết chữ hoa/thường khác nhau mà cùng giá trị. Nếu hợp đồng là định danh, so sánh kiểu `UUID`; nếu chữ ký/hệ thống legacy yêu cầu nguyên văn, giữ dạng canonical theo chuẩn đã quy định. Đừng nhầm `eventId` (một lần phát sự kiện) với `orderId` (aggregate) hoặc `requestKey` (idempotency/correlation).

Trong event:

~~~json
{
  "eventId": "9fad8790-d9ae-4e96-b65e-892db4492539",
  "orderId": "94cbcc55-d2aa-4589-bf13-3f3e536d8b6b",
  "requestKey": "it-order-73"
}
~~~

Ba giá trị cùng là chuỗi nhưng **không thay thế cho nhau**. Một consumer khử trùng theo `orderId` có thể vô tình gộp các event khác nhau của cùng order; khử trùng theo `eventId` cùng business invariant thường có ý nghĩa rõ ràng hơn.

### 6.5. Unicode và chuỗi người dùng

~~~text
"Giao sau 17 giờ"
"Giao sau 17 giờ "       (thêm space)
~~~

Các ký tự tiếng Việt cũng có thể có nhiều biểu diễn Unicode (dạng dựng sẵn và dạng tổ hợp). Chính sách xử lý tùy loại trường:

- **Ghi chú tự do:** thường cần giữ đúng nội dung nhập, không tự bỏ dấu/trim hoặc thay ký tự.
- **Mã SKU:** có thể yêu cầu canonical form và so sánh không phân biệt hoa/thường theo hợp đồng riêng.
- **Tên hiển thị:** có thể chuẩn hóa Unicode NFC nếu sản phẩm quy định, nhưng phải công bố và test.
- **Chữ ký/hash:** yêu cầu byte-level canonicalization chính xác.

Đừng mặc định “normalize mọi chuỗi” là giữ nguyên ý nghĩa. Một phép biến đổi bất hợp lý có thể làm thay đổi tên riêng hoặc trường có ý nghĩa pháp lý.

### 6.6. Đơn vị vật lý và tỷ lệ

`weight=1000` không có nghĩa nếu không biết là gram hay kilogram. Các conversion như `1000 g ↔ 1 kg` phải kèm **unit** và quy tắc precision. Tương tự `0.05` là tỷ lệ 5% hay 0,05% tùy contract. Những lỗi này thường vượt qua serialization unit test vì trường vẫn là một con số hợp lệ.

## 7. Chiến lược kiểm thử theo từng ranh giới

| Mức test | Mục tiêu | Công cụ phù hợp | Giới hạn |
|---|---|---|---|
| Mapping unit test | Hàm chuyển đổi Money/DTO/event | JUnit, AssertJ, Jackson | Không chứng minh SQL migration hay broker thật |
| Property-based/boundary test | Các giá trị biên qua mapper | JUnit parameterized/property testing | Không chứng minh server response |
| Repository integration | Numeric precision, UUID, timezone, SQL constraint | PostgreSQL Testcontainers, JDBC/JPA/R2DBC | Không chứng minh API JSON |
| API–DB integration | JSON → domain → PostgreSQL + outbox đã commit | Spring TestContext, MockMvc/WebTestClient, Testcontainers | Chưa chứng minh Kafka delivery |
| Publisher/contract test | Outbox JSON → serializer/broker/schema | Testcontainers broker hoặc schema-contract tools | Chưa chắc downstream đã commit |
| Consumer integration | Message → consumer domain → downstream DB | Broker thật, consumer, database probe | Không tự chứng minh toàn bộ E2E |

Mỗi lớp nên có oracle cụ thể. Một test chỉ kiểm tra `ObjectMapper.readValue(...)` không phải bằng chứng rằng controller nhận đúng JSON hoặc transaction đã commit. Ngược lại, một E2E test lớn chỉ assert HTTP `201` có thể bỏ qua việc consumer hiểu sai tiền tệ.

## 8. Unit test và property test cho quy tắc chuyển đổi

Trước khi mở cả Spring context, có thể khóa chặt những phép chuyển đổi thuần:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class MoneyUnitsTest {

    @ParameterizedTest
    @CsvSource({
        "0.00, 0",
        "0.01, 1",
        "19.95, 1995",
        "39.90, 3990",
        "1000000.00, 100000000"
    })
    void usdDecimalToMinorUnitsIsExact(String decimal, long cents) {
        BigDecimal amount = new BigDecimal(decimal);

        assertThat(MoneyUnits.usdToMinorUnits(amount))
            .isEqualTo(cents);
        assertThat(MoneyUnits.usdFromMinorUnits(cents))
            .isEqualByComparingTo(amount);
    }

    @Test
    void rejectsFractionOfOneCentInsteadOfTruncating() {
        assertThatThrownBy(() ->
            MoneyUnits.usdToMinorUnits(new BigDecimal("19.999")))
            .isInstanceOf(ArithmeticException.class);
    }

    @Test
    void rejectsNegativeValues() {
        assertThatThrownBy(() ->
            MoneyUnits.usdToMinorUnits(new BigDecimal("-0.01")))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

Giá trị `0.01` và `19.999` quan trọng hơn ví dụ chỉ dùng `100.00`. Nếu implementation dùng `double` rồi ép sang `long`, bài test ở biên có thể bắt được lỗi bị cắt hoặc sai số.

### 8.1. Tính chất bất biến để mở rộng dữ liệu kiểm tra

Với mọi số `cents` hợp lệ trong phạm vi `long` không âm:

~~~text
usdToMinorUnits(usdFromMinorUnits(cents)) == cents
~~~

Và với mọi `amount` USD hợp lệ có tối đa hai số lẻ, không vượt phạm vi:

~~~text
usdFromMinorUnits(usdToMinorUnits(amount))
  cùng giá trị số học với amount
~~~

Đây là hai **round-trip properties** hữu ích cho property-based testing. Tuy nhiên, test thuần này chưa chứng minh JSON DTO của controller, JDBC mapping, PostgreSQL `NUMERIC` hoặc event serializer đang sử dụng đúng các hàm trên.

### 8.2. Chuyển đổi không thể đảo ngược cần oracle riêng

Ví dụ `normalize(customerNote)` có thể trim hoặc đổi Unicode; phép `decode(encode(x)) == x` chỉ đúng nếu encoding được thiết kế **không mất thông tin**. Nếu policy cho phép canonicalization, hãy so sánh với hàm canonicalize được định nghĩa rõ, không phải chỉ biết “có thể parse trở lại”.

Với chuyển đổi tính tổng:

~~~text
unitPrice × quantity → total
~~~

Muốn kiểm tra chiều ngược, cần bảo toàn các trường ban đầu hoặc một bằng chứng khác. Không viết test đảo ngược không tồn tại về toán học rồi chấp nhận giá trị suy đoán.

## 9. Schema PostgreSQL minh họa và hợp đồng outbox

Một hệ thống đặt hàng có thể định nghĩa migration:

~~~sql
create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null,
    quantity integer not null check (quantity > 0),
    unit_price numeric(19, 2) not null
        check (unit_price >= 0),
    total_amount numeric(19, 2) not null
        check (total_amount >= 0),
    currency varchar(3) not null,
    customer_note text,
    occurred_at timestamptz not null
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);

create index idx_outbox_events_order_id
    on outbox_events(order_id);
~~~

**Giả định của bài học:** đây là một ứng dụng Spring Boot mẫu cần được triển khai/migration thực sự. Ví dụ không được hiểu là schema đã có trong repository mà worker được phép đọc. Việc ghi `NUMERIC(19,2)` không tự bảo đảm mapper/validation đã đúng; database có thể làm tròn khi ép scale theo quy tắc engine. Nếu hợp đồng yêu cầu **từ chối** ba chữ số lẻ, validation phải chạy **trước khi ghi SQL**.

### 9.1. Hợp đồng event phiên bản 1

Payload outbox có thể như sau:

~~~json
{
  "eventVersion": 1,
  "eventId": "cf40e9c1-8017-4a07-ac80-10a3873a38f8",
  "orderId": "165e999d-50e0-4122-b890-aa6e95c7f169",
  "requestKey": "it-order-73",
  "totalMinorUnits": 3990,
  "currency": "USD",
  "customerNote": "Giao sau 17 giờ",
  "occurredAt": "2026-02-23T10:00:00Z"
}
~~~

Ở đây `eventVersion=1` là **phiên bản hợp đồng payload**, khác version của record khi optimistic locking và khác version của API URI. `eventId` là định danh message nghiệp vụ phục vụ deduplication; `orderId` trỏ đến đơn đã lưu; `requestKey` giúp truy vết/idempotency.

**Bất biến cần chứng minh sau chuyển đổi:**

~~~text
event.orderId == orders.id
event.requestKey == orders.request_key
event.totalMinorUnits
  == exactMinorUnits(orders.total_amount, orders.currency)
orders.total_amount == orders.unit_price * orders.quantity
event.currency == orders.currency
event.customerNote == orders.customer_note
event.occurredAt == orders.occurred_at (cùng Instant)
event.eventId == outbox_events.id
~~~

Với `occurredAt`, nếu schema lưu microsecond nhưng domain có nanosecond, cần quy tắc **chung** về precision trước khi so sánh tuyệt đối. Ví dụ hợp đồng có thể yêu cầu timestamp được chuẩn hóa ở độ chính xác microsecond trước cả lúc lưu DB và serialize event. Không làm tròn tùy tiện trong test để che lỗi lệch thời điểm.

### 9.2. Vì sao dùng `JSONB` chứ không kiểm tra nguyên văn chuỗi?

PostgreSQL `JSONB` có thể thay đổi thứ tự key hoặc biểu diễn whitespace. Do đó so sánh chuỗi `payload` với một JSON literal cố định thường **không phải semantic assertion tốt**. Hãy parse JSON thành cây hoặc DTO typed và so sánh trường có ý nghĩa.

Ngược lại, nếu payload được ký số bằng canonical JSON bytes, tính chính xác byte-level cũng là hợp đồng riêng; không thể coi JSONB serialization là nơi bảo toàn byte nguyên văn để xác minh chữ ký ban đầu.

## 10. JUnit + Spring TestContext + Testcontainers: kiểm tra toàn bộ chuỗi API → DB → outbox

### 10.1. Điều kiện chạy và ranh giới

Ví dụ giả định:

- Java 17+, Spring Boot 3.1+, JUnit Jupiter, AssertJ, Jackson, Spring MVC và Spring JDBC.
- PostgreSQL chạy trong Docker qua Testcontainers; `spring-boot-testcontainers` và PostgreSQL JDBC driver được khai báo phù hợp.
- Migration đã tạo `orders` và `outbox_events` theo phần 9.
- Ứng dụng có endpoint `POST /orders` nhận dữ liệu như phần 2, validate `Money` chính xác và trả `201` cùng `orderId`.
- Service tạo order và outbox trong **cùng database transaction**, ghi timestamp một lần rồi dùng cùng mốc thời gian cho cả row và event.
- Publisher outbox bất đồng bộ được tắt **bằng một tính năng cấu hình thật của ứng dụng**, để test API–DB có thể quan sát row outbox mà không tranh với worker.

Đây là mã **minh họa cho ứng dụng có hợp đồng đã nêu**. Nếu một thành phần application, migration, dependency hoặc property cấu hình chưa tồn tại thì snippet không thể tự chạy độc lập; cần triển khai đúng trước khi đưa vào suite.

### 10.2. Khởi tạo PostgreSQL Testcontainers bằng service connection

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresContractITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot từ 3.1 có thể tạo connection details từ `PostgreSQLContainer<?>` khi có hỗ trợ tương ứng. Không hard-code `localhost:5432`: Testcontainers dùng mapped host port có thể thay đổi. Với phiên bản Spring Boot cũ, thay bằng `@DynamicPropertySource` và quản lý lifecycle container theo phiên bản Testcontainers/Spring Framework thích hợp.

### 10.3. Test giữ nguyên ý nghĩa qua bốn biểu diễn

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    // Property GIẢ ĐỊNH, app phải thực sự hỗ trợ tắt publisher.
    "orders.outbox.publisher.enabled=false"
})
@AutoConfigureMockMvc
@Import(PostgresContractITConfig.class)
class OrderMeaningPreservationIT {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    record StoredOrder(
        UUID id,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total,
        String currency,
        String note,
        Instant occurredAt
    ) {}

    @Test
    void preservesMeaningFromHttpToDatabaseToOutbox()
            throws Exception {
        // Given: giá trị cụ thể, có số lẻ và ký tự tiếng Việt.
        String requestKey = "it-" + UUID.randomUUID();
        String note = "Giao sau 17 giờ";

        String request = """
            {
              "requestKey": "%s",
              "sku": "BOOK-73",
              "quantity": 2,
              "unitPrice": "19.95",
              "currency": "USD",
              "customerNote": "%s"
            }
            """.formatted(requestKey, note);

        try {
            // When: đi qua JSON decoder, controller, service và DB.
            var response = mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andReturn();

            JsonNode body = json.readTree(
                response.getResponse().getContentAsString());
            UUID orderId = UUID.fromString(
                body.required("orderId").asText());

            // Then 1: đọc PostgreSQL thật, sau khi request kết thúc.
            StoredOrder row = jdbc.queryForObject(
                "select id, quantity, unit_price, total_amount, " +
                "currency, customer_note, occurred_at " +
                "from orders where request_key = ?",
                (rs, index) -> new StoredOrder(
                    UUID.fromString(rs.getString("id")),
                    rs.getInt("quantity"),
                    rs.getBigDecimal("unit_price"),
                    rs.getBigDecimal("total_amount"),
                    rs.getString("currency"),
                    rs.getString("customer_note"),
                    rs.getObject(
                        "occurred_at", OffsetDateTime.class).toInstant()
                ),
                requestKey);

            assertThat(row.id()).isEqualTo(orderId);
            assertThat(row.quantity()).isEqualTo(2);
            assertThat(row.unitPrice())
                .isEqualByComparingTo("19.95");
            assertThat(row.total()).isEqualByComparingTo("39.90");
            assertThat(row.currency()).isEqualTo("USD");
            assertThat(row.note()).isEqualTo(note);

            // Then 2: payload JSONB của outbox đã commit.
            String outboxText = jdbc.queryForObject(
                "select payload::text from outbox_events " +
                "where order_id = ?",
                String.class, orderId);
            String eventIdText = jdbc.queryForObject(
                "select id::text from outbox_events " +
                "where order_id = ?",
                String.class, orderId);

            JsonNode event = json.readTree(outboxText);
            assertThat(event.required("eventVersion").asInt())
                .isEqualTo(1);
            assertThat(UUID.fromString(
                event.required("eventId").asText()))
                .isEqualTo(UUID.fromString(eventIdText));
            assertThat(UUID.fromString(
                event.required("orderId").asText()))
                .isEqualTo(row.id());
            assertThat(event.required("requestKey").asText())
                .isEqualTo(requestKey);
            assertThat(event.required("currency").asText())
                .isEqualTo(row.currency());
            assertThat(event.required("customerNote").asText())
                .isEqualTo(row.note());

            JsonNode amountNode =
                event.required("totalMinorUnits");
            assertThat(amountNode.isIntegralNumber()).isTrue();
            assertThat(amountNode.longValue())
                .isEqualTo(3990L);
            assertThat(MoneyUnits.usdFromMinorUnits(
                amountNode.longValue()))
                .isEqualByComparingTo(row.total());

            Instant eventTime = OffsetDateTime.parse(
                event.required("occurredAt").asText()
            ).toInstant();
            assertThat(eventTime).isEqualTo(row.occurredAt());
        } finally {
            // Child trước parent, chỉ đúng dữ liệu thuộc request key.
            jdbc.update(
                "delete from outbox_events where order_id in " +
                "(select id from orders where request_key = ?)",
                requestKey);
            jdbc.update(
                "delete from orders where request_key = ?",
                requestKey);
        }
    }
}
~~~

Đoạn test làm rõ **bốn cách biểu diễn**:

1. HTTP dùng decimal string `"19.95"` và note UTF-8.
2. Spring service xử lý BigDecimal/domain logic theo quantity.
3. PostgreSQL lưu `NUMERIC`, `UUID` và `TIMESTAMPTZ` thật.
4. Outbox JSONB lưu tổng bằng `totalMinorUnits = 3990` và cùng ý nghĩa timestamp/identity.

**Phép kiểm quan trọng:** event được parse thành JSON node, kiểm tra `totalMinorUnits` phải là số nguyên và so sánh thông qua chuyển đổi chính xác, không so sánh hai chuỗi JSON. `OffsetDateTime.parse(...).toInstant()` cho phép event dùng biểu diễn offset khác nhưng vẫn cùng thời điểm tuyệt đối.

**Về độ chính xác timestamp:** assertion bằng nhau tuyệt đối ở ví dụ yêu cầu service chuẩn hóa thời điểm ở độ phân giải PostgreSQL có thể lưu, và dùng cùng giá trị chuẩn hóa khi tạo payload. Nếu ứng dụng lưu microsecond nhưng serialize nanosecond chưa chuẩn hóa, hãy định nghĩa precision policy trước khi sửa oracle; không tự chấp nhận sai khác tùy tiện.

**Về dữ liệu cố định:** request key là UUID riêng; test query/cleanup theo owner. SKU `BOOK-73` trong schema minh họa chỉ là trường text và không có inventory FK. Nếu ứng dụng thật có bảng sản phẩm/tồn kho, fixture cần seed sản phẩm và stock hợp lệ trước request, cleanup đúng FK và không dùng SKU chung khi chạy song song.

**Về transaction:** test này không dùng `@Transactional` ở JUnit method vì mục tiêu là kiểm tra trạng thái sau commit của service. Với `MockMvc`, test và server có thể chia sẻ process/thread, nên test-managed rollback có thể che hành vi after-commit. Test phải chọn ranh giới transaction phù hợp và kiểm tra database **trước cleanup**.

### 10.4. Vì sao cần kiểm tra loại JSON thay vì `asLong()`?

Nếu event bị serializer ghi:

~~~json
{"totalMinorUnits": "3990"}
~~~

`JsonNode.asLong()` có thể chuyển chuỗi thành số và khiến test PASS, dù hợp đồng quy định JSON **integer**. Vì vậy `isIntegralNumber()` kiểm tra cấu trúc trước, còn giá trị `3990` và phép dựng lại `39.90 USD` kiểm tra ngữ nghĩa. Hai assertion bổ sung cho nhau.

## 11. Từ outbox sang consumer: kiểm tra hợp đồng phía nhận

API–DB test ở phần 10 xác nhận payload đã commit trong PostgreSQL. Nó **chưa chứng minh** broker nhận đúng byte, serializer gắn metadata phù hợp hoặc consumer dùng đúng đơn vị.

### 11.1. Các mốc chứng cứ khác nhau

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant PG as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka
    participant CON as Payment Consumer
    participant DB as Payment Database
    API->>PG: COMMIT order + outbox
    PG-->>API: Hoàn tất transaction
    API-->>API: HTTP 201
    PUB->>PG: Đọc outbox
    PUB->>K: Publish OrderPlacedV1
    K-->>PUB: Ghi nhận message
    K->>CON: Deliver event (có thể trùng)
    CON->>CON: Validate schema và sematics
    CON->>DB: Commit payment intent
~~~

Một hệ thống có thể PASS phép kiểm đầu nhưng sai ở các bước sau:

- Publisher serialize `totalMinorUnits` thành decimal `39.90`, trong khi consumer chờ integer `3990`.
- Event header thiếu content type/schema version nên consumer dùng nhầm deserializer.
- Consumer hiểu `occurredAt` là giờ địa phương và dịch thêm offset.
- Consumer lặp xử lý cùng `eventId` và ghi hai payment.
- Publisher lọc payload làm mất `customerNote` hoặc đổi trạng thái nghiệp vụ.

### 11.2. Consumer DTO phải validate field bắt buộc

Với Jackson có module Java time thích hợp, một hợp đồng phía nhận có thể được mô tả:

~~~java
import java.time.OffsetDateTime;
import java.util.Objects;
import java.util.UUID;

public record OrderPlacedV1(
    Integer eventVersion,
    UUID eventId,
    UUID orderId,
    String requestKey,
    Long totalMinorUnits,
    String currency,
    String customerNote,
    OffsetDateTime occurredAt
) {
    public OrderPlacedV1 {
        Objects.requireNonNull(eventVersion, "eventVersion");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(requestKey, "requestKey");
        Objects.requireNonNull(totalMinorUnits, "totalMinorUnits");
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (eventVersion != 1) {
            throw new IllegalArgumentException("Unsupported eventVersion");
        }
        if (!currency.equals("USD") || totalMinorUnits < 0) {
            throw new IllegalArgumentException("Invalid money contract");
        }
        if (requestKey.isBlank()) {
            throw new IllegalArgumentException("Blank requestKey");
        }
    }
}
~~~

Đây là một **hợp đồng minh họa cho consumer chỉ hỗ trợ USD/v1**. Khi hệ thống hỗ trợ nhiều currency, nên có mapping exponent theo mã tiền tệ/version thay vì ép tất cả thành USD.

Sử dụng `Long` thay vì primitive `long` và `Integer` thay vì `int` trong DTO giúp phát hiện field bắt buộc bị thiếu (thành `null`) thay vì mặc định `0` không rõ nguồn. Tuy nhiên cách Jackson gọi canonical constructor và xử lý unknown field vẫn phụ thuộc cấu hình; cần viết test deserialize với **ObjectMapper của consumer thực tế**.

### 11.3. Test deserialize có validation và kiểm tra ý nghĩa

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderPlacedConsumerContractIT {
    @Autowired ObjectMapper mapper;

    @Test
    void reconstructsSameAmountAndInstantFromEvent() throws Exception {
        String payload = """
            {
              "eventVersion": 1,
              "eventId": "cf40e9c1-8017-4a07-ac80-10a3873a38f8",
              "orderId": "165e999d-50e0-4122-b890-aa6e95c7f169",
              "requestKey": "it-order-73",
              "totalMinorUnits": 3990,
              "currency": "USD",
              "customerNote": "Giao sau 17 giờ",
              "occurredAt": "2026-02-23T17:00:00+07:00"
            }
            """;

        OrderPlacedV1 event =
            mapper.readValue(payload, OrderPlacedV1.class);

        BigDecimal restored = MoneyUnits.usdFromMinorUnits(
            event.totalMinorUnits());

        assertThat(restored).isEqualByComparingTo("39.90");
        assertThat(event.currency()).isEqualTo("USD");
        assertThat(event.customerNote())
            .isEqualTo("Giao sau 17 giờ");
        assertThat(event.occurredAt().toInstant())
            .isEqualTo(Instant.parse("2026-02-23T10:00:00Z"));
    }
}
~~~

Test này xác minh **JSON → DTO → domain** của phía consumer, bao gồm offset khác UTC và note Unicode. Nó **không gọi Kafka**; do đó có giá trị như consumer mapping/contract test nhưng không thể thay thế messaging integration.

Với consumer thực tế, tốt hơn nên dùng ObjectMapper/deserializer **thực sự được listener cấu hình**, không tạo một mapper mặc định khác ở test khiến kết quả khác production. Kiểm tra cả việc những giá trị vắng mặt bị từ chối, ví dụ payload thiếu `totalMinorUnits`, `currency` hoặc `eventVersion`.

### 11.4. Broker thật cần assertion về delivery và hiệu ứng cuối

Trong một bài khác dùng Kafka Testcontainers, cần kiểm tra:

1. Producer tạo message với đúng key, headers, schema version và byte payload.
2. Consumer đọc và validate được event từ broker thật.
3. Payment database lưu **39.90 USD**, không phải 3990 USD hoặc 39.90 đơn vị tiền sai.
4. Timestamp/orderId/requestKey ở projection/downstream vẫn tương đương hợp đồng.
5. Khi event được giao lại, `eventId` giúp tránh hiệu ứng payment trùng nếu hợp đồng yêu cầu idempotent consumer.

**Không đồng nhất:** outbox row tồn tại ≠ broker đã nhận; broker đã nhận ≠ consumer đã xử lý; consumer đã ack ≠ trạng thái downstream đã commit đúng ý nghĩa. Mỗi kết luận cần phép quan sát tương ứng.

## 12. Schema evolution: thêm, đổi tên hoặc thay nghĩa trường

### 12.1. Tương thích về mặt cú pháp chưa đủ

Ví dụ producer v2 thêm:

~~~json
{
  "eventVersion": 2,
  "orderId": "165e999d-50e0-4122-b890-aa6e95c7f169",
  "amount": 3990,
  "currency": "USD",
  "amountUnit": "minor"
}
~~~

Nếu consumer cũ nhìn thấy trường `amount` và hiểu đó là **đơn vị USD chính**, payload có thể parse thành công nhưng số tiền sai gấp 100 lần. **Đổi ý nghĩa một trường nhưng giữ tên/kiểu** thường nguy hiểm hơn thêm trường mới.

### 12.2. Phân loại thay đổi hợp đồng

| Thay đổi | Rủi ro tương thích | Phép thử tối thiểu |
|---|---|---|
| Thêm field tùy chọn có default rõ | Consumer cũ có thể bỏ qua nếu được cấu hình cho phép | Producer mới → consumer cũ |
| Thêm field bắt buộc | Consumer mới có thể từ chối event cũ | Producer cũ → consumer mới |
| Đổi tên field | Consumer cũ không tìm thấy trường | Alias/migration/version riêng có chủ đích |
| Đổi kiểu `integer → string` | Parse có thể fail hoặc bị coercion âm thầm | Assert JSON type và giá trị |
| Đổi `USD dollars → cents` | Lệch giá trị kinh tế dù parse PASS | Semantic invariant + version/field mới |
| Đổi enum/status | Consumer có thể hiểu nhầm trạng thái | Contract hành vi cho unknown/new value |
| Đổi precision timestamp | Mất sự kiện thứ tự/độ phân giải | Test Instant + precision policy |
| Xóa một field đã dùng | Consumer mất thông tin không thể tái dựng | Consumer-driven contract + migration plan |

Khi dùng Avro/Protobuf/JSON Schema, **schema compatibility** giúp kiểm tra khả năng đọc/ghi dữ liệu theo quy tắc schema, nhưng không tự chứng minh các giá trị có cùng ý nghĩa nghiệp vụ. Với Protobuf, cần hiểu presence/default rules cho từng field và phiên bản; số `0` có thể không phân biệt được với field vắng mặt nếu dùng kiểu không có presence theo cách đã cấu hình.

### 12.3. Consumer-driven contract

Một bộ kiểm tra hợp đồng nên có **mẫu thông điệp được consumer thực sự hỗ trợ**, không chỉ mẫu producer hiện tại:

~~~text
Contract case 1:
  Producer v1 -> Consumer v1: full fields -> accepted.

Contract case 2:
  Producer v1 -> Consumer v2: missing new optional field
  -> consumer still reconstructs same Money and Instant.

Contract case 3:
  Producer v2 -> Consumer v1: extra field
  -> behavior per explicit compatibility policy.

Contract case 4:
  Unknown eventVersion / unknown currency
  -> reject or quarantine, never silently reinterpret amount.
~~~

Không mặc định “ignore unknown fields” luôn an toàn: với một số consumer, một field mới là điều kiện thay đổi nghiệp vụ hoặc xác thực. Chính sách chấp nhận/bỏ qua và hành vi khi gặp phiên bản không hỗ trợ phải được công bố.

### 12.4. Database migration cũng là hợp đồng

Ví dụ đổi `NUMERIC(19,2)` sang `BIGINT total_minor_units`:

~~~text
Old database: total_amount = 39.90 USD
New database: total_minor_units = 3990, currency = USD
~~~

Migration phải chuyển đổi chính xác theo currency exponent và policy, rồi kiểm tra hàng mẫu cùng dữ liệu biên. Không được `cast(total_amount as bigint)` để tạo minor units: thao tác này sẽ tạo `40` hoặc `39` tùy quy tắc, làm mất ý nghĩa `3990 cents`.

Nếu triển khai rolling upgrade có hai phiên bản ứng dụng cùng truy cập DB, cần chiến lược expand–migrate–contract hoặc dual-read/dual-write có giám sát tương đương. Integration test của một phiên bản mới với schema mới **không đủ** để chứng minh tương thích khi consumer/instance cũ vẫn chạy.

## 13. Thiết kế test âm tính: cố ý làm hỏng ý nghĩa

Một test tốt phải **thất bại khi xuất hiện lỗi thực sự**, không chỉ PASS với dữ liệu dễ.

| Lỗi cố tình đưa vào mapper | Vì sao nguy hiểm | Test có thể phát hiện |
|---|---|---|
| `new BigDecimal(double)` hoặc ép `double → long` | Sai số hoặc mất phần thập phân | `0.01`, `19.95`, `19.999` |
| Bỏ field `currency` khỏi event | 3990 không còn đơn vị | Assert currency bắt buộc, consumer từ chối khi thiếu |
| `quantity` parse thiếu thành 0 | Đơn rỗng bị coi hợp lệ | Missing/null/0/âm đều có test |
| `LocalDateTime` dùng `systemDefault()` | Thời điểm lệch theo runner timezone | Đổi timezone ở test, so sánh Instant |
| Bỏ dấu tiếng Việt hoặc trim note | Mất nội dung do khách gửi | Note có dấu, khoảng trắng và Unicode tổ hợp |
| Coi unknown enum là `COMPLETED` | Sai trạng thái nghiệp vụ | Gửi unknown enum và assert lỗi có kiểm soát |
| Dùng `eventId = orderId` khi hợp đồng phân biệt | Dedup sai khi nhiều event của một order | Hai event cùng orderId khác eventId |
| Serialize decimal như JSON string khi contract yêu cầu integer | Consumer có thể coercion làm che vi phạm schema | `isIntegralNumber()` trước khi so sánh value |
| Tạo outbox bên ngoài DB transaction | Order rollback nhưng event tồn tại | Fault injection sau insert, query cả hai row |
| Duplicate event dẫn tới hai payment | Retry/delivery không idempotent | Publish cùng eventId hai lần, assert một side effect |

### 13.1. Kiểm tra nguyên tử khi chuyển đổi thất bại

Giả sử service đã giảm tồn kho rồi mới phát hiện `unitPrice = "19.999"` không thể biểu diễn chính xác bằng cent. Nếu validation nằm **sau khi ghi DB** mà không có transaction, hệ thống có thể để lại stock đã bị trừ nhưng không có order.

Một phép thử API–DB nên:

~~~gherkin
Scenario: Giá có precision không hợp lệ phải bị từ chối nguyên tử
  Given sản phẩm của test còn 5 đơn vị
  When POST /orders với unitPrice = "19.999" và quantity = 2
  Then API trả lỗi validation theo hợp đồng
    And inventory vẫn còn 5
    And không tồn tại order với requestKey của test
    And không tồn tại outbox event thuộc thao tác đó
~~~

Lý tưởng, validation từ chối **trước khi bắt đầu ghi**. Tuy nhiên test vẫn cần assertion về trạng thái sau lỗi để phát hiện thay đổi code vô tình đưa validation xuống muộn. Kiểm tra ở PostgreSQL thật khác với unit test chỉ assert có exception.

### 13.2. Field bị thiếu khác số 0

~~~gherkin
Scenario Outline: Không mất nghĩa presence của quantity
  When gửi <payload> tới POST /orders
  Then kết quả phải là <behavior>

Examples:
  | payload                 | behavior                  |
  | {"unitPrice":"19.95"}   | reject missing quantity   |
  | {"quantity":null}       | reject null quantity      |
  | {"quantity":0}          | reject non-positive value |
  | {"quantity":2}          | validate other fields     |
~~~

Các JSON ở bảng là **trích đoạn**, không phải request đầy đủ; ở test thật cần cung cấp những field bắt buộc khác để cách từ chối đúng là do `quantity`, không vì thiếu `sku` hay `currency`. Không nhận `quantity=0` như giá trị hợp lệ chỉ vì primitive Java mặc định bằng 0.

## 14. Fixture và oracle để phép kiểm không bị nhiễm dữ liệu

### 14.1. Dữ liệu cần đủ đa dạng nhưng thuộc riêng test

Một bộ fixture phục vụ chuyển đổi ngữ nghĩa nên có:

| Nhóm | Giá trị minh họa | Ý định |
|---|---|---|
| Số tiền bình thường | `19.95 USD`, quantity `2` | Tổng `39.90 USD` |
| Tiền nhỏ nhất | `0.01 USD` | Không mất cent |
| Precision sai | `19.999 USD` | Từ chối thay vì làm tròn âm thầm |
| Tiền rất lớn | Gần giới hạn `NUMERIC(19,2)` và `long` minor units | Bắt overflow |
| Currency khác | `JPY` hoặc currency chưa hỗ trợ | Phát hiện exponent sai/từ chối có chủ đích |
| Thời gian | Cùng Instant ở `Z` và `+07:00` | Không nhân đôi offset |
| Chuỗi | `"Giao sau 17 giờ"` | UTF-8 và Unicode có dấu |
| Optional field | Missing, null, blank, giá trị hợp lệ | Phân biệt ý nghĩa presence |
| Định danh | `UUID` mới mỗi test, request key riêng | Không nhầm orderId/eventId |
| Event version | `1`, version mới, không có version | Compatibility/error handling |

Với database sử dụng chung trong suite, mọi scenario phải có `requestKey`, `orderId` và `eventId` riêng. Chỉ nên dùng những mã SKU cố định nếu chúng là reference data bất biến hoặc nằm trong database/schema cô lập.

### 14.2. Seed đúng Given, không seed kết quả cần chứng minh

Nếu muốn kiểm tra endpoint tạo order và outbox, **không** seed sẵn order/outbox trùng request key. Chỉ tạo sản phẩm/tồn kho/khách hàng cần cho request, để When đi qua API thật tạo kết quả và Then query PostgreSQL.

Với bảng liên quan FK, thứ tự seed là **parent trước child**, cleanup là **child trước parent** trừ khi schema có cascade được quy định. Nếu test tạo row event, đừng xóa outbox trước khi assert rằng mapping đã bảo toàn đúng giá trị tiền, timestamp và correlation.

### 14.3. Data cleanup không phải bằng chứng rollback

Khi một request bị lỗi precision/validation, hãy:

1. Gửi request và kiểm tra HTTP error contract.
2. Query database bằng request key/correlation để assert **không có row sai đã commit**.
3. Nếu có broker thật, kiểm tra điều kiện không phát event theo mốc có thể quan sát.
4. **Sau đó** mới cleanup fixture.

Nếu cleanup xóa dữ liệu sai trước khi assert, test có thể báo xanh dù sản phẩm đã commit trạng thái sai. Với Spring, `@Transactional` ở method test có thể che mốc commit của service; nếu cần quan sát dữ liệu sau commit, không dựa vào cùng persistence context/transaction đang rollback.

### 14.4. Khi pipeline có retry hoặc at-least-once delivery

Sự kiện hợp lệ có thể xuất hiện nhiều lần vật lý trên Kafka nhưng phải bảo toàn cùng ý nghĩa:

~~~text
eventId E, orderId O, amount 3990 cents USD
  --delivery lần 1--> consumer lưu payment O = 39.90 USD
  --delivery lần 2--> consumer nhận biết E đã xử lý
                       và không tạo payment thứ hai
~~~

Ở đây **idempotency không đồng nghĩa bỏ qua kiểm tra payload**. Nếu event có cùng `eventId` nhưng nội dung biến đổi bất thường, chính sách xử lý phải được xác định (ví dụ reject/alert), tránh âm thầm coi chúng là cùng kết quả kinh tế mà không kiểm chứng.

## 15. Thiết kế pipeline CI theo tầng bằng chứng

### 15.1. Phân chia nhóm test

| Job / nhóm | Phần thực | Điều kiện PASS |
|---|---|---|
| Mapping unit/parameterized | Java `BigDecimal`, Money, canonicalization | Giữ đúng tiền/đơn vị và từ chối input không hợp lệ |
| Serialization/consumer contract | Jackson/JSON schema/version và mapper consumer | JSON type, required fields, Instant và currency đúng |
| PostgreSQL integration | JdbcTemplate/JPA/R2DBC + Testcontainers + migration | Precision, UUID, timezone, constraints đúng trên DB thật |
| API → DB/outbox | Spring MVC/WebFlux + service + PostgreSQL | Request mapping, total, note, order/outbox đã commit đúng |
| Broker integration | Kafka Testcontainers và producer/consumer | Serializer/deserializer thật, headers, event ID, side effect đúng |
| E2E theo nhu cầu | Nhiều dịch vụ thực | Trạng thái cuối xuyên dịch vụ đúng hợp đồng, không chỉ HTTP status |

Một nhóm test bị skip vì thiếu Docker không nên làm pipeline bắt buộc trở thành “PASS” giả. Nếu CI tổ chức unit và integration trên runner khác nhau, job integration phải chạy ở môi trường đủ Docker API, image, network và tài nguyên.

### 15.2. Kiểm soát môi trường

- Pin phiên bản PostgreSQL/Kafka image, migration và dependency serializer theo chính sách dự án.
- Chạy test với timezone không mặc định của developer ở ít nhất một pipeline nếu hợp đồng có timestamp/timezone.
- Dùng PostgreSQL thật để bắt scale/precision, FK, JSONB và `TIMESTAMPTZ`; H2 có thể khác ngữ nghĩa.
- Đảm bảo `ObjectMapper`/serializer tại test sử dụng cùng cấu hình như producer/consumer thật.
- Nếu có Schema Registry/Avro/Protobuf, quản lý version schema và compatibility rules; test sử dụng artifact/schema do ứng dụng thật dùng.
- Không chạy publisher/outbox poller thừa trong API–DB test khi nó làm mất khả năng quan sát payload, trừ khi phạm vi test cố ý bao gồm publisher.
- Dùng timeout hữu hạn, correlation ID và điều kiện chờ có thể quan sát; không dựa vào `Thread.sleep` cố định cho consumer.
- Ghi những key chẩn đoán không nhạy cảm: `requestKey`, `eventId`, event version, currency và exception class; không log thông tin thanh toán/PII trái chính sách.

### 15.3. Cảnh báo về assertion quá yếu

| Assertion yếu | Có thể bỏ lọt lỗi gì? | Assertion tốt hơn |
|---|---|---|
| `status == 201` | Tổng tiền/outbox sai | Query DB và parse payload outbox |
| `amount != null` | Amount lệch đơn vị/x100 | So sánh qua minor units và currency |
| `JSON chứa "3990"` | String thay cho integer, nằm trong trường sai | Parse JSON, assert type và value |
| `occurredAt string không rỗng` | Shift múi giờ hoặc sai event time | Parse thành Instant, so sánh với mốc chuẩn |
| `customerNote.length() > 0` | Mất dấu hoặc trim nội dung | Assert exact/canonical theo policy |
| `eventVersion != null` | Consumer hiểu nhầm version chưa hỗ trợ | Kiểm tra version và hành vi ứng với version |
| `consumer ack message` | Payment đã lưu sai số tiền hoặc trùng | Query downstream theo eventId/orderId |
| `count(orders) == 1` trên DB chung | Dữ liệu của test khác tạo ra PASS giả | Query theo request key của scenario |

## 16. Bài tập thực hành

### Bài tập A — Tìm lỗi mất ý nghĩa qua mapping

Một developer viết:

~~~java
record OrderRequest(double unitPrice, int quantity) {}

long totalMinorUnits(OrderRequest request) {
    return (long) (request.unitPrice() *
                   request.quantity() * 100);
}
~~~

Hãy phân tích:

1. Kiểu `double` có phù hợp với hợp đồng tiền tệ decimal chính xác không?
2. Cách ép `(long)` có thể gây vấn đề gì ở phần lẻ và tràn phạm vi?
3. Currency/exponent nằm ở đâu?
4. Nếu quantity thiếu trong JSON và bind mặc định bằng `0`, API có phân biệt được với client gửi `0` không?
5. Các giá trị nào cần đưa vào test ngoài `10.00`?

**Hướng giải:** dùng decimal string hoặc `BigDecimal` được parse từ JSON theo contract, validate quantity > 0, currency nằm trong tập được hỗ trợ và chuyển đổi qua `longValueExact()` sau khi áp exponent đúng. Test các giá trị `0.01`, `19.95`, `19.999`, giá trị lớn, âm và field vắng mặt.

### Bài tập B — Ghép lại cùng một ý nghĩa thời gian

Producer ghi:

~~~json
{
  "occurredAt": "2026-02-23T10:00:00Z"
}
~~~

Consumer ghi payment log:

~~~json
{
  "occurredAt": "2026-02-23T17:00:00+07:00"
}
~~~

**Câu hỏi:** hai chuỗi không giống nhau. Đây có phải mất nghĩa không?

**Đáp án:** nếu trường biểu diễn **Instant của cùng sự kiện**, chúng là cùng mốc. Parse cả hai về `Instant` để assert. Nếu hợp đồng yêu cầu giữ **offset gốc người dùng** hay **giờ địa phương tương lai**, chỉ kiểm tra Instant chưa đủ; phải test thêm thông tin zone/offset tương ứng.

### Bài tập C — Chuỗi API đến consumer

Thiết kế bài kiểm thử cho đơn hàng:

~~~text
quantity = 3
unitPrice = "0.15" USD
customerNote = "Để tại quầy số 2"
requestKey = duy nhất
~~~

Yêu cầu:

1. Tính expected total và minor units **trước khi viết test**.
2. Xác định SQL columns và dữ liệu tối thiểu cần seed trong Given.
3. Viết assertion HTTP, database và outbox (gồm JSON type + event version).
4. Mô tả consumer phải lưu giá trị tiền nào, không được làm tròn/mất dấu ra sao.
5. Thêm trường hợp Kafka giao cùng eventId hai lần.
6. Thiết kế cleanup theo owner và FK để chạy an toàn trong CI song song.

**Gợi ý kết quả:** `3 × 0.15 USD = 0.45 USD = 45 minor units`. Event phải giữ cùng currency, request key, order ID, ghi chú và timestamp theo hợp đồng. Consumer không được coi `45` là `45 USD`; delivery trùng không được tạo hai hiệu ứng nghiệp vụ khi hợp đồng yêu cầu idempotency.

### Bài tập D — Thay đổi hợp đồng trong rolling upgrade

Consumer hiện đọc:

~~~json
{"eventVersion": 1, "totalMinorUnits": 3990, "currency": "USD"}
~~~

Đội producer muốn đổi sang:

~~~json
{"eventVersion": 2, "totalAmount": "39.90", "currency": "USD"}
~~~

Hãy đề xuất kế hoạch triển khai khi consumer cũ và mới cùng chạy trong giai đoạn chuyển tiếp. Đề xuất ít nhất:

- Contract version mới và policy consumer khi gặp version chưa hỗ trợ.
- Các ca kiểm thử producer v1/v2 với consumer v1/v2 phù hợp với compatibility plan.
- Phép so sánh **39.90 USD ↔ 3990 cent** chứ không chỉ so sánh tên field.
- Quy tắc khi broker còn message v1 từ trước upgrade.
- Cách quan sát payment projection sau khi consumer đã commit, không chỉ sau khi producer publish.

## 17. Checklist trước khi kết luận “không mất ý nghĩa”

- [ ] Đã vẽ đủ các ranh giới JSON → DTO → domain → persistence → outbox/broker → consumer.
- [ ] Có từ điển ý nghĩa cho ID, currency, quantity, amount, timestamp, trạng thái và optional fields.
- [ ] Test tiền tệ dùng `BigDecimal` hoặc minor units đúng policy, không phụ thuộc `double`.
- [ ] Phép chuyển đổi dùng exponent đúng currency và phát hiện số lẻ/overflow không hợp lệ.
- [ ] SQL migration và kiểu cột được kiểm chứng trong PostgreSQL thật; không chỉ dùng mock repository.
- [ ] Dữ liệu có dấu, Unicode, missing/null/blank và giá trị biên đều có test.
- [ ] Timestamp được so sánh theo `Instant`/zone policy, không vô tình dùng timezone của CI runner.
- [ ] ID/correlation key không đổi nghĩa qua API, DB, event và consumer.
- [ ] Outbox JSON được parse theo schema; có kiểm tra kiểu JSON, version, required fields và nội dung.
- [ ] Consumer dùng deserializer/configuration thật; có test schema evolution và unknown enum/version.
- [ ] Test API có probe sau commit, trước cleanup; không để rollback của JUnit che lỗi transaction.
- [ ] Khi broker tham gia, có xác nhận delivery/consumer side effect đúng, không chỉ outbox hay producer call.
- [ ] Fixture độc lập từng test; cleanup theo owner và FK, phù hợp CI song song.
- [ ] Có timeout, log/correlation ID và chiến lược xử lý event trùng/hỏng có thể chẩn đoán.

## 18. Tổng kết

Kiểm tra dữ liệu qua nhiều lần chuyển đổi không có nghĩa **mọi lớp phải giữ cùng chuỗi hay cùng kiểu dữ liệu**. Mục tiêu là bảo toàn **ý nghĩa nghiệp vụ đã được hợp đồng hóa**: `19.95 USD × 2` phải vẫn là `39.90 USD` dù event dùng `3990` cent; hai timestamp khác offset có thể cùng một Instant; `null` không mặc nhiên là trường vắng mặt; trạng thái, định danh và ghi chú không được bị diễn giải sai. Để chứng minh điều đó, hãy bắt đầu từ bất biến rõ ràng, test mapping với giá trị biên, dùng JUnit/Spring TestContext và PostgreSQL Testcontainers để quan sát dữ liệu đã commit, parse payload outbox theo schema, rồi xác minh consumer/broker ở ranh giới messaging riêng khi cần. Fixture có ownership, transaction nguyên tử, hợp đồng có version và CI có điều kiện quan sát rõ ràng sẽ giúp bộ integration test phát hiện **mất nghĩa dù dữ liệu vẫn parse thành công**.
