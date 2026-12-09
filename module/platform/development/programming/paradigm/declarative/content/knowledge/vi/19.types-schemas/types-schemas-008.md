# Tham chiếu giữa các phần đặc tả và kiểm tra tính toàn vẹn

Một hệ thống có nhiều schema thường không thể mô tả toàn bộ hợp đồng trong một tài liệu duy nhất. Schema đơn hàng có thể tham chiếu schema khách hàng; API operation dùng lại request, response và parameter đã định nghĩa; một protobuf message import kiểu từ file khác; một XML Schema import namespace bên ngoài; cấu hình triển khai tham chiếu một policy hoặc secret được quản lý riêng.

Tham chiếu giúp tái sử dụng định nghĩa, chia nhỏ đặc tả và thể hiện quan hệ giữa các phần. Nhưng một tham chiếu chỉ có ích khi đích của nó tồn tại, có định danh rõ, đúng loại, đúng phiên bản và thỏa các ràng buộc liên quan. Nếu tài liệu bị di chuyển, đổi tên, thay version hoặc bị xóa mà các nơi sử dụng không được cập nhật, hệ thống có thể không còn kiểm tra được hợp đồng.

Vì vậy, thiết kế schema cần hai lớp suy nghĩ:

- **Mô hình tham chiếu:** phần nào định nghĩa một khái niệm, phần nào sử dụng nó, và cách xác định đúng đích.
- **Kiểm tra tính toàn vẹn:** làm sao phát hiện tham chiếu thiếu, sai kiểu, mơ hồ, không tương thích hoặc vi phạm quy tắc giữa nhiều phần đặc tả.

Đây là một ứng dụng của lập trình khai báo. Người thiết kế mô tả các định nghĩa, liên kết và constraint; validator, compiler, schema registry hoặc runtime engine duyệt các quan hệ và xác định đặc tả có hợp lệ hay không.

## 1. Hai loại tham chiếu cần phân biệt

### Tham chiếu cấu trúc trong schema

Tham chiếu cấu trúc nối một định nghĩa với một định nghĩa khác. Ví dụ schema Order dùng lại schema Address, hoặc một operation trong OpenAPI tham chiếu response dùng chung.

~~~json
{
  "type": "object",
  "properties": {
    "shippingAddress": {
      "$ref": "common.json#/$defs/Address"
    }
  }
}
~~~

Thành phần $ref ở đây nói rằng cấu trúc của shippingAddress được định nghĩa ở một vị trí khác. Validator cần tìm được tài liệu common.json, tìm đúng fragment /$defs/Address, rồi áp dụng schema ở đó.

### Tham chiếu dữ liệu giữa các thực thể

Một object dữ liệu có thể lưu ID của object khác:

~~~json
{
  "orderId": "ORD-1042",
  "customerId": "CUS-17"
}
~~~

customerId là tham chiếu dữ liệu ở cấp ứng dụng. Nó không tự động có nghĩa schema đã xác minh khách hàng CUS-17 tồn tại. Muốn bảo đảm điều đó, hệ thống cần kiểm tra ở database, service hoặc một bước validation có quyền truy cập dữ liệu tương ứng.

Hai khái niệm này liên quan nhưng không đồng nhất:

| Loại | Đích tham chiếu | Công cụ kiểm tra điển hình |
|---|---|---|
| Schema reference | Định nghĩa, type, component hoặc resource trong đặc tả | Schema resolver, compiler, OpenAPI validator |
| Data reference | Một record/entity cụ thể trong dữ liệu | Foreign key, repository, domain service |

Một schema có thể kiểm tra customerId là chuỗi không rỗng. Nó không thể kết luận record khách hàng có tồn tại nếu không có bước tra cứu dữ liệu.

## 2. Định danh là nền tảng của tham chiếu

### Tên hiển thị không phải lúc nào cũng là identity

Tên như Address, Customer hoặc PaymentPolicy thường chỉ có ý nghĩa trong một namespace hoặc phạm vi. Hai module có thể cùng định nghĩa Address nhưng biểu diễn hai khái niệm khác nhau.

Một định danh tốt cần làm rõ:

- Namespace hoặc phạm vi sở hữu.
- Tên định nghĩa.
- Phiên bản hoặc revision khi cần.
- Vị trí hoặc URI có thể phân giải.
- Quy tắc ổn định khi tài liệu được di chuyển.

Ví dụ:

~~~text
com.example.sales.Customer
com.example.shipping.Address
https://schemas.example.com/common/address/2.1
~~~

Tên đầy đủ hoặc URI giúp tránh việc resolver chọn nhầm định nghĩa chỉ vì trùng tên ngắn.

### Đường dẫn và identity là hai khái niệm khác nhau

