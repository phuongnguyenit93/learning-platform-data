# Quản lý định nghĩa nhúng hoặc được đọc từ nguồn tham chiếu

## 1. API definition trong Software Catalog

Trong module **DEVOPS_BACKSTAGE**, API Catalog giúp lập trình viên khám phá các hợp đồng giao tiếp mà service cung cấp hoặc sử dụng. Backstage mô hình hóa API thành một entity riêng có kind là API. Entity này chứa metadata để nhận diện và quản lý API, cùng trường spec.definition chứa nội dung hợp đồng ở định dạng máy có thể đọc.

Một API definition có thể được lưu trực tiếp trong catalog-info.yaml, hoặc được đọc từ file/URL tham chiếu. Cả hai cách đều tạo ra một API entity trong Catalog; điểm khác nhau nằm ở nơi đội sở hữu duy trì nội dung và cách Catalog nạp nội dung đó.

Ví dụ, một service thanh toán có thể cung cấp OpenAPI contract. Đội Platform có thể:

- Nhúng toàn bộ OpenAPI document vào trường spec.definition.
- Để catalog-info.yaml tham chiếu tới spec/openapi.yaml trong cùng repository.
- Dùng placeholder $openapi để Catalog nạp document và giải quyết các $ref lồng nhau.
- Đọc một contract từ URL bên ngoài nếu backend được phép truy cập nguồn đó.

Bài học này giải thích cấu trúc API entity, cách quản lý định nghĩa inline và external reference, các placeholder $text, $json, $yaml, $openapi, $asyncapi, cách cấu hình quyền đọc nguồn tham chiếu, kiểm tra contract và xử lý lỗi khi API definition không được nạp hoặc render đúng.

## 2. API entity và vai trò của spec.definition

API là một trong những entity cốt lõi của Backstage System Model. API mô tả ranh giới giao tiếp giữa các Component. Một Component có thể cung cấp API cho Component khác tiêu thụ.

Các trường chính của API entity:

| Trường | Bắt buộc | Ý nghĩa |
| --- | --- | --- |
| apiVersion | Có | Phiên bản định dạng entity, thường là backstage.io/v1alpha1 |
| kind | Có | Phải là API |
| metadata.name | Có | Tên định danh API trong namespace |
| metadata.namespace | Không | Namespace, mặc định thường là default |
| metadata.description | Không | Mô tả API |
| spec.type | Có | Loại contract như openapi, asyncapi, graphql, grpc |
| spec.lifecycle | Có | Giai đoạn như experimental, production, deprecated |
| spec.owner | Có | EntityRef của nhóm/người chịu trách nhiệm |
| spec.system | Không | System mà API thuộc về |
| spec.definition | Có | Nội dung contract dưới dạng string |

Ví dụ API entity tối thiểu:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  namespace: default
  description: API quản lý thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  system: payment-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.4.0
    servers:
      - url: https://api.acme.example/payments/v1
    paths: {}
~~~

spec.definition là nội dung định nghĩa API theo định dạng được khai báo ở spec.type. Đây là một chuỗi chứa OpenAPI, AsyncAPI, GraphQL SDL, Protobuf hoặc định dạng khác theo convention của tổ chức.

apiVersion của Catalog entity không phải version của API contract. Ví dụ:

- apiVersion: backstage.io/v1alpha1 là phiên bản schema của API entity trong Backstage.
- info.version: 1.4.0 trong OpenAPI document là version của API contract.

Không dùng hai loại version này thay thế cho nhau.

### 2.1. API và quan hệ với Component

Component khai báo API mà nó cung cấp hoặc tiêu thụ thông qua spec.providesApis và spec.consumesApis.

Ví dụ service thanh toán cung cấp Payments API:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  providesApis:
    - api:default/payments-api
~~~

Một service khác có thể khai báo API mà nó sử dụng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-checkout
  consumesApis:
    - api:default/payments-api
~~~

Các reference tạo quan hệ giữa Component và API trong Catalog graph. Nhờ vậy người dùng có thể tìm API, xem owner, xác định service cung cấp API và biết service nào đang tiêu thụ nó.

## 3. Chọn nơi lưu API definition

Có hai cách quản lý phổ biến.

### 3.1. Nhúng trực tiếp trong catalog-info.yaml

Định nghĩa được đặt ngay trong trường spec.definition bằng YAML block scalar:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: inventory-api
  description: API tra cứu tồn kho
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-inventory
  definition: |
    openapi: 3.0.3
    info:
      title: Inventory API
      version: 1.0.0
    servers:
      - url: https://api.acme.example/inventory/v1
    paths:
      /items/{itemId}:
        get:
          summary: Lấy thông tin tồn kho
          parameters:
            - name: itemId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Thông tin tồn kho
