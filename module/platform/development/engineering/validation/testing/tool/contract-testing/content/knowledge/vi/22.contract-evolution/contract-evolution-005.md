# Mở rộng enum và cách consumer xử lý giá trị chưa biết

Một API thường biểu diễn trạng thái hoặc loại nghiệp vụ bằng **enum**: `CREATED`, `PAID`, `CANCELLED`, `REFUNDED`. Enum giúp producer và consumer dùng chung một tập giá trị có ý nghĩa, nhưng nó cũng tạo ra rủi ro tương thích: **provider có thể bắt đầu gửi một giá trị mới trong khi consumer cũ chưa biết giá trị ấy**.

Ví dụ, `order-service` bổ sung trạng thái `PARTIALLY_REFUNDED` sau khi hỗ trợ hoàn tiền một phần. Provider mới có thể serialize giá trị này thành chuỗi JSON hợp lệ. Nhưng `checkout-app` cũ dùng Java enum đóng và Jackson không được cấu hình tolerant có thể ném lỗi khi deserialize. Một thay đổi chỉ thêm một giá trị ở phía provider vì thế vẫn có thể làm hỏng tích hợp.

Bài học thuộc chương **Tiến hóa hợp đồng** của module thực hành contract testing trong Java/Spring với Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là phân biệt enum trong request và response, hiểu tương thích ngược/tiến, thiết kế consumer chịu được giá trị chưa biết, lựa chọn Pact matcher phù hợp, kiểm thử Jackson và lên kế hoạch rollout để provider chỉ phát giá trị mới khi consumer liên quan đã sẵn sàng.

## 1. Enum trên wire là dữ liệu của hợp đồng

Trong mã Java, enum có thể được khai báo:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED
}
```

Khi API trả JSON, giá trị thường được serialize thành chuỗi:

```json
{
  "orderId": "O-700",
  "status": "PAID"
}
```

Với consumer, chuỗi `PAID` không chỉ là một giá trị bất kỳ. Code có thể dùng nó để:

- Hiển thị nhãn và màu trạng thái.
- Cho phép hoặc từ chối thao tác tiếp theo.
- Tính toán trạng thái thanh toán.
- Gửi thông báo hoặc chuyển màn hình.
- Quyết định có cho phép hủy, hoàn tiền hay giao hàng.

Do đó, thay đổi enum cần được xem như **thay đổi giao ước dữ liệu**, không chỉ là sửa một dòng trong enum Java. Contract cần mô tả những giá trị consumer dựa vào và chính sách xử lý khi xuất hiện giá trị ngoài tập đã biết.

## 2. Hai hướng enum khác nhau: provider gửi và consumer gửi

Trước khi đánh giá compatibility, cần xác định enum nằm ở chiều nào:

| Vị trí enum | Ví dụ | Rủi ro khi thêm giá trị |
|---|---|---|
| **Response từ provider** | `order-service` trả `PARTIALLY_REFUNDED` cho `checkout-app` | Consumer cũ có thể không deserialize hoặc xử lý được giá trị mới |
| **Request từ consumer** | `checkout-app` gửi `paymentMethod = BANK_TRANSFER` tới provider | Provider cũ có thể từ chối giá trị chưa hỗ trợ |
| **Message/event do producer phát** | `OrderStatusChanged` mang `status = ON_HOLD` | Consumer event cũ có thể lỗi hoặc bỏ qua event sai cách |
| **Message/event consumer gửi** | Consumer gửi command `action = REOPEN` | Producer/handler cũ có thể không hiểu command mới |

**Enum trong response và enum trong request không có cùng chiến lược mở rộng.**

- Với **response**, consumer thường nên có khả năng đọc một giá trị mới và chuyển sang cách hiển thị/xử lý an toàn.
- Với **request**, provider phải xác định rõ có chấp nhận giá trị mới không. Consumer không được gửi một giá trị mà provider hiện tại chưa hỗ trợ.
- Với **event**, producer có thể phát cho nhiều consumer version cùng tồn tại; khả năng tolerant của consumer cũ đặc biệt quan trọng.

Không nên dùng cùng một enum domain cho mọi mục đích nếu các phía có trách nhiệm khác nhau. Ví dụ, trạng thái nội bộ `RECONCILIATION_PENDING` không nhất thiết cần xuất hiện trong API public nếu consumer không có hành động nào dựa trên nó.

## 3. Vì sao thêm một enum value có thể là breaking change?

Xét contract ban đầu:

```json
{
  "orderId": "O-700",
  "status": "CREATED"
}
```

Provider bổ sung trạng thái hoàn tiền một phần:

```json
{
  "orderId": "O-700",
  "status": "PARTIALLY_REFUNDED"
}
```

JSON vẫn hợp lệ; `status` vẫn là string. Tuy nhiên, consumer cũ có thể deserialize vào enum:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED
}

public record OrderResponse(String orderId, OrderStatus status) {}
```

