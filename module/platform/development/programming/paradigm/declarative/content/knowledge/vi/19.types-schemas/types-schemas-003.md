# Lược đồ dữ liệu vào, dữ liệu ra và kiểu trung gian

Một chương trình nhận dữ liệu từ API, file, cơ sở dữ liệu hoặc message queue, xử lý dữ liệu rồi tạo kết quả cho một hệ thống khác. Nếu chỉ quan tâm đến thuật toán ở giữa mà không mô tả rõ hình dạng và ý nghĩa của dữ liệu tại các ranh giới, chương trình dễ gặp lỗi chuyển kiểu, thiếu trường, giá trị không hợp lệ hoặc thay đổi schema làm hỏng consumer.

Kiểu dữ liệu (type) và lược đồ (schema) giúp mô tả hợp đồng ở các ranh giới đó. Schema đầu vào xác định chương trình chấp nhận dữ liệu nào. Kiểu trung gian biểu đạt dữ liệu sau khi đã được phân tích, xác thực hoặc chuẩn hóa. Schema đầu ra mô tả kết quả được công bố cho consumer. Mỗi lớp có mục đích riêng và có thể khác nhau ngay cả khi chúng cùng biểu diễn một khái niệm nghiệp vụ.

Trong lập trình khai báo, ta mô tả cấu trúc, miền giá trị và quan hệ của dữ liệu; parser, validator, mapper, compiler hoặc query engine thực hiện việc chuyển đổi. Bài viết xây dựng một luồng dữ liệu từ input đến output, so sánh kiểu tĩnh với schema runtime, trình bày cách thiết kế intermediate representation, quản lý nullability và version, rồi kiểm thử hợp đồng giữa các thành phần.

## 1. Vì sao cần schema cho input, output và dữ liệu trung gian?

Giả sử một dịch vụ nhận yêu cầu tạo đơn hàng:

~~~json
{
  "customer_id": "C-1024",
  "items": [
    {"sku": "KEYBOARD-01", "quantity": 2},
    {"sku": "MOUSE-02", "quantity": 1}
  ],
  "currency": "VND"
}
~~~

Dữ liệu đến từ client có thể thiếu trường, dùng sai kiểu, chứa thuộc tính cũ hoặc có giá trị mà nghiệp vụ không chấp nhận. Sau khi xử lý, dịch vụ có thể cần tra cứu giá, áp dụng chính sách thuế và tạo kết quả:

~~~json
{
  "order_id": "O-9001",
  "customer_id": "C-1024",
  "subtotal": 450000,
  "currency": "VND",
  "status": "accepted"
}
~~~

Đầu vào và đầu ra không giống nhau:

- Input chứa dữ liệu client được phép gửi.
- Intermediate data chứa thông tin đã được làm rõ, bổ sung hoặc chuyển về dạng chuẩn để xử lý.
- Output chứa kết quả mà consumer được phép nhận.

Nếu dùng một class duy nhất cho cả ba vai trò, các trường nội bộ có thể vô tình bị nhận từ client hoặc bị trả ra API. Một schema riêng cho từng ranh giới giúp xác định rõ dữ liệu nào được phép đi qua.

### 1.1. Hợp đồng dữ liệu là một phần của giao diện

Một hàm có thể có chữ ký:

~~~java
OrderResult createOrder(CreateOrderRequest request);
~~~

Chữ ký cho biết kiểu Java nhưng chưa nói đầy đủ:

- request có thể thiếu trường nào;
- chuỗi rỗng có được chấp nhận không;
- quantity phải lớn hơn 0 hay có thể bằng 0;
- currency có những giá trị nào;
- kết quả có thể không có orderId trong trường hợp nào;
- trường nào được thêm ở phiên bản sau.

Schema bổ sung các quy tắc cấu trúc và miền giá trị. Tài liệu API, type system và runtime validator nên cùng phản ánh một hợp đồng nhất quán.

### 1.2. Một schema có thể phục vụ nhiều mục đích

Tùy công cụ, schema có thể được dùng để:

- validate JSON hoặc message trước khi xử lý;
- sinh model hoặc client code;
- sinh tài liệu API;
- kiểm tra cấu trúc bảng hoặc record;
- kiểm tra tương thích khi nâng phiên bản;
- định nghĩa cách serialize và deserialize;
- giúp engine tối ưu việc đọc, lọc hoặc chuyển đổi dữ liệu.

Không phải schema nào cũng thực hiện được tất cả các việc này. Cần biết schema là nguồn hợp đồng, metadata mô tả hay quy tắc runtime có thực thi.

## 2. Ba lớp dữ liệu trong một pipeline

Một pipeline thường có ba lớp chính:

1. **Input contract:** dữ liệu được phép đi vào hệ thống.
2. **Intermediate representation:** dữ liệu được biểu diễn để xử lý nội bộ.
3. **Output contract:** dữ liệu được phép rời khỏi hệ thống.

~~~mermaid
flowchart LR
    A["External input"] --> B["Parse"]
    B --> C["Validate input schema"]
    C --> D["Normalize / map"]
    D --> E["Intermediate model"]
    E --> F["Business transformations"]
    F --> G["Output model"]
    G --> H["Serialize / validate output"]
    H --> I["External output"]
~~~

### 2.1. Input contract

Input contract xác định định dạng mà chương trình chấp nhận. Ví dụ HTTP endpoint có thể nhận JSON, message consumer nhận Avro record, hoặc batch job đọc CSV.

Input contract cần xác định:

- tên và kiểu trường;
- trường bắt buộc, tùy chọn và nullable;
- định dạng ngày giờ, số thập phân, mã định danh;
- tập giá trị enum;
- quy tắc lồng nhau và số lượng phần tử;
- chính sách với trường không biết;
- phiên bản schema được hỗ trợ.

### 2.2. Intermediate representation

Kiểu trung gian là dạng dữ liệu mà chương trình chọn để biểu diễn thông tin trong quá trình xử lý. Nó có thể:

- đổi tên field từ snake_case sang camelCase;
- đổi đơn vị từ phút sang giây hoặc từ cent sang đơn vị tiền;
- parse chuỗi thời gian thành Instant;
- biến mã tham chiếu thành object đã tra cứu;
- bổ sung giá trị mặc định;
- phân biệt trạng thái absent với null;
- gom nhiều record nguồn thành một cấu trúc thuận tiện cho tính toán.

Kiểu trung gian không nhất thiết phải giống schema đầu vào. Nó nên phản ánh invariant mà các bước xử lý phía sau có thể tin cậy.

### 2.3. Output contract

Output contract xác định dữ liệu được công bố. Nó có thể là response JSON, event, file xuất, bảng báo cáo hoặc record gửi đến hệ thống khác.

Output cần:

- có cấu trúc ổn định cho consumer;
- không để lộ trường nội bộ hoặc secret;
- biểu diễn rõ lỗi, trạng thái và giá trị tùy chọn;
- tương thích với consumer hiện tại hoặc có versioning;
- có định dạng số, ngày giờ và encoding rõ ràng.

## 3. Kiểu tĩnh và schema runtime

Type và schema liên quan nhưng không đồng nhất.

### 3.1. Kiểu tĩnh

Kiểu tĩnh được kiểm tra bởi compiler hoặc type checker trước khi chương trình chạy.

~~~java
public record LineItem(String sku, int quantity) {
}

public record CreateOrderCommand(
        String customerId,
        List<LineItem> items,
        Currency currency) {
}
~~~

Compiler có thể phát hiện nhiều lỗi như truyền nhầm kiểu, gọi method không tồn tại hoặc thiếu tham số constructor. Nhưng nó không tự bảo đảm quantity lớn hơn 0 hoặc customerId tồn tại trong database.

### 3.2. Schema runtime

Schema runtime mô tả cấu trúc dữ liệu được đọc từ bên ngoài hoặc được serialize thành định dạng trao đổi.

Ví dụ JSON Schema:

~~~json
{
  "type": "object",
  "properties": {
    "customer_id": {"type": "string"},
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "sku": {"type": "string"},
          "quantity": {"type": "integer", "minimum": 1}
        },
        "required": ["sku", "quantity"]
      }
    },
    "currency": {"type": "string", "enum": ["VND", "USD"]}
  },
  "required": ["customer_id", "items", "currency"]
}
~~~

Validator có thể kiểm tra một JSON instance có phù hợp schema hay không. Sau đó ứng dụng deserialize thành type tĩnh để xử lý.

### 3.3. Vì sao cần cả hai?

Type tĩnh hỗ trợ người viết code và compiler. Schema runtime hỗ trợ kiểm tra dữ liệu ở ranh giới mà compiler không kiểm soát, chẳng hạn request đến từ mạng hoặc file do hệ thống khác tạo.

Một class Java hợp lệ không chứng minh JSON bên ngoài có đúng cấu trúc. Ngược lại, JSON qua schema không bảo đảm mọi invariant của domain đã được đáp ứng.

## 4. Phân biệt parse, validate, map và serialize

Một pipeline rõ ràng tách các bước:

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| Parse | Văn bản có thể chuyển thành cấu trúc không? | JSON text thành tree |
| Validate | Cấu trúc có thỏa schema không? | quantity là integer dương |
| Map | Chuyển sang kiểu nào để xử lý? | CreateOrderRequest thành CreateOrderCommand |
| Normalize | Có cần chuẩn hóa biểu diễn không? | trim mã, chuẩn hóa currency |
| Transform | Nghiệp vụ tạo ra kết quả gì? | tính subtotal |
| Serialize | Biểu diễn kết quả thành định dạng trao đổi nào? | record thành JSON |
| Validate output | Kết quả có đúng hợp đồng công bố không? | response không thiếu orderId |

Các bước này có thể được framework kết hợp, nhưng tách về mặt khái niệm giúp tìm đúng nguyên nhân khi lỗi xảy ra.

### 4.1. Parse thành công không có nghĩa dữ liệu hợp lệ

JSON sau hợp lệ về cú pháp:

~~~json
{"quantity": -5}
~~~

Nhưng nó có thể vi phạm schema yêu cầu quantity là số nguyên dương.

### 4.2. Validate thành công không có nghĩa nghiệp vụ thành công

Một customerId có thể đúng định dạng nhưng không tồn tại. Một mã sản phẩm có thể hợp lệ nhưng đã ngừng bán. Schema không tự truy vấn hệ thống để xác nhận các điều kiện phụ thuộc trạng thái.

### 4.3. Map không phải validate

Mapper có thể bỏ trường lạ, thay null bằng default hoặc ép kiểu. Nếu mapping được thực hiện trước khi xác thực, dữ liệu sai có thể bị che đi. Hãy xác định rõ phép chuyển đổi nào là chính sách và phép chuyển đổi nào là điều kiện chấp nhận.

## 5. Thiết kế input schema

Input schema nên mô tả chính xác những gì producer được phép gửi, đồng thời đủ linh hoạt để hỗ trợ client và phiên bản cũ.

### 5.1. Kiểu trường

Các kiểu phổ biến:

- string: mã, tên, nội dung;
- integer: số lượng, số lần thử;
- number: đại lượng số;
- boolean: cờ bật/tắt;
- object: cấu trúc lồng nhau;
- array: danh sách có thứ tự;
- enum: tập giá trị hữu hạn.

Không nên dùng string cho mọi thứ chỉ vì JSON biểu diễn dễ dàng. Kiểu rõ giúp validator và consumer phát hiện dữ liệu không đúng.

### 5.2. Required, optional và nullable

Ba trạng thái cần phân biệt:

- **Required:** thuộc tính phải xuất hiện.
- **Optional:** thuộc tính có thể vắng mặt.
- **Nullable:** thuộc tính có thể xuất hiện với giá trị null.

