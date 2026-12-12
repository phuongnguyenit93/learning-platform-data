# Thay đổi trường bắt buộc, giá trị mặc định hoặc khả năng nhận null

Một thay đổi nhỏ trong cấu trúc JSON có thể làm hỏng tích hợp giữa hai dịch vụ dù endpoint vẫn giữ nguyên URL và HTTP status. Đổi một trường từ bắt buộc sang tùy chọn, thêm giá trị mặc định hoặc cho phép giá trị `null` đều ảnh hưởng đến cách consumer gửi dữ liệu, cách provider diễn giải request và cách consumer đọc response.

Khi tiến hóa hợp đồng, cần tách ba câu hỏi:

1. **Trường có bắt buộc xuất hiện không?** Một thuộc tính bị bỏ khỏi JSON có được chấp nhận không?
2. **Nếu trường không xuất hiện, giá trị nào được áp dụng?** Có mặc định ở consumer, provider hay cả hai không?
3. **Nếu trường xuất hiện với giá trị null, hệ thống xử lý thế nào?** Null được chấp nhận, bị từ chối hay được coi như không gửi?

Ba trạng thái **có giá trị**, **không xuất hiện** và **xuất hiện với null** không thể mặc định xem là tương đương. Bài học thuộc chương **Tiến hóa hợp đồng**, trong module thực hành contract testing Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Mục tiêu là thay đổi schema có kiểm soát, viết contract phản ánh đúng hành vi và phát hiện breaking change trước khi triển khai độc lập các dịch vụ.

## 1. Ba trạng thái của một trường JSON

Xét request tạo đơn hàng:

```json
{
  "customerId": "cus-42",
  "quantity": 2,
  "deliveryNote": "Giao giờ hành chính"
}
```

Giả sử `deliveryNote` là trường có thể không cần. Có ít nhất ba cách biểu diễn:

**Trường có giá trị**

```json
{
  "deliveryNote": "Giao giờ hành chính"
}
```

**Trường không xuất hiện**

```json
{}
```

**Trường xuất hiện nhưng là null**

```json
{
  "deliveryNote": null
}
```

Ứng dụng có thể diễn giải ba trường hợp này khác nhau:

| Dạng JSON | Ý nghĩa có thể có | Câu hỏi phải chốt trong hợp đồng |
|---|---|---|
| Có chuỗi | Consumer cung cấp chỉ dẫn cụ thể | Chuỗi rỗng có hợp lệ không? Có giới hạn độ dài không? |
| Không có trường | Consumer không cung cấp chỉ dẫn | Provider dùng mặc định, bỏ qua hay từ chối? |
| Có null | Consumer chủ động biểu thị không có giá trị, hoặc serializer đã phát null | Null có tương đương với bỏ trường không? |
| Có giá trị mặc định tường minh | Consumer gửi một giá trị cụ thể như chuỗi rỗng | Có khác với provider tự áp dụng mặc định không? |

Không nên dùng từ “optional” mà không giải thích rõ nó có nghĩa gì. Trong tài liệu API, optional thường nói về **việc trường có thể vắng mặt**; nullable nói về **việc trường có thể hiện diện với giá trị null**. Một trường có thể optional nhưng không nullable, hoặc bắt buộc nhưng nullable.

## 2. Bắt buộc và nullable là hai chiều độc lập

Một trường có hai thuộc tính cần xem xét:

- **Presence (sự hiện diện):** JSON object có bắt buộc chứa key đó không?
- **Nullability (khả năng nhận null):** nếu key xuất hiện, giá trị có được phép là null không?

Có thể biểu diễn bốn tổ hợp:

| Presence | Nullable | Các payload điển hình | Diễn giải |
|---|---|---|---|
| Bắt buộc | Không | `{"name":"Lan"}` | Phải có key và giá trị không null |
| Bắt buộc | Có | `{"name":null}` hoặc `{"name":"Lan"}` | Key phải có; null là một giá trị được phép |
| Tùy chọn | Không | `{}` hoặc `{"name":"Lan"}` | Có thể bỏ key; nếu gửi thì phải có giá trị không null |
| Tùy chọn | Có | `{}`, `{"name":null}` hoặc `{"name":"Lan"}` | Có thể bỏ key hoặc gửi null |

Một schema rõ ràng cần mô tả cả hai chiều, không chỉ ghi “field optional”.

### Ví dụ JSON Schema

Với JSON Schema, danh sách `required` kiểm soát sự hiện diện; kiểu dữ liệu kiểm soát giá trị null.

```json
{
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string"
    },
    "deliveryNote": {
      "type": ["string", "null"]
    }
  },
  "required": ["customerId"]
}
```

Ở đây `customerId` bắt buộc và không nullable. `deliveryNote` không nằm trong `required`, nên có thể vắng mặt; kiểu của nó cho phép chuỗi hoặc null.