Nếu Jackson không được cấu hình xử lý giá trị chưa biết, `PARTIALLY_REFUNDED` có thể khiến quá trình đọc response thất bại. Khi đó:

1. Provider trả HTTP 200 và body đúng JSON.
2. HTTP client nhận response thành công ở tầng transport.
3. JSON deserializer không ánh xạ được chuỗi vào enum.
4. Consumer ném exception trước khi code nghiệp vụ có thể hiển thị trạng thái.

**Một enum mới có thể phá vỡ consumer dù schema JSON vẫn giữ nguyên kiểu string.** Đây là lý do contract testing cần xem cả matching rules và cách consumer thực sự deserialize/xử lý dữ liệu.

### Tương thích ngược và tương thích tiến

| Thay đổi | Consumer mới với provider cũ | Consumer cũ với provider mới |
|---|---|---|
| Provider thêm giá trị response enum | Thường không ảnh hưởng nếu consumer mới vẫn hỗ trợ các giá trị cũ | Có thể lỗi nếu consumer cũ dùng enum đóng hoặc switch không có fallback |
| Consumer thêm khả năng xử lý enum mới | Vẫn đọc được giá trị cũ nếu giữ mapping | Không áp dụng nếu provider cũ không phát giá trị mới |
| Provider bỏ giá trị enum cũ | Consumer mới có thể vẫn chờ giá trị đó | Consumer cũ có thể vẫn cần giá trị đã bị bỏ |
| Provider đổi cách viết/đổi tên enum | Consumer mới phải cập nhật mapping | Consumer cũ có thể không nhận ra giá trị |
| Provider thêm enum vào request contract | Consumer cũ không nhất thiết gửi giá trị mới | Consumer mới gửi giá trị mới có thể bị provider cũ từ chối |

Tương thích phụ thuộc vào **chiều thay đổi, vị trí enum và code consumer/provider**, không thể kết luận chỉ bằng quy tắc “thêm field là backward-compatible”.

## 4. Enum đóng và enum mở

### Enum đóng (closed enum)

Một enum đóng tuyên bố tập giá trị hợp lệ là một danh sách cố định. Ví dụ OpenAPI/JSON Schema có thể liệt kê:

```yaml
type: string
enum:
  - CREATED
  - PAID
  - FULFILLED
  - CANCELLED
  - REFUNDED
```

Validator có thể từ chối mọi giá trị khác danh sách. Đây là lựa chọn phù hợp nếu tập giá trị thực sự cố định và consumer phải xử lý từng giá trị cụ thể. Nhưng nếu provider dự kiến mở rộng trạng thái theo thời gian, một schema đóng có thể làm **mọi enum mới trở thành thay đổi không tương thích**.

### Enum mở (open/extensible enum)

Enum mở coi wire value là một chuỗi có thể mở rộng. Consumer biết một số giá trị phổ biến, nhưng vẫn giữ khả năng tiếp nhận giá trị mới:

```text
Known:
  CREATED
  PAID
  FULFILLED
  CANCELLED
  REFUNDED

Unknown:
  PARTIALLY_REFUNDED
  ON_HOLD
  DISPUTED
```

Enum mở không có nghĩa mọi chuỗi đều mang ý nghĩa nghiệp vụ hợp lệ. Provider vẫn chịu trách nhiệm chỉ phát các giá trị đã được định nghĩa; consumer có trách nhiệm **không sập khi gặp giá trị mới**, đồng thời không tự gán cho nó một ý nghĩa nguy hiểm.