Optional không tự đồng nghĩa nullable. Trong JSON Schema, property có thể không nằm trong required nhưng nếu xuất hiện vẫn phải thỏa type của nó. Muốn cho phép null, schema phải cho phép kiểu null.

~~~json
{
  "type": "object",
  "properties": {
    "nickname": {"type": ["string", "null"]}
  }
}
~~~

Trong ví dụ này nickname có thể vắng mặt; nếu xuất hiện thì có thể là string hoặc null.

### 5.3. Giá trị mặc định

Một schema có thể ghi metadata default, nhưng không phải validator nào cũng tự chèn giá trị đó vào instance. JSON Schema keyword default thường là annotation; ứng dụng hoặc thư viện phải chủ động áp dụng default.

Hãy xác định default được áp dụng ở đâu:

- tại API adapter;
- trong mapper sang command;
- trong constructor/domain factory;
- tại database.

Không nên để nhiều lớp cùng áp dụng default theo cách khác nhau.

### 5.4. Trường không biết

Khi nhận object có thuộc tính chưa được schema khai báo, hệ thống có thể:

- từ chối;
- bỏ qua;
- giữ lại như extension data;
- phát cảnh báo.

JSON Schema có keyword additionalProperties và unevaluatedProperties để kiểm soát trường lạ tùy dialect. Chính sách strict giúp phát hiện typo, còn chính sách tolerant có thể hỗ trợ consumer cũ khi producer bổ sung field mới. Cần chọn theo yêu cầu tương thích.

### 5.5. Định dạng và đơn vị

Một số giá trị cần quy định rõ:

- timestamp là UTC hay có offset;
- ngày chỉ có date hay là date-time;
- số tiền là decimal hay integer theo đơn vị nhỏ nhất;
- chiều dài là mét hay centimet;
- mã định danh có phân biệt hoa thường không.

Chỉ khai báo kiểu number hoặc string chưa đủ để diễn đạt các semantics này. Tên field, schema description và domain type cần ghi rõ đơn vị và quy tắc.

## 6. Thiết kế output schema

Output schema thường có yêu cầu ổn định cao vì nhiều consumer phụ thuộc vào nó.

Một response có thể là:

~~~json
{
  "order_id": "O-9001",
  "status": "accepted",
  "total": {
    "amount": "4500.00",
    "currency": "USD"
  },
  "created_at": "2026-12-09T10:30:00Z"
}
~~~

Một output schema tương ứng có thể khai báo:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "order_id": {"type": "string", "minLength": 1},
    "status": {
      "type": "string",
      "enum": ["accepted", "pending", "rejected"]
    },
    "total": {
      "type": "object",
      "properties": {
        "amount": {
          "type": "string",
          "pattern": "^-?[0-9]+\\.[0-9]{2}$"
        },
        "currency": {
          "type": "string",
          "enum": ["VND", "USD"]
        }
      },
      "required": ["amount", "currency"],
      "additionalProperties": false
    },
    "created_at": {"type": "string", "format": "date-time"}
  },
  "required": ["order_id", "status", "total", "created_at"],
  "additionalProperties": false
}
~~~

Pattern trên minh họa chuỗi decimal có đúng hai chữ số sau dấu chấm; quy tắc scale thực tế phải phù hợp từng currency. Nếu format date-time là điều kiện bắt buộc, hãy xác nhận validator đang bật chế độ assertion tương ứng.

### 6.1. Chỉ công bố dữ liệu cần thiết

Output DTO nên chứa thông tin consumer cần. Không serialize trực tiếp domain entity hoặc persistence entity nếu chúng có:

- password hash hoặc credential;
- trạng thái nội bộ;
- quan hệ lazy tới nhiều object khác;
- trường audit không được công bố;
- dữ liệu riêng tư không thuộc API contract.

### 6.2. Dùng kiểu output có ý nghĩa

Thay vì trả một map chứa nhiều giá trị không rõ nghĩa:

~~~java
Map<String, Object> result;
~~~

hãy dùng record hoặc class có tên trường cụ thể:

~~~java
public record MoneyView(String amount, String currency) {
}

public record OrderResponse(
        String orderId,
        String status,
        MoneyView total,
        Instant createdAt) {
}
~~~

Kiểu cụ thể giúp compiler, IDE và consumer hiểu hợp đồng rõ hơn.

### 6.3. Output lỗi cũng cần schema

Lỗi API nên có cấu trúc ổn định, ví dụ:

~~~json
{
  "code": "order.item.quantity.invalid",
  "message": "Số lượng phải lớn hơn 0",
  "field": "items[0].quantity",
  "trace_id": "req-7f31"
}
~~~

Consumer nên dựa vào code ổn định để xử lý; message dành cho hiển thị và có thể được bản địa hóa. Không nên buộc client phân tích câu chữ để quyết định logic.

## 7. Kiểu trung gian: thiết kế cho bước xử lý tiếp theo

Kiểu trung gian không phải bản sao của input. Nó biểu đạt dữ liệu sau khi đã vượt qua một số bước chuyển đổi và xác thực.

Ví dụ input:

~~~json
{
  "customer_id": " C-1024 ",
  "requested_at": "2026-12-09T17:30:00+07:00",
  "items": [
    {"sku": "keyboard-01", "quantity": 2}
  ]
}
~~~

Intermediate model:

~~~java
public record OrderCommand(
        CustomerId customerId,
        Instant requestedAt,
        List<OrderLine> items) {
}

public record OrderLine(ProductCode productCode, PositiveQuantity quantity) {
}
~~~

Mapper có thể trim customer id, chuyển thời gian thành Instant, chuẩn hóa product code và tạo PositiveQuantity chỉ khi quantity dương.

### 7.1. Intermediate representation nên làm rõ invariant

Nếu mọi OrderLine trong bước xử lý đều phải có quantity dương, hãy biểu diễn invariant đó trong type hoặc constructor:

~~~java
public record PositiveQuantity(int value) {
    public PositiveQuantity {
        if (value <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
~~~

Sau khi tạo thành công PositiveQuantity, các bước sau không cần lặp lại cùng một phép kiểm tra ở mọi nơi. Đây là cách đưa invariant vào cấu trúc dữ liệu.

### 7.2. Kiểu trung gian có thể chứa dữ liệu đã làm giàu

Một bước enrichment có thể tra cứu Product để thêm giá và category:

~~~java
public record PricedOrderLine(
        ProductCode code,
        PositiveQuantity quantity,
        Money unitPrice) {
}
~~~

Kiểu này biểu đạt rằng giá đã được xác định tại thời điểm tạo object. Nó khác input contract vì client không được tự gửi unitPrice nếu giá phải do hệ thống quyết định.

### 7.3. Tránh đưa trạng thái chưa xác thực vào kiểu đã xác thực

Không nên tạo một OrderCommand hợp lệ bằng cách điền giá trị placeholder rồi hy vọng bước sau sửa lại. Hãy dùng kiểu riêng cho raw input và kiểu riêng cho validated command, hoặc dùng kết quả validation có thể chứa lỗi.

## 8. Raw type, validated type và domain type

Một hệ thống có thể chia dữ liệu thành các tầng:

| Tầng | Ví dụ | Ý nghĩa |
|---|---|---|
| Raw input | String, JSON tree, byte array | Dữ liệu chưa được tin cậy |
| Parsed input | CreateOrderRequest | Đã có cấu trúc và kiểu cơ bản |
| Validated command | CreateOrderCommand | Đã thỏa hợp đồng đầu vào |
| Domain model | Order, Money, CustomerId | Biểu đạt khái niệm và invariant nghiệp vụ |
| Output DTO | OrderResponse | Dữ liệu công bố cho consumer |
| Serialized output | JSON bytes | Biểu diễn truyền tải |

Không phải ứng dụng nào cũng cần tất cả tầng. Với endpoint nhỏ, request DTO có thể đồng thời là parsed input và validated command. Với hệ thống nhiều nguồn dữ liệu hoặc quy tắc phức tạp, tách tầng giúp tránh để chi tiết giao thức lan vào domain.

### 8.1. Value object làm kiểu cụ thể hơn

String có thể đại diện email, customer id, product code hoặc currency. Compiler không phân biệt chúng nếu tất cả cùng là String.

Value object:

~~~java
public record CustomerId(String value) {
    public CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("customer id is required");
        }
    }
}
~~~

Giúp hạn chế truyền nhầm loại dữ liệu và tập trung quy tắc tại một nơi.

### 8.2. Không nên tạo type mới cho mọi primitive

Type cụ thể hữu ích khi nó biểu đạt một khái niệm hoặc invariant. Nếu tạo wrapper không có semantics, không có hành vi và làm code phức tạp hơn, lợi ích có thể không tương xứng.

## 9. Schema lồng nhau và collection

Input/output thường có object lồng nhau và danh sách. Schema nên tái sử dụng định nghĩa con thay vì lặp cấu trúc.

Ví dụ JSON Schema dùng $defs:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "lineItem": {
      "type": "object",
      "properties": {
        "sku": {"type": "string", "minLength": 1},
        "quantity": {"type": "integer", "minimum": 1}
      },
      "required": ["sku", "quantity"],
      "additionalProperties": false
    }
  },
  "type": "object",
  "properties": {
    "customer_id": {"type": "string", "minLength": 1},
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {"$ref": "#/$defs/lineItem"}
    }
  },
  "required": ["customer_id", "items"],
  "additionalProperties": false
}
~~~

### 9.1. Reuse schema có giới hạn

Một LineItem trong request có thể chỉ có sku và quantity. Một LineItem trong output có thể có thêm unitPrice, discount và total. Dùng chung schema chỉ vì tên giống nhau có thể khiến input vô tình chấp nhận trường nội bộ hoặc output thiếu dữ liệu.

Tái sử dụng định nghĩa khi semantics và vòng đời thực sự giống nhau; không chỉ dựa vào hình dạng hiện tại.

### 9.2. Collection có thứ tự và collection không thứ tự

Array thường giữ thứ tự. Set biểu đạt tính duy nhất nhưng không nhất thiết có thứ tự nghiệp vụ. Map biểu đạt cặp key-value. Khi chuyển giữa các kiểu, cần quyết định:

- thứ tự có quan trọng không;
- phần tử trùng nhau xử lý ra sao;
- key có duy nhất không;
- kết quả có cần sắp xếp ổn định không.

Không nên chuyển List sang Set chỉ để loại trùng nếu việc loại trùng có thể làm thay đổi ý nghĩa đầu vào.

## 10. Union type và dữ liệu có nhiều dạng

Một trường hoặc object có thể mang một trong nhiều hình dạng.

Ví dụ payment source có thể là card hoặc bank transfer:

~~~json
{
  "method": "card",
  "token": "tok_abc123"
}
~~~

hoặc:

~~~json
{
  "method": "bank_transfer",
  "account_reference": "BA-991"
}
~~~

### 10.1. Discriminated union

Trường method đóng vai trò discriminator. Nó cho biết object thuộc biến thể nào.

Trong JSON Schema có thể dùng oneOf kết hợp const:

~~~json
{
  "oneOf": [
    {
      "type": "object",
      "properties": {
        "method": {"const": "card"},
        "token": {"type": "string", "minLength": 1}
      },
      "required": ["method", "token"],
      "additionalProperties": false
    },
    {
      "type": "object",
      "properties": {
        "method": {"const": "bank_transfer"},
        "account_reference": {"type": "string", "minLength": 1}
      },
      "required": ["method", "account_reference"],
      "additionalProperties": false
    }
  ]
}
~~~

