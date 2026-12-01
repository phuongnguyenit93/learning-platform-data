# Đăng ký định nghĩa OpenAPI, AsyncAPI hoặc GraphQL theo renderer hỗ trợ

## Mục tiêu học tập

Sau bài học thuộc chương **API Catalog** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích vai trò của entity kind API trong Software Catalog và cách API liên kết với Component.
2. Tạo API entity với các trường bắt buộc type, lifecycle, owner và definition.
3. Chọn đúng spec.type cho OpenAPI, AsyncAPI hoặc GraphQL theo khả năng renderer của API Docs plugin.
4. Đưa định nghĩa API trực tiếp vào descriptor hoặc tham chiếu file bên ngoài bằng placeholder phù hợp.
5. Cài đặt và cấu hình API Docs frontend để hiển thị API definition và quan hệ cung cấp/tiêu thụ API.
6. Liên kết Component với API qua providesApis và consumesApis.
7. Kiểm tra API contract, URL server, $ref, Catalog location và renderer output.
8. Thiết kế quy trình quản lý phiên bản, owner, lifecycle và thay đổi tương thích cho API.

## 1. API Catalog giải quyết vấn đề gì?

Trong DEVOPS_BACKSTAGE, Software Catalog không chỉ quản lý dịch vụ và thư viện. Nó còn mô tả các giao diện mà Component cung cấp hoặc sử dụng. API Catalog đưa định nghĩa hợp đồng API vào cùng mô hình quản lý phần mềm, giúp developer khám phá API, xem schema và xác định quan hệ giữa các dịch vụ.

Ví dụ, hệ thống Payments có thể gồm:

- Component payments-api cung cấp REST API cho ứng dụng thanh toán.
- Component payment-events phát sự kiện PaymentCreated lên message broker.
- Component checkout-service tiêu thụ API thanh toán và sự kiện khách hàng.
- Nhóm Payments sở hữu API và chịu trách nhiệm về thay đổi contract.

Nếu chỉ lưu đường dẫn tài liệu API trong README, Catalog khó biểu diễn quan hệ cung cấp/tiêu thụ và API Docs không có định nghĩa máy đọc được để render. Khi đăng ký entity kind API, Backstage có thể hiển thị API trong danh sách, trang API và các tab liên quan của Component.

API entity mô tả contract và quyền sở hữu ở mức Catalog. Nó không tự tạo endpoint, không kiểm tra request runtime và không thay thế API Gateway, IAM hay authorization của dịch vụ.

## 2. Entity kind API trong Software Catalog

API entity sử dụng envelope chung của Catalog:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-rest
  namespace: default
  title: Payments REST API
  description: API quản lý giao dịch thanh toán
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments REST API
      version: 1.4.0
    servers:
      - url: https://api.example.com/payments/v1
    paths: {}
~~~

Các trường chính:

| Trường | Bắt buộc | Ý nghĩa |
| --- | --- | --- |
| apiVersion | Có | Phiên bản descriptor của Catalog |
| kind | Có | Phải là API |
| metadata.name | Có | Định danh API trong namespace |
| metadata.namespace | Không | Namespace; mặc định thường là default |
| metadata.title | Không | Tên hiển thị |
| metadata.description | Không | Mô tả API |
| spec.type | Có | Định dạng định nghĩa API |
| spec.lifecycle | Có | Trạng thái vòng đời API |
| spec.owner | Có | User hoặc Group chịu trách nhiệm |
| spec.system | Không | System mà API thuộc về |
| spec.definition | Có | Nội dung contract theo định dạng spec.type |

Catalog descriptor format yêu cầu spec.type, spec.lifecycle, spec.owner và spec.definition. spec.system là tùy chọn. Các giá trị owner/system phải trỏ tới entity reference hợp lệ nếu muốn Catalog tạo quan hệ tương ứng.

### 2.1. spec.type là khóa chọn cách diễn giải definition

Catalog chấp nhận giá trị type do tổ chức định nghĩa, nhưng API Docs plugin chỉ có renderer dựng sẵn cho một số định dạng. Tài liệu API Docs hiện hành hỗ trợ:

| spec.type | Định dạng contract | Renderer API Docs |
| --- | --- | --- |
| openapi | OpenAPI 2 (Swagger) và OpenAPI 3 | OpenAPI viewer |
| asyncapi | AsyncAPI 2 và AsyncAPI 3 | AsyncAPI viewer |
| graphql | GraphQL schema | GraphQL viewer |
| grpc hoặc type khác | Có thể được Catalog lưu nếu descriptor hợp lệ | Hiển thị dạng plain text nếu chưa có renderer mở rộng |

Schema Catalog có thể biết các type như grpc hoặc trpc, nhưng điều đó không có nghĩa API Docs frontend đã có rich renderer cho chúng. Khả năng lưu entity và khả năng render định nghĩa là hai lớp khác nhau.

Bài này tập trung vào ba renderer dựng sẵn: OpenAPI, AsyncAPI và GraphQL. Nếu tổ chức dùng định dạng khác, có thể mở rộng API Docs bằng renderer/plugin riêng hoặc chấp nhận hiển thị văn bản thuần.

### 2.2. spec.lifecycle mô tả mức độ trưởng thành