Trong OpenAPI 3.0, khả năng nullable thường được biểu diễn bằng `nullable: true` cùng với `required` ở cấp object. OpenAPI 3.1 dựa trên JSON Schema hiện đại hơn, nên có thể dùng union type như `type: ["string", "null"]`. Cần dùng đúng cú pháp theo phiên bản OpenAPI mà dự án công bố.

**Lưu ý:** từ khóa `default` trong JSON Schema/OpenAPI thường là metadata mô tả giá trị mặc định. Không nên giả định mọi validator hoặc Jackson tự động điền giá trị đó vào object. Hành vi thực tế phải được cài đặt và kiểm thử trong ứng dụng.

## 3. Giá trị mặc định thuộc về đâu?

“Trường có default” có thể mô tả nhiều hành vi khác nhau:

1. **Consumer tự điền default trước khi gửi:** JSON luôn chứa trường, dù người dùng không nhập.
2. **Provider áp dụng default khi request bỏ trường:** consumer cũ không cần biết giá trị mặc định.
3. **Schema ghi chú default:** tài liệu nói giá trị đề xuất, nhưng runtime không tự áp dụng.
4. **Database có default:** chỉ có hiệu lực khi câu lệnh insert bỏ cột theo cách phù hợp; gửi SQL NULL có thể không kích hoạt default.
5. **Business layer chuẩn hóa:** provider chuyển trường vắng mặt thành một giá trị nội bộ trước khi xử lý.

Các vị trí này không tương đương. Nếu consumer và provider đều tự áp dụng default nhưng khác giá trị, cùng một request có thể dẫn tới hai kết quả nghiệp vụ khác nhau.

### Ví dụ: phương thức giao hàng

Giả sử request mới có trường `deliveryMethod`, và provider muốn mặc định là `STANDARD` nếu consumer không gửi.

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

Provider chuẩn hóa request thành:

```json
{
  "customerId": "cus-42",
  "quantity": 2,
  "deliveryMethod": "STANDARD"
}
```

Nếu consumer gửi rõ `deliveryMethod: "EXPRESS"`, provider phải giữ lựa chọn đó. Còn nếu consumer gửi `deliveryMethod: null`, cần quyết định riêng: coi null như không gửi, từ chối, hay giữ null trong mô hình domain.

Một default chỉ có ý nghĩa khi xác định rõ **điều kiện kích hoạt**: trường vắng mặt, trường null, chuỗi rỗng, hay tất cả các trường hợp đó.

## 4. Thay đổi có thể tương thích hoặc phá vỡ như thế nào?

Không có quy tắc đơn giản rằng “thêm field luôn an toàn” hoặc “optional luôn backward compatible”. Tác động phụ thuộc chiều giao tiếp và hành vi thực tế của consumer/provider.

| Thay đổi | Tác động thường gặp | Điều cần kiểm tra |
|---|---|---|
| Response: bỏ một field bắt buộc mà consumer đọc | Breaking change | Consumer có yêu cầu field đó trong Pact không? |
| Request: provider bắt đầu yêu cầu field mà consumer cũ không gửi | Breaking change | Pact cũ có payload thiếu field không? |
| Request: provider cho phép bỏ một field trước đây bắt buộc | Thường mở rộng khả năng nhận, nhưng có thể đổi nghiệp vụ do default | Default có an toàn và nhất quán không? |
| Response: provider thêm field mới | Thường tương thích nếu consumer bỏ qua field lạ | Consumer có parser strict hoặc schema validation strict không? |
| Field từ không nullable thành nullable trong response | Có thể phá consumer không xử lý null | Consumer DTO, validation và logic có chấp nhận null không? |
| Field từ nullable thành non-null trong response | Có thể là thay đổi an toàn về dữ liệu, nhưng cần xem contract/matcher và ý nghĩa nghiệp vụ | Consumer có dựa vào null để biểu thị trạng thái không? |
| Default thay đổi | Có thể thay đổi hành vi dù schema không đổi | Các consumer bỏ field có nhận kết quả khác không? |
| Null được coi như vắng mặt | Có thể thay đổi ý nghĩa request | Consumer có chủ động gửi null để xóa giá trị không? |
| Vắng mặt được coi như null | Có thể làm thay đổi logic cập nhật hoặc validation | API có phân biệt “không đổi” và “xóa” không? |

### Chiều request và response khác nhau

- Với **request**, consumer là bên gửi dữ liệu. Nếu provider đổi từ chấp nhận thiếu trường sang bắt buộc trường đó, consumer cũ có thể không gửi và bị lỗi.
- Với **response**, provider là bên gửi dữ liệu. Nếu provider bỏ trường mà consumer phụ thuộc, consumer có thể lỗi parse hoặc nhận giá trị thiếu.
- Nếu provider bắt đầu trả null ở một field trước đây luôn có giá trị, consumer cần được kiểm tra khả năng xử lý null.
- Nếu provider thêm một field response, consumer tolerant thường có thể bỏ qua, nhưng parser hoặc schema validator strict có thể từ chối.

Phải xác định **ai sở hữu thay đổi và ai cần tương thích ngược** trước khi chọn cách sửa.

