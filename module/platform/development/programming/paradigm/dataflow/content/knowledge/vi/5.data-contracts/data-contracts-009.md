# Chuyển đổi schema và kiểm tra hợp đồng đầu vào

Trong lập trình **dataflow**, mỗi nút nhận dữ liệu từ các cạnh đầu vào, biến đổi dữ liệu rồi chuyển kết quả cho nút tiếp theo. Một cạnh chỉ hoạt động đáng tin cậy khi hai phía thống nhất **dữ liệu có cấu trúc gì, trường nào bắt buộc, kiểu và đơn vị đo ra sao, giá trị nào hợp lệ và phải xử lý thế nào nếu hợp đồng bị vi phạm**. Tập quy tắc ấy được gọi là **hợp đồng dữ liệu** (*data contract*).

Trong hệ thống thực tế, nhà cung cấp dữ liệu có thể đổi tên trường, chuyển một số từ chuỗi thành kiểu số, thêm phiên bản schema hoặc gửi sự kiện không hợp lệ. Nếu dữ liệu được truyền thẳng vào các nút nghiệp vụ, lỗi có thể lan qua nhiều nhánh, làm phép ghép sai, dừng cả pipeline hoặc âm thầm tạo kết quả sai. Vì vậy, **chuyển đổi schema và kiểm tra hợp đồng đầu vào** thường được đặt gần ranh giới nơi dữ liệu đi vào một pipeline.

Bài này thuộc chương **Dữ liệu và hợp đồng** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ xây một đường xử lý có phiên bản dữ liệu, xác thực và chuẩn hóa về một schema nội bộ; xem các lựa chọn xử lý lỗi, tiến hóa schema, và hiện thực bằng Java để sau đó có thể gắn vào `CompletableFuture`, Reactive Streams hoặc hệ xử lý phân tán.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **schema**, **data contract**, **kiểm tra cấu trúc**, **chuyển đổi biểu diễn** và **kiểm tra bất biến nghiệp vụ**.
2. Thiết kế một nút chuyển đổi từ nhiều schema nguồn về **một mô hình nội bộ chuẩn** (*canonical model*).
3. Đưa ra chính sách rõ ràng cho trường thiếu, `null`, sai kiểu, sai đơn vị, phiên bản không hỗ trợ, dữ liệu trùng và dữ liệu không hợp lệ.
4. Giải thích các hướng tương thích khi schema thay đổi và cách phát hành thay đổi mà không làm hỏng các consumer đang chạy.
5. Tách dữ liệu được chấp nhận khỏi dữ liệu bị từ chối trong pipeline, đồng thời quan sát được chất lượng đầu vào và kiểm soát tài nguyên.

## 1. Vấn đề thực tế: cùng một ý nghĩa, nhiều schema

Giả sử pipeline nhận sự kiện đặt hàng từ hai phiên bản hệ thống bán hàng.

**Sự kiện phiên bản 1** dùng tên trường kiểu `snake_case`, còn số lượng và đơn giá biểu diễn bằng chuỗi:

```json
{
  "schemaVersion": "1",
  "data": {
    "order_id": "ORD-42",
    "qty": "2",
    "unit_price_vnd": "120000",
    "created_at": "2026-12-06T11:30:00+07:00"
  }
}
```

**Sự kiện phiên bản 2** đổi tên trường và sử dụng kiểu số JSON:

```json
{
  "schemaVersion": "2",
  "data": {
    "orderId": "ORD-43",
    "quantity": 1,
    "unitPriceVnd": 85000,
    "occurredAt": "2026-12-06T04:31:00Z"
  }
}
```

Hai sự kiện đều diễn tả một đơn hàng nhưng **không có cùng schema đầu vào**. Nếu nút tính tiền chỉ đọc `quantity` thì nó sẽ không hiểu `qty`. Nếu lấy chuỗi `"2"` làm số mà không kiểm tra, một lỗi chuyển đổi có thể xảy ra trong lúc xử lý. Nếu bỏ mất múi giờ trong `created_at`, thứ tự sự kiện và các cửa sổ thời gian có thể bị tính sai.

Ta muốn các nút nghiệp vụ chỉ nhận **một kiểu chuẩn**, ví dụ:

```text
OrderEvent(
    orderId: String,
    quantity: int,
    unitPriceVnd: long,
    occurredAt: Instant
)
```

Với phiên bản 1, kết quả có thể là `OrderEvent("ORD-42", 2, 120000, 2026-12-06T04:30:00Z)`. Với phiên bản 2, kết quả là `OrderEvent("ORD-43", 1, 85000, 2026-12-06T04:31:00Z)`. Phần còn lại của pipeline không cần tự nhận biết từng phiên bản nguồn.

### Đồ thị xử lý tại ranh giới

```mermaid
flowchart LR
    A["Nguồn sự kiện v1/v2"] --> B["Giải mã envelope và nhận diện phiên bản"]
    B --> C{"Schema nguồn hợp lệ?"}
    C -->|"Có"| D["Chuyển sang OrderEvent chuẩn"]
    D --> E{"Bất biến nghiệp vụ hợp lệ?"}
    E -->|"Có"| F["Pipeline tính tiền / ghép / lưu"]
    C -->|"Không"| R["Kênh dữ liệu bị từ chối"]
    E -->|"Không"| R
    R --> G["Ghi mã lỗi, đo metrics, xử lý lại có kiểm soát"]
```