Các giá trị thường dùng:

- experimental: API đang thử nghiệm, contract có thể thay đổi.
- production: API đã được duy trì và có cam kết vận hành.
- deprecated: API đang trong giai đoạn loại bỏ.

Catalog cho phép tổ chức xây dựng taxonomy lifecycle phù hợp. Hãy thống nhất cách dùng các giá trị này giữa API và Component để developer hiểu mức độ ổn định.

### 2.3. spec.owner là đầu mối chịu trách nhiệm

Ví dụ:

~~~yaml
spec:
  owner: group:default/payments
~~~

Owner giúp người dùng biết nhóm nào chịu trách nhiệm khi API lỗi hoặc cần thay đổi. Đây là metadata sở hữu trong Catalog; nó không tự cấp quyền truy cập endpoint hoặc thay thế quyền trong API Gateway.

## 3. API Docs plugin và renderer

API entity có thể được lưu trong Catalog ngay cả khi frontend chưa cài API Docs. Để người dùng xem contract dưới dạng giao diện phù hợp, ứng dụng cần tích hợp package @backstage/plugin-api-docs.

### 3.1. Cài plugin frontend

Trong ứng dụng Backstage chưa có plugin:

~~~bash
yarn --cwd packages/app add @backstage/plugin-api-docs
~~~

Ứng dụng được tạo từ @backstage/create-app thường đã có API Docs plugin, vì vậy hãy kiểm tra dependencies và cấu hình hiện tại trước khi cài lại.

API Docs cung cấp:

- Trang danh sách API độc lập.
- API tab trên Catalog entity.
- Renderer theo spec.type.
- Entity cards hiển thị Component cung cấp hoặc tiêu thụ API.

### 3.2. Đăng ký các extension hiển thị

Với ứng dụng dùng cấu hình frontend extensions, có thể bật nội dung và card API Docs:

~~~yaml
app:
  extensions:
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
~~~

entity-content:api-docs/definition hiển thị định nghĩa API trên trang entity API. entity-content:api-docs/apis cung cấp nội dung API liên quan trong entity page theo extension của plugin. Hai entity cards giúp xem API được cung cấp hoặc tiêu thụ.

Cách đăng ký extension có thể khác giữa frontend system và app legacy. Hãy đối chiếu với cấu trúc app và phiên bản @backstage/plugin-api-docs đang dùng. Không sao chép cấu hình extension mới vào app cũ mà chưa kiểm tra API tương ứng.

### 3.3. Renderer chọn theo spec.type

Renderer không suy luận định dạng từ tên file hoặc phần mở rộng. Ví dụ:

- Definition là YAML OpenAPI nhưng spec.type: asyncapi: renderer sẽ xử lý sai định dạng.
- Definition là GraphQL SDL nhưng spec.type: openapi: OpenAPI viewer không thể parse schema.
- Definition là gRPC nhưng không có renderer gRPC: API Docs hiển thị văn bản thuần.

Vì vậy, spec.type phải mô tả chính xác nội dung trong spec.definition.

## 4. Đăng ký API entity vào Catalog

Có thể đặt API descriptor trong repository cùng Component hoặc trong repository contract riêng. Điều quan trọng là Catalog có thể đọc file descriptor và định nghĩa được tham chiếu.

### 4.1. API descriptor riêng

Cấu trúc ví dụ:

~~~text
payments-api/
  catalog-info.yaml
  apis/
    payments-rest-api.yaml
    openapi/
      payments-v1.yaml
~~~

File apis/payments-rest-api.yaml chứa API entity; file openapi/payments-v1.yaml chứa contract. Catalog location cần trỏ tới API descriptor và rule phải cho phép kind API.

Ví dụ đăng ký location trong môi trường phát triển:

~~~yaml
catalog:
  locations:
    - type: file
      target: ../../payments-api/apis/payments-rest-api.yaml
      rules:
        - allow:
            - API
~~~

Trong production, có thể dùng URL location hoặc Catalog provider phù hợp với SCM. Host phải được cấu hình trong integration và được phép đọc bởi backend.

### 4.2. Đăng ký nhiều descriptor

Nếu một repository chứa nhiều API, có thể đăng ký từng descriptor hoặc dùng cơ chế provider/discovery phù hợp. Mỗi entity cần entity reference duy nhất trong Catalog.

Không đăng ký cùng một API descriptor từ nhiều location không cần thiết. Duplicate ingestion có thể gây xung đột ownership hoặc khó điều tra khi một location bị xóa.

### 4.3. Entity API không nhất thiết nằm trong Component descriptor

Component và API là hai entity riêng. Component có thể khai báo quan hệ với API bằng providesApis hoặc consumesApis, trong khi API entity lưu contract ở spec.definition.

Cách tách này giúp một API có thể được liên kết với nhiều thành phần tiêu thụ mà không cần sao chép contract vào mỗi Component.

## 5. Đăng ký OpenAPI

OpenAPI mô tả HTTP API bằng YAML hoặc JSON. API Docs plugin hỗ trợ OpenAPI 2 và OpenAPI 3.

### 5.1. OpenAPI 3 inline trong API entity