Một cách diễn đạt trong API documentation là: `status` là string với tập giá trị đã biết, có thể mở rộng trong các lần phát hành tương lai; consumer phải xử lý giá trị chưa nhận diện. Nếu schema bắt buộc dùng `enum` đóng, cần có chiến lược versioning/migration rõ trước khi thêm giá trị.

## 5. Cách consumer Java/Spring chịu được giá trị chưa biết

Có nhiều lựa chọn, từ đơn giản đến giữ nguyên raw value. Chọn cách phù hợp với việc consumer cần làm gì khi gặp trạng thái mới.

### Cách A: Jackson dùng giá trị mặc định cho enum không nhận diện

Jackson có thể ánh xạ giá trị chưa biết về một enum constant được đánh dấu `@JsonEnumDefaultValue` khi bật `READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE`:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;

public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED,

    @JsonEnumDefaultValue
    UNKNOWN
}
```

ObjectMapper cần bật feature:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE
    );
```

Trong ứng dụng Spring Boot, cấu hình ObjectMapper cần được áp dụng cho đúng HTTP message converter/WebClient codec đang deserialize response. Tạo một ObjectMapper riêng trong unit test không chứng minh ObjectMapper production đã bật feature.

**Ý nghĩa:** khi provider gửi `PARTIALLY_REFUNDED`, consumer có thể nhận `OrderStatus.UNKNOWN` thay vì ném lỗi deserialize. Code nghiệp vụ phải xử lý `UNKNOWN` an toàn.

### Cách B: ánh xạ giá trị chưa biết thành null

Jackson có feature `READ_UNKNOWN_ENUM_VALUES_AS_NULL`:

```java
ObjectMapper mapper = new ObjectMapper()
    .enable(
        DeserializationFeature.READ_UNKNOWN_ENUM_VALUES_AS_NULL
    );
```

Khi dùng cách này, field có thể thành `null`. Nó đơn giản nhưng làm mất phân biệt giữa:

- Field có giá trị nhưng consumer chưa nhận diện.
- Field có giá trị JSON `null`.
- Field bị thiếu.

Nếu logic nghiệp vụ cần phân biệt ba trường hợp, `null` không phải fallback tốt. Hơn nữa, null có thể lọt vào code không được thiết kế để xử lý và tạo lỗi muộn hơn.

### Cách C: giữ nguyên chuỗi wire value

Nếu consumer cần hiển thị, ghi log hoặc chuyển tiếp giá trị mới, có thể dùng kiểu wrapper thay vì deserialize trực tiếp vào Java enum:

```java
public record OrderStatusValue(String value) {

    public KnownOrderStatus knownStatus() {
        try {
            return KnownOrderStatus.valueOf(value);
        } catch (IllegalArgumentException ex) {
            return null;
        }
    }

    public boolean isKnown() {
        return knownStatus() != null;
    }
}

public enum KnownOrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED
}
```

Wrapper có thể được mở rộng để cung cấp phương thức an toàn hơn thay vì trả null. Ưu điểm là giữ được `PARTIALLY_REFUNDED` nguyên vẹn; nhược điểm là consumer phải tự định nghĩa mapping, validation và serialization rõ ràng.

### Cách D: custom deserializer hoặc factory

