# Thống nhất biểu diễn JSON giữa Python và Java cho Decimal hoặc BigDecimal, múi giờ, null và trường bị bỏ qua

> **Trọng tâm bài học:** Thiết kế và kiểm chứng một hợp đồng JSON giữ chính xác số tiền, thời điểm và ý nghĩa cập nhật khi trao đổi giữa Python và Java/Spring. **Nguyên tắc cốt lõi:** Quy định biểu diễn trên đường truyền một cách tường minh, giữ riêng trạng thái thiếu trường với `null`, rồi dùng cùng fixture để kiểm tra hai phía.

## Mục tiêu học tập

- Thiết kế quy tắc JSON cho tiền scale 2 và thời điểm UTC mili giây, kèm miền giá trị và hành vi từ chối.
- Chuyển đổi qua lại giữa chuỗi JSON với `Decimal`/`BigDecimal` và `datetime`/`Instant` mà không đi qua số thực nhị phân.
- Phân biệt và áp dụng đúng ba trạng thái của `note`: thiếu trường, `null` và chuỗi rỗng.
- Kiểm chứng vòng trao đổi Python → Java → Python bằng fixture cục bộ và phát hiện mất scale, sai múi giờ hoặc mất cờ hiện diện.
- Đặt validation, xử lý lỗi và thao tác cập nhật ở đúng ranh giới ứng dụng, không phụ thuộc mặc định serializer.

Một ứng dụng Python và một dịch vụ Spring có thể cùng đọc được JSON nhưng vẫn hiểu dữ liệu khác nhau. Tổng tiền có thể mất chữ số khi đi qua `float` hoặc `double`; hai thời điểm cùng một lúc có thể được xuất với hai độ lệch giờ khác nhau; một yêu cầu cập nhật có thể vô tình xóa ghi chú vì không phân biệt `null` với trường không được gửi.

Bài học này xây dựng một hợp đồng JSON nhỏ, có bộ chuyển đổi và fixture cục bộ cho cả hai phía. Mục tiêu không phải làm JSON giống cấu trúc đối tượng trong một ngôn ngữ, mà là giữ nguyên ý nghĩa khi dữ liệu đi qua Python, Java, Spring, cơ sở dữ liệu và quay trở lại.

## 1. Chốt hợp đồng ở ranh giới dịch vụ

JSON chỉ có object, array, string, number, boolean và `null`. Nó không định nghĩa kiểu Decimal, BigDecimal, ngày giờ hay một giá trị riêng mang nghĩa “không gửi trường này”. Vì vậy phải thống nhất cả **kiểu trên đường truyền**, **miền giá trị**, **quy tắc chuẩn hóa** và **ngữ nghĩa cập nhật**.

Ví dụ xuyên suốt là payload cập nhật hóa đơn bằng `PATCH /invoices/{id}`. Đây là quy ước PATCH riêng của API với `Content-Type: application/json`, không mặc nhiên tuyên bố là JSON Merge Patch hay JSON Patch.

```json
{
  "total": "123456789012.34",
  "occurredAt": "2026-04-15T08:20:30.120Z",
  "note": null
}
```

Các dữ liệu trên hoàn toàn là fixture học tập, không kết nối hệ thống thật. Hợp đồng của payload như sau:

| Trường | Kiểu JSON khi có giá trị | Miền giá trị và ý nghĩa |
| --- | --- | --- |
| `total` | string | Số tiền không âm, tối đa 12 chữ số phần nguyên, đúng 2 chữ số phần thập phân. Không phân tách hàng nghìn, không ký hiệu tiền tệ, không số mũ. |
| `occurredAt` | string | Một thời điểm UTC, năm từ 0001 đến 9999, đúng dạng `YYYY-MM-DDTHH:mm:ss.SSSZ`. Không nhận giây nhuận và không tự làm tròn phần nhỏ hơn mili giây. |
| `note` | string hoặc `null` | Chuỗi là nội dung cần đặt; `null` là yêu cầu xóa nội dung ghi chú. Chuỗi rỗng vẫn là một chuỗi, không tự đổi thành `null`. |

Cả ba trường đều có thể không xuất hiện trong PATCH. Trường bị bỏ qua có nghĩa **giữ nguyên giá trị đang có**. `total: null` và `occurredAt: null` không hợp lệ. Object rỗng `{}` được chấp nhận như một cập nhật không thay đổi gì. API này từ chối trường lạ để phát hiện lỗi gõ tên, từ chối tên khóa lặp lại và không nhận nội dung thừa sau object JSON.

Không cần mọi API đều chọn cùng quy ước. Điều quan trọng là phía gửi, phía nhận, tài liệu và bài kiểm thử cùng chọn một quy ước. Hợp đồng phản hồi đọc hóa đơn phải được mô tả riêng; không nên suy từ “PATCH được thiếu trường” thành “response cũng tùy ý thiếu trường”.

## 2. Decimal và BigDecimal: bảo toàn giá trị lẫn scale

### 2.1. Vì sao chọn chuỗi thay vì JSON number?

Bản thân cú pháp JSON number không bắt buộc dùng số thực nhị phân. Java có thể đọc số thập phân thành `BigDecimal`, Python có thể dùng `json.loads(raw, parse_float=Decimal)`. Tuy nhiên, một consumer trung gian có thể đọc cùng token thành `double`, `float` hoặc kiểu Number của JavaScript. Khi đó hợp đồng không còn kiểm soát được độ chính xác từ đầu đến cuối.

Với tiền tệ cần độ chính xác thập phân và scale cố định, chuỗi là lựa chọn rõ ràng:

```mermaid
flowchart LR
    A["Python Decimal: 12.30"] --> B["Kiểm tra miền và scale 2"]
    B --> C["Xuất JSON string: 12.30"]
    C --> D["Jackson kiểm tra kiểu và toàn chuỗi"]
    D --> E["Tạo Java BigDecimal từ string"]
    E --> F["Dùng giá trị thập phân trong nghiệp vụ"]
```

Chọn chuỗi cũng có chi phí: JSON Schema và mã ứng dụng phải kiểm tra cú pháp; consumer không thể coi đây là number để cộng ngay. Đây là sự đánh đổi có chủ đích, không phải mẹo đổi mọi số thành text.

Không xây Decimal hay BigDecimal thông qua số thực nhị phân:

```python
from decimal import Decimal

precise = Decimal("0.10")
# Tránh Decimal(0.10): đầu vào đã là float trước khi tạo Decimal.
```

```java
BigDecimal precise = new BigDecimal("0.10");
// Tránh new BigDecimal(0.10): đầu vào đã là double.
```

