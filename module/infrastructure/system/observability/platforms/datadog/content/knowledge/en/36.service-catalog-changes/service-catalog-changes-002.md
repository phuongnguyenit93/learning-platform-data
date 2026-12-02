# Khai báo service, system, API và phụ thuộc theo schema hỗ trợ

Catalog hữu ích khi từ một dịch vụ đang lỗi, người vận hành biết được nó thuộc hệ thống nào, ai phụ trách, API nào được triển khai và những thành phần nào có thể liên quan. Để làm được việc đó, tên entity, loại entity và quan hệ phải có ý nghĩa nhất quán; một YAML đọc được nhưng chứa field không được hỗ trợ chưa tạo ra mô hình đáng tin cậy.

Trong tài liệu Datadog hiện tại, Catalog nằm trong Internal Developer Portal và dùng Entity Definitions để lưu metadata. Bài này sử dụng cấu trúc **schema v3** cho `service`, `system`, `api` và các quan hệ được thể hiện trong schema công khai. Trước khi áp dụng, kiểm tra schema, loại entity và kênh nhập mà Datadog site của tổ chức hỗ trợ; tài liệu hiện nêu giới hạn v3 ở các site Gov tương ứng. [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/)

Các entity, team và URL ví dụ dưới đây là dữ liệu minh họa. Chúng không tạo dịch vụ, gửi telemetry hay triển khai API. Mục tiêu của bài là viết định nghĩa đúng cấu trúc và biết cách kiểm tra rằng Catalog đã biểu diễn đúng mô hình mong muốn.

## 1. Tách service, system và API theo vai trò

| Loại entity | Đại diện cho điều gì trong ví dụ | Câu hỏi vận hành thường cần trả lời |
|---|---|---|
| `service` | Thành phần xử lý như `checkout-api` | Nó làm gì, ai sở hữu, quan sát và xử lý lỗi ở đâu? |
| `system` | Nhóm thành phần hợp tác cho chức năng đặt hàng | Những thành phần nào tạo thành hệ thống này? |
| `api` | Hợp đồng giao tiếp như API tạo đơn | Hợp đồng gồm những endpoint nào và service nào triển khai? |
| `datastore` | Kho dữ liệu như `orders-postgres` | Service nào phụ thuộc vào dữ liệu ở đây? |

Datadog mô tả system là nhóm entity hợp tác cho một chức năng rộng hơn; API là tập endpoint liên quan về mặt logic, có thể được mô tả bằng OpenAPI. Service và API vì thế không bắt buộc có quan hệ một-một. [Native Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/native_entities/)

Một service có thể triển khai nhiều API. Một API cũng có thể được nhiều service cùng triển khai. System gom các thành phần theo ranh giới vận hành hoặc chức năng; nó không tự là một process có request, CPU và log riêng.

### Ví dụ ranh giới mô hình

Trong một hệ thống đặt hàng:

- `system:ordering` chứa hai service, một API và một datastore.
- `service:checkout-api` tiếp nhận yêu cầu đặt hàng, gọi service thanh toán và ghi dữ liệu đơn.
- `service:payments-api` thực hiện phần xử lý thanh toán trong phạm vi của nó.
- `api:orders-v1` mô tả hợp đồng mà bên gọi sử dụng; service triển khai là `checkout-api`.
- `datastore:orders-postgres` là thành phần dữ liệu được khai báo rõ để chỉ ra phụ thuộc.

```mermaid
flowchart TB
    subgraph S[system:ordering]
        A[api:orders-v1]
        C[service:checkout-api]
        P[service:payments-api]
        D[datastore:orders-postgres]
        A -->|implementedBy| C
        C -->|dependsOn| P
        C -->|dependsOn| D
    end
```

Hộp system biểu thị thành viên; các mũi tên biểu thị hai loại quan hệ khác nhau. Không diễn giải việc nằm chung system thành việc mọi thành phần gọi trực tiếp lẫn nhau.

## 2. Chọn schema trước khi chọn field

Schema v3 dùng `apiVersion: v3`, `kind`, `metadata` và phần đặc tả `spec` theo từng loại. Schema nền yêu cầu `apiVersion`, `kind`, `metadata`; metadata yêu cầu `name`. Nhiều phần của schema giới hạn field được phép bằng `additionalProperties: false`. [Entity schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json), [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json)

Khung nhỏ nhất cho một service là:

```yaml
apiVersion: v3
kind: service
metadata:
  name: checkout-api
```