Nếu cần chuẩn hóa chữ hoa/thường, alias cũ hoặc ghi nhận giá trị chưa biết, dùng `@JsonCreator`:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    FULFILLED,
    CANCELLED,
    REFUNDED,
    UNKNOWN;

    @JsonCreator
    public static OrderStatus fromWire(String raw) {
        if (raw == null) {
            return null;
        }

        try {
            return OrderStatus.valueOf(raw);
        } catch (IllegalArgumentException ex) {
            return UNKNOWN;
        }
    }
}
```

Đây là ví dụ đơn giản; nếu cần giữ raw value, hãy dùng wrapper thay vì chỉ trả `UNKNOWN`. Custom creator phải được thiết kế cẩn thận để không âm thầm biến lỗi chính tả hoặc giá trị sai định dạng thành một trạng thái nghiệp vụ hợp lệ.

### Chọn cách nào?

| Cách | Giữ raw value? | Phân biệt unknown với null/missing? | Phù hợp khi |
|---|---|---|---|
| `@JsonEnumDefaultValue` + default | Không | Có thể phân biệt nếu xử lý field presence riêng | Consumer chỉ cần fallback chung |
| `READ_UNKNOWN_ENUM_VALUES_AS_NULL` | Không | Không, dễ nhập nhằng | Null đã có nghĩa fallback được chấp nhận |
| Wrapper giữ String | Có | Có, nếu model biểu diễn rõ | Cần log, hiển thị hoặc forward unknown |
| Custom deserializer | Tùy thiết kế | Có thể | Cần alias, chuẩn hóa và telemetry riêng |

Không nên chọn `UNKNOWN` rồi coi nó tương đương `CANCELLED`, `PAID` hoặc một trạng thái có tác động tiền bạc. **Unknown phải là unknown**, không được biến thành một giá trị đã biết có hành vi nguy hiểm.

## 6. Viết code nghiệp vụ có fallback an toàn

Sau deserialize, consumer phải có logic cho trạng thái chưa biết. Ví dụ:

```java
String labelFor(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Chờ xác nhận";
        case PAID -> "Đã thanh toán";
        case FULFILLED -> "Đã hoàn tất";
        case CANCELLED -> "Đã hủy";
        case REFUNDED -> "Đã hoàn tiền";
        case UNKNOWN -> "Trạng thái đơn hàng mới";
    };
}
```

Không phải lúc nào cũng có thể dùng switch expression đầy đủ nếu enum được cập nhật. Có thể giữ nhánh fallback rõ ràng trong code điều khiển hành vi:

```java
boolean canCancel(OrderStatus status) {
    return switch (status) {
        case CREATED -> true;
        case PAID, FULFILLED, CANCELLED, REFUNDED -> false;
        case UNKNOWN -> false;
    };
}
```

Ở ví dụ này, trạng thái chưa biết **không được phép hủy đơn** vì consumer không đủ thông tin để khẳng định thao tác an toàn. Đây là fallback fail-safe. Với chức năng hiển thị, có thể hiển thị nhãn chung; với tính toán tiền, quyền truy cập hoặc thao tác không thể đảo ngược, thường phải từ chối thao tác hoặc yêu cầu tải lại/cập nhật ứng dụng.

Không dùng fallback giống nhau cho mọi nghiệp vụ. Cần trả lời:

- Người dùng có thể tiếp tục đọc dữ liệu không?
- Có thao tác nào cần chặn khi status chưa biết?
- Có thể hiển thị giá trị raw hay chỉ nhãn chung?
- Có cần thông báo rằng ứng dụng cần được cập nhật?
- Có cần giữ event lại để xử lý sau, hay có thể bỏ qua an toàn?

## 7. Unknown, null, missing và malformed là bốn trường hợp khác nhau

Consumer không nên gộp mọi dữ liệu bất thường thành `UNKNOWN`:

| JSON đầu vào | Ý nghĩa | Chính sách nên xác định |
|---|---|---|
| `"status": "PARTIALLY_REFUNDED"` | Có chuỗi nhưng consumer chưa biết | Fallback unknown; có thể giữ raw value |
| `"status": null` | Provider gửi null rõ ràng | Xác định field có cho phép null không |
| Không có field `status` | Provider bỏ field hoặc schema cũ không có | Xác định field required/optional |
| `"status": 42` | Sai kiểu dữ liệu | Thường là lỗi schema/deserialization |
| `"status": "PARTIAL REFUND"` | Chuỗi không theo quy ước wire value | Xử lý như malformed/unknown theo chính sách |
| `"status": ""` | Chuỗi rỗng | Không tự coi là giá trị nghiệp vụ |

Ví dụ, nếu field bắt buộc và provider gửi null, đó có thể là vi phạm contract. Nếu consumer biến cả null và enum mới thành `UNKNOWN`, lỗi provider có thể bị che khuất. Hãy giữ khả năng quan sát và phân loại nguyên nhân.

## 8. Pact consumer contract: exact enum hay matcher mở?

Pact kiểm tra dữ liệu ở ranh giới consumer–provider thông qua interactions và matching rules. Với một field enum, lựa chọn matcher phụ thuộc consumer có cần giá trị cụ thể hay không.

### Contract cố định giá trị khi consumer dựa vào ngữ nghĩa cụ thể

Ví dụ consumer cần nhánh riêng cho trạng thái `PAID`:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {
    return pact
        .given("order O-700 is paid")
        .uponReceiving("read a paid order")
            .method("GET")
            .path("/orders/O-700")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringValue("status", "PAID"))
        .toPact();
}
```

