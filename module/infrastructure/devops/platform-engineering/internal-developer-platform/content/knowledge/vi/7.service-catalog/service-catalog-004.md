# Mô hình hóa phụ thuộc giữa ứng dụng, API và tài nguyên hạ tầng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao software catalog cần một **đồ thị phụ thuộc có hướng**, thay vì chỉ một danh sách ứng dụng hoặc repository.
2. Phân biệt các thực thể **Component, API, Resource, System, Group** và các quan hệ **dependsOn, providesApi, consumesApi, partOf, ownedBy**.
3. Thiết kế cách biểu diễn phụ thuộc ứng dụng–ứng dụng, ứng dụng–API, ứng dụng–tài nguyên, bao gồm chiều phụ thuộc và ngữ cảnh môi trường.
4. Khai báo ví dụ catalog theo mô hình Backstage, phân biệt quan hệ do người dùng khai báo với dữ liệu tự động phát hiện qua integration và telemetry.
5. Sử dụng đồ thị để tìm owner, phân tích tác động thay đổi, xử lý sự cố, xây guardrail và đo độ tin cậy của Internal Developer Platform (IDP).

## 1. Vấn đề: biết service nào tồn tại chưa đủ để hiểu hệ thống

Giả sử một hệ thống thương mại điện tử có:

- **web-checkout**: giao diện khách hàng xác nhận đơn.
- **checkout-api**: ứng dụng xử lý yêu cầu tạo đơn.
- **pricing-api**: ứng dụng tính giá và ưu đãi.
- **checkout-public-api**: hợp đồng HTTP API giữa web-checkout và checkout-api.
- **orders-db**: cơ sở dữ liệu lưu đơn.

Một danh sách các tên trên giúp biết tổ chức có những thành phần nào, nhưng chưa trả lời được: checkout-api gọi pricing-api theo chiều nào? API nào được ứng dụng nào cung cấp? Nếu đổi schema orders-db, dịch vụ nào có nguy cơ ảnh hưởng? Ai xử lý lỗi ở pricing-api và phải báo cho nhóm nào?

**Software catalog có mô hình phụ thuộc** bổ sung các quan hệ được định nghĩa rõ cho mỗi thực thể. Developer có thể lần theo quan hệ để hiểu ranh giới, vận hành có thể xác định phạm vi cần điều tra, còn nền tảng có thể gắn kiểm tra chính sách vào các hành trình tạo service, cấp tài nguyên và triển khai.

Đây là chủ đề thuộc mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: thiết kế Internal Developer Platform như **sản phẩm nội bộ**, hỗ trợ template, self-service API, golden path, chính sách bảo vệ và trải nghiệm developer. Đồ thị phụ thuộc là lớp tri thức chung giúp các khả năng đó hoạt động trên đúng thành phần và trong đúng ngữ cảnh.

**Giới hạn quan trọng:** catalog mô tả những quan hệ đã được khai báo hoặc phát hiện. Nó không mặc nhiên là bản đồ thời gian thực hoàn chỉnh của mọi lời gọi mạng, luồng dữ liệu hay trạng thái sức khỏe.

## 2. Đồ thị phụ thuộc: node, edge và chiều quan hệ

Có thể mô hình hóa catalog thành đồ thị:

- **Node (đỉnh):** thực thể có định danh ổn định, loại, metadata và liên kết tới nguồn thông tin.
- **Edge (cạnh):** quan hệ có **loại** và **chiều**, ví dụ component A phụ thuộc component B.
- **Context:** nguồn bằng chứng, thời điểm ghi nhận, môi trường áp dụng, trạng thái xác minh và thông tin bổ sung khi cần.

Biểu diễn rút gọn:

~~~text
Component checkout-api --dependsOn--> Component pricing-api
Component checkout-api --dependsOn--> Resource  orders-db
Component checkout-api --providesApi--> API checkout-public-api
Component web-checkout --consumesApi--> API checkout-public-api
Component checkout-api --ownedBy--> Group checkout-team
Component checkout-api --partOf--> System commerce
~~~

Một quy ước phải được thống nhất: **A dependsOn B nghĩa là A cần B để thực hiện một phần hành vi của A**, không phải B cần A. Từ đó:

- Đi **xuôi** theo dependsOn từ A sẽ tìm các phụ thuộc của A.
- Đi **ngược** theo dependsOn từ B sẽ tìm những đối tượng **được khai báo là phụ thuộc vào B**, tức ứng viên chịu ảnh hưởng khi B có sự cố hoặc thay đổi.

Ví dụ checkout-api → orders-db: lỗi orders-db có thể gây lỗi checkout-api; không thể kết luận mọi lỗi checkout-api đều do orders-db.

~~~mermaid
flowchart LR
    W["Component: web-checkout"] -->|consumesApi| A["API: checkout-public-api"]
    C["Component: checkout-api"] -->|providesApi| A
    C -->|dependsOn| P["Component: pricing-api"]
    C -->|dependsOn| D["Resource: orders-db"]
    C -->|ownedBy| T["Group: checkout-team"]
    C -->|partOf| S["System: commerce"]
~~~

Trong sơ đồ trên, **web-checkout tiêu thụ API mà checkout-api cung cấp**. Điều này cho phép **suy luận** một quan hệ consumer–provider thông qua API, nhưng không tự động đồng nghĩa đã tồn tại cạnh dependsOn trực tiếp từ web-checkout tới checkout-api. Nếu cần phân tích phụ thuộc, phải công bố rõ quy tắc suy luận và độ tin cậy.

## 3. Chọn đúng loại thực thể

