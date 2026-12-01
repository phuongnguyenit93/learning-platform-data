# Thiết kế hợp đồng yêu cầu đầu vào, kết quả đầu ra và trạng thái lỗi

Trong một **Internal Developer Platform (IDP)**, developer có thể yêu cầu tạo dịch vụ, cấp database, tạo hàng đợi, triển khai phiên bản mới hoặc hủy một môi trường tạm thời. Các hành động ấy được thực hiện bởi nhiều hệ thống khác nhau: service catalog, policy engine, workflow controller, CI/CD, Kubernetes và cloud provider. Thời gian hoàn thành có thể từ vài giây đến nhiều phút; một phần yêu cầu có thể thành công trong khi phần khác gặp lỗi.

Vì vậy, một self-service API tốt phải mô tả được ba điều **một cách rõ ràng và có thể kiểm chứng**:

1. **Hợp đồng đầu vào:** người dùng được yêu cầu điều gì, trường nào bắt buộc, các ràng buộc nào phải thỏa?
2. **Hợp đồng đầu ra:** hệ thống đã nhận yêu cầu chưa, tạo đối tượng logic nào, làm sao theo dõi tiến độ, khi nào kết quả thực sự sử dụng được?
3. **Hợp đồng lỗi:** vì sao yêu cầu bị từ chối hoặc chưa hoàn thành, lỗi có thể thử lại không, người dùng cần làm gì tiếp theo?

Bài học thuộc chương **Mô hình tài nguyên**, trong phạm vi **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: thiết kế một nền tảng phát triển nội bộ như sản phẩm để developer tự tạo dịch vụ, cấp tài nguyên và triển khai theo golden path. Hợp đồng nhất quán là điểm nối giữa **service catalog, template, self-service API, chính sách bảo vệ, vận hành** và **đo trải nghiệm nhà phát triển**.

Các API, tên trường và đoạn mã dưới đây là **ví dụ thiết kế cho một IDP giả định**, không phải API chính thức của Kubernetes, Backstage, Terraform hoặc một cloud provider.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định dữ liệu cần có khi developer yêu cầu một tài nguyên hoặc triển khai một component.
2. Phân biệt **đầu vào khai báo ý định** với thông số triển khai của nhà cung cấp.
3. Phân biệt **phản hồi HTTP đồng bộ** với **kết quả của operation bất đồng bộ**.
4. Thiết kế response trả về ID ổn định, thông tin trạng thái, liên kết theo dõi và dữ liệu có thể sử dụng an toàn.
5. Định nghĩa các **phase**, **condition**, **reason code** và **mô hình lỗi có cấu trúc**.
6. Thiết kế retry/idempotency, cập nhật đồng thời, validation, authorization và kiểm soát dữ liệu nhạy cảm.
7. Liên kết lỗi của provider với lỗi có ý nghĩa ở API sản phẩm nền tảng mà không làm mất khả năng chẩn đoán.
8. Đưa ra bộ tình huống kiểm thử hợp đồng và các chỉ số đo mức thuận tiện khi self-service.

## 2. Tình huống xuyên suốt: cấp database cho booking

Nhóm phát triển một sản phẩm cho thuê có **System** <code>rental-core</code>, **Service** <code>booking</code> và **Component** <code>booking-api</code>. Developer muốn cấp PostgreSQL trên môi trường staging để kiểm thử API.

Yêu cầu từ góc nhìn developer:

> “Tôi cần một PostgreSQL tương thích phiên bản 16, dung lượng tối thiểu 20 GiB, cấp cho service booking trên staging; booking-api được phép sử dụng. Cho tôi biết lúc nào database và binding đã sẵn sàng.”

Hệ thống phía sau có thể phải kiểm tra owner, quyền truy cập, quota, classification, region, service class, backup, network, secret manager, cloud API và kết quả kết nối. Developer không cần tự truyền toàn bộ tham số hạ tầng, nhưng cần **biết yêu cầu của mình có được đáp ứng đúng hay không**.

Giả sử API chỉ trả:

~~~json
{"success": true}
~~~

Phản hồi này không rõ đang nói **hợp lệ**, **đã xếp hàng**, **đã tạo instance** hay **đã sử dụng được**. Nếu một bước cấp quyền thất bại, developer không biết có nên gửi lại yêu cầu và có nguy cơ tạo thêm database trùng hay không.

Một hợp đồng mạnh hơn sử dụng một số khái niệm tách biệt:

| Khái niệm | Ý nghĩa trong tình huống | Ai quản lý |
| --- | --- | --- |
| **Resource claim** | Khai báo nhu cầu “booking staging cần database” | Developer tạo, registry quản lý |
| **Operation** | Một lần yêu cầu thực hiện thay đổi, có ID và tiến độ riêng | Self-service API/workflow |
| **Resource instance** | Database thực tế đã được provider tạo | Controller/provider |
| **Binding** | Quyền kết nối được thiết lập giữa workload và database instance | Platform controller |
| **Observed status** | Những điều kiện đã được xác nhận từ hệ thống thực tế | Controller/nguồn quan sát |
| **Error record** | Lý do không thể tiếp tục hoặc chưa đáp ứng hợp đồng | Thành phần phát hiện lỗi, API chuẩn hóa |

Một claim có thể tồn tại lâu hơn một operation. Một claim có thể trải qua nhiều operation như cấp phát, tăng dung lượng, thay version hoặc thu hồi. Đồng thời một operation có thể tạo các instance phụ trợ, nhưng phải ghi rõ đối tượng nào đang được theo dõi.

## 3. Đặt ranh giới hợp đồng trước khi thiết kế JSON

Một mô hình API có thể chia thành bốn tầng:

~~~mermaid
flowchart TD
    CLIENT["Developer / Portal / CI / Template"] --> API["Self-service API"]
    API --> VALID["Schema + Authorization + Policy"]
    VALID --> DESIRED["Resource Claim / Desired State"]
    DESIRED --> OP["Operation + Workflow"]
    OP --> ADAPTER["Provider Adapter / IaC / CI-CD"]
    ADAPTER --> ACTUAL["Resource Instance / Deployment"]
    ACTUAL --> OBS["Observed Status + Conditions"]
    OBS --> API
    API --> CLIENT
~~~

**Hợp đồng public** là những gì client được phép dựa vào trong thời gian dài. **Hợp đồng nội bộ** là những chi tiết giữa API, controller, provider adapter và hệ thống vận hành. Khi cloud account hoặc Kubernetes cluster thay đổi, một hợp đồng public tốt không buộc mọi developer sửa lại template nếu năng lực sử dụng vẫn tương đương.

### 3.1. Tách điều người dùng quyết định và điều platform quyết định

| Dữ liệu | Thường thuộc hợp đồng đầu vào | Thường thuộc implementation/status |
| --- | --- | --- |
| Service và environment mục tiêu | Có: <code>serviceRef</code>, <code>environmentRef</code> | Mapping sang account, namespace, cluster |
| Loại năng lực | Có: PostgreSQL, queue, HTTP workload | Tên sản phẩm provider cụ thể |
| Phiên bản ứng dụng cần | Có, nếu ảnh hưởng tương thích | Image/runtime nội bộ của provider |
| Tier/class và mức tối thiểu | Có: <code>class</code>, <code>minStorageGiB</code> | SKU, instance size, storage class được chọn |
| Dữ liệu và consumers | Có: classification và consumer refs | IAM role, security group, secret path cụ thể |
| Giới hạn chi phí / TTL | Có khi sản phẩm hỗ trợ | Quyết định placement và mức quota |
| Provider external ID | Không bắt buộc với developer | Có trong observed status với phân quyền phù hợp |
| Tiến độ và kết quả cấp phát | Không do developer tự khai báo | Controller cập nhật từ nguồn có thẩm quyền |

Một số ràng buộc như region hoặc loại engine có thể **cần** nằm trong intent vì ảnh hưởng tới tuân thủ hoặc tương thích. Không có quy tắc “cứ trường kỹ thuật là phải giấu”; điểm quyết định là **ai có trách nhiệm lựa chọn và hậu quả đối với ứng dụng**.

### 3.2. Tách ba câu hỏi mà API phải trả lời

