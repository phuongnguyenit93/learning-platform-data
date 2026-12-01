# Mô hình hóa API entity và metadata cần thiết

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của entity API trong Software Catalog và phân biệt nó với Component cung cấp API.
- Khai báo API entity bằng apiVersion, kind, metadata và spec đúng cấu trúc.
- Chọn spec.type, lifecycle, owner, system và definition phù hợp.
- Tổ chức metadata gồm name, title, description, tags, labels, annotations và links.
- Lưu API definition trực tiếp trong descriptor hoặc tham chiếu file OpenAPI/AsyncAPI bên ngoài.
- Liên kết API với Component cung cấp hoặc tiêu thụ API bằng providesApis và consumesApis.
- Kiểm tra quan hệ, nguồn ingest và chất lượng API entity trong portal DEVOPS_BACKSTAGE.

## 1. API entity trong Software Catalog

Software Catalog không chỉ lưu danh sách repository hoặc service. Catalog còn mô hình hóa những giao diện mà các Component công bố cho hệ thống khác sử dụng. Trong Backstage, một giao diện như vậy được mô tả bằng entity có kind API.

API entity đại diện cho **hợp đồng của một API**: định dạng, phiên bản hợp đồng, trạng thái vòng đời, nhóm chịu trách nhiệm, hệ thống liên quan và nội dung định nghĩa. Hợp đồng có thể dùng OpenAPI, AsyncAPI, GraphQL, Protocol Buffers/gRPC hoặc một định dạng khác do tổ chức quy ước.

API entity giúp lập trình viên trả lời các câu hỏi:

- API này có chức năng gì và được mô tả bằng chuẩn nào?
- Nhóm nào chịu trách nhiệm duy trì API?
- API thuộc System nào?
- Component nào cung cấp API và Component nào đang tiêu thụ API?
- Hợp đồng hiện tại có phiên bản và endpoint gốc nào?
- API đang ở giai đoạn thử nghiệm, production hay deprecated?

API entity là bản mô tả hợp đồng trong Catalog. Nó không tự tạo HTTP endpoint, không triển khai service, không cấp API key và không thay thế API Gateway. Những hoạt động đó vẫn do service runtime, gateway, identity provider và hạ tầng tương ứng đảm nhiệm.

### 1.1. Phân biệt API entity với Component

Hai entity này có liên quan nhưng đại diện cho hai khái niệm khác nhau:

| Entity | Mô tả | Ví dụ |
| --- | --- | --- |
| Component | Đơn vị phần mềm được xây dựng, triển khai hoặc vận hành. | orders-service, checkout-service. |
| API | Hợp đồng giao tiếp mà Component công bố hoặc sử dụng. | orders-api, inventory-events. |

Một Component có thể cung cấp nhiều API. Một Component khác có thể tiêu thụ nhiều API. Một API cũng có thể được nhiều Component sử dụng. Việc tách entity giúp Catalog thể hiện quan hệ giữa các service mà không phải nhúng toàn bộ hợp đồng vào metadata của Component.

```mermaid
flowchart LR
    A[Component: orders-service] -->|providesApi| B[API: orders-api]
    C[Component: checkout-service] -->|consumesApi| B
    D[Component: fulfillment-service] -->|consumesApi| B
    B -->|partOf| E[System: commerce-platform]
```

### 1.2. API entity không phải bản triển khai API

Một API definition có thể chứa paths, operations, messages, schema, server URL hoặc service/method trong hợp đồng. Các nội dung này giúp developer hiểu cách tích hợp và giúp giao diện/plugin hiển thị tài liệu.

Catalog không xác nhận rằng endpoint đang chạy, không kiểm tra mọi operation có thể gọi được và không bảo đảm runtime tuân thủ hợp đồng. Muốn kiểm tra runtime, cần kết hợp health check, contract test, API gateway, monitoring hoặc công cụ chuyên dụng.

## 2. Cấu trúc chuẩn của API entity

API entity dùng envelope chung của Software Catalog:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API

metadata:
  name: orders-api
  description: Hợp đồng HTTP API cho nghiệp vụ đơn hàng.

spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Orders API
      version: 1.4.0
    servers:
      - url: https://api.acme.example.com/orders/v1
    paths: {}
