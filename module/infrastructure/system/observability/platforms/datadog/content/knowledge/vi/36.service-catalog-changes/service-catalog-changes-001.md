# Catalog trong Internal Developer Portal và mô hình entity

Khi Checkout bắt đầu chậm, nhóm trực cần nhiều hơn một biểu đồ latency. Họ cần biết dịch vụ do ai sở hữu, mã nguồn nằm ở đâu, runbook nào nên dùng, nó phụ thuộc database hay queue nào và thay đổi gần đây có liên quan đến phần nào của hệ thống.

Catalog trong Datadog tập hợp những ngữ cảnh đó quanh các **entity**. Entity đại diện cho đối tượng kỹ thuật có danh tính, metadata và quan hệ với các đối tượng khác. Kết hợp định nghĩa do nhóm quản lý với telemetry giúp người vận hành đi từ tên thành phần đến bằng chứng và người có trách nhiệm.

Bài học thuộc nội dung Catalog và thay đổi, tập trung vào nền tảng của Internal Developer Portal, mô hình entity và cách tổ chức một tập thành phần có ích cho quan sát hệ thống.

Sau bài học, bạn có thể:

- Giải thích vai trò của Catalog trong Internal Developer Portal.
- Phân biệt entity, metadata, telemetry và relationship.
- Chọn loại entity phù hợp cho service, system, API, datastore, queue và frontend.
- Đọc cấu trúc định nghĩa v3 ở mức nền tảng.
- Liên kết danh tính entity với nguồn dữ liệu quan sát.
- Chuẩn bị một mô hình nhỏ có owner, tài liệu và quan hệ đủ để điều tra.

Tên hệ thống, team, đường dẫn và các giá trị YAML trong bài là ví dụ tự xây dựng. Ví dụ dùng schema v3; khi thực hành, cần xác nhận phiên bản và tính năng mà Datadog site của tổ chức hỗ trợ.

## 1. Catalog nằm ở đâu trong Internal Developer Portal?

### 1.1. Internal Developer Portal tập hợp ngữ cảnh và công việc kỹ thuật

