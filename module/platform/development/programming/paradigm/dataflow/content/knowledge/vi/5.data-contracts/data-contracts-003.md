# Schema, trường bắt buộc và giá trị mặc định trong Dataflow

Trong lập trình **dataflow**, các tác vụ và toán tử được nối thành đồ thị phụ thuộc. Mỗi cổng dữ liệu là một ranh giới giao tiếp: tác vụ phía trước phát kết quả và tác vụ phía sau tiêu thụ kết quả theo một **hợp đồng dữ liệu (data contract)**. Nếu hai bên hiểu khác nhau về cấu trúc, tính bắt buộc hoặc giá trị mặc định, dữ liệu có thể đi qua nhiều bước mà vẫn sai ngữ nghĩa.

Bài học thuộc chương **Dữ liệu và hợp đồng** của module **DATAFLOW_PROGRAMMING**. Những nguyên tắc này dùng khi thiết kế pipeline, ghép luồng, lập lịch theo phụ thuộc, xử lý phân tán và hiện thực bằng `CompletableFuture` hoặc Reactive Streams. Chủ đề trọng tâm là **schema, trường bắt buộc và giá trị mặc định**: ba khái niệm quyết định một thông điệp có hợp lệ không, có thể đi tiếp không và khi thiếu thông tin thì hệ thống phải làm gì.

## 1. Hợp đồng dữ liệu điều khiển điều gì trong đồ thị?

Xét một pipeline xử lý sự kiện đơn hàng:

```mermaid
flowchart LR
    S["Order Producer"] -->|"OrderCreatedV1"| V["Validate contract"]
    V -->|"ValidatedOrder"| N["Normalize defaults"]
    N -->|"NormalizedOrder"| P["Price"]
    N -->|"NormalizedOrder"| R["Risk"]
    P -->|"PriceResult"| J["Join theo orderId"]
    R -->|"RiskResult"| J
    J -->|"Decision"| W["Persist"]
    V -.->|"ValidationError"| E["Error channel / quarantine"]
```

`Order Producer` và `Validate contract` phải thống nhất thông điệp `OrderCreatedV1` gồm những trường nào, kiểu gì, trường nào bắt buộc. `Normalize defaults` chỉ được bổ sung những giá trị mặc định có ý nghĩa nghiệp vụ đã được thống nhất. Nếu event bị từ chối, pipeline cần chính sách báo lỗi rõ ràng, thay vì để event sai tiếp tục đến bước tính tiền.

Một hợp đồng thường bao gồm:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Cấu trúc | Đối tượng có những trường nào, có lồng nhau không? | `order.orderId`, `order.quantity` |
| Kiểu dữ liệu | Trường nhận string, integer, array hay object? | `quantity: integer` |
| Tính bắt buộc | Trường có thể vắng mặt không? | `currency` bắt buộc |
| Tính nullable | Trường được phép mang `null` không? | `note` có thể là `null` |
| Ràng buộc giá trị | Miền giá trị hoặc quan hệ giữa các trường? | `quantity >= 1` |
| Giá trị mặc định | Khi trường không xuất hiện, dùng gì và ở bước nào? | `channel = "unknown"` |
| Ý nghĩa nghiệp vụ | Đơn vị, múi giờ, danh tính, quy ước là gì? | `unitPriceMinor` là số nguyên theo đơn vị tiền nhỏ nhất |
| Phiên bản | Producer và consumer dùng schema nào? | `OrderCreatedV1` |
| Xử lý lỗi | Sai hợp đồng thì chặn, sửa có kiểm soát hay chuyển luồng lỗi? | `ValidationError` với `eventId` |

**Schema** thường mô tả cấu trúc, kiểu và một phần ràng buộc. **Data contract** rộng hơn schema: còn có ngữ nghĩa, chính sách tương thích, cách xử lý lỗi và trách nhiệm vận hành của producer/consumer.

Một schema có thể xác thực `amount: number` nhưng không tự trả lời số tiền đó là VND, USD hay cent. Hai bên thống nhất kiểu nhưng khác **đơn vị** vẫn có thể gây sai số tiền.

## 2. Schema là gì và được kiểm tra ở đâu?

Schema là mô tả có cấu trúc về dữ liệu hợp lệ. Tùy hệ thống, nó có thể được biểu diễn bằng JSON Schema, Avro, Protobuf, kiểu Java/TypeScript, hoặc một định nghĩa hợp đồng riêng.

Một schema có thể chỉ ra:

- Tên các field và cấu trúc lồng nhau.
- Kiểu giá trị: string, number/integer, boolean, object, array, enum.
- Trường bắt buộc, khả năng nhận `null` và giới hạn giá trị.
- Ràng buộc quan hệ giữa các trường, nếu ngôn ngữ schema cho phép.
- Mô tả, ví dụ và chú thích giá trị mặc định.
- Cách nhận diện hoặc phân biệt các phiên bản thông điệp.

Có ít nhất ba điểm thường thực hiện kiểm tra:

1. **Producer trước khi phát:** chặn thông điệp sai từ đầu, giảm chi phí downstream.
2. **Consumer tại ranh giới nhận:** tự bảo vệ khỏi nguồn cũ, nguồn lỗi, dữ liệu hỏng và thay đổi không tương thích.
3. **Tại điểm chuyển đổi quan trọng:** kiểm tra đầu ra của phép biến đổi khi đổi định dạng, đổi đơn vị hoặc ghép nhiều luồng.

Một chương trình được kiểm tra kiểu tại thời điểm biên dịch vẫn có thể nhận JSON không hợp lệ lúc chạy. Ngược lại, JSON hợp lệ theo schema vẫn có thể sai nghiệp vụ: chẳng hạn `currency = "VND"` nhưng giá đã được đổi từ USD mà không cập nhật metadata.

