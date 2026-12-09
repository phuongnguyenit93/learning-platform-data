# Schema mô tả cấu trúc khác quy tắc nghiệp vụ như thế nào?

Khi một ứng dụng nhận cấu hình, JSON request hoặc dữ liệu từ một hệ thống khác, nó cần xác định dữ liệu có hợp lệ hay không. Hai khái niệm thường xuất hiện là **schema** và **quy tắc nghiệp vụ** (*business rules*). Chúng có liên quan nhưng trả lời hai câu hỏi khác nhau.

Schema mô tả hình dạng và hợp đồng dữ liệu: trường nào được phép xuất hiện, kiểu dữ liệu nào được chấp nhận, trường nào bắt buộc và giá trị có nằm trong giới hạn cấu trúc hay không. Quy tắc nghiệp vụ mô tả ý nghĩa của dữ liệu trong một miền cụ thể: một đơn hàng có được phép chuyển trạng thái không, khách hàng có đủ điều kiện mua trả góp không, hoặc tổng phân bổ có phù hợp với chính sách không.

Ranh giới này không tuyệt đối theo khả năng của công cụ. Schema có thể biểu đạt một số điều kiện phụ thuộc và lựa chọn có điều kiện; validator nghiệp vụ cũng có thể kiểm tra kiểu và miền giá trị. Điểm phân biệt quan trọng là **mục đích của quy tắc**: hợp đồng cấu trúc hay ý nghĩa và tính hợp lệ của hoạt động trong miền nghiệp vụ.

## 1. Schema trả lời câu hỏi dữ liệu có đúng hình dạng không

Giả sử API nhận một yêu cầu tạo đơn hàng:

```json
{
  "customerId": "C1024",
  "currency": "VND",
  "items": [
    { "productId": "P10", "quantity": 2 },
    { "productId": "P21", "quantity": 1 }
  ],
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
```

Schema có thể mô tả rằng:

- Request phải là một object.
- `customerId` là chuỗi không rỗng.
- `currency` thuộc tập mã tiền tệ được API chấp nhận.
- `items` là mảng có ít nhất một phần tử.
- Mỗi phần tử có `productId` là chuỗi và `quantity` là số nguyên dương.
- `shippingAddress` là object có các trường bắt buộc theo hợp đồng.
- Trường không được định nghĩa có thể bị từ chối.

Các điều kiện này xác định cấu trúc đầu vào. Chúng giúp client, server, IDE, công cụ sinh mã và bộ kiểm thử hiểu cùng một hình dạng dữ liệu.

### 1.1. Các nội dung thường được mô tả trong schema

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Kiểu dữ liệu | `object`, `array`, `string`, `integer`, `boolean` | Xác định loại giá trị. |
| Trường bắt buộc | `required: ["customerId", "items"]` | Yêu cầu thuộc tính phải hiện diện. |
| Miền giá trị | `minimum`, `maximum`, `minLength`, `maxItems` | Giới hạn giá trị hoặc kích thước. |
| Tập giá trị | `enum`, `const` | Giới hạn các lựa chọn được phép. |
| Cấu trúc lồng nhau | `properties`, `items`, `$ref` | Mô tả object và phần tử con. |
| Mẫu chuỗi | `pattern` | Kiểm tra chuỗi theo biểu thức chính quy. |
| Điều kiện cấu trúc | `if`/`then`/`else`, `dependentRequired` | Diễn đạt một số quan hệ giữa sự hiện diện hoặc giá trị trường. |
| Trường bổ sung | `additionalProperties` | Quy định cách xử lý thuộc tính chưa được khai báo. |

Schema không nhất thiết chỉ là một tệp JSON Schema. Nó có thể là OpenAPI schema, Protobuf message, GraphQL input type, Avro schema, kiểu dữ liệu trong ngôn ngữ hoặc hợp đồng do framework định nghĩa.

### 1.2. Ví dụ JSON Schema

