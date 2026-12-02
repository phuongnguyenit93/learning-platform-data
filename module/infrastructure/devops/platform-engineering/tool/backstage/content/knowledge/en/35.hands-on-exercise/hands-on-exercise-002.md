# Mô hình hóa hệ thống Java với Component, API, Resource và chủ sở hữu

Software Catalog của Backstage giúp đội nền tảng và lập trình viên trả lời nhanh những câu hỏi như: service này làm nhiệm vụ gì, ai chịu trách nhiệm, cung cấp API nào, phụ thuộc database hoặc message broker nào, và tài liệu kỹ thuật nằm ở đâu? Để Catalog hữu ích, metadata phải mô tả đúng ranh giới phần mềm và quan hệ giữa các thành phần, thay vì chỉ tạo một danh sách repository.

Bài thực hành này thuộc chương **Thực hành** của module DEVOPS_BACKSTAGE, nơi người học xây dựng developer portal bằng Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tìm hiểu phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Bài tập tập trung mô hình hóa một hệ thống Java bằng các entity **Component**, **API**, **Resource**, **System** và **Group**, đăng ký metadata vào Backstage Catalog, rồi xác minh ownership và dependency relations.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Phân biệt Component, API, Resource, System và Group trong Software Catalog.
2. Mô hình hóa một ứng dụng Java/Spring Boot cùng API và hạ tầng phụ thuộc.
3. Khai báo owner bằng entity reference tới Group hoặc User đã có trong Catalog.
4. Tạo quan hệ providesApis, dependsOn và system đúng ngữ nghĩa.
5. Đăng ký descriptor vào Catalog và kiểm tra kết quả trong giao diện Backstage.
6. Phát hiện lỗi entity reference, owner không tồn tại, descriptor trùng hoặc relation bị thiếu.
7. Duy trì metadata có owner, nguồn sự thật và quy trình cập nhật rõ ràng.

## 2. Kịch bản: Java Order Service

Bạn tham gia đội nền tảng của một tổ chức thương mại điện tử. Hệ thống có một service Java tên order-service, được xây dựng bằng Spring Boot. Service tiếp nhận yêu cầu tạo đơn, lưu dữ liệu vào PostgreSQL và phát event để các hệ thống xử lý tiếp theo nhận đơn hàng.

Phạm vi mô hình hóa:

| Thành phần | Vai trò | Entity trong Catalog |
| --- | --- | --- |
| order-service | Ứng dụng Java chạy production | Component |
| order-api | Hợp đồng HTTP mà service cung cấp | API |
| orders-db | Database lưu đơn hàng | Resource |
| order-events | Topic phát sự kiện đơn hàng | Resource |
| order-platform | Nhóm các thành phần thuộc luồng đặt hàng | System |
| team-commerce | Nhóm chịu trách nhiệm kỹ thuật | Group |

Sơ đồ quan hệ:

~~~mermaid
flowchart TD
    G["Group: team-commerce"] -->|owns| C["Component: order-service"]
    S["System: order-platform"] -->|contains| C
    C -->|provides| A["API: order-api"]
    C -->|depends on| D["Resource: orders-db"]
    C -->|depends on| Q["Resource: order-events"]
~~~

Trong Backstage, các quan hệ thường được suy ra từ reference trong spec; người học không tự khai báo danh sách relations vào descriptor. Catalog processor phân tích entity reference và tạo các relation tương ứng.

## 3. Hiểu đúng từng loại entity

### Component

Component đại diện một đơn vị phần mềm có thể nhận diện và quản lý độc lập, chẳng hạn service, website, library hoặc worker. Với bài tập này, order-service là một Component có:

- Tên và mô tả chức năng.
- Loại component, ví dụ service.
- Vòng đời, ví dụ production.
- Owner là một Group.
- System mà component thuộc về.
- API do component cung cấp.
- Resource mà component phụ thuộc.

Component mô tả phần mềm và metadata vận hành. Nó không tự tạo Kubernetes Deployment, VM hoặc database.

### API

API mô tả hợp đồng mà một component cung cấp hoặc tiêu thụ. Hợp đồng có thể dùng OpenAPI, AsyncAPI, GraphQL, gRPC hoặc định dạng phù hợp khác. Trong bài tập, order-api mô tả endpoint tạo đơn bằng OpenAPI.

