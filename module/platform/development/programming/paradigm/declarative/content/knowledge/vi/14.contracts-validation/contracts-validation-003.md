# Khai báo điều kiện hợp lệ trên một thuộc tính hoặc toàn đối tượng

Một hợp đồng dữ liệu không chỉ mô tả dữ liệu có những trường nào. Nó còn phải xác định giá trị nào được chấp nhận và những quan hệ nào giữa các trường phải luôn đúng. Có điều kiện chỉ liên quan đến một thuộc tính, chẳng hạn tên không được rỗng hoặc số lượng phải lớn hơn 0. Có điều kiện chỉ có thể đánh giá khi nhìn toàn bộ object, chẳng hạn ngày kết thúc không được đứng trước ngày bắt đầu hoặc khi chọn thanh toán bằng thẻ thì phải có token thẻ.

Trong lập trình khai báo, ta mô tả các điều kiện này như những quy tắc hoặc vị từ (predicate). Bộ kiểm tra nhận dữ liệu, đánh giá các quy tắc và trả kết quả hợp lệ hoặc danh sách vi phạm. Người viết hợp đồng tập trung vào điều gì phải đúng; validator quyết định cách duyệt dữ liệu và đánh giá từng điều kiện.

Bài viết phân biệt validation ở cấp thuộc tính với validation ở cấp object, trình bày cách biểu diễn bằng JSON Schema, SQL và Java Bean Validation, rồi đi qua các ràng buộc giữa trường, cấu trúc lồng nhau, thông báo lỗi và kiểm thử. Trọng tâm là xác định đúng phạm vi của mỗi điều kiện để hợp đồng vừa rõ ràng vừa có thể thực thi nhất quán.

## 1. Điều kiện hợp lệ là một phần của hợp đồng

Giả sử một API nhận thông tin đơn hàng:

~~~json
{
  "customerId": "C-1024",
  "quantity": 3,
  "unitPrice": 125000,
  "currency": "VND"
}
~~~

Một parser chỉ xác nhận JSON có cú pháp đúng. Một schema cơ bản có thể xác nhận customerId là chuỗi, quantity là số nguyên, unitPrice là số và currency là chuỗi. Nhưng hợp đồng nghiệp vụ cần nhiều hơn:

- customerId không được rỗng.
- quantity phải lớn hơn 0.
- unitPrice không được âm.
- currency chỉ nhận những mã được hỗ trợ.
- Tổng tiền phải được tính từ quantity và unitPrice theo quy tắc tiền tệ.
- Đơn hàng phải có khách hàng hợp lệ trong hệ thống.

Các điều kiện đầu có thể kiểm tra ngay trên từng trường. Các điều kiện sau cần kết hợp nhiều giá trị hoặc tra cứu dữ liệu ngoài.

### 1.1. Validation khác với parsing

- **Parsing:** chuyển văn bản thành cấu trúc dữ liệu.
- **Validation:** đánh giá cấu trúc và giá trị có thỏa hợp đồng không.
- **Normalization:** chuyển dữ liệu về dạng chuẩn, chẳng hạn chuẩn hóa mã tiền tệ hoặc loại bỏ khoảng trắng đầu/cuối.
- **Business processing:** thực hiện nghiệp vụ sau khi dữ liệu được chấp nhận.

Một chuỗi JSON parse thành công không có nghĩa request hợp lệ. Tương tự, dữ liệu qua validation không tự động có nghĩa thao tác được phép thực hiện; quyền truy cập và trạng thái nghiệp vụ vẫn cần được kiểm tra ở lớp phù hợp.

### 1.2. Validation như một tập vị từ

Gọi dữ liệu đầu vào là x, hợp đồng có các điều kiện P1, P2, ..., Pn. Dữ liệu hợp lệ khi tất cả điều kiện bắt buộc đều đúng:

~~~text
Valid(x) = P1(x) AND P2(x) AND ... AND Pn(x)
~~~

Một điều kiện cấp trường có thể chỉ nhận một giá trị, ví dụ quantity là số nguyên và lớn hơn 0. Một điều kiện cấp object nhận toàn bộ cấu trúc, ví dụ quantity lớn hơn 0 và unitPrice không âm. Nếu quy tắc phụ thuộc vào hai hoặc nhiều trường, ta không thể đánh giá đầy đủ nó chỉ bằng cách nhìn từng giá trị độc lập.

## 2. Hai phạm vi: thuộc tính và toàn đối tượng

### 2.1. Property-level validation

Điều kiện cấp thuộc tính (field/property-level constraint) chỉ phụ thuộc vào giá trị của một trường cùng metadata của trường đó.

Ví dụ:

| Trường | Điều kiện |
|---|---|
| username | Chuỗi không rỗng, độ dài 3–40 |
| age | Số nguyên từ 0 đến 130 |
| email | Chuỗi có hình dạng email được chấp nhận |
| status | Một trong draft, active, disabled |
| retryCount | Số nguyên không âm |
| tags | Danh sách có tối đa 20 phần tử |

Các quy tắc này thường dễ tái sử dụng vì không cần biết các trường khác trong object.

### 2.2. Object-level validation

Điều kiện cấp object (object-level hoặc class-level constraint) đánh giá một cấu trúc có nhiều thuộc tính. Nó thường biểu đạt:

- Quan hệ giữa các trường.
- Điều kiện phụ thuộc vào một lựa chọn.
- Tính loại trừ hoặc kết hợp giữa các nhóm trường.
- Bất biến (invariant) phải đúng cho toàn object.

Ví dụ:

- startDate phải nhỏ hơn hoặc bằng endDate.
- minWorkers không được lớn hơn maxWorkers.
- Nếu paymentMethod = card, phải có cardToken.
- Nếu mode = managed, trường host phải được khai báo.
- Một object phải có email hoặc số điện thoại.

### 2.3. Chọn phạm vi đúng

Một quy tắc nên nằm ở phạm vi nhỏ nhất có đủ dữ liệu để đánh giá chính xác nó:

- Nếu chỉ cần giá trị quantity, đặt điều kiện trên quantity.
- Nếu cần cả startDate và endDate, đặt điều kiện trên object chứa hai trường.
- Nếu cần tra cứu khách hàng trong database, đó là validation phụ thuộc môi trường hoặc nghiệp vụ, không chỉ là schema tĩnh.

~~~mermaid
flowchart TD
    A["Dữ liệu đầu vào"] --> B["Parse thành object"]
    B --> C["Property constraints"]
    C --> D{"Các trường riêng lẻ hợp lệ?"}
    D -->|Không| E["Báo lỗi theo đường dẫn trường"]
    D -->|Có| F["Object constraints"]
    F --> G{"Các quan hệ giữa trường hợp lệ?"}
    G -->|Không| H["Báo lỗi theo object hoặc nhóm trường"]
    G -->|Có| I["Environment / business checks"]
    I --> J["Chấp nhận hoặc từ chối"]
~~~

## 3. Khai báo ràng buộc trên một thuộc tính

Một property thường có nhiều loại điều kiện. Không phải mọi ngôn ngữ schema đều dùng cùng cú pháp, nhưng các nhóm khái niệm khá tương đồng.

### 3.1. Kiểu dữ liệu

Kiểu xác định miền giá trị cơ bản:

- String.
- Integer hoặc number.
- Boolean.
- Array.
- Object.
- Null.

Ví dụ JSON Schema:

~~~json
{
  "type": "integer"
}
~~~

Quy tắc này từ chối chuỗi "10" nếu validator nhận instance là string. Validator không nhất thiết tự chuyển chuỗi thành số; ép kiểu là chính sách riêng cần được xác định rõ.

### 3.2. Giới hạn số

Với số, có thể khai báo:

- minimum: cận dưới bao gồm.
- maximum: cận trên bao gồm.
- exclusiveMinimum: cận dưới loại trừ.
- exclusiveMaximum: cận trên loại trừ.
- multipleOf: giá trị phải là bội của một số xác định.

Ví dụ:

~~~json
{
  "type": "number",
  "exclusiveMinimum": 0,
  "maximum": 1,
  "multipleOf": 0.05
}
~~~

Điều kiện này chấp nhận các số lớn hơn 0, không vượt quá 1 và là bội của 0.05. Với số thập phân dùng cho tiền hoặc đơn vị đo, cần chọn kiểu số và quy tắc làm tròn phù hợp; không nên mặc định phép toán dấu phẩy động luôn biểu diễn chính xác mọi số thập phân.

### 3.3. Độ dài chuỗi

minLength và maxLength giới hạn độ dài chuỗi:

~~~json
{
  "type": "string",
  "minLength": 3,
  "maxLength": 40
}
~~~

Độ dài được tính theo quy tắc của định dạng/schema, thường dựa trên ký tự Unicode chứ không phải số byte UTF-8. Nếu nghiệp vụ giới hạn số byte, cần một validator riêng và nói rõ đơn vị.

### 3.4. Pattern và định dạng

pattern dùng biểu thức chính quy để kiểm tra chuỗi:

~~~json
{
  "type": "string",
  "pattern": "^[A-Z]{2}-[0-9]{6}$"
}
~~~

Ví dụ trên yêu cầu mã có hai chữ in hoa, dấu gạch nối và sáu chữ số.

format có thể mô tả email, URI, date-time hoặc các định dạng quen thuộc. Tuy nhiên, trong JSON Schema, việc kiểm tra format có thể phụ thuộc vocabulary và cấu hình validator. Ở nhiều triển khai, format được xem như annotation trừ khi chế độ format assertion được bật. Vì vậy, nếu định dạng là điều kiện bắt buộc, cần xác nhận validator thực sự thực thi nó.

Regex chỉ kiểm tra hình dạng chuỗi. Một chuỗi trông giống email không chứng minh địa chỉ tồn tại hoặc người dùng sở hữu địa chỉ đó.

### 3.5. Enum và const

enum giới hạn giá trị vào một tập cho phép; const yêu cầu giá trị bằng đúng một giá trị cụ thể.

~~~json
{
  "type": "string",
  "enum": ["draft", "active", "disabled"]
}
~~~

~~~json
{
  "type": "string",
  "const": "VND"
}
~~~

Enum hữu ích cho trạng thái, loại tài nguyên và lựa chọn có tập giá trị ổn định. Nếu danh sách phụ thuộc dữ liệu thay đổi theo thời gian, chẳng hạn mã khách hàng đang hoạt động, không nên đóng cứng toàn bộ danh sách vào schema tĩnh.

### 3.6. Ví dụ schema cho một object sản phẩm

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "sku": {
      "type": "string",
      "pattern": "^[A-Z]{3}-[0-9]{5}$"
    },
    "name": {
      "type": "string",
      "minLength": 1,
      "maxLength": 120
    },
    "price": {
      "type": "number",
      "minimum": 0
    },
    "status": {
      "type": "string",
      "enum": ["draft", "active", "retired"]
    }
  },
  "required": ["sku", "name", "price", "status"],
  "additionalProperties": false
}
~~~

Schema này kiểm tra từng trường và yêu cầu bốn trường xuất hiện. Nó chưa xác minh SKU có duy nhất trong catalog hay giá có phù hợp chính sách của một thị trường cụ thể không.

