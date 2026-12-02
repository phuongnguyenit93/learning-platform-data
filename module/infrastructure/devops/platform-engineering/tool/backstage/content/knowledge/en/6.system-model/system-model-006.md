# Biểu diễn API được cung cấp hoặc được sử dụng

## 1. API trong mô hình hệ thống của Backstage

Trong module **DEVOPS_BACKSTAGE**, Software Catalog mô tả các phần mềm, nhóm sở hữu, hệ thống và quan hệ giữa chúng để lập trình viên có thể khám phá kiến trúc từ một developer portal. Một hệ thống có thể gồm nhiều service; các service giao tiếp qua REST, GraphQL, gRPC hoặc message/event. Nếu Catalog chỉ ghi nhận tên repository và owner, người đọc vẫn chưa biết service nào cung cấp contract nào và service nào phụ thuộc vào contract đó.

Backstage biểu diễn giao diện phần mềm bằng entity có **kind `API`**. Một API entity mô tả hợp đồng giao tiếp, định dạng và thông tin sở hữu/vòng đời của API. Component hoặc System có thể khai báo những API mà nó cung cấp và những API mà nó sử dụng. Catalog từ đó tạo các quan hệ để người dùng nhìn được đường đi giữa implementation và contract.

Ba khái niệm cần tách biệt:

- **API entity:** mô tả contract và metadata của giao diện, ví dụ OpenAPI, AsyncAPI, GraphQL hoặc gRPC.
- **Component entity:** mô tả một đơn vị phần mềm như backend service, website hoặc library.
- **Quan hệ provides/consumes:** chỉ ra component hoặc system nào cung cấp hay phụ thuộc vào API entity nào.

API entity không phải một service runtime, API gateway hoặc endpoint proxy. Nó giúp Catalog lưu trữ và hiển thị hợp đồng cùng mối quan hệ; việc thực thi request vẫn do ứng dụng, gateway hoặc hạ tầng thực tế đảm nhiệm.

## 2. API entity mô tả hợp đồng như thế nào?

Một API entity sử dụng `apiVersion: backstage.io/v1alpha1` và `kind: API`. Các trường cốt lõi nằm trong `spec`:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `spec.type` | Có | Định dạng của API definition, ví dụ `openapi`, `asyncapi`, `graphql`, `grpc` |
| `spec.lifecycle` | Có | Trạng thái vòng đời, ví dụ `experimental`, `production`, `deprecated` |
| `spec.owner` | Có | EntityRef của nhóm/người chịu trách nhiệm về API |
| `spec.system` | Không | System mà API thuộc về |
| `spec.definition` | Có | Nội dung contract theo định dạng được chỉ ra bởi `spec.type` |

Ví dụ API OpenAPI:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
  namespace: payments
  description: Contract cho các thao tác thanh toán
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  system: system:payments/payment-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payment API
      version: 1.0.0
      description: API tạo và tra cứu giao dịch thanh toán
    servers:
      - url: https://api.example.com/payments
    paths:
      /transactions:
        post:
          summary: Tạo giao dịch thanh toán
          responses:
            '201':
              description: Giao dịch đã được tạo
            '400':
              description: Dữ liệu yêu cầu không hợp lệ
      /transactions/{transactionId}:
        get:
          summary: Tra cứu giao dịch
          parameters:
            - name: transactionId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Thông tin giao dịch
            '404':
              description: Không tìm thấy giao dịch
~~~

Trong ví dụ:

- `metadata.name` và `metadata.namespace` xác định API entity trong Catalog.
- `spec.type: openapi` cho biết `definition` là hợp đồng OpenAPI.
- `spec.lifecycle` cho biết API đã được đưa vào production.
- `spec.owner` chỉ rõ nhóm chịu trách nhiệm; `spec.system` đặt API vào system thanh toán.
- `spec.definition` chứa mô tả endpoint, method, request/response và server base URL.

Với OpenAPI 3.x, base URL thường được mô tả trong `servers`; với Swagger/OpenAPI 2.0, dùng `host`, `basePath` và `schemes`. Với AsyncAPI, khai báo server theo cấu trúc của AsyncAPI. Một contract thiếu địa chỉ server có thể khiến một số giao diện hoặc công cụ hiển thị fallback sang base URL của Backstage, do đó cần khai báo endpoint phù hợp với API thật.