### Sơ đồ trách nhiệm

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as Transport/Broker
    participant C as Consumer
    participant D as Downstream
    P->>P: Tạo event và kiểm tra schema
    P->>B: Phát event kèm schema version
    B->>C: Chuyển event
    C->>C: Giải mã, validate, normalize
    alt Hợp lệ
        C->>D: Phát dữ liệu chuẩn hóa
    else Không hợp lệ
        C->>C: Ghi lỗi, phân tuyến lỗi / cách ly
    end
```

Producer kiểm tra hợp đồng không có nghĩa consumer được bỏ kiểm tra. Trong pipeline phân tán, sự kiện có thể tồn tại lâu hơn bản triển khai đang tạo ra nó và được tiêu thụ lại sau khi phần mềm đã đổi phiên bản.

## 3. Bốn trạng thái phải phân biệt: thiếu, null, rỗng và giá trị hợp lệ

Giả sử thông điệp chứa trường `channel` (nguồn đặt hàng). Các payload sau có ý nghĩa khác nhau:

```json
{}                         // Không có trường channel
{"channel": null}          // Có trường channel nhưng giá trị null
{"channel": ""}            // Có trường channel, chuỗi rỗng
{"channel": "mobile"}      // Có trường channel và có giá trị
```

*Bốn dòng trên là các ví dụ độc lập theo cú pháp minh họa, không phải một tài liệu JSON hợp lệ duy nhất vì có chú thích `//`.*

| Trạng thái | Cách nhận diện | Ý nghĩa có thể gán |
| --- | --- | --- |
| **Missing / absent** | Field không tồn tại trong object | Producer không gửi thông tin; có thể áp dụng default |
| **Present null** | Field tồn tại và có giá trị JSON `null` | Producer chủ động biểu diễn “chưa có / không xác định / xóa giá trị”, tùy contract |
| **Present empty** | `""`, `[]` hoặc `{}` | Có dữ liệu nhưng rỗng; có thể hợp lệ hoặc không |
| **Present value** | Có giá trị đúng kiểu | Dùng giá trị thật nếu thỏa các ràng buộc |

Một số lớp deserialize làm mất khác biệt này. Ví dụ, nếu hai payload `{}` và `{"channel":null}` đều được map vào Java record có `String channel` thì kết quả có thể là `channel == null` trong cả hai trường hợp. Muốn xử lý khác nhau cần kiểm tra **sự hiện diện của field trước khi deserialize**, hoặc dùng kiểu/metadata giữ được thông tin hiện diện.

### Required và nullable là hai chiều khác nhau

- **Required:** field **phải có mặt** trong thông điệp.
- **Nullable:** field **được phép mang `null`**.
- **Default:** quy tắc cung cấp giá trị thay thế khi một trường bị thiếu (hoặc trong một số API khi gặp `null`), cần chỉ rõ điều kiện áp dụng.

| Required? | Nullable? | Thiếu field | Field = `null` |
| --- | --- | --- | --- |
| Có | Không | Không hợp lệ | Không hợp lệ |
| Có | Có | Không hợp lệ | Hợp lệ về mặt cấu trúc |
| Không | Không | Hợp lệ về mặt cấu trúc | Không hợp lệ |
| Không | Có | Hợp lệ về mặt cấu trúc | Hợp lệ về mặt cấu trúc |

Một schema cho phép một trạng thái **không có nghĩa** tất cả giá trị trong trạng thái đó có ý nghĩa nghiệp vụ. Chẳng hạn trường `note` có thể nullable, nhưng trường `currency` bắt buộc và không nullable để không bao giờ phải đoán đơn vị tiền.

## 4. Ví dụ hợp đồng đầy đủ bằng JSON Schema

Ta định nghĩa sự kiện tạo đơn hàng phiên bản 1 với các yêu cầu:

- `eventId`, `schemaVersion`, `occurredAt` và `order` bắt buộc.
- Đơn hàng cần `orderId`, `quantity`, `unitPriceMinor`, `currency` và `fulfillment`.
- `quantity` là số nguyên lớn hơn hoặc bằng 1; `unitPriceMinor` là số nguyên không âm.
- `currency` chỉ nhận `VND` hoặc `USD`, không có default.
- `channel` tùy chọn, không nullable, có **default được đề xuất** là `unknown`.
- `note` tùy chọn và nullable.
- Nếu `fulfillment = "DELIVERY"` thì `shippingAddress` bắt buộc.
- Ví dụ từ chối field lạ để phát hiện lỗi tên trường và thay đổi cấu trúc ngoài dự kiến.

JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.org/schemas/order-created-v1.json",
  "title": "OrderCreatedV1",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventId", "schemaVersion", "occurredAt", "order"],
  "properties": {
    "eventId": {
      "type": "string",
      "minLength": 1
    },
    "schemaVersion": {
      "const": 1
    },
    "occurredAt": {
      "type": "string",
      "format": "date-time"
    },
    "order": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "orderId",
        "quantity",
        "unitPriceMinor",
        "currency",
        "fulfillment"
      ],
      "properties": {
        "orderId": {
          "type": "string",
          "minLength": 1
        },
        "quantity": {
          "type": "integer",
          "minimum": 1
        },
        "unitPriceMinor": {
          "type": "integer",
          "minimum": 0
        },
        "currency": {
          "type": "string",
          "enum": ["VND", "USD"]
        },
        "fulfillment": {
          "type": "string",
          "enum": ["PICKUP", "DELIVERY"]
        },
        "shippingAddress": {
          "type": "string",
          "minLength": 1
        },
        "channel": {
          "type": "string",
          "enum": ["web", "mobile", "unknown"],
          "default": "unknown"
        },
        "note": {
          "type": ["string", "null"]
        }
      },
      "allOf": [
        {
          "if": {
            "properties": {
              "fulfillment": { "const": "DELIVERY" }
            },
            "required": ["fulfillment"]
          },
          "then": {
            "required": ["shippingAddress"]
          }
        }
      ]
    }
  }
}
```

Đối tượng `order` có `required` riêng vì `required` chỉ áp dụng các thuộc tính **trực tiếp** của object đang được kiểm tra. Việc khai báo `order` bắt buộc ở cấp ngoài **không** tự làm `order.currency` bắt buộc. Tương tự, `type: ["string", "null"]` cho phép `note` hiện diện với giá trị `null`, nhưng không làm nó thành trường bắt buộc.

### Payload hợp lệ

```json
{
  "eventId": "evt-1001",
  "schemaVersion": 1,
  "occurredAt": "2026-12-06T09:30:00Z",
  "order": {
    "orderId": "A42",
    "quantity": 3,
    "unitPriceMinor": 1500,
    "currency": "VND",
    "fulfillment": "DELIVERY",
    "shippingAddress": "12 Nguyen Hue, District 1"
  }
}
```

Payload này **hợp lệ theo các ràng buộc nêu trên** dù thiếu `channel`, vì `channel` không nằm trong danh sách `required`. Tuy nhiên, bước kiểm tra JSON Schema thông thường **không tự thêm** `"channel": "unknown"` vào object. Muốn downstream luôn nhìn thấy một chuỗi, ứng dụng cần có bước **normalize** rõ ràng.

Trong JSON Schema, keyword `default` là **annotation** theo đặc tả; nó không bắt buộc validator phải ghi giá trị vào dữ liệu. Một số thư viện hỗ trợ chế độ tự bổ sung default, nhưng đó là **hành vi riêng của thư viện** và cần được bật, kiểm chứng, ghi vào hợp đồng.

Ngoài ra, `format: "date-time"` có thể chỉ được coi là annotation tùy validator/cấu hình. Nếu muốn bắt buộc xác thực cú pháp và múi giờ theo định dạng thời gian, cần dùng trình xác thực có hỗ trợ kiểm tra `format` hoặc thêm kiểm tra thời gian riêng.

### Một số payload không hợp lệ

| Thay đổi payload | Lý do không hợp lệ |
| --- | --- |
| Bỏ `order.currency` | Thiếu field nằm trong `required` của `order` |
| Gửi `"currency": null` | Kiểu không khớp `string` |
| Gửi `"quantity": 0` | Vi phạm `minimum: 1` |
| Gửi `"quantity": "3"` | Sai kiểu: string thay vì integer |
| Gửi `"channel": null` | `channel` không nullable |
| Gửi `"channel": ""` | Không nằm trong enum |
| Đặt `fulfillment: "DELIVERY"` và bỏ `shippingAddress` | Vi phạm quan hệ `if/then` |
| Gửi `order.qty` thay cho `order.quantity` | Thiếu `quantity` và phát sinh field lạ |

Một giá trị **có mặt** nhưng không hợp lệ thường phải được xử lý như lỗi dữ liệu; đừng âm thầm thay bằng default và coi như dữ liệu đã đúng.

## 5. Giá trị mặc định phải được thiết kế theo ngữ nghĩa

Một giá trị mặc định hợp lý trả lời được câu hỏi: “**Nếu producer cũ không gửi trường này, giá trị nào vẫn đúng và không gây hậu quả sai?**”

Ví dụ `channel = "unknown"` có thể chấp nhận được nếu mục đích chỉ là thống kê nguồn đặt hàng. Nhưng `currency = "VND"` có thể gây sai số tiền khi producer phục vụ nhiều thị trường; `riskApproved = true` có thể biến thiếu dữ liệu thành quyết định cho phép rủi ro.

### Những default tương đối an toàn và rủi ro

| Trường | Default cân nhắc | Nhận xét |
| --- | --- | --- |
| `channel` | `"unknown"` | Thể hiện trung thực chưa biết nguồn |
| `note` | Thiếu hoặc `null` | Không nên tự tạo nội dung |
| `traceFlags` | Một tập rỗng nếu đó là ngữ nghĩa contract | Phù hợp nếu “không có cờ” là trạng thái đúng |
| `quantity` | **Không mặc định** | Thiếu số lượng là dữ liệu đơn hàng không hợp lệ |
| `currency` | **Không mặc định** trong hệ nhiều tiền tệ | Sai đơn vị dẫn đến sai giá trị |
| `unitPriceMinor` | **Không mặc định về 0** | Có thể biến sai dữ liệu thành đơn miễn phí |
| `approved` | **Không mặc định thành `true`** | Có thể bỏ qua bước xét duyệt |
| `occurredAt` | Không tự lấy thời điểm hiện tại để thay thời điểm sự kiện | Dẫn đến sai phân tích thời gian và thứ tự |
| `eventId`, `orderId` | Không bịa ID khi thiếu | Có thể làm hỏng join, deduplication hoặc idempotency |

Có thể phân biệt hai loại default:

- **Default biểu diễn:** giá trị cho một trường bổ sung không thiết yếu, ví dụ `channel="unknown"`.
- **Default nghiệp vụ:** quy tắc có chủ đích như `retryLimit=3` cho một tác vụ; cần được phiên bản hóa và đánh giá khi thay đổi.

Dùng default để “cứu” dữ liệu bị lỗi cần rất thận trọng. Nếu producer gửi `"channel": "moblie"` do gõ sai, dùng `"unknown"` thay thế sẽ giấu lỗi tích hợp. Trường hợp đó nên bị từ chối hoặc đưa vào cơ chế sửa lỗi có quan sát.

### Thiếu trường khác với null có chủ đích

Một nguyên tắc thường hữu ích là:

```text
Nếu field không xuất hiện:
    Nếu hợp đồng cho phép thiếu và có default -> dùng default
    Nếu hợp đồng cho phép thiếu nhưng không có default -> giữ trạng thái thiếu
    Nếu required -> báo lỗi