~~~

Ưu điểm:

- Một file chứa cả metadata Catalog và API contract.
- Dễ đọc, review và thay đổi trong cùng một pull request.
- Không cần xử lý file tham chiếu hoặc cấu hình quyền đọc host khác.
- Phù hợp với API nhỏ, contract ngắn và ít tái sử dụng schema.

Hạn chế:

- catalog-info.yaml có thể rất dài.
- Khó chia sẻ schema hoặc component definition giữa nhiều API.
- Thay đổi contract và metadata Catalog luôn nằm trong cùng file.
- Khi contract lớn, việc review diff và quản lý nhiều phiên bản trở nên khó khăn.

### 3.2. Đọc definition từ file tham chiếu

Đặt contract trong file riêng, ví dụ spec/openapi.yaml, rồi tham chiếu từ catalog-info.yaml.

Cấu trúc repository:

~~~text
payment-service/
├── catalog-info.yaml
├── spec/
│   ├── openapi.yaml
│   └── components/
│       └── schemas.yaml
└── src/
    └── ...
~~~

catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API quản lý thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $text: ./spec/openapi.yaml
~~~

Ưu điểm:

- Contract nằm ở file chuyên biệt, có thể dùng tooling OpenAPI/AsyncAPI trực tiếp.
- Team API có thể quản lý schema, examples và fragments theo cấu trúc riêng.
- catalog-info.yaml ngắn, tập trung vào metadata và quan hệ Catalog.
- Dễ tái sử dụng file contract trong CI, code generation hoặc tài liệu ngoài Backstage.

Hạn chế:

- Catalog phải đọc được file tham chiếu.
- Đường dẫn tương đối phải đúng với vị trí của catalog-info.yaml.
- Có thể cần resolver bổ sung nếu contract chứa $ref lồng nhau.
- Cần kiểm soát quyền đọc khi nguồn nằm ngoài các integration đã cấu hình.

### 3.3. So sánh hai cách

| Tiêu chí | Inline definition | External reference |
| --- | --- | --- |
| Số file | Một file Catalog | Catalog file và contract file |
| Kích thước descriptor | Có thể lớn | Thường nhỏ |
| Review thay đổi | Metadata và contract chung diff | Contract có diff riêng |
| Tái sử dụng schema | Khó hơn | Dễ chia file và tái sử dụng |
| CI lint contract | Có thể cần trích xuất nội dung | Có thể chạy trực tiếp trên file nguồn |
| $ref lồng nhau | Có thể nhúng nội dung đã bundle | Có thể dùng resolver chuyên biệt |
| Quyền đọc | Theo location chứa descriptor | Cần đọc thêm nguồn tham chiếu |
| Phù hợp | API nhỏ, đơn giản | Contract lớn, nhiều schema hoặc cần tooling độc lập |

Với DEVOPS_BACKSTAGE, nên lưu API contract gần source code và dùng file tham chiếu cho những document lớn. Inline vẫn phù hợp khi định nghĩa ngắn, không có nhiều thành phần dùng chung.

## 4. Cơ chế placeholder của Catalog descriptor

Catalog descriptor hỗ trợ các placeholder để nạp nội dung từ file khác:

| Placeholder | Cách xử lý | Kiểu kết quả |
| --- | --- | --- |
| $text | Đọc toàn bộ file như plain text | String |
| $json | Parse nội dung file theo JSON | Object/array JSON |
| $yaml | Parse nội dung file theo YAML | Object/array YAML |

Các placeholder này là cơ chế substitution của Catalog descriptor. Chúng không phải cú pháp YAML tiêu chuẩn và được Catalog xử lý trong quá trình ingest/process entity.

### 4.1. $text: nhúng file dưới dạng string

Đây là cách thông dụng để đọc OpenAPI, AsyncAPI, GraphQL SDL hoặc Protobuf vào spec.definition.

~~~yaml
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $text: ./spec/openapi.yaml
~~~

$text đọc nội dung file rồi đưa nguyên văn vào trường spec.definition như một chuỗi. Nó không parse OpenAPI và không tự giải quyết các $ref trong nội dung.

Nếu file là JSON, vẫn có thể dùng $text để đưa toàn bộ JSON vào spec.definition, vì OpenAPI cho phép định nghĩa bằng YAML hoặc JSON.

### 4.2. $json: parse file JSON thành object

Ví dụ descriptor có thể nạp dữ liệu JSON vào một trường cần object:

~~~yaml
metadata:
  links:
    $json: ./metadata/links.json
~~~

Ví dụ file metadata/links.json chứa một array các link:

~~~json
[
  {
    "url": "https://admin.acme.example/payments",
    "title": "Payments administration"
  }
]
~~~

Sau khi xử lý, nội dung JSON được thay bằng array tương ứng trong metadata.links.

spec.definition của API entity yêu cầu string. Vì vậy không dùng $json trực tiếp để đưa một OpenAPI JSON object vào spec.definition; hãy dùng $text để giữ nguyên document dưới dạng chuỗi.

### 4.3. $yaml: parse file YAML thành object

Ví dụ:

~~~yaml
metadata:
  links:
    $yaml: ./metadata/links.yaml
~~~

$yaml parse file YAML thành cấu trúc dữ liệu rồi thay vào vị trí placeholder. Ví dụ file metadata/links.yaml có thể chứa danh sách link:

~~~yaml
- url: https://admin.acme.example/payments
  title: Payments administration
- url: https://status.acme.example/payments
  title: Payments status
~~~

Tương tự $json, đây không phải lựa chọn cho spec.definition vốn yêu cầu một string.

### 4.4. Quy tắc đường dẫn tương đối

Đường dẫn tương đối được giải quyết dựa trên thư mục chứa catalog-info.yaml có placeholder.

Ví dụ:

~~~text
repo/
├── services/
│   └── payments/
│       ├── catalog-info.yaml
│       └── spec/
│           └── openapi.yaml
└── shared/
    └── common.yaml
~~~

Trong services/payments/catalog-info.yaml:

~~~yaml
spec:
  definition:
    $text: ./spec/openapi.yaml
~~~

Catalog tìm services/payments/spec/openapi.yaml, không tìm tương đối với thư mục hiện tại của tiến trình backend hoặc thư mục packages/backend.

Nếu cần trỏ tới file shared/common.yaml, phải tính đường dẫn từ thư mục chứa catalog-info.yaml, ví dụ ../../shared/common.yaml. Với contract OpenAPI có $ref, đường dẫn của $ref lại thuộc ngữ cảnh phân giải của OpenAPI document; hãy giữ các file được tham chiếu theo cấu trúc mà OpenAPI resolver có thể truy cập và kiểm thử bằng Catalog.

## 5. Khi nào dùng $openapi và $asyncapi?

$text chỉ đọc nội dung file thành chuỗi. Với OpenAPI hoặc AsyncAPI sử dụng nhiều $ref, có thể dùng module chuyên biệt:

@backstage/plugin-catalog-backend-module-openapi

Module này đăng ký placeholder resolver cho $openapi và $asyncapi, cho phép Catalog giải quyết và bundle các $ref lồng nhau trong quá trình xử lý schema.

### 5.1. Cài module

Từ thư mục gốc Backstage:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-openapi
~~~

Đăng ký module trong packages/backend/src/index.ts:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend-module-openapi'));
~~~

Sau đó khởi động lại backend để module được nạp.

### 5.2. Dùng $openapi

Trong catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: API quản lý thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $openapi: ./spec/openapi.yaml
~~~

Ví dụ spec/openapi.yaml:

~~~yaml
openapi: 3.0.3
info:
  title: Payments API
  version: 1.4.0
servers:
  - url: https://api.acme.example/payments/v1
paths:
  /payments:
    post:
      summary: Tạo giao dịch thanh toán
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: ./components/schemas.yaml#/PaymentRequest
      responses:
        '201':
          description: Giao dịch đã được tạo
          content:
            application/json:
              schema:
                $ref: ./components/schemas.yaml#/Payment
~~~

File spec/components/schemas.yaml:

~~~yaml
PaymentRequest:
  type: object
  required:
    - amount
    - currency
  properties:
    amount:
      type: number
      minimum: 0
    currency:
      type: string
      minLength: 3
      maxLength: 3
Payment:
  allOf:
    - $ref: '#/PaymentRequest'
    - type: object
      required:
        - id
      properties:
        id:
          type: string
~~~

Với resolver đã đăng ký, Catalog có thể giải quyết các $ref và bundle nội dung thành API definition đã được xử lý. Điều này hữu ích khi API Docs viewer hoặc công cụ downstream cần đọc một document hoàn chỉnh.

### 5.3. Dùng $asyncapi

Với API event-driven, dùng spec.type là asyncapi và placeholder tương ứng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-events
  description: Các sự kiện thanh toán
spec:
  type: asyncapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $asyncapi: ./spec/asyncapi.yaml
~~~