Đây là **đồ thị logic**. Các nút có thể cùng chạy trong một tiến trình, thông qua futures hoặc nằm trên những máy khác nhau. Nhánh từ chối cần có đường xử lý hữu hạn và chính sách riêng; không mặc định mọi bản ghi lỗi phải đưa vào một hàng đợi vô hạn.

## 2. Schema khác gì data contract?

**Schema** mô tả hình dạng và kiểu dữ liệu: tên trường, `required`, kiểu số/chuỗi/mảng, cấu trúc lồng nhau và những ràng buộc có thể biểu diễn trong ngôn ngữ schema. **Data contract** rộng hơn: ngoài schema, nó còn thống nhất ý nghĩa và hành vi giữa bên phát với bên nhận.

| Khía cạnh hợp đồng | Ví dụ | Vì sao cần? |
| --- | --- | --- |
| **Cấu trúc** | Có `orderId`, `quantity`, `unitPriceVnd`, `occurredAt` | Tránh lỗi thiếu trường khi nút đọc dữ liệu. |
| **Kiểu dữ liệu** | `quantity` là số nguyên; `occurredAt` là chuỗi ngày giờ có offset | Tránh tự chuyển đổi mơ hồ. |
| **Bất biến** | `quantity > 0`, đơn giá không âm | Ngăn dữ liệu vô nghĩa vào phép tính. |
| **Đơn vị và ý nghĩa** | `unitPriceVnd` tính bằng **đồng**, không phải nghìn đồng | Tránh sai số tài chính dù giá trị vẫn là số. |
| **Phiên bản** | `schemaVersion = "1"` hoặc `"2"` | Chọn đúng bộ giải mã/chuyển đổi. |
| **Tính duy nhất/tương quan** | `orderId` định danh đơn; `eventId` có thể dùng để khử lặp | Ghép nhánh và retry chính xác. |
| **Thời gian** | `occurredAt` là thời điểm xảy ra sự kiện, có múi giờ rõ | Tính cửa sổ sự kiện và thứ tự. |
| **Lỗi và vận hành** | Trả `INVALID_QUANTITY`; gửi bản ghi lỗi vào luồng riêng | Một bản ghi hỏng không nhất thiết làm dừng cả luồng. |
| **Tương thích** | Consumer hỗ trợ v1/v2 trong giai đoạn chuyển đổi | Nâng cấp producer/consumer độc lập hơn. |

Thêm một trường `total` vào JSON chưa nói được nó là **tổng trước hay sau thuế**, tính bằng **đồng hay xu**, hoặc có bao gồm phí giao hàng hay không. Những ý nghĩa này phải được tài liệu hóa và kiểm tra ở mức ứng dụng khi công cụ schema không biểu diễn đủ.

### Ba tầng kiểm tra cần tách biệt

1. **Kiểm tra cấu trúc (*structural validation*):** dữ liệu giải mã được không, phiên bản có hỗ trợ không, trường bắt buộc có mặt không, kiểu có đúng không?
2. **Chuyển đổi biểu diễn (*schema normalization/transformation*):** đổi `order_id` thành `orderId`, chuyển chuỗi số thành số nguyên, chuẩn hóa thời điểm về `Instant`, dựng kiểu nội bộ.
3. **Kiểm tra ngữ nghĩa (*semantic/domain validation*):** `quantity` phải dương, `orderId` đúng định dạng, phép nhân đơn giá × số lượng không tràn, thời gian đáp ứng chính sách nghiệp vụ.

Trong thực tế một số bước có thể thực hiện chung trong một hàm, nhưng **thông báo lỗi và trách nhiệm nên phân biệt**. `"abc"` không phải số nguyên là lỗi biểu diễn; `0` được parse thành số nguyên nhưng không phải số lượng đơn hàng hợp lệ là lỗi nghiệp vụ.

## 3. Mô tả hợp đồng chuẩn có thể kiểm tra