Datadog Internal Developer Portal, viết tắt IDP, kết hợp metadata phần mềm, telemetry và quy trình làm việc. Các thành phần gồm Catalog, Scorecards, Self-Service Actions, Engineering Reports và Overview Pages. [Getting Started with Internal Developer Portal](https://docs.datadoghq.com/getting_started/internal_developer_portal/).

Có thể hiểu vai trò qua những câu hỏi:

| Thành phần | Câu hỏi điển hình |
| --- | --- |
| Catalog | Chúng ta có những thành phần nào, ai sở hữu và chúng liên quan ra sao? |
| Scorecards | Những thành phần đó đáp ứng tiêu chuẩn vận hành nào? |
| Self-Service Actions | Có tác vụ chuẩn hóa nào người phát triển có thể thực hiện? |
| Engineering Reports | Chất lượng hoặc thực hành kỹ thuật đang thay đổi thế nào? |
| Overview Pages | Đội của tôi nên chú ý những thành phần và công việc nào? |

Bài học này tập trung vào Catalog. Một inventory có danh tính và ownership rõ là nền tảng để những hoạt động còn lại có đúng đối tượng.

### 1.2. Catalog là điểm vào để hiểu đối tượng đang vận hành

Catalog có các góc nhìn về ownership, reliability, performance, security, costs, software delivery, relationships và infrastructure. [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/).

Không phải entity nào cũng tự có đủ dữ liệu ở mọi góc nhìn. Chất lượng ngữ cảnh phụ thuộc nguồn đã kết nối, định nghĩa đã bổ sung và telemetry đang có.

Ví dụ, một service được khai báo trước khi instrument có thể đã có owner và runbook nhưng chưa có traces để phân tích latency.

### 1.3. Một kết quả sử dụng cụ thể

Trong tình huống Checkout chậm, người trực muốn đi được theo chuỗi:

```text
Entity Checkout
  → owner và kênh liên hệ
  → dashboard hoặc monitor phù hợp
  → dependency liên quan
  → logs/traces trong đúng môi trường
  → runbook hoặc mã nguồn cần xem
```

Nếu phải hỏi nhiều người chỉ để tìm owner hoặc runbook, metadata của Catalog chưa phục vụ tốt tình huống vận hành đó.

Mục tiêu không phải làm đầy mọi ô bằng mọi giá. Cần ưu tiên dữ liệu giúp kỹ sư trả lời câu hỏi và thực hiện bước tiếp theo.

## 2. Entity, metadata, telemetry và relationship

### 2.1. Entity là đối tượng được định danh

Ví dụ:

```text
service:checkout-api
queue:order-events
datastore:orders-postgres
system:checkout
```

Cách ghi `kind:name` trong bài dùng để nhận diện loại và tên khi tham chiếu. Khi dùng công cụ hoặc API, cần tuân theo dạng tham chiếu mà schema và đối tượng thực tế yêu cầu.

Entity không nhất thiết bằng một tiến trình hoặc một container. Nó biểu diễn một thành phần có ý nghĩa trong mô hình mà tổ chức quản lý.

### 2.2. Metadata giải thích đối tượng

Metadata có thể trả lời:

- Tên dễ đọc là gì?
- Thành phần này làm việc gì?
- Team nào chịu trách nhiệm?
- Runbook và repository nằm ở đâu?
- Nó đang ở giai đoạn vòng đời nào?
- Thành phần quan trọng đến mức nào theo quy ước nội bộ?

Một tài liệu tốt nên mô tả chức năng, không chỉ lặp lại tên:

```text
Tên:
  checkout-api.

Mô tả ít hữu ích:
  service Checkout.

Mô tả cụ thể hơn:
  tiếp nhận yêu cầu đặt hàng, kiểm tra dữ liệu
  và điều phối việc xác nhận thanh toán.
```

### 2.3. Telemetry phản ánh hoạt động quan sát được

Telemetry gồm những dữ liệu như request, error, duration, log, trace hoặc trải nghiệm frontend.

Ví dụ:

```text
Metadata:
  Checkout do team checkout-platform sở hữu.

Telemetry:
  error rate của Checkout tăng từ 14:05 tại prod.

Hai dữ liệu kết hợp:
  biết phần đang bị ảnh hưởng và nhóm cần điều tra.
```

Một owner đúng không chứng minh service khỏe. Một service có traces không tự bảo đảm owner, tài liệu và runbook đã được điền đúng.

### 2.4. Relationship mô tả liên hệ giữa các đối tượng

Có ít nhất hai ý nghĩa nên tách:

```text
Thành phần của:
  checkout-api thuộc system checkout.

Phụ thuộc:
  checkout-api cần orders-postgres để xử lý công việc.
```

Thuộc cùng system không có nghĩa hai thành phần gọi trực tiếp nhau. Ngược lại, một dịch vụ có thể phụ thuộc thành phần dùng chung nằm trong system khác.

Khi đọc đồ thị, hãy xác định cạnh đang mô tả loại quan hệ nào.

## 3. Chọn loại entity theo đối tượng cần mô hình hóa

### 3.1. Các loại native

Catalog có các loại native như service, system, API, datastore, queue và frontend. [Datadog Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/).

| Loại | Ý nghĩa trong mô hình ví dụ | Đối tượng minh họa |
| --- | --- | --- |
| Service | Thành phần thực hiện một phần công việc | checkout-api |
| System | Tập thành phần phối hợp cho chức năng rộng hơn | checkout |
| API | Nhóm endpoint có ý nghĩa logic hoặc giao diện được cung cấp | checkout-public-api |
| Datastore | Thành phần lưu trữ dữ liệu | orders-postgres |
| Queue | Thành phần truyền hoặc lưu chuyển thông điệp | order-events |
| Frontend | Ứng dụng phía người dùng | checkout-web |

Bảng mô tả lựa chọn mô hình, không yêu cầu mỗi ứng dụng phải có đủ tất cả các loại.

### 3.2. Service không đồng nhất với API

Một service có thể thực hiện nhiều endpoint và các công việc nền. API lại biểu diễn một giao diện logic mà người dùng hoặc thành phần khác sử dụng.

Ví dụ:

```text
Service checkout-api:
  triển khai xử lý yêu cầu.

API checkout-public-api:
  giao diện gồm các endpoint phục vụ đặt hàng.

Một thay đổi triển khai:
  có thể đổi code của service.

Một thay đổi giao diện:
  có thể đổi cách client dùng API.
```

Hai đối tượng liên quan nhưng phục vụ hai câu hỏi khác nhau. Nếu tổ chức chưa cần quản lý API như một đối tượng riêng, có thể bắt đầu bằng service và tài liệu giao diện.

### 3.3. System không đồng nhất với một host

Trong ví dụ, system `checkout` là nhóm thành phần phục vụ chức năng Checkout:

```text
checkout-web
checkout-api
checkout-worker
order-events
orders-postgres
```

Các thành phần có thể chạy trên nhiều host hoặc cluster. Tên system không mô tả một máy cụ thể và không tự quyết định vị trí triển khai.

### 3.4. Datastore và queue có vòng đời riêng

Một database dùng chung có thể phục vụ nhiều dịch vụ. Một queue có thể nối producer và consumer thuộc các team khác nhau.

Nếu coi tất cả là “service” chỉ để có một danh sách thống nhất, người đọc dễ mất thông tin về vai trò và trách nhiệm.

Trong mô hình ví dụ:

```text
checkout-api:
  nhận yêu cầu và gửi sự kiện.

order-events:
  chuyển sự kiện cho bên xử lý.

checkout-worker:
  nhận sự kiện và thực hiện công việc nền.

orders-postgres:
  lưu trạng thái đơn hàng.
```

Mô tả vai trò này giúp xác định hướng điều tra khi có chậm trễ hoặc thất lạc công việc.

### 3.5. Custom entity cần có lý do sử dụng rõ

Từ mô hình v3, Catalog cho tạo custom entity types để biểu diễn đối tượng không phù hợp loại native, như library, pipeline hoặc ML model. Cần tạo loại trước khi thêm entity thuộc loại đó. [Datadog Custom Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/custom_entities/).

Ví dụ, nhóm có thể muốn quản lý một thư viện dùng chung với owner và chính sách nâng cấp. Nhưng một tag phân loại thông thường chưa chắc cần biến thành một loại entity mới.

Trước khi tạo loại tùy chỉnh, hỏi:

```text
Có cần danh tính riêng không?
Có owner và vòng đời riêng không?
Có quan hệ cần tra cứu không?
Ai sẽ duy trì định nghĩa?
Câu hỏi vận hành nào không giải được bằng loại hiện có?
```

## 4. Danh tính là điểm nối giữa định nghĩa và telemetry

### 4.1. Tên kỹ thuật và tên hiển thị đảm nhiệm hai vai trò

Schema v3 có `metadata.name` cho tên entity, `displayName` cho tên dễ đọc và `metadata.id` do Datadog sinh. [Datadog Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json).

Ví dụ:

```yaml
metadata:
  name: checkout-api
  displayName: Checkout API
```

`displayName` có thể giúp người đọc nhận ra thành phần. Nó không phải cách thay cho việc khớp định danh telemetry.

Đừng tự đặt một ID nội bộ vào trường chỉ đọc do Datadog quản lý. Nếu cần lưu mã tham chiếu riêng, chọn cách mở rộng phù hợp schema và quy ước đã thống nhất.

### 4.2. Khớp tên với nguồn dữ liệu

Để tự liên kết entity với telemetry, tên định nghĩa phải khớp định danh chính của nguồn. Với phần lớn service, đó là giá trị tag `service`. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Ví dụ:

```text
APM:
  service:checkout-api

Định nghĩa:
  kind: service
  metadata.name: checkout-api
```

Nếu định nghĩa tên `checkout-backend` còn APM dùng `checkout-api`, thêm mô tả tốt chưa giải quyết được điểm nối danh tính.

### 4.3. Môi trường và phiên bản không tự biến thành entity mới

Giả sử telemetry có:

```text
service:checkout-api
env:prod
version:2027.01.17
```

Cần phân biệt:

- Service là đối tượng bạn đang đặt danh tính.
- Environment là ngữ cảnh triển khai cần lọc khi xem dữ liệu.
- Version là ngữ cảnh thay đổi theo các lần phát hành.

Không tự tạo một entity mới cho mọi version chỉ để ghi nhận mỗi lần triển khai. Trước hết xác định tổ chức xem “service” là gì và áp dụng quy ước nhất quán.

Nếu kiến trúc thật sự có các dịch vụ độc lập theo môi trường hoặc khu vực, cần có quyết định đặt tên và mô hình rõ ràng thay vì suy từ một bộ tag.

### 4.4. Inferred entity cần theo định danh thật đang được suy ra

Với datastore hoặc queue được suy ra từ telemetry, không mặc định tên mong muốn của nhóm là định danh mà Datadog đang dùng.

Quy trình đối chiếu:

```text
1. Mở entity đang được phát hiện.
2. Ghi loại và định danh thực tế.
3. Xem nguồn hoặc peer tags liên quan.
4. Bổ sung metadata hoặc dùng quy tắc tên được hỗ trợ.
5. Xác nhận telemetry đã nối với đúng đối tượng.
```

Không tạo thêm một datastore tên đẹp rồi mặc định nó đã hợp nhất với datastore suy ra. Đối tượng khai báo và đối tượng quan sát có thể vẫn tách nhau.

## 5. Catalog được điền từ nhiều nguồn

### 5.1. Tự phát hiện từ telemetry

Catalog có thể phát hiện entity từ APM, USM và RUM; APM/USM còn suy ra các dependency như datastore, queue hoặc bên cung cấp ngoài dù chúng chưa được instrument trực tiếp. RUM cung cấp frontend apps. [Discover Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/discover_entities/).

Điều được phát hiện phụ thuộc chất lượng và phạm vi telemetry. Không thấy một cạnh trên map chưa đủ để kết luận không có phụ thuộc.

Một tác vụ chỉ chạy cuối tháng có thể không xuất hiện trong khoảng dữ liệu đang xem. Một đường gọi chưa được instrument có thể chưa cung cấp bằng chứng đầy đủ.

### 5.2. Khai báo entity và bổ sung metadata

Bạn có thể khai báo qua UI hoặc quản lý định nghĩa bằng code, rồi import qua GitHub, GitLab, Terraform hoặc API phù hợp. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Cách khai báo hữu ích khi:

- Thành phần chưa có telemetry.
- Cần bổ sung ownership và tài liệu.
- Muốn mô hình hóa system hoặc quan hệ đã biết.
- Muốn giữ định nghĩa cùng quy trình review trong repository.

Khai báo một service không cài Agent, không instrument ứng dụng và không tự sinh traces. Nó chỉ tạo hoặc bổ sung đối tượng cùng metadata theo cơ chế nhập đã cấu hình.

### 5.3. Nhập từ inventory khác

Catalog hỗ trợ nhập từ các nguồn như Backstage hoặc ServiceNow. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/).

