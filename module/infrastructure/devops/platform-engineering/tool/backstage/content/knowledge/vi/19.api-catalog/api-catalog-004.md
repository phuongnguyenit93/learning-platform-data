# Liên kết Component cung cấp và Component sử dụng API

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Component triển khai API với API entity mô tả hợp đồng giao tiếp.
2. Khai báo API entity trong Software Catalog bằng `kind: API`, `spec.type` và `spec.definition`.
3. Dùng `spec.providesApis` để mô tả Component cung cấp API.
4. Dùng `spec.consumesApis` để mô tả Component sử dụng API.
5. Giải thích các relation do Catalog tạo ra: `providesApi`, `apiProvidedBy`, `consumesApi` và `apiConsumedBy`.
6. Dùng entity reference đầy đủ để liên kết Component với đúng API trong namespace.
7. Kiểm tra quan hệ trong trang entity và Catalog graph, xử lý các lỗi tham chiếu thường gặp.
8. Duy trì API Catalog chính xác để developer hiểu được ai cung cấp API và Component nào phụ thuộc vào API đó.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. API Catalog bổ sung góc nhìn về hợp đồng giữa các Component. Khi provider và consumer được liên kết bằng metadata Catalog, developer có thể tìm API, xác định nhóm chịu trách nhiệm và lần theo các Component liên quan trong hệ thống.

## 1. Mô hình Component và API trong Software Catalog

Backstage mô hình hóa phần mềm bằng các entity. Hai entity quan trọng khi mô tả giao tiếp giữa service là:

- **Component:** một đơn vị phần mềm có thể phát triển, triển khai hoặc theo dõi riêng, ví dụ backend service, website hay worker.
- **API:** hợp đồng giao tiếp mà một Component có thể cung cấp cho Component khác sử dụng.

API entity mô tả giao diện và định nghĩa của API. Component entity mô tả phần mềm triển khai hoặc sử dụng giao diện đó. Vì vậy, API không thay thế Component và Component cũng không phải nơi duy nhất lưu hợp đồng API.

Ví dụ xuyên suốt bài:

- `payment-service` là Component triển khai và cung cấp API thanh toán.
- `payment-api` là API entity mô tả hợp đồng mà service công bố.
- `checkout-service` là Component gọi API thanh toán để xử lý đơn hàng.

```mermaid
flowchart LR
    PROVIDER[Component: payment-service]
    API[API: payment-api]
    CONSUMER[Component: checkout-service]
    PROVIDER -->|providesApi| API
    CONSUMER -->|consumesApi| API
```

Hai liên kết có ý nghĩa khác nhau:

- `payment-service` cung cấp API, nghĩa là Component này triển khai các endpoint được mô tả bởi `payment-api`.
- `checkout-service` tiêu thụ API, nghĩa là Component này phụ thuộc vào các endpoint của `payment-api`.

API entity là điểm chung để các Component trao đổi thông tin về hợp đồng. Catalog có thể hiển thị quan hệ từ Component tới API và quan hệ ngược từ API về các Component liên quan.

## 2. Khai báo API entity

### 2.1. Cấu trúc API descriptor

API được khai báo bằng entity có `kind: API`. Một API entity cần có `apiVersion`, `kind`, metadata và các trường mô tả API trong `spec`.

Ví dụ file `api-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payment-api
  description: API tạo và tra cứu giao dịch thanh toán
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition: |
    openapi: 3.0.3
    info:
      title: Payment API
      version: 1.0.0
      description: API phục vụ quy trình thanh toán.
    servers:
      - url: https://payments.example.com
    paths:
      /payments:
        post:
          summary: Tạo yêu cầu thanh toán
          responses:
            '201':
              description: Yêu cầu thanh toán đã được tạo
```

Các trường đáng chú ý:

| Trường | Ý nghĩa |
| --- | --- |
| `apiVersion` | Phiên bản định dạng entity của Backstage |
| `kind` | Phải là `API` |
| `metadata.name` | Tên định danh API trong namespace |
| `metadata.description` | Mô tả ngắn mục đích của API |
| `metadata.tags` | Từ khóa hỗ trợ tìm kiếm và phân loại |
| `spec.type` | Loại định nghĩa, ví dụ `openapi`, `asyncapi`, `graphql` hoặc `grpc` |
| `spec.lifecycle` | Giai đoạn vòng đời của API |
| `spec.owner` | User hoặc Group chịu trách nhiệm về API |
| `spec.definition` | Nội dung hợp đồng API theo định dạng được khai báo |

