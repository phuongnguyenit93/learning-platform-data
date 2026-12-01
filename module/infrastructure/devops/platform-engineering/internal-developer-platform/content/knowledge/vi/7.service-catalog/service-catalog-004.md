# Mô hình hóa phụ thuộc giữa ứng dụng, API và tài nguyên hạ tầng

## Service catalog cần thể hiện mối quan hệ, không chỉ liệt kê dịch vụ

Một service catalog hữu ích giúp lập trình viên trả lời những câu hỏi như: ứng dụng này do nhóm nào sở hữu, đang cung cấp API nào, gọi tới dịch vụ nào, lưu dữ liệu ở đâu và phụ thuộc vào tài nguyên hạ tầng nào? Nếu catalog chỉ lưu tên dịch vụ, mô tả và đường dẫn repository, người dùng vẫn phải mở nhiều hệ thống khác nhau để hiểu bức tranh phụ thuộc.

Trong một Internal Developer Platform (IDP), catalog nên mô hình hóa các thành phần như ứng dụng, dịch vụ, API, database, message queue, bucket, môi trường chạy, cluster và các tài nguyên dùng chung. Quan trọng hơn, catalog cần ghi nhận **quan hệ có ý nghĩa giữa các thành phần**. Tập hợp thực thể và quan hệ đó tạo thành một đồ thị phụ thuộc (*dependency graph*) có thể dùng để khám phá kiến trúc, phân tích tác động thay đổi, điều tra sự cố và quản lý vòng đời.

Ví dụ, `orders-api` có thể gọi `catalog-api` để đọc thông tin sản phẩm, ghi đơn hàng vào `orders-db`, phát sự kiện tới `orders-events` và chạy trên một cụm Kubernetes. Khi database gặp sự cố, đội vận hành cần biết ứng dụng nào bị ảnh hưởng, nhóm nào sở hữu chúng và dashboard nào cần mở. Khi thay đổi phiên bản API, đội phát triển cần biết client nào đang sử dụng API đó. Catalog có mô hình quan hệ sẽ trả lời được các câu hỏi này.

## Phân biệt thực thể và quan hệ

### Thực thể là các nút trong đồ thị

Mỗi đối tượng được quản lý trong catalog là một thực thể (*entity*), tương ứng với một nút trong đồ thị. Các loại thực thể thường gặp gồm:

| Loại thực thể | Ý nghĩa | Ví dụ |
|---|---|---|
| System hoặc domain | Nhóm chức năng nghiệp vụ lớn | Commerce System |
| Application | Ứng dụng hoặc sản phẩm phần mềm ở góc nhìn nghiệp vụ | Order Management |
| Service | Thành phần có thể được phát triển, triển khai hoặc vận hành độc lập | `orders-api` |
| API | Hợp đồng mà một service cung cấp cho client | `Orders REST API v1` |
| API endpoint hoặc operation | Một điểm tương tác cụ thể trong API | `POST /orders` |
| Database | Hệ thống lưu trữ dữ liệu | `orders-db` |
| Queue hoặc topic | Kênh trao đổi thông điệp | `orders-events` |
| Object storage | Kho lưu trữ tệp hoặc đối tượng | `order-invoices` |
| Runtime hoặc workload | Nơi ứng dụng được thực thi | Deployment `orders-api` |
| Infrastructure resource | Tài nguyên hạ tầng hỗ trợ ứng dụng | Kubernetes cluster, subnet, load balancer |
| Team hoặc user group | Đơn vị chịu trách nhiệm | `team-commerce` |

Không phải mọi tổ chức đều cần tất cả loại thực thể. Hãy bắt đầu với những đối tượng cần thiết để trả lời câu hỏi vận hành và phát triển. Nếu catalog tạo quá nhiều loại entity nhỏ mà không có người duy trì, dữ liệu sẽ nhanh chóng lỗi thời.

Một ứng dụng nghiệp vụ có thể gồm nhiều service. Một service có thể cung cấp nhiều API hoặc tiêu thụ API do service khác cung cấp. API là hợp đồng được công bố; nó không đồng nhất với service triển khai hợp đồng đó. Một database cũng có thể được nhiều service sử dụng, vì vậy quan hệ cần được mô hình hóa riêng thay vì nhúng toàn bộ thông tin vào mô tả của một ứng dụng.

### Quan hệ là các cạnh có kiểu

Quan hệ (*relationship*) biểu diễn cách hai thực thể liên kết với nhau, tương ứng với một cạnh trong đồ thị. Không nên dùng một quan hệ `depends_on` chung cho mọi trường hợp nếu người dùng cần biết bản chất phụ thuộc.

Một số quan hệ thường gặp:

| Quan hệ | Hướng đọc | Ý nghĩa |
|---|---|---|
| `belongs_to` | Service → System | Service thuộc hệ thống hoặc domain nào |
| `owned_by` | Service → Team | Nhóm nào chịu trách nhiệm về service |
| `provides_api` | Service → API | Service cung cấp hợp đồng API nào |
| `consumes_api` | Service → API | Service gọi hoặc sử dụng API nào |
| `calls` | Service → Service | Service gọi trực tiếp service khác khi chạy |
| `publishes_to` | Service → Queue/Topic | Service phát thông điệp tới kênh nào |
| `subscribes_to` | Service → Queue/Topic | Service nhận thông điệp từ kênh nào |
| `reads_from` | Service → Data store | Service đọc dữ liệu từ kho nào |
| `writes_to` | Service → Data store | Service ghi dữ liệu vào kho nào |
| `runs_on` | Workload → Runtime/Cluster | Workload được chạy trên nền tảng nào |
| `deployed_to` | Service → Environment | Service được triển khai ở môi trường nào |
| `exposed_through` | Service → Gateway/Load balancer | Service được đưa ra ngoài qua thành phần nào |
| `secured_by` | Resource/Service → Policy hoặc Identity | Cơ chế bảo vệ nào được áp dụng |

Tên quan hệ cần có hướng và ngữ nghĩa rõ ràng. Nếu `orders-api` tiêu thụ `Catalog API`, quan hệ nên được đọc là `orders-api consumes_api Catalog API`. Quan hệ nghịch đảo có thể được truy vấn hoặc suy ra, nhưng không nên tạo hai bản ghi độc lập có nguy cơ mâu thuẫn nếu hệ thống đã có quy tắc suy diễn.

### Quan hệ cấu trúc khác với quan hệ phụ thuộc runtime

Một service có thể thuộc một system hoặc do một team sở hữu. Đây là quan hệ cấu trúc và trách nhiệm. Service cũng có thể gọi API, đọc database hoặc chạy trên cluster. Đây là quan hệ phụ thuộc hoặc thực thi.

Phân biệt hai nhóm giúp tránh suy luận sai. Ví dụ, `orders-api` thuộc `Commerce System` không có nghĩa nó cần `Commerce System` như một dịch vụ runtime. Tương tự, service do `team-commerce` sở hữu không có nghĩa team đó là một dependency kỹ thuật.

## Xác định phạm vi và loại phụ thuộc

### Phụ thuộc trực tiếp và phụ thuộc bắc cầu

Phụ thuộc trực tiếp (*direct dependency*) là kết nối hoặc yêu cầu được khai báo trực tiếp giữa hai thành phần. Phụ thuộc bắc cầu (*transitive dependency*) xuất hiện thông qua một hoặc nhiều thành phần trung gian.

Ví dụ:

- `orders-api` gọi `catalog-api`.
- `catalog-api` đọc `product-db`.
- Vì vậy, `orders-api` phụ thuộc bắc cầu vào `product-db` qua `catalog-api`.

Phân biệt hai loại giúp điều tra sự cố và đánh giá tác động chính xác. Nếu `product-db` ngừng hoạt động, `orders-api` có thể bị ảnh hưởng dù nó không kết nối trực tiếp tới database. Catalog nên giữ quan hệ trực tiếp làm dữ liệu gốc và tính toán đường đi bắc cầu khi truy vấn, thay vì ghi mọi đường đi suy ra thành quan hệ độc lập.

### Phụ thuộc thiết kế, build-time và runtime

Không phải mọi quan hệ đều có cùng thời điểm và ý nghĩa:

- **Design-time**: service dùng thư viện, schema hoặc hợp đồng API nào trong quá trình phát triển.
- **Build-time**: pipeline cần artifact, package registry hoặc hệ thống build nào để tạo phiên bản.
- **Deploy-time**: việc triển khai cần cluster, registry, secret hoặc cấu hình nào.
- **Runtime**: ứng dụng cần gọi service, đọc database, gửi message hoặc truy cập tài nguyên nào khi đang chạy.
- **Operational**: service được giám sát bởi dashboard, cảnh báo, runbook hoặc quy trình hỗ trợ nào.

Ví dụ, `orders-api` có thể dùng `catalog-api` ở runtime, dùng một thư viện nội bộ ở build-time và triển khai trên cluster ở deploy-time. Nếu tất cả đều được ghi thành `depends_on`, người dùng không thể biết một dependency bị lỗi có ảnh hưởng trực tiếp tới hoạt động đang chạy hay chỉ ảnh hưởng lần build tiếp theo.

Nên lưu loại phụ thuộc hoặc ngữ cảnh của quan hệ. Khi cần, có thể gắn thuộc tính như `phase`, `criticality`, `optional`, `protocol` hoặc `environment`.

### Phụ thuộc đồng bộ và bất đồng bộ

Quan hệ giữa các service cũng cần thể hiện cách trao đổi:

- **Đồng bộ**: service gọi HTTP/gRPC và thường cần phản hồi trong thời gian request.
- **Bất đồng bộ**: service phát hoặc nhận message qua queue/topic; bên gửi và bên nhận không cần cùng hoạt động trong một request.