Nếu field xuất hiện:
    Nếu null được phép -> giữ null
    Nếu giá trị hợp lệ -> giữ nguyên
    Nếu null/sai kiểu/sai miền giá trị -> báo lỗi
```

Tuy nhiên, **JSON Merge Patch** và một số giao thức cập nhật riêng dùng `null` với ý nghĩa xóa field. Khi xử lý cập nhật, phải đọc contract của **loại thông điệp đó** thay vì áp một quy tắc chung cho mọi event.

## 6. Nên áp dụng default ở bước nào trong pipeline?

Có ba vị trí hay gặp:

1. **Writer/producer:** điền trường trước khi phát. Consumer nhận payload đã rõ ràng; nhưng producer cũ vẫn có thể không gửi field.
2. **Reader/consumer:** khi đọc event từ phiên bản cũ, chuyển trường thiếu thành giá trị theo contract hiện hành.
3. **Adapter/normalizer:** một node riêng kiểm tra, áp dụng default và phát kiểu nội bộ đã chuẩn hóa; downstream không cần lặp quy tắc.

Với pipeline có nhiều consumer, **adapter/normalizer có version** giúp quy tắc nhất quán:

```mermaid
flowchart LR
    A["Event V1"] --> V["Validate V1"]
    V --> N["Normalize V1"]
    N -->|"NormalizedOrder"| P["Pricing"]
    N -->|"NormalizedOrder"| R["Risk"]
    V -.->|"Invalid event"| D["Quarantine"]
```

Sau node `Normalize`, ta có thể đặt invariant:

> Mỗi `NormalizedOrder` luôn có `orderId`, `quantity >= 1`, `unitPriceMinor >= 0`, `currency` hợp lệ và `channel` thuộc `web`, `mobile` hoặc `unknown`.

Đây là một **hợp đồng mạnh hơn** hợp đồng nhận dữ liệu đầu vào: event nguồn có thể thiếu `channel`, nhưng bản chuẩn hóa phải luôn có giá trị của trường đó.

Nên lưu metadata đủ để truy vết default đã áp dụng: chẳng hạn `sourceSchemaVersion`, `normalizationVersion` và một metric đếm event thiếu `channel`. Nếu default ảnh hưởng audit hoặc kết quả nghiệp vụ, có thể cần ghi nguồn gốc giá trị thay vì làm mất thông tin thiếu ban đầu.

## 7. Ví dụ Java 17: phân biệt field thiếu và null trước khi chạy task

Ta minh họa bằng `Map<String,Object>`, không phụ thuộc thư viện JSON bên ngoài, để thấy vì sao kiểm tra sự **hiện diện** của field quan trọng. Trong ứng dụng thật, hãy chạy JSON Schema validator ở ranh giới nhận trước khi map sang kiểu miền, và dùng parser xác thực kiểu số chính xác.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SchemaContractExample {
    record Order(
        String id,
        int quantity,
        long unitPriceMinor,
        String currency,
        String channel
    ) {}

    record Quote(String orderId, long totalMinor, String currency) {}

    static String requiredString(Object value, String field) {
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException(
                field + " must be a non-blank string"
            );
        }
        return s;
    }

    static Order normalize(Map<String, Object> input) {
        String id = requiredString(input.get("orderId"), "orderId");

        Object rawQuantity = input.get("quantity");
        if (!(rawQuantity instanceof Integer quantity) || quantity < 1) {
            throw new IllegalArgumentException(
                "quantity must be an integer >= 1"
            );
        }

        Object rawPrice = input.get("unitPriceMinor");
        if (!(rawPrice instanceof Long price) || price < 0) {
            throw new IllegalArgumentException(
                "unitPriceMinor must be a long >= 0"
            );
        }

        String currency = requiredString(
            input.get("currency"), "currency"
        );
        if (!Set.of("VND", "USD").contains(currency)) {
            throw new IllegalArgumentException("Unsupported currency");
        }

        // Chỉ dùng default khi field thực sự KHÔNG có trong input.
        String channel = input.containsKey("channel")
            ? requiredString(input.get("channel"), "channel")
            : "unknown";

        if (!Set.of("web", "mobile", "unknown").contains(channel)) {
            throw new IllegalArgumentException("Unsupported channel");
        }

        return new Order(id, quantity, price, currency, channel);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Map<String, Object> event = new HashMap<>();
            event.put("orderId", "A42");
            event.put("quantity", 3);
            event.put("unitPriceMinor", 1500L);
            event.put("currency", "VND");
            // channel bị thiếu -> normalize thành "unknown".

            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> normalize(event), pool
                );

            CompletableFuture<Quote> quote = validated.thenApply(
                order -> new Quote(
                    order.id(),
                    Math.multiplyExact(
                        order.unitPriceMinor(), order.quantity()
                    ),
                    order.currency()
                )
            );

            System.out.println(validated.join());
            System.out.println(quote.join());

            // Field hiện diện với null phải bị từ chối.
            event.put("channel", null);
            try {
                normalize(event);
            } catch (IllegalArgumentException ex) {
                System.out.println("Invalid: " + ex.getMessage());
            }
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả mẫu:

```text
Order[id=A42, quantity=3, unitPriceMinor=1500, currency=VND, channel=unknown]
Quote[orderId=A42, totalMinor=4500, currency=VND]
Invalid: channel must be a non-blank string
```

Ở ví dụ này, kiểu số được kiểm tra theo dạng Java đã **chủ động** đưa vào `Map` (`Integer` cho `quantity`, `Long` cho `unitPriceMinor`). Khi sử dụng JSON thực, các thư viện có thể giải mã số thành các kiểu khác nhau; nên dùng schema validator và bộ chuyển đổi số có kiểm tra khoảng giá trị, tính nguyên, tràn số, thay vì ép `Number.longValue()` một cách mù quáng.

### Các điểm cần học từ mã

- `containsKey("channel")` tách **missing** khỏi **present null**; gọi `get` đơn thuần không làm được điều này.
- `requiredString` từ chối `null`, chuỗi rỗng và chuỗi chỉ có khoảng trắng.
- Không có default cho `quantity`, `currency` hay `unitPriceMinor`.
- `CompletableFuture` tạo phụ thuộc: bước tính tiền chỉ chạy khi chuẩn hóa thành công.
- `Math.multiplyExact` giúp phát hiện tràn số khi tính `totalMinor`.
- `event` ở ví dụ được chỉnh sửa **sau khi** `validated.join()` hoàn tất. Với hệ thống đồng thời, không nên sửa `Map` đang được một tác vụ khác sử dụng; hãy dùng dữ liệu bất biến hoặc snapshot trước khi chuyển giao.

**Giới hạn ví dụ:** đây là code minh họa chuẩn hóa một phần field, không thay thế việc kiểm tra toàn bộ JSON Schema (cấu trúc event, `fulfillment`, `shippingAddress`, `schemaVersion`, `occurredAt`) hay nghiệp vụ chuyên sâu.

## 8. Khi dùng Reactive Streams: schema là hợp đồng trên từng phần tử

Trong `Flow.Publisher<OrderEvent>`, schema có thể nằm ở kiểu `OrderEvent` hoặc bên trong payload JSON/Avro/Protobuf của mỗi event. Backpressure chỉ điều tiết **số phần tử**, không chứng minh các phần tử hợp lệ về dữ liệu.

Một node xử lý luồng có thể tổ chức:

```text
onNext(rawEvent)
  -> validate schema
      -> hợp lệ: normalize -> publish(NormalizedOrder)
      -> không hợp lệ: publish(ValidationError) vào side channel
  -> request(1) khi sẵn sàng nhận tiếp theo quy tắc tải
