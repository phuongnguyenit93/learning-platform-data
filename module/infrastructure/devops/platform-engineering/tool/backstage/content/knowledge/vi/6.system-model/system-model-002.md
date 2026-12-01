# Mô hình hóa service, website, thư viện và tác vụ dữ liệu bằng Component

## 1. Component là gì trong Software Catalog?

Trong Backstage, **Component** là một loại entity dùng để mô tả một đơn vị phần mềm được phát triển, sở hữu hoặc quản lý như một phần của hệ thống. Component có thể là service chạy độc lập, website, thư viện dùng chung, worker hoặc pipeline xử lý dữ liệu. Vì vậy, không nên hiểu Component chỉ là một microservice có HTTP endpoint.

Trong module **DEVOPS_BACKSTAGE**, Software Catalog cung cấp bản đồ các phần mềm và mối quan hệ ownership để người phát triển tìm đúng service, tài liệu TechDocs, API, tài nguyên và nhóm chịu trách nhiệm. Khi mô hình hóa đúng Component, Software Templates có thể sinh metadata nhất quán; plugin DevOps có thể gắn trạng thái triển khai hoặc pipeline vào đúng đơn vị phần mềm.

Một entity Component có ba lớp thông tin cần phân biệt:

- `kind: Component` xác định **loại entity Catalog**.
- `spec.type` mô tả **dạng phần mềm** theo taxonomy mà tổ chức thống nhất, ví dụ `service`, `website`, `library`, `data-pipeline` hoặc `worker`.
- Các trường metadata và spec khác xác định tên, mô tả, owner, lifecycle, System, dependency và API liên quan.

Điểm quan trọng: `service`, `website`, `library` hay `data-pipeline` không phải các `kind` riêng trong Catalog. Chúng là các giá trị của `spec.type` trên cùng một `Component`. Backstage cho phép tổ chức định nghĩa taxonomy type phù hợp; vì thế, cần thống nhất cách đặt tên giữa các nhóm và plugin thay vì tạo một type mới tùy tiện cho từng repository.

## 2. Phân biệt kind, type và các entity liên quan

Catalog có nhiều kind, mỗi kind diễn đạt một vai trò khác nhau. Component là đơn vị phần mềm; những entity khác mô tả hợp đồng, nhóm tổ chức, phạm vi hệ thống hoặc tài nguyên mà phần mềm sử dụng.

| Entity kind | Dùng để mô tả | Ví dụ |
| --- | --- | --- |
| `Component` | Phần mềm được phát triển hoặc quản lý như một đơn vị | Service, website, thư viện, data pipeline |
| `API` | Hợp đồng giao tiếp mà Component cung cấp hoặc tiêu thụ | REST API, GraphQL API, event schema |
| `Resource` | Tài nguyên hạ tầng hoặc dữ liệu mà phần mềm phụ thuộc | Database, bucket, message queue, cluster |
| `System` | Nhóm các Component, API và Resource cùng tạo nên một hệ thống | Commerce Platform, Data Platform |
| `Domain` | Phạm vi năng lực nghiệp vụ lớn hơn, có thể bao gồm nhiều System | Commerce, Customer Experience |
| `Group` / `User` | Nhóm và cá nhân chịu trách nhiệm hoặc tham gia sở hữu | Platform Team, Data Engineering |

Một số ví dụ phân loại:

- `checkout-api` là Component kiểu `service`; hợp đồng HTTP của nó là một entity `API` riêng.
- `storefront` là Component kiểu `website`; database mà website truy cập là `Resource`.
- `shared-design-system` là Component kiểu `library`; nó không cần chạy như một service để được quản lý trong Catalog.
- `daily-sales-aggregation` là Component kiểu `data-pipeline` nếu mã pipeline được phát triển, version và sở hữu như một sản phẩm phần mềm. Data warehouse mà pipeline đọc/ghi là `Resource`.

Không nên tạo một Component cho mỗi function, bảng dữ liệu, lần chạy job hoặc pod. Hãy chọn đơn vị có danh tính và vòng đời quản lý thực sự. Một pipeline có thể là Component, còn từng lần chạy của pipeline thường là dữ liệu vận hành của hệ thống orchestration, không phải entity Catalog mới.