Khung này chưa đủ tốt cho vận hành dù thể hiện được các field bắt buộc của mô hình cơ bản. Chủ sở hữu, mô tả, liên kết và quan hệ cần được bổ sung theo chức năng thực tế.

### Không trộn cú pháp v2.x và v3

Với định nghĩa cũ, người đọc có thể gặp `schema-version`, `dd-service`, `team` và `application`. Khi chuyển sang v3, đổi cấu trúc theo phiên bản, không chỉ sửa một dòng version. Tài liệu migration của Datadog minh họa việc biến application thành một system riêng và liên kết service với system đó. [Migrate Your Service Definitions to v3](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/v3_migration/)

| Ý nghĩa | Dạng thường gặp ở v2.x | Dạng dùng trong ví dụ v3 |
|---|---|---|
| Phiên bản định nghĩa | `schema-version: v2.2` | `apiVersion: v3` |
| Tên service | `dd-service` | `metadata.name` của `kind: service` |
| Chủ sở hữu | `team` | `metadata.owner` |
| Nhóm ứng dụng | `application` | Entity `kind: system` và quan hệ thành viên |
| Thuộc tính kỹ thuật | Field theo schema v2.x | Field tương ứng dưới `spec` nếu kind hỗ trợ |

Bảng là hướng dẫn đọc sự thay đổi cấu trúc, không phải quy tắc đổi tên máy móc cho mọi field. Khi có nhiều service, một application cũ có thể cần được tổ chức lại trước khi chuyển thành system.