Một sự cố ở service đồng bộ có thể trực tiếp làm request thất bại hoặc tăng độ trễ của caller. Với message queue, producer có thể tiếp tục gửi trong khi consumer tạm ngừng, nhưng backlog tăng và thời gian xử lý kéo dài. Mô hình quan hệ nên ghi rõ loại tương tác để phân tích tác động phù hợp.

### Quan hệ bắt buộc, tùy chọn và dự phòng

Một service có thể phụ thuộc cứng vào database chính, nhưng chỉ sử dụng một dịch vụ gợi ý hoặc cache như một tối ưu tùy chọn. Một hệ thống cũng có thể có nhiều backend dự phòng.

Thuộc tính quan hệ nên cho biết:

- `required`: dependency có bắt buộc để service hoạt động hay không.
- `criticality`: mức độ quan trọng đối với chức năng chính.
- `fallback`: có cơ chế thay thế khi dependency không khả dụng hay không.
- `timeout` hoặc `delivery_semantics`: các giới hạn vận hành liên quan nếu cần.
- `environment`: quan hệ áp dụng cho development, staging hay production.

Không phải thuộc tính nào cũng cần xuất hiện trong catalog ban đầu. Chỉ bổ sung dữ liệu có nguồn xác thực và được dùng trong truy vấn, vận hành hoặc quyết định thiết kế.

## Mô hình hóa API như một thực thể độc lập

API thường là điểm giao tiếp giữa các service và là đối tượng quan trọng trong phân tích tác động. Vì vậy, nên mô hình hóa API như một thực thể có định danh, phiên bản, chủ sở hữu và tài liệu hợp đồng.

Một API entity có thể chứa:

- Tên và định danh ổn định.
- Service cung cấp API.
- Phiên bản hợp đồng và trạng thái vòng đời.
- Kiểu giao tiếp: REST, gRPC, GraphQL, event schema hoặc giao thức khác.
- Đường dẫn tài liệu hoặc schema.
- Phạm vi môi trường và endpoint công bố.
- Chính sách xác thực, phân quyền và giới hạn sử dụng ở mức metadata phù hợp.
- Nhóm owner và kênh hỗ trợ.

Không nên đồng nhất API với từng endpoint. Một API như `Orders REST API v1` có thể gồm nhiều operation như `POST /orders`, `GET /orders/{id}` và `POST /orders/{id}/cancel`. Nếu catalog cần phân tích chi tiết operation, có thể mô hình hóa endpoint hoặc operation thành thực thể con hay metadata của API. Chọn mức chi tiết phù hợp với câu hỏi cần trả lời và chi phí duy trì.

Quan hệ giữa consumer và API cho biết ai đang sử dụng hợp đồng. Quan hệ giữa API và provider cho biết service nào chịu trách nhiệm cung cấp. Nhờ đó, khi API có kế hoạch ngừng phiên bản, đội nền tảng có thể tìm các consumer cần chuyển đổi.

## Mô hình hóa tài nguyên hạ tầng và runtime

Service catalog nên liên kết dịch vụ logic với những tài nguyên thực tế mà nó sử dụng hoặc chạy trên đó. Ví dụ:

- Workload chạy trên Kubernetes cluster hoặc compute platform.
- Service được đưa ra ngoài qua ingress, gateway hoặc load balancer.
- Database được triển khai trên một managed database instance hoặc storage service.
- Queue/topic nằm trong một message broker.
- Secret được tham chiếu từ secret manager.
- Network policy, subnet hoặc security group kiểm soát luồng truy cập.

Không cần đưa mọi chi tiết hạ tầng cấp thấp vào catalog. Hãy ưu tiên tài nguyên có ý nghĩa đối với ownership, tác động, vận hành, bảo mật hoặc chi phí. Một pod tạm thời có thể không cần là entity độc lập nếu vòng đời ngắn và thông tin đã có trong hệ thống quan sát. Cluster, database instance hoặc load balancer có vòng đời dài và ảnh hưởng nhiều service thường đáng được liên kết.

### Phân biệt service logic và instance triển khai

Một service logic có thể có nhiều instance hoặc workload ở các môi trường khác nhau. `orders-api` là thành phần phần mềm; deployment staging và deployment production là các đối tượng triển khai cụ thể. Nếu gộp chúng thành một entity, catalog khó biểu diễn trạng thái, cấu hình và tài nguyên theo môi trường.

Có thể dùng mô hình:

- Service: `orders-api`.
- Environment: `staging`, `production`.
- Deployment/workload: phiên bản `orders-api` đang chạy trong từng environment.
- Runtime resource: cluster, namespace, database hoặc gateway mà workload sử dụng.

Quan hệ `deployed_to` liên kết service hoặc deployment tới environment. Quan hệ `runs_on` liên kết workload tới runtime. Quan hệ `writes_to` liên kết service tới database logic hoặc instance tương ứng. Nhờ đó, thay đổi một cluster staging không bị nhầm thành thay đổi toàn bộ service ở mọi môi trường.