Một schema rút gọn cho request tạo đơn hàng:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND", "USD"]
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "properties": {
          "productId": { "type": "string", "minLength": 1 },
          "quantity": { "type": "integer", "minimum": 1 }
        },
        "required": ["productId", "quantity"],
        "additionalProperties": false
      }
    },
    "shippingAddress": {
      "type": "object",
      "properties": {
        "city": { "type": "string", "minLength": 1 },
        "postalCode": { "type": "string", "minLength": 1 }
      },
      "required": ["city", "postalCode"],
      "additionalProperties": false
    }
  },
  "required": ["customerId", "currency", "items", "shippingAddress"],
  "additionalProperties": false
}
```

Schema này có thể phát hiện `quantity: "two"`, thiếu `customerId`, mảng `items` rỗng, hoặc một thuộc tính không được khai báo. Nó không cần biết giá bán của sản phẩm, tình trạng tồn kho hay khách hàng có quyền đặt hàng không.

### 1.3. Schema là hợp đồng có thể được nhiều công cụ sử dụng

Khi schema được công bố, nhiều thành phần có thể dùng chung:

- Client kiểm tra dữ liệu trước khi gửi.
- Server kiểm tra request trước khi xử lý.
- IDE gợi ý trường và giá trị.
- Công cụ sinh client/server model.
- Contract test xác nhận các bên tuân theo cùng cấu trúc.
- Pipeline CI phát hiện thay đổi schema không tương thích.

Việc dùng chung schema giảm sự khác biệt về cấu trúc giữa producer và consumer. Tuy vậy, client validation chỉ cải thiện trải nghiệm; server vẫn phải xác thực vì client có thể lỗi thời, bị sửa đổi hoặc không đáng tin cậy.

## 2. Quy tắc nghiệp vụ trả lời dữ liệu có hợp lệ trong miền này không

Quy tắc nghiệp vụ xuất phát từ chính sách, quy trình và khái niệm của lĩnh vực ứng dụng. Chúng thường phụ thuộc vào nhiều giá trị, trạng thái hiện tại, thời điểm, người thực hiện hoặc dữ liệu bên ngoài.

Với request tạo đơn hàng ở trên, các quy tắc nghiệp vụ có thể gồm:

- Khách hàng phải đang hoạt động và không bị khóa.
- Mỗi sản phẩm phải tồn tại và đang được phép bán.
- Số lượng đặt không vượt giới hạn mua của sản phẩm.
- Kho phải có đủ hàng hoặc đơn hàng phải được chấp nhận theo chính sách backorder.
- Giá bán phải là giá áp dụng tại thời điểm xác nhận đơn.
- Địa chỉ giao hàng phải nằm trong vùng phục vụ.
- Tổng tiền và phí giao hàng phải được tính theo chính sách hiện hành.
- Khách hàng không được vượt hạn mức tín dụng.

Một request có thể hoàn toàn đúng schema nhưng vi phạm bất kỳ quy tắc nào trong số này.

### 2.1. Ví dụ dữ liệu đúng schema nhưng sai nghiệp vụ

```json
{
  "customerId": "C1024",
  "currency": "VND",
  "items": [
    { "productId": "P10", "quantity": 500 }
  ],
  "shippingAddress": {
    "city": "Da Nang",
    "postalCode": "550000"
  }
}
```

Giả sử `quantity` là số nguyên dương và schema không đặt giới hạn trên. Request này có thể vượt qua schema. Nhưng nếu sản phẩm P10 chỉ còn 8 đơn vị và không cho phép đặt trước, yêu cầu mua 500 đơn vị phải bị từ chối.

Đây là quy tắc nghiệp vụ vì tính hợp lệ phụ thuộc vào sản phẩm, tồn kho và chính sách bán hàng tại thời điểm xử lý.

### 2.2. Quy tắc nghiệp vụ thường phụ thuộc ngữ cảnh

Một giá trị có thể hợp lệ trong tình huống này nhưng không hợp lệ trong tình huống khác:

- Tài khoản được phép rút tiền khi trạng thái là `ACTIVE`, nhưng không được rút khi bị `FROZEN`.
- Người dùng có thể sửa hồ sơ của chính mình, nhưng không được sửa hồ sơ người khác nếu thiếu quyền quản trị.
- Một mã giảm giá còn hiệu lực với nhóm khách hàng A nhưng không áp dụng cho nhóm B.
- Một lịch hẹn hợp lệ nếu bác sĩ còn lịch trống, nhưng không hợp lệ nếu một người khác vừa đặt cùng khung giờ.

Những điều kiện này không chỉ là thuộc tính của một payload. Chúng cần dữ liệu miền, danh tính người dùng, trạng thái hệ thống hoặc kiểm tra đồng thời.

## 3. Ranh giới giữa schema và business rules không tuyệt đối

Không nên hiểu rằng schema chỉ kiểm tra kiểu còn mọi điều kiện phức tạp đều bắt buộc phải viết bằng code. Một schema có thể biểu đạt nhiều điều kiện cấu trúc và một số điều kiện logic.

Ví dụ, nếu `paymentMethod` là `CARD`, request phải có `cardToken`; nếu là `CASH`, trường `cardToken` không được phép xuất hiện. JSON Schema có thể dùng `if`/`then`/`else`, `oneOf` hoặc các từ khóa phù hợp để mô tả những lựa chọn này.

```json
{
  "type": "object",
  "properties": {
    "paymentMethod": {
      "enum": ["CARD", "CASH"]
    },
    "cardToken": {
      "type": "string",
      "minLength": 1
    }
  },
  "required": ["paymentMethod"],
  "if": {
    "properties": {
      "paymentMethod": { "const": "CARD" }
    },
    "required": ["paymentMethod"]
  },
  "then": {
    "required": ["cardToken"]
  },
  "else": {
    "not": {
      "required": ["cardToken"]
    }
  }
}
```

Đây là quy tắc về cấu trúc payload có điều kiện và schema có thể mô tả trực tiếp. Nhưng schema không thể tự xác nhận token thẻ có hợp lệ với nhà cung cấp thanh toán hay không.

### 3.1. Điều kiện nào nên đặt trong schema?

Đưa điều kiện vào schema khi nó:

- Là một phần ổn định của hợp đồng dữ liệu.
- Có thể xác định chỉ từ dữ liệu đầu vào.
- Có ý nghĩa tương tự với mọi consumer của hợp đồng.
- Có thể biểu đạt rõ bằng grammar của schema và được validator hỗ trợ.

Ví dụ: trường bắt buộc, enum, giới hạn số lượng, định dạng chuỗi hoặc yêu cầu trường phụ thuộc một lựa chọn khác.

### 3.2. Điều kiện nào nên đặt trong validator nghiệp vụ?

Đưa điều kiện vào lớp nghiệp vụ khi nó:

- Phụ thuộc vào dữ liệu lưu trữ hoặc dịch vụ bên ngoài.
- Phụ thuộc người dùng, vai trò, quyền hoặc trạng thái hiện tại.
- Thay đổi theo chính sách, thời điểm hoặc thị trường.
- Cần thao tác hoặc truy vấn miền để xác định.
- Cần đưa ra lỗi gắn với một hành động hoặc quy trình nghiệp vụ.

Ví dụ: khách hàng còn hạn mức tín dụng không, sản phẩm có thể bán ở khu vực giao hàng không, hoặc người dùng có quyền duyệt giao dịch này không.

### 3.3. Một số điều kiện liên trường nằm ở vùng giao nhau

Các điều kiện như `startDate <= endDate`, `minValue <= maxValue` hoặc tổng tỷ lệ phải bằng 100% có thể là quy tắc cấu trúc của một hợp đồng cụ thể hoặc quy tắc nghiệp vụ. Quyết định đặt ở đâu phụ thuộc vào việc điều kiện có thuộc hợp đồng dùng chung hay chỉ có ý nghĩa trong một miền.

Một số schema language hỗ trợ điều kiện giữa trường ở mức cấu trúc. Tuy nhiên, JSON Schema chuẩn không có từ khóa số học tổng quát để so sánh trực tiếp giá trị của hai thuộc tính tùy ý hoặc tính tổng các phần tử theo cách tùy biến. Có thể cần custom keyword, format validator hoặc validator nghiệp vụ.

## 4. Ví dụ cùng một request qua hai lớp kiểm tra

Giả sử request chuyển tiền:

```json
{
  "sourceAccount": "A100",
  "destinationAccount": "A200",
  "amount": 250000,
  "currency": "VND",
  "reference": "INV-2026-001"
}
```

Schema có thể kiểm tra:

- `sourceAccount` và `destinationAccount` là chuỗi không rỗng.
- `amount` là số dương.
- `currency` thuộc tập mã được hỗ trợ.
- `reference` có độ dài và mẫu hợp lệ.
- Các trường bắt buộc đều hiện diện.

Validator nghiệp vụ tiếp tục kiểm tra:

- Hai tài khoản tồn tại và đang hoạt động.
- Tài khoản nguồn thuộc quyền sử dụng của người gửi.
- Hai tài khoản không trùng nhau nếu chính sách cấm tự chuyển tiền.
- Số dư khả dụng đủ cho số tiền và phí.
- Giao dịch không vượt hạn mức theo ngày.
- Loại giao dịch được phép giữa hai tài khoản.
- Lệnh chuyển tiền không phải request lặp đã được xử lý.

Một request chỉ được chấp nhận khi vượt qua cả hai lớp và các kiểm tra cần thiết khác. Không nên đưa số dư hoặc quyền truy cập vào schema như thể đó là dữ liệu tĩnh của payload.

## 5. Các lớp validation trong một hệ thống

Một quy trình có thể chia validation thành các giai đoạn để mỗi lớp chịu trách nhiệm cho một loại lỗi.

```text
Payload / Configuration
          |
          v
     Parse / Decode
          |
          v
    Schema Validation
          |
          v
   Domain Validation
          |
          v
 Authorization / Policy
          |
          v
 State / Concurrency Checks
          |
          v
   Execute / Persist