## 3. Quy ước chung của một Component descriptor

Thông tin Component thường được khai báo trong `catalog-info.yaml` đặt trong repository hoặc location mà Catalog có thể đọc. Một descriptor tối thiểu có cấu trúc:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Các trường quan trọng:

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `apiVersion` | Phiên bản schema entity | Thường dùng `backstage.io/v1alpha1` với descriptor chuẩn |
| `kind` | Loại entity | Ở bài này luôn là `Component` |
| `metadata.name` | Tên định danh Component | Chọn tên ổn định, dễ hiểu; tránh đưa môi trường vào tên nếu không phải entity riêng |
| `metadata.namespace` | Không gian tên | Nếu bỏ qua, Catalog dùng namespace mặc định `default` |
| `metadata.title` | Tên hiển thị thân thiện, nếu cần | Không thay thế `metadata.name` trong quan hệ máy |
| `metadata.description` | Mô tả chức năng | Viết ngắn gọn theo góc nhìn người dùng developer portal |
| `metadata.tags` | Nhãn phân loại/tìm kiếm | Ví dụ `payments`, `critical`, `data` |
| `metadata.annotations` | Metadata tích hợp theo quy ước annotation | Key/value dạng chuỗi, thường có namespace của hệ thống sở hữu |
| `spec.type` | Phân loại loại phần mềm | Theo taxonomy thống nhất của tổ chức |
| `spec.lifecycle` | Giai đoạn vòng đời | Thường dùng `experimental`, `production`, `deprecated` |
| `spec.owner` | Entity chịu trách nhiệm | Nên trỏ tới `Group` hoặc `User` đã được Catalog nhận diện |
| `spec.system` | System chứa Component | Giúp duyệt các thành phần theo hệ thống |

`spec.type` và `spec.lifecycle` là hai khái niệm khác nhau. `type: service` cho biết đây là loại phần mềm nào; `lifecycle: production` cho biết nó đang ở giai đoạn nào. Một website có thể ở lifecycle `experimental`, một thư viện có thể ở `production`, và một pipeline có thể được đánh dấu `deprecated` khi đang chờ thay thế.

Giá trị lifecycle là quy ước vòng đời thường gặp, không phải trạng thái triển khai tự động. Đánh dấu `production` không chứng minh ứng dụng đang healthy; trạng thái vận hành cần được cung cấp bởi hệ thống monitoring/deployment và plugin tích hợp tương ứng.

## 4. Mô hình hóa service bằng Component

Service là một trường hợp phổ biến của Component. Service có thể cung cấp REST/GraphQL API, xử lý nghiệp vụ hoặc chạy nền. Hãy mô tả service bằng một descriptor có owner, lifecycle, System và các dependency quan trọng.

Ví dụ `catalog-info.yaml` của `checkout-api`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Service xử lý giỏ hàng và thanh toán
  tags:
    - commerce
    - payments
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  system: system:default/commerce-platform
  providesApis:
    - checkout-http
  dependsOn:
    - resource:default/payments-db
```

Ở ví dụ này, service cung cấp API `checkout-http` và phụ thuộc vào database `payments-db`. Reference rút gọn `checkout-http` trong `providesApis` được phân giải theo quy tắc entity reference của Catalog; khi dữ liệu được trao đổi qua nhiều hệ thống hoặc ngữ cảnh không rõ, có thể ghi đầy đủ `api:default/checkout-http` để dễ đọc và tránh nhầm lẫn.

Nếu API là một hợp đồng cần được quản lý độc lập, hãy khai báo entity `API` riêng và tham chiếu từ Component. Không nhồi OpenAPI document, endpoint hoặc toàn bộ schema vào `metadata.description` của service. Entity API giúp Catalog thể hiện ai cung cấp và ai tiêu thụ hợp đồng đó.

Ví dụ descriptor API dùng OpenAPI:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: checkout-http
  description: Hợp đồng HTTP của Checkout service
spec:
  type: openapi
  lifecycle: production
  owner: group:default/commerce-team
  definition: |
    openapi: 3.0.0
    info:
      title: Checkout API
      version: 1.0.0
    paths: {}
```