`BigDecimal.valueOf(double)` có cách chuyển khác constructor `BigDecimal(double)`, nhưng không khôi phục được thông tin đã mất trước đó. Tốt nhất không để tiền đi qua `double` ngay từ đầu.

### 2.2. Quy tắc ký tự chính xác

Dạng chấp nhận của `total` là:

```text
(?:0|[1-9][0-9]{0,11})\.[0-9]{2}
```

Bộ kiểm tra phải khớp **toàn bộ chuỗi**. Ví dụ:

| Payload con | Kết quả | Lý do |
| --- | --- | --- |
| `"total": "0.00"` | Hợp lệ | Số không với scale 2 |
| `"total": "12.30"` | Hợp lệ | Giữ hai chữ số sau dấu chấm |
| `"total": "999999999999.99"` | Hợp lệ | Cận trên của hợp đồng |
| `"total": 12.30` | Từ chối | Sai kiểu JSON dù nhìn giống số tiền |
| `"total": "12.3"` | Từ chối | Thiếu một chữ số thập phân |
| `"total": "012.30"` | Từ chối | Có số không thừa ở đầu |
| `"total": "1.23E1"` | Từ chối | Không dùng số mũ trên đường truyền |
| `"total": "-0.00"` | Từ chối | Hợp đồng không nhận dấu âm, kể cả âm không |
| `"total": "12,30"` | Từ chối | Không dùng định dạng theo locale |

Python có thể dùng `format(value, "f")`, Java dùng `toPlainString()` để tránh số mũ. Nhưng các hàm này **không thay thế validation** và không tự đảm bảo scale 2. Bộ chuyển đổi trong bài kiểm tra scale và giới hạn trước khi xuất.

Cũng cần phân biệt giá trị số với biểu diễn:

- `Decimal("12.30")` và `Decimal("12.3")` so sánh bằng nhau theo giá trị số, nhưng có số mũ thập phân khác nhau.
- `new BigDecimal("12.30").compareTo(new BigDecimal("12.3"))` bằng 0, còn `equals` trả về `false` vì scale khác nhau.
- Gọi `stripTrailingZeros()` trước khi xuất có thể làm mất biểu diễn đã cam kết, thậm chí tạo dạng số mũ.

Nếu nghiệp vụ cần làm tròn, làm ở bước tính toán với quy tắc rõ ràng rồi mới đưa vào bộ mã hóa. Chẳng hạn khi nghiệp vụ đã chọn half-even, Python có thể dùng `quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)` sau khi import hằng số từ `decimal`; Java dùng `setScale(2, RoundingMode.HALF_EVEN)`. Đây chỉ là ví dụ cách áp dụng, không phải quy tắc làm tròn mặc định cho mọi nghiệp vụ. Bộ mã hóa không âm thầm đổi `12.345` thành `12.35`.

## 3. Thời điểm, độ lệch giờ và tên múi giờ là ba thông tin khác nhau

Một **thời điểm** là một điểm trên trục thời gian. `2026-04-15T08:20:30.120Z` và `2026-04-15T15:20:30.120+07:00` chỉ cùng thời điểm. Độ lệch `+07:00` cho biết cách diễn đạt giờ địa phương ở lúc đó; tên vùng như `Asia/Ho_Chi_Minh` là một định danh múi giờ, không được giữ lại chỉ bằng cách lưu UTC.

Trong hợp đồng này:

1. Dữ liệu nội bộ Python là `datetime` có thông tin múi giờ; dữ liệu nội bộ Java là `Instant`.
2. Đầu ra luôn chuyển về UTC và luôn có đúng ba chữ số mili giây, kể cả `.000`.
3. Đầu vào API chỉ nhận dạng UTC chuẩn đã chốt. Chuỗi tương đương có `+07:00` bị từ chối ở API này, không phải vì nó sai chuẩn ngày giờ nói chung.
4. Không nhận chuỗi thiếu độ lệch giờ như `2026-04-15T08:20:30.120`.
5. Không cắt bỏ microsecond hoặc nanosecond một cách lặng lẽ.

Python `datetime.isoformat()` và Java `Instant.toString()` không mặc nhiên tạo cùng một số chữ số phần giây cho mọi giá trị. Chẳng hạn phần giây bằng không có thể không hiện ra khi dùng formatter mặc định. Vì vậy ví dụ bên dưới dùng formatter tường minh.

Với Python, `naive_datetime.replace(tzinfo=timezone.utc)` chỉ **gắn nhãn**, không chuyển từ giờ địa phương sang UTC. Nếu đầu vào thực sự thuộc một vùng khác, gắn UTC trực tiếp sẽ đổi ý nghĩa của nó. Hãy xác định múi giờ của dữ liệu nguồn trước, rồi chuyển bằng `astimezone(timezone.utc)`.

Với Java, `LocalDateTime` cũng không tự xác định một thời điểm. Phải có offset hoặc `ZoneId` và quy tắc xử lý những giờ bị thiếu/lặp do chuyển giờ mùa hè nếu vùng đó có áp dụng. Bộ đọc trong bài chỉ dùng `LocalDateTime` như bước kiểm tra lịch của chuỗi **đã có ký tự `Z` theo hợp đồng**, rồi chuyển với `ZoneOffset.UTC`; không dùng nó để đoán múi giờ người dùng.

Nếu ứng dụng cần lịch hẹn “9 giờ sáng tại một thành phố” trong tương lai, hãy thiết kế thêm ngày giờ địa phương và tên vùng cần thiết. Đừng áp dụng máy móc mô hình một `Instant` cho mọi loại dữ liệu thời gian.

## 4. `null`, trường thiếu và chuỗi rỗng

Ba yêu cầu sau là ba thao tác khác nhau:

```json
{}
```

```json
{"note": null}
```

```json
{"note": ""}
```

Lần lượt là: không sửa ghi chú, xóa nội dung ghi chú, đặt ghi chú thành chuỗi rỗng. Không dùng một giá trị `None` hoặc `null` duy nhất để đại diện cho cả ba trường hợp.

Trong Python, `payload.get("note")` trả về `None` khi thiếu trường lẫn khi có `null`. Kiểm tra `"note" in payload`, hoặc dùng sentinel riêng:

```python
MISSING = object()
value = payload.get("note", MISSING)
if value is MISSING:
    pass  # Giữ nguyên.
elif value is None:
    pass  # Xóa nội dung.
else:
    pass  # Đặt nội dung mới, kể cả chuỗi rỗng.
```

Trong Java/Jackson, `JsonNode.has("note")` vẫn trả về `true` khi giá trị là JSON `null`; `hasNonNull("note")` trả về `false` cho cả thiếu lẫn `null`. Vì vậy để đọc PATCH, kiểm tra sự hiện diện trước, rồi mới kiểm tra `isNull()`.