## 5. Ví dụ Spring Boot: DTO có thể làm mất khác biệt giữa absent và null

Trong Java, một DTO đơn giản:

```java
public record CreateOrderRequest(
    String customerId,
    Integer quantity,
    String deliveryNote
) {}
```

Với Jackson databind mặc định thông dụng, nếu JSON không có `deliveryNote`, record có thể nhận null. Nếu JSON có `"deliveryNote": null`, giá trị cũng là null. Như vậy DTO này không còn phân biệt được hai trạng thái.

Đối với `quantity`, dùng `Integer` thay vì `int` giúp biểu diễn trạng thái không có giá trị ở mức object. Nếu dùng primitive `int`, giá trị mặc định Java là 0, khiến code có thể nhầm trường bị bỏ với người dùng đã gửi số 0.

### Khi nào cần phân biệt absent và null?

Trong API cập nhật hồ sơ:

- Bỏ trường `phoneNumber`: không thay đổi số điện thoại hiện tại.
- Gửi `"phoneNumber": null`: xóa số điện thoại.
- Gửi chuỗi: thay số điện thoại bằng giá trị mới.

Nếu DTO chỉ có `String phoneNumber`, cả absent và explicit null có thể cùng thành null; handler không thể biết nên giữ hay xóa dữ liệu.

Khi phân biệt này có ý nghĩa, có thể dùng `JsonNode`, wrapper biểu diễn presence, custom deserializer hoặc mô hình command riêng. Ví dụ một wrapper:

```java
public record FieldValue<T>(
    boolean present,
    T value
) {}
```

Adapter/deserializer cần gán `present=false` khi key không xuất hiện, `present=true` khi key có mặt; nếu key có mặt và value là null thì giữ `present=true, value=null`. Không chỉ tạo wrapper trong test rồi bỏ qua việc tích hợp nó vào deserialization production.

## 6. Cài đặt default tường minh trong Java

Một cách an toàn là chuẩn hóa request tại một ranh giới có tên rõ ràng, thay vì dựa vào default ngầm của primitive hoặc database.

```java
public record CreateOrderRequest(
    String customerId,
    Integer quantity,
    String deliveryMethod
) {
    public CreateOrderRequest normalized() {
        String method = deliveryMethod == null
            ? "STANDARD"
            : deliveryMethod;

        return new CreateOrderRequest(
            customerId,
            quantity,
            method
        );
    }
}
```

Đoạn code trên coi cả absent và explicit null như cùng một trường hợp nếu Jackson map cả hai thành null. Nếu contract yêu cầu phân biệt hai trạng thái, cần dùng presence-aware representation trước khi gọi normalization.

Một service có thể gọi:

```java
public Order create(CreateOrderRequest request) {
    CreateOrderRequest normalized = request.normalized();

    if (normalized.customerId() == null
            || normalized.customerId().isBlank()) {
        throw new IllegalArgumentException("customerId is required");
    }

    if (normalized.quantity() == null
            || normalized.quantity() <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }

    return orderRepository.save(
        Order.create(
            normalized.customerId(),
            normalized.quantity(),
            normalized.deliveryMethod()
        )
    );
}
```

Trong ứng dụng thật, validation có thể dùng Jakarta Bean Validation và exception mapping thống nhất. Điều quan trọng là default phải nằm ở một lớp có thể kiểm thử và có ý nghĩa nghiệp vụ.

### Đừng dựa vào JsonProperty defaultValue như cơ chế runtime

`@JsonProperty(defaultValue=...)` có thể cung cấp metadata cho một số công cụ hoặc schema generation; Jackson databind không mặc định dùng thuộc tính này để tự điền mọi giá trị khi deserialize. Nếu cần default ở runtime, hãy cài đặt rõ trong constructor, factory, custom deserializer hoặc business normalization và viết test cho nó.

## 7. Validation: bắt buộc không chỉ là kiểu dữ liệu

Một trường có kiểu `String` chưa có nghĩa là bắt buộc. Một trường có kiểu `Integer` chưa có nghĩa là phải lớn hơn 0.

