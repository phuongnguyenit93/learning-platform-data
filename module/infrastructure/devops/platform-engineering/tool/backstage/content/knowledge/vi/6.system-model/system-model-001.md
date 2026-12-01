# Phân biệt Component, API, Resource, System và Domain trong Backstage

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích năm loại entity cốt lõi trong mô hình Software Catalog: **Component**, **API**, **Resource**, **System** và **Domain**.
- Chọn đúng loại entity để mô tả phần mềm, hợp đồng giao tiếp, hạ tầng, nhóm thành phần hợp tác và phạm vi nghiệp vụ.
- Đọc và viết các trường `spec.owner`, `spec.system`, `spec.domain`, `spec.providesApis`, `spec.consumesApis`, `spec.dependsOn` và `spec.subdomainOf`.
- Hiểu các quan hệ được Catalog tạo ra từ metadata và phân biệt ownership hiển thị với quyền truy cập thực tế.
- Mô hình hóa một hệ thống mẫu cho portal **DEVOPS_BACKSTAGE** và kiểm tra tính nhất quán của các entity.

## 1. Software Catalog mô tả điều gì?

Backstage Software Catalog lưu thông tin về phần mềm và hạ tầng mà tổ chức phát triển, cung cấp hoặc vận hành. Catalog giúp lập trình viên trả lời các câu hỏi như: dịch vụ nào đang tồn tại, nhóm nào chịu trách nhiệm, dịch vụ cung cấp API nào, nó phụ thuộc database hoặc thành phần nào, và nó thuộc hệ thống hay phạm vi nghiệp vụ nào.

Mỗi đối tượng trong Catalog được biểu diễn thành một **entity**. Entity có một `kind` xác định loại đối tượng, một phần `metadata` mô tả và một phần `spec` chứa thông tin đặc thù của loại đó. Các tệp mô tả thường được lưu trong mã nguồn dưới tên `catalog-info.yaml`; Backstage cũng có thể nhận entity qua các nguồn tích hợp được cấu hình.

Trong mô hình hệ thống, ba loại entity mô tả trực tiếp tài sản kỹ thuật là:

- **Component:** một đơn vị phần mềm có thể nhận diện trong mã nguồn hoặc vòng đời triển khai.
- **API:** hợp đồng hoặc ranh giới giao tiếp mà component có thể cung cấp cho consumer.
- **Resource:** hạ tầng vật lý hoặc ảo mà phần mềm cần để hoạt động.

Hai loại còn lại giúp tổ chức các tài sản ở cấp cao hơn:

- **System:** tập hợp các component và resource phối hợp để thực hiện một chức năng.
- **Domain:** nhóm các system có cùng ngữ nghĩa, mô hình nghiệp vụ, mục đích hoặc tài liệu; thường tương ứng một *bounded context*.

```mermaid
flowchart TB
    S[System: Order Management] -->|partOf| D[Domain: Commerce]
    C1[Component: orders-api] -->|partOf| S
    C2[Component: order-worker] -->|partOf| S
    R[Resource: orders-db] -->|partOf| S
    C1 -->|providesApi| A[API: orders-http]
    C2 -->|consumesApi| A
    C1 -->|dependsOn| R
```

Sơ đồ thể hiện cách tư duy: Domain gom các hệ thống theo phạm vi nghiệp vụ; System giúp nhìn một nhóm thành phần cùng thực hiện chức năng; Component là phần mềm cụ thể; API biểu diễn hợp đồng giao tiếp; Resource mô tả hạ tầng cần thiết. Các đường nối được hình thành từ những trường quan hệ trong entity descriptor.

## 2. Bảng phân biệt năm loại entity

