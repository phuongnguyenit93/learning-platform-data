# Biểu diễn enum, danh sách, đối tượng lồng nhau và giá trị tùy chọn

## Mục tiêu học tập

Trong chương **Thiết kế hợp đồng công cụ và JSON Schema** của module **SPRING_AI_MCP**, bài học này tập trung vào cách biểu diễn kiểu dữ liệu của **đầu vào MCP tool** một cách rõ ràng, đặc biệt khi một lời gọi có nhiều lựa chọn, nhiều phần tử, nhiều cấp đối tượng và các tham số có thể bỏ qua.

Sau bài học, bạn có thể:

- Đọc và thiết kế `inputSchema` cho MCP tool theo cấu trúc JSON Schema dạng `object`.
- Biểu diễn tập lựa chọn hữu hạn bằng **`enum`**, tập phần tử bằng **`array`/`items`**, và dữ liệu nhiều cấp bằng **`object`/`properties`**.
- Phân biệt chính xác **trường bắt buộc**, **trường tùy chọn**, **giá trị `null`**, **chuỗi rỗng** và **giá trị mặc định**.
- Ánh xạ các cấu trúc này sang kiểu Java, annotation `@Tool`/`@ToolParam` và callback provider của Spring AI.
- Nhận biết chỗ JSON Schema giúp client/mô hình tạo đối số hợp lệ và chỗ server vẫn phải tự kiểm tra dữ liệu, quyền truy cập và quy tắc nghiệp vụ.
- Xây bộ ca kiểm thử để phát hiện lỗi schema, dữ liệu lồng nhau, tương thích phiên bản và hành vi khi gọi tool qua MCP Client/`ChatClient`.

Spring AI hỗ trợ xây **MCP Server và MCP Client**, công bố **tools, resources, prompts** theo hợp đồng thống nhất. Khi kết nối MCP Client với `ChatClient`, mô hình có thể dựa vào tên, mô tả và schema của tool để đề xuất lời gọi. Tuy nhiên, **JSON Schema là hợp đồng dữ liệu đầu vào**, không phải bằng chứng cấp quyền hay cam kết mọi ràng buộc sẽ được SDK tự thực thi. Các API Spring AI và mức hỗ trợ keyword JSON Schema cụ thể cần đối chiếu với release đang dùng.

## 1. `inputSchema` nằm ở đâu trong MCP?

MCP Client khám phá công cụ bằng phương thức `tools/list`. Mỗi tool thường công bố **tên**, **mô tả** và **`inputSchema`**. Đối số gửi trong `tools/call` phải phù hợp với hợp đồng đầu vào của tool tương ứng.

Ví dụ, một tool báo giá vận chuyển tên `estimate_shipping` có bốn nhóm thông tin:

1. `serviceLevel`: mức dịch vụ, chỉ cho chọn **`STANDARD`** hoặc **`EXPRESS`**.
2. `packages`: danh sách kiện hàng, mỗi kiện có mã sản phẩm và số lượng.
3. `destination`: đối tượng địa chỉ nhận hàng với các trường bắt buộc và một trường tùy chọn.
4. `promoCode`: mã khuyến mại có thể bỏ qua.

Luồng dữ liệu:

```mermaid
flowchart LR
    U["Người dùng"] --> H["Host / ChatClient"]
    H --> M["Mô hình AI"]
    M -->|"Đề xuất estimate_shipping<br/>và arguments JSON"| H
    H --> C["MCP Client"]
    C -->|"tools/call"| S["MCP Server Spring AI"]
    S --> V["Kiểm schema / quy tắc<br/>nghiệp vụ / quyền"]
    V --> Q["ShippingQuoteService"]
    Q --> V
    V --> S
    S -->|"tool result"| C
    C --> H
```

Lời gọi MCP minh họa sau khi client đã khởi tạo phiên:

```json
{
  "jsonrpc": "2.0",
  "id": 21,
  "method": "tools/call",
  "params": {
    "name": "estimate_shipping",
    "arguments": {
      "serviceLevel": "EXPRESS",
      "packages": [
        { "sku": "BOOK-01", "quantity": 2, "fragile": false },
        { "sku": "CUP-02", "quantity": 1, "fragile": true }
      ],
      "destination": {
        "countryCode": "VN",
        "city": "Hà Nội",
        "addressLine1": "12 Phố Huế",
        "apartment": "Tầng 2"
      }
    }
  }
}
```

Lời gọi **không có** `promoCode`, nên trường đó cần được định nghĩa là tùy chọn. Một MCP Server có thể nhận request qua **STDIO** hoặc **Streamable HTTP**; cách mô tả `arguments` vẫn là hợp đồng ở lớp MCP, không phụ thuộc riêng transport.

### Hợp đồng đầu vào và kết quả đầu ra là hai việc khác nhau

`inputSchema` mô tả **`arguments`** của lời gọi tool. MCP tool result có thể được trả dưới dạng phần tử `content` và, với những phiên bản/tính năng phù hợp, dữ liệu có cấu trúc qua `structuredContent`. Nếu muốn cam kết cấu trúc **đầu ra**, cần thiết kế và kiểm thử hợp đồng đầu ra riêng; đừng xem `inputSchema` là công cụ kiểm tra mặc định mọi response.

## 2. JSON Schema mục tiêu cho tool báo giá

Dưới đây là một **schema minh họa hoàn chỉnh** cho phần `inputSchema` của `estimate_shipping`:

```json
{
  "type": "object",
  "properties": {
    "serviceLevel": {
      "type": "string",
      "enum": ["STANDARD", "EXPRESS"],
      "description": "Mức dịch vụ giao hàng"
    },
    "packages": {
      "type": "array",
      "minItems": 1,
      "maxItems": 10,
      "description": "Các kiện cần báo giá",
      "items": {
        "type": "object",
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^[A-Z0-9-]{3,32}$"
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 1000
          },
          "fragile": {
            "type": "boolean",
            "description": "Có dễ vỡ hay không, mặc định false theo nghiệp vụ"
          }
        },
        "required": ["sku", "quantity"],
        "additionalProperties": false
      }
    },
    "destination": {
      "type": "object",
      "properties": {
        "countryCode": {
          "type": "string",
          "enum": ["VN", "SG"]
        },
        "city": {
          "type": "string",
          "minLength": 1,
          "maxLength": 100
        },
        "addressLine1": {
          "type": "string",
          "minLength": 1,
          "maxLength": 200
        },
        "apartment": {
          "type": "string",
          "maxLength": 100
        }
      },
      "required": ["countryCode", "city", "addressLine1"],
      "additionalProperties": false
    },
    "promoCode": {
      "type": "string",
      "pattern": "^[A-Z0-9]{3,20}$",
      "description": "Mã khuyến mại, nếu có"
    }
  },
  "required": ["serviceLevel", "packages", "destination"],
  "additionalProperties": false
}
```

Đây là **hợp đồng mục tiêu** để học cách đọc/thiết kế. Không nên giả định Spring AI tự suy ra **mọi** keyword như `minItems`, `maxItems`, `pattern`, `additionalProperties` từ các kiểu Java trong ví dụ phía sau. Cần xem schema được xuất bản thực tế qua `tools/list`, sau đó chọn cơ chế định nghĩa schema/validation phù hợp với phiên bản SDK nếu cần ràng buộc chặt.

Bảng phân tích:

| Thuộc tính | JSON Schema | Ý nghĩa đối với client |
| --- | --- | --- |
| `serviceLevel` | `type: string`, `enum` gồm hai chuỗi | Chỉ chọn một trong hai mức dịch vụ. |
| `packages` | `type: array`, `items` là `object`, `minItems: 1` | Truyền danh sách có ít nhất một kiện; mỗi phần tử có cấu trúc riêng. |
| `packages[].quantity` | `type: integer`, `minimum: 1` | Số lượng là số nguyên dương. |
| `packages[].fragile` | `boolean`, không nằm trong `required` của item | Có thể bỏ qua; quy tắc mặc định do nghiệp vụ áp dụng. |
| `destination` | `type: object` và `properties` lồng nhau | Địa chỉ là đối tượng, không phải một chuỗi tự do. |
| `destination.apartment` | `string`, không nằm trong `required` của destination | Trường tùy chọn **ở cấp đối tượng lồng nhau**. |
| `promoCode` | `string`, không nằm trong `required` ở cấp gốc | Toàn bộ trường có thể không xuất hiện. |
| `additionalProperties: false` | Áp dụng riêng ở gốc, item và destination | Không chấp nhận field lạ tại từng cấp được cấu hình. |

Một keyword chỉ có hiệu lực ở **schema object đang chứa nó**. Ví dụ, `required` ở cấp gốc không quyết định `sku` có bắt buộc trong từng phần tử `packages` hay không; yêu cầu đó phải đặt ở **schema của item**.

## 3. Biểu diễn enum

### 3.1. Enum dùng để khóa tập giá trị hợp lệ

Khi nghiệp vụ có tập lựa chọn hữu hạn và ổn định, biểu diễn bằng `enum` giúp mô hình và client không tự bịa giá trị.

```json
{
  "type": "string",
  "enum": ["STANDARD", "EXPRESS"],
  "description": "Mức dịch vụ giao hàng"
}
```

Bốn đối số minh họa:

| Giá trị `serviceLevel` | Hợp lệ theo schema? | Giải thích |
| --- | --- | --- |
| `"STANDARD"` | Có | Trùng một giá trị được liệt kê. |
| `"EXPRESS"` | Có | Trùng một giá trị được liệt kê. |
| `"express"` | Không | JSON Schema so khớp giá trị, không tự đổi chữ thường thành chữ hoa. |
| `"SAME_DAY"` | Không | Không nằm trong enum hiện tại. |

Nên dùng **giá trị máy đọc ổn định**, chẳng hạn `STANDARD`, `EXPRESS`, thay vì dùng câu tiếng Việt làm giá trị kỹ thuật nếu ứng dụng có nhiều ngôn ngữ. Có thể viết `description` tiếng Việt để giải thích giá trị.

### 3.2. Enum trong Java

```java
public enum ServiceLevel {
    STANDARD,
    EXPRESS
}
```

Một tham số Java kiểu `ServiceLevel` thường là nguồn thích hợp để công cụ sinh schema biết đây là tập lựa chọn hữu hạn. Tuy nhiên, **kiểu JSON cuối cùng, tên giá trị và cách xử lý enum không hợp lệ** phải được xác minh bằng `tools/list` và kiểm thử lời gọi thực tế, đặc biệt nếu dự án tùy chỉnh Jackson serialization.