Khi đã có inventory khác, quyết định trước:

```text
Nguồn nào quản lý danh tính?
Nguồn nào quản lý ownership?
Nguồn nào quản lý links và mô tả?
Những trường nào được làm giàu trong Datadog?
Ai giải quyết khi hai nguồn khác nhau?
```

Một đường đồng bộ thành công về kỹ thuật chưa chứng minh ý nghĩa dữ liệu đã nhất quán.

### 5.4. Chọn nguồn quản lý để tránh ghi đè

Datadog lưu ý cập nhật cùng định nghĩa bằng source code integration và API có thể gây ghi đè không mong muốn. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Ví dụ quyết định quản lý:

```text
Định nghĩa Checkout:
  quản lý qua repository.

Thay ownership:
  sửa ở định nghĩa được review.

Kiểm tra:
  xem Catalog sau khi nguồn đó đồng bộ.

Không có thỏa thuận:
  tránh để một job API khác ghi lại owner cũ định kỳ.
```

Nguyên tắc này làm dữ liệu có thể giải thích và có nơi sửa rõ ràng.

## 6. Đọc cấu trúc định nghĩa v3

### 6.1. Các phần chính

Schema nền v3 yêu cầu `apiVersion`, `kind` và `metadata`; những phần như `spec`, `integrations`, `datadog` hoặc `extensions` phục vụ các ngữ cảnh riêng. [Datadog Entity Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json).

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
spec:
  lifecycle: production