Chỉ dùng $openapi cho OpenAPI và $asyncapi cho AsyncAPI. Hai resolver thuộc module bổ sung; chúng không tự có sẵn chỉ vì Catalog hỗ trợ $text.

### 5.4. Chọn placeholder theo nhu cầu

| Tình huống | Cách dùng |
| --- | --- |
| OpenAPI document đơn giản, không có $ref ngoài | $text hoặc $openapi |
| OpenAPI chia nhiều schema file và cần bundle $ref | $openapi |
| AsyncAPI chia nhiều file và cần bundle $ref | $asyncapi |
| GraphQL SDL trong file .graphql | $text |
| Protobuf .proto | $text |
| Nạp object JSON vào metadata | $json |
| Nạp object YAML vào metadata | $yaml |
| Định nghĩa ngắn, không cần file riêng | Inline definition: |

Không chọn $json/$yaml chỉ vì file nguồn có đuôi .json/.yaml. Hãy chọn placeholder theo kiểu dữ liệu mà trường đích yêu cầu.

## 6. Tham chiếu nguồn bên ngoài

Placeholder có thể đọc file từ một integration đã cấu hình bằng URL tuyệt đối, hoặc từ URL ngoài các integration thông thường nếu backend cho phép rõ ràng.

Ví dụ tham chiếu contract từ một host riêng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: partner-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-integrations
  definition:
    $text: https://contracts.acme.example/partner/openapi.yaml
~~~

Backend cần đọc được host đó. Cấu hình allowlist trong app-config.yaml:

~~~yaml
backend:
  reading:
    allow:
      - host: contracts.acme.example
        paths:
          - /partner/
~~~

Có thể thêm nhiều host hoặc giới hạn path. Chỉ thêm domain và đường dẫn thực sự cần thiết; tránh mở rộng quyền đọc tới mọi host nếu không có yêu cầu rõ ràng.

### 6.1. Integration và quyền đọc

Với GitHub, GitLab hoặc Bitbucket, Catalog dùng integration tương ứng để đọc file. Kiểm tra:

- Integration đã được cấu hình trong backend chưa?
- Backend credentials có quyền đọc repository không?
- URL trỏ đúng file và branch/tag không?
- File có tồn tại ở revision mà Catalog đang đọc không?
- Host/path có bị backend.reading.allow từ chối không?

Nếu nguồn nằm trong private repository, URL có thể truy cập được trong trình duyệt của người dùng nhưng backend vẫn không đọc được nếu integration thiếu credential hoặc quyền.

### 6.2. Không dùng type: file để thử placeholder

Catalog configuration có location type: file cho local filesystem. Loại location này phù hợp cho local development, test hoặc sample data; không nên dùng làm nguồn dữ liệu production.

Đặc biệt, Catalog không hỗ trợ $text, $json hoặc $yaml placeholders trong type: file locations. Nếu cần kiểm tra placeholder behavior, hãy dùng URL location thông qua integration hoặc cấu hình phù hợp với nguồn thực tế.

## 7. Cách Catalog xử lý API definition

Quá trình từ file nguồn đến API entity có thể hình dung như sau:

~~~mermaid
flowchart TD
    SRC["catalog-info.yaml<br/>API entity"] --> ING["Catalog ingestion"]
    ING --> READ["Đọc descriptor và referenced file"]
    READ --> SUB["Resolve $text / $json / $yaml<br/>hoặc $openapi / $asyncapi"]
    SUB --> VAL["Policy và processor validation"]
    VAL --> ST["Entity processing và stitching"]
    ST --> API["Final API entity trong Catalog"]
    API --> UI["API Catalog / API Docs viewer"]
~~~

Các bước chính:

1. Location/provider đưa descriptor thô vào Catalog.
2. Catalog đọc file descriptor và nạp nội dung tham chiếu qua URL reader/integration.
3. Placeholder resolver thay nội dung tham chiếu bằng string hoặc cấu trúc dữ liệu đã parse.
4. Catalog áp dụng policy và processor để validate, xử lý metadata và quan hệ.
5. Entity sau xử lý được stitching thành final entity và cung cấp qua Catalog API.
6. API Docs plugin đọc spec.type và spec.definition để chọn viewer phù hợp.

Vì vậy, external reference là cách tổ chức nguồn đầu vào. Final API entity mà Catalog trả về chứa nội dung spec.definition đã được xử lý, không chỉ là một đường dẫn chưa đọc.

Nếu file tham chiếu bị xóa, không đọc được hoặc parse thất bại, Catalog có thể phát sinh processing error. API entity có thể tiếp tục giữ phiên bản xử lý thành công trước đó trong khi lỗi mới được hiển thị để owner điều tra; không nên giả định rằng mọi thay đổi file nguồn đều lập tức tạo ra một entity hợp lệ mới.