| Thực thể | Nó đại diện cho điều gì? | Ví dụ | Sai lầm cần tránh |
|---|---|---|---|
| **Component** | Đơn vị phần mềm có trách nhiệm phát triển/vận hành rõ | checkout-api, web-checkout, pricing-worker | Đồng nhất mọi Pod với một Component |
| **API** | Hợp đồng giao tiếp: HTTP, gRPC, event, v.v. | checkout-public-api | Coi API chỉ là hostname đang chạy |
| **Resource** | Tài nguyên hạ tầng hoặc dữ liệu mà phần mềm sử dụng | orders-db, payment-queue, object-storage | Đưa mật khẩu kết nối vào catalog |
| **System** | Tập hợp thành phần hợp thành một khả năng kỹ thuật/nghiệp vụ | commerce | Coi system là một deployment |
| **Domain** | Phạm vi bao gồm một hoặc nhiều system | sales | Gắn quan hệ nghiệp vụ như cạnh gọi runtime |
| **Group/User** | Chủ sở hữu và đầu mối trách nhiệm | checkout-team | Suy owner từ người commit cuối cùng |

Trong Backstage, đây là các loại entity thường gặp, nhưng một công ty có thể dùng schema riêng. Điều quan trọng là **định nghĩa thực thể đủ ổn định và dễ hiểu với người sử dụng**.

### 3.1. Component là ranh giới trách nhiệm

Một monorepo có thể chứa nhiều Component, vì các phần mềm có vòng đời và trách nhiệm khác nhau. Ngược lại, một Component có thể triển khai dưới nhiều workload hoặc phiên bản ở dev, staging, production. Định danh catalog nên gắn với **component logic**; thông tin runtime là quan sát theo môi trường, không phải lý do để nhân bản component vô hạn.

### 3.2. API là hợp đồng, không chỉ địa chỉ gọi

API mô tả những gì một bên **cam kết cung cấp** và bên khác **được phép tiêu thụ**. Tách API thành thực thể giúp:

- Tìm tất cả consumer được khai báo khi thay đổi endpoint hoặc schema.
- Dẫn tới OpenAPI/AsyncAPI, tài liệu tương thích phiên bản và quy trình deprecation.
- Phân biệt **service cung cấp** API với **nhiều client tiêu thụ** API.
- Diễn đạt phụ thuộc qua hợp đồng ngay cả khi provider thay đổi kiến trúc triển khai.

Một URL có thể đổi theo môi trường trong khi hợp đồng API logic vẫn có tên ổn định. Vì thế, metadata API và endpoint runtime nên được quản lý tách biệt.

### 3.3. Resource là tài nguyên mà các component dùng

Resource có thể là database, queue, topic, bucket, cache hoặc một tài nguyên nền tảng khác. Không cần tạo entity cho mọi object hạ tầng; chọn **độ hạt phù hợp với nhu cầu điều hướng, ownership, phân tích thay đổi và chính sách**.

Ví dụ, một cluster PostgreSQL dùng chung có thể chứa nhiều database logic. Nếu các team quản trị schema độc lập, resource nên chỉ rõ database/schema hoặc ranh giới truy cập liên quan; không gắn mọi service vào một node “PostgreSQL chung” rồi suy ra sai phạm vi ảnh hưởng.

## 4. Phân loại quan hệ để không tạo ra đồ thị mơ hồ

| Quan hệ | Ví dụ | Ý nghĩa | Không nên suy ra |
|---|---|---|---|
| **dependsOn** | checkout-api → pricing-api | Checkout khai báo cần dịch vụ pricing | Mọi request đều gọi pricing; lỗi pricing chắc chắn làm checkout ngừng hoàn toàn |
| **dependsOn** | checkout-api → orders-db | Component dùng cơ sở dữ liệu | Mọi bảng đều được dùng; database có thể bị xóa an toàn |
| **providesApi** | checkout-api → checkout-public-api | Component cung cấp hợp đồng API | Tất cả instance đều phục vụ mọi phiên bản |
| **consumesApi** | web-checkout → checkout-public-api | Component dùng hợp đồng API | Đã biết đầy đủ endpoint/traffic ở production |
| **partOf** | checkout-api → commerce | Component thuộc system | Đây là đường gọi mạng hoặc dependency |
| **ownedBy** | checkout-api → checkout-team | Nhóm chịu trách nhiệm duy trì | Nhóm đó sở hữu mọi hạ tầng mà component dùng |

Một số câu hỏi cần thuộc tính bổ sung ngoài tên quan hệ:

- **Kiểu phụ thuộc:** đồng bộ HTTP/gRPC, bất đồng bộ event, truy cập database, phụ thuộc build-time, runtime hay vận hành.
- **Mức bắt buộc:** hard dependency (không hoạt động nếu thiếu) hay optional/degraded dependency (có fallback).
- **Môi trường:** chỉ staging, chỉ production hoặc mọi môi trường.
- **Hợp đồng và phiên bản:** API v1/v2, topic schema, database schema.
- **Đường dữ liệu:** gọi trực tiếp hay qua gateway, queue, proxy; producer hay consumer.

Đây là metadata mở rộng hoặc dữ liệu integration **tùy cách triển khai**; không phải tất cả đều là field chuẩn trong model Backstage. Nên lưu thông tin nào giúp ra quyết định rõ hơn, tránh thêm quá nhiều thuộc tính không ai có thể duy trì.

### 4.1. Phụ thuộc trực tiếp và gián tiếp

Giả sử **web-checkout → checkout API → checkout-api → pricing-api**. Web-checkout có thể chịu ảnh hưởng gián tiếp nếu pricing-api lỗi. Tuy nhiên, mức tác động phụ thuộc cách checkout-api xử lý lỗi, cache, retry, circuit breaker và fallback.