Ví dụ:

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotNull @Positive Integer quantity,
    String deliveryNote
) {}
```

Controller cần kích hoạt validation:

```java
@PostMapping("/orders")
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.ok(orderService.create(request));
}
```

`@NotNull` và `@NotBlank` chỉ có tác dụng khi Bean Validation được kích hoạt ở ranh giới phù hợp. Việc khai báo annotation trên DTO mà không dùng `@Valid` hoặc không có validator trong ứng dụng không tự bảo đảm request bị từ chối.

Ngoài ra, validation sau deserialize có thể không phân biệt absent và null nếu cả hai đã được map thành cùng một giá trị. Nếu hợp đồng yêu cầu “key phải xuất hiện nhưng được phép null”, cần kiểm tra sự hiện diện ở bước parse/validation thích hợp, không chỉ dựa vào `@NotNull`.

### Ba lớp kiểm soát

| Lớp | Trách nhiệm | Ví dụ |
|---|---|---|
| Schema/contract | Mô tả giao tiếp cho consumer và provider | `quantity` required, integer |
| Deserialization | Chuyển JSON thành object và xử lý null/missing theo cấu hình | Jackson mapping |
| Business validation | Kiểm tra điều kiện nghiệp vụ | `quantity > 0`, currency được hỗ trợ |

Một lớp không thay thế hoàn toàn hai lớp còn lại. Contract có thể nói field là integer nhưng không thể tự chứng minh phép tính tồn kho đúng.

## 8. Response serialization: null có bị bỏ khỏi JSON không?

Ở chiều response, cách Jackson serialize có thể làm thay đổi hợp đồng ngay cả khi DTO Java không thay đổi.

Ví dụ:

```java
public record CustomerResponse(
    String customerId,
    String middleName
) {}
```

Nếu `middleName` là null, cấu hình mặc định hoặc `@JsonInclude` có thể quyết định JSON chứa:

```json
{
  "customerId": "cus-42",
  "middleName": null
}
```

hoặc bỏ hẳn key:

```json
{
  "customerId": "cus-42"
}
```

Cấu hình:

```java
@JsonInclude(JsonInclude.Include.NON_NULL)
public record CustomerResponse(
    String customerId,
    String middleName
) {}
```

có thể khiến field null bị loại khỏi output. Đây là thay đổi ở **serialization**, không có nghĩa API input cũng bắt đầu chấp nhận hoặc từ chối null.

Consumer có thể phân biệt hai response:

- Field null: server biết field nhưng không có giá trị.
- Field absent: server không cung cấp field, hoặc field không áp dụng/không được serialize.

Nếu consumer dùng JSON Merge Patch hoặc quy ước tương tự để phân biệt “giữ nguyên” và “xóa”, sự khác biệt này có thể rất quan trọng.

## 9. Cách mô tả các trạng thái trong Pact

Pact là contract theo nhu cầu consumer: consumer test thể hiện dữ liệu mà consumer gửi hoặc cần nhận; provider verification kiểm tra implementation đáp ứng các tương tác đó.

Với HTTP Pact, giả sử consumer cần response:

```json
{
  "customerId": "cus-42",
  "middleName": null
}
```

Nếu Pact body mong đợi `middleName` là null, provider trả key bị thiếu có thể không khớp kỳ vọng. Nếu Pact mong đợi key với chuỗi, response null cũng không tương đương. Tương tự, một request Pact bỏ `deliveryNote` sẽ kiểm tra provider xử lý payload thiếu trường theo đúng hành vi mong đợi.

### Contract cho field bắt buộc

Payload ví dụ:

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

Consumer contract test phải phản ánh việc consumer thực sự gửi `quantity`. Provider verification sau đó kiểm tra implementation có xử lý tương tác này.

Nếu consumer luôn gửi `quantity`, test đó không chứng minh provider xử lý đúng request bị thiếu `quantity`. Nếu provider cần hỗ trợ trường hợp thiếu, hãy tạo interaction phù hợp hoặc test provider validation riêng.

### Contract cho field optional

Một consumer có thể bỏ trường optional:

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

Test này kiểm tra hành vi khi key vắng mặt. Nó không tự chứng minh explicit null được chấp nhận. Nếu consumer có thể gửi cả hai dạng, phải biểu diễn và kiểm tra cả hai tình huống cần hỗ trợ.

### Contract cho explicit null

Payload:

```json
{
  "customerId": "cus-42",
  "quantity": 2,
  "deliveryNote": null
}
```

Đây là một đầu vào khác với payload không có `deliveryNote`. Nếu provider từ chối null nhưng chấp nhận absent, contract cần thể hiện đúng điều đó; đừng thay null bằng cách bỏ key trong fixture rồi coi như đã kiểm tra.

### Matching rules không thay thế semantics

Pact matchers giúp cho phép các giá trị biến thiên trong phạm vi phù hợp, chẳng hạn bất kỳ chuỗi nào hoặc số nguyên. Matcher không tự quyết định nghiệp vụ “absent nghĩa là dùng default” hay “null nghĩa là xóa”. Các semantics này phải thể hiện qua interaction cụ thể, provider state và assertion/hành vi của ứng dụng.

Đối với response, Pact thường tập trung kiểm tra các trường mà consumer kỳ vọng; việc provider thêm trường có thể tương thích với consumer tolerant. Nhưng xóa một trường consumer cần, đổi kiểu dữ liệu hoặc thay nullability có thể làm verification thất bại. Hãy xem matching rules và nội dung Pact thực tế, không suy ra chỉ từ schema tài liệu.

## 10. Ví dụ consumer/provider Pact cho thay đổi default

Giả sử consumer gửi request tạo shipment và không cung cấp `deliveryMethod`. Provider phải mặc định thành `STANDARD`.

Consumer Pact interaction có thể dùng payload không chứa trường:

```json
{
  "description": "create shipment without a delivery method",
  "request": {
    "method": "POST",
    "path": "/shipments",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "orderId": "ord-501"
    }
  },
  "response": {
    "status": 201,
    "body": {
      "shipmentId": "shp-100",
      "deliveryMethod": "STANDARD"
    }
  }
}
```

Đây là fragment minh họa; tệp Pact thực tế có consumer/provider metadata và cấu trúc interaction đầy đủ.

Provider verification cần đưa provider vào state phù hợp, gửi request không có `deliveryMethod`, rồi kiểm tra response hoặc tác động thể hiện default. Nếu provider chỉ đặt default ở consumer SDK, request Pact có thể luôn chứa `STANDARD`, và provider-side test không hề chứng minh server tự áp dụng default.

Nếu API cần phân biệt explicit null:

- Interaction A: không có `deliveryMethod` → provider dùng `STANDARD`.
- Interaction B: `deliveryMethod: null` → provider trả validation error hoặc áp dụng một hành vi đã thống nhất.
- Interaction C: `deliveryMethod: "EXPRESS"` → provider giữ lựa chọn cụ thể.

Không gộp ba interaction thành một matcher rộng khiến khác biệt bị mất.

## 11. Ví dụ Spring Cloud Contract cho trường required và nullable

Spring Cloud Contract cho phép mô tả request/response contract và sinh test phía provider, đồng thời có thể tạo stub để consumer kiểm tra độc lập. Cú pháp DSL phụ thuộc phiên bản; ví dụ Groovy dưới đây minh họa body và matcher kiểu dữ liệu, còn điều kiện absent/null cần được mô tả đúng bằng payload và validation của ứng dụng.

```groovy
Contract.make {
    name "create order with required fields"

    request {
        method POST()
        url "/orders"
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "cus-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ord-501",
            status: "ACCEPTED"
        )
    }
}
```

Contract này biểu diễn request có `customerId` và `quantity` trong payload mẫu. Generated provider test sẽ kiểm tra endpoint với dữ liệu tương ứng theo cách cấu hình Spring Cloud Contract.

Nếu muốn kiểm tra request bỏ trường optional, hãy tạo contract riêng với body không có key đó và định nghĩa response mong đợi. Nếu muốn kiểm tra explicit null, tạo payload có key và giá trị null. Không thể lấy một ví dụ payload có giá trị rồi kết luận provider hỗ trợ cả absent và null.

### Contract và generated test phải kiểm tra đúng điều gì?

- Contract định nghĩa một ví dụ giao tiếp mà provider phải đáp ứng.
- Generated test gọi implementation provider theo cách cấu hình Spring Cloud Contract.
- Stub được sinh cho consumer phản ánh hành vi đã thỏa thuận.
- Business logic default/null cần được kiểm tra bằng kết quả thực tế, không chỉ bằng việc DSL có trường default hoặc schema có metadata.

Spring Cloud Contract không tự biến null thành absent hoặc tự điền default nếu ứng dụng không thực hiện hành vi đó.

## 12. Thay đổi required thành optional: quy trình an toàn

Giả sử provider trước đây yêu cầu `deliveryNote`, nhưng muốn cho phép consumer bỏ trường.

### Bước 1 — Xác định ý nghĩa khi bỏ trường

Chọn rõ một hành vi:

- Dùng giá trị mặc định.
- Không thực hiện tác vụ liên quan.
- Lấy giá trị từ cấu hình/tài khoản.
- Trả validation error (khi đó trường vẫn không thực sự optional).

### Bước 2 — Sửa provider theo hướng mở rộng

Provider mới chấp nhận cả request cũ có field và request mới không có field. Tránh đổi response hoặc side effect theo cách làm consumer cũ hiểu sai.

### Bước 3 — Viết contract cho trường hợp vắng mặt

Consumer Pact cần thể hiện request thực tế mà consumer mới sẽ gửi. Provider verification cần lấy Pact đó từ Broker. Thêm provider test cho absent nếu chưa có consumer contract tương ứng.

### Bước 4 — Giữ contract cũ trong thời gian chuyển đổi

Các consumer versions đã triển khai vẫn có thể gửi field. Provider mới phải tiếp tục xử lý đúng payload cũ.

### Bước 5 — Triển khai provider trước nếu thay đổi mở rộng tương thích

Sau khi Pact Broker có verification results phù hợp cho consumer versions liên quan, `can-i-deploy` đánh giá candidate provider vào môi trường đích. Chỉ deploy đúng artifact đã verify.

### Bước 6 — Consumer bỏ field theo kế hoạch

Consumer mới có thể ngừng gửi trường. Theo dõi versions đã triển khai và đảm bảo không còn client cần behavior cũ trước khi xóa logic liên quan.

**Làm optional ở provider thường là thay đổi mở rộng khả năng nhận**, nhưng default được áp dụng phải an toàn và không tạo side effect khác ngoài dự kiến.

## 13. Thay đổi optional thành required: thường là breaking change

Giả sử consumer cũ có thể bỏ `deliveryNote`, nhưng provider mới bắt buộc phải có trường này.

Consumer cũ gửi:

```json
{
  "customerId": "cus-42",
  "quantity": 2
}
```

Provider mới trả validation error vì thiếu `deliveryNote`. Consumer contract cũ đã thể hiện request không có trường; provider verification sẽ phát hiện mismatch nếu response status/body khác kỳ vọng.

### Cách chuyển đổi theo nhiều giai đoạn

1. **Provider chấp nhận cả hai:** nếu thiếu field, dùng default tương thích.
2. **Consumer thêm field:** publish Pact mới thể hiện giá trị cụ thể.
3. **Verify cả hai dạng:** Pact của consumer cũ và mới phải được provider đáp ứng trong giai đoạn chuyển tiếp.
4. **Triển khai consumer:** theo dõi các versions đang hoạt động trong environment.
5. **Chỉ sau khi ngừng hỗ trợ consumer cũ:** mới cân nhắc làm field required trong một API version mới hoặc theo chính sách tương thích đã công bố.

Nếu nghiệp vụ không thể cung cấp default an toàn, thay đổi required có thể cần một phiên bản API mới hoặc phối hợp phát hành đồng bộ. Không nên âm thầm làm consumer cũ nhận 400/422 sau khi provider deploy.

## 14. Thay đổi nullability: kiểm tra cả chiều vào và chiều ra

Một trường chuyển từ non-null sang nullable có thể làm consumer nhận giá trị mà code chưa xử lý.

Ví dụ trước đây response luôn có:

```json
{
  "customerId": "cus-42",
  "middleName": "An"
}
```

Provider mới có thể trả:

```json
{
  "customerId": "cus-42",
  "middleName": null
}
```

Consumer Java:

```java
String displayName =
    response.middleName().trim();