Ví dụ API Payments:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-rest
  namespace: default
  title: Payments REST API
  description: Đọc và tạo giao dịch thanh toán
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments REST API
      version: 1.4.0
      description: Contract cho các thao tác thanh toán
    servers:
      - url: https://api.example.com/payments/v1
    paths:
      /payments:
        get:
          operationId: listPayments
          summary: Liệt kê giao dịch
          responses:
            '200':
              description: Danh sách giao dịch
              content:
                application/json:
                  schema:
                    type: array
                    items:
                      type: object
                      required:
                        - id
                      properties:
                        id:
                          type: string
                        status:
                          type: string
        post:
          operationId: createPayment
          summary: Tạo giao dịch
          requestBody:
            required: true
            content:
              application/json:
                schema:
                  type: object
                  required:
                    - amount
                    - currency
                  properties:
                    amount:
                      type: number
                    currency:
                      type: string
          responses:
            '201':
              description: Giao dịch đã được tạo
~~~

definition là chuỗi nhiều dòng chứa YAML OpenAPI. Dùng block scalar | để giữ cấu trúc YAML bên trong.

### 5.2. Khai báo API server

Với OpenAPI 3, URL cơ sở của API nên được khai báo trong servers:

~~~yaml
servers:
  - url: https://api.example.com/payments/v1
    description: Production
  - url: https://staging-api.example.com/payments/v1
    description: Staging
~~~

Với OpenAPI 2.0 (Swagger), dùng host, basePath và schemes. Nếu thiếu base URL, một số widget OpenAPI có thể fallback sang base URL của Backstage. Khi đó link thử API có thể trỏ nhầm tới Backstage thay vì service đích.

Không đưa API key, bearer token hoặc thông tin xác thực thật vào servers, security example hoặc descriptor công khai. Có thể mô tả security scheme của API bằng tên header/scheme, nhưng secret runtime phải được quản lý ngoài Catalog.

### 5.3. Đưa OpenAPI definition ra file riêng

Đối với contract lớn, nên giữ OpenAPI trong file riêng để dễ lint, review và tái sử dụng:

~~~text
payments-api/
  catalog-info.yaml
  apis/
    payments-api.yaml
  openapi/
    payments-v1.yaml
~~~

API entity có thể tham chiếu nội dung file qua placeholder $text:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $text: ../openapi/payments-v1.yaml
~~~

Placeholder $text đọc nội dung file và nhúng dưới dạng chuỗi. Đường dẫn tương đối được phân giải theo thư mục của descriptor đang chứa placeholder.

Với định nghĩa nằm ở URL tuyệt đối, backend phải có integration hoặc allowlist backend.reading.allow phù hợp. Không mở quyền đọc tới mọi host chỉ để một API descriptor tải được contract.

### 5.4. Xử lý $ref trong OpenAPI

OpenAPI thường tách schema thành nhiều file bằng $ref:

~~~yaml
paths:
  /payments:
    get:
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                $ref: ./components/payment-list.yaml
~~~

Nếu chỉ nhúng file bằng $text, các $ref bên trong contract có thể vẫn còn tham chiếu tới file khác và việc resolve phụ thuộc renderer/nguồn. Backstage có Catalog backend module chuyên xử lý placeholder OpenAPI.

Cài module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-openapi
~~~

Đăng ký trong backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-openapi'));
~~~

Sau đó dùng $openapi trong API descriptor:

~~~yaml
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $openapi: ../openapi/payments-v1.yaml
~~~

Module đăng ký placeholder resolver cho openapi, hỗ trợ resolve và bundle các $ref trong quá trình xử lý definition. Đây là cơ chế xử lý ở Catalog backend; nó không thay thế kiểm tra tính hợp lệ của contract.

## 6. Đăng ký AsyncAPI

AsyncAPI mô tả giao diện bất đồng bộ, ví dụ message broker, event-driven service, queue hoặc stream. API Docs plugin hỗ trợ AsyncAPI 2 và AsyncAPI 3.

### 6.1. AsyncAPI 3 inline

Ví dụ API sự kiện thanh toán:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-events
  namespace: default
  title: Payment Events
  description: Các sự kiện được phát ra trong vòng đời giao dịch
  tags:
    - payments
    - events
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  definition: |
    asyncapi: 3.0.0
    info:
      title: Payment Events
      version: 2.1.0
      description: Contract sự kiện thanh toán
    defaultContentType: application/json
    servers:
      productionKafka:
        host: kafka.example.internal:9092
        protocol: kafka
        description: Kafka production cluster
    channels:
      paymentsCreated:
        address: payments.created
        messages:
          PaymentCreated:
            payload:
              type: object
              required:
                - paymentId
              properties:
                paymentId:
                  type: string
                amount:
                  type: number
                currency:
                  type: string
    operations:
      publishPaymentCreated:
        action: send
        channel:
          $ref: '#/channels/paymentsCreated'
        messages:
          - $ref: '#/channels/paymentsCreated/messages/PaymentCreated'
~~~

Các phần quan trọng:

- info: tên, version và mô tả contract.
- servers: broker/server và protocol.
- channels: địa chỉ channel/topic và message.
- operations: thao tác gửi hoặc nhận message.
- messages: payload và schema dữ liệu.