Một DTO chỉ có `String note` thường làm mất sự phân biệt sau khi bind: thiếu trường và `null` đều có thể thành Java `null`. `Optional<String>` cũng không tự cung cấp ba trạng thái này. Có thể dùng wrapper lưu cờ hiện diện, custom deserializer hoặc thư viện hỗ trợ giá trị thiếu, nhưng phải kiểm thử đúng cách cấu hình đang dùng.

Khi ghi JSON, việc bật chính sách bỏ mọi giá trị null, chẳng hạn `@JsonInclude(NON_NULL)`, có thể biến lệnh “xóa ghi chú” thành “giữ nguyên ghi chú”. Chính sách phù hợp với response không nhất thiết phù hợp với request PATCH. Tương tự, tùy chọn xuất bỏ `None` trong một framework Python không được dùng vô điều kiện cho payload cập nhật.

## 5. Bộ chuyển đổi Python dùng thư viện chuẩn

Đoạn mã sau có thể lưu thành một script thử nghiệm độc lập. `decode_patch` trả về dict có khóa đúng khi trường thực sự được gửi. Trong dict đã giải mã, `total` là Decimal, `occurredAt` là datetime UTC và `note` là string hoặc `None`. `encode_patch` làm chiều ngược lại mà không tự thêm các khóa bị thiếu.

```python
import json
import re
from datetime import datetime, timezone
from decimal import Decimal

ALLOWED = {"total", "occurredAt", "note"}
AMOUNT = re.compile(r"(?:0|[1-9][0-9]{0,11})\.[0-9]{2}")
STAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z"
)
MAX_TOTAL = Decimal("999999999999.99")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Khóa JSON lặp: {key}")
        result[key] = value
    return result


def invalid_constant(token):
    # json.loads mặc định có thể nhận NaN/Infinity, không thuộc hợp đồng này.
    raise ValueError(f"Hằng số JSON không hợp lệ: {token}")


def parse_total(value):
    if not isinstance(value, str) or AMOUNT.fullmatch(value) is None:
        raise ValueError("total phải là chuỗi tiền không âm, scale 2")
    return Decimal(value)


def format_total(value):
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("total nội bộ phải là Decimal hữu hạn")
    if value.as_tuple().exponent != -2 or not (0 <= value <= MAX_TOTAL):
        raise ValueError("total ngoài miền giá trị hoặc không đúng scale 2")
    # Âm không nội bộ được chuẩn hóa; chuỗi '-0.00' đầu vào vẫn bị từ chối.
    if value.is_zero():
        value = value.copy_abs()
    return format(value, "f")


def parse_stamp(value):
    if not isinstance(value, str) or STAMP.fullmatch(value) is None:
        raise ValueError("occurredAt phải có dạng UTC với đúng mili giây")
    # Regex kiểm tra hình dạng; parser tiếp tục kiểm tra ngày, tháng và giờ.
    return datetime.fromisoformat(value[:-1] + "+00:00")


def format_stamp(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("occurredAt nội bộ phải là datetime có múi giờ")
    utc = value.astimezone(timezone.utc)
    if utc.microsecond % 1000 != 0:
        raise ValueError("Không tự cắt độ chính xác nhỏ hơn mili giây")
    return utc.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def check_keys(obj):
    if not isinstance(obj, dict):
        raise ValueError("Payload phải là object")
    if set(obj) - ALLOWED:
        raise ValueError("Payload có trường không được hỗ trợ")


def decode_patch(raw):
    obj = json.loads(
        raw,
        object_pairs_hook=unique_object,
        parse_constant=invalid_constant,
    )
    check_keys(obj)
    result = {}
    if "total" in obj:
        result["total"] = parse_total(obj["total"])
    if "occurredAt" in obj:
        result["occurredAt"] = parse_stamp(obj["occurredAt"])
    if "note" in obj:
        value = obj["note"]
        if value is not None and not isinstance(value, str):
            raise ValueError("note phải là string hoặc null")
        result["note"] = value
    return result


def encode_patch(patch):
    check_keys(patch)
    obj = {}
    if "total" in patch:
        obj["total"] = format_total(patch["total"])
    if "occurredAt" in patch:
        obj["occurredAt"] = format_stamp(patch["occurredAt"])
    if "note" in patch:
        value = patch["note"]
        if value is not None and not isinstance(value, str):
            raise ValueError("note phải là string hoặc None")
        obj["note"] = value
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def apply_patch(state, patch):
    # patch là kết quả của decode_patch, không phải raw JSON chưa kiểm tra.
    updated = dict(state)
    for key in ALLOWED:
        if key in patch:
            updated[key] = patch[key]
    return updated


if __name__ == "__main__":
    fixture = (
        '{"total":"123456789012.34",'
        '"occurredAt":"2026-04-15T08:20:30.120Z","note":null}'
    )
    patch = decode_patch(fixture)
    assert str(patch["total"]) == "123456789012.34"
    assert json.loads(encode_patch(patch)) == json.loads(fixture)
    assert "note" not in decode_patch("{}")
    assert decode_patch('{"note":null}')["note"] is None
    assert decode_patch('{"note":""}')["note"] == ""

    old = {"note": "Ghi chú cũ"}
    assert apply_patch(old, decode_patch("{}"))["note"] == "Ghi chú cũ"
    assert apply_patch(old, decode_patch('{"note":null}'))["note"] is None

    invalid = [
        '{"total":12.30}',
        '{"total":"12.3"}',
        '{"total":null}',
        '{"occurredAt":"2026-02-30T08:20:30.120Z"}',
        '{"note":false}',
        '{"note":"a","note":"b"}',
        '{"unknown":1}',
        '{} {}',
    ]
    for raw in invalid:
        try:
            decode_patch(raw)
        except ValueError:
            continue
        raise AssertionError(f"Đáng lẽ phải từ chối: {raw}")
    print(encode_patch(patch))
```

Kết quả in ra vẫn có `"total":"123456789012.34"`, thời điểm `.120Z` và `"note":null`. Dict cập nhật không được khởi tạo sẵn cả ba khóa bằng `None`, vì việc đó sẽ biến trường thiếu thành trường hiện diện.

Không thay phần mã hóa bằng `json.dumps(patch, default=str)` cho toàn ứng dụng. Cách đó có thể che giấu một kiểu dữ liệu chưa được hỗ trợ, đồng thời để datetime xuất ra một định dạng khác hợp đồng. Việc dùng `parse_float=Decimal` khi nhận JSON number cũng không khiến encoder chuẩn biết tự xuất Decimal, và không phù hợp với API đang yêu cầu `total` là string.

## 6. Bộ chuyển đổi Java/Jackson tương ứng