Sau khi chuyển đổi, ta có thể xuất dữ liệu chuẩn thành JSON và kiểm tra bằng một JSON Schema. Ví dụ minh họa theo JSON Schema Draft 2020-12:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "quantity", "unitPriceVnd", "occurredAt"],
  "properties": {
    "orderId": {
      "type": "string",
      "pattern": "^ORD-[0-9]{1,12}$"
    },
    "quantity": { "type": "integer", "minimum": 1, "maximum": 10000 },
    "unitPriceVnd": { "type": "integer", "minimum": 0 },
    "occurredAt": { "type": "string", "format": "date-time" }
  },
  "additionalProperties": false
}
```

Schema này đặt ra một **chính sách chặt** với dữ liệu chuẩn: cấm trường lạ, quy định những trường luôn phải có và loại trừ số lượng âm/0. Trong hệ thực tế, mức chặt với trường lạ cần cân nhắc: có hệ cố ý cho phép mở rộng metadata nhưng vẫn giữ phần dữ liệu nghiệp vụ bắt buộc.

Lưu ý `format: "date-time"` có thể được công cụ xử lý như **annotation** nếu chưa bật kiểm tra định dạng tương ứng theo cấu hình/dialect. Khi thời gian là một ràng buộc bắt buộc, cần dùng validator có hỗ trợ kiểm tra format hoặc parse bằng thư viện thời gian; không chỉ thấy trường `format` trong JSON Schema rồi mặc định đầu vào đã được xác minh.

**Schema không tự chứng minh được tính đúng của phép tính.** Ví dụ, `unitPriceVnd` là số nguyên không âm nhưng `quantity × unitPriceVnd` có thể vượt phạm vi `long`. Chống tràn số, chính sách làm tròn và tính nhất quán giữa các trường phải được kiểm tra ở tầng xử lý thích hợp.

## 4. Thiết kế chuyển đổi schema có kiểm soát

Điểm mấu chốt là **chuẩn hóa về một kiểu nội bộ rõ nghĩa**, rồi cho các nút tiếp theo chỉ làm việc với kiểu đó.

| Dữ liệu nguồn v1 | Dữ liệu nguồn v2 | Dữ liệu chuẩn | Quy tắc chuyển đổi |
| --- | --- | --- | --- |
| `order_id` (string) | `orderId` (string) | `orderId: String` | Chuẩn hóa khoảng trắng theo chính sách và kiểm tra định dạng. |
| `qty` (chuỗi số) | `quantity` (số nguyên JSON) | `quantity: int` | Parse chính xác, kiểm tra kiểu và miền giá trị. |
| `unit_price_vnd` (chuỗi số) | `unitPriceVnd` (số nguyên JSON) | `unitPriceVnd: long` | Giữ nguyên đơn vị **VND**, từ chối giá trị không nguyên/ngoài phạm vi. |
| `created_at` (ISO 8601 có offset) | `occurredAt` (ISO 8601 có offset) | `occurredAt: Instant` | Parse và đổi về thời điểm tuyệt đối theo UTC. |

### Phân biệt chuyển đổi an toàn và chuyển đổi mất thông tin

- `"2"` → `2` là an toàn **khi** chuỗi đúng định dạng số nguyên, nằm trong giới hạn và đơn vị đã rõ.
- `2026-12-06T11:30:00+07:00` → `2026-12-06T04:30:00Z` giữ nguyên **thời điểm tuyệt đối**. Nếu đầu vào chỉ là `2026-12-06 11:30:00` mà không có múi giờ, không được tự gán UTC khi chưa có hợp đồng.
- `"120000.50"` → `120000` bằng cách cắt phần thập phân sẽ **mất tiền**. Nếu hợp đồng quy định đơn vị là VND nguyên, nên từ chối hoặc yêu cầu nguồn cung cấp quy tắc làm tròn rõ ràng.
- Một giá tiền ban đầu tính bằng **nghìn đồng** cần nhân `1000` có kiểm soát; việc đổi tên trường mà không đổi đơn vị sẽ gây sai số quy mô lớn.
- `null`, trường **vắng mặt** và `""` (chuỗi rỗng) có thể mang ba ý nghĩa khác nhau. Không tự biến tất cả thành `0` hoặc một giá trị mặc định tùy tiện.

Trong mô hình *dataflow*, những quy tắc này là **hợp đồng của cạnh nối giữa các nút**. Ví dụ, cạnh `LegacyOrder → Normalize` cho phép bản ghi v1, nhưng cạnh `Normalize → Calculate` chỉ cho phép `OrderEvent` hợp lệ. Nếu một nút phía sau lại phải tự parse `qty`, ranh giới chuẩn hóa đã bị phá vỡ.

### Trường thiếu, trường lạ và giá trị mặc định

Một chính sách đơn giản cho ví dụ đơn hàng:

| Trường hợp | Chính sách minh họa | Lý do |
| --- | --- | --- |
| Thiếu `orderId` hoặc `quantity` | Từ chối bản ghi | Thiếu thông tin bắt buộc. |
| `quantity = null` | Từ chối | Không đồng nhất `null` với số lượng 0. |
| v1 có `qty = "3"` | Chấp nhận và chuyển thành `3` | Có quy tắc chuyển đổi tường minh. |
| v1 có `qty = "3.5"` | Từ chối | Không phải số lượng nguyên hợp lệ. |
| Thêm trường không dùng `campaignId` | Chấp nhận hoặc từ chối theo **hợp đồng từng phiên bản** | Phải nhất quán, đặc biệt khi tính tương thích. |
| `schemaVersion` không hỗ trợ | Đưa vào luồng lỗi phiên bản | Không đoán phiên bản theo tên trường. |

Tránh “sửa cho chạy được” bằng `catch` rồi trả `0`, bởi một giá trị mặc định sai có thể đi qua mọi phép biến đổi mà không còn dấu vết lỗi. Nếu dữ liệu cho phép thiếu trường, phải định nghĩa **vì sao thiếu được**, **giá trị mặc định là gì** và **ai chịu trách nhiệm cấp mặc định đó**.

## 5. Ví dụ Java 17: chuyển v1/v2 thành dữ liệu chuẩn

Ví dụ dưới đây dùng `Map<String, Object>` để minh họa phần **sau khi JSON đã được parse**. Ứng dụng thực tế nên kết hợp một thư viện JSON/schema validator được cấu hình rõ ràng tại đầu vào. Đoạn mã thiết kế đầu ra dưới dạng `Accepted` hoặc `Rejected`, nhờ vậy caller có thể tách luồng bản ghi hỏng khỏi các bản ghi hợp lệ thay vì làm cả pipeline dừng vì một lỗi chuyển đổi.

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;

public class OrderContractDemo {
    record RawEvent(String schemaVersion, Map<String, Object> data) {}
    record OrderEvent(String orderId, int quantity,
                      long unitPriceVnd, Instant occurredAt) {}

    sealed interface Outcome permits Accepted, Rejected {}
    record Accepted(OrderEvent value) implements Outcome {}
    record Rejected(String code, String detail, String version) implements Outcome {}

    static class ContractError extends RuntimeException {
        final String code;
        ContractError(String code, String message) {
            super(message);
            this.code = code;
        }
    }

    static Outcome convert(RawEvent raw) {
        if (raw == null || raw.data() == null) {
            return new Rejected("INVALID_ENVELOPE", "Thiếu data", "unknown");
        }
        try {
            OrderEvent order = switch (raw.schemaVersion() == null
                    ? "" : raw.schemaVersion()) {
                case "1" -> fromV1(raw.data());
                case "2" -> fromV2(raw.data());
                default -> throw new ContractError(
                        "UNSUPPORTED_VERSION", "Phiên bản không hỗ trợ");
            };
            return new Accepted(order);
        } catch (ContractError error) {
            return new Rejected(error.code, error.getMessage(), raw.schemaVersion());
        }
    }

    // v1: số được mã hóa bằng chuỗi.
    static OrderEvent fromV1(Map<String, Object> data) {
        String id = requiredString(data, "order_id");
        int quantity = parseIntString(requiredString(data, "qty"));
        long unitPrice = parseLongString(requiredString(data, "unit_price_vnd"));
        Instant at = parseInstant(requiredString(data, "created_at"));
        return validate(id, quantity, unitPrice, at);
    }

    // v2: số được mã hóa bằng kiểu số nguyên JSON.
    static OrderEvent fromV2(Map<String, Object> data) {
        String id = requiredString(data, "orderId");
        long rawQuantity = requiredInteger(data, "quantity");
        if (rawQuantity > Integer.MAX_VALUE || rawQuantity < Integer.MIN_VALUE) {
            throw new ContractError("INVALID_QUANTITY", "quantity ngoài phạm vi int");
        }
        int quantity = (int) rawQuantity;
        long unitPrice = requiredInteger(data, "unitPriceVnd");
        Instant at = parseInstant(requiredString(data, "occurredAt"));
        return validate(id, quantity, unitPrice, at);
    }

    static String requiredString(Map<String, Object> data, String field) {
        Object value = data.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new ContractError("INVALID_FIELD", "Sai kiểu/thiếu trường " + field);
        }
        return s.trim();
    }

    static long requiredInteger(Map<String, Object> data, String field) {
        Object value = data.get(field);
        // Ví dụ tối giản: parser phải cung cấp Integer hoặc Long.
        if (value instanceof Integer i) return i.longValue();
        if (value instanceof Long l) return l;
        throw new ContractError("INVALID_FIELD", "Cần số nguyên tại " + field);
    }

    static int parseIntString(String value) {
        long parsed = parseLongString(value);
        if (parsed > Integer.MAX_VALUE) {
            throw new ContractError("INVALID_QUANTITY", "Số lượng vượt giới hạn int");
        }
        return (int) parsed;
    }

    static long parseLongString(String value) {
        if (!value.matches("[0-9]{1,18}")) {
            throw new ContractError("INVALID_NUMBER", "Chuỗi không phải số nguyên dương/0");
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException ex) {
            throw new ContractError("INVALID_NUMBER", "Số nguyên ngoài phạm vi long");
        }
    }

    static Instant parseInstant(String value) {
        try {
            return OffsetDateTime.parse(value).toInstant();
        } catch (DateTimeParseException ex) {
            throw new ContractError("INVALID_TIME", "Thời gian cần có offset rõ ràng");
        }
    }

    static OrderEvent validate(String id, int quantity, long unitPrice, Instant at) {
        if (!id.matches("ORD-[0-9]{1,12}")) {
            throw new ContractError("INVALID_ORDER_ID", "orderId không hợp lệ");
        }
        if (quantity < 1 || quantity > 10_000) {
            throw new ContractError("INVALID_QUANTITY", "quantity phải thuộc [1, 10000]");
        }
        if (unitPrice < 0) {
            throw new ContractError("INVALID_PRICE", "unitPriceVnd phải >= 0");
        }
        try {
            Math.multiplyExact((long) quantity, unitPrice);
        } catch (ArithmeticException ex) {
            throw new ContractError("INVALID_TOTAL", "Thành tiền tràn số long");
        }
        return new OrderEvent(id, quantity, unitPrice, at);
    }

    public static void main(String[] args) {
        List<RawEvent> events = List.of(
            new RawEvent("1", Map.of(
                "order_id", "ORD-42", "qty", "2",
                "unit_price_vnd", "120000",
                "created_at", "2026-12-06T11:30:00+07:00")),
            new RawEvent("2", Map.of(
                "orderId", "ORD-43", "quantity", 1,
                "unitPriceVnd", 85000L,
                "occurredAt", "2026-12-06T04:31:00Z")),
            new RawEvent("1", Map.of(
                "order_id", "ORD-44", "qty", "0",
                "unit_price_vnd", "120000",
                "created_at", "2026-12-06T11:32:00+07:00")),
            new RawEvent("3", Map.of())
        );

        for (RawEvent raw : events) {
            Outcome result = convert(raw);
            if (result instanceof Accepted ok) {
                OrderEvent order = ok.value();
                long total = Math.multiplyExact(
                        (long) order.quantity(), order.unitPriceVnd());
                System.out.printf("ACCEPT %s totalVnd=%d at=%s%n",
                        order.orderId(), total, order.occurredAt());
            } else if (result instanceof Rejected bad) {
                System.out.printf("REJECT version=%s code=%s%n",
                        bad.version(), bad.code());
            }
        }
    }
}
```