Trong API entity, `spec.type` và `spec.definition` là hai trường cốt lõi. Catalog chấp nhận giá trị type do tổ chức quy ước, nhưng nên xây dựng taxonomy thống nhất để các plugin và công cụ hiển thị biết cách xử lý định nghĩa. Ví dụ, API có type `openapi` có thể được hiển thị bằng công cụ xem OpenAPI nếu portal đã tích hợp viewer tương ứng.

### 2.2. Nội dung definition

`spec.definition` chứa hợp đồng API thực tế. Định dạng phải phù hợp với `spec.type`:

| Type | Nội dung hợp đồng thường dùng |
| --- | --- |
| `openapi` | OpenAPI 2.0 hoặc 3.x ở YAML/JSON |
| `asyncapi` | AsyncAPI mô tả channel, message và server |
| `graphql` | GraphQL schema |
| `grpc` | Định nghĩa service/protobuf theo quy ước tích hợp của tổ chức |

Với OpenAPI, nên khai báo server/base URL trong chính định nghĩa bằng `servers`. Nếu thiếu thông tin này, một số viewer có thể fallback sang base URL của Backstage, khiến ví dụ thử API không trỏ tới service thực.

Hợp đồng nên được cập nhật cùng nhịp với API thực tế. Nếu endpoint, request, response hoặc authentication thay đổi, hãy cập nhật definition và review như một thay đổi mã nguồn.

Không đưa access token, password, private key hoặc dữ liệu bí mật vào `spec.definition`. API Catalog là metadata có thể được nhiều người trong tổ chức đọc; hợp đồng chỉ nên mô tả cách giao tiếp, không chứa credential.

### 2.3. Owner của API

`spec.owner` xác định nhóm chịu trách nhiệm với hợp đồng API. Owner của API có thể trùng với owner của Component triển khai API, nhưng hai thông tin có mục đích riêng:

- Owner của Component chịu trách nhiệm về đơn vị phần mềm.
- Owner của API chịu trách nhiệm về hợp đồng và thay đổi giao diện mà consumer phụ thuộc.

Nếu nhiều nhóm cùng tham gia, hãy chọn một owner chịu trách nhiệm cuối cùng và dùng tài liệu, links hoặc quy trình nội bộ để chỉ ra các bên phối hợp.

## 3. Liên kết Component cung cấp API

Component khai báo API mà nó cung cấp trong mảng `spec.providesApis`.

Ví dụ file `catalog-info.yaml` của `payment-service`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  description: Backend service xử lý giao dịch thanh toán
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  providesApis:
    - api:default/payment-api
```

`providesApis` là mảng entity reference trỏ tới các API entity mà Component triển khai. Mỗi phần tử nên tham chiếu đến một API đã được đăng ký trong Catalog.

Trong ví dụ này, `payment-service` tuyên bố rằng nó cung cấp `api:default/payment-api`. Catalog có thể tạo relation `providesApi` từ Component tới API, đồng thời tạo relation ngược `apiProvidedBy` trên API entity.

Một Component có thể cung cấp nhiều API:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  providesApis:
    - api:default/payment-api
    - api:default/refund-api
    - api:default/payment-status-api
```

Chỉ thêm API mà Component thực sự chịu trách nhiệm triển khai. Không thêm API chỉ vì Component có thể truy cập hoặc gọi API đó; trường hợp sử dụng API thuộc `consumesApis`.

## 4. Liên kết Component sử dụng API

Component khai báo API mà nó sử dụng trong mảng `spec.consumesApis`.

Ví dụ file `catalog-info.yaml` của `checkout-service`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
  description: Service tạo đơn hàng và điều phối thanh toán
  tags:
    - checkout
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce
  consumesApis:
    - api:default/payment-api
```

`consumesApis` là mảng entity reference trỏ tới API mà Component phụ thuộc vào. Catalog tạo relation `consumesApi` từ `checkout-service` tới `payment-api` và relation ngược `apiConsumedBy` trên API entity.

Một Component có thể sử dụng nhiều API:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce
  consumesApis:
    - api:default/payment-api
    - api:default/customer-api
    - api:default/inventory-api
```