Ví dụ dưới đây dùng Java 17 trở lên cho `record` và API Jackson 2 với các package `com.fasterxml.jackson.*`. Đây là bộ chuyển đổi tường minh, không dựa vào cấu hình ngày giờ mặc định của một phiên bản Spring cụ thể. Các phụ thuộc Jackson phải được chọn nhất quán trong dự án; trong dự án Spring đã quản lý chúng, không thêm tùy tiện một phiên bản xung đột.

`Field<T>` giữ hai thông tin: trường có xuất hiện hay không và giá trị của nó. Với `note`, `present=true, value=null` khác `present=false, value=null`. Không giao trực tiếp record này cho Jackson tự bind rồi coi đó là hợp đồng wire; chính `read` và `write` bên dưới mới định nghĩa biểu diễn JSON.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Iterator;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class InvoicePatchCodec {
    private static final Set<String> ALLOWED =
        Set.of("total", "occurredAt", "note");
    private static final Pattern AMOUNT =
        Pattern.compile("(?:0|[1-9][0-9]{0,11})\\.[0-9]{2}");
    private static final Pattern STAMP = Pattern.compile(
        "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
        + "[0-9]{2}:[0-9]{2}:[0-9]{2}\\.[0-9]{3}Z"
    );
    private static final DateTimeFormatter UTC_MILLIS =
        DateTimeFormatter.ofPattern(
            "uuuu-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.ROOT
        ).withResolverStyle(ResolverStyle.STRICT);
    private static final ObjectMapper MAPPER = new ObjectMapper(
        JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build()
    ).enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);

    public record Field<T>(boolean present, T value) {
        public static <T> Field<T> missing() {
            return new Field<>(false, null);
        }
        public static <T> Field<T> supplied(T value) {
            return new Field<>(true, value);
        }
    }

    public record InvoicePatch(
        Field<BigDecimal> total,
        Field<Instant> occurredAt,
        Field<String> note
    ) {}

    private static String text(JsonNode node, String field) {
        if (node == null || !node.isTextual()) {
            throw new IllegalArgumentException(field + " phải là string");
        }
        return node.textValue();
    }

    private static BigDecimal parseTotal(JsonNode node) {
        String value = text(node, "total");
        if (!AMOUNT.matcher(value).matches()) {
            throw new IllegalArgumentException("total sai định dạng");
        }
        return new BigDecimal(value);
    }

    private static String formatTotal(BigDecimal value) {
        if (value == null || value.scale() != 2
                || value.signum() < 0 || value.precision() > 14) {
            throw new IllegalArgumentException("total ngoài hợp đồng");
        }
        return value.toPlainString();
    }

    private static Instant parseStamp(JsonNode node) {
        String value = text(node, "occurredAt");
        if (!STAMP.matcher(value).matches()) {
            throw new IllegalArgumentException("occurredAt sai định dạng");
        }
        LocalDateTime local = LocalDateTime.parse(value, UTC_MILLIS);
        if (local.getYear() < 1) {
            throw new IllegalArgumentException("Năm phải từ 0001");
        }
        return local.toInstant(ZoneOffset.UTC);
    }

    private static String formatStamp(Instant value) {
        if (value == null || value.getNano() % 1_000_000 != 0) {
            throw new IllegalArgumentException("occurredAt ngoài độ chính xác");
        }
        OffsetDateTime utc = value.atOffset(ZoneOffset.UTC);
        if (utc.getYear() < 1 || utc.getYear() > 9999) {
            throw new IllegalArgumentException("Năm ngoài khoảng 0001..9999");
        }
        return UTC_MILLIS.format(utc);
    }

    public static InvoicePatch read(String raw)
            throws JsonProcessingException {
        JsonNode root = MAPPER.readTree(raw);
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Payload phải là object");
        }
        Iterator<String> names = root.fieldNames();
        while (names.hasNext()) {
            if (!ALLOWED.contains(names.next())) {
                throw new IllegalArgumentException("Có trường không hỗ trợ");
            }
        }
        Field<BigDecimal> total = root.has("total")
            ? Field.supplied(parseTotal(root.get("total")))
            : Field.missing();
        Field<Instant> occurredAt = root.has("occurredAt")
            ? Field.supplied(parseStamp(root.get("occurredAt")))
            : Field.missing();
        Field<String> note = Field.missing();
        if (root.has("note")) {
            JsonNode node = root.get("note");
            note = Field.supplied(node.isNull() ? null : text(node, "note"));
        }
        return new InvoicePatch(total, occurredAt, note);
    }

    public static String write(InvoicePatch patch)
            throws JsonProcessingException {
        ObjectNode root = MAPPER.createObjectNode();
        if (patch.total().present()) {
            root.put("total", formatTotal(patch.total().value()));
        }
        if (patch.occurredAt().present()) {
            root.put("occurredAt", formatStamp(patch.occurredAt().value()));
        }
        if (patch.note().present()) {
            if (patch.note().value() == null) {
                root.putNull("note");
            } else {
                root.put("note", patch.note().value());
            }
        }
        return MAPPER.writeValueAsString(root);
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 1) {
            throw new IllegalArgumentException("Chỉ nhận tối đa một file fixture");
        }
        String fixture = args.length == 1
            ? java.nio.file.Files.readString(
                java.nio.file.Path.of(args[0]),
                java.nio.charset.StandardCharsets.UTF_8
            )
            : "{\"total\":\"123456789012.34\","
                + "\"occurredAt\":\"2026-04-15T08:20:30.120Z\",\"note\":null}";
        InvoicePatch patch = read(fixture);
        String encoded = write(patch);
        if (!MAPPER.readTree(fixture).equals(MAPPER.readTree(encoded))) {
            throw new AssertionError("Round-trip làm đổi payload");
        }
        if (read("{}").note().present()) {
            throw new AssertionError("Trường thiếu bị biến thành hiện diện");
        }
        Field<String> clear = read("{\"note\":null}").note();
        if (!clear.present() || clear.value() != null) {
            throw new AssertionError("Mất ý nghĩa xóa ghi chú");
        }
        System.out.println(encoded);
    }
}
```

Trong service cập nhật, kiểm tra `patch.note().present()` trước khi gọi thao tác đặt ghi chú, kể cả khi `value()` bằng `null`. Không dùng một lệnh sao chép thuộc tính bỏ qua null nếu API phải hỗ trợ xóa ghi chú. Ngược lại, cũng không đặt toàn bộ thuộc tính từ một DTO mặc định vào entity, vì trường thiếu có thể ghi đè dữ liệu cũ.

Codec đầu ra giả định đối tượng `InvoicePatch` nội bộ được tạo với ba wrapper `Field` không null. Nếu mở constructor này cho nhiều tầng ứng dụng, nên kiểm tra bất biến đó ngay tại constructor. JSON đầu vào không thể tạo wrapper null qua hàm `read` đã viết.

## 7. Kiểm thử tương thích: không chỉ thử một vòng trong cùng ngôn ngữ

Python tự đọc lại JSON do Python xuất chưa chứng minh Java đọc được và hiểu giống vậy. Cần kiểm tra hai chiều bằng **cùng tập fixture**:

```text
fixture JSON → Python decode → Python encode → Java read → đối chiếu
fixture JSON → Java read → Java write → Python decode → đối chiếu
```

Không dùng dữ liệu sản xuất để dựng bộ thử này. Fixture JSON tĩnh là đủ để khóa các quyết định khó thấy.

| Nhóm ca | Đầu vào hoặc thao tác | Kỳ vọng chung |
| --- | --- | --- |
| Tiền nhỏ | `"0.00"`, `"0.10"`, `"12.30"` | Giữ nguyên chuỗi và scale 2 |
| Biên tiền | `"999999999999.99"` | Chấp nhận, không qua float/double |
| Vượt miền | `"1000000000000.00"`, `"-1.00"` | Từ chối |
| Sai cách viết tiền | `"1e2"`, `"01.00"`, `"1.000"`, `" 1.00 "` | Từ chối, không tự sửa |
| Sai kiểu tiền | number, boolean, array, `null` | Từ chối |
| Giây nguyên | `"2026-04-15T08:20:30.000Z"` | Xuất lại đủ `.000Z` |
| Năm nhuận | `"2024-02-29T00:00:00.000Z"` | Chấp nhận |
| Ngày sai | `"2026-02-29T00:00:00.000Z"` | Từ chối bằng kiểm tra lịch |
| Thiếu offset | `"2026-04-15T08:20:30.120"` | Từ chối |
| Dạng tương đương khác | `"2026-04-15T15:20:30.120+07:00"` | Từ chối ở bộ đọc wire của hợp đồng này |
| Độ chính xác khác | Không phần lẻ, 2 hoặc 6 chữ số phần lẻ | Từ chối ở đầu vào JSON |
| Độ chính xác nội bộ | datetime có 120001 microsecond; Instant có 120000001 nanosecond | Encoder từ chối thay vì âm thầm cắt |
| Ghi chú thiếu | `{}` | Không thay đổi ghi chú cũ |
| Ghi chú null | `{"note":null}` | Có thao tác xóa nội dung |
| Ghi chú rỗng | `{"note":""}` | Đặt chuỗi rỗng |
| Unicode | `{"note":"Đã đối soát"}` | Giữ nội dung Unicode, truyền UTF-8 |
| Cú pháp mơ hồ | Hai khóa `note`; object nối tiếp object | Từ chối |

Ngoài các fixture trên, kiểm tra encoder với một thời điểm nội bộ có offset `+07:00` và mili giây chính xác: đầu ra phải là cùng thời điểm UTC, không phải giữ nguyên giờ rồi thay hậu tố. Với Java, thực hiện chuyển sang `Instant` trước khi gọi codec; với Python, `format_stamp` thực hiện chuyển UTC.

Các phép đối chiếu cần đủ mạnh:

- So sánh `total` trên wire bằng chuỗi, không chỉ so sánh bằng giá trị số.
- Kiểm tra thời điểm nội bộ và chuỗi UTC mili giây được xuất.
- Kiểm tra cả **sự hiện diện của khóa** lẫn giá trị của khóa.
- Không yêu cầu thứ tự key, khoảng trắng hay cách escape Unicode giống nhau. `"Đ"` và escape JSON tương ứng có thể biểu diễn cùng nội dung.
- Nếu cần chữ ký số hoặc hash theo byte, phải bổ sung một quy tắc canonicalization JSON riêng. Quy tắc số tiền và thời gian trong bài chưa đủ để bảo đảm toàn bộ JSON có cùng byte.

Hai chương trình mẫu cung cấp các kiểm tra cục bộ ban đầu, không thay thế toàn bộ ma trận liên ngôn ngữ này.

## 8. Đưa hợp đồng vào ứng dụng Python và Spring

### 8.1. Đặt đúng lớp chuyển đổi

Tổ chức luồng dữ liệu theo một ranh giới rõ ràng:

```text
HTTP JSON
   ↓ kiểm tra cú pháp, kiểu, hiện diện và định dạng