Kết quả kỳ vọng:

```text
ACCEPT ORD-42 totalVnd=240000 at=2026-12-06T04:30:00Z
ACCEPT ORD-43 totalVnd=85000 at=2026-12-06T04:31:00Z
REJECT version=1 code=INVALID_QUANTITY
REJECT version=3 code=UNSUPPORTED_VERSION
```

Ví dụ cố tình chỉ chấp nhận `Integer` hoặc `Long` ở schema v2 để làm rõ sự khác nhau giữa **số nguyên JSON** và **chuỗi số**. Tùy thư viện giải mã thực tế, JSON number có thể trở thành `BigInteger` hoặc kiểu số khác; adapter phải hỗ trợ kiểu parser đã chọn, nhưng vẫn **từ chối giá trị thập phân hoặc phép ép kiểu mất dữ liệu**. Đoạn mã kiểm tra phạm vi `int` trước khi ép kiểu, nhờ vậy một số lượng quá lớn được trả về dưới dạng `Rejected` với mã `INVALID_QUANTITY`.

Trong mã trên, `Rejected` mang **mã lỗi và thông điệp ngắn**, còn `Accepted` mang kiểu chuẩn đã kiểm tra. Chúng ta **không đưa nguyên payload nhạy cảm vào log**. Khi triển khai thực tế, giới hạn độ dài trường chuỗi, kích cỡ event và độ sâu JSON cũng cần được kiểm tra ngay tại biên để tránh chiếm bộ nhớ hoặc CPU do đầu vào bất thường.

