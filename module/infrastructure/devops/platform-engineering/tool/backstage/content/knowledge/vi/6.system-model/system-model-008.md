# Đọc catalog graph và kiểm tra quan hệ hai chiều

## 1. Mục tiêu bài học

Software Catalog của Backstage không chỉ liệt kê service. Mỗi entity còn liên kết với những entity khác: một Component thuộc System nào, do Group nào sở hữu, cung cấp API nào, tiêu thụ API nào và phụ thuộc Resource nào. Khi các liên kết được xử lý đầy đủ, người phát triển có thể nhìn thấy **catalog graph** — đồ thị mô tả cấu trúc và quan hệ của phần mềm trong tổ chức.

Trong module **DEVOPS_BACKSTAGE**, đồ thị này là lớp ngữ cảnh chung cho developer portal. Người dùng có thể bắt đầu từ một service, lần đến nhóm chịu trách nhiệm, hệ thống nghiệp vụ, API và tài nguyên liên quan; từ Group có thể đi ngược lại để tìm các service nhóm sở hữu. Software Templates có thể tạo metadata và quan hệ ngay khi khởi tạo repository, còn TechDocs và plugin DevOps có thể gắn trải nghiệm của mình với cùng entity.

Bài học tập trung vào việc **đọc hướng của quan hệ và kiểm tra cặp quan hệ đối ứng**. Sau bài này, bạn có thể:

- Phân biệt node (entity) và edge (relation) trong Catalog graph.
- Đọc cấu trúc relations gồm type và targetRef.
- Hiểu các cặp quan hệ như ownedBy/ownerOf, partOf/hasPart, dependsOn/dependencyOf.
- Tạo một graph nhỏ từ metadata của Component, System, Domain, API, Resource và Group.
- Kiểm tra quan hệ ở cả entity nguồn và entity đích qua giao diện hoặc Catalog API.
- Khoanh vùng lỗi khi entity có metadata nhưng relation không xuất hiện hoặc chỉ nhìn thấy một chiều.

## 2. Catalog graph là gì?

### 2.1. Node và edge

Catalog graph có hai thành phần:

- **Node (đỉnh):** một entity đã được Catalog nhận diện, ví dụ `component:default/payments-api`, `system:default/checkout`, `group:default/payments`.
- **Edge (cạnh):** một relation mô tả mối liên hệ có hướng giữa hai entity, ví dụ Component `payments-api` có relation `ownedBy` trỏ tới Group `payments`.

Một edge có thể được biểu diễn bằng bộ ba:

```text
(source entity) -- relation type --> (target entity)
```

Ví dụ:

```text
component:default/payments-api
    -- ownedBy -->
group:default/payments
```

Điều đó có nghĩa là Component `payments-api` được Group `payments` sở hữu theo metadata Catalog. Khi đọc đồ thị, hãy xác định đủ ba yếu tố: **entity nguồn**, **loại relation** và **entity đích**. Chỉ nhìn thấy hai tên entity chưa đủ để kết luận chúng có quan hệ gì.

### 2.2. Graph được tạo từ metadata

Catalog graph được hình thành từ entity descriptors, các reference trong spec và kết quả xử lý của Catalog. Ví dụ, khi Component khai báo:

```yaml
spec:
  owner: group:default/payments
  system: system:default/checkout
```

Catalog có thể tạo các relation từ Component tới Group và System. Khi entity đích được ingest và tham chiếu phân giải thành công, Catalog xử lý quan hệ để entity liên quan cũng có thể biểu diễn chiều ngược.

Graph là **mô hình quan hệ metadata** mà Catalog cung cấp. Không nên hiểu nó là một graph database riêng bắt buộc phải triển khai. Backstage lưu trữ entity qua Catalog backend và database service; quan hệ được xây dựng, lưu cùng dữ liệu entity và cung cấp qua Catalog API để frontend/plugin hiển thị.

### 2.3. Entity reference xác định node