### 2.1. Các kiểu API thường gặp

| `spec.type` | Contract mô tả | Ví dụ sử dụng |
| --- | --- | --- |
| `openapi` | HTTP API theo OpenAPI 2/3 | REST service |
| `asyncapi` | Giao tiếp bất đồng bộ theo AsyncAPI | Kafka, AMQP, event-driven API |
| `graphql` | GraphQL schema | GraphQL server |
| `grpc` | Protocol Buffers dùng với gRPC | Service-to-service RPC |

Catalog chấp nhận giá trị type dạng chuỗi, nên tổ chức có thể thiết lập taxonomy riêng. Tuy nhiên, giao diện và plugin chỉ có thể cung cấp cách hiển thị/chức năng đặc thù khi chúng hiểu định dạng đó. Nên thống nhất các type chuẩn trong tổ chức để tránh cùng một loại contract bị ghi thành nhiều tên khác nhau.

### 2.2. Đưa definition từ file riêng vào Catalog

Không nhất thiết phải nhúng toàn bộ OpenAPI hoặc AsyncAPI vào `catalog-info.yaml`. Descriptor hỗ trợ placeholder `$text`, `$json` và `$yaml`. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
  namespace: payments
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-payments
  definition:
    $text: ./spec/openapi.yaml
~~~

Trong cấu trúc repository:

~~~text
payment-service/
├── catalog-info.yaml
└── spec/
    └── openapi.yaml
~~~

Đường dẫn tương đối được giải quyết từ vị trí của `catalog-info.yaml` chứa placeholder. Cách này giúp contract được review, version hóa và quản lý cùng mã nguồn. Nếu lấy definition từ host bên ngoài các integration thông thường, backend có thể cần khai báo host/path trong `backend.reading.allow`; chỉ cho phép các nguồn thật sự tin cậy để hạn chế backend đọc nội dung tùy ý.

## 3. Component khai báo API được cung cấp

Trong descriptor của Component, trường `spec.providesApis` là một mảng EntityRef trỏ tới các API entity mà component cung cấp.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: payments
  description: Backend service xử lý giao dịch thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: system:payments/payment-platform
  providesApis:
    - payment-api
    - api:shared/refund-api
~~~

Ở đây:

- `payment-service` là implementation component.
- `payment-api` là API entity cùng namespace `payments`; field `providesApis` mặc định kind là `API` và namespace là namespace của component.
- `api:shared/refund-api` tham chiếu API entity có namespace `shared`.

Khai báo `providesApis` không chứa contract OpenAPI. Nó chỉ liên kết Component với API entity; nội dung contract nằm trong `spec.definition` của API entity.

### 3.1. Quan hệ được tạo trong Catalog

Khi Catalog xử lý entity, quan hệ phổ biến được tạo từ `spec.providesApis` là:

- `providesApi`: từ Component tới API.
- `apiProvidedBy`: chiều ngược lại từ API tới Component.

~~~mermaid
flowchart LR
    C["Component<br/>payment-service"] -- "providesApi" --> A["API<br/>payment-api"]
    A -- "apiProvidedBy" --> C
~~~

Các quan hệ này giúp người xem trang Component biết service đang expose contract nào; từ trang API, người dùng cũng có thể tìm ra implementation cung cấp API đó.

## 4. Component khai báo API được sử dụng

Trường `spec.consumesApis` là mảng EntityRef trỏ tới những API entity mà Component sử dụng. Đây là cách biểu diễn phụ thuộc qua contract thay vì chỉ ghi tên một service hoặc repository.

Ví dụ Checkout service sử dụng Payment API và Customer API:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  namespace: storefront
  description: Điều phối quy trình checkout
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  system: system:storefront/commerce-platform
  consumesApis:
    - api:payments/payment-api
    - api:shared/customer-api
~~~

Catalog tạo các quan hệ phổ biến:

- `consumesApi`: từ Component tiêu thụ tới API.
- `apiConsumedBy`: chiều ngược lại từ API tới Component sử dụng.

~~~mermaid
flowchart LR
    C["Component<br/>checkout-service"] -- "consumesApi" --> A["API<br/>payment-api"]
    A -- "apiConsumedBy" --> C
~~~