Tránh âm thầm ánh xạ mọi chuỗi không biết về `STANDARD`: hành vi đó che mất lỗi và có thể khiến người dùng chọn dịch vụ khác dự kiến.

### 3.3. Enum số và enum kết hợp

JSON Schema có thể mô tả `enum` của giá trị số:

```json
{
  "type": "integer",
  "enum": [1, 2, 3]
}
```

Nhưng với hợp đồng tool mà mô hình AI phải tự điền đối số, **chuỗi có nghĩa rõ ràng** thường dễ đọc, dễ kiểm tra và tránh nhầm đơn vị hơn số mã nội bộ. Khi đổi hoặc thêm giá trị enum, cần kiểm thử khả năng xử lý của client cũ và logic server: một nhánh `switch` xử lý tập enum đóng có thể chưa biết giá trị mới.

## 4. Biểu diễn danh sách và phần tử trong danh sách

Một trường danh sách dùng `type: "array"`. Keyword `items` mô tả **schema của từng phần tử**, không phải schema của toàn bộ mảng.

### 4.1. Mảng chuỗi đơn giản

Ví dụ tool tìm sản phẩm theo nhiều thẻ:

```json
{
  "type": "array",
  "items": {
    "type": "string",
    "minLength": 1
  },
  "minItems": 1,
  "maxItems": 5,
  "uniqueItems": true
}
```

Kết quả: `["java", "spring-ai"]` phù hợp; `[]` không phù hợp vì ít hơn một phần tử; `["java", "java"]` không phù hợp vì `uniqueItems: true`. Nếu nghiệp vụ không cần các giá trị duy nhất, không nên bật `uniqueItems` một cách máy móc.

### 4.2. Mảng đối tượng

Với `packages`, mỗi phần tử vừa có mã `sku` vừa có `quantity` và `fragile` tùy chọn:

```json
{
  "type": "array",
  "minItems": 1,
  "items": {
    "type": "object",
    "properties": {
      "sku": { "type": "string" },
      "quantity": { "type": "integer", "minimum": 1 },
      "fragile": { "type": "boolean" }
    },
    "required": ["sku", "quantity"],
    "additionalProperties": false
  }
}
```

Dữ liệu hợp lệ:

```json
[
  { "sku": "BOOK-01", "quantity": 2 },
  { "sku": "CUP-02", "quantity": 1, "fragile": true }
]
```

Dữ liệu không hợp lệ:

```json
[
  { "sku": "BOOK-01", "quantity": "2" },
  { "sku": "CUP-02" }
]
```

Trong phần tử đầu, `quantity` là chuỗi thay vì số nguyên. Trong phần tử sau, `quantity` bị thiếu. Một parser Java có thể cố ép kiểu ở một số cấu hình, nhưng **không nên xem ép kiểu ngầm là hợp đồng**: tool phải xử lý hoặc từ chối dữ liệu không đáp ứng schema đã công bố.

### 4.3. Giới hạn kích thước danh sách

`minItems` và `maxItems` giúp công bố phạm vi hợp lý, nhưng backend còn phải **giới hạn tổng chi phí xử lý**. Mười phần tử với số lượng tối đa một nghìn có thể gây tải khác xa một phần tử có số lượng một.

Nên xác định thêm:

- Giới hạn số phần tử mỗi lời gọi và giới hạn số lượng ở từng phần tử.
- Quy tắc xử lý SKU trùng: gộp số lượng, từ chối hay giữ nguyên các dòng?
- Quy tắc xử lý phần tử `null` nếu schema không cho phép `null`.
- Tổng kích thước payload, thời gian xử lý và số lượt gọi tool trong một phiên.
- Hành vi khi mảng không có phần tử: cho phép `[]` hay yêu cầu ít nhất một phần tử?

## 5. Biểu diễn đối tượng lồng nhau

`type: "object"` kết hợp `properties` mô tả một nhóm trường có ý nghĩa chung. Nếu trường con lại là đối tượng hoặc mảng, schema có thể **lồng nhiều cấp**.

### 5.1. Sơ đồ cấu trúc

```text
estimate_shipping.arguments (object)
├── serviceLevel (enum string)                  [required]
├── packages (array)                            [required]
│   └── item (object)
│       ├── sku (string)                        [required per item]
│       ├── quantity (integer)                  [required per item]
│       └── fragile (boolean)                   [optional per item]
├── destination (object)                        [required]
│   ├── countryCode (enum string)               [required]
│   ├── city (string)                           [required]
│   ├── addressLine1 (string)                   [required]
│   └── apartment (string)                      [optional]
└── promoCode (string)                          [optional]
```

Đây là lý do cần đặt `required` đúng cấp. `destination` xuất hiện trong `required` ở gốc, còn `countryCode`, `city` và `addressLine1` xuất hiện trong `required` của **destination**.

### 5.2. Một đối tượng lồng nhau hợp lệ

```json
{
  "countryCode": "VN",
  "city": "Đà Nẵng",
  "addressLine1": "32 Nguyễn Văn Linh"
}
```

Không có `apartment` vẫn hợp lệ. Ngược lại:

```json
{
  "countryCode": "VN",
  "addressLine1": "32 Nguyễn Văn Linh",
  "postalBox": "P-18"
}
```

Dữ liệu này **thiếu `city`** và có thêm `postalBox` không được khai báo trong schema đặt `additionalProperties: false`.

### 5.3. Vì sao không truyền toàn bộ địa chỉ dưới dạng string?