API entity là metadata và contract trong Catalog. Việc tạo entity không tự triển khai endpoint hoặc bảo đảm service đang phục vụ đúng contract. Cần liên kết API với Component qua providesApis và duy trì định nghĩa đồng bộ với code.

### Resource

Resource đại diện một tài nguyên mà phần mềm sử dụng, ví dụ database, bucket, queue, topic, cache hoặc cluster. Bài tập tạo hai Resource:

- orders-db: PostgreSQL database.
- order-events: Kafka topic.

Resource mô tả tài nguyên và quan hệ phụ thuộc. Nó không provision database/topic, không cấp credential và không chứng minh tài nguyên đang healthy.

### Group và owner

Group biểu diễn một nhóm người trong tổ chức, ví dụ team-commerce. Trường owner trên Component, API hoặc Resource trỏ tới entity Group hoặc User trong Catalog.

Với service production, dùng Group làm owner thường phù hợp hơn một cá nhân vì trách nhiệm được duy trì khi thành viên chuyển nhóm hoặc nghỉ việc. Group cần được đăng ký và đồng bộ với nguồn danh tính/tổ chức theo quy trình của đơn vị.

**Owner là metadata trách nhiệm, không phải cơ chế cấp quyền.** Khai báo owner trỏ tới team-commerce không tự cấp quyền deploy, đọc secret hoặc quản trị database. Authorization vẫn phải được thực thi bởi hệ thống IAM, RBAC và policy tương ứng.

### System

System nhóm các Component, API và Resource có cùng mục tiêu nghiệp vụ. order-platform giúp người dùng nhìn thấy các thành phần cùng tham gia luồng đặt hàng. System có owner riêng, thường là nhóm chịu trách nhiệm tổng thể.

## 4. Cấu trúc thư mục metadata

Trong repository ví dụ, tạo các descriptor riêng:

~~~text
order-service/
  catalog-info.yaml
  pom.xml
  src/
    main/
      java/
  docs/
    index.md

platform-catalog/
  org/
    team-commerce.yaml
  systems/
    order-platform.yaml
  apis/
    order-api.yaml
  resources/
    orders-db.yaml
    order-events.yaml
~~~

catalog-info.yaml mô tả Component của repository ứng dụng. Các entity dùng chung như Group, System, API và Resource có thể được quản lý trong repository catalog của tổ chức. Có thể tổ chức file khác đi, miễn là mọi descriptor được đăng ký vào Catalog và reference trỏ đúng entity.

Không đưa mật khẩu database, token, private key hoặc connection string chứa credential vào descriptor. Catalog metadata có thể được hiển thị cho nhiều người dùng portal.

## 5. Tạo Group làm owner

Tạo file org/team-commerce.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-commerce
  namespace: default
  description: Nhóm phát triển và vận hành luồng thương mại điện tử
spec:
  type: team
  profile:
    displayName: Commerce Team
    email: commerce-team@example.com
  children: []
~~~

Giải thích:

- kind: Group khai báo một nhóm trong Catalog.
- metadata.name là định danh của entity.
- metadata.namespace đặt entity trong namespace default.
- spec.type mô tả loại nhóm, ví dụ team.
- profile chứa thông tin hiển thị.
- children: [] thể hiện nhóm hiện chưa khai báo nhóm con.

Email trong ví dụ dùng domain dành cho minh họa. Khi triển khai thực tế, lấy thông tin từ directory hoặc nguồn tổ chức đã được phê duyệt; không tạo Group giả để làm cho owner reference hết lỗi.

Nếu tổ chức đã có Group đồng bộ từ LDAP, GitHub, Microsoft Entra ID hoặc nguồn identity khác, hãy dùng đúng entity reference hiện có thay vì tạo bản sao team-commerce.

## 6. Tạo System cho luồng đặt hàng

Tạo file systems/order-platform.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: order-platform
  namespace: default
  description: Hệ thống tiếp nhận và xử lý đơn hàng
spec:
  owner: group:default/team-commerce
~~~