| Kind | Đối tượng được mô tả | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- | --- |
| **Component** | Một đơn vị phần mềm, thường gắn với mã nguồn và một artifact có thể triển khai hoặc liên kết. | Phần mềm nào đang được phát triển/vận hành? | `orders-api`, `order-worker`, `checkout-web`, thư viện dùng chung. |
| **API** | Hợp đồng giao tiếp có định dạng máy đọc được. | Thành phần khác có thể sử dụng chức năng hoặc dữ liệu nào? | REST API mô tả bằng OpenAPI, event contract bằng AsyncAPI, GraphQL schema, gRPC/Protobuf. |
| **Resource** | Tài nguyên hạ tầng phục vụ hoạt động của phần mềm. | Thành phần cần tài nguyên nào khi chạy? | PostgreSQL database, bucket lưu trữ, message topic, Kubernetes cluster. |
| **System** | Nhóm component và resource phối hợp thực hiện một chức năng, có thể công bố các API. | Những tài sản kỹ thuật nào cùng tạo nên một năng lực phần mềm? | Hệ thống quản lý đơn hàng gồm API service, worker và database. |
| **Domain** | Nhóm system chia sẻ ngôn ngữ, mô hình dữ liệu, mục đích nghiệp vụ hoặc tài liệu. | Các hệ thống này cùng phục vụ phạm vi nghiệp vụ nào? | Commerce, Payments, Customer Identity, Fulfillment. |

Đừng chọn kind chỉ theo tên gọi của một sản phẩm. Hãy xác định **đối tượng đang được mô tả**: nếu là một ứng dụng chạy được thì thường là Component; nếu là hợp đồng mà ứng dụng cung cấp thì là API; nếu là database hoặc hạ tầng thì là Resource; nếu cần gom các tài sản kỹ thuật thành một hệ thống thì là System; nếu cần nhóm nhiều system theo ngữ cảnh nghiệp vụ thì là Domain.

## 3. Cấu trúc chung của entity descriptor

Một entity Backstage có envelope chung với các trường gốc sau:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: API quản lý đơn hàng
spec:
  # Các trường phụ thuộc vào kind
```

| Trường | Ý nghĩa |
| --- | --- |
| `apiVersion` | Phiên bản định dạng descriptor. Với năm kind đang học, giá trị thông dụng là `backstage.io/v1alpha1`. |
| `kind` | Loại entity: `Component`, `API`, `Resource`, `System` hoặc `Domain`. |
| `metadata` | Danh tính và thông tin mô tả dùng chung như `name`, `namespace`, `description`, `tags`, `labels`, `annotations`, `links`. |
| `spec` | Đặc tả riêng của từng kind: owner, type, lifecycle, định nghĩa API hoặc các liên kết. |

### 3.1. `metadata.name` và `metadata.namespace`

`metadata.name` là tên định danh của entity. Tên phải hợp lệ theo quy tắc Catalog và duy nhất trong phạm vi một kind và namespace tại cùng thời điểm. `metadata.namespace` là tùy chọn; nếu không khai báo, entity thường thuộc namespace `default`.

Khi tham chiếu entity khác, có thể dùng tên rút gọn trong trường hợp namespace/kind mặc định phù hợp, hoặc dùng entity reference đầy đủ để rõ ràng:

```text
component:default/orders-api
api:default/orders-http
resource:default/orders-db
system:default/order-management
domain:default/commerce
group:default/team-orders
```

Entity reference giúp tránh nhầm lẫn khi nhiều kind hoặc namespace có cùng tên. Khi viết Catalog cho tổ chức lớn, nên thống nhất cách đặt tên và namespace thay vì để mỗi nhóm tự chọn tùy ý.

### 3.2. `metadata` khác `spec`

`metadata` chứa thông tin nhận diện, phân loại hoặc liên kết bên ngoài. `spec` chứa ý nghĩa của đối tượng theo kind. Ví dụ `metadata.description` là mô tả hiển thị; `spec.type` phân loại component thành `service` hoặc `website`; `spec.owner` xác định entity chịu trách nhiệm.

Các plugin có thể dùng `metadata.annotations` để gắn thông tin tích hợp như repository slug, TechDocs hoặc hệ thống monitoring. Annotation cần theo đúng quy ước plugin tương ứng; không tự đặt tên khóa tùy tiện nếu tổ chức đã có chuẩn.

## 4. Component — đơn vị phần mềm

**Component** mô tả một đơn vị phần mềm mà lập trình viên có thể nhận diện như một phần của sản phẩm. Nó thường gắn với mã nguồn và có artifact có thể triển khai hoặc liên kết. Một component có thể là backend service, website, thư viện hoặc pipeline xử lý dữ liệu.

Các trường quan trọng:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.type` | Có | Loại component, ví dụ `service`, `website`, `library`; tổ chức có thể định nghĩa taxonomy riêng. |
| `spec.lifecycle` | Có | Giai đoạn vòng đời, ví dụ `experimental`, `production`, `deprecated`. |
| `spec.owner` | Có | Một entity User hoặc Group chịu trách nhiệm cuối cùng. |
| `spec.system` | Không | System mà component thuộc về. |
| `spec.providesApis` | Không | Các API mà component cung cấp. |
| `spec.consumesApis` | Không | Các API mà component sử dụng. |
| `spec.dependsOn` | Không | Component hoặc Resource mà component phụ thuộc. |
| `spec.subcomponentOf` | Không | Component cha mà component này là một phần. |