- **Có chấp nhận yêu cầu hay không?** Kết quả validation, authentication, authorization và policy ở thời điểm nhận.
- **Hệ thống đang làm tới đâu?** Operation phase, công việc chờ, retry và reason/condition.
- **Năng lực đã sẵn sàng chưa?** Trạng thái instance và binding, cấu hình runtime đáp ứng contract, kiểm tra thành công.

Cả ba đều cần được thể hiện; không dùng cùng một trường <code>success</code> để thay thế.

## 4. Hợp đồng đầu vào: tối thiểu nhưng đủ ngữ nghĩa

Ví dụ một request cấp PostgreSQL, sử dụng **schema giả định của IDP**:

~~~http
POST /api/v1/resource-claims HTTP/1.1
Content-Type: application/json
Idempotency-Key: booking-db-staging-create-001
Authorization: Bearer <access-token>

{
  "apiVersion": "platform.example/v1",
  "kind": "DatabaseClaim",
  "metadata": {
    "tenant": "org-rental",
    "name": "booking-data-staging"
  },
  "spec": {
    "serviceRef": "service:org-rental/booking",
    "environmentRef": "environment:org-rental/staging",
    "engine": {
      "family": "postgresql",
      "majorVersion": "16"
    },
    "class": "standard",
    "capacity": {
      "minStorageGiB": 20
    },
    "data": {
      "classification": "internal"
    },
    "consumers": [
      "component:org-rental/booking-api"
    ],
    "deletionPolicy": "retain-until-approved"
  }
}
~~~

Đây là payload minh họa. Giá trị token ở phần header chỉ là ký hiệu placeholder; không đặt credential thật trong tài liệu hoặc log request.

### 4.1. Phân loại trường đầu vào

| Nhóm | Trường minh họa | Cần kiểm tra |
| --- | --- | --- |
| **Định danh và phiên bản schema** | <code>apiVersion</code>, <code>kind</code> | Giá trị hỗ trợ, cách diễn giải |
| **Phạm vi yêu cầu** | <code>tenant</code>, <code>serviceRef</code>, <code>environmentRef</code> | Có tồn tại, caller có quyền, phạm vi nhất quán |
| **Tên logic** | <code>metadata.name</code> | Cú pháp, độ dài, tính duy nhất theo scope |
| **Năng lực/compatibility** | Engine family và major version | Provider/capability thực sự hỗ trợ |
| **Chất lượng sản phẩm** | <code>class</code> | Class được phép trong environment |
| **Dung lượng** | <code>minStorageGiB</code> | Giá trị dương, giới hạn quota/class |
| **Quản trị dữ liệu** | <code>classification</code>, <code>deletionPolicy</code> | Policy, retention, phê duyệt |
| **Quan hệ** | <code>consumers[]</code> | Component hợp lệ, cùng tenant, binding được phép |
| **An toàn khi retry** | <code>Idempotency-Key</code> | Scope, độ dài, xung đột key/payload |

**Trường bắt buộc** không nhất thiết đồng nghĩa với “người dùng phải nhập tay”. Portal hoặc template có thể điền <code>tenant</code> từ ngữ cảnh xác thực, đề xuất owner/serviceRef, và cung cấp lựa chọn class hợp lệ. Server vẫn phải kiểm tra mọi giá trị; dữ liệu do UI gửi không đáng tin hơn dữ liệu do script gửi.

### 4.2. Bốn lớp validation

1. **Cú pháp và schema:** JSON hợp lệ, kiểu dữ liệu, enum, độ dài, giá trị tối thiểu, giới hạn danh sách.
2. **Ngữ nghĩa và tham chiếu:** service/environment/component tồn tại; engine/version hợp lệ; consumer cùng phạm vi được phép.
3. **Quyền và chính sách:** người gọi được tạo claim cho service đó không; classification, residency, retention và quota có cho phép không.
4. **Khả năng thực hiện:** có ít nhất một backend được phê duyệt đáp ứng class, version, placement và capacity không; nếu tính sẵn có thay đổi nhanh, kiểm tra lại khi chạy.

Cần phân biệt lỗi **request không hợp lệ ngay từ đầu** với lỗi **điều kiện bên ngoài thay đổi sau khi đã nhận**. Ví dụ cùng yêu cầu PostgreSQL 16 có thể hợp lệ về schema nhưng không có backend hỗ trợ trong region được duyệt; đó là một dạng lỗi capability, không phải lỗi JSON.

### 4.3. Default và trường bị bỏ qua

Default là một phần của hợp đồng, không nên là quyết định ngầm không thể truy vết. Ví dụ, nếu người dùng bỏ <code>deletionPolicy</code> và server chọn <code>retain-until-approved</code>, response nên hiển thị **effective spec** có giá trị đã chọn.

Nên công bố rõ:

- Trường nào có default và default có phụ thuộc environment hay class không.
- Trường không biết sẽ bị từ chối hay cho phép để tương thích tương lai.
- Giá trị <code>null</code>, trường vắng mặt và chuỗi rỗng có mang nghĩa khác nhau không.
- Server có chuẩn hóa alias, tên hoặc thứ tự danh sách không.
- Nếu default thay đổi theo version, resource đã tạo có bị cập nhật lại hay không.

Với trường ảnh hưởng dữ liệu hoặc chi phí, mặc định an toàn và khả năng quan sát thường quan trọng hơn việc giảm một lần nhấp.

## 5. Thiết kế schema để máy kiểm tra được

Schema đầu vào có thể được mô tả bằng OpenAPI/JSON Schema, sau đó dùng chung trong portal, SDK, CI và kiểm tra ở server. Ví dụ rút gọn dưới đây dùng **JSON Schema Draft 2020-12** để diễn đạt phần cấu trúc:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DatabaseClaimCreate",
  "type": "object",
  "additionalProperties": false,
  "required": ["apiVersion", "kind", "metadata", "spec"],
  "properties": {
    "apiVersion": { "const": "platform.example/v1" },
    "kind": { "const": "DatabaseClaim" },
    "metadata": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name"],
      "properties": {
        "name": {
          "type": "string",
          "pattern": "^[a-z][a-z0-9-]{2,62}$"
        },
        "tenant": { "type": "string", "minLength": 1 }
      }
    },
    "spec": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "serviceRef",
        "environmentRef",
        "engine",
        "class",
        "capacity",
        "consumers"
      ],
      "properties": {
        "serviceRef": { "type": "string", "minLength": 1 },
        "environmentRef": { "type": "string", "minLength": 1 },
        "engine": {
          "type": "object",
          "required": ["family", "majorVersion"],
          "additionalProperties": false,
          "properties": {
            "family": { "const": "postgresql" },
            "majorVersion": { "type": "string", "pattern": "^[0-9]+$" }
          }
        },
        "class": {
          "type": "string",
          "enum": ["sandbox", "standard", "business-critical"]
        },
        "capacity": {
          "type": "object",
          "required": ["minStorageGiB"],
          "additionalProperties": false,
          "properties": {
            "minStorageGiB": { "type": "integer", "minimum": 1 }
          }
        },
        "consumers": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": { "type": "string", "minLength": 1 }
        },
        "data": {
          "type": "object",
          "properties": {
            "classification": {
              "type": "string",
              "enum": ["synthetic", "internal", "confidential"]
            }
          },
          "additionalProperties": false
        },
        "deletionPolicy": {
          "type": "string",
          "enum": ["delete-when-unused", "retain-until-approved"]
        }
      }
    }
  }
}
~~~

**Giới hạn quan trọng:** JSON Schema trên chỉ kiểm tra **hình dạng dữ liệu**. Nó không xác minh serviceRef có tồn tại, caller được quyền tạo resource, hay cloud có quota. Những điều kiện ấy nằm trong registry, policy engine, capability discovery và workflow. Ngoài ra, việc cho phép tenant trong payload không có nghĩa server được tin tenant do người gọi tự khai; phải đối chiếu với danh tính đã xác thực.

### 5.1. Không để schema làm lộ chi tiết provider

Nếu developer không có quyền chọn subnet, VPC hay security group, các trường đó không nên xuất hiện trong schema public. Có thể cung cấp **read-only status/diagnostics** cho operator được phân quyền, hoặc một đường yêu cầu ngoại lệ riêng.