Entity thường được định danh bằng:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

| Entity reference | Node |
| --- | --- |
| `component:default/payments-api` | Component triển khai API thanh toán |
| `group:default/payments` | Nhóm chịu trách nhiệm |
| `system:default/checkout` | Hệ thống checkout |
| `domain:default/commerce` | Miền nghiệp vụ thương mại |
| `api:default/payments-api` | Hợp đồng API |
| `resource:default/payments-db` | Database Resource |

kind, namespace và name cùng xác định entity. Nếu dùng sai namespace hoặc tham chiếu đến một tên không tồn tại, Catalog không thể tạo liên kết như mong đợi. Trong các ví dụ của bài, entity không khai báo namespace nên dùng namespace mặc định `default`.

## 3. Quan hệ hai chiều: hiểu đúng hướng

### 3.1. Hai chiều không phải hai khai báo độc lập

Một relation có hướng. Ví dụ, Component có relation `ownedBy` tới Group:

```text
Component -- ownedBy --> Group
```

Từ góc nhìn của Group, relation đối ứng là `ownerOf`:

```text
Group -- ownerOf --> Component
```

Đây là hai cách nhìn về cùng một mối quan hệ. Thông thường, người khai báo chỉ cần mô tả metadata ở entity nguồn theo schema của kind; Catalog processing/stitching sẽ tạo và biểu diễn các relation đối ứng. **Không tự khai báo cả hai chiều như hai dependency riêng** nếu schema đã định nghĩa một quan hệ chuẩn.

Khi kiểm tra, hãy mở cả hai entity và xác minh relation ở cả hai phía. Nếu Component cho biết `ownedBy` Group nhưng Group không thể lần ra `ownerOf` Component, hãy kiểm tra trạng thái processing, việc ingest entity đích và các lỗi quan hệ thay vì thêm một khai báo ngược tùy tiện.

### 3.2. Các cặp relation phổ biến

| Relation từ entity nguồn | Relation đối ứng ở entity đích | Ý nghĩa |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | Component/API/Resource do User hoặc Group sở hữu |
| `partOf` | `hasPart` | Entity là một phần của System hoặc Domain |
| `dependsOn` | `dependencyOf` | Entity nguồn phụ thuộc entity đích |
| `providesApi` | `apiProvidedBy` | Component cung cấp API |
| `consumesApi` | `apiConsumedBy` | Component sử dụng API |
| `memberOf` | `hasMember` | User hoặc Group là thành viên của Group |
| `childOf` | `parentOf` | Group con thuộc Group cha |

Tên relation thể hiện **góc nhìn và hướng đi**, không phải hai hành động khác nhau. Ví dụ, nếu Component A `dependsOn` Resource B, thì B có thể được nhìn từ chiều ngược là `dependencyOf` A. Điều này không có nghĩa Resource B tự khai báo một dependency mới.

Một số relation còn phụ thuộc kind và schema cụ thể. Hãy kiểm tra entity descriptor, relation do Catalog trả về và tài liệu System Model khi bổ sung loại entity mới hoặc custom processor.

### 3.3. Đọc chiều của các relation quan trọng

- `ownedBy`: bắt đầu từ phần mềm, đi đến nhóm/người chịu trách nhiệm.
- `ownerOf`: bắt đầu từ nhóm/người, đi đến phần mềm mà họ sở hữu.
- `partOf`: đi từ thành phần lên System/Domain bao chứa nó.
- `hasPart`: đi từ System/Domain xuống thành phần bên trong.
- `dependsOn`: đi từ thành phần phụ thuộc sang API/Resource/Component mà nó cần.
- `dependencyOf`: đi từ dependency trở lại các entity sử dụng nó.
- `providesApi`: đi từ Component cung cấp sang API.
- `apiProvidedBy`: đi từ API về Component cung cấp.
- `consumesApi`: đi từ Component sử dụng sang API.
- `apiConsumedBy`: đi từ API đến các Component tiêu thụ nó.