Ví dụ `orders-api`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Backend xử lý nghiệp vụ đơn hàng
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: system:default/order-management
  providesApis:
    - api:default/orders-http
  dependsOn:
    - resource:default/orders-db
```

Trong ví dụ, `orders-api` là phần mềm backend. Nó cung cấp API `orders-http`, thuộc System `order-management` và phụ thuộc Resource `orders-db`. `spec.owner` trỏ đến Group `team-orders`; entity Group đó phải tồn tại trong Catalog hoặc được đồng bộ từ nguồn danh tính/tổ chức.

### 4.1. Component không phải môi trường triển khai

Một component mô tả đơn vị phần mềm. Dev, staging và production có thể là các môi trường triển khai khác nhau của cùng component, tùy cách tổ chức mô hình hóa. Không cần tạo ba Component chỉ vì một dịch vụ có ba môi trường, trừ khi mỗi môi trường thực sự cần được quản lý như một entity riêng theo mục tiêu của tổ chức.

Tương tự, một repository không luôn bằng một Component. Repository có thể chứa nhiều component; một component cũng có thể sử dụng nhiều repository hoặc artifact. Hãy mô hình hóa theo đơn vị phần mềm mà đội ngũ muốn sở hữu, tra cứu và quản lý vòng đời.

## 5. API — hợp đồng giữa các component

**API** mô tả một giao diện hoặc hợp đồng mà component có thể cung cấp cho thành phần khác sử dụng. API là đối tượng riêng trong Catalog vì consumer cần hiểu khả năng được cung cấp mà không cần phụ thuộc vào cách provider triển khai nội bộ.

Các định dạng thường gặp:

- `openapi`: định nghĩa HTTP API bằng OpenAPI 2 hoặc 3.
- `asyncapi`: mô tả giao tiếp hướng sự kiện và message-driven.
- `graphql`: schema cho GraphQL.
- `grpc`: định nghĩa giao tiếp gRPC, thường dựa trên Protocol Buffers.

Các trường chính của API:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.type` | Có | Định dạng của API definition, ví dụ `openapi`, `asyncapi`, `graphql`, `grpc`. |
| `spec.lifecycle` | Có | Trạng thái vòng đời của hợp đồng API. |
| `spec.owner` | Có | User hoặc Group chịu trách nhiệm về API. |
| `spec.system` | Không | System mà API thuộc về. |
| `spec.definition` | Có | Nội dung định nghĩa máy đọc được theo định dạng đã khai báo. |

Ví dụ API HTTP cho đơn hàng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-http
  description: HTTP API cho quản lý đơn hàng
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: system:default/order-management
  definition: |
    openapi: 3.0.0
    info:
      title: Orders API
      version: 1.0.0
    servers:
      - url: https://orders.example.internal/api
    paths:
      /orders:
        get:
          summary: Liệt kê đơn hàng
          responses:
            '200':
              description: Danh sách đơn hàng