```

Đối với luồng liên tục, việc một event sai schema nên làm gì phải được quy định:

| Cách xử lý | Kết quả | Khi nào dùng? |
| --- | --- | --- |
| Phát `onError` terminal | Kết thúc subscription hiện tại | Lỗi cấu hình, hỏng protocol hoặc không thể tiếp tục an toàn |
| Chuyển event vào error channel | Luồng các event hợp lệ tiếp tục | Sự kiện lẻ sai dữ liệu và có cơ chế cách ly |
| Drop có metric/log | Bỏ event, tiếp tục | Chỉ khi nghiệp vụ cho phép mất dữ liệu |
| Retry có giới hạn | Thử lại xử lý event | Lỗi tạm thời; sai schema thường không tự hết khi retry |
| Dừng nguồn / backpressure | Giảm nhịp nhận để xử lý tình trạng quá tải | Consumer hoặc hệ thống kiểm tra bị chậm |

Trong Reactive Streams, `onError` và `onComplete` là **terminal signal của subscription**. Nếu mỗi sự kiện không hợp lệ đều phát `onError`, cả luồng có thể dừng sau một event. Với các trường hợp cần xử lý tiếp, thường phải biểu diễn lỗi dữ liệu thành một **kết quả/side output** riêng.

### Ví dụ biểu diễn kết quả kiểm tra mà không giấu lỗi

```java
sealed interface ValidationResult
    permits Valid, Invalid {}

record Valid(NormalizedOrder value)
    implements ValidationResult {}

record Invalid(String eventId, String reason)
    implements ValidationResult {}