System giúp nhóm các thành phần có quan hệ nghiệp vụ. Owner của System có thể là nhóm chịu trách nhiệm end-to-end; từng Component vẫn có thể có owner riêng nếu tổ chức phân chia trách nhiệm theo service.

## 7. Khai báo API bằng OpenAPI

Tạo file apis/order-api.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: order-api
  namespace: default
  description: API tạo và truy vấn đơn hàng
spec:
  type: openapi
  lifecycle: production
  owner: group:default/team-commerce
  definition: |
    openapi: 3.0.3
    info:
      title: Order API
      version: 1.0.0
    paths:
      /orders:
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
              description: Đơn hàng đã được tạo
            '400':
              description: Dữ liệu yêu cầu không hợp lệ
    components:
      schemas:
        CreateOrderRequest:
          type: object
          required:
            - customerId
            - items
          properties:
            customerId:
              type: string
            items:
              type: array
              items:
                type: object
                required:
                  - sku
                  - quantity
                properties:
                  sku:
                    type: string
                  quantity:
                    type: integer
                    minimum: 1
~~~

spec.definition là nội dung hợp đồng được lưu dưới dạng chuỗi YAML. spec.type: openapi cho biết định dạng. Nếu service dùng AsyncAPI cho Kafka event, có thể tạo API entity riêng với type phù hợp và definition tương ứng; không mô tả event contract như REST API chỉ để dùng chung một loại.

Khi API thay đổi, cập nhật contract cùng quy trình review với code. Kiểm tra breaking change, version, owner và các consumer liên quan. Một descriptor hợp lệ về cú pháp vẫn có thể mô tả sai API đang chạy.

## 8. Khai báo Resource cho PostgreSQL và Kafka

Tạo file resources/orders-db.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  namespace: default
  description: PostgreSQL database lưu thông tin đơn hàng
spec:
  type: database
  owner: group:default/team-commerce
  system: system:default/order-platform
~~~

Tạo file resources/order-events.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: order-events
  namespace: default
  description: Kafka topic phát sự kiện vòng đời đơn hàng
spec:
  type: kafka-topic
  owner: group:default/team-commerce
  system: system:default/order-platform
~~~

Giá trị spec.type của Resource là loại tài nguyên theo quy ước của tổ chức; các giá trị như database, kafka-topic, bucket hoặc cache cần được dùng nhất quán. Không đặt URI có credential hoặc thông tin nhạy cảm trong metadata. Nếu cần liên kết tới dashboard hoặc tài liệu, dùng annotation/link không chứa bí mật.

## 9. Tạo Component cho Java Order Service

Trong repository order-service, tạo catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-service
  namespace: default
  title: Java Order Service
  description: Spring Boot service tiếp nhận và xử lý đơn hàng
  tags:
    - java
    - spring-boot
    - orders
  annotations:
    github.com/project-slug: acme/order-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-commerce
  system: system:default/order-platform
  providesApis:
    - api:default/order-api
  dependsOn:
    - resource:default/orders-db
    - resource:default/order-events
~~~

Giải thích các trường quan trọng:

- metadata.name: tên định danh ổn định của Component.
- metadata.title: tên thân thiện để hiển thị.
- metadata.description: chức năng chính của service.
- metadata.tags: từ khóa giúp tìm kiếm và phân loại.
- github.com/project-slug: annotation tích hợp repository với GitHub provider/plugin nếu hệ thống đã cấu hình.
- spec.type: service: loại Component.
- spec.lifecycle: production: vòng đời của service.
- spec.owner: Group chịu trách nhiệm.
- spec.system: System chứa Component.
- spec.providesApis: API mà service cung cấp.
- spec.dependsOn: Resource mà service phụ thuộc.

Nếu Component tiêu thụ API của một service khác, có thể bổ sung consumesApis với entity reference thật:

~~~yaml
  consumesApis:
    - api:default/customer-api
~~~

Chỉ thêm reference khi api:default/customer-api đã được đăng ký và là API mà service thực sự gọi. Một reference sai hoặc không tồn tại sẽ tạo quan hệ thiếu hoặc cảnh báo processing; không thêm tên API giả để sơ đồ Catalog trông đầy đủ.

## 10. Hiểu entity reference và namespace

Entity reference đầy đủ có dạng:

~~~text
<kind>:<namespace>/<name>
~~~

Ví dụ:

| Reference | Ý nghĩa |
| --- | --- |
| group:default/team-commerce | Group team-commerce trong namespace default |
| system:default/order-platform | System order-platform |
| component:default/order-service | Component order-service |
| api:default/order-api | API order-api |
| resource:default/orders-db | Resource orders-db |

Nếu bỏ namespace trong một số trường hợp, Catalog có thể dùng namespace mặc định default. Trong bài thực hành, dùng reference đầy đủ để giảm nhầm lẫn khi tổ chức có nhiều namespace.

Entity reference phân biệt kind, namespace và name. Một Component có tên order-service không phải cùng entity với Resource hoặc API cùng tên. Đặt tên nhất quán và tránh tạo hai entity trùng định danh.

## 11. Đăng ký descriptor vào Software Catalog

Backstage chỉ hiển thị entity sau khi descriptor được một Catalog location/provider đưa vào hệ thống và processor xử lý thành công.

Có một số cách đăng ký phổ biến:

### Cách A — Catalog Import

1. Mở Backstage portal.
2. Vào Catalog và chọn chức năng import/register component theo cấu hình portal.
3. Cung cấp URL repository chứa catalog-info.yaml.
4. Xem trước entity và các lỗi validation nếu có.
5. Xác nhận đăng ký theo quyền được cấp.
6. Mở Component vừa đăng ký và kiểm tra owner, API, Resource và System.

Catalog Import thường phù hợp để developer đăng ký repository mới. Quy trình thực tế có thể khác tùy plugin, provider và policy của tổ chức.

### Cách B — Static catalog locations

Với catalog do platform team quản lý, có thể khai báo các location trong cấu hình Backstage:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/org/team-commerce.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/systems/order-platform.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/apis/order-api.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/resources/orders-db.yaml
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/resources/order-events.yaml
    - type: url
      target: https://github.com/acme/order-service/blob/main/catalog-info.yaml
~~~

Đây là cấu hình minh họa. URL phải trỏ tới descriptor mà backend Catalog có thể truy cập; repository private cần integration/credentials phù hợp. Không đưa access token vào URL. Trong tổ chức lớn, có thể dùng GitHub/GitLab discovery provider hoặc nguồn đồng bộ directory thay vì khai báo thủ công từng file.

### Cách C — Discovery provider

Discovery provider quét repository theo quy tắc đã cấu hình và tìm descriptor như catalog-info.yaml. Cách này giảm thao tác đăng ký thủ công nhưng cần kiểm soát repository scope, branch, path, ownership và quyền import.

Không bật discovery toàn bộ tổ chức nếu chưa xác định chính sách trust. Một repository không đáng tin có thể khai báo metadata gây nhầm lẫn hoặc đưa thông tin không phù hợp vào portal.

## 12. Xác minh kết quả trong giao diện Catalog

Sau khi các descriptor được đăng ký và xử lý:

1. Tìm order-service trong Catalog.
2. Mở trang Component.
3. Kiểm tra title, description, type, lifecycle và tags.
4. Kiểm tra Owner hiển thị Commerce Team.
5. Mở liên kết owner để xác nhận Group tồn tại.
6. Kiểm tra System là order-platform.
7. Kiểm tra API được cung cấp là order-api.
8. Kiểm tra Dependencies có orders-db và order-events.
9. Mở từng API/Resource để kiểm tra metadata và owner.
10. Xem relation graph để xác nhận quan hệ hai chiều được Catalog suy ra.

Nếu Catalog hiển thị processing error, mở chi tiết lỗi và sửa nguồn descriptor. Không chỉ sửa entity trong database Catalog vì lần refresh tiếp theo sẽ đọc lại nguồn metadata.

## 13. Xác minh qua Catalog API

Trong môi trường phát triển, có thể đọc entity qua Catalog REST API. Ví dụ với Backstage chạy tại http://localhost:7007:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/component/default/order-service
~~~

Đọc API entity:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/api/default/order-api
~~~

Đọc Resource:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/resource/default/orders-db
~~~

Đọc Group owner:

~~~bash
curl -sS \
  http://localhost:7007/api/catalog/entities/by-name/group/default/team-commerce