Schema tốt mô tả “có thể yêu cầu những năng lực nào”, trong khi provider adapter quyết định “cách triển khai năng lực đó tại vị trí đã chọn”.

## 6. Hợp đồng phản hồi: tách chấp nhận yêu cầu khỏi kết quả cuối

Có hai loại hành động phổ biến:

**Đồng bộ:** đăng ký một đối tượng catalog đơn giản hoặc cập nhật metadata có thể hoàn tất trong transaction ngắn. Server có thể trả <code>201 Created</code> hoặc <code>200 OK</code> kèm đối tượng sau cập nhật.

**Bất đồng bộ:** cấp database, tạo cluster namespace, phát hành container, cập nhật DNS hoặc xóa dữ liệu cần thời gian. Server thường trả <code>202 Accepted</code> khi đã ghi nhận operation, rồi cho client theo dõi.

Không có quy tắc một mã HTTP cho mọi endpoint; điều quan trọng là **semantics nhất quán và được công bố**.

### 6.1. Ví dụ 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-01JBOOKINGDB001
Retry-After: 5
X-Request-Id: req-7f2a

{
  "operationId": "op-01JBOOKINGDB001",
  "requestId": "req-7f2a",
  "resource": {
    "kind": "DatabaseClaim",
    "id": "claim-7f2a",
    "name": "booking-data-staging"
  },
  "phase": "Accepted",
  "createdAt": "2026-12-01T08:00:00Z",
  "links": {
    "operation": "/api/v1/operations/op-01JBOOKINGDB001",
    "resource": "/api/v1/resource-claims/claim-7f2a"
  }
}
~~~

Phản hồi này chỉ khẳng định yêu cầu đã được chấp nhận và có đường theo dõi. <code>Location</code> hướng đến tài nguyên operation để polling; <code>Retry-After</code> là gợi ý về nhịp truy vấn, không phải dự đoán chắc chắn thời gian hoàn tất.

Trong ví dụ, <code>claim-7f2a</code> được tạo như **đối tượng logic** ở bước nhận yêu cầu. Database vật lý chưa bắt buộc tồn tại lúc trả 202. Nếu thiết kế khác chỉ cấp claim ID sau planning, response phải nêu rõ cách truy xuất ID đó khi hoàn thành.

### 6.2. Hợp đồng đọc operation

~~~http
GET /api/v1/operations/op-01JBOOKINGDB001 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "operationId": "op-01JBOOKINGDB001",
  "type": "ProvisionDatabase",
  "targetRef": {
    "kind": "DatabaseClaim",
    "id": "claim-7f2a"
  },
  "phase": "Configuring",
  "createdAt": "2026-12-01T08:00:00Z",
  "updatedAt": "2026-12-01T08:03:00Z",
  "progress": {
    "step": "ConfigureConsumerBinding",
    "completedSteps": 3,
    "totalSteps": 4
  },
  "conditions": [
    {
      "type": "Provisioned",
      "status": "True",
      "reason": "ProviderConfirmed"
    },
    {
      "type": "ConsumerAccessReady",
      "status": "False",
      "reason": "BindingPending"
    }
  ],
  "result": null,
  "error": null
}
~~~

Tại thời điểm này, provider đã tạo database, nhưng quyền sử dụng của component chưa sẵn sàng. **Không trả phase Ready** chỉ vì resource instance xuất hiện.

Nếu endpoint công bố progress, số lượng bước phải có ý nghĩa rõ: <code>3/4</code> là số bước workflow hoàn tất, không bảo đảm 75% thời gian thực. Không có dữ liệu progress chính xác thì ưu tiên hiển thị tên bước và thời điểm quan sát.

### 6.3. Operation hoàn tất

~~~json
{
  "operationId": "op-01JBOOKINGDB001",
  "phase": "Succeeded",
  "targetRef": {
    "kind": "DatabaseClaim",
    "id": "claim-7f2a"
  },
  "finishedAt": "2026-12-01T08:06:00Z",
  "result": {
    "claimRef": "claim:org-rental/claim-7f2a",
    "resourceInstanceRef": "resource-instance:org-rental/ri-a125",
    "bindingRef": "binding:org-rental/bnd-91f0",
    "readiness": "Ready"
  },
  "error": null
}
~~~

Ở đây <code>Succeeded</code> là **trạng thái kết thúc của operation**; <code>Ready</code> là **trạng thái sử dụng của claim/resource** tại thời điểm xác nhận. Sau một thời gian, database có thể suy giảm hoặc đổi trạng thái mà không làm operation cấp phát lịch sử chuyển ngược sang <code>Failed</code>.

### 6.4. Phân biệt bốn loại định danh

| ID | Đại diện | Khi nào thay đổi? |
| --- | --- | --- |
| <code>requestId</code> | Một lần tiếp nhận HTTP/yêu cầu để truy vết | Mỗi request có thể khác, kể cả retry |
| <code>operationId</code> | Một lần thay đổi đã ghi nhận vào workflow | Ổn định cho cùng thao tác, có thể trả lại qua idempotency |
| <code>claimId</code> | Nhu cầu logic đã đăng ký | Giữ khi đổi tên hoặc đổi backend nếu claim còn nguyên |
| <code>resourceInstanceId</code> | Một lần cấp phát tài nguyên thực tế | Mới khi instance cũ bị hủy và tạo lại |

Không dùng provider resource ID làm ID duy nhất của claim logic. Khi đổi backend, service vẫn cần tra cứu được cùng nhu cầu trong catalog, trong khi lịch sử instance được bảo toàn.

## 7. Mô hình trạng thái: operation, claim và health không phải một

Hợp đồng nên tách **trạng thái xử lý yêu cầu** khỏi **trạng thái tài nguyên sau xử lý**.

### 7.1. Operation phase

Một state machine tham khảo cho operation:

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Planning
    Planning --> Provisioning
    Provisioning --> Configuring
    Configuring --> Succeeded
    Planning --> Failed: Không đáp ứng constraints
    Provisioning --> Failed: Lỗi không thể khắc phục
    Configuring --> Failed: Binding / kiểm tra không đạt
    Accepted --> Cancelling: Có thể hủy
    Planning --> Cancelling: Có thể hủy
    Provisioning --> Cancelling: Nếu backend hỗ trợ
    Cancelling --> Cancelled: Đã xác nhận hủy
    Cancelling --> Failed: Hủy thất bại
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

State machine này minh họa **tập pha cơ bản**, không yêu cầu mọi operation đi qua đúng từng bước. Một số hệ thống có pha <code>WaitingForApproval</code>, <code>Retrying</code> hoặc <code>Compensating</code>. Nếu dùng chúng, phải định nghĩa chúng là phase độc lập hay condition bổ trợ, không để client phải đoán.

**Operation terminal** (như <code>Succeeded</code>, <code>Failed</code>, <code>Cancelled</code>) là kết quả cuối của một lần xử lý. Nếu muốn thử lại một lỗi terminal bằng workflow mới, nên tạo **operation mới có ID mới** hoặc công bố rõ quy tắc retry; không âm thầm tái sử dụng operation terminal cho một hành động khác.

### 7.2. Resource claim phase

Resource claim có thể có trạng thái riêng:

| Phase | Ý nghĩa |
| --- | --- |
| **Pending** | Đã khai báo, chưa đủ quan sát để kết luận |
| **Provisioning** | Đang cấp phát hoặc cấu hình |
| **Ready** | Đã xác nhận những điều kiện sử dụng mà contract yêu cầu |
| **Degraded** | Có tồn tại nhưng một phần điều kiện vận hành không còn đạt |
| **Blocked** | Không thể tiếp tục do policy, quota hoặc dependency cần xử lý |
| **Deleting** | Đang thu hồi theo lifecycle |
| **Deleted** | Hoàn tất thu hồi theo định nghĩa sản phẩm |

Một claim có thể <code>Ready</code> ngay sau operation đầu tiên, sau đó chuyển <code>Degraded</code> khi backup bị hỏng hoặc network binding không còn đúng. Đây **không làm thay đổi** kết quả lịch sử của operation đã thành công.