Consumer đọc method rồi xử lý đúng biến thể. Discriminator rõ giúp tránh một object mơ hồ chứa các trường của nhiều loại.

### 10.2. Union trong Java

Java không có algebraic data type tổng quát giống một số ngôn ngữ functional, nhưng sealed interface và record có thể mô hình hóa:

~~~java
public sealed interface PaymentSource
        permits CardSource, BankTransferSource {
}

public record CardSource(String token) implements PaymentSource {
}

public record BankTransferSource(String accountReference)
        implements PaymentSource {
}
~~~

Pattern matching hoặc switch trên sealed hierarchy giúp compiler hỗ trợ kiểm tra các biến thể đã biết. Khi thêm một subtype mới, code xử lý exhaustive có thể cần được cập nhật.

## 11. Null, absent và trạng thái chưa biết

Một trường không có giá trị có thể mang nhiều nghĩa:

- không được gửi;
- được gửi với null;
- chưa biết;
- không áp dụng;
- đã biết là không có;
- có giá trị nhưng rỗng.

Nếu gộp tất cả vào null, ứng dụng có thể mất thông tin cần thiết.

### 11.1. PATCH và sự khác nhau giữa absent với null

Trong một API cập nhật:

~~~json
{}
~~~

có thể có nghĩa không thay đổi nickname.

~~~json
{"nickname": null}
~~~

có thể có nghĩa xóa nickname.

~~~json
{"nickname": ""}
~~~

có thể có nghĩa đặt nickname thành chuỗi rỗng, nếu hợp đồng cho phép.

DTO dùng String nullable đơn giản có thể không phân biệt được absent với explicit null sau khi deserialize. Cần wrapper như JsonNullable, tri-state type hoặc representation riêng nếu semantics cập nhật yêu cầu phân biệt.

### 11.2. Optional không tự giải quyết mọi trường hợp

Java Optional<T> thường biểu đạt một giá trị có thể vắng mặt trong kết quả hoặc API nội bộ. Nó không tự phân biệt absent, null và empty trong mọi serializer. Cần kiểm tra semantics của framework binding và thiết kế DTO theo hợp đồng.

### 11.3. Không dùng null để biểu đạt nhiều trạng thái nghiệp vụ

Nếu một trường có các trạng thái pending, approved, rejected, unknown, hãy dùng enum hoặc sealed type. Một null duy nhất không thể giải thích trạng thái nào đang xảy ra.

## 12. Chuyển đổi kiểu và chuẩn hóa dữ liệu

Mapper là nơi chuyển biểu diễn giữa các tầng. Một phép chuyển đổi tốt nên có quy tắc rõ ràng, kiểm thử được và không âm thầm làm mất thông tin.

Ví dụ:

| Input | Intermediate | Quy tắc |
|---|---|---|
| customer_id dạng string | CustomerId | trim và kiểm tra không rỗng |
| timestamp có offset | Instant | chuyển về một thời điểm tuyệt đối |
| quantity integer | PositiveQuantity | phải lớn hơn 0 |
| currency string | Currency | parse vào tập mã hỗ trợ |
| amount string decimal | Money | parse chính xác và gắn currency |

### 12.1. Ép kiểu không đồng nghĩa validation

Chuyển chuỗi "12" thành integer có thể thành công, nhưng chuỗi "12.5" thì sao? Chuỗi rỗng? Giá trị vượt miền integer? Chính sách ép kiểu phải được xác định:

- strict: từ chối nếu kiểu không đúng;
- coercive: cho phép chuyển đổi có quy tắc;
- tolerant: giữ raw value và phát diagnostic.

Với API công khai, strict typing thường dễ dự đoán hơn. Nếu chấp nhận coercion, cần ghi rõ và kiểm thử.

### 12.2. Số tiền

Không nên dùng binary floating point cho phép tính tiền cần độ chính xác thập phân. Có thể dùng BigDecimal và gắn currency:

~~~java
public record Money(BigDecimal amount, Currency currency) {
}
~~~

Schema trao đổi có thể dùng chuỗi decimal hoặc integer theo đơn vị nhỏ nhất. Quan trọng là quy định scale, rounding mode và currency; không nên để consumer tự đoán.

### 12.3. Thời gian

LocalDate, LocalDateTime, OffsetDateTime và Instant mang ý nghĩa khác nhau:

- LocalDate: ngày lịch, không có thời gian hoặc múi giờ.
- LocalDateTime: ngày giờ địa phương, chưa xác định offset.
- OffsetDateTime: ngày giờ có offset.
- Instant: một thời điểm trên timeline UTC.

Schema output nên ghi rõ format và timezone semantics. Chuyển LocalDateTime thành Instant cần một timezone cụ thể, không thể tự suy ra chính xác.

## 13. Mapping giữa schema và type

Nhiều hệ sinh thái có thể sinh type từ schema hoặc sinh schema từ type.

### 13.1. Schema-first

Trong cách schema-first:

1. Thiết kế OpenAPI, JSON Schema, Avro hoặc Protobuf.
2. Review và version hóa contract.
3. Sinh model/client/server interface.
4. Implement business logic.
5. Kiểm thử dữ liệu thực tế theo schema.

Ưu điểm là producer và consumer có thể cùng nhìn vào một hợp đồng trước khi code. Rủi ro là model sinh tự động có thể không biểu đạt đầy đủ domain invariant.

### 13.2. Code-first

Trong code-first:

1. Định nghĩa Java/Kotlin/TypeScript type.
2. Dùng annotation hoặc reflection để sinh schema/tài liệu.
3. Công bố contract.
4. Kiểm thử schema được sinh ra.

Ưu điểm là giảm trùng lặp giữa code và tài liệu. Rủi ro là thay đổi class hoặc annotation có thể làm contract công khai đổi ngoài ý muốn.

### 13.3. Kiểm tra schema sinh ra

Không nên mặc định schema được sinh từ code luôn đúng. Cần kiểm tra:

- required và nullable;
- enum values;
- field naming strategy;
- date/time format;
- polymorphism;
- default và unknown field behavior;
- schema version và reference resolution.

## 14. Một số hệ schema thường gặp

Mỗi định dạng phù hợp với một nhóm nhu cầu.

| Công cụ | Mục tiêu thường gặp | Điểm cần chú ý |
|---|---|---|
| JSON Schema | Kiểm tra cấu trúc và giá trị JSON | Dialect, format assertion, composition |
| OpenAPI Schema | Mô tả request/response API | Phiên bản OpenAPI và tập con JSON Schema |
| Avro | Schema cho record và serialization trong data pipeline | Schema registry, reader/writer resolution |
| Protocol Buffers | Message contract và code generation | Field number, reserved fields, wire compatibility |
| SQL DDL | Schema bảng và constraint dữ liệu | NULL semantics, migration, transaction |
| CUE | Kết hợp cấu trúc, kiểu và constraint | Evaluation và unification |
| TypeScript types | Kiểu tĩnh khi phát triển client | Không tự validate JSON runtime |

### 14.1. JSON Schema

Phù hợp với dữ liệu JSON, API request/response và cấu hình. Có thể mô tả type, required, enum, range, pattern, array và cấu trúc kết hợp.

### 14.2. OpenAPI

OpenAPI mô tả toàn bộ giao diện HTTP, gồm path, method, parameter, request body, response và security. Schema là một phần của hợp đồng API; cần chú ý khác biệt giữa các phiên bản OpenAPI khi dùng keyword.

### 14.3. Avro

Avro dùng writer schema và reader schema để serialize/deserialize record. Schema resolution giúp reader mới có thể đọc dữ liệu từ writer cũ trong các trường hợp tương thích. Default và field addition cần tuân theo quy tắc của Avro.

### 14.4. Protocol Buffers

Protobuf dùng field number trong wire format. Khi sửa message, không tái sử dụng field number đã xóa; nên reserve field number/name. Thay đổi kiểu field hoặc ý nghĩa dữ liệu có thể phá compatibility dù code vẫn compile.

### 14.5. SQL schema

SQL DDL định nghĩa table, column, key, constraint và index. Schema database có thể bảo vệ invariant ở nơi lưu trữ, nhưng không thay thế contract API vì hai ranh giới có mục tiêu khác nhau.

## 15. Schema evolution và compatibility

Schema thay đổi khi sản phẩm thêm field, bỏ field, đổi kiểu hoặc thay đổi semantics. Một thay đổi an toàn với producer có thể gây lỗi ở consumer.

### 15.1. Backward compatibility

Một schema mới có backward compatibility nếu consumer mới có thể đọc dữ liệu được ghi theo schema cũ theo quy tắc của định dạng đang dùng.

Ví dụ thêm field optional với default phù hợp thường dễ tương thích hơn thêm field bắt buộc không có default.

### 15.2. Forward compatibility

Một schema mới có forward compatibility nếu consumer cũ có thể đọc dữ liệu được ghi theo schema mới. Điều này thường đòi hỏi consumer cũ bỏ qua field lạ hoặc format hỗ trợ unknown field.

### 15.3. Full compatibility

Full compatibility thường yêu cầu cả chiều backward và forward. Định nghĩa cụ thể phụ thuộc schema registry và serialization format; cần xem chính sách của công cụ đang sử dụng.

### 15.4. Thay đổi thường an toàn hơn và rủi ro hơn

| Thay đổi | Rủi ro điển hình |
|---|---|
| Thêm field optional | Thường ít rủi ro nếu consumer xử lý field lạ |
| Thêm field required | Consumer cũ có thể không gửi |
| Xóa field | Consumer cũ có thể vẫn đọc field |
| Đổi tên field | Có thể tương đương xóa và thêm |
| Đổi kiểu | Dễ phá serialization và client |
| Thu hẹp enum | Producer có thể gửi giá trị bị loại |
| Mở rộng enum | Consumer strict có thể từ chối giá trị mới |
| Đổi đơn vị hoặc semantics | Nguy hiểm dù kiểu không đổi |

### 15.5. Type compatibility không bảo đảm semantic compatibility

Đổi amount từ đơn vị đồng sang nghìn đồng nhưng vẫn để kiểu integer không làm compiler phát hiện lỗi. Đây là thay đổi semantics. Schema nên ghi rõ đơn vị, hoặc dùng tên field/structure thể hiện đơn vị.

## 16. Versioning hợp đồng

Có nhiều cách version:

- URL version như /v1/orders;
- header hoặc media type version;
- field version trong message;
- schema registry version;
- version của event type.

Không phải mọi thay đổi đều cần tạo endpoint version mới. Có thể thêm field optional tương thích, nhưng thay đổi semantics hoặc loại bỏ field thường cần kế hoạch chuyển tiếp.

### 16.1. Expand and contract

Một quy trình migration an toàn có thể gồm:

1. Mở rộng schema để chấp nhận cả dạng cũ và mới.
2. Deploy consumer đọc được cả hai.
3. Chuyển producer sang ghi dạng mới.
4. Theo dõi dữ liệu và consumer còn dùng field cũ.
5. Ngừng ghi dạng cũ.
6. Sau thời gian chuyển tiếp, loại bỏ field cũ trong version phù hợp.

### 16.2. Deprecation

Đánh dấu field cũ là deprecated, công bố thời điểm ngừng hỗ trợ và cung cấp field thay thế. Không xóa ngay khi mới thêm trường mới nếu còn consumer chưa chuyển đổi.

### 16.3. Schema registry

Trong hệ thống event, schema registry có thể lưu phiên bản schema và kiểm tra compatibility trước khi producer đăng ký schema mới. Registry giúp phát hiện thay đổi rủi ro sớm nhưng không thay thế kiểm thử integration với consumer thực.

## 17. Type narrowing và validation tại ranh giới