```

Các hệ thống có thể sắp xếp hoặc kết hợp một số lớp khác nhau. Ví dụ, xác thực danh tính có thể xảy ra trước khi đọc body; kiểm tra policy có thể dùng cả schema lẫn trạng thái miền. Sơ đồ mô tả sự phân chia trách nhiệm, không phải một thứ tự bắt buộc cho mọi ứng dụng.

### 5.1. Parse và decode

Đọc văn bản hoặc byte thành cấu trúc dữ liệu. Lỗi thường gặp: JSON sai cú pháp, encoding không hợp lệ, YAML có cấu trúc không đọc được hoặc kiểu dữ liệu không thể decode vào model.

### 5.2. Schema validation

Kiểm tra cấu trúc, trường, kiểu, giới hạn và các điều kiện hợp đồng có thể biểu đạt bằng schema. Lỗi thường gặp: thiếu trường, sai kiểu, enum không hợp lệ hoặc trường không được phép.

### 5.3. Domain validation

Kiểm tra bất biến và quy tắc nghiệp vụ. Lỗi thường gặp: số lượng vượt giới hạn bán, ngày kết thúc trước ngày bắt đầu, chuyển trạng thái không hợp lệ hoặc tổ hợp sản phẩm không được hỗ trợ.

### 5.4. Authorization và policy

Kiểm tra chủ thể có quyền thực hiện hành động trên tài nguyên và trong ngữ cảnh hiện tại hay không. Một payload hợp lệ không đồng nghĩa người gửi được phép thực hiện yêu cầu.

### 5.5. Kiểm tra trạng thái và đồng thời

Kiểm tra điều kiện có thể thay đổi giữa lúc xác thực và lúc ghi dữ liệu, chẳng hạn tồn kho hoặc số dư. Nếu hai request cùng đọc một số dư rồi cùng chuyển tiền, kiểm tra ở tầng ứng dụng đơn thuần có thể không ngăn được race condition. Cần transaction, khóa, optimistic concurrency hoặc cơ chế nguyên tử phù hợp.

## 6. Quy tắc nghiệp vụ nên được đặt ở đâu?

Quy tắc nên được đặt tại lớp có đủ thông tin và có thể bảo vệ nó trong mọi đường thực thi.

| Vị trí | Vai trò phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Schema/API contract | Cấu trúc và điều kiện ổn định của dữ liệu trao đổi | Không biết toàn bộ trạng thái miền hoặc quyền người dùng. |
| DTO/form validation | Kiểm tra đầu vào và chuyển đổi dữ liệu | Không nên chứa toàn bộ quy trình nghiệp vụ hoặc truy cập tùy tiện vào database. |
| Domain model/service | Bất biến và hành vi của miền | Cần được gọi từ mọi đường thực thi có thể thay đổi miền. |
| Database constraint | Bảo vệ tính toàn vẹn dữ liệu ở tầng lưu trữ | Không thay thế mọi quy tắc cần phản hồi thân thiện hoặc kiểm tra dịch vụ ngoài. |
| Policy engine | Quy tắc phụ thuộc tổ chức, vai trò hoặc môi trường | Cần quản lý phiên bản, nguồn dữ liệu và quyết định policy. |
| Client-side validation | Phản hồi nhanh và cải thiện trải nghiệm | Không phải ranh giới bảo mật; server vẫn phải xác thực. |

### 6.1. Không đặt quy tắc chỉ ở giao diện

Một form có thể vô hiệu hóa nút Submit khi số lượng vượt tồn kho hiện được hiển thị. Nhưng dữ liệu tồn kho có thể thay đổi trước khi request đến server. Server cần kiểm tra lại trong transaction hoặc cơ chế bảo đảm nhất quán.

Client validation giúp người dùng sửa lỗi sớm; server/domain validation bảo vệ tính đúng đắn của hệ thống.

### 6.2. Database constraint là lớp bảo vệ cuối cho bất biến lưu trữ

Các ràng buộc như `NOT NULL`, `UNIQUE`, `CHECK` và foreign key giúp bảo vệ dữ liệu trước nhiều đường ghi khác nhau. Ví dụ, `UNIQUE(email)` ngăn hai transaction lưu cùng email nếu database thực thi constraint đó.

Tuy nhiên, database constraint không phải nơi phù hợp cho mọi quy tắc. Một quy tắc cần gọi dịch vụ bên ngoài, kiểm tra quyền người dùng hoặc đưa ra giải thích nghiệp vụ thường thuộc application/domain layer. Có thể cần kết hợp kiểm tra ứng dụng với constraint database để tránh race condition.

## 7. Đừng biến schema thành nơi chứa toàn bộ nghiệp vụ

Khi schema phát triển, người viết có thể cố đưa mọi quy tắc vào một tệp schema. Điều này có một số rủi ro:

- Schema trở nên khó đọc và khó tái sử dụng.
- Quy tắc phụ thuộc database hoặc dịch vụ bị mô phỏng bằng dữ liệu giả.
- Một thay đổi chính sách nghiệp vụ buộc phải phát hành phiên bản schema mới dù cấu trúc request không đổi.
- Validator khác nhau có thể hỗ trợ custom keyword hoặc format khác nhau, dẫn đến kết quả không nhất quán.
- Thông báo lỗi có thể chỉ ra lỗi cấu trúc mà không diễn đạt được lý do nghiệp vụ.

Schema nên mô tả những gì consumer cần biết để tạo dữ liệu đúng hình dạng. Quy tắc miền nên được đặt trong lớp có hiểu biết về miền và trạng thái cần thiết.

## 8. Đừng để business rules phân tán không kiểm soát

Rủi ro ngược lại là đặt cùng một quy tắc ở quá nhiều nơi: frontend, controller, service, batch job và database trigger. Theo thời gian, các phiên bản có thể khác nhau.

Ví dụ, giới hạn số lượng tối đa được viết là 10 ở frontend nhưng là 20 ở backend. Người dùng có thể nhập 15, giao diện cho phép nhưng server từ chối; hoặc một đường batch bỏ qua giới hạn hoàn toàn.

Nên có nguồn định nghĩa nghiệp vụ chuẩn và xác định các lớp khác chỉ là bản kiểm tra sớm hay thực thi cuối cùng. Có thể chia sẻ schema, sinh mã hoặc tái sử dụng validator khi phù hợp, nhưng không nên để client trở thành nguồn quyết định đáng tin cậy.

## 9. Thông báo lỗi: lỗi schema và lỗi nghiệp vụ cần khác nhau

Thông báo lỗi nên giúp người dùng hiểu điều gì sai và có thể làm gì tiếp theo.

Ví dụ lỗi schema:

```json
{
  "code": "SCHEMA_VALIDATION_FAILED",
  "field": "items[0].quantity",
  "message": "quantity must be an integer greater than or equal to 1"
}
```

Ví dụ lỗi nghiệp vụ:

```json
{
  "code": "INSUFFICIENT_STOCK",
  "field": "items[0].quantity",
  "message": "The requested quantity is not available for this product"
}
```

Hai lỗi có thể cùng chỉ vào `quantity`, nhưng bản chất khác nhau:

- `"two"` sai kiểu dữ liệu; schema có thể phát hiện trước khi vào nghiệp vụ.
- `500` là số nguyên hợp lệ về cấu trúc nhưng vượt tồn kho hiện tại; domain service mới có đủ thông tin để kết luận.

Mã lỗi ổn định giúp client xử lý theo loại lỗi; thông điệp có thể được bản địa hóa. Tránh trả về dữ liệu nội bộ, số dư nhạy cảm, thông tin bảo mật hoặc chi tiết có thể giúp dò tìm tài khoản.

## 10. Kiểm thử schema và business rules theo cách khác nhau

Hai lớp cần chiến lược kiểm thử khác nhau vì nguồn thông tin và tính ổn định khác nhau.

### 10.1. Kiểm thử schema

Chuẩn bị các payload:

- Hợp lệ tối thiểu: chỉ có các trường bắt buộc.
- Hợp lệ đầy đủ: có các trường tùy chọn.
- Thiếu trường bắt buộc.
- Sai kiểu dữ liệu.
- Giá trị dưới/trên giới hạn.
- Enum không được hỗ trợ.
- Trường lạ hoặc cấu trúc lồng sai.
- Các nhánh điều kiện `if`/`then`/`else`.

Schema test nên ổn định, có thể chạy độc lập mà không cần database hoặc dịch vụ ngoài.

### 10.2. Kiểm thử quy tắc nghiệp vụ

Kiểm thử domain service với các trạng thái và ngữ cảnh khác nhau:

- Sản phẩm còn đủ hàng và thiếu hàng.
- Tài khoản hoạt động và bị khóa.
- Người dùng có và không có quyền.
- Giao dịch trong và ngoài hạn mức.
- Trạng thái hiện tại cho phép và không cho phép chuyển trạng thái.
- Hai request cạnh tranh cập nhật cùng tài nguyên.

Dùng test double cho dịch vụ ngoài khi kiểm thử đơn vị; dùng integration test cho transaction, database constraint và các điều kiện đồng thời quan trọng.

### 10.3. Contract test và kiểm thử xuyên lớp

Contract test xác nhận producer và consumer hiểu cùng schema. Integration test xác nhận dữ liệu vượt schema nhưng vi phạm nghiệp vụ bị từ chối đúng cách. Kiểm thử xuyên lớp cũng cần xác nhận lỗi xảy ra trước side effect không thể đảo ngược khi yêu cầu của hệ thống đòi hỏi điều đó.

## 11. Thay đổi schema và thay đổi quy tắc nghiệp vụ

Hai loại thay đổi có thể có vòng đời khác nhau.

### 11.1. Thay đổi schema

Ví dụ:

- Thêm trường tùy chọn.
- Đổi tên trường.
- Thay kiểu chuỗi thành số nguyên.
- Thu hẹp enum.
- Thêm trường bắt buộc.

Những thay đổi này có thể ảnh hưởng tương thích giữa producer và consumer. Cần xem xét phiên bản API, migration, khả năng đọc dữ liệu cũ và chiến lược rollout.

### 11.2. Thay đổi business rule

Ví dụ:

- Tăng giới hạn mua từ 10 lên 20.
- Thay đổi chính sách hoàn tiền.
- Thay đổi vùng giao hàng.
- Điều chỉnh hạn mức tín dụng theo nhóm khách hàng.

Payload có thể giữ nguyên schema, nhưng tính hợp lệ của một hành động thay đổi theo chính sách mới. Business rule thường cần versioning, effective date, audit hoặc cấu hình theo tổ chức/địa điểm.

### 11.3. Không dùng schema version để che thay đổi ngữ nghĩa

Nếu một trường giữ nguyên kiểu nhưng ý nghĩa thay đổi, consumer có thể vẫn parse được mà xử lý sai. Cần công bố thay đổi ngữ nghĩa như một thay đổi hợp đồng, dù cấu trúc JSON không đổi. Ngược lại, một chính sách nội bộ có thể đổi mà không cần đổi schema nếu hợp đồng dữ liệu vẫn giữ nguyên.

## 12. Ví dụ Java: DTO validation và domain validation

Trong Java, Bean Validation thường được dùng để kiểm tra dữ liệu đầu vào theo annotation. Quy tắc miền có thể được kiểm tra trong service hoặc domain object.

DTO:

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items,
    @NotBlank String currency
) {}

public record OrderItemRequest(
    @NotBlank String productId,
    @Positive int quantity
) {}
```