## 4. Required, absent, null và giá trị rỗng

Một điểm dễ nhầm là required không phải ràng buộc đặt bên trong định nghĩa property. Trong JSON Schema, required là keyword của object và liệt kê tên các thuộc tính phải xuất hiện.

Ví dụ:

~~~json
{
  "type": "object",
  "properties": {
    "email": {
      "type": "string"
    }
  },
  "required": ["email"]
}
~~~

Object phải có key email. Vì type của email là string, null không được chấp nhận. Nếu bỏ required, property có thể vắng mặt; nếu xuất hiện thì vẫn phải thỏa schema của nó.

| Trạng thái | Ví dụ | Có thể hợp lệ không? |
|---|---|---|
| Absent | Object rỗng | Có nếu property không required |
| Null | email bằng null | Không với schema chỉ cho string |
| Empty string | email là chuỗi rỗng | Có thể, nếu không có minLength, pattern hoặc format assertion loại trừ |
| Whitespace | email chỉ có dấu cách | Có thể qua minLength; cần quy tắc trim/blank riêng |
| Non-empty | email có nội dung | Còn phụ thuộc pattern/format và quy tắc khác |

Đừng dùng một khái niệm empty cho tất cả các kiểu. Chuỗi rỗng, danh sách rỗng, object rỗng, null và thuộc tính không tồn tại có semantics khác nhau.

## 5. Ràng buộc trên mảng và các phần tử

Mảng có cả điều kiện ở cấp toàn mảng lẫn điều kiện trên từng phần tử.

Ví dụ:

~~~json
{
  "type": "array",
  "minItems": 1,
  "maxItems": 10,
  "uniqueItems": true,
  "items": {
    "type": "string",
    "minLength": 1
  }
}
~~~

Ý nghĩa:

- Mảng có ít nhất một và nhiều nhất mười phần tử.
- Các phần tử phải duy nhất theo phép so sánh của JSON Schema.
- Mỗi phần tử phải là chuỗi không rỗng.

### 5.1. Các phần tử phải thỏa điều kiện riêng

items áp dụng schema cho từng phần tử. Nếu phần tử là object, có thể dùng schema lồng nhau để kiểm tra thuộc tính bên trong.

~~~json
{
  "type": "array",
  "items": {
    "type": "object",
    "properties": {
      "code": {"type": "string", "minLength": 1},
      "quantity": {"type": "integer", "minimum": 1}
    },
    "required": ["code", "quantity"],
    "additionalProperties": false
  }
}
~~~

### 5.2. Điều kiện ở cấp toàn mảng

Một số keyword hữu ích:

- minItems, maxItems: số lượng phần tử.
- uniqueItems: không có phần tử trùng nhau theo semantics của schema.
- contains: phải có ít nhất một phần tử thỏa schema con.
- minContains, maxContains: giới hạn số phần tử thỏa contains trong các phiên bản hỗ trợ.
- prefixItems: schema riêng cho các vị trí đầu mảng trong JSON Schema 2020-12.

Ví dụ mảng phải chứa ít nhất một số nguyên âm:

~~~json
{
  "type": "array",
  "items": {"type": "integer"},
  "contains": {"type": "integer", "maximum": -1},
  "minContains": 1
}
~~~

uniqueItems so sánh toàn bộ giá trị phần tử. Nó không thay thế quy tắc “trường code của từng object phải duy nhất” nếu hai object có trường khác nhau nhưng trùng code. Quy tắc duy nhất theo một thuộc tính con thường cần validator bổ sung hoặc bước xử lý chuyên biệt.

## 6. Ràng buộc ở cấp object

Object-level constraint cần nhìn nhiều thuộc tính cùng lúc. JSON Schema cung cấp một số keyword để mô tả quan hệ cấu trúc và điều kiện phụ thuộc.

### 6.1. Required: các trường bắt buộc

~~~json
{
  "type": "object",
  "properties": {
    "firstName": {"type": "string"},
    "lastName": {"type": "string"},
    "email": {"type": "string"}
  },
  "required": ["firstName", "lastName"]
}
~~~

Ở đây firstName và lastName bắt buộc xuất hiện. email là tùy chọn.

### 6.2. DependentRequired: trường này xuất hiện thì trường kia cũng phải có

Ví dụ, nếu có creditCard, object phải có billingAddress:

~~~json
{
  "type": "object",
  "properties": {
    "creditCard": {"type": "string"},
    "billingAddress": {"type": "string"}
  },
  "dependentRequired": {
    "creditCard": ["billingAddress"]
  }
}
~~~

Đây là quan hệ phụ thuộc theo sự hiện diện của thuộc tính. Nó không tự kiểm tra giá trị billingAddress có phải địa chỉ hợp lệ hay không; schema của property đó vẫn chịu trách nhiệm kiểm tra giá trị.

### 6.3. DependentSchemas: áp dụng schema khác khi một trường xuất hiện

dependentSchemas gắn sự hiện diện của một property với một schema áp dụng cho toàn object.

~~~json
{
  "type": "object",
  "properties": {
    "businessAccount": {"type": "boolean"},
    "taxId": {"type": "string"}
  },
  "dependentSchemas": {
    "businessAccount": {
      "required": ["taxId"]
    }
  }
}
~~~

Khi key businessAccount xuất hiện, schema phụ yêu cầu taxId. Lưu ý điều kiện này dựa vào việc key xuất hiện, kể cả khi giá trị là false. Nếu nghiệp vụ muốn phụ thuộc vào giá trị true, hãy dùng if/then với const: true.

### 6.4. If, then và else: điều kiện theo giá trị