```

`spec.definition` chứa hợp đồng thực tế. Với OpenAPI, nên mô tả server URL và các endpoint đủ rõ để người dùng hiểu cách tích hợp. Khi definition lớn, có thể quản lý nội dung ở tệp riêng và dùng cơ chế tham chiếu được Catalog hỗ trợ thay vì nhúng toàn bộ nội dung vào một descriptor.

### 5.1. API không phải Component

Component là phần mềm triển khai hoặc cung cấp chức năng; API là hợp đồng mà consumer nhìn thấy. Một component có thể cung cấp nhiều API, và một API có thể được nhiều component tiêu thụ. Thay đổi implementation bên trong component không nhất thiết buộc consumer thay đổi nếu hợp đồng API vẫn tương thích.

Ví dụ, `orders-api` có thể thay đổi framework từ Spring MVC sang WebFlux mà consumer vẫn sử dụng `orders-http` như cũ. Catalog giúp tách ranh giới hợp đồng khỏi chi tiết triển khai.

## 6. Resource — hạ tầng cần cho phần mềm hoạt động

**Resource** mô tả tài nguyên vật lý hoặc ảo mà hệ thống cần khi chạy. Ví dụ phổ biến là database, object storage bucket, message broker topic, cache, CDN hoặc Kubernetes cluster.

Các trường chính:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.owner` | Có | Nhóm hoặc người chịu trách nhiệm tài nguyên. |
| `spec.type` | Có | Loại resource, ví dụ `database`, `s3-bucket`, `kubernetes-cluster`; tổ chức tự thống nhất taxonomy. |
| `spec.system` | Không | System mà resource thuộc về. |
| `spec.dependsOn` | Không | Component hoặc Resource mà resource này phụ thuộc. |

Ví dụ database của hệ thống đơn hàng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  description: PostgreSQL lưu trữ dữ liệu đơn hàng
spec:
  type: database
  owner: group:default/team-orders
  system: system:default/order-management
```

Resource cho biết một hạ tầng có ý nghĩa trong mô hình hệ thống. Entity này không tự tạo database, không cấp quyền truy cập database và cũng không phản ánh trạng thái thực tế nếu không có tích hợp cập nhật thông tin. Nó giúp Catalog mô tả ai chịu trách nhiệm và component nào phụ thuộc tài nguyên.

### 6.1. Khi nào nên tạo Resource?

Tạo Resource khi tài sản hạ tầng cần được tra cứu, có owner, có quan hệ phụ thuộc hoặc cần được thể hiện trong bản đồ hệ thống. Không nhất thiết biến mọi pod, container tạm thời hoặc instance ngắn hạn thành Resource nếu điều đó tạo quá nhiều nhiễu. Hãy chọn mức hạt phù hợp với mục tiêu quản trị.

## 7. System — nhóm các tài sản kỹ thuật cùng thực hiện chức năng

**System** là một mức trừu tượng giúp người dùng hiểu một năng lực phần mềm mà không phải xem toàn bộ chi tiết triển khai ngay từ đầu. Một system thường bao gồm một số component và resource hợp tác. Nó có thể liên quan đến một hoặc nhiều API được công bố cho consumer.

Ví dụ, System `order-management` có thể bao gồm:

- `orders-api`: nhận và truy vấn đơn hàng.
- `order-worker`: xử lý tác vụ nền như cập nhật trạng thái và phát sự kiện.
- `orders-db`: lưu dữ liệu đơn hàng.
- `orders-http`: hợp đồng HTTP mà hệ thống công bố cho consumer.

Các trường chính của System:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.owner` | Có | User hoặc Group chịu trách nhiệm về system. |
| `spec.domain` | Không | Domain mà system thuộc về. |
| `spec.type` | Không | Phân loại system theo quy ước tổ chức, ví dụ `product`, `service`, `feature-set`. |

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: order-management
  description: Hệ thống quản lý vòng đời đơn hàng
spec:
  owner: group:default/team-orders
  domain: domain:default/commerce
  type: service