Do đó phân tích tác động cần phân biệt:

1. **Declared direct dependencies:** cạnh được owner khai báo trực tiếp.
2. **Inferred dependencies:** cạnh suy luận từ API consumer/provider, cấu hình và quan hệ khác.
3. **Observed dependencies:** cạnh được suy ra từ telemetry hoặc công cụ runtime trong một khoảng thời gian.
4. **Transitive candidates:** các node có đường đi ngược từ thành phần đang thay đổi, **chỉ là ứng viên cần kiểm tra**, chưa phải danh sách chắc chắn bị lỗi.

### 4.2. Dependency ≠ ownership ≠ tổ chức thư mục

Hai service cùng system hoặc cùng team không nhất thiết gọi nhau. Cùng repository cũng không chứng minh có phụ thuộc runtime. Một database thuộc team hạ tầng không có nghĩa tất cả service sử dụng database đều do team hạ tầng sở hữu.

Khi xây graph, nên giữ các loại quan hệ độc lập để công cụ tìm kiếm, scorecard và impact analysis không hiểu sai.

## 5. Hợp đồng metadata cho quan hệ phụ thuộc

Một cạnh chỉ chứa source và target đủ để vẽ sơ đồ, nhưng chưa đủ tin cậy cho vận hành. Với những quan hệ quan trọng, cần cân nhắc:

| Metadata | Vai trò | Giá trị ví dụ |
|---|---|---|
| Source entity ref | Ai phụ thuộc/cung cấp/tiêu thụ | component:default/checkout-api |
| Relation type | Chiều và ý nghĩa của quan hệ | dependsOn |
| Target entity ref | Đích của quan hệ | resource:default/orders-db |
| Scope | Môi trường hoặc phạm vi áp dụng | production / region-a |
| Dependency mode | Phụ thuộc bắt buộc hay có fallback | hard / optional |
| Interaction | Kênh tương tác | SQL, HTTP, gRPC, publish event |
| Contract/version | Hợp đồng liên quan | checkout-public-api v1 |
| Source of evidence | Quan hệ từ đâu | catalog descriptor, trace, IaC |
| Verified/observed time | Độ mới | 2026-12-01T08:00:00Z |
| Owner hoặc verifier | Ai xác nhận | checkout-team |
| State | Đã xác nhận, suy luận, cần xem xét | verified / inferred / stale |

Không phải mọi catalog đều có chỗ lưu các field này trên entity relation. Có thể giữ **schema quan hệ mở rộng trong một kho dữ liệu graph hoặc integration**, và chỉ đồng bộ các quan hệ cốt lõi vào catalog. Phải công bố quy tắc ánh xạ để tránh làm mất ý nghĩa khi chuyển dữ liệu.

### Quy tắc đặt tên và định danh

Với Backstage, entity reference có thể viết đầy đủ **kind:namespace/name**. Ví dụ:

~~~text
component:default/checkout-api
component:default/pricing-api
api:default/checkout-public-api
resource:default/orders-db
group:default/checkout-team
system:default/commerce
~~~

Các entity được tham chiếu phải được đăng ký hoặc được integration phát hiện. Nếu target chưa có, catalog nên hiện **unresolved reference** để owner bổ sung hoặc sửa, không âm thầm xóa cạnh.

**Chú ý về namespace và đổi tên:** thay tên hiển thị không nhất thiết đổi canonical ID. Khi đổi ID, phải xử lý các ref đang trỏ vào nó; có thể dùng alias, redirect hoặc migration được kiểm soát tùy khả năng công cụ.

## 6. Ví dụ khai báo với Backstage

Sau đây là một **ví dụ minh họa** theo định dạng catalog YAML của Backstage, khai báo các thực thể có quan hệ rõ. Thông tin **example.org** và tên nhóm là giả định; khi áp dụng phải thay bằng giá trị của tổ chức.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: checkout-team
  description: Nhóm phụ trách luồng checkout
spec:
  type: team
  children: []
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce
  description: Các ứng dụng phục vụ giao dịch thương mại
spec:
  owner: group:default/checkout-team
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: web-checkout
  description: Giao diện xác nhận đơn hàng
  tags: [frontend, checkout]
spec:
  type: website
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  consumesApis:
    - checkout-public-api
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Tạo đơn hàng và điều phối bước thanh toán
  annotations:
    github.com/project-slug: example-org/checkout-api
  links:
    - url: https://example.org/runbooks/checkout-api
      title: Runbook checkout-api
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
---
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: pricing-api
  description: Tính giá và áp dụng ưu đãi
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db
  description: Cơ sở dữ liệu đơn hàng
spec:
  type: database
  owner: group:default/checkout-team
  system: commerce
---
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: checkout-public-api
  description: Hợp đồng HTTP API cho việc đặt hàng
spec:
  type: openapi
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  definition: |
    openapi: 3.0.3
    info:
      title: Checkout API
      version: 1.0.0
    paths:
      /checkout:
        post:
          responses:
            '202':
              description: Yêu cầu tạo đơn đã được tiếp nhận
~~~

Trong ví dụ trên:

- **web-checkout** khai báo `consumesApis` và **checkout-api** khai báo `providesApis` tới **cùng** API entity.
- **checkout-api** khai báo `dependsOn` hai target khác loại: **Component pricing-api** và **Resource orders-db**.
- Các Component và Resource có thể thuộc System commerce; owner đang được đơn giản hóa là một team, nhưng sản phẩm thật có thể có owner khác nhau cho pricing và database.
- Các ref owner, API, Component, Resource cần giải quyết thành entity tồn tại trong catalog thì trang quan hệ mới đầy đủ.