Phần `paths` rỗng chỉ là placeholder cho ví dụ cấu trúc; descriptor thật phải chứa định nghĩa API hợp lệ hoặc tham chiếu tới nội dung được quản lý theo cách phù hợp. Component `checkout-api` có thể tham chiếu entity này qua `providesApis`, còn website `storefront` dùng `consumesApis`.

## 5. Mô hình hóa website bằng Component

Website là một Component dù nó có thể được build thành static assets và phân phối qua CDN thay vì chạy một backend riêng. Dùng type thống nhất như `website` để người dùng lọc và nhận biết loại ứng dụng.

Ví dụ website `storefront` thuộc Commerce Platform:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: storefront
  description: Website thương mại điện tử dành cho khách hàng
  tags:
    - commerce
    - frontend
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: website
  lifecycle: production
  owner: group:default/commerce-team
  system: system:default/commerce-platform
  consumesApis:
    - api:default/checkout-http
```

`consumesApis` diễn tả website sử dụng hợp đồng API. Nếu cần thể hiện phụ thuộc vào một Component cụ thể hoặc Resource như CDN, storage bucket hay backend service, có thể dùng `dependsOn` với entity reference phù hợp. Chỉ khai báo quan hệ mà nhóm có thể duy trì chính xác.

Annotation `backstage.io/techdocs-ref` ở ví dụ trên là tùy chọn và chỉ phù hợp khi repository thực sự chứa tài liệu TechDocs ở vị trí tương ứng. Nếu tài liệu nằm ở repository hoặc location khác, cấu hình TechDocs cần trỏ tới nguồn thật; không sao chép annotation theo ví dụ một cách máy móc.

Trong một portal lớn, frontend website và backend API thường là hai Component khác nhau vì có repository, owner, pipeline, lifecycle hoặc quyền vận hành riêng. Nếu chúng được phát triển và phát hành như một đơn vị duy nhất, có thể cân nhắc mô hình hóa theo ranh giới sản phẩm thực tế. Catalog nên phản ánh cách tổ chức quản lý phần mềm, không áp đặt một Component cho mỗi container hay một Component cho mỗi route.

## 6. Mô hình hóa thư viện dùng chung bằng Component

Thư viện (library) thường không có endpoint hoặc tiến trình chạy riêng. Nó vẫn là một đơn vị phần mềm có source code, version, owner, dependency và vòng đời phát hành, vì vậy có thể được biểu diễn bằng Component với `spec.type: library`.

Ví dụ `shared-design-system`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: shared-design-system
  description: Bộ component và token giao diện dùng chung cho portal
  tags:
    - frontend
    - ui
    - shared
spec:
  type: library
  lifecycle: production
  owner: group:default/design-platform-team
  system: system:default/developer-experience
```

Khi mô hình hóa library, nên quan tâm tới:

- **Owner:** nhóm chịu trách nhiệm phát hành, xử lý lỗ hổng và hỗ trợ consumer.
- **Lifecycle:** thư viện đang thử nghiệm, được dùng chính thức hay đã ngừng khuyến nghị.
- **Dependency:** những Component nào phụ thuộc vào thư viện, nếu tổ chức duy trì quan hệ này trong Catalog.
- **Repository và docs:** liên kết tới source code, hướng dẫn sử dụng, changelog hoặc TechDocs qua metadata/annotation phù hợp.

Không cần khai báo một `API` entity chỉ vì thư viện export function. API entity trong Catalog thường mô tả hợp đồng giao tiếp giữa các phần mềm, đặc biệt là API có thể được cung cấp/tiêu thụ. Với library, thông tin package/version và tài liệu có thể được quản lý qua metadata, liên kết repository hoặc tích hợp chuyên biệt.

## 7. Mô hình hóa tác vụ dữ liệu và pipeline bằng Component