`stringValue("status", "PAID")` mô tả giá trị chính xác. Nếu provider đổi response của tình huống này thành `PARTIALLY_REFUNDED`, verification sẽ thất bại. Đây là điều đúng nếu interaction được đặt tên và state khẳng định đơn **đã thanh toán**.

### Contract dùng matcher kiểu string khi consumer chấp nhận enum mở

Nếu consumer chỉ hiển thị trạng thái và được thiết kế để xử lý giá trị chưa biết:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact orderWithExtensibleStatus(PactDslWithProvider pact) {
    return pact
        .given("an order exists")
        .uponReceiving("read an order with an extensible status")
            .method("GET")
            .path("/orders/O-700")
        .willRespondWith()
            .status(200)
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringType("status", "CREATED"))
        .toPact();
}
```

`stringType` yêu cầu field là chuỗi nhưng cho phép giá trị khác example. Điều này giúp provider verification chấp nhận enum value mới ở **tương tác này** nếu các điều kiện khác khớp. Tuy nhiên:

- Matcher kiểu string **không chứng minh consumer xử lý unknown đúng**.
- Nếu consumer thực sự phân biệt `PAID` và `CANCELLED`, dùng matcher mở quá rộng có thể che một thay đổi ngữ nghĩa mà consumer cần biết.
- Example value `CREATED` vẫn cần đại diện cho một trường hợp hợp lệ; test fallback phải được thực hiện riêng với unknown value.

**Chọn matcher theo cách consumer sử dụng dữ liệu, không theo mong muốn làm provider verification xanh.**

### Một consumer có thể cần cả hai loại interaction

Ví dụ consumer:

1. Cần chính xác `PAID` để bật nút xem hóa đơn.
2. Chấp nhận trạng thái string mở cho màn hình tổng quan.

Hai interactions nên thể hiện rõ hai nhu cầu. Không nới matcher của tất cả Pact chỉ vì một màn hình có thể hiển thị unknown; làm vậy sẽ giảm khả năng phát hiện thay đổi có ý nghĩa với các luồng nghiệp vụ khác.

## 9. Consumer test phải chứng minh fallback thực sự hoạt động

Pact matcher là quy tắc so khớp message/response trong provider verification. Nó không tự chạy mọi nhánh xử lý của consumer. Cần thêm test cho **client/deserializer/mapper thật** với giá trị không nhận diện:

```java
@Test
void mapsUnknownWireStatusWithoutFailingDeserialization() throws Exception {
    String json = """
        {
          "orderId": "O-700",
          "status": "PARTIALLY_REFUNDED"
        }
        """;

    OrderResponse response =
        productionObjectMapper.readValue(json, OrderResponse.class);

    assertEquals(OrderStatus.UNKNOWN, response.status());
    assertEquals(
        "Trạng thái đơn hàng mới",
        orderStatusPresenter.labelFor(response.status()));
}
```

Đây là ví dụ JUnit minh họa. `productionObjectMapper` phải là ObjectMapper thực sự được Spring cấu hình cho HTTP client; không tạo một mapper riêng đã bật feature chỉ trong test rồi kết luận production tolerant. Nếu ứng dụng dùng WebClient codec, RestClient converter hoặc Feign decoder riêng, test phải đi qua cấu hình tương ứng.

Nên có ít nhất các trường hợp:

- Mọi giá trị enum đã biết mà consumer cần xử lý.
- Một giá trị tương lai chưa được consumer biết.
- Field null nếu API cho phép.
- Field bị thiếu nếu API có quy định.
- Chuỗi sai định dạng hoặc sai kiểu nếu cần xác định hành vi lỗi.

**Test fallback cần xác nhận cả deserialization và hành vi sau đó.** Chỉ assert không ném exception là chưa đủ nếu code tiếp theo vô tình cho phép thao tác không an toàn.

## 10. Provider test cần xác minh giá trị mới được phát đúng lúc

Khi provider bổ sung `PARTIALLY_REFUNDED`, cần xác định:

- Giá trị này có xuất hiện ở response nào?
- Những consumer versions nào đã sẵn sàng?
- Có được phép phát giá trị mới cho tất cả người dùng ngay không?
- Trạng thái có được lưu trong database nhưng chưa public ra API không?
- Nếu một consumer cũ chưa hỗ trợ, có thể dùng feature flag, route version hoặc rollout có kiểm soát không?

Một provider contract test có thể xác minh rằng khi fixture tạo một đơn hoàn tiền một phần, API trả chuỗi đúng:

```text
Provider state:
  order O-700 has a partial refund