## Ví dụ: mô hình đồ thị cho hệ thống đặt hàng

Giả sử một hệ thống thương mại điện tử có các thành phần:

- `orders-api`: tiếp nhận và quản lý đơn hàng.
- `catalog-api`: cung cấp thông tin sản phẩm.
- `Orders REST API v1`: API do `orders-api` cung cấp.
- `Catalog REST API v2`: API do `catalog-api` cung cấp.
- `orders-db`: lưu dữ liệu đơn hàng.
- `orders-events`: topic phát sự kiện đơn hàng.
- `shipping-worker`: nhận sự kiện để xử lý giao vận.
- `commerce-prod-cluster`: cluster chạy các workload production.
- `team-commerce` và `team-platform`: các nhóm sở hữu thành phần.

Một phần đồ thị có thể được biểu diễn như sau:

```mermaid
flowchart TD
    O[orders-api] -->|consumes API| CA[Catalog REST API v2]
    C[catalog-api] -->|provides| CA
    O -->|provides| OA[Orders REST API v1]
    O -->|writes to| DB[(orders-db)]
    O -->|publishes to| Q[(orders-events)]
    SW[shipping-worker] -->|subscribes to| Q
    O -->|runs on| K[commerce-prod-cluster]
    C -->|runs on| K
    SW -->|runs on| K
    O -. owned by .-> TO[team-commerce]
    C -. owned by .-> TO
    SW -. owned by .-> TO
    K -. operated by .-> TP[team-platform]
```

Đồ thị này thể hiện cả luồng gọi API, luồng message, lưu trữ dữ liệu, runtime và ownership. Khi `orders-db` gặp sự cố, truy vấn dependency ngược có thể tìm `orders-api` và các consumer phía sau. Khi `Catalog REST API v2` thay đổi, catalog có thể liệt kê `orders-api` là consumer cần đánh giá.

### Ví dụ khai báo metadata và quan hệ

Một mô hình khai báo đơn giản có thể dùng YAML. Cấu trúc cụ thể phụ thuộc catalog engine của tổ chức; ví dụ dưới đây nhằm minh họa các loại entity và relation:

```yaml
apiVersion: catalog.example.io/v1
kind: Service
metadata:
  name: orders-api
  title: Orders API
  owner: team-commerce
  system: commerce
spec:
  lifecycle: production
  tier: critical
  providesApis:
    - orders-rest-v1
  consumesApis:
    - catalog-rest-v2
  dependencies:
    - target: orders-db
      type: writes_to
      phase: runtime
      required: true
      environment: production
    - target: orders-events
      type: publishes_to
      phase: runtime
      required: true
      environment: production
  deployments:
    - target: commerce-prod-cluster
      type: runs_on
      environment: production
```

API có thể được khai báo riêng:

```yaml
apiVersion: catalog.example.io/v1
kind: API
metadata:
  name: orders-rest-v1
  title: Orders REST API v1
  owner: team-commerce
spec:
  type: openapi
  lifecycle: active
  definition: ./openapi/orders-v1.yaml
  provider: orders-api
  protocol: https
```

Khai báo consumer cho API khác có thể tham chiếu `catalog-rest-v2`. Catalog cần kiểm tra target có tồn tại, loại entity có phù hợp và provider đã công bố API đó. Nếu target không tồn tại hoặc sai loại, quan hệ không nên được âm thầm bỏ qua.

## Xây dựng và duy trì đồ thị từ nhiều nguồn dữ liệu

### Không phải mọi dữ liệu đều có cùng nguồn sự thật

Catalog thường tổng hợp thông tin từ nhiều hệ thống:

| Nguồn | Dữ liệu có thể cung cấp | Điểm cần lưu ý |
|---|---|---|
| Repository và file khai báo | Owner, system, API, quan hệ dự kiến, tài liệu | Có thể thiếu hoặc không còn khớp triển khai thực tế |
| CI/CD | Build, artifact, deployment và phiên bản | Cần liên kết pipeline với service ổn định |
| Kubernetes hoặc cloud inventory | Workload, cluster, database, network và trạng thái tài nguyên | Có thể chứa nhiều tài nguyên tạm hoặc không thuộc phạm vi catalog |
| API gateway hoặc service mesh | Provider, consumer và luồng giao tiếp quan sát được | Quan sát được traffic không luôn chứng minh quan hệ nghiệp vụ mong muốn |
| Observability | Trace, log, metric, dependency runtime | Dữ liệu phụ thuộc thời gian quan sát và sampling |
| Hệ thống quản lý nhóm | Owner, team, quyền và kênh liên hệ | Thông tin thành viên và quyền có thể thay đổi |
| Khai báo thủ công có kiểm duyệt | Quan hệ đặc thù hoặc phụ thuộc chưa tự phát hiện được | Cần người chịu trách nhiệm và ngày rà soát |