Ví dụ nếu accountType là business, object phải có taxId; nếu là personal, taxId không được xuất hiện:

~~~json
{
  "type": "object",
  "properties": {
    "accountType": {
      "type": "string",
      "enum": ["personal", "business"]
    },
    "taxId": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["accountType"],
  "if": {
    "properties": {
      "accountType": {"const": "business"}
    },
    "required": ["accountType"]
  },
  "then": {
    "required": ["taxId"]
  },
  "else": {
    "not": {
      "required": ["taxId"]
    }
  }
}
~~~

if kiểm tra object có khớp schema điều kiện không. Nếu đúng, then được áp dụng; nếu không, else được áp dụng. Thêm required vào schema if giúp tránh việc properties được xem là hợp lệ khi accountType vắng mặt.

## 7. Kết hợp điều kiện: allOf, anyOf, oneOf và not

JSON Schema cho phép ghép nhiều schema bằng logic.

| Keyword | Ý nghĩa |
|---|---|
| allOf | Tất cả schema con đều phải hợp lệ |
| anyOf | Ít nhất một schema con phải hợp lệ |
| oneOf | Chính xác một schema con phải hợp lệ |
| not | Instance không được hợp lệ theo schema con |

### 7.1. AllOf: giao của các điều kiện

~~~json
{
  "allOf": [
    {"type": "object"},
    {"required": ["id"]},
    {"properties": {"id": {"type": "string", "minLength": 1}}}
  ]
}
~~~

Object phải thỏa cả ba schema. Có thể hiểu đây là phép hội logic giữa các ràng buộc.

### 7.2. AnyOf: ít nhất một lựa chọn hợp lệ

~~~json
{
  "type": "object",
  "anyOf": [
    {"required": ["email"]},
    {"required": ["phone"]}
  ]
}
~~~

Object phải có email hoặc phone, và có thể có cả hai.

### 7.3. OneOf: chính xác một lựa chọn hợp lệ

~~~json
{
  "type": "object",
  "properties": {
    "email": {"type": "string", "minLength": 1},
    "phone": {"type": "string", "minLength": 1}
  },
  "oneOf": [
    {"required": ["email"], "not": {"required": ["phone"]}},
    {"required": ["phone"], "not": {"required": ["email"]}}
  ]
}
~~~

Object phải có đúng một trong hai trường. Không có cả hai thì không nhánh nào hợp lệ; có cả hai thì các điều kiện not làm cả hai nhánh thất bại.

### 7.4. Not: phủ định một điều kiện

not hữu ích để cấm một cấu trúc:

~~~json
{
  "type": "object",
  "not": {
    "required": ["legacyPassword"]
  }
}
~~~

Schema này không chấp nhận object có thuộc tính legacyPassword. Trong thực tế, nếu đang chuyển tiếp từ cấu hình cũ, có thể dùng warning/deprecation trước khi chuyển sang từ chối hoàn toàn.

### 7.5. AllOf không phải phép merge object thông thường

allOf yêu cầu instance thỏa từng schema con; nó không ghép các schema thành một object mới theo kiểu ghi đè trường. Điều này dễ gây bất ngờ khi mỗi schema con dùng additionalProperties: false.

Ví dụ một schema nền từ chối mọi thuộc tính chưa khai báo trong chính schema đó, trong khi schema mở rộng thêm thuộc tính khác qua allOf. Kết quả có thể từ chối thuộc tính mở rộng vì schema nền cũng được đánh giá độc lập.

Trong JSON Schema 2019-09 trở lên, unevaluatedProperties có thể giúp kiểm soát thuộc tính còn chưa được đánh giá sau khi các schema con áp dụng. Cần dùng đúng dialect và kiểm tra hỗ trợ của validator.

## 8. Ràng buộc giữa các giá trị: giới hạn của schema tĩnh

Không phải mọi quan hệ giữa hai giá trị đều biểu diễn trực tiếp được bằng JSON Schema cơ bản.

Ví dụ:

~~~json
{
  "min": 8,
  "max": 4
}
~~~

Ta muốn kiểm tra rằng min không lớn hơn max.

JSON Schema có thể kiểm tra min và max đều là số, nhưng không có keyword tổng quát để so sánh giá trị của hai property tùy ý trong cùng instance. minimum và maximum so sánh với hằng số trong schema, không phải với giá trị của trường khác.

### 8.1. Dùng validator ngữ nghĩa bổ sung

Có thể giữ schema cho cấu trúc và kiểu, rồi dùng một validator cấp object để kiểm tra quan hệ:

~~~java
public record WorkerRange(int min, int max) {
    public boolean isValid() {
        return min >= 0 && min <= max;
    }
}
~~~

Ở đây isValid minh họa predicate cấp object. Ứng dụng có thể gọi nó sau khi parse và kiểm tra kiểu. Trong hệ thống thực tế, nên trả diagnostic có đường dẫn và mã lỗi thay vì chỉ Boolean.

### 8.2. Java Bean Validation: field-level và class-level

Với Jakarta Bean Validation, các annotation như @NotBlank, @Min, @Max, @Size thường đặt trên thuộc tính:

~~~java
public class SignupRequest {
    @NotBlank
    @Size(min = 3, max = 40)
    private String username;

    @Min(18)
    @Max(120)
    private int age;
}
~~~

Khi quy tắc cần so sánh nhiều thuộc tính, có thể tạo class-level constraint bằng annotation và ConstraintValidator:

~~~java
@ValidDateRange
public class BookingRequest {
    private LocalDate startDate;
    private LocalDate endDate;
}
~~~

Validator của @ValidDateRange nhận toàn bộ BookingRequest và kiểm tra startDate không sau endDate. Tùy cách triển khai, violation có thể được gắn vào một property cụ thể hoặc báo ở cấp object.

### 8.3. SQL: column constraint và table constraint

Trong SQL, NOT NULL thường áp dụng cho cột; CHECK có thể kiểm tra biểu thức trên một hoặc nhiều cột của cùng hàng:

~~~sql
CREATE TABLE worker_pool (
    pool_id       BIGINT PRIMARY KEY,
    min_workers   INTEGER NOT NULL,
    max_workers   INTEGER NOT NULL,
    CONSTRAINT valid_worker_range
        CHECK (min_workers <= max_workers)
);
~~~

Ràng buộc CHECK được khai báo trong schema dữ liệu và database đánh giá khi ghi hàng. Cần chú ý semantics của SQL: biểu thức CHECK cho kết quả UNKNOWN do NULL thường không làm hàng bị từ chối. Vì vậy, nếu hai cột bắt buộc phải có giá trị, hãy kết hợp CHECK với NOT NULL.

### 8.4. CEL và CUE cho biểu thức liên trường

Một số hệ thống dùng ngôn ngữ biểu thức hoặc constraint chuyên biệt để mô tả quan hệ giữa trường. Ví dụ biểu thức CEL ở dạng khái niệm:

~~~text
self.min <= self.max
~~~

Trong Kubernetes CRD, có thể khai báo validation rule bằng CEL ở những vị trí và phiên bản API hỗ trợ. CUE cũng cho phép kết hợp kiểu và ràng buộc giữa các trường trong một cấu trúc.

Khi chọn công cụ, cần xem xét khả năng biểu đạt, giới hạn runtime, thông báo lỗi, tính xác định và cách version hóa rule. Đừng giả định một schema JSON có thể diễn đạt mọi invariant nghiệp vụ.

## 9. Ví dụ tổng hợp: hợp đồng thanh toán

Giả sử một yêu cầu thanh toán có thể dùng thẻ hoặc chuyển khoản:

~~~json
{
  "paymentMethod": "card",
  "amount": 250000,
  "currency": "VND",
  "cardToken": "tok_abc123"
}
~~~

Các điều kiện:

- paymentMethod bắt buộc và chỉ nhận card hoặc bank_transfer.
- amount phải là số lớn hơn 0.
- currency phải thuộc tập mã được hỗ trợ.
- Nếu paymentMethod là card, cardToken bắt buộc và bankAccount không được có.
- Nếu paymentMethod là bank_transfer, bankAccount bắt buộc và cardToken không được có.

Schema minh họa:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "paymentMethod": {
      "type": "string",
      "enum": ["card", "bank_transfer"]
    },
    "amount": {
      "type": "number",
      "exclusiveMinimum": 0
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD", "EUR"]
    },
    "cardToken": {
      "type": "string",
      "minLength": 1
    },
    "bankAccount": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["paymentMethod", "amount", "currency"],
  "allOf": [
    {
      "if": {
        "properties": {
          "paymentMethod": {"const": "card"}
        },
        "required": ["paymentMethod"]
      },
      "then": {
        "required": ["cardToken"],
        "not": {"required": ["bankAccount"]}
      }
    },
    {
      "if": {
        "properties": {
          "paymentMethod": {"const": "bank_transfer"}
        },
        "required": ["paymentMethod"]
      },
      "then": {
        "required": ["bankAccount"],
        "not": {"required": ["cardToken"]}
      }
    }
  ],
  "additionalProperties": false
}
~~~