```

YAML có cấu trúc gần cách khai báo tài nguyên quen thuộc, nhưng đây là định nghĩa Catalog. Nó không phải Kubernetes Deployment và không triển khai workload.

### 6.2. Metadata và spec

| Phần | Trả lời | Ví dụ |
| --- | --- | --- |
| apiVersion | Định nghĩa dùng phiên bản schema nào? | v3 |
| kind | Đây là loại entity nào? | service |
| metadata.name | Danh tính kỹ thuật là gì? | checkout-api |
| metadata.displayName | Tên dễ đọc là gì? | Checkout API |
| metadata.owner | Team chịu trách nhiệm là ai? | checkout-platform |
| metadata.links | Tài liệu và mã nguồn ở đâu? | runbook, repo |
| spec.lifecycle | Đang ở giai đoạn vòng đời nào? | production |
| spec.tier | Quan trọng theo quy ước nào? | "1" |
| spec.dependsOn | Phụ thuộc các entity nào? | datastore:orders-postgres |
| spec.componentOf | Là thành phần của đối tượng nào? | system:checkout |

Những trường quan hệ được hỗ trợ trong service schema v3. [Datadog Service Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json).

`tier` và `lifecycle` cần có quy ước chung. Nếu mỗi team hiểu tier “1” khác nhau, giá trị có thể hợp schema nhưng khó sử dụng để ưu tiên.

### 6.3. kind và type không cùng ý nghĩa

Ví dụ:

```text
kind: service
spec.type: web
```

`kind` chọn loại entity. `spec.type` mô tả dạng service trong định nghĩa.

Không đổi `kind` thành `web` chỉ vì đây là web service. Cũng không mặc định mọi trường có tên “type” ở các sản phẩm Datadog đều cùng mang một nghĩa.

### 6.4. Một định nghĩa service có đủ ngữ cảnh

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Tiep nhan yeu cau dat hang va dieu phoi xac nhan thanh toan.
  owner: checkout-platform
  additionalOwners:
    - name: platform-operations
      type: operator
  tags:
    - domain:commerce
    - product:checkout
  contacts:
    - name: Checkout support
      type: email
      contact: checkout@example.com
  links:
    - name: Checkout runbook
      type: runbook
      url: https://docs.example.com/runbooks/checkout
    - name: Checkout source
      type: repo
      url: https://git.example.com/commerce/checkout
spec:
  lifecycle: production
  tier: "1"
  type: web
  languages:
    - java
  dependsOn:
    - datastore:orders-postgres
    - queue:order-events
  componentOf:
    - system:checkout
```

Các trường metadata như owner, additionalOwners, contacts và links được mô tả trong [Metadata Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json). Những URL và email ở ví dụ là placeholder để thay bằng nguồn nội bộ thật.

Đây là một bản định nghĩa minh họa. Nó chưa xác nhận tên datastore và queue đã khớp các entity suy ra từ telemetry của tổ chức.

### 6.5. Đọc YAML theo câu hỏi vận hành

Từ ví dụ, người đọc cần trả lời được:

```text
Thành phần làm gì?
  tiếp nhận và điều phối yêu cầu đặt hàng.

Ai chịu trách nhiệm chính?
  checkout-platform.

Ai hỗ trợ vận hành?
  platform-operations.

Tài liệu cần xem?
  runbook và source links.

Nó thuộc hệ thống nào?
  checkout.

Nó phụ thuộc gì?
  orders-postgres và order-events theo khai báo.
```

Nếu các câu trả lời trong thực tế khác YAML, cần sửa dữ liệu tại nguồn quản lý đã chọn. Schema hợp lệ chưa chứng minh nội dung còn đúng.

## 7. Mô hình một system Checkout

### 7.1. Khai báo tập thành phần

System schema v3 dùng `spec.components` để liệt kê thành phần. [Datadog System Schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/system.schema.json).

```yaml
apiVersion: v3
kind: system
metadata:
  name: checkout
  displayName: Checkout System
  description: Cac thanh phan phuc vu luong dat hang.
  owner: checkout-platform
spec:
  lifecycle: production
  tier: "1"
  components:
    - service:checkout-api
    - service:checkout-worker
    - queue:order-events
    - datastore:orders-postgres
```