Một đường dẫn file như schemas/common.json chỉ mô tả vị trí trong một workspace. Nếu file được chuyển sang repository khác, đường dẫn đó có thể không còn hợp lệ.

Một URI định danh như https://schemas.example.com/common/v2 có thể được dùng làm identity logic, trong khi resolver ánh xạ URI đó tới file cục bộ, artifact trong registry hoặc tài liệu đã cache. Cần quy định rõ URI nào là canonical identifier và URI nào chỉ là nơi tải nội dung.

### Version phải thuộc hợp đồng tham chiếu

Nếu consumer phụ thuộc vào cấu trúc cụ thể, tham chiếu nên có cách khóa hoặc xác định revision. Một tham chiếu tới latest có thể đổi nghĩa mà không cần thay đổi source của consumer.

Các chiến lược phổ biến:

- Tham chiếu version bất biến, ví dụ 2.1.0.
- Tham chiếu revision hoặc digest của nội dung.
- Tham chiếu nhánh phát triển trong môi trường nội bộ, nhưng khóa trước khi phát hành.
- Dùng registry quản lý subject/version và kiểm tra compatibility.

Không phải mọi hệ thống đều cần version trong URI. Nhưng mọi hệ thống cần biết phiên bản nào thực sự được dùng khi validate hoặc generate code.

## 3. Tham chiếu cục bộ và tham chiếu liên tài liệu

### Local reference

Tham chiếu cục bộ trỏ tới một phần trong cùng tài liệu. Trong JSON Schema, fragment thường bắt đầu bằng dấu #.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$defs": {
    "Identifier": {
      "type": "string",
      "minLength": 1
    }
  },
  "properties": {
    "id": {
      "$ref": "#/$defs/Identifier"
    }
  }
}
~~~

Ưu điểm của local reference là không cần tải tài liệu khác và dễ đóng gói thành một artifact. Nhược điểm là tài liệu có thể phình to và nhiều nhóm khó quản lý định nghĩa dùng chung.

### External reference

External reference trỏ tới tài liệu khác:

~~~json
{
  "$ref": "../common/address.schema.json#/$defs/Address"
}
~~~

Đường dẫn tương đối được giải quyết dựa trên base URI của tài liệu hiện tại. Vì vậy, cùng một chuỗi $ref có thể trỏ tới tài liệu khác nếu base URI thay đổi.

Trong JSON Schema, $id có thể xác định URI của schema và thiết lập base URI để phân giải các URI reference tương đối. Không nên thay $id bằng đường dẫn file một cách tùy tiện; identity của schema và vị trí lưu file có thể khác nhau.

### Fragment và JSON Pointer

Phần sau dấu # có thể là fragment định vị một schema con. Với JSON Pointer, / phân cách các thành phần; ký tự ~ và / trong tên key cần escape thành ~0 và ~1.

Ví dụ:

~~~json
{
  "$defs": {
    "User/Name": {
      "type": "string"
    }
  },
  "properties": {
    "name": {
      "$ref": "#/$defs/User~1Name"
    }
  }
}
~~~

Nếu fragment sai cú pháp hoặc key không tồn tại, resolver không thể tìm được đích. Một chuỗi $ref trông có vẻ hợp lệ về mặt JSON vẫn có thể là tham chiếu hỏng.

## 4. JSON Schema: định nghĩa và tái sử dụng bằng $ref

JSON Schema dùng $defs để chứa các schema có thể tái sử dụng. $ref áp dụng schema được tham chiếu tại vị trí xuất hiện của nó.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.com/orders/order.schema.json",
  "$defs": {
    "Money": {
      "type": "object",
      "required": ["amount", "currency"],
      "properties": {
        "amount": {
          "type": "number",
          "minimum": 0
        },
        "currency": {
          "type": "string",
          "pattern": "^[A-Z]{3}$"
        }
      },
      "additionalProperties": false
    }
  },
  "type": "object",
  "required": ["orderId", "total"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "total": {
      "$ref": "#/$defs/Money"
    }
  },
  "additionalProperties": false
}
~~~

Money chỉ được định nghĩa một lần và được sử dụng ở field total. Nếu một quy tắc tiền tệ thay đổi, việc sửa một định nghĩa dùng chung có thể ảnh hưởng mọi consumer của nó. Vì vậy, tái sử dụng giảm lặp lại nhưng làm tăng phạm vi ảnh hưởng của thay đổi.

### $ref không phải lệnh sao chép văn bản

Một resolver không nên thay $ref bằng cách copy JSON tùy tiện rồi bỏ qua semantics của dialect. JSON Schema có quy tắc evaluation, base URI, anchors và vocabularies. Công cụ phải hiểu dialect được khai báo bằng $schema.