AsyncAPI 2 và AsyncAPI 3 có cấu trúc khác nhau. Hãy khai báo version trong file và dùng validator tương ứng; không lấy ví dụ cấu trúc 2.x rồi chỉ đổi asyncapi thành 3.0.0.

### 6.2. Đưa AsyncAPI definition ra file riêng

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-events
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $text: ../asyncapi/payment-events.yaml
~~~

Nếu contract dùng nhiều $ref, có thể cài @backstage/plugin-catalog-backend-module-openapi và dùng placeholder $asyncapi:

~~~yaml
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/payments
  definition:
    $asyncapi: ../asyncapi/payment-events.yaml
~~~

Module OpenAPI của Catalog backend cũng đăng ký placeholder resolver cho AsyncAPI và hỗ trợ xử lý reference trong definition. Tên module có chữ OpenAPI nhưng module này cũng cung cấp resolver cho AsyncAPI.

### 6.3. Server và broker phải phản ánh môi trường thật

Khai báo servers giúp renderer và người đọc hiểu API giao tiếp với broker nào. Không ghi credential, SASL password hoặc private key trong server URL.

Nếu cần mô tả nhiều môi trường, dùng server name và description rõ ràng. Contract nên chỉ ra protocol và địa chỉ đủ để người tiêu thụ hiểu cách kết nối, trong khi thông tin bí mật được cấp qua secret store hoặc cấu hình runtime.

## 7. Đăng ký GraphQL

GraphQL definition thường là schema SDL (Schema Definition Language). API Docs plugin hỗ trợ renderer GraphQL để đọc type, query, mutation, subscription và quan hệ giữa các type.

### 7.1. GraphQL SDL inline

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: customer-graphql
  namespace: default
  title: Customer GraphQL API
  description: Schema truy vấn thông tin khách hàng
  tags:
    - customer
    - graphql
spec:
  type: graphql
  lifecycle: production
  owner: group:default/customer-platform
  system: system:default/customer-platform
  definition: |
    scalar DateTime

    type Customer {
      id: ID!
      name: String!
      email: String
      createdAt: DateTime!
    }

    type Query {
      customer(id: ID!): Customer
      customers(limit: Int = 20): [Customer!]!
    }

    type Mutation {
      updateCustomerName(id: ID!, name: String!): Customer!
    }
~~~

SDL mô tả schema và contract kiểu dữ liệu. Nó không tự mô tả đầy đủ endpoint HTTP, auth policy, rate limit hoặc cách triển khai resolver. Những thông tin vận hành đó cần được tài liệu hóa bổ sung hoặc quản lý bằng metadata/plugin phù hợp.

### 7.2. GraphQL definition trong file riêng

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: customer-graphql
spec:
  type: graphql
  lifecycle: production
  owner: group:default/customer-platform
  definition:
    $text: ../graphql/customer-schema.graphql
~~~

Dùng $text để nhúng SDL từ file dưới dạng chuỗi. Đảm bảo file có thể được URL Reader truy cập tương đối từ descriptor.

### 7.3. Kiểm tra schema GraphQL

Khi thay đổi schema, hãy kiểm tra:

- Có khai báo schema rõ ràng nếu không dùng convention mặc định.
- Root Query tồn tại.
- Type, field, argument và scalar được định nghĩa hợp lệ.
- Không có type/field trùng tên hoặc tham chiếu tới type không tồn tại.
- Các thay đổi breaking được review trước khi phát hành.
- Renderer GraphQL trong Backstage hiển thị schema đúng như source.

Không nhầm việc GraphQL renderer hiển thị schema với việc endpoint đã hoạt động. Muốn kiểm thử runtime, cần gửi query tới GraphQL server trong môi trường phù hợp và xác minh auth/response riêng.

## 8. Liên kết Component với API

Component có thể cung cấp hoặc tiêu thụ một hay nhiều API. Quan hệ được khai báo trong spec.providesApis và spec.consumesApis.

### 8.1. Component cung cấp REST API

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payments-platform
  providesApis:
    - payments-rest
    - payment-events
~~~

Hai API references ở ví dụ trên thuộc namespace default, nên có thể viết ngắn. Trong hệ thống nhiều namespace, dùng entity reference đầy đủ:

~~~yaml
providesApis:
  - api:default/payments-rest
  - api:default/payment-events
~~~

### 8.2. Component tiêu thụ API

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout
  consumesApis:
    - api:default/payments-rest
    - api:default/payment-events
~~~

Catalog tạo relation tương ứng:

| Khai báo | Relation trên Component | Relation ngược trên API |
| --- | --- | --- |
| providesApis | providesApi | apiProvidedBy |
| consumesApis | consumesApi | apiConsumedBy |

Nhờ các relation này, người dùng có thể khám phá Component nào cung cấp API và Component nào phụ thuộc vào API. Khi một API thay đổi contract, owner có thể tìm các consumer bị ảnh hưởng để thông báo và phối hợp migration.

### 8.3. Owner của API và owner của Component

Một Component có thể cung cấp API do một nhóm platform sở hữu, hoặc nhiều Component cùng tiêu thụ một API do nhóm khác duy trì. Không mặc định owner của API phải giống owner của Component.

Hãy phân vai rõ:

- API owner chịu trách nhiệm về contract và compatibility.
- Provider Component owner chịu trách nhiệm triển khai API.
- Consumer Component owner chịu trách nhiệm cập nhật khi contract thay đổi.
- System owner điều phối mục tiêu và kiến trúc tổng thể.

## 9. Quản lý nguồn definition và placeholder

Catalog descriptor hỗ trợ các placeholder để tham chiếu nội dung từ file khác hoặc URL.

| Placeholder | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| $text | Đọc nội dung file và nhúng thành chuỗi | GraphQL SDL, OpenAPI/AsyncAPI đơn giản hoặc file text |
| $json | Đọc và parse nội dung JSON | Metadata JSON hoặc dữ liệu có cấu trúc |
| $yaml | Đọc và parse nội dung YAML | Cấu trúc YAML được nhúng vào entity |
| $openapi | Resolve OpenAPI definition và $ref qua module backend | Contract OpenAPI tách nhiều file |
| $asyncapi | Resolve AsyncAPI definition và $ref qua module backend | Contract AsyncAPI tách nhiều file |

$text, $json và $yaml là substitutions trong descriptor format. $openapi và $asyncapi được đăng ký bởi @backstage/plugin-catalog-backend-module-openapi.

### 9.1. Đường dẫn tương đối

Ví dụ repository:

~~~text
payments-api/
  catalog-info.yaml
  apis/
    payments-api.yaml
  specs/
    openapi.yaml
~~~

Trong apis/payments-api.yaml, đường dẫn tới contract là:

~~~yaml
definition:
  $openapi: ../specs/openapi.yaml
~~~

Đường dẫn được phân giải tương đối với thư mục chứa descriptor có placeholder. Nếu chuyển descriptor sang thư mục khác, cần cập nhật path tương ứng.

### 9.2. URL bên ngoài và quyền đọc

Khi dùng URL tuyệt đối:

~~~yaml
definition:
  $text: https://contracts.example.com/payments/openapi.yaml
~~~

Backstage backend cần đọc được host đó. Với host không thuộc integration thông thường, cấu hình backend.reading.allow để giới hạn domain và path cần thiết:

~~~yaml
backend:
  reading:
    allow:
      - host: contracts.example.com
        paths:
          - /payments/
~~~

Không thêm wildcard rộng nếu chỉ cần một host/path cụ thể. Quyền đọc URL của backend ảnh hưởng tới nhiều chức năng như Catalog processing và TechDocs; chỉ cho phép nguồn tin cậy.

### 9.3. Kiểm soát external $ref

OpenAPI/AsyncAPI có thể tham chiếu file từ host ngoài. Kiểm tra:

- URL có được URL Reader cho phép không?
- File có tồn tại và trả đúng content type/nội dung không?
- $ref có vòng lặp hoặc chuỗi phụ thuộc không?
- Có reference tới private URL yêu cầu credential không?
- Có trùng tên schema hoặc version gây nhầm lẫn không?

Dùng module resolver để bundle reference khi phù hợp, đồng thời kiểm tra nội dung sau resolve. Không cho phép contract tự do tải file từ mọi host.

## 10. Kiểm tra contract trước khi đăng ký

Catalog có thể lưu một API entity hợp lệ về cấu trúc, nhưng điều đó không bảo đảm OpenAPI/AsyncAPI/GraphQL contract không có lỗi cú pháp hoặc lỗi thiết kế.

### 10.1. Kiểm tra descriptor

Xác minh:

- apiVersion là backstage.io/v1alpha1.
- kind là API.
- metadata.name hợp lệ và duy nhất trong namespace.
- spec.type khớp nội dung definition.
- spec.lifecycle nằm trong taxonomy tổ chức.
- spec.owner trỏ tới User/Group tồn tại.
- spec.definition có nội dung hoặc placeholder hợp lệ.
- spec.system trỏ tới System nếu được khai báo.

### 10.2. Kiểm tra OpenAPI

Dùng OpenAPI validator/linter tương thích phiên bản để kiểm tra:

- OpenAPI version và cấu trúc document.
- info.title và info.version.
- servers và base path.
- paths, operationId và HTTP method.
- Request/response schema.
- $ref có thể resolve.
- Security scheme được mô tả nhưng không chứa secret.
- Response/error code đủ để consumer hiểu contract.

Có thể dùng Redocly CLI hoặc validator OpenAPI được tổ chức chuẩn hóa. Ví dụ:

~~~bash
npx @redocly/cli lint specs/openapi.yaml
~~~

### 10.3. Kiểm tra AsyncAPI

Dùng AsyncAPI CLI hoặc validator tương thích version để kiểm tra:

- AsyncAPI version.
- info và version contract.
- Server, protocol và address.
- Channel, message và payload schema.
- Operation send/receive đúng chiều.
- $ref được resolve.
- Security scheme và binding theo broker.

Ví dụ với AsyncAPI CLI:

~~~bash
npx @asyncapi/cli validate specs/asyncapi.yaml
~~~

Kiểm tra phiên bản CLI và cú pháp lệnh trong toolchain mà dự án pin. AsyncAPI 2 và 3 có mô hình operation/channel khác nhau, nên không chỉ dựa vào YAML parse thành công.

### 10.4. Kiểm tra GraphQL

Có thể dùng GraphQL parser/validator để:

- Parse SDL.
- Kiểm tra root Query/Mutation/Subscription.
- Resolve type references.
- Kiểm tra duplicate definitions.
- Phát hiện thay đổi breaking so với schema version trước.
- Kiểm tra convention naming và deprecation.

Các kiểm tra trên xác minh schema. Integration test vẫn cần chạy query/mutation tới endpoint thật hoặc sandbox để kiểm tra resolver và authorization.

## 11. Đưa API Catalog vào CI/CD

Một pipeline quản lý API contract có thể chạy theo Pull Request:

~~~mermaid
flowchart TD
    PR["Pull Request thay đổi API contract"] --> DESC["Validate Catalog API descriptor"]
    DESC --> SPEC["Validate OpenAPI / AsyncAPI / GraphQL"]
    SPEC --> REF["Resolve file references và $ref"]
    REF --> COMPAT["Kiểm tra breaking changes"]
    COMPAT --> REVIEW["Review owner và consumer"]
    REVIEW --> MERGE["Merge contract"]
    MERGE --> CAT["Catalog ingest API entity"]
    CAT --> RENDER["API Docs renderer hiển thị contract"]
~~~

Các bước CI nên bao gồm:

1. Parse YAML và validate entity schema.
2. Kiểm tra file definition tồn tại và path tương đối đúng.
3. Chạy validator theo spec.type.
4. Resolve/bundle $ref khi contract dùng nhiều file.
5. So sánh với phiên bản đã phát hành để phát hiện breaking changes.
6. Kiểm tra providesApis/consumesApis và entity references.
7. Yêu cầu API owner review thay đổi.
8. Sau merge, để Catalog provider/location ingest descriptor.
9. Xác nhận API Docs renderer hiển thị đúng contract.

Không nên publish một contract production mới chỉ vì YAML parse được. Thay đổi schema có thể ảnh hưởng consumer; cần có review compatibility và kế hoạch version/deprecation.

### 11.1. Versioning contract

info.version trong OpenAPI/AsyncAPI hoặc quy ước version của schema là version contract. metadata.name là định danh entity trong Catalog. Hai giá trị phục vụ mục đích khác nhau:

- Thay info.version không nhất thiết tạo entity API mới.
- Đổi metadata.name tạo entity reference khác và có thể làm hỏng Component references.
- Nếu cần duy trì hai major versions song song, cân nhắc API entity riêng cho mỗi contract/version theo taxonomy của tổ chức.
- Khi ngừng API cũ, cập nhật lifecycle và thông báo consumer trước khi loại bỏ.

### 11.2. Compatibility và consumer impact

Catalog relations giúp tìm Component tiêu thụ API. Trước thay đổi breaking:

- Xác định Component có consumesApis tới API.
- Thông báo owner của các consumer.
- Kiểm tra phiên bản SDK/client.
- Có thời gian chuyển đổi.
- Duy trì API cũ trong giai đoạn migration nếu cần.
- Chỉ chuyển lifecycle sang deprecated theo quy trình đã thống nhất.

API Catalog giúp hiển thị quan hệ; nó không tự phân tích mọi thay đổi contract hoặc tự nâng cấp consumer. Compatibility checker phải được thêm vào CI nếu tổ chức cần tự động phát hiện breaking change.

## 12. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| API entity không xuất hiện trong Catalog | Descriptor chưa đăng ký hoặc location không cho phép kind API | Kiểm tra location, allow rules và processing status |
| Entity bị từ chối | Thiếu spec.type, lifecycle, owner hoặc definition | Validate theo API entity schema |
| API xuất hiện nhưng renderer sai | spec.type không khớp nội dung definition | Đối chiếu type và format |
| API Docs hiển thị plain text | Type không có renderer dựng sẵn hoặc plugin chưa tích hợp | Kiểm tra supported formats và frontend plugin |
| OpenAPI viewer không mở được | YAML sai, version không hỗ trợ hoặc $ref lỗi | Chạy OpenAPI linter và kiểm tra resolved definition |
| AsyncAPI viewer lỗi | AsyncAPI 2/3 syntax bị trộn hoặc schema sai | Dùng validator theo đúng version |
| GraphQL viewer không hiển thị schema | SDL lỗi hoặc definition không phải GraphQL SDL | Parse/validate SDL |
| Server URL trỏ về Backstage | OpenAPI thiếu servers hoặc OpenAPI 2 thiếu host/basePath/schemes | Khai báo API base URL trong definition |
| $text không đọc được file | Path tương đối sai hoặc URL Reader không có quyền | Kiểm tra path từ descriptor và backend reading allow |
| $openapi không hoạt động | Chưa cài/đăng ký Catalog OpenAPI module | Kiểm tra package và backend registration |
| $ref chưa được bundle | Dùng $text thay vì resolver phù hợp hoặc ref không truy cập được | Dùng $openapi/$asyncapi và kiểm tra URL Reader |
| Component không hiện API tab/relations | providesApis/consumesApis sai entity reference | Kiểm tra namespace, kind, name và entity tồn tại |
| API owner không được resolve | Group/User reference không tồn tại | Kiểm tra User/Group Catalog entities |
| Contract mới không cập nhật trên UI | Catalog chưa refresh hoặc location/provider chưa xử lý phiên bản mới | Kiểm tra processing status và refresh location |
| Definition lộ thông tin nhạy cảm | Token, internal URL hoặc secret được commit vào contract | Loại bỏ secret, rotate credential nếu đã lộ và review access |