### 7.3. Runtime health lại là lớp khác

- **Lifecycle logic:** Service <code>booking</code> đang <code>active</code>.
- **Operation:** Lần cấp database vừa <code>Succeeded</code>.
- **Claim status:** Database claim hiện <code>Ready</code>.
- **Runtime health:** API booking trên production đang trả lỗi <code>5xx</code>.

Bốn thông tin trả lời bốn câu hỏi khác nhau. Trộn tất cả thành một <code>status</code> sẽ khiến service catalog không thể phục vụ chính xác deployment, incident và vòng đời.

### 7.4. Condition và reason

Một phase tổng quát khó giải thích khi gặp lỗi. Nên trả thêm conditions:

~~~yaml
status:
  observedGeneration: 4
  phase: Degraded
  lastObservedAt: "2026-12-01T08:15:00Z"
  conditions:
    - type: Provisioned
      status: "True"
      reason: ProviderResourceExists
    - type: BackupPolicySatisfied
      status: "False"
      reason: BackupConfigurationDrift
    - type: ConsumerAccessReady
      status: "True"
      reason: AccessBindingVerified
~~~

Các giá trị <code>True</code>, <code>False</code> và <code>Unknown</code> giúp phân biệt **đã xác nhận**, **chưa đạt** và **chưa có bằng chứng**. Tùy schema, conditions có thể có <code>message</code>, <code>lastTransitionTime</code>, nguồn quan sát và liên kết sự cố.

Chỉ chủ thể có thẩm quyền mới được sửa <code>status</code>. Client khai báo <code>spec</code>; controller/provider cập nhật observed fields. <code>observedGeneration</code> giúp xác định status đã phản ánh phiên bản spec mới hay vẫn thuộc yêu cầu cũ.

## 8. Hợp đồng lỗi: từ HTTP status đến hành động khắc phục

Một câu trả lời như “500 Internal Server Error” không đủ để developer biết cần sửa manifest, chờ quota hay liên hệ đội platform. Một hợp đồng lỗi có cấu trúc giúp **API**, **CLI**, **portal**, **SDK** và **support** phân loại cùng một cách.

### 8.1. Mẫu error envelope

~~~json
{
  "error": {
    "code": "CAPABILITY_UNAVAILABLE",
    "message": "Không có backend được phê duyệt đáp ứng PostgreSQL 16 trong phạm vi staging này.",
    "category": "capability",
    "retryable": false,
    "fieldErrors": [
      {
        "path": "spec.engine.majorVersion",
        "code": "UNSUPPORTED_VALUE",
        "message": "Phiên bản yêu cầu hiện không có backend phù hợp."
      }
    ],
    "nextActions": [
      {
        "action": "VIEW_SUPPORTED_CAPABILITIES",
        "label": "Xem engine và phiên bản được hỗ trợ"
      },
      {
        "action": "REQUEST_EXCEPTION",
        "label": "Yêu cầu đánh giá trường hợp đặc biệt"
      }
    ],
    "requestId": "req-7f2a",
    "operationId": null
  }
}
~~~

Các trường có nhiệm vụ riêng:

- <code>code</code>: tên máy đọc được, ổn định giữa các lần thay đổi câu chữ.
- <code>message</code>: giải thích ngắn gọn cho người dùng.
- <code>category</code>: nhóm lỗi giúp tổng hợp và hướng dẫn.
- <code>retryable</code>: tại thời điểm trả, server có đề nghị thử lại không; có thể đi kèm <code>retryAfterSeconds</code>.
- <code>fieldErrors</code>: trỏ đúng trường đầu vào cần sửa, không bắt developer dò một chuỗi lỗi dài.
- <code>nextActions</code>: gợi ý cụ thể như xem capability, giảm storage, yêu cầu quota hoặc mở trang runbook.
- <code>requestId</code>: mã hỗ trợ tra log và audit; không nên chứa thông tin cá nhân hoặc secret.

**Không chỉ dựa vào tên HTTP status để phân loại lỗi**. Hai lỗi đều là <code>422</code> có thể có hướng xử lý rất khác: một do dữ liệu đầu vào sai semantic, một do backend không thể đáp ứng constraint. Client cần dựa vào <code>code</code> đã công bố.

### 8.2. Bảng trạng thái HTTP

| HTTP status | Trường hợp điển hình | Developer nên làm |
| --- | --- | --- |
| **400 Bad Request** | JSON không parse được, header sai định dạng | Sửa cú pháp request |
| **401 Unauthorized** | Thiếu hoặc không hợp lệ thông tin xác thực | Đăng nhập/lấy credential hợp lệ |
| **403 Forbidden** | Caller đã xác thực nhưng không được phép thực hiện | Xem quyền và yêu cầu phê duyệt phù hợp |
| **404 Not Found** | Tài nguyên không tồn tại hoặc bị che theo policy | Kiểm tra ref và quyền, không suy đoán thông tin không được phép |
| **409 Conflict** | Slug đã có, idempotency key xung đột, revision không tương thích | Resolve conflict hoặc truy xuất operation cũ |
| **412 Precondition Failed** | Header <code>If-Match</code> không khớp ETag hiện tại | Đọc trạng thái mới rồi cân nhắc cập nhật |
| **422 Unprocessable Content** | Cú pháp đúng nhưng semantic/policy của spec không được đáp ứng | Sửa trường hoặc chọn class/capability khác |
| **429 Too Many Requests** | Giới hạn request/rate | Tôn trọng <code>Retry-After</code>, backoff |
| **500 Internal Server Error** | Lỗi nội bộ chưa phân loại | Tra requestId, báo support nếu kéo dài |
| **502 Bad Gateway** | Phản hồi không hợp lệ từ dependency upstream | Backoff/truy xuất operation; tránh tạo trùng |
| **503 Service Unavailable** | Nền tảng hoặc dependency chưa phục vụ được | Retry có kiểm soát theo hướng dẫn |
| **504 Gateway Timeout** | API gateway hết thời gian đợi upstream | Kiểm tra operation hoặc idempotency trước khi gửi lại |

Bảng là **mapping khuyến nghị tham khảo**; một tổ chức cần chuẩn hóa semantics thực tế của từng endpoint. Ví dụ chính sách chặn có thể được biểu diễn bằng <code>403</code> nếu caller không được quyền, hoặc <code>422</code> khi request đã được quyền nhưng vi phạm constraint nghiệp vụ. Quan trọng là code cụ thể và hành động khắc phục.

### 8.3. Ba nhóm lỗi có vòng đời khác nhau

**Lỗi tại thời điểm tiếp nhận:** schema sai, không có quyền, ref sai hoặc class bị cấm. API có thể trả 4xx, không tạo operation provision. Nếu có audit, ghi quyết định từ chối mà không lưu secret.

**Lỗi sau khi operation đã được chấp nhận:** backend hết quota, provider timeout, tạo database được nhưng chưa binding, approval hết hạn. HTTP request ban đầu vẫn đã nhận đúng; operation chuyển sang <code>Failed</code> hoặc trạng thái đang retry với <code>error</code>/<code>conditions</code> phù hợp.

**Lỗi trạng thái vận hành sau khi đã Ready:** backup drift, mất mạng, database degraded. Cập nhật **resource health/condition** và incident, không sửa ngược lịch sử operation đã thành công.

Nhờ phân loại, portal không hiển thị lỗi vận hành như “request validation failed” và client không coi operation đã kết thúc thành một lỗi HTTP vô danh.

## 9. Định nghĩa catalog mã lỗi ổn định

Một error catalog nội bộ nên có tên, ý nghĩa, tính retry, chủ thể hỗ trợ và gợi ý sửa. Ví dụ:

| Error code | Loại | Retry? | Cách xử lý |
| --- | --- | --- | --- |
| <code>INVALID_SCHEMA</code> | Validation | Không, nếu payload giữ nguyên | Sửa kiểu hoặc trường bắt buộc |
| <code>UNKNOWN_SERVICE_REF</code> | Reference | Không trước khi sửa ref | Chọn service tồn tại và có quyền xem |
| <code>ENVIRONMENT_BINDING_DENIED</code> | Policy | Không trước khi đổi yêu cầu/quyền | Không bind staging sang database production |
| <code>CLASS_NOT_ALLOWED</code> | Policy | Không | Chọn class được phép hoặc xin ngoại lệ |
| <code>CAPABILITY_UNAVAILABLE</code> | Capability | Thường không nếu constraints giữ nguyên | Chọn version/region/class được hỗ trợ |
| <code>QUOTA_EXCEEDED</code> | Capacity/policy | Có điều kiện | Giảm nhu cầu, xin thêm quota |
| <code>PROVIDER_RATE_LIMITED</code> | Transient | Có | Backoff theo retry policy |
| <code>PROVIDER_TIMEOUT</code> | Unknown outcome | Có kiểm soát | Quan sát instance/operation trước khi retry |
| <code>BINDING_FAILED</code> | Provisioning | Tùy nguyên nhân | Kiểm tra IAM/network, xem runbook |
| <code>RESOURCE_HAS_ACTIVE_CONSUMERS</code> | Lifecycle | Không trước khi xử lý dependency | Gỡ binding hoặc migration |
| <code>STALE_RESOURCE_VERSION</code> | Concurrency | Có sau khi đọc lại | Lấy ETag mới và áp dụng thay đổi tương thích |
| <code>INTERNAL_ERROR</code> | Platform | Tùy phân loại | Dùng requestId để điều tra |

Không khẳng định mọi lỗi tạm thời đều retry được an toàn. Với provider timeout, **không chắc** provider đã tạo tài nguyên hay chưa. Platform phải xác định kết quả theo operation ID/external resource ID hoặc thực hiện reconcile idempotent.

### 9.1. Chuẩn hóa lỗi từ adapter

Cloud provider có thể trả rất nhiều dạng lỗi: mã nguyên bản, thông điệp dài, endpoint nội bộ, vùng, identity hoặc thông tin nhạy cảm. Adapter nên dịch các lỗi đó sang code của platform có ý nghĩa, đồng thời giữ **diagnostic detail** ở log/tracing được phân quyền.

Ví dụ:

~~~text
Provider trả: Throttling / TooManyRequests
       ↓
Adapter: PROVIDER_RATE_LIMITED, retryable=true
       ↓
Operation: phase=Provisioning, condition=RetryScheduled
       ↓
Portal: "Nền tảng đang thử lại theo lịch; bạn không cần tạo yêu cầu mới."
~~~

Ngược lại, một lỗi <code>AccessDenied</code> từ provider có thể do **role của adapter được cấu hình sai**, chứ không phải developer thiếu quyền. Đừng trả <code>403 Forbidden</code> cho developer chỉ vì upstream trả 403; cần phân biệt quyền của caller và lỗi vận hành nội bộ.

## 10. Idempotency: yêu cầu thử lại không được tạo tài nguyên trùng

Giả sử client gửi yêu cầu tạo database, server nhận và lưu operation, nhưng kết nối HTTP bị cắt trước khi phản hồi tới client. Client **không biết** thao tác đã được chấp nhận hay chưa.

Nếu gửi lại cùng payload mà không có cơ chế bảo vệ, có thể tạo:

- Hai claim cho một nhu cầu logic.
- Hai database instance và hai hóa đơn.
- Hai binding đến những instance khác nhau.
- Trạng thái catalog khó đối soát.

### 10.1. Hợp đồng Idempotency-Key

Một quy ước tốt:

1. Client gửi <code>Idempotency-Key</code> duy nhất cho **ý định tạo một thao tác**.
2. Server xác định phạm vi key theo tenant, caller hoặc resource/action được công bố; lưu fingerprint của request đã chuẩn hóa.
3. **Cùng key + cùng payload** trong cửa sổ giữ key được trả về cùng operation hoặc kết quả tương đương.
4. **Cùng key + payload khác** được từ chối bằng conflict có mã cụ thể.
5. Khi key hết hạn, server vẫn phải dựa vào unique constraint/reconciliation để tránh tạo bản ghi logic trùng.
6. Hệ thống worker/adapter dùng operation ID hoặc token riêng để tránh lặp resource khi retry nội bộ.

Ví dụ client retry:

~~~http
POST /api/v1/resource-claims HTTP/1.1
Idempotency-Key: booking-db-staging-create-001
Content-Type: application/json

{ "...": "cùng request đã gửi lần trước" }
~~~

Server trả lại operation <code>op-01JBOOKINGDB001</code> hoặc kết quả resource tương ứng theo hợp đồng. Phần body rút gọn chỉ minh họa cơ chế retry; payload thực phải giữ đúng schema và nội dung ban đầu.

### 10.2. Operation ID khác request ID

Một request HTTP retry mới có thể nhận <code>requestId</code> mới để tracing, nhưng **cùng operation ID** khi idempotency match. Hệ thống không nên gộp hai ID này hoặc coi requestId là định danh tác vụ dài hạn.

### 10.3. Khi kết quả của provider chưa rõ

Nếu provider timeout giữa chừng:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Self-service API
    participant Store as Operation Store
    participant Ctrl as Controller
    participant Prov as Provider
    Dev->>API: Tạo claim + idempotency key
    API->>Store: Ghi claim và operation
    API-->>Dev: 202 Accepted
    Ctrl->>Prov: Tạo database theo operationId
    Prov--xCtrl: Timeout, kết quả chưa rõ
    Ctrl->>Prov: Tra cứu bằng tag/operationId/external ID
    Prov-->>Ctrl: Database đã tồn tại
    Ctrl->>Store: Liên kết instance, tiếp tục binding
    Dev->>API: Retry cùng key
    API->>Store: Đọc operation cũ
    API-->>Dev: Trả cùng operationId + trạng thái hiện tại
~~~

Điểm quan trọng là **đối soát trước khi tạo lại**. Một lệnh <code>create</code> cloud có thể không idempotent tự thân. Adapter cần dùng token do provider hỗ trợ, external ID/labels, kiểm tra inventory và giao dịch nội bộ để giảm rủi ro cấp phát trùng.

## 11. Cập nhật có điều kiện và kiểm soát cạnh tranh

Self-service API không chỉ tạo mới; developer có thể tăng dung lượng, thêm consumer hoặc thay deletion policy. Hai người cùng cập nhật có thể ghi đè lẫn nhau.

Một mẫu API:

~~~http
GET /api/v1/resource-claims/claim-7f2a HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "claim-generation-4"
Content-Type: application/json

{
  "id": "claim-7f2a",
  "metadata": {
    "generation": 4
  },
  "spec": {
    "capacity": { "minStorageGiB": 20 },
    "deletionPolicy": "retain-until-approved"
  },
  "status": {
    "observedGeneration": 4,
    "phase": "Ready"
  }
}
~~~

Sau đó client cập nhật:

~~~http
PATCH /api/v1/resource-claims/claim-7f2a HTTP/1.1
If-Match: "claim-generation-4"
Content-Type: application/json

{
  "spec": {
    "capacity": { "minStorageGiB": 40 }
  }
}
~~~

Nếu generation hiện tại đã thay đổi, server trả <code>412 Precondition Failed</code> với <code>STALE_RESOURCE_VERSION</code> thay vì âm thầm ghi đè. Server cũng phải xác định semantics của PATCH: đây là merge patch, JSON Patch hay cập nhật nguyên object; đoạn request trên là ví dụ quy ước riêng, **không tự động tương đương với mọi chuẩn PATCH**.

Việc thay đổi desired spec không đồng nghĩa instance đã tăng dung lượng xong. API có thể trả operation cập nhật riêng, rồi client theo dõi tới lúc observedGeneration bắt kịp.

### 11.1. Những thay đổi cần kế hoạch, không chỉ PATCH

- Thay engine family hoặc major version.
- Đổi vùng cư trú dữ liệu.
- Hạ class từ business-critical xuống sandbox.
- Thay retention/deletion policy của dữ liệu production.
- Chuyển resource sang backend mới.
- Thêm consumer bên ngoài phạm vi service/tenant ban đầu.

Những thay đổi này có thể cần migration, backup, change window, approval và rollback plan. Hợp đồng phải mô tả bước **preview/plan** và người phê duyệt nếu có, tránh khiến người dùng nghĩ sửa JSON luôn là thao tác tức thời.