Danh sách này nói rằng các đối tượng cùng tham gia system. Nó không nói mọi thành phần đều gọi trực tiếp mọi thành phần khác.

### 7.2. Bổ sung các entity được tham chiếu

Ví dụ tối giản cho phần còn lại:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-worker
  owner: checkout-platform
spec:
  lifecycle: production
  dependsOn:
    - queue:order-events
    - datastore:orders-postgres
  componentOf:
    - system:checkout
---
apiVersion: v3
kind: queue
metadata:
  name: order-events
  owner: messaging-platform
---
apiVersion: v3
kind: datastore
metadata:
  name: orders-postgres
  owner: database-platform
```

Các định nghĩa dùng tên và owner giả định. Trước khi import, đối chiếu với entity hiện có để tránh tạo một đối tượng song song cho thành phần đã được phát hiện.

Trong thực tế, metadata của queue và datastore cũng nên có mô tả, tài liệu và cách liên hệ phù hợp.

### 7.3. Hai sơ đồ cho hai loại quan hệ

**Tổ chức thành phần**:

```mermaid
flowchart TB
    S[system:checkout]
    S --> A[service:checkout-api]
    S --> W[service:checkout-worker]
    S --> Q[queue:order-events]
    S --> D[datastore:orders-postgres]
```

Mũi tên ở sơ đồ trên nghĩa là system bao gồm thành phần.

**Luồng xử lý minh họa**:

```mermaid
flowchart LR
    U[Frontend Checkout] --> A[checkout-api]
    A --> D[(orders-postgres)]
    A --> Q[order-events]
    Q --> W[checkout-worker]
    W --> D
```

Mũi tên ở sơ đồ thứ hai minh họa hướng xử lý hoặc truyền dữ liệu. Nó không tự là ảnh chụp một dependency map đã quan sát được.

Việc ghi nhãn sơ đồ giúp người xem không suy ra hướng gọi runtime từ danh sách thành phần của system.

### 7.4. Quan hệ quan sát và quan hệ khai báo

Entity model v3 hỗ trợ quan hệ khai báo để bổ sung topology suy ra từ APM và USM. [Datadog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Ví dụ:

```text
Quan sát:
  trace gần đây cho thấy checkout-api gọi orders-postgres.

Khai báo:
  checkout-worker phụ thuộc order-events theo kiến trúc.

Cần kiểm tra:
  worker có hoạt động trong khoảng đang xem không?
  instrumentation có ghi đường xử lý đó không?
```

Một quan hệ khai báo cần được duy trì khi kiến trúc đổi. Một quan hệ quan sát cần được hiểu theo nguồn và khoảng dữ liệu.

### 7.5. Thành phần dùng chung cần ownership riêng

Database có thể được vận hành bởi team database-platform nhưng thuộc luồng chức năng Checkout. Điều này không mâu thuẫn.

Có thể tách trách nhiệm:

| Đối tượng | Team chịu trách nhiệm trong ví dụ |
| --- | --- |
| Checkout system | Điều phối chức năng và mục tiêu chất lượng của Checkout |
| checkout-api | Code và vận hành service |
| order-events | Nền tảng messaging hoặc owner đã thống nhất |
| orders-postgres | Vận hành datastore theo phạm vi trách nhiệm |

Tư cách thành phần của system không tự chuyển toàn bộ trách nhiệm về cùng một team.

## 8. Ownership phải dẫn được đến người có thể hành động

### 8.1. Owner là một liên kết trách nhiệm

Datadog khuyến nghị dùng Teams và giữ handle khớp chính xác khi khai báo ownership. Có thể đặt owner chính và thêm owners khác khi cần. [Define ownership for Catalog entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/ownership/).

Ví dụ:

```text
Team name:
  Checkout Platform.

Team handle:
  checkout-platform.

Entity owner:
  checkout-platform theo quy ước tham chiếu được hỗ trợ.
```

Nếu YAML dùng một tên khác với Team thực tế, người đọc có thể thấy một chuỗi owner nhưng mối liên kết cần thiết chưa hoạt động như mong muốn.

### 8.2. Owner, contact và lịch trực cần được phân biệt

```text
Owner:
  team chịu trách nhiệm về entity.

Contact:
  cách liên hệ hoặc nơi tìm hỗ trợ.

Lịch trực:
  ai đang nhận trách nhiệm phản ứng ở thời điểm hiện tại.

Đích thông báo:
  cấu hình thực tế đưa alert đến đâu.
```

Bổ sung owner không có nghĩa mọi monitor đã được cấu hình gửi đúng người. Cần đối chiếu luồng thông báo và tổ chức trực nếu muốn dùng ownership trong phản ứng sự cố.

### 8.3. Tránh sở hữu quá mơ hồ

Một service có nhiều bên liên quan vẫn cần biết ai chịu trách nhiệm chính cho những quyết định thường gặp.

Ví dụ:

```text
Lỗi code Checkout:
  team checkout-platform chủ trì.

Lỗi vận hành PostgreSQL:
  team database-platform phối hợp.

Lỗi liên kết chưa rõ:
  owner Checkout điều phối điều tra theo runbook.