Hãy luôn đọc theo mẫu “A có relation X tới B”. Cách diễn đạt này loại bỏ sự mơ hồ khi giao diện vẽ mũi tên theo một hướng hoặc khi bạn nhìn relation từ trang entity đích.

## 4. Mô hình ví dụ: hệ thống checkout

Giả sử doanh nghiệp có Domain `commerce`, System `checkout`, Component `payments-api`, API `payments-api`, Component `checkout-web`, Resource `payments-db` và Group `payments`.

```mermaid
flowchart TB
    D["Domain: commerce"]
    S["System: checkout"]
    C["Component: payments-api"]
    W["Component: checkout-web"]
    A["API: payments-api"]
    R["Resource: payments-db"]
    G["Group: payments"]

    S -->|"partOf"| D
    C -->|"partOf"| S
    W -->|"partOf"| S
    C -->|"ownedBy"| G
    C -->|"providesApi"| A
    W -->|"consumesApi"| A
    C -->|"dependsOn"| R
```

Trong đồ thị này:

- `payments-api` là một phần của `checkout`.
- `checkout-web` cũng là một phần của `checkout`.
- `payments-api` được Group `payments` sở hữu.
- `payments-api` cung cấp API `payments-api`.
- `checkout-web` tiêu thụ API đó.
- `payments-api` phụ thuộc Resource `payments-db`.
- System `checkout` là một phần của Domain `commerce`.

Khi nhìn từ chiều ngược, Group `payments` có thể lần tới Component `payments-api` qua `ownerOf`; API `payments-api` có thể lần tới Component cung cấp qua `apiProvidedBy` và Component sử dụng qua `apiConsumedBy`; Resource `payments-db` có thể lần tới các entity phụ thuộc nó qua `dependencyOf`.

Đây là graph metadata. Nó mô tả quan hệ được khai báo và xử lý trong Catalog; không tự chứng minh service đang chạy, API đang khỏe hay database đang có kết nối. Muốn biết trạng thái runtime, cần tích hợp plugin/monitoring tương ứng.

## 5. Khai báo metadata để Catalog tạo relation

### 5.1. Group và quan hệ thành viên

Ví dụ Group `payments` có thành viên là User `linh`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm phát triển và vận hành thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
  parent: group:default/engineering
  children: []
  members:
    - user:default/linh
```

User `linh` cần được ingest trong Catalog để relation thành viên được phân giải. Trường `parent` xác định Group cha; trường `members` liệt kê User hoặc Group thành viên. Quan hệ đối ứng có thể được quan sát từ entity liên quan dưới dạng `memberOf`, `hasMember`, `childOf` hoặc `parentOf`, tùy chiều đang kiểm tra.

### 5.2. System và Domain

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Miền nghiệp vụ thương mại
spec:
  owner: group:default/engineering
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  description: Hệ thống xử lý thanh toán
spec:
  domain: domain:default/commerce
  owner: group:default/payments
```

Trong ví dụ này, System `checkout` thuộc Domain `commerce` và được Group `payments` sở hữu. Khi Catalog xử lý tham chiếu, System có relation `partOf` tới Domain; Domain có relation đối ứng `hasPart` tới System.

### 5.3. Component cung cấp API và phụ thuộc Resource

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Service xử lý giao dịch thanh toán
  tags:
    - payments
    - backend
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-db
```

Các field trong spec là nguồn tạo quan hệ:

| Field | Relation trên Component | Entity đích |
| --- | --- | --- |
| `owner` | `ownedBy` | `group:default/payments` |
| `system` | `partOf` | `system:default/checkout` |
| `providesApis` | `providesApi` | `api:default/payments-api` |
| `dependsOn` | `dependsOn` | `resource:default/payments-db` |

Entity đích phải tồn tại hoặc được đưa vào Catalog để relation có thể được phân giải. Một descriptor chỉ khai báo reference không tự tạo ra Group, System, API hay Resource còn thiếu.

### 5.4. Component tiêu thụ API

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-web
  description: Giao diện người dùng cho quy trình checkout
spec:
  type: website
  lifecycle: production
  owner: group:default/checkout
  system: system:default/checkout
  consumesApis:
    - api:default/payments-api
```