### 12.1. API entity không xuất hiện

Kiểm tra Catalog location trỏ đúng file descriptor. Nếu dùng static location, đảm bảo rule allow có API. Nếu dùng provider, kiểm tra provider đã discovery file và không loại entity bởi filter.

Sau đó mở Catalog entity processing status để xem parser/processor error. Đừng chỉ sửa renderer frontend nếu entity chưa được Catalog ingest.

### 12.2. API Docs hiển thị plain text

Kiểm tra:

1. API Docs frontend plugin đã được cài và đăng ký chưa.
2. Extension hiển thị definition đã được bật chưa.
3. spec.type có đúng là openapi, asyncapi hoặc graphql không.
4. Nội dung spec.definition có đúng định dạng không.
5. Version contract có nằm trong phạm vi renderer hỗ trợ không.

Các type khác có thể được Catalog lưu nhưng API Docs hiển thị plain text. Cần custom renderer nếu muốn giao diện chuyên biệt.

### 12.3. OpenAPI $ref lỗi

Kiểm tra module @backstage/plugin-catalog-backend-module-openapi đã được cài và đăng ký. Xác minh path tương đối tính từ API descriptor, file được đọc và mọi external host nằm trong reading allowlist. Nếu $ref trỏ tới file không tồn tại, resolver không thể bundle contract hoàn chỉnh.

## 13. Bảo mật và quản trị API definition

API contract thường không chứa dữ liệu bí mật, nhưng vẫn có thể tiết lộ thông tin kiến trúc như hostname nội bộ, endpoint quản trị, tên topic hoặc mô hình dữ liệu nhạy cảm.

Áp dụng các nguyên tắc:

- Không commit token, password, private key hoặc credential vào definition.
- Xác định API contract nào được phép hiển thị cho toàn bộ developer và contract nào cần giới hạn quyền đọc.
- Tránh đưa dữ liệu thật hoặc PII vào ví dụ request/response.
- Kiểm tra server URL và internal host trước khi công khai entity.
- Giới hạn backend.reading.allow theo host/path cần thiết.
- Review external $ref như một nguồn dữ liệu đầu vào.
- Dùng API owner để quản lý thay đổi contract.
- Cập nhật lifecycle khi API được deprecate.
- Không dùng spec.owner làm authorization runtime.

API Docs renderer hiển thị định nghĩa contract cho người dùng có quyền xem entity. Nó không tự cấp token hoặc quyền gọi API. Runtime access phải được bảo vệ tại service, gateway và identity provider.

## 14. Thiết kế API Catalog cho DEVOPS_BACKSTAGE

Một mô hình có thể dùng cho hệ thống Payments:

| Entity | Kind | Quan hệ |
| --- | --- | --- |
| payments-api | Component | Cung cấp Payments REST API và Payment Events |
| payments-rest | API / OpenAPI | Contract HTTP cho thao tác thanh toán |
| payment-events | API / AsyncAPI | Contract message broker |
| checkout-service | Component | Tiêu thụ REST API và Payment Events |
| payments-platform | System | Nhóm các Component và API thuộc nền tảng thanh toán |

Cấu trúc source:

~~~text
payments-platform/
  catalog/
    payments-api-component.yaml
    checkout-component.yaml
    payments-rest-api.yaml
    payment-events-api.yaml
  contracts/
    openapi/
      payments-v1.yaml
    asyncapi/
      payment-events-v2.yaml
~~~

Component và API descriptors được đăng ký vào Catalog. Contract files được tham chiếu từ API descriptor qua $openapi hoặc $asyncapi. API Docs renderer hiển thị contract; Catalog relations cho thấy provider/consumer.

### 14.1. Quy ước đặt tên

- API entity name dùng chữ thường và dấu gạch ngang.
- Dùng namespace rõ ràng khi có nhiều domain/team.
- Title dễ hiểu với consumer, ví dụ Payments REST API.
- Description mô tả phạm vi contract, không chỉ lặp lại tên.
- Tags hỗ trợ tìm kiếm theo domain/protocol.
- spec.type dùng giá trị chuẩn mà renderer nhận diện.
- spec.owner trỏ tới Group chịu trách nhiệm.
- spec.system liên kết API với System phù hợp.

### 14.2. Tách contract khỏi implementation

API definition nên được quản lý như contract có vòng đời riêng. Component có thể thay đổi implementation từ Java sang Go nhưng API contract vẫn giữ ổn định. Ngược lại, một API có thể thay đổi version trong khi Component tiếp tục tồn tại.

Cách tách này giúp:

- Consumer biết contract nào họ đang dùng.
- Owner review breaking changes.
- Nhiều Component có thể cung cấp/tiêu thụ API theo mô hình rõ ràng.
- API contract được kiểm tra độc lập với code implementation.
- Catalog giữ quan hệ giữa API, Component, Group và System.

## 15. Checklist trước khi đăng ký API