Các annotation như `@NotBlank`, `@NotEmpty`, `@Valid` và `@Positive` kiểm tra hình dạng/giá trị đầu vào. Sau đó service kiểm tra quy tắc nghiệp vụ:

```java
public Order createOrder(CreateOrderRequest request, User actor) {
    Customer customer = customerRepository.findById(request.customerId())
        .orElseThrow(CustomerNotFoundException::new);

    authorization.requireCanOrder(actor, customer);

    List<ResolvedOrderItem> items = request.items().stream()
        .map(item -> inventory.resolveAndCheck(item.productId(), item.quantity()))
        .toList();

    return orderRepository.save(
        orderFactory.create(customer, items, request.currency())
    );
}
```

Ví dụ này chỉ minh họa ranh giới trách nhiệm. Trong ứng dụng thực tế, cần xử lý transaction, kiểm tra tồn kho nguyên tử, tính giá từ nguồn đáng tin cậy và bảo đảm các kiểm tra quyền không bị bỏ qua ở đường gọi khác.

## 13. Quy trình quyết định đặt một quy tắc ở đâu

Với mỗi điều kiện, hãy tự hỏi:

1. Điều kiện này mô tả hình dạng/kiểu của dữ liệu hay ý nghĩa của một hành động trong miền?
2. Có thể xác định chỉ từ payload hay cần trạng thái, người dùng hoặc dữ liệu ngoài?
3. Điều kiện có phải một phần ổn định của hợp đồng dùng chung giữa producer và consumer không?
4. Schema language có biểu đạt được điều kiện một cách chuẩn, portable và dễ hiểu không?
5. Nếu kiểm tra ở client, server hoặc database, lớp nào có thể thực thi đáng tin cậy?
6. Điều kiện có thể thay đổi theo thời gian hoặc chính sách không?
7. Khi vi phạm, cần loại lỗi và thông báo nào để người dùng xử lý?
8. Cần kiểm thử đơn vị, contract test hay integration test để bảo vệ quy tắc?