```

Component, API và Resource có thể tham chiếu System thông qua `spec.system`. System cung cấp góc nhìn tổng thể: người dùng thấy những thành phần chính, tài nguyên và API thuộc hệ thống, trong khi nhóm sở hữu vẫn có thể thay đổi chi tiết triển khai bên trong.

### 7.1. System không đồng nghĩa với một service

Một backend service có thể chỉ là một Component trong một System lớn hơn. System thường mô tả một năng lực có ích cho người tiêu dùng hoặc một nhóm phần mềm hợp tác. Nếu đặt tên System trùng với một component đơn lẻ mà không có lý do, ranh giới giữa hai mức mô hình sẽ trở nên khó hiểu.

System cũng không phải một deployment, cluster hoặc repository. Nó là khái niệm tổ chức tài sản phần mềm trong Catalog. Việc triển khai và trạng thái vận hành thực tế cần được liên kết qua công cụ hoặc plugin phù hợp.

## 8. Domain — nhóm các system theo ngữ cảnh nghiệp vụ

**Domain** nhóm các system có chung ngôn ngữ, mô hình nghiệp vụ, mục đích, chỉ số hoặc tài liệu. Khái niệm này gần với *bounded context* trong Domain-Driven Design: một phạm vi mà thuật ngữ và mô hình nghiệp vụ có ý nghĩa nhất quán.

Ví dụ Domain `commerce` có thể bao gồm:

- `order-management`: quản lý vòng đời đơn hàng.
- `payment-processing`: xử lý thanh toán.
- `catalog-management`: quản lý danh mục sản phẩm.
- `fulfillment`: xử lý kho và giao hàng.

Các trường chính:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.owner` | Có | User hoặc Group chịu trách nhiệm về domain. |
| `spec.subdomainOf` | Không | Domain cha nếu đây là một domain con. |
| `spec.type` | Không | Loại domain theo taxonomy của tổ chức, ví dụ `product-area`, `product-group`, `bundle`. |

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Các năng lực nghiệp vụ thương mại điện tử
spec:
  owner: group:default/commerce-platform
  type: product-area
```

Một domain lớn có thể chia thành domain con. Ví dụ `digital-commerce` là domain cha của `checkout` và `fulfillment`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: fulfillment
  description: Năng lực xử lý kho và giao hàng
spec:
  owner: group:default/fulfillment-team
  subdomainOf: domain:default/digital-commerce
```

System tham chiếu Domain bằng `spec.domain`; Domain con tham chiếu Domain cha bằng `spec.subdomainOf`. Domain giúp tổ chức hiểu các hệ thống theo mục tiêu kinh doanh, không phải theo công nghệ hay cấu trúc repository.

## 9. Quan hệ giữa các entity

Catalog không chỉ là danh sách các entity độc lập. Những trường tham chiếu trong `spec` cho phép Backstage tạo các quan hệ có hướng và quan hệ nghịch đảo tương ứng.

| Trường nguồn | Quan hệ được tạo | Ý nghĩa |
| --- | --- | --- |
| `spec.owner` | `ownedBy` / `ownerOf` | Entity được sở hữu bởi User hoặc Group. |
| `spec.providesApis` | `providesApi` / `apiProvidedBy` | Component cung cấp API. |
| `spec.consumesApis` | `consumesApi` / `apiConsumedBy` | Component sử dụng API. |
| `spec.dependsOn` | `dependsOn` / `dependencyOf` | Component hoặc Resource phụ thuộc vào Component/Resource khác. |
| `spec.system` | `partOf` / `hasPart` | Component, API hoặc Resource thuộc System. |
| `spec.domain` | `partOf` / `hasPart` | System thuộc Domain. |
| `spec.subdomainOf` | `partOf` / `hasPart` | Domain thuộc Domain cha. |

Ví dụ, nếu `orders-api` có `providesApis: [orders-http]`, Catalog tạo quan hệ `providesApi` từ Component tới API và quan hệ nghịch đảo `apiProvidedBy` từ API tới Component. Nếu `checkout-web` khai báo `consumesApis: [orders-http]`, quan hệ tương ứng là `consumesApi` và `apiConsumedBy`.

```mermaid
flowchart LR
    WEB[checkout-web] -->|consumesApi| API[orders-http]
    API -->|apiProvidedBy| SVC[orders-api]
    SVC -->|dependsOn| DB[orders-db]
    SVC -->|partOf| SYS[order-management]
    DB -->|partOf| SYS
    SYS -->|partOf| DOM[commerce]
```