Một kiểu dữ liệu raw thường quá rộng. Validation có thể thu hẹp miền giá trị để bước sau dùng một kiểu mạnh hơn.

Ví dụ TypeScript:

~~~typescript
type RawRequest = {
  quantity: unknown;
};

type ValidRequest = {
  quantity: number;
};

function parseQuantity(value: unknown): number {
  if (typeof value !== "number" || !Number.isInteger(value) || value <= 0) {
    throw new Error("quantity must be a positive integer");
  }
  return value;
}
~~~

Sau khi parseQuantity trả về, caller có thể tin rằng giá trị là số nguyên dương. Trong code lớn, nên trả lỗi có cấu trúc thay vì throw chuỗi đơn giản.

### 17.1. Validation tạo ra bằng chứng

Có thể xem kết quả validation là bằng chứng rằng dữ liệu thỏa một tập predicate. Tuy nhiên, bằng chứng chỉ còn đúng nếu dữ liệu không bị thay đổi sau đó.

Immutable record, value object hoặc copy dữ liệu đã kiểm tra giúp tránh việc một object mutable bị sửa sau validation.

### 17.2. Không validate rồi tiếp tục dùng raw input

Một lỗi thường gặp là validate một object, sau đó vẫn dùng object raw khác hoặc dữ liệu có thể thay đổi từ nguồn bên ngoài. Hãy tạo validated command từ chính dữ liệu đã kiểm tra và truyền command đó qua các bước sau.

## 18. Schema và pipeline xử lý khai báo

Trong một pipeline khai báo, từng bước có thể mô tả input type và output type:

~~~text
RawJson
  -> ParsedRequest
  -> ValidatedCommand
  -> EnrichedOrder
  -> PricedOrder
  -> OrderResponse
  -> JsonOutput
~~~

Mỗi phép biến đổi có thể biểu diễn như hàm:

~~~text
f: A -> B
parse: RawJson -> Result<ParsedRequest, ParseError>
validate: ParsedRequest -> Result<ValidatedCommand, ValidationErrors>
price: EnrichedOrder -> PricedOrder
~~~

Việc ghi rõ type đầu vào và đầu ra giúp pipeline có thể kiểm tra theo từng bước, thay vì một hàm lớn nhận map tùy ý và trả map khác.

### 18.1. Kết hợp các bước

Nếu các bước trả Result/Either, có thể kết hợp chúng theo cơ chế map/flatMap để lỗi được truyền qua pipeline mà không cần lồng nhiều if.

~~~java
Result<ParsedRequest, ParseError> parsed = parse(rawJson);
Result<ValidatedCommand, ValidationErrors> validated =
        parsed.flatMap(this::validate);
Result<EnrichedOrder, LookupError> enriched =
        validated.flatMap(this::enrich);
~~~

Đây là minh họa về kiểu dữ liệu kết quả. Java chuẩn không có Result type tích hợp; ứng dụng có thể dùng sealed interface, thư viện hoặc kiểu riêng.

### 18.2. Lỗi có type riêng

ParseError, ValidationErrors và LookupError biểu đạt các loại thất bại khác nhau. Việc phân loại giúp API adapter quyết định lỗi nào là client input, lỗi nào là dữ liệu tham chiếu không tồn tại và lỗi nào là sự cố phụ thuộc.

## 19. Kiểm thử schema và type mapping

Kiểm thử nên bao phủ cả dữ liệu hợp lệ, dữ liệu biên và sự tương thích giữa các phiên bản.

### 19.1. Positive cases

Các instance hợp lệ chứng minh schema không quá chặt:

- đủ trường bắt buộc;
- giá trị nằm trong miền;
- các biến thể union hợp lệ;
- field optional vắng mặt;
- dữ liệu lồng nhau đúng cấu trúc.

### 19.2. Negative cases

Các instance không hợp lệ chứng minh schema không quá rộng:

- sai kiểu;
- thiếu required;
- null không được cho phép;
- enum value lạ;
- số ngoài range;
- array rỗng khi cần ít nhất một phần tử;
- object chứa field bị cấm.

### 19.3. Mapping tests

Kiểm tra input được chuyển đúng sang intermediate type:

- snake_case được map đúng field;
- timestamp giữ đúng instant;
- decimal không mất độ chính xác;
- absent và null giữ đúng semantics;
- enum không biết được xử lý theo chính sách;
- không có trường nhạy cảm lọt vào output DTO.

### 19.4. Contract tests

Producer có thể publish mẫu output; consumer xác nhận dữ liệu đó vẫn thỏa contract mà nó mong đợi. Contract test hữu ích khi nhiều service triển khai độc lập.

### 19.5. Compatibility tests

Khi sửa schema:

- validate fixture từ phiên bản trước bằng reader mới;
- thử producer mới với consumer cũ;
- kiểm tra default và unknown field;
- kiểm tra serialization round trip;
- kiểm tra schema registry policy nếu có.

## 20. Ví dụ tổng hợp: đơn hàng từ API đến event

Luồng xử lý:

1. API nhận JSON request.
2. JSON Schema kiểm tra cấu trúc và miền giá trị.
3. Request DTO được map sang command đã xác thực.
4. Domain service tra cứu khách hàng và sản phẩm.
5. Giá được xác định từ hệ thống, không tin giá do client gửi.
6. Order aggregate được tạo.
7. Output DTO được tạo để trả HTTP response.
8. Event schema được dùng để phát OrderCreated.

### 20.1. Input contract

~~~json
{
  "customer_id": "C-1024",
  "items": [
    {"sku": "KEYBOARD-01", "quantity": 2}
  ]
}
~~~

### 20.2. Intermediate command

~~~java
public record CreateOrderCommand(
        CustomerId customerId,
        List<OrderLine> lines) {
}
~~~

Command không chứa unitPrice do client cung cấp. Giá được lấy từ catalog hoặc pricing service.

### 20.3. Domain model