Một chuỗi như `"32 Nguyễn Văn Linh, Đà Nẵng, Việt Nam"` dễ đọc với con người nhưng khó kiểm tra country, city, độ dài và quy tắc nghiệp vụ. Đối tượng có trường riêng giúp:

- Mô hình được hướng dẫn điền thông tin có cấu trúc.
- Server dễ báo lỗi theo đường dẫn trường, ví dụ `destination.city`.
- Tách địa chỉ giao hàng khỏi mã quốc gia hay hướng dẫn tầng/phòng.
- Mở rộng có kiểm soát bằng trường tùy chọn khi cần.
- Không phải phân tích tự do một câu văn để suy ra quyền hay địa chỉ.

Tuy vậy, không phải càng lồng nhiều cấp càng tốt. Một schema quá sâu hoặc quá nhiều lựa chọn có thể khiến mô hình tạo sai đối số, làm khó client cũ và tăng chi phí xử lý. Hãy tách tool khi một tác vụ thực chất bao gồm nhiều thao tác nghiệp vụ không liên quan.

## 6. Giá trị tùy chọn: thiếu trường, null, rỗng và default

Đây là phần dễ gây lỗi nhất khi ánh xạ JSON Schema sang Java.

### 6.1. Trường không nằm trong `required`

Ở cấp gốc:

```json
{
  "type": "object",
  "properties": {
    "serviceLevel": { "type": "string" },
    "promoCode": { "type": "string" }
  },
  "required": ["serviceLevel"],
  "additionalProperties": false
}
```

Với schema này, `{"serviceLevel":"EXPRESS"}` **hợp lệ** vì `promoCode` được phép vắng mặt. Nhưng `{"serviceLevel":"EXPRESS","promoCode":null}` **không hợp lệ** vì `promoCode` nếu đã có mặt phải là `string`.

**Tùy chọn** trả lời câu hỏi “trường có thể không xuất hiện không?”. **Nullable** trả lời “nếu trường xuất hiện, giá trị `null` có được chấp nhận không?”. Hai câu hỏi độc lập.

### 6.2. Khi thật sự muốn cho phép null

Trong JSON Schema hiện đại, có thể biểu diễn một chuỗi hoặc null:

```json
{
  "type": ["string", "null"],
  "maxLength": 100
}
```

Nếu không nằm trong `required`, trường này được phép **vắng mặt**, hoặc **có mặt với string**, hoặc **có mặt với null**. Chỉ dùng nullable khi cần phân biệt các tình huống này và biết chắc client/SDK hỗ trợ kiểu schema đã chọn. Một số bộ phát sinh/tiêu thụ schema hoặc công cụ AI có thể hỗ trợ tập keyword hạn chế; nên kiểm thử tính tương thích thay vì giả định mọi phiên bản xử lý tốt `type` dạng mảng.

### 6.3. Chuỗi rỗng không giống thiếu trường

Với `{"type":"string"}`, giá trị `""` vẫn là chuỗi hợp lệ về mặt kiểu dữ liệu. Nếu không cho rỗng, thêm `minLength: 1`, nhưng vẫn cần xét dấu cách: `"   "` có độ dài lớn hơn 1. Nghiệp vụ nên chuẩn hóa hoặc kiểm tra `isBlank()` tương ứng.

| Dữ liệu gửi | `promoCode` có mặt? | Hợp lệ nếu type chỉ là string? | Ý nghĩa nên thiết kế |
| --- | --- | --- | --- |
| Không có khóa `promoCode` | Không | Có, nếu trường không `required` | Không áp mã khuyến mại. |
| `"promoCode": "SAVE10"` | Có | Có | Thử áp mã được gửi. |
| `"promoCode": null` | Có | Không | Chỉ nhận nếu schema công khai cho phép null. |
| `"promoCode": ""` | Có | Có về kiểu, trừ khi có `minLength` | Nên từ chối hoặc chuẩn hóa rõ ràng theo nghiệp vụ. |
| `"promoCode": 10` | Có | Không | Sai kiểu dữ liệu; không tự suy ra chuỗi. |

### 6.4. Keyword `default` không có nghĩa server sẽ tự điền

Ví dụ:

```json
{
  "type": "boolean",
  "default": false
}
```

Keyword `default` là **metadata diễn đạt giá trị mong muốn**, không bắt buộc một JSON Schema validator tự chèn trường thiếu vào request. Vì vậy, nếu `packages[].fragile` vắng mặt, Java service phải chủ động diễn giải là `false` nếu đó là quy tắc đã công bố.

Thực hành nhất quán là:

1. Công bố quy tắc mặc định trong mô tả hợp đồng.
2. Thực thi mặc định ở server/service.
3. Kiểm thử lời gọi **không chứa trường** và lời gọi **chứa giá trị tường minh**.
4. Tránh đổi giá trị mặc định của tool đã triển khai mà không xử lý tương thích client cũ.

### 6.5. Java `Optional<T>` không phải lúc nào cũng cần thiết

Trong Java, có thể dùng kiểu nullable như `String promoCode` cho tham số tùy chọn và kiểm tra `promoCode == null`. Cũng có thể dùng `Optional<String>` ở lớp nghiệp vụ, nhưng **khả năng ánh xạ `Optional<T>` sang JSON Schema và deserializer cụ thể phụ thuộc framework**.