## 12. Hợp đồng xóa: an toàn theo quan hệ và dữ liệu

Một developer muốn xóa database staging. Hệ thống cần trả lời: database còn consumer không, có data retention không, instance có được chia sẻ không?

Không nên chỉ cung cấp <code>DELETE /instances/{providerId}</code> rồi xóa ngay. Hợp đồng đề xuất hướng đến **claim logic** với kiểm tra quyền và phụ thuộc.

### 12.1. Ví dụ yêu cầu thu hồi

~~~http
POST /api/v1/resource-claims/claim-7f2a:deprovision HTTP/1.1
Content-Type: application/json
Idempotency-Key: deprovision-booking-db-staging-001

{
  "reason": "Đã kết thúc kiểm thử staging",
  "retainSnapshot": true
}
~~~

Đây là **đường API tự thiết kế**; dấu <code>:</code> trong path không phải bắt buộc. Có thể dùng <code>DELETE</code> nếu semantics phù hợp. Quan trọng là deprovision có kiểm tra và trạng thái riêng.

### 12.2. Hợp đồng lỗi khi còn consumer

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": {
    "code": "RESOURCE_HAS_ACTIVE_CONSUMERS",
    "category": "lifecycle",
    "message": "Chưa thể thu hồi database vì còn workload đang sử dụng.",
    "retryable": false,
    "details": {
      "activeBindingCount": 2
    },
    "nextActions": [
      {
        "action": "REVIEW_BINDINGS",
        "label": "Xem các liên kết cần tháo hoặc chuyển đổi"
      }
    ],
    "requestId": "req-delete-01"
  }
}
~~~

Chỉ trả danh sách consumer cụ thể khi caller được quyền xem. Không liệt kê workload của tenant khác chỉ để giải thích conflict.

Nếu đủ điều kiện, trả <code>202 Accepted</code> với **operation thu hồi**. Ngay cả khi API đã chấp nhận, instance vẫn có thể còn trong trạng thái <code>Deleting</code> cho tới khi provider xác nhận; backup/retention có thể kéo dài hơn vòng đời workload.

### 12.3. Không áp dụng cascade delete bừa bãi

Ví dụ queue có thể phục vụ cả booking và notification; database có thể chứa dữ liệu theo chính sách retention. Việc xóa một Service entity khỏi catalog không nên tự động làm biến mất toàn bộ tài nguyên provider. Kiểm tra **reverse dependency**, owner, data classification và policy là một phần của hợp đồng, không phải xử lý thủ công sau khi sự cố xảy ra.

## 13. Bảo mật trong request, response và lỗi

Một contract có thể rất tiện nhưng gây rủi ro nếu trả dữ liệu không đúng quyền. Những nguyên tắc cần áp dụng xuyên suốt:

1. **Authentication:** xác định caller; phân biệt client người dùng, CI và controller.
2. **Authorization:** kiểm tra quyền trên service, environment, resource và hành động; không suy ra quyền từ việc biết ID.
3. **Tenant isolation:** mọi ref và truy vấn phải được phân giải trong phạm vi phù hợp, kể cả idempotency store và operation lookup.
4. **Không trả secret trong status:** trả secret reference hoặc phương thức truy cập được cấp quyền qua hệ thống bí mật phù hợp.
5. **Lọc lỗi:** không để raw provider errors lộ credential, account ID nhạy cảm, network private detail hoặc thông tin tenant khác.
6. **Audit:** ghi ai yêu cầu gì, đối tượng nào, policy decision, operation ID và thời điểm; che dữ liệu nhạy cảm.
7. **Rate limit và abuse protection:** bảo vệ endpoint tạo tài nguyên tốn chi phí.
8. **Least privilege:** controller/adapter dùng identity chỉ có quyền tối thiểu với backend.

### 13.1. Lỗi 404 hay 403 khi người gọi không có quyền xem?

Cả hai cách có thể được dùng tùy chính sách tiết lộ thông tin. Ví dụ một tenant không nên biết service ID thuộc tenant khác có tồn tại hay không. API có thể trả <code>404</code> thống nhất cho đối tượng không thể xem. Tuy nhiên đối với tài nguyên caller có quyền đọc nhưng không được deploy, <code>403</code> cùng mã lỗi rõ ràng sẽ hữu ích hơn.

Quyết định cần nhất quán giữa API và portal, đồng thời giữ audit nội bộ đủ để support điều tra.

### 13.2. Dữ liệu không nên xuất hiện trong phản hồi công khai

Không trả mật khẩu database, khóa ký, raw cloud credential, token triển khai, full provider request chứa secret hoặc thông tin nội bộ không liên quan. Với endpoint, có thể trả địa chỉ hoặc binding reference nếu user có quyền; còn thông tin đăng nhập cần cấp qua secret manager hoặc workload identity.

## 14. Quan sát trạng thái và đối soát

Self-service API có thể nhận yêu cầu thành công, nhưng backend vẫn thay đổi sau đó. Muốn trạng thái đáng tin cậy cần có **reconciliation**:

~~~mermaid
flowchart TD
    DES["Desired spec + generation"] --> CTRL["Controller / Reconciler"]
    CTRL --> BACK["Provider / Runtime"]
    BACK --> OBS["Observed instance, health, binding"]
    OBS --> COMP{"Đáp ứng contract hiện tại?"}
    COMP -->|"Có"| READY["Ready + observedGeneration"]
    COMP -->|"Chưa"| RETRY{"Có thể sửa an toàn?"}
    RETRY -->|"Có"| PLAN["Reconcile có backoff"]
    PLAN --> CTRL
    RETRY -->|"Không"| COND["Blocked / Degraded + reason"]
    READY --> VIEW["Catalog / API / Portal"]
    COND --> VIEW
~~~

Các trường tối thiểu nên được cân nhắc cho trạng thái:

| Trường | Công dụng |
| --- | --- |
| <code>phase</code> | Nhìn nhanh trạng thái tổng thể |
| <code>conditions[]</code> | Chỉ rõ từng điều kiện đáp ứng/chưa đáp ứng/chưa biết |
| <code>observedGeneration</code> | Status tương ứng version spec nào |
| <code>lastObservedAt</code> | Nguồn dữ liệu có còn mới không |
| <code>resourceInstanceRef</code> | Truy vết instance cụ thể nếu đã tồn tại |
| <code>bindingRefs[]</code> | Biết workload nào có quyền và kết nối được xác nhận |
| <code>reasonCode</code> | Phân loại lỗi một cách máy đọc được |
| <code>source</code> | Biết controller/provider nào xác nhận |
| <code>links</code> | Dashboard, log, runbook theo quyền |

**Consistency model** cũng là một phần của hợp đồng. Response có thể là ảnh chụp trạng thái mới nhất mà catalog đồng bộ được, không nhất thiết chứa trạng thái tuyệt đối tức thời của provider. Nên công bố khi nào dữ liệu được xem là stale hoặc chưa đủ bằng chứng.

### 14.1. Ready là một cam kết kiểm tra được

Đối với DatabaseClaim, định nghĩa Ready có thể bao gồm:

- Có instance tồn tại và đạt trạng thái provider cần thiết.
- Engine/version và class thực tế đáp ứng hợp đồng.
- Cấu hình backup/network/security yêu cầu đã được xác nhận.
- Consumer được phép có binding và secret/workload identity phù hợp.
- Kiểm tra kết nối hoặc điều kiện tích hợp của platform đã thành công, nếu được cam kết trong class.

Nếu chỉ “provider API trả <code>available</code>” mà client vẫn không kết nối được vì IAM chưa tạo, claim không nên được coi là Ready theo hợp đồng toàn phần.

## 15. Hợp đồng giữa template, portal, CLI và CI/CD

Các kênh truy cập khác nhau phải dùng **cùng semantics**, dù giao diện khác nhau.

**Portal:** form được sinh từ schema, dùng API capability để lọc class, kiểm tra sớm các trường, hiển thị operation và đường sửa lỗi.

**CLI:** nhận manifest, gọi cùng endpoint, in <code>operationId</code>; cho phép <code>--wait</code> theo contract nhưng không tự giả định mọi request hoàn thành sau một thời gian cố định.