Schema kiểm tra hình dạng và quan hệ giữa các trường. Nó chưa xác minh token thẻ có hợp lệ với cổng thanh toán, tài khoản ngân hàng có nhận tiền được hay người gọi có quyền sử dụng tài khoản đó không. Các bước này cần kiểm tra nghiệp vụ hoặc dịch vụ bên ngoài.

## 10. Validation lồng nhau và đường dẫn lỗi

Một object có thể chứa object con và danh sách object. Mỗi tầng có thể có constraint riêng:

~~~json
{
  "type": "object",
  "properties": {
    "customer": {
      "type": "object",
      "properties": {
        "name": {"type": "string", "minLength": 1},
        "email": {"type": "string", "minLength": 1}
      },
      "required": ["name"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "quantity": {"type": "integer", "minimum": 1}
        },
        "required": ["sku", "quantity"]
      }
    }
  },
  "required": ["customer", "items"]
}
~~~

Nếu phần tử thứ hai có quantity bằng 0, diagnostic nên chỉ đúng đường dẫn như items[1].quantity. Nếu customer thiếu name, lỗi nên trỏ tới customer.name hoặc chỉ rõ property bắt buộc đang thiếu.

### 10.1. Instance path và schema path

Nhiều validator phân biệt:

- **Instance path:** vị trí dữ liệu sai trong object đầu vào.
- **Schema path:** vị trí quy tắc trong schema đã phát hiện lỗi.

Hai đường dẫn phục vụ mục đích khác nhau. Instance path giúp người dùng sửa dữ liệu; schema path giúp người phát triển tìm quy tắc cần xem xét.

### 10.2. Lỗi cấp object cần nói rõ nhóm trường liên quan

Với quy tắc startDate phải nhỏ hơn hoặc bằng endDate, báo lỗi tại root object là chưa đủ. Diagnostic nên nêu:

~~~text
booking.date_range.invalid
startDate phải nhỏ hơn hoặc bằng endDate.
~~~

Nếu có thể, gắn lỗi vào endDate hoặc cả hai trường để giao diện biểu mẫu biết vị trí cần highlight.

## 11. Thứ tự validate, normalize và áp dụng default