Không nên cho rằng chỉ thay `String` bằng `Optional<String>` sẽ khiến schema được sinh ra đúng ý định. Hãy luôn kiểm tra kết quả `tools/list` và thử gọi tool với trường bị lược bỏ, `null` và giá trị hợp lệ.

## 7. Ánh xạ sang Spring AI `@Tool` và Java

Dưới đây là mã minh họa một MCP tool Java. `QuoteService` và `QuoteResult` là kiểu nghiệp vụ tự xây trong ứng dụng; chúng không thuộc MCP SDK.

```java
import java.util.List;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Service;

@Service
public class ShippingTools {

    public enum ServiceLevel {
        STANDARD, EXPRESS
    }

    public record PackageLine(
            String sku,
            Integer quantity,
            Boolean fragile
    ) {}

    public record Destination(
            String countryCode,
            String city,
            String addressLine1,
            String apartment
    ) {}

    public record QuoteResult(
            String currency,
            long estimatedAmount,
            String serviceLevel
    ) {}

    private final QuoteService quoteService;

    public ShippingTools(QuoteService quoteService) {
        this.quoteService = quoteService;
    }

    @Tool(
        name = "estimate_shipping",
        description = "Báo giá vận chuyển cho một địa chỉ và danh sách kiện hàng"
    )
    public QuoteResult estimateShipping(
            @ToolParam(description = "STANDARD hoặc EXPRESS")
            ServiceLevel serviceLevel,

            @ToolParam(description = "Danh sách kiện hàng cần báo giá")
            List<PackageLine> packages,

            @ToolParam(description = "Địa chỉ nhận hàng")
            Destination destination,

            @ToolParam(
                description = "Mã khuyến mại, có thể bỏ qua",
                required = false
            )
            String promoCode) {

        validate(serviceLevel, packages, destination, promoCode);
        return quoteService.preview(
                serviceLevel, packages, destination, promoCode);
    }

    private void validate(
            ServiceLevel serviceLevel,
            List<PackageLine> packages,
            Destination destination,
            String promoCode) {

        if (serviceLevel == null) {
            throw new IllegalArgumentException("Thiếu serviceLevel");
        }

        if (packages == null || packages.isEmpty() || packages.size() > 10) {
            throw new IllegalArgumentException("Cần từ 1 đến 10 kiện hàng");
        }

        for (PackageLine line : packages) {
            if (line == null || line.sku() == null
                    || !line.sku().matches("[A-Z0-9-]{3,32}")
                    || line.quantity() == null
                    || line.quantity() < 1 || line.quantity() > 1000) {
                throw new IllegalArgumentException("Kiện hàng không hợp lệ");
            }
            // Boolean.TRUE.equals(line.fragile()) => thiếu/null được hiểu false.
        }

        if (destination == null
                || !List.of("VN", "SG").contains(destination.countryCode())
                || destination.city() == null
                || destination.city().isBlank()
                || destination.addressLine1() == null
                || destination.addressLine1().isBlank()) {
            throw new IllegalArgumentException("Địa chỉ không hợp lệ");
        }

        if (destination.apartment() != null
                && destination.apartment().length() > 100) {
            throw new IllegalArgumentException("Apartment quá dài");
        }

        if (promoCode != null
                && !promoCode.matches("[A-Z0-9]{3,20}")) {
            throw new IllegalArgumentException("Mã khuyến mại không hợp lệ");
        }
    }
}
```

Mẫu này có hai lớp bảo vệ:

- **Metadata/schema**: `ServiceLevel` gợi ý một enum; `List<PackageLine>` thể hiện danh sách đối tượng; `Destination` là object lồng nhau; `@ToolParam(required = false)` biểu thị `promoCode` tùy chọn ở **tham số method**.
- **Kiểm tra nghiệp vụ tại server**: đảm bảo số kiện, số lượng, định dạng SKU, quốc gia được hỗ trợ, các trường bắt buộc trong destination và mã khuyến mại hợp lệ trước khi tính giá.

Một số điều **chưa thể kết luận chỉ từ mã Java**:

1. Các field của Java `record` bên trong `Destination` và `PackageLine` có được generator đánh dấu `required` chính xác như schema mục tiêu hay không.
2. `minItems`, `maxItems`, `minimum`, `pattern` và `additionalProperties: false` có được generator tự sinh hoặc SDK thực thi ở transport layer hay không.
3. Khi thiếu `fragile` hoặc `apartment`, SDK/Jackson tạo đối tượng như thế nào.
4. Một enum sai giá trị bị từ chối trước khi vào method hay được ánh xạ theo một tùy chỉnh nào đó.

**Hãy kiểm tra schema thực tế** trong `tools/list`, rồi bổ sung cơ chế định nghĩa schema hoặc validation cụ thể mà phiên bản Spring AI/MCP SDK hỗ trợ khi phải đáp ứng một hợp đồng cố định. `@ToolParam(required = false)` ở tham số ngoài **không tự chứng minh** field tùy chọn trong record lồng nhau cũng được công bố là tùy chọn. Nếu cần kiểm soát chặt các trường lồng nhau, có thể dùng DTO/annotation tương ứng với cơ chế tạo schema của dự án hoặc cung cấp schema tường minh qua API callback được phiên bản hỗ trợ.