## 6. Kiểm tra hợp đồng ở đâu trong pipeline?

Một quy tắc thiết kế hữu ích là **kiểm tra càng gần điểm giao giữa bên không tin cậy và phần logic nghiệp vụ càng tốt**, rồi bảo đảm những nút downstream không phải lặp lại toàn bộ kiểm tra định dạng.

```mermaid
flowchart TD
    P["Producer / hệ thống bên ngoài"] --> E["Envelope + schemaVersion"]
    E --> V["Validate theo schema nguồn"]
    V --> T["Transform v1/v2 → OrderEvent"]
    T --> D["Validate bất biến và đơn vị"]
    D -->|"Accepted<OrderEvent>"| B["Business nodes"]
    D -->|"Rejected"| Q["Quarantine / DLQ / trả lỗi"]
    V -->|"Rejected"| Q
    B --> J["Join / tính toán / sink"]
```

Đối với dữ liệu phân tán, nên xác định **phạm vi bảo đảm** của từng giai đoạn:

- **Producer:** gửi đúng schema đã công bố; duy trì `schemaVersion` và ý nghĩa trường.
- **Consumer biên:** xác thực cấu trúc của phiên bản tương ứng; chuyển đổi thành canonical model; từ chối trường không hợp lệ.
- **Nút nghiệp vụ:** xử lý giá trị đã được xác minh, nhưng vẫn kiểm tra những bất biến phát sinh từ nhiều bản ghi hoặc trạng thái hiện tại, chẳng hạn tính duy nhất của `orderId`.
- **Sink:** bảo vệ tác dụng phụ, bảo đảm giao nhận/ghi phù hợp và xử lý retry idempotent nếu cần.

**Validation tại đầu vào không thay thế mọi kiểm tra ở downstream.** Chẳng hạn hai sự kiện riêng lẻ đều đúng schema nhưng khi join theo `orderId` có thể ghép sai phiên bản, hoặc tổng cộng vượt phạm vi dữ liệu. Mỗi nút nên kiểm tra những điều kiện mà chính nó hiểu và chịu trách nhiệm.

### Lỗi trong dataflow: bản ghi sai không nhất thiết phải làm sập cả luồng

Có hai dạng tín hiệu lỗi khác nhau cần tách biệt:

1. **Lỗi dữ liệu dự kiến:** bản ghi thiếu trường, sai phiên bản hoặc vi phạm ràng buộc. Có thể biểu diễn thành `Rejected`, định tuyến sang nhánh xử lý lỗi và tiếp tục các bản ghi khác.
2. **Lỗi hệ thống:** ngắt kết nối, lỗi bộ nhớ, hỏng serializer, dịch vụ không sẵn sàng. Những lỗi này có thể cần retry có giới hạn, fail pipeline hoặc thông báo vận hành.

Trong Reactive Streams, `onError` là **tín hiệu kết thúc một subscription**, vì vậy ném ngoại lệ cho mọi bản ghi xấu có thể khiến cả luồng ngừng. Nếu muốn xử lý lỗi ở cấp từng bản ghi, các operator có thể chuyển mỗi phần tử thành một kiểu kết quả như `Accepted/Rejected` hoặc xử lý nhánh lỗi theo hỗ trợ của thư viện. Cần tách **quyết định nghiệp vụ về bản ghi** khỏi **lỗi terminal của stream**.