record NormalizedOrder(
    String orderId,
    int quantity,
    String currency,
    String channel
) {}
```

Một actor nhận event có thể phát `Valid` sang cổng chính và `Invalid` sang cổng cách ly. Hai kiểu kết quả này giúp bộ lập lịch hoặc downstream biết sự kiện nào được xử lý tiếp, đồng thời bảo toàn khả năng quan sát của luồng lỗi.

**Điểm quan trọng:** việc phân tuyến lỗi không tự động đồng nghĩa event đã được ack/commit với message broker. Nếu event được phát lại sau crash, cần xác định cơ chế deduplication và trạng thái đã xử lý.

## 9. Schema evolution: thêm trường bắt buộc và default khi nâng phiên bản

Pipeline thường có nhiều producer/consumer triển khai không đồng thời. Có thể có producer V1 vẫn phát event cũ trong khi consumer V2 đã triển khai, hoặc event V1 nằm trong broker và được đọc lại sau nhiều ngày.

### 9.1. Ba khái niệm tương thích

- **Backward compatibility:** consumer mới có thể đọc dữ liệu do producer cũ ghi.
- **Forward compatibility:** consumer cũ có thể đọc dữ liệu do producer mới ghi.
- **Full compatibility:** cả hai chiều được bảo đảm theo những quy tắc đã xác định.

Đó là cách mô tả ý tưởng chung; các schema registry/framework có thể có định nghĩa, chế độ kiểm tra và phạm vi version cụ thể khác nhau.

### 9.2. Từ V1 sang V2

Giả sử V1 chỉ có các trường bắt buộc `orderId` và `quantity`:

```json
{
  "orderId": "A42",
  "quantity": 3
}
```

V2 cần thêm thông tin nguồn đặt hàng. Có ít nhất hai hướng:

**Phương án A — thêm field tùy chọn có default rõ ràng:**

```json
{
  "orderId": "A42",
  "quantity": 3,
  "channel": "mobile"
}
```

Consumer V2 có thể đọc V1 và dùng `channel="unknown"` khi field không xuất hiện. Tuy nhiên, **consumer V1 có thể từ chối field mới** nếu nó dùng schema `additionalProperties: false` hoặc deserialize nghiêm ngặt. Vì vậy, “thêm field tùy chọn” không tự động đảm bảo tương thích hai chiều.

**Phương án B — thêm field bắt buộc mà không có default:**

```json
{
  "orderId": "A42",
  "quantity": 3,
  "channel": "mobile"
}
```

Nếu consumer V2 yêu cầu `channel` và từ chối V1 thiếu field, replay dữ liệu cũ sẽ thất bại. Đây là thay đổi phá vỡ **backward compatibility**, trừ khi có adapter hoặc logic bổ sung.

### 9.3. Ma trận thay đổi cần rà soát

| Thay đổi từ V1 sang V2 | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Thêm field tùy chọn | Consumer cũ có thể từ chối field lạ | Kiểm tra cả hai chiều, cấu hình field lạ hoặc adapter |
| Thêm field bắt buộc | Consumer mới không đọc event cũ | Có default an toàn trong reader, hoặc migrate dữ liệu |
| Đổi tên field | Consumer cũ không nhận đúng tên | Dual-read/dual-write, alias nếu format hỗ trợ |
| Đổi `integer` thành `string` | Lỗi kiểu và có thể đổi ngữ nghĩa | Phiên bản mới và chuyển đổi tường minh |
| Siết `minimum` / thu hẹp enum | Dữ liệu cũ có thể bị từ chối | Kiểm tra dữ liệu lịch sử trước khi triển khai |
| Nới enum / thêm giá trị | Consumer cũ có thể không xử lý giá trị mới | Unknown fallback có chủ đích hoặc phiên bản mới |
| Đổi default | Cùng payload cũ cho kết quả khác | Version hóa normalization rule và kiểm tra hành vi |
| Đổi đơn vị tiền/thời gian | Sai nghiệp vụ dù kiểu vẫn giống | Đổi tên/kiểu, adapter và kiểm tra đơn vị |

Nếu một field chuyển từ tùy chọn sang bắt buộc, cần xem xét **dữ liệu đang tồn tại** chứ không chỉ kiểm tra event mới. Một producer được cập nhật hôm nay không làm các thông điệp lịch sử tự có thêm dữ liệu.

## 10. “Default” không có cùng ngữ nghĩa ở mọi schema technology

Đây là điểm hay gây nhầm lẫn khi dùng nhiều serializer trong một hệ thống:

| Công nghệ | Cách hiểu cần nhớ |
| --- | --- |
| **JSON Schema** | `default` chủ yếu là annotation; validator chuẩn không bị yêu cầu tự sửa instance |
| **Apache Avro** | Default của field trong **reader schema** được dùng để đọc dữ liệu do **writer schema** không có field tương ứng theo quy tắc schema resolution |
| **Protocol Buffers proto3** | Scalar không theo dõi presence ở chế độ implicit có giá trị đọc mặc định theo kiểu; dùng `optional` hoặc dạng có presence khi cần phân biệt không được gửi với giá trị mặc định |
| **Java record / DTO** | Khái niệm required/default thường do constructor, validator và mapper quy định; Java record tự nó không bảo đảm JSON field có mặt |

Không nên lấy cách một thư viện xử lý default rồi áp sang thư viện khác.

### 10.1. Avro: default phục vụ schema resolution

Ví dụ một **reader schema** có field mới:

```json
{
  "type": "record",
  "name": "Order",
  "fields": [
    { "name": "orderId", "type": "string" },
    { "name": "channel", "type": "string", "default": "unknown" }
  ]
}
```

Nếu dữ liệu được ghi bằng writer schema cũ chỉ có `orderId`, reader sử dụng default `channel="unknown"` theo quy tắc resolution. **Điều này không có nghĩa** producer dùng writer schema mới được tự ý bỏ `channel` khi ghi record. Quy tắc về field có mặt khi ghi và quy tắc đọc dữ liệu lịch sử là hai vấn đề khác nhau.

### 10.2. Protobuf: default kiểu và presence

Ví dụ:

```proto
syntax = "proto3";

message OrderEvent {
  string order_id = 1;
  int32 quantity = 2;
  optional string channel = 3;
}
```

Trong proto3, scalar thông thường có giá trị đọc mặc định theo kiểu (ví dụ số 0, chuỗi rỗng). Với field `optional` như `channel`, API được sinh có thể cho biết **presence** (đã đặt field hay chưa), nhờ đó phân biệt “không gửi” với “gửi chuỗi rỗng”. Protobuf không cho khai báo tùy ý default `"unknown"` như một giá trị mặc định scalar trong cú pháp proto3; ứng dụng phải tự áp quy tắc nghiệp vụ này.

### 10.3. JSON Schema và Avro không thể hoán đổi chỉ vì cùng có field default

- Trong JSON Schema, `default` không bắt buộc validator tạo dữ liệu.
- Trong Avro, default có vai trò cụ thể trong đọc dữ liệu khác phiên bản.
- Trong Protobuf, **presence** và **implicit scalar defaults** là các cơ chế cần phân biệt.

Nếu hệ thống chuyển event từ JSON sang Avro hoặc Protobuf, hãy viết test đối với **missing**, **explicit null** nếu format hỗ trợ, **giá trị bằng default** và **event V1 cũ**. Adapter phải ghi rõ giá trị nào được suy ra và giá trị nào có thật trong payload nguồn.

## 11. Khi ghép nhiều luồng: schema đúng vẫn chưa đủ

Một node `Join` nhận `PriceResultV1` và `RiskResultV1`:

```yaml
# Quy ước hợp đồng minh họa; không phải cú pháp chung của mọi engine
node: JoinDecision
inputs:
  price:
    schema: PriceResultV1
    required: true
    correlationKey: orderId
  risk:
    schema: RiskResultV1
    required: true
    correlationKey: orderId
join:
  rule: all-required
  timeout: 5s
outputs:
  decision:
    schema: DecisionV1