```

Các trường gốc:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| apiVersion | Có | Phiên bản descriptor của Catalog. Với API kind chuẩn, dùng backstage.io/v1alpha1. |
| kind | Có | Phải là API. |
| metadata | Có | Định danh và thông tin mô tả API. |
| spec | Có | Các thuộc tính đặc thù của API entity. |

Đối với kind API, các trường chính trong spec:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| type | Có | Định dạng hợp đồng, ví dụ openapi, asyncapi, graphql, grpc. |
| lifecycle | Có | Trạng thái vòng đời của API. |
| owner | Có | Group hoặc User chịu trách nhiệm về API. |
| system | Không | System mà API thuộc về. |
| definition | Có | Nội dung hợp đồng tương ứng với type. |

spec.type, spec.lifecycle, spec.owner và spec.definition là các trường cần có để API entity có ý nghĩa đầy đủ. spec.system hữu ích khi tổ chức mô hình hóa API theo các sản phẩm hoặc hệ thống lớn hơn.

## 3. Khai báo metadata

Metadata giúp người dùng nhận diện, tìm kiếm, phân loại và truy cập thông tin liên quan đến API. metadata.name là định danh máy dùng trong entity reference; các trường còn lại bổ sung ngữ cảnh hiển thị và tích hợp.

### 3.1. name và namespace

metadata.name là định danh của API entity. Tên phải ổn định, duy nhất trong cùng kind và namespace, không phân biệt chữ hoa/thường. Theo quy tắc mặc định, tên dài từ 1 đến 63 ký tự và dùng chữ, số, dấu gạch ngang, dấu chấm hoặc gạch dưới theo quy tắc của Catalog.

Ví dụ:

```yaml
metadata:
  name: orders-api
```

metadata.namespace là tùy chọn. Nếu không khai báo, entity thuộc namespace default. Khi tổ chức có nhiều nhóm hoặc môi trường có thể trùng tên, namespace giúp tránh xung đột:

```yaml
metadata:
  namespace: commerce
  name: orders-api
```

Entity reference đầy đủ của ví dụ là api:commerce/orders-api. Nếu namespace là default, có thể dùng dạng rút gọn orders-api trong nhiều descriptor.

### 3.2. title và description

metadata.title là tên hiển thị thân thiện, có thể chứa dấu cách và ký tự đặc biệt. metadata.description là mô tả ngắn về mục đích của API.

```yaml
metadata:
  name: orders-api
  title: Orders API
  description: >
    Cung cấp các operation để tạo, tra cứu và cập nhật đơn hàng
    cho các ứng dụng trong Commerce Platform.
```

Nên viết description để người tiêu thụ hiểu API phục vụ nghiệp vụ nào. Tránh mô tả chung như REST API vì không cho biết API giải quyết vấn đề gì.

### 3.3. tags

metadata.tags là danh sách chuỗi giúp phân loại và tìm kiếm entity:

```yaml
metadata:
  tags:
    - commerce
    - orders
    - rest
    - openapi
```

Tags không phải taxonomy bắt buộc của Backstage. DEVOPS_BACKSTAGE nên thống nhất cách viết giữa các nhóm, ví dụ dùng rest thay vì trộn REST, rest-api và http-api nếu chúng cùng diễn tả một ý.

### 3.4. labels

metadata.labels là các cặp key/value, phù hợp với dữ liệu phân loại cần lọc theo một giá trị cụ thể:

```yaml
metadata:
  labels:
    acme.io/business-domain: commerce
    acme.io/exposure: internal
```

Khác với tags là danh sách từ khóa, labels có khóa và giá trị. Dùng prefix domain do tổ chức quản lý để tránh trùng key với plugin hoặc nhóm khác.

### 3.5. annotations

metadata.annotations lưu chuỗi metadata không định danh, thường dùng để liên kết entity với hệ thống ngoài:

```yaml
metadata:
  annotations:
    acme.io/api-review: quarterly
    acme.io/contract-repository: https://github.com/acme/api-contracts
```

Annotation phù hợp cho thông tin phục vụ tích hợp, đường dẫn hệ thống hoặc khóa tham chiếu. Chỉ dùng prefix backstage.io/ cho các annotation đã được Backstage định nghĩa; annotation riêng của tổ chức nên dùng domain riêng.

Không đưa token, password, private key hoặc thông tin xác thực vào annotation. Entity metadata có thể được đọc bởi nhiều người dùng và plugin trong portal.

### 3.6. links

metadata.links chứa các liên kết ngoài có ích cho người đọc:

```yaml
metadata:
  links:
    - url: https://docs.acme.example.com/orders-api
      title: Tài liệu tích hợp
      icon: docs
      type: documentation
    - url: https://status.acme.example.com
      title: Trạng thái dịch vụ
      icon: dashboard
      type: monitoring