~~~

Các URL trên là ví dụ cho instance local. Với portal có authentication, dùng cơ chế xác thực được cấu hình và không ghi token vào shell history hoặc tài liệu. Catalog API response có thể chứa relations; dùng các relation này để kiểm tra owner, system, API và dependency.

Một kết quả Component mong đợi có các quan hệ tương đương:

~~~json
{
  "kind": "Component",
  "metadata": {
    "name": "order-service",
    "namespace": "default"
  },
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/team-commerce"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/order-platform"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/order-api"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/orders-db"
    }
  ]
}
~~~

JSON chỉ minh họa một phần response. Catalog có thể trả thêm relation tới order-events và metadata khác; thứ tự các relation không nên được dùng làm điều kiện kiểm tra.

## 14. Kiểm tra lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Owner hiển thị Unknown hoặc reference không resolve | Group chưa được đăng ký hoặc sai namespace/name | Đăng ký Group từ nguồn đúng và sửa reference |
| Component không hiển thị API | providesApis sai ref hoặc API entity chưa được ingest | Kiểm tra API entity và entity reference |
| Resource không xuất hiện trong Dependencies | Resource chưa đăng ký hoặc dependsOn sai kind/name | Kiểm tra Resource descriptor và reference |
| System không liên kết với Component | spec.system sai reference hoặc System chưa tồn tại | Kiểm tra System entity và namespace |
| Entity processing error | YAML sai cấu trúc, schema field không hợp lệ hoặc annotation sai | Đọc processing error và sửa descriptor nguồn |
| Có hai entity cùng định danh | Nhiều location/provider khai báo cùng kind/namespace/name | Chọn một nguồn sự thật và loại bỏ đăng ký trùng |
| Entity cũ không cập nhật | Refresh/discovery chưa chạy hoặc nguồn metadata chưa đổi | Kiểm tra location/provider và refresh state |
| API page không hiển thị definition đúng | spec.type/definition không khớp hoặc contract chưa cập nhật | Kiểm tra OpenAPI và đồng bộ với code |

### Checklist debug theo thứ tự

1. Xác nhận descriptor có được đăng ký làm location không.
2. Kiểm tra processing status và lỗi parser/schema.
3. Kiểm tra apiVersion, kind, metadata.name, metadata.namespace.
4. Kiểm tra mọi reference trong owner, system, providesApis, dependsOn.
5. Xác nhận entity được tham chiếu thực sự tồn tại.
6. Kiểm tra namespace mặc định và chính tả.
7. Kiểm tra provider/discovery có ghi đè hoặc tạo duplicate không.
8. Refresh và xác minh qua Catalog API/UI.

## 15. Metadata ownership có trách nhiệm

Owner giúp người dùng biết ai có thể trả lời câu hỏi, xử lý sự cố hoặc quyết định thay đổi. Metadata owner chỉ có giá trị khi được duy trì.

### Quy tắc đề xuất

- Production Component phải có owner là Group hoặc User hợp lệ.
- Ưu tiên Group cho service có vòng đời dài.
- Group cần có profile và thành viên được đồng bộ từ nguồn tin cậy.
- API/Resource có thể có owner riêng nếu trách nhiệm khác Component.
- Owner của System nên là nhóm chịu trách nhiệm end-to-end.
- Khi đổi team, cập nhật metadata qua pull request hoặc nguồn đồng bộ chính thức.
- Định kỳ rà soát entity không có owner hoặc owner không còn hoạt động.

### Không dùng owner để thay IAM

Các ví dụ sau không đúng:

- Gán owner cho một Group rồi cho rằng mọi thành viên Group tự động có quyền deploy.
- Cho phép người dùng sửa catalog-info.yaml để tự nhận quyền production.
- Dùng trường owner làm điều kiện duy nhất để cấp quyền đọc secret.
- Đưa danh sách credential vào profile hoặc annotation.

Hãy dùng Backstage permission framework và hệ thống IAM/RBAC để thực thi authorization. Catalog owner hỗ trợ accountability và điều hướng tới nhóm chịu trách nhiệm.

## 16. Giữ Catalog metadata đồng bộ với Java repository