```

có thể ném `NullPointerException`. Nếu consumer chỉ dùng `middleName` như trường hiển thị tùy chọn, có thể xử lý:

```java
String displayName =
    response.middleName() == null
        ? ""
        : response.middleName().trim();
```

Nhưng việc thay null bằng chuỗi rỗng chỉ đúng nếu đó là semantics được thống nhất. Không nên tự động coi mọi null là empty string.

Ở chiều request, provider bắt đầu chấp nhận null là mở rộng khả năng nhận; nhưng nếu null mang nghĩa xóa dữ liệu trong API cập nhật, consumer phải hiểu chính xác tác động. Ngược lại, provider chuyển từ nullable sang non-null có thể từ chối những request cũ đang gửi null.

### Bảng kiểm tra nullability

| Thay đổi | Rủi ro | Test cần có |
|---|---|---|
| Response non-null → nullable | Consumer không xử lý null | Pact response null và consumer handler test |
| Response nullable → non-null | Có thể an toàn về parse nhưng thay đổi semantics | Pact của consumer đang dựa vào null/absence |
| Request non-null → nullable | Mở rộng đầu vào; cần định nghĩa tác động null | Provider verification với explicit null |
| Request nullable → non-null | Consumer cũ có thể gửi null | Pact request null và provider validation test |
| Response absent → explicit null | Consumer có thể phân biệt hai dạng | Pact cho cả absent và null |
| Request absent → explicit null | Có thể biến “không thay đổi” thành “xóa” | Contract và business tests cho PATCH/update semantics |

## 15. Default của API khác default của database

Một nhầm lẫn thường gặp là cho rằng cột database có DEFAULT thì API tự động áp dụng default khi JSON thiếu trường.

Ví dụ SQL:

```sql
CREATE TABLE shipments (
    id BIGSERIAL PRIMARY KEY,
    delivery_method VARCHAR(30) DEFAULT 'STANDARD'
);
```

Default database có thể được dùng khi câu lệnh INSERT **không cung cấp cột** theo cách để database áp dụng default. Nếu ORM gửi cột với giá trị NULL, database có thể lưu null hoặc từ chối tùy constraint; không nhất thiết dùng default.

Ở tầng API:

- JSON field absent có thể map thành null hoặc giá trị initializer.
- JSON explicit null có thể map thành null.
- Business layer có thể chuẩn hóa default trước khi gọi repository.
- ORM có thể tạo SQL khác nhau tùy mapping và trạng thái entity.

Vì thế, nếu hợp đồng yêu cầu default ở API boundary, hãy kiểm tra response hoặc side effect quan sát được sau khi gửi request thiếu trường. Không chỉ assert database schema có DEFAULT.

## 16. Versioning và triển khai độc lập với Pact Broker

Pact Broker giúp xác định thay đổi field ảnh hưởng những consumer versions nào.

Một luồng kiểm soát có thể là:

1. Consumer chạy Pact tests, công bố Pact với consumer version và branch.
2. Provider CI lấy Pact của main và các consumer versions deployed/released cần hỗ trợ.
3. Provider verification chạy trên implementation mới với request có field, thiếu field và null nếu các hợp đồng yêu cầu.
4. Kết quả được công bố dưới provider version bất biến.
5. `can-i-deploy` kiểm tra provider candidate với environment đích.
6. Provider deploy trước nếu thay đổi mở rộng tương thích và gate cho phép.
7. Consumer triển khai thay đổi sử dụng field mới hoặc bỏ field theo kế hoạch.
8. Sau khi các versions cũ không còn được hỗ trợ, mới cân nhắc loại bỏ default/field cũ.

### Đừng chỉ verify Pact mới nhất

Nếu provider xóa field `availableQuantity` nhưng chỉ verify Pact của consumer main mới đã chuyển sang `remainingQuantity`, build có thể xanh trong khi consumer production cũ vẫn cần field cũ.

Selectors cần bảo vệ cả:

- Consumer versions trên main branch.
- Consumer versions đã triển khai/phát hành.
- Matching feature branch khi hai nhóm đang phối hợp.
- WIP/Pending Pact theo chính sách phát triển, nhưng phải đọc kết quả chi tiết.

Pending Pact không biến một mismatch thành bằng chứng tương thích. Khi consumer sắp được triển khai, provider phải có verification result phù hợp cho Pact của consumer version đó.

## 17. Cô lập dữ liệu để kiểm thử default và null có thể tái lập

Provider state và fixture cần xác định rõ trạng thái dữ liệu trước mỗi interaction.

Ví dụ:

- State A: khách hàng chưa có delivery preference → API áp dụng `STANDARD`.
- State B: khách hàng có preference `EXPRESS` → API giữ `EXPRESS`.
- State C: request explicit null → API từ chối hoặc xóa preference theo semantics.
- State D: request thiếu trường trong update → giữ nguyên giá trị hiện tại.

Các state phải được chuẩn bị độc lập. Nếu provider test dùng database, fixture phải commit trước khi verifier gửi HTTP request vào Spring server ở thread khác. Không giả định transaction của test thread tự động được chia sẻ với request server.

Nên:

- Tạo record test riêng cho từng interaction.
- Dùng helper tạo/cleanup dữ liệu có thể tái lập.
- Không dùng cùng một entity mutable cho các interaction chạy song song.
- Assert response và side effect, không chỉ assert provider state callback đã chạy.
- Kiểm tra log/mismatch để phân biệt lỗi fixture với lỗi contract.

Với consumer test, có thể fake repository hoặc external client nhưng giữ converter và handler thật nếu mục tiêu là kiểm tra semantics absent/null đi qua consumer.

## 18. Bộ test tối thiểu cho một field đang tiến hóa

Với một field như `deliveryNote`, có thể lập ma trận test:

| Case | Payload | Hành vi kỳ vọng | Lớp test phù hợp |
|---|---|---|---|
| Có giá trị hợp lệ | `"deliveryNote":"Giao buổi sáng"` | Giữ đúng giá trị | Pact + provider verification |
| Bỏ trường | Không có key | Dùng default hoặc giữ nguyên theo API | Pact interaction + provider test |
| Explicit null | `"deliveryNote":null` | Hành vi đã quy định rõ | Pact interaction + provider test |
| Chuỗi rỗng | `"deliveryNote":""` | Chấp nhận hay validation error | Business/validation test và contract nếu consumer phụ thuộc |
| Sai kiểu | `"deliveryNote":42` | Từ chối hoặc coercion theo cấu hình đã định | Deserialization/validation test |
| Giá trị quá dài | Chuỗi vượt giới hạn | Validation error | Business/API test |
| Default thay đổi | Bỏ field nhưng default đổi | Response/side effect mới có đúng kỳ vọng? | Contract + business regression test |
| Consumer cũ | Payload cũ vẫn có field | Hành vi cũ được giữ | Pact từ consumer version cũ |

Không phải tất cả case đều cần là Pact interaction. Pact nên tập trung vào những tương tác consumer thực sự dùng; business tests có thể kiểm tra biên dữ liệu sâu hơn mà không làm hợp đồng phụ thuộc vào mọi chi tiết nội bộ.

## 19. Những lỗi thường gặp khi thay required/default/null

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Consumer nhận null dù field không có trong JSON | DTO wrapper map absent thành null | Dùng presence-aware representation nếu cần phân biệt |
| Provider từ chối request cũ | Field optional bị chuyển thành required | Verify Pact của consumer versions cũ; triển khai nhiều giai đoạn |
| Response thiếu key sau khi đổi `@JsonInclude` | Null field bị omit | Kiểm tra Pact kỳ vọng absent hay explicit null |
| Default không được áp dụng | Schema default chỉ là metadata hoặc runtime không normalize | Cài đặt default ở application boundary và test |
| Gửi null nhưng database không dùng default | SQL/ORM gửi explicit NULL | Chuẩn hóa trước persistence hoặc cấu hình rõ |
| Consumer bị NPE sau release | Provider bắt đầu trả null | Kiểm tra DTO, handler và Pact response null |
| Pact PASS dù chưa kiểm tra request thiếu field | Consumer Pact luôn gửi field | Thêm interaction/test đúng trường hợp absent |
| Pact null mismatch | Contract mong string/absent nhưng provider trả null | Thống nhất semantics và chỉnh implementation/contract có kiểm soát |
| Main Pact PASS, production vẫn lỗi | Chỉ verify main/latest, bỏ consumer cũ | Chọn deployed/released Pact và kiểm tra Matrix |
| Spring validation không chạy | Thiếu `@Valid` hoặc validator | Kích hoạt Bean Validation tại boundary |
| Test phụ thuộc thứ tự | Provider state dùng dữ liệu chung | Cô lập fixture và reset state |
| Build xanh nhưng Broker thiếu bằng chứng | Verification result chưa publish đúng provider version | Kiểm tra publish, credentials và immutable version |

## 20. Quy trình triển khai thay đổi schema an toàn

Khi muốn thay đổi một field bắt buộc, default hoặc nullability, hãy đi theo trình tự:

1. **Viết rõ semantics trước khi sửa code:** absent, null, empty và explicit default có nghĩa gì?
2. **Xác định hướng giao tiếp:** request hay response; consumer hay provider sở hữu thay đổi?
3. **Xem các Pact đang được hỗ trợ:** main, deployed/released và feature Pact liên quan.
4. **Viết test cho trạng thái mới:** có giá trị, absent và null nếu ứng dụng cần phân biệt.
5. **Triển khai provider theo hướng tương thích:** chấp nhận dạng cũ và mới, áp dụng default có kiểm soát.
6. **Chạy provider verification:** xác minh Pact cũ và mới với fixture đúng.
7. **Publish kết quả:** gắn với provider version bất biến.
8. **Kiểm tra `can-i-deploy`:** hỏi đúng environment và artifact chuẩn bị triển khai.
9. **Triển khai consumer theo kế hoạch:** theo dõi versions thực sự đã deploy.
10. **Chỉ loại bỏ behavior cũ sau khi hết consumer phụ thuộc:** dùng dữ liệu môi trường và chính sách hỗ trợ làm căn cứ.

Nếu không thể duy trì hai dạng trong cùng một API, hãy xem xét version hóa endpoint hoặc một giai đoạn migration rõ ràng. Một breaking change có chủ đích vẫn cần phối hợp release; việc gắn nhãn “breaking” không làm cho consumer cũ tự tương thích.

## 21. Checklist trước khi merge thay đổi field

| Câu hỏi | Dấu hiệu chấp nhận |
|---|---|
| Field có bắt buộc xuất hiện không? | Presence được mô tả rõ trong contract/schema |
| Field có nullable không? | Nullability được mô tả riêng, không suy từ optional |
| Absent và explicit null có khác nhau không? | Semantics và test thể hiện rõ |
| Default nằm ở lớp nào? | Consumer, provider, business layer hay database được xác định |
| Default có được áp dụng runtime không? | Có code thực thi và test, không chỉ metadata schema |
| DTO có làm mất presence không? | Nếu cần phân biệt, có representation/deserializer phù hợp |
| Bean Validation có thực sự chạy không? | Controller/adapter kích hoạt validation |
| Jackson serialization có omit null không? | Response contract phản ánh đúng output thực tế |
| Pact có kiểm tra trường hợp liên quan không? | Interaction có giá trị, absent/null đúng tình huống |
| Provider verification có chạy Pact cũ không? | Main và deployed/released versions được chọn |
| Broker có result đúng provider version không? | Verification result đã publish |
| Deployment gate có đạt không? | `can-i-deploy` PASS cho môi trường đích |
| Consumer cũ đã được xử lý chưa? | Không còn version được hỗ trợ bị phá vỡ |
| Business semantics có test riêng không? | Default, validation, update/delete và side effect được kiểm tra |

## 22. Ghi nhớ

Khi tiến hóa một field trong hợp đồng, hãy luôn tách ba câu hỏi **có xuất hiện không, có được null không và nếu không có giá trị thì default nào được áp dụng**. Chúng là ba phần của semantics giao tiếp, không phải ba cách viết khác nhau của cùng một trạng thái.

Trong Java/Spring, DTO, Jackson, Bean Validation, business normalization và database mapping có thể làm mất hoặc thay đổi khác biệt giữa absent và null. Pact và Spring Cloud Contract giúp biểu diễn các tương tác cần hỗ trợ, nhưng chỉ có giá trị khi test đưa payload đúng qua implementation thật và provider verification kiểm tra các consumer versions còn liên quan.

Một thay đổi an toàn thường được triển khai theo hướng **mở rộng trước, chuyển consumer sau, loại bỏ behavior cũ cuối cùng**. Kết hợp contract tests, provider verification, Pact Broker version selection và `can-i-deploy` giúp phát hiện breaking change trước rollout, giữ tương thích giữa các dịch vụ và tránh biến một thay đổi schema nhỏ thành lỗi production.