Request:
  GET /orders/O-700

Expected response:
  HTTP 200
  status = PARTIALLY_REFUNDED
```

Nếu contract consumer đang yêu cầu chính xác một giá trị khác, provider verification phải FAIL — trừ khi consumer contract đã được thiết kế mở và test consumer chứng minh fallback. **Không thay đổi matcher để che provider phát một giá trị mới trước khi consumer sẵn sàng.**

## 11. Thứ tự rollout an toàn: consumer tolerant trước, provider phát giá trị mới sau

Một chiến lược phổ biến:

```mermaid
flowchart TD
    A[Consumer hiện tại dùng enum đóng]
    B[Consumer nâng cấp: unknown fallback + tests]
    C[Publish Pact/matcher phản ánh enum mở]
    D[Provider verification với consumer versions liên quan]
    E[Deploy/release consumer tolerant]
    F[Provider triển khai hỗ trợ trạng thái mới]
    G[Bật phát PARTIALLY_REFUNDED]
    H[Quan sát unknown-value metrics]
    A --> B --> C --> D --> E --> F --> G --> H
```

Trình tự thực tế phụ thuộc khả năng deploy độc lập và dữ liệu production, nhưng nguyên tắc là:

1. **Consumer phải sẵn sàng đọc giá trị mới trước** khi provider bắt đầu phát nó tới consumer đó.
2. Consumer test fallback với giá trị unknown và chạy Pact tests cho các giá trị đã biết.
3. Provider test xác minh trạng thái mới và kiểm soát nơi nó được phát.
4. Deploy/release consumer tolerant tới những nơi cần bảo vệ.
5. Sau khi xác nhận các consumer active đã hỗ trợ, mới bật provider emission cho giá trị mới.
6. Theo dõi unknown-value telemetry để phát hiện client cũ hoặc dữ liệu ngoài dự kiến.

Nếu không thể nâng cấp toàn bộ consumer cùng lúc, có thể cần **API versioning, capability negotiation, feature flag hoặc rollout theo cohort**. Không giả định mọi mobile app có thể cập nhật ngay.

## 12. Consumer versions cũ vẫn hoạt động: Pact Broker và ma trận compatibility

Giả sử `order-service` muốn phát `PARTIALLY_REFUNDED`. Broker ghi nhận:

| Consumer version | Trạng thái | Khả năng xử lý unknown | Tác động khi provider phát giá trị mới |
|---|---|---|---|
| `checkout-web C24` | Deployed production | Không có fallback, enum đóng | Có nguy cơ lỗi |
| `checkout-web C25` | Deployed staging | Có fallback và test | Có thể xử lý |
| `checkout-mobile M14` | Released, còn hỗ trợ | Enum đóng | Có nguy cơ lỗi |
| `checkout-mobile M15` | Released, còn hỗ trợ | Có fallback | Có thể xử lý |
| `admin-console A8` | Main, chưa deploy | Có fallback | Là bằng chứng cho hướng tương lai, chưa thay thế consumer production |

Provider mới phải xem xét **C24 và M14** nếu chúng vẫn deployed/released có hiệu lực. Việc C25/M15 tolerant không làm C24/M14 tự trở nên an toàn.

Pact Broker giúp chọn các Pact gắn với consumer versions được ghi nhận là deployed/released, và có thể bổ sung Pact trên main branch theo chính sách. Tuy nhiên:

- **Pact selection** chỉ chọn những hợp đồng đã được publish và có metadata vòng đời đúng.
- **Verification result** phải được publish dưới provider version chính xác.
- **can-i-deploy** đánh giá phiên bản ứng viên với môi trường đích dựa trên dữ liệu Broker.
- Nếu consumer chưa có Pact hoặc deployment/release record sai, một version có thể bị bỏ sót.

Vì vậy, trước khi phát enum mới, phải xem ma trận version thực tế chứ không chỉ Pact của consumer mới nhất.

## 13. Enum trong request: provider phải từ chối hay chấp nhận giá trị mới?

Giả sử consumer gửi:

```http
POST /orders/O-700/actions HTTP/1.1
Content-Type: application/json