Metadata nhanh chóng lỗi thời nếu chỉ được tạo một lần. Đưa catalog-info.yaml vào cùng repository với code giúp thay đổi ownership, API hoặc dependency được review cùng thay đổi phần mềm.

Quy trình đề xuất:

1. Lưu catalog-info.yaml ở root repository.
2. Yêu cầu pull request khi thay đổi owner, API hoặc dependency.
3. Review thay đổi metadata bởi service owner/platform team.
4. Chạy kiểm tra YAML/schema/reference trong CI nếu tổ chức có validator.
5. Dùng Catalog provider/discovery để cập nhật entity từ repository.
6. Theo dõi processing errors và entity orphan.
7. Định kỳ đối chiếu API definition với OpenAPI được build/publish.

Nếu API contract được sinh từ source code hoặc build artifact, xác định rõ nguồn sự thật và cách cập nhật Catalog. Tránh chỉnh tay một bản OpenAPI trong portal rồi để contract trong code khác biệt.

### Metadata và runtime inventory

Catalog mô tả trạng thái được khai báo. Nó không nhất thiết phản ánh mọi Pod, instance hoặc database runtime đang chạy. Nếu cần runtime inventory, tích hợp Kubernetes plugin, cloud provider hoặc hệ thống quan sát tương ứng; giữ ranh giới giữa metadata khai báo và dữ liệu runtime.

## 17. Mở rộng mô hình khi hệ thống lớn hơn

Khi hệ thống có thêm service, có thể mở rộng:

- customer-service với API khách hàng.
- payment-service với API thanh toán.
- inventory-service với database hoặc Resource riêng.
- AsyncAPI entity cho event contract.
- Resource cho cache, bucket hoặc queue.
- Domain để nhóm các System theo lĩnh vực nghiệp vụ.
- Group con theo team hoặc squad nếu tổ chức cần.

Không tạo entity cho mọi thư viện hoặc bảng database nếu điều đó không giúp người dùng hiểu ownership, dependency hoặc vận hành. Catalog cần đủ chi tiết để tìm kiếm và điều phối, nhưng tránh biến thành bản sao đầy nhiễu của toàn bộ hạ tầng.

### Khi nào tạo Component mới?

Tạo Component khi đơn vị phần mềm có identity, owner, lifecycle hoặc release boundary có ý nghĩa riêng. Không tạo Component mới chỉ vì một package Java hoặc class được tách ra.

### Khi nào tạo Resource?

Tạo Resource khi tài nguyên có ownership, dependency hoặc vòng đời cần tra cứu. Không dùng Resource để mô tả một cấu hình nhỏ không có ý nghĩa độc lập.

### Khi nào tạo API?

Tạo API entity khi hợp đồng được consumer sử dụng hoặc cần discover, review và version. Không tạo API entity chỉ để lưu URL nội bộ không có contract.

## 18. Bài thực hành từng bước

### Phần A — Chuẩn bị mô hình

1. Xác định repository Java order-service.
2. Xác định team sở hữu và kiểm tra Group có trong Catalog chưa.
3. Xác định System nghiệp vụ.
4. Liệt kê API service cung cấp.
5. Liệt kê Resource service phụ thuộc.
6. Xác định namespace và quy ước đặt tên entity.

### Phần B — Tạo descriptor

1. Tạo hoặc xác nhận Group team-commerce.
2. Tạo System order-platform.
3. Tạo API order-api với OpenAPI definition.
4. Tạo Resource orders-db.
5. Tạo Resource order-events.
6. Tạo Component order-service và khai báo owner, system, API, dependencies.

### Phần C — Đăng ký Catalog

1. Đăng ký Group và System.
2. Đăng ký API và Resource.
3. Đăng ký Component từ repository Java.
4. Chờ Catalog processor xử lý.
5. Mở trang entity và kiểm tra processing status.

### Phần D — Xác minh quan hệ

1. Mở Component và xác minh owner.
2. Mở Group và xác minh Component thuộc sở hữu.
3. Mở System và xác minh Component thuộc hệ thống.
4. Mở API và xác minh owner/definition.
5. Mở từng Resource và xác minh owner/system.
6. Xem relation graph và đối chiếu các reference trong YAML.
7. Gọi Catalog API để kiểm tra relation nếu cần.