```

Có nhiều owner không thay thế việc phân công trách nhiệm. Người mới cần biết bước đầu tiên mà không phải suy luận từ danh sách dài.

### 8.4. Inheritance cần được kiểm tra bằng giá trị thực tế

V3 có cơ chế kế thừa metadata từ hệ thống hoặc entity được tham chiếu. [Datadog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Nếu sử dụng, hãy kiểm tra owner, links và các giá trị thực nhận trên từng thành phần. Đặc biệt lưu ý đối tượng dùng chung thuộc nhiều hệ thống hoặc có metadata riêng.

Trong bài học, các owner quan trọng được ghi trực tiếp để người đọc dễ nhìn. Không coi owner của system là bằng chứng mọi datastore đã có đúng owner vận hành.

## 9. Hiểu phiên bản schema trước khi sao chép ví dụ

### 9.1. V3 và các phiên bản trước có cấu trúc khác nhau

Một số ánh xạ chính từ v2.x sang v3:

| Cấu trúc cũ | V3 |
| --- | --- |
| schema-version | apiVersion |
| dd-service | metadata.name |
| team | metadata.owner |
| links, contacts, description, tags ở cấp cũ | Trong metadata |
| lifecycle, tier, languages, type | Trong spec |
| application dùng nhóm service | Mô hình system riêng |

Các thay đổi này nằm trong tài liệu [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Đừng ghép hai schema thành một tài liệu:

```text
Có apiVersion: v3
nhưng vẫn đặt dd-service ở gốc,
hoặc đặt team theo cấu trúc v2.
```

Khi đọc tài liệu cũ mang tên Service Catalog, trước hết xác định phiên bản và kiểu entity của ví dụ.

### 9.2. Khả năng hỗ trợ phụ thuộc site và tính năng

Tài liệu hiện có ghi chú Preview cho phiên bản Catalog mới và giới hạn schema v3 trên một số Datadog sites. [Datadog Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/).

Khi thực hành:

1. Xác nhận site và giao diện của tổ chức.
2. Xem phiên bản definition đang được chấp nhận.
3. Dùng schema tương ứng.
4. Nếu đã có v2.x, lập kế hoạch chuyển đổi riêng.
5. Không thay toàn bộ inventory chỉ vì bài học dùng v3.

Mô hình danh tính, ownership và quan hệ vẫn có giá trị khi tổ chức chưa sử dụng mọi khả năng của v3.

### 9.3. Schema validation và kiểm tra ý nghĩa là hai việc khác nhau

Schema validation có thể phát hiện thiếu trường, trường đặt sai hoặc kiểu giá trị không phù hợp.

Nó chưa khẳng định:

- Team handle tồn tại và còn đúng.
- Runbook còn truy cập được.
- Service name khớp telemetry.
- Dependency khai báo đúng kiến trúc.
- Mức tier phản ánh độ quan trọng.
- Dữ liệu đang đủ mới để điều tra.

Một definition hợp schema là điều kiện kỹ thuật cần thiết. Để Catalog có ích, cần thêm bằng chứng về nội dung và khả năng sử dụng.

## 10. Dùng Catalog để bắt đầu điều tra và xem thay đổi

### 10.1. Từ entity đến tín hiệu

Giả sử người trực nhận cảnh báo Checkout chậm:

```text
1. Mở entity đúng service.
2. Chọn đúng môi trường hoặc phạm vi dữ liệu.
3. Xem owner và runbook.
4. Xem latency, traffic, error và monitor liên quan.
5. Xem dependency đang có biểu hiện tương ứng.
6. Mở logs/traces cùng khoảng thời gian.
```

Catalog cung cấp ngữ cảnh để bắt đầu. Logs, metrics và traces vẫn là nơi kiểm tra diễn biến và bằng chứng cụ thể.

### 10.2. Entity sai danh tính làm điều tra lệch

Ví dụ:

```text
Alert:
  service:checkout-api, env:prod.

Entity mở nhầm:
  một đối tượng checkout-backend chưa liên kết telemetry.

Kết quả:
  có owner nhưng không thấy dữ liệu cần điều tra.
```

Đừng kết luận dịch vụ không có lỗi chỉ vì entity mở nhầm thiếu biểu đồ. Đối chiếu tên, loại và nguồn trước.

### 10.3. Thay đổi gần sự cố là đầu mối, chưa phải kết luận nguyên nhân

Một góc nhìn reliability có thể giúp thấy thành phần có deploy gần đây hoặc monitor đang lỗi. [Datadog Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/).

Nếu deploy xảy ra trước khi latency tăng, đó là một giả thuyết cần kiểm tra:

```text
Deployment:
  version mới tại 14:00.

Tín hiệu:
  latency tăng tại 14:05.

Cần đối chiếu:
  phiên bản nào nhận traffic?
  dependency nào chậm?
  region nào bị ảnh hưởng?
  rollback hoặc thay cấu hình có làm thay đổi diễn biến không?