- [ ] API descriptor dùng apiVersion: backstage.io/v1alpha1 và kind: API.
- [ ] metadata.name duy nhất trong namespace.
- [ ] spec.type khớp OpenAPI, AsyncAPI hoặc GraphQL definition.
- [ ] spec.lifecycle theo taxonomy tổ chức.
- [ ] spec.owner tham chiếu User/Group tồn tại.
- [ ] spec.system đúng nếu API thuộc System.
- [ ] spec.definition chứa nội dung hoặc placeholder hợp lệ.
- [ ] OpenAPI có servers hoặc cấu hình base URL tương ứng.
- [ ] AsyncAPI có server/protocol/channel/operation phù hợp.
- [ ] GraphQL SDL parse và validate thành công.
- [ ] $ref được resolve và nguồn nằm trong allowlist.
- [ ] API Docs plugin và renderer extension đã được bật.
- [ ] Component providesApis/consumesApis tham chiếu đúng API entity.
- [ ] Catalog location/provider cho phép kind API.
- [ ] CI validate contract và phát hiện breaking changes.
- [ ] Không có secret hoặc dữ liệu nhạy cảm trong definition.
- [ ] API owner đã review thay đổi.
- [ ] API Docs Reader hiển thị đúng contract sau Catalog ingest.

## 16. Bài tập thực hành

Team Payments có hai Component:

- payments-api cung cấp REST API tạo và truy vấn giao dịch.
- checkout-service tiêu thụ REST API đó và lắng nghe sự kiện thanh toán.

Team muốn đăng ký ba API entity:

1. payments-rest: OpenAPI 3 cho REST endpoint.
2. payment-events: AsyncAPI 3 cho Kafka topic.
3. customer-graphql: GraphQL schema cho truy vấn hồ sơ khách hàng.

Hãy thực hiện:

1. Tạo API descriptors với metadata.name, spec.type, lifecycle, owner, system và definition.
2. Đặt contract trong file riêng và tham chiếu bằng $openapi, $asyncapi hoặc $text.
3. Cài Catalog OpenAPI backend module nếu cần resolve $ref.
4. Cài và bật API Docs frontend plugin.
5. Cấu hình renderer extension cho API entity.
6. Cập nhật payments-api.spec.providesApis.
7. Cập nhật checkout-service.spec.consumesApis.
8. Đăng ký API descriptor locations với rule cho phép kind API.
9. Chạy validator tương ứng cho OpenAPI, AsyncAPI và GraphQL.
10. Kiểm tra Catalog relations và renderer output.
11. Thử một API type không có renderer để quan sát plain-text fallback.
12. Thay đổi một schema field có tính breaking và thiết kế quy trình review consumer.

**Gợi ý đối chiếu:**

- OpenAPI 2/3, AsyncAPI 2/3 và GraphQL có renderer dựng sẵn trong API Docs plugin.
- Catalog có thể lưu type khác, nhưng renderer không mặc định hỗ trợ mọi type.
- spec.definition là contract; $text nhúng file thành chuỗi.
- $openapi và $asyncapi được Catalog OpenAPI backend module đăng ký để xử lý reference.
- Component dùng providesApis và consumesApis để tạo relation với API entity.
- Owner là đầu mối chịu trách nhiệm, không phải quyền truy cập runtime.
- Kiểm tra API base URL trong OpenAPI/AsyncAPI definition và không đưa secret vào descriptor.

## 17. Ghi nhớ

- API Catalog lưu contract dưới entity kind API, tách khỏi Component triển khai.
- API entity yêu cầu spec.type, spec.lifecycle, spec.owner và spec.definition.
- API Docs renderer dựng sẵn hỗ trợ OpenAPI 2/3, AsyncAPI 2/3 và GraphQL; type khác có thể hiển thị plain text.
- spec.type phải khớp chính xác định dạng trong spec.definition.
- Dùng $text để nhúng file text; dùng $openapi/$asyncapi khi cần resolver xử lý $ref.
- API Docs frontend plugin cung cấp trang danh sách, API definition và entity cards.
- Component liên kết API qua providesApis và consumesApis.
- spec.owner là đầu mối chịu trách nhiệm, không phải cơ chế authorization runtime.
- Khai báo API base URL trong contract; không để widget fallback tới URL Backstage ngoài ý muốn.
- CI cần validate descriptor, schema, references và breaking changes trước khi merge.
- Không đưa credential hoặc dữ liệu nhạy cảm vào API definition.

## Tài liệu tham khảo

1. [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/) — API entity kind, các trường bắt buộc, spec.definition và API base URL.
2. [Backstage — API Documentation Plugin](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html) — renderer OpenAPI 2/3, AsyncAPI 2/3 và GraphQL; plain-text fallback cho format khác.
3. [Backstage — API Docs Plugin Source README](https://github.com/backstage/backstage/blob/master/plugins/api-docs/README.md) — cài plugin, entity content và entity cards.
4. [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — cài Catalog OpenAPI backend module và dùng $openapi/$asyncapi.
5. [Backstage — Catalog API](https://backstage.io/docs/features/software-catalog/api/catalog/) — API surface và cách truy cập Catalog.
6. [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/) — entity model, locations, processors và relations.
7. [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — định dạng contract HTTP API.
8. [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest) — định dạng contract cho event-driven APIs.
9. [GraphQL Specification](https://spec.graphql.org/) — schema definition language và type system.