## 7. Tiến hóa schema và tương thích phiên bản

Khi hệ thống được triển khai độc lập, không thể giả định producer và consumer nâng cấp cùng lúc. **Schema evolution** là quá trình điều chỉnh hợp đồng qua các phiên bản mà vẫn quản lý được dữ liệu cũ, dữ liệu mới và các consumer hiện hữu.

### Định nghĩa hướng tương thích

| Thuật ngữ | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **Backward compatible** | Consumer **mới** đọc được dữ liệu từ producer **cũ** không? | Consumer v2 vẫn đọc được sự kiện v1. |
| **Forward compatible** | Consumer **cũ** đọc được dữ liệu từ producer **mới** không? | Consumer v1 bỏ qua trường mới tùy chọn do producer v2 thêm. |
| **Full compatible** | Đọc được theo **cả hai chiều** không? | Cùng có khả năng xử lý thay đổi ở cả hai hướng theo hợp đồng cụ thể. |
| **Breaking change** | Một nhóm consumer/producer hợp lệ trước đây giờ không thể phối hợp đúng không? | Đổi `unitPriceVnd` từ số nguyên đồng sang số thập phân nghìn đồng mà không thông báo. |

**Tương thích không thể chỉ đánh giá bằng tên trường.** Một phép đổi tên `qty` → `quantity` có thể là breaking change với consumer chỉ hiểu `qty`, dù ý nghĩa dữ liệu không đổi. Ngay cả việc thêm trường cũng có thể làm hỏng consumer áp dụng `additionalProperties: false`. Ngược lại, thêm trường tùy chọn thường thuận lợi hơn khi các bên đã thống nhất chính sách cho trường không biết trước.

### Chiến lược nâng cấp an toàn

Một quy trình có thể áp dụng khi đổi từ v1 sang v2:

1. **Công bố v2** và làm rõ thay đổi: tên, kiểu, đơn vị, nullability, ý nghĩa và ràng buộc.
2. **Bổ sung adapter v2** ở phía consumer, đồng thời giữ khả năng đọc v1 trong giai đoạn chuyển tiếp.
3. **Kiểm thử hợp đồng** với sự kiện v1/v2 hợp lệ và sai, cả trường thiếu, sai kiểu, sai định dạng thời gian, giá trị vượt giới hạn.
4. **Quan sát lưu lượng theo phiên bản** và tỷ lệ `Rejected`; thử nghiệm trước với một phần traffic hoặc môi trường staging.
5. **Chuyển producer** sang v2 theo kế hoạch; tiếp tục phục vụ các consumer cần v1 nếu còn nghĩa vụ tương thích.
6. **Chỉ bỏ hỗ trợ v1** khi đã xác nhận không còn nguồn gửi v1 và không cần đọc lại dữ liệu v1 được lưu trữ, hoặc có cơ chế migrate/replay đã kiểm chứng.

Việc giữ `schemaVersion` trong envelope giúp chọn adapter **theo hợp đồng công khai**. Suy phiên bản bằng cách dò xem có `qty` hay `quantity` dễ gây nhầm khi sự kiện thiếu trường, có cả hai trường hoặc nhận bản ghi lỗi.

## 8. Schema registry và hợp đồng trên cạnh

Trong hệ thống nhiều producer/consumer, một **schema registry** hoặc kho quản lý hợp đồng có thể lưu định nghĩa schema, phiên bản và quy tắc kiểm tra tương thích. Nhưng registry **không tự động đảm bảo** mọi hợp đồng nghiệp vụ đúng: chẳng hạn trường `amount` có kiểu integer nhưng không nêu đơn vị tiền sẽ vẫn gây lỗi logic.

Một cạnh dataflow hữu ích để review có thể được mô tả như sau:

```text
Edge: validateOrder -> calculateTotal
Type: OrderEvent
Version: canonical-v1 (schema nội bộ)
Required: orderId, quantity, unitPriceVnd, occurredAt
Invariants: 1 <= quantity <= 10000; unitPriceVnd >= 0
Units: unitPriceVnd = VND nguyên
Time: occurredAt = Instant (đã giữ offset gốc khi quy đổi)
Failure: không đưa Rejected vào cạnh này
Ordering: không đảm bảo toàn cục; dùng orderId khi cần ghép
```

Đây là **ví dụ tài liệu hóa hợp đồng**, không phải cấu hình bắt buộc của framework. Nó giúp người phát triển biết chính xác giá trị nào được quyền đi qua cạnh, thay vì suy đoán từ tên biến trong code.

## 9. Hợp đồng đầu vào và hệ thống bất đồng bộ

Các API bất đồng bộ đưa thêm câu hỏi về **thứ tự hoàn tất**, **lỗi**, **tài nguyên** và **tương quan giữa các bản ghi**.

### Dùng `CompletableFuture` cho một sự kiện

Một future phù hợp để biểu diễn một phép chuyển đổi hoặc một yêu cầu bất đồng bộ có một kết quả:

```java
CompletableFuture<OrderContractDemo.Outcome> checked = rawFuture
        .thenApply(OrderContractDemo::convert);

CompletableFuture<Void> processed = checked.thenAccept(result -> {
    if (result instanceof OrderContractDemo.Accepted ok) {
        // Đưa OrderEvent đã xác thực vào bước tiếp theo.
        System.out.println("Accepted: " + ok.value().orderId());
    } else if (result instanceof OrderContractDemo.Rejected bad) {
        // Ghi mã lỗi hoặc định tuyến vào kênh xử lý dữ liệu lỗi.
        System.out.println("Rejected: " + bad.code());
    }
});
```

Trong ví dụ, `rawFuture` là `CompletableFuture<RawEvent>` nhận từ phía gọi; đoạn mã giả định nó đã được tạo. `thenApply` không tự tạo một stream nhiều phần tử. Nếu `rawFuture` hoặc phép xử lý lỗi hệ thống hoàn thành thất bại, future downstream vẫn có thể hoàn thành lỗi; `Accepted/Rejected` chỉ biểu diễn các **lỗi hợp đồng đã được dự kiến và chuyển thành dữ liệu**.

### Luồng nhiều sự kiện và backpressure

Với Reactive Streams, một `Publisher<RawEvent>` có thể phát nhiều phần tử, được map qua bước `convert` thành `Outcome`, rồi định tuyến theo `Accepted`/`Rejected` bằng các toán tử của thư viện. Cần xác định:

- **Nơi lưu bản ghi lỗi:** dead-letter queue (*DLQ*), kho cách ly, hoặc trả lỗi cho producer. Nếu nhánh lỗi bị nghẽn thì sẽ làm gì?
- **Ordering:** kết quả của hai bản ghi có thể đến khác thứ tự nếu validate/chuyển đổi được thực hiện bất đồng bộ. Nếu join theo `orderId`, phải có khóa tương quan.
- **Backpressure:** nếu producer phát 2.000 sự kiện/giây nhưng validator chỉ xử lý 1.500, backlog có thể tăng khoảng 500 sự kiện/giây nếu không được điều tiết hoặc giới hạn. Khi đó 60 giây tạo thêm khoảng **30.000 sự kiện chờ** trong giả định tốc độ ổn định.
- **Replay và deduplication:** gửi lại sự kiện vì lỗi mạng có thể tạo bản ghi trùng. Kiểm tra schema không thay thế định danh sự kiện, idempotency hoặc đảm bảo giao nhận.
- **Timeout và chính sách retry:** dữ liệu sai hợp đồng thường **không thể tự trở nên hợp lệ nhờ retry nguyên trạng**. Retry thích hợp hơn với lỗi tạm thời hoặc khi producer đã sửa dữ liệu theo quy trình rõ ràng.

Một nguyên tắc quan trọng là **đường lỗi cũng cần hợp đồng và giới hạn tài nguyên**. Định tuyến mọi sự kiện bị từ chối vào một queue không giới hạn chỉ chuyển sự cố từ đường chính sang đường lỗi.

## 10. Quan sát chất lượng hợp đồng đầu vào

Validation tốt phải cung cấp dữ liệu vận hành để phát hiện schema drift và lỗi triển khai. Có thể theo dõi:

| Chỉ số | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `events_received_total{version}` | Tổng bản ghi nhận theo phiên bản | Theo dõi tiến độ chuyển v1 → v2. |
| `events_rejected_total{version,reason}` | Số bản ghi lỗi theo mã lý do | Cảnh báo khi tỷ lệ lỗi tăng đột ngột. |
| `validation_duration_seconds` | Độ trễ kiểm tra và chuyển đổi | Theo dõi chi phí CPU, parse và nút thắt. |
| `invalid_queue_depth` | Số bản ghi chờ xử lý ở nhánh lỗi | Phát hiện DLQ/quarantine bị quá tải. |
| `schema_unknown_version_total` | Bản ghi từ phiên bản chưa hỗ trợ | Phát hiện producer triển khai quá sớm. |

Tỷ lệ lỗi có thể tính gần đúng theo một cửa sổ quan sát:

\[
\text{rejectionRate} = \frac{\text{số bản ghi bị từ chối}}{\text{tổng bản ghi đã kiểm tra}}
\]

Tránh đưa `orderId`, email, toàn bộ payload hoặc message tùy ý thành **nhãn metrics**: cardinality có thể tăng không kiểm soát, đồng thời có rủi ro lộ dữ liệu. Ưu tiên mã lỗi hữu hạn (`MISSING_FIELD`, `INVALID_NUMBER`, `UNSUPPORTED_VERSION`), phiên bản đã chuẩn hóa và tên nguồn trong phạm vi kiểm soát. Payload cần điều tra nên được lưu trong nơi có quyền truy cập và chính sách thời hạn lưu phù hợp.

## 11. Những bẫy thường gặp