Từ JSON Schema Draft 2019-09 và 2020-12, các keyword sibling của $ref trong cùng schema object được đánh giá theo dialect. Với Draft 7 trở về trước, object có $ref có semantics khác: các keyword sibling không được áp dụng theo cách của draft hiện đại. Hãy xác định draft và validator version thay vì giả định mọi công cụ xử lý giống nhau.

### Anchor cho tham chiếu dễ đọc

JSON Schema hỗ trợ $anchor để đặt tên fragment:

~~~json
{
  "$id": "https://schemas.example.com/common.json",
  "$defs": {
    "Address": {
      "$anchor": "postal-address",
      "type": "object",
      "required": ["street", "city"],
      "properties": {
        "street": { "type": "string" },
        "city": { "type": "string" }
      }
    }
  }
}
~~~

Consumer có thể tham chiếu https://schemas.example.com/common.json#postal-address. Anchor tránh phụ thuộc vào cấu trúc JSON Pointer cụ thể, nhưng tên anchor vẫn cần duy nhất trong phạm vi schema resource và được duy trì như một phần hợp đồng.

### Dynamic reference và recursion

Các keyword như $dynamicAnchor và $dynamicRef hỗ trợ một số trường hợp mở rộng schema đệ quy hoặc thay đổi điểm neo theo dynamic scope. Đây là tính năng nâng cao; chỉ nên dùng khi hiểu rõ semantics của dialect và validator. Với trường hợp thông thường, $ref tĩnh dễ đọc và dễ kiểm thử hơn.

## 5. OpenAPI: tham chiếu component dùng chung

OpenAPI mô tả API contract gồm paths, operations, parameters, request bodies, responses, schemas, security schemes và các thành phần khác. Các phần này có thể tham chiếu nhau bằng $ref.

Ví dụ OpenAPI:

~~~yaml
openapi: 3.1.0
info:
  title: Customer API
  version: 1.0.0
paths:
  /customers:
    post:
      operationId: createCustomer
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateCustomer'
      responses:
        '201':
          description: Created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Customer'
components:
  schemas:
    CreateCustomer:
      type: object
      required: [name]
      properties:
        name:
          type: string
    Customer:
      allOf:
        - $ref: '#/components/schemas/CreateCustomer'
        - type: object
          required: [id]
          properties:
            id:
              type: string
~~~

Operation createCustomer dùng schema CreateCustomer cho request và Customer cho response. Các component được tái sử dụng ở nhiều operation nếu hợp đồng giống nhau.

### $ref cần đúng loại đích

Một Reference Object ở vị trí response phải trỏ tới response phù hợp; schema reference phải trỏ tới schema. Việc URI tồn tại chưa đủ để kết luận tham chiếu hợp lệ. Validator cần kiểm tra loại đối tượng tại vị trí sử dụng.

OpenAPI 3.1 Schema Object dựa trên JSON Schema dialect đã chọn, trong khi Reference Object của OpenAPI là một cấu trúc riêng. OpenAPI 3.0 cũng dùng mô hình Schema Object cũ hơn. Vì vậy, quy tắc xử lý sibling fields của $ref phụ thuộc vị trí và phiên bản OpenAPI; không áp dụng máy móc semantics của JSON Schema cho mọi vị trí $ref trong OpenAPI.

### Component tái sử dụng cần được đặt tên theo ý nghĩa

Tên như CommonResponse1 hoặc Schema2 không thể hiện hợp đồng. Tên như ProblemDetails, PageMetadata, CreateCustomerRequest hoặc CustomerView giúp consumer hiểu vai trò.

Không nên gom các schema khác nghĩa vào một component chỉ vì chúng có vài field giống nhau. Tái sử dụng nên phản ánh cùng một khái niệm, không chỉ cùng hình dạng hiện tại.

## 6. Import và include trong các hệ sinh thái schema khác

Các định dạng đặc tả có cơ chế tham chiếu riêng. Không nên giả định mọi từ khóa đều có semantics giống $ref.

### Protocol Buffers

Một file .proto có thể import file khác để sử dụng message, enum hoặc service được định nghĩa ở đó:

~~~proto
syntax = "proto3";

package sales.v1;

import "common/money.proto";

message Order {
  string id = 1;
  common.v1.Money total = 2;
}
~~~

Compiler cần tìm common/money.proto trong các include path và kiểm tra package/type được tham chiếu tồn tại. Đổi package hoặc tên message có thể phá vỡ consumer dù file import vẫn tìm thấy.

### XML Schema

XSD phân biệt xs:include và xs:import:

- include dùng để kết hợp schema cùng target namespace theo quy tắc của XSD.
- import dùng để tham chiếu định nghĩa thuộc namespace khác.

Ví dụ:

~~~xml
<xs:schema
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:common="https://schemas.example.com/common"
    targetNamespace="https://schemas.example.com/orders">

  <xs:import
      namespace="https://schemas.example.com/common"
      schemaLocation="common.xsd"/>

  <xs:element name="order" type="common:OrderMetadata"/>
</xs:schema>
~~~

Namespace xác định danh tính kiểu; schemaLocation giúp tìm tài liệu. Hai khái niệm này không nên bị đánh đồng.

### Avro và named types

Avro cho phép record, enum và fixed type được đặt tên trong namespace. Một schema có thể sử dụng named type đã được định nghĩa trong phạm vi parser hoặc schema set. Khi schema được quản lý trong registry, subject/version và quy tắc compatibility quyết định consumer nào có thể đọc dữ liệu.

Mỗi ecosystem có quy tắc namespace, resolution và compatibility khác nhau. Hãy dùng compiler/validator chính thức của định dạng đó để kiểm tra thay vì tự xây một parser chỉ dựa trên tìm chuỗi tên.

## 7. Mô hình đồ thị tham chiếu

Một tập schema có thể được biểu diễn như đồ thị có hướng:

~~~mermaid
flowchart TD
    A[Order schema] --> B[Money schema]
    A --> C[Address schema]
    D[Invoice schema] --> A
    D --> B
    E[Customer API] --> F[Customer request]
    E --> G[Customer response]
    G --> C
~~~

Mỗi node là một schema/resource/definition. Mỗi cạnh là một tham chiếu có nguồn và đích. Một validator có thể duyệt đồ thị để kiểm tra:

- Đích có tồn tại không?
- Đích có đúng loại không?
- Có định danh trùng hoặc mơ hồ không?
- Có vòng tham chiếu được phép không?
- Có dependency tới version không tương thích không?
- Có tài liệu nào bị thiếu hoặc không thể tải không?

### Referential integrity của schema

Một tập đặc tả có tính toàn vẹn tham chiếu khi mọi cạnh đều có đích hợp lệ theo quy tắc của hệ thống:

~~~text
Với mọi reference r, Resolve(r) phải trả về một target.
~~~

Điều kiện trên mới chỉ kiểm tra đích tồn tại. Cần thêm các điều kiện như đích đúng kind, đúng namespace, đúng version và tương thích với vị trí sử dụng.

Có thể diễn đạt tổng quát:

~~~text
ValidReference(r) =
  Resolved(r) AND KindMatches(r) AND VersionCompatible(r)
~~~

Đây là mô hình khái niệm. Mỗi schema language định nghĩa các điều kiện cụ thể riêng.

### Phân biệt dependency graph và reference graph

Một schema có thể tham chiếu schema khác mà không có nghĩa nó phải được biên dịch trước theo một thứ tự tuyến tính. Một số compiler xử lý toàn bộ graph hoặc hỗ trợ recursive type. Một số pipeline cần sắp xếp topological order.

Vì vậy, reference graph là mô tả quan hệ. Build graph là mô tả công việc cần thực thi. Hai graph có liên quan nhưng không phải lúc nào cũng đồng nhất.

## 8. Tham chiếu vòng và đệ quy

Không phải mọi vòng trong reference graph đều sai.

### Đệ quy hợp lệ

Một schema cây có thể tham chiếu chính nó:

~~~json
{
  "$id": "https://schemas.example.com/tree.json",
  "type": "object",
  "properties": {
    "value": { "type": "string" },
    "children": {
      "type": "array",
      "items": {
        "$ref": "tree.json"
      }
    }
  }
}
~~~

Đây là kiểu đệ quy tự nhiên: node chứa danh sách node con. Validator phải xử lý theo semantics của JSON Schema và dữ liệu hữu hạn; không được coi mọi cycle là lỗi.

### Vòng dependency không hợp lệ

Một số hệ thống không cho phép vòng trong:

- Quan hệ kế thừa kiểu nếu nó tạo inheritance cycle.
- Import module nếu compiler yêu cầu graph không chu trình.
- Chuỗi tham chiếu tới alias mà không có kiểu nền.
- Dependency giữa các artifact build nếu không có cơ chế bootstrap.

Ví dụ:

~~~text
Module A imports Module B
Module B imports Module C
Module C imports Module A
~~~

Nếu ngôn ngữ hoặc build system cấm chu trình import, validator phải báo toàn bộ cycle hoặc ít nhất một đường dẫn giúp người phát triển tìm nguyên nhân.

### Kiểm tra strongly connected components

Với graph lớn, có thể dùng thuật toán phát hiện strongly connected components (SCC). Mỗi SCC có nhiều node hoặc một self-loop là vùng có chu trình. Sau đó áp dụng policy theo loại cạnh:

- Recursive schema references có thể được phép.
- Inheritance edges có thể phải acyclic.
- Build task dependencies phải acyclic trong DAG thông thường.
- Module import cycles tùy ngôn ngữ và compiler.

Không nên dùng một quy tắc cấm mọi cycle cho tất cả loại tham chiếu.

## 9. Kiểm tra đúng loại và đúng vị trí

Một tham chiếu có thể phân giải thành tài liệu tồn tại nhưng vẫn sai:

- Field yêu cầu Address nhưng tham chiếu tới AddressService.
- Response yêu cầu response component nhưng trỏ tới schema component.
- Protobuf field khai báo package sai.
- XSD type prefix trỏ tới namespace chưa được bind.
- Một operation tham chiếu parameter không phù hợp vị trí path/query/header.

Validator cần kiểm tra cả cú pháp lẫn ngữ nghĩa:

1. Cú pháp file và dialect/version.
2. Định danh và namespace.
3. Phân giải URI/path/fragment.
4. Kind của target.
5. Constraint của vị trí sử dụng.
6. Compatibility với consumer.

Một công cụ chỉ kiểm tra JSON/YAML parse thành công chưa đủ để chứng minh schema hợp lệ.

## 10. Ràng buộc giữa nhiều phần đặc tả

Tính toàn vẹn không dừng ở việc tham chiếu tồn tại. Các phần có thể phải thống nhất về tên, kiểu, cardinality, format, security và version.

### Constraint ở một schema

JSON Schema có thể mô tả:

- required: thuộc tính bắt buộc.
- type: loại dữ liệu.
- minimum, maximum: giới hạn số.
- minLength, maxLength: giới hạn chuỗi.
- enum hoặc const: tập giá trị.
- pattern: biểu thức chính quy.
- allOf: dữ liệu phải thỏa tất cả schema con.
- anyOf: dữ liệu phải thỏa ít nhất một schema con.
- oneOf: dữ liệu phải thỏa đúng một schema con.
- not: dữ liệu không được thỏa schema con.

Ví dụ:

~~~json
{
  "type": "object",
  "required": ["quantity", "unitPrice"],
  "properties": {
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "unitPrice": {
      "type": "number",
      "minimum": 0
    }
  },
  "additionalProperties": false
}
~~~

Schema này kiểm tra từng object theo các constraint đã khai báo. Nó không tự kiểm tra tổng tiền giữa nhiều record trong database hoặc tồn kho còn đủ hay không.

### Constraint giữa các phần

Một API có thể yêu cầu:

- Request field customerId cùng kiểu với identifier trong Customer schema.
- Response CustomerView.id dùng cùng format với request reference.
- Event OrderCreated mang schema version tương thích với consumer.
- Enum trạng thái trong API khớp trạng thái mà message consumer xử lý.
- Một route yêu cầu security scheme được khai báo.

Các điều kiện này thường cần contract linter hoặc custom rule trên toàn bộ API model. Một JSON Schema validator đơn lẻ không nhất thiết hiểu mối quan hệ nghiệp vụ giữa các file.

### Referential integrity trong SQL

Trong relational database, foreign key là constraint dữ liệu:

~~~sql
CREATE TABLE customer (
    id VARCHAR(40) PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customer(id)
);
~~~

Database từ chối record order tham chiếu customer không tồn tại, tùy constraint và transaction. Đây là integrity ở cấp dữ liệu lưu trữ.

Schema API có thể mô tả customerId là string, nhưng không thể thay thế foreign key. Hai tầng bổ sung cho nhau: schema kiểm tra hình dạng payload; database kiểm tra quan hệ giữa record thực tế.

## 11. Type compatibility giữa producer và consumer

Một schema thường có producer tạo dữ liệu và consumer đọc dữ liệu. Khi schema thay đổi, cần xác định hướng compatibility.

- **Backward compatibility:** consumer mới đọc được dữ liệu do producer cũ tạo.
- **Forward compatibility:** consumer cũ đọc được dữ liệu do producer mới tạo.
- **Full compatibility:** đáp ứng cả hai hướng theo quy tắc của registry/format.

Các quy tắc cụ thể phụ thuộc định dạng. Ví dụ thêm field optional có default thường dễ tương thích hơn thêm field required không có default. Đổi kiểu field, đổi enum hoặc xóa field có thể phá consumer tùy cách xử lý unknown fields và evolution policy.

### Producer và consumer không nhất thiết nâng cấp cùng lúc

Trong hệ thống event-driven, producer có thể deploy trước consumer hoặc ngược lại. Do đó, schema evolution cần tính đến dữ liệu cũ còn lưu, message đang nằm trong queue và consumer chưa được nâng cấp.

Một quy trình an toàn thường:

1. Thêm field mới theo cách tương thích.
2. Consumer chấp nhận cả payload cũ và mới.
3. Producer bắt đầu gửi field mới.
4. Quan sát tỷ lệ consumer đã xử lý đúng.
5. Chỉ loại bỏ field cũ khi mọi consumer và dữ liệu tồn đọng đã được xử lý.

Không nên xóa hoặc đổi nghĩa field chỉ vì code producer hiện tại đã được cập nhật.

### Semantic compatibility quan trọng hơn cú pháp

Hai schema có thể tương thích về kiểu nhưng khác nghĩa. Ví dụ amount từ đơn vị đồng chuyển sang đơn vị xu vẫn là number, nhưng consumer sẽ tính sai. Đổi timezone semantics, currency semantics hoặc meaning của enum cũng có thể phá hợp đồng dù schema validator không phát hiện.

Vì vậy, schema nên ghi rõ đơn vị, format, timezone, nullability và meaning trong description/documentation; contract tests cần kiểm tra hành vi thực tế.

## 12. Định tuyến tham chiếu và nguồn tin cậy

Tham chiếu liên tài liệu có thể yêu cầu đọc file hoặc tải URI từ network. Resolver cần có chính sách rõ:

- Danh sách repository/host được phép.
- Quy tắc xử lý URI tương đối.
- Timeout và giới hạn kích thước.
- Cache và thời hạn cache.
- Xác minh digest/signature nếu yêu cầu.
- Xử lý redirect.
- Hành vi khi nguồn không khả dụng.
- Không cho schema tùy ý truy cập file hệ thống hoặc metadata endpoint nhạy cảm.

### Rủi ro SSRF và truy cập file ngoài ý muốn

Nếu validator nhận schema từ người dùng và tự tải mọi $ref URL, kẻ tấn công có thể thử khiến validator truy cập dịch vụ nội bộ, localhost hoặc file cục bộ. Đây là rủi ro SSRF và local file disclosure.

Biện pháp:

- Tắt network resolution mặc định với schema không tin cậy.
- Allowlist host và scheme.
- Chặn private/link-local IP và kiểm tra redirect.
- Kiểm tra địa chỉ IP sau DNS resolution và sau mỗi redirect để hạn chế DNS rebinding hoặc chuyển hướng sang mạng nội bộ.
- Giới hạn độ sâu, số lượng reference và dung lượng tài liệu.
- Không cho file: hoặc đường dẫn tuyệt đối nếu không có nhu cầu được kiểm soát.
- Dùng registry/mirror đã xác minh thay vì tải URL tùy ý.

Tính toàn vẹn của schema bao gồm cả nguồn gốc tài liệu, không chỉ nội dung cú pháp.

## 13. Cache và tính nhất quán của resolver

Resolver có thể cache tài liệu đã tải hoặc kết quả resolve để tăng tốc. Nhưng cache phải gắn với identity/version/content phù hợp.

Các lỗi phổ biến:

- Cùng URL trả nội dung khác nhau nhưng cache không revalidate.
- Version alias như latest thay đổi mà cache key không đổi.
- Tài liệu được sửa tại URL cũ nhưng consumer vẫn dùng bản đã cache.
- Registry trả artifact khác với digest đã ghi nhận.
- Cache một target đã resolve nhưng không invalidated khi namespace mapping đổi.

Một cách an toàn là tham chiếu version bất biến hoặc digest nội dung, kiểm tra ETag/Last-Modified theo chính sách và ghi nhận chính xác dependency set đã resolve trong build artifact.

Nếu build phải reproducible, cần có lock/manifest ghi lại mọi schema reference đã dùng, không chỉ schema gốc.

## 14. Quy trình kiểm tra tính toàn vẹn của một tập schema

Một pipeline kiểm tra có thể chia thành nhiều giai đoạn:

~~~mermaid
flowchart TD
    A[Load documents] --> B[Parse and identify dialect]
    B --> C[Collect IDs and namespaces]
    C --> D[Resolve references]
    D --> E[Check target kind and version]
    E --> F[Build reference graph]
    F --> G[Check cycles and constraints]
    G --> H[Validate sample data]
    H --> I[Compatibility and contract tests]
    I --> J[Publish validated schema set]
~~~

### Giai đoạn 1: parse và xác định dialect

Kiểm tra JSON/YAML/XML/proto syntax, version/dialect và cấu trúc tối thiểu. Không parse được thì không thể tiếp tục resolve an toàn.

### Giai đoạn 2: thu thập identity

Thu thập $id, anchor, namespace, package, component name, subject/version hoặc ID tương ứng. Phát hiện định danh trùng và mapping mơ hồ.

### Giai đoạn 3: resolve references

Giải quyết URI tương đối, path, fragment, import và registry reference theo đúng semantics của ecosystem. Ghi lại source, target và lỗi chi tiết.