Không phải mọi điều kiện đều nên chạy trên cùng một dạng dữ liệu. Một pipeline có thể gồm:

1. Parse văn bản thành cấu trúc.
2. Kiểm tra kiểu và cấu trúc cơ bản.
3. Xác định absent, null và giá trị tường minh.
4. Chuẩn hóa các giá trị được phép chuẩn hóa.
5. Áp dụng default theo hợp đồng.
6. Chạy property constraints.
7. Chạy object invariants.
8. Chạy kiểm tra phụ thuộc môi trường hoặc nghiệp vụ.
9. Tạo object đã xác thực cho bước tiếp theo.

Thứ tự cụ thể phụ thuộc semantics. Ví dụ, nếu whitespace được trim trước validation, chuỗi chỉ có dấu cách sẽ trở thành chuỗi rỗng và có thể vi phạm minLength. Nếu kiểm tra trước khi trim, chuỗi đó có thể vượt qua độ dài tối thiểu. Hợp đồng phải quy định rõ.

### 11.1. Validation không nên âm thầm sửa dữ liệu

Một validator thường nên trả kết quả kiểm tra mà không thay đổi đầu vào. Nếu cần chuẩn hóa, hãy đặt trong bước riêng và làm rõ:

- Trường nào được chuẩn hóa.
- Có làm mất thông tin người dùng nhập không.
- Kết quả chuẩn hóa có được validate lại không.
- Có lưu cả raw value để audit không.

Tách validation và normalization giúp dễ dự đoán và kiểm thử.

### 11.2. Default không phải validation rule

Default cung cấp giá trị khi thuộc tính vắng mặt; constraint quyết định giá trị nào được chấp nhận. Một default vẫn phải thỏa constraint của trường.

Ví dụ, default retryCount = 3 không hợp lệ nếu schema yêu cầu retryCount tối đa 2. Công cụ áp dụng default phải đảm bảo giá trị sau default được kiểm tra theo cùng hợp đồng.

## 12. Declarative constraints và imperative checks

Hai cách tiếp cận có thể cùng tồn tại.

| Cách | Mô tả | Ví dụ |
|---|---|---|
| Declarative | Khai báo điều kiện phải đúng | quantity >= 1 |
| Imperative | Viết từng bước để kiểm tra và trả lỗi | if (quantity < 1) return error |

Khai báo constraint có một số lợi ích:

- Quy tắc có thể được đọc như hợp đồng.
- Validator có thể đánh giá nhiều quy tắc theo cùng một cơ chế.
- Schema có thể sinh tài liệu, form hoặc client validation.
- Quy tắc dễ tái sử dụng ở nhiều điểm nhập dữ liệu.
- Công cụ có thể tổng hợp nhiều lỗi trong một lần chạy.

Tuy nhiên, declarative không có nghĩa mọi quy tắc đều dễ biểu diễn. Một quy tắc cần truy vấn database, gọi dịch vụ thanh toán hoặc kiểm tra quyền có thể cần imperative code hoặc policy engine. Điều quan trọng là giữ điều kiện có thể khai báo trong hợp đồng và đặt kiểm tra phụ thuộc môi trường tại ranh giới thích hợp.

## 13. Validation tại các ranh giới dữ liệu

Một hệ thống thường có nhiều nơi nhận dữ liệu:

- HTTP API.
- Message queue.
- File import.
- CLI.
- Database migration.
- Internal service call.
- Event từ hệ thống khác.

Không nên chỉ validate ở giao diện người dùng. Client có thể bị bỏ qua, lỗi hoặc bị sửa. Server phải kiểm tra dữ liệu tại ranh giới tin cậy trước khi thực hiện thao tác có tác động.

### 13.1. Client-side validation

Client validation cải thiện trải nghiệm:

- Báo lỗi sớm.
- Highlight trường sai.
- Giảm request không hợp lệ.
- Giúp người dùng hiểu định dạng cần nhập.

Nhưng client validation có thể bị vượt qua và không nên là hàng rào bảo vệ duy nhất.

### 13.2. Server-side validation

Server cần kiểm tra lại hợp đồng vì dữ liệu đến từ bên ngoài không đáng tin cậy. Validation phía server phải dùng cùng semantics hoặc một hợp đồng tương thích với client.

Nếu client và server dùng schema khác nhau, người dùng có thể thấy form chấp nhận nhưng API từ chối, hoặc form từ chối dữ liệu mà server chấp nhận.

### 13.3. Validation và authorization

Một object có thể hợp lệ về hình dạng nhưng người gọi không được phép sử dụng nó.

Ví dụ:

- accountId tồn tại nhưng thuộc người dùng khác.
- amount hợp lệ nhưng vượt hạn mức tài khoản.
- region được hỗ trợ nhưng caller không có quyền triển khai vào region đó.

Đây là authorization hoặc business rule phụ thuộc ngữ cảnh. Không nên nhầm lẫn “dữ liệu hợp lệ” với “hành động được phép”.

## 14. Xử lý nhiều lỗi và thiết kế diagnostic

Validator có thể dừng ở lỗi đầu tiên hoặc thu thập nhiều lỗi.

### 14.1. Fail-fast

Fail-fast dừng ngay khi phát hiện vi phạm đầu tiên. Cách này phù hợp khi:

- Không thể tiếp tục đánh giá an toàn sau lỗi.
- Việc đọc dữ liệu tiếp theo phụ thuộc cấu trúc đã hỏng.
- Chi phí kiểm tra tiếp quá cao.

### 14.2. Collect-all

Collect-all tiếp tục đánh giá các điều kiện độc lập và trả nhiều lỗi trong một lần. Cách này hữu ích cho form, file cấu hình hoặc batch import.