Nên xác định nguồn sự thật theo từng trường. Ví dụ, repository có thể là nguồn khai báo owner và API contract; hệ thống quản lý nhóm là nguồn chuẩn cho tên team; cloud inventory là nguồn xác minh tài nguyên thực tế; service mesh là nguồn quan sát kết nối runtime. Một nguồn duy nhất hiếm khi đúng nhất cho mọi thuộc tính.

### Kết hợp quan hệ khai báo và quan hệ quan sát

Quan hệ khai báo (*declared dependency*) thể hiện ý định hoặc kiến trúc được nhóm phát triển công bố. Quan hệ quan sát (*observed dependency*) được suy ra từ traffic, trace, cấu hình runtime hoặc hệ thống hạ tầng.

Hai loại dữ liệu bổ sung cho nhau:

- Quan hệ khai báo có thể mô tả dependency bắt buộc nhưng chưa có traffic trong khoảng thời gian quan sát.
- Quan hệ quan sát có thể phát hiện một kết nối thực tế chưa được đăng ký trong catalog.
- Một kết nối quan sát được có thể chỉ là health check, telemetry hoặc traffic quản trị, không phải dependency nghiệp vụ.
- Một quan hệ khai báo có thể đã lỗi thời sau khi service được tái cấu trúc.

Vì vậy, không nên tự động biến mọi kết nối quan sát được thành quan hệ chính thức. Hãy lưu nguồn, thời điểm quan sát, độ tin cậy và trạng thái xác nhận. Khi có sai khác, catalog có thể tạo cảnh báo để owner xác minh.

### Đồng bộ và đối soát dữ liệu

Một quy trình đồng bộ thường gồm:

1. Thu thập entity và relation từ các nguồn được cho phép.
2. Chuẩn hóa định danh, loại entity, tên trường và cách biểu diễn quan hệ.
3. Ghép các bản ghi về cùng một đối tượng bằng ID ổn định.
4. Kiểm tra tham chiếu, quyền sở hữu, schema và trạng thái vòng đời.
5. Đối soát dữ liệu mới với catalog hiện có.
6. Cập nhật thay đổi có nguồn gốc và lưu dấu thời gian.
7. Đánh dấu bản ghi cần xác minh hoặc hết hạn khi không còn được đồng bộ.

Không nên xóa ngay entity chỉ vì một lần đồng bộ không tìm thấy nó. Có thể nguồn dữ liệu đang lỗi, quyền truy cập bị thay đổi hoặc pipeline chưa hoàn tất. Cần phân biệt “không còn tồn tại”, “chưa quan sát được” và “không đồng bộ được”.

## Chất lượng dữ liệu và tính đúng của đồ thị

### Định danh ổn định và tham chiếu hợp lệ

Tên hiển thị có thể đổi, vì vậy entity cần một định danh ổn định. Ví dụ, `orders-api` có thể giữ ID `service:commerce/orders-api` ngay cả khi title thay đổi từ “Orders API” thành “Order Management API”. Các quan hệ nên tham chiếu ID thay vì dựa vào tên hiển thị hoặc URL dễ thay đổi.

Mỗi entity nên có tối thiểu:

- ID duy nhất và loại entity.
- Tên hiển thị, mô tả và system/domain liên quan.
- Owner có thể tra cứu được.
- Lifecycle và trạng thái catalog.
- Nguồn dữ liệu, thời điểm cập nhật và liên kết tài liệu phù hợp.

Mỗi relation nên có:

- Entity nguồn và entity đích.
- Loại quan hệ và hướng đọc.
- Ngữ cảnh áp dụng như runtime/build-time hoặc environment.
- Nguồn khai báo hoặc quan sát.
- Thời điểm cập nhật, trạng thái xác nhận và mức tin cậy nếu phù hợp.

### Kiểm tra quan hệ mồ côi và sai loại

Quan hệ mồ côi (*dangling reference*) xảy ra khi một relation trỏ tới entity không tồn tại hoặc đã bị xóa. Quan hệ sai loại xảy ra khi một relation như `provides_api` trỏ tới một database thay vì API.

Catalog cần kiểm tra tham chiếu khi nhập dữ liệu và định kỳ sau đó. Khi entity đích bị ngừng cung cấp, relation cần được rà soát và cập nhật theo vòng đời thay vì giữ một liên kết không còn ý nghĩa.

### Phát hiện chu trình phụ thuộc

Một chu trình trong đồ thị xuất hiện khi có thể đi theo các cạnh và quay lại nút ban đầu. Chu trình không phải lúc nào cũng sai. Hai service có thể gọi lẫn nhau trong một kiến trúc hợp lệ, dù điều đó có thể làm tăng độ phức tạp. Tuy nhiên, chu trình trong quan hệ triển khai hoặc khởi tạo có thể khiến thứ tự provision không xác định.