```

Mỗi link cần có url; title, icon và type là tùy chọn. Links phục vụ điều hướng và cung cấp ngữ cảnh. Nếu có annotation chuẩn của Backstage cho một mục đích cụ thể, ưu tiên annotation thay vì tự tạo một link có ý nghĩa trùng lặp.

## 4. Mô hình hóa các trường trong spec

### 4.1. spec.type — định dạng hợp đồng

spec.type cho biết nội dung spec.definition tuân theo định dạng nào. Backstage nhận các giá trị dạng chuỗi và cho phép tổ chức xây dựng taxonomy riêng. Một số giá trị thông dụng:

| Type | Định dạng | Trường hợp sử dụng |
| --- | --- | --- |
| openapi | OpenAPI 2 hoặc 3, YAML hoặc JSON | HTTP/REST API. |
| asyncapi | AsyncAPI 2 hoặc 3 | Event-driven API, message channel và event contract. |
| graphql | GraphQL schema | API truy vấn GraphQL. |
| grpc | Protocol Buffers | Service và message contract cho gRPC. |

Một số plugin hoặc widget của Backstage có thể nhận biết openapi để hiển thị API definition bằng viewer tương ứng. Với type tự định nghĩa, Catalog vẫn có thể lưu entity nhưng giao diện chuyên biệt cần plugin hiểu type đó.

Không dùng spec.type để thay cho tên framework hoặc môi trường triển khai. Các thông tin như spring-boot, kubernetes, internal phù hợp hơn với tags hoặc labels.

### 4.2. spec.lifecycle — vòng đời API

spec.lifecycle cho biết API đang ở giai đoạn nào:

| Giá trị thường dùng | Ý nghĩa |
| --- | --- |
| experimental | API thử nghiệm, chưa có cam kết ổn định như API production. |
| production | API đã được vận hành và duy trì. |
| deprecated | API đang ở cuối vòng đời và có thể bị loại bỏ. |

Catalog chấp nhận các giá trị lifecycle dạng chuỗi. Tổ chức có thể mở rộng taxonomy nhưng cần thống nhất giữa các nhóm. Không dùng lifecycle để thay cho version của hợp đồng: production không có nghĩa API là phiên bản 1.0.

Khi API được thay thế, nên ghi rõ thời điểm ngừng hỗ trợ và hướng dẫn migration trong description hoặc tài liệu liên kết. Đồng thời cập nhật lifecycle và contract để consumer nhận biết trạng thái.

### 4.3. spec.owner — nhóm chịu trách nhiệm

spec.owner là entity reference tới Group hoặc User chịu trách nhiệm cuối cùng về API:

```yaml
spec:
  owner: group:default/team-orders
```

Owner là đầu mối xử lý lỗi, thay đổi hợp đồng, hỗ trợ consumer và duy trì chất lượng API. Nên trỏ tới Group thay vì một cá nhân nếu API được duy trì bởi một nhóm.

Catalog tạo quan hệ ownedBy từ API tới owner và quan hệ ngược ownerOf. Thông tin owner chủ yếu phục vụ hiển thị trách nhiệm trong Backstage; nó không tự cấp quyền gọi API, không thay thế authorization ở runtime và không thay thế quyền trên repository.

### 4.4. spec.system — nhóm API vào một System

spec.system là entity reference tới System mà API thuộc về:

```yaml
spec:
  system: commerce-platform
```

System gom các Component và API liên quan thành một sản phẩm hoặc hệ thống lớn hơn. Khi khai báo spec.system, Catalog tạo quan hệ partOf từ API tới System và quan hệ ngược hasPart.

Chỉ khai báo System nếu entity System đó tồn tại trong Catalog. Dùng entity reference đầy đủ nếu API và System thuộc namespace khác nhau.

### 4.5. spec.definition — hợp đồng API

spec.definition là nội dung định nghĩa API và là trường bắt buộc. Nội dung phải phù hợp với spec.type.

Với OpenAPI 3, definition thường chứa:

- openapi: phiên bản OpenAPI.
- info: tên, phiên bản hợp đồng và thông tin mô tả.
- servers: base URL của API.
- paths: các path và operation.
- components: schema, security scheme và thành phần dùng lại.

Ví dụ rút gọn:

```yaml
spec:
  type: openapi
  definition: |
    openapi: 3.0.3
    info:
      title: Orders API
      version: 1.4.0
    servers:
      - url: https://api.acme.example.com/orders/v1
    paths:
      /orders:
        get:
          operationId: listOrders
          summary: Lấy danh sách đơn hàng
          responses:
            '200':
              description: Danh sách đơn hàng