Một cách phân loại thực tế:

| Ví dụ điều kiện | Nơi thường phù hợp |
| --- | --- |
| `quantity` phải là số nguyên dương | Schema/DTO validation |
| `currency` chỉ nhận mã được API hỗ trợ | Schema nếu là hợp đồng ổn định; domain nếu tập mã phụ thuộc chính sách động |
| `endDate` không trước `startDate` | Cross-field validator hoặc domain, tùy phạm vi hợp đồng |
| Sản phẩm còn hàng | Domain/service và kiểm tra nguyên tử khi ghi |
| Người dùng có quyền duyệt | Authorization/policy |
| Email không trùng trong toàn hệ thống | Kiểm tra ứng dụng để báo sớm và unique constraint trong database để bảo đảm |
| Tổng phân bổ theo chính sách không vượt ngân sách còn lại | Domain/service, có thể cần transaction hoặc reservation |

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Schema chỉ kiểm tra kiểu dữ liệu. | Schema có thể mô tả trường bắt buộc, giới hạn, enum, cấu trúc lồng và một số điều kiện logic. |
| Schema có thể biểu đạt mọi business rule. | Quy tắc phụ thuộc trạng thái, quyền, database hoặc dịch vụ ngoài cần lớp nghiệp vụ/policy. |
| Request qua schema là request có thể thực hiện. | Nó chỉ đáp ứng hợp đồng cấu trúc; nghiệp vụ và authorization vẫn có thể từ chối. |
| Business rule chỉ nên kiểm tra ở frontend. | Server/domain phải bảo vệ quy tắc; client validation chỉ hỗ trợ trải nghiệm. |
| Mọi quy tắc liên trường đều là business rule. | Một số quan hệ liên trường thuộc hợp đồng cấu trúc và có thể được schema mô tả. |
| Database constraint thay thế domain validation. | Database bảo vệ tính toàn vẹn lưu trữ; domain còn cần quyền, quy trình và thông báo nghiệp vụ. |
| Schema và business rules phải được version cùng nhau. | Chúng có thể có vòng đời khác nhau; cần công bố đúng loại thay đổi và tác động tương thích. |
| Dữ liệu đã được validate thì không thể trở nên sai. | Trạng thái có thể thay đổi sau validation; cần transaction, concurrency control hoặc kiểm tra lại tại điểm ghi. |

## Kết luận

Schema mô tả hợp đồng cấu trúc của dữ liệu: hình dạng, kiểu, trường bắt buộc, miền giá trị và những điều kiện có thể biểu đạt trong ngôn ngữ schema. Quy tắc nghiệp vụ mô tả dữ liệu hoặc hành động có phù hợp với ý nghĩa, chính sách và trạng thái của miền hay không.

Hai phạm vi có thể giao nhau, nhưng không nên ép mọi quy tắc vào một schema hoặc phân tán cùng một quy tắc ở nhiều lớp thiếu đồng bộ. Hãy đặt điều kiện ổn định, dùng chung và xác định từ payload vào hợp đồng; đặt điều kiện phụ thuộc trạng thái và ngữ cảnh vào domain, authorization hoặc policy; dùng database constraint để bảo vệ bất biến lưu trữ. Khi phân chia rõ trách nhiệm và kiểm thử từng lớp, hệ thống vừa có hợp đồng dữ liệu dễ hiểu vừa giữ được tính đúng đắn của nghiệp vụ.