## 8. API definition và API Docs viewer

spec.type giúp Backstage và plugin biết cách diễn giải contract. Catalog chấp nhận type dạng string; tổ chức cần thống nhất taxonomy để các API không bị phân loại tùy tiện.

Các giá trị thường gặp:

| spec.type | Nội dung |
| --- | --- |
| openapi | OpenAPI/Swagger 2 hoặc 3 |
| asyncapi | AsyncAPI 2 hoặc 3 |
| graphql | GraphQL schema |
| grpc | Protocol Buffers/gRPC IDL |
| Giá trị riêng | Định dạng nội bộ, cần quy ước và renderer nếu muốn hiển thị chuyên biệt |

API Docs plugin mặc định hỗ trợ viewer cho OpenAPI 2/3, AsyncAPI 2/3 và GraphQL. Các định dạng khác có thể hiển thị dưới dạng plain text. Có thể mở rộng bằng custom API definition renderer thông qua apiDocsConfigRef và defaultDefinitionWidgets.

Ví dụ, tổ chức dùng spec.type là grpc để mô tả protobuf. Catalog vẫn lưu API entity, nhưng nếu muốn viewer hiển thị service, message và RPC methods theo cấu trúc Protobuf, cần xây renderer phù hợp hoặc tích hợp công cụ chuyên biệt.

### 8.1. Bật API Docs trong frontend

Trong các Backstage app dùng cấu hình extension, API Docs có thể cung cấp entity content và card:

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

Các extension cụ thể có thể khác theo frontend system và phiên bản plugin. Nếu app đã dùng cấu hình cũ, hãy kiểm tra README/API của package @backstage/plugin-api-docs đang cài trước khi thêm cấu hình.

### 8.2. Khai báo API base URL

OpenAPI/AsyncAPI definition nên khai báo endpoint thật trong contract:

OpenAPI 3:

~~~yaml
servers:
  - url: https://api.acme.example/payments/v1
~~~

Swagger/OpenAPI 2:

~~~yaml
swagger: '2.0'
host: api.acme.example
basePath: /payments/v1
schemes:
  - https
~~~

AsyncAPI:

~~~yaml
servers:
  production:
    host: events.acme.example
    protocol: kafka
~~~

Nếu không khai báo base URL phù hợp, một số widget có thể fallback sang base URL của Backstage. Điều này khiến Try it out hoặc ví dụ request trỏ nhầm về portal thay vì API service.

## 9. Tổ chức repository và quản lý source of truth

Với external reference, cần xác định rõ file nào là nguồn chuẩn và ai chịu trách nhiệm duy trì.

Một cấu trúc gợi ý:

~~~text
payment-service/
├── catalog-info.yaml
├── api/
│   ├── openapi.yaml
│   ├── asyncapi.yaml
│   └── components/
│       ├── payment.yaml
│       └── error.yaml
├── src/
└── .github/
    └── workflows/
        └── validate-api-contract.yml
~~~

Quy ước:

- catalog-info.yaml chứa API entity, owner, lifecycle, system và đường dẫn contract.
- API definition được lưu trong thư mục api/ hoặc spec/.
- Các schema dùng chung được đặt trong components/.
- Mọi thay đổi contract đi qua pull request và code review của API owner.
- CI validate file nguồn trước khi merge.
- Catalog location theo dõi đúng branch/tag/revision mà tổ chức công bố.

### 9.1. Cùng repository hay repository riêng?

| Mô hình | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| Contract cạnh catalog-info.yaml | Service sở hữu và phát hành API | Dễ đồng bộ code, descriptor và contract |
| Contract trong thư mục api/ cùng repository | Nhiều file schema, examples và generated docs | Dùng relative reference để tránh phụ thuộc host ngoài |
| Contract trong repository trung tâm | API được quản lý bởi nhóm architecture/API governance | Phải xác định owner và quyền đọc rõ ràng |
| Contract tại artifact registry | Contract phát hành theo release độc lập | Nên tham chiếu version/tag bất biến |
| Contract từ URL vendor/partner | API do bên ngoài quản lý | Cần kiểm soát allowlist, availability và thay đổi ngoài dự kiến |

### 9.2. Pin nguồn tham chiếu

Nếu dùng URL tuyệt đối tới Git raw content, tránh tham chiếu branch mutable như main khi cần tái lập release. Có thể tham chiếu tag hoặc commit:

~~~yaml
spec:
  definition:
    $text: https://raw.githubusercontent.com/acme/api-contracts/v1.4.0/payments/openapi.yaml