Các thuộc tính `providesApis`, `consumesApis`, `dependsOn` ở Component có ý nghĩa **khai báo topology logic**, không phản ánh tỷ lệ request thực tế, trạng thái database hoặc chính sách truy cập. Hệ thống cũng cần cấu hình catalog ingestion để đọc các tài liệu trên; chỉ lưu file YAML chưa bảo đảm các entity xuất hiện trong portal.

### 6.1. Chọn nơi lưu source of truth

Một cách thông dụng là lưu descriptor trong repository của service và review qua pull request (**catalog-as-code**). Nhưng không phải mọi quan hệ đều nên nhập tay:

| Thông tin | Nguồn có thể tin cậy | Tần suất/thời điểm cập nhật |
|---|---|---|
| Owner, system, mô tả và phụ thuộc kiến trúc có chủ đích | Descriptor được service owner duyệt | Khi thay đổi thiết kế hoặc trách nhiệm |
| Hợp đồng REST/event và phiên bản | OpenAPI/AsyncAPI, API registry | Khi phát hành hợp đồng |
| Database, queue, tài nguyên được provision | IaC/state, cloud inventory, platform provisioning | Khi thêm/đổi tài nguyên |
| Ứng dụng, workload, đích triển khai | Kubernetes/cloud/GitOps provider | Theo nhịp đồng bộ runtime |
| Lời gọi quan sát giữa dịch vụ | Distributed tracing, service mesh, logs | Theo cửa sổ thời gian và độ phủ telemetry |
| Định danh nhóm, quyền sở hữu | Group directory và owner review | Khi tổ chức/thành viên thay đổi |

Một nguồn chuẩn có thể được chọn **theo từng trường**; không cần tuyên bố một hệ thống duy nhất là nguồn sự thật cho toàn bộ graph.

## 7. Phụ thuộc ở các môi trường khác nhau

Graph logic trả lời **“phần mềm được thiết kế để phụ thuộc vào đâu?”**. Graph theo môi trường trả lời **“deployment này đang dùng target nào?”**. Hai câu hỏi thường có câu trả lời khác nhau.

Ví dụ:

- Ở **dev**, checkout-api dùng database riêng và pricing mock.
- Ở **staging**, checkout-api dùng pricing-api staging và orders-db staging.
- Ở **production**, checkout-api gọi pricing-api qua gateway nội bộ và kết nối tới primary/replica của database theo chính sách.

Nếu chỉ có một cạnh `checkout-api dependsOn orders-db` mà không có scope, thông tin vẫn hữu ích cho hiểu kiến trúc nhưng chưa đủ để xác định **database production cụ thể**.

Một bản ghi deployment relation mở rộng có thể có:

~~~json
{
  "source": "component:default/checkout-api",
  "relation": "dependsOn",
  "target": "resource:default/orders-db",
  "scope": {
    "environment": "production",
    "region": "ap-southeast-1",
    "deploymentId": "checkout-prod-a"
  },
  "evidence": {
    "source": "platform-iac-inventory",
    "type": "declared",
    "observedAt": "2026-12-01T08:00:00Z"
  }
}
~~~

**Đây là hợp đồng JSON minh họa do một IDP có thể tự thiết kế**, không phải REST API hoặc schema entity mặc định của Backstage. Tổ chức cần định nghĩa cách ánh xạ deployment ID, environment, region, account/project và nguồn chứng cứ. Tuyệt đối không lưu giá trị connection string hay secret trong graph.

Với hạ tầng nhiều vùng, nên định nghĩa **độ hạt của target**: logical database, database instance, replication group hay cluster. Nếu chưa xác định ranh giới, một graph rất chi tiết vẫn có thể dẫn tới kết luận sai khi phân tích tác động.

### 7.1. Phụ thuộc chỉ tồn tại một thời điểm

Ví dụ một hệ thống bắt đầu migration từ **orders-db-v1** sang **orders-db-v2**. Trong thời gian chạy song song, cả hai quan hệ có thể tồn tại. Khi migration hoàn tất, phụ thuộc v1 phải được retire theo quy trình; không nên chỉ ghi đè mà mất dấu lịch sử nếu doanh nghiệp cần audit.

Với nhu cầu truy vết, cần **snapshot hoặc thời hạn hiệu lực** của quan hệ, và định nghĩa “đang dùng” dựa trên **nguồn quan sát** cùng timestamp cụ thể. Không sử dụng ngày hết hạn tự động như bằng chứng chắc chắn rằng các client đã chuyển hết sang v2.

## 8. Kết hợp khai báo, phát hiện và quan sát thực tế

Một đồ thị tốt thường kết hợp nhiều luồng dữ liệu:

~~~mermaid
flowchart TD
    G["Catalog descriptor / Git"] --> N["Chuẩn hóa entity reference"]
    A["OpenAPI / AsyncAPI / API gateway"] --> N
    I["IaC / Cloud / Kubernetes"] --> N
    T["Tracing / Service mesh / Logs"] --> N
    N --> R["Phân loại relation và provenance"]
    R --> V["Validation / conflict reconciliation"]
    V --> C["Software catalog & dependency graph"]
    C --> D["Search / Impact / Incident / Self-service"]
    D -.->|Báo quan hệ sai hoặc thiếu| V
~~~

### 8.1. Khai báo (declared)

Service owner hoặc template chuẩn khai báo quan hệ dự kiến. Ưu điểm là phản ánh **ý định thiết kế**, bao gồm phụ thuộc hiếm khi được gọi. Hạn chế là có thể bị quên cập nhật.