### Giai đoạn 4: kiểm tra ngữ nghĩa

Kiểm tra target đúng kind, version compatible, namespace hợp lệ, constraint composition và cycle policy.

### Giai đoạn 5: kiểm tra dữ liệu mẫu

Chạy validator trên payload hợp lệ và payload không hợp lệ. Xác nhận schema được dùng đúng trong code generator, API gateway hoặc message consumer.

### Giai đoạn 6: kiểm tra compatibility

So sánh schema mới với version đã phát hành và các consumer được hỗ trợ. Chỉ publish khi policy tương thích được thỏa hoặc có ngoại lệ được phê duyệt.

## 15. Phân biệt các tầng validation

| Tầng | Kiểm tra | Ví dụ |
|---|---|---|
| Syntax | Tài liệu có parse được không? | JSON/YAML/XML hợp lệ |
| Schema meta-validation | Schema có đúng dialect và cấu trúc không? | JSON Schema meta-schema validation |
| Reference resolution | Đích tham chiếu có tồn tại không? | $ref không bị unresolved |
| Semantic validation | Đích đúng loại và constraint hợp lệ không? | OpenAPI response ref trỏ tới Response |
| Data validation | Payload có thỏa schema không? | quantity là integer và >= 1 |
| Cross-schema validation | Các phần có thống nhất không? | Request/response/event dùng cùng identifier contract |
| Compatibility validation | Thay đổi có phá consumer không? | Schema Registry compatibility check |
| Persistence integrity | Dữ liệu thực có giữ quan hệ không? | SQL foreign key |

Một tầng PASS không bảo đảm tất cả tầng sau PASS. JSON parse thành công không có nghĩa reference hợp lệ; schema hợp lệ không có nghĩa payload hợp lệ; payload hợp lệ không có nghĩa foreign key hoặc domain rule thỏa mãn.

## 16. Kiểm thử tham chiếu và constraint

Một test suite tốt nên có cả trường hợp đúng và sai.

### Test tham chiếu hợp lệ

- Local $ref trỏ tới $defs tồn tại.
- External $ref resolve được theo base URI.
- Anchor tồn tại và duy nhất.
- Import tìm được file và package/namespace đúng.
- Component reference trỏ đúng kind.
- Recursive schema được validator hỗ trợ.

### Test tham chiếu không hợp lệ

- File đích không tồn tại.
- Fragment hoặc JSON Pointer sai.
- $id trùng.
- Namespace prefix chưa khai báo.
- Target tồn tại nhưng sai kind.
- Version không tương thích.
- Import cycle bị policy cấm.
- URI ngoài allowlist hoặc vượt giới hạn resolver.

### Test constraint

- Giá trị biên min/max.
- Field required bị thiếu.
- Enum có giá trị không được phép.
- oneOf khớp 0 hoặc nhiều hơn 1 nhánh.
- allOf có các constraint mâu thuẫn.
- Field bổ sung bị cấm hoặc được cho phép theo schema.
- Recursive data sâu bất thường bị giới hạn phù hợp.

### Test compatibility

Lưu schema version cũ làm fixture, tạo schema version mới và chạy compatibility checker. Bổ sung consumer fixture cũ để xác nhận consumer hiện tại vẫn đọc được payload mới nếu đó là yêu cầu.

Không chỉ snapshot schema text; cần test semantics sau khi resolver và validator đã xử lý toàn bộ reference graph.

## 17. Lỗi tham chiếu thường gặp và cách điều tra

### Unresolved reference

Kiểm tra base URI, đường dẫn tương đối, tên file, fragment, case sensitivity và mapping registry. Một lỗi phổ biến là chuyển file sang thư mục mới nhưng không cập nhật các relative reference.

### Duplicate identity

Hai tài liệu có cùng $id hoặc cùng canonical identifier khiến resolver không biết tài liệu nào là nguồn chuẩn. Mỗi identity cần một owner và lifecycle rõ.

### Wrong target kind

Đích có tồn tại nhưng không phải schema/response/parameter mà vị trí sử dụng yêu cầu. Kiểm tra component category và API của validator.

### Stale reference

Consumer vẫn tham chiếu version cũ hoặc alias đã đổi. Kiểm tra lock/manifest, cache và registry metadata.

### Cyclic dependency

In ra cycle path và phân loại cạnh. Đệ quy schema có thể hợp lệ, nhưng chu trình kế thừa hoặc build dependency có thể không hợp lệ.

### Validator và runtime hiểu khác nhau

Code generator có thể dùng dialect hoặc version khác với runtime validator. Ghi nhận tool version, schema dialect và resolver configuration trong build. Dùng cùng bộ contract tests ở cả hai môi trường khi có thể.

## 18. Tổ chức schema để giảm rủi ro