Patch có kiểu: Decimal/BigDecimal, datetime/Instant, trạng thái thiếu/null
   ↓ kiểm tra nghiệp vụ và áp dụng trong giao dịch
Dữ liệu lưu trữ
```

Với Spring, nếu controller nhận thẳng `InvoicePatch` bằng cơ chế bind mặc định thì bộ `read` ở trên không tự chạy. Có thể nhận body dạng chuỗi rồi gọi codec, hoặc viết deserializer/argument resolver tương ứng. Khi trả body, dùng `write` hoặc serializer cùng quy tắc, tránh vô tình serialize cấu trúc `Field` thành các key `present` và `value`.

Với ứng dụng Python, đặt `decode_patch` trước tầng service và `encode_patch` ở ranh giới gửi JSON. Nếu framework có bộ validation/serialization riêng, hãy biểu diễn quy tắc tương đương trong framework đó và vẫn chạy các fixture. Không giả định mọi framework đều xuất Decimal thành cùng một kiểu JSON.

Lỗi cú pháp JSON, sai kiểu, giá trị null không hợp lệ hoặc sai định dạng nên trở thành phản hồi lỗi đầu vào theo quy ước API. Ví dụ dùng HTTP 400 kèm mã lỗi và tên trường; không để lỗi parse tiền/ngày giờ trở thành HTTP 500. Xử lý lỗi Jackson lẫn lỗi kiểm tra giá trị và ngày giờ; không chỉ bắt riêng lỗi đọc cú pháp JSON. Lỗi về nghiệp vụ, như không cho sửa hóa đơn đã khóa, là lớp kiểm tra khác.

### 8.2. Không để tầng lưu trữ phá hỏng hợp đồng

- Cột tiền dùng kiểu thập phân với precision/scale phù hợp, chẳng hạn DECIMAL/NUMERIC có 14 chữ số tổng và scale 2 cho miền đã chọn. Kiểm tra mapping của driver/ORM thực tế, không đổi tạm thành float để lưu.
- Xác nhận precision thời gian của cơ sở dữ liệu có giữ được mili giây. Không suy ra hành vi timezone chỉ từ tên kiểu cột vì các hệ quản trị có thể có ngữ nghĩa khác nhau.
- Không để timezone mặc định của máy chủ quyết định đầu ra. Tiến trình Python, JVM, database session và tác vụ nền phải đi qua cùng quy tắc chuẩn hóa.
- Trong cập nhật, trường thiếu không được phát sinh lệnh ghi đè; trường ghi chú hiện diện với null phải được chuyển thành thao tác xóa nội dung có chủ đích.

### 8.3. Ghi lại trong schema và quản lý thay đổi

Trong OpenAPI/JSON Schema, khai báo `total` là `string` với pattern và ví dụ, không khai báo `number` rồi gửi chuỗi. Với `occurredAt`, `format: date-time` mô tả ý nghĩa chung nhưng chưa khóa được UTC `Z` và đúng ba chữ số phần giây; cần mô tả và kiểm tra bổ sung. Trong OpenAPI 3.1, `note` có thể dùng tập kiểu `string` và `null`; việc không nằm trong `required` thể hiện khả năng thiếu trường. “Có thể thiếu” và “có thể null” là hai trục riêng.

Thay đổi từ JSON number sang string, thay số chữ số phần giây, thay chính sách bỏ null hoặc đổi từ chối trường lạ sang bỏ qua đều có thể ảnh hưởng consumer. Khi chuyển đổi một API đã tồn tại, dùng phiên bản hoặc một giai đoạn tương thích có kiểm soát và có ngày kết thúc; không để hai dịch vụ âm thầm chấp nhận những tập đầu vào khác nhau.

## 9. Sản phẩm mẫu: vòng cập nhật hóa đơn Python → Java → Python

**Kịch bản và đầu vào.** Một tác vụ Python chuẩn bị cập nhật hóa đơn cục bộ có tiền cũ `10.00`, thời điểm cũ `2026-04-01T00:00:00.000Z` và ghi chú `Chờ đối soát`. Bản cập nhật mới đặt tiền thành `123456789012.34`, nhận thời điểm nội bộ `2026-04-15T15:20:30.120+07:00` và chủ động xóa ghi chú. Java đóng vai consumer của dịch vụ Spring; không gọi HTTP hay cơ sở dữ liệu thật.

**Bộ sản phẩm.** Lưu nguyên chương trình ở mục 5 thành `invoice_patch.py` và lớp ở mục 6 thành `InvoicePatchCodec.java`. Chương trình Java đã hỗ trợ đọc một file UTF-8 khi truyền đường dẫn làm đối số; không truyền đối số thì dùng fixture mặc định. Thêm chương trình điều phối `run_case.py` dưới đây trong cùng thư mục thử nghiệm:

```python
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from invoice_patch import apply_patch, decode_patch, encode_patch