```

Đặt base URL ngay trong definition. Với OpenAPI 3, dùng servers; với OpenAPI 2, dùng host, basePath và schemes; với AsyncAPI, dùng servers. Nếu thiếu base URL, một số widget như OpenAPI viewer có thể fallback về URL của Backstage instance, làm ví dụ thử API trỏ sai đích.

## 5. Lưu API definition trực tiếp hay tham chiếu file?

Có hai cách phổ biến để cung cấp definition cho API entity.

### 5.1. Nhúng definition trong descriptor

Với hợp đồng ngắn hoặc cần một file tự chứa, có thể dùng block scalar:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: inventory-api
  description: API tra cứu tồn kho.
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-inventory
  definition: |
    openapi: 3.0.3
    info:
      title: Inventory API
      version: 2.1.0
    servers:
      - url: https://api.acme.example.com/inventory/v2
    paths:
      /items/{itemId}:
        get:
          operationId: getInventoryItem
          parameters:
            - name: itemId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Thông tin tồn kho
```

Ưu điểm là dễ đọc toàn bộ entity trong một file. Nhược điểm là descriptor có thể dài và khó tái sử dụng definition khi nhiều công cụ cần cùng một hợp đồng.

### 5.2. Dùng $text để tham chiếu file OpenAPI

Với hợp đồng lớn, nên lưu API definition thành file riêng trong repository:

```text
orders-api/
├── api-info.yaml
├── catalog-info.yaml
└── openapi.yaml
```

Trong api-info.yaml, dùng $text:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-api
  title: Orders API
  description: Hợp đồng HTTP API cho nghiệp vụ đơn hàng.
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  definition:
    $text: ./openapi.yaml
```

Catalog đọc nội dung openapi.yaml và nhúng thành chuỗi trong spec.definition. Đường dẫn tương đối được tính từ thư mục chứa descriptor có placeholder, ở ví dụ này là thư mục chứa api-info.yaml.

Descriptor format hỗ trợ ba kiểu thay thế:

| Placeholder | Cách xử lý nội dung file | Trường hợp dùng |
| --- | --- | --- |
| $text | Đọc nội dung dưới dạng văn bản và nhúng thành string. | API definition yêu cầu một chuỗi như OpenAPI hoặc GraphQL schema. |
| $json | Parse file JSON thành object. | Metadata hoặc cấu trúc JSON cần được nhúng như object. |
| $yaml | Parse file YAML thành object. | Dữ liệu YAML cần được nhúng như object. |

Với spec.definition, thường dùng $text vì trường này chứa definition dưới dạng chuỗi.

### 5.3. Tham chiếu file từ URL ngoài

Cũng có thể tham chiếu definition từ URL:

```yaml
spec:
  type: openapi
  definition:
    $text: https://contracts.acme.example.com/openapi/orders.yaml
```

Nếu URL nằm ngoài các integration source mặc định như GitHub, backend có thể yêu cầu khai báo host trong backend.reading.allow:

```yaml
backend:
  reading:
    allow:
      - host: contracts.acme.example.com
        paths:
          - /openapi/
```

Nên giới hạn host và path ở mức cần thiết. Không mở allowlist quá rộng hoặc cho descriptor tùy ý tải nội dung từ URL do người dùng kiểm soát. Backend phải chỉ đọc các nguồn tin cậy, tránh rủi ro SSRF và nội dung hợp đồng bị thay đổi ngoài quy trình review.

### 5.4. Quản lý version của API contract

Trong API entity chuẩn, version của hợp đồng thường nằm trong nội dung definition, ví dụ info.version của OpenAPI. spec.type, spec.lifecycle và metadata.name có ý nghĩa khác nhau:

| Trường | Ý nghĩa |
| --- | --- |
| metadata.name | Định danh API entity trong Catalog. |
| spec.type | Định dạng hợp đồng. |
| spec.lifecycle | Trạng thái vòng đời của API. |
| info.version trong OpenAPI | Phiên bản hợp đồng API được mô tả. |

API kind chuẩn không định nghĩa một trường spec.version chung. Nếu tổ chức cần nhiều phiên bản API cùng tồn tại và được tham chiếu độc lập, hãy thống nhất cách mô hình hóa entity riêng, chẳng hạn orders-api-v1 và orders-api-v2, hoặc dùng quy ước versioning của API platform. Không tự thêm spec.version rồi kỳ vọng mọi plugin Backstage hiểu trường đó.

## 6. Liên kết API entity với Component

API entity có owner và có thể thuộc một System, nhưng Catalog còn cần biết Component nào cung cấp hoặc tiêu thụ API đó.

### 6.1. Component cung cấp API với providesApis

Trong Component descriptor của service cung cấp API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  description: Backend service quản lý đơn hàng.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  providesApis:
    - api:default/orders-api
```