Từ góc nhìn của API entity, quan hệ `apiConsumedBy` cho biết những component nào đang phụ thuộc vào contract. Điều này hữu ích khi chuẩn bị thay đổi breaking change hoặc ngừng một API: đội sở hữu có thể tìm ra các consumer để thông báo, phối hợp migration và lên kế hoạch deprecation.

## 5. Kết hợp providesApis và consumesApis trong một hệ thống

Giả sử nền tảng thương mại có:

- `payment-service` cung cấp Payment API.
- `checkout-service` sử dụng Payment API.
- `refund-service` cũng sử dụng Payment API và cung cấp Refund API.
- `customer-service` cung cấp Customer API.

Các descriptor có thể tạo thành mô hình:

~~~mermaid
flowchart LR
    PS["payment-service"] -- "providesApi" --> PA["Payment API"]
    CS["checkout-service"] -- "consumesApi" --> PA
    RS["refund-service"] -- "consumesApi" --> PA
    RS -- "providesApi" --> RA["Refund API"]
    CS -- "consumesApi" --> CA["Customer API"]
    CU["customer-service"] -- "providesApi" --> CA
~~~

Mô hình này tách ba câu hỏi:

1. **Contract nào tồn tại?** Xem API entity và `spec.definition`.
2. **Ai cung cấp contract?** Xem Component/System khai báo `spec.providesApis`, hoặc quan hệ `apiProvidedBy` từ API.
3. **Ai đang phụ thuộc vào contract?** Xem `spec.consumesApis`, hoặc quan hệ `apiConsumedBy` từ API.

Đồ thị quan hệ trong Catalog không chứng minh request thực tế đang thành công, cũng không thay thế service mesh, tracing hoặc runtime dependency monitoring. Nó phản ánh metadata mà các nhóm khai báo và Catalog đã xử lý.

## 6. Phân biệt quan hệ API với dependsOn

`spec.dependsOn` là quan hệ phụ thuộc tổng quát giữa các entity; `spec.providesApis` và `spec.consumesApis` mô tả cụ thể việc cung cấp/sử dụng một API contract.

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `providesApis` | Component/System expose API entity | payment-service cung cấp payment-api |
| `consumesApis` | Component/System sử dụng API entity | checkout-service gọi payment-api |
| `dependsOn` | Phụ thuộc tổng quát vào Component, Resource hoặc entity khác | payment-service phụ thuộc payment-db |

Nếu một service gọi API của service khác, `consumesApis` diễn tả chính xác mối quan hệ contract. Nếu service cần database, queue hoặc resource hạ tầng, `dependsOn` phù hợp hơn. Hai loại quan hệ có thể cùng xuất hiện trên một Component vì chúng mô tả những khía cạnh khác nhau.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  namespace: storefront
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  consumesApis:
    - api:payments/payment-api
  dependsOn:
    - resource:storefront/checkout-db
    - resource:storefront/order-queue
~~~

## 7. Namespace mặc định và EntityRef trong các trường API

Các trường `providesApis` và `consumesApis` nhận EntityRef. Theo quy tắc của descriptor:

| Field | Kind mặc định | Namespace mặc định |
| --- | --- | --- |
| `spec.providesApis` | `API` | Namespace của Component/System khai báo |
| `spec.consumesApis` | `API` | Namespace của Component/System khai báo |
| `spec.owner` | `Group` hoặc `User` | `default` |
| `spec.system` | `System` | Namespace của entity khai báo |

Ví dụ Component thuộc namespace `storefront`:

~~~yaml
spec:
  providesApis:
    - checkout-api
  consumesApis:
    - payments/payment-api
    - api:shared/customer-api
~~~

Các reference trên được hiểu như sau:

| Chuỗi | EntityRef đầy đủ |
| --- | --- |
| `checkout-api` | `api:storefront/checkout-api` |
| `payments/payment-api` | `api:payments/payment-api` |
| `api:shared/customer-api` | `api:shared/customer-api` |

Trong descriptor của API entity, `spec.owner` có namespace mặc định là `default`, trong khi `spec.system` có namespace mặc định theo namespace của API. Khi viết tài liệu hoặc tích hợp nhiều namespace, nên dùng EntityRef đầy đủ để người đọc không phải suy ra ngữ cảnh.

## 8. API entity có vòng đời riêng

API contract có vòng đời và owner riêng, tương tự Component. Ví dụ:

| Lifecycle | Ý nghĩa thực tế |
| --- | --- |
| `experimental` | API đang thử nghiệm, contract có thể thay đổi và chưa có cam kết ổn định |
| `production` | API được duy trì và dùng trong môi trường production |
| `deprecated` | API đang ở giai đoạn loại bỏ, consumer cần kế hoạch chuyển đổi |

Khi API chuyển sang `deprecated`, nhóm owner nên cập nhật tài liệu migration, chỉ ra API thay thế nếu có và rà soát các consumer đang được Catalog ghi nhận qua `apiConsumedBy`. Việc thay lifecycle trong Catalog không tự chặn traffic hoặc tự migrate client; các thay đổi runtime cần được triển khai trong service/gateway và thông báo tới consumer.

Một API entity có thể được duy trì độc lập với Component triển khai. Điều này hữu ích khi contract được chia sẻ bởi nhiều implementation, khi API có vòng đời dài hơn một service cụ thể, hoặc khi muốn theo dõi contract qua quá trình thay thế backend.

## 9. Đưa API vào Catalog và xác minh quan hệ

Một luồng triển khai thường gồm:

1. Tạo descriptor cho API entity, có `spec.type`, `spec.lifecycle`, `spec.owner` và `spec.definition`.
2. Đăng ký API descriptor hoặc để Catalog provider phát hiện từ nguồn Git đã cấu hình.
3. Cập nhật descriptor của Component cung cấp API với `spec.providesApis`.
4. Cập nhật descriptor của Component sử dụng API với `spec.consumesApis`.
5. Chờ Catalog ingest, process và stitch các entity/relations.
6. Mở trang API và Component trong portal để kiểm tra định nghĩa và quan hệ hai chiều.

Ví dụ cấu trúc repository:

~~~text
payment-service/
├── catalog-info.yaml
├── api/
│   ├── catalog-info.yaml
│   └── openapi.yaml
└── src/
~~~

Trong đó `catalog-info.yaml` của component khai báo `providesApis`; file trong `api/` mô tả API entity và tham chiếu `openapi.yaml`. Nếu dùng nhiều descriptor, hãy bảo đảm Catalog location hoặc provider phát hiện tất cả file cần thiết.

### 9.1. Kiểm tra trong giao diện

Trang API entity nên cho biết:

- Tên và mô tả contract.
- Định dạng API và lifecycle.
- Owner và system.
- Nội dung contract nếu UI có plugin/viewer phù hợp.
- Component/System cung cấp API.
- Component/System tiêu thụ API.

Trang Component nên hiển thị các API được cung cấp và sử dụng cùng những quan hệ liên quan. Giao diện cụ thể phụ thuộc frontend plugin và phiên bản Backstage.

### 9.2. Kiểm tra bằng Catalog API

Catalog API trả về entity sau khi ingest, processing và stitching. Có thể truy vấn entity theo filter hoặc lấy một tập EntityRef đã biết bằng endpoint batch:

~~~http
POST /api/catalog/entities/by-refs
Content-Type: application/json

{
  "entityRefs": [
    "api:payments/payment-api",
    "component:payments/payment-service",
    "component:storefront/checkout-service"
  ],
  "fields": [
    "kind",
    "metadata.name",
    "metadata.namespace",
    "spec",
    "relations"
  ]
}
~~~

Trong response, kiểm tra:

- API entity có `spec.definition` và `spec.type` như mong muốn.
- Component cung cấp có relation `providesApi` tới API.
- Component tiêu thụ có relation `consumesApi` tới API.
- API có các relation ngược `apiProvidedBy` và `apiConsumedBy`.

Catalog API thường nằm tại `{backend.baseUrl}/api/catalog`, nhưng URL thực tế phụ thuộc cấu hình reverse proxy và backend. Một số endpoint yêu cầu Backstage bearer token; chỉ sử dụng token phù hợp và không ghi token vào log.

### 9.3. Kiểm tra descriptor và contract

Endpoint `POST /validate-entity` của Catalog có thể kiểm tra entity có phù hợp schema hay không. Kiểm tra schema không thay thế việc validate OpenAPI/AsyncAPI theo đặc tả tương ứng, cũng không xác minh endpoint runtime đang hoạt động. Nên có bước kiểm tra contract độc lập trong pipeline của repository.