Số phiên bản trong đường dẫn API cũng khác số phiên bản schema. Catalog API dùng đường dẫn như `/api/v2/catalog/entity` để tiếp nhận định nghĩa entity `apiVersion: v3`; không vì thấy `/v2/` trong endpoint mà đổi nội dung thành schema v2. [Create or update entities](https://docs.datadoghq.com/api/latest/software-catalog/create-or-update-entities/)

## 3. Định danh ổn định là điểm nối giữa metadata và telemetry

`metadata.name` là tên dùng để định danh entity trong phạm vi kind/namespace của mô hình; `displayName` là tên thuận tiện để hiển thị. `metadata.id` là giá trị do Datadog sinh, chỉ đọc; không tự tạo UUID trong định nghĩa để ép Catalog nhận một entity khác. [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json)

Ví dụ:

```yaml
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Tiếp nhận yêu cầu đặt hàng và trả trạng thái xử lý cho bên gọi.
  owner: checkout-team
```

Đổi `displayName` để dễ đọc khác với đổi `name`. Đổi tên định danh có thể làm lệch tham chiếu và mối nối với telemetry; cần xử lý như thay đổi mô hình, không chỉ chỉnh câu chữ hiển thị.

Để tự động tương quan với telemetry, Datadog yêu cầu tên trong định nghĩa khớp chính xác định danh chính của dữ liệu. Với đa số service, đó là tag `service` theo Unified Service Tagging. [Set Up Catalog](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/)

Ví dụ, service đang phát `service:checkout-api` nên có định nghĩa service cùng tên. Một tag tổ chức `team:checkout` trên metadata không sửa được việc định nghĩa mang tên `checkout-service` nhưng telemetry lại mang tên `checkout-api`.

Không gắn version triển khai vào tên entity chỉ để phản ánh từng bản phát hành nếu service vẫn có cùng vai trò. Giữ định danh service ổn định và dùng tín hiệu triển khai thích hợp để điều tra phiên bản. Tương tự, đừng tự thêm environment vào tên khi nguồn telemetry vẫn dùng tên service chung; trước hết xác định quy ước định danh và phạm vi mà Catalog thực sự sử dụng.

## 4. Dùng đúng field quan hệ của từng kind

Phần `spec` không có một bộ field chung dùng được cho mọi entity. Bảng dưới đây theo các JSON Schema công khai riêng cho từng kind:

| Kind | Field được dùng trong bài | Ý nghĩa |
|---|---|---|
| `service` | `spec.dependsOn` | Danh sách thành phần service phụ thuộc |
| `service` | `spec.componentOf` | Danh sách thành phần hoặc system mà service là một phần |
| `system` | `spec.components` | Danh sách thành phần thuộc system |
| `system` | `spec.componentOf` | System này là một phần của thành phần lớn hơn |
| `api` | `spec.implementedBy` | Service triển khai hợp đồng API |
| `api` | `spec.interface` | Nguồn mô tả giao diện API |
| `api` | `spec.componentOf` | Thành phần hoặc system chứa API |

Danh sách quan hệ của service và system nhận các phần tử kiểu string. API cũng dùng string trong `implementedBy` và `componentOf`. [Service schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json), [System schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/system.schema.json), [API schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/api.schema.json)

### Thành viên không đồng nghĩa với phụ thuộc

Hai cách biểu đạt thành viên thường gặp là:

```yaml
# Trích từ một entity kind: system
spec:
  components:
    - "service:checkout-api"
    - "service:payments-api"
```

```yaml
# Trích từ một entity kind: service
spec:
  componentOf:
    - "system:ordering"
```

Ví dụ đầu nhìn từ system đến thành phần. Ví dụ sau nhìn từ thành phần đến system. Nếu tổ chức duy trì cả hai đầu trong các định nghĩa, phải có cách giữ chúng nhất quán. Không coi một service nằm trong system là bằng chứng nó gọi mọi service còn lại trong system.

Quan hệ phụ thuộc có hướng riêng:

```yaml
# Trích từ service checkout-api
spec:
  dependsOn:
    - "service:payments-api"
    - "datastore:orders-postgres"
```

Nó nói `checkout-api` phụ thuộc vào `payments-api` và `orders-postgres`. Không tự khai báo chiều ngược lại chỉ vì khi xem sơ đồ có cả khái niệm upstream và downstream. Chiều ngược mang một khẳng định kiến trúc khác, có thể tạo vòng phụ thuộc không có thật.

### API được triển khai bởi service

```yaml
# Trích từ entity kind: api
spec:
  type: openapi
  implementedBy:
    - "service:checkout-api"
```

Đây là quan hệ triển khai hợp đồng API, khác với việc service gọi một dependency. Không đổi `implementedBy` thành `dependsOn` rồi coi hai tên là tương đương. Với `api.schema.json` được chọn trong bài, dùng đúng các field API được khai báo ở schema đó; không mang nguyên `components` của system sang API vì thấy cả hai đều có ý tưởng “nhóm các phần”.

### Cẩn thận với dấu hai chấm trong YAML

Dạng tham chiếu ngắn trong các ví dụ là một string như `service:payments-api`. Dùng dấu nháy giúp ý nghĩa kiểu dữ liệu rõ hơn.

Đúng kiểu phần tử string:

```yaml
dependsOn:
  - "service:payments-api"
```

Một biến thể dễ viết nhầm:

```yaml
dependsOn:
  - service: payments-api
```

Dòng thứ hai là một object có key `service`, không phải string tham chiếu. YAML parser có thể đọc được cả hai, nhưng schema yêu cầu string sẽ phân biệt chúng. “YAML hợp lệ” vì thế chưa có nghĩa “định nghĩa entity hợp lệ”.

Nếu môi trường sử dụng tham chiếu đầy đủ có namespace, lấy định dạng từ mô hình và giá trị chuẩn của tổ chức. Đừng tự thêm `metadata.namespace` hoặc các key tùy ý chỉ vì từng thấy chúng trong một hệ thống catalog khác; cần kiểm tra schema thực tế của đường nhập đang dùng.

## 5. Một bộ định nghĩa v3 nhất quán

Bộ minh họa sau khai báo đầy đủ những đích tham chiếu chính trong mô hình đặt hàng. Quan hệ thành viên được liệt kê từ phía system để dễ đọc; không cần lặp lại `componentOf` trong mọi entity của ví dụ.

```yaml
apiVersion: v3
kind: system
metadata:
  name: ordering
  displayName: Hệ thống đặt hàng
  description: Nhóm thành phần tiếp nhận và xử lý yêu cầu đặt hàng.
  owner: checkout-team
  tags:
    - "domain:commerce"
  links:
    - name: Kiến trúc đặt hàng
      type: doc
      url: https://docs.example.com/ordering/architecture
spec:
  lifecycle: production
  tier: "1"
  components:
    - "service:checkout-api"
    - "service:payments-api"
    - "api:orders-v1"
    - "datastore:orders-postgres"
---
apiVersion: v3
kind: service
metadata:
  name: checkout-api
  displayName: Checkout API
  description: Tiếp nhận yêu cầu tạo đơn và phối hợp các bước xử lý.
  owner: checkout-team
  contacts:
    - name: Nhóm phụ trách checkout
      type: email
      contact: checkout-team@example.com
  links:
    - name: Runbook checkout
      type: runbook
      url: https://docs.example.com/ordering/checkout-runbook
spec:
  lifecycle: production
  tier: "1"
  type: http
  languages:
    - java
  dependsOn:
    - "service:payments-api"
    - "datastore:orders-postgres"
---
apiVersion: v3
kind: service
metadata:
  name: payments-api
  displayName: Payments API
  description: Xử lý nghiệp vụ thanh toán theo hợp đồng đã công bố.
  owner: payments-team
spec:
  lifecycle: production
  tier: "1"
  type: http
---
apiVersion: v3
kind: api
metadata:
  name: orders-v1
  displayName: Orders API v1
  description: Hợp đồng tiếp nhận yêu cầu tạo đơn cho bên gọi.
  owner: checkout-team
spec:
  type: openapi
  implementedBy:
    - "service:checkout-api"
  interface:
    definition:
      openapi: 3.0.3
      info:
        title: Orders API
        version: "1.0.0"
      paths:
        /orders:
          post:
            operationId: submitOrder
            responses:
              "202":
                description: Yêu cầu tạo đơn đã được tiếp nhận.
---
apiVersion: v3
kind: datastore
metadata:
  name: orders-postgres
  displayName: Orders PostgreSQL
  description: Lưu trạng thái đơn hàng của hệ thống đặt hàng.
  owner: database-team
spec:
  lifecycle: production
  tier: "1"
  type: postgres
```

Dấu `---` phân tách các YAML document độc lập; mỗi document là một entity. Datadog hỗ trợ cách đăng ký nhiều định nghĩa trong một file bằng các document phân tách như vậy qua đường tích hợp phù hợp. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

Các điểm cần đọc từ bộ định nghĩa:

- System có bốn thành phần, không phải bốn dependency của chính một process tên `ordering`.
- `checkout-api` có hai phụ thuộc khai báo. `payments-api` chưa có danh sách phụ thuộc trong ví dụ; điều này không chứng minh service đó không có phụ thuộc thực tế.
- API `orders-v1` do `checkout-api` triển khai. Tên API không thay tên service trong trace và log.
- Datastore có owner riêng. Việc nó thuộc system của checkout không có nghĩa team checkout tự động sở hữu toàn bộ hoạt động database.
- HTTP 202 trong hợp đồng minh họa là tiếp nhận yêu cầu, không phải bằng chứng toàn bộ xử lý đơn đã hoàn tất.

Schema datastore cũng có đặc tả riêng cho loại dữ liệu, thành viên và các quan hệ phụ thuộc được hỗ trợ. Không đổi database thành `kind: service` chỉ để tránh đọc schema của datastore. [Datastore schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/datastore.schema.json)

## 6. Chọn một nguồn mô tả OpenAPI

Với schema API đang dùng, `spec.interface` hỗ trợ một trong hai nguồn: `definition` là object mô tả inline, hoặc `fileRef` là URI tham chiếu. Điều kiện `oneOf` của schema yêu cầu chọn một nhánh; không điền cả hai chỉ vì muốn có “bản dự phòng”. [API schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/api.schema.json)

Nếu dùng file tham chiếu, thay phần `interface` trong API ví dụ bằng:

```yaml
interface:
  fileRef: https://api.example.com/contracts/orders-v1.openapi.yaml
```

URL trên là minh họa. Trong triển khai thật, cần biết nguồn nào được quản lý, phiên bản tài liệu nào đang được sử dụng và cơ chế nhập có đọc được nguồn đó không. Một URI đúng định dạng chưa chứng minh tệp tồn tại, có quyền đọc hoặc đúng phiên bản hợp đồng.

Nếu dùng inline, Catalog có thể lưu được object nhưng vẫn cần kiểm tra đặc tả OpenAPI bằng cơ chế phù hợp với OpenAPI. Kiểm tra schema entity trả lời “field có đúng cấu trúc Catalog không”; kiểm tra hợp đồng API trả lời “định nghĩa API có hợp lệ và phù hợp hành vi được công bố không”. Hai việc này bổ sung cho nhau.

Không dùng schema version của OpenAPI để thay `apiVersion` của Catalog. Trong một document API có thể đồng thời có `apiVersion: v3`, `spec.type: openapi` và `spec.interface.definition.openapi: 3.0.3`; mỗi giá trị thuộc một lớp định dạng khác nhau.

## 7. Phụ thuộc khai báo và phụ thuộc phát hiện là hai nguồn bằng chứng

Datadog có thể phát hiện entity và quan hệ từ APM, USM, RUM; schema v3 cho phép bổ sung quan hệ thủ công. Trong phần xem dependency, tùy chọn **Include Detected** giúp phân biệt tập khai báo với tập được phát hiện. [Manage and Map Dependencies](https://docs.datadoghq.com/internal_developer_portal/use_cases/dependency_management/)

Một cạnh `checkout-api → payments-api` trong YAML nói rằng người quản lý mô hình khai báo phụ thuộc này. Nó không chứng minh có request chạy qua cạnh đó trong năm phút vừa qua. Ngược lại, không thấy cạnh trong telemetry của một khoảng ngắn chưa chứng minh phụ thuộc đã bị loại bỏ; nhánh xử lý đó có thể chưa được sử dụng hoặc chưa được quan sát đầy đủ.

| Tình huống | Cách đọc hợp lý |
|---|---|
| Có khai báo và có quan sát | Hai nguồn cùng hỗ trợ quan hệ, nhưng vẫn cần hiểu phạm vi thời gian |
| Có khai báo, chưa thấy quan sát | Kiểm tra tính hiện hành của kiến trúc, đường xử lý ít chạy và độ bao phủ telemetry |
| Có quan sát, chưa có khai báo | Có thể mô hình thiếu quan hệ hoặc có tương tác ngoài dự kiến |
| Không có ở cả hai | Chưa đủ bằng chứng để kết luận tuyệt đối về mọi đường xử lý |

Khai báo thủ công phù hợp để biểu diễn kiến thức kiến trúc chưa hiện rõ trong dữ liệu quan sát. Tuy nhiên, không nên dùng nó để che sự khác biệt mãi mãi. Nếu service đã bỏ hoàn toàn một dependency, giữ cạnh cũ có thể làm người trực mở sai runbook hoặc đánh giá sai phạm vi ảnh hưởng.

Cũng cần phân biệt cạnh kỹ thuật với quan hệ tổ chức. Team hỗ trợ database không phải một service dependency. Một system thuộc domain bán hàng không có nghĩa nó gọi mọi system trong domain đó. Đặt mỗi ý nghĩa vào đúng loại entity, metadata hoặc quan hệ schema hỗ trợ.

## 8. Metadata chung, field riêng và extension

Owner, mô tả, contacts, links và tags nằm trong `metadata` theo schema v3 đang dùng. `spec` chứa đặc tả theo kind. Các association sản phẩm Datadog hoặc tích hợp bên ngoài có cấu trúc riêng; không mang các field đó lên root cho tiện.

Ví dụ, một runbook link trong metadata có `name`, `type`, `url`; contact có `type`, `contact` và có thể có tên mô tả. `additionalOwners` là danh sách object có `name`, có thể có `type`, chứ không phải danh sách chuỗi giống `dependsOn`. [Metadata schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/metadata.schema.json)

Nếu cần thêm nhóm vận hành cho service:

```yaml
metadata:
  name: checkout-api
  owner: checkout-team
  additionalOwners:
    - name: commerce-operations
      type: operator
```

Đây là trích đoạn thay thế hoặc bổ sung metadata của cùng một entity, không phải document entity đầy đủ để gửi độc lập.

### Không coi mọi field string là một enum đóng

Trong schema service được dùng ở bài, `tier`, `lifecycle` và `type` là string; các giá trị ở mục `examples` của JSON Schema là ví dụ. Điều này khác với một ràng buộc `enum` giới hạn tập giá trị. [Service schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/service.schema.json)

Tổ chức có thể đặt quy ước nội bộ chặt hơn, chẳng hạn chỉ cho các lifecycle đã thống nhất. Khi đó cần ghi rõ đây là chính sách tổ chức hoặc custom schema, thay vì nói mọi giá trị ngoài ví dụ đều bị schema công khai từ chối.

Với `tier`, dùng `"1"` nếu schema yêu cầu string; YAML không có nháy có thể biến `1` thành số. Kiểu dữ liệu vẫn quan trọng ngay cả khi giao diện trông như cùng một ký tự.

### Đặt metadata tùy biến vào đúng vùng được hỗ trợ

Schema nền có vùng `extensions` cho dữ liệu mở rộng. Không vì YAML cho phép thêm key mà tự đặt `businessOwner`, `dependencyOwner` hoặc `runbook` vào bất kỳ chỗ nào. Một extension tùy biến cũng không tự trở thành quan hệ native hoặc tính năng sản phẩm chỉ vì có tên giống một field quen thuộc. [Entity schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/entity.schema.json)

Ví dụ dữ liệu tổ chức tự quản lý có thể được thiết kế như:

```yaml
extensions:
  example.com/operations:
    recovery-class: critical
    review-group: commerce-architecture
```

Đây là phần mở rộng minh họa, không có lời hứa Datadog tự diễn giải `recovery-class` hoặc dùng nó để điều chỉnh cảnh báo. Muốn một key có tác dụng sản phẩm, phải có hợp đồng tích hợp cụ thể cho key đó.

### Xem metadata có hiệu lực, không chỉ nhìn bản nguồn

Mô hình v3 có khả năng kế thừa metadata. Khi dùng kế thừa, cần đọc cả nguồn kế thừa và kết quả thực tế của entity; không suy ra owner cuối cùng chỉ từ một đoạn YAML riêng lẻ. Các ví dụ trong bài ghi owner rõ ràng để việc đọc không phụ thuộc quy tắc kế thừa ngầm. [Entity Model](https://docs.datadoghq.com/internal_developer_portal/catalog/entity_model/)

Khai báo owner không thay cấu hình quyền truy cập hoặc quy trình người trực của tổ chức. Liên kết runbook không chứng minh người trực đọc được trang đó. Tương tự, tag metadata không thay cấu hình Agent hoặc SDK; vẫn cần kiểm tra tag thực tế trên metric, log và trace.

## 9. Kiểm tra qua nhiều lớp, không dừng ở YAML parser

Một quy trình kiểm tra phù hợp cần phân biệt cấu trúc văn bản với ý nghĩa của mô hình.

### Lớp 1 — Parse từng YAML document

Tách các document theo parser YAML và kiểm tra lỗi cú pháp. Chọn công cụ có thể phát hiện key trùng, vì hai lần `metadata` hoặc `spec` trong cùng document có thể làm phần trước bị che tùy parser. Không chỉ dùng tìm kiếm chuỗi `---` để giả lập mọi quy tắc của YAML.

### Lớp 2 — Chọn schema theo version và kind

Với mỗi document, đọc `apiVersion` và `kind` để chọn schema tương ứng:

| Document | Schema v3 được dùng trong bài |
|---|---|
| `kind: service` | `v3/service.schema.json` |
| `kind: system` | `v3/system.schema.json` |
| `kind: api` | `v3/api.schema.json` |
| `kind: datastore` | `v3/datastore.schema.json` |

Validator phải giải quyết được các `$ref`, như schema nền và metadata; chỉ có file schema đầu mà không đọc được các schema được tham chiếu chưa đủ để kiểm tra đầy đủ.

Đừng tự áp một schema service cho mọi document trong file nhiều kind. Cũng cần xem schema selector tổng quát thực sự có nhánh cho kind nào. Repository công khai có cả schema selector nhiều phiên bản và các schema riêng; việc một selector chưa chọn một kind không tự chứng minh sản phẩm không có kind đó. [Schema selector](https://raw.githubusercontent.com/DataDog/schema/refs/heads/main/service-catalog/service.schema.json), [API schema](https://raw.githubusercontent.com/DataDog/schema/main/service-catalog/v3/api.schema.json)

Trong một quy trình lặp lại, ghi lại revision schema đã dùng và cách cập nhật. Nhánh `main` có thể thay đổi; một kết quả hợp lệ ở một revision không bảo đảm mọi kênh nhập ở mọi site sẽ nhận cùng tập field. Tránh tình trạng editor, CI và môi trường nhận đang kiểm tra ba hợp đồng khác nhau.

### Lớp 3 — Kiểm tra tham chiếu của mô hình

JSON Schema có thể xác nhận `dependsOn` là danh sách string, nhưng string đúng kiểu chưa chứng minh entity đích tồn tại hoặc đúng tên. Cần kiểm tra:

- Mỗi tham chiếu có kind và tên đúng theo quy ước đang dùng.
- Đích đã được khai báo trong bộ định nghĩa hoặc tồn tại ở Catalog theo thiết kế.
- Không có tên gần giống nhau do viết hoa, gạch nối hoặc đổi tên chưa cập nhật.
- Quan hệ có đúng chiều và đúng loại.
- Các bản khai báo hai đầu, nếu được duy trì, có nhất quán không.

Một vòng phụ thuộc cần được xem lại về mặt kiến trúc; không tự gọi mọi vòng là lỗi JSON Schema. Một entity tham chiếu sang thành phần được quản lý ở repository khác cũng không nhất thiết sai, nhưng cần có cách phân giải và chủ sở hữu rõ ràng.

### Lớp 4 — Kiểm tra ý nghĩa vận hành

Owner đúng kiểu string chưa chứng minh team đã được nhận diện đúng như mong muốn. URL đúng định dạng chưa chứng minh runbook tồn tại. OpenAPI hợp lệ chưa chứng minh ứng dụng đang thực hiện đúng hợp đồng. Tên service khớp schema chưa chứng minh đã khớp tag telemetry.

Lấy một tình huống cụ thể: khi `checkout-api` lỗi, người trực có tìm được owner, runbook, API được triển khai và hai phụ thuộc dự kiến không? Nếu câu trả lời không rõ, file vẫn có thể hợp lệ về cấu trúc nhưng chưa đạt mục đích vận hành.

## 10. Chọn một nguồn quản lý và đọc lại sau khi nhập

Datadog hỗ trợ tạo định nghĩa qua UI, source code integration và các kênh tự động phù hợp. Với GitHub/GitLab integration, tài liệu nêu các tên file `service.datadog.yaml` và `entity.datadog.yaml`. Định nghĩa v2.x và v3 cũng dùng các nhóm API tương ứng khác nhau. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

Một cách tổ chức dễ duy trì là chọn repository làm nơi quản lý chính cho các entity trong ví dụ, lưu bộ document trong `entity.datadog.yaml` và cập nhật qua cùng đường nhập đã thống nhất. Đây là lựa chọn quy trình; cần điều chỉnh nếu tổ chức dùng một công cụ quản lý hạ tầng hoặc nguồn catalog khác làm nơi quản lý chính.

Tài liệu Datadog lưu ý cập nhật cùng service qua source code integration và Definition API có thể dẫn đến ghi đè ngoài dự kiến. Vì vậy, cần biết nguồn nào có quyền duy trì mỗi entity và cách xử lý thay đổi thủ công trên UI. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

### Với API, phân biệt nội dung file và payload của endpoint

Catalog API có thao tác tạo hoặc cập nhật tại `POST /api/v2/catalog/entity` và trả trạng thái 202 Accepted theo tài liệu. [Create or update entities](https://docs.datadoghq.com/api/latest/software-catalog/create-or-update-entities/)

File chứa nhiều YAML document không tự trở thành một JSON array được chấp nhận bởi mọi endpoint. Khi viết automation, parse từng document và dùng đúng định dạng body của kênh đã chọn. Không chuyển nguyên một chuỗi nhiều document thành field tùy ý chỉ vì file đã qua kiểm tra cú pháp.

Sau khi được tiếp nhận, xác minh kết quả thay vì chỉ kiểm tra không có lỗi HTTP:

1. Tìm đúng entity theo kind và name, tránh nhầm entity gần tên hoặc chỉ được phát hiện từ telemetry.
2. Đọc owner, mô tả và metadata đã có hiệu lực; xem phần định nghĩa nguồn nếu cần phân biệt kế thừa và khai báo trực tiếp.
3. Kiểm tra system `ordering` có đúng bốn thành phần dự kiến.
4. Kiểm tra API `orders-v1` liên kết đúng với service triển khai và hiển thị nguồn hợp đồng cần dùng.
5. Kiểm tra chiều phụ thuộc của `checkout-api`, rồi đối chiếu riêng tập phát hiện từ telemetry.
6. Xác minh tên service nối được tới metric, log hoặc trace thực tế trong phạm vi thời gian phù hợp.

API liệt kê entity hỗ trợ lọc theo kind, name, reference và đưa quan hệ vào kết quả. Ví dụ dạng yêu cầu đọc khái niệm là:

```http
GET /api/v2/catalog/entity?filter[kind]=service&filter[name]=checkout-api&include=relation
```

Khi xây dựng client thật, dùng cách mã hóa query parameter, xác thực và Datadog site đúng theo API. Không coi dòng minh họa này là một lệnh hoàn chỉnh. [Get a list of entities](https://docs.datadoghq.com/api/latest/software-catalog/get-a-list-of-entities/)

Với đường GitHub integration, lỗi kiểm tra định nghĩa có thể được tìm trong Event Management bằng cách kết hợp `source:software_catalog` với `status:error`, chọn khoảng thời gian liên quan. [Create Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/create_entities/)

## 11. Những lỗi dễ nhầm khi các định dạng trông gần giống nhau

| Cách viết hoặc hiện tượng | Vấn đề cần hiểu | Cách sửa theo mô hình của bài |
|---|---|---|
| `apiVersion: v3.0` | Giá trị phiên bản khác literal `v3` trong schema đã chọn | Dùng đúng `apiVersion: v3` |
| `kind: API` | Chữ hoa trong prose không phải literal kind của `api.schema.json` | Dùng `kind: api` |
| Service có `spec.components` | Mang field của system sang một kind khác | Dùng system để khai báo thành viên; service dùng field riêng của service |
| `spec.depends_on` | Tên gần giống nhưng khác `dependsOn` | Dùng đúng tên field, gồm chữ hoa/chữ thường |
| `spec.tier: 1` | Giá trị YAML là số, trong khi schema yêu cầu string | Dùng `spec.tier: "1"` |
| `dependsOn` chứa object | Nhầm kiểu YAML mapping với string tham chiếu | Dùng phần tử như `"service:payments-api"` |
| API có cả `fileRef` và `definition` | Không đáp ứng lựa chọn một nhánh của interface schema | Chọn một nguồn hợp đồng |
| Tham chiếu đúng kiểu nhưng sai tên | JSON Schema chưa xác nhận được đích thực tế | Kiểm tra phân giải tham chiếu và định danh chuẩn |
| Đã khai báo service nhưng không có trace | Metadata không thay việc thu thập và nối định danh | Kiểm tra instrumentation, tên service và phạm vi thời gian |
| Sửa UI rồi lần đồng bộ sau thay lại | Có nguồn quản lý khác tiếp tục ghi dữ liệu | Sửa tại nguồn có thẩm quyền và kiểm tra lại luồng nhập |

Không sửa lỗi schema bằng cách bỏ validator hoặc chuyển mọi thứ vào `extensions`. Việc đó có thể làm file được lưu nhưng mất ý nghĩa quan hệ mà người vận hành cần. Hãy xác định lỗi đang thuộc lớp cú pháp, schema, tham chiếu, dữ liệu nguồn hay kỳ vọng hiển thị.

Nếu nhập định dạng từ Backstage, dùng đúng luồng import và mapping mà Datadog hỗ trợ. `apiVersion: backstage.io/v1alpha1`, `kind: Component` và các field của Backstage không phải định nghĩa native v3 chỉ vì chúng cũng là YAML. [Import Entities](https://docs.datadoghq.com/internal_developer_portal/catalog/set_up/import_entities/)

## 12. Duy trì mô hình khi kiến trúc thay đổi

Một thay đổi nhỏ ở code chưa chắc cần entity mới. Thêm version triển khai của cùng service thường khác với tách một service có trách nhiệm và owner độc lập. Ngược lại, nếu hợp đồng API đổi lớn hoặc service được tách thành hai thành phần, cần xem lại các entity và cạnh liên quan.

Ví dụ, nếu `checkout-api` không còn gọi trực tiếp `payments-api` mà gửi công việc qua queue, không chỉ thêm một entity queue rồi giữ nguyên mọi cạnh. Cần xác định publisher, consumer, đích phụ thuộc và ranh giới system thực tế, rồi dùng schema queue được hỗ trợ để mô tả chúng. Đối chiếu với telemetry sau thay đổi để nhận ra cạnh cũ còn sót hoặc đường xử lý chưa được quan sát.

Khi đổi tên một service, cập nhật đồng bộ những nơi tham chiếu: system components, API implementedBy, dependency từ các service khác, owner và những liên kết cần điều chỉnh. Kiểm tra tên phát trên telemetry trước khi kết luận Catalog đã nối đúng. Tạo một entity mới không tự chuyển lịch sử quan sát hoặc mọi dashboard sang định danh mới.

Một thay đổi định nghĩa có thể bàn giao được nên cho người đọc thấy:

- Entity nào được thêm, đổi hoặc ngừng sử dụng và lý do về kiến trúc.
- Schema/revision và kênh nhập dùng cho thay đổi.
- Những quan hệ đổi chiều hoặc đổi đích, cùng chủ sở hữu xác nhận ý nghĩa.
- Kết quả đọc lại entity và bằng chứng nối với telemetry cần thiết.
- Runbook hoặc tài liệu API nào cần đi cùng mô hình mới.

Người vận hành từ service đang lỗi cần đi được tới đúng system, API, phụ thuộc và team phụ trách. Đó là tiêu chí thực tế để đánh giá một bộ định nghĩa Catalog: các field đúng schema phải tạo thành một mô hình đủ rõ để tìm người, hiểu ảnh hưởng và điều tra bằng dữ liệu quan sát.