### Đăng ký tool cho Spring AI MCP Server

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ShippingToolConfiguration {

    @Bean
    ToolCallbackProvider shippingTools(ShippingTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Khi dùng Spring AI MCP Server starter phù hợp, tool callbacks có thể được công bố qua MCP. Ở phía ứng dụng host, MCP Client có thể nhận callback rồi đưa những tool được duyệt vào `ChatClient`. Chỉ đăng ký callback không bảo đảm mô hình sẽ luôn chọn công cụ đó; muốn kiểm thử chắc chắn, hãy gọi trực tiếp `tools/list` và `tools/call` bằng MCP Client/Inspector.

## 8. Kiểm tra schema thực sự công bố qua `tools/list`

Dữ liệu mà Java code **định nói** và dữ liệu mà MCP Client **thực nhận** có thể khác nhau. Vì thế, sau khi khởi động MCP Server, thực hiện:

1. MCP Client kết nối qua STDIO hoặc HTTP và hoàn tất `initialize` theo giao thức.
2. Gọi `tools/list`; tìm tool `estimate_shipping`.
3. Đọc `inputSchema` từ response, không chỉ xem annotation trong IDE.
4. Đối chiếu từng kiểu dữ liệu, enum, `required`, `items` và schema nested.
5. Thử `tools/call` với dữ liệu hợp lệ và sai ở từng cấp.
6. Kiểm tra những trường không được schema mô tả không thể gây hành vi ngoài dự kiến tại service.

Một request `tools/list` sau khi khởi tạo có thể có hình dạng:

```json
{
  "jsonrpc": "2.0",
  "id": 22,
  "method": "tools/list",
  "params": {}
}
```

Kết quả chứa mảng tool có `name`, `description` và `inputSchema`; phần schema của `estimate_shipping` nên được đánh giá theo các điều kiện:

| Câu hỏi | Kỳ vọng theo hợp đồng mục tiêu |
| --- | --- |
| Gốc có phải `object`? | Có, các đối số là một JSON object. |
| `serviceLevel` có enum không? | Có, hai lựa chọn ổn định. |
| `packages` có `items` mô tả object không? | Có, ít nhất có `sku` và `quantity`. |
| `destination` có `properties` lồng nhau? | Có, country/city/address. |
| `promoCode` có nằm trong `required` gốc? | Không. |
| `apartment` có nằm trong `required` của destination? | Không. |
| `fragile` có nằm trong `required` của PackageLine? | Không. |
| Các giới hạn nghiệp vụ có được công bố? | Càng đầy đủ càng tốt; nếu thiếu trong schema cần kiểm tra ở service và xem xét bổ sung schema. |

Không chỉ nhìn thấy từ khóa `"type": "object"` rồi kết luận đã xong. Một schema có đối tượng lồng nhau nhưng đánh dấu mọi trường là bắt buộc sẽ **không thể hiện đúng** yêu cầu giá trị tùy chọn.

### Khi dùng `$defs` và `$ref`

JSON Schema cho phép tái sử dụng một định nghĩa bằng `$defs` và `$ref` ở những phiên bản/dialect hỗ trợ. Ví dụ rút gọn:

```json
{
  "type": "object",
  "properties": {
    "destination": { "$ref": "#/$defs/address" }
  },
  "required": ["destination"],
  "$defs": {
    "address": {
      "type": "object",
      "properties": {
        "city": { "type": "string" }
      },
      "required": ["city"]
    }
  }
}
```

Cách này giảm lặp schema lớn nhưng không phải MCP Client, công cụ AI hay SDK nào cũng xử lý mọi kiểu tham chiếu giống nhau. Với một schema đơn giản hoặc khi client chỉ hỗ trợ một tập con, có thể cần **nội tuyến hóa schema** sau khi xác minh khả năng tương thích. Không dựa vào việc JSON Schema nói chung hỗ trợ một keyword để suy ra môi trường MCP cụ thể đã hỗ trợ đầy đủ keyword đó.

## 9. Validation: JSON Schema không thay thế kiểm tra nghiệp vụ

Ngay cả khi request đã được xác nhận là phù hợp schema, server vẫn cần kiểm tra những điều kiện **không được xác định đầy đủ bằng kiểu dữ liệu**.

### Ví dụ: đối số hợp lệ nhưng không có quyền

Một request có `countryCode="VN"`, hai kiện hàng và địa chỉ hợp lệ về cấu trúc vẫn có thể bị từ chối nếu người dùng không được phép xem giá dành cho một hợp đồng khách hàng cụ thể. **Danh tính phải lấy từ cơ chế xác thực đáng tin cậy của server**, không lấy từ trường `userId` do mô hình tự điền.

### Ví dụ: tham số tự mâu thuẫn

`packages` có thể chứa cùng SKU hai lần. Schema cho phép mảng gồm hai object khác nhau, nhưng nghiệp vụ cần quyết định **gộp số lượng**, **giữ các dòng riêng** hay **từ chối trùng**. `uniqueItems` so sánh phần tử JSON, không tự hiểu “hai phần tử có cùng `sku` nhưng `quantity` khác” là trùng nghiệp vụ.

### Ví dụ: đơn vị tiền và số lượng

`"quantity": 2` là số nguyên hợp lệ, nhưng chưa chứng minh số lượng tồn kho đáp ứng. Một trường `weight` là số dương chưa xác định **đơn vị gram hay kilogram** nếu description và tên trường không nói rõ. Tránh định nghĩa schema mơ hồ rồi dùng sự suy diễn của mô hình làm logic nghiệp vụ.

### Một quy trình xử lý an toàn

```mermaid
flowchart TD
    A["MCP tools/call"] --> B{"Tên tool được phép?"}
    B -->|Không| E1["Từ chối"]
    B -->|Có| C{"Schema và dữ liệu hợp lệ?"}
    C -->|Không| E2["Lỗi validation có kiểm soát"]
    C -->|Có| D{"Principal và quyền nghiệp vụ hợp lệ?"}
    D -->|Không| E3["Từ chối truy cập"]
    D -->|Có| F["Áp default và kiểm quy tắc liên trường"]
    F --> G["Tính báo giá"]
    G --> H["Chỉ trả thông tin được phép"]
```

Lỗi phải giúp client hiểu yêu cầu sai ở đâu nhưng không được lộ token, dữ liệu người dùng khác, stack trace hoặc thông tin hệ thống nội bộ. Với tool ghi dữ liệu, thêm yêu cầu xác nhận và chống thực thi lặp theo nghiệp vụ; schema hợp lệ không tự chứng minh việc thực thi là an toàn.

## 10. Kiểm thử các tình huống quan trọng

Một bộ kiểm thử hợp đồng tốt cần kiểm tra **đối số tại biên schema**, **cách ánh xạ vào Java** và **quy tắc thực thi tại server**. Chạy unit test Java là có ích, nhưng ít nhất một kiểm thử tích hợp cần đi qua **MCP Client → MCP Server → tool callback** để chứng minh schema công bố hoạt động như dự kiến.

| Trường hợp | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| Enum hợp lệ | `serviceLevel="EXPRESS"` | Chấp nhận. |
| Enum khác chữ hoa/thường | `serviceLevel="express"` | Từ chối hoặc lỗi parse có kiểm soát; không tự đổi mức dịch vụ âm thầm. |
| Enum không biết | `serviceLevel="OVERNIGHT"` | Bị từ chối vì ngoài tập lựa chọn. |
| Danh sách hợp lệ | `packages` chứa 1–10 item đúng kiểu | Chấp nhận nếu nghiệp vụ cho phép. |
| Danh sách rỗng | `packages=[]` | Từ chối theo `minItems: 1` hoặc validation nghiệp vụ. |
| Danh sách quá dài | 11 kiện hàng | Từ chối và không xử lý một phần âm thầm. |
| Item không đủ trường | `{"sku":"BOOK-01"}` | Từ chối do thiếu `quantity`. |
| Item sai kiểu | `{"sku":"BOOK-01","quantity":"2"}` | Từ chối hoặc lỗi ánh xạ an toàn theo hợp đồng, không lệ thuộc ép kiểu ngầm. |
| Item `null` | `packages=[null]` | Từ chối khi `items` chỉ cho phép object. |
| Item có field lạ | `{"sku":"BOOK-01","quantity":2,"admin":true}` | Không dùng field lạ; nếu `additionalProperties:false` được thực thi thì từ chối. |
| Đối tượng lồng nhau thiếu field | `destination` không có `city` | Từ chối. |
| Đối tượng lồng nhau có trường tùy chọn | `destination` có `apartment` string hợp lệ | Chấp nhận. |
| Đối tượng lồng nhau không có trường tùy chọn | Không gửi `apartment` | Chấp nhận, không sinh lỗi thiếu trường. |
| Tùy chọn ở cấp gốc bị lược bỏ | Không gửi `promoCode` | Chấp nhận; không áp khuyến mại. |
| `promoCode` là `null` | Gửi `"promoCode":null` | Từ chối nếu schema chỉ cho phép string; có thể cho phép nếu đã khai báo nullable. |
| `promoCode` rỗng | `promoCode=""` | Từ chối nếu nghiệp vụ không cho rỗng. |
| Boolean tùy chọn | Bỏ qua `fragile` | Nghiệp vụ áp mặc định false rõ ràng. |
| Chỉ thay mô tả schema | Description có thay đổi | Kiểm thử mô hình có chọn tool và điền trường đúng không. |
| Quyền dữ liệu | Request đúng schema nhưng ngoài tenant | Từ chối tại service; không trả thông tin ngoài quyền. |
| Trường bất ngờ trong response | Service trả giá kèm secret/debug | Chặn hoặc lọc theo hợp đồng đầu ra. |

### Pseudotest mức hợp đồng

```text
Given: MCP Server công bố tool estimate_shipping
And:   MCP Client đã initialize

When:  Client gọi tools/list
Then:  inputSchema có serviceLevel enum ["STANDARD","EXPRESS"]
And:   packages là array của object có sku và quantity bắt buộc
And:   destination là object có countryCode/city/addressLine1 bắt buộc
And:   promoCode không nằm trong required ở cấp gốc

When:  Client gọi estimate_shipping với một request hợp lệ,
       không có promoCode, không có destination.apartment
Then:  Tool vẫn được thực thi và trả báo giá hợp lệ

When:  Client gọi với serviceLevel="OVERNIGHT"
Then:  Request bị từ chối có kiểm soát

When:  Client gọi với packages[0].quantity="2"
Then:  Request sai kiểu được xử lý theo chính sách validation

When:  Client gọi với một đơn không thuộc quyền truy cập
Then:  Tool bị từ chối bởi quyền nghiệp vụ, dù JSON Schema hợp lệ
```

Ở bài lab thực tế, đọc `tools/list` để xác nhận các trường đã được xuất bản **thật sự** đúng như mục tiêu, thay vì chỉ so khớp file schema viết tay.

## 11. Tương thích phiên bản khi thay đổi enum, mảng và optional

MCP dùng hợp đồng chung nhưng **không tự biến một thay đổi schema phá vỡ tương thích thành tương thích ngược**. Một client cũ có thể lưu tên tool/schema hoặc mô hình đã được điều chỉnh cho cách điền đối số cũ.

| Thay đổi trên tool đã công bố | Nguy cơ | Cách xử lý |
| --- | --- | --- |
| Thêm `promoCode` tùy chọn, không thay hành vi mặc định | Thường thấp | Vẫn kiểm thử client cũ không gửi trường mới. |
| Đổi `promoCode` thành bắt buộc | Cao | Client cũ thiếu trường; cần giữ hợp đồng cũ hoặc tạo tool mới. |
| Thêm `apartment` tùy chọn vào destination | Thường thấp | Giữ cách xử lý nếu trường vắng; kiểm thử DTO/schema generator. |
| Đổi `destination` từ string sang object | Cao | Request cũ sai kiểu; phát hành tool mới hoặc adapter rõ ràng. |
| Đổi `packages` từ object đơn sang array | Cao | Tất cả client gửi object cũ có thể hỏng. |
| Thêm giá trị `SAME_DAY` vào enum | Có điều kiện | Server hỗ trợ nhưng client strict hoặc prompt cũ chưa biết; kiểm thử từng nhóm. |
| Đổi `EXPRESS` thành `FAST` | Cao | Client cũ vẫn gửi giá trị bị xóa. |
| Đổi cách tính `quantity` hoặc đơn vị tiền nhưng giữ kiểu | Cao về ngữ nghĩa | Client có thể đọc dữ liệu thành công mà xử lý sai. |
| Từ chấp nhận field lạ sang `additionalProperties:false` | Có điều kiện | Client cũ có thể đang gửi metadata ngoài schema. |
| Đổi mặc định `fragile` từ false sang true | Cao về nghiệp vụ | Request cũ không gửi trường sẽ có kết quả khác. |

Khi có thay đổi lớn, cân nhắc công bố tool `estimate_shipping_v2` và duy trì adapter `estimate_shipping` trong thời gian các client cũ còn được hỗ trợ. Đối với thay đổi nhỏ, vẫn cần kiểm thử trực tiếp phiên bản client cũ với server mới.

Đừng chỉ chạy test trong tiến trình Java rồi kết luận tương thích: một MCP Client khác ngôn ngữ hoặc một `ChatClient` nhận tool callbacks qua SDK khác có thể phản ứng khác với enum mới hoặc record lồng nhau.

## 12. Bài tập thực hành

Bạn có một Spring AI MCP Server phục vụ hệ thống đặt lịch giao hàng. Hãy thiết kế tool `create_delivery_slot` nhận:

- `mode`: enum `HOME` hoặc `PICKUP`, bắt buộc.
- `items`: danh sách đối tượng `{"sku": "...", "quantity": ...}`, từ 1 đến 20 phần tử, bắt buộc.
- `address`: đối tượng có `countryCode`, `city` bắt buộc và `unit` tùy chọn.
- `instructions`: chuỗi tùy chọn, tối đa 200 ký tự.
- `contact`: đối tượng chứa `name` bắt buộc và `phone` tùy chọn.

**Yêu cầu:**

1. Viết `inputSchema` dạng object có `properties`, `required` đúng từng cấp, `enum`, `array`/`items` và giới hạn độ dài/số phần tử.
2. Cho ba payload hợp lệ, trong đó ít nhất một payload bỏ `instructions` và `address.unit`.
3. Cho ba payload sai: enum không hỗ trợ, danh sách rỗng và thiếu field bắt buộc trong một đối tượng lồng nhau.
4. Đề xuất các Java `record`/enum và method `@Tool` phù hợp; ghi rõ cách kiểm tra schema do Spring AI thật sự xuất bản.
5. Phân tích sự khác nhau giữa `instructions` vắng mặt, `instructions: null` và `instructions: ""`.
6. Giải thích vì sao tool thực hiện **đặt lịch thật** cần thêm kiểm quyền, xác nhận theo nghiệp vụ và chống tạo lịch trùng khi retry sau timeout.

**Tiêu chí đạt:** schema mô tả được cả bốn kiểu dữ liệu trọng tâm (enum, array, nested object, optional); `required` được đặt đúng cấp; Java và JSON Schema nhất quán ở mức đã kiểm thử; service không dựa vào nội dung do mô hình tạo ra để xác lập danh tính/quyền.

## Ghi nhớ

Đối với MCP tool của Spring AI, **`enum` khóa tập giá trị**, **`array` và `items` định nghĩa danh sách**, **`object` cùng `properties` mô tả cấu trúc lồng nhau**, còn **`required` quyết định trường nào không được bỏ qua tại từng cấp**. **Tùy chọn**, **nullable**, **rỗng** và **default** có ý nghĩa khác nhau. Java `@Tool`/`@ToolParam` giúp công bố hợp đồng cho MCP Client và `ChatClient`, nhưng cần kiểm tra `inputSchema` thực tế qua `tools/list`, kiểm thử `tools/call` và tiếp tục áp validation cùng phân quyền tại server.