Các tác vụ dữ liệu thường có mã nguồn, lịch chạy, đầu vào, đầu ra, owner và phụ thuộc hạ tầng. Nếu một pipeline hoặc job là phần mềm được phát triển và quản lý độc lập, hãy biểu diễn nó bằng Component. Tổ chức có thể chuẩn hóa type như `data-pipeline`, `data-job`, `batch-job` hoặc `stream-processor`.

Ví dụ pipeline tổng hợp doanh thu hàng ngày:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: daily-sales-aggregation
  description: Tổng hợp dữ liệu đơn hàng thành chỉ số doanh thu mỗi ngày
  tags:
    - data
    - batch
    - analytics
  annotations:
    example.com/schedule: "0 2 * * *"
spec:
  type: data-pipeline
  lifecycle: production
  owner: group:default/data-engineering
  system: system:default/analytics-platform
  dependsOn:
    - resource:default/orders-warehouse
    - resource:default/sales-metrics-bucket
```

Annotation `example.com/schedule` chỉ là ví dụ minh họa cho metadata tùy chỉnh của tổ chức. Catalog không tự hiểu hoặc thực thi cron expression từ annotation này. Một plugin tích hợp với Airflow, Argo Workflows, Dagster hoặc scheduler thực tế phải đọc thông tin từ hệ thống nguồn và cung cấp trạng thái chạy, lịch, lần chạy gần nhất hoặc liên kết tới giao diện vận hành.

Phân biệt ba đối tượng thường bị nhầm:

1. **Pipeline code/job definition:** mã nguồn và cấu hình workflow được version, có owner và lifecycle — thường là Component kiểu `data-pipeline` hoặc `data-job`.
2. **Tài nguyên dữ liệu/hạ tầng:** warehouse, database, bucket, queue, cluster — thường là entity `Resource`.
3. **Một lần thực thi:** run ID, trạng thái, thời gian bắt đầu/kết thúc, log và output — thường thuộc hệ thống orchestration/observability; không tạo entity Component mới cho mỗi lần chạy.

Nếu một data job chỉ là một bước nội bộ trong pipeline lớn và không có ownership hay lifecycle riêng, không nhất thiết phải tạo Component riêng. Có thể giữ nó trong mô hình workflow của công cụ điều phối và liên kết pipeline tổng thể với các Resource đầu vào/đầu ra.

Ví dụ Resource đại diện cho warehouse mà pipeline sử dụng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-warehouse
  description: Kho dữ liệu đơn hàng phục vụ phân tích
spec:
  type: data-warehouse
  owner: group:default/data-engineering
  system: system:default/analytics-platform
```

`Resource` mô tả tài nguyên được sử dụng hoặc vận hành; nó không thay thế Component chứa mã pipeline. Giá trị `spec.type: data-warehouse` cũng là taxonomy do tổ chức lựa chọn cho Resource.

## 8. Kết nối Component với System, API, Resource và owner

Một Component có thể thuộc System, do Group sở hữu, tiêu thụ API và phụ thuộc Resource. Các trường quan hệ phổ biến trong `spec` gồm:

| Trường Component | Ý nghĩa | Quan hệ thường được Catalog tạo |
| --- | --- | --- |
| `owner` | Group hoặc User chịu trách nhiệm | `ownedBy` / `ownerOf` |
| `system` | System mà Component thuộc về | `partOf` / `hasPart` |
| `subcomponentOf` | Component cha nếu có cấu trúc phân cấp | `partOf` / `hasPart` |
| `dependsOn` | Component hoặc Resource mà nó phụ thuộc | `dependsOn` / `dependencyOf` |
| `providesApis` | API mà Component cung cấp | `providesApi` / `apiProvidedBy` |
| `consumesApis` | API mà Component tiêu thụ | `consumesApi` / `apiConsumedBy` |

Ví dụ, Commerce Platform có thể bao gồm website, checkout service, library dùng chung và các resource dữ liệu. Các Component cùng khai báo `system: system:default/commerce-platform` để Catalog nhóm chúng vào cùng một System.