spec.providesApis là danh sách entity reference tới các API do Component cung cấp. Catalog tạo quan hệ:

- providesApi: từ Component tới API.
- apiProvidedBy: từ API tới Component.

### 6.2. Component tiêu thụ API với consumesApis

Trong Component descriptor của service sử dụng API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  description: Service điều phối quy trình thanh toán.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  system: commerce-platform
  consumesApis:
    - api:default/orders-api
```

spec.consumesApis mô tả các API mà Component phụ thuộc để thực hiện chức năng. Catalog tạo quan hệ:

- consumesApi: từ Component tới API.
- apiConsumedBy: từ API tới Component.

Đây là quan hệ mô tả trong Catalog, không tự cấu hình network route, service discovery hoặc quyền gọi API. Runtime vẫn cần DNS, gateway, authentication và authorization phù hợp.

### 6.3. Quan hệ giữa API, Component và System

Với các descriptor trên, Catalog có thể hình thành đồ thị:

```mermaid
flowchart TD
    API[API: orders-api] -->|ownedBy| O[Group: team-orders]
    API -->|partOf| S[System: commerce-platform]
    ORD[Component: orders-service] -->|providesApi| API
    CHECK[Component: checkout-service] -->|consumesApi| API
```

Khi đọc relation từ API entity, có thể thấy ownedBy, partOf, apiProvidedBy và apiConsumedBy. Relations là dữ liệu do Catalog processors suy ra và gắn vào entity; không khai báo trực tiếp trường relations trong descriptor YAML.

## 7. Ví dụ hoàn chỉnh cho DEVOPS_BACKSTAGE

Tình huống: DEVOPS_BACKSTAGE quản lý một API phục vụ nghiệp vụ đơn hàng. Team Orders chịu trách nhiệm về hợp đồng, Orders Service triển khai API và Checkout Service sử dụng API để tạo đơn.

### 7.1. API descriptor — api-info.yaml

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-api
  title: Orders API
  description: >
    API cho phép tạo và tra cứu đơn hàng trong Commerce Platform.
  tags:
    - commerce
    - orders
    - rest
    - openapi
  labels:
    acme.io/exposure: internal
  annotations:
    acme.io/contract-review: quarterly
  links:
    - url: https://docs.acme.example.com/orders-api
      title: Hướng dẫn tích hợp
      icon: docs
      type: documentation
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  definition:
    $text: ./openapi.yaml
```

### 7.2. API definition — openapi.yaml

```yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.4.0
  description: Hợp đồng HTTP API cho nghiệp vụ đơn hàng.
servers:
  - url: https://api.acme.example.com/orders/v1
paths:
  /orders:
    get:
      operationId: listOrders
      summary: Lấy danh sách đơn hàng
      responses:
        '200':
          description: Trả về danh sách đơn hàng.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Order'
    post:
      operationId: createOrder
      summary: Tạo đơn hàng
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Đơn hàng đã được tạo.
        '400':
          description: Dữ liệu yêu cầu không hợp lệ.
components:
  schemas:
    Order:
      type: object
      required:
        - id
        - status
      properties:
        id:
          type: string
        status:
          type: string
          enum:
            - pending
            - confirmed
            - cancelled
    CreateOrderRequest:
      type: object
      required:
        - customerId
      properties:
        customerId:
          type: string
```

info.version: 1.4.0 là version của hợp đồng OpenAPI. Base URL nằm trong servers, còn spec.type: openapi cho Catalog biết cách diễn giải definition.

### 7.3. Component cung cấp API — catalog-info.yaml

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-service
  title: Orders Service
  description: Backend service quản lý vòng đời đơn hàng.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: commerce-platform
  providesApis:
    - api:default/orders-api
```

### 7.4. Component tiêu thụ API — checkout-info.yaml

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  title: Checkout Service
  description: Điều phối quy trình checkout và tạo đơn hàng.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  system: commerce-platform
  consumesApis:
    - api:default/orders-api
```