```

Catalog giúp nối ngữ cảnh phần mềm với quan sát. Nó không tự chứng minh deploy là nguyên nhân của mọi biến động gần đó.

### 10.4. Quan hệ dependency giúp chọn phạm vi điều tra

Nếu checkout-api phụ thuộc orders-postgres và cả hai cùng có biểu hiện bất thường, người trực có thêm hướng kiểm tra.

Nhưng đồ thị phụ thuộc không cho biết mọi lỗi đều lan qua mọi cạnh. Cần xem request, truy vấn, queue lag hoặc trace tương ứng với tình huống đang xảy ra.

Giữ sự khác biệt giữa “có quan hệ” và “đã có bằng chứng tác động qua quan hệ đó”.

## 11. Thực hành tạo một inventory nhỏ

### 11.1. Bắt đầu từ câu hỏi, không bắt đầu từ hàng trăm entity

Chọn một chức năng:

```text
Checkout:
  một system;
  hai service;
  một queue;
  một datastore.
```

Câu hỏi cần giải được:

- Người mới tìm owner ở đâu?
- Runbook đầu tiên là gì?
- Service nào gửi và nhận sự kiện?
- Datastore nào cần phối hợp khi có lỗi?
- Tên nào dùng để lọc telemetry?

Nếu mô hình nhỏ chưa trả lời được, mở rộng toàn tổ chức sẽ làm vấn đề lớn hơn.

### 11.2. Chuẩn bị bảng danh tính

| Kind | Tên dự kiến | Nguồn xác minh danh tính | Owner dự kiến |
| --- | --- | --- | --- |
| system | checkout | Quyết định nhóm chức năng | checkout-platform |
| service | checkout-api | service tag của telemetry | checkout-platform |
| service | checkout-worker | service tag của telemetry | checkout-platform |
| queue | order-events | Entity hoặc định danh queue thực tế | messaging-platform |
| datastore | orders-postgres | Entity hoặc định danh datastore thực tế | database-platform |

Cột “nguồn xác minh” giúp tránh tạo một inventory chỉ có tên do nhóm tưởng tượng.

### 11.3. Tạo qua UI hoặc chuẩn bị definition

UI có luồng **Catalog Setup & Config → Create a New Entry → Kind**, cho nhập metadata và xem YAML/JSON được tạo. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/).

Trong môi trường được phép:

1. Tìm entity hiện có trước.
2. Chọn loại phù hợp.
3. Nhập tên đúng định danh.
4. Bổ sung owner và links quan trọng.
5. Xem definition và các lỗi schema.
6. Lưu nếu thuộc phạm vi thực hành được phép.
7. Mở lại entity để đối chiếu.

Nếu chỉ có nhiệm vụ thiết kế, hoàn thành bảng và YAML minh họa là đủ; không cần tạo tài nguyên thật.

### 11.4. Kiểm tra cả nguồn metadata và nguồn telemetry

Sau khi entity đã được nhập trong bài thực hành, xác minh:

```text
Danh tính:
  đúng kind và name.

Metadata:
  owner và links đúng.

Nguồn quản lý:
  biết nơi cần sửa definition.

Telemetry:
  đúng service và phạm vi đang xem.

Quan hệ:
  phân biệt thành phần của system và phụ thuộc.

Giới hạn:
  phần nào chưa được instrument hoặc chưa có dữ liệu.
```

Một entity không có telemetry vẫn có thể hữu ích cho inventory. Cần ghi rõ tình trạng đó để người đọc không kỳ vọng có dữ liệu mà chưa được thu.

## 12. Giữ Catalog có ích trong vòng đời phần mềm

### 12.1. Thay đổi phần mềm cần đi cùng thay đổi metadata liên quan

Những sự kiện nên kích hoạt xem lại definition:

- Chuyển ownership sang team khác.
- Đổi tên service hoặc instrumentation.
- Chia hoặc gộp service.
- Thay database, queue hoặc giao diện.
- Chuyển repository hoặc runbook.
- Đưa thành phần vào trạng thái deprecated.
- Ngừng vận hành một thành phần.

Không phải mọi deploy đều cần sửa Catalog. Cần sửa khi danh tính, trách nhiệm, tài liệu hoặc mô hình kiến trúc thay đổi.

### 12.2. Một nguồn định nghĩa cần có owner

Mẫu ghi nhận:

```text
Entity:
  service:checkout-api.

Definition source:
  repository và đường dẫn được quản lý.

Responsible team:
  checkout-platform.

Review triggers:
  ownership, naming, dependencies hoặc lifecycle thay đổi.

Verification:
  entity thực tế khớp definition và telemetry.
```

Điều này giúp sửa sai ở đúng nơi, tránh chỉnh UI rồi bị nguồn tự động ghi đè về giá trị cũ.

### 12.3. Metadata hỗ trợ thảo luận chi phí nhưng không tự là phân bổ đầy đủ

Biết owner và system giúp xác định bên cần trao đổi khi telemetry hoặc chi phí hạ tầng tăng.

Tuy nhiên, một tag Catalog không tự chứng minh mọi log, trace hoặc resource đã được phân bổ chi phí chính xác. Muốn đưa ra kết luận, cần dữ liệu và cơ chế liên kết tương ứng.

Trong vận hành:

```text
Catalog:
  xác định thành phần và trách nhiệm.

Dữ liệu chi phí/thu thập:
  xác định nguồn tăng và khối lượng.

Quyết định:
  chọn điều chỉnh có giữ được khả năng quan sát cần thiết.