**Template:** sinh serviceRef, owner, environment và resource intents nhất quán; không hardcode thông số provider vào repository nếu platform đã nhận trách nhiệm quản lý.

**CI/CD:** dùng identity của pipeline, permission cụ thể, idempotency key có phạm vi, và chỉ tiếp tục bước phụ thuộc khi readiness được xác nhận. CI không nên suy luận “202 nghĩa là Ready”.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant CLI as Portal / CLI
    participant API as Self-service API
    participant Store as Operation Store
    participant Ctrl as Platform Controller
    Dev->>CLI: Xin PostgreSQL staging
    CLI->>API: POST DatabaseClaim
    API->>Store: Lưu claim/operation
    API-->>CLI: 202 + operationId
    CLI-->>Dev: Đã tiếp nhận, đang cấp phát
    Ctrl->>Store: Cập nhật phase/conditions
    CLI->>API: GET /operations/{operationId}
    API-->>CLI: Configuring
    Ctrl->>Store: Succeeded + Ready
    CLI->>API: GET /operations/{operationId}
    API-->>CLI: Result + resource/binding refs
    CLI-->>Dev: Database sẵn sàng để sử dụng
~~~

Nếu hỗ trợ callback/webhook, cần công bố cách xác thực sự kiện, xử lý gửi trùng, sự kiện đến lệch thứ tự và khả năng truy vấn lại operation. Polling vẫn là đường dự phòng hữu ích khi webhook bị mất.

## 16. Phiên bản hóa và khả năng tương thích

API là **sản phẩm nội bộ có client tồn tại lâu**. Đổi tên trường hoặc thay ý nghĩa mã lỗi có thể phá template, script CI và SDK.

### 16.1. Những thành phần phải được coi là hợp đồng

- Đường dẫn, method, HTTP status và header quan trọng.
- Schema request/response, default, enum và quy tắc <code>null</code>.
- Ý nghĩa của phase, condition và terminal state.
- Error code và các trường <code>retryable</code>, <code>fieldErrors</code>.
- Quy tắc idempotency, concurrency và retention của operation.
- Phạm vi quyền, cách phân giải ref và tenant.
- Readiness của mỗi product class.
- Khả năng và giới hạn của policy/placement.

Không thay <code>class=standard</code> thành một hành vi khác biệt đáng kể mà không có versioning, migration hoặc thông báo rõ. Một lần nâng cấp provider phía sau **không bắt buộc** phải tăng major version API nếu contract developer-facing vẫn được giữ đúng.

### 16.2. Chiến lược phát triển schema

1. Duy trì phiên bản rõ, ví dụ <code>platform.example/v1</code>.
2. Với trường mới có default, đánh giá client cũ có bị thay semantics không.
3. Với enum phase/error code mới, client nên có nhánh xử lý giá trị chưa biết theo chiến lược đã công bố.
4. Tránh xóa field đang dùng ngay lập tức; đo lường mức sử dụng.
5. Có migration/conversion và thời gian hỗ trợ chồng lấn khi thay đổi phá vỡ hợp đồng.
6. Chạy **contract tests** cho portal, CLI, SDK và adapter, đặc biệt với lỗi và retry.

### 16.3. Error code ổn định hơn error message

Client không nên so sánh chuỗi tiếng Việt như “Database chưa sẵn sàng” để quyết định retry. Thay đổi ngôn ngữ, câu chữ hoặc localization sẽ làm script hỏng. Hãy dựa vào <code>error.code</code> và cờ/trạng thái được chuẩn hóa.

## 17. Bộ tình huống kiểm thử hợp đồng

Một số kiểm tra có giá trị cao trước khi mở self-service API cho các nhóm sử dụng:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| JSON sai cú pháp | 400 + code rõ, không tạo operation |
| Thiếu <code>spec.environmentRef</code> | 422 hoặc mã validation được công bố + field error |
| ServiceRef tồn tại nhưng caller không được sử dụng | 403/404 theo policy, không tiết lộ dữ liệu vượt quyền |
| Slug trùng trong scope | 409 có lý do và hướng xử lý |
| Engine/version hợp lệ nhưng không có backend đáp ứng | Lỗi capability có code và hướng chọn phương án |
| Quota hết trước khi nhận yêu cầu | Lỗi quota, không tạo instance |
| Quota hết sau khi đã Accepted | Operation thể hiện lỗi/blocked/retry, không giả kết quả thành công |
| Cùng idempotency key và payload | Trả lại cùng operation hoặc kết quả theo hợp đồng |
| Cùng key nhưng payload khác | 409, không tạo operation thứ hai |
| Provider timeout sau lệnh create | Đối soát trước khi retry, tránh tạo instance trùng |
| Database instance có nhưng binding thất bại | Operation chưa Succeeded, claim chưa Ready |
| Hai caller PATCH cùng generation | Một cập nhật thành công; cập nhật stale nhận 412 |
| Claim Ready nhưng health sau đó suy giảm | Claim chuyển Degraded; operation đã Succeeded không bị sửa ngược |
| Yêu cầu xóa instance đang có consumers | 409 + reason, không deprovision |
| RequestId hoặc error message bị chứa secret | Không log/trả giá trị nhạy cảm |
| Truy vấn operation thuộc tenant khác | Từ chối theo policy, không lộ tiến độ/tài nguyên |
| Schema version mới thêm enum lạ | Client xử lý fallback theo hợp đồng, không crash |

Có thể tổ chức kiểm thử thành **consumer-driven contract tests**, kiểm thử controller/adapter, kiểm thử tích hợp trong môi trường thử nghiệm và kiểm thử một hành trình golden path từ đầu đến cuối. Với backend nhiều provider, cùng một bộ trường contract nên có test chứng minh các backend đáp ứng điều kiện cơ bản tương đương.

## 18. Đo chất lượng hợp đồng bằng trải nghiệm developer

Nếu hợp đồng đẹp trên giấy nhưng developer vẫn phải hỏi platform team “lỗi này là gì?”, mô hình chưa đạt mục tiêu sản phẩm nội bộ.

| Chỉ số | Cách đo tham khảo | Ý nghĩa |
| --- | --- | --- |
| **First-time request success** | % yêu cầu hợp lệ không cần sửa nhiều lần | Khả năng hiểu và điền contract |
| **Time to usable resource** | Từ Accepted đến claim Ready thực sự | Tốc độ quy trình tự phục vụ |
| **Operation failure transparency** | % operation lỗi có code, hướng sửa và correlation ID | Chất lượng chẩn đoán |
| **Self-service recovery rate** | % lỗi developer có thể tự khắc phục không cần ticket | Hiệu quả của error UX |
| **Duplicate provisioning rate** | Số resource trùng do retry/workflow | Chất lượng idempotency/reconciliation |
| **Unknown-status rate** | % operation thiếu tiến độ/condition quá thời gian chấp nhận | Khả năng quan sát |
| **Support escalations per 100 requests** | Số lượt nhờ platform team hỗ trợ | Gánh nặng vận hành và developer |
| **Policy-block clarity** | % lỗi policy có field và lý do rõ | Ma sát khi theo golden path |
| **Contract compatibility incidents** | Số lỗi client sau thay API/schema | Chất lượng versioning |
| **Developer satisfaction** | Phản hồi ngay sau hành trình tạo/cấp/triển khai | Trải nghiệm từ người sử dụng |

Đánh giá kết hợp số liệu kỹ thuật và phản hồi người dùng. Số request thành công cao có thể che khuất một phần developer bỏ cuộc ngay từ form đầu vào; cần đo cả hành trình, từ lúc bắt đầu đến khi tài nguyên sử dụng được.