Do đó, việc kiểm tra chu trình phải xét loại quan hệ. Ví dụ:

- Chu trình `calls` có thể được cho phép nhưng cần đánh giá độ trễ, độ tin cậy và khả năng xử lý lỗi dây chuyền.
- Chu trình `provisioned_before` hoặc dependency dùng để xác định thứ tự tạo tài nguyên có thể là lỗi cần chặn.
- Chu trình `belongs_to` thường cho thấy mô hình phân cấp không hợp lệ nếu tổ chức yêu cầu cây phân cấp.

Không nên áp dụng một quy tắc “không có chu trình” cho mọi loại cạnh. Hãy xác định invariant riêng cho từng relation type.

### Theo dõi độ mới của dữ liệu

Một quan hệ phụ thuộc chỉ hữu ích khi còn đúng. Catalog nên theo dõi thời điểm cập nhật cuối, nguồn đồng bộ, thời gian hiệu lực hoặc hạn rà soát. Với quan hệ quan trọng được khai báo thủ công, owner có thể cần xác nhận định kỳ.

Khi dữ liệu quá cũ, hiển thị trạng thái như `stale` hoặc `needs_review` để người dùng hiểu độ tin cậy. Không nên âm thầm coi dữ liệu cũ là sự thật hiện tại.

## Truy vấn đồ thị để hỗ trợ công việc

Khi đã có entity và relation đáng tin cậy, catalog có thể hỗ trợ các truy vấn vượt ra ngoài việc tìm kiếm theo tên.

### Khám phá service và owner

Người dùng có thể tìm các service thuộc một system, các service do một team sở hữu hoặc các API mà một service cung cấp. Điều này giúp người mới hiểu cấu trúc hệ thống và tìm đúng nhóm để trao đổi.

### Tìm consumer khi API thay đổi

Khi `Catalog REST API v2` thay đổi schema hoặc chuẩn bị ngừng hỗ trợ, truy vấn các quan hệ `consumes_api` giúp xác định service đang dùng API đó. Có thể kết hợp thêm owner, môi trường triển khai và lifecycle để xác định nhóm cần thông báo và mức độ ưu tiên.

Không nên chỉ dựa vào traffic gần đây để kết luận không còn consumer. Một consumer có thể chỉ chạy theo lịch hoặc chỉ hoạt động khi có sự kiện hiếm. Quan hệ khai báo và dữ liệu quan sát cần được xem cùng nhau.

### Phân tích tác động sự cố

Nếu `orders-db` gặp sự cố, truy vấn ngược các quan hệ `reads_from` và `writes_to` tìm service phụ thuộc trực tiếp. Sau đó mở rộng bắc cầu để xác định API hoặc ứng dụng phía trên có thể bị ảnh hưởng. Đồ thị cũng cho biết owner, dashboard, runbook và kênh hỗ trợ liên quan.

Phạm vi ảnh hưởng kỹ thuật không đồng nghĩa với tác động kinh doanh. Một service có thể phụ thuộc vào database nhưng có cache hoặc chế độ suy giảm chức năng. Cần kết hợp quan hệ, criticality, fallback và dữ liệu vận hành để đánh giá mức ảnh hưởng.

### Hỗ trợ thay đổi hạ tầng

Trước khi bảo trì `commerce-prod-cluster`, đội nền tảng có thể truy vấn các workload và service đang chạy trên cluster, sau đó tìm API và ứng dụng liên quan. Điều này giúp xác định owner cần phối hợp, lịch triển khai phù hợp và thứ tự chuyển workload.

### Phân tích bảo mật và dữ liệu

Đồ thị có thể cho biết service nào truy cập database nhạy cảm, dùng secret manager nào, đi qua gateway nào và thuộc vùng triển khai nào. Kết hợp với metadata về data classification và policy, đội bảo mật có thể xác định các đường đi cần kiểm soát.

Không nên công bố mọi chi tiết topology cho mọi người dùng. Quan hệ nhạy cảm như network boundary, vị trí dữ liệu hoặc dependency bảo mật cần được lọc theo quyền. Catalog nên cung cấp đủ ngữ cảnh cho công việc hợp lệ mà không làm lộ thông tin có thể bị khai thác.

## Vòng đời entity và relation

Service và tài nguyên có thể được tạo, đổi owner, chuyển môi trường, ngừng triển khai hoặc xóa. Quan hệ cũng thay đổi khi service được tái cấu trúc hoặc API được thay phiên bản.

Một vòng đời catalog có thể gồm:

- **Proposed**: entity hoặc relation được đề xuất, chưa xác minh.
- **Active**: được công nhận và đang sử dụng.
- **Deprecated**: còn tồn tại nhưng không nên dùng cho tích hợp mới.
- **Retiring**: đang chuyển đổi hoặc chuẩn bị ngừng.
- **Retired**: không còn được cung cấp; giữ metadata cần thiết cho lịch sử và truy vết.