### 8.2. Phát hiện từ hạ tầng (discovered)

IaC, provisioning API và cloud inventory có thể cho biết service nào được cấp database, queue, topic hoặc quyền truy cập. Tuy vậy, **được cấp quyền** hoặc **được provision tài nguyên** không tự động đồng nghĩa ứng dụng còn dùng tài nguyên đó.

### 8.3. Quan sát runtime (observed)

Distributed tracing, service mesh hoặc metric theo client/server có thể chỉ ra lời gọi thực tế trong một cửa sổ quan sát. Điều này hữu ích để phát hiện edge thiếu trong descriptor hoặc để kiểm tra luồng gọi tại production.

Nhưng telemetry cũng có giới hạn:

- Sampling có thể bỏ sót luồng ít xuất hiện.
- Batch, job định kỳ hoặc code path xử lý lỗi chỉ hoạt động theo mùa có thể không hiện ra.
- Tracing không luôn biểu diễn được tương tác qua database, topic hoặc giao tiếp bên thứ ba.
- Proxy/gateway có thể che giấu định danh provider thực sự.
- Lời gọi một lần không chứng minh đó là phụ thuộc kiến trúc bền vững.

Vì vậy, **không tự động xóa quan hệ khai báo chỉ vì không có trace trong khoảng quan sát ngắn**. Thay vào đó, so sánh declared và observed, đánh dấu nghi vấn rồi yêu cầu owner xác nhận hoặc đối chiếu bằng chứng bổ sung.

### 8.4. Reconciliation: khi hai nguồn mâu thuẫn

Một quy trình hòa giải thực dụng:

1. Chuẩn hóa danh tính `kind:namespace/name` cùng alias repo, DNS name, workload và API.
2. Gắn provenance cho mỗi quan hệ: nguồn, observedAt, owner/verifier, mức tin cậy.
3. Áp quy tắc ưu tiên theo từng loại: ví dụ owner duyệt **ý định kiến trúc**; controller nắm **deployment hiện hành**.
4. Với quan hệ thiếu hoặc xung đột, hiển thị `unverified` hoặc `needs-review`, kèm đường dẫn tới nơi sửa.
5. Định kỳ đối chiếu và ghi audit khi quan hệ thay đổi.

Ví dụ, tracing cho thấy checkout-api gọi **fraud-api** nhưng descriptor không khai báo. Nên tạo phát hiện để đội checkout xác minh; có thể do một luồng mới, một gateway không được ánh xạ đúng hoặc lỗi instrument. Chỉ sau khi xác minh mới chuyển thành quan hệ được chấp nhận cho việc áp policy quan trọng.

## 9. Phân tích tác động thay đổi trên đồ thị

Một trong những giá trị lớn nhất của dependency graph là trả lời: **“Nếu thay đổi thành phần X, những ai cần kiểm tra?”**

### 9.1. Đi xuôi để hiểu phụ thuộc, đi ngược để tìm đối tượng có thể bị ảnh hưởng

Với cạnh **A dependsOn B**:

- Xem **dependencies(A)**: các đối tượng mà A cần.
- Xem **dependents(B)**: các đối tượng khai báo cần B.
- Duyệt nhiều bước theo chiều **ngược** để tìm các ứng viên ảnh hưởng gián tiếp.

Ví dụ thay đổi breaking change trên **pricing-api**:

1. Tìm các component có **dependsOn pricing-api**: trong ví dụ có **checkout-api**.
2. Xem API mà checkout-api cung cấp (**checkout-public-api**) và các consumer đã đăng ký (**web-checkout**).
3. Xem có gateway, feature flag, cache hoặc fallback nào ngăn tác động lan truyền hay không.
4. Xác minh các edge có áp dụng ở **production** và ở đúng phiên bản đang triển khai không.
5. Liên hệ owner của các ứng viên ảnh hưởng, kiểm thử hợp đồng và triển khai có kiểm soát.

Một kết quả dạng “checkout-api và web-checkout **có thể** bị ảnh hưởng” là hợp lý. Không nên tuyên bố cả hai chắc chắn bị gián đoạn chỉ vì có đường đi trong graph.

### 9.2. Thuật toán đơn giản cho các cạnh dependsOn trực tiếp

Để tìm các đối tượng phụ thuộc trực tiếp hoặc gián tiếp vào một target, có thể duyệt đồ thị theo **cạnh đảo**. Đoạn pseudocode minh họa chỉ xử lý dependsOn; khi tính đến API consumer/provider, phải bổ sung quy tắc suy luận có chủ đích.

~~~python
from collections import defaultdict, deque

# Quan hệ có hướng A -> B nghĩa là A dependsOn B
edges = [
    ("checkout-api", "pricing-api"),
    ("checkout-api", "orders-db"),
    ("order-worker", "orders-db"),
]

reverse = defaultdict(set)
for consumer, dependency in edges:
    reverse[dependency].add(consumer)

def candidate_dependents(target):
    visited = set()
    queue = deque([target])
    while queue:
        node = queue.popleft()
        for dependent in reverse[node]:
            if dependent not in visited:
                visited.add(dependent)
                queue.append(dependent)
    return visited

print(candidate_dependents("orders-db"))
# {'checkout-api', 'order-worker'}
~~~

Đây là danh sách **ứng viên tác động theo quan hệ khai báo**, không phải dự đoán chắc chắn về sự cố. Trong hệ thống thực, thuật toán nên lọc theo môi trường, thời gian hiệu lực, loại quan hệ, mức tin cậy và tránh để chu trình khiến thuật toán lặp vô hạn.

### 9.3. Phân tích thay đổi API

Với API, không chỉ tìm component dependsOn. Cần:

1. Xác định **API entity và phiên bản hợp đồng** cần thay đổi.
2. Tìm **provider(s)** và **consumer(s)** đã khai báo.
3. So sánh thay đổi với OpenAPI/AsyncAPI hoặc kiểm tra contract compatibility.
4. Phân loại breaking/nonbreaking, kế hoạch versioning và deprecation.
5. Liên hệ nhóm sở hữu consumer và theo dõi migration; có thể hỗ trợ nhiều phiên bản trong giai đoạn chuyển tiếp.

Một service cung cấp API v1 và v2 ở các môi trường khác nhau cần metadata phù hợp để tránh kết luận rằng mọi consumer đang dùng phiên bản sắp bị loại bỏ.

### 9.4. Phân tích thay đổi hạ tầng

Với một database, queue hoặc bucket:

- Tìm component khai báo dependsOn resource.
- Kiểm tra quyền truy cập thực, IaC binding và runtime usage theo **đúng môi trường**.
- Xác định những luồng quan trọng và yêu cầu tính sẵn sàng.
- Chuẩn bị kế hoạch thay đổi có rollback, backup hoặc migration phù hợp.

Đồ thị giúp tạo **danh sách cần rà soát**, còn quyền xóa tài nguyên hay quyết định triển khai phải được kiểm soát bởi hệ thống quản lý hạ tầng và quy trình phê duyệt liên quan.

## 10. Chu trình phụ thuộc và độ sâu của graph

Đồ thị có thể chứa chu trình: service A gọi B, B gọi C và C lại gọi A. Đối với runtime, chu trình có thể gây khó debug, coupling cao hoặc rủi ro khuếch đại sự cố. Với quan hệ mềm hoặc bất đồng bộ, một chu trình đôi khi được thiết kế có chủ đích.

Các kiểm tra hữu ích:

- **Phát hiện strongly connected components** để tìm nhóm node có vòng phụ thuộc.
- **Độ sâu dependency**: số bước từ component tới resource hoặc service nền.
- **Fan-in**: số consumer/phụ thuộc vào một node; fan-in cao gợi ý cần ưu tiên đánh giá thay đổi.
- **Fan-out**: số dependency một component cần; fan-out cao có thể làm tăng độ phức tạp vận hành.
- **Single point of failure tiềm năng**: node dùng chung mà nhiều luồng nghiệp vụ phụ thuộc, nhưng phải xác minh kiến trúc HA/fallback trước khi kết luận.

Không nên áp dụng một giới hạn số cạnh cứng cho mọi service. Một API gateway, orchestration component hoặc data processor có thể có nhiều quan hệ hợp lệ. Chỉ số graph là **tín hiệu cho review**, cần đối chiếu hành vi thực tế và mức quan trọng nghiệp vụ.

## 11. Dependency graph trong hành trình self-service và vận hành IDP

| Hành trình | Cách dùng graph | Guardrail đi kèm |
|---|---|---|
| **Tạo service từ template** | Sinh Component, owner, System, API cung cấp/tiêu thụ, resource khởi đầu | Kiểm tra entity ref, owner hợp lệ, không trùng ID |
| **Cấp database/queue** | Gắn resource mới hoặc hiện có vào component yêu cầu | Kiểm tra quota, quyền, phân loại dữ liệu, môi trường |
| **Triển khai** | Hiển thị dependency thiết yếu và dịch vụ liên quan theo môi trường | Kiểm tra quyền deploy, policy readiness và điều kiện cần |
| **Thay đổi API** | Tìm consumer, owner và phiên bản hợp đồng | Contract testing, deprecation window, thông báo thích hợp |
| **Xử lý sự cố** | Điều hướng từ node lỗi sang dependencies, owner, runbook và telemetry | Kiểm tra timestamp, nguồn runtime và quyền truy cập |
| **Ngừng một resource** | Tạo danh sách service/ứng dụng có thể chịu ảnh hưởng | Xác minh usage, xác nhận owner và approval trước khi xóa |
| **Onboarding service cũ** | Phát hiện dependency và owner còn thiếu | Reconcile với dữ liệu khai báo, đánh dấu edge chưa xác minh |

### Tích hợp vào golden path

Khi developer tạo **checkout-api** từ template chuẩn, workflow có thể yêu cầu chọn **system**, **owner**, danh sách **API dự định tiêu thụ** và **loại resource cần cấp**. Bộ máy provisioning tạo resource qua self-service API, lưu định danh resource vào metadata catalog, và tạo liên kết từ component tới resource.

Những điều kiện quan trọng cần kiểm tra ở backend: người yêu cầu có quyền dùng resource không, resource có thuộc đúng môi trường không, dữ liệu có phù hợp phân loại bảo mật không, và thao tác có idempotent để retry không gây tạo trùng không.

Catalog **không tự thực thi cấp quyền**. Nó lưu và hiển thị quan hệ để portal điều hướng hoặc hỗ trợ policy; IAM, CI/CD, provisioning controller và deployment engine vẫn phải tự kiểm tra ủy quyền tại thời điểm hành động.

### Tích hợp vào xử lý sự cố

Khi **orders-db** có độ trễ tăng, SRE có thể tìm các service khai báo dependsOn hoặc được quan sát kết nối đến database, rồi truy cập owner, dashboard, logs, traces và runbook. Các tuyến điều tra nên có:

- Tên resource và môi trường đang ảnh hưởng.
- Độ mới của trạng thái/graph và bằng chứng quan hệ.
- Danh sách consumer được khai báo, consumer quan sát và phần giao nhau.
- Kênh liên hệ đội chịu trách nhiệm, mức ưu tiên và SLO liên quan.