```mermaid
flowchart TB
    TEAM[Group: commerce-team] -->|owns| WEB[Component: storefront<br/>type=website]
    TEAM -->|owns| API[Component: checkout-api<br/>type=service]
    TEAM -->|owns| LIB[Component: shared-design-system<br/>type=library]
    TEAM -->|owns| JOB[Component: daily-sales-aggregation<br/>type=data-pipeline]
    SYS[System: commerce-platform] --> WEB
    SYS --> API
    SYS --> LIB
    SYS --> JOB
    WEB -->|consumes API| CONTRACT[API: checkout-http]
    API -->|provides API| CONTRACT
    API -->|depends on| DB[Resource: payments-db]
    JOB -->|depends on| WH[Resource: orders-warehouse]
```

Sơ đồ minh họa các quan hệ logic; entity đích phải tồn tại trong Catalog để các relation được phân giải. `spec.system` là cách nhóm Component theo System; không dùng `subcomponentOf` chỉ để gom các Component không có quan hệ cha-con thực sự.

### Ví dụ descriptor System

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  description: Hệ thống hỗ trợ trải nghiệm mua hàng và thanh toán
spec:
  owner: group:default/commerce-team
```

Descriptor System cần được đăng ký/ingest cùng các Component tham chiếu tới nó. Tương tự, Group owner, API và Resource được tham chiếu cũng cần được Catalog nhận diện. Một chuỗi reference hợp lệ về cú pháp chưa bảo đảm entity đích đã tồn tại.

## 9. Thiết kế taxonomy `spec.type` nhất quán

Backstage không áp đặt một danh sách type duy nhất cho mọi tổ chức. Vì vậy, nhóm platform nên công bố taxonomy nội bộ, ví dụ:

| Type khuyến nghị | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| `service` | Phần mềm cung cấp năng lực backend hoặc xử lý nghiệp vụ | REST service, worker service |
| `website` | Ứng dụng giao diện web | Developer portal, storefront, admin UI |
| `library` | Package/thư viện được consumer tái sử dụng | SDK, shared UI library, domain package |
| `data-pipeline` | Workflow xử lý/di chuyển/tổng hợp dữ liệu | Batch/ETL pipeline |
| `data-job` | Job dữ liệu độc lập, có owner và vòng đời riêng | Scheduled reconciliation job |
| `stream-processor` | Thành phần xử lý dữ liệu luồng | Consumer/processor sự kiện |
| `worker` | Thành phần xử lý nền không được mô tả tốt hơn bằng type cụ thể | Background worker |

Đây là taxonomy gợi ý; không phải enum bắt buộc của Backstage. Tổ chức có thể chọn ít type hơn hoặc dùng tên khác. Điều quan trọng là:

- Dùng một type cho cùng một ý nghĩa trên toàn Catalog; tránh lúc `web`, lúc `website`, lúc `frontend-app` nếu chúng không biểu đạt khác biệt nghiệp vụ rõ ràng.
- Không dùng type để biểu diễn môi trường (`dev`, `staging`, `prod`), trạng thái triển khai (`healthy`, `failed`) hoặc team sở hữu. Các thông tin đó thuộc lifecycle, metadata, relation hoặc hệ thống vận hành phù hợp.
- Không tạo type quá rộng như `other` cho mọi trường hợp chưa phân loại; hãy xác định xem Component có thực sự thuộc taxonomy hiện tại hay cần bổ sung có kiểm soát.
- Ghi lại định nghĩa và ví dụ của mỗi type trong tài liệu platform, đồng thời cập nhật Software Templates để người tạo service chọn đúng giá trị.

## 10. Metadata và tích hợp vận hành

Component descriptor nên chứa metadata ổn định giúp developer tìm kiếm và điều hướng. Các thông tin thay đổi liên tục như CPU, số replica, trạng thái deployment hoặc lần chạy pipeline gần nhất nên lấy từ hệ thống nguồn thông qua plugin, không ghi thủ công vào `catalog-info.yaml`.

| Thông tin | Cách mô hình hóa phù hợp |
| --- | --- |
| Mô tả và nhãn tìm kiếm | `metadata.description`, `metadata.tags` |
| Repository source | Annotation/link theo quy ước tích hợp source control của tổ chức |
| TechDocs | Annotation `backstage.io/techdocs-ref` khi có cấu hình TechDocs tương ứng |
| Owner và System | `spec.owner`, `spec.system` |
| API contract | Entity `API` và `providesApis`/`consumesApis` |
| Database, bucket, queue | Entity `Resource` và `dependsOn` |
| Deployment status, build status | Plugin tích hợp CI/CD, Kubernetes hoặc hệ thống observability |
| Schedule và trạng thái data pipeline | Plugin tích hợp scheduler/orchestrator; annotation chỉ dùng cho metadata tĩnh cần thiết |

Không đặt password, access token hoặc credential vào annotation, tags hay `metadata.description`. Những trường này có thể được đọc bởi người dùng Catalog và được đồng bộ qua nhiều hệ thống.

Nếu cần metadata tùy chỉnh, dùng annotation có prefix thuộc quyền kiểm soát của tổ chức, tài liệu hóa schema/ý nghĩa và giữ giá trị đơn giản. Với dữ liệu động, có cấu trúc phức tạp hoặc cần truy vấn, hãy xây dựng API/plugin phù hợp thay vì biến `catalog-info.yaml` thành database vận hành.

## 11. Lỗi mô hình hóa thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tạo kind riêng như `Website` hoặc `Library` thay vì Component | Đi lệch mô hình Catalog phổ biến và khó dùng plugin sẵn có | Dùng `kind: Component`, phân loại qua `spec.type` |
| Mọi thứ đều đặt `type: service` | Khó lọc website, library và pipeline; taxonomy mất ý nghĩa | Thống nhất type cụ thể theo bản chất phần mềm |
| Dùng `spec.type` làm trạng thái vận hành | Type thay đổi theo từng lần deploy và không còn mô tả loại phần mềm | Dùng integration/annotation phù hợp cho trạng thái động |
| Tạo Component cho từng lần chạy job | Catalog phình to, entity thay đổi liên tục | Một Component cho job/pipeline được quản lý; run nằm ở orchestration system |
| Khai báo database như Component | Không phân biệt phần mềm với tài nguyên hạ tầng | Dùng `Resource` cho database, bucket, queue, cluster |
| Dùng display name làm owner reference | Catalog không phân giải được quan hệ | Dùng entity reference như `group:default/commerce-team` |
| Bỏ owner hoặc system khỏi metadata | Khó xác định trách nhiệm và phạm vi hệ thống | Xác định owner/System và đưa vào quy trình template/review |
| Khai báo API trong description | Không tạo relation cung cấp/tiêu thụ API | Tạo entity `API`, dùng `providesApis`/`consumesApis` |
| Dùng `subcomponentOf` để gom mọi thứ | Quan hệ cha-con không phản ánh kiến trúc thật | Dùng `spec.system` để nhóm theo System |
| Ghi deployment status thủ công trong YAML | Metadata nhanh chóng lỗi thời | Đồng bộ trạng thái từ CI/CD, Kubernetes hoặc monitoring plugin |

### Phân biệt một pipeline và một Resource

Giả sử nhóm có pipeline `daily-sales-aggregation` chạy trên Airflow và ghi kết quả vào `sales-metrics-bucket`:

- Mã DAG, logic chuyển đổi và cấu hình pipeline có repository, owner, version, lifecycle: mô hình là **Component** kiểu `data-pipeline`.
- Bucket lưu kết quả: mô hình là **Resource**.
- Airflow scheduler, cluster hoặc warehouse có thể được biểu diễn thành Resource nếu cần quản lý như hạ tầng.
- DAG run với trạng thái `success` hoặc `failed` là dữ liệu vận hành được plugin lấy từ Airflow, không phải Component mới.

Cách tách này giúp người dùng biết ai chịu trách nhiệm với pipeline, pipeline phụ thuộc tài nguyên nào và trạng thái chạy hiện tại được lấy từ đâu.

## 12. Thực hành mô hình hóa một hệ thống nhỏ

Thực hành xây dựng Catalog cho một hệ thống thương mại điện tử giả định. Mục tiêu là tạo các Component có type khác nhau và thể hiện quan hệ của chúng trong một System.

1. Tạo hoặc xác định Group `commerce-team` làm owner và System `commerce-platform`.
2. Tạo Component `checkout-api` với `type: service`, owner là `commerce-team`, System là `commerce-platform`, cung cấp API `checkout-http`.
3. Tạo Component `storefront` với `type: website`, cùng System và tiêu thụ `checkout-http`.
4. Tạo Component `shared-design-system` với `type: library`, owner là nhóm chịu trách nhiệm design platform; quyết định có thuộc cùng System hay được Catalog quản lý trong System riêng.
5. Tạo Component `daily-sales-aggregation` với `type: data-pipeline`, owner là Data Engineering và liên kết tới Resource warehouse/bucket.
6. Khai báo entity API và Resource được tham chiếu, sau đó đăng ký các descriptor vào Catalog.
7. Mở trang Catalog và xác minh từng Component có type, owner, lifecycle, System và relations chính xác.
8. Thử lọc theo `type` hoặc tag để kiểm tra taxonomy có hỗ trợ nhu cầu tìm kiếm của developer.
9. Xác định thông tin nào là metadata tĩnh và thông tin nào cần plugin lấy động từ Git, CI/CD, Kubernetes hoặc scheduler.

Ví dụ ma trận kết quả mong đợi:

| Component | `spec.type` | Owner | System | Quan hệ chính |
| --- | --- | --- | --- | --- |
| `checkout-api` | `service` | `commerce-team` | `commerce-platform` | Cung cấp `checkout-http`, phụ thuộc `payments-db` |
| `storefront` | `website` | `commerce-team` | `commerce-platform` | Tiêu thụ `checkout-http` |
| `shared-design-system` | `library` | `design-platform-team` | Theo quyết định ownership | Được frontend Component sử dụng |
| `daily-sales-aggregation` | `data-pipeline` | `data-engineering` | `analytics-platform` | Phụ thuộc warehouse và metrics bucket |

Sau thực hành, hãy kiểm tra một Component có reference tới entity chưa tồn tại. Quan sát Catalog xử lý relation chưa phân giải và xác nhận rằng việc sửa descriptor/ingest entity đích là cần thiết. Không coi việc YAML hợp lệ là bằng chứng toàn bộ đồ thị Catalog đã đầy đủ.

## 13. Checklist và tiêu chí hoàn thành

Trước khi đưa Component vào Software Catalog, hãy xác nhận:

- [ ] Đơn vị được mô hình hóa có danh tính, owner hoặc vòng đời quản lý đủ rõ để tồn tại như một entity.
- [ ] `kind` là `Component`; `spec.type` mô tả đúng dạng phần mềm.
- [ ] Type tuân thủ taxonomy của tổ chức và không dùng thay cho môi trường hoặc trạng thái triển khai.
- [ ] `metadata.name` ổn định, dễ nhận biết và không bị nhầm với display name.
- [ ] `spec.owner` trỏ tới Group/User phù hợp đã được Catalog ingest.
- [ ] `spec.lifecycle` phản ánh giai đoạn phát triển/phát hành, không giả làm health status.
- [ ] `spec.system` và `subcomponentOf` được dùng đúng ý nghĩa; không tạo quan hệ phân cấp giả.
- [ ] API và Resource được mô hình hóa thành entity phù hợp, với relation `providesApis`, `consumesApis`, `dependsOn` khi cần.
- [ ] Data pipeline/job được phân biệt với Resource hạ tầng và từng lần thực thi.
- [ ] Metadata không chứa secret hoặc dữ liệu vận hành thay đổi liên tục.
- [ ] Các descriptor đã được đăng ký/ingest và relation tới entity đích được xác minh trong Catalog.

Người học hoàn thành chủ đề **Mô hình hệ thống — Mô hình hóa service, website, thư viện và tác vụ dữ liệu bằng Component** khi có thể chọn đúng ranh giới Component, phân loại bằng `spec.type`, mô tả owner/lifecycle/System và kết nối API/Resource bằng entity reference. Đây là nền tảng để Software Catalog trong **DEVOPS_BACKSTAGE** trở thành bản đồ phần mềm đáng tin cậy cho Software Templates, TechDocs và các tích hợp DevOps.