### Phần E — Thử lỗi có kiểm soát

1. Tạm đổi owner reference sang Group không tồn tại trong branch thực hành.
2. Quan sát processing error và ghi lại thông báo.
3. Khôi phục reference đúng.
4. Thử đổi dependsOn sang sai kind hoặc sai namespace.
5. Xác minh relation không resolve.
6. Khôi phục descriptor và xác nhận Catalog trở lại trạng thái đúng.

Thực hiện thử lỗi trên môi trường phát triển hoặc branch riêng. Không làm hỏng metadata production hoặc xóa Group đang được nhiều service sử dụng.

## 19. Bảng kiểm nghiệm thu

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Group | team-commerce tồn tại và có profile/owner phù hợp |
| System | order-platform tồn tại và có owner hợp lệ |
| Component | order-service được Catalog ingest thành công |
| API | order-api tồn tại, có OpenAPI definition và owner |
| Resource database | orders-db tồn tại, type database |
| Resource event | order-events tồn tại, type kafka-topic |
| Ownership | Component/API/Resource trỏ đúng Group |
| System relation | Component và Resource được gắn đúng System |
| API relation | Component có providesApi tới order-api |
| Dependency relation | Component có dependsOn tới hai Resource |
| Traceability | Descriptor có nguồn repository rõ ràng |
| Security | Không có secret hoặc credential trong metadata |
| Maintainability | Owner và quy trình cập nhật metadata được xác định |

### Bằng chứng cần lưu

- Các descriptor YAML đã được review.
- URL/location nguồn được đăng ký.
- Catalog processing status.
- Ảnh chụp hoặc link tới trang Component, API, Resource và Group.
- Catalog API response hoặc relation graph.
- Kết quả thử lỗi reference và khôi phục.
- Người/nhóm chịu trách nhiệm duy trì metadata.

## 20. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Không khai báo owner | Không biết nhóm chịu trách nhiệm | Dùng Group/User reference hợp lệ |
| Owner trỏ tới Group không tồn tại | Relation ownership không resolve | Đăng ký Group trước hoặc đồng bộ directory |
| Dùng tên team tự do thay entity reference | Catalog không tạo ownership relation | Dùng group:namespace/name |
| Nghĩ owner là quyền deploy | Gán nhầm accountability với authorization | Dùng IAM/RBAC/permission framework |
| Không liên kết API với Component | Người dùng không biết service cung cấp API nào | Khai báo providesApis/consumesApis |
| Khai báo dependency bằng mô tả văn bản | Không tạo relation có thể truy vấn | Dùng dependsOn với entity reference |
| Đưa secret vào annotation | Lộ credential qua Catalog | Chỉ lưu metadata/reference không nhạy cảm |
| Tạo entity trùng từ nhiều location | Duplicate/conflict và khó xác định nguồn sự thật | Chỉ định một owner/source authoritative |
| Metadata không cập nhật theo code | Portal trở nên sai lệch | Review descriptor cùng pull request và CI |
| Tạo quá nhiều entity vụn | Catalog khó tìm kiếm và bảo trì | Chỉ mô hình hóa đơn vị có ý nghĩa ownership/dependency |

## 21. Kết quả cần đạt

Hoàn thành bài thực hành khi người học có thể mở Backstage Catalog và điều hướng từ Java order-service tới:

- Group team-commerce chịu trách nhiệm.
- System order-platform chứa service.
- API order-api với hợp đồng OpenAPI.
- Resource orders-db và order-events mà service phụ thuộc.

Người học cũng phải giải thích được quan hệ nào được suy ra từ từng field YAML, vì sao owner không thay thế IAM, và cách xử lý khi entity reference không tồn tại.

Software Catalog có giá trị khi metadata phản ánh đúng phần mềm, hợp đồng, tài nguyên và trách nhiệm của tổ chức. Một mô hình Component/API/Resource rõ ràng giúp developer khám phá service, hiểu dependency và tìm đúng owner; việc đăng ký descriptor, xác minh relation và duy trì nguồn metadata có review biến Catalog thành bản đồ vận hành đáng tin cậy cho developer portal.