Khi Catalog xử lý entity, `checkout-web` có relation `consumesApi` tới API `payments-api`. Từ entity API, relation ngược `apiConsumedBy` cho phép tìm các component tiêu thụ API. Điều này hữu ích khi thay đổi hợp đồng API: nhóm phát triển có thể khám phá các consumer bị ảnh hưởng.

### 5.5. API và Resource đích

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
  description: Hợp đồng API của service thanh toán
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.0.0
    paths:
      /payments:
        post:
          responses:
            '200':
              description: Accepted
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
  description: PostgreSQL lưu trữ giao dịch
spec:
  type: database
  owner: group:default/payments
  system: system:default/checkout
```

Ví dụ gộp nhiều YAML document trong cùng một nguồn. Nếu các descriptor nằm ở các file riêng, mỗi file phải được đăng ký/ingest qua location hoặc provider phù hợp. Chỉ ingest Component mà chưa ingest Group, System, API và Resource sẽ khiến các reference không thể được giải quyết đầy đủ.

## 6. Kiểm tra relation trên entity

### 6.1. Bắt đầu từ entity nguồn

Trong Backstage frontend:

1. Mở **Catalog**.
2. Tìm entity, ví dụ `payments-api`.
3. Mở trang chi tiết Component.
4. Quan sát khu vực hiển thị quan hệ/relations của entity.
5. Kiểm tra owner, System, API và Resource đích có đúng như metadata khai báo không.
6. Mở từng entity đích để kiểm tra chiều relation đối ứng.

Tên tab, card hoặc bố cục cụ thể có thể thay đổi theo phiên bản frontend và cách app cấu hình entity page. Điều quan trọng là kiểm tra được entity reference và relation type ở hai phía.

### 6.2. Kiểm tra qua Catalog API

Catalog backend cung cấp endpoint lấy entity theo định danh. Ví dụ với backend local ở cổng `7007`:

```bash
# Lấy Component payments-api
curl -s http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api

# Lấy Group payments
curl -s http://localhost:7007/api/catalog/entities/by-name/group/default/payments
```

Entity response có trường `relations` để biểu diễn các relation mà Catalog xử lý cho entity. Có thể lọc phần cần đọc bằng `jq`:

```bash
curl -s http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api |
  jq '{entity: .metadata.name, relations: .relations}'