~~~java
public record OrderLine(
        ProductCode productCode,
        PositiveQuantity quantity,
        Money unitPrice) {
}
~~~

Đến đây, dữ liệu có đủ thông tin để tính tổng và kiểm tra các invariant domain.

### 20.4. Output contract

~~~json
{
  "order_id": "O-9001",
  "status": "accepted",
  "total": {
    "amount": "450000.00",
    "currency": "VND"
  }
}
~~~

### 20.5. Event contract

Event OrderCreated có thể chứa orderId, customerId, total và occurredAt. Event schema cần ổn định vì consumer có thể xử lý muộn và không triển khai đồng thời với producer.

Tách input, domain và output giúp client không thể điều khiển trường giá nội bộ, domain không phụ thuộc JSON naming và event không bị ràng buộc bởi cấu trúc request.

## 21. Những lỗi thiết kế thường gặp

- **Dùng một DTO cho mọi ranh giới:** trường nội bộ có thể lọt vào input hoặc output.
- **Coi type tĩnh là runtime validation:** dữ liệu ngoài vẫn có thể sai.
- **Coi schema pass là nghiệp vụ pass:** schema không tự xác minh database hay quyền.
- **Trộn parse với normalize:** dữ liệu sai có thể bị âm thầm sửa.
- **Nhầm optional với nullable:** absent và null có thể mang nghĩa khác nhau.
- **Dùng string cho mọi khái niệm:** dễ truyền nhầm ID, currency và code.
- **Không ghi đơn vị:** cùng kiểu number nhưng semantics khác nhau.
- **Tái sử dụng schema theo tên:** hai cấu trúc cùng tên có thể có vòng đời khác nhau.
- **Không có output contract:** consumer bị phụ thuộc vào cấu trúc nội bộ.
- **Đổi kiểu hoặc semantics không version:** phá consumer mà không có lỗi compile ở producer.
- **Validate raw object rồi dùng dữ liệu khác:** bằng chứng validation không còn áp dụng.
- **Tin dữ liệu client gửi về giá hoặc quyền:** trường cần do hệ thống quyết định phải được tạo ở bước enrichment/domain.
- **Không kiểm thử schema sinh tự động:** annotation hoặc naming strategy có thể tạo contract sai.

## 22. Quy trình thiết kế schema cho một luồng dữ liệu

1. Xác định producer và consumer ở mỗi ranh giới.
2. Viết input contract theo định dạng truyền tải.
3. Quy định required, optional, nullable, unknown field và default.
4. Parse và validate trước khi thực hiện nghiệp vụ.
5. Map sang intermediate type thể hiện invariant đã được bảo đảm.
6. Enrich dữ liệu từ nguồn đáng tin cậy khi cần.
7. Thực hiện transformation trên domain/intermediate type.
8. Map sang output DTO hoặc event model riêng.
9. Serialize và kiểm tra output contract.
10. Version hóa schema và chạy compatibility tests.

~~~mermaid
flowchart TD
    A["Producer"] --> B["Input schema"]
    B --> C["Parse + validate"]
    C --> D["Validated type"]
    D --> E["Enrich / transform"]
    E --> F["Domain or intermediate type"]
    F --> G["Output mapping"]
    G --> H["Output schema"]
    H --> I["Consumer"]
    B -. "Version / compatibility" .-> J["Contract tests"]
    H -. "Version / compatibility" .-> J
~~~

## 23. Bài tập tự kiểm tra

### Bài 1: Ba lớp dữ liệu

Một API nhận email và password, hệ thống tạo User aggregate rồi trả UserResponse. Hãy liệt kê trường thuộc input, intermediate/domain và output. Trường nào tuyệt đối không nên trả ra?

### Bài 2: Type hay schema?

Một Java record có trường quantity kiểu int. Vì sao compiler không bảo đảm quantity lớn hơn 0? Hãy đề xuất schema runtime và domain type phù hợp.

### Bài 3: Optional và nullable

Với API PATCH, hãy phân biệt ba request: không có nickname, nickname bằng null và nickname là chuỗi rỗng. Thiết kế type có thể giữ đủ ba trạng thái.

### Bài 4: Intermediate representation

Input chứa timestamp dạng string có offset và quantity dạng integer. Hãy thiết kế intermediate type dùng Instant và PositiveQuantity; nêu điều kiện mapping có thể thất bại.

### Bài 5: Discriminated union

Một Notification có thể là email hoặc SMS. Hãy thiết kế discriminator, schema oneOf và sealed interface tương ứng.

### Bài 6: Schema evolution

Một producer thêm field optional. Phân tích điều kiện để consumer cũ vẫn đọc được. Điều gì thay đổi nếu producer thêm field required?

### Bài 7: Schema-first và code-first

So sánh hai cách tiếp cận cho một API được dùng bởi nhiều team. Đề xuất cách kiểm tra schema sinh từ code không vô tình làm thay đổi contract.

### Bài 8: Contract test

Thiết kế test xác nhận event OrderCreated do producer phát ra vẫn được consumer phiên bản cũ chấp nhận.

## 24. Ghi nhớ

Input schema mô tả dữ liệu producer được phép gửi. Intermediate type biểu đạt dữ liệu đã parse, validate, chuẩn hóa hoặc làm giàu để các bước xử lý có thể dựa vào những invariant rõ ràng. Output schema mô tả dữ liệu được công bố cho consumer. Ba lớp có thể khác nhau vì chúng phục vụ các ranh giới và vòng đời khác nhau.

Type tĩnh hỗ trợ compiler, còn schema runtime kiểm tra dữ liệu đi qua giao thức hoặc file. Parse, validate, map, normalize, transform và serialize là các bước có mục tiêu riêng. Khi tách chúng rõ ràng, dùng value object cho invariant quan trọng, phân biệt absent với null, quản lý schema version và kiểm thử compatibility, pipeline trở nên dễ hiểu, dễ thay đổi và đáng tin cậy hơn.