Không phải mọi lỗi đều độc lập. Nếu thiếu trường bắt buộc, validator có thể không đánh giá được quy tắc liên quan đến giá trị trường đó. Diagnostic nên tránh tạo nhiều lỗi dây chuyền gây nhiễu.

### 14.3. Cấu trúc lỗi có thể máy đọc

Một lỗi nên có các trường:

| Trường | Mục đích |
|---|---|
| code | Mã lỗi ổn định cho ứng dụng |
| message | Mô tả dễ hiểu |
| instancePath | Vị trí trong dữ liệu |
| rule | Constraint bị vi phạm |
| severity | Error hoặc warning |
| params | Tham số như min, max, expected |

Không nên dùng toàn bộ message làm mã logic vì câu chữ có thể thay đổi theo ngôn ngữ hoặc phiên bản thư viện.

## 15. Thiết kế constraint không mâu thuẫn

Một hợp đồng có thể chứa các quy tắc riêng lẻ đều hợp lệ nhưng kết hợp lại khiến không có instance nào thỏa mãn.

Ví dụ:

- age có minimum 18 và maximum 16.
- status bắt buộc bằng active trong khi enum chỉ cho draft và disabled.
- oneOf có các nhánh chồng lấn nên một instance thỏa nhiều hơn một nhánh.
- if/then và not phủ định lẫn nhau.

Đây là vấn đề satisfiability của hợp đồng.

### 15.1. Kiểm tra miền giá trị

Với ràng buộc số, cần bảo đảm min không lớn hơn max. Với enum, tập giá trị phải có ít nhất một phần tử nếu trường là bắt buộc và không có nhánh thay thế. Với điều kiện tổ hợp, cần có test cho từng nhánh và các trường hợp giao nhau.

### 15.2. Constraint quá rộng hoặc quá chặt

- Quá rộng: dữ liệu sai lọt qua, lỗi xuất hiện muộn trong runtime.
- Quá chặt: dữ liệu hợp lệ theo nghiệp vụ bị từ chối, khó mở rộng và phá tương thích.

Hãy lấy ví dụ thực tế và ranh giới nghiệp vụ để thiết kế constraint. Không nên thêm regex hoặc enum chỉ vì muốn kiểm soát chặt khi chưa có căn cứ.

## 16. Kiểm thử property-level và object-level constraints

Kiểm thử nên chứng minh từng quy tắc hoạt động ở cả phía chấp nhận và từ chối.

### 16.1. Boundary-value tests cho thuộc tính

Với quantity từ 1 đến 100, hãy thử:

| Giá trị | Kỳ vọng |
|---:|---|
| -1 | Reject |
| 0 | Reject |
| 1 | Accept |
| 100 | Accept |
| 101 | Reject |
| 1.5 | Reject nếu yêu cầu integer |
| Chuỗi 1 | Reject nếu không cho ép kiểu |

Với chuỗi có độ dài từ 3 đến 10, kiểm tra 2, 3, 10 và 11 ký tự; thêm chuỗi Unicode và whitespace để xác nhận semantics độ dài/blank.

### 16.2. Truth table cho object constraints

Với quy tắc phải có đúng một trong email hoặc phone:

| Email | Phone | Kỳ vọng |
|---|---|---|
| Absent | Absent | Reject |
| Present | Absent | Accept |
| Absent | Present | Accept |
| Present | Present | Reject |

Với điều kiện paymentMethod, cần test mỗi nhánh, thiếu trường phụ thuộc, có trường phụ thuộc sai nhánh và trường không liên quan.

### 16.3. Kiểm thử tổ hợp

Khi có nhiều trường và nhiều điều kiện, số tổ hợp tăng nhanh. Có thể dùng:

- Decision table để liệt kê các trường hợp nghiệp vụ.
- Pairwise testing để bao phủ cặp giá trị khi không thể thử toàn bộ tổ hợp.
- Property-based testing để sinh dữ liệu ngẫu nhiên.
- Mutation testing để kiểm tra bộ test có phát hiện khi đảo dấu <= thành < hoặc bỏ một constraint không.

### 16.4. Kiểm thử schema và validator

Ngoài test dữ liệu, cần:

- Kiểm tra schema hợp lệ theo dialect đã chọn.
- Pin phiên bản validator và kiểm tra behavior của keyword được dùng.
- Test format nếu nó là điều kiện bắt buộc.
- Test oneOf với trường hợp khớp 0, 1 và nhiều nhánh.
- Test diagnostic path và mã lỗi.
- Test migration giữa các phiên bản hợp đồng.

## 17. Quy trình thiết kế hợp đồng điều kiện

Một quy trình có thể thực hiện như sau:

1. Xác định object và các ranh giới dữ liệu.
2. Liệt kê từng property cùng kiểu và miền giá trị.
3. Xác định required, nullable, absent và empty.
4. Viết các object invariants bằng câu rõ ràng.
5. Phân loại quy tắc theo property, object, environment hoặc authorization.
6. Chọn schema keyword hoặc validator phù hợp.
7. Kiểm tra các constraint có mâu thuẫn hay không.
8. Thiết kế diagnostic và đường dẫn lỗi.
9. Viết boundary tests, truth table và regression tests.
10. Chạy validation tại các ranh giới tin cậy.
11. Version hóa hợp đồng và kiểm tra tương thích.

~~~mermaid
flowchart TD
    A["Mô hình dữ liệu"] --> B["Property constraints"]
    B --> C["Object invariants"]
    C --> D["Environment / business rules"]
    D --> E["Schema và validator"]
    E --> F["Kiểm tra constraint consistency"]
    F --> G["Boundary + truth-table tests"]
    G --> H["Tích hợp tại ranh giới dữ liệu"]