~~~

Tag cần được bảo vệ theo quy trình release của repository. Khi contract thay đổi, phát hành version/tag mới thay vì thay nội dung của một release đã công bố.

Ví dụ raw.githubusercontent.com giả định backend đã có quyền đọc host này qua integration hoặc backend.reading.allow, cùng network access phù hợp.

Với relative reference trong cùng repository, Catalog đọc file theo location revision đang được theo dõi. Hãy bảo đảm descriptor và contract được commit đồng bộ.

## 10. Quản lý version và lifecycle của API

API có nhiều lớp version cần phân biệt:

| Version | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Catalog entity API version | backstage.io/v1alpha1 | Schema của API entity trong Catalog |
| Contract version | info.version: 1.4.0 | Version được công bố trong OpenAPI/AsyncAPI |
| Endpoint version | /payments/v1 | Version trong URL hoặc protocol path |
| Source release | Git tag v1.4.0 | Revision chứa API definition |

Các version này có thể liên quan nhưng không tự động đồng nhất. Ví dụ contract version 1.4.0 có thể được phục vụ ở endpoint /v1, và Catalog entity vẫn dùng backstage.io/v1alpha1.

spec.lifecycle biểu thị vòng đời API trong Catalog:

- experimental: API đang thử nghiệm, có thể thay đổi nhiều.
- production: API đã được duy trì và sẵn sàng sử dụng.
- deprecated: API đang ở giai đoạn kết thúc vòng đời và có thể bị loại bỏ.

Catalog chấp nhận các giá trị lifecycle do tổ chức quy định; nên thống nhất taxonomy và chính sách thay đổi giữa các team.

Khi phát hành contract version mới:

1. Cập nhật API definition trong source of truth.
2. Chạy validation và compatibility check.
3. Ghi changelog và breaking changes.
4. Cập nhật contract version.
5. Review API entity metadata và owner.
6. Merge hoặc publish source revision.
7. Đợi Catalog xử lý location mới và xác minh API Docs viewer.
8. Cập nhật lifecycle/deprecation policy nếu phiên bản cũ sắp ngừng.

Nếu cần duy trì song song hai API contract có lifecycle độc lập, cân nhắc tạo API entity riêng cho từng contract/version thay vì ghi đè nội dung của một entity duy nhất.

## 11. Kiểm tra chất lượng API definition

API definition cần hợp lệ theo format được khai báo và có đủ thông tin để consumer hiểu cách sử dụng.

### 11.1. Kiểm tra cấu trúc API entity

- [ ] apiVersion là schema version phù hợp.
- [ ] kind bằng API.
- [ ] metadata.name hợp lệ và duy nhất trong namespace.
- [ ] spec.type nằm trong taxonomy của tổ chức.
- [ ] spec.lifecycle được khai báo.
- [ ] spec.owner trỏ tới Group/User có trong Catalog.
- [ ] spec.definition là string sau khi placeholder được xử lý.
- [ ] spec.system được khai báo nếu API thuộc một System.

### 11.2. Kiểm tra OpenAPI

- [ ] Có openapi hoặc swagger version hợp lệ.
- [ ] Có info.title và info.version.
- [ ] Có servers (OpenAPI 3) hoặc host/basePath/schemes (Swagger 2).
- [ ] Paths, methods, parameters và responses có schema hợp lệ.
- [ ] $ref trỏ tới file tồn tại và có thể truy cập.
- [ ] Security schemes và yêu cầu authentication được mô tả.
- [ ] Không đưa credential thật vào examples hoặc default values.

### 11.3. Kiểm tra AsyncAPI/GraphQL/gRPC

- AsyncAPI cần khai báo version, info, servers và channels phù hợp với format.
- GraphQL SDL cần parse được và định nghĩa các type/query/mutation cần thiết.
- Protobuf cần kiểm tra package, message, service, import và phiên bản compiler/runtime phù hợp.
- Với type không có viewer mặc định, kiểm tra nội dung plain text hoặc renderer riêng.

### 11.4. Kiểm tra bằng CI

Có thể chạy lint/validation trước khi merge:

~~~bash
# OpenAPI
npx @redocly/cli lint api/openapi.yaml

# AsyncAPI
npx @asyncapi/cli validate api/asyncapi.yaml
~~~