Khi một API bị retire, cần xác định consumer còn lại, công bố thời hạn chuyển đổi và cập nhật relation sau khi consumer di chuyển. Khi một service bị xóa, cần kiểm tra các resource hoặc API vẫn tham chiếu tới nó. Không nên xóa lịch sử quan hệ quan trọng nếu tổ chức cần truy vết sự cố hoặc thay đổi trước đây.

Owner là một phần thiết yếu của vòng đời. Khi nhóm giải thể hoặc chuyển giao dịch vụ, catalog cần yêu cầu owner mới hoặc đưa entity vào trạng thái cần tiếp nhận. Một entity không có owner khiến cảnh báo, yêu cầu thay đổi và sự cố khó được xử lý.

## Quyền truy cập và bảo vệ dữ liệu catalog

Catalog thường chứa thông tin kiến trúc, quan hệ giữa hệ thống, owner và tài nguyên. Đây là dữ liệu có giá trị cho vận hành nhưng cũng có thể nhạy cảm.

Một thiết kế phù hợp nên:

- Phân biệt quyền đọc metadata chung với quyền đọc chi tiết hạ tầng hoặc topology nhạy cảm.
- Kiểm tra quyền ở API truy vấn đồ thị, không chỉ ẩn thông tin ở giao diện.
- Giới hạn ai có thể tạo hoặc sửa relation, đặc biệt với quan hệ ownership, data access và production.
- Ghi audit khi thay đổi owner, dependency quan trọng, trạng thái API hoặc lifecycle.
- Không lưu credential, secret value hoặc dữ liệu cá nhân không cần thiết trong entity metadata.
- Áp dụng phân loại dữ liệu và quyền truy cập theo team, system hoặc environment khi cần.
- Kiểm tra dữ liệu đồng bộ từ nguồn ngoài trước khi đưa vào catalog.

Nếu catalog hỗ trợ tìm kiếm và duyệt quan hệ, quyền cần được áp dụng nhất quán cho cả entity và cạnh. Người dùng không có quyền đọc một entity không nên có thể suy ra chi tiết nhạy cảm của entity đó chỉ bằng cách truy vấn các quan hệ lân cận.

## Kiến trúc triển khai service catalog dạng đồ thị

Một kiến trúc tham khảo gồm các lớp sau:

```mermaid
flowchart TD
    S1[Repository và khai báo metadata] --> C[Collectors và connectors]
    S2[CI/CD và deployment] --> C
    S3[Cloud và Kubernetes inventory] --> C
    S4[API gateway và service mesh] --> C
    S5[Team và ownership directory] --> C
    C --> N[Chuẩn hóa và đối soát]
    N --> V[Schema, reference và policy validation]
    V --> G[(Catalog entity/relation store)]
    G --> Q[Graph query và impact analysis]
    Q --> P[Portal, API và công cụ vận hành]
    G --> A[Audit và freshness monitoring]
```

Collectors lấy dữ liệu từ các nguồn được cấp quyền. Lớp chuẩn hóa ánh xạ chúng về mô hình entity và relation chung. Validation kiểm tra schema, tham chiếu và quyền sở hữu. Catalog store lưu trạng thái đã đối soát. API truy vấn cung cấp các thao tác tìm kiếm, duyệt quan hệ và phân tích tác động cho Portal hoặc công cụ vận hành.

Không nhất thiết phải dùng một graph database chuyên dụng ngay từ đầu. Với quy mô nhỏ và số loại truy vấn giới hạn, cơ sở dữ liệu quan hệ cùng bảng entity/relation có thể đáp ứng tốt. Graph database hoặc graph engine chuyên biệt có thể phù hợp khi cần truy vấn nhiều bước, phân tích đường đi phức tạp hoặc xử lý lượng quan hệ lớn. Hãy lựa chọn theo mẫu truy vấn, quy mô dữ liệu, yêu cầu nhất quán và kỹ năng vận hành của đội ngũ.

Điều quan trọng là mô hình quan hệ có kiểu, định danh ổn định và quy tắc kiểm tra rõ ràng. Công nghệ lưu trữ có thể thay đổi khi nhu cầu truy vấn tăng lên.

## Các chỉ số chất lượng cho dependency catalog

Để biết đồ thị có đáng tin cậy và hữu ích hay không, có thể theo dõi:

| Chỉ số | Cách hiểu | Giá trị |
|---|---|---|
| Entity coverage | Tỷ lệ service hoặc resource thuộc phạm vi đã có trong catalog | Phát hiện vùng kiến trúc chưa được mô hình hóa |
| Ownership coverage | Tỷ lệ entity có owner hợp lệ | Biết ai chịu trách nhiệm khi cần hỗ trợ |
| Relationship coverage | Tỷ lệ service quan trọng có các dependency cần thiết được khai báo | Đánh giá mức đầy đủ của đồ thị |
| Reference validity | Tỷ lệ relation trỏ tới entity tồn tại và đúng loại | Phát hiện tham chiếu hỏng |
| Freshness | Tuổi dữ liệu kể từ lần xác minh hoặc đồng bộ gần nhất | Phát hiện dependency có nguy cơ lỗi thời |
| Declared/observed drift | Chênh lệch giữa quan hệ khai báo và quan sát | Tìm kết nối chưa đăng ký hoặc khai báo cũ |
| Query usefulness | Tỷ lệ truy vấn tác động hoặc khám phá trả về kết quả hữu ích | Đo giá trị thực tế cho người dùng |

Không nên tối ưu chỉ số bằng cách tạo nhiều relation hơn. Một đồ thị lớn nhưng nhiều cạnh sai hoặc không còn hiệu lực có thể làm phân tích tác động kém chính xác. Chất lượng, nguồn gốc và độ mới quan trọng hơn số lượng bản ghi.

## Những sai lầm thường gặp

- **Chỉ lưu danh sách service**: không thể biết service gọi API nào, lưu dữ liệu ở đâu hoặc chạy trên tài nguyên nào. Hãy bổ sung quan hệ có kiểu và hướng rõ ràng.
- **Dùng một quan hệ `depends_on` cho mọi thứ**: không phân biệt gọi API, đọc dữ liệu, chạy trên cluster hay thuộc system. Hãy định nghĩa relation type theo câu hỏi cần trả lời.
- **Gộp service với deployment**: mất khả năng biểu diễn nhiều môi trường và phiên bản đang chạy. Hãy tách service logic, deployment và runtime resource khi cần.
- **Coi traffic quan sát được là kiến trúc chính thức**: health check hoặc traffic quản trị có thể bị hiểu nhầm là dependency nghiệp vụ. Hãy giữ nguồn gốc và trạng thái xác nhận của quan hệ.
- **Chỉ dùng quan hệ khai báo**: dữ liệu có thể không theo kịp thay đổi runtime. Hãy đối chiếu với nguồn triển khai và observability phù hợp.
- **Không kiểm tra tham chiếu**: entity bị xóa hoặc đổi tên để lại quan hệ mồ côi. Hãy xác minh ID và lifecycle trước khi công bố.
- **Coi mọi chu trình là lỗi**: một số call graph có chu trình hợp lệ. Hãy áp dụng quy tắc theo loại quan hệ và mục đích sử dụng.
- **Không quản lý owner và freshness**: catalog nhanh chóng mất giá trị khi người chịu trách nhiệm hoặc dependency thay đổi. Hãy gắn owner, nguồn và thời điểm xác minh.
- **Công bố toàn bộ topology cho mọi người**: dữ liệu có thể làm lộ ranh giới bảo mật và hệ thống nhạy cảm. Hãy áp dụng quyền ở cả entity lẫn relation.
- **Đưa quá nhiều tài nguyên tạm vào catalog**: dữ liệu nhiễu làm người dùng khó tìm thành phần quan trọng. Hãy chọn phạm vi theo vòng đời và giá trị vận hành.

## Quy trình thực hành để mô hình hóa một dependency

Khi bổ sung một quan hệ mới, hãy làm theo trình tự:

1. **Xác định câu hỏi cần trả lời**: khám phá kiến trúc, phân tích sự cố, đánh giá thay đổi API hay bảo trì hạ tầng?
2. **Xác định hai đầu quan hệ**: entity nguồn và entity đích đã có ID ổn định chưa?
3. **Chọn relation type**: service gọi API, đọc database, phát message, chạy trên cluster hay thuộc system?
4. **Ghi ngữ cảnh**: runtime/build-time, môi trường, tính bắt buộc, criticality và fallback nếu có bằng chứng.
5. **Xác định nguồn dữ liệu**: khai báo từ repository, quan sát từ runtime hay xác nhận thủ công?
6. **Kiểm tra hợp lệ**: target tồn tại, đúng loại, owner hợp lệ và quan hệ không vi phạm invariant.
7. **Cập nhật và theo dõi**: lưu thời điểm, nguồn, trạng thái xác minh và quy trình rà soát.
8. **Kiểm chứng truy vấn**: thử dùng quan hệ trong một câu hỏi thực tế như “API này có consumer nào?” hoặc “Cluster này ảnh hưởng tới service nào?”.

Một dependency catalog có giá trị khi mô tả được cách các ứng dụng, API và tài nguyên hạ tầng liên kết với nhau bằng dữ liệu đáng tin cậy. Mô hình entity và relation rõ ràng giúp lập trình viên khám phá kiến trúc, đội nền tảng quản lý thay đổi và đội vận hành đánh giá tác động sự cố. Khi catalog có owner, nguồn gốc và vòng đời cho từng quan hệ, nó trở thành một bản đồ kiến trúc có thể sử dụng trong công việc hằng ngày thay vì một danh sách dịch vụ tĩnh.