### 7.5. Đăng ký các descriptor vào Catalog

Nếu các file được lưu riêng, cần bảo đảm Catalog ingest cả API descriptor và Component descriptor. Ví dụ cấu hình location trỏ tới các file trong repository:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/orders-api/blob/main/api-info.yaml
    - type: url
      target: https://github.com/acme/orders-api/blob/main/catalog-info.yaml
    - type: url
      target: https://github.com/acme/checkout-service/blob/main/catalog-info.yaml
```

Đường dẫn và loại location phải phù hợp với SCM integration mà backend đang cấu hình. Nếu tổ chức dùng discovery provider hoặc đăng ký Location qua giao diện Catalog, hãy bảo đảm các descriptor tương ứng đều được phát hiện.

Khi ingest thành công:

1. Tìm orders-api với kind API trong Catalog.
2. Mở entity và kiểm tra type, lifecycle, owner, system và definition.
3. Kiểm tra Orders Service xuất hiện trong danh sách Component cung cấp API.
4. Kiểm tra Checkout Service xuất hiện trong danh sách Component tiêu thụ API.
5. Mở definition và xác nhận OpenAPI viewer đọc đúng contract cùng base URL.

## 8. Kiểm tra API entity qua Catalog

### 8.1. Kiểm tra bằng giao diện

Trong Backstage:

1. Mở Software Catalog.
2. Lọc theo kind API hoặc tìm tên orders-api.
3. Kiểm tra title và description để xác nhận đúng API.
4. Kiểm tra owner và System.
5. Mở API definition và xác nhận type/viewer.
6. Kiểm tra quan hệ với Component cung cấp và tiêu thụ API.

Nếu không thấy API entity, cần kiểm tra nguồn descriptor đã được đăng ký và Catalog đã ingest file chưa.

### 8.2. Kiểm tra bằng Catalog API

Catalog API có endpoint truy vấn entity theo filter. Ví dụ ở local:

```bash
curl -G \
  -H "Authorization: Bearer <BACKSTAGE_TOKEN>" \
  --data-urlencode "filter=kind=API,metadata.name=orders-api" \
  http://localhost:7007/api/catalog/entities/by-query