Quan hệ thường có thể được khai báo từ một phía; Catalog tạo quan hệ nghịch đảo tương ứng khi xử lý entity. Trường `relations` là dữ liệu đầu ra do Catalog tính toán và trả về, **không phải trường người viết thêm vào descriptor YAML**.

### 9.1. Phân biệt `providesApis`, `consumesApis` và `dependsOn`

- Dùng `providesApis` khi component công bố một API mà consumer có thể gọi hoặc sử dụng.
- Dùng `consumesApis` khi component phụ thuộc vào hợp đồng API do component khác cung cấp.
- Dùng `dependsOn` khi cần mô tả sự phụ thuộc tổng quát tới một component hoặc resource, chẳng hạn service cần database để hoạt động.

Một component vừa có thể tiêu thụ API, vừa phụ thuộc trực tiếp vào Resource. `consumesApis` mô tả ranh giới hợp đồng; `dependsOn` mô tả sự phụ thuộc giữa các tài sản. Không nên dùng hai trường thay thế nhau tùy tiện.

### 9.2. Ownership không phải authorization

`spec.owner` xác định đầu mối chịu trách nhiệm và giúp người xem Catalog biết liên hệ với ai. Quan hệ này phục vụ việc hiển thị ownership và tổ chức thông tin. Nó **không tự động cấp quyền** sửa repository, truy cập database, chạy pipeline hoặc triển khai production. Những quyền đó cần được cấu hình và thực thi qua hệ thống danh tính, Backstage permission framework và các hệ thống đích.

## 10. Ví dụ tổng hợp: mô hình hóa hệ thống Order Management

Giả sử tổ chức thương mại điện tử có Domain `commerce`. Trong Domain đó, System `order-management` chứa hai Component là `orders-api` và `order-worker`, một Resource `orders-db` và một API `orders-http`. Một Component khác là `checkout-web` tiêu thụ API này.

### 10.1. Domain

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Phạm vi nghiệp vụ thương mại điện tử
spec:
  owner: group:default/commerce-platform
  type: product-area
```

### 10.2. System

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: order-management
  description: Quản lý đơn hàng từ lúc tạo đến khi hoàn tất
spec:
  owner: group:default/team-orders
  domain: domain:default/commerce
  type: service
```

### 10.3. Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  description: PostgreSQL database lưu dữ liệu đơn hàng
spec:
  type: database
  owner: group:default/team-orders
  system: system:default/order-management
```

### 10.4. API

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: orders-http
  description: HTTP API cho thao tác với đơn hàng
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-orders
  system: system:default/order-management
  definition: |
    openapi: 3.0.0
    info:
      title: Orders API
      version: 1.0.0
    servers:
      - url: https://orders.example.internal/api
    paths:
      /orders:
        get:
          summary: Liệt kê đơn hàng
          responses:
            '200':
              description: Thành công
```

### 10.5. Component cung cấp API

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Backend xử lý nghiệp vụ đơn hàng
  tags:
    - java
    - spring-boot
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
  system: system:default/order-management
  providesApis:
    - api:default/orders-http
  dependsOn:
    - resource:default/orders-db
```

### 10.6. Component tiêu thụ API

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-web
  description: Giao diện checkout sử dụng dịch vụ đơn hàng
spec:
  type: website
  lifecycle: production
  owner: group:default/team-checkout
  consumesApis:
    - api:default/orders-http
```

Trong ví dụ này, `checkout-web` có thể thuộc một System checkout riêng hoặc chưa gán `spec.system` nếu Catalog chưa mô hình hóa system đó. Không nên tự gán `checkout-web` vào `order-management` chỉ vì nó gọi API của hệ thống này; quan hệ tiêu thụ API đã thể hiện sự kết nối giữa hai phần mềm.

**Điều kiện để ví dụ hợp lệ:** các Group như `commerce-platform`, `team-orders`, `team-checkout` phải tồn tại trong Catalog; các entity được tham chiếu như `commerce`, `order-management`, `orders-http`, `orders-db` cũng phải được đăng ký. Các tệp YAML có thể được lưu riêng trong repository và được Catalog ingest qua các location đã cấu hình.

## 11. Cách chọn kind khi mô hình hóa một hệ thống thực tế