## 19. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Trả <code>success: true</code> ngay khi xếp hàng | Developer dùng tài nguyên chưa Ready | Tách Accepted và Ready |
| Dùng một <code>status</code> cho service, operation, resource | Mất nghĩa vòng đời và vận hành | State machine riêng cho từng lớp |
| Trả raw cloud error cho client | Rò rỉ nội bộ, lỗi khó hiểu | Error catalog và adapter mapping |
| Không công bố validation/default | Template khác portal, behavior khó đoán | Schema/version/default rõ |
| Client tự chọn VPC, subnet cho mọi request | Gánh kiến thức hạ tầng, khó đổi provider | Intent contract và policy/placement |
| Có response 202 nhưng không có operation URL | Developer không theo dõi được tiến độ | ID và endpoint trạng thái ổn định |
| Chỉ dùng HTTP 500 cho mọi lỗi | Client không biết có thể sửa hay retry | Mã lỗi cấu trúc, retryable/nextActions |
| Retry create không có idempotency | Tạo tài nguyên trùng | Idempotency key và reconcile |
| Coi provider timeout là chắc chắn thất bại | Retry có thể tạo duplicate | Kiểm tra external ID và operation |
| Bỏ qua generation khi cập nhật | Ghi đè cập nhật của người khác | ETag/If-Match/optimistic concurrency |
| Cho client tự ghi Ready | Catalog sai với hạ tầng | Controller sở hữu observed status |
| Deprovision không tra binding và retention | Xóa hỏng service khác hoặc mất dữ liệu | Dependency check và policy |
| Giữ operation mãi mà không có retention | Phình dữ liệu, audit thiếu quy tắc | Công bố retention và lưu bằng chứng tối thiểu |
| Mã lỗi đổi thường xuyên | SDK/CI phụ thuộc chuỗi bị hỏng | Versioning và conformance tests |

## 20. Thực hành: thiết kế hợp đồng API cho một database và một deployment

**Bối cảnh:** team-rentals có service <code>booking</code> và component <code>booking-api</code>. Platform cho phép tạo database staging, cấp binding và triển khai container từ template. Quy trình database dùng provider managed; quá trình tạo có thể kéo dài, và đôi khi provider timeout hoặc hết quota.

### 20.1. Yêu cầu

1. Viết **request schema** tối thiểu cho <code>DatabaseClaim</code> gồm serviceRef, environmentRef, engine/version, class, dung lượng, classification và consumers.
2. Phân loại trường nào thuộc **intent** và trường nào do **adapter/provider** quản lý.
3. Thiết kế phản hồi **202 Accepted** có <code>operationId</code>, <code>claimId</code> và link theo dõi.
4. Định nghĩa **operation phase** và **claim phase** riêng; mô tả khi nào được coi là Ready.
5. Viết error envelope cho ba tình huống: ref không có quyền, hết quota, provider timeout.
6. Mô tả quy tắc retry với cùng idempotency key; tình huống request thứ hai có payload khác xử lý ra sao?
7. Thiết kế API cập nhật dung lượng dùng ETag hoặc generation; cho biết response khi gặp stale version.
8. Trình bày các bước bắt buộc trước khi thu hồi database có một binding hoạt động.
9. Định nghĩa điều kiện CI chỉ được triển khai booking-api khi database claim/binding đã Ready.
10. Chọn ba chỉ số giúp đánh giá liệu self-service API có giảm thời gian và yêu cầu hỗ trợ hay không.

### 20.2. Một phương án tham khảo

**Input:** chọn class <code>standard</code>, PostgreSQL 16, 20 GiB, booking staging, classification internal và consumer booking-api. Không cho developer tùy ý gửi cloud account/subnet trong luồng chuẩn.

**Accepted response:** trả <code>202</code> với <code>claimId=claim-7f2a</code>, <code>operationId=op-01JBOOKINGDB001</code>, <code>Location</code> đến trang operation và <code>Retry-After</code> phù hợp.

**Readiness:** chỉ báo Ready sau khi instance đã được provider xác nhận, đặc tính đáp ứng contract và consumer binding được áp dụng/kiểm chứng.

**Error:** <code>RESOURCE_ACCESS_DENIED</code> cho quyền; <code>QUOTA_EXCEEDED</code> cho giới hạn; <code>PROVIDER_TIMEOUT</code> cho kết quả upstream chưa rõ. Lỗi timeout sau Accepted được phản ánh trên operation, với bước đối soát trước retry.

**Idempotency:** cùng key + cùng payload trả cùng operation; key xung đột nội dung thì 409; adapter bảo vệ create bằng external ID/tag để ngăn duplicate.

**Concurrency:** thay đổi desired spec bằng <code>If-Match</code>; generation mismatch trả 412. Nếu cập nhật được chấp nhận, controller vẫn phải theo dõi observedGeneration và trạng thái thực.

**Deprovision:** kiểm tra owner, tenant, retention, quyền, tất cả binding; chặn nếu còn consumer hoặc mở workflow migration theo chính sách.

**CI/CD:** pipeline đọc claim status hoặc operation đã hoàn tất, kiểm tra readiness mới tiếp tục; tránh suy diễn từ HTTP 202.

**Metrics:** time to usable resource, self-service recovery rate và duplicate provisioning rate là ba phép đo khởi đầu phù hợp.

### 20.3. Câu hỏi tự kiểm tra

**Câu 1.** Một API trả <code>202 Accepted</code>. Có thể kết luận database đã sử dụng được không?  
**Gợi ý:** Không. Yêu cầu đã được ghi nhận, nhưng cần theo dõi operation và readiness.

**Câu 2.** Một operation <code>Succeeded</code> hôm qua; database hôm nay bị Degraded. Có cần đổi operation sang Failed không?  
**Gợi ý:** Không. Operation là lịch sử một thay đổi; trạng thái hiện tại nằm ở claim/resource.

**Câu 3.** API nhận request hợp lệ nhưng provider không hỗ trợ major version yêu cầu. Đây là lỗi JSON hay lỗi capability?  
**Gợi ý:** Lỗi capability/semantic, nên có code và đường sửa cụ thể.

**Câu 4.** Client retry sau timeout và không biết database đã tạo hay chưa. Cách an toàn là gì?  
**Gợi ý:** Cùng idempotency key, tra operation/external resource và đối soát trước khi tạo lại.

**Câu 5.** Một component staging muốn kết nối database production. Chỉ cần ID database hợp lệ là đủ?  
**Gợi ý:** Không. Phải kiểm tra tenant, environment, quyền, data policy và binding.

**Câu 6.** Vì sao không dùng nguyên message “AccessDenied” của provider làm error code public?  
**Gợi ý:** Có thể là lỗi cấu hình role nội bộ; client cần lỗi platform được phân loại đúng và không làm lộ thông tin nội bộ.

**Câu 7.** Tại sao cần <code>observedGeneration</code>?  
**Gợi ý:** Để biết status đã phản ánh phiên bản desired spec mới nhất hay chưa.

**Câu 8.** Chỉ có <code>resourceInstanceRef</code> trong status đã đủ báo Ready chưa?  
**Gợi ý:** Chưa. Contract có thể còn yêu cầu backup, IAM, network, binding và kiểm tra kết nối.

**Câu 9.** Nếu <code>If-Match</code> không khớp, server nên âm thầm nhận bản ghi mới?  
**Gợi ý:** Không. Trả precondition failure để client đọc lại, tránh mất cập nhật.

**Câu 10.** Error message và error code khác nhau ở điểm nào?  
**Gợi ý:** Message để người dùng hiểu, có thể thay đổi theo ngôn ngữ; code để phần mềm ra quyết định, cần ổn định.

## 21. Ghi nhớ

Một **hợp đồng self-service đáng tin** mô tả rõ **điều người dùng yêu cầu**, **cách nền tảng trả kết quả**, **các trạng thái có thể quan sát** và **cách xử lý lỗi**. Thiết kế này cần gắn với ID ổn định cho claim/operation/instance, quan hệ giữa service, component, environment và resource, policy về quyền/capability/quota, cùng các điều kiện readiness xác nhận từ controller và provider.

Khi request có schema rõ, response phân biệt **Accepted** với **Ready**, error code có hướng khắc phục, retry có idempotency và trạng thái có thể đối soát, developer có thể tạo dịch vụ, cấp tài nguyên và triển khai qua golden path mà không phải đoán hành vi của từng provider. Đó là nền tảng để **service catalog, template, self-service API và quy trình vận hành** hoạt động nhất quán, đồng thời cung cấp số liệu có ý nghĩa để liên tục cải thiện trải nghiệm nhà phát triển.