~~~

## 18. Ví dụ thực hành: khoảng thời gian đặt lịch

Một yêu cầu đặt lịch:

~~~json
{
  "resourceId": "room-12",
  "start": "2026-12-10T09:00:00+07:00",
  "end": "2026-12-10T10:00:00+07:00",
  "attendees": 4
}
~~~

Property constraints:

- resourceId là chuỗi không rỗng.
- start và end là timestamp theo định dạng được hỗ trợ.
- attendees là số nguyên dương, không vượt giới hạn.

Object constraints:

- start phải nhỏ hơn end.
- attendees không vượt capacity của resource.
- Nếu cuộc họp là online thì cần meetingLink; nếu là onsite thì cần location.
- Khoảng thời gian không được trùng một booking đã xác nhận của cùng resource.

Phân loại:

| Điều kiện | Phạm vi | Nơi kiểm tra phù hợp |
|---|---|---|
| resourceId không rỗng | Property | Schema |
| attendees là số nguyên dương | Property | Schema |
| start/end đúng định dạng | Property | Schema + format assertion nếu cần |
| start nhỏ hơn end | Object | Cross-field validator |
| attendees không vượt capacity | Object + environment | Service/domain validation |
| Không trùng booking | Environment/business | Transaction hoặc service có kiểm soát đồng thời |

Điều kiện không trùng booking cần chú ý concurrency. Hai request có thể cùng kiểm tra “chưa có booking” rồi cùng tạo booking chồng giờ. Chỉ validation trước khi ghi là chưa đủ; hệ thống cần transaction, lock hoặc constraint ở nơi lưu trữ để bảo vệ invariant dưới truy cập đồng thời.

## 19. Những lỗi thiết kế thường gặp

- **Đặt mọi điều kiện vào property:** không thể diễn đạt đúng quan hệ giữa nhiều trường.
- **Dùng object validation cho quy tắc đơn giản:** làm schema khó đọc và khó tái sử dụng.
- **Nhầm required với non-null:** bỏ sót trường hợp giá trị null.
- **Dùng format mà không kiểm tra validator:** tưởng đã kiểm tra nhưng runtime chỉ coi đó là annotation.
- **Dùng oneOf khi các nhánh chồng lấn:** dữ liệu hợp lệ theo nhiều nhánh lại bị từ chối.
- **Nhầm dependentRequired với điều kiện theo giá trị:** key xuất hiện với false vẫn kích hoạt dependency.
- **Dùng uniqueItems để kiểm tra unique theo một field con:** semantics không đáp ứng yêu cầu.
- **Ép kiểu âm thầm:** dữ liệu đầu vào không còn được kiểm tra đúng kiểu ban đầu.
- **Trộn validation với authorization:** object hợp lệ nhưng người gọi không có quyền.
- **Chỉ validate ở client:** request có thể bỏ qua giao diện.
- **Chỉ kiểm tra trước khi ghi:** invariant có thể bị phá bởi request đồng thời.
- **Không kiểm tra constraint mâu thuẫn:** hợp đồng không chấp nhận bất kỳ dữ liệu nào.

## 20. Bài tập tự kiểm tra

### Bài 1: Property hay object?

Phân loại các điều kiện sau: username không rỗng; age từ 18 đến 120; startDate không sau endDate; nếu accountType là business thì taxId bắt buộc.

### Bài 2: Required và null

Một schema khai báo email có type string nhưng không đưa email vào required. Hãy phân tích kết quả với object không có email, email bằng null và email bằng chuỗi rỗng.

### Bài 3: AnyOf và oneOf

Một object có thể đăng nhập bằng email hoặc phone. Hãy xác định dùng anyOf hay oneOf nếu cho phép cả hai cùng xuất hiện; viết truth table cho bốn trường hợp.

### Bài 4: Ràng buộc giữa hai số

Thiết kế hợp đồng cho minWorkers và maxWorkers. Chỉ ra phần nào dùng schema property và phần nào cần object-level validator.

### Bài 5: DependentRequired và if/then

Giải thích sự khác nhau giữa “có key businessAccount thì cần taxId” và “businessAccount bằng true thì cần taxId”. Viết điều kiện tương ứng.

### Bài 6: Kiểm tra uniqueness

Một mảng chứa nhiều object sản phẩm; mỗi object có sku. Vì sao uniqueItems không đảm bảo sku duy nhất? Đề xuất cách kiểm tra.

### Bài 7: Booking đồng thời

Hai request đặt cùng phòng trong cùng khoảng thời gian có thể cùng vượt qua validation ban đầu. Hãy đề xuất cơ chế ở tầng lưu trữ hoặc transaction để giữ invariant.

## 21. Ghi nhớ

Property-level constraints kiểm tra một giá trị theo kiểu, miền số, độ dài, pattern, enum hoặc format. Object-level constraints kiểm tra sự hiện diện, phụ thuộc, lựa chọn có điều kiện và quan hệ giữa nhiều trường. Chọn đúng phạm vi giúp hợp đồng dễ hiểu và tránh đặt quy tắc ở nơi không đủ dữ liệu để đánh giá.

JSON Schema cung cấp nhiều keyword để mô tả cấu trúc và logic kết hợp, nhưng không biểu diễn trực tiếp mọi quan hệ động giữa các giá trị. Khi cần invariant liên trường, có thể bổ sung class-level validator, SQL constraint, CEL, CUE hoặc domain validation. Hãy kiểm tra tại ranh giới tin cậy, thiết kế diagnostic rõ ràng, thử các giá trị biên và bảo vệ invariant cả khi có truy cập đồng thời.