Hãy đi theo thứ tự từ phần mềm cụ thể đến phạm vi rộng hơn:

1. Liệt kê các đơn vị phần mềm có owner, mã nguồn hoặc vòng đời triển khai riêng; tạo Component cho từng đơn vị cần được quản lý.
2. Xác định hợp đồng mà mỗi Component cung cấp hoặc sử dụng; tạo API riêng khi hợp đồng đó cần được khám phá, mô tả hoặc tái sử dụng.
3. Xác định các tài nguyên hạ tầng có ý nghĩa với vận hành và phụ thuộc; tạo Resource cho database, bucket, queue hoặc tài sản tương tự.
4. Gom các Component và Resource cùng phối hợp thành một năng lực kỹ thuật; tạo System khi việc nhóm này giúp người dùng hiểu phạm vi phần mềm.
5. Gom các System chia sẻ cùng ngữ cảnh nghiệp vụ thành Domain; chỉ tạo hierarchy Domain khi có ranh giới và quan hệ cha-con có ý nghĩa.
6. Khai báo owner và quan hệ bằng entity reference; kiểm tra tất cả tham chiếu đều trỏ tới entity thực có trong Catalog.

### 11.1. Không mô hình hóa quá mức

Không cần tạo System cho mọi Component, Domain cho mọi System hoặc Resource cho mọi instance hạ tầng. Hãy bắt đầu với các đối tượng quan trọng nhất cho việc tìm kiếm, ownership và phân tích phụ thuộc. Sau đó mở rộng khi có nhu cầu thực tế.

Một Catalog quá chi tiết nhưng thiếu owner và quan hệ đáng tin cậy sẽ khó sử dụng hơn Catalog nhỏ nhưng phản ánh đúng tài sản cốt lõi. Nhóm nền tảng nên thống nhất taxonomy với nhóm ứng dụng và người quản trị trước khi nhân rộng quy mô.

## 12. Sai lầm thường gặp

1. **Dùng Component cho API.** Điều này trộn phần mềm triển khai với hợp đồng giao tiếp, khiến consumer khó tìm hiểu interface độc lập.
2. **Dùng Resource cho một backend service.** Service có mã nguồn và logic phần mềm thường là Component; database hoặc hạ tầng phục vụ service thường là Resource.
3. **Coi System là môi trường hoặc repository.** System là nhóm các tài sản phần mềm hợp tác, không phải một cluster, namespace Kubernetes hay Git repository.
4. **Coi Domain là một team.** Domain biểu diễn phạm vi nghiệp vụ; team thường được mô tả bằng entity `Group`. Một Domain có thể do một Group sở hữu và chứa nhiều System.
5. **Bỏ qua API definition.** API entity cần `spec.definition` theo định dạng đã khai báo; chỉ có tên API và URL không đủ để mô tả hợp đồng máy đọc được.
6. **Khai báo owner nhưng không có Group/User tương ứng.** Entity reference cần trỏ tới thực thể có trong Catalog; tên nhóm viết tùy ý sẽ làm ownership không đáng tin cậy.
7. **Dùng `spec.owner` như quyền RBAC.** Ownership giúp tìm đầu mối chịu trách nhiệm; quyền thực thi phải được quản lý riêng.
8. **Khai báo `relations` trong YAML.** Relations là dữ liệu Catalog tính toán từ các trường `spec` và trả về khi đọc entity; không ghi chúng như dữ liệu đầu vào.
9. **Nhầm `dependsOn` với `consumesApis`.** API consumption mô tả hợp đồng được sử dụng; dependency mô tả quan hệ phụ thuộc tổng quát giữa Component/Resource.
10. **Tạo Domain/System chỉ để lấp sơ đồ.** Entity cấp cao nên phản ánh cấu trúc kỹ thuật hoặc nghiệp vụ có ý nghĩa; không nên tạo nhóm giả khiến người dùng hiểu sai ranh giới.

## 13. Checklist kiểm tra Catalog

**Component**

- [ ] `spec.type`, `spec.lifecycle`, `spec.owner` đã được khai báo.
- [ ] Component đại diện cho một đơn vị phần mềm có ý nghĩa với đội ngũ.
- [ ] `spec.system`, `providesApis`, `consumesApis`, `dependsOn` phản ánh quan hệ thực tế nếu cần.