onInvalidInput: quarantine
onTimeout: fail-order
```

Ở đây `required: true` có **hai cấp nghĩa khác nhau**, cần tách biệt:

1. **Field bắt buộc trong schema:** ví dụ mọi `PriceResultV1` phải có `orderId`.
2. **Cổng bắt buộc của nút:** `Join` cần cả `price` và `risk` của cùng đơn mới phát kết quả.

Không có schema nào tự bảo đảm hai token đến từ cùng `orderId`. Nếu có `price(A42)` và `risk(B51)`, cả hai có thể hợp lệ về kiểu nhưng **không được ghép**. Default `orderId` hay `riskApproved` để buộc join chạy là lựa chọn sai vì làm mất ý nghĩa nghiệp vụ.

### Schema ảnh hưởng đến backpressure thế nào?

Giả sử consumer phải tra cứu metadata để biết phiên bản schema. Nếu registry phản hồi chậm, node validation có thể tiêu thụ chậm hơn nguồn:

```text
Producer 1000 event/s
    |
    v
[bounded queue]
    |
    v
Schema decode + validate 600 event/s
    |
    v
Normalize + downstream
```

Nếu tốc độ không đổi và không có điều tiết, backlog tăng khoảng `400 event/s`. Schema validation không phải backpressure; cần **bounded queue**, demand, giới hạn concurrency và caching metadata phù hợp. Khi một schema không biết hoặc không tương thích, lỗi decode cần được phân loại khác với sự kiện nghiệp vụ không hợp lệ.

Ở hệ phân tán, việc “event đã được nhận” khác “event đã được xác thực”, “event đã được lưu vào sink” và “event đã được ack”. Chính sách replay cần gắn với ranh giới mà hệ thống muốn bảo đảm.

## 12. Chiến lược kiểm thử hợp đồng

Kiểm thử theo mẫu **hợp lệ** là cần thiết nhưng chưa đủ. Nên lập ma trận dữ liệu cho mỗi field:

| Trường hợp | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Trường bắt buộc bị thiếu | Bỏ `currency` | Reject kèm đường dẫn lỗi |
| Trường bắt buộc là null | `currency=null` | Reject nếu không nullable |
| Trường tùy chọn bị thiếu | Bỏ `channel` | Validate pass; normalize thành `unknown` |
| Trường tùy chọn là null | `channel=null` | Reject nếu không nullable |
| Giá trị rỗng | `channel=""` | Reject nếu enum không cho phép |
| Sai kiểu | `quantity="3"` | Không tự ép kiểu trừ khi contract quy định |
| Giá trị ngoài miền | `quantity=-1` | Reject |
| Sai quan hệ giữa field | `DELIVERY` không có `shippingAddress` | Reject |
| Event V1 lịch sử | Không có field mới của V2 | Consumer V2 đọc được nếu cam kết backward compatibility |
| Field lạ | `quanitity` gõ sai | Reject theo `additionalProperties=false` |
| Khóa tương quan sai | `price(A42)` với `risk(B51)` | Join không ghép |
| Replay cùng eventId | Event gửi lại sau crash | Sink bảo đảm idempotency theo chính sách |

### Consumer-driven contract tests

Khi nhiều đội sở hữu producer và consumer, consumer có thể công bố các giả định quan trọng: tên field, enum được hỗ trợ, cách default, kiểu sự kiện, và các phiên bản đọc được. Pipeline CI có thể chạy test xác nhận thay đổi schema của producer không phá vỡ consumer trước khi rollout.

Với schema registry hoặc kho hợp đồng, nên lưu:

- **Schema ID và version** ứng với mỗi loại sự kiện.
- **Mã nguồn/commit** tạo schema và quy tắc normalize.
- **Ma trận producer/consumer compatibility** theo phiên bản đã kiểm tra.
- **Payload mẫu** cho missing, null, giá trị hợp lệ và sự kiện lỗi.
- **Chính sách rollout và rollback**: consumer mới thường được triển khai trước khi producer phát định dạng mới, nếu cần hỗ trợ cả hai phiên bản.

### Quan sát vận hành

Theo dõi tỷ lệ event bị từ chối theo `schemaVersion`, field thường sai, số lần áp dụng default, tỷ lệ event từ producer cũ, số lần parse/decode thất bại, độ trễ validation, queue depth và số event trong kênh cách ly. Kèm `eventId` hoặc trace ID để truy ngược tới producer; đừng log payload nhạy cảm không cần thiết.

## 13. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ `required` đồng nghĩa không nullable | Field có mặt nhưng `null` vẫn có thể được schema cho phép | Viết riêng quy tắc presence và nullability |
| Nghĩ JSON Schema `default` tự thêm field | Consumer nhận thiếu dữ liệu dù validate pass | Normalize tường minh và kiểm chứng |
| Dùng default cho mọi field thiếu | Che lỗi và tạo dữ liệu nghiệp vụ giả | Chỉ default khi có lý do an toàn rõ |
| Dùng `null` giống missing trong mọi protocol | Làm sai ý nghĩa xóa/không xác định | Giữ thông tin presence |
| Đổi default mà không nâng version | Cùng event cũ cho kết quả khác | Version hóa logic normalize |
| Thêm field “tùy chọn” và khẳng định full compatibility | Consumer cũ có thể chặn field lạ | Kiểm thử cả hai chiều |
| Chỉ dùng kiểm tra kiểu tĩnh | Không chặn JSON sai lúc chạy | Validate ở ranh giới runtime |
| Tự ép `"3"` thành số 3 | Che lỗi producer và mất khả năng truy vết | Từ chối hoặc dùng adapter có ghi rõ |
| Bỏ qua khóa join vì mọi token đều đúng schema | Ghép đơn hàng sai | Kiểm tra khóa tương quan |
| Retry vô hạn một event sai schema | Tắc nghẽn pipeline | Cách ly event lỗi, retry theo loại lỗi |
| Coi demand là đã xử lý bền vững | Có thể mất hoặc trùng event khi crash | Tách demand, processing, commit và ack |

## 14. Bài tập thực hành

### Bài 1 — Required và nullable

Schema:

```json
{
  "type": "object",
  "required": ["id", "reason"],
  "properties": {
    "id": {"type": "string"},
    "reason": {"type": ["string", "null"]},
    "priority": {"type": "integer", "default": 1}
  }
}
```

Hỏi ba payload sau có hợp lệ về mặt cấu trúc không?

- `{"id":"A1","reason":null}`
- `{"id":"A1"}`
- `{"id":"A1","reason":"ok","priority":null}`

**Gợi ý đáp án:** Payload 1 hợp lệ vì `reason` bắt buộc nhưng cho `null`. Payload 2 không hợp lệ vì thiếu `reason`. Payload 3 không hợp lệ vì `priority` chỉ nhận integer; có default không làm `null` hợp lệ.

### Bài 2 — Default đúng hay sai?

Một producer mới thêm `approved` cho quy trình xét duyệt. Consumer cũ không có field này. Có nên đặt `approved=true` làm default để không lỗi?

**Gợi ý đáp án:** Không nên. Thiếu quyết định xét duyệt không tương đương phê duyệt. Nên yêu cầu field bắt buộc, hoặc dùng trạng thái `PENDING/UNKNOWN` và tuyến kiểm duyệt rõ ràng.

### Bài 3 — Khi default không được áp dụng

JSON Schema cho `channel` có `"default":"unknown"`. Sau khi validator trả `valid=true`, chương trình đọc `channel` vẫn nhận `null` do field bị thiếu. Validator có sai không?

**Gợi ý đáp án:** Không nhất thiết. Theo đặc tả JSON Schema, `default` là annotation, validator không bị yêu cầu sửa instance. Cần bước normalize (hoặc một tính năng riêng của validator được cấu hình và kiểm thử).

### Bài 4 — Thêm field làm consumer cũ lỗi

Consumer V1 sử dụng `additionalProperties:false`. Producer V2 thêm `channel` nhưng không đổi các field cũ. Consumer V1 có chắc tiếp tục xử lý được không?

**Gợi ý đáp án:** Không. Vì consumer V1 có thể từ chối `channel` là field lạ. Cần kiểm tra forward compatibility hoặc có phiên bản/adapter thích hợp.

### Bài 5 — Chọn ranh giới lỗi trong Reactive Streams

Một luồng có 10.000 event, chỉ một event có `quantity=-2`. Nếu toàn bộ luồng phải tiếp tục, có nên gọi `subscriber.onError(...)` cho một event sai đó không?

**Gợi ý đáp án:** Thông thường không. `onError` là terminal signal của subscription. Nên biểu diễn lỗi kiểm tra thành kết quả hoặc side output, cách ly event và tiếp tục theo contract; chỉ kết thúc subscription khi thực sự có lỗi không thể tiếp tục.

### Bài 6 — Phát lại sự kiện

Worker đã ghi event `evt-1001` vào database nhưng crash trước khi gửi ack. Broker phát lại. Schema hợp lệ và default đúng có ngăn ghi trùng không?

**Gợi ý đáp án:** Không. Schema kiểm tra dữ liệu; chống ghi trùng cần idempotency key hoặc cơ chế transaction/commit phù hợp với sink và chính sách replay.

## 15. Checklist thiết kế hợp đồng cho một cổng dữ liệu

Trước khi nối hai node bằng một edge, hãy kiểm tra:

1. **Danh tính:** sự kiện có tên, loại, `schemaVersion` và khóa tương quan rõ ràng?
2. **Cấu trúc:** các trường lồng nhau, kiểu dữ liệu, đơn vị và enum đã được định nghĩa?
3. **Bắt buộc/nullable:** schema phân biệt field thiếu với field hiện diện có `null`?
4. **Default:** chỉ áp dụng cho trường nào, khi thiếu hay khi `null`, ở producer hay consumer?
5. **Ràng buộc nghiệp vụ:** có điều kiện liên trường hoặc phụ thuộc vào trạng thái khác?
6. **Tương thích phiên bản:** consumer hiện tại và consumer cũ có đọc được dữ liệu cần hỗ trợ?
7. **Lỗi:** event sai schema sẽ đi đâu, ai theo dõi, ai sửa, có được retry không?
8. **Vận hành:** validation có làm chậm pipeline, cần caching schema và backpressure thế nào?
9. **Ghép luồng:** schema có khóa/metadata đủ để join đúng token, kể cả khi đến lệch thứ tự?
10. **Kiểm thử:** đã có case missing, null, empty, sai kiểu, schema version cũ và replay?

## Kết luận

**Schema** xác định cấu trúc và ràng buộc của dữ liệu đi qua các cổng trong đồ thị; **trường bắt buộc** xác định thông tin nào phải có; **giá trị mặc định** xác định cách bổ sung thông tin thiếu theo một quy tắc được chấp thuận. Ba yếu tố chỉ an toàn khi phân biệt rõ **missing, null, empty và invalid** và khi producer, adapter, consumer thống nhất thời điểm áp dụng default.

Trong `DATAFLOW_PROGRAMMING`, hợp đồng dữ liệu phải được kiểm tra ở ranh giới pipeline, được phiên bản hóa khi tiến hóa schema và được quan sát khi xử lý luồng bất đồng bộ hoặc phân tán. `CompletableFuture` và Reactive Streams có thể tổ chức việc thực thi và backpressure, nhưng **không tự bảo đảm schema, nullability, default hoặc tương thích dữ liệu**. Những bảo đảm đó cần được thiết kế, kiểm thử và triển khai một cách tường minh.