| Bẫy | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đổi tên trường nhưng không kiểm tra đơn vị | Tính ra số hợp kiểu nhưng sai nghĩa | Tài liệu hóa đơn vị, kiểm thử bằng giá trị có đơn vị rõ. |
| Dùng `parseInt` rồi cho mọi lỗi thành `0` | Bản ghi lỗi lọt vào pipeline | Từ chối với mã lỗi; chỉ default khi hợp đồng cho phép. |
| Coi trường thiếu và `null` giống nhau | Mất ý nghĩa của trạng thái chưa biết | Định nghĩa riêng quy tắc nullable/optional. |
| Tự đoán phiên bản từ tên trường | Dễ chọn nhầm adapter khi dữ liệu hỏng | Dùng `schemaVersion`/schema ID tường minh. |
| Tự ép `double` sang `long` cho tiền | Mất phần lẻ hoặc sai làm tròn | Dùng đơn vị nguyên hoặc decimal có quy tắc chính xác. |
| Tin rằng schema validator kiểm tra mọi nghiệp vụ | Lọt lỗi logic liên bản ghi, tràn số | Bổ sung kiểm tra bất biến và hợp đồng tại từng nút cần thiết. |
| Dùng `onError` cho mọi bản ghi xấu | Kết thúc toàn bộ subscription | Biểu diễn lỗi dự kiến thành dữ liệu `Rejected`. |
| Không giới hạn nhánh dữ liệu lỗi | Khi schema drift, DLQ tăng vô hạn | Giới hạn sức chứa, cảnh báo, chính sách xử lý quá tải. |
| Bỏ hỗ trợ phiên bản cũ quá sớm | Replay hoặc producer cũ bị hỏng | Kiểm tra lưu lượng thực tế và nhu cầu đọc dữ liệu lịch sử. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Producer gửi `{"qty":"3"}` theo schema v1. Bên nhận dùng canonical model có `quantity: int`. Đây là kiểm tra hay chuyển đổi nào?

**Đáp án:** Trước tiên phải xác minh `qty` là một chuỗi số hợp lệ theo hợp đồng v1, sau đó **chuyển kiểu** sang số nguyên và kiểm tra `quantity > 0`. Chỉ đổi tên trường là chưa đủ.

**Câu 2.** `created_at = "2026-12-06 11:30:00"` không chứa múi giờ. Có thể mặc định coi là UTC khi chuyển sang `Instant` không?

**Đáp án:** **Không**, trừ khi hợp đồng nguồn quy định rõ thời gian không có offset luôn ở UTC. Nếu không có quy tắc này, chuyển đổi sẽ tạo ra một thời điểm có thể sai.

**Câu 3.** Consumer v2 đọc được dữ liệu v1, nhưng consumer v1 không hiểu trường bắt buộc mới ở v2. Hướng tương thích nào đạt được?

**Đáp án:** Có **backward compatibility** (consumer mới đọc dữ liệu cũ), chưa có **forward compatibility** (consumer cũ chưa đọc được dữ liệu mới).

**Câu 4.** Một bản ghi có `quantity=2`, `unitPriceVnd=-500`. JSON parse được và kiểu đúng. Bản ghi đã đủ hợp lệ chưa?

**Đáp án:** **Chưa.** Đây là vi phạm bất biến nghiệp vụ `unitPriceVnd >= 0`. Parse đúng kiểu không đồng nghĩa dữ liệu có nghĩa hợp lệ.

**Câu 5.** Trong pipeline Reactive Streams, có 1 bản ghi sai hợp đồng giữa 10.000 bản ghi tốt. Nếu muốn xử lý tiếp các bản ghi tốt, nên cân nhắc gì?

**Đáp án:** Biểu diễn lỗi đã biết ở cấp bản ghi thành `Rejected` và định tuyến sang nhánh lỗi thích hợp. Không mặc định ném lỗi terminal `onError` cho một vi phạm dữ liệu dự kiến, bởi subscription có thể kết thúc.

**Câu 6.** Validator nhận 2.000 sự kiện/giây nhưng chỉ xử lý 1.500 sự kiện/giây; producer không giảm tốc và queue không giới hạn. Sau một phút backlog tăng xấp xỉ bao nhiêu?

**Đáp án:** `(2000 - 1500) × 60 = 30000` sự kiện. Cần điều tiết nguồn, giới hạn buffer, tăng năng lực hoặc có chính sách quá tải rõ ràng.

## Ghi nhớ

- **Schema** xác định cấu trúc và kiểu; **data contract** còn quy định ý nghĩa, đơn vị, phiên bản, bất biến và xử lý vi phạm.
- **Chuyển đổi schema** nên có quy tắc tường minh từ từng phiên bản nguồn về **một canonical model** để các nút nghiệp vụ chỉ xử lý dữ liệu đã chuẩn hóa.
- **Kiểm tra cấu trúc, chuyển đổi biểu diễn và kiểm tra nghiệp vụ** xử lý ba loại vấn đề khác nhau, dù có thể cùng nằm trong một adapter.
- **Một bản ghi bị từ chối** cần đường xử lý riêng có giới hạn tài nguyên; lỗi hợp đồng dự kiến không nhất thiết phải chấm dứt cả luồng.
- **Tiến hóa schema** đòi hỏi đánh giá tương thích theo hướng producer/consumer, kiểm thử và quan sát dữ liệu thực tế trước khi bỏ hỗ trợ phiên bản cũ.
- **Backpressure, idempotency và quan sát hệ thống** là phần không thể thiếu khi việc xác thực/chuyển đổi diễn ra trên pipeline bất đồng bộ hoặc phân tán.

Khi thiết kế một cạnh dataflow, hãy hỏi **phía nhận có thể tin điều gì về một token ở cạnh này**. Nếu câu trả lời gồm kiểu, đơn vị, bất biến và chính sách lỗi rõ ràng, đồ thị sẽ dễ ghép luồng, lập lịch, kiểm thử và thay đổi phiên bản hơn rất nhiều.