## 10. Lỗi thường gặp khi biểu diễn API

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Component không hiện API được cung cấp | API EntityRef sai hoặc `providesApis` chưa được khai báo | Kiểm tra kind, namespace, name và Catalog location của API |
| API không hiện consumer | Component thiếu `consumesApis` hoặc tham chiếu sai namespace | Kiểm tra descriptor của từng consumer và quan hệ sau khi Catalog stitch |
| API entity không hợp lệ | Thiếu `spec.type`, `lifecycle`, `owner` hoặc `definition` | Bổ sung trường bắt buộc theo API kind |
| Viewer không hiển thị OpenAPI | `spec.type` sai, definition không phải OpenAPI hợp lệ hoặc viewer không được cài | Kiểm tra schema, contract và plugin UI |
| Link API mở sai host | OpenAPI thiếu `servers` hoặc Swagger 2 thiếu host/basePath/schemes | Khai báo base URL chính xác trong definition |
| API definition không được nạp từ file | Đường dẫn tương đối sai hoặc backend không được phép đọc host ngoài | Kiểm tra vị trí descriptor và `backend.reading.allow` |
| Có API trùng tên | Namespace hoặc kind không được chỉ rõ | Dùng EntityRef đầy đủ |
| Consumer vẫn gọi API đã deprecated | Lifecycle chỉ là metadata Catalog | Phối hợp migration ở code, gateway và quy trình release |
| Quan hệ Catalog không phản ánh runtime | Metadata khai báo đã cũ hoặc chỉ mô tả dependency logic | Đồng bộ owner/descriptor và dùng monitoring/tracing cho trạng thái runtime |

## 11. Nguyên tắc mô hình hóa API cho DEVOPS_BACKSTAGE

1. **Một contract có một API entity rõ ràng:** giữ tên, namespace và owner ổn định để consumer tham chiếu.
2. **Tách contract khỏi implementation:** API entity mô tả giao diện; Component mô tả phần mềm triển khai giao diện.
3. **Dùng providesApis ở phía cung cấp:** component hoặc system khai báo API mà nó expose.
4. **Dùng consumesApis ở phía sử dụng:** consumer khai báo contract mà nó phụ thuộc.
5. **Dùng EntityRef đầy đủ khi namespace khác nhau:** tránh phụ thuộc vào default namespace của field.
6. **Quản lý definition như code:** version hóa OpenAPI/AsyncAPI/GraphQL/Protobuf và review thay đổi cùng repository.
7. **Đặt owner và lifecycle có ý nghĩa:** consumer biết liên hệ ai và API đang ở giai đoạn nào.
8. **Phân biệt metadata với runtime truth:** quan hệ Catalog giúp khám phá nhưng không chứng minh request thành công.
9. **Theo dõi consumer trước breaking change:** dùng quan hệ `apiConsumedBy` để lập kế hoạch migration.
10. **Không dùng owner thay authorization:** quyền gọi API vẫn được thực thi tại gateway/service và hệ thống xác thực.

## 12. Bài thực hành định hướng

Thiết kế mô hình API cho một hệ thống thương mại gồm `payment-service`, `checkout-service`, `refund-service` và `customer-service`:

1. Tạo API entity `payment-api` với OpenAPI definition có endpoint tạo và tra cứu giao dịch.
2. Tạo API entity `customer-api` trong namespace `shared`.
3. Khai báo `payment-service.spec.providesApis` tham chiếu tới `payment-api`.
4. Khai báo `checkout-service.spec.consumesApis` tham chiếu tới `payment-api` và `customer-api`.
5. Khai báo `refund-service` tiêu thụ Payment API và cung cấp Refund API.
6. Dùng `dependsOn` cho database hoặc queue để phân biệt dependency hạ tầng với API contract.
7. Nạp các descriptor vào Catalog và kiểm tra quan hệ hai chiều ở trang API/Component.
8. Đặt Payment API thành `deprecated`, xác định consumer và viết kế hoạch chuyển sang API thay thế.

**Kết quả mong đợi:** người học có thể thiết kế API entity, liên kết Component/System với API bằng `providesApis` và `consumesApis`, đọc đồ thị quan hệ của Catalog và phân biệt mô hình contract với trạng thái vận hành thực tế.

## Tài liệu tham khảo

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage – Entity References](https://backstage.io/docs/features/software-catalog/references/)
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage – Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