Một cấu trúc repository có thể tách theo domain:

~~~text
schemas/
  common/
    money.schema.json
    address.schema.json
  customer/
    customer.schema.json
    customer-api.yaml
  order/
    order.schema.json
    order-api.yaml
  events/
    order-created.avsc
~~~

Một số nguyên tắc:

- Định nghĩa chung thuộc domain owner rõ ràng.
- Không tạo common khổng lồ chứa mọi thứ.
- Schema dùng chung cần versioning và compatibility policy.
- Mỗi tài liệu cần canonical identity và dialect/version.
- Relative reference phải ổn định trong packaging.
- Build phải đóng gói đầy đủ schema dependencies hoặc ghi lại cách resolve.
- Thay đổi breaking cần migration plan và consumer review.

Tổ chức theo domain giúp tránh phụ thuộc vòng do nhiều nhóm cùng sửa một tập định nghĩa dùng chung.

## 19. Checklist trước khi phát hành một schema set

- Mọi tài liệu parse được và khai báo đúng dialect/version.
- Mỗi schema resource có identity ổn định.
- Không có định danh trùng hoặc mapping mơ hồ.
- Mọi reference resolve được tới đúng target kind.
- Relative URI được giải quyết theo base URI dự kiến.
- Import/include và namespace hợp lệ.
- Cycle được phân loại theo policy của ngôn ngữ.
- Constraint trong và giữa các schema không mâu thuẫn.
- Payload mẫu hợp lệ và không hợp lệ được kiểm tra.
- Producer/consumer compatibility đã được xác minh.
- Version/digest của dependency schema được ghi lại.
- Resolver giới hạn nguồn tải và tài nguyên.
- Cache được invalidated đúng khi nội dung hoặc identity đổi.
- SQL foreign key/domain integrity được kiểm tra ở tầng dữ liệu khi cần.
- Runtime validator và code generator dùng semantics tương thích.

## 20. Những hiểu lầm thường gặp

**“File tham chiếu tồn tại là schema hợp lệ.”** Không đủ. Cần kiểm tra fragment, target kind, dialect, version và constraint.

**“$ref chỉ là copy/paste schema.”** Không đúng. Resolver phải tuân theo base URI, dialect, fragment và evaluation semantics.

**“Schema kiểm tra customerId tồn tại trong database.”** Không đúng. Schema thường kiểm tra hình dạng dữ liệu; database/service mới xác minh record cụ thể.

**“Mọi cycle đều là lỗi.”** Không đúng. Recursive schema có thể hợp lệ; cycle trong inheritance hoặc build graph có thể bị cấm.

**“Hai schema cùng field thì nên dùng chung một component.”** Không nhất thiết. Tái sử dụng chỉ tốt khi chúng cùng một khái niệm và có cùng lifecycle.

**“Thêm field luôn tương thích ngược.”** Không đúng trong mọi format và consumer. Required/default/unknown-field semantics quyết định compatibility.

**“Validator parse được là validator hiểu đúng schema.”** Không đúng. Cần xác minh dialect, feature support, resolver và version.

**“Có thể tải mọi URL trong $ref.”** Không an toàn. Cần allowlist, giới hạn network/file access và kiểm tra nguồn.

**“Cache resolver chỉ cần key theo URL.”** Không đủ nếu nội dung tại URL có thể thay đổi. Dùng version bất biến hoặc digest và invalidation rõ.

## 21. Tự kiểm tra mức độ hiểu

1. Phân biệt schema reference và data reference bằng ví dụ.
2. Vì sao canonical identity khác với đường dẫn file?
3. $id, base URI và fragment phối hợp thế nào khi resolve $ref?
4. Vì sao một reference có thể resolve được nhưng vẫn sai?
5. Phân biệt local reference và external reference.
6. Vì sao không nên cấm mọi cycle trong reference graph?
7. Referential integrity của schema khác SQL foreign key ra sao?
8. Backward compatibility và forward compatibility khác nhau thế nào?
9. Một validator cần kiểm tra những tầng nào trước khi phát hành schema set?
10. Vì sao resolver tải URL tùy ý có thể tạo rủi ro bảo mật?

Tham chiếu làm cho đặc tả có thể chia nhỏ và tái sử dụng, nhưng cũng tạo ra một graph phụ thuộc cần được quản lý. Hãy xác định identity, namespace, version và semantics của từng loại reference; kiểm tra target tồn tại, đúng loại và tương thích; phân biệt đệ quy hợp lệ với chu trình bị cấm; cuối cùng xác minh cả schema, payload và quan hệ dữ liệu ở đúng tầng. Nhờ vậy, validator và engine có thể thực thi một hợp đồng nhất quán thay vì dựa vào giả định rằng mọi phần đặc tả đều đang đồng bộ.