```

Endpoint trả về entity đã qua quá trình processing và stitching, không chỉ là YAML nguyên bản. Trong response, kiểm tra:

- kind là API.
- metadata.name và metadata.namespace đúng.
- spec.type, spec.lifecycle, spec.owner, spec.system và spec.definition đúng.
- relations có các quan hệ được Catalog suy ra.

Với API Catalog REST endpoint, đường dẫn thực tế phụ thuộc backend.baseUrl và cách triển khai backend. Bearer token cần là Backstage token hợp lệ nếu endpoint yêu cầu authentication.

### 8.3. Kiểm tra relations

Ví dụ một phần response relation:

```json
{
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/team-orders"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/commerce-platform"
    },
    {
      "type": "apiProvidedBy",
      "targetRef": "component:default/orders-service"
    },
    {
      "type": "apiConsumedBy",
      "targetRef": "component:default/checkout-service"
    }
  ]
}
```

Đây là ví dụ minh họa cấu trúc relation. Kết quả thực tế phụ thuộc các entity đã ingest, entity reference và các processor đang bật. Catalog response hiện hành dùng targetRef làm entity reference đích.

## 9. Nguyên tắc quản trị metadata và API contract

### 9.1. Chọn owner có khả năng duy trì API

Owner nên là nhóm chịu trách nhiệm review contract, xử lý breaking changes, hỗ trợ consumer và duy trì chất lượng API. Không chọn một nhóm chỉ vì nhóm đó đang quản lý repository nếu trách nhiệm API thuộc nhóm khác.

spec.owner là thông tin ownership cho Catalog. Quyền gọi API vẫn phải được xác thực và phân quyền tại gateway/service.

### 9.2. Duy trì taxonomy type và lifecycle

Tạo quy ước chung cho:

- spec.type: openapi, asyncapi, graphql, grpc và các type riêng nếu cần.
- spec.lifecycle: experimental, production, deprecated.
- metadata.tags: domain nghiệp vụ, giao thức, mức độ exposure hoặc nhóm công nghệ.
- metadata.labels: thuộc tính key/value dùng cho filter hoặc quy ước nội bộ.

Tránh để mỗi team tự tạo nhiều biến thể của cùng một type hoặc lifecycle. Taxonomy ổn định giúp tìm kiếm, báo cáo và plugin hoạt động nhất quán.

### 9.3. Giữ contract đồng bộ với runtime

API definition phải được cập nhật cùng thay đổi của service. Nên:

- Review contract cùng pull request thay đổi endpoint.
- Chạy OpenAPI/AsyncAPI lint hoặc schema validation trong CI.
- Kiểm tra backward compatibility trước khi merge.
- Xác định breaking change và chính sách versioning.
- Cập nhật lifecycle khi API chuyển sang deprecated.
- Thông báo consumer và cung cấp migration guide.

Catalog ingest thành công chỉ xác nhận descriptor được xử lý. Nó không thay thế contract lint, compatibility test hoặc kiểm tra runtime.

### 9.4. Không công bố dữ liệu nhạy cảm

API entity và definition có thể được nhiều người dùng portal đọc. Không lưu trong đó:

- API key, access token, password hoặc private key.
- Header Authorization thực tế.
- Dữ liệu cá nhân hoặc ví dụ production nhạy cảm.
- URL nội bộ không dành cho đối tượng người dùng đang truy cập Catalog.

Chỉ công bố server URL, schema, examples và annotations phù hợp với chính sách hiển thị của tổ chức. Cơ chế bảo vệ API thật vẫn nằm ở gateway và service.

## 10. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| API entity không xuất hiện trong Catalog | File descriptor chưa được đăng ký hoặc Catalog ingest thất bại. | Kiểm tra Location/provider, processing status và backend log. |
| Catalog từ chối entity | Thiếu apiVersion, kind, metadata.name hoặc trường spec bắt buộc. | Bổ sung đúng envelope và các trường type, lifecycle, owner, definition. |
| API entity có type nhưng không có viewer phù hợp | spec.type không phải type được plugin/UI hỗ trợ. | Chuẩn hóa type hoặc phát triển viewer cho định dạng riêng. |
| Definition không hiển thị | Definition rỗng, sai định dạng hoặc không khớp spec.type. | Kiểm tra file hợp đồng, YAML/JSON và schema tương ứng. |
| OpenAPI viewer gọi nhầm URL Backstage | Definition thiếu servers hoặc server URL không chính xác. | Khai báo base URL đúng trong OpenAPI servers. |
| $text không đọc được file | Đường dẫn tương đối sai hoặc file không nằm cùng source location dự kiến. | Tính đường dẫn từ thư mục descriptor chứa placeholder và kiểm tra file trong repository. |
| $text từ host ngoài bị từ chối | Host chưa có trong backend.reading.allow hoặc integration. | Thêm allow entry giới hạn đúng host/path và kiểm tra quyền đọc. |
| Owner không tạo relation | Group/User chưa tồn tại hoặc entity reference sai namespace. | Kiểm tra owner entity và dùng full entity reference. |
| System không hiển thị | System entity chưa được ingest hoặc reference không khớp. | Đăng ký System và kiểm tra spec.system. |
| API không có Component cung cấp | Component thiếu spec.providesApis hoặc reference sai. | Thêm API entity reference đúng vào Component descriptor. |
| API không có consumer | Component tiêu thụ chưa khai báo spec.consumesApis. | Cập nhật descriptor của consumer và bảo đảm entity được ingest. |
| Quan hệ hiển thị sai namespace | Dùng short reference trong khi entity nằm ở namespace khác. | Dùng dạng api:<namespace>/<name>. |
| API bị trùng trong Catalog | Hai API entity cùng name trong một namespace. | Chọn tên/namespace ổn định và xử lý nguồn ingest trùng. |
| Thay đổi OpenAPI nhưng Catalog vẫn hiển thị cũ | Location chưa refresh hoặc nguồn ingest chưa cập nhật. | Kiểm tra source URL, refresh processing và CI publish contract. |
| API được đánh dấu production nhưng chưa sẵn sàng | Lifecycle chỉ là metadata do owner khai báo. | Xác minh bằng monitoring, tests và quy trình release; cập nhật lifecycle nếu cần. |

## 11. Bài thực hành: mô hình hóa Orders API

### Đề bài

DEVOPS_BACKSTAGE cần đưa Orders API vào Software Catalog. API được triển khai bởi orders-service, thuộc System commerce-platform, do team-orders duy trì và được checkout-service tiêu thụ.

Hãy tạo API entity, metadata, OpenAPI definition và các liên kết giữa Component với API.

### Bước 1. Tạo API descriptor

- Dùng apiVersion: backstage.io/v1alpha1 và kind: API.
- Đặt metadata.name: orders-api.
- Viết title, description và tags rõ ràng.
- Chọn spec.type: openapi.
- Đặt lifecycle, owner và system.
- Đưa definition vào openapi.yaml và tham chiếu bằng $text.

### Bước 2. Tạo OpenAPI definition

- Khai báo OpenAPI version.
- Khai báo info.title và info.version.
- Đặt base URL trong servers.
- Định nghĩa ít nhất một path, operation và response.
- Dùng schema component để tái sử dụng cấu trúc dữ liệu.

### Bước 3. Liên kết Component cung cấp

Trong descriptor của orders-service, khai báo:

```yaml
spec:
  providesApis:
    - api:default/orders-api