Điều này giảm thời gian định vị thông tin; không thay thế chẩn đoán thực tế hay quan sát hệ thống.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao gây hại? | Hướng khắc phục |
|---|---|---|
| Đảo chiều dependsOn | Truy vấn blast radius trả ngược kết quả | Định nghĩa ví dụ A → B và kiểm tra hướng bằng test dữ liệu |
| Trộn partOf, ownedBy với dependency runtime | Graph hiển thị quá nhiều tác động giả | Giữ relation có kiểu và rule traversal tách biệt |
| Gắn mọi service cùng một database chung | Mất độ chính xác về schema, region hoặc tenancy | Xác định ranh giới Resource hợp lý |
| Một Component cho từng replica | Trùng danh tính, graph lớn không cần thiết | Tách component logic và deployment instances |
| Một API được coi là mọi endpoint đang chạy | Không xác định đúng consumer hoặc phiên bản | Gắn API contract và môi trường/phiên bản khi cần |
| Chỉ dựa vào dữ liệu khai báo | Dễ quên dependency mới | Đối chiếu tracing, IaC và inventory |
| Chỉ dựa vào tracing | Không thấy dependency hiếm khi hoạt động | Giữ declared relations và provenance |
| Tự xóa edge khi không có traffic | Có thể bỏ sót đường dự phòng hoặc batch jobs | Đánh dấu stale, yêu cầu xác minh trước retire |
| Không có owner cho quan hệ | Không ai giải quyết xung đột dữ liệu | Gắn trách nhiệm xác minh với service owner |
| Coi graph là nguồn quyền thực thi | Có thể cho phép thao tác vượt quyền | Tách metadata visibility và authorization |
| Hiển thị mọi sơ đồ không lọc | Người dùng khó thấy quan hệ cần thiết | Filter theo relation type, environment, depth và search |

## 13. Chất lượng dữ liệu, kiểm tra tự động và đo trải nghiệm

Không phải graph có nhiều edge là graph tốt. Một số chỉ số chất lượng:

| Chỉ số | Định nghĩa đề xuất | Ý nghĩa |
|---|---|---|
| **Tỷ lệ ref hợp lệ** | Số relation có source/target resolve được / tổng relation trong phạm vi | Có thể điều hướng graph không? |
| **Tỷ lệ xác minh dependency** | Quan hệ quan trọng được owner xác nhận trong chu kỳ / tổng quan hệ quan trọng | Graph có được duy trì? |
| **Độ bao phủ runtime** | Workload/tài nguyên trong inventory có mapping catalog hợp lệ / tổng đối tượng thuộc phạm vi | Bản đồ có bỏ sót thực thể? |
| **Tỷ lệ edge chưa đối soát** | Relation có mâu thuẫn declared–observed hoặc quá hạn / tổng relation có thể đối soát | Có bao nhiêu quan hệ cần kiểm tra? |
| **Độ mới nguồn quan sát** | Số edge runtime trong ngưỡng freshness / số edge runtime thuộc phạm vi | Có thể tin trạng thái theo thời gian? |
| **Thời gian tìm phạm vi ảnh hưởng** | Trung vị từ lúc nhập node thay đổi đến khi có danh sách owner/candidate cần kiểm tra | Trải nghiệm impact analysis |
| **Tỷ lệ hoàn thành tác vụ** | Tỷ lệ developer/SRE tìm đúng dependency và đầu mối trong bài thử thực tế | Giá trị thực cho người dùng |

Ví dụ, hệ thống có **250 quan hệ dependsOn thuộc phạm vi production**, trong đó **225 relation có source và target đều giải quyết được**. Tỷ lệ ref hợp lệ là **225 / 250 = 90%**. Cần phân loại 25 quan hệ còn lại theo thiếu entity, sai namespace, đổi tên hoặc thiếu quyền hiển thị trước khi sửa.

**Cẩn trọng với mẫu số:** inventory độc lập giúp đo coverage; dùng riêng dữ liệu đã vào catalog làm mẫu số có thể che giấu các service và resource chưa được phát hiện.

### Kiểm tra tự động có ích

Trong CI hoặc ingestion pipeline có thể:

1. Validate YAML, kind, schema, namespace/name và các quan hệ tham chiếu.
2. Phát hiện relation trùng, tự phụ thuộc bất thường hoặc target chưa tồn tại.
3. Kiểm tra owner, lifecycle và system liên quan.
4. Phân biệt lỗi chặn (identity sai, policy vi phạm) và cảnh báo (edge chưa xác minh).
5. Phát hiện thay đổi API hoặc resource quan trọng cần review của các owner liên quan.
6. Báo cáo ingestion lỗi, telemetry thiếu và xung đột khai báo–quan sát.

Không nên **tự động chặn mọi lần deploy** chỉ vì catalog thiếu một relation có độ tin cậy thấp. Đặt chính sách dựa trên độ quan trọng, bằng chứng, mức độ ảnh hưởng và đường xử lý exception rõ ràng.

## 14. Lộ trình triển khai dependency modeling cho một platform team