Chỉ khai báo các API mà Component thực sự tích hợp hoặc phụ thuộc. Việc một API có mặt trong `consumesApis` thể hiện thông tin kiến trúc do nhóm quản lý trong Catalog; nó không tự động cấu hình client, endpoint hay quyền truy cập trong ứng dụng.

## 5. Quan hệ được Catalog tạo ra

### 5.1. Bốn relation cần phân biệt

Catalog suy ra quan hệ từ các trường trong entity descriptor. Hai cặp relation quan trọng:

| Trường nguồn | Relation từ Component | Relation ngược trên API | Ý nghĩa |
| --- | --- | --- | --- |
| `spec.providesApis` | `providesApi` | `apiProvidedBy` | Component cung cấp API |
| `spec.consumesApis` | `consumesApi` | `apiConsumedBy` | Component sử dụng API |

Ví dụ với ba entity trong bài:

- `payment-service` có `providesApi` tới `api:default/payment-api`.
- `payment-api` có `apiProvidedBy` trỏ về `component:default/payment-service`.
- `checkout-service` có `consumesApi` tới `api:default/payment-api`.
- `payment-api` có `apiConsumedBy` trỏ về `component:default/checkout-service`.

Các relation này giúp điều hướng từ provider hoặc consumer tới API, rồi từ API tìm các Component liên quan.

### 5.2. Catalog tự sinh relation

Bạn chỉ cần khai báo `providesApis` và `consumesApis` trong `spec` của Component. Catalog processor tạo các relation theo mô hình Catalog đã biết.

Không tự thêm một field `relations` vào `catalog-info.yaml` để mô tả các liên kết này. `relations` là dữ liệu được Catalog tạo ra trong quá trình xử lý entity; nó không phải nguồn khai báo quan hệ thay cho `providesApis` hoặc `consumesApis`.

### 5.3. Component có thể vừa cung cấp vừa sử dụng API

Một service có thể đóng cả hai vai trò. Ví dụ `order-service` công bố API cho frontend và đồng thời gọi API tồn kho:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce
  providesApis:
    - api:default/order-api
  consumesApis:
    - api:default/inventory-api
```

Khi đó Catalog tạo hai loại relation độc lập. Không có mâu thuẫn khi một Component vừa có `providesApis` vừa có `consumesApis`.

Các trường quan hệ API cũng có thể được khai báo trên System trong mô hình Catalog. Bài này tập trung vào Component vì đây là cấp độ thường dùng để mô tả service trực tiếp triển khai hoặc gọi API.

## 6. Entity reference và namespace

### 6.1. Cấu trúc entity reference

Entity reference đầy đủ có dạng:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Entity | Reference |
| --- | --- |
| API thanh toán | `api:default/payment-api` |
| Component cung cấp | `component:default/payment-service` |
| Component sử dụng | `component:default/checkout-service` |
| Group sở hữu | `group:default/payments` |

Trong `providesApis` và `consumesApis`, phần tử phải trỏ tới entity kind `API`. Hãy kiểm tra cả namespace và tên entity.

### 6.2. Khi nào dùng reference rút gọn?

Backstage có thể suy ra kind và namespace mặc định trong một số trường reference. Ví dụ `payment-api` trong `providesApis` được hiểu là API cùng namespace với Component theo quy tắc mặc định của Catalog.

Dù vậy, reference đầy đủ như `api:default/payment-api` thường dễ review hơn, nhất là khi tổ chức có nhiều namespace hoặc nhiều nhóm quản lý API. Cách viết tường minh giúp giảm lỗi khi chuyển entity giữa namespace hoặc khi đọc descriptor độc lập.

Tên entity reference cần khớp với `metadata.name` và namespace thực tế của API entity. Không dùng URL endpoint làm giá trị trong `providesApis` hoặc `consumesApis`; hai trường này nhận entity reference, không nhận địa chỉ mạng.

### 6.3. API entity phải tồn tại trong Catalog

Khai báo reference không tự tạo API entity. API descriptor cần được đưa vào Catalog thông qua location, repository integration hoặc quy trình đăng ký mà tổ chức sử dụng.

Một cách tổ chức repository có thể là:

```text
payment-service/
├── catalog-info.yaml
└── api-info.yaml
```

Trong đó:

- `catalog-info.yaml` khai báo Component `payment-service` và `providesApis`.
- `api-info.yaml` khai báo API entity `payment-api` và `spec.definition`.

Hai descriptor có thể ở cùng repository nhưng vẫn là hai entity Catalog riêng. Đảm bảo cả hai được ingest. Nếu API descriptor chưa được Catalog xử lý, Component có thể chứa reference nhưng relation chưa được hình thành như mong đợi.

## 7. Xem quan hệ trong Backstage

### 7.1. Từ trang Component

Mở Catalog và chọn Component `payment-service` hoặc `checkout-service`. Trong phần Relations, kiểm tra API entity xuất hiện cùng relation tương ứng:

- `payment-service` liên kết tới `payment-api` bằng `providesApi`.
- `checkout-service` liên kết tới `payment-api` bằng `consumesApi`.

Từ trang API `payment-api`, kiểm tra các relation ngược:

- `apiProvidedBy` trỏ về `payment-service`.
- `apiConsumedBy` trỏ về `checkout-service`.

Tên và bố cục phần hiển thị có thể khác nhau tùy phiên bản Backstage và plugin frontend được cài, nhưng dữ liệu relation nằm trong entity đã xử lý của Catalog.

### 7.2. Dùng Catalog graph

Catalog graph trực quan hóa entity và các relation. Khi xem `payment-api`, developer có thể lần theo Component cung cấp và các Component sử dụng API đó.

```mermaid
flowchart TB
    API[API: payment-api]
    P[Component: payment-service]
    C1[Component: checkout-service]
    C2[Component: refund-service]
    P -->|providesApi| API
    C1 -->|consumesApi| API
    C2 -->|consumesApi| API