{
  "action": "REOPEN"
}
```

Provider cũ chỉ hỗ trợ `CANCEL` và `REFUND`. Nếu consumer mới gửi `REOPEN`, provider cũ cần phản hồi theo giao ước rõ ràng, chẳng hạn `400` hoặc `422` với mã lỗi `UNSUPPORTED_ACTION`. Không nên âm thầm coi `REOPEN` là `CANCEL` hoặc bỏ qua command.

Với enum request, **consumer không được dựa vào open enum để gửi bất kỳ giá trị nào**. Một giá trị mới chỉ được gửi sau khi:

1. Provider version tương thích đã được triển khai hoặc có cơ chế capability negotiation.
2. Contract mô tả rõ giá trị request mới và response/error liên quan.
3. Provider verification xác nhận implementation chấp nhận giá trị mới.
4. Consumer rollout có kiểm soát để không gửi command tới provider cũ chưa hỗ trợ.

Nếu provider muốn chấp nhận các giá trị chưa biết mà không lỗi, phải định nghĩa ý nghĩa đó một cách tường minh. Với command có side effect, từ chối rõ thường an toàn hơn việc đoán.

## 14. Spring Cloud Contract: mô tả và kiểm thử enum mở

Spring Cloud Contract có thể mô tả response chứa enum value cụ thể và sinh provider test/stub từ contract. Ví dụ Groovy DSL:

```groovy
Contract.make {
    description "Trả trạng thái hoàn tiền một phần"

    request {
        method GET()
        urlPath("/orders/1001")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: 1001,
            status : "PARTIALLY_REFUNDED"
        ])
    }
}
```

Contract này mô tả **một response cụ thể** có giá trị mới. Generated provider test có thể kiểm tra provider trả đúng giá trị khi fixture đưa hệ thống vào trạng thái tương ứng. Stub artifact từ contract cho consumer một ví dụ phản hồi mới để kiểm thử client.

Nếu consumer cần chấp nhận **bất kỳ string status hợp lệ trong tương lai**, contract/matcher cần được thiết kế theo khả năng DSL của SCC version đang dùng, đồng thời ghi rõ danh sách giá trị đã biết trong tài liệu API. Không biến matcher thành chuỗi tùy ý nếu consumer chỉ có thể xử lý một tập trạng thái cụ thể.

Giống Pact, SCC generated provider test không tự chứng minh consumer cũ deserialize được giá trị mới. Consumer vẫn cần test với stub chứa enum mới và chạy code deserializer/handler thật.

## 15. Các lỗi thiết kế thường gặp khi mở rộng enum

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Thêm enum constant ở provider rồi deploy ngay | Consumer cũ có thể lỗi deserialize | Nâng consumer tolerant trước, kiểm tra versions active |
| Consumer dùng enum đóng không có fallback | Giá trị mới làm request processing fail | Dùng unknown sentinel/wrapper và test fallback |
| Map unknown thành một trạng thái đã biết | Có thể bật nhầm thao tác nguy hiểm | Giữ unknown riêng, fail-safe theo nghiệp vụ |
| Dùng null cho mọi unknown | Mất phân biệt unknown/null/missing | Biểu diễn rõ trạng thái chưa nhận diện |
| Matcher string quá rộng cho mọi interaction | Che thay đổi ngữ nghĩa quan trọng | Dùng exact matcher ở nơi consumer cần giá trị cụ thể |
| Pact exact matcher nhưng nghĩ provider được tự do mở rộng | Provider verification FAIL khi có giá trị mới | Quyết định rõ enum mở hay đóng trong contract |
| Chỉ test ObjectMapper mới trong unit test | HTTP client production có thể dùng mapper khác | Test qua Spring bean/codec/converter thực |
| Thêm giá trị request trước khi provider hỗ trợ | Provider cũ từ chối command | Rollout provider/capability trước consumer gửi giá trị |
| Bỏ enum cũ quá sớm | Consumer version còn hoạt động không hiểu response | Theo dõi deployed/released versions và thời gian hỗ trợ |
| Không log giá trị unknown | Khó phát hiện consumer cũ hoặc producer lỗi | Thêm metric/log có kiểm soát, tránh ghi payload nhạy cảm |

## 16. Quan sát và quản lý giá trị chưa biết trong production

Fallback không có nghĩa nên im lặng với mọi giá trị mới. Consumer có thể ghi metric:

- Tên field enum (ví dụ `order.status`).
- Tên consumer version/app build.
- Giá trị unknown đã chuẩn hóa hoặc mã hash nếu giá trị có thể chứa dữ liệu nhạy cảm.
- Tần suất và phiên bản provider nếu trace/context cho phép.
- Hành vi fallback được áp dụng.

Không log toàn bộ payload hoặc thông tin cá nhân chỉ để điều tra enum. Cần giới hạn cardinality của metric: không tạo một time series mới cho mọi chuỗi tùy ý do bên ngoài gửi.

Một dashboard có thể cho biết `PARTIALLY_REFUNDED` xuất hiện ở consumer M14 hay chỉ M15. Nếu thấy giá trị mới đi tới consumer version chưa được hỗ trợ, đội có thể tắt feature flag, chuyển route hoặc thông báo nâng cấp. **Telemetry bổ sung cho contract testing**, không thay thế provider/consumer verification.

## 17. Checklist trước khi mở rộng enum

- [ ] Xác định enum nằm trong **provider response**, **consumer request** hay **message/event**.
- [ ] Xác định enum là closed hay extensible; tài liệu API nói rõ chính sách giá trị chưa biết.
- [ ] Kiểm tra consumer versions đang deployed/released, đặc biệt các mobile versions còn hỗ trợ.
- [ ] Consumer Java/Spring có cơ chế deserialize unknown an toàn (`@JsonEnumDefaultValue`, wrapper hoặc custom deserializer) nếu enum mở.
- [ ] Unknown không bị ánh xạ thành trạng thái đã biết có side effect nguy hiểm.
- [ ] Null, missing, unknown và malformed được phân biệt theo contract.
- [ ] Consumer test dùng ObjectMapper/HTTP codec production để đọc giá trị mới và xác nhận fallback nghiệp vụ.
- [ ] Pact matcher chính xác ở nơi consumer phụ thuộc giá trị cụ thể; matcher kiểu string chỉ dùng khi consumer thật sự chấp nhận enum mở.
- [ ] Provider test xác minh trạng thái mới được serialize đúng trong tình huống phù hợp.
- [ ] Contract/stub được cập nhật và publish theo quy trình version của Pact Broker hoặc Spring Cloud Contract.
- [ ] Provider không phát giá trị mới tới consumer cũ chưa sẵn sàng; có rollout, feature flag hoặc capability policy.
- [ ] Với enum request, consumer chỉ gửi giá trị mới khi provider đích đã hỗ trợ.
- [ ] Có fallback fail-safe cho thao tác quan trọng và metric để quan sát unknown values.
- [ ] Không kết luận an toàn chỉ từ Pact provider verification PASS với một consumer Pact mới nhất.
- [ ] Sau khi hết hỗ trợ consumer cũ, việc loại bỏ giá trị enum được quản lý theo chính sách version/lifecycle rõ ràng.

**Ghi nhớ:** thêm một enum value có thể là thay đổi phá vỡ hợp đồng vì consumer cũ thường giả định tập giá trị đóng. Nếu API muốn cho phép mở rộng, hãy **thiết kế consumer tolerant trước**, phân biệt unknown với null/missing, kiểm thử fallback bằng client/deserializer thật, và dùng Pact/SCC matcher đúng với mức độ phụ thuộc ngữ nghĩa của consumer. Provider chỉ nên phát giá trị mới sau khi các phiên bản consumer thực sự còn hoạt động đã sẵn sàng; nhờ vậy contract evolution có thể diễn ra từng bước mà không làm hỏng các ứng dụng đang sử dụng API.