```

Với Component, bạn mong đợi thấy các relation tương ứng như `ownedBy`, `partOf`, `providesApi` và `dependsOn`, cùng target reference đúng. Với Group `payments`, bạn kiểm tra `ownerOf` trỏ về Component `payments-api`. Entity API `payments-api` cần thể hiện `apiProvidedBy` tới Component cung cấp và `apiConsumedBy` tới Component sử dụng nếu cả hai entity nguồn đã được ingest và xử lý thành công.

### 6.3. Kiểm tra bằng truy vấn lọc

Bạn có thể tìm các Component theo owner để đối chiếu danh sách Group đang sở hữu:

```http
GET /api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments
```

Truy vấn này kiểm tra metadata owner trên các Component phù hợp. Để xác minh relation hai chiều, vẫn cần đọc entity Group và trường `relations`; kết quả filter theo `spec.owner` chỉ chứng minh các entity có metadata owner tương ứng, không thay thế việc kiểm tra relation đã được Catalog xử lý.

### 6.4. Bảng đối chiếu kiểm tra hai chiều

| Quan hệ cần kiểm tra | Đọc entity nguồn | Mở entity đích và kiểm tra |
| --- | --- | --- |
| Ownership | Component → `ownedBy` Group | Group → `ownerOf` Component |
| System membership | Component → `partOf` System | System → `hasPart` Component |
| Domain membership | System → `partOf` Domain | Domain → `hasPart` System |
| Dependency | Component → `dependsOn` Resource | Resource → `dependencyOf` Component |
| API provider | Component → `providesApi` API | API → `apiProvidedBy` Component |
| API consumer | Component → `consumesApi` API | API → `apiConsumedBy` Component |
| Group membership | User → `memberOf` Group | Group → `hasMember` User |
| Group hierarchy | Group con → `childOf` Group cha | Group cha → `parentOf` Group con |

Nếu chỉ kiểm tra trang Component, bạn mới nhìn thấy chiều xuất phát từ Component. Hãy chuyển sang entity đích để xác nhận chiều ngược.

## 7. Đọc dữ liệu relations trong response

### 7.1. Cấu trúc relation

Một relation trong entity response có dạng khái quát:

```json
{
  "type": "ownedBy",
  "targetRef": "group:default/payments"
}
```

- `type` là tên quan hệ theo hướng từ entity đang xem.
- `targetRef` là entity reference ở đầu còn lại của quan hệ.

Ví dụ, Component `payments-api` có thể trả về danh sách:

```json
{
  "relations": [
    {
      "type": "ownedBy",
      "targetRef": "group:default/payments"
    },
    {
      "type": "partOf",
      "targetRef": "system:default/checkout"
    },
    {
      "type": "providesApi",
      "targetRef": "api:default/payments-api"
    },
    {
      "type": "dependsOn",
      "targetRef": "resource:default/payments-db"
    }
  ]
}
```

Đây là **response minh họa**, không phải dữ liệu của một Backstage instance cụ thể. Thứ tự relation, các relation khác và nội dung entity phụ thuộc metadata, processor, provider và cấu hình của portal.

### 7.2. Kiểm tra relation đối ứng

Để kiểm tra ownership, đọc Component và Group:

- Component phải có `ownedBy` với target `group:default/payments`.
- Group phải có `ownerOf` với target `component:default/payments-api`.

Để kiểm tra dependency:

- Component phải có `dependsOn` tới Resource.
- Resource phải có `dependencyOf` trỏ về Component.

Để kiểm tra API:

- Component provider có `providesApi` tới API.
- API có `apiProvidedBy` trỏ về provider.
- Component consumer có `consumesApi` tới API.
- API có `apiConsumedBy` trỏ về consumer.

Một relation bị thiếu ở cả hai phía thường chỉ ra vấn đề ở khai báo nguồn, ingestion hoặc xử lý tham chiếu. Nếu một phía có relation còn phía kia không, hãy kiểm tra entity response đầy đủ, processing state và việc cập nhật dữ liệu; đừng vội thêm relation đối ứng thủ công.

## 8. Quy trình chẩn đoán khi graph không đúng

### 8.1. Entity nguồn không có relation

Kiểm tra theo thứ tự:

1. File descriptor có khai báo đúng field không? Ví dụ `spec.owner`, `spec.system`, `spec.dependsOn`.
2. Field có đúng schema cho kind đó không? Ví dụ `providesApis` và `consumesApis` là field của Component.
3. Entity descriptor có được Catalog ingest không?
4. Entity có processing error không?
5. Reference có đúng `kind`, `namespace`, `name` không?
6. Provider/processor tùy chỉnh có lọc bỏ entity hoặc quan hệ không?

### 8.2. Entity đích không có relation ngược

Nếu Component có `ownedBy` nhưng Group không thấy `ownerOf`:

- Lấy response Group qua Catalog API để xác minh đúng entity reference.
- Kiểm tra Group đã được ingest và processing thành công chưa.
- Kiểm tra relation trên Component có trỏ đúng namespace của Group không.
- Kiểm tra dữ liệu vừa được cập nhật đã được Catalog xử lý lại chưa.
- Nếu dùng processor/provider tùy chỉnh, xác minh nó không làm mất hoặc thay đổi relation chuẩn.

Tương tự, nếu API có `apiProvidedBy` nhưng Component không thấy `providesApi`, hãy kiểm tra API entity và Component source cùng trạng thái processing.

### 8.3. Relation trỏ tới entity không tồn tại

Một tham chiếu như `group:default/payments` chỉ có thể được phân giải nếu Catalog có entity Group tương ứng. Các lỗi thường gặp:

- Entity đích chưa được đăng ký.
- Sai `kind`: dùng `user` trong khi đích là `group`.
- Sai namespace: `payments` nằm ở namespace khác `default`.
- Sai tên hoặc khác quy ước chữ thường.
- Nguồn chứa entity đích không được đồng bộ hoặc bị loại khỏi phạm vi provider.

Cách khắc phục là sửa metadata hoặc nguồn ingest đúng, rồi chờ/trigger refresh theo cấu hình. Không tạo entity giả chỉ để làm cho mũi tên trên graph xuất hiện.

### 8.4. Graph hiển thị một chiều theo mong đợi của người dùng

Trước tiên xác định bạn đang xem entity nào. Relation được trả về theo góc nhìn của entity đó; vì vậy `ownedBy` trên Component và `ownerOf` trên Group là bình thường. Nếu UI vẽ mũi tên theo một hướng, hãy đối chiếu `type` và `targetRef` từ API thay vì suy luận chỉ từ vị trí node trên hình.

Cũng cần phân biệt quan hệ metadata với luồng request runtime. `dependsOn` nói rằng một entity khai báo phụ thuộc entity khác; nó không phải trace của một HTTP request, cũng không chứng minh dependency đang hoạt động.

## 9. Sử dụng graph để trả lời câu hỏi vận hành

Catalog graph hỗ trợ các câu hỏi điều tra và thay đổi kiến trúc:

| Câu hỏi | Hướng đi trên graph |
| --- | --- |
| Ai sở hữu service này? | Component → `ownedBy` → Group |
| Nhóm này quản lý những service nào? | Group → `ownerOf` → Component |
| Service thuộc hệ thống nào? | Component → `partOf` → System |
| System gồm những component nào? | System → `hasPart` → Component |
| Service phụ thuộc database nào? | Component → `dependsOn` → Resource |
| Database này ảnh hưởng service nào? | Resource → `dependencyOf` → Component |
| API được component nào cung cấp? | API → `apiProvidedBy` → Component |
| API có những consumer nào? | API → `apiConsumedBy` → Component |
| Thành viên thuộc nhóm nào? | User → `memberOf` → Group |

### 9.1. Phân tích tác động khi thay đổi API

Giả sử nhóm `payments` chuẩn bị thay đổi API `payments-api`. Trước khi thay đổi, họ cần biết các component tiêu thụ API:

1. Tìm entity `api:default/payments-api`.
2. Đọc relation `apiConsumedBy`.
3. Mở từng Component consumer để xác nhận owner và System.
4. Liên hệ nhóm phụ trách theo metadata ownership.
5. Đối chiếu với tài liệu API và pipeline kiểm thử.

Graph cung cấp danh sách consumer đã khai báo trong Catalog. Nếu repository không khai báo `consumesApis`, hoặc entity chưa được ingest, graph có thể không phản ánh mọi consumer thực tế. Vì vậy cần kết hợp kiểm tra metadata với tìm kiếm code, API gateway hoặc telemetry khi thực hiện thay đổi có ảnh hưởng lớn.

### 9.2. Xác định ảnh hưởng của Resource

Nếu Resource `payments-db` cần bảo trì, bắt đầu từ Resource và xem relation `dependencyOf`. Danh sách Component phụ thuộc giúp xác định các nhóm cần phối hợp. Catalog không biết chắc dependency có đang được gọi ở runtime hay không; xác minh thêm cấu hình ứng dụng, deployment và observability trước khi thực hiện bảo trì.

## 10. Bài thực hành: xây dựng và xác minh graph checkout

### Bối cảnh

Tạo graph gồm:

- Domain `commerce`.
- System `checkout`.
- Group `payments`.
- Component `payments-api`.
- Component `checkout-web`.
- API `payments-api`.
- Resource `payments-db`.

### Các bước thực hiện

1. Khai báo và ingest Group `payments`; bảo đảm entity owner có mặt trong Catalog.
2. Khai báo Domain `commerce` và System `checkout`; liên kết System tới Domain.
3. Khai báo API `payments-api` và Resource `payments-db`.
4. Khai báo Component `payments-api` với `owner`, `system`, `providesApis` và `dependsOn`.
5. Khai báo Component `checkout-web` với `owner`, `system` và `consumesApis`.
6. Đăng ký các descriptor bằng Catalog locations hoặc entity provider phù hợp.
7. Mở entity `payments-api`, xác minh `ownedBy`, `partOf`, `providesApi`, `dependsOn`.
8. Mở Group `payments`, xác minh `ownerOf` trỏ về `payments-api`.
9. Mở System `checkout`, xác minh `hasPart` trỏ tới các Component đã khai báo.
10. Mở API `payments-api`, xác minh `apiProvidedBy` và `apiConsumedBy`.
11. Mở Resource `payments-db`, xác minh `dependencyOf` trỏ về `payments-api`.
12. Ghi lại các entity reference và relation type; đối chiếu hai chiều trong bảng kiểm.

### Tiêu chí hoàn thành

- Các node đều có entity reference chính xác và tồn tại trong Catalog.
- Relation ở entity nguồn có đúng `type` và `targetRef`.
- Relation đối ứng xuất hiện trên entity đích theo mô hình chuẩn.
- Các relation owner, system, API, dependency và group membership được hiểu đúng chiều.
- Người học giải thích được relation metadata khác với trạng thái runtime như thế nào.
- Không thêm khai báo relation ngược thủ công để che lỗi nguồn hoặc processing.

### Câu hỏi tự kiểm tra

1. Một relation trong Catalog entity response gồm những trường nào?
2. `ownedBy` trên Component tương ứng với relation nào trên Group?
3. Vì sao `partOf` và `hasPart` không phải hai dependency độc lập?
4. `apiConsumedBy` giúp nhóm phát triển trả lời câu hỏi gì?
5. Nếu relation nguồn tồn tại nhưng relation đối ứng không thấy, bạn sẽ kiểm tra những gì?
6. Vì sao Catalog graph không thể được xem là bằng chứng service đang hoạt động?

## 11. Nguyên tắc đọc Catalog graph

- Bắt đầu từ **entity reference**, không chỉ dựa vào tên hiển thị.
- Đọc relation theo cấu trúc **source → type → target**.
- Xác minh relation ở cả entity nguồn và entity đích; hiểu các cặp inverse theo đúng chiều.
- Đảm bảo entity đích đã được ingest và reference phân giải đúng.
- Dùng Catalog API để kiểm tra `relations` khi giao diện không đủ rõ.
- Dùng graph để khám phá ownership, cấu trúc hệ thống, API consumer và dependency; dùng công cụ runtime để xác nhận tình trạng thực tế.
- Giữ metadata nhất quán trong Git hoặc nguồn có thẩm quyền để graph phản ánh đúng cấu trúc phần mềm.

## Tài liệu tham khảo

- [Backstage — Software Catalog System Model](https://backstage.io/docs/features/software-catalog/system-model/): mô hình entity, kind và relation.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): cách khai báo entity descriptor và reference.
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/): khái niệm và cách sử dụng Catalog.
- [Backstage — Catalog Architecture](https://backstage.io/docs/features/software-catalog/architecture/): ingestion, processing, stitching và lưu trữ entity.
- [Backstage — Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): truy vấn entity và sử dụng Catalog API.