```

### 12.4. Chọn tiêu chí hoàn thiện gắn với công việc

Một bộ tiêu chí nội bộ cho inventory nhỏ có thể là:

| Tiêu chí | Bằng chứng |
| --- | --- |
| Có danh tính nhất quán | Khớp entity và telemetry |
| Có owner hành động được | Team tồn tại và nhận trách nhiệm |
| Có đường điều tra | Runbook hoặc dashboard đúng phạm vi |
| Có nguồn definition | Biết nơi sửa và lịch sử thay đổi |
| Có quan hệ hữu ích | Giải thích được luồng chức năng |
| Có giới hạn rõ | Biết phần chưa được quan sát |

Đây là tiêu chí thực hành do bài đề xuất, không phải tuyên bố mọi rule Scorecard mặc định đều kiểm tra các điều này.

## 13. Bài tập mô hình hóa và bàn giao

### 13.1. Phần A: phân loại đối tượng

Với các mục sau, chọn cách biểu diễn và giải thích:

```text
Một API xử lý đặt hàng.
Một giao diện public gồm nhiều endpoint.
Một database dùng chung.
Một queue truyền sự kiện.
Một ứng dụng web dùng RUM.
Toàn bộ chức năng Checkout.
Một version vừa được deploy.
Một tài liệu runbook.
```

Lưu ý rằng version và runbook không bắt buộc phải là entity. Chúng có thể là ngữ cảnh thay đổi hoặc metadata của đối tượng khác, tùy nhu cầu.

### 13.2. Phần B: lập hai loại quan hệ

Vẽ riêng:

```text
Quan hệ tổ chức:
  thành phần nào thuộc system Checkout?

Quan hệ phụ thuộc:
  thành phần nào cần thành phần nào để làm việc?
```

Ghi mỗi quan hệ là khai báo theo kiến trúc hay đã được xác nhận bằng telemetry. Nếu chưa có bằng chứng, đánh dấu phần cần kiểm tra.

### 13.3. Phần C: tìm lỗi trong một inventory giả định

Giả sử:

```text
APM dùng checkout-api.
Definition dùng checkout-backend.
Owner là Checkout Team nhưng Team handle là checkout-platform.
Runbook dẫn tới tài liệu cũ.
System có database nhưng không có queue.
Worker chưa được instrument.
```

Với từng vấn đề, ghi:

- Ảnh hưởng khi điều tra.
- Nguồn cần sửa.
- Bằng chứng xác nhận đã sửa đúng.
- Giới hạn còn lại sau khi sửa.

Không cần instrument worker ngay trong bài mô hình hóa. Cần phân biệt công việc metadata với công việc thu thập dữ liệu.

### 13.4. Mẫu bàn giao

```text
System:
  checkout.

Entities:
  danh sách kind và name đã xác minh.

Owners:
  team chính và bên phối hợp.

Definitions:
  nguồn quản lý và phiên bản schema.

Relationships:
  thành phần của system và dependency.

Observability:
  telemetry đã liên kết, phạm vi và phần còn thiếu.

Investigation:
  runbook, dashboard và mã nguồn.

Next maintenance:
  những thay đổi nào cần cập nhật definition.
```

Một người mới nhận bàn giao nên tìm được đúng thành phần và bắt đầu điều tra mà không phải hỏi lại toàn bộ kiến trúc.

## 14. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu phù hợp |
| --- | --- |
| Catalog chỉ là danh sách APM service | Mô hình entity còn có system, API, datastore, queue, frontend và loại tùy chỉnh |
| Một entity luôn bằng một container | Entity thể hiện đối tượng theo mô hình quản lý |
| Khai báo YAML tự tạo traces | Metadata và instrumentation là hai công việc khác nhau |
| displayName khớp là đủ | Cần đúng định danh kỹ thuật với nguồn telemetry |
| Mỗi version phải có entity riêng | Version thường là ngữ cảnh thay đổi cần được mô hình hóa có chủ đích |
| Thuộc cùng system nghĩa là gọi nhau | Membership và dependency là hai quan hệ khác nhau |
| Cạnh khai báo chứng minh có traffic hiện tại | Cần xem nguồn và khoảng quan sát |
| Owner đã có nghĩa là mọi alert tới đúng lịch trực | Cần kiểm tra kênh và cấu hình thông báo |
| Schema hợp lệ nghĩa là metadata còn đúng | Cần xác minh nội dung và khả năng sử dụng |
| Cập nhật cùng definition từ nhiều nguồn luôn được hợp nhất | Có thể ghi đè; cần nguồn quản lý rõ |
| Không thấy entity nghĩa là thành phần không tồn tại | Có thể chưa được phát hiện, nhập hoặc khai báo |
| Có nhiều metadata hơn luôn hữu ích hơn | Ưu tiên dữ liệu phục vụ câu hỏi và hành động thực tế |

Catalog có giá trị khi **danh tính nối được với telemetry, ownership dẫn được đến trách nhiệm và quan hệ giúp định hướng điều tra**. Bắt đầu từ một mô hình nhỏ, dùng đúng schema và giữ dữ liệu theo vòng đời phần mềm sẽ tạo nền tảng để phân tích thay đổi và vận hành hệ thống dựa trên dữ liệu.