old = {
    "total": Decimal("10.00"),
    "occurredAt": datetime.fromisoformat("2026-04-01T00:00:00+00:00"),
    "note": "Chờ đối soát",
}
source = {
    "total": Decimal("123456789012.34"),
    "occurredAt": datetime.fromisoformat("2026-04-15T15:20:30.120+07:00"),
    "note": None,
}
wire = encode_patch(source)
raw = wire if len(sys.argv) == 1 else Path(sys.argv[1]).read_text(encoding="utf-8")
received = decode_patch(raw)
assert received == source  # datetime có offset khác vẫn là cùng thời điểm.
assert received["total"].as_tuple().exponent == -2
assert "note" in received and received["note"] is None
updated = apply_patch(old, received)
assert updated["total"] == Decimal("123456789012.34")
assert updated["occurredAt"].isoformat(timespec="milliseconds") == (
    "2026-04-15T08:20:30.120+00:00"
)
assert updated["note"] is None
assert old["note"] == "Chờ đối soát"  # Không sửa trực tiếp fixture gốc.
if len(sys.argv) == 1:
    print(wire)
```

Trong môi trường Linux/macOS có Python và JDK 17+, đặt biến `JACKSON_CP` thành classpath chứa các JAR `jackson-core`, `jackson-annotations`, `jackson-databind` tương thích do dự án đang quản lý. Sau đó chạy các lệnh sau trong thư mục thử nghiệm; đây là hướng dẫn thực hành, không phải thông báo đã chạy kiểm thử:

```sh
python run_case.py > invoice-patch.json
javac -cp "$JACKSON_CP" InvoicePatchCodec.java
java -cp "$JACKSON_CP:." InvoicePatchCodec invoice-patch.json > invoice-return.json
python run_case.py invoice-return.json
```

Đầu ra JSON từ Python và Java phải biểu diễn cùng object dưới đây. Lệnh cuối không in gì khi các assertion đạt; bất kỳ ngoại lệ hay assertion lỗi nào đều khiến ca thử không đạt, không được bỏ qua chỉ vì file đã được tạo.

```json
{"total":"123456789012.34","occurredAt":"2026-04-15T08:20:30.120Z","note":null}
```

Sau khi áp dụng, trạng thái mới có tiền `Decimal("123456789012.34")`, thời điểm UTC tương ứng và `note=None`. File trao đổi phải giữ khóa `note` với `null`, không được bỏ nó. Kết quả được đối chiếu theo trường và kiểu sau giải mã, không đòi hai file có cùng khoảng trắng hoặc thứ tự khóa.

**Ba quyết định thiết kế:**

1. Tách codec khỏi HTTP và lưu trữ để hai chương trình có thể chia sẻ fixture, kiểm tra hợp đồng trước khi tích hợp vào controller/service. Việc chạy cục bộ cũng tránh dùng dữ liệu hóa đơn thật.
2. Chuyển giờ nguồn `+07:00` thành UTC ngay tại encoder, nhưng không thay đổi thời điểm. Tiền khởi tạo bằng chuỗi và kiểm tra scale trước xuất để chặn mất độ chính xác từ đầu.
3. Dùng kiểm tra hiện diện và wrapper `Field` để giữ lệnh xóa ghi chú xuyên suốt vòng trao đổi. So sánh giá trị số một mình không đủ, nên ca thử còn kiểm tra exponent và sự hiện diện của khóa.

**Nhánh biên và ngoại lệ.** Thay nguồn bằng `Decimal("123456789012.345")` thì Python phải từ chối trước khi phát JSON, không tự làm tròn. Đổi fixture thành `{}` thì cả hai codec vẫn chấp nhận, nhưng khi áp dụng phải giữ nguyên cả ba trường cũ; riêng `{"note":null}` chỉ xóa ghi chú. Với nguồn `datetime` không có offset, phải xác định múi giờ từ quy trình nhập liệu trước, không gắn UTC cho qua validation.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `Decimal(0.1)` hoặc `new BigDecimal(0.1)` rồi mới chuyển sang string | Tiền đã đi qua số thực nhị phân; chuyển kiểu muộn không khôi phục độ chính xác ban đầu. | Khởi tạo `Decimal("0.10")` / `new BigDecimal("0.10")`, giữ kiểu thập phân xuyên suốt driver và service. |
| Dùng `stripTrailingZeros()` hoặc chấp nhận `"12.3"` vì bằng số `12.30` | Nhầm giá trị số với hợp đồng biểu diễn; mất scale và có thể xuất số mũ. | Kiểm tra đúng scale 2, giới hạn tiền, rồi xuất `format(value, "f")` / `toPlainString()`; fixture phải so cả chuỗi. |
| Giữ nguyên `15:20` rồi thay hậu tố thành `Z` | Gắn nhãn UTC không phải chuyển múi giờ; thời điểm bị lệch bảy giờ với nguồn `+07:00`. | Python dùng `astimezone(timezone.utc)` trên datetime aware; Java chuyển offset datetime sang `Instant` trước khi định dạng. |
| Dùng formatter mặc định hoặc cắt microsecond/nanosecond | `.000` có thể biến mất, hoặc phần chính xác dư bị mất âm thầm; hai phía xuất khác hợp đồng. | Dùng formatter mili giây tường minh, từ chối phần dư; kiểm thử cả giây nguyên và giá trị nhỏ hơn mili giây. |
| Đọc PATCH bằng `dict.get("note")`, `hasNonNull` hoặc DTO một thuộc tính nullable | Thiếu trường và null cùng thành một trạng thái, dẫn tới cập nhật/xóa sai dữ liệu. | Kiểm tra `"note" in obj` / `root.has("note")` trước khi đọc giá trị; giữ sentinel hoặc `Field` tới tầng áp dụng. |
| Bỏ mọi giá trị null khi gửi PATCH | Chính sách tối ưu response xóa luôn lệnh xóa ghi chú khỏi request; consumer hiểu là giữ nguyên. | Chỉ bỏ trường có trạng thái missing; giữ `"note":null` khi hiện diện và từ chối null cho `total`, `occurredAt`. |
| Chỉ thử encode → decode trong một ngôn ngữ | Hai bộ codec có thể tự nhất quán nhưng bất đồng về cú pháp, precision hoặc hiện diện. | Dùng một ma trận fixture chung, kiểm tra Python → Java và Java → Python, gồm cả ca phải từ chối và thay đổi trạng thái. |

## Bài thực hành

Làm từng bài độc lập bằng fixture cục bộ. Khi cần chương trình, dùng các codec trong bài; không thay đổi hợp đồng để làm ca thử vượt qua.

1. **Cơ bản: phân loại tiền.** Với sáu giá trị JSON cho `total`: `"8.50"`, `"0.00"`, `"999999999999.99"`, `8.50`, `"8.5"`, `"1000000000000.00"`, lập bảng chấp nhận/từ chối và lý do. Với mỗi ca hợp lệ, ghi chuỗi sau encode và scale nội bộ ở cả hai ngôn ngữ.
2. **Biên thời gian.** Xét ba chuỗi đầu vào API: `2024-02-29T00:00:00.000Z`, `2026-02-29T00:00:00.000Z`, `2026-04-15T00:05:00.000+07:00`. Lập kết quả đọc và lý do. Tách riêng ca encoder nhận datetime aware nội bộ `2026-04-15T00:05:00.000+07:00`: viết chuỗi UTC phải xuất. Cho biết phải làm gì nếu giá trị nội bộ có thêm 1 microsecond hoặc 1 nanosecond.
3. **Ba trạng thái cập nhật.** Bắt đầu lại mỗi lần từ trạng thái Python `{"total": Decimal("20.00"), "note": "Chờ duyệt"}` và lần lượt thử `{}`, `{"note":null}`, `{"note":""}`, `{"total":null}`. Lập bảng trạng thái cuối hoặc lỗi; viết assertion cho trường thiếu và cho ghi chú null. Giải thích tại sao phải decode thành công toàn bộ trước khi ghi trạng thái.
4. **Tổng hợp kiểm thử chéo.** Thiết kế runner dùng chung tám raw JSON sau: `{}`, `{"note":null}`, `{"total":"800.50","note":"Đã duyệt"}`, `{"occurredAt":"2024-02-29T12:00:00.000Z"}`, `{"total":"800.500"}`, `{"occurredAt":"2026-12-01T00:00:00Z"}`, `{"note":1}`, `{"note":"x","note":"y"}`. Đầu ra là bảng tám dòng có kết quả mong đợi, kết quả từng codec, kết quả đi chéo với ca hợp lệ và trạng thái đạt/không đạt. Nêu điều kiện để runner trả mã thoát khác 0, kể cả khi một codec chấp nhận ca mà codec kia từ chối.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Ba giá trị string đầu hợp lệ, lần lượt xuất `"8.50"`, `"0.00"`, `"999999999999.99"`; Decimal có exponent `-2`, BigDecimal có scale `2`. JSON number `8.50` sai kiểu, `"8.5"` sai scale, giá trị còn lại vượt 12 chữ số nguyên. Không ép kiểu number hoặc tự thêm số 0 vì bộ đọc phải kiểm tra đúng biểu diễn đã cam kết.
2. Chuỗi năm 2024 hợp lệ vì là ngày nhuận và đúng định dạng; ngày 29/2/2026 không tồn tại; chuỗi có `+07:00` bị bộ đọc wire từ chối vì không phải dạng `Z`. Ngược lại, encoder được phép nhận thời điểm aware có offset khác: phải xuất `2026-04-14T17:05:00.000Z`, lùi sang ngày trước để giữ cùng thời điểm. Nếu có dư 1 microsecond hoặc 1 nanosecond, encoder phải từ chối, không cắt/làm tròn vì hợp đồng chỉ nhận mili giây chính xác.
3. `{}` giữ `note="Chờ duyệt"`; `null` đổi note thành `None`/Java null; chuỗi rỗng đặt note thành `""`; cả ba ca giữ tiền `20.00`. `total:null` không hợp lệ và không được cập nhật trạng thái. Assertion Python có thể là `assert "note" not in decode_patch("{}")` và `assert decode_patch('{"note":null}')["note"] is None`; Java tương ứng kiểm tra `!read("{}").note().present()` và cặp `present()==true`, `value()==null`. Decode toàn bộ trước khi áp dụng ngăn một trường hợp lệ bị ghi trước khi trường khác gây lỗi, dẫn đến cập nhật một phần ngoài ý muốn.
4. Bốn fixture đầu hợp lệ; bốn fixture cuối lần lượt sai scale, thiếu phần mili giây, sai kiểu ghi chú và lặp khóa. Runner đưa raw JSON gốc vào từng decoder trước khi dùng parser khác để đối chiếu, vì parser trung gian có thể làm mất bằng chứng khóa lặp. Với ca hợp lệ, đưa đầu ra encoder Python sang Java và đầu ra Java sang Python; so tiền theo chuỗi/scale, thời điểm UTC mili giây, tập khóa và giá trị ghi chú. Runner thất bại nếu bất kỳ codec nào lệch kỳ vọng, từ chối ca hợp lệ, chấp nhận ca sai hoặc làm đổi các bất biến qua vòng chéo. Không coi hai codec cùng chấp nhận ca sai là đạt, và không yêu cầu thứ tự key hay escape Unicode giống nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khai báo `total` là number trong schema nhưng gửi string vẫn là lỗi hợp đồng dù hai phía đang đọc được?
2. `BigDecimal.compareTo()` bằng 0 có chứng minh hai giá trị phù hợp cùng một hợp đồng scale 2 không? Vì sao?
3. Vì sao regex ngày giờ đúng hình dạng vẫn chưa đủ để chấp nhận timestamp?
4. `Optional<String>` hoặc thuộc tính Python nhận `None` có tự giải quyết ba trạng thái PATCH không? Cần thêm thông tin gì?
5. Lưu UTC có bảo toàn tên vùng `Asia/Ho_Chi_Minh` hay quy tắc lịch hẹn địa phương trong tương lai không?
6. Hai bên xuất cùng số tiền và thời điểm chuẩn có đủ để ký/hash trực tiếp các byte JSON với cùng kết quả không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kiểu JSON là một phần của hợp đồng, không chỉ là chi tiết parser. Schema sai làm client sinh mã và validator hiểu sai; API này phải khai báo string kèm pattern và miền giá trị đúng với thực tế.
2. Không. `12.30` và `12.3` có thể so sánh số học bằng nhau nhưng khác scale; cần kiểm tra scale, miền tiền và chuỗi xuất. `equals()` xét scale cũng không thay thế các kiểm tra miền còn lại.
3. Regex hình dạng vẫn có thể cho qua ngày không tồn tại như 30/2 hoặc giờ ngoài miền. Cần parser lịch strict, kiểm tra phạm vi năm và độ chính xác; không tự chuẩn hóa ngày sai sang ngày khác.
4. Không. Giá trị nullable đơn lẻ không mã hóa độc lập việc trường có được gửi hay không. Cần cờ hiện diện, sentinel hoặc wrapper ba trạng thái và phải giữ nó qua bước bind, serialization, áp dụng cập nhật.
5. Không. UTC giữ thời điểm nhưng không giữ định danh vùng hoặc ý định “9 giờ tại thành phố đó”. Lịch hẹn kiểu này cần mô hình thêm ngày giờ địa phương và ZoneId phù hợp, thay vì suy lại tên vùng từ offset.
6. Chưa đủ. Thứ tự khóa, khoảng trắng và escape có thể khác dù object cùng nghĩa. Phải thống nhất thêm quy tắc canonicalization và byte encoding khi yêu cầu so theo byte; bài này chỉ khóa các biểu diễn trường và ngữ nghĩa cập nhật.

</details>

## Checklist trước khi xuất bản

- [ ] Schema khai báo `total` là string và fixture chứng minh đúng scale 2, cận trên, dấu âm, số mũ và sai kiểu đều được xử lý theo hợp đồng.
- [ ] Không có bước tính toán, driver hoặc serializer trung gian chuyển tiền sang float/double; đầu ra giữ nguyên hai chữ số thập phân.
- [ ] Bộ đọc timestamp kiểm tra cả hình dạng và ngày lịch, chỉ nhận UTC `Z` với ba chữ số mili giây và năm 0001–9999.
- [ ] Encoder chuyển offset sang UTC thật sự; fixture qua ranh giới ngày cho kết quả đúng, không chỉ đổi hậu tố.
- [ ] Giây nguyên xuất `.000Z`; microsecond/nanosecond dư và datetime thiếu offset bị từ chối rõ ràng.
- [ ] Fixture `{}`, `{"note":null}` và `{"note":""}` cho ba kết quả cập nhật khác nhau trên cùng trạng thái ban đầu.
- [ ] `total:null`, `occurredAt:null`, trường lạ, khóa lặp và token JSON thừa đều bị từ chối ở cả hai codec trước khi ghi dữ liệu.
- [ ] Controller thực sự gọi codec hoặc serializer/deserializer tương đương; không xuất nhầm wrapper `Field` thành JSON nghiệp vụ.
- [ ] Ma trận fixture chung kiểm tra hai hướng Python ↔ Java, cả ca hợp lệ lẫn ca phải từ chối, không chỉ vòng nội bộ một ngôn ngữ.
- [ ] Lỗi đầu vào được chuyển thành phản hồi phù hợp, không thành lỗi máy chủ; thử nghiệm chỉ dùng dữ liệu cục bộ/giả lập và không cập nhật một phần khi validation thất bại.

## Kết luận

Hợp đồng JSON ổn định phải giữ được nhiều hơn giá trị nhìn thấy trên màn hình. Với ví dụ này, tiền được truyền bằng chuỗi thập phân scale 2, thời điểm được truyền bằng UTC mili giây chuẩn, còn sự hiện diện của trường được giữ tách biệt với null. Bộ chuyển đổi tường minh ở hai đầu, cùng fixture dùng chung và kiểm thử chéo, giúp Python và Java/Spring trao đổi đúng ý nghĩa thay vì chỉ cùng đọc được cú pháp JSON.

## Tài liệu tham khảo

- [RFC 8259: The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)  
  Tra kiểu dữ liệu JSON, giới hạn khả năng tương tác của number và vấn đề tên khóa trùng trong object; chính sách từ chối khóa trùng là lựa chọn hợp đồng của bài.
- [Python: decimal](https://docs.python.org/3/library/decimal.html)  
  Tra cách tạo Decimal từ chuỗi, exponent, quy tắc làm tròn và `quantize` để phân biệt tính toán nghiệp vụ với kiểm tra biểu diễn.
- [Python: datetime](https://docs.python.org/3/library/datetime.html)  
  Tra datetime aware/naive, `astimezone`, `fromisoformat` và tham số `timespec` của `isoformat`; các giới hạn wire chặt hơn vẫn phải do codec kiểm tra.
- [Java 17: BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html)  
  Tra constructor từ string/double, `scale`, `precision`, `compareTo`, `equals` và `toPlainString`.
- [Java 17: DateTimeFormatter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html)  
  Tra ký hiệu `uuuu`, phần giây, locale và strict resolver để kiểm soát biểu diễn timestamp, không dựa vào formatter mặc định.
- [FasterXML: Jackson Databind](https://github.com/FasterXML/jackson-databind)  
  Tra tài liệu và hướng dẫn chính thức về ObjectMapper, tree model và quản lý phiên bản; ví dụ trong bài dùng dòng Jackson 2, không trộn API khác dòng.