Các CLI cần được pin version trong project hoặc CI image để kết quả có thể tái lập. Với OpenAPI sử dụng nhiều $ref, CI cũng nên xác minh toàn bộ file tham chiếu có tồn tại và bundle được.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và xử lý |
| --- | --- | --- |
| API entity không xuất hiện | Descriptor chưa được ingest hoặc processing lỗi | Kiểm tra Catalog location, entity status và backend log |
| spec.definition không phải string | Dùng $json hoặc $yaml trực tiếp trong trường definition | Dùng inline block scalar, $text, $openapi hoặc $asyncapi phù hợp |
| File tham chiếu không tìm thấy | Relative path tính sai từ thư mục chứa catalog-info.yaml | Kiểm tra cấu trúc repository và sửa đường dẫn |
| Backend không đọc được URL ngoài | Host/path chưa được allowlist | Bổ sung backend.reading.allow tối thiểu cần thiết |
| Private Git URL không đọc được | Integration thiếu credential hoặc quyền repository | Kiểm tra Git integration và quyền đọc backend |
| $text load file nhưng viewer lỗi $ref | $text không resolve nested OpenAPI references | Dùng $openapi và đăng ký module OpenAPI |
| $openapi không hoạt động | Chưa cài/nạp catalog-backend-module-openapi | Kiểm tra package và backend.add(...) |
| Placeholder không hoạt động với file location | Đang dùng Catalog type: file | Dùng URL location/integration cho placeholder |
| API Docs hiển thị plain text | spec.type chưa có viewer mặc định | Kiểm tra type; xây custom renderer nếu cần |
| Try it out gọi nhầm Backstage URL | Thiếu API base URL trong definition | Khai báo servers hoặc host/basePath/schemes |
| Catalog hiển thị contract cũ | Location chưa refresh hoặc source revision chưa được đọc | Kiểm tra branch/tag, refresh location và processing status |
| $ref vòng lặp hoặc không giải quyết được | Reference sai, thiếu file hoặc circular dependency | Kiểm tra từng $ref, cấu trúc file và kết quả bundle |
| YAML parse lỗi | Sai indentation hoặc block scalar không đúng | Validate YAML và kiểm tra thụt lề |
| API không liên kết với Component | providesApis/consumesApis sai EntityRef | Kiểm tra kind, namespace và name của API |
| Owner không hiển thị | spec.owner không trỏ tới entity hợp lệ | Kiểm tra Group/User trong Catalog |

### 12.1. Kiểm tra nguồn đọc được

Khi Catalog báo không đọc được contract:

1. Sao chép URL hoặc đường dẫn đang dùng trong placeholder.
2. Xác định descriptor được nạp từ URL location hay type: file.
3. Nếu là relative path, tính lại từ thư mục chứa catalog-info.yaml.
4. Nếu là URL tuyệt đối, kiểm tra integration và backend.reading.allow.
5. Xác minh backend credentials có quyền đọc repository/host.
6. Kiểm tra file tồn tại tại đúng branch/tag/commit.
7. Đọc Catalog processing error để biết bước nào thất bại.

Đừng chỉ thử URL bằng trình duyệt đăng nhập cá nhân; backend có thể sử dụng credential và network route khác.

### 12.2. Kiểm tra nội dung definition

Nếu API entity đã xuất hiện nhưng viewer không render:

1. Kiểm tra spec.type có khớp format thực tế không.
2. Kiểm tra spec.definition có phải chuỗi OpenAPI/AsyncAPI/GraphQL hợp lệ không.
3. Kiểm tra API base URL trong contract.
4. Kiểm tra các $ref và thử bundle/lint độc lập.
5. Kiểm tra plugin @backstage/plugin-api-docs và viewer extension.
6. Nếu dùng định dạng riêng, kiểm tra custom renderer đã đăng ký chưa.

## 13. Nguyên tắc bảo mật khi đọc definition từ nguồn tham chiếu

API contract thường không chứa secret, nhưng quá trình backend đọc file ngoài có thể tạo rủi ro network và supply-chain.

- Giới hạn host và path trong backend.reading.allow.
- Ưu tiên file trong repository đã được tổ chức kiểm soát.
- Không cho phép URL do người dùng tùy ý cung cấp làm nguồn definition.
- Không mở quyền đọc tới localhost, private network hoặc metadata endpoint nếu không có nhu cầu và kiểm soát cụ thể.
- Dùng Git integration credential có quyền read tối thiểu.
- Pin nguồn ngoài vào tag/commit bất biến khi cần audit.
- Review thay đổi contract bằng pull request và owner approval.
- Không nhúng API key, password, bearer token hoặc private key vào OpenAPI examples.
- Kiểm tra $ref không trỏ tới host ngoài allowlist ngoài dự kiến.
- Theo dõi Catalog processing errors và thay đổi nguồn tham chiếu.