```

### Bước 4. Liên kết Component tiêu thụ

Trong descriptor của checkout-service, khai báo:

```yaml
spec:
  consumesApis:
    - api:default/orders-api
```

### Bước 5. Đăng ký và kiểm tra Catalog

- Đăng ký cả API descriptor và Component descriptor.
- Tìm API entity trong Catalog.
- Kiểm tra definition và base URL.
- Kiểm tra owner, System và các relations.
- Xác nhận orders-service cung cấp và checkout-service tiêu thụ API.

### Tiêu chí hoàn thành

- [ ] API entity có đúng apiVersion và kind.
- [ ] Metadata có name, description và tags phù hợp.
- [ ] spec.type, lifecycle, owner và definition được khai báo.
- [ ] Definition đúng định dạng OpenAPI và có base URL.
- [ ] $text tham chiếu đúng file trong repository.
- [ ] Component provider khai báo providesApis.
- [ ] Component consumer khai báo consumesApis.
- [ ] Catalog tạo được owner, system, provider và consumer relations.
- [ ] Không có credential hoặc dữ liệu nhạy cảm trong definition.

### Câu hỏi tự kiểm tra

**1. API entity đại diện cho điều gì?**

Nó mô tả hợp đồng giao tiếp của API, gồm định dạng definition, owner, lifecycle và các metadata liên quan.

**2. API entity khác Component như thế nào?**

Component mô tả phần mềm triển khai hoặc vận hành; API mô tả giao diện mà Component công bố hoặc sử dụng.

**3. Những trường spec nào bắt buộc với API kind chuẩn?**

type, lifecycle, owner và definition; ngoài ra envelope cần apiVersion, kind và metadata.

**4. Vì sao cần khai báo servers trong OpenAPI?**

Để viewer biết base URL thực tế của API. Nếu thiếu, một số công cụ có thể fallback về URL của Backstage instance.

**5. Khi nào dùng $text thay vì nhúng definition?**

Khi hợp đồng lớn hoặc được quản lý thành file riêng trong repository. $text đọc file và nhúng nội dung dưới dạng string vào spec.definition.

**6. providesApis và consumesApis tạo quan hệ nào?**

Component cung cấp tạo providesApi và API có apiProvidedBy; Component tiêu thụ tạo consumesApi và API có apiConsumedBy.

**7. spec.owner có cấp quyền gọi API không?**

Không. Owner chỉ mô tả trách nhiệm trong Catalog. Runtime authentication và authorization vẫn phải được cấu hình ở gateway/service.

## Tài liệu tham khảo

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc API entity, metadata, spec.type, lifecycle, owner, system, definition và substitutions.
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/): các quan hệ providesApi, apiProvidedBy, consumesApi, apiConsumedBy, ownedBy và partOf.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): REST API để truy vấn entity đã được Catalog xử lý.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): đăng ký và cấu hình nguồn ingest của Catalog.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): cấu trúc OpenAPI, info, servers, paths và schema.
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest): cấu trúc hợp đồng cho message-driven API.

## Kết luận

API entity giúp DEVOPS_BACKSTAGE mô hình hóa hợp đồng giao tiếp như một tài sản có owner, lifecycle, định dạng và quan hệ rõ ràng trong Software Catalog. spec.type xác định định dạng, spec.definition chứa hợp đồng, còn metadata mô tả và phân loại API. providesApis và consumesApis kết nối API với các Component cung cấp và sử dụng nó. Khi descriptor được ingest và definition được duy trì cùng source code, lập trình viên có thể khám phá API, xác định nhóm chịu trách nhiệm và hiểu các phụ thuộc giữa service ngay trong portal.