```

Graph phù hợp để trả lời các câu hỏi:

- API này do Component nào cung cấp?
- Có những Component nào đang khai báo sử dụng API?
- Nếu hợp đồng API thay đổi, nhóm nào cần được thông báo hoặc đánh giá tác động?
- Component đang tích hợp API nào của một nhóm khác?

Catalog graph phản ánh metadata đã được ingest. Nó không phải đồ thị call trace thời gian thực và không tự phát hiện consumer chưa khai báo trong Catalog.

### 7.3. Truy vấn relation qua Catalog API

Catalog REST API cho phép truy vấn entity theo relation. Ví dụ tìm Component có relation `consumesApi` tới API thanh toán:

```http
GET /api/catalog/entities/by-query?filter=kind=component,relations.consumesApi=api:default/payment-api
```

Trong ứng dụng thực tế, request có thể cần Backstage identity token trong header `Authorization`. Base URL của Catalog backend thường kết thúc bằng `/api/catalog`.

Có thể truy vấn các entity theo `kind`, `metadata.name`, `spec` hoặc `relations.<type>` tùy nhu cầu. API trả về entity đã được xử lý và stitching, vì vậy relation xuất hiện trong kết quả là quan hệ Catalog đã tạo, không phải chỉ nội dung thô từ file YAML.

## 8. Phân biệt API relation với dependency thông thường

`spec.dependsOn` và `spec.consumesApis` đều có thể mô tả một dạng phụ thuộc, nhưng chúng không thay thế nhau.

| Trường | Dùng khi | Ví dụ |
| --- | --- | --- |
| `providesApis` | Component triển khai và công bố một API | `payment-service` cung cấp `payment-api` |
| `consumesApis` | Component sử dụng hợp đồng API của API entity | `checkout-service` gọi `payment-api` |
| `dependsOn` | Component phụ thuộc vào một entity khác nói chung | Service phụ thuộc database hoặc resource |
| `dependencyOf` | Khai báo quan hệ ngược của dependency tổng quát | Một resource được Component sử dụng |

Nếu Component gọi API đã có API entity, hãy dùng `consumesApis` để Catalog hiểu rõ đó là quan hệ sử dụng API. Nếu Component cần database hoặc resource hạ tầng, hãy dùng `dependsOn` với entity kind phù hợp.

Không khai báo `dependsOn` chỉ để thay thế `consumesApis`: làm vậy sẽ mất thông tin API cụ thể mà API Catalog cần để hiển thị provider và consumer.

## 9. Quy ước quản trị API Catalog

### 9.1. Mỗi API có một hợp đồng và owner rõ ràng

- Đặt `metadata.name` ổn định, dễ nhận diện.
- Viết `metadata.description` theo mục đích nghiệp vụ hoặc kỹ thuật.
- Chọn `spec.type` theo taxonomy chung.
- Duy trì `spec.definition` cùng thay đổi của API thực tế.
- Chỉ định `spec.owner` là nhóm chịu trách nhiệm.
- Dùng tags để hỗ trợ tìm kiếm, ví dụ `payments`, `public`, `internal`.

### 9.2. Khai báo provider và consumer có trách nhiệm

Provider cần cập nhật `providesApis` khi Component bắt đầu hoặc ngừng cung cấp API. Consumer cần cập nhật `consumesApis` khi tích hợp hoặc ngừng phụ thuộc API.

Khi đổi API reference, hãy review cùng thay đổi trong Catalog descriptor và kiểm tra entity đích đã tồn tại. Không để reference cũ tồn tại sau khi API entity bị đổi tên hoặc ngừng sử dụng.

### 9.3. Quản lý phiên bản hợp đồng

Với thay đổi lớn làm thay đổi khả năng tương thích, tổ chức có thể mô hình hóa phiên bản major thành các API entity riêng, ví dụ `payment-api-v1` và `payment-api-v2`. Cách này giúp nhìn thấy consumer của từng phiên bản trong Catalog.

Không nên tạo một API entity cho mọi thay đổi patch hoặc minor nhỏ. Catalog là mô hình để khám phá và hiểu quan hệ kiến trúc; quá nhiều entity phiên bản nhỏ có thể làm đồ thị khó đọc. Hãy thống nhất chính sách versioning với quy trình API lifecycle của tổ chức.

### 9.4. Relation không phải cơ chế cấp quyền

Relation `consumesApi` không cấp quyền gọi endpoint. Relation `providesApi` không chứng minh endpoint đang hoạt động hoặc có thể truy cập từ mạng của consumer.

Quyền truy cập thực tế vẫn cần được thực thi ở API gateway, service authentication/authorization, network policy và hệ thống runtime. Catalog ghi lại mô hình và trách nhiệm ở cấp độ kiến trúc để developer khám phá và phối hợp.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Component không hiển thị API liên quan | Thiếu `providesApis` hoặc `consumesApis` | Kiểm tra đúng field trong `spec` |
| Relation không xuất hiện | API entity chưa được ingest vào Catalog | Đăng ký API descriptor và chờ Catalog xử lý |
| Reference trỏ sai entity | Sai kind, namespace hoặc name | Dùng full reference `api:default/<name>` |
| Component provider bị hiển thị như consumer | Đặt nhầm `consumesApis` và `providesApis` | Chọn field theo vai trò triển khai hoặc sử dụng |
| API entity không có relation ngược | Component descriptor chưa được xử lý hoặc reference không resolve | Kiểm tra processing status và entity reference |
| API entity không được nhận diện | Sai `apiVersion` hoặc `kind` | Dùng `backstage.io/v1alpha1` và `kind: API` |
| API definition không hiển thị đúng | `spec.type` không khớp định dạng definition | Kiểm tra type và cú pháp hợp đồng |
| OpenAPI viewer không gọi đúng server | Thiếu `servers` trong OpenAPI definition | Khai báo base URL phù hợp trong hợp đồng |
| Component dùng API nhưng Catalog không thể hiện | Chỉ khai báo `dependsOn` | Thêm `consumesApis` trỏ tới API entity |
| Entity reference shorthand trỏ sai namespace | Component và API không cùng namespace | Dùng full reference có namespace tường minh |
| Quan hệ cũ vẫn còn sau khi đổi descriptor | Catalog chưa refresh hoặc source chưa cập nhật | Kiểm tra location, refresh entity và chờ processing hoàn tất |

Khi debug, lần lượt kiểm tra:

1. API descriptor có hợp lệ và đã được Catalog ingest chưa?
2. `metadata.name` và namespace của API có đúng không?
3. Component có dùng đúng field `providesApis` hoặc `consumesApis` không?
4. Entity reference có trỏ tới API kind và đúng namespace không?
5. Catalog processing có báo lỗi ở entity nào không?
6. Relation đã xuất hiện trong entity đã xử lý và phần Relations chưa?

## 11. Bài thực hành: liên kết Payment API provider và consumer

**Bối cảnh:** DEVOPS_BACKSTAGE đang quản lý hai service. `payment-service` triển khai API thanh toán; `checkout-service` gọi API đó để tạo giao dịch. Nhóm Platform Engineering muốn Catalog thể hiện rõ quan hệ giữa hai Component và API contract.

**Nhiệm vụ:**

1. Tạo API descriptor `api-info.yaml` với `kind: API` và `metadata.name: payment-api`.
2. Khai báo `spec.type: openapi`, `spec.lifecycle`, `spec.owner` và `spec.definition`.
3. Trong descriptor của `payment-service`, thêm `providesApis` trỏ tới `api:default/payment-api`.
4. Trong descriptor của `checkout-service`, thêm `consumesApis` trỏ tới `api:default/payment-api`.
5. Đăng ký cả ba entity vào Software Catalog.
6. Chờ Catalog xử lý entity và kiểm tra processing status.
7. Mở Component `payment-service`, xác nhận relation `providesApi`.
8. Mở Component `checkout-service`, xác nhận relation `consumesApi`.
9. Mở API `payment-api`, xác nhận `apiProvidedBy` và `apiConsumedBy`.
10. Mở Catalog graph và quan sát ba entity trong cùng một quan hệ.
11. Thử đổi namespace của API hoặc gõ sai tên reference, quan sát lỗi và sửa lại.
12. Thêm một API thứ hai mà `checkout-service` tiêu thụ, rồi xác nhận nhiều relation được tạo.
13. Viết lại quy ước đặt tên, owner và versioning cho API của nhóm.

Mẫu ghi chép:

```markdown
# API Catalog relationship design