Allowlist host/path và chặn truy cập các vùng mạng nhạy cảm giúp giảm rủi ro Server-Side Request Forgery (SSRF) khi Catalog nạp URL tham chiếu. backend.reading.allow là một phần của kiểm soát URL mà backend có thể đọc; không thay thế network egress policy, credential management hoặc quy trình review nguồn contract.

## 14. Quy trình đề xuất cho DEVOPS_BACKSTAGE

Một quy trình quản lý API definition có thể triển khai như sau:

~~~mermaid
flowchart TD
    A["API owner cập nhật contract"] --> B["Chọn inline hoặc file reference"]
    B --> C["Validate YAML / OpenAPI / AsyncAPI"]
    C --> D{"Contract hợp lệ?"}
    D -->|Không| E["Sửa lỗi và chạy lại CI"]
    E --> C
    D -->|Có| F["Pull request review"]
    F --> G["Merge source revision"]
    G --> H["Catalog ingest và resolve placeholder"]
    H --> I{"Processing thành công?"}
    I -->|Không| J["Kiểm tra path, allowlist, integration và $ref"]
    J --> H
    I -->|Có| K["API entity được cập nhật"]
    K --> L["API Docs viewer và Component relations"]
    L --> M["Consumer kiểm tra contract"]
~~~

Các trách nhiệm:

| Vai trò | Trách nhiệm |
| --- | --- |
| API owner | Duy trì contract, version và changelog |
| Component owner | Khai báo API được cung cấp/tiêu thụ |
| Platform Engineering | Cấu hình Catalog, integration và placeholder modules |
| API governance | Định nghĩa taxonomy, lint rules và compatibility policy |
| Consumer team | Review contract và kiểm tra thay đổi ảnh hưởng tích hợp |

### 14.1. Checklist phát hành

- [ ] API entity có owner và lifecycle rõ ràng.
- [ ] Chọn inline hoặc external reference theo kích thước và cấu trúc contract.
- [ ] spec.type đúng với định dạng.
- [ ] spec.definition được resolve thành string hợp lệ.
- [ ] Relative path hoặc absolute URL đã được kiểm tra.
- [ ] Host/path ngoài integration được allowlist tối thiểu.
- [ ] $openapi/$asyncapi module đã được đăng ký nếu cần bundle $ref.
- [ ] CI lint/validate contract đạt.
- [ ] API base URL và server environment được khai báo.
- [ ] Source revision/tag và contract version có thể truy nguyên.
- [ ] Component relations dùng đúng API EntityRef.
- [ ] API Docs viewer render đúng định dạng.
- [ ] Processing errors được xử lý trước khi công bố release.

## 15. Bài thực hành định hướng

Giả sử DEVOPS_BACKSTAGE có payment-service cung cấp Payments API. Contract OpenAPI có nhiều schema dùng chung trong thư mục spec/components/.

Hãy thực hiện:

1. Tạo API entity payments-api với kind API, spec.type openapi, owner và lifecycle.
2. Viết một phiên bản inline ngắn của spec.definition để hiểu YAML block scalar.
3. Chuyển contract đầy đủ sang spec/openapi.yaml.
4. Thay inline definition bằng $text: ./spec/openapi.yaml và kiểm tra Catalog đọc được.
5. Thêm $ref tới schema trong spec/components/.
6. Cài và đăng ký @backstage/plugin-catalog-backend-module-openapi.
7. Đổi placeholder thành $openapi và xác minh nested $ref được resolve/bundle.
8. Thử dùng $json với spec.definition, quan sát sai khác kiểu dữ liệu và giải thích vì sao phải dùng $text hoặc $openapi.
9. Cấu hình backend.reading.allow cho một host contract thử nghiệm và kiểm tra trường hợp bị từ chối khi chưa allowlist.
10. Khai báo servers với API base URL thật.
11. Liên kết payment-service bằng providesApis và một Component khác bằng consumesApis.
12. Chạy lint/validation trong CI và kiểm tra API Docs viewer.
13. Cập nhật contract version, changelog và Catalog source revision.
14. Cố ý làm sai một relative path hoặc $ref, sau đó đọc processing error và khắc phục.

**Kết quả mong đợi:** người học có thể chọn cách lưu API definition phù hợp, quản lý nội dung inline hoặc từ file/URL tham chiếu, hiểu đúng $text so với $openapi/$asyncapi, cấu hình quyền đọc nguồn và duy trì API entity có thể khám phá, kiểm tra và truy nguyên trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage – System Model](https://backstage.io/docs/features/software-catalog/system-model/)
- [Backstage – API Documentation Plugin](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest)