**API**

- [ ] `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.definition` đầy đủ.
- [ ] Definition dùng đúng định dạng OpenAPI, AsyncAPI, GraphQL hoặc gRPC.
- [ ] Hợp đồng và server/base URL được mô tả chính xác.

**Resource**

- [ ] `spec.type` và `spec.owner` đã được khai báo.
- [ ] Resource có `spec.system` nếu thuộc một System đã được mô hình hóa.
- [ ] Dependencies thể hiện tài nguyên cần thiết cho vận hành.

**System và Domain**

- [ ] System có owner và được gán Domain nếu phù hợp.
- [ ] Domain có owner và có thể phân cấp bằng `subdomainOf` khi thực sự cần.
- [ ] Ranh giới System phản ánh nhóm phần mềm hợp tác; ranh giới Domain phản ánh phạm vi nghiệp vụ.

**Toàn bộ mô hình**

- [ ] Tất cả entity reference trỏ tới entity tồn tại và dùng đúng kind/namespace.
- [ ] Quan hệ được khai báo ở đúng đầu nguồn và có ý nghĩa.
- [ ] Metadata không chứa secret hoặc thông tin nhạy cảm không cần thiết.
- [ ] Owner và mô tả được cập nhật khi chuyển giao hoặc thay đổi vòng đời.

## 14. Bài tập tự kiểm tra

**Tình huống 1:** Nhóm phát triển có một ứng dụng web `checkout-web`, một API HTTP `checkout-api` và một PostgreSQL database `checkout-db`. Hãy chọn kind cho từng đối tượng.

Đáp án: `checkout-web` là Component; `checkout-api` là API; `checkout-db` là Resource. Nếu cả ba cùng tham gia năng lực checkout, có thể tạo System `checkout` và gán `spec.system` phù hợp cho các entity.

**Tình huống 2:** `orders-api` cung cấp HTTP API cho `checkout-web`. Nên khai báo quan hệ ở đâu?

Đáp án: Tạo API entity `orders-http`; trong `orders-api` khai báo `spec.providesApis`; trong `checkout-web` khai báo `spec.consumesApis`. Catalog tạo quan hệ hai chiều tương ứng.

**Tình huống 3:** Một tổ chức có System `order-management`, `payment-processing` và `fulfillment`, cùng phục vụ thương mại điện tử. Nên dùng kind nào để gom ba System này?

Đáp án: Tạo Domain `commerce`, sau đó khai báo `spec.domain: domain:default/commerce` trong từng System.

**Tình huống 4:** Nhóm `team-orders` là owner của `orders-api`. Việc đặt `spec.owner: group:default/team-orders` có tự cấp quyền deploy production cho thành viên nhóm không?

Đáp án: Không. Đây là metadata ownership của Catalog. Quyền deploy cần được cấu hình trong hệ thống CI/CD, cloud và cơ chế authorization liên quan.

## Tài liệu tham khảo

- [Backstage — System Model](https://backstage.io/docs/features/software-catalog/system-model/): ý nghĩa của Component, API, Resource, System và Domain.
- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc entity YAML và các trường được hỗ trợ cho từng kind.
- [Backstage — Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/): ý nghĩa và chiều của các quan hệ `ownedBy`, `providesApi`, `consumesApi`, `dependsOn`, `partOf`.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): cách đăng ký, tìm kiếm và sử dụng entity trong Catalog.

## Kết luận

Năm kind tạo nên ngôn ngữ chung để mô tả tài sản kỹ thuật và phạm vi nghiệp vụ trong Backstage: **Component** là đơn vị phần mềm, **API** là hợp đồng giao tiếp, **Resource** là hạ tầng, **System** nhóm các tài sản cùng thực hiện chức năng, còn **Domain** nhóm các System theo bounded context. Khi khai báo đúng kind, owner và quan hệ, Software Catalog của DEVOPS_BACKSTAGE trở thành bản đồ có thể tra cứu về phần mềm, API, hạ tầng và trách nhiệm vận hành của tổ chức.