1. **Chọn use case ưu tiên.** Ví dụ: xác định owner và consumer khi thay đổi API checkout; tìm service có thể bị ảnh hưởng khi database production lỗi.
2. **Chốt entity taxonomy.** Bắt đầu với Component, API, Resource, System và Group; quy ước canonical ID và namespace.
3. **Chốt nghĩa của relation và chiều.** Công bố examples cho dependsOn, providesApis, consumesApis, partOf và ownedBy. Phân biệt cạnh khai báo, suy luận và quan sát.
4. **Xây một graph nhỏ nhưng đầy đủ.** Chọn một system thật, đăng ký service, API và tài nguyên liên quan; xác minh owner và reference.
5. **Tích hợp một nguồn tự động trước.** Ví dụ IaC cho database hoặc API registry cho hợp đồng; kèm provenance và timestamp.
6. **Bổ sung runtime khi có nhu cầu.** Ghép tracing và inventory theo canonical ID, kiểm tra false positive/false negative trước khi dùng quyết định nhạy cảm.
7. **Đưa vào golden path và workflow thay đổi.** Template sinh các relation đúng chuẩn; cập nhật relation khi cấp tài nguyên hoặc đổi API.
8. **Đo task success.** Cho developer mới và SRE thực hiện tình huống thực tế: tìm provider, tìm consumer, xác định phạm vi ảnh hưởng; dùng phản hồi để cải thiện mô hình.

Trong cấu trúc trách nhiệm, **platform team** sở hữu schema, ingestion, traversal, guardrail và trải nghiệm portal; **service owner** xác nhận phụ thuộc logic và hợp đồng; **nhóm vận hành** giúp đối chiếu dữ liệu runtime. Đồ thị có giá trị lâu dài khi quy trình cập nhật quan hệ là một phần tự nhiên của phát triển và triển khai.

## 15. Bài tập thực hành

**Bối cảnh:** Một tổ chức có web-checkout, checkout-api, pricing-api, fraud-api và order-worker. Web-checkout sử dụng checkout-public-api do checkout-api cung cấp. Checkout-api gọi pricing-api đồng bộ, ghi orders-db và phát sự kiện order-created lên event bus; order-worker đọc sự kiện rồi ghi reporting-db. Ở staging, fraud-api được bật để thử nghiệm; production chưa bật. Một số event consumer chưa có trace.

**Yêu cầu:**

1. Chọn Component, API và Resource cho mô hình, đưa ra canonical reference của từng entity quan trọng.
2. Vẽ chiều của cạnh dependsOn, providesApi, consumesApi và cho biết quan hệ nào chỉ áp dụng staging.
3. Xác định tại sao web-checkout không nhất thiết phải có dependsOn trực tiếp tới checkout-api khi đã có API contract.
4. Nếu orders-db gặp sự cố ở production, liệt kê **ứng viên cần kiểm tra** và phân biệt phụ thuộc trực tiếp với gián tiếp.
5. Thiết kế hai cách xác minh quan hệ tới event bus khi tracing không hiển thị mọi consumer.
6. Đề xuất hai quy tắc CI và ba chỉ số để đánh giá chất lượng graph.

**Gợi ý lời giải:** web-checkout consumesApi checkout-public-api; checkout-api providesApi cùng API; checkout-api dependsOn pricing-api, orders-db và event bus nếu luồng publish yêu cầu. Order-worker phụ thuộc vào event bus và reporting-db; nên phân biệt producer–consumer bằng API/event contract hoặc metadata mở rộng nếu cần phân tích propagation chính xác. Quan hệ với fraud-api cần scope **staging**, không đưa mặc định vào production. Khi orders-db lỗi, checkout-api là consumer trực tiếp; web-checkout có thể chịu ảnh hưởng gián tiếp thông qua API. Không xem order-worker chắc chắn bị ảnh hưởng nếu nó chỉ tiêu thụ sự kiện không cần orders-db trực tiếp. Có thể dùng IaC, cấu hình topic/subscription, broker metrics và owner review để bù cho tracing. Kiểm tra ref hợp lệ, owner và environment scope; đo ref validity, edge freshness và task success.

## 16. Câu hỏi tự kiểm tra

1. Với A dependsOn B, khi B ngừng hoạt động, cần duyệt theo chiều nào để tìm candidate dependents?
2. Cùng thuộc System commerce có đủ kết luận hai Component gọi nhau không? Vì sao?
3. Vì sao nên mô hình hóa API như thực thể riêng thay vì chỉ dùng URL endpoint?
4. Khi nào cần phân biệt resource logic và database instance theo vùng/môi trường?
5. Tại sao một dependency không xuất hiện trong tracing không chứng minh dependency đó không tồn tại?
6. Quan hệ được phát hiện từ IaC có chứng minh ứng dụng thực sự đang sử dụng resource không?
7. Thay đổi API có thể tác động tới nhóm nào, và metadata nào giúp liên lạc đúng người?
8. Khi phát hiện chu trình A → B → C → A, cần kiểm tra những yếu tố nào trước khi kết luận đó là lỗi kiến trúc?
9. Vì sao catalog không đủ cơ sở để tự động cho phép deploy hoặc xóa database?
10. Nếu tỷ lệ relation hợp lệ 100% nhưng developer vẫn không tìm đúng dependency production, bạn sẽ xem lại khía cạnh nào?

## Kết luận

Mô hình hóa phụ thuộc giúp software catalog trở thành **bản đồ kiến trúc có ngữ nghĩa** thay vì một danh bạ tên service. Tách rõ Component, API, Resource, System và Group; ghi đúng **loại, chiều, phạm vi và nguồn bằng chứng của quan hệ** là nền tảng cho tìm kiếm, thay đổi an toàn và xử lý sự cố hiệu quả.

Trong **Internal Developer Platform**, dependency graph kết nối **service catalog với template, self-service API, cấp tài nguyên, guardrail và vận hành nền tảng**. Một graph có giá trị cần vừa dễ tra cứu vừa có quy trình cập nhật và xác minh bền vững; mọi phân tích tác động phải nói rõ mức độ tin cậy và ngữ cảnh runtime trước khi được dùng làm cơ sở ra quyết định.