API entity:
- Entity ref: ...
- Type: ...
- Definition format: ...
- Owner: ...

Provider Component:
- Component ref: ...
- providesApis: ...

Consumer Component:
- Component ref: ...
- consumesApis: ...

Expected relations:
- provider -> API: providesApi
- API -> provider: apiProvidedBy
- consumer -> API: consumesApi
- API -> consumer: apiConsumedBy

Validation:
- API descriptor registered: ...
- Provider relation visible: ...
- Consumer relation visible: ...
- Reverse relations visible: ...
- Catalog graph result: ...

Governance:
- API owner: ...
- Versioning policy: ...
- Breaking-change process: ...
```

### Tiêu chí tự đánh giá

- Phân biệt đúng Component và API entity.
- API descriptor có `spec.type` và `spec.definition` phù hợp.
- Provider khai báo đúng `providesApis`.
- Consumer khai báo đúng `consumesApis`.
- Entity reference trỏ đúng kind, namespace và name.
- Hiểu bốn relation forward/reverse do Catalog tạo ra.
- Xác minh được quan hệ trong Catalog UI hoặc Catalog API.
- Phân biệt API relation với `dependsOn`.
- Không coi relation là bằng chứng runtime connectivity hoặc authorization.

## 12. Kết nối với các năng lực DEVOPS_BACKSTAGE

Liên kết provider và consumer tạo nền tảng cho API Catalog trong developer portal:

- **Software Catalog:** mô hình hóa Component, API entity và các relation giữa chúng.
- **Metadata sở hữu:** xác định nhóm chịu trách nhiệm cho Component và API contract.
- **API discovery:** giúp developer tìm API, đọc definition và xác định provider.
- **Impact analysis:** tìm các Component khai báo sử dụng API trước khi thay đổi hợp đồng.
- **Software Templates:** sinh API descriptor và tự điền `providesApis` khi scaffold service có API công khai.
- **TechDocs:** liên kết tài liệu kiến trúc, hướng dẫn tích hợp và runbook với Component/API.
- **DevOps integration:** kết nối API Catalog với API gateway, CI/CD, contract testing và quy trình release.

Khi provider và consumer cùng duy trì descriptor trong source control, API Catalog trở thành bản đồ giao tiếp có thể khám phá và review. Nhóm Platform Engineering có thể dùng các relation này để cải thiện ownership, phối hợp thay đổi API và xây dựng trải nghiệm self-service có ngữ cảnh.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): cấu trúc `Component`, `API`, `spec.providesApis`, `spec.consumesApis` và API definition.
- [Well-known Relations between Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-relations/): ý nghĩa relation `providesApi`, `apiProvidedBy`, `consumesApi` và `apiConsumedBy`.
- [Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/): xem phần Relations trong trang Catalog entity.
- [Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/): mô hình entity, quan hệ Component/API và cách tổ chức Catalog graph.
- [Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): truy vấn entity, relation và dữ liệu đã xử lý của Catalog.
